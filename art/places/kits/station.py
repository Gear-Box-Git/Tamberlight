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

from ..kit.borrow import crate as cargo_crate
from ..kit.mesh import I3, Mesh, _rgb, rx, ry, rz, smooth_path
from ..kit.place import Kit
from ..kit.screens import page
from . import props as pp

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
            e = 0.03  # held back from the opening, whose edge is the frame's own
            m.slab("steel_dark", x0 + (e if x0 == a / 2 else 0), x1 - (e if x1 == -a / 2 else 0), y0 + (e if y0 else 0), y1, -t, -0.05, bevel=0)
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
        m.sphere("yellow", 0.0245, (x, 1.08, 0), seg=8, rings=4)  # closes the corner of the two pipes
    for y in (0.55, 1.08):
        m.rod("yellow", (-1, y, 0), (1, y, 0), 0.024)
    m.box("yellow", (2, 0.1, 0.012), (0, 0.06, 0), bevel=0)
    m.collide((2.04, 1.1, 0.08), (0, 0.55, 0))


NEWEL = 0.03  # radius of a stair's end posts; deck rails that end in one are closed by it
ON_EDGE = np.array([[0, -1, 0], [0, 0, 1], [-1, 0, 0]], float)  # an outline of (along the run, height), standing on edge


def stairs(m, rise, run, width=1.1, mat="yellow", tread="grating", rails=True, nose=0.0):
    """Metal stair climbing towards -Z from the origin to (0, rise, -run). `nose` lifts the edge of each step a hair above its tread."""
    n = math.ceil(rise / 0.2)
    for i in range(n):
        y, z = rise * (i + 1) / n, -run * (i + 0.5) / n
        m.box(tread, (width + 0.012, 0.02, run / n + 0.05), (0, y - 0.01, z), bevel=0)
        m.box("steel_dark", (width + 0.012, 0.04, 0.02), (0, y - 0.02 + nose, z + run / n / 2), bevel=0)
        m.collide((width, 0.2, run / n + 0.02), (0, y - 0.1, z))
    for s in (-1, 1):
        x = s * (width / 2 + 0.03)
        # the side plate, cut level with the floor below and just under the deck above, so that nothing pokes through
        up, on = 0.1 / math.cos(math.atan2(rise, run)), run / rise
        side = [(-up * on, 0), (up * on, 0), (run, rise - up), (run, rise - 0.036), (run - (up + 0.036) * on, rise - 0.036)]
        m.prism(mat, side, 0.05, (x + 0.025, 0, 0), ON_EDGE)
        if rails:
            m.collide((0.06, 1.1 * math.cos(math.atan2(rise, run)), math.hypot(rise, run)),
                      (x, rise / 2 + 0.55, -run / 2), rx(math.degrees(math.atan2(rise, run))))
            for up in (0.55, 1.0):
                m.rod(mat, (x, up, 0), (x, rise + up, -run), 0.024)
            for t in (0, 0.5, 1):  # a post at each end that the rails run into, as high as the rails round a deck
                y, high = rise * t, 1.0 if t == 0.5 else 1.08
                m.rod(mat, (x, y - (0.04 if t == 1 else 0), -run * t), (x, y + high, -run * t), NEWEL)
                m.sphere(mat, NEWEL + 0.0005, (x, y + high, -run * t), seg=8, rings=4)
    return m


stairs(KIT.add("st_stair_2", Mesh()), 2.0, 2.4)
stairs(KIT.add("st_stair_4", Mesh()), 4.0, 4.8)


@piece()
def st_door_leaf(m):
    """Sliding leaf for st_wall_door; use it with Place.moving(kind='door', travel=(1.35, 0, 0))."""
    at = (0, 0, -0.17)  # drawn flat, then stood up: a prism's -Z is the door's up
    flat = lambda w, a, b: [(-w / 2, -a), (w / 2, -a), (w / 2, -b), (-w / 2, -b)]
    pane = flat(0.5, 1.6, 2.0)
    for w, a, b, t in ((1.42, 0, 2.32, 0.07), (1.16, 1.375, 2.125, 0.09)):
        q = Mesh()
        q.prism("white_panel" if t < 0.08 else "wall_panel", flat(w, a, b), t, (0, -t / 2, 0), holes=[pane])
        m.merge(q, at, rx(90))
    m.box("wall_panel", (1.16, 0.7, 0.09), (0, 0.5, -0.17), bevel=0.03)
    m.box("glass", (0.5, 0.4, 0.02), (0, 1.8, -0.17), bevel=0)  # you can see into the room behind
    for x in (-0.25, 0.25):
        m.box("steel_dark", (0.03, 0.43, 0.104), (x, 1.8, -0.17), bevel=0.005)
    for y in (1.6, 2.0):
        m.box("steel_dark", (0.53, 0.03, 0.104), (0, y, -0.17), bevel=0.005)
    m.box("yellow", (1.422, 0.08, 0.075), (0, 1.13, -0.17), bevel=0)
    m.collide((1.42, 2.32, 0.09), (0, 1.16, -0.17))


# ---------------------------------------------------------------- outside
def module(m, r=6.0, length=12.0, windows=0.35, seed=1, mat="hull_white", accent="hull_orange", ribs=3, seg=24, lit=0.6, near=""):
    """Pressure drum along Z: a round skin with frames, belts of windows, a service belt, pipes, grab rails and a hatch.
    `windows` is how much of the length has windows and `lit` how many of them glow. `near` marks small fittings, as in hullwork.split."""
    g = np.random.default_rng(seed)
    alongz, L = rx(90), length
    seg = max(seg, int(16 + 4.5 * r))
    ring = lambda mt, pr, sg=seg: m.lathe(mt, pr, rot=alongz, seg=sg)  # profile runs along +Z
    e = min(1.0, r * 0.2)
    # ends: a dished cap with a rim
    for s in (-1, 1):
        cap = [(r * 0.62, 0), (r * 0.8, 0.10 * e), (r * 0.93, 0.35 * e), (r, e)]
        q = Mesh().lathe("hull_grey", cap, seg=seg, crease=60).lathe("hull_dark", [(0, 0.12), (r * 0.62, 0.12), (r * 0.62, 0)], seg=seg)
        q.lathe("steel", [(r * 0.34, 0.12), (r * 0.34, -0.2), (r * 0.27, -0.24), (r * 0.27, 0.06), (0, 0.06)][::-1], seg=20)
        m.merge(q, (0, 0, s * L / 2), rx(-90 if s > 0 else 90), col=False)
    # the barrel, zone by zone, with a frame between zones
    z0, z1 = -L / 2 + e, L / 2 - e
    n = max(1, round((z1 - z0) / (2.6 + r * 0.12)))
    kinds = ["win"] * round(n * windows)
    kinds = (kinds + ["belt"] * (1 if n > 2 else 0) + ["skin"] * n)[:n]
    g.shuffle(kinds)
    w = (z1 - z0) / n
    stripe = g.random() < 0.45
    for i, kind in enumerate(kinds):
        a, b = z0 + w * i, z0 + w * (i + 1)
        if kind == "skin":
            ring(mat if g.random() < 0.75 else "hull_grey", [(r, a), (r, b)])
            if stripe:
                ring(accent, [(r + 0.012, a + w * 0.68), (r + 0.012, a + w * 0.84)])
                stripe = False
        elif kind == "win":
            c, h = (a + b) / 2, min(0.62, w * 0.24)
            ring(mat, [(r, a), (r, c - h - 0.1), (r + 0.1, c - h - 0.02), (r + 0.1, c - h + 0.08), (r - 0.06, c - h + 0.12)])
            ring(mat, [(r - 0.06, c + h - 0.12), (r + 0.1, c + h - 0.08), (r + 0.1, c + h + 0.02), (r, c + h + 0.1), (r, b)])
            ring("hull_dark", [(r - 0.06, c - h + 0.12), (r - 0.06, c + h - 0.12)])
            k = max(6, int(2 * math.pi * r / 1.5))
            ww = 2 * math.pi * r / k
            for j in range(k):
                q = rz(360 * (j + 0.5) / k)
                if g.random() < 0.86:
                    m.box("window_warm" if g.random() < lit else "glass_dark", (0.04, ww * 0.66, 2 * h - 0.36), q @ np.array([r - 0.045, 0, c]), q, skip="-x",
                          color=0.6 + 0.4 * g.random())
                q = rz(360 * j / k)
                m.box(mat, (0.14, 0.12, 2 * h - 0.2), q @ np.array([r, 0, c]), q, bevel=0, skip="-x-z+z")
        else:  # machinery between two rims
            ring(mat, [(r, a), (r, a + 0.3), (r * 0.93, a + 0.32)])
            ring(mat, [(r * 0.93, b - 0.32), (r, b - 0.3), (r, b)])
            ring("hull_dark", [(r * 0.93, a + 0.32), (r * 0.93, b - 0.32)])
            ang = 0.0
            while ang < 352:
                sp = math.degrees((0.5 + 1.3 * g.random()) / r)
                q = rz(ang + sp / 2)
                d = r * 0.07 + 0.05 + 0.15 * g.random()
                m.box(["hull_grey", "steel_dark", mat, "steel"][g.integers(4)], (d, math.radians(sp) * r * 0.86, (w - 0.8) * (0.55 + 0.45 * g.random())),
                      q @ np.array([r * 0.93 + d / 2 - 0.02, 0, (a + b) / 2]), q, bevel=0.03)
                ang += sp
    for z in [z0 + w * i for i in range(n + 1)]:
        ring("hull_grey", [(r - 0.01, z - 0.17), (r + 0.09, z - 0.13), (r + 0.09, z + 0.13), (r - 0.01, z + 0.17)])
    # along the length: pipe runs, grab rails, a crew hatch, heat panels
    for _ in range(2 if r > 4 else 1):
        q = rz(360 * g.random())
        for k in range(2 if r > 4 else 1):
            y, rr = 0.34 * k, 0.07 + 0.05 * g.random()
            x = math.sqrt(max(r * r - y * y, 0)) + 0.13 + rr
            m.rod(("steel" if k else "hull_white") + near, q @ np.array([x, y, z0]), q @ np.array([x, y, z1]), rr, seg=8, caps=True)
        for i in range(n + 1):
            m.box("steel_dark" + near, (0.36, 0.8 if r > 4 else 0.3, 0.12), q @ np.array([r + 0.12, 0.17 if r > 4 else 0, z0 + w * i]), q, bevel=0)
    if r > 4:
        skins = [i for i, k in enumerate(kinds) if k == "skin"]
        for i in skins[:2]:
            q, z = rz(360 * g.random()), z0 + w * (i + 0.5)
            if g.random() < 0.5:  # heat panels
                for j in range(9):
                    qq = q @ rz(math.degrees(0.24 / r) * (j - 4))
                    m.box("white" + near, (0.24, 0.03, w * 0.72), qq @ np.array([r + 0.12, 0, z]), qq, bevel=0)
            else:  # round hatch with a rim and rails
                t = q @ ry(90)
                h = Mesh().lathe("steel_dark" + near, [(0.95, -0.08), (0.95, 0.16), (0.72, 0.18), (0.72, 0.08), (0, 0.10)], rot=rx(90), seg=24)
                h.rod("steel" + near, (-0.3, 0, 0.16), (0.3, 0, 0.16), 0.03, caps=True)
                for sg in (-1, 1):
                    h.tube("yellow" + near, [(sg * 1.2, -0.6, -0.1), (sg * 1.2, -0.6, 0.16), (sg * 1.2, 0.6, 0.16), (sg * 1.2, 0.6, -0.1)], 0.03, 6)
                m.merge(h, q @ np.array([r, 0, z]), t, col=False)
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
        m.box("hull_grey", (0.3, 0.3, L - 0.4), a @ np.array([r * 0.97, 0, 0]), a, bevel=0, skip="-x-z+z")
    for i in range(rings):
        z = -L / 2 + 0.35 + (L - 0.7) * i / (rings - 1)
        m.lathe("hull_white", [(r * 0.9, -0.3), (r * 1.03, -0.3), (r * 1.03, 0.3), (r * 0.9, 0.3)], (0, 0, z), alongz, seg=seg)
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
def bench(m):
    """Bench 2.4 x 0.8 m, top at 0.935, with a back rail, a shelf, a drawer and a vice-proof frame."""
    m.box("timber_pale", (2.4, 0.055, 0.8), (0, 0.9075, 0), bevel=0.006)
    m.box("steel_satin", (2.4, 0.05, 0.006), (0, 0.905, 0.402), bevel=0.002)
    for x in (-1.08, 1.08):
        for z in (-0.32, 0.32):
            m.box("steel_dark", (0.07, 0.86, 0.07), (x, 0.45, z), bevel=0.004)
            m.box("steel_dark", (0.12, 0.012, 0.12), (x, 0.014, z), bevel=0.003)
            m.cyl("rubber", 0.03, 0.01, (x, 0, z), seg=12)
        for y in (0.22, 0.85):
            m.box("steel_dark", (0.05, 0.05, 0.6), (x, y, 0), bevel=0.003)
    for z in (-0.33, 0.33):
        m.box("steel_dark", (2.1, 0.05, 0.04), (0, 0.22, z), bevel=0.003)
        m.box("steel_dark", (2.1, 0.05, 0.04), (0, 0.855, z), bevel=0.003)
    m.box("timber", (2.1, 0.024, 0.68), (0, 0.257, 0), bevel=0.003)
    m.box("steel_dark", (0.62, 0.15, 0.6), (-0.7, 0.775, 0.04), bevel=0.004)
    m.box("blue_grey", (0.6, 0.13, 0.012), (-0.7, 0.775, 0.346), bevel=0.004)
    m.box("steel_clean", (0.2, 0.012, 0.012), (-0.7, 0.79, 0.372), bevel=0.003)
    for x in (-0.79, -0.61):
        m.box("steel_clean", (0.012, 0.012, 0.03), (x, 0.79, 0.362), bevel=0.002)
    m.collide((2.4, 0.95, 0.8), (0, 0.475, 0))


BENCH = 0.935


@piece(far=90)
def pr_workbench(m):
    """Electrical bench: laptop, meter, lamp, tea."""
    bench(m)
    b = BENCH
    pp.laptop(m, (0.6, b, -0.08), -8, "notes")
    pp.meter(m, (0.12, b, 0.0), 14)
    pp.bench_lamp(m, (-0.12, b, -0.26), 20)
    pp.mug(m, (0.98, b, 0.1), 40, "#2F5A5C")
    pp.bins(m, (-0.8, b, -0.28), 0, 4, 2, 1)
    pp.screwdriver(m, (-0.5, b, 0.14), 24)
    pp.screwdriver(m, (-0.44, b, 0.22), 12, "#2F5A5C", 0.19)
    pp.rag(m, (-0.92, b, 0.14), 10)
    pp.toolbox(m, (-0.55, 0.269, 0.02), 0, "#2F5A5C")
    pp.carton(m, (0.25, 0.269, 0.0), 4, (0.42, 0.26, 0.4), label="FUSES", seed=1)
    pp.carton(m, (0.76, 0.269, 0.05), -5, (0.34, 0.2, 0.34), "#94703F", "LAMPS")


@piece(far=90)
def pr_workbench_b(m):
    """Fitter's bench: a vice, spanners in a row, a hammer, grease."""
    bench(m)
    b = BENCH
    pp.vice(m, (0.8, b, 0.16), 0)
    for i in range(6):
        pp.spanner(m, (-0.62 + 0.052 * i, b, 0.05 + 0.012 * i), 90, 0.27 - 0.026 * i)
    pp.hammer(m, (-0.02, b, 0.18), 18)
    pp.toolbox(m, (-0.88, b, -0.18), 8)
    pp.tin(m, (0.2, b, -0.24), 10, "#B8923A", "GREASE")
    pp.tin(m, (0.34, b, -0.28), -12, "#2F5A5C", "SEALANT", 0.04, 0.15)
    pp.rag(m, (0.42, b, 0.06), 40, "#8C7A60", 5)
    pp.clipboard(m, (-0.32, b, -0.2), -16, "gear_check")
    m.lathe("rubber", [(0.09, 0), (0.17, 0.0), (0.18, 0.03), (0.17, 0.06), (0.09, 0.06), (0.09, 0)], (0.5, 0.269, 0), seg=28)
    pp.tote(m, (-0.3, 0.269, 0.02), 0, (0.6, 0.24, 0.42), "#3F4A52", "OIL RAGS")


@piece(far=90)
def pr_workbench_c(m):
    """Parts bench: a stripped pump, drawings, bins, a lamp."""
    bench(m)
    b = BENCH
    pp.armature(m, (0.05, b, -0.02), 12)
    pp.bench_lamp(m, (0.42, b, -0.27), -25)
    pp.bins(m, (0.85, b, -0.28), 0, 4, 1, 4)
    m.printed("workshop", "pump", at=(-0.67, b, -0.02), rot=rx(-90), hold="lying", curl=0.02, shadow=False)
    pp.mug(m, (-0.42, b, -0.27), 200, "#B9502A")
    pp.spanner(m, (0.32, b, 0.22), 160, 0.22)
    pp.screwdriver(m, (0.56, b, 0.2), 172, "#B8923A")
    pp.meter(m, (0.85, b, 0.1), -20)
    pp.carton(m, (-0.5, 0.269, 0.0), 3, (0.5, 0.3, 0.42), label="PUMP SEALS")
    pp.toolbox(m, (0.35, 0.269, 0.04), -6, "#1F4A38")


def cart(m, mat):
    """Drawer trolley, 0.95 wide, with a tubular push handle on the -X end."""
    m.box(mat, (0.95, 0.72, 0.55), (0, 0.6, 0), bevel=0.012)
    for i, (y, h) in enumerate(((0.33, 0.17), (0.505, 0.16), (0.67, 0.15), (0.82, 0.13))):
        m.box("black", (0.89, h + 0.008, 0.004), (0, y, 0.2755), bevel=0)
        m.box(mat, (0.88, h, 0.022), (0, y, 0.281), bevel=0.005)
        m.box("steel_clean", (0.5, 0.016, 0.012), (0, y + h * 0.18, 0.320), bevel=0.004)
        for x in (-0.23, 0.23):
            m.box("steel_clean", (0.014, 0.014, 0.034), (x, y + h * 0.18, 0.304), bevel=0.002)
        m.box("paper", (0.07, 0.026, 0.0012), (0.37, y + h * 0.2, 0.2925), bevel=0, color="#E9E0C9")
        m.text("plastic", ("LARGE", "SOCKET", "SMALL", "PENS")[i], 0.012, (0.37, y + h * 0.2 - 0.006, 0.2933), depth=0.0005, color="#26282A")
    m.box("rubber", (0.97, 0.018, 0.57), (0, 0.968, 0), bevel=0.006)
    for a, b, c, d in ((-0.485, 0.485, -0.285, -0.273), (-0.485, 0.485, 0.273, 0.285), (-0.485, -0.473, -0.285, 0.285), (0.473, 0.485, -0.285, 0.285)):
        m.slab("rubber", a, b, 0.96, 0.992, c, d, bevel=0.003)
    for z in (-0.2, 0.2):  # arms, bolted to the end panel, that carry the handle
        m.box("steel_clean", (0.006, 0.06, 0.05), (-0.478, 0.82, z), bevel=0.002)
        m.tube("steel_clean", smooth_path([(-0.476, 0.82, z), (-0.54, 0.84, z), (-0.575, 0.90, z), (-0.58, 0.93, z)], 5), 0.012, 8)
    m.rod("steel_clean", (-0.58, 0.935, -0.23), (-0.58, 0.935, 0.23), 0.0145, seg=12, caps=True)
    m.rod("rubber", (-0.58, 0.935, -0.17), (-0.58, 0.935, 0.17), 0.0175, seg=12, caps=True)
    for x in (-0.38, 0.38):
        for z in (-0.2, 0.2):
            m.rod("rubber", (x - 0.022, 0.075, z), (x + 0.022, 0.075, z), 0.075, seg=18, caps=True)
            m.rod("steel_satin", (x - 0.03, 0.075, z), (x + 0.03, 0.075, z), 0.022, seg=12, caps=True)
            for s in (-1, 1):
                m.box("steel_satin", (0.004, 0.12, 0.05), (x + s * 0.029, 0.12, z), bevel=0)
            m.box("steel_satin", (0.075, 0.012, 0.09), (x, 0.183, z), bevel=0.002)
            m.cyl("steel_satin", 0.022, 0.06, (x, 0.185, z), seg=12)
    m.collide((0.98, 0.98, 0.6), (0, 0.49, 0))
    m.collide((0.12, 0.2, 0.46), (-0.54, 0.87, 0))


for _c, _load in (("teal", "a"), ("red", "b"), ("yellow", "c")):
    _m = KIT.add(f"pr_tool_cart_{_c}", Mesh(), 90)
    cart(_m, _c)
    _y = 0.977
    if _load == "a":
        pp.meter(_m, (0.22, _y, 0.02), 20)
        pp.rag(_m, (-0.2, _y, 0.05), 30)
    elif _load == "b":
        for _i in range(4):
            pp.spanner(_m, (-0.28 + 0.06 * _i, _y, 0.0), 90, 0.26 - 0.03 * _i)
        pp.tin(_m, (0.3, _y, -0.12), 0, "#B8923A", "GREASE")
    else:
        pp.hammer(_m, (-0.05, _y, 0.05), 24)
        pp.screwdriver(_m, (0.2, _y, 0.14), 170)
        pp.clipboard(_m, (0.26, _y, -0.07), 96, "tyres")


@piece(far=70)
def pr_cone(m):
    m.box("rubber", (0.38, 0.03, 0.38), (0, 0.015, 0), bevel=0.008)
    prof = [(0.145, 0.03), (0.14, 0.042), (0.107, 0.22), (0.075, 0.38), (0.031, 0.62), (0.026, 0.63), (0.02, 0.63), (0.02, 0.6)]
    m.lathe("plastic_orange", prof[:3], seg=24)
    m.lathe("paint_white", [(prof[2][0] + 0.001, prof[2][1]), (prof[3][0] + 0.001, prof[3][1])], seg=24)
    m.lathe("plastic_orange", prof[3:], seg=24)
    m.lathe("black", [(0.02, 0.6), (0, 0.6)], seg=12)


def crate(m, s, color):
    """The game's own cargo crate at side `s`, so that the ones standing about match the ones people carry."""
    k = s / 0.6
    q = cargo_crate("white" if color == "teal" else color)
    m.merge(q, scale=(k, k, k), tint=1.0)
    if color == "teal":
        for mat, ps in m.parts.items():  # the pale shell painted teal, dark parts kept
            m.parts[mat] = [(p, n, uv, np.where(c.min(1, keepdims=True) > 0.25, _rgb("#2F5A5C") * c / 0.62, c), i) for p, n, uv, c, i in ps]
    m.collide((s, s, s), (0, s / 2, 0))


for _c in ("green", "orange", "white", "teal"):
    crate(KIT.add(f"pr_crate_{_c}", Mesh(), 160), 1.25, _c)


@piece(far=90)
def pr_locker(m):
    """Three lockers side by side on a plinth, 1.2 x 2 x 0.5 m, back flat at z = -0.25: doors, vents, latches, name cards."""
    m.box("black", (1.16, 0.1, 0.44), (0, 0.05, -0.02), bevel=0)
    m.box("blue_grey", (1.2, 1.9, 0.46), (0, 1.05, -0.02), bevel=0.006)
    m.prism("blue_grey", [(-0.25, -0.008), (0.22, -0.008), (0.22, 0.01), (-0.25, 0.09)], 1.196, (-0.598, 2.0, 0), np.array([[0, 1, 0], [0, 0, 1], [1, 0, 0]], float))
    names = ("REEVE", "OKORO", "HALE")
    for i in range(3):
        x = -0.4 + 0.4 * i
        m.box("black", (0.392, 1.872, 0.01), (x, 1.05, 0.213), bevel=0, skip="-z")
        m.box("blue_grey", (0.384, 1.862, 0.025), (x, 1.05, 0.2285), bevel=0.004)
        for y0 in (1.70, 0.22):
            for k in range(5):
                m.box("black", (0.2, 0.007, 0.003), (x, y0 + 0.032 * k, 0.2405), bevel=0)
                m.box("blue_grey", (0.21, 0.016, 0.004), (x, y0 + 0.013 + 0.032 * k, 0.2475), rx(-32), bevel=0)
        for y in (0.4, 1.05, 1.7):
            m.rod("steel_satin", (x - 0.19, y - 0.03, 0.242), (x - 0.19, y + 0.03, 0.242), 0.006, caps=True)
        m.box("steel_satin", (0.045, 0.13, 0.006), (x + 0.14, 1.08, 0.243), bevel=0.002)
        m.box("black", (0.028, 0.075, 0.002), (x + 0.14, 1.085, 0.2465), bevel=0)
        m.box("steel_clean", (0.016, 0.06, 0.016), (x + 0.14, 1.085, 0.253), bevel=0.004)
        m.cyl("steel_clean", 0.007, 0.004, (x + 0.14, 1.032, 0.246), rx(90), seg=10)
        m.box("steel_satin", (0.12, 0.04, 0.003), (x, 1.55, 0.2425), bevel=0.001)
        m.box("paper", (0.108, 0.03, 0.001), (x, 1.55, 0.2445), bevel=0, color="#E9E0C9")
        m.text("plastic", names[i], 0.017, (x, 1.542, 0.2455), depth=0.001, color="#26282A")
    m.box("plastic", (0.09, 0.09, 0.001), (0.36, 1.35, 0.2415), rz(4), bevel=0, color="#B8923A")
    m.text("plastic", "CR", 0.05, (0.36, 1.325, 0.2425), rz(4), 0.001, color="#26282A")
    m.collide((1.2, 2.05, 0.5), (0, 1.025, 0))


def terminal(m, show):
    """Standing screen for jobs, the ship or door controls: a bolted foot, a post, and a housing held by a bracket.
    Its use point is about 0.8 m in front. The glass is 0.64 x 0.42, tilted back 20 degrees."""
    m.box("steel_dark", (0.46, 0.02, 0.4), (0, 0.01, -0.03), bevel=0.004)
    for x in (-0.19, 0.19):
        for z in (-0.19, 0.13):
            m.cyl("steel_clean", 0.014, 0.01, (x, 0.02, z), seg=6)
    m.box("wall_panel_dark", (0.14, 1.16, 0.09), (0, 0.6, -0.1), bevel=0.008)
    for s in (-1, 1):
        m.prism("wall_panel_dark", [(-0.055, 0), (0.07, 0), (-0.055, 0.2)], 0.008, (s * 0.05 - 0.004, 0.02, 0), np.array([[0, 1, 0], [0, 0, 1], [1, 0, 0]], float))
    m.tube("rubber", smooth_path([(0.05, 0.03, -0.17), (0.05, 0.1, -0.155), (0.05, 0.5, -0.15), (0.05, 0.95, -0.15), (0.04, 1.12, -0.12)], 5), 0.011, 7)
    r = rx(-20)
    c = np.array([0, 1.24, 0.0])
    at = lambda x, y, z: c + r @ np.array([x, y, z])
    m.box("steel_dark", (0.2, 0.16, 0.03), at(0, -0.02, -0.052), r, bevel=0.004)  # plate on the back of the housing
    for s in (-1, 1):  # cheeks that grip the post
        m.box("steel_dark", (0.012, 0.17, 0.13), (s * 0.077, 1.17, -0.075), bevel=0.003)
        m.rod("steel_clean", (s * 0.07, 1.14, -0.1), (s * 0.093, 1.14, -0.1), 0.014, seg=6, caps=True)
    m.box("steel_dark", (0.74, 0.54, 0.06), at(0, 0.0, -0.012), r, bevel=0.014)
    for x0, x1, y0, y1 in ((-0.37, -0.322, -0.27, 0.27), (0.322, 0.37, -0.27, 0.27), (-0.322, 0.322, 0.222, 0.27), (-0.322, 0.322, -0.27, -0.198)):  # raised rim
        m.box("steel_dark", (x1 - x0, y1 - y0, 0.016), at((x0 + x1) / 2, (y0 + y1) / 2, 0.024), r, bevel=0.004)
    page(m, show, (0.644, 0.42), at(0, 0.012, 0.0195), r)
    for i in range(5):  # keys on the lower rim
        m.box("plastic", (0.05, 0.026, 0.008), at(-0.22 + 0.075 * i, -0.234, 0.034), r, bevel=0.002, color="#5C6266" if i else "#B5602F")
    m.box("lamp_green", (0.012, 0.012, 0.002), at(0.31, -0.234, 0.0325), r, bevel=0, color=0.35)
    for k in range(6):  # vents behind
        m.box("black", (0.3, 0.008, 0.002), at(0, 0.10 + 0.022 * k, -0.0425), r, bevel=0)
    m.collide((0.72, 1.5, 0.3), (0, 0.75, -0.05))


for _n, _s in (("pr_terminal", "jobs"), ("pr_terminal_ship", "ship"), ("pr_terminal_door", "door"), ("pr_terminal_lift", "lift"), ("pr_terminal_off", "off")):
    terminal(KIT.add(_n, Mesh(), 120), _s)


@piece(far=90)
def pr_bench(m):
    for z in (-0.145, -0.048, 0.048, 0.145):
        m.box("timber", (1.8, 0.035, 0.085), (0, 0.4525, z), bevel=0.006)
        for x in (-0.7, 0.7):
            m.cyl("steel_clean", 0.007, 0.002, (x, 0.4695, z), seg=8)
    for x in (-0.7, 0.7):
        m.box("steel_dark", (0.05, 0.03, 0.36), (x, 0.42, 0), bevel=0.003)
        for z in (-0.13, 0.13):
            m.beam("steel_dark", (x, 0.41, z), (x, 0.012, z * 1.35), 0.045, 0.03, bevel=0.003)
        m.box("steel_dark", (0.06, 0.014, 0.44), (x, 0.007, 0), bevel=0.003)
    m.box("steel_dark", (1.4, 0.03, 0.03), (0, 0.17, 0), bevel=0.003)
    for x in (-0.7, 0.7):
        m.box("steel_dark", (0.03, 0.03, 0.33), (x, 0.17, 0), bevel=0.003)
    m.collide((1.8, 0.47, 0.42), (0, 0.235, 0))


@piece(far=90)
def pr_drum(m):
    """Steel drum, 0.9 m: rolled hoops, a rimmed lid with two bungs, a label."""
    r = 0.29
    def hoop(y):
        return [(r, y - 0.035), (r + 0.004, y - 0.024), (r + 0.014, y - 0.008), (r + 0.014, y + 0.008), (r + 0.004, y + 0.024), (r, y + 0.035)]
    m.lathe("blue_grey", [(0, 0.012), (r - 0.012, 0.012), (r - 0.01, 0), (r + 0.006, 0), (r + 0.008, 0.008), (r + 0.006, 0.018), (r, 0.022)] + hoop(0.3) + hoop(0.6)
            + [(r, 0.876), (r + 0.006, 0.88), (r + 0.008, 0.892), (r + 0.004, 0.9), (r - 0.01, 0.9), (r - 0.013, 0.882), (0, 0.882)], seg=40, crease=50)
    for x, z, q in ((0.17, 0.08, 0.034), (-0.18, -0.06, 0.02)):
        m.lathe("steel_satin", [(q + 0.008, 0.882), (q + 0.006, 0.89), (q, 0.891), (q, 0.898), (0, 0.898)], (x, 0, z), seg=20)
        m.box("steel_dark", (q * 1.6, 0.006, 0.008), (x, 0.9, z), ry(40), bevel=0.001)
    w = 0.85
    m.sheet("paper", lambda u, v: ((r + 0.0015) * math.sin((u - 0.5) * w), 0.36 + 0.18 * v, (r + 0.0015) * math.cos((u - 0.5) * w)), 14, 1, color="#E4DCC8", both=False)
    pp.print_round(m, "OIL 40", 0.05, r + 0.003, 0.45)
    pp.print_round(m, "KEEP LID ON", 0.02, r + 0.003, 0.395, "#8E221A")
    m.collide((0.58, 0.9, 0.58), (0, 0.45, 0))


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
    for z in (-1, 1):  # the braced ends and the low rails stop you as they look
        m.collide((3.0, 2.8, 0.06), (0, 1.5, z))
    for x in (-1.5, 1.5):
        m.collide((0.08, 0.5, 2.0), (x, 0.25, 0))
    for z in (-1, 1):
        m.collide((3.1, 1.1, 0.06), (0, 3.55, z))
        for x in (-1.5, 1.5):
            m.collide((0.1, 2.9, 0.1), (x, 1.45, z))
