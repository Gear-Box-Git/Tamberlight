"""Second Crop: a farm under old cockpit glass. Eight things stand in a ring round a water tower, and five are green.

Frame: origin under the tower. Path to the gate and pad at -Z, house at +X, cold store at -X.
"""
import numpy as np

from ..kit import borrow
from ..kit.drift import SAND, lie, tongues
from ..kit.mesh import Mesh, rx, ry, rz
from ..kit.place import Place
from ..kits import patchwork as pw, patchwork_land as pl, props_burrow as pb, props_lantern as L, props_patchwork as sv
from ..kits.patchwork import BONE, CREAM, DOORS, GREEN, ORANGE, PAINT, SAGE, hand, leaf, paint, room
from ..kits.station import KIT as STATION

SITE = dict(body=2, lat=-1.783, lon=60.123, heading=180.0, radius=62.0, type="farm")
DIRT = dict(mat="apron_dry", color="#B98E6C")
HOUSES = ((0, "greens"), (45, "red"), (-45, "corn"), (135, "gold"), (-135, "peppers"))
HX0, HX1 = 10.0, 22.0
WALL_IN = HX1 + 9 - 0.004  # face of the bunk room's end wall


def build():
    p = Place("second_crop", [pw.KIT, pw.GOODS, pl.KIT, STATION])
    g = Mesh()
    holes = [(HX0, HX1, -4, 4), (HX1 + 1, HX1 + 9, -4, 4), (-HX1, -HX0, -4, 4)]
    pl.footing(g, [(-28, 34, -23, 29), (-13, 13, -48, -23)], holes=holes, over=lie(p, SAND), **DIRT)
    pl.ramp(g, 0, -48, 180, 8, **DIRT)
    pl.ramp(g, -28, -10, -90, 5, **DIRT)
    pl.pad(p, g, "pad_1", 0, -36, 10)
    tongues(g, (-13, 13, -47, -24), 5, 82, **lie(p, SAND))
    # raked paths
    ring = lambda r: [(r * np.cos(t), r * np.sin(t)) for t in np.linspace(0, 2 * np.pi, 40, endpoint=False)]
    g.prism("concrete", ring(8.6), 0.0, (0, 0.012, 0), holes=[ring(6.2)], bottom=False, color=0.9)
    g.prism("concrete", [(-1.6, -23), (1.6, -23), (1.6, -8.4), (-1.6, -8.4)], 0.0, (0, 0.018, 0), bottom=False, color=0.9)
    p.own_mesh("ground", g)
    p.put("pl_water_tower", (0, 0, 0), 45)
    m = Mesh()
    for i, c in enumerate("SECOND CROP"):  # painted round the belly of the tank
        if c != " ":
            q = ry(180 + 12.5 * (i - 5))
            t = q @ rx(-14)  # leaning back with the curve
            hand(m, c, 0.8, np.array([0, 9.86, 0]) + q @ np.array([0, 0, 2.89]) + t @ np.array([0, -0.4, 0]), t, color=GREEN, seed=2 + i, depth=0.05)
    p.own_mesh("tower_name", m)

    n = 0
    for a, crop in HOUSES:
        q = ry(a)
        m, t = Mesh(), Mesh()
        d = DOORS["patch"][:2]
        c = paint([SAGE, ORANGE, BONE][n % 3])
        pl.gable(t, 3.08, 10, d, color=c, t=0.16)
        for way in (-1, 1):
            pl.gable_plates(t, 3.08, 10 + way * 0.08, d, 40 + 2 * n + way, way, color=c, mat=PAINT, edge=0.15, t=0.007)
            pl.door_trim(t, 10 + way * 0.08, d, way)
        pl.gable(t, 3.08, 26, None, mat="glass", t=0.05)
        for z in (10, 26):
            t.tube("white", [(3.05 * np.cos(u), 3.05 * np.sin(u), z) for u in np.linspace(0, np.pi, 33)], 0.09, seg=10)
        for x in (-1.5, 0, 1.5):
            t.box("white", (0.08, np.sqrt(9.3 - x * x), 0.08), (x, np.sqrt(9.3 - x * x) / 2, 26), bevel=0)
        hand(t, ("GREENS", "TOMS", "CORN", "SQUASH", "PEPPERS")[n], 0.32, (0, 2.56, 9.911), ry(180), seed=10 + n)
        t.box("rust", (6.1, 0.1, 0.08), (0, 0.05, 26), bevel=0.01)
        t.tube("teal", [(0, 2.8, z) for z in np.linspace(10.05, 25.99, 9)], 0.03, seg=12)
        for z in (12, 14, 16, 18, 20, 22, 24):  # hangers
            t.rod("steel_dark", (0, 2.8, z), (0, 2.96, z), 0.006, seg=6)
        for z in (13, 18, 23):
            t.box("steel_dark", (0.16, 0.07, 1.3), (0, 2.735, z), bevel=0.01)
            t.box("lamp_cool", (0.1, 0.012, 1.2), (0, 2.696, z), bevel=0)
        for s in (-1, 1):  # water down to the beds
            for z in (15.9, 20.5):
                t.tube("plastic", sv.smooth_path([(0, 2.8, z), (s * 0.5, 2.74, z), (s * 1.55, 2.48, z), (s * 2.6, 1.5, z), (s * 2.93, 0.75, z), (s * 2.93, 0.4, z), (s * 2.45, 0.42, z)], 5), 0.014, 8, color="#1D1D1E")
        m.merge(t, (0, 0, 0), q)
        p.own_mesh(f"glasshouse_{n + 1}", m)
        for i in range(4):
            p.put("pl_glass_4", q @ np.array([0, 0, 12 + 4 * i]), a)
        for i in range(3):
            for s in (-1, 1):
                kind = crop if (i + (s > 0) + n) % 4 else "greens"
                p.put(f"pl_bed_{kind}", q @ np.array([s * 1.75, 0, 13.6 + 4.6 * i]), a + (0 if s > 0 else 180), tint=0.85 + 0.05 * ((i * 3 + n) % 4))
        n += 1
        leaf(p, f"door_glass_{n}", "patch", q @ np.array([0, 0, 10.2]), a, 1.6, swing=True)
        p.point(f"job_tend_{n}", "terminal", q @ np.array([0, 0, 18]), 1.6, label="Tend the beds")
        p.light(q @ np.array([0, 2.4, 18]), "#E8F0D8", 1.6, 8, far=90)

    house(p)
    store(p)
    # gate, pump, and the hired hand
    w = Mesh()
    for s in (-1, 1):
        w.beam("rust", (s * 3.2, 0, -22.4), (s * 2.85, 6.0, -22.3), 0.35, 0.4)
        w.collide((0.5, 5, 0.6), (s * 3.1, 2.5, -22.4))
    w.prism(PAINT, [(-4.6, -5.0), (4.2, -5.3), (3.6, -6.5), (-3.9, -6.3)], 0.12, (0, 0, -22.6), rx(90), color=paint(GREEN))
    hand(w, "SECOND CROP", 0.75, (-0.1, 5.35, -22.6), ry(180), seed=3)
    x, z = 7.2, 24.5  # scarecrow in a dead man's pressure suit
    w.beam("timber", (x, -0.3, z + 0.1), (x, 2.2, z + 0.1), 0.08)
    w.beam("timber", (x - 0.24, 1.78, z + 0.04), (x + 0.24, 1.8, z + 0.04), 0.05)
    w.merge(borrow.garment(dye="#B07A3A"), (x, 1.92, z + 0.03))
    w.merge(borrow.gear("armour/ostrell_light_helmet"), (x, 0.365, z + 0.02))
    for s in (-1, 1):  # sleeves tied off, straw coming out of the cuffs
        for k in range(9):
            a = 0.7 * k
            w.rod("timber_pale", (x + s * 0.28, 1.45, z - 0.02), (x + s * 0.29 + 0.05 * np.cos(a), 1.23, z - 0.02 + 0.05 * np.sin(a)), 0.004, seg=4, color=(1.0, 0.8, 0.35))
            w.rod("timber_pale", (x + s * 0.1, 0.62, z), (x + s * 0.1 + 0.05 * np.cos(a), 0.34, z + 0.05 * np.sin(a)), 0.004, seg=4, color=(1.0, 0.8, 0.35))
    w.collide((0.6, 2.0, 0.4), (x, 1.0, z))
    p.own_mesh("gate", w)
    p.put("pl_wind_pump", (-24, 0, 20), 190)
    p.put("pl_wind_pump", (29, 0, -17), 170, scale=0.85)
    p.put("pl_rover", (6.4, 0, -20.0), 190, tint="#B9C2A4")
    p.put("pw_job_board", (-4.8, 0, -21.6), 180)
    p.point("term_jobs", "terminal", (-4.8, 0, -22.6), 1.8, label="Farm work")
    for x, z in ((-7.2, -5.6), (-7.9, -4.9), (8.3, -4.3)):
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
    sv.chimney(m, (HX0 + 10.6, 0, 2.6), 4.52, 6.3, 0.143)
    sv.flue(m, (HX0 + 10.6, 0, 2.6), 1.48, 4.0, 0.143)
    p.own_mesh("house_shell", m)
    p.put("pr_bench", (HX0 - 1.0, 0, -1.6), 90, tint="#D8C8A8")
    p.put("pw_collar", (HX1 + 0.5, 0, -2), 90)
    leaf(p, "door_house", "patch", (HX0, 0, 2), 90, 1.6)
    leaf(p, "door_bedroom", "dray", (HX1, 0, -2), -90, 1.0)
    p.put("pw_galley", (13.4, 0, -3.6))
    p.put("pw_table", (15.6, 0, 0.8), 20)
    p.put("pl_stove", (20.6, 0, 2.6), 215, scale=0.75)
    p.put("pw_shelf_food", (18.0, 0, 3.6), 180)
    p.put("pr_locker", (18.2, 0, -3.7), tint=ORANGE)
    p.point("term_farm", "terminal", (13.4, 0, -2.6), 1.6, label="Hot food")
    r = Mesh()
    r.cyl("cloth", 1.9, 0.012, (15.6, 0.003, 0.8), seg=48, color="#5E2E28")
    r.cyl("cloth", 1.5, 0.02, (15.6, 0.003, 0.8), seg=48, color="#8A6A3A")
    r.box("cloth", (3, 0.01, 2.2), (27, 0.006, 0.6), bevel=0, color="#3A4A3E")
    p.own_mesh("rugs", r)
    for i, (x, z, yaw) in enumerate(((24.6, 3.4, 180), (29.4, 3.4, 180), (29.4, -3.4, 0))):
        p.put("pw_bunk_b" if i == 1 else "pw_bunk", (x, 0, z), yaw)
        p.point(f"bed_{i + 1}", "bed", (x, 0, z - np.sign(z)), 1.5, label="Sleep")
    bunk_room(p)
    p.own_mesh("lamps", sv.lamp_string(Mesh(), (HX0 + 0.07, 3.75, -0.4), (HX1 - 0.07, 3.75, 0.5), 0.45, 0.7, 5, ((1, 0, 0), (-1, 0, 0))), far=60)
    p.light((15, 3.2, -1.8), "#FFC98A", 2.6, 9, shadow=True, far=60)
    p.light((27, 3.2, 0), "#FFC98A", 1.8, 8, far=60)
    p.light((HX0 - 1.5, 2.7, 0), "#FFC98A", 1.2, 6, far=100)
    p.probe((16, 2, 0), (12, 4, 8), "#B09A80", 0.7)
    p.probe((27, 2, 0), (8, 4, 8), "#B5AFA6", 0.65)
    p.volume("interior_house", "interior", (20.5, 2, 0), (21.6, 4.4, 8.6))
    p.view("house", (11.0, 1.7, 3.3), (18, 1.2, -1.8), 86)


def bunk_room(p):
    """What the farm's hands have brought in: curtains to draw, a table, posters, green things and somewhere for boots."""
    m = Mesh()
    for i, (x, z, c) in enumerate(((24.6, 2.78, "#8A3B2A"), (29.4, 2.78, "#5E6E4E"), (29.4, -2.78, "#4C5A70"))):
        s = 1 if z > 0 else -1
        sv.curtain(m, (x + 0.1, 2.5, z), (x + 1.08, 2.5, z), 2.15, c, i, up=3.9 - 2.5)
        sv.crate_box(m, (x - 1.3, 0, 3.66 * s), 90, (0.42, 0.3, 0.36), fill=("#A9402C", "#C8A23A") if i == 1 else None, seed=i + 3)
    p.put("pw_table", (26.9, 0, 0.5), 35, scale=0.82)
    p.put("pr_locker", (25.6, 0, -3.68)).put("pr_locker", (26.84, 0, -3.68))
    for i, (x, z, c) in enumerate(((24.6, 1.75, "#8A3B2A"), (29.4, 1.75, "#5E6E4E"), (29.4, -1.75, "#4C5A70"))):      # something warm to step out on
        L.rug(m, (x, 0.002, z), (3, -4, 5)[i], 1.5, 0.72, c, seed=i)
    # by the door, above the boots: work clothes on a rail
    m.box("timber", (0.022, 0.1, 1.5), (23.071, 1.86, 0.1), bevel=0.004, color=0.85)
    for i, z in enumerate((-0.5, -0.1, 0.3, 0.7)):
        m.rod("steel_dark", (23.08, 1.87, z), (23.16, 1.89, z), 0.008, seg=8, caps=True)
        if i != 2:
            m.merge(borrow.garment(dye=("#8A5A34", "", "", "#5E6E4E")[i] or "#4C5A66", part="jacket" if i else "coverall"), (23.15, 1.86, z), ry(-90))
    for i, z in enumerate((-0.62, -0.28, 0.1, 0.62)):
        L.boot_pair(m, (23.3, 0.008, z), (82, 96, 88, 70)[i], i, tall=(0.2, 0, 0.2, 0.14)[i])
    m.box("rubber", (0.42, 0.008, 1.7), (23.3, 0.004, 0.0), bevel=0)
    m.printed("patchwork", "w_teach", at=(28.5, 1.5, -3.9), rot=ry(0), hold="tape", pins=7)
    for i, (x, z, r) in enumerate(((30.45, 1.4, 0.26), (30.5, 0.3, 0.22), (23.55, 1.5, 0.28))):
        pb.planter(m, (x, 0, z), 70 * i, r, 0.4, 0.66, i + 3, 24, ("#A65E3C", "#5E6E4E", "#C9B295")[i])
        m.collide((2 * r, 0.9, 2 * r), (x, 0.45, z))
    for i, (z, n) in enumerate(((-1.5, "w_music"), (-1.14, "w_kid"), (-0.76, "w_teach"), (-0.4, "w_paint"))):
        m.printed("patchwork", n, at=(WALL_IN, 1.66 + 0.05 * (-1) ** i, z), rot=ry(-90) @ rz((-3, 2, -1, 4)[i]), hold=("two", "tape", "one", "four")[i], pins=i)
    hand(m, "BOOTS OFF. IT IS ALL MUD.", 0.19, (23.06, 2.62, -1.2), ry(90), color=GREEN, seed=9)
    sv.lamp_string(m, (23.08, 3.7, 2.2), (30.92, 3.7, -2.0), 0.5, 0.7, 8, ((1, 0, 0), (-1, 0, 0)))
    p.own_mesh("bunk_room", m, far=60)


def store(p):
    h = DOORS["harrow"][:2]
    room(p, "reef", -HX1, -HX0, -4, 4, doors={("x+", 2): h})
    m = Mesh()
    pl.clad(m, -HX1, -HX0, -4, 4, 0, 4.5, 52, zone=4, openings=[("x+", 2, 2.6, 3.1)])
    pl.board(m, "COLD STORE", (-HX0 + 0.66, 3.75, -1.9), 90, 0.42, back=CREAM, ink=GREEN, seed=6, gap=0.09)
    p.own_mesh("store_shell", m)
    leaf(p, "door_store", "harrow", (-HX0, 0, 2), -90, 2.2, up=True)
    p.put("pw_stall_food", (-HX0 + 1.9, 0, -2.4), 90, tint="#E0E6CC")
    p.point("term_market", "terminal", (-HX0 + 3.1, 0, -2.4), 1.5, label="Buy and sell food")
    colors = ("green", "white", "orange", "teal")
    for i in range(5):
        for y in range(1 + (i * 2) % 3 % 2 + 1):
            p.put(f"pr_crate_{colors[(i + y) % 4]}", (-21.2 + 1.45 * i, 1.25 * y, -3.2), 3 * y)
    for i in range(3):
        p.put(("pw_shelf_food", "pw_shelf_c", "pw_shelf_food")[i], (-21.0 + 2.6 * i, 0, 3.6), 180)
    p.put("pr_drum", (-13.2, 0, 3.4), tint="#8FA07A")
    p.volume("drop_food", "job", (-18.4, 0.9, 0.3), (3, 1.8, 2.4))
    p.light((-16, 3.3, 0), "#DCE8FF", 2.4, 9, far=60)
    p.probe((-16, 2, 0), (12, 4, 8), "#8FA0A8", 0.7)
    p.volume("interior_store", "interior", (-16, 2, 0), (12.6, 4.4, 8.6))
    p.view("store", (-11.0, 1.7, 1.2), (-19, 1.2, -1.2), 86)
