"""The Ox, Harrow's one-seat electric cargo tug.   python art/vehicles/tug.py [--out folder]

Same kit, axes and node names as the Cob (build.py): +X right, +Y nose, +Z up, ground at z = 0, origin half way between the
axles. The feet are between the front wheels, the seat behind them, and the last 1.7 m is a flat deck over the rear wheels."""
import functools
import json
import math
import shutil
import sys
import tempfile
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build as B  # noqa: E402
from build import bpy, K, P, Mesh, Ship, T, detail, fine, set_lod, set_round, g, box, pad, prism, rod, span, tube  # noqa: E402
from drudge import harrow as H  # noqa: E402
from drudge.things import bolts, cable, grip, stripes  # noqa: E402
from shipkit.mats import pal  # noqa: E402

# ---------------------------------------------------------------- sizes
TRACK, BASE, R, W = 1.34, 2.40, .27, .22
HX, HY = TRACK/2, BASE/2
UP, DOWN, STEER = .08, .08, 32
ARM_X = .25
FRONT, BACK = 1.525, -1.72
FLOOR = .356
BELOW = .308                                    # nothing between the axles is lower: ramps have a crest
SEAT_Y, HIP = .725, .776
WHEEL_C, WHEEL_R, TILT = (0, SEAT_Y+.40, HIP+.31), .16, B.TILT
TOP, TUBE = 1.848, .022
ROOF = TOP-TUBE
POST_Y, CAB_Y = 0.0, 1.10                       # the hoop behind the driver; the front of the roof
DECK, WIDE = .65, .802                          # top of the load deck, half its width
CRATE = .8
CRATES = [(-.401, -.468), (.401, -.468), (-.401, -1.272), (.401, -1.272)]
WELL = .372                                     # half width of the footwell between the front wheels
CORNERS = B.CORNERS

# ---------------------------------------------------------------- colours: "paint:" is the dirty picture below, tinted
YEL, GRY, BLK = "#C08F2E", "#8F8E88", "#1C1A18"
YELLOW, GREY, BELLY, RED = "paint:"+YEL, "paint:"+GRY, "paint:#2A2724", "paint:#7E2A20"
PLATE, STEP = "deckpaint", "steppaint"          # tread plate, with and without the crate places
PYEL, PGREY, SOOT = pal(YEL, .55), pal(GRY, .55, .2), pal(BLK, .8)
CAST, STEEL, DARK, BLACK, RUBBER = pal("#77756F", .5, .35), B.STEEL, B.DARK, B.BLACK, B.RUBBER
INK, WHITE, ORANGE, VINYL = pal("#1B1917", .7), pal("#D9D4C6", .5), pal("#B5561F", .6), pal("#35302A", .72)
WEB, MIRROR = pal("#A5692A", .9), pal("#AEB6B8", .06, 1)


def xcyl(x0, x1, y, z, r, mat, n=16, bevel=.005):
    return B.xcyl(x0, x1, y, z, r, mat, n, bevel if abs(x1-x0) > 3*bevel else 0)


def ycyl(y0, y1, x, z, r, mat, n=16, bevel=.004):
    return B.ycyl(y0, y1, x, z, r, mat, n, bevel if abs(y1-y0) > 3*bevel else 0)


@functools.cache
def picture():
    """Pale paint with grime, rust under the bolts and edges, and the tread plate. Colours are multiplied in."""
    at = H.picture((2048, 2048), 77, 400)
    side = at.region(1300, 750, a=(BACK, FRONT), b=(0, 1.86))
    ends = at.region(640, 730, a=(-.82, .82), b=(0, 1.86))
    top = at.region(640, 1290, a=(-.82, .82), b=(BACK, FRONT))
    deck = at.region(1000, 1060, a=(-.81, .81), b=(BACK, 0))
    step = at.region(380, 380, a=(0, .62), b=(0, .62))
    for k, (r, n) in enumerate(((side, 1), (ends, -1), (top, 0))):
        a0, a1, b0, b1 = *r.a, *r.b
        H.rust(r, a0, b0, a1, b1, .16, "#8A5A34", 20+k, .5, alpha=.30)
        H.rust(r, a0, b0, a1, b1, .05, "#5E3218", 30+k, .25, run=1 if n else 0, alpha=.45)
        r.chips(a0, b0, a1, b1, 130, "#55504A", 1.1)
    # road dirt low down, and runs below edges and bolts
    for r in (side, ends):
        for k in range(12):
            r.rect(r.a[0], 0, r.a[1], .30+.030*k, "#4B4036", alpha=.05)
        r.streaks(r.a[0], .55, r.a[1], 1.0, 40, .16, "#4A3526", .22, along="b")
    H.drips(side, [(y, z) for z in (.575, .62) for y in np.linspace(-.82, -.10, 9)], .12, alpha=.22)
    H.drips(side, [(y, z) for z in (.635, .92, .45) for y in np.linspace(.05, 1.5, 11)], .09, alpha=.22)
    H.drips(ends, [(x, z) for z in (.96, .63, .70) for x in np.linspace(-.58, .58, 9)], .11, alpha=.22)
    for a, b in ((-.84, .30), (-.84, .595)):
        side.line([(a, b), (-.08, b)], 3, "#6A4A30", alpha=.5)
    for r in (deck, step):
        tread(r)
    for i, (x, y) in enumerate(CRATES):
        for k in range(3):                                            # worn bright where crates are set down
            w = .33-.07*k
            deck.rect(x-w, y-w, x+w, y+w, "#8D8A83", alpha=.10, rough=.42)
        a = CRATE/2-.022
        for sx in (-1, 1):
            for sy in (-1, 1):                                        # corner marks
                deck.rect(x+sx*a-.011, y+sy*a-.011 if sy < 0 else y+sy*(a-.20), x+sx*a+.011, y+sy*(a-.20) if sy < 0 else y+sy*a+.011, YEL, rough=.6, metal=0, alpha=.88)
                deck.rect(x+sx*a-.011 if sx < 0 else x+sx*(a-.20), y+sy*a-.011, x+sx*(a-.20) if sx < 0 else x+sx*a+.011, y+sy*a+.011, YEL, rough=.6, metal=0, alpha=.88)
        deck.text(str(i+1), x, y, 74, YEL, alpha=.62)
    H.rust(deck, -.81, BACK, .81, 0, .22, "#5E3218", 51, .5, alpha=.45)
    H.rust(deck, -.81, BACK, .81, 0, .07, "#7A3B2A", 52, .2, alpha=.5)
    deck.chips(-.81, BACK, .81, 0, 500, "#3A3733", 2)
    deck.streaks(-.7, -1.6, .7, -.2, 70, .5, "#A09C94", .22, along="b")
    H.rust(step, 0, 0, .62, .62, .15, "#5E3218", 53, .5, alpha=.4)
    return dict(atlas=at, side=side, ends=ends, top=top, deck=deck, step=step)


def tread(r):
    """Rolled steel plate with raised lozenges, 34 mm apart."""
    r.fill("#5F5C57", rough=.58, metal=.35)
    d, k = .034, .7071
    for i in range(int((r.a[1]-r.a[0])/d)+1):
        for j in range(int((r.b[1]-r.b[0])/d)+1):
            x, y, s = r.a[0]+i*d, r.b[0]+j*d, 1 if (i+j) % 2 else -1
            u, v = np.array((k, s*k))*.0135, np.array((-s*k, k))*.0042
            c = np.array((x, y))
            r.poly([c-u, c-v*1.0, c+u, c+v*1.0], "#8B8780", rough=.40, metal=.55, height=1.1)


def unwrap(m):
    """Gives every painted face its place in the picture, looking at it along the axis it faces most."""
    v, pic = np.asarray(m.v), picture()
    out = []
    for idx, mat, smooth, uv in m.f:
        if uv is None and mat.startswith(("paint", PLATE, STEP)):
            p = v[list(idx)]
            n = sum(np.cross(p[i]-p[0], p[i+1]-p[0]) for i in range(1, len(p)-1))
            a = int(np.argmax(np.abs(n)))
            if mat in (PLATE, STEP):
                if a == 2 and n[2] > 0 and mat == PLATE:
                    uv = [pic["deck"].uv(*q[:2]) for q in p]
                elif a == 2 and n[2] > 0:
                    low = p.min(0)
                    uv = [pic["step"].uv(q[0]-low[0], q[1]-low[1]) for q in p]
                else:
                    uv = [pic["step"].uv(.3+.01*i, .3) for i in range(len(p))]
                mat = "paint"
            else:
                r = pic[("side", "ends", "top")[a]]
                uv = [r.uv(*{0: (q[1], q[2]), 1: (q[0], q[2]), 2: (q[0], q[1])}[a]) for q in p]
        out.append((idx, mat, smooth, uv))
    m.f = out
    return m


def sides(x0, x1):
    """The same stretch of |x| on both sides, as (side, low x, high x)."""
    return [(s, *sorted((s*x0, s*x1))) for s in (-1, 1)]


def label(s, high, mat, at, face):
    """Harrow's wide lettering on a surface that looks along face."""
    if not fine() and high < .085:
        return Mesh()
    m = H.words(s, high, mat, track=.20, wide=1.22)
    if face != "+z":
        m = m.turned("x", 90).turned("z", {"-y": 0, "+x": 90, "+y": 180, "-x": -90}[face])
    return m.at(*at)


def heads(points, face, r=.009, h=.006, mat=CAST):
    """Bolt heads at points, on surfaces that look along face."""
    if not fine():
        return Mesh()
    m = bolts([(0, 0, 0)], r, h, mat)
    m = {"+z": m, "+x": m.turned("y", 90), "-x": m.turned("y", -90), "+y": m.turned("x", -90), "-y": m.turned("x", 90)}[face]
    out = Mesh()
    for p in points:
        out.join(m.at(*p))
    return out


# ---------------------------------------------------------------- wheels
def wheel():
    """Solid lugged tyre on a pressed steel disc, for the right side. Axle along X, hub at 0, outside +X."""
    d = detail()
    m = Mesh()
    if d == 2:
        m.join(P.lathe([(.165, -.105), (.262, -.095), (.262, .095), (.165, .105)], RUBBER, 40))
        m.join(P.lathe([(.165, .07), (.0, .09)], PYEL, 40)).join(P.lathe([(0, .0), (.165, .0)], DARK, 40))
        return m.turned("y", 90)
    n, k = (32, 24) if d == 0 else (18, 18)
    m.join(P.lathe([(.170, -.088), (.186, -.104), (.232, -.109), (.250, -.094), (.254, 0), (.250, .094), (.232, .109), (.186, .104), (.170, .088)]
                   if d == 0 else [(.170, -.088), (.20, -.107), (.25, -.094), (.25, .094), (.20, .107), (.170, .088)], RUBBER, n))
    m.join(P.lathe([(.154, -.098), (.172, -.100), (.174, -.086)], CAST, k))                      # rim flanges and barrel
    m.join(P.lathe([(.174, .086), (.172, .100), (.156, .098), (.150, .055)], PYEL, k))
    m.join(P.lathe([(.152, .02), (.152, -.098)], CAST, k))
    m.join(P.lathe([(.156, .052), (.147, .046), (.088, .046), (.078, .060), (.068, .062), (.060, .080), (0, .084)], PYEL, k))
    m.join(P.lathe([(0, .002), (.088, .002), (.092, .030), (.152, .020)], DARK, k))               # brake drum and the disc's back
    k = 18 if d == 0 else 9
    for i in range(k):
        for s in (-1, 1):
            a = 2*math.pi*(i+(.25 if s > 0 else -.25))/k
            line = [(a, s*.004, R), (a-.16, s*.060, R-.002), (a-.27, s*.104, R-.013)]
            B.cleat(m, line if d == 0 else line[::2], .034)
            if d == 0:                                                                           # the lug goes on down the shoulder
                c, t = math.cos(a-.27), math.sin(a-.27)
                m.join(P.box(.030, .030, .006, RUBBER, 0).turned("z", math.degrees(a-.27)).at(.240*c, .240*t, s*.1065))
    if d == 0:
        for i in range(6):
            a = math.radians(60*i)
            at = (.117*math.cos(a), .117*math.sin(a))
            m.join(P.lathe([(.0205, .0455), (.0205, .050), (.016, .050), (.016, .0468)], PYEL, 8).at(*at, 0))
            m.join(P.lathe([(.0165, .0468), (0, .0468)], SOOT, 8).at(*at, 0))                   # hand holes
            a += math.radians(30)
            m.join(P.cyl(.0085, .016, STEEL, 6).at(.0725*math.cos(a), .0725*math.sin(a), .060))
        m.join(P.cyl(.030, .012, CAST, 16, bevel=.003).at(z=.083)).join(P.cyl(.010, .007, STEEL, 6).at(z=.094))
        m.join(P.cyl(.004, .02, STEEL, 6).at(.160, 0, .080))                                      # balance weight
    return m.turned("y", 90)


# ---------------------------------------------------------------- suspension
LOW, HIGH = (.235, .235), (.297, .318)          # heights of the wishbones at their inner and outer ends


def arm(sx, sy):
    """One corner's wishbones, upright and half shaft: it turns about the lower pivot line. World axes."""
    y, front = sy*HY, sy > 0
    def X(x): return sx*x
    m = Mesh()
    if detail() == 2:
        return m.join(rod((X(ARM_X), y, .24), (X(.58), y, .24), .022, DARK)).join(rod((X(ARM_X), y, .297), (X(.58), y, .318), .016, DARK))
    for xi, (zi, zo), half, r in ((ARM_X, LOW, .078, .016), (ARM_X+.012, HIGH, .072, .011)):
        for s in (-1, 1):
            m.join(rod((X(xi), y+s*half, zi), (X(.582), y+s*.014, zo), r, PGREY, 8))
        m.join(ycyl(y-half-.030, y+half+.030, X(xi), zi, r*1.15, DARK, 10))
        m.join(P.cyl(.024, .034, DARK, 12, bevel=.005).at(X(.584), y, zo-.017))
        x, k = xi+(.582-xi)*.5, half*.5+.010
        m.join(rod((X(x), y-k, zi+(zo-zi)*.5), (X(x), y+k, zi+(zo-zi)*.5), r*.7, PGREY, 8))
    m.join(span(*sorted((X(.566), X(.604))), y-.027, y+.027, .218, .336, CAST, .010))
    m.join(xcyl(X(.595), X(HX-.034), y, R, .040, CAST, 16))
    m.join(rod((X(.16), y, R), (X(.575), y, R), .015, STEEL, 10))
    for x in (.305, .525):
        m.join(P.lathe([(.016, 0), (.030, .010), (.019, .020), (.028, .030), (.016, .042)], BLACK, 8).turned("y", 90).at(X(x)-.021, y, R))
    t = y-.068 if front else y+.068
    e = y+(-.035 if front else .035)
    m.join(rod((X(ARM_X-.02), t, .274), (X(.575), e, .280), .0085, STEEL, 8))
    m.join(P.cyl(.014, .026, DARK, 10).at(X(.577), e, .267))
    if fine():
        m.join(tube([(X(.27), y+.030, .300), (X(.38), y+.045, .312), (X(.50), y+.030, .322), (X(.578), y+.018, .326)], .006, BLACK, 6, .05))
        for zi, xi, h in ((LOW[0], ARM_X, .108), (HIGH[0], ARM_X+.012, .102)):
            for s in (-1, 1):
                m.join(ycyl(y+s*h-.005, y+s*h+.005, X(xi), zi, .009, STEEL, 6))
    return m


# ---------------------------------------------------------------- the body
def chassis():
    m = Mesh()
    d = detail()
    for _, x0, x1 in sides(.184, .240):
        m.join(span(x0, x1, -1.64, 1.46, BELOW+.002, .343, DARK, .008))                                # main rails
    m.join(span(-.755, .755, .03, .885, .344, FLOOR, STEP, 0))                                   # cab floor, then between the wheels
    m.join(span(-WELL, WELL, .885, 1.40, .344, FLOOR, STEP, 0))
    m.join(span(-.70, .70, .06, .86, BELOW, .345, BELLY, .010))                                    # drive battery in its bash plate
    for _, x0, x1 in sides(.700, .772):
        m.join(span(x0, x1, .03, .885, BELOW, .362, GREY, .010))                                  # sills to step on
    for y in (-HY, HY):
        m.join(xcyl(-.165, .165, y, .266, .066, CAST, 20, .010))
    if d == 2:
        return m
    for s, x0, x1 in sides(.715, .760):
        m.join(span(x0, x1, .36, .87, .362, .366, RUBBER, 0))
        m.join(heads([(s*.772, y, .331) for y in (.09, .30, .58, .84)], "+x" if s > 0 else "-x"))
    for y in (-1.62, -.06, .90, 1.44):
        m.join(span(-.192, .192, y-.022, y+.022, BELOW+.004, .338, DARK))
    for y in (-HY, HY):
        long = .44 if y < 0 else .225                                                            # the front bars end before the floor
        for x in np.linspace(-.12, .12, 4 if d == 0 else 2):
            m.join(xcyl(x-.009, x+.009, y, .266, .074, CAST, 20, 0))
        for s in (-1, 1):
            m.join(xcyl(s*.160, s*.191, y, .268, .052, STEEL, 14))
            for yy in (y-.142, y+.142):                                                          # hinge plates on the rails
                m.join(span(*sorted((s*.225, s*.290)), yy-.010, yy+.010, .212, .340, DARK, .005))
            if fine():                                                                           # torsion bar and rotary damper
                m.join(ycyl(y-long, y-.152, s*.256, .237, .012, BLACK, 10))
                m.join(span(*sorted((s*.228, s*.278)), y-long-.010, y-long+.024, .222, .312, DARK, .006))
                m.join(ycyl(y+.152, y+.235, s*.262, .262, .036, STEEL, 16))
                m.join(heads([(s*.262, y+.235, .262)], "+y", .012))
    # gear box between motor and rail, tow eyes under the nose
    for s in (-1, 1):
        m.join(span(*sorted((s*.235, s*.275)), 1.35, 1.49, .225, .275, DARK, .006))
        m.join(B.eye((s*.255, 1.485, .238), "z", .020, pal("#7E2A20", .5)))
    if fine():
        # the orange power cables in the tunnel between the rails, clipped to a cross bar
        for x, z, w in ((-.10, .326, .015), (-.055, .326, .015), (.06, .323, .010)):
            m.join(cable([(x, .06, z), (x, -.10, z+.020), (x+.01, -.45, z+.024), (x, -.85, z+.022), (x*.8, -1.05, z), (x*.7, -1.15, .310)], w, ORANGE if w > .012 else BLACK, 8, 2))
            m.join(tube([(x, .86, z), (x, .98, z-.002), (x, 1.06, z-.022), (x, 1.15, .29)], w*.9, ORANGE if w > .012 else BLACK, 7, .03))
        for y in (-.30, -.70):
            m.join(span(-.19, .19, y-.012, y+.012, .318, .330, CAST, .003))
    # rails up to the deck's frame
    for s in (-1, 1):
        for y in (-.32, -.87, -1.53):
            m.join(span(*sorted((s*.194, s*.231)), y-.030, y+.030, .340, .575, DARK, .006))
            m.join(rod((s*.215, y, .36), (s*.48, y, .58), .016, DARK, 8))
    return m


def deck():
    m = Mesh()
    d = detail()
    m.join(span(-WIDE, WIDE, BACK, -.018, DECK-.014, DECK, PLATE, 0))
    for s, x0, x1 in sides(.792, .8035):
        m.join(span(x0, x1, BACK, -.018, .598, DECK-.0005, GREY, .003))                          # edge
    m.join(span(-.795, .795, -1.700, -1.655, .492, .637, GREY, .008))                            # tail beam
    m.join(span(-.795, .795, -.060, .030, .560, .640, DARK, .006))                               # the hoop stands on this one
    m.join(span(-.80, .80, -1.7185, -1.684, DECK-.002, .706, YELLOW, .006))                      # stops
    m.join(span(-.72, .72, -.054, -.028, DECK-.002, .715, YELLOW, .006))
    if d == 2:
        return m
    for y in (-.87, -1.53):
        m.join(span(-.79, .79, y-.018, y+.018, .565, .637, DARK, .005))
    for y in (-.32, -1.04, -1.36):
        m.join(span(-.52, .52, y-.018, y+.018, .590, .637, DARK, .004))
    for _, x0, x1 in sides(.480, .520):
        m.join(span(x0, x1, -1.66, -.05, .560, .637, DARK, .005))
    for s in (-1, 1):
        # rubber flap behind the wheel, hung from the cross beam
        m.join(span(*sorted((s*.575, s*.775)), -1.560, -1.552, .27, .60, RUBBER, 0))
        m.join(span(*sorted((s*.575, s*.775)), -1.564, -1.548, .575, .60, CAST, .002))
        # lashing rings folded flat against the edge
        for y in (-.10, -.468, -.87, -1.272, -1.64) if d == 0 else ():
            m.join(span(*sorted((s*.8030, s*.8055)), y-.030, y+.030, .618, .642, CAST, 0))
            m.join(tube([(s*.8058, y-.022, .632), (s*.8058, y-.026, .590), (s*.8058, y+.026, .590), (s*.8058, y+.022, .632)], .0038, STEEL, 6))
            if fine():
                m.join(heads([(s*.8048, y-.022, .637), (s*.8048, y+.022, .637)], "+x" if s > 0 else "-x", .005, .003))
    # stops: bolts, and the warning stripes at the tail
    f = stripes(1.58, .046, .11, INK, .0012).turned("x", 90) if d < 2 else Mesh()
    m.join(f.at(0, -1.7185, .679))
    m.join(heads([(x, -1.700, .706) for x in np.linspace(-.72, .72, 7)], "+z"))
    # tail: lamps in cages, lettering, hitch, strap winches under the beam
    for s, x0, x1 in sides(.520, .740):
        m.join(span(x0, x1, -1.704, -1.698, .515, .615, DARK, .003))
        for z in (.535, .565, .595) if d == 0 else (.565,):
            m.join(rod((x0+.012, -1.7145, z), (x1-.012, -1.7145, z), .0036, STEEL, 6))
        for x in (x0+.012, (x0+x1)/2, x1-.012) if d == 0 else ():
            m.join(tube([(x, -1.702, .522), (x, -1.7145, .530), (x, -1.7145, .600), (x, -1.702, .608)], .0036, STEEL, 6))
    m.join(label("HARROW", .070, INK, (0, -1.7012, .580), "-y"))
    m.join(label("4 CRATES  800 MM", .022, INK, (0, -1.7012, .519), "-y"))
    m.join(heads([(s*x, -1.700, z) for s in (-1, 1) for x in (.44, .765) for z in (.515, .615)], "-y"))
    for s in (-1, 1):
        m.join(span(*sorted((s*.030, s*.050)), -1.700, -1.60, .385, .500, RED, .006))            # hitch
    m.join(span(-.075, .075, -1.668, -1.60, .400, .495, DARK, .006))
    for s, x0, x1 in sides(.190, .235):
        m.join(span(x0, x1, -1.668, -1.60, .335, .495, DARK, .006))
    m.join(span(-.235, .235, -1.655, -1.61, .400, .450, DARK, .006))
    m.join(P.cyl(.014, .127, STEEL, 12).at(0, -1.683, .366))
    if fine():
        m.join(tube([(-.022, -1.683, .376), (.022, -1.683, .376), (.026, -1.683, .360), (-.004, -1.683, .352)], .003, STEEL, 6))    # its split pin
        m.join(heads([(.050, y, z) for y in (-1.68, -1.63) for z in (.41, .47)], "+x", .008))
    for x in (-.36, .36):
        m.join(winch().at(x, -1.655, .455))
    return m


def winch():
    """Ratchet drum with a rolled strap, hanging from a beam above it. Axle along X."""
    m = Mesh()
    if not fine():
        return xcyl(-.040, .040, 0, 0, .030, WEB, 8)
    for s in (-1, 1):
        m.join(span(*sorted((s*.034, s*.040)), -.026, .026, -.034, .045, CAST, 0))
    m.join(xcyl(-.031, .031, 0, 0, .026, WEB, 12, 0))
    m.join(xcyl(-.056, .056, 0, 0, .008, STEEL, 6, 0))
    if fine():
        m.join(xcyl(.040, .048, 0, 0, .022, STEEL, 7, 0))
    return m


def lockers():
    """Under the deck: two battery boxes on the left, the tool locker on the right."""
    m = Mesh()
    d = detail()
    z0, z1, y0, y1 = BELOW, .562, -.842, -.078
    for s, x0, x1 in sides(.285, .778):
        m.join(span(x0, x1, y0, y1, z0, z1, YELLOW, .012))
        if d == 2:
            continue
        o, f = s*.778, "+x" if s > 0 else "-x"
        m.join(span(*sorted((s*.285, s*.770)), y0+.02, y1-.02, z1, .598, DARK, 0))                # hangers to the deck
        for y in (y0+.016, (y0+y1)/2 if s < 0 else None, y1-.016):                                # outside ribs
            if y is not None:
                m.join(span(*sorted((o-s*.01, o+s*.018)), y-.014, y+.014, z0+.004, z1-.004 if s > 0 or y in (y0+.016, y1-.016) else .455, YELLOW, .006))
        for z in (z0+.014, .462):
            m.join(span(*sorted((o-s*.01, o+s*.012)), y0+.03, y1-.03, z-.008, z+.008, YELLOW, .003))
        m.join(label("HARROW", .060, INK, (o+s*.0012, (y0+y1)/2, .515), f))
        doors = ((y0+.045, (y0+y1)/2-.022), ((y0+y1)/2+.022, y1-.045)) if s < 0 else ((y0+.045, y1-.045),)
        for a, b in doors:
            m.join(span(*sorted((o, o+s*.007)), a, b, z0+.022, .446, GREY if s < 0 else YELLOW, .003))
            if fine():
                m.join(heads([(o+s*.007, y, z) for y in (a+.014, b-.014) for z in (z0+.036, .432)], f, .007, .005))
                for y in (a+(b-a)*.25, a+(b-a)*.75):
                    m.join(xcyl(o+s*.004, o+s*.014, y, .446, .007, STEEL, 8, 0))
        if s < 0:
            a, b = doors[0]
            for k in range(6):                                                                    # louvres
                z = .350+.014*k
                m.join(span(o-.0105, o-.006, a+.04, b-.04, z, z+.006, SOOT, 0))
            a, b = doors[1]
            c = (a+b)/2
            m.join(span(o-.016, o-.006, c-.075, c+.075, .353, .432, DARK, .004))                    # charging socket
            m.join(xcyl(o-.020, o-.014, c-.030, .382, .026, CAST, 18)).join(xcyl(o-.0205, o-.0195, c-.030, .382, .018, SOOT, 18))
            m.join(xcyl(o-.020, o-.014, c+.042, .398, .009, pal("#3E6B3A", .4), 10)).join(xcyl(o-.020, o-.014, c+.042, .368, .009, pal("#7E2A20", .4), 10))
            m.join(label("CHARGE", .012, INK, (o-.0082, c, .3415), "-x"))
        else:
            for y in (-.64, -.28):                                                                # over-centre catches
                m.join(span(o+.006, o+.016, y-.016, y+.016, .335, .395, STEEL, .003)).join(span(o+.006, o+.012, y-.024, y+.024, .322, .338, CAST, 0))
            m.join(grip(.16, .007, .012, STEEL).turned("x", 90).turned("z", 90).at(o+.006, -.46, .375))
            m.join(label("TOOLS", .020, INK, (o+.0082, -.46, .412), "+x"))
    # brake reservoir and its pipes in the open middle
    if d == 0:
        m.join(ycyl(-.62, -.30, .10, .470, .060, PGREY, 18, .012))
        for y in (-.54, -.38):
            m.join(P.lathe([(.060, -.010), (.064, -.010), (.064, .010), (.060, .010)], CAST, 18).turned("x", 90).at(.10, y, .470))
            m.join(span(.09, .11, y-.010, y+.010, .525, .595, CAST, 0))
        m.join(tube([(.10, -.62, .47), (.10, -.70, .47), (.16, -.80, .50), (.16, -1.50, .50)], .006, STEEL, 6, .03))
        m.join(span(-.16, -.02, -.60, -.36, .44, .59, CAST, .008))
        for x in (-.13, -.09, -.05):
            m.join(cable([(x, -.60, .50), (x, -.72, .47), (x, -1.00, .40), (x*.8, -1.13, .325)], .008, ORANGE if x != -.05 else BLACK, 6, 2))
    return m


def power():
    """The box behind the seat: inverter, coolers and main switch. The suit's pack rests in front of it."""
    m = Mesh()
    d = detail()
    y0, y1, z1 = .045, .320, .930
    m.join(span(-.735, .735, y0, y1, .350, z1, GREY, .016))
    m.join(span(-.745, .745, y0-.008, y1+.008, .895, .925, YELLOW, .006))                         # lid's rim
    if d == 2:
        return m
    for s in (-1, 1):
        f, o = "+x" if s > 0 else "-x", s*.735
        m.join(span(*sorted((o, o+s*.006)), y0+.03, y1-.03, .60, .86, YELLOW, .003))
        m.join(label("OX", .105, INK, (o+s*.0072, (y0+y1)/2, .735), f))
        m.join(heads([(o+s*.006, y, z) for y in (y0+.045, y1-.045) for z in (.615, .845)], f, .008))
        for k in range(4):
            m.join(span(*sorted((o-s*.004, o+s*.012)), y0+.03+.06*k, y0+.052+.06*k, .385, .570, GREY, .004))
    # top: two cooler grilles and lifting handles
    for x in (-.42, .42):
        m.join(span(x-.17, x+.17, y0+.045, y1-.04, z1-.004, z1+.006, DARK, .003))
        for k in range(9 if d == 0 else 4):
            xx = x-.145+(.29/(8 if d == 0 else 3))*k
            m.join(span(xx-.006, xx+.006, y0+.06, y1-.055, z1+.004, z1+.013, CAST, 0))
    m.join(P.box(.30, .17, .006, YELLOW, .002, (0, (y0+y1)/2, z1+.002)))
    m.join(grip(.16, .008, .035, STEEL).at(0, (y0+y1)/2, z1+.004))
    # front: switch, cable glands, extinguisher
    m.join(span(.30, .50, y1, y1+.030, .66, .86, CAST, .008))
    m.join(ycyl(y1+.030, y1+.042, .40, .775, .040, PYEL, 18))
    m.join(box(.022, .020, .070, pal("#7E2A20", .5), (.40, y1+.050, .775)))
    m.join(label("MAIN", .018, WHITE, (.40, y1+.0312, .690), "+y"))
    m.join(span(-.66, -.30, y1, y1+.010, .62, .86, GREY, .004))
    for k in range(5):
        m.join(span(-.62, -.34, y1+.008, y1+.016, .655+.038*k, .669+.038*k, DARK, 0))
    if d == 0:
        m.join(heads([(x, y1+.010, z) for x in (-.645, -.315) for z in (.635, .845)], "+y", .008))
        for k, x in enumerate((.34, .40, .46)):
            m.join(P.cyl(.014, .03, STEEL, 6).at(x, y1+.018, .634))
            m.join(cable([(x, y1+.018, .64), (x+.005, y1+.024, .56), (x+.03, y1+.022, .46), (x+.03, y1+.018, .36)], .009, (ORANGE, ORANGE, BLACK)[k], 7))
        for z in (.53, .42):
            m.join(span(.34, .52, y1, y1+.036, z-.006, z+.006, CAST, 0))
    x, y = .625, y1+.056
    m.join(P.lathe([(0, .372), (.040, .374), (.046, .386), (.046, .640), (.034, .668), (.016, .680), (.016, .700), (0, .700)], pal("#8E2A20", .4), 16).at(x, y, 0))
    m.join(span(x-.012, x+.012, y-.04, y+.03, .700, .716, BLACK, .003))
    for z in (.44, .60):
        m.join(P.lathe([(.046, -.010), (.049, -.010), (.049, .010), (.046, .010)], CAST, 16).at(x, y, z)).join(span(x-.02, x+.02, y1, y-.04, z-.010, z+.010, CAST, 0))
    return m


def nose():
    m = Mesh()
    d = detail()
    Y = 1.500
    m.join(span(-.420, .420, 1.398, Y, .285, .662, YELLOW, .012))
    m.join(prism([(1.392, .655), (Y, .655), (Y, .905), (1.450, .985), (1.392, .995)], -.600, .600, YELLOW))
    m.join(span(-.420, .420, Y-.006, Y+.014, .290, .405, GREY, .006))                            # bumper plate
    for _, x0, x1 in sides(WELL, WELL+.012):
        m.join(span(x0, x1, .885, 1.40, .353, .665, YELLOW, .003))                               # walls of the footwell
    if d == 2:
        return m
    m.join(stripes(.82, .092, .15, INK, .0012).turned("x", 90).turned("z", 180).at(0, Y+.014, .3475))
    m.join(heads([(x, Y+.014, z) for x in (-.395, 0, .395) for z in (.303, .392)], "+y", .010))
    # ribs on the upper plate, lettering between them
    for x in (-.580, -.500, -.420, .420, .500, .580):
        m.join(prism([(Y-.004, .675), (Y+.014, .685), (Y+.014, .895), (Y-.004, .903)], x-.016, x+.016, YELLOW))
    m.join(span(-.585, .585, Y-.004, Y+.010, .660, .678, YELLOW, .004))
    m.join(label("HARROW", .088, INK, (0, Y+.0012, .800), "+y"))
    m.join(heads([(x, Y, .882) for x in np.linspace(-.35, .35, 5)]+[(x, Y, .712) for x in np.linspace(-.35, .35, 5)], "+y"))
    m.join(heads([(x, Y+.014, z) for x in (-.580, -.500, -.420, .420, .500, .580) for z in (.72, .86)], "+y", .007))
    # cooler grille, lamps in cages
    m.join(span(-.170, .170, Y-.002, Y+.006, .430, .640, DARK, .004))
    for k in range(9 if d == 0 else 4):
        x = -.144+(.288/(8 if d == 0 else 3))*k
        m.join(span(x-.007, x+.007, Y+.004, Y+.013, .442, .628, GREY if d == 0 else DARK, 0))
    for s in (-1, 1):
        x = s*.295
        m.join(span(x-.088, x+.088, Y-.002, Y+.005, .440, .630, GREY, .004))
        m.join(ycyl(Y, Y+.009, x, .535, .070, DARK, 22))
        for k in (-.030, 0, .030) if d == 0 else ():
            m.join(tube([(x-.078, Y+.004, .535+k), (x-.072, Y+.020, .535+k), (x+.072, Y+.020, .535+k), (x+.078, Y+.004, .535+k)], .0038, STEEL, 6))
        for k in (-.040, .040) if d == 0 else ():
            m.join(tube([(x+k, Y+.004, .457), (x+k, Y+.020, .463), (x+k, Y+.020, .607), (x+k, Y+.004, .613)], .0038, STEEL, 6))
        m.join(heads([(x+a*.076, Y+.005, .535+b*.083) for a in (-1, 1) for b in (-1, 1)], "+y", .006, .004))
    return m


GUARD = [(-.312, .400), (-.312, .470), (-.172, .637), (.172, .637), (.312, .470), (.312, .400)]    # under the front wheel's cover


def guards():
    m = Mesh()
    d = detail()
    t = .011
    out = [(-.312-t, .400), (-.312-t, .470+t*.35), (-.172-t*.45, .637+t), (.172+t*.45, .637+t), (.312+t, .470+t*.35), (.312+t, .400)]
    for s, x0, x1 in sides(WELL+.010, .800):
        for i, (a, b, c, e) in enumerate(zip(GUARD, GUARD[1:], out, out[1:])):
            mat = STEP if i == 2 else YELLOW
            m.join(prism([(HY+q[0], q[1]) for q in (a, b, e, c)], x0, x1, mat))
            if d < 2:                                                                            # rolled edge
                e0, e1 = sorted((s*.794, s*.806))
                grow = lambda q, k: (HY+q[0]+math.copysign(k*.4, q[0]), q[1]+k)
                m.join(prism([grow(a, -.000), grow(b, -.000), grow(e, .004), grow(c, .004)], e0, e1, RUBBER))
        if d == 2:
            continue
        # a pressed rib across each slope, bolts, marker lamp on the front corner
        m.join(heads([(s*x, HY+y, .648) for x in (.42, .76) for y in (-.155, .155)], "+z"))
        m.join(span(*sorted((s*.700, s*.770)), HY+.3215, FRONT, .425, .462, pal("#B5651F", .3), .002))
        for y in (-.24, .24):
            zz = .637+t-(abs(y)-.172)*1.193
            m.join(rod((s*.42, HY+y, zz+.004), (s*.76, HY+y, zz+.004), .010, PYEL, 8))
    return m


def dash():
    m = Mesh()
    d = detail()
    m.join(span(-.590, .590, 1.345, 1.400, .760, .985, DARK, .010))
    m.join(span(-.610, .610, 1.330, 1.475, .980, 1.012, BLACK, .012))                             # padded top
    c, up, n = screen_frame()
    m.join(box(.27, .05, .165, DARK, (0, 0, 0)).moved(np.array(
        [[1, 0, 0, c[0]-n[0]*.027], [0, -n[1], up[1], c[1]-n[1]*.027], [0, -n[2], up[2], c[2]-n[2]*.027], [0, 0, 0, 1]])))
    if d == 2:
        return m
    m.join(rod((0, 1.40, 1.00), (0, c[1]+.035, c[2]-.05), .028, DARK, 10))
    # visor over the screen and a guard on each side of it
    for s in (-1, 1):
        m.join(rod((s*.150, 1.385, 1.005), (s*.150, 1.395, 1.215), .008, PYEL, 8))
    m.join(rod((-.150, 1.395, 1.215), (.150, 1.395, 1.215), .008, PYEL, 8))
    m.join(span(-.145, .145, 1.318, 1.398, 1.221, 1.227, BLACK, .002))
    # toe board, pedals
    m.join(prism([(1.28, FLOOR-.002), (1.399, FLOOR-.002), (1.399, .520)], -WELL+.002, WELL-.002, GREY))
    m.join(span(-.32, .32, .93, 1.27, FLOOR, FLOOR+.005, RUBBER, 0))
    for k in range(7 if d == 0 else 0):
        m.join(span(-.30, .30, .955+.048*k, .967+.048*k, FLOOR+.005, FLOOR+.009, BLACK, 0))
    for x, w in ((-.105, .11), (.115, .07)):
        m.join(box(w, .018, .13, BLACK, (0, 0, 0)).turned("x", -35).at(x, 1.318, .47))
        m.join(rod((x, 1.325, .465), (x, 1.400, .52), .012, STEEL, 8))
        if fine():
            for k in (-.04, -.013, .014, .041):
                m.join(box(w*.9, .006, .008, STEEL, (0, -.012, k), 0).turned("x", -35).at(x, 1.318, .47))
    # inside of the nose over the feet: one cable tray
    m.join(span(-.36, .36, 1.385, 1.400, .52, .76, YELLOW, .003))
    m.join(span(-.33, .33, 1.368, 1.387, .665, .705, CAST, .004))
    if fine():
        for k, z in enumerate((.64, .62, .60)):
            m.join(cable([(-.35, 1.375, z), (-.12, 1.372, z-.012), (.12, 1.374, z-.006), (.35, 1.376, z)], .007, (ORANGE, BLACK, BLACK)[k], 6, 2))
    # steering column
    nw, a = wheel_normal(), np.array(WHEEL_C)
    m.join(rod(a-nw*.035, a-nw*.33, .022, DARK, 10)).join(rod(a-nw*.20, a-nw*.33, .038, BLACK, 12))
    # panel: switches and stop button right, gauge and plate left
    Y = 1.345
    m.join(span(.19, .55, Y-.010, Y+.002, .800, .965, CAST, .004))
    for i, x in enumerate((.225, .270, .315)):
        m.join(rod((x, Y-.010, .925), (x, Y-.036, .940 if i != 1 else .910), .006, STEEL, 6))
        m.join(span(x-.013, x+.013, Y-.0115, Y-.009, .885, .897, WHITE, 0))
    for i, x in enumerate((.225, .270, .315)):
        m.join(ycyl(Y-.018, Y-.008, x, .838, .011, (pal("#3E6B3A", .4), pal("#B5561F", .4), DARK)[i], 12))
    m.join(ycyl(Y-.020, Y-.008, .455, .885, .046, PYEL, 20)).join(ycyl(Y-.042, Y-.019, .455, .885, .029, pal("#8E2A20", .45), 20))
    m.join(label("STOP", .018, WHITE, (.455, Y-.0112, .820), "-y"))
    m.join(span(-.55, -.19, Y-.010, Y+.002, .800, .965, CAST, .004))
    for x in (-.475, -.375):                                                                     # two round gauges
        m.join(ycyl(Y-.022, Y-.008, x, .895, .042, STEEL, 20)).join(ycyl(Y-.0232, Y-.0215, x, .895, .036, WHITE, 20))
        if fine():
            m.join(box(.004, .001, .030, pal("#8E2A20", .45), (0, 0, .012), 0).turned("y", 50 if x < -.4 else -30).at(x, Y-.0238, .895))
            m.join(ycyl(Y-.0255, Y-.023, x, .895, .005, INK, 8))
            for k in range(7):
                q = math.radians(-120+40*k)
                m.join(box(.0025, .001, .007, INK, (0, 0, .030), 0).turned("y", -120+40*k).at(x, Y-.0236, .895))
    m.join(span(-.305, -.205, Y-.0125, Y-.009, .850, .945, STEEL, 0))
    if fine():
        m.join(label("HARROW", .010, INK, (-.255, Y-.0130, .922), "-y")).join(label("OX", .018, INK, (-.255, Y-.0130, .893), "-y"))
        m.join(label("4 X 800 MM", .007, INK, (-.255, Y-.0130, .866), "-y"))
        m.join(heads([(x, Y-.010, z) for x in (-.54, -.20, .20, .54) for z in (.81, .955)], "-y", .006, .004))
    # hand brake beside the seat
    m.join(span(.285, .335, .62, .78, FLOOR, .41, CAST, .006))
    m.join(rod((.31, .68, .40), (.31, .80, .655), .010, STEEL, 8)).join(rod((.31, .77, .591), (.31, .815, .687), .016, BLACK, 10))
    return m


def seat():
    m = Mesh()
    d = detail()
    y = SEAT_Y
    if d == 2:
        m.join(box(.42, .36, .09, VINYL, (0, y+.03, HIP-.045))).join(box(.40, .09, .20, VINYL, (0, y-.25, .90)))
        return m.join(box(.30, .30, .34, BLACK, (0, y, .52)))
    m.join(span(-.19, .19, y-.19, y+.19, FLOOR, .395, PYEL, .008))
    for k in range(6) if d == 0 else ():                                                         # rubber bellows over the spring
        w = .165 if k % 2 else .145
        m.join(span(-w, w, y-w, y+w, .395+.045*k, .440+.045*k, BLACK, .012))
    if d:
        m.join(span(-.160, .160, y-.160, y+.160, .395, .665, BLACK))
    m.join(span(-.20, .20, y-.18, y+.20, .664, .688, PYEL, .006))
    m.join(pad(.40, .38, .090, VINYL, .032, .0, .006).at(0, y+.03, HIP-.044))
    for k in (-1, 1):
        m.join(pad(.075, .36, .095, VINYL, .032).turned("y", -14*k).at(k*.215, y+.02, HIP-.022))
    # low back with an open hoop over it, so that a suit's pack has its room
    c, s = math.cos(.12), math.sin(.12)
    back = T(0, y-.215, .790) @ np.array([[1, 0, 0, 0], [0, c, -s, 0], [0, s, c, 0], [0, 0, 0, 1]])
    m.join(box(.43, .022, .20, PYEL, (0, -.048, .090), .008), back)
    m.join(pad(.34, .075, .18, VINYL, .03).at(0, 0, .095), back)
    for k in (-1, 1):
        m.join(pad(.07, .10, .18, VINYL, .03).turned("z", 16*k).at(k*.19, .012, .095), back)
    m.join(tube([(-.180, y-.165, .676), (-.225, y-.315, .880), (-.225, y-.360, 1.230), (.225, y-.360, 1.230), (.225, y-.315, .880), (.180, y-.165, .676)], .016, PYEL, 8, .07))
    m.join(rod((-.222, y-.335, .975), (.222, y-.335, .975), .012, PYEL, 8))
    m.join(pad(.30, .035, .085, VINYL, .015).at(0, y-.352, 1.200))
    # lap belt
    m.join(box(.19, .045, .010, WEB, (-.09, y-.03, HIP+.004), 0)).join(box(.06, .055, .020, STEEL, (.02, y-.03, HIP+.006), .004))
    for k in (-1, 1):
        m.join(box(.008, .045, .13, WEB, (k*.262, y-.10, .740), 0)).join(box(.018, .055, .03, STEEL, (k*.258, y-.10, .678), .003))
    return m


def frame():
    """The roll frame: the hoop behind the driver is also the load's headboard."""
    m = Mesh()
    d = detail()
    n = 8 if d == 0 else 6
    X, x1, x0 = .742, .545, .565
    for s in (-1, 1):
        line = [(s*x0, 1.435, .960), (s*x0, 1.415, 1.06), (s*x1, CAB_Y, ROOF), (s*.700, POST_Y, ROOF), (s*X, POST_Y, 1.45), (s*X, POST_Y, .638)]
        if d == 2:
            m.join(rod(line[0], line[2], TUBE, PYEL)).join(rod(line[2], line[3], TUBE, PYEL)).join(rod(line[3], line[5], TUBE, PYEL))
            continue
        m.join(tube(line, TUBE, YELLOW, n, .10))
        m.join(span(s*X-.045, s*X+.045, -.022, .040, .636, .648, CAST, .003))                     # feet
        m.join(P.box(.085, .065, .010, CAST, .003).turned("x", 10).at(s*x0, 1.437, .994))
        m.join(heads([(s*X-.034, .031, .648), (s*X+.034, .031, .648), (s*x0-.032, 1.415, 1.003), (s*x0+.032, 1.415, 1.003)], "+z", .008))
        m.join(rod((s*X, POST_Y, .98), (s*X, POST_Y, 1.34), TUBE+.005, RUBBER, n))                # where a hand takes hold to climb in
        a, b = np.array(line[1]), np.array(line[2])
        m.join(rod(a+(b-a)*.14, a+(b-a)*.44, TUBE+.005, RUBBER, n))
    for y, x in ((CAB_Y, x1), (POST_Y, .700)):
        m.join(rod((-x, y, ROOF), (x, y, ROOF), TUBE, YELLOW if d < 2 else PYEL, n))
    # roof against falling loads: ribbed plate between the side tubes
    z = 1.8155
    m.join(span(-.500, .500, .085, 1.030, z, z+.006, YELLOW, 0))
    if d == 2:
        for _, x0, x1 in sides(.44, .60):
            m.join(span(x0, x1, -.034, .026, 1.736, ROOF, DARK))
        m.join(span(-.40, .40, CAB_Y-.03, CAB_Y+.035, 1.738, ROOF, DARK))
        return m.join(span(-.72, .72, -.010, .006, .640, 1.04, YELLOW, 0))
    for y in (.110, .210, .310, .800, .900, 1.000):
        m.join(prism([(y-.022, z+.005), (y+.022, z+.005), (y+.012, z+.022), (y-.012, z+.022)], -.490, .490, YELLOW))
    m.join(label("OX", .230, INK, (0, .555, z+.0075), "+z"))
    for s in (-1, 1):                                                                            # brackets to the side tubes
        for y in (.16, .56, .95):
            xx = x1+(CAB_Y-y)/CAB_Y*(.700-x1)
            m.join(span(*sorted((s*.485, s*xx)), y-.022, y+.022, z+.001, z+.009, CAST, 0))
            m.join(heads([(s*.47, y, z+.006)], "+z", .008))
    for x in (-.24, .24):                                                                        # and bars to both hoops
        m.join(span(x-.015, x+.015, .0, .10, z+.001, z+.008, CAST, 0)).join(span(x-.015, x+.015, 1.02, CAB_Y, z+.001, z+.008, CAST, 0))
    # headboard: ribbed plate low, bars above
    m.join(span(-.722, .722, -.008, .002, .645, 1.040, YELLOW, 0))
    m.join(rod((-X, POST_Y, 1.050), (X, POST_Y, 1.050), .016, YELLOW, n)).join(rod((-X, POST_Y, 1.450), (X, POST_Y, 1.450), .016, YELLOW, n))
    for x in np.linspace(-.60, .60, 7):
        m.join(span(x-.018, x+.018, -.024, -.006, .735, 1.025, YELLOW, .006))
    k = 15 if d == 0 else 7
    for x in np.linspace(-.655, .655, k):
        m.join(rod((x, POST_Y, 1.05), (x, POST_Y, 1.45), .0075, PYEL, 6))
    # the load's straps: rolled on winches over the box, their ends hooked on the upper bar
    for x in (-.515, -.175, .175, .515):
        m.join(winch().turned("x", 180).at(x, .030, 1.005))
        m.join(span(x-.024, x+.024, .0175, .0195, 1.010, 1.440, WEB, 0))
        m.join(tube([(x, .018, 1.435), (x, .024, 1.462), (x, .004, 1.474), (x, -.019, 1.462), (x, -.020, 1.442)], .005, STEEL, 6))
    # lamp bar under the front of the roof, and two lamps over the deck
    m.join(span(-.400, .400, CAB_Y-.035, CAB_Y+.035, 1.738, 1.796, DARK, .010))
    for x in (-.30, .30):
        m.join(span(x-.02, x+.02, CAB_Y-.014, CAB_Y+.014, 1.790, ROOF, DARK, .003))
    for x in np.linspace(-.40, .40, 5) if d == 0 else ():
        m.join(span(x-.007, x+.007, CAB_Y+.030, CAB_Y+.050, 1.738, 1.796, DARK, .002))
    for z in (1.755, 1.779) if d == 0 else ():
        m.join(rod((-.40, CAB_Y+.049, z), (.40, CAB_Y+.049, z), .003, STEEL, 6))
    for s in (-1, 1):
        m.join(span(*sorted((s*.44, s*.60)), -.034, .026, 1.736, 1.790, DARK, .008))
        m.join(span(*sorted((s*.505, s*.535)), -.012, .012, 1.785, ROOF, DARK, .003))
        # mirrors
        m.join(tube([(s*.560, 1.335, 1.245), (s*.66, 1.350, 1.275), (s*.735, 1.345, 1.275)], .008, DARK, 6, .03))
        m.join(span(*sorted((s*.690, s*.785)), 1.335, 1.357, 1.205, 1.355, DARK, .008))
        m.join(span(*sorted((s*.698, s*.777)), 1.3325, 1.3352, 1.213, 1.347, MIRROR, 0))
    # beacon, its cable down the post
    m.join(span(.590, .700, .016, .060, 1.515, 1.523, CAST, 0)).join(span(.695, .735, .010, .040, 1.500, 1.535, CAST, .002))
    m.join(P.cyl(.034, .018, DARK, 16, bevel=.003).at(.630, .040, 1.523))
    m.join(P.lathe([(.028, .018), (.029, .060), (.022, .078), (0, .084)], pal("#D07A1E", .2), 14).at(.630, .040, 1.523))
    if fine():
        m.join(tube([(.630, .045, 1.518), (.66, .050, 1.49), (.717, .030, 1.44), (.717, .030, .96), (.69, .05, .935)], .005, BLACK, 6, .04))
        m.join(tube([(-.38, CAB_Y-.02, 1.765), (-.515, CAB_Y-.01, 1.775), (-.530, 1.16, 1.63), (-.545, 1.33, 1.20), (-.545, 1.385, 1.02)], .006, BLACK, 6, .05))
    return m


# ---------------------------------------------------------------- separate parts
def wheel_normal():
    a = math.radians(TILT)
    return np.array((0, -math.sin(a), math.cos(a)))


def steering_wheel():
    m = B.steering_wheel()
    m.f = [(i, PYEL if mat == B.GREEN else mat, s, u) for i, mat, s, u in m.f]
    return m


def screen_frame():
    c, a = np.array((0, SEAT_Y+.605, HIP+.355)), math.radians(18)
    return c, np.array((0, math.sin(a), math.cos(a))), np.array((0, -math.cos(a), math.sin(a)))


def screen():
    c, up, _ = screen_frame()
    return Mesh().add([c+np.array((a*.11, 0, 0))+up*b*.06 for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))], [(0, 1, 2, 3)], "screen")


def lamp_head():
    m = Mesh()
    for s in (-1, 1):
        m.join(P.cyl(.058, .004, "light", (20, 12, 6)[detail()]).turned("x", -90).at(s*.295, 1.5085, .535))
    return m


def lamp_bar():
    m = Mesh()
    for x in (-.30, -.10, .10, .30):
        m.join(span(x-.085, x+.085, CAB_Y+.035, CAB_Y+.042, 1.745, 1.789, "light", 0))
    for s in (-1, 1):                                                                            # over the deck
        m.join(span(*sorted((s*.455, s*.585)), -.039, -.034, 1.745, 1.781, "light", 0))
    return m


def lamp_tail():
    m = Mesh()
    for _, x0, x1 in sides(.540, .720):
        m.join(span(x0, x1, -1.7095, -1.704, .530, .600, "lightred", 0))
    return m


# ---------------------------------------------------------------- assembly and export
def parts():
    """name, pivot in build axes, mesh relative to the pivot."""
    body = Mesh()
    for f in (chassis, deck, lockers, power, nose, guards, dash, seat, frame):
        body.join(f())
    out = [("body", (0, 0, 0), unwrap(body))]
    w = wheel()
    for name, (sx, sy) in CORNERS.items():
        out.append(("wheel_"+name, (sx*HX, sy*HY, R), w if sx > 0 else w.mirrored()))
    for name, (sx, sy) in CORNERS.items():
        p = (sx*ARM_X, sy*HY, R)
        out.append(("arm_"+name, p, arm(sx, sy).at(*np.negative(p))))
    out.append(("steering_wheel", WHEEL_C, steering_wheel()))
    for name, f in (("lamp_head", lamp_head), ("lamp_bar", lamp_bar), ("lamp_tail", lamp_tail), ("screen", screen)):
        mesh = f()
        lo, hi = mesh.bounds()
        c = tuple(np.round((lo+hi)/2, 4))
        out.append((name, c, mesh.at(*np.negative(c))))
    return out


def info():
    nw, c, right = wheel_normal(), np.array(WHEEL_C), np.array((1.0, 0, 0))
    up = np.cross(nw, right)
    def solid(x0, x1, y0, y1, z0, z1):
        return {"pos": g(((x0+x1)/2, (y0+y1)/2, (z0+z1)/2)), "half": [round((x1-x0)/2, 4), round((z1-z0)/2, 4), round((y1-y0)/2, 4)]}
    def lamp(name, x, y, z, way, kind):
        return {"name": name, "pos": g((x, y, z)), "dir": g(way), "kind": kind}
    down = np.array((0, 1, -.12))/math.hypot(1, .12)
    angle = lambda t: round(math.asin(t/(HX-ARM_X)), 4)
    return {
        "name": "Ox", "maker": "Harrow",
        "seats": [{"name": "seat_driver", "pos": g((0, SEAT_Y, HIP)), "faces": [0, 0, -1], "floor": FLOOR}],
        "wheels": [{"name": "wheel_"+k, "hub": g((sx*HX, sy*HY, R)), "radius": R, "width": W, "steers": sy > 0} for k, (sx, sy) in CORNERS.items()],
        "steering": {"pos": g(c), "axis": g(nw), "node": "steering_wheel", "local_axis": [0, 1, 0]},
        "hands": [g(c+WHEEL_R*(right*math.sin(math.radians(a))+up*math.cos(math.radians(a)))) for a in (-70, 70)],
        "lamps": [lamp("head_"+k, s*.295, 1.522, .535, (0, 1, 0), "head") for k, s in (("l", -1), ("r", 1))]
        + [lamp("bar", 0, CAB_Y+.050, 1.767, down, "bar")]
        + [lamp("tail_"+k, s*.630, -1.718, .565, (0, -1, 0), "tail") for k, s in (("l", -1), ("r", 1))],
        "crates": [{"pos": g((x, y, DECK)), "size": CRATE} for x, y in CRATES],
        "solids": [
            solid(-.775, .775, .03, .885, BELOW, .362),               # cab floor, sills and the battery under it
            solid(-.27, .27, .42, .96, .362, .80),                   # seat
            solid(-.745, .745, .03, .34, .362, .94),                 # box behind the seat
            solid(-.805, .805, .876, FRONT, .344, .66),              # footwell and front wheel covers
            solid(-.61, .61, 1.33, FRONT, .66, 1.01),                # nose and dash
            solid(-.60, -.52, 1.08, 1.45, 1.01, TOP),                # front posts
            solid(.52, .60, 1.08, 1.45, 1.01, TOP),
            solid(-.77, .77, -.04, .05, .64, TOP),                   # headboard
            solid(-.72, .72, .05, 1.13, 1.78, TOP),                  # roof
            solid(-.806, .806, BACK, -.018, .56, DECK),              # deck
            solid(-.80, .80, BACK, -1.682, .49, .706),               # tail and its stop
            solid(-.80, .80, -.85, -.07, BELOW, .56),                  # lockers under it
        ],
        "steer_max_deg": STEER,
        "suspension": {"up": UP, "down": DOWN,
                       "arms": [{"name": "arm_"+k, "pivot": g((sx*ARM_X, sy*HY, R)), "wheel": "wheel_"+k,
                                 "turn_up": sx*angle(UP), "turn_down": -sx*angle(DOWN)} for k, (sx, sy) in CORNERS.items()]},
    }


def export(out):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    half = math.radians(TILT)/2
    lo, hi = np.full(3, 1e9), np.full(3, -1e9)
    for lod in (0, 1, 2):
        set_lod(lod)
        set_round(.65)
        ship = Ship("ox", "Harrow", length=FRONT-BACK, ground=0)
        ship.atlas = picture()["atlas"]
        made = []
        for name, pivot, mesh in parts():
            p = ship.part(name, pivot)
            p.join(mesh)
            made.append(p)
            if lod == 0:
                a, b = (mesh.turned("x", TILT) if name == "steering_wheel" else mesh).bounds()
                lo, hi = np.minimum(lo, a+pivot), np.maximum(hi, b+pivot)
        bpy.ops.wm.read_factory_settings(use_empty=True)
        tmp = tempfile.mkdtemp()
        path = out / f"ox_lod{lod}.glb"
        ship._write(bpy, made, str(path), tmp, False, lod)
        B.patch(path, {"steering_wheel": [round(math.sin(half), 6), 0, 0, round(math.cos(half), 6)]})
        shutil.rmtree(tmp, ignore_errors=True)
        print(f"lod{lod}: {sum(p.tris() for p in made)} triangles, {path.stat().st_size//1024} kB", {p.name: p.tris() for p in made})
    set_lod(0)
    data = info()
    a, b = g(lo), g(hi)
    data["bounds"] = {"min": [min(x, y) for x, y in zip(a, b)], "max": [max(x, y) for x, y in zip(a, b)]}
    rows = []
    for k, v in data.items():
        if isinstance(v, list) and v and isinstance(v[0], dict):
            rows.append(f' {json.dumps(k)}: [\n  '+",\n  ".join(json.dumps(i) for i in v)+"\n ]")
        else:
            rows.append(f" {json.dumps(k)}: {json.dumps(v)}")
    (out / "ox.json").write_text("{\n"+",\n".join(rows)+"\n}\n")
    print("bounds", data["bounds"])


if __name__ == "__main__":
    i = sys.argv.index("--out")+1 if "--out" in sys.argv else 0
    export(sys.argv[i] if i else B.ROOT / "client/assets/vehicles/ox")
