"""Dray & Sons Gannet: the 120 m hospital ship. A Tern grown into a street: same nose, cab, band and fins,
but no wings. Eight lift rockets in the side strakes set it down on its wheels anywhere flat.

Decks: 1 triage, engineering, suits. 2 theatres and intensive care. 3 wards, laboratory, docks. 4 crew. 5 bridge.
Sizes, lift engines and feet match data/ships/gannet.ron.
"""
import functools
import math
import numpy as np
from shipkit import guns, Atlas, Hull, Mesh, Ship, T, chain, detail, fine, fittings as F, parts as K, rot, set_round
from shipkit.mats import BLACK, COPPER, DARK, GREEN, GREY, MIRROR, ORANGE, RED, STEEL, WHITE, YELLOW, pal
from shipkit.print import size as sheet_size
from wren import dray as D
from wren.dray import P
from .dressing import furnish, paper, planter
from .build import (LIT, PANEL, SOFT, Decks, MED, TEAL, bed, bench, bogie, leg, monitor, reactor, scanner_ring, screen_curtain, stretcher, suit_place, tank, castor,
                    theatre_lamp, theatre_table, wheel)

LENGTH, ORIGIN, GROUND = 120.0, 60.0, -16.0
Y = lambda s: s-ORIGIN
BLUE = "#3F6EA3"
#             s   half   belly  roof  widest  corners
HULL = Hull([(3.0, 6.7, -9.4, 4.2, -3.0, 3.0, 4.0), (14, 8.2, -11.2, 4.8, -4, 2.9, 5), (26, 8.6, -12, 4.8, -4, 2.9, 6),
             (84, 8.6, -12, 4.9, -4, 2.9, 6), (91, 8.4, -12, 5.35, -4, 2.8, 6), (99, 7.7, -11.7, 3.7, -4, 2.6, 5),
             (106, 6.4, -10.9, 1.1, -4.3, 2.4, 3.6), (113, 4.9, -9.7, -1.3, -5.1, 2.1, 2.7), (120, 3.4, -8.6, -3.0, -5.7, 2, 2)],
            ORIGIN, round_nose=4.5)
STRAKE = Hull([(6, 2.5, -7.6, -5.6, -6.7, 2.4, 3), (14, 2.9, -7.95, -4.9, -6.7, 2.4, 4), (62, 2.9, -7.95, -5.1, -6.7, 2.4, 4),
               (100, 2.7, -7.95, -5.3, -6.7, 2.4, 4), (108, 1.9, -7.7, -5.9, -6.8, 2.2, 3), (113, .5, -7.2, -6.5, -6.85, 2, 2)], ORIGIN)
TANK = Hull([(5, 2.7, -5.9, -.9, -3.4, 2, 2), (9, 3.0, -6.4, -.3, -3.4, 2, 2), (47, 3.0, -6.4, -.3, -3.4, 2, 2)], ORIGIN, round_nose=6)
SX, TX = 10.1, 9.7
LIFT = (16.8, 38.4, 81.6, 103.2)
Q = HULL.q_at
BELLY = .17                                                   # below this the skin is plain heat tile

F1, F2, F3, F4, F5 = -10.9, -7.6, -4.3, -1.0, 2.3             # deck floors
H = 2.8                                                       # floor to ceiling
RAMP = (57.5, 68.5)
RAMP_X = 2.4
SLOPE = 21.5                                                  # degrees when open
DOCK_S = 65.0
NOSE_LEG, MAIN_LEGS, LEG_X = 97.2, (33.6, 60.0), 1.7          # LEG_X from the middle of the strake


def q_belly(s, x):
    """q on the belly at half width x."""
    lo, hi = 0.0, .2
    for _ in range(40):
        m = (lo+hi)/2
        lo, hi = (m, hi) if HULL.point(s, m)[0] < x else (lo, m)
    return lo


def skirt_x(y, z):
    """Half width of the cab at y and height z, from the plans below."""
    t = np.clip((z-Z_SKIRT)/(Z_SILL-Z_SKIRT), 0, 1.0)
    pts = [(a[0]+(b[0]-a[0])*t, a[1]+(b[1]-a[1])*t) for a, b in zip(SKIRT, SILL)]
    return float(np.interp(y, [p[1] for p in pts], [p[0] for p in pts], right=0))


def cab_holes():
    """The roof opened in strips, each just inside the cab walls, so no raw edge shows."""
    out, ss = [], np.arange(93.3, 107, .95)
    for a, b in zip(ss, ss[1:]):
        for q in np.arange(.2, .497, .004):
            if all(p[0] < skirt_x(p[1], p[2])-.14 for p in (HULL.point(s, q) for s in (a, (a+b)/2, b))):
                out.append((round(float(a), 4), round(float(b), 4), round(float(q), 4), round(1-float(q), 4)))
                break
    return out


@functools.cache
def holes():
    w3 = [s for s in np.arange(48.4, 95, 1.7) if not (DOCK_S-1.6 < s < DOCK_S+1.6) and not 73.4 < s < 77.6]
    w4 = [s for s in np.arange(48.4, 92.6, 1.7) if not 73.4 < s < 77.6]
    def row(ss, z):                                            # all at the same q, so the skin needs few lines
        return [(round(float(s)-.31, 5), round(float(s)+.31, 5), *D.window_hole(HULL, 60, z, .62, .62, p)[2:]) for s in ss for p in (False, True)]
    win3, win4 = row(w3, F3+1.6), row(w4, F4+1.6)
    dock = [D.window_hole(HULL, DOCK_S, F3+1.05, 1.4, 2.1, p) for p in (False, True)]
    qr = q_belly(63, RAMP_X)
    ramp = [(*RAMP, 0, qr), (*RAMP, 1-qr, 1)]
    top = cab_holes()
    return win3, win4, dock, ramp, top


STRIPE = [(3, -4.2), (88, -4.2), (94, -4.5), (101, -5.6), (108, -5.6)]
ENDS = [3.0, 5.6, 9.2, 13.6, 18, 22.5, 26.6, 31, 35.5, 40, 44.5, 47.6, 51.0, 54.4, 57.8, 61.2, 66.6, 70, 73.0, 78.0, 81.4, 84.8, 88.2, 92.4, 96.8, 101.4, 105.2, 107.2, 110.0, 114.6]
ROWS = [Q(60, z) for z in (-9.4, -7.7, -5.7, -2.6, -.05, 2.9)]


@functools.cache
def paint():
    at = Atlas(6144, 2560, D.IVORY, seed=21)
    at.px_per_m = 50
    hull = at.region(6000, 1700, a=(3, 120), b=(BELLY, 1-BELLY))
    strake = at.region(3000, 240, a=(6, 113), b=(0, 1))
    pod = at.region(1400, 520, a=(5, 47), b=(0, 1))
    fin = at.region(640, 480, a=(0, 28), b=(-2, 15))           # seen with the nose to the right
    fin_l = at.region(640, 480, a=(28, 0), b=(-2, 15))         # and to the left
    # only weather and faint panels: every edge people can see is cut into the mesh
    hull.panels(ENDS+[120], sorted([BELLY]+ROWS+[.5]+[1-q for q in ROWS]+[1-BELLY]), rivet=False, tone=.03, dark=.10)
    hull.streaks(8, .2, 112, .8, 420, length=3.5)
    hull.streaks(8, .22, 112, .45, 160, length=.03, along="b")
    strake.panels(list(np.linspace(6, 113, 40)), list(np.linspace(0, 1, 9)), rivet=False, tone=.03, dark=.14)
    strake.streaks(8, .3, 110, .6, 120, length=3)
    pod.panels(list(np.linspace(5, 47, 13)), list(np.linspace(0, 1, 13)), rivet=False, tone=.035, dark=.14)
    pod.streaks(6, .1, 46, .9, 150, length=2.5)
    for f in (fin, fin_l):
        f.panels(list(np.linspace(0, 28, 11)), list(np.linspace(-2, 15, 10)), rivet=False, tone=.04, dark=.14)
        f.streaks(1, -1, 25, 13, 90, length=2)
    ahead = lambda s0: lambda s, z: s-s0
    keel = functools.cache(lambda s: HULL.point(s, BELLY)[2])
    HULL.colour_area("darkmetal", lambda s, z: 4.6-s)
    HULL.colour_area("tile", lambda s, z: keel(s)-z)
    HULL.colour_area("tilegrey", ahead(114.6))
    HULL.colour_area("tilegrey", lambda s, z: -9.4-z)
    HULL.colour_area(D.FOREST_CUT, ahead(107.2), lambda s, z: 110.0-s)
    D.stripe(HULL, STRIPE, .72)
    STRAKE.colour_area("tilegrey", lambda s, z: -6.62-z, lambda s, z: s-6.02)
    for a in (8, 40.4):
        TANK.colour_area(D.FOREST_CUT, ahead(a), lambda s, z, a=a: a+.8-s)
    return at, hull, strake, pod, (fin, fin_l)


class Loose:
    """Stands in for the ship where a helper adds straight to its outside."""
    def __init__(self, ship=None):
        self.ship, self.outside, self.inside = ship, Mesh(), Mesh()

    def __getattr__(self, k):
        return getattr(self.ship, k)


class Aside:
    """A hull standing dx to one side."""
    def __init__(self, hull, dx):
        self.hull, self.dx = hull, dx

    def point(self, *a):
        p = self.hull.point(*a)
        return (p[0]+self.dx, p[1], p[2])

    def patch(self, *a, **k):
        return self.hull.patch(*a, **k).at(self.dx)


def trim(m, x):
    """Pull anything of a pod at +x that is inside the main hull back to just under its skin."""
    inside = []
    for i, p in enumerate(m.v):
        w = HULL.half_width(p[1]+ORIGIN, p[2])-.1-x
        inside.append(p[0] < w)
        if inside[-1]:
            m.v[i] = (w, p[1], p[2])
    m.f = [f for f in m.f if not all(inside[k] for k in f[0])]
    return m


def both(m, x):
    """A part modelled round x = 0, copied to both sides at +-x."""
    s = m.at(x)
    return Mesh().join(s).join(s.mirrored())


def leaf_down(ship, hull, hole, name, group, start=0.0, end=1.0, turn=94, hinge=None):
    """Bay door hinged on its outer edge, hanging down and out when open."""
    port = hole[2]+hole[3] > 1
    d = D.bay_door(ship, hull, hole, name, group, hole[2] if port else hole[3], turn if port else -turn, thick=.07, step=.7, hinge=hinge, start=start, end=end)
    if d:
        v = np.array(d.v)
        n = [np.cross(v[i[1]]-v[i[0]], v[i[-1]]-v[i[0]]) for i, *_ in d.f]
        n = [a/(np.linalg.norm(a) or 1) for a in n]
        face = sum(a for a, f in zip(n, d.f) if f[1] == "tile")   # the way the door looks
        face = face/np.linalg.norm(face)
        d.f = [(i, BLACK if m == K.IVORY and abs(a @ face) < .5 else m, *r) for a, (i, m, *r) in zip(n, d.f)]
    return d


# ================================================================ outside
def outside(ship):
    at, hull, strake, pod, fin = paint()
    ship.atlas = at
    out = ship.outside
    win3, win4, dock, ramp, top = holes()
    d = detail()
    bay = []
    if d < 2:
        bay = D.bay(ship, HULL, NOSE_LEG-.75, NOSE_LEG+5.95, -1.0, 1.0, -9.35)
        for k, h in enumerate(bay):
            leaf_down(ship, HULL, h, f"gear_nose_door{'ab'[k == 0]}", "gear", end=.25)
    cut = ramp+top+bay+(win3+win4+dock if d < 2 else [])       # far away the glass strips stand for windows
    s_lines = HULL.lines((2.6, 6, 12)[d], [e for h in cut for e in h[:2]]+[4.6, 116, 118, 119.2, 119.8])
    q_lines = HULL.qlines((72, 22, 14)[d], [BELLY, 1-BELLY]+[e for h in cut for e in h[2:]])
    if d:
        q_lines = _thin(q_lines, .004)
    out.join(D.clear_cab(HULL.skin(s_lines, q_lines, "paint", hull.uv, holes=cut), SILL, ROOF, SKIRT, Z_SILL, Z_ROOF, Z_SKIRT, F5))
    if d < 2:
        D.windows(ship, HULL, win3+win4, .16)
    markings(ship, cut)
    tail(ship)
    strakes(ship, strake, pod)
    fins(ship, fin)
    cab(ship)
    roof(ship)
    nose(ship)
    gear(ship)
    docks(ship, dock, hull)
    belly_ramp(ship)
    lumps(ship)


def markings(ship, cut):
    """Lettering, panel gaps, hatches and dock frames as thin shapes on the skin."""
    if detail() == 2:
        return
    paper, blue, up = pal(D.IVORY, .5), pal(BLUE, .5), .012
    D.say(ship, HULL, "DRAY & SONS", 84.5, -4.2, .95, paper, out=up)
    D.say(ship, HULL, "GANNET", 53, -4.2, 1.0, paper, out=up)
    D.say(ship, HULL, "HOSPITAL", 60, 2.35, 1.5, blue, out=up)
    D.say(ship, HULL, "204", 98.5, -1.6, 1.7, D.INK, out=up)
    D.say(ship, HULL, "204", 108.6, -5.2, .85, paper, out=up)
    D.say(ship, HULL, "RESCUE DOCK", DOCK_S, -1.25, .34, blue, out=up)
    per = HULL.perimeter(DOCK_S)
    for port in (False, True):                                     # a pulse line, Gannet's own mark
        e = -1 if port else 1
        x0 = 65.6 if not port else 54.4
        pts = [(0, 0), (1.2, 0), (1.6, .35), (2.0, -.2), (2.5, .9), (3.1, -.8), (3.6, .3), (4.0, 0), (6.2, 0)]
        m = Mesh()
        for a, b in zip(pts, pts[1:]):
            u = np.array(b)-a
            n = np.array([-u[1], u[0]])/np.linalg.norm(u)*.10
            u = u/np.linalg.norm(u)*.05
            m.add([(*(a-n-u), 0), (*(b-n+u), 0), (*(b+n+u), 0), (*(a+n-u), 0)], [(0, 1, 2, 3)], blue)
        ship.outside.join(K.on_skin(D.split(m, .5), HULL, x0, Q(x0, 2.35, port), port, up))
        q0, q1 = sorted((Q(DOCK_S, F3-.02, port), Q(DOCK_S, F3+2.12, port)))
        g, w = .16, .16                                            # yellow frame round each dock
        for a, b, c, f in ((-.7-g-w, .7+g+w, q1+g/per, q1+(g+w)/per), (-.7-g-w, .7+g+w, q0-(g+w)/per, q0-g/per), (-.7-g-w, -.7-g, q0-g/per, q1+g/per), (.7+g, .7+g+w, q0-g/per, q1+g/per)):
            D.lay(ship, HULL, DOCK_S+a, DOCK_S+b, c, f, D.GOLD, .010, .5)
    if not fine():
        return
    cut = cut+[(DOCK_S-1.1, DOCK_S+1.1, *h[2:]) for h in holes()[2]]
    D.panel_gaps(ship, HULL, ENDS[1:], ROWS+[1-q for q in ROWS], cut, low=-11.0, wide=.022, rivets=0, step=2.0, arc=.6, out=.008)
    names = ("WATER", "OXYGEN", "POWER", "AIR", "EARTH")
    for k, (s, z, w, h) in enumerate(((23.4, 1.4, 1.5, .8), (29, -6.6, 1.2, .7), (37.5, -1.2, 1.5, .8), (42.3, 1.0, 1.2, .7), (46, -6.6, 1.2, .7), (56, -6.6, 1.5, .8), (68.3, -6.6, 1.2, .7), (79.7, -6.6, 1.2, .7), (90, -6.8, 1.5, .8), (99, -8.0, 1.3, .7), (103.3, -2.4, 1.2, .7))):
        for port in (False, True):
            hatch(ship, s, z, w, h, port, names[(k+port) % 5])
    for s, w, q, h in ((47.7, 3.4, .455, .030), (59.2, 4.4, .535, .030), (72.7, 2.6, .455, .030), (19.7, 3.4, .545, .030)):         # newer plates over the roof
        D.lay(ship, HULL, s-w/2, s+w/2, q-h/2, q+h/2, pal(D.OLIVE, .55), .016, .6)


def hatch(ship, s, z, w, h, port, text):
    """Service hatch big enough to read from the ground: rounded gap, bolts, latches, name."""
    q = Q(s, z, port)
    g = P.ring(P.rounded(w, h, .12, 3), P.rounded(w-.04, h-.04, .10, 3), 0, .0005, pal("#2A2723", .8))
    g.f = g.f[::4]
    for x in np.linspace(-w/2+.14, w/2-.14, 4):
        for y in (-1, 1):
            g.join(P.cyl(.022, .006, STEEL, 6).at(float(x), y*(h/2-.08), 0))
    for x in (-w*.28, w*.28):
        g.join(P.box(.16, .07, .02, STEEL, 0, (x, h/2-.20, .01))).join(P.box(.10, .03, .01, RED, 0, (x, h/2-.20, .025)))
    g.join(K.letters(text, .12, pal("#8E2F22", .5)).at(0, -h/2-.16))
    ship.outside.join(K.on_skin(g, HULL, s, q, port, .012))


def tail(ship):
    """Dark plate set back in a rolled surround, four rockets on their thrust frames with pipes between them."""
    out, d = ship.outside, detail()
    ring = [HULL.point(3.0, q) for q in np.linspace(0, 1, (73, 25, 13)[d])[:-1]]
    c = np.array([0, Y(3), -2.6])
    inner = [tuple(c+(np.array(p)-c)*(.93, 1, .93)) for p in ring]
    deep = [(p[0], p[1]+1.6, p[2]) for p in inner]
    n = len(ring)
    out.add(ring+inner, [(k, (k+1) % n, n+(k+1) % n, n+k) for k in range(n)], "darkmetal")
    out.add(inner+deep, [(k, (k+1) % n, n+(k+1) % n, n+k) for k in range(n)], "darkmetal", smooth=True)
    out.add(deep, [tuple(range(n))], "darkmetal")
    if d < 2:
        mid = [tuple((np.array(a)+b)/2) for a, b in zip(ring, inner)]
        out.join(P.tube([(p[0], p[1]-.05, p[2]) for p in mid+mid[:1]], .26, "darkmetal", 10))
    at = [(-2.95, .35), (2.95, .35), (-2.95, -5.45), (2.95, -5.45)]
    D.bells(ship, at, Y(0), 2.55, 4.6)
    if not fine():
        return
    yb = Y(3)+1.58
    for x, z in at:
        out.join(P.lathe([(1.75, 0), (1.75, .16), (1.45, .24), (1.45, .10)], GREY, 40).moved(chain(T(x, yb, z), rot("x", 90))))
        for k in range(16):
            a = k*math.pi/8
            out.join(P.cyl(.055, .06, STEEL, 6).turned("x", 90).at(x+1.62*math.cos(a), yb-.15, z+1.62*math.sin(a)))
        for a in (45, 135, 225, 315):
            c_, s_ = math.cos(math.radians(a)), math.sin(math.radians(a))
            out.join(P.rod((x+1.95*c_, yb, z+1.95*s_), (x+1.60*c_, yb-1.3, z+1.60*s_), .07, STEEL, 8)).join(P.cyl(.16, .06, GREY, 10).turned("x", 90).at(x+1.95*c_, yb, z+1.95*s_))
    for e in (-1, 1):
        for z0, z1 in ((-1.5, -.6), (-3.6, -4.5)):
            zc = .35 if z1 > -2.5 else -5.45                       # turns in square to the bell's neck and ends in a boss on it
            u = np.array([.6-2.95, (z0+z1)/2-zc])/math.hypot(.6-2.95, (z0+z1)/2-zc)
            p, q = ((e*(2.95+u[0]*r), yb-.9, zc+u[1]*r) for r in (1.62, 1.45))
            out.join(D.pipe([(e*.6, yb, (z0+z1)/2), (e*.6, yb-.9, (z0+z1)/2), p], .13, COPPER, .3, (True, False))).join(P.rod(tuple(np.array(p)-(np.array(q)-p)*.4), q, .20, DARK, 14))
        out.join(D.pipe([(e*5.0, yb, 1.4), (e*5.0, yb-.4, 1.4), (e*5.0, yb-.4, -6.2), (e*5.0, yb, -6.2)], .09, STEEL, .25))
    for z in (-2.5, 2.6):
        out.join(P.box(1.4, .06, .9, GREY, .02, (0, yb-.02, z)))
        for a in (-.6, .6):
            for b in (-.35, .35):
                out.join(P.cyl(.035, .04, STEEL, 6).turned("x", 90).at(a, yb-.05, z+b))


def strakes(ship, strake, pod):
    """Side strakes with the eight lift rockets and the wheel wells, tank pods with triple tail lights."""
    out, d = ship.outside, detail()
    wells, doors, box = [], [], Loose()
    if d < 2:
        for i, s in enumerate(LIFT):
            h = D.bay(box, STRAKE, s-1.2, s+1.2, -1.25, 1.25, -6.0)
            wells += h
            doors += [(f"cover_%s_{i+1}{'ab'[k == 0]}", g, "lift", 0, .8, None) for k, g in enumerate(h)]
        for s, tag in zip(MAIN_LEGS, ("aft", "mid")):
            a = D.bay(box, STRAKE, s-.6, s+6.02, LEG_X-.42, LEG_X+.50, -6.05, skip=(0,))
            wide = .84 if d else .98                              # the coarser skin leaves less room at the outer edge
            b = D.bay(box, STRAKE, s+6.02, s+11.2, LEG_X-1.0, LEG_X+wide, -5.75, skip=(2,))
            qs = np.linspace(0, .25, 200)                          # the step between them is walled on both sides of the leg only
            low = lambda x: float(np.interp(x, [STRAKE.point(s+6.02, q)[0] for q in qs], [STRAKE.point(s+6.02, q)[2] for q in qs]))
            for u, v in ((LEG_X-1.0, LEG_X-.42), (LEG_X+.50, LEG_X+wide)):
                box.outside.add([(u, s+6.02-STRAKE.o, low(u)), (u, s+6.02-STRAKE.o, -5.75), (v, s+6.02-STRAKE.o, -5.75), (v, s+6.02-STRAKE.o, low(v))], [(0, 1, 2, 3)], "darkmetal")
            hang = D.bay(Loose(), STRAKE, s+6.02, s+11.2, LEG_X-1.0, LEG_X+.98, -5.75)[0][3] if d else b[0][3]  # one pivot for every level
            wells += a+b
            doors += [(f"gear_%s_{tag}_doora", a[0], "gear", 0, .25, a[0][3]), (f"gear_%s_{tag}_doorb", b[0], "gear", 0, .25, hang)]
    sl = STRAKE.lines((3, 9, 18)[d], [e for h in wells for e in h[:2]])
    ql = STRAKE.qlines((40, 12, 8)[d], [e for h in wells for e in h[2:]])
    if d:
        ql = _thin(ql, .004)
    m = STRAKE.skin(sl, ql, lambda s, q: "tile" if q < .13 or q > .87 else "paint", strake.uv, holes=wells)
    m.join(P.slab([STRAKE.point(6, q)[::2] for q in np.linspace(0, 1, 25)[:-1]], 0, .02, "darkmetal").moved(chain(T(0, Y(6), 0), rot("x", 90))))
    m = trim(m, SX)
    out.join(both(m.join(box.outside), SX))
    for name, h, group, a, b, hang in doors:
        for sd, side in ((-1, "left"), (1, "right")):
            q = h if sd > 0 else (h[0], h[1], 1-h[3], 1-h[2])
            leaf_down(ship, Aside(STRAKE, sd*SX), q, name % side, group, a, b, hinge=hang if hang is None or sd > 0 else 1-hang)
    for i, s in enumerate(LIFT):
        for sd, side in ((-1, "left"), (1, "right")):
            x = sd*SX
            out.join(P.bell(1.15, 1.5, hoops=3 if fine() else 1, n=(32, 24, 16)[d]).at(x, Y(s), -7.8))
            if fine():
                for a in (45, 135, 225, 315):
                    c, e = math.cos(math.radians(a)), math.sin(math.radians(a))
                    out.join(P.rod((x+.45*c, Y(s)+.45*e, -6.45), (x+1.2*c, Y(s)+1.15*e, -6.0), .05, STEEL, 6)).join(P.box(.26, .26, .05, GREY, .01, (x+1.2*c, Y(s)+1.15*e, -6.03)))
            ship.engine(f"engine_lift_{side}_{i+1}", (x, Y(s), -7.8), (0, 0, -1), 1.15, "lift", .125, bay="lift")
    if d < 2:                                                      # no-step frames on top, seams of the edge tiles
        for a in (22, 45, 70, 92) if fine() else ():
            for sd in (-1, 1):
                hull, qq = Aside(STRAKE, sd*SX), (.40, .47) if sd > 0 else (.53, .60)
                m = Mesh()
                for s0, s1, q0, q1 in ((a, a+3, qq[0], qq[0]+.012), (a, a+3, qq[1]-.012, qq[1]), (a, a+.14, qq[0]+.012, qq[1]-.012), (a+2.86, a+3, qq[0]+.012, qq[1]-.012)):
                    m.join(STRAKE.skin(list(np.linspace(s0, s1, 3)), [q0, q1], D.GOLD, None, out=.012))
                out.join(m.at(hull.dx))
    paper = pal(BLUE, .5)
    for uv, side in ((pod.uv, 1), (lambda s, q: pod.uv(s, 1-q), -1)):
        m = TANK.skin(TANK.lines((2.5, 8, 9)[d], (42, 44, 45.6, 46.6, 46.9)), TANK.qlines((44, 14, 8)[d]), "paint", uv)
        m.join(P.slab([TANK.point(5, q)[::2] for q in np.linspace(0, 1, 33)[:-1]], 0, .02, "darkmetal").moved(chain(T(0, Y(5), 0), rot("x", 90))))
        trim(m, TX)
        if d < 2:
            for s in (8, 20, 31, 40.8):
                ring = [TANK.point(s, q, .03) for q in np.linspace(0, 1, 49)]
                ring = [p for p in ring[25:]+ring[1:25] if p[0]+TX > HULL.half_width(s, p[2])-.1]
                m.join(P.tube(ring, .07, STEEL, 6))
                for p in (ring[0], ring[-1]):
                    m.join(P.box(.5, .3, .22, GREY, .03, (p[0], p[1], p[2])))
        for k, col in enumerate(("lightred", "light", "lightred")):
            at = chain(T(0, Y(5)+.0, -1.9-1.5*k), rot("x", 90))
            m.join(P.lathe([(.50, 0), (.47, .10), (.28, .19), (0, .22)], col, 24).moved(at)).join(P.lathe([(.62, 0), (.62, .08), (.55, .12), (.50, .06)], STEEL, 24).moved(at))
        out.join(m.at(TX) if side > 0 else m.at(TX).mirrored())
        if d < 2:
            t = K.on_skin(D.split(K.letters("OXYGEN", .80, paper), .5), TANK, 27, TANK.q_at(27, -2.9, side < 0), side < 0, .012)
            out.join(t.at(side*TX))


def fins(ship, fin):
    out, d = ship.outside, detail()
    th = math.radians(24)
    nrm = (math.cos(th), 0, -math.sin(th))
    def sec(z, le, te, t):
        return ((10.3+(z+1.5)*.42, Y(le), z), (10.3+(z+1.5)*.42, Y(te), z), t, nrm)
    secs = [sec(-1.5, 28, 5.4, 1.1), sec(1.5, 23, 5.0, .95), sec(6, 17.5, 4.2, .8), sec(11, 13.2, 3.3, .6), sec(12.8, 11.4, 3.2, .5), sec(13.7, 9.6, 3.9, .35), sec(14, 8.0, 5.2, .15)]
    S = D.smooth(secs, (16, 5, 1)[d])
    right, left = (lambda p, r=r: r.uv(p[1]+ORIGIN, p[2]) for r in fin)
    band = lambda m: K.cut(m, D.FOREST_CUT, ((0, 0, 1), 9.2), ((0, 0, -1), -11.0))
    out.join(band(D.foil(S, right, under="paint", edge=.08, uv_under=left)))
    out.join(band(D.foil(S, left, under="paint", edge=.08, uv_under=right)).mirrored())
    for sd in (-1, 1):
        if d < 2:
            for under in (False, True):
                out.join(D.on_foil(D.split(K.letters("204", 1.3, D.INK), .6), D.foil_top(S, 2, under), 6.7, Y(10.6), along=(-1 if under else 1)*sd, side=sd, out=.012, swap=True))
            for z, o in ((2.5, .19), (5, .24), (7.5, .24)):        # hinges of the rudder line
                m = P.box(.10, 1.3, .30, GREY, .03).join(P.cyl(.10, .42, STEEL, 12).at(.05, -.55, -.21))
                m = m.turned("y", math.degrees(th)).at(10.3+(z+1.5)*.42+o, Y(5.9), z)
                out.join(m if sd > 0 else m.mirrored())
        out.join(P.nav_light("lightred", .22).at(sd*16.75, Y(6.5), 13.9))
        ship.lamp(f"light_fin_{'right' if sd > 0 else 'left'}", (sd*16.75, Y(6.5), 14.2), "#FF3A26", 2, 15, "nav")
        ship.lamp(f"light_side_{'right' if sd > 0 else 'left'}", (sd*13.1, Y(80), -6.5), "#54F08A" if sd > 0 else "#FF3A26", 2, 15, "nav")
        out.join(P.nav_light("lightgreen" if sd > 0 else "lightred", .2).turned("y", 90*sd).at(sd*12.95, Y(80), -6.7))


def _thin(v, gap):
    out = [v[0]]
    for a in v[1:]:
        if a-out[-1] > gap or a == v[-1]:
            out.append(a)
    return out


SILL = [(4.3, 33.2), (4.75, 35.2), (5.0, 37.2), (5.0, 39.2), (4.6, 41.2), (3.8, 43.0), (2.6, 44.5), (.95, 45.3)]
ROOF = [(4.1, 33.2), (4.5, 35.1), (4.7, 36.9), (4.65, 38.7), (4.25, 40.4), (3.45, 41.9), (2.35, 43.1), (.85, 43.8)]
SKIRT = [(6.0, 33.2), (6.5, 35.2), (6.8, 37.2), (6.8, 39.4), (6.3, 42.0), (5.2, 44.5), (3.5, 46.6), (1.3, 47.8)]
Z_SILL, Z_ROOF, Z_SKIRT = 3.2, 5.55, -.7


def cab(ship):
    D.cab(ship, SILL, ROOF, SKIRT, Z_SILL, Z_ROOF, Z_SKIRT, bar=.07, over=.4, thick=.3, blank=2, doorway=(.72, F5, F5+2.17))
    out = ship.outside
    top = Z_ROOF+.3
    if detail() < 2:
        r = lambda g, z: [(x, y+Y(97), z) for x, y in P.rounded(3.2-2*g, 4.4-2*g, .5, 4)]
        out.join(D.loops([r(0, top-.02), r(0, top+.10), r(.06, top+.14)], pal("#D8D0A8", .7), False, True))
        for x, s, w, l, h, c in ((-1.8, 101, 1.6, 1.2, .35, WHITE), (1.9, 100.5, 1.2, .9, .30, GREY)):
            r = lambda g, z: [(x+a, Y(s)+b, z) for a, b in P.rounded(w-2*g, l-2*g, .16, 3)]
            out.join(D.loops([r(-.06, top-.01), r(-.06, top+.05), r(0, top+.06), r(.03, top+h-.05), r(.09, top+h)], [DARK, DARK, c, c], False, True))
    out.join(P.lathe([(.36, 0), (.36, .10), (.28, .12)], DARK, 18).at(0, Y(101.3), top)).join(P.lathe([(.28, .10), (.28, .30), (.20, .43), (0, .48)], "lightamber", 18).at(0, Y(101.3), top))
    ship.lamp("light_beacon", (0, Y(101.3), top+.7), "#FFA23A", 3, 25, "nav")
    if fine():
        for x in (-2.8, 2.8):
            out.join(P.lathe([(.16, 0), (.16, .04), (.06, .10), (.05, .2)], DARK, 12).at(x, Y(96), top)).join(P.rod((x, Y(96), top), (x, Y(95.6), top+2.4), .030, STEEL, 6))
        for i in (5, 6):                                           # wipers: a spindle on the sill, an arm just off the glass
            for sd in (-1, 1):
                a, b, c, e = (np.array([sd*p[0], p[1], z]) for p, z in ((SILL[i], Z_SILL), (ROOF[i], Z_ROOF), (SILL[i+1], Z_SILL), (ROOF[i+1], Z_ROOF)))
                g = lambda u, v: a+(b-a)*v+((c+(e-c)*v)-(a+(b-a)*v))*u
                n = np.cross(g(1, 0)-g(0, 0), g(0, 1)-g(0, 0))
                n *= (1 if n[1] > 0 else -1)/np.linalg.norm(n)
                p, q = g(.5, .05)+n*.12, g(.28, .60)+n*.07
                out.join(P.rod(g(.5, .05)-n*.05, p+n*.03, .035, DARK, 10)).join(P.rod(p, q, .016, BLACK, 6))
                u, v = g(.28, .36)+n*.03, g(.28, .86)+n*.03
                out.join(P.rod(u, v, .018, BLACK, 6)).join(P.rod(q, (u+v)/2, .012, BLACK, 6))
    for x in (-4.9, 4.9):
        if detail() < 2:
            out.join(P.box(.5, .4, .4, WHITE, .06, (x, 40.8, Z_SILL-.35))).join(P.box(.42, .05, .32, DARK, .01, (x, 41.01, Z_SILL-.35)))
            for e in (-.10, .10):
                out.join(P.lathe([(.085, 0), (.085, .03), (.07, .035), (.07, .02), (0, .02)], [STEEL, STEEL, STEEL, "light"], 14).turned("x", -90).at(x+e, 41.03, Z_SILL-.35))
        ship.lamp(f"light_landing_{'right' if x > 0 else 'left'}", (x, 41.2, Z_SILL-.35), "#FFF4E0", 8, 120, "landing", (0, 1, -.5))


def roof(ship):
    out, d = ship.outside, detail()
    top = lambda s: HULL.point(s, .5)[2]
    for s, r in ((86, 1.9), (45, 1.5)):                        # green domes
        out.join(P.lathe([(r*1.12, -.16), (r*1.12, .08), (r*1.10, .12), (r, .16)], WHITE, (48, 28, 14)[d]).join(P.lathe([(r*math.cos(a), .15+.88*math.sin(a)) for a in np.linspace(0, math.pi/2, (9, 5, 3)[d])], pal(D.FOREST, .3), (48, 28, 14)[d])).at(0, Y(s), top(s)))
        if fine():
            for k in range(12):
                a = k*math.pi/6
                out.join(P.cyl(.045, .03, DARK, 6).at(r*1.06*math.cos(a), Y(s)+r*1.06*math.sin(a), top(s)+.13))
    cap = Hull([(0, 1.5, -1.2, 1.2, 0, 2, 2), (16.5, 1.5, -1.2, 1.2, 0, 2, 2)], 0, round_nose=2.6)
    m = cap.skin(cap.lines((2, 4, 9)[d], (14.6, 15.4, 16.0, 16.35, 16.47)), cap.qlines((36, 12, 6)[d]), pal(BLUE, .45))
    m.join(P.slab([cap.point(0, q)[::2] for q in np.linspace(0, 1, 37 if d == 0 else 13)[:-1]], 0, .02, DARK).moved(rot("x", 90)))
    if d < 2:
        for s in (2, 5, 8, 11, 13.6):
            m.join(P.tube([cap.point(s, q, .03) for q in np.linspace(.12, .88, 25)], .05, WHITE, 6))
    if fine():
        for x in (-.6, 0, .6):
            m.join(D.pipe([(x, 0, 0), (x, -.5, 0), (x, -.5, -1.9)], .09, (COPPER, STEEL, STEEL)[round(x/.6)+1], .25))
    out.join(m.at(0, Y(56), top(60)+.75))                      # emergency air: the blue pod on top
    for s in (59, 69):
        out.join(P.box(2.4, .5, .9, GREY, .05, (0, Y(s), top(s)+.02)))
    for k, (s, x) in enumerate(((50, 4.2), (77, 4.2), (50, -4.2), (77, -4.2))):   # floodlight masts
        z = HULL.point(s, Q(s, 3.6))[2]
        e = math.copysign(1, x)
        a, b = (e*(HULL.half_width(s, z)-.2), Y(s), z), (e*8.8, Y(s), z+4.4)
        out.join(P.rod(a, b, .11, GREY, 12))
        if d < 2:
            lo = (e*(HULL.half_width(s, z-1.6)-.1), Y(s), z-1.6)
            out.join(P.rod(lo, tuple(np.array(a)*.55+np.array(b)*.45), .06, GREY, 8)).join(P.lathe([(.26, 0), (.26, .10), (.14, .22)], GREY, 14), P.between((a[0]+e*.12, a[1], a[2]+.12), b))
        out.join(P.box(.5, 2.4, .16, DARK, .03, (b[0], b[1], b[2])))
        for j in (-.75, 0, .75):
            if d < 2:
                g = P.lathe([(0, 0), (.20, .02), (.27, .10), (.28, .30), (.25, .31), (.23, .26), (0, .24)], [WHITE]*4+[STEEL, "light"], 18)
                out.join(g.turned("y", 90*e+25*e).at(b[0]+e*.02, b[1]+j, b[2]-.30)).join(P.box(.08, .5, .06, STEEL, 0, (b[0], b[1]+j, b[2]-.1))).join(P.box(.08, .06, .30, STEEL, 0, (b[0]+e*.05, b[1]+j-.24, b[2]-.22)))
            else:
                out.join(P.box(.35, .55, .5, "light", 0, (b[0]+e*.1, b[1]+j, b[2]-.2)))
        ship.lamp(f"light_flood_{k+1}", (b[0]+e*.4, b[1], b[2]-.3), "#FFF4E0", 10, 45, "landing", (e*.5, 0, -1))
    for k in range(4):                                         # heat panels: shut lines on the roof, folding up in flight
        s = 14+k*7.2
        for sd, side in ((-1, "left"), (1, "right")):
            xi = sd*.7
            zi = HULL.point(s, Q(s, top(s)-.001))[2]
            p = ship.part(f"panel_{side}_{k+1}", (xi, Y(s+3), zi+.12))
            xs = np.linspace(.7, 4.4, 2 if d == 2 else 9)
            v = []
            for off in (.10, .03):
                for ss in (s, s+6):
                    v += [(sd*x-xi, Y(ss)-Y(s+3), _roof_z(ss, x)+off-zi-.12) for x in xs]
            n = len(xs)
            f = []
            for j in range(n-1):
                a, b, c_, e_ = j, j+1, n+j+1, n+j
                f += [(a, b, c_, e_), (2*n+a, 2*n+e_, 2*n+c_, 2*n+b)]
            for a, b in ((0, n-1), (n-1, 2*n-1), (2*n-1, n), (n, 0)):
                f.append((a, 2*n+a, 2*n+b, b))
            if sd < 0:
                f = [t[::-1] for t in f]
            p.add(v, f, pal("#4A4644", .55, .2))
            if fine():
                for e in (-2.2, 0, 2.2):
                    p.join(P.cyl(.07, .7, STEEL, 10).turned("x", 90).at(0, e+.35, -.02)).join(P.box(.6, .5, .03, GREY, .006, (sd*.3, e, _roof_z(s+3, 1.0)+.115-zi-.12)))
            ship.moves(p, "panels", turn=-sd*62, axis="y", start=.1*k, end=.6+.1*k)
    if fine():
        for s in (20, 34, 48, 76, 90):                         # hold rails for crew walking the spine
            for x in (-.5, .5):
                out.join(P.tube([(x, Y(s-2), top(s-2)-.02), (x, Y(s-2), top(s-2)+.35), (x, Y(s+2), top(s+2)+.35), (x, Y(s+2), top(s+2)-.02)], .03, YELLOW, 7, .12))


def _roof_z(s, x):
    """Height of the roof at half width x."""
    q = np.interp(x, [HULL.point(s, .5-t)[0] for t in np.linspace(0, .2, 30)], np.linspace(0, .2, 30))
    return HULL.point(s, .5-float(q))[2]


def nose(ship):
    out = ship.outside
    for port in (False, True):
        tag = "left" if port else "right"
        D.thruster(ship, HULL, f"engine_small_{tag}_1", 104.9, Q(104.9, -3.0, port), .75, .26)
        m = D.on_hull(HULL, 104.9, Q(104.9, -8.2, port), .1)         # the low pair stands proud: the hull curves into a cup
        if detail() < 2:
            out.join(P.thruster_block(2, 2, .75, .26), m)
        ship.engine(f"engine_small_{tag}_2", m[:3, 3]+m[:3, 2]*.05, m[:3, 2], .26, "small")
        D.thruster(ship, HULL, f"engine_small_{tag}_3", 7.5, Q(7.5, 2.4, port), .75, .26)
        if fine():
            e = -1 if port else 1
            for z in (-2.4, -4.6, -7.0):                       # hinges at the green collar
                m = D.on_hull(HULL, 110.1, Q(110.1, z, port), .01)
                for y in (-.24, 0, .24):
                    out.join(P.cyl(.13, .22, GREEN if y else STEEL, 14, bevel=.02).turned("x", 90).at(0, y+.11, .12), m)
                for x in (-.62, .62):
                    out.join(P.box(1.0, .62, .08, GREEN, .03, (x*e, 0, .06)), m)
                    for a in (-.3, .3):
                        for b in (-.2, .2):
                            out.join(P.cyl(.04, .03, STEEL, 6).at(x*e+a, b, .09), m)
            for s, z in ((58, -1.35), (72, -1.35), (90, -1.35), (96, -3.0)):    # grab rails
                out.join(D.handle(2.2, YELLOW, .035, .16), D.on_hull(HULL, s, Q(s, z, port), .0))
    for s, x in ((92, 0), (28, 0)):
        ship.engine(f"engine_small_top_{int(s)}", (x, Y(s), HULL.point(s, .5)[2]), (0, 0, 1), .26, "small")
        if detail() < 2:
            out.join(K.thrusters(2, 1, .75, .26), D.on_hull(HULL, s, .5))
    ship.mark("nose", (0, Y(120), -5.7))


def gear(ship):
    """All five legs swing forward into their wells. The four-wheel bogies stay level as they go, so they lie flat."""
    for name, x, s, piv, r in (("gear_nose", 0, NOSE_LEG, -10.4, .85), ("gear_right_aft", SX+LEG_X, 33.6, -6.6, .9), ("gear_left_aft", -SX-LEG_X, 33.6, -6.6, .9),
                               ("gear_right_mid", SX+LEG_X, 60, -6.6, .9), ("gear_left_mid", -SX-LEG_X, 60, -6.6, .9)):
        p = ship.part(name, (x, Y(s), piv))
        ln = piv-GROUND
        fold = 89.4 if x else 88                                   # the bogies go up far enough to clear their doors
        ship.moves(p, "gear", turn=-fold, axis="x", rest=1, start=.25)
        ship.foot(name, (x, Y(s), GROUND))
        if detail() == 2:
            p.join(P.rod((0, 0, 0), (0, 0, r-ln), .3, WHITE, 6)).join(P.cyl(r, 1.6, "rubber", 10).turned("y", 90).at(-.8, 0, r-ln))
            continue
        p.join(leg(ln, r, bool(x)))
        if x:
            g = ship.part(f"{name}_bogie", (x, Y(s), GROUND+r), parent=name)
            g.join(bogie(r, .5))
            ship.moves(g, "gear", turn=fold, axis="x", rest=1, start=.25)
        else:
            for e in (-1, 1):
                p.join(wheel(r, .5, e).at(e*.42, 0, r-ln))


def docks(ship, dock, hull):
    """Rescue docks on both sides of deck 3: a collar that slides out to meet the other craft."""
    for h, sd, side in ((dock[0], 1, "right"), (dock[1], -1, "left")):
        x = HULL.half_width(DOCK_S, F3+1)
        if detail() < 2:
            ship.outside.join(HULL.jamb(*h, .17, D.GOLD))
        w = 1.4
        for e, tag in ((1, ""), (-1, "_b")):                       # two leaves part along the wall inside, clear of the windows
            p = ship.part(f"door_dock_{side}{tag}", (sd*(x-.25), Y(DOCK_S)+e*w/4, F3))
            if detail():
                p.join(P.box(.07, w/2-.004, 2.10, WHITE, 0, (0, 0, 1.07)))
            else:
                p.join(D.leaf(w/2-.004, 2.10, GREEN, .07, (.34, .50), D.CABINET, 1.55, True).at(z=.02).turned("z", -90*e))
                for t in (-.2, .2):                                # hangers up into the track
                    p.join(P.box(.02, .06, .10, STEEL, .003, (0, t, 2.15)))
            ship.moves(p, f"door_dock_{side}", slide=e*.72, axis="y")
            ship.moves(p, f"dock_{side}", slide=e*.72, axis="y")
        ship.door(f"door_dock_{side}", (sd*(x-.25), Y(DOCK_S), F3), (w, 2.1), ("dock", "outside"), True, seconds=2.5)
        ship.solid((sd*(x-.25), Y(DOCK_S), F3+1.05), (.12, w, 2.1), door=f"door_dock_{side}")
        ship.dock(side, (sd*(x+.42), Y(DOCK_S), F3), (sd, 0, 0), (w, 2.1), f"door_dock_{side}", f"dock_{side}", seconds=3)
        c = ship.part(f"collar_{side}", (sd*x, Y(DOCK_S), F3+1.05))
        k = (6, 3, 1)[detail()]
        r = lambda g, z: [(a, b, z) for a, b in P.rounded(3.0-2*g, 3.0-2*g, .70-g*.7, k)]
        i = lambda g, z: [(a, b, z) for a, b in P.rounded(2.3-2*g, 2.5-2*g, .45, k)]
        m = D.loops([i(0, -.03), r(0, -.03), r(0, .26), r(.05, .30), r(.09, .30), r(.09, .40), r(.14, .43), r(.24, .43), r(.28, .39), r(.28, .30), i(0, .30), i(0, -.03)],
                    [GREY, GREY, GREY, GREY, BLACK, BLACK, BLACK, BLACK, BLACK, GREY, GREY], smooth=False)
        if fine():
            for u, v in ((-1, 0), (1, 0), (0, -1), (0, 1)):        # guide horns and catches
                m.join(P.box(.22+.34*abs(v), .22+.34*abs(u), .16, YELLOW, .03, (u*1.33, v*1.36, .37))).join(P.cyl(.07, .16, STEEL, 12, r2=.04, bevel=.01).at(u*1.33, v*1.36, .44))
        c.join(m.turned("z", 90).turned("y", 90*sd))
        ship.moves(c, "dock", slide=sd*1.3, axis="x")
        for n, by in enumerate((.88, .46, .05)) if fine() else ():  # three sleeves, one inside the other, close the way between hull and collar
            f = ship.part(f"collar_{side}_{n+1}", (sd*x, Y(DOCK_S), F3+1.05))
            e = lambda g, z: [(a, b, z) for a, b in P.rounded(2.28-.10*n-2*g, 2.48-.10*n-2*g, .43-.05*n, 4)]
            m = D.loops([e(.035, .0), e(.01, .0), e(.01, .40), e(0, .40), e(0, .44), e(.035, .44), e(.035, .0)], [GREY, GREY, STEEL, STEEL, STEEL, DARK], smooth=False)
            f.join(m.turned("z", 90).turned("y", 90*sd))
            ship.moves(f, "dock", slide=sd*by, axis="x")
        ship.mark(f"dock_{side}", (sd*(x+.42), Y(DOCK_S), F3+1.05))
        for e in (-1, 1):
            ship.outside.join(P.nav_light("lightgreen", .1).turned("y", 90*sd).at(sd*(HULL.half_width(DOCK_S, -1.55)-.02), Y(DOCK_S)+e*1.75, -1.55))


def belly_ramp(ship):
    """Wide ramp in the belly for stretchers and ambulances. Hinge at the aft end; the foot points at the nose."""
    s0, s1 = RAMP
    zb = HULL.point(63, 0)[2]
    top = zb+.3
    piv = (0, Y(s0), zb+.15)
    p = ship.part("door_ramp", piv)
    d = detail()
    out = ship.outside
    ln = s1-s0
    v = [(x, y, z) for z in (zb, top) for x, y in ((-RAMP_X+.008, 0), (RAMP_X-.008, 0), (RAMP_X-.008, ln-.008), (-RAMP_X+.008, ln-.008))]  # no wider, or light comes through
    p.add([(a, b, c-piv[2]) for a, b, c in v], [(3, 2, 1, 0)], "tile")
    p.add([(a, b, c-piv[2]) for a, b, c in v], [(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7), (4, 5, 6, 7)], pal("#5F5F5C", .7, .2))
    if d < 2:
        for x in (-1, 1):
            p.join(P.box(.10, ln-.08, .12, YELLOW, .02, (x*(RAMP_X-.09), ln/2-.01, .21)))                       # kerbs
        for k in range(19):                                    # grip bars
            p.join(P.box(2*RAMP_X-.5, .06, .03, DARK, 0, (0, .4+k*.56, .162)))
        p.join(P.box(2*RAMP_X-.12, .22, .10, "rubber", .03, (0, ln-.12, .10)))
    if fine():
        for x in (-1.8, -.6, .6, 1.8):                         # hinge barrels, ribs below them
            p.join(P.cyl(.09, .7, STEEL, 14, bevel=.01).turned("y", 90).at(x-.35, 0, .0))
    ship.moves(p, "door_ramp", turn=-SLOPE, axis="x")
    ship.door("door_ramp", (0, Y(s0)+1, F1), (2*RAMP_X, 2.8), ("triage", "outside"), True, seconds=7)
    ship.solid((0, Y(s0)+ln/2, zb+.15), (2*RAMP_X, ln, .3), kind="floor", door="door_ramp")
    a = math.radians(SLOPE)
    c = np.array(piv)+np.array([0, math.cos(a), -math.sin(a)])*ln/2
    ship.solid(c, (2*RAMP_X-.06, ln, .3), rot("x", -SLOPE), "ramp", "door_ramp", "open")
    foot = Y(s0)+ln*math.cos(a)
    ship.entry("ramp", (0, foot+1.6, GROUND), "door_ramp")
    # walls of the well between belly and deck
    for x in (-RAMP_X, RAMP_X):
        e = math.copysign(1, x)
        out.add([(x, Y(s0-2), zb), (x, Y(s1), zb), (x, Y(s1), F1), (x, Y(s0-2), F1)], [(0, 1, 2, 3) if e < 0 else (3, 2, 1, 0)], D.GOLD)
        ship.solid((x+e*.1, Y((s0+s1)/2-1), (zb+F1)/2), (.2, s1-s0+2, F1-zb))
        if fine():
            for s in np.arange(s0+.6, s1, 1.35):
                out.join(P.box(.05, .09, F1-top-.08, GREY, .01, (x-e*.015, Y(float(s)), (top+F1)/2-.01)))   # ends over the ramp's edge
    out.add([(-RAMP_X, Y(s1), zb), (RAMP_X, Y(s1), zb), (RAMP_X, Y(s1), F1), (-RAMP_X, Y(s1), F1)], [(0, 1, 2, 3)], DARK)
    for x in (-1, 1):                                          # seals just over the shut ramp, so no light comes round it
        out.join(P.box(.035, ln, .02, "rubber", 0, (x*(RAMP_X-.0175), Y(s0)+ln/2, top+.012)))
    out.join(P.box(2*RAMP_X, .035, .02, "rubber", 0, (0, Y(s1)-.0175, top+.012)))
    ship.lamp("light_ramp", (0, Y(s1)-.5, zb-.3), "#FFF4E0", 5, 14, "landing", (0, -.3, -1))
    # the control for people on the ground hangs on a pole that folds up against the belly with the wheels
    x, yy, hang = RAMP_X+.9, foot-1.2, GROUND+1.45
    p = ship.part("gear_post", (x, yy, zb-.06))
    ship.moves(p, "gear", turn=-89, axis="x", rest=1, start=.1, end=.6)
    if d < 2:
        p.join(P.cyl(.045, zb-.06-hang-.10, YELLOW, 14).at(0, 0, hang+.10-zb+.06)).join(P.cyl(.10, .34, STEEL, 14, bevel=.01).turned("y", 90).at(-.17, 0, 0))
        for e in (-1, 1):
            out.join(P.box(.04, .26, .22, GREY, .01, (x+e*.20, yy, zb-.04)))
        out.join(P.box(.60, .50, .03, GREY, .008, (x, yy, zb-.01)))
        b = Loose(ship)
        D.door_button(b, "door_ramp", (x, yy+.10, hang), (0, 1, 0))
        p.join(b.outside.at(-x, -yy, -zb+.06))


def lumps(ship):
    q = (0, .06, .12, .2, .25, .32, .4, .46, .5, .54, .6, .68, .75, .8, .88, .94)
    for name, a in (("tail", (3, 14, 26)), ("middle", (26, 57, 91)), ("bow", (91, 99, 106, 113, 118, 120))):
        ship.shape(name, [HULL.point(s, k) for s in a for k in q])
    for sd in (-1, 1):
        t = "right" if sd > 0 else "left"
        ship.shape(f"strake_{t}", [(p[0]+sd*SX, p[1], p[2]) for s in (6, 14, 100, 108, 113) for p in (STRAKE.point(s, k/8) for k in range(8))])
        ship.shape(f"tank_{t}", [(p[0]+sd*TX, p[1], p[2]) for s in (5, 9, 41, 45) for p in (TANK.point(s, k/8) for k in range(8))])
        ship.shape(f"fin_{t}", [(sd*(10.3+(z+1.5)*.42+e*.4), Y(s), z) for z, a, b in ((-1.5, 28, 5.4), (6, 17.5, 4.2), (14, 8, 5.2)) for s in (a, b) for e in (-1, 1)])
    ship.shape("cab", [(e*x, y, Z_ROOF+.3) for x, y in ROOF for e in (-1, 1)]+[(e*x, y, Z_SKIRT) for x, y in SKIRT for e in (-1, 1)])


# ================================================================ inside
def door(name, at, joins, w=1.6, **k):
    return dict(name="door_"+name, at=at, w=w, h=2.15, joins=joins, **k)


STAIR = (74.4, 5.2)                                            # start, run
LANE = 3.1


def inside(ship):
    k = Decks(ship, HULL)
    win3, win4, dock, ramp, top = holes()
    a, b = STAIR[0]+.9, STAIR[0]+STAIR[1]
    port, stbd = (a, b, -LANE-.72, -LANE+.72), (a, b, LANE-.72, LANE+.72)
    up5 = (85.3, 89.5, -LANE-.72, -LANE+.72)
    well = (RAMP[0]-1.9, RAMP[1], -RAMP_X, RAMP_X)
    lift = (74.0, 77.2, 4.75, 7.0)

    # decks: floor, ceiling, lining
    for z, s0, s1, fl, cl, wins, drs, cuts in ((F1, 26, 95, [well], [port, lift], [], [], (40, 70, 82)), (F2, 26, 95, [port, lift], [stbd, lift], [], [], (42, 51, 60, 70, 82)),
                                         (F3, 30, 95, [stbd, lift], [port, lift], win3+dock, dock, (44, 60, 70, 82)), (F4, 46, 93, [port, lift], [up5], win4, [], (58, 70, 82))):
        k.deck(z, H, s0, s1, fl, cl, wins, drs, cuts)
        for h in {port, stbd, lift, up5}.intersection(cl):     # edges between a ceiling and the floor above
            for x, f in ((h[2], (0, 1, 2, 3)), (h[3], (3, 2, 1, 0))):
                ship.inside.add([(x, Y(h[0]), z+H), (x, Y(h[1]), z+H), (x, Y(h[1]), z+3.3), (x, Y(h[0]), z+3.3)], [f], "lining")
            for s, f in ((h[0], (3, 2, 1, 0)), (h[1], (0, 1, 2, 3))):
                ship.inside.add([(h[2], Y(s), z+H), (h[3], Y(s), z+H), (h[3], Y(s), z+3.3), (h[2], Y(s), z+3.3)], [f], "lining")
    ends = {26: (F1, F2), 30: (F3,), 46: (F4,), 95: (F1, F2, F3), 93: (F4,)}
    for s, zs in ends.items():
        for z in zs:
            k.cross(s, z, z+H)

    def full(name, label, s0, s1, z, n):
        w = min(k.hw(s, z+.4) for s in (s0, (s0+s1)/2, s1))
        ship.room(name, label, (-w, Y(s0), z), (w, Y(s1), z+H), n)

    def half(name, label, s0, s1, side, z, n, c=1.45):
        w = min(k.hw(s, z+.4) for s in (s0, s1))
        ship.room(name, label, (min(side*c, side*w), Y(s0), z), (max(side*c, side*w), Y(s1), z+H), n)

    # ---- stair hall on every deck, with the bed lift to starboard and a washroom to port
    fwd = {1: "suits", 2: "burns", 3: "dayroom", 4: "ops"}
    aft = {1: "triage", 2: "corridor", 3: "dock", 4: "mess"}
    for n, z in ((1, F1), (2, F2), (3, F3), (4, F4)):
        hall, wash = f"stairs_{n}", f"wash_{n}"
        k.cross(70, z, z+H, doors=[door(f"hall_{n}", 0, (aft[n], hall), 1.8)], rooms=(-4.6, 4.6))
        k.cross(82, z, z+H, doors=[door(f"fore_{n}", 0, (hall, fwd[n]), 1.8)], rooms=(-4.6, 4.6))
        k.long(-4.6, 70, 82, z, z+H, [door(wash, 72.4, (hall, wash), 1.0)])
        k.long(4.6, 70, 82, z, z+H, [door(f"lift_{n}", 75.6, (hall, "lift"), 1.7, stripe=YELLOW, slide=-1)])
        k.cross(73.9, z, z+H, x0=4.6)
        k.cross(77.3, z, z+H, x0=4.6)
        k.long(7.1, 73.9, 77.3, z, z+H, rail=False)
        ship.room(hall, "Stairs", (-4.5, Y(70), z), (4.5, Y(82), z+H), n)
        ship.room(wash, "Washroom", (-min(k.hw(70, z+.4), 7.6), Y(70), z), (-4.7, Y(82), z+H), n)
        k.lights(hall, 70, 82, z+H, (-1.2, 1.2), energy=.6)       # lamps of the next deck shine up and down the stairwell too
        k.lights(wash, 70, 82, z+H, (-6.0,), 4, energy=.7)
        washroom(ship, k, z)
        ship.term(f"term_lift_{n}", (4.45, Y(74.4), z+1.2), "lift", (-1, 0, 0))
        m = P.box(.14, .03, .28, BLACK, .008, (0, .015, 0))
        for e, c in ((-1, "lightamber"), (1, "lightgreen")):
            m.join(P.lathe([(.030, 0), (.030, .006), (.022, .012), (0, .012)], c, 12).turned("x", -90).at(0, .03, e*.06))
        k.put(m, 4.54, 74.4, z+1.25, 90, solid=False)
        if n < 4:
            x = -LANE if n % 2 else LANE
            k.stair(x, STAIR[0], STAIR[1], z, z+3.3)
            k.guard(a, b, x-.72, x+.72, z+3.3)
        if n == 1 or n == 3:
            k.put(planter(n), 4.05, 81.45, z)
    # the lift car, waiting on deck 1
    x0, x1, y0, y1 = lift[2]+.06, lift[3]-.06, Y(lift[0])+.06, Y(lift[1])-.06
    car = ship.part("lift_main", ((x0+x1)/2, (y0+y1)/2, F1), where="inside")
    w, l = x1-x0, y1-y0
    car.join(P.box(w, l, .08, DARK, 0, (0, 0, -.02))).join(P.box(w-.1, l-.1, .006, "rubber", 0, (0, 0, .023))).join(P.box(.05, l, 2.5, D.CABINET, 0, (w/2, 0, 1.25)))
    for e in (-1, 1):                                          # padded walls, a rail on brackets, kick boards
        car.join(P.box(w, .05, 2.5, D.CABINET, 0, (0, e*l/2, 1.25))).join(P.box(w-.1, .02, .5, D.BLUE, .008, (0, e*(l/2-.034), .55)))
        car.join(D.wall_bar(w-.3, .07, STEEL, .016).turned("z", 180 if e > 0 else 0).at(0, e*(l/2-.025), 1.0))
    car.join(P.box(.02, l-.1, .5, D.BLUE, .008, (w/2-.034, 0, .55))).join(D.wall_bar(l-.4, .07, STEEL, .016).turned("z", 90).at(w/2-.025, 0, 1.0))
    g = P.box(.22, .03, .42, PANEL, .008, (0, .015, 0))
    for j in range(5):
        g.join(P.lathe([(.022, 0), (.022, .006), (.016, .010), (0, .010)], "lightgreen" if j else "lightamber", 10).turned("x", -90).at(0, .03, .14-j*.07))
    car.join(g.at(-w/2+.35, -l/2+.025, 1.35))
    car.join(P.box(w, l, .06, WHITE, 0, (0, 0, 2.5))).join(P.box(.66, 1.66, .03, GREY, .006, (0, 0, 2.46))).join(P.box(.6, 1.6, .01, "light", 0, (0, 0, 2.442)))
    ship.moves(car, "lift_main", slide=9.9, axis="z")
    ship.data["lifts"].append({"name": "lift_main", "part": "lift_main", "group": "lift_main", "stops": [0, 1/3, 2/3, 1],
                               "size": [round(w, 3), round(l, 3)], "seconds": 12})
    ship.room("lift", "Bed lift", (x0, y0, F1), (x1, y1, F4+2.45), 1)
    ship.solid(((x0+x1)/2, (y0+y1)/2, F1-.02), (w+.1, l+.1, .08), kind="floor")

    boards = 0
    for z, spans in ((F1, ((40, 70), (82, 95))), (F2, ((26, 42), (82, 95))), (F3, ((30, 44), (44, 60), (60, 70), (82, 95))), (F4, ((58, 70),))):
        for s0, s1 in spans:
            if z != F3:                                        # windows need the wall on deck 3
                D.strap_rail(ship, HULL, s0+.1, s1-.1, z+1.0, .215)
            for s, turn in ((s0+.09, 0), (s1-.09, 180)):
                e = 1 if turn == 0 else -1
                for x0, x1 in ((-6.2, -1.6), (1.6, 6.2)):      # cross walls: rail, and a board of notices
                    k.put(P.box(x1-x0, .05, .12, GREEN, .012, (0, .012, .92)), (x0+x1)/2, s, z, turn, solid=False)
                boards += 1
                k.put(board(boards-1), e*2.3, s, z+1.55, turn, solid=False)
    for x, c in ((-.95, MED), (.95, GREEN)):                   # floor lines lead to theatres and wards
        k.put(P.box(.09, 27.6, .006, c), x, 56, F2+.003, solid=False)
    deck1(ship, k, full, well)
    deck2(ship, k, full, half)
    deck3(ship, k, full)
    deck4(ship, k, full, up5)
    bridge(ship, k, up5)


NOTICES = ("gannet_rule blood hands", "stretcher visiting mask", "shifts mask", "stretcher chaplain",                  # triage, suits
           "stairs thanks quiet", "menu_ward visiting ward_rota", "hands quiet bear_found", "ward_rota thanks_child",     # recovery, burns
           "crate_meds shifts", "hands blood", "lost_bear menu_ward visiting", "ward_rota stairs thanks",                 # laboratory, long ward
           "stretcher gannet_rule", "crate_meds mask", "choir thanks_child bear_found", "chaplain lost_bear",             # docks, day room
           "choir shifts menu_ward", "chaplain thanks gannet_rule")                                                       # mess


def board(n):
    """Cork board in a wooden frame with pinned notices, and a clock beside it; wall at y = 0."""
    rng = np.random.default_rng(n+1)
    m = P.box(1.06, .046, .66, pal("#A9814F", .9), 0, (0, -.007, 0))
    for x, z, w, h in ((0, .345, 1.14, .05), (0, -.345, 1.14, .05), (.545, 0, .05, .64), (-.545, 0, .05, .64)):
        m.join(P.box(w, .062, h, "wood", 0, (x, .001, z)))
    if fine():
        names = NOTICES[n].split()
        for j, name in enumerate(names):
            x, z = (j-(len(names)-1)/2)*.345, float(rng.uniform(-.09, .09))
            m.join(paper(name, x, z, .0175, float(rng.uniform(-3, 3))))
            m.join(P.lathe([(.005, .018), (.010, .034), (0, .036)], (RED, YELLOW, MED, WHITE)[(j+n) % 4], 5).turned("x", -90).at(x, 0, z+sheet_size("gannet", name)[1]*.575-.014))
        m.join(clock().at(.88, 0, .12))
    return m


def clock():
    """Wall clock facing +Y, back at y = 0."""
    m = P.lathe([(.17, -.03), (.17, .03), (.152, .022)], DARK, 20).join(P.lathe([(.152, .022), (0, .022)], WHITE, 20))
    for k in range(12):
        a = k*math.pi/6
        ln = .032 if k % 3 == 0 else .018
        m.join(D._flat(ln, .008, BLACK).turned("z", math.degrees(a)).at((.140-ln/2)*math.cos(a), (.140-ln/2)*math.sin(a), .0232))
    for a, ln, w in ((60, .075, .010), (125, .115, .007)):
        m.join(P.box(ln, w, .002, BLACK, 0, (ln/2-.012, 0, .025)).turned("z", a))
    return m.join(P.cyl(.010, .006, RED, 8).at(0, 0, .024)).turned("x", -90)


def toilet(back=0.0):
    """Pan and cistern, wall at y = 0, or `back` behind it."""
    def oval(rx, ry, cy, z):
        return [(rx*math.cos(t), cy+ry*math.sin(t)*(1 if math.sin(t) > 0 else .8), z) for t in np.linspace(0, 2*math.pi, 12, endpoint=False)]
    m = D.loops([oval(.12, .20, .30, 0), oval(.11, .18, .30, .12), oval(.19, .25, .36, .37), oval(.19, .25, .36, .40), oval(.13, .18, .37, .40), oval(.05, .06, .32, .22)], WHITE, True, True)
    m.join(D.loops([oval(.195, .255, .36, .40), oval(.195, .255, .36, .418), oval(.185, .245, .36, .424), oval(.13, .18, .37, .424), oval(.13, .18, .37, .40)], D.CABINET))
    m.join(D.pad(.38, .16, .38, WHITE, .03).at(0, .085, .59)).join(P.box(.40, .18, .03, WHITE, .010, (0, .09, .785))).join(P.lathe([(.022, 0), (.022, .008), (0, .010)], STEEL, 10).at(0, .09, .80))
    m.join(P.box(.05, .04, .03, STEEL, 0, (-.10, .14, .42))).join(P.box(.05, .04, .03, STEEL, 0, (.10, .14, .42)))
    m.join(P.box(.30, back+.04, .30, WHITE, 0, (0, .01-back/2, .60))).join(P.box(.14, .12, .02, STEEL, .004, (.42, .06, .78))).join(P.box(.17, back+.02, .17, WHITE, .004, (.42, .01-back/2, .735))).join(P.lathe([(.022, -.055), (.055, -.055), (.055, .055), (.022, .055)], D.SHEET, 14, True, True).turned("y", 90).at(.42, .075, .72))
    return m


def washroom(ship, k, z):
    for j in range(4):                                         # stalls: panels on feet, a door frame at the open side
        s, x = 75.2+j*1.5, -6.55 if z > -10 else -6.4
        wide = (k.hw(s, z+.3)+x)*2+.0
        k.put(P.box(1.5, .035, 1.85, TEAL, .008, (0, 0, 1.12)), x, s, z)
        k.put(P.box(.06, .06, 2.08, STEEL, .008, (0, 0, 1.04)), x+.75, s, z)
        k.put(P.box(.05, .05, .2, STEEL, 0, (0, 0, .1)), x-.55, s, z, solid=False)
        if j < 3:
            k.wall_put(lambda b: toilet(b(.7)), s+.75, z, -1)
    k.ins.join(P.box(.05, 4.5, .05, STEEL, .008, ((-6.55 if z > -10 else -6.4)+.75, Y(77.45), z+2.1)))
    for j in range(3) if fine() else ():                       # stall curtains drawn half back
        c = D.curtain(.55, 1.72, TEAL, 5, .03).turned("z", 90)
        k.put(c, (-6.55 if z > -10 else -6.4)+.75, 75.2+j*1.5+.38, z+.33, solid=False)
    m = D.cupboard(1.9, .46, .84, 0, 3, handle=DARK, sink=(-.72, .72, .08, .40) if fine() else None)
    if fine():
        holes_ = [[(x+e, y+.24) for x, y in P.rounded(.408, .308, .05, 4)] for e in (-.5, .5)]
        m.join(D.counter(1.92, .5, .875, mat=WHITE, holes=holes_))
        for e in (-.5, .5):
            m.join(D.basin(deep=.13).at(e, .24, .875)).join(D.tap().at(e, .05, .875))
            m.join(P.box(.76, .012, .72, GREY, .003, (e*.96, .008, 1.58))).join(P.box(.72, .004, .68, MIRROR, 0, (e*.96, .016, 1.58)))
        m.join(P.box(1.5, .05, .04, "light", 0, (0, .045, 2.02))).join(P.box(1.56, .05, .03, GREY, 0, (0, .025, 2.055)))
    k.put(m, -6.1, 70.07, z)
    if fine():
        k.put(D.wall_bar(.5, .06).at(0, 0, 1.25).join(D.towel(.34, .55, ORANGE).at(0, .06, 1.25)), -4.66, 74.0, z, 90, solid=False)


# ---------------------------------------------------------------- deck 1
def deck1(ship, k, full, well):
    z = F1
    full("engineering", "Engineer's bay", 26, 40, z, 1)
    full("triage", "Triage hall", 40, 70, z, 1)
    full("suits", "Suit room", 82, 95, z, 1)
    k.cross(40, z, z+H, doors=[door("engineering", 0, ("engineering", "triage"), 1.8, airtight=True, stripe=YELLOW)], mats=("ribbed", "lining"))
    # engineer's bay
    k.put(reactor(), 0, 32.0, z, low=1.0)
    ship.term("term_reactor", (0, Y(35.0), z+1.2), "reactor", (0, 1, 0), 1.4)
    for j, (s, c, use, kind) in enumerate(((28, "#5E8F92", "cooler", "cooler"), (31, "#5E8F92", "cooler", "cooler"), (34, "#3F6EA3", "shield", "shield"), (37, "#C9C5BB", "drive", "plain"))):
        k.wall_put(lambda b: D.unit(2.2, 1.0, 1.9, c, 6, kind, b(1.95)), s, z, 1)
        ship.term(f"term_{use}_{j+1}", (5.9, Y(s), z+1.2), use, (-1, 0, 0), 1.5)
    k.wall_put(lambda b: D.unit(2.2, 1.0, 1.9, "#A6A29A", 6, "air", b(1.95)), 28, z, -1)
    ship.term("term_air", (-5.9, Y(28), z+1.2), "air", (1, 0, 0), 1.5)
    for s in (31, 33.4):
        k.wall_put(lambda b: tank(.75, 2.4, "#3F6EA3" if s < 32 else "#DAD7CF", 3, b(2.4)+.12).at(0, .87), s, z, -1)
    ship.term("term_tanks", (-5.9, Y(32.2), z+1.2), "tanks", (1, 0, 0), 1.6)
    k.wall_put(D.rack(2.6, .5, 2.0, 4, True, 4), 36.6, z, -1)
    k.put(D.fuse_shelf(8, 1.4), 3.65, 39.94, z, 180, solid=False)
    k.put(D.fuse_shelf(8, 1.4), 5.15, 39.94, z, 180, solid=False)
    ship.term("term_fuses", (4.1, Y(39.8), z+1.3), "fuses", (0, -1, 0))
    k.put(D.extinguisher(), -1.4, 39.94, z+.5, 180, solid=False)
    k.put(bench(2.4, .7, False), -4.0, 39.94, z, 180)
    if fine():
        k.pipes(((-3.2, .14, WHITE), (-2.8, .1, D.RUSSET), (3.0, .16, STEEL), (3.5, .09, GREEN)), 26.07, 39.93, z+H)
        for s, x in ((s, min(k.hw(s, z+.05), k.hw(s, z+1.8))-.55) for s in (28, 31, 34)):         # coolant from the head of the reactor to each machine
            a = math.atan2(s-32.0, 5)
            k.ins.join(D.pipe([(.62*math.cos(a), Y(32.0)+.62*math.sin(a), z+2.18), (1.3, Y(s), z+2.18), (x, Y(s), z+2.18), (x, Y(s), z+1.97)], .075, COPPER, .3))
    k.lights("engineering", 26, 40, z+H, (-4.6, 4.6), 3.4, energy=1.6)
    # triage hall and the ramp well
    k.guard(well[0]+2, well[1], -RAMP_X, RAMP_X, z, open_end=-1)
    lip = math.hypot(1.9, .72)
    ang = math.degrees(math.atan2(.72, 1.9))
    k.ins.add([(-RAMP_X, Y(well[0]), z), (RAMP_X, Y(well[0]), z), (RAMP_X, Y(RAMP[0])+.05, z-.8), (-RAMP_X, Y(RAMP[0])+.05, z-.8)], [(0, 1, 2, 3)], "deck")
    ship.solid((0, Y(well[0])+.95-.02, z-.4-.05), (2*RAMP_X, lip+.15, .1), rot("x", -ang-1.8), "ramp")
    for x in (-1.9, 1.9):
        k.ins.join(P.box(.12, 15.2, .006, YELLOW, 0, (x, Y(47.9), z+.003)))
    for j, s in enumerate((42.4, 45.0, 47.6, 50.2, 52.8)):
        for sd in (-1, 1):
            k.wall_put(lambda b: bed((MED, TEAL)[j % 2], True, b, j), s, z, sd, deep=.12)
            if s < 52:
                x = sd*(k.hw(s, z+.1)-.2)
                k.put(screen_curtain(1.2+.5*(j % 2)), x, s+1.3, z, 90*sd, solid=False)
            ship.term(f"term_bed_1{'lr'[sd > 0]}{j+1}", (sd*5.4, Y(s), z+.8), "bed", (-sd, 0, 0), 1.6)
    k.put(stretcher(), 1.2, 53.2, z, 8)
    k.put(stretcher(), -3.4, 58.5, z)
    k.put(stretcher(), -4.3, 58.5, z)
    k.wall_put(D.rack(3.0, .5, 2.0, 4, True, 7), 59, z, 1)
    k.wall_put(D.rack(3.0, .5, 2.0, 4, True, 8), 62.5, z, 1)
    k.wall_put(D.cupboard(3.0, .5, 1.9, 0, 5), 63, z, -1)
    ship.term("term_stores_1", (6.6, Y(60.5), z+1.2), "locker", (-1, 0, 0), 1.5)
    for s in (65.8, 67.4):                                     # places for crates of supplies by the forward wall
        for sd in (-1, 1):
            k.put(P.crate_place(), sd*5.8, s, z, solid=False)
            ship.crate_slot((sd*5.8, Y(s), z))
    k.put(D.cupboard(1.6, .6, .95, 0, 3), 3.6, 41.0, z, 0)      # triage desk
    ship.term("term_triage", (3.6, Y(41.7), z+1.1), "patients", (0, 1, 0))
    ship.term("term_ramp", (2.75, Y(57.4), z+1.1), "doors", (1, 0, 0))
    m = P.lathe([(.13, 0), (.13, .02), (.05, .04), (.045, .98)], YELLOW, 16, True, True).join(P.box(.20, .12, .26, BLACK, .02, (0, 0, 1.08)))
    for e, c in ((-1, RED), (1, "lightgreen")):
        m.join(P.lathe([(.032, 0), (.032, .010), (.024, .018), (0, .018)], c, 12).turned("x", -90).at(0, .06, 1.08+e*.055))
    k.put(m, 2.75, 57.2, z, -90)
    k.lights("triage", 40, 70, z+H, (-3.6, 3.6), 3.4, energy=1.5)
    k.beams(40, 70, z+H, 5)
    # suit room
    for sd in (-1, 1):
        for j in range(3):
            k.wall_put(suit_place, 84.3+j*2.4, z, sd, solid=False, deep=.12)
        m = P.box(6.6, .34, .05, "wood", .012, (0, .82, .455))
        for j in range(5):
            m.join(P.box(.05, .30, .43, D.CABINET, .008, (-3.1+j*1.55, .82, .215))).join(P.box(.16, .34, .02, STEEL, .004, (-3.1+j*1.55, .82, .01)))
        m.join(P.box(6.2, .03, .06, STEEL, 0, (0, .82, .20)))
        k.wall_put(m, 86.7, z, sd, deep=.12)
        k.put(D.locker(.9, .5), sd*4.0, 94.93, z, 180)
        k.put(D.locker(.9, .5), sd*4.95, 94.93, z, 180)
    ship.term("term_suits", (-5.4, Y(87), z+1.2), "suit", (1, 0, 0), 1.5)
    k.put(D.table(.9, 1.6, 0), 0, 89, z)
    k.lights("suits", 82, 95, z+H, (-2.6, 2.6))


# ---------------------------------------------------------------- deck 2
def deck2(ship, k, full, half):
    z, c = F2, 1.45
    full("recovery", "Recovery ward", 26, 42, z, 2)
    ship.room("corridor", "Theatre corridor", (-c, Y(42), z), (c, Y(70), z+H), 2)
    half("theatre_1", "Operating theatre 1", 42, 51, -1, z, 2)
    half("theatre_2", "Operating theatre 2", 51, 60, -1, z, 2)
    half("imaging", "Imaging", 60, 70, -1, z, 2)
    half("intensive", "Intensive care", 42, 60, 1, z, 2)
    half("pharmacy", "Pharmacy", 60, 70, 1, z, 2)
    full("burns", "Burns ward", 82, 95, z, 2)
    k.cross(42, z, z+H, doors=[door("recovery", 0, ("recovery", "corridor"), 1.8)])
    k.long(-c, 42, 70, z, z+H, [door("theatre_1", 46.5, ("theatre_1", "corridor"), 1.7, stripe=MED), door("theatre_2", 55.5, ("theatre_2", "corridor"), 1.7, stripe=MED),
                                door("imaging", 65, ("imaging", "corridor"), 1.7, stripe=YELLOW)])
    k.long(c, 42, 70, z, z+H, [door("intensive", 51, ("intensive", "corridor"), 1.7, stripe=MED), door("pharmacy", 65, ("pharmacy", "corridor"), 1.2)])
    for s in (51, 60):
        k.cross(s, z, z+H, x1=-c)
    k.cross(60, z, z+H, x0=c)
    k.lights("corridor", 42, 70, z+H, (0,), 3.2)
    for n, s in ((1, 46.5), (2, 55.5)):                         # theatres
        k.put(theatre_table(), -4.6, s, z)
        k.put(theatre_lamp(.75), -4.6, s, z+H, solid=False)
        k.wall_put(lambda b: D.cupboard(5.0, .45, .885, 0, 8, back=b(.8)-.02).join(D.counter(5.02, .50, .92, mat=STEEL, back=b(.92)-.01)), s, z, -1)
        k.wall_put(lambda b: D.cupboard(5.0, .34, .6, 1.5, 8, back=b(1.8)-.02), s, z, -1, solid=False)
        for e, m in ((-1, D.unit(.6, .5, 1.3, "#DAD7CF")), (1, D.unit(.7, .5, 1.1, "#9FB7C4"))):
            k.put(m, -4.6, s+e*4.35, z, 0 if e < 0 else 180)
        k.put(instruments(), -3.5, s+1.4, z)
        ship.term(f"term_theatre_{n}", (-4.0, Y(s), z+1.0), "surgery", (1, 0, 0), 1.3)
        k.lights(f"theatre_{n}", s-4.5, s+4.5, z+H, (-6.0, -3.0), 3, energy=1.3)
    k.put(scanner_ring(), -5.0, 65.6, z, 180)
    k.put(glass_wall(3.2, 2.0), -3.1, 61.66, z, 90)            # the operator sits behind glass
    m = bench(1.3, .55, False)
    for e in (-.33, .33):
        m.join(monitor(.46, .30).at(e, .10, 1.20)).join(P.box(.05, .05, .15, DARK, 0, (e, .12, .98))).join(P.box(.20, .14, .012, DARK, .003, (e, .14, .926))).join(P.box(.36, .13, .02, PANEL, .004, (e, .36, .93)))
    k.put(m, -2.27, 60.06, z)
    k.put(D.stool(), -2.27, 61.0, z)
    ship.term("term_imaging", (-2.2, Y(61.0), z+1.0), "body_scan", (0, 1, 0))
    k.lights("imaging", 60, 70, z+H, (-5.0,), 3)
    for j, s in enumerate((43.6, 46.4, 49.2, 53.2, 56.0, 58.6)):   # intensive care: glass between beds, more machines
        k.wall_put(lambda b: bed(TEAL, True, b, j), s, z, 1, deep=.1)
        k.wall_put(D.unit(.45, .4, 1.2, "#DAD7CF", 3, ("plain", "air")[j % 2]), s+.95, z, 1)
        if j < 5:
            k.put(glass_wall(2.3, 2.0), 6.6, s+1.4+(.6 if j == 2 else 0), z)
        ship.term(f"term_bed_2r{j+1}", (6.4, Y(s), z+.8), "bed", (-1, 0, 0), 1.6)
    k.put(desk(2.4), 1.53, 55.6, z, -90)
    ship.term("term_nurses", (2.3, Y(55.6), z+1.1), "patients", (1, 0, 0))
    k.lights("intensive", 42, 60, z+H, (3.0, 6.4), 3.2, energy=1.3)
    for j, s in enumerate((61.6, 64.3, 67.0)):                 # pharmacy shelves
        k.put(D.rack(3.4, .45, 2.1, 5, True, 20+j), 5.6, s, z)
    k.put(desk(1.8), 3.2, 69.94, z, 180)
    ship.term("term_pharmacy", (3.4, Y(63.0), z+1.1), "medicine", (1, 0, 0), 1.6)
    k.lights("pharmacy", 60, 70, z+H, (3.0, 6.0), 3.2)
    ward(ship, k, "2a", z, (28.2, 30.9, 33.6, 36.3, 39.0), 26, 42)
    k.put(D.table(.8, 1.2, 4), 0, 30, z, low=.9)
    k.lights("recovery", 26, 42, z+H, (-3.4, 3.4))
    k.beams(26, 42, z+H, 5)
    ward(ship, k, "2b", z, (83.8, 86.6, 89.4, 92.2), 82, 95, TEAL)
    k.lights("burns", 82, 95, z+H, (-3.2, 3.2), warm=True)
    k.put(D.cupboard(3.0, .5, 1.9, 0, 5), 0, 94.94, z, 180)


def instruments():
    """Instrument table on a single column: a tray cloth with real tools in rows."""
    m = D.loops([[(x, y, z) for x, y in P.rounded(.72-2*g, .50-2*g, .04, 3)] for g, z in ((.02, .885), (0, .89), (0, .93), (.008, .93), (.014, .905))], STEEL, True, True)
    m.join(P.rod((0, -.19, .06), (0, -.19, .89), .022, STEEL, 10)).join(P.box(.05, .20, .02, STEEL, 0, (0, -.10, .88)))
    for x in (-.26, .26):
        m.join(P.box(.04, .46, .04, STEEL, .006, (x, -.02, .10)))
        for y in (-.22, .18):
            m.join(castor(.035, .02).at(x, y, .0))
    m.join(P.box(.52, .04, .04, STEEL, .006, (0, -.19, .10))).join(P.box(.58, .36, .006, MED, 0, (.03, 0, .909)))
    for j in range(7):
        x = -.21+j*.07
        m.join(P.box(.008, .13, .005, STEEL, 0, (x, .0, .9145)))
        if j % 2:                                              # scissor handles
            for e in (-1, 1):
                m.join(P.lathe([(.009, 0), (.013, .003), (.009, .005)], STEEL, 8).at(x+e*.012, -.077, .912))
        else:
            m.join(P.box(.013, .06, .008, STEEL, .002, (x, -.05, .916)))
    return m


def glass_wall(w, h):
    """Glazed screen on a low panel, in a frame with feet, along X, centred."""
    m = P.box(w, .05, .72, D.CABINET, .008, (0, 0, .42)).join(P.box(w, .07, .10, GREEN, .01, (0, 0, .74))).join(P.box(w-.08, .012, h-.86, "glass", 0, (0, 0, (h+.76)/2)))
    m.join(P.box(w, .06, .05, GREY, .008, (0, 0, h)))
    for x in (-w/2+.02, 0, w/2-.02):
        m.join(P.box(.05, .06, h, GREY, .008, (x, 0, h/2)))
        if x:
            m.join(P.box(.08, .36, .03, GREY, .006, (x, 0, .015)))
    return m


def desk(w):
    """Counter for people on duty, front +Y towards the room: screens on stands, a phone, a lamp; wall or walkway behind."""
    n = max(2, round(w/.6))
    m = D.cupboard(w, .55, .885, 0, n).join(D.counter(w+.04, .62, .92, mat="wood"))
    if fine():
        for e in (-1, 1):
            m.join(monitor(.42, .28).turned("z", -10*e).at(e*w*.26, .16, 1.22)).join(P.box(.05, .05, .16, DARK, 0, (e*w*.26, .17, 1.0))).join(P.box(.22, .15, .012, DARK, .003, (e*w*.26, .18, .926))).join(P.box(.34, .12, .018, PANEL, .004, (e*w*.26, .42, .929)))
        m.join(P.box(.16, .20, .05, DARK, .012, (0, .30, .945))).join(D.pad(.05, .21, .04, BLACK, .015).at(-.03, .30, .99))
        for j in range(6):
            m.join(P.box(.016, .016, .006, WHITE, 0, (.028+(j % 2)*.026, .26+(j//2)*.028, .973)))
        m.join(D.mug(RED).at(.17, .42, .92))
    return m


def ward(ship, k, tag, z, places, s0, s1, cover=MED, side=(-1, 1)):
    for sd in side:
        for j, s in enumerate(places):
            k.wall_put(lambda b: bed((cover, D.ORANGE, cover)[(j+sd) % 3], True, b, j), s, z, sd, deep=.1)
            k.wall_put(D.cupboard(.45, .42, .60, 0, 1).join(D.counter(.47, .44, .63, .03)), s+.82, z, sd)
            if fine():
                k.wall_put((D.mug(RED) if j % 2 == 0 else D.plant(.055, j+3, 12)).at(.05, .25, .63), s+.82, z, sd, solid=False)
            if j < len(places)-1:
                k.put(screen_curtain(1.5 if j % 2 else 1.0), sd*(k.hw(s, z+.1)-.12), (s+places[j+1])/2+.08, z, 90*sd, solid=False)
            ship.term(f"term_bed_{tag}{'lr'[sd > 0]}{j+1}", (sd*5.6, Y(s), z+.8), "bed", (-sd, 0, 0), 1.7)


# ---------------------------------------------------------------- deck 3
def deck3(ship, k, full):
    z = F3
    full("lab", "Laboratory", 30, 44, z, 3)
    full("ward", "Long ward", 44, 60, z, 3)
    full("dock", "Rescue docks", 60, 70, z, 3)
    full("dayroom", "Day room", 82, 95, z, 3)
    k.cross(44, z, z+H, doors=[door("lab", 0, ("lab", "ward"), 1.6)])
    k.cross(60, z, z+H, doors=[door("ward", 0, ("ward", "dock"), 1.8, airtight=True)])
    for sd in (-1, 1):
        for j, s in enumerate((32.2, 35.4, 38.6, 41.8)):
            k.wall_put(lambda b: bench(2.8, .7, True, 10+j+sd, b(.95)), s, z, sd)
            k.wall_put(lambda b: D.cupboard(2.8, .34, .6, 1.6, 5, back=b(1.9)-.02), s, z, sd, solid=False)
    for s in (34, 40):
        k.put(bench(3.0, .7, True, 31), 0, s-.7, z)
        k.put(bench(3.0, .7, True, 33), 0, s+.7, z, 180)
        for x in (-2.0, 2.0):
            k.put(D.stool(), x, s, z)
    ship.term("term_lab", (0, Y(41.2), z+1.0), "laboratory", (0, 1, 0))
    k.put(tank(.5, 2.2, "#9FB7C4"), 3.3, 30.68, z)
    k.lights("lab", 30, 44, z+H, (-4.4, 4.4))
    ward(ship, k, "3", z, (44.95, 47.4, 50.95, 54.35, 57.75), 44, 60)
    k.put(D.table(.8, 1.2, 4), 0, 48.5, z, low=.9)
    k.put(desk(1.6), 0, 54.2, z)
    ship.term("term_ward", (0, Y(55.3), z+1.1), "patients", (0, 1, 0))
    k.lights("ward", 44, 60, z+H, (-3.4, 3.4))
    k.beams(44, 60, z+H, 5)
    for sd, t in ((-1, "left"), (1, "right")):                 # docks
        x = k.hw(DOCK_S, z+1)
        k.ins.join(P.door_frame(1.4, 2.12, .03, D.GOLD, .10).turned("z", 90).at(sd*(x-.010), Y(DOCK_S), z))
        k.ins.join(P.box(.18, 3.0, .10, DARK, .008, (sd*(x-.075), Y(DOCK_S), z+2.23)))      # track over the leaves, guide below
        for s in (-1.47, 1.47):
            k.ins.join(P.box(.19, .06, .13, YELLOW, .008, (sd*(x-.075), Y(DOCK_S)+s, z+2.23)))
        k.ins.join(P.box(.02, 2.9, .012, STEEL, 0, (sd*(x-.09), Y(DOCK_S), z+.006)))
        ship.term(f"term_dock_{t}", (sd*(x-.1), Y(DOCK_S)+1.60, z+1.2), "dock", (-sd, 0, 0))
        m = P.box(.30, .10, .42, PANEL, .015, (0, .05, 0)).join(monitor(.20, .14).at(0, .07, .10))
        for e, c in ((-1, RED), (0, "lightamber"), (1, "lightgreen")):
            m.join(P.lathe([(.024, 0), (.024, .008), (.016, .014), (0, .014)], c, 12).turned("x", -90).at(e*.075, .10, -.10))
        k.put(m, sd*(x+.02), DOCK_S+1.60, z+1.35, 90*sd, solid=False)
        k.put(stretcher(), sd*4.6, 61.8, z, 90)
        for s in (61.15, 67.95):                               # between the windows
            k.wall_put(D.locker(.8, .5, 1.95, ORANGE), s, z, sd)
        k.put(P.box(2.6, .1, .006, YELLOW, 0), sd*(x-1.5), DOCK_S-.95, z+.003, solid=False)
        k.put(P.box(2.6, .1, .006, YELLOW, 0), sd*(x-1.5), DOCK_S+.95, z+.003, solid=False)
    m = P.box(2.4, .42, .05, "wood", .012, (0, 0, .455))
    for x in (-1.0, 0, 1.0):
        m.join(P.box(.05, .34, .43, D.CABINET, .008, (x, 0, .215))).join(P.box(.16, .40, .02, STEEL, .004, (x, 0, .01)))
    k.put(m.join(P.box(2.0, .03, .06, STEEL, 0, (0, 0, .20))), 0, 65, z)
    k.lights("dock", 60, 70, z+H, (-2.6, 2.6))
    k.beams(60, 70, z+H, 3.4)
    k.beams(82, 95, z+H, 4)
    k.put(rug(4.2, 5.4), -3.9, 88.5, z, solid=False)
    k.put(sofa(2.4, D.RUSSET), -2.0, 88.5, z, 90)
    k.put(D.galley(3.4), -3.4, 82.1, z)                        # day room
    k.put(D.table(.8, 1.2, 4), 3.6, 85.0, z, low=.9)
    k.put(D.table(.8, 1.2, 4), 3.6, 88.6, z, low=.9)
    for sd in (-1, 1):
        for s in (86.8, 90.2):
            if sd < 0:
                k.wall_put(sofa(2.6), s, z, sd)
    k.put(sofa(2.6), 0, 94.8, z, 180)
    k.put(D.rack(1.6, .35, 1.5, 4, True, 40), 3.4, 94.85, z, 180)
    k.put(low_table(), -4.4, 88.5, z, 90)
    for x, s in ((-6.2, 93.9), (5.6, 93.9)):
        k.put(planter(round(s+x)), x, s, z)
    ship.term("term_kitchen_3", (-3.4, Y(82.8), z+1.0), "kitchen", (0, 1, 0))
    k.lights("dayroom", 82, 95, z+H, (-3.0, 3.0), warm=True)


def sofa(w=2.2, c=D.BLUE):
    """Sofa with separate cushions on a plinth, back at y = 0."""
    n = max(2, round(w/.9))
    m = P.box(w-.10, .62, .14, DARK, 0, (0, .42, .07)).join(P.box(w, .78, .16, c, .03, (0, .41, .20)))
    for j in range(n):
        x, cw = -w/2+.14+(w-.28)*(j+.5)/n, (w-.28)/n-.01
        m.join(D.pad(cw, .60, .16, c, .05, .015).at(x, .50, .35)).join(D.pad(cw, .18, .42, c, .06, .0).turned("x", 10).at(x, .20, .60))
    m.join(D.pad(w, .14, .56, c, .05).at(0, .07, .52))
    for e in (-1, 1):
        m.join(D.pad(.16, .80, .46, c, .06).at(e*(w/2-.06), .42, .38))
    return m.join(D.pillow(.38, .38, .14, ORANGE).turned("x", 68).at(w*.3, .38, .60))


def rug(w, d):
    m = Mesh()
    for g, z, c in ((0, .008, "#5F6F7E"), (.10, .011, "#A39A84"), (.34, .014, "#5F6F7E"), (.40, .017, "#A39A84")):
        m.join(P.slab(P.rounded(w-2*g, d-2*g, .10, 3), 0 if g == 0 else z-.004, z, pal(c, .95)))
    return m


def low_table():
    """Low table with a shelf, two mugs and a tablet."""
    ol = P.rounded(1.1, .6, .06, 3)
    m = D.loops([[(x, y, z) for x, y in D.inset(ol, i)] for i, z in ((.006, .38), (0, .386), (0, .414), (.006, .42))], "wood", True, True).join(P.box(.90, .42, .02, "wood", .004, (0, 0, .15)))
    for x in (-.46, .46):
        for y in (-.22, .22):
            m.join(P.box(.045, .045, .385, "wood", .006, (x, y, .1925)))
    return m.join(D.mug(RED).at(-.3, .1, .42)).join(D.mug(WHITE).turned("z", 120).at(.25, -.12, .42)).join(D.tablet().turned("z", 70).at(0, .05, .42))


# ---------------------------------------------------------------- deck 4
def deck4(ship, k, full, up5):
    z = F4
    full("bunks", "Crew bunks", 46, 58, z, 4)
    full("mess", "Mess", 58, 70, z, 4)
    full("ops", "Operations", 82, 93, z, 4)
    k.cross(58, z, z+H, doors=[door("bunks", 0, ("bunks", "mess"), 1.2)])
    for sd in (-1, 1):
        for j in range(3):
            s = 48.3+j*3.8
            for e in (-1, 1):                                  # bunks in pairs, end on to the hull, a window between
                m = D.bunk(1.95, .8, 2, .45, 1.0, (D.BLUE, MED)[j % 2], True)
                m.join(P.box(1.99, .02, 2.32, D.CABINET, 0, (0, -.012, 1.16)))
                gap = {(0, -1): .33, (2, 1): .13}.get((j, e))  # boxed in where the last bunk stands off the wall
                if gap:
                    m.join(P.box(1.99, gap, 2.32, D.CABINET, 0, (0, -.022-gap/2, 1.16)))
                k.put(m if e < 0 else m.mirrored(), sd*5.55, s+e*1.875, z, 0 if e < 0 else 180)
        k.put(D.locker(.8, .5), sd*2.2, 46.07, z)
        k.put(D.locker(.8, .5), sd*3.1, 46.07, z)
    k.put(D.table(.8, 1.2, 4), 0, 50.5, z, low=.9)
    k.lights("bunks", 46, 58, z+H, (-1.6, 1.6), warm=True, energy=.8)
    ship.term("term_bunks", (-3.6, Y(52.1), z+.9), "rest", (1, 0, 0), 1.6)
    k.put(D.galley(4.4), -3.4, 58.07, z)
    k.wall_put(D.cupboard(3.6, .5, 1.9, 0, 6), 63, z, -1)
    ship.term("term_galley", (-3.4, Y(58.8), z+1.0), "kitchen", (0, 1, 0))
    for x, s in ((-3.0, 63), (-3.0, 67), (3.0, 63), (3.0, 67)):
        k.put(D.table(.85, 1.6, 4), x, s, z, low=.9)
    k.put(sofa(3.0, D.RUSSET), 3.8, 58.08, z)
    k.beams(58, 70, z+H, 4)
    k.put(serving(), -3.4, 60.6, z)
    for x in (-6.2, 6.2):
        k.put(planter(round(x)+9), x, 69.5, z)
    k.lights("mess", 58, 70, z+H, (-3.0, 3.0), warm=True)
    # operations: desks round the hull, stair to the bridge
    k.stair(-LANE, 84.4, 5.1, z, F5)
    for s in (85.0, 88.0, 91.0):
        def post(b):
            m = bench(2.2, .7, False, 1, b(.95))
            for e in (-1, 1):
                m.join(monitor(.62, .38).turned("z", -8*e).at(e*.36, .14, 1.26)).join(P.box(.06, .06, .18, DARK, 0, (e*.36, .15, 1.0))).join(P.box(.26, .16, .012, DARK, .003, (e*.36, .16, .926)))
            m.join(P.box(.46, .15, .02, PANEL, .004, (.0, .46, .93))).join(D.mug((RED, WHITE, YELLOW)[round(s) % 3]).at(.85, .4, .92))
            return m.join(D.reading_light().at(-.85, -b(1.35)-.045, 1.35))
        k.wall_put(post, s, z, 1)
        k.put(D.stool(), k.hw(s, z+1.8)-1.2, s, z)
    ship.term("term_ops", (5.7, Y(88), z+1.0), "contracts", (-1, 0, 0), 1.5)
    k.put(D.table(1.2, 1.8, 0), 1.4, 90.7, z)
    k.put(D.rack(2.4, .4, 2.0, 5, True, 60), 1.0, 92.93, z, 180)
    k.lights("ops", 82, 93, z+H, (1.4, 4.4))


def serving():
    """Serving counter: cupboards both ways under a wooden top, an urn with a tap, a tray of mugs, bowls."""
    m = D.cupboard(3.2, .76, .985, 0, 5).join(D.counter(3.4, .92, 1.03, .04, "wood"))
    if not fine():
        return m
    u = P.lathe([(.13, 0), (.145, .012), (.145, .30), (.15, .305), (.15, .325), (.10, .365), (.03, .375), (0, .376)], STEEL, 20, True).join(P.lathe([(.012, .375), (.022, .39), (.022, .41), (0, .418)], BLACK, 10))
    u.join(P.cyl(.012, .07, STEEL, 8).turned("x", -90).at(0, .14, .06)).join(P.box(.014, .014, .05, BLACK, 0, (0, .20, .085))).join(P.box(.03, .012, .05, "lightamber", 0, (.06, .140, .10)))
    for e in (-1, 1):
        u.join(D.handle(.10, BLACK, .008, .035).turned("y", 90*e).at(e*.145, 0, .20))
    m.join(u.at(-1.25, .42, 1.03))
    m.join(P.box(.74, .40, .012, STEEL, .003, (-.55, .42, 1.036))).join(P.ring(P.rounded(.76, .42, .03, 2), P.rounded(.74, .40, .025, 2), 0, .03, STEEL).at(-.55, .42, 1.03))
    for j in range(8):
        m.join(D.mug((WHITE, RED, YELLOW, D.MEDBLUE)[j % 4]).turned("z", 40*j).at(-.82+(j % 4)*.17, .34+(j//4)*.16, 1.042))
    for j in range(5):                                         # bowls stacked
        m.join(P.lathe([(.035, 0), (.04, .006), (.075, .045), (.072, .045), (.036, .010), (0, .010)], WHITE, 16, True).at(.25, .42, 1.03+j*.0102))
    m.join(D.pan(.13, .10).at(.75, .42, 1.03))
    return m


# ---------------------------------------------------------------- bridge
def bridge(ship, k, up5):
    z = F5
    x_wall, y0, y1 = 4.5, Y(83.5), Y(93.2)
    ins = ship.inside
    zc, zs = 4.55, 4.25                                        # ceiling, and where the sides lean in under the skin
    # lobby under the rising spine
    k.plate(z, 83.5, 93.2, [up5])
    w, wc = 3.92, 3.45
    ins.add([(-wc, y0, zc), (wc, y0, zc), (wc, y1, zc), (-wc, y1, zc)], [(3, 2, 1, 0)], "lining")
    for sd in (-1, 1):
        ins.add([(sd*w, y0, z), (sd*w, y1, z), (sd*w, y1, zs), (sd*w, y0, zs), (sd*wc, y1, zc), (sd*wc, y0, zc)], [q[::-sd] for q in ((0, 1, 2, 3), (3, 2, 4, 5))], "lining")
        k.box(sd*w-.05 if sd > 0 else -w-.05, w+.05 if sd > 0 else -w+.05, y0, y1, z, zc)
        ins.join(P.box(.05, 9.2, .12, GREEN, .012, (sd*(w-.04), (y0+y1)/2, z+.92)))
    k.cross(83.5, z, zc, -w, w)
    k.guard(up5[0], up5[1], up5[2], up5[3], z)
    D.see_through(ship, [("ops", "bridge_lobby", (up5[2], Y(up5[0]), z-.2), (up5[3], Y(up5[1]), z-.2))])
    ship.room("bridge_lobby", "Chart room", (-w, y0, z), (w, y1, zc), 5)
    k.put(D.table(1.2, 2.2, 0), 1.6, 87.5, z)
    k.put(D.rack(2.0, .35, 1.6, 4, True, 71), 2.6, 83.57, z)
    k.put(D.cupboard(1.4, .5, .95, 0, 2), 3.88, 91.3, z, 90)
    ship.term("term_charts", (1.6, Y(88.8), z+1.0), "map", (0, 1, 0))
    k.lights("chart", 83.5, 93.2, zc, (1.5,), 3.2, warm=True)
    # bridge floor inside the skirt
    k.cross(93.25, z, 5.32, -4.3, 4.3, [door("bridge", 0, ("bridge_lobby", "bridge"), 1.4, airtight=True)])
    t = (z-Z_SKIRT)/(Z_SILL-Z_SKIRT)
    edge = [(a[0]+(b[0]-a[0])*t-.12, a[1]+(b[1]-a[1])*t-(.1 if a[1] > 40 else 0)) for a, b in zip(SKIRT, SILL)]
    ol = edge+[(-x, y) for x, y in edge[::-1]]
    ins.add([(x, y, z) for x, y in ol], [tuple(range(len(ol)))], "deck")
    yb = edge[-1][1]
    ship.solid((0, (Y(93.2)+yb)/2, z-.06), (10.4, yb-Y(93.2), .12), kind="floor")
    for a, b in zip(edge, edge[1:]):
        for e in (-1, 1):
            c = ((a[0]+b[0])/2*e, (a[1]+b[1])/2, z+1.2)
            ang = math.degrees(math.atan2((b[0]-a[0])*e, b[1]-a[1]))
            ship.solid(c, (.12, math.hypot(b[0]-a[0], b[1]-a[1])+.05, 2.4), rot("z", -ang))
    ship.solid((0, yb, z+1.2), (2.4, .12, 2.4))
    t0 = (z+.0-Z_SKIRT)/(Z_SILL-Z_SKIRT)
    foot = [(a[0]+(b[0]-a[0])*t0-.14, a[1]+(b[1]-a[1])*t0-(.14 if a[1] > 42 else 0)) for a, b in zip(SKIRT, SILL)]
    D.cab_lining(ship, HULL, SILL, Z_SILL, z, bar=.045, foot=foot)
    ship.room("bridge", "Bridge", (-4.5, Y(93.4), z), (4.5, 43.4, Z_ROOF-.1), 5)
    dz = .3                                                    # the pilots sit one step up to see over the nose
    k.put(P.box(4.6, 3.6, dz, pal("#6A6A66", .7), .03, (0, 0, dz/2)), 0, 101.4, z, solid=False)
    k.box(-2.3, 2.3, Y(99.6), Y(103.2), z, z+dz, "floor")
    if fine():
        k.put(P.box(4.5, .06, .02, YELLOW, .004), 0, 99.65, z+dz+.004, solid=False)
    zp = z+dz
    for x, n, role in ((-1.15, "pilot", "pilot"), (1.15, "copilot", "copilot")):
        k.put(D.pilot_seat(), x, 101.4, zp, low=1.0)
        ship.seat(f"seat_{n}", (x, Y(101.4), zp+.52), (x, Y(101.5), zp+1.28), role)
        D.stick(ship, n, (x+(.42 if x < 0 else -.42)*-1, Y(101.7), zp+.66))
    D.dash(ship, ("main", "map", "systems", "load", "crew"), (0, Y(102.6), zp+.42), 4.2, .36, .5, floor=zp)
    ship.solid((0, Y(102.75), zp+.45), (4.2, .5, .9), kind="furniture")
    D.console(ship, (0, Y(101.8), zp), 4, 1.1, .6)
    ship.solid((0, Y(101.8), zp+.3), (.36, 1.1, .6), kind="furniture")
    D.overhead(ship, (0, Y(101.9), Z_ROOF-.32), 2.0, .6, .30)
    for sd, n, role, s, use in ((-1, "engineer", "engineer", 96.6, "power"), (1, "scanner", "scanner", 96.6, "scanner"),
                                (-1, "medic", "medic", 99.1, "patients"), (1, "traffic", "crew", 99.1, "dock_control")):
        x = sd*3.95                                            # desks along the sides, facing out
        d = P.box(1.8, .58, .05, "wood", .012, (0, .29, .765)).join(P.box(1.7, .34, .75, D.CABINET, .012, (0, .18, .37))).join(P.box(1.8, .10, .42, PANEL, .015, (0, .05, .98)))
        if fine():
            d.join(D.mug((RED, WHITE)[sd > 0]).at(.78, .42, .79)).join(P.box(.44, .15, .02, PANEL, .004, (0, .42, .80)))
            for j in (-1, 1):                                  # cases round the two screens
                d.join(P.ring(P.rounded(.40, .28, .02, 2), P.rounded(.33, .21, .008, 2), 0, .035, BLACK).turned("x", -90).at(j*.4, .10, .94))
                d.join(D.drawer(.60, .22, D.CABINET).turned("z", 180).at(j*.5, .35, .58)).join(D.drawer(.60, .30, D.CABINET).turned("z", 180).at(j*.5, .35, .30))
            for j in range(3):
                d.join(D.gauge(.045).at(-.10+j*.10, .10, 1.10)).join(P.lathe([(.012, 0), (.012, .005), (0, .009)], ("lightgreen", "lightamber", "lightgreen")[j], 8).turned("x", -90).at(-.06+j*.06, .10, .84))
            for j in range(4):
                d.join(P.cyl(.010, .004, STEEL, 8).turned("x", -90).at(-.09+j*.06, .10, .94)).join(P.rod((-.09+j*.06, .10, .94), (-.09+j*.06, .128, .948), .004, RED if j == 3 else STEEL, 5))
        k.put(d, x+sd*.42, s, z, 90*sd)
        for j in (-1, 1):
            p = ship.part(f"screen_{n}_{(j+3)//2}", (x+sd*.30, Y(s)+j*.4, z+.94), where="inside")
            v = [(0, -.17*sd*-1, -.11), (0, .17*sd*-1, -.11), (0, .17*sd*-1, .11), (0, -.17*sd*-1, .11)]
            p.add(v, [(0, 1, 2, 3)], "screen", [[(0, 0), (1, 0), (1, 1), (0, 1)]])
            ship.screen(f"screen_{n}_{(j+3)//2}", p, (.34, .22))
        sx = sd*3.15
        k.put(D.pilot_seat(), sx, s, z, -90*sd, low=1.0)
        ship.seat(f"seat_{n}", (sx, Y(s), z+.52), (sx, Y(s), z+1.25), role, (sd, 0, 0))
        ship.term(f"term_{use}", (x, Y(s)+.95, z+1.0), use, (-sd, 0, 0), 1.4)
    k.lights("bridge", 93.6, 100.5, Z_ROOF-.03, (-1.4, 1.4), 3.4, energy=.7)
    D.grab(ship, (-1.7, Y(100.6), Z_ROOF-.012), .35, rot("x", 180))
    D.grab(ship, (1.7, Y(100.6), Z_ROOF-.012), .35, rot("x", 180))


def build():
    set_round(.5)
    D.lean()
    ship = Ship("gannet", "Dray & Sons", LENGTH, GROUND, flies=("vtol",))
    outside(ship)
    inside(ship)
    if fine():
        furnish(ship, Decks(ship, HULL))
        D.trim_unseen(ship.inside, (F1, F2, F3, F4, F5))
    ship.mark("cam_belly", (0, 0, -12.4))                    # the hand-landing view looks straight down from here
    guns.turret(ship, "turret_1", (0, 17.2), "Pike Single", 6, "Dray", scale=1.45)
    guns.turret(ship, "turret_2", (0, -15), "Pike Single", 6, "Dray", "down", scale=1.45)
    for k, (side, *at) in enumerate((("right", 16, -4.1), ("left", -10, -4.1))):
        guns.turret(ship, f"guard_{k+1}", at, "Lash", 4, "Dray", side, scale=1.3)
    return ship
