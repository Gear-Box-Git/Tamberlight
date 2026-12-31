"""Picket 9: a customs post in open space. Ships fly through its square frame and are scanned. Type: checkpoint.

Put it on the lane between Corrin Ring and the Grindstone, with the lane along Z through (46, 0, 0).
Crew come aboard through the docking arm on the -Z side. Weight comes from powered floor plates.
"""
import numpy as np

from ..kit.mesh import Mesh, rx, ry, rz
from ..kit.place import Place
from ..kits.ostrell import KIT as OSTRELL, TALL, armour, bx, mc, sl
from ..kits.station import KIT as STATION
from ..ostrell.common import door, inside, room, shell, sign

LANE, HW, HT = 46.0, 21.0, 15.0  # frame centre, half width and half height of the opening


def frame(m, g):
    """The square frame, each bar a six-metre armoured beam with scan lamps on its inner face."""
    for sx, sy, L in ((0, 1, 2 * HW + 10), (0, -1, 2 * HW + 10), (1, 0, 2 * HT), (-1, 0, 2 * HT)):
        c = np.array([LANE + sx * (HW + 2.5), sy * (HT + 2.5), 0])
        r = rz(0 if sy else 90)
        for f in range(4):
            q = r @ rx(90 * f)
            face = [c + q @ np.array(v, float) for v in ((-L / 2, -2.2, 2.5), (L / 2, -2.2, 2.5), (L / 2, 2.2, 2.5), (-L / 2, 2.2, 2.5))]
            armour(m, face, g, 2.2, (2.2, 6), (0.08, 0.4), studs=0.1)
            m.beam(mc("mid")[0], c + q @ np.array([-L / 2, 2.35, 2.35]), c + q @ np.array([L / 2, 2.35, 2.35]), 0.6, color=mc("mid")[1])
        m.collide((L, 5, 5), c, r)
        inner = -np.array([sx, sy, 0.0])
        for i in range(7):
            t = r @ np.array([-HT + 2 + (2 * HT - 4) * i / 6 if sx else -HW + 2 + (2 * HW - 4) * i / 6, 0, 0])
            m.box("lamp_green" if i % 2 else "lamp_cool", (1.6, 0.3, 1.6), c + inner * 2.75 + t, r, bevel=0)
    for sx in (-1, 1):
        for sy in (-1, 1):
            c = np.array([LANE + sx * (HW + 2.5), sy * (HT + 2.5), 0])
            bx(m, "grey", (7.2, 7.2, 7.2), c, rz(45), bevel=0.8)
            m.box("lamp_red", (0.7, 0.7, 0.3), c + [0, 0, -3.75], bevel=0)


def build():
    p = Place("ostrell_picket", [OSTRELL, STATION])
    g = np.random.default_rng(507)
    m = Mesh()
    p.spawn("dock", (0, 0, -29), 180)
    # rooms: docking arm, inspection hall, scan booth over the lane, cells and bunks behind
    room(p, -2, 2, -32.6, -8.6, run=True, special={("n", 0): "ob_bulkhead_door", ("s", 0): "ob_bulkhead_door", ("w", 1): "ob_wall_service",
                                                  ("e", 1): "ob_wall_window", ("w", 3): "ob_wall_window", ("e", 3): "ob_wall_window", ("w", 4): "ob_wall_rail"})
    room(p, -6, 6, -8, 4, doors=(("n", 1), ("s", 1), ("e", 1)), special={("w", 1): "ob_wall_service", ("n", 0): "ob_wall_rail"})
    room(p, 6.6, 14.6, -8, 4, doors=(("w", 1),), special={**{("e", i): "ob_wall_window" for i in range(3)}, ("n", 1): "ob_wall_window", ("s", 1): "ob_wall_window"})
    room(p, -6, 6, 4.6, 12.6, doors=(("n", 1),), special={("s", 1): "ob_wall_service"})
    door(p, "door_dock", (0, 0, -32.9))
    door(p, "door_hall", (0, 0, -8.3))
    door(p, "door_booth", (6.3, 0, -2), 90)
    door(p, "door_cells", (0, 0, 4.3))
    sign(m, "SCAN BOOTH", (5.35, 2.75, -2), -90)
    sign(m, "HOLDING", (0, 2.75, 3.35), 180)
    # docking arm outside
    ends = [-32.6, -8.6]
    wins = [("e", -26.6, 1.9, 1.3, 3.1), ("w", -18.6, 1.9, 1.3, 3.1), ("e", -18.6, 1.9, 1.3, 3.1)]
    shell(m, g, -2, 2, *ends, -0.7, 3.8, holes=[(s, z, hw, lo + 0.7, hi + 0.7) for s, z, hw, lo, hi in wins], sides="we", base=0.5, top=0.5, foot=0)
    armour(m, [(-2.5, -0.7, ends[0]), (2.5, -0.7, ends[0]), (2.5, -0.7, ends[1]), (-2.5, -0.7, ends[1])], g, 2, (2, 5), (0.05, 0.2), paint="belly")
    sl(m, "belly", -2.4, 2.4, -0.6, -0.56, ends[0], ends[1], bevel=0)  # one sheet behind those plates, so no light comes up past the floor
    for x0, x1, y0, y1 in ((-2.5, -0.72, -0.7, 2.26), (0.72, 2.5, -0.7, 2.26), (-2.5, 2.5, 2.26, 3.8), (-0.72, 0.72, -0.7, -0.2)):  # round the door
        z = ends[0] - 0.4
        armour(m, [(x1, y0, z), (x0, y0, z), (x0, y1, z), (x1, y1, z)], g, 1.5, (1.5, 3), (0.04, 0.1))
    # collar: the outer door opens straight into a docked ship
    m.merge(STATION.pieces["ex_dock_collar"], (0, 1.25, -35.0), ry(180), 1.05, col=False)
    sl(m, "deck", -0.9, 0.9, -0.2, 0, -35.0, -32.7, bevel=0, solid=True)
    for s in (-1, 1):
        m.collide((0.3, 2.6, 2.2), (s * 1.1, 1.2, -34.0))
    p.light((0, 2.2, -34.0), "#FFC98A", 1.0, 4, far=60)  # the way across to a docked ship is not black
    p.point("bay_collar", "bay", (0, 0, -34.0), 2.0, label="Docking collar")
    # scan booth hull, glass towards the lane
    shell(m, g, 6.6, 14.6, -8, 4, -0.7, 4.3, sides="nse", base=0.5, top=0.7, foot=0,
          holes=[("e", -2, 5.9, 2.0, 3.8), ("n", 12.6, 1.9, 2.0, 3.8), ("s", 12.6, 1.9, 2.0, 3.8)])
    armour(m, [(6, -0.7, -8.5), (15.1, -0.7, -8.5), (15.1, -0.7, 4.5), (6, -0.7, 4.5)], g, 2, (2, 5), (0.05, 0.2), paint="belly", solid=0)
    # body: two blunt pyramids set base to base, seen from anywhere as a cut stone
    belt = [(-11, -11), (-6, -15.5), (6, -15.5), (9, -11), (9, 12), (6, 18), (-6, 18), (-11, 12)]
    P = lambda k, y, cx=-1.0, cz=1.0: [np.array([cx + (x - cx) * k, y, cz + (z - cz) * k]) for x, z in belt]
    ringq = lambda lo, hi: [[hi_a, hi_b, lo_b, lo_a][::-1] for (lo_a, lo_b), (hi_a, hi_b) in
                            ((((lo[(i + 1) % 8], lo[i]), (hi[(i + 1) % 8], hi[i]))) for i in range(8))]
    levels = [(0.34, -15), (0.82, -4.5), (1.0, -0.6), (1.0, 4.2), (0.8, 8.5), (0.36, 19)]
    for (k0, y0), (k1, y1) in zip(levels[:-1], levels[1:]):
        for q in ringq(P(k0, y0), P(k1, y1)):
            c = sum(q) / 4
            if y0 == -0.6 and (abs(c[0]) < 2 and c[2] < -10 or c[0] > 8.5):  # arm and booth pass through here
                continue
            armour(m, q, g, 2.0, (1.8, 5), (0.06, 0.32), paint="belly" if y1 < 0 else "grey", studs=0.09)
    for y0, z0, x0 in ((-0.6, -15.5, 1), (-0.6, -15.5, -1)):  # beside the arm
        a, b = sorted((x0 * 2.5, x0 * 6))
        armour(m, [(b, -0.6, z0), (a, -0.6, z0), (a, 4.2, z0), (b, 4.2, z0)], g, 2.0, (1.4, 3), (0.06, 0.3))
    armour(m, [(2.5, 3.8, -15.5), (-2.5, 3.8, -15.5), (-2.5, 4.2, -15.5), (2.5, 4.2, -15.5)], g, 1, (2, 3), (0.06, 0.2))
    for z0, z1 in ((-11, -8.5), (4.5, 12)):  # beside the booth
        armour(m, [(9, -0.6, z1), (9, -0.6, z0), (9, 4.2, z0), (9, 4.2, z1)], g, 2.0, (1.4, 4), (0.06, 0.3))
    for k, y in ((0.34, -15), (0.36, 19)):
        mat, c = mc("mid")
        m.prism(mat, [(q[0], q[2]) for q in P(k, y)], 0.4, (0, y - 0.2, 0), color=c)
    m.collide((17, 5, 27), (-1, 6.4, 1)).collide((9, 11, 14), (-1, 13.5, 1)).collide((17, 5, 27), (-1, -3.4, 1)).collide((8, 10, 13), (-1, -10, 1))
    for x, w in ((-9, 3.6),):
        m.collide((w, 5, 24), (x, 1.8, 1))
    m.collide((13, 4.8, 4.5), (0, 1.8, 15.4)).collide((3.2, 4.8, 4), (4.6, 1.8, -13)).collide((3.2, 4.8, 4), (-4.6, 1.8, -13))
    # frame and the two arms that hold it
    frame(m, g)
    for y in (-11.0, 13.0):
        a, b = np.array([3.0, y * 0.75, 1.0]), np.array([LANE - HW - 4.6, y, 0])
        m.beam(mc("mid")[0], a, b, 2.4, 2.0, color=mc("mid")[1])
        m.collide((np.linalg.norm(b - a), 2.4, 2.4), (a + b) / 2, rz(np.degrees(np.arctan2(b[1] - a[1], b[0] - a[0]))))
    bx(m, "belly", (14.5, 3.4, 0.7), (LANE, HT + 2.27, -2.6), bevel=0.05)
    bx(m, "belly", (11.5, 1.7, 0.7), (LANE, -HT - 2.6, -2.61), bevel=0.05)
    m.text("paint_white", "PICKET 9", 2.4, (LANE, HT + 1.4, -3.0), ry(180), depth=0.1, track=0.15)
    m.text("lamp_amber", "HOLD FOR SCAN", 1.1, (LANE, -HT - 3.0, -3.0), ry(180), depth=0.08, track=0.12)
    p.own_mesh("picket", m)
    p.put("ob_ex_turret", (-1, 19.2, 1), 150, 0.62)
    p.put("ob_ex_turret", (-1, -15.2, 1), rot=rz(180) @ ry(30), scale=0.58)
    for s in (-1, 1):
        p.put("ob_ex_radiator", (-11.0, 2.0 + 0 * s, 1 + s * 7), rot=rz(-90) @ ry(90), scale=(0.75, 0.9, 0.75))
    p.put("ob_ex_mast", (LANE + HW + 2.5, HT + 5.4, 0), 0, 0.5)
    p.put("ob_ex_mast", (LANE - HW - 2.5, HT + 5.4, 0), 0, 0.4)
    # hall: papers, search benches, scan gate
    p.put("ob_p_scan_gate", (0, 0, -11.6))
    p.put("ob_p_counter_papers", (-3.2, 0, -0.6), 0, 0.85)
    p.point("term_customs", "terminal", (-3.2, 0, -2.2), 1.7, label="Papers and fines")
    p.put("ob_p_table_b", (3.4, 0, -5.4))
    p.put("pr_crate_white", (4.6, 0, 1.6), 6)
    p.put("pr_crate_orange", (4.4, 0, 2.95), -4, 0.8)
    p.put("ob_p_jobs", (-3.8, 0, 4 - TALL - 0.1), 180, 0.85)
    p.point("term_jobs", "terminal", (-3.8, 0, 2.2), 1.6, label="Bounties and escorts")
    p.put("ob_p_lockers_kit", (-4.2, 0, -7.7))
    # booth
    for z, k in ((-6, "_b"), (-2, ""), (2, "_c")):
        p.put("ob_p_console" + k, (13.9, 0, z), -90)
        p.put("ob_p_chair", (12.6, 0, z), 90)
    p.put("ob_p_shelf", (8.4, 0, -8 + TALL + 0.28), 0)
    p.point("term_scan", "terminal", (12.0, 0, -2), 1.6, label="Lane scanner")
    # holding cell, bunks
    p.put("ob_p_cell", (-2.2, 0, 10.6), 90)
    p.put("ob_p_cell_side", (-4.1, 0, 8.6), 180)
    p.put("ob_p_lockers", (-4.1, 0, 4.9))
    p.put("ob_p_bunk", (-4.4, 0, 12.6 - TALL - 0.5), 180)
    p.put("ob_p_bunk_b", (4.6, 0, 12.6 - TALL - 0.5), 180)
    p.put("ob_p_medbed", (4.2, 0, 6.4), 90)
    p.put("ob_p_gunrack", (5.7, 0, 9.4), -90, 0.9)
    p.point("bed_1", "bed", (3.4, 0, 10.4), 1.6, label="Sleep")
    p.point("bed_med_1", "bed", (4.2, 0, 7.8), 1.5, label="Medical bed")
    p.spawn("npc_customs", (-3.2, 0, 0.6), 0)
    p.spawn("npc_scanner", (11.4, 0, -5.0), -90)
    inside(p, "dock_arm", -2, 2, -32.6, -8.6)
    inside(p, "hall", -6, 6, -8, 4, energy=2.8)
    inside(p, "booth", 6.6, 14.6, -8, 4, color="#CFE4EA", energy=2.4)
    inside(p, "holding", -6, 6, 4.6, 12.6, color="#F4E9D4", energy=2.0)
    p.volume("gravity_arm", "gravity", (0, 1.5, -21.7), (4.4, 4.4, 27.0), (0, -9.81, 0))  # to the end of the collar
    p.volume("gravity_body", "gravity", (4.3, 1.5, 2.3), (21, 4.4, 21), (0, -9.81, 0))
    p.volume("scan_lane", "job", (LANE, 0, 0), (2 * HW, 2 * HT, 12))
    for s in (-1, 1):
        p.light((LANE + s * (HW - 1), 0, 0), "#8FE6B0", 5, 15, far=700)
    p.view("outside", (-34, 26, -78), (20, 0, 0), 60)
    p.view("booth", (8.0, 1.8, 2.6), (16, 1.6, -5), 84)
    p.view("hall", (4.6, 1.75, -7.0), (-3.4, 1.1, 2), 84)
    p.view("arm", (0, 1.7, -31.4), (0, 1.5, -10), 78)
    return p
