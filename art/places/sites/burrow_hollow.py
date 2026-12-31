"""The Hollow: a rest stop inside a ball of ice. Not switched on.

Meant for the rings of Ondra. The middle was melted out into a round hall 40 m across, with a warm pool, a lantern,
and twelve doors to rooms on two levels. Storm crews shelter here.
Origin on the hall floor, in the middle. The way in and the pad are towards -Z.
"""
import math

import numpy as np

from ..burrow.common import *  # noqa: F403
from ..kit.mesh import Mesh, align_y, catenary, rx, ry, rz
from ..kit.place import Place
from ..kits import burrow as B
from ..kits.burrow import KIT as BURROW
from ..kits import props_burrow as pb
from ..kits.station import KIT as STATION

ICE = np.array([0.42, 0.68, 0.92])
R, UP = 20.0, 4.0        # hall radius and height of the gallery; the ball's middle is at UP
WALL = 19.0              # how far out the door panels stand
FACE = -35.0             # outside face of the ice at the pad


def spot(deg, r, y=0.0):
    """Point at an angle round the hall. 0 is the way in (-Z), and angles go towards +X."""
    a = math.radians(deg)
    return np.array([r * math.sin(a), y, -r * math.cos(a)])


@pb.thrift(0.0012, 0.0035)
def build():
    p = Place("burrow_hollow", [STATION, BURROW, B.GOODS])

    downs, ups = [40, 75, 110, 250, 285, 320], [22, 58, 94, 266, 302, 338]

    def f(q):
        d = ell(q, (0, 2, 3), (45, 39, 47)) + rough(q, 13, 24, 25) + 9 * np.abs(B.fbm(q / 11, 3, 26) - 0.5) - 1
        d = np.maximum(d, -slab(q, (-22, -3, -90), (22, 40, FACE + 0.35)))
        d = np.maximum(d, -np.maximum(np.linalg.norm(q - [0, UP, 0], axis=-1) + rough(q, 1.6, 3, 27) - R - 0.9, -0.3 - q[..., 1]))
        return d
    ice = Rock(f, (-56, -48, -56), (56, 50, 62))
    p.own_mesh("ice", ice.mesh(1.5, ICE, "white", 1.0, clear=[barrel(0, FACE + 2), barrel(0, -WALL - 2)],
                          bores=[(-e, WALL, WALL + 4, y) for y, ds in ((0, downs), (UP, ups)) for e in ds]), solid=False)
    ice.solids(p, 5, [((-34, -1, -40), (34, 27, 34))])
    ice.skin(p, 6.5, lambda q: (np.linalg.norm(q - [0, UP, 0], axis=1) > 31) & (q[:, 1] > -22), [((-20, -2, -90), (20, 13, FACE + 1))], sink=0.35)
    p.spawn("hall", (0, 0, -14), 180)
    k = 0
    m = Mesh()
    a = np.linspace(0, 2 * math.pi, 61)[:-1]
    ring = lambda r: np.column_stack([r * np.cos(a), r * np.sin(a)])
    m.prism("timber_pale", ring(20.4), 0.02, (0, -0.028, 0), holes=[ring(9)], bottom=False)
    m.prism("terrazzo", ring(9), 0.02, (0, -0.024, 0), holes=[ring(3.4)], bottom=False)
    m.collide((40, 0.4, 40), (0, -0.2, 0))
    # gallery
    n = 60
    for i in range(n):
        d = 360 / n * (i + 0.5)
        q = ry(180 - d)
        w = 2 * math.pi * 19.9 / n + 0.03
        # each run of boards is a wedge, so that no two lie in one another, and reaches into the ice
        t0, t1 = math.radians(d - 180 / n), math.radians(d + 180 / n)
        m.prism("timber", [(r * math.sin(t), -r * math.cos(t)) for r, t in ((16.45, t0), (20.95, t0), (20.95, t1), (16.45, t1))], 0.08, (0, UP - 0.08, 0), color=0.7 + 0.3 * B.noise3((i, 0.5, 4)))
        m.box("orange_panel" if i % 5 == 0 else "white_panel", (w * 0.84, 0.36, 0.14), spot(d, 16.45, UP - 0.12), q, bevel=0.02)
        m.collide((w + 0.1, 0.24, 4.4), spot(d, 18.6, UP - 0.12), q)
        if not 146 < d < 156:
            p.put("st_rail_2", spot(d, 16.55, UP), 180 - d, scale=(w * 0.42, 1, 1), solid=False)
            m.collide((w * 0.86, 1.1, 0.26), spot(d, 16.5, UP + 0.55), q)
        if i % 5 == 2:
            m.beam("timber_dark", spot(d, 16.6, 0), spot(d, 16.6, UP - 0.1), 0.24)
            m.collide((0.26, 4, 0.26), spot(d, 16.6, 2))
    for i in range(120):  # wall between the doors
        for y0, open_at in ((0, downs + [0]), (UP, ups)):
            if min(abs((3 * i - o + 180) % 360 - 180) for o in open_at) > 5:
                m.collide((1.15, 3.9, 0.6), spot(3 * i, 20.85 if y0 else 20.65, y0 + 1.95), ry(180 - 3 * i))
    # stair to the gallery, along a chord on the far side
    top = spot(153, 15.7, 0)
    p.put("st_stair_4", top - [5.1, 0, 0], -90, scale=(1, 1, 1.0625))
    for z in (-0.85, 0.85):
        m.collide((6.7, 1.3, 0.3), top + [-2.45, 2.95, z], rz(math.degrees(math.atan2(4.0, 5.1))))
    e = top + [0.75, UP, 0.3]
    m.box("timber", (2.0, 0.08, 2.6), e - [0, 0.047, 0], bevel=0)
    m.collide((2.0, 0.24, 2.6), e - [0, 0.12, 0]).collide((0.3, 1.1, 2.6), e + [1.0, 0.55, -0.3]).collide((2.0, 1.1, 0.3), e + [0, 0.55, -1.3])
    p.put("st_rail_2", e + [1.0, 0, -0.1], 90, scale=(1.2, 1, 1), solid=False).put("st_rail_2", e + [0, 0, -1.3], 0, solid=False)
    # doors and rooms
    for lv, (y, ds) in enumerate(((0, downs), (UP, ups))):
        for i, d in enumerate(ds):
            yaw = 180 - d  # local +Z looks to the middle
            wall(m, 4.0, 3.7, [(0, 0)], ry(-d), spot(d, WALL, y), "white", ICE * 0.95)
            for c, size in (((-2.05, 1.85, -1.24), (0.08, 3.7, 1.7)), ((2.05, 1.85, -1.24), (0.08, 3.7, 1.7)), ((0, 3.7, -1.24), (4.18, 0.08, 1.7)), ((0, -0.1, -1.24), (4.18, 0.14, 1.7))):
                m.box("white", size, spot(d, WALL, y) + ry(-d) @ np.array(c), ry(-d), bevel=0, color=ICE * 0.95)  # and back to the ice behind it
            p.put("bw_tunnel_2", spot(d, WALL + 1.2, y), yaw)
            m.box("black", (4.6, 0.05, 5.0), spot(d, WALL + 1.4, y) - [0, 0.24, 0], ry(-d), bevel=0)  # so that no joint in the floor shows the sky
            k += 1
            family_room(p, spot(d, WALL + 5.2, y), -d, k, (f"bed_{2 * k - 1}", f"bed_{2 * k}"))
            doorway(p, f"door_room_{k}", spot(d, WALL + 1.2, y), -d, ("sign_green", "orange_panel", "blue_grey", "yellow")[k % 4], f"ROOM {k}")
    wall(m, 4.0, 3.7, [(0, 0)], ry(0), (0, 0, -WALL), "white", ICE * 0.95)
    lock(p, "lock_in", (0, 0, -WALL - 2))
    tunnel_run(p, (0, FACE + 4), (0, -WALL - 4))
    lock(p, "lock_out", (0, 0, FACE + 2))
    # pool, benches and a lantern
    # a knee-deep pool: worn stone round the edge to sit on, tiles inside, four lamps under the water
    m.lathe("terrazzo", [(4.0, 0), (4.0, 0.36), (4.06, 0.38), (4.06, 0.44), (4.03, 0.47), (3.36, 0.47), (3.33, 0.44), (3.33, 0.38), (3.4, 0.36)], seg=96, crease=40)
    m.lathe("tile_white", [(3.4, 0.38), (3.4, 0.004), (0, 0.004)], seg=96, color=(0.42, 0.85, 0.86))
    for i in range(4):
        q = ry(90 * i + 45)
        m.lathe("steel_clean", [(0.13, 0), (0.13, 0.02), (0.1, 0.03)], q @ np.array([3.4, 0.17, 0]), q @ rz(90), seg=28, crease=30, color="#C9A25A")
        m.cyl("screen_lit", 0.1, 0.015, q @ np.array([3.4, 0.17, 0]), q @ rz(90), seg=24, color=(0.5, 0.95, 1.0))
    a_ = np.linspace(0, 2 * math.pi, 73)
    B.skin(m, "glass", np.stack([np.stack([x * np.cos(a_), 0.33 + 0.006 * np.sin(7 * a_ + 9 * x) + 0.004 * np.sin(17 * x), -x * np.sin(a_)], 1) for x in np.linspace(0.001, 3.39, 14)]), (0, 60, 0))
    for i in range(16):
        q = ry(22.5 * i)
        m.collide((1.7, 0.5, 0.7), q @ np.array([0, 0.25, 3.7]), q)
    for i in range(6):
        m.lathe("lamp_warm", [(0.02, -1.9 + 0.65 * i), (1.0 + 0.55 * math.sin(math.pi * (i + 0.5) / 6), -1.6 + 0.6 * i), (0.9 + 0.5 * math.sin(math.pi * (i + 1) / 6), -1.32 + 0.6 * i)][1:],
                (0, 13.5, 0), seg=28, color=0.35)
        m.lathe("timber_dark", [(1.02 + 0.5 * math.sin(math.pi * i / 6), -1.7 + 0.6 * i), (1.06 + 0.5 * math.sin(math.pi * i / 6), -1.6 + 0.6 * i)], (0, 13.5, 0), seg=28)
    m.rod("rubber", (0, 15.5, 0), (0, 26.0, 0), 0.03, seg=14)
    for i in range(10):
        d = 36 * i + 18
        c = catenary((0, 16.4, 0), spot(d, 21.4, 8.2), 1.6, 12)
        m.tube("rubber", c, 0.012, 8)
        for j in (4, 7, 10):
            p.put("bw_lamp", c[j], d)
    for i, d in enumerate((25, 62, 98, 135, 180, 225, 262, 298, 335)):
        at = spot(d, 10.6)
        if i % 3 == 1:
            pb.planter(m, at, 50 * i, 0.62, 0.72, 1.75, i, 46, ("#A65E3C", "#4B6076", "#4F7566")[i // 3])
            m.collide((1.2, 1.1, 1.2), at + [0, 0.55, 0])
        else:
            p.put("bw_table_4" if i % 2 else "bw_table_4b", at, 180 - d)
            p.put("bw_bench_4", at + spot(d, 0.95), 180 - d).put("bw_bench_4", at - spot(d, 0.95), 180 - d)
    for d in (168, 180, 192, 214, 226):  # lined wall behind the kitchen and the stores counter
        wall(m, 4.02, 3.7, [], ry(-d), spot(d, WALL), "white", ICE * 0.95)
    p.own_mesh("hall", m)
    p.put("bw_range_3", spot(180, WALL - 0.03), 180)
    p.put("bw_shelves", spot(192, WALL - 0.05), -192).put("bw_sink", spot(168, WALL - 0.05), -168)
    p.put("bw_terminal", spot(15, 17.6), -15).put("bw_counter", spot(214, 17.1), -214).put("bw_shelves_b", spot(214, WALL - 0.05), -214)
    p.light((0, 12.6, 0), "#FFE2BE", 16, 27, shadow=True, far=90)
    p.light((0, 1.2, 0), "#6FD8E8", 5, 9, far=60)
    for d in (30, 90, 150, 210, 270, 330):  # cold light behind the ice, over the gallery
        p.light(spot(d, 15, 10.5), "#8FC4FF", 5, 11, far=80)
    for d in (45, 135, 225, 315):
        p.light(spot(d, 16.0, 2.9), WARM_LIGHT, 2.6, 10, far=60)
        for e in (-9, 9):
            p.put("bw_lamp", spot(d + e, 17.4, UP - 0.08), d)
    p.probe((0, 11, 0), (41, 27, 41), "#9A9AA0", 0.5)
    under = Mesh()  # in strips, or its corners would come out of the ice
    for z in (-34.9, *range(-31, 34, 4)):
        w = math.sqrt(38.5 ** 2 - max(abs(z), abs(z + 4)) ** 2)
        under.box("black", (2 * w, 0.05, 4), (0, -0.45, z + 2), bevel=0, skip="-x+x-z+z")
    under.box("black", (6, 0.05, 6), (0, -0.52, -34.5), bevel=0, skip="-x+x-z+z")  # below the sill of the outer lock
    p.own_mesh("underfloor", under, solid=False, shadow=False)
    # pad on a girder frame in front of the ice
    pad(p, 0, FACE - 22)
    for x in (-16, 16):
        rails(p, (x, FACE - 43.75), (x, FACE - 0.25))
    rails(p, (-16, FACE - 43.75), (16, FACE - 43.75))
    o = Mesh()
    wall(o, 40, 12, [(0, 0)], ry(180), (0, 0, FACE), "white", ICE * 0.9)
    o.text("steel_dark", "THE HOLLOW", 1.1, (0, 4.6, FACE - 0.01), ry(180), 0.03, B.SERIF, track=0.08)
    for x in (-12, 0, 12):
        o.beam("steel_dark", (x, -0.9, FACE - 43), (x, -0.9, FACE + 1), 0.6, 0.6)
        o.beam("steel", (x, -1.2, FACE - 32), (x * 0.8, -15, FACE + 9), 0.5)
    for i in range(6):
        o.box("steel_dark", (32, 0.5, 0.4), (0, -0.7, FACE - 2 - 8 * i), bevel=0)
    p.own_mesh("front", o)
    p.put("bw_fuel_post", (13.2, 0, FACE - 6), -90).put("pr_workbench_b", (-11, 0, FACE - 1.1), 180)
    p.put("bw_wall_lamp", (0, 7, FACE), 180).put("bw_lamp_post", (-16.6, 0, FACE - 34), 90).put("bw_lamp_post", (16.6, 0, FACE - 34), -90)
    for x, y, z in ((0, 7, FACE - 4), (-14, 6, FACE - 34), (14, 6, FACE - 34)):
        p.light((x, y, z), "#FFE0B5", 7, 26, far=300)
    for x, z in ((-20, 10), (18, 22), (6, -14)):
        ice.stand(p, "ex_bw_mast", (x, 80, z), (0, -1, 0), 1.0, lean=(x / 40, 1, 0))
    ice.stand(p, "ex_dish", (10, 80, 4), (0, -1, 0), 1.0, lean=(0.3, 1, -0.4))
    p.point("term_fuel", "terminal", (12.2, 0, FACE - 6), 1.6, label="Fuel").point("term_repair", "terminal", (-11, 0, FACE - 2.1), 1.6, label="Repair")
    p.point("term_jobs", "terminal", spot(15, 16.8), 1.6, label="Jobs").point("term_shop", "terminal", spot(214, 16.2), 1.8, label="Stores")
    p.volume("gravity_pad", "gravity", (0, 6, FACE - 21), (34, 13, 46), (0, -9.81, 0)).volume("gravity_in", "gravity", (0, 4.4, 0), (68, 9.4, 71), (0, -9.81, 0))
    p.volume("interior_hall", "interior", (0, 11, 2), (68, 27, 60)).volume("interior_passage", "interior", (0, 1.6, -27), (4, 3.4, 8.6))
    p.view("outside", (60, 34, -118), (0, 2, -20), 56).view("hall", (-3, 1.8, -17.6), (2, 6.5, 6), 88).view("gallery", spot(200, 17.6, UP + 1.75), spot(10, 12, 3), 85)
    p.view("pad", (-7, 1.8, FACE - 32), (1, 5, FACE), 75)
    return p
