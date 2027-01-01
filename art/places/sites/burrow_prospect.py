"""The Prospect: a mining claim for two people. Not switched on.

A rock about 90 m long in the Grindstone with one end cut flat for a ship. Behind a single airlock are one
room to live in, one to sleep in and one tunnel to dig in. A drill derrick stands on the top.
Origin on the cut terrace, at the foot of the rock face. The pad is towards -Z.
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


@pb.thrift(0.0012, 0.0035)
def build():
    p = Place("burrow_prospect", [STATION, BURROW, B.GOODS])
    f = lambda q: np.maximum(ell(q, (2, -10, -8), (35, 27, 56)) + rough(q, 13, 20, 5) + rough(q, 4, 5, 6),
                             -slab(q, (-90, -0.6, -90), (90, 60, -1.6)))
    rock = Rock(f, (-44, -46, -76), (48, 28, 58))
    p.own_mesh("rock", rock.mesh(1.5, clear=[barrel(0, 0)]), solid=False)
    rock.solids(p, 4, [((-20, -2, -70), (20, 9, 0)), ((-6, -1, -4), (18, 6, 20))])
    rock.skin(p, 5.0, lambda q: q[:, 1] > -16, [((-17, -2, -50), (17, 9, -1))], sink=0.3)
    p.spawn("home", (0, 0, 13.4), 0)
    underfloor(p, -5, 19, -1.5, 19)
    pad(p, 0, -24)
    for x in (-16, 16):
        rails(p, (x, -45.75), (x, -2.25))
    rails(p, (-16, -45.75), (16, -45.75))
    m = Mesh()
    wall(m, 34, 7, [(0, 0)], ry(180), (0, 0, -2))
    m.text("white", "THE PROSPECT", 0.7, (0, 4.1, -2.01), ry(180), 0.03, B.SERIF, track=0.06)
    # drill derrick on the crown
    top, _ = rock.hit((9, 60, 12), (0, -1, 0))
    for i in range(3):
        a = ry(120 * i + 20) @ np.array([5.5, 0, 0])
        g, _ = rock.hit(top + a + [0, 30, 0], (0, -1, 0))
        m.beam("yellow", g - [0, 0.6, 0], top + [0, 15, 0], 0.35)
        m.beam("steel_dark", (g + top + [0, 15, 0]) / 2, (rock.hit(top + ry(120) @ a + [0, 30, 0], (0, -1, 0))[0] + top + [0, 15, 0]) / 2, 0.16)
        m.box("orange_panel", (1.4, 0.7, 1.4), g, ry(120 * i + 20), bevel=0.06)
    m.rod("steel_bright", top - [0, 1, 0], top + [0, 17, 0], 0.22, seg=24, caps=True)
    for k in range(4):
        m.rod("steel_dark", top + [0, 2.4 + 2.2 * k, 0], top + [0, 2.8 + 2.2 * k, 0], 0.27, seg=24, caps=True)
    m.box("orange_panel", (1.6, 2.2, 1.6), top + [0, 11.5, 0], bevel=0.08)
    m.sphere("lamp_red", 0.3, top + [0, 17.4, 0], seg=20, rings=10)
    # hopper that fills a ship from the side of the pad
    pb.ore_hopper(m, (-12, 0, -6.5), 0)
    a, c = np.array([-7.6, 5.0, -1.7]), np.array([-11.7, 7.75, -6.1])  # the belt that brings it out of the hill
    pb.conveyor(m, a, c)
    d = (c - a) * [1, 0, 1] / np.hypot(*(c - a)[[0, 2]])
    q, o = ry(math.degrees(math.atan2(d[0], d[2]))), a + [0, -0.05, -0.32]
    for x in (-0.72, 0.72):  # its port in the wall
        m.box("orange_panel", (0.16, 1.5, 0.4), (a[0] + x, 5.15, -2.08), bevel=0.02)
    m.box("orange_panel", (1.6, 0.16, 0.4), (a[0], 5.94, -2.08), bevel=0.02)
    m.box("orange_panel", (1.6, 0.12, 0.6), (a[0], 4.42, -2.1), bevel=0.02)
    m.box("black", (1.3, 1.45, 0.02), (a[0], 5.18, -2.012), bevel=0)
    for k in range(7):
        m.box("rubber", (0.17, 0.62, 0.012), (a[0] - 0.54 + 0.18 * k, 5.56, -2.05), rx(3 * (k % 3) - 3), bevel=0)
    for t in (0.36, 0.66):  # legs under it
        b_ = a + (c - a) * t - [0, 0.28, 0]
        for x in (-0.49, 0.49):
            f_ = b_ + q @ np.array([x, 0, 0])
            m.beam("steel_dark", (f_[0], 0, f_[2]), f_ + [0, 0.1, 0], 0.09)
            m.box("steel_dark", (0.24, 0.02, 0.24), (f_[0], 0.01, f_[2]), bevel=0.004)
            m.collide((0.2, 3.0, 0.2), (f_[0], 1.5, f_[2]))
        for y in (1.4, 3.6):
            m.beam("steel_dark", (b_ + q @ np.array([-0.49, 0, 0])) * [1, 0, 1] + [0, y, 0], (b_ + q @ np.array([0.49, 0, 0])) * [1, 0, 1] + [0, y, 0], 0.06)
    pb.grain(m)
    p.own_mesh("works", m)
    lock(p, "lock", (0, 0, 0))
    p.put("bw_node_rock_3", (0, 0, 6))
    p.put("bw_tunnel_2", (0, 0, 11))
    family_room(p, (0, 0, 15), 180, 1, ("bed_1", "bed_2"))
    tunnel_run(p, (4, 6), (16, 6))
    p.put("bw_end", (16, 0, 6), -90)
    for x in (8, 12):
        p.put("bw_rail_4", (x, 0, 6), 90)
    p.put("bw_cart", (12.6, 0, 6), 90).put("bw_rocks", (3.0, 0, 8.9), 30)
    # the one living room: stove, table, stores and a claims desk
    p.put("bw_range_3", (-3.97, 0, 6), 90)
    p.put("bw_shelves_short", (-2.95, 0, 9.95), 180).put("bw_table_2", (-2.0, 0, 3.55), 0)
    p.put("bw_chair", (-1.6, 0, 4.4), 180).put("bw_chair", (-2.3, 0, 2.6), 0).put("bw_terminal", (3.1, 0, 2.8), -45)
    p.put("bw_hooks_2", (2.8, 0, 10.0), 180).put("bw_cart", (-12, 0, -6.5), 90)
    room_lamp(p, "bw_node_rock_3", (0, 0, 6))
    p.put("bw_wall_lamp", (0, 6.1, -2), 180).put("bw_lamp_post", (-16.6, 0, -40), 90).put("bw_lamp_post", (16.6, 0, -40), -90)
    p.light((0, 3.2, 6), WARM_LIGHT, 3.4, 10, shadow=True, far=50)
    p.probe((0, 2.2, 6), (8.4, 5, 8.4), "#A08468", 0.45)
    p.put("bw_fuel_post", (13.2, 0, -8), -90).put("pr_workbench_b", (9, 0, -3.1), 180).put("pr_drum", (11, 0, -3.1)).put("bw_net_stack", (13.2, 0, -14), 90)
    for at in ((-34, 4, 30), (30, 0, 34)):
        rock.stand(p, "ex_bw_mast", np.array(at) * 2, -np.array(at), lean=(at[0], 60, 10))
    rock.stand(p, "ex_dish", (-14, 60, 14), (0, -1, 0), 0.7, lean=(-0.3, 1, -0.5))
    rock.stand(p, "ex_bw_dome", (-8, 60, 28), (0, -1, 0), 0.6)
    p.light((0, 6.5, -5), "#FFE0B5", 8, 24, far=300)
    for x in (-15, 15):
        p.light((x, 6, -40), WARM_LIGHT, 4, 20, far=300)
    p.point("term_fuel", "terminal", (12.2, 0, -8), 1.6, label="Fuel").point("term_repair", "terminal", (9, 0, -4), 1.6, label="Repair")
    p.point("term_claim", "terminal", (2.4, 0, 3.6), 1.4, label="Claim book")
    p.volume("gravity_pad", "gravity", (0, 6, -25), (34, 13, 47), (0, -9.81, 0)).volume("gravity_in", "gravity", (6, 2.5, 8), (24, 6, 21), (0, -9.81, 0))
    p.volume("interior_home", "interior", (6, 2.5, 10.2), (24, 6, 17))
    p.view("outside", (-62, 34, -84), (4, 0, -6), 56).view("pad", (-6, 1.8, -34), (1, 3.4, 0), 75).view("room", (2.9, 1.7, 9.0), (-2.4, 1.2, 3.6), 85)
    p.view("drift", (5, 1.7, 6.6), (16, 1.2, 6), 72)
    return p
