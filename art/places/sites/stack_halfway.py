"""Halfway: a motel and storm shelter on an Oru salt flat.

Two wings of box rooms and a diner round a shaded court that opens to the pad. The air is thick enough to walk about in.
"""
import math

import numpy as np

from ..kit.mesh import ry, rz
from ..kit.place import Place
from ..kits import props_stackhouse as Q
from ..kits.props_stackhouse import Mesh
from ..kits.stackhouse import FRAME, KIT, PAINT, shop_sign
from ..kits.screens import KIT as SCREENS
from ..kits.station import KIT as STATION
from ..stackhouse import dressing as D
from ..stackhouse.ground import ORU, SALT, Spot, bedroom, boxes, deck, door, entry, finish, flight, footing, legs, pad, rails, room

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
            m.rod("steel_dark", foot, a, 0.06, seg=20, caps=True)
            m.box("steel_dark", (0.36, 0.03, 0.36), foot + [0, 0.015, 0], bevel=0.005)
            m.lathe("steel_dark", [(0.1, 0.03), (0.1, 0.12), (0.062, 0.18)], foot, seg=22)
            m.lathe("steel_satin", [(0.062, -0.09), (0.075, -0.085), (0.075, -0.03), (0.062, -0.025)], a, seg=22)
            m.collide((0.3, 4, 0.3), foot + [0, 2, 0])
    # a pool of salt-crusted sand with a dead rover for a flower bed
    Q.rubble(m, (3, -0.02, 13), (2.75, 1.75), 0.24, 9, "#D9D2C0", 0)
    g = np.random.default_rng(6)
    for i in range(26):
        t = math.radians(i * 360 / 26)
        k = Mesh()
        Q.rubble(k, (0, -0.12, 0), (0.42, 0.34), 0.32, 20 + i, "#8E5A44", 5, "rock")
        m.merge(k, (3 + 2.7 * math.cos(t), 0, 13 + 1.7 * math.sin(t)), ry(360 * g.random()))
    m.collide((5.8, 0.5, 3.8), (3, 0.25, 13))
    p.own_mesh("court", m)
    flight(p, -11.2, 17.95, 180)
    for i, (x, z) in enumerate(((3, 13), (1.4, 12.6), (4.6, 13.5))):
        p.put("sk_tub_b" if i == 1 else "sk_tub", (x, 0.13, z), 40 * x)
    m = Mesh()
    for z in (6, 10.5, 18):  # strings of bulbs, each between two poles of its own
        p.put("sk_bulbs_8", (0, 5.2, z), 8)
        p.light((0, 4.3, z), "#FFD3A0", 3.2, 10, far=70)  # under the bulbs, so people see where they walk
        for s in (-1, 1):
            a = np.array([0, 0, z]) + ry(8) @ np.array([s * 4.06, 0, 0])
            m.rod("steel_dark", a, a + [0, 5.4, 0], 0.045, seg=18, caps=True)
            m.box("steel_dark", (0.3, 0.025, 0.3), a + [0, 0.012, 0], bevel=0.004)
            m.lathe("steel_satin", [(0.047, 5.15), (0.06, 5.155), (0.06, 5.235), (0.047, 5.24)], a, seg=18)
            m.collide((0.14, 5.4, 0.14), a + [0, 2.7, 0])
    for s in (-1, 1):  # drying line on the terrace
        a = np.array([4, 4, 29]) + ry(10) @ np.array([s * 2.05, 0, 0])
        m.rod("steel_dark", a, a + [0, 2.05, 0], 0.035, seg=16, caps=True)
        m.cyl("concrete", 0.2, 0.12, a, seg=28)
        m.collide((0.3, 2, 0.3), a + [0, 1, 0])
    p.own_mesh("poles", m)
    for x, z in ((-6, 9), (-2, 19.6), (6.5, 19), (8, 7)):
        p.put("sk_table", (x, 0, z), 20 * x)
        for a in (0, 120, 240):
            p.put("sk_stool", np.array([x, 0, z]) + ry(a + 13 * x) @ np.array([0, 0, 0.75]), 0)
    for x, z in ((-13, 30), (-7, 33), (9, 33), (12.8, 30)):
        p.put("sk_tub_b" if x < 0 else "sk_tub", (x, 4, z), 50 * x)
    p.put("sk_washing_b", (4, 5.9, 29), 10)
    for x, z in ((-9, 28.6), (-2.5, 31)):  # somewhere to sit out of an evening
        p.put("sk_table", (x, 4, z), 15 * x)
        for a in (40, 200):
            p.put("sk_stool", np.array([x, 4, z]) + ry(a) @ np.array([0, 0, 0.75]), 0)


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
    m.rod("steel_dark", (x, 0, z), (x, 11.8, z), 0.12, seg=24)
    r = ry(180)
    m.box("white", (13, 2.6, 0.3), (x, 14.6, z - 3.5), bevel=0.03, color=PAINT["red"])
    m.text("lamp_warm", "HALFWAY", 1.35, (x, 14.35, z - 3.66), r, depth=0.05, track=0.08)
    m.text("paint_white", "ROOMS   FOOD   STORM CELLAR", 0.42, (x, 13.6, z - 3.66), r, depth=0.02, track=0.05)
    for s in (-1, 1):
        m.rod("steel_dark", (x + s * 2, 14.6, z - 3.4), (x + s * 1.5, 14.6, z - 2.2), 0.08)
    m.lathe("lamp_red", [(0, 18.0), (0.11, 18.0), (0.11, 18.18), (0.07, 18.24), (0, 18.25)], (x, 0, z), seg=22)
    for e in (-0.2, 0.2):  # ladder up the riser to a hatch
        m.rod("steel_satin", (x + e, 0.02, z + 0.3), (x + e, 12.1, z + 0.3), 0.02, seg=10)
    for i in range(39):
        m.rod("steel_satin", (x - 0.2, 0.35 + 0.3 * i, z + 0.3), (x + 0.2, 0.35 + 0.3 * i, z + 0.3), 0.013, seg=8)
        if i % 8 == 3:
            m.box("steel_dark", (0.44, 0.04, 0.24), (x, 0.35 + 0.3 * i, z + 0.2), bevel=0)
    m.rod("steel_satin", (x, 1.0, z - 0.18), (x, 1.0, z + 0.05), 0.09, seg=20, caps=True)
    m.rod("steel_satin", (x, 1.0, z - 0.25), (x, 1.0, z - 0.17), 0.016, seg=12)
    m.collide((0.4, 3, 0.7), (x, 1.5, z + 0.05))
    m.lathe("red", [(0.13, -0.012), (0.145, 0), (0.13, 0.012), (0.115, 0), (0.13, -0.012)], (x, 1.0, z - 0.24), np.array([[1, 0, 0], [0, 0, 1], [0, -1, 0]], float), seg=26, crease=60)
    m.box("red", (0.26, 0.025, 0.012), (x, 1.0, z - 0.24), bevel=0)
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
             y=y, lining=["timber_pale", "white_panel"][n % 2])
        door(p, f"door_{name}", x + 2 * f, z + 1.7 * f, 90 * f, y, slide=1, style="room", color=PAINT[c])
        bedroom(p, s, n)
        s.put("sk_kitchenette", -1.87, -1.8)
        s.put("sk_table", 1.6, 0.6).put("sk_stool", 0.9, 0.8)
        lodger(p, s, n, y)
        m = Mesh()  # a lamp over the door and the room's number, so the walk reads at dusk and in the wing's own shade
        D.wall(m, x + 2.0 * f, z + 1.7 * f, 90 * f, lambda w: D.lamp(w, 0, 2.62, n), y=y)
        p.own_mesh(f"lamp_{name}", m, shadow=False, far=90)
        p.light((x + 2.35 * f, y + 2.5, z + 1.7 * f), "#FFD3A0", 1.1, 3.6, far=45)
    boxes(p, [("rooms_a", "brown", -16, 0, 20, 90), ("mixed_a", "cream", -16, 4, 8, 90), ("rooms_b", "green", 16, 4, 8, -90),
              ("plain", "grey", 20, 4, 8, 90), ("slim", "navy", 20, 4, 20, 90)])


def lodger(p, s, n, y):
    """What the one who lives in room n keeps: coats and boots by the door on one end wall, the rest of a life on the other."""
    m = Mesh()

    def end(side, draw):  # side 1: the end wall past the table, +x along it is towards the door. -1: the end by the door, +x is to the back
        at = s.at(2.795 * side, 0, 0)
        D.wall(m, at[0], at[2], s.yaw - 90 * side, draw, y=y)

    coats = ("#4F6A74", "#5F7F62", "#B5602F", "#6B5A3E", "#33496A", "#8C8377")

    def entry_wall(w):  # the kitchen takes the last 0.6 m of it
        u = D.hooks(w, -0.1, 1.2, n=3)
        D.coat(w, u[0], coats[n - 1], seed=n)
        if n % 2:
            D.satchel(w, u[2])
            D.boots(w, u[0] + 0.05)
        else:
            D.cap(w, u[1], coats[(n + 2) % 6])
            D.coat(w, u[2], coats[(n + 3) % 6], long=0.62, seed=n + 7)
            D.boots(w, u[2])
        if n in (3, 5):
            D.clock(w, -1.2, 2.2, hour=7.4 + n)

    def far_wall(w):
        if n == 1:  # keeps the books for half the road: slips, ledgers and the takings
            D.pinboard(w, 0.15, 1.45, 0.92, 0.66, ["rent", "night", "key", "moving"])
            D.shelf(w, 0.15, 2.0, 1.3, [D.books(-0.58, 11, 1), D.tin(0.3, "PINS"), D.mug(0.48)])
            D.trunk(w, -0.95)
            D.trunk(w, -0.95, 0.3, "#33496A", (0.5, 0.24, 0.32), z=0.2)
        elif n == 2:  # grows things in whatever holds soil
            D.shelf(w, -0.25, 1.25, 1.5, [D.potted(-0.55, 0.85, 4), D.potted(-0.05, 0.65, 9), D.bottles(0.33, 3, "#5F7F62")])
            D.shelf(w, 0.25, 1.88, 1.2, [D.potted(-0.4, 0.7, 12), D.tin(0.05, "SEEDS", "#5F7F62"), D.potted(0.4, 0.75, 2)])
            D.jerrycans(w, -0.55, 2)
        elif n == 3:  # fixes the pumps
            D.shelf(w, -0.35, 2.02, 1.5, [D.tote(-0.5, "SEALS"), D.tote(0.0, "VALVES", "#B8923A"), D.tin(0.45, "GREASE")])
            u = D.hooks(w, -0.4, 1.0, y=1.62, n=2)
            D.coat(w, u[0], "#B5602F", y=1.62, long=0.95, seed=31)
            D.satchel(w, u[1], "#33302A", y=1.628)
            D.bag(w, 0.75, "#6B5A3E")
            D.picture(w, 0.8, 1.5, 0.55, 0.4, 1)
        elif n == 4:  # only ever passing through, for two years now
            D.trunk(w, 0.9, size=(0.7, 0.34, 0.4))
            D.trunk(w, 0.88, 0.34, "#355B4E", (0.56, 0.28, 0.34), z=0.2)
            D.trunk(w, 0.9, 0.62, "#9A7A40", (0.42, 0.22, 0.28), z=0.17)
            D.picture(w, -0.75, 1.55, 0.66, 0.46, 0)
            D.picture(w, 0.1, 1.75, 0.42, 0.34, 2, "steel_dark")
            D.clock(w, 0.85, 1.9, hour=2.3)
            D.bag(w, -0.65)
        elif n == 5:  # flies the salt run
            D.shelf(w, 0.1, 1.55, 1.6, [D.carton(-0.55, "FILTERS", 3), D.books(-0.28, 4, 2), D.tin(0.25, "TEA", "#4F7566"), D.carton(0.58, "", 4, (0.24, 0.16, 0.18))])
            D.picture(w, -0.55, 2.1, 0.7, 0.44, 2)
            D.picture(w, 0.42, 2.08, 0.4, 0.3, 1, "steel_dark")
            D.bag(w, -0.45, "#33496A", long=0.75)
            D.trunk(w, 0.65, size=(0.5, 0.26, 0.36))
        else:  # takes in mending and washing
            D.shelf(w, 0.0, 1.2, 1.7, [D.pile(-0.6, "#8E3B2C", 4, 1), D.pile(-0.15, "#4F6A74", 5, 2), D.pile(0.32, "#C9A25A", 3, 3), D.bottles(0.62, 2, "#4F6A74", "SOAP")])
            D.shelf(w, 0.0, 1.75, 1.7, [D.pile(-0.55, "#5F7F62", 3, 4), D.carton(-0.05, "THREAD", 1), D.pile(0.45, "#A98A62", 4, 5)])
            D.pinboard(w, -0.5, 2.25, 0.6, 0.38, ["window", "cook"])
            D.trunk(w, -0.4, color="#8E3B2C")
            D.bag(w, 0.6, "#D9D2C0", long=0.55)

    end(-1, entry_wall)
    end(1, far_wall)
    mat = Mesh()
    D.rug(mat, -0.85, 0.75, -0.65, 0.35, ("#8E3B2C", "#5F7F62", "#33496A", "#9A7A40", "#4F6A74", "#6B4A5A")[n - 1])
    s.add(m, mat)
    p.own_mesh(f"room_{n}_things", m, far=45, shadow=False)


def garage(p):
    s = room(p, "garage", 18, 8, 8, 12, "navy", [("-x", -4.6, 4.6, 0, 3.1, "open"), ("+x", -3, 3, 1.4, 2.6, "glass")], floor="concrete", lamp="cool",
             air=False)
    s.put("pr_workbench", 3.4, -3, -90).put("pr_tool_cart_red", 2.8, 0.4, 70).put("pr_locker", 1.5, -5.55).put("pr_drum", 3.2, 3.4).put("pr_drum", 3.3, 4.1)
    s.put("sk_shelf_a", -1.4, -5.8)
    m = Mesh()
    Q.buggy(m, (16.9, 0, 10.6), 4)
    Q.tyre(m, (18.35, 0.429, 8.75), 25)  # the wheel off the hub, stood on its tread between two chocks
    for e in (-1, 1):
        at = np.array([18.35, 0, 8.75]) + ry(25) @ np.array([0, 0.035, e * 0.26])
        m.box("timber", (0.34, 0.07, 0.14), at, ry(25), bevel=0.012)
    m.collide((2.1, 1.6, 3.3), (16.9, 0.8, 10.6)).collide((0.3, 0.9, 0.85), (18.35, 0.45, 8.75), ry(25))
    shop_sign(b := Mesh(), "REPAIRS", 4, 0.6, "#36475F")
    m.merge(b, (13.9, 3.1, 8), ry(-90))
    p.own_mesh("buggy", m)
    s.use("term_repair", "terminal", 2.2, -3, 1.6, yaw=-90, label="Repairs")
    s.put("sk_shelf_b", 0.1, 5.8, 180)
    m = Mesh()

    def back(w):  # the south wall: +x along it is west
        D.toolboard(w, -2.05, 1.55, 1.7, 0.95)
        D.tyres(w, -3.2, 3)
        D.gas_pair(w, 2.5)
        D.extinguisher(w, 1.5)
        D.picture(w, 3.35, 1.7, 0.5, 0.36, 1, "steel_dark")

    def north(w):
        D.clock(w, 0.25, 2.45, hour=4.6)
        D.pinboard(w, 2.9, 1.65, 0.75, 0.62, ["fuel", "lift", "haul", "crane"])
        u = D.hooks(w, -3.0, 1.0, n=3)
        D.coat(w, u[0], "#B5602F", long=0.9, seed=5)
        D.coat(w, u[2], "#33496A", long=0.8, seed=6)
        D.boots(w, u[1])

    def east(w):  # +x along it is south
        D.hose_reel(w, 4.75)

    D.wall(m, 18, 13.795, 180, back)
    D.wall(m, 18, 2.205, 0, north)
    D.wall(m, 21.795, 8, -90, east)
    p.own_mesh("garage_things", m, far=45, shadow=False)


def shelter(p):
    """The storm cellar: thick door, cots, water and a radio."""
    s = room(p, "shelter", 18, 20, 8, 12, "mustard", [("-x", -0.9, 0.9, 0, 2.4, "open")], floor="concrete")
    door(p, "door_shelter", 14, 20, -90, style="lock")
    for i, z in enumerate((-4.4, -2.2, 2.2, 4.4)):
        s.put("sk_bunk", 3.8, z, -90)
    s.put("sk_shelf_b", 0, 5.8, 180).put("sk_shelf_c", 2.2, 5.8, 180).put("pr_drum", -3.2, 5.2).put("pr_drum", -2.5, 5.3).put("pr_bench", -1, 0)
    s.put("pr_terminal_weather", -1, -5.3)
    s.use("bed_7", "bed", 2.3, -2.2, 1.4, label="Cot").use("term_weather", "terminal", -1, -4.3, 1.5, label="Storm radio")
    s.put("sk_table", -2.5, -3.0).put("sk_stool", -2.5, -2.2).put("sk_stool", -1.7, -3.0)
    m = Mesh()

    def north(w):  # the radio's wall
        D.pinboard(w, -2.6, 1.6, 0.95, 0.66, ["night", "med", "moving", "per"])
        D.clock(w, -1.0, 2.35, hour=11.2)
        D.first_aid(w, 0.5)
        D.extinguisher(w, 1.25)
        D.picture(w, 2.6, 1.65, 0.8, 0.52, 0)

    def west(w):  # +x along it is north
        D.jerrycans(w, 1.7, 3)
        D.shelf(w, 3.55, 1.25, 1.7, [D.pile(-0.6, "#8C8377", 5, 1), D.pile(-0.15, "#4F6A74", 5, 2), D.pile(0.3, "#8E3B2C", 5, 3), D.tin(0.68, "SALT")])
        D.shelf(w, 3.55, 1.85, 1.7, [D.carton(-0.5, "LAMPS", 2), D.carton(-0.1, "RATIONS", 3, (0.36, 0.22, 0.2)), D.bottles(0.25, 5, "#4F7566", "WATER")])
        D.trunk(w, 3.2, color="#9A7A40")
        D.trunk(w, 4.0, color="#355B4E", size=(0.7, 0.34, 0.4))
        u = D.hooks(w, -4.4, 1.5, n=4)
        D.coat(w, u[0], "#B8923A", long=0.85, seed=11)
        D.coat(w, u[2], "#7E3A31", long=0.85, seed=12)
        D.cap(w, u[3])
        D.boots(w, u[1])
        D.boots(w, u[3], "#4A3F30")

    def south(w):  # over the water drums
        D.shelf(w, 2.85, 1.45, 1.3, [D.tote(-0.35, "BLANKETS", "#33496A", (0.5, 0.28, 0.22)), D.pile(0.3, "#5F7F62", 4, 6)])

    D.wall(m, 18, 14.205, 0, north)
    D.wall(m, 14.205, 20, 90, west)
    D.wall(m, 18, 25.795, 180, south)
    p.own_mesh("shelter_things", m, far=45, shadow=False)
    m = Mesh()
    m.text("black", "STORM CELLAR", 0.36, (13.995, 2.75, 20), ry(-90), depth=0.01, track=0.05)
    p.own_mesh("shelter_sign", m)


def diner(p):
    s = room(p, "diner", -4, 30, 20, 8, "red", [("-z", *entry(5, 1.8, 2.4)), ("-z", -8.5, 3, 0.9, 2.5, "glass"), ("+z", -8, 8, 1.0, 2.5, "glass"),
                                                 ("+x", *entry(0, 1.8, 2.4))], floor="terrazzo", lining="tile_white")
    door(p, "door_diner", 1, 26, 180, slide=1)
    s.put("sk_noodle_bar", -4, 1.2, 180).put("sk_kitchenette", -7.6, 3.8, 180).put("sk_shelf_a", -4.4, 3.8, 180).put("sk_vending", 8.4, -3.8)
    for x in (-8, -4.5, -1):
        s.put("sk_table", x, -2.8)
        s.put("sk_stool", x - 0.75, -2.8).put("sk_stool", x + 0.75, -2.8)
    s.use("term_food", "terminal", -4, -0.6, 1.6, yaw=180, label="Kitchen")
    for x in (3.0, 6.4):  # the window tables at the quiet end
        s.put("sk_table", x, 2.55).put("sk_stool", x - 0.75, 2.55).put("sk_stool", x + 0.75, 2.55)
    s.put("pr_bench", 9.4, 2.5, -90).put("sk_tub_b", 9.35, -1.75).put("sk_tub", -9.25, -3.2)
    m = Mesh()

    def far_end(w):  # +x along it is north
        D.pinboard(w, 0.9, 1.6, 1.1, 0.72, ["cook", "poker", "window", "sorry", "teach"])
        D.picture(w, -0.7, 1.7, 0.9, 0.58, 0)
        D.clock(w, 2.4, 2.4, hour=12.1)
        u = D.hooks(w, 2.5, 1.0, n=3)
        D.coat(w, u[0], "#5F7F62", seed=21)
        D.cap(w, u[2], "#7E3A31")

    def desk_end(w):  # +x along it is south
        D.picture(w, 2.5, 1.7, 1.2, 0.72, 2)
        D.clock(w, 1.35, 2.35, hour=12.1)
        u = D.hooks(w, -2.4, 1.4, n=4)
        D.coat(w, u[0], "#33496A", seed=22)
        D.coat(w, u[2], "#B5602F", seed=23)
        D.satchel(w, u[3])

    def by_door(w):
        D.pinboard(w, 7.05, 1.6, 0.8, 0.62, ["stacker", "paint", "plumb", "rent"])
        D.extinguisher(w, 6.2)

    D.wall(m, -13.795, 30, 90, far_end)
    D.wall(m, 5.795, 30, -90, desk_end)
    D.wall(m, -4, 26.205, 0, by_door)
    p.own_mesh("diner_things", m, far=45, shadow=False)
    r = room(p, "desk", 10, 30, 8, 8, "green", [("-x", *entry(0, 1.8, 2.4)), ("-z", *entry(-2, 1.8, 2.4)), ("-z", 0, 3.2, 0.9, 2.4, "glass")])
    door(p, "door_desk", 8, 26, 180, slide=-1)
    r.put("sk_counter", 1.6, 1.2, 180).put("sk_shelf_b", 2.4, 3.8, 180).put("sk_shelf_c", 0.2, 3.8, 180).put("sk_jobboard", 3.8, -1, -90, 1.0)
    r.put("pr_bench", -3.4, 2.4, 90)
    r.use("term_shop", "terminal", 1.6, -0.1, 1.5, yaw=180, label="Front desk and shop").use("term_jobs", "terminal", 2.8, -1.4, 1.6, yaw=-90, label="Work board")
    m = Mesh()

    def keys(w):  # +x along it is north
        D.picture(w, -2.4, 1.75, 0.9, 0.6, 1)
        D.clock(w, 2.3, 2.3, hour=12.1)
        D.shelf(w, 2.3, 1.5, 1.2, [D.books(-0.5, 7, 3), D.tin(0.1, "KEYS", "#9A7A40"), D.potted(0.4, 0.6, 7)])

    D.wall(m, 6.205, 30, 90, keys)
    p.own_mesh("desk_things", m, far=45, shadow=False)
    m = Mesh()
    for text, x, w, c in (("DINER", -5, 6, "#8E3B2C"), ("RECEPTION", 10.4, 4, "#355B4E")):
        shop_sign(b := Mesh(), text, w, 0.7, c)
        m.merge(b, (x, 2.75, 25.95), ry(180))
    p.own_mesh("signs", m)


def build():
    p = Place("stack_halfway", [KIT, STATION, SCREENS])
    footing(p, ORU, -30, 30, -51, 37, seed=4, soil=SALT)
    s = pad(p, 0, -26, "HW 1", fuel=(1, 0.3))
    s.spawn("arrive_n", 0, 22.5, 180)
    court(p)
    tower(p, 25, 0)
    rooms(p)
    garage(p)
    shelter(p)
    diner(p)
    for x, z, c in ((-20, 4, "orange"), (-20, 5.75, "white"), (-20.6, 8, "teal")):
        p.put("pr_crate_" + c, (x, 0, z), 11 * z)
    m = Mesh()
    for x in (-13, 13):  # a row of bollards with ropes marks the way in from the pad
        for z in (-2, 0.6):
            m.lathe("white", [(0.12, 0), (0.12, 0.94), (0.105, 0.985), (0.06, 1.0), (0, 1.0)], (x, 0, z), seg=28, color=PAINT["red"])
            m.lathe("paint_white", [(0.121, 0.72), (0.123, 0.725), (0.123, 0.815), (0.121, 0.82)], (x, 0, z), seg=28)
            m.lathe("steel_dark", [(0.2, 0), (0.2, 0.02), (0.12, 0.022)], (x, 0, z), seg=28)
            m.collide((0.26, 1, 0.26), (x, 0.5, z))
        m.tube("cloth", [(x, 0.88 - 0.3 * 4 * t * (1 - t), -1.88 + 2.36 * t) for t in np.linspace(0, 1, 14)], 0.018, 10, color="#C7B7A0")
    p.own_mesh("bollards", m)
    p.view("hero", (-46, 24, -34), (2, 3, 14), 58)
    p.view("court", (-1, 1.7, 0.5), (1, 3.6, 26), 82)
    p.view("diner", (2.6, 1.7, 28.4), (-9, 1.0, 31), 82)
    p.view("room", (-14.6, 1.7, 7.0), (-16.8, 1.0, 3.0), 88)
    p.view("balcony", (-13, 5.7, 25), (3, 3.2, 8), 82)
    return finish(p)
