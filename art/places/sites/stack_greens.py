"""Greens: a farm on the ice plain of Sill. Four glass-roofed grow tubes hang off one long corridor like the teeth of a comb.

Leaf, vines, roots and rice with fish, and a dark box of mushrooms at the end. The packing shed ships it all.
"""
import numpy as np

from ..kit.mesh import Mesh, ry
from ..kit.place import Place
from ..kits.stackhouse import KIT, PAINT, shop_sign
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
        m.text("black", text, 0.24, (x, 2.72, 3.785), ry(180), depth=0.008, track=0.05)
    for x0, x1, y in ((-21, 21, 2.95), (-21, 21, 2.8)):
        m.rod("teal" if y > 2.9 else "steel", (x0, y, 0.45), (x1, y, 0.45), 0.05, seg=8)
    p.own_mesh("spine_signs", m)
    s.put("sk_jobboard", -2.0, -1.78, 0, 0.95).put("pr_bench", 14.6, -1.5).put("pr_locker", 1.4, -1.5).put("pr_tool_cart_teal", 10.8, 1.3)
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
                m.box("timber_dark", (2.8, 0.5, 7), (x + bx, 0.25, z + 5.6), bevel=0.01)
                m.box("glass_dark", (2.6, 0.02, 6.8), (x + bx, 0.505, z + 5.6), bevel=0)
                m.collide((2.8, 0.55, 7), (x + bx, 0.27, z + 5.6))
                g = np.random.default_rng(int(9 + bx))
                for _ in range(230):
                    o = np.array([x + bx + 2.4 * g.random() - 1.2, 0.5, z + 5.6 + 6.5 * g.random() - 3.25])
                    a, h = 6.28 * g.random(), 0.5 + 0.35 * g.random()
                    for q in range(2):
                        d = np.array([np.cos(a + 1.6 * q), 0, np.sin(a + 1.6 * q)])
                        e = np.array([-d[2], 0, d[0]]) * 0.012
                        m.add("foliage", [o - e, o + e, o + d * 0.12 + [0, h, 0]], np.tile([0, 1, 0], (3, 1)), [(0, 0), (0, 1), (1, 0)], [(0, 1, 2)], [2.2, 2.6, 1.3])
                m.rod("teal", (x + bx, 1.6, z + 0.8), (x + bx, 0.6, z + 2.4), 0.05, seg=8)
        p.own_mesh(f"tube_fit_{i + 1}", m)
        if i == 0:
            s.put("pr_drum", 3.3, -9.2).put("pr_tool_cart_yellow", -3.2, -9.3)
    p.point("term_farm", "terminal", (-6, 0, 21.8), 2.0, 180, "Vine feed")
    p.put("pr_terminal", (-6, 0, 22.8), 180)
    p.point("term_fish", "terminal", (18, 0, 14), 2.0, 0, "Fish tanks")


def ends(p):
    s = room(p, "packing", 28, 2, 12, 12, "brick", [("-x", *entry(0, *WIDE)), ("-z", -3.4, 3.4, 0.9, 2.6, "glass")], floor="concrete", lamp="cool")
    door(p, "door_packing", 22, 2, -90)
    m = Mesh()
    m.box("steel", (7.4, 0.12, 0.9), (28.6, 0.85, 3), bevel=0.01)
    m.box("rubber", (7.2, 0.02, 0.76), (28.6, 0.92, 3), bevel=0)
    m.collide((7.4, 0.95, 0.9), (28.6, 0.47, 3))
    for i in range(4):
        m.box("steel_dark", (0.08, 0.8, 0.8), (25.4 + 2.1 * i, 0.4, 3), bevel=0)
    g = np.random.default_rng(3)
    for i in range(6):  # open trays of produce on the belt
        c = ["#5F8F4A", "#B5382A", "#C9A25A"][i % 3]
        x = 25.6 + 1.15 * i
        m.box("timber_pale", (0.8, 0.16, 0.56), (x, 1.01, 3), bevel=0.008)
        for _ in range(16):
            m.sphere("skin_fruit", 0.07, (x - 0.28 + 0.56 * g.random(), 1.12, 2.82 + 0.36 * g.random()), seg=8, rings=5, color=c)
    p.own_mesh("belt", m)
    for i in range(8):
        s.put("pr_crate_" + ["green", "white"][i % 2], 4.9 - 1.35 * (i % 4), 5.0, 0, 1.25 * (i // 4))
    s.put("sk_counter", -3.4, -2.6, 0).put("sk_shelf_b", 4.6, -5.75).put("sk_shelf_c", -5.75, -3.6, 90).put("pr_workbench", 5.3, -1.2, -90)
    s.use("term_shop", "terminal", -3.4, -1.4, 1.5, label="Farm shop").use("term_repair", "terminal", 4.1, -1.2, 1.4, yaw=-90, label="Pump repairs")
    # west end: mushrooms in the dark, then the growers' room
    q = room(p, "dark", -27, 2, 10, 8, "brown", [("+x", *entry(0, *WIDE)), ("-z", *entry(-2.2))], floor="concrete", lining="wall_panel_dark", lights=0)
    door(p, "door_dark", -22, 2, 90)
    for x in (-3.4, -0.6, 2.2):
        q.put("sk_mushrooms", x, 3.75, 180)
    for x in (0.4, 3.0):
        q.put("sk_mushrooms", x, -1.2, 180).put("sk_mushrooms", x, -1.15, 0)
    for x in (-3, 2.5):
        p.light((-27 + x, 2.6, 2.6), "#FF7A4A", 1.6, 6, far=45)
    h = room(p, "home", -28, -6, 12, 8, "mustard", [("+z", *entry(-1.2)), ("-z", -4.5, 3, 1.0, 2.5, "glass")], lining="timber_pale")
    door(p, "door_home", -29.2, -2, 0, style="room", color=PAINT["mustard"])
    for i, x in enumerate((-4.6, 4.6)):
        h.put("sk_bunk", x, 3.75, 180)
        h.use(f"bed_{i + 1}", "bed", x, 2.4, 1.3, label="Bunk")
    h.put("sk_kitchenette", 1.6, 3.75, 180).put("sk_table", -1, -1.6).put("sk_table", -0.2, -1.6).put("sk_stool", -1.8, -1.6).put("sk_stool", 0.6, -1.6)
    h.put("sk_tub", 5.3, -3.2).put("sk_tub", 4.4, -3.4).put("sk_washer", 5.75, 0, -90).put("sk_shelf_a", -5.75, -1, 90)


def outside(p):
    m = Mesh()
    for i in range(3):  # water tanks melted from ice
        x = 31 - 5 * i
        m.lathe("white", [(0, 0), (2.0, 0), (2.0, 4.6), (1.6, 5.4), (0, 5.7)], (x, 0, 14.5), seg=30, color=[PAINT["cream"], PAINT["green"], PAINT["cream"]][i])
        for y in (0.8, 2.4, 4.0):
            m.lathe("steel_dark", [(2.0, y), (2.05, y), (2.05, y + 0.1), (2.0, y + 0.1)], (x, 0, 14.5), seg=30)
        m.collide((3.6, 5, 2.9), (x, 2.5, 14.5)).collide((2.9, 5, 3.6), (x, 2.5, 14.5))
        if i == 1:
            break
    m.tube("teal", [(31, 0.5, 12.5), (31, 0.5, 9.5), (31, 0.5, 8)], 0.12, 10)
    for i in range(14):  # cut ice waiting for the melter
        m.box("paint_white", (1.5, 1.0, 1.0), (27.4 + 1.7 * (i % 4), 0.5 + 1.02 * (i // 8), 19.6 + 1.2 * ((i // 4) % 2)), ry(3 * i % 7), bevel=0.06, color="#C9DDEA")
    m.collide((7, 2, 2.6), (30, 1, 20.2))
    shop_sign(b := Mesh(), "GREENS OF SILL", 6.6, 0.9, "#355B4E")
    m.merge(b, (28, 3.0, -4.06), ry(180))
    p.own_mesh("yard", m)
    for x, z in ((35, -8), (23.6, -6.4), (24.9, -6.6)):
        p.put("pr_crate_green", (x, 0, z), 9 * x)


def build():
    p = Place("stack_greens", [KIT, STATION])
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
