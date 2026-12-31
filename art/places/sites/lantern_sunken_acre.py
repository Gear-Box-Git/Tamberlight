"""The Sunken Acre: terraces stepping down inside a ring of mine spoil on Hale, under one shallow glass roof.

Origin at the bottom, level with the ground outside. The spoil bank keeps radiation and grit off the crops.
The way in is a wedge cut through the terraces on the +Z side. Moon gravity: nothing here is powered floor.
"""
import math

import numpy as np

from ..kit.mesh import Mesh, rx, ry
from ..kit.place import Place
from ..kits import lantern_domes as ld
from ..kits.lantern import CROPS, KIT as GARDEN
from ..kits.lantern_domes import BRONZE, CREAM, side
from ..kits.station import KIT as STATION

# Hale, level dust 40 km from the nearest works. Ground varies 0.9 m over 50 m.
PLACEMENT = {"body": 4, "lat": 17.511, "lon": -21.056, "elevation": 37.4, "heading": 0.0}
N, R, WALL = 20, 30.0, 8.4
STEPS = ((13.0, 1.8), (18.6, 3.6), (24.2, 5.4))      # inner radius and top of each terrace
STAIRS = {3: 0, 17: 0, 6: 1, 14: 1, 9: 2, 11: 2}     # side: terrace it climbs to
PAD_Z = 63.0


def build():
    p = Place("lantern_sunken_acre", [GARDEN, ld.KIT, STATION])
    m = Mesh()
    ld.footing(m, 45, color="#D8D4CC")
    ld.disc(m, "flagstone", 13, N, 0.03, 0.05, solid=False)
    ld.disc(m, "concrete", 18.5, 24, 0.0, 4.0, 0.9, True, (0, 0, PAD_Z))
    ld.pad(m, 17, "1", (0, 0, PAD_Z), 180, solid=False)
    ld.ring_wall(m, R, N, WALL, doors=(0,), look="panel")
    ld.dome(m, R + 0.1, 7.0, WALL + 0.2, ribs=20, rings=5, rib=0.1)
    g = np.random.default_rng(12)
    tan = math.tan(math.pi / N)
    for i in range(1, N):
        q = side(N, i)
        for k, (r0, top) in enumerate(STEPS):
            r1 = STEPS[k + 1][0] if k < 2 else R
            low = STEPS[k - 1][1] if k else 0.0
            w = 2 * r1 * tan
            c = q @ np.array([0, top / 2, (r0 + r1) / 2])
            a, b = r0 * tan, r1 * tan
            m.prism("clay", [(-a, r0), (a, r0), (b, r1), (-b, r1)], top, (0, 0, 0), q, color="#6B5846", bottom=False)
            # next to the way in the solid box keeps to the narrow width; the thick side wall covers the rest
            m.collide((2 * a if i in (1, N - 1) else w, top, r1 - r0), c, q)
            wf = 2 * r0 * tan
            m.box("brick", (wf + 0.1, top - low, 0.25), q @ np.array([0, (top + low) / 2, r0 - 0.05]), q, bevel=0)
            m.box("timber", (wf + 0.14, 0.09, 0.42), q @ np.array([0, top + 0.03, r0 - 0.02]), q, bevel=0.012)
            m.box("brick", (2 * (r0 + 1) * tan, 0.03, 1.5), q @ np.array([0, top + 0.015, r0 + 1.0]), q, bevel=0, skip="-y")
            if STAIRS.get(i) != k:
                p.put("lg_rail", q @ np.array([0, top, r0 + 0.18]), 360 * i / N, (wf / 4, 0.9, 1))
            if STAIRS.get(i) != k + 1:       # leave room at the foot of a stair
                crop = CROPS[(i * 2 + 3 * k) % len(CROPS)]
                p.put(f"lg_bed_{crop}", q @ np.array([0, top, r1 - 1.55]), 360 * i / N + 180 * (i % 2), (min(1.0, (w - 1.9) / 6.4), 1, 1.15))
        if i in STAIRS:
            k = STAIRS[i]
            r0, top = STEPS[k]
            low = STEPS[k - 1][1] if k else 0.0
            ld.stair(m, top - low, 2.7, 2.0, q @ np.array([0, low, r0 - 2.75]), 360 * i / N + 180)
        # the spoil bank outside
        slope = np.array([[42.5, -0.3], [30.4, WALL - 0.9]])
        ln, tilt = math.hypot(*(slope[0] - slope[1])), math.degrees(math.atan2(slope[1][1] - slope[0][1], slope[0][0] - slope[1][0]))
        w = 2 * (31 if i in (1, N - 1) else 42.5) * tan + 0.3
        at = q @ np.array([0, (slope[0][1] + slope[1][1]) / 2 - 0.6, slope[:, 0].mean() - 0.3])
        m.box("concrete", (w, 1.2, ln), at, q @ rx(tilt), bevel=0.2, color="#D8D4CC")
        m.collide((w, 1.2, ln), at, q @ rx(tilt))
        for _ in range(9):
            t, x = g.random(), g.uniform(-0.45, 0.45)
            b = slope[0] * t + slope[1] * (1 - t)
            s = g.uniform(0.15, 0.75)
            m.sphere("concrete", s, q @ np.array([x * 2 * b[0] * tan, b[1] + 0.05, b[0]]), seg=7, rings=4, squash=0.7, color="#8F8C87")
    # retaining walls each side of the wedge
    for s in (-1, 1):
        a = ry(s * 360 / N / 2)
        for k, (r0, top) in enumerate(STEPS):
            r1 = STEPS[k + 1][0] if k < 2 else R
            b = 1 / math.cos(math.pi / N)
            c = a @ np.array([-s * 0.05, top / 2, (r0 + r1) / 2 * b])
            m.box("brick", (0.3, top, (r1 - r0) * b + 0.3), c, a, bevel=0)
            m.collide((1.1, top, (r1 - r0) * b + 0.3), a @ np.array([s * 0.35, top / 2, (r0 + r1) / 2 * b]), a)
            m.box("timber", (0.44, 0.09, (r1 - r0) * b + 0.3), c + [0, top / 2 + 0.03, 0], a, bevel=0.01)
            p.put("lg_rail", a @ np.array([s * 0.12, top, (r0 + r1) / 2 * b]), s * 9 + 90, ((r1 - r0) * b / 4, 0.9, 1))
            m.sphere("lamp_warm", 0.1, a @ np.array([-s * 0.3, min(top - 0.4, 2.3), (r0 + r1) / 2 * b]), seg=8, rings=5)
        # and through the bank
        c = a @ np.array([s * 1.4, 2.6, 36.0])
        m.box("concrete", (2.6, 6.0, 11.4), c, a, bevel=0.03, solid=True)
    m.box("brick", (3.2, 0.03, 34), (0, 0.045, 29), bevel=0, skip="-y")
    # airlock porch
    t = ld.tunnel(Mesh(), 5, 6, 1.7, 1.9, look="solid")
    m.merge(t, (0, 0, R + 0.24 + 3))
    ld.swing(p, "door_outer", (0, 0, R + 6.4), 0, 1.5)
    ld.ring_door(p, "door_inner", R - 0.45, N, 0)
    ld.sign(m, "THE SUNKEN ACRE", 0.4, (0, 3.45, R + 6.42), w=5.0, sub="MIND THE STEPS")
    # the bottom: an old tree, a table, water
    p.put("lg_tree_broad", (-3.6, 0, -4.4), 15, 1.35)
    for x, z in ((-4, -6), (0, -6), (-4, -2), (0, -2), (4, -6)):
        p.put("lg_lawn", (x, 0.03, z), 90 * (x % 3))
    p.put("ld_table", (4.6, 0.03, 1.8), 25)
    m.lathe("rock", [(2.0, 0), (2.2, 0.5), (1.85, 0.55), (1.8, 0.1)], (-6.0, 0, 4.4), seg=24, color="#B5B2AC")
    m.cyl("glass_dark", 1.86, 0.38, (-6.0, 0, 4.4), seg=24, color="#6FA5A0")
    m.collide((3.6, 0.55, 3.6), (-6.0, 0.27, 4.4))
    p.put("lg_bench", (-7.4, 0, 0.6), 60)
    p.point("seat_pool", "seat", (-6.9, 0, 0.9), 1.3, yaw=240.0)
    p.put("lg_potting_bench", (8.4, 0, -4.6), -65)
    p.point("term_growers", "terminal", (7.4, 0, -4.1), 1.7, label="Growers' notes")
    p.put("ld_bunk", (9.8, 0, 3.4), -105)
    p.point("bed_1", "bed", (8.6, 0, 3.1), 1.4, label="Sleep")
    # lamps hanging on cables from the roof
    for i in range(10):
        q = ry(36 * i + 9)
        for r, y in ((21.5, 9.2), (10.5, 9.6)):
            if r < 12 and i % 2:
                continue
            c = q @ np.array([0, y, r])
            m.box("lamp_cool", (3.4, 0.06, 0.4), c, q, bevel=0, color="#FFF0D2")
            m.box("white", (3.6, 0.1, 0.6), c + [0, 0.09, 0], q, bevel=0.02, color=CREAM)
            for x in (-1.5, 1.5):
                m.rod("steel", c + q @ np.array([x, 0.1, 0]), c + q @ np.array([x, 13.0 - r * 0.12 - y + 0.8, 0]), 0.015, seg=4, color=BRONZE)
            if r > 12:
                p.light(c - [0, 0.2, 0], "#FFF0D2", 5.0, 15, spot=75, shadow=i in (3, 7), far=150)
    p.light((0, 9.0, 0), "#FFF0D2", 5.0, 18, far=150)
    p.put("ld_tank", (14, 0, 48.5), 20)
    p.put("lg_fuel_post", (-15.8, 0, PAD_Z), 90)
    p.point("term_fuel", "terminal", (-14.7, 0, PAD_Z), 1.8, label="Fuel pump")
    for x in (-3.2, 3.2):
        for z in (39.5, 43.5):
            p.put("lg_lamp_post", (x, 0, z))
    p.own_mesh("building", m)
    p.own_mesh("stones", ld.gravel(Mesh(), 110, 150, 15, "#8F8C87", mat="concrete", keep=lambda x, z: math.hypot(x, z) > 46 and math.hypot(x, z - PAD_Z) > 20), solid=False)
    ld.stand_in(p, "#A9A59D", 21, mat="concrete")
    p.probe((0, 8, 0), (61, 17, 61), "#B9BCA8", 0.9)
    p.volume("interior_acre", "interior", (0, 8, 0), (60, 16.5, 60))
    p.volume("interior_porch", "interior", (0, 2, R + 3.2), (5, 4.5, 6))
    p.volume("pad_1", "pad", (0, 15, PAD_Z), (36, 30, 36))
    p.spawn("arrive_1", (0, 0.05, 44), 0)
    p.spawn("pad_1", (0, 0.05, PAD_Z), 0)
    p.spawn("npc_grower", (2.5, 0.05, -1.5), 180)
    p.view("approach", (-44, 24, 74), (0, 3, 4), 60)
    p.view("wedge", (0.5, 1.75, 28.5), (-0.6, 2.6, 0), 78)
    p.view("bottom", (6.8, 1.75, 7.6), (-6, 3.4, -8), 82)
    top = side(N, 6) @ np.array([0, 5.4 + 1.72, 25.4])
    p.view("terrace", top, (-6, 1.2, -4), 82)
    return p
