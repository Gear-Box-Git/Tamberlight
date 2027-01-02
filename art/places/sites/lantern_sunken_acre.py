"""The Sunken Acre: terraces stepping down inside a ring of mine spoil on Hale, under one shallow glass roof.

Origin at the bottom, level with the ground outside. The spoil bank keeps radiation and grit off the crops.
The way in is a wedge cut through the terraces on the +Z side. Moon gravity: nothing here is powered floor.
"""
import math

import numpy as np

from ..kit import drift
from ..kit.mesh import Mesh, rx, ry, rz
from ..kit.place import Place
from ..kits.burrow import fbm
from ..kits import lantern_domes as ld
from ..kits import props_lantern as L
from ..kits import props_patchwork as sv
from ..kits.lantern import CROPS, KIT as GARDEN, path_light, put_bed, put_lawn, put_plant
from ..kits.lantern_domes import BRONZE, CREAM, side
from ..kits.station import KIT as STATION

# Hale, level dust 40 km from the nearest works. Ground varies 0.9 m over 50 m.
PLACEMENT = {"body": 4, "lat": 17.511, "lon": -21.056, "elevation": 37.4, "heading": 0.0}
N, R, WALL = 20, 30.0, 8.4
STEPS = ((13.0, 1.8), (18.6, 3.6), (24.2, 5.4))      # inner radius and top of each terrace
STAIRS = {3: 0, 17: 0, 6: 1, 14: 1, 9: 2, 11: 2}     # side: terrace it climbs to
PAD_Z = 63.0


def bank(u, v):
    """The drawn face of the spoil: loose ground tipped from the top, which runs out over the edge of the slab at its foot."""
    a, r = math.radians(360 / N * (N - 0.5 - u * (N - 1))), 30.3 + 15.4 * v
    at = np.array([math.sin(a), 0, math.cos(a)])
    line = WALL - 0.9 - (r - 30.4) * (WALL - 0.6) / 12.1
    on = min(max(line, 0), 1) * min((1 - v) * 4, 1)
    line += on * 0.5 * (fbm(at * r / 5, 3, 7) - 0.5)
    flat = 0.06 - 0.5 * max(r - 45.3, 0)
    return at * r * 1.004 + [0, max(line, flat) + max(0.6 - abs(line - flat), 0) ** 2 / 2.4, 0]


def porch_sides(m, z):
    """Outside the porch, either side: the air and water it runs on, for anyone who walks round it."""
    for s in (-1, 1):
        f = s * 2.70                                # face of the wall
        out = ry(90 * s)                            # +Z of a thing on the wall points away from it
        for y, r, c in ((0.34, 0.055, CREAM), (0.56, 0.035, BRONZE), (0.70, 0.022, BRONZE)):
            a, b = z - 2.3, z + 2.2
            m.tube("steel", [(f - s * 0.02, y, a), (f + s * 0.13, y, a), (f + s * 0.13, y, a + 0.12), (f + s * 0.13, y, b - 0.12), (f + s * 0.13, y, b), (f - s * 0.02, y, b)], r, seg=14, color=c)
            for e in (a, b):
                sv.collar(m, (f, y, e), out @ rx(90), r)
        for k in np.linspace(z - 1.8, z + 1.7, 4):   # brackets
            m.box("steel_dark", (0.2, 0.5, 0.04), (f + s * 0.1, 0.5, k), bevel=0.004)
        m.box("white_panel", (0.16, 0.62, 0.5), (f + s * 0.08, 1.16, z + 0.9), bevel=0.02, color="#7C9A86")      # meters
        for j, n in ((-0.11, 35), (0.11, -60)):
            sv.dial(m, (f + s * 0.16, 1.28, z + 0.9 + j), out, 0.075, n)
        m.box("steel_dark", (0.012, 0.16, 0.34), (f + s * 0.162, 1.0, z + 0.9), bevel=0.004)
        for j in (-0.15, 0.15):
            m.rod("steel", (f + s * 0.1, 0.70, z + 0.9 + j), (f + s * 0.1, 0.87, z + 0.9 + j), 0.016, seg=10, color=BRONZE)
        sv.handwheel(m, (f + s * 0.25, 0.34, z - 0.5), out @ rx(90), 0.12)
        m.rod("steel_dark", (f + s * 0.13, 0.34, z - 0.5), (f + s * 0.25, 0.34, z - 0.5), 0.016, seg=10)
        m.box("steel_dark", (0.03, 0.44, 0.9), (f + s * 0.015, 1.3, z - 0.9), bevel=0.006)      # air grille
        for j in range(7):
            m.box("white_panel", (0.05, 0.012, 0.84), (f + s * 0.035, 1.12 + 0.06 * j, z - 0.9), rz(-35 * s), bevel=0, color=CREAM)
        m.collide((0.3, 0.9, 4.6), (f + s * 0.12, 0.45, z))
        for j in range(3):                          # spare air, strapped to the wall
            sv.gas_bottle(m, (f + s * 0.34, 0.06, z + 1.25 + 0.27 * j), 90 * s, 1.25, 0.12, ("#33604F", "#33604F", "#8E221A")[j])
        m.box("steel_dark", (0.5, 0.06, 0.9), (f + s * 0.27, 0.03, z + 1.52), bevel=0.006)
        m.box("cloth", (0.014, 0.05, 0.86), (f + s * 0.465, 0.82, z + 1.52), bevel=0, color="#C8A23A")
        m.collide((0.5, 1.3, 0.9), (f + s * 0.27, 0.65, z + 1.52))


def build():
    p = Place("lantern_sunken_acre", [GARDEN, ld.KIT, STATION])
    m = Mesh()
    ld.footing(m, 45, color="#D8D4CC")
    dust = drift.lie(p, drift.DUST)
    ld.drift(m, [(45, 0), (18.5, PAD_Z)], 36, 1.6, **dust)
    ld.disc(m, "flagstone", 13, N, 0.03, 0.05, solid=False)
    ld.disc(m, "grown_floor", 18.5, 24, -0.012, 4.0, 0.9, True, (0, 0, PAD_Z))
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
            m.box("brick", (wf + 0.1, top - low, 0.25), q @ np.array([0, (top + low) / 2 - 0.012, r0 - 0.05]), q, bevel=0)
            m.collide((wf + 0.1, top - low, 0.25), q @ np.array([0, (top + low) / 2, r0 - 0.05]), q)
            m.box("timber", (wf + 0.14, 0.09, 0.42), q @ np.array([0, top + 0.03, r0 - 0.02]), q, bevel=0.012)
            m.box("brick", (2 * (r0 + 1) * tan, 0.03, 1.5), q @ np.array([0, top + 0.015, r0 + 1.0]), q, bevel=0, skip="-y")
            if STAIRS.get(i) != k:
                p.put("lg_rail", q @ np.array([0, top, r0 + 0.18]), 360 * i / N, (wf / 4, 0.9, 1))
            if STAIRS.get(i) != k + 1:       # leave room at the foot of a stair
                crop = CROPS[(i * 2 + 3 * k) % len(CROPS)]
                put_bed(p, crop, q @ np.array([0, top, r1 - 1.55]), 360 * i / N + 180 * (i % 2), (min(1.0, (w - 1.9) / 6.4), 1, 1.15))
        if i in STAIRS:
            k = STAIRS[i]
            r0, top = STEPS[k]
            low = STEPS[k - 1][1] if k else 0.0
            ld.stair(m, top - low, 2.7, 2.0, q @ np.array([0, low, r0 - 2.75]), 360 * i / N + 180)
        # the spoil bank outside
        slope = np.array([[42.5, -0.3], [30.4, WALL - 0.9]])
        ln, tilt = math.hypot(*(slope[0] - slope[1])), math.degrees(math.atan2(slope[1][1] - slope[0][1], slope[0][0] - slope[1][0]))
        w = 2 * (40 if i in (1, N - 1) else 42.5) * tan + 0.3
        at = q @ np.array([0, (slope[0][1] + slope[1][1]) / 2 - 0.6, slope[:, 0].mean() - 0.3])
        m.collide((w, 1.2, ln), at, q @ rx(tilt))
        m.collide((w, 1.2, 4.0), q @ np.array([0, -0.28, 42.1]), q @ rx(17))       # where the foot runs out
        for _ in range(9):
            t, x = g.random(), g.uniform(-0.45, 0.45)
            b = slope[0] * t + slope[1] * (1 - t)
            s = g.uniform(0.15, 0.75)
            ld.stone(m, q @ np.array([x * 2 * b[0] * tan, b[1] - 0.12 * s, b[0]]), s, g, "loose_rock", "#A5A09A")
            if s > 0.3:
                m.collide((1.6 * s, 1.1 * s, 1.4 * s), q @ np.array([x * 2 * b[0] * tan, b[1] - 0.12 * s, b[0]]), q @ rx(tilt))
    m.sheet("hill_dust", bank, 200, 34, color=dust["color"], both=False)
    # retaining walls each side of the wedge
    for s in (-1, 1):
        a = ry(s * 360 / N / 2)
        for k, (r0, top) in enumerate(STEPS):
            r1 = STEPS[k + 1][0] if k < 2 else R
            b = 1 / math.cos(math.pi / N)
            c = a @ np.array([-s * 0.05, top / 2, (r0 + r1) / 2 * b])
            m.box("brick", (0.3, top, (r1 - r0) * b + 0.3), c - [0, 0.02, 0], a, bevel=0)
            m.collide((1.1, top, (r1 - r0) * b + 0.3), a @ np.array([s * 0.35, top / 2, (r0 + r1) / 2 * b]), a)
            m.box("timber", (0.44, 0.09, (r1 - r0) * b + 0.3), c + [0, top / 2 + 0.036, 0], a, bevel=0.01)
            p.put("lg_rail", a @ np.array([s * 0.12, top, (r0 + r1) / 2 * b]), s * 9 + 90, ((r1 - r0) * b / 4, 0.9, 1))
            L.wall_lamp(m, a @ np.array([-s * 0.2, min(top - 0.4, 2.3), (r0 + r1) / 2 * b]), s * 360 / N / 2 - 90 * s, scale=1.3)
        # and through the bank
        c = a @ np.array([s * 1.4, 2.6, 36.0])
        m.box("concrete", (2.6, 6.0, 11.4), c, a, bevel=0.03, solid=True)
    m.box("brick", (3.2, 0.03, 34), (0, 0.045, 29), bevel=0, skip="-y")
    # airlock porch
    t = ld.tunnel(Mesh(), 5, 6, 1.7, 1.9, look="solid")
    m.merge(t, (0, 0, R + 0.24 + 3))
    ld.swing(p, "door_outer", (0, 0.065, R + 6.328), 0, 1.5)
    ld.ring_door(p, "door_inner", R, N, 0, 0.065, inside=True)
    L.batten(m, (0, 3.5, R + 3.24), 0, 1.8, 0.12, every=1.4)
    for s in (-1, 1):       # pressed plants from the terraces, under the sill
        L.specimens(m, (s * 2.499, 1.32, R + 3.0), -90 * s, 7, 1, 50 if s < 0 else 60)
    porch_sides(m, R + 3.24)
    p.light((0, 2.9, R + 3.24), "#FFE9BE", 2.4, 7, far=60)
    m.printed("lantern", "g_bees", at=(1.78, 1.6, R + 6.058), rot=ry(180), hold="four")
    ld.sign(m, "THE SUNKEN ACRE", 0.4, (0, 3.45, R + 6.34), w=5.0, sub="MIND THE STEPS")
    # the bottom: an old tree, a table, water
    put_plant(p, "lg_tree_broad", (-3.6, 0, -4.4), 15, 1.35)
    for x, z in ((-4, -6), (0, -6), (-4, -2), (0, -2), (4, -6)):
        put_lawn(p, (x, 0.03, z), 90 * (x % 3))
    p.put("ld_table", (4.6, 0.03, 1.8), 25)
    L.round_pool(m, (-6.0, 0.03, 4.4), 1.8, 0.5, 0.34, 0.38, seed=3, lilies=7)
    for k in range(4):
        m.collide((4.3, 0.53, 1.75), (-6.0, 0.265, 4.4), ry(45 * k))
    p.put("lg_bench", (-7.4, 0, 0.6), 60)
    p.point("seat_pool", "seat", (-6.9, 0, 0.9), 1.3, yaw=240.0)
    p.put("lg_potting_bench", (8.4, 0, -4.6), -65)
    p.point("term_growers", "terminal", (7.4, 0, -4.1), 1.7, label="Growers' notes")
    p.put("ld_bunk", (9.8, 0, 3.4), -105)
    p.point("bed_1", "bed", (8.6, 0, 3.1), 1.4, label="Sleep")
    # lamps hanging on cables from the roof
    for i in range(10):
        q = ry(36 * i + 9)
        for r, y in ((21.28, 9.2), (7.79, 9.6)):       # straight below two of the roof's rings
            if r < 12 and i % 2:
                continue
            c = q @ np.array([0, y, r])
            L.batten(m, c, 36 * i + 9, 3.6, 0.12, 0.6, 3)
            for x in (-1.6, 1.6):        # the ring curves away a little, so the wires lean out to it
                up = WALL + 0.2 + 7.0 * math.sqrt(1 - (r / (R + 0.1)) ** 2)
                m.rod("steel", c + q @ np.array([x, 0.06, 0]), q @ np.array([x, up, math.sqrt(r * r - x * x)]), 0.009, seg=6, color=BRONZE)
            if r > 12:
                p.light(c - [0, 0.2, 0], "#FFE9BE", 11.0, 17, spot=78, shadow=i in (3, 7), far=150)
    p.light((0, 8.6, 0), "#FFE9BE", 12.0, 20, far=150)
    m.box("concrete", (7, 4, 5), (14, -2.02, 48.5), ry(20), bevel=0, skip="-y", color=0.9, solid=True)
    p.put("ld_tank", (14, -0.02, 48.5), 20)
    p.put("lg_fuel_post", (-15.8, 0, PAD_Z), 90)
    p.point("term_fuel", "terminal", (-14.7, 0, PAD_Z), 1.8, label="Fuel pump")
    for x in (-3.2, 3.2):
        for z in (39.5, 43.5):
            p.put("lg_lamp_post", (x, 0, z))
    path_light(p, (0, 0, 41.5), 3.6, 11)
    p.own_mesh("building", m)
    p.own_mesh("stones", ld.gravel(Mesh(), 90, 150, 15, "#A5A09A", keep=lambda x, z: abs(x) < 44 and -44 < z < 80 and math.hypot(x, z) > 46 and math.hypot(x, z - PAD_Z) > 20, y=-0.03), solid=False)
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
