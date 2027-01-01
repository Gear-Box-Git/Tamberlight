"""Through Road: a garage for ground crews on Hale. Not switched on.

A road runs straight through a ridge. In the middle it opens into a hall where haulers are lifted and mended.
There is no air on the road. An airlock in the side of the hall leads to the crew's rooms.
Origin on the road, in the middle of the hall. The landing yard is towards -Z.
"""
import math

import numpy as np

from ..burrow.common import *  # noqa: F403
from ..kit import drift
from ..kit.mesh import Mesh, align_y, catenary, rx, ry, rz
from ..kit.place import Place
from ..kits import burrow as B
from ..kits.burrow import KIT as BURROW
from ..kits import props_burrow as pb
from ..kits.station import KIT as STATION


# Where it stands. Heading is the way -Z looks. World code reads data/world, not this.
SITE = {"body": "hale", "lat": 43.5, "lon": 148.5, "heading": 270.0, "elevation": -145.7, "footprint": 72.0}
LAND = np.array([0.66, 0.60, 0.53])
ROAD = B.arch(5.6, 7.0, 4)      # outline of the road tunnel
HX, HZ, HH = 10.0, 9.0, 8.6     # half size of the hall, and its height


@pb.thrift(0.0012, 0.0035)
def build():
    p = Place("burrow_through", [STATION, BURROW, B.GOODS])

    def f(q):
        d = ell(q, (6, -3, 0), (56, 21, 27)) + rough(q, 9, 17, 55) + rough(q, 0.7, 4, 56)
        d = foot(d, q)
        d = np.maximum(d, -slab(q, (-7.4, -9, -60), (7.4, 8.2, 60), 0.5))
        d = np.maximum(d, -slab(q, (-HX - 0.6, -9, -HZ - 0.6), (HX + 0.6, HH + 0.8, HZ + 0.6), 0.5))
        for s in (-1, 1):  # sawn faces
            d = np.maximum(d, -np.maximum(20.4 - s * q[..., 2], np.abs(q[..., 0]) - 11.4))
        return np.maximum(d, -4 - q[..., 1])
    rock = Rock(f, (-62, -5, -36), (74, 24, 36))
    p.own_mesh("ridge", rock.mesh(1.5, drift.lie(p, drift.DUST)["color"], mat="hill_dust", vary=0.3, sunk=-0.7, clear=[barrel(12, 0, "x", half=2.6)]), solid=False)
    rock.solids(p, 3.5, [((-11, -1, -40), (11, 10, 40)), ((9, -1, -14), (34, 6, 14))])
    for x in (-1, 1):  # sides of the sawn faces
        for z in (-1, 1):
            for w, at in ((1.0, 11.95), (1.2, 13.0), (1.2, 14.2), (1.2, 15.4), (1.2, 16.6), (1.2, 17.8)):  # each as deep as the rock is there
                q = np.arange(20.4, 30, 0.1)
                for y in (1.0, 3.2, 5.4, 7.6, 9.8):
                    lo, best = y - 1.1, (0, 0, 0)
                    for tall in (2.6, 2.2, 1.7, 1.2, 0.7):      # no higher than the rock is at its outer end
                        k = q[np.max([f(np.column_stack([np.full(len(q), (at + e) * x), np.full(len(q), lo + tall), q * z])) for e in (-w / 2, w / 2)], 0) < -0.5]
                        if len(k) and k[-1] > 20.8 and (tall < 2.6 or y < 2):
                            best = max(best, (tall * (k[-1] - 20.45), tall, k[-1]))
                    if best[0]:
                        p.collide((w, best[1], best[2] - 20.45), (at * x, lo + best[1] / 2, z * (best[2] + 20.25) / 2))
    ways = [((-11, -1, -40), (11, 8, 40)), ((9, -1, -14), (34, 6, 14)), *(((-11.6, -1, z - 7), (11.6, 2, z + 7)) for z in (-33, 33))]
    # the rock is drawn in flat pieces 1.5 m across, which cut its corners and fill its hollows: so does this
    at = [np.zeros(3), *np.eye(3) * 0.75, *np.eye(3) * -0.75]
    near = Rock(lambda q: np.mean([f(np.asarray(q) + e) for e in at], 0), rock.lo, rock.hi)
    near.skin(p, 2.6, lambda q: q[:, 1] > 1.8, ways, thick=2.6, fine=True)
    near.skin(p, 1.5, lambda q: (q[:, 1] > -0.25) & ((q[:, 1] < 2.4) | (np.abs(q[:, 0]) < 16) & (np.abs(q[:, 2]) > 16)), ways, fine=True)      # closer at the foot and round the portals
    p.spawn("road", (0, 0, 4), 0)
    pad(p, 0, -46)
    yard(p, -60, 60, -70, -20)
    yard(p, -60, 60, 20, 50)
    ground(p, -60, 74, -70, 50, LAND)
    m = Mesh()
    for s in (-1, 1):
        for i in range(2):
            q = Mesh()
            B.tunnel(q, 5.6, 80 + i + s, False, ROAD)
            m.merge(q, (0, 0, s * (HZ + 2.8 + 5.6 * i)))
        big_arch(m, 24, 11, ROAD, 20.4, 90 - 90 * s)
        for z, k in ((20.9, 1.0), (14.6, 0.3)):
            B.hoop(q := Mesh(), ROAD, 1.3 * k + 0.2, 1.4 * k + 0.1, 0.1, count=15, seed=int(z) + s)
            m.merge(q, (0, 0, s * z))
            for x in (-1, 1):
                m.collide((1.4 * k + 0.2, 3.2, 1.3 * k + 0.2), (x * (5.6 + 0.7 * k), 1.6, s * z))
        m.text("white", "THROUGH ROAD", 1.1, (0, 9.0, s * 20.43), ry(90 - 90 * s), 0.03, B.SERIF, track=0.08)
        big_arch(m, 2 * HX, HH, ROAD, -HZ, 90 - 90 * s)
        for x in (-1, 1):  # lamps along the road, red out and green in
            for i in range(4):
                pb.wall_strip(m, (x * 5.72, 3.1, s * (10.4 + 2.8 * i)), -90 * x)
                m.box("steel_dark", (0.5, 0.12, 0.3), (x * 5.96, 3.1, s * (10.4 + 2.8 * i)), bevel=0.01)
        p.light((0, 5.6, s * 15), WARM_LIGHT, 5, 14, far=120)
        p.light((0, 8.0, s * 24), "#FFE0B5", 9, 26, far=300)
    m.box("concrete", (12.8, 0.3, 42.4), (0, -0.14, 0), bevel=0, color=(0.55, 0.54, 0.52), solid=True)
    m.box("concrete", (2 * HX, 0.3, 2 * HZ), (0, -0.142, 0), bevel=0, color=(0.55, 0.54, 0.52), solid=True)
    for x in (-3.2, 3.2):
        m.box("yellow", (0.16, 0.012, 42), (x, 0.015, 0), bevel=0)
    # hall: flat walls, a ribbed roof and an overhead crane
    wall(m, 2 * HZ, HH, [(0, 0)], ry(-90), (HX, 0, 0))
    wall(m, 2 * HZ, HH, [], ry(90), (-HX, 0, 0))
    m.box("concrete", (2 * HX + 0.8, 0.5, 2 * HZ + 0.8), (0, HH + 0.25, 0), bevel=0, color=B.WARM * 0.9, solid=True)
    for i in range(5):
        z = -7.6 + 3.8 * i
        m.box("white_panel" if i % 2 else "orange_panel", (2 * HX, 0.5, 0.45), (0, HH - 0.25, z), bevel=0.04)
        for x in (-1, 1):
            m.box("white_panel" if i % 2 else "orange_panel", (0.45, HH - 0.5, 0.45), (x * (HX - 0.22), HH / 2 - 0.25, z), bevel=0.04, solid=True) if not (x > 0 and i == 2) else None
    for x in (-1, 1):  # crane rails on brackets
        X = x * (HX - 0.7)
        m.box("steel_dark", (0.03, 0.5, 2 * HZ), (X, 7.2, 0), bevel=0)
        for y in (6.96, 7.44):
            m.box("steel_dark", (0.32, 0.03, 2 * HZ), (X, y, 0), bevel=0)
        m.box("steel_satin", (0.07, 0.06, 2 * HZ), (X, 7.485, 0), bevel=0.01)
        for i in range(5):
            m.prism("steel_dark", [(0.0, 0.0), (0.5, 0.0), (0.5, -0.45)], 0.06, (x * (HX - 0.92), 6.945, -7.6 + 3.8 * i + (0.03 if x < 0 else -0.03)), pb.FRONT @ rx(0) if x > 0 else ry(180) @ pb.FRONT)
        # end carriage of the bridge, on two wheels
        m.box("yellow", (0.3, 0.3, 2.2), (X, 7.72, -3.2), bevel=0.02)
        for z in (-0.8, 0.8):
            m.lathe("steel_satin", [(0.03, -0.07), (0.13, -0.07), (0.13, -0.045), (0.105, -0.04), (0.105, 0.04), (0.13, 0.045), (0.13, 0.07), (0.03, 0.07)], (X, 7.62, -3.2 + z), rz(90), seg=28)
            m.box("rubber", (0.16, 0.16, 0.1), (X, 7.72, -3.2 + z * 1.44), bevel=0.02)
    for z in (-0.45, 0.45):  # two girders with stiffeners, and the trolley that runs on them
        m.box("yellow", (2 * HX - 1.5, 0.56, 0.03), (0, 7.6, -3.2 + z), bevel=0)
        for y in (7.33, 7.87):
            m.box("yellow", (2 * HX - 1.5, 0.03, 0.24), (0, y, -3.2 + z), bevel=0)
        for i in range(13):
            m.box("yellow", (0.02, 0.52, 0.2), (-8.4 + 1.4 * i, 7.6, -3.2 + z), bevel=0, color=0.9)
        m.box("steel_satin", (2 * HX - 1.6, 0.04, 0.05), (0, 7.905, -3.2 + z), bevel=0)
    c = np.array([-6.4, 8.02, -3.2])
    for x in (-0.55, 0.55):
        m.box("steel_dark", (0.12, 0.12, 1.2), c + [x, 0, 0], bevel=0.01)
        for z in (-0.45, 0.45):
            m.rod("steel_satin", c + [x - 0.1, -0.03, z - 0.04], c + [x - 0.1, -0.03, z + 0.04], 0.07, seg=22, caps=True)
    m.box("steel_dark", (1.2, 0.03, 1.1), c + [0, 0.05, 0], bevel=0)
    m.lathe("steel_dark", [(0.03, -0.3), (0.19, -0.3), (0.19, -0.28), (0.14, -0.27), (0.14, 0.27), (0.19, 0.28), (0.19, 0.3), (0.03, 0.3)], c + [0, -0.28, 0], rx(90), seg=30, crease=30)
    m.rod("steel_satin", c + [0, -0.28, -0.38], c + [0, -0.28, 0.42], 0.035, seg=16, caps=True)
    m.cyl("orange_panel", 0.15, 0.42, c + [-0.32, -0.28, -0.2], rx(90), seg=28, bevel=0.02)
    H = np.array([-6.4, 5.95, -3.2])
    for x, z in ((-0.1, -0.03), (0.1, 0.03)):
        m.rod("steel_satin", H + [x, -0.12, z], c + [x * 1.3, -0.28, z * 4], 0.008, seg=8)
    pb.hook(m, H, 0)
    # control box on its own cable, at hand height, clear of the lift
    m.tube("rubber", [(-3.4, 7.3, -2.7), (-3.4, 5.0, -2.7), (-3.42, 3.0, -2.7), (-3.4, 1.35, -2.7)], 0.011, 8)
    m.collide((0.14, 1.4, 0.14), (-3.4, 1.7, -2.7))
    m.box("yellow", (0.09, 0.26, 0.07), (-3.4, 1.22, -2.7), bevel=0.012)
    for i, k in enumerate(("#4F7566", "#4F7566", "#E4DDD2", "#9A3B2C")):
        m.cyl("plastic", 0.014, 0.012, (-3.4, 1.31 - 0.055 * i, -2.665), rx(90), seg=18, color=k)
    # bays on the left: one hauler up on a two-post lift, one with its engine out and hanging
    for s_, x in ((-1, -8.35), (1, -4.55)):
        z = -4.6
        m.box("steel_dark", (0.6, 0.03, 0.8), (x, 0.03, z), bevel=0.004)
        for a in (-0.26, 0.26):
            m.box("orange_panel", (0.34, 3.0, 0.03), (x, 1.53, z + a), bevel=0)
        m.box("orange_panel", (0.03, 3.0, 0.52), (x + s_ * 0.17, 1.53, z), bevel=0)
        m.box("orange_panel", (0.4, 0.05, 0.6), (x, 3.05, z), bevel=0.008)
        m.rod("steel_satin", (x + s_ * 0.05, 0.05, z), (x + s_ * 0.05, 3.03, z), 0.035, seg=16)
        m.box("steel_dark", (0.22, 0.6, 0.44), (x - s_ * 0.02, 1.92, z), bevel=0.012)
        m.collide((0.4, 3.0, 0.56), (x, 1.5, z))
        for e in (-1, 1):  # two arms with pads under the chassis rails
            tip = np.array([-6.45 + s_ * 0.47, 1.86, z + e * 1.25])
            m.beam("steel_dark", (x - s_ * 0.1, 1.8, z + e * 0.12), tip - [0, 0.06, 0], 0.13, 0.1, bevel=0.008)
            m.cyl("steel_satin", 0.03, 0.08, tip - [0, 0.04, 0], seg=16)
            m.cyl("rubber", 0.085, 0.03, tip + [0, 0.03, 0], seg=24)
        m.box("steel_dark", (0.16, 0.3, 0.1), (x - s_ * 0.0, 1.3, z + 0.33), bevel=0.01) if s_ > 0 else None
    m.box("steel_dark", (4.3, 0.06, 0.24), (-6.45, 0.02, -4.6), bevel=0.01)
    for y, k in ((1.38, "#4F7566"), (1.28, "#9A3B2C")):
        m.cyl("plastic", 0.018, 0.014, (-4.55, y, -4.22), rx(90), seg=18, color=k)
    pb.grain(m)
    p.own_mesh("road", m)
    p.put("bw_crawler", (-6.45, 1.18, -4.6), 180)
    e = Mesh()
    pb.engine(e, (-6.4, 0, 0.1), 80, stand=True)
    pb.grain(e)
    p.own_mesh("engine", e, far=60)
    p.put("bw_crawler", (-6.6, 0, 4.6), 158).put("bw_crawler", (6.2, 0, -32), 12)
    for n, x, z, a in (("bw_tyres", -3.6, 7.6, 20), ("bw_tyres", 7.6, -7.0, 200), ("pr_tool_cart_red", -3.6, -6.6, 30), ("pr_tool_cart_yellow", -3.9, 1.4, -50), ("pr_workbench", 9.0, -4.4, -90),
                       ("pr_locker", 9.72, 4.7, -90), ("pr_locker", 9.72, 5.94, -90), ("pr_drum", 9.0, 7.0, 0), ("pr_drum", 8.4, 7.6, 0), ("bw_fuel_post", 13.4, -26, -90), ("bw_net_stack", -13.2, -26, 90)):
        p.put(n, (x, 0, z), a)
    p.light((-4.5, 6.6, -4.5), "#FFE3C0", 9, 13, shadow=True, far=120).light((-4.5, 6.6, 4.8), "#FFE3C0", 7, 13, far=120).light((6, 6.6, 0), WARM_LIGHT, 6, 12, far=120)
    p.probe((0, 4.2, 0), (20.4, 9, 18.4), "#A09080", 0.4)
    # crew rooms
    underfloor(p, 10.6, 34.6, -13, 13)
    lock(p, "lock", (12, 0, 0), 90)
    p.put("bw_node_4", (18, 0, 0)).put("bw_tunnel_2", (18, 0, -5)).put("bw_tunnel_2", (18, 0, 5)).put("bw_tunnel_2", (23, 0, 0), 90)
    family_room(p, (18, 0, -9), 0, 0, ("bed_1", "bed_2"))
    family_room(p, (18, 0, 9), 180, 1, ("bed_3", "bed_4"))
    p.put("bw_room_8", (28, 0, 0), -90)
    p.put("bw_range_3", (31.97, 0, -0.3), -90).put("bw_sink", (31.95, 0, 2.5), -90).put("bw_table_4b", (28, 0, 0.3), 90).put("bw_bench_4", (27.05, 0, 0.3), 90).put("bw_bench_4", (28.95, 0, 0.3), 90)
    p.put("bw_shelves", (28, 0, -3.95), 0).put("bw_shelves_low", (27.4, 0, 3.95), 180)
    room_lamp(p, "bw_room_8", (28, 0, 0), -90)
    room_lamp(p, "bw_node_4", (18, 0, 0))
    p.put("bw_terminal", (20.9, 0, 2.9), 225)
    p.put("bw_hooks_2", (15.2, 0, 4.0), 180).put("bw_rug", (18, 0, 0))
    p.light((18, 3.1, 0), WARM_LIGHT, 3, 9, far=45).light((28, 3.1, 0.6), WARM_LIGHT, 3.2, 9, shadow=True, far=45)
    p.probe((18, 2.2, 0), (8.4, 5, 8.4), "#A08468", 0.45).probe((28, 2.2, 0), (8.4, 5, 8.4), "#A08468", 0.45)
    for x, z in ((-34, 4), (40, -6), (52, 6)):
        rock.stand(p, "ex_bw_mast", (x, 60, z), (0, -1, 0), 1.0, lean=(0, 1, 0))
    rock.stand(p, "ex_bw_dome", (26, 60, 2), (0, -1, 0), 0.6)
    p.put("bw_lamp_post", (-16.6, 0, -60), 90).put("bw_lamp_post", (16.6, 0, -60), -90).put("bw_wall_lamp", (0, 8.05, -20.4), 180).put("bw_wall_lamp", (0, 8.05, 20.4), 0)
    for x in (-15, 15):
        p.light((x, 6, -60), WARM_LIGHT, 5, 22, far=300)
    p.point("term_fuel", "terminal", (12.4, 0, -26), 1.6, label="Fuel").point("term_repair", "terminal", (8.0, 0, -4.4), 1.6, label="Repair")
    p.point("bay_1", "terminal", (-3.2, 0, -4.6), 1.6, label="Lift").point("term_jobs", "terminal", (20.3, 0, 2.3), 1.5, label="Jobs")
    p.volume("interior_home", "interior", (23, 2.4, 0), (19, 5.4, 25))
    p.view("outside", (-66, 26, -74), (4, 3, -14), 54).view("mouth", (-8, 1.8, -40), (0, 5, -18), 74).view("hall", (4.6, 1.8, 7.6), (-7, 2.4, -4), 85)
    p.view("kitchen", (24.9, 1.7, -3.2), (31, 1.1, 1.6), 85)
    return p
