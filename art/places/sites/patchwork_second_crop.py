"""Second Crop: a farm under old cockpit glass. Eight things stand in a ring round a water tower, and five are green.

Frame: origin under the tower. Path to the gate and pad at -Z, house at +X, cold store at -X.
"""
import numpy as np

from ..kit.mesh import Mesh, rx, ry
from ..kit.place import Place
from ..kits import patchwork as pw, patchwork_land as pl
from ..kits.patchwork import BONE, CREAM, DOORS, GREEN, ORANGE, PAINT, SAGE, hand, leaf, paint, room
from ..kits.station import KIT as STATION

SITE = dict(body=2, lat=-1.783, lon=60.123, heading=180.0, radius=62.0, type="farm")
DIRT = dict(mat="apron", color="#B98E6C")
HOUSES = ((0, "greens"), (45, "red"), (-45, "gold"), (135, "gold"), (-135, "red"))
HX0, HX1 = 10.0, 22.0


def build():
    p = Place("second_crop", [pw.KIT, pl.KIT, STATION])
    g = Mesh()
    holes = [(HX0, HX1, -4, 4), (HX1 + 1, HX1 + 9, -4, 4), (-HX1, -HX0, -4, 4)]
    pl.footing(g, [(-28, 34, -23, 29), (-13, 13, -48, -23)], holes=holes, **DIRT)
    pl.ramp(g, 0, -48, 180, 8, **DIRT)
    pl.ramp(g, -28, -10, -90, 5, **DIRT)
    pl.pad(p, g, "pad_1", 0, -36, 10)
    # raked paths
    ring = lambda r: [(r * np.cos(t), r * np.sin(t)) for t in np.linspace(0, 2 * np.pi, 40, endpoint=False)]
    g.prism("concrete", ring(8.6), 0.0, (0, 0.012, 0), holes=[ring(6.2)], bottom=False, color=0.9)
    g.prism("concrete", [(-1.6, -23), (1.6, -23), (1.6, -8.4), (-1.6, -8.4)], 0.0, (0, 0.012, 0), bottom=False, color=0.9)
    p.own_mesh("ground", g)
    p.put("pl_water_tower", (0, 0, 0), 45)
    m = Mesh()
    for i, c in enumerate("SECOND CROP"):  # painted round the belly of the tank
        if c != " ":
            q = ry(180 + 12.5 * (i - 5))
            hand(m, c, 0.85, np.array([0, 9.35, 0]) + q @ np.array([0, 0, 3.0]), q, color=GREEN, seed=2 + i, depth=0.05)
    p.own_mesh("tower_name", m)

    n = 0
    for a, crop in HOUSES:
        q = ry(a)
        m, t = Mesh(), Mesh()
        d = DOORS["patch"][:2]
        pl.gable(t, 3.08, 10, d, color=paint([SAGE, ORANGE, BONE][n % 3]), t=0.16)
        pl.gable(t, 3.08, 26, None, mat="glass", t=0.05)
        for z in (10, 26):
            t.tube("white", [(3.05 * np.cos(u), 3.05 * np.sin(u), z) for u in np.linspace(0, np.pi, 17)], 0.09, seg=6)
        for x in (-1.5, 0, 1.5):
            t.box("white", (0.08, np.sqrt(9.3 - x * x), 0.08), (x, np.sqrt(9.3 - x * x) / 2, 26), bevel=0)
        hand(t, ("BEANS", "TOMS", "CORN", "SQUASH", "PEPPERS")[n], 0.32, (0, 2.52, 9.91), ry(180), seed=10 + n)
        t.tube("teal", [(0, 2.8, z) for z in np.linspace(10.2, 25.8, 9)], 0.04, seg=6)
        for z in (13, 18, 23):
            t.box("lamp_cool", (0.5, 0.04, 0.12), (0, 2.68, z), bevel=0)
        m.merge(t, (0, 0, 0), q)
        p.own_mesh(f"glasshouse_{n + 1}", m)
        for i in range(4):
            p.put("pl_glass_4", q @ np.array([0, 0, 12 + 4 * i]), a)
        for i in range(3):
            for s in (-1, 1):
                kind = crop if (i + (s > 0) + n) % 4 else "greens"
                p.put(f"pl_bed_{kind}", q @ np.array([s * 1.75, 0, 13.6 + 4.6 * i]), a + (0 if s > 0 else 180), tint=0.85 + 0.05 * ((i * 3 + n) % 4))
        n += 1
        leaf(p, f"door_glass_{n}", "patch", q @ np.array([0, 0, 10.2]), a, 1.6)
        p.point(f"job_tend_{n}", "terminal", q @ np.array([0, 0, 18]), 1.6, label="Tend the beds")
        p.light(q @ np.array([0, 2.4, 18]), "#E8F0D8", 1.6, 8, far=90)

    house(p)
    store(p)
    # gate, pump, and the hired hand
    w = Mesh()
    for s in (-1, 1):
        w.beam("rust", (s * 3.2, 0, -22.4), (s * 2.9, 5.2, -22.4), 0.35, 0.5)
        w.collide((0.5, 5, 0.6), (s * 3.1, 2.5, -22.4))
    w.prism(PAINT, [(-4.6, -5.0), (4.2, -5.3), (3.6, -6.5), (-3.9, -6.3)], 0.12, (0, 0, -22.6), rx(90), color=paint(GREEN))
    hand(w, "SECOND CROP", 0.75, (-0.1, 5.35, -22.62), ry(180), seed=3)
    x, z = 7.2, 24.5  # scarecrow in a dead man's pressure suit
    w.beam("timber", (x, 0, z), (x, 2.6, z), 0.1)
    w.beam("timber", (x - 1.0, 1.75, z), (x + 1.0, 1.85, z), 0.09)
    w.box("linen", (0.62, 0.85, 0.4), (x, 1.5, z), bevel=0.12, color="#B9AE98")
    for s in (-1, 1):
        w.rod("linen", (x + s * 0.25, 1.8, z), (x + s * 0.95, 1.72 + 0.06 * s, z), 0.12, seg=10, color="#B9AE98")
        w.rod("linen", (x + s * 0.16, 1.15, z), (x + s * 0.24, 0.35, z + 0.05), 0.14, seg=10, color="#B9AE98")
    w.sphere("white", 0.27, (x, 2.25, z), seg=16, rings=10)
    w.sphere("glass_dark", 0.225, (x, 2.24, z - 0.09), seg=16, rings=10)
    p.own_mesh("gate", w)
    p.put("pl_wind_pump", (-24, 0, 20), 190)
    p.put("pl_wind_pump", (29, 0, -17), 170, scale=0.85)
    p.put("pl_rover", (6.4, 0, -20.0), 190, tint="#B9C2A4")
    p.put("pw_job_board", (-4.8, 0, -21.6), 180)
    p.point("term_jobs", "terminal", (-4.8, 0, -22.6), 1.8, label="Farm work")
    for x, z in ((-7.2, -5.6), (-7.9, -4.9), (6.8, -6.4)):
        p.put("pr_drum", (x, 0, z), tint="#8FA07A")
    for x, z in ((-9.5, 24.8), (-11.8, 24.8)):
        p.put("pl_bed_greens", (x, 0, z), 0, tint=0.8)
    p.put("pl_turbine", (31.5, 0, 9))

    p.spawn("pad", (0, 0, -26), 0)
    p.spawn("house", (15, 0, 1), 90)
    p.light((0, 6.6, 0), "#FFC98A", 3, 14, far=160)
    p.view("outside", (-27, 15, -45), (1, 1.5, 2), 62)
    p.view("yard", (-4.6, 1.75, -7.4), (6, 4, 9), 86)
    q = ry(45)
    p.view("glass", q @ np.array([0.2, 1.7, 11.0]), q @ np.array([-0.3, 1.2, 22]), 84)
    return p


def house(p):
    d, o = DOORS["dray"][:2], DOORS["patch"][:2]
    x2 = HX1 + 1
    room(p, "calloway", HX0, HX1, -4, 4, doors={("x-", 2): o, ("x+", -2): d})
    room(p, "dray", x2, x2 + 8, -4, 4, doors={("x-", -2): d})
    m = Mesh()
    pl.clad(m, HX0, x2 + 8, -4, 4, 0, 4.5, 51, zone=1, openings=[("x-", 2, 2.2, 2.6)])
    m.prism(PAINT, [(-0.8, -4.6), (-0.8, 4.6), (2.0, 4.2), (2.0, -4.2)], 0.12, (HX0 - 2.2, 3.05, 0), color=paint(ORANGE))  # porch roof
    for z in (-4.2, 4.2):
        m.beam("timber", (HX0 - 2.7, 0, z), (HX0 - 2.7, 3.05, z), 0.14)
        m.collide((0.26, 3, 0.26), (HX0 - 2.7, 1.5, z))
    m.cyl("rust", 0.17, 2.6, (HX0 + 10.6, 4, 2.6), seg=10)
    p.own_mesh("house_shell", m)
    p.put("pr_bench", (HX0 - 1.0, 0, -1.6), 90, tint="#D8C8A8")
    p.put("pw_collar", (HX1 + 0.5, 0, -2), 90)
    leaf(p, "door_house", "patch", (HX0, 0, 2), 90, 1.6)
    leaf(p, "door_bedroom", "dray", (HX1, 0, -2), -90, 1.0)
    p.put("pw_galley", (13.4, 0, -3.6))
    p.put("pw_table", (15.6, 0, 0.8), 20)
    p.put("pl_stove", (20.6, 0, 2.6), 215, scale=0.75)
    p.put("pw_shelf", (18.0, 0, 3.6), 180)
    p.put("pr_locker", (18.2, 0, -3.7), tint=ORANGE)
    p.point("term_farm", "terminal", (13.4, 0, -2.6), 1.6, label="Hot food")
    r = Mesh()
    r.cyl("cloth", 1.9, 0.012, (15.6, 0.003, 0.8), seg=30, color="#5E2E28")
    r.cyl("cloth", 1.5, 0.014, (15.6, 0.003, 0.8), seg=30, color="#8A6A3A")
    r.box("cloth", (3, 0.01, 2.2), (27, 0.006, 0.6), bevel=0, color="#3A4A3E")
    p.own_mesh("rugs", r)
    for i, (x, z, yaw) in enumerate(((24.6, 3.4, 180), (29.4, 3.4, 180), (29.4, -3.4, 0))):
        p.put("pw_bunk", (x, 0, z), yaw)
        p.point(f"bed_{i + 1}", "bed", (x, 0, z - np.sign(z)), 1.5, label="Sleep")
    p.put("pw_lamps", (16, 3.6, 0), 6, scale=(1.6, 1, 1), solid=False)
    p.light((15, 3.2, 0), "#FFC98A", 2.6, 9, shadow=True, far=60)
    p.light((27, 3.2, 0), "#FFC98A", 1.8, 8, far=60)
    p.light((HX0 - 1.5, 2.7, 0), "#FFC98A", 1.2, 6, far=100)
    p.probe((16, 2, 0), (12, 4, 8), "#B09A80", 0.7)
    p.probe((27, 2, 0), (8, 4, 8), "#B5AFA6", 0.65)
    p.volume("interior_house", "interior", (20.5, 2, 0), (21.6, 4.4, 8.6))
    p.view("house", (11.0, 1.7, 3.3), (18, 1.2, -1.8), 86)


def store(p):
    h = DOORS["harrow"][:2]
    room(p, "reef", -HX1, -HX0, -4, 4, doors={("x+", 2): h})
    m = Mesh()
    pl.clad(m, -HX1, -HX0, -4, 4, 0, 4.5, 52, zone=4, openings=[("x+", 2, 2.6, 3.1)])
    pl.board(m, "COLD STORE", (-HX0 + 0.66, 3.75, -1.9), 90, 0.42, back=CREAM, ink=GREEN, seed=6)
    p.own_mesh("store_shell", m)
    leaf(p, "door_store", "harrow", (-HX0, 0, 2), -90, 2.2, up=True)
    p.put("pw_stall", (-HX0 + 1.9, 0, -2.4), 90, tint="#E0E6CC")
    p.point("term_market", "terminal", (-HX0 + 3.1, 0, -2.4), 1.5, label="Buy and sell food")
    colors = ("green", "white", "orange", "teal")
    for i in range(5):
        for y in range(1 + (i * 2) % 3 % 2 + 1):
            p.put(f"pr_crate_{colors[(i + y) % 4]}", (-21.2 + 1.45 * i, 1.25 * y, -3.2), 3 * y)
    for i in range(3):
        p.put("pw_shelf", (-21.0 + 2.6 * i, 0, 3.6), 180)
    p.put("pr_drum", (-13.2, 0, 3.4), tint="#8FA07A")
    p.volume("drop_food", "job", (-18.4, 0.9, 0.3), (3, 1.8, 2.4))
    p.light((-16, 3.3, 0), "#DCE8FF", 2.4, 9, far=60)
    p.probe((-16, 2, 0), (12, 4, 8), "#8FA0A8", 0.7)
    p.volume("interior_store", "interior", (-16, 2, 0), (12.6, 4.4, 8.6))
    p.view("store", (-11.0, 1.7, 1.2), (-19, 1.2, -1.2), 86)
