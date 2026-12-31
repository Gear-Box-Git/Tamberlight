"""The outside both Stoats share. Sizes are for the 17 m ship; k scales them for the crew version."""
import numpy as np
from shipkit import Atlas, Mesh, T, detail, fine, prims as P, rot
from shipkit.mats import STEEL
from . import ostrell as O


def hull(k, length, origin, rows):
    """rows: (y, half width, belly, roof, chine, roof share) in 17 m sizes."""
    return O.Facet([(y*k+origin, O.section(w*k, b*k, t*k, c*k, roof=r)) for y, w, b, t, c, r in rows], origin, 3)


ROWS = [(-8.5, 1.95, -.70, .95, -.05, .42), (-6.3, 2.10, -1.05, 1.20, -.10, .42), (-.3, 2.10, -1.20, 1.30, -.12, .42),
        (1.5, 1.88, -1.20, 1.25, -.12, .44), (3.7, 1.36, -1.12, .62, -.15, .52), (5.7, .95, -.98, .22, -.22, .48),
        (7.7, .48, -.75, -.10, -.35, .42), (8.5, .15, -.52, -.32, -.42, .42)]
WING = ((1.9, -.6, -6.6, -.08, .34), (4.5, -4.5, -7.1, -.26, .12))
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
        for port in (False, True):
            q = lambda s, z: h.q_at(s, z, port)
            for s, z, t, size in ((12.2*k, .0, number, 34), (6.6*k, .45*k, "OSTRELL HEAVY", 15), (9.9*k, .7*k, "RESCUE", 13),
                                  (8.0*k, .5*k, "NO STEP", 10), (3.4*k, .45*k, "FUEL 2", 11), (5.0*k, .1*k, "LIFT HERE", 9),
                                  (13.6*k, -.12*k, "SCANNER", 9)):
                O.stencil(reg, t, s, q(s, z), size*k**.5, port)
        o = h.cq(4)
        for s, c in ((5.9*k, "#C2622D"), (4.4*k, "#D9DAD6")):     # handling marks on the back
            reg.dot(s, .5-(.5-o)*.45, 15*k, color=c)
            reg.dot(s, .5-(.5-o)*.45, 9*k, color=O.LIGHT)
        reg.text(name, 7.4*k, .5+(.5-o)*.45, 12*k, "#D9DAD6", font="Barlow-SemiBold.ttf")
        for t, s in (("HOT", .9*k), ("KEEP CLEAR", 1.7*k)):
            reg.text(t, s, h.q_at(s, .3*k), 11*k, "#C2622D", font="Barlow-SemiBold.ttf")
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
            w.text("NO STEP", -4.4*k*f, 2.9*k, 12*k, "#D9DAD6", font="Barlow-SemiBold.ttf")
            w.streaks(y0, 1.9*k, y1, 4.4*k, 40, .5, "#2E2D2A", .16)
            self.wings.append(w)
        for port in (False, True):
            f = -1 if port else 1
            y0, y1 = sorted((-8.3*k*f, -4.5*k*f))
            w = self.at.region(int(3.8*k*px), int(1.4*k*px), (y0, y1), (-.04*k, 1.36*k))
            self._skin(w, y0, y1, 0, 1.36*k, 3)
            w.text(number, -6.65*k*f, .55*k, 52*k, "#E4E6E4")
            self.tails.append(w)

    def _skin(self, w, a0, a1, b0, b1, n):
        rng = np.random.default_rng(n)
        a, b = np.linspace(a0, a1, n+2), np.linspace(b0, b1, 4)
        for i in range(n+1):
            for j in range(3):
                r = rng.random()
                w.rect(a[i], b[j], a[i+1], b[j+1], O.MID if r < .22 else "#A3A5A5" if r > .92 else O.LIGHT, rough=.54, metal=.15)
        for x in a[1:-1]:
            w.seam([(x, b0), (x, b1)], 1.6, .8)
        for x in b[1:-1]:
            w.seam([(a0, x), (a1, x)], 1.6, .8)
            w.rivets((a0, x+.05), (a1, x+.05), 16)


def outside(ship, h, plating, paint, k, holes, mid, canopy_rows, canopy_z, guns, roof_free=()):
    """Everything but the way in, the legs and the turrets."""
    out, lod = ship.outside, detail()
    ship.atlas = paint.at
    q = h.qlines(16 if lod == 0 else 1, [e for a in holes for e in a[2:]])
    s = h.lines(1.5*k if lod == 0 else 40, [e for a in holes for e in a[:2]])
    if lod == 0:
        out.join(h.skin(s, q, "darkmetal", holes=holes, out=-.012))
    out.join(h.cap(h.s1, O.DARK, True))
    plating.build(ship, paint.reg.uv, O.groups(h.s1-2.4*k, 1.6*k, mid, h.cq(4), h.cq(2)))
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
        O.hinged(ship, f"flap_{tag}", fix(flap), mir(a), mir(b), f"flap_{tag}", -35*side)
        p = [np.array(at(u, c, 1))+(0, 0, .026) for u, c in ((.14, .40), (.14, .70), (.74, .70), (.74, .40))]
        panel = O.slab4(p, .02, 0, O.DARK)
        if fine():
            for t in np.linspace(.12, .88, 6):                   # ribs that glow when shedding heat
                a0, b0 = p[0]+(p[3]-p[0])*t, p[1]+(p[2]-p[1])*t
                panel.join(O.beam(a0+(0, 0, .022), b0+(0, 0, .022), .02, "darkmetal"))
        O.hinged(ship, f"panel_{tag}", fix(panel), mir(p[0]), mir(p[3]), "panels", -62*side)
        t, other = paint.tails[side < 0], paint.tails[side > 0]
        body, flap, a, b, _ = O.wing(scale(TAIL[0]), scale(TAIL[1]), lambda x, y, up: t.uv(y*f, x) if up < 0 else other.uv(-y*f, x), under="paint", plates=(2, 1))
        place = T(1.42*k, 0, 1.02*k) @ rot("y", -64)
        to = lambda p: mir((place @ np.r_[p, 1])[:3])
        ship.part(f"tail_{tag}").join(fix(body.moved(place)))
        O.hinged(ship, f"rudder_{tag}", fix(flap.moved(place)), to(a), to(b), f"rudder_{tag}", 30*side)
        out.join(fix(O.wedge((1.05*k, -7.7*k), (1.72*k, -4.2*k), .82*k, 1.22*k, O.GREY, .12*k, .14*k, .7*k, .1*k)))
        tip = at(1, .3, 1)
        out.join(P.nav_light("lightgreen" if side > 0 else "lightred", .05*k).turned("y", 90*side).at(tip[0]*side, tip[1], tip[2]-.05*k))
        ship.lamp(f"light_nav_{tag}", (tip[0]*side*1.03, tip[1], tip[2]), "#54F08A" if side > 0 else "#FF3A26", .6, 5, "nav")

        # chin pod: gun in front, forward lift rocket behind it
        pod = O.wedge((1.0*k, 2.2*k), (2.08*k, 5.05*k), -.52*k, .10*k, O.GREY, .2*k, .22*k, .9*k, .7*k)
        pod.join(O.wedge((1.0*k, 2.2*k), (2.08*k, 5.05*k), -.52*k, -1.0*k, O.DARK, .2*k, .10*k, 1.1*k, .25*k))
        # its inner face stops in the thickness of the hull, not in the cabin
        pod.v = [(max(x, h.half_width(y+h.o, max(z, h.point(y+h.o, 0)[2]+.05))-.08), y, z) for x, y, z in pod.v]
        out.join(fix(pod))
        if fine():
            for i in range(6):
                out.join(P.box(.10*k, .10*k, .16*k, O.BLACK, .01, (side*2.02*k, (3.0+i*.19)*k, -.30*k)))
            out.join(P.box(.02, .5*k, .26*k, O.DGREY, .006, (side*2.085*k, 2.72*k, -.36*k)))
        O.lift_engine(ship, f"engine_lift_front_{tag}", side*1.32*k, 3.06*k, -.98*k, .25*k)
        g = ship.part(f"gun_{tag}", (side*guns["x"], guns["y"], -.2*k))
        g.join(guns["mesh"]())
        # belly box: aft lift rocket, main leg
        out.join(fix(O.wedge((.98*k, -5.9*k), (2.0*k, -2.4*k), -1.06*k, -1.47*k, O.DARK, .16*k, .08*k, .3*k, .4*k)))
        out.join(fix(O.wedge((.9*k, -6.0*k), (2.05*k, -2.3*k), -1.1*k, -1.04*k, O.DARK, .16*k)))
        out.join(fix(O.wedge((1.72*k, -6.0*k), (2.05*k, -2.3*k), -1.0*k, -.4*k, O.DARK, .12*k)))
        O.lift_engine(ship, f"engine_lift_rear_{tag}", side*1.32*k, -3.06*k, -1.46*k, .25*k)
        # small jets: nose, tail, up, down
        for n, y, z, d in (("nose_side", 6.3, -.25, (side, 0, 0)), ("tail_side", -7.1, .35, (side, 0, .25))):
            x = h.half_width(y*k+h.o, z*k)*side
            O.jets(ship, f"engine_{n}_{tag}", (x+side*.01, y*k, z*k), d)
        O.jets(ship, f"engine_top_{tag}", (side*.62*k, -7.0*k, 1.17*k), (0, 0, 1))
        O.jets(ship, f"engine_under_{tag}", (side*.62*k, -7.0*k, -.98*k), (0, 0, -1))
        out.join(P.box(.34*k, .06*k, .10*k, "light", .01, (side*1.42*k, 4.62*k, -.22*k)))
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
            out.join(P.box(w*k, l*k, .05, O.DGREY, .012, (x*k, y*k, z+.04)))
            for e in (-1, 1):
                out.join(P.cyl(.02, .02, STEEL, 6).at(x*k+e*w*k*.36, y*k+l*k*.36, z+.06))
        for x, y, hh in ((.32, 1.0, .5), (-.36, .4, .32)):
            out.join(O.wedge((x*k-.03, y*k-.14), (x*k+.03, y*k+.14), 1.24*k, 1.24*k+hh, O.DGREY, .01, .012, .02, .12))
        out.join(P.cyl(.07*k, .12*k, STEEL, 14).turned("x", -90).at(0, h.s1-h.o-.02, -.42*k))
        for s0 in (1, -1):
            out.join(P.rod((s0*.4*k, 6.9*k, -.3*k), (s0*.42*k, 7.9*k, -.32*k), .012*k, STEEL, 6))

    pts = [h.point(s0, q0) for s0 in h.st for q0 in h.corners()[:-1]]
    ship.shape("hull", pts)
    for side, tag in ((1, "right"), (-1, "left")):
        ship.shape(f"wing_{tag}", [(side*x*k, y*k, (z+d*t/2)*k) for x, le, te, z, t in WING for y in (le, te) for d in (-1, 1)])
        ship.shape(f"tail_{tag}", [(side*(1.42+.44*x)*k, y*k, (1.02+.9*x)*k+d*.1) for x, le, te, _, _ in TAIL for y in (le, te) for d in (-1, 1)])


def cockpit(ship, h, s0, s1, z0, z1, top, y_step, y_seat, y_dash, steps=1, name="cockpit"):
    """The pilot's tub under the canopy: low floor by the door at z0, raised floor z1 at the seat."""
    from shipkit import rooms
    ins, o = ship.inside, h.o
    step = y_step+o
    ins.join(rooms.floor(h, s0, step, z0, .1, "deckdark")).join(rooms.floor(h, step, s1, z1, .1, "deckdark"))
    w = lambda y, z: h.half_width(y+o, z, .14)
    riser = min(w(y_step, z0+.05), 1.1)
    for i in range(steps):                                      # steps up to the raised floor
        z = z0+(z1-z0)*(i+1)/steps
        yy = y_step-(steps-1-i)*.3
        ins.join(P.box(riser*2 if i == steps-1 else .8, .04, (z1-z0)/steps, O.YELLOW if i == steps-1 else O.RIB, .005, (0, yy, z-(z1-z0)/steps/2)))
        if i < steps-1:
            ins.join(P.box(.8, .3, .03, "grate", .004, (0, yy+.15, z-.015)))
            ship.solid((0, yy+.15, (z0+z)/2), (.8, .3, z-z0), kind="floor")
    ship.solid((0, (s0-o+y_step)/2, z0-.06), (3.4, y_step-s0+o, .12), kind="floor")
    ship.solid((0, (y_step+s1-o)/2, (z0-.1+z1)/2), (3.4, s1-o-y_step, z1-z0+.1), kind="floor")
    for port in (False, True):
        qs = sorted((h.q_at(step, z0, port), h.cq(4, port)+(.0004 if port else -.0004)))
        ss = h.lines(.5, [step], s0, s1)
        ins.join(h.skin(ss, h.lines(.05, (), *qs), "panelgrey", out=-.13).flipped())
        e = -1 if port else 1
        n = max(2, round((s1-s0)/.8))
        for i in range(n):
            a, b = s0-o+(s1-s0)*i/n, s0-o+(s1-s0)*(i+1)/n
            zf = z0 if b <= y_step+.05 else z1
            for lo, hi in ((zf, zf+.9), (zf+.9, top)):
                hw = min(max(.45, w(y, min(z, h.point(y+o, h.cq(4))[2]-.05))) for y in (a, b) for z in (lo+.05, min(hi, zf+1.6)))
                ship.solid((e*(hw+.15), (a+b)/2, (lo+hi)/2), (.3, b-a, hi-lo))
        if fine():
            for s in np.linspace(s0+.3, s1-.5, max(3, round((s1-s0)/.9))):
                if not s < h.st[3]:
                    ins.join(O.rib(h, s, z1, h.point(s, h.cq(4))[2]-.03, .13, .05, .06))
    ins.join(rooms.wall(h, s1, z1, h.point(s1, 0.5)[2], .11, "darkmetal", (), False))
    ship.solid((0, s1-o, z1+.6), (2, .1, 1.4))
    ship.room(name, "Cockpit", (-w(y_seat, z1+.4), s0-o, z0), (w(y_seat, z1+.4), s1-o, top), 0)

    # seat on a plinth, dash, stick and levers
    p = .10
    ins.join(P.box(.56, .66, p, O.DGREY, .02, (0, y_seat, z1+p/2)))
    ins.join(O.seat().at(0, y_seat, z1+p))
    ship.solid((0, y_seat, z1+.32), (.56, .6, .64), kind="furniture")
    ship.seat("seat_pilot", (0, y_seat, z1+p+.52), (0, y_seat+.04, z1+p+1.32), "pilot")
    zt = z1+p+.98
    ins.join(P.box(1.24, .5, .10, O.BLACK, .03, (0, y_dash+.18, zt)))
    ins.join(P.box(1.18, .06, .52, O.DGREY, .02).turned("x", -14).at(0, y_dash+.05, zt-.30))
    ship.solid((0, y_dash+.25, z1+.6), (1.3, .5, 1.1), kind="furniture")
    for i, (x, ww, hh) in enumerate(((-.40, .34, .26), (0, .36, .30), (.40, .34, .26))):
        O.screen(ship, f"screen_pilot_{i+1}", (x, y_dash-.04, zt-.27), (-x*.35, -1, .25), ww, hh)
    if fine():
        for e in (-1, 1):
            side = P.box(.2, .75, .16, O.DGREY, .02)
            for i in range(5):
                for j in range(2):
                    c = ("lightgreen", O.TAG, O.RED, O.DGREY, "lightamber")[(i*3+j) % 5]
                    side.join(P.box(.03, .03, .03, c, .004, (-.045+j*.09, -.28+i*.09, .09)))
            ins.join(side.at(e*.46, y_seat+.18, z1+.72))
        ins.join(P.handle(.7, O.ORANGE, .012, .04).at(0, y_dash+.02, zt+.05))
        ins.join(P.extinguisher().turned("z", 90).at(-min(.8, w(s0-o+.4, z0+.3)-.05), s0-o+.45, z0+.02))
    stick = ship.part("stick_pilot", (.42, y_seat+.42, z1+.80), where="inside")
    stick.join(P.rod((0, 0, 0), (0, .02, .13), .012, STEEL, 8)).join(P.box(.04, .05, .11, O.BLACK, .012, (0, .02, .17)))
    ship.moves(stick, "stick", turn=20, axis="x")
    lev = ship.part("lever_throttle", (-.42, y_seat+.30, z1+.80), where="inside")
    lev.join(P.rod((0, 0, 0), (0, 0, .11), .012, STEEL, 8)).join(P.box(.05, .09, .04, O.ORANGE, .012, (0, 0, .13)))
    ship.moves(lev, "lever_throttle", turn=-50, axis="x")
    ship.lamp("light_cockpit", (0, y_seat-.6, zt+.35), "#E6ECFF", .35, 3)
    ship.mark("canopy", (0, y_seat, top))
