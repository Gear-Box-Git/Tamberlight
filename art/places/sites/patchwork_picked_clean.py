"""Picked Clean: scrapyard on Oru's salt. Ships come here to stop being ships.

Frame: origin on the middle of the main aisle. Pad outside the fence at -X, office hull at +X.
"""
import numpy as np

from ..kit.drift import SALT as WHITE, lie, tongues
from ..kit.mesh import Mesh, rx, ry
from ..kit.place import Place
from ..kits import patchwork as pw, patchwork_land as pl, props_patchwork as sv
from ..kits.patchwork import CREAM, DOORS, GREEN, GREY, ORANGE, PAINT, leaf, paint, room
from ..kits.station import KIT as STATION

SITE = dict(body=2, lat=34.987, lon=151.874, heading=180.0, radius=58.0, type="scrapyard")
W, E, N = -14.0, 38.0, 30.0        # fence
HX, HR, HY = 30.0, 6.3, 0.9        # office hull
SALT = dict(mat="apron_dry", color=1.0)
LOOK = 20.0                        # crane platform
CX, CZ = 8.0, 17.0


def build():
    p = Place("picked_clean", [pw.KIT, pw.GOODS, pl.KIT, STATION])
    g = Mesh()
    pl.footing(g, [(-44, 40, -32, 32)], holes=[(HX - 4, HX + 4, -23, -15), (HX - 4, HX + 4, -14, -2)], over=lie(p, WHITE), **SALT)
    pl.ramp(g, -44, 0, -90, 8, **SALT)
    pl.ramp(g, -28, 32, 0, 6, **SALT)
    pl.pad(p, g, "pad_1", -30, 0, 11, (28, 26, 28))
    tongues(g, (-43, -16, -22, 22), 7, 83, **lie(p, WHITE))
    # weighbridge across the gateway
    g.slab("steel", -13, -5, 0, 0.08, -2.2, 2.2, bevel=0.02, solid=True)
    for z in (-2.1, 2.1):
        g.slab("yellow", -13, -5, 0.08, 0.1, z - 0.12, z + 0.12, bevel=0)
    p.own_mesh("ground", g)
    # fence and gate
    for i in range(13):
        for z in (-N, N):
            p.put("pl_fence_4", (W + 2 + 4 * i, 0, z), 0 if z < 0 else 180)
    for i in range(15):
        z = -N + 2 + 4 * i
        p.put("pl_fence_4", (E, 0, z), -90)
        if abs(z) > 4:
            p.put("pl_fence_4", (W, 0, z), 90)
    m = Mesh()
    for s in (-1, 1):
        for x in (W - 0.4, W + 0.4):
            m.box("yellow", (0.3, 8, 0.3), (x, 4, s * 5.6), bevel=0.02)
        for k in range(6):
            m.beam("rust", (W - 0.4, 1.2 * k + 0.3, s * 5.6), (W + 0.4, 1.2 * k + 1.5, s * 5.6), 0.1)
        m.collide((1.1, 8, 0.4), (W, 4, s * 5.6))
        m.slab(PAINT, W - 0.1, W + 0.1, 0, 3, *sorted((s * 4.1, s * 5.5)), color=paint(GREEN))
        m.collide((0.3, 3, 1.7), (W, 1.5, s * 4.85))
    pl.board(m, "PICKED CLEAN", (W - 0.65, 7.3, 0), -90, 1.3, back=ORANGE, tilt=1.2, seed=3, gap=0.09)
    for y in (6.75, 7.85):  # rails across the gate that carry the name
        m.box("steel_dark", (0.12, 0.16, 11.5), (W - 0.55, y, 0), bevel=0.01)
        for s in (-1, 1):
            m.box("steel_dark", (0.05, 0.3, 0.34), (W - 0.57, y, s * 5.6), bevel=0.006)
    # board by the way in
    pl.board(m, "BRING YOUR OWN SPANNER", (W - 0.42, 1.9, 13.5), -90, 0.5, back=CREAM, ink=GREEN, seed=6, gap=0.34)
    p.own_mesh("gate", m)
    p.put("pw_job_board", (-16.5, 0, 7.6), -90)
    p.point("term_scale", "terminal", (-17.5, 0, 7.6), 1.8, label="Sell scrap by weight")

    # the main aisle runs under a row of stripped frames
    for i, x in enumerate((-2, 4.5, 11, 17.5)):
        p.put("pl_rib", (x, 0, 0), 90 + (0, 2, -3, 1)[i], scale=(1, (1, 0.9, 1.05, 0.85)[i], 1))
    rng = np.random.default_rng(5)
    for z, a, b in ((9.5, -10, 19), (22.5, -10, 2), (22.5, 14, 34), (26.6, -11, 34)):  # walls of crushed cubes
        x = a
        while x < b:
            if (x > 3.5 and x < 6.3 and z < 26) or rng.random() < 0.08:
                x += 1.8
                continue
            for y in range(int(rng.integers(1, 4 if z > 10 else 3))):
                p.put(f"pl_cube_{'abc'[rng.integers(3)]}", (x + rng.normal(0, 0.05), 1.57 * y, z + rng.normal(0, 0.06)), 90 * int(rng.integers(4)) + rng.normal(0, 3),
                      tint=0.8 + 0.25 * rng.random())
            x += 1.75
    p.put("pl_press", (24, 0, 12), 180)
    p.point("term_press", "terminal", (20.6, 0, 10.0), 1.8, label="Scrap press")
    p.put("pw_wreck_wedge", (2, 0.9, -20), 72)
    p.put("pw_wreck_shuttle", (33, 2.6, 14.5), 12)
    c = Mesh()
    for z in (-3.0, 4.8):
        pw.cradle(c, z, -2.6)
    p.own_mesh("cradles", Mesh().merge(c, (33, 2.6, 14.5), ry(12)))
    for x, z, yaw, k in ((17.5, -13, 20, 0.95), (17.0, -24.5, 200, 1.0), (-8, -10.5, 100, 0.7), (-9, -25, 300, 0.75)):
        p.put("pl_heap_big", (x, 0, z), yaw, scale=k)
    p.put("pw_engine_stand", (10.5, 0, -8.2), 30)
    p.put("pw_engine_stand", (-7, 0, 13.5), 170, tint="#C9C0B0")
    for x, z, n in ((20.5, 5.8, 5), (22.0, 5.4, 3), (21.0, 7.0, 2)):
        for i in range(n):
            p.put("pl_tyre", (x, 0.42 * i, z), 40 * i, tint=0.8)
    for x, z in ((-11.5, 6.6), (-11.6, 7.4), (22.3, -5.2), (22.0, -19)):
        p.put("pr_drum", (x, 0, z), tint=ORANGE if z > 0 else 1.0)

    # crane, with a look-out you can climb to
    p.put("pl_tower_crane", (CX, 0, CZ), 0)
    m = Mesh()
    m.slab("grating", CX - 2, CX + 2, LOOK - 0.12, LOOK, CZ - 4, CZ - 0.9, bevel=0, solid=True)
    for x in (-1.9, 1.9):
        m.beam("yellow", (CX + x, LOOK - 0.2, CZ - 3.9), (CX + x * 0.42, LOOK - 3, CZ - 0.8), 0.12)
        m.beam("yellow", (CX + x, LOOK - 0.18, CZ - 4), (CX + x, LOOK - 0.18, CZ - 0.9), 0.14)
        if x < 0:
            pl.rail(m, (CX + x, LOOK, CZ - 4), (CX + x, LOOK, CZ - 0.95))
    for a, b in ((-4, -3.62), (-1.38, -0.95)):  # the hoist's gate shuts the gap between
        pl.rail(m, (CX + 1.9, LOOK, CZ + a), (CX + 1.9, LOOK, CZ + b))
    for s in (-1, 1):
        pl.rail(m, (CX + s * 1.9, LOOK, CZ - 3.9), (CX + s * 0.55, LOOK, CZ - 3.9))
        pl.rail(m, (CX + s * 1.9, LOOK, CZ - 1.0), (CX + s * 0.9, LOOK, CZ - 1.0))
    m.merge(pw.ladder(Mesh(), LOOK + 1.0), (CX, 0, CZ - 4.12), ry(180))
    for y in range(4, 20, 4):  # ties back to the crane's leg
        for s in (-1, 1):
            m.beam("yellow", (CX + s * 0.25, y, CZ - 4.12), (CX + s * 0.75, y, CZ - 0.75), 0.06)
        m.beam("yellow", (CX - 0.33, y, CZ - 3.5), (CX + 0.6, y, CZ - 1.7), 0.04)
    for y in range(5, 20, 5):  # the hoist's near post, held to the mast
        m.beam("steel_dark", (CX + 3.1, y, CZ - 1.4), (CX + 0.8, y, CZ - 0.8), 0.08)
        for a, b in (((3.1, -3.74), (1.72, -3.74)), ((1.72, -3.78), (0.8, -0.8))):  # round the basket, not through it
            m.beam("steel_dark", (CX + a[0], y, CZ + a[1]), (CX + b[0], y, CZ + b[1]), 0.08)
    p.own_mesh("crane_platform", m)
    pl.hoist(p, "lift_crane", (CX + 3.1, 0, CZ - 2.5), LOOK, -90, 14.0)
    pl.climb(p, "ladder_crane", (CX, 0, CZ - 4.7), LOOK)
    p.points[-1]["travel"] = (0, LOOK, 2.2)

    office(p)
    p.spawn("pad", (-22, 0, 0), -90)
    p.spawn("yard", (-3, 0, 0), -90)
    p.light((W - 1.5, 6.0, 0), "#FFC98A", 3, 14, far=200)
    p.light((CX, 13, CZ - 6), "#FFE2BC", 7, 30, spot=60, aim=(0.2, -1, -0.5), far=220)
    p.view("outside", (-48, 9, -26), (6, 6, 2), 66)
    p.view("aisle", (-11.5, 1.75, 1.5), (14, 3.2, -0.5), 82)
    p.view("lookout", (CX - 1.0, LOOK + 1.7, CZ - 2.0), (16, 6, -14), 84)
    p.view("cubes", (4.8, 1.75, 6.2), (15, 3.5, 24), 82)
    return p


def office(p):
    x0, x1 = HX - 4, HX + 4
    o, h = DOORS["ostrell"][:2], DOORS["harrow"][:2]
    m = Mesh()
    cut = [((-99, -99, -99), (99, -0.2, 99))]
    pw.hull(m, HR, -24.5, -0.8, 77, cuts=cut, at=(HX, HY), windows=0.2)
    pw.dome(m, HR, -24.5, -1, 78, at=(HX, HY), depth=0.7)
    t = Mesh()
    pl.gable(t, HR + 0.25, 0, h, color=paint("#8B9384"), t=0.3, cy=HY)
    pl.gable_plates(t, HR + 0.25, 0.15, h, 61, 1, color=paint("#8B9384"), mat=PAINT, edge=0.15, t=0.007, cy=HY)
    pl.door_trim(t, 0.15, h, 1)
    m.merge(t, (HX, 0, -0.8))
    m.lathe("yellow", [(HR + 0.1, -0.3), (HR + 0.5, -0.3), (HR + 0.5, 0.3), (HR + 0.1, 0.3)], (HX, HY, -0.8), rx(90), seg=36)
    pl.porch(m, (HX, 0, -1.69), 0, 0.99, 2.7, 3.0)
    pl.board(m, "OFFICE", (HX, 5.2, -0.6), 0, 0.9, seed=8, gap=0.02)
    pw.hand(m, "ALL PRICES FINAL", 0.24, (HX, 3.6, -0.641), color=ORANGE, seed=9)
    for s in (-1, 1):  # what is left of the wings
        k = 1.0 if s < 0 else 0.42  # the right one is cut off short, inside the fence
        m.prism(PAINT, [(0, -20), (0, -11), (s * 3.2 * k, -11 - 2 * k), (s * 3.4 * k, -20 + 3 * k)][::s], 0.3, (HX + s * 5.9, 1.6, 0), color=paint(GREY))
        m.collide((3.2 * k, 0.3, 6.5), (HX + s * (5.9 + 1.6 * k), 1.75, -15.4))
        for z in (-18.6, -15.5, -12.4):  # spars left sticking out of the cut
            m.box("steel_dark", (0.5, 0.12, 0.1), (HX + s * (5.9 + 3.35 * k), 1.75, max(min(z, -13.3), -17.0) if s < 0 else z + 0.0), bevel=0.01)
            m.beam("steel", (HX + s * 6.0, 0.35, z), (HX + s * (5.9 + 1.9 * k), 1.62, max(min(z, -12.9), -17.4)), 0.12)
    for y, r, z in ((0.9, 6.0, -25.2), (0.9, 5.7, -26.4), (0.9, 4.8, -27.5), (0.9, 3.0, -28.6)):  # round tail
        m.collide((2 * r, 1.5 * r, 1.2), (HX, y, z))
    p.own_mesh("office_hull", m)
    rooms(p, x0, x1, o, h)
    p.put("pw_stall", (HX - 1.4, 0, -9.2), 0)
    p.point("term_shop", "terminal", (HX - 1.4, 0, -7.9), 1.8, label="Used parts")
    for z, k in ((-4.6, "_b"), (-7.6, ""), (-10.6, "_c")):
        p.put("pw_shelf" + k, (x1 - 0.35, 0, z), -90)
    p.put("pw_shelf_c", (x0 + 0.35, 0, -5.0), 90)
    p.put("pw_shelf_b", (x0 + 0.35, 0, -7.8), 90)
    p.own_mesh("lamps", sv.lamp_string(Mesh(), (x0 + 0.07, 3.78, -6.4), (x1 - 0.07, 3.78, -7.4), 0.3, 0.6, 3, ((1, 0, 0), (-1, 0, 0))), far=60)
    p.own_mesh("flue", sv.chimney(sv.flue(Mesh(), (x0 + 0.95, 0, -20.6), 1.38, 4.0, 0.134), (x0 + 0.95, 0, -20.6), 6.42, 7.5, 0.134, 29))
    p.put("pr_workbench", (HX + 1.4, 0, -13.5))
    p.put("pw_console_ledger", (HX + 0.4, 0, -22.4))
    p.point("term_ledger", "terminal", (HX + 0.4, 0, -21.4), 1.6, label="Yard ledger")
    p.put("pw_bunk", (x1 - 0.55, 0, -19.2), -90)
    p.point("bed_1", "bed", (x1 - 1.5, 0, -19.2), 1.5, label="Sleep")
    p.put("pl_stove", (x0 + 0.95, 0, -20.6), 90, scale=0.7)
    p.put("pr_locker", (HX + 2.5, 0, -15.35), 180, tint="#D8C8A8")
    p.put("pw_table", (HX - 0.6, 0, -18.4), 10, scale=0.85)
    p.light((HX, 3.4, -5.5), "#FFC98A", 2.2, 8, shadow=True, far=60)
    p.light((HX, 3.4, -11), "#FFC98A", 1.8, 7, far=60)
    p.light((HX, 3.3, -19), "#FFE2BC", 2.2, 8, far=60)
    p.light((HX, 4.4, 1.2), "#FFC98A", 2.0, 8, far=120)
    p.probe((HX, 2, -8), (8, 4, 12), "#A08E78", 0.75)
    p.probe((HX, 2, -19), (8, 4, 8), "#9AA097", 0.7)
    p.volume("interior", "interior", (HX, 2.1, -12.2), (8.6, 4.4, 21.6))
    p.view("shop", (HX + 1.6, 1.7, -2.7), (HX - 1.0, 1.4, -11), 86)
    p.view("office", (x0 + 0.7, 1.7, -15.6), (HX + 1.6, 1.1, -21), 86)


def rooms(p, x0, x1, o, h):
    """Shop and office. The shop's front door is in the middle, so that wall is made to measure."""
    w = pw.donor_wall(Mesh(), "harrow", w=8.0, door=h)
    p.own_mesh("front_wall", Mesh().merge(w, (HX, 0, -2), ry(180)))
    room(p, "harrow", x0, x1, -14, -2, doors={("z-", HX - 2): o}, skip={("z+", 0)})
    room(p, "ostrell", x0, x1, -23, -15, doors={("z+", HX - 2): o})
    p.put("pw_collar", (HX - 2, 0, -14.5))
    leaf(p, "door_shop", "harrow", (HX, 0, -2), 180, 2.4, up=True)
    leaf(p, "door_office", "ostrell", (HX - 2, 0, -14), 0, 1.6)

