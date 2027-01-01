"""Long Acre: a working Lantern Gardens farm on Oru. Four long greenhouses off one packing hall.

Origin in the middle of the hall, ground at y=0. Greenhouses run towards -Z, the pad and yard lie at +Z.
"""
import math

import numpy as np

from ..kit import drift
from ..kit.mesh import Mesh, rx, ry
from ..kit.place import Place
from ..kits import lantern_domes as ld
from ..kits import props
from ..kits import props_lantern as L
from ..kits.lantern import KIT as GARDEN, path_light, put_bed, put_plant
from ..kits.screens import KIT as SCREENS
from ..kits.station import KIT as STATION

# Oru, scrub flat in the valley west of Vantry. Ground varies 1.4 m over 50 m.
PLACEMENT = {"body": 2, "lat": 20.634, "lon": -12.233, "elevation": -640.6, "heading": 0.0}
HW, HD, WH = 28.0, 4.0, 4.0          # hall half width and half depth, wall height
TX, TL, TW = (-18.0, -6.0, 6.0, 18.0), 42.0, 8.0
CROP = (("tomato", "lettuce"), ("bean", "berry"), ("wheat", "wheat"), (None, "cabbage"))
PAD_Z = 33.0


def hall(p, m):
    m.box("concrete", (2 * HW, 0.03, 2 * HD), (0, 0.015, 0), bevel=0, skip="-y", color=1.0)
    def face(at, yaw, doorway=False):
        r = ry(yaw)
        n = "lg_wall_door" if doorway else "lg_wall"
        p.put(n, at, yaw)
        p.put(n, np.asarray(at, float) + r @ np.array([0, 0, -0.5]), yaw + 180)
    for i in range(14):
        x = -26.0 + 4 * i
        face((x, 0, -HD), 0, x in TX)
        face((x, 0, HD), 180, x in (-10.0, 14.0))
    for s in (-1, 1):
        for z in (-2, 2):
            face((s * HW, 0, z), -90 * s)
    # long low roof with a glass ridge
    for s in (-1, 1):
        q = rx(14 * s)
        m.box("sign_green", (2 * HW + 2.4, 0.14, 4.6), (0, WH + 0.75, s * 3.1), q, bevel=0.02)
        m.collide((2 * HW + 2.4, 0.2, 4.6), (0, WH + 0.75, s * 3.1), q)
        for i in range(29):
            m.box("sign_green", (0.07, 0.07, 4.6), (-HW + 2 * i, WH + 0.85, s * 3.1), q, bevel=0, skip="-y")
        m.box("glass", (2 * HW, 0.05, 1.1), (0, WH + 1.55, s * 0.5), rx(30 * s), bevel=0)
    m.box("sign_green", (2 * HW + 0.5, 0.035, 0.2), (0, WH + 1.835, 0), bevel=0.01)     # ridge cap over the joint in the glass
    for i in range(15):
        x = -HW + 4 * i
        m.box("timber", (0.16, 0.26, 2 * HD + 0.4), (x, WH - 0.1, 0), bevel=0.02)
        for s in (-1, 1):
            m.beam("timber", (x, WH, s * HD), (x, WH + 1.55, s * 0.4), 0.13)
        m.box("timber", (0.15, 0.13, 0.96), (x, WH + 1.52, 0), bevel=0.01)
        m.box("timber", (0.1, 1.5, 0.1), (x, WH + 0.75, 0), bevel=0.01)
    for s in (-1, 1):
        m.box("white_panel", (2 * HW + 1, 0.5, 0.45), (0, WH + 0.22, s * (HD + 0.25)), bevel=0)
        x = s * (HW + 0.2)       # gable ends
        m.prism("white_panel", [(-HD - 0.5, 0), (HD + 0.5, 0), (0.0, -1.75)], 0.3, (x + 0.15, WH, 0), np.array([[0, -1, 0], [0, 0, -1], [1, 0, 0]], float))
        p.collide((0.3, 1.7, 5), (x, WH + 0.8, 0))
    m.collide((2 * HW, 0.2, 1.6), (0, WH + 1.7, 0))
    for x in (-1, 1):            # corner posts, between the outer skins
        for z in (-1, 1):
            m.box("white_panel", (0.54, WH, 0.54), (x * (HW + 0.26), WH / 2, z * (HD + 0.26)), bevel=0.02, solid=True)
    # kitchen and bunk end, behind a half wall
    m.box("timber_pale", (0.14, 2.4, 5.0), (19.6, 1.2, -1.45), bevel=0.02, solid=True)
    p.put("ld_bunk", (26.7, 0, -2.2), -90)
    p.put("ld_bunk", (23.6, 0, -3.4), 0)
    p.put("ld_table", (23.6, 0, 0.6), 0)
    ld.stove(p, m, (26.9, 0, 2.6), -90, WH + 0.86)
    p.point("bed_1", "bed", (25.5, 0, -2.0), 1.4, label="Sleep")
    p.point("bed_2", "bed", (23.4, 0, -2.3), 1.2, label="Sleep")
    m.printed("lantern", "g_hands", at=(21.3, 1.62, -HD + 0.002), hold="two")
    # packing line
    for i, x in enumerate((-15.5, -11.5, -2.0, 2.5)):
        for k in range(5):
            m.box("timber", (3.0, 0.05, 0.216), (x, 0.915, -0.74 + 0.22 * k), bevel=0.006, color=0.85 + 0.04 * ((k * 3 + i) % 5))
        for a in (-1.35, 1.35):
            for z in (-0.72, 0.12):
                m.box("steel_dark", (0.06, 0.87, 0.06), (x + a, 0.455, z), bevel=0.004)
                m.box("steel_dark", (0.11, 0.02, 0.11), (x + a, 0.01, z), bevel=0.003)
            for y in (0.2, 0.866):
                m.box("steel_dark", (0.05, 0.05, 0.8), (x + a, y, -0.3), bevel=0.003)
        for z in (-0.72, 0.12):
            m.box("steel_dark", (2.66, 0.05, 0.04), (x, 0.866, z), bevel=0.003)
        for k in range(4):
            m.box("timber", (2.66, 0.025, 0.17), (x, 0.235, -0.6 + 0.2 * k), bevel=0.004, color=0.8)
        L.sack(m, (x - 0.9, 0.25, -0.3), 5 * i, 0.44, 0.46, 0.34, "#B59A6E", ("BEANS", "RYE", "OATS", "PEAS")[i], i)
        L.fruit_crate(m, (x + 0.1, 0.25, -0.3), 4, (("apple",), ("orange",), ("pear",), ("tomato",))[i], seed=20 + i)
        L.watering_can(m, (x + 0.85, 0.25, -0.35), 200 + 40 * i)
        m.collide((3.0, 0.95, 1.1), (x, 0.47, -0.3))
        kinds = (("tomato",), ("apple",), ("orange", "lemon"), ("pear", "plum"))
        for k in range(3):
            if (i, k) in ((1, 2), (2, 0)):       # room to work: paper, tape and a list
                m.box("paper", (0.5, 0.05, 0.36), (x - 0.95 + 0.95 * k, 0.965, -0.35), ry(4), bevel=0.004, color="#D8CDB4")
                props.clipboard(m, (x - 0.98 + 0.95 * k, 0.99, -0.33), 12, "lan_crates")
                continue
            L.fruit_crate(m, (x - 0.95 + 0.95 * k, 0.94, -0.32), 4 * k - 4, kinds[(i + k) % 4], 0.62, 0.44, 0.2, 10 * i + k, (8, 5) if kinds[(i + k) % 4] == ("tomato",) else (7, 5), 0.037 if kinds[(i + k) % 4] == ("tomato",) else 0.041)
    for x, z, c in ((-25.6, -2.6, "green"), (-24.2, -2.7, "green"), (-25.5, -1.2, "white"), (-25.4, 2.6, "orange"), (-21.8, 2.7, "green"),
                    (9.1, 3.1, "green"), (10.65, 3.05, "white")):
        p.put(f"pr_crate_{c}", (x, 0, z), 3 * math.sin(5 * x))
    p.put("pr_crate_green", (-24.9, 1.25, -2.65), 5)
    p.put("lg_potting_bench", (1.5, 0, 3.3), 180)
    p.put("pr_terminal_farm_work", (-6.0, 0, 3.3), 180)
    p.point("term_farm_jobs", "terminal", (-6.0, 0, 2.4), 1.5, label="Farm work")
    p.point("term_farm_sales", "terminal", (-2.0, 0, 1.0), 1.6, label="Farm gate sales")
    for i in range(7):
        x = -24 + 8 * i
        p.light((x, 3.7, 0), "#FFE2B8", 2.2, 8, shadow=i == 3, far=70)
        m.lathe("steel_dark", [(0.3, 0), (0.27, 0.06), (0.09, 0.19), (0.05, 0.27), (0, 0.275)], (x, 3.4, 0), seg=28, crease=60)
        m.lathe("white", [(0, 0.25), (0.08, 0.18), (0.26, 0.055), (0.295, 0.0)], (x, 3.4, 0), seg=28, crease=60)
        m.sphere("lamp_warm", 0.07, (x, 3.46, 0), seg=16, rings=8, color=0.7)
        m.cyl("black", 0.032, 0.14, (x, 3.515, 0), seg=16)
        m.rod("steel_dark", (x, 3.67, 0), (x, 3.78, 0), 0.012, seg=8)


def build():
    p = Place("lantern_long_acre", [GARDEN, ld.KIT, STATION, SCREENS])
    m = Mesh()
    zc = -HD - 0.5 - TL / 2
    m.box("grown_floor", (60, 4, 62), (0, -2, -20), bevel=0, skip="-y", color=0.85)
    p.collide((60, 4, 62), (0, -2, -20))
    ld.disc(m, "grown_floor", 18, 24, -0.012, 4.0, 0.9, True, (0, 0, PAD_Z))
    ld.pad(m, 17, "1", (0, 0, PAD_Z), 180, solid=False)
    m.box("grown_floor", (60, 4, 10), (0, -2, 14), bevel=0, skip="-y", color=0.85)
    p.collide((60, 4, 10), (0, -2, 14))
    sand = drift.lie(p, drift.SAND)
    drift.round_yards(m, [(-30, 30, -51, 19)], 34, gaps=[(0, PAD_Z, 18.3)], lap=0.8, **sand)
    ld.drift(m, [(18, PAD_Z)], 35, clear=[(0, -11, 30)], **sand)
    hall(p, m)
    for i, x in enumerate(TX):
        ld.tunnel(t := Mesh(), TW, TL, 1.5, 3.0, door_a=False, look="glass", bay=3.0)
        t.box("clay", (TW, 0.03, TL), (0, 0.015, 0), bevel=0, skip="-y", color="#6B5846")
        t.box("brick", (1.5, 0.03, TL - 0.4), (0, 0.035, 0), bevel=0, skip="-y")
        for s in (-1, 1):
            for k in range(6):
                L.batten(t, (1.9 * s, 3.55, -TL / 2 + 4.0 + 6.8 * k), 90, 5.6, 0.6, every=5.2)
        m.merge(t, (x, 0, zc))
        ld.sign(m, str(i + 1), 0.4, (x, 3.4, -HD + 0.028), w=0.9)
        tall, low = CROP[i]
        for k in range(6):
            z = zc - 17 + 6.75 * k
            for s in (-1, 1):
                if tall:
                    put_bed(p, tall, (x + 1.65 * s, 0.03, z), 90)
                elif k % 2 == (s > 0):
                    put_plant(p, "lg_tree_orange" if s > 0 else "lg_tree_apple", (x + 1.86 * s, 0, z), 50 * k, (0.7, 0.92, 0.7))       # no leaf over the walk
                put_bed(p, low, (x + 3.05 * s, 0.03, z), 90, (1, 0.9, 0.85), fine=low == "berry" or not tall)
        for z in (zc - 15.6, zc - 5.2, zc + 5.2, zc + 15.6):       # what the tubes on both sides throw, from the middle of the house
            p.light((x, 2.5, z), "#FFE6B4", 6.5, 13, far=170)
        p.volume(f"interior_house_{i + 1}", "interior", (x, 2.3, zc), (TW, 4.8, TL))
        p.probe((x, 2.3, zc), (TW + 0.4, 5, TL), "#C6C79C", 1.8)
    ld.swing(p, "door_yard", (-10, 0, HD + 0.589), 0, 1.4)
    ld.swing(p, "door_bunkroom", (14, 0, HD + 0.589), 0, 1.4)
    for x in (-10, 14):
        m.box("steel_dark", (2.9, 0.04, 0.4), (x, -0.005, HD + 0.68), bevel=0.004)         # door sill
    ld.sign(m, "LONG ACRE", 0.55, (0, 3.2, HD + 0.528), w=5.4, sub="LANTERN GARDENS")
    for x, z, y in ((-25, 11, 15), (-25.5, 15, 15), (25, -47, 0)):
        p.put("ld_tank", (x, 0, z), y)
    p.put("ld_turbine", (27.5, 0, 14), 10)
    p.put("ld_turbine", (-27.5, 0, -46), 25)
    p.put("lg_fuel_post", (15.8, 0, PAD_Z), -90)
    p.point("term_fuel", "terminal", (14.7, 0, PAD_Z), 1.8, label="Fuel pump")
    for x, z, c in ((21.2, 12.5, "green"), (22.7, 12.7, "orange"), (21.9, 14.1, "white")):
        p.put(f"pr_crate_{c}", (x, 0, z), 5 * math.sin(5 * x))
    for x in (-14, -6, 6, 10, 18):
        p.put("lg_lamp_post", (x, 0, 8.2))
    for x in (-10, 8, 18):
        path_light(p, (x, 0, 8.2))
    p.own_mesh("building", m)
    ld.stand_in(p, "#B98A64", 9)
    p.volume("interior_hall", "interior", (0, 2.6, 0), (2 * HW, 5.4, 2 * HD))
    p.probe((0, 2.4, 0), (2 * HW, 5.2, 2 * HD), "#B8B4A6", 0.7)
    p.volume("pad_1", "pad", (0, 15, PAD_Z), (36, 30, 36))
    p.spawn("arrive_1", (-10, 0.05, 11), 0)
    p.spawn("pad_1", (0, 0.05, PAD_Z), 0)
    p.spawn("npc_farmer", (-6, 0.05, 0.9), 180)
    p.view("approach", (-34, 13, 46), (0, 1, -8), 64)
    p.view("greenhouse", (-18.2, 1.75, -5.6), (-17.9, 1.5, -30), 80)
    p.view("hall", (-23, 2.0, 1.4), (6, 1.3, -0.8), 78)
    p.view("bunks", (20.8, 1.75, 3.1), (26, 1.1, -2), 85)
    return p
