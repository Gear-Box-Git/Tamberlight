"""Relay on Hale: a spiny ball on five legs. A ramp winds once round it, up to a round machine room 8 m above the rock."""
import math

import numpy as np

from ..kit import drift
from ..kit.mesh import Mesh, align_y, ry
from ..kit.place import Place
from ..kit.waymarks import waymarks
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
    rg.slab(p, "ground", 26, 24, tone=(0.50, 0.50, 0.50), seed=12, over=drift.lie(p, drift.DUST), pad_z=44)
    rg.pad(p, (0, 0, 44), 0, over=drift.lie(p, drift.DUST))
    blown = Mesh()
    for rect, n in (((-23, 23, -15, 15), 5), ((-11, 11, 34, 54), 3)):
        drift.tongues(blown, rect, n, 84 + n, clear=[(0, 0, 12)], **drift.lie(p, drift.DUST))
    p.own_mesh("blown", blown, solid=False)
    axis = (0, FLOOR, 0)
    hole, near, far = rg.door_hole(ball, DOOR, 2.0, 2.4, axis)
    panes = [(0.47, 0.60, a - 11, a + 11) for a in (-170, -130, -90, -50, -10, 30, 150)]
    m = Mesh()
    plates = lambda U, V: 0.62 + 0.2 * np.abs(np.cos(np.radians(V) * 10)) + 0.12 * np.sin(U * 90)
    rg.crust(m, ball, (0.01, 1), (-180, 180), C, 0.4, out=(0.62, 0.52, 0.50), out_fn=plates, bu=10, bv=16, doors=[hole], arches=[(DOOR, 2.0, 2.4, axis)], windows=panes)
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
        rf.vine(m, rf.SHELL, path, [0.30, 0.17, 0.035], 10, (0.80, 0.74, 0.66))
        if y < 0:
            rg.solid_along(m, path, [0.30, 0.17, 0.035])
        m.lathe(rf.SHELL, [(0.62, -0.2), (0.62, 0.1), (0.5, 0.52), (0.32, 0.66)], s, align_y(d), 20, rf.BONE_DIM, crease=80)
        if i % 9 == 0 and y > 0.4:
            m.sphere("lamp_red", 0.13, path[-1], 8, 5)
    for k in range(5):  # legs
        a = 72 * k + 20
        q = np.array([pol(5.6, a, 5.4), pol(6.6, a, 3.6), pol(7.2, a, 1.6), pol(7.6, a, -0.6)])
        rf.vine(m, rf.SHELL, q, [0.75, 0.55, 0.42, 0.62], 28, rf.BONE)
        rg.solid_along(m, q, [0.75, 0.55, 0.42, 0.62], 6)
    rg.two_skins(p, "ball", m, ball, C, (0.01, 1))

    r = Mesh()
    rg.ramp(r, lambda y: IN + 2.2 + 0 * y, 2.2, 0, FLOOR, DOOR + 6, DOOR + 354, rail=(True, True), step=6, kerb=(0.993, 0.986))
    X, Z = ry(DOOR)[:, 0], ry(DOOR)[:, 2]      # landing: a flat step at the top, and a bridge in to the door
    tip = IN + 2.3
    r.box("blue_grey", (3.4, 0.24, tip - near + 0.4), Z * (tip + near) / 2 + [0, FLOOR - 0.135, 0], ry(DOOR), bevel=0.05, color=0.75, solid=True)
    for s, z0 in ((1, near + 1.75), (-1, near + 1.0)):
        z1 = tip if s == 1 else IN - 0.1    # the ramp arrives on the -X side of the landing
        mid = Z * (z0 + z1) / 2 + X * s * 1.65
        r.collide((0.25, 1.3, z1 - z0), mid + [0, FLOOR + 0.6, 0], ry(DOOR))
        rf.vine(r, rf.SHELL, np.array([Z * z + X * s * 1.65 + [0, FLOOR + 1.05, 0] for z in np.linspace(z0, z1, 4)]), 0.05, 6, rf.BONE)
    # ledge beside the porch for the door to roll out over, with its own rail
    at = lambda x, z, y=0.0: X * x + Z * z + [0, FLOOR + y, 0]
    zr, xe = near + 1.75, 3.95
    r.box("blue_grey", (xe - 1.6, 0.24, 1.15), at((xe + 1.6) / 2, zr - 0.5, -0.13), ry(DOOR), bevel=0.05, color=0.75, solid=True)
    rf.vine(r, rf.SHELL, [at(1.7, zr - 0.5, -0.2), at(2.8, zr - 0.7, -0.5), at(3.0, 5.4, -1.6)], [0.12, 0.16, 0.2], 14, rf.BONE)
    rf.vine(r, rf.SHELL, np.array([at(x, zr, 1.05) for x in np.linspace(1.65, xe - 0.05, 4)]), 0.05, 12, rf.BONE, exact=True)
    rf.vine(r, rf.SHELL, np.array([at(xe - 0.05, z, 1.05) for z in np.linspace(zr, zr - 0.95, 3)]), 0.05, 12, rf.BONE, exact=True)
    r.collide((xe - 1.6, 1.3, 0.12), at((xe + 1.6) / 2, zr, 0.6), ry(DOOR)).collide((0.12, 1.3, 1.1), at(xe - 0.05, zr - 0.5, 0.6), ry(DOOR))
    posts = [(x, zr) for x in np.linspace(1.65, xe - 0.05, 4)] + [(xe - 0.05, zr - 0.95)] + [(1.65, z) for z in np.linspace(zr + 0.8, tip, 3)] + [(-1.65, z) for z in np.linspace(near + 1.0, IN - 0.1, 3)] + [(-0.6, tip), (0.6, tip)]
    for x, z in posts:
        rf.vine(r, rf.SHELL, [at(x, z, -0.1), at(x, z, 0.5), at(x, z, 1.05)], [0.06, 0.035, 0.04], 10, rf.BONE)
    r.collide((3.4, 1.3, 0.25), Z * tip + [0, FLOOR + 0.6, 0], ry(DOOR))
    rf.vine(r, rf.SHELL, np.array([Z * tip + X * x + [0, FLOOR + 1.05, 0] for x in np.linspace(-1.7, 1.7, 5)]), 0.05, 6, rf.BONE)
    for a in np.arange(DOOR + 40, DOOR + 350, 31):  # what holds the ramp up: props off the rock, then brackets off the ball
        y = FLOOR * (a - DOOR - 6) / 348 - 0.36
        if y < 4.4:
            q = np.array([pol(IN + 1.1, a, -0.1), pol(IN + 1.2, a, y * 0.5), pol(IN + 1.1, a, y)])
            rf.vine(r, rf.SHELL, q, [0.30, 0.15, 0.32], 18, rf.BONE)
            if y > 0.6:
                rg.solid_along(r, q, [0.20, 0.15, 0.2])
        else:
            ys = y - 1.5
            s = pol(math.sqrt((R - 0.1) ** 2 - (ys - C[1]) ** 2), a, ys)
            e = pol(IN + 1.0, a, y)
            rf.vine(r, rf.SHELL, [s, (s + e) / 2 - [0, 0.35, 0], e], [0.30, 0.16, 0.28], 18, rf.BONE)
    inside = math.sqrt(R ** 2 - (C[1] - FLOOR) ** 2)
    rg.deck(r, inside + 0.1, FLOOR, [(0, 360)])
    # relay core: a stack of glowing collars
    for i in range(6):
        y, k = FLOOR + 0.5 + 1.25 * i, 1.0 - 0.09 * i
        r.lathe(rf.SHELL, [(0.41, -0.32), (0.50, -0.27), (0.62, -0.16), (k * 0.93, -0.06), (k, 0.0), (k * 0.95, 0.055), (0.64, 0.14), (0.50, 0.25), (0.41, 0.30)], (0, y, 0), seg=52, color=rf.BONE, crease=80)
        r.lathe("steel_satin", [(0.42, 0.40), (0.50, 0.41), (0.51, 0.44), (0.47, 0.455), (0.47, 0.545), (0.51, 0.56), (0.50, 0.59), (0.42, 0.60)], (0, y, 0), seg=48, color=rf.COPPER)
        r.lathe("screen_lit", [(0.474, 0.475), (0.474, 0.525)], (0, y, 0), seg=48, color=0.6)
    r.cyl("steel_bright", 0.42, 9.0, (0, FLOOR, 0), seg=44, color=rf.COPPER)
    r.collide((1.5, 8, 1.5), (0, FLOOR + 4, 0))
    p.own_mesh("ramp", r)
    rg.porch(p, "relay", DOOR, far - 1.35, near + 0.9, axis=axis, room=ball)

    p.put("rf_console_relay", pol(4.4, -110, FLOOR), -110 + 180)
    p.point("term_relay", "terminal", pol(3.2, -110, FLOOR), 1.6, label="Relay")
    p.put("rf_bench", pol(4.5, 170, FLOOR), 350)
    p.point("term_parts", "terminal", pol(3.2, 170, FLOOR), 1.6, label="Spare parts")
    p.put("rf_bunk", pol(4.7, -10, FLOOR), 170)
    p.point("bed_1", "bed", pol(3.4, -10, FLOOR), 1.6, label="Sleep")
    p.put("rf_niches_parts", pol(5.0, -60, FLOOR), 120)
    p.put("rf_stool", pol(3.1, 40, FLOOR), 0)

    for a, s in ((-50, 1.3), (-95, 1.0), (175, 1.2)):
        p.put("ex_dish", pol(18, a), a, scale=s)
        p.collide((0.55 * s, 4, 0.55 * s), pol(18, a, 2))
    p.put("rf_gourd", pol(17, 140), 320, scale=0.8)
    p.put("rg_beacon", pol(20, -20), -20)
    p.put("rg_lamp", pol(16, 75), 200)
    p.put("rf_screen", pol(15.5, 58), 58)
    p.point("term_jobs", "terminal", pol(16.4, 58), 1.6, label="Jobs")

    waymarks(p, "way_west", [(-27, -9), (-42, -6), (-58, -14)], color="#4B6076")
    waymarks(p, "way_north", [(-7, 64), (-12, 78), (-4, 94)][:2] + [(-10, 88)], color="#4B6076")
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
