"""The gunsmith's and the outfitter's stock: the game's own guns, parts and suits, thinned out for a shop shelf.

The models in client/assets/gear have only material names, so their colours come from client/gear/gear_look.gd.
Here every one becomes two materials, plain and metal, which keeps a full shop to a few draw calls.
"""
import functools
import json
import math
import re
import struct
from pathlib import Path

import numpy as np

from ..kit.mesh import I3, Mesh, rx, ry, rz
from . import goods as VG
from .goods import BRASS, G, item, made, place, plank, tag

CLIENT = Path(__file__).resolve().parents[3] / "client"
TYPES = {5121: np.uint8, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
WIDTH = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}


@functools.lru_cache(None)
def looks():
    t = (CLIENT / "gear/gear_look.gd").read_text()
    return {n: (c, float(m)) for n, c, m in re.findall(r'"(\w+)": \["\w+", "([0-9a-f]{6})", ([\d.]+),', t)}


def _surface(name):
    c, metal = looks()[name]
    c = np.asarray(VG.rgb("#" + c), float)
    return ("steel_bright", np.clip(c * 1.3, 0.03, 1)) if metal > 0.6 and not name.startswith("visor") else (G, c)


@functools.lru_cache(None)
def model(name, cell=0.004, only=""):
    """A gear model as a Mesh in its own axes (front to -Z). Corners closer than `cell` are joined.
    `only` is a pattern: other limbs are left out, as a pair of boots comes with its gloves."""
    b = (CLIENT / f"assets/gear/{name}.glb").read_bytes()
    n = struct.unpack("<I", b[12:16])[0]
    j, blob = json.loads(b[20:20 + n]), b[28 + n:]

    def read(i):
        a = j["accessors"][i]
        v = j["bufferViews"][a["bufferView"]]
        w, t = WIDTH[a["type"]], TYPES[a["componentType"]]
        o, step = v.get("byteOffset", 0) + a.get("byteOffset", 0), v.get("byteStride", 0)
        if step and step != w * np.dtype(t).itemsize:
            r = np.frombuffer(blob, np.uint8, count=step * (a["count"] - 1) + w * np.dtype(t).itemsize, offset=o)
            r = np.lib.stride_tricks.as_strided(r, (a["count"], w * np.dtype(t).itemsize), (step, 1))
            return np.frombuffer(r.tobytes(), t).reshape(-1, w)
        return np.frombuffer(blob, t, count=a["count"] * w, offset=o).reshape(-1, w)

    child = {c for q in j["nodes"] for c in q.get("children", ())}
    bags = {}

    def walk(i, R, T):
        q = j["nodes"][i]
        x, y, z, w = q.get("rotation", (0, 0, 0, 1))
        r = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                      [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])
        T = T + R @ np.array(q.get("translation", (0, 0, 0)), float)
        R = R @ r @ np.diag(q.get("scale", (1, 1, 1)))
        if "mesh" in q and re.search(only, q.get("name", "")):
            for p in j["meshes"][q["mesh"]]["primitives"]:
                a = p["attributes"]
                mat, c = _surface(j["materials"][p["material"]]["name"])
                P, N = read(a["POSITION"]) @ R.T + T, read(a["NORMAL"]) @ R.T
                bags.setdefault(mat, []).append((P, N, np.broadcast_to(c, P.shape), read(p["indices"]).reshape(-1, 3).astype(int)))
        for c in q.get("children", ()):
            walk(c, R, T)

    for i in range(len(j["nodes"])):
        if i not in child:
            walk(i, I3, np.zeros(3))
    m = Mesh()
    for mat, parts in bags.items():
        k = np.cumsum([0] + [len(p[0]) for p in parts])
        P, N, C = (np.concatenate([p[i] for p in parts]) for i in range(3))
        I = np.concatenate([p[3] + o for p, o in zip(parts, k)])
        _, at = np.unique(np.round(P / cell).astype(int), axis=0, return_inverse=True)
        at = at.ravel()
        num = np.bincount(at)
        mid = np.column_stack([np.bincount(at, P[:, i]) / num for i in range(3)])
        t = at[I]
        I = I[(t[:, 0] != t[:, 1]) & (t[:, 1] != t[:, 2]) & (t[:, 0] != t[:, 2])]
        key = np.column_stack([at, np.round(N * 1.5).astype(int), np.round(C * 60).astype(int)])
        _, first, new = np.unique(key, axis=0, return_index=True, return_inverse=True)
        I = np.unique(new.ravel()[I], axis=0)
        m.add(mat, mid[at[first]], N[first], np.zeros((len(first), 2)), I, C[first])
    return m


def show(m, name, at, rot=I3, cell=0.004, stand=False):
    """Put a model down by its middle, or on its lowest point with `stand`."""
    q = model(name, cell)
    lo, hi = (np.array(v) for v in q.bounds())
    c = (lo + hi) / 2
    pts = np.array([[x, y, z] for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])]) - c
    lift = -(pts @ rot.T)[:, 1].min() if stand else 0.0
    return m.merge(q, np.asarray(at, float) + [0, lift, 0] - rot @ c, rot)


@item(0.13, ["#A8392B", "#3F6B58", "#C98A2E", "#3E5F78", "#2B2622"])
def rounds(m, c):
    """Box of cartridges: a round printed on the front and the end of the lid tucked in."""
    m.box(G, (0.12, 0.075, 0.08), (0, 0.0375, 0), bevel=0.002, color=c)
    m.box(G, (0.121, 0.002, 0.081), (0, 0.055, 0), bevel=0, color="#2B2622")
    VG.card(m, 0.1, 0.034, (0, 0.028, 0.0405))
    VG.flat(m, G, [(-0.036, -0.007), (0.012, -0.007), (0.012, 0.007), (-0.036, 0.007)], 0.0004, (0, 0.028, 0.0408), color=BRASS)
    VG.flat(m, G, [(0.013, -0.006), (0.026, -0.005), (0.037, 0), (0.026, 0.005), (0.013, 0.006)], 0.0004, (0, 0.028, 0.0408), color="#8A4B32")


HELMETS = ["dray_medium", "ostrell_medium", "harrow_medium", "calloway_medium", "reefwright_medium", "ostrell_heavy", "harrow_light", "dray_heavy"]


@item(0.36, HELMETS)
def helmet(m, c):
    q = model(f"armour/{c}_helmet", 0.012)
    lo, hi = q.bounds()
    m.merge(q, ((lo[0] + hi[0]) / 2, -lo[1], (lo[2] + hi[2]) / 2), ry(180))


@item(0.3, ["dray_medium", "ostrell_medium", "harrow_medium"])
def suit_boots(m, c):
    q = model(f"armour/{c}_boots", 0.012, "foot|shin")
    lo, hi = q.bounds()
    m.merge(q, ((lo[0] + hi[0]) / 2, -lo[1], (lo[2] + hi[2]) / 2), ry(180))


LONG = ["kettle_lever", "cal_sporting", "kettle_twelve", "harrow_breaker", "dray_porter", "ostrell_lr9", "cal_brace", "ostrell_sg8"]
Y = 1.01


def gunsmith(m, cw, depth, oh, rng):
    """Long guns on brass pegs over shelves of rounds; pistols, knives and parts laid out on green baize."""
    z = -depth + 0.03
    m.box("timber_dark", (cw - 0.1, oh - 1.25, 0.04), (0, (oh + 1.2) / 2 - 0.03, z), bevel=0.004)
    rows = 4
    for i, n in enumerate(LONG):
        x, y = (-1 if i % 2 == 0 else 1) * cw * 0.245, oh - 0.3 - (oh - 1.62) / (rows - 1) * (i // 2)
        show(m, f"guns/{n}", (x, y, z + 0.09), ry(90))
        for s in (-0.22, 0.2):
            m.rod(G, (x + s, y - 0.035, z + 0.02), (x + s, y - 0.03, z + 0.13), 0.007, 7, True, BRASS)
            m.sphere(G, 0.011, (x + s, y - 0.03, z + 0.13), 7, 5, color=BRASS)
        tag(m, (x + 0.42, y - 0.12, z + 0.06), str(24 + 7 * i), 0, 0)
    for s in (-1, 1):
        VG.shelves(m, cw / 2 - 0.04, (s * cw / 4, 0, -depth + 0.2), rng, [["toolbox", "carton"], ["rounds"]], 2, 1.05)
        VG.shelves(m, depth - 0.95, (s * (cw / 2 - 0.03), 0, -depth / 2 - 0.1), rng, [["toolbox"], ["rounds"], ["rounds", "tin"], ["rounds"]], rot=ry(-90 * s))
    X = cw / 2
    # the mat: two pistols, three knives, then a row of parts
    m.box("cloth", (2.5, 0.008, 0.5), (-X + 1.5, Y + 0.004, -0.13), bevel=0.003, color="#2F5A45")
    flat = lambda yaw: ry(yaw) @ rz(90)
    for i, n in enumerate(("kettle_pocket", "cal_regent", "ostrell_sp2")):
        show(m, f"guns/{n}", (-X + 0.45 + 0.3 * i, Y + 0.008, -0.2), flat(70), 0.003, True)
    for i, n in enumerate(("kettle_knife", "ostrell_knife")):
        show(m, f"blades/{n}", (-X + 0.5 + 0.38 * i, Y + 0.008, 0.02), flat(82), 0.003, True)
    for i, n in enumerate(("sight_scope12", "sight_scope26", "barrel_lined", "muzzle_brake", "grip_post", "sight_ring", "mag_drum", "light_torch")):
        show(m, f"parts/{n}", (-X + 1.42 + 0.3 * (i % 4), Y + 0.008, -0.26 + 0.2 * (i // 4)), ry(12 if n[0] == "s" else 60), 0.002, True)
    for i in range(5):
        place(m, "rounds", (X - 0.75 + 0.13 * (i % 3) + 0.065 * (i // 3), Y + 0.077 * (i // 3), -0.2), 0, VG.ITEMS["rounds"][1][i])
    for i in range(6):   # loose cartridges
        m.lathe(G, [(0, 0), (0.006, 0), (0.006, 0.03), (0.0045, 0.034), (0, 0.045)], (X - 0.72 + 0.022 * i, Y, 0.02 + 0.01 * (i % 2)), seg=8, color=BRASS)
    place(m, "balance", (X - 0.27, Y, -0.24))


SUITS = ["dray_light", "harrow_medium", "ostrell_medium", "calloway_medium"]


def under(m):
    """The dark suit that the plates are worn over, so that they do not hang in the air."""
    c, W = "#35383B", "cloth"
    for s in (-1, 1):
        limb = lambda pts, r: m.tube(W, [(s * x, y, z) for x, y, z in pts], r, 10, c)
        limb([(0.16, 1.43, 0.012), (0.19, 1.4, 0.012), (0.225, 1.3, 0.01), (0.256, 1.18, 0.007)], 0.05)
        limb([(0.25, 1.2, 0.007), (0.28, 1.06, -0.01), (0.305, 0.93, -0.028)], 0.041)
        limb([(0.307, 0.94, -0.028), (0.318, 0.86, -0.035), (0.322, 0.8, -0.045)], 0.036)
        limb([(0.095, 0.98, 0.03), (0.125, 0.8, 0.022), (0.155, 0.52, 0.0)], 0.078)
        limb([(0.155, 0.54, 0.0), (0.172, 0.34, 0.012), (0.195, 0.08, 0.017)], 0.055)
    b = Mesh().lathe(W, [(0.0, 0.86), (0.1, 0.87), (0.135, 0.95), (0.118, 1.08), (0.135, 1.25), (0.14, 1.38), (0.1, 1.47), (0.06, 1.5), (0.055, 1.6), (0, 1.62)], seg=18, color=c, crease=80)
    m.merge(b, (0, 0, 0.03), scale=(1.3, 1, 0.8))


def suit(m, kind, at, rot, cell=0.012):
    """A whole suit, helmet to boots, hung on a steel stand."""
    b = Mesh()
    for part in ("legs", "boots", "chest", "arms", "pack", "helmet"):
        b.merge(model(f"armour/{kind}_{part}", cell))
    b.lathe("steel_dark", [(0, 0), (0.24, 0), (0.24, 0.015), (0.02, 0.03), (0.02, 0.5)], (0, -0.05, 0.02), seg=18)
    b.rod("steel_dark", (0, 0.4, 0.02), (0, 0.9, 0.02), 0.02, 8)
    under(b)
    m.merge(b, np.add(at, (0, 0.05, 0)), rot)


def outfitter(m, cw, depth, oh, rng):
    """Four whole suits on stands behind the counter; helmets and boots on the side shelves."""
    X = cw / 2
    m.box("timber_dark", (cw - 0.1, oh - 0.1, 0.03), (0, oh / 2, -depth + 0.02), bevel=0.003)
    for i, k in enumerate(SUITS):
        x = (i - 1.5) * (cw - 0.7) / 4
        suit(m, k, (x, 0.32, -depth + 0.5), ry(180 + 7 * (1.5 - i)))
        tag(m, (x + 0.02, 0.345, -depth + 0.98), str(60 + 45 * i), 0)
    m.box("timber", (cw - 0.1, 0.32, 0.95), (0, 0.16, -depth + 0.5), bevel=0.012)
    for s in (-1, 1):
        VG.shelves(m, depth - 1.05, (s * (X - 0.03), 0, -depth / 2 + 0.05), rng, [["suit_boots"], ["carton", "gloves"], ["helmet"], ["folded"]], rot=ry(-90 * s))
    for i, c in enumerate(HELMETS[:2]):
        place(m, "helmet", (-X + 0.45 + 0.5 * i, Y, -0.2), 12 - 24 * i, c)
    tag(m, (-X + 0.7, Y + 0.1, 0.12), "38")
    show(m, "armour/dray_medium_pack", (X - 1.35, Y, -0.2), ry(20), 0.009, True)
    place(m, "gloves", (X - 0.85, Y, -0.1), 15)
    place(m, "suit_boots", (X - 0.4, Y, -0.18), -15, "ostrell_medium")


VG.TRADES.update(guns=gunsmith, suits=outfitter)
