"""Last Light: a storm shelter for whoever reaches it, on the frozen sea of Sill. Type: shelter.

Put it on Sill at lat 26.957, lon 10.145, y = 0 set 0.6 m above the ice there. Nobody is stationed here. It is orange so that it can be found.
"""
import math

import numpy as np

from ..kit import drift
from ..kit.mesh import Mesh, rx, ry, rz
from ..kit.place import Place
from ..kits.ostrell import KIT as OSTRELL, armour, bx, mc, plate, sl
from ..kits.station import KIT as STATION
from ..ostrell.common import deck, door, ground, inside, outer_door, pad, ramp, room, slab

F = 1.2  # floor height, clear of drifting snow


def build():
    p = Place("ostrell_ice_shelter", [OSTRELL, STATION])
    g = np.random.default_rng(504)
    m = Mesh()
    p.spawn("pad", (0, 0, -15), 180)
    slab(m, -22.5, 22.5, -56, -9, mat="steel_dark", color=0.8, depth=2.5)
    ramp(m, -22.5, -30, 90, drop=2.5, run=12, mat="steel_dark")
    drift.round_yards(m, [(-22.5, 22.5, -56, -9)], 6, clear=[(-3, 3, -9, 0)], lap=1.6, **drift.lie(p, drift.ICE))
    deck(m, -22.5, 22.5, -56, -9, (0, 0, -33))
    drift.tongues(m, (-22.5, 22.5, -56, -12), 8, 73, **drift.lie(p, drift.ICE))
    pad(p, m, "pad_1", 0, -33, 42, 42, "1")
    # one room and an airlock
    room(p, -2, 2, -5.0, -1.0, F, run=True, special={("n", 0): "ob_bulkhead_door", ("s", 0): "ob_bulkhead_door", ("w", 0): "ob_wall_service"})
    room(p, -2, 2, -0.4, 7.6, F, special={("n", 0): "ob_bulkhead_door", ("s", 0): "ob_bulkhead", ("e", 1): "ob_wall_rail"})
    outer_door(p, m, "door_outer", "n", 0, -5.0, F, 1.7)
    door(p, "door_inner", (0, F, -0.7))
    # tent-shaped hull on skids: two long slabs meeting in a ridge
    z0, z1, w0, w1, top = -6.3, 8.9, 4.8, 0.45, 7.0
    for s in (-1, 1):
        for a, b, c in ((0.0, 0.52, "orange_panel"), (0.52, 0.66, "white_panel"), (0.66, 1.0, "orange_panel")):
            x = [s * (w0 + (w1 - w0) * t) for t in (a, b)]
            y = [0.45 + (top - 0.45) * t for t in (a, b)]
            lt, rt = (z1, z0) if s > 0 else (z0, z1)
            q = [(x[0], y[0], lt), (x[0], y[0], rt), (x[1], y[1], rt), (x[1], y[1], lt)]
            armour(m, q, g, 1.5, (1.6, 3.6), (0.03, 0.1), (0.75, 1.0), c, 0.03, solid=0.3)
        for z in (-5.6, -2.2, 1.3, 4.8, 8.2):  # ribs down to feet frozen into the ice
            bot, tip = np.array([s * (w0 + 0.75), -0.3, z]), np.array([s * (w1 + 0.1), top + 0.1, z])
            m.beam(mc("mid")[0], bot, tip, 0.35, 0.3, color=mc("mid")[1])
            bx(m, "belly", (1.3, 1.6, 1.0), bot - [0, 0.55, 0], bevel=0.08)
        m.box("steel_dark", (0.5, 0.5, 15.4), (s * 3.2, 0.15, 1.3), bevel=0.05)
    bx(m, "mid", (1.3, 0.35, 15.6), (0, top + 0.1, 1.3), bevel=0.05)
    w0, w1, top = w0 - 0.03, w1 - 0.02, top - 0.02  # end walls a little inside the skin
    tri = [(-w0, 0.45), (-0.98, 0.45), (-0.98, F + 2.55), (0.98, F + 2.55), (0.98, 0.45), (w0, 0.45), (w1, top), (-w1, top)]
    plate(m, "orange_panel", tri, 0.2, (0, 0, z0 + 0.2), ry(180))
    plate(m, "orange_panel", [(-w0, 0.45), (w0, 0.45), (w1, top), (-w1, top)], 0.2, (0, 0, z1 - 0.2))
    m.collide((7.6, 3.2, 0.3), (0, 2.0, z1))
    m.collide((2.6, 2.6, 0.3), (-2.3, 1.7, z0)).collide((2.6, 2.6, 0.3), (2.3, 1.7, z0))
    for z, r in ((z0, ry(180)), (z1, ry(0))):
        m.text("paint_white", "6", 1.3, (0, 4.75, z), r, depth=0.02)
    bx(m, "belly", (4.4, 0.2, 13.6), (0, F - 0.4, 1.3))
    # ramp with a rope rail
    L, rise = 4.8, F
    ang = np.degrees(np.arctan2(rise, L))
    q = rx(-ang)
    mid = np.array([0, rise / 2 - 0.08, -6.95 - L / 2])
    m.box("grating", (1.9, 0.04, np.hypot(L, rise)), mid + [0, 0.06, 0], q, bevel=0)
    bx(m, "mid", (2.0, 0.12, np.hypot(L, rise)), mid - [0, 0.02, 0], q)
    m.collide((1.9, 0.2, np.hypot(L, rise) + 0.1), mid - [0, 0.02, 0], q)
    sl(m, "deck", -0.95, 0.95, F - 0.25, F, -7.0, -6.4, solid=True)
    for s in (-1, 1):
        for i in range(4):
            z = -7.1 - 1.45 * i
            m.rod("orange", (s * 1.0, 0, z), (s * 1.0, 1.05 + max(0, F - i * 0.36), z), 0.03, seg=14, caps=True)
        m.rod("yellow", (s * 1.0, 1.05 + F, -7.1), (s * 1.0, 1.17, -11.45), 0.022, seg=12, caps=True)
        m.collide((0.08, 1.1, np.hypot(L, rise)), mid + [s * 1.0, 0.6, 0], q)
    # snow blown up against the windward side
    def heap(u, v):
        a = math.sin(math.pi * u)
        h = 2.1 * a ** 0.6 - 0.15 + 0.12 * math.sin(9 * u) * a
        x0 = w0 - 0.12 - (w0 - w1) / (top - 0.45) * max(h - 0.45, 0)       # its upper edge lies inside the leaning skin
        x1, z = 5.0 + 6.4 * a ** 0.5 + 0.5 * math.sin(11 * u) * a, 8.5 - 14.4 * u
        return x0 + (x1 - x0) * v, (h + 0.55) * (1 - v) ** 2 - 0.55 + 0.05 * math.sin(7 * v + 13 * u) * v * (1 - v) * 4, z + (z - 1.3) * 0.25 * v
    k = Mesh().sheet(drift.ICE["mat"], heap, 32, 12, color=drift.lie(p, drift.ICE)["color"], both=False)
    m.merge(drift.lay(k, drift.heading(p)))
    for ln, z in ((9.0, 1.3), (12.0, 1.3)):
        h = 1.55 if ln < 10 else 0.9
        m.collide((4.6, 0.5, ln), (5.6 + (12 - ln) * 0.05, h / 2 - 0.35, z), rz(-math.degrees(math.atan2(h, 4.4))))
    p.own_mesh("shelter", m)
    p.put("ob_ex_mast", (0, top + 0.22, 5), 0, 0.42)
    top += 0.02
    b = Mesh()
    b.lathe("steel_dark", [(0, 0), (0.45, 0), (0.45, 0.04), (0.36, 0.06), (0.35, 0.44), (0.42, 0.46), (0.42, 0.52), (0, 0.52)], (0, top + 0.25, -4.6), seg=32, crease=40)
    b.lathe("lamp_amber", [(0.36, 0.52), (0.38, 0.75), (0.34, 1.0), (0.2, 1.14), (0, 1.18)], (0, top + 0.25, -4.6), seg=32, crease=70)
    for i in range(6):  # guard
        q = ry(60 * i)
        b.tube("steel_satin", [np.array([0, top + 0.25, -4.6]) + q @ np.array(v) for v in ((0.4, 0.5, 0), (0.43, 0.8, 0), (0.38, 1.08, 0), (0.2, 1.24, 0), (0, 1.27, 0))], 0.012, 8)
    p.own_mesh("beacon", b)
    p.light((0, top + 1.6, -4.6), "#FFA640", 9, 40, far=900)
    for s in (-1, 1):
        p.put("pr_cone", (s * 2.2, 0, -10.8))
    # what a lost pilot needs
    p.put("ob_p_bunk", (1.16, F, 5.9), -90)
    p.put("ob_p_bunk", (-1.16, F, 5.9), 90, tint="#FFF4E0")
    p.put("ob_p_heater", (0, F, 7.25), 180)
    p.put("ob_p_lockers", (-1.7, F, 1.4), 90, (0.9, 1, 0.8))
    p.put("ob_p_jumpseat", (1.6, F, 1.0), -90)
    p.put("ob_p_jumpseat", (1.6, F, 2.0), -90)
    p.put("ob_p_radio", (1.66, F, 3.1), -90)
    p.put("ob_p_bottle", (1.98, F + 0.3, -3.6), -90)
    p.point("bed_1", "bed", (0, F, 5.4), 1.6, label="Sleep")
    p.point("term_supplies", "terminal", (-0.7, F, 1.4), 1.4, label="Emergency supplies")
    p.point("term_beacon", "terminal", (0.4, F, 2.6), 1.4, label="Call for rescue")
    p.spawn("shelter", (0, F, 3.2), 0)
    inside(p, "airlock", -2, 2, -5, -1, F, "#DDE9F0", 1.6)
    inside(p, "shelter", -2, 2, -0.4, 7.6, F, "#FFC98A", 2.4)
    ground(p, "#E9F3FA", y=-0.35, clear=70, amp=2.5, seed=21, mat="white")
    p.view("outside", (-17, 5, -24), (0, 3.2, 1), 58)
    p.view("inside", (0, F + 1.75, 0.1), (0, F + 1.0, 7), 86)
    return p
