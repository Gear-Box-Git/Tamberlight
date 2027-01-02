"""The Listener: a relay and listening post. Not switched on.

One 56 m dish fills a crater in the top of a rock in the Grindstone. The people who mind it live under the rim.
Stairs climb 12 m through the rock to a walk that goes all the way round the dish.
Origin on the landing terrace, at the foot of the rock face. The pad is towards -Z, the dish towards +Z.
"""
import math

import numpy as np

from ..burrow.common import *  # noqa: F403
from ..kit.mesh import Mesh, align_y, catenary, rx, ry, rz
from ..kit.place import Place
from ..kits import burrow as B
from ..kits.burrow import KIT as BURROW
from ..kit.screens import page
from ..kits import props as pp
from ..kits import props_burrow as pb
from ..kits.station import KIT as STATION

MID, RIM, R = np.array([0, 0, 46.0]), 12.0, 28.0     # dish: middle on plan, height of the walk, radius
SPH = (R * R + 81) / 18                              # radius of the sphere that a 9 m deep dish is cut from


def dish_y(r):
    return RIM - 9 + SPH - np.sqrt(np.maximum(SPH ** 2 - np.asarray(r) ** 2, 0))


@pb.thrift(0.0012, 0.0035)
def build():
    p = Place("burrow_listener", [STATION, BURROW, B.GOODS])

    def f(q):
        r = np.hypot(q[..., 0] - MID[0], q[..., 2] - MID[2])
        d = ell(q, (0, -14, 26), (68, 42, 80)) + rough(q, 20, 30, 15) + 12 * np.abs(B.fbm(q / 14, 3, 16) - 0.5) - 2
        d = np.minimum(d, slab(q, (-28.5, -12, 0.9), (-14, 17, 30), 3.0) + rough(q, 2.5, 5, 17))  # shoulder round the trench
        d = np.maximum(d, -slab(q, (-120, -0.6, -90), (120, 70, 0.4)))
        d = np.maximum(d, -np.maximum(r - 34, RIM - 0.4 - q[..., 1]))
        d = np.maximum(d, -np.maximum(r - (R + 1.5), dish_y(r) - 1.5 - q[..., 1]))
        return np.maximum(d, -slab(q, (-23.7, RIM - 1.9, 4.5), (-17.1, 40, 24)))
    rock = Rock(f, (-86, -66, -64), (86, 44, 116))
    p.own_mesh("rock", rock.mesh(2.2, clear=[barrel(0, 2), barrel(-13.2, 8, "x", RIM, 4.9)]), solid=False)
    rock.solids(p, 6, [((-20, -2, -60), (20, 10, 1)), ((-22, -1, -2), (18, 6, 22)), ((-19, -1, 3), (-5, 17, 13)), ((-24, 11, 4), (-17, 20, 30)), ((-35, 11, 11), (35, 40, 81))])
    rock.skin(p, 6.5, lambda q: (q[:, 1] > -14), [((-19, -2, -50), (19, 10, 1)), ((-24, 10, 3), (-13, 17, 30)), ((-34, 2, 12), (34, 20, 80))], sink=0.3)
    p.spawn("home", (0, 0, 16.6), 0)
    underfloor(p, -14, 15, 0.5, 21)
    pad(p, 0, -22)
    for x in (-16, 16):
        rails(p, (x, -43.75), (x, -0.25))
    rails(p, (-16, -43.75), (16, -43.75))
    m = Mesh()
    wall(m, 36, 8, [(0, 0)], ry(180), (0, 0, 0))
    m.text("white", "THE LISTENER", 0.8, (0, 4.3, -0.01), ry(180), 0.03, B.SERIF, track=0.06)
    # walk round the dish
    n = 48
    w = 2 * math.pi * 32.8 / n + 0.05
    for i in range(n):
        q = ry(360 / n * i)
        c = MID + q @ np.array([31, RIM, 0])
        m.box("grating", (3.4, 0.04, w), c - [0, 0.02, 0], q, bevel=0)
        m.box("orange_panel" if i % 6 == 0 else "steel_dark", (0.2, 0.4, w), MID + q @ np.array([29.3, RIM - 0.206, 0]), q, bevel=0)
        m.collide((3.6, 0.3, w + 0.2), c - [0, 0.15, 0], q)
        p.put("st_rail_2", MID + q @ np.array([29.5, RIM, 0]), 360 / n * i + 90, scale=(w / 2, 1, 1), solid=False)
        m.collide((0.3, 1.1, w), MID + q @ np.array([29.45, RIM + 0.55, 0]), q)
        if i % 4 == 0:
            c = MID + q @ np.array([32.4, RIM, 0])  # knee-high lamp posts with a cap that keeps the light down
            m.lathe("steel_dark", [(0.11, 0), (0.11, 0.03), (0.055, 0.05), (0.055, 1.18), (0.075, 1.2), (0.075, 1.23)], c, seg=24, crease=30)
            m.lathe("lamp_warm", [(0.05, 1.23), (0.05, 1.36)], c, seg=20, color=0.6)
            m.collide((0.2, 1.4, 0.2), c + [0, 0.7, 0])
            p.light(c + q @ np.array([-0.5, 1.2, 0]), WARM_LIGHT, 1.4, 6.5, far=70)
            for e in range(4):
                m.rod("steel_dark", c + ry(90 * e) @ np.array([0.066, 1.22, 0]), c + ry(90 * e) @ np.array([0.066, 1.38, 0]), 0.007, seg=8)
            m.lathe("orange_panel", [(0.075, 1.36), (0.14, 1.345), (0.145, 1.36), (0.08, 1.42), (0, 1.44)], c, seg=28, crease=30)
    for i in range(3 * n):  # keep people on the walk, except where the trench comes in
        q = ry(120 / n * i)
        c = MID + q @ np.array([33.2, RIM + 2.5, 0])
        if not (-23 < c[0] < -17.8 and c[2] < 46):
            m.collide((0.6, 5, w / 3 + 0.1), c, q)
    for i in range(n):  # and a rail to see, wherever the rock beside the walk is low
        q = ry(360 / n * i)
        c = MID + q @ np.array([32.62, RIM, 0])
        if not (-24 < c[0] < -17 and c[2] < 47) and min(f(c + [0, h, 0]) for h in (0.6, 1.1)) > 0.1:
            p.put("st_rail_2", c, 360 / n * i + 90, scale=(w / 2, 1, 1), solid=False)
            m.collide((0.1, 1.1, w), c + [0, 0.55, 0], q)
    for z in (15.5, 18.6):  # the open side of the trench
        p.put("st_rail_2", (-17.25, RIM, z), 90, scale=(1.55, 1, 1), solid=False)
    # the dish: gores of pale panels
    g = 40
    for i in range(g):
        a0, a1 = 2 * math.pi * i / g + 0.006, 2 * math.pi * (i + 1) / g - 0.006
        rr = np.array([1.5, 7, 13, 19, 24, 28.6])
        s = np.stack([np.stack([MID[0] + rr * math.cos(a), dish_y(rr) + 0.05, MID[2] + rr * math.sin(a)], 1) for a in (a0, (a0 + a1) / 2, a1)])
        B.skin(m, "white_panel" if i % 7 else "wall_panel", s, MID + [0, 60, 0], 0.8 + 0.2 * B.noise3((i, 2.5, 1)))
    m.lathe("steel_dark", [(28.7, dish_y(28.7) - 0.4), (28.7, RIM + 0.1), (28.4, RIM + 0.1), (28.4, dish_y(28.4))], MID, seg=80)
    m.collide((40, 1, 40), MID + [0, RIM - 9, 0])
    # receiver on three cables
    hub = MID + [0, RIM + 21, 0]
    m.lathe("white_panel", [(0, -3.2), (1.0, -3.0), (2.2, -0.4), (2.4, 0), (2.4, 1.6), (0, 1.9)], hub, seg=48)
    m.box("orange_panel", (5.2, 0.5, 5.2), hub + [0, 1.4, 0], bevel=0.08)
    m.sphere("lamp_red", 0.35, hub + [0, 2.4, 0], seg=20, rings=10)
    m.collide((5.2, 5, 5.2), hub)
    for i in range(3):
        q = ry(120 * i + 90)
        foot = MID + q @ np.array([35.5, RIM, 0])
        top = foot + [0, 27, 0]
        for sx in (-1.6, 1.6):
            m.beam("steel", foot + q @ np.array([0, -2, sx]), top, 0.45)
        for k in range(1, 8):
            t = 1 - k / 8
            y = foot + [0, 27 * k / 8, 0]
            m.beam("steel", y + q @ np.array([0, 0, -1.6 * t]), y + q @ np.array([0, 0, 1.6 * t]), 0.2)
        for o in (-1.6, 1.6):
            m.tube("steel_bright", catenary(top, hub + q @ np.array([2.3, 1.4, o]), 0.9, 12), 0.09, 12)
        m.tube("steel_bright", catenary(top, foot + q @ np.array([14, 3, 0]), 0.6, 8), 0.09, 12)
        m.sphere("lamp_red", 0.35, top + [0, 0.4, 0], seg=20, rings=10)
    # trench from the upper lock to the walk
    m.box("grating", (7.4, 0.3, 20.6), (-20.4, RIM - 0.158, 13.7), bevel=0, solid=True)
    for x in (-22.75, -18.1):
        m.box("yellow", (0.12, 0.006, 17.6), (x, RIM - 0.004, 14.4), bevel=0, skip="-y")
    m.collide((2.0, 6, 0.6), (-22.9, RIM + 3, 5.4), ry(45))
    m.collide((0.4, 6, 18), (-23.8, RIM + 3, 14.0)).collide((0.4, 6, 8.6), (-17.0, RIM + 3, 15.8)).collide((6.8, 6, 0.4), (-20.4, RIM + 3, 4.4))
    wall(m, 7.6, 7.0, [(0, 0)], ry(-90), (-17.8, RIM, 8.0))
    p.put("bw_wall_lamp", (-17.8, RIM + 4.4, 8.0), -90)
    m.box(B.STONE, (0.5, 2.0, 7.6), (-17.45, RIM - 1.3, 8.0), bevel=0, color=0.5)
    p.own_mesh("dish", m)
    # rooms
    lock(p, "lock", (0, 0, 2))
    p.put("bw_node_4", (0, 0, 8)).put("bw_tunnel_2", (-5, 0, 8), 90).put("bw_tunnel_2", (5, 0, 8), 90).put("bw_tunnel_2", (0, 0, 13))
    family_room(p, (0, 0, 17), 180, 2, ("bed_1", "bed_2"))
    p.put("bw_room_8", (10, 0, 8), -90)
    stairwell(p, "stairs", (-9.9, 0, 8), 90, 3)
    lock(p, "rim_lock", (-15.82, RIM, 8), 90)  # its floor just behind the face of the stairwell
    q = Mesh()
    shows = ("burrow_log", "burrow_sky", "burrow_relay", "burrow_dish", "burrow_power")
    for i in range(5):  # the listening desk: a curve of receivers round one chair
        t = math.radians(-56 + 28 * i)
        d = np.array([math.cos(t), 0, math.sin(t)])
        o, r = np.array([10.2, 0, 8]) + 2.5 * d, ry(math.degrees(math.atan2(-d[0], -d[2])))
        at = lambda x, y, z: o + r @ np.array([x, y, z], float)  # +z towards the chair
        w = Mesh()
        w.prism("timber", [(-0.52, 0.375), (0.52, 0.375), (0.715, -0.375), (-0.715, -0.375)], 0.045, (0, 0.735, 0))
        w.box("timber_dark", (1.02, 0.06, 0.022), (0, 0.705, 0.355), bevel=0.004)
        for s_ in (-1, 1):
            w.box("sign_green", (0.05, 0.735, 0.56), (s_ * 0.52, 0.367, -0.05), ry(-14 * s_), bevel=0.006)
        w.box("sign_green", (1.1, 0.735, 0.03), (0, 0.367, -0.3), bevel=0.004)
        # receiver: a case with a screen above and tuning gear below
        w.box("steel_dark", (1.08, 0.72, 0.24), (0, 1.14, -0.2), rx(-6), bevel=0.012)
        f = np.array([0, 1.14, -0.2])
        k = lambda x, y, z: f + rx(-6) @ np.array([x, y, z], float)
        w.box("timber", (1.12, 0.03, 0.27), k(0, 0.37, 0), rx(-6), bevel=0.006)
        for s_ in (-1, 1):
            w.box("timber", (0.025, 0.75, 0.27), k(s_ * 0.55, 0, 0), rx(-6), bevel=0.006)
        page(w, shows[i], (0.86, 0.42), k(0, 0.115, 0.1215), rx(-6))
        for s_ in (-1, 1):
            w.box("steel_satin", (0.018, 0.47, 0.012), k(s_ * 0.442, 0.115, 0.125), rx(-6), bevel=0.003)
            w.box("steel_satin", (0.90, 0.018, 0.012), k(0, 0.115 + s_ * 0.225, 0.125), rx(-6), bevel=0.003)
        w.box("steel_satin", (1.0, 0.18, 0.006), k(0, -0.235, 0.122), rx(-6), bevel=0.002)
        for n_, x in enumerate((-0.38, -0.12, 0.14)):
            q2 = rx(-6) @ rx(90)
            w.lathe("steel_clean", [(0.05, 0), (0.05, 0.004), (0, 0.004)], k(x, -0.235, 0.125), q2, seg=32, color="#C9A25A", crease=30)
            w.lathe("plastic", [(0.036, 0.004), (0.034, 0.028), (0.03, 0.032), (0, 0.032)], k(x, -0.235, 0.125), q2, seg=28, color="#1E1E1F", crease=40)
            w.box("plastic", (0.004, 0.026, 0.002), k(x, -0.235, 0.1575) + rx(-6) @ (rz(30 * n_ - 40 + 17 * i) @ np.array([0, 0.018, 0])), rx(-6) @ rz(30 * n_ - 40 + 17 * i), bevel=0, color="#E4DDD2")
            for e in range(11):
                g_ = math.radians(-130 + 26 * e)
                w.box("plastic", (0.002, 0.009, 0.001), k(x + 0.06 * math.sin(g_), -0.235 + 0.06 * math.cos(g_), 0.1255), rx(-6) @ rz(-math.degrees(g_)), bevel=0, color="#1E1E1F")
        for e in range(3):
            w.cyl("steel_clean", 0.008, 0.02, k(0.29 + 0.06 * e, -0.2, 0.125), rx(-6) @ rx(90 + (18 if (e + i) % 2 else -18)), seg=12)
            w.sphere(("lamp_green", "pane_amber", "pane_amber")[(e + i) % 3], 0.009, k(0.29 + 0.06 * e, -0.28, 0.126), seg=12, rings=8, color=0.4)
        w.collide((1.24, 1.5, 0.5), (0, 0.75, -0.14)).collide((1.1, 0.78, 0.75), (0, 0.39, 0))
        y = 0.78
        if i == 2:  # keys, and the phones hung on their hook
            w.box("plastic", (0.44, 0.02, 0.15), (0, y + 0.01, 0.2), bevel=0.005, color="#3A3E41")
            for e in range(13):
                for h in range(4):
                    w.box("plastic", (0.026, 0.008, 0.026), (-0.186 + 0.031 * e, y + 0.024, 0.15 + 0.032 * h), bevel=0.002, color="#B5602F" if (e, h) == (0, 0) else "#C9C0AF")
        if i == 1:
            pp.clipboard(w, (-0.1, y, 0.16), 12, "bur_heard")
            pp.mug(w, (0.33, y, 0.2), 60, "#2F5A5C")
        if i == 3:
            ring = [(0.1 + 0.075 * math.sin(g_), y + 0.035 + 0.02 * math.cos(g_), 0.17 + 0.09 * math.cos(g_)) for g_ in np.linspace(-2.2, 2.2, 15)]
            w.tube("steel_satin", ring, 0.006, 10)
            for e in (ring[0], ring[-1]):
                w.lathe("leather", [(0, 0), (0.036, 0.002), (0.042, 0.014), (0.036, 0.028), (0.014, 0.03)], (e[0], y + 0.001, e[2]), seg=24)
                w.lathe("plastic", [(0.034, 0.028), (0.03, 0.044), (0, 0.047)], (e[0], y + 0.001, e[2]), seg=24, color="#1E1E1F")
            pb.tubes(w, "rubber", [(ring[0][0], y + 0.03, ring[0][2]), (-0.05, y + 0.01, 0.2), (-0.2, y + 0.006, 0.1), (-0.3, y + 0.006, -0.05), (-0.28, y + 0.05, -0.085)], 0.004, 8)
        if i == 0:
            pb.reading_lamp(w, (0.42, y + 0.12, 0.05), 0)
            w.box("steel_dark", (0.05, 0.16, 0.02), (0.42, y + 0.07, 0.04), bevel=0.004)
            pp.clipboard(w, (-0.12, y, 0.16), -9, "bur_listen")
        pb.grain(w)
        q.merge(w, o, r)
    # chart of the sky above it, hung on the wall, with a brass pin for every voice they have heard
    X = 13.955
    q.box("timber", (0.05, 1.7, 5.4), (X, 2.6, 8), bevel=0.012)
    q.box("cloth", (0.02, 1.5, 5.2), (X - 0.025, 2.6, 8), bevel=0, color=(0.05, 0.07, 0.12))
    g = np.random.default_rng(9)
    for i in range(90):
        c = (X - 0.035, 2.6 + g.uniform(-0.7, 0.7), 8 + g.uniform(-2.5, 2.5))
        if i % 3 == 0:
            q.rod("steel_clean", c, np.add(c, (-0.012, 0, 0)), 0.0016, seg=6)
            q.sphere("enamel", 0.008, np.add(c, (-0.014, 0, 0)), seg=12, rings=8, color=("#C9A25A", "#B5602F", "#E4DDD2")[i % 9 // 3])
        else:
            q.cyl("paint_white", 0.004 + 0.004 * g.random(), 0.0006, c, rz(90), seg=10)
    for r0 in (0.3, 0.52, 0.7):
        q.tube("gold_foil", [(X - 0.036, 2.6 + r0 * math.sin(a), 8 + 1.9 * r0 / 0.52 * 0.6 * math.cos(a)) for a in np.linspace(0, 2 * math.pi, 73)], 0.003, 6, caps=False)
    for z in (-1, 1):
        q.box("steel_clean", (0.012, 0.05, 0.03), (X - 0.03, 3.42, 8 + 2.3 * z), bevel=0.003, color="#C9A25A")
    pb.grain(q)
    p.own_mesh("desk", q)
    p.put("bw_chair", (10.9, 0, 8.0), 90).put("bw_shelves_b", (9.2, 0, 4.05), 0).put("bw_shelves_home", (9.2, 0, 11.95), 180)
    room_lamp(p, "bw_room_8", (10, 0, 8), -90, 0, 1.2)
    p.put("bw_hooks_2", (2.75, 0, 4.0), 0).put("bw_table_2", (2.85, 0, 11.0), 0).put("bw_chair", (2.6, 0, 10.1), 0)
    room_lamp(p, "bw_node_4", (0, 0, 8))
    n = Mesh()  # the hall between the four arches
    h = Walls(p, n, (0, 0, 8), 4.0)
    h.boards("wens", OCHRE, 2.35, 1.0, arches="wens")
    h.quilt("n", -3.15, 1.95, 1.2, 1.3, 2)
    h.fix(pb.sampler, "w", -3.15, 1.75, 1)
    h.board("w", 3.15, ["b_listen", "b_find", "b_map"])
    h.fix(pb.clock, "e", -3.15, 2.1, hour=4, minute=20)
    h.sheet("e", -3.15, "burrow", "b_year", 1.5)
    h.fix(pb.reading_shelf, "e", 3.1, 1.6, 4)
    h.herbs("s", 3.15, 2, 2)
    h.quilt("s", -3.15, 1.95, 1.2, 1.1, 5)
    for x, z, seed in ((-3.45, 4.6, 5), (-3.45, 11.4, 8)):
        pb.planter(n, (x, 0, z), 0, 0.22, 0.38, 0.5, seed)
        n.collide((0.5, 0.9, 0.5), (x, 0.45, z))
    p.own_mesh("hall_walls", n, far=45, indoors=True)
    p.put("pr_crate_teal", (-13.05, 0, 9.05), 4).put("pr_crate_white", (-13.05, 1.25, 9.05), -6)
    p.put("bw_rug", (0, 0, 8))
    p.light((0, 3.1, 8), WARM_LIGHT, 3.2, 9, shadow=True, far=50).light((10, 3.0, 8), WARM_LIGHT, 2.4, 8, far=50)
    for x, y, z in ((0, 6.5, -4), (-14, 6, -34), (14, 6, -34)):
        p.light((x, y, z), "#FFE0B5", 7, 26, far=300)
    p.light((-18.9, RIM + 4.2, 8.0), "#FFE0B5", 5, 16, far=300)  # the lamp over the rim lock
    p.put("bw_wall_lamp", (0, 6.4, 0), 180).put("bw_lamp_post", (-16.6, 0, -34), 90).put("bw_lamp_post", (16.6, 0, -34), -90)
    p.light(hub + [0, -4, 0], "#FFE6C8", 16, 46, spot=52, aim=(0, -1, 0), far=500)
    p.probe((0, 2.2, 8), (8.4, 5, 8.4), "#A08468", 0.45).probe((10, 2.2, 8), (8.4, 5, 8.4), "#A08468", 0.4)
    p.put("bw_fuel_post", (13.2, 0, -6), -90).put("pr_workbench_b", (-10, 0, -1.0), 180).put("pr_locker", (-13, 0, -0.27), 180)
    for x, z in ((-46, 40), (46, 30), (40, 72), (-38, 76)):
        rock.stand(p, "ex_dish", (x, 60, z), (0, -1, 0), 0.8, lean=(x / 60, 1, -0.4))
    for x, z in ((-52, 20), (54, 50), (-20, 92)):
        rock.stand(p, "ex_bw_mast", (x, 60, z), (0, -1, 0), 1.0, lean=(x / 90, 1, 0))
    p.point("term_fuel", "terminal", (12.2, 0, -6), 1.6, label="Fuel").point("term_repair", "terminal", (-10, 0, -2), 1.6, label="Repair")
    p.point("term_relay", "terminal", (10.6, 0, 8), 1.6, label="Relay")
    p.volume("gravity_pad", "gravity", (0, 6, -21), (34, 13, 46), (0, -9.81, 0)).volume("gravity_in", "gravity", (-2, 2.5, 10.5), (40, 6, 23), (0, -9.81, 0))
    p.volume("gravity_stairs", "gravity", (-11.8, 10.4, 8), (12.2, 10, 4.4), (0, -9.81, 0)).volume("gravity_rim", "gravity", (0, RIM + 1.5, 43), (68, 3.4, 76), (0, -9.81, 0))
    p.volume("interior_home", "interior", (-3, 2.5, 12), (36, 6, 16)).volume("interior_stairs", "interior", (-10, 10.4, 8), (8.2, 10, 4.4))
    p.view("outside", (-96, 66, -78), (0, 2, 24), 58).view("rim", (-24, RIM + 1.8, 26.4), (6, RIM + 7, 58), 82).view("pad", (-6, 1.8, -30), (0, 8, 4), 78)
    p.view("room", (7.4, 1.75, 9.3), (13.6, 1.5, 7.6), 80).view("stairs", (-7.0, 1.7, 7.6), (-13, 3.6, 8.4), 85)
    return p
