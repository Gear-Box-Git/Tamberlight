"""The yard's clinic: burns, crushed hands and dust lungs. Clean, worn and short of money.

As seen from the street: the waiting room behind the door, the ward to the right, the treatment room to the left. Behind the
waiting room are the medicine store and the dust room, where people with bad lungs sit and breathe from a mask.
Everything is in the building's own axes (see south.py): z = 0 is the edge of the street, and the town's x is -93 - x.
"""
import math

import numpy as np

from ..kit.mesh import I3, rx, ry, rz, smooth_path
from ..kits import props as P
from ..kits import props_stackhouse as Q
from ..kits.harrow import OLD, YEL
from ..vantry import goods as VG
from . import south as S
from .layout import F
from .south import Mesh

T = 3.2                      # the rooms' height, which the ward's curtains are made for
C = F + T                    # ceiling
ROOF, TOP = C + 0.25, C + 0.95
ZF, ZB = -2.0, -14.0         # insides of the front and the back wall
XW, XE = 13.0, -13.0         # insides of the ward's and the treatment room's far walls
MINT, PALE = "#5E8C7F", "#C9D2CC"
WHITE = ("white_panel", 0.92)
SKIN = ("white_panel", 0.82)
DADO = ("satin", MINT, 1.1)
COLD = "#F1F4FF"


def tubes(m, at, rot, size, mat="lamp_green"):
    """The clinic's sign: a cross of four lit tubes' width, each arm a rounded bar, in a dark tray."""
    q = Mesh()
    k = size / 2
    w = 0.17 * size
    for a in (0, 90):
        q.box("steel_dark", (size + 0.16, 2 * w + 0.16, 0.1), (0, 0, 0.05 + 0.002 * (a > 0)), rz(a), bevel=0.02)
    out = [(-w, k), (w, k), (w, w), (k, w), (k, -w), (w, -w), (w, -k), (-w, -k), (-w, -w), (-k, -w), (-k, w), (-w, w)]
    VG.flat(q, mat, out, 0.05, (0, 0, 0.1), color=0.35)
    m.merge(q, at, rot)


def shell(b):
    m = Mesh()
    frost = lambda a, c: (a, c, F + 1.05, F + 2.45, "frost")
    # front, from left to right: it is measured from x = -13.3
    o = 13.3
    S.wall(m, (-o, ZF + 0.15), (o, ZF + 0.15), TOP, [frost(o - 11.8, o - 7.4), (o - 5.0, o - 1.9, F + 0.9, F + 2.45, "glass"), (o - 0.8, o + 0.8, F, F + 2.35, "door"),
           (o + 3.1, o + 6.0, F + 0.9, F + 2.45, "glass"), frost(o + 8.2, o + 11.8)], out=SKIN, inn=WHITE, ribs=0, dado=DADO, trim=("satin", MINT))
    S.wall(m, (o - 0.15, ZF), (o - 0.15, ZB - 0.3), TOP, [], out=SKIN, inn=WHITE, dado=DADO)
    S.wall(m, (o, ZB - 0.15), (-5.95, ZB - 0.15), TOP, [frost(o - 11.5, o - 8.5), frost(o - 5.2, o - 1.6), (o + 3.0, o + 4.2, F + 1.5, F + 2.45, "bars")], out=SKIN, inn=WHITE, dado=DADO, trim=("satin", MINT))
    S.wall(m, (-5.8, ZB - 0.3), (-5.8, -9.5), TOP, [], out=SKIN, inn=WHITE, dado=DADO)          # the corner the oxygen stands in
    S.wall(m, (-5.95, -9.65), (-o, -9.65), TOP, [], out=SKIN, inn=WHITE, dado=DADO, trim=("satin", MINT))
    S.wall(m, (-o + 0.15, -9.8), (-o + 0.15, ZF), TOP, [frost(2.6, 5.0)], out=SKIN, inn=WHITE, dado=DADO, trim=("satin", MINT))
    # inside walls: the ward, the treatment room, and what lies behind the desk. Finished on both sides
    way = lambda a, c=1.6: (a, a + c, F, F + 2.3, "open")
    for a, c, holes in (((6.9, ZF), (6.9, ZB), [way(2.5), way(8.6)]), ((-5.8, -9.5), (-5.8, ZF), [way(4.2)]), ((-5.7, -9.6), (6.8, -9.6), [way(1.3, 1.4), way(9.6)]),
                        ((0.0, -9.7), (0.0, ZB), [])):
        S.wall(m, a, c, C, holes, t=0.2, out=WHITE, inn=WHITE, y0=F, dado=DADO, trim=("satin", MINT))
        q = Mesh()
        d = np.subtract(c, a)
        L = float(np.hypot(*d))
        for x0, x1 in S._spans(0, L, holes, F, F + 1.1):   # the painted band on the side that wall() calls its outside
            q.slab("satin", x0, x1, F, F + 1.1, 0.1, 0.112, skip="-z", color=MINT)
            q.slab("steel_dark", x0, x1, F + 1.1, F + 1.15, 0.1, 0.13, skip="-z")
            q.slab("steel_dark", x0, x1, F, F + 0.1, 0.112, 0.122, skip="-z")
        m.merge(q, (a[0], 0, a[1]), ry(math.degrees(math.atan2(-d[1], d[0]))))
    # floors: worn tiles, with the joins of old repairs
    for x0, x1, z0, z1 in ((-5.9, 13.2, ZB - 0.2, ZF + 0.25), (-13.2, -5.9, -9.75, ZF + 0.25)):
        S.floor(m, x0, x1, z0, z1, "tile_white", (0.62, 0.68, 0.66))
    for x, z, w, d in ((-3.4, -4.6, 1.2, 0.6), (9.2, -8.0, 0.6, 1.2), (-10.4, -7.6, 1.8, 0.6), (3.6, -11.8, 0.6, 0.6)):
        m.slab("tile_white", x, x + w, F, F + 0.006, z, z + d, skip="-y", color=(0.45, 0.6, 0.55))
    # a line on the floor to follow: to the ward and to the treatment room
    for x0, x1, c in ((0.9, 6.7, MINT), (-5.6, -0.9, "#B5763A")):
        m.slab("paint_white", x0, x1, F, F + 0.006, -5.36, -5.24, skip="-y", color=c)
    # ceiling and roof
    for x0, x1, z0, z1 in ((-5.9, 13.1, ZB - 0.1, ZF + 0.1), (-13.1, -5.9, -9.6, ZF + 0.1)):
        m.slab("white_panel", x0, x1, C, C + 0.1, z0, z1, bevel=0, color=0.85)
        m.slab("steel_dark", x0, x1, C + 0.1, ROOF, z0, z1, bevel=0, color=0.9)
        m.collide((x1 - x0, 0.25, z1 - z0), ((x0 + x1) / 2, C + 0.125, (z0 + z1) / 2))
    for x in np.arange(-12, 13, 1.5):  # seams of the roof
        m.slab("steel_dark", x - 0.03, x + 0.03, ROOF, ROOF + 0.04, -9.5 if x < -5.7 else ZB, ZF, bevel=0, color=0.7)
    for x0, x1, z, d in ((-13.45, 13.45, ZF + 0.15, 1), (-6.0, 13.45, ZB - 0.15, 1), (-13.45, -6.0, -9.65, 1)):
        m.slab("satin", x0, x1, TOP, TOP + 0.09, z - 0.21, z + 0.21, bevel=0, color=MINT)
    for x, z0, z1 in ((13.15, ZB + 0.06, ZF - 0.06), (-13.15, -9.44, ZF - 0.06), (-5.8, ZB + 0.06, -9.86)):
        m.slab("satin", x - 0.2, x + 0.2, TOP, TOP + 0.09, z0, z1, bevel=0, color=MINT)
    b.mesh("walls", m, indoors=True)


def front(b):
    m = Mesh()
    zf = ZF + 0.3
    # a band of mint along the foot, and soot that the rain never washes off, as it never rains
    for x0, x1 in ((-13.3, -0.9), (0.9, 13.3)):
        m.slab("satin", x0, x1, 0.0, F + 0.5, zf, zf + 0.012, skip="-z", color=MINT)
        m.slab("steel_dark", x0, x1, F + 0.5, F + 0.56, zf, zf + 0.03, skip="-z")
    g = np.random.default_rng(4)
    for x in np.concatenate([g.uniform(-13, -1.2, 14), g.uniform(1.2, 13, 14)]):   # rust down from the cap
        h = 0.2 + 0.9 * g.random() ** 2
        m.slab("rust", x, x + 0.02 + 0.03 * g.random(), TOP - h, TOP, zf, zf + 0.003, skip="-z", color=0.8)
    for x in (-6.5, 6.9, -13.2, 13.2):
        m.slab("white_panel", x - 0.12, x + 0.12, 0.0, TOP - 0.002, zf, zf + 0.07, bevel=0, color=0.68)
    # porch with a ramp for stretchers on the right, towards the ambulance
    S.floor(m, -7.0, 8.0, zf - 0.02, -0.02, "concrete", 0.72)
    S.step(m, -2.2, 2.2, -0.02, 0.42)
    L = 2.9
    a = math.degrees(math.atan2(F, L))
    m.box("concrete", (math.hypot(L, F), 0.2, 1.6), (8.0 + L / 2 - 0.02, F / 2 - 0.1, -0.84), rz(-a), bevel=0, color=0.66, solid=True)
    m.slab("yellow", 7.8, 7.95, F, F + 0.006, zf, -0.04, skip="-y", color=OLD)
    S.handrail(m, [(-7.0, F, zf + 0.1), (-7.0, F, -0.1), (-2.3, F, -0.1)])
    S.handrail(m, [(2.3, F, -0.1), (8.0, F, -0.1), (8.0 + L, 0.02, -0.1)])
    S.handrail(m, [(8.0, F, zf + 0.05), (8.0 + L, 0.02, zf + 0.05)])
    for x0, x1 in ((-19.0, -7.0), (8.0 + L, 20.0)):
        m.slab("concrete", x0, x1, S.BASE, 0.0, zf - 0.02, -0.001, skip="-y", color=0.6)
        m.collide((x1 - x0, 0.45, 1.7), ((x0 + x1) / 2, -0.225, -0.85))
    m.slab("concrete", 7.98, 8.0 + L, S.BASE, -0.002, zf - 0.02, -0.001, skip="-y", color=0.6)
    # canopy over the door, and over it the name
    m.slab("steel_dark", -2.6, 2.6, F + 2.72, F + 2.84, zf, -0.25, bevel=0.01, solid=True)
    m.slab("satin", -2.65, 2.65, F + 2.66, F + 2.9, -0.28, -0.2, bevel=0.008, color=MINT)
    for x in (-2.3, 2.3):
        m.rod("steel_dark", (x, F + 2.84, -0.4), (x, TOP - 0.15, zf), 0.018, seg=7)
    m.slab("lamp_cool", -0.7, 0.7, F + 2.7, F + 2.72, -1.1, -0.95, bevel=0, color=0.5)
    m.slab("white_panel", -5.0, 5.0, C + 0.35, TOP + 1.25, zf + 0.03, zf + 0.17, bevel=0.015, color=0.95)
    m.slab("satin", -5.06, 5.06, C + 0.29, C + 0.37, zf + 0.02, zf + 0.2, bevel=0, color=MINT)
    m.slab("satin", -5.06, 5.06, TOP + 1.23, TOP + 1.31, zf + 0.02, zf + 0.2, bevel=0, color=MINT)
    m.text("green", "YARD CLINIC", 0.78, (0.85, C + 0.35 + 0.5, zf + 0.17), depth=0.03, track=0.07, color=1.1)
    for x in (-3.4, 0, 3.4):   # stays behind the board
        m.beam("steel_dark", (x, TOP + 1.1, zf + 0.03), (x, ROOF, zf - 1.3), 0.06)
        m.beam("steel_dark", (x, ROOF, zf + 0.0), (x, TOP + 1.2, zf + 0.0), 0.06)
    tubes(m, (-3.95, C + 0.35 + 0.89, zf + 0.17), I3, 1.15)
    # and a smaller cross that is read along the street
    m.beam("steel_dark", (12.6, C - 0.1, zf), (12.6, C - 0.1, -0.35), 0.06)
    m.beam("steel_dark", (12.6, C - 0.75, zf), (12.6, C - 0.12, -0.75), 0.035)
    m.rod("steel_dark", (12.6, C - 0.1, -0.7), (12.6, C - 0.28, -0.7), 0.015, seg=6)
    for s in (-90, 90):
        tubes(m, (12.6, C - 0.72, -0.7), ry(s), 0.8)
    S.notice(m, ["OPEN ALL SHIFTS", "RING IF THE DOOR STICKS"], (1.95, F + 1.6, zf + 0.012), size=0.06, head=MINT)
    m.cyl("steel_bright", 0.05, 0.02, (1.95, F + 1.25, zf), rx(90), seg=14)
    m.cyl("red", 0.02, 0.012, (1.95, F + 1.25, zf + 0.02), rx(90), seg=10)
    # a stretcher on wheels waits folded by the ramp, a bin for the butts, and two drums as planters
    q = Mesh()
    for z in (-0.26, 0.26):
        q.rod("steel_bright", (-0.95, 0.72, z), (0.95, 0.72, z), 0.018, seg=8)
        for x in (-0.6, 0.6):
            q.beam("steel", (x, 0.72, z), (-x * 0.6, 0.09, z), 0.025)
            q.cyl("rubber", 0.075, 0.04, (x * 0.6, 0.075, z - 0.02), rx(90), seg=12)
    for x in (-0.36, 0.36):
        q.rod("steel", (x, 0.09, -0.26), (x, 0.09, 0.26), 0.012, seg=6)
    q.box("cloth", (1.84, 0.06, 0.52), (0, 0.745, 0), bevel=0.02, color="#B5602F")
    q.box("cloth", (0.34, 0.07, 0.4), (-0.7, 0.8, 0), bevel=0.03, color="#DAD6CC")
    for x in (-0.25, 0.35):
        q.box("cloth", (0.07, 0.066, 0.54), (x, 0.747, 0), bevel=0, color="#3A3C3E")
    q.collide((1.9, 0.8, 0.56), (0, 0.4, 0))
    m.merge(q, (5.0, F, zf + 0.4))
    for x in (-6.4, -3.1):
        m.lathe("blue_grey", [(0.0, 0), (0.27, 0), (0.28, 0.24), (0.275, 0.25), (0.28, 0.48), (0.25, 0.48), (0.25, 0.4), (0, 0.4)], (x, F, zf + 0.42), seg=18)
        Q.leaves(m, (x, F + 0.38, zf + 0.42), 13, 0.5, 0.05, seed=int(x * 10) % 50, color=(0.55, 0.7, 0.45), up=(0.9, 1.8))
        m.collide((0.5, 0.7, 0.5), (x, F + 0.35, zf + 0.42))
    b.mesh("front", m)
    b.light(-3.95, C + 1.25, 0.6, "#7BE39A", 2.2, 7, far=160)
    b.light(0, F + 2.5, -0.9, COLD, 3.0, 8, far=120)


def outside(b):
    """The ambulance under its roof on the right, oxygen in the corner on the left, and what stands on top."""
    m = Mesh()
    m.slab("concrete", 13.6, 19.8, S.BASE, 0.0, -12.5, -1.72, skip="-y", color=0.55)
    m.collide((6.2, 0.45, 10.78), (16.7, -0.225, -7.11))
    for z in (-11.8, -7.0, -2.2):
        m.box("yellow", (0.16, 3.3, 0.16), (19.4, 1.65, z), bevel=0, color=YEL)
        m.box("concrete", (0.4, 0.2, 0.4), (19.4, 0.1, z), bevel=0.02, color=0.7)
        m.collide((0.3, 3.3, 0.3), (19.4, 1.65, z))
        m.beam("yellow", (13.32, 3.62, z), (19.5, 3.32, z), 0.14, color=OLD)
        m.beam("yellow", (19.4, 2.6, z), (18.5, 3.34, z), 0.08, color=OLD)
    q = rz(-math.degrees(math.atan2(0.3, 6.18)))
    for i in range(9):
        m.box("plate_rust" if i in (2, 7) else "wall_panel_dark", (6.5, 0.05, 1.2), (16.5, 3.58, -12.0 + 1.24 * i), q, bevel=0, color=0.7 + 0.06 * (i % 3))
        m.box("steel_dark", (6.5, 0.05, 0.06), (16.5, 3.61, -11.38 + 1.24 * i), q, bevel=0)
    m.collide((6.5, 0.12, 11.2), (16.5, 3.58, -7.0), q)
    van = Mesh()
    Q.ambulance(van, (0, 0, 0), 0)
    m.merge(S.lite(van, 0.008), (16.7, 0.0, -6.0), ry(180))
    m.collide((2.3, 2.3, 4.7), (16.7, 1.15, -6.0))
    for s in (-1, 1):
        m.slab("yellow", 16.7 + s * 1.6 - 0.06, 16.7 + s * 1.6 + 0.06, 0.0, 0.006, -9.2, -2.2, skip="-y", color=YEL)
    m.text("yellow", "KEEP CLEAR", 0.42, (16.7, 0.006, -2.55), rx(-90), depth=0, color=YEL, track=0.08)
    S.tray_lamp(m, 16.5, 3.4, -4.0, 1.4, mat="lamp_cool")
    # oxygen and a generator in the corner behind the treatment room
    m.slab("concrete", -13.0, -6.1, S.BASE, 0.0, -14.0, -9.82, skip="-y", color=0.55)
    m.collide((6.9, 0.45, 4.18), (-9.55, -0.225, -11.91))
    for i in range(3):
        x = -7.4 - 1.5 * i
        m.lathe("white_panel", [(0, 0.35), (0.4, 0.4), (0.55, 0.6), (0.55, 2.3), (0.4, 2.5), (0, 2.56)], (x, 0, -10.8), seg=20, color=0.85, crease=40)
        m.lathe("satin", [(0.553, 1.9), (0.553, 2.15)], (x, 0, -10.8), seg=20, color=MINT)
        for a in (45, 135, 225, 315):
            c = ry(a) @ np.array([0, 0, 0.45])
            m.box("steel_dark", (0.07, 0.62, 0.07), c + [x, 0.31, -10.8], bevel=0)
        m.rod("steel", (x, 2.5, -10.8), (x, 2.8, -10.8), 0.025, seg=8)
        m.text("green", "O2", 0.2, (x, 1.3, -11.353), S.HALF, depth=0.004)
        m.collide((1.1, 2.6, 1.1), (x, 1.3, -10.8))
    m.rod("steel", (-10.4, 2.8, -10.8), (-5.95, 2.8, -10.8), 0.03, seg=8)
    m.box("yellow", (1.5, 1.1, 0.9), (-11.9, 0.55, -12.9), bevel=0.02, color=OLD, solid=True)
    for k in range(5):
        m.box("black", (1.0, 0.03, 0.01), (-11.9, 0.45 + 0.09 * k, -13.352), bevel=0)
    m.tube("rust", [(-12.3, 1.08, -12.9), (-12.3, 2.0, -12.9), (-12.3, 2.15, -12.75)], 0.05, seg=8)
    # on the roof: a tank, two vents, an air unit's pipes, and boards over the leak
    m.lathe("steel_dark", [(0, 0.3), (0.95, 0.3), (0.95, 1.7), (0.5, 1.95), (0, 2.0)], (-10.5, ROOF, -5.0), seg=20, crease=30)
    for s, t in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
        m.box("steel_dark", (0.1, 0.35, 0.1), (-10.5 + 0.6 * s, ROOF + 0.17, -5.0 + 0.6 * t), bevel=0)
    for y in (0.7, 1.3):
        m.lathe("rust", [(0.95, y - 0.03), (0.97, y - 0.03), (0.97, y + 0.03), (0.95, y + 0.03)], (-10.5, ROOF, -5.0), seg=20)
    m.collide((1.9, 2, 1.9), (-10.5, ROOF + 1, -5))
    for x, z in ((3.5, -12.0), (9.5, -7.5)):
        m.cyl("steel", 0.2, 0.7, (x, ROOF, z), seg=14)
        m.lathe("steel_dark", [(0.34, 0.66), (0.3, 0.74), (0, 0.92)], (x, ROOF, z), seg=14)
        m.lathe("steel_dark", [(0, 0.66), (0.34, 0.66)], (x, ROOF, z), seg=14)
    for i in range(3):
        m.box("timber", (2.0, 0.04, 0.3), (-2.2, ROOF + 0.06 + 0.012 * i, -6.2 + 0.28 * i), ry(3 * i - 4), bevel=0, color=0.8)
    m.box("linen", (2.3, 0.02, 1.5), (-2.2, ROOF + 0.045, -5.9), ry(4), bevel=0, color=0.55)
    b.mesh("outside", m)
    b.put("sk_air_unit", 7.5, -11.5, 90, y=ROOF)
    b.light(16.6, 3.1, -4.0, COLD, 3.0, 8, far=100)


def waiting(b):
    m = Mesh()
    # the desk, with its back to the wall of the store
    S.counter(m, -2.4, 2.4, -7.1, 1.05, 0.7, ("white_panel", 0.8), ("timber", 0.95))
    m.slab("satin", -2.38, 2.38, F + 0.5, F + 0.72, -6.8, -6.775, skip="-z", color=MINT)
    m.text("paint_white", "ASK HERE", 0.13, (0, F + 0.545, -6.775), depth=0.003, track=0.12)
    y = F + 1.05
    VG.screen(m, (1.3, y + 0.25, -7.15), S.HALF @ rx(-12), 0.5, 0.34, "WARD", ["BED 1", "BED 2", "BED 3", "BED 4"], "#7FE0C0")
    m.beam("steel_dark", (1.3, y, -7.1), (1.3, y + 0.2, -7.11), 0.05)
    m.box("steel_dark", (0.3, 0.02, 0.2), (1.3, y + 0.01, -7.1), bevel=0.005)
    m.box("wall_panel_dark", (0.54, 0.38, 0.05), (1.3, y + 0.25, -7.12), rx(12), bevel=0.01)
    P.clipboard(m, (-0.5, y, -7.0), 6, "sick_chart")
    P.clipboard(m, (-1.0, y, -7.05), -12, "sick_chart")
    m.lathe("steel_bright", [(0, 0), (0.05, 0), (0.05, 0.02), (0.035, 0.05), (0, 0.06)], (0.3, y, -6.95), seg=12)
    VG.place(m, "desk_lamp", (-1.9, y, -7.2), 160, "#3F6B58")
    VG.place(m, "cup", (0.75, y, -7.25), 60, "#A8392B")
    VG.place(m, "bandages", (-1.45, y, -7.2), 10)
    # a tin for whoever can pay
    m.cyl(VG.G, 0.07, 0.17, (2.0, y, -6.95), seg=14, color="#C98A2E")
    m.box("black", (0.06, 0.003, 0.012), (2.0, y + 0.171, -6.95), bevel=0)
    m.box(VG.G, (0.13, 0.07, 0.002), (2.0, y + 0.085, -6.875), bevel=0, color=VG.CREAM)
    m.text(VG.G, "THANKS", 0.022, (2.0, y + 0.075, -6.8735), depth=0, color=VG.INK)
    S.cabinet(m, (-1.5, F, -9.5), 0, 2.4, 1.0, 0.45, cols=3, drawers=3)
    for k in range(5):
        VG.place(m, ("med_box", "bandages", "med_box", "gloves", "pills")[k], (-2.45 + 0.42 * k, F + 1.0, -9.26), 8 * k - 15)
    # a clerk's stool
    m.lathe("rubber", [(0, 0.5), (0.2, 0.5), (0.21, 0.55), (0, 0.57)], (0.2, F, -8.0), seg=16)
    m.rod("steel", (0.2, F + 0.06, -8.0), (0.2, F + 0.5, -8.0), 0.025, seg=8)
    for a in range(5):
        m.beam("steel_dark", (0.2, F + 0.08, -8.0), np.array([0.2, F + 0.03, -8.0]) + ry(72 * a) @ np.array([0.24, 0, 0]), 0.03)
    m.collide((0.4, 0.55, 0.4), (0.2, F + 0.28, -8.0))
    # benches, one of them mended; papers; a heater under each window
    S.bench(m, (-3.45, F, -2.65), 180, 2.6)
    S.bench(m, (4.6, F, -2.65), 180, 2.6, mended=True)
    S.bench(m, (-5.3, F, -7.9), 90, 2.2)
    S.bench(m, (6.4, F, -7.9), -90, 2.4)
    for x in (-3.45, 4.55):
        S.heater(m, (x, F + 0.1, -2.03), 180, 1.3)
    m.box("timber_pale", (0.9, 0.04, 0.5), (3.55, F + 0.42, -7.3), bevel=0.008, color=0.8)
    for s in (-1, 1):
        for t_ in (-1, 1):
            m.box("steel_dark", (0.04, 0.4, 0.04), (3.55 + 0.4 * s, F + 0.2, -7.3 + 0.2 * t_), bevel=0)
    m.collide((0.9, 0.44, 0.5), (3.55, F + 0.22, -7.3))
    for k, c in enumerate(("#3E5F78", "#A8392B", "#D9C9A0")):
        m.box("paper", (0.21, 0.006, 0.29), (3.35 + 0.2 * k, F + 0.443 + 0.004 * k, -7.3), ry(14 * k - 10), bevel=0, color=c)
    # what hangs on the walls
    S.notice(m, ["PAY WHAT YOU CAN", "PAY WHEN YOU CAN", "COME ANYWAY"], (3.2, F + 1.75, -9.5), size=0.1, head=MINT)
    S.notice(m, ["WEAR YOUR MASK", "DUST DOES NOT", "WASH OUT"], (-5.7, F + 1.8, -8.0), ry(90), 0.085, head="#B5763A")
    roof_fund(m, (6.8, F + 1.75, -8.0), ry(-90))
    for text, x, z, yaw, c in (("WARD", 6.79, -5.3, -90, MINT), ("TREATMENT", -5.69, -5.3, 90, "#B5763A"), ("DUST ROOM", 4.7, -9.49, 0, MINT)):
        S.board(m, text, 0.15, (x, F + 2.62, z), ry(yaw), ("satin", c), ("paint_white", 1.0), depth=0.03)
    # the leak: a stain on the ceiling and a bucket under it
    for r, c in ((0.5, 0.7), (0.34, 0.55)):
        m.lathe("white_panel", [(0, -0.002 - (0.7 - c) * 0.01), (r, -0.002 - (0.7 - c) * 0.01)], (-2.1, C, -4.2), ry(20), seg=14, color=(c, c * 0.85, c * 0.6))
    for x in (-3.0, 3.0):
        S.tray_lamp(m, x, C, -5.3, 1.4, 90, "lamp_cool")
    S.tray_lamp(m, 0, C, -8.2, 1.4, 0, "lamp_cool")
    Q.leaves(m, (-5.35, F + 0.5, -3.0), 16, 0.7, 0.05, seed=9, color=(0.5, 0.7, 0.45), up=(1.0, 2.0))
    m.lathe("clay", [(0, 0), (0.15, 0), (0.2, 0.46), (0.22, 0.46), (0.22, 0.52), (0.18, 0.52), (0.17, 0.46), (0, 0.46)], (-5.35, F, -3.0), seg=16)
    m.collide((0.4, 0.7, 0.4), (-5.35, F + 0.35, -3.0))
    b.mesh("waiting", m, far=45, shadow=False)
    b.put("hp_bucket", -2.1, -4.2, 20)
    b.light(0, C - 0.5, -5.2, COLD, 3.4, 9, far=60, shadow=True)
    b.light(0.2, C - 0.5, -8.3, COLD, 1.6, 5, far=45)
    b.point("term_clinic", 0.0, -6.0, "Clinic")


def roof_fund(m, at, rot):
    """A hand-painted card that shows how the collection for a new roof is going: a third of the way."""
    q = Mesh()
    q.box(VG.G, (0.8, 1.1, 0.012), (0, 0, 0.006), bevel=0, color="#E9E2CF")
    q.text(VG.G, "NEW ROOF", 0.085, (0, 0.4, 0.0125), depth=0, color="#8A3424")
    q.text(VG.G, "GETTING THERE", 0.05, (0, -0.48, 0.0125), depth=0, color=VG.INK)
    VG.card(q, 0.14, 0.66, (0, 0.0, 0.0128), color=VG.INK)
    VG.card(q, 0.12, 0.64, (0, 0.0, 0.0132), color="#F4EFE2")
    VG.card(q, 0.12, 0.21, (0, -0.215, 0.0136), color="#A8392B")
    for k in range(5):
        VG.card(q, 0.05, 0.006, (0.12, -0.32 + 0.16 * k, 0.0128), color=VG.INK)
    m.merge(q, at, rot)


def ward(b):
    m = Mesh()
    zs = (-3.55, -6.35, -9.15, -11.95)
    # the kit's bed and curtain, with fewer corners in the cloth: four of them whole would be a third of the building
    bed = S.lite(b.p._find("sk_ward_bed")[1], 0.012, cloth=0.065)
    curtain = S.lite(b.p._find("sk_curtain")[1], 0.012, cloth=0.035)
    beds = Mesh()
    for i, z in enumerate(zs):
        beds.merge(bed, (XW - 0.02, F, z), ry(-90))
        # over each bed a lamp, its number, and the shelf the last one left their things on
        m.slab("white_panel", XW - 0.1, XW, F + 1.95, F + 2.07, z - 0.5, z + 0.5, bevel=0.01, color=0.8)
        m.slab("lamp_cool", XW - 0.09, XW - 0.01, F + 1.94, F + 1.95, z - 0.45, z + 0.45, bevel=0, color=0.35)
        S.board(m, str(i + 1), 0.16, (XW, F + 2.45, z), ry(-90), ("satin", MINT), ("paint_white", 1.0), depth=0.02)
        S.cabinet(m, (XW, F, z - 0.95), -90, 0.42, 0.72, 0.4, cols=1)
        VG.place(m, ("cup", "bottle", "cup", "teapot")[i], (XW - 0.2, F + 0.72, z - 0.95), 40 * i)
    for z in (-4.95, -7.75, -10.55):
        beds.merge(curtain, (XW, F, z), ry(-90))
    b.mesh("beds", beds, far=45, shadow=False)
    # a worktop along the inner wall between the two doorways, with a basin
    w = Mesh()
    S.cabinet(w, (0, 0, 0), 0, 3.0, 0.92, 0.5, cols=4, top=("steel", 0.9))
    w.box("steel_bright", (0.5, 0.012, 0.34), (0.9, 0.925, 0.26), bevel=0.004)
    w.box("steel_dark", (0.42, 0.004, 0.27), (0.9, 0.932, 0.26), bevel=0)
    w.tube("steel_bright", [(0.9, 0.92, 0.05), (0.9, 1.16, 0.05), (0.9, 1.2, 0.1), (0.9, 1.19, 0.2), (0.9, 1.12, 0.22)], 0.012, seg=7)
    for k, n in enumerate(("gloves", "bandages", "flask", "med_box", "med_box", "pills")):
        VG.place(w, n, (-1.3 + 0.3 * k, 0.92, 0.22), 6 * k - 12)
    for y in (1.5, 1.85):
        w.slab("white_panel", -1.5, 1.5, y, y + 0.025, 0, 0.28, bevel=0, color=0.85)
        S.row(w, -1.4, 1.4, y + 0.025, 0.12, np.random.default_rng(int(y * 100)), ["med", "packet", "box"])
    for x in (-1.3, 0, 1.3):
        for y in (1.5, 1.85):
            w.beam("steel_dark", (x, y - 0.16, 0.01), (x, y, 0.24), 0.02)
    m.merge(w, (7.0, F, -8.35), ry(90))
    m.printed("gannet", "hands", (7.0, F + 1.5, -11.9), ry(90))
    m.printed("gannet", "quiet", (7.0, F + 1.55, -3.2), ry(90))
    m.printed("gannet", "thanks_child", (7.0, F + 1.62, -12.5), ry(90))
    # somebody's chair by bed one
    for q_, z in ((9.9, -13.3), (9.3, -2.7)):
        m.box("leather", (0.44, 0.06, 0.42), (q_, F + 0.45, z), bevel=0.02, color=0.8)
        back = -0.2 if z < -5 else 0.2
        m.box("leather", (0.44, 0.4, 0.05), (q_, F + 0.72, z + back), bevel=0.02, color=0.8)
        for s in (-1, 1):
            for t_ in (-1, 1):
                m.box("steel", (0.03, 0.44, 0.03), (q_ + 0.18 * s, F + 0.22, z + 0.17 * t_), bevel=0)
            m.box("steel", (0.03, 0.5, 0.03), (q_ + 0.18 * s, F + 0.65, z + back * 1.15), bevel=0)
        m.collide((0.44, 0.9, 0.44), (q_, F + 0.45, z))
    m.slab("cloth", 8.0, 12.0, F + 2.5, F + 2.56, -2.1, -2.04, bevel=0, color="#8FB0A6")
    for z in (-4.4, -8.0, -11.6):
        S.tray_lamp(m, 9.6, C, z, 1.5, 90, "lamp_cool")
    b.mesh("ward", m, far=45, shadow=False)
    b.light(9.6, C - 0.55, -5.0, COLD, 2.8, 7.5, far=55)
    b.light(9.6, C - 0.55, -11.0, COLD, 2.8, 7.5, far=55)
    b.point("bed_clinic_1", 11.0, zs[0] - 0.95, "Medical bed", -90, 1.5, kind="bed")
    b.point("bed_clinic_2", 11.0, zs[1] - 0.95, "Medical bed", -90, 1.5, kind="bed")


def treatment(b):
    m = Mesh()
    o = np.array([-9.4, F, -5.6])
    Q.theatre_table(m, o, 90, "#7FA39A")
    m.collide((0.7, 0.95, 2.0), o + [0, 0.48, 0])
    # the lamp on its arm, from a post on the ceiling
    Q.theatre_arm(m, o + [1.5, T, 0.9], o + [1.5, 2.55, 0.9], o + [0.9, 2.35, 0.4], o + [0.3, 2.05, 0.1])
    lamp = Mesh()
    lamp.lathe("white", [(0, 0.1), (0.1, 0.1), (0.34, 0.03), (0.36, -0.02), (0.33, -0.02)][::-1], seg=24, color=0.85, crease=50)
    lamp.lathe("steel_bright", [(0, -0.012), (0.33, -0.018)], seg=24)
    for k in range(7):
        c = (0, 0) if k == 6 else (0.2 * math.cos(k * 1.047), 0.2 * math.sin(k * 1.047))
        lamp.cyl("lamp_cool", 0.07, 0.01, (c[0], -0.03, c[1]), seg=12, color=0.6)
    lamp.rod("steel_bright", (0, -0.03, 0), (0, -0.15, 0), 0.016, seg=8)
    m.merge(lamp, o + [0.22, 2.0, 0.06], rx(-8))
    b.light(-9.3, F + 1.85, -5.55, "#FFF6E6", 3.2, 4.5, far=50, spot=52, aim=(0, -1, 0), shadow=True)
    # cupboards along the far wall, steel worktop, sink and steriliser
    w = Mesh()
    S.cabinet(w, (-0.6, 0, 0), 0, 3.0, 0.92, 0.55, cols=4, drawers=3, top=("steel", 0.9))
    w.box("steel_bright", (0.6, 0.42, 0.42), (0.35, 1.13, 0.27), bevel=0.02)
    w.box("glass_dark", (0.34, 0.2, 0.01), (0.27, 1.15, 0.482), bevel=0)
    w.box("lamp_green", (0.03, 0.03, 0.01), (0.57, 1.22, 0.482), bevel=0, color=0.5)
    w.box("steel_bright", (0.5, 0.02, 0.32), (-0.6, 0.93, 0.28), bevel=0.005)
    for k in range(6):
        w.rod("steel_bright", (-0.78 + 0.07 * k, 0.945, 0.17), (-0.77 + 0.07 * k, 0.945, 0.38), 0.006, seg=5)
    for k, n in enumerate(("bandages", "bandages", "gloves", "flask")):
        VG.place(w, n, (-1.85 + 0.24 * k, 0.92, 0.25), 10 * k)
    m.merge(w, (-9.3, F, -9.5))
    for i in range(3):      # glazed wall cupboards over it
        x = -10.9 + 1.02 * i
        m.slab("white_panel", x, x + 1.0, F + 1.5, F + 2.2, -9.5, -9.48, bevel=0, color=0.7)
        for y in (1.5, 1.84, 2.18):
            m.slab("white_panel", x, x + 1.0, F + y, F + y + 0.02, -9.5, -9.2, bevel=0, color=0.9)
        for s in (x, x + 0.98):
            m.slab("white_panel", s, s + 0.02, F + 1.5, F + 2.2, -9.5, -9.2, bevel=0, color=0.9)
        for y in (1.52, 1.86):
            S.row(m, x + 0.05, x + 0.95, F + y, -9.38, np.random.default_rng(i * 7 + int(y * 10)), ["med", "flask", "box"])
        m.slab("glass_hall", x + 0.02, x + 0.98, F + 1.5, F + 2.2, -9.2, -9.194, bevel=0)
        m.box("steel_bright", (0.012, 0.12, 0.02), (x + 0.9, F + 1.75, -9.185), bevel=0)
    # cold water for burns: a wide trough under a shower that a hurt hand can start with its elbow
    u = Mesh()
    u.slab("white_panel", -0.8, 0.8, 0.62, 0.68, 0, 0.6, bevel=0, color=0.9)
    for a, c, e, g in ((-0.8, 0.8, 0.56, 0.6), (-0.8, 0.8, 0, 0.04), (-0.8, -0.76, 0.04, 0.56), (0.76, 0.8, 0.04, 0.56)):
        u.slab("white_panel", a, c, 0.68, 0.92, e, g, bevel=0, color=0.9)
    for s in (-0.65, 0.65):
        u.box("steel", (0.06, 0.62, 0.4), (s, 0.31, 0.28), bevel=0)
    u.tube("steel_bright", [(0, 0.9, 0.03), (0, 1.95, 0.03), (0, 2.02, 0.1), (0, 2.0, 0.3)], 0.016, seg=8)
    u.lathe("steel_bright", [(0.1, -0.05), (0.03, 0.02), (0, 0.02)], (0, 1.98, 0.32), seg=14)
    u.lathe("steel_dark", [(0, -0.05), (0.1, -0.05)], (0, 1.98, 0.32), seg=14)
    u.beam("red", (0, 1.2, 0.06), (0.34, 1.2, 0.2), 0.05, 0.02)
    u.collide((1.6, 0.92, 0.6), (0, 0.46, 0.3))
    u.tube("steel", [(0.3, 0.62, 0.3), (0.3, 0.3, 0.3), (0.3, 0.3, 0.02)], 0.025, seg=8)
    m.merge(u, (-13.0, F, -4.0 + 0.1), ry(90))
    S.notice(m, ["BURNS", "COLD WATER FIRST", "THEN SHOUT"], (-12.985, F + 1.78, -8.4), ry(90), 0.1, head="#8A3424")
    m.printed("gannet", "mask", (-9.9, F + 1.5, -2.0), S.HALF)
    m.printed("gannet", "stretcher", (-5.9, F + 1.55, -7.4), ry(-90))
    # splints and crutches by the door, a stool, a trolley
    for k in range(3):
        x = -6.15 - 0.05 * k
        m.rod("timber_pale", (x - 0.14, F, -8.9 + 0.22 * k), (-5.93, F + 1.25, -8.9 + 0.22 * k), 0.016, seg=7)
        m.box("timber_pale", (0.04, 0.04, 0.2), (-5.95, F + 1.26, -8.9 + 0.22 * k), bevel=0.01)
    m.collide((0.3, 1.2, 0.8), (-6.05, F + 0.6, -8.68))
    q = Mesh()
    for y in (0.3, 0.82):
        q.box("steel_bright", (0.7, 0.02, 0.45), (0, y, 0), bevel=0.004)
    for s in (-1, 1):
        for t_ in (-1, 1):
            q.rod("steel_bright", (0.32 * s, 0.06, 0.2 * t_), (0.32 * s, 0.84, 0.2 * t_), 0.012, seg=7)
            q.sphere("rubber", 0.035, (0.32 * s, 0.035, 0.2 * t_), 8, 5)
    VG.place(q, "bandages", (-0.2, 0.83, 0.05)), VG.place(q, "flask", (0.0, 0.83, -0.08)), VG.place(q, "gloves", (0.2, 0.31, 0), 10), VG.place(q, "med_box", (-0.15, 0.31, 0))
    q.box("steel", (0.3, 0.015, 0.2), (0.16, 0.838, 0.06), bevel=0.003)
    q.collide((0.72, 0.85, 0.46), (0, 0.425, 0))
    m.merge(q, (-8.3, F, -7.1), ry(25))
    m.lathe("steel", [(0, 0.52), (0.17, 0.52), (0.18, 0.56), (0, 0.575)], (-10.5, F, -5.0), seg=16)
    m.rod("steel", (-10.5, F + 0.04, -5.0), (-10.5, F + 0.52, -5.0), 0.022, seg=8)
    m.lathe("steel_dark", [(0, 0), (0.2, 0), (0.18, 0.03), (0.03, 0.06)], (-10.5, F, -5.0), seg=14)
    m.collide((0.36, 0.56, 0.36), (-10.5, F + 0.28, -5.0))
    for z in (-3.6, -7.6):
        S.tray_lamp(m, -9.4, C, z, 1.5, 0, "lamp_cool")
    b.mesh("treatment", m, far=45, shadow=False)
    b.light(-9.4, C - 0.5, -3.4, COLD, 2.2, 7, far=50)
    b.light(-9.4, C - 0.5, -7.8, COLD, 2.2, 6, far=50)


def behind(b):
    """The medicine store, and the dust room."""
    m = Mesh()
    g = np.random.default_rng(12)
    def rack(w, x, z, yaw, rows=4):
        u = Mesh()
        for i in range(rows):
            y = 0.25 + 0.5 * i
            u.slab("white_panel", -w / 2, w / 2, y - 0.025, y, 0, 0.36, bevel=0, color=0.8)
            S.row(u, -w / 2 + 0.05, w / 2 - 0.05, y, 0.17, g, [["box"], ["med", "box"], ["med", "flask"], ["med", "box"]][i % 4])
        for s in (-w / 2, w / 2):
            for d in (0.02, 0.34):
                u.box("steel_dark", (0.035, 0.25 + 0.5 * (rows - 1) + 0.3, 0.035), (s, (0.55 + 0.5 * (rows - 1)) / 2, d), bevel=0)
        u.collide((w, 2.0, 0.38), (0, 1.0, 0.19))
        m.merge(u, (x, F, z), ry(yaw))
    rack(3.0, -0.1, -12.3, -90)
    rack(2.6, -5.65, -11.7, 90)
    S.cabinet(m, (-3.0, F, ZB), 0, 1.4, 1.2, 0.5, ("steel_dark", 1.4), ("steel", 0.8), cols=2)   # the locked one
    m.box("lamp_red", (0.03, 0.03, 0.02), (-3.0, F + 1.0, ZB + 0.51), bevel=0, color=0.4)
    S.notice(m, ["COUNT IT OUT", "WRITE IT DOWN"], (-1.7, F + 1.75, ZB), size=0.07, head=MINT)
    m.text("paint_white", "MEDICINES", 0.13, (-3.65, F + 2.5, -9.5), depth=0.004, color=MINT, track=0.08)
    S.tray_lamp(m, -2.9, C, -11.8, 1.4, 90, "lamp_cool")
    # a bar across the store's doorway: staff only
    m.box("yellow", (1.56, 0.05, 0.05), (-3.7, F + 1.0, -9.6), bevel=0, color=YEL)
    m.collide((1.5, 1.1, 0.08), (-3.7, F + 0.55, -9.6))
    S.board(m, "STAFF ONLY", 0.06, (-3.7, F + 0.9, -9.57), I3, ("paint_white", 0.9), ("red", 1.0), depth=0.01, mat_depth=0.003)
    # dust room: four leaning chairs, each with a mask on a hook and its own bottle
    for i in range(4):
        x = 1.0 + 1.6 * i
        u = Mesh()
        u.box("leather", (0.6, 0.1, 0.62), (0, 0.42, 0.35), rx(-6), bevel=0.03, color=(0.45, 0.6, 0.55))
        u.box("leather", (0.6, 0.85, 0.1), (0, 0.82, -0.08), rx(-20), bevel=0.03, color=(0.45, 0.6, 0.55))
        u.box("leather", (0.56, 0.08, 0.5), (0, 0.3, 0.88), rx(25), bevel=0.03, color=(0.45, 0.6, 0.55))
        for s in (-1, 1):
            u.box("timber", (0.08, 0.04, 0.55), (0.36 * s, 0.64, 0.28), bevel=0.01)
            for z in (0.06, 0.5):
                u.box("steel_dark", (0.04, 0.64, 0.04), (0.36 * s, 0.32, z), bevel=0)
            u.box("steel_dark", (0.04, 0.03, 0.7), (0.36 * s, 0.015, 0.28), bevel=0)
        u.collide((0.76, 0.7, 1.0), (0, 0.35, 0.4)).collide((0.7, 0.7, 0.3), (0, 0.9, -0.1))
        m.merge(u, (x, F, ZB + 0.62))
        m.lathe("green", [(0, 0), (0.1, 0), (0.105, 0.02), (0.105, 0.72), (0.06, 0.82), (0.03, 0.84), (0, 0.84)], (x + 0.62, F, ZB + 0.2), seg=14, crease=40)
        m.cyl("gold_foil", 0.025, 0.09, (x + 0.62, F + 0.84, ZB + 0.2), seg=8)
        m.collide((0.22, 0.95, 0.22), (x + 0.62, F + 0.47, ZB + 0.2))
        m.box("white_panel", (0.16, 0.24, 0.05), (x + 0.3, F + 1.5, ZB + 0.025), bevel=0.01)
        m.cyl("paint_white", 0.05, 0.006, (x + 0.3, F + 1.54, ZB + 0.05), rx(90), seg=14)
        m.box("black", (0.005, 0.035, 0.003), (x + 0.305, F + 1.553, ZB + 0.058), rz(-35), bevel=0)
        m.tube("rubber", smooth_path([(x + 0.62, F + 0.91, ZB + 0.2), (x + 0.6, F + 1.25, ZB + 0.12), (x + 0.33, F + 1.38, ZB + 0.06)], 4), 0.011, seg=6)
        m.tube("plastic", smooth_path([(x + 0.27, F + 1.38, ZB + 0.06), (x + 0.16, F + 1.1, ZB + 0.16), (x + 0.02, F + 1.25, ZB + 0.14), (x - 0.02, F + 1.5, ZB + 0.1)], 4), 0.011, seg=6, color="#B9CDCB")
        m.lathe("plastic", [(0.02, 0.06), (0.05, 0.03), (0.062, -0.02), (0.05, -0.02), (0.035, 0.02)], (x - 0.02, F + 1.55, ZB + 0.08), rx(60), 12, "#9FB8B2")
        m.box("steel", (0.02, 0.02, 0.07), (x - 0.02, F + 1.61, ZB + 0.035), bevel=0)
    S.notice(m, ["SIT. BREATHE.", "STAY AS LONG AS IT TAKES."], (4.9, F + 2.62, ZB), size=0.07, head=MINT)
    S.bench(m, (2.3, F, -10.0), 180, 2.2)
    m.box("timber_pale", (0.5, 0.04, 0.4), (6.45, F + 0.55, -12.2), bevel=0.006)
    for s in (-1, 1):
        m.box("timber_pale", (0.03, 0.55, 0.36), (6.45 + 0.21 * s, F + 0.275, -12.2), bevel=0)
    m.collide((0.5, 0.58, 0.4), (6.45, F + 0.29, -12.2))
    VG.place(m, "teapot", (6.38, F + 0.57, -12.2), 30), VG.place(m, "cup", (6.58, F + 0.57, -12.1))
    for x in (2.0, 5.0):
        S.tray_lamp(m, x, C, -11.8, 1.4, 90, glow=0.5)
    b.mesh("behind", m, far=40, shadow=False)
    b.light(3.4, C - 0.5, -11.6, "#FFE2BC", 2.6, 7, far=50)
    b.light(-2.9, C - 0.5, -11.6, COLD, 1.6, 5, far=45)


def add(p):
    b = S.Lot(p, "clinic", -93.0, 8.0)
    shell(b)
    leaf = S.plank_door("white_panel", 0.9, 1.76, 2.4, 1.05, "PULL HARD", ink="green")
    for f in (0, 180):
        tubes_flat(leaf, ry(f) @ np.array([0, 1.6, 0.0095]), ry(f))
    b.door("front", leaf, 0.0, ZF - 0.13, 1.72, use=0.9)
    t = Mesh()
    S.track(t, -0.95, 2.75, F + 2.44, ZF - 0.13)
    b.mesh("door_track", t)
    front(b)
    outside(b)
    waiting(b)
    ward(b)
    treatment(b)
    behind(b)
    for n, (x0, x1, z0, z1) in enumerate(((-5.7, 6.8, -9.5, ZF), (7.0, XW, ZB, ZF), (XE, -5.9, -9.5, ZF), (-5.7, -0.1, ZB, -9.7), (0.1, 6.8, ZB, -9.7)), 1):
        b.room(n, x0, x1, z0, z1, T)
    for x0, x1, z0, z1 in ((-5.7, 6.8, -9.5, ZF), (7.0, XW, ZB, ZF), (XE, -5.9, -9.5, ZF)):
        b.probe(x0, x1, z0, z1, T, "#AEB6B2", 0.5)
    b.view("front", (-9, 1.9, 13), (1, 3.0, -2), 72)
    b.view("desk", (3.5, F + 1.7, -3.2), (-1.5, F + 1.1, -8), 82)


def tubes_flat(m, at, rot):
    """The same cross in thin green film on the door's glass."""
    s, w = 0.2, 0.066
    m.merge(Mesh().box("green", (2 * s, 2 * w, 0.002), bevel=0, color=1.5).box("green", (2 * w, s - w, 0.002), (0, w + (s - w) / 2, 0), bevel=0, color=1.5).box("green", (2 * w, s - w, 0.002), (0, -w - (s - w) / 2, 0), bevel=0, color=1.5), at, rot)
