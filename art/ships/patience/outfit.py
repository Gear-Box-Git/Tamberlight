"""What is bolted to the outside of the Patience: name plates, legs, lift rockets, deck fittings, boxes and lamps."""
import math
import numpy as np
from shipkit import Mesh, T, chain, detail, fine, parts, prims as P, rot
from shipkit.mats import STEEL, pal
from stoat import ostrell as O
from . import kit as K

HOSE, CAST = K.HOSE, K.CAST
KIDS = (("ANNIKA", "#C2622D"), ("TOMAS", "#D9B24A"), ("LITTLE BO", "#7FA0A8"), ("MIRA", "#C98A8A"), ("OSK", "#E4DDD2"),
        ("JUNE + PIP", "#8FAE7C"), ("WREN", "#D9B24A"), ("SAMI", "#C2622D"), ("DOT", "#7FA0A8"))


def at_basis(p, right, up):
    """Matrix that puts a thing facing -Y, up +Z, on a surface at p."""
    r, u = np.asarray(right, float), np.asarray(up, float)
    r /= np.linalg.norm(r)
    f = np.cross(u, r)
    f /= np.linalg.norm(f)                                       # +Y, into the surface
    m = np.eye(4)
    m[:3, 0], m[:3, 1], m[:3, 2], m[:3, 3] = r, f, np.cross(r, f), p
    return m


# ------------------------------------------------------------------ lettering
def words(text, high, mat, gap=.22, font="Barlow-SemiBold.ttf"):
    """A line of letters with room between them, middle on the origin."""
    if detail() > 1:
        return Mesh()
    m, x = Mesh(), 0.0
    for c in text:
        if c == " ":
            x += high*.45
            continue
        g = parts.letters(c, high, mat, font, 3 if high > .15 else 1)   # small ones have far fewer cuts: she is full of signs
        lo, hi = min(v[0] for v in g.v), max(v[0] for v in g.v)
        m.join(g.at(x-lo, 0, 0))
        x += hi-lo+high*gap
    return m.at(-(x-high*gap)/2, 0, 0)


def plate(hull, s, z, w, h, port, q_at, out, mat="armourdark", every=4.0):
    """Steel plate lying on the hull's side, bolted round its edge. Returns it and the way to lay things on it."""
    k = -1 if port else 1                                        # the nose is on the right seen from starboard
    on = lambda a, b, o: np.array(hull.point(s+k*a, q_at(s+k*a, z+b, port), o))
    n = max(1, round(w/every))
    us, m = np.linspace(-w/2, w/2, n+1), Mesh()
    v = [tuple(on(a, b, o)) for a in us for b, o in ((-h/2, out-.16), (-h/2, out), (h/2, out), (h/2, out-.16))]
    f = [(i*4+j, i*4+4+j, i*4+5+j, i*4+1+j) for i in range(n) for j in range(3)]
    m.add(v, f+[(0, 1, 2, 3), (n*4+3, n*4+2, n*4+1, n*4)], mat)
    if fine():
        for a in np.arange(-w/2+.15, w/2-.1, max(.35, w/16)):
            for b in (-h/2+.12, h/2-.12):
                m.join(K.disc(.045 if w > 5 else .02, .02, STEEL, 6).moved(at_basis(on(a, b, out), on(a+.1, b, out)-on(a-.1, b, out), (0, 0, 1))))
    def lay(g, o=.012 if h > 2.5 or w > 5 else .006):
        r = Mesh()
        r.f = list(g.f)
        r.v = [tuple(map(float, on(x, y, out+o+q))) for x, y, q in g.v]
        return r
    return m, lay


def childrens_plate():
    """Nine names in small hands, a line under them and a sun."""
    m = Mesh()
    if detail() > 1:
        return m
    rng = np.random.default_rng(35)
    for i, (t, col) in enumerate(KIDS):
        g = parts.letters(t, 1.0, pal(col, .7))
        k = min(float(rng.uniform(.21, .27)), .86/(2*max(v[0] for v in g.v)))
        g.v = [(x*k, y*k, 0) for x, y, _ in g.v]
        m.join(g.turned("z", float(rng.uniform(-5, 5))).at((.60, 1.60, 2.60, .56, 1.46, 2.52, .60, 1.52, 2.28)[i]-1.6, 1.95-(i//3)*.62-1.2+float(rng.uniform(-.07, .07)), 0))
    m.add([(-1.3, -.98, 0), (.75, -.93, 0), (.75, -.895, 0), (-1.3, -.945, 0)], [(0, 1, 2, 3)], pal("#E4DDD2", .7))
    y = pal("#D9B24A", .7)
    c = [(1.26+.13*math.cos(a), -.80+.13*math.sin(a), 0) for a in np.linspace(0, 2*math.pi, 20, endpoint=False)]
    m.add(c, [tuple(range(20))], y)
    for a in np.linspace(0, 2*math.pi, 8, endpoint=False):
        d, e = np.array([math.cos(a), math.sin(a), 0]), np.array([-math.sin(a), math.cos(a), 0])*.018
        o = np.array([1.26, -.80, 0])
        m.add([tuple(o+d*.18-e), tuple(o+d*.28-e), tuple(o+d*.28+e), tuple(o+d*.18+e)], [(0, 1, 2, 3)], y)
    return m


# ------------------------------------------------------------------ under her
def lift_rocket(ship, name, x, y, z, r, up):
    """Lift rocket in its well: a short wide bell so that it stays under the hangar floor, held by struts and fed by four pipes. up: height of the belly plate above its mouth."""
    out, ln = ship.outside, min(r*.70, up-.12)                   # a longer one pokes through the belly plate, which then shows inside it instead of her throat
    wide = lambda h: r*(.32+.68*(1-h/ln)**.62)                   # of the bell, at a height
    out.join(P.bell(r, ln, hoops=2, n=28).at(x, y, z))
    ship.engine(name, (x, y, z-.05), (0, 0, -1), r, "lift", bay="lift")
    out.join(P.lathe([(r*1.21, up-.02), (r*.70, up-.02)][::-1], "throat", 24).at(x, y, z))
    if fine():
        out.join(P.lathe([(r*.315, 0), (r*.27, -.05), (r*.24, -.05), (r*.22, 0)][::-1], STEEL, 24).at(x, y, z+ln-.005)).join(P.lathe([(r*.10, 0), (r*.08, -.10), (0, -.13)][::-1], K.CAST, 16).at(x, y, z+ln-.005))    # injector in the throat
        for a in range(45, 360, 90):
            c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
            p = lambda d, h: (x+c*d, y+s*d, z+h)
            out.join(P.rod(p(r*1.18, .18), p(wide(.42)+.12, .42), .12, STEEL, 8)).join(P.tube([p(r*1.10, up), p(r*1.10, .75), p(wide(.62)+.13, .62)], .10, (O.RED, "bare")[a % 2 == 0 or a > 180], 8, .2))
    tag = name.split("engine_")[-1]
    for s in (1, -1):
        d = ship.part(f"panel_{tag}_{'r' if s > 0 else 'l'}", (x+s*r*1.08, y, z-.055))
        d.join(P.box(r*1.07, r*2.2, .07, O.DARK, 0, (-s*r*.535, 0, -.035)))
        for e in (-.7, 0, .7) if detail() < 2 else ():          # stiffeners inside, hinges on the edge
            d.join(P.box(r*.95, .12, .07, O.DGREY, 0, (-s*r*.535, e*r, .035))).join(P.box(.18, .34, .13, STEEL, 0, (0, e*r, -.03)))
        ship.moves(d, "lift", turn=s*-100, axis="y")
        for e in (-.7, 0, .7) if detail() < 2 else ():           # two arms from the wall of the well hold each hinge, and a pin goes through all three
            for q in (-.26, .26):
                out.join(P.box(.66, .12, .13, O.DGREY, 0, (x+s*(r*1.08+.24), y+e*r+q, z-.055)))
            out.join(P.rod((x+s*r*1.08, y+e*r-.36, z-.055), (x+s*r*1.08, y+e*r+.36, z-.055), .045, STEEL, 8))


PIVOT = -20.65                                                   # height of the legs' axles: the pad just clears the belly above and the doors below


def well(x, y, y0, y1, folds):
    """Box under the belly that a leg folds into, open below. folds: which way along the ship."""
    ends = (1.2, .3) if folds > 0 else (.3, 1.2)
    m = O.wedge((x-3.4, y0), (x+3.4, y1), -16.5, -22.95, "armourbelly", .35, .5, *ends)
    if detail() > 1:
        return m
    lip = [m.v[i] for i in range(8)]                             # the lower ring, seen from below
    m.f = [f for f in m.f if len(f[0]) < 8]
    cx, (a, b) = x, (min(p[1] for p in lip), max(p[1] for p in lip))
    hole = [(max(cx-2.52, min(cx+2.52, p[0])), max(a+.12, min(b-.12, p[1]))) for p in lip]
    v = lip+[(*p, -22.95) for p in hole]+[(*p, -18.3) for p in hole]
    m.add(v, [(8+i, 8+(i+1) % 8, (i+1) % 8, i) for i in range(8)], "armourbelly")
    m.add(v, [(16+i, 16+(i+1) % 8, 8+(i+1) % 8, 8+i) for i in range(8)], "darkmetal")
    m.join(P.rod((x-2.6, y, PIVOT), (x+2.6, y, PIVOT), .34, STEEL, 16))    # axle in its bearings
    for s in (-1, 1):
        m.join(P.box(.5, 1.3, 1.3, CAST if fine() else "darkmetal", .1 if fine() else 0, (x+s*2.35, y, PIVOT)))
        if fine():
            for q in np.arange(a+3.2, b-.5, 2.2):                # ribs, and pipes along the walls
                m.join(P.box(.14, .16, 4.25, O.DGREY, 0, (x+s*2.45, q, -20.47)))
            for z, r, c in ((-19.2, .09, O.RED), (-19.5, .06, "bare")):
                m.join(P.rod((x+s*2.36, a+.14, z), (x+s*2.36, b-.14, z), r, c, 8))
    return m


def leg(ship, name, x, y, z, ground, folds, control=0):
    """Landing leg: a square casing, a bright ram, a hinged pad, side rams and hoses. control: side of the pad that carries the ramp's button."""
    g, L = ship.part(name, (x, y, z)), z-ground
    g.join(P.box(2.0, 2.0, 8.0, O.GREY, .2, (0, 0, -3.4))).join(P.cyl(.72, L-1.2-7.2, STEEL, 24).at(0, 0, -L+1.2))
    g.join(O.wedge((-2.0, -2.0), (2.0, 2.0), -L, -L+.55, O.DARK, .7, .0)).join(O.wedge((-1.6, -1.6), (1.6, 1.6), -L+.55, -L+1.15, O.DGREY, .6, .7))
    if detail() < 2:
        for e in (-1, 1):
            g.join(P.box(.3, .06, 5.6, O.YELLOW, 0, (e*.62, -1.03, -3.6)))
            g.join(P.rod((e*1.25, 0, -5.4), (e*1.25, 0, -8.6), .24, O.DGREY, 10)).join(P.rod((e*1.25, 0, -8.5), (e*1.25, 0, -L+1.35), .13, STEEL, 10))
            for h in (-5.3, -7.0):
                g.join(P.box(.46, .56, .30, CAST, 0, (e*1.18, 0, h)))
    if fine():
        g.join(P.box(2.3, 2.3, .45, O.DGREY, .06, (0, 0, -7.3))).join(P.cyl(1.0, .5, CAST, 24).at(0, 0, -7.95)).join(P.cyl(.86, .22, O.BLACK, 24).at(0, 0, -8.12))
        g.join(P.lathe([(.74, 0), (1.12, .05), (1.12, .30), (.74, .46)], CAST, 24).at(0, 0, -L+1.15))
        for a in range(0, 360, 45):
            c, s = math.cos(math.radians(a+22)), math.sin(math.radians(a+22))
            g.join(P.cyl(.07, .10, STEEL, 6).at(c, s, -L+1.44))
        for e in (-1, 1):                                        # lugs and pins under the side rams
            for q in (-.17, .17):
                g.join(P.box(.36, .10, .62, CAST, 0, (e*1.25, q, -L+1.25)))
            g.join(P.rod((e*1.25, -.30, -L+1.38), (e*1.25, .30, -L+1.38), .10, STEEL, 10))
            for q in (-1.72, 1.72):
                g.join(P.cyl(.11, .10, STEEL, 6).at(e*1.1, q, -L+.55))
        top, mid, low = np.array([0, 1.02, -6.9]), np.array([0, 1.76, (-7.4-L+1.2)/2]), np.array([0, 1.05, -L+1.5])
        for a, b in ((top, mid), (mid, low)):                    # torque links behind
            for e in (-.32, .32):
                g.join(P.box(.12, .34, float(np.linalg.norm(b-a)), O.DGREY, 0, (0, 0, float(np.linalg.norm(b-a))/2)).moved(P.between(a, b)).at(e*(1 if a is top else .55), 0, 0))
        g.join(P.rod(mid-(.5, 0, 0), mid+(.5, 0, 0), .14, STEEL, 12)).join(P.rod(low-(.5, 0, 0), low+(.5, 0, 0), .12, STEEL, 12)).join(P.rod(top-(.5, 0, 0), top+(.5, 0, 0), .12, STEEL, 12))
        g.join(P.box(.9, .4, .5, CAST, 0, (0, .85, -L+1.45)))
        for e in (-.5, .5):
            g.join(P.tube([(e, .80, -1.25), (e, 1.10, -1.25), (e, 1.10, -4.0), (e, 1.10, -6.6), (e*2.1, 1.05, -7.9), (e*2.5, .75, -8.45), (e*2.5, .15, -8.35)], .07, HOSE, 8, .3))
            for h in (-2, -4, -6):
                g.join(P.box(.26, .2, .10, STEEL, 0, (e, 1.10, h)))
        for k in range(8):
            g.join(P.tube([(-.28, .98, -.9-k*.6), (-.28, 1.18, -.9-k*.6), (.28, 1.18, -.9-k*.6), (.28, .98, -.9-k*.6)], .025, O.YELLOW, 5))
    if control:
        px = control*1.74
        if fine():
            c = P.box(.12, .12, .78, O.DGREY, 0, (0, 0, .39)).join(P.box(.32, .32, .03, STEEL, 0, (0, 0, .015)))
            h = P.box(.34, .14, .44, O.YELLOW, .02, (0, 0, 0)).join(P.box(.29, .01, .38, O.BLACK, 0, (0, -.073, 0)))
            for q, col in ((.08, "lightgreen"), (-.09, O.RED)):
                h.join(K.disc(.055, .02, STEEL, 16).at(0, -.077, q)).join(K.disc(.042, .045, col, 16).at(0, -.077, q))
            c.join(P.box(.74, .03, .27, O.YELLOW, 0, (0, .05, 1.45))).join(P.box(.06, .04, .5, O.DGREY, 0, (0, .08, 1.35))).join(words("RAMP", .17, O.BLACK).turned("x", 90).at(0, .030, 1.45))
            c.join(h.at(0, 0, .92)).join(P.box(.40, .26, .03, O.YELLOW, 0, (0, -.03, 1.16)))
            g.join(c.turned("z", 90*control).at(px, 0, -L+.55))
    ship.moves(g, "gear", turn=-90*folds, axis="x", rest=1, start=.3)
    ship.foot(name, (x, y, ground))


def well_doors(ship, name, x, y, folds):
    for e in (-1, 1):
        d = ship.part(f"{name}_door_{'r' if e > 0 else 'l'}", (x+e*2.5, y+folds*6.95, -22.87))
        d.join(P.box(2.47, 17.1, .14, "armourbelly", .03, (-e*1.250, 0, 0)))
        for q in (-7, -3.5, 0, 3.5, 7) if detail() < 2 else ():
            d.join(P.box(2.1, .16, .10, O.DGREY if fine() else "armourbelly", 0, (-e*1.30, q, .10)))
            if fine():
                d.join(P.box(.26, .5, .20, CAST, 0, (-e*.15, q, .06))).join(P.rod((-e*1.6, q+.17, .06), (-e*.2, q+.17, .12), .045, STEEL, 8))
        ship.moves(d, "gear", turn=-e*95, axis="y", end=.3)


# ------------------------------------------------------------------ on her back
def blowout(w=1.5, l=1.2, h=.8):
    """Box over a tank's relief valve. Its slanted face, along -Y, is a shut lid that only opens if the tank bursts."""
    v = [(s*w/2, y, z) for s in (-1, 1) for y, z in ((-l/2, 0), (l/2, 0), (l/2, h), (-l*.05, h), (-l/2, h*.35))]
    m = Mesh().add(v, [(0, 4, 3, 2, 1), (5, 6, 7, 8, 9), (1, 2, 7, 6), (2, 3, 8, 7), (0, 5, 9, 4), (4, 9, 8, 3)], O.GREY)
    a = math.degrees(math.atan2(l*.45, h*.65))
    ln = math.hypot(l*.45, h*.65)
    g = P.box(w-.16, .07, ln-.08, O.GREY, .02, (0, -.025, 0)).join(P.box(w-.10, .03, ln-.03, O.DGREY, 0, (0, -.005, 0)))
    for s in (-1, 1):
        g.join(P.box(.16, .05, .12, STEEL, 0, (s*w*.28, -.07, ln/2-.08))).join(P.rod((s*w*.28-.11, -.08, ln/2-.02), (s*w*.28+.11, -.08, ln/2-.02), .03, STEEL, 8))
        g.join(P.box(.07, .05, .14, O.RED, 0, (s*w*.28, -.08, -ln/2+.11)))           # pins that shear
    g.join(P.box(w*.5, .012, .05, O.YELLOW, 0, (0, -.064, 0)))
    m.join(g.turned("x", -a).at(0, -l*.275, h*.675))
    return m.join(foot(w, l))


def foot(w, l):
    """Flange a deck fitting is bolted down by."""
    m = P.box(w+.24, l+.24, .06, O.DGREY, 0, (0, 0, .03))
    for a in (-1, 1):
        for b in (-1, 0, 1):
            m.join(P.box(.06, .06, .03, STEEL, 0, (a*(w/2+.07), b*(l/2-.05), .075)))
    return m


def deck_hatch(w=1.4, l=1.4):
    """Way down through the roof: coaming, lid with hinges, a wheel and a grab rail."""
    m = P.box(w, l, .34, O.DGREY, 0, (0, 0, .17)).join(P.box(w+.10, l+.10, .10, O.GREY, .03, (0, 0, .39))).join(foot(w, l))
    for s in (-1, 1):
        m.join(P.rod((s*w*.3-.13, l/2+.08, .38), (s*w*.3+.13, l/2+.08, .38), .05, STEEL, 8)).join(P.box(.14, .30, .04, STEEL, 0, (s*w*.3, l/2-.08, .46)))
    m.join(K.wheel(.24, O.RED, .12).turned("x", -90).at(0, 0, .43))
    return m.join(P.tube([(-w*.34, -l/2+.10, .43), (-w*.34, -l/2+.10, .62), (w*.34, -l/2+.10, .62), (w*.34, -l/2+.10, .43)], .022, O.YELLOW, 6, .06))


def cooler(w=2.4, l=1.6, h=.7):
    """Heat exchanger on feet: two banks of plates on top with a pipe along each. Nothing in it turns: there is no air to blow."""
    m = P.box(w, l, h, O.RIB, 0, (0, 0, h/2+.14)).join(foot(w, l))
    for a in (-1, 1):
        for b in (-1, 1):
            m.join(P.box(.14, .14, .14, O.DGREY, 0, (a*(w/2-.12), b*(l/2-.12), .07)))
        x = a*w/4
        for k in range(9):
            m.join(P.box(.035, l-.34, .15, O.GREY, 0, (x-.40+k*.10, 0, h+.215)))
        for b in (-1, 1):
            m.join(P.box(.96, .07, .18, O.DGREY, 0, (x, b*(l/2-.14), h+.23)))
        m.join(P.rod((x-.44, 0, h+.31), (x+.44, 0, h+.31), .035, STEEL, 8))
        for k in range(5):
            m.join(K.quad(0, a*(l/2+.012), .30+k*.11, w-.2, .07, O.DGREY, 0 if a < 0 else 180))
    return m.join(P.tube([(w/2, .3, .5), (w/2+.3, .3, .5), (w/2+.3, .3, .02)], .07, "bare", 8, .1)).join(P.tube([(w/2, -.1, .4), (w/2+.3, -.1, .4), (w/2+.3, -.1, .02)], .05, O.RED, 8, .1))


def mushroom(r=.42, h=.8):
    m = P.lathe([(r*.55, 0), (r*.55, h*.66)], O.RIB, 18).join(P.lathe([(r*.55, h*.62), (r, h*.62), (r, h*.72), (r*.72, h*.94), (0, h)], O.GREY, 20))
    for a in range(0, 360, 60):
        m.join(P.box(.05, .10, h*.25, STEEL, 0).at(0, r*.62, h*.52).turned("z", a))
    return m.join(K.flange(r*.55, O.DGREY, 6, .06).at(0, 0, 0))


def cabinet():
    """Signal cabinet: two doors, a cable down into the deck and a whip on its end."""
    m = P.box(1.3, .6, 1.0, O.GREY, .03, (0, 0, .58)).join(P.box(1.2, .5, .1, O.DGREY, 0, (0, 0, .05))).join(foot(1.3, .6)).join(P.box(1.42, .74, .05, O.DGREY, 0, (0, 0, 1.10)))
    for s in (-1, 1):
        m.join(K.hatch(.56, .80, O.GREY, True, 4).at(s*.31, -.30, .58))
    m.join(P.tube([(.65, 0, .5), (.95, 0, .5), (.95, 0, .02)], .045, HOSE, 8, .12)).join(P.rod((-.5, .1, 1.1), (-.5, .1, 3.2), .02, O.BLACK, 6)).join(P.cyl(.05, .16, STEEL, 10).at(-.5, .1, 1.12))
    return m


FITTINGS = ((blowout, 1.7), (cooler, 2.2), (deck_hatch, 1.6), (mushroom, .9), (cabinet, 1.5), (mushroom, .9))


def deck_lamp():
    """Amber lamp sunk in a steel ring."""
    return P.lathe([(.36, -.2), (.36, .06), (.22, .12), (.20, .08)], O.DGREY, 16).join(P.lathe([(.21, .08), (.17, .17), (0, .21)], "lightamber", 14))


def side_box(w=2.2):
    """Service locker on the hull, with its pipes along the crease. Faces -Y, back on y = 0.3."""
    m = P.box(w, .7, 1.1, O.DGREY, .04, (0, 0, 0))
    for s in (-1, 1):
        m.join(K.hatch(w*.42, .8, O.GREY, True, 3 if s > 0 else 0).at(s*w*.24, -.35, 0))
        for z, r in ((-.2, .07), (.12, .05)):
            m.join(P.tube([(s*w/2, 0, z), (s*(w/2+.6), 0, z), (s*(w/2+.6), .45, z)], r, "bare" if z > 0 else O.RED, 8, .12))
    return m.join(P.box(w+.12, .84, .07, O.DGREY, 0, (0, 0, .58)))


def landing_light():
    """Four lamps in an armoured box, facing -Y."""
    m = P.box(3.4, 1.1, 1.4, O.DGREY, .1, (0, .25, 0)).join(P.box(3.7, .5, .12, O.GREY, 0, (0, -.40, .74)))
    for i in range(4):
        x = -1.2+i*.8
        m.join(P.lathe([(.36, 0), (.36, .16), (.31, .16), (.24, .02)], STEEL, 22).turned("x", 90).at(x, -.30, 0)).join(P.lathe([(.26, .03), (.16, .07), (0, .08)], "light", 20).turned("x", 90).at(x, -.30, 0))
    return m


def probe():
    """Sensor on her nose, pointing +Y."""
    m = P.lathe([(.50, 0), (.42, .12), (.20, .18), (.16, .7), (.10, .8), (.10, 1.7), (.05, 1.95), (0, 2.0)], "bare", 18).turned("x", -90)
    return m.join(P.lathe([(.17, .42), (.24, .46), (.24, .60), (.17, .64)], O.RED, 16).turned("x", -90))
