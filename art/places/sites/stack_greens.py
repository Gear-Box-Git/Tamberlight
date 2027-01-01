"""Greens: a farm on the ice plain of Sill. Four glass-roofed grow tubes hang off one long corridor like the teeth of a comb.

Leaf, vines, roots and rice with fish, and a dark box of mushrooms at the end. The packing shed ships it all.
"""
import numpy as np

from ..kit.mesh import rx, ry, rz, smooth_path
from ..kit.place import Place
from ..kits import props_stackhouse as Q
from ..kits.props_stackhouse import Mesh
from ..kits.stackhouse import KIT, PAINT, shop_sign
from ..kits.screens import KIT as SCREENS
from ..kits.station import KIT as STATION
from ..stackhouse.ground import SILL, door, entry, finish, footing, lock, pad, room

WHERE = {"body": SILL, "lat": 10.854, "lon": 56.878, "heading": 135, "elevation": -89.2, "radius": 65}
TEETH = (-18, -6, 6, 18)  # x of the tubes, 8 m wide each
WIDE = (1.8, 2.4)


def spine(p):
    s = room(p, "spine", 0, 2, 44, 4, "green", [*(("+z", *entry(x, *WIDE)) for x in TEETH), ("-z", *entry(-5.15, *WIDE)), ("-z", -20, -9, 1.0, 2.4, "glass"),
                                                  ("-z", 4, 12, 1.0, 2.4, "glass"), ("+x", *entry(0, *WIDE)), ("-x", *entry(0, *WIDE))],
             floor="wall_panel_dark", lamp="cool", lights=5)
    lock(p, "lock", -6, -2, 180, "green")
    m = Mesh()
    for i, (x, text) in enumerate(zip(TEETH, ("1 LEAF", "2 VINE", "3 ROOT", "4 RICE AND FISH"))):
        m.text("black", text, 0.24, (x, 2.72, 3.7995), ry(180), depth=0.008, track=0.05)
    for y, c in ((2.95, "teal"), (2.79, "steel")):  # water and power, wall to wall, on hangers
        m.rod(c, (-21.78, y, 0.45), (21.78, y, 0.45), 0.05, seg=16)
        for e in (-1, 1):
            m.rod("steel_dark", (e * 21.72, y, 0.45), (e * 21.79, y, 0.45), 0.09, seg=20, caps=True)
    for i in range(12):
        x = -20.4 + 3.7 * i
        m.box("steel_satin", (0.03, 0.55, 0.012), (x, 2.93, 0.388), bevel=0)
        for y in (2.725, 2.885):
            m.box("steel_satin", (0.03, 0.012, 0.13), (x, y, 0.45), bevel=0)
    p.own_mesh("spine_signs", m)
    s.put("sk_jobboard", -2.0, -1.8, 0, 0.95).put("pr_bench", 14.6, -1.5).put("pr_locker", 1.4, -1.55).put("pr_tool_cart_teal", 10.8, 1.35, 180)
    s.use("term_jobs", "terminal", -2.0, -0.8, 1.4, label="Work board")


def tubes(p):
    for i, x in enumerate(TEETH):
        z = 14
        s = room(p, f"tube_{i + 1}", x, z, 8, 20, ["cream", "red", "mustard", "navy"][i], [("-z", *entry(0, *WIDE)), ("+z", -2.6, 2.6, 0.9, 2.6, "glass")],
                 floor="wall_panel_dark" if i == 3 else "concrete", roof="glass", h=3.8, lamp="cool", lights=0)
        door(p, f"door_tube_{i + 1}", x, 4, 180, slide=1)
        m = Mesh()
        for sx in (-1, 1):  # grow lamps
            for k in range(4):
                m.box("steel_dark", (0.3, 0.08, 3.6), (x + sx * 1.9, 3.35, z - 7.2 + 4.8 * k), bevel=0)
                m.box("lamp_warm" if i % 2 else "lamp_cool", (0.2, 0.02, 3.5), (x + sx * 1.9, 3.3, z - 7.2 + 4.8 * k), bevel=0)
        for k in range(4):
            p.light((x, 3.0, z - 7.2 + 4.8 * k), ["#F6E9FF", "#FFE3C0", "#F0F4E8", "#EAF4FF"][i], 3.0, 7.5, far=70)
        kind = ("leaf", "vine", "root")[i] if i < 3 else None
        if kind:
            for k in range(4):
                for bx in (-2.9, -1.1, 1.1, 2.9) if kind != "vine" else (-2.7, -1.05, 1.05, 2.7):
                    s.put("sk_bed_" + kind, bx, -6.6 + 4.6 * k, 90)
        else:
            for k in range(3):
                for bx in (-2.2, 2.2):
                    s.put("sk_fish_tank", bx, -6.8 + 3.2 * k, 180 if bx < 0 else 0)
            for bx in (-2.2, 2.2):  # paddies fed from the tanks
                for e in (-1, 1):  # planked sides on posts, water inside
                    for y in (0.125, 0.375):
                        m.box("timber_dark", (0.05, 0.245, 7), (x + bx + e * 1.375, y, z + 5.6), bevel=0.006)
                        m.box("timber_dark", (2.7, 0.245, 0.05), (x + bx, y, z + 5.6 + e * 3.475), bevel=0.006)
                    for t in range(5):
                        m.box("timber_dark", (0.07, 0.5, 0.09), (x + bx + e * 1.43, 0.25, z + 2.3 + 1.65 * t), bevel=0.006)
                m.box("rock", (2.7, 0.3, 6.9), (x + bx, 0.15, z + 5.6), bevel=0, color="#3A3026")
                m.box("glass_dark", (2.7, 0.01, 6.9), (x + bx, 0.41, z + 5.6), bevel=0)
                m.collide((2.8, 0.55, 7), (x + bx, 0.27, z + 5.6))
                g = np.random.default_rng(int(9 + bx))
                for a in range(7):  # rice in rows, a hand's breadth apart
                    for b in range(19):
                        Q.leaves(m, (x + bx - 1.14 + 0.38 * a + 0.03 * g.normal(), 0.39, z + 2.36 + 0.36 * b + 0.03 * g.normal()), 6, 0.55 + 0.12 * g.random(), 0.01, 100 * a + b,
                                 color=(0.8, 1.0, 0.5), up=(1.3, 1.9), droop=0.9, seg=3, twist=0.2, r0=0.012, tip=3)
                m.collide((0.14, 1.1, 1.3), (x + bx, 0.55, z + 1.5))
                o = np.array([x + bx, 0, z - 0.4])  # overflow from the last tank into the paddy
                m.tube("teal", smooth_path([o + [0, 0.95, 1.2], o + [0, 0.95, 2.1], o + [0, 0.95, 2.62], o + [0, 0.85, 2.72], o + [0, 0.50, 2.72]], 6), 0.045, 18)
                m.rod("steel_dark", o + [0, 0.95, 1.2], o + [0, 0.95, 1.29], 0.085, seg=22, caps=True)
                m.rod("steel_satin", o + [0, 0.95, 1.62], o + [0, 0.95, 1.78], 0.062, seg=20, caps=True)
                m.rod("steel_satin", o + [0, 0.95, 1.7], o + [0, 1.08, 1.7], 0.014, seg=10)
                m.box("red", (0.17, 0.012, 0.03), o + [0.05, 1.085, 1.7], bevel=0.003)
        p.own_mesh(f"tube_fit_{i + 1}", m)
        if i == 0:
            s.put("pr_drum", 3.3, -9.2).put("pr_tool_cart_yellow", -3.2, -9.3)
    p.point("term_farm", "terminal", (-6, 0, 21.8), 2.0, 180, "Vine feed")
    p.put("pr_terminal_feed", (-6, 0, 22.8), 180)
    p.point("term_fish", "terminal", (18, 0, 14), 2.0, 0, "Fish tanks")


def ends(p):
    s = room(p, "packing", 28, 2, 12, 12, "brick", [("-x", *entry(0, *WIDE)), ("-z", -3.4, 3.4, 0.9, 2.6, "glass")], floor="concrete", lamp="cool")
    door(p, "door_packing", 22, 2, -90)
    m = Mesh()
    for e in (-1, 1):  # packing belt: side channels, rollers, a drive at one end
        m.box("steel_satin", (7.2, 0.12, 0.03), (28.6, 0.86, 3 + e * 0.435), bevel=0.005)
        m.rod("rubber", (28.6 + e * 3.6, 0.86, 2.62), (28.6 + e * 3.6, 0.86, 3.38), 0.06, seg=26, caps=True)
        m.rod("steel_satin", (28.6 + e * 3.6, 0.86, 2.55), (28.6 + e * 3.6, 0.86, 3.45), 0.02, seg=14, caps=True)
        for t in (-1, 1):
            m.box("steel_satin", (0.16, 0.12, 0.02), (28.6 + e * 3.62, 0.86, 3 + t * 0.44), bevel=0.004)
    for y in (0.915, 0.805):
        m.box("rubber", (7.2, 0.01, 0.76), (28.6, y, 3), bevel=0)
    for i in range(18):
        m.rod("steel_satin", (25.2 + 0.4 * i, 0.885, 2.58), (25.2 + 0.4 * i, 0.885, 3.42), 0.022, seg=12)
    m.box("steel_dark", (0.3, 0.24, 0.32), (31.9, 0.74, 3.56), bevel=0.01)
    m.rod("green", (31.78, 0.7, 3.6), (31.25, 0.7, 3.6), 0.09, seg=24, caps=True)
    m.box("yellow", (0.2, 0.36, 0.05), (32.15, 0.78, 3.48), bevel=0.01)
    m.box("steel_satin", (0.12, 0.2, 0.08), (25.4, 0.72, 2.52), bevel=0.006)
    m.cyl("red", 0.03, 0.02, (25.4, 0.75, 2.48), rx(-90), seg=20)
    m.collide((7.4, 0.95, 0.9), (28.6, 0.47, 3))
    for i in range(4):
        for t in (-1, 1):
            m.box("steel_dark", (0.06, 0.8, 0.06), (25.4 + 2.1 * i, 0.4, 3 + t * 0.4), bevel=0.004)
            m.box("steel_dark", (0.12, 0.012, 0.12), (25.4 + 2.1 * i, 0.006, 3 + t * 0.4), bevel=0.002)
        m.box("steel_dark", (0.05, 0.05, 0.78), (25.4 + 2.1 * i, 0.25, 3), bevel=0)
    for i in range(6):  # open trays of produce on the belt
        Q.tray(m, (25.6 + 1.15 * i, 0.92, 3), 3 * (-1) ** i, kind=i % 3, seed=i)
    p.own_mesh("belt", m)
    for i in range(8):
        s.put("pr_crate_" + ["green", "white"][i % 2], 4.9 - 1.35 * (i % 4), 5.0, 0, 1.25 * (i // 4))
    s.put("sk_counter", -3.4, -2.6, 0).put("sk_shelf_b", 4.6, -5.8).put("sk_shelf_c", -5.8, -3.6, 90).put("pr_workbench", 5.39, -1.2, -90)
    s.use("term_shop", "terminal", -3.4, -1.4, 1.5, label="Farm shop").use("term_repair", "terminal", 4.1, -1.2, 1.4, yaw=-90, label="Pump repairs")
    # west end: mushrooms in the dark, then the growers' room
    q = room(p, "dark", -27, 2, 10, 8, "brown", [("+x", *entry(0, *WIDE)), ("-z", *entry(-2.2))], floor="concrete", lining="wall_panel_dark", lights=0)
    door(p, "door_dark", -22, 2, 90)
    for x in (-3.4, -0.6, 2.2):
        q.put("sk_mushrooms", x, 3.8, 180)
    for x in (0.4, 3.0):
        q.put("sk_mushrooms", x, -1.2, 180).put("sk_mushrooms", x, -1.15, 0)
    for x in (-3, 2.5):
        p.light((-27 + x, 2.6, 2.6), "#FF7A4A", 1.6, 6, far=45)
    h = room(p, "home", -28, -6, 12, 8, "mustard", [("+z", *entry(-1.2)), ("-z", -4.5, 3, 1.0, 2.5, "glass")], lining="timber_pale")
    door(p, "door_home", -29.2, -2, 0, style="room", color=PAINT["mustard"])
    for i, x in enumerate((-4.6, 4.6)):
        h.put("sk_bunk", x, 3.8, 180)
        h.use(f"bed_{i + 1}", "bed", x, 2.4, 1.3, label="Bunk")
    h.put("sk_kitchenette", 1.6, 3.8, 180).put("sk_table", -1.8, -1.6).put("sk_table", 1.2, -1.6).put("sk_stool", -2.55, -1.6).put("sk_stool", -1.05, -1.6).put("sk_stool", 0.45, -1.6).put("sk_stool", 1.95, -1.6)
    h.put("sk_tub", 5.2, -3.2).put("sk_tub_b", 4.2, -3.4).put("sk_washer", 5.8, 0, -90).put("sk_shelf_a", -5.8, -1, 90)


def outside(p):
    m = Mesh()
    for i in range(3):  # water tanks melted from ice
        x = 31 - 5 * i
        c = [PAINT["cream"], PAINT["green"], PAINT["cream"]][i]
        m.lathe("white", [(2.08, 0), (2.08, 0.12), (2.0, 0.14), (2.0, 4.6), (1.86, 4.95), (1.5, 5.28), (0.9, 5.5), (0, 5.58)], (x, 0, 14.5), seg=48, color=c, crease=40)
        for y in (0.8, 2.4, 4.0):
            m.lathe("steel_dark", [(2.0, y), (2.03, y), (2.03, y + 0.08), (2.0, y + 0.08)], (x, 0, 14.5), seg=48)
        m.cyl("steel_dark", 0.35, 0.16, (x + 0.8, 5.38, 14.5), rz(-13), seg=28)
        for e in (-0.2, 0.2):  # ladder, on the side away from the pipes
            m.rod("steel_satin", (x + e, 0.3, 16.62), (x + e, 5.3, 16.62), 0.018, seg=10, caps=True)
            for y in (0.8, 2.4, 4.0):
                m.rod("steel_satin", (x + e, y, 16.62), (x + e, y, 16.5), 0.012, seg=8)
        for k in range(16):
            m.rod("steel_satin", (x - 0.2, 0.5 + 0.3 * k, 16.62), (x + 0.2, 0.5 + 0.3 * k, 16.62), 0.012, seg=8)
        m.box("glass_clear", (0.03, 3.4, 0.03), (x + 0.7, 2.4, 12.60), bevel=0)  # gauge glass
        m.box("teal", (0.02, 2.1 + 0.7 * i, 0.02), (x + 0.7, 1.75 + 0.35 * i, 12.60), bevel=0)
        for y in (0.68, 4.12):
            m.box("steel_dark", (0.07, 0.07, 0.12), (x + 0.7, y, 12.62), bevel=0.005)
        m.collide((3.6, 5, 2.9), (x, 2.5, 14.5)).collide((2.9, 5, 3.6), (x, 2.5, 14.5))
        if i == 1:
            break
    m.tube("teal", [(31, 0.5, 12.55), (31, 0.5, 9.5), (31, 0.5, 8)], 0.1, 20)
    m.tube("teal", [(29.05, 0.5, 14.5), (28.5, 0.5, 14.5), (27.95, 0.5, 14.5)], 0.1, 20)
    for a, b in (((31, 0.5, 12.5), (31, 0.5, 12.42)), ((31, 0.5, 8.0), (31, 0.5, 8.09)), ((29.02, 0.5, 14.5), (28.94, 0.5, 14.5)), ((27.98, 0.5, 14.5), (28.06, 0.5, 14.5))):
        m.rod("steel_dark", a, b, 0.17, seg=26, caps=True)
    for o, d in (((31, 0.5, 10.6), (0, 0, 0.14)), ((28.5, 0.5, 14.5), (0.14, 0, 0))):
        m.rod("steel_satin", np.subtract(o, d), np.add(o, d), 0.14, seg=24, caps=True)
        m.rod("steel_satin", o, np.add(o, (0, 0.34, 0)), 0.025, seg=12)
        m.lathe("red", [(0.13, 0.32), (0.145, 0.335), (0.13, 0.35), (0.115, 0.335), (0.13, 0.32)], o, seg=26, crease=60)
        m.box("red", (0.26, 0.012, 0.025), np.add(o, (0, 0.335, 0)), bevel=0).box("red", (0.025, 0.012, 0.26), np.add(o, (0, 0.335, 0)), bevel=0)
    for z in (8.9, 11.4):
        m.box("steel_dark", (0.3, 0.4, 0.08), (31, 0.2, z), bevel=0.005)
    # melter: a heated trough that takes one block at a time and drains into the first tank
    for s in (-1, 1):
        m.box("steel_satin", (2.2, 0.8, 0.05), (32.7, 0.75, 17.65 + s * 0.65), bevel=0.01)
        m.box("steel_satin", (0.05, 0.8, 1.3), (32.7 + s * 1.075, 0.75, 17.65), bevel=0.01)
        for t in (-1, 1):
            m.box("steel_dark", (0.1, 0.5, 0.1), (32.7 + s * 0.95, 0.25, 17.65 + t * 0.55), bevel=0.005)
    m.box("steel_dark", (2.15, 0.05, 1.3), (32.7, 0.37, 17.65), bevel=0)
    m.box("steel_dark", (0.5, 0.5, 0.22), (32.7, 0.75, 18.42), bevel=0.012)
    m.box("lamp_amber", (0.1, 0.03, 0.004), (32.7, 0.9, 18.532), bevel=0, color=0.4)
    m.text("paint_white", "MELTER", 0.11, (32.7, 0.72, 18.531), depth=0.001)
    Q.ice_block(m, (32.6, 0.4, 17.62), 2, size=(1.3, 0.75, 0.9), seed=99)
    m.tube("teal", smooth_path([(31.62, 0.55, 17.5), (31.3, 0.55, 17.4), (31.3, 0.55, 16.9), (31.3, 0.55, 16.42)], 5), 0.06, 16)
    m.collide((2.2, 1.15, 1.6), (32.7, 0.6, 17.75)).collide((0.3, 0.8, 4.6), (31, 0.4, 10.25)).collide((1.3, 0.8, 0.3), (28.5, 0.4, 14.5)).collide((0.4, 0.7, 1.2), (31.4, 0.35, 17.0))
    for i in range(14):  # cut ice waiting for the melter, on bearers
        Q.ice_block(m, (27.4 + 1.7 * (i % 4), 0.1 + 1.03 * (i // 8), 19.7 + 1.2 * ((i // 4) % 2)), (3 * i % 7) - 3, seed=i)
    for z in (19.4, 20.0, 20.6, 21.2):
        m.box("timber_dark", (6.9, 0.1, 0.12), (29.95, 0.05, z), bevel=0.006)
    m.collide((7, 2.1, 2.6), (30, 1.05, 20.3))
    shop_sign(b := Mesh(), "GREENS OF SILL", 6.6, 0.9, "#355B4E")
    m.merge(b, (28, 3.0, -4.06), ry(180))
    p.own_mesh("yard", m)
    for x, z in ((35, -8), (22.9, -6.4), (24.9, -6.6)):
        p.put("pr_crate_green", (x, 0, z), 9 * x)


def build():
    p = Place("stack_greens", [KIT, STATION, SCREENS])
    footing(p, SILL, -37, 37, -52, 28, seed=23)
    s = pad(p, 0, -28, "GREENS", fuel=(1, 0.35))
    s.spawn("arrive_n", -5.15, 22.0, 180)
    spine(p)
    tubes(p)
    ends(p)
    outside(p)
    p.view("hero", (-42, 28, -26), (2, 0, 8), 58)
    p.view("vines", (-6, 1.7, 5.4), (-6.2, 1.4, 20), 80)
    p.view("fish", (18, 1.7, 5.2), (17, 0.6, 18), 85)
    p.view("dark", (-23, 1.7, 3), (-31, 1.2, 3.6), 85)
    p.view("packing", (23, 1.7, -2.4), (31, 0.8, 5), 85)
    return finish(p)
