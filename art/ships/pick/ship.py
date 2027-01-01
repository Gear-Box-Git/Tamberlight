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
from shipkit import Atlas, Ship, T, chain, detail, fine, prims as P, rot
from shipkit.mats import BLACK, DARK, RED, STEEL, pal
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
LIFT_X, LIFT_Y, LIFT_R = 1.98, (-2.16, 2.16), .36
FOOT_X, FOOT_Y = 2.31, (-3.6, 3.6)
RIM = 1.5                                                        # top of the bucket
SHOULDER_AT, BOOM, FORE, ARM_X = (0, 3.0, 1.56), 3.9, 4.5, .34   # arm
BOOM_UP, FORE_DOWN = -166.8, 80.8


@functools.cache
def paint():
    at = Atlas(2048, 2048, H.YEL, seed=12)
    at.px_per_m = 158
    reg = at.region(1900, 1700, a=(0, LENGTH), b=(0, 1))
    H.paint_hull(reg, HULL, RIBS, at=3.48, size=92, seed=12, heat_nose=11.4,
                 grey=[(7.42, 9.05, SIDE, 0, .62), (1.6, 3.4, SIDE, 0, .58), (5.35, 6.28, ROOF, 0, 1)])
    reg.line([(LENGTH, 0), (LENGTH, 1)], 6, "#2A2826", rough=.82)
    for port in (False, True):
        reg.text("PK 12", 8.25, side_q(.42, port), 58, "#1B1917", turn=port, tracking=6)
        reg.text("ORE SLED  8 T MAX", 8.25, side_q(.12, port), 20, "#1B1917", turn=port, tracking=2)
        a, b = sorted((HULL.face(SIDE, 0, port), HULL.face(SIDE, 1, port)))
        reg.rect(1.15, a, 1.5, b, "#57544F", rough=.6, metal=.3)
    q0, q1 = side_q(.5), side_q(.58)
    H.hazard(reg, DOOR[0]-.02, q0, DOOR[1]+.02, q1, .16)
    reg.text("PULL TO OPEN", 6.85, side_q(.2), 17, "#1B1917")
    sign = at.region(1900, 150, a=(0, 12), b=(0, 1))
    H.hazard(sign, 0, 0, 12, 1, .5)
    H.rust(sign, 0, 0, 12, 1, .16, seed=5, blob=.5)
    side = at.region(1900, 170, a=(-4.6, 4.6), b=(-.88, -.08))  # the runners' outer faces
    side.fill(H.YEL, rough=.55)
    side.panels(np.linspace(-4.6, 4.6, 8), [-.88, -.08], tone=.05, rivet=True)
    H.rust(side, -4.6, -.88, 4.6, -.08, .16, "#6B4420", 21, 1.0)
    H.rust(side, -4.6, -.88, 4.6, -.08, .05, "#472312", 22, .4, run=1)
    side.chips(-4.6, -.88, 4.6, -.08, 160, "#4A4642", 2)
    side.text("NO STEP", -3.72, -.2, 26, "#1B1917", tracking=3)
    side.text("LIFT ROCKET  KEEP CLEAR", 2.38, -.2, 15, "#1B1917", tracking=2)
    return at, reg, sign, side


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


def bucket(ship, sign):
    o = ship.outside
    y0, y1 = BUCKET[0]-ORIGIN, BUCKET[1]-ORIGIN
    x, m = 1.2, "harrow_grey"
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
                o.join(P.rod((s*(x-.07), y0+.2+(y1-y0-.4)*t, RIM-.1), (s*(w+.01), a+.05+(b-a-.1)*t, -1.66), .022, "darkmetal", 6))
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
        for _ in range(26 if fine() else 0):
            xx, yy = rng.uniform(-.7, .7), rng.uniform(-3.8, -2.0)
            r = rng.uniform(.08, .2)
            g = P.box(r*2, r*1.7, r*1.5, brown[int(rng.integers(3))], r*.55)
            g.v = [tuple(np.array(p)*rng.uniform(.82, 1.12)) for p in g.v]
            ore.join(g.turned("z", rng.uniform(0, 180)).turned("x", rng.uniform(-40, 40)).at(xx, yy, .92))
    ship.mark("ore_bucket", (0, -2.9, .9))
    # lids: heat panels and air brakes
    for s, n in ((1, "right"), (-1, "left")):
        hx = s*(x+.03)
        p = ship.part(f"panel_{n}", (hx, (y0+y1)/2, RIM+.05))
        w2, l2 = x+.02, y1-y0+.2
        p.join(P.box(w2, l2, .045, H.YPLATE, .008, (-s*w2/2, 0, .01)))
        p.join(P.box(w2-.12, l2-.16, .02, "bare", 0, (-s*w2/2, 0, -.018)))
        p.join(H.quad([(-s*w2/2+e*w2/2, d*(l2/2-.12)+f*.09, .034) for e, f, d in ((-1, -1, 1), (1, -1, 1), (1, 1, 1), (-1, 1, 1))],
                      "paint", sign, (0, 0, 4, 1)))
        for k in range(5 if detail() < 2 else 0):
            p.join(P.box(w2*.8, .07, .05, YELLOW, .012, (-s*w2*.52, -l2/2+.35+k*(l2-.9)/4, .05)))
        if fine():
            for k in (-1, 0, 1):
                p.join(P.cyl(.04, .3, "darkmetal", 10).turned("x", 90).at(0, k*1.1+.15, 0))
                p.join(P.box(.02, .7, .012, "darkmetal", 0, (-s*w2*.5, k*.9, -.03)))
        ship.moves(p, "panels", turn=78*s, axis="y")


def runners(ship, sign, plate):
    o = ship.outside
    kw = dict(r=LIFT_R, pad=.42, taper=.3, chine=.2)
    H.runner(ship, RX0, RX1, -4.6, .3, RZ0, RZ1, 1, [(LIFT_X, -2.16)], **kw)
    H.runner(ship, RX0, RX1, 1.4, 4.6, RZ0, RZ1, 1, [(LIFT_X, 2.16)], **kw)
    H.runner(ship, RX0, RX1, -4.6, 4.6, RZ0, RZ1, -1, [(LIFT_X, y) for y in LIFT_Y], **kw)
    # In this order the first and last leg are on one side, which the facing check needs to see a straight line.
    for x, y in ((1, 0), (-1, 0), (-1, 1), (1, 1)):
        H.leg(ship, f"gear_{'right' if x > 0 else 'left'}_{'front' if y else 'rear'}",
              x*FOOT_X, FOOT_Y[y], RZ0, GROUND, pad=.42, strut=.11)
    i = 0
    for x in (1, -1):
        for y in LIFT_Y:
            i += 1
            H.lift_engine(ship, i, x*LIFT_X, y, RZ0, LIFT_R)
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
            o.join(H.quad(p, "paint", plate, bx))
    for s, y, f in ((1, 4.6, 1), (1, -4.6, -1), (-1, 4.6, 1), (-1, -4.6, -1)):
        p = [(s*2.4-f*.7, y+f*.006, -.33), (s*2.4+f*.7, y+f*.006, -.33), (s*2.4+f*.7, y+f*.006, -.15), (s*2.4-f*.7, y+f*.006, -.15)]
        o.join(H.quad([p[1], p[0], p[3], p[2]], "paint", sign, (5, 0, 9, 1)))
    # climbing: port runner, then rungs up the hull side to the roof
    for x0, z0, z1, y in ((-RX1, -.98, 0, .2), (-1.5, .05, 1.0, .2)):
        if detail() < 2:
            for z in np.arange(z0, z1-.05, .28):
                o.join(P.tube([(x0+.01, y-.21, z), (x0-.13, y-.21, z), (x0-.13, y+.21, z), (x0+.01, y+.21, z)], .018, YELLOW, 6, .04))
    ship.ladder("ladder_runner", (-RX1-.6, .2, GROUND), (-RX1+.5, .2, RZ1), (-1, 0, 0))
    ship.ladder("ladder_roof", (-2.1, .2, RZ1), (-.8, .2, 1.2), (-1, 0, 0))
    # tanks strapped along the port walkway, propellant lines to the lift rockets
    if detail() < 2:
        for y in (-1.9, -.8):
            o.join(P.lathe([(0, -.48), (.14, -.45), (.2, -.36), (.2, .36), (.14, .45), (0, .48)], H.LAG, 18).turned("x", 90).at(-2.92, y, .24))
            for k in (-.25, .25):
                o.join(P.lathe([(.2, -.03), (.215, -.03), (.215, .03), (.2, .03)], YELLOW, 18).turned("x", 90).at(-2.92, y+k, .24))
                o.join(P.box(.4, .06, .1, "darkmetal", .008, (-2.92, y+k, .05)))
        o.join(H.pipe([(-1.6, -1.9, .1), (-1.6, 1.6, .1), (-1.6, 2.9, .1)], .035, H.PIPERED, 1.0))


def tail(ship):
    o = ship.outside
    for i, x in enumerate((-.68, .68)):
        H.main_engine(ship, i+1, x, -6.0, -.15, .6, 1.02)
        for z in (-.85, .55):
            o.join(H.beam((x*.5, -4.8, z), (x, -5.12, -.15+(.3 if z > 0 else -.3)), .08, mat=YELLOW))
    for x in (-1.28, 0, 1.28):
        o.join(P.box(.13, .2, 1.9, YELLOW, .015, (x*.96, -4.9, -.15)))
    for z in (.78, -1.22):
        o.join(P.box(2.4, .2, .13, YELLOW, .015, (0, -4.9, z)))
    for s in (-1, 1):
        for k, m in enumerate(("lightred", "light", "lightred")):
            o.join(P.nav_light(m, .05).turned("x", 90).at(s*(.45+.2*k), -4.99, .78))
        o.join(P.nav_light("lightred" if s < 0 else "lightgreen", .05).turned("y", 90*s).at(s*(RX1+.11), 4.0, -.2))
        ship.lamp(f"nav_{'right' if s > 0 else 'left'}", (s*3.5, 4.0, -.2), "#54F08A" if s > 0 else "#FF3A26", .4, 5, "nav")
    ship.lamp("tail", (0, -5.1, .78), "#FF3A26", .4, 5, "nav")
    H.small_thrusters(ship, HULL, [(11.0, HULL.face(SIDE, .22)), (11.0, HULL.face(SIDE, .22, True)), (1.33, HULL.face(SIDE, .86)),
                                   (1.33, HULL.face(SIDE, .86, True)), (1.33, .5), (9.7, HULL.face(BELLY, .1)), (2.0, HULL.face(BELLY, .1))], .045, .13)


def nose(ship):
    o = ship.outside
    y = 6.0
    for s in (-1, 1):                                            # headlamps and tow eyes, all behind the 12 m line
        m = HULL.on(11.72, HULL.face(ROOF, .45, s < 0))
        o.join(P.box(.26, .2, .1, DARK, .015), m)
        o.join(P.box(.02, .17, .07, "light", 0, (0, 0, 0)), m @ T(.135 if s > 0 else -.135, 0, .01))
        o.join(P.tube([(s*.4, y-.12, -1.36), (s*.4, y+.0, -1.44), (s*.4, y-.16, -1.52), (s*.4, y-.3, -1.44)], .035, YELLOW, 8, .05))
    ship.lamp("landing", (0, 5.95, -.7), "#FFF4E0", 3, 60, "landing", (0, .9, -.45))
    # work lamps, scanner dome, aerials on the cab roof
    o.join(H.light_bar(5, .3, .15, .08).at(0, 4.18, 1.2))
    for x in (-.76, 0, .76):
        ship.lamp(f"work_{x:+.0f}" if x else "work_0", (x, 4.32, 1.36), "#FFF4E0", 2, 40, "landing", (0, .95, -.3))
    o.join(P.lathe([(.17, 0), (.17, .08), (.15, .17), (.09, .25), (0, .28)], H.CREAM, 18).at(-.85, 3.4, 1.2))
    if detail() < 2:
        o.join(P.rod((-1.0, 2.4, 1.2), (-1.0, 2.4, 1.95), .012, DARK, 5))
        o.join(P.box(.3, .5, .12, "harrow_grey", .015, (.85, 1.1, 1.26)))
        for a in (-.12, .12):
            o.join(H.handwheel(.1).at(.85+a*0, 1.1+a, 1.32))
        for x in (-1.08, 1.08):
            o.join(P.tube([(x, -.6, 1.2), (x, -.6, 1.3), (x, 2.0, 1.3), (x, 2.0, 1.2)], .018, YELLOW, 6, .05))


def arm(ship):
    """Folds flat on the roof: boom aft, forearm forward beside it, cutting drum by the cab."""
    sx, sy, sz = SHOULDER_AT
    o = ship.outside
    o.join(P.cyl(.3, .12, "darkmetal", 20).at(0, sy, 1.2))
    for s in (-1, 1):
        o.join(P.slab([(-.24, 0), (.24, 0), (.13, .42), (-.13, .42)], -.03, .03, YELLOW)
               .moved(np.array([[0, 0, 1, s*.17], [1, 0, 0, sy], [0, 1, 0, 1.3], [0, 0, 0, 1.0]])))
    o.join(P.cyl(.07, .46, STEEL, 14).turned("y", 90).at(-.23, sy, sz))
    b = ship.part("arm_boom", SHOULDER_AT)
    b.join(P.cyl(.13, .26, "darkmetal", 16).turned("y", 90).at(-.13, 0, 0))
    b.join(H.beam((0, -.05, 0), (0, -BOOM+.1, 0), .2, .24, YELLOW, .42))
    b.join(P.cyl(.16, .62, "darkmetal", 16).turned("y", 90).at(-.13, -BOOM, 0))
    if detail() < 2:
        b.join(P.rod((-.15, -.35, .05), (-.15, -1.9, .05), .045, "darkmetal", 10))
        b.join(P.rod((-.15, -1.9, .05), (-.15, -3.2, .05), .028, STEEL, 10))
        for y in (-.35, -3.2):
            b.join(P.box(.12, .1, .12, "darkmetal", .01, (-.14, y, .05)))
        b.join(P.tube([(.03, -.1, .16), (.03, -1.8, .15), (.03, -BOOM+.1, .15)], .02, BLACK, 6))
        b.join(P.box(.22, .16, .06, H.PLATE, .008, (0, -2.0, .13)))
    ship.moves(b, "arm", turn=BOOM_UP, axis="x", start=.05, end=1)
    f = ship.part("arm_fore", (sx+ARM_X, sy-BOOM, sz), parent="arm_boom")
    f.join(H.beam((0, .1, 0), (0, FORE-1.6, 0), .17, .22, YELLOW, .42))
    f.join(H.beam((0, FORE-1.7, 0), (0, FORE-.1, 0), .12, .15, pal("#77756F", .45, .7)))
    for s in (-1, 1):
        f.join(P.box(.03, .42, .09, "darkmetal", .008, (s*.115, FORE-.17, 0)))
    f.join(P.box(.25, .05, .1, "darkmetal", .008, (0, FORE-.36, 0)))
    if detail() < 2:
        f.join(P.tube([(-.1, .2, .1), (-.1, 2.4, .13), (-.05, FORE-.4, .1)], .018, BLACK, 6))
        f.join(P.box(.14, .12, .09, DARK, .01, (0, 2.2, -.16)))
        f.join(P.box(.12, .02, .07, "light", 0, (0, 2.265, -.16)))
    ship.moves(f, "arm", turn=FORE_DOWN, axis="x", start=.05, end=1)
    d = ship.part("arm_drum", (sx+ARM_X, sy-BOOM+FORE, sz), parent="arm_fore")
    d.join(P.cyl(.19, .18, "darkmetal", 18).turned("y", 90).at(-.09, 0, 0))
    for i in range(3 if fine() else 0):
        for k in range(10):
            d.join(P.cyl(.028, .08, STEEL, 6, r2=.008).at(0, 0, .18).turned("x", 36*k+12*i).at((i-1)*.06, 0, 0))
    ship.mark("arm_tip", (sx+ARM_X, sy-BOOM+FORE, sz))
    ship.mark("arm_shoulder", SHOULDER_AT)


def entry(ship, reg):
    hz = HULL.point(DOOR[0], DOOR[2])
    hinge = (hz[0], (DOOR_Y[0]+DOOR_Y[1])/2, FLOOR)
    ln, drop = .45-FLOOR, FLOOR-GROUND
    a = math.degrees(math.asin(drop/ln))
    d = ship.part("door_entry", hinge)
    d.join(HULL.patch(*DOOR, "paint", reg.uv, inner="harrow_grey").at(*[-c for c in hinge]))
    if detail() < 2:
        for k in range(7):                                       # treads, on the side that ends up on top
            d.join(P.box(.05, .74, .045, "grate", .006, (-.085, 0, .22+.26*k)))
        for s in (-1, 1):
            d.join(P.box(.05, .035, ln-.12, YELLOW, .006, (-.085, s*.385, ln/2)))
        d.join(P.handle(.3, RED).turned("x", 90).turned("z", 90).at(.0, 0, 1.45))
    ship.moves(d, "door_entry", turn=90+a, axis="y")
    ship.door("door_entry", hinge, (DOOR_Y[1]-DOOR_Y[0], ln), ("bunk", "outside"), airtight=True, seconds=3)
    ship.solid((1.45, hinge[1], FLOOR+ln/2), (.1, .86, ln), door="door_entry")
    r = math.radians(a)
    ship.solid((hinge[0]+math.cos(r)*ln/2, hinge[1], FLOOR-math.sin(r)*ln/2), (ln, .84, .06), rot("y", a), "ramp", "door_entry", "open")
    ship.solid((1.42, hinge[1], FLOOR-.05), (.26, .86, .1), kind="floor")
    ship.inside.join(P.box(.22, .86, .02, "grate", 0, (1.4, hinge[1], FLOOR-.006)))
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
        H.pipes(ship, s*X, .3, -1.25, .25, -s, [(0, .05, H.PIPERED), (.15, .035, STEEL), (.29, .06, H.LAG)])
    ins.join(H.pipe([(-.55, -1.24, .6), (-.55, .24, .6)], .1, H.LAG, .5))
    ins.join(H.gauges(3).turned("z", 180).turned("x", -90).at(0, -1.245, .1))
    ins.join(H.switches(8, 5, seed=3).turned("z", 180).turned("x", -90).at(0, -1.245, -.3))
    ins.join(H.handwheel(.16).turned("x", -90).at(0, -1.25, -.8))
    ship.term("term_power", (0, -1.2, -.3), "power", (0, 1, 0))
    H.portal(ship, -X, X, .19, FLOOR, CEIL, .07, .08, gusset=.2)
    H.bulb(ship, "light_engine", (.2, -.5, CEIL), 1.5)
    # bunk room
    ins.join(H.bunk(1.95, .72).at(-X+.37, 1.62, FLOOR+.12))
    ship.solid((-X+.37, 1.62, FLOOR+.32), (.72, 1.95, .64), kind="furniture")
    for y in (1.0, 1.62, 2.24):
        ins.join(P.box(.66, .56, .36, H.OLIVE, .012, (-X+.35, y, FLOOR+.2)))
        ins.join(P.handle(.16, STEEL).turned("z", 90).turned("y", -90).at(-X+.69, y, FLOOR+.24))
    ins.join(P.box(.26, 1.9, .04, YELLOW, .008, (-X+.14, 1.55, -.12)))
    for y, c in ((.9, "#7A3B2A"), (1.15, "#35506A"), (1.4, "#5D6146"), (1.9, "#B9B3A4")):
        ins.join(P.box(.19, .16, .24, pal(c, .8), .012, (-X+.13, y, .02)))
    ins.join(H.locker(.56, .4, 1.85).turned("z", -90).at(X-.01, 2.33, FLOOR))
    ship.solid((X-.21, 2.33, FLOOR+.93), (.42, .56, 1.86), kind="furniture")
    ship.term("locker_suit", (X-.45, 2.33, -.7), "suit_locker", (-1, 0, 0))
    ins.join(P.box(.4, .62, .05, STEEL, .008, (X-.2, 1.71, -.68)))                    # galley shelf
    ins.join(P.box(.36, .58, .82, "harrow_grey", .01, (X-.19, 1.71, -1.12)))
    ins.join(P.box(.02, .24, .28, DARK, .004, (X-.375, 1.71, -1.0)))
    ship.solid((X-.2, 1.71, -1.1), (.4, .6, .88), kind="furniture")
    ins.join(P.cyl(.075, .16, RED, 14, r2=.05, bevel=.01).at(X-.25, 1.6, -.655))
    ins.join(P.cyl(.035, .08, H.CREAM, 12).at(X-.17, 1.8, -.655))
    ins.join(P.cyl(.035, .08, H.PIPEBLUE, 12).at(X-.28, 1.86, -.655))
    ins.join(H.gauges(2, .07).turned("z", 90).turned("y", -90).at(X-.005, 1.71, -.1))
    H.pipes(ship, X, .5, 1.4, 2.65, -1, [(0, .05, H.PIPEBLUE), (.12, .03, STEEL)])
    H.pipes(ship, -X, .3, .35, 2.65, 1, [(0, .04, H.LAG), (.14, .055, H.PIPERED), (.3, .035, STEEL)])
    ins.join(H.pipe([(-.6, .36, .6), (-.6, 2.64, .6)], .1, H.LAG, .5))
    for y in (.41, 2.59):
        H.portal(ship, -X, X, y, FLOOR, CEIL, .06, .08, gusset=.18)
    ins.join(P.box(.05, 2.28, .05, YELLOW, .006, (.62, 1.5, CEIL-.03)))
    ins.join(P.extinguisher().at(-X+.12, .56, FLOOR+.35))
    ins.join(H.hose_coil(.17).turned("z", 90).turned("y", 90).at(-X, .64, -.1))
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
    ins.join(P.box(.62, .66, .38, "harrow_grey", .015, (0, ey-.12, FLOOR+.19)))
    ins.join(P.box(.64, .06, .06, YELLOW, .008, (0, ey-.46, top-.03)))
    ins.join(P.seat("darkmetal", "canvas", "leather").at(0, ey-.1, top))
    ship.solid((0, ey-.1, FLOOR+.55), (.66, .7, 1.1), kind="furniture")
    ship.seat("seat_pilot", (0, ey-.1, top+.52), (0, ey, ez), "pilot")
    if not fine():
        return
    # dash: low enough to see the pad over it
    dz = -.36
    ins.join(P.box(1.9, .5, .05, H.OLIVE, .012).turned("x", -22).at(0, 5.0, dz-.03))
    ins.join(P.box(1.9, .05, .42, "harrow_grey", .01).turned("x", -18).at(0, 4.8, dz-.18))
    for x, n, yaw in ((-.42, "course", 14), (0, "load", 0), (.42, "systems", -14)):
        H.screen(ship, f"screen_{n}", (x, 4.66-abs(x)*.10, dz-.13), .34, .255, 30, yaw)
    for s in (-1, 1):
        ins.join(H.gauges(2, .055).moved(chain(T(s*.78, 4.7, dz-.12), rot("x", 64))))
        ins.join(H.switches(4, 3, .055, 5+s).moved(chain(T(s*.78, 4.67, dz-.29), rot("x", 64))))
        # side consoles under the windows
        ins.join(P.box(.42, 1.3, .06, "harrow_grey", .012, (s*(X-.21), 3.95, -.86)))
        ins.join(P.box(.36, 1.2, .62, H.WALL, .01, (s*(X-.2), 3.95, -1.2)))
        ins.join(P.box(.03, 1.3, .05, YELLOW, .006, (s*(X-.425), 3.95, -.85)))
        ship.solid((s*(X-.21), 3.95, -1.2), (.42, 1.3, .74), kind="furniture")
        ins.join(H.switches(4, 9, .06, 8+s).at(s*(X-.17), 4.25, -.83))
        ins.join(P.tube([(s*(X-.03), 4.2, -.3), (s*(X-.10), 4.2, -.3), (s*(X-.10), 4.2, .5), (s*(X-.03), 4.2, .5)], .016, YELLOW, 8, .04))
    ins.join(P.cyl(.05, .1, RED, 14, bevel=.008).at(-X+.3, 3.75, -.83))
    ins.join(P.box(.2, .28, .012, H.CREAM, .003, (-X+.2, 3.5, -.822)))
    # throttle: one lever per main rocket; stick and pedals
    ins.join(P.box(.2, .34, .08, DARK, .012, (.42, 4.12, -.80)))
    ins.join(P.box(.06, .3, .75, "darkmetal", .008, (.42, 4.12, -1.2)))
    for i, x in enumerate((.38, .46)):
        l = ship.part(f"lever_main_{i+1}", (x, 4.12, -.78), where="inside")
        l.join(P.rod((0, 0, 0), (0, 0, .17), .009, STEEL, 6))
        l.join(P.cyl(.024, .055, RED, 10, bevel=.006).at(0, 0, .16))
        l.v = [tuple(p) for p in np.asarray(l.turned("x", 28).v)]
        ship.moves(l, f"lever_main_{i+1}", turn=-56, axis="x")
    ins.join(P.rod((0, 4.38, FLOOR), (0, 4.24, -.86), .022, "darkmetal", 8))
    ins.join(P.cyl(.024, .15, BLACK, 10, bevel=.006).turned("x", 10).at(0, 4.24, -.87))
    for s in (-1, 1):
        ins.join(P.box(.12, .03, .2, "darkmetal", .006).turned("x", -35).at(s*.17, 4.95, FLOOR+.16))
    # overhead panel, pipes, frame
    ins.join(H.switches(10, 4, .065, 2).turned("x", 180).at(0, 3.75, CEIL))
    H.pipes(ship, -X, .66, 2.75, 4.3, 1, [(0, .03, STEEL)])
    H.pipes(ship, X, .66, 2.75, 4.3, -1, [(0, .03, H.PIPEBLUE)])
    ins.join(H.gauges(2, .07).moved(chain(T(-X+.005, 2.98, -.1), rot("z", 90), rot("x", 90))))
    H.portal(ship, -X, X, 2.82, FLOOR, CEIL, .06, .08, gusset=.18)
    ins.join(P.box(2*X, .08, .09, YELLOW, .008, (0, 4.27, CEIL-.01)))
    ins.join(P.extinguisher().turned("z", 90).at(-X+.13, 3.02, FLOOR+.05))
    H.bulb(ship, "light_cab", (.75, 3.2, CEIL), 1.3, 5)
    H.bulb(ship, "light_dash", (-.75, 4.0, CEIL), .8, 4)
    ship.term("term_arm", (X-.42, 4.2, -.8), "arm", (-1, 0, 0))
    ship.term("term_ore_doors", (-X+.42, 4.2, -.8), "ore_doors", (1, 0, 0))


def build():
    ship = Ship("pick", "Harrow", LENGTH, GROUND, flies=("vtol",))
    ship.atlas, reg, sign, plate = paint()
    hull_shell(ship, reg)
    bucket(ship, sign)
    runners(ship, sign, plate)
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
