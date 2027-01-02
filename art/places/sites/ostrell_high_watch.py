"""High Watch: a relay tower on a mesa, 36 m up to a glazed watch room and an open balcony. Type: relay.

Put it on Oru at lat 35.304, lon -16.377, y = 0 set 1.4 m above the ground there, on the flat top with a 490 m drop beside it.
"""
import numpy as np

from ..kit import drift
from ..kit.mesh import Mesh, align_y, catenary, rx, ry
from ..kit.place import Place
from ..kits.ostrell import H, KIT as OSTRELL, KNEE, LEAN, TALL, armour, bx, mc, plate
from ..kits.station import KIT as STATION
from ..stackhouse import dressing as D
from ..ostrell.common import DOOR_HOLE, UP, bxrim, ground, inside, lift, octagon, outer_door, deck, pad, rail, ramp, room, shell, slab

Y = 36.0


def build():
    p = Place("ostrell_high_watch", [OSTRELL, STATION])
    g = np.random.default_rng(502)
    m = Mesh()
    p.spawn("pad", (0, 0, -16), 180)
    slab(m, -22.5, 22.5, -60, 16, depth=4.0, mat="pad_dry", color=1.0, edge="yellow")
    ramp(m, 22.5, -10, -90)
    drift.round_yards(m, [(-22.5, 22.5, -60, 16)], 8, lap=1.2, **drift.lie(p, drift.SAND))
    deck(m, -22.5, 22.5, -60, -14, (0, 0, -37), seams=False)
    drift.tongues(m, (-22.5, 22.5, -60, -16), 8, 74, **drift.lie(p, drift.SAND))
    pad(p, m, "pad_1", 0, -37, 42, 42, "HW")
    # ground hall: power and stores round the foot of the lift
    room(p, -6, 6, -6.4, 1.6, doors=(("n", 1),), special={("s", 1): None, ("w", 0): "ob_wall_service", ("e", 1): "ob_wall_rail"})
    p.put("ob_bulkhead_door", (0, 0, 1.6), 180)
    outer_door(p, m, "door_foot", "n", 0, -6.4)
    shell(m, g, -6, 6, -6.4, 6.4, holes=[("n", 0, *DOOR_HOLE)], base=2.4, top=0.5, y1=4.6, roof=False)
    for x0, x1, z0, z1 in ((-6.5, 6.5, -6.9, 2.1), (-6.5, -2.1, 2.1, 6.9), (2.1, 6.5, 2.1, 6.9), (-2.1, 2.1, 6.3, 6.9)):  # its roof, open where the lift goes through
        armour(m, [(x0, 4.6, z1), (x1, 4.6, z1), (x1, 4.6, z0), (x0, 4.6, z0)], g, 1.5, (1.4, 3.6), (0.04, 0.16), paint="mid", studs=0.12, solid=0.4)
    bxrim(m, -6.5, 6.5, -6.9, 6.9, 4.6)
    for y in (0, Y):  # close the wedge between the flat lift wall and the leaning walls beside it
        for s in (-1, 1):
            plate(m, "grey", [(0, KNEE), (0, H), (LEAN + 0.1, H)], 0.1, (s * 2.05 - 0.05, y, 1.6), ry(90))
    # watch room, glass on three sides
    room(p, -6, 6, -10.4, 1.6, Y, doors=(("w", 2), ("e", 2)),
         special={**{("n", i): "ob_wall_window" for i in range(3)}, **{(s, i): "ob_wall_window" for s in "we" for i in (0, 1)}, ("s", 1): None})
    p.put("ob_bulkhead_door", (0, Y, 1.6), 180)
    lift(p, 4.2, Y, "lift_watch", 12.0, "door_lift_low", "door_lift_high", ("Ground", "Watch room"))
    for s in ("w", "e"):
        outer_door(p, m, f"door_balcony_{s}", s, -6 if s == "w" else 6, -0.4, Y)
    holes = [("n", 0, 5.9, 1.3, 3.1)] + [(s, -6.4, 3.9, 1.3, 3.1) for s in "we"] + [(s, -0.4, *DOOR_HOLE) for s in "we"]
    shell(m, g, -6, 6, -10.4, 6.6, Y, Y + 4.2, holes, base=0.55, top=0.9, foot=0)
    # balcony ring, open round the lift shaft
    R, cz = 14.0, -2.0
    o = octagon(R, Y, 0, cz)
    mat, c = mc("mid")
    # a little below the room floors, and cut away under them, so that nothing flickers
    m.prism(mat, o[:, [0, 2]], 0.488, (0, Y - 0.5, 0), holes=[[(-5.98, -10.38), (5.98, -10.38), (5.98, 1.62), (2.2, 1.62), (2.2, 6.4), (-2.2, 6.4), (-2.2, 1.62), (-5.98, 1.62)]], color=c)
    m.slab(mat, -6.1, 6.1, Y - 0.49, Y - 0.32, -10.5, 1.7, bevel=0, color=c)
    w = R * np.cos(np.radians(22.5))
    h = R * np.sin(np.radians(22.5))
    for x0, x1, z0, z1 in ((-w, -2.1, cz - h, cz + h), (2.1, w, cz - h, cz + h), (-2.1, 2.1, cz - w, 2.0), (-h, -2.1, cz - w, cz + w),
                           (2.1, h, cz - w, cz + w), (-2.1, 2.1, 6.3, cz + w)):
        m.collide((x1 - x0, 0.5, z1 - z0), ((x0 + x1) / 2, Y - 0.25, (z0 + z1) / 2))
    k = (w - h) * 0.7071
    for sx in (-1, 1):
        for sz in (-1, 1):  # corner boards inside the slanted edges
            q = np.array([sx * (w + h) / 2, 0, sz * (w + h) / 2 + cz]) - np.array([sx, 0, sz]) * 0.7071 * k / 2
            m.collide((2 * h, 0.5, k), (q[0], Y - 0.25, q[2]), ry(45 * sx * sz))
    inner = octagon(R - 0.35, Y - 0.012, 0, cz)
    for i in range(8):
        rail(m, inner[i], inner[(i + 1) % 8], "orange", 1.15)
        a, b = o[i], o[(i + 1) % 8]
        bx(m, "grey", (np.linalg.norm(b - a) * 0.96, 0.9, 0.12), (a + b) / 2 - UP * 0.45, np.column_stack([(b - a) / np.linalg.norm(b - a), UP, np.cross((b - a) / np.linalg.norm(b - a), UP)]))
    # four faceted legs, ties and stays
    for sx in (-1, 1):
        for sz in (-1, 1):
            foot, top = np.array([sx * 11.5, -1, sz * 11.5 + cz]), np.array([sx * 6.2, Y - 0.5, sz * 6.2 + cz])
            m.beam(mat, foot, top, 1.5, 1.5, color=c)
            m.beam(mc("grey")[0], foot + [0, 0.8, 0], foot + (top - foot) * 0.22, 2.0, 2.0, color=mc("grey")[1])
            bx(m, "belly", (3.6, 1.6, 3.6), foot + [0, 0.5, 0], bevel=0.03)
            L, q = np.linalg.norm(top - foot), align_y(top - foot)
            m.collide((1.6, L, 1.6), (foot + top) / 2, q).collide((2.1, L * 0.24, 2.1), foot + (top - foot) * 0.12, q).collide((3.6, 1.6, 3.6), foot + [0, 0.5, 0])
            out = np.array([sx * 19.0, 0, sz * 13 + (0 if sz > 0 else 7)])
            m.tube("steel_dark", catenary(out, [sx * 9.5, Y - 0.5, sz * 9.5 + cz], 0.6, 8), 0.05, 12)
            bx(m, "mid", (1, 0.7, 1), out + UP * 0.35, bevel=0.1, solid=True)
    P = lambda sx, sz, t: np.array([sx * (11.5 - 5.3 * t), -1 + (Y + 0.5) * t, sz * (11.5 - 5.3 * t) + cz])

    def tie(a, b, w):
        """A strut between two legs, stopped at the walls of the lift shaft where it would cross it."""
        ends = [(a, b)]
        if min(abs(a[0]), abs(b[0])) > 2.3 and a[0] * b[0] < 0 and 1.8 < (a[2] + b[2]) / 2 < 6.75:
            cut = lambda x: a + (b - a) * (x - a[0]) / (b[0] - a[0])
            s = np.sign(a[0]) * 2.15
            ends = [(a, cut(s)), (cut(-s), b)]
        for u, v in ends:
            m.beam("steel_dark", u, v, w)
    for t0, t1 in ((0.3, 0.52), (0.52, 0.74), (0.74, 0.96)):
        for a, b in (((-1, -1), (1, -1)), ((1, -1), (1, 1)), ((1, 1), (-1, 1)), ((-1, 1), (-1, -1))):
            tie(P(*a, t0), P(*b, t0), 0.45)
            tie(P(*a, t0), P(*b, t1), 0.3)
            tie(P(*b, t0), P(*a, t1), 0.3)
    for t in (0.62, 0.8):  # arms the two dishes stand on
        q = P(-1, -1, t)
        m.beam("steel_dark", q, q + [-1.05, 0, -1.05], 0.22)
        bx(m, "belly", (0.5, 0.12, 0.5), q + [-1.0, 0, -1.0], ry(45), bevel=0.02)
    p.own_mesh("tower", m)
    # aerials
    p.put("ob_ex_mast", (0, Y + 4.2, -3), 0, 0.95)
    p.put("ex_dish", (-4.2, Y + 4.2, -7), rot=ry(20) @ rx(-55), scale=0.9)
    p.put("ex_dish", (4.4, Y + 4.2, -6), rot=ry(-60) @ rx(-60), scale=0.8)
    p.put("ob_ex_array", (4.2, Y + 4.2, 3), 60, 0.5)
    for i, t in enumerate((0.62, 0.8)):
        p.put("ex_dish", P(-1, -1, t) + [-1.0, 0, -1.0], rot=ry(225) @ rx(65), scale=0.55 - 0.1 * i)
    for s in (-1, 1):
        p.put("ex_nav_light", (s * 12.4, Y, cz))
    # fittings
    p.put("ob_p_generator", (-4.0, 0, 0.45), 180)
    p.put("ob_p_generator", (4.0, 0, 0.45), 180)
    p.put("ob_p_shelf_parts", (-3.8, 0, -6.4 + TALL + 0.28))
    p.put("ob_p_lockers", (3.9, 0, -6.1))
    p.put("pr_crate_green", (5.0, 0, -2.6), 8)
    p.point("term_power", "terminal", (-4.0, 0, -0.9), 1.6, label="Power")
    for x, k in ((-4, ""), (0, "_b"), (4, "_c")):
        p.put("ob_p_console" + k, (x, Y, -9.7))
        p.put("ob_p_chair", (x, Y, -8.4), 180)
    p.put("ob_p_plot", (0, Y, -4.4), 0, 0.8)
    p.put("ob_p_bunk", (3.2, Y, 1.6 - TALL - 0.5), 180)
    p.put("ob_p_lockers_kit", (-3.6, Y, 1.3), 180)
    # the corner where the watch lives between turns
    k = Mesh()
    D.rug(k, 2.0, 4.5, -2.1, -0.35, "#5B6250", "#C9B295")
    D.rug(k, -5.0, -2.9, -3.1, -0.7, "#7E3A31", "#C9B295", across=True)
    D.wall(k, 5.9, -1.5, -90, lambda w: (D.trunk(w, 0, color="#5B6250"), D.trunk(w, 0, 0.3, "#7A4A34", (0.5, 0.24, 0.34)), D.boots(w, 0.6), D.bag(w, -0.8, "#7A4A34")), solid=(0.66, 0.56, 0.42))
    w = Mesh().merge(k, (0, Y, 0))
    p.own_mesh("belongings", w, far=45, indoors=True)
    p.put("ob_p_table", (-3.95, Y, -1.9), 90)
    p.put("ob_p_heater", (5.3, Y, -3.4), -90)
    p.point("term_relay", "terminal", (0, Y, -8.0), 1.6, label="Relay desk")
    p.point("term_jobs", "terminal", (4, Y, -8.0), 1.6, label="Jobs")
    p.point("bed_1", "bed", (3.2, Y, -0.4), 1.6, label="Sleep")
    p.put("ob_p_fuel", (17.6, 0, -14), -90)
    p.point("term_fuel", "terminal", (15.8, 0, -14), 1.8, label="Fuel")
    p.spawn("npc_watch", (-3.0, Y, -5.4), 200)
    p.spawn("balcony", (-10, Y, -0.4), 90)
    inside(p, "power_room", -6, 6, -6.4, 1.6)
    inside(p, "watch", -6, 6, -10.4, 1.6, Y, "#F2E4CC", 1.6)
    p.volume("lift", "interior", (0, Y / 2, 4.2), (4, Y + 8, 4.4))
    p.put("ob_ex_flood", (-18, 0, -14), 140)
    p.light((-17, 6.6, -15.5), "#FFE2B4", 5, 26, spot=60, aim=(0.7, -0.8, -0.8), far=260)
    ground(p, "#D9A27E", clear=64, amp=6, seed=9)
    p.view("outside", (-52, 14, -84), (0, 25, 0), 62)
    p.view("watch", (4.6, Y + 1.75, -1.2), (-3, Y + 1.2, -10), 84)
    p.view("balcony", (-11.4, Y + 1.8, 3.4), (-8, Y + 0.9, -12), 80)
    p.view("foot", (2.6, 1.8, -5.4), (-3, 1.2, 2), 84)
    return p
