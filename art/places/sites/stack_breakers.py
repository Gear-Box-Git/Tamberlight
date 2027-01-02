"""Breakers: a yard on Hale where worn-out boxes are cut up, near Corrin Yards.

A travelling gantry runs the length of the yard over rows of dented boxes. The office stands on stilts so the boss can see it all.
"""
import math

import numpy as np

from ..kit.mesh import rx, ry, rz
from ..kit.place import Place
from ..kit.waymarks import waymarks
from ..kits import props_stackhouse as Q
from ..kits.props_stackhouse import Mesh
from ..kits.stackhouse import FRAME, KIT, PAINT, box12, corr, shop_sign
from ..kits.screens import KIT as SCREENS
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
            for t in (-0.55, 0.55):  # two flanged wheels in a rocking frame under each leg
                o = np.array([x, 0.42, CRANE + s * 3.1 + t])
                m.lathe("steel_satin", [(0, -0.1), (0.2, -0.1), (0.24, -0.07), (0.28, -0.075), (0.33, -0.07), (0.33, -0.04), (0.28, -0.035), (0.28, 0.035), (0.33, 0.04), (0.33, 0.07), (0.28, 0.075), (0.24, 0.07), (0.2, 0.1), (0, 0.1)], o, rz(-90), seg=36)
                m.rod("steel_dark", o - [0.24, 0, 0], o + [0.24, 0, 0], 0.06, seg=18, caps=True)
            for e in (-1, 1):
                m.prism("yellow", [(-0.85, 0.36), (0.85, 0.36), (0.6, 0.72), (0.2, 0.82), (-0.2, 0.82), (-0.6, 0.72)], 0.04, (x + e * 0.18 - 0.02, 0, CRANE + s * 3.1), Q.UPX)
            m.box("rubber", (0.3, 0.3, 0.16), (x, 0.95, CRANE + s * 4.07), bevel=0.03)
            m.box("steel_dark", (0.34, 0.5, 0.05), (x, 0.6, CRANE + s * 4.02), bevel=0.005)
            m.box("yellow", (0.8, 0.05, 0.9), (x, 1.47, CRANE + s * 3.2), bevel=0.006)
            m.collide((0.9, 3, 1.4), (x, 1.5, CRANE + s * 3.3))
        m.box("yellow", (0.7, 0.7, 8), (x, 1.1, CRANE), bevel=0.03)
        m.collide((0.8, 1.5, 8), (x, 0.75, CRANE))
        m.beam("yellow", (x, 5, CRANE - 2.8), (x, 5, CRANE + 2.8), 0.25)
        i = 1 if x < 0 else -1
        m.box("steel_dark", (0.3, 0.3, 0.5), (x + i * 0.5, 0.95, CRANE + 1.9), bevel=0.01)  # travel motor
        m.rod("white", (x + i * 0.65, 1.0, CRANE + 1.9), (x + i * 1.15, 1.0, CRANE + 1.9), 0.17, seg=28, caps=True, color=PAINT["green"])
        m.collide((0.8, 0.5, 0.5), (x + i * 0.78, 0.98, CRANE + 1.9))
        for e in (-0.2, 0.2):  # ladder up to the bridge
            m.beam("steel_satin", (x + i * 0.45, 1.45, CRANE + e), (x * 0.985 + i * 0.45, 13, CRANE + e), 0.05, 0.03)
        for k in range(37):
            q = k / 37
            m.rod("steel_satin", (x + (x * 0.985 - x) * q + i * 0.45, 1.7 + 0.3 * k, CRANE - 0.2), (x + (x * 0.985 - x) * q + i * 0.45, 1.7 + 0.3 * k, CRANE + 0.2), 0.014, seg=8)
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
    e = -L / 2 + k
    y, tri = 0.18, []
    while y < 3.2:  # torn edge: ragged tongues of sheet, some curled out
        h = min(0.12 + 0.28 * g.random(), 3.3 - y)
        x1, z1 = 0.1 + 0.5 * g.random(), 0.25 * g.random() ** 2
        o, t, q, w = (e - 0.05, y, 1.93), (e - 0.05, y + h, 1.93), (e + x1, y + h * (0.3 + 0.5 * g.random()), 1.93 + z1), (e + x1 * 0.5, y + h * 0.95, 1.94 + z1 * 0.3)
        tri += [(o, q, w), (o, w, t), (q, o, w), (w, o, t)]
        y += h
    Q.facets(b, "white", tri, np.tile(np.asarray(Q._rgb(c)) * 0.85, (len(tri), 1)))
    b.shade(lambda v: 0.75 + 0.25 * np.clip(v[:, 1] / 2, 0, 1))
    # as open as it looks: floor, roof, the sheets that are left and the bare corner post
    b.collide((L, 0.24, 4.0), (0, 0.11, 0)).collide((L * 0.72, 0.16, 4.0), (-L * 0.13, 3.47, 0)).collide((L, 3.4, 0.2), (0, 1.8, -1.92))
    b.collide((0.2, 3.4, 4.0), (-L / 2, 1.8, 0)).collide((k, 3.4, 0.2), (-L / 2 + k / 2, 1.8, 1.92)).collide((0.2, 3.4, 0.2), (L / 2, 1.8, 1.9))
    m.merge(b, at, r)


def rows(p):
    m = Mesh()
    for at, yaw, tilt, c, s, cut in (((-15, 0, 9), 0, 0, "green", 1, 12), ((-15.4, 3.6, 9.2), 3, 0, "brown", 2, 12), ((-13, 0, 15), 4, 0, "navy", 3, 12),
                                     ((14, 0, 30.5), -3, 0, "mustard", 4, 12), ((13.6, 3.6, 30), 2, 0, "cream", 5, 8), ((-16, 0, 31), 88, 0, "red", 6, 12),
                                     ((-10.6, 0, 31), 92, 0, "grey", 7, 12), ((-13.4, 3.6, 31.4), 90, 0, "brick", 8, 12), ((20.6, 0, 6.8), 90, 0, "brown", 9, 6),
                                     ((2.5, 0, 33.4), 0, 0, "navy", 10, 7), ((-20.4, 1.2, 22), 90, 17, "mustard", 11, 9)):
        wreck(m, at, yaw, tilt, c, s, cut)
    g = np.random.default_rng(17)
    pieces = []
    for i in range(10):  # what comes off the tables: ribbed sheet, bent plate, lengths of frame
        k, c = Mesh(), list(PAINT.values())[g.integers(8)]
        if i % 5 < 2:
            corr(k, 0.8 + 0.8 * g.random(), 0.7 + 0.5 * g.random(), (0, 0.02, 0.4), rx(-90), c, both=True)
        elif i % 5 < 4:
            a, b, f = 0.4 + 0.4 * g.random(), 0.5 + 0.4 * g.random(), math.radians(15 + 35 * g.random())
            t = [(-a, 0, -b / 2), (0, 0, -b / 2), (0, 0, b * 0.35), (-a * 0.8, 0, b / 2), (a * math.cos(f), a * math.sin(f), -b * 0.4), (a * 0.7 * math.cos(f), a * 0.7 * math.sin(f), b / 2)]
            for dy, order in ((0.03, ((0, 3, 2), (0, 2, 1), (1, 2, 5), (1, 5, 4))), (0.022, ((0, 2, 3), (0, 1, 2), (1, 5, 2), (1, 4, 5)))):
                Q.facets(k, "white", [[np.add(t[j], (0, dy, 0)) for j in o] for o in order], np.tile(np.asarray(Q._rgb(c)) * (1 if dy > 0.025 else 0.6), (4, 1)))
        else:
            k.box("rust", (1.5, 0.1, 0.012), (0, 0.06, 0.05), bevel=0).box("rust", (1.5, 0.012, 0.1), (0, 0.016, 0), bevel=0)
        pieces.append(k)
    for cx, cz, n, w in ((4.5, 21, 120, 3.0), (17, 21.5, 95, 2.5)):  # heaps of cut sheet, lying on the slope of the ones below
        Q.rubble(m, (cx, -0.02, cz), w * 0.95, 1.4, int(cx), "#6B4A38", 0, "rust")
        for i in range(n):
            a, v = 6.28 * g.random(), g.random() ** 0.6
            y = 1.45 * (1 - (v * 0.98) ** 2)
            slope = math.degrees(math.atan2(2 * 1.45 * v, w))
            q = ry(-math.degrees(a)) @ rz(-slope + 12 * g.normal()) @ rx(12 * g.normal()) @ ry(360 * g.random())
            m.merge(pieces[g.integers(10)], (cx + w * v * math.cos(a), y + 0.06 + 0.12 * g.random(), cz + w * v * math.sin(a)), q)
        m.collide((1.7 * w, 1.0, 1.7 * w), (cx, 0.5, cz)).collide((1.0 * w, 1.6, 1.0 * w), (cx, 0.8, cz))
    for i in range(4):  # bales from the press
        for j in range(3 - i % 2):
            k = Mesh()
            Q.bale(k, seed=10 * i + j)
            m.merge(k, (20.5 + 0.06 * g.normal(), 1.09 * j, 12 + 1.45 * i), ry(90 * g.integers(4) + 3 * g.normal()))
            m.collide((1.3, 1.1, 1.3), (20.5, 0.55 + 1.09 * j, 12 + 1.45 * i))
    p.own_mesh("wrecks", m)


def cutting(p):
    """Open cutting bay: a roof on four posts, burning tables and gas bottles."""
    m = Mesh()
    for x in (2, 12):
        for z in (6, 12):
            m.box("white", (0.24, 4.4, 0.24), (x, 2.2, z), bevel=0, color=FRAME)
            m.collide((0.3, 4.4, 0.3), (x, 2.2, z))
    m.box("white", (11, 0.1, 7), (7, 4.62, 9), rx(4), bevel=0, color=PAINT["navy"])
    for z in (6, 12):  # beams on the posts, purlins across them
        m.box("white", (10.6, 0.22, 0.16), (7, 4.33 - 0.07 * (z - 9), z), bevel=0.008, color=FRAME)
    for i in range(6):
        m.box("steel_dark", (0.1, 0.12, 6.9), (2 + 2 * i, 4.51, 9), rx(4), bevel=0)
    for x in (4.6, 9.4):  # burning tables: a water tray on legs with loose slats standing in it
        for s in (-1, 1):
            m.box("steel_dark", (2.8, 0.22, 0.03), (x, 0.9, 9 + s * 0.735), bevel=0.004)
            m.box("steel_dark", (0.03, 0.22, 1.5), (x + s * 1.385, 0.9, 9), bevel=0.004)
            m.box("yellow", (2.86, 0.04, 0.06), (x, 1.01, 9 + s * 0.745), bevel=0.005)
            for t in (-1, 1):
                m.box("steel_dark", (0.1, 0.8, 0.1), (x + s * 1.28, 0.4, 9 + t * 0.62), bevel=0.006)
                m.box("steel_dark", (0.2, 0.02, 0.2), (x + s * 1.28, 0.01, 9 + t * 0.62), bevel=0.003)
            m.box("steel_dark", (0.05, 0.05, 1.2), (x + s * 1.28, 0.2, 9), bevel=0)
        m.box("steel_dark", (2.76, 0.02, 1.46), (x, 0.8, 9), bevel=0)
        m.box("glass_dark", (2.74, 0.004, 1.44), (x, 0.9, 9), bevel=0)
        for i in range(17):
            m.box("rust", (0.012, 0.2, 1.44), (x - 1.28 + 0.16 * i, 0.94, 9), bevel=0, color=0.7 + 0.04 * (i * 7 % 9))
        m.rod("steel_satin", (x + 1.0, 0.8, 9.5), (x + 1.0, 0.55, 9.5), 0.03, seg=14, caps=True)
        m.box("yellow", (0.12, 0.02, 0.02), (x + 1.0, 0.62, 9.475), bevel=0.004)
        m.collide((2.8, 1.05, 1.5), (x, 0.52, 9))
        m.box("white", (2.2, 0.012, 1.2), (x, 1.046, 9), bevel=0, color=PAINT["red" if x < 6 else "cream"])  # the plate being cut
        for i in range(14):  # drops of slag along the cut
            m.box("rust", (0.012 + 0.01 * (i % 3),) * 3, (x - 0.7 + 0.1 * i, 1.058, 9.0 + 0.004 * (i % 2)), ry(37 * i), bevel=0, color=0.4)
        m.box("black", (1.4 if x < 6 else 0.8, 0.003, 0.02), (x if x < 6 else x - 0.3, 1.0525, 9.0), bevel=0)
    m.box("glow_hot", (0.16, 0.004, 0.012), (9.42, 1.054, 9.0), bevel=0)
    # gas bottles chained in two racks
    for s, c in ((0, "#33604F"), (0.36, "#8E221A")):
        for i in range(5):
            Q.gas_bottle(m, (2.6 + 0.34 * i, 0.05, 11.55 + s), 180, color=c, h=1.42, r=0.13, band="#D8D2C4" if s else None)
    m.box("steel_dark", (1.86, 0.05, 0.86), (3.28, 0.025, 11.73), bevel=0.006)
    for x in (2.38, 4.18):
        for z in (11.36, 12.1):
            m.box("yellow", (0.05, 1.15, 0.05), (x, 0.6, z), bevel=0.005)
        for y in (0.55, 1.13):
            m.box("yellow", (0.05, 0.05, 0.74), (x, y, 11.73), bevel=0.005)
    for z in (11.36, 12.1):
        m.rod("steel_satin", (2.38, 0.8, z), (4.18, 0.8, z), 0.012, seg=8)
        m.box("yellow", (1.8, 0.05, 0.04), (3.28, 0.45, z), bevel=0.005)
    m.collide((1.9, 1.4, 0.86), (3.28, 0.7, 11.73))
    k = Mesh()
    Q.torch_arm(k, tip=(-1.5, 1.055, -2.0))
    m.merge(k, (11, 0, 11))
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
    p.put("pr_terminal_scale", (-0.6, 0, 5.4), -90)
    p.point("term_scale", "terminal", (-1.6, 0, 5.4), 1.4, 90, "Weighbridge")


def office(p):
    """Two boxes on stilts, with a lock on the stair side."""
    y = 4.0
    s = room(p, "office", 15, 1, 12, 4, "cream", [("+z", -5, 5, 0.9, 2.5, "glass"), ("-x", *entry(-0.85, 1.8, 2.4)), ("-z", -4, 0, 1.1, 2.2, "glass"),
                                                    ("+x", *entry(0))], y=y)
    lock(p, "lock", 7, 1, -90, y=y)
    s.put("sk_counter", -1.2, -0.75).put("sk_boxmap", 2.9, -1.8, 0, 0.95).put("sk_table", 4.2, 0.9).put("sk_stool", 3.5, 0.9)
    s.use("term_shop", "terminal", -1.2, 0.2, 1.4, label="Scrap and parts").use("term_jobs", "terminal", 2.9, -0.8, 1.4, label="Pick-up list")
    q = room(p, "bunk", 23, 1, 4, 4, "green", [("-x", *entry(0)), ("+z", -1.2, 1.2, 1.0, 2.2, "glass")], y=y, lining="timber_pale")
    door(p, "door_bunk", 21, 1, -90, y, slide=1, style="room", color=PAINT["green"])
    q.put("sk_bunk", 0.6, -1.8).put("sk_kitchenette", 1.8, 0.78, -90)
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
            a = math.degrees(math.atan2(y - 0.5, x1 - x0))
            m.collide((3.4, 0.1, 0.1), np.array([x0, 0.2, z]) + rz(a) @ np.array([1.7, 0, 0]), rz(a))  # up to head height
    shop_sign(b := Mesh(), "SCRAP BOUGHT   PARTS SOLD", 8, 0.7, "#8E3B2C")
    m.merge(b, (15, y + 2.75, -1.06), ry(180))
    p.own_mesh("stilts", m)
    flight(p, 3.85, 8.2, 0)


def build():
    p = Place("stack_breakers", [KIT, STATION, SCREENS])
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
    waymarks(p, "way_south", [(-22, 42), (-24, 52), (-16, 66)])
    far = Mesh()  # boxes nobody has got to yet, sunk in the dust
    wreck(far, (-34, -0.9, 51), 62, 5, "mustard", 12, 9)
    wreck(far, (9, -0.7, 50), -24, -4, "cream", 13, 12)
    p.own_mesh("far_boxes", far)
    p.view("hero", (-44, 24, -20), (2, 4, 16), 58)
    p.view("yard", (-6, 1.7, 1), (4, 6, 22), 82)
    p.view("cutting", (5, 1.7, 13.6), (13, 1.3, 8), 80)
    p.view("office", (10.0, 5.7, 1.6), (18, 5.0, 0.4), 85)
    p.view("over", (2.2, 5.7, 2.6), (-9, 3, 20), 85)
    return finish(p)
