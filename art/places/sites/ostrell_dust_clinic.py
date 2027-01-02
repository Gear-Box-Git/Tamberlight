"""Leeward: a field clinic under a mound of sand at the edge of Oru's dust storm. Type: clinic.

Put it on Oru at lat -18.348, lon 47.391, y = 0 set 1.9 m above the ground there, under the 310 m cliff, with -Z (the way in) facing north.
Floors are at ground level and the mound is piled over them, because the world's ground cannot be dug into.
"""
import math

import numpy as np

from ..kit import drift
from ..kit.mesh import Mesh, rx, ry
from ..kit.place import Place
from ..kits.ostrell import KIT as OSTRELL, TALL, armour, bx, sl
from ..kits.station import KIT as STATION
from ..ostrell.common import DOOR_HOLE, deck, door, drum, ground, inside, outer_door, pad, ramp, room, shell, sign, slab


def mound(m, g, sand):
    """Smooth heap over the rooms, cut off flat at the front by the entrance wall."""
    a = [(g.random(2) * 0.3 + 0.08, g.random() * 6.3) for _ in range(5)]

    def f(u, v):
        x = -34 + 68 * u
        front = -1.4 - min(max(abs(x) - 17, 0) * 1.88, 12)  # spills forward behind the wing walls
        z = 32 + (front - 32) * v
        ex, ez = max(abs(x) - 15, 0) / 17, max(z - 17, 0) / 13 + max(-1.4 - z, 0) / 12
        d = min(math.hypot(ex, ez), 1.0)
        h = 5.6 * (0.5 + 0.5 * math.cos(math.pi * d)) - 3.0 * d
        return x, h + 0.16 * sum(math.sin(q[0] * x + q[1] * z * 1.3 + b) for q, b in a) * (1 - d * 0.6), z
    k = Mesh()
    k.sheet(sand["mat"], f, 68, 34, color=sand["color"], both=False)
    m.merge(drift.lay(k, sand["turn"]))
    m.collide((31.4, 1.0, 13.3), (0, 4.0, 5.85))      # fills the heap over the rooms, for ships
    # solid: flat pieces that follow the heap, in rows square to the walls so that none hangs out over the front
    front = lambda x: -1.4 - min(max(abs(x) - 17, 0) * 1.88, 12)
    at = lambda x, z: np.array(f((x + 34) / 68, (z - 32) / (front(x) - 32)))
    side = [*np.arange(15, 24, 0.5), 24, 26, 28, 30, 32, 34]
    xs = [*(-x for x in side[::-1]), *range(-13, 14, 2), *side]
    for x0, x1 in zip(xs, xs[1:]):
        zs = np.linspace(max(front(x0), front(x1)), 32, 23)
        for z0, z1 in zip(zs, zs[1:]):
            c = np.array([at(x, z) for x in (x0, x1) for z in (z0, z1)])
            if c[:, 1].max() < -0.4:
                continue
            x, z = (c[2] + c[3] - c[0] - c[1]) / 2, (c[1] + c[3] - c[0] - c[2]) / 2
            w, ln = np.linalg.norm(x), np.linalg.norm(z)
            x, y = x / w, np.cross(z, x)
            y /= np.linalg.norm(y)
            mid = c.mean(0)
            t = 1.2 if mid[1] > 5 else 0.8       # down to the filling, where that is
            low = c[:, 1].min() - t * y[1]
            if -0.6 < low < 0.4:                 # at the foot of the heap: well into the ground, which lies at -0.2
                t += (low + 0.7) / y[1]
            m.collide((w + 0.06, t, ln + 0.06), mid - y * (t / 2 + 0.03), np.column_stack([x, y, np.cross(x, y)]))


def build():
    p = Place("ostrell_dust_clinic", [OSTRELL, STATION])
    g = np.random.default_rng(503)
    m = Mesh()
    p.spawn("pad", (0, 0, -13), 180)
    slab(m, -22.5, 22.5, -59, -1, mat="pad_dry", color=1.0)
    slab(m, -20, 20, -1, 18, depth=1.0)
    ramp(m, -22.5, -40, 90, mat="pad_dry", color=1.0)
    drift.round_yards(m, [(-22.5, 22.5, -59, -1)], 9, clear=[(-20, 20, -3, 18)], lap=1.6, **drift.lie(p, drift.SAND))
    deck(m, -22.5, 22.5, -59, -1, (0, 0, -36), seams=False)
    drift.tongues(m, (-22.5, 22.5, -59, -12), 8, 72, **drift.lie(p, drift.SAND))
    pad(p, m, "pad_1", 0, -36, 42, 42, "+")
    mound(m, g, drift.lie(p, drift.SAND))
    # entrance wall, leaning back into the heap, with long wing walls against the wind
    for x0, x1 in ((-17, -3.0), (3.0, 17)):
        armour(m, [(x1, -1, -1.9), (x0, -1, -1.9), (x0, 6.2, -0.7), (x1, 6.2, -0.7)], g, 1.6, (1.8, 4.6), (0.05, 0.2), solid=0.6)
    armour(m, [(3, 4.3, -1.05), (-3, 4.3, -1.05), (-3, 6.2, -0.7), (3, 6.2, -0.7)], g, 1.6, (1.8, 4), (0.05, 0.2), solid=0.6)
    bx(m, "teal", (34.4, 0.6, 0.9), (0, 6.3, -0.75), bevel=0.05, solid=True)
    for s in (-1, 1):
        r = ry(-s * 28)
        for i in range(4):
            c = np.array([s * 17, 0, -1.6]) + r @ np.array([0, 0, -2.0 - 3.4 * i])
            bx(m, "mid", (0.8, 7.8 - 1.1 * i, 3.4), c + [0, (7.8 - 1.1 * i) / 2 - 3.0, 0], r, bevel=0.05, solid=True)
            top = 4.8 - 1.1 * i
            f = lambda x, y, z: c + [0, y, 0] + r @ np.array([x, 0, z])
            for e in (-1, 1):  # plates on both faces, and a coping
                armour(m, [f(0.4 * e, -0.3, 1.7 * e), f(0.4 * e, -0.3, -1.7 * e), f(0.4 * e, top - 0.06, -1.7 * e), f(0.4 * e, top - 0.06, 1.7 * e)], g, 1.3, (1.3, 2.4), (0.04, 0.09))
            bx(m, "belly", (1.08, 0.12, 3.46), c + [0, top + 0.02, 0], r, bevel=0.02)
            if i == 3:
                armour(m, [f(0.4, -0.3, -1.7), f(-0.4, -0.3, -1.7), f(-0.4, top - 0.06, -1.7), f(0.4, top - 0.06, -1.7)], g, 1.3, (0.8, 0.8), (0.04, 0.07))
    q = ry(180) @ rx(-10.5)  # on the front of the dust lock, where you land
    bx(m, "teal", (4.9, 0.68, 0.3), np.array([0, 3.36, -8.9]) + q @ np.array([0, 0.14, -0.148]), q, bevel=0.03)
    bx(m, "teal", (4.7, 0.5, 0.04), np.array([0, 3.36, -8.9]) + q @ np.array([0, 0.15, -0.032]), q, bevel=0)  # inside it, behind the letters
    m.text("paint_white", "LEEWARD CLINIC", 0.4, (0, 3.36, -8.9), q, depth=0.02, track=0.12)
    # dust lock: blowers strip the sand off before the ward
    room(p, -2, 2, -8.0, 0.0, run=True, special={("n", 0): "ob_bulkhead_door", ("s", 0): "ob_bulkhead_door"})
    outer_door(p, m, "door_dust", "n", 0, -8.0)
    shell(m, g, -2, 2, -8.0, -0.2, holes=[("n", 0, *DOOR_HOLE)], sides="nwe", y1=4.3, base=1.3)
    for z in (-6.2, -4.0, -1.8):
        for s in (-1, 1):
            p.put("ob_p_blower", (s * 1.96, 0, z), -90 * s)
    for i in range(14):
        sl(m, "teal", -1.2, 1.2, 0, 0.01, -7.6 + 0.5 * i, -7.4 + 0.5 * i, bevel=0)
    # triage in the middle, wards to each side, surgery and stores behind
    room(p, -6, 6, 0.6, 8.6, doors=(("n", 1), ("s", 1), ("w", 1), ("e", 1)), special={("n", 0): "ob_wall_service"})
    room(p, -14.6, -6.6, 0.6, 12.6, doors=(("e", 1),), special={("w", 1): "ob_wall_rail"})
    room(p, 6.6, 14.6, 0.6, 8.6, doors=(("w", 1),), special={("e", 0): "ob_wall_service"})
    room(p, -6, 6, 9.2, 17.2, doors=(("n", 1),), special={("e", 0): "ob_wall_service"})
    door(p, "door_triage", (0, 0, 0.3))
    door(p, "door_ward", (-6.3, 0, 6.6), 90)
    door(p, "door_surgery", (6.3, 0, 6.6), 90)
    door(p, "door_stores", (0, 0, 8.9))
    for t, at, yaw in (("WARD", (-5.35, 2.75, 6.6), 90), ("SURGERY", (5.35, 2.75, 6.6), -90), ("STORES", (0, 2.75, 7.95), 180)):
        sign(m, t, at, yaw)
    # vents and lit hatches standing out of the sand
    for x, z, s in ((-10.6, 6.6, 1.5), (10.6, 4.6, 1.5), (0, 13.2, 1.2), (0, 4.6, 1.7)):
        drum(m, g, x, z, ((s, 5.0), (s * 0.8, 6.9)), 0.3, course=0.9, wide=(0.8, 2))
        m.prism("window_warm", [(x + s * 0.6 * math.cos(a), z + s * 0.6 * math.sin(a)) for a in np.radians(45 * np.arange(8))], 0.05, (0, 6.9, 0))
    p.put("ob_ex_mast", (-13, 5, 13), 0, 0.5)
    p.own_mesh("clinic", m)
    # triage
    p.put("ob_p_counter_med", (-3.4, 0, 3.2), 0, 0.75)
    p.point("term_shop", "terminal", (-3.4, 0, 2.0), 1.5, label="Medicine")
    p.put("ob_p_medbed", (3.8, 0, 2.6), 90)
    for x in (2.6, 3.4, 4.2, 5.0):
        p.put("ob_p_jumpseat", (x, 0, 8.2), 180)
    p.put("ob_p_jobs", (-3.8, 0, 8.6 - TALL - 0.1), 180, 0.8)
    p.point("term_jobs", "terminal", (-3.6, 0, 6.9), 1.6, label="Rescue calls")
    p.point("bed_med_1", "bed", (3.8, 0, 4.0), 1.5, label="Medical bed")
    # ward: four beds
    for i, (x, z, yaw) in enumerate(((-13.1, 2.6, 90), (-13.1, 5.6, 90), (-13.1, 8.6, 90), (-8.2, 10.6, -90)), 2):
        p.put("ob_p_medbed", (x, 0, z), yaw)
        p.point(f"bed_med_{i}", "bed", (x + (1.6 if yaw > 0 else -1.6), 0, z), 1.5, label="Medical bed")
    p.put("ob_p_lockers_med", (-8.0, 0, 0.9))
    p.put("ob_p_heater", (-12.9, 0, 11.9), 150)
    # surgery
    p.put("ob_p_medbed", (10.6, 0, 4.4), 0, 1.1)
    p.put("ob_p_console_med", (13.9, 0, 4.4), -90)
    p.put("ob_p_chair", (12.7, 0, 5.4), 60)
    for x in (8.0, 10.0, 12.0):
        p.put("ob_p_lockers_med", (x, 0, 0.9))
    p.point("term_surgery", "terminal", (9.3, 0, 4.6), 1.5, label="Surgery")
    # stores, power, staff bunks
    p.put("ob_p_generator", (4.4, 0, 16.05), 180)
    for x in (-4.6, -2.4):
        p.put("ob_p_shelf_med" if x < -4 else "ob_p_shelf", (x, 0, 9.2 + TALL + 0.28))
    p.put("ob_p_bunk", (-4.6, 0, 17.2 - TALL - 0.5), 180)
    p.put("ob_p_bunk_b", (-1.8, 0, 17.2 - TALL - 0.5), 180)
    p.point("bed_1", "bed", (-1.8, 0, 15.0), 1.6, label="Sleep")
    p.spawn("npc_doctor", (9.0, 0, 6.8), 200)
    p.spawn("npc_triage", (-3.4, 0, 4.3), 0)
    inside(p, "dust_lock", -2, 2, -8, 0, color="#DDF2F0", energy=2.0)
    inside(p, "triage", -6, 6, 0.6, 8.6, color="#F6F4EC")
    inside(p, "ward", -14.6, -6.6, 0.6, 12.6, color="#FFE6C8", energy=2.0)
    inside(p, "surgery", 6.6, 14.6, 0.6, 8.6, color="#F2F8FF", energy=3.6)
    inside(p, "stores", -6, 6, 9.2, 17.2)
    p.put("ob_p_fuel", (14.2, 0, -8), -120)
    p.point("term_fuel", "terminal", (12.8, 0, -9.0), 1.8, label="Fuel")
    for s in (-1, 1):
        p.put("ob_ex_flood", (s * 15, 0, -13), 180 + s * 20)
        p.light((s * 14.6, 6.6, -14.6), "#FFD9A6", 5, 26, spot=60, aim=(-s * 0.5, -0.8, -0.8), far=260)
    ground(p, "#D9A27E", clear=64, amp=6, seed=12)
    p.view("outside", (-42, 17, -58), (2, 1, 4), 55)
    p.view("lock", (0, 1.7, -7.2), (0, 1.4, 3), 80)
    p.view("triage", (5.0, 1.7, 7.4), (-3.4, 1.1, 2.4), 84)
    p.view("ward", (-7.6, 1.75, 1.8), (-12.4, 0.8, 9.4), 82)
    return p
