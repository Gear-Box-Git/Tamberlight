"""Tall Story: relay on a crater rim on Hale. Three hulls stood on end, with a floor in each and a stair between.

Frame: origin on the ground floor in the middle, door at +Z towards the pad.
"""
import numpy as np

from ..kit.drift import DUST, lie
from ..kit.mesh import Mesh, align_y, rx, ry
from ..kit.place import Place
from ..kits import patchwork as pw, patchwork_land as pl, props_patchwork as sv
from ..kits.patchwork import CREAM, DOORS, GREEN, ORANGE, PAINT, hand, leaf, paint, room, stairs_for
from ..kits.station import KIT as STATION

SITE = dict(body=4, lat=-48.988, lon=75.166, heading=180.0, radius=51.0, type="relay")
H = 4.4           # floor to floor
RUN = 5.75
LEVELS = ("patch", "calloway", "volt")
DIRT = dict(mat="apron_dry", color=0.8)


def build():
    p = Place("tall_story", [pw.KIT, pw.GOODS, pl.KIT, STATION])
    g = Mesh()
    pl.footing(g, [(-10, 10, -10, 11), (-13, 13, 11, 37)], holes=[(-4, 4, -4, 4)], over=lie(p, DUST), **DIRT)
    pl.ramp(g, 0, 37, 0, 6, **DIRT)
    pl.ramp(g, -10, 0, -90, 4, **DIRT)
    pl.pad(p, g, "pad_1", 0, 24, 10)
    p.own_mesh("ground", g)
    m = Mesh()
    top = H * 3
    pl.drum(m, 6.45, -0.6, H - 0.2, 21, cuts=[((0.4, -2, 3), (3.6, 3.1, 9))], windows=0.12, facets=20)
    pl.drum(m, 6.2, H - 0.2, 2 * H - 0.2, 35, windows=0.3)
    pl.drum(m, 6.45, 2 * H - 0.2, top - 0.1, 47, windows=0.22)
    for y, r, mat in ((H - 0.2, 6.75, "yellow"), (2 * H - 0.2, 6.75, "rust"), (top - 0.1, 6.8, "yellow")):
        m.lathe(mat, [(r - 0.6, -0.25), (r, -0.25), (r, 0.25), (r - 0.6, 0.25)], (0, y, 0), seg=56)
    pl.porch(m, (2, 0, 4.0), 0, 2.9)
    for a in range(3):  # guy wires
        d = ry(120 * a + 60)
        foot = d @ np.array([9.3, 0, 0])
        m.rod("black", foot + [0, 0.85, 0], d @ np.array([0.78, 26.6, 0]), 0.03, seg=8)
        m.rod("black", foot + [0, 0.85, 0], d @ np.array([6.7, 13.3, 0]), 0.03, seg=8)
        m.box("concrete", (1.3, 0.7, 1.3), foot + [0, 0.35, 0], d, bevel=0.05, solid=True)
        m.box("steel_dark", (0.5, 0.03, 0.3), foot + [0, 0.715, 0], d, bevel=0.004)
        for x in (-0.12, 0.12):  # anchor eye and bolts
            m.box("steel", (0.03, 0.26, 0.14), foot + d @ np.array([x - 0.05, 0.84, 0]), d, bevel=0.004)
            for z in (-0.11, 0.11):
                sv.bolt(m, foot + d @ np.array([x * 1.7, 0.73, z]), d, 0.018)
    m.box(PAINT, (1.7, 10.4, 0.1), (-2.6, 8.2, 6.9), bevel=0.02, color=paint("#1F4A38"))
    for y in (4.4, 8.8, 12.6):
        m.box("steel_dark", (0.2, 0.2, 1.6), (-2.6, y, 6.1), bevel=0)
    for k, c in enumerate("TALL STORY"):
        hand(m, c, 0.8, (-2.6, 12.35 - 0.98 * k, 6.95), seed=8 + k, color=CREAM if k < 4 else ORANGE)
    p.own_mesh("tower", m)

    f = Mesh()
    side = lambda n: -1 if n % 2 == 0 else 1  # stair n climbs on this side, towards side * Z
    for n, donor in enumerate(LEVELS):
        y = H * n
        s_up, s_dn = side(n), side(n - 1)
        doors = {("z+", 2): DOORS["patch"][:2]} if n == 0 else {}
        room(p, donor, -4, 4, -4, 4, y=y, doors=doors, no_ceiling={(2 * s_up, -2), (2 * s_up, 2)},
             no_floor={(2 * s_dn, -2), (2 * s_dn, 2)} if n else ())
        # stair up, with the hole over it
        q = ry(0 if s_up < 0 else 180)
        f.merge(stairs_for(H, RUN), np.array([s_up * 3.35, y, -s_up * RUN / 2]), q)
        hx = sorted((s_up * 2.72, s_up * 3.98))
        hz = sorted((-s_up * 0.7, s_up * (RUN / 2)))
        half = sorted((0, s_up * 4))
        pl.holed_floor(f, y + 4.1, *half, -4, 4, *hx, *hz, t=0.1, color=paint("#8B8578"))
        if n < 2:
            pl.holed_floor(f, y + H, *half, -4, 4, *hx, *hz)
        else:
            pl.holed_floor(f, y + H, -4.6, 4.6, -4.6, 4.6, *hx, *hz, color=paint("#6E6A62"))
        x = s_up * 2.6
        pl.rail(f, (x, y + H, hz[0]), (x, y + H, hz[1]))
        e = -s_up * 0.78
        pl.rail(f, (x, y + H, e), (s_up * 3.9, y + H, e))
    for a in range(4):
        q = ry(90 * a)
        arc = [(6.25 * np.sin(t), 6.25 * np.cos(t)) for t in np.linspace(-0.745, 0.745, 15)]  # plate from the square deck to the round hull
        f.prism(PAINT, arc, 0.3, (0, top - 0.3, 0), q, color=paint("#5E5A53"))
        for z0, z1, w in ((4.6, 5.6, 3.8), (5.6, 6.2, 2.7), (6.2, 6.7, 1.1)):  # out to the rim of the hull
            f.collide((2 * w, 0.3, z1 - z0), q @ np.array([0, top - 0.15, (z0 + z1) / 2]), q)
        pl.rail(f, q @ np.array([-4.5, top, 4.5]), q @ np.array([4.5, top, 4.5]))
    sv.stool(f, (0.6, 2 * H, -2.3), 20, ORANGE)  # at the relay desk
    p.own_mesh("floors", f)
    leaf(p, "door_foot", "patch", (2, 0, 4), 180, 1.8)

    # ground: power. middle: somebody's cabin. top: the radio room.
    p.put("pw_reactor", (1.9, 0, -2.2), scale=0.8)
    p.put("pr_workbench", (0.4, 0, -3.5))
    p.put("pr_drum", (3.5, 0, 0.4))
    p.point("term_power", "terminal", (0.4, 0, -2.6), 1.6, label="Relay power")
    p.put("pw_bunk", (0.6, H, 3.5), 180)
    p.point("bed_1", "bed", (0.6, H, 2.6), 1.5, label="Sleep")
    p.put("pw_table", (0.5, H, -0.6), 15, scale=(0.85, 1, 0.85))
    p.put("pw_galley", (-3.645, H, 2.4), 90, scale=(0.8, 1, 1))
    p.put("pr_locker", (-1.0, H, 3.7), 180)
    p.put("pl_radio_rack", (3.65, 2 * H, -1.7), -90)
    p.put("pl_radio_rack", (3.65, 2 * H, -3.1), -90, tint="#D8C8B0")
    p.put("pl_radio_rack", (0.4, 2 * H, 3.65), 180)
    p.put("pw_console_relay", (0.6, 2 * H, -3.5))
    p.point("term_relay", "terminal", (0.6, 2 * H, -2.5), 1.6, label="Relay traffic")
    p.point("seat_relay", "seat", (0.6, 2 * H, -2.3), 1.3)
    # roof: mast and dishes pointing at three different things
    mast = Mesh()
    t = pw.lattice(Mesh(), 0.7, 14, chord=0.14, web=0.08, bays=8, seed=9, solid=False)
    mast.merge(t, (0, top + 7, 0), rx(-90))
    mast.collide((1.6, 14, 1.6), (0, top + 7, 0))
    mast.sphere("lamp_red", 0.24, (0, top + 14.48, 0), seg=20, rings=12)
    mast.box("steel_dark", (1.45, 0.06, 1.45), (0, top + 14.05, 0), bevel=0.01)
    mast.cyl("steel_dark", 0.14, 0.2, (0, top + 14.08, 0), seg=20)
    for s in (-1, 1):  # feet
        for z in (-1, 1):
            mast.box("steel_dark", (0.4, 0.04, 0.4), (s * 0.7, top + 0.02, z * 0.7), bevel=0.006)
            for a in (-0.14, 0.14):
                sv.bolt(mast, (s * 0.7 + a, top + 0.04, z * 0.7 + a), r=0.02)
    for y, yaw in ((top + 9.5, 20), (top + 11.5, 140), (top + 8, 250)):
        mast.box(PAINT, (0.3, 1.8, 0.5), ry(yaw) @ np.array([0.95, 0, 0]) + [0, y, 0], ry(yaw), bevel=0.02, color=paint(GREEN))
        for e in (-0.6, 0.6):
            mast.box("steel_dark", (0.4, 0.08, 0.3), ry(yaw) @ np.array([0.72, 0, 0]) + [0, y + e, 0], ry(yaw), bevel=0.006)
    p.own_mesh("mast", mast)
    for y, yaw, k in ((top + 5.0, 0, 0.75), (top + 7.0, 120, 0.6), (top + 4.2, 240, 0.95)):
        d = ry(yaw) @ np.array([1.0, 0.25, 0])
        p.put("ex_dish", ry(yaw) @ np.array([0.7, 0, 0]) + [0, y, 0], rot=align_y(d), scale=k, solid=False)
    w = Mesh()
    for x in (-4.6, -1.0, 2.6):  # trestles under the borrowed solar wing's spar
        for s in (-1, 1):
            w.beam("steel_dark", (x, 0.02, -8.2 + s * 0.6), (x, 2.02, -8.2 + s * 0.05), 0.08)
            w.box("steel", (0.3, 0.03, 0.3), (x, 0.015, -8.2 + s * 0.6), bevel=0.004)
        w.box("yellow", (0.16, 0.08, 0.4), (x, 1.99, -8.2), bevel=0.01)
        w.collide((0.16, 2.0, 0.9), (x, 1.0, -8.2))
    w.box("steel_dark", (0.3, 0.44, 0.22), (-4.6, 1.2, -7.85), bevel=0.02)  # junction box, and its cable into the tower
    w.tube("black", [(-4.6, 1.0, -7.85), (-4.6, 0.3, -7.7), (-4.3, 0.05, -7.2), (-3.4, 0.05, -6.4), (-3.1, 0.12, -5.5)], 0.025, seg=10)
    p.own_mesh("trestles", w)
    p.put("ex_solar_wing", (-5.2, 2.15, -8.2), rot=rx(52), scale=(0.34, 1, 0.6))
    for x, z, c in ((-7.6, 8.4, "teal"), (-7.6, 6.9, "orange"), (7.8, 8.8, "green")):
        p.put(f"pr_crate_{c}", (x, 0, z), 5)

    p.spawn("pad", (0, 0, 20), 0)
    p.spawn("cabin", (-2, H, -1), 0)
    for n, (c, e) in enumerate((("#FFB070", 2.4), ("#FFC98A", 2.4), ("#CFE0FF", 4.5))):
        p.light((0, H * n + 3.4, 0.4), c, e, 8, shadow=n == 1, far=50)
        p.probe((0, H * n + 2, 0), (8, 4, 8), ("#A08C74", "#B09A80", "#A4ACBC")[n], (0.7, 0.7, 1.5)[n])
        p.volume(f"interior_{n + 1}", "interior", (0, H * n + 2, 0), (8.6, 4.4, 8.6))
    for x, z in ((-3.0, -3.0), (3.0, 2.6)):  # the far corners of the radio room
        p.light((x, 2 * H + 2.9, z), "#FFD9A8", 2.4, 6, far=40)
    p.light((2, 3.2, 8.2), "#FFC98A", 2.0, 9, far=120)
    p.light((-2.6, 13.8, 9.2), "#FFE2BC", 6, 14, far=200)
    p.view("outside", (-22, 7, 30), (0, 12, 0), 74)
    p.view("power", (-1.2, 1.7, 3.4), (1.2, 1.3, -3), 86)
    p.view("cabin", (-3.0, H + 1.7, 3.4), (1.6, H + 1.1, -3), 86)
    p.view("radio", (-3.4, 2 * H + 1.7, 3.3), (2.4, 2 * H + 1.3, -2.4), 86)
    p.view("roof", (3.9, top + 1.7, 3.9), (-3, top + 2.4, -4), 80)
    return p
