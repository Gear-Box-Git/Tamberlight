"""Furniture for the Meridian's passengers: seats by the row, railings, the bar, the crane in the hold and the thrust chamber."""
import math
import numpy as np
from shipkit import prims, Mesh, T, chain, detail, fine, fittings as F, parts as K, rot
from shipkit.mats import BLACK, COPPER, DARK, STEEL, pal
from arc_44 import fitout as R, volt as V
from arc_44.fitout import P

PAD, PIPE = pal("#33312F", .95), pal(V.RED, .8)


def bench_seat(crew=False):
    """A ferry seat on a floor rail, facing +Y: one moulded shell, soft pads, a red head pad. Kept cheap, there are 162.
    crew: a smoother one on a column of its own, for a desk."""
    path = np.array([(.24, .43), (.19, .452), (.02, .425), (-.14, .41), (-.215, .47), (-.27, .66), (-.33, .98), (-.375, 1.27)])
    wing = np.array([.01, .03, .05, .06, .075, .07, .07, .03])
    d = np.gradient(path, axis=0)
    d /= np.linalg.norm(d, axis=1)[:, None]
    nrm = np.stack([d[:, 1], -d[:, 0]], 1)
    row = lambda i, v, off: (.265*v, *(path[i]+nrm[i]*(wing[i]*abs(v)**3+off)))
    vs = np.linspace(-1, 1, 9) if crew else (-1, -.6, .6, 1)
    m, n, k = Mesh(), len(vs), len(path)
    grid = lambda a, c: [(i*c+j, i*c+j+1, (i+1)*c+j+1, (i+1)*c+j) for i in range(a-1) for j in range(c-1)]
    m.add([row(i, v, 0) for i in range(k) for v in vs], [q for j, q in enumerate(grid(k, n)) if crew or j % 3 != 1 or j//3 not in (1, 2, 4, 5)], V.COMP, smooth=True)     # none under the pads
    m.add([row(i, v, -.022) for i in range(k) for v in vs], [q[::-1] for q in grid(k, n)], V.COMP, smooth=True)
    for a, b in ((0, 1), (n-1, -1)):                             # edges of the shell
        m.add([row(i, vs[a], o) for i in range(k) for o in (0, -.022)], [(2*i, 2*i+2, 2*i+3, 2*i+1)[::b] for i in range(k-1)], V.COMP)
    m.add([row(i, v, o) for i in (0, k-1) for o in (0, -.022) for v in (-1, 1)], [(0, 2, 3, 1)[::-1], (4, 5, 7, 6)[::-1]], V.COMP)
    def cushion(i0, i1, w, thick, mat):
        e = (0, .06, .2, .5, .8, .94, 1) if crew else (0, .15, .85, 1)
        f = g = (0, .7, .95, 1, .95, .7, 0) if crew else (0, .85, .85, 0)
        t, u = i0+(i1-i0)*np.array(e), 2*np.array(e)-1
        v = [(.265*w*x, *(np.array([np.interp(q, range(k), path[:, c]) for c in (0, 1)])+np.array([np.interp(q, range(k), nrm[:, c]) for c in (0, 1)])*(.003+thick*a*b))) for q, a in zip(t, f) for x, b in zip(u, g)]
        m.add(v, grid(len(e), len(e)), mat, smooth=True)
    cushion(.35, 3.6, .84, .055, PAD)
    cushion(4.0, 6.05, .84, .050, PAD)
    cushion(6.15, 6.92, .80, .050, PIPE)
    m = m.flipped()
    if crew:
        m.join(P.lathe([(.23, 0), (.23, .014), (.09, .045), (.06, .08), (.06, .24)], V.TITAN, 32)).join(P.cyl(.045, .16, STEEL, 24).at(z=.22)).join(P.box(.30, .32, .03, V.TITAN, .008, (0, -.02, .385)))
        m.join(V.bolts([(.195*math.cos(a), .195*math.sin(a), .017) for a in np.arange(0, 6.2, 1.047)], .012, .008)).join(P.tube([(.10, .05, .37), (.24, .10, .37), (.24, .20, .37)], .009, V.ORANGE, 10, .03))
        for sg in (-1, 1):
            m.join(P.tube([(sg*.20, -.17, .39), (sg*.31, -.17, .39), (sg*.31, -.17, .64)], .016, V.TITAN, 12, .04)).join(F.pad(.065, .34, .045, BLACK, .015, k=1, mid=2).at(sg*.31, -.03, .640))
            m.join(P.slab([(0, -.022), (.24, -.022), (.24, .022), (0, .022)], 0, .003, R.WEB).moved(chain(T(sg*.25, -.14, .500), rot("z", 90-90*sg), rot("z", -20*sg))))
        return m.join(P.box(.06, .065, .016, STEEL, .004, (0, -.055, .488)))
    m.add([(-.24, -.17, .50), (-.24, -.12, .50), (.24, -.12, .50), (.24, -.17, .50)], [(3, 2, 1, 0)], R.WEB).join(P.box(.05, .055, .012, STEEL, 0, (0, -.145, .502)))
    q = np.interp(.80, path[:, 1], range(k))                     # what the person behind looks at: a folded table
    return m.join(P.box(.36, .020, .52, R.HARD).turned("x", 11).at(0, np.interp(q, range(k), path[:, 0])-.012, .80))


def seat_row(xs, pitch=.6):
    """Seats side by side on two legs, sharing the arm rests between them."""
    m, seat = Mesh(), bench_seat()
    for x in xs:
        m.join(seat, T(x, 0, 0))
    m.join(P.box(xs[-1]-xs[0]+pitch+.05, .10, .05, V.TITAN, 0, (0, -.13, .375)))
    for x in (xs[0], xs[-1]):
        m.join(P.box(.05, .10, .36, V.TITAN, 0, (x, -.13, .19))).join(P.box(.07, .34, .03, V.TITAN, 0, (x, -.02, .015)))
    for x in [xs[0]-pitch/2]+[x+pitch/2 for x in xs]:
        m.join(P.box(.035, .035, .27, V.TITAN, 0, (x, -.17, .52))).join(P.box(.05, .30, .03, BLACK, 0, (x, -.03, .665)))
    return m


def railing(points, floor, mat=V.ORANGE, r=.021, every=1.5, mid=True):
    """Handrail through points with a middle bar and bolted posts."""
    m = P.tube(points, r, mat, 12, .12)
    p = [np.array(q, float) for q in points]
    if mid:
        m.join(P.tube([(q[0], q[1], floor+(q[2]-floor)*.52) for q in p], r*.6, mat, 10, .12))
    spots = [p[0]]
    for a, b in zip(p, p[1:]):
        ln = np.linalg.norm(b-a)
        e = .14 if ln > .6 else 0                                # clear of the rounded corners
        n = max(1, round(ln/every))
        spots += [a+(b-a)*(k/n) if 0 < k < n else a+(b-a)*(e/ln if k == 0 else 1-e/ln) for k in range(n+1)]
    spots = [q for i, q in enumerate(spots) if i == 0 or min(np.linalg.norm(q-o) for o in spots[:i]) > .3]
    spots += [p[-1]] if min(np.linalg.norm(p[-1]-o) for o in spots) > .01 else []
    for q in spots:
        m.join(P.cyl(r*.85, q[2]-floor, mat, 12).at(q[0], q[1], floor)).join(P.lathe([(r*2.4, 0), (r*2.4, .010), (r, .014)], mat, 16).at(q[0], q[1], floor))
        m.join(V.bolts([(q[0]+a, q[1]+b, floor+.010) for a, b in ((r*1.7, 0), (-r*1.7, 0), (0, r*1.7), (0, -r*1.7))], .006, .004, DARK))
    return m


def stool(h=.76, mat=PIPE):
    """Round stool on a pole bolted to the deck."""
    m = P.lathe([(.0, h-.085), (.17, h-.085), (.185, h-.07), (.19, h-.035), (.175, h-.010), (.10, h+.002), (0, h)], [V.TITAN]+[mat]*5, 28)
    m.join(P.lathe([(.187, h-.075), (.194, h-.070), (.194, h-.058), (.187, h-.053)], STEEL, 28))
    m.join(P.lathe([(.17, 0), (.17, .012), (.05, .035), (.032, .06), (.032, h-.08)], V.TITAN, 24)).join(V.bolts([(.14*math.cos(a), .14*math.sin(a), .013) for a in (0, 1.57, 3.14, 4.71)], .011, .008))
    if h > .6:
        m.join(P.lathe([(.15+.011*math.cos(a), .26+.011*math.sin(a)) for a in np.linspace(-math.pi, math.pi, 9)], STEEL, 28))
        for a in (0, 120, 240):
            m.join(P.rod((.03, 0, .26), (.145, 0, .26), .008, STEEL, 8).turned("z", a))
    return m


def table(w, l, h=.74, legs=1):
    """Table with a rounded top, w along X, on a bolted column."""
    m = P.slab(P.rounded(w, l, .07, 6), h-.032, h, "composite").join(P.ring(P.rounded(w+.012, l+.012, .076, 6), P.rounded(w-.002, l-.002, .069, 6), h-.036, h+.004, V.TITAN))
    for x in ([0] if legs == 1 else [-w*.3, w*.3]):
        m.join(P.lathe([(.19, 0), (.19, .012), (.06, .03), (.040, .07), (.040, h-.10), (.09, h-.045), (.09, h-.026)], V.TITAN, 28).at(x, 0, 0))
        m.join(V.bolts([(x+.155*math.cos(a), .155*math.sin(a), .013) for a in np.arange(.4, 6.2, 1.047)], .011, .008))
    return m


def bench(l, d=.46, back=.46, mat=PAD, seat=.46, pads=0):
    """Wall bench in the wall frame, foot on y = 0: boxed base, soft seat pads and back pads."""
    m = R.cabinet(l, seat-.10, d-.03, [(1, max(1, round(l/.8)), "door")], foot=.06)
    n = pads or max(1, round(l/.8))
    for k in range(n):
        x = -l/2+l*(k+.5)/n
        m.join(R.quilt(l/n-.012, back, mat, .20, .05).at(x, seat+.06+back/2, .012))
        m.join(F.pad(l/n-.010, d, .10, mat, .035, .008, k=1, mid=2).turned("x", -90).at(x, seat-.05, d/2+.012))
    m.join(P.box(l, back+.03, .012, V.COMP, 0, (0, seat+.06+back/2, .006)))
    return m


def jump_bench(l, mat=PAD):
    """Fold-down bench in the wall frame, foot on y = 0: pads on brackets with nothing under them."""
    m = P.box(l, .03, .40, V.COMP, .008, (0, .425, .215)).join(P.box(l, .50, .02, V.COMP, .006, (0, .80, .012)))
    n = round(l/.52)
    for k in range(n):
        x = -l/2+l*(k+.5)/n
        m.join(F.pad(l/n-.014, .40, .06, mat, .025, k=1, mid=2).turned("x", -90).at(x, .470, .225)).join(R.quilt(l/n-.014, .46, mat, .24, .035).at(x, .80, .023))
    for x in (-l*.38, l*.38):
        m.join(P.tube([(x, .10, .012), (x, .395, .34)], .014, V.TITAN, 12)).join(P.box(.06, .08, .016, V.TITAN, .004, (x, .10, .008))).join(P.box(.05, .02, .09, V.TITAN, .004, (x, .400, .33)))
    return m.join(P.rod((-l/2, .412, .022), (l/2, .412, .022), .012, STEEL, 12))


# ---------------------------------------------------------------- hall and lobby
def sign(words, w=.9, h=.17, mat=None):
    """White words on a red board in the wall frame, middle on the origin."""
    m = P.box(w+.03, h+.03, .02, V.TITAN, .003, (0, 0, .010)).join(P.box(w, h, .012, mat or V.REDP, 0, (0, 0, .020)))
    return m.join(K.letters(words, h*.58, V.PALE).at(0, 0, .0285))


def case(w, h, d, mat):
    """Suitcase standing on z = 0, its handle up, w along X."""
    m = P.box(w, d, h, mat, .012, (0, 0, h/2)).join(P.box(w+.006, .012, h+.006, DARK, 0, (0, 0, h/2)))
    m.join(V.grip(min(.18, w*.4), BLACK, .009, .030).at(0, 0, h))
    for x in (-w*.3, w*.3):
        m.join(P.box(.035, d+.008, .05, STEEL, 0, (x, 0, h-.05)))
    return m


def luggage_rack(ship, at, faces, w=1.5, d=.46, h=1.62):
    """Two shelves of tube with a bar in front, for the big cases, some already on it."""
    m = Mesh()
    for x in (-w/2, w/2):
        m.join(P.tube([(x, 0, .02), (x, h, .02), (x, h, d), (x, 0, d)], .018, V.ORANGE, 10, .06))
    for z in (.10, .86):
        m.join(P.box(w, .022, d-.02, "grate", 0, (0, z, d/2+.01)))
        for q in (.03, d-.01):
            m.join(P.box(w, .045, .02, V.TITAN, 0, (0, z-.005, q)))
        m.join(P.rod((-w/2, z+.16, d), (w/2, z+.16, d), .011, V.ORANGE, 10))
    up = lambda x, z, turn=0: chain(T(x, z, d*.5), R.UPRIGHT, rot("z", turn))
    for x, z, s, c in ((-.45, .113, (.50, .60, .24), "#8C2A22"), (.18, .113, (.44, .52, .22), "#3C4650"), (-.38, .873, (.56, .38, .22), "#C6A24A"), (.34, .873, (.48, .34, .20), "#5B6A5C")):
        m.join(case(*s, pal(c, .6)), up(x, z, 4 if x > 0 else -3))
    ship.inside.join(m, R.panel_frame(at, faces))
    R.box_solid(ship, at, faces, w+.04, h, d+.02)


def deck_plan(hull, w=2.0):
    """The ship from above on a white board in the wall frame: rooms in their own greys, the seats, both stairs and a red spot at the lobby."""
    k, h = w/96, .62
    m = P.box(w+.06, h+.06, .02, V.TITAN, .004, (0, 0, .010)).join(P.box(w, h, .010, V.PALE, 0, (0, 0, .020)))
    X = lambda s: (s-46)*k
    def strip(a, b, mat, z, e=0.0):
        s = np.linspace(a, b, max(2, round((b-a)/5)+1))
        o = [(X(v), -(hull.half_width(v, 0)-e)*k-.03) for v in s]+[(X(v), (hull.half_width(v, 0)-e)*k-.03) for v in s[::-1]]
        return P.slab(o, .024, z, mat)
    m.join(strip(6, 87.5, pal(V.INK, .5), .0265))
    for a, b, c in ((17.5, 24.5, V.REDP), (24.8, 27.3, pal("#8FA3AD")), (27.6, 49.9, pal("#B9B6AE")), (50.1, 57.4, V.LINEP), (57.6, 63.4, pal("#8FA3AD")), (63.6, 71, pal("#B9B6AE"))):
        m.join(strip(a, b, c, .0290, .5))
    for r in range(0, 18, 2):
        for x in (-3, 0, 3):
            m.join(P.box(1.2*k, 1.9*k, .006, pal(V.INK, .5), 0, (X(29.3+1.18*r), x*k-.03, .029)))
    m.join(P.lathe([(.020, .029), (.020, .034), (0, .034)], V.REDP, 14).at(X(55), -.03, 0)).join(P.lathe([(.011, .034), (0, .0365)], V.PALE, 10).at(X(55), -.03, 0))
    return m.join(R.raised(K.letters("MERIDIAN 12", .062, V.REDP), .006).at(-w*.30, h/2-.075, .024)).join(K.letters("YOU ARE HERE", .040, pal(V.INK, .5)).at(X(55), -h/2+.095, .0255))


def lobby_things(ship, hull, y, z, s0):
    ins, wall = ship.inside, lambda s, up, sg: R.panel_frame((sg*3.40, y(s), z+up), (-sg, 0, 0))
    ins.join(deck_plan(hull), wall(59.3, 1.72, -1))
    ins.join(sign("BAR AND CABIN  UP THE STAIRS", 1.9, .15).at(0, 0, 0), wall(59.3, 1.72, 1))
    f = R.panel_frame((0, y(s0)+.09, z+2.33), (0, 1, 0))
    ins.join(sign("HOLD", .50, .085, pal(V.INK, .5)), f)
    for s in (58.2, 60.4):                                       # breathing masks behind a pull-down front
        g = wall(s, 1.72, 1)
        ins.join(P.box(.42, .30, .13, V.LINEP, .012, (0, 0, .065)).join(R.plate(.36, .24, R.SHELL, .010, .02, 0).at(0, 0, .130)).join(V.grip(.14, V.REDP, .008, .03).at(0, -.07, .140)).join(K.letters("AIR", .060, V.REDP).at(0, .035, .1415)), g)


def hall_things(ship, hull, y, z, top, s0, s1):
    ins = ship.inside
    for sg in (1, -1):
        luggage_rack(ship, (sg*3.62, y(s0)+.065, z), (0, 1, 0))
        ins.join(jump_bench(1.62, PIPE), R.panel_frame((sg*2.35, y(s1)-.055, z), (0, -1, 0)))
        ship.solid((sg*2.35, y(s1)-.28, z+.25), (1.62, .44, .5), kind="furniture")
        ins.join(sign("CREW ONLY" if sg < 0 else "BOARDING  DOWN", 1.0, .13), R.panel_frame((sg*2.35, y(s1)-.055, z+1.72), (0, -1, 0)))
    ins.join(sign("CABIN", .70, .15), R.panel_frame((0, y(s0)+.055, z+1.85), (0, 1, 0)))


# ---------------------------------------------------------------- the bar
def bottle(h, color, label="#CFCBC2"):
    """Bottle on z = 0 with a label and a stopper."""
    c, r = pal(color, .15), .036
    return P.lathe([(r, 0), (r, h*.18), (r*1.02, h*.18), (r*1.02, h*.42), (r, h*.42), (r, h*.58), (r*.38, h*.74), (r*.38, h*.9), (r*.44, h), (0, h)],
                   [c, c, pal(label, .8), c, c, c, c, BLACK, BLACK], 13)


def coffee_machine():
    """Two-group coffee machine on z = 0, working side towards -Y."""
    m = P.box(.62, .44, .10, V.TITAN, .02, (0, .02, .07)).join(P.box(.62, .24, .22, V.TITAN, .02, (0, .12, .22))).join(P.box(.64, .46, .12, "bare", .03, (0, .01, .37)))
    m.join(P.box(.54, .19, .012, "grate", .002, (0, -.10, .125)))
    for x in (-.26, .26):
        for y in (-.15, .18):
            m.join(P.cyl(.02, .022, BLACK, 14).at(x, y, 0))
    for x in (-.14, .14):
        m.join(P.cyl(.045, .05, STEEL, 28, bevel=.004).at(x, -.12, .265)).join(P.cyl(.038, .035, DARK, 24).at(x, -.12, .235))
        m.join(P.rod((x, -.14, .252), (x+.01, -.31, .235), .013, BLACK, 14)).join(P.tube([(x, -.12, .236), (x, -.12, .220), (x, -.135, .205)], .008, STEEL, 10, .01))
        m.join(R.mug(V.PALE, .030, .06).at(x, -.13, .132))
        m.join(R.lights(3).turned("x", 90).at(x, -.222, .385))
    m.join(R.gauge(.032, 20).turned("x", 90).at(0, -.222, .37))
    for sg in (-1, 1):                                           # steam wands and their taps
        m.join(P.tube([(sg*.285, -.16, .33), (sg*.30, -.23, .30), (sg*.29, -.22, .16)], .0065, STEEL, 10, .03)).join(R.handwheel(.022, BLACK).turned("x", 90).at(sg*.27, -.222, .345))
    m.join(P.tube([(-.29, -.19, .43), (-.29, -.19, .47), (.29, -.19, .47), (.29, -.19, .43)], .006, STEEL, 10, .02))
    for k in range(0, 9, 3):                                     # cups keeping warm
        m.join(P.lathe([(.022, 0), (.034, .012), (.036, .055), (.033, .055), (.030, .014), (0, .012)], [V.PALE, V.REDP][k % 4 == 0], 16, True).at(-.22+.055*k*1.0 if k < 9 else 0, (.0 if k % 2 else .09)-.03, .430))
    return m


def beer_taps(n=4):
    """Column of taps with coloured handles on z = 0, pouring towards -Y."""
    w = .13*n
    m = P.box(w+.04, .12, .03, V.TITAN, .008, (0, 0, .015))
    for x in (-w/2+.05, w/2-.05):
        m.join(P.cyl(.032, .27, "bare", 24).at(x, 0, .02))
    m.join(P.cyl(.045, w+.06, "bare", 28, bevel=.01).turned("y", 90).at(-w/2-.03, 0, .31))
    for k, c in zip(range(n), ("#7A2A20", "#C79A45", "#3D5A4E", "#4F565A")*3):
        x = -w/2+.13*(k+.5)
        m.join(P.tube([(x, -.04, .31), (x, -.10, .31), (x, -.115, .235)], .010, STEEL, 12, .03)).join(P.cyl(.013, .03, STEEL, 14).at(x, -.09, .318))
        m.join(P.lathe([(.009, 0), (.013, .02), (.019, .11), (.017, .135), (0, .14)], pal(c, .35), 18).at(x, -.09, .345))
    m.join(P.box(w+.06, .20, .025, V.TITAN, .006, (0, -.12, .012))).join(P.box(w+.03, .17, .006, "grate", 0, (0, -.12, .027)))
    return m


def glass():
    """Tumbler, on z = 0."""
    return P.lathe([(.028, 0), (.033, .004), (.037, .11), (.034, .11), (.030, .012), (0, .012)], "glassclear", 14)


# ---------------------------------------------------------------- hold and engine room
def crane(ship, x, y0, y1, yb, z):
    """Gantry crane under a ceiling at z: two beams at +-x from y0 to y1, a bridge across them at yb with a hoist on it."""
    def beam(a, b, big=1.0):
        """I-beam along Y, top at z = 0."""
        ln, mid = b-a, (a+b)/2
        m = P.box(.13*big, ln, .016, V.TITAN, .003, (0, mid, -.008)).join(P.box(.018, ln, .13, V.TITAN, 0, (0, mid, -.08))).join(P.box(.13*big, ln, .016, V.TITAN, .003, (0, mid, -.150)))
        return m
    ins = ship.inside
    for sg in (-1, 1):
        ins.join(beam(y0, y1).at(sg*x, 0, z))
        for q in np.arange(y0+.5, y1, 2.0):
            ins.join(P.box(.22, .14, .012, V.TITAN, .004, (sg*x, q, z-.004))).join(V.bolts([(0, 0, 0)], .014, .010).turned("x", 180).at(sg*x-.09, q, z-.010)).join(V.bolts([(0, 0, 0)], .014, .010).turned("x", 180).at(sg*x+.09, q, z-.010))
        for q in (y0+.03, y1-.03):
            ins.join(P.box(.16, .05, .12, V.ORANGE, .008, (sg*x, q, z-.09)))
        ins.join(P.box(.12, .74, .12, V.LINEP, .015, (sg*x, yb, z-.225)))                     # end trucks with their wheels
        for q in (-.26, .26):
            for e in (-1, 1):
                ins.join(P.cyl(.045, .040, STEEL, 24, bevel=.004).turned("y", 90).at(sg*x+(.016 if e > 0 else -.056), yb+q, z-.101)).join(P.box(.012, .10, .17, DARK, .003, (sg*x+e*.060, yb+q, z-.15)))
    ins.join(beam(-x-.06, x+.06, 1.2).turned("z", -90).at(0, yb, z-.28))
    t, b = .55, z-.28
    for e in (-1, 1):
        ins.join(P.box(.40, .014, .24, DARK, .004, (t, yb+e*.095, b-.17)))
        for q in (-.13, .13):
            ins.join(P.cyl(.045, .034, STEEL, 24, bevel=.004).turned("x", 90).at(t+q, yb+(.050 if e > 0 else -.016), b-.104)).join(P.rod((t+q, yb+e*.045, b-.104), (t+q, yb+e*.096, b-.104), .016, STEEL, 12))
    ins.join(P.box(.52, .30, .24, V.LINEP, .03, (t, yb, b-.36))).join(prims.cyl(.10, .30, DARK, 32, bevel=.01).turned("y", 90).at(t-.52, yb, b-.36))
    for q in (-.44, -.38, -.32):
        ins.join(P.lathe([(.10, -.004), (.112, -.004), (.112, .004), (.10, .004)], DARK, 32).turned("y", 90).at(t+q, yb, b-.36))
    ins.join(R.louvre(.30, .12).moved(R.panel_frame((t+.02, yb-.15, b-.36), (0, -1, 0)))).join(R.tag("2 T", .16, .06, V.INK, V.LINEP).moved(R.panel_frame((t+.02, yb+.15, b-.36), (0, 1, 0))))
    for q in (-.04, .04):
        ins.join(P.rod((t+q, yb, b-.47), (t+q, yb, b-.74), .007, STEEL, 8))
    ins.join(P.box(.17, .08, .16, V.ORANGE, .02, (t, yb, b-.80)))
    h = [(0, 0, 0), (0, 0, -.06), (.055, 0, -.105), (.058, 0, -.16), (0, 0, -.20), (-.055, 0, -.165), (-.048, 0, -.125)]
    ins.join(P.tube(h, .017, STEEL, 14, .035).at(t, yb, b-.87))
    ins.join(P.tube([(t+.22, yb+.10, b-.46), (t+.24, yb+.12, b-.95)], .008, BLACK, 8)).join(P.box(.06, .05, .16, V.LINEP, .012, (t+.24, yb+.12, b-1.02)))
    for k, c in enumerate((V.REDP, BLACK, BLACK)):
        ins.join(P.cyl(.011, .006, c, 12).turned("x", -90).at(t+.24, yb+.145, b-.97-.045*k))


def chamber(ship, y0, z, floor, ceil, wall):
    """The thrust chamber coming through the aft bulkhead at y0: jackets, a manifold with its feeds, valves, struts and pipes that go somewhere."""
    ins, at = ship.inside, chain(T(0, y0, z), rot("x", -90))
    put = lambda g: ins.join(g, at)
    prof = [(.70, 0), (.86, .12), (.97, .35), (1.0, .60), (1.0, 1.55), (.95, 1.75), (.84, 1.95)]
    put(P.lathe(prof, [pal(V.mix(V.TINT[::-1], k/5), .34, .85) for k in range(6)], 40))
    n = 40
    for k in range(n if fine() else 0):                           # cooling tubes of the jacket
        a = 2*math.pi*k/n
        for (r0, z0), (r1, z1), mat in zip(prof[1:], prof[2:], [pal(V.mix(V.TINT[::-1], j/5), .34, .85) for j in range(5)]):
            e = math.pi/n*.7
            v = [(r*math.cos(a+d), r*math.sin(a+d), h) for r, h in ((r0, z0), (r1, z1)) for r, d in ((r*.999, -e), (r*1.022, 0), (r*.999, e))]
            ins.join(Mesh().add(v, [(0, 1, 4, 3), (1, 2, 5, 4)], mat, smooth=True), at)
    put(R.flanges(.86, 18, .035, V.TITAN, .20).at(z=.045))
    for h in (.62, 1.08, 1.52):
        put(P.lathe([(1.0, -.05), (1.06, -.05), (1.075, -.03), (1.075, .03), (1.06, .05), (1.0, .05)], V.TITAN, 40).at(z=h))
        for a in range(0, 360, 45):
            put(P.box(.05, .16, .14, V.TITAN, .01).at(1.075, 0, h).turned("z", a+15)).join(V.bolts([(0, 0, 0)], .016, .012).turned("y", 90).at(1.10, 0, h).turned("z", a+15), at)
    put(P.lathe([(.84, 1.90), (1.02, 1.90), (1.02, 2.02), (.92, 2.02), (.90, 2.06), (.62, 2.26), (.34, 2.36), (.30, 2.36), (.30, 2.46), (.24, 2.48), (0, 2.48)], [V.TITAN]*4+["darkmetal"]*3+[V.TITAN]*3, 40))
    put(V.bolts([(.97*math.cos(a), .97*math.sin(a), 2.02) for a in np.linspace(0, 2*math.pi, 28, endpoint=False)], .017, .016))
    put(P.lathe([(1.20+.085*math.cos(a), 1.74+.085*math.sin(a)) for a in np.linspace(-math.pi, math.pi, 11 if fine() else 7)], V.BRONZE, 40))     # manifold
    for k in range(6):                                            # feeds from the manifold to the head
        a = math.radians(60*k+30)
        c, s = math.cos(a), math.sin(a)
        put(P.tube([(1.20*c, 1.20*s, 1.80), (1.20*c, 1.20*s, 2.20), (.72*c, .72*s, 2.34), (.66*c, .66*s, 2.24)], .034, COPPER if k % 2 else STEEL, 12, .10))
        put(V.collar(.034).at(1.20*c, 1.20*s, 1.81))
        put(P.box(.03, .05, .20, V.TITAN, .006).at(1.12, 0, 1.66).turned("z", 60*k))
    put(R.vessel(.10, .22, "darkmetal").at(z=2.47)).join(R.loom([(0, y0+2.68, z), (0, y0+2.80, z), (0, y0+2.80, floor+.10), (.5, y0+2.80, floor+.05), (.5, y0+2.3, floor+.05)], .018, V.ORANGE))
    for h in (.62, 1.52):                                          # cradles
        o = [(-1.12, 0), (1.12, 0), (1.05, .16), (.88, z-.62-floor), (-.88, z-.62-floor), (-1.05, .16)]
        ins.join(P.slab(o, -.06, .06, V.TITAN).moved(chain(T(0, y0+h, floor), rot("x", 90))))
        for x in (-1.0, 1.0):
            ins.join(P.box(.26, .30, .03, V.TITAN, .006, (x, y0+h, floor+.015))).join(V.bolts([(x+a, y0+h+b, floor+.03) for a in (-.08, .08) for b in (-.11, .11)], .018, .014))
    for sg in (1, -1):                                             # main feed lines, lagged, hung from the ceiling as far as the forward wall
        X, Y, Z = sg*1.95, y0+1.74, ceil-.24
        ins.join(P.tube([(sg*1.20, Y, z+.2), (X, Y, z+.2), (X, Y, Z), (X, wall, Z)], .11, "foil" if sg > 0 else R.FROST, 20, .26))
        ins.join(F.collar(.11, STEEL, .07), chain(T(X, wall, Z), rot("x", 90))).join(F.collar(.11, STEEL, .05), chain(T(sg*1.235, Y, z+.2), rot("y", 90*sg)))
        for q in np.arange(Y+1.0, wall-.3, 1.5):
            ins.join(R.band(.11, .05, .008, V.TITAN, False), chain(T(X, q, Z), rot("x", 90))).join(P.box(.04, .04, .14, V.TITAN, .004, (X, q, ceil-.07))).join(P.box(.16, .12, .012, V.TITAN, .003, (X, q, ceil-.006)))
        ins.join(R.flanges(.11, 12, .02, V.TITAN, .05).at(X, Y, z+.62)).join(P.box(.30, .30, .34, "darkmetal", .04, (X, Y, z+.88))).join(R.flanges(.11, 12, .02, V.TITAN, .05).at(X, Y, z+1.12) if z+1.12 < Z-.2 else Mesh())
        ins.join(R.handwheel(.13), chain(T(X, Y+.15, z+.88), rot("x", -90)))
    f = R.panel_frame((1.32, y0+2.55, floor), (0, 1, 0))            # gauge stand beside it
    ins.join(P.box(.06, .95, .05, V.TITAN, .008, (0, .475, 0)), f).join(P.box(.26, .02, .20, V.TITAN, .005, (0, .01, 0)), f).join(R.status(.42, .28), chain(f, T(0, 1.05, .02)))
