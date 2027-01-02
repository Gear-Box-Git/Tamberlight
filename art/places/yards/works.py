"""PLATE & RIVET, the repair shop on Scale Street: a tall hall with its doors open, a shuttle half stripped on stands,
a workshop under the gallery, and a counter by the street where people order repairs."""
import math

import numpy as np

from ..kit.mesh import I3, rx, ry, rz, smooth_path
from ..kits.harrow import OLD, YEL, rail, step, valve
from .layout import COOL, F, WARM
from .slips import Flat, board, line, quad, room_light, wall, weld_cart

X0, X1, Z0, Z1 = 64.0, 108.0, -38.0, -9.7
H = 9.4          # eaves over the floor
DOOR = (75.0, 89.0, 8.0)
SHIP = (82.0, -24.5)
GAL = F + 4.0    # the gallery
GX = 70.6        # its edge


def hall(p):
    m = Flat()
    m.slab("apron_dry", X0, X1, -0.3, F, Z0, Z1, bevel=0, color=0.55)
    p.collide((X1 - X0, 0.6, Z1 - Z0), ((X0 + X1) / 2, F - 0.3, (Z0 + Z1) / 2))
    a, b, h = DOOR
    top = F + H
    wall(m, (X0, Z1), (X1, Z1), F, top, [((a + b) / 2 - X0, b - a, 0, h), (99.6 - X0, 3.2, 1.0, 2.5), (104.6 - X0, 1.5, 0, 2.35)], band="green")
    wall(m, (X1, Z1), (X1, Z0), F, top, [(8, 4, 4.4, 6.6), (20, 4, 4.4, 6.6)], band="green")
    wall(m, (X1, Z0), (X0, Z0), F, top, [(8, 5, 4.6, 6.6), (18, 5, 4.6, 6.6), (28, 5, 4.6, 6.6)], band="green")
    wall(m, (X0, Z0), (X0, Z1), F, top, [(6, 4, 5.0, 6.8), (16, 4, 5.0, 6.8)], band="green")
    mid, D = (Z0 + Z1) / 2, (Z1 - Z0) / 2
    rise = 3.4
    for x in (X0, X1):   # gables
        m.prism("plate_rust", [(Z0, 0), (Z1, 0), (mid, -rise)], 0.2, (x - 0.1, top, 0), np.array([[0, 1, 0], [0, 0, -1], [1, 0, 0]], float), color=0.65)
        p.collide((0.2, rise * 0.9, 2 * D * 0.6), (x, top + rise * 0.45, mid))
    for x in (X0, X1):
        for z in (Z0, Z1):
            m.box("yellow", (0.5, H - 0.1, 0.5), (x, F + H / 2 - 0.05, z), color=YEL, solid=True)
    n = 8
    for i in range(1, n):
        x = X0 + (X1 - X0) * i / n
        for s in (-1, 1):
            z = mid + s * (D - 0.35)
            if not (s > 0 and a - 0.5 < x < b + 0.5):
                m.box("yellow", (0.3, H, 0.42), (x, F + H / 2, z), color=YEL, solid=True)
            m.beam("yellow", (x, top - 0.1, mid + s * D), (x, top + rise - 0.2, mid), 0.3, color=YEL)
            m.beam("yellow", (x, top + 0.1, mid + s * D * 0.5), (x, top + rise * 0.5 - 0.2, mid + s * D * 0.5), 0.12, color=OLD)
            m.beam("yellow", (x, top + 0.1, mid + s * D * 0.5), (x, top + rise - 0.3, mid), 0.12, color=OLD)
        m.beam("yellow", (x, top + 0.05, Z0 + 0.1), (x, top + 0.05, Z1 - 0.1), 0.2, color=OLD)
    over = 0.5
    for s in (-1, 1):
        for i in range(n * 2):
            xa, xb = X0 - 0.3 + (X1 - X0 + 0.6) * i / (2 * n), X0 - 0.3 + (X1 - X0 + 0.6) * (i + 1) / (2 * n)
            for k in range(3):
                f = lambda t: (top + rise + 0.05 - (rise + 0.12) * t, mid + s * (D + over) * t)
                (ya, za), (yb, zb) = f(k / 3), f((k + 1) / 3)
                lit = k == 1 and i % 4 in (1, 2)
                quad(m, "screen_lit" if lit else "rust" if (i * 5 + k * 3 + s) % 11 == 0 else "wall_panel_dark", [(xa, ya, za), (xb, ya, za), (xb, yb, zb), (xa, yb, zb)], (0, 1, 0), 0.08, 0.006, 0.22 if lit else 0.68)
        q = rx(s * math.degrees(math.atan2(rise + 0.12, D + over)))
        p.collide((X1 - X0 + 0.6, 0.2, math.hypot(D + over, rise)), ((X0 + X1) / 2, top + rise / 2, mid + s * (D + over) / 2), q)
    m.box("steel_dark", (X1 - X0 + 0.7, 0.16, 0.7), ((X0 + X1) / 2, top + rise + 0.1, mid))
    for x in (70, 92, 103):   # ventilators on the ridge
        m.box("wall_panel_dark", (2.2, 1.1, 1.6), (x, top + rise + 0.5, mid), color=0.7), m.box("steel_dark", (2.6, 0.14, 2.0), (x, top + rise + 1.12, mid))
    # the big doors, slid back along their rail
    m.box("steel_dark", (31.4, 0.2, 0.3), ((a + b) / 2, F + h + 0.35, Z1 + 0.42))
    for x0 in (a - 7.2, b + 0.2):
        m.slab("yellow", x0, x0 + 7.0, 0.12, F + h + 0.2, Z1 + 0.3, Z1 + 0.42, bevel=0, color=OLD)
        for i in range(8):
            m.slab("yellow", x0 + 0.05 + 0.97 * i, x0 + 0.2 + 0.97 * i, 0.2, F + h + 0.1, Z1 + 0.42, Z1 + 0.5, bevel=0, color=YEL)
        m.beam("yellow", (x0 + 0.1, 0.4, Z1 + 0.47), (x0 + 6.9, F + h - 0.2, Z1 + 0.47), 0.2, 0.08, color=YEL)
        p.collide((7.0, h + 0.3, 0.26), (x0 + 3.5, F + h / 2, Z1 + 0.4))
    # ramp up from the street, and a step for the small door
    m.prism("concrete", [(0.0, 0.0), (1.7, 0.0), (0.0, -F + 0.005)], b - a + 1.0, (a - 0.5, 0, Z1), np.array([[0, 1, 0], [0, 0, -1], [1, 0, 0]], float), color=0.7)
    p.collide((b - a + 1.0, 0.1, math.hypot(1.7, F)), ((a + b) / 2, F / 2 - 0.05, Z1 + 0.85), rx(math.degrees(math.atan2(F, 1.7))))
    step(m, 2.0, 0.7, 0.35, (104.6, -0.2, Z1 + 0.5))
    # the name, high over the doors where the street can read it
    m.box("black", (17, 2.3, 0.3), ((a + b) / 2, F + h + 1.9, Z1 + 0.62))
    for s in (-1, 1):
        m.box("yellow", (17.2, 0.14, 0.4), ((a + b) / 2, F + h + 1.9 + s * 1.2, Z1 + 0.62), color=YEL)
        m.box("yellow", (0.14, 2.5, 0.4), ((a + b) / 2 + s * 8.53, F + h + 1.9, Z1 + 0.62), color=YEL)
        m.beam("steel_dark", ((a + b) / 2 + s * 6, F + h + 2.8, Z1 + 0.5), ((a + b) / 2 + s * 6, F + H + 1.1, Z1 - 2.0), 0.12)
    m.text("sign_ink", "PLATE & RIVET", 1.35, ((a + b) / 2, F + h + 1.22, Z1 + 0.77), depth=0.05, track=0.16, color="#FFD890")
    for s in (-1, 1):
        for x in (3, 7):
            m.beam("steel_dark", ((a + b) / 2 + s * x, F + h + 3.1, Z1 + 0.6), ((a + b) / 2 + s * x, F + h + 3.4, Z1 + 1.3), 0.06)
            m.box("steel_dark", (1.2, 0.16, 0.34), ((a + b) / 2 + s * x, F + h + 3.4, Z1 + 1.35), rx(20)), m.box("lamp_warm", (1.0, 0.03, 0.2), ((a + b) / 2 + s * x, F + h + 3.3, Z1 + 1.32), rx(20), bevel=0)
    p.light(((a + b) / 2, F + h + 2.4, Z1 + 3.2), WARM, 5.0, 11, far=200)
    board(m, "REPAIRS", 0.4, (100.6, F + 3.25, Z1 + 0.19), ink="sign_ink"), board(m, "WE MEND WHAT WE CAN", 0.17, (100.6, F + 2.78, Z1 + 0.19), edge=False)
    p.light((104.6, F + 3.4, Z1 + 1.2), WARM, 3.0, 7, far=90)
    # a travelling crane under the trusses, holding the shuttle's other engine cover
    for z in (Z0 + 0.75, Z1 - 0.75):
        m.box("steel", (X1 - X0 - 0.6, 0.3, 0.26), ((X0 + X1) / 2, F + 8.0, z))
    for s in (-1, 1):
        m.box("yellow", (0.3, 0.8, Z1 - Z0 - 1.3), (91.6 + s * 0.7, F + 8.6, mid), color=YEL)
    for z in (Z0 + 0.75, Z1 - 0.75):
        m.box("yellow", (2.6, 0.5, 0.5), (91.6, F + 8.4, z), color=OLD)
    m.box("steel_dark", (1.9, 0.6, 1.5), (91.6, F + 9.05, -29), bevel=0.03)
    m.rod("steel_bright", (91.6, F + 5.2, -29), (91.6, F + 8.9, -29), 0.03, seg=6), m.box("yellow", (0.6, 0.6, 0.4), (91.6, F + 5.1, -29), color=YEL)
    for s in (-1, 1):
        m.rod("steel_dark", (91.6, F + 4.9, -29), (91.6 + s * 0.8, F + 3.9, -29), 0.02, seg=5)
    m.sheet("hull_white", lambda u, v: (91.6 + 1.1 * math.sin(2.2 * (u - 0.5)), F + 2.8 + 1.1 * math.cos(2.2 * (u - 0.5)), -30.2 + 2.4 * v), 10, 1, color=0.7)
    for v in (-30.1, -29, -27.9):
        m.tube("steel_dark", [(91.6 + 1.04 * math.sin(t), F + 2.8 + 1.04 * math.cos(t), v) for t in np.linspace(-1.08, 1.08, 8)], 0.05, seg=5)
    p.collide((2.2, 1.0, 2.5), (91.6, F + 3.5, -29))
    # paint on the floor: a clear way round the work
    fl = Flat()
    for z0, z1, x0, x1 in ((-35.4, -14.2, 76, 88),):
        for q0, q1 in (((x0, z0), (x1, z0)), ((x0, z1), (x1, z1)), ((x0, z0), (x0, z1)), ((x1, z0), (x1, z1))):
            line(fl, [q0, q1], 0.14)
    g = np.random.default_rng(3)
    for _ in range(14):
        fl.cyl("stain", 0.4 + 0.8 * g.random(), 0.002, (77 + 11 * g.random(), 0.01, -34 + 22 * g.random()), seg=12)
    m.merge(fl, (0, F, 0))
    for x in (71, 79.5, 86, 97, 104):
        for z in (-31.5, -17):
            m.rod("steel_dark", (x, F + H - 1.2, z), (x, F + H + 0.1, z), 0.02, seg=4)
            m.lathe("green", [(0.42, -0.2), (0.34, 0.0), (0.1, 0.16), (0, 0.17)], (x, F + H - 1.3, z), seg=14), m.cyl("lamp_warm", 0.3, 0.02, (x, F + H - 1.46, z), seg=12)
            if x in (79.5, 86, 97, 104):
                p.light((x, F + H - 2.0, z), WARM, 6.0, 14, far=80)
    p.own_mesh("works_hall", m)
    p.probe(((X0 + X1) / 2, F + 5, mid), (X1 - X0, 12, Z1 - Z0), "#7A6A55", 0.45)
    p.volume("interior_works_1", "interior", ((X0 + X1) / 2, F + 5.5, mid), (X1 - X0 - 0.3, 11, Z1 - Z0 - 0.3))


def shuttle(p):
    """A Dray shuttle with half her skin off: whole on the east side, ribs, tanks and looms on the west."""
    m, g = Flat(), np.random.default_rng(14)
    cx, cz = SHIP
    cy = F + 4.0
    zs = np.array([7.6, 7.2, 6.3, 5.0, 3.4, 1.7, 0, -1.7, -3.4, -5.0, -6.4, -7.4])
    wide = np.array([0.35, 1.0, 1.65, 2.1, 2.3, 2.35, 2.35, 2.35, 2.3, 2.15, 1.9, 1.7])
    tall = np.array([0.3, 0.8, 1.35, 1.9, 2.3, 2.4, 2.4, 2.4, 2.3, 2.1, 1.85, 1.65])
    drop = np.array([-0.6, -0.5, -0.35, -0.1, 0, 0, 0, 0, 0.05, 0.15, 0.25, 0.3])
    N = 20
    A = np.linspace(0, 2 * math.pi, N + 1)

    def at(i, a, k=1.0):   # a from the keel, up the east side; flattened belly
        c, s = -math.cos(a), math.sin(a)
        e = lambda v: math.copysign(abs(v) ** 0.72, v)
        return np.array([wide[i] * k * e(s), drop[i] + tall[i] * k * e(c), zs[i]])
    off = np.array([cx, cy, cz])
    for i in range(len(zs)):
        if 1 < i:
            for a, b in zip(A, A[1:]):
                m.beam("steel" if i % 2 else "green", at(i, a, 0.955) + off, at(i, b, 0.955) + off, 0.09, 0.14, color=0.8)
    for i in range(len(zs) - 1):
        for k, (a, b) in enumerate(zip(A, A[1:])):
            mid = (a + b) / 2
            west, high = math.sin(mid) < 0, -math.cos(mid)
            if (west and 3 <= i <= 8 and -0.75 < high < 0.8) or (not west and i in (6, 7) and 0.3 < high < 0.9) or (i == 9 and west and high > -0.3):
                continue
            c, col = "hull_white", 0.72 + 0.1 * g.random()
            if 2 <= i <= 3 and 0.25 < high < 0.99:
                c, col = "glass_dark", 1.0
            elif -0.35 < high < 0.02:
                c, col = "green", 1.1
            elif high < -0.8:
                c, col = "hull_dark", 0.8
            quad(m, c, [at(i, a) + off, at(i, b) + off, at(i + 1, b) + off, at(i + 1, a) + off], at((2 * i + 1) // 2, mid) - [0, 0, zs[i]], 0.05, 0.012, col)
    m.sphere("hull_white", 0.36, off + [0, -0.6, 7.5], seg=14, rings=8, color=0.75, squash=0.9)
    # what is under the skin: tanks, a deck, a loom and the boxes it goes to
    m.box("steel_dark", (3.9, 0.1, 10.5), off + [0, -0.9, -0.6])
    m.box("wall_panel_dark", (0.1, 2.9, 9.5), off + [0.15, 0.4, -0.6], color=0.7)
    for z in (2.6, -0.2, -3.0):
        m.lathe("gold_foil" if z == -0.2 else "white_panel", [(0, -1.15), (0.4, -1.05), (0.62, -0.75), (0.62, 0.75), (0.4, 1.05), (0, 1.15)], off + [-1.1, -0.15, z], rx(90), seg=16, color=0.8, crease=50)
        for d in (-0.5, 0.5):
            m.rod("steel_dark", off + [-1.1, -0.15, z + d - 0.05], off + [-1.1, -0.15, z + d + 0.05], 0.65, seg=16)
    for k, c in enumerate(("red", "black", "yellow", "blue_grey")):
        m.tube(c, smooth_path([off + [-1.5 + 0.1 * k, 1.0 + 0.1 * k, 4.6], off + [-1.55 + 0.1 * k, 0.9 + 0.1 * k, 1.5], off + [-1.45 + 0.1 * k, 1.05 + 0.09 * k, -2], off + [-1.3 + 0.1 * k, 0.8 + 0.1 * k, -5.6]], 4), 0.04, seg=5)
        m.tube(c, smooth_path([off + [-1.6, 0.9, 1.2 - 0.9 * k], off + [-2.3, 0.2, 1.1 - 0.9 * k], off + [-2.45, -1.2 - 0.2 * k, 1.2 - 0.9 * k]], 4), 0.025, seg=5)   # pulled out and hanging
    for z, y, c in ((1.4, 1.55, "orange_panel"), (0.2, 1.6, "blue_grey"), (-1.6, 1.5, "steel_dark"), (-2.9, 1.5, "orange_panel")):
        m.box(c, (0.8, 0.5, 0.9), off + [-0.7, y, z], bevel=0.02)
    # stub wings: the east one on, the west one off and standing by the wall
    wing = [(0, -2.2), (3.0, -1.5), (3.3, 0.2), (0, 2.0)]
    m.prism("hull_white", [(x + cx + 2.2, z * -1 + cz - 1.5) for x, z in wing], 0.28, (0, cy - 0.5, 0), color=0.7)
    m.box("green", (0.4, 0.34, 1.9), off + [5.2, -0.36, -0.9], ry(6)), p.collide((3.3, 0.4, 3.9), off + [3.8, -0.36, -1.5])
    for s in (-1, 1):   # two rounded fins
        pts = [(-4.6, 1.6), (-7.0, 1.4), (-7.9, 3.6), (-7.6, 4.0), (-6.9, 4.1), (-6.2, 3.7)]
        q = np.array([[0, 1, 0], [0, 0, 1], [1, 0, 0]], float)
        m.prism("hull_white" if s > 0 else "green", pts, 0.14, off + [s * 1.1 - 0.07, 0, 0], q @ np.array([[1, 0, 0], [0, 1, 0], [0, 0, 1]], float), color=0.75)
    # engine: one bell on, the other on its trolley
    bell = [(0.45, 0), (0.55, 0.2), (0.85, 0.9), (1.0, 1.6), (0.95, 1.6), (0.5, 0.25), (0, 0.2)]
    m.cyl("steel_dark", 1.5, 0.3, off + [0, 0.3, -7.35], rx(-90), seg=24)
    m.lathe("steel_dark", bell, off + [0.72, 0.3, -7.6], rx(-90), seg=22)
    m.cyl("steel", 0.4, 0.5, off + [-0.72, 0.3, -7.6], rx(-90), seg=16)
    for k in range(6):
        a = k * math.pi / 3
        m.rod("gold_foil", off + [-0.72 + 0.5 * math.cos(a), 0.3 + 0.5 * math.sin(a), -7.6], off + [-0.72 + 0.3 * math.cos(a), 0.3 + 0.3 * math.sin(a), -8.15], 0.04, seg=6)
    p.collide((4.4, 4.5, 11.5), off + [0, 0, -0.8]), p.collide((2.8, 2.4, 2.4), off + [0, -0.4, 5.9]), p.collide((3.0, 2.6, 2.0), off + [0, 0.5, -7.6])
    # stands
    for z in (4.2, -0.8, -5.2):
        for s in (-1, 1):
            m.beam("yellow", off + [s * 1.9, -3.95, z], off + [s * 1.25, -2.3, z], 0.2, color=YEL), m.beam("yellow", off + [s * 0.7, -3.95, z], off + [s * 1.15, -2.3, z], 0.16, color=YEL)
            m.box("steel_dark", (1.7, 0.1, 0.5), off + [s * 1.3, -3.95, z]), m.box("rubber", (0.8, 0.18, 0.7), off + [s * 1.2, -2.18, z])
            m.collide((1.5, 1.8, 0.6), off + [s * 1.3, -3.1, z])
    # work steps on the stripped side
    m.box("grating", (1.5, 0.03, 5.0), (cx - 3.5, F + 1.18, cz - 0.5), bevel=0), m.collide((1.5, 1.2, 5.0), (cx - 3.5, F + 0.6, cz - 0.5))
    for z in (-3.0, 2.0):
        for x in (-4.2, -2.8):
            m.box("yellow", (0.1, 1.18, 0.1), (cx + x, F + 0.59, cz + z), bevel=0, color=YEL)
        m.box("yellow", (1.5, 0.14, 0.1), (cx - 3.5, F + 1.09, cz + z), bevel=0, color=OLD)
    for x in (-4.2, -2.8):
        m.box("yellow", (0.1, 0.14, 5.0), (cx + x, F + 1.09, cz - 0.5), bevel=0, color=OLD)
    for i in range(4):
        m.box("yellow", (1.4, 0.05, 0.36), (cx - 3.5, F + 0.215 + 0.24 * i, cz + 3.26 - 0.36 * i), bevel=0, color=OLD)
        m.collide((1.5, 0.24 * (i + 1), 0.36), (cx - 3.5, F + 0.12 * (i + 1), cz + 3.26 - 0.36 * i))
    for x in (-4.2, -2.8):
        m.beam("yellow", (cx + x, F + 0.05, cz + 3.5), (cx + x, F + 1.1, cz + 2.0), 0.1, color=OLD)
    for i in range(4):   # skin panels that came off her, numbered and stood against a rack
        m.box("hull_white" if i % 2 else "green", (0.05, 1.7, 1.5), (75.0 + 0.14 * i, F + 0.9, -33.2 + 0.06 * i), rz(-8), color=0.75)
    m.collide((0.9, 1.8, 1.7), (75.2, F + 0.9, -33.1))
    p.own_mesh("works_shuttle", m)
    p.light((cx - 3.5, cy + 0.6, cz), WARM, 2.5, 7, far=60)
    # the bell on its trolley
    t = Flat()
    t.lathe("steel_dark", bell, (0, 0.62, 0), seg=26), t.lathe("rust", [(0.86, 0.9), (0.9, 0.9), (0.94, 1.1), (0.9, 1.1)], (0, 0.62, 0), seg=26)
    t.box("yellow", (2.0, 0.12, 1.6), (0, 0.5, 0), color=YEL), t.box("timber", (1.3, 0.1, 1.3), (0, 0.6, 0))
    for s in (-1, 1):
        for d in (-1, 1):
            t.cyl("black", 0.18, 0.1, (s * 0.8, 0.18, d * 0.7 - 0.05), rx(90), seg=14), t.box("steel_dark", (0.12, 0.3, 0.06), (s * 0.8, 0.32, d * 0.62))
        t.rod("yellow", (1.0, 0.5, s * 0.5), (1.6, 1.1, s * 0.5), 0.03, seg=6, color=YEL)
    t.rod("yellow", (1.6, 1.1, -0.5), (1.6, 1.1, 0.5), 0.03, seg=6, color=YEL), t.collide((2.1, 2.2, 1.7), (0, 1.1, 0))
    m2 = Flat()
    m2.merge(t, (91.4, F, -21.5), ry(-65))
    p.own_mesh("works_bell", m2, far=150)


def shelves(m, at, yaw, w=3.0, seed=1, h=2.3, rows=4, d=0.6):
    """Steel shelves of spares: boxes, tins, coils and castings. Backs on z = 0."""
    g, q = np.random.default_rng(seed), Flat()
    for x in (-w / 2, 0, w / 2):
        for z in (0.03, d - 0.03):
            q.box("blue_grey", (0.05, h, 0.05), (x, h / 2, z), bevel=0)
    for r in range(rows):
        y = 0.12 + (h - 0.2) * r / (rows - 1) if r < rows - 1 else h - 0.06
        q.box("blue_grey", (w, 0.04, d), (0, y, d / 2), bevel=0)
        x = -w / 2 + 0.12
        while r < rows - 1 and x < w / 2 - 0.3:
            k, s = g.integers(5), 0.16 + 0.2 * g.random()
            top = y + 0.02
            if k < 2:
                q.box("paper", (s, s * 0.9, 0.36), (x + s / 2, top + s * 0.45, d / 2), ry(6 * (g.random() - 0.5)), bevel=0, color=("#A07A4E", "#8D6B46", "#B08D62")[g.integers(3)])
            elif k == 2:
                q.cyl(("red", "green", "yellow", "steel")[g.integers(4)], s * 0.45, s, (x + s / 2, top, d / 2), seg=10)
            elif k == 3:
                q.box(("red", "blue_grey", "orange_panel", "teal")[g.integers(4)], (s * 1.3, s * 0.7, 0.3), (x + s * 0.65, top + s * 0.35, d / 2), bevel=0)
                s *= 1.3
            else:
                q.lathe("steel_dark", [(s * 0.2, 0), (s * 0.5, 0), (s * 0.5, s * 0.3), (s * 0.3, s * 0.4), (s * 0.3, s * 0.7), (s * 0.2, s * 0.7)], (x + s / 2, top, d / 2), seg=12)
            x += s + 0.05
    q.collide((w, h, d), (0, h / 2, d / 2))
    m.merge(q, at, ry(yaw))


def gallery(p):
    m = Flat()
    z0, z1 = Z0 + 0.14, -13.0
    m.slab("steel_dark", X0 + 0.14, GX, GAL - 0.24, GAL - 0.03, z0, z1, bevel=0, color=0.9)
    m.slab("timber_dark", X0 + 0.14, GX - 0.1, GAL - 0.03, GAL, z0, z1 - 0.1, bevel=0)
    m.collide((GX - X0 - 0.14, 0.25, z1 - z0), ((X0 + GX) / 2 + 0.07, GAL - 0.125, (z0 + z1) / 2))
    m.slab("yellow", GX - 0.1, GX + 0.02, GAL - 0.28, GAL + 0.06, z0, z1, bevel=0, color=YEL)
    for z in (-37.4, -31.5, -25.5, -19.3, -13.3):
        m.box("yellow", (0.24, GAL - F - 0.24, 0.24), (GX - 0.25, F + (GAL - F) / 2 - 0.12, z), color=YEL, solid=True)
    # the shop under it: a lathe, benches and spares against the wall
    L = Flat()
    L.box("teal", (3.2, 0.5, 0.7), (0, 0.62, 0), bevel=0.03)
    for s in (-1, 1):
        L.box("teal", (0.7, 0.6, 0.8), (s * 1.2, 0.3, 0), bevel=0.02)
    L.box("teal", (0.8, 0.75, 0.75), (-1.2, 1.24, 0), bevel=0.05), L.box("steel_bright", (2.3, 0.08, 0.5), (0.4, 0.91, 0))
    L.cyl("steel", 0.28, 0.2, (-0.8, 1.25, 0), rz(-90), seg=20)
    for k in range(3):
        L.box("steel_dark", (0.1, 0.14, 0.1), np.array([-0.56, 1.25, 0]) + rx(120 * k) @ np.array([0, 0.15, 0]), rx(120 * k))
    L.rod("steel_bright", (-0.6, 1.25, 0), (1.0, 1.25, 0), 0.09, seg=14), L.rod("steel_bright", (-0.1, 1.25, 0), (0.35, 1.25, 0), 0.13, seg=16)
    L.box("teal", (0.4, 0.5, 0.4), (1.2, 1.15, 0), bevel=0.04), L.box("steel_dark", (0.5, 0.24, 0.6), (0.3, 1.02, 0.18), bevel=0.01)
    wheel = Flat()
    valve(wheel, (0, 0, 0), 0.14)
    L.merge(wheel, (0.3, 0.86, 0.56)), L.merge(wheel, (1.55, 1.15, 0), ry(90))
    L.box("steel_dark", (2.9, 0.06, 0.9), (0.1, 0.33, 0), bevel=0)
    L.collide((3.3, 1.6, 0.95), (0, 0.8, 0.05))
    m.merge(L, (65.0, F, -20.5), ry(90))
    for z, s in ((-35.6, 1), (-31.6, 2)):
        shelves(m, (X0 + 0.2, F, z), 90, 3.4, s, 2.5)
    for k, z in enumerate((-16.2,)):
        m.slab("timber", X0 + 0.3, X0 + 1.05, F + 0.86, F + 0.94, z - 1.6, z + 1.6, bevel=0.01)
        for zz in (z - 1.45, z + 1.45):
            m.box("yellow", (0.65, 0.86, 0.1), (X0 + 0.68, F + 0.43, zz), bevel=0, color=OLD)
        m.box("steel_dark", (0.6, 0.03, 2.9), (X0 + 0.68, F + 0.3, z), bevel=0)
        m.box("teal", (0.22, 0.3, 0.16), (X0 + 0.9, F + 1.09, z - 1.1)), m.box("steel_satin", (0.3, 0.05, 0.2), (X0 + 0.95, F + 1.26, z - 1.1))
        m.box("red", (0.3, 0.24, 0.55), (X0 + 0.6, F + 1.06, z + 0.9)), m.cyl("blue_grey", 0.16, 0.3, (X0 + 0.65, F + 0.94, z), seg=14)
        m.collide((0.85, 1.25, 3.3), (X0 + 0.68, F + 0.62, z))
        m.box("timber", (0.03, 1.1, 2.8), (X0 + 0.15, F + 1.75, z), bevel=0)   # spanners on the wall, largest first
        for i in range(9):
            h = 0.62 - 0.05 * i
            m.box("steel_satin", (0.02, h, 0.05), (X0 + 0.18, F + 2.15 - h / 2, z - 1.15 + 0.28 * i), bevel=0), m.cyl("steel_satin", 0.055, 0.02, (X0 + 0.17, F + 2.15, z - 1.15 + 0.28 * i), rz(-90), seg=8)
    for z in (-34, -28, -22, -16):
        room_light(p, m, 67.4, GAL - 0.24, z, 3.2, 7, 0.15, 60)
    # above: the drawing office, more spares, and a sofa that came out of a ship
    shelves(m, (X0 + 0.2, GAL, -35.4), 90, 4.0, 5, 2.2), shelves(m, (67.8, GAL, Z0 + 0.5), 0, 3.4, 6, 2.2)
    m.box("timber_pale", (1.3, 0.05, 2.2), (65.6, GAL + 1.0, -28.5), rz(-14)), m.box("paper", (1.0, 0.01, 1.7), (65.6, GAL + 1.035, -28.5), rz(-14), bevel=0, color="#27465F")
    for i in range(4):
        m.box("paper", (0.5 - 0.1 * i, 0.004, 0.012), np.array([65.6, GAL + 1.0, -28.5]) + rz(-14) @ np.array([0, 0.045, -0.5 + 0.3 * i]), rz(-14), bevel=0, color="#D5E2EA")
    for s in (-1, 1):
        m.box("timber", (0.9, 0.95, 0.06), (65.6, GAL + 0.47, -28.5 + s * 0.9), bevel=0)
    m.collide((1.3, 1.2, 2.2), (65.6, GAL + 0.6, -28.5))
    for z in (-23.5, -22.3, -21.1):
        m.box("leather", (0.9, 0.34, 1.16), (64.8, GAL + 0.3, z), bevel=0.06), m.box("leather", (0.24, 0.6, 1.16), (64.42, GAL + 0.72, z), rz(8), bevel=0.06)
    m.collide((1.1, 0.95, 3.7), (64.75, GAL + 0.45, -22.3))
    board(m, [("TODAY", 0.14), ("SHUTTLE  WEST SIDE", 0.1), ("MAGPIE  NEW NOSE", 0.1), ("DRUDGE  STILL NO ARM", 0.1)], 0.1, (X0 + 0.14, GAL + 1.75, -17), ry(90))
    for z in (-31, -19):
        p.light((67.4, GAL + 3.6, z), WARM, 4.0, 10, far=60)
    p.own_mesh("works_gallery", m, far=150)
    zs = -15.0   # the stair comes up beside the gallery, from the street end
    p.put("hw_stair_4", (GX + 0.95, F, zs), 0)
    e = zs - 5.6
    d = Flat()
    d.slab("grating", GX, GX + 1.95, GAL - 0.03, GAL, e - 1.5, e, bevel=0), d.collide((1.95, 0.2, 1.5), (GX + 0.97, GAL - 0.1, e - 0.75))
    d.slab("yellow", GX + 1.85, GX + 1.95, GAL - 0.24, GAL - 0.03, e - 1.5, e, bevel=0, color=OLD), d.slab("yellow", GX, GX + 1.95, GAL - 0.24, GAL - 0.03, e - 1.5, e - 1.4, bevel=0, color=OLD)
    d.box("yellow", (0.16, GAL - F - 0.03, 0.16), (GX + 1.85, F + (GAL - F) / 2, e - 1.4), color=OLD, solid=True)
    p.own_mesh("works_landing", d)
    rail(p, GX + 1.9, GX + 1.9, e, e - 1.5, GAL), rail(p, GX, GX + 1.9, e - 1.45, e - 1.45, GAL)
    rail(p, GX - 0.05, GX - 0.05, z1, z0, GAL, [(z1 - e, z1 - e + 1.45)])
    rail(p, X0 + 0.2, GX - 0.05, z1 - 0.05, z1 - 0.05, GAL)


def counter(p):
    m = Flat()
    cz, x0, x1 = -14.6, 97.6, 103.4
    m.slab("timber_dark", x0, x1, F + 0.1, F + 0.98, cz - 0.3, cz + 0.25, bevel=0)
    m.slab("timber", x0 - 0.1, x1 + 0.1, F + 0.98, F + 1.05, cz - 0.42, cz + 0.4, bevel=0.015)
    m.slab("black", x0 + 0.05, x1 - 0.05, F, F + 0.1, cz - 0.24, cz + 0.18, bevel=0)
    for i in range(6):
        x = x0 + (x1 - x0) * (i + 0.5) / 6
        m.box("plate_rust", (0.86, 0.72, 0.03), (x, F + 0.54, cz + 0.265), bevel=0.01, color=0.8)
    m.collide((x1 - x0 + 0.2, 1.05, 0.85), ((x0 + x1) / 2, F + 0.53, cz))
    # a lit order screen for customers, a bell, a till, a tin for the widows' fund and a mug
    sx = 100.5
    m.box("steel_dark", (0.9, 0.62, 0.08), (sx, F + 1.46, cz - 0.1), rx(-12), bevel=0.02), m.box("steel_dark", (0.16, 0.2, 0.16), (sx, F + 1.12, cz - 0.16))
    m.box("screen_page", (0.8, 0.5, 0.01), (sx, F + 1.462, cz - 0.057), rx(-12), bevel=0)
    for i, (s, h) in enumerate((("REPAIRS", 0.075), ("Hull   Engine   Glass", 0.045), ("Ring the bell, then pick", 0.038))):
        m.text("screen_ink", s, h, np.array([sx - 0.34, F + 1.462, cz - 0.057]) + rx(-12) @ np.array([0, 0.11 - 0.13 * i, 0.006]), rx(-12), depth=0, align="l")
    m.lathe("gold_foil", [(0, 0), (0.07, 0), (0.07, 0.01), (0.055, 0.045), (0.02, 0.06), (0.01, 0.08), (0, 0.08)], (sx + 0.75, F + 1.05, cz + 0.15), seg=16)
    m.cyl("red", 0.06, 0.15, (x0 + 0.5, F + 1.05, cz + 0.1), seg=14), m.cyl("enamel", 0.045, 0.1, (x1 - 0.5, F + 1.05, cz - 0.2), seg=12, color="#C9C2B4")
    m.box("blue_grey", (0.42, 0.3, 0.36), (x1 - 1.1, F + 1.2, cz - 0.1), bevel=0.02)
    board(m, "ORDER REPAIRS HERE", 0.3, ((x0 + x1) / 2, F + 3.35, cz + 0.1))
    for s in (-1, 1):
        m.box("yellow", (0.1, 3.9, 0.1), ((x0 + x1) / 2 + s * 2.8, F + 1.95, cz + 0.02), bevel=0, color=YEL)
    m.box("yellow", (5.7, 0.1, 0.1), ((x0 + x1) / 2, F + 3.9, cz + 0.02), bevel=0, color=YEL)
    for dx in (-1.9, 1.9):
        room_light(p, m, (x0 + x1) / 2 + dx, F + 3.85, cz + 0.02, 2.8, 6, 0.3, 60)
    p.point("term_repair", "terminal", (sx, F, cz + 1.2), 2.0, label="Repair bench")
    # behind: a low partition with pigeonholes, then the stores
    zb = -18.4
    for x in (97.0, 100.5, 104.0):
        shelves(m, (x, F, zb), 0, 3.4, int(x), 2.5)
    m.slab("wall_panel_dark", 95.3, 105.7, F, F + 2.9, zb - 0.16, zb - 0.04, bevel=0, color=0.75), m.collide((10.4, 2.9, 0.14), (100.5, F + 1.45, zb - 0.1))
    for x in (95.3, 105.7):
        m.box("yellow", (0.16, 3.0, 0.24), (x, F + 1.5, zb - 0.1), bevel=0, color=YEL)
    for x in (97.0, 101.4):   # the stores' side of it
        shelves(m, (x, F, zb - 0.2), 180, 3.8, int(x) + 7, 2.6)
    board(m, [("PAID WORK FIRST", 0.13), ("THEN SHOUTING", 0.13)], 0.11, (X1 - 0.14, F + 1.9, -13.0), ry(-90))
    # waiting: a bench under the window
    m.slab("timber", 98.2, 101.0, F + 0.42, F + 0.48, Z1 - 0.72, Z1 - 0.28, bevel=0.01)
    for x in (98.5, 100.7):
        m.box("steel_dark", (0.06, 0.42, 0.4), (x, F + 0.21, Z1 - 0.5), bevel=0)
    m.collide((2.8, 0.5, 0.46), (99.6, F + 0.25, Z1 - 0.5))
    # an engine opened up on a stand, in the back corner
    ex, ez = 98.0, -31.5
    m.box("yellow", (1.6, 0.3, 3.6), (ex, F + 0.15, ez), color=YEL)
    for z in (-1.2, 1.2):
        m.box("yellow", (1.3, 0.9, 0.24), (ex, F + 0.7, ez + z), color=OLD)
    for r, a, b, c in ((0.7, -1.9, -0.9, "steel"), (0.55, -0.9, 0.5, "steel_dark"), (0.78, 0.5, 0.75, "gold_foil"), (0.5, 0.75, 1.6, "steel"), (0.64, 1.6, 1.8, "rust")):
        m.rod(c, (ex, F + 1.75, ez + a), (ex, F + 1.75, ez + b), r, seg=20, caps=True)
    for k in range(7):
        a = 2 * math.pi * k / 7
        m.tube("gold_foil" if k % 2 else "steel_bright", [(ex + 0.6 * math.cos(a), F + 1.75 + 0.6 * math.sin(a), ez - 1.0), (ex + 0.72 * math.cos(a), F + 1.75 + 0.72 * math.sin(a), ez - 0.5), (ex + 0.66 * math.cos(a), F + 1.75 + 0.66 * math.sin(a), ez + 0.6)], 0.035, seg=6)
    m.collide((1.7, 2.5, 3.8), (ex, F + 1.25, ez))
    weld_cart(m, (94.2, F, -33.6), 150)
    p.own_mesh("works_counter", m, far=150)
    p.put("cc_stool", (102.4, F, cz - 1.0)).put("hx_rack", (103.3, F, -36.9), 0)
    p.put("pr_tool_cart_red", (88.9, F, -27.6), 100).put("hp_extinguisher", (96.6, F, Z1 - 0.9)).put("hp_toolbox", (79.1, F + 1.2, -26.2), 20)


def add(p):
    hall(p)
    shuttle(p)
    gallery(p)
    counter(p)
