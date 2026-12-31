"""The Warm Pools: a weather post for four on Sill. Three small glass domes on legs, one over a hot spring.

Origin under the pool dome, ground at y=0, floors at y=1.6. Steps and the pad are towards +Z.
"""
import math

import numpy as np

from ..kit.mesh import Mesh, rx, ry
from ..kit.place import Place
from ..kits import lantern_domes as ld
from ..kits.lantern import KIT as GARDEN
from ..kits.lantern_domes import CREAM, side
from ..kits.station import KIT as STATION

PLACEMENT = {"body": 3, "lat": 47.544, "lon": 11.850, "elevation": 144.2, "heading": 0.0}
F, N, H = 1.6, 12, 2.9
RP, RS = 7.0, 4.6                       # pool dome, side domes
GAP = 3.2                               # length of the links
SX = RP + 0.24 + GAP + 0.24 + RS
PORCH = 4.0
PAD_Z = 37.0


def ring_floor(m, inner, outer, n, y, mat, color=1.0):
    """Floor with a round hole, as n flat wedges."""
    t = math.tan(math.pi / n)
    for i in range(n):
        q = side(n, i)
        m.prism(mat, [(-inner * t, inner), (inner * t, inner), (outer * t, outer), (-outer * t, outer)], 0.3, (0, y - 0.3, 0), q, color=color)
        m.collide((2 * outer * t, 0.3, outer - inner), q @ np.array([0, y - 0.15, (inner + outer) / 2]), q)


def legs(m, at, r, k):
    for i in range(k):
        d = ry(360 * (i + 0.5) / k) @ np.array([0, 0, r])
        a = np.asarray(at) + d
        m.rod("steel_dark", a * [1, 0, 1], a * [1, 0, 1] + [0, F - 0.25, 0], 0.13, seg=8)
        m.beam("steel_dark", a * [1, 0, 1] + [0, 0.15, 0], np.asarray(at) * [1, 0, 1] + d * 0.62 + [0, F - 0.35, 0], 0.1)
        m.cyl("concrete", 0.35, 0.16, a * [1, 0, 1], seg=12)
        m.collide((0.4, F, 0.4), a * [1, 0, 1] + [0, F / 2, 0])


def build():
    p = Place("lantern_warm_pools", [GARDEN, ld.KIT, STATION])
    m = Mesh()
    ld.footing(m, 25, mat="paint_white", color="#F2F6FA")
    ld.disc(m, "paint_white", 18, 24, 0.0, 4.0, "#F2F6FA", True, (0, 0, PAD_Z))
    ld.pad(m, 17, "1", (0, 0, PAD_Z), 180, solid=False)
    # pool dome
    POOL = 3.3
    ring_floor(m, POOL, RP + 0.26, N, F, "timber_pale")
    ld.ring_wall(m, RP, N, H, doors=(0, 3, 9), y=F)
    ld.dome(m, RP + 0.1, 4.6, F + H + 0.2)
    t = math.tan(math.pi / N)
    for i in range(N):
        q = side(N, i)
        m.box("concrete", (2 * POOL * t + 0.1, 0.24, 0.4), q @ np.array([0, F + 0.06, POOL]), q, bevel=0.05, color="#E8E2D8")
        m.box("tile_white", (2 * POOL * t, F, 0.1), q @ np.array([0, F / 2, POOL - 0.05]), q, bevel=0, color="#8FB8B4")
        m.box("steel_dark", (2 * POOL * t, F, 0.1), q @ np.array([0, F / 2, POOL + 0.05]), q, bevel=0)
        m.box("tile_white", (2 * 2.8 * t, 0.35, 0.7), q @ np.array([0, F - 0.77, POOL - 0.4]), q, bevel=0, color="#8FB8B4")
        m.collide((2 * POOL * t, 0.35, 0.8), q @ np.array([0, F - 0.77, POOL - 0.4]), q)
        m.collide((2 * POOL * t, F, 0.1), q @ np.array([0, F / 2 - 0.1, POOL + 0.03]), q)
    ld.disc(m, "tile_white", POOL, N, F - 1.25, 0.1, "#7FAFAA")          # a 90 cm soak, seats all round
    ld.stair(m, 1.25, 1.6, 1.4, (0, F - 1.25, -POOL + 2.0), 0, mat="tile_white", under="tile_white")
    m.lathe("glass", [(POOL - 0.1, F - 0.36), (0, F - 0.36)], seg=48, color="#BFE6E0")
    for i in range(6):
        d = ry(60 * i + 15) @ np.array([0, F - 1.0, POOL - 0.8])
        m.sphere("lamp_warm", 0.07, d, seg=8, rings=5)
    g = np.random.default_rng(50)
    for i in (1.5, 4.5, 7.5, 10.5):       # ferns in the corners
        c = ry(30 * i) @ np.array([0, F + 0.35, RP - 0.9])
        m.cyl("clay", 0.42, 0.5, c - [0, 0.35, 0], seg=14, r2=0.5, color="#C07A55")
        o, d = ld.ball(g, 90, 0.35, c + [0, 0.35, 0], 0.6)
        ld.leaves(m, o, d + [0, 0.8, 0], 0.85, g, ld.GREENS, 0.16, 0.45, 0.3)
        m.collide((0.8, 0.8, 0.8), c)
    p.put("ld_hammock", (-3.4, F, 4.4), 52)
    p.point("seat_pool", "seat", (1.6, F, 4.4), 1.4, yaw=0.0)
    p.light((0, F + 4.6, 0), "#FFD9A8", 4.5, 12, shadow=True, far=120)
    p.light((0, F - 0.6, 0), "#7FE0D0", 1.6, 5, far=60)
    legs(m, (0, 0, 0), RP - 0.6, 8)
    # side domes and links
    for s, kind in ((1, "watch"), (-1, "sleep")):
        c = np.array([s * SX, 0, 0.0])
        ld.disc(m, "timber_pale", RS + 0.26, N, F, 0.3, at=c)
        ld.ring_wall(m, RS, N, H, doors=(9 if s > 0 else 3,), y=F, at=c)
        ld.dome(m, RS + 0.1, 3.2, F + H + 0.2, ribs=8, rings=3, at=c)
        legs(m, c, RS - 0.5, 6)
        k = ld.tunnel(Mesh(), 3.2, GAP, 1.7, 1.2, look="white")
        k.box("steel_dark", (3.5, 0.3, GAP), (0, -0.15, 0), bevel=0, solid=True)
        k.box("timber_pale", (3.1, 0.02, GAP), (0, 0.01, 0), bevel=0)
        m.merge(k, (s * (RP + 0.24 + GAP / 2), F, 0), ry(90))
        p.light(c + [0, F + 3.2, 0], "#FFE2B8" if s > 0 else "#FFC98A", 2.4, 8, far=80)
        p.volume(f"interior_{kind}", "interior", c + [0, F + 3, 0], (2 * RS, 6.4, 2 * RS))
    # weather room
    w = np.array([SX, F, 0])
    for i in (1, 2, 3, 4, 5):
        q = side(N, i)
        o = lambda x, y, z: w + q @ np.array([x, y, z])
        m.box("timber", (2.2, 0.07, 0.8), o(0, 0.85, RS - 0.5), q, bevel=0.012)
        m.box("wall_panel_dark", (0.9, 0.55, 0.08), o(-0.3, 1.25, RS - 0.35), q @ rx(12), bevel=0.02)
        m.box("screen_lit", (0.8, 0.46, 0.02), o(-0.3, 1.25, RS - 0.4), q @ rx(12), bevel=0, color=0.5)
        m.box("steel_dark", (0.3, 0.12, 0.3), o(0.6, 0.95, RS - 0.5), q, bevel=0.02)
        m.collide((2.2, 0.9, 0.85), o(0, 0.45, RS - 0.45), q)
    m.lathe("steel", [(0.45, 0.0), (0.06, 0.05), (0.05, 0.85), (0.5, 0.9), (0.55, 1.0), (0, 1.05)], w, seg=24, color=ld.BRONZE)     # storm globe
    m.sphere("ceramic_bone", 0.42, w + [0, 1.45, 0], seg=24, rings=14)
    m.collide((1.0, 1.9, 1.0), w + [0, 0.95, 0])
    p.point("term_weather", "terminal", w + [1.9, 0, 0], 1.7, label="Weather desk")
    # bunks
    b = np.array([-SX, F, 0])
    for k, i in enumerate((7.5, 10.5)):
        q = ry(30 * i)
        p.put("ld_bunk", b + q @ np.array([0, 0, RS - 0.95]), 30 * i + 180)
        p.point(f"bed_{k + 1}", "bed", b + q @ np.array([0, 0, RS - 2.0]), 1.3, label="Sleep")
    p.put("ld_stove", b + [1.2, 0, 3.0], 200)
    m.cyl("timber", 0.55, 0.06, b + [0.2, 0.72, -2.7], seg=20, bevel=0.01)
    m.cyl("timber_dark", 0.06, 0.72, b + [0.2, 0, -2.7], seg=8)
    m.collide((0.9, 0.78, 0.9), b + [0.2, 0.39, -2.7])
    m.cyl("cloth", 1.4, 0.02, b, seg=28, color="#A8634A")
    # porch and steps
    z0 = RP + 0.24
    k = ld.tunnel(Mesh(), 3.6, PORCH, 1.7, 1.4, look="white")
    k.box("steel_dark", (3.9, 0.3, PORCH), (0, -0.15, 0), bevel=0, solid=True)
    k.box("grating", (3.4, 0.02, PORCH), (0, 0.012, 0), bevel=0)
    m.merge(k, (0, F, z0 + PORCH / 2))
    ld.swing(p, "door_outer", (0, F, z0 + PORCH + 0.12), 0, 1.4)
    ld.ring_door(p, "door_inner", RP - 0.45, N, 0, F)
    zs = z0 + PORCH
    m.box("steel_dark", (6.4, 0.3, 1.5), (0.9, F - 0.15, zs + 0.75), bevel=0, solid=True)
    ld.stair(m, F, 2.7, 2.4, (0, 0, zs + 4.2), 0, mat="grating", under="steel_dark")
    ld.sign(m, "WARM POOLS", 0.32, (0, F + 3.05, zs + 0.14), w=3.0, sub="WEATHER AND WELCOME")
    p.light((0, F + 2.6, z0 + 2), "#FFE2B8", 1.6, 6, far=60)
    # springs outside: rimmed pools and cones, with one long boardwalk
    for x, z, r in ((-8.5, 14.5, 2.6), (9.0, 15.0, 2.0), (-16.5, 11.5, 1.8), (13.5, -12.5, 2.8), (-7, -15.5, 3.3)):
        m.lathe("ceramic_bone", [(r + 1.2, -0.02), (r + 0.5, 0.28), (r, 0.34), (r - 0.15, 0.1)], (x, 0, z), seg=22, color="#E8EEF0")
        m.lathe("glass_dark", [(r - 0.02, 0.2), (0, 0.2)], (x, 0, z), seg=22, color="#7FD8CC")
        m.cyl("cloth", r - 0.05, 0.02, (x, 0.12, z), seg=22, color="#2F8F8A")
        m.collide((1.5 * r, 0.36, 1.5 * r), (x, 0.18, z))
    for x, z, h in ((17.5, -5, 3.2), (-19, -8, 2.4), (3, -20, 2.8)):
        m.lathe("ceramic_bone", [(h * 0.8, -0.1), (h * 0.55, h * 0.3), (h * 0.3, h * 0.75), (h * 0.22, h), (h * 0.12, h * 0.9), (0, h * 0.4)], (x, 0, z), seg=18, color="#EEF3F5")
        m.collide((h * 0.8, h, h * 0.8), (x, h / 2, z))
    p.put("lg_path_slim", (0, 0, 17.4))
    p.put("ld_mast", (17, 0, 10), 40)
    for s in (-1, 1):
        p.put("lg_lamp_post", (2.0 * s, 0, 17.2))
    p.put("lg_fuel_post", (-15.8, 0, PAD_Z), 90)
    p.point("term_fuel", "terminal", (-14.7, 0, PAD_Z), 1.8, label="Fuel pump")
    p.own_mesh("building", m)
    ld.stand_in(p, "#E4ECF4", 33, mat="paint_white")
    p.probe((0, F + 3.6, 0), (15, 9, 15), "#B8B9A8", 0.7)
    p.volume("interior_pool", "interior", (0, F + 3.2, 0), (2 * RP, 9.6, 2 * RP))
    p.volume("interior_porch", "interior", (0, F + 1.6, z0 + 2), (3.6, 3.3, PORCH))
    p.volume("pad_1", "pad", (0, 15, PAD_Z), (36, 30, 36))
    p.spawn("arrive_1", (0, 0.05, 18.6), 0)
    p.spawn("pad_1", (0, 0.05, PAD_Z), 0)
    p.spawn("npc_forecaster", w + [1.0, 0.05, 1.0], 120)
    p.view("approach", (-15, 6.5, 30), (0.5, 2.6, 0), 66)
    p.view("pool", (2.6, F + 1.75, 5.6), (-1, F + 0.6, -3), 85)
    p.view("weather", w + [-3.2, 1.75, 0.8], w + [2, 1.2, -0.4], 85)
    p.view("bunks", b + [3.2, 1.75, -0.6], b + [-2, 1.1, 0.6], 88)
    return p
