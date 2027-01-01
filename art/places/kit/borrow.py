"""Finished models from other parts of the game, turned into place meshes so that a rack, a shelf or a wardrobe
shows the real thing and not a stand-in. Their textures are baked down to a colour at every corner.

    m.merge(gear("tool/dray_hand_tool"), at, ry(90))
"""
import functools
import io
import json
import os
import re
import struct

import numpy as np
from PIL import Image
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

from .mesh import Mesh, _rgb, open_rings, ry

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../client"))
_KIND = {5120: "i1", 5121: "u1", 5122: "<i2", 5123: "<u2", 5125: "<u4", 5126: "<f4"}
_WIDE = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}


class Model:
    """A .glb file: just enough of it to read the shapes, colours and bones."""

    def __init__(self, path):
        self.path = os.path.join(ROOT, path)
        raw = open(self.path, "rb").read()
        n = struct.unpack_from("<I", raw, 12)[0]
        self.doc, self.bin = json.loads(raw[20:20 + n]), raw[28 + n:]

    def array(self, i):
        a = self.doc["accessors"][i]
        v = self.doc["bufferViews"][a["bufferView"]]
        t, k = np.dtype(_KIND[a["componentType"]]), _WIDE[a["type"]]
        step = v.get("byteStride") or t.itemsize * k
        at = v.get("byteOffset", 0) + a.get("byteOffset", 0)
        idx = at + np.arange(a["count"])[:, None] * step + np.arange(t.itemsize * k)
        out = np.frombuffer(np.frombuffer(self.bin, np.uint8)[idx].tobytes(), t).reshape(-1, k)
        return out / np.iinfo(t).max if a.get("normalized") else out

    @functools.lru_cache(None)
    def image(self, tex):
        d = self.doc["images"][self.doc["textures"][tex]["source"]]
        if "uri" in d:
            im = Image.open(os.path.join(os.path.dirname(self.path), d["uri"]))
        else:
            v = self.doc["bufferViews"][d["bufferView"]]
            im = Image.open(io.BytesIO(self.bin[v.get("byteOffset", 0):][:v["byteLength"]]))
        return (np.asarray(im.convert("RGB")) / 255.0) ** 2.2

    def nodes(self):
        """(name, node, 4x4 to model space), parents applied."""
        out = []

        def go(i, up):
            n = self.doc["nodes"][i]
            t = np.eye(4)
            if "matrix" in n:
                t = np.array(n["matrix"], float).reshape(4, 4).T
            else:
                x, y, z, w = n.get("rotation", (0, 0, 0, 1))
                t[:3, :3] = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                                      [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                                      [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]]) * n.get("scale", (1, 1, 1))
                t[:3, 3] = n.get("translation", (0, 0, 0))
            t = up @ t
            out.append((n.get("name", ""), n, t))
            for c in n.get("children", ()):
                go(c, t)
        kids = {c for n in self.doc["nodes"] for c in n.get("children", ())}
        for i in range(len(self.doc["nodes"])):
            if i not in kids:
                go(i, np.eye(4))
        return out

    def surfaces(self, only=None):
        """Every surface as a dict: node, material (its record), pos, nrm, uv, color (linear), idx, and arm (0..1) on people."""
        for name, node, t in self.nodes():
            if "mesh" not in node or (only and name not in only):
                continue
            if "skin" in node:  # skinned shapes are already in model space
                t = np.eye(4)
                bones = [self.doc["nodes"][j]["name"] for j in self.doc["skins"][node["skin"]]["joints"]]
            for q in self.doc["meshes"][node["mesh"]]["primitives"]:
                a = q["attributes"]
                mat = self.doc["materials"][q["material"]]
                p, n = self.array(a["POSITION"]) @ t[:3, :3].T + t[:3, 3], self.array(a["NORMAL"]) @ np.linalg.inv(t[:3, :3])
                uv = self.array(a["TEXCOORD_0"]).astype(float) if "TEXCOORD_0" in a else np.zeros((len(p), 2))
                pbr = mat.get("pbrMetallicRoughness", {})
                c = np.ones((len(p), 3))
                if "COLOR_0" in a:
                    c = np.asarray(self.array(a["COLOR_0"])[:, :3], float)
                elif "baseColorTexture" in pbr:
                    im = self.image(pbr["baseColorTexture"]["index"])
                    h, w = im.shape[:2]
                    c = im[(uv[:, 1] * h).astype(int) % h, (uv[:, 0] * w).astype(int) % w] * pbr.get("baseColorFactor", (1, 1, 1, 1))[:3]
                out = {"node": name, "material": mat, "pos": p, "uv": uv, "color": c, "idx": self.array(q["indices"]).reshape(-1, 3),
                       "nrm": n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)}
                if "JOINTS_0" in a:
                    j, w = self.array(a["JOINTS_0"]).astype(int), self.array(a["WEIGHTS_0"]).astype(float)
                    far = np.array([re.match("upperarm|lowerarm|hand|index|middle|ring|pinky|thumb", b) is not None for b in bones])
                    out["arm"] = (w * far[j]).sum(1) / np.maximum(w.sum(1), 1e-9)
                yield out


@functools.lru_cache(None)
def _looks():
    """Gear models carry only the names of their looks: colour, metal and roughness are in the game's own list."""
    src = open(os.path.join(ROOT, "gear/gear_look.gd")).read()
    row = r'"(\w+)": \["\w+", "([0-9a-f]{6})", ([\d.]+), ([\d.]+)'
    return {n: ("#" + c, float(m), float(r)) for n, c, m, r in re.findall(row, src)}


STEEL = _rgb("#A3A7A9")


@functools.lru_cache(None)
def gear(name, nodes=None):
    """A weapon, tool or piece of armour from client/assets/gear, e.g. "tool/dray_hand_tool"."""
    m = Mesh()
    for s in Model(f"assets/gear/{name}.glb").surfaces(nodes):
        look = s["material"]["name"]
        color, metal, rough = _looks()[look]
        c = _rgb(color)  # the models' own corner colours are masks for wear, not paint
        if look in ("readout", "lamp"):
            m.add("screen_ink", s["pos"], s["nrm"], s["uv"], s["idx"], 0.8)
        elif metal >= 0.5:
            m.add("steel_satin", s["pos"], s["nrm"], s["uv"], s["idx"], np.minimum(c / STEEL, 1))
        else:
            m.add("enamel" if rough < 0.3 else "plastic", s["pos"], s["nrm"], s["uv"], s["idx"], c)
    return m


@functools.lru_cache(None)
def crate(color="green", detail=0, docket=None):
    """The game's cargo crate, 0.6 m, standing on y = 0 with its straps. `color`: green, orange or white.
    `docket`, 0 to 5, says what is in it on the plates at both ends, which are blank without one."""
    m = Mesh()
    for s in Model(f"assets/cargo/crate/crate_out_lod{detail}.glb").surfaces((f"crate_{color}", "straps")):
        m.add("plastic", s["pos"], s["nrm"], s["uv"], s["idx"], s["color"])
    for way in (0, 180) if docket is not None else ():
        m.printed("goods", f"crate_{docket % 6}", at=ry(way) @ np.array([0, 0.34, 0.2654]), rot=ry(way), hold="flat", scale=0.72, shadow=False)
    return m


@functools.lru_cache(None)
def ship(name, length):
    """A ship as a desk model, `length` metres long, nose to -Z, centred, its lowest part at y = 0."""
    out = [s for s in Model(f"assets/ships/{name}/{name}_out_lod2.glb").surfaces()]
    allp = np.vstack([s["pos"] for s in out])
    lo, hi = allp.min(0), allp.max(0)
    k, mid = length / (hi[2] - lo[2]), np.array([(lo[0] + hi[0]) / 2, lo[1], (lo[2] + hi[2]) / 2])
    m = Mesh()
    for s in out:
        plain = {"glass": 0.02, "throat": 0.03, "paint": "#D9D5CB", "tile": 0.05, "tilegrey": 0.2, "lining": 0.3}  # big painted skins have no detail at this size
        if name not in ("tern", "wren"):
            del plain["paint"]  # but patchwork and bone plates show
        m.add("enamel", (s["pos"] - mid) * k, s["nrm"], s["uv"], s["idx"], plain.get(s["material"]["name"], s["color"]))
    for p, c, way in list(open_rings(np.concatenate([q[i] for q, _, _, _, i in m.parts["enamel"]]))):  # seen from far off a pipe needs no end, but here it does
        side = p[0] - c
        side = side - (side @ way) * way
        up = np.cross(way, side)
        p = p[np.argsort(np.arctan2((p - c) @ up, (p - c) @ side))]
        m.add("enamel", p, np.tile(way, (len(p), 1)), np.zeros((len(p), 2)), np.array([(0, i, i + 1) for i in range(1, len(p) - 1)]), 0.1)
    return m


@functools.lru_cache(None)
def garment(body="m", dye="#4C5A66", part="coverall", detail=1):
    """Work clothes as they hang: the collar's back at the origin, 1.45 m down to the cuffs, front to -Z, sleeves by the sides.
    part: "coverall", or "jacket" (cut at the belt)."""
    m = Mesh()
    lod = f"_lod{detail}" if detail else ""
    model = Model(f"assets/character/work_body_{body}{lod}.glb")
    node = {n: t for n, _, t in model.nodes()}
    joint = node["upperarm_r"][:3, 3]
    top = max(s["pos"][:, 1].max() for s in model.surfaces(("coverall",)))
    for s in model.surfaces(("coverall",)):
        p, n, side = s["pos"].astype(float).copy(), s["nrm"].copy(), np.where(s["pos"][:, 0] < 0, -1.0, 1.0)
        # let the arms fall: turn about each shoulder by as much as the arm bones hold each corner
        a = np.radians(27) * s["arm"] * side
        d = p - joint * np.stack([side, side * 0 + 1, side * 0 + 1], 1)
        x, y = d[:, 0] * np.cos(a) + d[:, 1] * np.sin(a), -d[:, 0] * np.sin(a) + d[:, 1] * np.cos(a)
        p[:, 0] += x - d[:, 0]
        p[:, 1] += y - d[:, 1]
        fwd = s["arm"] * np.clip(joint[1] - 0.12 - p[:, 1], 0, 1)
        p[:, 2] += 0.55 * fwd  # elbows straighten
        n[:, :2] = np.stack([n[:, 0] * np.cos(a) + n[:, 1] * np.sin(a), -n[:, 0] * np.sin(a) + n[:, 1] * np.cos(a)], 1)
        # nobody inside: flatter, narrower, with soft folds
        low = np.clip((1.05 - p[:, 1]) / 0.5, 0, 1)
        z0 = -0.03
        p[:, 2] = z0 + (p[:, 2] - z0) * (0.62 - 0.12 * low)
        p[:, 0] *= 0.94 - 0.16 * low
        p += n * (0.006 * np.sin(p[:, 0] * 46 + 2 * np.sin(p[:, 1] * 6)) * np.clip((1.45 - p[:, 1]) * 3, 0, 1))[:, None]
        n[:, 2] *= 1.5
        n /= np.linalg.norm(n, axis=1, keepdims=True)
        idx = s["idx"]
        if part == "jacket":
            keep = (p[idx][:, :, 1] > 0.93).any(1) | (s["arm"][idx] > 0.5).all(1)
            idx = idx[keep]
            hem = np.unique(idx)
            hem = hem[(p[hem, 1] < 0.93) & (s["arm"][hem] < 0.5)]
            p[hem, 1] = 0.93  # a straight hem
        lum = s["color"].mean(1, keepdims=True)
        lum = np.clip(lum / max(np.median(lum), 1e-3), 0.55, 1.5) ** 0.5
        c = np.clip(_rgb(dye) * (lum if s["material"]["name"] == "suit" else 0.45), 0, 1)
        m.add("work_cloth", p - (0, top, 0), n, s["uv"], idx, c)
    return m


@functools.lru_cache(None)
def boots(detail=1):
    """Two work boots side by side on y = 0, toes to -Z."""
    m = Mesh()
    for s in Model(f"assets/character/work_body_m_lod{detail}.glb").surfaces(("boots",)):
        p = s["pos"].astype(float).copy()
        side = np.where(p[:, 0] < 0, -1.0, 1.0)
        a = np.radians(-9) * side  # feet turn out on a person; a pair on the floor stands straight
        x, z = p[:, 0] - 0.2 * side, p[:, 2] + 0.05
        p[:, 0], p[:, 2] = x * np.cos(a) - z * np.sin(a) + 0.075 * side, x * np.sin(a) + z * np.cos(a)
        p[:, 1] -= p[:, 1].min()
        idx = s["idx"]
        t = p[idx]
        n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
        size = np.linalg.norm(n, axis=1)
        # On a person the leg goes in at the top, and a lid shuts it.
        lid = (t[:, :, 1].min(1) > p[:, 1].max() - 0.06) & ((np.abs(n[:, 1]) > 0.8 * size) | (size < 1e-9))
        idx = idx[~lid]
        _, v = np.unique(np.round(p * 1e4), axis=0, return_inverse=True)
        v = v.reshape(-1)[idx]
        _, lab = connected_components(coo_matrix((np.ones(2 * len(v)), (np.r_[v[:, 0], v[:, 1]], np.r_[v[:, 1], v[:, 2]])), (v.max() + 1,) * 2), False)
        big = np.bincount(lab[v[:, 0]])
        part = lab[v[:, 0]]
        wide = np.array([np.ptp(p[idx[part == k]].reshape(-1, 3), axis=0).max() if big[k] else 0 for k in range(len(big))])
        idx = idx[(big[part] > 24) & (wide[part] > 0.04)]  # the coarse model leaves lace ends, and the middle of the lid, in the air
        m.add("work_boot", p, s["nrm"], s["uv"], idx, s["color"])
        for side in (-1, 1):
            _open_top(m, p[idx].reshape(-1, 3), side)
    return m


def _open_top(m, p, side, n=28):
    """A stitched edge round the top of a boot, and the lining down inside it."""
    p = p[p[:, 0] * side > 0]
    p = p[p[:, 1] > p[:, 1].max() - 0.045]
    c = (p.min(0) + p.max(0)) / 2
    a = 2 * np.pi * np.arange(n) / n
    d = np.column_stack([np.cos(a), np.sin(a)])
    flat = p[:, [0, 2]] - c[[0, 2]]
    r = (flat @ d.T).max(0)                      # how far the shaft reaches each way, so the outline is that of its hull
    edge = np.empty((n, 2))
    for k in range(n):                            # the corner where two neighbouring edges meet
        q = (k + 1) % n
        edge[k] = np.linalg.solve(np.array([d[k], d[q]]), [r[k], r[q]])
    y = p[:, 1].max() - 0.004
    ring = lambda s, yy: np.column_stack([c[0] + edge[:, 0] * s, np.full(n, yy), c[2] + edge[:, 1] * s])
    top = ring(0.96, y)
    m.tube("leather", np.vstack([top, top[:1]]), 0.0055, 6, color="#4A3626")
    out = np.column_stack([d[:, 0], np.zeros(n), d[:, 1]])  # a padded collar under the edge
    k, q = np.arange(n), (np.arange(n) + 1) % n
    collar = np.vstack([ring(0.99, y + 0.002), ring(1.06, y - 0.012), ring(1.06, y - 0.04), ring(0.98, y - 0.052)])
    idx = np.vstack([np.vstack([np.column_stack([j * n + k, j * n + n + q, j * n + q]), np.column_stack([j * n + k, j * n + n + k, j * n + n + q])]) for j in range(3)])
    u, v, w = collar[idx[0]]
    if np.cross(v - u, w - u) @ out[0] < 0:
        idx = idx[:, ::-1]
    nrm = np.vstack([out + (0, 1, 0), out + (0, 0.3, 0), out - (0, 0.3, 0), out - (0, 1, 0)])
    m.add("leather", collar, nrm / np.linalg.norm(nrm, axis=1, keepdims=True), np.column_stack([np.tile(k / n, 4), np.repeat(np.arange(4) / 8, n)]), idx, _rgb("#6B5240"))
    walls = [ring(0.95, y), ring(0.86, y - 0.07), ring(0.8, y - 0.17), ring(0.01, y - 0.18)]
    k, q = np.arange(n), (np.arange(n) + 1) % n
    idx = np.vstack([np.vstack([np.column_stack([j * n + k, j * n + q, j * n + n + q]), np.column_stack([j * n + k, j * n + n + q, j * n + n + k])]) for j in range(3)])
    inward = np.column_stack([-d[:, 0], np.full(n, 0.2), -d[:, 1]])
    nrm = np.vstack([inward, inward, inward, np.tile([0.0, 1.0, 0.0], (n, 1))])
    dark = np.repeat([0.5, 0.2, 0.06, 0.03], n)[:, None] * _rgb("#B49A78")
    pos = np.vstack(walls)
    a, b, e = pos[idx[0]]
    if np.cross(b - a, e - a) @ inward[0] < 0:
        idx = idx[:, ::-1]
    m.add("cloth", pos, nrm / np.linalg.norm(nrm, axis=1, keepdims=True), np.column_stack([np.tile(k / n, 4), np.repeat(np.arange(4) / 4, n)]), idx, dark)
