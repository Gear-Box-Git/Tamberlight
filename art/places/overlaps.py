"""Finds floors that lie in the same place, which flicker or show through each other.

    python -m art.places.overlaps vantry harrow_depot ...

Looks down on every place in 10 cm steps and lists where two level faces of different materials lie within 4 mm of each other
with nothing on top of them."""
import json
import sys

import numpy as np

from .kit.place import OUT

STEP, SAME, COVER, REACH = 0.1, 0.004, 1.5, 180.0
QUIET = {"glass", "water"}


def _load(name):
    """{node: [(material, points, triangles)]} of a .glb this kit wrote."""
    import struct
    raw = open(f"{OUT}/{name}.glb", "rb").read()
    n = struct.unpack("<I", raw[12:16])[0]
    d, blob = json.loads(raw[20:20 + n]), raw[28 + n:]

    def read(i):
        a = d["accessors"][i]
        v = d["bufferViews"][a["bufferView"]]
        kind = {5126: np.float32, 5125: np.uint32, 5123: np.uint16, 5121: np.uint8, 5122: np.int16, 5120: np.int8}[a["componentType"]]
        wide = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}[a["type"]]
        at, step = v.get("byteOffset", 0) + a.get("byteOffset", 0), v.get("byteStride", 0) or wide * kind().nbytes
        got = np.ndarray((a["count"], wide), kind, blob, at, (step, kind().nbytes))
        return np.array(got)

    out = {}
    for node in d["nodes"]:
        if "mesh" in node:
            out[node["name"]] = [(d["materials"][p["material"]]["name"], read(p["attributes"]["POSITION"]).astype(float), read(p["indices"]).reshape(-1, 3).astype(int),
                                  read(p["attributes"]["NORMAL"]).astype(float)) for p in d["meshes"][node["mesh"]]["primitives"]]
    return out


def level(parts, turn=np.eye(3), at=np.zeros(3)):
    """The level faces that look up: (material, corners)."""
    for mat, p, tri, nrm in parts:
        q, n = p @ turn.T + at, nrm @ turn.T
        c = q[tri]
        flat = (np.ptp(c[..., 1], axis=1) < 0.003) & (n[tri][..., 1].mean(1) > 0.9 * np.linalg.norm(n[tri], axis=2).mean(1))
        if flat.any():
            yield mat, c[flat]


def spots(faces):
    """All 10 cm steps under each triangle: cell x, cell z, height, number of its piece."""
    out = []
    for k, (_, tris) in enumerate(faces):
        p2 = tris[..., [0, 2]]
        lo, hi = np.ceil(p2.min(1) / STEP - 0.37), np.floor(p2.max(1) / STEP - 0.37)
        for t in tris[(hi >= lo).all(1) & (np.abs(p2).max((1, 2)) < REACH)]:  # most are too small to hold a point
            a, b, c = t[:, [0, 2]]
            lo, hi = np.ceil(np.minimum(np.minimum(a, b), c) / STEP - 0.37), np.floor(np.maximum(np.maximum(a, b), c) / STEP - 0.37)
            x, z = np.meshgrid(np.arange(lo[0], hi[0] + 1), np.arange(lo[1], hi[1] + 1))
            p = (np.stack([x.ravel(), z.ravel()], 1) + 0.37) * STEP
            side = [(v - u)[0] * (p - u)[:, 1] - (v - u)[1] * (p - u)[:, 0] for u, v in ((a, b), (b, c), (c, a))]
            on = (np.min(side, 0) >= 0) | (np.max(side, 0) <= 0)
            if on.any():
                out.append(np.column_stack([x.ravel()[on], z.ravel()[on], np.full(on.sum(), t[:, 1].mean()), np.full(on.sum(), k)]))
    return np.vstack(out) if out else np.zeros((0, 4))


def find(place):
    """[(area in m2, middle, material and piece, material and piece)], largest first."""
    d = json.load(open(f"{OUT}/{place}.json"))
    kits, faces, names = {}, [], []
    parent = d["groups"]  # stand-ins for ground and ships that are not there in the game
    if d["own"]:
        for node, parts in _load(place).items():
            if d["how"].get(node, {}).get("shadow") == "only" or parent.get(node, "").startswith("standin"):
                continue
            for f in level(parts):
                faces.append(f), names.append((f[0], node))
    for s in d["instances"]:
        if s["group"].startswith("standin"):
            continue
        mesh = kits.setdefault(s["kit"], None) or _load(s["kit"])
        kits[s["kit"]] = mesh
        for i, f in enumerate(s["xf"]):
            f = np.array(f, float)
            for g in level(mesh[s["piece"]], f[:9].reshape(3, 3).T, f[9:12]):
                faces.append(g), names.append((g[0], s["piece"], i))
    q = spots(faces)
    q = q[np.lexsort((q[:, 2], q[:, 1], q[:, 0]))]
    here = (q[1:, :2] == q[:-1, :2]).all(1)
    gap = q[1:, 2] - q[:-1, 2]
    above = np.append(np.where(here, gap, np.inf), np.inf)       # from each to the next one up
    top = above[1:]                                              # over the upper one of a pair
    hits = here & (gap < SAME) & ((top > COVER) | (top < SAME))
    found = {}
    for i in np.flatnonzero(hits):
        a, b = int(q[i, 3]), int(q[i + 1, 3])
        if a == b or names[a][0] == names[b][0] or names[a][0] in QUIET or names[b][0] in QUIET:
            continue
        found.setdefault((min(a, b), max(a, b)), []).append(q[i, [0, 2, 1]] * (STEP, 1, STEP))
    return sorted(((len(v) * STEP ** 2, np.mean(v, 0), names[a][:2], names[b][:2]) for (a, b), v in found.items()), key=lambda r: -r[0])


if __name__ == "__main__":
    for place in sys.argv[1:]:
        rows = [r for r in find(place) if r[0] >= 0.03]
        print(f"{place}: {len(rows)} overlaps, {sum(r[0] for r in rows):.1f} m2")
        for area, at, a, b in rows[:25]:
            print(f"  {area:6.2f} m2 near {np.round(at, 2).tolist()}: {a[0]} of {a[1]} and {b[0]} of {b[1]}")
