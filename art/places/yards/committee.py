"""The committee room of the Hale Works Committee: the yard workers built it themselves, in brick.

One hall under an open roof. People come in from the south; the stage is at the north end with benches before it, the bar runs
along the east wall, and Rukhsana Bell's office is the boarded room in the north-east corner.
"""
import math

import numpy as np

from ..kit.mesh import rx, ry, rz
from ..kits import harrow as H, props_stackhouse as S
from ..kits.props_stackhouse import Mesh
from ..vantry import goods as VG
from . import street_walls as W
from .layout import COMMITTEE, F, WARM

X0, X1, Z0, Z1 = -52.0, -24.0, -33.0, -9.0       # walls, on their middle lines
CX = (X0 + X1) / 2
EAVES, PEAK = F + 4.8, F + 9.4
STAGE = F + 0.6
SX = -43.0                                       # middle of the stage, the benches and the picture
BACK = -31.6                                     # the stage curtain; a store behind it
BX = -28.1                                       # the bar
OX, OZ = -32.5, -26.0                            # the office's west and south walls
RED, GREEN, GOLD, BLUE = "#7E2A20", "#2B4A3A", "#C9A23E", "#2F4A5C"


def shell(p):
    m = Mesh()
    W.slab(m, X0 - 0.25, X1 + 0.25, Z0 - 0.25, Z1 + 0.25, F, "concrete", 0.5, 0.95)
    m.slab("timber", X0 + 0.15, X1 - 0.15, F, F + 0.012, Z0 + 0.15, Z1 - 0.15, bevel=0, color=0.72)
    m.slab("concrete", COMMITTEE[0], COMMITTEE[1], -0.6, 0.0, Z1 + 0.25, -8.0, bevel=0, color=0.5, solid=True)
    W.slab(m, CX - 3.4, CX + 3.4, Z1 + 0.25, -7.9, F, "concrete", 0.62, 0.95)
    front = [(CX, 2.8, 0, 2.9)] + [(x, 1.5, 1.0, 3.5) for x in (-49.2, -45.2, -30.8, -26.8)]
    W.wall(m, "x", X0 - 0.15, X1 + 0.15, Z1, F, EAVES, "brick", "hall", front)
    W.wall(m, "x", X0 - 0.15, X1 + 0.15, Z0, F, EAVES, "hall", "brick", [(-30.0, 1.4, 1.3, 2.6), (-35.0, 1.4, 0, 2.3)])
    sides = [(z, 1.5, 1.7, 3.6) for z in (-27.0, -15.0, -11.0)]
    W.wall(m, "z", Z0 + 0.15, Z1 - 0.15, X0, F, EAVES, "hall", "brick", sides)
    W.wall(m, "z", Z0 + 0.15, Z1 - 0.15, X1, F, EAVES, "brick", "hall", [(-31.0, 1.4, 1.3, 2.6)])
    for z in (Z0, Z1):
        s = 1 if z == Z1 else -1
        W.gable(m, X0 - 0.15, X1 + 0.15, z, EAVES, PEAK, "x")
        W.gable(m, X0 + 0.4, X1 - 0.4, z - s * 0.165, EAVES + 0.02, PEAK - 0.25, "x", "plaster", 0.8, 0.02)
        m.box("timber_dark", (X1 - X0 - 0.3, 0.2, 0.06), (CX, EAVES + 0.02, z - s * 0.17), bevel=0)
        slope = math.atan2(PEAK - EAVES, CX - X0 + 0.15)
        for q in (-1, 1):   # stone along the slope of the gable, standing above the roof
            a, b = np.array([CX + q * (CX - X0 + 0.45), EAVES + 0.02, z]), np.array([CX, PEAK + 0.27, z])
            m.box("concrete", (np.linalg.norm(b - a), 0.2, 0.44), (a + b) / 2, rz(-q * math.degrees(slope)), bevel=0, color=0.72)
        m.box("concrete", (0.7, 0.5, 0.5), (CX, PEAK + 0.35, z), bevel=0.04, color=0.75)
    # buttresses, a plinth and a band of pale brick under the eaves
    for z in (-32.75, -29.0, -25.0, -21.0, -17.0, -13.0, -9.3):
        for x, s in ((X0, -1), (X1, 1)):
            m.box("brick_dark", (0.35, EAVES - 0.4 + 0.6, 0.6), (x + s * 0.3, (EAVES - 0.4 - 0.6) / 2 + 0.05, z), bevel=0, color=1.1)
            m.box("concrete", (0.45, 0.12, 0.7), (x + s * 0.28, EAVES - 0.3, z), bevel=0, color=0.7)
    for x in (-51.3, -47.2, -42.4, -33.6, -28.8, -24.7):
        m.box("brick_dark", (0.6, EAVES + 0.2, 0.16), (x, (EAVES + 0.2) / 2 - 0.1, Z1 + 0.2), bevel=0, color=1.1)
    m.box("concrete", (X1 - X0 + 0.7, 0.24, 0.2), (CX, EAVES, Z1 + 0.22), bevel=0, color=0.72)
    for x0, x1 in ((X0 - 0.2, CX - 1.6), (CX + 1.6, X1 + 0.2)):
        m.slab("concrete", x0, x1, -0.3, F + 0.5, Z1 + 0.1, Z1 + 0.31, bevel=0, color=0.5)
    for u, w, a, b in front[1:]:
        W.window(m, "x", u, Z1, F, w, a, b, mat="timber_dark", bars=3, curtain=None, out=-1)
        m.box("concrete", (w + 0.5, 0.26, 0.12), (u, F + b + 0.16, Z1 + 0.19), bevel=0, color=0.75)
    for z, w, a, b in sides:
        W.window(m, "z", z, X0, F, w, a, b, mat="timber_dark", bars=3, out=1)
    W.window(m, "x", -30.0, Z0, F, 1.4, 1.3, 2.6, mat="timber_dark", out=1)
    W.window(m, "z", -31.0, X1, F, 1.4, 1.3, 2.6, mat="timber_dark", out=-1)
    # a round window high in the front, with the scales in it
    c = (CX, EAVES + 2.35, Z1 + 0.155)
    m.cyl("window_warm", 1.0, 0.03, c, rx(90), seg=28, color=0.9)
    m.lathe("concrete", [(0.98, 0), (1.25, 0), (1.25, 0.12), (0.98, 0.12)], c, rx(90), seg=28, color=0.78)
    scales(m, np.array(c) + [0, 0.02, 0.05], 0.72, "black")
    W.doorway(m, "x", CX, Z1, F, 2.8, 2.9, "timber_dark", 1.2)
    W.doorway(m, "x", -35.0, Z0, F, 1.4, 2.3, "timber_dark", 1.2)

    # roof and the frames that carry it
    over = 0.55
    drop = (PEAK - EAVES) / (CX - X0) * over
    for s in (-1, 1):   # each side is built lying along X and turned
        r = Mesh()
        W.roof(r, *((0.23 - Z1, -0.23 - Z0) if s > 0 else (Z0 + 0.23, Z1 - 0.23)), (CX - X0 + over, EAVES - drop + 0.14), (0, PEAK + 0.14), "blue_grey", 0.62, ribs=1.2, patches=(3, 12) if s > 0 else (7,))
        m.merge(r, (CX, 0, 0), ry(90 * s))
    m.rod("steel_dark", (CX, PEAK + 0.24, Z0 + 0.3), (CX, PEAK + 0.24, Z1 - 0.3), 0.14, seg=8)
    for z in (-29.0, -25.0, -21.0, -17.0, -13.0):
        for s in (-1, 1):
            x = CX + s * (CX - X0 - 0.3)
            m.box("yellow", (0.3, EAVES - F - 0.3, 0.26), (x, (EAVES + F - 0.3) / 2, z), bevel=0, color=W.OLD)
            m.collide((0.3, EAVES - F, 0.26), (x, (EAVES + F) / 2, z))
            m.beam("yellow", (x, EAVES - 0.25, z), (CX, PEAK - 0.35, z), 0.2, 0.26, color=W.OLD)
            m.beam("yellow", (x, EAVES - 1.5, z), (x - s * 2.1, EAVES + 0.36, z), 0.14, color=W.OLD)
            m.beam("steel_dark", (CX + s * 6.5, EAVES + 0.5, z), (CX + s * 3.4, PEAK - 1.5, z), 0.08)
        m.rod("steel_dark", (X0 + 2.1, EAVES + 0.4, z), (X1 - 2.1, EAVES + 0.4, z), 0.035, seg=6)
        m.rod("steel_dark", (CX, EAVES + 0.4, z), (CX, PEAK - 0.4, z), 0.03, seg=6)
    for x in (-48.0, -43.0, -33.0, -28.0):
        m.box("timber_dark", (0.14, 0.2, Z1 - Z0 - 0.4), (x, PEAK - 0.19 - abs(x - CX) * (PEAK - EAVES) / (CX - X0 + 0.15), (Z0 + Z1) / 2), bevel=0)
    # the stove's flue and a bell for meetings on the ridge
    m.rod("steel_dark", (-50.4, F + 3.8, -17.58), (-50.4, PEAK - 1.2, -17.58), 0.12, seg=12)
    m.lathe("steel_dark", [(0, 0), (0.26, 0), (0.05, 0.18), (0, 0.18)], (-50.4, PEAK - 1.1, -17.58), seg=12)
    for s in (-0.45, 0.45):
        m.box("timber_dark", (0.14, 1.5, 0.14), (CX + s, PEAK + 0.8, -12.0), bevel=0)
    m.box("timber_dark", (1.3, 0.14, 0.2), (CX, PEAK + 1.5, -12.0), bevel=0)
    m.prism("blue_grey", [(-0.8, 0), (0.8, 0), (0, -0.5)], 0.9, (CX, PEAK + 1.57, -12.45), rx(90), color=0.7)
    m.lathe("gold_foil", [(0.33, 0), (0.28, 0.1), (0.2, 0.36), (0.1, 0.48), (0, 0.5)], (CX, PEAK + 0.9, -12.0), seg=16)
    m.lathe("black", [(0, 0.3), (0.2, 0.28), (0.31, 0.01)], (CX, PEAK + 0.9, -12.0), seg=16)

    # the office: boards to 3 m with a lid on it
    W.wall(m, "z", Z0 + 0.15, OZ + 0.15, OX, F, F + 3.0, "hall", "hall", [(-27.6, 1.4, 0, 2.3)])
    W.wall(m, "x", OX + 0.15, X1 - 0.15, OZ, F, F + 3.0, "hall", "hall", [(-28.6, 2.2, 1.05, 2.3)])
    W.window(m, "x", -28.6, OZ, F, 2.2, 1.05, 2.3, mat="timber_dark", bars=3, out=-1)
    W.doorway(m, "z", -27.6, OX, F, mat="timber_dark", color=1.2)
    m.slab("timber_dark", OX - 0.25, X1 - 0.15, F + 3.0, F + 3.14, Z0 + 0.15, OZ + 0.25, bevel=0, solid=True)
    W.keep(p, "committee_shell", m)

    s = Mesh()
    W.sign(s, "COMMITTEE ROOM", 0.72, (CX, EAVES + 0.58, Z1 + 0.33), track=0.14, lamps=4, board="#24402F", ink="#EADFBF", pad=0.3)
    W.sign(s, "HALE WORKS COMMITTEE  SINCE 97", 0.17, (CX, F + 3.42, Z1 + 0.16), track=0.12, lamps=0, board="#7E2A20", ink="#EADFBF", pad=0.5)
    W.notices(s, (-40.9, F + 1.55, Z1 + 0.16), 0, [("harrow", "h_meet"), ("drudge", "scales"), ("commons", "band"), ("drudge", "committee")], 0.64, 0.84, 2)
    for x in (CX - 1.9, CX + 1.9):
        H.caged_lamp(s, (x, F + 3.2, Z1 + 0.5))
        s.beam("steel_dark", (x, F + 3.22, Z1 + 0.1), (x, F + 3.22, Z1 + 0.55), 0.04)
    W.slab(s, -36.2, -33.8, -34.6, Z0 - 0.25, F, "concrete", 0.55, 0.95)
    W.slab(s, -36.2, -33.8, -35.6, -34.6, 0.05, "concrete", 0.5, 0.7)
    W.keep(p, "committee_front", s, far=200)
    p.light((CX, F + 3.1, Z1 + 1.5), WARM, 4.0, 9, far=130)
    for x in (-42.0, -34.0):
        p.light((x, EAVES + 1.5, Z1 + 1.9), WARM, 3.2, 8, far=180)
    d = Mesh()      # the big door, made to look like two, slides away whole
    for q in (-1, 1):
        x = q * 0.715
        d.box(W.G, (1.42, 2.94, 0.07), (x, 1.47, 0), bevel=0, color=RED)
        for f in (-1, 1):
            d.box(W.G, (1.1, 0.62, 0.02), (x, 0.5, f * 0.04), bevel=0, color="#8E3428").box(W.G, (1.1, 0.62, 0.02), (x, 1.3, f * 0.04), bevel=0, color="#8E3428")
            d.box("window_warm", (1.0, 0.8, 0.012), (x, 2.25, f * 0.034), bevel=0, color=0.75)
            for k in (-0.17, 0.17):
                d.box("timber_dark", (0.04, 0.8, 0.02), (x + k, 2.25, f * 0.038), bevel=0)
            d.rod("gold_foil", (q * 0.12, 0.9, f * 0.085), (q * 0.12, 1.5, f * 0.085), 0.016, seg=6)
    d.collide((2.84, 2.94, 0.1), (0, 1.47, 0))
    p.moving("door_committee_2", "door", d, (CX, F, Z1), (2.85, 0, 0), 1.3, radius=2.6)
    d = Mesh()
    d.box(W.G, (1.46, 2.34, 0.07), (0, 1.17, 0), bevel=0, color=RED)
    for q in (-1, 1):
        d.box(W.G, (1.2, 0.9, 0.02), (0, 0.65, q * 0.04), bevel=0, color="#8E3428")
        d.rod("gold_foil", (-0.56, 0.95, q * 0.08), (-0.56, 1.3, q * 0.08), 0.015, seg=6)
    d.collide((1.46, 2.34, 0.1), (0, 1.17, 0))
    p.moving("door_committee_1", "door", d, (-35.0, F, Z0), (1.45, 0, 0), 0.9, radius=2.0)


def scales(m, at, s, mat="gold_foil", color=1.0):
    """The Committee's badge: a balance with its pans level."""
    b = Mesh()
    b.box(mat, (0.07, 1.5, 0.03), (0, -0.05, 0), bevel=0, color=color).box(mat, (1.5, 0.07, 0.03), (0, 0.55, 0), bevel=0, color=color)
    b.box(mat, (0.6, 0.08, 0.03), (0, -0.8, 0), bevel=0, color=color)
    b.cyl(mat, 0.1, 0.04, (0, 0.68, -0.02), rx(90), seg=12, color=color)
    for q in (-1, 1):
        for e in (-0.26, 0.26):
            b.beam(mat, (q * 0.7, 0.55, 0), (q * 0.7 + e, -0.1, 0), 0.03, color=color)
        VG.flat(b, mat, [(q * 0.7 - 0.32, -0.1), (q * 0.7 - 0.2, -0.25), (q * 0.7 + 0.2, -0.25), (q * 0.7 + 0.32, -0.1)], 0.03, (0, 0, -0.015), color=color)
    m.merge(b, at, scale=s)


def projector(m, at):
    """Film projector from some liner's cinema: two reels, a lamp house with a chimney, a lens on a ring, all on a wheeled stand. It throws to -Z."""
    b = Mesh()
    for x in (-0.28, 0.28):
        for z in (-0.35, 0.35):
            b.beam("steel_dark", (x * 1.35, 0.06, z * 1.2), (x * 0.8, 1.0, z * 0.8), 0.045)
            b.cyl("rubber", 0.06, 0.04, (x * 1.35 - 0.02, 0.06, z * 1.2), rz(-90), seg=10)
    b.box("steel_dark", (0.6, 0.03, 0.7), (0, 0.45, 0), bevel=0)
    b.box("timber_dark", (0.62, 0.05, 0.85), (0, 1.02, 0), bevel=0)
    b.box(W.G, (0.3, 0.42, 0.5), (0, 1.27, 0.08), bevel=0.02, color="#2F4A44")
    b.box(W.G, (0.32, 0.34, 0.26), (0, 1.25, 0.46), bevel=0.02, color="#26302E")
    b.rod("steel_dark", (0, 1.42, 0.46), (0, 1.66, 0.46), 0.055, seg=10)
    for i in range(4):
        b.box("lamp_amber", (0.004, 0.015, 0.16), (0.162, 1.18 + 0.05 * i, 0.46), bevel=0, color=0.3)
    b.lathe("gold_foil", [(0.0, 0), (0.07, 0), (0.07, 0.08), (0.055, 0.08), (0.055, 0.2), (0.06, 0.2), (0.06, 0.24), (0.045, 0.24), (0, 0.22)], (0, 1.33, -0.16), rx(-90), seg=14)
    b.cyl("screen_lit", 0.042, 0.004, (0, 1.33, -0.386), rx(-90), seg=12, color=0.7)
    for y, z, full in ((1.78, -0.2, 0.9), (1.62, 0.38, 0.4)):
        b.beam("steel_dark", (0.1, 1.4, z * 0.5), (0.1, y, z), 0.035)
        for x in (0.135, 0.185):
            for k in range(5):
                q = rx(72 * k)
                b.beam("steel", np.array([x, y, z]), q @ np.array([0, 0.21, 0]) + [x, y, z], 0.03, 0.006)
            b.lathe("steel", [(0.2, 0), (0.22, 0), (0.22, 0.006), (0.2, 0.006)], (x + 0.003, y, z), rz(90), seg=20)
        b.cyl("black", 0.2 * full, 0.04, (0.18, y, z), rz(90), seg=18)
    b.tube("black", [(0.16, 1.62, -0.3), (0.16, 1.5, -0.14), (0.16, 1.2, -0.12), (0.16, 1.12, 0.05), (0.16, 1.3, 0.3), (0.16, 1.48, 0.42)], 0.006, seg=4)
    b.cyl("gold_foil", 0.05, 0.02, (-0.15, 1.3, 0.05), rz(90), seg=12)
    b.rod("steel_dark", (-0.17, 1.3, 0.05), (-0.17, 1.38, 0.05), 0.01, seg=5)
    for i in range(3):       # cans of film below
        b.cyl("steel", 0.19, 0.045, (0.02 * i, 0.47 + 0.05 * i, 0.02), seg=16)
    b.text(W.G, "TURN THE RING TILL IT'S SHARP", 0.022, (0, 1.03, 0.43), depth=0, color=W.CREAM)
    b.collide((0.75, 1.9, 1.0), (0, 0.95, 0))
    m.merge(b, at)


def hall(p):
    m = Mesh()
    # stage: boards on a frame, a step at its east end, curtain with a store behind
    a, b, front = X0 + 0.15, -36.0, -28.3
    m.slab("timber", a, b, STAGE - 0.04, STAGE, Z0 + 0.15, front, bevel=0, color=0.95)
    m.slab("timber_dark", a, b, F, STAGE - 0.04, front - 0.06, front - 0.02, bevel=0, color=1.1)
    m.slab("timber_dark", b - 0.06, b - 0.02, F, STAGE - 0.04, Z0 + 0.15, front, bevel=0, color=1.1)
    m.slab("yellow", a, b, STAGE - 0.05, STAGE + 0.004, front - 0.05, front + 0.01, bevel=0, color=W.OLD)
    p.collide((b - a, 0.6, front - Z0 - 0.15), ((a + b) / 2, F + 0.3, (front + Z0 + 0.15) / 2))
    m.slab("timber", -38.4, -36.2, F, F + 0.3, front + 0.01, front + 0.42, bevel=0, color=0.9, solid=True)
    fold = lambda u, v, x0, x1: (x0 + (x1 - x0) * u, STAGE + 0.03 + 3.6 * v, BACK + 0.07 * math.sin((x1 - x0) * 11 * u))
    for x0, x1 in ((a + 0.02, -46.2), (-39.8, -37.6)):
        m.sheet("cloth", lambda u, v: fold(u, v, x0, x1), int((x1 - x0) * 9), 1, RED)
    m.sheet("cloth", lambda u, v: fold(u, v, -46.2, -39.8), 30, 1, "#33201C")
    m.sheet("cloth", lambda u, v: (a + (-37.6 - a) * u, STAGE + 3.25 + 0.5 * v - 0.12 * abs(math.sin(math.pi * 7 * u)) * (1 - v), BACK + 0.12), 84, 1, "#8E3428")
    m.rod("timber", (a, STAGE + 3.7, BACK), (-37.4, STAGE + 3.7, BACK), 0.04, seg=7)
    m.box("timber_dark", (0.12, 3.8, 0.12), (-37.5, STAGE + 1.9, BACK), bevel=0)
    # the picture's own square, hung before the curtain
    m.box("timber_dark", (5.5, 0.09, 0.06), (SX, STAGE + 3.5, BACK + 0.24), bevel=0)
    m.box("linen", (5.2, 2.75, 0.012), (SX, STAGE + 2.08, BACK + 0.24), bevel=0, color=1.25)
    m.collide((5.3, 2.85, 0.06), (SX, STAGE + 2.08, BACK + 0.24))
    for s in (-1, 1):
        m.box("black", (0.1, 2.75, 0.014), (SX + s * 2.6, STAGE + 2.08, BACK + 0.24), bevel=0)
        m.box("black", (5.3, 0.1, 0.014), (SX, STAGE + 2.08 + s * 1.375, BACK + 0.24), bevel=0)
    # lectern, a table for the chair, and the bell that stops people talking
    lx, lz = -46.6, -29.3
    m.box("timber_dark", (0.5, 1.02, 0.36), (lx, STAGE + 0.51, lz), bevel=0)
    m.box("timber", (0.62, 0.05, 0.5), (lx, STAGE + 1.07, lz), rx(-14), bevel=0)
    W.papers(m, (lx, STAGE + 1.1, lz), 2)
    scales(m, (lx, STAGE + 0.6, lz + 0.19), 0.2, "gold_foil")
    m.collide((0.6, 1.1, 0.5), (lx, STAGE + 0.55, lz))
    W.turned(m, (-40.2, STAGE, -29.5), 0, W.table, 2.6, 0.75)
    m.box("cloth", (2.64, 0.5, 0.02), (-40.2, STAGE + 0.53, -29.11), bevel=0, color=GREEN)
    m.box("cloth", (2.66, 0.012, 0.8), (-40.2, STAGE + 0.768, -29.5), bevel=0, color=GREEN)
    for i in range(4):
        W.turned(m, (-41.15 + 0.63 * i, STAGE, -30.25), 4 * i - 6, W.chair, "#7E2A20")
    S.bell(m, (-40.2, STAGE + 0.775, -29.3), 0)
    W.papers(m, (-40.9, STAGE + 0.775, -29.45), 5, 10)
    W.mug(m, (-39.6, STAGE + 0.775, -29.4), 20, "#C9C2B4")
    for x in (-49.6, -48.4, -47.2):     # behind the curtain: the Committee's own copies
        m.box("timber", (0.9, 0.5, 0.6), (x, STAGE + 0.25, -32.45), ry(3 * (x + 48)), bevel=0, color=0.9, solid=True)
        m.text(W.G, "COPIES", 0.1, (x, STAGE + 0.22, -32.145), ry(3 * (x + 48)), 0, color=W.INK)
    # banners. The words are the strike's own
    W.banner(m, (SX, EAVES + 1.5, front + 0.3), 8.6, 1.5, RED, [("HONEST SCALES", 0.72, 1.08)], seed=1)
    for s in (-3.6, 3.6):
        m.rod("steel_dark", (SX + s, EAVES + 1.5, front + 0.3), (SX + s, PEAK - 0.9 - abs(SX + s - CX) * 0.33 + 0.4, front + 0.3), 0.01, seg=4)
    W.banner(m, (X0 + 0.5, EAVES - 0.15, -19.0), 2.4, 3.1, BLUE, [("SCALES", 0.36, 0.72), ("STRIKE", 0.36, 1.24), ("year 97", 0.24, 1.72), ("19 weeks out", 0.2, 2.12), ("NOT ONE BACK", 0.19, 2.5)], 90, seed=2)
    W.banner(m, (X0 + 0.5, EAVES - 0.15, -23.0), 2.2, 2.4, GREEN, [("WEIGH IT", 0.3, 0.75), ("AGAIN", 0.36, 1.3)], 90, seed=4)
    m.printed("commons", "p_strike", (-33.45, F + 1.9, Z0 + 0.155), ry(0), hold="four")
    # benches for a meeting, with the projector behind them on the middle aisle
    for i in range(5):
        for s in (-1, 1):
            W.turned(m, (SX + s * 3.35, F, -26.0 + 1.5 * i), 180, W.pew, 4.7, 0.82 + 0.05 * ((i + s) % 3))
    projector(m, (SX, F, -18.0))
    m.tube("rubber", [(SX + 0.1, F + 1.1, -17.5), (SX + 0.2, F + 0.3, -17.2), (SX + 0.4, F + 0.02, -16.9), (SX + 0.3, F + 0.02, -16.4)], 0.012, seg=5)
    W.keep(p, "committee_stage", m, far=90)

    m = Mesh()
    # tables by the door
    for i, (x, z, r) in enumerate(((-48.8, -15.0, 0), (-45.0, -14.6, 12), (-34.0, -19.2, 90), (-34.2, -14.6, 84))):
        W.turned(m, (x, F, z), r, W.table, 1.3, 0.8, "timber")
        q = ry(r)
        for k, (dx, dz, t) in enumerate(((-0.33, 0.72, 180), (0.33, 0.7, 172), (-0.3, -0.72, 4), (0.36, -0.74, -10))):
            if (i + k) % 5 != 4:
                d = q @ np.array([dx, 0, dz])
                W.turned(m, (x + d[0], F, z + d[2]), r + t, W.chair, ("#7A5C43", "#7E2A20", "#3F5F4A")[(i + k) % 3])
        W.mug(m, (x + 0.2, F + 0.76, z + 0.1), 50 * i, "#C9C2B4")
        W.mug(m, (x - 0.15, F + 0.76, z - 0.15), 90 * i, ("#A8392B", "#C9C2B4")[i % 2])
        m.cyl("glass_clear", 0.04, 0.09, (x + 0.05, F + 0.76, z + 0.2), seg=8)
        m.cyl("lamp_amber", 0.022, 0.05, (x + 0.05, F + 0.765, z + 0.2), seg=6, color=0.35)
    for i in range(12):     # dominoes, a game stopped half way
        m.box(W.G, (0.05, 0.012, 0.025), (-48.8 + 0.055 * (i % 7) - 0.1, F + 0.767, -15.1 + 0.03 * (i // 7)), ry(0 if i % 4 else 90), bevel=0, color=W.CREAM)
    # the glass case with the weight from the strike, first thing on the left as you come in
    gx, gz = -42.4, -11.9
    m.box("timber_dark", (1.0, 0.9, 0.7), (gx, F + 0.45, gz), bevel=0)
    m.box("timber_dark", (1.1, 0.06, 0.8), (gx, F + 0.92, gz), bevel=0)
    m.box("cloth", (0.94, 0.02, 0.64), (gx, F + 0.955, gz), bevel=0, color=GREEN)
    for s in (-1, 1):
        for q in (-1, 1):
            m.box("gold_foil", (0.025, 0.66, 0.025), (gx + s * 0.48, F + 1.27, gz + q * 0.33), bevel=0)
        m.box("gold_foil", (0.98, 0.025, 0.025), (gx, F + 1.6, gz + s * 0.33), bevel=0)
        m.box("gold_foil", (0.025, 0.025, 0.68), (gx + s * 0.48, F + 1.6, gz), bevel=0)
        m.box("glass_hall", (0.94, 0.62, 0.006), (gx, F + 1.27, gz + s * 0.33), bevel=0)
        m.box("glass_hall", (0.006, 0.62, 0.64), (gx + s * 0.48, F + 1.27, gz), bevel=0)
    m.box("glass_hall", (0.95, 0.006, 0.65), (gx, F + 1.6, gz), bevel=0)
    # iron, with a ring, stamped 50; the plug drilled out of its foot lies beside it
    m.lathe("steel_dark", [(0, 0), (0.15, 0), (0.16, 0.02), (0.16, 0.26), (0.12, 0.31), (0.05, 0.33), (0.045, 0.37), (0, 0.37)], (gx - 0.16, F + 0.965, gz), seg=18)
    VG.torus(m, "steel_dark", 0.055, 0.012, (gx - 0.16, F + 1.38, gz), rx(90), seg=12, n=5)
    m.text(W.G, "50", 0.1, (gx - 0.16, F + 1.06, gz + 0.161), depth=0.003, color="#C9A23E")
    m.cyl("steel", 0.045, 0.06, (gx + 0.14, F + 0.965, gz + 0.1), seg=12)
    m.box(W.G, (0.34, 0.2, 0.01), (gx + 0.24, F + 1.07, gz - 0.12), rx(-15), bevel=0, color=W.CREAM)
    for k, t in enumerate(("Stamped 50 kg.", "Weighs 52.", "Year 97.")):
        m.text(W.G, t, 0.032, (gx + 0.24, F + 1.115 - 0.05 * k, gz - 0.1 + 0.012 * k), rx(-15), 0, font=W.HAND, color=W.INK)
    m.box("gold_foil", (0.72, 0.16, 0.01), (gx, F + 0.66, gz + 0.353), bevel=0)
    m.text(W.G, "THE FALSE WEIGHT", 0.055, (gx, F + 0.665, gz + 0.36), depth=0, color=W.INK)
    m.text(W.G, "four parts in a hundred", 0.035, (gx, F + 0.605, gz + 0.36), depth=0, color=W.INK)
    m.collide((1.1, 1.65, 0.8), (gx, F + 0.82, gz))
    # pictures, the roll of speakers, coats
    for i, (z, k, w) in enumerate(((-23.0, 0, 0.9), (-19.0, 1, 0.8))):
        W.picture(m, (X0 + 0.16, F + 1.9, z), 90, w, w * 0.72, k)
    W.picture(m, (-43.7, F + 2.0, Z1 - 0.16), 180, 0.45, 0.6, 2)
    W.picture(m, (-42.8, F + 1.95, Z1 - 0.16), 180, 0.7, 0.5, 1)
    W.picture(m, (-47.2, F + 2.2, Z1 - 0.16), 180, 1.1, 0.7, 0)
    m.box(W.G, (1.2, 1.7, 0.03), (-33.7, F + 2.1, Z1 - 0.18), bevel=0, color="#4A3526")
    m.text(W.G, "SPEAKERS", 0.12, (-33.7, F + 2.74, Z1 - 0.197), ry(180), 0, color=GOLD)
    for k, t in enumerate(("P. ROE   97", "O. MARSH   121", "T. DAHL   149", "L. ANSEL   177", "R. BELL   203")):
        m.text(W.G, t, 0.08, (-33.7, F + 2.5 - 0.2 * k, Z1 - 0.197), ry(180), 0, color=W.CREAM)
    # bar: counter, taps, mugs on hooks for every member, shelves and a mirror
    z0, z1 = -23.6, -13.2
    zc, L = (z0 + z1) / 2, z1 - z0
    m.box("timber_dark", (0.5, 1.02, L), (BX, F + 0.51, zc), bevel=0, color=1.1)
    for i in range(13):
        m.box("timber", (0.03, 0.78, 0.66), (BX - 0.26, F + 0.55, z0 + 0.4 + 0.8 * i), bevel=0, color=0.72 + 0.08 * (i % 3))
    m.box("timber", (0.76, 0.06, L + 0.2), (BX - 0.03, F + 1.05, zc), bevel=0.012, color=1.15)
    m.rod("gold_foil", (BX - 0.42, F + 0.2, z0), (BX - 0.42, F + 0.2, z1), 0.022, seg=7)
    for i in range(5):
        m.rod("gold_foil", (BX - 0.26, F + 0.2, z0 + 0.3 + (L - 0.6) * i / 4), (BX - 0.42, F + 0.2, z0 + 0.3 + (L - 0.6) * i / 4), 0.014, seg=5)
    m.collide((0.72, 1.08, L), (BX - 0.03, F + 0.54, zc))
    for i in range(7):
        W.turned(m, (BX - 0.95, F, z0 + 0.9 + 1.42 * i), 0, W.stool, ("#7E2A20", "#7E2A20", "#3F5F4A")[i % 3])
    top = F + 1.08
    m.box("gold_foil", (0.14, 0.05, 1.3), (BX + 0.02, top + 0.3, -18.4), bevel=0.02)
    for s in (-0.5, 0.5):
        m.rod("gold_foil", (BX + 0.02, top, -18.4 + s), (BX + 0.02, top + 0.3, -18.4 + s), 0.03, seg=8)
    for i, c in enumerate(("#A8392B", "#EFE6D0", "#3F6B58", "#26302E")):
        z = -18.9 + 0.33 * i
        m.tube("gold_foil", [(BX + 0.02, top + 0.3, z), (BX + 0.14, top + 0.29, z), (BX + 0.16, top + 0.2, z)], 0.014, seg=5)
        m.lathe(W.G, [(0.012, 0), (0.026, 0.14), (0.02, 0.2), (0, 0.21)], (BX + 0.02, top + 0.33, z), seg=8, color=c)
    m.box("steel_dark", (0.3, 0.012, 1.3), (BX + 0.14, top + 0.006, -18.4), bevel=0)
    for i in range(8):
        W.mug(m, (BX - 0.1 + 0.11 * (i % 2), top, -16.6 + 0.12 * (i // 2)), 40 * i, ("#C9C2B4", "#A9ADAF")[i % 2])
    S.till(m, (BX + 0.1, top, -14.4), 90)
    m.box(W.G, (0.2, 0.14, 0.2), (BX - 0.1, top + 0.07, -21.6), bevel=0.01, color=GREEN)
    m.text(W.G, "BOOTS FUND", 0.032, (BX - 0.201, top + 0.06, -21.6), ry(-90), 0, color=W.CREAM)
    wall = X1 - 0.15
    m.box("timber_dark", (0.45, 0.95, L - 0.6), (wall - 0.225, F + 0.475, zc), bevel=0, color=1.05)
    m.box("timber", (0.5, 0.05, L - 0.5), (wall - 0.25, F + 0.975, zc), bevel=0)
    m.collide((0.5, 1.0, L - 0.5), (wall - 0.25, F + 0.5, zc))
    m.box("steel_bright", (0.01, 1.1, 2.6), (wall - 0.03, F + 1.75, zc), bevel=0, color=0.55)
    m.box("timber_dark", (0.05, 0.12, 2.8), (wall - 0.03, F + 2.36, zc), bevel=0)
    g = np.random.default_rng(5)
    for s in (-1, 1):
        for y in (1.45, 1.95):
            m.box("timber", (0.26, 0.035, 3.3), (wall - 0.13, F + y, zc + s * 3.2), bevel=0)
            if y < 1.9 or s < 0:
                for i in range(13):
                    h, c = 0.2 + 0.1 * g.random(), ("#3F2A18", "#2F4A34", "#8A5A22", "#C9C2B4", "#5A2418")[g.integers(5)]
                    zz = zc + s * 3.2 - 1.5 + 0.25 * i
                    m.cyl(W.G, 0.04, h, (wall - 0.14, F + y + 0.018, zz), seg=8, caps=False, color=c)
                    m.cyl(W.G, 0.04, 0.05, (wall - 0.14, F + y + 0.018 + h, zz), seg=8, r2=0.014, caps=False, color=c)
                    m.cyl(W.G, 0.014, 0.06, (wall - 0.14, F + y + 0.066 + h, zz), seg=6, color=W.CREAM)
                    m.box(W.G, (0.004, 0.08, 0.05), (wall - 0.181, F + y + 0.02 + h * 0.5, zz), bevel=0, color=W.CREAM)
    for row in range(2):    # a hook and a mug for each
        m.box("timber_dark", (0.03, 0.07, 4.9), (wall - 0.02, F + 2.75 + 0.27 * row, zc), bevel=0)
        for i in range(19):
            if (i * 7 + row * 3) % 11:
                b = Mesh()
                W.mug(b, (0, 0, 0), 0, ("#C9C2B4", "#A8392B", "#3F6B58", "#5F7F9A", "#C9A23E", "#A9ADAF")[(i * 5 + row) % 6], hung=True)
                m.merge(b, (wall - 0.06, F + 2.75 + 0.27 * row, zc - 2.3 + 0.255 * i), ry(90))
    m.text(W.G, "YOUR MUG, YOUR WASHING UP", 0.11, (wall - 0.006, F + 3.2, zc), ry(-90), 0, font=W.HAND, color=RED)
    m.box(W.G, (0.03, 0.8, 1.1), (wall - 0.03, F + 2.55, -12.3), bevel=0, color="#26302E")
    for k, t in enumerate(("TONIGHT", "film, if it turns", "pie   3", "tea   1")):
        m.text(W.G, t, (0.12, 0.085, 0.1, 0.1)[k], (wall - 0.047, F + 2.77 - 0.185 * k, -12.3), ry(-90), 0, font=W.HAND, color=W.CREAM)
    for k in range(2):
        m.rod("timber", (wall - 0.9, F + 0.33, -24.75 + 0.75 * k), (wall - 0.2, F + 0.33, -24.75 + 0.75 * k), 0.33, seg=14)
        for q in (0.14, 0.55):
            m.rod("steel_dark", (wall - 0.9 + q, F + 0.33, -24.75 + 0.75 * k), (wall - 0.85 + q, F + 0.33, -24.75 + 0.75 * k), 0.338, seg=14)
    m.collide((0.8, 0.68, 1.5), (wall - 0.55, F + 0.34, -24.4))
    for z in (-21.6, -18.4, -15.2):
        W.pendant(m, (BX - 0.3, EAVES + 1.1, z), 2.3, "#7E2A20", 0.2)
        m.rod("steel_dark", (BX - 0.3, EAVES + 1.1, z), (BX - 0.3, PEAK - 0.3 - abs(BX - 0.3 - CX) * (PEAK - EAVES) / 14.15 , z), 0.012, seg=5)
    W.keep(p, "committee_bar", m, far=70)

    # stove, job board and light
    p.put("hp_stove", (-50.4, F, -17.4))
    p.put("hp_job_board_breakers", (-28.8, F, Z1 - 0.15), 180)
    p.point("term_jobs_1", "terminal", (-28.8, F, Z1 - 1.1), 1.8, yaw=180, label="Job board")
    p.put("hp_extinguisher", (-40.2, F, Z1 - 0.5))
    l = Mesh()
    for x, z, e in ((-46.5, -25.0, 3.6), (-39.5, -25.0, 3.2), (-46.5, -14.5, 3.6), (-39.0, -13.5, 3.6), (-34.0, -18.0, 3.4)):
        W.pendant(l, (x, EAVES + 0.4, z), 1.5, GREEN, 0.34)
        l.rod("steel_dark", (x, EAVES + 0.4, z), (x, PEAK - 0.3 - abs(x - CX) * (PEAK - EAVES) / 14.15, z), 0.012, seg=5)
        p.light((x, EAVES - 1.35, z), WARM, e, 10.5, far=80)
    for z in (-21.0, -15.6):
        p.light((BX + 0.6, F + 2.7, z), WARM, 2.6, 6.5, far=60)
    p.light((SX, STAGE + 4.4, -27.2), "#FFE0B8", 7.0, 9, spot=42, aim=(0, -3.6, -2.8), shadow=True, far=80)
    for s in (-2.2, 2.2):   # two stage lamps on a bar over the front of the stage
        l.box("steel_dark", (0.24, 0.22, 0.3), (SX + s, STAGE + 4.3, -27.3), rx(35), bevel=0.02)
        l.cyl("lamp_warm", 0.09, 0.01, np.array([SX + s, STAGE + 4.3, -27.3]) + rx(35) @ np.array([0, 0, -0.15]), rx(35 - 90), seg=12)
    l.rod("steel_dark", (X0 + 0.4, STAGE + 4.5, -27.3), (-34.2, STAGE + 4.5, -27.3), 0.025, seg=6)
    for x in (X0 + 1.2, -34.6):
        l.rod("steel_dark", (x, STAGE + 4.5, -27.3), (x, PEAK - 0.3 - abs(x - CX) * (PEAK - EAVES) / 14.15, -27.3), 0.015, seg=5)
    p.light((-49.9, F + 0.9, -16.6), "#FF9A4A", 1.5, 4, far=40)
    W.keep(p, "committee_lamps", l, far=90)
    p.probe((CX, F + 3.5, (Z0 + Z1) / 2), (X1 - X0, 9.6, Z1 - Z0), "#7A6650", 0.5)
    p.volume("committee_room", "job", (CX, F + 2.5, (Z0 + Z1) / 2), (X1 - X0 - 0.4, 5.0, Z1 - Z0 - 0.4))
    p.volume("interior_committee_1", "interior", (CX, F + 4.6, (Z0 + Z1) / 2), (X1 - X0, 9.2, Z1 - Z0))


def office(p):
    """Rukhsana's room: the lists of what went up to Harrow's office and never came down."""
    m = Mesh()
    a, b, c, d = OX + 0.15, X1 - 0.15, Z0 + 0.15, OZ - 0.15
    W.turned(m, (-28.3, F, -30.3), 0, W.table, 1.7, 0.85)
    W.turned(m, (-28.3, F, -31.15), 0, W.chair, "#7E2A20", True)
    W.turned(m, (-28.7, F, -29.1), 176, W.chair, "#7A5C43")
    W.turned(m, (-27.7, F, -29.15), 192, W.chair, "#7A5C43")
    for i, (x, z, n) in enumerate(((-28.95, -30.5, 9), (-28.65, -30.05, 3), (-27.75, -30.5, 14), (-28.2, -30.45, 2))):
        W.papers(m, (x, F + 0.76, z), n, 20 * i - 20, (W.CREAM, "#E0B8A8", W.CREAM, W.CREAM)[i], i)
    VG.place(m, "desk_lamp", (-27.7, F + 0.76, -30.1), 200, "#2F5A4A")
    W.mug(m, (-28.3, F + 0.76, -30.0), 20, "#A8392B")
    W.turned(m, (-30.4, F, c), 0, W.cabinet, ("DUES", "WEIGHTS", "SAFETY"), ("#5A4A38", "#5A4A38", "#7E2A20"), {(2, 2)})
    W.turned(m, (b, F, -27.8), -90, W.cabinet, ("YEAR 97", "MINUTES", "MINUTES"), ("#4E5A50",))
    for i in range(3):
        m.box(W.G, (0.36, 0.26, 0.28), (b - 0.28, F + 1.47, -28.3 + 0.5 * i), ry(90 + 4 * i), bevel=0, color=("#A07A4E", "#8A6A48")[i % 2])
    # on the wall: reports sent up, and what came back
    m.box(W.G, (0.03, 1.3, 1.9), (a + 0.015, F + 1.9, -30.6), bevel=0, color="#26302E")
    m.text(W.G, "SENT UP", 0.12, (a + 0.032, F + 2.36, -30.15), ry(90), 0, font=W.HAND, color=W.CREAM)
    m.text(W.G, "CAME DOWN", 0.12, (a + 0.032, F + 2.36, -31.08), ry(90), 0, font=W.HAND, color=W.CREAM)
    for k, (t, u) in enumerate((("crane 2", "yes"), ("slip ladder", "-"), ("furnace hose", "-"), ("coolers", "-"))):
        m.text(W.G, t, 0.09, (a + 0.032, F + 2.14 - 0.19 * k, -30.15), ry(90), 0, font=W.HAND, color=W.CREAM)
        m.text(W.G, u, 0.09, (a + 0.032, F + 2.14 - 0.19 * k, -31.08), ry(90), 0, font=W.HAND, color="#E0907A" if u == "-" else W.CREAM)
    W.picture(m, (-27.0, F + 1.95, c), 0, 0.42, 0.56, 2)
    W.picture(m, (-26.2, F + 1.9, c), 0, 0.7, 0.5, 0)
    m.box("timber", (0.5, 0.06, 0.03), (-31.6, F + 1.75, d - 0.015), bevel=0)
    VG.place(m, "jacket", (-31.6, F + 1.72, d - 0.03), 180, "#8A5A2E")
    m.box("cloth", (2.6, 0.012, 2.0), (-28.4, F + 0.02, -29.8), bevel=0, color="#5A3A32")
    m.text(W.G, "SPEAKER", 0.1, (OX - 0.156, F + 2.55, -27.6), ry(-90), 0, color=GOLD)
    W.heater(m, (-27.0, F, c), 0, 1.0)
    W.pendant(m, (-28.4, F + 3.0, -29.6), 0.75, GREEN)
    p.light((-28.4, F + 2.1, -29.6), WARM, 2.6, 6.5, far=50)
    W.keep(p, "committee_office", m, far=50)
    p.probe(((a + b) / 2, F + 1.5, (c + d) / 2), (b - a + 0.3, 3.0, d - c + 0.3), "#7A6A55", 0.45)


def add(p):
    shell(p)
    hall(p)
    office(p)
