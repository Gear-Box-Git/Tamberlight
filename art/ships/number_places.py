#!/usr/bin/env python3
"""Finds where a player's own number goes on each side of every ship: python3 art/ships/number_places.py [ships]

Writes client/assets/ships/numbers.json. Each place is [x, y, z, the way it faces (3), height, depth], in game axes.
Run it after a ship's outside has changed. It looks for the largest flat piece of skin that nothing stands on and no door
or flap is part of. Where the maker has a number of their own, AT says so, and the plate covers that.
"""
import json
import os
import struct
import sys

import numpy as np

SHIPS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "client", "assets", "ships")
WIDE = 2.0                                            # the plate is twice as wide as high, as in client/ships/ship_paint.gd
SKIN = {"paint", "palette", "harrow_yellow", "harrow_grey", "bone", "armour", "armourdark", "composite", "copperskin"}
# ship: (side, z, y, height) of each plate's middle, for a maker's number that has to be covered. -1 is the left side.
AT = {
    "tern": [(-1, -1.6, -.05, .8), (1, 1.4, -.05, .8), (-1, -19.6, .10, .32), (1, -19.6, .10, .32), (-1, 14.05, 3.18, .5), (1, 14.05, 3.18, .5)],
    "tern_cargo": [(-1, -6.5, -.05, .8), (1, -6.5, -.05, .8), (-1, -19.6, .10, .32), (1, -19.6, .10, .32), (-1, 14.05, 3.18, .5), (1, 14.05, 3.18, .5)],
    "tern_medical": [(-1, -1.6, -.05, .8), (1, -6.5, -.05, .8), (-1, -19.6, .10, .32), (1, -19.6, .10, .32), (-1, 14.05, 3.18, .5), (1, 14.05, 3.18, .5)],
    "tern_escort": [(-1, -6.5, -.05, .8), (1, -6.5, -.05, .8), (-1, -19.6, .10, .32), (1, -19.6, .10, .32), (-1, 14.05, 3.18, .5), (1, 14.05, 3.18, .5)],
    "wren": [(-1, -.3, -.52, .5), (1, -.15, -.52, .5), (-1, -5.35, -.44, .28), (1, -5.35, -.44, .28), (-1, 5.03, 1.70, .34), (1, 5.03, 1.70, .34)],
    "mastiff": [(-1, -7.5, -1, 1.5), (1, -7.5, -1, 1.5), (-1, 7.7, -1, 1.5), (1, 7.7, -1, 1.5)],
    "arc_44": [(-1, -2.37, .16, .76), (1, -2.37, .16, .76)],
    "relay": [(-1, -3.9, .10, 1.1), (1, -3.9, .10, 1.1)],
    "meridian": [(-1, -24.8, -.25, 2.2), (1, -24.8, -.25, 2.2)],
    "magpie": [(-1, 10.3, .25, 1.2), (1, 10.3, .25, 1.2)],
}


def parts(path):
    """Each part's name, its triangles in ship axes, and whether each is skin."""
    data = open(path, "rb").read()
    n = struct.unpack("<I", data[12:16])[0]
    g, body = json.loads(data[20:20+n]), data[28+n:]

    def read(i):
        a = g["accessors"][i]
        v = g["bufferViews"][a["bufferView"]]
        kind = {5126: np.float32, 5123: np.uint16, 5125: np.uint32}[a["componentType"]]
        k = {"SCALAR": 1, "VEC3": 3}[a["type"]]
        at = v.get("byteOffset", 0)+a.get("byteOffset", 0)
        return np.frombuffer(body, kind, a["count"]*k, at).reshape(-1, k)

    def walk(i, at, name):
        node = g["nodes"][i]
        at = at+np.array(node.get("translation", (0, 0, 0)))
        name = node.get("name", name)
        if "mesh" in node:
            for p in g["meshes"][node["mesh"]]["primitives"]:
                t = (read(p["attributes"]["POSITION"])+at)[read(p["indices"])[:, 0].reshape(-1, 3)]
                yield name, t, g["materials"][p["material"]]["name"] in SKIN
        for c in node.get("children", ()):
            yield from walk(c, at, name)
    for root in g["scenes"][0]["nodes"]:
        yield from walk(root, np.zeros(3), "")


def side_map(tris, good, side, cell):
    """How far out the ship's side lies over a grid of (z, y), and where that is plain skin that stays put."""
    p = np.concatenate(tris)
    ok = np.concatenate([np.full(len(t), g) for t, g in zip(tris, good)])
    lo = p[..., 1:].min((0, 1))
    size = np.ceil((p[..., 1:].max((0, 1))-lo)/cell).astype(int)+1
    far, fine = np.full(size[::-1], -np.inf), np.zeros(size[::-1], bool)
    for t, good_one in zip(p, ok):
        a = (t[:, [2, 1]]-lo[::-1])/cell
        u0, v0 = np.ceil(a.min(0)).astype(int)
        u1, v1 = np.floor(a.max(0)).astype(int)
        if u1 < u0 or v1 < v0:
            continue
        d = (a[1, 0]-a[0, 0])*(a[2, 1]-a[0, 1])-(a[2, 0]-a[0, 0])*(a[1, 1]-a[0, 1])
        if abs(d) < 1e-9:
            continue
        u, v = np.meshgrid(np.arange(u0, u1+1), np.arange(v0, v1+1), indexing="ij")
        b = ((u-a[0, 0])*(a[2, 1]-a[0, 1])-(a[2, 0]-a[0, 0])*(v-a[0, 1]))/d
        c = ((a[1, 0]-a[0, 0])*(v-a[0, 1])-(u-a[0, 0])*(a[1, 1]-a[0, 1]))/d
        inside = (b >= -1e-6) & (c >= -1e-6) & (b+c <= 1+1e-6)
        x = side*(t[0, 0]+b*(t[1, 0]-t[0, 0])+c*(t[2, 0]-t[0, 0]))
        nearer = inside & (x > far[u, v])
        far[u[nearer], v[nearer]], fine[u[nearer], v[nearer]] = x[nearer], good_one
    return far, fine, lo[::-1]


def best(far, fine, lo, cell, tall):
    """Middle (z, y), height and depth of the largest plate that lies flat."""
    from scipy.ndimage import maximum_filter, minimum_filter
    for high in np.geomspace(tall, tall*.28, 14):
        k = (max(3, int(round(high*WIDE*1.15/cell)) | 1), max(3, int(round(high*1.25/cell)) | 1))
        f = np.where(np.isfinite(far), far, -1e3)
        spread = maximum_filter(f, k, mode="constant", cval=1e3)-minimum_filter(f, k, mode="constant", cval=-1e3)
        flat = (spread < .17*high) & (minimum_filter(fine.astype(np.uint8), k, mode="constant") > 0)
        if flat.any():
            at = np.argwhere(flat)
            middle = np.array([far.shape[0]*.55, np.nonzero(np.isfinite(far).any(0))[0].mean()])
            i = at[np.argmin((np.abs((at-middle)/far.shape)*(1, 2)).sum(1)+spread[tuple(at.T)]/high)]
            return lo+i*cell, high, i
    return None


def places(ship):
    folder = os.path.join(SHIPS, ship)
    about = json.load(open(os.path.join(folder, ship+".json")))
    moving = {m["part"] for m in about["motions"]}
    tris, good = [], []
    for name, t, skin in parts(os.path.join(folder, ship+"_out_lod0.glb")):
        tris.append(t)
        good.append(skin and name not in moving)
    cell, tall = max(.03, about["length"]/900), float(np.clip(about["length"]*.03, .45, 2.4))
    out = []
    maps = {side: side_map(tris, good, side, cell) for side in (-1, 1)}
    for side, *known in AT.get(ship, [(-1,), (1,)]):
        far, fine, lo = maps[side]
        if known:
            at, high = np.array(known[:2]), known[2]
            i = np.round((at-lo)/cell).astype(int)
        else:
            found = best(far, fine, lo, cell, tall)
            if not found:
                continue
            at, high, i = found
        a, b = int(high*WIDE/2/cell), int(high/2/cell)
        patch = far[max(i[0]-a, 0):i[0]+a+1, max(i[1]-b, 0):i[1]+b+1]
        uv = np.argwhere(np.isfinite(patch))
        x = patch[np.isfinite(patch)]
        keep = x > np.median(x)-.3*high
        uv, x = uv[keep], x[keep]
        fit = np.linalg.lstsq(np.c_[uv*cell, np.ones(len(uv))], x, rcond=None)[0]      # how the skin leans
        way = np.array((side, -fit[1], -fit[0]))
        way /= np.linalg.norm(way)
        depth = (x.max()-x.min())+.25*high
        out.append([round(float(v), 3) for v in (side*(x.max()+x.min())/2, at[1], at[0], *way, high, depth)])
    return out


def main():
    ships = sorted(d for d in os.listdir(SHIPS) if os.path.exists(os.path.join(SHIPS, d, d+".json")))
    file = os.path.join(SHIPS, "numbers.json")
    all_ = json.load(open(file)) if os.path.exists(file) else {}
    all_ = {s: places(s) if s in sys.argv[1:] or not sys.argv[1:] else all_[s] for s in ships if not sys.argv[1:] or s in all_ or s in sys.argv[1:]}
    with open(file, "w") as f:
        f.write("{\n"+",\n".join(f' "{s}": {json.dumps(p)}' for s, p in all_.items())+"\n}\n")
    for s, p in all_.items():
        print(s, p if len(p) > 1 else f"ONLY {len(p)}: {p}")


if __name__ == "__main__":
    main()
