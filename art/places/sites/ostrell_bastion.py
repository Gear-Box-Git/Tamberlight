"""Ostrell Bastion, "OSTRELL 04": a stepped fortress in orbit with one walkable run through it.

Origin on the floor of the main hangar, on the centre line; the main hangar mouth faces -Z.
  y = 0    hangar, passage, stores, muster room, barracks, clinic
  y = 52   command, reached by lift, looking out through the slit in the top step
Weight inside comes from powered floor plates, as in the Corrin home hangar, and stops at the hangar mouth.
"""
import math

import numpy as np

from ..kit.mesh import Mesh, rx, ry
from ..kit.place import Place
from ..kits.ostrell import H, KIT as OSTRELL, TALL, armour, bx, mc, mouth, on_quad, plate, quad_frame, sl, slits, teeth
from ..kits.station import KIT as STATION

# level: height, half width, half depth, corner cut
BELLY, LOW, BAND, SLOPE = (-30, 52, 36, 14), (-4, 100, 80, 38), (14, 100, 80, 38), (34, 74, 54, 28)
MID0, MID1 = (34, 54, 34, 20), (50, 49, 29, 18)
TOP0, TOP1 = (50, 35, 21.5, 12), (62, 31, 17.5, 10)
HX, HZ0, HZ1, HH = 22.0, -75.0, -27.0, 12.4  # main hangar
MW, MH = 44.0, 11.0                           # its mouth
CY, SHAFT = 52.0, (0.0, 4.2)                  # command floor, lift centre (x, z)
SLIT = (53.2, 54.7, 11.0)                     # command window: bottom, top, half width


def ring(level):
    """Eight corners, going round so that each side reads left to right from outside."""
    y, x, z, c = level
    return [np.array(p, float) for p in ((x - c, y, -z), (c - x, y, -z), (-x, y, c - z), (-x, y, z - c),
                                         (c - x, y, z), (x - c, y, z), (x, y, z - c), (x, y, c - z))]


def side(lo, hi, i):
    a, b = ring(lo), ring(hi)
    j = (i + 1) % 8
    return a[i], a[j], b[j], b[i]


def cut(q, s0, s1, t0, t1):
    return [on_quad(q, s, t) for s, t in ((s0, t0), (s1, t0), (s1, t1), (s0, t1))]


def deck(m, outer, inner=None):
    """Flat step between two levels, with colliders that leave the middle open for the lift."""
    y = outer[0]
    f = lambda lv: [(p[0], p[2]) for p in ring(lv)]
    mat, c = mc("mid")
    m.prism(mat, f(outer), 0.6, (0, y - 0.6, 0), holes=[f(inner)] if inner else (), color=c * 0.8)
    _, X, Z, C = outer
    if not inner:
        m.collide((2 * X, 1, 2 * (Z - C)), (0, y - 0.5, 0)).collide((2 * (X - C), 1, 2 * Z), (0, y - 0.5, 0))
        return
    _, x, z, _ = inner
    for s in (-1, 1):
        m.collide((X - x, 1, 2 * (Z - C)), (s * (X + x) / 2, y - 0.5, 0))
        m.collide((2 * (X - C), 1, Z - z), (0, y - 0.5, s * (Z + z) / 2))
        for t in (-1, 1):  # corners
            d = np.array([s, 0, t]) / math.sqrt(2)
            mid = np.array([s * (X - C / 2), y - 0.5, t * (Z - C / 2)])
            m.collide((C * 1.41, 1, 16), mid - d * 8, ry(math.degrees(math.atan2(d[0], d[2]))))


def hull(p):
    g = np.random.default_rng(404)
    m = Mesh()
    # belly: dark, coarse plates
    for i in range(8):
        armour(m, side(BELLY, LOW, i), g, 5.0, (6, 15), (0.15, 0.7), (0.5, 1.0), "belly", 0.14, solid=2.0)
    f = [(q[0], q[2]) for q in ring(BELLY)]
    mat, c = mc("belly")
    m.prism(mat, f, 1.0, (0, -30, 0), color=c)
    m.collide((104, 1, 44), (0, -29.5, 0)).collide((76, 1, 72), (0, -29.5, 0))
    # band with the letterbox hangars
    mouths = {0: ((42, 28), (0, MW), (-42, 28)), 1: ((0, 30),), 2: ((-20, 28), (20, 28)), 3: ((0, 26),),
              4: ((-31, 44), (31, 44)), 5: ((0, 26),), 6: ((0, 20),), 7: ((0, 30),)}
    for i in range(8):
        q = side(LOW, BAND, i)
        L, R, mid = np.linalg.norm(q[1] - q[0]), quad_frame(q), (q[0] + q[1]) / 2
        t0, t1 = 3.1 / 18, (4 + MH + 0.9) / 18  # frame edges
        armour(m, cut(q, 0, 1, 0, t0), g, solid=2.0)
        armour(m, cut(q, 0, 1, t1, 1), g, solid=2.0)
        x = -L / 2
        for u, w in sorted(mouths[i]):
            armour(m, cut(q, (x + L / 2) / L, (u - w / 2 - 0.9 + L / 2) / L, t0, t1), g, solid=2.0)
            x = u + w / 2 + 0.9
            part, real = Mesh(), i == 0 and u == 0
            mouth(part, w, MH, 4.8 if real else 14, open_back=real)
            at = mid + R @ np.array([u, 4, 0])
            m.merge(part, at, R)
            if not real:
                p.light(at + R @ np.array([0, 9, -5]), "#F6E6CC", 7, 24, far=700)
        armour(m, cut(q, (x + L / 2) / L, 1, t0, t1), g, solid=2.0)
    m.collide((MW, 0.4, 5), (0, -0.2, -77.5))
    # the three steps
    for i in range(8):
        q = side(BAND, SLOPE, i)
        armour(m, q, g, 3.0, studs=0.12, solid=2.0)
        q = side(MID0, MID1, i)
        armour(m, q, g, 2.6, studs=0.1, solid=2.0)
        if i in (0, 4):
            slits(m, q, 0.62, 0.22, 0.78, g)
            slits(m, q, 0.36, 0.06, 0.3, g, 0.5)
        else:
            slits(m, q, 0.62, 0.25, 0.75, g)
        q = side(TOP0, TOP1, i)
        if i == 0:
            t0, t1, k = (SLIT[0] - 50) / 12, (SLIT[1] - 50) / 12, SLIT[2] / 45
            for s in ((0, 1, 0, t0), (0, 1, t1, 1), (0, 0.5 - k, t0, t1), (0.5 + k, 1, t0, t1)):
                armour(m, cut(q, *s), g, 2.2, (2.2, 5), (0.08, 0.3), solid=0.6)
        else:
            armour(m, q, g, 2.2, (2.2, 5), (0.08, 0.3), studs=0.08, solid=0.6)
            slits(m, q, 0.36, 0.12, 0.88, g, 0.9)
        slits(m, q, 0.72, 0.12, 0.88, g, 0.7)
    deck(m, SLOPE, MID0)
    deck(m, MID1, TOP0)
    roof = (63.0, 33.5, 20, 11)
    deck(m, roof)
    # plates along the edges between faces
    for lo, hi, w in ((LOW, BAND, 0.7), (BAND, SLOPE, 0.8), (MID0, MID1, 0.6), (TOP0, TOP1, 0.45)):
        a, b = ring(lo), ring(hi)
        for i in range(8):
            bxbeam(m, a[i], b[i], w)
            if lo is not LOW:
                bxbeam(m, a[i], a[(i + 1) % 8], w)
            bxbeam(m, b[i], b[(i + 1) % 8], w)
    # name on the front slope and on the left
    for i, size in ((0, 5.0), (2, 4.0), (6, 4.0)):
        q = side(BAND, SLOPE, i)
        R = quad_frame(q)
        m.text("paint_white", "OSTRELL 04", size, on_quad(q, 0.5, 0.3) + R[:, 2] * 0.35, R, depth=0.3, track=0.06)
    # deck clutter
    for y, X, Z, x, z, n in ((34, 70, 44, 55, 35, 46), (50, 46, 26, 36, 22, 26)):
        for _ in range(n):
            a = np.array([(g.random() * 2 - 1) * X, y, (g.random() * 2 - 1) * Z])
            if abs(a[0]) < x and abs(a[2]) < z or abs(a[0]) + abs(a[2]) > X + Z - 24:
                continue
            s = np.array([1 + 3 * g.random(), 0.5 + 1.4 * g.random(), 1 + 3 * g.random()])
            bx(m, ("mid", "belly", "grey")[int(g.integers(3))], s, a + [0, s[1] / 2, 0], bevel=0.08)
    p.own_mesh("hull", m)
    big = (((-61, -38), 205), ((61, -38), 155), ((-24, -44), 188), ((24, -44), 172), ((-64, 6), 275), ((64, 6), 85), ((-55, 40), 320), ((55, 40), 40), ((0, 44), 0))
    for (x, z), yaw in big:
        p.put("ob_ex_turret", (x, 34, z), yaw, 1.5)
    for (x, z), yaw in (((-42, 0), 270), ((42, 0), 90), ((-34, -24.5), 200), ((34, -24.5), 160), ((-13, -25.4), 190), ((13, -25.4), 170), ((-30, 25), 340), ((30, 25), 20)):
        p.put("ob_ex_turret_small", (x, 50, z), yaw, 1.4)
    for x, z, k in ((-22, 4, 0.8), (-6, 8, 1.35), (22, 2, 1.0)):
        p.put("ob_ex_mast", (x, 63, z), 0, k)
    p.put("ob_ex_array", (8, 63, -4), 160)
    for i in range(5):
        p.put("ob_ex_radiator", (-34 + 17 * i, -28, -20), 180)
        p.put("ob_ex_radiator", (-34 + 17 * i, -28, 20), 0)
    # supply pier out of the right side
    for i in range(6):
        p.put("ex_truss_12", (106 + 12 * i, 5.5, 0), 90, (1.6, 1.6, 1))
        p.put("ex_spoke_12", (106 + 12 * i, 5.5, 0), 90, (0.6, 0.6, 1), tint="#B9BCBE")
    p.put("ex_dock_collar", (172, 5.5, 0), 90, 1.6)
    for q in ring(LOW) + ring(BAND):
        p.put("ex_nav_light", q * [1.005, 1, 1.005])


def bxbeam(m, a, b, w):
    mat, c = mc("mid")
    m.beam(mat, a, b, w, color=c)


# ---------------------------------------------------------------- hangar
def hangar(p):
    g = np.random.default_rng(41)
    m = Mesh()
    m.slab("concrete", -HX, HX, -0.4, 0, HZ0 - 0.6, HZ1, bevel=0, solid=True, color=0.5)
    for s in (-1, 1):
        x = s * HX
        z0, z1 = (HZ1, HZ0) if s > 0 else (HZ0, HZ1)
        q = [(x, 0, z0), (x, 0, z1), (x, HH, z1), (x, HH, z0)]
        if np.sign(quad_frame(q)[0, 2]) == s:
            q = [q[1], q[0], q[3], q[2]]
        armour(m, q, g, 2.4, (2.4, 4.8), (0.03, 0.09), (0.75, 1.0), "sage", 0, solid=0.8)
        for i in range(7):  # faceted frames that lean in over the bay
            z = HZ0 + 3.6 + 6.8 * i
            o = [(0, 0), (1.0, 0), (0.7, 1.2), (0.55, 6.2), (3.6, HH), (0, HH)]
            r = ry(180) if s > 0 else np.eye(3)
            plate(m, "mid", o, 0.7, (x, 0, z + 0.35 * s), r)
            for y in (0.9, 3.0, 5.2):
                m.box("black", (0.02, 0.5, 0.34), (x - s * (0.95 if y < 1 else 0.68), y, z), bevel=0)
            m.collide((1.0, HH, 0.7), (x - s * 0.5, HH / 2, z))
            m.box("lamp_red", (0.12, 0.18, 0.3), (x - s * 1.0, 6.6, z), bevel=0)
        m.rod("yellow", (x - s * 0.95, 1.15, HZ0 + 1), (x - s * 0.95, 1.15, HZ1), 0.035, seg=8)
        for k, (y, r, c) in enumerate(((7.4, 0.22, "steel_dark"), (8.0, 0.12, "orange"), (8.4, 0.12, "steel"))):
            m.rod(c, (x - s * 0.45, y, HZ0), (x - s * 0.45, y, HZ1), r, seg=10)
    # roof: beams, square lamps, crane rails
    sl(m, "roof", -HX, HX, HH, HH + 0.6, HZ0, HZ1, bevel=0)
    m.collide((2 * HX, 0.6, HZ1 - HZ0), (0, HH + 0.3, (HZ0 + HZ1) / 2))
    for i in range(7):
        bx(m, "mid", (2 * HX - 7, 0.7, 0.6), (0, HH - 0.35, HZ0 + 3.6 + 6.8 * i), bevel=0.05)
    for x in (-12, -4, 4, 12):
        for i in range(6):
            z = HZ0 + 7 + 6.8 * i
            bx(m, "steel_dark", (2.2, 0.2, 1.5), (x, HH - 0.12, z))
            m.box("lamp_cool", (1.9, 0.02, 1.2), (x, HH - 0.235, z), bevel=0)
    for x in (-8, 8):
        m.box("yellow", (0.4, 0.5, HZ1 - HZ0 - 2), (x, HH - 0.95, (HZ0 + HZ1) / 2), bevel=0.02)
    sl(m, "mid", -HX, HX, MH - 0.1, HH, HZ0 + 1.25, HZ0 + 1.6, bevel=0.03, solid=True)  # header the top door lifts behind
    # back wall: upright, doorway in the middle, lit watch room above
    rr = dict(course=2.4, wide=(2.4, 4.8), thick=(0.03, 0.09), tone=(0.75, 1.0), paint="grey", studs=0, solid=0.3)
    back = lambda x0, x1, y0, y1: [(x1, y0, HZ1), (x0, y0, HZ1), (x0, y1, HZ1), (x1, y1, HZ1)]
    for x0, x1, y0, y1 in ((-HX, -2, 0, H), (2, HX, 0, H), (-HX, HX, H, 5.2), (-HX, -7, 5.2, 8), (7, HX, 5.2, 8), (-HX, HX, 8, HH)):
        armour(m, back(x0, x1, y0, y1), g, **rr)
    sl(m, "belly", -7, 7, 5.2, 8, HZ1 + 0.02, HZ1 + 0.3, bevel=0, solid=True)
    for i in range(7):
        m.box("window_warm" if i not in (1, 4) else "glass_dark", (1.75, 1.5, 0.05), (-6 + 2 * i, 6.7, HZ1), bevel=0)
        bx(m, "mid", (0.18, 2.4, 0.5), (-7 + 2 * i, 6.6, HZ1 - 0.2))
    bx(m, "mid", (14.6, 0.35, 0.9), (0, 5.3, HZ1 - 0.35), bevel=0.05)
    bx(m, "mid", (14.6, 0.35, 0.9), (0, 7.95, HZ1 - 0.35), bevel=0.05)
    m.text("paint_white", "OSTRELL 04", 1.3, (0, 9.1, HZ1 - 0.12), ry(180), depth=0.03, track=0.1)
    m.text("paint_white", "ALL PERSONS WILL BE SCANNED", 0.2, (0, 2.95, HZ1 - 0.12), ry(180), depth=0.01, track=0.08)
    for s, t in ((-1, "FUEL"), (1, "REPAIR")):
        m.text("paint_white", t, 0.8, (s * 14, 5.9, HZ1 - 0.12), ry(180), depth=0.02, track=0.1)
    # floor paint
    up = rx(-90)
    for s in (-1, 1):
        m.box("yellow", (0.18, 0.006, 40), (s * 12.5, 0.003, -51), bevel=0)
        for i in range(20):
            m.box("paint_white", (0.12, 0.005, 1.1), (s * 13.2, 0.003, -70 + 2 * i), bevel=0)
    for z in (-71, -31):
        m.box("yellow", (25.2, 0.006, 0.18), (0, 0.003, z), bevel=0)
    m.box("paint_white", (0.16, 0.005, 36), (0, 0.003, -51), bevel=0)
    for i in range(44):
        m.box("yellow" if i % 2 else "black", (1, 0.006, 0.8), (-21.5 + i, 0.003, HZ0 + 2.2), bevel=0)
    m.text("paint_white", "04", 3.4, (7.6, 0.002, -36), up, depth=0.003)
    for s in (-1, 1):  # walking lane to the door
        m.box("paint_white", (0.1, 0.005, 3.6), (s * 1.1, 0.003, -28.9), bevel=0)
    p.own_mesh("hangar_room", m)
    # sawtooth doors: the top half lifts, the bottom half drops
    for name, up_, col in (("bay_main_top", True, "grey"), ("bay_main_low", False, "mid")):
        d = Mesh()
        edge = teeth(-HX - 0.3, HX + 0.3, 5.5, 11, 0.8)
        o = [(HX + 0.3, MH + 0.8), (-HX - 0.3, MH + 0.8), *edge] if up_ else [(-HX - 0.3, -0.5), (HX + 0.3, -0.5), *edge[::-1]]
        plate(d, col, o, 0.5, (0, 0, -0.25))
        for i in range(11):
            x = -HX + 4 * i + 2
            y0, y1 = (7.0, 11.0) if up_ else (0.4, 4.2)
            for z in (-0.3, 0.3):
                sl(d, "grey", x - 1.7, x + 1.7, y0, y1, z - 0.1, z + 0.1, bevel=0.05)
        for i in range(22):  # painted teeth
            a, b = edge[i], edge[i + 1]
            for z in (-0.27, 0.27):
                off = 0.35 if up_ else -0.35
                d.beam("yellow" if i % 2 else "black", (a[0], a[1] + off, z), (b[0], b[1] + off, z), 0.45, 0.05)
        lo, hi = (5.5, MH + 0.8) if up_ else (-0.5, 5.5)
        d.collide((2 * HX, hi - lo, 0.5), (0, (hi + lo) / 2, 0))
        p.moving(name, "bay", d, (0, 0, HZ0 + 0.8), (0, 5.9 if up_ else -6.6, 0), 9.0, radius=4.0, use_at=(-19.5, 0, HZ0 + 5))
    # working gear
    p.put("ob_p_fuel", (-19.2, 0, -44), 90)
    p.point("term_fuel", "terminal", (-17.4, 0, -44), 1.8, label="Fuel")
    p.put("ob_p_repair", (17.6, 0, -47), -90)
    p.put("pr_terminal", (16.4, 0, -41.8), -90)
    p.point("term_repair", "terminal", (15.5, 0, -41.8), 1.8, label="Repair")
    p.put("pr_terminal", (-15.6, 0, -34), 90)
    p.point("term_ship", "terminal", (-14.7, 0, -34), 1.8, label="Ship")
    for x, yaw in ((-3.4, 180), (3.4, 180), (-5.8, 180), (5.8, 180)):
        p.put("ob_p_barrier", (x, 0, -30.4), yaw)
    for i, z in enumerate((-65.6, -58.8, -52.0)):
        p.put("ob_p_lockers", (21.55, 0, z + 0.2), -90)
        p.put("ob_p_lockers", (21.55, 0, z - 1.7), -90)
        p.put("ob_p_gunrack", (-21.6, 0, z), 90)
    for c, x, y, z, a in (("green", 19.2, 0, -33.2, 4), ("white", 19.2, 0, -31.7, -3), ("green", 19.1, 1.25, -32.4, 8), ("orange", 17.6, 0, -32.2, 0),
                          ("green", -19.4, 0, -53, 2), ("teal", -19.4, 0, -54.6, -4), ("green", -19.0, 0, -37.2, 12)):
        p.put(f"pr_crate_{c}", (x, y, z), a, tint="#C9CEC4")
    p.put("pr_workbench", (17, 0, -28), 180)
    p.put("pr_tool_cart_yellow", (14.8, 0, -51), 60)
    p.put("pr_tool_cart_red", (15.2, 0, -37), -75)
    for x, z in ((-13.6, -70), (13.6, -70), (-13.6, -32), (13.6, -32)):
        p.put("pr_cone", (x, 0, z))
    p.put("ob_p_bottle", (-8.4, 0.5, HZ1 - 0.05), 180)
    p.put("ob_p_bottle", (8.4, 0.5, HZ1 - 0.05), 180)


# ---------------------------------------------------------------- rooms
def room(p, x0, x1, z0, z1, y=0.0, doors=(), special=None, run=False):
    """Leaning-wall room on the 4 m grid. `special` maps (side, module) to a piece, or to None for a gap."""
    special = dict(special or {})
    special.update({d: "ob_wall_door" for d in doors})
    nx, nz = round((x1 - x0) / 4), round((z1 - z0) / 4)
    for i in range(nx):
        for k in range(nz):
            at = (x0 + 2 + 4 * i, y, z0 + 2 + 4 * k)
            p.put("ob_floor" if run else "ob_floor_plain", at)
            p.put("ob_ceiling_run" if run else "ob_ceiling", at)
    for sd, n, yaw, f in (("n", nx, 0, lambda i: (x0 + 2 + 4 * i, y, z0)), ("s", nx, 180, lambda i: (x0 + 2 + 4 * i, y, z1)),
                          ("w", nz, 90, lambda i: (x0, y, z0 + 2 + 4 * i)), ("e", nz, -90, lambda i: (x1, y, z0 + 2 + 4 * i))):
        for i in range(n):
            pc = special.get((sd, i), "ob_wall")
            if pc:
                p.put(pc, f(i), yaw)
    p.collide((x1 - x0, 0.2, z1 - z0), ((x0 + x1) / 2, y + H + 0.1, (z0 + z1) / 2))
    p.probe(((x0 + x1) / 2, y + H / 2, (z0 + z1) / 2), (x1 - x0 + 0.6, H + 0.3, z1 - z0 + 0.6), "#B2B5B0", 0.85)


def door(p, name, at, yaw=0.0):
    r = ry(yaw)
    p.moving(name, "door", Mesh().merge(OSTRELL.pieces["ob_door_leaf"]), at, r @ np.array([1.5, 0, 0]), 0.7, yaw=yaw, radius=2.0)


def sign(m, s, at, yaw):
    r = ry(yaw)
    bx(m, "belly", (0.115 * len(s) + 0.3, 0.26, 0.05), at, r)
    m.text("paint_white", s, 0.13, np.asarray(at) + r @ np.array([0, -0.065, 0.026]), r, depth=0.003, track=0.1)


def decks(p):
    m = Mesh()
    # passage
    room(p, -2, 2, -26.4, 1.6, run=True, doors=(("w", 2), ("e", 2), ("w", 5), ("e", 5)),
         special={("n", 0): "ob_bulkhead_door", ("s", 0): "ob_bulkhead_door", ("w", 1): "ob_wall_service", ("e", 3): "ob_wall_service",
                  ("w", 3): "ob_wall_rail", ("e", 1): "ob_wall_rail", ("w", 6): "ob_wall_service", ("e", 4): "ob_wall_rail", ("w", 4): "ob_wall_rail"})
    door(p, "door_scan", (0, 0, -26.7))
    p.put("ob_p_scan_gate", (0, 0, -23.4))
    p.put("ob_p_jumpseat", (-1.62, 0, -9.4), 90)
    p.put("ob_p_jumpseat", (-1.62, 0, -8.4), 90)
    p.put("ob_p_bottle", (1.98, 0.3, -9.9), -90)
    for t, z, s in (("STORES", -16.4, -1), ("MUSTER", -16.4, 1), ("BARRACKS", -4.4, -1), ("CLINIC", -4.4, 1)):
        door(p, "door_" + t.lower(), (s * 2.3, 0, z), 90)
        sign(m, t, (s * 1.36, 2.72, z), -90 * s)
    sign(m, "LIFT  COMMAND", (0, 2.75, 1.54), 180)
    for z in (-22.4, -14.4, -6.4, -0.4):
        p.light((0, 2.6, z), "#EEF2F4", 1.5, 7, far=45)
    p.light((-1.0, 2.1, -20.4), "#FF4A32", 0.5, 3, far=30)
    p.light((1.0, 2.1, -12.4), "#FF4A32", 0.5, 3, far=30)

    # stores: Nash's counter and racks
    room(p, -14.6, -2.6, -22.4, -10.4, doors=(("e", 1),), special={("n", 2): "ob_wall_service", ("s", 0): "ob_wall_rail"})
    p.put("ob_p_counter", (-8.6, 0, -16.4), 90)
    sl(m, "mid", -8.75, -8.45, 0, 1.05, -22.0, -18.45, solid=True)
    for i in range(12):  # wire cage each side of the counter
        for z0, z1 in ((-22.0, -18.45), (-14.35, -12.2)):
            z = z0 + (z1 - z0) * i / 11
            m.rod("steel_dark", (-8.6, 1.0 if z0 < -20 else 0, z), (-8.6, H, z), 0.012, seg=6)
    for y in (0.4, 1.7, 2.4):
        m.rod("steel_dark", (-8.6, y, -14.35), (-8.6, y, -12.2), 0.016, seg=6)
        if y > 1:
            m.rod("steel_dark", (-8.6, y, -22), (-8.6, y, -18.45), 0.016, seg=6)
    m.collide((0.1, H, 2.15), (-8.6, H / 2, -13.27)).collide((0.1, H - 1, 3.55), (-8.6, 1 + (H - 1) / 2, -20.2))
    for z in (-20.4, -18.2, -14.6, -12.4):
        p.put("ob_p_shelf", (-14.6 + TALL + 0.28, 0, z), 90)
    p.put("ob_p_shelf", (-11.6, 0, -22.4 + TALL + 0.28))
    p.put("ob_p_table", (-5.2, 0, -20.6), 0)
    p.put("ob_p_lockers", (-5.4, 0, -10.7), 180)
    p.put("pr_crate_green", (-10.6, 0, -11.6), 5)
    p.point("term_shop", "terminal", (-7.7, 0, -16.4), 1.8, label="Stores")
    p.spawn("npc_stores", (-9.8, 0, -16.4), -90)
    for x in (-5.5, -11.5):
        p.light((x, 2.7, -16.4), "#FFE6C4", 3.0, 9.5, far=45)

    # muster room: job board, tables, the names
    room(p, 2.6, 14.6, -22.4, -10.4, doors=(("w", 1),), special={("n", 0): "ob_wall_service", ("n", 2): "ob_wall_rail", ("e", 0): "ob_wall_rail", ("e", 2): "ob_wall_rail"})
    p.put("ob_p_jobs", (8.6, 0, -22.4 + TALL + 0.1))
    p.point("term_jobs", "terminal", (8.6, 0, -20.9), 1.8, label="Bounties and jobs")
    p.put("ob_p_memorial", (14.6 - TALL - 0.06, 0, -16.4), -90)
    for z in (-17.9, -14.9):
        p.put("ob_p_table", (9.6, 0, z))
    p.put("ob_p_gunrack", (6.2, 0, -10.7), 180)
    p.put("ob_p_gunrack", (8.6, 0, -10.7), 180)
    p.put("ob_p_lockers", (11.4, 0, -10.7), 180)
    for z in (-20.6, -19.7):
        p.put("ob_p_jumpseat", (3.0, 0, z), 90)
    p.put("ob_p_plot", (5.0, 0, -19.4), scale=0.75)
    p.spawn("npc_guard", (5.0, 0, -13.4), 120)
    for x in (5.6, 11.6):
        p.light((x, 2.7, -16.4), "#F2F4F2", 3.0, 9.5, far=45)

    # barracks
    room(p, -14.6, -2.6, -6.4, 1.6, doors=(("e", 0),), special={("n", 2): "ob_wall_service", ("w", 0): "ob_wall_rail", ("w", 1): "ob_wall_rail"})
    for i, x in enumerate((-12.9, -10.3, -7.7)):
        p.put("ob_p_bunk", (x, 0, -6.4 + TALL + 0.5))
        if i < 2:
            p.put("ob_p_bunk", (x, 0, 1.6 - TALL - 0.5), 180)
    p.put("ob_p_lockers", (-7.4, 0, 1.3), 180)
    p.put("ob_p_lockers", (-5.4, 0, 1.3), 180)
    p.put("pr_bench", (-6.4, 0, -0.6))
    p.point("bed_1", "bed", (-7.7, 0, -4.4), 1.5, label="Sleep")
    p.point("bed_2", "bed", (-10.3, 0, -4.4), 1.5, label="Sleep")
    p.spawn("npc_barracks", (-11.6, 0, -2.4), 90)
    p.spawn("bunk_1", (-7.7, 0.04, -4.0), 180)
    for x in (-5.5, -11.5):
        p.light((x, 2.7, -2.4), "#FFDDB0", 2.2, 9, far=45)

    # clinic
    room(p, 2.6, 10.6, -6.4, 1.6, doors=(("w", 0),), special={("n", 0): "ob_wall_service", ("e", 1): "ob_wall_rail"})
    for i, x in enumerate((6.4, 9.0)):
        p.put("ob_p_medbed", (x, 0, 1.6 - TALL - 1.1), 180)
        p.point(f"bed_med_{i + 1}", "bed", (x - 1.1, 0, -0.4), 1.5, label="Medical bed")
    p.put("ob_p_lockers", (7.6, 0, -6.1), tint="#F2F4F0")
    p.put("ob_p_console", (9.75, 0, -4.3), -90)
    p.put("ob_p_chair", (8.75, 0, -4.3), 90)
    p.spawn("clinic", (4.4, 0.04, -2.4), 180)
    p.light((6.6, 2.7, -2.4), "#F4F8FF", 3.4, 10, far=45)
    p.own_mesh("signs", m)


def lift(p):
    m = Mesh()
    x, z = SHAFT
    r, top = 1.8, CY + H + 0.6
    # shaft walls, open to the passage below and to command above
    sl(m, "mid", -r - 0.3, -r, -0.6, top, z - r - 0.2, z + r + 0.3, bevel=0, solid=True)
    sl(m, "mid", r, r + 0.3, -0.6, top, z - r - 0.2, z + r + 0.3, bevel=0, solid=True)
    sl(m, "mid", -r, r, -0.6, top, z + r, z + r + 0.3, bevel=0, solid=True)
    sl(m, "mid", -r, r, H, CY - 0.3, z - r - 0.3, z - r, bevel=0, solid=True)
    sl(m, "belly", -r, r, -0.9, -0.6, z - r, z + r, bevel=0, solid=True)
    sl(m, "belly", -r, r, top, top + 0.3, z - r, z + r, bevel=0, solid=True)
    for k in range(13):
        y = 2.9 + 4 * k
        for s in (-1, 1):
            sl(m, "belly", *sorted((s * r, s * (r - 0.06))), y, y + 0.3, z - r, z + r, bevel=0)
            m.box("lamp_cool", (0.04, 0.12, 1.2), (s * (r - 0.03), y + 1.4, z), bevel=0)
    for s in (-1, 1):
        m.box("steel", (0.12, top, 0.16), (s * 0.9, top / 2 - 0.3, z + r - 0.08), bevel=0)
    for y in (0, CY):  # sills between the doorways and the platform
        sl(m, "deck", -r, r, y - 0.3, y, 1.95, z - 1.76, bevel=0, solid=True)
    p.own_mesh("shaft", m)
    d = Mesh()
    sl(d, "deck", -1.74, 1.74, -0.2, 0, -1.74, 1.74, bevel=0.02)
    d.collide((3.56, 0.2, 3.56), (0, -0.1, 0))
    for i in range(12):
        sl(d, "yellow" if i % 2 else "black", -1.74 + 0.29 * i, -1.45 + 0.29 * i, 0, 0.004, -1.72, -1.52, bevel=0)
    for s in (-1, 1):
        for y in (0.55, 1.05):
            d.rod("orange", (s * 1.6, y, -1.4), (s * 1.6, y, 1.6), 0.024, seg=8, caps=True)
        for zz in (-1.4, 0.1, 1.6):
            d.rod("steel_dark", (s * 1.6, 0, zz), (s * 1.6, 1.05, zz), 0.022, seg=8)
        d.collide((0.08, 1.1, 3.1), (s * 1.6, 0.55, 0.1))
    bx(d, "belly", (0.5, 1.15, 0.12), (0, 0.57, 1.62), bevel=0.02)
    d.box("lamp_amber", (0.3, 0.05, 0.02), (0, 1.02, 1.55), bevel=0)
    d.box("screen_lit", (0.3, 0.16, 0.02), (0, 0.86, 1.55), bevel=0, color=0.5)
    p.moving("lift_command", "lift", d, (x, 0, z), (0, CY, 0), 16.0, radius=2.2)
    door(p, "door_lift_low", (0, 0, 1.9))
    door(p, "door_lift_high", (0, CY, 1.9))
    p.light((0, 3.6, z), "#EEF2F4", 1.0, 6, far=40)
    p.light((0, CY + 2.9, z), "#EEF2F4", 1.0, 6, far=40)


def command(p):
    y, z0 = CY, -18.4
    room(p, -12, 12, z0, 1.6, y, special={**{("n", i): None for i in range(6)}, ("s", 2): None, ("s", 3): None,
                                          ("w", 2): "ob_wall_service", ("e", 2): "ob_wall_service"})
    p.put("ob_bulkhead_door", (0, y, 1.6), 180)
    m = Mesh()
    for s in (-1, 1):  # flat infill beside the lift door
        sl(m, "grey", *sorted((s * 2, s * 4)), y, y + H, 1.6, 1.66, solid=False)
        m.collide((2, H, 0.3), (s * 3, y + H / 2, 1.75))
    # window wall and the deep armoured slit
    a, b, hw = SLIT
    sl(m, "mid", -12, 12, y, a, z0 - 0.3, z0, bevel=0.02, solid=True)
    sl(m, "mid", -12, 12, b, y + H, z0 - 0.3, z0, bevel=0.02, solid=True)
    for s in (-1, 1):
        sl(m, "mid", *sorted((s * hw, s * 12)), a, b, z0 - 0.3, z0, bevel=0.02, solid=True)
        sl(m, "belly", *sorted((s * hw, s * (hw + 0.3))), a - 0.1, b + 0.1, z0 - 2.2, z0 - 0.25, bevel=0)
    sl(m, "belly", -hw, hw, a - 0.2, a, z0 - 2.3, z0 - 0.2, bevel=0)
    sl(m, "belly", -hw, hw, b, b + 0.2, z0 - 1.9, z0 - 0.2, bevel=0)
    m.box("glass", (2 * hw, b - a, 0.03), (0, (a + b) / 2, z0 - 0.7), bevel=0)
    m.collide((2 * hw, b - a, 0.2), (0, (a + b) / 2, z0 - 0.7))
    for i in range(7):
        x = -hw + 2 * hw * i / 6
        bx(m, "grey", (0.22, b - a, 0.9), (x, (a + b) / 2, z0 - 0.5), bevel=0.04)
    bx(m, "orange", (2 * hw, 0.05, 0.08), (0, a + 0.03, z0 + 0.04))
    # raised commander's step
    sl(m, "deck", -3.6, 3.6, y, y + 0.18, -6.6, -2.6, bevel=0.02, solid=True)
    for s in (-1, 1):
        m.box("yellow", (0.08, 0.01, 4), (s * 3.54, y + 0.182, -4.6), bevel=0)
        for zz in (-6.5, -4.6, -2.7):
            m.rod("orange", (s * 3.5, y + 0.18, zz), (s * 3.5, y + 1.15, zz), 0.022, seg=8)
        m.rod("orange", (s * 3.5, y + 1.15, -6.5), (s * 3.5, y + 1.15, -2.7), 0.024, seg=8, caps=True)
        m.collide((0.08, 1.0, 3.9), (s * 3.5, y + 0.68, -4.6))
    p.own_mesh("command_room", m)
    for x in (-8.4, -5.2, -2.0, 2.0, 5.2, 8.4):
        p.put("ob_p_console", (x, y, z0 + 0.5))
        p.put("ob_p_chair", (x, y, z0 + 1.75), 180)
    for s in (-1, 1):
        for zz in (-12.4, -10.0):
            p.put("ob_p_console", (s * 11.2, y, zz), -90 * s)
            p.put("ob_p_chair", (s * 9.95, y, zz), 90 * s)
        p.put("ob_p_lockers", (s * 11.7, y, -2.4), -90 * s)
        p.put("ob_p_shelf", (s * 6.6, y, 1.6 - TALL - 0.28), 180)
    p.put("ob_p_plot", (0, y, -10.6))
    p.put("ob_p_console", (0, y + 0.18, -6.0), 0)
    p.put("ob_p_chair", (0, y + 0.18, -4.7), 180)
    p.point("term_map", "terminal", (0, y, -12.4), 1.8, label="Map")
    p.point("term_law", "terminal", (0, y + 0.18, -4.9), 1.6, label="Threat level")
    p.point("term_radio", "terminal", (10.0, y, -10.0), 1.6, label="Radio room")
    p.spawn("npc_command", (2.4, y, -10.4), 90)
    for x in (-8, 0, 8):
        for z in (-13.5, -4):
            p.light((x, y + 2.6, z), "#E2EAEC", 3.2, 11, far=60)
    p.light((0, y + 1.7, -10.6), "#8FE6B0", 0.8, 4.5, far=40)


def lights(p):
    for i, x in enumerate((-11, 11)):
        for z in (-66, -51, -36):
            p.light((x, 11.6, z), "#F4EFE4", 9.0, 26, spot=74, shadow=(x > 0) == (z == -51), far=200)
    for z in (-62, -42):  # bounce on to the roof and walls
        p.light((0, 6.5, z), "#E4E0D6", 7.0, 30, far=200)
    for x in (-21, 21):
        p.light((x * 0.93, 6.6, -51), "#FF4A32", 1.2, 7, far=120)
    p.probe((0, 6.2, -51), (44.6, 12.8, 48.6), "#A6A69E", 0.9)


def build():
    p = Place("ostrell_bastion", [OSTRELL, STATION])
    p.spawn("hangar", (-6.5, 0, -28.6), 20)
    hull(p)
    hangar(p)
    decks(p)
    lift(p)
    command(p)
    lights(p)
    p.spawn("ship_tern", (0, 0, -51), 0)
    p.volume("gravity_hangar", "gravity", (0, 6.2, -50.9), (44.6, 13, 48.4), (0, -9.81, 0))
    p.volume("gravity_deck", "gravity", (0, 1.5, -10.2), (32, 4.6, 33.4), (0, -9.81, 0))
    p.volume("gravity_lift", "gravity", (0, 28, 4.2), (4, 58, 4.4), (0, -9.81, 0))
    p.volume("gravity_command", "gravity", (0, CY + 1.6, -8.4), (25, 4, 21), (0, -9.81, 0))
    p.volume("interior_hangar", "interior", (0, 6.2, -50.9), (44.6, 13, 48.4))
    p.volume("interior_passage", "interior", (0, 1.6, -10.2), (4.6, 3.6, 33.4))
    p.volume("interior_lift", "interior", (0, 28, 4.2), (4, 58, 4.4))
    p.volume("stores", "interior", (-8.6, 1.6, -16.4), (12, 3.6, 12))
    p.volume("muster", "interior", (8.6, 1.6, -16.4), (12, 3.6, 12))
    p.volume("barracks", "interior", (-8.6, 1.6, -2.4), (12, 3.6, 8))
    p.volume("clinic", "interior", (6.6, 1.6, -2.4), (8, 3.6, 8))
    p.volume("command", "interior", (0, CY + 1.6, -8.4), (24, 3.6, 20))
    p.volume("bay_tern", "keep_clear", (0, 4.5, -51), (25, 9, 41))
    p.volume("pad_main", "pad", (0, 0.5, -51), (25, 1, 41))
    p.view("outside", (-165, 62, -270), (4, 14, 0), 46)
    p.view("hangar", (-10, 2.0, -29.4), (5, 4.6, -62), 80)
    p.view("back", (12, 2.0, -66), (-3, 4.4, -27), 72)
    p.view("passage", (0, 1.7, -21.8), (0, 1.45, 0), 80)
    p.view("stores", (-3.4, 1.7, -13.2), (-10, 1.2, -18), 80)
    p.view("muster", (3.6, 1.7, -11.6), (11, 1.2, -20), 82)
    p.view("barracks", (-3.4, 1.7, -0.6), (-11, 0.9, -3.8), 80)
    p.view("clinic", (3.3, 1.7, -5.6), (9, 0.8, 0.4), 80)
    p.view("command", (8.0, CY + 1.75, -0.6), (-2.5, CY + 1.1, -15), 80)
    p.view("window", (3.4, CY + 1.75, -16.6), (-6, CY + 0.2, -40), 78)
    return p
