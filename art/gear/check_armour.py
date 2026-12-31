"""Checks on the exported armour: pieces of different slots must not pass through each other, whoever made
them, and each maker must be recognisable from its outline alone.

    python art/gear/check_armour.py [clip] [outline]
"""
import itertools
import json
import math
import struct
import sys
from multiprocessing import Pool
from pathlib import Path

import bpy  # noqa: F401  first: it provides mathutils
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parents[2] / "client" / "assets" / "gear" / "armour"
MAKERS = ("harrow", "ostrell", "reefwright", "calloway", "dray")
WEIGHTS = ("light", "medium", "heavy")
SLOTS = ("helmet", "chest", "arms", "legs", "boots", "pack")
# Slots that can reach each other.
NEAR = [("helmet", "chest"), ("helmet", "arms"), ("helmet", "pack"), ("chest", "arms"), ("chest", "legs"), ("chest", "pack"), ("arms", "pack"),
        ("arms", "boots"), ("legs", "boots"), ("legs", "pack")]
# How far one piece may sink into another before it shows, in metres.
SINK = 0.005


def load(name):
    """Corners and triangles in game axes: x right, y up, -z forward."""
    data = (HERE / f"{name}.glb").read_bytes()
    size = struct.unpack("<I", data[12:16])[0]
    doc, blob = json.loads(data[20:20 + size]), data[28 + size:]

    def read(index):
        a = doc["accessors"][index]
        v = doc["bufferViews"][a["bufferView"]]
        kind = {5126: "<f4", 5125: "<u4", 5123: "<u2", 5121: "<u1"}[a["componentType"]]
        wide = {"SCALAR": 1, "VEC3": 3}[a["type"]]
        start = v.get("byteOffset", 0) + a.get("byteOffset", 0)
        return np.frombuffer(blob, kind, a["count"] * wide, start).reshape(-1, wide)

    corners, faces, base = [], [], 0
    stack = [(n, np.zeros(3)) for n in doc["scenes"][0]["nodes"]]
    while stack:
        i, at = stack.pop()
        node = doc["nodes"][i]
        at = at + np.array(node.get("translation", (0, 0, 0)))
        stack += [(c, at) for c in node.get("children", ())]
        if "mesh" in node:
            for part in doc["meshes"][node["mesh"]]["primitives"]:
                p = read(part["attributes"]["POSITION"]) + at
                corners.append(p)
                faces.append(read(part["indices"]).reshape(-1, 3).astype(int) + base)
                base += len(p)
    return np.concatenate(corners), np.concatenate(faces)


def plugged(a, b, p):
    """Air hoses are meant to seat in the front of the chest."""
    return (a, b) == ("chest", "pack") and 0.03 < abs(p[0]) < 0.13 and 1.10 < p[1] < 1.25 and p[2] < -0.10


def clip():
    meshes, trees = {}, {}
    for m, w, s in itertools.product(MAKERS, WEIGHTS, SLOTS):
        v, f = load(f"{m}_{w}_{s}")
        meshes[m, w, s] = v, f
        trees[m, w, s] = BVHTree.FromPolygons(v.tolist(), f.tolist())
    bad = []
    for a, b in NEAR:
        for one, two in itertools.product(itertools.product(MAKERS, WEIGHTS), repeat=2):
            hits = trees[(*one, a)].overlap(trees[(*two, b)])
            if not hits:
                continue
            depth, where = 0.0, None
            for (v, f), other, col in ((meshes[(*one, a)], trees[(*two, b)], 0), (meshes[(*two, b)], trees[(*one, a)], 1)):
                for i in np.unique(f[[h[col] for h in hits]]):
                    near, normal, _, far = other.find_nearest(v[i].tolist(), 0.06)
                    if near and far > depth and (near - Vector(v[i].tolist())).dot(normal) > 0.7 * far and not plugged(a, b, v[i]):
                        depth, where = far, v[i]
            if depth > SINK:
                bad.append((a, b, "_".join(one), "_".join(two), depth, where))
    for a, b in NEAR:
        mine = [x for x in bad if x[:2] == (a, b)]
        print(f"{a} and {b}: {len(mine)} of 225 pairs pass through each other")
        for side in (2, 3):
            counts = {}
            for x in mine:
                counts.setdefault(x[side], []).append(x)
            for name, xs in sorted(counts.items(), key=lambda kv: -len(kv[1]))[:5]:
                c = np.mean([np.abs(x[5]) for x in xs], axis=0)
                print(f"    {name} {(a, b)[side - 2]}: {len(xs)}, up to {max(x[4] for x in xs) * 1000:.0f} mm, near x {c[0]:.2f} up {c[1]:.2f} back {np.mean([x[5][2] for x in xs]):.2f}")
    return len(bad)


def outline(points, faces, yaw, tall=64):
    """Black shape of a person seen level from one side, `tall` pixels high."""
    c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    x = points[:, 0] * c + points[:, 2] * s
    big = tall * 4
    px = np.stack([x / 1.95 * big + big / 2, big - 4 - points[:, 1] / 1.95 * big], 1)
    im = Image.new("L", (big, big))
    draw = ImageDraw.Draw(im)
    for t in px[faces]:
        draw.polygon([tuple(p) for p in t], fill=255)
    return np.asarray(im.resize((tall, tall), Image.BOX)) / 255.0


def recognise():
    """Each set is seen from angles it was not learned at, on the same plain body, and must be matched to its maker."""
    body = load("stand_in_dray")
    known, asked, jobs = [], [], []
    for m, w in itertools.product(MAKERS, WEIGHTS):
        v, f = [body[0]], [body[1]]
        for s in SLOTS:
            p, q = load(f"{m}_{w}_{s}")
            f.append(q + sum(map(len, v)))
            v.append(p)
        v, f = np.concatenate(v), np.concatenate(f)
        for yaw in range(0, 360, 45):
            jobs.append((known, (m, w), (v, f, yaw)))
        for yaw in (12, 78, 168, 282, 348):
            jobs.append((asked, (m, w, yaw), (v, f, yaw)))
    with Pool(4) as pool:
        for (into, name, _), shape in zip(jobs, pool.starmap(outline, [j[2] for j in jobs])):
            into.append((*name, shape))
    wrong = 0
    for m, w, yaw, shape in asked:
        best = min(known, key=lambda k: np.abs(k[2] - shape).sum())
        if best[0] != m:
            wrong += 1
            print(f"    {m} {w} from {yaw} degrees was taken for {best[0]} {best[1]}")
    print(f"outlines: {wrong} of {len(asked)} matched to the wrong maker")
    sheet = np.concatenate([np.concatenate([k[2] for k in known[i * 24:i * 24 + 24:4]], 1) for i in range(5)], 0)
    Image.fromarray((255 - sheet * 255).astype("uint8")).resize((384 * 3, 320 * 3)).save("/tmp/outlines.png")
    return wrong


if __name__ == "__main__":
    want = sys.argv[1:] or ["clip", "outline"]
    faults = (clip() if "clip" in want else 0) + (recognise() if "outline" in want else 0)
    sys.exit(1 if faults else 0)
