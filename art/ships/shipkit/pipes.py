"""What holds a pipe and what it goes into: collars, clamps, couplings and elbows. No pipe should end in open air.

    pipes.run(put, [(x, z, r, mat), ...], s0, s1, top, clamps)   a bank of pipes along the ship, wall to wall

Pieces are made for a pipe along Y through the origin, in metres, Z up.
"""
import math
import numpy as np
from .mesh import Mesh, fine
from . import prims as P
from .mats import DARK, GREY, STEEL, pal

RUBBER = pal("#262524", .85)


def _y(m):
    """A thing made round Z, laid along Y with its top toward -Y."""
    return m.turned("x", 90)


def collar(r, mat=GREY, bolts=3, turn=30, wide=None):
    """Flange with a rubber seal where a pipe goes through a wall. The wall is y = 0 and the flange stands out to -Y."""
    w = wide or r+max(.018, r*.7)
    m = _y(P.lathe([(r+.001, 0), (w, 0), (w, .005), (w-.002, .007), (r+.010, .007), (r+.0005, .016)][1:], [mat]*3+[RUBBER], 14))
    if fine():
        for k in range(bolts):
            a = math.radians(turn+360*k/bolts)
            q = (w+r+.011)/2
            m.join(_y(P.cyl(min(.0045, (w-r-.011)*.36), .004, DARK, 6)).at(q*math.cos(a), -.0065, q*math.sin(a)))
    return m


def strap(r, up, mat=STEEL, wide=.024):
    """Band round the lower half of a pipe, its two feet screwed to a flat face `up` above the middle of the pipe."""
    t, n = .0025, 7
    a = np.linspace(math.pi, 2*math.pi, n)
    inner = [(-r, up)]+[(r*math.cos(q), r*math.sin(q)) for q in a]+[(r, up)]
    outer = [(-r-t, up)]+[((r+t)*math.cos(q), (r+t)*math.sin(q)) for q in a]+[(r+t, up)]
    v = [(x, y, z) for ring in (inner, outer) for y in (-wide/2, wide/2) for x, z in ring]
    k = len(inner)
    f = []
    for i in range(k-1):
        f += [(2*k+i, 2*k+i+1, 3*k+i+1, 3*k+i)[::-1]]                        # outside
        f += [(i, i+1, 2*k+i+1, 2*k+i)[::-1], (k+i, k+i+1, 3*k+i+1, 3*k+i)]  # edges
    m = Mesh().add(v, f, mat)
    for s in (-1, 1):
        m.join(P.box(.020, wide, .003, mat, 0, (s*(r+t+.010), 0, up-.0015)))
        if fine():
            m.join(P.cyl(.005, .004, DARK, 5).at(s*(r+t+.011), 0, up-.0065))
    return m


def bank(pipes, up, mat=STEEL):
    """A channel across several pipes with a strap for each. pipes: (x, z, r). `up`: the ceiling. The channel's face sits on the fattest pipe."""
    face = max(z+r for _, z, r in pipes)+.002
    a, b = min(x-r for x, _, r in pipes)-.028, max(x+r for x, _, r in pipes)+.028
    m = P.box(b-a, .034, max(.006, up-face), mat, 0, ((a+b)/2, 0, (up+face)/2))
    for x, z, r in pipes:
        m.join(strap(r, face-z).at(x, 0, z))
    return m


def coupling(r, mat=STEEL, length=.07):
    """Union nut on a pipe: a six-sided nut between two sleeves."""
    h, q = length/2, r+.004
    m = P.lathe([(r, -h), (q, -h), (q, h), (r, h)], mat, 14)
    m.join(P.cyl(r*1.12+.008, length*.42, mat, 6, bevel=.002).at(0, 0, -length*.21))
    return _y(m)


def run(put, pipes, s0, s1, top, clamps=(), ends=(True, True), joints=()):
    """Straight pipes along the ship from wall s0 to wall s1, with a collar at each wall and channels at `clamps`.
    put(mesh, x, s, z, turn) places a piece. pipes: (x, z, r, material). joints: (number of the pipe, s) for couplings."""
    L = s1-s0
    for x, z, r, mat in pipes:
        put(P.tube([(0, -L/2-.01, 0), (0, L/2+.01, 0)], r, mat, 14), x, (s0+s1)/2, z)
        for end, s, turn in ((ends[0], s0, 180), (ends[1], s1, 0)):
            if end:
                put(collar(r), x, s, z, turn)
    for s in clamps:
        put(bank([(x, z, r) for x, z, r, _ in pipes], top), 0, s, 0)
    for i, s in joints:
        x, z, r, _ = pipes[i]
        put(coupling(r), x, s, z)
