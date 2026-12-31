"""The Pound: a customs fort made of the cargo it holds, on the plains of Oru.

Four walls of sealed boxes, three long and two high, turn round a yard. Guards walk the top; the searchlight cabin sits on the corner.
"""
import math

import numpy as np

from ..kit.mesh import Mesh, ry, rz
from ..kit.place import Place
from ..kits.stackhouse import FRAME, KIT, PAINT, fold, shop_sign
from ..kits.station import KIT as STATION
from ..stackhouse.ground import ORU, boxes, deck, door, entry, finish, flight, footing, legs, pad, rails, room

WHERE = {"body": ORU, "lat": -2.930, "lon": 26.172, "heading": 180, "elevation": 635.7, "radius": 54}
GREY = "#5E6468"


def walls(p):
    g = np.random.default_rng(21)
    rows = []
    for x, z, yaw, walk in ((-14, 4, 180, 1), (-2, 4, 180, 2), (10, 4, 180, 0), (18, 8, 90, 0), (18, 20, 90, 0), (18, 32, 90, 0),
                            (14, 40, 0, 0), (2, 40, 0, 1), (-10, 40, 0, 0), (-18, 36, -90, 0), (-18, 24, -90, 0), (-18, 12, -90, 0)):
        for y in (0, 4):
            if y == 0 and walk:
                continue
            rows.append(("plain", ["grey", "navy", "grey", "brown", "green"][g.integers(5)], x, y, z, yaw))
    boxes(p, rows)
    m = Mesh()
    for x0, x1, z0, z1 in ((-20, 16, 2, 6), (16, 20, 2, 38), (-16, 20, 38, 42), (-20, -16, 6, 42)):
        deck(m, x0, x1, z0, z1, 8, t=0.3, edge=GREY)
    deck(m, -16, -14.3, 15.2, 17.5, 8, edge=GREY)
    deck(m, -16, -14.3, 22.7, 26, 4, edge=GREY)
    legs(m, [(-14.4, 15.3), (-14.4, 17.3)], 7.8)
    legs(m, [(-14.4, 23.6), (-14.4, 25.8)], 3.8)
    # outside: a solid parapet with gaps to look through; inside: rails
    for a, b, yaw in (((-20, 2), (20, 2), 0), ((20, 2), (20, 42), 90), ((20, 42), (-20, 42), 180), ((-20, 42), (-20, 2), 270)):
        a, b = np.array(a, float), np.array(b, float)
        d = (b - a) / 40
        n = np.array([-d[1], d[0]])
        for i in range(10):
            c = a + d * (4 * i + 2) + n * 0.1
            r = ry(-math.degrees(math.atan2(d[1], d[0])))
            m.box("white", (4 if i % 2 else 3.98, 1.0, 0.14), (c[0], 8.5, c[1]), r, bevel=0, color=GREY)
            if i % 2 == 0:
                m.box("white", (2.4, 0.9, 0.12), (c[0], 9.45, c[1]), r, bevel=0, color=PAINT["mustard"])
        c = (a + b) / 2 + n * 0.1
        m.collide((40, 1.3, 0.3), (c[0], 8.65, c[1]), r)
    rails(m, (-16, 8, 15.3), (-16, 8, 6), (16, 8, 6), (16, 8, 38), (-16, 8, 38), (-16, 8, 17.5))
    rails(m, (-16, 8, 15.3), (-14.4, 8, 15.3), (-14.4, 8, 17.5))
    rails(m, (-14.4, 4, 22.8), (-14.4, 4, 25.9))
    # gate frame, 12 m wide with one leaf that slides and one that is welded shut
    for x in (-8, 4):
        m.box("yellow", (0.4, 4, 4.1), (x, 2, 4), bevel=0.02)
        m.collide((0.4, 4, 4.1), (x, 2, 4))
        for i in range(6):
            m.box("black", (0.42, 0.3, 4.12), (x, 0.4 + 0.64 * i, 4), bevel=0)
    m.box("steel_dark", (12, 0.4, 0.5), (-2, 3.75, 2.6), bevel=0)
    for x0, z in ((-8, 2.75),):
        for i in range(12):
            m.box("white", (0.42, 3.4, 0.1), (x0 + 0.45 + 0.49 * i, 1.75, z), bevel=0, color=GREY)
        m.box("steel_dark", (6, 0.2, 0.2), (x0 + 3, 1.2, z - 0.05), bevel=0)
        m.collide((6, 3.5, 0.2), (x0 + 3, 1.75, z))
    m.text("paint_white", "BONDED CARGO", 1.15, (-2, 5.6, 1.98), ry(180), depth=0.03, track=0.05)
    m.text("paint_white", "ALL GOODS DECLARED", 0.42, (-2, 4.75, 1.98), ry(180), depth=0.02, track=0.08)
    p.own_mesh("fort", m)
    g = Mesh()
    for i in range(12):
        g.box("white", (0.42, 3.4, 0.1), (-2.72 + 0.49 * i, 1.75, 0), bevel=0, color=GREY)
    for y in (0.5, 2.9):
        g.box("yellow", (5.9, 0.2, 0.18), (0, y, 0), bevel=0)
    g.collide((5.9, 3.5, 0.2), (0, 1.75, 0))
    p.moving("door_gate", "door", fold(g), (1, 0.02, 3.1), (-5.6, 0, 0), 4.0, radius=4.0, use_at=(1, 0, 3.1))
    flight(p, -15.2, 31.2, 0)
    flight(p, -15.2, 22.75, 0, 4)


def rooms(p):
    s = room(p, "customs", -14, 4, 12, 4, "mustard", [("+z", *entry(3.4)), ("-z", -4.5, 1.5, 1.0, 2.3, "glass"), ("+x", -1.0, 1.0, 1.0, 2.2, "glass")],
             lining="plaster")
    door(p, "door_customs", -10.6, 6, 0, slide=1, style="room", color=PAINT["mustard"])
    s.put("sk_counter", -1, 0.2, 90).put("sk_shelf_b", -4.6, -1.75).put("pr_locker", -2.6, -1.55).put("sk_jobboard", 1.2, 1.76, 180, 1.0)
    s.put("sk_stool", -2, 0.3)
    s.use("term_customs", "terminal", 0.4, 0.2, 1.4, yaw=90, label="Customs desk").use("term_jobs", "terminal", 1.2, 0.8, 1.3, label="Escort work")
    # lock-up: a corridor and three barred cells
    s = room(p, "cells", 2, 40, 12, 4, "grey", [("-z", *entry(-4.8)), ("+z", 0, 5, 2.2, 2.9, "glass")], floor="concrete", lining="wall_panel_dark", lamp="cool")
    door(p, "door_cells", -2.8, 38, 180, slide=-1, style="room", color=PAINT["grey"])
    m = Mesh()
    for i, x in enumerate((0, 2.65, 5.3)):
        if i < 2:
            m.box("steel_dark", (0.08, 3.1, 1.85), (x + 2.6, 1.55, 40.85), bevel=0)
            m.collide((0.1, 3.1, 1.85), (x + 2.6, 1.55, 40.85))
        for k in range(18):
            q = x + 0.06 + 0.146 * k
            if i == 1 and 5 <= k <= 12:
                continue
            m.rod("steel", (q, 0, 39.9), (q, 3.15, 39.9), 0.018, seg=6)
        for y in (1.1, 2.3):
            m.box("steel_dark", (2.6 if i != 1 else 0.7, 0.07, 0.05), (x + (1.3 if i != 1 else 0.35), y, 39.9), bevel=0)
    m.box("steel_dark", (0.08, 3.1, 1.85), (-0.02, 1.55, 40.85), bevel=0)
    m.collide((0.1, 3.1, 1.85), (-0.02, 1.55, 40.85)).collide((3.36, 3.1, 0.1), (1.7, 1.55, 39.9)).collide((3.2, 3.1, 0.1), (6.2, 1.55, 39.9))
    p.own_mesh("cell_bars", m)
    for x in (-0.7, 1.95, 4.6):
        s.put("sk_bunk", x, 1.75, 180)
    s.put("pr_locker", -5.2, 1.5, 180).put("sk_table", -3.2, 1.2).put("sk_stool", -3.2, 0.5)
    s.use("bed_1", "bed", 1.95, 0.4, 1.3, label="Cell bunk")
    # searchlight cabin
    s = room(p, "cabin", 17, 4, 6, 4, "cream", [("-x", *entry(-1.0)), ("-z", -2.6, 2.6, 0.9, 2.7, "glass"), ("+z", -2.6, 2.6, 0.9, 2.7, "glass"),
                                                 ("+x", -1.6, 1.6, 0.9, 2.7, "glass")], y=12)
    door(p, "door_cabin", 14, 3, -90, 12, slide=1, style="room", color=PAINT["cream"])
    s.put("pr_terminal", 1.9, 0.6, -90).put("sk_stool", 1.0, 0.6)
    s.use("term_watch", "terminal", 1.0, -0.4, 1.4, yaw=-90, label="Watch log")


def lookout(p):
    m = Mesh()
    deck(m, 12.95, 14, 2.1, 5.9, 12, edge=GREY)
    rails(m, (13, 12, 3.9), (13, 12, 5.85), (13.95, 12, 5.85))
    rails(m, (13, 12, 2.15), (13.95, 12, 2.15))
    legs(m, [], 1)
    for x in (14.2, 19.7):
        for z in (2.3, 5.7):
            m.box("white", (0.24, 4, 0.24), (x, 9.9, z), bevel=0, color=FRAME)
            m.collide((0.3, 4, 0.3), (x, 9.9, z))
    for x, z, yaw in ((18.6, 3.2, 205), (15.6, 4.8, -20)):  # searchlights on the roof
        r = ry(yaw)
        m.cyl("steel_dark", 0.15, 0.8, (x, 15.6, z), seg=12)
        m.lathe("steel_dark", [(0, 0), (0.45, 0.1), (0.7, 0.9), (0.72, 0.9), (0.62, 0.8), (0, 0.75)], np.array([x, 16.7, z]) - r @ np.array([0, 0, 0.4]),
                r @ np.array([[1, 0, 0], [0, 0.2, 0.98], [0, -0.98, 0.2]]).T @ np.eye(3), seg=24)
        m.sphere("lamp_cool", 0.5, np.array([x, 16.72, z]) + r @ np.array([0, 0, 0.24]), seg=16, squash=0.4)
    p.own_mesh("lookout", m)
    flight(p, 7.7, 3.05, -90, 8)


def yard(p):
    """Rows of held cargo, an inspection bench and a pallet scale."""
    rows = [("plain", "green", -4, 0, 28, 0), ("plain", "brown", 8, 0, 28.2, 2), ("plain", "navy", 7.4, 4, 28, -3), ("plain", "red", 9, 0, 20, 90),
            ("plain", "cream", -6, 0, 20.5, 0), ("plain", "mustard", -6.4, 4, 24.2, 0), ("plain", "grey", -6, 0, 24.6, 0)]
    boxes(p, rows)
    g = np.random.default_rng(5)
    for i in range(22):
        x, z = [(12.4, 9), (12.6, 13), (-10.5, 9.5), (3.5, 34)][i % 4]
        a = i // 4
        p.put("pr_crate_" + ["green", "orange", "white", "teal"][g.integers(4)], (x + 1.35 * (a % 2), 1.25 * (a // 4), z + 1.4 * ((a // 2) % 2)), 4 * g.normal())
    m = Mesh()
    m.box("steel_dark", (3, 0.12, 3), (2, 0.06, 13), bevel=0.02)
    m.box("yellow", (3.2, 0.06, 3.2), (2, 0.03, 13), bevel=0)
    m.collide((3.2, 0.12, 3.2), (2, 0.06, 13))
    # inspection shed: a roof on posts
    for x in (-5, 1.6):
        for z in (32.6, 36.6):
            m.box("white", (0.16, 3.2, 0.16), (x, 1.6, z), bevel=0, color=FRAME)
            m.collide((0.26, 3.2, 0.26), (x, 1.6, z))
    m.box("white", (7.2, 0.12, 4.8), (-1.7, 3.35, 34.6), rz(3), bevel=0, color=PAINT["mustard"])
    m.box("lamp_cool", (2, 0.04, 0.2), (-1.7, 3.24, 34.6), rz(3), bevel=0)
    shop_sign(b := Mesh(), "CLAIMS AND SALES", 4.4, 0.6, "#36475F")
    m.merge(b, (-1.7, 2.7, 32.5), ry(180))
    p.own_mesh("yard", m)
    p.put("sk_counter", (-2.6, 0, 35.4), 180).put("sk_shelf_c", (0.2, 0, 36.7), 180).put("pr_terminal", (4.6, 0, 13.4), -60)
    p.point("term_shop", "terminal", (-2.6, 0, 34.1), 1.5, 180, "Seized goods")
    p.point("term_scale", "terminal", (3.9, 0, 12.9), 1.5, -60, "Pallet scale")
    p.light((-1.7, 2.9, 34.6), "#EEF1F5", 2.5, 8, far=50)
    for x, z, yaw in ((-13.4, 35.6, 135), (15.2, 7, -45), (15.2, 37, -135)):
        p.put("sk_floodlight", (x, 0, z), yaw)
        aim = ry(yaw) @ np.array([0, -0.7, 1.0])
        p.light((x, 6.8, z), "#EEF1F5", 6, 26, spot=50, aim=aim / np.linalg.norm(aim), far=160)


def build():
    p = Place("stack_pound", [KIT, STATION])
    footing(p, ORU, -25, 25, -47, 45, seed=7)
    s = pad(p, 0, -23, "BOND", fuel=(-1, 0.2))
    s.spawn("arrive_n", 1, 22.6, 180)
    walls(p)
    rooms(p)
    lookout(p)
    yard(p)
    p.view("hero", (-44, 26, -34), (0, 4, 18), 58)
    p.view("gate", (6, 1.7, -8), (-3, 4.4, 4), 75)
    p.view("yard", (-16.6, 9.7, 9), (4, 1, 26), 80)
    p.view("cells", (-3.2, 1.7, 38.9), (4, 1.2, 40.6), 85)
    p.view("wall", (-18, 9.7, 38), (10, 9, 6), 80)
    return finish(p)
