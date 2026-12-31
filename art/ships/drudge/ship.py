"""Harrow Drudge: a 37 m miner that hangs on its lift engines and digs with the arm on its roof.

Lower deck, tail to nose: engineer's bay, ore hold, ramp bay, workshop. Upper deck: bunks and washroom,
mess, lobby with the side door, cab. The tops of the runners are level with the upper deck.
"""
import functools
import math
import numpy as np
from drudge import harrow as H
from drudge.harrow import BELLY, SHOULDER, SIDE, ROOF, YELLOW, SOOT, STEEL, section
from shipkit import guns, Atlas, Ship, T, chain, detail, fine, prims as P, rot
from shipkit.mats import BLACK, DARK, GREY, RED, pal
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

RX0, RX1, RZ0, RZ1, RY0, RY1 = 3.9, 8.82, -3.3, -1.1, -12.9, 12.9
LIFT_X, LIFT_Y, LIFT_R = 5.04, (-6.66, 6.66), 1.0
FOOT_X, FOOT_Y = 5.88, (-11.1, 11.1)
ARM_AT, BOOM, FORE, ARM_X = (-.34, 8.3, 2.98), 12.4, 12.7, .68
BOOM_UP, FORE_DOWN = -170, 81


@functools.cache
def paint():
    at = Atlas(4096, 4096, H.YEL, seed=38)
    at.px_per_m = 100
    reg = at.region(3700, 2900, a=(0, LENGTH), b=(0, 1))
    H.paint_hull(reg, HULL, RIBS, at=21.1, size=86, seed=38, heat_nose=33.4,
                 grey=[(16.7, 25.2, SIDE, .30, .55), (3.5, 5.7, SIDE, 0, .62), (12.3, 14.5, SHOULDER, 0, 1),
                       (7.9, 10.1, SIDE, .55, .78), (23.3, 25.2, ROOF, 0, 1)])
    for port in (False, True):
        reg.text("DR 38", 4.6, side_q(.75, port), 44, "#E8E2D2", turn=port, tracking=4)
        a, b = sorted((side_q(-.95, port), side_q(.1, port)))
        reg.rect(12.45, a, 14.35, b, "#7E2A20", rough=.55)       # red service panel at walkway height
        reg.text("FUEL AND AIR", 13.4, side_q(-.02, port), 17, "#E8E2D2", turn=port, tracking=2)
        reg.text("CUTTING HEAT  STAND CLEAR", 27.98, HULL.face(SIDE, .66, port), 13, "#1B1917", turn=port, tracking=1)
    q0, q1 = side_q(.97), side_q(1.1)
    H.hazard(reg, DOOR[0]-.05, q0, DOOR[1]+.05, q1, .2)
    q = HULL.face(BELLY, 1.32/3.2)
    for a, b in ((0, q), (1-q, 1)):                              # warning edge round the ramp
        for s0, s1 in ((S(RAMP[0])-.14, S(RAMP[0])), (S(RAMP[1]), S(RAMP[1])+.14)):
            H.hazard(reg, s0, a, s1, b, .3)
    side = at.region(2580, 200, a=(-12.9, 12.9), b=(-3.05, -1.2))
    side.fill(H.YEL, rough=.55)
    side.panels(np.linspace(-12.1, 12.1, 14), [-3.05, -2.1, -1.2], tone=.05, rivet=True)
    side.rect(-6.52, -3.05, -2.79, -1.2, H.GRY, metal=.25)
    H.rust(side, -12.9, -3.05, 12.9, -1.2, .14, "#6B4420", 41, 1.4)
    H.rust(side, -12.9, -3.05, 12.9, -1.2, .05, "#472312", 42, .5, run=1)
    side.chips(-12.9, -3.05, 12.9, -1.2, 260, "#4A4642", 2)
    for k, c in enumerate("DRUDGE"):                             # set by hand to fit between two ribs
        side.text(c, (k-2.5)*.27, -1.62, 44, "#1B1917")
    for y in (-7.45, 7.45):
        side.text("LIFT ROCKET", y, -1.52, 20, "#1B1917", tracking=2)
        side.text("KEEP CLEAR", y, -1.76, 20, "#1B1917", tracking=2)
    sign = at.region(2660, 60, a=(0, 26.6), b=(0, .6))
    H.hazard(sign, 0, 0, 26.6, .6, .8)
    H.rust(sign, 0, 0, 26.6, .6, .15, seed=6)
    lid = at.region(1240, 420, a=(0, 6.2), b=(0, 2.1))
    lid.fill(H.YEL, rough=.55)
    lid.panels(np.linspace(0, 6.2, 5), [0, 2.1], tone=.06, rivet=True)
    H.hazard(lid, 0, 0, 6.2, .22, .4)
    H.rust(lid, 0, 0, 6.2, 2.1, .16, "#6B4420", 51, 1.2)
    H.rust(lid, 0, 0, 6.2, 2.1, .05, "#472312", 52, .4)
    return at, reg, side, sign, lid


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
        o.join(H.hoop(HULL, s, b0, b1, .2, .11, H.PLATE if k % 2 or s < 4 else YELLOW))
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
                o.join(P.cyl(.14, .1, H.PLATE, 14, bevel=.02), m)
                o.join(P.cyl(.09, .16, "darkmetal", 12), m)


def runners(ship, side, sign):
    o = ship.outside
    # In this order the first and last leg are on one side, which the facing check needs to see a straight line.
    for x, y in ((1, 0), (-1, 0), (-1, 1), (1, 1)):
        H.leg(ship, f"gear_{'right' if x > 0 else 'left'}_{'front' if y else 'rear'}", x*FOOT_X, FOOT_Y[y], RZ0, GROUND, .95, .25)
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
            o.join(H.quad(p, "paint", side, bx))
        for y, f in ((RY0, -1), (RY1, 1)):
            p = [(x*6.4+f*2, y+f*.008, -1.75), (x*6.4-f*2, y+f*.008, -1.75), (x*6.4-f*2, y+f*.008, -1.35), (x*6.4+f*2, y+f*.008, -1.35)]
            o.join(H.quad(p, "paint", sign, (6, 0, 10, .6)))
        o.join(P.nav_light("lightgreen" if x > 0 else "lightred", .1).turned("y", 90*x).at(x*(RX1+.05), 11.2, -1.6))
        ship.lamp(f"nav_{n}", (x*9.1, 11.2, -1.6), "#54F08A" if x > 0 else "#FF3A26", .6, 8, "nav")
        if detail() == 2:
            continue
        for y0 in (-9.3, -4.4):                                  # propellant bottles strapped to the walkway
            for k in range(3):
                bot = P.lathe([(0, -1.5), (.3, -1.42), (.42, -1.2), (.42, 1.2), (.3, 1.42), (0, 1.5)], (H.LAG, H.PIPERED, H.LAG)[k], 18)
                o.join(bot.turned("x", 90).at(x*(4.75+.95*k), y0, RZ1+.55))
            for q in (-.85, .85):
                o.join(P.box(3.0, .12, .16, YELLOW, .015, (x*5.7, y0+q, RZ1+.08)))
                o.join(P.box(3.0, .12, .06, "darkmetal", .01, (x*5.7, y0+q, RZ1+1.0)))
                for k in range(4):
                    o.join(P.box(.08, .1, .95, "darkmetal", 0, (x*(4.28+.95*k), y0+q, RZ1+.52)))
            ship.solid((x*5.7, y0, RZ1+.52), (3.0, 3.0, 1.04), kind="furniture")
        o.join(H.pipe([(x*4.15, -10.6, RZ1+.2), (x*4.15, 6.2, RZ1+.2)], .08, H.PIPERED, 1.8))
        o.join(P.box(1.2, .8, .7, H.YPLATE, .02, (x*7.6, 9.9, RZ1+.36)))
        o.join(H.hose_coil(.34).turned("x", 90).at(x*7.6, 9.49, RZ1+.4))
        ship.solid((x*7.6, 9.9, RZ1+.36), (1.2, .8, .72), kind="furniture")
    if detail() < 2:                                             # braces under the runners
        for x in (-1, 1):
            for y in (-9, -3, 3, 9):
                o.join(H.beam((x*3.75, y, -4.6), (x*4.6, y, RZ0+.02), .16, .2, YELLOW))


def ladder(ship):
    """Side ladder in three lengths that slide out of one another, down from the starboard walkway."""
    x, y, step = RX1+.16, 4.5, (RZ1-GROUND)/3
    def rungs(w, m):
        r = P.ladder(step, w, m, .3) if detail() < 2 else P.box(w, .04, step, m, 0, (0, 0, step/2))
        return r.turned("z", 90)
    ship.outside.join(rungs(.62, YELLOW).at(x, y, RZ1-step))
    for z in (RZ1-.15, RZ1-step+.15):
        for s in (-1, 1):
            ship.outside.join(P.box(.2, .05, .05, "darkmetal", 0, (x-.1, y+s*.31, z)))
    for s in (-.31, .31):
        ship.outside.join(P.rail([(x-.02, y+s, RZ1+1.05), (x-.5, y+s, RZ1+1.05)], .02, YELLOW, True, RZ1))
        ship.outside.join(P.rod((x, y+s, RZ1), (x, y+s, RZ1+1.05), .02, YELLOW))
    a = ship.part("bay_ladder_mid", (x+.05, y, RZ1-step))
    a.join(rungs(.54, YELLOW).at(0, 0, .02))
    ship.moves(a, "bay_ladder", slide=-step, axis="z")
    b = ship.part("bay_ladder_low", (x+.10, y, RZ1-step), parent="bay_ladder_mid")
    b.join(rungs(.46, RED).at(0, 0, .04))
    ship.moves(b, "bay_ladder", slide=-step+.04, axis="z")
    ship.ladder("ladder_side", (x+.6, y, GROUND), (x-.75, y, RZ1), (1, 0, 0))
    ship.entry("entry_side", (x+1.5, y, GROUND), "bay_ladder")


def side_door(ship, reg):
    y = sum(DOOR_Y)/2
    p = ship.part("door_side", (3.9, y, UP))
    p.join(HULL.patch(*DOOR, "paint", reg.uv, inner="harrow_grey").at(-3.9+.17, -y, -UP))
    if detail() < 2:
        p.join(H.handwheel(.16).turned("y", 90).at(.17, 0, 1.05))
        for z in (.12, 1.88):
            p.join(P.box(.05, .8, .07, YELLOW, .01, (.19, 0, z)))
    ship.moves(p, "door_side", slide=-1.0, axis="y")
    for z in (UP-.03, .99):
        ship.outside.join(P.box(.2, 2.05, .07, "darkmetal", .01, (4.0, y-.5, z)))
    ship.outside.join(P.box(.5, .9, .06, "grate", 0, (3.72, y, UP-.03)))
    ship.door("door_side", (3.9, y, UP), (.9, 2.0), ("lobby", "outside"), airtight=True, seconds=2)
    ship.solid((3.95, y, 0), (.14, .9, 2.0), door="door_side")
    ship.solid((3.74, y, UP-.05), (.5, .9, .1), kind="floor")


def ramp(ship):
    y0, y1, w = RAMP
    ln, drop = y1-y0, LOW-GROUND
    a = math.degrees(math.asin(drop/ln))
    p = ship.part("door_ramp", (0, y0, LOW))
    prof = [(.22, -.32), (ln-.03, -.32), (ln-.03, -.08), (ln-.03, 0), (.02, 0)]
    v = [(s*(w-.025), y, z) for s in (-1, 1) for y, z in prof]
    n = len(prof)
    p.join(Mesh().add(v, [(4, 3, 8, 9)], "grate"))
    p.join(Mesh().add(v, [(0, 5, 6, 1)][::1], "tile").flipped())
    p.join(Mesh().add(v, [tuple(range(n))[::-1], tuple(range(n, 2*n)), (1, 6, 7, 2)[::-1], (2, 7, 8, 3)[::-1], (4, 9, 5, 0)[::-1]], YELLOW))
    if detail() < 2:
        for k in range(12):
            p.join(P.box(2*w-.25, .05, .03, YELLOW, 0, (0, .4+k*(ln-.6)/11, .012)))
    ship.moves(p, "door_ramp", turn=-a, axis="x")
    ship.door("door_ramp", (0, (y0+y1)/2, LOW), (2.4, 2.4), ("ramp_bay", "outside"), airtight=True, seconds=6)
    ship.solid((0, (y0+y1)/2, LOW-.16), (2*w, ln, .32), kind="floor", door="door_ramp")
    r = math.radians(a)
    ship.solid((0, y0+math.cos(r)*ln/2, LOW-math.sin(r)*ln/2-.05), (2*w, ln, .1), rot("x", -a), "ramp", "door_ramp", "open")
    ship.entry("entry_ramp", (0, y0+math.cos(r)*ln+1.2, GROUND), "door_ramp")
    q = [(x, y, z) for z in (-5.5, LOW) for x, y in ((-w, y0), (w, y0), (w, y1), (-w, y1))]
    ship.outside.join(Mesh().add(q, [(k, (k+1) % 4, 4+(k+1) % 4, 4+k)[::-1] for k in range(4)], "darkmetal"))
    if detail() < 2:
        for s in (-1, 1):                                        # jacks, drawn from the hull's edge
            ship.outside.join(P.box(.1, .3, .2, YELLOW, .01, (s*(w-.02), y0+.5, -5.38)))


def tail(ship):
    o = ship.outside
    y = -15.9
    for i, (x, z) in enumerate(((-1.52, .15), (1.52, .15), (-1.52, -3.0), (1.52, -3.0))):
        H.main_engine(ship, i+1, x, -18.5, z, 1.3, 2.1)
        for a in range(4 if detail() < 2 else 0):
            c, s = math.cos(math.radians(45+90*a)), math.sin(math.radians(45+90*a))
            o.join(P.rod((x+c*.95, y, z+s*.95), (x+c*.5, y-.75, z+s*.5), .05, STEEL, 6))
    for x in (-3.0, 0, 3.0):
        o.join(P.box(.26, .34, 5.9, YELLOW, .03, (x, y-.1, -1.5)))
    for z in (1.6, -1.42, -4.5):
        o.join(P.box(6.2, .3, .26, YELLOW, .03, (0, y-.1, z)))
    for s in (-1, 1):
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
                                   (34.6, HULL.face(SIDE, .5, True)), (31.4, HULL.face(SIDE, .6)), (31.4, HULL.face(SIDE, .6, True)),
                                   (4.6, HULL.face(BELLY, .5)), (4.6, HULL.face(BELLY, .5, True)), (31, HULL.face(BELLY, .3))], .13, .36)


def nose(ship):
    o = ship.outside
    for port in (False, True):
        s = -1 if port else 1
        for k in (0, 1):
            m = HULL.on(35.0+.0*k, HULL.face(ROOF, .15+.4*k, port))
            o.join(P.box(.5, .34, .22, DARK, .02), m)
            o.join(P.box(.02, .3, .16, "light", 0), m @ T(s*.26, 0, .02))
        for k in (.25, .75):                                     # bolted tow plates on the nose block
            o.join(P.box(.8, .5, .07, H.PLATE, .02), HULL.on(36.6, HULL.face(SIDE, k, port)))
        o.join(P.tube([(s*.75, 18.2, -3.0), (s*.75, 18.48, -3.1), (s*.75, 18.48, -3.5), (s*.75, 18.2, -3.6)], .07, YELLOW, 8, .08))
        ship.lamp(f"landing_{'left' if port else 'right'}", (s*.8, 16.9, -1.4), "#FFF4E0", 4, 90, "landing", (0, .9, -.45))
    o.join(H.light_bar(6, .55, .28, .14).at(0, 10.35, 2.4))
    for x in (-1.6, 0, 1.6):
        ship.lamp(f"work_{x:+.0f}" if x else "work_0", (x, 10.7, 2.65), "#FFF4E0", 3, 70, "landing", (0, .93, -.36))
    # roof: scanner dish, hatches, rails
    o.join(P.lathe([(.4, 0), (.4, .2), (.34, .42), (.2, .58), (0, .64)], H.CREAM, 20).at(1.8, 7.6, 2.4))
    if detail() == 2:
        return
    for x, y, h in ((-2.1, 6.4, 2.3), (-1.8, 6.9, 1.6), (2.2, 5.4, 1.9)):
        o.join(P.rod((x, y, 2.4), (x, y, 2.4+h), .022, DARK, 5))
    o.join(P.box(1.0, 1.0, .16, "harrow_grey", .03, (1.75, 5.3-1.2, 2.47)))
    o.join(H.handwheel(.24).at(1.75, 4.1, 2.55))
    for s in (-1, 1):
        o.join(P.tube([(s*2.35, 3.0, 2.4), (s*2.35, 3.0, 2.62), (s*2.35, 9.6, 2.62), (s*2.35, 9.6, 2.4)], .03, YELLOW, 6, .1))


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
            p.join(H.quad(q, "paint", lid, bx))
            p.join(P.box(w-.16, l-.2, .03, pal("#5B1F17", .6, .3), 0, (-x*w/2, 0, -.055)))
            if detail() < 2:
                for k in range(4):
                    for j in (.35, .8, 1.25):
                        p.join(P.box(.11, l/4-.35, .07, YELLOW, .02, (-x*j, -l/2+l/4*(k+.5), .075)))
                for k in range(1, 4):
                    p.join(P.box(w-.2, .05, .05, "darkmetal", 0, (-x*w/2, -l/2+l/4*k, -.075)))
                for k in (-2.3, 0, 2.3):
                    p.join(P.cyl(.07, .5, "darkmetal", 10).turned("x", 90).at(0, k+.25, -.01))
            ship.moves(p, "panels", turn=80*x, axis="y")
    for x in (-1, 1):                                            # kerbs beside the arm's channel
        o.join(P.box(.08, 13.1, .1, "darkmetal", .01, (x*.8, -4.95, 2.45)))


def arm(ship):
    """Digging arm, folded in the channel between the flaps: boom aft, forearm forward beside it."""
    sx, sy, sz = ARM_AT
    o = ship.outside
    o.join(P.cyl(.75, .16, "darkmetal", 24).at(sx, sy, 2.4))
    for s in (-1, 1):
        o.join(P.slab([(-.55, 0), (.55, 0), (.26, .75), (-.26, .75)], -.05, .05, YELLOW)
               .moved(np.array([[0, 0, 1, sx+s*.36], [1, 0, 0, sy], [0, 1, 0, 2.5], [0, 0, 0, 1.0]])))
    o.join(P.cyl(.14, .92, STEEL, 16).turned("y", 90).at(sx-.46, sy, sz))
    b = ship.part("arm_boom", ARM_AT)
    b.join(P.cyl(.29, .56, "darkmetal", 18).turned("y", 90).at(-.28, 0, 0))
    b.join(H.beam((0, -.1, 0), (0, -BOOM+.2, 0), .42, .5, YELLOW, .95))
    b.join(P.cyl(.32, 1.2, "darkmetal", 18).turned("y", 90).at(-.24, -BOOM, 0))
    if detail() < 2:
        b.join(P.rod((-.3, -.8, .1), (-.3, -5.2, .1), .1, "darkmetal", 10))
        b.join(P.rod((-.3, -5.2, .1), (-.3, -9.8, .1), .06, STEEL, 10))
        for y in (-.8, -5.2, -9.8):
            b.join(P.box(.26, .22, .28, "darkmetal", .015, (-.28, y, .1)))
        for x in (-.1, .02, .12):
            b.join(P.tube([(x, -.3, .33), (x, -4, .3), (x, -BOOM+.3, .31)], .035, (BLACK, RED, BLACK)[int(x*10+1) % 3], 6))
        for k in range(5):
            b.join(P.box(.46, .3, .1, H.PLATE, .012, (0, -1.6-2.2*k, .27)))
    ship.moves(b, "arm", turn=BOOM_UP, axis="x", start=0, end=.9)
    f = ship.part("arm_fore", (sx+ARM_X, sy-BOOM, sz), parent="arm_boom")
    f.join(H.beam((0, .2, 0), (0, FORE*.6, 0), .36, .46, YELLOW, .95))
    f.join(H.beam((0, FORE*.58, 0), (0, FORE-.4, 0), .27, .33, pal("#77756F", .45, .7), .7))
    for s in (-1, 1):
        f.join(P.box(.06, 1.0, .22, "darkmetal", .015, (s*.27, FORE-.42, 0)))
    f.join(P.box(.6, .12, .24, "darkmetal", .015, (0, FORE-.88, 0)))
    if detail() < 2:
        f.join(P.tube([(-.1, .5, .26), (-.1, 6.5, .27), (-.08, FORE-1, .2)], .035, BLACK, 6))
        f.join(P.box(.34, .3, .2, DARK, .015, (0, 6.4, -.33)))
        f.join(P.box(.3, .02, .15, "light", 0, (0, 6.56, -.33)))
        f.join(P.box(.44, .5, .14, H.PLATE, .015, (0, 3.0, .27)))
    ship.moves(f, "arm", turn=FORE_DOWN, axis="x", start=.1, end=1)
    d = ship.part("arm_drum", (sx+ARM_X, sy-BOOM+FORE, sz), parent="arm_fore")
    d.join(P.cyl(.42, .46, "darkmetal", 20, bevel=.03).turned("y", 90).at(-.23, 0, 0))
    for i in range(4 if fine() else 0):
        for k in range(12):
            d.join(P.cyl(.055, .17, STEEL, 6, r2=.015).at(0, 0, .40).turned("x", 30*k+9*i).at((i-1.5)*.12, 0, 0))
    ship.mark("arm_tip", (sx+ARM_X, sy-BOOM+FORE, sz))
    ship.mark("arm_shoulder", ARM_AT)
    o.join(P.box(.9, .3, .12, "darkmetal", .015, (0, -3.0, 2.48)))      # cradle


# ------------------------------------------------------------------ inside
def on_wall(m, x, y, z, side):
    """Put something drawn on z = 0 (facing +Z, X along, Y up) on a wall. side: the way the wall faces, as 'x+', 'y-'..."""
    a = {"x+": 90, "x-": -90, "y+": 180, "y-": 0}[side]
    return m.moved(chain(T(x, y, z), rot("z", a), rot("x", 90)))


def block(ship, x, y, z, w, d, h, mat="harrow_grey", bevel=.012, solid=True):
    ship.inside.join(P.box(w, d, h, mat, bevel, (x, y, z+h/2)))
    if solid:
        ship.solid((x, y, z+h/2), (w, d, h), kind="furniture")


ORE = [pal(c, .95) for c in ("#6E5846", "#5E4B3C", "#7C6650", "#8A7358")]


def rocks(x0, x1, y0, y1, z, seed, high=.55):
    """A bin's worth of broken rock, heaped in the middle."""
    rng = np.random.default_rng(seed)
    nx, ny = max(4, int((x1-x0)/.22)), max(4, int((y1-y0)/.25))
    X, Y = np.linspace(x0, x1, nx), np.linspace(y0, y1, ny)
    v = []
    for yy in Y:
        for xx in X:
            e = min((xx-x0)/(x1-x0), (x1-xx)/(x1-x0), 1)*2
            g = min(1, min(yy-y0, y1-yy)*1.4)
            v.append((xx, yy, z+high*min(1, e*1.3)*g+rng.uniform(-.08, .08)))
    m = Mesh()
    for i in range(ny-1):
        for j in range(nx-1):
            k = i*nx+j
            for t in ((k, k+1, k+nx+1), (k, k+nx+1, k+nx)):
                m.add([v[q] for q in t], [(0, 1, 2)], ORE[int(rng.integers(4))])
    for _ in range(int((x1-x0)*(y1-y0)*3)):
        r = rng.uniform(.08, .22)
        xx, yy = rng.uniform(x0+.25, x1-.25), rng.uniform(y0+.25, y1-.25)
        g = P.box(r*2, r*1.6, r*1.4, ORE[int(rng.integers(4))], r*.5)
        m.join(g.turned("z", rng.uniform(0, 180)).turned("x", rng.uniform(-40, 40)).at(xx, yy, z+high*.85))
    return m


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
    H.box_room(ship, "workshop", "Workshop", (-2.75, 8.1, LOW), (2.75, 12.3, LOW_TOP), 0, [gap("-y", -1.0)])
    if not fine():
        return
    # engineer's bay: the eight parts, four a side
    for k, kind in enumerate(("reactor", "engines", "tanks", "cooler", "shield", "long_drive", "air_plant", "scanner")):
        s = 1 if k < 4 else -1
        H.bay(ship, kind, (s*X, -13.85+1.35*(k % 4), LOW), (-s, 0, 0), 1.25)
    for s in (-1, 1):
        H.pipes(ship, s*X, -3.45, -14.6, -9.0, -s, [(0, .07, H.PIPERED), (.2, .05, STEEL), (.42, .11, H.LAG), (.72, .07, H.PIPEBLUE)])
        ins.join(on_wall(H.gauges(4, .11, (30, 200, 110, 70)), s*1.5, -14.59, -3.4, "y+"))
    ins.join(P.box(1.9, .5, .95, "harrow_grey", .02, (0, -14.33, LOW+.48)))
    ship.solid((0, -14.33, LOW+.48), (1.9, .5, .96), kind="furniture")
    ins.join(H.switches(18, 6, .09, 3).moved(chain(T(0, -14.33, LOW+.96), rot("z", 180))))
    H.screen(ship, "screen_power", (0, -14.40, LOW+1.42), .6, .45, 10, 180)
    ship.term("term_power", (0, -14.05, LOW+1.0), "power", (0, 1, 0))
    ship.term("fuses", (1.5, -14.5, LOW+1.7), "fuses", (0, 1, 0), 1.6)
    ins.join(P.seat("darkmetal", "canvas", "leather").turned("z", 180).at(0, -13.4, LOW))
    ship.solid((0, -13.4, LOW+.5), (.6, .6, 1), kind="furniture")
    ship.seat("seat_engineer", (0, -13.4, LOW+.52), (0, -13.5, LOW+1.25), "engineer", (0, -1, 0))
    ins.join(H.pipe([(0, -14.6, -2.5), (0, -9.02, -2.5)], .24, H.LAG, .8))
    ins.join(P.extinguisher().at(-.85, -9.13, LOW+.4))
    for s in (-1, 1):
        H.dress(ship, s*X, -s, -14.6, -9.0, LOW, LOW_TOP, 20+s, 1.4, [(-14.5, -9.35)])
        ins.join(H.locker(.55, .4, 1.9, YELLOW).at(s*2.0, -9.02, LOW))
        ship.solid((s*2.0, -9.22, LOW+.95), (.55, .4, 1.9), kind="furniture")
    ins.join(P.box(2.2, 4.3, .012, "rubber", 0, (0, -11.4, LOW+.008)))
    for y in (-14.5, -11.6, -9.1):
        H.portal(ship, -X, X, y, LOW, LOW_TOP, .12, .12)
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
        H.pipes(ship, s*X, -3.1, -8.9, -1.5, -s, [(0, .05, STEEL), (.16, .07, H.PIPEBLUE), (.36, .05, YELLOW)])
        for y in (-7.2, -3.2):                                   # chutes down from the crusher
            ins.join(P.slab([(-.42, -.42), (.42, -.42), (.42, .42), (-.42, .42)], -.55, 0, H.YPLATE).at(s*2.0, y, LOW_TOP))
            ins.join(P.box(.7, .7, .02, BLACK, 0, (s*2.0, y, LOW_TOP-.555)))
    ins.join(P.box(.7, 7.3, .1, "rubber", .02, (0, -5.2, LOW_TOP-.35)))                 # conveyor under the ceiling
    for s in (-1, 1):
        ins.join(P.box(.06, 7.36, .22, YELLOW, .01, (s*.38, -5.2, LOW_TOP-.35)))
    for y in (-8.8, -5.2, -1.6):
        H.portal(ship, -X, X, y, LOW, LOW_TOP, .12, .12, gusset=0)
    for y in (-7.4, -3.0):
        H.bulb(ship, f"light_ore_{int(-y)}", (.75, y, LOW_TOP), 3.4, 7)
    ship.mark("ore_bucket", (0, -5.2, LOW+1.6))
    ship.term("term_ore", (.9, -2.0, LOW+1.3), "ore_doors", (-1, 0, 0))
    # ramp bay: crates to starboard, stair up to port
    H.stairs(ship, (-2.62, 1.2, LOW), UP-LOW, 4.2, .74)
    for y in (2.05, 3.35, 4.65, 5.95, 7.25):
        ship.crate_slot((2.35, y, LOW))
        ship.crate_slot((2.35, y, LOW+1.2))
    for y in (6.2, 7.4):
        ship.crate_slot((-2.4, y, LOW))
    for x, y, c in ((2.35, 2.05, "#6B7A52"), (2.35, 3.35, "#B0652F"), (2.35, 5.95, "#A99C7E")):
        ins.join(P.crate(c).at(x, y, LOW))
        ship.solid((x, y, LOW+.6), (1.2, 1.2, 1.2), kind="crate")
    for y in np.arange(1.45, 8.0, 1.3):
        ins.join(P.box(1.4, .05, .012, YELLOW, 0, (2.35, y, LOW+.006)))
    for x in (-1.27, 1.27):
        ins.join(P.box(.1, 5.7, .014, YELLOW, 0, (x, 4.25, LOW+.007)))
    for z in (1.0, 2.1):
        ins.join(P.rail([(X-.06, 1.5, LOW+z), (X-.06, 7.9, LOW+z)], .022, YELLOW, False))
    H.pipes(ship, X, -2.95, -1.4, 8.0, -1, [(.0, .05, STEEL), (.2, .09, H.PIPERED), (.48, .06, H.LAG)])
    H.pipes(ship, -X, LOW+.25, -1.4, 1.1, 1)
    H.dress(ship, X, -1, -1.4, 8.0, LOW, LOW+2.15, 5, 1.3, [(-1.3, .55)])
    H.dress(ship, -X, 1, -1.4, 8.0, LOW, LOW+2.15, 6, 1.3, [(-1.3, 5.3)])
    for k in range(2):
        ins.join(H.locker(.7, .5, 2.0).turned("z", -90).at(X-.01, -.9+.74*k, LOW))
    ship.solid((X-.26, -.53, LOW+1), (.52, 1.5, 2.0), kind="furniture")
    ship.term("locker_suit", (X-.55, -.5, LOW+1.2), "suit_locker", (-1, 0, 0))
    ins.join(on_wall(H.switches(4, 6, .08, 4), 1.0, -1.39, LOW+1.35, "y+"))
    ship.term("term_ramp", (1.0, -1.3, LOW+1.35), "door_ramp", (0, 1, 0))
    ins.join(P.extinguisher().turned("z", 90).at(-X+.1, -1.0, LOW+1.6))
    beam = P.box(.14, 9.2, .2, YELLOW, .015, (.6, 3.3, LOW_TOP-.12))                    # hoist rail
    ins.join(beam).join(P.box(.3, .4, .26, RED, .02, (.6, 6.6, LOW_TOP-.33)))
    ins.join(P.rod((.6, 6.6, LOW_TOP-.45), (.6, 6.6, LOW_TOP-.8), .015, STEEL, 5))
    for y in (-1.25, 1.35, 7.85):
        H.portal(ship, -X, X, y, LOW, LOW_TOP, .12, .12)
    for y in (0, 3.6, 6.9):
        H.bulb(ship, f"light_ramp_{y:.0f}", (-1.0, y, LOW_TOP), 3.8, 7)
    # workshop
    H.dress(ship, -2.75, 1, 8.1, 12.3, LOW, LOW+2.1, 7, 1.4)
    for s in (-1, 1):
        ins.join(H.locker(.7, .45, 2.0, (YELLOW, H.OLIVE)[s > 0]).at(s*1.55, 12.28, LOW))
        ship.solid((s*1.55, 12.05, LOW+1), (.7, .45, 2.0), kind="furniture")
    ins.join(P.box(1.6, 2.8, .012, "rubber", 0, (0, 10.2, LOW+.008)))
    ins.join(P.box(.5, .5, .5, H.PIPEBLUE, .02, (.2, 11.75, LOW+.25)))
    ship.solid((.2, 11.75, LOW+.25), (.5, .5, .5), kind="furniture")
    block(ship, 2.35, 10.2, LOW, .75, 3.6, .92, "harrow_grey")
    ins.join(P.box(.82, 3.7, .06, "wood", .01, (2.33, 10.2, LOW+.95)))
    ins.join(P.box(.02, 3.4, .95, "harrow_grey", 0, (2.73, 10.2, LOW+1.65)))
    rng = np.random.default_rng(2)
    for k in range(15):                                          # tools hung on the board
        y, z, h = 8.8+.2*k, LOW+1.55+.25*(k % 2), rng.uniform(.16, .34)
        ins.join(P.box(.02, .035, h, STEEL, .004, (2.70, y, z)))
        ins.join(P.box(.03, .06, .08, (RED, YELLOW, H.PIPEBLUE)[k % 3], .008, (2.69, y, z-h/2)))
    ins.join(H.toolbox().turned("z", 80).at(2.3, 9.0, LOW+.98))
    ins.join(P.cyl(.1, .16, "darkmetal", 10).at(2.2, 11.4, LOW+.98)).join(P.box(.12, .34, .12, H.PIPEBLUE, .02, (2.2, 11.4, LOW+1.2)))
    for k in range(3):                                           # spare drill heads on a rack
        y = 9.0+1.15*k
        ins.join(P.cyl(.3, .34, "darkmetal", 16, bevel=.02).turned("y", 90).at(-2.55, y, LOW+1.0))
        for j in range(10):
            ins.join(P.cyl(.04, .12, STEEL, 6, r2=.012).at(0, 0, .29).turned("x", 36*j).at(-2.38, y, LOW+1.0))
    block(ship, -2.4, 10.15, LOW, .7, 3.6, .66, H.YPLATE)
    ship.term("workbench", (1.95, 10.2, LOW+1.0), "workbench", (-1, 0, 0))
    H.pipes(ship, -2.75, -3.0, 8.1, 12.3, 1, [(0, .05, H.PIPERED), (.2, .1, H.LAG), (.5, .06, STEEL)])
    ins.join(on_wall(H.gauges(3, .13), 0, 12.29, -3.3, "y-"))
    ins.join(on_wall(H.hose_coil(.3), -.75, 12.3, -3.9, "y-"))
    for y in (8.25, 12.15):
        H.portal(ship, -2.75, 2.75, y, LOW, LOW_TOP, .12, .12)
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
        q = [(x, y, z) for z in (LOW_TOP, UP) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]
        ins.join(Mesh().add(q, [(k, (k+1) % 4, 4+(k+1) % 4, 4+k)[::-1] for k in range(4)], "harrow_grey"))
        ins.add([(-X, y0, UP-.01), (x0, y0, UP-.01), (x0, y1, UP-.01), (-X, y1, UP-.01)], [(0, 1, 2, 3)], "grate")
        ins.join(P.rail([(x1+.04, y1-.05, UP+1.0), (x1+.04, y0-.04, UP+1.0), (-X+.05, y0-.04, UP+1.0)], .022, YELLOW, True, UP))
        ins.join(P.tube([(x1+.04, y1-.05, UP+.5), (x1+.04, y0-.04, UP+.5), (-X+.05, y0-.04, UP+.5)], .018, YELLOW, 6))
        ship.solid((x1+.04, (y0+y1)/2, UP+.5), (.06, y1-y0-.1, 1.0), kind="rail")
        ship.solid(((x1-X)/2, y0-.04, UP+.5), (X+x1, .06, 1.0), kind="rail")
        lobby(ship)
        mess(ship)
        bunks(ship)
    cab(ship)


def lobby(ship):
    ins, X = ship.inside, XU
    for k in range(4):                                           # suits: lockers along the starboard side
        ins.join(H.locker(.78, .55, 2.1, (H.OLIVE, YELLOW, H.OLIVE, H.PIPEBLUE)[k]).turned("z", -90).at(X-.01, 1.5+.84*k, UP))
    ship.solid((X-.28, 2.76, UP+1.05), (.56, 3.4, 2.1), kind="furniture")
    ship.term("locker_lobby", (X-.6, 2.7, UP+1.2), "suit_locker", (-1, 0, 0))
    ins.join(P.box(.42, 2.6, .06, "wood", .01, (1.9, 2.7, UP+.46)))
    for y in (1.7, 3.7):
        ins.join(P.box(.36, .06, .44, YELLOW, .008, (1.9, y, UP+.22)))
    ship.solid((1.9, 2.7, UP+.24), (.42, 2.6, .5), kind="furniture")
    H.pipes(ship, -X, UP+.3, 5.6, 8.7, 1)
    H.dress(ship, -X, 1, .4, 5.5, UP, UP+2.2, 8, 1.25)
    H.dress(ship, X, -1, .4, 8.7, UP, UP+2.0, 9, 1.18, [(1.0, 4.5), (6.0, 8.6)])
    block(ship, -2.9, 1.0, UP, 1.1, .9, 1.0, H.YPLATE)            # pump set
    ins.join(P.cyl(.26, .8, H.PIPEBLUE, 18, bevel=.03).turned("y", 90).at(-3.3, 1.0, UP+1.28))
    ins.join(H.pipe([(-2.6, 1.0, UP+1.3), (-2.2, 1.0, UP+1.3), (-2.2, 1.0, UP+2.58)], .06, H.PIPERED, .5))
    ship.solid((-2.9, 1.0, UP+1.25), (1.1, .9, .5), kind="furniture")
    ins.join(P.box(1.3, 8.1, .012, "rubber", 0, (0, 4.55, UP+.008)))
    H.pipes(ship, X, .95, .4, 6.8, -1, [(0, .06, H.PIPERED), (.2, .035, STEEL)])
    ins.join(H.pipe([(-.95, .42, 1.2), (-.95, 8.68, 1.2)], .2, H.LAG, .9))
    ins.join(P.box(.5, 8.2, .05, "grate", 0, (1.1, 4.55, 1.28)))                       # cable tray
    for k, c in enumerate((BLACK, RED, YELLOW, BLACK, H.PIPEBLUE)):
        ins.join(P.rod((.93+.08*k, .42, 1.33), (.93+.08*k, 8.68, 1.33), .025, c, 5))
    ins.join(on_wall(H.gauges(3, .1), -X+.005, 7.2, .75, "x+"))
    ins.join(on_wall(H.hose_coil(), X, 6.35, .2, "x-"))
    ins.join(on_wall(H.switches(3, 4, .07, 6), X-.005, 8.25, .25, "x-"))
    ship.term("term_side_door", (X-.05, 8.25, .25), "door_side", (-1, 0, 0))
    ins.join(P.extinguisher().turned("z", 90).at(-X+.1, 5.75, UP+1.35))
    ins.join(H.toolbox().turned("z", 25).at(-2.7, 7.9, UP))
    for y in (.52, 3.0, 5.75, 8.58):
        H.portal(ship, -X, X, y, UP, UP_TOP)
    for y in (1.8, 4.6, 7.4):
        H.bulb(ship, f"light_lobby_{y:.0f}", (0, y, UP_TOP), 3.4, 7)


def mess(ship):
    ins, X = ship.inside, XU
    block(ship, 2.95, -2.3, UP, .95, 3.0, .9)                    # galley along starboard
    ins.join(P.box(1.0, 3.1, .05, STEEL, .008, (2.95, -2.3, UP+.925)))
    ins.join(P.box(.5, .6, .03, "darkmetal", .01, (2.95, -3.2, UP+.955)))
    for a in (-.14, .14):
        ins.join(P.cyl(.1, .02, BLACK, 14).at(2.95, -3.2+a, UP+.97))
    ins.join(P.cyl(.12, .2, RED, 16, r2=.08, bevel=.02).at(2.95, -3.06, UP+.99))
    ins.join(P.box(.45, .55, .02, DARK, .01, (2.95, -1.6, UP+.952)))
    ins.join(P.tube([(3.3, -1.6, UP+.95), (3.3, -1.6, UP+1.25), (3.08, -1.6, UP+1.25), (3.08, -1.6, UP+1.15)], .018, STEEL, 8, .06))
    ins.join(P.box(.4, 3.0, .05, YELLOW, .008, (3.28, -2.3, UP+1.55)))
    for k, c in enumerate(("#7A3B2A", "#35506A", "#CFC6AE", "#5D6146", "#B0652F", "#CFC6AE")):
        ins.join(P.cyl(.09, .2+.04*(k % 3), pal(c, .7), 12, bevel=.01).at(3.28, -3.55+.47*k, UP+1.58))
    for y in (-3.5, -2.65, -1.8, -.95):
        ins.join(P.box(.02, .72, .7, H.OLIVE, .006, (2.47, y+-.05, UP+.45)))
        ins.join(P.handle(.2, STEEL).turned("y", -90).turned("x", 90).at(2.46, y-.05, UP+.68))
    block(ship, -1.75, -2.0, UP+.70, 1.0, 2.4, .06, "wood", solid=False)                # table under the windows
    ins.join(P.box(.16, 1.8, .7, "harrow_grey", .01, (-1.75, -2.0, UP+.35)))
    ship.solid((-1.75, -2.0, UP+.38), (1.0, 2.4, .76), kind="furniture")
    ins.join(P.box(.5, 2.4, .1, "leather", .03, (-3.1, -2.0, UP+.47)))
    ins.join(P.box(.5, 2.4, .42, H.YPLATE, .01, (-3.1, -2.0, UP+.21)))
    ship.solid((-3.1, -2.0, UP+.26), (.5, 2.4, .52), kind="furniture")
    for y in (-2.8, -2.0, -1.2):
        ins.join(P.cyl(.17, .06, "leather", 14, bevel=.02).at(-.85, y, UP+.46)).join(P.cyl(.035, .46, STEEL, 8).at(-.85, y, UP))
    for x, y, c in ((-1.5, -2.7, RED), (-1.95, -1.5, H.CREAM), (-1.45, -1.3, RED)):
        ins.join(P.cyl(.04, .09, c, 12).at(x, y, UP+.76))
    ins.join(P.box(.22, .3, .012, H.CREAM, 0, (-1.8, -2.2, UP+.765)))
    H.pipes(ship, -X, 1.0, -4.5, .3, 1, [(0, .05, H.PIPEBLUE), (.18, .07, H.LAG)])
    H.dress(ship, X, -1, -.6, .3, UP, UP+2.0, 10, .9)
    ins.join(H.pipe([(.9, -4.48, 1.3), (.9, .28, 1.3)], .17, H.LAG, .9))
    ins.join(on_wall(P.box(1.1, .7, .02, H.CREAM, .004), -1.5, .29, .4, "y-"))          # rota and notices
    for k, c in enumerate((H.PIPEBLUE, RED, H.OLIVE, YELLOW)):
        ins.join(on_wall(P.box(.2, .28, .012, c, 0), -1.88+.25*k, .275, .42, "y-"))
    for y in (-4.4, .2):
        H.portal(ship, -X, X, y, UP, UP_TOP)
    for x in (-1.75, 1.9):
        H.bulb(ship, f"light_mess_{'port' if x < 0 else 'galley'}", (x, -2.0, UP_TOP), 3.4, 6)
    ship.term("galley", (2.4, -2.3, UP+1.0), "food", (-1, 0, 0))


def bunks(ship):
    ins, X = ship.inside, XU
    n = 0
    for y in (-8.1, -5.75):                                      # two double bunks to port, one to starboard
        for z in (0, 1.15):
            n += 1
            ins.join(H.bunk(2.0, .85).at(-X+.44, y, UP+z+.02))
        for a in (-1.02, 1.02):
            ins.join(P.box(.06, .06, 2.3, YELLOW, .008, (-X+.86, y+a, UP+1.15)))
        ship.solid((-X+.44, y, UP+.9), (.88, 2.05, 1.8), kind="furniture")
        ins.join(P.ladder(1.5, .34, YELLOW).turned("z", 90).at(-X+.93, y-.7, UP))
        ins.join(P.box(.02, .9, .95, H.OLIVE, .004, (-X+.9, y+.52, UP+1.95-.22)))
        ship.term(f"bed_{n//2}", (-X+.9, y, UP+.6), "bed", (1, 0, 0))
    for z in (0, 1.15):
        ins.join(H.bunk(2.0, .85).mirrored().at(.05, -8.1, UP+z+.02))
    for a in (-1.02, 1.02):
        ins.join(P.box(.06, .06, 2.3, YELLOW, .008, (-.36, -8.1+a, UP+1.15)))
    ship.solid((.05, -8.1, UP+.9), (.88, 2.05, 1.8), kind="furniture")
    ship.term("bed_3", (-.4, -8.1, UP+.6), "bed", (-1, 0, 0))
    for k in range(2):
        ins.join(H.locker(.6, .45, 1.95).turned("z", -90).at(.49, -6.6+.64*k, UP))
    ship.solid((.27, -6.28, UP+1), (.46, 1.3, 1.95), kind="furniture")
    ins.join(H.pipe([(-1.4, -9.18, 1.35), (-1.4, -4.62, 1.35)], .12, H.LAG, .9))
    ins.join(on_wall(H.gauges(2, .09), -1.4, -9.19, .6, "y+"))
    H.portal(ship, -X, .5, -9.1, UP, UP_TOP)
    H.portal(ship, -X, .5, -4.7, UP, UP_TOP, gusset=0)
    H.bulb(ship, "light_bunks", (-1.6, -6.6, UP_TOP), 3.0, 6)
    # washroom
    block(ship, 3.2, -5.6, UP+.72, .55, 1.3, .16, "lining", .03, False)
    ins.join(P.box(.36, .5, .03, STEEL, .01, (3.18, -5.6, UP+.87)))
    ins.join(P.box(.02, 1.1, .7, STEEL, .004, (3.48, -5.6, UP+1.55)))
    ship.solid((3.2, -5.6, UP+.45), (.55, 1.3, .9), kind="furniture")
    ins.join(P.box(.5, .42, .42, "lining", .05, (3.15, -7.0, UP+.24))).join(P.box(.16, .42, .5, "lining", .02, (3.4, -7.0, UP+.62)))
    ship.solid((3.2, -7.0, UP+.3), (.6, .42, .6), kind="furniture")
    ins.join(P.box(1.6, .05, 2.1, "glassclear", 0, (2.7, -7.7, UP+1.05)))
    ship.solid((2.7, -7.7, UP+1.05), (1.6, .06, 2.1))
    ins.join(P.box(1.55, 1.4, .06, STEEL, .01, (2.7, -8.48, UP+.03)))
    ins.join(P.tube([(3.45, -8.5, UP+.9), (3.45, -8.5, UP+2.1), (3.1, -8.5, UP+2.1)], .02, STEEL, 8, .08)).join(P.cyl(.1, .03, STEEL, 14).at(3.1, -8.5, UP+2.05))
    ins.join(P.rail([(.68, -7.6, UP+1.2), (.68, -6.4, UP+1.2)], .02, YELLOW, False))
    ins.join(P.box(.03, .5, .7, pal("#B0652F", .95), .01, (.68, -7.0, UP+.86)))
    H.pipes(ship, .6, .8, -9.2, -4.6, 1, [(0, .04, STEEL), (.12, .04, H.PIPEBLUE), (.26, .05, H.PIPERED)])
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
    ins.add([(-w1, 13.55, UP), (w1, 13.55, UP), (w1, 13.55, -.37), (-w1, 13.55, -.37)], [(0, 1, 2, 3)], H.WALL)
    ship.solid((0, 12.2, UP-.05), (2*w0, 3.1, .1), kind="floor")
    ship.solid((0, 13.45, UP+.6), (2*w0, .9, 1.2))
    for s in (-1, 1):
        ship.solid((s*(w1+.25), 12.1, UP+1), (.3, 2.9, 2.0))
    top = UP+.3
    seats = (("seat_pilot", -1.0, 11.65, "pilot"), ("seat_arm", 1.0, 11.65, "crew"))
    for name, x, y, role in seats:
        ins.join(P.box(.72, .85, .3, "harrow_grey", .015, (x, y, UP+.15)))
        ins.join(P.box(.74, .06, .06, YELLOW, .008, (x, y-.42, top-.03)))
        ins.join(P.seat("darkmetal", "canvas", "leather").at(x, y, top))
        ship.solid((x, y, UP+.55), (.72, .85, 1.1), kind="furniture")
        ship.seat(name, (x, y, top+.52), (x, y+.12, top+1.27), role)
    for name, s, role in (("seat_scanner", -1, "scanner"), ("seat_load", 1, "engineer")):
        ins.join(P.seat("darkmetal", "canvas", "leather").turned("z", 90 if s < 0 else -90).at(s*2.2, 9.75, UP))
        ship.solid((s*2.2, 9.75, UP+.5), (.6, .6, 1), kind="furniture")
        ship.seat(name, (s*2.2, 9.75, UP+.52), (s*2.3, 9.75, UP+1.25), role, (s, 0, 0))
    if not fine():
        return
    dz = -.42
    ins.join(P.box(5.2, .7, .05, H.OLIVE, .012).turned("x", -14).at(0, 13.25, dz+.06))
    ins.join(P.box(5.2, .06, .5, "harrow_grey", .01).turned("x", -18).at(0, 12.92, dz-.2))
    ins.join(P.box(5.24, .05, .05, YELLOW, .01, (0, 12.88, dz+.08)))
    for x, n in ((-1.55, "course"), (-1.0, "load"), (-.45, "systems"), (.72, "radar"), (1.28, "flight")):
        H.screen(ship, f"screen_{n}", (x, 12.80, dz-.12), .42, .315, 28, 0)
    for x, n in ((-2.2, 3), (.14, 2), (2.0, 3)):
        ins.join(H.gauges(n, .065).moved(chain(T(x, 12.82, dz-.06), rot("x", 66))))
        ins.join(H.switches(6, 3, .06, 5+n+int(x)).moved(chain(T(x, 12.78, dz-.27), rot("x", 66))))
    # centre console: one lever for each main rocket
    block(ship, 0, 12.0, UP, .56, 1.5, .58)
    ins.join(H.switches(6, 8, .065, 11).at(0, 11.6, UP+.59))
    ins.join(P.cyl(.05, .1, RED, 14, bevel=.008).at(.16, 12.0, UP+.58))
    for i in range(4):
        x = -.18+.12*i
        l = ship.part(f"lever_main_{i+1}", (x, 12.35, UP+.6), where="inside")
        l.join(P.rod((0, 0, 0), (0, 0, .22), .011, STEEL, 6).turned("x", 28))
        l.join(P.cyl(.03, .07, RED, 10, bevel=.006).at(0, 0, .20).turned("x", 28))
        ship.moves(l, f"lever_main_{i+1}", turn=-56, axis="x")
    for x, y in ((-1.0, 12.35), (1.0, 12.35)):
        ins.join(P.rod((x, y, UP), (x, y-.1, UP+.86), .03, "darkmetal", 8))
        ins.join(P.cyl(.027, .16, BLACK, 10, bevel=.006).turned("x", 10).at(x, y-.1, UP+.85))
        for s in (-1, 1):
            ins.join(P.box(.13, .03, .22, "darkmetal", .006).turned("x", -35).at(x+s*.2, 12.75, UP+.2))
    # side desks
    for s, n in ((-1, "scan"), (1, "ore")):
        ins.join(P.box(.55, 1.7, .06, "harrow_grey", .012, (s*(X-.28), 9.75, UP+.78)))
        ins.join(P.box(.4, 1.6, .7, H.WALL, .01, (s*(X-.2), 9.75, UP+.38)))
        ship.solid((s*(X-.28), 9.75, UP+.4), (.56, 1.7, .8), kind="furniture")
        ins.join(H.switches(4, 14, .07, 12+s).at(s*(X-.33), 9.75, UP+.81))
        H.screen(ship, f"screen_{n}", (s*(X-.12), 9.12, UP+1.35), .5, .375, 6, -90*s)
        ins.join(on_wall(H.gauges(2, .09), s*(X-.005), 10.52, .9 if s < 0 else .9, "x-" if s > 0 else "x+"))
        ins.join(P.tube([(s*(X-.04), 9.05, 1.25), (s*(X-.12), 9.05, 1.25), (s*(X-.12), 10.45, 1.25), (s*(X-.04), 10.45, 1.25)], .018, YELLOW, 8, .04))
    ship.lamp("light_dash", (0, 12.4, .3), H.WARM, .8, 4)
    ship.term("term_arm", (1.0, 12.7, dz), "arm", (0, -1, 0), 1.4)
    # overhead panel and frames
    ins.join(P.box(2.4, .9, .1, "harrow_grey", .015, (0, 10.1, UP_TOP-.05)))
    ins.join(H.switches(26, 9, .08, 2).turned("x", 180).at(0, 10.1, UP_TOP-.1))
    H.portal(ship, -X, X, 8.92, UP, UP_TOP)
    H.portal(ship, -X-.08, X+.08, 10.7, UP, UP_TOP, .15, .16, gusset=.4)
    H.pipes(ship, -X, UP+.2, 8.8, 10.7, 1, [(0, .05, H.PIPERED), (.15, .04, STEEL)])
    ins.join(P.extinguisher().at(-1.0, 8.98, UP+.2))
    for x in (-2.0, 2.0):
        H.bulb(ship, f"light_cab_{'port' if x < 0 else 'starboard'}", (x, 9.7, UP_TOP), 2.7, 6)


def build():
    ship = Ship("drudge", "Harrow", LENGTH, GROUND, flies=("vtol",))
    ship.atlas, reg, side, sign, lid = paint()
    shell(ship, reg)
    runners(ship, side, sign)
    ladder(ship)
    side_door(ship, reg)
    ramp(ship)
    tail(ship)
    nose(ship)
    flaps(ship, lid)
    arm(ship)
    guns.turret(ship, "turret_1", (0, -9), "Gravel", 4, "Harrow")
    lower(ship)
    upper(ship)
    ship.shape("hull", [HULL.point(s, q) for s in (HULL.ss[0], HULL.ss[2], HULL.ss[3]) for q in HULL.corners()[:-1]])
    ship.shape("nose", [HULL.point(s, q) for s in HULL.ss[3:] for q in HULL.corners()[:-1]])
    for s, n in ((1, "right"), (-1, "left")):
        ship.shape(f"runner_{n}", [(s*x, y, z) for x in (RX0, RX1) for y in (RY0, RY1) for z in (RZ0, RZ1)])
    ship.shape("engines", [(x, y, z) for x in (-2.8, 2.8) for y in (-18.5, -15.9) for z in (-4.3, 1.4)])
    return ship
