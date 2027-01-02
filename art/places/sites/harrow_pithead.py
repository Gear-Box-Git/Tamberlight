"""Harrow pithead on Hale: a headframe over a 24 m shaft, a drift with an ore seam, and a small crew hut.

The cage (lift_cage) is the way down. A ladder in its own shaft beside it is the second way out.
"""
import math

import numpy as np

from ..kit.mesh import align_y, ry
from ..kit import drift
from ..kit.stone import ground_stone, heap, spoil
from ..kit.place import Place
from ..kits.harrow import KIT, Mesh, OLD, YEL, arrive, bake, beacon, caged_lamp, ground, landing, lattice, mast_light, name_board, rail, rocks, rooms, scatter, step as door_step
from ..kit import drift
from ..kits.station import KIT as STATION
from ..stackhouse.ground import around

U = -24.0  # floor of the workings
WARM = "#FFC98A"
OVER = (-47.0, 55.0, -13.0, 13.0)  # the ground drawn over the workings
HOLE = (-1.8, 4.2, -1.8, 1.8)  # cage on the west, ladder on the east


def headframe(p):
    m = Mesh()
    lattice(m, 7.6, 0, 22, "yellow", YEL, 7, 0.34, 0.16, 4.2, way=True)
    for x in (-3.4, 3.4):  # raking back legs take the pull of the ropes
        m.beam("yellow", (x * 1.3, 0, -17), (x * 0.6, 21.6, -1.8), 0.42, color=YEL)
        m.box("concrete", (1.8, 1.0, 1.8), (x * 1.3, 0.3, -17), bevel=0.08)
        p.collide((0.8, 3, 0.8), (x * 1.3, 1.5, -16.6))
    for i in range(1, 6):
        t = i / 6
        a = np.array([-4.42 * (1 - t) - 2.04 * t, 21.6 * t, -17 * (1 - t) - 1.8 * t])
        m.beam("yellow", a, a * [-1, 1, 1], 0.2, color=OLD)
    m.box("grating", (6, 0.06, 6), (0, 22, 0), bevel=0)
    m.box("steel_dark", (5.4, 0.5, 0.5), (0, 22.4, 1.2), bevel=0)
    for x in (-0.8, 0.8):  # winding wheels
        t = np.linspace(0, 2 * math.pi, 33)
        c = np.array([x, 24.4, 0])
        m.tube("steel_dark", np.column_stack([0 * t, 1.9 * np.cos(t), 1.9 * np.sin(t)]) + c, 0.12, seg=6, caps=False)
        for a in range(8):
            q = math.pi * a / 4
            m.rod("yellow", c, c + [0, 1.9 * math.cos(q), 1.9 * math.sin(q)], 0.05, seg=5, color=YEL)
        m.rod("steel_bright", (x, 24.4, 1.9), (x, 4.0, 0.2 + 0.4), 0.03, seg=5)
        m.rod("steel_bright", (x, 25.6, -1.4), (x, 5.8, -25.0), 0.03, seg=5)
        for s in (-0.5, 0.5):
            m.beam("steel_dark", (x + s, 22.2, 0), (x + s * 0.5, 24.4, 0), 0.2)
    beacon(m, (0, 26.8, 0), 0.25)
    for x in (-3.6, 3.6):
        for z in (-3.6, 3.6):
            p.collide((0.5, 6, 0.5), (x, 3, z))
    m.text("yellow", "HARROW", 0.9, (0, 5.0, 3.75), depth=0.04, color=YEL, track=0.3)
    # shaft lining and guides
    x0, x1, z0, z1 = HOLE
    for x in (x0 - 0.1, 1.85, x1 + 0.1):
        m.box("steel_dark", (0.2, -U - 4.59, z1 - z0 + 0.2), (x, (U + 4.61) / 2, 0), bevel=0, solid=True)
    for z in (z0 - 0.1, z1 + 0.1):
        m.box("steel_dark", (x1 - x0, -U - 4.59, 0.2), (1.2, (U + 4.61) / 2, z), bevel=0, solid=True)
    for y in range(-19, 0, 3):
        m.box("yellow", (x1 - x0, 0.2, 0.1), (1.2, y, z0 + 0.03), bevel=0, color=OLD)
        m.box("steel_dark", (0.6, 0.2, 0.06), (0, y + 1.4, z0 + 0.03), bevel=0.01)
        m.box("lamp_warm", (0.5, 0.12, 0.03), (0, y + 1.4, z0 + 0.07), bevel=0)
    for y in (-2.6, -7.1, -11.6, -16.1):  # so that the ride is not through the dark
        p.light((0.6, y, z0 + 0.5), WARM, 2.2, 7, shadow=False, far=40)
    for x in (-1.68, 1.68):
        m.box("steel", (0.1, 4 - U, 0.12), (x, (4 + U) / 2, 0), bevel=0)
    for s in (-0.25, 0.25):  # ladder
        m.rod("yellow", (3.0 + s, U, -1.2), (3.0 + s, 1.2, -1.2), 0.03, seg=6, color=YEL)
    for i in range(82):
        m.rod("yellow", (2.75, U + 0.3 * i + 0.3, -1.2), (3.25, U + 0.3 * i + 0.3, -1.2), 0.018, seg=5, color=YEL)
    p.own_mesh("headframe", m)
    # cage, gate at the top, hatch over the ladder
    cage = Mesh()
    cage.box("steel_dark", (3.3, 0.2, 3.3), (0, -0.1, 0), solid=True)
    cage.box("grating", (3.2, 0.01, 3.2), (0, 0.006, 0), bevel=0)
    for x in (-1.58, 1.58):
        for z in (-1.55, 1.55):
            cage.box("yellow", (0.1, 2.7, 0.1), (x, 1.35, z), bevel=0, color=YEL)
        cage.box("grating", (0.03, 2.6, 3.1), (x, 1.3, 0), bevel=0)
        cage.collide((0.1, 2.6, 3.2), (x, 1.3, 0))
    cage.box("grating", (3.2, 2.6, 0.03), (0, 1.3, -1.58), bevel=0)
    cage.collide((3.2, 2.6, 0.1), (0, 1.3, -1.58))
    cage.box("steel_dark", (3.3, 0.12, 3.3), (0, 2.75, 0))
    caged_lamp(cage, (0, 2.68, 0))
    p.moving("lift_cage", "lift", cage, (0, 0, 0), (0, U + 0.02, 0), 14.0, radius=2.8)
    gate = Mesh()
    for x in np.linspace(-1.6, 1.6, 9):
        gate.box("yellow", (0.05, 2.0, 0.05), (x, 1.1, 0), bevel=0, color=YEL)
    for y in (0.12, 1.1, 2.1):
        gate.box("yellow", (3.3, 0.08, 0.06), (0, y, 0), bevel=0, color=YEL)
    gate.collide((3.3, 2.1, 0.08), (0, 1.05, 0))
    p.moving("door_cage_gate", "door", gate, (0, 0, 2.0), (0, 2.3, 0), 1.2, radius=2.4)
    hatch = Mesh()
    hatch.box("grating", (2.3, 0.05, 3.6), (0, 0.03, 0), bevel=0)
    hatch.box("yellow", (0.12, 0.08, 3.6), (0, 0.04, 0), color=YEL)
    hatch.collide((2.3, 0.08, 3.6), (0, 0.02, 0))
    p.moving("door_ladder_hatch", "door", hatch, (3.05, 0.0, 0), (2.4, 0.06, 0), 1.5, radius=2.6, use_at=(3.0, 0, 2.6))
    p.point("ladder_shaft", "ladder", (3.0, 0, 2.6), 1.6, label="Ladder down")
    p.points[-1]["travel"] = (0, U, -0.8)
    rail(p, -2.0, -2.0, -2.0, 2.0, 0)
    rail(p, -2.0, 4.4, -2.0, -2.0, 0)
    rail(p, 4.4, 4.4, -2.0, 2.0, 0)


def rock_tube(m, x0, x1, w, h, seed, z=0.0, hole=None):
    """Rough tunnel along X: floor flat at U, walls and roof hewn. `w` and `h` are clear sizes."""
    g = np.random.default_rng(seed)
    k = [(g.normal(size=3) * s, g.random() * 6, a) for s, a in ((0.5, 0.25), (1.1, 0.14), (2.0, 0.07)) for _ in range(4)]

    def f(u, v):
        x = x0 + (x1 - x0) * u
        a = math.pi * v
        c, s = math.cos(a), math.sin(a)
        q = (abs(c) ** 4 + abs(s) ** 4) ** -0.25  # squarish arch
        y0, z0 = q * s * h, q * c * w / 2
        d = sum(b * math.sin(n @ np.array([x, y0, z0]) + t) for n, t, b in k)
        d = abs(d) * (0.2 + s)
        return x, U + y0 * (1 + d / h), z + z0 * (1 + 2 * d / w)
    m.sheet("concrete", f, max(6, int((x1 - x0) / 1.0)), 18, color=lambda u, v: 0.2 + 0.16 * (0.5 + 0.5 * math.sin(9 * v + 14 * u)), both=False)
    P, N, T, C, I = m.parts["concrete"][-1]
    mid = np.column_stack([P.reshape(-1, 3)[:, 0], np.full(P.size // 3, U + h * 0.4), np.full(P.size // 3, z)])
    n = N.reshape(-1, 3)
    m.parts["concrete"][-1] = (P, n * np.where(((mid - P.reshape(-1, 3)) * n).sum(1) < 0, -1, 1)[:, None], T, C, I)
    if hole:  # let the shaft through the roof; the bits left over are framed in steel
        q = P.reshape(-1, 3)[I]
        a, b, c, d = hole
        over = (q[:, :, 0].max(1) > a) & (q[:, :, 0].min(1) < b) & (q[:, :, 2].max(1) > c) & (q[:, :, 2].min(1) < d) & (q[:, :, 1].min(1) > U + 2)
        m.parts["concrete"][-1] = (*m.parts["concrete"][-1][:4], I[~over])
        for x0_, x1_, z0_, z1_ in ((a - 1.6, a - 0.1, c - 1.6, d + 1.6), (b + 0.1, b + 1.6, c - 1.6, d + 1.6), (a - 0.1, b + 0.1, c - 1.6, c - 0.1), (a - 0.1, b + 0.1, d + 0.1, d + 1.6)):
            m.slab("steel_dark", x0_, x1_, U + 4.55, U + 4.75, z0_, z1_, bevel=0)
    m.slab("concrete", x0, x1, U - 0.5, U, z - w / 2 - 0.6, z + w / 2 + 0.6, bevel=0, color=0.22, skip="-y")
    L, c = x1 - x0, (x0 + x1) / 2
    m.collide((L, 0.5, w + 1.4), (c, U - 0.25, z))
    e = w / 2 + 0.7
    for a, b, f0, f1 in ([(x0, x1, z - e, z + e)] if not hole else
                         [(x0, hole[0], -e, e), (hole[1], x1, -e, e), (hole[0], hole[1], -e, hole[2]), (hole[0], hole[1], hole[3], e)]):
        m.collide((b - a, 0.5, f1 - f0), ((a + b) / 2, U + h + 0.3, (f0 + f1) / 2))
    for s in (-1, 1):
        m.collide((L, h + 0.4, 0.6), (c, U + h / 2, z + s * (w / 2 + 0.25)))


def workings(p):
    m = Mesh()
    rock_tube(m, -12, 16, 12.0, 4.6, 3, hole=HOLE)
    rock_tube(m, 16, 48, 5.0, 4.0, 5)
    rock_tube(m, -40, -12, 5.0, 4.0, 7)
    for x, w, h in ((-12, 12, 4.6), (16, 12, 4.6)):  # shoulders where the wide chamber meets the drifts
        for s in (-1, 1):
            m.box("concrete", (0.7, 5.6, 4.0), (x, U + 2.4, s * 4.5), bevel=0.2, color=0.24, solid=True)
        m.box("concrete", (0.7, 1.4, 6), (x, U + 4.7, 0), bevel=0.2, color=0.24)
    for x in (-40, 48):
        m.box("concrete", (1.0, 5, 6.4), (x, U + 2.2, 0), bevel=0.3, color=0.22, solid=True)
    for x, s in ((-39.3, 1), (47.3, -1)):  # broken face with the seam in it
        heap(m, (x + s * 0.05, U, 0), 2.6, 1.7, 130, 0.62, int(x) + 50, ore=0.45, yaw=90 * s, wall=True, tint=(0.95, 0.72, 0.55))
        p.light((x + s * 1.6, U + 2, 0), "#FF8A3A", 2.0, 6, far=50)
    for z in (-0.35, 0.35):
        m.slab("steel", -38, 46, U, U + 0.09, z + 1.0 - 0.04, z + 1.0 + 0.04, bevel=0)
    for i in range(84):
        m.box("timber_dark", (0.2, 0.05, 1.2), (-38 + i, U + 0.02, 1.0), bevel=0)
    # shaft foot frame
    for x in (-1.95, 1.95, 4.3):
        for z in (-1.95, 1.95):
            m.box("yellow", (0.24, 4.6, 0.24), (x, U + 2.3, z), color=YEL, solid=True)
    m.box("yellow", (6.5, 0.4, 0.24), (1.2, U + 3.6, 2.0), color=YEL)
    m.tube("rubber", [(x, U + 3.3 - 0.1 * (i % 2), -2.1) for i, x in enumerate(range(18, 47, 2))], 0.05, seg=6)
    p.own_mesh("workings", m)
    for x in range(20, 46, 5):
        p.put("hx_tunnel_set", (x, U, 0))
    for x in range(-36, -14, 5):
        p.put("hx_tunnel_set", (x, U, 0))
    for x in (-33.5, -23.5, 22.5, 32.5, 42.5):
        p.light((x, U + 3.2, 0), WARM, 3.0, 9, far=70)
    for x, z in ((-8, -3), (-8, 3.5), (9, -3), (10, 3.5)):
        p.light((x, U + 3.9, z), WARM, 7.0, 11, far=70)
    p.light((0, U + 2.6, 0), WARM, 2.0, 6, far=70)
    for x in (10.5, 12.8, 28, -20, -37):
        p.put("hp_ore_cart", (x, U, 1.0))
    p.put("hp_desk", (9, U, -5.0))
    p.point("term_assay", "terminal", (9, U, -3.9), 1.8, label="Assay desk")
    p.put("pr_locker", (-6, U, -5.88)).put("pr_bench", (-3.6, U, -5.4)).put("hp_extinguisher", (-9, U, -5.3)).put("hp_toolbox", (13.8, U, -4.6), 20)
    p.put("pr_drum", (-9.5, U, 5.0)).put("pr_drum", (-8.8, U, 5.2)).put("pr_crate_orange", (6, U, 4.9), 12).put("pr_crate_white", (7.5, U, 4.8), -5)
    p.volume("face_east", "job", (45.5, U + 1.5, 0), (3, 3, 4.5))
    p.volume("face_west", "job", (-37.5, U + 1.5, 0), (3, 3, 4.5))
    p.volume("interior_workings", "interior", (4, U + 2.3, 0), (88, 4.6, 12))


def surface(p):
    # crew hut: bunks, lamp room, mess
    F = 0.5
    t = rooms(p, ["BBMM", "CCCC"], -34, 2, F, {(0, 1, "n"): ("hw_wall_door", "door_bunks"), (2, 1, "n"): "hw_wall_open", (3, 1, "e"): ("hw_wall_door", "door_hut"),
              (3, 0, "e"): "hw_wall_window", (1, 0, "n"): "hw_wall_window"}, {"B": "hw_floor_plate", "M": "hw_floor_plate", "C": "hw_floor_walk"}, 3.6)
    name_board(t, "PIT 4", 0.5, (-18, F + 3.3, 7.7), ry(90))
    p.own_mesh("hut_trim", t)
    for z in (7.6, 8.4):
        p.collide((0.5, 0.25, 1.6), (-17.6, 0.125, 8))
    step = Mesh()
    door_step(step, 0.9, 1.8, 0.25, (-17.4, 0, 8))
    p.own_mesh("hut_step", step)
    p.put("hp_bunk", (-32.5, F, 2.75)).put("hp_bunk", (-28.4, F, 2.75))
    for n, x in enumerate((-32.5, -28.4)):
        p.point(f"bed_{n + 1}", "bed", (x, F, 3.7), 1.4, label="Bunk")
    p.put("hp_table", (-22.6, F, 3.9)).put("hp_stove", (-18.9, F, 3.0), 30).put("hp_job_board_pithead", (-25.8, F, 4.1), 90)
    p.point("term_jobs", "terminal", (-24.9, F, 4.6), 1.6, label="Job board")
    p.put("pr_locker", (-33.56, F, 8.0), 90).put("hp_bucket", (-29.5, F, 9.0))
    # winding house: a drum in an open steel shed behind the headframe
    m = Mesh()
    m.rod("rust", (-2.6, 2.6, -26), (2.6, 2.6, -26), 1.7, seg=24, caps=True)
    for x in (-2.7, 0, 2.7):
        m.rod("yellow", (x - 0.1, 2.6, -26), (x + 0.1, 2.6, -26), 2.1, seg=24, caps=True, color=YEL)
    for x in (-3.4, 3.4):
        m.box("concrete", (0.9, 1.9, 2.2), (x, 0.95, -26), bevel=0.05)
        m.box("steel_dark", (0.8, 0.1, 2.0), (x, 1.95, -26), bevel=0.02)
        m.box("blue_grey", (0.6, 0.6, 1.3), (x, 2.3, -26), bevel=0.04)  # bearing: block, cap and four bolts
        m.rod("blue_grey", (x - 0.28, 2.6, -26), (x + 0.28, 2.6, -26), 0.56, seg=24, caps=True)
        m.rod("steel_bright", (x - 0.36, 2.6, -26), (x + 0.36, 2.6, -26), 0.2, seg=16, caps=True)
        for s in (-1, 1):
            for e in (-0.18, 0.18):
                m.cyl("steel_bright", 0.05, 0.12, (x + e, 2.58, -26 + s * 0.6), seg=6)
    # gear case, and the motor on its bed
    m.box("steel_dark", (0.5, 3.0, 1.7), (4.25, 1.7, -26), bevel=0.06)
    for y in (0.25, 2.0, 3.1):
        m.box("blue_grey", (0.58, 0.1, 1.8), (4.25, y, -26), bevel=0.02)
    m.box("concrete", (2.3, 0.4, 1.7), (5.55, 0.2, -26), bevel=0.04)
    for z in (-0.45, 0.45):
        m.box("steel_dark", (1.5, 0.3, 0.2), (5.45, 0.5, -26 + z), bevel=0.02)
    m.rod("blue_grey", (4.5, 1.3, -26), (6.3, 1.3, -26), 0.68, seg=28, caps=True)
    for i in range(11):  # cooling ribs
        m.rod("blue_grey", (4.85 + 0.11 * i, 1.3, -26), (4.89 + 0.11 * i, 1.3, -26), 0.76, seg=28, caps=True)
    m.rod("steel_dark", (6.25, 1.3, -26), (6.45, 1.3, -26), 0.72, seg=28, caps=True)
    for i in range(5):
        m.box("black", (0.01, 0.05, 1.0 - 0.2 * abs(i - 2)), (6.455, 0.98 + 0.16 * i, -26), bevel=0)
    m.box("steel_dark", (0.6, 0.34, 0.5), (5.4, 2.14, -26), bevel=0.03)
    m.tube("rubber", [(5.4, 2.2, -26.2), (5.4, 2.2, -26.9), (5.4, 1.9, -27.1), (5.4, 0.05, -27.1), (5.4, 0.05, -29.9)], 0.05, seg=8)
    for x in (-7, 7):
        for z in (-30, -22):
            m.box("yellow", (0.3, 6.4, 0.3), (x, 3.2, z), color=YEL, solid=True)
        m.beam("yellow", (x, 6.4, -30), (x, 7.6, -26), 0.24, color=YEL)
        m.beam("yellow", (x, 7.6, -26), (x, 6.4, -22), 0.24, color=YEL)
    for s in (-1, 1):
        for i in range(14):
            m.beam("rust" if (i * 5) % 7 < 2 else "wall_panel_dark", (-6.9 + 1.06 * i, 7.75, -26), (-6.9 + 1.06 * i, 6.3, -26 + s * 5), 0.05, 1.04, color=0.7)
    m.box("wall_panel_dark", (14, 6, 0.15), (0, 3.2, -30), bevel=0, color=0.7, solid=True)
    m.collide((9.6, 4.6, 4.4), (1.2, 2.3, -26))
    p.own_mesh("winding_house", m)
    p.put("hp_desk", (-4.8, 0, -24), 90)
    p.point("term_winder", "terminal", (-3.8, 0, -23.4), 2.0, label="Winding engine")
    p.light((0, 5.6, -24), WARM, 4.0, 12, far=200)
    # ore goes up a belt into the loading bins
    p.put("hx_conveyor", (8, 0, 0.8), -90 + 0)
    p.own_mesh("bins", bake([("hx_bay_drums", (31, 0, -4), 0), ("hx_bay_tank", (31, 6, -4), 0), ("hx_bay_pipes", (39, 0, -4), 0)]))
    for x, z, w in ((14, -10, 20), (20, -14, -30), (-12, 14, 80)):
        p.put("hx_skip", (x, 0, z), w)
    for x in (7.0, 9.4):
        p.put("hp_ore_cart", (x, 0, 5.6), 4)
    for x, z in ((-22, -14), (-28, -11)):
        p.put("hx_silo_rust", (x, 0, z))
    p.put("hx_cabin", (-16, 0, -12), 12)
    m = Mesh()  # spoil heaps
    dust = drift.lie(p, drift.DUST)
    for k, (cx, cz, r, h) in enumerate(((-44, -22, 13, 7.5), (-50, -4, 9, 5.2), (46, -26, 14, 8))):
        spoil(m, (cx, 0, cz), r, h, 3 + k, dust["mat"], np.array(dust["color"]) * 0.92, ground_stone("hale"), turn=dust["turn"])
    p.own_mesh("spoil", m)
    rocks(p, "hale", [(-36, -16), (-34, -28), (36, -20), (48, -10), (-46, 14), (-48, 26), (-8, 34), (-30, 24)], 5, (0.5, 1.6))
    scatter(p, ["pr_crate_orange", "pr_crate_white"], [(-10, 9), (-8.4, 9.3), (-10, 11)], 6, tint=(0.7, 0.9))
    mast_light(p, -10, -16, (4, 4))
    mast_light(p, 2, 14, (24, 30))


def over_the_workings(p):
    """The moon's ground is cut open over all of the workings (`cuts` in data/world/sites.ron), and only up to a step of its
    grid beyond. This is the ground that lies over them, or a pit 90 m long would gape between the hut and the pad."""
    dust = drift.lie(p, drift.DUST)
    m = Mesh()
    for a, b, c, e in around(*OVER, HOLE):
        drift.field(m, a, b, c, e, dust["mat"], dust["color"])
    drift.lay(m, dust["turn"])
    drift.round_yards(m, [OVER], 5, **dust)
    p.own_mesh("over_workings", m, solid=False)   # the yard below is solid already


def build():
    p = Place("harrow_pithead", [STATION, KIT])
    ground(p, "hale", 116, 90, (0, 8), HOLE)
    over_the_workings(p)
    arrive(p, 6, 8)
    landing(p, 26, 30)
    headframe(p)
    workings(p)
    surface(p)
    p.volume("interior_hut", "interior", (-26, 2.5, 6), (16, 4, 8))
    p.view("front", (-34, 15, 44), (4, 8, -6), 66)
    p.view("shaft", (1.5, 1.7, 9), (0, 3.5, 0), 74)
    p.view("chamber", (-10.5, U + 1.7, 4.0), (10, U + 1.6, -1), 78)
    p.view("drift", (18, U + 1.7, -0.9), (46, U + 1.5, 0.4), 68)
    return p
