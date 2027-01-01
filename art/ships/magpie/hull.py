"""Sizes, the hull and its paint. Shared by the outside and the rooms."""
import functools
import numpy as np
from shipkit import Atlas, Hull
from stray import patchwork as W

LENGTH, ORIGIN, GROUND = 35.0, 17.0, -4.64
FLOOR, CEIL, LOW = -1.6, 1.9, 1.0                            # LOW: ceiling of the rooms under the cab
CAB, CABTOP = 1.2, 3.38                                      # wheelhouse floor and ceiling
y = lambda s: s-ORIGIN

HULL = Hull([(2.2, 2.0, -2.3, 1.95, 0, 2.2, 2.8), (5, 2.5, -2.9, 2.25, 0, 2.2, 2.8), (11, 2.8, -3.1, 2.42, 0, 2.2, 2.8),
             (25, 2.8, -3.1, 2.42, 0, 2.2, 2.8), (29, 2.75, -3.05, 2.34, 0, 2.2, 2.6), (32, 2.45, -2.7, 1.98, -.1, 2.1, 2.3),
             (35, 1.9, -2.2, 1.45, -.25, 2, 2)], ORIGIN, round_nose=2.7)


def Q(s, z, port=False):
    return HULL.q_at(s, z, port)


def span(s0, s1, z0, z1, port=False):
    a, b = Q((s0+s1)/2, z0, port), Q((s0+s1)/2, z1, port)
    return (s0, s1, min(a, b), max(a, b))


DOOR = span(25.2, 26.2, FLOOR, .5)
QC = Q(27, 1.86)                                             # the hull is cut away under the wheelhouse
CABHOLE = (24.1, 30.2, QC, 1-QC)
QB = Q(13, 2.08)
BAY = [(10.0, 16.4, QB, .5), (10.0, 16.4, .5, 1-QB)]         # roof doors over the hold
QG = Q(27, -2.93)
NOSEWELL = [(25.35, 28.35, 0, QG), (25.35, 28.35, 1-QG, 1)]
PORTS = [span(s-.24, s+.24, z-.24, z+.24, p) for s, z, p in
         ((19.0, .3, 0), (22.0, .3, 0), (23.3, .3, 0), (28.6, 0, 0), (18.6, .3, 1), (20.0, .3, 1), (23.0, .3, 1), (28.6, 0, 1), (30.0, -.1, 1))]
HOLES = [DOOR, CABHOLE, *BAY, *NOSEWELL, *PORTS]

# wing, starboard and port: x, leading edge s, trailing edge s, thickness
WING_R = [(2.0, 24.2, 3.2, .62), (3.1, 20.4, 3.25, .6), (4.5, 16.9, 3.35, .55), (7.5, 13.2, 3.58, .4), (11.9, 7.8, 3.95, .2), (12.5, 6.9, 4.0, .13)]
WING_L = [(2.0, 23.2, 3.2, .6), (3.1, 21.6, 3.25, .58), (4.5, 18.6, 3.35, .55), (7.5, 12.4, 3.58, .42), (11.9, 7.3, 3.95, .22), (12.5, 6.6, 4.0, .16)]
WZ = -1.95


def top(s, x):
    """Height of the hull's back at x."""
    q = np.linspace(.5, .26, 121)
    p = np.array([HULL.point(s, float(t)) for t in q])
    return float(np.interp(abs(x), p[:, 0], p[:, 2]))


@functools.cache
def paint():
    at = Atlas(2048, 2048, W.CREAM, seed=35)
    hull = at.region(1640, 860, (2.2, 35), (0, 1))
    W.grime(hull, 260, 420, "a")
    sh = W.Sheets(at, 110, np.random.default_rng(35))
    for n, c in (("mixed", (.9, .7)), ("green", (1.3, .8)), ("orange", (1, .8)), ("cream", (1.2, .8)), ("blue", (.9, .7)), ("yellow", (1, .7)), ("slate", (1, .8))):
        sh.add(n, cell=c)
    sh.sign("mess", "WASH YOUR OWN", 1.7, .28, W.CREAM, W.RUST)
    sh.sign("hold", "MIND THE HOOK", 1.9, .30, W.OCHRE, "#26231F")
    # red and cream chequer where the workshop came off something else, and a teal line below the mess
    own = []
    for port in (False, True):
        for i in range(4):
            for j in range(2):
                q = sorted((Q(18, (-1.05, -.45)[j], port), Q(18, (-.45, .02)[j], port)))
                own.append((17.4+i*.9, 18.3+i*.9, *q, "#A8482F" if (i+j) % 2 else W.CREAM))
        q = sorted((Q(22, -.75, port), Q(22, -.30, port)))
        own += [(21.12+i*1.08, 22.2+i*1.08, *q, W.TEAL) for i in range(3)]
    donors = ((2.2, 4.4, "mixed"), (4.4, 9.2, "orange"), (9.2, 17.2, "grey"), (17.2, 21.0, "mixed"), (21.0, 24.6, "cream"), (24.6, 29.4, "mixed"), (29.4, 32.3, "cream"), (32.3, 35, "slate"))
    skin = W.Plating(HULL, donors, (1.2, .062), .125, hull, 35, HOLES, 9, own)
    return at, hull, sh, skin
