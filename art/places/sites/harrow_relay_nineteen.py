"""Relay nineteen on Hale: a 56 m mast you can climb to a dish deck, a rack hut, and a ridge of rock beside the pad.

The amber signal lamp on the deck is the one the couriers look for (hale.relay_nineteen).
"""
import math

import numpy as np

from ..kit.mesh import Mesh, catenary, ry, rx
from ..kit.place import Place
from ..kit.stone import boulder, ground_stone
from ..kits.harrow import KIT, OLD, YEL, arrive, battery, beacon, ground, landing, lattice, mast_light, name_board, rail, rocks, rooms, scatter, step
from ..kits.screens import KIT as SCREENS
from ..kits.station import KIT as STATION

MX, MZ = -5.0, -16.0  # mast
D = 12.0  # dish deck
F = 0.5
WARM = "#FFC98A"


def mast(p):
    m = Mesh()
    lattice(m, 4.6, 0, 56, "yellow", YEL, 22, 0.28, 0.12, 1.2)
    m.box("concrete", (7, 0.8, 7), (0, 0.1, 0), bevel=0.1, color=0.8)
    m.rod("steel", (0, 56, 0), (0, 63, 0), 0.09, seg=6)
    for y in (24, 40, 56.4, 63):
        w = (4.6 - 3.4 * y / 56) / 2
        if y < 50:  # a bar across the lattice for the lamp to stand on
            m.beam("steel_dark", (w, y - 0.54, -w), (w, y - 0.54, w), 0.1)
        beacon(m, (0, y, 0) if y > 50 else (w, y, 0), 0.26)
    for i, (y, a, s) in enumerate(((19, 40, 1.5), (23, 160, 1.2), (28, 280, 1.3), (34, 70, 0.9), (38, 200, 0.9), (45, 310, 0.7))):  # drum aerials
        w = (4.6 - 3.4 * y / 56) / 2
        q = ry(a)
        m.lathe("white_panel", [(0, 0), (s, 0.1), (s, 0.9), (0, 1.0)], q @ np.array([0, y, w + 0.3]), q @ rx(90), seg=20, color=0.85)
        m.lathe("steel_dark", [(s, 0.05), (s + 0.06, 0.05), (s + 0.06, 0.25), (s, 0.25)], q @ np.array([0, y, w + 0.3]), q @ rx(90), seg=20)
    for x in (-2.3, 2.3):
        for z in (-2.3, 2.3):
            m.collide((0.6, 12, 0.6), (x, 6, z))
    m.collide((3.7, 40, 3.7), (0, D + 20, 0))
    out = Mesh().merge(m, (MX, 0, MZ))
    for a in (30, 150, 270):  # stays
        q = ry(a)
        for r, y in ((26, 30), (26, 52)):
            e = q @ np.array([0, 0.5, r]) + [MX, 0, MZ]
            out.tube("steel_dark", catenary((MX, y, MZ), e, 0.8, 8), 0.04, seg=5)
        e = q @ np.array([0, 0.4, 26.4]) + [MX, 0, MZ]
        out.box("concrete", (2, 1.2, 2), e, q, bevel=0.1, solid=True)
    # deck legs
    for x in (-6, 6):
        for z in (-6, 6):
            out.box("yellow", (0.3, D, 0.3), (MX + x * 0.97, D / 2, MZ + z * 0.97), bevel=0, color=OLD, solid=True)
    for s in (-1, 1):
        for a, b in ((0.3, 6), (6, D - 0.4)):
            out.beam("yellow", (MX + s * 5.8, a, MZ - 5.8), (MX + s * 5.8, b, MZ + 5.8), 0.14, color=OLD)
        out.beam("yellow", (MX - 5.8, 0.3, MZ - 5.8 * 1), (MX + 5.8, D - 0.4, MZ - 5.8), 0.14, color=OLD) if s > 0 else None
    # signal lamp
    out.beam("steel_dark", (MX + 5.6, D, MZ + 5.6), (MX + 5.6, D + 2.6, MZ + 5.6), 0.12)
    out.lathe("steel_dark", [(0, 0), (0.3, 0), (0.34, 0.1), (0.3, 0.13), (0, 0.13)], (MX + 5.6, D + 2.6, MZ + 5.6), seg=20)
    out.cyl("lamp_amber", 0.22, 0.5, (MX + 5.6, D + 2.72, MZ + 5.6), seg=20)
    out.lathe("steel_dark", [(0, 0.48), (0.3, 0.48), (0.3, 0.52), (0.1, 0.72), (0, 0.72)], (MX + 5.6, D + 2.72, MZ + 5.6), seg=20)
    p.own_mesh("mast", out)
    p.light((MX + 5.9, D + 3.0, MZ + 5.9), "#FFA640", 10.0, 16, far=600)
    for i in range(3):
        for j in range(3):
            if (i, j) != (1, 1):
                p.put("hx_deck_4", (MX - 4 + 4 * i, D, MZ - 4 + 4 * j))
    rail(p, MX - 6, MX - 6, MZ - 6, MZ + 6, D)
    rail(p, MX + 6, MX + 6, MZ - 6, MZ + 6, D)
    rail(p, MX - 6, MX + 6, MZ - 6, MZ - 6, D)
    rail(p, MX - 6, MX + 6, MZ + 6, MZ + 6, D, [(4, 8)])
    for x, z, w, s in ((-4, -4, 30, 0.45), (4, -4, -60, 0.45), (-4.2, 3.6, 130, 0.35)):
        p.put("ex_dish", (MX + x, D, MZ + z), w, scale=s, solid=False)
        p.collide((0.8, 2, 0.8), (MX + x, D + 1, MZ + z))
    p.put("hp_desk", (MX + 4.6, D, MZ + 0.4), 90 + 180)
    p.point("term_relay", "terminal", (MX + 3.3, D, MZ + 0.4), 2.0, label="Relay controls")
    p.point("term_signal_lamp", "terminal", (MX + 4.9, D, MZ + 4.9), 1.6, label="Signal lamp")
    p.light((MX, D + 3, MZ + 4.4), WARM, 4.0, 10, far=250)


def climb(p):
    a, b = [(0.2, 1.8)], [(2.2, 3.8)]  # gaps for the flights at z=-9 and z=-7
    for x, y in ((MX, 4), (4.6, 8), (MX, D)):
        p.put("hx_deck_4", (x, y, -8))
    p.put("hw_stair_4", (2.6, 0, -7), 90).put("hw_stair_4", (-3.0, 4, -9), -90).put("hw_stair_4", (2.6, 8, -7), 90)
    rail(p, -7, -7, -10, -6, 4)
    rail(p, -7, -3, -10, -10, 4)
    rail(p, -7, -3, -6, -6, 4)
    rail(p, -3, -3, -10, -6, 4, a + b)
    rail(p, 6.6, 6.6, -10, -6, 8)
    rail(p, 2.6, 6.6, -10, -10, 8)
    rail(p, 2.6, 6.6, -6, -6, 8)
    rail(p, 2.6, 2.6, -10, -6, 8, a + b)
    rail(p, -7, -7, -10, -6, D)
    rail(p, -7, -3, -6, -6, D)
    rail(p, -3, -3, -10, -6, D, b)
    m = Mesh()
    for x, h in ((-6.8, D), (6.4, 8)):
        for z in (-9.8, -6.2):
            m.box("yellow", (0.24, h, 0.24), (x, h / 2, z), bevel=0, color=OLD, solid=True)
            m.box("concrete", (0.9, 0.3, 0.9), (x, 0.15, z), bevel=0.04)
    for x, h in ((-3.2, D), (2.8, 8)):
        m.box("yellow", (0.2, h, 0.2), (x, h / 2, -8.0), bevel=0, color=OLD, solid=True)
    p.own_mesh("stair_frame", m)


def hut(p):
    x, z = 12.0, -22.0
    t = rooms(p, ["TTB", "CCC"], x, z, F, {(0, 1, "n"): "hw_wall_open", (2, 1, "n"): ("hw_wall_door", "door_bunk"), (0, 1, "w"): ("hw_wall_door", "door_hut"),
                                          (2, 1, "e"): "hw_wall_window", (2, 0, "e"): "hw_wall_window"}, {"B": "hw_floor_plate", "C": "hw_floor_walk"}, 3.4)
    step(t, 0.9, 1.8, 0.25, (x - 0.6, 0, z + 6))
    name_board(t, "19", 1.6, (x + 6, F + 2.2, z + 8), track=0)
    g = np.random.default_rng(19)
    for i in range(5):  # signal racks
        cx = x + 0.95 + 1.3 * i
        t.box("steel_dark", (1.1, 2.3, 0.7), (cx, F + 1.15, z + 0.75), bevel=0.02, solid=True)
        for k in range(9):
            t.box("black", (0.96, 0.18, 0.02), (cx, F + 0.35 + 0.22 * k, z + 1.11), bevel=0)
            for j in range(5):
                t.box(("lamp_green", "lamp_amber", "lamp_green", "steel_bright")[g.integers(4)], (0.03, 0.03, 0.012), (cx - 0.36 + 0.13 * j, F + 0.35 + 0.22 * k, z + 1.125), bevel=0)
    for i in range(4):
        t.tube(("black", "red", "yellow", "black")[i], [(x + 0.4, F + 3.2, z + 0.6 + 0.1 * i), (x + 7.4, F + 3.2, z + 0.6 + 0.1 * i)], 0.03, seg=5)
    p.own_mesh("hut_trim", t)
    p.put("pr_terminal_records", (x + 7.3, F, z + 2.4), -90)
    p.point("term_records", "terminal", (x + 6.4, F, z + 2.4), 1.8, label="Relay records")
    p.put("hp_bunk", (x + 9.8, F, z + 0.8))
    p.point("bed_1", "bed", (x + 9.8, F, z + 1.7), 1.4, label="Bunk")
    p.put("hp_toolbox", (x + 3.0, F, z + 5.0), 20)
    p.spawn("npc_clerk", (x + 11.2, F, z + 3.0), 40)
    p.volume("interior_hut", "interior", (x + 6, F + 2, z + 4), (12, 4, 8))


def around(p):
    for i, x in enumerate((-30, -30)):
        p.put("ex_solar_wing", (x - 14, 2.2, -26 + 11 * i), rot=rx(28), solid=False)
        p.collide((25, 0.4, 8), (x - 1.5, 2.2, -26 + 11 * i), rx(28))
    m = Mesh()
    for i in range(2):
        for x in (-42, -32, -22):
            m.beam("steel_dark", (x, 0, -26 + 11 * i), (x, 2.2, -26 + 11 * i), 0.2)
    for i in range(3):  # battery boxes
        box = Mesh()
        battery(box)
        m.merge(box, (14 + 2.4 * i, 0, -27))
        if i:
            m.tube("rubber", [(11.6 + 2.4 * i + 0.92, 0.3, -27), (12.8 + 2.4 * i, 0.12, -27), (14 + 2.4 * i - 0.92, 0.3, -27)], 0.03, seg=7)
    m.tube("black", [(-18, 0.05, -20), (-12, 0.05, -24), (4, 0.05, -26.5), (12.6, 0.05, -27), (12.9, 0.3, -27), (13.1, 0.3, -27)], 0.06, seg=6)
    # the ridge: slabs of rock between the pad and the west side, tall enough to hide a ship behind
    g = np.random.default_rng(5)
    for i in range(11):
        k = math.sin(math.pi * (i + 0.5) / 11)
        size = np.array([3.0 + 1.0 * g.random(), (2.4 + 2.8 * k) * g.uniform(0.7, 1.2), 2.9 + 1.0 * g.random()])
        boulder(m, 190 + i, size, (-38 + 1.3 * g.normal(), -0.2, 6 + 4.3 * i + 0.6 * g.normal()), ry(360 * g.random()) @ rx(20 * (g.random() - 0.5)), np.array(ground_stone("hale")) * g.uniform(0.85, 1.05), splits=4, sink=0.27)
    for i in range(34):      # what has come off it
        r = 0.25 + 0.8 * g.random() ** 2
        at = (-38 + (1 if g.random() < 0.6 else -1) * g.uniform(3.2, 7.0), -0.2, 2 + 50 * g.random())
        boulder(m, 300 + i, r * np.array([1.2, 0.8, 1]), at, ry(360 * g.random()), np.array(ground_stone("hale")) * g.uniform(0.85, 1.1), splits=2, solid=r > 0.4)
    p.own_mesh("ridge", m)
    p.put("hx_silo_rust", (28, 0, -10)).put("hp_fuel_pump", (-20, 0, 12), 0)
    p.point("term_fuel", "terminal", (-20, 0, 13.2), 2.0, label="Fuel pump")
    rocks(p, "hale", [(36, -26), (40, -4), (-30, 0), (34, 20), (42, 44), (30, 6), (-26, -34)], 4, (0.6, 2.2))
    scatter(p, ["pr_crate_orange", "pr_crate_white"], [(24, -6), (25.5, -6.4)], 2, tint=(0.7, 0.85))
    mast_light(p, 24, 6, (8, 24))
    mast_light(p, -22, 2, (-6, -12))


def build():
    p = Place("harrow_relay_nineteen", [STATION, SCREENS, KIT])
    ground(p, "hale", 112, 100, (-4, 10), seed=33, rough=1.4)
    arrive(p, -4, 6)
    landing(p, 0, 32)
    mast(p)
    climb(p)
    hut(p)
    around(p)
    p.view("front", (30, 9, 44), (-6, 20, -14), 70)
    p.view("deck", (MX - 5, D + 1.7, MZ + 5.2), (MX + 6, D + 1.8, MZ + 1), 80)
    p.view("racks", (19.4, F + 1.7, -14.8), (13, F + 1.3, -21), 78)
    return p
