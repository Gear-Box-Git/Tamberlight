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
from ..kits.hangar import pot
from ..kits.station import KIT as STATION

MID, RIM, R = np.array([0, 0, 46.0]), 12.0, 28.0     # dish: middle on plan, height of the walk, radius
SPH = (R * R + 81) / 18                              # radius of the sphere that a 9 m deep dish is cut from


def dish_y(r):
    return RIM - 9 + SPH - np.sqrt(np.maximum(SPH ** 2 - np.asarray(r) ** 2, 0))


def build():
    p = Place("burrow_listener", [STATION, BURROW])

    def f(q):
        r = np.hypot(q[..., 0] - MID[0], q[..., 2] - MID[2])
        d = ell(q, (0, -14, 26), (68, 42, 80)) + rough(q, 20, 30, 15) + 12 * np.abs(B.fbm(q / 14, 3, 16) - 0.5) - 2
        d = np.maximum(d, -slab(q, (-120, -0.6, -90), (120, 70, 0.4)))
        d = np.maximum(d, -np.maximum(r - 34, RIM - 0.4 - q[..., 1]))
        d = np.maximum(d, -np.maximum(r - (R + 1.5), dish_y(r) - 1.5 - q[..., 1]))
        return np.maximum(d, -slab(q, (-23, RIM - 0.4, 5.5), (-17.8, 40, 24)))
    rock = Rock(f, (-86, -66, -64), (86, 44, 116))
    p.own_mesh("rock", rock.mesh(2.2), solid=False)
    rock.solids(p, 6, [((-20, -2, -60), (20, 10, 1)), ((-22, -1, -2), (18, 6, 22)), ((-19, -1, 3), (-5, 17, 13)), ((-24, 11, 4), (-17, 20, 30)), ((-35, 11, 11), (35, 40, 81))])
    p.spawn("home", (0, 0, 16.6), 0)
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
        m.box("orange_panel" if i % 6 == 0 else "steel_dark", (0.2, 0.4, w), MID + q @ np.array([29.3, RIM - 0.2, 0]), q, bevel=0)
        m.collide((3.6, 0.3, w + 0.2), c - [0, 0.15, 0], q)
        p.put("st_rail_2", MID + q @ np.array([29.5, RIM, 0]), 360 / n * i + 90, scale=(w / 2, 1, 1), solid=False)
        m.collide((0.3, 1.1, w), MID + q @ np.array([29.45, RIM + 0.55, 0]), q)
        if i % 4 == 0:
            m.box("steel_dark", (0.12, 1.3, 0.12), MID + q @ np.array([32.4, RIM + 0.65, 0]), q)
            m.box("lamp_warm", (0.16, 0.14, 0.16), MID + q @ np.array([32.4, RIM + 1.35, 0]), q, bevel=0.02)
    for i in range(3 * n):  # keep people on the walk, except where the trench comes in
        q = ry(120 / n * i)
        c = MID + q @ np.array([33.2, RIM + 2.5, 0])
        if not (-23 < c[0] < -17.8 and c[2] < 46):
            m.collide((0.6, 5, w / 3 + 0.1), c, q)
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
    m.lathe("white_panel", [(0, -3.2), (1.0, -3.0), (2.2, -0.4), (2.4, 0), (2.4, 1.6), (0, 1.9)], hub, seg=24)
    m.box("orange_panel", (5.2, 0.5, 5.2), hub + [0, 1.4, 0], bevel=0.08)
    m.sphere("lamp_red", 0.35, hub + [0, 2.4, 0], seg=10, rings=6)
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
            m.tube("steel_bright", catenary(top, hub + q @ np.array([2.3, 1.4, o]), 0.9, 12), 0.09, 6)
        m.tube("steel_bright", catenary(top, foot + q @ np.array([14, 3, 0]), 0.6, 8), 0.09, 6)
        m.sphere("lamp_red", 0.35, top + [0, 0.4, 0], seg=10, rings=6)
    # trench from the upper lock to the walk
    m.box("steel_dark", (5.2, 0.3, 18.6), (-20.4, RIM - 0.15, 14.6), bevel=0, solid=True)
    m.collide((0.4, 6, 18), (-23.2, RIM + 3, 14.0)).collide((0.4, 6, 9.4), (-17.6, RIM + 3, 14.7)).collide((5.6, 6, 0.4), (-20.4, RIM + 3, 5.3))
    wall(m, 5.0, 4.4, [(0, 0)], ry(-90), (-17.8, RIM, 8.0))
    p.own_mesh("dish", m)
    # rooms
    lock(p, "lock", (0, 0, 2))
    p.put("bw_node_4", (0, 0, 8)).put("bw_tunnel_2", (-5, 0, 8), 90).put("bw_tunnel_2", (5, 0, 8), 90).put("bw_tunnel_2", (0, 0, 13))
    family_room(p, (0, 0, 17), 180, 2, ("bed_1", "bed_2"))
    p.put("bw_room_8", (10, 0, 8), -90)
    stairwell(p, "stairs", (-9.9, 0, 8), 90, 3)
    lock(p, "rim_lock", (-15.8, RIM, 8), 90)
    q = Mesh()
    for i in range(5):  # the listening desk: a curve of screens round one chair
        t = math.radians(-56 + 28 * i)
        d = np.array([math.cos(t), 0, math.sin(t)])
        at, r = np.array([10.2, 0, 8]) + 2.5 * d, ry(math.degrees(math.atan2(-d[0], -d[2])))
        q.box("timber", (1.3, 0.06, 0.75), at + [0, 0.78, 0], r, bevel=0.01)
        q.box("sign_green", (1.2, 0.76, 0.4), at + [0, 0.38, 0] + 0.1 * d, r, bevel=0.02)
        q.box("steel_dark", (1.12, 0.62, 0.06), at + [0, 1.2, 0] + 0.15 * d, r, bevel=0.012)
        q.box("glass_dark", (1.04, 0.54, 0.012), at + [0, 1.2, 0] + 0.115 * d, r, bevel=0)
        g = np.random.default_rng(i)
        for k in range(3):  # traces
            y = 0.17 * np.cumsum(g.normal(size=25)) / 5
            y = (y - y.mean()) * np.hanning(25) + 0.17 * (k - 1)
            m2 = np.column_stack([np.linspace(-0.48, 0.48, 25), y.clip(-0.25, 0.25), np.full(25, 0.0)]) @ r.T + at + [0, 1.2, 0] + 0.105 * d
            q.tube(("lamp_green", "pane_amber", "screen_lit")[(i + k) % 3], m2, 0.005, 3)
        q.collide((1.2, 1.4, 0.7), at + [0, 0.7, 0], r)
    # chart of the sky above it, with a mark for every voice they have heard
    q.box("timber", (0.05, 1.7, 5.4), (13.72, 2.6, 8), bevel=0.02)
    q.box("cloth", (0.02, 1.5, 5.2), (13.69, 2.6, 8), bevel=0, color=(0.05, 0.07, 0.12))
    g = np.random.default_rng(9)
    for i in range(90):
        q.box(("lamp_amber", "screen_lit", "screen_lit")[i % 3], (0.004, 0.02, 0.02), (13.676, 2.6 + g.uniform(-0.7, 0.7), 8 + g.uniform(-2.5, 2.5)), rx(45), bevel=0)
    for r0 in (0.3, 0.52, 0.7):
        q.tube("gold_foil", [(13.676, 2.6 + r0 * math.sin(a), 8 + 1.9 * r0 / 0.52 * 0.6 * math.cos(a)) for a in np.linspace(0, 6.3, 40)], 0.006, 3)
    p.own_mesh("desk", q)
    p.put("bw_chair", (10.6, 0, 8.0), -90).put("bw_shelves", (9.4, 0, 4.1), 0).put("bw_shelves", (9.4, 0, 11.9), 180).put("bw_lamp", (10, 4.4, 8), scale=1.5)
    p.put("bw_hooks", (2.1, 0, 4.05), 0, scale=(0.55, 1, 1)).put("bw_table_4", (2.6, 0, 10.6), 0, scale=(0.55, 1, 0.9)).put("bw_chair", (2.4, 0, 9.7), 0)
    p.put("bw_lamp", (0, 4.4, 8), scale=1.6).put("bw_rug", (0, 0, 8))
    p.light((0, 3.1, 8), WARM_LIGHT, 3.2, 9, shadow=True, far=50).light((10, 3.0, 8), WARM_LIGHT, 2.4, 8, far=50)
    for x, y, z in ((0, 6.5, -4), (-14, 6, -34), (14, 6, -34)):
        p.light((x, y, z), "#FFE0B5", 7, 26, far=300)
    p.light(hub + [0, -4, 0], "#FFE6C8", 16, 46, spot=52, aim=(0, -1, 0), far=500)
    p.probe((0, 2.2, 8), (8.4, 5, 8.4), "#A08468", 0.45).probe((10, 2.2, 8), (8.4, 5, 8.4), "#A08468", 0.4)
    p.put("bw_fuel_post", (13.2, 0, -6), -90).put("pr_workbench", (-10, 0, -1.0), 180).put("pr_locker", (-13, 0, -0.9), 180)
    for x, z in ((-46, 40), (46, 30), (40, 72), (-38, 76)):
        rock.stand(p, "ex_dish", (x, 60, z), (0, -1, 0), 0.8, lean=(x / 60, 1, -0.4))
    for x, z in ((-52, 20), (54, 50), (-20, 92)):
        rock.stand(p, "ex_bw_mast", (x, 60, z), (0, -1, 0), 1.0, lean=(x / 90, 1, 0))
    p.point("term_fuel", "terminal", (12.2, 0, -6), 1.6, label="Fuel").point("term_repair", "terminal", (-10, 0, -2), 1.6, label="Repair")
    p.point("term_relay", "terminal", (10.6, 0, 8), 1.6, label="Relay")
    p.volume("gravity_pad", "gravity", (0, 6, -21), (34, 13, 46), (0, -9.81, 0)).volume("gravity_in", "gravity", (-3, 2.5, 10), (36, 6, 22), (0, -9.81, 0))
    p.volume("gravity_stairs", "gravity", (-11.8, 10.4, 8), (12.2, 10, 4.4), (0, -9.81, 0)).volume("gravity_rim", "gravity", (0, RIM + 1.5, 43), (68, 3.4, 76), (0, -9.81, 0))
    p.volume("interior_home", "interior", (-3, 2.5, 12), (36, 6, 16)).volume("interior_stairs", "interior", (-10, 10.4, 8), (8.2, 10, 4.4))
    p.view("outside", (-96, 66, -78), (0, 2, 24), 58).view("rim", (-27.5, RIM + 1.8, 23), (6, RIM + 7, 58), 82).view("pad", (-6, 1.8, -30), (0, 8, 4), 78)
    p.view("room", (7.4, 1.75, 9.3), (13.6, 1.5, 7.6), 80).view("stairs", (-7.0, 1.7, 7.6), (-13, 3.6, 8.4), 85)
    return p
