"""Pithead: a mine on Hale. The headframe stands over the shaft, a belt lifts the rock to an open screening tower, and spoil runs off the far side.

There is no air outside or below. The canteen and lamp room are the only sealed boxes. The cage runs 24 m down to a short gallery.
"""
import math

import numpy as np

from ..kit.mesh import rx, ry, rz
from ..kit.place import Place
from ..kit import lifts
from ..kits import props_stackhouse as Q
from ..kits.props_stackhouse import Mesh
from ..kits.stackhouse import FRAME, KIT, PAINT, fold, shop_sign
from ..kits.screens import KIT as SCREENS
from ..kits.station import KIT as STATION
from ..kits.station import truss
from ..stackhouse.ground import HALE, around, boxes, deck, door, entry, finish, flight, footing, legs, lock, pad, rails, room

WHERE = {"body": HALE, "lat": 33.709, "lon": -33.584, "heading": 90, "elevation": -930.5, "radius": 50}
SHAFT = (8, 8)
DOWN = -24  # floor of the gallery
PIT = {"x": (2, 25.5), "z": (1.5, 14.5), "depth": 27}  # cut straight down through the land, all of it under the footing
TOWER = (26, 36, 2, 14)
STEEL = "#7D7A74"


def gate(p, name, x, y, z, run):
    """A gate at a landing: it calls its lift, opens when the lift is there and shuts when it leaves."""
    p.moving(name, "door", Mesh().merge(KIT.pieces["sk_gate"]), (x, y + 0.02, z), (run, 0, 0), 0.8, radius=1.6, use_at=(x, y, z - 0.5))


def cheek(m, x, y, z, w=0.36):
    """Fixed bars that fill the gap between a gate and what it closes against."""
    for h in (0.08, 0.7, 1.3):
        m.box("yellow", (w, 0.06, 0.04), (x, y + h, z), bevel=0)
    for e in (-1, 0, 1):
        m.box("yellow", (0.03, 1.33, 0.03), (x + e * (w / 2 - 0.015), y + 0.665, z), bevel=0)
    m.collide((w, 1.35, 0.06), (x, y + 0.68, z))


def headframe(p):
    x, z = SHAFT
    m = Mesh()
    top = 24
    for sx in (-1, 1):
        for sz in (-1, 1):
            m.beam("white", (x + sx * 3.2, 0, z + sz * 3.2), (x + sx * 1.6, top, z + sz * 1.6), 0.4, color=FRAME)
            m.collide((0.6, 4, 0.6), (x + sx * 3.1, 2, z + sz * 3.1))
    for i in range(6):
        y0, y1 = 4 * i, 4 * i + 4
        r0, r1 = 3.2 - 1.6 * y0 / top, 3.2 - 1.6 * y1 / top
        for a in range(4):
            q = ry(90 * a)
            if i:
                m.beam("white", q @ np.array([-r0, y0, r0]) + [x, 0, z], q @ np.array([r0, y0, r0]) + [x, 0, z], 0.2, color=FRAME)
                m.beam("white", q @ np.array([-r0, y0, r0]) + [x, 0, z], q @ np.array([r1, y1, r1]) + [x, 0, z], 0.12, color=FRAME)
    for s in (-1, 1):  # back legs lean towards the winder
        m.beam("white", (x + s * 1.6, top, z - 1.6), (x + s * 3.4, 0, z - 13), 0.45, color=FRAME)
        m.collide((0.8, 3, 1.4), (x + s * 3.3, 1.5, z - 12.4))
    m.box("white", (4.4, 0.3, 6.0), (x, top, z - 0.8), bevel=0, color=FRAME)
    for s in (-1, 1):
        m.box("grating", (0.9, 0.04, 6.0), (x + s * 1.75, top + 0.17, z - 0.8), bevel=0)
    rails(m, (x - 2.15, top + 0.15, z - 3.7), (x - 2.15, top + 0.15, z + 2.1), (x + 2.15, top + 0.15, z + 2.1), (x + 2.15, top + 0.15, z - 3.7))
    r = rz(90)
    lie = np.array([0, 0.754, -0.656])  # where the slanting rope leaves a wheel and meets the drum
    for s in (-0.7, 0.7):  # sheave wheels: a grooved rim, spokes, a hub on two bearings
        o = np.array([x + s, top + 2.66, z - 1.75])
        m.lathe("steel_dark", [(1.62, -0.07), (1.84, -0.09), (1.86, -0.06), (1.75, -0.02), (1.75, 0.02), (1.86, 0.06), (1.84, 0.09), (1.62, 0.07), (1.62, -0.07)], o, r, seg=48, crease=40)
        for k in range(10):
            a = math.pi * k / 5
            m.beam("steel_dark", o, o + [0, 1.64 * math.cos(a), 1.64 * math.sin(a)], 0.09, 0.05)
        m.rod("steel_dark", o - [0.12, 0, 0], o + [0.12, 0, 0], 0.24, seg=26, caps=True)
        m.rod("steel_satin", o - [0.4, 0, 0], o + [0.4, 0, 0], 0.08, seg=18, caps=True)
        for t in (-0.3, 0.3):
            m.box("white", (0.16, 0.26, 0.36), o + [t, 0, 0], bevel=0.02, color=PAINT["mustard"])
            for q in (-1, 1):
                m.beam("white", (x + s + t, top + 0.12, o[2] + q * 0.9), o + [t, -0.1, q * 0.08], 0.14, color=FRAME)
        m.rod("steel_dark", o + [0, 0, 1.75], (x + s, 2.62, z), 0.02, seg=8)
        m.rod("steel_dark", o + 1.76 * lie, np.array([x + s, 5.6, -17]) + 1.2 * lie, 0.02, seg=8)
    m.lathe("lamp_red", [(0.12, 0), (0.12, 0.14), (0.08, 0.2), (0, 0.22)], (x, top + 4.9, z + 1), seg=20)
    m.cyl("steel_dark", 0.14, 0.06, (x, top + 4.85, z + 1), seg=20)
    m.rod("steel_dark", (x, top, z + 1), (x, top + 4.9, z + 1), 0.04, seg=12)
    # low wall round the shaft, open towards the pad
    for w, d, ox, oz in ((5.2, 0.4, 0, 2.4), (0.4, 5.2, 2.4, 0), (0.4, 5.2, -2.4, 0), (1.2, 0.4, -1.8, -2.4), (1.2, 0.4, 1.8, -2.4)):
        m.box("concrete", (w, 0.9, d), (x + ox, 0.45, z + oz), bevel=0.03, solid=True)
    rails(m, (x - 1.4, 0, z - 1.4), (x - 1.4, 0, z + 1.4), (x + 1.4, 0, z + 1.4), (x + 1.4, 0, z - 1.4))
    for s in (-1, 1):
        m.box("yellow", (0.12, 0.02, 2.9), (x + s * 1.36, 0.01, z), bevel=0)
        cheek(m, x + s * 1.03, 0, z - 2.42)
    p.own_mesh("headframe", m)
    gate(p, "door_lift_pit_top", x, 0, z - 2.7, 1.75)


def shaft(p):
    """The shaft, its cage and the gallery at the bottom. The world code cuts PIT out of the land for it."""
    x, z = SHAFT
    m = Mesh()
    for a in range(4):
        r = ry(90 * a)
        m.box("concrete", (2.9, -DOWN - 4.6, 0.15), r @ np.array([0, 0, 1.375]) + [x, (DOWN + 4.6) / 2 - 0.01, z], r, bevel=0, color=0.8)
        m.collide((3.2, -DOWN - 4.6 - 4, 0.3), r @ np.array([0, 0, 1.45]) + [x, (DOWN + 4.6 - 4) / 2, z], r)
    for y in range(-3, DOWN + 5, -3):  # buntons and a lamp at each
        for s in (-1, 1):
            m.box("steel_dark", (0.06, 0.16, 2.6), (x + s * 1.27, y, z), bevel=0)
        m.box("lamp_warm", (0.3, 0.12, 0.03), (x, y + 0.5, z + 1.285), bevel=0)
    for s in (-1, 1):
        m.box("steel", (0.05, -DOWN, 0.08), (x + s * 1.25, DOWN / 2, z), bevel=0)
    # pit bottom: a concrete station, then rock on steel arches
    X0, X1, X2, Z0, Z1, H = 4.8, 11.5, 23.0, 4.4, 11.6, 4.4
    m.box("concrete", (X2 - X0 + 0.4, 0.3, Z1 - Z0 + 0.4), ((X0 + X2) / 2, DOWN - 0.15, (Z0 + Z1) / 2), bevel=0, color=0.7, solid=True)
    for size, at in (((0.4, H, Z1 - Z0), (X0 - 0.2, H / 2, 8)), ((X1 - X0, H, 0.4), ((X0 + X1) / 2, H / 2, Z0 - 0.2)), ((X1 - X0, H, 0.4), ((X0 + X1) / 2, H / 2, Z1 + 0.2))):
        m.box("concrete", size, np.array(at) + [0, DOWN, 0], bevel=0, color=0.75, solid=True)
    for a, b, c, d in around(X0, X1, Z0, Z1, (x - 1.3, x + 1.3, z - 1.3, z + 1.3)):
        m.box("concrete", (b - a, 0.3, d - c), ((a + b) / 2, DOWN + H + 0.15, (c + d) / 2), bevel=0, color=0.7, solid=True)
    g = np.random.default_rng(8)
    n, k = 26, 20
    lump = g.random((n + 1, k + 1))
    lump = (lump + np.roll(lump, 1, 0) + np.roll(lump, 1, 1)) / 3

    def tunnel(u, v):
        i, j = round(u * n), round(v * k)
        t = math.pi * v
        out = 1 + 0.16 * (lump[i, j] - 0.5) * (0 < i)
        c, s = math.cos(t), math.sin(t)
        return (X1 + (X2 - X1) * u, DOWN + H * min(1, 1.25 * s ** 0.7) * out - 0.05, 8 - 3.6 * math.copysign(abs(c) ** 0.45, c) * out)

    m.sheet("concrete", tunnel, n, k, color="#7E7C80", both=True)

    def face(u, v):
        p0 = np.array(tunnel(1, v))
        q = p0 + (np.array([X2, DOWN - 0.05, 8]) - p0) * u
        return q + [0.5 * lump[round(u * 5) + 3, round(v * k)] * (u > 0) * (u < 1), 0, 0]

    m.sheet("concrete", face, 5, k, color="#8C8684", both=True)
    for s in (-1, 1):
        m.collide((X2 - X1, H, 0.6), ((X1 + X2) / 2, DOWN + H / 2, 8 + s * 3.75))
    m.collide((0.6, H, 8), (X2 + 0.1, DOWN + H / 2, 8)).collide((X2 - X1, 0.4, 8), ((X1 + X2) / 2, DOWN + H + 0.3, 8))
    for i in range(5):
        a = X1 + 0.15 + 2.3 * i
        m.tube("rust", [(a, DOWN + 4.1 * min(1, 1.25 * math.sin(math.pi * v) ** 0.7), 8 - 3.32 * math.copysign(abs(math.cos(math.pi * v)) ** 0.45, math.cos(math.pi * v)))
                        for v in np.linspace(0.001, 0.999, 19)], 0.09, 6)
        m.box("lamp_warm", (0.5, 0.06, 0.12), (a, DOWN + 3.99, 8), bevel=0)
        if i % 2 == 0:
            p.light((a + 0.5, DOWN + 3.3, 8), "#FFD9A8", 3.2, 9, far=60)
    p.light((x - 1.9, DOWN + 3.6, 8), "#FFE7C8", 2.6, 8, far=60)
    for d in (7.6, 8.4):
        track(m, 10.0, 22.4, DOWN + 0.02, d)
    for i in range(12):
        m.box("timber_dark", (0.25, 0.05, 1.6), (10.4 + i, DOWN + 0.025, 8), bevel=0)
    for v in range(9):  # seam of ore across the face
        k = Mesh()
        Q.rubble(k, (0, 0, 0), (0.24, 0.42), 0.3, 30 + v, "#9FC0CF", 9, "skin_fruit")
        m.merge(k, (X2 + 0.32, DOWN + 0.9 + 0.17 * v, 5.4 + 0.65 * v), rx(14) @ rz(90))
    # drill on tracks
    k = Mesh()
    Q.rock_drill(k)
    m.merge(k, (19.4, DOWN, 9.9))
    m.collide((2.5, 1.6, 1.6), (19.4, DOWN + 0.8, 9.9)).collide((1.9, 0.8, 0.5), (21.4, DOWN + 1.1, 10.15))
    m.tube("rubber", [(18.1, DOWN + 0.5, 10.1), (17.6, DOWN + 0.05, 10.4), (16.0, DOWN + 0.03, 10.7), (14.5, DOWN + 0.03, 10.5), (13.0, DOWN + 0.03, 10.9), (12.4, DOWN + 0.05, 11.2), (12.3, DOWN + 0.5, 11.42)], 0.035, 10)
    m.box("steel_satin", (0.5, 0.7, 0.2), (12.3, DOWN + 0.85, 11.5), bevel=0.02)
    m.box("yellow", (0.3, 0.2, 0.004), (12.3, DOWN + 0.98, 11.398), bevel=0)
    m.text("black", "415 V", 0.08, (12.3, DOWN + 0.95, 11.395), ry(180), depth=0.001)
    Q.rubble(m, (22.6, DOWN - 0.02, 6.6), (0.9, 1.5), 0.7, 4, "#8C8684", 34)
    m.collide((1.0, 0.6, 2.2), (22.7, DOWN + 0.3, 6.6))
    Q.rubble(m, (22.8, DOWN - 0.02, 9.7), (0.6, 1.2), 0.4, 5, "#9FB4BE", 24)
    for i, tx in enumerate((13.6, 15.75)):
        k = Mesh()
        Q.ore_tub(k, seed=i, full=i == 0)
        m.merge(k, (tx, DOWN + 0.12, 8))
        m.collide((1.9, 1.3, 1.2), (tx, DOWN + 0.65, 8))
    m.text("black", "LEVEL 1   24 M", 0.4, (X0 + 0.005, DOWN + 2.5, 8), ry(90), depth=0.01, track=0.05)
    rails(m, (x - 1.4, DOWN, z - 1.4), (x - 1.4, DOWN, z + 1.4), (x + 1.4, DOWN, z + 1.4), (x + 1.4, DOWN, z - 1.4))
    for s in (-1, 1):
        cheek(m, x + s * 1.11, DOWN, z - 1.42, 0.52)
    p.own_mesh("shaft", m)
    gate(p, "door_lift_pit", x, DOWN, z - 1.52, -1.75)
    p.put("pr_terminal_drill", (17.0, DOWN, 5.6), 0)
    p.point("term_face", "terminal", (17.0, DOWN, 6.6), 1.5, 0, "Drill controls")
    p.put("pr_crate_orange", (5.6, DOWN, 5.2), 0).put("pr_crate_teal", (5.6, DOWN + 1.25, 5.2), 6)
    c = Mesh()
    c.box("wall_panel_dark", (2.56, 0.16, 2.56), (0, -0.08, 0), bevel=0)
    c.box("yellow", (2.4, 0.12, 2.4), (0, 2.6, 0), bevel=0.02)
    for sx in (-1.14, 1.14):
        for sz in (-1.14, 1.14):
            c.rod("yellow", (sx, 0, sz), (sx, 2.6, sz), 0.04)
        for i in range(9):
            c.rod("steel", (sx, 0, -1.1 + 0.275 * i), (sx, 2.55, -1.1 + 0.275 * i), 0.014, seg=5)
    c.box("lamp_warm", (0.5, 0.03, 0.2), (0, 2.52, 0), bevel=0)
    c.collide((2.56, 0.16, 2.56), (0, -0.08, 0))
    for s in (-0.7, 0.7):  # the ropes ride with the cage; the still pair above lies in the same line
        c.rod("steel_dark", (s, 2.75, 0), (s, 26.6, 0), 0.02, seg=8)
        c.rod("steel_satin", (s, 2.64, 0), (s, 2.95, 0), 0.045, seg=14, caps=True)
        c.box("steel_dark", (0.22, 0.06, 0.4), (s, 2.68, 0), bevel=0.01)
    c.box("steel_dark", (2.4, 0.12, 0.14), (0, 2.6, 0), bevel=0.01)
    for sx in (-1, 1):
        c.collide((0.06, 2.6, 2.4), (sx * 1.17, 1.3, 0))
        for y in (0.08, 1.0):
            c.box("yellow", (0.03, 0.12 if y < 0.5 else 0.05, 2.28), (sx * 1.14, y, 0), bevel=0)
    p.moving("lift_cage", "lift", fold(c), (x, 0.04, z), (0, DOWN - 0.02, 0), 12.0, radius=1.6, use_at=(x, 0, z - 0.6))
    lifts.stops(p, "lift_cage", "Surface", "Level 1")
    lifts.panel(p, "lift_cage", c, (1.08, 1.25, -0.5), -90)
    lifts.call(p, "lift_cage", 0, (x + 1.5, 0, z - 2.95), 180)
    lifts.call(p, "lift_cage", 1, (x + 1.6, DOWN, z - 1.8), 180)
    lifts.screen(p, "pit_front", (x - 1.3, z - 1.38), (x + 1.3, z - 1.38), DOWN + 2.3, DOWN + 4.55)
    lifts.screen(p, "pit_back", (x - 1.3, z + 1.34), (x + 1.3, z + 1.34), DOWN + 1.1, DOWN + 4.55)


def belt(p, name, a, b, w=1.6, legs_at=(), deep=1.2):
    """Covered belt on a girder from a to b."""
    a, b = np.array(a, float), np.array(b, float)
    d = b - a
    L = np.linalg.norm(d)
    t = Mesh()
    truss(t, L, deep, "white", width=w)
    ex = d / L
    ez = np.cross(ex, [0, 1, 0]) / np.linalg.norm(np.cross(ex, [0, 1, 0]))
    q = np.column_stack([ex, np.cross(ez, ex), ez])
    t.shade(lambda v: np.tile(np.array([0.33, 0.29, 0.26]), (len(v), 1)))
    m = Mesh()
    m.merge(t, (a + b) / 2, q)
    P = lambda u, y, v: a + ex * u + q @ np.array([0, y, v], float)
    rock = Mesh()
    Q.rubble(rock, (0, -0.03, 0), (1.05, w * 0.27), 0.2, 3, "#8E8E96", 16)
    n = int(L / 2)
    for i in range(n):
        m.merge(rock, P(L * (i + 0.5) / n, 0.13, 0), q @ ry(180 * (i % 2)))
    if d[1] > 0:
        for i in range(int(L / 0.8)):  # cleats, so the rock does not roll back
            m.box("rubber", (0.025, 0.07, w * 0.62), P(0.5 + 0.8 * i, 0.16, 0), q, bevel=0)
    for y in (0.12, -0.28):  # the belt runs up over the head pulley and back underneath
        m.box("rubber", (L, 0.025, w * 0.7), P(L / 2, y, 0), q, bevel=0)
    for u in (0, L):
        m.rod("rubber", P(u, -0.08, -w * 0.35), P(u, -0.08, w * 0.35), 0.2125, seg=28, caps=True)
        m.rod("steel_satin", P(u, -0.08, -w / 2), P(u, -0.08, w / 2), 0.045, seg=14, caps=True)
        for s in (-1, 1):
            m.box("white", (0.5, 0.5, 0.04), P(u, -0.08, s * (w / 2 - 0.02)), q, bevel=0.01, color=PAINT["mustard"])
    for i in range(int(L / 1.2)):
        m.rod("steel_satin", P(0.7 + 1.2 * i, 0.06, -w / 2), P(0.7 + 1.2 * i, 0.06, w / 2), 0.045, seg=10)
    m.box("white", (0.7, 0.5, 0.4), P(L - 0.1, -0.05, w / 2 + 0.24), q, bevel=0.03, color=PAINT["green"])  # drive
    for s in (-1, 1):
        m.box("white", (L, 0.4, 0.04), P(L / 2, 0.2, s * w / 2), q, bevel=0, color=PAINT["mustard"])
    for t in legs_at:
        c = P(L * t, -deep / 2, 0)
        for s in (-1, 1):
            f = np.array([c[0], 0, c[2]]) + ez * s * (w / 2 + 0.08 * c[1])
            m.beam("white", f, c + ez * s * w / 2, 0.22, color=FRAME)
            m.box("steel_dark", (0.5, 0.05, 0.5), f + [0, 0.025, 0], bevel=0.005)
            m.collide((0.3, 2.4, 0.3), f + [0, 1.2, 0])
        for k in (0.3, 0.62):
            y = c[1] * k
            for s in (-1, 1):
                h0, h1 = ez * s * (w / 2 + 0.08 * (c[1] - y)), ez * -s * (w / 2 + 0.08 * (c[1] - y - c[1] * 0.3))
                m.beam("white", [c[0], y, c[2]] + h0, [c[0], y + c[1] * 0.3, c[2]] + h1, 0.08, color=FRAME)
    p.own_mesh(name, m)


def track(m, x0, x1, y, z):
    """One rail along x: foot, web and head, 0.1 m high, with a stop at each end."""
    L, c = x1 - x0, (x0 + x1) / 2
    m.box("steel_dark", (L, 0.014, 0.1), (c, y + 0.007, z), bevel=0)
    m.box("steel_dark", (L, 0.07, 0.02), (c, y + 0.045, z), bevel=0)
    m.box("steel_satin", (L, 0.026, 0.055), (c, y + 0.087, z), bevel=0.006)
    for x, s in ((x0, 1), (x1, -1)):
        m.prism("yellow", [(0, 0), (s * 0.3, 0), (0, 0.4)], 0.1, (x, y + 0.1, z - 0.05), np.array([[1, 0, 0], [0, 0, 1], [0, 1, 0]], float))


def feed(m, at, r=1.0, h=1.3, foot=0.0, seed=0, color="grey"):
    """Square steel hopper on four posts, its mouth down at `at`, full of rock."""
    x, y, z = at
    k = r * 0.7071
    m.lathe("white", [(0.36, y), (0.36, y + 0.15), (r, y + h * 0.75), (r, y + h), (r - 0.05, y + h), (r - 0.05, y + h * 0.75), (0.31, y + 0.15), (0.31, y)], (x, 0, z), ry(45), seg=4, color=PAINT[color], crease=10)
    for v in (0.75, 0.97):
        for a in range(4):
            q = ry(90 * a)
            m.box("white", (2 * k + 0.1, 0.07, 0.06), np.array([x, y + h * v, z]) + q @ np.array([0, 0, k + 0.02]), q, bevel=0.006, color=FRAME)
    Q.rubble(m, (x, y + h * 0.72, z), k * 0.96, h * 0.5, seed, n=22)
    for sx in (-1, 1):
        for sz in (-1, 1):
            m.box("white", (0.12, y + h * 0.8 - foot, 0.12), (x + sx * (k + 0.05), (foot + y + h * 0.8) / 2, z + sz * (k + 0.05)), bevel=0.01, color=FRAME)
            m.box("steel_dark", (0.28, 0.03, 0.28), (x + sx * (k + 0.05), foot + 0.015, z + sz * (k + 0.05)), bevel=0.004)


def screen(m, x, y, z, color, seed):
    """Shaking screen 4 m long, running down towards +x: an open tray on springs with a mesh floor, a cross shaft and its motor."""
    q = rz(-14)
    P = lambda *v: np.array([x, y + 1.3, z]) + q @ np.array(v, float)
    c = PAINT[color]
    for s in (-1, 1):
        m.box("white", (4.0, 0.7, 0.05), P(0, 0, s * 1.175), q, bevel=0.008, color=c)
        m.box("white", (4.06, 0.06, 0.12), P(0, 0.35, s * 1.175), q, bevel=0.01, color=c)
        for u in (-1.5, -0.5, 0.5, 1.5):
            m.box("white", (0.06, 0.62, 0.07), P(u, 0, s * 1.23), q, bevel=0.006, color=c)
        for u in (-1.4, 1.2):  # springs on stools
            t = P(u, -0.12, s * 1.3)
            m.box("white", (0.3, 0.05, 0.22), t, bevel=0.006, color=c)
            a = np.linspace(0, 2 * math.pi * 5, 70)
            m.tube("steel_satin", np.column_stack([t[0] + 0.075 * np.cos(a), t[1] - 0.03 - 0.26 * a / a[-1], t[2] + 0.075 * np.sin(a)]), 0.013, 7)
            m.box("steel_dark", (0.24, t[1] - 0.29 - y, 0.2), (t[0], (y + t[1] - 0.29) / 2, t[2]), bevel=0.01)
            m.box("steel_dark", (0.34, 0.03, 0.3), (t[0], y + 0.015, t[2]), bevel=0.004)
    m.box("white", (0.05, 0.7, 2.3), P(-1.975, 0, 0), q, bevel=0.008, color=c)
    m.box("white", (4.0, 0.04, 2.3), P(0, -0.32, 0), q, bevel=0, color=c)
    m.box("grating", (3.95, 0.03, 2.28), P(0, 0.02, 0), q, bevel=0)
    for u in (-1.3, 0, 1.3):
        m.rod("steel_dark", P(u, -0.04, -1.15), P(u, -0.04, 1.15), 0.04, seg=12)
    for i, (u, v) in enumerate(((-1.3, -0.4), (-0.7, 0.5), (0.1, -0.2), (0.9, 0.5), (1.4, -0.5))):
        k = Mesh()
        Q.rubble(k, (0, 0, 0), (0.55, 0.42), 0.16, seed + i, n=14)
        m.merge(k, P(u, 0.03, v), q)
    m.rod("steel_dark", P(0.1, 0.52, -1.25), P(0.1, 0.52, 1.25), 0.09, seg=20, caps=True)
    for s in (-1, 1):
        m.box("white", (0.4, 0.34, 0.1), P(0.1, 0.5, s * 1.175), q, bevel=0.02, color=PAINT["mustard"])
    m.rod("white", P(-0.45, 0.62, 0.7), P(-0.45, 0.62, 1.2), 0.16, seg=26, caps=True, color=PAINT["grey"])
    m.box("steel_dark", (0.4, 0.12, 0.55), P(-0.45, 0.42, 0.95), q, bevel=0.01)
    m.box("yellow", (0.9, 0.42, 0.08), P(-0.17, 0.57, 1.3), q, bevel=0.03)  # guard over the drive
    # what does not fall through goes down a chute in the floor
    e = P(2.0, -0.1, 0)
    m.beam("white", e + [0.12, 0.1, 0], (e[0] + 0.3, y, z), 0.5, 1.5, color=PAINT["grey"])
    m.box("steel_dark", (0.75, 0.08, 1.7), (e[0] + 0.3, y + 0.04, z), bevel=0.01)
    m.collide((4.6, 2.2, 2.7), (x + 0.1, y + 1.1, z))


def tower(p):
    x0, x1, z0, z1 = TOWER
    m = Mesh()
    for y in (4, 8, 12):
        deck(m, x0, x1, z0, z1, y, edge=STEEL)
        deck(m, x0 - 1.9, x0, z0 + 2.0, z0 + 4.75, y, edge=STEEL)  # stair heads
        rails(m, (x0 - 1.85, y, z0 + 4.75), (x0 - 1.85, y, z0 + 2.05), (x0, y, z0 + 2.05), (x0, y, z0 + 0.05), (x1 - 0.05, y, z0 + 0.05),
              (x1 - 0.05, y, z1 - 0.05), *(((x1 - 3, y, z1 - 0.05),) if y == 12 else ((x0 + 0.05, y, z1 - 0.05),)))
        if y == 12:
            rails(m, (x0 + 5, y, z1 - 0.05), (x0 + 0.05, y, z1 - 0.05), (x0 + 0.05, y, 12.15))
            rails(m, (x0 + 0.05, y, 10.25), (x0 + 0.05, y, z0 + 4.75))
            m.collide((2.6, 2.6, 1.9), (x0 + 1.25, y + 1.3, 11.2))  # the belt comes through here
        else:
            deck(m, x0 - 1.9, x0, z0 + 9.95, z1, y, edge=STEEL)  # stair feet
            rails(m, (x0, y, z1 - 0.05), (x0 - 1.85, y, z1 - 0.05), (x0 - 1.85, y, z0 + 10))
            rails(m, (x0 + 0.05, y, z0 + 4.75), (x0 + 0.05, y, z0 + 10))
    for x in (x0 + 0.15, (x0 + x1) / 2, x1 - 0.15):
        for z in (z0 + 0.15, (z0 + z1) / 2, z1 - 0.15):
            m.box("white", (0.324, 17, 0.324), (x, 8.5, z), bevel=0, color=FRAME)
            m.collide((0.3, 17, 0.3), (x, 8.5, z))
    legs(m, [(x0 - 1.8, z0 + 2.1), (x0 - 1.8, z0 + 4.65), (x0 - 1.8, z0 + 10.1), (x0 - 1.8, z1 - 0.15)], 7.8)
    m.box("white", (x1 - x0 + 1.5, 0.15, z1 - z0 + 1), ((x0 + x1) / 2, 17.3, (z0 + z1) / 2), rz(5), bevel=0, color=PAINT["brown"])
    for y in (0, 8):  # wind braces. The upper one on the lift's side leans the other way, clear of the landing
        for s in (z0 + 0.15, z1 - 0.15):
            u, v = (x1, x0) if y and s > z0 + 1 else (x0, x1)
            m.rod("steel_dark", (u, y, s), (v, y + 8, s), 0.05)
    # hopper on top, sloped screens on the two middle floors, bins below
    cx, cz = (x0 + x1) / 2 + 2.4, (z0 + z1) / 2
    m.lathe("white", [(0.5, 10.4), (0.5, 12.2), (1.9, 14.4), (1.9, 15.2), (1.83, 15.2), (1.83, 14.4), (0.42, 12.2), (0.42, 10.4)], (cx, 0, cz), ry(45), seg=4, color=PAINT["mustard"], crease=10)
    for y, k in ((15.12, 1.36), (14.4, 1.36), (13.3, 0.88)):
        for a in range(4):
            m.box("white", (2 * k + 0.08, 0.1, 0.08), np.array([cx, y, cz]) + ry(90 * a) @ np.array([0, 0, k]), ry(90 * a), bevel=0.008, color=PAINT["brown"])
    for sx in (-1, 1):
        for sz in (-1, 1):
            m.box("white", (0.14, 2.45, 0.14), (cx + sx * 1.4, 13.2, cz + sz * 1.4), bevel=0.01, color=PAINT["brown"])
            m.box("steel_dark", (0.34, 0.03, 0.34), (cx + sx * 1.4, 12.015, cz + sz * 1.4), bevel=0.004)
    Q.rubble(m, (cx, 14.75, cz), 1.28, 0.7, 6, n=34)
    m.collide((2.9, 3.2, 2.9), (cx, 13.6, cz))
    a, b = np.array([29.85, 16.25, 10.95]), np.array([32.75, 15.3, 8.75])  # shaking feeder from the belt's head to the hopper
    q = ry(math.degrees(math.atan2(a[2] - b[2], b[0] - a[0]))) @ rz(-math.degrees(math.asin((a[1] - b[1]) / np.linalg.norm(b - a))))
    L = np.linalg.norm(b - a)
    m.box("white", (L, 0.05, 1.3), (a + b) / 2, q, bevel=0, color=PAINT["grey"])
    for s in (-1, 1):
        m.box("white", (L, 0.45, 0.05), (a + b) / 2 + q @ np.array([0, 0.2, s * 0.65]), q, bevel=0.006, color=PAINT["grey"])
        for u in (-1.1, 0.95):
            e = (a + b) / 2 + q @ np.array([u, 0.3, s * 0.72])
            m.rod("steel_dark", e, (e[0], 17.24 + 0.0875 * (e[0] - (x0 + x1) / 2), e[2]), 0.02, seg=8)
    Q.rubble(m, (a + b) / 2 + q @ np.array([0, 0.02, 0]), (1.2, 0.55), 0.22, 8, n=26)
    screen(m, cx - 0.2, 8, cz, "green", 40)
    screen(m, cx - 0.2, 4, cz, "navy", 50)
    for i, z in enumerate((4, 8, 12)):
        X = x1 - 2.6
        m.lathe("white", [(1.9, 3.74), (1.9, 2.4), (0.5, 1.35), (0.5, 1.15), (0.44, 1.15), (0.44, 1.35), (1.84, 2.4)], (X, 0, z), ry(45), seg=4, color=PAINT["grey"], crease=10)
        for y in (2.42, 3.1):
            for a in range(4):
                m.box("white", (2.8, 0.1, 0.08), np.array([X, y, z]) + ry(90 * a) @ np.array([0, 0, 1.36]), ry(90 * a), bevel=0.008, color=FRAME)
        for s in (-1, 1):
            m.box("steel_dark", (1.1, 0.05, 0.05), (X - 0.1, 1.2, z + s * 0.38), bevel=0)
        m.box("steel_satin", (0.8, 0.03, 0.7), (X - 0.5, 1.2, z), bevel=0.004)  # slide gate, half drawn
        m.rod("steel_satin", (X - 0.88, 1.2, z), (X - 1.2, 1.2, z), 0.03, seg=12)
        Q.handle(m, (X - 1.2, 1.2, z), 0.24, ry(-90) @ rz(90), out=0.03, r=0.012)
        m.collide((2.7, 2, 2.7), (X, 2.75, z))
        # the skip it fills
        c = PAINT[("navy", "brown", "mustard")[i]]
        for s in (-1, 1):
            m.box("white", (1.7, 0.72, 0.05), (X, 0.52, z + s * 0.825), bevel=0.008, color=c)
            m.box("white", (0.05, 0.72, 1.7), (X + s * 0.825, 0.52, z), bevel=0.008, color=c)
            m.box("white", (1.8, 0.07, 0.1), (X, 0.88, z + s * 0.85), bevel=0.01, color=c)
            m.box("white", (0.1, 0.07, 1.8), (X + s * 0.85, 0.88, z), bevel=0.01, color=c)
            m.box("steel_dark", (0.2, 0.16, 1.7), (X + s * 0.5, 0.08, z), bevel=0.01)
            for t in (-0.5, 0, 0.5):
                m.box("white", (0.06, 0.66, 0.05), (X + t, 0.52, z + s * 0.87), bevel=0.006, color=c)
                m.box("white", (0.05, 0.66, 0.06), (X + s * 0.87, 0.52, z + t), bevel=0.006, color=c)
        m.box("white", (1.62, 0.04, 1.62), (X, 0.2, z), bevel=0, color=c)
        Q.rubble(m, (X, 0.66, z), 0.79, 0.36, 60 + i, ["#8E8E96", "#6F7A86", "#A98A62"][i], 30)
        m.collide((1.9, 0.95, 1.9), (X, 0.47, z))
    p.own_mesh("tower", m)
    for i in range(3):
        flight(p, x0 - 0.95, z0 + 10, 0, 4 * i)
    for y in (3.7, 7.7, 11.7, 16.86):
        for z in (z0 + 3, z1 - 3):
            p.put("sk_tube_lamp", (x0 + 2.5, y, z), 90)
        p.light((x0 + 2.5, y - 0.4, cz), "#EEF1F5", 2.2, 9, far=90)
    # cage lift on the far corner, for loads and tired legs
    g = Mesh()
    g.box("wall_panel_dark", (2.0, 0.16, 2.0), (0, -0.08, 0), bevel=0)
    for s in (-1, 1):
        for y in (0.55, 1.1):
            g.rod("yellow", (s * 0.95, y, -0.95), (s * 0.95, y, 0.95), 0.025)
        for z in (-0.95, 0.95):
            g.rod("yellow", (s * 0.95, 0, z), (s * 0.95, 1.1, z), 0.025)
    g.collide((2.0, 0.16, 2.0), (0, -0.08, 0))
    for s in (-1, 1):
        g.collide((0.06, 1.1, 2.0), (s * 0.97, 0.6, 0))
    for y in (0.55, 1.1):
        g.rod("yellow", (-0.95, y, 0.95), (0.95, y, 0.95), 0.025)
    g.collide((2.0, 1.1, 0.06), (0, 0.6, 0.97))
    lx, lz = x0 + 6, z1 + 1.1
    p.moving("lift_tower", "lift", fold(g), (lx, 0.12, lz), (0, 11.88, 0), 9.0, radius=1.6, use_at=(lx, 0, lz - 1.5))
    lifts.stops(p, "lift_tower", "Ground", "Belts")
    lifts.panel(p, "lift_tower", g, (0.88, 1.1, 0), -90)
    lifts.call(p, "lift_tower", 0, (lx - 1.8, 0, lz - 1.6), 180)
    lifts.call(p, "lift_tower", 1, (lx + 1.4, 12, lz - 1.7), 180)
    lifts.gate(p, "door_lift_tower_low", (lx, 0, lz - 1.2), 2.1, 180)
    lifts.screen(p, "tower_screen", (lx - 1.05, lz - 1.1), (lx + 1.05, lz - 1.1), 2.3, 11.8)
    m = Mesh()
    for s in (-1, 1):
        m.box("white", (0.16, 16.5, 0.16), (lx + s * 1.15, 8.25, lz), bevel=0, color=PAINT["mustard"])
        m.collide((0.16, 16.5, 0.16), (lx + s * 1.15, 8.25, lz))
    m.box("white", (2.6, 0.3, 0.4), (lx, 16.5, lz), bevel=0, color=PAINT["mustard"])
    for s in (-1, 1):
        m.box("steel_dark", (0.5, 0.05, 0.5), (lx + s * 1.15, 0.025, lz), bevel=0.005)
    m.rod("steel_dark", (lx - 0.25, 16.0, lz), (lx + 0.25, 16.0, lz), 0.22, seg=26, caps=True)
    m.box("white", (0.9, 0.5, 0.5), (lx, 16.85, lz), bevel=0.03, color=PAINT["green"])
    rails(m, (lx - 1.14, 0, lz - 1.05), (lx - 1.14, 0, lz + 1.14), (lx + 1.14, 0, lz + 1.14), (lx + 1.14, 0, lz - 1.05))  # nobody under it
    rails(m, (lx - 1.14, 12, lz - 1.05), (lx - 1.14, 12, lz + 1.14), (lx + 1.14, 12, lz + 1.14), (lx + 1.14, 12, lz - 1.05))
    m.box("yellow", (0.05, 1.33, 0.05), (lx + 0.97, 12.665, lz - 1.36), bevel=0)
    for h in (0.7, 1.3):
        m.box("yellow", (0.04, 0.05, 0.28), (lx + 0.97, 12 + h, lz - 1.25), bevel=0)
    m.collide((0.06, 1.35, 0.28), (lx + 0.97, 12.68, lz - 1.25))
    p.own_mesh("lift_mast", m)
    gate(p, "door_lift_belts", lx, 12, lz - 1.48, 1.75)
    p.put("pr_terminal_belts", (x0 + 1.2, 12, z0 + 1), 0)
    p.point("term_belts", "terminal", (x0 + 1.2, 12, z0 + 1.9), 1.5, 0, "Belt controls")


def sealed(p):
    """Canteen, bunks and the lamp room, in one sealed row behind an airlock."""
    s = room(p, "canteen", 6, -17, 12, 8, "red", [("-x", *entry(-1.15, 1.8, 2.4)), ("+x", *entry(0, 1.8, 2.4)), ("-z", -4.5, 4.5, 1.0, 2.5, "glass"),
                                                    ("+z", -1.2, 3.8, 1.0, 2.4, "glass")], floor="terrazzo", lining="tile_white")
    lock(p, "lock", -2, -17, -90)
    s.put("sk_noodle_bar", 1.6, 2.4, 180).put("sk_vending", 5.0, 3.8, 180)
    for x in (-3.4, -0.4, 2.6):
        s.put("sk_table", x, -2.4).put("sk_stool", x - 0.75, -2.4).put("sk_stool", x + 0.75, -2.4)
    s.put("sk_jobboard", -2.8, 3.8, 180, 0.95)
    s.use("term_food", "terminal", 1.6, 0.7, 1.5, yaw=180, label="Canteen").use("term_jobs", "terminal", -2.8, 2.7, 1.5, yaw=180, label="Shift board")
    s = room(p, "lamps", 16, -17, 8, 8, "mustard", [("-x", *entry(0, 1.8, 2.4)), ("+z", -2.6, 2.6, 1.2, 2.4, "glass"), ("+x", *entry(-2))],
             floor="concrete", lamp="cool")
    door(p, "door_lamps", 12, -17, -90)
    m = Mesh()  # rack of cap lamps on charge
    m.box("wall_panel_dark", (4.5, 2.0, 0.03), (17, 1.2, -20.785), bevel=0)
    for i in range(5):
        m.box("steel_dark", (0.04, 2.2, 0.16), (14.76 + 1.12 * i, 1.1, -20.72), bevel=0.004)
    m.box("steel_dark", (4.6, 0.05, 0.2), (17, 2.22, -20.7), bevel=0.004)
    m.text("paint_white", "CAP LAMPS   ONE EACH", 0.084, (17, 2.3, -20.77), depth=0.004)
    for j in range(4):
        m.box("steel_dark", (4.48, 0.03, 0.15), (17, 0.32 + 0.47 * j, -20.725), bevel=0)
        for i in range(16):
            n = i + 16 * j
            if n % 11 == 10:
                continue  # out with somebody
            k = Mesh()
            Q.cap_lamp(k, lit="lamp_amber" if n % 7 == 5 else "lamp_green", bay=n + 1)
            m.merge(k, (14.90 + 0.28 * i, 0.335 + 0.47 * j, -20.77))
    m.collide((4.6, 2.0, 0.4), (17, 1.2, -20.6))
    p.own_mesh("lamp_rack", m)
    s.put("pr_workbench", 3.4, 0.8, -90).put("pr_locker", -3.18, 3.51, 180).put("pr_locker", 3.18, 3.51, 180).put("sk_counter", -1, -1.4, 0)
    s.use("term_repair", "terminal", 2.2, 0.8, 1.5, yaw=-90, label="Tool repairs").use("term_shop", "terminal", -1, -0.4, 1.4, label="Mine store")
    q = room(p, "bunks", 24, -19, 8, 4, "green", [("-x", *entry(0))], lining="timber_pale")
    p.own_mesh("bunk_sign", Mesh().text("black", "QUIET", 0.2, (19.7995, 2.35, -19), ry(-90), depth=0.006))
    door(p, "door_bunks", 20, -19, -90, style="room", color=PAINT["green"])
    q.put("sk_bunk", -1.2, -1.8).put("sk_bunk", 1.4, -1.8).put("sk_bunk", 2.7, 1.8, 180).put("sk_table", 0.2, 1.1)
    q.use("bed_1", "bed", -1.2, -0.5, 1.3, label="Bunk")


def winder(p):
    """Open shed with the winding drum. The ropes run from here over the headframe."""
    x, z = SHAFT[0], -17
    d = Mesh()
    r = rz(90)
    # the drum sits on the canteen roof, where the ropes clear the yard
    d.box("white_panel", (7.4, 0.16, 5), (x + 0.6, 3.68, z), bevel=0.01)
    for s in (-1, 1):
        d.box("steel_dark", (7.2, 0.16, 0.24), (x + 0.6, 3.84, z + s * 1.2), bevel=0.01)
        X = x + s * 1.6
        d.prism("white", [(-1.3, 3.9), (1.3, 3.9), (0.35, 5.45), (-0.35, 5.45)], 0.14, (X - 0.07, 0, z), Q.UPX, color=FRAME)
        d.box("white", (0.3, 0.34, 0.66), (X, 5.6, z), bevel=0.04, color=PAINT["mustard"])
        d.lathe("white", [(0.2, -0.05), (1.62, -0.05), (1.7, -0.07), (1.7, 0.07), (1.62, 0.05), (0.2, 0.05)], (x + s * 1.25, 5.6, z), r, seg=48, color=PAINT["mustard"], crease=30)
        for k in range(8):
            a = math.pi * k / 4
            u = np.array([0, math.cos(a), math.sin(a)])
            d.beam("white", np.array([x + s * 1.33, 5.6, z]) + 0.25 * u, np.array([x + s * 1.33, 5.6, z]) + 1.6 * u, 0.1, 0.06, color=PAINT["mustard"])
    d.lathe("steel_dark", [(1.15, -1.2)] + [(1.15 + 0.05 * (i % 2), -1.2 + 0.04 * i) for i in range(61)] + [(1.15, 1.2)], (x, 5.6, z), r, seg=40, crease=20)
    d.rod("steel", (x - 2.0, 5.6, z), (x + 2.6, 5.6, z), 0.14, seg=22, caps=True)
    d.box("white", (0.9, 2.0, 1.5), (x + 2.7, 4.9, z), bevel=0.05, color=PAINT["green"])  # gearbox
    d.rod("white", (x + 3.15, 4.7, z), (x + 4.25, 4.7, z), 0.42, seg=32, caps=True, color=PAINT["grey"])
    for k in range(9):
        d.rod("white", (x + 3.3 + 0.1 * k, 4.7, z), (x + 3.33 + 0.1 * k, 4.7, z), 0.46, seg=32, caps=True, color=PAINT["grey"])
    d.box("steel_dark", (0.8, 0.4, 0.8), (x + 3.7, 4.1, z), bevel=0.01)
    d.box("steel_satin", (0.5, 0.9, 0.25), (x - 2.6, 4.2, z - 0.4), bevel=0.02)
    p.own_mesh("winder", d)


def build():
    p = Place("stack_pithead", [KIT, STATION, SCREENS])
    footing(p, HALE, -42, 40, -25, 25, seed=9, hole=(SHAFT[0] - 1.3, SHAFT[0] + 1.3, SHAFT[1] - 1.3, SHAFT[1] + 1.3))
    s = pad(p, -25, 0, "PIT", fuel=(1, 0.36))
    s.spawn("arrive_n", 18, -8, 90)
    headframe(p)
    shaft(p)
    belt(p, "belt_up", (12.7, 2.2, 11.2), (29.9, 16.2, 11.2), legs_at=(0.3, 0.6), deep=0.9)
    belt(p, "belt_spoil", (34, 11.0, 13), (39, 7.0, 24.4), 1.2, legs_at=(0.42, 0.84))
    tower(p)
    winder(p)
    sealed(p)
    m = Mesh()
    g = np.random.default_rng(12)

    def heap(u, v):
        a = 2 * math.pi * u
        r = 11 * v * (1 + 0.09 * math.sin(3 * a) + 0.05 * math.sin(7 * a + 1))
        return (39 + r * math.cos(a), -4.4 + 9.2 * (1.08 - math.hypot(v, 0.28)) + 0.12 * math.sin(9 * a + 11 * v), 27 + r * math.sin(a))

    m.sheet("concrete", heap, 48, 12, color="#A5A2A6", both=True)
    for k in range(24):  # its flanks can be climbed on, not walked through
        for v0, v1 in ((0.0, 0.2), (0.2, 0.55), (0.55, 1.0)):
            a, b = (np.array(heap((k + 0.5) / 24, v)) for v in (v0, v1))
            run = math.hypot(b[0] - a[0], b[2] - a[2])
            q = ry(-15 * (k + 0.5)) @ rz(-math.degrees(math.atan2(a[1] - b[1], run)))
            m.collide((math.hypot(run, a[1] - b[1]) + 0.05, 0.6, 2 * math.tan(math.radians(7.5)) * math.hypot(b[0] - 39, b[2] - 27)), (a + b) / 2 - q @ np.array([0, 0.3, 0]), q)
    for i in range(12):
        a, v = 2.4 * i, 0.3 + 0.4 * ((i * 7) % 12) / 12
        q = np.array(heap(a / (2 * math.pi) % 1, v))
        k = Mesh()
        Q.rubble(k, (0, 0, 0), 0.9 + 0.5 * v, 0.35, 80 + i, "#A5A2A6", 16)
        m.merge(k, q - [0, 0.15, 0], ry(-math.degrees(a)) @ rz(-38))
        w = 1.3 * (0.9 + 0.5 * v)
        m.collide((w, 0.75, w), q - [0, 0.05, 0], ry(-math.degrees(a)) @ rz(-38))
    feed(m, (13.4, 3.05, 11.2), 1.3, 1.3)
    m.collide((2.1, 4.3, 2.1), (13.4, 2.15, 11.2))
    shop_sign(b := Mesh(), "PITHEAD CANTEEN", 5, 0.7, "#8E3B2C")
    m.merge(b, (8, 2.75, -12.93))
    for i in range(9):  # tub track from the shaft to the bins
        m.box("timber_dark", (0.3, 0.1, 1.5), (12.4 + 1.4 * i, 0.04, 5), bevel=0)
    for z in (4.6, 5.4):
        track(m, 11.8, 24.0, 0.07, z)
    for i, x in enumerate((13.2, 15.35, 17.5)):
        k = Mesh()
        Q.ore_tub(k, seed=10 + i, full=i != 1)
        m.merge(k, (x, 0.17, 5))
        m.collide((1.9, 1.3, 1.2), (x, 0.65, 5))
    p.own_mesh("yard", m)
    boxes(p, [("plain", "brown", 0, 0, 21, 0), ("plain", "grey", 13, 0, 21.5, 0), ("plain", "navy", 1, 4, 21, 2)])
    for i in range(7):
        p.put("pr_crate_" + ["green", "orange", "teal"][int(g.integers(3))], (-3 + 1.5 * (i % 4), 0, 14 + 1.4 * (i // 4)), 5 * g.normal())
    for x, z, yaw in ((20.5, 21.5, 200), (0, -3, 60)):
        p.put("sk_floodlight", (x, 0, z), yaw)
        aim = ry(yaw) @ np.array([0, -0.6, 1.0])
        p.light((x, 6.8, z), "#EEF1F5", 7, 28, spot=52, aim=aim / np.linalg.norm(aim), far=200)
    p.view("hero", (-34, 26, 46), (14, 7, 0), 58)
    p.view("yard", (-6, 1.7, 2), (18, 8, 6), 80)
    p.view("canteen", (0.8, 1.7, -18), (9, 1.2, -16.4), 85)
    p.view("lamps", (12.8, 1.7, -14.4), (18, 1.1, -20), 85)
    p.view("gallery", (9.8, DOWN + 1.7, 6.4), (21, DOWN + 1.5, 8.6), 80)
    p.view("heap", (24, 9, 46), (37, 1, 26), 70)
    p.view("tower", (25, 9.7, 13), (33, 8.4, 5), 85)
    return finish(p)
