"""Rimwatch: a five-sided fort on the edge of Vantry's canyon. Type: fort.

Put it on Oru at lat 21.304, lon 0.217, y = 0 set 1.2 m above the ground there, with -Z (the gate) facing away from the drop.
The rampart walk runs right round at y = 4. Prisoners are handed in at the keep.
"""
import math

import numpy as np

from ..kit import drift
from ..kit.mesh import Mesh, rx, ry
from ..kit.place import Place
from ..kits.ostrell import KIT as OSTRELL, TALL, armour, bx, mc, plate, teeth
from ..kits.station import KIT as STATION, stairs
from ..ostrell.common import DOOR_HOLE, UP, door, drum, ground, inside, octagon, outer_door, pad, rail, ramp, room, shell, sign, slab

SILL = 4.7  # of the firing notches: the plates outside end here
A, TOP, WALK = 44.0, 4.0, 5.0  # middle of a side from the centre, rampart height, its width
T = math.tan(math.radians(36))
GATE = 4.6


def ramparts(p, g):
    m = Mesh()
    for k in range(5):
        r = ry(72 * k)
        out, u = r @ np.array([0, 0, -1.0]), r @ np.array([-1.0, 0, 0])
        P = lambda c, d, y: u * c + out * d + UP * y
        face = lambda c0, c1, y0, y1, d0, d1: [P(c0 if c0 is not None else -d0 * T, d0, y0), P(c1 if c1 is not None else d0 * T, d0, y0),
                                               P(c1 if c1 is not None else d1 * T, d1, y1), P(c0 if c0 is not None else -d1 * T, d1, y1)]
        inner = lambda c0, c1, y0, y1: [P(c1, A - WALK, y0), P(c0, A - WALK, y0), P(c0, A - WALK, y1), P(c1, A - WALK, y1)]
        w = (A - WALK) * T
        kw = dict(course=1.6, wide=(1.8, 4.6), thick=(0.05, 0.2), solid=0.6)
        if k == 0:
            slope = 2.6 / 7.2  # how far the face runs in for each metre up
            for a, b in ((None, -GATE), (GATE, None)):
                armour(m, face(a, b, -4, SILL, A + 3.3, A + 0.18), g, **kw)
                armour(m, inner(a if a is not None else -w, b if b is not None else w, 0, TOP), g, tone=(0.4, 0.7), **{**kw, "studs": 0})
            armour(m, face(-GATE, GATE, 3.5, SILL, A + 2.6 - 5.5 * slope, A + 0.18), g, **kw)
            for s in (-1, 1):  # cheeks and the bridge over the gate
                c = P(s * (GATE + 0.2), A - 1.6, 1.0)
                bx(m, "mid", (0.4, 5, 6.86), c, r, bevel=0.05, solid=True)
                for i in range(4):
                    bx(m, "yellow" if i % 2 else "black", (0.5, 0.5, 0.06), P(s * (GATE + 0.2), A + 1.81, 0.6 + 0.5 * i), r, bevel=0)
            bx(m, "mid", (2 * GATE, 0.5, WALK), P(0, A - WALK / 2, TOP - 0.3), r, bevel=0, solid=True)
            q = r @ ry(180) @ rx(-19.8)
            bx(m, "belly", (6.4, 1.3, 0.3), P(0, A + 1.2, 3.95) + q @ np.array([0, 0.3, -0.148]), q, bevel=0.03)
            m.text("paint_white", "RIMWATCH", 0.8, P(0, A + 1.2, 3.95), r @ ry(180) @ rx(-19.8), depth=0.03, track=0.12)
        else:
            armour(m, face(None, None, -4, SILL, A + 3.3, A + 0.18), g, **kw)
            armour(m, inner(-w, w, 0, TOP), g, tone=(0.4, 0.7), **{**kw, "studs": 0})
        # walk, parapet with firing notches
        for a, b in ((-A * T, -GATE), (-GATE, GATE), (GATE, A * T)):
            e = lambda c, d: c if abs(c) == GATE else math.copysign(d * T, c)  # mitred at the corners of the fort
            o = [P(e(c, d), d, 0)[[0, 2]] for c, d in ((a, A - 0.4), (b, A - 0.4), (b, A - WALK - 0.035), (a, A - WALK - 0.035))]
            m.prism("steel_dark", o, 0.3, (0, TOP - 0.3, 0), color=mc("deck")[1])
        m.collide((2 * (A - 0.4) * T, 0.4, WALK), P(0, A - WALK / 2, TOP - 0.2), r)
        bx(m, "mid", (2 * A * T, 0.14, 0.62), P(0, A + 0.16, SILL + 0.02), r, bevel=0.03, solid=True)     # coping over the plates, under the notches
        L = 2 * (A - 6.5) * T
        n = 12
        for i in range(n):
            c = -L / 2 + L * (i + 0.5) / n
            bx(m, "mid", (L / n * 0.72, 1.2, 0.5), P(c, A - 0.3, TOP + 0.6), r, bevel=0.06)
            bx(m, "belly", (L / n, 0.7, 0.45), P(c, A - 0.3, TOP + 0.35), r, bevel=0)
        m.collide((L, 1.2, 0.5), P(0, A - 0.3, TOP + 0.6), r)
        # inner rail, with a gap where a stair comes up
        gap = 1.25 if k in (1, 4) else 0
        e = (A - WALK) * T - 0.2
        for a, b in (((-e, -gap), (gap, e)) if gap else ((-e, e),)):
            rail(m, P(a, A - WALK + 0.1, TOP), P(b, A - WALK + 0.1, TOP))
        if gap:
            m.merge(stairs(Mesh(), TOP, 6.0, 2.2, "steel_dark"), P(0, A - WALK - 6.05, 0), r)
        p.put("ob_ex_flood", P(-11, A - WALK - 0.6, 0), 72 * k)
        p.light(P(-11, A - WALK - 2.4, 6.6), "#FFE2B4", 4.5, 22, spot=62, aim=-out * 0.8 - UP, far=260)
        for x in (-12.5, 12.5):  # a lamp on the rail, so the walk can be seen at night
            q = P(x, A - WALK + 0.1, TOP)
            m.rod("steel_dark", q + UP * 1.06, q + UP * 1.3, 0.02, seg=8)
            bx(m, "steel_dark", (0.26, 0.05, 0.16), q + UP * 1.32, r, bevel=0.01)
            m.box("lamp_warm", (0.2, 0.012, 0.1), q + UP * 1.291, r, bevel=0)
            p.light(q + out * 0.5 + UP * 1.5, "#FFD9A0", 3.0, 16, far=120)
        p.collide((2 * w, 1.0, A - WALK / 2), P(0, (A - WALK / 2) / 2, -0.5), r)
        # corner towers
        v = ry(72 * k + 36) @ np.array([0, 0, -1.0]) * (A / math.cos(math.radians(36)) + 2.5)
        drum(m, g, v[0], v[2], ((8.8, -4), (7.2, TOP + 0.02)), 0.6)
        ringpts = octagon(7.0, TOP, v[0], v[2])
        for i in range(8):
            a, b = ringpts[i], ringpts[(i + 1) % 8]
            c = (a + b) / 2
            if (c - v) @ v > 100:
                q = np.column_stack([(b - a) / np.linalg.norm(b - a), UP, np.cross((b - a) / np.linalg.norm(b - a), UP)])
                bx(m, "mid", (np.linalg.norm(b - a) + 0.2, 1.2, 0.5), c + UP * 0.6, q, bevel=0.05, solid=True)
        yaw = math.degrees(math.atan2(v[0], v[2]))
        p.put("ob_ex_turret", v + UP * TOP, yaw + (-14, 9, 0, -8, 12)[k], 0.72)
    # yard floor and the road in
    y = [(ry(72 * k + 36) @ np.array([0, 0, -1.0]) * ((A - 2) / math.cos(math.radians(36))))[[0, 2]] for k in range(5)]
    m.prism("apron_dry", y, 1.5, (0, -1.51, 0))  # a little low, so room floors win
    slab(m, -GATE, GATE, -A - 16, -A + 6, 0, 4.0, "apron_dry", 0.9)
    ramp(m, 0, -A - 16, 0, 2 * GATE, mat="apron_dry", color=0.9)
    drift.round_yards(m, [(-GATE, GATE, -A - 16, -A - 2)], 3, clear=[(-99, 99, -A - 3.3, 99)], lap=0.8, **drift.lie(p, drift.SAND))
    p.own_mesh("ramparts", m)
    # gate: one sawtooth slab that slides into the wall
    d = Mesh()
    o = [(-GATE, 0), (GATE, 0), (GATE, 3.45), (-GATE, 3.45)]
    plate(d, "mid", o, 0.4, (0, 0, -0.2))
    for z in (-0.24, 0.24):
        for i in range(5):
            bx(d, "grey", (1.5, 2.9, 0.12), (-3.6 + 1.8 * i, 1.72, z), bevel=0.04)
        e = teeth(-GATE, GATE, 1.7, 6, 0.4)
        for i in range(12):
            (a, u), (b, v) = e[i], e[i + 1]  # a bar welded across the plates, mitred where it turns and cut flush with the gate
            d.prism("yellow" if i % 2 else "black", [(a, -u - 0.2), (b, -v - 0.2), (b, -v + 0.2), (a, -u + 0.2)], 0.12, (0, 0, 0.195 if z > 0 else -0.315), rx(90))
    d.collide((2 * GATE, 3.45, 0.66), (0, 1.72, 0))
    p.moving("bay_gate", "bay", d, (0, 0, -A + 2.6), (2 * GATE + 0.3, 0, 0), 6.0, radius=5.5, use_at=(3.4, 0, -A + 6.2))


def keep(p, g):
    m = Mesh()
    # hall and cells, one behind the other
    room(p, -6, 6, 8.6, 16.6, doors=(("n", 1), ("s", 1)), special={("w", 1): "ob_wall_service", ("e", 0): "ob_wall_rail"})
    room(p, -6, 6, 17.2, 25.2, doors=(("n", 1),), special={("s", 0): "ob_wall_rail", ("s", 2): "ob_wall_rail"})
    door(p, "door_cells", (0, 0, 16.9))
    outer_door(p, m, "door_keep", "n", 0, 8.6)
    shell(m, g, -6, 6, 8.6, 25.2, holes=[("n", 0, *DOOR_HOLE)], y1=5.4, base=1.4)
    drum(m, g, 0, 17, ((5.2, 5.4), (4.2, 9.6)), 0.5)
    for i, (x, h) in enumerate(((-1.5, 0.45), (1.6, 0.3))):
        p.put("ob_ex_mast", (x, 9.6, 18), 30 * i, h)
    p.put("ob_ex_array", (0, 9.6, 15.6), 180, 0.45)
    sign(m, "CELLS", (0, 2.75, 15.95), 180)
    p.own_mesh("keep", m)
    p.put("ob_p_counter", (-3.0, 0, 13.4), 0, 0.8)
    p.put("ob_p_jobs", (3.6, 0, 16.6 - TALL - 0.1), 180, 0.9)
    p.put("ob_p_gunrack", (4.4, 0, 8.9))
    p.put("ob_p_lockers_kit", (-4.4, 0, 8.9))
    p.put("ob_p_table", (3.4, 0, 12.2))
    p.point("term_shop", "terminal", (-3.0, 0, 12.2), 1.6, label="Fort stores")
    p.point("term_jobs", "terminal", (3.6, 0, 14.8), 1.7, label="Bounties")
    for s in (-1, 1):  # cells each side of a clear middle
        p.put("ob_p_cell", (s * 2.2, 0, 23.2), 90)
        p.put("ob_p_cell_side", (s * 4.1, 0, 21.2), 90 - 90 * s)
        p.put("ob_p_bunk" if s < 0 else "ob_p_bunk_b", (s * 4.6, 0, 25.2 - TALL - 0.5), 180)
    p.put("ob_p_terminal_hold", (-1.2, 0, 18.4), 0)
    p.point("term_prisoner", "terminal", (-0.6, 0, 19.4), 1.6, label="Hand over a prisoner")
    p.point("bed_1", "bed", (4.6, 0, 23.0), 1.6, label="Sleep")
    p.spawn("npc_keeper", (-3.0, 0, 14.4), 0)
    inside(p, "hall", -6, 6, 8.6, 16.6, color="#F4E9D4")
    inside(p, "cells", -6, 6, 17.2, 25.2, color="#E6EEF0", energy=1.8)


def build():
    p = Place("ostrell_canyon_fort", [OSTRELL, STATION])
    g = np.random.default_rng(501)
    p.spawn("gate", (0, 0, -A - 10), 180)
    ramparts(p, g)
    keep(p, g)
    m = Mesh()
    pad(p, m, "pad_1", 0, -15, 42, 42, "1")
    p.own_mesh("marks", m)
    p.put("ob_p_fuel", (-24, 0, 10), 125)
    p.point("term_fuel", "terminal", (-22.5, 0, 9.0), 1.8, label="Fuel")
    p.put("ob_p_repair", (25, 0, 11), -140)
    p.point("term_repair", "terminal", (22.7, 0, 8.6), 2.0, label="Repair")
    for x, z, a, c in ((-10, 9, 5, "green"), (-11.4, 9.6, -8, "green"), (10.4, 9.6, 14, "white"), (10.2, 11.2, 0, "green")):
        p.put(f"pr_crate_{c}", (x, 0, z), a, tint="#C9CEC4")
    for x, yaw in ((-3.0, 0), (3.0, 0)):
        p.put("ob_p_barrier", (x, 0, -A - 4), 180)
    p.spawn("npc_gate", (3.4, 0, -A + 7), 180)
    p.spawn("npc_rampart", (0, TOP, -A + 2.4), 180)
    ground(p, "#D9A27E", clear=76, amp=7, seed=5)
    p.view("outside", (-52, 30, -100), (2, 1, 0), 55)
    p.view("yard", (12, 1.8, -34), (-4, 3.2, 10), 78)
    p.view("rampart", (-12, 5.8, -41.6), (30, 4.2, -38), 75)
    p.view("cells", (-0.4, 1.7, 17.9), (3.4, 1.1, 24.6), 82)
    return p
