"""The Quiet Lawn: a small Lantern Gardens clinic on Oru, built round a lawn under glass.

Origin on the lawn, ground at y=0. Reception and the pad are towards +Z. Four wards open off the lawn.
"""
import numpy as np

from ..kit.mesh import Mesh, ry
from ..kit.place import Place
from ..kits import lantern_domes as ld
from ..kits.lantern import KIT as GARDEN
from ..kits.lantern_domes import CREAM, side
from ..kits.station import KIT as STATION

# Oru, open sand plain south of Vantry. Ground varies 1.5 m over 50 m.
PLACEMENT = {"body": 2, "lat": -11.164, "lon": 4.385, "elevation": 326.2, "heading": 0.0}
R, N, H = 12.0, 12, 3.2
OUT = R + 0.24
WARD_L, RECEPTION_L = 11.0, 9.0
PAD_Z = 43.0
WARDS = (2, 4, 8, 10)


def build():
    p = Place("lantern_quiet_lawn", [GARDEN, ld.KIT, STATION])
    m = Mesh()
    ld.footing(m, 27.5)
    ld.pad(m, 17, "1", (0, 0.0, PAD_Z), 180, solid=False)
    ld.disc(m, "concrete", 18, 24, 0.0, 4.0, 0.9, True, (0, 0, PAD_Z))
    ld.ring_wall(m, R, N, H, doors=(0, 6, *WARDS))
    ld.dome(m, R + 0.1, 7.5, H + 0.2)
    ld.disc(m, "terrazzo", R, N, 0.03, 0.05, solid=False)
    for k in range(8):       # light brackets round the lawn
        d = ry(45 * k + 22.5)
        m.box("lamp_cool", (1.6, 0.05, 0.16), d @ np.array([0, 3.0, R - 0.5]), d, bevel=0, color="#FFF0D2")
    # wards: white tunnels with a glass strip along the crown
    for i in WARDS:
        q, a = side(N, i), 360 * i / N
        c = q @ np.array([0, 0, OUT + WARD_L / 2])
        t = ld.tunnel(Mesh(), 7, WARD_L, 1.7, 2.2, door_a=True, door_b=False, look="white")
        t.box("tile_white", (6.9, 0.03, WARD_L), (0, 0.015, 0), bevel=0, skip="-y", color="#D8E2D2")
        t.box("green", (6.95, 0.8, 0.02), (0, 0.5, WARD_L / 2 - 0.2), bevel=0, color="#D5E5D0")
        m.merge(t, c, q)
    names = {2: "HEARTS & LUNGS", 4: "BONES", 8: "SLEEP", 10: "SURGERY"}
    bed = 0
    for i in WARDS:
        q, a = side(N, i), 360 * i / N
        at = lambda x, y, z: q @ np.array([x, y, OUT + z])
        ld.sign(m, names[i], 0.2, q @ np.array([0, 2.92, R - 0.1]), q @ ry(180), w=2.8)
        p.light(at(0, 3.2, 3.5), "#FFF3E0", 1.8, 7, far=50)
        p.light(at(0, 3.2, 8.5), "#FFF3E0", 1.5, 7, far=50)
        if i == 10:          # operating room
            p.put("ld_sick_bed", at(0, 0.03, 6.5), a)
            bed += 1
            p.point(f"bed_ward_{bed}", "bed", at(-1.1, 0, 6.5), 1.5, label="Treatment")
            for s in (-1, 1):
                m.rod("steel_bright", at(s * 1.2, 3.4, 6.2), at(s * 0.45, 2.35, 6.4), 0.03, seg=6)
                m.cyl("lamp_cool", 0.32, 0.06, at(s * 0.45, 2.27, 6.4), seg=20, color=0.8)
            m.box("white", (2.6, 0.9, 0.55), at(-2.1, 0.48, 9.9), q, bevel=0.02, solid=True)
            m.box("screen_lit", (0.9, 0.55, 0.04), at(-2.1, 1.5, 10.5), q, bevel=0, color=0.55)
            p.point("term_treatment", "terminal", at(-2.0, 0, 8.9), 1.5, label="Treatment")
            p.put("pr_locker", at(2.0, 0, 10.2), a + 180, tint="#E6EEE4")
            continue
        for s in (-1, 1):
            for k in range(3):
                bed += 1
                p.put("ld_sick_bed", at(s * 2.35, 0.03, 2.2 + 3.1 * k), a - 90 * s)
                p.point(f"bed_ward_{bed}", "bed", at(s * 0.7, 0, 2.2 + 3.1 * k), 1.4, label="Rest")
    # reception, an airlock between pad and lawn
    z0 = OUT + RECEPTION_L / 2
    t = ld.tunnel(Mesh(), 8, RECEPTION_L, 1.7, 2.6, look="white")
    t.box("terrazzo", (7.9, 0.03, RECEPTION_L), (0, 0.015, 0), bevel=0, skip="-y")
    m.merge(t, (0, 0, z0))
    ld.swing(p, "door_reception", (0, 0, OUT + RECEPTION_L + 0.12), 0, 1.4)
    ld.ring_door(p, "door_lawn", R - 0.45, N, 0)
    m.box("timber", (2.6, 1.05, 0.7), (-2.3, 0.53, z0 + 0.6), ry(90), bevel=0.03, solid=True)
    m.box("terrazzo", (2.7, 0.05, 0.8), (-2.3, 1.08, z0 + 0.6), ry(90), bevel=0.01)
    m.box("screen_lit", (0.5, 0.34, 0.03), (-2.4, 1.32, z0), ry(90), bevel=0, color=0.55)
    p.point("term_reception", "terminal", (-1.2, 0, z0 + 0.6), 1.5, label="Reception")
    for z in (z0 - 2.4, z0 + 0.2):
        p.put("lg_bench", (3.3, 0, z), -90)
    p.put("lg_planter", (3.4, 0, z0 + 2.4), 90)
    p.light((0, 3.4, z0), "#FFF3E0", 2.4, 9, far=60)
    ld.sign(m, "THE QUIET LAWN", 0.42, (0, 3.5, OUT + RECEPTION_L + 0.16), w=5.6, sub="CLINIC. ALL WELCOME. NO GUNS.")
    # the lawn
    for x in (-6, -2, 2, 6):
        for z in (-6, -2, 2, 6):
            if abs(x) + abs(z) < 11:
                p.put("lg_lawn", (x, 0.02, z), 90 * ((x + z) % 4))
    p.put("lg_tree_broad", (-1.2, 0, -1.0), 30, 1.05)
    p.put("lg_tree_apple", (5.2, 0, -4.6), 0, 0.85)
    for k, (x, z, yaw) in enumerate(((3.6, 2.4, 235), (-4.6, 3.2, 130), (0.6, -5.6, 5))):
        p.put("lg_bench", (x, 0, z), yaw)
        f = ry(yaw) @ np.array([0, 0, 0.6])
        p.point(f"seat_lawn_{k + 1}", "seat", (x + f[0], 0, z + f[2]), 1.2, yaw=yaw + 180.0)
    p.put("ld_hammock", (-6.2, 0, -2.6), 60)
    p.light((0, 7.5, 0), "#FFF0D2", 5.0, 16, shadow=True, far=120)
    # herb beds behind, reached by the back door
    ld.ring_door(p, "door_herbs", R, N, 6, seconds=1.4)
    for k in range(3):
        for s in (-1, 1):
            p.put("lg_hedge", (s * 3.4, 0, -14.6 - 3.1 * k), 0, (0.9, 0.9, 1))
    p.put("ld_tank", (-13, 0, -20.5), 35)
    p.put("ld_tank", (-17.5, 0, -16.5), 55)
    p.put("ld_turbine", (13.5, 0, -20.5), 20)
    p.put("lg_fuel_post", (15.6, 0, PAD_Z - 4), -90)
    p.point("term_fuel", "terminal", (14.6, 0, PAD_Z - 4), 1.8, label="Fuel pump")
    for s in (-1, 1):
        for z in (23.4, 26.4):
            p.put("lg_lamp_post", (2.3 * s, 0, z))
    p.own_mesh("building", m)
    s = ld.gravel(Mesh(), 90, 160, 5, "#A8714F", lambda x, z: np.hypot(x, z) > 29 and np.hypot(x, z - PAD_Z) > 20)
    p.own_mesh("stones", s, solid=False)
    ld.stand_in(p, "#C08A66", 3)
    p.probe((0, 3.4, 0), (25, 7.5, 25), "#B9C0AC", 0.8)
    for i in WARDS:
        c = side(N, i) @ np.array([0, 2, OUT + WARD_L / 2])
        p.probe(c, (10, 4.2, 10), "#C6CBC4", 0.6)
    p.volume("interior_lawn", "interior", (0, 5, 0), (25, 11, 25))
    p.volume("interior_reception", "interior", (0, 2, z0), (8, 5, RECEPTION_L))
    for i in WARDS:
        c = side(N, i) @ np.array([0, 2, OUT + WARD_L / 2])
        p.volume(f"interior_ward_{i}", "interior", c, (12, 5, 12))
    p.volume("pad_1", "pad", (0, 15, PAD_Z), (36, 30, 36))
    p.spawn("arrive_1", (0, 0.05, 26.5), 0)
    p.spawn("pad_1", (0, 0.05, PAD_Z), 0)
    p.spawn("npc_doctor", (0, 0.05, 9.5), 180)
    p.view("approach", (-19, 6.5, 53), (1, 3.5, 6), 62)
    p.view("lawn", (3.4, 1.75, 9.0), (-2, 2.4, -4), 80)
    q = side(N, 2)
    p.view("ward", q @ np.array([0.6, 1.75, OUT + 0.6]), q @ np.array([-0.6, 1.1, OUT + 9]), 80)
    p.view("reception", (2.6, 1.75, OUT + 1), (-2.4, 1.4, OUT + 8), 80)
    return p
