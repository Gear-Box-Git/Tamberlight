"""Two shops under one roof with rooms over them: SIDEARM & SON, gunsmiths, on the right, and SECOND SKIN, outfitters, on the left.

As seen from the street. Everything is in the building's own axes (see south.py): z = 0 is the edge of the street, and the town's x is -48 - x.
The game draws nothing on these shelves by itself: what is for sale comes from data/fight and data/clothes, and what is seen is all here.
"""
import math

import numpy as np

from ..kit.borrow import garment
from ..kit.mesh import I3, rx, ry, rz
from ..kits import props as P
from ..kits import props_stackhouse as Q
from ..kits import vantry as V
from ..kits.harrow import OLD, YEL
from ..vantry import gear
from ..vantry import goods as VG
from . import south as S
from .layout import F
from .south import Mesh

T = 3.3                         # height of the shops
C = F + T
UP = C + 0.3                    # floor of the rooms above
TOP = UP + 3.5
ZF, ZB = -1.4, -10.6            # insides of the front and the back wall
X1 = 12.7
WARM = "#FFC98A"
BRICK, PLASTER = ("brick_dark", 1.0), ("plaster", 0.62)
TEAL = "#2F5A5C"


def shell(b):
    m = Mesh()
    o = 13.0
    low = [(o - 11.7, o - 6.3, F + 0.5, F + 2.75, "glass"), (o - 4.9, o - 3.4, F, F + 2.35, "door"), (o - 2.5, o - 1.1, F + 1.0, F + 2.6, "glass"),
           (o + 2.7, o + 4.2, F, F + 2.35, "door"), (o + 6.0, o + 11.6, F + 0.95, F + 2.6, "bars")]
    # below, each shop has its own front; above, they share a plastered one
    S.wall(m, (-o, ZF + 0.15), (0, ZF + 0.15), C, low[:3], out=("teal", 0.95), inn=("plaster", 0.85), dado=("timber", 0.75, 1.0), trim=("timber", 0.9))
    S.wall(m, (0, ZF + 0.15), (o, ZF + 0.15), C, [(a - o, c - o, d, e, w) for a, c, d, e, w in low[3:]], out=BRICK, inn=("plaster", 0.6), dado=("steel_dark", 1.3, 1.0))
    up = lambda *xs: [(o + x - 0.65, o + x + 0.65, UP + 0.8, UP + 2.3, "glass") for x in xs]
    rooms = (-10.4, -6.6, -2.4, 2.4, 6.6, 10.4)
    S.wall(m, (-o, ZF + 0.15), (o, ZF + 0.15), TOP, up(*rooms), y0=C, out=PLASTER, inn=("plaster", 0.7), trim=("timber_dark", 1.2))
    S.wall(m, (o, ZB - 0.15), (-o, ZB - 0.15), TOP, up(-10.4, -4.5, 4.5, 10.4), out=BRICK, inn=("plaster", 0.7), trim=("timber_dark", 1.2))
    S.wall(m, (o - 0.15, ZF), (o - 0.15, ZB), TOP, [], out=BRICK, inn=("plaster", 0.6))
    S.wall(m, (-o + 0.15, ZB), (-o + 0.15, ZF), TOP, [], out=BRICK, inn=("plaster", 0.85))
    S.wall(m, (0, ZF), (0, ZB), C, [], t=0.3, y0=F, out=("plaster", 0.6), inn=("plaster", 0.85))
    # the curtained rooms up there are only as deep as somebody in the street can see
    g = np.random.default_rng(8)
    for (x, z, yaw) in [(x, ZF, 0) for x in rooms] + [(-x, ZB, 180) for x in (-10.4, -4.5, 4.5, 10.4)]:
        lit = (x, yaw) in ((-6.6, 0), (2.4, 0), (6.6, 0), (-10.4, 0), (4.5, 180))
        q = Mesh()
        q.box("window_warm" if lit else "window_dark", (1.3, 1.5, 0.02), (0, UP + 1.55, -0.22), bevel=0, color=(0.5, 0.42, 0.3) if lit else 0.12)
        c = ("#8E3B2C", "#4B6076", "#B08A4A", "#5E7C74")[g.integers(4)]
        for s in (-1, 1):
            w = 0.28 + 0.25 * g.random()
            q.sheet("cloth", lambda u, v, s=s, w=w: (s * (0.66 - w * u), UP + 2.3 - 1.5 * v, -0.17 + 0.025 * math.sin(u * 22)), 12, 1, c)
        if lit and g.random() < 0.7:
            VG.place(q, ("lantern", "jar", "bottle", "teapot")[g.integers(4)], (0.2, UP + 0.8, -0.1), 20)
        m.merge(q, (x, 0, z), ry(yaw))
    # floors and ceilings
    for s, mat, c, e in ((-1, "timber", 0.62, "timber_dark"), (1, "wall_panel_dark", 0.55, "steel_dark")):
        x0, x1 = sorted((0, s * 12.8))
        S.floor(m, x0, x1, ZB - 0.1, ZF + 0.24, mat, c)
        for i in range(1, 13 if s < 0 else 6):
            x = s * 12.8 * i / (13 if s < 0 else 6)
            m.slab(e, x - 0.008, x + 0.008, F, F + 0.006, ZB, ZF, skip="-y", color=0.7)
    m.slab("timber_dark", -12.9, 12.9, C, C + 0.12, ZB - 0.05, ZF + 0.05, bevel=0, color=0.9)
    m.collide((13, 0.3, 9.4), (-6.45, C + 0.15, -6.0)).collide((13, 0.3, 9.4), (6.45, C + 0.15, -6.0))
    for i in range(-5, 6):
        if i:
            m.slab("timber", 2.2 * i - 0.07, 2.2 * i + 0.07, C - 0.2, C, ZB, ZF, skip="+y", color=0.7)
    # roof: a low gravel deck behind the parapet, with a tank, a hut for the stair and washing
    m.slab("concrete", -12.8, 12.8, TOP - 0.75, TOP - 0.55, ZB, ZF, bevel=0, color=0.45)
    m.collide((12.8, 0.3, 9.2), (-6.4, TOP - 0.7, -6.0)).collide((12.8, 0.3, 9.2), (6.4, TOP - 0.7, -6.0))
    S.coping(m, -12.85, 12.85, ZB - 0.15, ZF + 0.15, TOP, "concrete", 0.62)
    b.mesh("walls", m, indoors=True)
    r = Mesh()
    y = TOP - 0.55
    r.box("plate_rust", (2.4, 2.1, 2.0), (-9.6, y + 1.05, -8.6), bevel=0, color=0.9, solid=True)
    r.box("steel_dark", (2.7, 0.08, 2.3), (-9.6, y + 2.14, -8.6), bevel=0)
    r.box("green", (0.8, 1.85, 0.05), (-9.3, y + 0.93, -7.58), bevel=0.01, color=1.2)
    r.lathe("timber_dark", [(0, 1.0), (1.0, 1.0), (0.94, 2.7), (0, 2.7)], (9.2, y, -7.8), seg=18)
    r.lathe("steel_dark", [(1.08, 2.68), (0.0, 3.15)], (9.2, y, -7.8), seg=18)
    for k in (1.25, 1.8, 2.4):
        q = 1.0 - 0.06 * (k - 1.0) / 1.7
        r.lathe("rust", [(q, k - 0.03), (q + 0.02, k - 0.03), (q + 0.02, k + 0.03), (q, k + 0.03)], (9.2, y, -7.8), seg=18)
    for s, t in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
        r.box("steel_dark", (0.12, 1.0, 0.12), (9.2 + 0.62 * s, y + 0.5, -7.8 + 0.62 * t), bevel=0)
    r.collide((2, 3, 2), (9.2, y + 1.5, -7.8))
    for x in (-5.6, 0.4):
        r.rod("steel_dark", (x, y, -5.0), (x, y + 1.9, -5.0), 0.035, seg=7)
        r.collide((0.15, 1.9, 0.15), (x, y + 0.95, -5.0))
    V.cloth_line(r, (-5.6, y + 1.85, -5.0), (0.4, y + 1.85, -5.0), np.random.default_rng(3), 0.2)
    for x in (4.2, 11.6):
        r.cyl("steel", 0.16, 1.5, (x, y, -3.6 if x < 8 else -4.4), seg=12)
        r.lathe("steel_dark", [(0.27, 1.45), (0, 1.72)], (x, y, -3.6 if x < 8 else -4.4), seg=12)
    # pipes and a meter on the back
    for x, c in ((-7.5, "rust"), (0.3, "steel"), (7.2, "rust")):
        r.rod(c, (x, 0.0, ZB - 0.42), (x, TOP - 0.3, ZB - 0.42), 0.07, seg=9)
        for k in (0.8, 3.2, 6.0):
            r.box("steel_dark", (0.24, 0.05, 0.18), (x, k, ZB - 0.38), bevel=0)
    b.mesh("roof", r)
    b.put("sk_air_unit", 2.2, -8.4, 90, y=y)


def front(b):
    m = Mesh()
    zf = ZF + 0.3
    # pavement before the shops, with a step at each door
    m.slab("concrete", -18.0, 18.0, S.BASE, 0.0, zf - 0.02, -0.001, skip="-y", color=0.6)
    for s in (-1, 1):
        m.collide((18, 0.45, 1.12), (9 * s, -0.225, -0.55))
    S.step(m, -5.2, -3.1, zf, zf + 0.5)
    S.step(m, 2.4, 4.5, zf, zf + 0.5)
    m.slab("concrete", -13.06, 13.06, UP - 0.32, UP - 0.05, zf - 0.02, zf + 0.12, bevel=0.01, color=0.62)   # the band between the storeys
    for x in (-13.0, 0.0, 13.0):
        m.slab("concrete", x - 0.2, x + 0.2, 0.0, TOP + 0.05, zf - 0.05, zf + 0.1, bevel=0.01, color=0.55)
    # gunsmith: black board, gold letters, a lamp each side; a shutter housing over the bars
    m.slab("black", 0.45, 12.55, C - 0.38, C + 0.12, zf, zf + 0.16, bevel=0.01)
    m.slab("black", 1.2, 11.8, C + 0.14, C + 0.94, zf + 0.125, zf + 0.2, bevel=0.01)
    for y in (C + 0.14, C + 0.94):
        m.slab("yellow", 1.15, 11.85, y - 0.03, y + 0.03, zf + 0.12, zf + 0.23, bevel=0, color=YEL)
    m.text("yellow", "SIDEARM & SON", 0.52, (6.5, C + 0.28, zf + 0.2), depth=0.025, color=(1.05, 0.86, 0.5), track=0.16)
    m.text("yellow", "GUNSMITHS", 0.2, (8.8, C - 0.24, zf + 0.16), depth=0.008, color=(1.05, 0.86, 0.5), track=0.4)
    m.rod("steel", (5.95, F + 2.82, zf + 0.12), (11.65, F + 2.82, zf + 0.12), 0.1, seg=10)
    for x in (3.3, 6.5, 9.7):
        S.gooseneck(m, (x, C + 1.1, zf), reach=0.62)
    sign = Mesh()     # an iron revolver nobody makes, hung out over the pavement
    sign.beam("steel_dark", (0, 0, 0), (0, 0, 1.15), 0.05)
    sign.beam("steel_dark", (0, -0.5, 0), (0, -0.03, 0.6), 0.03)
    for z in (0.35, 0.95):
        sign.rod("steel_dark", (0, -0.02, z), (0, -0.2, z), 0.01, seg=5)
    q = Mesh()
    outline = [(-0.46, 0.06), (0.1, 0.07), (0.14, 0.12), (0.34, 0.12), (0.37, 0.05), (0.44, 0.02), (0.56, -0.3), (0.42, -0.36), (0.33, -0.12), (0.22, -0.1), (0.2, -0.16), (0.1, -0.16), (0.08, -0.06), (0.0, -0.03), (-0.46, -0.03)]
    VG.flat(q, "yellow", outline, 0.05, (0, 0, -0.025), color=(0.95, 0.78, 0.45))
    sign.merge(q, (0, -0.33, 0.62), ry(90), 0.95)
    m.merge(sign, (12.3, C + 0.75, zf))
    # outfitter: painted front, a cloth awning over the window, and its board
    m.slab("teal", -12.6, -0.4, C - 0.38, C + 0.12, zf, zf + 0.16, bevel=0.01, color=0.8)
    m.slab("teal", -11.6, -1.4, C + 0.14, C + 0.94, zf + 0.125, zf + 0.2, bevel=0.01, color=0.75)
    for y in (C + 0.14, C + 0.94):
        m.slab("white", -11.65, -1.35, y - 0.03, y + 0.03, zf + 0.12, zf + 0.23, bevel=0, color=0.9)
    m.text("white", "SECOND SKIN", 0.52, (-6.5, C + 0.28, zf + 0.2), depth=0.025, track=0.2)
    m.text("white", "WORK SUITS  BOOTS  HARD HATS", 0.13, (-9.0, C - 0.2, zf + 0.16), depth=0.006, track=0.12)
    V.awning(m, 6.0, 1.25, (-9.0, C - 0.42, zf), I3, "#B5602F", "#DDD2BE", 0.5)
    for x in (-10.0, -3.6):
        S.gooseneck(m, (x, C + 1.1, zf), reach=0.62)
    # a boot scraper by each door, a bench between, and a bin
    for x in (-5.5, 4.85):
        m.box("steel_dark", (0.36, 0.02, 0.16), (x, 0.01, zf + 0.3), bevel=0)
        for s in (-1, 1):
            m.box("steel_dark", (0.02, 0.16, 0.02), (x + 0.15 * s, 0.08, zf + 0.3), bevel=0)
        m.box("steel", (0.3, 0.035, 0.008), (x, 0.15, zf + 0.3), bevel=0)
    S.bench(m, (0.0, 0.0, zf + 0.38), 0, 1.8)
    for text, x, c in ((["OPEN", "WIPE YOUR BOOTS"], -2.95, TEAL), (["GUNS UNLOADED", "HELMETS OFF"], 5.2, "#8A3424")):
        S.notice(m, text, (x, F + 1.5, zf), size=0.05, head=c)
    b.mesh("front", m)
    b.light(6.5, C + 0.9, 0.3, "#FFC98A", 3.4, 7.5, far=120)
    b.light(-6.5, C + 0.9, 0.3, "#FFC98A", 3.4, 7.5, far=120)


# ---------------------------------------------------------------- gunsmith
ZC = -6.3      # middle of the counter, with the cage on it


def cage(m):
    """Steel posts and mesh across the whole shop, with a hatch over the counter and a shut gate at the right."""
    top = C - 0.2
    xs = (0.18, 2.3, 4.4, 7.0, 9.1, 11.3, 12.66)
    for x in xs:
        m.box("steel_dark", (0.07, top - F, 0.07), (x, (F + top) / 2, ZC - 0.1), bevel=0)
    m.box("steel_dark", (12.4, 0.07, 0.07), (6.42, top - 0.04, ZC - 0.1), bevel=0)
    for a, c, lo in ((0.18, 2.3, 1.02), (2.3, 4.4, 1.02), (7.0, 9.1, 1.02), (9.1, 11.3, 1.02), (11.3, 12.66, 0.1), (4.4, 7.0, 2.2)):
        m.box("steel_dark", (c - a, 0.05, 0.06), ((a + c) / 2, F + lo + 0.02, ZC - 0.1), bevel=0)
        y0, y1 = F + lo + 0.04, top - 0.07
        for x in np.arange(a + 0.12, c - 0.05, 0.12):
            m.rod("steel", (x, y0, ZC - 0.1), (x, y1, ZC - 0.1), 0.006, seg=4, caps=False)
        for y in np.arange(y0 + 0.25, y1, 0.3):
            m.box("steel", (c - a, 0.012, 0.012), ((a + c) / 2, y, ZC - 0.1), bevel=0)
        m.collide((c - a, top - F - lo, 0.1), ((a + c) / 2, (F + lo + top) / 2, ZC - 0.1))
    m.box("steel_dark", (0.12, 0.2, 0.1), (11.45, F + 1.1, ZC - 0.08), bevel=0.01)
    m.box("gold_foil", (0.03, 0.05, 0.01), (11.45, F + 1.1, ZC - 0.026), bevel=0)
    S.board(m, "NOT YOU", 0.09, (11.98, F + 1.75, ZC - 0.07), I3, ("black", 1.0), depth=0.015, mat_depth=0.003)
    m.slab("steel_dark", 4.42, 6.98, F + 1.03, F + 1.05, ZC - 0.2, ZC + 0.34, bevel=0)     # the worn plate things are passed over


def gunsmith(b):
    m, g = Mesh(), np.random.default_rng(2)
    S.counter(m, 0.2, 11.2, ZC, 1.02, 0.66, ("timber_dark", 1.3), ("timber_dark", 1.1))
    cage(m)
    # wall of guns: boards with a rail each, and drawers below
    z = ZB + 0.04
    m.slab("timber_dark", 0.9, 12.0, F + 1.1, F + 2.95, ZB, z, bevel=0, color=1.1)
    guns = ["harrow_breaker", "kettle_lever", "ostrell_lr9", "dray_porter", "kettle_twelve", "ostrell_sg8", "cal_sporting", "volt_spark"]
    for i, n in enumerate(guns):
        x, y = 1.9 + 1.34 * (i % 4), F + 2.5 - 0.72 * (i // 4)
        gear.show(m, f"guns/{n}", (x, y, z + 0.09), ry(90 if (i // 4) % 2 else -90), 0.028)
        VG.tag(m, (x + 0.45, y - 0.24, z + 0.05), "ASK", 0, 0)
        for s in (-0.2, 0.2):
            m.box("gold_foil", (0.02, 0.03, 0.13), (x + s, y - 0.06, z + 0.065), bevel=0)
    for i in range(5):      # and a rack where the long ones stand upright
        x = 7.6 + 0.4 * i
        n = ("harrow_breaker", "kettle_twelve", "ostrell_lr9", "kettle_lever", "dray_porter")[i]
        gear.show(m, f"guns/{n}", (x, F + 1.95, z + 0.16), rx(90) @ rz(90), 0.019 if n in ("dray_porter", "harrow_breaker") else 0.03)
    for y in (1.42, 2.35):
        m.slab("timber", 7.2, 9.6, F + y, F + y + 0.05, z, z + 0.1, bevel=0)
    for i in range(4):       # shelves of rounds beside it
        y = F + 1.15 + 0.45 * i
        m.slab("steel_dark", 9.9, 12.5, y - 0.03, y, ZB, ZB + 0.3, bevel=0)
        S.row(m, 9.95, 12.45, y, ZB + 0.14, g, ["rounds"])
    S.cabinet(m, (6.45, F, ZB), 0, 11.6, 1.0, 0.5, ("timber_dark", 1.3), ("timber", 0.8), cols=12, drawers=3, solid=False)
    for s in (-1, 1):
        m.collide((5.8, 1.0, 0.5), (6.45 + 2.9 * s, F + 0.5, ZB + 0.25))
    # on top of the drawers: parts being fitted
    y = F + 1.0
    for i, n in enumerate(("barrel_lined", "muzzle_brake", "sight_ring", "light_torch")):
        gear.show(m, f"parts/{n}", (1.3 + 0.42 * i, y, ZB + 0.28), ry(20 + 20 * i), 0.01, True)
    # bench along the right wall behind the cage: a vice, files, a lathe's worth of swarf, the son's stool
    w = Mesh()
    w.box("timber", (2.4, 0.07, 0.68), (0, 0.9, 0.36), bevel=0.006, color=0.8)
    for s in (-1, 1):
        for d in (0.08, 0.62):
            w.box("steel_dark", (0.07, 0.87, 0.07), (1.12 * s, 0.435, d), bevel=0)
    w.box("timber", (2.2, 0.03, 0.5), (0, 0.25, 0.35), bevel=0, color=0.6)
    VG.place(w, "toolbox", (-0.7, 0.27, 0.35), 5), VG.place(w, "toolbox", (0.1, 0.27, 0.35), -8, "#3E5F78")
    P.vice(w, (0.75, 0.935, 0.42), 0)
    P.bench_lamp(w, (-0.85, 0.935, 0.2), 20)
    gear.show(w, "guns/kettle_twelve", (-0.05, 0.935, 0.38), ry(82) @ rz(90), 0.016, True)
    for i, n in enumerate(("hammer", "driver", "driver", "pliers", "wrench")):
        VG.place(w, n, (-0.75 + 0.3 * i, 1.75, 0.03), 0)
        w.rod("steel_dark", (-0.75 + 0.3 * i, 1.76, 0), (-0.75 + 0.3 * i, 1.76, 0.05), 0.005, seg=4)
    w.slab("timber", -1.1, 1.1, 1.3, 1.95, 0, 0.02, bevel=0, color=0.9)
    w.collide((2.4, 0.94, 0.7), (0, 0.47, 0.36))
    m.merge(w, (X1, F, -8.4), ry(-90))
    # the counter: a mat with pistols behind the hatch's edge, rounds, a till
    y = F + 1.02
    m.slab("cloth", 7.3, 9.0, y, y + 0.008, ZC + 0.0, ZC + 0.3, bevel=0, color="#2F5A45")
    S.till(m, (4.85, y + 0.03, ZC - 0.02), 0)
    for i in range(5):
        VG.place(m, "rounds", (2.6 + 0.14 * (i % 3) + 0.07 * (i // 3), y + 0.077 * (i // 3), ZC + 0.14), 0, VG.ITEMS["rounds"][1][i])
    # the customers' side: a glass case in the middle, a rack of old ones on the left, a chair to wait on
    m.slab("timber_dark", 7.2, 9.6, F, F + 0.8, -4.2, -3.5, bevel=0.01, color=1.3)
    m.slab("steel_dark", 7.17, 9.63, F + 0.8, F + 0.83, -4.23, -3.47, bevel=0)
    m.slab("cloth", 7.25, 9.55, F + 0.83, F + 0.838, -4.15, -3.55, bevel=0, color="#6B2A28")
    m.box("glass_hall", (2.36, 0.24, 0.66), (8.4, F + 0.955, -3.85), bevel=0, skip="-y")
    for x in (7.22, 9.58):
        for z_ in (-4.18, -3.52):
            m.box("gold_foil", (0.03, 0.25, 0.03), (x, F + 0.955, z_), bevel=0)
    m.slab("steel_dark", 7.19, 9.61, F + 1.075, F + 1.09, -4.2, -4.16, bevel=0), m.slab("steel_dark", 7.19, 9.61, F + 1.075, F + 1.09, -3.54, -3.5, bevel=0)
    m.collide((2.46, 1.08, 0.76), (8.4, F + 0.54, -3.85))
    flat = lambda yaw: ry(yaw) @ rz(90)
    for i, n in enumerate(("kettle_pocket", "ostrell_sp2", "kettle_pocket")):
        gear.show(m, f"guns/{n}", (7.65 + 0.42 * i, F + 0.838, -3.85), flat(70), 0.009, True)
    for i, n in enumerate(("kettle_knife", "ostrell_knife")):
        gear.show(m, f"blades/{n}", (8.95 + 0.3 * i, F + 0.838, -3.85), flat(84), 0.009, True)
    # used guns, chained, on the party wall
    w = Mesh()
    w.slab("timber_dark", -1.5, 1.5, 0.7, 2.1, 0, 0.03, bevel=0, color=1.1)
    for i, n in enumerate(("dray_porter", "kettle_lever", "kettle_twelve")):
        gear.show(w, f"guns/{n}", (0.0 + 0.16 * (i % 2), 1.85 - 0.42 * i, 0.12), ry(90), 0.02)
        for s in (-0.25, 0.25):
            w.box("steel_dark", (0.02, 0.03, 0.12), (s, 1.79 - 0.42 * i, 0.085), bevel=0)
    w.tube("steel", [(0.62, 2.0, 0.1), (0.66, 1.5, 0.12), (0.6, 0.85, 0.08)], 0.008, seg=4)
    w.slab("timber_dark", -1.5, 1.5, 0.4, 0.44, 0, 0.3, bevel=0)
    w.collide((3.0, 1.8, 0.24), (0, 1.2, 0.12))
    w.text("paint_white", "USED, AND GLAD OF A HOME", 0.07, (0, 2.18, 0.003), depth=0.002, color="#E9DFCB", track=0.08)
    m.merge(w, (0.15, F, -3.9), ry(90))
    # right wall: paper targets, one of them very good
    for i, z_ in enumerate((-2.6, -3.4, -4.2)):
        q = Mesh()
        q.box("paper", (0.5, 0.7, 0.004), (0, 0, 0.002), bevel=0, color=0.92)
        for k, r in enumerate((0.21, 0.15, 0.09, 0.035)):
            q.lathe("plastic", [(r, 0), (r - 0.014 if k < 3 else 0, 0)], (0, 0.04, 0.005), rx(90), seg=24, color="#26282A")
        gg = np.random.default_rng(30 + i)
        for _ in range(6):
            a, r = 6.28 * gg.random(), (0.2, 0.13, 0.03)[i] * gg.random() ** 0.5
            q.cyl("plastic", 0.011, 0.001, (r * math.cos(a), 0.04 + r * math.sin(a), 0.005), rx(90), seg=6, color="#8A3424")
        q.text("plastic", ("DAD", "THE VICAR", "THE SON")[i], 0.045, (0, -0.28, 0.005), depth=0, color="#26282A")
        m.merge(q, (X1, F + 1.75, z_), ry(-90))
    S.bench(m, (X1 - 0.35, F, -3.4), -90, 1.8, ("timber_dark", 1.3), back=False)
    S.notice(m, ["WE MEND WHAT WE SELL", "AND SELL WHAT WE WOULD CARRY"], (12.68, F + 2.45, -3.4), ry(-90), 0.07, head="#33393B")
    # in the window, behind the bars: two more on a stand, and rounds
    m.slab("timber_dark", 6.1, 11.5, F + 0.72, F + 0.9, ZF - 0.5, ZF - 0.02, bevel=0, color=1.2)
    m.collide((5.4, 0.9, 0.5), (8.8, F + 0.45, ZF - 0.26))
    m.slab("timber_dark", 6.15, 11.45, F, F + 0.72, ZF - 0.46, ZF - 0.42, bevel=0, color=1.0)
    for i, (n, x) in enumerate((("harrow_breaker", 7.2), ("cal_sporting", 10.3))):
        gear.show(m, f"guns/{n}", (x, F + 1.22, ZF - 0.26), ry(-90) @ rx(-14), 0.018)
        for s in (-0.25, 0.25):
            m.box("timber", (0.03, 0.3, 0.16), (x + s, F + 1.02, ZF - 0.26), bevel=0)
    for i in range(6):
        VG.place(m, "rounds", (8.45 + 0.14 * (i % 4) + 0.07 * (i // 4), F + 0.9 + 0.077 * (i // 4), ZF - 0.22), 0, VG.ITEMS["rounds"][1][(2 * i) % 5])
    for x, z_ in ((3.4, -3.8), (8.4, -3.8), (3.0, -8.4), (8.6, -8.4)):
        S.pendant(m, (x, C - 0.0, z_), 0.75)
    b.mesh("gunsmith", m, far=42, shadow=False)
    b.light(4.6, F + 2.3, -3.8, WARM, 3.4, 7.5, far=60, shadow=True)
    b.light(9.6, F + 2.3, -3.6, WARM, 2.6, 6.5, far=60)
    b.light(3.2, F + 2.3, -8.3, WARM, 3.0, 7, far=60)
    b.light(9.2, F + 2.3, -8.3, WARM, 3.0, 7, far=60)
    b.point("term_gunsmith", 5.7, -5.35, "Gunsmith")


# ---------------------------------------------------------------- outfitter
def hard_hat(m, at, yaw, color):
    """Ribbed work helmet with a peak to +Z and a lamp bracket."""
    q = Mesh()
    a = np.linspace(0, math.pi / 2, 4)
    q.lathe("plastic", [(0.128 * math.cos(t), 0.03 + 0.125 * math.sin(t)) for t in a], seg=10, color=color, crease=80)
    q.lathe("plastic", [(0.122, 0.022), (0.145, 0.018), (0.148, 0.026), (0.128, 0.034)], seg=10, color=color)
    q.sheet("plastic", lambda u, v: ((0.13 + 0.07 * v * math.sin(math.pi * u)) * math.cos(math.pi * (0.15 + 0.7 * u)), 0.03 - 0.012 * v, (0.13 + 0.07 * v * math.sin(math.pi * u)) * math.sin(math.pi * (0.15 + 0.7 * u))), 5, 1, color, both=True)
    for x in (0,):
        q.tube("plastic", [(x, 0.03 + 0.127 * math.sin(t), 0.129 * math.cos(t)) for t in np.linspace(0.35, 2.7, 5)], 0.012, seg=4, color=color)
    q.box("steel_dark", (0.05, 0.035, 0.02), (0, 0.08, 0.125), bevel=0)
    m.merge(q, at, ry(yaw), scale=(0.92, 1, 1.12))


def rail_of_work(m, x, z, w, yaw, dyes, seed=0):
    """Floor rail with coveralls and jackets on hangers, facing along it."""
    q = Mesh()
    q.rod("steel", (-w / 2, 1.72, 0), (w / 2, 1.72, 0), 0.018, seg=8)
    for s in (-1, 1):
        q.rod("steel", (s * w / 2, 0.02, 0), (s * w / 2, 1.72, 0), 0.018, seg=8)
        q.box("steel_dark", (0.06, 0.03, 0.56), (s * w / 2, 0.015, 0), bevel=0)
    n = len(dyes)
    for k, dye in enumerate(dyes):
        x_ = -w / 2 + w * (k + 0.5) / n
        q.tube("steel", [(x_, 1.6, 0), (x_, 1.74, 0.0), (x_, 1.73, 0.03)], 0.004, 4)
        q.box("timber", (0.02, 0.03, 0.36), (x_, 1.59, 0), bevel=0)
        q.merge(S.lite(garment("mf"[k % 2], dye, "jacket" if (k + seed) % 4 == 1 else "coverall", 2), 0.06), (x_, 1.61, 0), ry(90 + 6 * math.sin(3 * k + seed)))
    q.collide((w, 1.75, 0.5), (0, 0.875, 0))
    m.merge(q, (x, F, z), ry(yaw))


def outfitter(b):
    m, g = Mesh(), np.random.default_rng(5)
    # counter at the back right, beside the way through to the store
    S.counter(m, -4.6, -1.3, -7.4, 1.0, 0.7, ("teal", 0.9), ("timber", 1.0))
    y = F + 1.0
    S.till(m, (-1.8, y, -7.45), 0)
    VG.place(m, "folded", (-3.0, y, -7.4), 6, "#4C5A66"), VG.place(m, "gloves", (-3.6, y, -7.35), 12), hard_hat(m, (-4.15, y, -7.4), 20, "#C98A2E")
    m.tube("linen", [(-2.6, y + 0.005, -7.2), (-2.35, y + 0.005, -7.1), (-2.25, y - 0.15, -7.02), (-2.2, y - 0.4, -7.02)], 0.012, 4, color="#D9B23A")     # a tape
    def shelves(x, z, w, yaw, rows):
        q = Mesh()
        n = len(rows)
        for i, names in enumerate(rows):
            h = 0.3 + 0.48 * i
            q.slab("timber", -w / 2, w / 2, h - 0.03, h, 0, 0.38, bevel=0, color=0.85)
            if names == "hats":
                for k in range(int(w / 0.36)):
                    hard_hat(q, (-w / 2 + 0.2 + 0.36 * k, h, 0.18), 6 * math.sin(k * 2), ("#C98A2E", "#D8D6D0", "#A8392B", "#3E5F78")[(k // 2 + i) % 4])
            elif names == ["boots"]:
                for k in range(int(w / 0.5)):
                    q.merge(S.lite(VG.made("boots", VG.ITEMS["boots"][1][k % 3]), 0.022), (-w / 2 + 0.28 + 0.5 * k, h, 0.17), ry(5 * math.sin(3 * k)))
            elif names:
                S.row(q, -w / 2 + 0.06, w / 2 - 0.04, h, 0.17, g, names)
        for s in (-w / 2, w / 2):
            q.slab("timber_dark", s - 0.02, s + 0.02, 0, 0.3 + 0.48 * n - 0.1, 0, 0.38, bevel=0)
        q.slab("timber_dark", -w / 2, w / 2, 0.1, 0.3 + 0.48 * n - 0.1, 0, 0.015, bevel=0, color=0.8)
        q.collide((w, 0.3 + 0.48 * n - 0.1, 0.4), (0, 0.15 + 0.24 * n, 0.2))
        m.merge(q, (x, F, z), ry(yaw))
    shelves(-1.9, ZB, 3.2, 0, [["boots"], ["folded"], "hats", ["box"]])
    shelves(-5.3, ZB, 3.2, 0, [["box"], ["folded"], ["packet", "box"], "hats"])
    S.board(m, "BOOTS  HATS  GLOVES", 0.13, (-3.6, F + 2.65, ZB), I3, ("teal", 0.8), ("white", 1.0), depth=0.03)
    # armour on a plinth in the back left corner, lit from above
    m.slab("steel_dark", -12.5, -7.3, F, F + 0.24, ZB + 0.02, ZB + 1.3, bevel=0.01, color=1.1)
    m.slab("yellow", -12.5, -7.3, F + 0.2, F + 0.235, ZB + 1.3, ZB + 1.31, skip="-z", color=YEL)
    for s in (-1, 1):
        m.collide((2.6, 0.24, 1.3), (-9.9 + 1.3 * s, F + 0.12, ZB + 0.66))
    for i, k in enumerate(("harrow_medium", "ostrell_medium", "dray_light")):
        x = -11.6 + 1.7 * i
        q = Mesh()
        gear.suit(q, k, (0, 0, 0), I3, 0.05)
        m.merge(S.lite(q, 0.034), (x, F + 0.24, ZB + 0.65), ry(180 + 8 * (1 - i)))
        m.collide((0.7, 1.9, 0.5), (x, F + 1.2, ZB + 0.65))
        m.slab("lamp_warm", x - 0.3, x + 0.3, C - 0.24, C - 0.21, ZB + 1.0, ZB + 1.1, bevel=0, color=0.5)
    S.board(m, "ARMOUR", 0.16, (-9.9, F + 2.65, ZB), I3, ("teal", 0.8), ("white", 1.0), depth=0.03)
    # rails: one along the left wall, one that stands free
    dyes = ["#4C5A66", "#8C6A3E", "#5F6B4A", "#7A3B2C", "#B8923A", "#3C4650", "#B5602F", "#6B6F72"]
    rail_of_work(m, -12.3, -5.3, 2.6, 90, dyes[:6], 0)
    rail_of_work(m, -7.4, -5.3, 2.2, 90, dyes[::-1][:5], 1)
    # a low table of folded things
    m.box("timber_pale", (1.2, 0.05, 1.7), (-9.8, F + 0.62, -4.7), bevel=0.01, color=0.85)
    for s in (-1, 1):
        for t in (-1, 1):
            m.box("timber_pale", (0.07, 0.6, 0.07), (-9.8 + 0.52 * s, F + 0.3, -4.7 + 0.75 * t), bevel=0, color=0.8)
    for i in range(6):
        VG.place(m, "folded", (-10.05 + 0.5 * (i % 2), F + 0.645, -5.25 + 0.52 * (i // 2)), 90, dyes[i])
    m.collide((1.2, 0.8, 1.7), (-9.8, F + 0.4, -4.7))
    # mirror on the party wall, a stool to be fitted on, and a booth with a curtain
    m.box("timber", (0.05, 2.0, 1.0), (-0.18, F + 1.15, -4.3), bevel=0.008, color=0.9)
    m.box("mirror", (0.01, 1.84, 0.86), (-0.21, F + 1.15, -4.3), bevel=0, color=0.75)
    m.lathe("timber", [(0, 0), (0.36, 0), (0.37, 0.02), (0.37, 0.2), (0.35, 0.22), (0, 0.22)], (-1.3, F, -4.3), seg=22)
    m.lathe("cloth", [(0.33, 0.221), (0, 0.226)], (-1.3, F, -4.3), seg=22, color="#6B3A34")
    m.collide((0.66, 0.22, 0.66), (-1.3, F + 0.11, -4.3))
    for s in (-1, 1):
        m.box("lamp_warm", (0.04, 1.2, 0.05), (-0.2, F + 1.3, -4.3 + 0.6 * s), bevel=0, color=0.4)
    m.rod("steel", (-1.75, F + 2.2, -2.95), (-0.15, F + 2.2, -2.95), 0.014, seg=8)
    m.rod("steel", (-1.75, F + 2.2, -2.95), (-1.75, F + 2.2, ZF), 0.014, seg=8)
    m.rod("steel", (-1.75, F + 2.2, -2.95), (-1.75, C, -2.95), 0.01, seg=6)
    m.sheet("cloth", lambda u, v: (-1.75 + 0.04 * math.sin(44 * u), F + 2.18 - 1.95 * v, -1.5 - 1.42 * u), 40, 2, "#7A3B2C")
    m.sheet("cloth", lambda u, v: (-0.2 - 0.55 * u, F + 2.18 - 1.95 * v, -2.95 + 0.04 * math.sin(26 * u)), 20, 2, "#7A3B2C")
    S.bench(m, (-0.55, F, -2.1), -90, 0.9, back=False)
    # window: two dressed dummies and boots between them, on a step
    m.slab("timber", -11.8, -6.2, F, F + 0.42, ZF - 0.95, ZF - 0.02, bevel=0.01, color=0.8)
    for s in (-1, 1):
        m.collide((2.8, 0.42, 0.93), (-9.0 + 1.4 * s, F + 0.21, ZF - 0.48))
    for x, k, dye in ((-10.7, "m", "#B5602F"), (-7.3, "f", "#4C5A66")):
        dummy(m, (x, F + 0.42, ZF - 0.45), 0 if x < -9 else -8, k, dye)
        m.collide((0.6, 1.7, 0.5), (x, F + 1.27, ZF - 0.45))
    for i, x in enumerate((-9.5, -9.05, -8.6)):
        VG.place(m, "boots", (x, F + 0.42 + 0.16 * (i % 2), ZF - 0.42), 12 - 10 * i, VG.ITEMS["boots"][1][i])
    m.slab("timber_pale", -9.3, -8.8, F + 0.42, F + 0.58, ZF - 0.62, ZF - 0.22, bevel=0)
    S.notice(m, ["TRY IT ON", "NOBODY LAUGHS TWICE"], (-0.15, F + 1.9, -5.6), ry(-90), 0.07, head=TEAL)
    for x, z in ((-10.0, -4.4), (-5.6, -4.2), (-3.0, -7.6)):
        S.pendant(m, (x, C, z), 0.7, shade="teal")
    b.mesh("outfitter", m, far=42, shadow=False)
    b.light(-9.6, F + 2.35, -4.6, WARM, 3.6, 8, far=60, shadow=True)
    b.light(-4.6, F + 2.35, -4.4, WARM, 3.2, 7.5, far=60)
    b.light(-3.0, F + 2.35, -8.6, WARM, 2.4, 6, far=60)
    b.light(-9.9, C - 0.4, ZB + 1.9, "#FFE2BC", 3.0, 5, far=60)
    b.light(-9.0, C - 0.5, ZF - 0.9, "#FFE2BC", 2.4, 4.5, far=80)
    b.point("term_outfitter", -3.0, -6.4, "Suits and armour")


def dummy(m, at, yaw, body, dye):
    """A stuffed shop dummy on a pole, in a coverall and a hard hat, front to +Z."""
    q = Mesh()
    q.lathe("steel_dark", [(0, 0), (0.24, 0), (0.24, 0.015), (0.02, 0.04), (0, 0.04)], seg=18)
    q.rod("steel_dark", (0, 0.02, 0), (0, 0.9, 0), 0.02, seg=8)
    q.merge(S.lite(garment(body, dye, "coverall", 2), 0.035), (0, 1.62, 0.0), ry(180))
    q.lathe("linen", [(0, 1.5), (0.055, 1.5), (0.05, 1.62), (0.08, 1.67), (0.095, 1.76), (0.07, 1.86), (0, 1.89)], (0, 0, 0.03), seg=14, color=0.8, crease=80)
    hard_hat(q, (0, 1.78, 0.03), 0, "#C98A2E" if body == "m" else "#D8D6D0")
    VG.place(q, "boots", (0, 0.04, 0.06))
    m.merge(q, at, ry(yaw))


def add(p):
    b = S.Lot(p, "shops", -48.0, 8.0)
    shell(b)
    front(b)
    t = Mesh()
    b.door("guns", S.plank_door("steel_dark", 1.3, 1.66, 2.4, 0.7, "PUSH"), 3.45, ZF - 0.13, -1.6, use=0.9)
    S.track(t, 1.0, 4.35, F + 2.44, ZF - 0.13)
    b.door("suits", S.plank_door("teal", 0.95, 1.66, 2.4, 1.2, "COME IN", ink="white"), -4.15, ZF - 0.13, 1.6, use=0.9)
    S.track(t, -5.05, -1.7, F + 2.44, ZF - 0.13)
    b.mesh("door_tracks", t)
    gunsmith(b)
    outfitter(b)
    b.room(1, 0.15, X1, ZB, ZF, T)
    b.room(2, -X1, -0.15, ZB, ZF, T)
    b.probe(0.15, X1, ZB, ZF, T, "#7A6A55", 0.45)
    b.probe(-X1, -0.15, ZB, ZF, T, "#8A7A62", 0.5)
    b.view("front", (-7, 1.9, 13), (0, 3.4, -1), 74)
    b.view("guns", (1.2, F + 1.7, -1.9), (7.5, F + 1.3, -8.5), 82)
    b.view("suits", (-3.6, F + 1.7, -2.0), (-9.0, F + 1.1, -9.0), 82)
