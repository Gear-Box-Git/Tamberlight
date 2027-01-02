"""Everything outside: hull, wheelhouse, wings, tail, crane, engines, legs, doors."""
import numpy as np
from shipkit import Mesh, T, chain, detail, fine, fittings as F, parts, prims as P, rot
from shipkit.mats import BLACK, COPPER, DARK, GREY, RED, STEEL, YELLOW, pal
from stray import patchwork as W
from .hull import (BAY, CABHOLE, DOOR, FLOOR, GROUND, HOLES, HULL, NOSEWELL, PORTS, Q, QG, WING_L, WING_R, WZ, top, y)

# wheelhouse corners, starboard from the back round to the middle of the front: (x, s)
BASE = [(1.68, 24.0), (1.68, 27.4), (1.62, 30.2), (.98, 31.3)]
TOP = [(1.46, 24.4), (1.46, 27.4), (1.38, 29.6), (.78, 30.15)]
ZB, ZT = 2.1, 3.52
BACK = rot("x", -90)                                         # +Z of a bell or tank becomes the nose


def normal(s, q):
    a, b = np.asarray(HULL.point(s, q)), np.asarray(HULL.point(s, q, 1.0))
    return a, b-a


def outside(ship, hull, sh, skin):
    out = ship.outside
    holes = HOLES if detail() < 2 else HOLES[:6]
    skin.holes = holes
    s_lines = HULL.lines((.6, 1.5, 3.4)[detail()], [e for h in holes for e in h[:2]])
    q_lines = HULL.qlines((56, 28, 14)[detail()], [e for h in holes for e in h[2:]]+[.5])
    out.join(skin.skin(s_lines, q_lines, .20))
    ring = [HULL.point(2.2, q) for q in q_lines[:-1]]
    out.add(ring, [tuple(range(len(ring)))], "darkmetal")
    out.join(HULL.jamb(*DOOR, .2, YELLOW, .16))
    if detail() < 2:                                         # hoops where donors meet
        for s, m, r in ((4.4, STEEL, .05), (9.2, pal(W.RUST), .07), (17.2, STEEL, .06), (21.0, pal("#A8482F"), .07), (29.4, STEEL, .06), (32.3, STEEL, .11)):
            arcs = [(0, 1)] if not 24 < s < 30.2 else [(0, CABHOLE[2]-.01), (CABHOLE[3]+.01, 1)]
            for a, b in arcs:
                out.join(P.tube([HULL.point(s, q, .01) for q in np.linspace(a, b, 97 if fine() else 21)], r, m, 12))
            if fine() and r > .055:                          # lugs where the hoops are drawn tight
                for q in (.17, .83):
                    out.join(skin.on(P.box(.20, .16, .10, m, .012, (0, 0, .05)).join(P.cyl(.016, .30, DARK, 8).turned("y", 90).at(-.15, 0, .075)), s, q, .02))
        for h in PORTS:
            p, n = normal((h[0]+h[1])/2, (h[2]+h[3])/2)
            out.join(W.porthole(.29, deep=.17), P.between(p, p+n))
        # docking eye on the nose
        out.join(P.lathe([(.62, -.3), (.62, .02), (.60, .06), (.52, .08), (.35, .22), (.22, .235), (.20, .20), (0, .20)], STEEL, 40), chain(T(0, y(34.86), -.25), BACK))
        if fine():
            out.join(W.bolts(parts.round_about(.56, 14), .020, .016), chain(T(0, y(34.92), -.25), BACK))
            out.join(P.tube([(.24, y(34.55), -.86), (.24, y(35.10), -1.00), (.24, y(35.16), -.72), (.24, y(34.95), -.62)], .026, STEEL, 12, .08))
        out.join(skin.say("SECOND HELPING", 29.583, 1.02, .58, pal("#9A3322", .5), .295, False, 5, .12, W.CREAM, .10))
        out.join(skin.say("SECOND HELPING", 29.217, 1.02, .58, pal("#9A3322", .5), .295, True, 6, .12, W.CREAM, .10))
        for port in (False, True):
            out.join(skin.say("31", 6.7, .25, .85, pal(W.CREAM, .55), .5, port, 8, .13))
    if fine():
        for s, z, port, w, h, c in ((7.6, -.6, False, .5, .4, W.CREAM), (12.2, -.35, True, .6, .42, W.OCHRE), (15.6, -.35, False, .5, .4, W.GREEN), (23.6, -1.15, True, .6, .4, W.ORANGE),
                                    (27.3, -1.4, False, .5, .4, W.OCHRE), (31.2, .35, True, .4, .5, W.GREYP), (33.2, -.1, False, .4, .34, W.ORANGE), (27.0, -1.3, True, .6, .45, W.CREAM)):
            out.join(skin.on(W.hatch(h, w, c).turned("z", 90 if port else -90), s, Q(s, z, port)))
        for z in np.arange(-1.5, 1.95, .30):                 # rungs up to the crane
            out.join(skin.on(W.grip(.36, YELLOW, .014, .08).turned("z", 90), 17.0, Q(17.0, z, True)))
    cab(ship, sh)
    spine(ship, sh, skin)
    wings(ship, sh)
    tail(ship, sh)
    engines(ship, sh)
    legs(ship, sh)
    entry(ship, hull, skin)
    for i, a in enumerate(((2.2, 12), (12, 24), (24, 32), (32, 35))):
        ship.shape(f"hull_{i+1}", [HULL.point(s, q) for s in a for q in (0, .12, .25, .38, .5, .62, .75, .88)])
    ship.shape("cab", [(sx*x, y(s), z) for sx in (-1, 1) for t, z in ((BASE, 1.5), (TOP, ZT)) for x, s in (t[0], t[2], t[3])])
    for n, tab, sx in (("right", WING_R, 1), ("left", WING_L, -1)):
        ship.shape("wing_"+n, [(sx*x, y(s), WZ+d) for x, a, b, t in (tab[0], tab[2], tab[-1]) for s in (a, b) for d in (-t/2, t/2)])
    ship.shape("tail", [(0, y(s), z) for s, z in ((2.4, 2), (8.2, 2), (2.2, 5.8), (4.4, 5.8))]+[(.2, y(4), 2.2), (-.2, y(4), 2.2)])


def cab(ship, sh):
    """Somebody else's wheelhouse: painted skirt, windows all round, slanted glass at the front."""
    out = ship.outside
    pt = lambda t, i, sg, z: (sg*t[i][0], y(t[i][1]), z)
    skin = lambda n: (lambda a, b, c, d: sh.quad(n, a, b, c, d))
    for sg in (1, -1):
        for i in range(3):
            j = i+1
            a, b, c, d = pt(BASE, i, sg, ZB), pt(BASE, j, sg, ZB), pt(TOP, j, sg, ZT), pt(TOP, i, sg, ZT)
            low = [(p[0], p[1], 1.15 if j < 3 or p is a else 1.5) for p in (a, b)]
            q = [low[0], low[1], b, a]
            if sg < 0:
                a, b, c, d = b, a, d, c
                q = [low[1], low[0], b, a]
            out.join(sh.quad("orange" if i else "cream", *q))
            bd = ((.62, .05, .1, .14) if sg > 0 else (.05, .62, .1, .14)) if i == 0 else (.05, .05, .05, .1)
            out.join(W.glazed(a, b, c, d, skin("cream" if i == 0 else "yellow"), bd, "lining", (0, 1, 0)[i], YELLOW, room=ship.inside))
        if detail() < 2:                                     # corner posts, welded over the joints
            for i in range(4):
                out.join(P.tube([(sg*BASE[i][0], y(BASE[i][1]), 1.35), pt(BASE, i, sg, ZB), pt(TOP, i, sg, ZT)], .035, YELLOW, 12))
    a, b, c, d = pt(BASE, 3, 1, ZB-.0), pt(BASE, 3, -1, ZB), pt(TOP, 3, -1, ZT), pt(TOP, 3, 1, ZT)
    out.join(sh.quad("orange", (a[0], a[1], 1.5), (b[0], b[1], 1.5), b, a))
    out.join(W.glazed(a, b, c, d, skin("yellow"), (.04, .04, .05, .1), "lining", 2, YELLOW, room=ship.inside))
    front = lambda u, v, o=0: tuple(np.add([(1-v)*((1-u)*e+u*f)+v*((1-u)*h+u*g) for e, f, g, h in zip(a, b, c, d)], np.array((0, .777, .629))*o))
    a_, b_, c_, d_ = pt(BASE, 0, -1, 1.15), pt(BASE, 0, 1, 1.15), pt(TOP, 0, 1, ZT), pt(TOP, 0, -1, ZT)
    out.join(sh.quad("cream", a_, b_, c_, d_))
    roof = [pt(TOP, i, 1, ZT) for i in range(4)]+[pt(TOP, i, -1, ZT) for i in (3, 2, 1, 0)]
    half = [[roof[0], roof[1], roof[6], roof[7]], [roof[1], roof[2], roof[5], roof[6]], [roof[2], roof[3], roof[4], roof[5]]]
    for q in half:
        out.join(sh.quad("cream", q[0], q[1], q[2], q[3]))
    if detail() < 2:                                         # gutter rail, roof lights, dish, radio mast
        out.join(P.tube(roof+[roof[0], roof[1]], .035, YELLOW, 12))
        out.join(P.rod((-.98, y(29.78), ZT+.16), (.98, y(29.78), ZT+.16), .028, YELLOW, 12))
        for x in (-.85, 0, .85):
            out.join(P.rod((x, y(29.78), ZT-.01), (x, y(29.78), ZT+.16), .022, YELLOW, 10)).join(W.flange(.022, YELLOW).at(x, y(29.78), ZT))
        for x in (-.65, -.22, .22, .65):
            out.join((W.worklamp(.11) if fine() else P.cyl(.12, .14, DARK, 14).turned("x", -90).at(0, 0, .18)).at(x, y(29.78), ZT+.185))
    if fine():
        dish = P.lathe([(.05, 0), (.20, .025), (.38, .095), (.55, .22), (.565, .222)], pal(W.CREAM, .5), 36)
        dish.join(P.lathe([(.05, .012), (.20, .037), (.38, .107), (.55, .232), (.565, .222)], GREY, 36).flipped()).join(P.cyl(.055, .03, DARK, 16).at(z=-.005))
        for t in range(3):
            c_, s_ = np.cos(t*2.094), np.sin(t*2.094)
            dish.join(P.rod((.50*c_, .50*s_, .20), (.02*c_, .02*s_, .42), .007, STEEL, 8))
        dish.join(P.cyl(.035, .07, DARK, 14).at(z=.38)).join(P.box(.10, .12, .14, DARK, .01, (0, 0, -.06)))
        out.join(dish, chain(T(-.8, y(25.6), ZT+.47), rot("x", -50)))
        out.join(P.cyl(.045, .40, STEEL, 14).at(-.8, y(25.55), ZT)).join(W.flange(.05).at(-.8, y(25.55), ZT)).join(P.tube([(-.77, y(25.5), ZT+.30), (-.72, y(25.3), ZT+.10), (-.72, y(25.3), ZT)], .012, BLACK, 8, .05))
        out.join(P.lathe([(.06, 0), (.06, .02), (.03, .03), (.026, .16), (.012, .20), (.008, 1.66), (0, 1.67)], BLACK, 12).turned("x", 5).at(.9, y(25.0), ZT))
        out.join(P.box(.86, .66, .05, DARK, .006, (.5, y(26.3), ZT+.025))).join(sh.box("green", .8, .6, .32, (.5, y(26.3), ZT+.205)))       # air handler
        out.join(P.lathe([(.20, 0), (.22, .012), (.22, .035), (.20, .04), (.19, .015)], STEEL, 28).at(.36, y(26.3), ZT+.365)).join(P.cyl(.19, .008, DARK, 28).at(.36, y(26.3), ZT+.366))
        for k in range(4):
            out.join(P.box(.37, .012, .006, STEEL, 0, (.36, y(26.18+k*.08), ZT+.402)))
        out.join(W.hatch(.22, .30, W.CREAM).at(.74, y(26.3), ZT+.365)).join(P.tube([(.5, y(26.0), ZT+.2), (.5, y(25.86), ZT+.2), (.5, y(25.86), ZT)], .035, STEEL, 12, .08)).join(W.collar(.035).at(.5, y(25.86), ZT))
        for u in (.32, .68):                                 # wipers on the front glass
            p, q = front(u, .055, .045), front(u-.05, .62, .05)
            out.join(P.cyl(.03, .05, DARK, 14).moved(P.between(front(u, .055, .0), front(u, .055, 1)))).join(P.rod(p, q, .010, STEEL, 8)).join(P.rod(front(u-.045, .36, .030), front(u-.055, .86, .030), .009, BLACK, 8))
        out.join(P.nav_light("lightamber", .08).at(0, y(27.6), ZT))
    ship.lamp("light_beacon", (0, y(27.6), ZT+.2), "#FFA23A", .8, 8, "nav")
    for k, x in enumerate((-.6, .6)):
        ship.lamp(f"light_landing_{k+1}", (x, y(30.0), ZT+.2), "#FFF4E0", 5, 120, "landing", (0, 1, -.35))


def cheek(a, h, r, t=.05):
    """Bearing plate standing on z = 0 across X: foot half as wide as a, round top of radius r at height h."""
    arc = [(r*np.cos(k), h+r*np.sin(k)) for k in np.linspace(0, np.pi, 9 if fine() else 4)]
    return P.slab([(-a, 0), (a, 0)]+arc, -t/2, t/2, YELLOW).moved(np.array([[0, 0, 1.0, 0], [1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 0, 1]]))


def tarp(s0, s1, x0, x1, high, c):
    """Canvas over a load on the roof, tucked down to the skin all round, with ropes over it."""
    n, k = (40, 26) if fine() else (12, 8)
    m = Mesh()

    def at(u, v, o=0.0):
        s, x = s0+(s1-s0)*v, x0+(x1-x0)*u
        d = lambda t, w: float(np.clip(min(t, 1-t)/w, 0, 1))
        e = lambda t: 1-(1-t)**2.6
        a, b = d(u, .24), d(v, .13)
        r = .020*np.sin(9*v+4*u)+.014*np.sin(23*u-5*v)+.010*np.sin(31*v+13*u)
        lift = e(a)*e(b)*(high+r*2+.05*np.sin(6.3*v+1)*np.sin(3*u))+.010*np.sin(60*v+20*u)*(a < 1 or b < 1)*min(a, b)*4*(1-min(a, b))
        return (x, y(s), top(s, x)+.006+max(0, lift)+o)
    v = [at(i/k, j/n) for j in range(n+1) for i in range(k+1)]
    m.add(v, [(j*(k+1)+i, j*(k+1)+i+1, (j+1)*(k+1)+i+1, (j+1)*(k+1)+i) for j in range(n) for i in range(k)], pal(c, .95), smooth=True)
    if fine():
        for t in (.2, .5, .8):
            m.join(P.tube([at(u, t, .010) for u in np.linspace(0, 1, 33)], .009, pal(W.OCHRE, .9), 8))
            for u in (0, 1):
                x, yy, z = at(u, t)
                m.join(P.lathe([(.030+.008*np.cos(a), .008*np.sin(a)) for a in np.linspace(0, 6.283, 7)], STEEL, 14).turned("y", 90).at(x, yy, z+.020)).join(P.box(.05, .10, .012, STEEL, .002, (x, yy, z+.002)))
    return m


def spine(ship, sh, skin):
    """The crane along the back, the roof doors under it, and what is tied down behind the cab."""
    out = ship.outside
    end = lambda z: y(24.17)+.155*(z-2)                       # the shed stops against the cab's leaning back wall
    shed = sh.prism("mixed", [(-1.05, 2.0), (1.05, 2.0), (.8, 2.78), (-.8, 2.78)], y(17.3), y(24.3))
    shed.v = [(p[0], end(p[2]) if p[1] > y(24.29) else p[1], p[2]) for p in shed.v]
    out.join(shed)
    out.join(sh.prism("yellow", [(-.9, 1.9), (.9, 1.9), (.7, 2.75), (-.7, 2.75)], y(6.0), y(9.7)))
    if detail() < 2:
        for (a, b, c), s0, s1 in (((1.05, .8, 2.78), 17.3, 24.3), ((.9, .7, 2.75), 6.0, 9.7)):       # angle iron on the shed edges
            for sg in (-1, 1):
                out.join(P.rod((sg*b, y(s0), c), (sg*b, end(c) if s1 > 24 else y(s1), c), .022, STEEL, 10))
                for s in (s0, s1) if s1 < 24 else (s0,):
                    out.join(P.rod((sg*a, y(s), 2.0 if a > 1 else 1.9), (sg*b, y(s), c), .022, STEEL, 10))
    if fine():
        slope = lambda sg, a, b, c, z0, z: sg*(a+(b-a)*(z-z0)/(c-z0))
        for s, c in ((18.3, W.CREAM), (20.6, W.ORANGE), (22.9, W.GREEN)):
            for sg in (-1, 1):
                if sg < 0 and s < 21:
                    continue
                out.join(W.hatch(.5, .8, c).moved(P.between((slope(sg, 1.05, .8, 2.78, 2.0, 2.52), y(s), 2.52), (slope(sg, 1.05, .8, 2.78, 2.0, 2.52)+sg*.952, y(s), 2.52+.305))))
    # turntable, winch house and boom
    out.join(P.lathe([(.74, 0), (.74, .05), (.66, .06), (.62, .08), (.62, .20), (0, .20)], "darkmetal", 48).at(0, y(8.0), 2.74))
    if fine():
        out.join(W.bolts(parts.round_about(.70, 20), .018, .016).at(0, y(8.0), 2.79))
    for x in (-.45, .45):
        out.join(cheek(.34, .41, .16, .08).at(x, y(8.0), 2.94))
        if fine():
            out.join(P.cyl(.10, .05, STEEL, 24, bevel=.006).turned("y", 90 if x > 0 else -90).at(x+np.sign(x)*.035, y(8.0), 3.35)).join(W.bolts([(x+np.sign(x)*.11, y(8.0+e), 2.94) for e in (-.26, 0, .26)], .018, .014)).join(P.box(.20, .70, .02, YELLOW, .003, (x+np.sign(x)*.06, y(8.0), 2.948)))
    out.join(sh.box("orange", .7, .9, .56, (0, y(6.85), 3.03)))
    if detail() < 2:
        out.join(W.winch(.5, .20).at(0, y(6.85), 3.31))
    if fine():
        for sg in (-1, 1):
            out.join(W.hatch(.32, .5, W.CREAM).turned("z", -90*sg).turned("y", 90*sg).at(sg*.35, y(6.85), 3.03))
            out.join(W.pipes([(sg*.52, y(7.0), 2.75), (sg*.52, y(7.0), 3.0), (sg*.34, y(7.05), 3.18)], 1, .024, seed=sg+1))
    boom = ship.part("crane", (0, y(8.0), 3.35))
    boom.join(W.lattice((0, 0, 0), (0, 12.6, 0), .72, .6, 17, YELLOW, .042, .6, sides=9, plates=True))
    boom.join(P.rod((-.5, 0, 0), (.5, 0, 0), .08, DARK, 18))
    if detail() < 2:
        for x in (-.18, .18):
            boom.join(P.slab(P.rounded(.52, .46, .12), -.012, .012, YELLOW).moved(np.array([[0, 0, 1.0, x], [1, 0, 0, 12.66], [0, 1, 0, 0], [0, 0, 0, 1]])))
        boom.join(P.lathe([(0, -.05), (.20, -.05), (.20, -.04), (.16, 0), (.20, .04), (.20, .05), (0, .05)], STEEL, 32).turned("y", 90).at(0, 12.70, 0)).join(P.rod((-.23, 12.70, 0), (.23, 12.70, 0), .03, DARK, 14))
    if fine():
        rope = [(0, -.95, .22), (0, .6, .40), (0, 12.2, .28), (0, 12.68, .205), (0, 12.86, .12)]
        boom.join(P.tube(rope[1:], .012, STEEL, 8, .1)).join(P.cyl(.05, .30, STEEL, 16).turned("y", 90).at(-.15, .6, .36))
        for x in (-.15, .15):
            boom.join(P.box(.02, .14, .14, YELLOW, .003, (x, .6, .34)))
        boom.join(P.box(.34, .34, .26, pal(W.RUST), .02, (0, 1.6, .40))).join(W.hatch(.24, .2, W.CREAM).at(0, 1.6, .53))
    ship.moves(boom, "crane", turn=52, axis="x")
    if detail() < 2:                                         # crutch the boom lies in
        for x in (-.26, .26):
            out.join(P.tube([(x*1.9, y(19.4), 2.77), (x, y(19.4), 3.085), (x, y(19.4), 3.27)], .035, YELLOW, 12, .08)).join(W.flange(.035, YELLOW).at(x*1.9, y(19.4), 2.78))
        out.join(P.rod((-.27, y(19.4), 3.085), (.27, y(19.4), 3.085), .035, "rubber", 14))
    grab = ship.part("crane_grab", (0, y(20.65), 3.35), parent="crane")
    g = P.rod((0, 0, 0), (0, 0, -.25), .03, STEEL, 12).join(W.claw(.62).at(z=-.2))
    grab.join(g.turned("x", 90))                             # lies along the boom when stowed
    ship.moves(grab, "crane", turn=-142, axis="x")
    ship.mark("crane_grab", (0, y(8)+12.65*np.cos(np.radians(52)), 3.35+12.65*np.sin(np.radians(52))-1.3))
    ship.mark("cam_belly", (0, 2.0, -3.14))                   # the flight screen looks straight down from here
    # roof doors
    for h, sg, n, c in ((BAY[0], 1, "right", W.GREYP), (BAY[1], -1, "left", W.OCHRE)):
        edge = h[2] if sg > 0 else h[3]
        p = HULL.point(13.2, edge)
        d = ship.part("bay_top_"+n, p)
        back = [-e for e in p]
        d.join(HULL.patch(*h, "paint:"+c, skin.reg.uv, thick=.09, inner=pal(W.GREYP, .6), step=.3).at(*back))
        if fine():
            per = HULL.perimeter(13.2)
            a, b, q0, q1 = h[0]+.03, h[1]-.03, h[2]+.03/per, h[3]-.03/per
            g = Mesh()
            for e0, e1, f0, f1 in [(a, b, q0, q0+.12/per), (a, b, q1-.12/per, q1)]+[(s-.06, s+.06, q0+.13/per, q1-.13/per) for s in np.linspace(a+.07, b-.07, 5)]:
                g.join(skin.raised(e0, e1, f0, f1, pal(c, .55), .016, .20, .2, uv=False))
            d.join(g.at(*back))
            for s in np.linspace(h[0]+.6, h[1]-.6, 5):       # hinge knuckles on the hull
                e = HULL.point(s, edge, .02)
                out.join(P.cyl(.035, .30, STEEL, 16).turned("x", 90).at(e[0], e[1]+.15, e[2])).join(skin.on(P.box(.16, .24, .02, STEEL, .004), s, edge-sg*.10/per, .004))
        ship.moves(d, "bay_top", turn=sg*112, axis="y")
    # radiators, copper inside, that lift off the flanks
    for sg, n in ((1, "right"), (-1, "left")):
        q0, q1 = sorted((Q(14, 1.0, sg < 0), Q(14, 1.95, sg < 0)))
        p = HULL.point(13, q1 if sg > 0 else q0)
        d = ship.part("panel_"+n, p)
        back = [-c for c in p]
        sl, ql = list(np.linspace(9.6, 16.8, 13 if fine() else 2)), list(np.linspace(q0, q1, 8 if fine() else 2))
        d.join(HULL.skin(sl, ql, "paint:"+W.CREAM, skin.reg.uv, out=.075).at(*back)).join(HULL.skin(sl, ql, COPPER, None, out=.035).flipped().at(*back))
        if fine():
            ring = [(s, q0) for s in sl]+[(sl[-1], q) for q in ql[1:]]+[(s, q1) for s in sl[-2::-1]]+[(sl[0], q) for q in ql[-2::-1]]
            g = P.tube([HULL.point(*e, .055) for e in ring], .024, STEEL, 10)
            for s in np.linspace(9.75, 16.65, 24):           # heat pipes over the back, bent into the headers
                g.join(P.tube([HULL.point(s, q, .082) for q in np.linspace(q0, q1, 7)], .014, COPPER, 8))
            for q in (q0+(q1-q0)*.06, q1-(q1-q0)*.06):
                g.join(P.tube([HULL.point(s, q, .085) for s in np.linspace(9.66, 16.74, 9)], .030, STEEL, 12))
            d.join(g.at(*back))
            for s in (10.4, 13.2, 16.0):
                e = HULL.point(s, q1 if sg > 0 else q0, .035)
                out.join(P.cyl(.035, .24, STEEL, 16).turned("x", 90).at(e[0], e[1]+.12, e[2]+.02))
        ship.moves(d, "panels", turn=-sg*70, axis="y")
    if detail() < 2:                                         # tanks, tarpaulin, spare tyre, handrails
        out.join(W.flask(.36, 2.7, W.CREAM, 3).at(1.52, y(19.1), top(19.1, 1.52+.30)-.0))
        out.join(W.flask(.30, 2.0, W.ORANGE, 2).at(-1.50, y(22.3), top(22.3, 1.50+.25)))
        out.join(tarp(17.55, 20.35, -1.95, -1.08, .52, "#5E7F78"))
        out.join(skin.on(W.tyre(.42, .24, True), 16.95, .5+.072, -.01))
        for s0, s1 in ((3.2, 9.0), (21.0, 23.8)):            # handrail for people who work up here
            for sg in (1, -1):
                if sg < 0 and s0 > 9:
                    continue
                ss = np.linspace(s0, s1, max(3, round((s1-s0)/1.4)+1))
                x = 1.86 if s0 > 9 else 1.62
                r = [(sg*x, y(s), top(s, x)+.95) for s in ss]
                out.join(P.tube([(sg*x, y(s0), top(s0, x))]+r+[(sg*x, y(s1), top(s1, x))], .022, YELLOW, 12, .10)).join(P.tube([(e[0], e[1], e[2]-.45) for e in r], .015, YELLOW, 10))
                for e in r[1:-1]:
                    out.join(P.rod((e[0], e[1], e[2]-.96), e, .020, YELLOW, 10))
                if fine():
                    for e in r:
                        out.join(W.flange(.022, YELLOW).at(e[0], e[1], e[2]-.955))
    for sg, n in ((1, "right"), (-1, "left")):
        for s, z, e in ((31.5, -.95, "front"), (5.2, .75, "rear")):
            q = Q(s, z, sg < 0)
            p, nn = normal(s, q)
            ship.engine(f"engine_small_{e}_{n}", p, nn, .08, "small")
            if fine():
                out.join(skin.on(P.thruster_block(3, 2, .22, .08), s, q))


CHORD = (0, .012, .045, .12, .22, .34, .48, .64, .82, 1)


def wing(sh, tab, sg, donor, lead, seed, cut):
    """Closed wing from a table of (x, leading edge, trailing edge, thickness), plate by plate. cut: hinge line, metres in front of the trailing edge."""
    m = Mesh()
    fr = (CHORD, (0, .06, .3, .65, 1), (0, .35, 1))[detail()]
    X = [r[0] for r in tab]
    val = lambda x, k: float(np.interp(x, X, [r[k] for r in tab]))
    thick = lambda f: np.sqrt(max(0, 1-(1-min(f, .3)/.3)**2)) if f < .3 else 1-.58*((f-.3)/.7)**1.6

    def at(x, f, side, o=0.0):
        le, b = val(x, 1), val(x, 2)+cut
        return (sg*x, y(le+(b-le)*f), WZ+side*(val(x, 3)/2*thick(f)+o))
    xs = sorted({*X, *(np.arange(3.8, 12, 1.25) if fine() else ())})
    xs = [x for i, x in enumerate(xs) if not i or x in X or min(abs(x-e) for e in X) > .3]
    rng = np.random.default_rng(seed)
    cols, pr = zip(*W.DONORS[donor])
    pr = np.array(pr)/sum(pr)
    n = len(fr)-1
    cuts = {0, n} | ({3, 6} if len(fr) == len(CHORD) else set())
    r = sh.base
    for side in (1, -1):
        for i, (x0, x1) in enumerate(zip(xs, xs[1:])):
            rows = sorted(cuts | ({int(rng.integers(4, 9))} if len(cuts) > 2 else set()))
            for g0, g1 in zip(rows, rows[1:]):
                c = lead if g0 == 0 else W.shade(cols[rng.choice(len(cols), p=pr)], rng.normal(0, .035))
                mat = "paint:"+c if side > 0 else "tile"
                u0, v0 = rng.uniform(0, .5), rng.uniform(0, 1.0)
                for k in range(g0, g1):
                    p = [(x0, fr[k]), (x1, fr[k]), (x1, fr[k+1]), (x0, fr[k+1])]
                    v = [at(a, f, side) for a, f in p]
                    uv = [r.uv(u0+min(4.4, abs(e[1]-v[0][1])*.5), v0+(a-x0)*.8) for (a, _), e in zip(p, v)] if side > 0 else [(e[1]/1.6, e[0]/1.6) for e in v]
                    if (side > 0) == (sg > 0):
                        v, uv = v[::-1], uv[::-1]
                    m.add(v, [(0, 1, 2, 3)], mat, [uv], smooth=True)
                if fine() and g0 and side > 0:               # weld along the span
                    e = .010/(val(x0, 1)-val(x0, 2))
                    row = [(at(x, fr[g0]-e, side, -.002), at(x, fr[g0], side, .0045), at(x, fr[g0]+e, side, -.002)) for x in (x0, x1)]
                    m.join(W.bead(row if sg > 0 else [q[::-1] for q in row]))
            if fine() and i and side > 0:                    # and across it, with a row of rivets on either side
                row = [(at(x0-.010, f, side, -.002), at(x0, f, side, .0045), at(x0+.010, f, side, -.002)) for f in fr[1:]]
                m.join(W.bead(row if sg < 0 else [q[::-1] for q in row]))
                if i % 2:
                    for f in np.linspace(.06, .97, 22):
                        for d in (-.045, .045):
                            m.join(W.rivet(.013, .008).at(*at(x0+d, float(f), side)))
    for x0, x1 in zip(xs, xs[1:]):                           # rear spar
        v = [at(x0, 1, 1), at(x1, 1, 1), at(x1, 1, -1), at(x0, 1, -1)]
        m.add(v if sg < 0 else v[::-1], [(0, 1, 2, 3)], DARK)
    e = X[-1]
    v = [at(e, f, 1) for f in fr]+[at(e, f, -1) for f in fr[:0:-1]]
    return m.add(v if sg < 0 else v[::-1], [tuple(range(len(v)))], STEEL)


def wings(ship, sh):
    out, CUT = ship.outside, 1.5
    for tab, sg, donor, lead, n in ((WING_R, 1, "cream", W.ORANGE, "right"), (WING_L, -1, "slate", W.SLATE, "left")):
        out.join(wing(sh, tab, sg, donor, lead, 41+sg, CUT))
        xs, te, t = [r[0] for r in tab], [r[2] for r in tab], [r[3] for r in tab]
        r = sh.base
        for k, (a, b) in enumerate(((2.05, 3.1), (3.2, 7.4), (7.5, 11.8), (11.9, 12.5))):
            pts = [(x, float(np.interp(x, xs, te)), float(np.interp(x, xs, t))*.42) for x in (a, b)]
            p = (0, 0, 0) if k in (0, 3) else (sg*(a+b)/2, y((pts[0][1]+pts[1][1])/2+CUT), WZ)
            m, v = Mesh(), []
            for x, s, h in pts:
                v += [(sg*x, y(s+CUT-.03), WZ+h/2), (sg*x, y(s), WZ), (sg*x, y(s+CUT-.03), WZ-h/2)]
            f = [(0, 1, 4, 3), (1, 2, 5, 4), (2, 0, 3, 5), (0, 2, 1), (3, 4, 5)]
            f = f if sg < 0 else [q[::-1] for q in f]
            c = "paint:"+((W.CREAM, W.GREYP, W.CREAM, W.GREYP) if sg > 0 else (W.SLATE, W.ORANGE, W.SLATE, W.SLATE))[k]
            m.add(v, f, c, [[r.uv(.2+v[i][1]-y(3), abs(v[i][0])*.30) for i in q] for q in f])
            if fine():                                       # ribs pressed into the top, a rolled edge
                m.join(P.rod(v[1], v[4], .016, STEEL, 10))
                for x in np.linspace(a+.12, b-.12, max(2, round((b-a)/.7))):
                    s, h = float(np.interp(x, [a, b], [pts[0][1], pts[1][1]])), float(np.interp(x, [a, b], [pts[0][2], pts[1][2]]))
                    m.join(P.rod((sg*x, y(s+CUT-.10), WZ+h/2*.96), (sg*x, y(s+.08), WZ+h/2*.05), .013, STEEL, 8))
            m = m.at(*[-e for e in p])
            if k in (0, 3):
                out.join(m)
                continue
            flap = ship.part(f"flap_{n}_{'in' if k == 1 else 'out'}", p)
            flap.join(m)
            d = np.array([sg*(pts[1][0]-pts[0][0]), pts[1][1]-pts[0][1], 0])*sg
            ship.moves(flap, f"flap_{n}", turn=-26, axis=tuple(d))
            if fine():                                       # hinge arms and jacks under the joint
                for x in np.linspace(a+.4, b-.4, 3):
                    s, h = float(np.interp(x, xs, te))+CUT, float(np.interp(x, xs, t))*.21
                    out.join(P.slab([(-.50, -.02), (-.10, -.13), (.55, -.03), (.60, .03), (-.50, .03)], -.03, .03, DARK).moved(np.array([[0, 0, sg, sg*x], [1.0, 0, 0, y(s)], [0, 1, 0, WZ-h], [0, 0, 0, 1]])))
                    out.join(P.cyl(.035, .10, STEEL, 14).turned("y", 90).at(sg*x-.05, y(s), WZ-h-.07))
    if detail() < 2:                                         # struts, walkway, lettering
        for sg in (1, -1):
            tab = WING_R if sg > 0 else WING_L
            zt = lambda x, s: WZ+float(np.interp(x, [r[0] for r in tab], [r[3] for r in tab]))*.46
            for s in (8.4, 14.5):
                w = HULL.half_width(s, .15)
                a, b = (sg*(w-.03), y(s), .15), (sg*6.2, y(s-1), zt(6.2, s-1)-.03)
                out.join(P.rod(a, b, .07, YELLOW, 16))
                if fine():
                    out.join(W.cuff((sg*(w+.03), y(s), .15), b, .07)).join(P.box(.44, .30, .03, YELLOW, .006, (sg*6.16, y(s-1), zt(6.2, 0)+.012))).join(P.slab([(-.16, 0), (.16, 0), (.05, .24), (-.05, .24)], -.012, .012, YELLOW).moved(np.array([[1.0, 0, 0, sg*6.1], [0, 0, 1, y(s-1)], [0, 1, 0, zt(6.2, 0)+.02], [0, 0, 0, 1]])))
                    out.join(W.bolts([(sg*6.16+u*.17, y(s-1)+v*.10, zt(6.2, 0)+.027) for u in (-1, 1) for v in (-1, 1)], .016, .014))
        z = WZ+.345
        out.join(P.box(.62, 9.5, .035, "grate", 0, (3.05, y(13.5), z)))
        for x in (2.745, 3.355):
            out.join(P.box(.03, 9.5, .07, YELLOW, .004, (x, y(13.5), z)))
        for s in np.linspace(9.0, 18.0, 7):
            out.join(P.box(.04, .04, .16, YELLOW, 0, (3.34, y(s), z-.09)))
        rl = [(3.36, y(s), z+.95) for s in np.linspace(8.8, 18.2, 7)]
        out.join(P.tube([(3.36, y(8.8), z)]+rl+[(3.36, y(18.2), z)], .02, YELLOW, 12, .1)).join(P.tube([(a, b, c-.45) for a, b, c in rl], .014, YELLOW, 10))
        for q in rl[1:-1]:
            out.join(P.rod((q[0], q[1], z), q, .018, YELLOW, 10))
    if fine():
        for sg, text, x, s, c in ((1, "WALK HERE", 4.45, 10.5, W.RUST), (-1, "NOT THIS", 5.6, 10.4, W.CREAM)):          # on the top skin, read from the hull
            tab = WING_R if sg > 0 else WING_L
            g = W.brushed(text, .7, pal(c, .5), .44, 4, .13, False, .12).turned("z", 90 if sg > 0 else -90)
            X, le, te, t = ([r[i] for r in tab] for i in range(4))

            def lay(p):
                a, q = abs(p[0]), p[1]+17
                l, b, h = (float(np.interp(a, X, k)) for k in (le, te, t))
                f = (l-q)/(l-b-CUT)
                return WZ+h/2*(1-.58*((max(f, .3)-.3)/.7)**1.6)+.006
            g = g.at(sg*x, y(s), 0)
            g.v = [(p[0], p[1], p[2]+lay(p)) for p in g.v]
            out.join(g)
    # one winglet, blue; the other side makes do with a plate
    b = [(12.42, 6.95), (12.42, 4.0)]
    t = [(13.25-.76, 4.9), (13.25-.76, 3.3)]
    for flip in (1, -1):
        o = .06*flip
        q = [(b[0][0]+o, y(b[0][1]), WZ), (b[1][0]+o, y(b[1][1]), WZ), (t[1][0]+o*.4, y(t[1][1]), WZ+2.6), (t[0][0]+o*.4, y(t[0][1]), WZ+2.6)]
        out.join(sh.quad("blue", *(q[::-1] if flip > 0 else q)))
    out.join(P.tube([(12.42, y(6.95), WZ-.1), (12.49, y(4.9), WZ+2.6), (12.49, y(3.3), WZ+2.6), (12.42, y(4.0), WZ-.1)], .062, STEEL, 14, .12))
    out.join(sh.box("cream", .1, 2.2, .8, (-12.44, y(5.3), WZ-.1)))
    if fine():
        for s in (4.5, 5.6, 6.5):                            # brackets that hold it to the tip rib
            for sg in (1, -1):
                out.join(P.slab([(0, 0), (.30, 0), (0, .34)], -.012, .012, STEEL).moved(np.array([[-sg, 0, 0, sg*(12.36 if sg > 0 else 12.39)], [0, 0, 1.0, y(s)], [0, 1, 0, WZ+.05], [0, 0, 0, 1]])))
        out.join(P.nav_light("lightgreen").turned("y", 90).at(12.50, y(6.0), WZ+.1)).join(P.nav_light("lightred").turned("y", -90).at(-12.49, y(6.0), WZ+.15))
    ship.lamp("light_nav_right", (12.6, y(6), WZ), "#54F08A", .5, 6, "nav")
    ship.lamp("light_nav_left", (-12.6, y(6), WZ+.15), "#FF3A26", .5, 6, "nav")


def tail(ship, sh):
    out = ship.outside
    P0, P1, P2, P3 = (8.6, 1.95), (4.5, 1.95), (3.75, 5.85), (4.7, 5.85)     # fixed part: front foot, hinge foot, hinge top, front top
    H = [(4.356, 2.33), (2.35, 2.43), (2.45, 5.75), (3.68, 5.85)]           # its foot clears the steel hoop round the hull
    fin = [(P0, .06), (P1, .2), (P2, .09), (P3, .04)]
    p3 = lambda e, w: (w, y(e[0]), e[1])
    for sg in (1, -1):
        v = [p3(e, sg*w) for e, w in fin]
        out.join(sh.quad("green", *(v if sg < 0 else [v[1], v[0], v[3], v[2]])))
    out.add([p3(P1, -.2), p3(P1, .2), p3(P2, .09), p3(P2, -.09)], [(0, 1, 2, 3)], DARK)      # hinge post
    out.join(P.rod((0, y(8.6), 1.95), (0, y(4.7), 5.85), .07, STEEL, 16)).join(P.tube([(0, y(4.75), 5.80), (0, y(4.68), 5.87), (0, y(3.72), 5.87)], .09, STEEL, 16, .05))
    piv = (0, y(4.4), 2.1)
    rud = ship.part("rudder_main", piv)
    m, ws = Mesh(), (.16, .02, .02, .08)
    for sg in (1, -1):
        v = [p3(e, sg*w) for e, w in zip(H, ws)]
        m.join(sh.quad("green", *(v if sg < 0 else [v[1], v[0], v[3], v[2]])))
    v = [p3(H[0], .16), p3(H[0], -.16), p3(H[3], -.08), p3(H[3], .08)]
    m.add(v, [(0, 1, 2, 3)], DARK)
    m.join(P.rod(p3(H[1], 0), p3(H[2], 0), .025, STEEL, 12)).join(P.rod(p3(H[0], 0), p3(H[1], 0), .03, STEEL, 12)).join(P.rod(p3(H[2], 0), p3(H[3], 0), .03, STEEL, 12))
    if fine():
        m.join(P.rod(p3(H[0], 0), p3(H[3], 0), .05, STEEL, 14))
    rud.join(m.at(*[-c for c in piv]))
    ship.moves(rud, "rudder_main", turn=24, axis=(0, y(3.68)-y(4.4), 3.75))
    if fine():
        for sg in (1, -1):                                   # the number on a cream board, both sides
            s, z = 5.75, 2.95
            half = lambda s_, z_: float(np.interp((z_-1.95)/3.9, [0, 1], [np.interp(s_, [4.5, 8.6], [.2, .06]), np.interp(s_, [3.75, 4.7], [.09, .04])]))
            d = np.array([sg*half(s, z), y(s), z])
            up, fw = np.array([sg*(half(s, z+.3)-half(s, z-.3)), 0, .6]), np.array([sg*(half(s+.3, z)-half(s-.3, z)), .6, 0])
            up, fw = up/np.linalg.norm(up), fw/np.linalg.norm(fw)
            r = fw if sg > 0 else -fw                        # reading direction
            f = np.eye(4)
            f[:3, 0], f[:3, 1], f[:3, 2], f[:3, 3] = r, up, np.cross(r, up), d+np.cross(r, up)*.003
            b = P.box(1.5, .92, .012, pal(W.CREAM, .6), .003, (0, 0, .006)).join(W.brushed("31", .72, pal("#4E5A3E", .5), .46, 2, .13, True, .2).at(z=.0155))
            for u in (-.69, .69):
                for w in (-.40, 0, .40):
                    b.join(W.rivet(.014, .009).at(u, w, .012))
            out.join(b, f)
        out.join(P.nav_light("lightred", .08).at(0, y(4.2), 5.955))
        for z in (2.9, 4.0, 5.1):
            s = 4.45-(z-1.95)*.192
            out.join(P.box(.42-(z-2.9)*.10, .10, .12, DARK, .02, (0, y(s+.10), z))).join(P.cyl(.05, .16, STEEL, 16).at(0, y(s-.03), z-.08))
        for sg in (-1, 1):                                   # braces from the shed to the fin
            out.join(P.rod((sg*.62, y(6.6), 2.74), (sg*.13, y(5.9), 3.70), .028, STEEL, 12)).join(W.flange(.028).at(sg*.62, y(6.6), 2.75))
    ship.lamp("light_tail", (0, y(4.2), 6.05), "#FF3A26", .5, 8, "nav")


def engines(ship, sh):
    out, z0 = ship.outside, .1
    b = parts.bell(1.35, 2.1, .4, 72) if detail() < 2 else P.bell(1.35, 2.1, .4, "darkmetal", 3)
    out.join(b, chain(T(0, y(0), z0), BACK))
    ship.engine("engine_main_1", (0, y(0), z0), (0, -1, 0), 1.35, thrust=.8)
    out.join(P.lathe([(.60, -.32), (.98, -.10), (1.02, .02), (1.02, .30), (1.30, .55)], COPPER, 48), chain(T(0, y(1.9), z0), BACK))
    for k, x, c in ((2, 1.45, COPPER), (3, -1.45, STEEL)):
        out.join(W.nozzle(.46, 1.0, .38, c), chain(T(x, y(.85), -1.25), BACK))
        out.join(P.lathe([(.18, -.02), (.30, .02), (.30, .60), (.36, .62), (.36, .70)], YELLOW, 32), chain(T(x, y(1.52), -1.25), BACK))
        ship.engine(f"engine_main_{k}", (x, y(.85), -1.25), (0, -1, 0), .46, thrust=.1)
        if fine():
            sg = np.sign(x)
            for a in (40, 160, 280):
                c_, s_ = np.cos(np.radians(a)), np.sin(np.radians(a))
                q = lambda r, s: (x+r*c_, y(s), -1.25+r*s_)
                out.join(P.tube([q(.33, 2.18), q(.42, 2.0), q(.40, 1.75), q(.24, 1.62)], .030, (COPPER, STEEL)[a == 160], 12, .10))
            out.join(W.bolts(parts.round_about(.33, 10), .016, .014), chain(T(x, y(2.14), -1.25), rot("x", 90)))
    if fine():
        out.join(P.lathe([(1.27, 0), (1.40, .0), (1.40, .05), (1.27, .06)][::-1], STEEL, 48), chain(T(0, y(2.2), z0), rot("x", 90))).join(W.bolts(parts.round_about(1.34, 24), .022, .018), chain(T(0, y(2.15), z0), rot("x", 90)))
        for a in range(0, 360, 45):                          # feed pipes from flanges in the bulkhead to the chamber
            c, s = np.cos(np.radians(a+20)), np.sin(np.radians(a+20))
            q = lambda r, t: (r*c, y(t), z0+r*s)
            out.join(P.tube([q(1.18, 2.20), q(1.22, 1.75), q(.86, 1.42), q(.58, 1.50)], .05, (STEEL, COPPER, pal(W.ORANGE))[a//45 % 3], 14, .22)).join(W.collar(.05).moved(P.between(q(.60, 1.495), q(.86, 1.42))))
        for x, z, w, h, c in ((-1.45, .55, .5, .7, W.OCHRE), (1.50, .50, .46, .6, W.GREEN), (0, -1.72, .9, .34, W.CREAM)):
            out.join(W._face(W.hatch(w, h, c)).at(x, y(2.2), z))
        for x in (-.62, .62):
            out.join(W._face(P.nav_light("lightred", .07)).at(x*1.3, y(2.2), -1.62))
        out.join(W._face(W.bolts([(p[0]*.94, p[2]*.94, 0) for p in (HULL.point(2.2, q) for q in np.arange(.02, 1, 1/36))], .020, .016)).at(0, y(2.2), 0))
    for i, (x, s) in enumerate(((2.52, 23.3), (-2.52, 23.3), (2.52, 10.7), (-2.52, 10.7))):
        sg, donor = np.sign(x), ("orange", "slate", "mixed", "yellow")[i]
        out.join(sh.box(donor, .95, 1.7, .66, (x*1.09, y(s), -2.0), skip="z"))        # stays under the cabin floor
        out.join(sh.box(donor, .5, 1.7, .36, (sg*2.97, y(s), -1.49), skip="z"))
        out.join(P.box(.93, 1.68, .03, DARK, 0, (x*1.09, y(s), WZ-.38)))
        out.join(W.nozzle(.46, .42, .4, (COPPER, "darkmetal")[i % 2], 38 if fine() else 20).at(x, y(s), -2.7))
        ship.engine(f"engine_lift_{i+1}", (x, y(s), -2.7), (0, 0, -1), .46, "lift")
        if fine():
            out.join(P.lathe([(.44, -.016), (.44, 0), (.28, 0)], STEEL, 40).at(x, y(s), WZ-.395)).join(W.bolts(parts.round_about(.40, 14), .014, .012).turned("x", 180).at(x, y(s), WZ-.3945))
            out.join(P.box(.40, 1.1, .03, STEEL, .006, (sg*2.97, y(s), -1.300)))
            for k in range(6):                               # louvres
                out.join(P.box(.34, .10, .010, DARK, 0).turned("x", 32).at(sg*2.97, y(s-.42+k*.17), -1.262))
            for x_ in (-.18, .18):
                out.join(P.box(.02, 1.06, .07, STEEL, .003, (sg*2.97+x_, y(s), -1.262)))
            out.join(W.hatch(.5, .7, (W.CREAM, W.ORANGE, W.GREEN, W.SLATE)[i]).turned("z", -90*sg).turned("y", 90*sg).at(x*1.09+sg*.475, y(s), -2.02))


def well(x0, x1, y0, y1, z0, z1):
    """Bay for a leg, open below: walls with frames, a pipe run along the top."""
    m = P.box(x1-x0, y1-y0, z1-z0, DARK).at((x0+x1)/2, (y0+y1)/2, (z0+z1)/2).flipped()
    m.f = [q for q in m.f if not all(m.v[i][2] < z0+.02 for i in q[0])]
    if fine():
        for t in np.linspace(y0+.12, y1-.12, max(3, round((y1-y0)/.6)+1)):
            m.join(P.tube([(x0+.02, t, z0+.03), (x0+.02, t, z1-.02), (x1-.02, t, z1-.02), (x1-.02, t, z0+.03)], .028, GREY, 10, .04))
        for k, c in enumerate((COPPER, STEEL, pal(W.ORANGE))):
            m.join(P.rod((x0+.09+k*.06, y0, z1-.07), (x0+.09+k*.06, y1, z1-.07), .016, c, 10))
    return m


def legs(ship, sh):
    out = ship.outside
    # nose leg in the hull
    for h, sg, n in ((NOSEWELL[0], 1, "right"), (NOSEWELL[1], -1, "left")):
        p = HULL.point(26.85, h[3] if sg > 0 else h[2])
        d = ship.part("gear_door_nose_"+n, p)
        back = [-c for c in p]
        d.join(HULL.patch(*h, "tile", HULL.tile_uv, thick=.05, step=.3).at(*back))
        if fine():
            w = HULL.point(26.85, QG)[0]
            for s in (25.6, 26.85, 28.1):                    # stiffeners and hinge arms inside
                q = [HULL.point(s, e, -.075) for e in np.linspace(h[2]+(.004 if sg > 0 else .002), h[3]-(.002 if sg > 0 else .004), 5)]
                d.join(P.tube(q, .026, GREY, 10).at(*back))
        ship.moves(d, "gear", turn=sg*-95, axis="y", end=.35)
    w = HULL.point(26.85, QG)[0]
    out.join(well(-w, w, y(25.35), y(28.35), -2.95, -1.75))
    leg = ship.part("gear_nose", (0, y(27.8), -2.5))
    leg.join(P.gear_leg(-GROUND-2.5, 2, .40, .22, .1, .46))
    ship.moves(leg, "gear", turn=-90, axis="x", start=.3, rest=1)
    ship.foot("gear_nose", (0, y(27.8), GROUND))
    if fine():                                               # bearings the leg turns in
        for sg in (-1, 1):
            out.join(P.box(.14, .26, .72, GREY, .015, (sg*.36, y(27.8), -2.13))).join(P.rod((sg*.25, y(27.8), -2.5), (sg*w, y(27.8), -2.5), .05, STEEL, 16))
    # main legs in pods under the wing
    for sg, n, c in ((1, "right", "green"), (-1, "left", "orange")):
        x = sg*2.94
        out.join(sh.box(c, 1.1, 3.7, .95, (x, y(8.0), -2.42), skip="z"))
        out.join(well(x-.5, x+.5, y(6.2), y(9.8), -2.89, -1.955))
        for k in (-1, 1):
            d = ship.part(f"gear_door_{n}_{'a' if k < 0 else 'b'}", (x+k*.55, y(8.0), -2.9))
            d.join(sh.box(c, .54, 3.68, .05, (-k*.275, 0, 0)))
            if fine():
                for t in (-1.4, 0, 1.4):
                    d.join(P.box(.44, .05, .035, GREY, .006, (-k*.27, t, .040))).join(P.cyl(.022, .16, STEEL, 12).turned("x", 90).at(0, t+.08, .030))
            ship.moves(d, "gear", turn=k*-95, axis="y", end=.35)
        if fine():
            for e in (-1, 1):
                out.join(P.box(.10, .28, .52, GREY, .012, (x+e*.42, y(9.3), -2.24))).join(P.rod((x+e*.30, y(9.3), -2.42), (x+e*.50, y(9.3), -2.42), .06, STEEL, 16))
            out.join(sh.box("yellow", .06, 1.4, .5, (x+sg*.58, y(7.6), -2.36))).join(W.hatch(.34, .5, W.CREAM).turned("z", -90*sg).turned("y", 90*sg).at(x+sg*.61, y(7.6), -2.36))
        leg = ship.part("gear_"+n, (x, y(9.3), -2.42))
        leg.join(P.gear_leg(-GROUND-2.42, 2, .44, .26, .13, .5))
        ship.moves(leg, "gear", turn=-90, axis="x", start=.3, rest=1)
        ship.foot("gear_"+n, (x, y(9.3), GROUND))


def entry(ship, hull, skin):
    """Side door that lifts, and a stair folded in two behind it."""
    s = 25.7
    h = HULL.point(s, DOOR[3])
    back = [-c for c in h]
    leaf = ship.part("door_entry", h)
    leaf.join(HULL.patch(*DOOR, "paint:"+W.ORANGE, hull.uv, thick=.08, step=.16).at(*back))
    if fine():
        a, b, c, d = DOOR
        p, g = HULL.perimeter(s), Mesh()
        for s0, s1, q0, q1 in ((a+.03, b-.03, c+.03/p, c+.09/p), (a+.03, b-.03, d-.09/p, d-.03/p), (a+.03, a+.09, c+.09/p, d-.09/p), (b-.09, b-.03, c+.09/p, d-.09/p), (a+.09, b-.09, (c+d)/2-.03/p, (c+d)/2+.03/p)):
            g.join(skin.raised(s0, s1, q0, q1, pal(W.CREAM, .55), .012, .17, uv=False))
        g.join(skin.on(W.porthole(.17, deep=.06), s, Q(s, .02))).join(skin.on(F.door_handle().turned("z", 180), s+.30, Q(s+.30, -.38))).join(skin.on(P.handle(.30, RED), s-.22, Q(s-.22, -.95)))
        g.join(skin.on(W.porthole(.17, inside=True).moved(np.diag([1.0, 1, -1, 1])), s, Q(s, .02), -.08))
        leaf.join(g.at(*back))
    ship.moves(leaf, "door_entry", turn=-100, axis="y", end=.4)
    x0, run = HULL.half_width(s, FLOOR)-.02, 3.1
    W.airstair(ship, "step_entry", (x0, y(s), FLOOR), GROUND, .80, run, "door_entry", parts=3)
    ship.door("door_entry", (x0, y(s), FLOOR), (1.0, 2.05), ("lobby", "outside"), airtight=True, seconds=4)
    ship.solid((x0+.2, y(s), FLOOR+1.05), (.12, 1.0, 2.1), door="door_entry")
    ship.solid((x0-.1, y(s), FLOOR-.06), (.4, 1.0, .12), kind="floor")
    ship.entry("entry", (x0+run+1, y(s), GROUND), "door_entry")
    # hangs from the hull beside the foot of the stair
    x, s, z = 2.55, 26.62, GROUND+1.62
    F.door_button(ship, "door_entry", (x, y(s), z), (1, 0, 0), YELLOW, .20)
    if fine():
        out, e = ship.outside, HULL.half_width(s, -2.35)
        for d in (-.07, .07):
            out.join(P.tube([(x-.22, y(s)+d, z+.20), (x-.22, y(s)+d, -2.5), (e-.02, y(s)+d, -2.35)], .022, YELLOW, 12, .06)).join(W.cuff((e, y(s)+d, -2.35), (x-.22, y(s)+d, -2.5), .022))
        out.join(P.tube([(x-.18, y(s), z+.12), (x-.18, y(s), -2.45), (e-.02, y(s), -2.25)], .012, BLACK, 8, .05))
