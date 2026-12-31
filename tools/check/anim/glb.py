"""Reads .glb files and plays their clips. Needs only numpy.

Poses are held as local (translation, rotation, scale) arrays with a leading time axis; `Model.world`
turns them into world matrices shaped (time, node, 4, 4).
"""
import base64
import json
import struct

import numpy as np

COMPONENT = {5120: "i1", 5121: "u1", 5122: "<i2", 5123: "<u2", 5125: "<u4", 5126: "<f4"}
WIDTH = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT2": 4, "MAT3": 9, "MAT4": 16}
PATHS = {"translation": 0, "rotation": 1, "scale": 2}


class GlbError(Exception):
    pass


def slerp(a, b, w):
    """Shortest way round, so q and -q (the same rotation) never cause a spin. w is shaped like a[..., :1]."""
    dot = np.sum(a * b, -1, keepdims=True)
    b, dot = np.where(dot < 0, -b, b), np.minimum(np.abs(dot), 1)
    angle = np.arccos(dot)
    s = np.sin(angle)
    near = s < 1e-5
    s = np.where(near, 1, s)
    out = np.where(near, a + (b - a) * w, (np.sin((1 - w) * angle) * a + np.sin(w * angle) * b) / s)
    return out / np.linalg.norm(out, axis=-1, keepdims=True)


def compose(t, r, s):
    x, y, z, w = np.moveaxis(r, -1, 0)
    m = np.zeros(t.shape[:-1] + (4, 4))
    rot = np.stack([1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w),
                    2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w),
                    2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)], -1)
    m[..., :3, :3] = rot.reshape(t.shape[:-1] + (3, 3)) * s[..., None, :]
    m[..., :3, 3] = t
    m[..., 3, 3] = 1
    return m


def blend(a, b, w):
    """Mix two poses; w is one weight per time sample."""
    w = np.asarray(w, float)[:, None, None]
    return a[0] + (b[0] - a[0]) * w, slerp(a[1], b[1], w), a[2] + (b[2] - a[2]) * w


class Clip:
    def __init__(self, name, channels):
        self.name, self.channels = name, channels  # [(node, path index, times, values, interpolation)]
        self.start = min((c[2][0] for c in channels), default=0.0)
        self.duration = max((c[2][-1] for c in channels), default=0.0)
        self.nodes = {c[0] for c in channels}


class Model:
    def __init__(self, path):
        with open(path, "rb") as f:
            data = f.read()
        try:
            self._read(data)
        except GlbError:
            raise
        except (KeyError, IndexError, ValueError, TypeError, AttributeError, struct.error, RecursionError) as e:
            raise GlbError(f"broken file: {type(e).__name__} {e}") from e

    def _read(self, data):
        if len(data) < 20 or data[:4] != b"glTF":
            raise GlbError("not a .glb file")
        version, total = struct.unpack_from("<II", data, 4)
        if version != 2 or total > len(data):
            raise GlbError(f"glTF version {version} or cut short ({len(data)} of {total} bytes)")
        chunks, at = {}, 12
        while at + 8 <= total:
            size, kind = struct.unpack_from("<II", data, at)
            chunks.setdefault(kind, data[at + 8:at + 8 + size])
            at += 8 + size + (-size % 4)
        self.json = g = json.loads(chunks[0x4E4F534A])
        self.bin = chunks.get(0x004E4942, b"")
        squeezed = [e for e in g.get("extensionsUsed", []) if "draco" in e or "meshopt" in e]
        if squeezed:
            raise GlbError(f"compressed with {squeezed[0]}, which this checker cannot read; export uncompressed")

        nodes = g.get("nodes", [])
        n = len(nodes)
        self.names = [x.get("name", f"node{i}") for i, x in enumerate(nodes)]
        self.parent = [-1] * n
        for i, x in enumerate(nodes):
            for c in x.get("children", []):
                if self.parent[c] >= 0:
                    raise GlbError(f"node {self.names[c]} has two parents")
                self.parent[c] = i
        self.order, stack = [], [i for i in range(n) if self.parent[i] < 0]
        while stack:
            i = stack.pop()
            self.order.append(i)
            stack += nodes[i].get("children", [])
        if len(self.order) != n:
            raise GlbError("node tree has a loop")

        self.rest = tuple(np.array([x.get(k, d) for x in nodes], float).reshape(1, n, len(d)) for k, d in
                          (("translation", [0, 0, 0]), ("rotation", [0, 0, 0, 1]), ("scale", [1, 1, 1])))
        self.matrix = {i: np.array(x["matrix"], float).reshape(4, 4).T for i, x in enumerate(nodes) if "matrix" in x}
        self.rest_world = self.world(self.rest)[0]
        self.skipped = set()  # animated things this checker does not play
        self.clips = [self._clip(i, a) for i, a in enumerate(g.get("animations", []))]
        self.joints = {j for s in g.get("skins", []) for j in s["joints"]}
        self._points = self._skin_points() if self.joints else {}

    def accessor(self, i):
        a = self.json["accessors"][i]
        kind, width, count = np.dtype(COMPONENT[a["componentType"]]), WIDTH[a["type"]], a["count"]
        out = np.zeros((count, width), kind)
        if "bufferView" in a:
            out = self._view(a["bufferView"], a.get("byteOffset", 0), kind, width, count).copy()
        if "sparse" in a:
            s = a["sparse"]
            at = self._view(s["indices"]["bufferView"], s["indices"].get("byteOffset", 0),
                            np.dtype(COMPONENT[s["indices"]["componentType"]]), 1, s["count"])[:, 0]
            out[at] = self._view(s["values"]["bufferView"], s["values"].get("byteOffset", 0), kind, width, s["count"])
        out = out.astype(float)
        if a.get("normalized"):
            out = np.maximum(out / np.iinfo(kind).max, -1)
        if not np.isfinite(out).all():
            raise GlbError(f"accessor {i} holds a value that is not a number")
        return out

    def _view(self, i, offset, kind, width, count):
        v = self.json["bufferViews"][i]
        buf = self.json["buffers"][v["buffer"]]
        if "uri" in buf:
            if not buf["uri"].startswith("data:"):
                raise GlbError("data sits in a separate file; export a single .glb")
            data = base64.b64decode(buf["uri"].split(",", 1)[1])
        else:
            data = self.bin
        return np.ndarray((count, width), kind, data, v.get("byteOffset", 0) + offset,
                          (v.get("byteStride", kind.itemsize * width), kind.itemsize))

    def _clip(self, index, a):
        name, channels = a.get("name", f"animation{index}"), []
        for c in a["channels"]:
            node, path = c["target"].get("node"), c["target"]["path"]
            if node is None or path not in PATHS:
                self.skipped.add(f"{name}: {path}")
                continue
            if node in self.matrix:
                raise GlbError(f"clip {name} animates {self.names[node]}, which is stored as a matrix")
            s = a["samplers"][c["sampler"]]
            times, mode = self.accessor(s["input"])[:, 0], s.get("interpolation", "LINEAR")
            values = self.accessor(s["output"])
            if len(times) == 0 or times[0] < 0 or (np.diff(times) <= 0).any():
                raise GlbError(f"clip {name}: key times for {self.names[node]} do not increase")
            if mode not in ("LINEAR", "STEP", "CUBICSPLINE"):
                raise GlbError(f"clip {name}: unknown interpolation {mode}")
            if len(values) != len(times) * (3 if mode == "CUBICSPLINE" else 1):
                raise GlbError(f"clip {name}: {self.names[node]} has {len(times)} times but {len(values)} values")
            if path == "rotation":
                size = np.linalg.norm(values[1::3] if mode == "CUBICSPLINE" else values, axis=1)
                if (np.abs(size - 1) > 0.05).any():
                    raise GlbError(f"clip {name}: {self.names[node]} has a rotation of length {size.min():.2f}, not 1")
            channels.append((node, PATHS[path], times, values, mode))
        return Clip(name, channels)

    def sample(self, clip, t):
        """Local pose of every node at each time in t (seconds in the file); held outside the keys."""
        t = np.atleast_1d(np.asarray(t, float))
        pose = tuple(np.repeat(p, len(t), 0) for p in self.rest)
        for node, path, times, v, mode in clip.channels:
            i = np.clip(np.searchsorted(times, t + 1e-7, "right") - 1, 0, max(len(times) - 2, 0))
            j = np.minimum(i + 1, len(times) - 1)
            gap = np.maximum(times[j] - times[i], 1e-9)
            w = np.clip((t - times[i]) / gap, 0, 1)[:, None]
            if mode == "STEP":
                out = np.where(w >= 1 - 1e-5, v[j], v[i])
            elif mode == "CUBICSPLINE":
                v = v.reshape(len(times), 3, -1)
                g = gap[:, None]
                out = ((2 * w**3 - 3 * w**2 + 1) * v[i, 1] + g * (w**3 - 2 * w**2 + w) * v[i, 2]
                       + (3 * w**2 - 2 * w**3) * v[j, 1] + g * (w**3 - w**2) * v[j, 0])
            elif path == 1:
                out = slerp(v[i], v[j], w)
            else:
                out = v[i] + (v[j] - v[i]) * w
            if path == 1:
                out = out / np.maximum(np.linalg.norm(out, axis=1, keepdims=True), 1e-9)
            pose[path][:, node] = out
        return pose

    def local(self, pose):
        m = compose(*pose)
        for i, fixed in self.matrix.items():
            m[:, i] = fixed
        return m

    def world(self, pose):
        m = self.local(pose)
        for i in self.order:
            if self.parent[i] >= 0:
                m[:, i] = m[:, self.parent[i]] @ m[:, i]
        return m

    def _skin_points(self):
        """Vertices that mostly follow each joint, in that joint's own space."""
        found = {}
        for node in self.json["nodes"]:
            if "skin" not in node or "mesh" not in node:
                continue
            skin = self.json["skins"][node["skin"]]
            joints = skin["joints"]
            inverse = (self.accessor(skin["inverseBindMatrices"]).reshape(-1, 4, 4).transpose(0, 2, 1)
                       if "inverseBindMatrices" in skin else np.repeat(np.eye(4)[None], len(joints), 0))
            for prim in self.json["meshes"][node["mesh"]]["primitives"]:
                at = prim["attributes"]
                if not {"POSITION", "JOINTS_0", "WEIGHTS_0"} <= at.keys():
                    continue
                pos, weight = self.accessor(at["POSITION"]), self.accessor(at["WEIGHTS_0"])
                main = self.accessor(at["JOINTS_0"]).astype(int)[np.arange(len(pos)), weight.argmax(1)]
                for k in np.unique(main):
                    found.setdefault(joints[k], []).append(pos[main == k] @ inverse[k, :3, :3].T + inverse[k, :3, 3])
        return {j: np.concatenate(p) for j, p in found.items()}

    def points(self, i):
        """What can be seen of node i, in its own space: skinned vertices, or the corners of its mesh's box."""
        node = self.json["nodes"][i]
        if i not in self._points:
            self._points[i] = np.zeros((0, 3))
            if "mesh" in node and "skin" not in node:
                boxes = [self._box(p) for p in self.json["meshes"][node["mesh"]]["primitives"]
                         if "POSITION" in p["attributes"]]
                if boxes:
                    lo, hi = np.min([b[0] for b in boxes], 0), np.max([b[1] for b in boxes], 0)
                    self._points[i] = np.array([[(lo, hi)[k >> a & 1][a] for a in range(3)] for k in range(8)])
        return self._points[i]

    def _box(self, prim):
        a = self.json["accessors"][prim["attributes"]["POSITION"]]
        if "min" in a and not a.get("normalized"):
            return a["min"], a["max"]
        p = self.accessor(prim["attributes"]["POSITION"])
        return p.min(0), p.max(0)

    def under(self, nodes):
        """The given nodes and everything below them, sorted."""
        keep = set(nodes)
        for i in self.order:
            if self.parent[i] in keep:
                keep.add(i)
        return sorted(keep)
