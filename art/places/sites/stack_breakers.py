"""Breakers: a yard on Hale where worn-out boxes are cut up, near Corrin Yards.

A travelling gantry runs the length of the yard over rows of dented boxes. The office stands on stilts so the boss can see it all.
"""
import math

import numpy as np

from ..kit.mesh import Mesh, rx, ry, rz
from ..kit.place import Place
from ..kits.stackhouse import FRAME, KIT, PAINT, box12, corr, shop_sign
from ..kits.station import KIT as STATION
from ..stackhouse.ground import HALE, deck, door, entry, finish, flight, footing, legs, lock, pad, rails, room

WHERE = {"body": HALE, "lat": 36.786, "lon": 18.160, "heading": 90, "elevation": 73.0, "radius": 59}
CRANE = 18  # z of the gantry


def gantry(p):
    m = Mesh()
    for x in (-24, 24):
        m.box("steel", (0.12, 0.14, 40), (x, 0.07, 18), bevel=0)
        for i in range(27):
            m.box("timber_dark", (1.4, 0.05, 0.25), (x, 0.025, -1.5 + 1.5 * i), bevel=0)
        for s in (-1, 1):
            m.beam("yellow", (x, 1.0, CRANE + s * 3.4), (x * 0.985, 13, CRANE + s * 1.4), 0.5)
            m.cyl("steel_dark", 0.45, 0.24, (x - 0.12, 0.55, CRANE + s * 3.4), rz(-90), seg=18)
            m.collide((0.9, 3, 1.4), (x, 1.5, CRANE + s * 3.3))
        m.box("yellow", (0.7, 0.7, 8), (x, 1.1, CRANE), bevel=0.03)
        m.collide((0.8, 1.5, 8), (x, 0.75, CRANE))
        m.beam("yellow", (x, 5, CRANE - 2.8), (x, 5, CRANE + 2.8), 0.25)
        for i in range(4):
            m.box("black", (0.72, 0.72, 0.5), (x, 1.1, CRANE - 3.2 + 2.1 * i), bevel=0.03)
    for s in (-1, 1):
        m.box("yellow", (50, 1.5, 0.5), (0, 13.6, CRANE + s * 1.3), bevel=0.02)
        for i in range(24):
            m.box("steel_dark", (0.06, 1.3, 0.54), (-23 + 2 * i, 13.6, CRANE + s * 1.3), bevel=0)
    m.box("paint_white", (14, 1.1, 0.02), (0, 13.6, CRANE - 1.57), bevel=0)
    m.text("black", "BREAKERS", 0.8, (0, 13.2, CRANE - 1.585), ry(180), depth=0.01, track=0.2)
    x = -7
    m.box("steel_dark", (3, 1.0, 3.4), (x, 14.8, CRANE), bevel=0.03)
    m.cyl("orange", 0.45, 2.0, (x - 1, 15.6, CRANE), rz(-90), seg=18)
    m.box("white", (1.8, 1.9, 1.6), (x + 3, 12.0, CRANE + 2.7), bevel=0.05, color=PAINT["cream"])
    m.box("glass_dark", (1.6, 1.0, 0.04), (x + 3, 12.2, CRANE + 1.89), bevel=0)
    for sx in (-4, 4):
        for sz in (-1.2, 1.2):
            m.rod("steel_dark", (x + sx * 0.2, 14.4, CRANE + sz * 0.3), (x + sx, 10.4, CRANE + sz), 0.03)
    m.box("yellow", (9, 0.25, 0.25), (x, 10.4, CRANE), bevel=0)
    b = Mesh()  # half a box in the air
    box12(b, "plain", 5)
    m.merge(b, (x, 6.7, CRANE), ry(4) @ rz(3), tint=PAINT["red"])
    p.own_mesh("gantry", m)


def wreck(m, at, yaw, tilt, colour, seed, cut=12.0):
    """A stripped box: bent sheet, bare frame at one end, open front."""
    g = np.random.default_rng(seed)
    c = PAINT[colour]
    r = ry(yaw) @ rz(tilt)
    b = Mesh()
    L = cut
    for y in (0.1, 3.4):
        for z in (-1.9, 1.9):
            b.box("white", (L, 0.18, 0.16), (0, y, z), bevel=0, color=np.array([0.35, 0.18, 0.11]))
        for x in (-L / 2, L / 2):
            b.box("white", (0.16, 0.18, 3.8), (x, y, 0), bevel=0, color=np.array([0.35, 0.18, 0.11]))
    for x in (-L / 2, L / 2):
        for z in (-1.9, 1.9):
            b.box("white", (0.18, 3.4, 0.18), (x, 1.75, z), bevel=0, color=np.array([0.3, 0.16, 0.1]))
    k = L * (0.45 + 0.35 * g.random())
    corr(b, k, 3.2, (-L / 2 + k / 2, 0.15, 1.92), color=c, both=True)
    corr(b, L * 0.9, 3.2, (0, 0.15, -1.92), ry(180), c, both=True)
    corr(b, 3.7, 3.2, (-L / 2, 0.15, 0), ry(-90), c, both=True)
    b.box("white", (L * 0.7, 0.05, 3.7), (-L * 0.13, 3.46, 0), rz(1.5), bevel=0, color=np.asarray([0.32, 0.2, 0.14]))
    b.box("timber_dark", (L - 0.2, 0.06, 3.6), (0, 0.2, 0), bevel=0)
    for i in range(5):  # torn edge
        b.box("white", (0.5 + 0.5 * g.random(), 0.3 + 0.5 * g.random(), 0.03), (-L / 2 + k + 0.2, 0.5 + 0.6 * i, 1.95 + 0.1 * g.random()),
              rz(50 * g.random() - 25) @ ry(35 * g.random()), bevel=0, color=c)
    b.shade(lambda v: 0.75 + 0.25 * np.clip(v[:, 1] / 2, 0, 1))
    b.collide((L, 3.6, 4.0), (0, 1.75, 0))
    m.merge(b, at, r)


def rows(p):
    m = Mesh()
    for at, yaw, tilt, c, s, cut in (((-15, 0, 9), 0, 0, "green", 1, 12), ((-15.4, 3.6, 9.2), 3, 0, "brown", 2, 12), ((-13, 0, 15), 4, 0, "navy", 3, 12),
                                     ((14, 0, 30.5), -3, 0, "mustard", 4, 12), ((13.6, 3.6, 30), 2, 0, "cream", 5, 8), ((-16, 0, 31), 88, 0, "red", 6, 12),
                                     ((-10.6, 0, 31), 92, 0, "grey", 7, 12), ((-13.4, 3.6, 31.4), 90, 0, "brick", 8, 12), ((20.6, 0, 6.8), 90, 0, "brown", 9, 6),
                                     ((2.5, 0, 33.4), 0, 0, "navy", 10, 7), ((-20.4, 1.2, 22), 90, 17, "mustard", 11, 9)):
        wreck(m, at, yaw, tilt, c, s, cut)
    g = np.random.default_rng(17)
    for cx, cz, n, w in ((4.5, 21, 60, 3.0), (17, 21.5, 50, 2.5)):  # heaps of cut sheet
        for i in range(n):
            t = i / n
            a, r = 6.28 * g.random(), w * (1 - t) * g.random() ** 0.5
            m.box("white", (0.4 + 1.3 * g.random(), 0.04, 0.3 + 0.8 * g.random()), (cx + r * math.cos(a), 0.1 + 1.7 * t, cz + r * math.sin(a)),
                  ry(360 * g.random()) @ rx(50 * g.random() - 25) @ rz(40 * g.random() - 20), bevel=0, color=list(PAINT.values())[g.integers(8)])
        m.collide((1.7 * w, 1.6, 1.7 * w), (cx, 0.8, cz))
    for i in range(4):  # bales from the press
        for j in range(3 - i % 2):
            m.box("rust", (1.3, 1.1, 1.3), (20.5, 0.56 + 1.12 * j, 12 + 1.45 * i), ry(4 * g.normal()), bevel=0.12, color=0.7 + 0.5 * g.random(), solid=True)
    p.own_mesh("wrecks", m)


def cutting(p):
    """Open cutting bay: a roof on four posts, burning tables and gas bottles."""
    m = Mesh()
    for x in (2, 12):
        for z in (6, 12):
            m.box("white", (0.24, 4.4, 0.24), (x, 2.2, z), bevel=0, color=FRAME)
            m.collide((0.3, 4.4, 0.3), (x, 2.2, z))
    m.box("white", (11, 0.14, 7), (7, 4.5, 9), rx(4), bevel=0, color=PAINT["navy"])
    for x in (4.6, 9.4):
        m.box("steel_dark", (2.8, 0.12, 1.5), (x, 0.9, 9), bevel=0)
        for i in range(9):
            m.box("rust", (0.03, 0.16, 1.4), (x - 1.2 + 0.3 * i, 1.0, 9), bevel=0)
        for sx in (-1.2, 1.2):
            m.box("steel_dark", (0.1, 0.85, 1.3), (x + sx, 0.43, 9), bevel=0)
        m.collide((2.8, 1.05, 1.5), (x, 0.52, 9))
        corr(m, 2.2, 1.2, (x, 1.12, 9.5), rx(-90), PAINT["red" if x < 6 else "cream"], both=True)
        m.box("glow_hot", (1.4, 0.012, 0.03), (x, 1.135, 9.0), bevel=0)
    for i in range(5):
        for s, c in ((0, "teal"), (0.32, "red")):
            m.lathe(c, [(0, 0), (0.13, 0), (0.14, 0.03), (0.14, 1.2), (0.05, 1.38), (0.05, 1.45), (0, 1.45)], (2.6 + 0.34 * i, 0, 11.6 + s), seg=12)
    m.collide((1.8, 1.4, 0.7), (3.3, 0.7, 11.75))
    # cutting arm with a bright tip
    m.tube("orange", [(11, 0, 11), (11, 3.2, 11), (10.2, 3.4, 9.8), (9.5, 1.5, 9.05)], 0.1, 10)
    m.sphere("lamp_cool", 0.07, (9.5, 1.2, 9.03), seg=8, rings=5)
    m.collide((0.4, 3.4, 0.4), (11, 1.7, 11))
    p.own_mesh("cutting_bay", Mesh().merge(m, (4, 0, 0)))
    p.light((13.5, 1.7, 9), "#BFD4FF", 5, 6, far=70)
    p.light((9, 3.9, 9), "#FFE0BC", 2.6, 8, far=70)
    p.put("pr_workbench", (11, 0, 11.7), 180).put("pr_tool_cart_yellow", (6.8, 0, 7.4), 80)
    p.point("term_repair", "terminal", (11, 0, 10.6), 1.5, 180, "Cutting bench")


def scale(p):
    m = Mesh()
    m.box("steel_dark", (5, 0.14, 9), (-4, 0.07, 3.6), bevel=0.02)
    m.box("yellow", (5.3, 0.07, 9.3), (-4, 0.035, 3.6), bevel=0)
    m.collide((5.3, 0.14, 9.3), (-4, 0.07, 3.6))
    m.box("steel_dark", (0.15, 3.4, 0.15), (-0.6, 1.7, 7.6), bevel=0)
    m.box("black", (1.6, 0.7, 0.16), (-0.6, 3.5, 7.6), bevel=0.02)
    m.text("lamp_amber", "11.84 t", 0.34, (-0.6, 3.33, 7.51), ry(180), depth=0.01)
    m.collide((0.3, 3, 0.3), (-0.6, 1.5, 7.6))
    p.own_mesh("scale", m)
    p.put("pr_terminal", (-0.6, 0, 5.4), -90)
    p.point("term_scale", "terminal", (-1.6, 0, 5.4), 1.4, 90, "Weighbridge")


def office(p):
    """Two boxes on stilts, with a lock on the stair side."""
    y = 4.0
    s = room(p, "office", 15, 1, 12, 4, "cream", [("+z", -5, 5, 0.9, 2.5, "glass"), ("-x", *entry(-0.85, 1.8, 2.4)), ("-z", -4, 0, 1.1, 2.2, "glass"),
                                                    ("+x", *entry(0))], y=y)
    lock(p, "lock", 7, 1, -90, y=y)
    s.put("sk_counter", -1.2, -1.2).put("sk_boxmap", 2.9, -1.78, 0, 0.95).put("sk_table", 4.2, 0.9).put("sk_stool", 3.5, 0.9)
    s.use("term_shop", "terminal", -1.2, -0.1, 1.4, label="Scrap and parts").use("term_jobs", "terminal", 2.9, -0.8, 1.4, label="Pick-up list")
    q = room(p, "bunk", 23, 1, 4, 4, "green", [("-x", *entry(0)), ("+z", -1.2, 1.2, 1.0, 2.2, "glass")], y=y, lining="timber_pale")
    door(p, "door_bunk", 21, 1, -90, y, slide=1, style="room", color=PAINT["green"])
    q.put("sk_bunk", 0.6, -1.75).put("sk_kitchenette", 1.75, 0.9, -90)
    q.use("bed_1", "bed", 0.6, -0.5, 1.3, label="Bunk")
    m = Mesh()
    deck(m, 1.6, 5, -1, 3, y)
    rails(m, (1.65, y, -0.95), (1.65, y, 2.95), (3.0, y, 2.95))
    rails(m, (1.65, y, -0.95), (4.95, y, -0.95))
    rails(m, (4.7, y, 2.95), (4.95, y, 2.95))
    legs(m, [(1.8, -0.8), (1.8, 2.8), (5.2, -0.8), (5.2, 2.8), (9.2, -0.8), (9.2, 2.8), (15, -0.8), (15, 2.8), (20.8, -0.8), (20.8, 2.8), (24.8, -0.8), (24.8, 2.8)], y - 0.24)
    for x0, x1 in ((9.2, 15), (15, 20.8)):
        for z in (-0.8, 2.8):
            m.rod("steel_dark", (x0, 0.2, z), (x1, y - 0.3, z), 0.04)
    shop_sign(b := Mesh(), "SCRAP BOUGHT   PARTS SOLD", 8, 0.7, "#8E3B2C")
    m.merge(b, (15, y + 2.75, -1.06), ry(180))
    p.own_mesh("stilts", m)
    flight(p, 3.85, 8.2, 0)


def build():
    p = Place("stack_breakers", [KIT, STATION])
    footing(p, HALE, -28, 28, -51, 39, seed=13)
    s = pad(p, 0, -27, "SCRAP", fuel=(-1, 0.3))
    s.spawn("arrive_n", 0, 24.5, 180)
    gantry(p)
    rows(p)
    cutting(p)
    scale(p)
    office(p)
    for i, (x, z) in enumerate(((-24.5, 0.6), (24.5, 36), (-3, 36.5))):
        yaw = (45, 215, 180)[i]
        p.put("sk_floodlight", (x, 0, z), yaw)
        aim = ry(yaw) @ np.array([0, -0.6, 1.0])
        p.light((x, 6.8, z), "#FFE7C8", 7, 30, spot=52, aim=aim / np.linalg.norm(aim), far=200)
    for x, z in ((-14, CRANE + 1), (13, CRANE + 1)):  # lamps under the gantry
        p.put("sk_tube_lamp", (x, 12.8, z), 0)
        p.light((x, 12.6, z), "#FFE7C8", 9, 26, spot=62, far=200)
    p.view("hero", (-44, 24, -20), (2, 4, 16), 58)
    p.view("yard", (-6, 1.7, 1), (4, 6, 22), 82)
    p.view("cutting", (5, 1.7, 13.6), (13, 1.3, 8), 80)
    p.view("office", (10.0, 5.7, 1.6), (18, 5.0, 0.4), 85)
    p.view("over", (2.2, 5.7, 2.6), (-9, 3, 20), 85)
    return finish(p)
