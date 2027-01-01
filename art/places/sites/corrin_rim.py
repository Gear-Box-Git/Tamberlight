"""The turning wheel of Corrin Ring: World's Body 6. Origin at the hub centre, spin axis +Y.

One turn takes 30 s. The walking floor inside is at radius 224 m, with "down" pointing outwards.
The wheel is four different 30 degree sectors repeated round it, each drawn as one piece, and one that holds the arrivals hall.
"""
import math

import numpy as np

from ..kit.mesh import Mesh, align_y, rx, ry, rz
from ..kit.place import Kit, Place
from ..kits import hullwork as hw
from ..kits.concourse import SPRING, WL, WR, curve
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
            mat = "gold_foil" if g.random() < 0.18 else "hull_white"
            c = np.array([x * r * 0.47, y * r * 0.47, z])
            m.sphere(mat, 3.0, c, seg=28, rings=16)
            m.lathe("steel_dark", [(2.98, -0.12), (3.08, -0.12), (3.08, 0.12), (2.98, 0.12)], c, seg=18)
    m.collide((r * 1.8, r * 1.8, L), (0, 0, 0))


def block(m, g, r, L, bays):
    """Square block with frames; with `bays` it has tall lit glazing facing up and down the axis."""
    s = r * 1.65
    m.box("hull_white", (s, s, L), bevel=0)
    zs = [-L / 2 + 0.4 + (L - 0.8) * k / 3 for k in range(4)]
    for f in range(4):
        q = rz(90 * f)
        rot = q @ ry(90)
        for z in zs:
            hw.frame(m, q @ np.array([s / 2, -s / 2, z]), q @ np.array([s / 2, s / 2, z]), q @ np.array([1.0, 0, 0]))
        m.box("hull_grey", (0.9, 0.9, L + 0.2), q @ np.array([s / 2, s / 2, 0]), q, bevel=0.2)
        w = (L - 0.8) / 3 - 0.9
        for j in range(3):
            z = (zs[j] + zs[j + 1]) / 2
            if bays and f % 2 == 1:
                at = q @ np.array([s / 2, 0, z])
                m.box("steel_dark", (0.5, s * 0.62, w), at, q, bevel=0.08)
                for k in range(4):
                    for n in (-1, 1):
                        on = g.random() < 0.7
                        m.box("window_warm" if on else "glass_dark", (0.04, s * 0.13, w / 2 - 0.35),
                              at + q @ np.array([0.25, s * 0.15 * (k - 1.5), n * w / 4]), q, bevel=0, skip="-x", color=0.5 + 0.5 * g.random())
            else:
                for i, y in enumerate((-s / 4, s / 4)):
                    kind = ("windows", "radiator", "vents", "windows", "bottles", "cabinets", "plate", "pipes")[int(g.integers(8))]
                    hw.fit(m, kind, q @ np.array([s / 2, y, z]), rot, w, s / 2 - 0.8, i + j)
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
            module(part, r=r, length=L, seg=40, seed=seed * 10 + i, windows=0.8 if c == "W" else 0.4, ribs=3 + int(g.integers(3)), near="~450")
        elif c == "K":
            drum_dark(part, r=r, length=L, seg=40)
        elif c == "T":
            tanks(part, g, r, L)
        else:
            block(part, g, r * 0.95, L, c == "G")
        # neck to the next module
        part.lathe("hull_dark", [(4.6, 0), (4.6, 7)], (0, 0, L / 2 - 1), rx(90), seg=28)
        for z in (1.0, 2.4):
            part.lathe("wall_panel", [(4.6, -0.3), (5.1, -0.3), (5.1, 0.3), (4.6, 0.3)], (0, 0, L / 2 + z), rx(90), seg=28)
        at, rot = on_rim(SLOT * (i + 0.5) - 15)
        m.merge(part, at, rot)
        # roof boxes and masts on the hub side
        for _ in range(2):
            h = 1.0 + 1.8 * g.random()
            q = np.array([-r - h / 2 + 0.3, (g.random() - 0.5) * 5, (g.random() - 0.5) * L * 0.7])
            m.box("hull_grey", (h, 2.2, 3.2), at + rot @ q, rot, bevel=0.1)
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
    return lattice(m)


def lattice(m):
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
            m.rod("steel", rot @ np.array([MID + 4, y * 2, 0]), rot @ np.array([ri - c, y, 0]), 0.25, seg=6, caps=False)
    return m


HALL = 30  # degrees round the wheel of the arrivals hall, as in crates/tl-sim/src/scene.rs
TO_WHEEL = np.column_stack([(0, 1, 0), (-1, 0, 0), (0, 0, 1)])  # the hall's own axes, with the wheel at rest


def hall_hull(m, panes):
    """The part of the wheel that has the arrivals hall inside: 96 m long, white, framed every 6 m, open where the hall's windows
    are. Drawn in the hall's own metres (x along the axle, y up from its floor, z along it), then rolled round the wheel.
    `panes` gets lit windows for far off, where the hall itself is not drawn."""
    g = np.random.default_rng(77)
    x0, x1, y0, y1 = WL - 1.6, WR + 1.6, -1.8, 11.0
    lo, hi, t = 0.38, SPRING + 0.02, 0.3
    q, v = Mesh(), Mesh()
    kinds = {"up": "radiator windows plate vents radiator cabinets plate pipes".split(), "down": "pipes vents radiator plate".split(),
             "back": "windows radiator windows2 plate cabinets windows vents windows2".split()}
    for i in range(16):
        z = 6 * i - 45.0
        for a, b, c, d in ((x0, x1, y1 - t, y1), (x0, x1, y0, y0 + t), (x1 - t, x1, y0 + t, y1 - t), (x0, x0 + t, hi, y1 - t), (x0, x0 + t, y0 + t, lo)):
            q.box("hull_white", (b - a, d - c, 6.0), ((a + b) / 2, (c + d) / 2, z), bevel=0, skip="-z+z")
        for y in (lo, hi):  # the reveal of the windows
            q.box("hull_dark", (WL - x0 - t, 0.12, 6.0), ((x0 + t + WL) / 2, y + (0.06 if y > 1 else -0.06), z), bevel=0, skip="-z+z")
        for a, b, c, d in ((x0, x1, y1 - t, y1), (x0, x1, y0, y0 + t), (x1 - t, x1, y0, y1), (x0, x0 + t, hi, y1), (x0, x0 + t, y0, lo)):
            q.collide((b - a, d - c, 6.2), ((a + b) / 2, (c + d) / 2, z))
        for k, x in enumerate((x0 + 4.7, (x0 + x1) / 2, x1 - 4.7)):
            hw.fit(q, kinds["up"][(3 * i + 5 * k) % 8], (x, y1, z), rx(-90), 8.4, 5.1, i + k)
            hw.fit(q, kinds["down"][(i + k) % 4], (x, y0, z), rx(90), 8.4, 5.1, i + k)
        for k, y in enumerate((1.4, 7.8)):
            hw.fit(q, kinds["back"][(3 * i + 4 * k) % 8], (x1, y, z), ry(90), 5.1, 5.4, i + k)
        hw.fit(q, ("vents", "plate", "windows", "plate")[i % 4], (x0, 7.9, z), ry(-90), 5.1, 4.8, i)
        q.box("lamp_cool", (0.1, 0.1, 5.2), (x0 - 0.12, hi + 0.34, z), bevel=0, color=0.8)   # a line of light over the windows
        for y, w in ((1.45, 1.9), (3.6, 1.8)):
            for n in (-2, 0, 2):
                v.box("window_warm", (0.04, w, 1.8), (WL - 0.4, y, z + n), bevel=0, skip="+x", color=np.array([0.62, 0.62, 0.6]) * (0.75 + 0.4 * g.random()))
    for i in range(17):
        z = 6 * i - 48.0
        zz = min(max(z, -47.7), 47.7)
        for a, b, o in (((x0, y1), (x1, y1), (0, 1)), ((x0, y0), (x1, y0), (0, -1)), ((x1, y0), (x1, y1), (1, 0)), ((x0, y0), (x0, y1), (-1, 0))):
            hw.frame(q, (*a, zz), (*b, zz), (*o, 0))
        q.box("hull_white", (WL - x0 - 0.1, hi - lo, 0.5), ((x0 + WL - 0.1) / 2, (lo + hi) / 2, zz), bevel=0, skip="-y+y")
    for x in (x0, x1):
        for y in (y0, y1):
            for i in range(16):
                q.box("hull_grey", (0.9, 0.9, 6.0), (x, y, 6 * i - 45.0), rz(45), bevel=0, skip="-z+z")
    # the house over the lifts, at the shops' side, where their shafts turn in along the wheel
    for i in (7, 8):
        z = 6 * i - 45.0
        q.box("hull_white", (3.4, 9.0, 6.0), (x1 + 1.6, 5.4, z), bevel=0.12)
        q.box("hull_orange", (3.5, 0.5, 6.02), (x1 + 1.6, 8.4, z), bevel=0.04)
        hw.fit(q, "cabinets" if i == 7 else "vents", (x1 + 3.3, 4.2, z), ry(90), 5.0, 5.2, i)
        q.collide((3.4, 9.0, 6.0), (x1 + 1.6, 5.4, z))
    for s in (-1, 1):  # shut ends, and a drum to the next part of the wheel
        q.box("hull_white", (x1 - x0, y1 - y0, 0.3), ((x0 + x1) / 2, (y0 + y1) / 2, s * 48.1), bevel=0)
        q.collide((x1 - x0, y1 - y0, 0.4), ((x0 + x1) / 2, (y0 + y1) / 2, s * 48.2))
    # bolt heads only at the windows' side and the shops' side: nobody comes near the wheel's own top and underside
    q.parts["steel~80"] = [b for b in q.parts["steel~80"] if y0 < b[0][:, 1].mean() < y1]
    at = np.array([FLOOR, -2.5, 0.0])
    m.merge(curve(q), at, TO_WHEEL)
    panes.merge(curve(v), at, TO_WHEEL)
    for s in (-1, 1):
        a, turn = on_rim(-s * 13.55)
        d = Mesh()
        module(d, r=7.6, length=6.0, seg=40, seed=60 + s, windows=0.4, ribs=2, near="~450")
        for z in (-3.4, 3.4):
            d.lathe("hull_dark", [(4.6, -1.0), (4.6, 1.0)], (0, 0, z), rx(90), seg=28)
        m.merge(d, a, turn)
    lattice(m)


def spoke(m):
    """A pair of tubes along +X from the collar to the wheel, with a lattice between them."""
    g = np.random.default_rng(3)
    turn = ry(90)  # module length onto X
    n, x0, x1 = 8, 15.0, MID - 6
    d = (x1 - x0) / n
    for s in (-1, 1):
        for i in range(n):
            t = Mesh()
            module(t, r=2.5, length=d - 0.3, seg=10, seed=300 + i + 50 * s, windows=0.12, ribs=2, near="~450",
                   accent="hull_grey", mat="hull_orange" if g.random() < 0.1 else "hull_white")
            m.merge(t, (x0 + d * (i + 0.5), 0, s * 4.4), turn, col=False)
        m.collide((x1 - x0, 5, 5), ((x0 + x1) / 2, 0, s * 4.4))
    k = 24
    for i in range(k):
        a, b = x0 + (x1 - x0) * i / k, x0 + (x1 - x0) * (i + 1) / k
        s = 1 if i % 2 else -1
        m.beam("steel_dark", (a, 0, -2 * s), (b, 0, 2 * s), 0.35)
        m.beam("steel_dark", (a, 0, -2), (a, 0, 2), 0.35)
    m.box("hull_white", (9, 9, 17), (x1 + 1, 0, 0), bevel=0.8)
    m.box("hull_orange", (1.2, 9.4, 17.4), (x1 - 2.2, 0, 0), bevel=0.2)
    # bracing cables towards the next two spokes
    for s in (-1, 1):
        e = ry(s * 24) @ np.array([MID - 9, 0, 0])
        for y in (-7, 7):
            m.rod("steel_bright", (13.5, y, s * 3), e, 0.32, seg=6, caps=False)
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
            m.box("hull_white" if g.random() < 0.85 else "hull_orange", (0.5, 5.6, 2.6), q @ np.array([16.6, y, 0]), q, bevel=0.06)
            if g.random() < 0.6:
                m.box("window_warm", (0.1, 0.9, 1.8), q @ np.array([16.9, y + 0.8, 0]), q, bevel=0)
    for a in (0, 45):
        m.collide((23, 18, 23), (0, 0, 0), ry(a))
    return m


for _i, _c in enumerate(SECTORS):
    hw.pieces(KIT, f"rim_sector_{'abcd'[_i]}", sector(Mesh(), _c, 5 + _i), (MID, 0, 0))
_hall, _panes = Mesh(), Mesh()
hall_hull(_hall, _panes)
hw.pieces(KIT, "rim_hall", _hall, (MID, 0, 0))
KIT.add("rim_hall_panes", Mesh().merge(_panes, (-MID, 0, 0)), near=380)
hw.pieces(KIT, "rim_spoke_pair", spoke(Mesh()), (112, 0, 0))


def add(p):
    for i in range(12):
        hw.put_all(p, "rim_hall" if 30 * i == HALL else f"rim_sector_{'abcd'[i % 4]}", yaw=30 * i)
    p.put("rim_hall_panes", on_rim(HALL)[0], yaw=HALL, solid=False)
    for i in range(6):
        hw.put_all(p, "rim_spoke_pair", yaw=60 * i)
    p.own_mesh("rim_collar", collar(Mesh()))


def build():
    KIT.save()
    p = Place("corrin_rim", [KIT])
    add(p)
    p.volume("rim_keep_clear", "keep_clear", (0, 0, 0), (480, 50, 480))
    p.spawn("rim_floor", (FLOOR, 0, 0))
    p.view("rim", (330, 60, 120), (215, 0, 0), 60)
    return p
