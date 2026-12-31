"""Everything outside: hull, wheelhouse, wings, tail, crane, engines, legs, doors."""
import numpy as np
from shipkit import Mesh, T, chain, detail, fine, prims as P, rot
from shipkit.mats import BLACK, COPPER, DARK, GREY, RED, STEEL, YELLOW, pal
from stray import patchwork as W
from .hull import (BAY, CABHOLE, DOOR, FLOOR, GROUND, HOLES, HULL, NOSEWELL, PORTS, Q, QB, QG, WING_L, WING_R, WZ, y)

# wheelhouse corners, starboard from the back round to the middle of the front: (x, s)
BASE = [(1.68, 24.0), (1.68, 27.4), (1.62, 30.2), (.98, 31.3)]
TOP = [(1.46, 24.4), (1.46, 27.4), (1.38, 29.6), (.78, 30.15)]
ZB, ZT = 2.1, 3.52


def normal(s, q):
    a, b = np.asarray(HULL.point(s, q)), np.asarray(HULL.point(s, q, 1.0))
    return a, b-a


def outside(ship, reg, sh):
    out, hull = ship.outside, reg["hull"]
    s_lines = HULL.lines((.6, 1.5, 3.4)[detail()], [e for h in HOLES for e in h[:2]] if detail() < 2 else [e for h in HOLES[:6] for e in h[:2]])
    q_lines = HULL.qlines((56, 28, 14)[detail()], ([e for h in HOLES for e in h[2:]] if detail() < 2 else [e for h in HOLES[:6] for e in h[2:]])+[.5])
    out.join(HULL.skin(s_lines, q_lines, "paint", hull.uv, holes=HOLES if detail() < 2 else HOLES[:6]))
    ring = [HULL.point(2.2, q) for q in q_lines[:-1]]
    out.add(ring, [tuple(range(len(ring)))], "darkmetal")
    out.join(HULL.jamb(*DOOR, .2, YELLOW))
    if detail() < 2:                                         # hoops where donors meet
        for s, m, r in ((4.4, STEEL, .05), (9.2, pal(W.RUST), .07), (17.2, STEEL, .06), (21.0, pal("#A8482F"), .07), (29.4, STEEL, .06), (32.3, STEEL, .11)):
            arcs = [(0, 1)] if not 24 < s < 30.2 else [(0, CABHOLE[2]-.01), (CABHOLE[3]+.01, 1)]
            for a, b in arcs:
                out.join(P.tube([HULL.point(s, q, .01) for q in np.linspace(a, b, 45 if fine() else 21)], r, m, 6))
        for h in PORTS:
            p, n = normal((h[0]+h[1])/2, (h[2]+h[3])/2)
            out.join(W.porthole(.29), W.P.between(p, p+n))
        out.join(P.lathe([(.62, -.3), (.6, .05), (.35, .22), (0, .26)], STEEL, 24), chain(T(0, y(34.86), -.25), rot("x", -90)))
        out.join(P.rod((.3, y(34.7), -.9), (.3, y(35.0), -.95), .03, DARK, 6))
    cab(ship, sh)
    spine(ship, sh, hull)
    wings(ship, reg, sh)
    tail(ship, sh)
    engines(ship, sh)
    legs(ship, reg, sh)
    entry(ship, hull)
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
    a, b, c, d = pt(BASE, 3, 1, ZB-.0), pt(BASE, 3, -1, ZB), pt(TOP, 3, -1, ZT), pt(TOP, 3, 1, ZT)
    out.join(sh.quad("orange", (a[0], a[1], 1.5), (b[0], b[1], 1.5), b, a))
    out.join(W.glazed(a, b, c, d, skin("yellow"), (.04, .04, .05, .1), "lining", 2, YELLOW, room=ship.inside))
    a, b, c, d = pt(BASE, 0, -1, 1.15), pt(BASE, 0, 1, 1.15), pt(TOP, 0, 1, ZT), pt(TOP, 0, -1, ZT)
    out.join(sh.quad("cream", a, b, c, d))
    roof = [pt(TOP, i, 1, ZT) for i in range(4)]+[pt(TOP, i, -1, ZT) for i in (3, 2, 1, 0)]
    r = sh.reg["cream"]
    out.add(roof, [tuple(range(8))], "paint", [r.uv(p[0]+1.5, p[1]-y(24.3)) for p in roof])
    if detail() < 2:                                         # roof lights, dish, radio mast, sun visor
        out.join(P.box(2.0, .1, .08, YELLOW, .01, (0, y(29.8), ZT+.06)))
        for x in (-.75, -.25, .25, .75):
            out.join(P.cyl(.12, .14, DARK, 14).turned("x", -90).at(x, y(29.78), ZT+.2))
            out.join(P.cyl(.1, .02, "light", 14).turned("x", -90).at(x, y(29.92), ZT+.2))
    if fine():
        dish = P.lathe([(.05, 0), (.32, .07), (.55, .22)], pal(W.CREAM, .5), 20)
        dish.join(P.lathe([(.05, .01), (.32, .08), (.55, .22)], GREY, 20).flipped()).join(P.rod((0, 0, 0), (0, 0, .4), .015, STEEL, 6))
        out.join(dish, chain(T(-.8, y(25.6), ZT+.45), rot("x", -50)))
        out.join(P.rod((-.8, y(25.6), ZT), (-.8, y(25.6), ZT+.45), .05, STEEL, 8))
        out.join(P.rod((.9, y(25.0), ZT), (.95, y(24.9), ZT+1.7), .014, STEEL, 5))
        out.join(P.box(.8, .6, .35, pal(W.GREEN), .04, (.5, y(26.3), ZT+.17))).join(P.box(.5, .4, .02, "grate", 0, (.5, y(26.3), ZT+.36)))
        for x in (-.4, .4):
            out.join(P.rod((x, y(31.2), 2.22), (x+.15, y(30.75), 2.88), .014, BLACK, 6))
        out.join(P.nav_light("lightamber", .08).at(0, y(27.6), ZT))
    ship.lamp("light_beacon", (0, y(27.6), ZT+.2), "#FFA23A", .8, 8, "nav")
    for k, x in enumerate((-.6, .6)):
        ship.lamp(f"light_landing_{k+1}", (x, y(30.0), ZT+.2), "#FFF4E0", 5, 120, "landing", (0, 1, -.35))


def spine(ship, sh, hull):
    """The crane along the back, the roof doors under it, and what is tied down behind the cab."""
    out = ship.outside
    out.join(sh.prism("mixed", [(-1.05, 2.0), (1.05, 2.0), (.8, 2.78), (-.8, 2.78)], y(17.3), y(24.3)))
    out.join(sh.prism("yellow", [(-.9, 1.9), (.9, 1.9), (.7, 2.75), (-.7, 2.75)], y(6.0), y(9.7)))
    for sg in (-1, 1):                                       # crane rails either side of the roof doors
        out.join(P.box(.14, 8.0, .2, YELLOW, .02, (sg*1.62, y(13.4), 2.1)))
    # turntable and boom
    out.join(P.cyl(.62, .2, "darkmetal", 24).at(0, y(8.0), 2.74))
    for x in (-.45, .45):
        out.join(P.box(.12, .8, .62, YELLOW, .02, (x, y(8.0), 3.2)))
    out.join(sh.box("orange", .7, .9, .6, (0, y(7.0), 3.05)))
    if detail() < 2:
        out.join(W.winch(.5, .22).at(0, y(6.95), 3.35))
    boom = ship.part("crane", (0, y(8.0), 3.35))
    boom.join(W.lattice((0, 0, 0), (0, 12.6, 0), .72, .6, 17, YELLOW, .042, .6))
    boom.join(P.rod((-.5, 0, 0), (.5, 0, 0), .08, DARK, 10)).join(P.cyl(.2, .4, STEEL, 16).turned("y", 90).at(-.2, 12.65, 0))
    if fine():
        boom.join(P.tube([(0, .1, .3), (0, 12.6, .24)], .015, STEEL, 5))
        boom.join(P.box(.34, .3, .3, pal(W.RUST), .03, (0, 1.6, .42)))
    ship.moves(boom, "crane", turn=52, axis="x")
    grab = ship.part("crane_grab", (0, y(20.65), 3.35), parent="crane")
    g = P.rod((0, 0, 0), (0, 0, -.25), .03, STEEL, 6).join(W.claw(.62).at(z=-.2))
    grab.join(g.turned("x", 90))                             # lies along the boom when stowed
    ship.moves(grab, "crane", turn=-142, axis="x")
    ship.mark("crane_grab", (0, y(8)+12.65*np.cos(np.radians(52)), 3.35+12.65*np.sin(np.radians(52))-1.3))
    # roof doors
    for h, sg, n in ((BAY[0], 1, "right"), (BAY[1], -1, "left")):
        edge = h[2] if sg > 0 else h[3]
        p = HULL.point(13.2, edge)
        d = ship.part("bay_top_"+n, p)
        d.join(HULL.patch(*h, "paint", hull.uv, thick=.09, step=.8).at(*[-c for c in p]))
        ship.moves(d, "bay_top", turn=sg*112, axis="y")
    # radiators, copper inside, that lift off the flanks
    for sg, n in ((1, "right"), (-1, "left")):
        q0, q1 = sorted((Q(14, 1.0, sg < 0), Q(14, 1.95, sg < 0)))
        p = HULL.point(13, q1 if sg > 0 else q0)
        d = ship.part("panel_"+n, p)
        sl, ql = list(np.linspace(9.6, 16.8, 5 if fine() else 2)), list(np.linspace(q0, q1, 4 if fine() else 2))
        uv = lambda s, q: hull.uv(s, q)
        d.join(HULL.skin(sl, ql, "paint", uv, out=.07).at(*[-c for c in p])).join(HULL.skin(sl, ql, COPPER, None, out=.03).flipped().at(*[-c for c in p]))
        ship.moves(d, "panels", turn=-sg*70, axis="y")
    if detail() < 2:                                         # tanks, tarpaulin, rope, spare tyre
        out.join(sh.drum("cream", [(.0, 0), (.3, .06), (.42, .25), (.42, 2.6), (.3, 2.8), (0, 2.85)], 20), chain(T(1.25, y(17.6), 2.45), rot("x", -90)))
        out.join(sh.drum("orange", [(0, 0), (.25, .05), (.34, .2), (.34, 1.9), (.25, 2.05), (0, 2.1)], 18), chain(T(-1.3, y(21.2), 2.4), rot("x", -90)))
        rng = np.random.default_rng(4)
        gx, gy = np.linspace(-1, 1, 9), np.linspace(18, 21, 11)
        v = [(x*1.35-.35, y(s), 2.35+(.95 if abs(x) < .8 and 18.1 < s < 20.9 else 0)*(1-.5*abs(x))*rng.uniform(.35, .62)) for s in gy for x in gx]
        f = [(j*9+i, j*9+i+1, (j+1)*9+i+1, (j+1)*9+i) for j in range(10) for i in range(8)]
        out.add(v, f, pal("#5E7F78", .95), smooth=True)
        for s in (18.7, 20.3):
            out.join(P.tube([(-1.7, y(s), 1.95), (-1.1, y(s), 2.88), (.4, y(s), 2.92), (1.1, y(s), 2.3)], .02, pal(W.OCHRE, .9), 5, .2))
        out.join(W.tyre(.45, .26).at(-1.25, y(16.95), 2.1))
        for s0, s1 in ((3.2, 9.4), (17.5, 23.8)):           # handrail for people who work up here
            out.join(P.rail([(1.75, y(s0), 2.75), (1.75, y((s0+s1)/2), 2.75), (1.75, y(s1), 2.75)], .02, YELLOW, floor=1.75))
    if fine():
        for s in np.arange(9.9, 16.8, 1.1):
            out.join(P.box(.2, .1, .06, DARK, .01, (1.62, y(s), 2.23))).join(P.box(.2, .1, .06, DARK, .01, (-1.62, y(s), 2.23)))
        for sg in (-1, 1):
            for s, z in ((31.5, -.95), (5.2, .75)):                            # small thrusters
                p, n = normal(s, Q(s, z, sg < 0))
                out.join(P.thruster_block(3, 2, .22, .08), W.P.between(p-n*.03, p+n))
    for sg, n in ((1, "right"), (-1, "left")):
        for s, z, e in ((31.5, -.95, "front"), (5.2, .75, "rear")):
            p, nn = normal(s, Q(s, z, sg < 0))
            ship.engine(f"engine_small_{e}_{n}", p, nn, .08, "small")


def wing(tab, sg, top, belly, cut=None, z=WZ):
    """Closed wing from a table. cut: hinge line, metres in front of the trailing edge."""
    m = Mesh()
    fr = (0, .06, .3, .65, 1) if detail() < 2 else (0, .35, 1)
    th = (0, .62, 1, .72, .12) if detail() < 2 else (0, 1, .1)
    for side in (1, -1):
        rows = []
        for x, le, te, t in tab:
            b = te+(cut or 0)
            row = []
            for f, h in zip(fr, th):
                s = le+(b-le)*f
                k = h if f < 1 or not cut else .42
                row.append((x, s, z+side*t/2*k))
            rows.append(row)
        reg = top if side > 0 else belly
        for r0, r1 in zip(rows, rows[1:]):
            for i in range(len(fr)-1):
                p = [r0[i], r1[i], r1[i+1], r0[i+1]]
                v = [(sg*a, y(s), c) for a, s, c in p]
                uv = [reg.uv(s, a) for a, s, _ in p]
                if (side > 0) == (sg > 0):
                    v, uv = v[::-1], uv[::-1]
                m.add(v, [(0, 1, 2, 3)], "paint", [uv], smooth=True)
        rows_ = rows
        if side > 0:
            topr = rows_
        else:
            for a, b in ((r, q) for r, q in zip(zip(topr, topr[1:]), zip(rows_, rows_[1:]))):      # rear face
                v = [(sg*p[0], y(p[1]), p[2]) for p in (a[0][-1], b[0][-1], b[1][-1], a[1][-1])]
                m.add(v if sg < 0 else v[::-1], [(0, 1, 2, 3)][:1], DARK)
            v = [(sg*p[0], y(p[1]), p[2]) for p in topr[-1]+rows_[-1][::-1][:-1]]                  # tip
            m.add(v if sg < 0 else v[::-1], [tuple(range(len(v)))], STEEL)
    return m


def wings(ship, reg, sh):
    out, CUT = ship.outside, 1.5
    for tab, sg, name, n in ((WING_R, 1, "wr", "right"), (WING_L, -1, "wl", "left")):
        out.join(wing(tab, sg, reg[name], reg["belly"], CUT))
        xs, te, t = [r[0] for r in tab], [r[2] for r in tab], [r[3] for r in tab]
        for k, (a, b) in enumerate(((2.05, 3.1), (3.2, 7.4), (7.5, 11.8), (11.9, 12.5))):
            pts = [(x, float(np.interp(x, xs, te)), float(np.interp(x, xs, t))*.42) for x in (a, b)]
            p = (0, 0, 0) if k in (0, 3) else (sg*(a+b)/2, y((pts[0][1]+pts[1][1])/2+CUT), WZ)
            m = Mesh()
            v = []
            for x, s, h in pts:
                v += [(sg*x, y(s+CUT-.03), WZ+h/2), (sg*x, y(s), WZ), (sg*x, y(s+CUT-.03), WZ-h/2)]
            f = [(0, 1, 4, 3), (1, 2, 5, 4), (2, 0, 3, 5), (0, 2, 1), (3, 4, 5)]
            f = f if sg < 0 else [q[::-1] for q in f]
            vv = lambda q: reg[name].uv(q[1]+17, abs(q[0]))
            m.add(v, f, "paint", [[vv(v[i]) for i in q] for q in f])
            m = m.at(*[-c for c in p])
            if k in (0, 3):
                out.join(m)
                continue
            flap = ship.part(f"flap_{n}_{'in' if k == 1 else 'out'}", p)
            flap.join(m)
            d = np.array([sg*(pts[1][0]-pts[0][0]), pts[1][1]-pts[0][1], 0])*sg
            ship.moves(flap, f"flap_{n}", turn=-26, axis=tuple(d))
            if fine():
                for x in np.linspace(a+.4, b-.4, 3):
                    out.join(P.box(.12, 1.1, .16, DARK, .03, (sg*x, y(float(np.interp(x, xs, te))+CUT+.2), WZ-.2)))
    if detail() < 2:                                         # struts, walkway, load straps
        for sg in (1, -1):
            for s in (8.4, 14.5):
                out.join(P.rod((sg*2.6, y(s), .15), (sg*6.2, y(s-1), WZ+.2), .07, YELLOW, 8))
        out.join(P.box(.62, 9.5, .03, "grate", 0, (3.05, y(13.5), WZ+.34)))
        out.join(P.rail([(3.6, y(9.2), -.75), (3.6, y(13), -.75), (3.6, y(17), -.75)], .02, YELLOW, floor=WZ+.2))
    # one winglet, blue; the other side makes do with a plate
    b = [(12.42, 6.95), (12.42, 4.0)]
    t = [(13.25-.76, 4.9), (13.25-.76, 3.3)]
    for flip in (1, -1):
        o = .06*flip
        q = [(b[0][0]+o, y(b[0][1]), WZ), (b[1][0]+o, y(b[1][1]), WZ), (t[1][0]+o*.4, y(t[1][1]), WZ+2.6), (t[0][0]+o*.4, y(t[0][1]), WZ+2.6)]
        out.join(sh.quad("blue", *(q[::-1] if flip > 0 else q)))
    out.join(P.rod((12.46, y(6.95), WZ), (12.49, y(4.9), WZ+2.6), .06, STEEL, 6)).join(P.rod((12.49, y(4.9), WZ+2.6), (12.49, y(3.3), WZ+2.6), .06, STEEL, 6))
    out.join(P.rod((12.46, y(4.0), WZ), (12.49, y(3.3), WZ+2.6), .06, STEEL, 6))
    out.join(sh.box("cream", .1, 2.2, .8, (-12.44, y(5.3), WZ-.1)))
    if fine():
        out.join(P.nav_light("lightgreen").turned("y", 90).at(12.5, y(6.0), WZ)).join(P.nav_light("lightred").turned("y", -90).at(-12.5, y(6.0), WZ+.15))
    ship.lamp("light_nav_right", (12.6, y(6), WZ), "#54F08A", .5, 6, "nav")
    ship.lamp("light_nav_left", (-12.6, y(6), WZ+.15), "#FF3A26", .5, 6, "nav")


def tail(ship, sh):
    out = ship.outside
    uv = lambda s, z, sg: sh.reg["green" if sg > 0 else "green_left"].uv(s-2.0, z-1.7)
    P0, P1, P2, P3 = (8.6, 1.95), (4.5, 1.95), (3.75, 5.85), (4.7, 5.85)     # fixed part: front foot, hinge foot, hinge top, front top
    H = [(4.4, 2.1), (2.35, 2.35), (2.45, 5.75), (3.68, 5.85)]
    for sg in (1, -1):
        q = [(P0, .06), (P1, .2), (P2, .09), (P3, .04)]
        v = [(sg*w, y(s), z) for (s, z), w in q]
        o = (0, 1, 2, 3) if sg < 0 else (3, 2, 1, 0)
        out.add([v[i] for i in o], [(0, 1, 2, 3)], "paint", [uv(*q[i][0], sg) for i in o])
    out.join(P.rod((0, y(8.6), 1.95), (0, y(4.7), 5.85), .07, STEEL, 8)).join(P.rod((0, y(4.72), 5.85), (0, y(3.7), 5.87), .09, STEEL, 8))
    piv = (0, y(4.4), 2.1)
    rud = ship.part("rudder_main", piv)
    m = Mesh()
    ws = (.16, .02, .02, .08)
    for sg in (1, -1):
        v = [(sg*w, y(s), z) for (s, z), w in zip(H, ws)]
        o = (0, 1, 2, 3) if sg < 0 else (3, 2, 1, 0)
        m.add([v[i] for i in o], [(0, 1, 2, 3)], "paint", [uv(*H[i], sg) for i in o])
    m.join(P.rod((0, y(H[1][0]), H[1][1]), (0, y(H[2][0]), H[2][1]), .025, STEEL, 6)).join(P.rod((0, y(H[0][0]), H[0][1]), (0, y(H[1][0]), H[1][1]), .03, STEEL, 6))
    rud.join(m.at(*[-c for c in piv]))
    ship.moves(rud, "rudder_main", turn=24, axis=(0, y(3.68)-y(4.4), 3.75))
    if fine():
        out.join(P.nav_light("lightred", .08).at(0, y(4.2), 5.92))
        for z in (2.9, 4.0, 5.1):
            out.join(P.box(.42-z*.05, .3, .1, DARK, .02, (0, y(4.6-(z-1.95)*.18), z)))
    ship.lamp("light_tail", (0, y(4.2), 6.05), "#FF3A26", .5, 8, "nav")


def engines(ship, sh):
    out = ship.outside
    back = rot("x", -90)
    out.join(P.bell(1.35, 2.1, .4, "darkmetal", 9, 44), chain(T(0, y(0), .1), back))
    ship.engine("engine_main_1", (0, y(0), .1), (0, -1, 0), 1.35, thrust=.8)
    out.join(P.cyl(1.0, .6, COPPER, 24, r2=1.25).moved(chain(T(0, y(1.9), .1), back)))
    for k, x, c in ((2, 1.45, COPPER), (3, -1.45, "bare")):
        out.join(P.bell(.46, 1.0, .38, c, 5, 28), chain(T(x, y(.85), -1.25), back))
        out.join(P.cyl(.3, .7, YELLOW, 14).moved(chain(T(x, y(1.8), -1.25), back)))
        ship.engine(f"engine_main_{k}", (x, y(.85), -1.25), (0, -1, 0), .46, thrust=.1)
    if fine():
        for a in range(0, 360, 45):
            c, s = np.cos(np.radians(a+20)), np.sin(np.radians(a+20))
            out.join(P.tube([(1.0*c, y(2.2), .1+1.0*s), (1.15*c, y(1.7), .1+1.15*s), (.72*c, y(1.3), .1+.72*s)], .05, (STEEL, COPPER, pal(W.ORANGE))[a//45 % 3], 7, .2))
    for i, (x, s) in enumerate(((2.52, 23.3), (-2.52, 23.3), (2.52, 10.7), (-2.52, 10.7))):
        sg, donor = np.sign(x), ("orange", "slate", "mixed", "yellow")[i]
        out.join(sh.box(donor, .95, 1.7, .66, (x*1.09, y(s), -2.0), skip="z"))        # stays under the cabin floor
        out.join(sh.box(donor, .5, 1.7, .36, (sg*2.97, y(s), -1.49), skip="z"))
        out.join(P.box(.95, 1.7, .03, DARK, 0, (x*1.09, y(s), WZ-.38)))
        out.join(P.bell(.46, .42, .4, (COPPER, "darkmetal")[i % 2], 3, 28).at(x, y(s), -2.7))
        ship.engine(f"engine_lift_{i+1}", (x, y(s), -2.7), (0, 0, -1), .46, "lift")
        if fine():
            out.join(P.box(.4, 1.1, .05, STEEL, .01, (sg*2.97, y(s), -1.29)))
            for k in range(4):
                out.join(P.box(.34, .05, .06, DARK, 0, (sg*2.97, y(s-.4+k*.27), -1.25)))


def well(x0, x1, y0, y1, z0, z1):
    """Dark box seen from inside and below."""
    return P.box(x1-x0, y1-y0, z1-z0, DARK).at((x0+x1)/2, (y0+y1)/2, (z0+z1)/2).flipped()


def legs(ship, reg, sh):
    out, hull = ship.outside, reg["hull"]
    # nose leg in the hull
    for h, sg, n in ((NOSEWELL[0], 1, "right"), (NOSEWELL[1], -1, "left")):
        p = HULL.point(26.85, h[3] if sg > 0 else h[2])
        d = ship.part("gear_door_nose_"+n, p)
        d.join(HULL.patch(*h, "paint", hull.uv, thick=.05).at(*[-c for c in p]))
        ship.moves(d, "gear", turn=sg*-95, axis="y", end=.35)
    w = HULL.point(26.85, QG)[0]
    m = well(-w, w, y(25.35), y(28.35), -2.95, -1.75)
    m.f = [q for q in m.f if not all(m.v[i][2] < -2.9 for i in q[0])]
    out.join(m)
    leg = ship.part("gear_nose", (0, y(27.8), -2.5))
    leg.join(P.gear_leg(-GROUND-2.5, 2, .40, .22, .1, .46))
    ship.moves(leg, "gear", turn=-90, axis="x", start=.3, rest=1)
    ship.foot("gear_nose", (0, y(27.8), GROUND))
    # main legs in pods under the wing
    for sg, n, c in ((1, "right", "green"), (-1, "left", "orange")):
        x = sg*2.94
        out.join(sh.box(c, 1.1, 3.7, .95, (x, y(8.0), -2.42), skip="z"))
        m = well(x-.5, x+.5, y(6.2), y(9.8), -2.89, -2.0)
        m.f = [q for q in m.f if not all(m.v[i][2] < -2.85 for i in q[0])]
        out.join(m)
        for k in (-1, 1):
            d = ship.part(f"gear_door_{n}_{'a' if k < 0 else 'b'}", (x+k*.55, y(8.0), -2.9))
            d.join(sh.box(c, .54, 3.68, .05, (-k*.275, 0, 0)))
            ship.moves(d, "gear", turn=k*-95, axis="y", end=.35)
        leg = ship.part("gear_"+n, (x, y(9.3), -2.42))
        leg.join(P.gear_leg(-GROUND-2.42, 2, .44, .26, .13, .5))
        ship.moves(leg, "gear", turn=-90, axis="x", start=.3, rest=1)
        ship.foot("gear_"+n, (x, y(9.3), GROUND))


def entry(ship, hull):
    """Side door that lifts, and a stair folded in two behind it."""
    out, s = ship.outside, 25.7
    h = HULL.point(s, DOOR[3])
    leaf = ship.part("door_entry", h)
    leaf.join(HULL.patch(*DOOR, "paint", hull.uv, thick=.08).at(*[-c for c in h]))
    if fine():
        p, n = normal(s, Q(s, .05))
        leaf.join(W.porthole(.16).moved(W.P.between(p-h, p-h+n)))
        p, n = normal(s, Q(s, -.6))
        leaf.join(P.lathe([(.16, 0), (.18, .03), (.16, .06)], RED, 16).moved(W.P.between(p-h, p-h+n)))
    ship.moves(leaf, "door_entry", turn=-100, axis="y", end=.4)
    x0, w, run = HULL.half_width(s, FLOOR)-.02, .8, 2.7
    rise = FLOOR-GROUND
    ang = 180-np.degrees(np.arctan2(run, rise))
    up = ship.part("step_entry", (x0, y(s), FLOOR))
    up.join(P.steps(rise/2, run/2, w, 7, rails=False).at(0, -run/2, -rise/2).turned("z", 90))
    ship.moves(up, "door_entry", turn=ang, axis="y", start=.35, end=.8, rest=1)
    lo = ship.part("step_entry_lower", (x0+run/2, y(s), FLOOR-rise/2), parent="step_entry")
    lo.join(P.steps(rise/2, run/2, w, 7, rails=False).at(0, -run/2, -rise/2).turned("z", 90))
    ship.moves(lo, "door_entry", turn=180, axis="y", start=.6, end=1, rest=1)
    if fine():
        for part in (up, lo):
            for k in (-1, 1):
                part.join(P.tube([(.02, k*w/2, 0), (.02, k*w/2, .85), (run/2-.02, k*w/2, .85-rise/2), (run/2-.02, k*w/2, -rise/2)], .016, YELLOW, 6, .05))
    for i in range(14):
        ship.solid((x0+run*(14-i-.5)/14, y(s), GROUND+rise*(i+1)/14-.03), (run/14*1.05, w, .06), kind="ramp", door="door_entry", when="open")
    ship.door("door_entry", (x0, y(s), FLOOR), (1.0, 2.05), ("lobby", "outside"), airtight=True, seconds=4)
    ship.solid((x0+.2, y(s), FLOOR+1.05), (.12, 1.0, 2.1), door="door_entry")
    ship.solid((x0-.1, y(s), FLOOR-.06), (.4, 1.0, .12), kind="floor")
    ship.entry("entry", (x0+run+1, y(s), GROUND), "door_entry")
