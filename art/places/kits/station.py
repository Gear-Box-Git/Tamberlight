"""Station kit: parts every station builder can start from.

Pivots
  st_*  inside parts. Walls stand on y=0, centred in x, with the visible face at z=0 looking to +Z.
        Floors have their walking surface at y=0. The grid is 4 m, wall height 4 m.
  ex_*  outside parts. Long modules run along Z, centred on the origin, so rows join end to end.
  pr_*  props. They stand on y=0, centred, with the front to +Z.
Materials are shared, so a builder recolours by passing `tint`, or by building its own version of
`wall()` or `module()` with other materials.
"""
import math

import numpy as np

from ..kit.mesh import I3, Mesh, rx, ry, rz
from ..kit.place import Kit

KIT = Kit("station")
piece = KIT.piece


# ---------------------------------------------------------------- inside
def wall(m, w=4.0, h=4.0, mat="wall_panel", alt="wall_panel_dark", cols=2, rows=3, hole=None, t=0.3, dark=()):
    """Panelled wall. `hole` is (width, height) of a doorway in the middle."""
    gap = 0.012
    if not hole:
        m.slab("steel_dark", -w / 2, w / 2, 0, h, -t, -0.045, bevel=0)
    pw, ph = w / cols, h / rows
    if hole:
        a, b = hole
        side = (w - a) / 2
        bits = [(-w / 2, -a / 2, 0, h), (a / 2, w / 2, 0, h), (-a / 2, a / 2, b, h)]
        for x0, x1, y0, y1 in bits:
            m.slab(mat, x0 + gap / 2, x1 - gap / 2, y0 + gap / 2, y1 - gap / 2, -0.06, 0, bevel=0.012)
            m.slab("steel_dark", x0, x1, y0, y1, -t, -0.05, bevel=0)
            m.collide((x1 - x0, y1 - y0, t), ((x0 + x1) / 2, (y0 + y1) / 2, -t / 2))
        for sx in (-1, 1):
            m.slab("yellow", *sorted((sx * a / 2, sx * (a / 2 + 0.09))), 0, b + 0.09, -t - 0.02, 0.03, bevel=0.015)
        m.slab("yellow", -a / 2, a / 2, b, b + 0.09, -t - 0.02, 0.03, bevel=0.015)
        return m
    for i in range(cols):
        for j in range(rows):
            m.box(alt if (i, j) in dark else mat, (pw - gap, ph - gap, 0.06),
                  (-w / 2 + pw * (i + 0.5), ph * (j + 0.5), -0.03), bevel=0.012)
    m.slab("steel_dark", -w / 2, w / 2, 0, 0.14, 0, 0.025, bevel=0.008)
    m.collide((w, h, t), (0, h / 2, -t / 2))
    return m


wall(KIT.add("st_wall", Mesh()))
wall(KIT.add("st_wall_mixed", Mesh()), dark={(0, 1), (1, 2)})
wall(KIT.add("st_wall_white", Mesh()), mat="white_panel")
wall(KIT.add("st_wall_door", Mesh()), hole=(1.4, 2.3))
wall(KIT.add("st_wall_wide", Mesh()), hole=(3.0, 3.2))


@piece()
def st_wall_window(m):
    wall(m, rows=3, cols=1, dark=())
    for i in range(3):
        x = -1.25 + 1.25 * i
        m.box("steel_dark", (1.15, 1.1, 0.06), (x, 3.1, 0.01), bevel=0.02)
        m.box("window_warm", (1.0, 0.95, 0.02), (x, 3.1, 0.045), bevel=0)


@piece()
def st_floor(m):
    m.box("floor_polished", (4, 0.3, 4), (0, -0.15, 0), skip="-x+x-z+z-y", solid=True)


@piece()
def st_floor_plate(m):
    m.box("steel_dark", (4, 0.2, 4), (0, -0.12, 0), skip="-x+x-z+z", solid=False)
    for i in range(4):
        for j in range(2):
            m.box("wall_panel_dark", (0.988, 0.04, 1.988), (-1.5 + i, -0.02, -1 + 2 * j), bevel=0.006)
    m.collide((4, 0.3, 4), (0, -0.15, 0))


@piece()
def st_ceiling(m):
    m.box("wall_panel_dark", (3.98, 0.06, 3.98), (0, 0.03, 0), bevel=0.01)
    for x in (-1, 1):
        m.box("steel_dark", (0.36, 0.05, 2.5), (x, -0.005, 0), bevel=0.01)
        m.box("lamp_cool", (0.26, 0.02, 2.4), (x, -0.035, 0), bevel=0)


@piece()
def st_column(m):
    for z in (-0.17, 0.17):
        m.box("steel", (0.36, 4, 0.03), (0, 2, z), bevel=0.004)
    m.box("steel", (0.03, 4, 0.34), (0, 2, 0), bevel=0)
    m.box("steel_dark", (0.6, 0.04, 0.6), (0, 0.02, 0))
    m.collide((0.36, 4, 0.36), (0, 2, 0))


def truss(m, length, depth, mat="steel_dark", chord=0.14, web=0.07, bays=None, width=0.0):
    """Lattice girder along X, top at y=0."""
    n = bays or max(2, round(length / depth))
    d = length / n
    for z in ((-width / 2, width / 2) if width else (0,)):
        for y in (-chord / 2, -depth + chord / 2):
            m.box(mat, (length, chord, chord), (0, y, z), bevel=0)
        for i in range(n):
            x = -length / 2 + i * d
            a, b = (x, -depth + chord, z), (x + d, -chord, z)
            if i % 2:
                a, b = (x, -chord, z), (x + d, -depth + chord, z)
            m.beam(mat, a, b, web)
            m.beam(mat, (x, -depth + chord, z), (x, -chord, z), web)
    if width:
        for i in range(n + 1):
            x = -length / 2 + i * d
            for y in (-chord / 2, -depth + chord / 2):
                m.beam(mat, (x, y, -width / 2), (x, y, width / 2), web)
    return m


truss(KIT.add("st_truss_12", Mesh()), 12, 1.2)
truss(KIT.add("st_girder_12", Mesh()), 12, 1.2, width=1.0)


@piece()
def st_lamp_panel(m):
    m.box("steel_dark", (0.46, 0.1, 1.9), (0, 0.05, 0), bevel=0.02)
    m.box("lamp_cool", (0.36, 0.02, 1.78), (0, -0.008, 0), bevel=0)


@piece(far=90)
def st_pipe_4(m):
    m.rod("steel", (-2, 0, 0), (2, 0, 0), 0.09, seg=12)
    for x in (-1.96, 0):
        m.rod("steel_dark", (x - 0.03, 0, 0), (x + 0.03, 0, 0), 0.12, seg=12, caps=True)
        m.box("steel_dark", (0.05, 0.05, 0.22), (x, 0, -0.14), bevel=0)


@piece(far=140)
def st_rail_2(m):
    for x in (-1, 1):
        m.rod("yellow", (x, 0, 0), (x, 1.08, 0), 0.024)
    for y in (0.55, 1.08):
        m.rod("yellow", (-1, y, 0), (1, y, 0), 0.024)
    m.box("yellow", (2, 0.1, 0.012), (0, 0.06, 0), bevel=0)
    m.collide((2.04, 1.1, 0.08), (0, 0.55, 0))


def stairs(m, rise, run, width=1.1, mat="yellow", tread="grating", rails=True):
    """Metal stair climbing towards -Z from the origin to (0, rise, -run)."""
    n = math.ceil(rise / 0.2)
    for i in range(n):
        y, z = rise * (i + 1) / n, -run * (i + 0.5) / n
        m.box(tread, (width, 0.02, run / n + 0.05), (0, y - 0.01, z), bevel=0)
        m.box("steel_dark", (width, 0.04, 0.02), (0, y - 0.02, z + run / n / 2), bevel=0)
        m.collide((width, 0.2, run / n + 0.02), (0, y - 0.1, z))
    for s in (-1, 1):
        x = s * (width / 2 + 0.03)
        m.beam(mat, (x, 0.02, 0.05), (x, rise, -run), 0.05, 0.2)
        if rails:
            m.collide((0.06, 1.1 * math.cos(math.atan2(rise, run)), math.hypot(rise, run)),
                      (x, rise / 2 + 0.55, -run / 2), rx(math.degrees(math.atan2(rise, run))))
            m.rod(mat, (x, 1.0, 0), (x, rise + 1.0, -run), 0.024)
            for t in (0.02, 0.5, 0.98):
                m.rod(mat, (x, rise * t, -run * t), (x, rise * t + 1.0, -run * t), 0.022)
    return m


stairs(KIT.add("st_stair_2", Mesh()), 2.0, 2.4)
stairs(KIT.add("st_stair_4", Mesh()), 4.0, 4.8)


@piece()
def st_door_leaf(m):
    """Sliding leaf for st_wall_door; use it with Place.moving(kind='door', travel=(1.35, 0, 0))."""
    m.box("white_panel", (1.42, 2.32, 0.07), (0, 1.16, -0.17), bevel=0.02)
    for y in (0.5, 1.75):
        m.box("wall_panel", (1.16, 0.75 if y > 1 else 0.7, 0.09), (0, y, -0.17), bevel=0.03)
    m.box("glass_dark", (0.5, 0.4, 0.1), (0, 1.8, -0.17), bevel=0.02)
    m.box("yellow", (1.42, 0.08, 0.075), (0, 1.13, -0.17), bevel=0)
    m.collide((1.42, 2.32, 0.09), (0, 1.16, -0.17))


# ---------------------------------------------------------------- outside
def module(m, r=6.0, length=12.0, windows=0.35, seed=1, mat="white_panel", accent="orange_panel", ribs=3, seg=24, lit=0.6):
    """Pressure drum with raised panels, window rows, ribs and small fittings."""
    g = np.random.default_rng(seed)
    alongz = rx(90)
    L = length
    m.lathe("steel_dark", [(0, -L / 2), (r * 0.72, -L / 2), (r * 0.94, -L / 2 + 0.35), (r * 0.97, -L / 2 + 0.6), (r * 0.97, L / 2 - 0.6),
                           (r * 0.94, L / 2 - 0.35), (r * 0.72, L / 2), (0, L / 2)], rot=alongz, seg=seg)
    n, k = seg, max(3, round(L / 2.2))
    w, d = 2 * r * math.sin(math.pi / n), (L - 1.4) / k
    for i in range(n):
        a = 360 * (i + 0.5) / n
        row_win = g.random() < windows
        for j in range(k):
            u = g.random()
            z = -L / 2 + 0.7 + d * (j + 0.5)
            rot = rz(a) @ ry(90)
            at = rz(a) @ np.array([r * 0.985, 0, z])
            if u < 0.07:
                continue
            pm = accent if u > 0.965 else ("wall_panel" if u > 0.8 else "wall_panel_dark" if u > 0.72 else mat)
            m.box(pm, (d - 0.05, w - 0.05, 0.12), at, rot, bevel=0.0, skip="-z")
            if row_win and u < 0.7:
                for q in (-0.25, 0.25):
                    m.box("window_warm" if g.random() < lit else "glass_dark", (d * 0.3, w * 0.38, 0.05),
                          rz(a) @ np.array([r * 0.985 + 0.08, 0, z + q * d]), rot, skip="-z")
    for e in (-1, 1):  # round hatch and frame on each end
        rot, z = rx(90 * e), e * L / 2
        m.lathe("wall_panel", [(r * 0.3, 0), (r * 0.3, 0.25), (r * 0.24, 0.3)], (0, 0, z), rot, seg=16)
        m.lathe("steel", [(r * 0.24, 0.12), (0, 0.16)], (0, 0, z), rot, seg=16)
        for q in range(8):
            d = rz(45 * q)
            m.box("steel", (r * 0.38, 0.16, 0.16), d @ np.array([r * 0.5, 0, z]), d, bevel=0)
    for i in range(ribs):
        z = -L / 2 + 0.5 + (L - 1) * i / max(ribs - 1, 1)
        m.lathe("steel", [(r * 0.98, -0.16), (r * 1.045, -0.16), (r * 1.045, 0.16), (r * 0.98, 0.16)],
                at=(0, 0, z), rot=alongz, seg=seg)
    for _ in range(10):
        a, z = g.random() * 360, (g.random() - 0.5) * (L - 2)
        s = 0.3 + 0.7 * g.random(3)
        m.box(["steel", "wall_panel", "steel_dark"][g.integers(3)], s, rz(a) @ np.array([r * 1.02, 0, z]), rz(a), skip="-x")
    m.collide((r * 1.5, r * 1.5, L), (0, 0, 0)).collide((r * 2, r * 0.8, L), (0, 0, 0)).collide((r * 0.8, r * 2, L), (0, 0, 0))
    return m


for _i in range(3):
    module(KIT.add(f"ex_module_{'abc'[_i]}", Mesh()), seed=11 + _i, windows=(0.4, 0.75, 0.1)[_i])
module(KIT.add("ex_module_small", Mesh()), r=3.0, length=8, seed=21, seg=16, windows=0.4)
module(KIT.add("ex_spoke_12", Mesh()), r=2.4, length=12, seed=31, seg=12, windows=0.15, ribs=4)


def drum_dark(m, r=6.0, length=12.0, bars=28, seg=24, rings=5):
    """Dark service drum under a cage of pale bars."""
    alongz, L = rx(90), length
    m.lathe("steel_dark", [(0, -L / 2), (r * 0.9, -L / 2), (r * 0.92, -L / 2 + 0.3), (r * 0.92, L / 2 - 0.3), (r * 0.9, L / 2), (0, L / 2)],
            rot=alongz, seg=seg)
    for i in range(bars):
        a = rz(360 * i / bars)
        m.box("wall_panel", (0.3, 0.3, L - 0.4), a @ np.array([r * 0.97, 0, 0]), a, bevel=0, skip="-x-z+z")
    for i in range(rings):
        z = -L / 2 + 0.35 + (L - 0.7) * i / (rings - 1)
        m.lathe("white_panel", [(r * 0.9, -0.3), (r * 1.03, -0.3), (r * 1.03, 0.3), (r * 0.9, 0.3)], (0, 0, z), alongz, seg=seg)
    m.collide((r * 1.5, r * 1.5, L), (0, 0, 0)).collide((r * 2, r * 0.8, L), (0, 0, 0)).collide((r * 0.8, r * 2, L), (0, 0, 0))
    return m


drum_dark(KIT.add("ex_drum_dark", Mesh()))
# Low-detail drum for anything always seen from more than about 500 m.
module(KIT.add("ex_module_low", Mesh()), length=12, seed=41, seg=10, ribs=2, windows=0.4)


@piece()
def ex_truss_12(m):
    """Square lattice boom, 3 m wide."""
    c = 1.5
    for x in (-c, c):
        for y in (-c, c):
            m.box("steel", (0.2, 0.2, 12), (x, y, 0), bevel=0)
    for i in range(4):
        z = -6 + 3 * i
        for f in range(4):
            r = rz(90 * f)
            p = lambda *v: r @ np.array(v, float)
            m.beam("steel", p(-c, c, z), p(c, c, z), 0.12)
            m.beam("steel", p(-c, c, z), p(c, c, z + 3), 0.09)
    m.collide((3.2, 3.2, 12), (0, 0, 0))


@piece()
def ex_tanks(m):
    """Eight round tanks on a frame, 12 m long."""
    m.box("steel_dark", (0.8, 0.8, 12), (0, 0, 0), bevel=0)
    for i in range(4):
        for s in (-1, 1):
            z = -4.5 + 3 * i
            mat = "gold_foil" if (i, s) in ((1, 1), (2, -1)) else "white_panel"
            m.sphere(mat, 1.35, (s * 1.7, 0, z), seg=20, rings=12)
            m.beam("steel", (0, 0, z), (s * 1.7, 0, z), 0.25)
            m.lathe("steel_dark", [(1.36, -0.06), (1.4, -0.06), (1.4, 0.06), (1.36, 0.06)], (s * 1.7, 0, z), seg=20)
    m.collide((6.2, 2.8, 12), (0, 0, 0))


@piece()
def ex_solar_wing(m):
    """Panel wing 24 x 8 m, held at the origin, reaching along +X."""
    m.beam("steel", (0, 0, 0), (25, 0, 0), 0.3)
    for i in range(6):
        for s in (-1, 1):
            m.box("solar", (3.8, 0.04, 3.7), (3 + 4 * i, 0, s * 2.1), bevel=0)
            m.box("steel_bright", (3.94, 0.03, 3.84), (3 + 4 * i, -0.02, s * 2.1), bevel=0)
            for k in range(1, 4):
                m.box("steel", (0.03, 0.05, 3.7), (1.1 + 4 * i + k * 0.95, 0.002, s * 2.1), bevel=0)
    m.collide((25, 0.3, 8), (12.5, 0, 0))


@piece()
def ex_radiator(m):
    """Folding heat panels 12 x 5 m, held at the origin, reaching along +X."""
    for i in range(6):
        m.box("white_panel", (1.9, 0.08, 5), (1.2 + 2 * i, 0, 0), rz(6 if i % 2 else -6), bevel=0.02)
    for z in (-2.3, 2.3):
        m.rod("steel", (0, 0.1, z), (12.2, 0.1, z), 0.08)
    m.collide((12, 0.5, 5), (6, 0, 0))


@piece()
def ex_dish(m):
    """Dish 6 m across on a short mast, looking up +Y."""
    m.cyl("steel", 0.25, 2.2, seg=10)
    m.lathe("white_panel", [(0.2, 2.2), (1.5, 2.5), (2.4, 3.1), (3.0, 3.9)], seg=28)
    m.lathe("wall_panel", [(3.0, 3.95), (2.4, 3.18), (1.5, 2.6), (0.0, 2.35)], seg=28)
    for a in range(3):
        d = ry(120 * a) @ np.array([2.2, 2.95, 0])
        m.rod("steel", d, (0, 5.0, 0), 0.04)
    m.cyl("steel_dark", 0.22, 0.5, (0, 4.8, 0), seg=10)


@piece()
def ex_dock_collar(m):
    """Docking ring, open end at z=0 facing +Z."""
    m.lathe("steel", [(1.3, 0), (1.9, 0), (1.9, 0.3), (1.6, 0.6), (1.6, 2.0)], rot=rx(-90), seg=32)
    m.lathe("rubber", [(1.32, -0.05), (1.5, -0.08), (1.62, -0.05)], rot=rx(-90), seg=32)
    m.lathe("steel_dark", [(1.3, 2.0), (1.3, 0)], rot=rx(-90), seg=32)
    for a in range(4):
        d = rz(90 * a + 45)
        m.box("yellow", (0.3, 0.3, 0.7), d @ np.array([2.0, 0, -0.3]), d)
        m.box("lamp_green", (0.1, 0.1, 0.04), d @ np.array([1.75, 0, 0.02]), d, bevel=0)


@piece()
def ex_box_12(m):
    """Square service block, 8 x 8 x 12 m."""
    g = np.random.default_rng(5)
    m.box("wall_panel_dark", (7.6, 7.6, 12), bevel=0.2, solid=True)
    for f in range(4):
        r = rz(90 * f)
        for i in range(3):
            for j in range(4):
                if g.random() < 0.85:
                    t = 0.15 + 0.35 * g.random()
                    m.box("white_panel" if g.random() < 0.75 else "orange_panel" if g.random() < 0.3 else "wall_panel",
                          (2.4, t, 2.8), r @ np.array([-2.5 + 2.5 * i, 3.8 + t / 2, -4.4 + 2.95 * j]), r, bevel=0.04)


@piece()
def ex_nav_light(m):
    m.cyl("steel_dark", 0.12, 0.5, seg=8)
    m.sphere("lamp_red", 0.16, (0, 0.6, 0), seg=10, rings=6)


# ---------------------------------------------------------------- props
@piece(far=90)
def pr_workbench(m):
    m.box("timber_pale", (2.4, 0.07, 0.8), (0, 0.9, 0), bevel=0.01)
    for x in (-1.08, 1.08):
        for z in (-0.32, 0.32):
            m.box("steel_dark", (0.09, 0.87, 0.09), (x, 0.435, z))
        m.box("steel_dark", (0.06, 0.06, 0.6), (x, 0.8, 0))
    m.box("steel", (2.1, 0.03, 0.6), (0, 0.28, 0))
    m.box("steel_dark", (0.5, 0.03, 0.36), (0.65, 0.95, 0.0), bevel=0.008)
    m.box("steel_dark", (0.5, 0.34, 0.025), (0.65, 1.13, -0.2), rx(-14))
    m.box("screen_lit", (0.46, 0.3, 0.01), (0.65, 1.132, -0.186), rx(-14), bevel=0)
    m.cyl("teal", 0.055, 0.12, (-0.75, 0.935, 0.1), seg=14)
    m.box("yellow", (0.34, 0.06, 0.09), (0.05, 0.965, 0.1), ry(20))
    m.rod("steel_bright", (-0.45, 0.95, 0.2), (-0.15, 0.95, 0.05), 0.012)
    m.collide((2.4, 0.95, 0.8), (0, 0.475, 0))


def cart(m, mat):
    m.box(mat, (0.95, 0.72, 0.55), (0, 0.6, 0), bevel=0.025)
    for i in range(4):
        m.box(mat, (0.86, 0.14, 0.03), (0, 0.34 + 0.17 * i, 0.28), bevel=0.012)
        m.box("steel_bright", (0.5, 0.018, 0.03), (0, 0.38 + 0.17 * i, 0.305), bevel=0)
    m.box("rubber", (0.97, 0.025, 0.57), (0, 0.97, 0), bevel=0.008)
    m.rod("steel_bright", (-0.56, 0.9, -0.2), (-0.56, 0.9, 0.2), 0.016)
    for x in (-0.38, 0.38):
        for z in (-0.2, 0.2):
            m.rod("rubber", (x - 0.025, 0.09, z), (x + 0.025, 0.09, z), 0.09, seg=12, caps=True)
            m.box("steel_dark", (0.05, 0.12, 0.05), (x, 0.2, z), bevel=0)
    m.collide((1.0, 0.98, 0.58), (0, 0.49, 0))


for _c in ("teal", "red", "yellow"):
    cart(KIT.add(f"pr_tool_cart_{_c}", Mesh(), 90), _c)


@piece(far=70)
def pr_cone(m):
    m.box("rubber", (0.38, 0.03, 0.38), (0, 0.015, 0))
    pr = [(0.14, 0.03), (0.105, 0.22), (0.075, 0.38), (0.03, 0.62), (0.0, 0.625)]
    m.lathe("plastic_orange", pr[:2], seg=16)
    m.lathe("white", pr[1:3], seg=16)
    m.lathe("plastic_orange", pr[2:], seg=16)


def crate(m, s, mat):
    """Standard crate cube of side s with corner irons and strap slots."""
    m.box(mat, (s - 0.06, s - 0.06, s - 0.06), (0, s / 2, 0), bevel=0.02, solid=False)
    for x in (-1, 1):
        for y in (0, 1):
            for z in (-1, 1):
                m.box("steel_dark", (0.16, 0.16, 0.16), (x * (s / 2 - 0.08), 0.08 + y * (s - 0.16), z * (s / 2 - 0.08)), bevel=0.015)
    for f in range(4):
        r = ry(90 * f)
        for q in (0.3, 0.7):
            m.box(mat, (s * 0.8, 0.05, 0.03), r @ np.array([0, s * q, s / 2 - 0.02]), r, bevel=0.01)
        m.box("paint_white", (0.24, 0.16, 0.004), r @ np.array([s * 0.2, s * 0.5, s / 2 - 0.028]), r, bevel=0)
    m.collide((s, s, s), (0, s / 2, 0))


for _c in ("green", "orange", "white", "teal"):
    crate(KIT.add(f"pr_crate_{_c}", Mesh(), 160), 1.25, _c)


@piece(far=90)
def pr_locker(m):
    m.box("blue_grey", (1.2, 2.0, 0.5), (0, 1.0, 0), bevel=0.015, solid=True)
    for i in range(3):
        x = -0.4 + 0.4 * i
        m.box("blue_grey", (0.38, 1.88, 0.02), (x, 1.0, 0.26), bevel=0.008)
        m.box("steel_bright", (0.02, 0.16, 0.03), (x + 0.13, 1.05, 0.28), bevel=0.005)
        for k in range(3):
            m.box("black", (0.2, 0.012, 0.004), (x, 1.68 + 0.05 * k, 0.272), bevel=0)


@piece(far=120)
def pr_terminal(m):
    """Standing screen for jobs, map or door controls. Its use point is about 0.8 m in front."""
    m.box("steel_dark", (0.5, 0.05, 0.4), (0, 0.025, 0))
    m.box("wall_panel_dark", (0.16, 1.0, 0.14), (0, 0.5, -0.05), bevel=0.02)
    m.box("steel_dark", (0.72, 0.5, 0.08), (0, 1.24, 0), rx(-20), bevel=0.02)
    m.box("screen_lit", (0.64, 0.42, 0.01), (0, 1.255, 0.04), rx(-20), bevel=0, color=0.55)
    m.collide((0.7, 1.5, 0.35), (0, 0.75, 0))


@piece(far=90)
def pr_bench(m):
    for z in (-0.13, 0.0, 0.13):
        m.box("timber", (1.8, 0.04, 0.11), (0, 0.45, z))
    for x in (-0.7, 0.7):
        m.box("steel_dark", (0.06, 0.43, 0.36), (x, 0.215, 0))
    m.collide((1.8, 0.47, 0.42), (0, 0.235, 0))


@piece(far=90)
def pr_drum(m):
    m.lathe("blue_grey", [(0, 0), (0.29, 0), (0.3, 0.02), (0.3, 0.28), (0.315, 0.3), (0.3, 0.32), (0.3, 0.58), (0.315, 0.6),
                          (0.3, 0.62), (0.3, 0.88), (0.29, 0.9), (0.28, 0.87), (0, 0.87)], seg=20)
    m.collide((0.56, 0.9, 0.56), (0, 0.45, 0))


@piece(far=200)
def pr_scaffold(m):
    """Work stand 3 x 2 m with a deck at 3 m. Pair with a stair of your own."""
    for x in (-1.5, 1.5):
        for z in (-1, 1):
            m.rod("yellow", (x, 0.1, z), (x, 4.05, z), 0.04)
            m.rod("rubber", (x - 0.03, 0.09, z), (x + 0.03, 0.09, z), 0.09, seg=12, caps=True)
    m.box("grating", (3.1, 0.03, 2.1), (0, 2.985, 0), bevel=0)
    for z in (-1, 1):
        for y in (0.4, 2.9, 3.55, 4.05):
            m.rod("yellow", (-1.5, y, z), (1.5, y, z), 0.03)
        m.rod("yellow", (-1.5, 0.4, z), (1.5, 2.9, z), 0.025)
    for y in (0.4, 2.9):
        for x in (-1.5, 1.5):
            m.rod("yellow", (x, y, -1), (x, y, 1), 0.03)
    m.collide((3.1, 0.1, 2.1), (0, 2.95, 0))
    for z in (-1, 1):
        m.collide((3.1, 1.1, 0.06), (0, 3.55, z))
        for x in (-1.5, 1.5):
            m.collide((0.1, 2.9, 0.1), (x, 1.45, z))
