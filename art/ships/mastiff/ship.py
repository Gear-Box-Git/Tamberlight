"""Ostrell Mastiff, 34 m gunship. The Stoat's big brother: no wings, four armoured corner blocks.

A faceted wedge carries the crew. Each corner block holds a lift rocket, a leg that telescopes and a
standing slab of armour. You walk up the belly ramp into the missile room, climb to the ready room, go
forward to the bridge and cockpit, or aft to the gallery over the engine bay.
Engines and feet follow data/ships/mastiff.ron; rooms, seats, guns and parts follow data/systems/mastiff.ron.
"""
import functools
import math
import numpy as np
from shipkit import Atlas, Mesh, T, chain, detail, fine, parts as K, prims as P, rooms, rot
from shipkit.mats import STEEL, pal
from shipkit.mesh import set_round
from fry.grown import slim
from stoat import airframe as A, ostrell as O

LENGTH, ORIGIN, GROUND = 34.0, 17.0, -5.7
LOW, LOWC, UP, UPC = -2.5, -.3, .1, 2.3                      # floor and ceiling of the two decks
PX = 88
# y, half width, belly, roof, chine, roof share
ROWS = [(-17, 3.75, -1.9, 1.95, 0, .50), (-14, 4.0, -2.8, 2.75, 0, .46), (-4, 4.1, -3.0, 2.9, 0, .44), (4, 4.0, -3.0, 2.9, 0, .44),
        (10, 3.25, -2.92, 2.7, -.05, .44), (13, 2.35, -2.5, 1.55, -.3, .50), (15.4, 1.45, -1.95, .75, -.5, .50), (17, .45, -1.15, -.25, -.65, .45)]
HULL = O.Facet([(y+ORIGIN, O.section(w, b, t, c, roof=r)) for y, w, b, t, c, r in ROWS], ORIGIN, 3)
S = lambda y: y+ORIGIN

RAMP = (5.5, 10.2)                                            # belly opening, y
STAIR = (1.8, 4.6, .92, 1.88)                                 # hole in the ready room floor: y0, y1, x0, x1
_q = HULL.cq(1)*.8/abs(HULL.point(S(RAMP[1]), HULL.cq(1))[0])
BELLY = [(S(RAMP[0]), S(RAMP[1]), 0, _q), (S(RAMP[0]), S(RAMP[1]), 1-_q, 1)]
GLASS = (S(10.8), S(14.7), HULL.cq(4), HULL.cq(4, True))
CANOPY = [(10.8, 11.15, .80), (12.5, 12.6, .78), (14.7, 13.35, .60)]

# corner blocks: y range and outer x
BLOCKS = {"bow": (4.4, 12.0, 8.5), "quarter": (-12.2, -4.3, 9.15)}
LEVELS = [(-3.25, .45), (-1.5, 0), (.35, 0), (1.75, .95)]       # height, how far that ring is drawn in


class Sheet:
    """The atlas: hull, and cards of ready-weathered plate for the blocks."""

    def __init__(self, plating):
        per = HULL.perimeter(HULL.st[3])
        self.at = Atlas(4096, 4096, O.LIGHT, .54, 21)
        self.at.px_per_m = PX
        h, dark = HULL, HULL.cq(2)
        self.reg = r = self.at.region(int(LENGTH*PX), int(per*PX), (0, LENGTH), (0, 1))
        plating.paint(r, dark)
        r.streaks(.5, dark, LENGTH*.9, 1-dark, 260, .8, "#2E2D2A", .15)
        r.streaks(.5, 0, LENGTH*.9, dark, 80, .8, "#8A8782", .10)
        r.rect(0, 0, 1.3, 1, "#1F1E1D", alpha=.38)
        r.rect(1.3, 0, 2.6, 1, "#1F1E1D", alpha=.15)
        r.chips(0, dark, LENGTH, 1-dark, 500)
        self.cards = {"light": [], "mid": [], "dark": []}
        rng = np.random.default_rng(4)
        for i in range(30):
            c = self.at.region(196, 150, (0, 2.2), (0, 1.7))
            kind = "light" if i < 16 else "mid" if i < 23 else "dark"
            col = {"light": O.LIGHT, "mid": O.MID, "dark": O.BELLY}[kind]
            c.fill(col, rough=float(rng.uniform(.46, .62)), metal=.15)
            t = float(rng.normal(0, .05))
            c.fill("#FFFFFF" if t > 0 else "#000000", alpha=min(.1, abs(t)))
            c.streaks(.05, .5, 2.15, 1.65, 9, .7, "#2E2D2A", .2, along="b")
            c.rect(0, 0, 2.2, .14, "#2A2A28", alpha=.22)
            c.chips(0, 0, 2.2, 1.7, 14)
            self.cards[kind].append(c)
        self.rng = np.random.default_rng(9)

    def uv(self, kind):
        c = self.cards[kind][int(self.rng.integers(len(self.cards[kind])))]
        return [c.uv(a, b) for a, b in ((c.a[0], c.b[0]), (c.a[1], c.b[0]), (c.a[1], c.b[1]), (c.a[0], c.b[1]))]


@functools.cache
def plan():
    lower, upper = (HULL.cq(1)+HULL.cq(2))/2, (HULL.cq(2)+HULL.cq(3))/2
    pl = O.Plating(HULL, 0, LENGTH, [lower, upper, HULL.cq(1)*.52], (1.2, 2.9), BELLY+[GLASS], seed=12, tooth=.34, saw=.3, square_ends=True)
    return pl, Sheet(pl)


def clad(m, base, quad, nu, nv, sheet, kind, lift=.05, gap=.02, odd=.24):
    """Cover a flat four-cornered face (counter-clockwise from outside, bottom edge first) with armour plates."""
    p = [np.asarray(q, float) for q in quad]
    if detail() == 2:
        nu = nv = 1
    if fine():
        base.add(p, [(0, 1, 2, 3)], O.DARK)
    at = lambda u, v: (p[0]*(1-u)+p[1]*u)*(1-v)+(p[3]*(1-u)+p[2]*u)*v
    for i in range(nu):
        for j in range(nv):
            a, b, c, d = i/nu, (i+1)/nu, j/nv, (j+1)/nv
            q = [at(a, c), at(b, c), at(b, d), at(a, d)]
            k = "mid" if kind == "light" and sheet.rng.random() < odd else kind
            us = sheet.uv(k)
            if fine():
                m.join(O.slab4(q, lift, gap, "paint", us))
                n = np.cross(q[1]-q[0], q[3]-q[0])
                n /= np.linalg.norm(n)
                head = P.lathe([(.017, 0), (.015, .011)], O.BLACK if kind == "dark" else STEEL, 6, cap1=True, smooth=False)
                for side in range(4):                          # bolts along every edge
                    e0, e1 = q[side], q[(side+1) % 4]
                    d, inn = (e1-e0)/np.linalg.norm(e1-e0), np.cross(n, (e1-e0)/np.linalg.norm(e1-e0))
                    L = np.linalg.norm(e1-e0)
                    for t in np.linspace(.13, L-.13, max(2, round(L/.95)))[:-1]:
                        m.join(O.aim(head, e0+d*t+inn*.09+n*(lift+.001), n))
            else:
                m.add(q, [(0, 1, 2, 3)], "paint", us)


def mirrored(side, m):
    return m if side > 0 else m.mirrored()


def corner_block(ship, sheet, parts, where, side):
    """One armoured corner: lift rocket, telescoping leg, heat panel on top, standing slab outside."""
    y0, y1, x1 = BLOCKS[where]
    tag = f"{'front' if where == 'bow' else 'rear'}_{'right' if side > 0 else 'left'}"
    m, base = Mesh(), Mesh()
    in0, in1 = (HULL.half_width(S(y), 0)-.05 for y in (y0, y1))
    cut = 1.15
    def ring(z, d):
        a, b, x = y0+d, y1-d, x1-d
        ia, ib = (np.interp(y, (y0, y1), (in0, in1)) for y in (a, b))
        f = 1.7 if where == "bow" else 1.0                     # the bow corners are cut back harder
        out = [(ia, a, z), (x-cut, a, z), (x, a+cut, z), (x, b-cut*f, z), (x-cut*f, b, z)]
        if where == "bow":                                     # notch the inner corner so the cheek guns can swing
            c = b-2.5
            return out+[(4.75, b, z), (HULL.half_width(S(c), 0)-.05, c, z)]
        return out+[(ib, b, z)]
    rs = [ring(*l) for l in LEVELS]
    grid = {0: 2, 1: 1, 2: 3, 3: 1, 4: 1 if where == "bow" else 2, 5: 1}
    for k in range(3):
        for e in range(len(rs[0])-1):
            quad = [rs[k][e], rs[k][e+1], rs[k+1][e+1], rs[k+1][e]]
            clad(m, base, quad, grid[e], 1, sheet, "dark" if k == 0 else "light")
    base.add(rs[0], [tuple(range(len(rs[0])))[::-1]], O.DARK)
    base.add(rs[-1], [tuple(range(len(rs[0])))], O.DGREY)
    for lo, hi in zip(rs, rs[1:]):                              # the side that looks at the hull
        base.add([lo[-1], lo[0], hi[0], hi[-1]], [(0, 1, 2, 3)], O.DARK)
    top = rs[-1]
    group = f"plate_{'right' if side > 0 else 'left'}_{where}"
    # standing slab: lower half upright, upper half leaning in, on four struts
    X, t = x1+.72, .30
    a, b = y0+.7, y1-(1.5 if where == "bow" else .7)
    a_slab = a
    rows = [(X, a+.5, b-.5, -2.75), (X, a, b, -1.9), (X, a, b, -.1), (X-.55, a+.9, b-.9, 1.35)]
    for (xa, a0, b0, za), (xb, a1, b1, zb) in zip(rows, rows[1:]):
        big = zb-za > 1.7
        clad(m, base, [(xa, a0, za), (xa, b0, za), (xb, b1, zb), (xb, a1, zb)], 3 if fine() else 1, 1, sheet, "light", .05, .02, .25)
    front = [(x, a0, z) for x, a0, _, z in rows]+[(x, b0, z) for x, _, b0, z in rows][::-1]
    back = [(x-t, y, z) for x, y, z in front]
    n = len(front)
    slab = Mesh().add(front+back, [(k, n+k, n+(k+1) % n, (k+1) % n) for k in range(n)], O.DGREY)
    for i, j in ((0, 1), (1, 2), (2, 3)):
        slab.add([back[k] for k in (i, j, n-1-j, n-1-i)], [(0, 1, 2, 3)], O.DARK)
    # big number across the middle of the slab
    if fine():
        num = K.letters("34", 1.35, pal("#E4E6E4", .55))
        ship.outside.join(O.lay(num, (side*(X+.0545), (a+b)/2, -1.0), (side, 0, 0), (0, 0, 1)))
    if detail() < 2:
        for y in (a+1.2, b-1.2):
            for z in (-1.7, -.5):
                slab.join(O.beam((x1-.1, y, z), (X-t+.02, y, z), .16, O.YELLOW if fine() else O.DGREY))
    m.join(slab)
    parts[group].join(mirrored(side, m))

    # lift rocket and its doors
    x, y = 5.4, 6.12 if where == "bow" else -6.12
    z0, s = LEVELS[0][0], 1 if where == "bow" else -1
    lift = [(x-.80, y-.80), (x+.80, y-.80), (x+.80, y+.80), (x-.80, y+.80)]
    # leg: slides straight up until its foot closes the well. The outer end corner is cut back like the block's
    lx, ly = 6.3, 10.2*s
    def pad(hx, hy, c):
        p = [(-hx, -hy), (hx, -hy), (hx, hy-c), (hx-c, hy), (-hx, hy)]
        return p if s > 0 else [(a, -b) for a, b in p][::-1]
    well = [(lx+a, ly+b) for a, b in pad(.98, .88, .92)]
    if detail() < 2:
        O.open_face(base, z0, [lift, well], O.DARK)
        ship.outside.join(mirrored(side, O.pit(lift, z0, z0+1.15).join(O.pit(well, z0, z0+1.3))))
        ship.outside.join(mirrored(side, P.ring(pad(1.10, 1.00, .97), pad(.98, .88, .92), -.06, .03, O.DGREY).at(lx, ly, z0)))
        ship.outside.join(P.lathe([(.205, 0), (.36, 0), (.36, -.03), (.26, -.05), (.26, -.12), (.205, -.12), (.205, 0)], STEEL, 32).at(side*lx, ly, z0+1.3))
    ship.part(f"block_{tag}").join(mirrored(side, base))
    O.lift_engine(ship, f"engine_lift_{tag}", x*side, y, z0-.02, .74)
    x, y = lx*side, ly
    drop = z0-GROUND
    ln = drop+1.4
    leg = ship.part(f"gear_{tag}", (x, y, z0))
    leg.join(P.cyl(.20, 1.9, O.DGREY, 32).at(0, 0, -.5)).join(P.cyl(.135, ln-.5, STEEL, 32).at(0, 0, -drop+.1))
    foot = P.slab(pad(.93, .83, .90), -drop, -drop+.10, O.DARK).join(P.slab(pad(.80, .70, .80), -drop+.10, -drop+.18, O.DGREY)).join(P.slab(pad(.42, .38, .30), -drop+.18, -drop+.32, O.DGREY))
    leg.join(mirrored(side, foot))
    if detail() < 2:
        leg.join(P.lathe([(.20, 0), (.25, 0), (.25, .09), (.20, .11)], O.YELLOW, 32).at(0, 0, -.72))
        leg.join(P.lathe([(.34, 0), (.34, .05), (.22, .09), (.17, .22), (.13, .24)], STEEL, 32).at(0, 0, -drop+.32))
        for a in (45, 135, 225, 315):
            leg.join(O.beam((.40, 0, -drop+.24), (.12, 0, -drop+.95), .07, O.YELLOW).turned("z", a))
        leg.join(P.lathe([(.13, 0), (.18, 0), (.18, .12), (.13, .12)], O.YELLOW, 32).at(0, 0, -drop+.88))
        if fine():
            leg.join(K.bolts([(.29*math.cos(t), .29*math.sin(t), -drop+.37) for t in np.linspace(0, 2*math.pi, 9)[:-1]], .02, .014))
    ship.moves(leg, "gear", slide=-(drop-.18), axis="z", rest=1)
    ship.foot(f"gear_{tag}", (x, y, GROUND))

    # heat panel lying on top, hinged at its inner edge
    z = LEVELS[-1][0]+.03
    xi = max(top[0][0], top[-1][0])+.45
    a, b, xo = top[2][1]+.15, top[3][1]-(.5 if where == "bow" else .1), x1-LEVELS[-1][1]-.2
    quad = [(xi, a, z), (xo, a, z), (xo, b, z), (xi, b, z)]
    pan = O.slab4(quad, .09, 0, O.DGREY)
    if fine():
        # a closed armour lid of bolted plates in the hull's colour: dark slats here looked like the mouth of a fan
        n, w = 2, xo-xi-.3
        d = (b-a-.3)/n
        for i in range(n):
            yy = a+.15+d*(i+.5)
            pan.join(P.box(w, d-.05, .05, "paint", .015, ((xi+xo)/2, yy, z+.11)))
            pan.join(K.bolts([((xi+xo)/2+sx*(w/2-.12), yy+sy*(d/2-.14), z+.135) for sx in (-1, 1) for sy in (-1, 1)], .03, .012, washer=False))
    O.hinged(ship, f"panel_{tag}", mirrored(side, pan), (xi*side, a, z), (xi*side, b, z), "panels", -68*side)
    ship.outside.join(mirrored(side, P.box(xo-xi-.1, b-a-.1, .02, "bare", 0, ((xi+xo)/2, (a+b)/2, z-.01))))
    # small jets and lamps
    s = 1 if where == "bow" else -1
    yy = y1-.02 if where == "bow" else y0+.02
    O.jets(ship, f"engine_{'fore' if s > 0 else 'aft'}_{tag}", (side*5.6, yy+s*.06, -.55), (0, s, 0), scale=1.7)
    O.jets(ship, f"engine_top_{tag}", (side*(xi-.32), (a+b)/2, z-.0), (0, 0, 1), 3, 1, 1.5)
    O.jets(ship, f"engine_under_{tag}", (side*7.6, 8.2*s, z0-.01), (0, 0, -1), scale=1.6)
    O.jets(ship, f"engine_side_{tag}", (side*(X+.06), a_slab+.62, -1.0), (side, 0, 0), 2, 1, 1.4)
    lamp = "lightgreen" if side > 0 else "lightred"
    ship.outside.join(P.nav_light(lamp, .09).turned("y", 90*side).at(side*(X-.27), (a+b)/2, .62))
    ship.lamp(f"light_nav_{tag}", (side*(X+.2), (a+b)/2, .7), "#54F08A" if side > 0 else "#FF3A26", .8, 8, "nav")
    ship.shape(f"block_{tag}", [(q[0]*side, q[1], q[2]) for r in rs for q in r]+[(q[0]*side, q[1], q[2]) for q in front])


def torpedo(ln=3.2, r=.26):
    """Doorknock, nose towards +Y, centred: drive ring and four fins aft, two bands, blunt seeker."""
    a, b = -ln/2, ln/2
    m = P.lathe([(0, a+.10), (.10, a+.10), (.12, a), (.16, a), (r*.78, a+.10), (r, a+.50), (r, b-.42)], O.GREY, 40)
    m.join(P.lathe([(r, b-.42), (r*.96, b-.24), (r*.80, b-.09), (r*.5, b-.02), (0, b)], O.BLACK, 40))
    for t, w, c in ((-.24, .08, O.ORANGE), (.20, .08, O.ORANGE), (.27, .025, STEEL), (-.02, .025, STEEL)):
        m.join(P.cyl(r+.004, w, c, 40, bevel=.002).at(z=ln*t))
    for q in range(45, 405, 90):
        m.join(P.box(.19, .018, .40, O.DGREY, .004, (r+.045, 0, a+.30)).turned("z", q))
    if fine():
        for q in (60, 180, 300):
            m.join(O.bolted(.18, .34, O.RIB, .004, .1).turned("y", 90).at(r-.012, 0, ln*.08).turned("z", q))
    return m.turned("x", -90)


def stair(ship, x, y_foot, y_top, z0, z1, w):
    """Steep ship's stair rising along Y in either direction: level treads, side plates on feet, two rails."""
    run, rise, n = abs(y_top-y_foot), z1-z0, 12
    up, m = 1 if y_top > y_foot else -1, Mesh()
    for i in range(n-1):
        y, z = run*(i+.5)/n, rise*(i+1)/n
        m.join(P.box(w, run/n+.03, .032, "grate", .004, (0, y, z-.016))).join(P.box(w, .035, .038, O.YELLOW, .004, (0, y-run/n/2-.005, z-.018)))
    along = lambda y, dz: (0, y, rise*y/run+dz)
    for e in (-1, 1):
        X = np.array([e*(w/2+.02), 0, 0])
        side = [(0, .002), (.16, .002), (run, rise-.20), (run, rise-.002), (run-.12, rise-.002), (0, .10)]
        m.join(P.slab(side, -.015, .015, O.YELLOW).moved(np.array([[0, 0, 1, X[0]], [1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 0, 1.0]])))
        m.join(P.box(.10, .24, .012, STEEL, .002, tuple(X+(e*.02, .11, .006))))
        a, b = .10, run-.10
        m.join(P.tube([X+along(a, .04), X+along(a, .95), X+along(b, .95), X+along(b, .02)], .019, O.YELLOW, 14, .12))
        for t in (.33, .67):
            m.join(P.rod(X+along(a+(b-a)*t, .02), X+along(a+(b-a)*t, .95), .015, O.YELLOW, 12))
        m.join(P.rod(X+along(a, .50), X+along(b, .50), .013, O.YELLOW, 12))
        if fine():
            m.join(K.bolts([tuple(X+(e*.045, .11+q, .012)) for q in (-.08, .08)], .010, .008))
            for i in range(n-1):
                m.join(O.aim(P.cyl(.011, .010, STEEL, 6), X+(e*.015, run*(i+.5)/n, rise*(i+1)/n-.016), (e, 0, 0)))
            for t in (0, .33, .67, 1):
                m.join(P.box(.012, .07, .10, STEEL, .002, tuple(X+(e*.018, 0, 0)+along(a+(b-a)*t, .0))))
    ship.inside.join(m.turned("z", 0 if up > 0 else 180).at(x, y_foot, z0))
    a = math.degrees(math.atan2(rise, run))
    ship.solid((x, (y_foot+y_top)/2, (z0+z1)/2-.04), (w, math.hypot(run, rise), .06), rot("x", a*up), "ramp")


def guard(ship, points, floor):
    """Yellow guard rail on bolted feet, with its solid."""
    m = P.tube([(points[0][0], points[0][1], floor+.01), *[(x, y, floor+1.0) for x, y in points], (points[-1][0], points[-1][1], floor+.01)], .02, O.YELLOW, 14, .036)
    m.join(P.tube([(x, y, floor+.52) for x, y in points], .014, O.YELLOW, 12, .05))
    feet = [np.array(q, float) for q in points]
    for a, b in zip(feet[:], feet[1:]):
        n = max(1, round(np.linalg.norm(b-a)/1.3))
        feet += [a+(b-a)*k/n for k in range(1, n)]
    for k, (x, y) in enumerate(feet):
        if 0 < k < len(points)-1 or k >= len(points):
            m.join(P.rod((x, y, floor), (x, y, floor+1.0), .018, O.YELLOW, 14))
        m.join(O.flange(.020).at(x, y, floor+.001))
    ship.inside.join(m)
    for (xa, ya), (xb, yb) in zip(points, points[1:]):
        ship.solid(((xa+xb)/2, (ya+yb)/2, floor+.5), (max(.05, abs(xb-xa)), max(.05, abs(yb-ya)), 1.0))


def outside(ship, pl, sheet):
    out, h, lod = ship.outside, HULL, detail()
    ship.atlas = sheet.at
    holes = BELLY+[GLASS]
    if lod == 0:
        out.join(h.skin(h.lines(2, [e for a in holes for e in a[:2]]), h.qlines(16, [e for a in holes for e in a[2:]]), "darkmetal", holes=holes, out=-.014))
    out.join(h.cap(h.s1, O.DARK, True))
    if lod < 2:
        out.join(h.jamb(*GLASS, .15, O.DGREY))
    parts = pl.build(ship, sheet.reg.uv, O.groups(S(12), 2.4, ORIGIN, h.cq(4), h.cq(2)), lift=.055, gap=.018)
    if fine():
        hot = pal("#C2622D", .55)
        for port in (False, True):
            for y, z, t, high, mat in ((1.2, 1.3, "OSTRELL HEAVY", .30, None), (1.2, .5, "PATTERN 34", .16, None), (12.2, .9, "RESCUE", .16, None),
                                       (13.6, .1, "NO STEP", .12, None), (-2.8, .5, "NO HOOK HERE", .12, None), (-14.6, 1.2, "HOT EXHAUST", .20, hot),
                                       (2.6, -1.7, "LIFT HERE", .13, None), (-13.2, .6, "FUEL 1", .14, None)):
                pl.say(t, S(y), h.q_at(S(y), z, port), high, mat)
        for y, col in ((6.5, None), (-6.3, None)):             # where the crane takes hold
            q = .5-(.5-h.cq(4))*.6
            for cell, m, _ in pl.placed:
                if cell[0]+.4 < S(y) < cell[1]-.4 and cell[2] < q < cell[3]:
                    r = P.sheet(P.rounded(.60, .60, .299, 10), [P.rounded(.42, .42, .209, 10)], 0, pal("#D9DAD6", .6))
                    m.join(K.on_skin(r, h, S(y), q, False, pl.lift+.004))
    O.stern(ship, h, 1.9, [(x, .02, .80, -16.85) for x in (-2.72, -.91, .91, 2.72)], .22)
    sheet.rng = np.random.default_rng(9)
    for where in BLOCKS:
        for side in (1, -1):
            corner_block(ship, sheet, parts, where, side)

    for side, tag in ((1, "right"), (-1, "left")):
        fix = lambda m: mirrored(side, m)
        mir = lambda p: (p[0]*side, p[1], p[2])
        # short canted tails on the shoulders
        body, flap, a, b, _ = O.wing((0, -10.4, -15.4, 0, .42), (1.9, -13.2, -15.7, 0, .16), lambda x, y, _: sheet_uv(sheet, x, y), under="paint", plates=(1, 1))
        place = T(2.62, 0, 2.24) @ rot("y", -58)
        to = lambda p: mir((place @ np.r_[p, 1])[:3])
        ship.part(f"tail_{tag}").join(fix(body.moved(place)))
        O.hinged(ship, f"rudder_{tag}", fix(flap.moved(place)), to(a), to(b), f"rudder_{tag}", 28*side)
        out.join(fix(O.wedge((-.6, -15.3), (.6, -9.5), -.03, .42, O.GREY, .25, .28, 1.4, .3).join(O.wedge((-.6, -15.3), (.6, -14.06), -.36, 0, O.GREY, .25)).moved(T(2.60, 0, 2.31) @ rot("y", 36.6))))
        # forward guns in cheek mounts
        z = -.6
        out.join(fix(O.wedge((3.12, 9.7), (3.95, 12.3), -1.15, .10, O.GREY, .25, .16, 1.0, .4)))
        out.join(fix(O.wedge((2.2, 10.65), (3.3, 12.6), -1.05, -.05, O.DGREY, .2, .12, .9, .1)))
        g = ship.part(f"gun_{tag}", (side*3.4, 11.0, z))
        g.join(O.pike(1.9, 1.35))
        # bow housings: torpedo tube to port, decoys to starboard
        out.join(fix(O.wedge((.95, 10.6), (2.55, 14.4), -2.55, -1.05, O.DARK, .28, .18, .4, .5)))
        if side < 0:
            f = chain(T(-1.72, 14.0, -1.78), rot("x", -90))
            out.join(P.lathe([(.36, .02), (.36, .12), (.44, .12), (.46, .09), (.46, 0)], O.GREY, 48).moved(f)).join(P.cyl(.36, .06, O.DGREY, 48).moved(f)).join(P.box(.60, .03, .02, O.YELLOW, .006, (0, 0, .07)).moved(f))
            for i in range(8 if fine() else 0):
                t = math.radians(45*i)
                out.join(P.cyl(.025, .13, STEEL, 6).moved(chain(f, T(.40*math.cos(t), .40*math.sin(t), 0))))
        else:
            for i in range(4):
                for j in range(2 if fine() else 0):
                    out.join(P.lathe([(0, .02), (.062, .02), (.066, .10), (.085, .10), (.085, 0)], O.DGREY, 24).moved(chain(T(1.3+i*.27, 13.98, -1.95+j*.3), rot("x", -90))))
        out.join(O.lay(A.flood(1.5), (side*1.35, 14.10, -1.32), (0, 1, 0), (0, 0, 1)))
        ship.lamp(f"light_landing_{tag}", (side*1.35, 14.2, -1.4), "#FFF4E0", 5, 90, "landing", (0, .75, -.65))
        ship.shape(f"tail_{tag}", [to((x, y, z)) for x, y in ((0, -10.4), (0, -15.4), (1.9, -13.2), (1.9, -15.7)) for z in (-.2, .2)] if side else [])

    # turrets
    out.join(O.wedge((-1.5, -3.6), (1.5, -.4), 2.8, 3.34, O.DGREY, .5, .22))
    O.turret(ship, "top", (0, -2.0, 3.38), 2.3, (-.6, .6), 2.0, h=.86, points=("top turret left", "top turret right"))
    out.join(O.wedge((-1.2, -3.3), (1.2, -.7), -2.95, -3.32, O.DARK, .45, .15))
    O.turret(ship, "belly", (0, -2.0, -3.36), 1.8, (0,), 1.9, down=True, h=.72, points=("belly turret",))
    out.join(O.wedge((-1.2, -11.2), (1.2, -8.8), 2.7, 3.22, O.DGREY, .4, .18))
    O.turret(ship, "rear", (0, -10.0, 3.26), 1.8, (0,), 1.9, h=.74, facing=180, points=("rear turret",))
    O.turret(ship, "guard", (0, -14.0, 2.80), .85, (0,), .75, facing=180, points=("tail guard",), low=-19)

    # missile rack, half sunk in the belly behind the ramp
    out.join(O.wedge((-1.55, 1.4), (1.55, 5.2), -2.9, -3.12, O.DGREY, .3, .08))
    if lod < 2:
        for i in range(6):
            x = -1.2+.48*i
            m = P.lathe([(.075, -1.45), (.10, -1.38), (.10, 1.05), (.05, 1.36), (0, 1.45)], O.GREY, 24, True).turned("x", -90)
            m.join(P.cyl(.103, .06, O.ORANGE, 24).turned("x", -90).at(0, .7, 0))
            if fine():
                for a in (45, 135, 225, 315):
                    m.join(P.box(.012, .3, .1, O.DGREY, 0, (0, -1.2, .14)).turned("y", a))
            out.join(m.at(x, 3.2, -3.2))
            for y in (2.4, 4.0):
                out.join(P.box(.26, .08, .16, O.YELLOW, .01, (x, y, -3.13)))

    # canopy
    rows = [(y0, y1, abs(h.point(S(y0), h.cq(4))[0]), h.point(S(y0), h.cq(4))[2]+.03, w, None) for y0, y1, w in CANOPY]
    y0, z0 = rows[0][0], rows[0][3]
    lid = ship.part("hatch_canopy", (0, y0, z0))
    lid.join(O.canopy(rows, 3.05, O.DGREY, .055).at(0, -y0, -z0))
    ship.moves(lid, "hatch_canopy", turn=45, axis="x")

    # things on the back
    if fine():
        for x, y, w, l in ((1.05, 6.8, .9, 1.1), (-1.05, 4.2, .8, .8), (1.0, 2.2, .7, 1.2), (-1.0, -5.6, .8, 1.1), (1.0, -7.2, .7, .7)):
            z = h.point(S(y), .5)[2]
            out.join(P.box(w, l, .10, O.DGREY, .02, (x, y, z+.05))).join(O.bolted(w-.06, l-.06, O.GREY, .02, .2, .014).at(x, y, z+.10))
            out.join(P.handle(.3, O.YELLOW, .02, .07).at(x, y-l*.2, z+.12)).join(O.words(("AIR", "POWER", "OIL", "VENT", "DRAIN")[int(abs(y*10)) % 5], .07, screws=False).at(x, y+l*.18, z+.12))
        for x, y, hh in ((.8, 9.6, 1.0), (-.8, 8.8, .7), (.55, 5.0, .55)):
            z = h.point(S(y), .5)[2]
            out.join(O.wedge((x-.05, y-.25), (x+.05, y+.25), z, z+hh, O.DGREY, .015, .02, .02, .25))
        out.join(P.lathe([(.17, 0), (.17, .12), (.14, .20), (.05, .24), (0, .24)], STEEL, 32).turned("x", -90).at(0, 16.9, -.72))
        for a in (-1, 1):
            out.join(A.probe((a*.7, 15.3, -.6), (a*.72, 17.0, -.62), .025))
        for y in (-3.6, 3.4):                                  # pipes across the waist between the blocks
            for a in (-1, 1):
                for j in range(3):
                    e, x, z = np.sign(y), a*(4.2+j*.3), -.9-j*.22
                    end, c = h.half_width(S(y*.45), z-.05), O.ORANGE if j == 0 else "darkmetal"
                    out.join(P.tube([(x, y+e*2, z), (x, y*.55, z), (a*(end-.10), y*.45, z-.05)], .06, c, 18, .3))
                    out.join(P.cyl(.11, .10, STEEL, 24, bevel=.01).turned("x", 90).at(x, 4.42 if e > 0 else -4.20, z))
    if lod < 2:
        out.join(O.wedge((-.28, .2), (.28, 9.9), 2.7, 3.02, O.DGREY, .1, .08, .7, .1))
        out.join(O.wedge((-.28, -8.7), (.28, -3.7), 2.75, 3.08, O.DGREY, .1, .08, .1, .1))
    ship.shape("hull", [h.point(s, q) for s in h.st for q in h.corners()[:-1]])


def sheet_uv(sheet, x, y):
    """Tails borrow one of the ready-made cards, stretched over the fin."""
    c = sheet.cards["light"][2]
    return c.uv(np.interp(y, (-15.8, -10.3), (0, 2.2)), np.interp(x, (0, 1.9), (0, 1.7)))


def belly_ramp(ship):
    """Ramp hinged at its aft edge. It drops under the nose, then a second half slides out of it."""
    y0, y1 = RAMP
    ln, ext, z = y1-y0, 2.3, LOW-.02
    reach = ln+ext-.05
    drop = LOW-GROUND
    a = math.degrees(math.asin(drop/reach))
    r = ship.part("door_ramp", (0, y0, z))
    wa, wb = (abs(HULL.point(S(y), _q)[0])+.008 for y in (y0, y1))   # out to the plating, which stops 2 cm short of the opening
    zb = min(HULL.point(S(y0), 0)[2], HULL.point(S(y1), 0)[2])-z-.05
    g, lap = .40, .16                                          # the belly plate starts clear of the hinge, with a slanted joint
    wide = lambda y: np.interp(y, (0, ln), (wa, wb))
    def plate(ends, x):
        n, v = len(ends), [(e*x(y), y, q) for e in (-1, 1) for y, q in ends]
        return Mesh().add(v, [tuple(range(n))[::-1], tuple(range(n, 2*n)), *[(k, (k+1) % n, n+(k+1) % n, n+k) for k in range(n)]], O.DARK)
    r.join(plate([(g, zb), (ln-.02, zb), (ln-.02, zb+.10), (g+lap, zb+.10)], wide))
    ship.outside.join(plate([(0, zb), (g-.02, zb), (g+lap-.02, zb+.10), (0, zb+.10)], wide).at(0, y0, z))
    for near, lo, hi in ((.02, -.03, 0), (.09, -.12, -.03)):
        r.join(P.slab([(-.78, near), (.78, near), (.78, ln-.02), (-.78, ln-.02)], lo, hi, O.DGREY))
    r.join(P.box(1.3, ln-.1, .02, "grate", 0, (0, ln/2, .01)))
    for s in (-1, 1):
        beam = P.slab([(.63, -.03), (.74, -.09), (1.0, zb+.09), (ln-.03, zb+.09), (ln-.03, -.03)], -.03, .03, O.DGREY)      # narrow by the hinge, to clear the fixed strip
        r.join(beam.moved(np.array([[0, 0, 1, s*.72], [1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 0, 1.0]])))
        r.join(P.box(.05, ln-.06, .03, O.YELLOW, 0, (s*.70, ln/2, .015)))
        if fine():
            r.join(P.rod((s*.74, .5, 0), (s*.74, .5, -.1), .02, STEEL, 6))
    for i in range(10 if fine() else 0):
        r.join(P.box(1.3, .04, .03, O.YELLOW if i in (0, 9) else STEEL, 0, (0, .3+i*(ln-.5)/9, .025)))
    ship.moves(r, "door_ramp", turn=-a, axis="x", end=.7)
    e = ship.part("door_ramp_end", (0, y0+ln-ext-.1, z-.19), "door_ramp")
    e.join(P.box(1.36, ext, .06, O.DGREY, .01, (0, ext/2, 0))).join(P.box(1.2, ext-.1, .02, "grate", 0, (0, ext/2, .035)))
    e.join(P.box(1.36, .10, .08, O.YELLOW, .01, (0, ext-.05, 0)))
    ship.moves(e, "door_ramp", slide=ext, axis="y", start=.7)
    c = rot("x", -a) @ np.array([0, reach/2, -.02, 1])
    ship.solid((0, y0+c[1], z+c[2]), (1.4, reach, .06), rot("x", -a), "ramp", "door_ramp", "open")
    ship.solid((0, (y0+y1)/2, LOW-.06), (1.7, ln, .12), None, "floor", "door_ramp", "shut")
    ship.door("door_ramp", (0, (y0+y1)/2, LOW), (1.4, 2.1), ("missile_room", "outside"), airtight=True, seconds=5)
    ship.entry("entry", (0, y0+reach*math.cos(math.radians(a))+.5, GROUND), "door_ramp")
    # the button hangs on a drop arm beside the foot of the ramp and folds away with the legs
    arm = (1.5, 10.15, -3.14)
    zd = GROUND+1.42
    own, ship.outside = ship.outside, Mesh()
    O.door_button(ship, "door_ramp", (arm[0], arm[1]+.06, zd), (0, 1, 0), bracket=0)
    box, ship.outside = ship.outside, own
    post = ship.part("arm_ramp_button", arm)
    post.join(box.at(*[-c for c in arm])).join(P.box(.07, .05, arm[2]-zd+.16, O.DGREY, .01, (0, -.075, (zd-arm[2]-.16)/2)))
    for e in (-1, 1):
        ship.outside.join(P.box(.02, .14, .30, STEEL, .004, (arm[0]+e*.05, arm[1]-.075, arm[2]+.09)))
    post.join(P.cyl(.022, .14, STEEL, 16).turned("y", 90).at(-.07, -.075, 0))
    post.join(P.tube([(.02, -.045, -.02), (.02, -.045, zd-arm[2]+.1), (.02, -.02, zd-arm[2]+.1)], .008, O.BLACK, 10, .02))
    ship.moves(post, "gear", turn=88, axis="x", rest=1, start=.2)
    # inside faces of the opening
    for s in (-1, 1):
        ship.outside.add([(s*wa, y0, LOW), (s*wb, y1, LOW), (s*wb, y1, -2.97), (s*wa, y0, -3.02)], [(0, 1, 2, 3)[::s]], O.DGREY)
    ship.outside.add([(-wa, y0, LOW), (wa, y0, LOW), (wa, y0, -3.02), (-wa, y0, -3.02)], [(3, 2, 1, 0)], O.DGREY)
    ship.outside.add([(-wb, y1, LOW), (wb, y1, LOW), (wb, y1, -2.97), (-wb, y1, -2.97)], [(0, 1, 2, 3)], O.DGREY)


def washroom(ship, x0, y0, y1):
    """Cubicle against the starboard wall, aft end of the ready room. Its door slides forward along x = x0."""
    ins, h, z0, z1 = ship.inside, HULL, UP, UPC
    x1 = HULL.half_width(S(y1), z0, .16)
    top = HULL.half_width(S(y1), z1, .16)
    wall = [(x0, z0), (x1, z0), (HULL.half_width(S(y1), 1.2, .16), 1.2), (top, z1), (x0, z1)]
    n = len(wall)
    for y, flip in ((y1+.03, False), (y1-.03, True)):
        ins.add([(x, y, z) for x, z in wall], [tuple(range(n))[::1 if flip else -1]], "panelgrey" if not flip else pal("#C9CBC8", .4))
    ship.solid(((x0+x1)/2, y1, (z0+z1)/2), (x1-x0, .06, z1-z0))
    d0, d1 = y0+.12, y0+.98
    for a, b, za, zb in ((y0, d0, z0, z1), (d1, y1, z0, z1), (d0, d1, z0+2.0, z1)):
        ins.join(P.box(.06, b-a, zb-za, "panelgrey", 0, (x0, (a+b)/2, (za+zb)/2)))
        ship.solid((x0, (a+b)/2, (za+zb)/2), (.06, b-a, zb-za))
    ins.join(P.door_frame(d1-d0, 2.0, .10, O.RIB, .05).turned("z", 90).at(x0, (d0+d1)/2, z0))
    leaf = ship.part("door_washroom", (x0-.055, (d0+d1)/2, z0), where="inside")
    leaf.join(P.door_leaf(d1-d0+.10, 1.98, "sage", O.YELLOW, .04, False).turned("z", 90))
    ship.moves(leaf, "door_washroom", slide=.90, axis="y")
    ship.door("door_washroom", (x0, (d0+d1)/2, z0), (d1-d0, 2.0), ("ready_room", "washroom"))
    ship.solid((x0, (d0+d1)/2, z0+1), (.06, d1-d0, 2.0), door="door_washroom")
    ship.room("washroom", "Washroom", (x0, y0, z0), (x1, y1, z1), 1)
    ship.data["rooms"].insert(0, ship.data["rooms"].pop())      # inside the ready room, so it has to be found first
    ym = (y0+y1)/2+.05
    ins.join(O.washroom().turned("z", -90).at(3.0, ym, z0))
    ledge = lambda y: h.half_width(S(y), z0+1.0, .14)+.02       # boxed-in pipes between the fittings and the sloping hull
    ins.join(P.box(.03, y1-y0-.06, 1.0, "panelgrey", .004, (3.25, (y0+y1)/2, z0+.5))).join(P.slab([(3.235, y0+.03), (ledge(y0), y0+.03), (ledge(y1), y1-.03), (3.235, y1-.03)], z0+.985, z0+1.01, O.DGREY))
    ins.join(P.upright(O.mirror(.42, .50), O.wall_frame(h, ym-.30, z0+1.48, 1, .14), .46, .54, .32, O.DGREY))
    ins.join(P.box(.05, 1.98, .07, O.DGREY, .008, (x0-.085, (d0+d1)/2+.45, z0+2.05)))      # track the door runs in
    if fine():
        ins.join(O.aim(O.bolted(.62, .7, O.RIB, .010, .2), (x0+.52, y1-.031, z0+1.3), (0, -1, 0)))
    ship.solid((3.1, (y0+y1)/2, z0+.45), (.5, 1.1, .9), kind="furniture")
    O.square_lamp(ship, "light_washroom", x0+.42, (y0+y1)/2, z1, .8, 4)


def torpedo_tube(ship):
    """The port tube: barrel into the forward bulkhead, hinged breech with a hand wheel, flood and vent pipes."""
    ins, x, z, y0, y1 = ship.inside, -1.55, -1.55, 6.65, 10.35
    f = lambda y: chain(T(x, y, z), rot("x", -90))
    ins.join(P.cyl(.40, y1-y0, O.GREY, 56).moved(f(y0)))
    ins.join(P.lathe([(.40, 0), (.56, 0), (.56, -.04), (.44, -.07), (.40, -.07)], O.DGREY, 56).moved(f(y1)))
    for y in (6.95, 8.1, 9.3):
        ins.join(P.lathe([(.40, 0), (.45, .01), (.45, .11), (.40, .12)], "darkmetal", 56).moved(f(y))).join(O.cradle(.455, z-LOW+.05, 1.0, .14, O.RIB).at(x, y+.06, LOW-.05))
    ins.join(P.lathe([(.40, 0), (.49, 0), (.49, .14), (.40, .15)], O.ORANGE, 56).moved(f(6.52)))
    ins.join(P.lathe([(0, -.16), (.16, -.155), (.33, -.10), (.45, -.03), (.45, 0)], "bare", 56).moved(f(6.52)))
    ins.join(O.torus(.20, .016, O.YELLOW, 40, 12).moved(f(6.24)))
    for a in (0, 60, 120):
        p = np.array([.20*math.cos(math.radians(a)), .20*math.sin(math.radians(a))])
        ins.join(P.rod((x-p[0], 6.24, z-p[1]), (x+p[0], 6.24, z+p[1]), .010, O.YELLOW, 12))
    ins.join(P.rod((x, 6.22, z), (x, 6.40, z), .03, STEEL, 20))
    if fine():
        for a in range(0, 360, 45):                             # breech dogs
            q = math.radians(a+22.5)
            ins.join(P.box(.05, .10, .07, STEEL, .008, (0, 0, 0)).turned("y", -a-22.5+90).at(x+.455*math.cos(q), 6.50, z+.455*math.sin(q)))
        ins.join(P.cyl(.03, .22, STEEL, 20).at(x-.53, 6.50, z-.11)).join(P.box(.14, .05, .12, STEEL, .006, (x-.46, 6.50, z)))
        ins.join(K.bolts([(.52*math.cos(t), .52*math.sin(t), 0) for t in np.linspace(0, 2*math.pi, 17)[:-1]], .014, .012).moved(chain(T(x, y1-.04, z), rot("x", 90))))
        ins.join(O.front(O.controls("TUBE 1", .34, .22, .7)).turned("z", 90).at(x+.47, 7.55, z+.05)).join(P.box(.09, .16, .12, O.DGREY, .006, (x+.42, 7.55, z+.05)))
    for y, r, m in ((7.4, .045, "bare"), (8.7, .045, O.ORANGE)):
        ins.join(O.pipe([(x-.06, y, z+.38), (x-.06, y, LOWC-.002)], r, m, n=20))
        ins.join(O.aim(O.valve(.09, .10), (x-.06-r, y, z+.62), (-1, 0, 0)) if m == "bare" else O.aim(O.valve(.09, .10), (x-.06+r, y, z+.62), (1, 0, 0)))
    ship.solid((-1.6, 8.4, LOW+.7), (1.0, 4.0, 1.4), kind="furniture")
    ship.term("term_tube", (-1.55, 6.4, -1.55), "torpedo", (0, -1, 0), 1.4)


def loading_rails(ship):
    """Two rails under the ceiling behind the tube, with a trolley, its winch and the hook."""
    ins = ship.inside
    for x in (-1.35, -1.75):
        ins.join(P.box(.06, 4.6, .012, O.YELLOW, .002, (x, 3.9, LOWC-.20))).join(P.box(.014, 4.6, .10, O.YELLOW, .002, (x, 3.9, LOWC-.15))).join(P.box(.06, 4.6, .012, O.YELLOW, .002, (x, 3.9, LOWC-.10)))
        for y in np.linspace(1.75, 6.05, 5):
            ins.join(P.box(.10, .08, .10, O.DGREY, .006, (x, y, LOWC-.05)))
        for y in (1.62, 6.18):
            ins.join(P.box(.08, .03, .14, O.RED, .004, (x, y, LOWC-.15)))
    c = (-1.55, 3.6, LOWC-.30)
    ins.join(P.box(.30, .34, .16, O.ORANGE, .02, c))
    for a in (-1, 1):
        for b in (-1, 1):                                       # wheels run on the lower flanges, inside the rails
            ins.join(P.cyl(.035, .03, STEEL, 24).turned("y", 90).at(c[0]+a*.165-.015, c[1]+b*.12, LOWC-.157))
            ins.join(P.box(.012, .05, .14, STEEL, .002, (c[0]+a*.135, c[1]+b*.12, LOWC-.18)))
    ins.join(P.cyl(.06, .20, "darkmetal", 28).turned("y", 90).at(c[0]-.10, c[1], LOWC-.40)).join(P.box(.02, .10, .12, O.DGREY, .004, (c[0]-.11, c[1], LOWC-.40))).join(P.box(.02, .10, .12, O.DGREY, .004, (c[0]+.11, c[1], LOWC-.40)))
    for a in (-.03, .03):
        ins.join(P.rod((c[0]+a, c[1]+.05, LOWC-.40), (c[0]+a, c[1]+.05, LOWC-.74), .005, STEEL, 8))
    ins.join(P.box(.12, .05, .12, O.YELLOW, .01, (c[0], c[1]+.05, LOWC-.78)))
    q = np.radians(np.linspace(100, -150, 12))
    ins.join(P.tube([(c[0], c[1]+.05, LOWC-.83)]+[(c[0]+.045*math.cos(t), c[1]+.05, LOWC-.92+.045*math.sin(t)) for t in q], .011, STEEL, 12))


def torpedo_rack(ship):
    """Two spares in saddles, strapped down, on a frame bolted to the deck."""
    ins, x = ship.inside, 1.52
    for y in (7.4, 9.1):
        for e in (-1, 1):
            ins.join(P.box(.06, .10, 1.56, O.YELLOW, .006, (x+e*.37, y, LOW+.78))).join(P.box(.16, .18, .014, STEEL, .002, (x+e*.37, y, LOW+.007)))
            if fine():
                ins.join(K.bolts([(x+e*.37+a*.055, y+b*.065, LOW+.014) for a in (-1, 1) for b in (-1, 1)], .009, .008))
        ins.join(P.box(.74, .06, .06, O.YELLOW, .006, (x, y, LOW+1.53)))
    for e in (-1, 1):
        for z in (.10, 1.50):
            ins.join(P.box(.04, 1.62, .06, O.YELLOW, .006, (x+e*.37, 8.25, LOW+z)))
    for i, z in enumerate((LOW+.42, LOW+1.10)):
        ins.join(torpedo().at(x, 8.3, z))
        ship.mark(f"torpedo_{i+1}", (x, 8.3, z))
        for y in (7.4, 9.1):
            ins.join(P.box(.70, .10, .05, O.RIB, .006, (x, y, z-.30)))
            for e in (-1, 1):
                ins.join(O.beam((x+e*.10, y, z-.285), (x+e*.31, y, z-.09), .05, O.BLACK, .10))
            ins.join(P.lathe([(.264, -.025), (.270, -.025), (.270, .025), (.264, .025)], O.WEB, 48).turned("x", -90).at(x, y, z)).join(P.box(.05, .06, .03, STEEL, .004, (x-.09, y, z+.262)))
    ship.solid((1.55, 8.3, LOW+.75), (.8, 3.3, 1.5), kind="furniture")
    ship.term("term_torpedo_rack", (1.52, 6.7, LOW+1.0), "torpedo_rack", (0, -1, 0), 1.4)


def inside(ship):
    ins, h = ship.inside, HULL
    wide = lambda y, z, i=.14: h.half_width(S(y), z, i)
    sx = (STAIR[2]+STAIR[3])/2

    # ---- lower deck: missile room
    O.room(ship, h, "missile_room", "Missile room", S(1.0), S(10.4), LOW, LOWC, 0, ribs=1.55, walk=.8, rails=O.YELLOW, seed=2, pipe_x=.32,
           floor_hole=(S(RAMP[0]), S(RAMP[1]), -.8, .8), ceil_hole=(S(STAIR[0]), S(STAIR[1]), STAIR[2], STAIR[3]), lamps=4, energy=1.2)
    O.bulkhead(ship, h, S(1.0), LOW, LOWC, plain=(-1,))
    O.bulkhead(ship, h, S(10.4), LOW, LOWC, plain=(-1, 1))
    stair(ship, sx, 4.5, STAIR[0], LOW, UP, .84)
    belly_ramp(ship)
    room = next(r for r in ship.data["rooms"] if r["name"] == "missile_room")
    room["min"][1] = round(LOW-.15, 4)                           # the top of the ramp is aboard too
    torpedo_tube(ship)
    loading_rails(ship)
    torpedo_rack(ship)
    guard(ship, [(-.86, 5.7), (-.86, RAMP[1]+.16), (.86, RAMP[1]+.16), (.86, 5.7)], LOW)
    O.put(ship, O.lockers(1.6, 1.5, .4, 3, 3), -1.98, 2.6, LOW, (1.6, .4, 1.5), 90)
    O.put(ship, O.lockers(.9, .8, .4, 2, 1), 1.9, 5.35, LOW, (.4, .4, .8), -90)
    O.fire_bottle(ship, 1.15, 1.066, LOW+.55, 180)
    O.screen(ship, "screen_missiles", (-.62, 1.135, -1.25), (0, 1, .1), .6, .38)
    ins.join(P.box(.30, .05, .22, O.DGREY, .006, (-.62, 1.075, -1.25)))
    ship.term("term_missiles", (-.62, 1.15, -1.25), "missiles", (0, 1, 0), 1.3)

    # ---- upper deck: ready room
    y0, y1 = -2.2, 5.3
    O.room(ship, h, "ready_room", "Ready room", S(y0), S(y1), UP, UPC, 1, ribs=1.5, walk=.8, energy=1.4, pipe_x=.68, seed=4,
           floor_hole=(S(STAIR[0]), S(STAIR[1]), STAIR[2], STAIR[3]), lamps=3, keep=[(1, y0, -.4, UP, UPC)])
    ins.join(P.box(.8, STAIR[1]-STAIR[0], .02, "grate", 0, (0, sum(STAIR[:2])/2, UP+.01)))
    for e in (-1, 1):
        ins.join(P.box(.03, STAIR[1]-STAIR[0], .026, O.TAG, 0, (e*.43, sum(STAIR[:2])/2, UP+.013)))
    x0, x1 = STAIR[2]-.03, STAIR[3]+.03
    guard(ship, [(x0, STAIR[0]+.05), (x0, STAIR[1]+.04), (x1, STAIR[1]+.04), (x1, STAIR[0]+.05)], UP)
    for x in STAIR[2:]:
        ins.join(P.box(.04, STAIR[1]-STAIR[0], UP-LOWC+.02, O.DGREY, 0, (x, (STAIR[0]+STAIR[1])/2, (UP+LOWC)/2)))
    for y in STAIR[:2]:
        ins.join(P.box(STAIR[3]-STAIR[2], .04, UP-LOWC, O.DGREY, 0, (sx, y+(.02 if y > 3 else -.02), (UP+LOWC)/2-.01)))
    O.put(ship, O.bunks(2, .8, 1.95, .8, .3), 2.84, 3.2, UP, (.8, 1.95, 1.5))
    O.put(ship, O.bunks(2, .8, 1.95, .8, .3), -2.84, 4.15, UP, (.8, 1.95, 1.5), 180)
    O.put(ship, O.table(1.3, .75), -1.5, 2.25, UP, (1.3, .75, .78), 90)
    for x in (-2.17, -.83):
        O.put(ship, O.bench(1.3, .34), x, 2.25, UP, (1.3, .34, .46), 90)
    if fine():
        for x, y, c in ((-1.35, 1.9, "#C9C4B4"), (-1.65, 2.5, "#6F7F5C")):
            ins.join(O.mug(c).at(x, y, UP+.762))
    O.put(ship, O.counter(1.9, .6), -3.1, -.95, UP, (1.9, .6, .92), 90)
    O.put(ship, O.lockers(.8, 1.7, .45, 1, 3), -1.5, y0+.32, UP, (.8, .45, 1.7), 180)
    O.put(ship, O.gunrack(1.3, 6), 2.0, y1-.17, UP, (1.3, .3, 1.5))
    O.bay(ship, "air_plant", -2.75, 1.05, UP, (.8, .75, 1.25), 90)
    O.bay(ship, "shield", 2.75, .75, UP, (1.0, .9, 1.3), -90)
    O.bay(ship, "scanner", 1.35, -.35, UP, (.75, .75, 1.15), -90)
    washroom(ship, 2.0, y0+.05, -.55)
    O.bulkhead(ship, h, S(y0), UP, UPC, [dict(name="door_engine_bay", x=0, w=.95, h=2.0, joins=("engine_bay", "ready_room"), airtight=True)],
               signs=("READY ROOM", "ENGINES"))
    O.bulkhead(ship, h, S(y1), UP, UPC, [dict(name="door_bridge", x=0, w=.95, h=2.0, joins=("ready_room", "bridge"), airtight=True)],
               signs=("BRIDGE", "READY ROOM"), most={(-1, 1): .70})

    # ---- bridge
    O.room(ship, h, "bridge", "Bridge", S(y1), S(10.55), UP, UPC, 1, ribs=1.3, walk=.7, lamps=2, energy=.9, pipe_x=.66, seed=6,
           keep=[(1, 6.8, 8.6, .7, 1.9), (-1, 6.8, 7.8, .7, 1.9)])
    O.bulkhead(ship, h, S(10.55), UP, UPC, [dict(name="door_cockpit", x=0, w=.9, h=2.0, joins=("bridge", "cockpit"), airtight=True)],
               signs=("COCKPIT", "BRIDGE"))
    for role, side in (("gunner", -1), ("scanner", 1)):
        O.station(ship, role, side*1.35, 8.7, UP, "y+", 1.25, 2)
        O.wall_screen(ship, h, f"screen_{role}_wall", 7.25, 1.15, side, .75, .45)
        O.put(ship, O.lockers(1.2, .95, .4, 2, 2), side*(wide(6.3, .3)-.32), 6.3, UP, (1.2, .4, .95), -90*side)
    O.fuses(ship, "term_fuses_bridge", wide(8.0, 1.2)-.12, 8.15, 1.18, 1)
    O.fire_bottle(ship, -1.02, y1+.066, UP+.55, 180)

    # ---- cockpit
    A.cockpit(ship, h, S(10.55), S(14.8), UP, .5, 2.95, 11.75, 13.0, 13.75)

    ship.lamp("light_cockpit_aft", (0, 11.0, 2.2), "#F4F6FF", .7, 4)
    for e in (-1, 1):
        ins.join(P.box(.56, .06, .13, O.BLACK, .012, (e*.88, 10.63, 1.95))).join(P.box(.48, .012, .06, "light", .003, (e*.88, 10.665, 1.95)))

    # ---- engine bay with the gallery
    z0, e0, e1 = LOW, -14.0, y0
    top = UPC-.05
    O.room(ship, h, "engine_bay", "Engine bay", S(e0), S(e1), z0, top, 0, ribs=1.7, walk=.9, lamps=4, energy=3.0, rails=None, red=False,
           pipe_x=.68, seed=8, keep=[(e, -14, -2.2, .1, 1.7) for e in (-1, 1)])
    O.bulkhead(ship, h, S(e0), z0, top, plain=(-1,))
    O.bulkhead(ship, h, S(e1), z0, UP)
    g0 = -4.4                                                   # gallery from the door to here
    edge = lambda y: h.half_width(S(y), UP, .12)
    ins.join(P.slab([(-edge(g0), g0), (edge(g0), g0), (edge(e1), e1), (-edge(e1), e1)], UP-.055, UP-.004, O.DGREY)).join(rooms.floor(h, S(g0), S(e1), UP, .12, "deckdark"))
    ins.join(P.box(2*edge(g0), .10, .18, O.YELLOW, .01, (0, g0+.05, UP-.10)))
    for x in (-2.6, -1.55, -.5, .55, 1.6, 2.65):                # joists under the plates
        ins.join(P.box(.06, e1-g0-.15, .12, O.RIB, .006, (x, (e1+g0)/2, UP-.11)))
    ins.join(P.box(.9, e1-g0-.1, .02, "grate", 0, (0, (e1+g0)/2, UP+.011)))
    ship.solid((0, (e1+g0)/2, UP-.05), (7.3, e1-g0, .1), kind="floor")
    for x in (-.96, 1.52):
        ins.join(P.box(.12, .12, UP-.18-z0, O.RIB, .012, (x, g0+.12, (UP-.18+z0)/2)))
        for z in (z0+.008, UP-.196):
            ins.join(P.box(.26, .22, .016, STEEL, .002, (x, g0+.12, z)))
        if fine():
            ins.join(K.bolts([(x+a*.10, g0+.12+b*.08, z0+.016) for a in (-1, 1) for b in (-1, 1)], .012, .010))
        ship.solid((x, g0+.12, (UP+z0)/2), (.12, .12, UP-z0-.1))
    st = -1.95
    stair(ship, st, g0-2.75, g0, z0, UP, .84)
    guard(ship, [(st+.47, g0+.05), (3.72, g0+.05)], UP)
    guard(ship, [(-3.72, g0+.05), (st-.47, g0+.05)], UP)
    O.station(ship, "engineer", 2.0, -3.35, UP, "x+", 1.35, 2, .74)             # facing the hull, so the fuses can be reached behind
    O.fuses(ship, "term_fuses", 3.28, -2.62, 1.2, 1)
    O.put(ship, O.lockers(1.0, 1.5, .4, 2, 3), -2.6, e1-.27, UP, (1.0, .4, 1.5))
    ship.term("term_power", (.95, e1-.17, 1.4), "power", (0, -1, 0))
    O.screen(ship, "screen_power", (.95, e1-.125, 1.4), (0, -1, 0), .5, .36)
    O.bay(ship, "reactor", 0, -5.7, z0, (1.6, 1.9, 1.75), 0)
    O.bay(ship, "cooler", 1.98, -6.6, z0, (1.15, 1.5, 1.9), -90)
    O.bay(ship, "long_drive", 0, -9.3, z0, (1.45, 2.9, 1.35), 180)
    O.bay(ship, "tanks", -2.0, -9.4, z0, (1.15, 2.4, 1.5), 0)
    O.bay(ship, "engines", 0, -13.1, z0, (4.2, 1.1, 2.1), 180)
    for e in (-1, 1):                                           # headers along both sides, into the bulkhead aft and the hull forward
        for r, z, m, x in ((.13, .75, "bare", 2.95), (.08, .36, O.ORANGE, 2.98)):
            ins.join(O.pipe([(e*x, e0+.05, z), (e*x, -4.9, z), (e*wide(-4.9, z), -4.9, z)], r, m, .22, n=24))
        for y in (-12.5, -9.5, -6.5):
            w = wide(y, .58)-2.80
            ins.join(P.box(w, .08, .05, O.RIB, .006, (e*(2.80+w/2), y, .585))).join(P.box(w, .08, .05, O.RIB, .006, (e*(2.80+w/2), y, .245)))
            ins.join(P.box(.03, .30, .5, O.RIB, .006, (e*(wide(y, .42)-.015), y, .42)))
            for r, z, x in ((.13, .75, 2.95), (.08, .36, 2.98)):
                ins.join(P.lathe([(r, 0), (r+.02, 0), (r+.02, .06), (r, .06)], STEEL, 24).turned("x", 90).at(e*x, y+.03, z))
    O.put(ship, O.lockers(1.6, 1.0, .4, 3, 2), 2.45, -10.6, z0, (1.6, .4, 1.0), -90)
    O.fire_bottle(ship, 1.52, g0+.058, z0+.55)
    for i, (x, y) in enumerate(((1.0, -3.2), (-1.0, -3.2))):
        O.square_lamp(ship, f"light_under_gallery_{i+1}", x, y, UP-.055, 1.0)
    for e in (-1, 1):
        O.alert_lamp(ship, e*3.1, -4.9, 1.6, e)
        ship.lamp(f"light_floor_{'r' if e > 0 else 'l'}", (e*1.6, -11.6, -.6), "#F4F6FF", 1.0, 6)
        ins.join(P.box(.56, .16, .07, O.BLACK, .01, (0, 0, .035)).join(P.box(.48, .08, .012, "light", .003, (0, 0, .073))).moved(O.wall_frame(h, -11.2, -.45, e)))


def build():
    ship = O.Ship("mastiff", "Ostrell Heavy", LENGTH, GROUND, flies=("vtol",))
    pl, sheet = plan()
    set_round(.56)
    outside(ship, pl, sheet)
    set_round(.6)
    O.LEAN[0] = 2.4
    inside(ship)
    O.LEAN[0] = 1.0
    if detail() == 2:                                          # far away: plain colours only, to save draws
        for p in ship.parts:
            p.f = [(i, O.DARK if m in ("darkmetal", "bare", "throat", "grate") else m, a, u) for i, m, a, u in p.f]
    if fine():
        slim(ship.outside, 125800)                             # flat places lose edges nobody sees
    return ship
