"""Odd Lot: a small Patchwork Union station. Three old hulls, a borrowed flight deck and three quarters of a wheel.

Frame: origin on the floor of the middle hull, flight deck at the -Z end. Ships come straight down on to the deck.
A wheel with a quarter missing would shake itself apart, so it does not turn. Floor plates give the weight instead,
and they stop at the deck rail.

    middle hull   lock (Ostrell), Swap Floor (Harrow), repair bay (Halloran), lookout above the lock, crate hold below
    left hull     canteen (Dray), bunks (Calloway)
    right hull    plant (Reefwright), strongroom (Ostrell)
    back hull     ship hall behind the repair bay: lifts and ship desks for the stack of hangars lashed on astern (+Z)
Two tunnels run to each side hull, so every room has two ways out.
"""
import math

import numpy as np

from ..kit.mesh import Mesh, catenary, rx, ry, rz
from ..kit.place import Place
from ..kit import lifts
from ..kits import patchwork as pw, patchwork_land as pl
from ..kits import array, concourse
from ..kits import props_patchwork as sv
from ..kits.patchwork import CREAM, DOORS, KIT, ORANGE, PAINT, SAGE, hand, leaf, paint, room, sign
from ..kits.screens import KIT as SCREENS
from ..kits.station import KIT as STATION, stairs

AX, AY, AR = 0.0, 3.0, 9.0            # middle hull
SX, SY, SR = 28.0, 2.0, 5.8           # side hulls, at -SX and +SX
FRONT = -14.0                         # outer face of the front bulkhead
DX, DZ0, DZ1 = 18.0, -66.0, -14.0     # flight deck
MY, MZ = 4.4, -5.6                    # lookout floor and its open edge
HOLD = -6.0
BZ0, BZ1 = 34.0, 50.0                 # the ship hall in the back hull, inside walls at x = -BX and BX
BX = 8.0
# The hangars. Their frame's station side is array.BACK nearer, and a post of it stands at x = 0. Keep the large one off
# x = 0: the autopilot takes a ship dead astern on a hangar's own middle line to be in its doorway, and flies it through us.
STACK = (16.0, 8.0, 74.0)
TUNNELS = (2.0, 19.0)
TUNNEL_HOLE = (2.4, 2.6)
WHEEL = np.array([0.0, 3.0, 10.0])


# ---------------------------------------------------------------- hulls
def flange(m, x, y, z, w=8.0, h=6.6):
    """Plate welded round a tunnel (3.9 x 3.9 m) where it goes through a hull side."""
    y0, y1, k = -0.66, 3.16, 1.91
    for a, b, c, d, col in ((z - w / 2, z - k, y - h / 2, y + h / 2, ORANGE), (z + k, z + w / 2, y - h / 2, y + h / 2, CREAM),
                            (z - k, z + k, y1, y + h / 2, "#6F7F5C"), (z - k, z + k, y - h / 2, y0, "#A6A29A")):
        m.slab(PAINT, x - 0.2, x + 0.2, c, d, a, b, bevel=0.03, color=paint(col, 0.8))
        m.collide((0.4, d - c, b - a), (x, (c + d) / 2, (a + b) / 2))
    for e in (z - w / 2, z + w / 2):
        m.box("rust", (0.5, h + 0.08, 0.2), (x, y, e))


def hulls(p):
    def tcut(x0, x1):
        return [((x0, -1.6, z - 2.6), (x1, 4.2, z + 2.6)) for z in TUNNELS]

    m = Mesh()
    cuts = tcut(5, 12) + tcut(-12, -5) + [((-7.2, -9, 3.2), (7.2, -1.2, 12.8))]
    pw.hull(m, AR, FRONT + 0.5, 34, 101, cuts=cuts, at=(AX, AY), windows=0.14)
    for s in (-1, 1):
        for z in TUNNELS:
            flange(m, s * 8.5, 1.3, z)
    p.own_mesh("hull_middle", m)
    for s, n, z0, z1, seed in ((-1, "left", -6, 23, 211), (1, "right", -5.5, 23.5, 307)):
        m = Mesh()
        a, b = sorted((s * 20, s * 26))
        pw.hull(m, SR, z0, z1, seed, seg=20, cuts=tcut(a, b), at=(s * SX, SY), windows=0.18)
        pw.dome(m, SR, z0, -1, seed, seg=20, at=(s * SX, SY))
        pw.dome(m, SR, z1, 1, seed + 1, seg=20, at=(s * SX, SY))
        for z in TUNNELS:
            flange(m, s * 22.4, 1.3, z, 7.2, 5.6)
        p.own_mesh(f"hull_{n}", m)
    for s in (-1, 1):
        for z in TUNNELS:
            for i in range(4):
                p.put("pw_tunnel_blind" if (i, z) in ((3, 2.0), (0, 19.0)) else f"pw_tunnel_{'ab'[i % 2]}", (s * (9 + 4 * i), 0, z), 90)
            for x in (6.65, 23.35):
                p.put("pw_collar_tunnel", (s * x, 0, z), 90)


def bulkhead(p):
    """Flat front of the middle hull: lock door below, lookout window above, painted name."""
    m = Mesh()
    circle = [(AR + 0.35) * np.array([math.cos(t), math.sin(t)]) + [0, -AY] for t in np.linspace(0, 2 * math.pi, 40, endpoint=False)]
    dw, dh = 2.0, 2.45
    wx, w0, w1 = 4.6, MY + 0.95, MY + 3.1
    door = [(-dw / 2, 0), (dw / 2, 0), (dw / 2, -dh), (-dw / 2, -dh)]
    win = [(-wx, -w0), (wx, -w0), (wx, -w1), (-wx, -w1)]
    m.prism("steel_dark", circle, 0.5, (0, 0, FRONT), rx(90), holes=[door, win])
    m.lathe("yellow", [(AR + 0.2, -0.35), (AR + 0.6, -0.35), (AR + 0.6, 0.35), (AR + 0.2, 0.35)], (0, AY, FRONT + 0.3), rx(90), seg=40)
    g = np.random.default_rng(17)
    holes = ((-dw / 2 - 0.4, dw / 2 + 0.4, -0.3, dh + 0.4), (-wx, wx, w0, w1))

    def plate(x0, y0, c):
        """One square of patching, or four smaller ones where it would cross the rim or an opening."""
        hit = any(x0 < a1 + 0.05 and x0 + c > a0 - 0.05 and y0 < b1 + 0.05 and y0 + c > b0 - 0.05 for a0, a1, b0, b1 in holes)
        if hit or max(math.hypot(x, y - AY) for x in (x0, x0 + c) for y in (y0, y0 + c)) > AR + 0.15:
            if c > 0.5:
                for a in (0, c / 2):
                    for b in (0, c / 2):
                        plate(x0 + a, y0 + b, c / 2)
            return
        t = 0.05 + 0.09 * g.random()
        m.slab(PAINT, x0 + 0.02, x0 + c - 0.02, y0 + 0.02, y0 + c - 0.02, FRONT - t, FRONT, bevel=0.012,
               color=pw.pick(g, int(x0 // 4.6) + int(y0 // 5.7) + 9))

    for i in range(-9, 9):
        for j in range(-9, 9):
            plate(i * 1.15, AY + j * 1.15, 1.15)
    # doorway armour, off a warship
    for s in (-1, 1):
        m.slab(PAINT, *sorted((s * dw / 2, s * (dw / 2 + 0.55))), 0, dh + 0.6, FRONT - 0.4, FRONT + 0.05, bevel=0.08, color=paint("#6F7274"))
        m.collide((0.55, dh + 0.6, 0.4), (s * (dw / 2 + 0.275), (dh + 0.6) / 2, FRONT - 0.2))
        m.box("lamp_amber", (0.12, 0.5, 0.05), (s * (dw / 2 + 0.28), 1.9, FRONT - 0.42), bevel=0)
    m.slab(PAINT, -dw / 2 - 0.57, dw / 2 + 0.57, dh, dh + 0.62, FRONT - 0.45, FRONT + 0.05, bevel=0.08, color=paint("#6F7274"))
    hand(m, "WIPE YOUR BOOTS", 0.24, (0, dh + 0.18, FRONT - 0.45), ry(180), seed=4)
    # window
    m.box("glass", (2 * wx, w1 - w0, 0.05), (0, (w0 + w1) / 2, FRONT + 0.2), bevel=0)
    for i in range(6):
        m.box("yellow", (0.12, w1 - w0, 0.3), (-wx + 2 * wx * i / 5, (w0 + w1) / 2, FRONT + 0.17), bevel=0.02)
    for y in (w0, w1):
        m.box("yellow", (2 * wx + 0.2, 0.14, 0.5), (0, y, FRONT + 0.05), bevel=0.02)
    # name board: a tail fin on its side
    m.prism(PAINT, [(-5.4, -8.3), (5.0, -8.1), (4.1, -10.3), (-4.4, -10.5)], 0.12, (0, 0, FRONT - 0.32), rx(90), color=paint("#6F7F5C"))
    hand(m, "ODD LOT", 1.45, (0.2, 8.6, FRONT - 0.32), ry(180), seed=9, depth=0.02)
    for x in (-4, 0, 4):
        m.rod("steel_dark", (x, 10.4, FRONT + 0.05), (x, 11.0, FRONT - 1.1), 0.04, seg=12)
        m.rod("steel_dark", (x, 11.3 if x == 0 else 11.0, FRONT + 0.05), (x, 11.0, FRONT - 1.1), 0.03, seg=12)
        for y in (8.5, 9.9):
            m.box("steel_dark", (0.2, 0.2, 0.34), (x, y, FRONT - 0.1), bevel=0.01)
        m.box("steel_dark", (0.5, 0.2, 0.3), (x, 11.0, FRONT - 1.2), rx(35))
        m.box("lamp_warm", (0.42, 0.02, 0.22), (x, 10.9, FRONT - 1.25), rx(35), bevel=0)
    p.own_mesh("bulkhead", m)
    for a, b, c0, d in ((-AR, -dw / 2, -4, w0), (dw / 2, AR, -4, w0), (-dw / 2, dw / 2, dh, w0), (-dw / 2, dw / 2, -4, 0), (-7.5, 7.5, w0, 11)):
        p.collide((b - a, d - c0, 0.5), ((a + b) / 2, (c0 + d) / 2, FRONT + 0.25))


def wheel(p):
    def seg(piece, deg, r=pw.WHEEL_R):
        c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
        rot = np.column_stack([(c, s, 0), (0, 0, -1), (-s, c, 0)])
        p.put(piece, WHEEL + r * np.array([c, s, 0]), rot=rot, group="wheel")

    for k in range(32):
        a = pw.WHEEL_STEP * (k + 0.5)
        seg("pw_wheel_lattice" if 180 < a < 270 else f"pw_wheel_{'abcd'[(k * 7 + k // 5) % 4]}", a)
    # ends of the finished part
    seg("pw_wheel_end_b", 180)
    seg("pw_wheel_end_a", 270)
    for a, dark in ((90, False), (30, False), (150, True), (-40, False)):
        c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
        rot = np.column_stack([(-s, c, 0), (0, 0, 1), (c, s, 0)])
        for i in range(4):
            p.put("pw_spoke_dark_12" if dark else "pw_spoke_12", WHEEL + (14.4 + 11 * i) * np.array([c, s, 0]), rot=rot, scale=(1, 1, 11 / 12), group="wheel")
    m = Mesh()
    for a, z, sag, mat in ((70, 14, 9, "black"), (118, 6, 5, "orange_panel"), (200, 12, 8, "orange_panel"), (-65, 16, 10, "black"), (47, 4, 7, "steel")):
        d = np.array([math.cos(math.radians(a)), math.sin(math.radians(a)), 0])
        m.tube(mat, catenary(WHEEL + d * 9 + [0, 0, z - 10 if a == -65 else 0], WHEEL + d * 53 + [0, 0, z - 10], sag, 20), 0.16, seg=6, caps=False)
    p.own_mesh("cables", m, group="wheel")


def clutter(p):
    """Things strapped to the outside."""
    top = SY + SR
    p.put("pw_wreck_wedge", (-SX, top + 1.2, 9), 172)
    p.put("pw_wreck_shuttle", (SX, top + 2.5, 7), 20)
    m, q = Mesh(), ry(172)
    for z in (4.6, 6.4, -6.5):  # bearers the skids are welded to, with legs down to the hull
        w = 3.5 if z > 0 else 0.8
        c = np.array([-SX, 0, 9]) + q @ np.array([0, 0, z])
        m.box("rust", (2 * w, 0.24, 0.3), c + [0, top + 0.19, 0], q, bevel=0.02)
        for x in (-w + 0.3, w - 0.3):
            f = c + q @ np.array([x, 0, 0])
            m.box("rust", (0.3, 1.4 if z > 0 else 0.5, 0.26), [f[0], top + 0.1 - (0.7 if z > 0 else 0.25), f[2]], q, bevel=0.02)
            m.box("steel_dark", (0.7, 0.08, 0.7), [f[0], SY + math.sqrt(SR ** 2 - (f[0] + SX) ** 2) + 0.05, f[2]], rz(-math.degrees(math.asin((f[0] + SX) / SR))), bevel=0.02)
    # the shuttle lies in two cradles, a chain-tight belt over each
    c = Mesh()
    for z in (-3.0, 4.8):
        arc = [(2.17 * math.cos(t), 2.17 * math.sin(t)) for t in np.radians(np.linspace(215, 325, 15))]
        c.prism("rust", [(x, -y) for x, y in arc] + [(2.1, 3.2), (-2.1, 3.2)], 0.3, (0, 0, z - 0.15), rx(90))
        a = math.degrees(math.acos(2.18 / math.hypot(3.1, 2.75)))
        b = math.degrees(math.atan2(-2.75, 3.1))
        over = [(3.1, -2.75)] + [(2.18 * math.cos(t), 2.18 * math.sin(t)) for t in np.radians(np.linspace(b + a, 180 - b - a, 25))] + [(-3.1, -2.75)]
        for zz in (-0.45, 0.45):
            c.tube("yellow", [(x, y, z + zz) for x, y in over], 0.045, seg=8)
            for x in (-3.1, 3.1):
                c.box("steel_dark", (0.5, 0.3, 0.3), (x, -2.88, z + zz), rz(-np.sign(x) * 32), bevel=0.02)
    m.merge(c, (SX, top + 2.5, 7), ry(20))
    p.own_mesh("straps", m)
    tints = [ORANGE, "#6F7F5C", CREAM, "#A6A29A", "#4C5A70", "#B08F45"]
    n, stacks = 0, {}
    for s in (-1, 1):
        for z in (-3.5, -0.7, 5.6, 8.4, 11.2):
            for y in (-3.5, -6.15, -8.8):
                if (n * 5 + 3) % 7 > (4 if y > -8 else 2):
                    n += 1
                    continue
                lo, hi = stacks.get((s, z), (y, y))
                stacks[s, z] = min(y, lo), max(y, hi)
                p.put("pw_box_home", (s * (9.4 + 1.1 * ((n * 3) % 4) / 2), y, z), 0 if s > 0 else 180, tint=tints[(n * 4) % 6])
                n += 1
    # each stack hangs in a frame off the hull: posts between the boxes, bearers they are welded to
    m = Mesh()
    for (s, z), (lo, hi) in stacks.items():
        for d in (-1, 1):
            zz = z + d * 1.4 - 0.004 * d
            for x in (8.3, 11.4):
                m.box("rust", (0.2, -0.55 - lo + 0.1, 0.15), (s * x, (-0.55 + lo - 0.1) / 2, zz), bevel=0.015)
            m.box("rust", (4.0, 0.2, 0.12), (s * 9.7, -0.7, zz), bevel=0.015)
            m.beam("rust", (s * 11.3, -0.75, zz), (s * 8.3, -2.9, zz), 0.13)
            for y in np.arange(hi, lo - 0.1, -2.65):
                m.box("steel_dark", (5.6, 0.16, 0.18), (s * 9.9, y + 0.09, zz), bevel=0.012)
            if abs(zz - 2) > 2.4:
                m.beam("rust", (s * 11.3, -0.65, zz), (s * 8.55, 1.9, zz), 0.13)
    p.own_mesh("stack_frames", m)
    for at, yaw in (((-3, 12, 22), 0), ((2.5, 11.7, -4), 0), ((SX, 7.8, 19), 0), ((-SX - 1, 7.8, -3), 0), ((0, 11.9, 31), 0)):
        p.put("pw_mast", at, yaw, solid=False)
    p.put("ex_dish", (3.4, 11.2, 12), rot=rx(-28) @ rz(-20), scale=1.15, solid=False)
    p.put("ex_dish", (-2.5, 11.3, 3), rot=rx(-55) @ rz(12), scale=0.9, solid=False)
    p.put("ex_solar_wing", (66, 12, 10), 0, scale=0.8)
    p.put("ex_radiator", (0, 11.5, 27), rot=rz(80), scale=1.2)
    g = np.random.default_rng(44)
    for _ in range(26):
        a, r = g.random() * 2 * math.pi, g.uniform(30, 115)
        at = WHEEL + [r * math.cos(a), r * math.sin(a), g.uniform(-60, 70)]
        if abs(at[0]) < 45 and at[2] < 0 and at[1] > -10 or at[2] > 45 and at[1] > -25:  # nothing drifts over the deck or by the hangars
            continue
        p.put("pw_debris", at, 360 * g.random(), scale=g.uniform(0.8, 2.2), solid=False)


# ---------------------------------------------------------------- flight deck
def deck(p):
    g = np.random.default_rng(23)
    for i in range(9):
        for k in range(13):
            yaw = 90 * int(g.integers(4))
            p.put(f"pw_deck_{'abcd'[g.integers(4)]}", (-16 + 4 * i, 0, DZ1 - 2 - 4 * k), yaw, tint=0.7 + 0.3 * g.random(), solid=False)
    p.collide((36, 0.3, 52.1), (0, -0.15, -40))  # one box, so there are no seams to trip on
    m = Mesh()
    # the belly it was cut from: a warship's black heat plate, blunt at the front
    m.prism("black", [(-17.5, 14.5), (-18.4, 30), (-18.4, 66.6), (-11, 74), (11, 74), (18.4, 66.6), (18.4, 30), (17.5, 14.5)], 1.2, (0, -0.36, 0), rx(180))
    m.prism("black", [(-12, 14.7), (-14, 60), (-8, 69), (8, 69), (14, 60), (12, 14.7)], 1.6, (0, -1.5, 0), rx(180), color=0.7)
    m.box("rust", (21.8, 0.06, 7.2), (0, -0.335, -70.1), bevel=0.01, color=0.5)
    for i in range(9):
        m.box("lamp_cool", (0.9, 0.16, 0.08), (-8.8 + 2.2 * i, -0.8, -74.0), bevel=0)
    for s in (-1, 1):
        for i in range(3):
            m.lathe("rust", [(0.9, 0), (1.18, 0.6), (1.5, 1.5), (1.42, 1.5), (1.1, 0.6), (0.8, 0.2), (0, 0.2)], (s * (4 + 3.4 * i), -3.0, DZ1 - 8), rx(180), seg=32)
        for z in (-24, -44):
            m.beam("yellow", (s * 14, -1.8, z), (s * 6, -5, FRONT + 3), 0.5)
    m.collide((37, 2.8, 52), (0, -1.8, -40)).collide((22, 1.2, 8), (0, -1, -70))
    # paint
    flat = ry(180) @ rx(-90)
    ring = lambda r, n=48: [(r * math.cos(t), r * math.sin(t)) for t in np.linspace(0, 2 * math.pi, n, endpoint=False)]
    m.prism("paint_white", ring(9), 0.004, (0, 0.007, -42), holes=[ring(8.55)], bottom=False, color=0.7)
    for i in range(20):
        x = -13.5 + 1.35 * i
        m.prism("yellow" if i % 3 else "paint_white", [(x, -20.4), (x + 0.7, -20.4), (x + 1.2, -19.6), (x + 0.5, -19.6)], 0.004, (0, 0.007, 0), bottom=False)
    hand(m, "ODD LOT", 2.6, (0, 0.007, -40.7), flat, seed=5, depth=0.004)
    hand(m, "MIND THE CLAW", 0.55, (5.2, 0.007, -18.0), flat, color=ORANGE, seed=6, depth=0.004)
    hand(m, "FUEL", 0.7, (-12.8, 0.007, -22.3), flat, seed=7, depth=0.004)
    p.own_mesh("deck_belly", m)
    for i in range(26):
        for s in (-1, 1):
            p.put("st_rail_2", (s * (DX - 0.25), 0, DZ1 - 1 - 2 * i), 90)
    for i in range(18):
        p.put("st_rail_2", (-17 + 2 * i, 0, DZ0 + 0.25))
    for i in range(5):
        for s in (-1, 1):
            p.put("st_rail_2", (s * (17 - 2 * i), 0, DZ1 - 0.25))
    for i in range(7):
        for s in (-1, 1):
            p.put("pw_deck_lamp", (s * (DX - 0.45), 0, DZ1 - 2 - 8 * i), solid=False)
    p.put("pw_crane", (15.4, 0, -16.6), -90)
    p.put("pw_fuel_pump", (-16.2, 0, -21.5), 90)
    p.point("term_fuel", "terminal", (-14.6, 0, -21.5), 1.8, yaw=90, label="Fuel")
    p.put("pw_heap_a", (15.7, 0, -24.5), 40)
    p.put("pw_heap_b", (-16.0, 0, -28.5), 10)
    p.put("pw_heap_b", (15.9, 0, -57), 130)
    for x, z, y, c in ((-16.4, -34, 0, "teal"), (-16.3, -35.4, 0, "orange"), (-16.4, -34.7, 1.25, "white"), (16.4, -30, 0, "green"), (-9.5, -15.6, 0, "orange"), (-10.9, -15.5, 0, "teal")):
        p.put(f"pr_crate_{c}", (x, y, z), 8 if y else 0)
    for x, z in ((-15.6, -24.8), (-16.3, -25.2), (12.6, -15.4), (7.8, -15.3)):
        p.put("pr_drum", (x, 0, z), 30, tint=ORANGE if x < 0 else 1.0)
    for x, z in ((-13.6, -19.0), (13.6, -19.0), (4.0, -18.6)):
        p.put("pr_cone", (x, 0, z))
    for s in (-1, 1):
        p.light((s * 7, 10.8, -15.2), "#FFE2BC", 9, 46, spot=52, aim=(-s * 0.1, -0.55, -1), shadow=True, far=260)
        p.light((s * 15, 6.0, -34), "#FFD3A0", 2.5, 18, far=180)
    p.light((0, 2.9, -15.4), "#FFC98A", 1.5, 7, far=80)
    p.volume("pad_1", "pad", (0, 13, -42.5), (28, 26, 45))
    p.volume("approach", "keep_clear", (0, 76, -42.5), (40, 100, 60))
    p.view("deck", (-13.5, 1.75, -40), (3, 4.5, -14), 78)
    p.view("deck_door", (-4.6, 1.75, -24), (1.0, 3.6, -14), 80)


# ---------------------------------------------------------------- inside
def lock(p):
    o, b = DOORS["ostrell"][:2], DOORS["patch"][:2]
    room(p, "ostrell", -2, 2, -13, -9, doors={("z-", 0): o, ("z+", 0): b})
    p.put("pw_collar", (0, 0, -13.49))
    p.put("pw_collar", (0, 0, -8.5))
    leaf(p, "door_lock_outer", "ostrell", (0, 0, -13), 0, 1.6)
    leaf(p, "door_lock_inner", "patch", (0, 0, -9), 180, 1.8)
    m = Mesh()
    hand(m, "OUT", 0.3, (0, 2.62, -12.998), color=ORANGE, seed=3)
    hand(m, "IN", 0.3, (0, 2.72, -9.002), ry(180), seed=3)
    p.own_mesh("lock_paint", m)
    p.light((0, 3.4, -11), "#FF9A78", 1.2, 5, far=40)
    p.probe((0, 2, -11), (4, 4, 4), "#8A7A70", 0.6)


def hall(p):
    room(p, "harrow", -6, 6, -8, 16, rows=2, upper="patch", skip={("z-", 1)}, no_floor={(0, 10), (4, 6)},
         doors={("z-", 0): DOORS["patch"][:2], ("z+", 0): DOORS["harrow"][:2], ("x-", 2): TUNNEL_HOLE, ("x+", 2): TUNNEL_HOLE})
    p.put("pw_harrow_floor_hatch", (4, 0, 6))
    m = Mesh()
    # lookout floor over the lock
    m.slab("steel_dark", -5.99, 5.99, MY - 0.3, MY - 0.03, FRONT + 0.5, MZ, bevel=0, color=0.6)
    g = np.random.default_rng(2)
    for i in range(6):
        for k in range(4):
            d = (MZ - FRONT - 0.5) / 4
            z0 = FRONT + 0.5 + d * k
            m.slab(PAINT, -6 + 2 * i + 0.01, -4 + 2 * i - 0.01, MY - 0.03, MY, z0 + 0.01, z0 + d - 0.01, bevel=0.006, color=paint(["#7A776F", "#5E4638", "#8B9384"][g.integers(3)]))
    m.slab("yellow", -6, 6, MY - 0.36, MY + 0.02, MZ, MZ + 0.12, bevel=0.02)
    p.collide((12, 0.3, MZ - FRONT - 0.5), (0, MY - 0.15, (FRONT + 0.5 + MZ) / 2))
    for x in (-4.3, 5.8):
        m.box("yellow", (0.22, MY - 0.3, 0.22), (x, (MY - 0.3) / 2, MZ - 0.2), bevel=0.02, solid=True)
    # its side walls and roof, past the end of the hall
    for z, k in ((-10, 1.0), (-12.75, 0.375)):
        for s in (-1, 1):
            p.put("pw_patch_wall", (s * 6, 4, z), -90 * s, scale=(k, 1, 1))
        for x in (-4, 0, 4):
            p.put("pw_harrow_ceiling", (x, 8, z), scale=(1, 1, k))
    p.collide((12, 0.2, 5.5), (0, 8.1, -10.75))
    # stair up, along the left wall
    st = stairs(Mesh(), MY, 5.9, 1.15)
    m.merge(st, (-5.2, 0, MZ + 5.9))
    for a, b in ((-4.55, 6.0),):  # rail along the edge, open at the stair head
        for y in (0.55, 1.05):
            m.rod("yellow", (a, MY + y, MZ + 0.05), (b, MY + y, MZ + 0.05), 0.025)
        for i in range(6):
            x = a + (b - a) * i / 5
            m.rod("yellow", (x, MY, MZ + 0.05), (x, MY + 1.05, MZ + 0.05), 0.025)
        p.collide((b - a, 1.1, 0.16), ((a + b) / 2, MY + 0.55, MZ + 0.06))
    # signs
    m.prism(PAINT, [(-3.3, -4.55), (4.6, -4.45), (4.9, -5.55), (-3.0, -5.7)], 0.05, (0, 0, MZ + 0.1), rx(90), color=paint(ORANGE))
    hand(m, "SWAP FLOOR", 0.72, (0.8, 4.72, MZ + 0.15), seed=12)
    sign(m, (0, 2.74, -7.73), ry(0), (2.5, 0.46), "NO QUESTIONS", 0.24, "#5A4632", back=0.27, seed=13)
    for x, s, k in ((-6, "FOOD + BEDS", 1), (6, "PLANT", -1)):
        sign(m, (x + 0.27 * k, 3.35, 2), ry(90 * k), (2.7 if k > 0 else 1.7, 0.56), s, 0.32, "#6F7F5C", back=0.27, seed=14)
    sign(m, (0, 3.45, 15.73), ry(180), (4.2, 0.56), "REPAIRS  HANGARS", 0.32, "#4C5A70", back=0.27, seed=15)
    for i in range(6):  # clamps: the big sign hangs on the lookout rail
        x = -4.55 + 10.55 * i / 5
        if -3.1 < x < 4.6:
            for y in (0.55, 1.05):
                m.box("steel_dark", (0.09, 0.09, 0.07), (x, MY + y, MZ + 0.075), bevel=0.006)
    # hatch rail, open towards the middle of the hall
    for a, b in (((3.3, 5.3), (4.7, 5.3)), ((4.7, 5.3), (4.7, 6.7)), ((4.7, 6.7), (3.3, 6.7))):
        a, b = np.array([a[0], 0, a[1]]), np.array([b[0], 0, b[1]])
        for y in (0.55, 1.05):
            m.rod("yellow", a + [0, y, 0], b + [0, y, 0], 0.022)
        m.rod("yellow", a, a + [0, 1.05, 0], 0.022)
        m.collide(np.abs(b - a) + [0.06, 1.1, 0.06], (a + b) / 2 + [0, 0.55, 0])
    m.rod("yellow", (3.3, 0, 6.7), (3.3, 1.05, 6.7), 0.022)
    p.own_mesh("hall_fit", m)

    p.put("pw_job_board", (0, 0, 7.0), 180)
    p.point("term_jobs", "terminal", (0, 0, 6.0), 1.8, yaw=180, label="Jobs")
    b = Mesh()
    hand(b, "SOLD AS SEEN", 0.2, (0, 1.42, 7.05), seed=16)
    p.own_mesh("board_back", b)
    p.put("pw_stall", (4.0, 0, -3.2), -90)
    p.point("term_shop", "terminal", (2.7, 0, -3.2), 1.8, yaw=-90, label="Shop")
    p.put("pw_shelf", (5.65, 0, -3.0), -90)
    p.put("pw_shelf_c", (5.65, 0, -6.2), -90)
    p.put("pw_stall_b", (-4.2, 0, 7.4), 90)
    p.put("pw_shelf_b", (-5.65, 0, 7.4), 90)
    p.put("pw_shelf", (-5.65, 0, 10.6), 90)
    p.put("pw_heap_b", (-4.6, 0, 14.4), 70, scale=0.75)
    p.put("pr_tool_cart_red", (-5.4, 0, -6.6), 90)
    for x, z, y, c in ((5.1, 9.6, 0, "teal"), (5.1, 11.0, 0, "orange"), (5.15, 10.3, 1.25, "green"), (5.1, 14.9, 0, "white")):
        p.put(f"pr_crate_{c}", (x, y, z), 6 if y else 0)
    for z, y in ((-2, 6.4), (4.5, 6.6), (11, 6.2)):
        k = 1.5 if z > 0 else -0.9
        p.own_mesh(f"lamps_{int(z)}", sv.lamp_string(Mesh(), (-5.93, y + 0.3, z - k), (5.93, y + 0.3, z + k), 0.8, 0.75, int(z) + 9, ((1, 0, 0), (-1, 0, 0))), far=60)
    for i, (y, z) in enumerate(((3.9, -3), (5.6, 3), (5.6, 12))):
        p.light((1.5 if i else 0, y, z), "#FFC98A", (2.4, 5.0, 5.0)[i], (7, 12, 12)[i], shadow=i == 1, far=90)
    p.light((3.6, 2.4, -3.2), "#FFD8AE", 1.2, 5, far=50)
    p.probe((0, 4, 4), (12, 8, 24), "#A08E78", 0.75)
    p.view("hall", (-1.8, 1.75, -6.8), (0.8, 2.3, 8), 84)
    p.view("hall_back", (3.0, 1.75, 14.8), (-1.6, 3.3, -5), 84)


def lookout(p):
    p.put("pw_console", (0, MY, -12.7))
    p.point("term_deck", "terminal", (0, MY, -11.7), 1.8, label="Deck control")
    p.point("seat_lookout", "seat", (2.6, MY, -11.4), 1.4)
    p.put("pw_seat", (2.6, MY, -11.4))
    p.put("pr_locker", (5.73, MY, -9), -90, tint=ORANGE)
    p.put("pw_shelf_c", (-5.6, MY, -10.5), 90)
    for x in (-3.0, 3.0):  # two bulkhead lamps over the seats and the desk
        g = Mesh()
        g.box("steel_dark", (0.5, 0.05, 0.22), (x, 7.965, -10.6), bevel=0.01)
        g.box("lamp_warm", (0.44, 0.03, 0.16), (x, 7.93, -10.6), bevel=0.01, color=0.7)
        p.own_mesh("lookout_lamp_%d" % (x > 0), g, far=60)
        p.light((x, MY + 3.2, -10.6), "#FFD2A0", 3.2, 8, shadow=x > 0, far=70)
    p.view("lookout", (-2.6, MY + 1.75, -8.0), (1.2, MY + 0.9, -14), 82)


def hold(p):
    y = HOLD
    room(p, "patch", -6, 6, 4, 12, y=y, no_ceiling={(0, 10), (4, 6)})
    m = Mesh()
    top = -0.04
    for a, b, c, d in ((-2.2, 2.2, 7.9, 8.0), (-2.2, 2.2, 12.0, 12.1), (-2.1, -2.0, 8, 12), (2.0, 2.1, 8, 12),  # lift shaft
                       (3.2, 4.8, 5.2, 5.3), (3.2, 4.8, 6.7, 6.8), (3.2, 3.3, 5.3, 6.7), (4.7, 4.8, 5.3, 6.7)):  # ladder shaft
        m.slab("steel_dark", a, b, y + 3.985, top, c, d, bevel=0, solid=True)
    for a, b, c, d in ((2, 3.2, 4, 8), (4.8, 6, 4, 8), (3.2, 4.8, 4, 5.2), (3.2, 4.8, 6.8, 8)):
        m.slab("steel_dark", a, b, y + 4.02, y + 4.12, c, d, bevel=0, solid=True)
    m.merge(pw.ladder(Mesh(), 7.0, (4.3, 7)), (4.5, y, 6), ry(-90))
    # outside of the box, where it shows under the hull
    for i in range(6):
        for k in range(4):
            m.slab(PAINT, -6.3 + 2.1 * i + 0.02, -4.2 + 2.1 * i - 0.02, y - 0.5, y - 0.3, 3.7 + 2.15 * k + 0.02, 5.85 + 2.15 * k - 0.02, bevel=0.02,
                   color=paint(["#5E4638", "#A6A29A", "#6F7F5C"][(i * 2 + k) % 3], 0.8))
    m.collide((12.6, 0.3, 8.6), (0, y - 0.4, 8))
    hand(m, "NOT OURS", 0.6, (-3, y + 2.4, 4.012), seed=20)
    p.own_mesh("hold_fit", m)
    p.point("ladder_hold", "ladder", (4, y, 6), 1.6, yaw=-90, label="Climb")
    p.points[-1].update(origin=np.array([4.0, y, 6.0]), travel=(0, -y, 0))
    q = Mesh()
    q.box("steel_dark", (3.9, 0.08, 3.9), (0, -0.02, 0), bevel=0.01, solid=True)
    q.box("grating", (3.7, 0.01, 3.7), (0, 0.026, 0), bevel=0)
    for s in (-1, 1):
        q.box("yellow", (0.12, 0.02, 3.9), (s * 1.88, 0.025, 0), bevel=0)
        q.box("yellow", (3.9, 0.02, 0.12), (0, 0.025, s * 1.88), bevel=0)
    for s in (-1, 1):  # rails that ride with it, or it is a fall into the hold from half way
        pl.rail(q, (s * 1.86, 0.02, -1.88), (s * 1.86, 0.02, 1.88))
    p.moving("lift_hold", "lift", q, (0, y, 10), (0, -y, 0), 7.0, radius=3.0, use_at=(-2.6, 0, 12.6))
    lifts.stops(p, "lift_hold", "Hold", "Hall")
    lifts.panel(p, "lift_hold", q, (-1.79, 1.02, 0), 90)
    lifts.call(p, "lift_hold", 0, (-2.6, y, 7.5), 180)
    lifts.call(p, "lift_hold", 1, (-2.5, 0, 12.5), 0)
    lifts.screen(p, "hold_screen", (-2.05, 8.02), (2.05, 8.02), y + 2.2, y + 3.95)
    # down here: rails, and a gate that rises in its posts when the lift stands behind it
    g = Mesh()
    for s in (-1, 1):
        pl.rail(g, (s * 2.09, y, 8.0), (s * 2.09, y, 11.9))
        g.box("steel_dark", (0.1, 3.2, 0.14), (s * 2.12, y + 1.6, 7.86), bevel=0.006)
        g.box("yellow", (0.16, 0.02, 0.24), (s * 2.12, y + 0.01, 7.86), bevel=0)
        g.collide((0.1, 3.2, 0.14), (s * 2.12, y + 1.6, 7.86))
    p.own_mesh("hold_rail", g)
    k = Mesh()
    for h in (0.12, 0.6, 1.05):
        k.rod("orange", (-2.06, h, 0), (2.06, h, 0), 0.03, seg=12)
    for x in (-2.0, -1, 0, 1, 2.0):
        k.rod("orange", (x, 0.1, 0), (x, 1.05, 0), 0.02, seg=10)
    k.collide((4.1, 1.1, 0.08), (0, 0.55, 0))
    p.moving("door_lift_hold_low", "door", k, (0, y, 7.86), (0, 2.05, 0), 1.5, use_at=(0, y, 7.0))
    # hall side: rail on three sides, gate on the fourth
    r = Mesh()
    for a, b in (((-2.05, 7.9), (2.05, 7.9)), ((-2.05, 7.9), (-2.05, 12.1)), ((2.05, 7.9), (2.05, 12.1))):
        a, b = np.array([a[0], 0, a[1]]), np.array([b[0], 0, b[1]])
        for h in (0.35, 0.7, 1.05):
            r.rod("yellow", a + [0, h, 0], b + [0, h, 0], 0.022)
        for t in (0, 0.5, 1):
            r.rod("yellow", a + (b - a) * t, a + (b - a) * t + [0, 1.05, 0], 0.028)
        r.collide(np.abs(b - a) + [0.08, 1.1, 0.08], (a + b) / 2 + [0, 0.55, 0])
    p.own_mesh("lift_rail", r)
    k = Mesh()
    for h in (0.15, 0.6, 1.05):
        k.rod("orange", (-2, h, 0), (2, h, 0), 0.03)
    for x in (-2, -1, 0, 1, 2):
        k.rod("orange", (x, 0.1, 0), (x, 1.05, 0), 0.02)
    k.collide((4.1, 1.1, 0.08), (0, 0.55, 0))
    p.moving("door_lift_gate", "door", k, (0, 0, 12.2), (3.9, 0, 0), 1.5, use_at=(0, 0, 13))
    for x, z, h, c in ((-5.2, 4.8, 0, "teal"), (-5.2, 6.2, 0, "green"), (-5.2, 5.5, 1.25, "orange"), (-3.8, 4.8, 0, "white"), (-5.2, 11.2, 0, "orange"), (-3.9, 11.2, 0, "teal")):
        p.put(f"pr_crate_{c}", (x, y + h, z), 5 if h else 0)
    p.put("pw_shelf_c", (5.6, y, 10), -90)
    p.volume("drop_hold", "job", (-3.4, y + 0.9, 8), (2.4, 1.8, 2.4))
    p.light((-3, y + 3.4, 8), "#FFC98A", 2.0, 8, far=50)
    p.light((4, y + 3.2, 9), "#FF9A60", 1.0, 6, far=50)
    p.probe((0, y + 2, 8), (12, 4, 8), "#8E7C6A", 0.6)
    p.view("hold", (-1.2, y + 1.7, 11.4), (2.6, y + 1.5, 4.5), 84)


def repair(p):
    room(p, "volt", -6, 6, 17, 33, rows=2, ceiling="harrow",
         doors={("z-", 0): DOORS["harrow"][:2], ("z+", 0): DOORS["harrow"][:2], ("x-", 19): TUNNEL_HOLE, ("x+", 19): TUNNEL_HOLE})
    p.put("pw_collar", (0, 0, 16.5))
    p.put("pw_collar", (0, 0, 33.5))
    leaf(p, "door_repair", "harrow", (0, 0, 16), 180, 2.4, up=True)
    p.put("pw_engine_stand", (-1.2, 0, 26.5), 24)
    p.put("pw_engine_stand", (3.6, 0, 30.6), 200, tint="#C9C0B0")
    p.put("pr_workbench", (-5.4, 0, 24), 90)
    p.put("pr_workbench", (-5.4, 0, 27), 90, tint="#D8C8B0")
    p.point("term_repair", "terminal", (-4.4, 0, 24), 1.8, yaw=90, label="Repairs")
    for x, z, c in ((-3.6, 29.6, "yellow"), (1.8, 23.2, "red"), (5.3, 23.6, "teal")):
        p.put(f"pr_tool_cart_{c}", (x, 0, z), -90 if x > 5 else 20)  # drawers to the room, not the wall
    p.put("pw_shelf", (5.6, 0, 26.4), -90)
    p.put("pw_shelf_b", (-3.0, 0, 32.6), 180)
    p.put("pr_drum", (-5.4, 0, 32.2), tint=ORANGE)
    p.put("pr_drum", (-4.7, 0, 32.4))
    p.put("st_girder_12", (0, 7.2, 25))
    m = Mesh()
    # chain hoist running on the girder's bottom flanges
    m.box("steel_dark", (0.5, 0.05, 0.7), (-1.0, 5.9, 25), bevel=0.01)
    for s in (-1, 1):
        m.box("steel_dark", (0.42, 0.24, 0.02), (-1.0, 6.0, 25 + s * 0.34), bevel=0.004)
        for x in (-1.13, -0.87):
            m.cyl("steel_satin", 0.05, 0.05, (x, 6.06, 25 + s * 0.29), rx(90 * s), seg=18)
    m.box("steel_dark", (0.1, 0.12, 0.1), (-1.0, 5.84, 25), bevel=0.008)
    m.box("yellow", (0.34, 0.34, 0.3), (-1.0, 5.64, 25), bevel=0.04)
    m.lathe("yellow", [(0, 0), (0.12, 0), (0.15, 0.03), (0.15, 0.24), (0.1, 0.28), (0, 0.28)], (-0.83, 5.64, 25), rz(-90), seg=26)
    m.lathe("steel_dark", [(0, 0), (0.1, 0), (0.13, 0.03), (0.13, 0.14), (0, 0.16)], (-1.17, 5.64, 25), rz(90), seg=26)
    for i in range(33):  # links
        q = ry(90 * (i % 2))
        t = np.linspace(0, 2 * math.pi, 9)
        m.tube("steel_satin", np.column_stack([0.021 * np.cos(t), 0.044 * np.sin(t), 0 * t]) @ q.T + [-1.0, 5.45 - 0.068 * i, 25], 0.007, seg=5, caps=False)
    m.lathe("yellow", [(0, 0.2), (0.05, 0.19), (0.075, 0.12), (0.075, 0.04), (0.04, 0), (0, 0)], (-1.0, 3.06, 25), seg=22, crease=60)
    hook = [(0, 0.08), (0, 0.0), (0.05, -0.05), (0.075, -0.12), (0.04, -0.19), (-0.03, -0.2), (-0.08, -0.15), (-0.085, -0.1)]
    m.tube("steel_satin", sv.smooth_path([(-1 + x, 3.0 + y, 25) for x, y in hook], 4), 0.02, 10)
    m.tube("rubber", sv.smooth_path([(-1.1, 5.5, 25.12), (-1.12, 4.6, 25.2), (-1.1, 3.2, 25.22), (-1.1, 1.85, 25.22)], 5), 0.008, 6)
    m.box("yellow", (0.07, 0.2, 0.05), (-1.1, 1.75, 25.22), bevel=0.012)
    for y, c in ((1.8, "#2F6A3C"), (1.75, "#1D1D1E"), (1.7, "#B03A22")):
        m.cyl("plastic", 0.013, 0.01, (-1.1, y, 25.245), rx(90), seg=14, color=c)
    sign(m, (0, 5.25, 32.8), ry(180) @ rz(2), (4.6, 0.9), "IF IT FITS IT FITS", 0.4, CREAM, "#9A4A38", back=0.24, seed=22)
    sign(m, (0, 3.42, 32.74), ry(180) @ rz(-1.5), (2.6, 0.6), "HANGARS", 0.36, "#6F7F5C", back=0.26, seed=41)
    p.own_mesh("repair_fit", m)
    p.light((-1.5, 5.6, 24.5), "#EAF0FF", 9.0, 15, shadow=True, far=90)
    p.light((2.5, 5.0, 30), "#FFC98A", 5.0, 11, far=70)
    p.light((0, 3.5, 19), "#FFD8AE", 1.2, 6, far=60)
    p.probe((0, 4, 25), (12, 8, 16), "#A4A8AE", 1.5)
    p.view("repair", (4.2, 1.75, 18.6), (-1.8, 2.0, 28), 82)


def left(p):
    x0, x1 = -SX - 4, -SX + 4
    dray, cal, volt = (DOORS[k][:2] for k in ("dray", "calloway", "volt"))
    room(p, "dray", x0, x1, -4, 8, doors={("x+", 2): dray, ("z+", x0 + 2): cal})
    room(p, "calloway", x0, x1, 9, 21, doors={("z-", x0 + 2): cal, ("x+", 19): volt})
    p.put("pw_collar", (x0 + 2, 0, 8.5))
    leaf(p, "door_canteen", "dray", (x1, 0, 2), -90, 1.0)
    leaf(p, "door_bunks", "calloway", (x0 + 2, 0, 9), 0, 1.1)
    leaf(p, "door_bunks_back", "volt", (x1, 0, 19), -90, 0.8)
    # canteen
    p.put("pw_galley", (x0 + 3.0, 0, -3.65))
    p.put("pw_table", (-29.6, 0, 1.0))
    p.put("pw_table", (-26.4, 0, 5.6), 30)
    p.put("pr_bench", (x0 + 0.35, 0, 1.4), 90)
    p.put("pw_shelf_food", (x0 + 0.4, 0, 5.4), 90)
    p.put("pr_locker", (-24.28, 0, -1.6), -90, tint="#D8C8A8")
    p.put("pr_drum", (-24.5, 0, -3.3), tint=ORANGE)
    p.put("pr_crate_teal", (-31.2, 0, -3.2))
    for i, (x, z) in enumerate(((-30.4, 1.8), (-28.8, 0.2), (-26.1, 4.5))):
        p.point(f"seat_canteen_{i + 1}", "seat", (x, 0, z), 1.3)
    p.own_mesh("lamps_left", sv.lamp_string(Mesh(), (-31.93, 3.45, 3.6), (-24.07, 3.45, 0.2), 0.35, 0.6, 4, ((1, 0, 0), (-1, 0, 0))), far=40)
    m = Mesh()
    sign(m, (-26.2, 2.95, -3.88), ry(0), (2.4, 0.7), "STEW", 0.5, "#1F4A38", back=0.12, seed=30)
    # bunk room rug and curtains
    m.box("cloth", (3.2, 0.012, 7.4), (-28, 0.006, 15.4), bevel=0, color="#5E2E28")
    m.box("cloth", (2.7, 0.012, 6.9), (-28, 0.014, 15.4), bevel=0, color="#3A3F4E")
    p.own_mesh("left_fit", m)
    # bunks: beds off a scrap ferry in a liner's cabin
    n = 0
    for x, z, yaw in ((x0 + 0.55, 12.4, 90), (x0 + 0.55, 15.0, 90), (x0 + 0.55, 17.6, 90), (x1 - 0.55, 11.6, -90), (x1 - 0.55, 14.2, -90)):
        n += 1
        p.put("pw_bunk_b" if n % 2 == 0 else "pw_bunk", (x, 0, z), yaw)
        s = 1 if yaw > 0 else -1
        p.point(f"bed_{n}", "bed", (x + s * 0.9, 0, z), 1.5, yaw=yaw, label="Sleep")
    p.put("pr_locker", (-26.4, 0, 20.7), 180)
    p.put("pr_locker", (-27.8, 0, 20.7), 180, tint="#D8B090")
    p.spawn("bunks", (-28, 0, 13), 0)
    p.light((-28, 3.2, 0), "#FFF1DE", 2.2, 8, shadow=True, far=50)
    p.light((-28, 3.2, 5.6), "#FFE2BC", 1.4, 6, far=50)
    for z in (12, 17.5):
        p.light((-28, 3.0, z), "#FFBE7A", 1.4, 6.5, far=50)
    p.probe((-28, 2, 2), (8, 4, 12), "#B5AFA6", 0.7)
    p.probe((-28, 2, 15), (8, 4, 12), "#A88C70", 0.6)
    p.view("canteen", (-24.6, 1.7, 7.3), (-30, 1.2, -2.5), 84)
    p.view("bunks", (-24.9, 1.7, 20.0), (-30, 1.2, 11.5), 84)


def right(p):
    x0, x1 = SX - 4, SX + 4
    reef, ost, patch = (DOORS[k][:2] for k in ("reef", "ostrell", "patch"))
    room(p, "reef", x0, x1, -4, 8, doors={("x-", 2): reef, ("z+", x1 - 2): ost})
    room(p, "ostrell", x0, x1, 9, 21, doors={("z-", x1 - 2): ost, ("x-", 19): patch})
    p.put("pw_collar", (x1 - 2, 0, 8.5))
    leaf(p, "door_plant", "reef", (x0, 0, 2), 90, 1.6, up=True)
    leaf(p, "door_strongroom", "ostrell", (x1 - 2, 0, 9), 0, 2.2, up=True)
    leaf(p, "door_strongroom_back", "patch", (x0, 0, 19), 90, 1.8, up=True)
    p.put("pw_reactor", (28.4, 0, -0.6))
    p.put("pw_fuel_pump", (30.9, 0, 4.6), -90)
    p.put("pr_terminal_station_power", (25.2, 0, -3.3), 0)
    p.point("term_power", "terminal", (25.2, 0, -2.4), 1.6, label="Station power")
    m = Mesh()
    for i, c in enumerate(("red", "yellow", "steel")):
        x, y = 28.18 + 0.22 * i, 3.35
        m.tube(c, sv.smooth_path([(x, 2.75, -0.6), (x, y - 0.2, -0.6), (x, y - 0.03, -0.5), (x, y, -0.3), (x, y, 1.0), (x, y, 8.02)], 4), 0.05, seg=14)
        sv.collar(m, (x, y, 7.92), rx(-90), 0.05)
        for z in (2.0, 5.0):  # hangers
            m.rod("steel_dark", (x, y + 0.05, z), (x, 3.98, z), 0.008, seg=8)
            m.lathe("steel_dark", [(0.05, -0.02), (0.058, -0.02), (0.058, 0.02), (0.05, 0.02)], (x, y, z), rx(90), seg=18)
    p.own_mesh("right_fit", m)
    for z in (12.2, 15.6):
        p.put("pw_cage", (31.0, 0, z), -90)
    p.put("pw_cage", (25.0, 0, 12.6), 90)
    p.put("pw_shelf_c", (27.4, 0, 20.6), 180)
    p.put("pr_crate_white", (30.8, 0, 19.9))
    p.put("pr_crate_green", (29.4, 0, 20.1), 12)
    p.point("term_vault", "terminal", (26.4, 0, 12.6), 1.6, yaw=-90, label="Odd parts")
    p.light((28.4, 1.6, 1.0), "#FFA640", 2.6, 7, shadow=True, far=50)
    p.light((28, 3.4, 5), "#DCE8FF", 1.3, 7, far=50)
    p.light((28, 3.5, 12.5), "#E9EEF5", 1.8, 7, far=50)
    p.light((28, 3.5, 18.5), "#FF6A50", 1.2, 6, far=50)
    p.probe((28, 2, 2), (8, 4, 12), "#A3957F", 0.65)
    p.probe((28, 2, 15), (8, 4, 12), "#7E867C", 0.6)
    p.view("plant", (25.0, 1.7, 6.9), (29, 1.4, -2), 84)
    p.view("strongroom", (28.0, 1.7, 19.6), (28.4, 1.4, 10), 84)


# ---------------------------------------------------------------- the ship hall and the hangars astern
def back_hull(p):
    """A fourth old hull welded on behind the middle one, closed by a flat plate."""
    m = Mesh()
    pw.hull(m, AR, 34, BZ1 + 1.0, 409, at=(AX, AY), windows=0.16)
    for z, mat in ((34.0, "yellow"), (BZ1 + 0.8, "rust")):
        m.lathe(mat, [(AR + 0.15, -0.35), (AR + 0.55, -0.35), (AR + 0.55, 0.35), (AR + 0.15, 0.35)], (0, AY, z), rx(90), seg=40)
    end = BZ1 + 0.6
    circle = [(AR + 0.3) * np.array([math.cos(t), math.sin(t)]) + [0, -AY] for t in np.linspace(0, 2 * math.pi, 40, endpoint=False)]
    m.prism("steel_dark", circle, 0.4, (0, 0, end), rx(90))
    g = np.random.default_rng(53)
    for i in range(-6, 6):
        for j in range(-6, 6):
            x0, y0, c = i * 1.5, AY + j * 1.5, 1.5
            if max(math.hypot(x, y - AY) for x in (x0, x0 + c) for y in (y0, y0 + c)) > AR + 0.25:
                continue
            t = 0.05 + 0.09 * g.random()
            m.slab(PAINT, x0 + 0.02, x0 + c - 0.02, y0 + 0.02, y0 + c - 0.02, end + 0.4, end + 0.4 + t, bevel=0.012,
                   color=pw.pick(g, (i + 6) // 4 + (j + 6) // 3))
    for w, y0, y1 in ((9.0, -4.6, 10.6), (13.0, -2.9, 8.9), (16.4, -0.6, 6.6)):
        m.collide((w, y1 - y0, 0.4), (0, (y0 + y1) / 2, end + 0.2))
    p.own_mesh("hull_back", m)


def ship_hall(p):
    room(p, "patch", -BX, BX, BZ0, BZ1, ceiling="harrow", skip={("z-", 0)})
    # the door wall is one 8 m piece with the way in at its middle, and a plain one each side
    p.own_mesh("ship_hall_door_wall", Mesh().merge(pw.donor_wall(Mesh(), "patch", w=8.0, door=DOORS["harrow"][:2]), (0, 0, BZ0), ry(0)))
    for x in (-6.0, 6.0):
        p.put("pw_patch_wall", (x, 0, BZ0), 0)
    front = BZ1 - array.FRONT - array.REAR - 0.1
    array.lifts(p, (0, 0, front), 180, n=5)
    for n in range(6):
        array.desk(p, n + 1, (-BX + 0.06, 0, 36.0 + 1.68 * n), 90)
    array.arrive(p, [(2.4 + 1.3 * (n % 4), 0, 37.4 + 1.4 * (n // 4), 90) for n in range(12)])
    m = Mesh()
    # frames welded up the walls and over the roof, between the desks and clear of the lamps
    for z in (BZ0 + 0.3, 42.0, front - 0.25):
        for s in (-1, 1):
            if s > 0 or z != 42.0:
                m.box("yellow", (0.16, 3.78, 0.18), (s * (BX - 0.1), 1.89, z), bevel=0.02)
                m.beam("rust", (s * (BX - 0.1), 3.1, z), (s * (BX - 0.9), 3.86, z), 0.1)
        m.box("yellow", (2 * BX - 0.1, 0.18, 0.18), (0, 3.9, z), bevel=0.02)
    for s in (-1, 1):  # the slot each side of the bank is plated over
        m.box(PAINT, (0.5, array.TALL, 0.08), (s * (BX - 0.25), array.TALL / 2, front + 0.04), bevel=0.02, color=paint(SAGE))
        m.collide((0.5, array.TALL, 0.1), (s * (BX - 0.25), array.TALL / 2, front + 0.04))
    # the board over the lifts, hung from the roof
    sign(m, (0, 3.4, front - 0.22), ry(180) @ rz(1), (5.2, 0.62), "YOUR SHIP, THIS WAY", 0.32, "#4C5A70", back=0.02, seed=42)
    for x in (-2.3, 2.3):
        m.rod("steel_dark", (x, 3.68, front - 0.2), (x, 4.0, front - 0.2), 0.02, seg=10)
    # over the lifts' roof: what feeds them
    for i, (mat, r) in enumerate((("rust", 0.13), ("steel", 0.09), ("orange_panel", 0.11))):
        z = front + 0.5 + 0.55 * i
        m.rod(mat, (-7.9, 3.25 + 0.12 * i, z), (7.9, 3.25 + 0.12 * i, z), r, seg=14)
        for x in (-4.5, -1.5, 1.5, 4.5):
            m.box("steel_dark", (0.08, 0.3 + 0.12 * i, 0.08), (x, 3.1 + 0.06 * i, z), bevel=0)
    # paint on the floor: stand here, and the way to the lifts
    for i in range(21):
        x = -7.4 + 0.7 * i
        m.prism("yellow" if i % 4 else "paint_white", [(x, front - 0.5), (x + 0.4, front - 0.5), (x + 0.65, front - 0.2), (x + 0.25, front - 0.2)],
                0.004, (0, 0.007, 0), bottom=False)
    flat = ry(180) @ rx(-90)
    hand(m, "LIFTS", 0.7, (-0.4, 0.007, front - 1.4), flat, seed=43, depth=0.004)
    for z in (36.6, 38.4, 40.2):  # chevrons from the door
        for s in (-1, 1):
            m.beam("yellow", (0, 0.004, z + 0.5), (s * 0.6, 0.004, z), 0.14, 0.006)
    # the right wall: where to wait
    sign(m, (BX - 0.08, 2.65, 38.8), ry(-90) @ rz(-2), (3.4, 0.7), "WAIT YOUR TURN", 0.34, ORANGE, back=0.07, seed=44)
    sign(m, (-BX + 2.8, 2.9, BZ0 + 0.08), ry(0) @ rz(2), (3.0, 0.62), "CALL, THEN RIDE", 0.28, "#6F7F5C", back=0.07, seed=45)
    p.own_mesh("ship_hall_fit", m)
    for z in (38.0, 40.6):
        p.put("pr_bench", (BX - 0.35, 0, z), -90)
    for x, z, y, c in ((7.25, 42.2, 0, "teal"), (7.2, 43.5, 0, "orange"), (7.25, 42.8, 1.25, "white")):
        p.put(f"pr_crate_{c}", (x, y, z), 5 if y else 0)
    p.put("pr_drum", (7.4, 0, 35.0), tint=ORANGE)
    p.put("pr_drum", (6.7, 0, 34.7))
    p.put("pr_locker", (-4.6, 0, BZ0 + 0.35), 0, tint=ORANGE)
    p.put("pr_locker", (-5.8, 0, BZ0 + 0.35), 0, tint="#D8C8A8")
    p.put("pw_shelf_b", (4.6, 0, BZ0 + 0.45), 0)
    p.own_mesh("lamps_ship_hall", sv.lamp_string(Mesh(), (-BX + 0.07, 3.75, 44.6), (BX - 0.07, 3.75, 43.0), 0.4, 0.75, 46, ((1, 0, 0), (-1, 0, 0))), far=50)
    for x in (-4.0, 4.0):
        p.light((x, 3.3, 38.0), "#FFD2A0", 3.0, 9, shadow=x < 0, far=70)
        p.light((x, 3.2, front - 1.6), "#FFE2BC", 2.6, 8, far=70)
    p.light((0, 3.2, 42.0), "#FFC98A", 1.6, 9, far=70)
    p.probe((0, 2, 42), (16, 4, 16), "#A8977E", 0.9)
    p.view("lifts", (-3.0, 1.65, 36.0), (1.5, 1.3, front), 84)


def hangars(p):
    """The stack astern, the old drum that joins it to the back hull, and the booms that hold it there."""
    array.stack(p, STACK, 180)
    end, far = BZ1 + 1.0, STACK[2] - array.BACK + 0.6
    m = Mesh()
    pw.hull(m, 3.8, end, far, 517, seg=16, at=(0, AY), windows=0.2)
    for z in (end + 0.3, (end + far) / 2, far - 0.3):
        m.lathe("yellow", [(3.85, -0.25), (4.35, -0.25), (4.35, 0.25), (3.85, 0.25)], (0, AY, z), rx(90), seg=32)
    for s in (-1, 1):
        for x, y, mat, r in ((4.5, -0.6, "rust", 0.3), (4.3, 0.4, "steel", 0.2), (4.9, -1.4, "orange_panel", 0.22)):
            m.rod(mat, (s * x, AY + y, end - 0.3), (s * x, AY + y, far + 0.3), r, seg=12)
    # booms made of the spare spokes, from the back hull out to the frame's posts, low and high
    for k, (a, b) in enumerate((((6.8, AY, end - 0.4), (32, AY, far)), ((-6.8, AY, end - 0.4), (-32, AY, far)),
                                ((5.0, 11.0, 47.0), (32, STACK[1] + 32, far)), ((-5.0, 11.0, 47.0), (-32, STACK[1] + 32, far)))):
        a, b = np.array(a, float), np.array(b, float)
        f = (b - a) / np.linalg.norm(b - a)
        side = np.cross((0, 1, 0), f)
        side /= np.linalg.norm(side)
        boom = pw.lattice(Mesh(), 0.9, float(np.linalg.norm(b - a)), mat="steel_dark" if k == 1 else "yellow", chord=0.28, web=0.14, bays=8, seed=60 + k, solid=False)
        turn = np.column_stack([side, np.cross(f, side), f])
        m.merge(boom, (a + b) / 2, turn)
        m.collide((2.1, 2.1, float(np.linalg.norm(b - a))), (a + b) / 2, turn)
        m.box("rust", (2.8, 2.8, 0.3), a, turn, bevel=0.05)  # pads it is welded to
        m.box("rust", (2.8, 2.8, 0.3), b, turn, bevel=0.05)
    p.own_mesh("stack_joint", m)
    for x in (-5.0, 5.0):
        p.light((x, 7.0, (end + far) / 2), "#FFD3A0", 2.0, 14, far=200)
    p.view("stack", (-250, 110, -70), (0, 20, 110), 62)
    p.view("joint", (-42, 24, 40), (0, 5, 60), 66)


def build():
    p = Place("odd_lot", [KIT, pw.GOODS, STATION, SCREENS, array.KIT, concourse.KIT])
    p.spawn("deck", (0, 0, -18), 180)
    p.spawn("hall", (0, 0, -5), 180)
    for f in (hulls, bulkhead, wheel, clutter, deck, lock, hall, lookout, hold, repair, left, right, back_hull, ship_hall, hangars):
        f(p)
    for s in (-1, 1):
        for z in TUNNELS:
            p.light((s * 15, 2.3, z), "#FFC98A", 2.2, 8, far=60)
        p.probe((s * 15, 1.4, 10.5), (16.5, 3, 21), "#A08E78", 0.7)
    down = (0, -9.81, 0)
    p.volume("gravity_deck", "gravity", (0, 4, -40), (36, 9, 52), down)
    p.volume("gravity_middle", "gravity", (0, 1, 9.6), (12.8, 15, 47.2), down)
    p.volume("gravity_sides", "gravity", (0, 2, 8.5), (65, 5, 26), down)
    p.volume("interior_middle", "interior", (0, 1, 10), (12.8, 15, 46.4))
    p.volume("gravity_ship_hall", "gravity", (0, 2, 41.6), (2 * BX, 4.8, 17.2), down)
    p.volume("interior_ship_hall", "interior", (0, 2, 41.6), (2 * BX, 4.4, 17.2))
    p.volume("interior_left", "interior", (-19.2, 2, 8.5), (26, 4.8, 26))
    p.volume("interior_right", "interior", (19.2, 2, 8.5), (26, 4.8, 26))
    p.volume("hull_nofly", "nofly", (0, 3, 21), (142, 142, 66))
    p.view("outside", (-62, 40, -128), (3, 1, 0), 62)
    p.view("outside_low", (-40, 9, -70), (4, 4, 0), 70)
    p.view("outside_back", (76, 40, 56), (0, 0, 10), 70)
    p.view("tunnel", (-7.6, 1.7, 2.5), (-22, 1.4, 1.8), 78)
    return p
