"""The outside both Stoats share. Sizes are for the 17 m ship; k scales them for the crew version."""
import math
import numpy as np
from shipkit import Atlas, Mesh, T, chain, detail, fine, parts as K, prims as P, rot
from shipkit.mats import STEEL, pal
from . import ostrell as O


def hull(k, length, origin, rows):
    """rows: (y, half width, belly, roof, chine, roof share) in 17 m sizes."""
    return O.Facet([(y*k+origin, O.section(w*k, b*k, t*k, c*k, roof=r)) for y, w, b, t, c, r in rows], origin, 3)


ROWS = [(-8.5, 1.95, -.70, .95, -.05, .42), (-6.3, 2.10, -1.05, 1.20, -.10, .42), (-.3, 2.10, -1.20, 1.30, -.12, .42),
        (1.5, 1.88, -1.20, 1.25, -.12, .44), (3.7, 1.36, -1.12, .62, -.15, .52), (5.7, .95, -.98, .22, -.22, .48),
        (7.7, .48, -.75, -.10, -.35, .42), (8.5, .15, -.52, -.32, -.42, .42)]
WING = ((2.0, -.6, -6.6, -.08, .34), (4.5, -4.5, -7.1, -.26, .12))
TAIL = ((0, -4.6, -7.9, 0, .22), (1.32, -6.5, -8.25, 0, .08))


class Paint:
    """One picture: the hull, both wings, both tails."""

    def __init__(self, h, k, plating, name, number, seed, px=110, holes=()):
        L, per = h.s1, h.perimeter(h.st[3])
        self.at = Atlas(int(L*px)+24, int(per*px)+int(4.2*k*px)+40, O.LIGHT, .54, seed)
        self.at.px_per_m = px
        self.reg = reg = self.at.region(int(L*px), int(per*px), (0, L), (0, 1))
        dark = h.cq(2)
        plating.paint(reg, dark)
        self.name, self.number = name, number
        reg.streaks(.5, h.cq(2), L*.85, 1-h.cq(2), 130, .5, "#2E2D2A", .16)
        reg.rect(0, 0, .8*k, 1, "#1F1E1D", alpha=.35)            # soot round the rockets
        reg.rect(.8*k, 0, 1.5*k, 1, "#1F1E1D", alpha=.14)
        reg.chips(0, h.cq(2), L, 1-h.cq(2), 260)
        self.wings, self.tails = [], []
        for port in (False, True):
            f = -1 if port else 1
            y0, y1 = sorted((-7.2*k*f, -.5*k*f))
            w = self.at.region(int(6.7*k*px*.72), int(2.7*k*px), (y0, y1), (1.85*k, 4.55*k))
            self._skin(w, y0, y1, 1.85*k, 4.55*k, 5)
            w.streaks(y0, 1.9*k, y1, 4.4*k, 40, .5, "#2E2D2A", .16)
            self.wings.append(w)
        for port in (False, True):
            f = -1 if port else 1
            y0, y1 = sorted((-8.3*k*f, -4.5*k*f))
            w = self.at.region(int(3.8*k*px), int(1.4*k*px), (y0, y1), (-.04*k, 1.36*k))
            self._skin(w, y0, y1, 0, 1.36*k, 3)
            self.tails.append(w)

    def _skin(self, w, a0, a1, b0, b1, n):
        rng = np.random.default_rng(n)
        a, b = np.linspace(a0, a1, n+2), np.linspace(b0, b1, 4)
        for i in range(n+1):
            for j in range(3):
                r = rng.random()
                w.rect(a[i], b[j], a[i+1], b[j+1], O.MID if r < .22 else "#A3A5A5" if r > .92 else O.LIGHT, rough=.54, metal=.15)


def nose_well(h, y, drop, r):
    """Opening in the belly for the nose leg: its two halves as holes in the hull, and y0, y1, half width."""
    y0, y1, w = O.well_box(y, drop, r, 1)
    q = h.cq(1)*w/abs(h.point((y0+y1)/2+h.o, h.cq(1))[0])
    return [(y0+h.o, y1+h.o, 0, q), (y0+h.o, y1+h.o, 1-q, 1)], (y0, y1, w)


def nose_gear(ship, h, uv, y, z, drop, r, top, front, strut=.07, rise=.16, fold=88):
    """Nose leg in a real well under the cockpit floor, behind two doors cut from the hull. top: height of the well's ceiling
    under the floor. front: y ahead of which it may rise."""
    holes, (y0, y1, w) = nose_well(h, y, drop, r)
    O.leg(ship, "gear_nose", 0, y, z, drop, r, 1, fold, strut=strut)
    s0, s1, _, q = holes[0]
    belly = lambda yy: float(h.point(yy+h.o, 0)[2])-.01
    wide = lambda y: abs(float(h.point(y+h.o, q)[0]))
    ship.outside.join(O.shaft(lambda y: -wide(y), wide, y0, y1, belly, [(y0, top), (front, top), (front+.05, top+rise), (y1, top+rise)]))
    for side in (1, -1):
        hole = holes[side < 0]
        qe = q if side > 0 else 1-q
        a, b = (np.array(h.point(s, qe, .02)) for s in (s0, s1))
        m = h.patch(*hole, "darkmetal", None, thick=.02, gap=.004, inner=O.DGREY)   # shut, the two all but meet
        if detail() < 2:
            e = .004/h.perimeter(s0)
            m.join(O.plates_on(h, s0+.004, s1-.004, hole[2]+e, hole[3]-e, uv, .03, .005))
        if fine():
            for t in np.linspace(.12, .88, 4):                 # frames across the inside
                s = s0+(s1-s0)*t
                p0, p1 = np.array(h.point(s, (.12*q if side > 0 else 1-.12*q), -.035)), np.array(h.point(s, (.9*q if side > 0 else 1-.9*q), -.035))
                m.join(O.beam(p0, p1, .03, O.DGREY))
        if side > 0:                                           # a lip under the other door's edge
            per, ss = h.perimeter(s0), np.linspace(s0+.04, s1-.04, 9)
            rows = [h.point(s, qq, -.023) for s in ss for qq in (1-.03/per, .015/per)]
            m.add(rows, [(2*i, 2*i+1, 2*i+3, 2*i+2) for i in range(len(ss)-1)], O.BLACK)
        O.hinged(ship, f"gear_nose_door_{'r' if side > 0 else 'l'}", m, a, b, "gear", side*-95, end=.3)
    return holes


def main_gear(ship, k, tag, side, x, y, z, drop, r, strut=.07):
    """Belly box with the aft lift rocket and a main leg, each behind its doors."""
    out, fix = ship.outside, (lambda m: m) if side > 0 else (lambda m: m.mirrored())
    box = O.wedge((.98*k, -5.9*k), (2.0*k, -2.4*k), -1.06*k, -1.47*k, O.DARK, .16*k, .08*k, .3*k, .4*k)
    y0, y1, w = O.well_box(y, drop, r, -1)
    xl, yl, rl = 1.32*k, -3.06*k, .25*k
    if detail() < 2:
        well, lift = (x-w, x+w, y0, y1), (xl-rl*1.04, xl+rl*1.04, yl-rl*1.04, yl+rl*1.04)
        O.open_face(box, -1.47*k, [well, lift], O.DARK)
        out.join(fix(O.shaft(*well, -1.47*k, [(y0, -1.075*k), (y1, -1.075*k)]))).join(fix(O.shaft(*lift, -1.47*k, [(yl, -1.075*k), (yl+.01, -1.075*k)], ribs=False)))
    out.join(fix(box))
    out.join(fix(O.wedge((.9*k, -6.0*k), (2.05*k, -2.3*k), -1.1*k, -1.04*k, O.DARK, .16*k)))
    O.lift_engine(ship, f"engine_lift_rear_{tag}", side*xl, yl, -1.46*k, rl)
    O.leg(ship, f"gear_{tag}", side*x, y, z, drop, r, -1, door_z=-1.47*k-.02, strut=strut)


def probe(a, b, r):
    """Air data probe from a to b: thick foot, step, and a pointed tip."""
    ln = float(np.linalg.norm(np.subtract(b, a)))
    return P.lathe([(0, 0), (r*2, 0), (r*2, ln*.42), (r*1.2, ln*.46), (r, ln*.5), (r, ln-r*7), (r*.7, ln-r*4), (0, ln)], STEEL, 16).moved(P.between(a, b))


def flood(k=1.0):
    """Landing light: two lenses in an armoured box, facing +Z, its back at z = -0.12."""
    m = P.box(.34*k, .15*k, .16*k, O.BLACK, .012, (0, 0, -.06*k))
    for e in (-1, 1):
        m.join(P.lathe([(.062*k, .018*k), (.066*k, .034*k), (.054*k, .034*k), (.050*k, .020*k)], STEEL, 28).at(e*.08*k, 0, 0))
        m.join(P.lathe([(.052*k, .021*k), (.030*k, .028*k), (0, .030*k)], "light", 24).at(e*.08*k, 0, 0))
    if fine():
        m.join(K.bolts([(a*.155*k, b*.06*k, .02*k) for a in (-1, 0, 1) for b in (-1, 1)], .007, .005, washer=False))
    return m


def outside(ship, h, plating, paint, k, holes, mid, canopy_rows, canopy_z, guns, roof_free=()):
    """Everything but the way in, the legs and the turrets. guns: x, y and mesh of the pair in the chin pods."""
    out, lod = ship.outside, detail()
    ship.atlas = paint.at
    q = h.qlines(16 if lod == 0 else 1, [e for a in holes for e in a[2:]])
    s = h.lines(1.5*k if lod == 0 else 40, [e for a in holes for e in a[:2]])
    if lod == 0:
        out.join(h.skin(s, q, "darkmetal", holes=holes, out=-.012))
        glass = next(a for a in holes if a[2] < .5 < a[3])
        out.join(h.jamb(*glass, .13, O.DGREY))
    out.join(h.cap(h.s1, O.DARK, True))
    plating.build(ship, paint.reg.uv, O.groups(h.s1-2.4*k, 1.6*k, mid, h.cq(4), h.cq(2)))
    markings(h, plating, paint, k)
    O.stern(ship, h, .95*k, [(x*k, .10*k, .39*k, -8.42*k) for x in (-1.30, -.44, .44, 1.30)], .1*k)

    # wings, tails, their moving edges and the heat panels in the wing tops
    for side, tag in ((1, "right"), (-1, "left")):
        w, f = paint.wings[side < 0], side
        fix = (lambda m: m) if side > 0 else (lambda m: m.mirrored())
        mir = lambda p: (p[0]*side, p[1], p[2])
        scale = lambda r: tuple(v*k for v in r)
        body, flap, a, b, at = O.wing(scale(WING[0]), scale(WING[1]), lambda x, y, _: w.uv(y*f, x))
        wing = ship.part(f"wing_{tag}")
        wing.join(fix(body))
        skin = list(wing.f)
        if fine():
            up = (0, 0, 1)
            for u, c in ((.18, .22), (.80, .26)):
                q = np.array(at(u, c, 1))+(0, 0, .031)
                e = np.cross(np.subtract(at(u, c+.05, 1), at(u, c-.05, 1)), np.subtract(at(u+.05, c, 1), at(u-.05, c, 1)))
                e = e*np.sign(e[2])
                n_ = np.array((e[0]*side, e[1], e[2]))
                word = O.lay(K.letters("NO STEP", .09*k**.5, pal("#D9DAD6", .6), "Barlow-SemiBold.ttf"), mir(q), n_, (0, 1, 0))
                wing.join(O.raised(O.on_mesh(word, wing, skin, n_, .008, False), n_, .03))
        O.hinged(ship, f"flap_{tag}", fix(flap), mir(a), mir(b), f"flap_{tag}", -35*side)
        p = [np.array(at(u, c, 1))+(0, 0, .026) for u, c in ((.14, .40), (.14, .70), (.74, .70), (.74, .40))]
        panel = O.slab4(p, .02, 0, O.DARK)
        if fine():
            for t in np.linspace(.12, .88, 6):                   # ribs that glow when shedding heat
                a0, b0 = p[0]+(p[3]-p[0])*t, p[1]+(p[2]-p[1])*t
                panel.join(O.beam(a0+(0, 0, .022), b0+(0, 0, .022), .02, "darkmetal"))
        O.hinged(ship, f"panel_{tag}", fix(panel), mir(p[0]), mir(p[3]), "panels", -62*side)
        t, other = paint.tails[side < 0], paint.tails[side > 0]
        body, flap, a, b, tail_at = O.wing(scale(TAIL[0]), scale(TAIL[1]), lambda x, y, up: t.uv(y*f, x) if up < 0 else other.uv(-y*f, x), under="paint", plates=(2, 1))
        place = T(1.42*k, 0, 1.02*k) @ rot("y", -64)
        to = lambda p: mir((place @ np.r_[p, 1])[:3])
        tail = ship.part(f"tail_{tag}")
        tail.join(fix(body.moved(place)))
        skin = list(tail.f)
        if fine():                                             # number on both faces, reading right on each
            for f, up_ in ((1, 1), (-1, -1)):
                loc = lambda u, c: np.array(to(np.array(tail_at(u, c, f))))
                c0 = loc(.52, .52)
                n_ = np.cross(loc(.52, .6)-loc(.52, .44), loc(.62, .52)-loc(.42, .52))
                n_ *= np.sign(n_[0]*side*-f)
                n_ /= np.linalg.norm(n_)
                num = O.lay(K.letters(paint.number, .46*k, pal("#E4E6E4", .55)), c0+n_*.030, n_, loc(.62, .52)-loc(.42, .52))
                tail.join(O.raised(O.on_mesh(num, tail, skin, n_, .008, False), n_, .03))
        O.hinged(ship, f"rudder_{tag}", fix(flap.moved(place)), to(a), to(b), f"rudder_{tag}", 30*side)
        out.join(fix(O.saddle(h, 1.05*k, 1.72*k, -7.7*k, -4.2*k, 1.22*k, O.GREY, .14*k, .7*k, .12*k)))
        tip = at(1, .3, 1)
        out.join(P.nav_light("lightgreen" if side > 0 else "lightred", .05*k).turned("y", 90*side).at(tip[0]*side, tip[1], tip[2]-.05*k))
        ship.lamp(f"light_nav_{tag}", (tip[0]*side*1.03, tip[1], tip[2]), "#54F08A" if side > 0 else "#FF3A26", .6, 5, "nav")

        # chin pod: gun in front, forward lift rocket behind it
        xl, yl, rl = (1.45 if k < 1.2 else 1.40)*k, 3.06*k, .25*k      # clear of the belly armour, which reaches into a bell further in
        body = O.pod(h, 2.08*k, 2.2*k, 5.05*k, [(-1.0*k, .10*k, .25*k, 1.1*k), (-.52*k, 0, 0, 0), (.10*k, .22*k, .7*k, .9*k)], [O.DARK, O.GREY], .2*k)
        if lod < 2:
            lift = (xl-rl*1.04, xl+rl*1.04, yl-rl*1.04, yl+rl*1.04)
            O.open_face(body, -1.0*k, [lift], O.DARK)
            out.join(fix(O.shaft(*lift, -1.0*k, [(yl, -.62*k), (yl+.01, -.62*k)], ribs=False)))
        out.join(fix(body))
        tilt = np.array([.62, 0, .22])/math.hypot(.62, .22)
        if fine():
            face = lambda y, z, o=0: np.array([2.08*k-.22*k*(z*k+.52*k)/(.62*k), y*k, z*k])+tilt*o
            out.join(fix(O.lay(O.bolted(.64*k, .30*k, O.DGREY, .014, .16), face(3.55, -.26), tilt, (0, 0, 1))))
            out.join(fix(O.lay(O.bolted(.52*k, .34*k, O.DGREY, .014, .16), face(2.86, -.28), tilt, (0, 0, 1))))
            out.join(O.lay(K.letters("LIFT HERE", .045, pal("#D9DAD6", .6), "Barlow-SemiBold.ttf"), mir(face(2.86, -.28, .0165)), mir(tilt), (0, 0, 1)))
        # wedge of armour the gun comes out of
        g0 = guns["y"]
        out.join(fix(O.wedge((guns["x"]-.24*k, g0-.75*k), (guns["x"]+.24*k, g0+.10*k), -.42*k, .10*k, O.DGREY, .05*k, .03*k, .10*k, .16*k)))
        O.lift_engine(ship, f"engine_lift_front_{tag}", side*xl, yl, -.98*k, rl, across=True)
        g = ship.part(f"gun_{tag}", (side*guns["x"], guns["y"], -.2*k))
        g.join(guns["mesh"]())
        out.join(fix(O.pod(h, 2.05*k, -6.0*k, -2.3*k, [(-1.06*k, 0, 0, 0), (-.40*k, .10*k, .3*k, .3*k)], O.DARK, .12*k)))
        # small jets: nose, tail, up, down
        for n, y, z, d in (("nose_side", 6.3, -.25, (side, 0, 0)), ("tail_side", -7.1, .35, (side, 0, .25))):
            x = h.half_width(y*k+h.o, z*k)*side
            O.jets(ship, f"engine_{n}_{tag}", (x+side*(.05 if n == "tail_side" else .01), y*k, z*k), d)   # aft the hull leans out over the cups
        O.jets(ship, f"engine_top_{tag}", (side*.62*k, -7.0*k, 1.17*k), (0, 0, 1))
        O.jets(ship, f"engine_under_{tag}", (side*.62*k, -7.0*k, -.98*k), (0, 0, -1))
        yl = 5.05*k-.9*k*.42
        out.join(O.lay(flood(k**.5), (side*1.36*k, yl+.05, (-.52+.62*.42)*k), (0, 1, 0), (0, 0, 1)))
        ship.lamp(f"light_landing_{tag}", (side*1.55*k, 4.9*k, -.1*k), "#FFF4E0", 3, 60, "landing", (0, .8, -.6))

    # canopy
    c = O.canopy([(y0, y1, abs(h.point(y0+h.o, h.cq(4))[0]), h.point(y0+h.o, h.cq(4))[2]+.02, w, None) for y0, y1, w in canopy_rows], canopy_z)
    y0, z0 = canopy_rows[0][0], h.point(canopy_rows[0][0]+h.o, h.cq(4))[2]
    lid = ship.part("hatch_canopy", (0, y0, z0))
    lid.join(c.at(0, -y0, -z0))
    ship.moves(lid, "hatch_canopy", turn=50, axis="x")

    # back: spine, hatches, aerials
    if lod < 2:
        out.join(O.wedge((-.20*k, -7.4*k), (.20*k, canopy_rows[0][0]-.1), 1.24*k, 1.42*k if k < 1.2 else 1.36*k, O.DGREY, .07*k, .06*k, .5*k, .4*k) if not roof_free else
                 O.wedge((-.20*k, -7.4*k), (.20*k, roof_free[0]), 1.2*k, 1.36*k, O.DGREY, .07*k, .06*k, .2*k, .4*k))
    if fine():
        for x, y, w, l in ((.55, -3.2, .34, .5), (-.55, -1.4, .3, .42), (.55, -.2, .26, .34), (-.55, -4.0, .34, .34)):
            z = 1.29*k-max(0, -y-.3)*.0166*k
            z = h.point(y*k+h.o, .5)[2]+.034
            slope = (h.point((y+.2)*k+h.o, .5)[2]-h.point((y-.2)*k+h.o, .5)[2])/(.4*k)
            m = O.bolted(w*k, l*k, O.DGREY, .022, .15).join(O.handle(.14, O.YELLOW, .010, .04).at(0, -l*k*.22, .022)).join(O.words(("VENT", "OIL", "POWER", "AIR")[int(abs(y*10)) % 4], .035, screws=False).at(0, l*k*.18, .022))
            out.join(O.lay(m, (x*k, y*k, z), (0, -slope, 1), (0, 1, 0)))
        for x, y, hh in ((.32, 1.0, .5), (-.36, .4, .32)):
            out.join(O.wedge((x*k-.03, y*k-.14), (x*k+.03, y*k+.14), 1.24*k, 1.24*k+hh, O.DGREY, .01, .012, .02, .12))
        out.join(P.cyl(.07*k, .12*k, STEEL, 14).turned("x", -90).at(0, h.s1-h.o-.02, -.42*k))
        for s0 in (1, -1):
            out.join(probe((s0*.4*k, 6.9*k, -.3*k), (s0*.42*k, 7.9*k, -.32*k), .012*k))

    pts = [h.point(s0, q0) for s0 in h.st for q0 in h.corners()[:-1]]
    ship.shape("hull", pts)
    for side, tag in ((1, "right"), (-1, "left")):
        ship.shape(f"wing_{tag}", [(side*x*k, y*k, (z+d*t/2)*k) for x, le, te, z, t in WING for y in (le, te) for d in (-1, 1)])
        ship.shape(f"tail_{tag}", [(side*(1.42+.44*x)*k, y*k, (1.02+.9*x)*k+d*.1) for x, le, te, _, _ in TAIL for y in (le, te) for d in (-1, 1)])


def markings(h, plating, paint, k):
    """Stencils on the plates, and the handling rings on the back."""
    if not fine():
        return
    hot = pal("#C2622D", .55)
    for port in (False, True):
        q = lambda s, z: h.q_at(s, z, port)
        for s, z, t, high, mat in ((6.6, .45, "OSTRELL HEAVY", .13, None), (10.6, .45, "RESCUE", .10, None),
                                   (7.9, .5, "NO STEP", .08, None), (3.4, .45, "FUEL 2", .08, None), (5.0, .25, "LIFT HERE", .07, None),
                                   (13.6, -.12, "SCANNER", .07, None), (.6, .45, "HOT", .16, hot), (2.4, .45, "KEEP CLEAR", .10, hot),
                                   (11.0, -.45, "PATTERN", .07, None), (7.4, -.55, "DRAIN", .06, None), (4.6, -.5, "EARTH", .06, None)):
            plating.say(t, s*k, q(s*k, z*k), high*k**.5, mat)
        o = h.cq(4, port)
        plating.say(paint.name, 7.2*k, .5+(o-.5)*.5, .10*k**.5)
    for s, c in ((5.9, hot), (4.4, pal("#D9DAD6", .6))):
        for cell, m, _ in plating.placed:
            a = .5-(.5-h.cq(4))*.45
            if cell[0]+.2*k < s*k < cell[1]-.2*k and cell[2] < a < cell[3]:
                r = P.ring(P.rounded(.28*k, .28*k, .139*k, 8), P.rounded(.19*k, .19*k, .094*k, 8), 0, .001, c)
                r.f = r.f[::4]
                m.join(K.on_skin(r, h, s*k, a, False, plating.lift+.003))


def cockpit(ship, h, s0, s1, z0, z1, top, y_step, y_seat, y_dash, steps=1, name="cockpit"):
    """The pilot's tub under the canopy: low floor by the door at z0, raised floor z1 at the seat."""
    from shipkit import rooms
    ins, o = ship.inside, h.o
    ship.walls = h
    step = y_step+o
    ins.join(rooms.floor(h, s0, step+.02, z0, .1, "deckdark")).join(rooms.floor(h, step, s1, z1, .1, "deckdark"))
    w = lambda y, z: h.half_width(y+o, z, .14)
    a, b = w(y_step, z0)+.03, w(y_step, z1)+.03                 # the rise from wall to wall
    ins.add([(-a, y_step, z0), (a, y_step, z0), (b, y_step, z1), (-b, y_step, z1)], [(0, 1, 2, 3)], O.DGREY)
    ins.join(P.box(2*b-.10, .05, .03, O.YELLOW, .004, (0, y_step+.015, z1-.010)))
    if fine():
        ins.join(O.front(O.louvre(.5, (z1-z0)*.5/steps, 3), -min(.75, a-.35), y_step, z0+(z1-z0)*.5)).join(O.front(O.bolted(.5, (z1-z0)*.55/steps, O.RIB, .010, .2), min(.75, a-.35), y_step, z0+(z1-z0)*.5))
    for i in range(steps-1):                                    # steps up to the raised floor
        z, yy = z0+(z1-z0)*(i+1)/steps, y_step-(steps-1-i)*.3
        ins.join(P.box(.8, .29, .03, "grate", .004, (0, yy+.145, z-.015))).join(P.box(.8, .035, .036, O.YELLOW, .004, (0, yy+.012, z-.016)))
        for e in (-1, 1):
            ins.join(P.box(.03, .27, z-z0-.03, O.DGREY, .004, (e*.385, yy+.145, (z+z0-.03)/2)))
        ins.join(P.box(.74, .02, z-z0-.03, O.DGREY, .002, (0, yy+.03, (z+z0-.03)/2)))
        ship.solid((0, yy+.15, (z0+z)/2), (.8, .3, z-z0), kind="floor")
    ship.solid((0, (s0-o+y_step)/2, z0-.06), (3.4, y_step-s0+o, .12), kind="floor")
    ship.solid((0, (y_step+s1-o)/2, (z0-.1+z1)/2), (3.4, s1-o-y_step, z1-z0+.1), kind="floor")
    brow = lambda s: h.point(s, h.cq(4))[2]-.005
    ins.join(O.lining(h, s0, step, z0, brow, .13, "panelgrey")).join(O.lining(h, step, s1, z1, brow, .13, "panelgrey"))
    for port in (False, True):
        e = -1 if port else 1
        n = max(2, round((s1-s0)/.8))
        for i in range(n):
            a, b = s0-o+(s1-s0)*i/n, s0-o+(s1-s0)*(i+1)/n
            zf = z0 if b <= y_step+.05 else z1
            for lo, hi in ((zf, zf+.9), (zf+.9, top)):
                hw = min(max(.45, w(y, min(z, h.point(y+o, h.cq(4))[2]-.05))) for y in (a, b) for z in (lo+.05, min(hi, zf+1.6)))
                ship.solid((e*(hw+.15), (a+b)/2, (lo+hi)/2), (.3, b-a, hi-lo))
    if fine():
        at = [s for s in np.linspace(s0+.14, s1-.4, max(3, round((s1-s0)/.95)+1)) if not any(abs(s-q) < .08 for q in (step,))]
        for s in at:
            ins.join(O.rib(h, s, z0 if s < step else z1, O.clamp_z(h, s, 3)+.02, .13, .05, .06))
        for i, (a, b) in enumerate(zip(at, at[1:])):           # bolted covers and vents between the frames
            if b-a < .35 or a < step < b:
                continue
            for e in (1, -1):
                zf, zt = (z0 if b < step else z1), brow((a+b)/2)
                chine = O.clamp_z(h, (a+b)/2, 2)
                for lo, hi, m in ((zf, chine, O.bolted), (chine, zt, O.louvre if (i+e) % 2 else O.bolted)):
                    if hi-lo > .34:
                        size = ((b-a)*.66, min(.42, (hi-lo)*.62))
                        g = m(*size, O.RIB, .010, .18) if m is O.bolted else m(*size)
                        ins.join(g.moved(O.wall_frame(h, (a+b)/2-o, (lo+hi)/2, e, .13)))
    ins.join(rooms.wall(h, s1, z1, h.point(s1, 0.5)[2], .11, "darkmetal", (), False))
    ship.solid((0, s1-o, z1+.6), (2, .1, 1.4))
    ship.room(name, "Cockpit", (-w(y_seat, z1+.4), s0-o, z0), (w(y_seat, z1+.4), s1-o, top), 0)

    # seat on a plinth, dash, stick and levers
    p = .10
    ins.join(P.box(.56, .66, p, O.DGREY, .015, (0, y_seat, z1+p/2)))
    if fine():
        ins.join(K.bolts([(a*.25, y_seat+b*.30, z1+p) for a in (-1, 1) for b in (-1, 1)], .010, .008))
    ins.join(O.seat().at(0, y_seat, z1+p))
    ship.solid((0, y_seat, z1+.32), (.56, .6, .64), kind="furniture")
    ship.seat("seat_pilot", (0, y_seat, z1+p+.52), (0, y_seat+.04, z1+p+1.32), "pilot")
    zt = z1+p+.98
    far = .62                                                  # the top narrows where the canopy does
    if brow(y_dash+.43+o) < zt+.05:
        far = min(far, abs(h.point(y_dash+.43+o, h.cq(4))[0])-.10)
    half = .62                                                 # and so does all of it where the canopy's sills come down past it
    if brow(y_dash+.1+o) < zt+.05:
        half = min(half, abs(h.point(y_dash+.1+o, h.cq(4))[0])-.07)
        far = min(far, half)
    dash = P.slab([(-min(half, far+.05), y_dash-.07), (min(half, far+.05), y_dash-.07), (far, y_dash+.43), (-far, y_dash+.43)], zt-.045, zt+.045, O.BLACK).join(P.box(2*half-.06, .06, .52, O.DGREY, .015).turned("x", -14).at(0, y_dash+.05, zt-.30))
    dash.join(P.box(.36, .30, zt-z1-.45, O.DGREY, .012, (0, y_dash+.20, (zt-.45+z1)/2))).join(P.box(.50, .42, .02, STEEL, .004, (0, y_dash+.20, z1+.010)))
    for e in (-1, 1):                                          # braces out to the cabin's sides
        yy, zz = y_dash+.24, zt-.18
        x = w(yy, min(zz, brow(yy+o)-.04))+.01
        if x > .60:
            dash.join(P.box(.05, .08, .16, O.DGREY, .006, (e*(half-.09), yy, zt-.12))).join(P.rod((e*(half-.09), yy, zz), (e*(x+.05), yy, min(zz, brow(yy+o)-.06)), .018, STEEL, 14))
    ins.join(dash)
    ship.solid((0, y_dash+.25, z1+.6), (1.3, .5, 1.1), kind="furniture")
    for i, (x, ww, hh) in enumerate(((.19-half+.03, .34, .26), (0, .36, .30), (half-.22, .34, .26))):
        O.screen(ship, f"screen_pilot_{i+1}", (x, y_dash-.04, zt-.27), (-x*.35, -1, .25), ww, hh)
    if fine():
        for x in (-.20, .20):                                  # rudder pedals on their bar
            ins.join(P.rod((x*.5, y_dash+.04, z1+.16), (x, y_dash+.04, z1+.16), .014, STEEL, 12))
            ins.join(P.rod((x, y_dash+.04, z1+.16), (x, y_dash-.10, z1+.20), .012, STEEL, 12))
            ins.join(P.box(.12, .02, .17, "darkmetal", .005).turned("x", -28).at(x, y_dash-.12, z1+.22))
            for q in (-.05, 0, .05):
                ins.join(P.box(.115, .008, .010, O.BLACK, .002).turned("x", -28).at(x, y_dash-.132+q*.47, z1+.22+q*.88))
        for x, v in ((-.12, .4), (-.04, .7), (.04, .55), (.12, .3)):   # stand-by dials under the middle screen
            ins.join(O.front(O.gauge(.030, v), x, y_dash+.034, zt-.62))
        ins.join(P.box(.36, .05, .12, O.BLACK, .008, (0, y_dash+.06, zt-.62)))
        ins.join(O.handle(.7, O.ORANGE, .012, .04).at(0, y_dash+.02, zt+.045))
        for x in (-.10, -.04, .03, .11):                       # cables from the dash into the nose
            ins.join(P.tube([(x, y_dash+.34, zt-.55), (x, y_dash+.44, zt-.75), (x*.8, y_dash+.42, z1+.02)], .010, (O.BLACK, O.ORANGE, STEEL, O.BLACK)[int(x*50) % 4], 8, .08))
    for e in (-1, 1):                                          # side desks, standing on the floor
        side = P.box(.20, .75, .14, O.DGREY, .015, (0, 0, .72)).join(P.box(.15, .55, .65, O.DGREY, .008, (e*.015, 0, .325))).join(P.box(.20, .62, .015, STEEL, .003, (0, 0, .0075)))
        if fine():
            side.join(O.switches(.17, .36, 7+e).at(0, -.17, .79)).join(O.front(O.louvre(.36, .20, 4)).turned("z", -90*e).at(e*-.060, 0, .40))
            side.join(P.lathe([(.05, 0), (.045, .012), (.030, .022), (.018, .045)], "rubber", 24).at(-e*.04, .24, .79))
        ins.join(side.at(e*.46, y_seat+.18, z1))
    stick = ship.part("stick_pilot", (.42, y_seat+.42, z1+.80), where="inside")
    stick.join(P.rod((0, 0, 0), (0, .02, .13), .012, STEEL, 12)).join(P.lathe([(.016, 0), (.021, .02), (.018, .06), (.022, .10), (.018, .118), (0, .122)], O.BLACK, 20).at(0, .02, .11))
    stick.join(P.box(.012, .012, .008, O.RED, .002, (0, .012, .233))).join(P.box(.010, .016, .026, O.RED, .003, (0, .042, .20)))
    ship.moves(stick, "stick", turn=20, axis="x")
    lev = ship.part("lever_throttle", (-.42, y_seat+.30, z1+.80), where="inside")
    lev.join(P.rod((0, 0, 0), (0, 0, .11), .012, STEEL, 12)).join(P.cyl(.022, .09, O.ORANGE, 20, bevel=.006).turned("y", 90).at(-.045, 0, .125))
    ship.moves(lev, "lever_throttle", turn=-50, axis="x")
    ship.lamp("light_cockpit", (0, y_seat-.6, zt+.35), "#E6ECFF", .35, 3)
    ins.join(P.rod((.06-half, y_dash-.072, zt-.045), (half-.06, y_dash-.072, zt-.045), .004, "lightcool", 8))       # a line under the dash's edge
    ship.lamp("light_dash", (0, y_dash-.35, zt+.06), "#E6ECFF", .9, 2.4)
    ship.mark("canopy", (0, y_seat, top))
