"""Keel Up: storm shelter on Sill's ice plain. A crashed ferry lying on its back, and the people who moved in.

Everything that was the floor is now the roof, so the pilot's seats still hang over the stove.
Frame: origin on the floor in the middle of the hull, door and pad at the -Z end.
"""


from ..kit.mesh import Mesh, rx, ry, rz
from ..kit.place import Place
from ..kits import patchwork as pw, patchwork_land as pl
from ..kits.patchwork import BONE, CREAM, DOORS, GREY, ORANGE, PAINT, hand, leaf, paint
from ..kits.station import KIT as STATION

SITE = dict(body=3, lat=-46.592, lon=-56.325, heading=180.0, radius=58.0, type="shelter")
R, Z = 6.6, 13.0
SNOW = dict(mat="paint_white", color=0.92)
LOFT = 2.5


def build():
    p = Place("keel_up", [pw.KIT, pl.KIT, STATION])
    ground = Mesh()
    pl.footing(ground, [(-9, 9, -18, 17), (-13, 13, -44, -18)], **SNOW)
    pl.ramp(ground, 0, -44, 180, 8, **SNOW)
    pl.ramp(ground, 9, 4, 90, 4, **SNOW)
    pl.pad(p, ground, "pad_1", 0, -31, 10)
    p.own_mesh("ground", ground)

    # the hull: only its upper half shows
    m = pw.hull(Mesh(), R + 0.3, -Z, Z, 61, cuts=[((-99, -99, -99), (99, -0.1, 99))], windows=0.05, solid=False)
    pl.barrel(m, R, -Z, Z, "timber_pale", rib="rust", every=2.6)
    o, d = DOORS["ostrell"][:2], DOORS["dray"][:2]
    pl.gable(m, R + 0.25, -Z, o, color=paint(GREY))
    pl.gable(m, R + 0.25, Z, d, color=paint(CREAM))
    m.slab("timber", -R + 0.05, R - 0.05, -0.05, 0.012, -Z, Z, bevel=0)
    # what is left of the keel, the belly tiles and the landing legs, now in the air
    m.prism(PAINT, [(-9, 0), (7, 0), (9, -2.3), (4, -2.9), (-5, -1.1)], 0.5, (0.25, R + 0.2, 0), ry(-90) @ rx(90), color=paint("#6B655E"))
    for x, z in ((-2.6, -8), (2.6, -8), (0, 9)):
        m.rod("steel", (x, 5.8, z), (x * 1.15, 8.4, z), 0.13)
        m.cyl("rust", 0.55, 0.14, (x * 1.15, 8.4, z), seg=14)
    for x in (-2.2, 0, 2.2):
        m.lathe("rust", [(0.45, 0), (0.62, 0.6), (0.95, 1.7), (0.9, 1.7), (0.5, 0.5), (0, 0.4)], (x, 3.9, Z + 0.2), rx(90), seg=18)
    pl.board(m, "KEEL UP", (0, 3.7, -Z - 0.2), 180, 0.8, seed=2)
    hand(m, "SHUT IT BEHIND YOU", 0.2, (0, 2.45, -Z - 0.11), ry(180), color=ORANGE, seed=3)
    p.own_mesh("hull", m)

    # cold porch, then the long room
    w = Mesh()
    pl.gable(w, R - 0.05, -9.6, DOORS["patch"][:2], mat="timber", t=0.14)
    pl.gable(w, R - 0.05, 9.4, d, mat="timber", t=0.14)
    p.own_mesh("inner_walls", w)
    leaf(p, "door_porch", "ostrell", (0, 0, -Z + 0.18), 0, 1.6)
    leaf(p, "door_warm", "patch", (0, 0, -9.42), 0, 1.6)
    leaf(p, "door_store", "dray", (0, 0, 9.25), 180, 1.0)
    leaf(p, "door_back", "dray", (0, 0, Z - 0.18), 180, 1.0)
    f = Mesh()
    # lofts down both sides, curtained bunks under them
    n = 0
    for s in (-1, 1):
        f.slab("timber", *sorted((s * 2.7, s * 5.6)), LOFT - 0.14, LOFT, -5, 8, bevel=0.01, solid=True)
        for z in (-5, -0.7, 3.6, 8):
            f.box("rust", (0.16, LOFT - 0.14, 0.16), (s * 2.8, (LOFT - 0.14) / 2, z), bevel=0.01, solid=True)
        pl.rail(f, (s * 2.75, LOFT, -5), (s * 2.75, LOFT, 6.4))
        pl.rail(f, (s * 2.75, LOFT, -5), (s * 4.7, LOFT, -5))
        f.merge(pw.ladder(Mesh(), LOFT + 1.0), (s * 2.55, 0, 7.2), ry(90 * s))
        pl.climb(p, f"ladder_loft_{'left' if s < 0 else 'right'}", (s * 2.0, 0, 7.2), LOFT)
        p.points[-1]["travel"] = (s * 1.4, LOFT, 0)
        for i, z in enumerate((-3.4, 0.6, 4.4)):
            for y in (0, LOFT):
                n += 1
                x = 4.5 if y == 0 else 4.0
                p.put("pl_mattress", (s * x, y, z), 90)
                p.point(f"bed_{n}", "bed", (s * (x - 1.0), y, z), 1.5, label="Sleep")
            f.box("cloth", (0.03, 1.9, 1.5), (s * 2.95, 1.35, z + 1.7), bevel=0, color=["#5E2E28", "#4C5A70", "#6F7F5C"][i])
    # the old flight deck, bolted to what is now the ceiling
    for x in (-0.7, 0.7):
        f.box(PAINT, (0.6, 0.12, 0.6), (x, 5.35, -1.2), bevel=0.04, color=paint("#9A4A38"))
        f.box(PAINT, (0.6, 0.8, 0.12), (x, 4.9, -0.9), rx(-8), bevel=0.05, color=paint("#9A4A38"))
        f.cyl("steel_dark", 0.08, 0.9, (x, 5.4, -1.2), seg=8)
    f.box(PAINT, (2.6, 0.7, 0.6), (0, 5.6, -2.5), bevel=0.04, color=paint(BONE))
    f.box("screen_lit", (0.6, 0.3, 0.01), (-0.5, 5.5, -2.19), rz(180), bevel=0, color=0.12)
    for z in (-7.4, 2.4, 6.6):
        f.box("steel_dark", (1.0, 0.1, 0.5), (0.9, 5.9, z), rz(12), bevel=0)
    f.rod("rust", (0, 2, 1.2), (0, 7.8, 1.2), 0.18, seg=12)
    f.cyl("rust", 0.3, 0.3, (0, 7.8, 1.2), seg=12, r2=0.1)
    hand(f, "THIS WAY UP", 0.42, (0, 3.9, 9.32), ry(180) @ rz(180), color=ORANGE, seed=5)
    p.own_mesh("fit", f)
    p.put("pl_stove", (0, 0, 1.2), 180)
    p.put("pw_table", (0, 0, -4.4), 20)
    p.put("pr_bench", (-1.5, 0, -8.8), 0)
    p.put("pw_galley", (4.0, 0, -8.9), 0, scale=(0.8, 1, 1))
    p.put("pr_locker", (-3.6, 0, -12.2), 0)
    p.put("pr_locker", (3.4, 0, -12.2), 0, tint=ORANGE)
    p.put("pw_lamps", (0, 3.6, -5), 90, solid=False)
    p.put("pw_lamps", (0, 3.6, 5.6), 90, solid=False)
    p.put("pr_terminal", (2.6, 0, -7.2), -90)
    p.point("term_rescue", "terminal", (1.7, 0, -7.2), 1.6, label="Distress radio")
    for i in range(2):
        p.point(f"seat_{i + 1}", "seat", (1.2 - 2.4 * i, 0, -4.4), 1.3)
    p.put("pw_shelf", (-4.0, 0, 11.4), 90)
    p.put("pw_shelf", (4.0, 0, 11.4), -90)
    p.put("pr_drum", (2.2, 0, 9.9))
    p.put("pw_mast", (-6.8, 0, -16), scale=1.3)
    p.put("pl_turbine", (7.6, 0, -15.6))
    p.put("pl_turbine", (7.6, 0, 13.4))
    for x, z, yaw, k in ((-8.4, -9, 80, 1.1), (-8.5, 0, 95, 1.4), (-8.4, 9, 84, 1.2), (8.5, -7, 97, 1.2), (8.4, 9.0, 80, 1.0), (-3.6, 16.2, 0, 0.9), (4.0, 16.2, 10, 0.9)):
        p.put("pl_drift", (x, 0, z), yaw, scale=(k, 1.5, k * 0.7))
    for x, z in ((-11.8, -20), (-11.8, -21.5), (11.8, -20.2)):
        p.put("pr_crate_orange" if x > 0 else "pr_crate_teal", (x, 0, z))

    p.spawn("pad", (0, 0, -27), 180)
    p.spawn("inside", (0, 0, -7), 180)
    p.light((0, 1.2, 0.0), "#FF9A50", 3.5, 8, shadow=True, far=60)
    for z in (-6.4, 5.6):
        p.light((0, 3.3, z), "#FFC98A", 2.0, 8, far=60)
    for s in (-1, 1):
        p.light((s * 4, 4.4, 2), "#FFC98A", 0.9, 5, far=40)
    p.light((0, 2.6, -11.3), "#FF9A78", 1.0, 5, far=40)
    p.light((0, 2.6, 11.2), "#FFD8AE", 1.0, 5, far=40)
    p.light((0, 4.8, -14.6), "#FFC98A", 3.0, 14, far=160)
    p.probe((0, 3.3, 0), (13, 6.6, 19), "#A88C70", 0.7)
    p.volume("interior", "interior", (0, 3.2, 0), (13, 6.4, 25.8))
    p.view("outside", (-19, 5.5, -33), (0, 3.2, -4), 62)
    p.view("hall", (1.3, 1.7, -8.6), (-0.5, 2.5, 4), 86)
    p.view("loft", (-3.6, LOFT + 1.7, 6.6), (1.5, 2.6, -4), 84)
    return p
