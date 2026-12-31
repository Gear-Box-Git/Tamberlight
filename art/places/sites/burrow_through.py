"""Through Road: a garage for ground crews on Hale. Not switched on.

A road runs straight through a ridge. In the middle it opens into a hall where haulers are lifted and mended.
There is no air on the road. An airlock in the side of the hall leads to the crew's rooms.
Origin on the road, in the middle of the hall. The landing yard is towards -Z.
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


# Where it stands. Heading is the way -Z looks. World code reads data/world, not this.
SITE = {"body": "hale", "lat": 43.5, "lon": 148.5, "heading": 270.0, "elevation": -145.7, "footprint": 72.0}
LAND = np.array([0.66, 0.60, 0.53])
ROAD = B.arch(5.6, 7.0, 4)      # outline of the road tunnel
HX, HZ, HH = 10.0, 9.0, 8.6     # half size of the hall, and its height


def build():
    p = Place("burrow_through", [STATION, BURROW])

    def f(q):
        d = ell(q, (6, -3, 0), (56, 21, 27)) + rough(q, 9, 17, 55) + rough(q, 2.2, 4, 56)
        d = np.maximum(d, -slab(q, (-7.4, -9, -60), (7.4, 8.2, 60), 0.5))
        d = np.maximum(d, -slab(q, (-HX - 0.6, -9, -HZ - 0.6), (HX + 0.6, HH + 0.8, HZ + 0.6), 0.5))
        for s in (-1, 1):  # sawn faces
            d = np.maximum(d, -np.maximum(20.4 - s * q[..., 2], np.abs(q[..., 0]) - 11.4))
        return np.maximum(d, -4 - q[..., 1])
    rock = Rock(f, (-62, -5, -36), (74, 24, 36))
    p.own_mesh("ridge", rock.mesh(1.5, LAND * 0.95, tile=5.0), solid=False)
    rock.solids(p, 4, [((-11, -1, -40), (11, 10, 40)), ((9, -1, -14), (34, 6, 14))])
    p.spawn("road", (0, 0, 4), 0)
    pad(p, 0, -46)
    yard(p, -60, 60, -70, -20)
    yard(p, -60, 60, 20, 50)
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
        m.text("white", "THROUGH ROAD", 1.1, (0, 9.0, s * 20.43), ry(90 - 90 * s), 0.03, B.SERIF, track=0.08)
        big_arch(m, 2 * HX, HH, ROAD, -HZ, 90 - 90 * s)
        for x in (-1, 1):  # lamps along the road, red out and green in
            for i in range(4):
                m.box("lamp_warm", (0.1, 0.12, 1.4), (x * 5.75, 3.1, s * (10.4 + 2.8 * i)), bevel=0, color=0.5)
        p.light((0, 5.6, s * 15), WARM_LIGHT, 5, 14, far=120)
        p.light((0, 8.0, s * 24), "#FFE0B5", 9, 26, spot=70, aim=(0, -0.7, s), far=300)
    m.box("concrete", (11.2, 0.3, 42.4), (0, -0.14, 0), bevel=0, color=(0.55, 0.5, 0.45), solid=True)
    m.box("concrete", (2 * HX, 0.3, 2 * HZ), (0, -0.142, 0), bevel=0, color=(0.55, 0.5, 0.45), solid=True)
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
            m.box("white_panel" if i % 2 else "orange_panel", (0.45, HH, 0.45), (x * (HX - 0.22), HH / 2, z), bevel=0.04) if not (x > 0 and i == 2) else None
    for x in (-1, 1):
        m.box("steel_dark", (0.35, 0.5, 2 * HZ), (x * (HX - 0.7), 7.2, 0), bevel=0.02)
    m.box("yellow", (2 * HX - 1.2, 0.7, 0.7), (0, 7.5, -3.2), bevel=0.04)
    m.box("steel_dark", (1.3, 0.7, 1.2), (-6.4, 7.0, -3.2), bevel=0.05)
    m.rod("steel_bright", (-6.4, 6.7, -3.2), (-6.4, 4.3, -3.2), 0.03)
    # bays on the left: one hauler up on a lift, one with its engine out
    for x, z in ((-8.0, -4.6), (-4.9, -4.6)):
        m.box("orange_panel", (0.45, 3.0, 0.5), (x, 1.5, z), bevel=0.04, solid=True)
    m.box("steel_dark", (3.4, 0.25, 0.9), (-6.45, 1.62, -4.6), bevel=0.03)
    m.box("rust", (1.1, 0.8, 1.4), (-6.4, 3.9, -3.2), bevel=0.08)
    p.own_mesh("road", m)
    p.put("bw_crawler", (-6.45, 1.2, -4.6), 180)
    p.put("bw_crawler", (-6.6, 0, 4.6), 158).put("bw_crawler", (6.2, 0, -32), 12)
    for n, x, z, a in (("bw_tyres", -3.6, 7.6, 20), ("bw_tyres", 7.6, -7.0, 200), ("pr_tool_cart_red", -3.6, -6.6, 30), ("pr_tool_cart_yellow", -3.9, 1.4, -50), ("pr_workbench", 9.0, -4.4, -90),
                       ("pr_locker", 9.2, 3.4, -90), ("pr_locker", 9.2, 4.5, -90), ("pr_drum", 8.8, 6.6, 0), ("pr_drum", 8.2, 7.3, 0), ("bw_fuel_post", 13.4, -26, -90), ("bw_net_stack", -13.2, -26, 90)):
        p.put(n, (x, 0, z), a)
    p.light((-4.5, 6.6, -4.5), "#FFE3C0", 9, 13, shadow=True, far=120).light((-4.5, 6.6, 4.8), "#FFE3C0", 7, 13, far=120).light((6, 6.6, 0), WARM_LIGHT, 6, 12, far=120)
    p.probe((0, 4.2, 0), (20.4, 9, 18.4), "#A09080", 0.4)
    # crew rooms
    lock(p, "lock", (12, 0, 0), 90)
    p.put("bw_node_4", (18, 0, 0)).put("bw_tunnel_2", (18, 0, -5)).put("bw_tunnel_2", (18, 0, 5)).put("bw_tunnel_2", (23, 0, 0), 90)
    family_room(p, (18, 0, -9), 0, 0, ("bed_1", "bed_2"))
    family_room(p, (18, 0, 9), 180, 1, ("bed_3", "bed_4"))
    p.put("bw_room_8", (28, 0, 0), -90)
    p.put("bw_range", (31.95, 0, 0), -90, scale=(0.9, 0.86, 0.9)).put("bw_table_4", (28, 0, 0.6), 90, scale=(0.8, 1, 1)).put("bw_bench_4", (27.0, 0, 0.6), 90, scale=(0.8, 1, 1)).put("bw_bench_4", (29.0, 0, 0.6), 90, scale=(0.8, 1, 1))
    p.put("bw_shelves", (28, 0, -3.95), 0).put("bw_dresser", (28, 0, 3.9), 180).put("bw_lamp", (28, 4.4, 0.6), scale=1.5).put("bw_lamp", (18, 4.4, 0), scale=1.5)
    p.put("pr_terminal", (20.9, 0, 2.9), 225)
    p.put("bw_hooks", (15.6, 0, 3.95), 180, scale=(0.5, 1, 1)).put("bw_rug", (18, 0, 0))
    p.light((18, 3.1, 0), WARM_LIGHT, 3, 9, far=45).light((28, 3.1, 0.6), WARM_LIGHT, 3.2, 9, shadow=True, far=45)
    p.probe((18, 2.2, 0), (8.4, 5, 8.4), "#A08468", 0.45).probe((28, 2.2, 0), (8.4, 5, 8.4), "#A08468", 0.45)
    for x, z in ((-34, 4), (40, -6), (52, 6)):
        rock.stand(p, "ex_bw_mast", (x, 60, z), (0, -1, 0), 1.0, lean=(0, 1, 0))
    rock.stand(p, "ex_bw_dome", (26, 60, 2), (0, -1, 0), 0.6)
    for x in (-15, 15):
        p.light((x, 6, -60), WARM_LIGHT, 5, 22, far=300)
    p.point("term_fuel", "terminal", (12.4, 0, -26), 1.6, label="Fuel").point("term_repair", "terminal", (8.0, 0, -4.4), 1.6, label="Repair")
    p.point("bay_1", "terminal", (-3.2, 0, -4.6), 1.6, label="Lift").point("term_jobs", "terminal", (20.3, 0, 2.3), 1.5, label="Jobs")
    p.volume("interior_home", "interior", (23, 2.4, 0), (19, 5.4, 25))
    p.view("outside", (-66, 26, -74), (4, 3, -14), 54).view("mouth", (-8, 1.8, -40), (0, 5, -18), 74).view("hall", (4.6, 1.8, 7.6), (-7, 2.4, -4), 85)
    p.view("kitchen", (24.9, 1.7, -3.2), (31, 1.1, 1.6), 85)
    return p
