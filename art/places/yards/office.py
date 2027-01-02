"""Harrow's yard office: two floors in concrete and yellow plate, with a parapet that carries the maker's name.

Ground floor: the front hall with the clerk's counter, the pay office behind its hatch, the drawing office at the back and the
stair hall in the north-east. Upstairs: Gunnar Beale's room with its long window north over the slips, the filing room, and a
room for meetings with people from the Ring. A second stair goes down outside on the east wall, from the door with the alarm.
"""
import math

import numpy as np

from ..kit.mesh import rx, ry, rz
from ..kits import harrow as H
from ..kits.props_stackhouse import Mesh
from ..vantry import goods as VG
from . import street_walls as W
from .layout import F, OFFICE, WARM

X0, X1, Z0, Z1 = 23.0, 51.0, -28.0, -9.0         # walls, on their middle lines
UP = F + 4.0
TOP = UP + 3.7                                   # the flat roof
MID, PAY = 41.0, 39.0                            # drawing office and stair hall; front hall and pay office
BACK, LOW = -17.0, -14.5                         # north walls of the front hall and of the pay office
SX, FOOT = 42.35, -16.9                          # the stair inside: its middle and its lowest step
HEAD = FOOT - 5.6
OUT, DOOR = 52.45, -20.9                         # the stair outside: its middle, and the door at its top
PAPER, BLUE = "#DCD6C4", "#22405E"


def shell(p):
    m = Mesh()
    W.slab(m, X0 - 0.25, X1 + 0.25, Z0 - 0.25, Z1 + 0.25, F, "terrazzo", 0.62, 0.95)
    m.slab("concrete", OFFICE[0], OFFICE[1], -0.6, 0.0, Z1 + 0.25, -8.0, bevel=0, color=0.5, solid=True)
    m.slab("concrete", X1 + 0.25, OFFICE[1], -0.6, 0.0, -23.0, Z1 + 0.25, bevel=0, color=0.5, solid=True)
    W.slab(m, 28.6, 33.4, Z1 + 0.25, -7.8, F, "concrete", 0.62, 0.95)
    ceil = UP - 0.3
    gwin = [(x, 1.7, 1.0, 2.6) for x in (25.4, 28.0, 34.0, 36.8)] + [(x, 1.1, 1.5, 2.6) for x in (42.6, 45.3, 48.0)]
    W.wall(m, "x", X0 - 0.15, X1 + 0.15, Z1, F, ceil, "concrete", "office", [(31.0, 1.4, 0, 2.3)] + gwin)
    uwin = [(x, 1.7, 0.9, 2.5) for x in (25.8, 29.0, 32.2, 35.4, 38.6, 43.4, 46.2, 49.0)]
    lift = lambda holes: [(u, w, a + 0.3 if a else 0.3, b + 0.3) for u, w, a, b in holes]
    W.wall(m, "x", X0 - 0.15, X1 + 0.15, Z1, ceil, TOP, "ochre", "office", lift(uwin))
    nlow = [(x, 2.6, 1.2, 2.8) for x in (26.0, 30.0, 34.0, 38.0)] + [(47.2, 1.4, 0, 2.3)]
    W.wall(m, "x", X0 - 0.15, X1 + 0.15, Z0, F, ceil, "office", "concrete", nlow)
    nup = [(32.2, 14.0, 0.85, 2.7), (46.5, 2.4, 0.9, 2.5)]
    W.wall(m, "x", X0 - 0.15, X1 + 0.15, Z0, ceil, TOP, "office", "ochre", lift(nup))
    wlow = [(z, 2.2, 1.2, 2.8) for z in (-25.0, -20.5)] + [(-11.6, 1.7, 1.0, 2.6)]
    wup = [(z, 1.7, 0.9, 2.5) for z in (-25.4, -20.4, -13.0)]
    W.wall(m, "z", Z0 + 0.15, Z1 - 0.15, X0, F, ceil, "office", "concrete", wlow)
    W.wall(m, "z", Z0 + 0.15, Z1 - 0.15, X0, ceil, TOP, "office", "ochre", lift(wup))
    W.wall(m, "z", Z0 + 0.15, Z1 - 0.15, X1, F, ceil, "concrete", "office", [(-25.4, 1.7, 1.2, 2.6)])
    W.wall(m, "z", Z0 + 0.15, Z1 - 0.15, X1, ceil, TOP, "ochre", "office", lift([(DOOR, 1.4, 0, 2.3), (-12.2, 1.7, 0.9, 2.5)]))
    for hs, ax, c, y, out in ((gwin, "x", Z1, F, 1), (uwin, "x", Z1, UP, 1), (nlow[:-1], "x", Z0, F, -1), (nup, "x", Z0, UP, -1), (wlow, "z", X0, F, -1), (wup, "z", X0, UP, -1),
                              ([(-25.4, 1.7, 1.2, 2.6)], "z", X1, F, 1), ([(-12.2, 1.7, 0.9, 2.5)], "z", X1, UP, 1)):
        for u, w, a, b in hs:
            W.window(m, ax, u, c, y, w, a, b, bars=10 if w > 5 else 2, mat="black", color=1.3, out=out)
    for x in (42.6, 45.3, 48.0):           # bars where the pay is counted
        for k in range(5):
            m.rod("steel_dark", (x - 0.44 + 0.22 * k, F + 1.45, Z1 + 0.12), (x - 0.44 + 0.22 * k, F + 2.65, Z1 + 0.12), 0.014, seg=5)
    W.doorway(m, "x", 31.0, Z1, F, mat="black", color=1.3)
    W.doorway(m, "x", 47.2, Z0, F, mat="black", color=1.3)
    W.doorway(m, "z", DOOR, X1, UP, mat="black", color=1.3)

    # heavy frame outside: piers, a band between the floors, cornice and parapet
    for x in (X0 - 0.05, 30.6, 36.95, MID, X1 + 0.05):
        m.box("steel_dark", (0.5, TOP - UP + 0.3, 0.16), (x, (TOP + UP) / 2 - 0.15, Z1 + 0.22), bevel=0, color=0.9)
        H.bolts(m, [(x + s * 0.17, y, Z1 + 0.3) for s in (-1, 1) for y in (UP + 0.4, UP + 3.2)], r=0.035)
    for x in (X0 - 0.05, MID, X1 + 0.05):
        m.box("concrete", (0.7, UP - F + 0.2, 0.26), (x, (UP + F) / 2 - 0.25, Z1 + 0.24), bevel=0, color=0.52)
    for z, s in ((Z1, 1), (Z0, -1)):
        m.box("black", (X1 - X0 + 0.7, 0.36, 0.3), ((X0 + X1) / 2, UP - 0.16, z + s * 0.2), bevel=0, color=1.3)
        m.box("yellow", (X1 - X0 + 0.72, 0.06, 0.32), ((X0 + X1) / 2, UP - 0.16, z + s * 0.2), bevel=0, color=W.YEL)
        m.box("black", (X1 - X0 + 1.0, 0.3, 0.5), ((X0 + X1) / 2, TOP + 0.139, z + s * 0.12), bevel=0, color=1.3)
        m.box("concrete", (X1 - X0 + 0.5, 0.75, 0.25), ((X0 + X1) / 2, TOP + 0.67, z), bevel=0, color=0.6)
        m.box("concrete", (X1 - X0 + 0.7, 0.1, 0.4), ((X0 + X1) / 2, TOP + 1.08, z), bevel=0, color=0.75)
        m.collide((X1 - X0 + 0.4, 1.1, 0.3), ((X0 + X1) / 2, TOP + 0.55, z))
    for x, s in ((X0, -1), (X1, 1)):
        m.box("black", (0.3, 0.36, Z1 - Z0 - 0.1), (x + s * 0.2, UP - 0.16, (Z0 + Z1) / 2), bevel=0, color=1.3) if s < 0 else None
        m.box("black", (0.5, 0.3, Z1 - Z0), (x + s * 0.12, TOP + 0.138, (Z0 + Z1) / 2), bevel=0, color=1.3)
        m.box("concrete", (0.25, 0.75, Z1 - Z0 - 0.25), (x, TOP + 0.67, (Z0 + Z1) / 2), bevel=0, color=0.6)
        m.box("concrete", (0.4, 0.1, Z1 - Z0 - 0.4), (x, TOP + 1.08, (Z0 + Z1) / 2), bevel=0, color=0.75)
        m.collide((0.3, 1.1, Z1 - Z0), (x, TOP + 0.55, (Z0 + Z1) / 2))
    m.slab("steel_dark", X0, X1, TOP, TOP + 0.3, Z0, Z1, bevel=0, color=0.7)
    m.slab("plaster_white", X0 + 0.1, X1 - 0.1, TOP - 0.04, TOP + 0.01, Z0 + 0.1, Z1 - 0.1, bevel=0, color=0.7)
    m.collide((X1 - X0, 0.34, Z1 - Z0), ((X0 + X1) / 2, TOP + 0.13, (Z0 + Z1) / 2))
    for z in np.arange(Z0 + 1.5, Z1 - 1, 2.0):
        m.box("steel_dark", (X1 - X0 - 0.4, 0.03, 0.08), ((X0 + X1) / 2, TOP + 0.315, z), bevel=0)
    # the name, twice life size, on a raised piece of the parapet
    m.box("black", (17.0, 2.7, 0.3), (37.0, TOP + 1.55, Z1 + 0.28), bevel=0, color=1.0)
    m.box("yellow", (17.2, 0.12, 0.34), (37.0, TOP + 2.92, Z1 + 0.28), bevel=0, color=W.YEL)
    m.box("yellow", (17.2, 0.12, 0.34), (37.0, TOP + 0.2, Z1 + 0.28), bevel=0, color=W.YEL)
    for x in (30.0, 34.7, 39.3, 44.0):
        m.beam("steel_dark", (x, TOP + 2.7, Z1 + 0.1), (x, TOP + 0.3, Z1 - 1.8), 0.1)
    n = Mesh().text("yellow", "HARROW", 1.25, depth=0.08, color=W.YEL, track=0.26)
    pos = np.vstack([q[0] for q in n.parts["yellow"]])
    wide = 14.6 / (pos[:, 0].max() - pos[:, 0].min())
    m.merge(n, (37.0 - wide * (pos[:, 0].max() + pos[:, 0].min()) / 2, TOP + 1.25, Z1 + 0.43), scale=(wide, 1, 1))
    m.text("paint_white", "Yard office", 0.42, (37.0, TOP + 0.52, Z1 + 0.43), depth=0.02, track=0.12)
    m.collide((17.0, 2.7, 0.3), (37.0, TOP + 1.55, Z1 + 0.28))
    for i in range(5):
        x = 30.4 + 3.3 * i
        m.tube("steel_dark", [(x, TOP + 2.95, Z1 + 0.3), (x, TOP + 3.25, Z1 + 0.5), (x, TOP + 3.25, Z1 + 1.1)], 0.03, seg=5)
        m.box("steel_dark", (0.7, 0.14, 0.24), (x, TOP + 3.2, Z1 + 1.2), rx(30), bevel=0)
        m.box("lamp_warm", (0.6, 0.02, 0.16), (x, TOP + 3.13, Z1 + 1.16), rx(30), bevel=0, color=0.6)

    # inside: walls
    W.wall(m, "x", X0 + 0.15, MID + 0.15, BACK, F, ceil, "office", "office", [(25.0, 1.4, 0, 2.3), (36.2, 1.4, 0, 2.3)])
    W.wall(m, "z", BACK + 0.15, Z1 - 0.15, PAY, F, ceil, "office", "office", [(-15.75, 1.4, 0, 2.3), (-11.7, 1.1, 1.05, 1.8)])
    W.wall(m, "x", PAY + 0.15, X1 - 0.15, LOW, F, ceil, "office", "office", [(47.5, 1.4, 0, 2.3)])
    W.wall(m, "z", Z0 + 0.15, BACK - 0.15, MID, F, ceil, "office", "office", [(-26.0, 1.4, 0, 2.3)])
    for ax, u, c, y in (("x", 25.0, BACK, F), ("x", 36.2, BACK, F), ("z", -15.75, PAY, F), ("x", 47.5, LOW, F), ("z", -26.0, MID, F), ("z", -25.6, MID, UP), ("x", 47.0, LOW - 0.6, UP), ("z", -12.4, MID, UP)):
        W.doorway(m, ax, u, c, y, mat="timber_dark", color=1.2)
    W.wall(m, "z", Z0 + 0.15, Z1 - 0.15, MID, UP, TOP, "office", "office", [(-25.6, 1.4, 0, 2.3), (-12.4, 1.4, 0, 2.3)])
    W.wall(m, "x", X0 + 0.15, MID - 0.15, BACK, UP, TOP, "office", "office")
    W.wall(m, "x", MID + 0.15, X1 - 0.15, LOW - 0.6, UP, TOP, "office", "office", [(47.0, 1.4, 0, 2.3)])
    # the floor upstairs, round the hole for the stair
    hx0, hx1 = MID + 0.15, SX + 1.05
    for x0, x1, z0, z1 in ((X0 + 0.1, hx0, Z0 + 0.1, Z1 - 0.1), (hx1, X1 - 0.1, Z0 + 0.1, Z1 - 0.1), (hx0, hx1, Z0 + 0.1, HEAD), (hx0, hx1, FOOT + 0.1, Z1 - 0.1)):
        W.slab(m, x0, x1, z0, z1, UP, "timber", 0.5, 0.3, "plaster_white", 0.7)
    for z in np.arange(-26.0, -17.5, 2.9):
        m.box("yellow", (MID - X0 - 0.3, 0.16, 0.16), ((X0 + MID) / 2, ceil - 0.08, z), bevel=0, color=W.OLD)
    W.keep(p, "office_shell", m)
    p.put("hw_stair_4", (SX, F, FOOT))
    H.rail(p, hx1 + 0.06, hx1 + 0.06, HEAD, FOOT + 0.1, UP)
    H.rail(p, hx0, hx1 + 0.06, FOOT + 0.16, FOOT + 0.16, UP)

    for n, x, y, z, yaw, along, c, s in (("door_office_1", 31.0, F, Z1, 0, (1.45, 0, 0), "#26302E", "HARROW"), ("door_office_2", 47.2, F, Z0, 180, (-1.45, 0, 0), "#26302E", ""),
                                         ("door_office_3", X1, UP, DOOR, 90, (0, 0, 1.45), "#26302E", "ALARMED"), ("door_office_4", MID, UP, -25.6, -90, (0, 0, 1.45), "#4A3526", "G. BEALE")):
        d = Mesh()
        d.box(W.G, (1.46, 2.34, 0.07), (0, 1.17, 0), bevel=0, color=c)
        for q in (-1, 1):
            d.box(W.G, (1.16, 0.8, 0.02), (0, 0.55, q * 0.04), bevel=0, color=c)
            d.box("glass_dark" if s == "ALARMED" else "window_warm", (1.0, 0.7, 0.014), (0, 1.75, q * 0.034), bevel=0, color=0.5)
            d.rod("gold_foil", (q * 0.58, 0.95, q * 0.08), (q * 0.58, 1.3, q * 0.08), 0.015, seg=6)
            if s:
                d.text(W.G, s, 0.11, (0, 1.17, q * 0.036), ry(0 if q > 0 else 180), 0.004, color="#D9B23A")
        d.collide((1.46, 2.34, 0.1), (0, 1.17, 0))
        p.moving(n, "door", d, (x, y, z), along, 0.9, yaw=yaw, radius=2.0)


def outside(p):
    """The stair up the east wall with the grey fuse box under it, lamps, and things on the roof."""
    m = Mesh()
    top = DOOR + 1.1                                             # where the steps meet the landing
    foot = top + 5.6
    W.slab(m, OUT - 1.1, OUT + 1.1, foot - 0.05, foot + 1.3, F, "concrete", 0.6, 0.3)
    p.put("hw_stair_4", (OUT, F, foot))
    a, b = X1 + 0.16, OUT + 1.1
    m.slab("grating", a, b, UP - 0.03, UP, DOOR - 1.1, top, bevel=0)
    m.collide((b - a, 0.2, 2.2), ((a + b) / 2, UP - 0.1, DOOR))
    for z in (DOOR - 1.05, top - 0.05):
        m.box("yellow", (b - a, 0.24, 0.1), ((a + b) / 2, UP - 0.16, z), bevel=0, color=W.OLD)
    m.box("yellow", (0.1, 0.24, 2.2), (b - 0.05, UP - 0.16, DOOR), bevel=0, color=W.OLD)
    for z in (DOOR - 1.0, top - 0.1):
        m.box("yellow", (0.16, UP - 0.25, 0.16), (b - 0.1, (UP - 0.3) / 2, z), bevel=0, color=W.OLD)
        m.collide((0.2, UP, 0.2), (b - 0.1, UP / 2, z))
    H.rail(p, a, b, DOOR - 1.06, DOOR - 1.06, UP)
    H.rail(p, b - 0.05, b - 0.05, DOOR - 1.06, top, UP)
    # grey box: the fuse for the door's alarm, with its wire up the wall to the siren
    wx, bz = X1 + 0.15, -18.6
    m.box(W.G, (0.2, 0.62, 0.46), (wx + 0.1, F + 1.25, bz), bevel=0.01, color="#8A8E90")
    m.box(W.G, (0.012, 0.56, 0.4), (wx + 0.206, F + 1.25, bz), bevel=0, color="#9A9EA0")
    m.box("steel_dark", (0.03, 0.1, 0.03), (wx + 0.22, F + 1.25, bz - 0.14), bevel=0)
    m.box(W.G, (0.004, 0.11, 0.3), (wx + 0.215, F + 1.42, bz), bevel=0, color="#D9B23A")
    m.text(W.G, "DOOR ALARM", 0.035, (wx + 0.218, F + 1.405, bz), ry(90), 0, color=W.INK)
    m.cyl("lamp_green", 0.018, 0.012, (wx + 0.212, F + 1.12, bz + 0.1), rz(-90), seg=8)
    az, ay = DOOR - 1.0, UP + 2.35
    m.tube("black", [(wx + 0.03, F + 1.56, bz), (wx + 0.03, UP - 0.5, bz), (wx + 0.03, UP - 0.5, az), (wx + 0.03, ay - 0.1, az)], 0.014, seg=5)
    m.box("red", (0.14, 0.24, 0.2), (wx + 0.07, ay, az), bevel=0.01)
    m.lathe("steel_bright", [(0.03, 0), (0.05, 0.06), (0.11, 0.14), (0.115, 0.14)], (wx + 0.13, ay, az), rz(-90), seg=12)
    H.beacon(m, (wx + 0.1, ay + 0.24, az), 0.055)
    H.caged_lamp(m, (wx + 0.35, UP + 2.75, DOOR))
    m.beam("steel_dark", (wx, UP + 2.77, DOOR), (wx + 0.4, UP + 2.77, DOOR), 0.04)
    H.caged_lamp(m, (OUT, UP - 0.32, DOOR))
    W.slab(m, 46.1, 48.3, -29.6, Z0 - 0.25, F, "concrete", 0.55, 0.95)
    W.slab(m, 46.1, 48.3, -30.6, -29.6, 0.05, "concrete", 0.5, 0.7)
    for x in (29.6, 32.4):
        H.caged_lamp(m, (x, F + 2.9, Z1 + 0.5))
        m.beam("steel_dark", (x, F + 2.92, Z1 + 0.1), (x, F + 2.92, Z1 + 0.55), 0.04)
    H.caged_lamp(m, (47.2, F + 2.9, Z0 - 0.45))
    m.beam("steel_dark", (47.2, F + 2.92, Z0 - 0.1), (47.2, F + 2.92, Z0 - 0.5), 0.04)
    W.sign(m, "VISITORS SIGN IN", 0.15, (31.0, F + 2.95, Z1 + 0.16), lamps=0, board="#17181A", ink="#D9B23A", frame="steel_dark")
    m.box("black", (1.2, 0.014, 0.9), (31.0, F + 0.007, -8.3), bevel=0)
    W.turned(m, (35.5, 0.0, Z1 + 0.62), 0, W.pew, 2.6, 0.7)
    # roof: air plant, an aerial, a chimney that has not been used since the pipes came
    m.box("steel_dark", (2.6, 0.2, 2.2), (30.0, TOP + 0.4, -22.0), bevel=0)
    for k in range(4):
        m.rod("steel", (38.0 + 0.5 * k, TOP + 0.3, -25.0), (38.0 + 0.5 * k, TOP + 1.1 + 0.3 * (k % 2), -25.0), 0.1, seg=8)
        m.lathe("steel_dark", [(0.2, 0), (0.04, 0.12), (0, 0.12)], (38.0 + 0.5 * k, TOP + 1.14 + 0.3 * (k % 2), -25.0), seg=8)
    m.rod("steel", (49.0, TOP + 0.3, -25.5), (49.0, TOP + 7.5, -25.5), 0.05, seg=6)
    for k in range(4):
        m.rod("steel", (48.4 + 0.1 * k, TOP + 4.5 + 0.8 * k, -25.5), (49.6 - 0.1 * k, TOP + 4.5 + 0.8 * k, -25.5), 0.018, seg=5)
    for dx, dz in ((1.6, 1.4), (-1.6, 1.4), (0, -2)):
        m.rod("steel_dark", (49.0, TOP + 4.4, -25.5), (49.0 + dx, TOP + 0.3, -25.5 + dz), 0.012, seg=4)
    H.beacon(m, (49.0, TOP + 7.7, -25.5), 0.1)
    m.collide((0.3, 7, 0.3), (49.0, TOP + 3.8, -25.5))
    W.keep(p, "office_outside", m, far=250)
    p.put("sk_air_unit", (30.0, TOP + 0.6, -22.0), 180)
    p.light((31.0, F + 2.8, Z1 + 1.5), WARM, 3.4, 8, far=120)
    for x in (32.0, 37.0, 42.0):
        p.light((x, TOP + 2.6, Z1 + 2.6), "#FFD9A0", 4.5, 7, far=300)
    p.light((OUT, UP + 2.4, DOOR), WARM, 3.0, 8, far=120)
    p.light((OUT + 0.3, UP - 0.8, DOOR + 0.6), WARM, 2.0, 7, far=90)
    p.light((47.2, F + 2.7, Z0 - 1.2), WARM, 2.4, 8, far=100)


def line(m, pts, w=0.006, color="#DCE8F0", close=False):
    """Ink on a drawing: flat strips through (x, y) points, a hair above z = 0."""
    q = [np.array([x, y, 0.0015]) for x, y in pts]
    for a, b in zip(q, q[1:] + q[:1] if close else q[1:]):
        d = b - a
        n = np.linalg.norm(d)
        m.box(W.G, (n + w, w, 0.0006), (a + b) / 2, rz(math.degrees(math.atan2(d[1], d[0]))), bevel=0, color=color, skip="-x+x-y+y-z")


def drawing(m, at, rot, w, h, kind=0, title="", blue=True):
    """A ship drawn from the side, from above and cut across, with its measures. Flat, facing +Z before `rot`, `at` its middle."""
    d = Mesh()
    ink = "#DCE8F0" if blue else "#2B3E52"
    d.box(W.G, (w, h, 0.002), (0, 0, 0), bevel=0, color=BLUE if blue else PAPER)
    L, c = w * 0.84, (w * 0.006 if w < 1.5 else 0.008 + w * 0.0025)
    line(d, [(-w * 0.48, -h * 0.47), (w * 0.48, -h * 0.47), (w * 0.48, h * 0.47), (-w * 0.48, h * 0.47)], c * 0.6, ink, True)
    for y0, s in ((h * 0.2, 1.0), (-h * 0.16, 0.7)):
        t = h * 0.14 * s
        x = lambda u: -L / 2 + L * u
        if kind == 0:       # the long freighter: bridge, nine holds on a spine, engines
            line(d, [(x(0), y0 - t * 0.4), (x(0.05), y0 - t * 0.7), (x(0.84), y0 - t * 0.7), (x(0.86), y0 - t), (x(0.97), y0 - t), (x(1), y0 - t * 0.6), (x(1), y0 + t * 0.6), (x(0.97), y0 + t),
                     (x(0.86), y0 + t), (x(0.84), y0 + t * 0.7), (x(0.12), y0 + t * 0.7), (x(0.1), y0 + t * 1.2), (x(0.03), y0 + t * 1.2), (x(0), y0 + t * 0.5)], c, ink, True)
            for i in range(10):
                line(d, [(x(0.14 + 0.077 * i), y0 - t * 0.7), (x(0.14 + 0.077 * i), y0 + t * 0.7)], c * 0.7, ink)
            line(d, [(x(0.05), y0), (x(0.97), y0)], c * 0.5, ink)
        else:               # a hauler: wedge nose, square body, arm
            line(d, [(x(0.1), y0 - t * 0.9), (x(0.8), y0 - t * 0.9), (x(0.9), y0), (x(0.8), y0 + t * 1.2), (x(0.3), y0 + t * 1.3), (x(0.1), y0 + t * 0.9)], c, ink, True)
            for i in range(6):
                line(d, [(x(0.2 + 0.1 * i), y0 - t * 0.9), (x(0.2 + 0.1 * i), y0 + t * 1.2)], c * 0.6, ink)
            line(d, [(x(0.72), y0 + t * 0.9), (x(0.83), y0 + t * 0.4), (x(0.72), y0 + t * 0.4)], c * 0.7, ink, True)
            line(d, [(x(0.3), y0 + t * 1.3), (x(0.5), y0 + t * 2.1), (x(0.7), y0 + t * 1.6)], c, ink)
        yy = y0 - t * 1.5
        line(d, [(x(0), yy), (x(1), yy)], c * 0.5, ink)
        for u in (0, 0.5, 1):
            line(d, [(x(u), yy - t * 0.2), (x(u), yy + t * 0.2)], c * 0.5, ink)
    k = h * 0.07            # a section across her, and the title in its box
    line(d, [(-w * 0.38 + k * math.cos(a), -h * 0.36 + k * math.sin(a)) for a in np.linspace(0.39, 6.67, 9)[:-1]], c * 0.8, ink, True)
    line(d, [(w * 0.1, -h * 0.47), (w * 0.1, -h * 0.3), (w * 0.48, -h * 0.3)], c * 0.6, ink)
    if title:
        d.text(W.G, title, h * 0.055, (w * 0.29, -h * 0.37, 0.0016), depth=0, color=ink)
        d.text(W.G, "HARROW  CORRIN YARDS", h * 0.028, (w * 0.29, -h * 0.435, 0.0016), depth=0, color=ink)
    m.merge(d, at, rot)


def plan_table(m, kind=0, title="", blue=False):
    """Sloped drawing table 2.0 x 1.1 with a sheet on it, a straight edge, a lamp and a stool. Work from +Z."""
    for x in (-0.8, 0.8):
        m.box("steel_dark", (0.07, 0.9, 0.6), (x, 0.45, 0), bevel=0)
        m.box("steel_dark", (0.09, 0.05, 0.9), (x, 0.025, 0), bevel=0)
    t, c = rx(16), np.array([0, 0.98, 0])
    m.box("timber_pale", (2.0, 0.05, 1.1), c, t, bevel=0.008)
    m.box("timber_dark", (2.0, 0.05, 0.04), c + t @ np.array([0, 0.035, 0.54]), t, bevel=0)
    flat = t @ rx(-90)
    drawing(m, c + t @ np.array([-0.05, 0.027, -0.02]), flat, 1.5, 0.94, kind, title, blue)
    m.box("timber", (1.9, 0.008, 0.06), c + t @ np.array([0, 0.034, 0.2]), t, bevel=0, color=1.2)
    m.box(W.G, (0.16, 0.012, 0.02), c + t @ np.array([0.85, 0.035, 0.0]), t @ ry(70), bevel=0, color="#D9B23A")
    m.tube("steel_dark", [(-0.95, 1.1, -0.5), (-0.95, 1.55, -0.6), (-0.6, 1.72, -0.2)], 0.014, seg=5)
    m.lathe("green", [(0.11, 0), (0.05, 0.1), (0, 0.11)], (-0.58, 1.64, -0.18), rx(-10), seg=10, color=1.5)
    m.sphere("lamp_warm", 0.035, (-0.58, 1.665, -0.18), 8, 5)
    m.collide((2.0, 1.15, 1.0), (0, 0.57, 0))
    b = Mesh()
    W.stool(b, "#4A3526", 0.68)
    m.merge(b, (0.15, 0, 0.95))


def plan_chest(m, n=1):
    """Wide flat drawers for drawings, 1.3 m, back at z = 0, with rolls lying on top."""
    for i in range(n):
        x = 1.32 * (i - (n - 1) / 2)
        m.box("timber_dark", (1.3, 0.95, 0.9), (x, 0.475, 0.45), bevel=0, color=1.1)
        for k in range(7):
            m.box("timber", (1.2, 0.105, 0.02), (x, 0.13 + 0.12 * k, 0.905), bevel=0, color=0.85)
            for s in (-0.35, 0.35):
                m.box("gold_foil", (0.09, 0.02, 0.02), (x + s, 0.13 + 0.12 * k, 0.92), bevel=0)
        for k in range(4):
            m.rod(W.G, (x - 0.5 + 0.05 * k, 0.99 + 0.06 * (k == 3), 0.25 + 0.11 * (k % 3) + 0.05 * (k == 3)), (x + 0.45, 0.99 + 0.06 * (k == 3), 0.27 + 0.12 * (k % 3) + 0.05 * (k == 3)), 0.035, seg=8, color=(PAPER, "#5F7F9A", PAPER)[k % 3])
    m.collide((1.32 * n, 1.0, 0.95), (0, 0.5, 0.47))


def safe(m, w=0.95, h=1.35, d=0.8):
    """Iron safe with a wheel and a dial, back at z = 0."""
    for x in (-w * 0.38, w * 0.38):
        for z in (0.14, d - 0.14):
            m.cyl("steel_dark", 0.05, 0.08, (x, 0, z), seg=8)
    m.box("green", (w, h - 0.08, d - 0.04), (0, h / 2 + 0.04, d / 2 - 0.02), bevel=0.02, color=0.7)
    m.box("green", (w - 0.14, h - 0.24, 0.04), (0, h / 2 + 0.04, d - 0.01), bevel=0.012, color=0.9)
    m.box("gold_foil", (w - 0.24, 0.012, 0.004), (0, h - 0.2, d + 0.012), bevel=0).box("gold_foil", (w - 0.24, 0.012, 0.004), (0, 0.24, d + 0.012), bevel=0)
    H.valve(m, (-0.08, h * 0.5, d + 0.1), 0.14, "steel_bright", 3)
    m.cyl("steel_bright", 0.05, 0.03, (0.2, h * 0.56, d + 0.01), rx(90), seg=14)
    m.cyl("black", 0.03, 0.04, (0.2, h * 0.56, d + 0.01), rx(90), seg=10)
    for y in (0.35, h - 0.3):
        m.rod("steel_dark", (w / 2 - 0.04, y - 0.09, d + 0.02), (w / 2 - 0.04, y + 0.09, d + 0.02), 0.025, seg=8)
    m.text("gold_foil", "HARROW", 0.06, (0, h - 0.31, d + 0.011), depth=0.002, track=0.3)
    m.collide((w, h, d + 0.05), (0, h / 2, d / 2))


def freighter(m, s=1.0):
    """Model of a long freighter, 1.7 m, nose to -X, on two stands: bridge, nine holds, four engines."""
    m.box("timber_dark", (1.5, 0.04, 0.3), (0, 0.02, 0), bevel=0.006)
    for x in (-0.5, 0.5):
        m.rod("gold_foil", (x, 0.04, 0), (x, 0.2, 0), 0.012, seg=7)
    y = 0.3
    m.box("steel_dark", (1.4, 0.05, 0.06), (0.05, y, 0), bevel=0)
    for i in range(9):
        m.box("yellow" if i != 8 else "rust", (0.108, 0.17, 0.2), (-0.5 + 0.118 * i, y, 0), bevel=0.008, color=W.YEL if i != 8 else 1.0)
        m.box("steel_dark", (0.012, 0.19, 0.22), (-0.441 + 0.118 * i, y, 0), bevel=0)
    m.box(W.G, (0.16, 0.15, 0.17), (-0.66, y + 0.01, 0), bevel=0.02, color="#8F8E88")
    m.box(W.G, (0.08, 0.07, 0.14), (-0.64, y + 0.115, 0), bevel=0.008, color="#8F8E88")
    m.box("glass_dark", (0.005, 0.03, 0.12), (-0.682, y + 0.12, 0), bevel=0)
    m.box(W.G, (0.16, 0.22, 0.24), (0.62, y, 0), bevel=0.02, color="#55595D")
    for a in (-1, 1):
        for b in (-1, 1):
            m.lathe("steel", [(0.03, 0), (0.05, 0.09), (0.042, 0.09), (0.02, 0.01)], (0.7, y + 0.055 * a, 0.06 * b), rz(-90), seg=10)


def hard_hat(m, color="#D9B23A", stickers=0):
    """Hat on its hook: brim, crown with a ridge, and the years' stickers all over it. The hook is at the origin, the crown towards +Z."""
    d = Mesh()
    prof = [(0.155, 0), (0.15, 0.01), (0.132, 0.012), (0.125, 0.07), (0.095, 0.125), (0.045, 0.15), (0, 0.155)]
    d.lathe(W.G, prof, seg=16, color=color, crease=50)
    d.lathe(W.G, [(0, 0.1), (0.12, 0.012), (0.155, 0)], seg=12, color="#2B2622")
    d.box(W.G, (0.02, 0.016, 0.2), (0, 0.148, 0), bevel=0.006, color=color)
    d.box(W.G, (0.16, 0.008, 0.09), (0, 0.004, 0.155), rx(8), bevel=0, color=color)
    g = np.random.default_rng(30)
    cols = ("#A8392B", "#EFE6D0", "#3F6B58", "#2F4A66", "#C8552A", "#26302E", "#E0D060")
    for i in range(stickers):
        a, e = 2.4 * i + 0.3 * g.random(), math.radians((8, 30, 52)[i % 3] + 6 * g.random())
        n = np.array([math.cos(a) * math.cos(e), math.sin(e), math.sin(a) * math.cos(e)])
        r = np.interp(math.degrees(e), [0, 15, 30, 45, 60], [0.134, 0.131, 0.137, 0.143, 0.147])
        up = np.cross(np.cross(n, [0, 1, 0]), n)
        up /= np.linalg.norm(up)
        q = np.column_stack([np.cross(n, up), n, up]) @ ry(50 * (g.random() - 0.5))
        at = n * r * np.array([1, 1, 1])
        if i % 3:
            d.box(W.G, (0.05, 0.003, 0.034), at, q, bevel=0, color=cols[i % 7])
            d.box(W.G, (0.036, 0.004, 0.008), at, q, bevel=0, color=cols[(i + 1) % 7])
        else:
            d.cyl(W.G, 0.022, 0.003, at, q, seg=9, color=cols[i % 7])
            d.cyl(W.G, 0.012, 0.004, at, q, seg=7, color=cols[(i + 3) % 7])
    m.rod("gold_foil", (0, 0, 0), (0, 0.02, 0.07), 0.008, seg=5)
    m.merge(d, (0, -0.06, 0.05), rx(68))


def ground(p):
    m = Mesh()
    # front hall: the counter with its glass, the clerk's window in it, and the way past on the east
    cz, e = -13.5, 33.2
    a = X0 + 0.15
    m.box("timber_dark", (e - a, 1.0, 0.5), ((a + e) / 2, F + 0.5, cz), bevel=0, color=1.15)
    for i in range(12):
        m.box("timber", (0.68, 0.72, 0.03), (a + 0.42 + 0.83 * i, F + 0.54, cz + 0.26), bevel=0, color=0.75)
    m.box("timber", (e - a + 0.1, 0.06, 0.76), ((a + e) / 2 + 0.05, F + 1.03, cz), bevel=0, color=0.95)
    m.box("timber_dark", (0.16, 1.05, -BACK + cz - 0.15), (e - 0.05, F + 0.525, (BACK + 0.15 + cz) / 2), bevel=0, color=1.15)
    m.collide((e - a, 1.06, 0.7), ((a + e) / 2, F + 0.53, cz)).collide((0.2, 2.3, -BACK + cz), (e - 0.05, F + 1.15, (BACK + cz) / 2))
    top = F + 1.06
    for x0, x1 in ((a, 27.2), (28.6, 29.2), (31.4, e)):      # glass between the two windows that people talk through
        m.box("glass_hall", (x1 - x0, 1.1, 0.012), ((x0 + x1) / 2, top + 0.55, cz), bevel=0)
        m.collide((x1 - x0, 1.26, 0.08), ((x0 + x1) / 2, top + 0.63, cz))
    for x in (a + 0.03, 27.2, 28.6, 29.2, 31.4, e):
        m.box("timber_dark", (0.07, 1.16, 0.09), (x, top + 0.58, cz), bevel=0, color=1.1)
    m.box("timber_dark", (e - a + 0.06, 0.12, 0.14), ((a + e) / 2 + 0.03, top + 1.2, cz), bevel=0, color=1.1)
    m.box("glass_hall", (0.012, 1.1, -BACK + cz - 0.2), (e - 0.05, top + 0.55, (BACK + cz) / 2), bevel=0)
    m.box("timber_dark", (0.09, 0.12, -BACK + cz - 0.1), (e - 0.05, top + 1.2, (BACK + cz) / 2), bevel=0, color=1.1)
    for x, t in ((27.9, "CLERK"), (30.3, "MANIFESTS")):
        m.box("black", (1.3, 0.24, 0.05), (x, top + 1.4, cz), bevel=0)
        m.text(W.G, t, 0.12, (x, top + 1.34, cz + 0.027), depth=0, color="#D9B23A", track=0.15)
    # the public screen for manifests, and a bell nobody answers
    m.box("steel_dark", (0.66, 0.05, 0.3), (30.3, top + 0.025, cz + 0.1), bevel=0)
    VG.screen(m, (30.3, top + 0.3, cz + 0.16), rx(-14), 0.64, 0.46, "MANIFESTS", ["SLOW LORRY  PLATE", "PAD 2  ORE  24 T", "PAD 3  EMPTY", "BAY 7  STEEL  60 T"], "#F2B25A")
    p.point("term_manifest", "terminal", (30.3, F, cz + 1.15), 1.8, label="Cargo manifest")
    m.cyl("gold_foil", 0.05, 0.045, (28.4, top, cz + 0.2), seg=12, r2=0.02)
    W.papers(m, (27.6, top, cz + 0.1), 5, 4)
    W.papers(m, (32.3, top, cz + 0.1), 12, -6, "#E0C9A0")
    # clerks: two desks, a rack of stamped forms
    for i, x in enumerate((28.2, 31.2)):
        W.turned(m, (x, F, -15.3), 0, W.table, 1.5, 0.7, "timber")
        W.turned(m, (x, F, -16.05), 0, W.chair, "#4A3526", True)
        W.papers(m, (x - 0.4, F + 0.76, -15.3), 6 + 4 * i, 5, seed=i)
        W.papers(m, (x + 0.1, F + 0.76, -15.25), 2, -4, "#E0B8A8", seed=i + 4)
        VG.place(m, "desk_lamp", (x + 0.55, F + 0.76, -15.2), 200, ("#2F5A4A", "#8E2F22")[i])
        W.mug(m, (x + 0.35, F + 0.76, -15.5), 40, "#C9C2B4")
    m.box("timber_dark", (2.6, 1.0, 0.22), (29.8, F + 2.2, BACK + 0.26), bevel=0, color=1.1)
    for i in range(7):
        for j in range(3):
            m.box(W.G, (0.3, 0.26, 0.02), (28.7 + 0.366 * i, F + 1.88 + 0.32 * j, BACK + 0.366), bevel=0, color="#1F1813")
            if (i * 3 + j * 5) % 7:
                m.box(W.G, (0.24, 0.05 + 0.03 * ((i + j) % 4), 0.03), (28.7 + 0.366 * i, F + 1.79 + 0.32 * j, BACK + 0.375), bevel=0, color=(W.CREAM, "#E0B8A8", "#B9C4B0")[(i + j) % 3])
    # people wait here
    W.turned(m, (26.4, F, Z1 - 0.42), 180, W.pew, 3.6, 0.75)
    W.heater(m, (35.3, F, Z1 - 0.15), 180, 2.2)
    W.plant_pot(m, (33.0, F, Z1 - 0.5), 21, 2.2, "#4C5A66")
    # pay window: a grille, a ledge and a hatch left half up
    wx = PAY - 0.15
    m.box("timber", (0.36, 0.05, 1.3), (wx - 0.1, F + 1.03, -11.7), bevel=0)
    for s in (-1, 1):
        m.box("timber_dark", (0.42, 0.95, 0.1), (PAY, F + 1.46, -11.7 + s * 0.6), bevel=0, color=1.2)
    m.box("timber_dark", (0.42, 0.1, 1.3), (PAY, F + 1.88, -11.7), bevel=0, color=1.2)
    m.box("timber", (0.05, 0.34, 1.08), (PAY, F + 1.66, -11.7), bevel=0, color=0.9)
    m.box("gold_foil", (0.03, 0.03, 0.3), (PAY - 0.04, F + 1.53, -11.7), bevel=0)
    m.collide((0.3, 0.75, 1.1), (PAY, F + 1.43, -11.7))
    m.box("black", (0.05, 0.3, 1.2), (wx - 0.025, F + 2.2, -11.7), bevel=0)
    m.text(W.G, "PAY", 0.18, (wx - 0.052, F + 2.11, -11.7), ry(-90), 0, color="#D9B23A", track=0.3)
    W.notices(m, (wx, F + 1.7, -13.7), -90, [("harrow", "h_safety"), ("drudge", "scales"), ("harrow", "h_breaker"), ("harrow", "h_oreboat")], 0.62, 1.0, 2)
    # the week's steel, chalked up
    m.box(W.G, (1.5, 1.2, 0.03), (34.2, F + 2.0, BACK + 0.165), bevel=0, color="#26302E")
    m.text(W.G, "STEEL THIS WEEK", 0.1, (34.2, F + 2.42, BACK + 0.182), depth=0, font=W.HAND, color=W.CREAM)
    for k, (t, v) in enumerate((("plate", "31"), ("bar", "28"), ("scrap", "9"))):
        m.text(W.G, t, 0.1, (33.65, F + 2.16 - 0.22 * k, BACK + 0.182), depth=0, font=W.HAND, color=W.CREAM, align="l")
        m.text(W.G, v, 0.1, (34.75, F + 2.16 - 0.22 * k, BACK + 0.182), depth=0, font=W.HAND, color="#E0C070", align="r")
    VG.place(m, "clock", (31.0, F + 2.75, Z1 - 0.16), 180, "#26302E", 2.2)
    for x in (26.6, 30.4, 36.2):
        for z in (-11.2, -15.3):
            if (x, z) != (36.2, -11.2):
                W.pendant(m, (x, UP - 0.28, z), 0.75, "#26302E")
    for x, z in ((26.6, -12.0), (31.5, -12.0), (29.7, -15.4), (36.3, -13.6)):
        p.light((x, UP - 1.35, z), WARM, 3.0, 7.5, far=60)
    W.keep(p, "office_hall", m, far=70)

    # pay office
    m = Mesh()
    W.turned(m, (40.3, F, -11.7), -90, W.table, 1.7, 0.75, "timber")
    W.turned(m, (41.1, F, -11.7), -90, W.chair, "#4A3526", True)
    for i, (z, c, t) in enumerate(((-12.1, "#7E2A20", "PAY: OFFICE"), (-11.45, "#26302E", "PAY: BANK"))):     # two books that ought to agree
        m.box(W.G, (0.34, 0.05, 0.26), (40.35, F + 0.785, z), ry(6 * i), bevel=0.006, color=c)
        m.text(W.G, t, 0.03, (40.35, F + 0.8115, z), ry(-90 + 6 * i) @ rx(-90), 0, color=W.CREAM)
    W.turned(m, (50.85, F, -10.3), -90, safe, 1.1, 1.5, 0.8)
    W.turned(m, (50.85, F, -12.6), -90, W.cabinet, ("PAY A-K", "PAY L-Z"), ("#4E5A50",))
    m.box("timber_dark", (1.9, 1.3, 0.26), (43.2, F + 1.75, LOW + 0.28), bevel=0, color=1.1)       # pigeonholes of pay packets
    for i in range(9):
        for j in range(6):
            m.box(W.G, (0.17, 0.17, 0.02), (42.4 + 0.2 * i, F + 1.25 + 0.2 * j, LOW + 0.405), bevel=0, color="#C9B98E" if (i * 5 + j * 3) % 7 else "#1F1813")
    W.turned(m, (43.2, F, LOW + 0.5), 0, W.table, 1.9, 0.5)
    for i in range(6):
        m.cyl("gold_foil" if i % 2 else "steel_bright", 0.03, 0.02 + 0.012 * (i % 4), (42.6 + 0.09 * i, F + 0.76, LOW + 0.55), seg=8)
    VG.place(m, "balance", (43.7, F + 0.76, LOW + 0.5), 0)
    W.turned(m, (45.6, F, -10.9), 0, W.table, 1.9, 0.9)
    W.turned(m, (45.6, F, -11.7), 0, W.chair, "#4A3526")
    W.turned(m, (45.3, F, -10.05), 180, W.chair, "#4A3526")
    W.papers(m, (45.2, F + 0.76, -10.9), 16, 8)
    W.papers(m, (46.0, F + 0.76, -10.95), 7, -12, "#E0C9A0", 3)
    for x in (42.2, 46.8):
        W.pendant(m, (x, UP - 0.28, -11.7), 0.75, "#26302E")
        p.light((x, UP - 1.35, -11.7), WARM, 2.7, 7, far=50)
    W.keep(p, "office_pay", m, far=50)

    # drawing office
    m = Mesh()
    for i, (x, z, k, t) in enumerate(((27.0, -25.3, 0, "SLOW LORRY"), (31.5, -25.3, 1, "DRUDGE"), (36.0, -25.3, 0, "HULL 212"), (29.2, -21.4, 1, "DRUDGE ARM"))):
        W.turned(m, (x, F, z), 0, plan_table, k, t, i == 2)
    W.turned(m, (35.6, F, -21.2), 0, W.table, 3.2, 1.3, "timber", h=0.9)
    drawing(m, (35.3, F + 0.904, -21.2), rx(-90), 2.3, 1.1, 0, "SLIP 2")
    drawing(m, (36.5, F + 0.908, -21.05), ry(14) @ rx(-90), 0.9, 0.6, 1, "", False)
    W.mug(m, (34.3, F + 0.9, -20.8), 30, "#C9C2B4")
    W.turned(m, (29.6, F, BACK - 0.15), 180, plan_chest, 3)
    m.box("timber_dark", (5.9, 2.0, 0.04), (30.0, F + 2.5, BACK - 0.17), bevel=0, color=1.1)
    drawing(m, (30.0, F + 2.5, BACK - 0.195), ry(180), 5.7, 1.85, 0, "SLOW LORRY")
    m.box("timber_dark", (0.04, 1.35, 2.9), (MID - 0.17, F + 2.1, -20.8), bevel=0, color=1.1)
    drawing(m, (MID - 0.195, F + 2.1, -20.8), ry(-90), 2.75, 1.22, 1, "DRUDGE  GENERAL", False)
    half = Mesh()            # the half model of a hull, screwed to a board
    half.box("timber_dark", (1.9, 0.5, 0.03), (0, 0, 0.015), bevel=0)
    half.box("timber_pale", (1.5, 0.24, 0.12), (0.0, 0, 0.09), bevel=0.05, color=1.1)
    half.box("timber_pale", (0.3, 0.16, 0.1), (-0.55, 0.16, 0.08), bevel=0.03, color=1.1)
    m.merge(half, (X0 + 0.15, F + 2.2, -22.8), ry(90))
    W.turned(m, (X0 + 0.15, F, -18.3), 90, W.cabinet, ("SHIPS A-K", "SHIPS L-Z", "SLIPS"), ("#4E5A50",))
    b = Mesh()               # rolls standing in a bin
    b.lathe("steel_dark", [(0.2, 0), (0.24, 0.6), (0.225, 0.6), (0.19, 0.02), (0, 0.02)], seg=12)
    for k in range(7):
        b.rod(W.G, (0.1 * math.cos(k), 0.05, 0.1 * math.sin(k)), (0.15 * math.cos(k), 0.9 + 0.06 * (k % 3), 0.15 * math.sin(k)), 0.03, seg=7, color=(PAPER, "#5F7F9A")[k % 2])
    b.collide((0.5, 0.9, 0.5), (0, 0.45, 0))
    m.merge(b, (40.3, F, -18.0))
    for x, z in ((28.0, -24.2), (33.0, -24.2), (37.6, -24.2), (28.2, -19.8), (34.8, -20.2)):
        W.pendant(m, (x, UP - 0.28, z), 0.8, "#26302E", 0.3)
        p.light((x, UP - 1.4, z), "#FFD9AC", 2.9, 7.5, far=60)
    W.keep(p, "office_drawings", m, far=70)

    # stair hall
    m = Mesh()
    m.box("timber", (0.03, 0.12, 2.4), (X1 - 0.165, F + 1.75, -18.6), bevel=0)
    for i in range(6):
        b = Mesh()
        hard_hat(b, ("#D9B23A", "#D9B23A", "#EFE6D0", "#A8392B")[i % 4], 0)
        m.merge(b, (X1 - 0.18, F + 1.77, -17.65 - 0.38 * i), ry(-90))
    W.turned(m, (X1 - 0.45, F, -18.6), -90, W.pew, 2.4, 0.75)
    m.text(W.G, "HATS ON PAST THIS DOOR", 0.11, (47.2, F + 2.6, Z0 + 0.156), depth=0, color="#8E2F22")
    m.box(W.G, (0.3, 0.5, 0.16), (45.4, F + 1.45, Z0 + 0.24), bevel=0.01, color="#3F4A48")     # clock for the cards, and the cards
    m.cyl("paint_white", 0.11, 0.01, (45.4, F + 1.55, Z0 + 0.32), rx(90), seg=18)
    m.box("black", (0.008, 0.08, 0.004), (45.4, F + 1.585, Z0 + 0.332), bevel=0).box("black", (0.06, 0.008, 0.004), (45.425, F + 1.55, Z0 + 0.332), bevel=0)
    m.box("steel_dark", (0.9, 1.0, 0.04), (44.5, F + 1.7, Z0 + 0.17), bevel=0)
    for i in range(6):
        for j in range(6):
            m.box(W.G, (0.11, 0.11, 0.01), (44.14 + 0.144 * i, F + 1.29 + 0.16 * j, Z0 + 0.195), bevel=0, color=("#E0C9A0", W.CREAM)[(i * j) % 2])
    # plates cut for testing, each with the number of the melt it came from, and overalls for visitors
    W.turned(m, (47.3, F, -20.6), 90, W.table, 2.6, 1.0, "steel")
    for i in range(7):
        x, z = 47.05 + 0.5 * (i % 2), -21.6 + 0.33 * i
        m.box(("steel", "rust", "steel_dark", "plate_rust")[i % 4], (0.34, 0.03 + 0.02 * (i % 3), 0.24), (x, F + 0.79, z), ry(12 * (i % 3) - 10), bevel=0)
        m.text(W.G, str(4410 + 13 * i), 0.06, (x, F + 0.777 + 0.03 + 0.01 * (i % 3) + 0.001, z + 0.02), ry(12 * (i % 3) - 10) @ rx(-90), 0, color=W.CREAM)
    m.box("timber", (1.9, 0.12, 0.03), (49.7, F + 1.8, LOW - 0.165), bevel=0)
    for i, c in enumerate(("#C8552A", "#C8552A", "#8A7432")):
        VG.place(m, "jacket", (49.05 + 0.65 * i, F + 1.74, LOW - 0.18), 180, c)
    W.heater(m, (X1 - 0.15, F, -25.4), -90, 1.6)
    p.put("hp_extinguisher", (49.4, F, Z0 + 0.35))
    W.picture(m, (43.2, F + 2.0, LOW - 0.15), 180, 1.3, 0.8, 1)
    W.picture(m, (45.0, F + 2.0, LOW - 0.15), 180, 0.8, 0.56, 0)
    for x, z in ((46.8, -16.4), (46.8, -24.6)):
        W.pendant(m, (x, UP - 0.28, z), 0.75, "#26302E")
        p.light((x, UP - 1.35, z), WARM, 3.0, 8, far=60)
    W.keep(p, "office_stairs", m, far=60)


def upstairs(p):
    m = Mesh()
    a = X0 + 0.15
    # Gunnar Beale's room: a desk from which he can see all three slips without getting up
    m.box("cloth", (6.5, 0.012, 4.2), (32.0, UP + 0.006, -23.6), bevel=0, color="#4A2A24")
    m.box("cloth", (6.1, 0.006, 3.8), (32.0, UP + 0.014, -23.6), bevel=0, color="#6B4A38")
    m.box("timber_dark", (2.4, 0.06, 1.1), (32.0, UP + 0.76, -23.2), bevel=0.01, color=1.2)
    for s in (-1, 1):
        m.box("timber_dark", (0.55, 0.72, 0.95), (32.0 + s * 0.85, UP + 0.37, -23.2), bevel=0, color=1.05)
        for k in range(3):
            m.box("timber", (0.46, 0.2, 0.02), (32.0 + s * 0.85, UP + 0.14 + 0.23 * k, -23.68), bevel=0, color=0.7)
            m.box("gold_foil", (0.12, 0.02, 0.02), (32.0 + s * 0.85, UP + 0.16 + 0.23 * k, -23.7), bevel=0)
    m.box("timber_dark", (1.3, 0.5, 0.03), (32.0, UP + 0.47, -22.76), bevel=0, color=1.05)
    m.collide((2.4, 0.8, 1.1), (32.0, UP + 0.4, -23.2))
    W.turned(m, (32.0, UP, -24.3), 0, W.armchair)
    for x, r in ((31.2, 176), (32.9, 190)):
        W.turned(m, (x, UP, -21.9), r, W.chair, "#4A3526", True)
    y = UP + 0.79
    W.papers(m, (31.2, y, -23.1), 11, 6), W.papers(m, (31.55, y, -23.0), 3, -12, "#E0B8A8", 2)
    VG.place(m, "desk_lamp", (32.9, y, -23.4), -20, "#2F5A4A", 1.2)
    W.mug(m, (32.5, y, -23.5), 10, "#D9B23A")
    m.box("black", (0.22, 0.07, 0.2), (31.1, y + 0.035, -23.5), bevel=0.02)
    m.tube("black", [(31.0, y + 0.1, -23.5), (31.0, y + 0.14, -23.5), (31.2, y + 0.14, -23.5), (31.2, y + 0.1, -23.5)], 0.022, seg=6)
    for s in (-1, 1):                          # his ear defenders, off for once
        m.cyl("red", 0.045, 0.035, (32.25 + s * 0.06, y + 0.045, -22.95), rz(90 * s), seg=10)
    m.tube("black", [(32.19, y + 0.05, -22.95), (32.18, y + 0.05, -23.05), (32.25, y + 0.05, -23.1), (32.32, y + 0.05, -23.05), (32.31, y + 0.05, -22.95)], 0.008, seg=5)
    # a model of the yard on a table of its own: three slips, the gantry and what stands under it
    W.turned(m, (37.8, UP, -22.6), 0, W.table, 2.6, 1.5, "timber", h=0.8)
    m.box(W.G, (2.5, 0.03, 1.4), (37.8, UP + 0.815, -22.6), bevel=0, color="#77736B")
    for i, x in enumerate((-0.85, 0.0, 0.85)):
        w = (0.42, 0.62, 0.42)[i]
        m.box(W.G, (w, 0.02, 1.1), (37.8 + x, UP + 0.84, -22.65), bevel=0, color="#55524C")
        for k in range(7):
            z = -23.1 + 0.15 * k
            if i != 2 or k < 4:
                m.box("yellow" if i == 1 else "rust", (w * 0.55, (0.1, 0.16, 0.08)[i], 0.02 if k < 5 else 0.1), (37.8 + x, UP + 0.85 + (0.05, 0.08, 0.04)[i], z), bevel=0)
        for s in (-1, 1):
            m.box("yellow", (0.02, 0.3, 0.1), (37.8 + x + s * w / 2, UP + 1.0, -22.5), bevel=0, color=W.YEL)
        m.box("yellow", (w + 0.1, 0.03, 0.06), (37.8 + x, UP + 1.15, -22.5), bevel=0, color=W.YEL)
    for x, z, c in ((-0.9, 0.6, "#8A4B32"), (-0.35, 0.62, "#664A3D"), (0.35, 0.62, "#8A7432"), (0.9, 0.6, "#4B5A66")):
        m.box(W.G, (0.34, 0.08, 0.1), (37.8 + x, UP + 0.87, -22.6 + z), bevel=0, color=c)
    # under the long window: a shelf with glasses for looking, furnace glass, and the model
    m.box("timber_dark", (13.6, 0.05, 0.4), (32.2, UP + 0.72, Z0 + 0.36), bevel=0, color=1.2)
    for i in range(6):
        m.box("timber_dark", (0.06, 0.7, 0.34), (25.7 + 2.6 * i, UP + 0.35, Z0 + 0.34), bevel=0)
    m.collide((13.6, 0.75, 0.42), (32.2, UP + 0.37, Z0 + 0.36))
    for s in (-1, 1):
        m.rod("black", (35.4 + s * 0.045, UP + 0.8, Z0 + 0.26), (35.4 + s * 0.045, UP + 0.8, Z0 + 0.48), 0.035, seg=9)
    m.box(W.G, (0.3, 0.05, 0.2), (28.6, UP + 0.77, Z0 + 0.35), ry(12), bevel=0, color="#7E2A20")
    b = Mesh()
    freighter(b)
    m.box("timber_dark", (2.1, 0.85, 0.6), (38.6, UP + 0.425, BACK - 0.47), bevel=0, color=1.1)
    for i in range(3):
        m.box("timber", (0.62, 0.68, 0.02), (37.95 + 0.66 * i, UP + 0.45, BACK - 0.78), bevel=0, color=0.75)
    m.collide((2.1, 0.9, 0.62), (38.6, UP + 0.45, BACK - 0.47))
    m.merge(b, (38.6, UP + 0.85, BACK - 0.45), ry(180))
    W.turned(m, (36.0, UP, BACK - 0.15), 180, safe, 1.0, 1.5, 0.8)
    W.turned(m, (33.2, UP, BACK - 0.15), 180, W.cabinet, ("SLIP 1", "SLIP 2", "SLIP 3", "STAFF"), ("#4E5A50",))
    drawing(m, (33.2, UP + 2.3, BACK - 0.153), ry(180), 2.2, 1.1, 0, "SLOW LORRY")
    # what stands on each slip, and for how long
    m.box(W.G, (0.04, 1.5, 2.6), (a + 0.02, UP + 2.0, -22.9), bevel=0, color="#26302E")
    for k, (t, c) in enumerate((("SLIP 1   hull 212   ribs", W.CREAM), ("SLIP 2   hull 209   plate", W.CREAM), ("SLIP 3   breaking", "#E0907A"), ("FURNACE 2   relining", "#E0C070"))):
        m.text(W.G, t, 0.13, (a + 0.042, UP + 2.42 - 0.3 * k, -21.75), ry(90), 0, font=W.HAND, color=c, align="l")
    W.turned(m, (26.4, UP, -19.2), 130, W.armchair)
    W.turned(m, (24.6, UP, -18.2), 90, W.table, 0.8, 0.6, h=0.5)
    VG.place(m, "teapot", (24.6, UP + 0.5, -18.2), 30, "#2F5A5C")
    for i, x in enumerate((28.4, 29.7, 30.7)):
        W.picture(m, (x, UP + 1.95, BACK - 0.15), 180, (1.0, 0.5, 0.5)[i], (0.7, 0.62, 0.62)[i], (0, 3, 2)[i])
    # the hat, on a brass hook by the door where he can reach it without looking
    m.box("timber_dark", (0.03, 0.3, 0.9), (MID - 0.165, UP + 1.78, -23.6), bevel=0, color=1.2)
    b = Mesh()
    hard_hat(b, "#D9B23A", 30)
    m.merge(b, (MID - 0.18, UP + 1.82, -23.45), ry(-90), 1.1)
    for x, z in ((27.5, -24.0), (32.0, -21.4), (36.8, -24.0)):
        W.pendant(m, (x, TOP, z), 0.85, "#26302E", 0.28)
        p.light((x, TOP - 1.15, z), WARM, 3.0, 8, far=80)
    W.keep(p, "office_beale", m, far=70)

    # filing room. What Rukhsana is looking for is in WEATHER
    m = Mesh()
    W.turned(m, (X1 - 0.15, UP, -12.2), -90, W.cabinet, ("STEEL", "SHIPS", "LAND", "WATER", "WEATHER", "WIND"), ("#4E5A50", "#4E5A50", "#5A5648"), {(4, 1)})
    W.turned(m, (44.6, UP, Z1 - 0.15), 180, W.cabinet, ("LETTERS", "RENT", "SAFETY", "SAFETY"), ("#5A5648", "#4E5A50"))
    for s, r in ((0, 0), (1, 180)):
        W.turned(m, (45.3, UP, -12.15), r, W.cabinet, (("SCALES 97-130", "SCALES 131-170", "SCALES 171-")[s], "STAFF A-K", "STAFF L-Z", "OLD") if s == 0 else ("DUTY", "TAX", "TAX", "LORRY"), ("#4E5A50",))
    for i in range(7):
        m.box(W.G, (0.38, 0.28, 0.3), (43.7 + 0.45 * i, UP + 1.48, -12.15 + 0.12 * (i % 3 - 1)), ry(9 * (i % 3) - 9), bevel=0, color=("#A07A4E", "#8A6A48", "#B08A5E")[i % 3])
    W.turned(m, (42.2, UP, -14.6), 0, W.table, 1.3, 0.7)
    W.papers(m, (42.1, UP + 0.76, -14.6), 8, 10)
    m.box(W.G, (0.11, 0.012, 0.07), (42.5, UP + 0.766, -14.5), ry(20), bevel=0, color="#A8392B")
    W.turned(m, (42.2, UP, -13.9), 190, W.chair, "#4A3526")
    for x in (43.6, 48.4):
        W.pendant(m, (x, TOP, -13.2), 0.8, "#26302E")
        p.light((x, TOP - 1.1, -13.2), WARM, 2.4, 6.5, far=50)
    W.keep(p, "office_files", m, far=50)

    # landing: the door with the alarm, a bench outside the manager's room
    m = Mesh()
    az = DOOR + 1.15
    m.box("red", (0.1, 0.3, 0.24), (X1 - 0.2, UP + 1.5, az), bevel=0.01)
    m.cyl("lamp_red", 0.025, 0.015, (X1 - 0.25, UP + 1.58, az), rz(90), seg=8)
    m.text(W.G, "ALARM SET AT 2000", 0.07, (X1 - 0.156, UP + 2.55, DOOR), ry(-90), 0, color="#8E2F22")
    m.box("cloth", (4.6, 0.012, 2.2), (47.0, UP + 0.006, -24.2), bevel=0, color="#4A2A24")
    W.turned(m, (47.2, UP, -24.2), 0, W.table, 2.0, 0.7, h=0.6)      # an engine bell that was Harrow's first, on a table for people to wait at
    m.lathe("gold_foil", [(0.06, 0.45), (0.07, 0.36), (0.05, 0.3), (0.09, 0.2), (0.17, 0.0), (0.155, 0.0)], (47.2, UP + 0.6, -24.2), seg=16)
    m.text(W.G, "FIRST BELL CAST HERE", 0.05, (47.2, UP + 0.535, -23.895), depth=0, color=W.CREAM)
    for x in (46.5, 47.9):
        W.turned(m, (x, UP, -23.3), 180, W.chair, "#4A3526", True)
    for i in range(3):
        W.picture(m, (X1 - 0.15, UP + 1.85, -26.6 + 1.3 * i), -90, 0.9, 0.62, (1, 0, 1)[i])
    W.turned(m, (45.4, UP, Z0 + 0.45), 0, W.pew, 2.0, 0.75)
    W.plant_pot(m, (48.6, UP, Z0 + 0.5), 30, 2.4, "#4C5A66")
    W.picture(m, (44.6, UP + 1.9, LOW - 0.75), 180, 1.2, 0.8, 1)
    W.turned(m, (X1 - 0.15, UP, -17.4), -90, W.cabinet, ("KEYS", "FORMS"), ("#4E5A50",))
    for x, z in ((46.4, -25.0), (47.2, -18.4)):
        W.pendant(m, (x, TOP, z), 0.8, "#26302E")
        p.light((x, TOP - 1.1, z), WARM, 2.8, 7.5, far=70)
    W.keep(p, "office_landing", m, far=60)

    # the room where people from the Ring are asked to sit down
    m = Mesh()
    m.box("timber_dark", (6.4, 0.07, 1.5), (31.6, UP + 0.76, -12.9), bevel=0.02, color=1.3)
    for s in (-2.3, 2.3):
        m.box("timber_dark", (0.5, 0.72, 0.9), (31.6 + s, UP + 0.37, -12.9), bevel=0)
    m.collide((6.4, 0.8, 1.5), (31.6, UP + 0.4, -12.9))
    for i in range(5):
        for s in (-1, 1):
            W.turned(m, (29.2 + 1.2 * i, UP, -12.9 + s * 1.1), 180 if s > 0 else 0, W.chair, "#4A3526", True)
        W.papers(m, (29.2 + 1.2 * i, UP + 0.795, -12.45), 2, 180, seed=i)
    W.turned(m, (27.8, UP, -12.9), 90, W.chair, "#7E2A20", True)
    VG.place(m, "teapot", (31.6, UP + 0.795, -12.95), 40, "#2F5A5C")
    for i in range(4):
        W.mug(m, (31.95 + 0.14 * i, UP + 0.795, -12.95 + 0.06 * (i % 2)), 50 * i, W.CREAM)
    for i, x in enumerate((28.0, 30.2, 32.4)):
        W.picture(m, (x, UP + 2.0, BACK + 0.15), 0, 0.8, 1.05, 2, "gold_foil")
    drawing(m, (36.6, UP + 2.0, BACK + 0.155), ry(0), 2.6, 1.3, 0, "SLOW LORRY")
    m.box("cloth", (7.8, 0.012, 4.0), (31.6, UP + 0.006, -12.9), bevel=0, color="#2F3F4A")
    for x in (29.0, 34.4):
        W.pendant(m, (x, TOP, -12.9), 0.9, "#26302E", 0.3)
        p.light((x, TOP - 1.2, -12.9), WARM, 2.8, 7.5, far=70)
    W.keep(p, "office_board", m, far=60)


def rooms(p):
    """Where people are indoors, what the jobs look for, and the light that comes off the walls."""
    for n, (x0, x1, z0, z1, y, h) in enumerate(((X0, PAY, BACK, Z1, F, 3.7), (PAY, X1, LOW, Z1, F, 3.7), (X0, MID, Z0, BACK, F, 3.7), (MID, X1, Z0, LOW, F, 7.7),
                                                (X0, MID, Z0, BACK, UP, 3.7), (MID, X1, LOW - 0.6, Z1, UP, 3.7), (X0, MID, BACK, Z1, UP, 3.7)), 1):
        c, s = ((x0 + x1) / 2, y + h / 2, (z0 + z1) / 2), (x1 - x0, h, z1 - z0)
        p.probe(c, s, "#7C705E", 0.5)
        p.volume(f"interior_office_{n}", "interior", c, s)
    p.volume("interior_office_8", "interior", (PAY + 1.0, F + 1.85, (BACK + LOW) / 2), (2.2, 3.7, LOW - BACK))
    p.volume("harrow_office", "job", ((X0 + PAY) / 2 + 0.9, F + 1.8, (Z0 + Z1) / 2), (MID - X0 - 0.4, 3.6, Z1 - Z0 - 0.4))


def add(p):
    shell(p)
    outside(p)
    ground(p)
    upstairs(p)
    rooms(p)
