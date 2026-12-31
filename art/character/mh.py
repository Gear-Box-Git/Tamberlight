"""Shared loader and exporter for character models.

Everything here is in GAME axes: metres, +Y up, the person faces -Z, their left is -X, feet at y=0.
The MakeHuman base mesh faces +Z in decimetres, so `to_game` turns it round. Do it nowhere else.

Source data (CC0): run fetch_sources.sh <dir> and set TL_CHAR_SRC=<dir>.
"""
import gzip, json, os, struct
import numpy as np

SRC = os.environ.get("TL_CHAR_SRC", "/tmp/src")
MPFB = f"{SRC}/anny/anny/data/mpfb2"
ARA = f"{SRC}/ara/package/assets"


def to_game(v):
    v = np.asarray(v, dtype=np.float64)
    return np.stack([-v[..., 0], v[..., 1], -v[..., 2]], -1) * 0.1


def load_base():
    """verts (n,3) in source units, uvs, faces as lists of (vert, uv), group name per face."""
    v, vt, faces, groups, g = [], [], [], [], ""
    for line in open(f"{MPFB}/3dobjs/base.obj"):
        p = line.split()
        if not p:
            continue
        if p[0] == "v":
            v.append([float(x) for x in p[1:4]])
        elif p[0] == "vt":
            vt.append([float(x) for x in p[1:3]])
        elif p[0] == "g":
            g = p[1]
        elif p[0] == "f":
            faces.append([tuple(int(i) - 1 for i in c.split("/")[:2]) for c in p[1:]])
            groups.append(g)
    return np.array(v), np.array(vt), faces, groups


def load_target(name):
    """name like 'macrodetails/universal-male-young-averagemuscle-averageweight'. Returns (idx, delta)."""
    f = f"{MPFB}/targets/{name}.target"
    op = gzip.open(f + ".gz", "rt") if os.path.exists(f + ".gz") else open(f)
    rows = [l.split() for l in op if l.strip() and not l.startswith("#")]
    return (np.array([int(r[0]) for r in rows], np.int64),
            np.array([[float(x) for x in r[1:4]] for r in rows]).reshape(-1, 3))


def shape(base, targets):
    """base verts plus {target name: weight}."""
    v = base.copy()
    for name, w in targets.items():
        i, d = load_target(name)
        np.add.at(v, i, d * w)
    return v


def load_rig():
    return json.load(open(f"{MPFB}/rigs/standard/rig.game_engine.json"))


def load_weights(n):
    """(joint names parents-first, dense weights (n, joints))."""
    names = joint_order()
    w = json.load(open(f"{MPFB}/rigs/standard/weights.game_engine.json"))["weights"]
    out = np.zeros((n, len(names)))
    for j, name in enumerate(names):
        for i, x in w.get(name, []):
            if i < n:
                out[i, j] = x
    s = out.sum(1, keepdims=True)
    return names, np.divide(out, s, out=np.zeros_like(out), where=s > 0)


def parents():
    r = load_rig()
    r = r.get("bones", r)
    return {k: v["parent"] or None for k, v in r.items()}


def joint_order():
    p, out = parents(), []
    while len(out) < len(p):
        for k in sorted(p):
            if k not in out and (p[k] is None or p[k] in out):
                out.append(k)
    return out


def joints(v, faces, groups):
    """Joint positions in game axes for a shaped mesh `v` (source units). Root is on the floor."""
    cubes = {}
    for f, g in zip(faces, groups):
        if g.startswith("joint-"):
            cubes.setdefault(g, set()).update(i for i, _ in f)
    r = load_rig()
    r = r.get("bones", r)
    out = {}
    for name, b in r.items():
        h = b["head"]
        if h["strategy"] == "CUBE":
            p = v[list(cubes[h["cube_name"]])].mean(0)
        elif h["strategy"] == "VERTEX":
            p = v[h["vertex_index"]]
        else:
            p = v[h["vertex_indices"]].mean(0)
        out[name] = to_game(p)
    floor = to_game(v[sorted(cubes["joint-ground"])].mean(0))
    out["Root"] = floor.copy()
    return {k: p - floor for k, p in out.items()}, floor


# ---------------------------------------------------------------- GLB writer

class Glb:
    """Writes skinned meshes. Joints get identity rest rotation, so a bone's axes are the game axes."""

    def __init__(self, joint_pos):
        self.names = joint_order()
        self.pos = joint_pos
        self.bin = bytearray()
        self.j = {"asset": {"version": "2.0", "generator": "tamberlight art/character"}, "scene": 0,
                  "scenes": [{"nodes": [0]}], "nodes": [], "meshes": [], "skins": [], "materials": [],
                  "accessors": [], "bufferViews": [], "buffers": [], "textures": [], "images": [],
                  "samplers": [{"magFilter": 9729, "minFilter": 9987, "wrapS": 10497, "wrapT": 10497}]}
        par = parents()
        self.j["nodes"].append({"name": "Person", "children": [1]})
        idx = {n: i + 1 for i, n in enumerate(self.names)}
        for n in self.names:
            p = par[n]
            rel = joint_pos[n] - (joint_pos[p] if p else 0)
            node = {"name": n, "translation": [float(x) for x in rel]}
            kids = [idx[c] for c in self.names if par[c] == n]
            if kids:
                node["children"] = kids
            self.j["nodes"].append(node)
        ibm = np.zeros((len(self.names), 16), np.float32)
        for i, n in enumerate(self.names):
            m = np.eye(4)
            m[:3, 3] = -np.asarray(joint_pos[n])
            ibm[i] = m.T.reshape(-1)
        self.j["skins"].append({"joints": [idx[n] for n in self.names], "skeleton": 1,
                                "inverseBindMatrices": self._acc(ibm, "MAT4", None)})

    def _view(self, data, target=None):
        while len(self.bin) % 4:
            self.bin.append(0)
        bv = {"buffer": 0, "byteOffset": len(self.bin), "byteLength": len(data)}
        if target:
            bv["target"] = target
        self.bin += data
        self.j["bufferViews"].append(bv)
        return len(self.j["bufferViews"]) - 1

    def _acc(self, a, kind, target, bounds=False):
        ct = {"float32": 5126, "uint32": 5125, "uint16": 5123, "uint8": 5121}[a.dtype.name]
        acc = {"bufferView": self._view(a.tobytes(), target), "componentType": ct, "count": len(a), "type": kind}
        if bounds:
            acc["min"], acc["max"] = [float(x) for x in a.min(0)], [float(x) for x in a.max(0)]
        self.j["accessors"].append(acc)
        return len(self.j["accessors"]) - 1

    def texture(self, path_or_bytes, mime, uri=None):
        """Embeds a texture, or references an external file when `uri` (relative to the .glb) is given."""
        if uri:
            self.j["images"].append({"uri": uri, "mimeType": mime})
            self.j["textures"].append({"sampler": 0, "source": len(self.j["images"]) - 1})
            return len(self.j["textures"]) - 1
        data = path_or_bytes if isinstance(path_or_bytes, bytes) else open(path_or_bytes, "rb").read()
        self.j["images"].append({"bufferView": self._view(data), "mimeType": mime})
        self.j["textures"].append({"sampler": 0, "source": len(self.j["images"]) - 1})
        return len(self.j["textures"]) - 1

    def material(self, name, **gltf):
        self.j["materials"].append({"name": name, **gltf})
        return len(self.j["materials"]) - 1

    def mesh(self, name, prims):
        """prims: list of dict(pos, normal, uv, weights (n,joints), tris (m,3), material[, color (n,4)]).
        `shapes` {name: (n,3) how far each point moves, (n,3) how its normal changes, or None} become blend shapes."""
        out = []
        for p in prims:
            w = np.asarray(p["weights"])
            top = np.argsort(-w, 1)[:, :4]
            tw = np.take_along_axis(w, top, 1)
            tw = tw / tw.sum(1, keepdims=True)
            at = {"POSITION": self._acc(np.asarray(p["pos"], np.float32), "VEC3", 34962, True),
                  "NORMAL": self._acc(np.asarray(p["normal"], np.float32), "VEC3", 34962),
                  "TEXCOORD_0": self._acc(np.asarray(p["uv"], np.float32), "VEC2", 34962),
                  "JOINTS_0": self._acc(np.where(tw > 0, top, 0).astype(np.uint16), "VEC4", 34962),
                  "WEIGHTS_0": self._acc(tw.astype(np.float32), "VEC4", 34962)}
            if "tangent" in p:      # (n,4), w is the bitangent sign
                at["TANGENT"] = self._acc(np.asarray(p["tangent"], np.float32), "VEC4", 34962)
            if "color" in p:
                at["COLOR_0"] = self._acc(np.asarray(p["color"], np.float32), "VEC4", 34962)
            out.append({"attributes": at, "material": p["material"],
                        "indices": self._acc(np.asarray(p["tris"], np.uint32).reshape(-1), "SCALAR", 34963)})
            if "shapes" in p:
                out[-1]["targets"] = [{"POSITION": self._acc(np.asarray(d, np.float32), "VEC3", 34962, True),
                                       **({} if n is None else {"NORMAL": self._acc(np.asarray(n, np.float32), "VEC3", 34962)})}
                                      for d, n in p["shapes"].values()]
        self.j["meshes"].append({"name": name, "primitives": out})
        if "targets" in out[0]:
            names = list(prims[0]["shapes"])
            self.j["meshes"][-1].update(weights=[0.0] * len(names), extras={"targetNames": names})
        self.j["nodes"].append({"name": name, "mesh": len(self.j["meshes"]) - 1, "skin": 0})
        self.j["nodes"][0]["children"].append(len(self.j["nodes"]) - 1)

    def save(self, path):
        while len(self.bin) % 4:
            self.bin.append(0)
        self.j["buffers"] = [{"byteLength": len(self.bin)}]
        js = json.dumps({k: v for k, v in self.j.items() if v != []}, separators=(",", ":")).encode()
        js += b" " * (-len(js) % 4)
        with open(path, "wb") as f:
            f.write(struct.pack("<III", 0x46546C67, 2, 12 + 8 + len(js) + 8 + len(self.bin)))
            f.write(struct.pack("<II", len(js), 0x4E4F534A) + js)
            f.write(struct.pack("<II", len(self.bin), 0x004E4942) + bytes(self.bin))


def externalise(path):
    """Moves pictures inside a .glb to tex/<hash>.<ext> beside it, so detail levels and people share them."""
    import hashlib
    d = open(path, "rb").read()
    n = struct.unpack_from("<I", d, 12)[0]
    j, blob = json.loads(d[20:20 + n]), d[28 + n:]
    moved = set()
    for im in j.get("images", []):
        if "bufferView" not in im:
            continue
        k = im.pop("bufferView")
        bv = j["bufferViews"][k]
        data = blob[bv.get("byteOffset", 0):][:bv["byteLength"]]
        name = f"tex/{hashlib.sha256(data).hexdigest()[:12]}.{im.pop('mimeType').split('/')[1].replace('jpeg', 'jpg')}"
        out = os.path.join(os.path.dirname(path), name)
        os.makedirs(os.path.dirname(out), exist_ok=True)
        open(out, "wb").write(data)
        im["uri"] = name
        moved.add(k)
    new, views, at = bytearray(), [], {}
    for k, bv in enumerate(j["bufferViews"]):
        if k in moved:
            continue
        new += b"\0" * (-len(new) % 4)
        at[k] = len(views)
        views.append({**bv, "byteOffset": len(new)})
        new += blob[bv.get("byteOffset", 0):][:bv["byteLength"]]
    new += b"\0" * (-len(new) % 4)
    for a in j["accessors"]:
        a["bufferView"] = at[a["bufferView"]]
    j["bufferViews"], j["buffers"] = views, [{"byteLength": len(new)}]
    js = json.dumps(j, separators=(",", ":")).encode()
    js += b" " * (-len(js) % 4)
    with open(path, "wb") as f:
        f.write(struct.pack("<III", 0x46546C67, 2, 28 + len(js) + len(new)))
        f.write(struct.pack("<II", len(js), 0x4E4F534A) + js + struct.pack("<II", len(new), 0x004E4942) + new)
