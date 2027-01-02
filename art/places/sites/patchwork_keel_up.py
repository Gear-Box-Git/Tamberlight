"""Keel Up: storm shelter on Sill's ice plain. A crashed ferry lying on its back, and the people who moved in.

Everything that was the floor is now the roof, so the pilot's seats still hang over the stove.
Frame: origin on the floor in the middle of the hull, door and pad at the -Z end.
"""

import math

import numpy as np

from ..kit.drift import ICE, lay, lie
from ..kit.mesh import Mesh, rx, ry, rz
from ..kit.place import Place
from ..kits import patchwork as pw, patchwork_land as pl, props_patchwork as sv
from ..kits.patchwork import BONE, CREAM, DOORS, GREY, ORANGE, PAINT, hand, leaf, paint
from ..kits.screens import KIT as SCREENS
from ..kits.station import KIT as STATION
from ..kits import props_burrow as pb
from ..stackhouse import dressing as D

SITE = dict(body=3, lat=-46.592, lon=-56.325, heading=180.0, radius=58.0, type="shelter")
R, Z = 6.6, 13.0
LOFT = 2.5


def build():
    p = Place("keel_up", [pw.KIT, pw.GOODS, pl.KIT, STATION, SCREENS])
    snow = {k: lie(p, ICE)[k] for k in ("mat", "color")}
    ground = Mesh()
    pl.footing(ground, [(-9, 9, -18, 17), (-13, 13, -44, -18)], over=lie(p, ICE), lap=0, **snow)
    pl.ramp(ground, 0, -44, 180, 8, **snow)
    pl.ramp(ground, 9, 4, 90, 4, **snow)
    lay(ground, lie(p, ICE)["turn"])       # the yard is snow too, and its rows run on into the drifts
    pl.pad(p, ground, "pad_1", 0, -31, 10)
    p.own_mesh("ground", ground)

    # the hull: only its upper half shows
    m = pw.hull(Mesh(), R + 0.3, -Z, Z, 61, cuts=[((-99, -99, -99), (99, -0.1, 99))], windows=0.05, solid=False, rivets=(-0.5, 3.2))
    pl.barrel(m, R, -Z, Z, "timber_pale", rib="rust", every=2.6)
    o, d = DOORS["ostrell"][:2], DOORS["dray"][:2]
    pl.gable(m, R + 0.25, -Z, o, color=paint(GREY))
    pl.gable(m, R + 0.25, Z, d, color=paint(CREAM))
    for z, door, c, n in ((-Z, o, GREY, 20), (Z, d, CREAM, 30)):       # sheets and a door frame on both faces of both ends
        for way, r in ((-1, R + 0.2 if z < 0 else R - 0.1), (1, R - 0.1 if z < 0 else R + 0.2)):
            pl.gable_plates(m, r, z + way * 0.1, door, n + way, way, color=paint(c), mat=PAINT, edge=0.15, t=0.007)
            pl.door_trim(m, z + way * 0.1, door, way)
    m.slab("timber", -R - 0.2, R + 0.2, -0.05, 0.012, -Z, Z, bevel=0)
    for s in (-1, 1):  # a board along the foot of the vault, over the crack between it and the floor
        m.box("timber", (0.05, 0.16, 2 * Z - 0.3), (s * (R - 0.05), 0.09, 0), bevel=0.006, color=0.7)
    # what is left of the keel, the belly tiles and the landing legs, now in the air
    m.prism(PAINT, [(-9, 0), (7, 0), (9, -2.3), (4, -2.9), (-5, -1.1)], 0.5, (0.25, R + 0.2, 0), ry(-90) @ rx(90), color=paint("#6B655E"))
    for x, z in ((-2.6, -8), (2.6, -8), (0, 9)):
        m.rod("steel", (x, 5.8, z), (x * 1.15, 8.4, z), 0.13)
        m.cyl("rust", 0.55, 0.14, (x * 1.15, 8.4, z), seg=32, bevel=0.02)
        m.lathe("steel_dark", [(0.13, 0), (0.24, 0), (0.24, 0.05), (0.16, 0.08), (0.16, 0.9), (0.13, 0.92)], (x * 1.08, 7.1, z), seg=24)
        for e in (-0.5, 0.5):
            m.beam("steel", (x * 1.1, 7.6, z), (x * 1.0, 6.35, z + e * 1.6), 0.08)
    for x in (-2.2, 0, 2.2):
        m.lathe("rust", [(0.45, 0), (0.62, 0.6), (0.95, 1.7), (0.9, 1.7), (0.5, 0.5), (0, 0.4)], (x, 3.9, Z + 0.2), rx(90), seg=36, crease=60)
        m.cyl("steel_dark", 0.6, 0.22, (x, 3.9, Z + 0.06), rx(90), seg=32, bevel=0.02)
        m.lathe("steel_dark", [(0.62, 0), (0.72, 0), (0.72, 0.05), (0.62, 0.05)], (x, 3.9, Z + 0.09), rx(90), seg=32)
        for a in range(8):
            sv.bolt(m, (x + 0.67 * math.cos(a * 0.785), 3.9 + 0.67 * math.sin(a * 0.785), Z + 0.14), rx(90), 0.022)
    pl.board(m, "KEEL UP", (0, 3.7, -Z - 0.2), 180, 0.8, seed=2, gap=0.07)
    hand(m, "SHUT IT BEHIND YOU", 0.2, (0, 2.52, -Z - 0.122), ry(180), color=ORANGE, seed=3)
    p.own_mesh("hull", m)

    # cold porch, then the long room
    w = Mesh()
    pl.gable(w, R - 0.05, -9.6, DOORS["patch"][:2], mat="timber", t=0.2)
    pl.gable(w, R - 0.05, 9.4, d, mat="timber", t=0.14)
    for z, t, door in ((-9.6, 0.2, DOORS["patch"][:2]), (9.4, 0.14, d)):
        for way in (-1, 1):
            pl.door_trim(w, z + way * t / 2, door, way)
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
        pl.rail(f, (s * 2.75, LOFT, -5), (s * 4.7, LOFT, -5), first=False)
        f.merge(pw.ladder(Mesh(), LOFT + 1.0, (LOFT - 0.07, LOFT)), (s * 2.52, 0, 6.8), ry(-90 * s))
        pl.climb(p, f"ladder_loft_{'left' if s < 0 else 'right'}", (s * 2.0, 0, 6.8), LOFT)
        p.points[-1]["travel"] = (s * 1.4, LOFT, 0)
        p.put("pr_crate_orange" if s < 0 else "pr_crate_green", (s * 2.04, 0, 7.72))  # a step up to the loft
        for i, z in enumerate((-3.4, 0.6, 4.4)):
            for y in (0, LOFT):
                n += 1
                x = 4.5 if y == 0 else 4.0
                p.put("pl_mattress", (s * x, y, z), 90)
                p.point(f"bed_{n}", "bed", (s * (x - 1.0), y, z), 1.5, label="Sleep")
            sv.curtain(f, (s * 2.95, LOFT - 0.22, z + 1.15), (s * 2.95, LOFT - 0.22, z + 2.55), 2.05, ["#5E2E28", "#4C5A70", "#6F7F5C"][i], n, up=0.08)
            f.collide((0.08, 2.0, 1.4), (s * 2.95, 1.25, z + 1.85))
    # the old flight deck, bolted to what is now the ceiling
    top, over = 6.36, rz(180)
    for x in (-0.75, 0.75):
        p.put("pw_seat", (x, top, -1.2), rot=over, solid=False)
        f.box("steel_dark", (0.7, 0.1, 0.8), (x, top + 0.05, -1.2), bevel=0.01)
        for z in (-1.5, -0.9):
            f.box("steel", (0.1, R - top + 0.02, 0.1), (x * 0.8, (top + R) / 2, z), bevel=0.005)
    c = Mesh()  # the desk in front of them, drawn the way up it was built
    k = rx(-52)
    c.prism(PAINT, [(-0.32, 0), (0.18, 0), (0.24, -0.5), (0.22, -0.62), (-0.18, -1.0), (-0.32, -1.0)], 2.5, (-1.25, 0, 0), np.column_stack([(0, 0, 1), (1, 0, 0), (0, -1, 0)]).astype(float), color=paint(BONE))
    face = lambda x, u: np.array([x, 0.81, 0.02]) + k @ np.array([0, u, 0])
    q = rx(-46.5)
    n = q @ np.array([0, 0, 1.0])
    for x, page in ((-0.78, "patch_wheel"), (0, "patch_radio"), (0.78, "patch_power")):
        sv.screen(c, page, (0.44, 0.28), np.array([x, 0.82, 0.02]) + n * 0.03, q, depth=0.05)
    for x in (-0.39, 0.39):
        for u in (-0.12, 0.0, 0.12):
            sv.dial(c, np.array([x, 0.81, 0.02]) + q @ np.array([0, u, 0.002]), q, r=0.05, needle=60 - 300 * u)
    for x in (-0.75, 0.75):  # control columns
        c.tube("steel_dark", sv.smooth_path([(x, 0.0, 0.42), (x, 0.45, 0.42), (x, 0.68, 0.36), (x, 0.72, 0.3)], 4), 0.02, 10)
        c.tube("plastic", sv.smooth_path([(x - 0.14, 0.84, 0.3), (x - 0.14, 0.74, 0.3), (x, 0.7, 0.3), (x + 0.14, 0.74, 0.3), (x + 0.14, 0.84, 0.3)], 4), 0.016, 10, color="#1D1D1E")
        c.box("steel_dark", (0.14, 0.012, 0.14), (x, 0.006, 0.42), bevel=0.003)
    f.merge(c, (0, top - 0.12, -2.55), over)
    f.box("steel_dark", (2.6, 0.12, 0.9), (0, top - 0.06, -2.5), bevel=0.01)
    for x in (-1.0, 0, 1.0):
        f.box("steel", (0.1, 0.4, 0.7), (x, top + 0.18, -2.5), bevel=0.005)
    for z in (-7.4, 2.9, 6.6):  # switch panels still in their frames
        y = math.sqrt(R * R - 0.81) - 0.12
        f.box("steel_dark", (1.0, 0.24, 0.5), (0.9, y + 0.02, z), rz(-8), bevel=0.02)
        t = rz(-8) @ rx(90)
        for i in range(3):
            sv.dial(f, np.array([0.9, y + 0.02, z]) + t @ np.array([-0.32 + 0.16 * i, 0.08, 0.121]), t, r=0.055, needle=40 * i - 30)
        for i in range(8):
            c0 = np.array([0.9, y + 0.02, z]) + t @ np.array([-0.38 + 0.1 * i, -0.13, 0.12])
            f.cyl("steel_satin", 0.012, 0.008, c0, t @ rx(90), seg=12)
            f.rod("steel_clean", c0, c0 + t @ np.array([0, 0.012 * (-1) ** i, 0.035]), 0.005, seg=8, caps=True)
        f.box("plastic", (0.2, 0.07, 0.006), np.array([0.9, y + 0.02, z]) + t @ np.array([0.28, 0.08, 0.122]), t, bevel=0.002, color="#C8842E")
    # flue: straight up, then an elbow past the keel
    f.tube("rust", sv.smooth_path([(0, 1.95, 1.2), (0, 3.2, 1.2), (0, 4.5, 1.2), (0.12, 4.95, 1.2), (0.6, 5.4, 1.2), (0.75, 5.85, 1.2), (0.75, 6.4, 1.2), (0.75, 8.3, 1.2)], 6), 0.17, 24, caps=False)
    for y in (2.0, 3.1, 4.3):
        f.lathe("steel_dark", [(0.168, -0.03), (0.18, -0.028), (0.18, 0.028), (0.168, 0.03)], (0, y, 1.2), seg=28)
    f.lathe("steel", [(0.17, 0), (0.42, 0), (0.42, 0.012), (0.17, 0.04)], (0.75, 6.53, 1.2), rz(-6.5) @ rx(180), seg=30)
    f.lathe("steel_dark", [(0.17, 6.55), (0.34, 6.55), (0.2, 6.8), (0.17, 6.8)], (0.75, 0, 1.2), seg=28)
    f.lathe("rust", [(0, 8.62), (0.34, 8.48), (0.34, 8.46), (0, 8.58)], (0.75, 0, 1.2), seg=28)
    for a in range(3):
        f.rod("steel_dark", (0.75 + 0.16 * math.cos(a * 2.09), 8.2, 1.2 + 0.16 * math.sin(a * 2.09)), (0.75 + 0.22 * math.cos(a * 2.09), 8.53, 1.2 + 0.22 * math.sin(a * 2.09)), 0.01, seg=6)
    hand(f, "THIS WAY UP", 0.42, (0, 3.9, 9.328), ry(180) @ rz(180), color=ORANGE, seed=5)
    p.own_mesh("fit", f)
    p.put("pl_stove", (0, 0, 1.2), 180)
    p.put("pw_table", (0, 0, -4.4), 20)
    p.put("pr_bench", (-1.9, 0, -9.2), 0)
    p.put("pw_galley", (3.75, 0, -9.19), 0, scale=(0.8, 1, 1))
    p.put("pr_locker", (-3.6, 0, -12.63), 0)
    p.put("pr_locker", (3.4, 0, -12.63), 0, tint=ORANGE)
    p.own_mesh("lamps", sv.lamp_string(sv.lamp_string(Mesh(), (0, 3.75, -9.49), (0, 3.75, 1.02), 0.6, 0.7, 3, ((0, 0, 1), None)), (0, 3.75, 1.38), (0, 3.55, 9.26), 0.45, 0.7, 4, (None, (0, 0, -1))), far=60)
    porch(p)
    p.put("pr_terminal_radio", (2.6, 0, -7.2), -90)
    p.point("term_rescue", "terminal", (1.7, 0, -7.2), 1.6, label="Distress radio")
    for i in range(2):
        p.point(f"seat_{i + 1}", "seat", (1.2 - 2.4 * i, 0, -4.4), 1.3)
    p.put("pw_shelf_food", (-4.0, 0, 11.4), 90)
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
        p.light((0, 3.3, z), "#FFC98A", 3.4, 9, far=60)
    for s in (-1, 1):
        p.light((s * 4, 4.4, 2), "#FFC98A", 0.9, 5, far=40)
    p.light((0, 2.6, -11.3), "#FF9A78", 1.0, 5, far=40)
    p.light((0, 2.6, 11.2), "#FFD8AE", 1.0, 5, far=40)
    p.light((0, 4.8, -14.6), "#FFC98A", 3.0, 14, far=160)
    p.probe((0, 3.3, 0), (13, 6.6, 19), "#A88C70", 0.7)
    for z in (-11.3, 11.2):       # the porch and the store have their own, or the sky lights their corners
        p.probe((0, 3.3, z), (13, 6.6, 3.5), "#A88C70", 0.6)
    p.volume("interior", "interior", (0, 3.2, 0), (13, 6.4, 25.8))
    p.view("outside", (-19, 5.5, -33), (0, 3.2, -4), 62)
    p.view("hall", (1.3, 1.7, -8.6), (-0.5, 2.5, 4), 86)
    p.view("loft", (-3.6, LOFT + 1.7, 6.6), (1.5, 2.6, -4), 84)
    return p


def porch(p):
    """What comes off before the warm door opens: coats, boots, shovels, and a lamp to take out with you."""
    m = Mesh()

    def pegs(things, width=1.9):
        def draw(w):
            for x, t in zip(D.hooks(w, 0, width, n=len(things)), things):
                if t:
                    t[0](w, x, *t[1:])
        return draw

    def bench(w):
        for k in range(3):
            w.box("timber", (1.9, 0.035, 0.1), (0, 0.44, 0.09 + 0.115 * k), bevel=0.006, color=0.85 + 0.08 * k)
        for x in (-0.8, 0, 0.8):
            w.box("timber", (0.05, 0.42, 0.3), (x, 0.21, 0.2), bevel=0.005, color=0.75)
        for x, c in ((-0.55, "#3A2E26"), (-0.2, "#5B4A33"), (0.35, "#2F3A3C"), (0.6, "#6B3A2A")):
            D.boots(w, x, c, 0.2)
    face = -9.702
    D.wall(m, -2.3, face, 180, pegs([(D.coat, "#B5602F"), (D.coat, "#4C5A70", 1.72, 0.84, 2), (D.cap, "#6B3A2A"), (D.coat, "#6F7F5C", 1.72, 0.66, 3)]))
    D.wall(m, -2.3, face, 180, bench, solid=(1.9, 0.46, 0.38))
    D.wall(m, 2.3, face, 180, pegs([(D.satchel,), None, (D.coat, "#8E3B2C", 1.72, 0.9, 2), (D.cap, "#33496A")]))
    for x, c in ((1.75, "#2F3A3C"), (2.15, "#5B4A33")):
        D.wall(m, x, face, 180, lambda w, c=c: D.boots(w, 0, c))
    for x, a in ((3.0, 4), (3.3, -5)):  # snow shovels stood on their blades against the wall
        s = Mesh()
        pb.shovel(s, (0, 0, 0))
        m.merge(s, (x, 0.765, face - 0.16), rz(a) @ rx(-7) @ np.column_stack([(0, -1, 0), (1, 0, 0), (0, 0, 1)]) @ rx(-90))
    hand(m, "STAMP YOUR FEET", 0.17, (0, 2.6, face - 0.001), ry(180), color=ORANGE, seed=8)
    for i in range(9):  # duckboards from door to door
        m.box("timber_pale", (1.3, 0.022, 0.16), (0, 0.045, -12.0 + 0.25 * i), bevel=0.004, color=0.7 + 0.08 * (i % 3))
    for x in (-0.5, 0.5):
        m.box("timber", (0.06, 0.024, 2.2), (x, 0.023, -11.0), bevel=0, color=0.6)
    pb.lantern(m, (-2.95, 0.457, face - 0.22), 30, "#8E2F22")
    p.own_mesh("porch", m, far=45, indoors=True)
