"""Harrow Pick: a 12 m ore sled for one person.

Nose to tail: cab, bunk room, engine room, open ore bucket, two main rockets. A runner down each side
holds two lift rockets and two feet. The starboard runner is split so the door can drop between its halves.
The lids over the bucket stand up as heat panels and air brakes.
"""
import functools
import math
import numpy as np
from drudge import harrow as H
from drudge.harrow import BELLY, SHOULDER, SIDE, ROOF, YELLOW, SOOT, section
from shipkit import Ship, fittings as F, T, chain, detail, fine, prims as P, rot
from shipkit.mats import BLACK, DARK, RED, STEEL, pal
from drudge.things import CAST
from shipkit.mesh import Mesh

LENGTH, ORIGIN, GROUND = 12.0, 6.0, -2.6
FLOOR, CEIL, WALL_X = -1.55, .75, 1.3
S = lambda y: y+ORIGIN

HULL = H.Frame([
    (1.15, section(1.15, 1.35, 1.05, -1.55, -1.35, .8, 1.05)),
    (1.5, section(1.3, 1.5, 1.2, -1.8, -1.6, .9, 1.2)),
    (10.35, section(1.3, 1.5, 1.2, -1.8, -1.6, .9, 1.2)),
    (11.5, section(1.0, 1.22, .92, -1.62, -1.4, -.72, -.52)),
    (12.0, section(.72, .92, .66, -1.38, -1.2, -.88, -.76))], ORIGIN)


def side_q(z, port=False):
    return HULL.face(SIDE, (z+1.6)/2.5, port)


DOOR_Y = (.42, 1.28)
DOOR = (S(DOOR_Y[0]), S(DOOR_Y[1]), side_q(FLOOR), side_q(.45))
SIDEWIN = (S(3.2), S(4.1), side_q(-.4), side_q(.6))
SIDEWIN_P = (SIDEWIN[0], SIDEWIN[1], 1-SIDEWIN[3], 1-SIDEWIN[2])
GLASS = (10.45, 11.36, HULL.face(SIDE, .52), HULL.face(SIDE, .52, True))
BUCKET = (S(-4.35), S(-1.45), HULL.face(ROOF, 0), HULL.face(ROOF, 0, True))
CHUTE = (-3.7, -2.1, .62)                                         # y0, y1, half width of the belly doors
CQ = HULL.face(BELLY, CHUTE[2]/1.3)
HOLES = [DOOR, SIDEWIN, SIDEWIN_P, GLASS, BUCKET,
         (S(CHUTE[0]), S(CHUTE[1]), 0, CQ), (S(CHUTE[0]), S(CHUTE[1]), 1-CQ, 1)]
RIBS = (1.6, 5.35, 6.28, 7.42, 9.05, 10.3)

RX0, RX1, RZ0, RZ1 = 1.5, 3.32, -1.08, 0.0                        # runners
LIFT_X, LIFT_Y, LIFT_R = 2.03, (-2.16, 2.16), .36
FOOT_X, FOOT_Y = 2.31, (-3.6, 3.6)
RIM = 1.5                                                        # top of the bucket
SHOULDER_AT, BOOM, FORE, ARM_X = (0, 3.0, 1.56), 3.9, 4.5, .34   # arm
BOOM_UP, FORE_DOWN = -166.8, 80.8


H.colours(HULL, [(7.42, 9.05, SIDE, 0, .62), (1.6, 3.4, SIDE, 0, .58), (5.35, 6.28, ROOF, 0, 1)], 11.4,
          [("pal:#57544F:.6:.3", 1.15, 1.5, SIDE, 0, 1, 0)])


@functools.cache
def paint():
    at = H.picture((2048, 2048), 12, 158)
    reg = at.region(1900, 1700, a=(0, LENGTH), b=(0, 1))
    H.paint_hull(reg, HULL, RIBS, 12)
    side = at.region(1900, 170, a=(-4.6, 4.6), b=(-.88, -.08))  # the runners' outer faces
    H.dirt(side, -4.6, -.88, 4.6, -.08, np.linspace(-4.6, 4.6, 8), [-.88, -.08], 21, 1)
    return at, reg, side


def markings(ship):
    """Lettering and warning bars, as shapes on the skin."""
    for port in (False, True):
        H.say(ship, HULL, "HARROW", 3.48, HULL.face(SIDE, .72, port), port, .40)
        H.say(ship, HULL, "PK 12", 8.25, side_q(.50, port), port, .24)
        H.say(ship, HULL, "ORE SLED  8 T MAX", 8.25, side_q(.27, port), port, .085)
    H.warn(ship, HULL, (DOOR[0]+DOOR[1])/2, side_q(.545), DOOR[1]-DOOR[0]+.04, .08, False, .16)
    H.seams(ship, HULL, [HULL.face(SIDE, .5), HULL.face(SIDE, .5, True)], 1.6, 11.4, HOLES)


def y_plate(pts, mat, facing=1):
    """Flat face across the ship from (x, y, z) points, facing +Y or -Y."""
    p = np.asarray(pts, float)
    n = np.cross(p[1]-p[0], p[2]-p[0])
    ids = tuple(range(len(p)))
    return Mesh().add(p, [ids if n[1]*facing > 0 else ids[::-1]], mat)


def wrap(hole, depth, mat):
    """Inside faces of a hole that goes round corners."""
    s0, s1, q0, q1 = hole
    qs = [q0]+[q for q in HULL.corners() if q0 < q < q1]+[q1]
    ring = [(s0, q) for q in qs]+[(s1, q) for q in qs[::-1]]
    n = len(ring)
    v = [HULL.point(*p) for p in ring]+[HULL.point(*p, -depth) for p in ring]
    return Mesh().add(v, [(k, (k+1) % n, n+(k+1) % n, n+k)[::-1] for k in range(n)], mat)


def hull_shell(ship, reg):
    o = ship.outside
    o.join(HULL.body("paint", reg.uv, HOLES, step=1.2))
    o.join(HULL.ends(H.PLATE))
    o.join(HULL.ends("tile", aft=False))
    # windscreen: one hole over five faces, split by bars along the corners
    qs = [GLASS[2]]+[q for q in HULL.corners() if GLASS[2] < q < GLASS[3] and q != .5]+[GLASS[3]]
    o.join(HULL.skin([GLASS[0], GLASS[1]], qs, "glass", out=-.04))
    o.join(wrap(GLASS, .2, DARK))
    for w in (SIDEWIN, SIDEWIN_P):
        o.join(HULL.skin(list(w[:2]), list(w[2:]), "glass", out=-.04))
        o.join(HULL.jamb(*w, .2, DARK))
        for q in w[2:]:
            o.join(H.strake(HULL, w[0]-.05, w[1]+.05, q, .09, .035))
        for s in w[:2]:
            o.join(H.hoop(HULL, s, w[2], w[3], .09, .035))
    o.join(HULL.jamb(*DOOR, .2, DARK))
    for q in qs:
        o.join(H.strake(HULL, GLASS[0]-.05, GLASS[1]+.05, q, .10, .045))
    o.join(H.hoop(HULL, GLASS[1], GLASS[2], GLASS[3], .10, .045))
    # ribs
    b0, b1 = HULL.face(1, 0), HULL.face(1, 0, True)
    for s in RIBS:
        if BUCKET[0] < s < BUCKET[1]:
            continue
        o.join(H.hoop(HULL, s, b0, b1, .13, .075, H.PLATE if s in (1.6, 5.35) else YELLOW))
    for port in (False, True):
        for a, b in ((1.6, 3.4), (3.4, 5.35)):
            o.join(H.ribs_on(HULL, a, b, SHOULDER, port, 1, .3, .7, .1, .05))
        o.join(H.ribs_on(HULL, 7.42, 9.05, SIDE, port, 2, .3, .62, .08, .04, H.PLATE, .2))
        for s in (8.0, 8.6):
            if fine():
                o.join(P.box(.05, .05, .09, STEEL, .01).moved(HULL.on(s, HULL.face(SHOULDER, .5, port), .03)))


def bucket(ship):
    o = ship.outside
    y0, y1 = BUCKET[0]-ORIGIN, BUCKET[1]-ORIGIN
    x, m = 1.2, H.GREYWALL
    for s in (-1, 1):                                            # coaming
        o.join(P.box(.12, y1-y0+.24, RIM-1.1, H.YPLATE, .012, (s*(x+.0), (y0+y1)/2, (RIM+1.1)/2)))
        for k in range(6 if detail() < 2 else 0):
            o.join(P.box(.06, .08, RIM-1.18, H.PLATE, .008, (s*(x+.085), y0+.2+(y1-y0-.4)*k/5, (RIM+1.16)/2)))
    for y in (y0, y1):
        o.join(P.box(2*x-.12, .12, RIM-1.1, H.YPLATE, .012, (0, y, (RIM+1.1)/2)))
    a, b, w = CHUTE
    top = [(-x+.06, y0+.06), (x-.06, y0+.06), (x-.06, y1-.06), (-x+.06, y1-.06)]
    low = [(-w, a), (w, a), (w, b), (-w, b)]
    v = [(*p, RIM-.02) for p in top]+[(*p, -1.7) for p in low]+[(*p, -1.8) for p in low]
    o.join(Mesh().add(v, [(k, (k+1) % 4, 4+(k+1) % 4, 4+k) for k in range(4)], m))
    o.join(Mesh().add(v, [(4+k, 4+(k+1) % 4, 8+(k+1) % 4, 8+k) for k in range(4)], "darkmetal"))
    if fine():                                                   # wear bars up the hopper sides
        for s in (-1, 1):
            for k in range(5):
                t = (k+.5)/5
                o.join(P.rod((s*(x-.07), y0+.2+(y1-y0-.4)*t, RIM-.1), (s*(w+.01), a+.05+(b-a-.1)*t, -1.66), .022, "darkmetal", 10))
    for s, n in ((1, "right"), (-1, "left")):                    # belly doors, heat plate below
        d = ship.part(f"bay_ore_{n}", (s*w, (a+b)/2, -1.8))
        d.join(P.box(w-.01, b-a-.02, .05, "tile", .006, (-s*w/2, 0, .025)))
        for k in (-.5, 0, .5):
            d.join(P.box(w*.9, .07, .05, "darkmetal", .006, (-s*w/2, k, .07)))
        ship.moves(d, "bay_ore", turn=-88*s, axis="y")
    ore = ship.part("cargo_ore")                                 # the game hides or lowers this
    if detail() < 2:
        rng = np.random.default_rng(4)
        nx, ny = (13, 17) if fine() else (6, 8)
        X, Y = np.linspace(-.97, .97, nx), np.linspace(-4.12, -1.68, ny)
        v = []
        for yy in Y:
            for xx in X:
                edge = min(1-abs(xx)/.98, 1-abs(yy+2.9)/1.24)
                z = .42+.5*min(1, edge*2.2)+(rng.uniform(-.07, .07) if edge > .03 else 0)
                j = .04 if edge > .03 else 0
                v.append((xx+rng.uniform(-j, j), yy+rng.uniform(-j, j), z))
        brown = [pal(c, .95) for c in ("#6E5846", "#5E4B3C", "#7C6650")]
        for i in range(ny-1):
            for j in range(nx-1):
                k = i*nx+j
                for t in ((k, k+1, k+nx+1), (k, k+nx+1, k+nx)):
                    ore.join(Mesh().add([v[q] for q in t], [(0, 1, 2)], brown[int(rng.integers(3))]))
        for k in range(60 if fine() else 0):
            xx, yy = rng.uniform(-.82, .82), rng.uniform(-3.95, -1.85)
            r = rng.uniform(.06, .19)
            edge = min(1-abs(xx)/.98, 1-abs(yy+2.9)/1.24)
            ore.join(H.rock(r, 40+k, brown[int(rng.integers(3))], 2 if r > .13 else 1).at(xx, yy, .42+.5*min(1, edge*2.2)+r*.25))
    ship.mark("ore_bucket", (0, -2.9, .9))
    ship.mark("cam_belly", (0, 0, -1.84))                     # the flight screen looks straight down from here
    # lids: heat panels and air brakes
    for s, n in ((1, "right"), (-1, "left")):
        hx = s*(x+.03)
        p = ship.part(f"panel_{n}", (hx, (y0+y1)/2, RIM+.05))
        w2, l2 = x+.02, y1-y0+.2
        p.join(P.box(w2, l2, .045, H.YPLATE, .008, (-s*w2/2, 0, .01)))
        p.join(P.box(w2-.12, l2-.16, .02, "bare", 0, (-s*w2/2, 0, -.018)))
        for e in (-1, 1):
            p.join(H.stripes(w2-.06, .18, .28, H.INK, .0355).at(-s*w2/2, e*(l2/2-.12)))
        for k in range(5 if detail() < 2 else 0):
            p.join(P.box(w2*.8, .07, .05, YELLOW, .012, (-s*w2*.52, -l2/2+.35+k*(l2-.9)/4, .05)))
        if fine():
            for k in (-1, 0, 1):
                p.join(P.cyl(.04, .3, "darkmetal", 20).turned("x", 90).at(0, k*1.1+.15, 0))
                p.join(P.box(.02, .7, .012, "darkmetal", 0, (-s*w2*.5, k*.9, -.03)))
        ship.moves(p, "panels", turn=78*s, axis="y")


def runners(ship, plate):
    o = ship.outside
    kw = dict(r=LIFT_R, pad=.42, taper=.3, chine=.2)
    H.runner(ship, RX0, RX1, -4.6, .3, RZ0, RZ1, 1, [(LIFT_X, -2.16)], [(FOOT_X, -3.6)], **kw)
    H.runner(ship, RX0, RX1, 1.4, 4.6, RZ0, RZ1, 1, [(LIFT_X, 2.16)], [(FOOT_X, 3.6)], **kw)
    H.runner(ship, RX0, RX1, -4.6, 4.6, RZ0, RZ1, -1, [(LIFT_X, y) for y in LIFT_Y], [(FOOT_X, y) for y in FOOT_Y], **kw)
    # In this order the first and last leg are on one side, which the facing check needs to see a straight line.
    for x, y in ((1, 0), (-1, 0), (-1, 1), (1, 1)):
        H.leg(ship, f"gear_{'right' if x > 0 else 'left'}_{'front' if y else 'rear'}",
              x*FOOT_X, FOOT_Y[y], RZ0, GROUND, RZ1-RZ0, pad=.42, strut=.11)
    i = 0
    for x in (1, -1):
        for y in LIFT_Y:
            i += 1
            H.lift_engine(ship, i, x*LIFT_X, y, RZ0, LIFT_R, tuck=-(x > 0 and y > 0))    # the door gap is just aft
    rails = [(1, [(1.62, 4.25), (3.24, 4.25), (3.24, 1.48)]), (1, [(3.24, .22), (3.24, -4.25), (1.62, -4.25)]),
             (-1, [(1.62, 4.25), (3.24, 4.25), (3.24, .5)]), (-1, [(3.24, -.1), (3.24, -4.25), (1.62, -4.25)])]
    for s, pts in rails:
        H.walkway(ship, pts, RZ1, s, posts=1.2, h=.95)
    for s, a, b in ((1, -4.2, -.05), (1, 1.75, 4.2), (-1, -4.2, 4.2)):     # rubbing strake along the outside
        o.join(P.box(.10, b-a, .16, "rubber", .02, (s*(RX1+.06), (a+b)/2, -.42)))
        o.join(P.box(.05, b-a, .22, "darkmetal", .01, (s*(RX1+.02), (a+b)/2, -.42)))
    for s, a, b in ((1, -4.45, .25), (1, 1.45, 4.45), (-1, -4.45, 4.45)):
        ship.solid((s*(RX0+RX1)/2, (a+b)/2, (RZ0+RZ1)/2), (RX1-RX0, b-a, RZ1-RZ0))
        if detail() < 2:                                         # painted plate over the flat outer face
            x, a, b = s*(RX1+.004), a+.15 if a < 0 else a+.25, b-.15 if b > 1 else b-.25
            p = [(x, a, -.88), (x, b, -.88), (x, b, -.08), (x, a, -.08)]
            bx = (a, -.88, b, -.08)
            if s < 0:
                p, bx = [p[1], p[0], p[3], p[2]], (-b, -.88, -a, -.08)
            o.join(H.quad(p, H.PAINT[H.YEL], plate, bx))
            for y in ((2.35, -2.69) if s > 0 else (2.46, -2.46)):
                for t, z in (("LIFT ROCKET", -.13), ("KEEP CLEAR", -.225)):
                    o.join(H.on_side(H.words(t, .07), s).at(s*(RX1+.0085), y, z))
            if a < -3.7:
                o.join(H.on_side(H.words("NO STEP", .10), s).at(s*(RX1+.0085), -3.76 if s > 0 else -3.69, -.22))
    for s, y, f in ((1, 4.6, 1), (1, -4.6, -1), (-1, 4.6, 1), (-1, -4.6, -1)):
        g = P.box(1.42, .20, .012, YELLOW, .002, (0, 0, .006)).join(H.stripes(1.38, .17, .25, H.INK, .0155))
        o.join((H.back if f > 0 else H.front)(g).at(s*2.4, y, -.24))
    # climbing: port runner, then rungs up the hull side to the roof
    for x0, z0, z1, y in ((-RX1, -.84, 0, .2), (-1.5, .05, 1.0, .2)):
        if detail() < 2:
            for z in np.arange(z0, z1-.05, .28):
                o.join(H.on_side(H.rung(), -1).at(x0+.004, y, z))
    ship.ladder("ladder_runner", (-RX1-.6, .2, GROUND), (-RX1+.5, .2, RZ1), (-1, 0, 0))
    ship.ladder("ladder_roof", (-2.1, .2, RZ1), (-.8, .2, 1.2), (-1, 0, 0))
    # tanks strapped along the port walkway, propellant lines to the lift rockets
    if detail() < 2:
        for k, y in enumerate((-1.9, -.8)):
            o.join(H.bottle(.2, .86, H.LAG, valve_top=False).turned("x", -90).at(-2.92, y-.43, .27))
            o.join(P.rod((-2.92, y+.42, .27), (-2.92, y+.50, .27), .05, H.BRASS, 6)).join(P.tube([(-2.92, y+.47, .27), (-2.60, y+.47, .27), (-2.60, y+.47, .09), (-1.6, y+.47, .09)], .018, STEEL, 10, .05))
            for q in (-.25, .20):                                # cradle and strap
                o.join(P.lathe([(.202, -.03), (.212, -.03), (.212, .03), (.202, .03)], YELLOW, 24).turned("x", 90).at(-2.92, y+q, .27))
                o.join(P.box(.44, .07, .13, "darkmetal", .008, (-2.92, y+q, .065)))
                for e in (-1, 1):
                    o.join(P.box(.03, .06, .26, "darkmetal", .004, (-2.92+e*.215, y+q, .13)))
        ship.solid((-2.92, -1.35, .24), (.5, 2.0, .48), kind="furniture")
        o.join(H.pipe([(-1.6, -2.9, 0), (-1.6, -2.9, .09), (-1.6, 2.9, .09), (-1.6, 2.9, 0)], .035, H.PIPERED, 1.0, to=(0, 0, -.09)))
        ln = H.valve(.035, .09).turned("z", 90)
        o.join(ln.at(-1.6, 1.2, .09))


def tail(ship):
    o = ship.outside
    for i, x in enumerate((-.68, .68)):
        H.main_engine(ship, i+1, x, -6.0, -.15, .6, 1.02, wall=-4.85)
        for z in (-.85, .55):
            o.join(H.beam((x*.5, -4.8, z), (x, -5.12, -.15+(.3 if z > 0 else -.3)), .08, mat=YELLOW))
    for x in (-1.28, 0, 1.28):
        o.join(P.box(.13, .2, 1.9, YELLOW, .015, (x*.96, -4.9, -.15)))
    for z in (.78, -1.22):
        o.join(P.box(2.4, .2, .13, YELLOW, .015, (0, -4.9, z)))
    for s in (-1, 1):
        for k, m in enumerate(("lightred", "light", "lightred")):
            o.join(P.nav_light(m, .05).turned("x", 90).at(s*(.45+.2*k), -4.99, .78))
        o.join(P.nav_light("lightred" if s < 0 else "lightgreen", .05).turned("y", 90*s).at(s*(RX1+.008), 4.0, -.2))
        ship.lamp(f"nav_{'right' if s > 0 else 'left'}", (s*3.5, 4.0, -.2), "#54F08A" if s > 0 else "#FF3A26", .4, 5, "nav")
    ship.lamp("tail", (0, -5.1, .78), "#FF3A26", .4, 5, "nav")
    H.small_thrusters(ship, HULL, [(11.0, HULL.face(SIDE, .22)), (11.0, HULL.face(SIDE, .22, True)), (1.27, HULL.face(SIDE, .86)),
                                   (1.27, HULL.face(SIDE, .86, True)), (1.33, .5), (9.7, HULL.face(BELLY, .1)), (2.0, HULL.face(BELLY, .1))], .045, .13)


def nose(ship):
    o = ship.outside
    y = 6.0
    for s in (-1, 1):                                            # headlamps and tow eyes, all behind the 12 m line
        o.join(H.work_lamp(.24, .15), T(s*.36, 5.62, HULL.point(11.62, HULL.face(ROOF, .45))[2]-.02))
        o.join(P.tube([(s*.4, y-.12, -1.36), (s*.4, y+.0, -1.44), (s*.4, y-.16, -1.52), (s*.4, y-.3, -1.44)], .035, YELLOW, 14, .05))
    ship.lamp("landing", (0, 5.95, -.7), "#FFF4E0", 3, 60, "landing", (0, .9, -.45))
    # work lamps, scanner dome, aerials on the cab roof
    o.join(H.light_bar(5, .3, .15, .08).at(0, 4.18, 1.2))
    for x in (-.76, 0, .76):
        ship.lamp(f"work_{x:+.0f}" if x else "work_0", (x, 4.32, 1.36), "#FFF4E0", 2, 40, "landing", (0, .95, -.3))
    o.join(P.lathe([(.17, 0), (.17, .08), (.15, .17), (.09, .25), (0, .28)], H.CREAM, 18).at(-.85, 3.4, 1.2))
    if detail() < 2:
        o.join(H.aerial(.75, .010).at(-1.0, 2.4, 1.2)).join(P.lathe([(.05, 0), (.05, .02), (.022, .05), (.014, .12), (0, .12)], CAST, 20).at(-1.0, 2.4, 1.2))
        o.join(P.box(.3, .5, .12, H.CAST, .015, (.85, 1.1, 1.26)))     # valve chest of the arm's oil
        for a in (-.13, .13):
            o.join(H.valve(.035, .085).at(.85, 1.1+a, 1.37))
            o.join(P.tube([(.925, 1.1+a, 1.37), (1.02, 1.1+a, 1.37), (1.02, 1.1+a, 1.2)], .024, STEEL, 12, .04)).join(H.ring_end(.024).at(1.02, 1.1+a, 1.2))
            o.join(P.tube([(.775, 1.1+a, 1.37), (.60, 1.1+a, 1.37), (.60, 1.1+a, 1.225), (.60, 2.6, 1.225), (.2, 2.8, 1.225)] if a > 0 else
                          [(.775, 1.1+a, 1.37), (.55, 1.1+a, 1.37), (.55, 1.1+a, 1.225), (.55, 2.6, 1.225), (.15, 2.75, 1.225)], .018, BLACK, 10, .06))
        for x in (-1.08, 1.08):
            o.join(P.tube([(x, -.6, 1.2), (x, -.6, 1.3), (x, 2.0, 1.3), (x, 2.0, 1.2)], .018, YELLOW, 12, .05)).join(H.ring_end(.018).at(x, -.6, 1.2)).join(H.ring_end(.018).at(x, 2.0, 1.2))


def arm(ship):
    """Folds flat on the roof: boom aft, forearm forward beside it, cutting drum by the cab."""
    sx, sy, sz = SHOULDER_AT
    o = ship.outside
    o.join(P.cyl(.3, .12, "darkmetal", 30, bevel=.01).at(0, sy, 1.2)).join(H.bolts([(.255*math.cos(k*math.pi/6), sy+.255*math.sin(k*math.pi/6), 1.32) for k in range(12)], .016, .014))
    for s in (-1, 1):
        o.join(P.slab([(-.24, 0), (.24, 0), (.13, .42), (-.13, .42)], -.03, .03, YELLOW)
               .moved(np.array([[0, 0, 1, s*.17], [1, 0, 0, sy], [0, 1, 0, 1.3], [0, 0, 0, 1.0]])))
    o.join(H.knuckle(.085, .50, STEEL).at(0, sy, sz))
    b = ship.part("arm_boom", SHOULDER_AT)
    b.join(P.cyl(.13, .26, "darkmetal", 28).turned("y", 90).at(-.13, 0, 0))
    b.join(H.beam((0, -.05, 0), (0, -BOOM+.1, 0), .2, .24, YELLOW, .42))
    b.join(H.knuckle(.16, .64).at(.17, -BOOM, 0))
    if detail() < 2:
        b.join(H.ram((-.17, -.35, .05), (-.17, -3.2, .05), .045, .45))
        for y in (-.35, -3.2):
            b.join(P.box(.05, .16, .16, "darkmetal", .01, (-.115, y, .05)))
        for x in (.015, .05):
            b.join(P.tube([(x, -.12, .08), (x, -.12, .135), (x, -BOOM+.12, .135), (x, -BOOM+.12, .08)], .015, BLACK, 10, .04))
        for y in (-.6, -1.5, -2.4, -3.3):
            b.join(P.box(.10, .04, .045, STEEL, .004, (.032, y, .135)))
        b.join(P.box(.22, .16, .06, H.PLATE, .008, (0, -2.0, .13)))
    ship.moves(b, "arm", turn=BOOM_UP, axis="x", start=.05, end=1)
    f = ship.part("arm_fore", (sx+ARM_X, sy-BOOM, sz), parent="arm_boom")
    f.join(H.beam((0, .1, 0), (0, FORE-1.6, 0), .17, .22, YELLOW, .42))
    f.join(H.beam((0, FORE-1.7, 0), (0, FORE-.1, 0), .12, .15, pal("#77756F", .45, .7)))
    for s in (-1, 1):
        f.join(P.box(.03, .42, .09, "darkmetal", .008, (s*.115, FORE-.17, 0)))
    f.join(P.box(.25, .05, .1, "darkmetal", .008, (0, FORE-.36, 0)))
    if detail() < 2:
        f.join(P.tube([(-.05, .2, .07), (-.05, .2, .125), (-.05, 2.75, .125), (-.03, 2.95, .092), (-.03, FORE-.4, .092), (-.03, FORE-.4, .04)], .015, BLACK, 10, .05))
        for y in (.5, 1.4, 2.3):
            f.join(P.box(.06, .04, .036, STEEL, .004, (-.05, y, .125)))
        f.join(H.knuckle(.12, .20).at(0, 0, 0))
        f.join(H.work_lamp(.15, .11).turned("y", 180).at(0, 2.2, -.108))
    ship.moves(f, "arm", turn=FORE_DOWN, axis="x", start=.05, end=1)
    d = ship.part("arm_drum", (sx+ARM_X, sy-BOOM+FORE, sz), parent="arm_fore")
    d.join(H.drill_head(.19, .18) if fine() else P.cyl(.21, .18, "darkmetal", 18).turned("y", 90).at(-.09, 0, 0))
    ship.mark("arm_tip", (sx+ARM_X, sy-BOOM+FORE, sz))
    ship.mark("arm_shoulder", SHOULDER_AT)


def entry(ship, reg):
    hz = HULL.point(DOOR[0], DOOR[2])
    hinge = (hz[0], (DOOR_Y[0]+DOOR_Y[1])/2, FLOOR)
    ln, drop = .45-FLOOR, FLOOR-GROUND
    a = math.degrees(math.asin(drop/ln))
    d = ship.part("door_entry", hinge)
    d.join(HULL.patch(*DOOR, "paint", reg.uv, inner=H.CAST).at(*[-c for c in hinge]))
    if detail() < 2:
        for k in range(7):                                       # treads, on the side that ends up on top
            d.join(P.box(.05, .74, .045, "grate", .006, (-.085, 0, .22+.26*k)))
        for s in (-1, 1):
            d.join(P.box(.05, .035, ln-.12, YELLOW, .006, (-.085, s*.385, ln/2)))
        d.join(H.on_side(F.handle(.3, RED), -1).at(-.055, 0, 1.55))
        for e in (-1, 1):                                        # catches at the top, knuckles at the foot
            d.join(P.box(.05, .06, .05, STEEL, .006, (-.085, e*.33, ln-.09))).join(P.rod((-.03, e*.30-.06, 0), (-.03, e*.30+.06, 0), .022, STEEL, 16))
    ship.moves(d, "door_entry", turn=90+a, axis="y")
    ship.door("door_entry", hinge, (DOOR_Y[1]-DOOR_Y[0], ln), ("bunk", "outside"), airtight=True, seconds=3)
    ship.solid((1.45, hinge[1], FLOOR+ln/2), (.1, .86, ln), door="door_entry")
    r = math.radians(a)
    ship.solid((hinge[0]+math.cos(r)*ln/2, hinge[1], FLOOR-math.sin(r)*ln/2), (ln, .84, .06), rot("y", a), "ramp", "door_entry", "open")
    ship.solid((1.42, hinge[1], FLOOR-.05), (.26, .86, .1), kind="floor")
    ship.inside.join(P.box(.22, .86, .02, "grate", 0, (1.4, hinge[1], FLOOR-.006)))
    H.door_button(ship, "door_entry", (RX1+.17, 1.66, GROUND+1.6), (1, 0, 0), bracket=.12)
    ship.entry("entry", (4.3, hinge[1], GROUND), "door_entry")


def rooms(ship):
    ins, X = ship.inside, WALL_X
    mid = (DOOR_Y[0]+DOOR_Y[1])/2
    win = [dict(side=s, at=3.65, w=.9, h=1.0, z=-.4-FLOOR, kind="window") for s in ("+x", "-x")]
    H.box_room(ship, "engine_room", "Engine room", (-X, -1.25, FLOOR), (X, .25, CEIL), 0,
               [dict(side="+y", at=0, w=.8, h=1.98, name="door_engine", joins=("engine_room", "bunk"))])
    H.box_room(ship, "bunk", "Bunk room", (-X, .35, FLOOR), (X, 2.65, CEIL), 0,
               [dict(side="-y", at=0, w=.8, h=1.98, kind="gap"), dict(side="+x", at=mid, w=.86, h=2.0, kind="gap"),
                dict(side="+y", at=.1, w=.8, h=1.98, name="door_cab", joins=("bunk", "cab"))])
    H.box_room(ship, "cab", "Cab", (-X, 2.75, FLOOR), (X, 4.3, CEIL), 0,
               [dict(side="-y", at=.1, w=.8, h=1.98, kind="gap"), *win], skip=("+y",))
    if not fine():
        return cab(ship)
    # engine room: eight parts on two shelves a side
    for k, kind in enumerate(("reactor", "engines", "tanks", "cooler", "shield", "long_drive", "air_plant", "scanner")):
        s, up, y = (1 if k < 4 else -1), k % 2, (-.9, -.24)[k//2 % 2]
        H.bay(ship, kind, (s*(X-.01), y, FLOOR+(.04 if not up else .93)), (-s, 0, 0), .7)
    for s in (-1, 1):
        H.pipes(ship, s*X, .3, -1.25, .25, -s, [(0, .05, H.PIPERED), (.15, .035, STEEL), (.29, .06, H.LAG)], through=(.19,))
    ins.join(H.pipe([(-.55, -1.25, .6), (-.55, .25, .6)], .1, H.LAG, .7, to=(0, 0, .15)))
    ins.join(H.back(H.gauges(3)).at(0, -1.25, .1)).join(H.back(H.switches(8, 5, seed=3)).at(0, -1.25, -.3))
    ins.join(H.pipe([(-.5, -1.25, -.8), (-.5, -1.17, -.8), (.5, -1.17, -.8), (.5, -1.25, -.8)], .04, H.PIPEBLUE)).join(H.valve(.04, .11).turned("x", -90).at(0, -1.17, -.8))
    ins.join(H.back(H.louvre(.9, .34)).at(0, -1.25, -1.25))
    ship.term("term_power", (0, -1.2, -.3), "power", (0, 1, 0))
    H.portal(ship, -X, X, .19, FLOOR, CEIL, .07, .08, gusset=0)
    H.bulb(ship, "light_engine", (.2, -.5, CEIL), 1.5)
    # bunk room
    ins.join(H.bunk(1.95, .72, seed=4, drawers=2).at(-X+.375, 1.62, FLOOR))
    ship.solid((-X+.37, 1.62, FLOOR+.25), (.72, 1.95, .5), kind="furniture")
    shelf = H.tray(1.4, .24, H.YELLOW, .05).join(H.books(6, 3).at(-.62, -.215, 0)).join(H.jar(.055, .16, H.CREAM).at(.05, -.12, 0)).join(H.jar(.045, .13, H.PIPEBLUE).at(.20, -.11, 0))
    ins.join(shelf.join(H.books(3, 8).at(.42, -.215, 0)).turned("z", 90).at(-X, 1.88, -.10))
    ins.join(H.locker(.56, .4, 1.85).turned("z", -90).at(X, 2.33, FLOOR))
    ship.solid((X-.21, 2.33, FLOOR+.93), (.42, .56, 1.86), kind="furniture")
    ship.term("locker_suit", (X-.45, 2.33, -.7), "suit_locker", (-1, 0, 0))
    g = P.box(.60, .34, .80, H.CAST, .008, (0, -.17, .44)).join(P.box(.62, .40, .035, STEEL, .008, (0, -.20, .8575)))    # galley, back on the wall
    g.join(H.cupboards(.60, .74, 2, drawers=(0,)).at(0, -.34, .09)).join(H.hob(.34, .32).at(.10, -.20, .875))
    g.join(H.kettle().turned("z", 200).at(.018, -.165, .894)).join(H.mug().turned("z", -60).at(-.20, -.24, .875)).join(H.mug(H.PIPEBLUE).turned("z", 30).at(-.23, -.12, .875))
    ins.join(g.turned("z", -90).at(X, 1.71, FLOOR))
    ship.solid((X-.2, 1.71, -1.1), (.4, .6, .88), kind="furniture")
    ins.join(H.on_side(H.gauges(2, .07), -1).at(X, 1.71, -.1)).join(H.on_side(H.intercom(), -1).at(X, 1.42, -.25))
    H.pipes(ship, X, .5, 1.4, 2.65, -1, [(0, .05, H.PIPEBLUE), (.12, .03, STEEL)], through=(2.59,))
    H.pipes(ship, -X, .3, .35, 2.65, 1, [(0, .04, H.LAG), (.14, .055, H.PIPERED), (.3, .035, STEEL)], through=(.41, 2.59))
    ins.join(H.pipe([(-.6, .35, .6), (-.6, 2.65, .6)], .1, H.LAG, .7, to=(0, 0, .15)))
    for y in (.41, 2.59):
        H.portal(ship, -X, X, y, FLOOR, CEIL, .06, .08, gusset=0)
    ins.join(P.box(.05, 2.28, .05, YELLOW, .006, (.62, 1.5, CEIL-.03)))
    ins.join(H.extinguisher().turned("z", 90).at(-X, .53, FLOOR+.10)).join(H.on_side(H.hose_coil(.17), 1).at(-X, .82, -.12))
    H.bulb(ship, "light_bunk", (.2, 1.5, CEIL), 1.7)
    cab(ship)


def cab(ship):
    ins, X = ship.inside, WALL_X
    ey, ez = 3.86, .12                                           # pilot's eye
    # lining ahead of the square room: the hull's own shape, 0.2 m in, with the window left out
    s0, s1 = S(4.3), 11.6
    ss = [s0, HULL.ss[2], GLASS[0], GLASS[1], s1]
    qs = sorted({*(round(q, 9) for q in HULL.corners()), round(GLASS[2], 9), round(GLASS[3], 9)})
    ins.join(HULL.skin(ss, qs, "harrow_grey", None, [GLASS], out=-.2).flipped())
    head = [HULL.point(s0, q, -.2) for q in HULL.corners()]
    head = [(x, y, z) for x, y, z in head if z > CEIL]
    ins.join(y_plate([(-X, 4.3, CEIL), (X, 4.3, CEIL), *head], "harrow_grey", 1))
    ins.join(Mesh().add([(-1.24, 4.3, FLOOR), (1.24, 4.3, FLOOR), (.85, 5.55, FLOOR), (-.85, 5.55, FLOOR)], [(0, 1, 2, 3)], "grate"))
    ins.join(y_plate([(-1.1, 5.5, -1.6), (1.1, 5.5, -1.6), (1.1, 5.5, -.6), (-1.1, 5.5, -.6)], H.WALL, -1))
    # seat on its box
    top = FLOOR+.38
    ins.join(P.box(.62, .66, .38, H.CAST, .015, (0, ey-.12, FLOOR+.19)))
    for s in (-1, 1):
        ins.join(H.on_side(H.louvre(.46, .22), s).at(s*.31, ey-.12, FLOOR+.18))
    ins.join(P.box(.64, .06, .06, YELLOW, .008, (0, ey-.46, top-.03)))
    ins.join(H.seat_joints(F.seat("darkmetal", "canvas", "leather")).at(0, ey-.1, top))
    ship.solid((0, ey-.1, FLOOR+.55), (.60, .66, 1.1), kind="furniture")
    ship.seat("seat_pilot", (0, ey-.1, top+.52), (0, ey, ez), "pilot")
    if not fine():
        return
    # dash: low enough to see the pad over it
    dz = -.36
    ins.join(P.box(1.9, .5, .05, H.OLIVE, .012).turned("x", -22).at(0, 5.0, dz-.03))
    ins.join(P.box(1.9, .05, .42, H.CAST, .01).turned("x", -18).at(0, 4.8, dz-.18))
    for s in (-1, 1):                                            # legs, and stays to the hull
        ins.join(P.box(.05, .10, dz-.02-FLOOR, YELLOW, .008, (s*.72, 4.90, (dz-.02+FLOOR)/2))).join(P.box(.10, .16, .012, H.CAST, .003, (s*.72, 4.90, FLOOR+.006)))
        ins.join(P.rod((s*.72, 4.92, FLOOR+.55), (s*.72, 5.30, FLOOR+.02), .018, YELLOW, 12))
        ins.join(P.box(.05, .34, .05, YELLOW, .006, (s*.72, 5.02, dz-.14)))
    for x, n, yaw in ((-.81, "load", 27), (-.41, "course", 14), (0, "main", 0), (.42, "systems", -14)):
        H.screen(ship, f"screen_{n}", (x, 4.66-abs(x)*.10, dz-.13), .34, .255, 30, yaw)
        ins.join(P.box(.16, .08, .17, H.CAST, 0, (0, 0, -.125)), chain(T(x, 4.66-abs(x)*.10, dz-.13), rot("z", yaw), rot("x", 60)))   # bracket, square behind its screen
    ins.join(H.gauges(2, .055).moved(chain(T(.78, 4.7, dz-.12), rot("x", 64))))     # the load screen has the left end
    ins.join(H.switches(4, 3, .055, 6).moved(chain(T(.78, 4.67, dz-.29), rot("x", 64))))
    for z in (-.12, -.29):                                       # brackets behind the dials and switches
        ins.join(P.box(.16, .17, .05, H.CAST, 0, (.78, 4.755, dz+z-.02)))
    for s in (-1, 1):
        # side consoles under the windows
        ins.join(P.box(.38, 1.3, .06, H.CAST, .012, (s*(X-.19), 3.95, -.86))).join(P.box(.32, 1.24, .64, H.CAST, .01, (s*(X-.16), 3.95, -1.21)))
        for y in (3.54, 3.95, 4.36):                             # screwed-down covers: vents, and a cable box between
            ins.join(H.on_side(P.box(.38, .52, .012, H.OLIVE, .003, (0, 0, .006)).join(H.screws(.34, .48, .012)).join(H.louvre(.28, .30).at(0, 0, .012) if y != 3.95 else H.junction(.22, .26).at(0, .04, .012)), -s).at(s*(X-.32), y, FLOOR+.33))
        ins.join(P.box(.03, 1.3, .05, YELLOW, .006, (s*(X-.385), 3.95, -.85)))
        ship.solid((s*(X-.19), 3.95, -1.2), (.38, 1.3, .74), kind="furniture")
        ins.join(H.switches(4, 9, .06, 8+s).at(s*(X-.17), 4.25, -.83))
        ins.join(P.tube([(s*(X-.03), 4.2, -.3), (s*(X-.10), 4.2, -.3), (s*(X-.10), 4.2, .5), (s*(X-.03), 4.2, .5)], .016, YELLOW, 14, .04))
        for z in (-.3, .5):
            ins.join(H.on_side(H.ring_end(.016), -s).at(s*X, 4.2, z))
    ins.join(H.mug(RED).turned("z", 120).at(-X+.30, 3.72, -.83)).join(H.pinned(.21, .27, "drudge", [("dust", 0, 0, 90)], hold="lying", curl=.003).turned("z", -90).at(-X+.18, 3.47, -.83))
    # throttle: one lever per main rocket; stick and pedals
    ins.join(P.box(.2, .34, .08, DARK, .012, (.42, 4.12, -.80)))
    ins.join(P.box(.06, .3, .75, "darkmetal", .008, (.42, 4.12, -1.2)))
    for i, x in enumerate((.38, .46)):
        l = ship.part(f"lever_main_{i+1}", (x, 4.12, -.78), where="inside")
        l.join(P.rod((0, 0, 0), (0, 0, .17), .009, STEEL, 12))
        l.join(P.cyl(.024, .055, RED, 20, bevel=.006).at(0, 0, .16))
        l.v = [tuple(p) for p in np.asarray(l.turned("x", 28).v)]
        ship.moves(l, f"lever_main_{i+1}", turn=-56, axis="x")
    ins.join(H.stick(.74, 8).at(0, 4.36, FLOOR))
    for s in (-1, 1):
        ins.join(H.pedal().at(s*.17, 4.95, FLOOR))
    # overhead panel, pipes, frame
    ins.join(H.switches(10, 4, .065, 2).turned("x", 180).at(0, 3.75, CEIL))
    H.pipes(ship, -X, .66, 2.75, 4.3, 1, [(0, .03, STEEL)], through=(2.82,))
    H.pipes(ship, X, .66, 2.75, 4.3, -1, [(0, .03, H.PIPEBLUE)], through=(2.82,))
    ins.join(H.on_side(H.gauges(1, .07), 1).at(-X, 2.99, .15))
    H.portal(ship, -X, X, 2.82, FLOOR, CEIL, .06, .08, gusset=0)
    ins.join(P.box(2*X, .08, .09, YELLOW, .008, (0, 4.27, CEIL-.01)))
    ins.join(H.extinguisher().turned("z", 90).at(-X, 3.02, FLOOR+.25))
    H.bulb(ship, "light_cab", (.75, 3.2, CEIL), 1.3, 5)
    H.bulb(ship, "light_dash", (-.75, 4.0, CEIL), .8, 4)
    ship.term("term_arm", (X-.42, 4.2, -.8), "arm", (-1, 0, 0))
    ship.term("term_ore_doors", (-X+.42, 4.2, -.8), "ore_doors", (1, 0, 0))


def build():
    ship = Ship("pick", "Harrow", LENGTH, GROUND, flies=("vtol",))
    H.set_round(.8)
    H.set_light()
    ship.atlas, reg, plate = paint()
    hull_shell(ship, reg)
    markings(ship)
    bucket(ship)
    runners(ship, plate)
    tail(ship)
    nose(ship)
    arm(ship)
    entry(ship, reg)
    rooms(ship)
    pts = [HULL.point(s, q) for s in HULL.ss for q in HULL.corners()[:-1]]
    ship.shape("hull", pts)
    for s, n, ya, yb in ((1, "right_rear", -4.6, .25), (1, "right_front", 1.45, 4.6), (-1, "left", -4.6, 4.6)):     # the way to the door is open
        ship.shape(f"runner_{n}", [(s*x, y, z) for x in (RX0, RX1) for y in (ya, yb) for z in (RZ0, RZ1)])
    ship.shape("engines", [(x, y, z) for x in (-1.28, 1.28) for y in (-6, -4.9) for z in (-.75, .45)])
    return ship
