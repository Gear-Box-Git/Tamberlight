"""Clinic: one low cross of boxes on Hale, with a glass-roofed waiting hall where the arms meet.

Ships land close, a canopy covers the walk to a wide double lock, and everything a hurt pilot needs is on one floor.
"""
import numpy as np

from ..kit.mesh import Mesh, ry, smooth_path
from ..kit.place import Place
from ..kits.stackhouse import FRAME, KIT, PAINT
from ..kits.station import KIT as STATION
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
    g = np.random.default_rng(4)
    for i in range(46):
        a, r, h = 6.28 * g.random(), 0.95 * g.random() ** 0.5, 0.7 + 1.1 * g.random()
        o = np.array([r * np.cos(a), 0.6, Z + r * np.sin(a)])
        out = np.array([np.cos(a), 0, np.sin(a)])
        side = np.array([-np.sin(a), 0, np.cos(a)]) * 0.07
        pts = [o + out * 0.55 * t * t + [0, h * (t - 0.35 * t * t), 0] for t in np.linspace(0, 1, 6)]
        q = np.array([[c - side * (1 - k / 5.2) * 1.0, c + side * (1 - k / 5.2)] for k, c in enumerate(pts)]).reshape(-1, 3)
        idx = [t for k in range(5) for t in ((2 * k, 2 * k + 1, 2 * k + 3), (2 * k, 2 * k + 3, 2 * k + 2))]
        m.add("foliage", q, np.tile([0, 1, 0], (12, 1)), q[:, :2], idx, [1.6, 2.0, 1.4])
    for yaw, x, z, w in ((0, 0, Z - 5.79, 11.5), (180, 0, Z + 5.79, 11.5), (90, -5.79, Z, 11.5), (-90, 5.79, Z, 11.5)):  # a mint band to follow round the walls
        for s in (-1, 1):
            m.box("white", (w / 2 - 1.75, 0.25, 0.01), np.array([x, 1.15, z]) + ry(yaw) @ np.array([s * (w / 4 + 0.88), 0, 0]), ry(yaw), bevel=0, color=MINT)
    for text, x, z, yaw in (("WARD", -5.78, Z, 90), ("SURGERY", 5.78, Z, -90), ("STAFF", 0, Z + 5.78, 180)):
        m.text("black", text, 0.3, (x, 2.75, z), ry(yaw), depth=0.008, track=0.06)
    p.own_mesh("garden", m)
    hall.put("sk_counter", -3.6, -3.3, 40).put("pr_bench", 5.3, -3.6, 90).put("pr_bench", 5.3, 3.6, 90).put("pr_bench", -5.3, 3.6, 90)
    hall.put("sk_jobboard", 3.8, 5.78, 180, 0.95).put("sk_vending", -4, 5.78, 180)
    hall.use("term_heal", "terminal", -2.9, -2.5, 1.5, yaw=40, label="Treatment desk").use("term_jobs", "terminal", 3.8, 4.7, 1.5, label="Supply runs")


def arms(p):
    w = room(p, "ward", -14, Z, 16, 8, "cream", [("+x", *entry(0, *WIDE)), ("-z", -6.5, 5, 1.0, 2.5, "glass"), ("-x", -2.6, 2.6, 1.0, 2.5, "glass")],
             floor="tile_white", lamp="cool")
    door(p, "door_ward", -6, Z, 90)
    n = 0
    for x in (-5.6, -2.2, 1.2):
        for s in (-1, 1):
            n += 1
            w.put("sk_ward_bed", x, 3.72 * s, 0 if s < 0 else 180)
            w.use(f"bed_{n}", "bed", x + 1.05, 2.2 * s, 1.2, label="Ward bed")
            w.put("sk_curtain", x + 1.8, 3.75 * s, 0 if s < 0 else 180)
    w.put("pr_locker", 5.6, 3.5, 180).put("pr_tool_cart_teal", 4.6, -3.3, 0)
    s = room(p, "surgery", 12, Z, 12, 8, "cream", [("-x", *entry(0, *WIDE)), ("+z", -4, 4, 1.4, 2.5, "glass")], floor="tile_white", lining="tile_white", lamp="cool")
    door(p, "door_surgery", 6, Z, -90)
    m = Mesh()
    o = np.array([12.5, 0, Z])
    m.box("steel_dark", (0.6, 0.8, 0.5), o + [0, 0.4, 0], bevel=0.04)
    m.box("steel_bright", (2.2, 0.1, 0.8), o + [0, 0.86, 0], bevel=0.02)
    m.box("cloth", (2.0, 0.1, 0.7), o + [0, 0.95, 0], bevel=0.03, color="#3F5F66")
    m.collide((2.2, 1.0, 0.8), o + [0, 0.5, 0])
    for sgn in (-1, 1):  # two jointed arms and a lamp dish
        m.tube("white_panel", smooth_path([o + [sgn * 1.0, 3.2, 1.3], o + [sgn * 1.0, 2.3, 1.2], o + [sgn * 0.8, 2.0, 0.6], o + [sgn * 0.4, 1.35, 0.1]], 6), 0.07, 10)
        for q in ([sgn * 1.0, 2.3, 1.2], [sgn * 0.8, 2.0, 0.6]):
            m.sphere("orange", 0.11, o + q, seg=12, rings=8)
        m.rod("steel_bright", o + [sgn * 0.4, 1.35, 0.1], o + [sgn * 0.36, 1.12, 0.06], 0.012)
    m.rod("steel_bright", o + [0, 3.2, 0], o + [0, 2.35, 0], 0.03)
    m.lathe("white_panel", [(0, 0.16), (0.5, 0.1), (0.55, 0.0), (0.5, 0.0), (0, 0.03)], o + [0, 2.2, 0], seg=28)
    for a in range(6):
        m.cyl("lamp_cool", 0.09, 0.02, o + [0.32 * np.cos(a * 1.047), 2.2, 0.32 * np.sin(a * 1.047)], seg=12)
    m.box("steel_dark", (2.6, 1.3, 0.1), (17.72, 1.75, Z), ry(-90), bevel=0.02)
    for i in range(3):
        m.box("screen", (0.76, 1.1, 0.02), (17.66, 1.75, Z - 0.85 + 0.85 * i), ry(-90), bevel=0)
    rib = np.array([17.64, 1.75, Z - 0.85])
    for k in range(7):
        for sgn in (-1, 1):
            m.tube("screen_lit", [rib + [0, 0.4 - 0.12 * k, 0], rib + [0, 0.43 - 0.12 * k, sgn * 0.15], rib + [0, 0.33 - 0.12 * k, sgn * 0.27]], 0.007, 4, color=0.6)
    for i, c in enumerate(("lamp_green", "lamp_amber", "screen_lit")):
        m.tube(c, [(17.64, 2.05 - 0.3 * i + (0.12 if k % 6 == 3 else 0), Z - 0.3 + 0.05 * k) for k in range(13)], 0.004, 4)
    p.own_mesh("theatre", m)
    p.light(o + [0, 2.0, 0], "#F4F8FF", 4, 5, spot=50, far=50)
    s.put("sk_kitchenette", -3.6, -3.75).put("pr_locker", -1.2, -3.5).put("pr_tool_cart_teal", 2.4, -1.5, 30).put("sk_shelf_c", 3.5, -3.75).put("sk_shelf_a", 1.2, -3.75)
    s.use("term_surgery", "terminal", 0.5, 1.1, 1.4, label="Surgery").use("term_shop", "terminal", 3.5, -2.7, 1.4, label="Medicine store")
    q = room(p, "staff", 0, Z + 10, 8, 8, "navy", [("-z", *entry(0, *WIDE)), ("-x", -2, 2, 1.0, 2.3, "glass"), ("+x", -2, 2, 1.0, 2.3, "glass")], lining="timber_pale")
    door(p, "door_staff", 0, Z + 6, 180)
    q.put("sk_bunk", -2.6, 3.75, 180).put("sk_bunk", 2.6, 3.75, 180).put("sk_kitchenette", 0, 3.75, 180).put("sk_table", 1.8, -0.4).put("sk_stool", 1.1, -0.4)
    q.put("pr_locker", -2.8, -3.5).put("sk_washer", 2.4, -3.75).put("sk_washer", 3.2, -3.75)
    q.use("bed_7", "bed", 2.6, 2.4, 1.3, label="Staff bunk")


def outside(p):
    m = Mesh()
    # canopy from the pad to the lock
    for z in (-1, 3, 7):
        for s in (-1, 1):
            m.tube("white", smooth_path([(s * 3.1, 0, z), (s * 3.1, 2.8, z), (s * 2.2, 3.7, z), (0, 4.0, z)], 6), 0.1, 10, color=FRAME)
            m.collide((0.3, 2.8, 0.3), (s * 3.1, 1.4, z))
    m.sheet("cloth", lambda u, v: (np.array([-3.1, -2.7, -1.6, 0, 1.6, 2.7, 3.1])[round(u * 6)], np.array([2.9, 3.6, 3.95, 4.1, 3.95, 3.6, 2.9])[round(u * 6)]
                                   - 0.1 * np.sin(np.pi * ((v * 8 / 4) % 1)), -1.2 + 8.6 * v), 6, 32, color="#E6EFEA", both=False)
    for z in (1, 5):
        m.box("lamp_cool", (0.2, 0.04, 1.6), (0, 3.86, z), bevel=0)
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
    for i in range(4):  # oxygen tanks beside the surgery
        m.lathe("white", [(0, 0.3), (0.5, 0.4), (0.7, 0.8), (0.7, 3.2), (0.5, 3.6), (0, 3.7)], (9 + 1.7 * i, 0, Z + 6), seg=20, color=PAINT["cream"])
        m.lathe("white", [(0.705, 2.6), (0.715, 2.6), (0.715, 2.9), (0.705, 2.9)], (9 + 1.7 * i, 0, Z + 6), seg=20, color=MINT)
        m.cyl("steel_dark", 0.6, 0.35, (9 + 1.7 * i, 0, Z + 6), seg=14)
    m.tube("steel", [(9, 3.7, Z + 6), (9, 4.0, Z + 6), (14.1, 4.0, Z + 6), (14.1, 4.0, Z + 4)], 0.07, 8)
    m.collide((6.6, 3.7, 1.5), (11.55, 1.85, Z + 6))
    # ambulance sled
    a = np.array([-8.5, 0, 4.5])
    r = ry(15)
    m.box("white_panel", (2.2, 1.5, 4.4), a + [0, 1.5, 0], r, bevel=0.25)
    m.box("glass_dark", (1.9, 0.7, 0.3), a + r @ np.array([0, 1.75, -2.12]), r, bevel=0.08)
    m.box("white", (2.24, 0.25, 4.0), a + [0, 1.35, 0], r, bevel=0, color=MINT)
    cross(m, a + r @ np.array([1.13, 1.8, 0.6]), r @ ry(90), 0.7, "lamp_green")
    m.box("lamp_amber", (1.2, 0.14, 0.2), a + r @ np.array([0, 2.32, -1.2]), r, bevel=0.03)
    for sx in (-1, 1):
        m.box("steel_dark", (0.3, 0.2, 4.6), a + r @ np.array([sx * 0.95, 0.12, 0]), r, bevel=0.08)
        for z in (-1.4, 1.4):
            m.rod("steel_dark", a + r @ np.array([sx * 0.95, 0.15, z]), a + r @ np.array([sx * 0.7, 0.9, z]), 0.07)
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
