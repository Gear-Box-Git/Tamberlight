"""What a stylist works with: a chair that turns, a mirror with a shelf and lamps, a stool and a desk.

Everything faces +Z and stands on y = 0. A chair and its mirror go together: put the mirror 0.95 m before the chair, looking back at it.
Leave 0.8 m on one side of a chair for whoever cuts the hair.
Few materials on purpose: each one in a mesh is drawn on its own, and the places that hold these are near their limit.
"""
import math

import numpy as np

from ..kit.mesh import I3, Mesh, rx, ry, rz
from ..vantry import goods as gd
from . import concourse as cc


DARK = 0.16  # the tint that makes dark metal of bright


def chair(m, at, rot=I3, color="#5A2F28"):
    """A barber's chair: a heavy foot, a pump, arms, a head rest and a plate for the feet."""
    b = Mesh()
    b.lathe("steel_bright", [(0.0, 0.0), (0.3, 0.0), (0.31, 0.02), (0.27, 0.045), (0.1, 0.07), (0.06, 0.1), (0.06, 0.3), (0.045, 0.3), (0.045, 0.42)], seg=20)
    b.box("steel_bright", (0.36, 0.05, 0.36), (0, 0.42, 0), bevel=0.012, color=DARK)
    b.rod("steel_bright", (0.06, 0.2, 0), (0.27, 0.25, -0.02), 0.009, 8)   # the pump's lever
    b.rod("leather", (0.2, 0.235, -0.014), (0.3, 0.258, -0.022), 0.015, 8, color="#1B1B1D")
    b.merge(cc.pad(0.54, 0.5, 0.11, color), (0, 0.45, 0.02))
    b.merge(cc.pad(0.5, 0.62, 0.1, color), (0, 0.84, -0.2), rx(-98) @ ry(180))
    b.box("steel_bright", (0.44, 0.54, 0.025), (0, 0.85, -0.31), rx(-8), bevel=0.01, color=DARK)
    for s in (-1, 1):
        b.tube("steel_bright", [(s * 0.27, 0.46, -0.2), (s * 0.31, 0.56, -0.2), (s * 0.31, 0.69, -0.16), (s * 0.31, 0.7, 0.16), (s * 0.31, 0.6, 0.22), (s * 0.27, 0.46, 0.2)], 0.014, 8)
        b.box("leather", (0.07, 0.035, 0.34), (s * 0.31, 0.72, 0.0), bevel=0.014, color=0.7)
        b.rod("steel_bright", (s * 0.06, 1.12, -0.33), (s * 0.06, 1.27, -0.34), 0.008, 7)
        b.rod("steel_bright", (s * 0.15, 0.43, 0.2), (s * 0.15, 0.2, 0.5), 0.011, 7)
    b.box("leather", (0.26, 0.13, 0.08), (0, 1.29, -0.31), rx(-8), bevel=0.03, color=0.7)
    b.box("steel_bright", (0.38, 0.018, 0.2), (0, 0.19, 0.53), rx(18), bevel=0.005)
    b.collide((0.7, 0.72, 0.56), (0, 0.36, 0)).collide((0.56, 0.7, 0.16), (0, 1.0, -0.28))
    return m.merge(b, at, rot)


def _seen(wall, floor, glow):
    """What a mirror shows, painted, as it is for the mirrors in the burrow: a soft room, its floor, and the light of its windows or lamps."""
    wall, floor, glow = (np.array(c) for c in (wall, floor, glow))

    def at(u, v):
        t = min(max((v - 0.2) / 0.06, 0), 1)
        c = floor * (0.6 + 1.6 * v) * (1 - t) + wall * (0.75 + 0.35 * v) * t
        for x, w in ((0.24, 0.010), (0.7, 0.016)):
            c = c + glow * math.exp(-((u - x) ** 2 / w + (v - 0.8) ** 2 / 0.03))
        edge = min(u, v, 1 - u, 1 - v)
        return tuple(c * (0.8 + 0.2 * min(edge / 0.05, 1)) + 0.035 * max(0, 1 - abs(u + v - 1.2) / 0.1))
    return at


HALL = _seen((0.17, 0.19, 0.2), (0.24, 0.24, 0.23), (0.34, 0.36, 0.36))   # the hall at Corrin
LANE = _seen((0.24, 0.17, 0.11), (0.15, 0.1, 0.065), (0.42, 0.29, 0.15))  # a lane in Vantry


def bottles(m, x0, x1, y, z, seed=0):
    """Lotions, oils and dyes in a row from x0 to x1."""
    kinds = ((0.026, 0.17, "#7FA7A0"), (0.022, 0.13, "#C9A25E"), (0.03, 0.11, "#E4DFD2"), (0.02, 0.19, "#8C4A3C"), (0.028, 0.09, "#4A5A74"))
    x, k = x0, seed
    while x <= x1:
        r, h, c = kinds[(k * 3 + k // 5) % 5 if x1 - x0 > 0.5 else k % 5]
        at = (x, y, z + 0.02 * (k % 2))
        m.cyl("mirror", r, h, at, seg=9, bevel=0.006, color=c)
        m.cyl("steel_bright", r * 0.55, 0.035, (x, y + h, at[2]), seg=6)
        x, k = x + 0.078, k + 1


def station(m, at, rot=I3, w=1.3, frame="timber_pale", shelf="timber_pale", tall=1.15, seed=0, seen=HALL, lamp="screen_ink"):
    """A mirror with a lamp down each side over a shelf of bottles, combs and towels. Its back is at z = 0."""
    b = Mesh()
    y = 0.95 + tall / 2
    b.box(frame, (w, tall + 0.1, 0.04), (0, y, 0.02), bevel=0.008)
    gw = w - 0.34
    b.sheet("mirror", lambda u, v: (gw * (u - 0.5), y + tall * (v - 0.5), 0.045), 12, 12, color=seen, both=False)
    for s in (-1, 1):
        x = s * (w / 2 - 0.085)
        b.box("steel_bright", (0.07, tall - 0.06, 0.03), (x, y, 0.052), bevel=0.006, color=DARK)
        b.box(lamp, (0.04, tall - 0.14, 0.012), (x, y, 0.072), bevel=0, color=(1.0, 0.86, 0.66) if lamp == "screen_ink" else 0.5)
    b.box(shelf, (w, 0.04, 0.32), (0, 0.8, 0.16), bevel=0.008)
    b.box(shelf, (w - 0.04, 0.16, 0.28), (0, 0.7, 0.14), bevel=0.006)
    for s in (-1, 1):  # two drawers
        b.box(frame, (w / 2 - 0.06, 0.12, 0.012), (s * w / 4, 0.7, 0.284), bevel=0.003)
        b.box("steel_bright", (0.1, 0.012, 0.016), (s * w / 4, 0.7, 0.297), bevel=0.003)
    left = -w / 2
    bottles(b, left + 0.1, left + 0.36, 0.82, 0.1, seed)
    b.cyl("mirror", 0.036, 0.15, (left + 0.45, 0.82, 0.1), seg=16, color="#9DB7B8")   # combs stand in this
    for k in range(4):
        q = rz(7 * (k - 1.5)) @ rx(5 * (k % 2))
        b.box("mirror", (0.022, 0.19, 0.003), (left + 0.445 + 0.009 * k, 0.93, 0.1), q, bevel=0, color=("#1E1F22", "#3A2A20", "#B8492E", "#1E1F22")[k])
    gd.place(b, "folded", (w / 2 - 0.2, 0.82, 0.14), 0, "#D9D6CC")
    for s in (-1, 1):   # scissors, laid down
        b.box("steel_bright", (0.012, 0.004, 0.13), (0.08 + s * 0.012, 0.823, 0.19), ry(8 * s), bevel=0)
        b.tube("steel_bright", [(0.08 + s * 0.03 + 0.016 * math.cos(a), 0.824, 0.27 + 0.02 * math.sin(a)) for a in [math.pi * j / 3 for j in range(7)]], 0.003, 5)
    b.box("steel_bright", (0.05, 0.035, 0.15), (0.24, 0.84, 0.18), ry(-20), bevel=0.01, color=DARK)   # clippers
    b.box("steel_bright", (0.045, 0.012, 0.03), (0.267, 0.84, 0.105), ry(-20), bevel=0.002)
    b.collide((w, 0.24, 0.32), (0, 0.72, 0.16)).collide((w, tall + 0.1, 0.1), (0, y, 0.05))
    return m.merge(b, at, rot)


def desk(m, at, rot=I3, front="teal", top="timber_pale", price="HAIR, BEARD, FACE PAINT"):
    """A narrow desk with the prices and a screen to choose from. The customer stands at +Z."""
    b = Mesh()
    b.box(front, (0.72, 0.92, 0.34), (0, 0.52, 0), bevel=0.012)
    b.box("steel_bright", (0.66, 0.07, 0.28), (0, 0.035, 0), bevel=0, color=DARK)
    b.box(top, (0.8, 0.04, 0.42), (0, 1.0, 0), bevel=0.01)
    q = rx(-28)
    c = (0, 1.2, 0.0)
    b.box("steel_bright", (0.05, 0.14, 0.05), (0, 1.08, -0.03), bevel=0.004, color=DARK)
    b.box("steel_bright", (0.5, 0.34, 0.025), c, q, bevel=0.008, color=DARK)
    on = lambda x, y, d: tuple(q @ [x, y, d] + [c[0], c[1], c[2]])
    b.box("mirror", (0.46, 0.3, 0.002), on(0, 0, 0.0135), q, bevel=0, color=(0.012, 0.03, 0.035))
    b.text("screen_ink", "A NEW LOOK", 0.04, on(-0.2, 0.08, 0.0152), q, 0.0, align="l")
    b.text("screen_ink", "Hair and make-up", 0.024, on(-0.2, 0.02, 0.0152), q, 0.0, align="l")
    b.text("screen_ink", "40", 0.07, on(0.19, -0.09, 0.0152), q, 0.0, align="r")
    b.collide((0.8, 1.3, 0.42), (0, 0.65, 0))
    return m.merge(b, at, rot)
