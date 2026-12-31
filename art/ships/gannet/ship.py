"""Dray & Sons Gannet: the 120 m hospital ship. A Tern grown into a street: same nose, cab, band and fins,
but no wings. Eight lift rockets in the side strakes set it down on its wheels anywhere flat.

Decks: 1 triage, engineering, suits. 2 theatres and intensive care. 3 wards, laboratory, docks. 4 crew. 5 bridge.
Sizes, lift engines and feet match data/ships/gannet.ron.
"""
import functools
import math
import numpy as np
from shipkit import guns, Atlas, Hull, Mesh, Ship, T, chain, detail, fine, prims as P, rot
from shipkit.mats import BLACK, DARK, GREEN, GREY, ORANGE, RED, STEEL, WHITE, YELLOW, pal
from wren import dray as D
from .dressing import furnish
from .build import (Decks, MED, TEAL, bed, bench, reactor, scanner_ring, screen_curtain, stretcher, suit, tank,
                    theatre_lamp, theatre_table)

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
    win3 = [D.window_hole(HULL, round(float(s), 3), F3+1.6, .62, .62, p) for s in w3 for p in (False, True)]
    win4 = [D.window_hole(HULL, round(float(s), 3), F4+1.6, .62, .62, p) for s in w4 for p in (False, True)]
    dock = [D.window_hole(HULL, DOCK_S, F3+1.05, 1.4, 2.1, p) for p in (False, True)]
    qr = q_belly(63, RAMP_X)
    ramp = [(*RAMP, 0, qr), (*RAMP, 1-qr, 1)]
    top = cab_holes()
    return win3, win4, dock, ramp, top


@functools.cache
def paint():
    at = Atlas(7168, 3072, D.IVORY, seed=21)
    at.px_per_m = 60
    hull = at.region(7020, 2060, a=(3, 120), b=(BELLY, 1-BELLY))
    strake = at.region(3240, 300, a=(6, 113), b=(0, 1))
    pod = at.region(2050, 900, a=(5, 47), b=(0, 1))
    fin = at.region(840, 610, a=(0, 28), b=(-2, 15))           # seen with the nose to the right
    fin_l = at.region(840, 610, a=(28, 0), b=(-2, 15))         # and to the left, so the number never reads backwards
    # hull
    rng = np.random.default_rng(5)
    s = [3.0]
    while s[-1] < 118:
        s.append(s[-1]+float(rng.uniform(1.8, 3.4)))
    s[-1] = 120
    hull.panels(s, list(np.linspace(BELLY, 1-BELLY, 31)), rivet=False, tone=.035)
    for z, c in ((-9.4, D.TILEGREY),):
        for port in (False, True):
            q = [(x, min(max(HULL.q_at(x, z, port), BELLY), 1-BELLY)) for x in np.linspace(3, 120, 60)]
            hull.poly([(3, 1-BELLY if port else BELLY)]+q+[(120, 1-BELLY if port else BELLY)], c, rough=.8)
    for k, (a, b, p) in enumerate(((46, 49.5, .455), (57, 61.5, .535), (71.5, 74, .46), (30, 34, .54), (84, 87, .53), (18, 21.5, .45))):
        hull.rect(a, p-.014, b, p+.014, (D.OLIVE, "#57534E", D.OLIVE)[k % 3], rough=.7)
        hull.seam([(a, p-.014), (b, p-.014), (b, p+.014), (a, p+.014), (a, p-.014)], 2)
    for a, b, z0, z1, side in ((78.5, 82.5, -7.6, -5.2, False), (87, 90.5, -9.2, -6, None), (52, 55, -9.2, -7.8, None), (98, 101.5, -9.6, -6.4, False)):
        D.zrect(hull, HULL, a, b, z0, z1, "#5E5B56", port=side, rough=.75)
    line = [(3, -4.2), (88, -4.2), (94, -4.5), (101, -5.6), (108, -5.6)]
    D.band(hull, HULL, line, .72, n=140)
    hull.rect(107.2, BELLY, 110.0, 1-BELLY, D.FOREST, rough=.5)
    for k in range(int((106-46)/1.7)):                        # hatches and small labels
        a = 47+k*1.7
        for port in (False, True):
            z = float(rng.choice([-8.6, -.9, 2.3, -3.1]))
            q = HULL.q_at(a, z, port)
            hull.seam([(a, q-.008), (a+.9, q-.008), (a+.9, q+.008), (a, q+.008), (a, q-.008)], 1.3)
            if rng.random() > .5:
                hull.text(("NO STEP", "LIFT HERE", "AIR", "WATER", "OXYGEN", "EARTH")[int(rng.integers(6))], a+.45, q, 9,
                          ("#8E2F22", "#3B3A38")[int(rng.integers(2))], turn=port, alpha=.8)
    D.label(hull, HULL, "DRAY & SONS", 84.5, -4.2, 60, D.IVORY)
    D.label(hull, HULL, "GANNET", 53, -4.2, 62, D.IVORY)
    D.label(hull, HULL, "HOSPITAL", 60, 2.55, 118, BLUE, tracking=10)
    D.label(hull, HULL, "204", 98.5, -1.2, 110, "#2A2927")
    D.label(hull, HULL, "204", 108.6, -5.2, 52, D.IVORY)
    D.label(hull, HULL, "RESCUE DOCK", DOCK_S, -1.05, 24, BLUE)
    for port in (False, True):                                # a pulse line, Gannet's own mark
        d = -1 if port else 1
        x0 = 68.6 if not port else 51.4
        pts = [(0, 0), (1.2, 0), (1.6, .35), (2.0, -.2), (2.5, 1.0), (3.1, -.9), (3.6, .3), (4.0, 0), (6.2, 0)]
        hull.line([(x0+d*a, HULL.q_at(x0+d*a, 2.55+b, port)) for a, b in pts], 13, BLUE)
        q0, q1 = sorted((HULL.q_at(DOCK_S, F3-.15, port), HULL.q_at(DOCK_S, -1.98, port)))
        for w, c in ((1.25, YELLOW.split(":")[1]), (1.05, D.IVORY)):
            hull.rect(DOCK_S-w, q0, DOCK_S+w, q1, c)
    hull.rect(114.6, BELLY, 120, 1-BELLY, D.TILEGREY, rough=.75)
    for k in range(9):
        hull.seam([(114.6, BELLY+k*(1-2*BELLY)/8), (120, BELLY+k*(1-2*BELLY)/8)], 2)
    hull.seam([(114.6, BELLY), (114.6, 1-BELLY)], 3)
    hull.seam([(110.3, BELLY), (110.3, 1-BELLY)], 3)
    hull.streaks(8, .2, 112, .8, 420, length=3.5)
    hull.streaks(8, .22, 112, .45, 160, length=.03, along="b")
    hull.chips(4, .2, 118, .8, 500, r_px=1.3)
    # strake: ivory on top, thick grey edge like the Tern's leading edge
    strake.panels(list(np.linspace(6, 113, 40)), list(np.linspace(0, 1, 9)), tone=.03)
    strake.rect(6, .17, 113, .31, D.TILEGREY, rough=.8)
    for k in range(110):
        strake.seam([(6+k*.98, .17), (6+k*.98, .31)], 1.3)
    strake.streaks(8, .3, 110, .6, 120, length=3)
    for a in (22, 45, 70, 92):
        strake.rect(a, .42, a+3, .5, YELLOW.split(":")[1])
        strake.rect(a+.15, .435, a+2.85, .485, D.IVORY)
    # tank pods
    pod.panels(list(np.linspace(5, 47, 13)), list(np.linspace(0, 1, 13)), rivet=True, tone=.035)
    for a in (8, 40.4):
        pod.rect(a, 0, a+.8, 1, D.FOREST)
    pod.rect(14, .2, 17.5, .34, "#4E4C49", rough=.6)
    pod.text("OXYGEN", 27, .27, 52, BLUE)                       # starboard pod, then the port one
    pod.text("OXYGEN", 27, .73, 52, BLUE, turn=True)
    pod.streaks(6, .1, 46, .9, 150, length=2.5)
    # fins
    for fin_ in (fin, fin_l):
        fin_.panels(list(np.linspace(0, 28, 11)), list(np.linspace(-2, 15, 10)), rivet=True, tone=.04)
        fin_.rect(0, 9.2, 28, 11.0, D.FOREST)
        fin_.text("204", 11, 7.2, 66, "#2A2927")
        fin_.streaks(1, -1, 25, 13, 90, length=2)
    return at, hull, strake, pod, (fin, fin_l)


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


# ================================================================ outside
def outside(ship):
    at, hull, strake, pod, fin = paint()
    ship.atlas = at
    out = ship.outside
    win3, win4, dock, ramp, top = holes()
    d = detail()
    if d == 2:                                                 # far away: windows are painted by the glass strips below
        cut = ramp+top
    else:
        cut = win3+win4+dock+ramp+top
    s_lines = HULL.lines((2.4, 5, 12)[d], [e for h in cut for e in h[:2]]+[4.6, 112, 116, 118, 119.2])
    q_lines = HULL.qlines((44, 24, 14)[d], [BELLY, 1-BELLY]+[e for h in cut for e in h[2:]])
    if d:
        q_lines = _thin(q_lines, .004)
    skin = lambda s, q: "darkmetal" if s < 4.6 else "tile" if q < BELLY or q > 1-BELLY else "paint"
    out.join(HULL.skin(s_lines, q_lines, skin, hull.uv, holes=cut))
    if d < 2:
        D.windows(ship, HULL, win3+win4, .16)
    # tail: dark rounded surround, plate, four bells
    q20 = np.linspace(0, 1, (49, 25, 13)[d])
    ring = [HULL.point(3.0, q) for q in q20[:-1]]
    c = np.array([0, Y(3), -2.6])
    inner = [tuple(c+(np.array(p)-c)*(.92, 1, .92)) for p in ring]
    n = len(ring)
    out.add(ring+inner, [(k, n+k, n+(k+1) % n, (k+1) % n) for k in range(n)], "darkmetal")
    deep = [(p[0], p[1]+1.6, p[2]) for p in inner]
    out.add(inner+deep, [(k, n+k, n+(k+1) % n, (k+1) % n) for k in range(n)], "darkmetal", smooth=True)
    out.add(deep, [tuple(range(n))[::-1]], "darkmetal")
    D.bells(ship, [(-2.95, .35), (2.95, .35), (-2.95, -5.45), (2.95, -5.45)], Y(0), 2.55, 4.6)

    # strakes with the eight lift rockets, tank pods with triple tail lights
    qh = .125
    wells = [h for s in LIFT for h in ((s-1.55, s+1.55, 0, qh), (s-1.55, s+1.55, 1-qh, 1))]
    sl = STRAKE.lines((3, 7, 18)[d], [e for h in wells for e in h[:2]])
    ql = STRAKE.qlines((26, 14, 8)[d], [qh, 1-qh])
    m = STRAKE.skin(sl, ql, lambda s, q: "tile" if q < .15 or q > .85 else "paint", strake.uv, holes=wells)
    m.join(P.slab([STRAKE.point(6, q)[::2] for q in np.linspace(0, 1, 13)[:-1]], 0, .02, "darkmetal").moved(chain(T(0, Y(6), 0), rot("x", 90))))
    out.join(both(trim(m, SX), SX))
    for uv, side in ((pod.uv, 1), (lambda s, q: pod.uv(s, 1-q), -1)):
        m = TANK.skin(TANK.lines((2.5, 5, 9)[d], (42, 44, 45.6, 46.6)), TANK.qlines((26, 16, 8)[d]), "paint", uv)
        m.join(P.slab([TANK.point(5, q)[::2] for q in np.linspace(0, 1, 25)[:-1]], 0, .02, "darkmetal").moved(chain(T(0, Y(5), 0), rot("x", 90))))
        trim(m, TX)
        if d < 2:
            for s in (8, 20, 31, 40.8):
                ring = [TANK.point(s, q, .03) for q in np.linspace(0, 1, 33)]
                ring = [p for p in ring[17:]+ring[1:17] if p[0]+TX > HULL.half_width(s, p[2])-.1]
                m.join(P.tube(ring, .07, STEEL, 6))
        for k, col in enumerate(("lightred", "light", "lightred")):
            m.join(P.nav_light(col, .5).turned("x", 90).at(0, Y(5)-.02, -1.9-1.5*k))
        out.join(m.at(TX) if side > 0 else m.at(TX).mirrored())
    for i, s in enumerate(LIFT):
        for sd, side in ((-1, "left"), (1, "right")):
            x = sd*SX
            w = 1.45
            z0, z1 = STRAKE.point(s, 0)[2], -6.0
            v = [(x+a*w, Y(s)+b*1.55, z) for z in (z0, z1) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
            out.add(v, [(4, 5, 1, 0), (5, 6, 2, 1), (6, 7, 3, 2), (7, 4, 0, 3), (7, 6, 5, 4)], "darkmetal")
            out.join(P.bell(1.15, 1.5, hoops=3, n=28).at(x, Y(s), -7.8))
            ship.engine(f"engine_lift_{side}_{i+1}", (x, Y(s), -7.8), (0, 0, -1), 1.15, "lift", .125, bay="lift")
            for e in (-1, 1):                                  # two covers fold down and out
                p = ship.part(f"cover_{side}_{i+1}{'ab'[e > 0]}", (x+e*w, Y(s), z0))
                p.join(P.box(w-.02, 3.06, .1, "tile", 0, (-e*w/2, 0, -.05)))
                ship.moves(p, "lift", turn=e*100, axis="y", end=.8)

    # fins
    th = math.radians(24)
    nrm = (math.cos(th), 0, -math.sin(th))
    def sec(z, le, te, t):
        return ((10.3+(z+1.5)*.42, Y(le), z), (10.3+(z+1.5)*.42, Y(te), z), t, nrm)
    secs = [sec(-1.5, 28, 5.4, 1.1), sec(1.5, 23, 5.0, .95), sec(6, 17.5, 4.2, .8), sec(11, 13.2, 3.3, .6), sec(12.8, 11.4, 3.2, .5), sec(13.7, 9.6, 3.9, .35), sec(14, 8.0, 5.2, .15)]
    right, left = (lambda p, r=r: r.uv(p[1]+ORIGIN, p[2]) for r in fin)
    out.join(D.foil(secs, right, under="paint", edge=.08, uv_under=left))
    out.join(D.foil(secs, left, under="paint", edge=.08, uv_under=right).mirrored())
    for sd in (-1, 1):
        if d < 2:
            for z in (2.5, 5, 7.5):
                out.join(P.box(.08, 1.3, .3, "darkmetal", .02).turned("y", math.degrees(th)*sd).at(sd*(10.3+(z+1.5)*.42+.36), Y(5.9), z))
        out.join(P.nav_light("lightred", .22).at(sd*16.75, Y(6.5), 13.9))
        ship.lamp(f"light_fin_{'right' if sd > 0 else 'left'}", (sd*16.75, Y(6.5), 14.2), "#FF3A26", 2, 15, "nav")
        ship.lamp(f"light_side_{'right' if sd > 0 else 'left'}", (sd*13.1, Y(80), -6.5), "#54F08A" if sd > 0 else "#FF3A26", 2, 15, "nav")
        out.join(P.nav_light("lightgreen" if sd > 0 else "lightred", .2).turned("y", 90*sd).at(sd*12.95, Y(80), -6.7))

    cab(ship)
    roof(ship)
    nose(ship)
    gear(ship)
    docks(ship, dock, hull)
    belly_ramp(ship)
    lumps(ship)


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
    D.cab(ship, SILL, ROOF, SKIRT, Z_SILL, Z_ROOF, Z_SKIRT, bar=.07, over=.4, thick=.3, blank=1)
    out = ship.outside
    top = Z_ROOF+.3
    out.join(P.box(3.2, 4.4, .1, pal("#D8D0A8", .7), .03, (0, Y(97), top+.05)))
    out.join(P.box(1.6, 1.2, .35, WHITE, .06, (-1.8, Y(101), top+.17))).join(P.box(1.2, .9, .3, DARK, .05, (1.9, Y(100.5), top+.15)))
    out.join(P.lathe([(.28, 0), (.28, .25), (.18, .42), (0, .48)], "lightamber", 12).at(0, Y(101.3), top))
    ship.lamp("light_beacon", (0, Y(101.3), top+.7), "#FFA23A", 3, 25, "nav")
    if fine():
        for x in (-2.8, 2.8):
            out.join(P.rod((x, Y(96), top), (x, Y(95.6), top+2.4), .035, STEEL, 6))
        for x in (-1.9, 1.9):                                  # wipers
            out.join(P.rod((x, 45.0, Z_SILL+.1), (x+.7, 44.35, Z_SILL+1.5), .03, BLACK, 6))
    for x in (-4.9, 4.9):
        out.join(P.box(.5, .4, .4, WHITE, .06, (x, 40.8, Z_SILL-.35))).join(P.box(.4, .05, .3, "light", 0, (x, 41.02, Z_SILL-.35)))
        ship.lamp(f"light_landing_{'right' if x > 0 else 'left'}", (x, 41.2, Z_SILL-.35), "#FFF4E0", 8, 120, "landing", (0, 1, -.5))


def roof(ship):
    out, d = ship.outside, detail()
    top = lambda s: HULL.point(s, .5)[2]
    for s, r in ((86, 1.9), (45, 1.5)):                        # green domes
        out.join(P.lathe([(r*1.12, -.16), (r*1.12, .12), (r, .16)], WHITE, 32)
                 .join(P.lathe([(r, .16), (r*.9, .5), (r*.62, .82), (r*.3, .97), (0, 1.0)], GREEN, 32)).at(0, Y(s), top(s)))
    cap = Hull([(0, 1.5, -1.2, 1.2, 0, 2, 2), (16.5, 1.5, -1.2, 1.2, 0, 2, 2)], 0, round_nose=2.6)
    m = cap.skin(cap.lines((2, 4, 9)[d], (14.6, 15.4, 16.0, 16.35)), cap.qlines((20, 12, 6)[d]), pal(BLUE, .45))
    m.join(P.slab([cap.point(0, q)[::2] for q in np.linspace(0, 1, 13)[:-1]], 0, .02, DARK).moved(rot("x", 90)))
    if d < 2:
        for s in (2, 5, 8, 11, 13.6):
            m.join(P.tube([cap.point(s, q, .03) for q in np.linspace(.12, .88, 13)], .05, WHITE, 6))
    out.join(m.at(0, Y(56), top(60)+.75))                      # emergency air: the blue pod on top
    for s in (59, 69):
        out.join(P.box(2.4, .5, .6, GREY, .05, (0, Y(s), top(s)+.05)))
    for k, (s, x) in enumerate(((50, 4.2), (77, 4.2), (50, -4.2), (77, -4.2))):   # floodlight masts
        z = HULL.point(s, Q(s, 3.6))[2]
        e = math.copysign(1, x)
        a, b = (e*(HULL.half_width(s, z)-.2), Y(s), z), (e*8.8, Y(s), z+4.4)
        out.join(P.rod(a, b, .11, GREY, 8))
        out.join(P.box(.5, 2.4, .22, DARK, .03, b))
        for j in (-.75, 0, .75):
            out.join(P.box(.35, .55, .5, WHITE, .05, (b[0]+e*.1, b[1]+j, b[2]-.2))).join(P.box(.05, .45, .4, "light", 0, (b[0]+e*.3, b[1]+j, b[2]-.22)))
        ship.lamp(f"light_flood_{k+1}", (b[0]+e*.4, b[1], b[2]-.3), "#FFF4E0", 10, 45, "landing", (e*.5, 0, -1))
    for k in range(4):                                         # heat panels: shut lines on the roof, folding up in flight
        s = 14+k*7.2
        for sd, side in ((-1, "left"), (1, "right")):
            xi, xo = sd*.7, sd*4.4
            zi = HULL.point(s, Q(s, top(s)-.001))[2]
            q = lambda x, s_: _roof_z(s_, abs(x))
            p = ship.part(f"panel_{side}_{k+1}", (xi, Y(s+3), zi+.12))
            xs = np.linspace(.7, 4.4, 2 if d == 2 else 5)
            v = []
            for off in (.10, .03):
                for ss in (s, s+6):
                    v += [(sd*x-xi, Y(ss)-Y(s+3), q(x, ss)+off-zi-.12) for x in xs]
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
            ship.moves(p, "panels", turn=-sd*62, axis="y", start=.1*k, end=.6+.1*k)
    if fine():
        for s in (20, 34, 48, 62, 76, 90):                     # hold rails for crew walking the spine
            for x in (-.5, .5):
                out.join(P.rod((x, Y(s-2), top(s)+.35), (x, Y(s+2), top(s)+.35), .03, YELLOW, 6))
                for e in (-2, 2):
                    out.join(P.rod((x, Y(s+e), top(s)-.1), (x, Y(s+e), top(s)+.35), .03, YELLOW, 6))


def _roof_z(s, x):
    """Height of the roof at half width x."""
    q = np.interp(x, [HULL.point(s, .5-t)[0] for t in np.linspace(0, .2, 30)], np.linspace(0, .2, 30))
    return HULL.point(s, .5-float(q))[2]


def nose(ship):
    out = ship.outside
    for port in (False, True):
        tag = "left" if port else "right"
        for k, z in enumerate((-3.0, -8.2)):
            D.thruster(ship, HULL, f"engine_small_{tag}_{k+1}", 104.9, Q(104.9, z, port), .75, .26)
        D.thruster(ship, HULL, f"engine_small_{tag}_3", 7.5, Q(7.5, 2.4, port), .75, .26)
        if fine():
            for z in (-2.4, -4.6, -7.0):                       # hinge blocks at the green collar
                m = D.on_hull(HULL, 110.1, Q(110.1, z, port))
                out.join(P.box(1.5, .7, .3, GREEN, .06, (-.7*(-1 if port else 1), 0, .12)), m)
                out.join(P.box(.8, .5, .34, GREY, .06, (.55*(-1 if port else 1), 0, .12)), m)
            for s, z in ((58, -1.0), (72, -1.0), (90, -1.0), (96, -3.0)):    # grab rails
                m = D.on_hull(HULL, s, Q(s, z, port), .02)
                out.join(P.handle(2.2, YELLOW, .035, .14), m)
    for s, x in ((92, 0), (28, 0)):
        ship.engine(f"engine_small_top_{int(s)}", (x, Y(s), HULL.point(s, .5)[2]), (0, 0, 1), .26, "small")
    ship.mark("nose", (0, Y(120), -5.7))


def gear(ship):
    """All five legs swing forward into their wells. The four-wheel bogies stay level as they go, so they lie flat."""
    for name, x, s, piv, r in (("gear_nose", 0, 97.2, -10.4, .85), ("gear_right_aft", 11.8, 33.6, -6.6, .9), ("gear_left_aft", -11.8, 33.6, -6.6, .9),
                               ("gear_right_mid", 11.8, 60, -6.6, .9), ("gear_left_mid", -11.8, 60, -6.6, .9)):
        p = ship.part(name, (x, Y(s), piv))
        ln = piv-GROUND
        p.join(P.gear_leg(ln, 2, r, .6, .24, 1.25))
        ship.moves(p, "gear", turn=-88, axis="x", rest=1, start=.25)
        ship.foot(name, (x, Y(s), GROUND))
        if x and detail() < 2:
            p.join(P.rod((0, .24, -ln+r+1.6), (0, .8, -.3), .11, STEEL, 8))
            g = ship.part(f"{name}_bogie", (x, Y(s), GROUND+r), parent=name)
            for y in (-1.8, 1.8):
                for e in (-1, 1):
                    g.join(P.wheel(.8, .5), T(e*.56, y, .8-r))
                g.join(P.rod((-.6, y, .8-r), (.6, y, .8-r), .12, DARK, 8))
            g.join(P.box(.34, 4.0, .4, DARK, .05))
            ship.moves(g, "gear", turn=88, axis="x", rest=1, start=.25)
        w = 1.0
        long, mid = ln+(3.6 if x else 1.8), s+ln/2-.2
        under = lambda a: (STRAKE if x else HULL).point(a, 0)[2]-.02
        zd, tilt = (under(mid-long/2)+under(mid+long/2))/2, math.atan2(under(mid+long/2)-under(mid-long/2), long)
        for e in (-1, 1) if detail() < 2 else ():              # leg doors, too small to see from far off
            q = ship.part(f"{name}_door{'ab'[e > 0]}", (x+e*w, Y(mid), zd))
            q.join(P.box(w-.02, long, .07, "tile", 0, (-e*w/2, 0, -.05)).turned("x", math.degrees(tilt)))
            ship.moves(q, "gear", turn=e*95, axis=(0, math.cos(tilt), math.sin(tilt)), end=.25)


def docks(ship, dock, hull):
    """Rescue docks on both sides of deck 3: a collar that slides out to meet the other craft."""
    for h, sd, side in ((dock[0], 1, "right"), (dock[1], -1, "left")):
        x = HULL.half_width(DOCK_S, F3+1)
        if detail() < 2:
            ship.outside.join(HULL.jamb(*h, .3, YELLOW))
        w = 1.4
        p = ship.part(f"door_dock_{side}", (sd*(x-.22), Y(DOCK_S), F3))
        m = P.box(.1, w-.02, 2.08, WHITE, .02, (0, 0, 1.05))
        for e in (-1, 1):
            m.join(P.box(.02, w-.2, .12, GREEN, 0, (e*.055, 0, 1.05))).join(P.box(.05, .3, .05, RED, .01, (e*.07, .35, 1.0)))
            m.join(P.box(.02, .34, .34, pal("#20282B", .15), .02, (e*.052, 0, 1.6)))
        p.join(m)
        ship.moves(p, f"door_dock_{side}", slide=1.45, axis="y")
        ship.door(f"door_dock_{side}", (sd*(x-.22), Y(DOCK_S), F3), (w, 2.1), ("dock", "outside"), True, seconds=2.5)
        ship.solid((sd*(x-.22), Y(DOCK_S), F3+1.05), (.12, w, 2.1), door=f"door_dock_{side}")
        ship.moves(p, f"dock_{side}", slide=1.45, axis="y")
        ship.dock(side, (sd*(x+.42), Y(DOCK_S), F3), (sd, 0, 0), (w, 2.1), f"door_dock_{side}", f"dock_{side}", seconds=3)
        c = ship.part(f"collar_{side}", (sd*x, Y(DOCK_S), F3+1.05))
        a, b = P.rounded(3.0, 3.0, .7), P.rounded(2.3, 2.5, .45)
        m = P.ring(a, b, -.25, .3, GREY).join(P.ring(P.rounded(2.9, 2.9, .7), P.rounded(2.5, 2.6, .5), .3, .42, BLACK))
        for u, v in ((-1.33, 0), (1.33, 0)):
            m.join(P.box(.2, .6, .3, YELLOW, .03, (u, v, .3)))
        c.join(m.turned("z", 90).turned("y", 90) if sd > 0 else m.turned("z", 90).turned("y", -90))
        ship.moves(c, "dock", slide=sd*1.3, axis="x")
        ship.mark(f"dock_{side}", (sd*(x+.42), Y(DOCK_S), F3+1.05))
        for e in (-1, 1):
            ship.outside.join(P.nav_light("lightgreen", .1).turned("y", 90*sd).at(sd*(HULL.half_width(DOCK_S, -1.05)-.02), Y(DOCK_S)+e*1.75, -1.05))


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
    v = [(x, y, z) for z in (zb, top) for x, y in ((-RAMP_X+.03, 0), (RAMP_X-.03, 0), (RAMP_X-.03, ln-.03), (-RAMP_X+.03, ln-.03))]
    p.add([(a, b, c-piv[2]) for a, b, c in v], [(3, 2, 1, 0)], "tile")
    p.add([(a, b, c-piv[2]) for a, b, c in v], [(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7), (4, 5, 6, 7)], pal("#5F5F5C", .7, .2))
    if d < 2:
        for x in (-RAMP_X+.25, RAMP_X-.25):
            p.join(P.box(.14, ln-.1, .012, YELLOW, 0, (x, ln/2, .157)))
        for k in range(18):                                    # grip bars
            p.join(P.box(2*RAMP_X-.9, .07, .03, DARK, 0, (0, .5+k*.6, .16)))
        for e in (-1, 1):
            out.join(P.rod((e*(RAMP_X-.12), Y(s0)+4, -10.95), (e*(RAMP_X-.12), Y(s0)+.4, -11.5), .07, STEEL, 8))
    ship.moves(p, "door_ramp", turn=-SLOPE, axis="x")
    ship.door("door_ramp", (0, Y(s0)+1, F1), (2*RAMP_X, 2.8), ("triage", "outside"), True, seconds=7)
    ship.solid((0, Y(s0)+ln/2, zb+.15), (2*RAMP_X, ln, .3), kind="floor", door="door_ramp")
    a = math.radians(SLOPE)
    c = np.array(piv)+np.array([0, math.cos(a), -math.sin(a)])*ln/2
    ship.solid(c, (2*RAMP_X-.06, ln, .3), rot("x", -SLOPE), "ramp", "door_ramp", "open")
    ship.entry("ramp", (0, Y(s0)+ln*math.cos(a)+1.6, GROUND), "door_ramp")
    # walls of the well between belly and deck
    for x in (-RAMP_X, RAMP_X):
        e = math.copysign(1, x)
        out.add([(x, Y(s0-2), zb), (x, Y(s1), zb), (x, Y(s1), F1), (x, Y(s0-2), F1)], [(0, 1, 2, 3) if e < 0 else (3, 2, 1, 0)], YELLOW)
        ship.solid((x+e*.1, Y((s0+s1)/2-1), (zb+F1)/2), (.2, s1-s0+2, F1-zb))
    out.add([(-RAMP_X, Y(s1), zb), (RAMP_X, Y(s1), zb), (RAMP_X, Y(s1), F1), (-RAMP_X, Y(s1), F1)], [(0, 1, 2, 3)], DARK)
    ship.lamp("light_ramp", (0, Y(s1)-.5, zb-.3), "#FFF4E0", 5, 14, "landing", (0, -.3, -1))


def lumps(ship):
    q = (0, .06, .12, .2, .25, .32, .4, .46, .5, .54, .6, .68, .75, .8, .88, .94)
    for name, a, b in (("tail", (3, 14, 26), 0), ("middle", (26, 57, 91), 0), ("bow", (91, 99, 106, 113, 118, 120), 0)):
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
    for z, s0, s1, fl, cl, wins, drs in ((F1, 26, 95, [well], [port, lift], [], []), (F2, 26, 95, [port, lift], [stbd, lift], [], []),
                                         (F3, 30, 95, [stbd, lift], [port, lift], win3+dock, dock), (F4, 46, 93, [port, lift], [up5], win4, [])):
        k.plate(z, s0, s1, fl)
        k.plate(z+H, s0, s1, cl, False, "lining", solid=False)
        k.lining(s0, s1, z, z+H, wins, drs)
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
        k.cross(70, z, z+H, doors=[door(f"hall_{n}", 0, (aft[n], hall), 1.8)])
        k.cross(82, z, z+H, doors=[door(f"fore_{n}", 0, (hall, fwd[n]), 1.8)])
        k.long(-4.6, 70, 82, z, z+H, [door(wash, 72.4, (hall, wash), 1.0)])
        k.long(4.6, 70, 82, z, z+H, [door(f"lift_{n}", 75.6, (hall, "lift" if n == 1 else hall), 1.7, stripe=YELLOW, slide=-1)])
        k.cross(73.9, z, z+H, x0=4.6)
        k.cross(77.3, z, z+H, x0=4.6)
        k.long(7.1, 73.9, 77.3, z, z+H, rail=False)
        ship.room(hall, "Stairs", (-4.5, Y(70), z), (4.5, Y(82), z+H), n)
        ship.room(wash, "Washroom", (-min(k.hw(70, z+.4), 7.6), Y(70), z), (-4.7, Y(82), z+H), n)
        k.lights(hall, 70, 82, z+H, (-1.2, 1.2))
        k.lights(wash, 70, 82, z+H, (-6.0,), 4)
        washroom(ship, k, z)
        ship.term(f"term_lift_{n}", (4.45, Y(74.4), z+1.2), "lift", (-1, 0, 0))
        k.ins.join(P.box(.04, .14, .24, BLACK, .01, (4.5, Y(74.4), z+1.25))).join(P.box(.01, .05, .05, "lightamber", 0, (4.475, Y(74.4), z+1.3)))
        if n < 4:
            x = -LANE if n % 2 else LANE
            k.stair(x, STAIR[0], STAIR[1], z, z+3.3)
            k.guard(a, b, x-.72, x+.72, z+3.3)
        if n == 1 or n == 3:
            k.put(D.plant(), 4.0, 81.3, z+.6, solid=False)
            k.put(P.box(.4, .4, .6, WHITE, .03, (0, 0, .3)), 4.0, 81.3, z)
    # the lift car, waiting on deck 1
    x0, x1, y0, y1 = lift[2]+.06, lift[3]-.06, Y(lift[0])+.06, Y(lift[1])-.06
    car = ship.part("lift_main", ((x0+x1)/2, (y0+y1)/2, F1), where="inside")
    w, l = x1-x0, y1-y0
    car.join(P.box(w, l, .08, DARK, 0, (0, 0, -.02))).join(P.box(.05, l, 2.5, D.CABINET, 0, (w/2, 0, 1.25)))
    for e in (-1, 1):
        car.join(P.box(w, .05, 2.5, D.CABINET, 0, (0, e*l/2, 1.25))).join(P.box(w-.1, .05, .1, GREEN, .01, (0, e*(l/2-.05), .95)))
    car.join(P.box(w, l, .06, WHITE, 0, (0, 0, 2.5))).join(P.box(.6, 1.6, .02, "light", 0, (0, 0, 2.46)))
    ship.moves(car, "lift_main", slide=9.9, axis="z")
    ship.data["lifts"].append({"name": "lift_main", "part": "lift_main", "group": "lift_main", "stops": [0, 1/3, 2/3, 1],
                               "size": [round(w, 3), round(l, 3)], "seconds": 12})
    ship.room("lift", "Bed lift", (x0, y0, F1), (x1, y1, F1+2.45), 1)
    ship.solid(((x0+x1)/2, (y0+y1)/2, F1-.02), (w+.1, l+.1, .08), kind="floor")

    boards = 0
    for z, spans in ((F1, ((40, 70), (82, 95))), (F2, ((26, 42), (82, 95))), (F3, ((30, 44), (44, 60), (60, 70), (82, 95))), (F4, ((58, 70),))):
        for s0, s1 in spans:
            if z != F3:                                        # windows need the wall on deck 3
                D.strap_rail(ship, HULL, s0+.1, s1-.1, z+1.0, .19)
            for s, turn in ((s0+.09, 0), (s1-.09, 180)):
                e = 1 if turn == 0 else -1
                for x0, x1 in ((-6.2, -1.6), (1.6, 6.2)):      # cross walls: rail, and a board of notices
                    k.put(P.box(x1-x0, .05, .12, GREEN, .012, (0, .02, .92)), (x0+x1)/2, s, z, turn, solid=False)
                boards += 1
                k.put(board(boards), e*2.3, s, z+1.55, turn, solid=False)
    for x, c in ((-.95, MED), (.95, GREEN)):                   # floor lines lead to theatres and wards
        k.put(P.box(.09, 27.6, .008, c), x, 56, F2+.004, solid=False)
    deck1(ship, k, full, well)
    deck2(ship, k, full, half)
    deck3(ship, k, full)
    deck4(ship, k, full, up5)
    bridge(ship, k, up5)


def board(seed):
    """Notice board with papers and a clock beside it, wall at y = 0."""
    rng = np.random.default_rng(seed)
    m = P.box(1.1, .03, .7, pal("#A9814F", .8), .01, (0, .01, 0))
    if fine():
        for j in range(8):
            m.join(P.box(float(rng.uniform(.14, .24)), .008, float(rng.uniform(.14, .26)), pal(("#E4DDD2", "#D9C98A", "#9FB7C4", "#D98A5A")[int(rng.integers(4))], .9), 0,
                         (-.42+(j % 4)*.28, .03, -.17+(j//4)*.34)))
        m.join(P.cyl(.16, .03, WHITE, 20).turned("x", -90).at(.85, 0, .15)).join(P.box(.015, .01, .11, BLACK, 0, (.85, .035, .2)))
        m.join(P.box(.08, .01, .015, BLACK, 0, (.88, .035, .15)))
    return m


def washroom(ship, k, z):
    x = -k.hw(76, z+.05)
    for j in range(3):
        s = 75.2+j*1.5
        k.put(P.box(1.5, .05, 2.05, TEAL, .01, (0, 0, 1.08)), -6.55 if z > -10 else -6.4, s, z)
        k.wall_put(P.box(.4, .55, .42, WHITE, .06, (0, .32, .22)).join(P.box(.42, .16, .4, WHITE, .03, (0, .08, .62))), s+.75, z, -1)
    k.put(P.box(1.9, .5, .1, WHITE, .03, (0, .25, .86)).join(P.box(1.8, .04, .8, pal("#9FB0B5", .08, .9), 0, (0, .03, 1.6))), -6.1, 70.08, z)
    if fine():
        for j in (-.5, .5):
            k.put(P.tube([(0, .06, .92), (0, .06, 1.12), (0, .22, 1.12), (0, .22, 1.05)], .014, STEEL, 6, .05), -6.1+j, 70.08, z, solid=False)
        k.put(P.box(.3, .02, .5, ORANGE, .005, (0, 0, 1.2)), -4.72, 74.0, z, 90, solid=False)


# ---------------------------------------------------------------- deck 1
def deck1(ship, k, full, well):
    z = F1
    full("engineering", "Engineer's bay", 26, 40, z, 1)
    full("triage", "Triage hall", 40, 70, z, 1)
    full("suits", "Suit room", 82, 95, z, 1)
    k.cross(40, z, z+H, doors=[door("engineering", 0, ("engineering", "triage"), 1.8, airtight=True, stripe=YELLOW)], mats=("ribbed", "lining"))
    # engineer's bay
    k.put(reactor(), 0, 32.5, z, low=1.0)
    ship.term("term_reactor", (0, Y(35.0), z+1.2), "reactor", (0, 1, 0), 1.4)
    for j, (s, c, use) in enumerate(((28, "#5E8F92", "cooler"), (31, "#5E8F92", "cooler"), (34, "#3F6EA3", "shield"), (37, "#C9C5BB", "drive"))):
        k.wall_put(D.unit(2.2, 1.0, 1.9, c), s, z, 1)
        ship.term(f"term_{use}_{j+1}", (5.9, Y(s), z+1.2), use, (-1, 0, 0), 1.5)
    k.wall_put(D.unit(2.2, 1.0, 1.9, "#A6A29A"), 28, z, -1)
    ship.term("term_air", (-5.9, Y(28), z+1.2), "air", (1, 0, 0), 1.5)
    for s in (31, 33.4):
        k.wall_put(tank(.75, 2.4, "#3F6EA3" if s < 32 else "#DAD7CF").at(0, .8), s, z, -1)
    ship.term("term_tanks", (-5.9, Y(32.2), z+1.2), "tanks", (1, 0, 0), 1.6)
    k.wall_put(D.rack(2.6, .5, 2.0, 4, True, 4), 36.6, z, -1)
    k.put(D.fuse_shelf(8, 1.4), 3.2, 39.9, z, 180, solid=False)
    k.put(D.fuse_shelf(8, 1.4), 5.0, 39.9, z, 180, solid=False)
    ship.term("term_fuses", (4.1, Y(39.8), z+1.3), "fuses", (0, -1, 0))
    k.put(P.extinguisher(), -1.4, 39.85, z+.5, solid=False)
    k.put(bench(2.4, .7, False), -4.0, 39.9, z, 180)
    if fine():
        for x, r, c in ((-3.2, .14, WHITE), (-2.8, .1, D.RUSSET), (3.0, .16, STEEL), (3.5, .09, GREEN)):
            k.ins.join(P.tube([(x, Y(26.2), z+H-.25), (x, Y(39.8), z+H-.25)], r, c, 10))
        for s in (31, 34):
            k.ins.join(P.tube([(1.1, Y(32.5), z+2.1), (3.2, Y(s), z+2.1), (5.6, Y(s), z+2.0)], .13, STEEL, 10, .4))
    k.lights("engineering", 26, 40, z+H, (-4.6, 4.6), 3.4, energy=1.6)
    # triage hall and the ramp well
    k.guard(well[0]+2, well[1], -RAMP_X, RAMP_X, z, open_end=-1)
    lip = math.hypot(1.9, .72)
    ang = math.degrees(math.atan2(.72, 1.9))
    k.ins.add([(-RAMP_X, Y(well[0]), z), (RAMP_X, Y(well[0]), z), (RAMP_X, Y(RAMP[0])+.05, z-.8), (-RAMP_X, Y(RAMP[0])+.05, z-.8)], [(0, 1, 2, 3)], "deck")
    ship.solid((0, Y(well[0])+.95-.02, z-.4-.05), (2*RAMP_X, lip+.15, .1), rot("x", -ang-1.8), "ramp")
    for x in (-1.9, 1.9):
        k.ins.join(P.box(.12, 15.4, .012, YELLOW, 0, (x, Y(48), z+.006)))
    for j, s in enumerate((42.4, 45.0, 47.6, 50.2, 52.8)):
        for sd in (-1, 1):
            k.wall_put(bed((MED, TEAL)[j % 2]), s, z, sd, deep=.25)
            if s < 52:
                x = sd*(k.hw(s, z+.1)-.2)
                k.put(screen_curtain(2.0+.4*(j % 2)), x, s+1.3, z, 90*sd, solid=False)
            ship.term(f"term_bed_1{'lr'[sd > 0]}{j+1}", (sd*5.4, Y(s), z+.8), "bed", (-sd, 0, 0), 1.6)
    k.put(stretcher(), 1.2, 53.2, z, 8)
    k.put(stretcher(), -3.4, 58.5, z)
    k.put(stretcher(), -4.3, 58.5, z)
    k.wall_put(D.rack(3.0, .5, 2.0, 4, True, 7), 59, z, 1)
    k.wall_put(D.rack(3.0, .5, 2.0, 4, True, 8), 62.5, z, 1)
    k.wall_put(D.cupboard(3.0, .5, 1.9, .02, 5), 63, z, -1)
    ship.term("term_stores_1", (6.6, Y(60.5), z+1.2), "locker", (-1, 0, 0), 1.5)
    for s in (65.8, 67.4):                                     # crates of supplies strapped by the forward wall
        for sd in (-1, 1):
            k.put(P.crate("#E4DDD2" if sd < 0 else "#3F6EA3"), sd*5.8, s, z)
            ship.crate_slot((sd*5.8, Y(s), z))
    k.put(D.cupboard(1.6, .6, .95, 0, 3), 3.6, 41.0, z, 0)      # triage desk
    ship.term("term_triage", (3.6, Y(41.7), z+1.1), "patients", (0, 1, 0))
    ship.term("term_ramp", (2.75, Y(57.4), z+1.1), "doors", (1, 0, 0))
    k.put(P.box(.12, .12, 1.0, YELLOW, .02, (0, 0, .5)).join(P.box(.2, .2, .22, BLACK, .02, (0, 0, 1.05))), 2.75, 57.2, z)
    k.lights("triage", 40, 70, z+H, (-3.6, 3.6), 3.4, energy=1.5)
    k.beams(40, 70, z+H, 5)
    # suit room
    for sd in (-1, 1):
        for j in range(8):
            s = 83.4+j*1.0
            if sd < 0 or j < 5:
                k.wall_put(suit(), s, z, sd, solid=False, deep=.25)
        k.wall_put(P.box(7.6, .4, .08, "wood", .01, (0, .8, .45)).join(P.box(7.4, .3, .4, D.CABINET, .01, (0, .8, .2))), 87, z, sd)
        k.put(D.locker(.9, .5), sd*3.4, 94.85, z, 180)
        k.put(D.locker(.9, .5), sd*2.4, 94.85, z, 180)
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
        k.wall_put(D.cupboard(5.0, .45, .9, .02, 8), s, z, -1)
        k.wall_put(D.cupboard(5.0, .3, .6, 1.5, 8), s, z, -1, solid=False)
        for e, m in ((-1, D.unit(.6, .5, 1.3, "#DAD7CF")), (1, D.unit(.7, .5, 1.1, "#9FB7C4"))):
            k.put(m, -4.6, s+e*4.35, z, 0 if e < 0 else 180)
        k.put(P.box(.7, .5, .04, STEEL, .01, (0, 0, .9)).join(P.rod((0, 0, 0), (0, 0, .9), .03, STEEL, 8)).join(P.cyl(.25, .04, DARK, 12))
              .join(P.box(.5, .3, .02, MED, 0, (0, 0, .93))), -3.5, s+1.4, z)
        ship.term(f"term_theatre_{n}", (-4.0, Y(s), z+1.0), "surgery", (1, 0, 0), 1.3)
        k.lights(f"theatre_{n}", s-4.5, s+4.5, z+H, (-6.0, -3.0), 3, energy=1.3)
    k.put(scanner_ring(), -5.0, 65.4, z, 180)
    k.put(P.box(.08, 3, .9, D.CABINET, 0, (0, 0, .45)).join(P.box(.04, 3, 1.1, "glassclear", 0, (0, 0, 1.45))), -3.0, 61.7, z)
    k.put(bench(1.2, .5, True, 3), -2.2, 60.1, z)
    ship.term("term_imaging", (-2.2, Y(61.0), z+1.0), "body_scan", (0, 1, 0))
    k.lights("imaging", 60, 70, z+H, (-5.0,), 3)
    for j, s in enumerate((43.6, 46.4, 49.2, 53.2, 56.0, 58.6)):   # intensive care: glass between beds, more machines
        k.wall_put(bed(TEAL), s, z, 1, deep=.1)
        k.wall_put(D.unit(.45, .4, 1.2, "#DAD7CF"), s+.95, z, 1)
        if j < 5:
            k.put(P.box(2.3, .05, 1.9, "glassclear", 0, (0, 0, 1.05)).join(P.box(2.3, .07, .1, GREEN, .01, (0, 0, .15))), 6.6, s+1.4, z)
        ship.term(f"term_bed_2r{j+1}", (6.4, Y(s), z+.8), "bed", (-1, 0, 0), 1.6)
    k.put(D.cupboard(2.4, .6, 1.0, 0, 4), 1.55, 55.6, z, -90)
    ship.term("term_nurses", (2.3, Y(55.6), z+1.1), "patients", (1, 0, 0))
    k.lights("intensive", 42, 60, z+H, (3.0, 6.4), 3.2, energy=1.3)
    for j, s in enumerate((61.6, 64.3, 67.0)):                 # pharmacy shelves
        k.put(D.rack(3.4, .45, 2.1, 5, True, 20+j), 5.6, s, z)
    k.put(D.cupboard(1.8, .6, 1.0, 0, 3), 3.2, 69.9, z, 180)
    ship.term("term_pharmacy", (3.4, Y(63.0), z+1.1), "medicine", (1, 0, 0), 1.6)
    k.lights("pharmacy", 60, 70, z+H, (3.0, 6.0), 3.2)
    ward(ship, k, "2a", z, (28.2, 30.9, 33.6, 36.3, 39.0), 26, 42)
    k.put(D.table(.8, 1.2, 4), 0, 30, z, low=.9)
    k.lights("recovery", 26, 42, z+H, (-3.4, 3.4))
    k.beams(26, 42, z+H, 5)
    ward(ship, k, "2b", z, (83.8, 86.6, 89.4, 92.2), 82, 95, TEAL)
    k.lights("burns", 82, 95, z+H, (-3.2, 3.2), warm=True)
    k.put(D.cupboard(3.0, .5, 1.9, .02, 5), 0, 94.9, z, 180)


def ward(ship, k, tag, z, places, s0, s1, cover=MED, side=(-1, 1)):
    for sd in side:
        for j, s in enumerate(places):
            k.wall_put(bed((cover, D.ORANGE, cover)[(j+sd) % 3]), s, z, sd, deep=.1)
            k.wall_put(D.cupboard(.45, .42, .6, 0, 1), s+.8, z, sd)
            if fine() and j % 2 == 0:
                k.wall_put(P.cyl(.04, .09, RED, 8).at(0, .25, .6), s+.8, z, sd, solid=False)
            elif fine():
                k.wall_put(D.plant().at(0, .25, .6), s+.8, z, sd, solid=False)
            if j < len(places)-1:
                k.put(screen_curtain(2.2 if j % 2 else 1.5), sd*(k.hw(s, z+.1)-.15), (s+places[j+1])/2+.05, z, 90*sd, solid=False)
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
            k.wall_put(bench(2.8, .7, True, 10+j+sd), s, z, sd)
            k.wall_put(D.cupboard(2.8, .34, .6, 1.6, 5), s, z, sd, solid=False)
    for s in (34, 40):
        k.put(bench(3.0, .7, True, 31), 0, s-.7, z)
        k.put(bench(3.0, .7, True, 33), 0, s+.7, z, 180)
        for x in (-2.0, 2.0):
            k.put(D.stool(), x, s, z)
    ship.term("term_lab", (0, Y(41.2), z+1.0), "laboratory", (0, 1, 0))
    k.put(tank(.6, 2.2, "#9FB7C4"), 5.6, 31.0, z)
    k.lights("lab", 30, 44, z+H, (-4.4, 4.4))
    ward(ship, k, "3", z, (45.8, 48.5, 51.2, 53.9, 56.6), 44, 60)
    k.put(D.table(.8, 1.2, 4), 0, 48.5, z, low=.9)
    k.put(D.cupboard(1.6, .6, 1.0, 0, 3), 0, 54.5, z)
    k.put(D.plant(), .5, 54.8, z+1.0, solid=False)
    ship.term("term_ward", (0, Y(55.3), z+1.1), "patients", (0, 1, 0))
    k.lights("ward", 44, 60, z+H, (-3.4, 3.4))
    k.beams(44, 60, z+H, 5)
    for sd, t in ((-1, "left"), (1, "right")):                 # docks
        x = k.hw(DOCK_S, z+1)
        k.ins.join(P.door_frame(1.4, 2.1, .16, YELLOW, .14).turned("z", 90).at(sd*(x-.02), Y(DOCK_S), z))
        ship.term(f"term_dock_{t}", (sd*(x-.1), Y(DOCK_S)+1.35, z+1.2), "dock", (-sd, 0, 0))
        k.put(P.box(.08, .3, .4, BLACK, .02), sd*(x-.1), DOCK_S+1.35, z+1.3, solid=False)
        k.put(stretcher(), sd*4.6, 61.8, z, 90)
        for s in (62.1, 68.6):
            k.wall_put(D.locker(.8, .5, 1.95, ORANGE), s, z, sd)
        k.put(P.box(2.6, .1, .012, YELLOW, 0), sd*(x-1.5), DOCK_S-.95, z+.006, solid=False)
        k.put(P.box(2.6, .1, .012, YELLOW, 0), sd*(x-1.5), DOCK_S+.95, z+.006, solid=False)
    k.put(P.box(2.4, .5, .08, "wood", .01, (0, 0, .45)).join(P.box(2.2, .4, .4, D.CABINET, .01, (0, 0, .21))), 0, 65, z)
    k.lights("dock", 60, 70, z+H, (-2.6, 2.6))
    k.beams(60, 70, z+H, 3.4)
    k.beams(82, 95, z+H, 4)
    k.put(P.box(4.2, 5.4, .015, pal("#5F6F7E", .95), 0), -3.6, 88.5, z+.008, solid=False)
    k.put(P.box(4.0, 5.2, .005, pal("#A39A84", .95), 0), -3.6, 88.5, z+.018, solid=False)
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
    k.put(P.box(1.0, .6, .05, "wood", .01, (0, 0, .4)).join(P.box(.8, .4, .36, D.CABINET, 0, (0, 0, .18))), -4.4, 88.5, z, 90)
    for x, s in ((-6.4, 93.6), (5.6, 93.6)):
        k.put(P.box(.5, .5, .5, WHITE, .05, (0, 0, .25)), x, s, z)
        m = D.plant()
        k.put(m.moved(np.diag([2.4, 2.4, 2.4, 1])), x, s, z+.5, solid=False)
    ship.term("term_kitchen_3", (-3.4, Y(82.8), z+1.0), "kitchen", (0, 1, 0))
    k.lights("dayroom", 82, 95, z+H, (-3.0, 3.0), warm=True)


def sofa(w=2.2, c=D.BLUE):
    m = P.box(w, .75, .3, c, .06, (0, .42, .3)).join(P.box(w, .2, .5, c, .06, (0, .12, .62))).join(P.box(w-.1, .6, .12, DARK, 0, (0, .4, .08)))
    for e in (-1, 1):
        m.join(P.box(.16, .75, .5, c, .05, (e*(w/2), .42, .35)))
    return m.join(P.box(.36, .12, .34, ORANGE, .05).turned("x", 15).at(w*.3, .3, .62))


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
                k.put(m if e < 0 else m.mirrored(), sd*5.55, s+e*1.72, z, 0 if e < 0 else 180)
        k.put(D.locker(.8, .5), sd*2.2, 46.1, z)
        k.put(D.locker(.8, .5), sd*3.1, 46.1, z)
    k.put(D.table(.8, 1.2, 4), 0, 50.5, z, low=.9)
    k.lights("bunks", 46, 58, z+H, (-1.6, 1.6), warm=True, energy=.8)
    ship.term("term_bunks", (-3.6, Y(52.1), z+.9), "rest", (1, 0, 0), 1.6)
    k.put(D.galley(4.4), -3.4, 58.1, z)
    k.wall_put(D.cupboard(3.6, .5, 1.9, .02, 6), 63, z, -1)
    ship.term("term_galley", (-3.4, Y(58.8), z+1.0), "kitchen", (0, 1, 0))
    for x, s in ((-3.0, 63), (-3.0, 67), (3.0, 63), (3.0, 67)):
        k.put(D.table(.85, 1.6, 4), x, s, z, low=.9)
    k.put(sofa(3.0, D.RUSSET), 3.8, 58.1, z)
    k.beams(58, 70, z+H, 4)
    m = D.cupboard(3.2, .8, 1.0, 0, 5).join(P.box(3.4, .95, .05, "wood", .012, (0, .4, 1.02)))
    for j, c in enumerate((RED, STEEL, WHITE, YELLOW, STEEL)):
        m.join(P.cyl(.09, .16, c, 12).at(-1.3+j*.6, .4, 1.045))
    k.put(m, -3.4, 60.6, z)                                    # serving counter
    for x in (-6.2, 6.2):
        k.put(P.box(.5, .5, .5, WHITE, .05, (0, 0, .25)), x, 69.4, z)
        k.put(D.plant().moved(np.diag([2.4, 2.4, 2.4, 1])), x, 69.4, z+.5, solid=False)
    k.lights("mess", 58, 70, z+H, (-3.0, 3.0), warm=True)
    # operations: desks round the hull, stair to the bridge
    k.stair(-LANE, 84.4, 5.1, z, F5)
    for s in (85.0, 88.0, 91.0):
        k.wall_put(bench(2.2, .7, False), s, z, 1)
        k.wall_put(P.box(.7, .06, .4, BLACK, .015, (0, .2, 1.3)).join(P.box(.64, .01, .34, pal("#1F5A57", .3), 0, (0, .235, 1.3))), s, z, 1, solid=False)
        k.put(D.stool(), k.hw(s, z+1.8)-1.2, s, z)
    ship.term("term_ops", (5.7, Y(88), z+1.0), "contracts", (-1, 0, 0), 1.5)
    k.put(D.table(1.4, 2.0, 0), 1.4, 90.5, z)
    k.put(D.rack(2.4, .4, 2.0, 5, True, 60), 1.0, 92.85, z, 180)
    k.lights("ops", 82, 93, z+H, (1.4, 4.4))


# ---------------------------------------------------------------- bridge
def bridge(ship, k, up5):
    z = F5
    x_wall, y0, y1 = 4.5, Y(83.5), Y(93.2)
    ins = ship.inside
    zc = 4.72
    # lobby under the rising spine
    k.plate(z, 83.5, 93.2, [up5])
    w = 4.0
    ins.add([(-w, y0, zc), (w, y0, zc), (w, y1, zc), (-w, y1, zc)], [(3, 2, 1, 0)], "lining")
    for sd in (-1, 1):
        ins.add([(sd*w, y0, z), (sd*w, y1, z), (sd*w, y1, zc), (sd*w, y0, zc)], [(0, 1, 2, 3) if sd > 0 else (3, 2, 1, 0)], "lining")
        k.box(sd*w-.05 if sd > 0 else -w-.05, w+.05 if sd > 0 else -w+.05, y0, y1, z, zc)
        ins.join(P.box(.05, 9.2, .12, GREEN, .012, (sd*(w-.04), (y0+y1)/2, z+.92)))
    k.cross(83.5, z, zc, -w, w)
    k.guard(up5[0], up5[1], up5[2], up5[3], z)
    ship.room("bridge_lobby", "Chart room", (-w, y0, z), (w, y1, zc), 5)
    k.put(D.table(1.2, 2.2, 0), 1.6, 87.5, z)
    k.put(D.rack(2.0, .35, 1.6, 4, True, 71), 2.6, 83.6, z)
    k.put(D.cupboard(1.4, .5, .95, 0, 2), 3.95, 91.3, z, 90)
    ship.term("term_charts", (1.6, Y(88.8), z+1.0), "map", (0, 1, 0))
    k.lights("chart", 83.5, 93.2, zc, (1.5,), 3.2, warm=True)
    # bridge floor inside the skirt
    k.cross(93.25, z, zc+.6, -4.3, 4.3, [door("bridge", 0, ("bridge_lobby", "bridge"), 1.4, airtight=True)])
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
    ship.room("bridge", "Bridge", (-4.5, Y(93.4), z), (4.5, 43.4, Z_ROOF-.1), 5)
    dz = .3                                                    # the pilots sit one step up to see over the nose
    k.put(P.box(4.6, 3.6, dz, pal("#6A6A66", .7), .03, (0, 0, dz/2)), 0, 101.4, z, solid=False)
    k.box(-2.3, 2.3, Y(99.6), Y(103.2), z, z+dz, "floor")
    if fine():
        k.put(P.box(4.6, .06, .02, YELLOW, 0), 0, 99.65, z+dz, solid=False)
    zp = z+dz
    for x, n, role in ((-1.15, "pilot", "pilot"), (1.15, "copilot", "copilot")):
        k.put(D.pilot_seat(), x, 101.4, zp, low=1.0)
        ship.seat(f"seat_{n}", (x, Y(101.4), zp+.52), (x, Y(101.5), zp+1.28), role)
        D.stick(ship, n, (x+(.42 if x < 0 else -.42)*-1, Y(101.7), zp+.66))
    D.dash(ship, ("main", "map", "systems", "load", "crew"), (0, Y(102.6), zp+.42), 4.2, .36, .5, floor=zp)
    ship.solid((0, Y(102.75), zp+.45), (4.2, .5, .9), kind="furniture")
    D.console(ship, (0, Y(101.8), zp), 4, 1.1, .6)
    ship.solid((0, Y(101.8), zp+.3), (.36, 1.1, .6), kind="furniture")
    D.overhead(ship, (0, Y(101.9), Z_ROOF-.3), 2.0, .6)
    for sd, n, role, s, use in ((-1, "engineer", "engineer", 96.6, "power"), (1, "scanner", "scanner", 96.6, "scanner"),
                                (-1, "medic", "medic", 99.1, "patients"), (1, "traffic", "crew", 99.1, "dock_control")):
        x = sd*3.95                                            # desks along the sides, facing out
        desk = P.box(1.8, .55, .06, "wood", .012, (0, .28, .76)).join(P.box(1.7, .4, .72, D.CABINET, .012, (0, .22, .37)))
        desk.join(P.box(1.7, .1, .3, pal("#3E3F3E", .6), .01, (0, .08, .92)))
        if fine():
            desk.join(P.cyl(.04, .09, (RED, WHITE)[sd > 0], 10).at(.75, .4, .79))
            for j in range(8):
                desk.join(P.box(.02, .02, .03, RED if j == 3 else STEEL, 0, (-.7+j*.2, .3, .8)))
        k.put(desk, x+sd*.42, s, z, 90*sd)
        for j in (-1, 1):
            p = ship.part(f"screen_{n}_{(j+3)//2}", (x+sd*.28, Y(s)+j*.4, z+.93), where="inside")
            v = [(0, -.17*sd*-1, -.11), (0, .17*sd*-1, -.11), (0, .17*sd*-1, .11), (0, -.17*sd*-1, .11)]
            p.add(v, [(0, 1, 2, 3)], "screen", [[(0, 0), (1, 0), (1, 1), (0, 1)]])
            ship.screen(f"screen_{n}_{(j+3)//2}", p, (.34, .22))
        sx = sd*3.15
        k.put(D.pilot_seat(), sx, s, z, -90*sd, low=1.0)
        ship.seat(f"seat_{n}", (sx, Y(s), z+.52), (sx, Y(s), z+1.25), role, (sd, 0, 0))
        ship.term(f"term_{use}", (x, Y(s)+.95, z+1.0), use, (-sd, 0, 0), 1.4)
    k.lights("bridge", 93.6, 100.5, Z_ROOF-.03, (-1.4, 1.4), 3.4, energy=.7)
    D.grab(ship, (-1.7, Y(100.6), Z_ROOF-.04), .35, rot("x", 180))
    D.grab(ship, (1.7, Y(100.6), Z_ROOF-.04), .35, rot("x", 180))


def build():
    ship = Ship("gannet", "Dray & Sons", LENGTH, GROUND, flies=("vtol",))
    outside(ship)
    guns.turret(ship, "turret_1", (0, 17.2), "Pike Single", 6, "Dray", scale=1.45)
    guns.turret(ship, "turret_2", (0, -15), "Pike Single", 6, "Dray", "down", scale=1.45)
    for k, (side, *at) in enumerate((("right", 16, -4.1), ("left", -10, -4.1))):
        guns.turret(ship, f"guard_{k+1}", at, "Lash", 4, "Dray", side, scale=1.3)
    inside(ship)
    if fine():
        furnish(ship, Decks(ship, HULL))
    ship.mark("cam_belly", (0, 0, -12.4))                    # the hand-landing view looks straight down from here
    return ship
