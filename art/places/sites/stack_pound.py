"""The Pound: a customs fort made of the cargo it holds, on the plains of Oru.

Four walls of sealed boxes, three long and two high, turn round a yard. Guards walk the top; the searchlight cabin sits on the corner.
"""
import math

import numpy as np

from ..kit.mesh import rx, ry, rz
from ..kit.place import Place
from ..kits import props_stackhouse as Q
from ..kits.props_stackhouse import Mesh
from ..kits.stackhouse import FRAME, KIT, PAINT, fold, shop_sign
from ..kits.screens import KIT as SCREENS
from ..kits.station import KIT as STATION
from ..stackhouse import dressing as D
from ..stackhouse.ground import ORU, boxes, deck, door, entry, finish, flight, footing, legs, pad, rails, room

WHERE = {"body": ORU, "lat": -2.930, "lon": 26.172, "heading": 180, "elevation": 635.7, "radius": 54}
GREY = "#5E6468"


def leaf(m, at, frame="steel_dark"):
    """Gate leaf 5.9 x 3.4 m: a box frame, upright planks with a finger's gap, a mid rail and two braces on both faces."""
    o = np.array(at, float)
    for i in range(12):
        m.box("white", (0.468, 3.2, 0.03), o + [-2.66 + 0.484 * i, 1.75, 0], bevel=0.003, color=np.asarray(Q._rgb(GREY)) * (0.9 + 0.05 * (i * 5 % 4)))
    for s in (-1, 1):
        for y in (0.12, 1.75, 3.38):
            m.box(frame, (5.9, 0.14, 0.05), o + [0, y, s * 0.04], bevel=0.006)
        for x in (-2.88, 0, 2.88):
            m.box(frame, (0.14, 3.4, 0.05), o + [x, 1.75, s * 0.041], bevel=0.006)
        for x in (-1, 1):
            m.beam(frame, o + [x * 2.8, 0.2, s * 0.035], o + [x * 0.08, 1.7, s * 0.035], 0.1, 0.03)
        for x in (-2.88, 0, 2.88):
            for y in (0.12, 1.75, 3.38):
                m.cyl("steel_satin", 0.018, 0.012, o + [x, y, s * 0.066], rx(90 * s), seg=6)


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
    for x in (-7.79, 3.79):
        m.box("yellow", (0.4, 4, 4.1), (x, 2, 4), bevel=0.02)
        m.collide((0.4, 4, 4.1), (x, 2, 4))
        for i in range(6):
            m.box("black", (0.42, 0.3, 4.12), (x, 0.4 + 0.64 * i, 4), bevel=0)
    m.box("steel_dark", (12, 0.4, 0.5), (-2, 3.75, 2.6), bevel=0)
    m.box("black", (0.02, 3.6, 0.34), (3.585, 1.8, 3.1), bevel=0)  # slot the gate shuts into
    leaf(m, (-5.02, 0, 2.75))  # the dead leaf, welded to its post
    for y in (0.5, 1.75, 2.9):
        m.box("steel_dark", (0.3, 0.16, 0.03), (-7.45, y, 2.66), bevel=0)
    m.collide((6, 3.5, 0.2), (-5, 1.75, 2.75))
    m.box("steel_dark", (11.6, 0.02, 0.16), (-2, 0.01, 3.1), bevel=0)  # rail in the ground, guides overhead
    m.box("steel_satin", (11.6, 0.03, 0.03), (-2, 0.03, 3.1), bevel=0)
    m.box("steel_dark", (11.6, 0.2, 0.03), (-2, 3.55, 3.24), bevel=0).box("steel_dark", (11.6, 0.03, 0.62), (-2, 3.66, 2.95), bevel=0)
    m.text("paint_white", "BONDED CARGO", 1.15, (-2, 5.6, 2.028), ry(180), depth=0.03, track=0.05)
    m.text("paint_white", "ALL GOODS DECLARED", 0.42, (-2, 4.75, 2.028), ry(180), depth=0.02, track=0.08)
    p.own_mesh("fort", m)
    g = Mesh()
    leaf(g, (0, 0.06, 0), "yellow")
    for x in (-2.3, 2.3):
        g.lathe("steel_satin", [(0, -0.05), (0.09, -0.05), (0.09, -0.03), (0.075, -0.015), (0.075, 0.015), (0.09, 0.03), (0.09, 0.05), (0, 0.05)], (x, 0.10, 0), rx(90), seg=26)
        g.box("steel_dark", (0.26, 0.14, 0.02), (x, 0.17, 0.075), bevel=0.004).box("steel_dark", (0.26, 0.14, 0.02), (x, 0.17, -0.075), bevel=0.004)
    for s in (-1, 1):
        Q.handle(g, (2.6, 1.15, s * 0.06), 0.4, (ry(180) if s < 0 else np.eye(3)) @ rz(90), out=0.07, r=0.014)
        g.box("steel_dark", (0.34, 0.24, 0.05), (2.62, 1.6, s * 0.075), bevel=0.008)
        g.cyl("steel_clean", 0.03, 0.012, (2.62, 1.6, s * 0.1), rx(90 * s), seg=20)
    g.collide((5.9, 3.5, 0.2), (0, 1.75, 0))
    p.moving("door_gate", "door", fold(g), (1, 0.02, 3.1), (-5.6, 0, 0), 4.0, radius=4.0, use_at=(1, 0, 3.1))
    for x, y, z in ((1, 3.33, 2.44), (-4.5, 3.33, 2.44), (-2, 3.78, 4.8)):  # the gate by night
        p.put("sk_tube_lamp", (x, y, z), solid=False)
    p.light((-1.5, 3.1, 1.5), "#FFD3A0", 3.2, 9, far=80)
    p.light((-1.5, 3.3, 5.0), "#FFD3A0", 2.6, 8, far=60)
    flight(p, -15.2, 31.2, 0)
    flight(p, -15.2, 22.75, 0, 4)


def rooms(p):
    s = room(p, "customs", -14, 4, 12, 4, "mustard", [("+z", *entry(3.4)), ("-z", -4.5, 1.5, 1.0, 2.3, "glass"), ],
             lining="white_panel")
    door(p, "door_customs", -10.6, 6, 0, slide=1, style="room", color=PAINT["mustard"])
    s.put("sk_counter", -1, 0.2, 90).put("sk_shelf_b", -4.6, -1.8).put("pr_locker", 2.6, -1.51).put("sk_jobboard", 1.2, 1.8, 180, 1.0)
    s.put("sk_stool", -2, 0.3)
    s.use("term_customs", "terminal", 0.4, 0.2, 1.4, yaw=90, label="Customs desk").use("term_jobs", "terminal", 1.2, 0.8, 1.3, label="Escort work")
    # lock-up: a corridor and three barred cells
    s = room(p, "cells", 2, 40, 12, 4, "grey", [("-z", *entry(-4.8)), ("+z", 0, 5, 2.2, 2.9, "glass")], floor="concrete", lining="wall_panel_dark", lamp="cool")
    door(p, "door_cells", -2.8, 38, 180, slide=-1, style="room", color=PAINT["grey"])
    m = Mesh()
    def panel(x):  # steel wall between cells: a sheet in a frame
        m.box("wall_panel_dark", (0.04, 3.1, 1.85), (x, 1.55, 40.85), bevel=0)
        for z in (39.95, 41.76):
            m.box("steel_dark", (0.09, 3.16, 0.07), (x, 1.58, z), bevel=0.004)
        for y in (0.05, 1.5, 3.12):
            m.box("steel_dark", (0.08, 0.08, 1.8), (x, y, 40.85), bevel=0)
        m.collide((0.1, 3.1, 1.85), (x, 1.55, 40.85))

    def door_(x0, turn):  # barred door 1.06 wide, hung at x0
        d = Mesh()
        for k in range(8):
            d.rod("steel", (0.06 + 0.134 * k, 0.05, 0), (0.06 + 0.134 * k, 2.2, 0), 0.016, seg=12)
        for y in (0.05, 1.1, 2.2):
            d.box("steel_dark", (1.06, 0.07, 0.045), (0.53, y, 0), bevel=0.004)
        for x in (0.02, 1.04):
            d.box("steel_dark", (0.045, 2.22, 0.045), (x, 1.125, 0), bevel=0.004)
        d.box("steel_satin", (0.18, 0.26, 0.07), (0.94, 1.1, 0), bevel=0.008)
        for s in (-1, 1):
            d.cyl("steel_clean", 0.018, 0.008, (0.96, 1.05, s * 0.035), rx(90 * s), seg=18)
            Q.handle(d, (0.89, 1.12, s * 0.036), 0.15, (ry(180) if s < 0 else np.eye(3)) @ rz(90), out=0.035, r=0.007)
        for y in (0.3, 1.9):
            d.rod("steel_satin", (0, y - 0.06, 0), (0, y + 0.06, 0), 0.026, seg=16, caps=True)
        m.merge(d, (x0, 0, 39.9), ry(turn))

    for x in (-0.02, 2.6, 5.25):
        panel(x)
    for i, x in enumerate((0, 2.65, 5.3)):
        for k in range(18):
            q = x + 0.06 + 0.146 * k
            if 5 <= k <= 12:  # over the door
                m.rod("steel", (q, 2.3, 39.9), (q, 3.17, 39.9), 0.016, seg=12)
            elif q < 7.78:
                m.rod("steel", (q, 0, 39.9), (q, 3.17, 39.9), 0.016, seg=12)
        for y in (1.1, 2.3, 3.145):
            for a, b in (((x + 0.02, x + 2.56),) if y > 2 else ((x + 0.02, x + 0.72), (x + 1.88, x + 2.48))):
                m.box("steel_dark", (b - a, 0.07, 0.05), ((a + b) / 2, y, 39.9), bevel=0.004)
        for q in (x + 0.70, x + 1.88):
            m.box("steel_dark", (0.06, 2.3, 0.07), (q, 1.15, 39.9), bevel=0.004)
        door_(x + (1.90 if i == 1 else 0.76), 7 if i == 1 else 0)  # the middle cell stands open, its door back against the bars
        m.box("black", (0.26, 0.26, 0.012), (x + 1.29, 2.62, 39.875), bevel=0.003)
        m.text("paint_white", str(i + 1), 0.17, (x + 1.29, 2.545, 39.868), ry(180), depth=0.001)
    m.collide((2.62, 3.1, 0.1), (1.31, 1.55, 39.9)).collide((0.75, 3.1, 0.1), (3.0, 1.55, 39.9)).collide((3.3, 3.1, 0.12), (6.17, 1.55, 39.88))
    p.own_mesh("cell_bars", m)
    k = Mesh()

    def guard(w):  # the long wall the cells look at; x runs along it from the middle of the room
        D.extinguisher(w, -2.3)
        D.pinboard(w, -1.2, 1.6, 1.15, 0.72, ["night", "moving", "med", "key", "per"])
        w.text("black", "STAY BEHIND THE LINE", 0.17, (1.35, 1.95, 0), depth=0.003)
        D.clock(w, 1.35, 2.45, hour=2.6)
        D.first_aid(w, 3.3, 1.5)
        u = D.hooks(w, 4.9, 1.2, n=3)
        D.coat(w, u[0], "#33496A", long=0.9, seed=71)
        D.cap(w, u[1])
        D.satchel(w, u[2])
    D.wall(k, 2, 38.205, 0, guard)
    D.wall(k, -1.2, 41.795, 180, lambda w: (D.picture(w, 0.25, 1.75, 0.6, 0.42, 1, "steel_dark"), D.pinboard(w, -0.55, 1.75, 0.6, 0.5, ["cook", "poker"])))
    k.box("yellow", (8.7, 0.006, 0.07), (3.4, 0.003, 39.55), bevel=0)
    for x, n in ((2.578, 23), (5.228, 41)):  # somebody in the next cell has counted the days on the steel
        for i in range(n):
            a, b = divmod(i, 5)
            at = (x, 1.85 - 0.14 * (a // 5) + 0.005 * ((i * 4 % 9) - 4), 41.45 - 0.16 * (a % 5) - 0.024 * (b if b < 4 else 1.5))
            lean, h = ((i * 7 % 11 - 5) * 1.5, 0.045 + 0.006 * (i * 3 % 4)) if b < 4 else (50, 0.065)  # scratched by hand, thin at the ends
            k.prism("steel_clean", [(-h, 0), (-h * 0.3, 0.003), (h * 0.5, 0.0024), (h, 0), (h * 0.2, -0.0022), (-h * 0.5, -0.003)], 0.002, at, rx(lean) @ np.array([[0, -1, 0], [1, 0, 0], [0, 0, 1]], float), color=0.9)
    p.own_mesh("cell_things", k, far=45, indoors=True)
    for x in (-0.7, 1.95, 4.6):
        s.put("sk_bunk", x, 1.8, 180)
    s.put("pr_locker", -5.2, 1.535, 180).put("sk_table", -3.2, 1.2).put("sk_stool", -3.2, 0.5)
    s.use("bed_1", "bed", 1.95, 0.4, 1.3, label="Cell bunk")
    # searchlight cabin
    s = room(p, "cabin", 17, 4, 6, 4, "cream", [("-x", *entry(-1.0)), ("-z", -2.6, 2.6, 0.9, 2.7, "glass"), ("+z", -2.6, 2.6, 0.9, 2.7, "glass"),
                                                 ("+x", -1.6, 1.6, 0.9, 2.7, "glass")], y=12)
    door(p, "door_cabin", 14, 3, -90, 12, slide=1, style="room", color=PAINT["cream"])
    s.put("pr_terminal_watch_log", 1.9, 0.6, -90).put("sk_stool", 1.0, 0.6)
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
        Q.searchlight(m, (x, 15.6, z), yaw, dip=9)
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
    for s in (-1, 1):  # chequer plate in a yellow kerb, a ramp up either side
        m.box("yellow", (3.2, 0.12, 0.08), (2, 0.06, 13 + s * 1.56), bevel=0.006)
        m.prism("steel_dark", [(1.52, 0.0), (1.98, 0.0), (1.98, 0.015), (1.56, 0.118), (1.52, 0.118)] if s > 0 else [(-1.52, 0.118), (-1.56, 0.118), (-1.98, 0.015), (-1.98, 0.0), (-1.52, 0.0)], 3.0, (2, 0, 11.5), np.array([[1, 0, 0], [0, 0, 1], [0, 1, 0]], float))
        m.box("steel_dark", (1.49, 0.04, 3.02), (2 + s * 0.75, 0.1, 13), bevel=0.004)
        for t in (-1, 1):
            m.cyl("steel_satin", 0.04, 0.008, (2 + s * 1.38, 0.12, 13 + t * 1.38), seg=20)
    for i in range(14):
        for j in range(14):
            m.box("steel_satin", (0.12, 0.004, 0.02), (0.62 + 0.212 * i, 0.121, 11.62 + 0.212 * j), ry(45 if (i + j) % 2 else -45), bevel=0)
    m.tube("rubber", [(3.5, 0.03, 13.3), (4.1, 0.02, 13.45), (4.6, 0.02, 13.4)], 0.02, 10)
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
    p.put("sk_counter", (-2.6, 0, 35.4), 180).put("sk_shelf_c", (0.2, 0, 36.7), 180).put("pr_terminal_scale", (4.6, 0, 13.4), -60)
    p.point("term_shop", "terminal", (-2.6, 0, 34.1), 1.5, 180, "Seized goods")
    p.point("term_scale", "terminal", (3.9, 0, 12.9), 1.5, -60, "Pallet scale")
    p.light((-1.7, 2.9, 34.6), "#EEF1F5", 2.5, 8, far=50)
    for x, z, yaw in ((-13.4, 35.6, 135), (15.2, 7, -45), (15.2, 37, -135)):
        p.put("sk_floodlight", (x, 0, z), yaw)
        aim = ry(yaw) @ np.array([0, -0.7, 1.0])
        p.light((x, 6.8, z), "#EEF1F5", 6, 26, spot=50, aim=aim / np.linalg.norm(aim), far=160)


def build():
    p = Place("stack_pound", [KIT, STATION, SCREENS])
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
