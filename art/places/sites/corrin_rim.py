"""The turning wheel of Corrin Ring: World's Body 6. Origin at the hub centre, spin axis +Y.

One turn takes 30 s. The walking floor inside is at radius 224 m, with "down" pointing outwards.
The wheel is four different 30 degree sectors repeated three times, each drawn as one piece.
"""
import math

import numpy as np

from ..kit.mesh import Mesh, align_y, rx, ry, rz
from ..kit.place import Kit, Place
from ..kits.station import drum_dark, module

FLOOR, MID, SLOT = 224.0, 217.0, 7.5  # floor radius, tube centre radius, degrees per module
KIT = Kit("corrin_rim_parts")


def on_rim(deg, radius=MID, y=0.0):
    """Position and rotation on the wheel: local Z runs along the wheel, local +X points outwards."""
    r = ry(deg)
    return r @ np.array([radius, y, 0.0]), r


def tanks(m, g, r, L):
    m.box("steel_dark", (1.6, 1.6, L), bevel=0)
    m.box("steel", (0.5, r * 1.5, L), bevel=0)
    for i in range(4):
        z = -L / 2 + L / 4 * (i + 0.5)
        for x, y in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
            mat = "gold_foil" if g.random() < 0.18 else "white_panel"
            c = np.array([x * r * 0.47, y * r * 0.47, z])
            m.sphere(mat, 3.0, c, seg=18, rings=10)
            m.lathe("steel_dark", [(2.98, -0.12), (3.08, -0.12), (3.08, 0.12), (2.98, 0.12)], c, seg=18)
    m.collide((r * 1.8, r * 1.8, L), (0, 0, 0))


def block(m, g, r, L, bays):
    """Square block; with `bays` it has tall lit glazing facing up and down the axis."""
    s = r * 1.65
    m.box("wall_panel_dark", (s, s, L), bevel=0.4)
    for f in range(4):
        q = rz(90 * f)
        glazed = bays and f % 2 == 1
        for i in range(3):
            for j in range(4):
                at = q @ np.array([s / 2, s / 3 * (i - 1), L / 4 * (j - 1.5)])
                if glazed and i == 1:
                    m.box("steel_dark", (0.5, s / 3 - 0.4, L / 4 - 0.5), at, q, bevel=0)
                    m.box("window_warm" if g.random() < 0.7 else "glass_dark", (0.6, s / 3 - 1.2, L / 4 - 1.5), at, q, bevel=0)
                elif g.random() < 0.9:
                    t = 0.3 + 0.9 * g.random()
                    mat = "orange_panel" if g.random() < 0.05 else "wall_panel" if g.random() < 0.3 else "white_panel"
                    m.box(mat, (t, s / 3 - 0.3, L / 4 - 0.3), at + q @ np.array([t / 2, 0, 0]), q, bevel=0.08)
    m.collide((s + 1, s + 1, L), (0, 0, 0))


# One letter per 7.5 degree slot. D drum, W drum with many windows, K dark caged drum, T tanks, B block, G glazed block
SECTORS = ["DWTG", "WKDB", "DTWD", "BWKW"]
ARC = math.radians(SLOT) * MID


def sector(m, code, seed):
    g = np.random.default_rng(seed)
    for i, c in enumerate(code):
        part = Mesh()
        r = 8.2 + 0.9 * g.random()
        L = ARC - 3.0 - 2.5 * g.random()
        if c in "DW":
            module(part, r=r, length=L, seg=20, seed=seed * 10 + i, windows=0.8 if c == "W" else 0.4, ribs=3 + int(g.integers(3)))
        elif c == "K":
            drum_dark(part, r=r, length=L, seg=20)
        elif c == "T":
            tanks(part, g, r, L)
        else:
            block(part, g, r * 0.95, L, c == "G")
        # neck to the next module
        part.lathe("steel_dark", [(4.6, 0), (4.6, 7)], (0, 0, L / 2 - 1), rx(90), seg=14)
        for z in (1.0, 2.4):
            part.lathe("wall_panel", [(4.6, -0.3), (5.1, -0.3), (5.1, 0.3), (4.6, 0.3)], (0, 0, L / 2 + z), rx(90), seg=14)
        at, rot = on_rim(SLOT * (i + 0.5) - 15)
        m.merge(part, at, rot)
        # roof boxes and masts on the hub side
        for _ in range(2):
            h = 1.0 + 1.8 * g.random()
            q = np.array([-r - h / 2 + 0.3, (g.random() - 0.5) * 5, (g.random() - 0.5) * L * 0.7])
            m.box("wall_panel", (h, 2.2, 3.2), at + rot @ q, rot, bevel=0.1)
        if i % 2 == seed % 2:  # small solar panels above and below
            for s in (-1, 1):
                p0 = at + rot @ np.array([0, s * r, 0])
                m.rod("steel", p0, p0 + [0, s * 8.6, 0], 0.22, seg=6)
                for k in (-1, 1):
                    for n in range(2):
                        w = np.array([0, s * (r + 2.6 + 3.3 * n), k * 2.6])
                        m.box("solar", (0.10, 3.1, 4.6), at + rot @ w, rot, bevel=0)
                        m.box("steel_bright", (0.06, 3.25, 4.75), at + rot @ (w + np.array([0.06, 0, 0])), rot, bevel=0)
        m.sphere("lamp_red", 0.45, at + rot @ np.array([r + 0.6, 0, 0]), seg=8, rings=4)
    # lattice ring outside the modules
    n, c = 24, 1.7
    ri = 229.5
    p = [[on_rim(-15 + 30 * k / n, ri + a * c, b * c)[0] for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for k in range(n + 1)]
    for k in range(n):
        for f in range(4):
            m.beam("steel", p[k][f], p[k + 1][f], 0.36)
            m.beam("steel", p[k][f], p[k][(f + 1) % 4], 0.2)
            m.beam("steel", p[k][f], p[k + 1][(f + 1) % 4], 0.16)
    for i in range(4):
        at, rot = on_rim(SLOT * i - 15, 0)
        for y in (-1.5, 1.5):
            m.rod("steel", rot @ np.array([MID + 4, y * 2, 0]), rot @ np.array([ri - c, y, 0]), 0.25, seg=6)
    return m


def spoke(m):
    """A pair of tubes along +X from the collar to the wheel, with a lattice between them."""
    g = np.random.default_rng(3)
    turn = ry(90)  # module length onto X
    n, x0, x1 = 12, 15.0, MID - 6
    d = (x1 - x0) / n
    for s in (-1, 1):
        for i in range(n):
            t = Mesh()
            module(t, r=2.5, length=d - 0.3, seg=10, seed=300 + i + 50 * s, windows=0.12, ribs=2,
                   accent="wall_panel", mat="orange_panel" if g.random() < 0.1 else "white_panel")
            m.merge(t, (x0 + d * (i + 0.5), 0, s * 4.4), turn, col=False)
        m.collide((x1 - x0, 5, 5), ((x0 + x1) / 2, 0, s * 4.4))
    k = 24
    for i in range(k):
        a, b = x0 + (x1 - x0) * i / k, x0 + (x1 - x0) * (i + 1) / k
        s = 1 if i % 2 else -1
        m.beam("steel_dark", (a, 0, -2 * s), (b, 0, 2 * s), 0.35)
        m.beam("steel_dark", (a, 0, -2), (a, 0, 2), 0.35)
    m.box("wall_panel", (9, 9, 17), (x1 + 1, 0, 0), bevel=0.8)
    m.box("orange_panel", (1.2, 9.4, 17.4), (x1 - 2.2, 0, 0), bevel=0.2)
    # bracing cables towards the next two spokes
    for s in (-1, 1):
        e = ry(s * 24) @ np.array([MID - 9, 0, 0])
        for y in (-7, 7):
            m.rod("steel_bright", (13.5, y, s * 3), e, 0.32, seg=6)
        c = (np.array([13.5, 0, s * 3]) + e) / 2
        m.cyl("steel_dark", 0.9, 5, c - (e / np.linalg.norm(e)) * 2.5, align_y(e), seg=8)
    return m


def collar(m):
    m.lathe("steel_dark", [(12.4, -9), (15, -9), (16.5, -7.5), (16.5, 7.5), (15, 9), (12.4, 9)], seg=48)
    for y in (-7.2, 0, 7.2):
        m.lathe("steel", [(16.4, -0.5), (17.1, -0.5), (17.1, 0.5), (16.4, 0.5)], (0, y, 0), seg=48)
    g = np.random.default_rng(8)
    for i in range(36):
        for y in (-3.6, 3.6):
            if i % 6 in (0,):
                continue
            q = ry(10 * i)
            m.box("white_panel" if g.random() < 0.85 else "orange_panel", (0.5, 5.6, 2.6), q @ np.array([16.6, y, 0]), q, bevel=0.06)
            if g.random() < 0.6:
                m.box("window_warm", (0.1, 0.9, 1.8), q @ np.array([16.9, y + 0.8, 0]), q, bevel=0)
    for a in (0, 45):
        m.collide((23, 18, 23), (0, 0, 0), ry(a))
    return m


for _i, _c in enumerate(SECTORS):
    sector(KIT.add(f"rim_sector_{'abcd'[_i]}", Mesh()), _c, 5 + _i)
spoke(KIT.add("rim_spoke_pair", Mesh()))


def add(p):
    for i in range(12):
        p.put(f"rim_sector_{'abcd'[i % 4]}", yaw=30 * i)
    for i in range(6):
        p.put("rim_spoke_pair", yaw=60 * i)
    p.own_mesh("rim_collar", collar(Mesh()))


def build():
    KIT.save()
    p = Place("corrin_rim", [KIT])
    add(p)
    p.volume("rim_keep_clear", "keep_clear", (0, 0, 0), (480, 50, 480))
    p.spawn("rim_floor", (FLOOR, 0, 0))
    p.view("rim", (330, 60, 120), (215, 0, 0), 60)
    return p
