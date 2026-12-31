"""Checks armour on the game's own people in hard poses: cloth coming through plates, and plates of one set
passing through each other when joints bend.

    godot --headless --path client -s res://gear/dev/poses.gd -- /tmp/poses.json
    python art/gear/check_worn.py /tmp/poses.json [body ...]
"""
import json
import os
import struct
import sys
from multiprocessing import Pool
from pathlib import Path

import bpy  # noqa: F401  first: it provides mathutils
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

ROOT = Path(__file__).resolve().parents[2]
ARMOUR = ROOT / "client" / "assets" / "gear" / "armour"
PEOPLE = Path(os.environ.get("CHARACTERS", ROOT / "client" / "assets" / "character"))
SETS = [(m, w) for m in ("harrow", "ostrell", "reefwright", "calloway", "dray") for w in ("light", "medium", "heavy")] + [("ostrell", "powered")]
SLOTS = ("helmet", "chest", "arms", "legs", "boots", "pack")
# Cloth may stand this far proud of the outside of a plate, and plates may sink this far into each other, in metres.
CLOTH, PLATE = 0.004, 0.012
KIND = {5126: "<f4", 5125: "<u4", 5123: "<u2", 5121: "<u1"}
WIDE = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}


def glb(path):
    data = path.read_bytes()
    size = struct.unpack("<I", data[12:16])[0]
    doc, blob = json.loads(data[20:20 + size]), data[28 + size:]

    def read(index):
        a = doc["accessors"][index]
        v = doc["bufferViews"][a["bufferView"]]
        kind, wide = np.dtype(KIND[a["componentType"]]), WIDE[a["type"]]
        start, step = v.get("byteOffset", 0) + a.get("byteOffset", 0), v.get("byteStride", 0) or kind.itemsize * wide
        rows = np.frombuffer(blob[start:start + step * a["count"]].ljust(step * a["count"], b"\0"), np.uint8).reshape(-1, step)
        out = rows[:, :kind.itemsize * wide].copy().view(kind).astype(float)
        return out / np.iinfo(kind).max if a.get("normalized") else out
    return doc, read


def square(flat):
    return np.vstack([np.array(flat).reshape(3, 4), (0, 0, 0, 1)])


def soft(body):
    """The pressure suit and gloves, ready to bend."""
    doc, read = glb(PEOPLE / f"suit_dray_{body}.glb")
    out, base = [[], [], [], []], 0
    skin = doc["skins"][0]
    binds = read(skin["inverseBindMatrices"]).reshape(-1, 4, 4).transpose(0, 2, 1)
    for node in doc["nodes"]:
        if node.get("name") in ("suit_pressure", "gloves"):
            for part in doc["meshes"][node["mesh"]]["primitives"]:
                at = part["attributes"]
                p = read(at["POSITION"])
                for held, new in zip(out, (np.c_[p, np.ones(len(p))], read(at["JOINTS_0"]).astype(int), read(at["WEIGHTS_0"]), read(part["indices"]).reshape(-1, 3).astype(int) + base)):
                    held.append(new)
                base += len(p)
    names = [doc["nodes"][j]["name"] for j in skin["joints"]]
    return [np.concatenate(o) for o in out], names, binds


def hard(maker, weight, slot):
    doc, read = glb(ARMOUR / f"{maker}_{weight}_{slot}.glb")
    out = []
    for node in doc["nodes"]:
        if "mesh" in node:
            p, n, f, base = [], [], [], 0
            for part in doc["meshes"][node["mesh"]]["primitives"]:
                p.append(read(part["attributes"]["POSITION"]))
                n.append(read(part["attributes"]["NORMAL"]))
                f.append(read(part["indices"]).reshape(-1, 3).astype(int) + base)
                base += len(p[-1])
            out.append((node["name"], np.concatenate(p), np.concatenate(n), np.concatenate(f)))
    return out


def tree(p, f):
    return BVHTree.FromPolygons(p.tolist(), f.tolist())


def buried(p, n, other, limit, reach):
    """Which corners facing the same way as a surface nearby lie under it."""
    out = np.zeros(len(p))
    for i, (v, face) in enumerate(zip(p.tolist(), n)):
        q, normal, _, far = other.find_nearest(Vector(v), reach)
        if q is not None:
            depth = (q - Vector(v)).dot(normal)
            if depth > limit and normal.dot(Vector(face)) > 0.5:
                out[i] = depth
    return out


def person(job):
    body, fit = job
    (p, joints, weights, faces), names, binds = soft(body)
    bad, before = [], {}
    for pose, bones in fit["poses"].items():
        skin = np.stack([square(bones[n]) @ b for n, b in zip(names, binds)])
        bent = np.einsum("vj,vjab,vb->va", weights, skin[joints], p)[:, :3]
        cloth = tree(bent, faces)
        for maker, weight in SETS:
            worn = []
            for slot in SLOTS:
                for part, v, n, f in hard(maker, weight, slot):
                    bone, at = fit["place"][slot if slot in ("helmet", "pack") else ""][part]
                    m = square(bones[bone]) @ square(at)
                    v2 = v @ m[:3, :3].T + m[:3, 3]
                    n2 = n @ np.linalg.inv(m[:3, :3])
                    n2 /= np.linalg.norm(n2, axis=1)[:, None]
                    worn.append((slot, part, v2, n2, f))
                    under = buried(v2, n2, cloth, CLOTH, 0.04)
                    # What is tucked in at rest is meant to be; past that, only what bending buries counts.
                    share = (under > 0).mean() - before.get((maker, weight, slot, part), 0.0)
                    if pose == "rest":
                        before[maker, weight, slot, part] = share
                    if share > 0.03:
                        w = v2[under.argmax()]
                        bad.append(("cloth", body, pose, f"{maker}_{weight}_{slot}", part, share, under.max(), w))
            trees = [tree(v, f) for _, _, v, _, f in worn]
            for i in range(len(worn)):
                for j in range(i):
                    a, b = worn[i], worn[j]
                    if a[1] == b[1]:
                        continue  # same bone: check_armour.py looks at those
                    hits = trees[i].overlap(trees[j])
                    if len(hits) < 4:
                        continue
                    ia, ib = (np.unique(w[4][[h[k] for h in hits]]) for k, w in enumerate((a, b)))
                    da, db = (_sunk(x[2][ids], t) for x, ids, t in ((a, ia, trees[j]), (b, ib, trees[i])))
                    deep, w = max((d.max(), x[2][ids[d.argmax()]].tolist()) for d, ids, x in ((da, ia, a), (db, ib, b)))
                    if deep > PLATE:
                        bad.append(("plate", body, pose, f"{maker}_{weight}_{a[0]}", f"{a[1]} into {b[0]} {b[1]}", len(hits) / 1000, deep, w))
    return bad


def _sunk(points, other):
    out = np.zeros(len(points))
    for i, v in enumerate(points.tolist()):
        q, normal, _, _ = other.find_nearest(Vector(v))
        out[i] = max(0.0, (q - Vector(v)).dot(normal))
    return out


def main():
    fits = json.loads(Path(sys.argv[1]).read_text())
    jobs = [(b, f) for b, f in fits.items() if not sys.argv[2:] or b in sys.argv[2:]]
    with Pool() as pool:
        bad = [row for rows in pool.imap(person, jobs) for row in rows]
    for kind, when in (("cloth", "rest"), ("cloth", "moving"), ("plate", "all")):
        rows = sorted((r for r in bad if r[0] == kind and (when == "all" or (r[2] == "rest") == (when == "rest"))), key=lambda r: -r[5 if kind == "cloth" else 6])
        print(f"{kind}, {when}: {len(rows)} found")
        for r in rows[:int(os.environ.get("ROWS", 40))]:
            print("  %-7s %-6s %-26s %-34s share %.3f deep %4.0f mm at %.2f %.2f %.2f" % (*r[1:6], r[6] * 1000, *r[7]))


if __name__ == "__main__":
    main()
