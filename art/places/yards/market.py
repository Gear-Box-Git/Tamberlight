"""The market: trade office, general store and the canteen SECOND SITTING, side by side under one long roof with an arcade to the street.

As seen from the street: trade office on the right, next to the ship hall, the store in the middle, the canteen on the left.
Everything is in the building's own axes (see south.py): z = 0 is the edge of the street, and the town's x is 57 - x.
"""
import math

import numpy as np

from ..kit.mesh import I3, rx, ry, rz
from ..kits import props_stackhouse as Q
from ..kits.harrow import OLD, YEL
from ..vantry import goods as VG
from . import south as S
from .layout import F
from .south import Mesh

X = 26.0                              # half its length
ZA, ZF, ZB = -0.4, -4.7, -17.7        # front edge of the arcade, insides of the front and the back wall
ZR, RIDGE, K = -10.5, 7.7, 0.33       # where the ridge is, how high, and how steep the roof
P1, P2 = 10.0, -1.5                   # walls between office and store, and between store and canteen
UP = np.array([[0, 1, 0], [0, 0, 1], [1, 0, 0]], float)  # an outline of (z, y) pushed along x
WARM = "#FFC98A"
RED = "#7A2F24"
line = lambda z: RIDGE - K * abs(z - ZR)         # underside of the roof


def shell(b):
    m = Mesh()
    zo, L = ZF + 0.15, lambda x: x + X
    wide = lambda a, c, h=3.0: (L(a), L(c), F, F + h, "open")
    top = line(zo) + 0.03
    # three fronts to the arcade, each in its own paint
    for a, c, out, inn, dado, holes in (
            (-X, P2, ("red", 0.9), ("plaster", 0.95), ("timber", 0.7, 1.0), [(-24.2, -19.0, 0.95, 2.75), (-17.4, -12.2, 0.95, 2.75), (-10.6, -7.4, 0.95, 2.75), (-6.0, -3.6)]),
            (P2, P1, ("green", 1.5), ("plaster", 0.9), None, [(-0.8, 2.0, 0.8, 2.75), (3.1, 5.1), (6.0, 8.8, 0.8, 2.75)]),
            (P1, X, ("yellow", OLD), ("wall_panel_dark", 0.8), ("steel_dark", 1.3, 1.0), [(12.2, 15.0, 0.95, 2.75), (16.3, 19.5), (20.8, 24.6, 0.95, 2.75)])):
        hs = [(h[0] - a, h[1] - a, F + h[2], F + h[3], "glass") if len(h) == 4 else (h[0] - a, h[1] - a, F, F + 2.9, "open") for h in holes]
        S.wall(m, (a, zo), (c, zo), top, hs, out=out, inn=inn, dado=dado, trim=("steel_dark", 1.2))
    back = [(3.0, 4.6, F + 2.6, F + 3.6, "glass"), (12.0, 13.6, F + 2.6, F + 3.6, "glass"), (20.0, 21.6, F + 2.6, F + 3.6, "glass"), (31.0, 32.6, F + 2.6, F + 3.6, "glass")]
    S.wall(m, (X, ZB - 0.15), (-X, ZB - 0.15), line(ZB - 0.15) + 0.03, back, out=("plate_rust", 0.9), inn=("wall_panel_dark", 0.85), ribs=1.0, trim=("steel_dark", 1.0))
    # gable ends, and the two walls between
    def gable(x0, x1, mat, c, z0, z1, y0):
        out = [(z0, y0), (z0, line(z0) + 0.03), (ZR, RIDGE + 0.03), (z1, line(z1) + 0.03), (z1, y0)]
        m.prism(mat, out, x1 - x0, (x0, 0, 0), UP, color=c)
    for s in (-1, 1):
        gable(*sorted((s * X, s * (X - 0.15))), "plate_rust", 0.85, ZB - 0.3, ZF + 0.3, S.BASE)
        gable(*sorted((s * (X - 0.15), s * (X - 0.3))), "plaster" if s < 0 else "wall_panel_dark", 0.9, ZB - 0.01, ZF + 0.01, S.BASE)
        for z in np.arange(ZB, ZF + 0.3, 1.0):
            m.box("plate_rust", (0.05, line(z) - S.BASE, 0.08), (s * (X + 0.025), (line(z) + S.BASE) / 2, z), bevel=0, color=0.75)
    for x, c0, c1 in ((P1, ("plaster", 0.9), ("wall_panel_dark", 0.8)), (P2, ("plaster", 0.95), ("plaster", 0.9))):
        gable(x - 0.1, x, *c0, ZB - 0.01, ZF + 0.01, F - 0.02), gable(x, x + 0.1, *c1, ZB - 0.01, ZF + 0.01, F - 0.02)
    for x, t in ((-X + 0.15, 0.3), (X - 0.15, 0.3), (P1, 0.2), (P2, 0.2)):
        m.collide((t, 5.3, ZF - ZB + 0.3), (x, 5.3 / 2 - 0.2, (ZF + ZB) / 2)).collide((t, 2.2, 7.5), (x, 6.1, ZR))
    # painted bands on the canteen's and the store's walls
    for x0, x1, c in ((-X + 0.3, -X + 0.315, "timber"), (P2 - 0.115, P2 - 0.1, "timber")):
        m.slab(c, x0, x1, F, F + 1.0, ZB, ZF, bevel=0, color=0.7)
        m.slab("steel_dark", x0 - 0.01, x1 + 0.01, F + 1.0, F + 1.05, ZB, ZF, bevel=0)
    # floors
    S.floor(m, -X + 0.05, P2, ZB - 0.2, ZF + 0.02, "terrazzo", (0.55, 0.48, 0.42))
    S.floor(m, P2, P1, ZB - 0.2, ZF + 0.02, "timber", 0.6)
    S.floor(m, P1, X - 0.05, ZB - 0.2, ZF + 0.02, "concrete", 0.62)
    for a, c in ((-X, -8.7), (-8.7, 8.7), (8.7, X)):
        m.slab("concrete", a, c, S.BASE, F, ZF + 0.02, ZA, skip="-y", color=0.72)
        m.collide((c - a, F - S.BASE, ZA - ZF), ((a + c) / 2, (F + S.BASE) / 2, (ZA + ZF) / 2))
        S.step(m, a + 0.01, c - 0.01, ZA, -0.01)
    for i in range(1, 12):
        x = P2 + (P1 - P2) * i / 12
        m.slab("timber_dark", x - 0.008, x + 0.008, F, F + 0.006, ZB, ZF, skip="-y", color=0.7)
    for i in range(-5, 6):
        m.slab("steel_dark", 4.6 * i - 0.01, 4.6 * i + 0.01, F, F + 0.006, ZF + 0.35, ZA - 0.15, skip="-y", color=0.8)
    m.slab("yellow", -X + 0.02, X - 0.02, F, F + 0.006, ZA - 0.13, ZA - 0.02, skip="-y", color=OLD)
    b.mesh("walls", m, indoors=True)


def roof(b):
    m = Mesh()
    a = math.degrees(math.atan(K))
    ends = {1: 0.5, -1: -18.6}
    g = np.random.default_rng(6)
    for s in (1, -1):
        run = abs(ends[s] - ZR)
        slope = run * math.hypot(1, K)
        q = rx(s * a)
        for i in range(26):
            x = -X + 1 + 2 * i
            for j in range(2):
                f = (j + 0.5) / 2
                at = (x, RIDGE - K * run * f + 0.06, ZR + s * run * f)
                glass = j == 0 and i % 4 == 2
                mat = "glass" if glass else "plate_rust" if g.random() < 0.16 else "wall_panel_dark"
                m.box(mat, (2.0, 0.03 if glass else 0.12, slope / 2), at, q, bevel=0, color=1.0 if glass else 0.55 + 0.2 * g.random())
            for e in (0, 1):
                m.box("steel_dark", (0.07, 0.07, slope), (-X + 2 * i + e, RIDGE - K * run / 2 + 0.15, ZR + s * run / 2), q, bevel=0, color=0.9)
        for k in range(4):    # solid in pieces, so that it can be measured and nobody falls through
            m.collide((13, 0.16, slope), (-19.5 + 13 * k, RIDGE - K * run / 2 + 0.06, ZR + s * run / 2), q)
        for f in (0.03, 0.3, 0.6, 0.93):   # purlins
            m.box("steel_dark", (2 * X - 0.66, 0.14, 0.08), (0, RIDGE - K * run * f - 0.07, ZR + s * run * f), q, bevel=0)
    m.box("steel_dark", (2 * X + 0.1, 0.1, 0.6), (0, RIDGE + 0.2, ZR), bevel=0)
    for x in (-14.0, 4.2, 18.0):       # vents along the ridge
        m.box("wall_panel_dark", (5.0, 0.7, 1.0), (x, RIDGE + 0.55, ZR), bevel=0, color=0.7)
        m.box("steel_dark", (5.4, 0.08, 1.5), (x, RIDGE + 0.94, ZR), bevel=0)
        for z in (-1, 1):
            for k in range(3):
                m.box("black", (4.6, 0.09, 0.02), (x, RIDGE + 0.42 + 0.18 * k, ZR + 0.505 * z), bevel=0)
    # frames: yellow, from wall to wall, and the posts of the arcade
    xs = [-X + 0.55 + (2 * X - 1.1) * i / 12 for i in range(13)]
    for x in xs:
        if min(abs(x - P1), abs(x - P2)) > 0.5:
            for s, z in ((1, ZF - 0.1), (-1, ZB + 0.1)):
                m.beam("yellow", (x, line(z) - 0.25, z), (x, RIDGE - 0.28, ZR), 0.16, color=YEL)
                m.beam("yellow", (x, 5.0, ZR + s * 4.6), (x, line(ZR + s * 2.6) - 0.3, ZR + s * 2.6), 0.08, color=OLD)
                m.beam("yellow", (x, 5.0, ZR + s * 0.1), (x, line(ZR + s * 2.6) - 0.3, ZR + s * 2.6), 0.08, color=OLD)
            m.beam("yellow", (x, 5.0, ZF - 0.05), (x, 5.0, ZB + 0.05), 0.12, color=OLD)
            m.beam("yellow", (x, 5.0, ZR), (x, RIDGE - 0.3, ZR), 0.08, color=OLD)
        z = ZA - 0.35
        m.box("yellow", (0.2, line(z) - F - 0.1, 0.2), (x, (line(z) - 0.1 + F) / 2, z), bevel=0.01, color=YEL)
        m.box("steel_dark", (0.4, 0.14, 0.4), (x, F + 0.07, z), bevel=0.01)
        m.box("steel_dark", (0.215, 0.5, 0.215), (x, F + 1.0, z), bevel=0, color=0.9)
        m.collide((0.26, 3.6, 0.26), (x, F + 1.8, z))
        m.beam("yellow", (x, line(z) - 0.2, z), (x, line(ZF + 0.3) - 0.22, ZF + 0.3), 0.14, color=OLD)
        m.beam("yellow", (x, 3.15, z), (x, line(z - 1.0) - 0.25, z - 1.0), 0.07, color=OLD)
    m.box("yellow", (2 * X - 0.9, 0.2, 0.14), (0, line(ZA - 0.35) - 0.16, ZA - 0.35), bevel=0, color=YEL)
    # the kitchen's chimney and its cowl, and a tank
    for x, h, r in ((-15.0, 3.2, 0.3), (-18.2, 2.4, 0.2)):
        y = line(-16.0) - 0.1
        m.cyl("rust" if r > 0.25 else "steel", r, h, (x, y, -16.0), seg=14)
        m.lathe("steel_dark", [(r * 1.5, h + 0.12), (0, h + 0.4)], (x, y, -16.0), seg=14)
        m.lathe("steel_dark", [(0, h + 0.1), (r * 1.5, h + 0.12)], (x, y, -16.0), seg=14)
        for k in range(3):
            m.beam("steel_dark", np.array([x, y + h - 0.05, -16.0]) + ry(120 * k) @ np.array([0, 0, r * 0.9]), np.array([x, y + h + 0.14, -16.0]) + ry(120 * k) @ np.array([0, 0, r * 0.9]), 0.03)
        m.lathe("steel_dark", [(r + 0.16, 0.1), (r + 0.02, 0.5)], (x, y, -16.0), seg=14)
    b.mesh("roof", m, indoors=True)


def front(b):
    """Names, lamps and what stands about in the arcade."""
    m = Mesh()
    z = 0.42
    m.slab("steel_dark", -X, X, 3.0, 3.96, z, z + 0.08, bevel=0, color=0.9)
    for y in (3.0, 3.96):
        m.slab("yellow", -X - 0.02, X + 0.02, y - 0.04, y + 0.04, z - 0.03, z + 0.13, bevel=0, color=OLD)
    for a, c, mat, k, text, ink, ic in ((-X + 0.15, P2 - 0.1, "red", 0.75, "SECOND SITTING", "white", 1.0), (P2 + 0.1, P1 - 0.1, "green", 1.3, "GENERAL STORE", "white", 1.0),
                                        (P1 + 0.1, X - 0.15, "black", 1.0, "TRADE OFFICE", "yellow", YEL)):
        m.slab(mat, a, c, 3.08, 3.88, z + 0.08, z + 0.1, bevel=0, color=k)
        m.text(ink, text, 0.5, ((a + c) / 2, 3.24, z + 0.1), depth=0.02, color=ic, track=0.16)
    for x in (-X + 1.5, -16.0, -11.5, P2 - 1.2, P2 + 0.8, P1 - 0.9, P1 + 1.5, 21.0, X - 1.5):
        m.beam("steel_dark", (x, 3.5, z), (x, 3.75, ZA - 0.35), 0.06)
    # MARKET on the roof, as tall as a man
    for i, x in enumerate((-5.0, -1.7, 1.7, 5.0)):
        m.beam("steel_dark", (x, line(-1.6) + 0.1, -1.6), (x, 6.3, -1.6), 0.08)
        m.beam("steel_dark", (x, line(-3.4) + 0.1, -3.4), (x, 6.1, -1.65), 0.06)
    for y in (4.95, 6.2):
        m.box("steel_dark", (11.2, 0.07, 0.05), (0, y, -1.54), bevel=0)
    m.text("sign_amber", "MARKET", 1.35, (0, 4.9, -1.5), depth=0.08, track=0.28, color=0.9)
    # roller shutters wound up over the ways in, and a warm air blower inside each
    for x0, x1 in ((-6.0, -3.6), (3.1, 5.1), (16.3, 19.5)):
        c, w = (x0 + x1) / 2, x1 - x0
        m.rod("steel", (x0 - 0.1, F + 3.2, ZF + 0.5), (x1 + 0.1, F + 3.2, ZF + 0.5), 0.17, seg=12)
        for s in (x0 - 0.12, x1 + 0.12):
            m.box("steel_dark", (0.08, 0.4, 0.42), (s, F + 3.2, ZF + 0.49), bevel=0)
            m.box("steel_dark", (0.09, 2.9, 0.07), (s + (0.03 if s < c else -0.03), F + 1.45, ZF + 0.375), bevel=0)
        m.box("wall_panel_dark", (w, 0.34, 0.4), (c, F + 3.15, ZF - 0.24), bevel=0.02, color=0.8)
        m.box("glow_dull", (w - 0.2, 0.012, 0.12), (c, F + 2.975, ZF - 0.24), bevel=0)
    # things in the arcade: benches, sacks, a barrow, drums of cable, and the boards
    S.bench(m, (-21.6, F, ZF + 0.6), 0, 2.6)
    S.bench(m, (-14.8, F, ZF + 0.6), 0, 2.6, mended=True)
    S.bench(m, (22.7, F, ZF + 0.6), 0, 2.4, ("timber_dark", 1.3))
    for i, (x, c) in enumerate(((0.0, "#C9B28C"), (0.6, "#B79C72"), (1.2, "#C9B28C"))):
        sack(m, (x, F, ZF + 0.62), 30 * i, c)
    m.collide((1.9, 0.6, 0.5), (0.6, F + 0.3, ZF + 0.62))
    for i in range(3):
        m.box("timber", (0.62, 0.34, 0.46), (6.7 + 0.72 * (i % 2), F + 0.17 + 0.35 * (i // 2), ZF + 0.62), ry(5 * i - 4), bevel=0, color=0.9)
        for k in range(2):
            m.box("timber_dark", (0.64, 0.03, 0.475), (6.7 + 0.72 * (i % 2), F + 0.1 + 0.14 * k + 0.35 * (i // 2), ZF + 0.62), ry(5 * i - 4), bevel=0)
    m.collide((1.4, 0.69, 0.5), (7.05, F + 0.345, ZF + 0.62))
    menu(m, (-7.1, F, ZF + 0.95), 14)
    m.beam("steel_dark", (-2.6, F + 2.5, ZF + 0.3), (-2.6, F + 2.5, ZF + 0.78), 0.05)     # the shift bell
    m.lathe("gold_foil", [(0.17, 0), (0.15, 0.04), (0.11, 0.14), (0.1, 0.24), (0.05, 0.3), (0, 0.31)], (-2.6, F + 2.12, ZF + 0.68), seg=16, crease=60)
    m.lathe("gold_foil", [(0, 0.28), (0.09, 0.22), (0.15, 0.0), (0.17, 0.0)], (-2.6, F + 2.12, ZF + 0.68), seg=16, color=0.5)
    m.rod("rubber", (-2.6, F + 2.24, ZF + 0.68), (-2.6, F + 1.55, ZF + 0.68), 0.01, seg=5)
    S.notice(m, ["ONE BELL", "EAT FIRST", "TWO BELLS", "EAT SECOND"], (-2.6, F + 1.45, ZF + 0.3), size=0.06, head=RED)
    for s in (-1, 1):
        S.handrail(m, [(s * (X - 0.1), F, ZF + 0.35), (s * (X - 0.1), F, ZA - 0.1)])
    for x in (-23.5, -19.0, -14.5, -10.0, -5.0, 0.0, 4.2, 9.0, 13.5, 18.0, 22.5):
        S.pendant(m, (x, line(-2.3), -2.3), 1.35)
    b.mesh("front", m)
    b.put("hp_job_board_breakers", 10.6, ZF + 0.31, 0)
    b.point("term_jobs_2", 10.6, ZF + 1.35, "Job board", 0, 1.6)
    for x in (-21, -12, -3.5, 4.5, 11.5, 20):
        b.light(x, 3.35, -2.1, WARM, 3.0, 7.5, far=90)
    b.light(0, 5.6, 0.6, "#FFB84A", 2.4, 8, far=200)


def sack(m, at, yaw, color):
    """A full sack tied at the neck."""
    q = Mesh()
    q.lathe("cloth", [(0, 0), (0.22, 0.0), (0.27, 0.08), (0.27, 0.34), (0.2, 0.5), (0.07, 0.58), (0.06, 0.61), (0.13, 0.7), (0, 0.66)], seg=14, color=color, crease=80)
    q.lathe("rubber", [(0.075, 0.57), (0.075, 0.61)], seg=10)
    m.merge(q, at, ry(yaw), (1, 1, 0.8))


def menu(m, at, yaw):
    """A chalked board that stands by the door and reads from both sides."""
    q = Mesh()
    for s in (-1, 1):
        r = ry(0 if s > 0 else 180) @ rx(-12)
        o = np.array([0, 0.55, s * 0.13])
        q.box("timber_dark", (0.66, 1.1, 0.03), o, r, bevel=0)
        q.box(VG.G, (0.58, 1.0, 0.004), o + r @ np.array([0, 0, 0.017]), r, bevel=0, color="#24282A")
        for i, (t, size) in enumerate((("TODAY", 0.085), ("STEW", 0.07), ("DUMPLINGS", 0.07), ("FLATBREAD", 0.07), ("TEA, ALWAYS", 0.055))):
            q.text(VG.G, t, size, o + r @ np.array([0, 0.33 - 0.17 * i, 0.0195]), r, depth=0, color="#F0E6CC" if i else "#E8B45A")
    q.collide((0.6, 1.1, 0.4), (0, 0.55, 0))
    m.merge(q, at, ry(yaw))


# ---------------------------------------------------------------- trade office
GOODS = (("METAL ORE", "SCRAP", "HULL PLATE", "FINE STEEL", "COPPER WIRE", "CERAMIC"), ("CORE ICE", "WATER", "FUEL", "FOOD", "TEA", "SUIT CLOTH"))


def office(b):
    m = Mesh()
    # the board: names that never change, and flaps that send you to the counter, where the true price is
    bd = Mesh()
    bd.box("black", (8.2, 3.0, 0.12), (0, 0, 0.06), bevel=0.01)
    for s in (-1, 1):
        bd.box("yellow", (8.36, 0.09, 0.18), (0, 1.5 * s, 0.09), bevel=0, color=YEL)
        bd.box("yellow", (0.09, 3.0, 0.18), (4.13 * s, 0, 0.09), bevel=0, color=YEL)
    bd.text("yellow", "BY THE TONNE", 0.34, (0, 1.0, 0.12), depth=0.012, color=YEL, track=0.25)
    bd.box("yellow", (7.8, 0.025, 0.01), (0, 0.82, 0.124), bevel=0, color=OLD)
    for c, names in enumerate(GOODS):
        x = -3.85 + 4.05 * c
        for i, n in enumerate(names):
            y = 0.5 - 0.35 * i
            bd.text("paint_white", n, 0.17, (x, y, 0.12), depth=0.004, align="l", color="#E9DFCB", track=0.08)
            for k, ch in enumerate("ASK"):
                bd.box("steel_dark", (0.2, 0.27, 0.03), (x + 2.85 + 0.225 * k, y + 0.085, 0.135), bevel=0, color=0.8)
                bd.text("sign_amber", ch, 0.15, (x + 2.85 + 0.225 * k, y + 0.01, 0.151), depth=0, color=0.8)
    for x in (-2.6, 0, 2.6):
        S.gooseneck(bd, (x, 1.62, 0.0), reach=0.75)
    m.merge(bd, (17.9, F + 3.25, ZB), scale=0.94)
    # counter, scales and papers on it, and the clerks' side
    zc = -14.3
    S.counter(m, 12.6, 23.0, zc, 1.05, 0.74, ("wall_panel_dark", 0.9), ("timber", 0.9), n=10)
    y = F + 1.05
    for x in (15.2, 20.2):
        m.box("steel_dark", (0.05, 0.5, 0.05), (x - 0.9, y + 0.25, zc + 0.05), bevel=0), m.box("steel_dark", (0.05, 0.5, 0.05), (x + 0.9, y + 0.25, zc + 0.05), bevel=0)
        m.box("glass_hall", (1.75, 0.34, 0.012), (x, y + 0.3, zc + 0.05), bevel=0)
        m.box("steel_dark", (1.85, 0.05, 0.06), (x, y + 0.5, zc + 0.05), bevel=0)
        m.collide((1.85, 0.52, 0.08), (x, y + 0.26, zc + 0.05))
    VG.place(m, "balance", (17.7, y, zc - 0.1), 0), VG.place(m, "weights", (18.3, y, zc - 0.05), 8)
    S.till(m, (21.8, y, zc - 0.05)), S.till(m, (13.4, y, zc - 0.05))
    for i, x in enumerate((16.6, 19.0, 22.5)):
        m.box("timber", (0.24, 0.012, 0.33), (x, y + 0.006, zc + 0.1), ry(9 * i - 8), bevel=0)
        m.box("paper", (0.21, 0.004, 0.29), (x, y + 0.014, zc + 0.1), ry(9 * i - 8), bevel=0, color=0.9)
    for i in range(4):
        S.cabinet(m, (13.9 + 1.25 * i, F, ZB), 0, 1.1, 1.3, 0.5, ("blue_grey", 1.0), ("steel_dark", 1.0), cols=2, drawers=4)
    m.box("steel_dark", (1.0, 1.15, 0.8), (20.1, F + 0.575, ZB + 0.42), bevel=0.02, color=1.1, solid=True)      # the safe
    m.cyl("steel_bright", 0.12, 0.03, (20.1, F + 0.7, ZB + 0.82), rx(90), seg=14)
    for k in range(3):
        m.box("steel_bright", (0.34, 0.03, 0.03), (20.1, F + 0.7, ZB + 0.865), rz(60 * k), bevel=0)
    # samples on a long bench under the left wall
    w = Mesh()
    w.box("timber", (6.0, 0.07, 0.8), (0, 0.88, 0.45), bevel=0.006, color=0.8)
    w.box("timber", (5.8, 0.03, 0.6), (0, 0.25, 0.45), bevel=0, color=0.6)
    for x in (-2.85, -0.95, 0.95, 2.85):
        for z in (0.12, 0.78):
            w.box("steel_dark", (0.08, 0.85, 0.08), (x, 0.425, z), bevel=0)
    w.collide((3.0, 0.92, 0.84), (-1.5, 0.46, 0.45)).collide((3.0, 0.92, 0.84), (1.5, 0.46, 0.45))
    kinds = (("ORE", "ore", (0.85, 0.7, 0.6)), ("SCRAP", None, None), ("PLATE", None, None), ("STEEL", None, None), ("WIRE", None, None), ("CERAMIC", "stone", (1.2, 1.15, 1.05)))
    g = np.random.default_rng(9)
    for i, (name, mat, c) in enumerate(kinds):
        x = -2.5 + 1.0 * i
        if name in ("ORE", "SCRAP", "CERAMIC"):
            for s in (-1, 1):
                w.box("steel_dark", (0.74, 0.12, 0.02), (x, 0.975, 0.45 + 0.25 * s), bevel=0), w.box("steel_dark", (0.02, 0.12, 0.5), (x + 0.36 * s, 0.975, 0.45), bevel=0)
            if mat:
                Q.rubble(w, (x, 0.92, 0.45), (0.3, 0.2), 0.14, i, "#FFFFFF", 12, mat) if mat == "stone" else None
                for _ in range(14):
                    s = 0.07 + 0.08 * g.random()
                    w.box(mat, (s, s * 0.8, s), (x + 0.5 * (g.random() - 0.5), 0.95 + 0.1 * g.random(), 0.45 + 0.3 * (g.random() - 0.5)), rx(90 * g.random()) @ rz(90 * g.random()), bevel=0, color=c)
            else:
                for _ in range(16):
                    w.box(("rust", "steel", "yellow", "orange_panel")[g.integers(4)], (0.08 + 0.2 * g.random(), 0.02 + 0.05 * g.random(), 0.04 + 0.06 * g.random()), (x + 0.36 * (g.random() - 0.5), 0.96 + 0.12 * g.random(), 0.45 + 0.24 * (g.random() - 0.5)), ry(180 * g.random()) @ rz(30 * (g.random() - 0.5)), bevel=0, color=0.8)
        elif name == "PLATE":
            for k in range(4):
                w.box("steel", (0.66, 0.025, 0.46), (x, 0.93 + 0.028 * k, 0.45), ry(4 * k - 6), bevel=0, color=0.7)
        elif name == "STEEL":
            for k in range(3):
                w.box("steel_bright", (0.16, 0.1, 0.5), (x - 0.19 + 0.19 * k, 0.965, 0.45), bevel=0.02, color=0.8)
            w.box("steel_bright", (0.16, 0.1, 0.5), (x - 0.095, 1.065, 0.45), bevel=0.02, color=0.8)
        else:
            w.lathe("rust", [(0.1, 0), (0.24, 0), (0.24, 0.02), (0.1, 0.02)], (x, 0.92, 0.45), seg=14), w.lathe("gold_foil", [(0.19, 0.02), (0.2, 0.06), (0.19, 0.1), (0.2, 0.14), (0.19, 0.18)], (x, 0.92, 0.45), seg=16, color=(1.1, 0.7, 0.5))
            w.lathe("rust", [(0, 0.18), (0.24, 0.18), (0.24, 0.2), (0, 0.2)], (x, 0.92, 0.45), seg=14)
        w.box(VG.G, (0.4, 0.13, 0.01), (x, 0.84, 0.865), bevel=0, color=VG.CREAM)
        w.text(VG.G, name, 0.06, (x, 0.81, 0.871), depth=0, color=VG.INK)
    m.merge(w, (P1 + 0.1, F, -9.3), ry(90))
    S.board(m, "SAMPLES", 0.2, (P1 + 0.1, F + 2.0, -9.3), ry(90), ("steel_dark", 1.0), depth=0.04)
    # the public scale, with the weights to check it by
    S.board(m, "HONEST SCALES", 0.26, (X - 0.3, F + 2.9, -8.6), ry(-90), ("black", 1.0), depth=0.05)
    S.notice(m, ["CHECKED BY THE COMMITTEE", "CHECK IT AGAIN IF YOU LIKE"], (X - 0.3, F + 2.3, -8.6), ry(-90), 0.075, head="#33393B")
    for i, h in enumerate((0.62, 0.46, 0.34)):
        z = -11.0 - 0.62 * i
        m.lathe("steel_dark", [(0, 0), (h * 0.42, 0), (h * 0.45, 0.03), (h * 0.45, h * 0.8), (h * 0.3, h * 0.86), (h * 0.14, h * 0.9), (h * 0.14, h), (0, h)], (X - 0.75, F, z), seg=16, color=1.2)
        m.collide((h * 0.85, h, h * 0.85), (X - 0.75, F + h / 2, z))
    # a stack of plate on timbers, and a clock
    for i in range(7):
        m.box(("rust", "steel", "wall_panel_dark")[i % 3], (1.9, 0.05, 1.2), (21.6, F + 0.17 + 0.055 * i, -11.2), ry(3 * math.sin(i * 2)), bevel=0, color=0.75)
    for x in (20.95, 22.25):
        m.box("timber", (0.14, 0.14, 1.2), (x, F + 0.07, -11.2), bevel=0)
    m.collide((1.95, 0.55, 1.25), (21.6, F + 0.275, -11.2))
    clock(m, (P1 + 0.1, F + 3.3, -14.6), ry(90))
    for x, z in ((14.0, -8.0), (21.0, -8.0), (14.0, -14.0), (21.8, -14.0)):
        S.pendant(m, (x, line(z), z), line(z) - 5.0 + 1.1, 0.26)
    b.mesh("office", m, far=55, shadow=False)
    b.put("hp_scale", 22.9, -7.7, 0)
    b.put("hp_ingots", 14.0, -11.6, 8)
    b.point("term_port", 17.7, -13.0, "Market")
    b.light(14.0, F + 3.2, -8.3, WARM, 4.2, 9.5, far=70)
    b.light(21.4, F + 3.2, -8.3, WARM, 4.2, 9.5, far=70, shadow=True)
    b.light(17.8, F + 3.6, -14.3, "#FFE2BC", 4.6, 8, far=70)


def clock(m, at, rot):
    q = Mesh()
    q.cyl("steel_dark", 0.34, 0.07, (0, 0, 0), rx(90), seg=28)
    q.cyl("paint_white", 0.3, 0.004, (0, 0, 0.07), rx(90), seg=28)
    for k in range(12):
        r = rz(30 * k)
        q.box("black", (0.016, 0.05 if k % 3 else 0.08, 0.002), r @ np.array([0, 0.25, 0]) + [0, 0, 0.076], r, bevel=0)
    for a, l, w in ((-130, 0.16, 0.024), (-36, 0.23, 0.016)):
        q.box("black", (w, l, 0.003), rz(a) @ np.array([0, l / 2 - 0.02, 0]) + [0, 0, 0.08], rz(a), bevel=0)
    m.merge(q, at, rot)


# ---------------------------------------------------------------- general store
def store(b):
    m, g = Mesh(), np.random.default_rng(11)

    def unit(x, z, w, yaw, rows, high=0.5, two=False):
        q = Mesh()
        d, n = 0.42, len(rows)
        for f in (0, 180) if two else (0,):
            u = Mesh()
            for i, names in enumerate(rows):
                y = 0.18 + high * i
                u.slab("timber", -w / 2, w / 2, y - 0.03, y, 0.012, d, bevel=0, color=0.85)
                u.slab("timber_dark", -w / 2, w / 2, y - 0.045, y + 0.02, d, d + 0.012, bevel=0)
                S.row(u, -w / 2 + 0.06, w / 2 - 0.05, y, 0.24, g, names)
            u.collide((w, 0.18 + high * (n - 1) + 0.3, d), (0, (0.48 + high * (n - 1)) / 2, d / 2))
            q.merge(u, (0, 0, 0), ry(f))
        top = 0.18 + high * (n - 1) + 0.34
        q.slab("timber", -w / 2, w / 2, 0.08, top, -0.012, 0.012, bevel=0, color=0.65)
        for s in (-w / 2, w / 2):
            q.slab("timber_dark", s - 0.02, s + 0.02, 0, top, -d if two else 0, d, bevel=0)
        m.merge(q, (x, F, z), ry(yaw))

    unit(2.0, ZB, 3.2, 0, [["box"], ["box", "tin"], ["packet"], ["packet", "jar"]])
    unit(5.6, ZB, 3.2, 0, [["tin"], ["packet", "box"], ["jar", "packet"], ["tin", "jar"]])
    unit(P1 - 0.1, -8.6, 3.4, -90, [["box"], ["tin", "box"], ["packet", "box"]])
    unit(P2 + 0.1, -8.6, 3.4, 90, [["box"], ["packet"], ["packet", "jar"]])
    unit(4.2, -8.9, 3.0, 0, [["box"], ["packet", "jar"], ["folded"]], 0.44, True)
    zc = -14.2
    S.counter(m, 1.4, 7.4, zc, 1.0, 0.68, ("green", 1.3), ("timber", 0.95), n=7)
    y = F + 1.0
    S.till(m, (5.2, y, zc - 0.05))
    VG.place(m, "dial_scale", (6.6, y, zc - 0.08), 0), VG.place(m, "caddy", (2.3, y, zc), 15)
    for k in range(3):
        VG.place(m, "loaf", (2.9 + 0.33 * k, y + 0.012, zc), 70 * k, VG.ITEMS["loaf"][1][k])
    m.box("timber_pale", (1.1, 0.012, 0.4), (3.23, y + 0.006, zc), bevel=0)
    # hanging over it: lanterns, coils of rope, a pan or two
    m.rod("steel_dark", (1.2, F + 2.65, zc - 0.2), (7.6, F + 2.65, zc - 0.2), 0.018, seg=7)
    for x in (1.3, 7.5):
        m.rod("steel_dark", (x, F + 2.65, zc - 0.2), (x, line(zc - 0.2), zc - 0.2), 0.012, seg=5)
    for i, n in enumerate(("coil", "lantern", "coil", "lantern", "coil")):
        x = 1.8 + 0.62 * i
        m.merge(S.lite(VG.made(n, VG.ITEMS[n][1][i % 3]), 0.014), (x, F + (2.62 if n == "coil" else 2.25), zc - 0.2), ry(20 * i))
        if n == "lantern":
            m.rod("steel_dark", (x, F + 2.5, zc - 0.2), (x, F + 2.65, zc - 0.2), 0.004, seg=4)
    for k in range(3):
        VG.pan(m, (5.6 + 0.42 * k, F + 2.64, zc - 0.2), 0.12 + 0.02 * k)
    # brooms and shovels in a drum, sacks by the door, and a cat's bed nobody has moved
    m.lathe("rust", [(0, 0), (0.24, 0), (0.24, 0.55), (0.25, 0.56), (0.22, 0.56), (0.22, 0.1), (0, 0.1)], (9.3, F, -12.2), seg=14)
    for k in range(5):
        a = ry(72 * k) @ np.array([0.15, 0, 0])
        m.rod("timber_pale", np.array([9.3, F + 0.1, -12.2]) + a * 0.5, np.array([9.3, F + 1.4, -12.2]) + a * 1.4, 0.014, seg=6)
        m.box(("steel", "timber")[k % 2], (0.2, 0.22, 0.05), np.array([9.3, F + 1.5, -12.2]) + a * 1.45, ry(72 * k), bevel=0)
    m.collide((0.55, 1.4, 0.55), (9.3, F + 0.7, -12.2))
    for i in range(3):
        sack(m, (-0.95, F, -11.4 - 0.55 * i), 40 * i, ("#C9B28C", "#B79C72")[i % 2])
    m.collide((0.5, 0.6, 1.7), (-0.95, F + 0.3, -11.95))
    m.lathe("timber_pale", [(0, 0), (0.24, 0), (0.28, 0.12), (0.25, 0.12), (0.22, 0.04), (0, 0.04)], (-0.8, F, -16.9), seg=14)
    m.lathe("cloth", [(0.23, 0.05), (0.12, 0.08), (0, 0.07)], (-0.8, F, -16.9), seg=12, color="#8E3B2C")
    S.notice(m, ["IF WE HAVE NOT GOT IT", "YOU DO NOT NEED IT"], (1.9, F + 2.5, ZB), size=0.11, head="#2F5A45")
    S.notice(m, ["NO TICK", "NOT EVEN YOU, GIL"], (P2 + 0.1, F + 2.2, -12.0), ry(90), 0.09, head="#8A3424")
    for x, z in ((1.6, -7.0), (6.9, -7.0), (4.2, -12.2)):
        S.pendant(m, (x, line(z), z), line(z) - 5.0 + 1.3, 0.24)
    b.mesh("store", m, far=50, shadow=False)
    b.light(1.6, F + 3.0, -7.4, WARM, 3.8, 8, far=65)
    b.light(6.9, F + 3.0, -7.4, WARM, 3.8, 8, far=65)
    b.light(4.2, F + 3.0, -12.8, WARM, 4.0, 8, far=65)
    b.point("term_shop", 4.2, -13.0, "General store")


# ---------------------------------------------------------------- canteen
ZC = -12.3      # middle of the long counter


def table(m, x, z, seed):
    """A table for six with its benches, as the last shift left it."""
    q, g = Mesh(), np.random.default_rng(seed)
    q.box("steel", (2.5, 0.045, 0.8), (0, 0.755, 0), bevel=0.01, color=0.75)
    q.box("steel_dark", (2.3, 0.05, 0.6), (0, 0.71, 0), bevel=0)
    for sx in (-0.9, 0.9):
        q.box("yellow", (0.08, 0.7, 0.08), (sx, 0.35, 0), bevel=0, color=OLD)
        q.box("yellow", (0.08, 0.06, 1.62), (sx, 0.05, 0), bevel=0, color=OLD)
        for s in (-1, 1):
            q.box("yellow", (0.07, 0.38, 0.07), (sx, 0.24, 0.74 * s), bevel=0, color=OLD)
    for s in (-1, 1):
        q.box("timber", (2.5, 0.045, 0.32), (0, 0.45, 0.74 * s), bevel=0.008, color=0.8 + 0.2 * g.random())
    for k in range(4):
        x_, z_ = -0.9 + 0.6 * k + 0.1 * g.random(), (0.2, -0.22)[(k + seed) % 2]
        plate(q, (x_, 0.778, z_), ("#A8622A", "#7A4A22", None, "#6B7A3A")[(k + seed) % 4])
        mug(q, (x_ + 0.2, 0.778, z_ * 0.6), ("#A8392B", "#EDE4D2", "#3F6B58")[g.integers(3)])
    q.merge(S.lite(VG.made("bottle", "#5A2A1C"), 0.018), (0.05, 0.778, 0.02), scale=0.8)
    q.lathe("steel", [(0, 0), (0.03, 0), (0.03, 0.07), (0.02, 0.085), (0, 0.085)], (0.15, 0.778, 0.0), seg=8)
    q.collide((2.5, 0.78, 0.8), (0, 0.39, 0)).collide((2.5, 0.47, 1.8), (0, 0.235, 0))
    m.merge(q, (x, F, z))


def plate(m, at, food):
    """An enamel bowl, full or scraped clean."""
    x, y, z = at
    m.lathe(VG.G, [(0.05, 0), (0.1, 0.03), (0.115, 0.045), (0.1, 0.04), (0.06, 0.012), (0, 0.01)], at, seg=9, color="#DAD6C8", crease=60)
    if food:
        m.lathe(VG.G, [(0.092, 0.031), (0.05, 0.042), (0, 0.045)], at, seg=9, color=food)
    m.box("steel_bright", (0.02, 0.005, 0.17), (x + 0.13, y + 0.003, z), ry(12), bevel=0)


def mug(m, at, color):
    m.lathe(VG.G, [(0.036, 0), (0.04, 0.09), (0.034, 0.09), (0.032, 0.06), (0, 0.06)], at, seg=8, color=color)
    m.tube(VG.G, np.add(at, [(0.038, 0.07, 0), (0.07, 0.06, 0), (0.065, 0.03, 0), (0.037, 0.02, 0)]), 0.006, 4, color)


def stool(m, x, z):
    m.lathe("leather", [(0.16, 0.66), (0.17, 0.7), (0.12, 0.73), (0, 0.735)], (x, F, z), seg=10, color=1.1)
    m.lathe("steel_dark", [(0, 0), (0.19, 0), (0.17, 0.025), (0.03, 0.05), (0.028, 0.66), (0.16, 0.66)], (x, F, z), seg=10)
    t = np.linspace(0, 2 * math.pi, 9)
    m.tube("steel", np.column_stack([x + 0.13 * np.cos(t), 0 * t + F + 0.26, z + 0.13 * np.sin(t)]), 0.01, 4, caps=False)
    m.box("steel", (0.25, 0.014, 0.014), (x, F + 0.26, z), bevel=0)
    m.collide((0.3, 0.72, 0.3), (x, F + 0.36, z))


def canteen(b):
    m = Mesh()
    X0, X1_ = -X + 0.3, P2 - 0.1
    for i, (x, z) in enumerate(((-23.2, -6.25), (-19.3, -6.25), (-15.4, -6.25), (-21.25, -9.35), (-17.35, -9.35))):
        table(m, x, z, i)
    # the counter, and stools along it; at its right end trays slide past the pots
    S.counter(m, -23.6, -8.6, ZC, 1.05, 0.74, ("timber", 0.75), ("steel", 0.85), n=15)
    m.slab("red", -23.58, -8.62, F + 0.62, F + 0.8, ZC + 0.335, ZC + 0.341, skip="-z", color=0.9)
    m.rod("steel_bright", (-23.5, F + 0.24, ZC + 0.52), (-13.0, F + 0.24, ZC + 0.52), 0.02, seg=8)
    for x in np.linspace(-23.4, -13.1, 6):
        m.beam("steel_bright", (x, F + 0.24, ZC + 0.52), (x, F + 0.24, ZC + 0.32), 0.02)
    for i in range(10):
        stool(m, -23.0 + 1.06 * i, ZC + 0.78)
    for z in (0.47, 0.57, 0.67):
        m.rod("steel_bright", (-12.4, F + 0.86, ZC + z), (-8.6, F + 0.86, ZC + z), 0.014, seg=7)
    for x in (-12.3, -10.5, -8.7):
        m.box("steel_dark", (0.03, 0.03, 0.4), (x, F + 0.84, ZC + 0.5), bevel=0)
    m.collide((3.9, 0.9, 0.4), (-10.5, F + 0.45, ZC + 0.52))
    y = F + 1.05
    for i in range(3):       # wells of hot food let into the top under a glass hood
        x = -11.6 + 1.1 * i
        m.box("steel_bright", (0.9, 0.02, 0.5), (x, y + 0.006, ZC - 0.06), bevel=0)
        m.box(VG.G, (0.78, 0.01, 0.4), (x, y + 0.016, ZC - 0.06), bevel=0, color=("#8A4B22", "#B58A3A", "#6B7A3A")[i])
        for k in range(7 if i != 1 else 10):
            a = 2.4 * k
            m.sphere(VG.G, 0.04 if i == 1 else 0.028, (x + 0.3 * math.cos(a) * (k / 9), y + 0.022, ZC - 0.06 + 0.15 * math.sin(a) * (k / 9)), 7, 4, squash=0.6, color=("#B5743A", "#E4CF9A", "#8FA04A")[i])
        m.rod("steel_bright", (x + 0.2, y + 0.03, ZC - 0.1), (x + 0.42, y + 0.22, ZC - 0.28), 0.008, seg=5)
    m.box("glass_hall", (3.5, 0.4, 0.012), (-10.5, y + 0.42, ZC + 0.16), rx(-25), bevel=0)
    for x in (-12.2, -8.8):
        m.beam("steel_bright", (x, y, ZC + 0.22), (x, y + 0.62, ZC + 0.06), 0.03)
    m.box("steel_bright", (3.5, 0.05, 0.3), (-10.5, y + 0.63, ZC - 0.02), bevel=0)
    m.box("lamp_warm", (3.2, 0.012, 0.05), (-10.5, y + 0.6, ZC - 0.02), bevel=0, color=0.5)
    for k in range(6):
        m.box("plastic", (0.44, 0.02, 0.32), (-9.0 + 0.004 * (k % 2), F + 0.885 + 0.022 * k, ZC + 0.57), ry(2 * (k % 3) - 2), bevel=0, color=RED)
    for x, c in ((-22.4, "#A8622A"), (-20.3, None), (-17.1, "#7A4A22")):
        plate(m, (x, y, ZC + 0.14), c), mug(m, (x + 0.24, y, ZC + 0.02), "#EDE4D2")
    for x in (-21.5, -18.2, -15.0):
        VG.place(m, "bottle", (x, y, ZC - 0.05), 0, "#5A2A1C", 0.8)
        m.lathe("steel", [(0, 0), (0.05, 0), (0.05, 0.1), (0.045, 0.1), (0.044, 0.02), (0, 0.02)], (x + 0.16, y, ZC - 0.05), seg=9)
        for k in range(5):
            m.rod("steel_bright", (x + 0.16, y + 0.02, ZC - 0.05), (x + 0.16 + 0.04 * math.cos(k * 1.3), y + 0.19, ZC - 0.05 + 0.04 * math.sin(k * 1.3)), 0.004, seg=3)
    # cook's line along the back wall: two ranges under one hood, a griddle, a long table, sinks
    w = Mesh()
    for k in range(2):
        x = -1.25 + 1.7 * k
        w.box("steel_dark", (1.66, 0.82, 0.78), (x, 0.47, 0.42), bevel=0.01, color=1.1)
        w.box("black", (1.6, 0.08, 0.7), (x, 0.04, 0.4), bevel=0)
        w.box("steel", (1.68, 0.05, 0.82), (x, 0.9, 0.42), bevel=0.006, color=0.7)
        for s in (-0.4, 0.4):
            w.box("steel", (0.74, 0.46, 0.03), (x + s, 0.42, 0.82), bevel=0.01, color=0.75)
            w.rod("steel_bright", (x + s - 0.28, 0.6, 0.865), (x + s + 0.28, 0.6, 0.865), 0.014, seg=7)
            w.box("glass_dark", (0.4, 0.16, 0.006), (x + s, 0.4, 0.837), bevel=0)
        for i in range(5):
            w.cyl("black", 0.026, 0.03, (x - 0.6 + 0.3 * i, 0.77, 0.81), rx(90), seg=8)
    Q.burner(w, (-1.65, 0.925, 0.42), 0, 0.15), Q.stockpot(w, (-1.65, 0.965, 0.42), 20, 0.24, 0.34, False, "#8A4B22")
    Q.burner(w, (-0.85, 0.925, 0.42), 0, 0.15), Q.stockpot(w, (-0.85, 0.965, 0.42), 80, 0.2, 0.28, True)
    Q.burner(w, (0.05, 0.925, 0.42), 0, 0.15), Q.stockpot(w, (0.05, 0.965, 0.42), 40, 0.24, 0.3, False, "#B58A3A")
    w.box("steel_dark", (0.8, 0.05, 0.6), (0.85, 0.95, 0.42), bevel=0.004)           # griddle with flatbreads on it
    for i in range(5):
        w.lathe(VG.G, [(0.085, 0), (0.08, 0.014), (0, 0.018)], (0.6 + 0.25 * (i % 3), 0.976, 0.28 + 0.26 * (i // 3)), seg=10, color=("#D9B276", "#C99A5A")[i % 2])
    hood = [(-2.3, 2.0), (1.5, 2.0), (1.5, 2.2), (0.7, 2.75), (-1.5, 2.75), (-2.3, 2.2)]
    VG.flat(w, "steel", hood, 1.05, (0, 0, 0), color=0.75)
    w.box("black", (3.6, 0.01, 0.9), (-0.4, 1.994, 0.52), bevel=0)
    w.box("lamp_warm", (1.6, 0.012, 0.08), (-0.4, 1.985, 0.7), bevel=0, color=0.6)
    w.collide((3.45, 0.95, 0.85), (-0.4, 0.475, 0.43))
    w.collide((3.8, 0.75, 1.05), (-0.4, 2.37, 0.52))
    m.merge(S.lite(w, 0.015), (-15.2, F, ZB))
    m.rod("steel", (-15.0, F + 2.7, -16.0 - 0.9), (-15.0, line(-16.9), -16.9), 0.28, seg=14)
    m.rod("steel", (-16.4, F + 2.7, -16.9), (-16.4, F + 3.3, -16.9), 0.15, seg=10)
    u = Mesh()
    u.box("steel", (4.4, 0.05, 0.75), (0, 0.9, 0.4), bevel=0.006, color=0.85)
    u.box("steel", (4.2, 0.03, 0.6), (0, 0.3, 0.4), bevel=0, color=0.7)
    for x in (-2.1, 0, 2.1):
        for z in (0.08, 0.72):
            u.box("steel", (0.05, 0.88, 0.05), (x, 0.44, z), bevel=0)
    for k in range(3):
        u.lathe("steel", [(0, 0), (0.22, 0), (0.22, 0.3), (0.23, 0.31), (0, 0.31)], (-1.5 + 0.55 * k, 0.315, 0.4), seg=14, color=0.9)
    u.box("timber_pale", (0.6, 0.035, 0.4), (-1.2, 0.943, 0.42), bevel=0.006)
    VG.place(u, "cabbage", (-1.3, 0.96, 0.4)), VG.place(u, "onion", (-1.05, 0.96, 0.5)), VG.place(u, "onion", (-0.98, 0.96, 0.36), 40)
    for k in range(4):
        u.lathe(VG.G, [(0.05, 0.03 * k), (0.115, 0.03 * k + 0.045), (0.1, 0.03 * k + 0.04), (0, 0.03 * k + 0.02)], (0.2, 0.925, 0.4), seg=12, color="#DAD6C8")
        u.lathe(VG.G, [(0.05, 0.03 * k), (0.115, 0.03 * k + 0.045), (0.1, 0.03 * k + 0.04), (0, 0.03 * k + 0.02)], (0.5, 0.925, 0.4), seg=12, color="#DAD6C8")
    for k in range(6):
        VG.place(u, "bun", (1.2 + 0.14 * (k % 3), 0.94, 0.3 + 0.16 * (k // 3)), 50 * k, VG.ITEMS["bun"][1][k % 3])
    u.box("steel_bright", (0.56, 0.014, 0.42), (1.34, 0.932, 0.38), bevel=0)
    u.slab("timber", -2.1, 2.1, 1.55, 1.59, 0, 0.3, bevel=0, color=0.8)
    for x in (-1.9, 0, 1.9):
        u.beam("steel_dark", (x, 1.38, 0.01), (x, 1.56, 0.26), 0.025)
    S.row(u, -2.0, 2.0, 1.59, 0.13, np.random.default_rng(21), ["jar", "packet"])
    u.rod("steel", (-2.0, 1.4, 0.16), (2.0, 1.4, 0.16), 0.01, seg=5)
    for k in range(4):
        VG.pan(u, (0.3 + 0.42 * k, 1.4, 0.16), 0.11 + 0.015 * (k % 3), ("steel_dark", "steel")[k % 2])
    u.collide((4.4, 0.93, 0.75), (0, 0.465, 0.4))
    m.merge(S.lite(u, 0.012), (-10.6, F, ZB))
    S.cabinet(m, (-20.6, F, ZB), 0, 2.6, 0.92, 0.62, ("steel", 0.8), ("steel", 0.9), cols=3)        # sinks
    for s in (-0.55, 0.55):
        m.box("steel_dark", (0.8, 0.012, 0.42), (-20.6 + s, F + 0.921, ZB + 0.33), bevel=0)
        m.tube("steel_bright", [(-20.6 + s, F + 0.92, ZB + 0.06), (-20.6 + s, F + 1.25, ZB + 0.06), (-20.6 + s, F + 1.28, ZB + 0.14), (-20.6 + s, F + 1.2, ZB + 0.26)], 0.014, seg=7)
    m.slab("tile_white", -23.0, -8.3, F, F + 2.0, ZB, ZB + 0.01, skip="-z", color=(0.85, 0.82, 0.74))
    m.box("white_panel", (1.3, 2.0, 0.8), (-24.5, F + 1.0, ZB + 0.42), bevel=0.02, color=0.85, solid=True)      # the cold cupboard
    m.box("steel_dark", (0.012, 1.8, 0.01), (-24.5, F + 1.0, ZB + 0.822), bevel=0)
    for s in (-0.08, 0.08):
        m.box("steel_bright", (0.03, 0.4, 0.04), (-24.5 + s, F + 1.1, ZB + 0.84), bevel=0)
    # what is on, over the cook's head; and the house rules
    big = Mesh()
    big.box("timber_dark", (4.6, 1.55, 0.05), (0, 0, 0.025), bevel=0)
    big.box(VG.G, (4.4, 1.35, 0.006), (0, 0, 0.053), bevel=0, color="#24282A")
    for (t, size, x, y_, c) in (("TODAY", 0.16, 0, 0.42, "#E8B45A"), ("STEW, UNTIL IT RUNS OUT", 0.12, 0, 0.14, "#F0E6CC"), ("DUMPLINGS", 0.12, -1.0, -0.12, "#F0E6CC"), ("BEANS", 0.12, 1.1, -0.12, "#F0E6CC"),
                                ("FLATBREAD", 0.12, -1.0, -0.38, "#F0E6CC"), ("TEA, ALWAYS", 0.12, 1.1, -0.38, "#F0E6CC")):
        big.text(VG.G, t, size, (x, y_, 0.0575), depth=0, color=c, track=0.06)
    m.merge(big, (-10.6, F + 3.15, ZB))
    S.notice(m, ["BOOTS OFF THE BENCHES", "PLATES BACK, PLEASE"], (X0 + 0.016, F + 2.0, -6.3), ry(90), 0.1, head=RED)
    S.notice(m, ["NO TALK OF WORK", "BEFORE TEA"], (X0 + 0.016, F + 2.0, -9.4), ry(90), 0.1, head="#33393B")
    for i, k in enumerate(("h_meet", "h_cook", "h_boots")):
        m.printed("harrow", k, (X1_ - 0.016, F + 1.7, -7.0 - 0.45 * i), ry(-90), pins=i)
    # by the door: coat hooks with the shift's coats, and a stove to stand round
    q = Mesh()
    q.box("timber", (2.6, 0.12, 0.03), (0, 1.75, 0.03), bevel=0)
    for i in range(6):
        x = -1.1 + 0.44 * i
        q.rod("steel", (x, 1.73, 0.03), (x, 1.76, 0.12), 0.009, seg=5)
        if i not in (2,):
            q.merge(S.lite(VG.made("jacket", ("#4C5A66", "#8C6A3E", "#B5602F")[i % 3]), 0.014), (x, 1.76, 0.12), ry(88)) if i % 2 else hat(q, (x, 1.7, 0.1), ("#C98A2E", "#D8D6D0", "#A8392B")[i % 3])
    m.merge(q, (X1_ - 0.016, F, -10.6), ry(-90))
    for x, z in ((-22.5, -6.3), (-17.0, -6.3), (-11.5, -6.3), (-22.5, -10.6), (-17.5, -10.6), (-12.5, -10.6), (-6.0, -8.0)):
        S.pendant(m, (x, line(z), z), line(z) - 5.0 + 1.5, 0.26, "red")
    b.mesh("canteen", m, far=60, shadow=False)
    b.put("hp_stove", -5.0, -13.4, 20)
    for x, z, e in ((-21.0, -7.6, 4.2), (-13.8, -7.6, 4.2), (-6.0, -8.6, 4.0)):
        b.light(x, F + 3.1, z, WARM, e, 9.5, far=75, shadow=x == -13.8)
    b.light(-19.5, F + 2.9, -14.8, WARM, 3.2, 7.5, far=65)
    b.light(-11.5, F + 2.9, -14.8, WARM, 3.6, 7.5, far=65)


def hat(m, at, color):
    """A hard hat hung up by its strap, seen from above."""
    a = np.linspace(0, math.pi / 2, 5)
    m.lathe("plastic", [(0.13 * math.cos(t), 0.12 * math.sin(t)) for t in a], at, rx(70), seg=12, color=color, crease=80)
    m.lathe("plastic", [(0.125, -0.005), (0.16, -0.005), (0.16, 0.005), (0.125, 0.01)], at, rx(70), seg=12, color=color)


def add(p):
    b = S.Lot(p, "market", 57.0, 8.0)
    shell(b)
    roof(b)
    front(b)
    office(b)
    store(b)
    canteen(b)
    z0, z1, h = ZB, ZF, 4.9
    rooms = ((P1 + 0.1, X - 0.3), (P2 + 0.1, P1 - 0.1), (-X + 0.3, P2 - 0.1))
    for n, (x0, x1) in enumerate(rooms, 1):
        b.room(n, x0, x1, z0, z1, h)
        b.probe(x0, x1, z0, z1, 7.0, "#86745C", 0.45)
    b.room(0, *rooms[0], z0, z1, 3.0, "market_hall", "job")
    b.room(0, *rooms[2], z0, z1, 3.0, "canteen", "job")
    b.view("front", (-12, 1.9, 13), (2, 3.2, -3), 74)
    b.view("office", (18, F + 1.7, -5.6), (17.5, F + 1.9, -15), 84)
    b.view("store", (4.1, F + 1.7, -5.4), (4.2, F + 1.2, -14), 84)
    b.view("canteen", (-3.4, F + 1.7, -6.0), (-16, F + 1.1, -11.5), 80)
