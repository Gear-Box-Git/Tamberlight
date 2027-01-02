"""The Quiet Lawn: a small Lantern Gardens clinic on Oru, built round a lawn under glass.

Origin on the lawn, ground at y=0. Reception and the pad are towards +Z. Four wards open off the lawn.
"""
import math

import numpy as np

from ..kit import drift
from ..kit.mesh import Mesh, rx, ry, rz
from ..kit.place import Place
from ..kits import lantern_domes as ld
from ..kits import props
from ..kits import props_lantern as L
from ..kits.lantern import KIT as GARDEN, path_light, put_bed, put_lawn, put_plant
from ..kits.lantern_domes import CREAM, side
from ..kits.station import KIT as STATION

# Oru, open sand plain south of Vantry. Ground varies 1.5 m over 50 m.
PLACEMENT = {"body": 2, "lat": -11.164, "lon": 4.385, "elevation": 326.2, "heading": 0.0}
R, N, H = 12.0, 12, 3.2
OUT = R + 0.24
WARD_L, RECEPTION_L = 11.0, 9.0
PAD_Z = 43.0
WARDS = (2, 4, 8, 10)


def head_rail(m, at, q):
    """What hangs over a ward bed: a rail with sockets, gas taps, a call button and a reading lamp. `at` is on the wall, which looks to +Z."""
    f = lambda x, y, z: np.asarray(at, float) + q @ np.array([x, y, z])
    m.box("enamel", (1.5, 0.16, 0.055), f(0, 0, 0.0275), q, bevel=0.008, color="#D8DCD6")
    for x in (-0.751, 0.751):
        m.box("steel_dark", (0.012, 0.164, 0.06), f(x, 0, 0.03), q, bevel=0.003)
    for x in (-0.58, -0.44):        # sockets
        m.box("white", (0.1, 0.1, 0.01), f(x, 0, 0.059), q, bevel=0.004)
        for e in (-0.02, 0.02):
            m.box("rubber", (0.008, 0.022, 0.002), f(x + e, 0, 0.0645), q, bevel=0)
    for x, mat in ((0.12, "paint_white"), (0.28, "yellow")):        # gas taps
        m.cyl("steel_satin", 0.034, 0.014, f(x, 0, 0.055), q @ rx(90), seg=16)
        m.cyl(mat, 0.024, 0.016, f(x, 0, 0.069), q @ rx(90), seg=12)
        m.cyl("steel_dark", 0.009, 0.012, f(x, 0, 0.085), q @ rx(90), seg=8)
    m.box("steel_dark", (0.07, 0.1, 0.012), f(0.5, 0, 0.061), q, bevel=0.004)
    m.cyl("lamp_amber", 0.014, 0.008, f(0.5, 0, 0.067), q @ rx(90), seg=12, color=0.6)
    m.box("steel_satin", (0.5, 0.035, 0.07), f(-0.12, 0.13, 0.06), q, bevel=0.01)        # the lamp, on two feet
    m.box("lamp_warm", (0.46, 0.006, 0.045), f(-0.12, 0.111, 0.06), q, bevel=0, color=0.5)
    for x in (-0.3, 0.06):
        m.box("steel_dark", (0.03, 0.05, 0.025), f(x, 0.1, 0.0125), q, bevel=0)


def ward_end(m, at, q, notice):
    """A clock, a notice board and a row of coat hooks on a ward's end wall, which looks to +Z."""
    f = lambda x, y, z: np.asarray(at, float) + q @ np.array([x, y, z])
    m.cyl("steel_dark", 0.19, 0.045, f(0, 2.55, 0), q @ rx(90), seg=40)
    m.cyl("paint_white", 0.168, 0.004, f(0, 2.55, 0.045), q @ rx(90), seg=40)
    for k in range(12):
        m.box("steel_dark", (0.008, 0.026 if k % 3 else 0.04, 0.002), f(0.145 * math.sin(k * math.pi / 6), 2.55 + 0.145 * math.cos(k * math.pi / 6), 0.05), q @ rz(-30 * k), bevel=0)
    for deg, long, w in ((-312, 0.085, 0.012), (-144, 0.13, 0.008)):
        r = rz(deg)
        m.box("steel_dark", (w, long, 0.002), f(*(np.array([0, 2.55, 0.0525]) + r @ np.array([0, long / 2 - 0.015, 0]))), q @ r, bevel=0)
    m.box("timber", (1.3, 0.9, 0.022), f(-1.6, 1.62, 0.011), q, bevel=0.004)
    m.box("timber_pale", (1.22, 0.82, 0.004), f(-1.6, 1.62, 0.0235), q, bevel=0)
    m.printed("lantern", notice, at=f(-1.85, 1.66, 0.0258), rot=q, hold="four")
    m.printed("lantern", "g_bees", at=f(-1.3, 1.62, 0.0258), rot=q, hold="two")
    m.box("timber", (1.1, 0.1, 0.022), f(1.6, 1.72, 0.011), q, bevel=0.004)
    for x in (1.18, 1.46, 1.74, 2.02):
        m.tube("steel_satin", [f(x, 1.735, 0.02), f(x, 1.73, 0.07), f(x, 1.745, 0.09), f(x, 1.77, 0.095)], 0.006, 8)


def build():
    p = Place("lantern_quiet_lawn", [GARDEN, ld.KIT, STATION])
    m = Mesh()
    ld.footing(m, 27.5)
    ld.drift(m, [(27.5, 0), (18, PAD_Z)], 33, **drift.lie(p, drift.SAND))
    ld.pad(m, 17, "1", (0, 0.0, PAD_Z), 180, solid=False)
    ld.disc(m, "grown_floor", 18, 24, -0.012, 4.0, 0.9, True, (0, 0, PAD_Z))
    ld.ring_wall(m, R, N, H, doors=(0, 6, *WARDS))
    ld.dome(m, R + 0.1, 7.5, H + 0.2)
    ld.disc(m, "terrazzo", R, N, 0.03, 0.05, solid=False)
    for k in range(6):       # lamps on brackets over the windows round the lawn
        a = 60 * k + 30
        d = ry(a)
        L.batten(m, d @ np.array([0, 2.86, R - 0.42]), a, 1.8, 0.31, every=1.4)
        for x in (-0.7, 0.7):
            m.box("steel_dark", (0.03, 0.03, 0.52), d @ np.array([x, 3.178, R - 0.2]), d, bevel=0.004)
    # wards: white tunnels with a glass strip along the crown
    for i in WARDS:
        q, a = side(N, i), 360 * i / N
        c = q @ np.array([0, 0, OUT + WARD_L / 2])
        t = ld.tunnel(Mesh(), 7, WARD_L, 1.7, 2.2, door_a=True, door_b=False, look="white")
        t.box("tile_white", (7.0, 0.03, WARD_L), (0, 0.015, 0), bevel=0, skip="-y", color="#D8E2D2")
        m.merge(t, c, q)
    names = {2: "HEARTS & LUNGS", 4: "BONES", 8: "SLEEP", 10: "SURGERY"}
    bed = 0
    for i in WARDS:
        q, a = side(N, i), 360 * i / N
        at = lambda x, y, z: q @ np.array([x, y, OUT + z])
        ld.sign(m, names[i], 0.2, q @ np.array([0, 2.92, R - 0.029]), q @ ry(180), w=2.8)
        ld.sign(m, "THE LAWN", 0.17, at(0, 3.24, 0.215), q, w=1.5)  # over the end of the dome's rib
        p.light(at(0, 3.2, 3.5), "#FFF3E0", 1.8, 7, far=50)
        p.light(at(0, 3.2, 8.5), "#FFF3E0", 1.5, 7, far=50)
        if i == 10:          # operating room
            p.put("ld_sick_bed", at(0, 0.027, 6.5), a)
            bed += 1
            p.point(f"bed_ward_{bed}", "bed", at(-1.1, 0, 6.5), 1.5, label="Treatment")
            m.box("enamel", (0.7, 0.05, 0.4), at(0, 3.815, 5.5), q, bevel=0.01, color="#D8DCD6")
            L.surgeon_lamp(m, at(0, 3.79, 5.5), a - 90, 1.62)
            back = lambda x, y, z: at(x, y, z + 0.13)      # against the end wall
            L.cupboards(m, back(-1.9, 0.03, 10.4), a + 180, 2.7, n=5, drawers=(1, 3))
            m.collide((2.7, 0.93, 0.58), back(-1.9, 0.48, 10.4), q)
            L.shelter_screen(m, back(-1.5, 0.93, 10.42), a + 180, "lantern_theatre", (0.62, 0.4))
            L.keys(m, back(-1.5, 0.93, 10.22), a + 180)
            m.box("steel_satin", (0.5, 0.012, 0.3), back(-2.4, 0.937, 10.36), q, bevel=0.003)     # instruments on a tray, under a cloth's edge
            for k in range(6):
                m.rod("steel_clean", back(-2.58 + 0.055 * k, 0.948, 10.27), back(-2.58 + 0.055 * k, 0.948, 10.41 - 0.01 * (k % 3)), 0.0035, seg=6, caps=True)
            L.goods_jar(m, back(-3.0, 0.93, 10.45), a + 180, "#D8D2C4", "SWABS", 0.17, 0.05, "#A3A7A9")
            L.goods_jar(m, back(-0.75, 0.93, 10.45), a + 180, "#C9DAD8", "SALINE", 0.2, 0.05, "#A3A7A9")
            p.point("term_treatment", "terminal", at(-2.0, 0, 8.9), 1.5, label="Treatment")
            p.put("pr_locker", at(2.0, 0, 10.565), a + 180, tint="#E6EEE4")
            continue
        ward_end(m, at(0, 0, WARD_L - 0.18), q @ ry(180), "g_hands" if i != 8 else "g_walk")
        for s in (-1, 1):
            for k in range(3):
                bed += 1
                p.put("ld_sick_bed", at(s * 2.35, 0.027, 2.2 + 3.1 * k), a - 90 * s)
                p.point(f"bed_ward_{bed}", "bed", at(s * 0.7, 0, 2.2 + 3.1 * k), 1.4, label="Rest")
                head_rail(m, at(s * 3.5, 1.36, 2.2 + 3.1 * k), q @ ry(-90 * s))
    # reception, an airlock between pad and lawn
    z0 = OUT + RECEPTION_L / 2
    t = ld.tunnel(Mesh(), 8, RECEPTION_L, 1.7, 2.6, look="white")
    t.box("terrazzo", (8.0, 0.03, RECEPTION_L), (0, 0.015, 0), bevel=0, skip="-y")
    m.merge(t, (0, 0, z0))
    ld.swing(p, "door_reception", (0, 0, OUT + RECEPTION_L + 0.088), 0, 1.4)
    ld.ring_door(p, "door_lawn", R, N, 0, inside=True)
    e = Mesh()       # desk: boarded front and a high top for visitors, a working top and drawers behind
    e.box("timber_dark", (2.5, 0.08, 0.56), (0, 0.04, -0.02), bevel=0)
    for k in range(13):
        L.plank(e, "timber", (0.198, 0.96, 0.03), (-1.2 + 0.2 * k, 0.57, 0.3), color=0.85 + 0.15 * ((k * 5) % 7) / 6)
    for x in (-1.285, 1.285):
        L.plank(e, "timber", (0.678, 0.955, 0.03), (x, 0.57, -0.022), ry(90))
    e.box("terrazzo", (2.7, 0.045, 0.36), (0, 1.0725, 0.22), bevel=0.01)
    e.box("timber_pale", (2.54, 0.035, 0.6), (0, 0.76, -0.02), bevel=0.006)
    for x in (-0.95, 0.95):
        L.cupboards(e, (x, 0.06, -0.06), 180, 0.62, 0.5, 0.68, 1, "timber_pale", 1.0, "timber_pale", (0,), 0.02)
    L.shelter_screen(e, (0.35, 0.778, 0.0), 180, "lantern_desk", (0.46, 0.28))
    L.keys(e, (0.35, 0.778, -0.2), 180)
    props.mug(e, (-0.05, 0.778, -0.12), 40, "#7E9A62")
    props.clipboard(e, (-0.75, 0.778, -0.1), 170, "lan_visits")
    L.clay_pot(e, (-1.05, 1.095, 0.24), 0, 0.07, 0.12, "flower", 1)
    e.lathe("steel_satin", [(0, 0), (0.04, 0.0), (0.042, 0.008), (0.034, 0.035), (0.012, 0.045), (0.005, 0.05), (0.005, 0.058), (0, 0.06)], (0.95, 1.095, 0.24), seg=20, crease=50)
    e.collide((2.7, 1.1, 0.72), (0, 0.55, 0))
    m.merge(e, (-2.3, 0.02, z0 + 0.6), ry(90))
    L.stool(m, (-3.1, 0.03, z0 + 0.3), 0, 0.5)
    p.point("term_reception", "terminal", (-1.2, 0, z0 + 0.6), 1.5, label="Reception")
    for z in (z0 - 2.4, z0 + 0.2):
        p.put("lg_bench", (3.3, 0, z), -90)
    p.put("lg_planter", (3.4, 0, z0 + 2.4), 90)
    p.light((0, 3.4, z0), "#FFF3E0", 2.4, 9, far=60)
    ld.sign(m, "THE LAWN", 0.2, (0, 3.24, OUT + 0.215), w=1.7)       # over the end of the dome's rib
    ld.sign(m, "THE QUIET LAWN", 0.42, (0, 3.5, OUT + RECEPTION_L + 0.1), w=5.6, sub="CLINIC. ALL WELCOME. NO GUNS.")
    # the lawn
    for x in (-6, -2, 2, 6):
        for z in (-6, -2, 2, 6):
            if abs(x) + abs(z) < 11:
                put_lawn(p, (x, 0.02, z), 90 * ((x + z) % 4))
                for a, b in ((4, 0), (-4, 0), (0, 4), (0, -4)):  # a timber edge where the lawn stops
                    if max(abs(x + a), abs(z + b)) > 7 or abs(x + a) + abs(z + b) >= 11:
                        m.box("timber", (0.1 if a else 4.1, 0.1, 4.1 if a else 0.1), (x + a / 2, 0.035, z + b / 2), bevel=0.012)
    put_plant(p, "lg_tree_broad", (-1.2, 0, -1.0), 30, 1.05)
    put_plant(p, "lg_tree_apple", (5.2, 0, -4.6), 0, 0.85)
    for k, (x, z, yaw) in enumerate(((3.6, 2.4, 235), (-4.6, 3.2, 130), (0.6, -5.6, 5))):
        p.put("lg_bench", (x, 0, z), yaw)
        f = ry(yaw) @ np.array([0, 0, 0.6])
        p.point(f"seat_lawn_{k + 1}", "seat", (x + f[0], 0, z + f[2]), 1.2, yaw=yaw + 180.0)
    p.put("ld_hammock", (-6.2, 0, -2.6), 60)
    p.light((0, 7.5, 0), "#FFEBC4", 10.0, 18, shadow=True, far=120)
    for x, z in ((8, 5.5), (-8, 5.5), (8, -5.5), (-8, -5.5)):       # from the battens round the wall, in under the trees
        p.light((x, 2.7, z), "#FFEBC4", 2.6, 10, far=70)
    # herb beds behind, reached by the back door
    ld.ring_door(p, "door_herbs", R, N, 6, seconds=1.4)
    m.box("steel_dark", (2.9, 0.04, 0.4), (0, -0.005, -OUT - 0.14), bevel=0.004)        # door sill
    for k in range(3):
        for s in (-1, 1):
            put_plant(p, "lg_hedge", (s * 3.4, 0, -14.6 - 3.1 * k), 0, (0.9, 0.9, 1))
    for s in (-1, 1):
        p.put("lg_lamp_post", (1.6 * s, 0, -19.65))
    path_light(p, (0, 0, -19.65), 3.0, 11)
    for k in range(2):
        put_bed(p, ("lettuce", "bean")[k], (0, 0, -17.0 - 5.3 * k), 90, 0.75)
    p.put("ld_tank", (-13, 0, -20.5), 35)
    p.put("ld_tank", (-17.5, 0, -16.5), 55)
    p.put("ld_turbine", (13.5, 0, -20.5), 20)
    p.put("lg_fuel_post", (15.6, 0, PAD_Z - 4), -90)
    p.point("term_fuel", "terminal", (14.6, 0, PAD_Z - 4), 1.8, label="Fuel pump")
    for s in (-1, 1):
        for z in (23.4, 26.4):
            p.put("lg_lamp_post", (2.3 * s, 0, z))
    path_light(p, (0, 0, 24.9), 3.4, 10)
    p.own_mesh("building", m)
    s = ld.gravel(Mesh(), 66, 160, 5, "#C08E68", lambda x, z: abs(x) < 27 and -27 < z < 60 and np.hypot(x, z) > 29 and np.hypot(x, z - PAD_Z) > 20)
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
