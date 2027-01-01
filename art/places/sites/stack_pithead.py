"""Pithead: a mine on Hale. The headframe stands over the shaft, a belt lifts the rock to an open screening tower, and spoil runs off the far side.

There is no air outside or below. The canteen and lamp room are the only sealed boxes. The cage runs 24 m down to a short gallery.
"""
import math

import numpy as np

from ..kit.mesh import Mesh, ry, rz
from ..kit.stone import heap as tipped
from ..kit.place import Place
from ..kits.stackhouse import FRAME, KIT, PAINT, fold, shop_sign
from ..kits.station import KIT as STATION
from ..kits.station import truss
from ..stackhouse.ground import HALE, around, boxes, deck, door, entry, finish, flight, footing, legs, lock, pad, rails, room

WHERE = {"body": HALE, "lat": 33.709, "lon": -33.584, "heading": 90, "elevation": -930.5, "radius": 50}
SHAFT = (8, 8)
DOWN = -24  # floor of the gallery
PIT = {"x": (2, 25.5), "z": (1.5, 14.5), "depth": 27}  # cut straight down through the land, all of it under the footing
TOWER = (26, 36, 2, 14)
STEEL = "#7D7A74"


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
    m.box("white", (4.4, 0.3, 4.4), (x, top, z), bevel=0, color=FRAME)
    r = rz(90)
    for s in (-0.7, 0.7):  # sheave wheels
        o = np.array([x + s, top + 2.0, z - 0.2])
        m.lathe("steel_dark", [(1.7, -0.1), (1.85, -0.1), (1.75, 0), (1.85, 0.1), (1.7, 0.1), (1.7, -0.1)], o, r, seg=36)
        for k in range(8):
            a = math.pi * k / 4
            m.rod("steel_dark", o, o + [0, 1.7 * math.cos(a), 1.7 * math.sin(a)], 0.04, seg=6)
        m.cyl("steel", 0.2, 0.4, o - r @ np.array([0, 0.2, 0]), r, seg=14)
        m.rod("steel_dark", o + [0, 0, 1.75], (x + s, 1, z + 1.55), 0.025, seg=6)
        m.rod("steel_dark", o + [0, 1.2, -1.3], (x + s * 0.8, 6.75, z - 25), 0.025, seg=6)
        for t in (-1, 1):
            m.beam("white", (x + s, top, z - 0.2 + t * 1.1), o, 0.2, color=FRAME)
    m.sphere("lamp_red", 0.2, (x, top + 4.4, z), seg=8, rings=5)
    m.rod("steel_dark", (x, top, z), (x, top + 4.3, z), 0.04)
    # low wall round the shaft, open towards the pad
    for w, d, ox, oz in ((5.2, 0.4, 0, 2.4), (0.4, 5.2, 2.4, 0), (0.4, 5.2, -2.4, 0), (1.2, 0.4, -1.8, -2.4), (1.2, 0.4, 1.8, -2.4)):
        m.box("concrete", (w, 0.9, d), (x + ox, 0.45, z + oz), bevel=0.03, solid=True)
    rails(m, (x - 1.4, 0, z - 1.4), (x - 1.4, 0, z + 1.4), (x + 1.4, 0, z + 1.4), (x + 1.4, 0, z - 1.4))
    for s in (-1, 1):
        m.box("yellow", (0.12, 0.02, 2.9), (x + s * 1.36, 0.01, z), bevel=0)
    p.own_mesh("headframe", m)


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
        m.box("lamp_warm", (0.5, 0.06, 0.12), (a, DOWN + 3.9, 8), bevel=0)
        if i % 2 == 0:
            p.light((a + 0.5, DOWN + 3.3, 8), "#FFD9A8", 3.2, 9, far=60)
    p.light((x - 1.9, DOWN + 3.6, 8), "#FFE7C8", 2.6, 8, far=60)
    for d in (7.5, 8.5):
        m.box("steel", (12.5, 0.1, 0.07), (16.2, DOWN + 0.07, d), bevel=0)
    for i in range(12):
        m.box("timber_dark", (0.25, 0.05, 1.6), (10.4 + i, DOWN + 0.025, 8), bevel=0)
    for v in range(9):  # seam of ore across the face
        q = np.array([X2 - 0.12, DOWN + 0.9 + 0.17 * v, 5.4 + 0.65 * v])
        m.box("skin_fruit", (0.25, 0.22, 0.6), q, rz(30 * g.random()) @ ry(40 * g.random()), bevel=0.06, color="#9FC0CF")
    # drill on tracks
    m.box("orange", (2.2, 0.9, 1.3), (19.2, DOWN + 0.95, 10.0), bevel=0.06)
    for s in (-1, 1):
        m.box("rubber", (2.5, 0.5, 0.35), (19.2, DOWN + 0.26, 10.0 + s * 0.6), bevel=0.2)
    m.beam("steel_dark", (19.8, DOWN + 1.4, 9.8), (21.0, DOWN + 2.0, 9.2), 0.22)
    m.rod("steel_bright", (20.2, DOWN + 2.0, 9.2), (22.6, DOWN + 2.0, 9.2), 0.06)
    m.box("yellow", (1.6, 0.25, 0.3), (20.9, DOWN + 2.1, 9.2), bevel=0.03)
    m.collide((2.6, 1.6, 1.6), (19.2, DOWN + 0.8, 10.0))
    m.box("rust", (1.8, 0.8, 1.1), (13.6, DOWN + 0.8, 8), bevel=0.05)
    m.collide((1.9, 1.3, 1.2), (13.6, DOWN + 0.65, 8))
    m.sphere("concrete", 0.6, (13.6, DOWN + 1.1, 8), seg=10, rings=6, squash=0.5, color="#8E8E96")
    m.text("black", "LEVEL 1   24 M", 0.4, (X0 + 0.005, DOWN + 2.5, 8), ry(90), depth=0.01, track=0.05)
    p.own_mesh("shaft", m)
    p.put("pr_terminal", (17.0, DOWN, 5.6), 0)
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
    for sx in (-1, 1):
        c.collide((0.06, 2.6, 2.4), (sx * 1.17, 1.3, 0))
    p.moving("lift_cage", "lift", fold(c), (x, 0.04, z), (0, DOWN - 0.02, 0), 12.0, radius=1.6, use_at=(x, 0, z - 1.9))


def belt(p, name, a, b, w=1.6):
    """Covered belt on a girder from a to b."""
    a, b = np.array(a, float), np.array(b, float)
    d = b - a
    L = np.linalg.norm(d)
    t = Mesh()
    truss(t, L, 1.2, "white", width=w)
    ex = d / L
    ez = np.cross(ex, [0, 1, 0]) / np.linalg.norm(np.cross(ex, [0, 1, 0]))
    q = np.column_stack([ex, np.cross(ez, ex), ez])
    t.shade(lambda v: np.tile(np.array([0.33, 0.29, 0.26]), (len(v), 1)))
    m = Mesh()
    m.merge(t, (a + b) / 2, q)
    m.box("rubber", (L, 0.08, w * 0.7), (a + b) / 2 + q @ np.array([0, 0.15, 0]), q, bevel=0)
    g = np.random.default_rng(3)
    for i in range(int(L / 0.6)):
        m.box("rock", 0.15 + 0.35 * g.random(3), a + ex * (0.3 + 0.6 * i) + q @ np.array([0, 0.3, 0.3 * g.normal()]), ry(360 * g.random()) @ rz(40 * g.random()), bevel=0.05,
              color="#8E8E96")
    for s in (-1, 1):
        m.box("white", (L, 0.5, 0.05), (a + b) / 2 + q @ np.array([0, 0.35, s * w / 2]), q, bevel=0, color=PAINT["mustard"])
    p.own_mesh(name, m)


def tower(p):
    x0, x1, z0, z1 = TOWER
    m = Mesh()
    for y in (4, 8, 12):
        deck(m, x0, x1, z0, z1, y, edge=STEEL)
        deck(m, x0 - 1.9, x0, z0 + 2.0, z0 + 4.75, y, edge=STEEL)  # stair heads
        rails(m, (x0 - 1.85, y, z0 + 4.75), (x0 - 1.85, y, z0 + 2.05), (x0, y, z0 + 2.05), (x0, y, z0 + 0.05), (x1 - 0.05, y, z0 + 0.05),
              (x1 - 0.05, y, z1 - 0.05), *(((x1 - 3, y, z1 - 0.05),) if y == 12 else ((x0 + 0.05, y, z1 - 0.05),)))
        if y == 12:
            rails(m, (x0 + 5, y, z1 - 0.05), (x0 + 0.05, y, z1 - 0.05), (x0 + 0.05, y, z0 + 4.75))
        else:
            deck(m, x0 - 1.9, x0, z0 + 9.95, z1, y, edge=STEEL)  # stair feet
            rails(m, (x0, y, z1 - 0.05), (x0 - 1.85, y, z1 - 0.05), (x0 - 1.85, y, z0 + 10))
            rails(m, (x0 + 0.05, y, z0 + 4.75), (x0 + 0.05, y, z0 + 10))
    for x in (x0 + 0.15, (x0 + x1) / 2, x1 - 0.15):
        for z in (z0 + 0.15, (z0 + z1) / 2, z1 - 0.15):
            m.box("white", (0.3, 17, 0.3), (x, 8.5, z), bevel=0, color=FRAME)
            m.collide((0.3, 17, 0.3), (x, 8.5, z))
    legs(m, [(x0 - 1.8, z0 + 2.1), (x0 - 1.8, z0 + 4.65), (x0 - 1.8, z0 + 10.1), (x0 - 1.8, z1 - 0.15)], 7.8)
    m.box("white", (x1 - x0 + 1.5, 0.15, z1 - z0 + 1), ((x0 + x1) / 2, 17.3, (z0 + z1) / 2), rz(5), bevel=0, color=PAINT["brown"])
    for y in (0, 8):  # wind braces
        for s in (z0 + 0.15, z1 - 0.15):
            m.rod("steel_dark", (x0, y, s), (x1, y + 8, s), 0.05)
    # hopper on top, sloped screens on the two middle floors, bins below
    cx, cz = (x0 + x1) / 2 + 2.4, (z0 + z1) / 2
    m.lathe("white", [(0.5, 10.9), (0.5, 12.2), (1.9, 14.4), (1.9, 15.2), (1.8, 15.2), (1.8, 14.4), (0.4, 12.2)], (cx, 0, cz), ry(45), seg=4, color=PAINT["mustard"], crease=10)
    m.collide((2.4, 3.2, 2.4), (cx, 13.6, cz))
    for y, c in ((8, "green"), (4, "navy")):
        q = rz(-14)
        m.box("white", (4.0, 0.7, 2.4), (cx - 0.2, y + 1.3, cz), q, bevel=0.03, color=PAINT[c])
        m.box("grating", (3.7, 0.03, 2.1), np.array([cx - 0.2, y + 1.3, cz]) + q @ np.array([0, 0.37, 0]), q, bevel=0)
        for sx in (-1.4, 1.2):
            for sz in (-1, 1):
                m.cyl("steel_bright", 0.12, 0.8, (cx + sx, y, cz + sz), seg=10)
        m.collide((4.2, 2.2, 2.6), (cx - 0.2, y + 1.1, cz))
    for i, z in enumerate((4, 8, 12)):
        m.lathe("white", [(1.9, 3.6), (1.9, 2.2), (0.5, 1.0), (0.4, 1.0)], (x1 - 2.6, 0, z), ry(45), seg=4, color=PAINT["grey"], crease=10)
        m.collide((2.6, 2, 2.6), (x1 - 2.6, 2.6, z))
        m.box("steel", (1.6, 0.8, 1.6), (x1 - 2.6, 0.45, z), bevel=0.02, solid=True)
        m.sphere("rock", 0.7, (x1 - 2.6, 0.75, z), seg=10, rings=6, squash=0.6, color=["#8E8E96", "#6F7A86", "#A98A62"][i])
    p.own_mesh("tower", m)
    for i in range(3):
        flight(p, x0 - 0.95, z0 + 10, 0, 4 * i)
    for y in (3.7, 7.7, 11.7, 15.6):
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
    m = Mesh()
    for s in (-1, 1):
        m.box("white", (0.16, 16.5, 0.16), (lx + s * 1.15, 8.25, lz), bevel=0, color=PAINT["mustard"])
        m.collide((0.16, 16.5, 0.16), (lx + s * 1.15, 8.25, lz))
    m.box("white", (2.6, 0.3, 0.4), (lx, 16.5, lz), bevel=0, color=PAINT["mustard"])
    rails(m, (lx - 1.14, 12, lz - 1.05), (lx - 1.14, 12, lz + 1.14), (lx + 1.14, 12, lz + 1.14), (lx + 1.14, 12, lz - 1.05))
    p.own_mesh("lift_mast", m)
    p.put("pr_terminal", (x0 + 1.2, 12, z0 + 1), 0)
    p.point("term_belts", "terminal", (x0 + 1.2, 12, z0 + 1.9), 1.5, 0, "Belt controls")


def sealed(p):
    """Canteen, bunks and the lamp room, in one sealed row behind an airlock."""
    s = room(p, "canteen", 6, -17, 12, 8, "red", [("-x", *entry(-1.15, 1.8, 2.4)), ("+x", *entry(0, 1.8, 2.4)), ("-z", -4.5, 4.5, 1.0, 2.5, "glass"),
                                                    ("+z", -5, 1, 1.0, 2.4, "glass")], floor="terrazzo", lining="tile_white")
    lock(p, "lock", -2, -17, -90)
    s.put("sk_noodle_bar", 1.6, 2.4, 180).put("sk_vending", 5.0, 3.75, 180)
    for x in (-3.4, -0.4, 2.6):
        s.put("sk_table", x, -2.4).put("sk_stool", x - 0.75, -2.4).put("sk_stool", x + 0.75, -2.4)
    s.put("sk_jobboard", -2.8, 3.76, 180, 0.95)
    s.use("term_food", "terminal", 1.6, 0.7, 1.5, yaw=180, label="Canteen").use("term_jobs", "terminal", -2.8, 2.7, 1.5, yaw=180, label="Shift board")
    s = room(p, "lamps", 16, -17, 8, 8, "mustard", [("-x", *entry(0, 1.8, 2.4)), ("+z", -2.6, 2.6, 1.2, 2.4, "glass"), ("+x", *entry(-2))],
             floor="concrete", lamp="cool")
    door(p, "door_lamps", 12, -17, -90)
    m = Mesh()  # rack of cap lamps on charge
    m.box("steel_dark", (4.6, 2.0, 0.3), (17, 1.2, -20.6), bevel=0.02)
    for i in range(12):
        for j in range(4):
            m.box("black", (0.26, 0.3, 0.1), (15.05 + 0.355 * i, 0.55 + 0.46 * j, -20.4), bevel=0.02)
            if (i * 5 + j * 3) % 7:
                m.cyl("lamp_warm" if (i + j) % 5 else "lamp_green", 0.05, 0.03, (15.05 + 0.355 * i, 0.6 + 0.46 * j, -20.35), np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]]), seg=10)
    m.collide((4.6, 2.0, 0.4), (17, 1.2, -20.6))
    p.own_mesh("lamp_rack", m)
    s.put("pr_workbench", 3.3, 0.8, -90).put("pr_locker", -0.8, 3.5, 180).put("pr_locker", 0.5, 3.5, 180).put("sk_counter", -1, -1.4, 0)
    s.use("term_repair", "terminal", 2.2, 0.8, 1.5, yaw=-90, label="Tool repairs").use("term_shop", "terminal", -1, -0.4, 1.4, label="Mine store")
    q = room(p, "bunks", 24, -19, 8, 4, "green", [("-x", *entry(0))], lining="timber_pale")
    p.own_mesh("bunk_sign", Mesh().text("black", "QUIET", 0.2, (19.78, 2.35, -19), ry(-90), depth=0.006))
    door(p, "door_bunks", 20, -19, -90, style="room", color=PAINT["green"])
    q.put("sk_bunk", -1.2, -1.75).put("sk_bunk", 1.4, -1.75).put("sk_bunk", 2.7, 1.75, 180).put("sk_table", 0.2, 1.1)
    q.use("bed_1", "bed", -1.2, -0.5, 1.3, label="Bunk")


def winder(p):
    """Open shed with the winding drum. The ropes run from here over the headframe."""
    m = Mesh()
    x, z = SHAFT[0], -14.2
    p.own_mesh("winder_rope_guard", m.box("yellow", (3, 0.1, 0.6), (x, 3.75, z + 1.4), bevel=0))
    d = Mesh()
    r = rz(90)
    # the drum sits on the canteen roof, where the ropes clear the yard
    for sx in (-1.6, 1.6):
        d.box("white", (0.3, 2.2, 2.6), (x + sx, 4.7, -17), bevel=0.02, color=FRAME)
        d.lathe("white", [(0.2, -0.06), (1.7, -0.06), (1.7, 0.06), (0.2, 0.06)], (x + sx * 0.75, 5.6, -17), r, seg=32, color=PAINT["mustard"])
    d.lathe("steel_dark", [(1.15, -1.2)] + [(1.15 + 0.05 * (i % 2), -1.2 + 0.08 * i) for i in range(31)] + [(1.15, 1.2)], (x, 5.6, -17), r, seg=28, crease=20)
    d.rod("steel", (x - 2.2, 5.6, -17), (x + 2.2, 5.6, -17), 0.14)
    d.box("white", (1.4, 1.3, 1.6), (x + 2.8, 4.4, -17), bevel=0.04, color=PAINT["green"])
    d.box("white_panel", (6, 0.16, 5), (x, 3.68, -17), bevel=0)
    p.own_mesh("winder", d)


def build():
    p = Place("stack_pithead", [KIT, STATION])
    footing(p, HALE, -42, 40, -25, 25, seed=9, hole=(SHAFT[0] - 1.3, SHAFT[0] + 1.3, SHAFT[1] - 1.3, SHAFT[1] + 1.3))
    s = pad(p, -25, 0, "PIT", fuel=(1, 0.36))
    s.spawn("arrive_n", 18, -8, 90)
    headframe(p)
    shaft(p)
    belt(p, "belt_up", (11.6, 1.6, 10), (29.6, 16.0, 8.6))
    belt(p, "belt_spoil", (34, 11.0, 13), (39, 7.0, 24.4), 1.2)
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
    m.collide((8, 5, 8), (39, -1.5, 27.5))
    shop_sign(b := Mesh(), "PITHEAD CANTEEN", 5, 0.7, "#8E3B2C")
    m.merge(b, (8, 2.75, -12.93))
    for i in range(9):  # tub track from the shaft to the bins
        m.box("timber_dark", (0.3, 0.1, 1.5), (12.4 + 1.4 * i, 0.04, 5), bevel=0)
    for z in (4.6, 5.4):
        m.box("steel", (12.2, 0.1, 0.07), (17.9, 0.12, z), bevel=0)
    for x in (13.2, 15.4, 17.6):
        m.box("rust", (1.8, 0.8, 1.1), (x, 0.8, 5), bevel=0.05)
        m.collide((1.9, 1.3, 1.2), (x, 0.65, 5))
        tipped(m, (x, 1.0, 5), 0.75, 0.42, 45, 0.3, int(x * 10), ore=0.4, inside=(0.86, 0.5), solid=False)
        for sx in (-0.55, 0.55):
            for sz in (-0.4, 0.4):
                m.cyl("steel_dark", 0.2, 0.08, (x + sx, 0.33, 5 + sz - 0.04), np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]]), seg=12)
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
