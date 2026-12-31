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


@functools.cache
def paint():
    at = Atlas(4096, 4096, W.CREAM, seed=35)
    rng = np.random.default_rng(35)
    k = 98
    hull = at.region(int(32.8*k), int(17*k), (2.2, 35), (0, 1))
    at.px_per_m = k
    donors = ((2.2, 4.4, "mixed"), (4.4, 9.2, "orange"), (9.2, 17.2, "grey"), (17.2, 21.0, "mixed"), (21.0, 24.6, "cream"),
              (24.6, 29.4, "mixed"), (29.4, 32.3, "cream"), (32.3, 35, "slate"))
    for a, b, d in donors:
        W.mosaic(hull, a, 0, b, 1, 1.15, .058, d, rng, patches=.17)
    for a, _, _ in donors[1:]:
        hull.line([(a, 0), (a, 1)], 8, "#77736B", metal=.8, rough=.4, height=6)
    # red and cream chequer where the workshop came off something else
    for i in range(4):
        for j, (q0, q1) in enumerate(((.2, .262), (.262, .325), (.675, .738), (.738, .8))):
            if (i+j) % 2:
                hull.rect(17.4+i*.9, q0, 18.3+i*.9, q1, "#A8482F", rough=.55, alpha=.9)
    hull.tiles(2.2, 0, 35, .125, 20)
    hull.tiles(2.2, .875, 35, 1, 20)
    for port in (False, True):
        q0, q1 = sorted((Q(28, .55, port), Q(28, 1.5, port)))
        hull.rect(26.45, q0, 32.05, q1, W.CREAM, rough=.5)
        W.brush(hull, "SECOND HELPING", 29.25, (q0+q1)/2, .034, "#9A3322", .31, 5+port, turn=port, weight=.11)
        hull.rect(18.5, *sorted((Q(18, -.75, port), Q(18, -.3, port)))[:1], 24.3, sorted((Q(18, -.75, port), Q(18, -.3, port)))[1], W.TEAL, alpha=.8)
    W.brush(hull, "31", 6.7, Q(6.7, .4), .05, W.CREAM, .5, 8)
    hull.streaks(3, .14, 34, .86, 240, 1.4, alpha=.2)
    hull.streaks(2.3, .13, 7, .87, 90, 2.2, "#26211C", alpha=.25)
    hull.chips(2.4, .13, 34.5, .87, 420)
    sh = W.Sheets(at, 72, rng)
    wr, wl, belly = (at.region(int(21*46), int(10.5*46), (3.2, 24.2), (2, 12.5)) for _ in range(3))
    W.mosaic(wr, 3.2, 2, 24.2, 12.5, 1.7, 1.2, "cream", rng, patches=.25)
    wr.poly([(24.2, 2), (20.4, 3.1), (16.9, 4.5), (13.2, 7.5), (6.9, 12.5), (6, 12.5), (12, 7.4), (15.6, 4.2), (20, 2)], W.ORANGE, rough=.6)
    W.brush(wr, "WALK HERE", 9.5, 4.3, .8, W.RUST, .5, 3, mirror=True)
    W.mosaic(wl, 3.2, 2, 24.2, 12.5, 2.1, 1.5, "slate", rng, patches=.2)
    wl.line([(4.9, 5), (11.5, 5), (11.5, 7.5), (4.9, 7.5), (4.9, 5)], 3, W.CREAM, alpha=.7)
    W.brush(wl, "NOT THIS", 8.2, 6.2, .8, W.CREAM, .55, 4)
    belly.tiles(3.2, 2, 24.2, 12.5, 14)
    for n, w, h, c, d in (("mixed", 9, 4, (.9, .7), "mixed"), ("green", 7, 4.4, (1.3, .8), "green"), ("orange", 7, 3, (1, .8), "orange"),
                          ("cream", 7, 3, (1.2, .8), "cream"), ("blue", 5, 3, (.9, .7), "blue"), ("yellow", 7, 2.4, (1, .7), "yellow"), ("slate", 7, 2.4, (1, .8), "slate")):
        sh.add(n, w, h, c, d)
    sh.add("green_left", 7, 4.4, (1.3, .8), "green")
    for g, m in (("green", False), ("green_left", True)):
        sh.reg[g].rect(2.5, 2.2, 4.3, 3.2, W.CREAM)
        W.brush(sh.reg[g], "31", 3.4, 2.7, .75, "#4E5A3E", .5, 2, mirror=m, weight=.12)
    sh.sign("mess", "WASH YOUR OWN", 2.2, .34, W.CREAM, W.RUST, 130)
    sh.sign("hold", "MIND THE HOOK", 2.2, .34, W.OCHRE, "#26231F", 130)
    return at, {"hull": hull, "wr": wr, "wl": wl, "belly": belly}, sh
