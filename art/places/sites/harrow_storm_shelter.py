"""Storm shelter in the Oru dunes: a steel vault under heaped sand, a door at each end, a beacon and a flag line to find it by."""
import math

import numpy as np

from ..kit.mesh import Mesh, align_y, catenary, rx, ry
from ..kit.place import Place
from ..kits.harrow import KIT, OLD, ROOF_R, YEL, arrive, caged_lamp, ground, landing, lattice, pipe_x, rail, scatter, valve
from ..vantry import goods as VG
from ..kits.screens import KIT as SCREENS
from ..kits.station import KIT as STATION

F = 0.12
WARM = "#FFC98A"
TO_X = np.array([[0, 1, 0], [0, 0, 1], [1, 0, 0]], float)  # outline (z, height) pushed along +X


def end_wall(p, m, x):
    """Bulkhead across the vault with a door wall in the middle."""
    t = np.radians(np.linspace(0, 180, 25))
    arc = [(ROOF_R * math.cos(a), ROOF_R * math.sin(a)) for a in t]
    m.prism("plate_rust", arc + [(-2, 0), (-2, 4), (2, 4), (2, 0)], 0.26, (x - 0.13, F, 0), TO_X, color=0.7)
    for s in (-1, 1):
        p.collide((0.3, 4, 2.7), (x, F + 2, s * 3.35))
        for z in (2.6, 3.4):
            for e in (-1, 1):
                h = math.sqrt(ROOF_R ** 2 - z * z) - 0.15
                m.box("yellow", (0.1, h, 0.12), (x + e * 0.17, F + h / 2, s * z), bevel=0.01, color=YEL)
    p.put("hw_wall_door", (x, F, 0), 90)


def vault(p):
    m = Mesh()
    m.slab("concrete", -10.2, 10.2, -0.3, F, -4.6, 4.6, bevel=0, color=0.6, solid=True)
    for i in range(20):
        for s in (-1, 1):
            m.box("wall_panel_dark", (0.97, 0.02, 1.9), (-9.5 + i, F + 0.0, s * 0.97), bevel=0.004, color=0.75)
    for i in range(5):
        p.put("hw_vault_4", (-8 + 4 * i, F, 0))
    for x in (-10, 6, 10):
        end_wall(p, m, x)
    for name, x in (("door_west", -10), ("door_lock_in", 6), ("door_lock_out", 10)):
        p.moving(name, "door", KIT.pieces["hw_door_leaf"], (x, F, 0), (0, 0, 1.45), 0.9, yaw=90, radius=2.2)
    pipe = Mesh()
    pipe_x(pipe, "red", 3.0, 0, 0.07, -8, 8, joints=(-4, 0, 4))
    pipe_x(pipe, "steel", 3.25, 0.05, 0.05, -8, 8, joints=(-2, 3))
    valve(pipe, (2.5, 3.0, 0.24), 0.14)
    m.merge(pipe, (-2, F, -3.0))
    for x in (-7, -2, 3, 8):
        caged_lamp(m, (x, F + 4.3, 0))
        p.light((x, F + 3.7, 0), WARM, 3.6, 8.5, far=50)
    # water, air and a shelf of tins
    m.rod("blue_grey", (2.0, F + 1.15, 3.1), (4.9, F + 1.15, 3.1), 0.62, seg=20, caps=True)
    for x in (2.5, 4.4):
        m.box("steel_dark", (0.16, 0.8, 1.1), (x, F + 0.4, 3.1), bevel=0)
    m.collide((3.0, 1.8, 1.3), (3.45, F + 0.9, 3.1))
    m.text("paint_white", "WATER", 0.26, (3.45, F + 1.05, 2.47), ry(180), depth=0.004, track=0.1)
    # tap and level glass on the water tank, then the shelf of stores
    m.rod("gold_foil", (2.2, F + 0.72, 2.5), (2.2, F + 0.72, 2.38), 0.02, 8, True).rod("gold_foil", (2.2, F + 0.72, 2.39), (2.2, F + 0.63, 2.39), 0.016, 8, True).box("red", (0.1, 0.014, 0.02), (2.2, F + 0.76, 2.42), bevel=0.003)
    for x in (2.6, 3.45, 4.3):
        m.rod("steel_dark", (x - 0.02, F + 1.15, 3.1), (x + 0.02, F + 1.15, 3.1), 0.632, 20)
    VG.shelves(m, 2.4, (3.4, F, -3.2), np.random.default_rng(2), [["carton", "battery"], ["tin", "carton", "caddy"], ["tin", "bottle", "packet"], ["lantern", "bandages", "med_box"]], 4, 2.1)
    m.collide((2.4, 2.1, 0.7), (3.4, F + 1.05, -3.4))
    # medical chest
    m.box("white", (0.9, 1.0, 0.45), (-0.4, F + 0.52, -3.5), bevel=0.03, solid=True)
    m.box("black", (0.905, 0.012, 0.455), (-0.4, F + 0.82, -3.5), bevel=0).box("black", (0.8, 0.05, 0.36), (-0.4, F + 0.02, -3.5), bevel=0)
    VG.cross(m, 0.3, (-0.4, F + 0.46, -3.273))
    for x in (-0.65, -0.15):
        m.box("steel_bright", (0.07, 0.12, 0.02), (x, F + 0.82, -3.27), bevel=0.005)
    m.tube("steel_bright", [(-0.5, F + 0.92, -3.275), (-0.5, F + 0.92, -3.23), (-0.3, F + 0.92, -3.23), (-0.3, F + 0.92, -3.275)], 0.01, 7)
    VG.place(m, "med_box", (-0.62, F + 1.02, -3.5), 12)
    VG.place(m, "bandages", (-0.25, F + 1.02, -3.48), -10)
    # visitors scratch their names by the door
    for i, (s, z, y) in enumerate((("DAY 3", 1.97, 2.0), ("STILL BLOWING", 1.87, 1.72), ("WE LEFT TEA", 1.92, 1.44))):
        m.text("paint_white", s, 0.13, (5.825, F + y, z), ry(-90), depth=0.002)
    # name over the door
    m.box("black", (0.06, 0.7, 3.9), (10.46, F + 3.62, 0), bevel=0.01)
    m.text("yellow", "STORM SHELTER", 0.4, (10.5, F + 3.45, 0), ry(90), depth=0.02, color=YEL, track=0.1)
    m.box("lamp_amber", (0.12, 0.3, 0.3), (10.4, F + 3.2, 2.2), bevel=0)
    # the stove's flue goes out through the vault: a collar on the slope inside and out, and a rain hood
    fz = 3.18
    up = np.array([0, math.sqrt(ROOF_R ** 2 - fz ** 2), fz]) / ROOF_R
    for r in (ROOF_R - 0.13, ROOF_R + 0.03):
        q = up * r + [-1.2, F, 0]
        m.cyl("steel_dark", 0.27, 0.05, q + [0, (fz - q[2]) * -up[2] / up[1], fz - q[2]] - up * 0.02, align_y(up), seg=24)
    m.cyl("steel_dark", 0.125, 0.1, (-1.2, F + 3.9, fz), seg=16)
    for a in range(3):
        m.rod("steel_dark", np.array([-1.2, F + 3.95, fz]) + ry(120 * a) @ np.array([0.11, 0, 0]), np.array([-1.2, F + 4.2, fz]) + ry(120 * a) @ np.array([0.16, 0, 0]), 0.01)
    m.lathe("steel_dark", [(0, 0), (0.24, 0), (0.24, 0.02), (0, 0.14)], (-1.2, F + 4.18, fz), seg=20)
    p.own_mesh("shelter", m)
    p.light((11.4, F + 3.4, 0), "#FFB060", 5.0, 10, far=250)


def sand(p):
    """Berms heaped against both sides, higher to windward (north)."""
    m = Mesh()
    for s, top, foot in ((-1, 4.0, 13.5), (1, 3.0, 10.5)):
        z0 = math.sqrt(ROOF_R ** 2 - top ** 2) if top < ROOF_R else 0

        def f(u, v):
            x = -10 + 20 * u
            z = z0 + 0.03 + (foot - z0) * v
            y = top * (1 - v) ** 1.25 + 0.05 * math.sin(x * 0.8 + 4 * v) * v * (1 - v) * 4
            return x, y + F - 0.1 * v, s * z

        def cone(u, v, e):
            a = math.pi / 2 * u
            r = (foot - z0) * v
            z = z0 + 0.03 + r * math.cos(a)
            x = r * math.sin(a) * 0.45
            return e * (10 + x), top * (1 - v) ** 1.25 + F - 0.1 * v, s * z
        m.sheet("cliff", f, 20, 10, color=(0.8, 0.72, 0.62))
        for e in (-1, 1):
            m.sheet("cliff", lambda u, v, e=e: cone(u, v, e), 8, 10, color=(0.8, 0.72, 0.62))
            m.box("concrete", (0.3, top + 0.5, 1.6), (e * 10.15, top / 2, s * 4.6), bevel=0.04, color=0.7, solid=True)
        n = 12  # solid slope in short straight pieces that follow the curve
        q = [(z0 + 0.03 + (foot - z0) * k / n, top * (1 - k / n) ** 1.25 + F - 0.1 * k / n) for k in range(n + 1)]
        for (za, ya), (zb, yb) in zip(q, q[1:]):
            L = math.hypot(zb - za, yb - ya)
            t = math.degrees(math.atan2(ya - yb, zb - za)) * s
            r = rx(t)
            c = np.array([0, (ya + yb) / 2, s * (za + zb) / 2]) - r @ np.array([0, 0.3, 0])
            m.collide((20.4, 0.6, L + 0.05), c, r)
        for (za, ya), (zb, yb) in zip(q, q[1:]):  # the dune's ends, a fan of planks; a rail keeps people off the high part
            for a in np.radians((15, 45, 75)) if ya < 2 else ():
                for e in (-1, 1):
                    A, B = (np.array([e * (10 + 0.45 * (zz - z0) * math.sin(a)), yy, s * (z0 + (zz - z0) * math.cos(a))]) for zz, yy in ((za, ya), (zb, yb)))
                    d = B - A
                    L = np.linalg.norm(d)
                    x = np.cross((0, 1, 0), d / L)
                    x /= np.linalg.norm(x)
                    r = np.column_stack([x, np.cross(d / L, x), d / L])
                    m.collide((0.35 * (zb - z0) + 0.2, 0.6, L + 0.1), (A + B) / 2 - r @ np.array([0, 0.3, 0]), r)
    p.own_mesh("sand", m)
    for e in (-1, 1):
        rail(p, e * 9.8, e * 9.8, -2.4, 2.4, F + 4.7)
        rail(p, e * 9.8, e * 9.8, -4.0, -2.4, F + 3.6)
        rail(p, e * 9.8, e * 9.8, -5.6, -4.0, F + 2.7)
        rail(p, e * 9.8, e * 9.8, 2.4, 3.8, F + 3.5)
        rail(p, e * 9.8, e * 9.8, 3.8, 5.2, F + 2.5)


def outside(p):
    m = Mesh()
    lattice(m, 1.4, 0, 16, "yellow", YEL, 11, 0.12, 0.06, 0.5)
    m.box("concrete", (2.4, 0.5, 2.4), (0, 0.2, 0), bevel=0.05, color=0.7, solid=True)
    m.cyl("lamp_amber", 0.35, 0.8, (0, 16.2, 0), seg=14).cyl("steel_dark", 0.45, 0.2, (0, 16.0, 0), seg=14).cyl("steel_dark", 0.45, 0.2, (0, 17.0, 0), seg=14)
    m.rod("steel", (0, 17, 0), (0, 19.5, 0), 0.04, seg=5)
    m.lathe("red", [(0.12, 0), (0.5, 0.9), (0.52, 0.9), (0.14, 0)], (0.5, 14, 0), rx(90) @ ry(0), seg=14)  # siren
    m.collide((1.5, 16, 1.5), (0, 8, 0))
    b = Mesh().merge(m, (15, 0, -7))
    # flag line: follow the posts with a hand on the rope when you cannot see
    pts = [np.array([14.0 + 0.3 * math.sin(i), 0, 3.5 + 6.0 * i]) for i in range(3)] + [np.array([14.0 + 6 * i, 0, 15.8 + 0.4 * i]) for i in range(1, 6)]
    for i, a in enumerate(pts):
        b.rod("yellow", a, a + [0, 2.4, 0], 0.05, seg=6, color=YEL)
        b.collide((0.12, 2.4, 0.12), a + [0, 1.2, 0])
        b.sheet("cloth", lambda u, v, a=a, i=i: (a[0] + 0.9 * u, a[1] + 2.35 - 0.5 * v - 0.1 * u, a[2] + 0.12 * math.sin(6 * u + i)), 8, 2, color="#C8552A")
        if i:
            b.tube("orange", catenary(pts[i - 1] + [0, 1.1, 0], a + [0, 1.1, 0], 0.15, 6), 0.02, seg=5)
    # old solar wing, half drowned
    b.rod("steel", (-22, 0, -8), (-22, 3.2, -8), 0.12, seg=8)
    b.box("solar", (7, 0.06, 3.6), (-22, 2.2, -8), rx(34), bevel=0, solid=True).box("steel_bright", (7.2, 0.04, 3.8), (-22, 2.15, -8), rx(34), bevel=0)
    p.own_mesh("beacon", b)
    p.light((15, 16.6, -7), "#FFA640", 14.0, 30, far=900)
    p.put("hx_turbine", (-28, 0, -20), 40).put("hx_silo_rust", (-15.5, 0, 6)).put("hx_skip", (22, 0, -14), 30)
    p.put("pr_terminal_weather", (12.6, 0, 3.2), 90 - 180)
    p.point("term_weather", "terminal", (11.8, 0, 3.2), 1.8, label="Storm warning")
    scatter(p, ["hx_rock_a", "hx_rock_b", "hx_rock_c"], [(-34, 10), (-30, 30), (32, -18), (36, 6), (38, 40), (4, -26), (-12, -28), (-36, -6), (28, 4)], 6, (0.5, 2.0))


def inside(p):
    for n, x in enumerate((-8.2, -5.6, -3.0)):
        p.put("hp_bunk", (x, F, -3.0))
        p.point(f"bed_{n + 1}", "bed", (x, F, -2.0), 1.4, label="Bunk")
    p.put("hp_table", (-5.6, F, 2.2)).put("hp_stove", (-1.2, F, 3.0), 180)
    p.point("term_medical", "terminal", (-0.4, F, -2.6), 1.5, label="Medical chest")
    p.put("pr_bench", (8.0, F, 2.9), 180).put("pr_bench", (8.0, F, -2.9)).put("hp_extinguisher", (5.3, F, -2.4)).put("hp_bucket", (0.3, F, 3.3))
    p.put("pr_terminal_radio", (-9.3, F, -1.6 - 0.8), 90)
    p.point("term_radio", "terminal", (-8.6, F, -1.4), 1.6, label="Radio")
    p.volume("interior_shelter", "interior", (0, F + 2.2, 0), (20, 4.4, 8.8))


def build():
    p = Place("harrow_storm_shelter", [STATION, SCREENS, KIT])
    ground(p, "oru", 100, 90, (0, 12), seed=44, rough=0.9)
    arrive(p, 24, 14.4)
    landing(p, 18, 34, 44, 34)
    vault(p)
    sand(p)
    outside(p)
    inside(p)
    p.view("front", (33, 5, 20), (4, 3.5, -3), 66)
    p.view("inside", (5.4, F + 1.7, 0.6), (-9, F + 1.3, -0.4), 80)
    p.view("lock", (15, 1.8, 5), (8, 2, -1), 72)
    return p
