"""Patchwork Union Stray "Small Thanks", 10 m tow boat.

A lifeboat's cabin slung between two engines that never met before, a wall of tyres on the nose for
shoving, and a tow boom on the back. No wings: it stands on four lift engines and pays for it in fuel.
Sizes, feet and engines follow data/ships/stray.ron.
"""
import functools
import numpy as np
from shipkit.print import printed
from shipkit import Atlas, Hull, Mesh, Ship, T, chain, detail, fine, fittings as F, parts, prims as P, rooms, rot
from shipkit.mats import BLACK, COPPER, DARK, GREY, RED, STEEL, YELLOW, pal
from . import patchwork as W

LENGTH, ORIGIN, GROUND = 10.0, 5.0, -2.7
FLOOR, CEIL = -1.0, 1.18
y = lambda s: s-ORIGIN

HULL = Hull([(1.2, 1.36, -1.22, 1.30, 0, 4, 6), (2.0, 1.5, -1.36, 1.5, 0, 4, 6), (7.5, 1.5, -1.36, 1.56, 0, 4, 6),
             (8.6, 1.34, -1.32, 1.22, -.1, 3.2, 5), (9.4, 1.12, -1.2, .75, -.45, 3, 4)], ORIGIN, round_nose=.45)
Q = lambda s, z, port=False: HULL.q_at(s, z, port)
DOOR = (4.75, 5.65, Q(5.2, FLOOR), Q(5.2, 1.04))
GLASS = (7.95, 9.385, Q(8.5, -.12), Q(8.5, -.12, True))
SIDE = [(6.35, 7.35, Q(6.9, .15), Q(6.9, .8)), (6.35, 7.35, Q(6.9, .8, True), Q(6.9, .15, True))]
BUNKW = (2.6, 3.1, Q(2.9, .35, True), Q(2.9, .05, True))
BUNKW = (2.6, 3.1, min(BUNKW[2:]), max(BUNKW[2:]))
PZ, PX = .32, 2.27                                           # the main engines
THRUST = ((7.78, .92), (4.2, .92))                           # small thrusters: s, height


@functools.cache
def paint():
    at = Atlas(2048, 2048, W.CREAM, seed=31)
    hull = at.region(1300, 1080, (1.2, 9.4), (0, 1))
    W.grime(hull, 110, 160, "a")
    sh = W.Sheets(at, 150, np.random.default_rng(31))
    sh.add("yellow", cell=(.75, .55))
    sh.add("slate", cell=(.8, .5))
    sh.add("mixed", cell=(.5, .4))
    sh.sign("name", "TOW FIRST ASK LATER", 2.0, .2, W.CREAM, W.RUST, size=.62)
    skin = W.Plating(HULL, [(1.2, 3.1, "green"), (3.1, 4.6, "mixed"), (4.6, 7.6, "orange"), (7.6, 9.4, "cream")], (.8, .088), .115, hull, 31,
                     [DOOR, GLASS, *SIDE, BUNKW], 0,
                     [(3.55, 4.05, Q(4, -.80), Q(4, -.25), W.CREAM), (6.75, 7.4, .415, .455, W.GREYP), (4.75, 5.3, .40, .44, W.GREEN),
                      (5.95, 6.45, .60, .645, W.BLUE), (7.70, 7.92, Q(7.8, -.7, True), Q(7.8, -.95, True), W.ORANGE)])
    return at, hull, sh, skin


def outside(ship, hull, sh, skin):
    out = ship.outside
    holes = skin.holes
    s_lines = HULL.lines((.3, .7, 1.6)[detail()], [e for h in holes for e in h[:2]])
    q_lines = HULL.qlines((64, 24, 14)[detail()], [e for h in holes for e in h[2:]])
    out.join(skin.skin(s_lines, q_lines))
    for g in holes[1:]:
        out.join(HULL.patch(*g, "glass", None, thick=.03, gap=0, inner="glass", step=.14))
        out.join(HULL.jamb(*g, .07, YELLOW if g is GLASS else STEEL, .14))
    out.join(HULL.jamb(*DOOR, .14, YELLOW, .14))
    ring = [HULL.point(1.2, q) for q in q_lines[:-1]]        # tail bulkhead
    out.add(ring, [tuple(range(len(ring)))], "darkmetal")
    # welded hoops where one donor stops and the next starts, and the window frames
    if detail() < 2:
        n = 81 if fine() else 21
        for s, mat, r in ((1.95, STEEL, .035), (3.1, YELLOW, .05), (4.6, YELLOW, .05), (7.6, YELLOW, .05)):
            run = []
            for p in [HULL.point(s, q, .01) for q in np.linspace(0, 1, n)]+[None]:
                # the hoop at the rear lift rockets stops short of their bells: it ends up in the box, and under the belly
                if p is not None and not (s == 3.1 and -1.28 < p[2] < -.93 and abs(p[0]) > 1.29):
                    run.append(p)
                else:
                    if len(run) > 1:
                        out.join(P.tube(run, r, mat, 10))
                    run = []
        for q in np.linspace(GLASS[2], GLASS[3], 6)[1:-1]:
            out.join(P.tube([HULL.point(s, q, .004) for s in np.linspace(GLASS[0], GLASS[1], 13)], .030, YELLOW, 10))
        for s in GLASS[:2]:
            out.join(P.tube([HULL.point(s, q, .006) for q in np.linspace(GLASS[2], GLASS[3], 49 if fine() else 13)], .036, YELLOW, 10))
        for q in GLASS[2:]:
            out.join(P.tube([HULL.point(s, q, .006) for s in np.linspace(GLASS[0], GLASS[1], 13)], .036, YELLOW, 10))
        for a, b, c, d in SIDE+[BUNKW]:
            ln = [(a, q) for q in np.linspace((c+d)/2, d, 6)]+[(s, d) for s in np.linspace(a, b, 5)[1:]]+[(b, q) for q in np.linspace(d, c, 9)[1:]]+[(s, c) for s in np.linspace(b, a, 5)[1:]]+[(a, q) for q in np.linspace(c, (c+d)/2, 6)[1:]]
            out.join(P.tube([HULL.point(*p, .01) for p in ln], .025, STEEL, 10))
    if fine():
        for q in (.42, .58):                                 # wipers: spindle, arm and blade
            a, b = np.array(HULL.point(9.22, q, .02)), np.array(HULL.point(8.62, q+.012, .035))
            out.join(P.rod(a, b, .009, STEEL, 8)).join(P.cyl(.03, .08, DARK, 14).moved(P.between(HULL.point(9.22, q, -.04), HULL.point(9.22, q, 1))))
            out.join(P.tube([HULL.point(s, q+.020*(s-8.62)/.4-.004, .016) for s in np.linspace(8.45, 8.95, 6)], .008, BLACK, 8))
        skin_say = lambda *a, **k: out.join(skin.say(*a, **k))
        skin_say("SMALL THANKS", 6.62, -.03, .15, pal(W.RUST, .5), .092, seed=1, back=W.CREAM, pad=.035)
        skin_say("SMALL", 5.30, .50, .32, pal(W.RUST, .5), .160, True, 3)
        skin_say("THANKS", 5.30, .04, .32, pal(W.RUST, .5), .138, True, 4)
        out.join(skin.raised(4.76, 5.84, Q(5.3, .78, True), Q(5.3, -.24, True), "paint:"+W.CREAM, .006, .16, .05))

    pusher(ship, sh)
    engines(ship, sh)
    lifts(ship, sh)
    legs(ship)
    tow(ship, sh, skin)
    tail(ship, sh)
    if fine():
        for s, z, m in ((4.2, 1.42, "lightred"), (4.2, 1.42, "lightgreen")):
            q = Q(s, z, m == "lightred")
            out.join(skin.on(P.nav_light(m), s, q))
        for s, z in THRUST:
            for port in (False, True):
                out.join(skin.on(P.thruster_block(1, 2, .16, .05), s, Q(s, z, port)))
        for z in np.arange(-.86, .62, .28):                  # rungs up the left side
            out.join(skin.on(W.grip(.30, YELLOW, .013, .07).turned("z", 90), 6.09, Q(6.09, z, True)))
        for s, z, port, w, h, c in ((7.78, -.55, False, .24, .3, W.OCHRE), (4.05, -.98, True, .5, .22, W.CREAM), (2.55, -.95, False, .34, .24, W.OCHRE), (8.45, -.62, True, .4, .24, W.ORANGE)):
            out.join(skin.on(W.hatch(h, w, c).turned("z", 90 if port else -90), s, Q(s, z, port)))
    for sg in (-1, 1):
        ship.engine(f"engine_small_{'right' if sg > 0 else 'left'}", (sg*1.52, y(THRUST[0][0]), .92), (sg, 0, 0), .05, "small")
    for k, x in enumerate((-.6, .6)):
        ship.lamp(f"light_work_{k+1}", (x, y(7.5), 1.80), "#FFF4E0", 3, 60, "landing", (0, 1, -.45))
    ship.lamp("light_nav_left", (-1.05, y(4.2), 1.5), "#FF3A26", .4, 5, "nav")
    ship.lamp("light_nav_right", (1.05, y(4.2), 1.5), "#54F08A", .4, 5, "nav")
    ship.mark("tow_hook", (0, y(1.55)-2.0, 4.6))
    ship.mark("push_plate", (0, y(10), -.78))
    ship.mark("cam_belly", (0, 0, -1.40))                     # the flight screen looks straight down from here
    entry(ship)
    ship.shape("hull", [HULL.point(s, q) for s in (1.2, 2, 7.5, 8.6, 9.3) for q in (0, .12, .25, .38, .5, .62, .75, .88)])
    ship.shape("buffer", [(x, y(s), z) for x in (-1.5, 1.5) for s in (9.7, 10) for z in (-1.43, -.11)])
    for sg, n in ((1, "right"), (-1, "left")):
        ship.shape("engine_"+n, [(sg*PX+a, y(s), PZ+b) for a in (-.6, .6) for b in (-.6, .6) for s in (0, 4.1)])


def pusher(ship, sh):
    """The front of the ship is a buffer: a braced frame, a plate, eight old tyres bolted to it."""
    out, f = ship.outside, 9.86
    for x in (-1.05, 1.05):
        for z0, z1 in ((-.95, -1.1), (-.35, -.4)):
            a, b = (x*.9, y(8.5), z0), (x, y(f-.09), z1)
            out.join(P.rod(a, b, .075, YELLOW, 12)).join(W.through(HULL, a, b, .075))
            if fine():
                out.join(P.box(.26, .02, .26, YELLOW, .004, (x, y(f-.115), z1))).join(P.lathe([(.0, 0), (.095, 0), (.080, .03), (.075, .031)], W.BEAD, 18).turned("x", 90).at(x, y(f-.125), z1))
    for a, b in (((-1.03, y(f-.4), -1.06), (1.03, y(f-.4), -.39)), ((1.03, y(f-.47), -1.06), (-1.03, y(f-.47), -.39))):
        out.join(P.rod(a, b, .042, YELLOW, 10))
    plate = ship.part("push_plate", (0, y(f), -.26))
    plate.join(sh.box("yellow", 3.0, .12, 1.3, (0, -.04, -.52)))
    for k in range(4):
        for j in range(2):
            t = W.tyre(.315, .16) if fine() else P.cyl(.315, .16, "rubber", 12)
            plate.join(t.turned("z", (k*37+j*61) % 90-45).turned("x", -90).at(-1.08+k*.72, .021, -.85+j*.655))
    if fine():
        for x in (-1.2, 1.2):                                # grab rails stand on the top edge
            plate.join(P.tube([(x-.22, -.04, .13), (x-.22, -.04, .32), (x+.22, -.04, .32), (x+.22, -.04, .13)], .017, STEEL, 10, .05))
            for e in (-.22, .22):
                plate.join(W.flange(.017).at(x+e, -.04, .13))
        for x in (-1.05, 1.05):                              # through bolts of the frame
            for z in (-.84, -.14):
                plate.join(W._face(W.bolts([(x+a*.10, z+b*.10, 0) for a in (-1, 1) for b in (-1, 1)], .014, .012)).turned("z", 180).at(0, .021, 0))


def engines(ship, sh):
    """Two engines from two dead ships, on welded outriggers."""
    out, turn = ship.outside, rot("x", -90)
    yel = [(.40, 0), (.62, .12), (.69, .35), (.69, 1.45), (.69, 2.5), (.62, 2.9), (.38, 3.2), (.18, 3.27), (0, 3.28)]
    sla = [(.44, 0), (.72, .25), (.72, 1.3), (.72, 2.3), (.52, 3.0), (.22, 3.3), (0, 3.3)]
    out.join(sh.drum("yellow", yel, 32, cap0=True), chain(T(PX, y(.95), PZ), turn))
    out.join(_facet(sh, sla, 8), chain(T(-PX, y(.95), PZ), turn))
    for k, x in ((1, -PX), (2, PX)):
        b = parts.bell(.60, 1.0, .36, 56) if detail() < 2 else P.bell(.60, 1.0, .36, "darkmetal", 3)
        if k == 2:
            b.f = [(i, COPPER if m == "darkmetal" else m, s, u) for i, m, s, u in b.f]
        out.join(b, chain(T(x, y(0), PZ), turn))
        ship.engine(f"engine_main_{k}", (x, y(0), PZ), (0, -1, 0), .60)
        sg = np.sign(x)
        for s in (1.7, 3.7):                                 # outriggers: a beam over, a strut under
            top, low = PZ+.42, PZ-.42
            out.join(P.box(.74, .16, .16, YELLOW, .02, (sg*1.84, y(s), top)))
            a, e = np.array((sg*1.35, y(s), -.82)), np.array((sg*2.02, y(s), low))
            out.join(P.rod(a, e, .055, YELLOW, 12)).join(W.through(HULL, a, e, .055))
            if fine():
                out.join(P.box(.03, .30, .30, YELLOW, .004, (sg*1.500, y(s), top)))                       # foot plate on the hull
                out.join(W.bolts([(y(s)+u*.11, top+v*.11, 0) for u in (-1, 1) for v in (-1, 1)], .014, .012).moved(np.array([[0, 0, sg, sg*1.515], [1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 0, 1.0]])))
                out.join(P.box(.34, .22, .02, YELLOW, .003, (sg*2.05, y(s), top+.085)))
        if fine():
            p = [(sg*1.30, y(2.3), 1.15), (sg*1.72, y(2.3), 1.24), (sg*2.12, y(2.3), 1.16), (sg*2.2, y(2.3), .80)]
            out.join(W.pipes(p, 3, .032, .10, k, (0, 1, 0), ends=False))
            for j in range(3):
                q = .032*(1, .7, 1.2)[(j+k) % 3]
                o = np.array((0, .10*j, 0))
                out.join(W.through(HULL, np.array((sg*1.2, y(2.3), 1.13))+o, np.array(p[1])+o, q, STEEL, .07)).join(W.cuff(np.array((sg*2.17, y(2.3), .985-.012*(k == 1)))+o, np.array(p[2])+o, q, STEEL, .07))
            for s in (1.25, 2.42, 3.32):                     # hoops, round or eight-sided like what they hold together
                if k == 2:
                    out.join(P.lathe([(.688, -.035), (.712, -.030), (.712, .030), (.688, .035)], STEEL, 48), chain(T(x, y(s), PZ), turn))
                else:
                    g = P.lathe([(.718, -.035), (.746, -.030), (.746, .030), (.718, .035)], pal(W.RUST), 7+1, smooth=False).turned("z", 22.5)
                    out.join(g, chain(T(x, y(s), PZ), turn))
                out.join(P.box(.05, .09, .06, DARK, .006, (x+sg*(.700 if k == 1 else .72), y(s), PZ)))                          # clamp screw
            z = PZ+(.665 if k == 1 else .69)
            out.join(W.hatch(.5, .62, W.CREAM if k == 1 else W.GREEN).turned("z", 90).at(x+sg*.02, y(2.86) if k == 2 else y(1.85), z-.004))
            for s, h, w in ((2.0, .34, .5), (2.95, .30, .30)):                                                                     # service doors facing whoever stands beside it
                r0 = .665 if k == 1 else .690
                g = W.hatch(h, w, W.OCHRE if k == 1 else W.CREAM).turned("z", -90*sg)
                out.join(g.at(0, 0, r0-.014).turned("y", sg*90) if k == 1 else g.at(0, 0, r0-.020).turned("y", sg*90), T(x, y(s), PZ))
            for a in (-60, 180, 60):                         # feed lines from the cowl down to the bell
                c, t = np.cos(np.radians(a)), np.sin(np.radians(a))
                q = lambda r, s: (x+r*c, y(s), PZ+r*t)
                out.join(P.tube([q(.50, 1.05), q(.66, .92), q(.52, .76), q(.36, .72)], .026, (STEEL, COPPER)[k % 2], 10, .06)).join(W.cuff(q(.53, 1.028), q(.66, .92), .026, STEEL, .05))
            out.join(P.tube([(x, y(3.95), PZ+.35), (x, y(4.05), PZ+.42), (x, y(3.80), PZ+.58), (x, y(3.72), PZ+.50)], .016, STEEL, 10, .04))


def _facet(sh, prof, n):
    """An engine cover from a maker that does not do curves."""
    m = Mesh()
    a = [np.pi*(2*k+1)/n for k in range(n)]
    for (r0, z0), (r1, z1) in zip(prof, prof[1:]):
        for k in range(n):
            b, c = a[k], a[(k+1) % n]
            p = lambda r, t, z: (r*np.cos(t), r*np.sin(t), z)
            if r1 < 1e-6:
                continue
            m.join(sh.quad("slate", p(r0, b, z0), p(r0, c, z0), p(r1, c, z1), p(r1, b, z1)))
            if fine():
                m.join(P.tube([p(r0+.002, b, z0), p(r1+.002, b, z1)], .012, W.BEAD, 6))
    r, z = prof[0]
    m.add([(r*np.cos(t), r*np.sin(t), z) for t in a], [tuple(range(n))[::-1]], "darkmetal")
    r, z = prof[-2]
    return m.add([(r*np.cos(t), r*np.sin(t), z) for t in a], [tuple(range(n))], "darkmetal")


def lifts(ship, sh):
    """Four of a kind for once, in boxes that are not."""
    out = ship.outside
    for i, (x, s) in enumerate(((1.656, 6.8), (-1.656, 6.8), (1.656, 3.2), (-1.656, 3.2))):
        z, sg = -1.2, np.sign(x)
        bx = x*1.045
        out.join(sh.box(("mixed", "yellow", "slate", "mixed")[i], .60, .86, .62, (bx, y(s), z+.52), skip="z"))
        out.join(P.box(.585, .845, .02, DARK, 0, (bx, y(s), z+.222)))
        out.join((parts.bell(.29, .26, .4, 40) if fine() else P.bell(.29, .26, .4, hoops=2, n=24)).at(x, y(s), z))
        if fine():
            out.join(P.lathe([(.27, -.012), (.27, 0), (.17, 0)], STEEL, 32).at(x, y(s), z+.211)).join(W.bolts(parts.round_about(.245, 10), .011, .010).turned("x", 180).at(x, y(s), z+.2115))
            out.join(W.hatch(.40, .56, (W.CREAM, W.SLATE, W.ORANGE, W.GREEN)[i]).turned("z", 90).at(bx, y(s), z+.832))
            for e in (-.32, .32):                            # straps that hang the box on the hull
                out.join(P.box(.62, .06, .012, STEEL, .002, (bx-sg*.02, y(s+e), z+.840))).join(P.box(.012, .06, .60, STEEL, .002, (bx+sg*.308, y(s+e), z+.53)))
                out.join(P.box(.016, .10, .20, STEEL, .003, (sg*1.497, y(s+e), z+.93))).join(W.bolts([(y(s+e), z+v, 0) for v in (.90, .99)], .012, .010).moved(np.array([[0, 0, sg, sg*1.505], [1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 0, 1.0]])))
            out.join(P.box(.014, .32, .30, STEEL, .003, (bx+sg*.305, y(s-.03), z+.48)))     # a closed plate: slats over a rocket look like an intake
            out.join(P.tube([(bx+sg*.30, y(s+.20), z+.70), (bx+sg*.36, y(s+.20), z+.70), (bx+sg*.36, y(s+.20), z+.28), (bx+sg*.30, y(s+.20), z+.28)], .014, COPPER, 10, .04))
        ship.engine(f"engine_lift_{i+1}", (x, y(s), z), (0, 0, -1), .29, "lift")


def legs(ship):
    """They slide straight up into sleeves clamped to the hull."""
    out = ship.outside
    for n, x, s in (("front_right", 1.932, 8.0), ("front_left", -1.932, 8.0), ("rear_left", -1.932, 2.0), ("rear_right", 1.932, 2.0)):
        sg = np.sign(x)
        top = .45 if s > 5 else -.28
        out.join(W.sleeve(top, -1.0).at(x, y(s), 0))
        for z in (-.80, top-.18):                            # clamp round the sleeve, arm, plate on the hull
            h = HULL.half_width(s, z)
            out.join(P.box(1.80-h, .20, .16, YELLOW, .015, (sg*(h+1.80)/2, y(s), z)))
            if detail() < 2:
                out.join(P.lathe([(.150, -.08), (.178, -.076), (.178, .076), (.150, .08)], YELLOW, 28).at(x, y(s), z))
            if fine():
                out.join(P.box(.022, .34, .28, YELLOW, .004, (sg*(h+.004), y(s), z))).join(W.bolts([(y(s)+u*.135, z+v*.10, 0) for u in (-1, 1) for v in (-1, 1)], .013, .012).moved(np.array([[0, 0, sg, sg*(h+.015)], [1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 0, 1.0]])))
                for v in (-.045, .045):
                    out.join(P.cyl(.012, .025, STEEL, 6).turned("y", sg*90).at(x+sg*.176, y(s), z+v))
        if s > 5:
            a, b = (sg*1.40, y(s-.42), -.42), (x, y(s-.02), .02)
            out.join(P.rod(a, b, .040, STEEL, 10)).join(W.through(HULL, a, b, .040, STEEL))
        leg = ship.part("gear_"+n, (x, y(s), -1.0))
        L = -GROUND-1.0
        leg.join(W.pad_leg(L).turned("z", 90-sg*90)) if fine() else leg.join(P.cyl(.095, L-.08+.1, STEEL, 14).at(z=-L+.08)).join(P.lathe([(.42, 0), (.42, .04), (.36, .1), (.13, .2), (0, .2)], "darkmetal", 20, cap0=True).at(z=-L))
        ship.moves(leg, "gear", slide=-1.3, axis="z", rest=1)
        ship.foot("gear_"+n, (x, y(s), GROUND))


def tow(ship, sh, skin):
    """Winch, boom and hook along the back, lamps over the cab, and what is strapped down between."""
    out = ship.outside
    out.join(P.box(1.5, 2.9, .05, "grate", .01, (0, y(2.75), 1.60)))
    for x in (-.7, .7):
        out.join(P.box(.09, 2.9, .10, YELLOW, .01, (x, y(2.75), 1.53)))
        for s in (1.5, 2.7, 3.9):                            # feet down to the hull
            q = .5-(.5-Q(s, 1.3))*.62
            p = HULL.point(s, q if x > 0 else 1-q)
            out.join(P.box(.10, .12, 1.52-p[2]+.03, YELLOW, .008, (x, y(s), (1.52+p[2]-.03)/2)))
    if detail() < 2:
        out.join(W.winch(.62, .2).at(0, y(3.75), 1.625))
    for x in (-.34, .34):                                    # pivot cheeks
        out.join(P.slab([(-.20, 0), (.20, 0), (.08, .34), (.05, .40), (-.05, .40), (-.08, .34)], -.02, .02, YELLOW).moved(np.array([[0, 0, 1, x], [1, 0, 0, y(1.55)], [0, 1, 0, 1.625], [0, 0, 0, 1.0]])))
        if fine():
            out.join(P.box(.14, .44, .016, YELLOW, .003, (x, y(1.55), 1.633))).join(P.cyl(.055, .03, STEEL, 20, bevel=.004).turned("y", 90 if x > 0 else -90).at(x+np.sign(x)*.018, y(1.55), 1.95))
            out.join(W.bolts([(x+np.sign(x)*.05, y(1.55+e), 1.641) for e in (-.17, .17)], .012, .010))
    boom = ship.part("crane", (0, y(1.55), 1.95))
    boom.join(W.lattice((0, 0, 0), (0, 3.6, .06), .42, .3, 7, YELLOW, .028, .6, sides=10, plates=True))
    boom.join(P.rod((-.34, 0, 0), (.34, 0, 0), .035, DARK, 14))
    if detail() < 2:
        for x in (-.10, .10):                                # head sheave between plates
            boom.join(P.slab(P.rounded(.34, .30, .08), -.008, .008, YELLOW).moved(np.array([[0, 0, 1, x], [1, 0, 0, 3.66], [0, 1, 0, .04], [0, 0, 0, 1.0]])))
        boom.join(P.lathe([(0, -.035), (.13, -.035), (.13, -.028), (.105, 0), (.13, .028), (.13, .035), (0, .035)], STEEL, 28).turned("y", 90).at(0, 3.70, .04)).join(P.rod((-.13, 3.70, .04), (.13, 3.70, .04), .02, DARK, 12))
    if fine():
        rope = [(0, 2.2, .165), (0, 3.55, .180), (0, 3.70, .178), (0, 3.80, .11), (0, 3.822, .02), (0, 3.822, -.06)]
        boom.join(P.tube(rope, .008, STEEL, 8)).join(P.cyl(.03, .05, STEEL, 12).turned("x", -90).at(0, 2.16, .165)).join(P.box(.26, .04, .03, YELLOW, .004, (0, 2.18, .148)))
        boom.join(W.hook(.02).turned("z", 90).at(0, 3.822, -.02))
    ship.moves(boom, "crane", turn=125, axis="x")            # up and over the stern
    if detail() == 2:
        return
    # crutch the boom lies in, light bar, bottle, locker, aerial
    for x in (-.24, .24):
        out.join(P.tube([(x*1.4, y(4.62), 1.50), (x, y(4.62), 1.80), (x, y(4.62), 1.94)], .022, YELLOW, 10, .06))
    out.join(P.rod((-.25, y(4.62), 1.805), (.25, y(4.62), 1.805), .026, "rubber", 12))
    roof = lambda s, x: next(p[2] for p in (HULL.point(s, q if x > 0 else 1-q) for q in np.linspace(.5, .3, 81)) if abs(p[0]) >= abs(x)-.012)
    out.join(P.rod((-.86, y(7.3), 1.68), (.86, y(7.3), 1.68), .026, YELLOW, 12))
    for x in (-.80, 0, .80):
        z = roof(7.3, x)
        out.join(P.rod((x, y(7.3), z-.01), (x, y(7.3), 1.68), .018, YELLOW, 10)).join(W.flange(.018, YELLOW).at(x, y(7.3), z-.002))
    for x in (-.6, -.2, .2, .6):
        out.join((W.worklamp(.085) if fine() else P.cyl(.09, .12, DARK, 12).turned("x", -90).at(0, 0, .16)).at(x, y(7.3), 1.70))
    out.join(W.flask(.16, 1.1, W.CREAM).at(.88, y(6.35), roof(6.35, .88)-.03))
    z = roof(5.45, -.72)
    if fine():
        out.join(W.toolbox(.62, .34, .30, W.BLUE).turned("z", 90).at(-.72, y(5.45), z-.012))
        for s in (5.27, 5.63):
            out.join(P.tube([(-.93, y(s), z-.06), (-.905, y(s), z+.17), (-.80, y(s), z+.300), (-.64, y(s), z+.300), (-.535, y(s), z+.17), (-.51, y(s), z+.0)], .008, pal(W.OCHRE, .9), 6, .03))
        q = 1-Q(6.2, 1.3)
        p = np.array(HULL.point(6.2, q))
        out.join(skin.on(W.flange(.02, STEEL), 6.2, q)).join(P.lathe([(.020, 0), (.022, .05), (.012, .10), (.006, .13), (.004, .9), (0, .905)], BLACK, 10).turned("x", 14).at(*(p-(0, 0, .01))))
    else:
        out.join(P.box(.34, .62, .3, pal(W.BLUE), .03, (-.72, y(5.45), z+.15)))


def tail(ship, sh):
    out, b = ship.outside, y(1.2)
    if not fine():
        return
    out.join(sh.box("mixed", 1.5, .06, 1.25, (.22, b-.028, -.05)))                    # access plate over the plumbing, bolted all round
    out.join(W._face(W.bolts([(.22+x, z, 0) for x in np.linspace(-.70, .70, 7) for z in (-.625, .525)]+[(.22+x, z, 0) for x in (-.70, .70) for z in np.linspace(-.42, .32, 4)], .016, .012)).at(0, b-.060, 0))
    out.join(W._face(W.hatch(.5, .34, W.OCHRE)).at(.55, b-.060, -.28)).join(W._face(W.hatch(.36, .46, W.GREEN)).at(-.06, b-.060, -.18))
    out.join(W.flask(.17, 1.0, W.CREAM).turned("x", 90).at(-.92, b, -.22))        # bottle on end, saddles against the bulkhead
    p = [(-.92, b-.22, .30), (-.92, b-.22, .42), (-.30, b-.22, .42), (-.30, b-.055, .42)]
    out.join(P.tube(p, .024, COPPER, 10, .06)).join(W.collar(.024).turned("x", 90).at(-.30, b-.058, .42)).join(P.lathe([(.024, 0), (.04, .002), (.04, .04), (.024, .042)], STEEL, 14).at(-.92, b-.22, .30))
    out.join(W._face(W.valve(.06, RED, .06)).at(-.62, b-.235, .42)).join(P.rod((-.62, b-.24, .42), (-.62, b, .42), .012, STEEL, 8))
    out.join(sh.plate("name").at(0, b-.013, 1.04))
    for x in (-.62, 1.06):                                   # tail lamps in cages
        g = P.box(.20, .02, .12, DARK, .003, (0, -.01, 0)).join(P.box(.17, .035, .09, "lightred", .010, (0, -.030, 0)))
        for q in (-.05, .05):
            g.join(P.tube([(q, -.01, -.055), (q, -.058, -.045), (q, -.058, .045), (q, -.01, .055)], .005, STEEL, 8, .015))
        out.join(g.at(x, b, .74))
    for x in (-.55, .55):                                    # tow eyes on doubler plates
        out.join(P.box(.26, .03, .26, pal(W.ORANGE), .006, (x, b-.015, -.90))).join(W._face(W.bolts([(x+u*.10, -.90+v*.10, 0) for u in (-1, 1) for v in (-1, 1)], .015, .012)).at(0, b-.030, 0))
        out.join(P.tube([(x-.045, b-.02, -.90), (x-.045, b-.10, -.90), (x-.03, b-.155, -.90), (x+.03, b-.155, -.90), (x+.045, b-.10, -.90), (x+.045, b-.02, -.90)], .020, STEEL, 12, .03))


def entry(ship):
    """The leaf lifts, the steps swing down."""
    h = HULL.point(5.2, DOOR[3])
    leaf = ship.part("door_entry", h)
    back = [-c for c in h]
    leaf.join(HULL.patch(*DOOR, "paint:"+W.ORANGE, ship.hull_uv, step=.16).at(*back))
    if fine():
        k = W.Plating(HULL, [(4.75, 5.65, "orange")], (9, 9), .1, None, 1, patches=0)
        g = Mesh()
        a, b, c, d = DOOR
        p = HULL.perimeter(5.2)
        for s0, s1, q0, q1 in ((a+.03, b-.03, c+.03/p, c+.09/p), (a+.03, b-.03, d-.09/p, d-.03/p), (a+.03, a+.09, c+.09/p, d-.09/p), (b-.09, b-.03, c+.09/p, d-.09/p), (a+.09, b-.09, (c+d)/2-.03/p, (c+d)/2+.03/p)):
            g.join(k.raised(s0, s1, q0, q1, pal(W.CREAM, .55), .012, .17, uv=False))          # pressed frame riveted on
        g.join(k.on(W.porthole(.14, deep=.05), 5.2, Q(5.2, .45), .0))
        g.join(k.on(F.door_handle().turned("z", 180), 5.48, Q(5.48, -.10), .0)).join(k.on(P.handle(.28, RED), 5.0, Q(5.0, -.35), .0))
        inner = Mesh().join(k.on(W.porthole(.14, inside=True).moved(np.diag([1.0, 1, -1, 1])), 5.2, Q(5.2, .45), -.06))
        leaf.join(g.join(inner).at(*back))
    ship.moves(leaf, "door_entry", turn=-100, axis="y", end=.6)
    x0 = HULL.half_width(5.2, FLOOR)-.02
    W.airstair(ship, "step_entry", (x0, y(5.2), FLOOR), GROUND, .72, 1.75, "door_entry", rail=.5, wire=STEEL)
    ship.door("door_entry", (x0, y(5.2), FLOOR), (.88, 2.02), ("cabin", "outside"), airtight=True, seconds=3)
    ship.solid((1.46, y(5.2), 0), (.12, .9, 2.0), door="door_entry")
    ship.solid((1.36, y(5.2), FLOOR-.06), (.3, .9, .12), kind="floor")
    ship.entry("entry", (x0+2.6, y(5.2), GROUND), "door_entry")
    F.door_button(ship, "door_entry", (1.70, y(6.0), -1.22), (1, 0, 0), YELLOW, .40)


def inside(ship, sh):
    ins = ship.inside
    if not fine():
        return
    MID = 4.3
    W.room(ship, HULL, "cabin", "Cabin", MID, 8.75, FLOOR, CEIL, 0, holes=[DOOR, *SIDE, (7.95, 8.75, GLASS[2], .49), (7.95, 8.75, .51, GLASS[3])],
               wall_mat="lining", floor_mat="grate", ceil_mat="canvas", ceil_hole=(7.95, 8.75, -2, 2))
    W.room(ship, HULL, "bunk", "Engine room and bunk", 1.45, MID, FLOOR, CEIL, 0, holes=[BUNKW], wall_mat="plate", floor_mat="deck", ceil_mat="ribbed")
    rooms.partition(ship, HULL, 1.45, FLOOR, CEIL, mats=("lining", "plate"))
    leaf, stripe, frame = W.STYLE["harrow"]
    rooms.partition(ship, HULL, MID, FLOOR, CEIL, [dict(name="door_bunk", x=.35, w=.86, h=1.98, joins=("bunk", "cabin"), slide=-1, stripe=stripe, frame=frame)], mats=("plate", pal(W.TEAL, .7)))
    rooms.partition(ship, HULL, 8.75, FLOOR, -.06)
    ship.solid((0, y(8.8), .7), (3, .1, 1.0))
    ins.join(rooms.floor(HULL, 8.70, 9.385, -.075, .03, pal("#2A2927", .85), step=.1))      # shelf under the windscreen
    for g in SIDE+[BUNKW]:                                   # inside edge of the windows
        ins.join(W.inner(HULL, g, .155, STEEL))
        a, b = y(g[0]), y(g[1])
        ship.solid((np.sign(.5-g[2])*1.45, (a+b)/2, .45), (.1, b-a, 1.0))
        ship.solid((np.sign(.5-g[2])*1.45, (a+b)/2, -.5), (.1, b-a, 1.0))
    ins.join(W.inner(HULL, DOOR, .165, YELLOW))
    # welded ribs, no two hoops from the same boat
    for s, m in ((5.76, YELLOW), (7.62, YELLOW), (2.35, pal(W.RUST)), (3.45, YELLOW)):
        side = [HULL.point(s, q, -.17) for q in np.linspace(Q(s, FLOOR), Q(s, CEIL-.02), 17)]
        ins.join(P.tube(side+[(-p[0], p[1], p[2]) for p in side[::-1]], .035, m, 12, .05))
        for sg in (-1, 1):
            ins.join(P.box(.12, .14, .012, m, .002, (sg*(side[0][0]-.01), side[0][1], FLOOR+.006)))
    for z in (FLOOR, CEIL):
        W.seal(ship, HULL, MID, 7.9, z, "lining", [DOOR] if z < 0 else ())
        W.seal(ship, HULL, 1.45, MID, z, "plate")
    walls(ship)
    cabin(ship)
    engine_bunk(ship)


def walls(ship):
    """Cover strips, odd plates, window trims and conduit over the bare lining."""
    kit = {}
    for port in (False, True):
        k = kit["cabin", port] = W.WallKit(ship, HULL, 4.35, 8.70, FLOOR, CEIL, port, .14, seed=5+port)
        k.trim(SIDE[port])
        if port:
            k.keep.append((4.4, 6.1, -1, -.10))
        else:
            k.trim(DOOR, YELLOW, .035, .016, False)
        k.keep += [(7.86, 9, -.2, 2), (7.55, 7.69, -2, 2), (5.69, 5.83, -2, 2)]
        k.strips([6.23] if port else [6.28], [-.36], STEEL)
        k = kit["bunk", port] = W.WallKit(ship, HULL, 1.50, 4.25, FLOOR, CEIL, port, .14, seed=8+port)
        if port:
            k.trim(BUNKW)
        k.keep += [(2.28, 2.42, -2, 2), (3.38, 3.52, -2, 2)]
        k.strips([1.62, 4.12], [.62], pal("#6F6240", .55, .3))
        k.conduit(.80, .011, 3)
    c, p = kit["cabin", False], kit["cabin", True]
    c.plate(6.40, 7.45, -.88, -.42, pal(W.OCHRE, .6))
    c.plate(7.74, 8.30, -.72, -.30, pal(W.GREEN, .6))
    p.plate(4.45, 5.0, .15, .75, pal(W.ORANGE, .6))
    p.plate(6.40, 7.45, -.88, -.42, pal(W.CREAM, .6))
    kit["bunk", True].plate(3.62, 4.05, -.1, .5, pal(W.GREYP, .55, .2))
    kit["bunk", True].box(3.835, .2, printed("patchwork", "w_paint", hold="four", lean=2), .012)
    c.conduit(.88, .011, 2, 5.90, 7.55)
    p.conduit(.92, .011, 2, 5.90, 7.55)
    c.box(6.05, .22, power_box())
    c.box(5.98, -.90, W.extinguisher())
    c.box(4.52, .12, W.switchbox())
    p.box(5.62, .50, scrubber())
    ship.term("term_power", (1.2, y(6.05), .1), "power", (-1, 0, 0))
    ship.term("term_door", (1.2, y(4.52), .1), "door_entry", (-1, 0, 0))
    ship.term("term_air", (-1.0, y(5.6), .5), "air_plant", (1, 0, 0))


def power_box():
    """Breaker box with its door off: back at y = 0, facing -Y, centred."""
    m = P.box(.38, .10, .46, pal(W.GREYP, .5, .2), .008, (0, -.05, 0)).join(P.box(.35, .004, .43, DARK, 0, (0, -.101, 0)))
    m.join(W._works("power", .40, .12, .40, 5).at(0, -.128, -.20))
    for x in (-.10, 0, .10):
        m.join(P.cyl(.015, .32, (STEEL, BLACK, STEEL)[int(x*10)+1], 10).at(x, -.05, .23)).join(W.collar(.015).at(x, -.05, .23))
    return m


def scrubber():
    """Air plant for one or two people: a pair of canisters in a cradle. Back at y = 0, facing -Y, centred."""
    m = P.box(.74, .02, .40, DARK, .004, (0, -.01, 0))
    for z, c in ((.095, W.CREAM), (-.095, W.GREEN)):
        g = P.lathe([(.05, 0), (.075, .02), (.080, .05), (.080, .45), (.075, .48), (.05, .50)], pal(c, .45), 24, True, True).turned("y", 90)
        m.join(g.at(-.31, -.11, z))
        for x in (-.20, .08):
            m.join(P.lathe([(.080, -.012), (.086, -.010), (.086, .010), (.080, .012)], STEEL, 24).turned("y", 90).at(x, -.11, z)).join(P.box(.02, .08, .05, STEEL, .002, (x, -.05, z)))
        m.join(P.tube([(.18, -.11, z), (.25, -.11, z), (.27, -.11, z*.3), (.27, -.11, 0)], .024, pal("#2A2A28", .8), 12, .05))
    m.join(P.cyl(.05, .06, STEEL, 20).turned("x", 90).at(.27, -.06, 0)).join(P.rod((.27, -.12, 0), (.27, -.02, 0), .034, STEEL, 16)).join(W._face(W.gauge(.034, 30)).at(.27, -.122, 0))
    return m


def cabin(ship):
    ins = ship.inside
    # the helm: pilot left, one spare seat
    W.helm(ship, -.5, y(7.35), FLOOR, lift=.2, style=(YELLOW, pal(W.GREEN, .9), "leather"), load=1)
    ins.join(W.pilot_seat(STEEL, pal(W.ORANGE, .9), "canvas").at(.68, y(7.15), FLOOR))
    ship.solid((.68, y(7.1), FLOOR+.3), (.56, .56, .6), kind="furniture")
    ship.seat("seat_tow", (.68, y(7.15), FLOOR+.52), (.68, y(7.23), FLOOR+1.24), "engineer")
    W.put(ship, W.console(.9, pal(W.ORANGE), seed=9), .74, y(8.13), FLOOR, 0, (.9, .5, .8))
    W.screen(ship, "tow", .93, y(8.27), FLOOR+.95, 24, 0, .36)
    ship.term("term_crane", (.72, y(8.0), FLOOR+.8), "crane", (0, -1, 0))
    # left wall: galley the size of a suitcase, and a locker
    W.against(ship, W.galley(1.0, pal(W.TEAL, .6), False), -1.34, y(5.56), FLOOR, 90, (1.0, .6, .9))
    ins.join(W.plant(.62, 1).at(-1.16, y(5.16), FLOOR+.878))
    lock = W.locker(.6, 1.8, .36, pal(W.GREEN, .6)).join(printed("patchwork", "w_part", hold="tape", lean=-2).at(-.05, -.3588, 1.27))
    W.against(ship, lock, -1.33, y(4.70), FLOOR, 90, (.6, .38, 1.8))
    ship.term("term_locker", (-1.0, y(4.72), 0), "locker", (1, 0, 0))
    ins.join(W.pipes([(-.95, y(4.36), CEIL-.10), (-.95, y(7.30), CEIL-.10), (-.95, y(7.30), CEIL)], 3, .022, .075, 0, (1, 0, 0), wall=(0, 0, .10)))
    for k, x in enumerate((-.15, .1, .3)):                   # things that hang and swing
        z = CEIL-.055-.10-.05*k
        ins.join(P.rod((x, y(7.62), CEIL-.05), (x, y(7.62), z), .0025, BLACK, 6))
        ins.join(P.lathe([(0, 0), (.022, .006), (.030, .030), (.018, .055), (.006, .066), (0, .068)], pal((W.ORANGE, W.CREAM, W.BLUE)[k], .5), 14).at(x, y(7.62), z-.066))
    ship.term("term_scanner", (.2, y(8.0), FLOOR+.8), "scanner", (0, -1, 0))
    ship.crate_slot((.55, y(5.85), FLOOR), .8)
    W.light(ship, "cabin", .1, y(5.3), CEIL, reach=4)
    W.light(ship, "helm", 0, y(6.7), CEIL, False, .45, 4, .5, 90)


def engine_bunk(ship):
    """Aft: bunk on the reactor's warm side, every part bay in reach."""
    ins, up = ship.inside, CEIL-FLOOR
    W.put(ship, W.bunk(W.ORANGE, 1, 1.75), -.90, y(2.97), FLOOR, 0, (.86, 1.82, .7))
    ship.term("term_bunk", (-.6, y(3.0), FLOOR+.7), "bunk", (1, 0, 0))
    ins.join(W.boots().turned("z", 90).at(-.32, y(3.62), FLOOR))
    W.put(ship, W.reactor(.33, 1.5), -.15, y(1.88), FLOOR, 180, (.8, .74, 1.6))
    for w, s, h, c, seed, kind in ((.72, 3.70, 1.55, W.OCHRE, 3, "pump"), (.54, 3.03, 1.35, W.SLATE, 5, "cooler"), (.54, 2.45, 1.35, W.TEAL, 7, "tanks")):
        W.against(ship, W.machine(w, .36, h, pal(c), seed, kind, up), 1.32, y(s), FLOOR, -90, (w, .38, h))
    W.against(ship, W.machine(.6, .34, .86, pal(W.CREAM), 7, "coil"), .85, y(1.52), FLOOR, 180, (.6, .36, 1.76))
    ins.join(W.machine(.6, .34, .88, pal(W.ORANGE), 6, "drive", up-.865).turned("z", 180).at(.85, y(1.52), FLOOR+.865))
    ins.join(W.pipes([(.42, y(1.51), CEIL-.11), (.42, y(4.24), CEIL-.11)], 3, .028, .085, 1, (1, 0, 0), wall=(0, 0, .11)))
    for name, use, p, f in (("reactor", "reactor", (-.1, y(2.35), .0), (0, 1, 0)), ("engines", "engines", (.93, y(3.70), -.3), (-1, 0, 0)),
                            ("cooler", "cooler", (.93, y(3.03), -.3), (-1, 0, 0)), ("tanks", "tanks", (.93, y(2.45), -.3), (-1, 0, 0)),
                            ("shield", "shield", (.85, y(1.95), -.5), (0, 1, 0)), ("drive", "long_drive", (.75, y(1.95), .4), (0, 1, 0))):
        ship.term("term_"+name, p, use, f)
    W.light(ship, "bunk", 0, y(2.9), CEIL, reach=4)


def build():
    ship = Ship("stray", "Patchwork Union", LENGTH, GROUND, flies=("vtol",))
    ship.atlas, hull, sh, skin = paint()
    W.lean(False)
    ship.hull_uv = hull.uv
    outside(ship, hull, sh, skin)
    inside(ship, sh)
    return ship
