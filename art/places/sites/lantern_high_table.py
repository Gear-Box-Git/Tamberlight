"""The High Table: a rest station of glass domes on one stem, high over Ondra. Long meals, soft beds, no hurry.

Origin on the floor of the great dome. The pad and airlock are at +Z, the sleeping dome at +X.
Five more garden domes hang around the stem on curved arms and are only seen from outside.
"""
import math

import numpy as np

from ..kit.mesh import Mesh, rx, ry, smooth_path
from ..kit.place import Place
from ..kits import lantern_domes as ld
from ..kits import props_lantern as L
from ..kits.lantern import KIT as GARDEN, path_light, put_lawn, put_plant, put_stall
from ..kits.lantern_domes import BRONZE, CREAM, side
from ..kits.station import KIT as STATION

# System frame, metres: north of Ondra's ring plane. Proposed to the world track.
PLACEMENT = {"body": 0, "at": (4.0e8, 5.2e6, 2.4e6)}
R, N, H = 19.9, 20, 3.0
RS, NS = 9.0, 12
PORCH, LINK = 8.0, 12.0
PZ = R + 0.24 + PORCH + 17.6
SX = R + 0.24 + LINK + 0.24 + RS
FAR = ((-34, -9, 16, 0.95), (-30, -21, -22, 0.75), (4, -13, -40, 1.05), (39, -20, -27, 0.8), (-6, -26, 30, 0.7))


def arm(m, a, b, sag, r=1.3):
    """Curved, collared tube from the stem to a dome."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    c = (a + b) / 2 - [0, sag, 0]
    path = smooth_path([a, a * 0.75 + c * 0.25 + (c - a) * 0.15, c, b - [0, 1.5 + sag * 0.3, 0] + (c - b) * 0.12, b], 7)
    m.tube("white_panel", path, r, seg=14)
    t = np.gradient(path, axis=0)
    from ..kit.mesh import align_y
    for i in range(2, len(path) - 1, 3):
        m.lathe("steel_dark", [(r, -0.25), (r + 0.14, -0.25), (r + 0.14, 0.25), (r, 0.25)], path[i], align_y(t[i]), seg=14)
    for i in range(0, len(path) - 4, 4):
        d = path[i + 4] - path[i]
        m.collide((2 * r, np.linalg.norm(d), 2 * r), (path[i] + path[i + 4]) / 2, align_y(d))


def build():
    p = Place("lantern_high_table", [GARDEN, ld.KIT, STATION])
    m = Mesh()
    # great dome, bowl and stem
    ld.disc(m, "flagstone", R + 0.26, N, 0.0, 0.4)
    ld.ring_wall(m, R, N, H, doors=(0, 5))
    ld.dome(m, R + 0.1, 15.0, H + 0.2, ribs=20, rings=5, rib=0.1)
    ld.bowl(m, R, 7.0, 3.4, seed=2)
    m.collide((26, 7, 26), (0, -4.2, 0))
    m.lathe("wall_panel", [(0, -62), (0.35, -58), (2.2, -46), (3.4, -42), (3.4, -37), (2.3, -34), (2.2, -16), (3.4, -10)], seg=32)
    for i in range(16):
        d = ry(22.5 * i)
        m.box("window_warm", (0.55, 1.5, 0.1), d @ np.array([0, -39.5, 3.42]), d, bevel=0)
    for y in (-18, -26, -33):
        m.lathe("steel_dark", [(2.2, y), (2.5, y), (2.5, y + 0.6), (2.2, y + 0.6)], seg=32)
    m.collide((5.5, 46, 5.5), (0, -34, 0))
    for x, y, z, s in FAR:
        p.put("ld_far_dome", (x, y, z), 40 * s + x, s)
        arm(m, (x * 0.05, -14 + y * 0.25, z * 0.05), (x, y - 5.5 * s, z), 5 + 4 * s)
    # pad on two struts
    ld.disc(m, "steel_dark", 17.6, 24, 0.0, 0.5, 1.0, True, (0, 0, PZ))
    ld.pad(m, 17, "1", (0, 0, PZ), 180, solid=False)
    for s in (-1, 1):
        m.beam("steel", (s * 3, -9, 5), (s * 9, -0.6, PZ + 6), 0.7)
        m.beam("steel", (s * 3, -9, 5), (s * 5, -0.6, PZ - 11), 0.5)
    w = 2 * 17.35 * math.tan(math.pi / 24)
    for i in range(24):
        if i in (11, 12, 13):
            continue
        q = side(24, i)
        p.put("st_rail_2", np.array([0, 0, PZ]) + q @ np.array([0, 0, 17.35]), 15 * i, (w / 2, 1, 1))
        m.collide((w, 1.1, 0.36), np.array([0, 0.55, PZ]) + q @ np.array([0, 0, 17.3]), q)
    for s in (-1, 1):
        p.put("st_rail_2", (s * 4.9, 0, PZ - 16.55), -15 * s, (2.3, 1, 1))
        m.collide((4.7, 1.1, 0.36), (s * 4.9, 0.55, PZ - 16.55), ry(-15 * s))
        e = np.array([s * 2.72, 0, PZ - 17.13])       # and from its end back to the porch's corner
        c = np.array([s * 2.72, 0, R + 0.24 + PORCH - 0.06])
        for y in (0.55, 1.05):
            m.rod("yellow", e + [0, y, 0], c + [0, y, 0], 0.022, seg=12)
        m.rod("yellow", c, c + [0, 1.072, 0], 0.026, seg=12, caps=True)
        m.collide((0.12, 1.1, e[2] - c[2] + 0.1), (e + c) / 2 + [0, 0.55, 0])
    for s in (-1, 1):       # lamps where the pad meets the porch
        p.put("lg_lamp_post", (3.3 * s, 0, PZ - 15.9))
    path_light(p, (0, 0, PZ - 15.4), 3.6, 12)
    # airlock
    z0 = R + 0.24
    k = ld.tunnel(Mesh(), 5, PORCH, 1.8, 2.0, look="white")
    k.box("steel_dark", (5.3, 0.4, PORCH + 0.4), (0, -0.205, 0), bevel=0).collide((5.3, 0.4, PORCH + 0.4), (0, -0.2, 0))
    k.box("terrazzo", (5.0, 0.022, PORCH - 0.09), (0, 0.006, 0), bevel=0.004)
    m.merge(k, (0, 0, z0 + PORCH / 2))
    ld.sign(m, "THE GREAT DOME", 0.18, (0, 3.24, z0 + 0.215), w=2.2)       # over the end of the dome's rib
    ld.swing(p, "door_outer", (0, 0, z0 + PORCH + 0.088), 0, 1.6)
    ld.ring_door(p, "door_inner", R, N, 0, inside=True)
    p.put("lg_gun_locker", (-2.2, 0, z0 + 3.4), 90, (0.8, 1, 0.8))
    p.point("term_gun_locker", "terminal", (-1.2, 0, z0 + 3.4), 1.4, label="Gun locker")
    p.light((0, 3.2, z0 + 4), "#FFE2B8", 2.0, 8, far=80)
    ld.sign(m, "THE HIGH TABLE", 0.36, (0, 3.32, z0 + PORCH + 0.1), sub="SIT DOWN. YOU HAVE TIME.")
    # inside: brick rings, tables under fruit trees, a pond
    m.lathe("brick", [(R - 0.4, -0.01), (R - 0.4, 0.012), (R - 2.6, 0.012), (R - 2.6, -0.01)], seg=80)
    m.box("brick", (2.6, 0.02, 2 * R - 4), (0, 0.008, 0), bevel=0, skip="-y")
    for i in range(8):
        a = 45 * i + 22.5
        q = ry(a)
        c = q @ np.array([0, 0, 13.6])
        put_plant(p, ("lg_tree_orange", "lg_tree_apple", "lg_tree_slim", "lg_tree_apple")[i % 4], c, a * 3, 1.25 if i % 4 != 2 else 1.1)
        for x, z in ((-2, 13.6), (2, 13.6)):
            put_lawn(p, q @ np.array([x, 0.02, z]), a)
        put_plant(p, "lg_hedge", q @ np.array([0, 0, 16.4]), a)
        c = ry(a + 22.5) @ np.array([1.9 if i % 2 else -1.9, 0, 12.0])
        p.put("lg_lamp_post", c, 0)
        path_light(p, c * 0.97, 1.6, 6.5)
    # the table itself: one long curve, seats on the outside
    for i in range(13):
        a = 90 + 15 * i
        q = ry(a)
        at = lambda r, y: q @ np.array([0, y, r])
        w1 = 2 * 7.7 * math.tan(math.radians(7.5))
        for k in range(5):       # five boards on a trestle
            r = 6.8 + 0.2 * k
            m.box("timber", (2 * r * math.tan(math.radians(7.5)), 0.045, 0.197), at(r, 0.7775), q, bevel=0.006, color=0.82 + 0.06 * ((i * 2 + k * 3) % 4))
        for y, l, h in ((0.035, 0.86, 0.07), (0.72, 0.92, 0.07)):
            m.box("timber_dark", (0.11, h, l), at(7.2, y), q, bevel=0.01)
        for z in (-0.2, 0.2):
            m.box("timber_dark", (0.085, 0.64, 0.085), at(7.2 + z, 0.375), q, bevel=0.006)
        m.box("timber_dark", (0.04, 0.09, 0.34), at(7.2, 0.3), q, bevel=0.005)
        for r in (6.2, 8.3):
            m.box("timber", (2 * r * math.tan(math.radians(7.5)), 0.06, 0.34), at(r, 0.45), q, bevel=0.01)
            m.box("timber_dark", (0.05, 0.34, 0.26), at(r, 0.25), q, bevel=0.006)
            m.box("timber_dark", (0.09, 0.08, 0.32), at(r, 0.04), q, bevel=0.008)
            m.collide((2 * r * math.tan(math.radians(7.5)), 0.48, 0.34), at(r, 0.24), q)
        m.collide((w1, 0.8, 1.0), at(7.2, 0.4), q)
        for k, (x, z) in enumerate(((-0.47, 7.48), (0.47, 7.48), (-0.42, 6.92), (0.42, 6.92))):
            if (i * 5 + k * 3) % 4:         # one place in four is still free
                L.meal(m, q @ np.array([x, 0.8, z]), a if z > 7.2 else a + 180, i * 3 + k, ("#C07A55", "#7E9A62", "#4F6A74")[(i + k) % 3])
        if i % 3 == 1:
            L.table_lantern(m, at(7.2, 0.8), 0)
        elif i % 3 == 2:
            m.box("timber_pale", (0.42, 0.018, 0.2), at(7.2, 0.809), q, bevel=0.005)
            L.loaf(m, at(7.2, 0.818), a + 8, 0.28)
        else:
            L.clay_pot(m, at(7.2, 0.8), 0, 0.05, 0.09, "flower", i)
        if i % 4 == 2:
            p.point(f"seat_table_{i // 4 + 1}", "seat", at(9.1, 0), 1.3, yaw=a)
    p.put("lg_pond", (5.9, 0, 6.2), 40, 0.72)
    put_stall(p, (-15.7, 0, 0), 90)
    p.point("term_shop", "terminal", (-14.3, 0, 0), 1.8, label="Kitchen")
    p.put("pr_terminal", (3.6, 0, 16.6), 200)
    p.point("term_jobs", "terminal", (3.3, 0, 15.6), 1.6, label="Job board")
    for i in range(3):
        p.light(ry(120 * i + 30) @ np.array([0, 8.5, 9]), "#FFE2B0", 13.0, 22, shadow=i == 0, far=250)
    for i in range(20):
        L.wall_lamp(m, ry(18 * i + 9) @ np.array([0, 2.3, (R + 0.12) / math.cos(math.pi / N) - 0.18]), 18 * i + 189)
    # link and sleeping dome
    k = ld.tunnel(Mesh(), 4, LINK, 1.5, 2.0, look="glass")
    k.box("steel_dark", (4.3, 0.4, LINK + 0.4), (0, -0.205, 0), bevel=0).collide((4.3, 0.4, LINK + 0.4), (0, -0.2, 0))
    k.box("timber_pale", (4.0, 0.022, LINK - 0.09), (0, 0.006, 0), bevel=0.004)
    for z in (-3, 3):
        L.batten(k, (0, 3.02, z), 90, 2.4, 0.46, 0.2, 1)
    p.light((R + 0.24 + LINK / 2, 2.85, 0), "#FFE2B8", 2.6, 9, shadow=True, far=80)
    m.merge(k, (R + 0.24 + LINK / 2, 0, 0), ry(90))
    s = np.array([SX, 0, 0.0])
    ld.disc(m, "timber_pale", RS + 0.26, NS, 0.0, 0.4, at=s)
    ld.ring_wall(m, RS, NS, H, doors=(9,), at=s)
    ld.dome(m, RS + 0.1, 7.0, H + 0.2, at=s)
    ld.bowl(m, RS, 3.6, 1.6, seed=3, at=s)
    m.collide((12, 4, 12), s - [0, 2.5, 0])
    for j, i in enumerate((0, 1.5, 3, 4.5, 6)):
        q = ry(30 * i)
        p.put("ld_bunk", s + q @ np.array([0, 0, RS - 0.95]), 30 * i + 180)
        p.point(f"bed_{j + 1}", "bed", s + q @ np.array([0, 0, RS - 2.0]), 1.3, label="Sleep")
        p.put("lg_planter", s + ry(30 * i + 22) @ np.array([0, 0, RS - 0.8]), 30 * i + 22) if j < 4 else None
    L.round_rug(m, s, 0, 2.7, "#5F7F86", "#C9D2B8", 64)
    L.tree_ring(m, 1.15, 0.45, s, seed=6)
    put_plant(p, "lg_tree_slim", s + [0, 0.4, 0], 0, 0.95)
    p.light(s + [0, 5.5, 1.5], "#FFC98A", 6.0, 14, far=150)
    p.own_mesh("building", m)
    p.probe((0, 8, 0), (41, 18, 41), "#B7B6A4", 0.8)
    p.probe(s + [0, 4.5, 0], (18.6, 10.4, 18.6), "#B5A68E", 0.7)
    p.volume("gravity_station", "gravity", (9.5, 8, 14), (84, 19, 98), (0, -9.81, 0))
    p.volume("interior_great", "interior", (0, 9, 0), (2 * R, 19, 2 * R))
    p.volume("interior_sleep", "interior", s + [0, 5, 0], (2 * RS, 11, 2 * RS))
    p.volume("interior_link", "interior", (R + LINK / 2, 1.8, 0), (LINK + 1, 3.8, 4))
    p.volume("interior_airlock", "interior", (0, 2, z0 + PORCH / 2), (5, 4.2, PORCH))
    p.volume("pad_1", "pad", (0, 15, PZ), (36, 30, 36))
    p.volume("high_table_nofly", "nofly", (0, -10, 0), (110, 110, 110))
    p.spawn("arrive_1", (0, 0.05, z0 + PORCH + 2.6), 0)
    p.spawn("pad_1", (0, 0.05, PZ), 0)
    p.spawn("npc_cook", (-16.7, 0.05, 0), 270)
    p.view("outside", (-62, 22, 92), (2, -10, 0), 56)
    p.view("great", (1.5, 1.75, 17.2), (-1.5, 3.2, -4), 82)
    p.view("table", (-10.8, 1.75, 3.2), (-2, 1.2, -6.5), 80)
    p.view("sleep", s + [-6.8, 1.75, 1.2], s + [3, 1.7, -0.5], 88)
    return p
