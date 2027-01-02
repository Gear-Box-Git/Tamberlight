"""Dray & Sons Wren, 14 m runabout: the Tern's little sister. Two seats, two bunks, a kettle and room for two crates.

Sizes, lift engines and wheels match data/ships/wren.ron.
"""
import functools
import math
import numpy as np
from shipkit import Atlas, Hull, Mesh, Ship, T, chain, detail, fine, fittings as F, parts as K, prims as P, rooms, rot, set_round
from shipkit.mats import BLACK, COPPER, DARK, GREEN, GREY, RED, STEEL, WHITE, YELLOW, pal
from . import dray as D

LENGTH, ORIGIN, GROUND = 14.0, 6.3, -2.304
FLOOR, CEIL = -.98, 1.12
SKIN0 = .55                                                 # the hull starts here; the bells reach back to 0

WX, WS = (1.0, 1.7, 2.4, 3.1, 3.8, 4.4, 5.1), [s-ORIGIN for s in (.7, 1.75, 2.8, 3.9, 5, 6.1, 7.3)]     # panels of the wing

# s, half width, belly, roof, widest point, roof sharpness, belly sharpness
HULL = Hull([(SKIN0, 1.30, -1.02, 1.12, -.1, 2.6, 5), (2.0, 1.46, -1.28, 1.34, -.15, 2.6, 6), (4.0, 1.50, -1.30, 1.38, -.15, 2.7, 6.5),
             (8.3, 1.50, -1.30, 1.38, -.15, 2.7, 6.5), (8.65, 1.49, -1.30, .46, -.16, 2.7, 6.5), (9.5, 1.44, -1.29, .36, -.2, 2.6, 6),
             (10.5, 1.28, -1.24, .22, -.3, 2.4, 5), (11.6, 1.06, -1.13, .08, -.4, 2.2, 3.6), (13.0, .80, -.98, -.02, -.48, 2.1, 2.6), (14.0, .60, -.86, -.12, -.49, 2, 2.2)],
            ORIGIN, round_nose=1.25)
y = lambda s: s-ORIGIN
DOOR = (7.2, 8.15, HULL.q_at(7.7, FLOOR), HULL.q_at(7.7, 1.02))
DOORWIN = (7.499, 7.851, HULL.q_at(7.7, .274), HULL.q_at(7.7, .626))
SLOT = (7.25, 8.10, HULL.q_at(7.7, -1.215), HULL.q_at(7.7, -1.03))        # the stair slides out of here
BUNKS = 5.12
WINDOWS = [D.window_hole(HULL, s, .42, .44, .46) for s in (4.5, 5.25, 6.0)]+[D.window_hole(HULL, s, .42, .44, .46, True) for s in (6.62, 7.65)]
WINDOWS += [D.window_hole(HULL, s, .54, .44, .22, True) for s in (4.72, 5.52)]                 # low ones by the upper bunk's pillow
STEP = .30                                                  # the cockpit floor is one step up, so the pilot sees over the nose
SILL = [(1.16, y(8.3)), (1.20, y(9.6)), (.88, y(10.55)), (.32, y(10.85))]
ROOF = [(1.04, y(8.3)), (1.04, y(9.35)), (.76, y(9.98)), (.28, y(10.18))]
SKIRT = [(1.38, y(8.3)), (1.36, y(9.6)), (1.0, y(10.75)), (.36, y(11.1))]
Z_SILL, Z_ROOF, Z_SKIRT = .30, 1.50, -.06
STEP_AT, BELLY = 8.78, -.98
LIFT = [(x, y_, -1.17) for y_ in (2.52, -2.52) for x in (1.08, -1.08)]
CABHOLES = D.cab_holes(HULL, D.skirt_width(SILL, ROOF, SKIRT, Z_SILL, Z_ROOF, Z_SKIRT), 8.3, 10.85, .15)
ENDS = [SKIN0+.12, 1.75, 2.95, 4.12, 6.33, 7.08, 8.28, 9.2, 10.25, 11.35, 11.95, 13.1]          # where the hull's panels meet
ROWS = [HULL.q_at(6, z) for z in (-.60, .84)]+[.43, .5]
ROWS += [1-q for q in ROWS[:3]]

# wing sections: leading edge, trailing edge, thickness, up. A strake from behind the door, then a stub.
_w = lambda x, le, te, t, z: ((x, y(le), z), (x, y(te), z-.02), t, (0, 0, 1))
WING = [_w(1.36, 6.95, .95, .30, -1.02), _w(1.62, 5.9, .95, .30, -1.02), _w(2.35, 4.35, .95, .27, -1.0), _w(3.75, 2.95, .85, .20, -.95), _w(4.55, 2.3, .85, .15, -.92),
        _w(4.93, 1.75, .95, .10, -.90), _w(5.0, 1.45, 1.1, .06, -.90)]
FIN = [((1.08, y(2.9), .92), (1.08, y(.62), .92), .22, (1, 0, .2)), ((1.20, y(2.05), 1.5), (1.20, y(.42), 1.5), .19, (1, 0, .2)),
       ((1.32, y(1.38), 2.15), (1.32, y(.28), 2.15), .15, (1, 0, .2)), ((1.38, y(1.08), 2.45), (1.38, y(.27), 2.45), .11, (1, 0, .2)),
       ((1.41, y(.8), 2.60), (1.41, y(.36), 2.60), .05, (1, 0, .2))]


@functools.cache
def paint():
    at = Atlas(4096, 3072, D.IVORY, seed=14)
    at.px_per_m = 200
    hull = at.region(2700, 1700, a=(0, 14), b=(0, 1))
    D.paint_hull(hull, HULL, [0]+ENDS+[14], [0]+sorted(ROWS)+[1])
    for a, b, al in ((SKIN0, .9, .26), (.9, 1.6, .12)):       # soot by the rockets
        hull.rect(a, 0, b, 1, "#3B3732", alpha=al)
    hull.streaks(1, .14, 13, .86, 150, .5, "#6A6255", .13)
    ahead = lambda s0: lambda s, z: s-s0
    HULL.colour_area("tilegrey", ahead(13.1))
    HULL.colour_area("tile", lambda s, z: BELLY-z)
    HULL.colour_area("pal:#24221F:.8:0", lambda s, z: BELLY+.014-z)                       # sealant along the tiles
    HULL.colour_area(D.FOREST_CUT, ahead(11.35), lambda s, z: 11.95-s)
    D.stripe(HULL, [(SKIN0, -.02), (8.2, -.02), (9.0, -.10), (10.2, -.36), (11.35, -.44)], .15)

    wings = []
    for sx in (1, -1):
        wing = at.region(1300, 1000, a=(1.0, 5.1) if sx > 0 else (-5.1, -1.0), b=(y(.7), y(7.3)))
        wing.panels(sorted(sx*x for x in WX), WS, tone=.03, skip=0, wide_px=2.5, dark=.14)
        wing.streaks(wing.a[0]+.1, y(1), wing.a[1]-.1, y(6), 70, .4, along="b")
        wings.append(wing)
    fin = at.region(620, 420, a=(y(.1), y(3.1)), b=(.85, 2.65))
    fin_port = at.region(620, 420, a=(y(3.1), y(.1)), b=(.85, 2.65))
    for f in (fin, fin_port):
        f.panels(sorted((y(s) for s in (.1, .7, 1.3, 1.9, 2.5, 3.1)), reverse=f is fin_port), [.85, 1.3, 1.75, 2.2, 2.65], tone=.03, skip=0, wide_px=2.5, dark=.14)
        f.streaks(min(f.a), .9, max(f.a), 2.6, 25, .3)
    pod = at.region(900, 500, a=(0, 4), b=(0, 1))
    pod.panels([0, .7, 1.4, 2.1, 2.8, 3.4, 4], [0, .125, .25, .375, .5, .625, .75, .875, 1], skip=0, wide_px=2.5, dark=.14)
    pod.streaks(0, 0, 4, 1, 40, .5)
    return at, hull, wings, fin, fin_port, pod


def outside(ship):
    at, reg, wreg, freg, fpreg, preg = paint()
    out, d = ship.outside, detail()
    # wells in the belly for wheels and lift rockets, then every hole in the skin
    bays, doors = [], []
    if d < 2:
        nose = D.bay(ship, HULL, 9.40, 10.82, -.17, .17, -.74)
        doors += [("gear_nose_door_1", nose[1], nose[1][2], 95), ("gear_nose_door_2", nose[0], nose[0][3], -95)]
        bays += nose
        for sd, name in ((1, "right"), (-1, "left")):
            x0, x1 = sorted((sd*1.05, sd*1.42))                    # high over the folded wheel, then falling with the leg
            h = D.bay(ship, HULL, 1.90, 2.50, x0, x1, -.63, skip=(0,))+D.bay(ship, HULL, 2.50, 3.42, x0, x1, lambda b: float(np.interp(b, (y(2.5), y(3.42)), (-.72, -.985))), skip=(2,))
            out.add([(x0, y(2.50), -.72), (x1, y(2.50), -.72), (x1, y(2.50), -.63), (x0, y(2.50), -.63)], [(0, 1, 2, 3)], "darkmetal")
            bays += h
            inner = h[0][2] if sd > 0 else h[0][3]                  # hinged on the side away from the wing
            doors.append((f"gear_{name}_door_1", (1.90, 3.42, *h[0][2:]), inner, 96*sd))
        for i, (x, yy, z) in enumerate(LIFT):
            h = D.bay(ship, HULL, yy+ORIGIN-.29, yy+ORIGIN+.29, *sorted((math.copysign(.80, x), math.copysign(1.36, x))), -1.0)
            bays += h
            doors.append((f"cover_lift_{i+1}", h[0], h[0][2] if x > 0 else h[0][3], 96*math.copysign(1, x)))
    for name, h, hinge, turn in doors:
        g = "lift" if name.startswith("cover") else "gear"
        D.bay_door(ship, HULL, h, name, g, hinge, turn, **({} if g == "lift" else dict(end=.35)))
    holes = [DOOR, SLOT]+CABHOLES+WINDOWS+bays
    edges = [e for h in holes for e in h[:2]]+[8.3, 8.4, 8.5, 8.65, 13.1]+([13.4, 13.6, 13.75, 13.86, 13.94, 13.985] if d == 0 else [13.7])
    sl = HULL.lines((.24, .7, 1.6)[d], edges)
    ql = HULL.qlines((112, 24, 14)[d], [e for h in holes if d < 2 or h in CABHOLES or h is DOOR for e in h[2:]])
    if d == 2:                  # the skirt of the cab meets the skin, which sags ragged there between few lines
        ql = sorted(set(ql) | {HULL.q_at(9.6, z, port) for z in np.linspace(-.1, .36, 8) for port in (False, True)})
    out.join(HULL.skin(sl, ql, "paint", reg.uv, holes if d < 2 else [DOOR]+CABHOLES))
    out.join(HULL.jamb(*DOOR, .154, GREEN, step=.06))
    if d > 0:                   # far off there is no room behind the glass: a dark floor, or one looks through the ship
        for a, b, q0, q1 in CABHOLES:
            out.join(HULL.skin([v for v in sl if a <= v <= b], [v for v in ql if q0 <= v <= q1], DARK, None))
    if d < 2:
        a, b, c, e = SLOT                                            # its slot runs in level, under the floor
        ends = [HULL.point(*p) for p in ((a, c), (b, c), (b, e), (a, e))]
        ring = ends+[(-.62, p[1], p[2]) for p in ends]
        out.add(ring, [(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7), (4, 5, 6, 7)], "darkmetal")
    D.windows(ship, HULL, WINDOWS, depth=.154, far=.03)      # far panes stand clear of the skin over them
    D.cab(ship, SILL, ROOF, SKIRT, Z_SILL, Z_ROOF, Z_SKIRT, bar=.026, over=.13, thick=.07, back_z=CEIL)
    markings(ship, holes)
    tail(ship, preg)
    wings(ship, wreg)
    fins(ship, freg, fpreg)
    for x, yy, z in LIFT:
        if d < 2:
            out.join(P.lathe([(.21*(.34+.66*t**.62), .105*(1-t)) for t in np.linspace(1, 0, 7)], "darkmetal", 32).at(x, yy, z))
            out.join(P.lathe([(.21*.965*(.34+.66*t**.62), .105*(1-t)+.002) for t in np.linspace(1, 0, 7)], "throat", 32).flipped().at(x, yy, z))
            out.join(P.lathe([(.208, .012), (.219, .014), (.219, .026), (.205, .028)], STEEL, 32).at(x, yy, z)).join(P.cyl(.10, .06, "darkmetal", 20).at(x, yy, z+.10))
        if fine():
            for k in range(4):
                a = math.radians(45+90*k)
                out.join(P.rod((x+.10*math.cos(a), yy+.10*math.sin(a), z+.13), (x+.25*math.cos(a), yy+.25*math.sin(a), z+.13), .012, GREY, 8))
    for i, (x, yy, z) in enumerate(LIFT):
        ship.engine(f"engine_lift_{i+1}", (x, yy, z), (0, 0, -1), .21, "lift", .25, "lift")

    # thruster blocks: nose above and below the band, and beside the bells
    for port in (False, True):
        n = "port" if port else "star"
        for k, z in enumerate((-.12, -.78)):
            D.thruster(ship, HULL, f"engine_small_nose_{n}_{k+1}", 11.1, HULL.q_at(11.1, z, port), .12, .042)
        D.thruster(ship, HULL, f"engine_small_tail_{n}", 1.0, HULL.q_at(1.0, .55, port), .12, .042)
        if fine():                                               # hinges at the collar, where the nose swings off for service
            for z in (-.26, -.62):
                q = HULL.q_at(11.95, z, port)
                k, half = (-1 if port else 1), D.on_hull(HULL, 11.95, q)
                skin = lambda x, q=q, k=k: D.on_hull(HULL, 11.95+k*x, q)
                out.join(K.hinge(skin, half, .10, .17)).join(K.hinge(skin, half, .10, -.17))
            for s, z in ((10.55, -.62), (8.45, .10) if not port else (7.0, .10)):
                out.join(P.handle(.32, YELLOW), D.on_hull(HULL, s, HULL.q_at(s, z, port)))
            m = K.probe(.30)
            out.join(m.moved(np.diag([1.0, -1, 1, 1])) if port else m, D.on_hull(HULL, 12.5, HULL.q_at(12.5, -.62, port)))
    ship.engine("engine_small_nose_top", (0, y(11.7), .2), (0, 0, 1), .04, "small")
    ship.engine("engine_small_nose_under", (0, y(11.7), -1.12), (0, 0, -1), .04, "small")
    ship.engine("engine_small_brake", (0, y(13.95), -.49), (0, 1, 0), .04, "small")
    if d < 2:
        for s, q in ((11.7, .5), (11.7, 0.0)):
            out.join(K.thrusters(2, 1, .10, .036), D.on_hull(HULL, s, q))
        lamp = P.lathe([(.10, -.02), (.10, .018), (.085, .024), (.080, .010)], STEEL, 28).join(P.cyl(.082, .004, "light", 24).at(z=.008))
        out.join(lamp, D.on_hull(HULL, 11.05, 0.0))
    ship.lamp("landing_nose", (0, y(11.05), -1.25), "#FFF4E0", 3, 60, "landing", (0, .8, -.6))

    # roof: green dome, beacon, handrails, wipers, aerials
    if d < 2:
        out.join(P.lathe([(.38, 0), (.375, .04), (.35, .09), (.30, .14), (.22, .185), (.12, .212), (0, .22)], pal(D.FOREST, .3), 40).at(0, y(7.55), 1.38))
        out.join(P.lathe([(.44, -.03), (.44, .012), (.435, .018), (.38, .024)], STEEL, 40).at(0, y(7.55), 1.38))
        out.join(P.box(.5, .34, .05, GREY, .012, (.25, y(9.2), Z_ROOF+.095)))
        out.join(P.nav_light("lightamber", .06).at(-.35, y(9.1), Z_ROOF+.07))
    if fine():
        for k in range(8):
            a = k*math.pi/4
            out.join(P.cyl(.010, .006, DARK, 6).at(.41*math.cos(a), y(7.55)+.41*math.sin(a), 1.398))
        for x in (.05, .45):
            for yy in (9.08, 9.32):
                out.join(P.cyl(.009, .005, DARK, 6).at(x, y(yy), Z_ROOF+.12))
        for q in (.445, .555):
            for s in (3.4, 5.6):
                out.join(P.handle(.8, YELLOW, .014, .06), D.on_hull(HULL, s, q))
        top = HULL.point(3.5, .5)[2]
        out.join(P.lathe([(.05, -.01), (.05, .01), (.02, .03), (.012, .06)], DARK, 16).at(-.2, y(3.6), top)).join(P.rod((-.2, y(3.6), top), (-.2, y(3.42), top+.58), .006, DARK, 8))
        out.join(P.slab([(0, 0), (.26, 0), (.13, .24), (.05, .24)], -.010, .010, WHITE).moved(chain(T(.0, y(4.5), top), np.array([[0, 0, 1, 0], [1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 0, 1.0]]))))
        for i in (2, 3):                                         # wipers: a spindle on the sill, an arm just off the glass
            a, b = np.array([*SILL[i], Z_SILL]), np.array([*ROOF[i], Z_ROOF])
            c, e = (np.array([-.32, SILL[3][1], Z_SILL]), np.array([-.28, ROOF[3][1], Z_ROOF])) if i == 3 else (np.array([*SILL[3], Z_SILL]), np.array([*ROOF[3], Z_ROOF]))
            g = lambda u, v: a+(b-a)*v+((c+(e-c)*v)-(a+(b-a)*v))*u
            n = np.cross(g(1, 0)-g(0, 0), g(0, 1)-g(0, 0))
            n *= (1 if n[1] > 0 else -1)/np.linalg.norm(n)
            p, q = g(.5, .05)+n*.045, g(.24, .62)+n*.030
            out.join(P.rod(g(.5, .05)-n*.03, p+n*.012, .014, DARK, 12)).join(P.rod(p, q, .006, BLACK, 8))
            u, v = g(.24, .36)+n*.012, g(.24, .86)+n*.012
            out.join(P.rod(u, v, .007, BLACK, 8)).join(P.rod(q, (u+v)/2, .005, BLACK, 8))
    ship.lamp("beacon", (-.35, y(9.1), Z_ROOF+.2), "#FFA23A", .5, 6, "nav")

    # wheels where the flight model puts them, all folding aft into their wells
    for name, x, yy, n in (("gear_nose", 0, 4.34, 2), ("gear_right", 1.24, -3.08, 1), ("gear_left", -1.24, -3.08, 1)):
        top = -1.12 if n == 2 else -1.075
        leg = ship.part(name, (x, yy, top))
        leg.join(P.gear_leg(top-GROUND, n, .22 if n == 1 else .19, .17 if n == 1 else .11, .045).turned("z", 180))   # links on the side that folds up
        ship.moves(leg, "gear", turn=97 if n == 2 else 101, axis="x", start=.35, rest=1)
        ship.foot(name, (math.copysign(1.26, x) if x else 0, yy, GROUND))


def markings(ship, holes):
    """Lettering, panel gaps, hatches and the door's outline, as thin shapes on the skin."""
    if detail() == 2:
        return
    paper = pal(D.IVORY, .5)
    D.say(ship, HULL, "DRAY & SONS", 5.35, -.02, .17, paper)
    D.say(ship, HULL, "WREN", 9.55, -.70, .28, D.INK)
    for port in (False, True):
        D.say(ship, HULL, "42", 6.45 if not port else 6.6, -.52, .36, D.INK, port)
    D.say(ship, HULL, "42", 11.65, -.44, .19, paper)
    if not fine():
        return
    D.panel_gaps(ship, HULL, ENDS, ROWS, holes, low=BELLY+.03)
    for port in (False, True):
        D.hatch(ship, HULL, 1.32 if port else 1.36, .02+.36, .5, .30, port, "OXYGEN")
        D.hatch(ship, HULL, 3.45, .45, .66, .42, port, "POWER")
        D.hatch(ship, HULL, 5.05, -.62, .62, .38, port, "FUEL")
        D.hatch(ship, HULL, 10.45, -.82, .34, .14, port, "", latch=False)
    s0, s1, q0, q1 = DOOR
    e, w, per = .045, .014, HULL.perimeter(7.7)
    for a, b, c, f in ((s0-e-w, s1+e+w, q1+e/per, q1+(e+w)/per), (s0-e-w, s0-e, q0, q1+e/per), (s1+e, s1+e+w, q0, q1+e/per)):
        D.lay(ship, HULL, a, b, c, f, D.GOLD, .003)
    for s, w_, q, h in ((5.0, 1.5, .5-.085, .040), (2.6, .8, .5+.10, .030)):          # newer plates riveted over the roof
        D.lay(ship, HULL, s-w_/2, s+w_/2, q-h/2, q+h/2, pal(D.OLIVE, .55), .004)
        for x in np.arange(s-w_/2+.05, s+w_/2, .12):
            for v in (q-h/2+.03/per, q+h/2-.03/per):
                ship.outside.join(P.cyl(.007, .0025, STEEL, 6), D.on_hull(HULL, float(x), v, .004))


def tail(ship, preg):
    """Dark plate in a rolled surround, two rockets on their thrust frame, a belly flap, tank pods with stacked lights."""
    out, d = ship.outside, detail()
    ring = [HULL.point(SKIN0, q) for q in np.linspace(0, 1, (73, 25, 25)[d])[:-1]]
    out.join(P.slab([(p[0]*(.99, 1, 1)[d], p[2]*(.99, 1, 1)[d]) for p in ring], 0, .02, "darkmetal").moved(chain(T(0, y(SKIN0)+.06, 0), rot("x", 90))))
    if d < 2:
        out.join(P.tube([(p[0]*.985, p[1]-.02, p[2]*.985) for p in ring+ring[:1]], .06, "darkmetal", 12))
    D.bells(ship, [(-.56, .02), (.56, .02)], y(0), .47, .62)
    if fine():
        yb = y(SKIN0)+.038
        for x in (-.56, .56):
            out.join(P.lathe([(.30, 0), (.30, .03), (.24, .05), (.24, .02)], GREY, 40).moved(chain(T(x, yb, .02), rot("x", 90))))
            for k in range(10):
                a = k*math.pi/5
                out.join(K.bolt(.012, .010).turned("x", 90).at(x+.275*math.cos(a), yb-.034, .02+.275*math.sin(a)))
            for a in (60, 120, 240, 300):                          # struts from the frame to the bell's neck
                c, n = math.cos(math.radians(a)), math.sin(math.radians(a))
                out.join(P.rod((x+.43*c, yb, .02+.43*n), (x+.322*c, yb-.20, .02+.322*n), .014, STEEL, 10))
                out.join(P.box(.06, .02, .06, GREY, .005, (x+.43*c, yb-.006, .02+.43*n)))
        for x, z, x1, z1, r, c in ((-.22, .86, -.385, .28, .026, COPPER), (.22, .86, .385, .28, .026, COPPER), (-.10, .86, -.275, .15, .018, STEEL), (.10, .86, .275, .15, .018, STEEL)):
            out.join(D.pipe([(x, yb, z), (x, yb-.12, z), (x1, yb-.12, z1+.1), (x1, yb-.10, z1)], r, c, .08, (True, False)))
        for x in (-.75, 0, .75):                                   # access covers low on the plate
            out.join(P.box(.30, .014, .20, GREY, .004, (x, yb-.004, -.72)))
            for a in (-.125, .125):
                for b in (-.075, .075):
                    out.join(K.bolt(.008, .006).turned("x", 90).at(x+a, yb-.011, -.72+b))
    flap = ship.part("flap_body", (0, y(SKIN0), -1.02))
    flap.join(P.box(1.9, .62, .07, "tile", .02, (0, -.31, 0)))
    if fine():
        for x in (-.7, 0, .7):
            flap.join(P.cyl(.035, .16, GREY, 16, bevel=.004).turned("y", 90).at(x-.08, 0, .03)).join(P.box(.10, .40, .02, GREY, .005, (x, -.2, .043)))
    ship.moves(flap, "flap_body", turn=28, axis="x")

    pr = [(.24, -.02), (.33, -.015), (.36, .0), (.38, .05), (.38, 2.5), (.374, 2.7), (.355, 2.9), (.32, 3.1), (.265, 3.3), (.19, 3.48), (.10, 3.61), (.04, 3.655), (0, 3.665)]
    n = (56, 24, 10)[d]
    for side in (1, -1):
        m = chain(T(side*1.50, y(.55), -.42), rot("x", -90))
        mats = ["paint" if not (2.5 < (a[1]+b[1])/2 < 2.7) else D.FOREST_CUT for a, b in zip(pr, pr[1:])]
        pod = P.lathe(pr, mats, n, cap0=True, uv=lambda i, t: preg.uv(max(0, pr[i][1]), t)).moved(m)
        out.join(D.clip_in(pod, HULL, side))
        for k, c in enumerate(("lightred", "light", "lightred")):
            at = chain(T(side*1.50, y(.55)+.02, -.24-.18*k), rot("x", 90))
            if d < 2:
                out.join(P.lathe([(.072, 0), (.072, .012), (.064, .016), (.060, .008)], STEEL, 24).moved(at))
            out.join(P.lathe([(.060, 0), (.056, .014), (.034, .024), (0, .027)], c, 20).moved(at))
        if fine():
            for s in (1.0, 2.2):                                   # straps run into brackets on the hull
                out.join(D.clip_in(P.lathe([(.381, 0), (.390, .004), (.390, .056), (.381, .06)], STEEL, 56).moved(chain(m, T(z=s))), HULL, side))
                for z in (-.18, -.66):
                    w = HULL.half_width(s+.58, z)
                    out.join(P.box(.10, .09, .07, GREY, .010, (side*(w+.02), y(s+.58), z)))
        ship.lamp(f"nav_tail_{'port' if side < 0 else 'star'}", (side*1.5, y(.5), -.42), "#FF3A26", .4, 4, "nav")


def wings(ship, wreg):
    """Fixed body, two flaps, folding tips, heat panels in the top."""
    out, d, M = ship.outside, detail(), np.diag([-1.0, 1, 1, 1])
    W, whole = (D.smooth(WING, n) for n in ((18, 5, 1)[d], 18))
    hinge, fold = .80, 3.75
    top = D.foil_top(W)
    green = lambda m: K.cut(m, D.FOREST_CUT, ((1, 0, 0), 4.45))
    for side, name in ((1, "right"), (-1, "left")):
        put = (lambda m: green(m)) if side > 0 else (lambda m: green(m).moved(M))
        uv = lambda p, side=side: wreg[side < 0].uv(side*p[0], p[1])
        x0 = WING[0][0][0]
        out.join(put(D.foil(D.part_span(W, x0, fold), uv, 0, hinge)))
        out.join(put(D.foil(D.part_span(W, x0, 1.88), uv, hinge, 1)))
        sec = D.part_span(W, 1.90, fold-.02)
        f0, f1 = D.part_span(whole, 1.90, 1.92)[0], D.part_span(whole, 1.90, fold-.02)[-1]     # hinges stand in one place at every distance
        a, b = (np.asarray(s[0])+(np.asarray(s[1])-np.asarray(s[0]))*hinge for s in (f0, f1))
        piv, ax = (a+b)/2*(side, 1, 1), (b-a)*(side, 1, 1)*side
        flap = ship.part(f"flap_{name}", piv)
        flap.join(put(D.foil(sec, uv, hinge+.012, 1)).at(*-piv))
        ship.moves(flap, f"flap_{name}", turn=-26, axis=ax)            # positive lifts the trailing edge
        p = np.array([side*fold, y(1.8), -.845])                       # hinged along the top, so the tip clears the wing as it folds
        t = ship.part(f"wingtip_{name}", p)
        t.join(put(D.foil(D.part_span(W, fold+.008, 5.0), uv)).at(*-p))
        t.join(P.nav_light("lightgreen" if side > 0 else "lightred", .045).turned("y", 90*side).at(*(np.array([side*4.965, y(1.35), -.90])-p)))
        ship.moves(t, "wingtips", turn=-82*side, axis="y")
        ship.lamp(f"nav_{name}", (side*5.05, y(1.35), -.9), "#54F08A" if side > 0 else "#FF3A26", .5, 5, "nav")
        if d < 2:
            t.join(D.on_foil(K.letters("42", .30, D.INK), top, 4.12, y(1.95), side=side).at(*-p))
        # the hinge: its line lies on the highest of the joint, and a web each side brings the falling skin up to it
        if d < 2:
            z = float(p[2])
            ys = [float(WING[3][0][1]+(WING[3][1][1]-WING[3][0][1])*c) for c in (.04, .1, .18, .28, .4, .52, .64, .76, .86, .96)]
            for part, x0, x1, at in ((out, fold-.014, fold-.002, (0, 0, 0)), (t, fold+.008, fold+.022, p)):
                low = [min(float(top(x, v, -.004)[2]), z-.002) for x in ((x0+x1)/2,) for v in ys]
                web = Mesh()
                for (a, za), (b, zb) in zip(zip(ys, low), zip(ys[1:], low[1:])):
                    v = [(side*x, yy, zz) for x in (x0, x1) for yy, zz in ((a, za), (b, zb), (b, z), (a, z))]
                    f = [(0, 1, 2, 3), (7, 6, 5, 4), (3, 2, 6, 7), (0, 4, 5, 1), (0, 3, 7, 4), (1, 5, 6, 2)]
                    web.add(v, [q if side < 0 else q[::-1] for q in f], GREY)
                part.join(web.at(*-np.asarray(at, float)))
            n = 9
            for k, (a, b) in enumerate(zip(np.linspace(ys[0], ys[-1], n+1), np.linspace(ys[0], ys[-1], n+1)[1:])):
                part, at = ((out, np.zeros(3)), (t, p))[k % 2]
                part.join(P.rod((p[0]-at[0], float(a)-.006-at[1], z-at[2]), (p[0]-at[0], float(b)+.006-at[1], z-at[2]), .026, STEEL, 10))
        for k, (x0, x1, s0, s1) in enumerate(((2.3, 2.95, 2.1, 3.3), (3.02, 3.62, 2.1, 2.95))):
            if d == 2:
                continue
            out.join(D.foil_plate(top, x0+.03, x1-.03, y(s0+.03), y(s1-.03), .004, pal("#6A2A1C", .5), side))
            pv = D.foil_top(whole)(x0, y((s0+s1)/2), .012)*(side, 1, 1)
            pn = ship.part(f"panel_{name}_{k+1}", pv)
            g = D.foil_plate(top, x0, x1, y(s0), y(s1), .018, WHITE, side, .010)
            low = D.foil_plate(top, x0, x1, y(s0), y(s1), .008, GREY, side, 0).flipped()
            pn.join(g.join(low).at(*-pv))
            if fine():
                for e in (-.3, .3):
                    c = top(x0, y((s0+s1)/2)+e*(s1-s0), .020)*(side, 1, 1)-pv
                    pn.join(P.cyl(.011, .12, STEEL, 12).turned("x", 90).at(c[0], c[1]+.06, c[2])).join(P.box(.07, .10, .008, GREY, .002, (c[0]+side*.035, c[1], c[2]+.001)))
            ship.moves(pn, "panels", turn=-74*side, axis="y")
        if not fine():
            continue
        out.join(D.foil_plate(top, 1.72, 2.16, y(2.35), y(4.45), .004, pal("#57544E", .95), side, .003, 8))                     # grip where feet may go
        for a, b, c, e in ((1.70, 1.715, 2.33, 4.47), (2.165, 2.18, 2.33, 4.47), (1.70, 2.18, 4.455, 4.47), (1.70, 2.18, 2.33, 2.345)):
            out.join(D.foil_plate(top, a, b, y(c), y(e), .0045, D.GOLD, side, .003, 8))
        out.join(D.on_foil(K.letters("WALK HERE", .055, pal("#5A2A20", .5)), top, 1.94, y(2.24), side=side))
        gap = pal("#2A2723", .8)                                       # panel gaps on the upper side
        for x, a, b in ((2.24, 2.0, 4.3), (2.98, 1.95, 3.45), (4.36, 1.2, 2.3)):
            m = D.foil_plate(top, x-.0025, x+.0025, y(a), y(b), .0025, gap, side, .002, 5)
            (t if x > fold else out).join(m.at(*-p) if x > fold else m)
        for u in (1.60, 2.30, 2.96, 3.60, 4.45):
            c = top(u, y(1.95), .001)
            m = P.cyl(.012, .003, STEEL, 8).at(*c)
            (t if u > fold else out).join((m if side > 0 else m.moved(M)).at(*(-p if u > fold else (0, 0, 0))))


def fins(ship, freg, fpreg):
    out, d, M = ship.outside, detail(), np.diag([-1.0, 1, 1, 1])
    N = D.smooth(FIN, (22, 6, 1)[d])
    lo, hi, cut = FIN[1][0][2], FIN[3][0][2], .70
    band = lambda m: K.cut(m, D.FOREST_CUT, ((0, 0, 1), 1.98), ((0, 0, -1), -2.26))
    for side, name, fr, bk in ((1, "right", freg, fpreg), (-1, "left", fpreg, freg)):
        fuv, buv = (lambda p, r=r: r.uv(p[1], p[2]) for r in (fr, bk))
        put = (lambda m: band(m)) if side > 0 else (lambda m: band(m).moved(M))
        clip = lambda m, e=side: D.clip_in(m, HULL, e) if d < 2 else m      # the coarsest hull lies lower: the root runs on down into it
        out.join(clip(put(D.foil(N, fuv, 0, cut, edge=.13, under="paint", uv_under=buv))))
        for a, b in ((FIN[0][0][2], lo-.012), (hi+.012, FIN[-1][0][2])):
            out.join(clip(put(D.foil(D.part_span(N, a, b, 2), fuv, cut, 1, under="paint", uv_under=buv))))
        sec = D.part_span(N, lo, hi, 2)
        a, b = (np.asarray(s[0])+(np.asarray(s[1])-np.asarray(s[0]))*cut for s in (sec[0], sec[-1]))
        piv = (a+b)/2*(side, 1, 1)
        r = ship.part(f"rudder_{name}", piv)
        r.join(put(D.foil(sec, fuv, cut+.015, 1, under="paint", uv_under=buv)).at(*-piv))
        ship.moves(r, f"rudder_{name}", turn=24, axis=(b-a)*(side, 1, 1))
        if d < 2:
            for under in (False, True):
                k = (-1 if under else 1)*side
                out.join(D.on_foil(K.letters("42", .21, D.INK), D.foil_top(N, 2, under), 1.70, y(1.27), along=k, side=side, swap=True))
        if fine():
            out.join(P.nav_light("lightred", .03).turned("x", 90).at(side*1.40, y(.37), 2.50))


def door(ship):
    reg = paint()[1]
    out, sill = ship.outside, HULL.point(7.675, DOOR[2])
    leaf, back = ship.part("door_entry", sill), tuple(-np.array(sill))
    s0, s1, q0, q1 = DOOR
    g, per, thick = .006, HULL.perimeter(7.7), .055
    a, b, c, e = s0+g, s1-g, q0+g/per, q1-g/per
    k = (1, 3, 6)[detail()]
    ss, qs = HULL.lines(.12*k, DOORWIN[:2], a, b), HULL.lines(.06*k/per, DOORWIN[2:], c, e)
    m = HULL.skin(ss, qs, "paint", reg.uv, [DOORWIN]).join(HULL.skin(ss, qs, D.CABINET, None, [DOORWIN], out=-thick).flipped())
    ring = [(s, c) for s in ss]+[(b, q) for q in qs[1:]]+[(s, e) for s in ss[-2::-1]]+[(a, q) for q in qs[-2:0:-1]]
    m.join(D.loops([[HULL.point(*p, -thick) for p in ring], [HULL.point(*p) for p in ring]], GREEN, smooth=False))
    m.join(HULL.skin(HULL.lines(9, (), *DOORWIN[:2]), HULL.lines(.06*k/per, (), *DOORWIN[2:]), "glass", None, out=-.03))
    if detail() < 2:
        s, q, w = 7.675, (DOORWIN[2]+DOORWIN[3])/2, .35
        rows = [(.032, -.004), (.032, .003), (.027, .007), (.004, .007), (0, .003), (0, -thick-.003), (.004, -thick-.007), (.028, -thick-.007), (.032, -thick-.003), (.032, -thick+.01)]
        m.join(D.framed(HULL, s, q, w, w, .07, rows, GREY))
    if fine():
        q = HULL.q_at(7.7, -.38)
        m.join(F.handle(.30, RED, .012, .05), chain(D.on_hull(HULL, 7.98, q), rot("z", 90)))
        m.join(F.handle(.30, RED, .012, .045), chain(D.on_hull(HULL, 7.98, q, -thick), rot("y", 180), rot("z", 90)))
        for z0, z1 in ((-.90, -.45), (-.25, .10)):                 # pressed fields inside
            D.board(m, HULL, 7.30, 7.86, HULL.q_at(7.7, z0), HULL.q_at(7.7, z1), thick-.002, thick+.008, D.CABINET)
        m.join(K.on_skin(K.letters("DOOR", .06, pal(D.IVORY, .5)), HULL, 7.45, HULL.q_at(7.7, -.02)))
    leaf.join(m.at(*back))
    ship.moves(leaf, "door_entry", slide=.16, axis="x", end=.15)
    ship.moves(leaf, "door_entry", slide=-1.12, axis="y", start=.15, end=.5)
    ship.door("door_entry", (sill[0], y(7.675), FLOOR), (.95, 2.0), ("cabin", "outside"), True, seconds=3)
    ship.solid((sill[0]-.05, y(7.675), .02), (.14, .95, 2.0), door="door_entry")
    D.door_button(ship, "door_entry", (HULL.half_width(8.52, -.75)+.108, y(8.52), -.75), (1, 0, 0))
    if fine():                                                     # rails the open door rides on
        for z in (.80, -.80):
            for s in (6.05, 6.55, 7.05):
                out.join(P.box(.05, .05, .045, GREY, .006, (0, 0, .022)), D.on_hull(HULL, s, HULL.q_at(s, z)))
            pts = [np.array(HULL.point(s, HULL.q_at(s, z), .055)) for s in (5.98, 7.12)]
            out.join(P.rod(pts[0], pts[1], .014, STEEL, 12))
            for p in pts:
                out.join(P.cyl(.022, .02, BLACK, 14).turned("x", 90).at(p[0], p[1]+.01, p[2]))

    # stair kept flat under the floor: slides out of its slot, then tips down to the ground
    zp, x0, run, w = -1.105, 1.42, 1.35, .78
    drop = zp-GROUND-.032
    ln, ang = math.hypot(drop, run), math.degrees(math.atan2(drop, run))
    out_by = ln+.075
    st = ship.part("door_entry_stair", (x0-out_by, y(7.675), zp))
    m, n = Mesh(), 6
    for e in (-1, 1):
        m.join(P.box(ln, .030, .075, GREY, .006, (ln/2, e*w/2, 0)))
        if fine():
            m.join(P.box(ln-.10, .006, .020, YELLOW, .001, (ln/2, e*(w/2+.016), 0))).join(P.cyl(.045, .034, DARK, 20, bevel=.004).turned("x", 90).at(0, e*w/2+.017, 0))
            m.join(P.box(.05, .055, .085, "rubber", .010, (ln-.012, e*w/2, 0)))
    for k in range(n):
        x = ln*(k+.62)/n
        if detail() == 2:
            m.join(P.box(.2, w, .02, DARK, 0, (x, 0, 0)))
            continue
        tread = P.box(.205, w-.032, .022, "grate", .002)
        if fine():
            tread.join(P.box(.022, w-.034, .026, YELLOW, .003, (.103, 0, 0)))
            for e in (-1, 1):
                tread.join(P.box(.16, .006, .045, GREY, .002, (0, e*(w/2-.019), -.026)))
        m.join(tread.turned("y", -ang).at(x, 0, 0))
    if fine():
        m.join(P.rod((ln-.03, -w/2, -.01), (ln-.03, w/2, -.01), .012, STEEL, 10)).join(P.rod((.0, -w/2, 0), (.0, w/2, 0), .014, STEEL, 10))
    st.join(m)
    ship.moves(st, "door_entry", slide=out_by, axis="x", start=.45, end=.75)
    ship.moves(st, "door_entry", turn=ang, axis="y", start=.75, end=1)
    rise = FLOOR-GROUND
    a2, l2 = math.degrees(math.atan2(rise, run)), math.hypot(rise, run)
    ship.solid((x0+run/2, y(7.675), FLOOR-rise/2-.06), (l2+.12, w, .06), rot("y", a2), "ramp", "door_entry", "open")
    ship.solid((x0-.12, y(7.675), FLOOR-.05), (.4, w, .1), None, "floor", "door_entry", "open")
    ship.entry("entry", (x0+run+.9, y(7.675), GROUND), "door_entry")


def reactor():
    """The Wren's little reactor on its skid: flanged vessel, glowing sight band, coils, a head with four pipes and a control box in front."""
    m = P.box(.82, .74, .05, DARK, .010, (0, 0, .065))
    for a in (-1, 1):
        for b in (-1, 1):
            m.join(P.box(.10, .10, .045, "rubber", .010, (a*.34, b*.30, .022))).join(K.bolt(.012, .010).at(a*.34, b*.30, .09))
    body, r = pal("#8C8D8A", .35, .7), .30
    m.join(P.lathe([(.22, .09), (.30, .10), (.33, .14), (.33, .18), (r, .20), (r, .50)], [body, DARK, DARK, DARK, body], 40))
    m.join(P.lathe([(r, .50), (.345, .505), (.345, .535), (.29, .54), (.29, .62), (.345, .625), (.345, .655), (r, .66)], [STEEL, STEEL, STEEL, "lightamber", STEEL, STEEL, STEEL], 40))
    m.join(P.lathe([(r, .66), (r, .86), (.33, .87), (.33, .92), (.26, 1.00), (.15, 1.05), (.15, 1.10), (0, 1.10)], [body, DARK, DARK, body, body, STEEL, STEEL], 40))
    if fine():
        for k in range(16):
            a = k*math.pi/8
            c, s = math.cos(a), math.sin(a)
            m.join(K.bolt(.009, .009).at(.322*c, .322*s, .655)).join(P.cyl(.007, .087, STEEL, 8).at(.325*c, .325*s, .537))
            m.join(K.bolt(.010, .010).at(.31*c, .31*s, .92)) if k % 2 else None
        for z in (.26, .31, .36, .41, .46, .71, .76, .81):          # copper coils round the vessel
            m.join(P.lathe([(r+.012+.014*math.cos(t), z+.014*math.sin(t)) for t in np.linspace(-math.pi/2, math.pi/2, 6)], COPPER, 40))
        # control box on two brackets, turned aside to leave room inside the door
        g, whole = Mesh(), m
        m = g
        for x in (-.12, .12):
            m.join(P.box(.03, .14, .04, GREY, .004, (x, .34, .78)))
        m.join(P.box(.36, .10, .30, GREY, .010, (0, .43, .80))).join(P.box(.33, .008, .27, pal("#3E3F3E", .6), .003, (0, .482, .80)))
        m.join(P.box(.15, .006, .10, BLACK, .003, (-.075, .488, .865))).join(P.box(.13, .002, .08, pal("#1F5A57", .3), 0, (-.075, .4915, .865)))
        m.join(D.gauge(.038).at(.045, .486, .87)).join(D.gauge(.038).at(.125, .486, .87))
        for k, c in enumerate(("lightgreen", "lightgreen", "lightamber")):
            m.join(P.lathe([(.009, 0), (.009, .004), (.005, .008), (0, .009)], c, 12).turned("x", -90).at(-.13+k*.04, .486, .775))
        m.join(F.handle(.14, RED, .008, .035).turned("x", -90).at(.07, .486, .745))
        m.join(P.tube([(.10, .42, .65), (.10, .42, .50), (.22, .36, .30), (.30, .28, .10)], .012, BLACK, 8, .06))
        m = whole.join(g.turned("z", 60))
    return m


def inside(ship):
    if detail():
        return
    ins, hw = ship.inside, HULL.half_width
    F0 = FLOOR
    solid = lambda x, s, z, w, l, h: ship.solid((x, y(s), z), (w, l, h), kind="furniture")
    # rooms: engineer's nook, cabin, cockpit
    bare = D._Bare(ship)
    rooms.room(bare, HULL, "engine", "Engineer's nook", 2.35, 3.95, F0, CEIL, 0)
    rooms.room(bare, HULL, "cabin", "Cabin", 3.95, 8.3, F0, CEIL, 0, holes=[DOOR]+WINDOWS)
    D.shell(ship, HULL, 2.35, 3.95, F0, CEIL, boards=(2.41, 3.13, 3.89), bands=(-.05,), floor_holes=[(2.30, 3.41, x0, x1) for x0, x1 in ((-1.42, -1.05), (1.05, 1.42))])     # open under the wheel housings
    D.shell(ship, HULL, 3.95, 8.3, F0, CEIL, holes=[DOOR]+WINDOWS, boards=(4.01, 4.99, 6.30, 7.10, 8.24), bands=(-.05,))
    rooms.partition(ship, HULL, 2.35, F0, CEIL)
    rooms.partition(ship, HULL, 3.95, F0, CEIL, [dict(name="door_engine", x=0, w=.82, h=1.98, joins=("engine", "cabin"), slide=-1, stripe=GREEN, airtight=True)])
    D.rooms_leaf(ship, "door_engine", .82, 1.98, flush=True)
    rooms.partition(ship, HULL, 8.3, F0, CEIL, [dict(name="arch", x=0, w=.95, h=2.0, joins=("cabin", "cockpit"), leaf=False)])     # open arch
    for s in (6.30, 7.10):
        D.hoop(ship, HULL, s, F0, CEIL)

    # cockpit
    ins.join(rooms.floor(HULL, 8.3, STEP_AT, F0, .11, "deck")).join(rooms.floor(HULL, STEP_AT, 10.75, F0+STEP, .11, "deck")).join(rooms.wall(HULL, STEP_AT, F0, F0+STEP, .11, pal("#6A6A66", .7), forward=False))
    ins.join(P.box(2.6, .05, .022, YELLOW, .004, (0, y(STEP_AT)+.018, F0+STEP+.004)))
    D.cab_lining(ship, HULL, SILL, Z_SILL, F0)
    ins.add([(x*e, y(8.3)+.047, z) for e in (1, -1) for x, z in ((.56, -.2), (1.30, -.2), (1.08, CEIL+.01), (.56, CEIL+.01))],
            [(3, 2, 1, 0), (4, 5, 6, 7)], "lining")
    ship.room("cockpit", "Cockpit", (-1.15, y(8.3), F0), (1.15, y(10.6), Z_ROOF-.02), 0)
    rooms.sheet(ship, (-1.5, y(8.3)), (1.5, y(10.75)), F0-.06, .12)
    rooms.sheet(ship, (-1.5, y(STEP_AT)), (1.5, y(10.75)), F0+STEP/2, STEP)
    for s in (-1, 1):
        ship.solid((s*1.42, y(9.6), .2), (.3, 2.2, 2.6))
        ship.solid((s*.95, y(10.62), .2), (.5, .3, 2.6), rot("z", 0))
    ship.solid((0, y(10.6), .2), (2.4, .3, 2.6))
    ship.solid((0, y(9.6), Z_ROOF+.06), (2.6, 2.4, .1), kind="roof")
    Z = F0+STEP                                                 # the cockpit's floor
    for s, role in ((-1, "pilot"), (1, "copilot")):             # far enough apart to stand between them
        ins.join(D.pilot_seat().at(s*.63, y(9.27), Z))
        solid(s*.63, 9.22, Z+.35, .55, .6, .7)
        ship.seat(f"seat_{role}", (s*.63, y(9.27), Z+.52), (s*.63, y(9.25), Z+1.36), role)
        D.stick(ship, role, (s*1.03, y(9.60), Z+.71))
        ins.join(P.box(.16, .52, .05, DARK, .012, (s*1.07, y(9.52), Z+.685))).join(P.box(.12, .44, .62, pal("#6A6A66", .6), .010, (s*1.09, y(9.52), Z+.35)))
        for a in (-.17, .17):
            for z in (.1, .6):
                ins.join(P.cyl(.007, .004, STEEL, 6).turned("y", -90*s).at(s*1.03, y(9.52)+a, Z+z))
        D.pedals(ship, (s*.55, y(10.12), Z))
        D.grab(ship, (s*.97, y(8.352), .72), .3, rot("x", -90) @ rot("z", 90))
    D.dash(ship, ("main", "map", "load"), (0, y(10.10), Z+.66), 1.72, .34, .46, floor=Z)
    D.console(ship, (0, y(9.72), Z), 2, .66, .56)
    solid(0, 9.72, Z+.35, .34, .66, .7)
    solid(0, 10.22, Z+.5, 1.75, .25, 1.0)
    D.overhead(ship, (0, y(9.62), Z_ROOF-.13), .8, .42, .11)
    ship.lamp("light_cockpit", (0, y(8.6), 1.25), "#FFE2B8", .45, 3.5, "cockpit")
    ins.join(P.strip_light(.5, .08).at(0, y(8.75), Z_ROOF-.02))
    zd = Z+1.05
    for x, thing in ((.45, D.mug(pal("#3C7C8C", .4)).turned("z", 40)), (-.80, D.plant(.05, 5, 12))):      # each sits in a holder screwed to the shield
        r = .046 if x > 0 else .055
        ins.join(P.lathe([(r+.012, 0), (r+.012, .006), (r+.004, .008), (r+.004, .034), (r, .034), (r, .003)], DARK, 24).at(x, y(10.24), zd)).join(thing.at(x, y(10.24), zd+.003))
    for n, x, use in (("power", -.3, "power"), ("engines", 0, "engines"), ("gear", .3, "gear"), ("lights", .55, "lights"), ("panels", -.55, "panels")):
        ship.term(f"term_{n}", (x, y(10.08), Z+.85), use, reach=1.3)

    # cabin: bunks, table and crates to port, galley, suit locker and door to starboard
    ins.join(D.against(HULL, BUNKS, F0, -1, D.bunk(1.95, .72, 2, .40, .90, wall=D.wall_gap(HULL, BUNKS, F0, .156), head=1.97), .156))
    solid(-1.02, BUNKS, F0+1.0, .78, 2.02, 2.0)
    ins.join(D.against(HULL, 5.17, F0, 1, D.galley(1.70, .5, upper=False, back=D.wall_gap(HULL, 5.17, F0, .156)(.9)), .156))
    solid(1.10, 5.17, F0+.95, .56, 1.76, 1.9)
    # fold-down table under the window, held by two struts
    xw = hw(6.64, F0+.70, .156)
    ol = [(-xw, y(6.41))]+[(-xw+.36+.05*math.cos(t), y(6.46)+.05*math.sin(t)) for t in np.linspace(-math.pi/2, 0, 5)]+[(-xw+.36+.05*math.cos(t), y(6.82)+.05*math.sin(t)) for t in np.linspace(0, math.pi/2, 5)]+[(-xw, y(6.87))]
    ins.join(D.loops([[(a, b, F0+z) for a, b in D.inset(ol, i)] for i, z in ((.005, .722), (0, .727), (0, .752), (.005, .757))], "wood", True, True))
    ins.join(P.rod((-xw+.015, y(6.44), F0+.715), (-xw+.015, y(6.84), F0+.715), .012, STEEL, 10))
    for s in (6.47, 6.81):
        lo = -hw(6.64, F0+.40, .156)
        ins.join(P.rod((lo, y(s), F0+.40), (-xw+.32, y(s), F0+.715), .009, STEEL, 10)).join(P.box(.02, .04, .06, STEEL, .004, (lo+.008, y(s), F0+.40))).join(P.box(.05, .03, .012, STEEL, .003, (-xw+.32, y(s), F0+.716)))
    ins.join(D.mug().turned("z", 70).at(-1.02, y(6.78), F0+.757)).join(D.tablet().turned("z", 100).at(-1.12, y(6.56), F0+.757))
    ins.join(D.stool().at(-.70, y(6.62), F0))
    solid(-1.12, 6.64, F0+.6, .46, .5, .4)
    ins.join(D.against(HULL, 6.65, F0, 1, D.suit_locker(.54, .44, 1.88, D.wall_gap(HULL, 6.65, F0, .156)(.9)-.005), .156))                 # suit locker by the door
    solid(1.12, 6.65, F0+.95, .52, .54, 1.9)
    ship.term("term_suits", (.88, y(6.62), F0+1.1), "suit", (-1, 0, 0))
    for s in (7.28, 7.94):                                       # two crate places to port
        ins.join(P.crate_place(.62).at(-.98, y(s), F0))
        ship.crate_slot((-.98, y(s), F0), .62)
    ins.join(D.extinguisher().turned("z", 180).at(.80, y(8.25), F0+.42))
    D.strap_rail(ship, HULL, 6.36, 7.05, F0+1.02, .20, sides=(-1,))
    D.ceiling_lights(ship, "cabin", .38, y(4.0), y(8.25), CEIL, 2.2, .9, .7)
    ins.join(P.handle(.4, YELLOW), chain(D.on_hull(HULL, 7.16, HULL.q_at(7.16, .1), -.14), rot("y", 180), rot("z", 90)))
    ins.join(D.sign("ENGINEER", .05), chain(T(.84, y(4.0), F0+1.6)))
    ins.join(D.sign("WREN 42", .05), chain(T(.70, y(8.25), F0+1.75), rot("z", 180)))
    ins.join(D.switch(), chain(T(1.06, y(8.25), F0+1.25), rot("z", 180)))
    ship.term("term_door", (1.06, y(8.22), F0+1.25), "doors", (-1, 0, 0))
    ship.term("term_bunk", (-.7, y(BUNKS), F0+.6), "bunk", (1, 0, 0))
    ship.term("term_galley", (.85, y(5.17), F0+1.0), "kitchen", (-1, 0, 0))

    # engineer's nook: reactor against the aft wall between cooler and shield, all facing whoever walks in; air and fuses at the sides
    s, wall = 2.80, y(2.40)
    ins.join(reactor().at(0, y(s), F0))
    solid(0, s, F0+.6, .74, .95, 1.2)
    for x, name, col, kind in ((.93, "cooler", "#A9B4B6", "cooler"), (-.93, "shield", "#B9B39E", "shield")):
        ins.join(D.unit(.50, .42, .95, col, kind=kind).at(x, wall, F0))
        solid(x, 2.62, F0+.55, .52, .44, 1.1)
        ship.term(f"term_{name}", (x, y(2.86), F0+.8), name, (0, 1, 0))
        e = math.copysign(1, x)                                    # pipes from the reactor's head over to each machine
        for k, (px, r, mat) in enumerate(((.05, .024, COPPER), (.11, .018, STEEL))):
            ux = x+e*(-.02+.09*k)
            ins.join(D.pipe([(e*px, y(s), F0+1.09), (e*px, y(s), F0+1.62+.12*k), (ux, y(2.62), F0+1.62+.12*k), (ux, y(2.62), F0+1.07)], r, mat, .10))
    ins.join(D.against(HULL, 3.62, F0, 1, D.unit(.48, .36, .95, "#C9C5BB", kind="air", back=D.wall_gap(HULL, 3.62, F0, .156)(.6)), .156))
    solid(1.12, 3.62, F0+.55, .42, .5, 1.1)
    ship.term("term_air", (.86, y(3.62), F0+.8), "air", (-1, 0, 0))
    for e in (-1, 1):                                              # housings over the wheel wells
        ol = [(y(2.352), 0), (y(3.40), 0), (y(3.40), .02), (y(2.56), .30), (y(2.52), .39), (y(2.352), .39)]
        m = P.slab(ol, e*1.24-.21, e*1.24+.19, DARK).moved(np.array([[0, 0, 1, 0], [1, 0, 0, 0], [0, 1, 0, F0], [0, 0, 0, 1.0]]))
        m.f = [f for f in m.f if max(m.v[i][2] for i in f[0]) > F0+.001]      # open below, for the leg to fold up into
        ins.join(m)
    ins.join(D.against(HULL, 3.46, F0, -1, D.fuse_shelf(8, .55), .156, -D.wall_gap(HULL, 3.46, F0, .156)(1.35)+.02))
    ship.term("term_fuses", (-1.05, y(3.46), F0+1.3), "fuses", (1, 0, 0))
    ship.term("term_reactor", (0, y(3.36), F0+.9), "reactor", (0, 1, 0))
    ins.join(P.strip_light(.9, .1).at(0, y(3.4), CEIL))
    ship.lamp("light_engine", (0, y(3.4), CEIL-.2), "#FFE2B8", .5, 3.5)


def build():
    set_round(1)
    D.lean(False)
    ship = Ship("wren", "Dray & Sons", LENGTH, GROUND, flies=("wings", "vtol"))
    ship.atlas = paint()[0]
    outside(ship)
    door(ship)
    inside(ship)
    ship.mark("cam_belly", (0, 0, -1.42))                    # the hand-landing view looks straight down from here
    ship.mark("nose", (0, y(14), -.49))
    ship.shape("hull", [HULL.point(s, q) for s in (SKIN0, 2, 8.5, 10.4, 12, 13.6) for q in (0, .12, .25, .38, .5, .62, .75, .88)])
    ship.shape("cab", [(sx*x, yy, z) for x, yy in ROOF for sx in (1, -1) for z in (.3, Z_ROOF+.07)])
    for sd, n in ((1, "right"), (-1, "left")):
        ship.shape(f"wing_{n}", [(sd*p[0], p[1], p[2]+dz) for sec in (WING[0], WING[2], WING[4], WING[6]) for p in sec[:2] for dz in (-.1, .1)])
        ship.shape(f"fin_{n}", [(sd*(p[0]+dx), p[1], p[2]) for sec in (FIN[0], FIN[2], FIN[4]) for p in sec[:2] for dx in (-.05, .05)])
    return ship
