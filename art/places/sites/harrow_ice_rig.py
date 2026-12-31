"""Harrow ice rig on Sill: a steel platform jacked up over the ice, with a derrick melting its way to the sea below."""
import math

import numpy as np

from ..kit.mesh import Mesh, align_y, rx, ry, smooth_path
from ..kit.place import Place
from ..kits.harrow import KIT, OLD, YEL, arrive, flange, ground, landing, lattice, mast_light, rail, rooms, scatter
from ..kits.station import KIT as STATION

P = 8.0  # platform height
NX, NZ = 11, 7  # platform cells
X0, Z0 = -26.0, -24.0  # north-west corner
X1, Z1 = X0 + 4 * NX, Z0 + 4 * NZ
HOUSE = ["BBMM", "CCCC", "KWWW"]
HX, HZ = X0 + 2, Z0 + 2  # the house sits inside a walkway one half cell wide
WELL = (10.0, -10.0)  # centre of the drill well
WARM = "#FFC98A"


def platform(p):
    m = Mesh()

    def deck(a, b, c, e):
        m.slab("grating", a, b, P - 0.03, P, c, e, bevel=0)
        p.collide((b - a, 0.2, e - c), ((a + b) / 2, P - 0.1, (c + e) / 2))
    hx1, hz1 = HX + 16, HZ + 12
    wx, wz = WELL
    deck(X0, X1, Z0, HZ)
    deck(X0, HX, HZ, hz1)
    deck(X0, wx - 1.5, hz1, Z1)
    deck(wx + 1.5, X1, hz1, Z1)
    deck(hx1, wx - 1.5, HZ, hz1)
    deck(wx + 1.5, X1, HZ, hz1)
    deck(wx - 1.5, wx + 1.5, HZ, wz - 1.5)
    deck(wx - 1.5, wx + 1.5, wz + 1.5, Z1)
    for i in range(NX + 1):
        x = X0 + 4 * i
        m.beam("steel_dark", (x, P - 0.35, Z0), (x, P - 0.35, Z1), 0.16, 0.3)
    for z in (Z0, Z0 + 9, Z0 + 19, Z1):
        for y in (P - 0.2, P - 2.4):
            m.box("yellow", (X1 - X0, 0.34, 0.34), ((X0 + X1) / 2, y, z), bevel=0, color=YEL)
        for i in range(NX):
            a, b = X0 + 4 * i, X0 + 4 * i + 4
            m.beam("yellow", (a, P - (0.3 if i % 2 else 2.3), z), (b, P - (2.3 if i % 2 else 0.3), z), 0.18, color=OLD)
    legs = [(x, z) for x in (X0 - 1.9, X1 + 1.9) for z in (Z0 + 2.5, Z1 - 2.5)]
    for x, z in legs:  # jack legs: the platform can climb them as the ice moves
        lg = Mesh()
        lattice(lg, 2.4, 0, 24, "yellow", YEL, 11, 0.3, 0.13)
        lg.box("steel_dark", (6, 0.8, 6), (0, 0.4, 0), bevel=0.2)
        lg.box("steel_dark", (3.4, 3.0, 3.4), (0, P - 1.0, 0), bevel=0.08)
        lg.box("yellow", (3.6, 0.3, 3.6), (0, P + 0.4, 0), color=YEL)
        lg.box("yellow", (2.8, 0.4, 2.8), (0, 24, 0), color=YEL)
        lg.sphere("lamp_red", 0.22, (0, 24.6, 0), seg=8, rings=4)
        lg.collide((3, 24, 3), (0, 12, 0)).collide((6, 0.8, 6), (0, 0.4, 0))
        m.merge(lg, (x, 0, z))
        p.colliders += [(c + np.array([x, 0, z]), h, r, None) for c, h, r in lg.col]
        for s in (-1, 1):  # icicles off the jack boxes
            for k in range(5):
                L = 0.4 + 0.9 * ((k * 7 + int(x)) % 5) / 5
                m.cyl("white_panel", 0.001, L, (x - 1.4 + 0.7 * k, P - 2.4 - L, z + s * 1.6), seg=6, r2=0.09, color=(0.8, 0.92, 1.0))
    m.text("yellow", "HARROW", 1.5, ((X0 + X1) / 2, P - 2.0, Z1 + 0.2), depth=0.05, color=YEL, track=0.4)
    p.own_mesh("platform", m, solid=False)
    rail(p, X0, X1, Z0, Z0, P)
    rail(p, X0, X1, Z1, Z1, P, [(33.2, 34.8)])
    rail(p, X0, X0, Z0, Z1, P)
    rail(p, X1, X1, Z0, Z1, P)
    # two flights up from the ice
    xs = X0 + 34
    p.put("hw_stair_4", (xs, 4, Z1 + 5.6))
    p.put("hx_deck_4", (xs - 1.2, 4, Z1 + 7.6))
    p.put("hw_stair_4", (xs - 1.2 - 2 - 5.6, 0, Z1 + 7.6), -90)
    rail(p, xs - 3.2, xs + 0.8, Z1 + 9.6, Z1 + 9.6, 4)
    rail(p, xs + 0.8, xs + 0.8, Z1 + 5.6, Z1 + 9.6, 4)
    rail(p, xs - 3.2, xs - 0.85, Z1 + 5.6, Z1 + 5.6, 4)
    rail(p, xs - 3.2, xs - 3.2, Z1 + 5.6, Z1 + 9.6, 4, [(1.2, 2.8)])
    for dx in (-3.0, 0.6):
        for dz in (5.8, 9.4):
            p.put("hx_leg_5", (xs + dx, 0, Z1 + dz), scale=(1, 3.8 / 4.95, 1))


def derrick(p):
    wx, wz = WELL
    m = Mesh()
    lattice(m, 7.0, P, P + 30, "steel", 0.85, 12, 0.24, 0.11, 2.0)
    for s in (-1, 1):
        for t in (-1, 1):
            p.collide((0.4, 4, 0.4), (wx + s * 3.4, P + 2, wz + t * 3.4))
    m.box("yellow", (2.6, 0.8, 2.6), (0, P + 30.3, 0), color=YEL)
    m.sphere("lamp_red", 0.3, (0, P + 31, 0), seg=8, rings=4)
    m.box("yellow", (1.6, 2.4, 1.2), (0, P + 12, 0), color=YEL)
    for x in (-0.4, 0.4):
        m.rod("steel_bright", (x, P + 13, 0), (x, P + 30, 0), 0.03, seg=5)
    m.rod("steel", (0, -0.4, 0), (0, P + 11, 0), 0.24, seg=14)
    m.rod("glow_hot", (0, -0.4, 0), (0, 0.9, 0), 0.42, seg=14, caps=True)
    m.lathe("steel_dark", [(1.3, P), (1.3, P + 0.5), (0.4, P + 0.7), (0.4, P)], seg=24)
    for i in range(4):
        m.rod("steel_dark", (-1.6 + 0.35 * i, P + 0.1, -2.6), (-1.2 + 0.25 * i, P + 11, -1.9), 0.13, seg=8)
    m.lathe("black", [(3.2, 0.02), (0, 0.02)], seg=32)  # melt pool under the rig
    m.lathe("white_panel", [(4.4, 0.0), (3.9, 0.35), (3.2, 0.3), (3.1, 0.0)], seg=32, color=(0.75, 0.88, 1.0))
    p.collide((6, 0.4, 6), (wx, -0.18, wz))
    p.own_mesh("derrick", Mesh().merge(m, (wx, 0, wz)))
    p.collide((2.6, 2.5, 2.6), (wx, P + 1.25, wz))
    p.put("hp_desk", (wx + 5.4, P, wz - 2), -90)
    p.point("term_drill", "terminal", (wx + 4.2, P, wz - 2), 1.8, label="Drill controls")
    p.light((wx, 2.2, wz), "#FF8A3A", 8.0, 12, far=300)
    p.light((wx, P + 7, wz + 2), "#E8EEFF", 6.0, 14, far=300)
    p.light((wx, P + 22, wz), WARM, 5.0, 14, far=400)
    # flare boom off the east side
    b = Mesh()
    lattice(b, 1.2, 0, 18, "yellow", YEL, 9, 0.14, 0.07, 0.6)
    q = align_y((0.86, 0.5, -0.1))
    f = Mesh().merge(b, (X1, P + 0.4, Z0 + 12), q)
    tip = np.array([X1, P + 0.4, Z0 + 12]) + q @ np.array([0, 18.4, 0])
    f.cyl("steel_dark", 0.3, 1.0, tip, seg=10)
    for k, (r, h) in enumerate(((0.5, 1.6), (0.34, 2.4), (0.18, 3.1))):
        f.cyl("glow_hot", r, h, tip + [0.1 * k, 0.9, 0], seg=9, r2=0.02)
    p.own_mesh("flare", f)
    p.light(tip + [0, 2, 0], "#FF9A4A", 10.0, 22, far=500)


def house(p):
    t = rooms(p, HOUSE, HX, HZ, P, {(1, 1, "n"): ("hw_wall_door", "door_bunks"), (2, 1, "n"): "hw_wall_open", (0, 1, "s"): ("hw_wall_door", "door_control"),
              (2, 1, "s"): "hw_wall_open", (3, 1, "e"): ("hw_wall_door", "door_house"), (0, 1, "w"): ("hw_wall_door", "door_west"), (2, 0, "n"): "hw_wall_window",
              (0, 0, "n"): "hw_wall_window", (0, 2, "s"): "hw_wall_window", (0, 2, "w"): "hw_wall_window", (2, 2, "s"): "hw_wall_window"},
              {"B": "hw_floor_plate", "M": "hw_floor_plate", "C": "hw_floor_walk"}, 3.8)
    for x, z, s in ((HX + 3, HZ + 3, (2, 1.2, 2)), (HX + 11, HZ + 9, (3, 1.6, 2))):
        t.box("steel_dark", s, (x, P + 4.45 + s[1] / 2, z), bevel=0.06)
    t.box("white_panel", (15.6, 0.22, 11.6), (HX + 8, P + 4.5, HZ + 6), bevel=0.1, color=(0.8, 0.9, 1.0))  # snow on the roof
    p.own_mesh("house_trim", t)
    p.put("ex_dish", (HX + 13, P + 4.5, HZ + 2.6), scale=0.5, solid=False)
    for n, (x, z, yaw, ux, uz) in enumerate(((HX + 1.6, HZ + 0.8, 0, HX + 1.6, HZ + 1.7), (HX + 6.2, HZ + 0.8, 0, HX + 6.2, HZ + 1.7))):
        p.put("hp_bunk", (x, P, z), yaw)
        p.point(f"bed_{n + 1}", "bed", (ux, P, uz), 1.4, label="Bunk")
    p.put("hp_table", (HX + 11.4, P, HZ + 1.8)).put("hp_stove", (HX + 14.9, P, HZ + 1.1), -20)
    p.put("hp_job_board_ice_rig", (HX + 8.2, P, HZ + 2.0), 90)
    p.point("term_jobs", "terminal", (HX + 9.1, P, HZ + 2.7), 1.6, label="Job board")
    p.put("hp_desk", (HX + 2.0, P, HZ + 11.2), 180)
    p.point("term_control", "terminal", (HX + 2.0, P, HZ + 10.0), 1.8, label="Rig control")
    p.put("pr_workbench", (HX + 13.6, P, HZ + 11.3), 180).put("pr_tool_cart_red", (HX + 5.2, P, HZ + 11.3), 180).put("hp_ingots", (HX + 6.0, P, HZ + 9.0), 90)
    p.point("term_repair", "terminal", (HX + 13.0, P, HZ + 10.4), 1.8, label="Repair bench")
    p.volume("interior_house", "interior", (HX + 8, P + 2, HZ + 6), (16, 4, 12))


def ice(p):
    m = Mesh()
    g = np.random.default_rng(6)
    for i in range(16):  # cut ice blocks waiting to ship
        x, z = -36 + 2.7 * (i % 4), 12 + 2.7 * (i // 4 % 2)
        y = 1.2 + 2.3 * (i // 8)
        m.box("white_panel", (2.4, 2.2, 2.4), (x, y - 0.05, z), ry(6 * (g.random() - 0.5)), bevel=0.12, color=(0.62, 0.82, 0.95))
        m.collide((2.4, 2.2, 2.4), (x, y - 0.05, z))
    for _ in range(26):  # pressure ridges
        x, z = g.choice([-1, 1]) * (32 + 18 * g.random()), -34 + 80 * g.random()
        if x > 0 and z > 6:
            continue
        if -40 < x < -26 and 6 < z < 20:
            continue
        s = np.array([1 + 3 * g.random(), 0.8 + 3 * g.random() ** 2, 1 + 2 * g.random()])
        r = ry(360 * g.random()) @ rx(40 * (g.random() - 0.5))
        m.box("white_panel", s, (x, s[1] * 0.25, z), r, bevel=0.1, color=(0.55, 0.72, 0.86), solid=True)
    m.tube("rust", smooth_path([(-20, P - 3, -4), (-20, 3, 1), (-21, 0.5, 5), (-25, 0.4, 8)]), 0.3, seg=12)
    p.own_mesh("ice", m)
    for i, x in enumerate((-22, -18.6, -15.2)):
        p.put("hx_silo_white" if i != 1 else "hx_silo_rust", (x, 0, 9.5))
    p.put("hp_fuel_pump", (-8, 0, 26), 90)
    p.point("term_fuel", "terminal", (-6.9, 0, 26), 2.0, label="Fuel pump")
    p.put("hx_skip", (-34, 0, 24), 30)
    scatter(p, ["pr_crate_orange", "pr_crate_white", "pr_crate_teal"], [(-12, 14), (-10.4, 14.3), (-12, 15.8), (-28, 22), (-26, 23)], 4, tint=(0.75, 0.95))
    lamps = Mesh()  # work lamps round the platform
    for x, z, s in ((-16, Z1 - 0.2, -1), (-3, Z1 - 0.2, -1), (14, Z1 - 0.2, -1), (-4.5, Z0 + 0.2, 1), (16, Z0 + 0.2, 1)):
        lamps.beam("steel_dark", (x, P, z), (x, P + 4.4, z), 0.1)
        lamps.box("steel_dark", (0.9, 0.14, 0.5), (x, P + 4.4, z + s * 0.4), bevel=0.02)
        lamps.box("lamp_warm", (0.8, 0.03, 0.4), (x, P + 4.32, z + s * 0.4), bevel=0)
        p.light((x, P + 4.0, z + s * 0.7), WARM, 6.0, 13, far=250)
    p.own_mesh("work_lamps", lamps)
    mast_light(p, -10, 34, (16, 30))
    mast_light(p, 36, 8, (0, 6))


def build():
    p = Place("harrow_ice_rig", [STATION, KIT])
    ground(p, "sill", 112, 96, (0, 10), seed=12, rough=0.7)
    arrive(p, -2, 17)
    landing(p, 18, 37)
    platform(p)
    derrick(p)
    house(p)
    ice(p)
    p.view("front", (-44, 11, 40), (0, 11, -8), 68)
    p.view("deck", (X1 - 1.5, P + 1.7, Z1 - 1.5), (-4, P + 3.2, -14), 78)
    p.view("mess", (HX + 9, P + 1.7, HZ + 6), (HX + 14, P + 1.2, HZ + 1), 80)
    return p
