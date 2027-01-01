"""Clinic: one low cross of boxes on Hale, with a glass-roofed waiting hall where the arms meet.

Ships land close, a canopy covers the walk to a wide double lock, and everything a hurt pilot needs is on one floor.
"""
import numpy as np

from ..kit.mesh import ry, smooth_path
from ..kit.place import Place
from ..kit.screens import page
from ..kits import props_stackhouse as Q
from ..kits.props_stackhouse import Mesh, T
from ..kits.stackhouse import FRAME, KIT, PAINT
from ..kits.station import KIT as STATION
from ..stackhouse import dressing as D
from ..stackhouse.ground import HALE, door, entry, finish, footing, lock, pad, room

WHERE = {"body": HALE, "lat": -25.648, "lon": 0.406, "heading": 0, "elevation": -61.7, "radius": 57}
Z = 18  # middle of the hall
MINT = "#5E8C7F"
WIDE = (1.8, 2.4)


def cross(m, at, rot, size, mat="lamp_green"):
    m.box(mat, (size, size * 0.32, 0.06), at, rot, bevel=0)
    m.box(mat, (size * 0.32, size, 0.06), at, rot, bevel=0)


def shell(p):
    hall = room(p, "hall", 0, Z, 12, 12, "cream", [("-z", *entry(0.85, *WIDE)), ("+z", *entry(0, *WIDE)), ("-x", *entry(0, *WIDE)), ("+x", *entry(0, *WIDE))],
                floor="terrazzo", roof="glass", h=4.2, lamp="cool")
    lock(p, "lock", 0, Z - 8, 180, "cream")
    m = Mesh()
    # round bench with a small garden under the glass
    m.lathe("timber_pale", [(1.25, 0.0), (2.0, 0.0), (2.0, 0.42), (2.05, 0.46), (1.25, 0.46)], (0, 0, Z), seg=32)
    m.lathe("white_panel", [(1.25, 0), (1.25, 0.75), (1.1, 0.75), (1.1, 0.6), (0, 0.6)], (0, 0, Z), seg=32, color=MINT)
    m.collide((3.9, 0.46, 2.0), (0, 0.23, Z)).collide((2.0, 0.46, 3.9), (0, 0.23, Z)).collide((3, 0.46, 3), (0, 0.23, Z)).collide((2, 0.9, 2), (0, 0.45, Z))
    m.lathe("rock", [(1.1, 0.62), (0.6, 0.67), (0, 0.69)], (0, 0, Z), seg=32, color="#4A3A2C")
    for i, (x, z, n, l, w, up) in enumerate(((0, 0, 26, 1.25, 0.05, (1.6, 2.6)), (0.55, 0.3, 16, 0.8, 0.04, (1.2, 2.0)), (-0.5, 0.42, 16, 0.75, 0.055, (1.0, 1.8)),
                                             (-0.45, -0.5, 18, 0.85, 0.03, (1.4, 2.4)), (0.42, -0.58, 14, 0.7, 0.06, (0.9, 1.7)), (0.02, 0.8, 12, 0.55, 0.045, (0.8, 1.6)), (-0.85, -0.05, 12, 0.5, 0.05, (0.8, 1.5)))):
        Q.leaves(m, (x, 0.66, Z + z), n, l, w, seed=40 + i, color=[(0.75, 0.95, 0.65), (0.6, 0.85, 0.7), (0.85, 0.95, 0.55)][i % 3], up=up)
    Q.rubble(m, (0.75, 0.64, Z - 0.1), 0.2, 0.08, 5, "#A5A2A6", 9)
    for yaw, x, z, w in ((0, 0, Z - 5.79, 11.5), (180, 0, Z + 5.79, 11.5), (90, -5.79, Z, 11.5), (-90, 5.79, Z, 11.5)):  # a mint band to follow round the walls
        for s in (-1, 1):
            m.box("white", (w / 2 - 1.75, 0.25, 0.01), np.array([x, 1.15, z]) + ry(yaw) @ np.array([s * (w / 4 + 0.88), 0, 0]), ry(yaw), bevel=0, color=MINT)
    for text, x, z, yaw in (("WARD", -5.78, Z, 90), ("SURGERY", 5.78, Z, -90), ("STAFF", 0, Z + 5.78, 180)):
        m.text("black", text, 0.3, (x, 2.75, z), ry(yaw), depth=0.008, track=0.06)
    p.own_mesh("garden", m)
    hall.put("sk_counter", -3.6, -3.3, 40).put("pr_bench", 5.3, -3.6, 90).put("pr_bench", 5.3, 3.6, 90).put("pr_bench", -5.3, 3.6, 90)
    hall.put("sk_jobboard", 3.8, 5.8, 180, 0.95).put("sk_vending", -4, 5.8, 180)
    hall.use("term_heal", "terminal", -2.9, -2.5, 1.5, yaw=40, label="Treatment desk").use("term_jobs", "terminal", 3.8, 4.7, 1.5, label="Supply runs")


def arms(p):
    w = room(p, "ward", -14, Z, 16, 8, "cream", [("+x", *entry(0, *WIDE)), ("-z", -4.5, -3.2, 1.0, 2.5, "glass"), ("-z", -1.1, 0.2, 1.0, 2.5, "glass"), ("-z", 2.4, 5, 1.0, 2.5, "glass"), ("-x", -2.6, 2.6, 1.0, 2.5, "glass")],
             floor="tile_white", lamp="cool")
    door(p, "door_ward", -6, Z, 90)
    n = 0
    for x in (-5.6, -2.2, 1.2):
        for s in (-1, 1):
            n += 1
            w.put("sk_ward_bed", x, 3.8 * s, 0 if s < 0 else 180)
            w.use(f"bed_{n}", "bed", x + 1.05, 2.2 * s, 1.2, label="Ward bed")
            w.put("sk_curtain", x + 1.8, 3.8 * s, 0 if s < 0 else 180)
    w.put("pr_locker", 5.6, 3.55, 180).put("pr_tool_cart_teal", 4.6, -3.3, 0)
    s = room(p, "surgery", 12, Z, 12, 8, "cream", [("-x", *entry(0, *WIDE)), ("+z", -4, 4, 1.4, 2.5, "glass")], floor="tile_white", lining="tile_white", lamp="cool")
    door(p, "door_surgery", 6, Z, -90)
    m = Mesh()
    o = np.array([12.5, 0, Z])
    Q.theatre_table(m, o)
    m.collide((2.0, 1.0, 0.65), o + [0, 0.5, 0])
    Q.theatre_arm(m, o + [-1.0, 3.2, 1.3], o + [-1.0, 2.35, 1.3], o + [-0.7, 1.95, 0.6], o + [-0.35, 1.08, 0.06])
    Q.theatre_arm(m, o + [1.0, 3.2, 1.3], o + [1.0, 2.45, 1.3], o + [0.85, 1.9, 0.65], o + [0.3, 1.12, 0.05])
    Q.theatre_lamp(m, o + [0, 3.2, -0.15], 2.15, 0.42)
    # three lit panels on the end wall: an X-ray, the scan notes, the theatre's own dials
    m.box("plastic", (2.62, 1.24, 0.07), (17.765, 1.75, Z), ry(-90), bevel=0.012, color="#33373A")
    for i in range(3):
        c = np.array([17.722, 1.75, Z - 0.85 + 0.85 * i])
        m.box("black", (0.8, 1.1, 0.012), c, ry(-90), bevel=0.003)
        if i:
            page(m, ("stack_scan", "stack_theatre")[i - 1], (0.76, 1.06), c - [0.008, 0, 0], ry(-90))
    c = np.array([17.713, 1.75, Z - 0.85])
    m.box("screen", (0.76, 1.06, 0.002), c, ry(-90), bevel=0)
    for k in range(12):  # spine, ribs, collar bones
        m.box("screen_lit", (0.05 - 0.001 * k, 0.045, 0.001), c + [-0.002, 0.42 - 0.075 * k, 0], ry(-90), bevel=0, color=0.45)
    for k in range(9):
        for sgn in (-1, 1):
            r = 0.17 + 0.12 * np.sin(np.pi * min(1, (k + 1.5) / 8))
            y = 0.40 - 0.075 * k
            m.tube("screen_lit", smooth_path([c + [-0.002, y, sgn * 0.02], c + [-0.002, y + 0.035, sgn * r * 0.5], c + [-0.002, y - 0.01, sgn * r], c + [-0.002, y - 0.09, sgn * r * 0.96], c + [-0.002, y - 0.13, sgn * r * 0.6]], 4), 0.0045, 4, color=0.35)
    m.tube("lamp_amber", smooth_path([c + [-0.003, -0.02, 0.2], c + [-0.003, 0.03, 0.25], c + [-0.003, -0.02, 0.3], c + [-0.003, -0.07, 0.25], c + [-0.003, -0.02, 0.2]], 5), 0.004, 4, color=0.4)
    p.own_mesh("theatre", m)
    p.light(o + [0, 2.0, 0], "#F4F8FF", 4, 5, spot=50, far=50)
    s.put("sk_kitchenette", -3.6, -3.8).put("pr_locker", -1.2, -3.55).put("pr_tool_cart_teal", 2.4, -1.5, 30).put("sk_shelf_c", 3.5, -3.8).put("sk_shelf_a", 1.2, -3.8)
    m = Mesh()  # the store's own screen on the wall by the shelves, a ledge under it and the first-aid box beside

    def store(w):
        w.box("plastic", (0.66, 0.5, 0.07), (0, 1.42, 0.035), bevel=0.014, color="#33373A")
        page(w, "stack_stores", (0.58, 0.42), (0, 1.42, 0.0725))
        w.box("steel_clean", (0.7, 0.025, 0.24), (0, 1.02, 0.12), bevel=0.004)
        for e in (-0.28, 0.28):
            w.beam("steel_dark", (e, 0.82, 0.006), (e, 1.01, 0.2), 0.02, 0.008)
        D.P.clipboard(w, (-0.14, 1.033, 0.13), 8)
        D.P.tin(w, (0.22, 1.033, 0.12), 0, "#5E8C7F", "GAUZE", 0.05, 0.11)
        D.first_aid(w, 0, 2.0)

    D.wall(m, 17.15, Z - 3.8, 0, store)
    p.own_mesh("store_screen", m, far=45, shadow=False)
    s.use("term_surgery", "terminal", 0.5, 1.1, 1.4, label="Surgery").use("term_shop", "terminal", 5.15, -2.65, 1.4, label="Medicine store")
    q = room(p, "staff", 0, Z + 10, 8, 8, "navy", [("-z", *entry(0, *WIDE)), ("-x", -2, 2, 1.0, 2.3, "glass"), ("+x", -2, 2, 1.0, 2.3, "glass")], lining="timber_pale")
    door(p, "door_staff", 0, Z + 6, 180)
    q.put("sk_bunk", -2.6, 3.8, 180).put("sk_bunk", 2.6, 3.8, 180).put("sk_kitchenette", 0, 3.8, 180).put("sk_table", 1.8, -0.4).put("sk_stool", 1.1, -0.4)
    q.put("pr_locker", -3.45, -3.55).put("sk_washer", 2.5, -3.8).put("sk_washer_b", 3.15, -3.8)
    q.use("bed_7", "bed", 2.6, 2.4, 1.3, label="Staff bunk")


def outside(p):
    m = Mesh()
    # canopy from the pad to the lock
    for z in (-1, 3, 7):
        for s in (-1, 1):
            m.tube("white", smooth_path([(s * 3.1, 0, z), (s * 3.1, 2.8, z), (s * 2.2, 3.7, z), (0, 4.0, z)], 12), 0.08, 18, color=FRAME)
            m.box("steel_dark", (0.4, 0.03, 0.4), (s * 3.1, 0.015, z), bevel=0.005)
            m.lathe("steel_dark", [(0.13, 0.03), (0.13, 0.1), (0.082, 0.16)], (s * 3.1, 0, z), seg=24)
            m.collide((0.3, 2.8, 0.3), (s * 3.1, 1.4, z))
    bow = smooth_path([(-3.1, 2.0, 0), (-3.1, 2.8, 0), (-2.2, 3.7, 0), (0, 4.0, 0), (2.2, 3.7, 0), (3.1, 2.8, 0), (3.1, 2.0, 0)], 10)
    nb = len(bow) - 1

    def canvas(u, v):
        x, y, _ = bow[round(u * nb)]
        k = max(0.0, (y - 2.0) / 2)  # hangs a little between the hoops
        return (x * 1.035, y + 0.1 * k - 0.1 * k * np.sin(np.pi * ((v * 8.6 - 0.2) / 4 % 1)), -1.2 + 8.6 * v)

    m.sheet("cloth", canvas, nb, 34, color="#E6EFEA", both=True)
    for s in (-1, 1):  # hem bar the canvas is laced to
        m.rod("steel_satin", (s * 3.2, 2.0, -1.2), (s * 3.2, 2.0, 7.4), 0.022, seg=12, caps=True)
        for z in (-1, 3, 7):
            m.box("steel_satin", (0.14, 0.03, 0.05), (s * 3.16, 2.0, z), bevel=0.004)
    for z in (1, 5):
        m.box("steel_dark", (0.26, 0.05, 1.7), (0, 3.80, z), bevel=0.01)
        m.box("lamp_cool", (0.2, 0.02, 1.6), (0, 3.768, z), bevel=0)
        for e in (-0.7, 0.7):
            m.rod("steel_dark", (0, 3.82, z + e), (0, 4.02, z + e), 0.01, seg=8)
        p.light((0, 3.4, z), "#EEF4FF", 2.4, 8, far=90)
    m.box("white", (2.6, 0.01, 8.4), (0.85, 0.008, 3.2), bevel=0, color=MINT)
    # sign on the roof, seen from the pad and from above
    for s in (-1, 1):
        m.box("white", (0.16, 3.4, 0.16), (s * 4.2, 6.2, Z - 5.6), bevel=0, color=FRAME)
    m.box("white", (10.4, 2.2, 0.2), (0, 7.0, Z - 5.7), bevel=0.03, color=MINT)
    m.text("paint_white", "CLINIC", 1.25, (-1.1, 6.4, Z - 5.82), ry(180), depth=0.04, track=0.1)
    cross(m, (4.0, 7.0, Z - 5.84), ry(180), 1.4, "paint_white")
    flat = np.array([[1, 0, 0], [0, 0, 1], [0, -1, 0]], float)
    m.box("white", (6.4, 0.02, 6.4), (-14, 3.62, Z), bevel=0, color=MINT)
    cross(m, (-14, 3.66, Z), flat, 5, "paint_white")
    for x0, x1, z in ((-22, -6, Z - 4.03), (6, 18, Z - 4.03), (-22, -6, Z + 4.03), (6, 18, Z + 4.03)):  # mint band round the arms
        m.box("white", (x1 - x0, 0.3, 0.02), ((x0 + x1) / 2, 0.55, z), bevel=0, color=MINT)
    m.lathe("lamp_green", [(0, 0), (0.22, 0), (0.22, 0.3), (0, 0.4)], (0, 8.12, Z - 5.7), seg=12)
    for i in range(4):  # oxygen tanks beside the surgery, on legs, each with a valve into one main
        x, z = 9 + 1.7 * i, Z + 6
        dome = [(0.7 * np.sin(a), 0.45 * (1 - np.cos(a))) for a in np.linspace(0, np.pi / 2, 8)]
        m.lathe("white", [(r, 0.55 + y) for r, y in dome] + [(0.7, 2.6)], (x, 0, z), seg=36, color=PAINT["cream"])
        m.lathe("white", [(0.7, 2.6), (0.708, 2.605), (0.708, 2.895), (0.7, 2.9)], (x, 0, z), seg=36, color=MINT)
        m.lathe("white", [(0.7, 2.9)] + [(r, 3.7 - y) for r, y in dome[::-1]], (x, 0, z), seg=36, color=PAINT["cream"])
        for y in (1.0, 2.5):
            m.lathe("steel_dark", [(0.7, y), (0.715, y), (0.715, y + 0.06), (0.7, y + 0.06)], (x, 0, z), seg=36)
        for a in range(4):
            c = ry(45 + 90 * a) @ np.array([0, 0, 0.6])
            m.box("steel_dark", (0.09, 1.0, 0.09), np.array([x, 0.5, z]) + c, ry(45 + 90 * a), bevel=0.006)
            m.box("steel_dark", (0.2, 0.02, 0.2), np.array([x, 0.01, z]) + c, ry(45 + 90 * a), bevel=0.003)
        m.rod("steel_satin", (x, 3.68, z), (x, 4.0, z), 0.05, seg=16)
        m.rod("steel_satin", (x, 3.82, z - 0.09), (x, 3.82, z + 0.09), 0.07, seg=16, caps=True)
        m.lathe("red", [(0.1, 3.90), (0.115, 3.91), (0.115, 3.925), (0.1, 3.935), (0.085, 3.925), (0.085, 3.91), (0.1, 3.90)], (x, 0, z), seg=22)
        m.lathe("steel_clean", [(0, 0), (0.07, 0), (0.07, 0.03), (0.062, 0.032)], (x, 1.7, z - 0.7), np.array([[1, 0, 0], [0, 0, 1], [0, -1, 0]], float), seg=22)
        m.lathe("window_warm", [(0.062, 0.028), (0, 0.028)], (x, 1.7, z - 0.7), np.array([[1, 0, 0], [0, 0, 1], [0, -1, 0]], float), seg=22, color=0.35)
        T.print_round(t := Mesh(), f"O2  {i + 1}", 0.17, 0.7015, 2.68, "#1B1D1F")
        m.merge(t, (x, 0, z), ry(180))
        for k in range(3):
            m.box("red", (0.2, 0.012, 0.018), (x, 3.917, z), ry(60 * k), bevel=0)
    m.tube("steel_satin", smooth_path([(9, 4.0, Z + 6), (14.1, 4.0, Z + 6), (16.2, 4.0, Z + 6), (16.35, 3.9, Z + 6), (16.4, 3.0, Z + 6), (16.4, 2.85, Z + 5.85), (16.4, 2.8, Z + 4)], 5), 0.05, 16)
    m.cyl("steel_dark", 0.12, 0.04, (16.4, 2.8, Z + 4.06), np.array([[1, 0, 0], [0, 0, 1], [0, 1, 0]], float), seg=22)
    m.box("steel_dark", (0.06, 4.0, 0.06), (15.3, 2.0, Z + 6), bevel=0.004)
    m.box("steel_dark", (0.2, 0.02, 0.2), (15.3, 0.01, Z + 6), bevel=0.003)
    m.collide((6.6, 3.7, 1.5), (11.55, 1.85, Z + 6))
    # ambulance sled
    a = np.array([-8.5, 0, 4.5])
    r = ry(15)
    Q.ambulance(m, a, 15)
    m.collide((2.3, 2.3, 4.7), a + [0, 1.15, 0], r)
    p.own_mesh("outside", m)
    p.put("sk_air_unit", (-20, 3.6, Z), 90).put("sk_air_unit", (13, 3.6, Z), 90)


def build():
    p = Place("stack_clinic", [KIT, STATION])
    footing(p, HALE, -26, 26, -50, 35, seed=17)
    s = pad(p, 0, -26, "MED", fuel=(1, 0.3))
    s.spawn("arrive_n", 0.85, 24.5, 180)
    shell(p)
    arms(p)
    outside(p)
    p.view("hero", (-34, 22, -20), (0, 1, 14), 58)
    p.view("door", (5, 1.7, -7), (-1.5, 3.2, 10), 75)
    p.view("hall", (4.6, 1.7, 13.4), (-4, 1.6, 21), 88)
    p.view("ward", (-7, 1.7, 17), (-20, 0.9, 19.4), 80)
    p.view("surgery", (7.6, 1.7, 20.6), (15, 1.4, 17), 80)
    return finish(p)
