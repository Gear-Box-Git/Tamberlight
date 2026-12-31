"""Halfway: a motel and storm shelter on an Oru salt flat.

Two wings of box rooms and a diner round a shaded court that opens to the pad. The air is thick enough to walk about in.
"""
import numpy as np

from ..kit.mesh import Mesh, ry
from ..kit.place import Place
from ..kits.stackhouse import FRAME, KIT, PAINT, shop_sign
from ..kits.station import KIT as STATION
from ..stackhouse.ground import ORU, Spot, bedroom, boxes, deck, door, entry, finish, flight, footing, legs, pad, rails, room

WHERE = {"body": ORU, "lat": 14.784, "lon": 15.478, "heading": 0, "elevation": -525.6, "radius": 60}


def court(p):
    m = Mesh()
    deck(m, -14, -12, 2, 26, 4)  # west balcony
    deck(m, 12, 14, 2, 26, 4)
    deck(m, -14, 14, 26, 34, 4, t=0.14)  # terrace on the diner roof
    deck(m, -12, -10, 23.2, 26, 4)
    legs(m, [(s * 12.12, z) for s in (-1, 1) for z in (2.2, 8, 14, 20)] + [(-10.15, 23.4)], 3.7)
    rails(m, (-13.9, 4, 2.1), (-12.1, 4, 2.1), (-12.1, 4, 23.25))
    rails(m, (-10.1, 4, 23.25), (-10.1, 4, 26.1), (12.1, 4, 26.1), (12.1, 4, 2.1), (13.9, 4, 2.1))
    rails(m, (-13.9, 4, 26.1), (-13.9, 4, 33.9), (13.9, 4, 33.9), (13.9, 4, 26.1))
    # shade sails over the court
    for x0, x1, z0, z1, y, c in ((-9, 2, 5, 15, 7.4, "#C9A25A"), (-1, 11, 9, 20, 6.6, "#B0653A"), (-9, 3, 15, 24, 7.8, "#D9D2C0")):
        k = [(x0, y + 1.2, z0), (x1, y - 0.6, z0 + 1), (x1 - 1, y + 0.9, z1), (x0 + 1, y - 0.5, z1 - 1)]
        q = np.array(k, float)

        def sail(u, v, q=q):
            a = (q[0] * (1 - u) + q[1] * u) * (1 - v) + (q[3] * (1 - u) + q[2] * u) * v
            pull = 0.9 * (u * (1 - u) + v * (1 - v)) - 0.6
            mid = q.mean(0)
            return a + (mid - a) * 0.28 * max(0, pull + 0.6) - [0, 1.2 * u * (1 - u) * v * (1 - v), 0]

        m.sheet("cloth", sail, 14, 14, color=c, both=False)
        for a in k:
            foot = np.array([a[0], 0, a[2]])
            m.rod("steel_dark", foot, a, 0.06, seg=8)
            m.collide((0.3, 4, 0.3), foot + [0, 2, 0])
    # a pool of salt-crusted sand with a dead rover for a flower bed
    m.box("cloth", (5, 0.2, 3), (3, 0.1, 13), bevel=0.05, color="#D9D2C0")
    for i in range(12):
        t = i * 30
        m.box("rock", (0.6, 0.45, 0.45), (3 + 2.7 * np.cos(np.radians(t)), 0.2, 13 + 1.7 * np.sin(np.radians(t))), ry(t * 1.7), bevel=0.1)
    m.collide((5.8, 0.5, 3.8), (3, 0.25, 13))
    p.own_mesh("court", m)
    flight(p, -11.2, 17.95, 180)
    for x, z in ((3, 13), (1.4, 12.6), (4.6, 13.5)):
        p.put("sk_tub", (x, 0.15, z), 40 * x)
    for z in (6, 12, 18):
        p.put("sk_bulbs_8", (0, 5.2, z), 8)
    for x, z in ((-6, 9), (-3, 18), (6.5, 19), (8, 7)):
        p.put("sk_table", (x, 0, z), 20 * x)
        for a in (0, 120, 240):
            p.put("sk_stool", np.array([x, 0, z]) + ry(a + 13 * x) @ np.array([0, 0, 0.75]), 0)
    for x, z in ((-13, 30), (-7, 33), (9, 33), (12.8, 30)):
        p.put("sk_tub", (x, 4, z), 50 * x)
    p.put("sk_washing", (4, 4, 29), 10)


def tower(p, x, z):
    """Water tower that carries the sign."""
    m = Mesh()
    for a in range(4):
        r = ry(45 + 90 * a)
        m.beam("white", r @ np.array([0, 0, 3.4]) + [x, 0, z], r @ np.array([0, 0, 2.4]) + [x, 12, z], 0.28, color=FRAME)
        m.collide((0.4, 3, 0.4), r @ np.array([0, 0, 3.3]) + [x, 1.5, z])
        for y0, y1, r0, r1 in ((0.5, 4.5, 3.35, 3.0), (4.5, 8.5, 3.0, 2.7), (8.5, 11.8, 2.7, 2.4)):
            m.rod("steel_dark", r @ np.array([0, y0, r0]) + [x, 0, z], ry(135 + 90 * a) @ np.array([0, y1, r1]) + [x, 0, z], 0.04)
    m.lathe("white", [(0, 11.6), (1.0, 11.9), (2.9, 12.6), (3.0, 12.7), (3.0, 16.6), (3.1, 16.7), (3.1, 16.85), (0.3, 18), (0, 18)], (x, 0, z), seg=36,
            color=PAINT["cream"])
    for y in (12.8, 14.6, 16.4):
        m.lathe("steel_dark", [(3.0, y), (3.05, y), (3.05, y + 0.12), (3.0, y + 0.12)], (x, 0, z), seg=36)
    m.rod("steel_dark", (x, 0, z), (x, 11.8, z), 0.12)
    r = ry(180)
    m.box("white", (13, 2.6, 0.3), (x, 14.6, z - 3.5), bevel=0.03, color=PAINT["red"])
    m.text("lamp_warm", "HALFWAY", 1.35, (x, 14.35, z - 3.66), r, depth=0.05, track=0.08)
    m.text("paint_white", "ROOMS   FOOD   STORM CELLAR", 0.42, (x, 13.6, z - 3.66), r, depth=0.02, track=0.05)
    for s in (-1, 1):
        m.rod("steel_dark", (x + s * 2, 14.6, z - 3.4), (x + s * 1.5, 14.6, z - 2.2), 0.08)
    m.sphere("lamp_red", 0.16, (x, 18.2, z), seg=8, rings=5)
    p.own_mesh("water_tower", m)


def rooms(p):
    n = 0
    for x, face, z, y, c in ((-16, "+x", 5, 0, "mustard"), (-16, "+x", 11, 0, "green"), (-16, "+x", 17, 4, "red"), (-16, "+x", 23, 4, "navy"),
                             (16, "-x", 17, 4, "cream"), (16, "-x", 23, 4, "brick")):
        n += 1
        f = 1 if face == "+x" else -1
        back = "-x" if f > 0 else "+x"
        s = Spot(p, x, z, 90 * f, y)
        name = f"room_{n}"
        room(p, name, x, z, 4, 6, c, [(face, *entry(1.7 * f)), (face, *sorted((-2.4 * f, 0.6 * f)), 0.9, 2.3, "glass"), (back, -1.4, 1.4, 2.0, 2.6, "glass")],
             y=y, lining=["timber_pale", "plaster", "white_panel"][n % 3])
        door(p, f"door_{name}", x + 2 * f, z + 1.7 * f, 90 * f, y, slide=1, style="room", color=PAINT[c])
        bedroom(p, s, n)
        s.put("sk_kitchenette", -1.9, -1.75)
        s.put("sk_table", 1.6, 0.6).put("sk_stool", 0.9, 0.8)
    boxes(p, [("rooms_a", "brown", -16, 0, 20, 90), ("mixed_a", "cream", -16, 4, 8, 90), ("rooms_b", "green", 16, 4, 8, -90),
              ("plain", "grey", 20, 4, 8, 90), ("slim", "navy", 20, 4, 20, 90)])


def garage(p):
    s = room(p, "garage", 18, 8, 8, 12, "navy", [("-x", -4.6, 4.6, 0, 3.1, "open"), ("+x", -3, 3, 1.4, 2.6, "glass")], floor="concrete", lamp="cool",
             air=False)
    s.put("pr_workbench", 3.3, -3, -90).put("pr_tool_cart_red", 2.8, 0.4, 70).put("pr_locker", 1.5, -5.4).put("pr_drum", 3.2, 3.4).put("pr_drum", 3.3, 4.1)
    s.put("sk_shelf_a", -1.4, -5.4)
    m = Mesh()  # buggy frame on stands
    for sx in (-0.7, 0.7):
        m.beam("orange", (17 + sx, 0.8, 9), (17 + sx, 0.8, 12.4), 0.12)
        for z in (9.3, 12.1):
            m.rod("rubber", (17 + sx * 1.5 - 0.14, 0.55, z), (17 + sx * 1.5 + 0.14, 0.55, z), 0.5, seg=18, caps=True)
    m.box("orange", (1.3, 0.5, 1.2), (17, 1.1, 9.4), bevel=0.1)
    m.tube("steel_dark", [(16.4, 0.9, 10), (16.4, 2.0, 10.4), (16.4, 2.0, 11.6), (16.4, 0.9, 12)], 0.04, 8)
    m.tube("steel_dark", [(17.6, 0.9, 10), (17.6, 2.0, 10.4), (17.6, 2.0, 11.6), (17.6, 0.9, 12)], 0.04, 8)
    m.box("leather", (1.0, 0.15, 0.5), (17, 1.0, 11), bevel=0.04)
    m.collide((2.4, 1.6, 4), (17, 0.8, 10.7))
    shop_sign(b := Mesh(), "REPAIRS", 4, 0.6, "#36475F")
    m.merge(b, (13.9, 3.1, 8), ry(-90))
    p.own_mesh("buggy", m)
    s.use("term_repair", "terminal", 2.2, -3, 1.6, yaw=-90, label="Repairs")


def shelter(p):
    """The storm cellar: thick door, cots, water and a radio."""
    s = room(p, "shelter", 18, 20, 8, 12, "mustard", [("-x", -0.9, 0.9, 0, 2.4, "open")], floor="concrete", lining="plaster")
    door(p, "door_shelter", 14, 20, -90, style="lock")
    for i, z in enumerate((-4.4, -2.2, 2.2, 4.4)):
        s.put("sk_bunk", 3.75, z, -90)
    s.put("sk_shelf_b", 0, 5.4, 180).put("sk_shelf_c", 2.2, 5.4, 180).put("pr_drum", -3.2, 5.2).put("pr_drum", -2.5, 5.3).put("pr_bench", -1, 0)
    s.put("pr_terminal", -1, -5.3)
    s.use("bed_7", "bed", 2.3, -2.2, 1.4, label="Cot").use("term_weather", "terminal", -1, -4.3, 1.5, label="Storm radio")
    m = Mesh()
    m.text("black", "STORM CELLAR", 0.36, (13.88, 2.75, 20), ry(-90), depth=0.01, track=0.05)
    p.own_mesh("shelter_sign", m)


def diner(p):
    s = room(p, "diner", -4, 30, 20, 8, "red", [("-z", *entry(5, 1.8, 2.4)), ("-z", -8.5, 3, 0.9, 2.5, "glass"), ("+z", -8, 8, 1.0, 2.5, "glass"),
                                                 ("+x", *entry(0, 1.8, 2.4))], floor="terrazzo", lining="tile_white")
    door(p, "door_diner", 1, 26, 180, slide=1)
    s.put("sk_noodle_bar", -4, 1.2, 180).put("sk_kitchenette", -7.6, 3.75, 180).put("sk_shelf_a", -4.4, 3.75, 180).put("sk_vending", 8.4, -3.7)
    for x in (-8, -4.5, -1):
        s.put("sk_table", x, -2.8)
        s.put("sk_stool", x - 0.75, -2.8).put("sk_stool", x + 0.75, -2.8)
    s.use("term_food", "terminal", -4, -0.6, 1.6, yaw=180, label="Kitchen")
    r = room(p, "desk", 10, 30, 8, 8, "green", [("-x", *entry(0, 1.8, 2.4)), ("-z", *entry(-2, 1.8, 2.4)), ("-z", 0, 3.2, 0.9, 2.4, "glass")])
    door(p, "door_desk", 8, 26, 180, slide=-1)
    r.put("sk_counter", 1.6, 1.2, 180).put("sk_shelf_b", 2.4, 3.75, 180).put("sk_shelf_c", 0.2, 3.75, 180).put("sk_jobboard", 3.75, -1, -90, 1.0)
    r.put("pr_bench", -3.4, 2.4, 90)
    r.use("term_shop", "terminal", 1.6, -0.1, 1.5, yaw=180, label="Front desk and shop").use("term_jobs", "terminal", 2.8, -1.4, 1.6, yaw=-90, label="Work board")
    m = Mesh()
    for text, x, w, c in (("DINER", -5, 6, "#8E3B2C"), ("RECEPTION", 10.4, 4, "#355B4E")):
        shop_sign(b := Mesh(), text, w, 0.7, c)
        m.merge(b, (x, 2.75, 25.95), ry(180))
    p.own_mesh("signs", m)


def build():
    p = Place("stack_halfway", [KIT, STATION])
    footing(p, ORU, -30, 30, -51, 37, seed=4)
    s = pad(p, 0, -26, "HW 1", fuel=(1, 0.3))
    s.spawn("arrive_n", 0, 22.5, 180)
    court(p)
    tower(p, 25, 0)
    rooms(p)
    garage(p)
    shelter(p)
    diner(p)
    for x, z, c in ((-20, 4, "orange"), (-20, 5.4, "white"), (-20.6, 8, "teal")):
        p.put("pr_crate_" + c, (x, 0, z), 11 * z)
    m = Mesh()
    for x in (-13, 13):  # a row of bollards with ropes marks the way in from the pad
        for z in (-2, 0.6):
            m.cyl("white", 0.12, 1.0, (x, 0, z), seg=12, color=PAINT["red"])
            m.collide((0.26, 1, 0.26), (x, 0.5, z))
    p.own_mesh("bollards", m)
    p.view("hero", (-46, 24, -34), (2, 3, 14), 58)
    p.view("court", (-1, 1.7, 0.5), (1, 3.6, 26), 82)
    p.view("diner", (2.6, 1.7, 28.4), (-9, 1.0, 31), 82)
    p.view("room", (-14.6, 1.7, 7.0), (-16.8, 1.0, 3.0), 88)
    p.view("balcony", (-13, 5.7, 25), (3, 3.2, 8), 82)
    return finish(p)
