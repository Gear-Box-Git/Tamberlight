"""Harrow Drudge: a 37 m miner that hangs on its lift engines and digs with the arm on its roof.

Lower deck, tail to nose: engineer's bay, ore hold, ramp bay, workshop. Upper deck: bunks and washroom,
mess, lobby with the side door, cab. The tops of the runners are level with the upper deck.
"""
import functools
import math
import numpy as np
from drudge import harrow as H
from drudge.harrow import CAST, BELLY, SHOULDER, SIDE, ROOF, YELLOW, SOOT, STEEL, section
from shipkit import guns, Ship, fittings as F, T, chain, detail, fine, prims as P, rot
from shipkit.mats import BLACK, DARK, GREY, MIRROR, RED, pal
from shipkit.mesh import Mesh

LENGTH, ORIGIN, GROUND = 37.0, 18.5, -7.7
LOW, LOW_TOP, UP, UP_TOP = -5.2, -2.1, -1.05, 1.55                # floors and ceilings
XL, XU = 3.05, 3.5                                               # half widths of the two decks
S = lambda y: y+ORIGIN

HULL = H.Frame([
    (2.6, section(2.8, 3.5, 2.1, -5.0, -4.0, 1.2, 2.0)),
    (3.4, section(3.2, 3.9, 2.5, -5.5, -4.4, 1.5, 2.4)),
    (29.3, section(3.2, 3.9, 2.5, -5.5, -4.4, 1.5, 2.4)),
    (33.4, section(2.6, 3.3, 2.0, -5.2, -4.1, -1.7, -1.0)),
    (36.2, section(1.8, 2.5, 1.5, -4.6, -3.7, -2.65, -1.95)),
    (37.0, section(1.4, 2.0, 1.15, -4.2, -3.5, -2.85, -2.3))], ORIGIN)


def side_q(z, port=False):
    """q on the upright side at height z, along the straight part of the hull."""
    return HULL.face(SIDE, (z+4.4)/5.9, port)


RAMP = (1.5, 7.0, 1.2)                                           # y of hinge, y of the tip when shut, half width
RQ = HULL.face(BELLY, RAMP[2]/3.2)
DOOR_Y = (7.0, 7.9)
DOOR = (S(DOOR_Y[0]), S(DOOR_Y[1]), side_q(UP), side_q(.95))
WIN = (S(9.15), S(10.35), side_q(-.05), side_q(1.2))
WIN_P = (WIN[0], WIN[1], 1-WIN[3], 1-WIN[2])
MESSWIN = [(S(y), S(y+.8), 1-side_q(.85), 1-side_q(.15)) for y in (-3.6, -2.2)]
GLASS = (29.85, 32.9, HULL.face(SHOULDER, .1), HULL.face(SHOULDER, .1, True))
HOLES = [DOOR, WIN, WIN_P, GLASS, *MESSWIN, (S(RAMP[0]), S(RAMP[1]), 0, RQ), (S(RAMP[0]), S(RAMP[1]), 1-RQ, 1)]
RIBS = (3.5, 5.7, 7.9, 10.1, 12.3, 14.5, 16.7, 18.9, 21.1, 23.3, 25.2, 26.9, 29.3)
DOOR_RIB = 25.2                                                  # the side door slides past here

RX0, RX1, RZ0, RZ1, RY0, RY1 = 3.9, 8.82, -3.3, -1.1, -12.9, 12.9
LIFT_X, LIFT_Y, LIFT_R = 5.21, (-6.66, 6.66), 1.0
FOOT_X, FOOT_Y = 5.88, (-11.1, 11.1)
ARM_AT, BOOM, FORE, ARM_X = (-.34, 8.3, 2.98), 12.4, 12.7, .68
BOOM_UP, FORE_DOWN = -170, 81


RED_PANEL = (12.45, 14.35, .585, .763)                           # s and heights up the side: fuel and air sockets
H.colours(HULL, [(16.7, 25.2, SIDE, .30, .55), (3.5, 5.7, SIDE, 0, .62), (12.3, 14.5, SHOULDER, 0, 1),
                 (7.9, 10.1, SIDE, .55, .78), (23.3, 25.2, ROOF, 0, 1)], 33.4,
          [(H.PAINT["#7E2A20"], *RED_PANEL[:2], SIDE, *RED_PANEL[2:], 0)])


@functools.cache
def paint():
    at = H.picture((4096, 4096), 38, 100)
    reg = at.region(3700, 2900, a=(0, LENGTH), b=(0, 1))
    H.paint_hull(reg, HULL, RIBS, 38)
    side = at.region(2580, 200, a=(-12.9, 12.9), b=(-3.05, -1.2))
    H.dirt(side, -12.9, -3.05, 12.9, -1.2, np.linspace(-12.1, 12.1, 14), [-3.05, -2.1, -1.2], 41, 1)
    lid = at.region(1240, 420, a=(0, 6.2), b=(0, 2.1))
    H.dirt(lid, 0, 0, 6.2, 2.1, np.linspace(0, 6.2, 5), [0, 2.1], 51)
    return at, reg, side, lid


def markings(ship):
    """Lettering and warning bars, as shapes on the skin."""
    o = ship.outside
    for port in (False, True):
        for t, s in (("HAR", 20.0), ("ROW", 22.2)):
            H.say(ship, HULL, t, 42.2-s if port else s, HULL.face(SIDE, .74, port), port, .58, track=.26)
        H.say(ship, HULL, "DR 38", 4.6, side_q(.75, port), port, .30)
        H.say(ship, HULL, "FUEL AND AIR", 13.4, side_q(-.03, port), port, .115, H.WHITE)
        H.say(ship, HULL, "CUTTING HEAT  STAND CLEAR", 28.1, HULL.face(SIDE, .66, port), port, .085)
        H.seams(ship, HULL, [HULL.face(SIDE, .28, port), HULL.face(SIDE, .57, port), HULL.face(ROOF, .42, port)], 3.5, 33.3, HOLES)
    H.warn(ship, HULL, sum(DOOR[:2])/2, side_q(1.10), 1.2, .11)
    for y in (RAMP[0]-.12, RAMP[1]+.12):                         # across the belly at both ends of the ramp
        o.join(P.box(2.7, .16, .010, YELLOW, .002, (0, y, -5.504))).join(H.stripes(2.66, .13, .22, H.INK, .0045).turned("x", 180).at(0, y, -5.508))


def shell(ship, reg):
    o = ship.outside
    o.join(HULL.body("paint", reg.uv, HOLES, step=2.2))
    o.join(HULL.ends(H.PLATE))
    o.join(HULL.ends("tile", aft=False))
    # windscreen over the shoulders and roof, with bars on the corners
    qs = [GLASS[2]]+[q for q in HULL.corners() if GLASS[2] < q < GLASS[3] and q != .5]+[GLASS[3]]
    o.join(HULL.skin([GLASS[0], GLASS[1]], qs, "glass", out=-.05))
    ring = [(GLASS[0], q) for q in qs]+[(GLASS[1], q) for q in qs[::-1]]
    n = len(ring)
    o.join(Mesh().add([HULL.point(*p) for p in ring]+[HULL.point(*p, -.3) for p in ring],
                      [(k, (k+1) % n, n+(k+1) % n, n+k)[::-1] for k in range(n)], DARK))
    for q in qs+[.5]:
        o.join(H.strake(HULL, GLASS[0]-.08, GLASS[1]+.08, q, .17, .07))
    for s in GLASS[:2]:
        o.join(H.hoop(HULL, s, GLASS[2], GLASS[3], .17, .07))
    for w in (WIN, WIN_P, *MESSWIN):
        o.join(HULL.skin(list(w[:2]), list(w[2:]), "glass", out=-.05))
        o.join(HULL.jamb(*w, .4, DARK))
        for q in w[2:]:
            o.join(H.strake(HULL, w[0]-.07, w[1]+.07, q, .13, .05))
        for s in w[:2]:
            o.join(H.hoop(HULL, s, w[2], w[3], .13, .05))
    o.join(HULL.jamb(*DOOR, .4, DARK))
    b0, b1 = HULL.face(1, 0), HULL.face(1, 0, True)
    for k, s in enumerate(RIBS):
        halves = 6.9 < s < 19.8                                  # the drag flaps lie on the roof between
        spans = ((b0, HULL.face(ROOF, 0)-.001), (HULL.face(ROOF, 0, True)+.001, b1)) if halves else ((b0, b1),)
        if s == DOOR_RIB:                                        # stops at the lower track and goes on above the upper one
            spans = ((b0, side_q(UP-.05)), (side_q(1.01), b1))
        for a, b in spans:
            o.join(H.hoop(HULL, s, a, b, .2, .11, H.PLATE if k % 2 or s < 4 else YELLOW))
    for port in (False, True):                                   # pressed bars between the ribs
        for k, (a, b) in enumerate(zip(RIBS[1:-3], RIBS[2:-2])):
            grey = 16 < a < 24
            if not port and b > 25:
                continue
            m = H.PLATE if grey else YELLOW
            if a < 12.2 or a > 14.4:
                o.join(H.ribs_on(HULL, a, b, SIDE, port, 1, .60, .66, .13, .06, m, .3))
                if not (port and 14 < a < 18) and a < 18:
                    o.join(H.ribs_on(HULL, a, b, SIDE, port, 2, .74, .94, .13, .06, YELLOW, .3))
            o.join(H.ribs_on(HULL, a, b, SIDE, port, 1, .04, .14, .13, .06, m, .3))
        if detail() < 2:                                         # service sockets on the red panel
            for k in range(3):
                m = HULL.on(12.9+.5*k, side_q(-.45, port))
                o.join(P.cyl(.14, .06, H.PLATE, 28, bevel=.012), m).join(P.cyl(.085, .16, CAST, 26), m)
                o.join(P.lathe([(0, .16), (.10, .16), (.105, .165), (.105, .205), (.095, .215), (0, .215)], (RED, H.PIPEBLUE, YELLOW)[k], 26), m)
                if fine():
                    o.join(H.bolts(H.parts.round_about(.115, 8, .06), .012, .010), m)
                    o.join(P.box(.20, .03, .03, CAST, .005, (0, 0, .225)), m).join(H.cable([(.10, 0, .17), (.16, -.10, .12), (.13, -.20, .02), (.10, -.21, .0)], .006, STEEL, 7), m)


def runners(ship, side):
    o = ship.outside
    # In this order the first and last leg are on one side, which the facing check needs to see a straight line.
    for x, y in ((1, 0), (-1, 0), (-1, 1), (1, 1)):
        H.leg(ship, f"gear_{'right' if x > 0 else 'left'}_{'front' if y else 'rear'}", x*FOOT_X, FOOT_Y[y], RZ0, GROUND, RZ1-RZ0, .95, .25)
    i = 0
    for x, n in ((1, "right"), (-1, "left")):
        H.runner(ship, RX0-.05, RX1, RY0, RY1, RZ0, RZ1, x, [(LIFT_X, y) for y in LIFT_Y], [(FOOT_X, y) for y in FOOT_Y],
                 r=LIFT_R, pad=.95, taper=.8)
        for y in LIFT_Y:
            i += 1
            H.lift_engine(ship, i, x*LIFT_X, y, RZ0, LIFT_R)
        ship.solid((x*(RX0+RX1)/2, (RY0+RY1)/2, (RZ0+RZ1)/2), (RX1-RX0, RY1-RY0-.8, RZ1-RZ0))
        # rail, with a gap for the ladder on the starboard side
        a, b, e = RY0+.7, RY1-.7, RX1-.12
        runs = [[(4.0, b), (e, b), (e, 4.95)], [(e, 4.05), (e, a), (4.0, a)]] if x > 0 else [[(4.0, b), (e, b), (e, a), (4.0, a)]]
        for r in runs:
            H.walkway(ship, r, RZ1, x, 1.9, 1.05)
            for (ax, ay), (bx, by) in zip(r, r[1:]):
                ship.solid((x*(ax+bx)/2, (ay+by)/2, RZ1+.52), (max(.06, abs(ax-bx)), max(.06, abs(ay-by)), 1.04), kind="rail")
        u = x*(RX1+.006)
        c, d = RY0+.85, RY1-.85
        p = [(u, c, -3.02), (u, d, -3.02), (u, d, -1.24), (u, c, -1.24)]
        bx = (c, -3.02, d, -1.24)
        if x < 0:
            p, bx = [p[1], p[0], p[3], p[2]], (-d, -3.02, -c, -1.24)
        if detail() < 2:
            o.join(H.quad(p, H.PAINT[H.YEL], side, bx))
            o.join(H.on_side(P.box(3.62, 1.70, .004, H.PLATE, 0), x).at(x*(RX1+.0085), -4.655*x, -2.13))
            say = lambda t, high, y, z: o.join(H.on_side(H.words(t, high), x).at(x*(RX1+.011), y, z))
            say("DRUDGE", .22, 0, -1.62)
            for y in (-7.446, 7.446):
                say("LIFT ROCKET", .115, y, -1.52)
                say("KEEP CLEAR", .115, y, -1.74)
        for y, f in ((RY0, -1), (RY1, 1)):
            g = P.box(4.04, .44, .016, YELLOW, .003, (0, 0, .008)).join(H.stripes(3.98, .38, .55, H.INK, .0205))
            o.join((H.back if f > 0 else H.front)(g).at(x*6.4, y, -1.55))
        o.join(P.nav_light("lightgreen" if x > 0 else "lightred", .1).turned("y", 90*x).at(x*(RX1+.004), 11.2, -1.6))
        ship.lamp(f"nav_{n}", (x*9.1, 11.2, -1.6), "#54F08A" if x > 0 else "#FF3A26", .6, 8, "nav")
        if detail() == 2:
            continue
        for y0 in (-9.3, -4.4):                                  # propellant bottles strapped to the walkway
            for k in range(3):
                bot = P.lathe([(0, -1.5), (.3, -1.42), (.42, -1.2), (.42, 1.2), (.3, 1.42), (0, 1.5)], (H.LAG, H.PIPERED, H.LAG)[k], 18)
                o.join(bot.turned("x", 90).at(x*(4.75+.95*k), y0, RZ1+.55))
                o.join(P.rod((x*(4.75+.95*k), y0+1.46, RZ1+.55), (x*(4.75+.95*k), y0+1.60, RZ1+.55), .10, H.BRASS, 6))
                o.join(P.tube([(x*(4.75+.95*k), y0+1.56, RZ1+.55), (x*(4.75+.95*k), y0+1.72, RZ1+.55), (x*(4.75+.95*k), y0+1.72, RZ1+.14)], .035, STEEL, 14, .08))
                if fine():
                    o.join(H.valve(.035, .085).turned("y", -90).turned("z", 90).at(x*(4.75+.95*k), y0+1.72, RZ1+.36))
            o.join(H.pipe([(x*4.15, y0+1.72, RZ1+.12), (x*6.95, y0+1.72, RZ1+.12), (x*6.95, y0+1.72, RZ1)], .06, H.PIPERED, 1.0, flange=1, to=(0, 0, -.12)))
            for q in (-.85, .85):
                o.join(P.box(3.0, .12, .16, YELLOW, .015, (x*5.7, y0+q, RZ1+.08)))
                o.join(P.box(3.0, .12, .06, "darkmetal", .01, (x*5.7, y0+q, RZ1+1.0)))
                for k in range(4):
                    o.join(P.box(.08, .1, .95, "darkmetal", 0, (x*(4.28+.95*k), y0+q, RZ1+.52)))
            ship.solid((x*5.7, y0, RZ1+.52), (3.0, 3.0, 1.04), kind="furniture")
        o.join(H.pipe([(x*4.12, -10.6, RZ1), (x*4.12, -10.6, RZ1+.12), (x*4.12, 5.6, RZ1+.12), (x*4.12, 5.6, RZ1)], .07, H.PIPERED, 1.8, to=(0, 0, -.12)))
        o.join(P.box(1.2, .8, .70, H.YPLATE, .02, (x*7.6, 9.9, RZ1+.35)))
        o.join(H.front(H.hose_coil(.24)).at(x*7.65, 9.5, RZ1+.36)).join(H.front(H.junction(.24, .30)).at(x*7.18, 9.5, RZ1+.36))
        ship.solid((x*7.6, 9.9, RZ1+.36), (1.2, .8, .72), kind="furniture")
    if detail() < 2:                                             # braces under the runners
        for x in (-1, 1):
            for y in (-9.6, -3, 3, 9.6):
                o.join(H.beam((x*3.75, y, -4.6), (x*4.6, y, RZ0+.02), .16, .2, YELLOW))


def ladder(ship):
    """Side ladder in three lengths that slide out of one another, down from the starboard walkway. Comes down with the legs."""
    x, y, step = RX1+.16, 4.5, (RZ1-GROUND)/3
    def rungs(w, m):
        r = P.ladder(step, w, m, .3) if detail() < 2 else P.box(w, .04, step, m, 0, (0, 0, step/2))
        return r.turned("z", 90)
    ship.outside.join(rungs(.62, YELLOW).at(x, y, RZ1-step))
    for z in (RZ1-.15, RZ1-step+.15):
        for s in (-1, 1):
            ship.outside.join(P.box(.2, .05, .05, "darkmetal", 0, (x-.1, y+s*.31, z)))
    for s in (-.42, .42):                                        # wide enough apart to climb between
        ship.outside.join(P.rod((x-.02, y+s*.6, RZ1-.15), (x-.02, y+s, RZ1-.15), .02, YELLOW, 12)).join(P.tube([(x, y+s, RZ1-.1), (x, y+s, RZ1+1.05), (x-.5, y+s, RZ1+1.05), (x-.5, y+s, RZ1)], .02, YELLOW, 12, .12))
    a = ship.part("bay_ladder_mid", (x+.05, y, RZ1-2*step))
    a.join(rungs(.54, YELLOW).at(0, 0, .02))
    ship.moves(a, "gear", slide=-step, axis="z", start=.3, end=1, rest=1)
    b = ship.part("bay_ladder_low", (x+.10, y, RZ1-3*step+.04), parent="bay_ladder_mid")
    b.join(rungs(.46, RED).at(0, 0, .04))
    ship.moves(b, "gear", slide=-step+.04, axis="z", start=.3, end=1, rest=1)
    ship.ladder("ladder_side", (x+.6, y, GROUND), (x-.75, y, RZ1), (1, 0, 0))
    ship.entry("entry_side", (x+1.5, y, GROUND), "gear")


def side_door(ship, reg):
    y = sum(DOOR_Y)/2
    p = ship.part("door_side", (3.9, y, UP))
    p.join(HULL.patch(*DOOR, "paint", reg.uv, inner=CAST).at(-3.9+.21, -y, -UP))
    p.join(P.box(.05, 1.06, 1.985, CAST, .006, (.135, 0, .997)))
    if detail() < 2:
        p.join(H.handwheel(.16).turned("y", 90).at(.21, 0, 1.05)).join(H.on_side(F.handle(.3, RED), -1).at(.11, .3, 1.05)).join(H.on_side(H.handwheel(.13), -1).at(.11, -.05, 1.05))
        for z in (.12, 1.80):
            p.join(P.box(.05, .8, .07, YELLOW, .01, (.23, 0, z)))
        for k in (-.4, .4):                                      # rollers in the rails
            p.join(P.box(.10, .10, .05, STEEL, .006, (.12, k, 1.99)))
    for k in (-.485, .485):                                      # frame the shut door seals against
        ship.outside.join(P.box(.115, .07, 2.0, YELLOW, .006, (3.95, y+k, (UP+.95)/2)))
    ship.moves(p, "door_side", slide=-1.0, axis="y")
    for z in (UP-.03, .99):
        ship.outside.join(P.box(.26, 2.12, .07, "darkmetal", .01, (4.02, y-.5, z)))
    ship.outside.join(P.box(.5, .9, .06, "grate", 0, (3.72, y, UP-.03)))
    ship.door("door_side", (3.9, y, UP), (.9, 2.0), ("lobby", "outside"), airtight=True, seconds=2)
    ship.solid((3.95, y, 0), (.14, .9, 2.0), door="door_side")
    H.door_button(ship, "door_side", (4.10, 8.14, RZ1+1.4), (1, 0, 0), bracket=.15)
    ship.solid((3.74, y, UP-.05), (.5, .9, .1), kind="floor")


def ramp(ship):
    y0, y1, w = RAMP
    ln, drop = y1-y0, LOW-GROUND
    a = math.degrees(math.asin(drop/ln))
    p = ship.part("door_ramp", (0, y0, LOW))
    prof = [(.22, -.32), (ln-.004, -.32), (ln-.004, -.08), (ln-.004, 0), (.004, 0)]   # 4 mm shy of the well all round
    v = [(s*(w-.004), y, z) for s in (-1, 1) for y, z in prof]
    n = len(prof)
    p.join(Mesh().add(v, [(9, 8, 3, 4)], "grate"))
    p.join(Mesh().add(v, [(0, 5, 6, 1)][::1], "tile").flipped())
    p.join(Mesh().add(v, [tuple(range(n))[::-1], tuple(range(n, 2*n)), (1, 6, 7, 2)[::-1], (2, 7, 8, 3)[::-1], (4, 9, 5, 0)[::-1]], YELLOW))
    if detail() < 2:
        for x in (-.9, 0, .9):                                   # hinge barrels
            p.join(P.rod((x-.16, 0, -.03), (x+.16, 0, -.03), .06, CAST, 22)).join(P.rod((x-.2, 0, -.03), (x+.2, 0, -.03), .03, STEEL, 16))
        for x in (-1, 1):
            p.join(P.box(.07, ln-.3, .14, YELLOW, .01, (x*(w-.075), ln/2, .07)))
        for k in range(12):
            p.join(P.box(2*w-.25, .05, .03, YELLOW, 0, (0, .4+k*(ln-.6)/11, .012)))
    ship.moves(p, "door_ramp", turn=-a, axis="x")
    ship.door("door_ramp", (0, (y0+y1)/2, LOW), (2.4, 2.4), ("ramp_bay", "outside"), airtight=True, seconds=6)
    ship.solid((0, (y0+y1)/2, LOW-.16), (2*w, ln, .32), kind="floor", door="door_ramp")
    r = math.radians(a)
    ship.solid((0, y0+math.cos(r)*ln/2, LOW-math.sin(r)*ln/2-.05), (2*w, ln, .1), rot("x", -a), "ramp", "door_ramp", "open")
    for x in (-1, 1):                                            # kerbs: nobody steps off the side where the belly is still low
        ship.solid((x*(w-.05), y0+math.cos(r)*ln/2+math.sin(r)*.07, LOW-math.sin(r)*ln/2+math.cos(r)*.07), (.1, ln-.3, .14), rot("x", -a), "wall", "door_ramp", "open")
    ship.outside.join(P.box(.12, .09, .62, YELLOW, .01, (1.62, 7.345, -5.80))).join(P.box(.26, .24, .02, CAST, .004, (1.62, 7.345, -5.51)))
    H.door_button(ship, "door_ramp", (1.62, 7.42, GROUND+1.5), (0, 1, 0), bracket=0)
    ship.entry("entry_ramp", (0, y0+math.cos(r)*ln+1.2, GROUND), "door_ramp")
    q = [(x, y, z) for z in (-5.5, LOW) for x, y in ((-w, y0), (w, y0), (w, y1), (-w, y1))]
    ship.outside.join(Mesh().add(q, [(k, (k+1) % 4, 4+(k+1) % 4, 4+k)[::-1] for k in range(4)], "darkmetal"))
    if detail() < 2:
        for s in (-1, 1):                                        # jacks, drawn from the hull's edge
            ship.outside.join(P.box(.1, .3, .2, YELLOW, .01, (s*(w+.05), y0+.5, -5.41)))


def tail(ship):
    o = ship.outside
    y = -15.9
    for i, (x, z) in enumerate(((-1.52, .15), (1.52, .15), (-1.52, -3.0), (1.52, -3.0))):
        H.main_engine(ship, i+1, x, -18.5, z, 1.3, 2.1, wall=-15.9)
        for a in range(4 if detail() < 2 else 0):
            c, s = math.cos(math.radians(45+90*a)), math.sin(math.radians(45+90*a))
            o.join(P.rod((x+c*1.25, y, z+s*1.25), (x+c*.56, y-.42, z+s*.56), .05, STEEL, 14)).join(P.box(.2, .03, .2, CAST, .005, (x+c*1.25, y-.015, z+s*1.25)))
    for x in (-3.0, 0, 3.0):
        o.join(P.box(.26, .34, 5.9, YELLOW, .03, (x, y-.1, -1.5)))
    for z in (1.6, -1.42, -4.5):
        o.join(P.box(6.2, .3, .26, YELLOW, .03, (0, y-.1, z)))
    for s in (-1, 1):
        o.join(P.box(.32, .30, 1.0, CAST, .015, (s*2.6, y-.13, -1.32)))
        for k, m in enumerate(("lightred", "light", "lightred")):
            o.join(P.nav_light(m, .1).turned("x", 90).at(s*2.6, y-.28, -1.0-.32*k))
        # raked radiator fins
        prof = [(-15.6, 1.9), (-12.4, 2.3), (-14.7, 5.35), (-16.3, 5.35)]
        m = np.array([[0, 0, 1, s*1.9], [1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 0, 1.0]])
        o.join(P.slab(prof, -.12, .12, H.YPLATE).moved(m))
        o.join(H.beam((s*1.9, -12.45, 2.3), (s*1.9, -14.75, 5.35), .34, .26, SOOT))
        o.join(P.box(.34, 1.75, .12, H.PLATE, .02, (s*1.9, -15.5, 5.4)))
        if detail() < 2:
            for k in range(5):
                t = .15+.17*k
                a, b = -15.6-.7*t+.2, -12.4-2.3*t-.35
                o.join(P.box(.36, b-a, .07, YELLOW, .01, (s*1.9, (a+b)/2, 2.1+3.25*t)))
        o.join(P.nav_light("lightred", .09).at(s*1.9, -16.1, 5.36))
    ship.lamp("tail", (0, -16.6, -1.3), "#FF3A26", .6, 8, "nav")
    H.small_thrusters(ship, HULL, [(3.0, HULL.face(SIDE, .5)), (3.0, HULL.face(SIDE, .5, True)), (34.6, HULL.face(SIDE, .5)),
                                   (34.6, HULL.face(SIDE, .5, True)), (32.3, HULL.face(SIDE, .6)), (32.3, HULL.face(SIDE, .6, True)),
                                   (4.6, HULL.face(BELLY, .5)), (4.6, HULL.face(BELLY, .5, True)), (31, HULL.face(BELLY, .3))], .13, .36)


def nose(ship):
    o = ship.outside
    for port in (False, True):
        s = -1 if port else 1
        for x in (.42, 1.05):
            o.join(H.work_lamp(.46, .30), T(s*x, 16.5, HULL.point(34.85, HULL.face(ROOF, .3))[2]-.03))
        for k in (.25, .75):                                     # bolted tow plates on the nose block
            o.join(P.box(.8, .5, .07, H.PLATE, .02), HULL.on(36.6, HULL.face(SIDE, k, port)))
        o.join(P.tube([(s*.75, 18.2, -3.0), (s*.75, 18.48, -3.1), (s*.75, 18.48, -3.5), (s*.75, 18.2, -3.6)], .07, YELLOW, 18, .08))
        ship.lamp(f"landing_{'left' if port else 'right'}", (s*.8, 16.9, -1.4), "#FFF4E0", 4, 90, "landing", (0, .9, -.45))
    o.join(H.light_bar(6, .55, .28, .14).at(0, 10.35, 2.4))
    for x in (-1.6, 0, 1.6):
        ship.lamp(f"work_{x:+.0f}" if x else "work_0", (x, 10.7, 2.65), "#FFF4E0", 3, 70, "landing", (0, .93, -.36))
    # roof: scanner dish, hatches, rails
    o.join(P.lathe([(.4, 0), (.4, .2), (.34, .42), (.2, .58), (0, .64)], H.CREAM, 20).at(1.8, 7.6, 2.4))
    if detail() == 2:
        return
    for x, y, h in ((-2.1, 6.4, 2.3), (-1.8, 6.9, 1.6), (2.2, 5.4, 1.9)):
        o.join(H.aerial(h).at(x, y, 2.4)).join(P.lathe([(.09, 0), (.09, .03), (.04, .08), (.026, .22), (0, .22)], CAST, 22).at(x, y, 2.4))
    o.join(P.box(1.1, 1.1, .10, YELLOW, .02, (1.75, 4.1, 2.45))).join(P.box(.96, .96, .08, CAST, .03, (1.75, 4.1, 2.53)))      # roof hatch
    o.join(H.handwheel(.24).at(1.75, 4.1, 2.57))
    for k in (-.3, .3):
        o.join(P.rod((1.75+k-.08, 4.62, 2.55), (1.75+k+.08, 4.62, 2.55), .035, STEEL, 18)).join(P.box(.20, .10, .12, CAST, .006, (1.75+k, 4.62, 2.46)))
    for s in (-1, 1):
        o.join(P.tube([(s*2.35, 3.0, 2.4), (s*2.35, 3.0, 2.62), (s*2.35, 9.6, 2.62), (s*2.35, 9.6, 2.4)], .03, YELLOW, 14, .1))


def flaps(ship, lid):
    """Four drag flaps over the roof. They stand up to brake; their red undersides are the heat panels."""
    o = ship.outside
    for x in (-1, 1):
        for y, n in ((-8.3, "rear"), (-1.6, "front")):
            hx, w, l = x*2.5, 1.62, 6.2
            p = ship.part(f"panel_{n}_{'right' if x > 0 else 'left'}", (hx, y, 2.52))
            p.join(P.box(w, l, .09, YELLOW, .015, (-x*w/2, 0, 0)))
            a, b = -x*.02, -x*(w-.02)
            q = [(a, -l/2+.03, .05), (a, l/2-.03, .05), (b, l/2-.03, .05), (b, -l/2+.03, .05)]
            bx = (0, 2.1, 6.2, 0)
            if x > 0:
                q = q[:]
            else:
                q, bx = [q[1], q[0], q[3], q[2]], (6.2, 2.1, 0, 0)
            p.join(H.quad(q, H.PAINT[H.YEL], lid, bx))
            if detail() < 2:
                p.join(H.stripes(6.0, .17, .36, H.INK, .0535).turned("z", 90).at(-x*(w-.125), 0, 0))
            if detail() < 2:                                     # from far off it would show through the plate
                p.join(P.box(w-.16, l-.2, .03, pal("#5B1F17", .6, .3), 0, (-x*w/2, 0, -.055)))
            if detail() < 2:
                for k in range(4):
                    for j in (.35, .8, 1.25):
                        p.join(P.box(.11, l/4-.35, .07, YELLOW, .02, (-x*j, -l/2+l/4*(k+.5), .075)))
                for k in range(1, 4):
                    p.join(P.box(w-.2, .05, .05, "darkmetal", 0, (-x*w/2, -l/2+l/4*k, -.075)))
                for k in (-2.3, 0, 2.3):
                    p.join(P.cyl(.07, .5, "darkmetal", 24).turned("x", 90).at(0, k+.25, -.01))
            ship.moves(p, "panels", turn=80*x, axis="y")
    for x in (-1, 1):                                            # kerbs beside the arm's channel
        o.join(P.box(.08, 13.1, .1, "darkmetal", .01, (x*.8, -4.95, 2.45)))


def arm(ship):
    """Digging arm, folded in the channel between the flaps: boom aft, forearm forward beside it."""
    sx, sy, sz = ARM_AT
    o = ship.outside
    o.join(P.cyl(.75, .16, "darkmetal", 40, bevel=.02).at(sx, sy, 2.4))
    if fine():
        o.join(H.bolts([(sx+.66*math.cos(k*math.pi/8), sy+.66*math.sin(k*math.pi/8), 2.56) for k in range(16)], .03, .026))
    for s in (-1, 1):
        o.join(P.slab([(-.55, 0), (.55, 0), (.26, .75), (-.26, .75)], -.05, .05, YELLOW)
               .moved(np.array([[0, 0, 1, sx+s*.36], [1, 0, 0, sy], [0, 1, 0, 2.5], [0, 0, 0, 1.0]])))
    o.join(H.knuckle(.17, .98, STEEL).at(sx, sy, sz))
    b = ship.part("arm_boom", ARM_AT)
    b.join(P.cyl(.29, .56, "darkmetal", 32).turned("y", 90).at(-.28, 0, 0))
    b.join(H.beam((0, -.1, 0), (0, -BOOM+.2, 0), .42, .5, YELLOW, .95))
    b.join(H.knuckle(.32, 1.24).at(.36, -BOOM, 0))
    if detail() < 2:
        for a, c in ((-.8, -5.0), (-5.4, -9.8)):
            b.join(H.ram((-.36, a, .1), (-.36, c, .1), .09, .42))
            for y in (a, c):
                b.join(P.box(.08, .30, .32, "darkmetal", .02, (-.235, y, .1)))
        for x, c in ((-.1, BLACK), (.02, H.PIPERED), (.12, BLACK)):
            b.join(P.tube([(x, -.32, .18), (x, -.32, .285), (x, -BOOM+.32, .285), (x, -BOOM+.32, .18)], .032, c, 12, .08))
        for k in range(5):
            b.join(P.box(.46, .14, .09, H.PLATE, .012, (0, -1.6-2.2*k, .285)))
    ship.moves(b, "arm", turn=BOOM_UP, axis="x", start=0, end=.9)
    f = ship.part("arm_fore", (sx+ARM_X, sy-BOOM, sz), parent="arm_boom")
    f.join(H.beam((0, .2, 0), (0, FORE*.6, 0), .36, .46, YELLOW, .95))
    f.join(H.beam((0, FORE*.58, 0), (0, FORE-.4, 0), .27, .33, pal("#77756F", .45, .7), .7))
    for s in (-1, 1):
        f.join(P.box(.06, 1.0, .22, "darkmetal", .015, (s*.27, FORE-.42, 0)))
    f.join(P.box(.6, .12, .24, "darkmetal", .015, (0, FORE-.88, 0)))
    if detail() < 2:
        f.join(P.tube([(-.1, .5, .15), (-.1, .5, .262), (-.1, FORE*.6-.1, .262), (-.08, FORE*.6+.15, .198), (-.08, FORE-1, .198), (-.08, FORE-1, .1)], .03, BLACK, 12, .1))
        for y in (1.2, 4.8, 6.9):
            f.join(P.box(.12, .08, .075, STEEL, .008, (-.1, y, .262)))
        f.join(H.knuckle(.25, .42).at(0, 0, 0))
        f.join(H.work_lamp(.34, .22).turned("y", 180).at(0, 6.4, -.225))
        f.join(P.box(.44, .5, .14, H.PLATE, .015, (0, 3.0, .27)))
    ship.moves(f, "arm", turn=FORE_DOWN, axis="x", start=.1, end=1)
    d = ship.part("arm_drum", (sx+ARM_X, sy-BOOM+FORE, sz), parent="arm_fore")
    d.join(H.drill_head(.42, .46, 4, 12) if fine() else P.cyl(.47, .46, "darkmetal", 20, bevel=.03).turned("y", 90).at(-.23, 0, 0))
    ship.mark("arm_tip", (sx+ARM_X, sy-BOOM+FORE, sz))
    ship.mark("arm_shoulder", ARM_AT)
    o.join(P.box(.9, .3, .12, "darkmetal", .015, (0, -3.0, 2.48)))      # cradle


# ------------------------------------------------------------------ inside
def on_wall(m, x, y, z, side):
    """Put something drawn on z = 0 (facing +Z, X along, Y up) on a wall. side: the way the wall faces, as 'x+', 'y-'..."""
    a = {"x+": 90, "x-": -90, "y+": 180, "y-": 0}[side]
    return m.moved(chain(T(x, y, z), rot("z", a), rot("x", 90)))


def block(ship, x, y, z, w, d, h, mat=CAST, bevel=.012, solid=True):
    ship.inside.join(P.box(w, d, h, mat, bevel, (x, y, z+h/2)))
    if solid:
        ship.solid((x, y, z+h/2), (w, d, h), kind="furniture")


ORE = [pal(c, .95) for c in ("#6E5846", "#5E4B3C", "#7C6650", "#8A7358")]


def rocks(x0, x1, y0, y1, z, seed, high=.55):
    """A bin's worth of broken rock, heaped in the middle: a mound of fines under a layer of lumps."""
    rng = np.random.default_rng(seed)
    top = lambda x, y: z+high*min(1, min(x-x0, x1-x)/(x1-x0)*2.6)*min(1, min(y-y0, y1-y)*1.4)
    nx, ny = 6, 15
    m = Mesh().add([(x, y, top(x, y)-.04) for y in np.linspace(y0, y1, ny) for x in np.linspace(x0, x1, nx)],
                   [(k, k+1, k+nx+1, k+nx) for j in range(ny-1) for k in range(j*nx, j*nx+nx-1)], ORE[1], smooth=True)
    spots = []
    for big, tries in ((1, 60), (0, 1500)):                      # large ones first, then small ones in the gaps
        for _ in range(tries):
            r = rng.uniform(.19, .27) if big else rng.uniform(.11, .21)
            x, y = rng.uniform(x0+r, x1-r), rng.uniform(y0+r, y1-r)
            if len(spots) < (12 if big else 140) and all(math.hypot(x-a, y-b) > (r+c)*.62 for a, b, c in spots):
                spots.append((x, y, r))
                m.join(H.rock(r, seed*1000+len(spots), ORE[int(rng.integers(4))], big+1).turned("z", float(rng.uniform(0, 360))).at(x, y, top(x, y)+r*.04))
    return m


def chute():
    """Tapered ore chute hanging from a ceiling at z = 0, with a dark mouth."""
    a, b = [[(x*k, y*k) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for k in (.42, .30)]
    c = [(x*.93, y*.93) for x, y in b]
    v = [(*p, 0) for p in a]+[(*p, -.55) for p in b]+[(*p, -.55) for p in c]+[(*p, -.05) for p in c]
    f = [(4+k, 4+(k+1) % 4, (k+1) % 4, k) for k in range(4)]+[(4+(k+1) % 4, 4+k, 8+k, 8+(k+1) % 4) for k in range(4)]
    m = Mesh().add(v, f, H.YPLATE).join(Mesh().add(v, [(8+k, 8+(k+1) % 4, 12+(k+1) % 4, 12+k)[::-1] for k in range(4)]+[(15, 14, 13, 12)], SOOT))
    m.join(P.ring([(x*1.19, y*1.19) for x, y in a], [(x*.97, y*.97) for x, y in a], -.03, 0, CAST))
    m.join(P.ring([(x*1.12, y*1.12) for x, y in b], [(x*.99, y*.99) for x, y in b], -.55, -.50, CAST))
    return m.join(H.bolts([(x, y, 0) for x in (-.46, -.15, .15, .46) for y in (-.46, .46)]+[(x, y, 0) for x in (-.46, .46) for y in (-.15, .15)], .014, .012).turned("x", 180).at(0, 0, -.03))


def lower(ship):
    ins, X = ship.inside, XL
    gap = lambda side, at=0, w=.95: dict(side=side, at=at, w=w, h=2.05, kind="gap")
    door = lambda side, name, joins, at=0, slide=1: dict(side=side, at=at, w=.95, h=2.05, name=name, joins=joins, slide=slide)
    H.box_room(ship, "engineers_bay", "Engineer's bay", (-X, -14.6, LOW), (X, -9.0, LOW_TOP), 0,
               [door("+y", "door_engineer", ("engineers_bay", "ore_hold"))])
    H.box_room(ship, "ore_hold", "Ore hold", (-X, -8.9, LOW), (X, -1.5, LOW_TOP), 0,
               [gap("-y"), door("+y", "door_ore", ("ore_hold", "ramp_bay"))])
    H.box_room(ship, "ramp_bay", "Ramp bay", (-X, -1.4, LOW), (X, 8.0, LOW_TOP), 0,
               [gap("-y"), door("+y", "door_workshop", ("ramp_bay", "workshop"), -1.0, -1)],
               floor="deck", floor_holes=[(-RAMP[2], RAMP[0], RAMP[2], RAMP[1])], ceil_holes=[(-X-.05, 2.1, -2.2, 5.4)])
    ship.data["rooms"][-1]["max"][1] = -1.55                    # up the stairwell, so the game sees the way through to the lobby
    H.box_room(ship, "workshop", "Workshop", (-2.75, 8.1, LOW), (2.75, 12.3, LOW_TOP), 0, [gap("-y", -1.0)])
    if not fine():
        return
    # engineer's bay: the eight parts, four a side
    for k, kind in enumerate(("reactor", "engines", "tanks", "cooler", "shield", "long_drive", "air_plant", "scanner")):
        s = 1 if k < 4 else -1
        H.bay(ship, kind, (s*X, -13.87+1.24*(k % 4), LOW), (-s, 0, 0), 1.25)
    for s in (-1, 1):
        H.pipes(ship, s*X, -3.45, -14.6, -9.0, -s, [(0, .07, H.PIPERED), (.2, .05, STEEL), (.42, .11, H.LAG), (.72, .07, H.PIPEBLUE)], through=(-14.5, -12.01, -9.1), frame=.10)
        ins.join(on_wall(H.gauges(3, .11, (30, 200, 110, 70)), s*1.5, -14.6, -2.86, "y+"))
    ins.join(P.box(1.9, .47, .94, CAST, .012, (0, -14.355, LOW+.48))).join(H.cupboards(1.84, .80, 4, drawers=(0,)).turned("z", 180).at(0, -14.12, LOW+.09))
    ins.join(on_wall(H.junction(.46, .60), 1.5, -14.6, LOW+1.62, "y+")).join(on_wall(H.louvre(.9, .5), -1.5, -14.6, LOW+1.6, "y+"))
    ins.join(on_wall(H.louvre(.7, .3), 1.55, -14.6, LOW+.6, "y+")).join(on_wall(H.intercom(), -1.5, -14.6, LOW+1.02, "y+"))
    ins.join(P.box(.12, .05, .46, CAST, .006, (0, -14.47, LOW+1.16))).join(P.box(.24, .16, .02, CAST, .004, (0, -14.47, LOW+.96)))
    ship.solid((0, -14.33, LOW+.48), (1.9, .5, .96), kind="furniture")
    ins.join(H.switches(11, 4, .13, 3).moved(chain(T(0, -14.33, LOW+.96), rot("z", 180))))
    H.screen(ship, "screen_power", (0, -14.40, LOW+1.42), .6, .45, 10, 180)
    ship.term("term_power", (0, -14.05, LOW+1.0), "power", (0, 1, 0))
    ship.term("fuses", (1.5, -14.5, LOW+1.7), "fuses", (0, 1, 0), 1.6)
    ins.join(H.seat().turned("z", 180).at(0, -13.4, LOW))
    ship.solid((0, -13.4, LOW+.5), (.6, .6, 1), kind="furniture")
    ship.seat("seat_engineer", (0, -13.4, LOW+.52), (0, -13.5, LOW+1.25), "engineer", (0, -1, 0))
    ins.join(H.pipe([(0, -14.6, -2.5), (0, -9.0, -2.5)], .24, H.LAG, 1.3, to=(0, 0, .4)))
    ins.join(H.extinguisher().at(-.86, -9.0, LOW+.45))
    for s in (-1, 1):
        H.dress(ship, s*X, -s, -14.6, -9.0, LOW, LOW_TOP, 20+s, 1.4, [(-14.5, -9.35)])
        ins.join(H.locker(.55, .4, 1.9, YELLOW).at(s*2.0, -9.0, LOW))
        ship.solid((s*2.0, -9.22, LOW+.95), (.55, .4, 1.9), kind="furniture")
    ins.join(P.box(2.2, 4.3, .012, "rubber", 0, (0, -11.4, LOW+.008)))
    for y in (-14.5, -12.01, -9.1):
        H.portal(ship, -X, X, y, LOW, LOW_TOP, .12, .10, gusset=0)
    for y in (-13, -10.4):
        H.bulb(ship, f"light_engineer_{int(-y)}", (1.0, y, LOW_TOP), 3.8, 7)
    # ore hold: a bin each side of a grating
    ore = ship.part("cargo_ore", where="inside")
    for s in (-1, 1):
        ins.join(P.box(.08, 7.2, 1.45, H.YPLATE, .01, (s*.98, -5.2, LOW+.72)))
        for k in range(6):
            ins.join(P.box(.12, .1, 1.5, YELLOW, .01, (s*.92, -8.5+1.32*k, LOW+.75)))
        ins.join(P.box(.16, 7.3, .1, YELLOW, .015, (s*.97, -5.2, LOW+1.5)))
        ore.join(rocks(*sorted((s*1.03, s*X)), -8.88, -1.52, LOW+1.2, 3+s))
        ship.solid((s*(X+.95)/2, -5.2, LOW+.8), (X-.95, 7.35, 1.6), kind="furniture")
        H.pipes(ship, s*X, -3.1, -8.9, -1.5, -s, [(0, .05, STEEL), (.16, .07, H.PIPEBLUE), (.36, .05, YELLOW)], through=(-8.8, -5.2, -1.6), frame=.12)
        for y in (-7.2, -3.2):                                   # chutes down from the crusher
            ins.join(chute().at(s*2.0, y, LOW_TOP))
    z = LOW_TOP-.35                                              # conveyor under the ceiling, end wall to end wall
    ins.join(P.box(.62, 7.4, .025, "rubber", .004, (0, -5.2, z+.075))).join(P.box(.40, 7.4, .012, CAST, 0, (0, -5.2, z-.075)))
    for s in (-1, 1):
        ins.join(P.box(.06, 7.4, .22, YELLOW, .01, (s*.38, -5.2, z)))
        for y in (-8.1, -6.7, -5.45, -3.9, -2.3):
            ins.join(P.box(.05, .08, .28, YELLOW, .006, (s*.435, y, z+.21))).join(P.box(.14, .16, .012, CAST, .003, (s*.435, y, LOW_TOP-.006)))
    for k in range(13):
        y = -8.6+.567*k
        ins.join(P.rod((-.33, y, z), (.33, y, z), .055, STEEL, 16)).join(P.rod((-.425, y, z), (.425, y, z), .018, CAST, 8))
    for y in (-8.8, -5.2, -1.6):
        H.portal(ship, -X, X, y, LOW, LOW_TOP, .12, .12, gusset=0)
    for y in (-7.4, -3.0):
        H.bulb(ship, f"light_ore_{int(-y)}", (.75, y, LOW_TOP), 3.4, 7)
    ship.mark("ore_bucket", (0, -5.2, LOW+1.6))
    ship.term("term_ore", (.9, -2.0, LOW+1.3), "ore_doors", (-1, 0, 0))
    # ramp bay: crates to starboard, stair up to port
    H.stairs(ship, (-2.62, 1.2, LOW), UP-LOW, 4.2, .74)
    for y in (2.05, 3.35, 4.65, 5.95, 7.25):
        ship.crate_slot((2.08, y, LOW))
        ship.crate_slot((2.08, y, LOW+1.2))
    for y in (6.2, 7.4):
        ship.crate_slot((-2.28, y, LOW))
        ins.join(P.crate_place(mat=YELLOW).at(-2.28, y, LOW))
    for y in np.arange(1.45, 8.0, 1.3):
        ins.join(P.box(1.4, .05, .012, YELLOW, 0, (2.08, y, LOW+.006)))
    for x in (-1.27, 1.27):
        ins.join(P.box(.1, 5.7, .014, YELLOW, 0, (x, 4.25, LOW+.007))).join(H.stripes(5.6, .1, .3, H.INK, LOW+.0175).turned("z", 90).at(x, 4.25, 0))
    for z in (1.0, 2.1):
        ins.join(P.tube([(X, 1.5, LOW+z), (X-.055, 1.5, LOW+z), (X-.055, 7.7, LOW+z), (X, 7.7, LOW+z)], .018, YELLOW, 10, .03))
    H.pipes(ship, X, -2.95, -1.4, 8.0, -1, [(.0, .05, STEEL), (.2, .09, H.PIPERED), (.48, .06, H.LAG)], through=(-1.25, 1.35, 7.85), frame=.12)
    H.pipes(ship, -X, LOW+.25, -1.4, .55, 1, through=(-1.25,), frame=.12, turn_in=(1,))  # stops short of the stair, which needs the room
    H.dress(ship, X, -1, -1.4, 8.0, LOW, LOW+2.15, 5, 1.3, [(-1.3, .55)], flat=True)
    H.dress(ship, -X, 1, -1.4, 8.0, LOW, LOW+2.15, 6, 1.3, [(-1.3, 5.3)])
    for k in range(2):
        ins.join(H.locker(.7, .5, 2.0).turned("z", -90).at(X, -.9+.74*k, LOW))
    ship.solid((X-.26, -.53, LOW+1), (.52, 1.5, 2.0), kind="furniture")
    ship.term("locker_suit", (X-.55, -.5, LOW+1.2), "suit_locker", (-1, 0, 0))
    ins.join(on_wall(H.switches(4, 6, .08, 4), 1.0, -1.4, LOW+1.35, "y+")).join(on_wall(H.gauges(2, .09), 1.0, -1.4, LOW+1.85, "y+")).join(on_wall(H.intercom(), 1.42, -1.4, LOW+1.4, "y+"))
    ship.term("term_ramp", (1.0, -1.3, LOW+1.35), "door_ramp", (0, 1, 0))
    ins.join(H.extinguisher().turned("z", 180).at(-1.1, -1.4, LOW+.5)).join(on_wall(H.hose_coil(.26), -1.9, -1.4, LOW+1.45, "y+"))
    beam = P.box(.05, 9.4, .14, YELLOW, .006, (.6, 3.3, LOW_TOP-.13))                   # hoist rail
    for z in (-.21, -.05):
        beam.join(P.box(.14, 9.4, .024, YELLOW, .004, (.6, 3.3, LOW_TOP+z)))
    for y in (-.6, 2.4, 5.2, 7.4):
        beam.join(P.box(.24, .14, .042, CAST, .004, (.6, y, LOW_TOP-.021)))
    ins.join(beam).join(H.hoist().at(.6, 6.6, LOW_TOP-.222))
    for y in (-1.25, 1.35, 7.85):
        H.portal(ship, -X, X, y, LOW, LOW_TOP, .12, .12)
    for y in (0, 3.6, 6.9):
        H.bulb(ship, f"light_ramp_{y:.0f}", (-1.0, y, LOW_TOP), 3.8, 7)
    # workshop
    H.dress(ship, -2.75, 1, 8.1, 12.3, LOW, LOW+2.1, 7, 1.4)
    for s in (-1, 1):
        ins.join(H.locker(.7, .45, 2.0, (YELLOW, H.OLIVE)[s > 0]).at(s*1.55, 12.3, LOW))
        ship.solid((s*1.55, 12.05, LOW+1), (.7, .45, 2.0), kind="furniture")
    ins.join(P.box(1.6, 2.8, .012, "rubber", 0, (0, 10.2, LOW+.008)))
    ins.join(H.grinder().at(.2, 11.85, LOW))
    ship.solid((.2, 11.85, LOW+.55), (.56, .45, 1.1), kind="furniture")
    ins.join(H.workbench(3.6, .75, .98).turned("z", -90).at(2.75, 10.2, LOW))
    ship.solid((2.35, 10.2, LOW+.49), (.8, 3.64, .98), kind="furniture")
    ins.join(on_wall(H.tool_wall(3.4, .95), 2.75, 10.2, LOW+1.72, "x-"))
    ins.join(H.toolbox().turned("z", 80).at(2.32, 9.0, LOW+.98)).join(H.vice().turned("z", -90).at(2.13, 11.4, LOW+.98))
    ins.join(H.spanner(.28).turned("z", 70).at(2.28, 10.3, LOW+.98)).join(H.hammer().turned("z", -35).at(2.35, 10.62, LOW+.98)).join(H.mug(RED).turned("z", 200).at(2.55, 9.55, LOW+.98))
    for y, m in ((8.75, H.jar(.09, .22, H.PIPEBLUE)), (9.0, H.jar(.09, .26, H.CREAM)), (11.4, H.toolbox(YELLOW).turned("z", 90)), (11.85, H.jar(.08, .2, RED))):
        ins.join(m.at(2.4, y, LOW+.215))
    for k in (0, 2):                                             # spare cutting drums in their cradles
        y = 9.0+1.15*k
        ins.join(H.cradle().join(H.drill_head().turned("x", 13*k).at(0, 0, .46)).at(-2.33, y, LOW+.66))
    ins.join(P.box(.80, 3.6, .04, H.PLATE, .006, (-2.35, 10.15, LOW+.64)))
    ins.join(H.toolbox(H.PIPEBLUE).turned("z", 90).at(-2.38, 10.15, LOW+.66)).join(H.jar(.1, .24, H.CREAM).at(-2.4, 10.6, LOW+.66))
    for y in (8.42, 9.57, 10.72, 11.88):
        for x in (-2.70, -2.0):
            ins.join(P.box(.07, .07, .62, YELLOW, .006, (x, y, LOW+.31))).join(P.box(.11, .11, .012, CAST, .002, (x, y, LOW+.006)))
        ins.join(P.box(.63, .05, .06, YELLOW, .005, (-2.35, y, LOW+.58)))
    ins.join(P.box(.70, 3.4, .03, CAST, .004, (-2.35, 10.15, LOW+.17)))
    for k, y in enumerate((8.95, 9.35, 10.1, 11.2, 11.55)):
        ins.join((H.toolbox(H.OLIVE).turned("z", 90) if k == 2 else H.bottle(.12, .36, (H.PIPEBLUE, H.LAG)[k % 2])).at(-2.35, y, LOW+.186))
    ship.solid((-2.35, 10.15, LOW+.6), (.8, 3.6, 1.2), kind="furniture")
    ship.term("workbench", (1.95, 10.2, LOW+1.0), "workbench", (-1, 0, 0))
    H.pipes(ship, -2.75, -3.0, 8.1, 12.3, 1, [(0, .05, H.PIPERED), (.2, .1, H.LAG), (.5, .06, STEEL)], through=(8.25, 12.15), frame=.12)
    ins.join(on_wall(H.gauges(3, .13), 0, 12.3, -3.2, "y-"))
    ins.join(on_wall(H.hose_coil(.3), -.75, 12.3, -3.9, "y-"))
    for y in (8.25, 12.15):
        H.portal(ship, -2.75, 2.75, y, LOW, LOW_TOP, .12, .12, gusset=0)
    H.bulb(ship, "light_workshop", (0, 10.2, LOW_TOP), 4.6, 7)


def upper(ship):
    ins, X = ship.inside, XU
    gap = lambda side, at=0, w=.95: dict(side=side, at=at, w=w, h=2.05, kind="gap")
    door = lambda side, name, joins, at=0, slide=1: dict(side=side, at=at, w=.95, h=2.05, name=name, joins=joins, slide=slide)
    stairs = (-X-.05, 2.1, -2.2, 5.4)
    H.box_room(ship, "bunks", "Bunks", (-X, -9.2, UP), (.5, -4.6, UP_TOP), 1, [door("+y", "door_bunks", ("bunks", "mess"), -1.3)], floor="deck")
    H.box_room(ship, "washroom", "Washroom", (.6, -9.2, UP), (X, -4.6, UP_TOP), 1,
               [door("+y", "door_wash", ("washroom", "mess"), 1.6)], walls="lining", floor="deck")
    H.box_room(ship, "mess", "Mess", (-X, -4.5, UP), (X, .3, UP_TOP), 1,
               [gap("-y", -1.3), gap("-y", 1.6), door("+y", "door_mess", ("mess", "lobby"), .3),
                *[dict(side="-x", at=y+.4, w=.8, h=.7, z=.15-UP, kind="window") for y in (-3.6, -2.2)]], floor="deck")
    H.box_room(ship, "lobby", "Lobby", (-X, .4, UP), (X, 8.7, UP_TOP), 1,
               [gap("-y", .3), dict(side="+x", at=sum(DOOR_Y)/2, w=.9, h=2.0, kind="gap"), door("+y", "door_cab", ("lobby", "cab"))],
               floor_holes=[stairs])
    H.box_room(ship, "cab", "Cab", (-X, 8.8, UP), (X, 10.7, UP_TOP), 1,
               [gap("-y"), *[dict(side=s, at=9.75, w=1.2, h=1.25, z=-.05-UP, kind="window") for s in ("+x", "-x")],
                dict(side="+y", at=0, w=2*X, h=UP_TOP-UP, kind="gap")])
    ship.data["rooms"][-1]["min"][2] = -12.6  # the two front seats are out in the glass
    if fine():
        # stairwell between the decks, and the rail round its top
        x0, y0, x1, y1 = -XL, 2.1, -2.2, 5.4
        ship.shaft(("ramp_bay", "lobby"), (x0, x1), (y0, y1), (LOW_TOP+UP)/2)   # all of it: the top steps hide the far end from the kit
        q = [(x, y, z) for z in (LOW_TOP, UP) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]
        ins.join(Mesh().add(q, [(k, (k+1) % 4, 4+(k+1) % 4, 4+k)[::-1] for k in range(4)], "harrow_grey"))
        ins.add([(-X, y0-.15, UP-.003), (x0, y0-.15, UP-.003), (x0, y1+.15, UP-.003), (-X, y1+.15, UP-.003)], [(0, 1, 2, 3)], "grate")
        ins.join(P.rail([(x1+.04, y1-.05, UP+1.0), (x1+.04, y0-.04, UP+1.0), (-X+.05, y0-.04, UP+1.0)], .022, YELLOW, True, UP))
        ins.join(P.tube([(x1+.04, y1-.05, UP+.5), (x1+.04, y0-.04, UP+.5), (-X+.05, y0-.04, UP+.5)], .018, YELLOW, 12))
        ship.solid((x1+.04, (y0+y1)/2, UP+.5), (.06, y1-y0-.1, 1.0), kind="rail")
        ship.solid(((x1-X)/2, y0-.04, UP+.5), (X+x1, .06, 1.0), kind="rail")
        lobby(ship)
        mess(ship)
        bunks(ship)
    cab(ship)


def lobby(ship):
    ins, X = ship.inside, XU
    for k in range(4):                                           # suits: lockers along the starboard side
        ins.join(H.locker(.78, .55, 2.1, (H.OLIVE, YELLOW, H.OLIVE, H.PIPEBLUE)[k]).turned("z", -90).at(X, 1.5+.84*k, UP))
    ship.solid((X-.28, 2.76, UP+1.05), (.56, 3.4, 2.1), kind="furniture")
    ship.term("locker_lobby", (X-.6, 2.7, UP+1.2), "suit_locker", (-1, 0, 0))
    for k in (-.14, 0, .14):                                     # changing bench
        ins.join(P.box(.125, 2.6, .035, "wood", .008, (1.9+k, 2.7, UP+.46)))
    for y in (1.6, 2.7, 3.8):
        ins.join(P.tube([(1.74, y, UP), (1.74, y, UP+.425), (2.06, y, UP+.425), (2.06, y, UP)], .018, YELLOW, 14, .05))
        for x in (1.74, 2.06):
            ins.join(P.cyl(.045, .010, CAST, 20).at(x, y, UP))
    ship.solid((1.9, 2.7, UP+.24), (.42, 2.6, .5), kind="furniture")
    H.pipes(ship, -X, UP+.3, 5.95, 8.7, 1, through=(8.58,), frame=.1, turn_in=(0,))
    H.dress(ship, -X, 1, .4, 5.5, UP, UP+2.2, 8, 1.25)
    H.dress(ship, X, -1, .4, 8.7, UP, UP+2.0, 9, 1.18, [(1.0, 5.5), (6.0, 8.6)])
    ins.join(P.box(1.2, .72, .22, CAST, .01, (-2.86, 1.0, UP+.11))).join(P.box(1.24, .76, .03, YELLOW, .006, (-2.86, 1.0, UP+.235)))      # pump set
    ins.join(H.pump(.21, .85).at(-2.98, 1.0, UP+.25))
    x, q, z = -2.98+.36*.85, 1.0+.21*1.02, UP+.25+.21*1.45
    ins.join(H.pipe([(x, q, z+.283), (x, q, UP_TOP)], .067, H.PIPERED, 1.2, to=(0, .4-q, 0))).join(H.valve(.067, .13).turned("y", 90).turned("z", 180).at(x, q, UP+1.25))
    ins.join(H.pipe([(x+.15, 1.0, z), (-2.33, 1.0, z), (-2.33, 1.0, UP)], .075, H.PIPEBLUE, 9))
    ins.join(H.front(H.junction(.26, .30)).turned("z", 90).at(-X, 1.34, UP+1.0)).join(H.cable([(-X+.055, 1.34, UP+.84), (-X+.06, 1.30, UP+.70), (-3.21, 1.06, UP+.75)], .012))
    ship.solid((-2.86, 1.0, UP+.5), (1.24, .8, 1.0), kind="furniture")
    ins.join(P.box(1.3, 8.1, .012, "rubber", 0, (0, 4.55, UP+.008)))
    H.pipes(ship, X, 1.17, .4, 6.9, -1, [(0, .055, H.PIPERED), (.17, .035, STEEL)], through=(.52, 3.0, 5.75), frame=.1, turn_in=(1,))
    ins.join(H.pipe([(-.95, .4, 1.2), (-.95, 8.7, 1.2)], .2, H.LAG, 1.5, to=(0, 0, .35)))
    ins.join(P.box(.5, 8.3, .02, "grate", 0, (1.1, 4.55, 1.29)))                       # cable tray on hangers
    for s in (-1, 1):
        ins.join(P.box(.012, 8.3, .07, CAST, .002, (1.1+s*.255, 4.55, 1.315)))
        for y in (1.1, 2.4, 3.7, 5.0, 6.3, 8.0):
            ins.join(P.rod((1.1+s*.275, y, 1.27), (1.1+s*.275, y, UP_TOP), .007, STEEL, 8)).join(P.box(.05, .05, .008, CAST, .002, (1.1+s*.275, y, UP_TOP-.004)))
    for y in (1.1, 2.4, 3.7, 5.0, 6.3, 8.0):
        ins.join(P.box(.60, .04, .02, CAST, .003, (1.1, y, 1.27)))
    for k, c in enumerate((BLACK, H.PIPERED, H.DULL, BLACK, H.PIPEBLUE)):
        ins.join(H.cable([(.93+.08*k+.008*math.sin(3*k+y), y, 1.325) for y in np.linspace(.4, 8.7, 9)], .025, c, 10, 3))
    ins.join(on_wall(H.gauges(3, .1), -X, 7.2, 1.02, "x+"))
    ins.join(on_wall(H.hose_coil(), X, 6.45, .2, "x-"))
    ins.join(on_wall(H.switches(3, 4, .07, 6), X, 8.25, .25, "x-"))
    ship.term("term_side_door", (X-.05, 8.25, .25), "door_side", (-1, 0, 0))
    ins.join(H.extinguisher().turned("z", -90).at(X, 5.1, UP+.45))
    ins.join(H.toolbox().turned("z", 25).at(-2.7, 7.9, UP))
    H.skirt(ship, "y+", .4, -2.1, X-.09, UP, [(-.27, .87)])
    H.skirt(ship, "y-", 8.7, -X+.35, X-.09, UP, [(-.57, .57)])
    ins.join(on_wall(H.paper("drudge", "heat_plate", hold="four"), -1.0, .4, .55, "y+"))
    for k, c in enumerate((YELLOW, H.OLIVE)):
        ins.join(on_wall(H.coat(c, seed=4+k), 1.30+.60*k, .4, UP+1.72, "y+"))
    ins.join(on_wall(H.radiator(1.1, .5), 1.9, 8.7, UP+.42, "y-")).join(on_wall(H.junction(.36, .42), -1.6, 8.7, .25, "y-")).join(on_wall(H.switches(4, 5, .07, 9), -1.05, 8.7, .25, "y-"))
    for y in (.52, 3.0, 5.75, 8.58):
        H.portal(ship, -X, X, y, UP, UP_TOP, gusset=0)
    for y in (1.8, 4.6, 7.4):
        H.bulb(ship, f"light_lobby_{y:.0f}", (0, y, UP_TOP), 3.4, 7)


def mess(ship):
    ins, X = ship.inside, XU
    ins.join(H.galley().turned("z", -90).at(X, -2.3, UP))
    ship.solid((3.0, -2.3, UP+.47), (.98, 3.06, .94), kind="furniture")
    block(ship, -1.75, -2.0, UP+.70, 1.0, 2.4, .06, "wood", solid=False)                # table under the windows
    for y in (-2.75, -1.25):                                     # pedestals and the rail between them
        ins.join(P.lathe([(.20, 0), (.20, .02), (.06, .06), (.045, .10), (.045, .60), (.10, .68), (.10, .70), (0, .70)], CAST, 28).at(-1.75, y, UP)).join(H.bolts([(-1.75+.16*c, y+.16*q, UP+.027) for c, q in ((1, 0), (-1, 0), (0, 1), (0, -1))], .012, .010))
    ins.join(P.box(1.02, 2.42, .022, STEEL, .006, (-1.75, -2.0, UP+.724))).join(P.box(.05, 1.5, .05, CAST, .006, (-1.75, -2.0, UP+.30)))
    ship.solid((-1.75, -2.0, UP+.38), (1.0, 2.4, .76), kind="furniture")
    for y in (-2.8, -2.0, -1.2):
        ins.join(F.pad(.50, .79, .11, "leather", .04, crown=.012).at(-3.1, y, UP+.475)).join(F.pad(.10, .79, .42, "leather", .04).at(-3.44, y, UP+.76))
    ins.join(P.box(.5, 2.4, .42, H.YPLATE, .01, (-3.1, -2.0, UP+.21)))
    ship.solid((-3.1, -2.0, UP+.26), (.5, 2.4, .52), kind="furniture")
    for y in (-2.8, -2.0, -1.2):
        ins.join(H.stool().at(-.85, y, UP))
    for x, y, c, a in ((-1.5, -2.7, RED, 40), (-1.95, -1.5, H.CREAM, 160), (-1.45, -1.3, RED, 290)):
        ins.join(H.mug(c).turned("z", a).at(x, y, UP+.76))
    ins.join(H.dish(.14).at(-1.45, -1.9, UP+.76)).join(H.dish(.14).at(-2.0, -2.35, UP+.76)).join(H.jar(.035, .10, H.WHITE).at(-1.72, -2.0, UP+.76)).join(H.jar(.035, .10, RED).at(-1.73, -2.09, UP+.76))
    H.pipes(ship, -X, 1.0, -4.5, .3, 1, [(0, .05, H.PIPEBLUE), (.18, .07, H.LAG)], through=(-4.4, .2), frame=.1)
    H.dress(ship, X, -1, -.6, .3, UP, UP+2.0, 10, .9)
    ins.join(H.pipe([(.9, -4.5, 1.3), (.9, .3, 1.3)], .17, H.LAG, 1.5, to=(0, 0, .25)))
    ins.join(on_wall(H.pinned(1.1, .7, "drudge", [("shift_rota", -.36, -.02, -1.5), ("committee", -.06, -.05, 2), ("drudge_card", .22, .0, -1)]), -1.5, .3, .4, "y-"))
    ins.join(on_wall(H.dartboard(), -2.80, .3, .52, "y-")).join(on_wall(H.clock(), .15, -4.5, .92, "y+"))
    ins.join(on_wall(H.paper("drudge", "scales", hold="four"), -X, -.42, .30, "x+"))
    shelf = H.tray(1.3, .24, YELLOW, .04).join(H.radio().at(-.38, -.03, 0)).join(H.books(5, 12).at(.02, -.215, 0))
    for x, c in ((.36, H.OLIVE), (.52, H.CREAM)):
        shelf.join(H.jar(.06, .15, c).at(x, -.12, 0))
    ins.join(shelf.at(2.45, .3, .38))
    for k, c in enumerate((H.CREAM, H.RUST)):
        ins.join(on_wall(H.towel(.36, .46, c, .42), 2.62+.52*k, -4.5, .25, "y+"))
    ins.join(on_wall(H.intercom(), -.55, .3, .25, "y-")).join(on_wall(H.gauges(2, .08), 1.35, .3, .45, "y-"))
    for y in (-4.4, .2):
        H.portal(ship, -X, X, y, UP, UP_TOP, gusset=0)
    H.skirt(ship, "y+", -4.5, -X+.09, X-.09, UP, [(-1.87, -.73), (1.03, 2.17)])
    H.skirt(ship, "y-", .3, -X+.09, X-.09, UP, [(-.27, .87)])
    H.skirt(ship, "x+", -X, -4.35, .15, UP, [(-3.25, -.75)])
    ins.join(on_wall(H.wall_cupboard(1.1, .55, .28, H.OLIVE), -2.6, -4.5, .62, "y+")).join(on_wall(H.radiator(1.0, .5), -2.65, -4.5, UP+.42, "y+"))
    ins.join(on_wall(H.medicine(), .15, -4.5, .25, "y+")).join(on_wall(H.radiator(.9, .5), 2.0, .3, UP+.42, "y-"))
    for x in (-1.75, 1.9):
        H.bulb(ship, f"light_mess_{'port' if x < 0 else 'galley'}", (x, -2.0, UP_TOP), 3.4, 6)
    ship.term("galley", (2.4, -2.3, UP+1.0), "food", (-1, 0, 0))


def bunks(ship):
    ins, X = ship.inside, XU
    n = 0
    for y in (-8.1, -5.75):                                      # two double bunks to port, one to starboard
        for z in (0, 1.15):
            n += 1
            ins.join(H.bunk(2.0, .85, (H.RUST, H.PIPEBLUE, H.OLIVE, H.RUST)[n-1], n, 0 if z else 2, blind=(0,)).at(-X+.43, y, UP+z))
            c = H.curtain(1.96, .5, (.72, .98)[z > 0], H.OLIVE, n).turned("z", -90)
            ins.join(c.at(-X+.955, y+.98, UP+(1.24, 2.44)[z > 0]))
        for a in (-1.02, 1.02):
            ins.join(P.box(.06, .06, 2.5, YELLOW, .008, (-X+.89, y+a*.985, UP+1.25)))
            for z in (1.24, 2.44):
                ins.join(P.box(.05, .03, .03, STEEL, .003, (-X+.935, y+a*.975, UP+z)))
        ship.solid((-X+.44, y, UP+.9), (.88, 2.05, 1.8), kind="furniture")
        ins.join(H.bunk_ladder().turned("z", 90).at(-X+.975, y-.72, UP))
        ship.term(f"bed_{n//2}", (-X+.9, y, UP+.6), "bed", (1, 0, 0))
    for z in (0, 1.15):
        ins.join(H.bunk(2.0, .85, (H.OLIVE, H.PIPEBLUE)[z > 0], 7+n+int(z), 0 if z else 2, blind=(0,)).mirrored().at(.07, -8.1, UP+z))
    for a in (-1.02, 1.02):
        ins.join(P.box(.06, .06, 2.5, YELLOW, .008, (-.39, -8.1+a*.985, UP+1.25)))
    ins.join(H.bunk_ladder().turned("z", -90).at(-.475, -8.82, UP))
    ship.solid((.05, -8.1, UP+.9), (.88, 2.05, 1.8), kind="furniture")
    ship.term("bed_3", (-.4, -8.1, UP+.6), "bed", (-1, 0, 0))
    for k in range(2):
        ins.join(H.locker(.6, .45, 1.95).turned("z", -90).at(.5, -6.6+.64*k, UP))
    ship.solid((.27, -6.28, UP+1), (.46, 1.3, 1.95), kind="furniture")
    ins.join(H.pipe([(-1.4, -9.2, 1.35), (-1.4, -4.6, 1.35)], .12, H.LAG, 1.4, to=(0, 0, .2)))
    ins.join(on_wall(H.gauges(2, .09), -1.4, -9.2, .6, "y+")).join(on_wall(H.louvre(.7, .4), -1.4, -9.2, .15, "y+"))
    H.portal(ship, -X, .5, -9.1, UP, UP_TOP)
    H.portal(ship, -X, .5, -4.7, UP, UP_TOP, gusset=0)
    H.skirt(ship, "y-", -4.6, -X+.09, .41, UP, [(-1.87, -.73)])
    H.skirt(ship, "y+", -9.2, -X+.95, -.50, UP)
    H.skirt(ship, "x-", .5, -5.60, -4.75, UP)
    H.skirt(ship, "x-", .5, -7.05, -6.95, UP)
    for k, c in enumerate((H.OLIVE, H.PIPEBLUE)):
        ins.join(on_wall(H.coat(c, seed=k), .5, -5.55+.58*k, UP+1.72, "x-"))
    ins.join(on_wall(H.radiator(1.0, .5), -1.45, -9.2, UP+.42, "y+"))
    H.bulb(ship, "light_bunks", (-1.6, -6.6, UP_TOP), 3.0, 6)
    # washroom
    g = P.box(1.28, .50, .74, H.WHITE, .010, (0, -.25, .44)).join(H.cupboards(1.24, .70, 3, H.WHITE).at(0, -.50, .10)).join(H.worktop(1.34, .56, (0, -.29, .36, .30)).at(0, 0, .845))
    g.join(H.basin().at(0, -.29, .845)).join(H.tap(.20, .12).at(0, -.075, .845)).join(H.jar(.032, .11, H.PIPEBLUE).at(.38, -.12, .845)).join(H.mug().turned("z", 130).at(-.40, -.14, .845))
    g.join(H.front(P.box(1.1, .72, .012, CAST, .004, (0, 0, .006)).join(P.box(1.05, .67, .004, MIRROR, 0, (0, 0, .015)))).at(0, 0, 1.55))
    g.join(H.front(H.bolts([(x, y, .012) for x in (-.54, .54) for y in (-.35, .35)], .008, .006)).at(0, 0, 1.55))
    ins.join(g.turned("z", -90).at(X, -5.6, UP))
    ship.solid((3.22, -5.6, UP+.43), (.56, 1.34, .86), kind="furniture")
    ins.join(H.toilet().turned("z", -90).at(X, -7.0, UP))
    ins.join(on_wall(P.rod((-.07, 0, .05), (.07, 0, .05), .05, H.WHITE, 22).join(P.rod((-.09, 0, .05), (.09, 0, .05), .008, STEEL, 10)).join(P.box(.012, .05, .05, STEEL, .002, (-.09, 0, .025))).join(P.box(.012, .05, .05, STEEL, .002, (.09, 0, .025))), X, -6.55, UP+.72, "x-"))
    ship.solid((3.18, -7.0, UP+.42), (.64, .42, .84), kind="furniture")
    ins.join(P.box(1.5, .010, 1.9, "glassclear", 0, (2.72, -7.7, UP+1.08)))                 # shower screen in its frame
    for x in (1.95, X-.02):
        ins.join(P.box(.045, .045, 2.04, STEEL, .006, (x, -7.7, UP+1.08)))
    for z in (.10, 2.08):
        ins.join(P.box(1.52, .045, .05, STEEL, .006, (2.72, -7.7, UP+z)))
    ship.solid((2.7, -7.7, UP+1.05), (1.6, .06, 2.1))
    a = P.rounded(1.55, 1.46, .05)
    ins.join(P.ring(a, P.rounded(1.43, 1.34, .04), 0, .09, H.WHITE).join(P.box(1.45, 1.36, .035, H.WHITE, 0, (0, 0, .0175))).join(P.cyl(.055, .006, STEEL, 28).at(.4, 0, .035)).join(P.cyl(.035, .003, SOOT, 24).at(.4, 0, .041)).at(2.72, -8.45, UP))
    ins.join(on_wall(H.shower(1.0), X, -8.45, UP+1.05, "x-"))
    ins.join(on_wall(H.tray(.36, .12, STEEL, .03).turned("x", -90), X, -8.05, UP+1.15, "x-"))
    ins.join(on_wall(H.towel(.5, .55, pal("#B0652F", .95)), .6, -7.0, UP+1.25, "x+")).join(on_wall(H.louvre(.5, .3), .6, -5.6, UP+.45, "x+"))
    H.pipes(ship, .6, .8, -9.2, -4.6, 1, [(0, .04, STEEL), (.12, .04, H.PIPEBLUE), (.26, .05, H.PIPERED)], valves=False)
    ins.join(on_wall(H.radiator(.8, .5), .6, -8.2, UP+.42, "x+")).join(on_wall(H.towel(.5, .55, H.CREAM), .6, -7.65, UP+1.25, "x+"))
    ins.join(on_wall(H.medicine(), 2.75, -4.6, .15, "y-"))
    ins.join(P.strip_light(1.2).at(2.0, -6.4, UP_TOP))
    ship.lamp("light_washroom", (2.0, -6.4, UP_TOP-.2), "#FFF4E0", 1.4, 5)
    ship.term("washroom", (2.9, -5.6, UP+1), "wash", (-1, 0, 0))


def cab(ship):
    ins, X = ship.inside, XU
    # the nose of the cab follows the hull, 0.3 m in, with the windscreen left out
    s0, s1 = S(10.7), 32.95
    ss = [s0, 29.3, GLASS[0], GLASS[1], s1]
    low = side_q(-1.3)
    qs = sorted({low, 1-low, *(round(q, 9) for q in HULL.corners() if low < q < 1-low), round(GLASS[2], 9), round(GLASS[3], 9)})
    ins.join(HULL.skin(ss, qs, "harrow_grey", None, [GLASS], out=-.3).flipped())
    edge = [HULL.point(s0, q, -.3) for q in HULL.corners()]
    edge = [(x, 10.72, z) for x, _, z in edge if z > UP_TOP]
    p = [(-X, 10.72, UP_TOP), (X, 10.72, UP_TOP), *edge]
    ins.join(Mesh().add(p, [tuple(range(len(p)))[::-1]], "harrow_grey"))
    w0, w1 = HULL.half_width(29.2, UP, .28), HULL.half_width(32.4, UP, .28)
    ins.add([(-w0, 10.7, UP), (w0, 10.7, UP), (w1, 13.9, UP), (-w1, 13.9, UP)], [(0, 1, 2, 3)], "grate")
    for s in (-1, 1):                                            # cheeks close the desk off to the hull
        a = [HULL.half_width(S(y), -.75, .29) for y in (12.98, 13.55)]
        ins.join(P.slab([(12.90, UP), (13.6, UP), (13.6, -.41), (12.93, -.41)], -.02, .02, CAST).moved(np.array([[0, 0, 1, s*2.58], [1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 0, 1.0]])))
        ins.join(P.box(max(.05, a[0]-2.56), .03, -.41-UP, CAST, .004, (s*(2.58+(a[0]-2.58)/2), 13.0, (UP-.41)/2)))
    ship.solid((0, 12.2, UP-.05), (2*w0, 3.1, .1), kind="floor")
    ship.solid((0, 13.45, UP+.6), (2*w0, .9, 1.2))
    for s in (-1, 1):
        ship.solid((s*(w1+.25), 12.1, UP+1), (.3, 2.9, 2.0))
    top = UP+.3
    seats = (("seat_pilot", -1.0, 11.65, "pilot"), ("seat_arm", 1.0, 11.65, "crew"))
    for name, x, y, role in seats:
        ins.join(P.box(.72, .85, .3, CAST, .015, (x, y, UP+.15)))
        ins.join(P.box(.74, .06, .06, YELLOW, .008, (x, y-.42, top-.03)))
        ins.join(H.seat().at(x, y, top))
        ship.solid((x, y, UP+.55), (.72, .85, 1.1), kind="furniture")
        ship.seat(name, (x, y, top+.52), (x, y+.12, top+1.27), role)
    for name, s, role in (("seat_scanner", -1, "scanner"), ("seat_load", 1, "engineer")):
        ins.join(H.seat().turned("z", 90 if s < 0 else -90).at(s*2.2, 9.75, UP))
        ship.solid((s*2.2, 9.75, UP+.5), (.6, .6, 1), kind="furniture")
        ship.seat(name, (s*2.2, 9.75, UP+.52), (s*2.3, 9.75, UP+1.25), role, (s, 0, 0))
    if not fine():
        return
    dz = -.42
    ins.join(P.box(5.2, .7, .05, H.OLIVE, .012).turned("x", -14).at(0, 13.25, dz+.06))
    ins.join(P.box(5.14, .06, .5, CAST, .01).turned("x", -18).at(0, 12.92, dz-.2))
    for x in (-1.6, -.4, .4, 1.6):                               # legs and stays under the desk
        ins.join(P.box(.06, .10, -UP+dz-.42, YELLOW, .008, (x, 12.98, (UP+dz-.42)/2))).join(P.box(.11, .16, .012, CAST, .003, (x, 12.98, UP+.006))).join(P.rod((x, 13.0, UP+.2), (x, 13.5, UP+.02), .02, YELLOW, 12))
    ins.join(P.box(5.24, .05, .05, YELLOW, .01, (0, 12.88, dz+.08)))
    for x, n in ((-1.55, "course"), (-1.0, "load"), (-.45, "systems"), (.08, "radar"), (1.28, "flight")):
        H.screen(ship, f"screen_{n}", (x, 12.80, dz-.12), .42, .315, 28, 0)
        ins.join(P.box(.20, .11, .08, CAST).turned("x", -28).at(x, 12.888, dz-.167))     # bracket, all of it behind the glass
    for x, n in ((-2.2, 3), (.72, 2), (2.0, 3)):
        ins.join(H.gauges(n, .065).moved(chain(T(x, 12.82, dz-.06), rot("x", 66))))
        ins.join(H.switches(6, 3, .06, 5+n+int(x)).moved(chain(T(x, 12.78, dz-.27), rot("x", 66))))
        for z, y in ((-.06, 12.87), (-.27, 12.859)):             # brackets behind them
            ins.join(P.box(.20, .16, .05, CAST, 0, (x, y, dz+z-.02)))
    # centre console: one lever for each main rocket
    block(ship, 0, 11.90, UP, .56, 1.30, .58)                      # stops short of the screens' lower edges
    for s in (-1, 1):
        ins.join(H.on_side(H.louvre(.5, .24), s).at(s*.28, 11.7, UP+.28)).join(H.on_side(P.box(.6, .36, .008, H.PLATE, .002, (0, 0, .004)).join(H.screws(.55, .31, .008)), s).at(s*.28, 12.35, UP+.28))
    ins.join(H.switches(6, 8, .065, 11).at(0, 11.6, UP+.579))
    ins.join(H.mug(RED).turned("z", -50).at(.17, 12.02, UP+.58))
    for i in range(4):
        x = -.18+.12*i
        l = ship.part(f"lever_main_{i+1}", (x, 12.35, UP+.6), where="inside")
        l.join(P.rod((0, 0, 0), (0, 0, .22), .011, STEEL, 14).turned("x", 28))
        l.join(P.cyl(.03, .07, RED, 22, bevel=.006).at(0, 0, .20).turned("x", 28))
        ship.moves(l, f"lever_main_{i+1}", turn=-56, axis="x")
    for x, y in ((-1.0, 12.35), (1.0, 12.35)):
        ins.join(H.stick(1.0, 6).at(x, y, UP))
        for s in (-1, 1):
            ins.join(H.pedal().at(x+s*.2, 12.75, UP))
    # side desks
    for s, n in ((-1, "scan"), (1, "ore")):
        ins.join(P.box(.55, 1.7, .06, CAST, .012, (s*(X-.275), 9.75, UP+.78))).join(P.box(.40, 1.64, .75, CAST, .01, (s*(X-.20), 9.75, UP+.375)))
        ins.join(H.cupboards(1.6, .62, 4, H.OLIVE, (1,)).turned("z", -90*s).at(s*(X-.40), 9.75, UP+.10))
        ship.solid((s*(X-.28), 9.75, UP+.4), (.56, 1.7, .8), kind="furniture")
        ins.join(H.switches(3, 11, .09, 12+s).at(s*(X-.33), 9.75, UP+.81))
        H.screen(ship, f"screen_{n}", (s*(X-.12), 9.09, UP+1.06), .5, .375, 6, -90*s)
        ins.join(P.box(.05, .12, .30, CAST, .005, (s*(X-.075), 9.09, UP+.95)))
        ins.join(on_wall(H.gauges(1, .08), s*X, 10.50, .55, "x-" if s > 0 else "x+"))
        ins.join(P.tube([(s*(X-.04), 9.05, 1.25), (s*(X-.12), 9.05, 1.25), (s*(X-.12), 10.45, 1.25), (s*(X-.04), 10.45, 1.25)], .018, YELLOW, 14, .04))
        for y in (9.05, 10.45):
            ins.join(on_wall(H.ring_end(.018), s*X, y, 1.25, "x-" if s > 0 else "x+")).join(P.rod((s*X, y, 1.25), (s*(X-.05), y, 1.25), .018, YELLOW, 14))
    ship.lamp("light_dash", (0, 12.4, .3), H.WARM, .8, 4)
    ship.term("term_arm", (1.0, 12.7, dz), "arm", (0, -1, 0), 1.4)
    # overhead panel and frames
    ins.join(P.box(2.4, .9, .1, CAST, .015, (0, 10.1, UP_TOP-.05)))
    ins.join(H.switches(14, 5, .15, 2).turned("x", 180).at(0, 10.1, UP_TOP-.1))
    H.portal(ship, -X, X, 8.92, UP, UP_TOP, gusset=0)
    H.portal(ship, -X-.08, X+.08, 10.7, UP, UP_TOP, .15, .16, gusset=.4)
    H.pipes(ship, -X, UP+.2, 8.8, 10.7, 1, [(0, .05, H.PIPERED), (.15, .04, STEEL)], valves=False)
    ins.join(H.extinguisher().turned("z", 180).at(-1.0, 8.8, UP+.45))
    H.skirt(ship, "y+", 8.8, -X+.09, X-.09, UP, [(-.57, .57)])
    ins.join(on_wall(H.medicine(), 1.05, 8.8, .3, "y+")).join(on_wall(H.intercom(), .72, 8.8, .3, "y+")).join(on_wall(H.coat(YELLOW, seed=9), 1.55, 8.8, UP+1.72, "y+"))
    ins.join(on_wall(H.junction(.40, .5), -1.65, 8.8, .3, "y+")).join(on_wall(H.gauges(2, .08), -1.65, 8.8, .78, "y+"))
    for x in (-2.0, 2.0):
        H.bulb(ship, f"light_cab_{'port' if x < 0 else 'starboard'}", (x, 9.7, UP_TOP), 2.7, 6)


def build():
    ship = Ship("drudge", "Harrow", LENGTH, GROUND, flies=("vtol",))
    H.set_round(.48)
    H.set_light()
    ship.atlas, reg, side, lid = paint()
    shell(ship, reg)
    markings(ship)
    runners(ship, side)
    ladder(ship)
    side_door(ship, reg)
    ramp(ship)
    tail(ship)
    nose(ship)
    flaps(ship, lid)
    arm(ship)
    lower(ship)
    upper(ship)
    ship.shape("hull", [HULL.point(s, q) for s in (HULL.ss[0], HULL.ss[2], HULL.ss[3]) for q in HULL.corners()[:-1]])
    ship.shape("nose", [HULL.point(s, q) for s in HULL.ss[3:] for q in HULL.corners()[:-1]])
    for s, n in ((1, "right"), (-1, "left")):
        ship.shape(f"runner_{n}", [(s*x, y, z) for x in (RX0, RX1) for y in (RY0, RY1) for z in (RZ0, RZ1)])
    ship.shape("engines", [(x, y, z) for x in (-2.8, 2.8) for y in (-18.5, -15.9) for z in (-4.3, 1.4)])
    guns.turret(ship, "turret_1", (0, -9), "Gravel", 4, "Harrow")
    return ship
