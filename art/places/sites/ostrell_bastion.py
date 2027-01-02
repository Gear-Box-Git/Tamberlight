"""Ostrell Bastion, "OSTRELL 04": a stepped fortress in orbit with one walkable run through it.

Origin on the floor of the main hangar, on the centre line; the main hangar mouth faces -Z.
  y = 0    hangar, passage, stores, muster room, barracks, clinic
  y = 52   command, reached by lift, looking out through the slit in the top step
The ship hall is the west aisle of the hangar; the stack of hangars (kits/array.py) hangs off the west side on armoured trunks.
Weight inside comes from powered floor plates, as in the Corrin home hangar, and stops at the hangar mouth.
"""
import math

import numpy as np

from ..kit.mesh import Mesh, rx, ry, rz
from ..kit.place import Place
from ..kits import array, concourse
from ..kits.ostrell import _bars, H, KIT as OSTRELL, KNEE, LEAN, TALL, armour, bx, mc, mouth, on_quad, plate, quad_frame, sl, slits, teeth
from ..kits.station import KIT as STATION
from ..ostrell.common import bxbeam, cut, door, lift, ring, room, side, sign

# level: height, half width, half depth, corner cut
BELLY, LOW, BAND, SLOPE = (-30, 52, 36, 14), (-4, 100, 80, 38), (14, 100, 80, 38), (34, 74, 54, 28)
MID0, MID1 = (34, 54, 34, 20), (50, 49, 29, 18)
TOP0, TOP1 = (50, 35, 21.5, 12), (62, 31, 17.5, 10)
HX, HZ0, HZ1, HH = 22.0, -75.0, -27.0, 12.4  # main hangar
MW, MH = 44.0, 11.0                           # its mouth
STACK = (-138.0, 10.0, 32.0)                  # the hangars, off the west side, set so that big ships coming from the east get round
LIFTS = (-17.6, 0.0, -58.0)                   # the middle of the bank's front, in the west aisle
CY, SHAFT = 52.0, 4.2                         # command floor, lift centre z
SLIT = (53.2, 54.7, 11.0)                     # command window: bottom, top, half width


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
    m.collide((MW, 0.4, 5.7), (0, -0.2, -77.85))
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


# ---------------------------------------------------------------- hangar
def hangar(p):
    g = np.random.default_rng(41)
    m = Mesh()
    m.slab("concrete", -HX, HX, -0.4, 0, HZ0 - 0.6, HZ1 + 0.12, bevel=0, solid=True, color=0.5)
    for s in (-1, 1):
        x = s * HX
        z0, z1 = (HZ1, HZ0) if s > 0 else (HZ0, HZ1)
        q = [(x, 0, z0), (x, 0, z1), (x, HH, z1), (x, HH, z0)]
        if np.sign(quad_frame(q)[0, 2]) == s:
            q = [q[1], q[0], q[3], q[2]]
        armour(m, q, g, 2.4, (2.4, 4.8), (0.03, 0.09), (0.75, 1.0), "sage", 0, solid=0.8, heads=0.022)
        for i in range(7):  # faceted frames that lean in over the bay
            z = HZ0 + 3.6 + 6.8 * i
            o = [(0, 0), (1.0, 0), (0.7, 1.2), (0.55, 6.2), (3.6, HH), (0, HH)]
            r = ry(180) if s > 0 else np.eye(3)
            plate(m, "mid", o, 0.7, (x, 0, z + 0.35 * s), r)
            for y in (0.9, 3.0, 5.2):
                at = lambda h: float(np.interp(h, (0, 1.2, 6.2, HH), (1.0, 0.7, 0.55, 3.6)))  # how far the frame stands out
                lean = np.degrees(np.arctan2(at(y + 0.25) - at(y - 0.25), 0.5))
                m.box("black", (0.02, 0.5, 0.34), (x - s * at(y), y, z), rz(s * lean), bevel=0)
            m.collide((1.0, HH, 0.7), (x - s * 0.5, HH / 2, z))
            m.box("lamp_red", (0.16, 0.18, 0.3), (x - s * at(6.6), 6.6, z), bevel=0.02)
        for i in (3, 4) if s > 0 else (4,):  # hand rails where no gear stands, from frame to frame
            z = HZ0 + 3.6 + 6.8 * i
            for y in (0.6, 1.15):
                m.rod("yellow", (x - s * 0.66, y, z + 0.3), (x - s * 0.66, y, z + 6.5), 0.03, seg=12)
            for t in (2.3, 4.5):
                m.rod("yellow", (x - s * 0.66, 0, z + t), (x - s * 0.66, 1.15, z + t), 0.03, seg=12)
                m.cyl("steel_dark", 0.07, 0.014, (x - s * 0.66, 0, z + t), seg=16)
            m.collide((0.1, 1.2, 6.2), (x - s * 0.66, 0.6, z + 3.4))
        for k, (y, r, c) in enumerate(((7.4, 0.22, "steel_dark"), (8.0, 0.12, "orange"), (8.4, 0.12, "steel"))):
            m.rod(c, (x - s * 0.45, y, HZ0), (x - s * 0.45, y, HZ1), r, seg=20)
        # shut the slot between the mouth of the bay and the wall, and the one beside the door to the passage
        sl(m, "cream", *sorted((x - s * 0.01, x + s * 0.4)), -0.3, MH, HZ0 - 0.75, HZ0 + 0.3, bevel=0)
        m.collide((0.5, MH, 6), (x + s * 0.25, MH / 2, HZ0 - 2.6))
        sl(m, "grey", *sorted((s * 1.95, s * 2.4)), -0.3, H + 0.1, HZ1 - 0.015, HZ1 + 0.13, bevel=0, solid=True)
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
    rr = dict(course=2.4, wide=(2.4, 4.8), thick=(0.03, 0.09), tone=(0.75, 1.0), paint="grey", studs=0, solid=0.3, heads=0.022)
    back = lambda x0, x1, y0, y1: [(x1, y0, HZ1), (x0, y0, HZ1), (x0, y1, HZ1), (x1, y1, HZ1)]
    for x0, x1, y0, y1 in ((-HX, -2, 0, H), (2, HX, 0, H), (-HX, HX, H, 5.2), (-HX, -7, 5.2, 8), (7, HX, 5.2, 8), (-HX, HX, 8, HH)):
        armour(m, back(x0, x1, y0, y1), g, **rr)
    sl(m, "belly", -7, 7, 5.2, 8, HZ1 + 0.02, HZ1 + 0.3, bevel=0, solid=True)
    for i in range(7):
        m.box("window_warm" if i not in (1, 4) else "glass_dark", (1.75, 1.5, 0.05), (-6 + 2 * i, 6.7, HZ1), bevel=0)
        bx(m, "mid", (0.18, 2.4, 0.5), (-7 + 2 * i, 6.6, HZ1 - 0.2))
    bx(m, "mid", (14.6, 0.35, 0.9), (0, 5.3, HZ1 - 0.35), bevel=0.05)
    bx(m, "mid", (14.6, 0.35, 0.9), (0, 7.95, HZ1 - 0.35), bevel=0.05)
    for x, y, w, h in ((0, 9.55, 11.6, 1.9), (0, 3.02, 4.6, 0.36), (-14, 6.2, 4.6, 1.2), (14, 6.2, 5.6, 1.2)):  # boards the words are on
        bx(m, "belly", (w, h, 0.13), (x, y, HZ1 - 0.055), bevel=0.02)
    m.text("paint_white", "OSTRELL 04", 1.3, (0, 9.1, HZ1 - 0.12), ry(180), depth=0.03, track=0.1)
    m.text("paint_white", "ALL PERSONS WILL BE SCANNED", 0.2, (0, 2.95, HZ1 - 0.12), ry(180), depth=0.01, track=0.08)
    for s, t in ((-1, "FUEL"), (1, "REPAIR")):
        m.text("paint_white", t, 0.8, (s * 14, 5.9, HZ1 - 0.12), ry(180), depth=0.02, track=0.1)
    # floor: poured in bays with sealed joints between them, and let-in rings to tie a ship down
    for x in (-16, -8, 8, 16):
        m.box("black", (0.035, 0.0024, HZ1 - HZ0), (x, 0.0012, (HZ0 + HZ1) / 2), bevel=0, skip="-y")
    for k in range(int((HZ1 - HZ0) // 8)):
        z = HZ0 + 4.5 + 8 * k
        m.box("black", (2 * HX, 0.0028, 0.035), (0, 0.0014, z), bevel=0, skip="-y")
        for x in (-10.4, -5.2, 5.2, 10.4):
            m.cyl("steel_dark", 0.13, 0.005, (x, 0, z + 4), seg=16)
            m.cyl("black", 0.095, 0.0065, (x, 0, z + 4), seg=16)
            m.rod("steel_satin", (x - 0.095, 0.007, z + 4), (x + 0.095, 0.007, z + 4), 0.012, seg=8)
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
    m.text("paint_white", "1", 3.4, (7.6, 0.002, -36), up, depth=0.003)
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
                y0, y1 = a[1] + off, b[1] + off
                d.prism("yellow" if i % 2 else "black", [(a[0], -y0 - 0.28), (b[0], -y1 - 0.28), (b[0], -y1 + 0.28), (a[0], -y0 + 0.28)], 0.06, (0, 0, 0.24 if z > 0 else -0.3), rx(90))
        lo, hi = (5.5, MH + 0.8) if up_ else (-0.5, 5.5)
        d.collide((2 * HX, hi - lo, 0.84), (0, (hi + lo) / 2, 0))
        p.moving(name, "bay", d, (0, 0, HZ0 + 0.8), (0, 5.9 if up_ else -6.6, 0), 9.0, radius=4.0, use_at=(-19.5, 0, HZ0 + 5))
    # working gear
    p.put("ob_p_fuel", (-19.2, 0, -44), 90)
    p.point("term_fuel", "terminal", (-17.4, 0, -44), 1.8, label="Fuel")
    p.put("ob_p_repair", (17.6, 0, -47), -90)
    p.put("ob_p_terminal_repair", (16.4, 0, -41.8), -90)
    p.point("term_repair", "terminal", (15.5, 0, -41.8), 1.8, label="Repair")
    p.put("pr_terminal_ship", (-15.6, 0, -34), 90)
    p.point("term_ship", "terminal", (-14.7, 0, -34), 1.8, label="Ship")
    for x, yaw in ((-3.4, 180), (3.4, 180), (-5.8, 180), (5.8, 180)):
        p.put("ob_p_barrier", (x, 0, -30.4), yaw)
    for i, z in enumerate((-68.0, -61.2, -54.4)):  # one bay each, between the wall frames
        p.put("ob_p_lockers", (21.6, 0, z + 0.98), -90)
        p.put(("ob_p_lockers_kit", "ob_p_shelf_b", "ob_p_shelf")[i], (21.6, 0, z - 0.98), -90)
    p.put("ob_p_gunrack", (-21.6, 0, -68.0), 90)  # the rest of that side is the ship hall's lifts
    for c, x, y, z, a in (("green", 19.2, 0, -33.2, 4), ("white", 19.2, 0, -31.7, -3), ("green", 19.1, 1.25, -32.4, 8), ("orange", 17.6, 0, -32.2, 0),
                          ("green", -19.8, 0, -47.0, 2), ("teal", -19.8, 0, -48.6, -4), ("green", -19.0, 0, -37.2, 12)):
        p.put(f"pr_crate_{c}", (x, y, z), a, tint="#C9CEC4")
    p.put("pr_workbench", (17, 0, -28), 180)
    p.put("pr_tool_cart_yellow", (14.8, 0, -51), 60)
    p.put("pr_tool_cart_red", (15.2, 0, -37), -75)
    for x, z in ((-13.6, -70), (13.6, -70), (-13.6, -32), (13.6, -32)):
        p.put("pr_cone", (x, 0, z))
    p.put("ob_p_bottle", (-8.4, 0.5, HZ1 - 0.05), 180)
    p.put("ob_p_bottle", (8.4, 0.5, HZ1 - 0.05), 180)


# ---------------------------------------------------------------- rooms
def decks(p):
    m = Mesh()
    # passage
    room(p, -2, 2, -26.4, 1.6, run=True, doors=(("w", 2), ("e", 2), ("w", 5), ("e", 5)),
         special={("n", 0): "ob_bulkhead_door", ("s", 0): "ob_bulkhead_door", ("w", 1): "ob_wall_service", ("e", 3): "ob_wall_service",
                  ("w", 3): "ob_wall_rail", ("e", 1): "ob_wall_rail", ("w", 6): "ob_wall_service", ("e", 4): "ob_wall_rail", ("w", 4): "ob_wall_rail"})
    p.put("ob_bulkhead_door", (0, 0, HZ1), 180)  # the same door seen from the hangar
    door(p, "door_scan", (0, 0, -26.7))
    p.put("ob_p_scan_gate", (0, 0, -23.4))
    p.put("ob_p_jumpseat", (-1.62, 0, -9.4), 90)
    p.put("ob_p_jumpseat", (-1.62, 0, -8.4), 90)
    p.put("ob_p_bottle", (2.0, 0.3, -9.9), -90)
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
    sl(m, "mid", -8.72, -8.48, 0, 1.0, -22.36, -18.65, solid=True)
    cage = Mesh()  # bars from the counter to the wall on one side, and to the keeper's way through on the other
    _bars(cage, 18.6, 22.36, lean1=True)
    _bars(cage, 12.2, 14.2)
    m.merge(cage, (-8.6, 0, 0), ry(90))
    for z in (-18.6, -14.2, -12.2):
        bx(m, "yellow", (0.07, H, 0.07), (-8.6, H / 2, z), bevel=0.006)
    for z, k in ((-20.4, "ob_p_shelf"), (-18.2, "ob_p_shelf_b"), (-14.6, "ob_p_shelf_parts"), (-12.4, "ob_p_shelf")):
        p.put(k, (-14.6 + TALL + 0.28, 0, z), 90)
    p.put("ob_p_shelf_b", (-11.6, 0, -22.4 + TALL + 0.28))
    p.put("ob_p_table_b", (-5.2, 0, -20.6), 0)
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
    for z, k in ((-17.9, "ob_p_table"), (-14.9, "ob_p_table_b")):
        p.put(k, (9.6, 0, z))
    p.put("ob_p_gunrack", (6.2, 0, -10.7), 180)
    p.put("ob_p_gunrack", (8.6, 0, -10.7), 180)
    p.put("ob_p_lockers_kit", (11.4, 0, -10.7), 180)
    for z in (-20.6, -19.7):
        p.put("ob_p_jumpseat", (3.0, 0, z), 90)
    p.put("ob_p_plot", (5.0, 0, -19.4), scale=0.75)
    p.spawn("npc_guard", (5.0, 0, -13.4), 120)
    for x in (5.6, 11.6):
        p.light((x, 2.7, -16.4), "#F2F4F2", 3.0, 9.5, far=45)

    # barracks
    room(p, -14.6, -2.6, -6.4, 1.6, doors=(("e", 0),), special={("n", 2): "ob_wall_service", ("w", 0): "ob_wall_rail", ("w", 1): "ob_wall_rail"})
    for i, x in enumerate((-12.9, -10.3, -7.7)):
        p.put("ob_p_bunk_b" if i == 1 else "ob_p_bunk", (x, 0, -6.4 + TALL + 0.5))
        if i < 2:
            p.put("ob_p_bunk", (x, 0, 1.6 - TALL - 0.5), 180)
    p.put("ob_p_lockers_kit", (-7.4, 0, 1.3), 180)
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
    p.put("ob_p_lockers_med", (7.2, 0, -6.1))
    p.put("ob_p_console_med", (9.75, 0, -4.3), -90)
    p.put("ob_p_chair", (8.75, 0, -4.3), 90)
    p.spawn("clinic", (4.4, 0.04, -2.4), 180)
    p.light((6.6, 2.7, -2.4), "#F4F8FF", 3.4, 10, far=45)
    p.own_mesh("signs", m)


def command(p):
    y, z0 = CY, -18.4
    room(p, -12, 12, z0, 1.6, y, special={**{("n", i): None for i in range(6)}, ("s", 2): None, ("s", 3): None,
                                          ("w", 2): "ob_wall_service", ("e", 2): "ob_wall_service"})
    p.put("ob_bulkhead_door", (0, y, 1.6), 180)
    m = Mesh()
    for s in (-1, 1):  # flat infill beside the lift door
        sl(m, "belly", *sorted((s * 2, s * 4)), y, y + H, 1.62, 1.66, bevel=0)
        for y0, y1 in ((y + 0.13, y + 1.6), (y + 1.62, y + H)):  # two plates, screwed down, like the wall they join
            sl(m, "grey", *sorted((s * 2.01, s * 3.99)), y0, y1, 1.6, 1.64)
            for x in (2.12, 3.0, 3.88):
                for v in (y0 + 0.11, y1 - 0.11):
                    m.cyl("steel_satin", 0.014, 0.004, (s * x, v, 1.6), rx(-90), seg=6)
        sl(m, "belly", *sorted((s * 2, s * 4)), y, y + 0.12, 1.588, 1.66, bevel=0.004)  # skirting
        m.collide((2, H, 0.3), (s * 3, y + H / 2, 1.75))
        sl(m, "grey", *sorted((s * 3.85, s * 4.35)), y, y + H, 1.655, 1.74, bevel=0)  # behind the joint of the two
        plate(m, "grey", [(0, KNEE), (0, H), (LEAN + 0.1, H)], 0.1, (s * 4.0, y, 1.6), ry(90))  # shuts the wedge beside the leaning wall
    # window wall and the deep armoured slit
    a, b, hw = SLIT
    sl(m, "mid", -12, 12, y, a, z0 - 0.3, z0, bevel=0.02, solid=True)
    sl(m, "mid", -12, 12, b, y + H, z0 - 0.3, z0, bevel=0.02, solid=True)
    sl(m, "belly", -12, 12, y - 0.3, y + 0.12, z0 - 0.1, z0 + 0.014, bevel=0.004)  # skirting, down past the edge of the floor
    for s in (-1, 1):
        sl(m, "mid", *sorted((s * hw, s * 12)), a, b, z0 - 0.3, z0, bevel=0.02, solid=True)
        sl(m, "belly", *sorted((s * hw, s * (hw + 0.3))), a, b, z0 - 2.2, z0 - 0.3, bevel=0)
    sl(m, "belly", -hw, hw, a - 0.2, a, z0 - 2.3, z0 - 0.3, bevel=0)
    sl(m, "belly", -hw, hw, b, b + 0.2, z0 - 1.9, z0 - 0.3, bevel=0)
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
        for h in (0.68, 1.15):
            m.rod("orange", (s * 3.5, y + h, -6.52), (s * 3.5, y + h, -2.68), 0.024, seg=8, caps=True)
        m.collide((0.08, 1.0, 3.9), (s * 3.5, y + 0.68, -4.6))
    p.own_mesh("command_room", m)
    for x, k in ((-8.4, "_b"), (-5.2, ""), (-2.0, "_c"), (2.0, ""), (5.2, "_b"), (8.4, "_c")):
        p.put("ob_p_console" + k, (x, y, z0 + 0.5))
        p.put("ob_p_chair", (x, y, z0 + 1.75), 180)
    for s in (-1, 1):
        for zz in (-12.4, -10.0):
            p.put("ob_p_console_b" if s > 0 else "ob_p_console_c", (s * 11.2, y, zz), -90 * s)
            p.put("ob_p_chair", (s * 9.95, y, zz), 90 * s)
        p.put("ob_p_lockers_kit" if s > 0 else "ob_p_lockers", (s * 11.7, y, -2.4), -90 * s)
        p.put("ob_p_shelf_b" if s > 0 else "ob_p_shelf", (s * 6.6, y, 1.6 - TALL - 0.28), 180)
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


# ---------------------------------------------------------------- ship hall and hangars
def hull_x(y, z):
    """How far out the hull's west face stands at that height and place along."""
    levels = (BELLY, LOW, BAND, SLOPE)
    ys = [lv[0] for lv in levels]
    X, Z, C = (float(np.interp(y, ys, [lv[i] for lv in levels])) for i in (1, 2, 3))
    return -(X - max(0.0, abs(z) - (Z - C)))


def strut(m, a, b, w):
    a, b = np.asarray(a, float), np.asarray(b, float)
    long = np.linalg.norm(b - a)
    f = (b - a) / long
    side = np.cross((0, 1, 0), f)
    side /= np.linalg.norm(side)
    bxbeam(m, a, b, w)
    m.collide((w, w, long), (a + b) / 2, np.column_stack([side, np.cross(f, side), f]))
    for t in (0.03, 0.5, 0.97):  # clamps
        at = a + (b - a) * t
        m.beam("steel_dark", at - f * 0.5, at + f * 0.5, w + 0.5)


def trunk(p, m, g, x0, x1, y, z, k=4.2, c=1.8):
    """Armoured eight sided way from the hull out to the stack, plated, collared, with lit slits."""
    o = [(-k, -k + c), (-k + c, -k), (k - c, -k), (k, -k + c), (k, k - c), (k - c, k), (-k + c, k), (-k, k - c)]
    for i in range(8):  # (z, y) round the section
        (u0, v0), (u1, v1) = o[i], o[(i + 1) % 8]
        q = [np.array(v, float) for v in ((x0, y + v0, z + u0), (x1, y + v0, z + u0), (x1, y + v1, z + u1), (x0, y + v1, z + u1))]
        if np.dot(quad_frame(q)[:, 2], (0, v0 + v1, u0 + u1)) < 0:
            q = [q[1], q[0], q[3], q[2]]
        armour(m, q, g, 2.4, (2.6, 6.0), (0.08, 0.3), (0.55, 0.95))
        bxbeam(m, (x0, y + v0, z + u0), (x1, y + v0, z + u0), 0.45)
    m.collide((x1 - x0, 2 * k, 2 * (k - c)), ((x0 + x1) / 2, y, z))
    m.collide((x1 - x0, 2 * (k - c), 2 * k), ((x0 + x1) / 2, y, z))
    for x, wide, deep in ((x0, 1.35, 1.6), (x0 + 10.5, 1.15, 1.0), (x0 + 21, 1.15, 1.0), (x1 - 2.4, 1.35, 2.4)):
        plate(m, "mid", [(u * wide, v * wide) for u, v in o], deep, (x, y, z), ry(90))
        m.collide((deep, 2 * k * wide, 2 * k * wide - c), (x + deep / 2, y, z))
    for x in (x0 + 4, x0 + 6, x0 + 14.5, x0 + 16.5, x0 + 25, x0 + 27):
        for s in (-1, 1):
            bx(m, "belly", (1.5, 1.2, 0.3), (x, y + 0.4, z + s * (k + 0.2)), bevel=0.06)
            m.box("window_warm", (1.1, 0.4, 0.04), (x, y + 0.4, z + s * (k + 0.37)), bevel=0)
    for s in (-1, 1):
        m.rod("orange", (x0, y + k + 0.5, z + s * 1.2), (x1, y + k + 0.5, z + s * 1.2), 0.28, seg=10)
    p.light((x0 + 5, y + k + 3, z), "#F6E6CC", 5.0, 16, far=600)


def hangars(p):
    """The stack of hangars off the west side, the armoured trunks out to it, and the ship hall in the west aisle of the big hangar."""
    array.stack(p, STACK, 90)
    g = np.random.default_rng(412)
    m = Mesh()
    back, y1 = STACK[0] + array.IN, STACK[1] + array.DECKS[0]  # the bottom deck is level with the band
    for z in (-48.0, 48.0):  # clear of the two mouths in that face; run in far enough to meet the slanted corner
        trunk(p, m, g, back, hull_x(y1, abs(z) + 5.5) + 0.5, y1, z)
    for x in (back + 2, back + 20):  # tied to each other
        strut(m, (x, y1, -44), (x, y1, 44), 1.6)
    strut(m, (back + 2, y1, -44), (back + 20, y1, 44), 0.9)
    strut(m, (back + 2, y1, 44), (back + 20, y1, -44), 0.9)
    for z in (-48.0, -16.0, 16.0, 48.0):  # raking struts down from the top step; none under, where large ships come round
        strut(m, (back, STACK[1] + array.DECKS[1], z), (hull_x(34.0, z) + 1.5, 34.0, z), 2.2)
    p.own_mesh("stack_joint", m)
    ship_hall(p)


def ship_hall(p):
    x, _, z = LIFTS
    n = 5
    half = n * array.PITCH / 2
    array.lifts(p, LIFTS, 90, n=n)
    m = Mesh()
    wall = -HX
    # canopy over the lifts, its front cut in teeth, and a faceted pier at each end
    sl(m, "mid", wall, x + 0.55, 3.08, 3.42, z - half - 0.5, z + half + 0.5, bevel=0.06, solid=True)
    sl(m, "belly", x + 0.05, x + 0.62, 3.42, 4.2, z - half - 0.5, z + half + 0.5, bevel=0.08)
    for i in range(round(2 * half + 1)):  # a hazard band along the lip
        m.box("yellow" if i % 2 else "black", (0.02, 0.22, 1.0), (x + 0.56, 3.25, z - half + i), bevel=0)
    m.text("paint_white", "SHIP HALL   LIFTS TO THE HANGARS", 0.36, (x + 0.65, 3.68, z), ry(90), depth=0.02, track=0.08)
    pier = [(0, 0), (3.5, 0), (3.5, 0.5), (3.15, 1.1), (3.15, 2.6), (3.65, 3.08), (0, 3.08)]  # x out from its back, y
    for s in (-1, 1):
        zz = z + s * (half + 0.24)
        plate(m, "grey", pier, 0.44, (x - 3.34, 0, zz - 0.22))
        m.collide((3.4, 3.08, 0.44), (x - 1.64, 1.54, zz))
        bx(m, "mid", (0.3, 2.3, 0.18), (x - 0.12, 1.5, zz), bevel=0.03)
        m.box("lamp_red", (0.06, 0.24, 0.12), (x + 0.05, 2.3, zz), bevel=0.01)
    for k in range(n):  # a lamp over each door and hatching before it
        zz = z + (k - (n - 1) / 2) * array.PITCH
        bx(m, "steel_dark", (0.5, 0.08, 1.5), (x + 0.3, 3.05, zz))
        m.box("lamp_cool", (0.34, 0.02, 1.3), (x + 0.3, 3.0, zz), bevel=0)
        for i in range(8):
            m.box("yellow" if i % 2 else "black", (0.22, 0.006, 0.2), (x + 0.2, 0.004, zz - 0.7 + 0.2 * i), bevel=0)
    for k in (-1.5, 0, 1.5):
        p.light((x + 1.2, 2.8, z + k * array.PITCH), "#F4EFE4", 2.4, 7, far=60)

    # the ship desks along the back wall, each in its own bay between fins
    xs = [-20.2 + 1.75 * i for i in range(6)]
    for i, xx in enumerate(xs):
        array.desk(p, i + 1, (xx, 0, HZ1 - 0.1), 180)
    fin = [(0, 0), (0.75, 0), (0.75, 0.95), (0.5, 1.3), (0.5, 2.25), (0.9, 2.55), (0, 2.55)]
    for i in range(7):
        xx = xs[0] - 0.875 + 1.75 * i
        plate(m, "mid", fin, 0.16, (xx - 0.08, 0, HZ1 - 0.02), ry(90))
        m.collide((0.16, 2.55, 0.75), (xx, 1.27, HZ1 - 0.4))
    mid, long = (xs[0] + xs[-1]) / 2, 6 * 1.75 + 0.2
    sl(m, "belly", mid - long / 2, mid + long / 2, 2.55, 3.15, HZ1 - 0.9, HZ1, bevel=0.07)
    m.text("paint_white", "SHIP DESKS", 0.3, (mid, 2.72, HZ1 - 0.93), ry(180), depth=0.02, track=0.12)
    for xx in xs:
        m.box("lamp_warm", (1.1, 0.02, 0.22), (xx, 2.54, HZ1 - 0.68), bevel=0)
    for xx in (xs[1], xs[4]):
        p.light((xx, 2.4, HZ1 - 1.4), "#FFE6C4", 2.4, 6.5, far=60)

    # floor: the walk from the desks to the lifts, and where people arrive
    for xx in (-15.3, -13.4):
        m.box("paint_white", (0.1, 0.005, 20), (xx, 0.003, -40), bevel=0)
    for zz in (-42.3, -34.5):
        m.box("yellow", (2.9, 0.007, 0.12), (-16.9, 0.004, zz), bevel=0)
    for xx in (-18.3, -15.5):
        m.box("yellow", (0.12, 0.006, 7.8), (xx, 0.0035, -38.4), bevel=0)
    p.own_mesh("ship_hall", m)
    array.arrive(p, [(-17.6 + 1.4 * (i % 2), 0, -41.5 + 1.25 * (i // 2), -90) for i in range(12)])


def build():
    p = Place("ostrell_bastion", [OSTRELL, STATION, array.KIT, concourse.KIT])
    p.spawn("hangar", (-6.5, 0, -28.6), 20)
    hull(p)
    hangar(p)
    decks(p)
    lift(p, SHAFT, CY, "lift_command", 16.0, "door_lift_low", "door_lift_high")
    command(p)
    hangars(p)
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
    p.view("lifts", (-12.8, 1.65, -47.5), (-19.5, 1.7, -59.0), 80)
    p.view("desks", (-13.0, 1.65, -34.0), (-16.5, 1.4, -27.0), 80)
    p.view("stack", (-390, 150, -330), (-120, 25, 20), 60)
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
