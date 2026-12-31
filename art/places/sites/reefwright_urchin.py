"""Relay on Hale: a spiny ball on five legs. A ramp winds once round it, up to a round machine room 8 m above the rock."""
import math

import numpy as np

from ..kit.mesh import Mesh, align_y, ry
from ..kit.place import Place
from ..kits import reefwright as rf
from ..kits import reefwright_ground as rg
from ..kits.reefwright_ground import pol
from ..kits.station import KIT as STATION

R, FLOOR = 7.6, 8.0
C = np.array([0, 10.6, 0])
IN, DOOR = 9.6, 90          # inner edge of the ramp, and the angle it starts and ends at


def ball(U, V):
    q = (U - 0.5) * math.pi
    return C + pol(R * np.cos(q) * (1 + 0.012 * np.cos(np.radians(V) * 20)), V, R * np.sin(q))


def build():
    p = Place("reefwright_urchin", [rf.KIT, rg.KIT, STATION])
    rg.slab(p, "ground", 26, 24, tone=(0.50, 0.50, 0.50), seed=12)
    rg.pad(p, (0, 0, 44), 0)
    axis = (0, FLOOR, 0)
    hole, near, far = rg.door_hole(ball, DOOR, 2.0, 2.4, axis)
    panes = [(0.47, 0.60, a - 11, a + 11) for a in (-170, -130, -90, -50, -10, 30, 150)]
    m = Mesh()
    plates = lambda U, V: 0.62 + 0.2 * np.abs(np.cos(np.radians(V) * 10)) + 0.12 * np.sin(U * 90)
    rg.crust(m, ball, (0.01, 0.99), (-180, 180), C, 0.4, out=(0.62, 0.52, 0.50), out_fn=plates, bu=10, bv=16, doors=[hole], windows=panes)
    g = np.random.default_rng(4)
    n = 90
    for i in range(n):  # spines, evenly spread, kept off windows, door and ramp
        y = 1 - 2 * (i + 0.5) / n
        a = (i * 137.508) % 360
        d = pol(math.sqrt(1 - y * y), a, y)
        if y < 0.42 and (y < -0.45 or y > -0.42):
            if not (y < -0.72):
                continue
        L = (5 + 9 * max(0, y) ** 1.5) * (0.8 + 0.4 * g.random()) if y > 0 else 1.6
        s = C + d * (R + 0.35)
        path = np.array([s, s + d * L * 0.5 + [0, 0.02 * L, 0], s + d * L + [0, 0.07 * L, 0]])
        rf.vine(m, rf.SHELL, path, [0.30, 0.17, 0.035], 6, (0.80, 0.74, 0.66))
        m.lathe(rf.SHELL, [(0.62, 0.1), (0.5, 0.52), (0.32, 0.66)], s, align_y(d), 12, rf.BONE_DIM, crease=80)
        if i % 9 == 0 and y > 0.4:
            m.sphere("lamp_red", 0.13, path[-1], 8, 5)
    for k in range(5):  # legs
        a = 72 * k + 20
        q = np.array([pol(5.6, a, 5.4), pol(6.6, a, 3.6), pol(7.2, a, 1.6), pol(7.6, a, -0.6)])
        rf.vine(m, rf.SHELL, q, [0.75, 0.55, 0.42, 0.62], 10, rf.BONE)
        m.collide((1.0, 5.4, 1.0), pol(7.0, a, 2.6), ry(a))
    p.own_mesh("ball", m)

    r = Mesh()
    rg.ramp(r, lambda y: IN + 2.2 + 0 * y, 2.2, 0, FLOOR, DOOR + 6, DOOR + 354, rail=(True, True), step=6)
    X, Z = ry(DOOR)[:, 0], ry(DOOR)[:, 2]      # landing: a flat step at the top, and a bridge in to the door
    tip = IN + 2.3
    r.box("blue_grey", (3.4, 0.24, tip - near + 0.4), Z * (tip + near) / 2 + [0, FLOOR - 0.12, 0], ry(DOOR), bevel=0.05, color=0.75, solid=True)
    for s, z0 in ((1, near + 1.0), (-1, near + 1.0)):
        z1 = tip if s == 1 else IN - 0.1    # the ramp arrives on the -X side of the landing
        mid = Z * (z0 + z1) / 2 + X * s * 1.65
        r.collide((0.25, 1.3, z1 - z0), mid + [0, FLOOR + 0.6, 0], ry(DOOR))
        rf.vine(r, rf.SHELL, np.array([Z * z + X * s * 1.65 + [0, FLOOR + 1.05, 0] for z in np.linspace(z0, z1, 4)]), 0.05, 6, rf.BONE)
    r.collide((3.4, 1.3, 0.25), Z * tip + [0, FLOOR + 0.6, 0], ry(DOOR))
    rf.vine(r, rf.SHELL, np.array([Z * tip + X * x + [0, FLOOR + 1.05, 0] for x in np.linspace(-1.7, 1.7, 5)]), 0.05, 6, rf.BONE)
    for a in np.arange(DOOR + 60, DOOR + 350, 30):  # struts from the ball to the ramp
        y = FLOOR * (a - DOOR - 6) / 348 - 0.3
        s = np.array([0, min(10.0, y + 3.5), 0]) + pol(5.6, a)
        rf.vine(r, rf.SHELL, [s, (s + pol(IN + 0.8, a, y)) / 2 - [0, 0.5, 0], pol(IN + 0.8, a, y)], [0.26, 0.15, 0.2], 7, rf.BONE)
    inside = math.sqrt(R ** 2 - (C[1] - FLOOR) ** 2)
    rg.deck(r, inside + 0.1, FLOOR, [(0, 360)])
    # relay core: a stack of glowing collars
    for i in range(6):
        y = FLOOR + 0.5 + 1.25 * i
        r.lathe(rf.SHELL, [(0.45, -0.3), (1.0 - 0.09 * i, 0), (0.45, 0.3)], (0, y, 0), seg=26, color=rf.BONE, crease=80)
        r.lathe("screen_lit", [(0.5, 0.42), (0.5, 0.62)], (0, y, 0), seg=26)
    r.cyl("steel_bright", 0.42, 9.0, (0, FLOOR, 0), seg=18, color=rf.COPPER)
    r.collide((1.5, 8, 1.5), (0, FLOOR + 4, 0))
    p.own_mesh("ramp", r)
    rg.porch(p, "relay", DOOR, far - 0.8, near + 0.9, axis=axis)

    p.put("rf_console", pol(4.4, -110, FLOOR), -110 + 180)
    p.point("term_relay", "terminal", pol(3.2, -110, FLOOR), 1.6, label="Relay")
    p.put("rf_bench", pol(4.5, 170, FLOOR), 350)
    p.point("term_parts", "terminal", pol(3.2, 170, FLOOR), 1.6, label="Spare parts")
    p.put("rf_bunk", pol(4.7, -10, FLOOR), 170)
    p.point("bed_1", "bed", pol(3.4, -10, FLOOR), 1.6, label="Sleep")
    p.put("rf_niches", pol(5.0, -60, FLOOR), 120)
    p.put("rf_stool", pol(3.1, 40, FLOOR), 0)

    for a, s in ((-50, 1.3), (-95, 1.0), (175, 1.2)):
        p.put("ex_dish", pol(18, a), a, scale=s)
        p.collide((1.2, 4, 1.2), pol(18, a, 2))
    p.put("rf_gourd", pol(17, 140), 320, scale=0.8)
    p.put("rg_beacon", pol(20, -20), -20)
    p.put("rg_lamp", pol(16, 75), 200)
    p.put("rf_screen", pol(15.5, 58), 58)
    p.point("term_jobs", "terminal", pol(16.4, 58), 1.6, label="Jobs")

    for a in (0, 120, 240):
        p.light(pol(3.2, a, FLOOR + 4), "#DDEBF2", 4, 9, shadow=a == 0, far=60)
    p.light((0, 3.4, 0), "#FFC98A", 4, 12, far=120)
    p.light(pol(15, 72, 4.2), "#FFC98A", 3, 12, far=120)
    p.probe(C, (15, 15, 15), "#7F8C90", 0.35)
    p.spawn("front", pol(18, 60), 60)
    p.spawn("npc_operator", pol(3.4, -85, FLOOR), -85)
    p.volume("interior_relay", "interior", C, (14.5, 14.5, 14.5))
    p.view("outside", (31, 9, 38), (0, 9.5, 2), 68)
    p.view("inside", pol(5.0, 70, FLOOR + 1.7), pol(4, -100, FLOOR + 2.4), 88)
    p.view("ramp", pol(13.5, 150, 3.4), pol(9, 215, 5.5), 80)
    return p
