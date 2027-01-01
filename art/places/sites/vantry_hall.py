"""Vantry's ship hall: where people meet, call one of their ships, and take a lift to the bay it stands in.

It is drawn in Vantry's own frame (see vantry.py), so that it stands at the same origin: +Z north, +X the canyon wall. It is a
vaulted hall along X on the shelf behind the port, south of the street, with its open front to the walkway between pads 1 and 3.
Lifts are along the north side, ship desks along the south. What the code looks for is listed in docs/HANGARS.md.
"""
import math

import numpy as np

from ..kit.mesh import I3, Mesh, catenary, rx, ry, rz
from ..kit.place import Place
from ..kits import concourse as cc
from ..kits import vantry as V
from ..kits.canyon import KIT as CANYON
from ..kits.station import KIT as STATION
from ..vantry import bays
from ..vantry.port import WALK, hall_way

X0, X1, ZC, HALF = 37.0, 77.0, -55.0, 12.0     # the hall's inside
ZN, ZS = ZC + HALF, ZC - HALF                  # lifts' wall, desks' wall
SPRING, RISE = 5.2, 4.8                        # where the vault starts, and how much higher its middle is
BAY, BAYS = 5.0, 8
GROUND = -3.0
DOOR_W, DOOR_H = 7.0, 5.6                      # the open arch to the port
LIFTS = (1, 2, 3, 4, 5, 6)                     # bays with a lift
DESKS = (0, 1, 2, 3, 4, 5, 6, 7)               # bays with a ship desk
IN = ry(180)                                   # +Z turned to face into the hall from the lifts' wall
UP = np.array([[0, 1, 0], [0, 0, 1], [1, 0, 0]], float)  # an outline of (z, y) pushed along x
mid = lambda i: X0 + BAY * (i + 0.5)
WALL, DADO = "plaster_ochre", "timber_dark"


def vault(t, grow=0.0):
    """A point (z, y) of the ceiling: t from 0 on the south side to 1 on the north. `grow` moves it out."""
    a = math.pi * t
    return ZC - (HALF + grow) * math.cos(a), SPRING + (RISE + grow) * math.sin(a)


def arch(w, h, n=24):
    """Outline (z, y) of a round-headed opening w wide and h high."""
    r = w / 2
    return [(ZC - r, 0.002)] + [(ZC - r * math.cos(a), h - r + r * math.sin(a)) for a in np.linspace(0, math.pi, n)] + [(ZC + r, 0.002)]


def shell(p):
    # the floor, on a mass of concrete that goes down to the shelf
    m = Mesh()
    m.slab("concrete", X0 - 0.5, X1 + 0.5, GROUND - 2, -0.04, ZS - 0.5, ZN + 3.2, bevel=0, color=0.75, skip="-y")
    m.slab("terrazzo", X0 - 0.5, X1 + 0.5, -0.04, 0, ZS, ZN, bevel=0, skip="-y")
    for i in range(1, BAYS):
        m.box("steel_dark", (0.05, 0.004, 2 * HALF - 3.2), (X0 + BAY * i, 0.002, ZC), bevel=0)
    for s in (-1, 1):  # a dark border that parts the walk from the places to wait
        m.box("flagstone", (X1 - X0, 0.006, 0.5), ((X0 + X1) / 2, 0.003, ZC + s * 4.6), bevel=0, color=0.6)
    p.own_mesh("hall_floor", m, indoors=True)
    for i in range(4):  # short enough for what measures a floor from the middle of its box
        p.collide((11, 1.0, 2 * HALF + 4), (X0 - 0.5 + 10.25 * (i + 0.5), -0.5, ZC + 1))

    # the vault: plaster inside, rust-red sheet outside, glass along its crown
    m = Mesh()
    lo, hi = 0.43, 0.57
    for i in range(BAYS):
        a, b = X0 + BAY * i, X0 + BAY * (i + 1)
        for t0, t1 in ((0, lo), (hi, 1)):
            f = lambda u, v, t0=t0, t1=t1: (a + (b - a) * u, *vault(t0 + (t1 - t0) * v)[::-1])
            m.sheet("plaster_white", f, 1, 14, both=False)
            g = lambda u, v, t0=t0, t1=t1: (b + (a - b) * u, *vault(t0 + (t1 - t0) * v, 0.35)[::-1])
            m.sheet("plate_rust", g, 1, 14, both=False)
        f = lambda u, v: (a + (b - a) * u, *vault(lo + (hi - lo) * v, 0.18)[::-1])
        m.sheet("glass_hall", f, 1, 4, both=True)
        for k in range(1, 4):
            x = a + BAY * k / 4
            for u in range(4):
                q0, q1 = vault(lo + (hi - lo) * u / 4, 0.18), vault(lo + (hi - lo) * (u + 1) / 4, 0.18)
                m.beam("steel_dark", (x, q0[1], q0[0]), (x, q1[1], q1[0]), 0.05)
        for t in (lo, hi):  # the kerb of the skylight, which closes the thickness of the roof
            z, y = vault(t, 0.17)
            m.beam("steel_dark", (a, y, z), (b, y, z), 0.14, 0.46)
        for t in (0.2, 0.34, 0.66, 0.8):  # seams of the sheet
            z, y = vault(t, 0.37)
            m.beam("rust", (a, y, z), (b, y, z), 0.05)
    p.own_mesh("hall_vault", m, indoors=True)
    for k in range(12):  # solid, so that nobody jumps or flies through it
        (z0, y0), (z1, y1) = vault(k / 12, 0.18), vault((k + 1) / 12, 0.18)
        p.collide((X1 - X0 + 1, 0.3, math.hypot(z1 - z0, y1 - y0) + 0.1), ((X0 + X1) / 2, (y0 + y1) / 2, (z0 + z1) / 2), rx(-math.degrees(math.atan2(y1 - y0, z1 - z0))))

    # ribs on brick piers
    m = Mesh()
    for i in range(BAYS + 1):
        x = min(max(X0 + BAY * i, X0 + 0.25), X1 - 0.25)
        ring = [vault(t, 0.02) for t in np.linspace(0, 1, 33)] + [vault(t, -0.3) for t in np.linspace(1, 0, 33)]
        m.prism("timber", ring, 0.34, (x - 0.17, 0, 0), UP)
        for s in (-1, 1):
            z = ZC + s * (HALF - 0.3)
            m.box("brick", (0.7, SPRING - 0.3, 0.6), (x, (SPRING - 0.3) / 2, z), bevel=0.02, color=0.9)
            m.box("concrete", (0.82, 0.3, 0.72), (x, SPRING - 0.15, z - s * 0.02), bevel=0.03)
            m.box("concrete", (0.8, 0.24, 0.7), (x, 0.12, z - s * 0.02), bevel=0.03, color=0.7)
            m.collide((0.8, SPRING, 0.7), (x, SPRING / 2, z))
    for s in (-1, 1):  # a beam along each side, and the tie rods across
        m.box("timber", (X1 - X0, 0.34, 0.3), ((X0 + X1) / 2, SPRING + 0.02, ZC + s * (HALF - 0.1)), bevel=0.02)
    for i in range(1, BAYS):
        x = X0 + BAY * i
        m.rod("steel_dark", (x, SPRING + 0.35, ZS + 0.3), (x, SPRING + 0.35, ZN - 0.3), 0.022, seg=8)
        m.rod("steel_dark", (x, SPRING + 0.35, ZC), (x, SPRING + RISE - 0.25, ZC), 0.016, seg=8)
        m.cyl("steel_dark", 0.06, 0.1, (x, SPRING + 0.3, ZC), seg=12)
    p.own_mesh("hall_ribs", m)

    # the south wall, with a band of high windows, and both walls seen from outside
    m = Mesh()
    for i in range(BAYS):
        x = mid(i)
        for z, out in ((ZS, -1), (ZN, 1)):
            if out > 0 and i in LIFTS:
                m.box(WALL, (BAY, SPRING - 2.9, 0.1), (x, 2.9 + (SPRING - 2.9) / 2, z + 0.05), bevel=0)
                m.collide((BAY, SPRING - 2.9, 0.14), (x, 2.9 + (SPRING - 2.9) / 2, z + 0.07))
                continue
            w, y0, y1 = 2.6, 3.35, 4.55
            for a, b, c, d in ((-BAY / 2, BAY / 2, 0, y0), (-BAY / 2, BAY / 2, y1, SPRING + 0.1), (-BAY / 2, -w / 2, y0, y1), (w / 2, BAY / 2, y0, y1)):
                m.box(WALL, (b - a, d - c, 0.5), (x + (a + b) / 2, (c + d) / 2, z + out * 0.25), bevel=0)
            m.box("window_dusk", (w, y1 - y0, 0.02), (x, (y0 + y1) / 2, z + out * 0.3), bevel=0)
            for k in range(-1, 2):
                m.box("timber_dark", (0.07, y1 - y0, 0.08), (x + k * w / 3.0 * 0.75, (y0 + y1) / 2, z + out * 0.27), bevel=0)
            for q in (-0.03, 0.53):
                m.box("timber_dark", (w + 0.2, 0.09, 0.1), (x, y0 - 0.03, z + out * q), bevel=0.01)
            m.box(DADO, (BAY - 0.7, 1.1, 0.04), (x, 0.55, z - out * 0.02), bevel=0.004)
            m.box("timber", (BAY - 0.7, 0.07, 0.07), (x, 1.12, z - out * 0.03), bevel=0.01)
            m.collide((BAY, SPRING, 0.5), (x, SPRING / 2, z + out * 0.25))
            m.box("brick", (0.6, SPRING - 0.5 - GROUND, 0.5), (x - BAY / 2, (SPRING - 0.5 + GROUND) / 2, z + out * 0.7), bevel=0.02, color=0.8)
    p.own_mesh("hall_walls", m, indoors=True)

    # both ends: the vault's own shape in plaster; an open arch to the port, and a round window to the rock
    for name, x, out in (("port", X0, -1), ("rock", X1, 1)):
        m = Mesh()
        ring = [(ZS - 0.5, -0.04), (ZS - 0.5, SPRING)] + [vault(t, 0.5) for t in np.linspace(0, 1, 41)] + [(ZN + 0.5, SPRING), (ZN + 0.5, -0.04)]
        if out < 0:
            hole = arch(DOOR_W, DOOR_H)
        else:
            hole = [(ZC + 2.6 * math.cos(a), 6.2 + 2.6 * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 41)[:-1]]
        m.prism(WALL, ring, 0.5, (x if out > 0 else x - 0.5, 0, 0), UP, holes=[hole])
        if out < 0:
            r = DOOR_W / 2
            for k in range(25):  # stones round the arch
                a = math.pi * k / 24
                at = np.array([x - 0.25, DOOR_H - r + (r + 0.2) * math.sin(a), ZC - (r + 0.2) * math.cos(a)])
                m.box("brick", (0.62, 0.42, 0.46), at, rx(-90 + math.degrees(a)) if k else I3, bevel=0.02, color=0.95 if k % 2 else 0.85)
            for s in (-1, 1):
                m.box("brick", (0.62, DOOR_H - r, 0.46), (x - 0.25, (DOOR_H - r) / 2, ZC + s * (r + 0.2)), bevel=0.02, color=0.9)
                w = HALF + 0.5 - r
                m.collide((0.6, SPRING + 3, w), (x - 0.25, (SPRING + 3) / 2, ZC + s * (r + w / 2)))
            m.collide((0.6, 5.0, DOOR_W), (x - 0.25, DOOR_H + 2.5 - 0.5, ZC))
            m.box("sign_green", (0.12, 1.15, 7.6), (x - 0.62, DOOR_H + 1.25, ZC), bevel=0.02)
            for s in (-1, 1):
                m.box("timber", (0.16, 0.08, 7.7), (x - 0.62, DOOR_H + 1.25 + s * 0.58, ZC), bevel=0.01)
            m.text("paint_white", "SHIP HALL", 0.62, (x - 0.682, DOOR_H + 1.06, ZC), ry(-90), depth=0.01, color="#E9DFCB", track=0.1)
            m.text("paint_white", "CALL YOUR SHIP   LIFTS TO THE HANGARS", 0.15, (x - 0.682, DOOR_H + 0.81, ZC), ry(-90), depth=0.006, color="#E9DFCB", track=0.05)
        else:
            m.cyl("window_dusk", 2.58, 0.03, (x + 0.25, 6.2, ZC), rz(-90), seg=40)
            for k in range(6):
                a = math.pi * k / 6
                d = np.array([0, math.sin(a), math.cos(a)]) * 2.6
                m.beam("timber_dark", np.array([x + 0.2, 6.2, ZC]) - d, np.array([x + 0.2, 6.2, ZC]) + d, 0.08)
            for r0 in (1.1, 2.55):
                c = [(x + 0.2, 6.2 + r0 * math.sin(a), ZC + r0 * math.cos(a)) for a in np.linspace(0, 2 * math.pi, 41)]
                m.tube("timber_dark", c, 0.07, 6)
            m.box(DADO, (0.04, 1.1, 2 * HALF - 1.2), (x - 0.02, 0.55, ZC), bevel=0.004)
            m.box("timber", (0.07, 0.07, 2 * HALF - 1.2), (x - 0.03, 1.12, ZC), bevel=0.01)
            m.collide((0.6, SPRING + RISE, 2 * HALF + 1), (x + 0.3, (SPRING + RISE) / 2, ZC))
        p.own_mesh(f"hall_end_{name}", m, indoors=True)


def lifts(p):
    """Lift cars behind the north wall, all alike: any car takes each rider to their own bay."""
    z = ZN + 0.235 + cc.CAR_D / 2  # the car's middle, so that the leaves slide between its front and the wall
    m = Mesh()
    for n, i in enumerate(LIFTS, 1):
        x, w, h = mid(i), cc.DOOR_W, 2.9
        for s in (-1, 1):
            k = (BAY - w) / 2
            m.box(WALL, (k, h, 0.1), (x + s * (w + k) / 2, h / 2, ZN + 0.05), bevel=0)
            m.box(DADO, (k - 0.5, 1.1, 0.03), (x + s * ((w + k) / 2 - 0.1), 0.55, ZN - 0.015), bevel=0.004)
            m.collide((k, h, 0.12), (x + s * (w + k) / 2, h / 2, ZN + 0.06))
            m.box("bronze", (0.1, cc.DOOR_H + 0.06, 0.18), (x + s * (w / 2 + 0.03), (cc.DOOR_H + 0.06) / 2, ZN + 0.02), bevel=0.008)
        m.box(WALL, (w, h - cc.DOOR_H, 0.1), (x, (h + cc.DOOR_H) / 2, ZN + 0.05), bevel=0)
        m.collide((w, h - cc.DOOR_H, 0.12), (x, (h + cc.DOOR_H) / 2, ZN + 0.06))
        m.box("bronze", (w + 0.16, 0.1, 0.18), (x, cc.DOOR_H + 0.05, ZN + 0.02), bevel=0.008)
        m.box("black", (2.1, 0.46, 0.08), (x, 2.68, ZN - 0.05), bevel=0.012)
        m.text("sign_ink", "Hangars", 0.19, (x, 2.59, ZN - 0.0915), IN, 0.0)
        m.box("bronze", (0.11, 0.22, 0.014), (x - w / 2 - 0.3, 1.2, ZN - 0.036), bevel=0.003)
        m.cyl("lamp_green", 0.024, 0.008, (x - w / 2 - 0.3, 1.22, ZN - 0.042), rx(-90), seg=16, color=0.35)
        cc.add_ride(p, str(n), (x, 0, z), IN, 0, "TO YOUR HANGAR", "Go to your hangar")
    p.own_mesh("hall_lifts", m, indoors=True)
    shafts(p, mid(LIFTS[0]) - BAY / 2, mid(LIFTS[-1]) + BAY / 2, z + cc.CAR_D / 2 + 0.62)
    for i in (1, 3, 4, 6):
        p.light((mid(i), 3.5, ZN - 1.6), "#FFE2B8", 2.2, 6.0, far=70)


def shafts(p, x0, x1, z):
    """The building the lifts run in, as tall as the lamps that go by their slots. Its back wall's inside is at z."""
    m = Mesh()
    top, c, w = 13.8, (x0 + x1) / 2, x1 - x0
    for a, b, q0, q1, y0 in ((x0, x1, z, z + 0.4, GROUND - 1), (x0 - 0.2, x0 + 0.2, ZN + 0.5, z + 0.4, GROUND - 1), (x1 - 0.2, x1 + 0.2, ZN + 0.5, z + 0.4, GROUND - 1),
                             (x0, x1, ZN + 0.12, ZN + 0.5, SPRING - 0.2)):
        m.slab("brick", a, b, y0, top, q0, q1, bevel=0, color=0.95, solid=True)
    m.slab("concrete", x0 - 0.3, x1 + 0.3, top, top + 0.25, ZN + 0.02, z + 0.5, bevel=0.03, solid=True, color=0.8)
    for i in range(len(LIFTS) + 1):
        x = x0 + BAY * i
        for q, s in ((z + 0.4, 1), (ZN + 0.12, -1)):
            y = GROUND - 1 if s > 0 else SPRING + 0.6
            m.slab("brick", x - 0.35, x + 0.35, y, top, *sorted((q, q + s * 0.22)), bevel=0.02, color=0.8)
    for i in range(len(LIFTS)):
        x = x0 + BAY * (i + 0.5)
        for q, s, low in ((z + 0.4, 1, 1.2), (ZN + 0.12, -1, 10.6)):
            for y in np.arange(low, 12.0, 3.1):  # blind arches with a lit slit in each
                m.box("window_dusk", (0.5, 1.5, 0.04), (x, y + 0.9, q + s * 0.03), bevel=0)
                m.box("concrete", (0.9, 0.12, 0.2), (x, y + 0.08, q + s * 0.06), bevel=0.015, color=0.8)
                m.box("concrete", (0.9, 0.16, 0.14), (x, y + 1.74, q + s * 0.05), bevel=0.015, color=0.8)
                for e in (-1, 1):
                    m.box("timber_dark", (0.07, 1.5, 0.1), (x + e * 0.27, y + 0.9, q + s * 0.04), bevel=0)
    p.own_mesh("hall_shafts", m)


def desk(m, rows):
    """A ship desk, facing +Z with its back to a wall: a leaning screen on a timber stand under a hood with its lamp."""
    m.box("timber_dark", (1.5, 0.92, 0.5), (0, 0.46, 0.27), bevel=0.02)
    m.box("bronze", (1.56, 0.05, 0.62), (0, 0.945, 0.31), bevel=0.012)
    m.box("steel_dark", (1.4, 0.08, 0.44), (0, 0.04, 0.26), bevel=0)
    for x in (-0.37, 0.37):
        m.box("timber", (0.64, 0.62, 0.02), (x, 0.5, 0.525), bevel=0.006)
    q = rx(-18)
    c = np.array([0, 1.36, 0.2])
    m.box("steel_dark", (1.3, 0.78, 0.07), c, q, bevel=0.015)
    m.box("screen_page", (1.2, 0.68, 0.003), c + q @ np.array([0, 0, 0.0365]), q, bevel=0)
    for x in (-0.66, 0.66):  # held by the sides of the stand
        m.box("steel_dark", (0.2, 0.1, 0.05), (x, 1.36, 0.19), bevel=0)
    face = lambda x, y: c + q @ np.array([x, y, 0.0392])
    m.text("screen_ink", "Your ships", 0.06, face(-0.55, 0.23), q, 0.0, align="l")
    for k, (name, where) in enumerate(rows):
        y = 0.1 - 0.12 * k
        m.text("screen_ink", name, 0.042, face(-0.55, y), q, 0.0, align="l")
        m.text("screen_ink", where, 0.034, face(0.55, y), q, 0.0, align="r")
        m.box("screen_mark", (1.1, 0.003, 0.001), face(0, y - 0.035), q, bevel=0)
    m.box("timber_dark", (1.7, 0.1, 0.5), (0, 2.25, 0.25), bevel=0.015)
    m.box("lamp_warm", (1.3, 0.012, 0.06), (0, 2.196, 0.4), bevel=0, color=0.5)
    for s in (-1, 1):
        m.box("timber_dark", (0.07, 1.3, 0.4), (s * 0.78, 1.6, 0.2), bevel=0.012)
    m.box("black", (1.5, 0.34, 0.06), (0, 2.465, 0.45), bevel=0.01)
    m.text("sign_ink", "Call your ship", 0.13, (0, 2.405, 0.4815), depth=0.0)
    m.collide((1.7, 2.3, 0.56), (0, 1.15, 0.28))
    return m


def desks(p):
    m, lit = Mesh(), Mesh()
    fleets = [[("Tern", "in store here"), ("Stray", "in store here"), ("Drudge", "Corrin Ring")], [("Wren", "in store here"), ("Gannet", "Corrin Ring"), ("Pick", "Hale")]]
    for n, i in enumerate(DESKS, 1):
        m.merge(desk(Mesh(), fleets[n % 2]), (mid(i), 0, ZS + 0.04))
        p.point(f"term_call_{n}", "terminal", (mid(i), 0, ZS + 1.25), 1.7, label="Call your ship")
    p.own_mesh("hall_desks", m, far=120)
    for i in (1, 3, 4, 6):
        p.light((mid(i), 3.2, ZS + 1.8), "#FFE2B8", 2.0, 6.0, far=70)


def furnish(p):
    """The middle of the floor: benches back to back with planters between them, hanging lamps and boards."""
    for x in (46.6, 58.0, 69.4):  # with two wide ways through between them, from the desks to the lifts
        for s in (-1, 1):
            for dx in (-1.35, 1.35):
                p.put("cc_seats", (x + dx, 0, ZC + s * 0.42), yaw=0 if s > 0 else 180)
    for k, x in enumerate((42.2, 53.6, 65.0)):
        p.put(f"cc_planter_{'abc'[k]}", (x, 0, ZC))
    p.put("cc_bin", (49.8, 0, ZC), yaw=90).put("cc_bin", (61.2, 0, ZC), yaw=90)
    for x, z, c, a in ((45.0, 1.35, "red", 15), (58.6, -1.4, "blue", 190), (59.3, -1.35, "grey", 160), (69.4, 1.35, "blue", 30)):
        p.put(f"cc_case_{c}", (x, 0, ZC + z), yaw=a)
    m = Mesh()
    for i in range(1, BAYS):
        for s in (-1, 1):  # a pair of tin lamps on each tie rod
            x, z = X0 + BAY * i, ZC + s * 5.0
            V.bulb(m, (x, SPRING + 0.33, z), 1.25)
            m.cyl("steel_dark", 0.034, 0.03, (x, SPRING + 0.33 - 1.25 + 0.1, z), seg=14)
            if i % 2:
                p.light((x, SPRING - 1.2, z), "#FFD9A0", 3.2, 10.5, far=90)
    p.own_mesh("hall_lamps", m, far=160, shadow=False)
    m = Mesh()
    for x, faces in ((42.0, [[("text", "Ship desks"), ("arrow", 0)], [("text", "Port and street")]]), (57.0, [[("text", "Lifts to the hangars")], [("text", "Lifts to the hangars")]])):
        part = cc.hanging(Mesh(), 3.0, 0.5, [[("text", f[0][1])] for f in faces], 0.9)
        m.merge(part, (x, SPRING + 0.35, ZC), ry(-90))
    p.own_mesh("hall_signs", m, far=120, shadow=False)
    m = Mesh()  # the bays and where they are, on the end wall
    x = X1 - 0.06
    m.box("timber_dark", (0.1, 1.75, 5.2), (x, 2.3, ZC), bevel=0.02)
    m.box("black", (0.02, 1.6, 5.05), (x - 0.055, 2.3, ZC), bevel=0)
    line = lambda mat, s, size, z, y, align="l": m.text(mat, s, size, (x - 0.0665, y, ZC + z), ry(-90), 0.0, align=align)
    line("sign_ink", "Where you land at Vantry", 0.15, -2.35, 2.84)
    for k, (a, b, c) in enumerate((("1 to 4", "Open pads", "Any ship. Beside the street"), ("5 to 10", "Medium hangars", "Up to 55 m long"), ("11 to 22", "Small hangars", "Up to 24 m long"))):
        y = 2.5 - 0.3 * k
        line("sign_amber", a, 0.12, -2.35, y), line("sign_ink", b, 0.12, -1.1, y), line("sign_ink", c, 0.085, 0.55, y)
    line("sign_ink", "Every lift takes you to your own hangar.", 0.085, -2.35, 1.63)
    p.own_mesh("hall_board", m, far=90)


def porch(p):
    """The paved way from the walkway to the arch."""
    z0, z1 = hall_way()
    c, w = (z0 + z1) / 2, z1 - z0
    a, b = WALK[1], X0 - 0.5
    m = Mesh()
    m.slab("flagstone", a + 0.13, b, -0.06, 0, z0, z1, bevel=0, skip="-y")
    m.slab("concrete", a + 0.13, b, -0.8, -0.06, z0, z1, bevel=0, color=0.8, skip="+y")
    for x in (a + 2.2, a + 7.4):
        for z in (z0 + 0.8, z1 - 0.8):
            m.slab("concrete", x - 0.6, x + 0.6, GROUND - 2, -0.8, z - 0.6, z + 0.6, bevel=0, color=0.75, skip="-y+y")
    m.collide((b - a + 0.1, 0.8, w), ((a + b) / 2, -0.4, c))
    p.own_mesh("hall_porch", m)
    n = 3
    for z, yaw in ((z0 + 0.17, 0), (z1 - 0.17, 180)):
        for i in range(n):
            p.put("pt_rail", (a + (b - a) * (i + 0.5) / n, 0, z), yaw=yaw, scale=((b - a) / n / 3.87, 1, 1))
    m = Mesh()
    for s in (-1, 1):
        V.wall_lamp(m, (X0 - 0.5, 3.6, ZC + s * 5.0), ry(-90))
        p.light((X0 - 1.4, 3.35, ZC + s * 5.0), "#FFC688", 3.6, 9.0, far=90)
    p.own_mesh("hall_porch_lamps", m, far=300, shadow=False)


def people(p):
    for n in range(12):  # free floor inside the arch's end, a metre and a half apart
        p.spawn(f"arrive_{n + 1}", (70.0 + 1.5 * (n % 4), 0, ZC + 6.4 + 1.5 * (n // 4) - 1.5), 90)
    ground = 0.0
    p.resident((44.5, ground, ZS + 1.5, 24, 0), (44.5, ground, ZC - 5.6, 0, 0), (51.3, ground, ZC - 3, 0, 0), (51.3, ground, ZC + 3, 0, 0), (49.5, ground, ZN - 1.7, 14, 180), body="f", wear="dray", dye="#6B5A48")
    p.resident((59.5, ground, ZS + 1.5, 31, 0), (59.5, ground, ZC - 6.5, 0, 0), (74.0, ground, ZC - 6.0, 18, 270), body="m", wear="work", dye="#4F5F52")
    p.resident((64.5, ground, ZN - 1.9, 40, 180), (64.5, ground, ZC + 6.5, 0, 0), (41.0, ground, ZC + 6.5, 9, 90), body="m2", wear="work", dye="#7A5B3A")
    p.resident((75.4, ground, ZC - 1.0, 60, 270), body="f2", wear="work", dye="#8C4A38")


def build():
    p = Place("vantry_hall", [STATION, cc.KIT, CANYON, V.KIT])
    shell(p)
    lifts(p)
    desks(p)
    furnish(p)
    porch(p)
    people(p)
    bays.signs(p)
    p.volume("interior_hall", "interior", ((X0 + X1) / 2, 5.0, ZC), (X1 - X0, 10.4, 2 * HALF))
    p.probe(((X0 + X1) / 2, 4.9, ZC), (X1 - X0 + 1, 10.4, 2 * HALF + 1), "#B09A80", 0.95)
    p.view("front", (26.0, 1.7, -45.0), (38.0, 4.0, -56.0), 75)
    p.view("hero", (39.5, 1.7, -57.5), (70.0, 3.4, -53.0), 78)
    p.view("lifts", (50.0, 1.7, -56.5), (57.0, 1.6, -43.0), 75)
    p.view("desks", (64.0, 1.7, -58.0), (57.0, 1.4, -67.0), 75)
    return p
