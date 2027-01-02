"""Needle: a relay on the high ground of Sill. A thin stair tower with boxes pushed through it crosswise, one way and then the other.

The way up is inside until the third floor, then through a lock and up the open side to the dish deck.
"""

import numpy as np

from ..kit.mesh import ry, smooth_path, align_y
from ..kit.place import Place
from ..kits import props_stackhouse as Q
from ..kits.props_stackhouse import Mesh, T
from ..kits.stackhouse import FRAME, KIT, PAINT
from ..kits.screens import KIT as SCREENS
from ..kits.station import KIT as STATION
from ..stackhouse import dressing as D
from ..stackhouse.ground import SILL, boxes, deck, door, entry, finish, flight, footing, lock, pad, rails, room, side

WHERE = {"body": SILL, "lat": -9.597, "lon": 16.081, "heading": 60, "elevation": 393.7, "radius": 54}
CX, CZ = 0, 12  # middle of the core, 12 x 4 m
FLOORS = 4
LANE = CZ - 0.95  # z of the stair lane
UP, HEAD = CX + 3.0, CX - 2.25  # x where each flight starts and ends


def core(p):
    """Stair tower: a wall per floor so each one can have its own doors."""
    m = Mesh()
    c = PAINT["red"]
    doors = {0: [("-z", *entry(-4.6, 1.8, 2.4))], 1: [("+z", *entry(-4, 1.2))], 2: [("+z", *entry(4, 1.2)), ("-x", *entry(0.85, 1.2))], 3: [("+x", *entry(0.85, 1.8, 2.4))]}
    for f in range(FLOORS):
        y = 4 * f
        for s, yaw, L, out in (("+z", 0, 12, 2), ("-z", 180, 12, 2), ("+x", 90, 4, 6), ("-x", -90, 4, 6)):
            flip = -1 if s in ("-z", "+x") else 1
            hs = [(*sorted((flip * q[1], flip * q[2])), *q[3:]) for q in doors[f] if q[0] == s]
            if s == "-z":
                hs.append((-1.2, 2.6, 1.3, 1.9, "glass"))
            side(m, L, 4.0, hs, c, "white_panel", np.array([CX, y, CZ]) + ry(yaw) @ np.array([0, 0, out]), ry(yaw))
        if f:
            deck(m, CX - 5.8, CX + 5.8, CZ, CZ + 1.8, y, edge=PAINT["grey"])
            deck(m, CX - 5.8, HEAD, CZ - 1.8, CZ, y, edge=PAINT["grey"])
            deck(m, UP, CX + 5.8, CZ - 1.8, CZ, y, edge=PAINT["grey"])
            rails(m, (HEAD, y, CZ - 0.04), (UP, y, CZ - 0.04))
            if f == FLOORS - 1:
                rails(m, (UP, y, CZ - 0.04), (UP, y, CZ - 1.75))
        for x in (-4, 0, 4):
            m.box("lamp_warm", (1.2, 0.05, 0.16), (CX + x, y + 3.72, CZ + 1.0), bevel=0)
        p.light((CX - 3.5, y + 3.3, CZ + 0.9), "#FFE0BC", 2.2, 6.5, far=60)
        p.light((CX + 3.5, y + 3.3, CZ + 0.9), "#FFE0BC", 2.2, 6.5, far=60)
        m.text("black", str(f + 1), 0.8, (CX + 1.8, y + 1.5, CZ + 1.785), ry(180), depth=0.008)
        if f < FLOORS - 1:
            flight(p, UP, LANE, 90, y)
    m.box("timber", (11.96, 0.2, 3.96), (CX, -0.09, CZ), bevel=0)
    m.box("white", (11.9, 0.28, 3.9), (CX, 16.05 - 0.2, CZ), bevel=0, color=np.asarray([0.2, 0.05, 0.04]))
    m.collide((12, 0.2, 4), (CX, 15.9, CZ))
    for sx in (-1, 1):
        for sz in (-1, 1):
            m.box("white", (0.3, 16.2, 0.3), (CX + sx * 6, 8.1, CZ + sz * 2), bevel=0, color=FRAME)
    p.own_mesh("core", m)
    p.volume("interior_core", "interior", (CX, 8, CZ), (12, 16, 4))
    p.probe((CX, 8, CZ), (11.1, 16, 3.1), "#9A948A", 0.6)
    p.put("sk_shelf_a", (CX + 4.4, 0, CZ + 1.8), 180).put("pr_locker", (CX + 2.6, 0, CZ + 1.55), 180).put("sk_jobboard", (CX - 0.8, 0.95, CZ + 1.8), 180)
    p.point("term_jobs", "terminal", (CX - 0.8, 0, CZ + 0.8), 1.4, 180, "Repair calls")


def landings(p):
    """What hangs in the stair tower on the way up. x runs along each wall from the middle of it, to the right as you face it."""
    m = Mesh()

    def radio_floor(w):
        D.first_aid(w, 2.4, 1.5)
        D.extinguisher(w, 2.95)
        D.picture(w, 0.9, 1.6, 0.9, 0.56, 0)
        D.picture(w, -0.1, 1.6, 0.6, 0.42, 2, "steel_dark")
        u = D.hooks(w, -4.2, 1.6, n=4)
        for i, c in ((0, "#B5602F"), (2, "#33496A"), (3, "#B8923A")):
            D.coat(w, u[i], c, long=0.85, seed=41 + i)
        D.cap(w, u[1])
        D.boots(w, -4.6)
        D.boots(w, -3.8, "#4A3F30")

    def cabin_floor(w):
        D.pinboard(w, 0.6, 1.55, 1.15, 0.72, ["night", "cook", "med", "moving", "sorry"])
        D.picture(w, 2.3, 1.6, 0.9, 0.58, 1)
        D.shelf(w, 4.4, 1.55, 1.2, (D.books(-0.5, 7, 3), D.potted(0.1), D.mug(0.4)))
        D.extinguisher(w, -0.5)

    def lock_floor(w):
        u = D.hooks(w, -4.0, 2.0, n=5)
        for i, c in ((0, "#B5602F"), (1, "#B5602F"), (3, "#33496A"), (4, "#7E3A31")):
            D.coat(w, u[i], c, long=0.95, seed=51 + i)
        D.satchel(w, u[2])
        D.boots(w, -4.5)
        D.boots(w, -3.5, "#4A3F30")
        D.first_aid(w, -2.55, 1.5)
        D.hose_reel(w, -0.7, 1.25, "#B5602F")
        D.toolboard(w, 1.3, 1.55, 1.9, 0.95)
        D.shelf(w, 3.5, 1.5, 1.4, (D.tote(-0.42, "CLIPS"), D.tin(0.0, "GREASE"), D.carton(0.4, "FUSES", 2)))
        D.picture(w, 5.0, 1.6, 0.8, 0.52, 0)

    for y, draw in ((4, radio_floor), (8, cabin_floor), (12, lock_floor)):
        D.wall(m, CX, CZ + 1.79, 180, draw, y=y)
    # the blind ends: a view at the radio floor, and at the top the spare dish gear
    D.wall(m, CX - 5.79, CZ + 0.3, 90, lambda w: D.picture(w, 0, 1.6, 1.3, 0.8, 2), y=4)
    D.wall(m, CX - 5.79, CZ + 0.3, 90, lambda w: (D.pinboard(w, -0.5, 1.6, 0.95, 0.72, ["fuel", "lift", "haul", "crane"]), D.trunk(w, -0.5), D.trunk(w, -0.5, 0.3, "#33604F"), D.jerrycans(w, 0.5, 2)),
           y=12, solid=(1.9, 0.6, 0.42))
    D.wall(m, CX + 5.79, CZ + 0.3, -90, lambda w: D.picture(w, 0, 1.6, 1.3, 0.8, 1), y=4)
    p.own_mesh("landings", m, far=45, indoors=True)


def arms(p):
    """The boxes that stick out, each held up by a strut."""
    lock(p, "lock", CX - 5.45, CZ - 4, 180, "mustard")
    s = room(p, "radio", CX - 4, CZ + 8, 4, 12, "mustard", [("-z", *entry(0)), ("-x", -4.5, 4.5, 1.0, 2.5, "glass"), ("+z", -1.4, 1.4, 0.8, 2.6, "glass")], y=4,
             lining="timber_pale")
    door(p, "door_radio", CX - 4, CZ + 2, 180, 4, style="room", color=PAINT["mustard"])
    m = Mesh()
    for i in range(5):  # racks of radio sets down one side
        z = CZ + 4 + 1.9 * i
        x = CX - 2.42
        m.box("steel_dark", (0.40, 0.08, 1.46), (x, 4.06, z), bevel=0.006)
        m.box("steel_dark", (0.42, 0.04, 1.5), (x, 6.1, z), bevel=0.006)
        for e in (-1, 1):
            m.box("wall_panel_dark", (0.40, 2.0, 0.02), (x, 5.09, z + e * 0.735), bevel=0)
            m.box("steel_satin", (0.03, 2.04, 0.05), (x - 0.19, 5.09, z + e * 0.71), bevel=0.003)
        for j in range(5):
            k = Mesh()
            Q.radio_set(k, seed=(3 * i + 5 * j + j * j) % 8 + (i % 2) * 8, w=1.36, h=0.385)
            m.merge(k, (x - 0.19, 4.115 + 0.395 * j, z), ry(-90))
        for e in (-0.4, 0, 0.35):  # leads up to the tray
            m.tube("rubber", [(x + 0.08, 6.1, z + e), (x + 0.08, 6.5, z + e), (x + 0.02, 6.66, z + e * 0.8), (x, 6.70, z + e * 0.5)], 0.014, 8)
        m.collide((0.45, 2.1, 1.5), (x, 5.05, z))
    x = CX - 2.42
    for e in (-0.14, 0.14):
        m.box("steel_satin", (0.02, 0.06, 9.4), (x + e, 6.72, CZ + 7.7), bevel=0)
    for i in range(24):
        m.box("steel_satin", (0.28, 0.015, 0.03), (x, 6.70, CZ + 3.2 + 0.4 * i), bevel=0)
    for i in range(5):
        for e in (-0.14, 0.14):
            m.rod("steel_satin", (x + e, 6.72, CZ + 3.3 + 2.2 * i), (x + e, 7.2, CZ + 3.3 + 2.2 * i), 0.006, seg=6)
    for e in (-0.06, 0, 0.05):
        m.tube("rubber", [(x + e, 6.725, CZ + 3.1), (x + e + 0.02, 6.725, CZ + 7), (x + e, 6.725, CZ + 12.3)], 0.016, 8)
    m.box("timber_pale", (0.8, 0.04, 6), (CX - 5.4, 4.76, CZ + 8), bevel=0.008)
    m.box("steel_dark", (0.03, 0.07, 5.8), (CX - 5.06, 4.705, CZ + 8), bevel=0)
    m.collide((0.8, 0.8, 6), (CX - 5.4, 4.4, CZ + 8))
    for i in range(3):
        z = CZ + 6.2 + 1.8 * i
        Q.desk_screen(m, (CX - 5.56, 4.78, z), 90 + (6, 0, -6)[i], ("stack_relay", "stack_relay_b", "stack_relay_c")[i], 0.62)
        Q.keyboard(m, (CX - 5.24, 4.78, z + 0.02), 90)
        m.box("steel_dark", (0.66, 0.70, 0.04), (CX - 5.4, 4.385, CZ + 5.2 + 2.8 * i), bevel=0.004)
        m.box("steel_dark", (0.74, 0.03, 0.08), (CX - 5.4, 4.025, CZ + 5.2 + 2.8 * i), bevel=0.004)
    # what a watch leaves on a desk: a lamp, a mug, the log, a desk microphone and a headset on its hook
    T.bench_lamp(m, (CX - 5.6, 4.78, CZ + 10.6), 60)
    T.mug(m, (CX - 5.2, 4.78, CZ + 6.75), 30, "#8E3B2C")
    T.clipboard(m, (CX - 5.25, 4.782, CZ + 9.0), 80, "stack_radio")
    m.lathe("steel_dark", [(0.055, 0), (0.055, 0.018), (0.04, 0.026), (0, 0.026)], (CX - 5.42, 4.78, CZ + 7.05), seg=24)
    m.tube("steel_satin", smooth_path([(CX - 5.42, 4.80, CZ + 7.05), (CX - 5.42, 4.95, CZ + 7.05), (CX - 5.36, 5.05, CZ + 7.05)], 6), 0.005, 8)
    m.rod("rubber", (CX - 5.37, 5.035, CZ + 7.05), (CX - 5.33, 5.09, CZ + 7.05), 0.016, seg=16, caps=True)
    p.own_mesh("radio_sets", m)
    s.put("sk_stool", -0.5, 0).put("sk_stool", -0.5, 1.9)
    s.use("term_relay", "terminal", -0.3, 0.6, 1.4, yaw=90, label="Relay desk")
    q = room(p, "cabin", CX + 4, CZ + 8, 4, 12, "green", [("-z", *entry(0)), ("+x", -3, 4.5, 1.0, 2.4, "glass"), ("+z", -1.4, 1.4, 0.8, 2.6, "glass")], y=8, lining="timber_pale")
    door(p, "door_cabin", CX + 4, CZ + 2, 180, 8, style="room", color=PAINT["green"])
    q.put("sk_bunk", -1.8, 1.0, 90).put("sk_bunk", -1.8, 3.6, 90).put("sk_kitchenette", -1.8, -2.4, 90).put("sk_table", 1.2, 4.6).put("sk_stool", 1.2, 3.8).put("sk_tub", -1.2, 5.3)
    q.use("bed_1", "bed", -0.5, 1.0, 1.3, label="Bunk").use("bed_2", "bed", -0.5, 3.6, 1.3, label="Bunk")
    t = room(p, "store", CX - 10, CZ, 8, 4, "navy", [("+x", *entry(0.85)), ("-z", -3, 1, 1.0, 2.2, "glass")], y=8, floor="wall_panel_dark", lamp="cool")
    door(p, "door_store", CX - 6, CZ + 0.85, 90, 8, style="room", color=PAINT["navy"], slide=1)
    t.put("pr_workbench", -1.2, -1.4, 0).put("sk_shelf_b", -2.4, 1.8, 180).put("sk_shelf_c", -0.2, 1.8, 180)
    t.use("term_repair", "terminal", -1.2, -0.3, 1.3, label="Workbench").use("term_shop", "terminal", -1.3, 0.8, 1.3, label="Spares")
    lock(p, "lock_top", CX + 8, CZ, 90, "mustard", y=12)
    # closed boxes on the pad side, and one on the way up
    boxes(p, [("rooms_a", "cream", CX + 3.95, 4, CZ - 8, 90), ("mixed_b", "brick", CX - 4, 8, CZ - 8, -90), ("slim", "grey", CX - 12, 12, CZ, 0)])
    m = Mesh()
    for x, y, d in ((CX - 4, 4, 1), (CX + 4, 8, 1), (CX + 3.95, 4, -1), (CX - 4, 8, -1)):  # struts back to the core
        for sx in (-1.8, 1.8):
            m.beam("white", (x + sx, y - 0.25, CZ + d * 11.5), (x + sx, y - 3.9, CZ + d * 2.1), 0.22, color=FRAME)
            e, f = np.array([x + sx, y - 0.25, CZ + d * 11.5]), np.array([x + sx, y - 3.9, CZ + d * 2.1])
            if y == 4:  # the low ones come down to where people walk
                m.collide((0.24, np.linalg.norm(e - f), 0.24), (e + f) / 2, align_y(e - f))
            m.beam("white", (x + sx, y - 0.3, CZ + d * 2), (x + sx, y - 0.3, CZ + d * 14), 0.24, color=FRAME)
    for sz in (-1.8, 1.8):
        m.beam("white", (CX - 13.5, 7.75, CZ + sz), (CX - 6.1, 3.5, CZ + sz), 0.22, color=FRAME)
        m.beam("white", (CX - 17.5, 11.7, CZ + sz), (CX - 14, 8, CZ + sz), 0.18, color=FRAME)
    p.own_mesh("struts", m)


def roof(p):
    """Balcony outside the top lock, the open stair, and the deck with the dishes."""
    m = Mesh()
    a, b = CX + 10, CX + 13
    deck(m, a, b, CZ - 5, CZ + 2, 12, edge=FRAME)
    rails(m, (a + 0.05, 12, CZ + 1.95), (b - 0.05, 12, CZ + 1.95), (b - 0.05, 12, CZ - 4.95), (CX + 11.5, 12, CZ - 4.95))
    rails(m, (a + 0.05, 12, CZ - 2.05), (a + 0.05, 12, CZ - 3.0))
    deck(m, CX + 4.6, a, CZ - 5, CZ - 2.95, 12, edge=FRAME)
    rails(m, (CX + 4.85, 12, CZ - 3.0), (a, 12, CZ - 3.0))
    rails(m, (CX + 4.85, 12, CZ - 4.95), (CX + 11.5, 12, CZ - 4.95))
    # the last flight climbs along the outside wall to the roof
    deck(m, CX - 6, CX + 6, CZ - 2, CZ + 2, 16.1, t=0.1, edge=FRAME)
    top = CX + 4.6 + 0.2 - 5.25
    deck(m, top - 2.2, top + 0.02, CZ - 4.8, CZ - 2, 16.1, edge=FRAME)
    m.beam("white", (top - 1.1, 15.7, CZ - 4.6), (top - 1.1, 12.6, CZ - 2.1), 0.18, color=FRAME)
    for x, y in ((a + 0.2, 8.7), (b - 0.2, 7.4)):  # both down to the corner post of the core
        m.beam("white", (x, 11.7, CZ - 4.8), (CX + 5.92, y, CZ - 1.92), 0.2, color=FRAME)
    y = 16.1
    rails(m, (top - 2.15, y, CZ - 2.0), (top - 2.15, y, CZ - 4.75), (top, y, CZ - 4.75))
    rails(m, (top - 2.15, y, CZ - 1.95), (CX - 5.95, y, CZ - 1.95), (CX - 5.95, y, CZ + 1.95), (CX + 5.95, y, CZ + 1.95), (CX + 5.95, y, CZ - 1.95), (top + 0.05, y, CZ - 1.95))
    rails(m, (top, y, CZ - 3.1), (top, y, CZ - 1.95))
    # mast
    mx = CX + 4.6
    for k in range(3):
        q = ry(120 * k)
        m.beam("white", q @ np.array([0, y, 0.7]) + [mx, 0, CZ + 0.6], q @ np.array([0, y + 20, 0.25]) + [mx, 0, CZ + 0.6], 0.09, color="#B8923A")
        for i in range(10):
            r0, r1 = 0.7 - 0.045 * i, 0.7 - 0.045 * (i + 1)
            m.rod("yellow", q @ np.array([0, y + 2 * i, r0]) + [mx, 0, CZ + 0.6], ry(120 * (k + 1)) @ np.array([0, y + 2 * i + 2, r1]) + [mx, 0, CZ + 0.6], 0.025, seg=5)
    for i, h in enumerate((8, 12, 15)):
        a_ = ry(70 * i + 20)
        o = np.array([mx, y + h, CZ + 0.6])
        r_ = a_ @ np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]], float)
        r0 = 0.7 - 0.0225 * h  # how thick the mast is here
        m.lathe("white_panel", [(0, 0), (0.3, 0.0), (0.56, 0.08), (0.6, 0.14), (0.6, 0.36), (0.57, 0.38), (0, 0.42)], o + a_ @ np.array([0, 0, 0.62]), r_, seg=36)
        for e in (-0.35, 0.35):
            m.rod("steel_satin", o + [0, e, 0], o + a_ @ np.array([0, e * 0.7, 0.64]), 0.03, seg=12)
        m.beam("steel_satin", o + [0, -0.6, 0], o + [0, 0.6, 0], 0.07)
        for e in (-0.5, 0.5):
            for k in range(3):
                m.rod("steel_satin", o + [0, e, 0], o + ry(120 * k) @ np.array([0, e, r0]), 0.02, seg=8)
        m.tube("rubber", smooth_path([o + a_ @ np.array([0, 0.1, 0.63]), o + a_ @ np.array([0.08, -0.2, 0.3]), o + [0.03, -0.7, 0], [mx + 0.03, y + 0.1, CZ + 0.6]], 6), 0.018, 8)
    m.box("steel_satin", (0.07, 2.4, 0.07), (mx, y + 17.6, CZ + 0.6), bevel=0.005)  # post the whips are clamped to
    for e in (16.5, 18.7):
        for k in range(3):
            m.rod("steel_satin", (mx, y + e, CZ + 0.6), ry(120 * k) @ np.array([0, y + e, 0.7 - 0.0225 * e]) + [mx, 0, CZ + 0.6], 0.018, seg=8)
    for s in (-1, 1):
        for h in (17, 18.2):
            m.rod("steel_bright", (mx - s * 1.8, y + h, CZ + 0.6), (mx + s * 0.1, y + h, CZ + 0.6), 0.02)
    m.cyl("steel_dark", 0.32, 0.05, (mx, y + 19.98, CZ + 0.6), seg=24)
    m.lathe("lamp_red", [(0.12, 0), (0.12, 0.2), (0.08, 0.27), (0, 0.29)], (mx, y + 20.03, CZ + 0.6), seg=22)
    m.lathe("steel_dark", [(0.85, 0), (0.85, 0.03), (0, 0.03)], (mx, y, CZ + 0.6), seg=32)
    for i in range(46):  # climbing rungs up one leg
        h = 0.5 + 0.4 * i
        m.rod("steel_satin", (mx - 0.14, y + h, CZ + 0.6 + 0.7 - 0.0225 * h), (mx + 0.14, y + h, CZ + 0.6 + 0.7 - 0.0225 * h), 0.012, seg=8, caps=True)
    m.collide((1.3, 3, 1.3), (mx, y + 1.5, CZ + 0.6))
    p.own_mesh("roof", m)
    p.put("sk_dish_4", (CX - 3.6, y, CZ + 0.4), 25)
    flight(p, CX + 4.8, CZ - 3.95, 90, 12.1)
    p.put("pr_terminal_dish", (CX - 0.4, y, CZ + 1.5), 180)
    p.point("term_dish", "terminal", (CX - 0.4, y, CZ + 0.6), 1.4, 180, "Dish control")
    p.light((CX, y + 2.6, CZ), "#FFE7C8", 2, 9, far=120)


def build():
    p = Place("stack_needle", [KIT, STATION, SCREENS])
    footing(p, SILL, -20, 20, -49, 29, seed=31)
    s = pad(p, 0, -24.5, "RELAY", fuel=(-1, 0.2))
    s.spawn("arrive_n", CX - 4.6, 24.5, 180)
    core(p)
    landings(p)
    arms(p)
    roof(p)
    m = Mesh()
    # name down the end wall, where nothing covers it
    for i, ch in enumerate("NEEDLE"):
        m.text("lamp_warm", ch, 1.15, (CX + 6.02, 9.6 - 1.55 * i, CZ), ry(90), depth=0.03)
    p.own_mesh("name", m, solid=False)
    p.put("sk_air_unit", (12, 0, 14), 20)
    for i in range(4):
        p.put("pr_crate_" + ["teal", "white"][i % 2], (11 + 1.4 * (i % 3), 1.25 * (i // 3), 20), 5 * i)
    p.view("hero", (-34, 20, -26), (0, 9, 8), 58)
    p.view("foot", (12, 1.7, -4), (-1, 11, 12), 80)
    p.view("stairs", (-5.4, 5.7, 13.2), (4, 7.4, 11.2), 88)
    p.view("radio", (-4.4, 5.7, 14.7), (-3.8, 5.0, 24), 80)
    p.view("roof", (3, 17.8, 13.2), (-6, 17.2, 10), 85)
    return finish(p)
