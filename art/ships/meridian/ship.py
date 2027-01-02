"""Halloran Volt Meridian: a 90 m passenger ferry built like a racer. 162 seats, one rocket, no patience.

Lower deck: engine room, hold, boarding lobby with the belly ramp. Upper deck: bar, washrooms, cabin,
stair hall, crew quarters, cockpit.
"""
import functools
import math
import numpy as np
from shipkit import Atlas, Hull, Mesh, Ship, T, chain, detail, fine, fittings as F, parts as K, rooms, rot, set_round
from shipkit.mats import BLACK, COPPER, DARK, STEEL, pal
from arc_44 import fitout as R, volt as V
from arc_44.fitout import P
from . import furniture as M

LENGTH, ORIGIN, GROUND = 90.0, 40.0, -6.68
LOW, LOWC, UP, UPC, FLIGHT = -3.5, -1.1, -.7, 1.9, -.3                  # floors and ceilings
ENGINE, HOLD, LOBBY, FRONT = 12.5, 26.0, 50.0, 63.0                    # lower bulkheads
BAR, WASH, CABIN, HALL, CREW, COCKPIT, DASH = 17.5, 24.6, 27.5, 50.0, 57.5, 63.5, 71.2
y = lambda s: s-ORIGIN

HULL = Hull([(5.5, 3.15, -3.75, 2.55, -.6, 2, 2), (10, 4.9, -3.95, 2.72, -1.0, 2.2, 3), (15, 6.35, -4, 2.75, -1.5, 2.4, 10),
             (22, 6.45, -4, 2.75, -1.6, 2.5, 14), (32, 5.9, -4, 2.75, -1.6, 2.5, 12), (45, 5.65, -4, 2.75, -1.6, 2.5, 12),
             (56.5, 6.1, -4, 2.75, -1.6, 2.4, 14), (62, 5.3, -4, 2.7, -1.6, 2.35, 8), (66, 4.55, -3.98, 2.5, -1.6, 2.3, 5.5),
             (69, 3.95, -3.92, 1.98, -1.6, 2.2, 4), (72, 3.4, -3.8, 1.12, -1.65, 2.1, 3.4), (75, 2.75, -3.66, .12, -1.85, 2, 2.8),
             (82, 1.45, -3.38, -1.38, -2.4, 2, 2.2), (88.6, .32, -3.12, -2.68, -2.9, 2, 2)], ORIGIN, round_nose=.35)
Q = HULL.q_at


def box_hull(x):
    """A square-cornered stand-in hull, so the room tools make straight-sided rooms between the tanks."""
    return Hull([(0, x+.14, -4.6, 0, -2.3, 60, 60), (90, x+.14, -4.6, 0, -2.3, 60, 60)], ORIGIN)


NARROW, WIDE = box_hull(3.4), box_hull(5.0)
WQ = (Q(40, .22), Q(40, .72))                                           # the window line, by distance round the hull
ROWS = [28.75+1.18*k for k in range(18)]                                # leaves 72 cm to get in between the rows
WINDOWS = [18.9, 20.2, 21.5, 22.8]+[s-.1 for s in ROWS]+[51.4, 52.7, 54.0, 55.3, 58.9, 60.2, 61.5]
WW = .34
RAMP = (56.0, 62.2, 1.5)
RQ = V.q_below(HULL, 59, RAMP[2])
CANOPY = (67.6, 74.6, Q(70, .42), Q(70, .42, True))
WING = V.Blade([(0, y(62), y(8.6), .9), (1.4, y(56.5), y(8.4), .9), (3.4, y(48), y(8.2), .85), (7.2, y(36.5), y(8.0), .7),
                (20.6, y(17.5), y(9.5), .2)], (5.2, -2.3), -1, .022)
FIN = V.Blade([(0, y(18.5), y(6.6), .5), (7.45, y(9.6), y(4.6), .14)], (3.3, 1.9), 72, .05, 6.3)
PANELS = [(2.6, 7.0, .42, .80), (7.5, 12.6, .30, .76), (13.1, 18.6, .24, .74)]
FLAPS = [("flap", 1.8, 9.0), ("flap_tip", 9.0, 19.6)]
LIFT_X, LIFT_S, LIFT_R = 4.68, (ORIGIN-16.2, ORIGIN+16.2), .82
SPLIT = 45.0


SEAMS = [8.5, 12, 15.0, 19, 22.5, 26, 30, 34.5, 39, 44.8, 48, 52.4, 55.9, 59.4, 62.8, 66.3, 69.5, 73, 76]
PATCH = (63.5, 66.1, -1.55, 1.05)


@functools.cache
def line_z(k):
    """Height of the top or bottom of the window line as a function of s. It keeps its distance round the hull, not its height."""
    s = np.linspace(HULL.s0, HULL.s1, 120)
    z = np.array([HULL.point(v, WQ[k])[2] for v in s])
    return lambda v: float(np.interp(v, s, z))


@functools.cache
def paint():
    at = Atlas(4096, 4096, V.WHITE, rough=.45, seed=90)
    at.px_per_m = 40
    per = int(40*max(HULL.perimeter(s) for s in np.linspace(5.5, 88, 40)))
    regs = []
    for a, b in ((0, SPLIT), (SPLIT, LENGTH)):
        r = at.region(1800, per, a=(a, b), b=(0, 1))
        V.picture(r, HULL, [v for v in SEAMS if a <= v <= b]+[b]*(b == SPLIT), 78.5, PATCH)
        regs.append(r)
    under, over = line_z(0), line_z(1)
    ends = lambda s, z: s-17.9, lambda s, z: 62.6-s
    for z0, z1 in ((lambda s: under(s)-.115, lambda s: under(s)-.085), (lambda s: over(s)+.085, lambda s: over(s)+.115)):     # white lines along the windows
        HULL.colour_area("paint:"+V.WHITE, *ends, lambda s, z, f=z0: z-f(s), lambda s, z, f=z1: f(s)-z)
    V.livery(HULL, 78.5, PATCH, .30, 13)
    S, lo, hi = WING.span, y(7.8), y(62.2)
    star, port = at.region(520, 1360, a=(0, S), b=(lo, hi)), at.region(520, 1360, a=(-S, 0), b=(lo, hi))
    fin = at.region(440, 280, a=(y(4.4), y(18.7)), b=(0, FIN.span))
    for reg, sg in ((star, 1), (port, -1)):
        V.paint_blade(reg, [sg*u for u in (0, 1.8, 4.6, 7.25, 10, 12.85, 15.8, 18.8, S)], np.linspace(lo, hi, 16), [V.outline(WING, *p, sg) for p in PANELS])
    V.paint_blade(fin, np.linspace(*fin.a, 7), (0, 1.5, 3.2, 4.9, 6.3, FIN.span))
    wing_uv = lambda sg: (lambda side, u, b: (star if sg > 0 else port).uv(sg*u, b))
    return at, tuple(regs), wing_uv, (lambda side, u, b: fin.uv(b, u))


def build():
    set_round(.40)
    with V.spare_kit():
        return whole()


def whole():
    ship = Ship("meridian", "Halloran Volt", LENGTH, GROUND, flies=("wings", "vtol"))
    ship.atlas, regs, wing_uv, fin_uv = paint()
    skin = V.Skin(ship, HULL, regs, 2.0, 84, SEAMS, V.ROWS, SPLIT, 2.2)
    belly_ramp(ship, skin)
    lower(ship)
    upper(ship, skin)
    cockpit(ship, skin)
    outside(ship, skin, wing_uv, fin_uv)
    skin.close()
    R.weave(ship)
    V.turret(ship, HULL, "turret_1", (0, 13.2), "Lash", 6, "Halloran", scale=1.3)
    V.turret(ship, HULL, "turret_2", (0, -11.2), "Lash", 6, "Halloran", "down", scale=1.3)
    for k, (side, *at) in enumerate((("right", -6, -1),)):
        V.turret(ship, HULL, f"guard_{k+1}", at, "Lash", 4, "Halloran", side, scale=1.3)
    return ship


INKS = (V.INKP, V.INKP)
YZ = np.array([[0, 0, 1, 0], [1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 0, 1.0]])   # slab outline (y, z), thickness along x


# ---------------------------------------------------------------- outside
def outside(ship, skin, wing_uv, fin_uv):
    out = ship.outside
    out.join(V.nozzle(3.0, 9.0, .3, 9).moved(chain(T(0, y(0), -.6), V.AFT)))
    ship.engine("engine_main", (0, y(0), -.6), (0, -1, 0), 3.0)
    V.tail_end(ship, HULL, 5.5, -.6, 3.0, 9.0)

    skin.glass(skin.cut(*CANOPY), (69.9,), .045, cols=(.5-.035, .5+.035))
    s0, s1, q0, q1 = skin.cut(15.0, 44.6, .478, .522)
    out.join(HULL.jamb(s0, s1, q0, q1, .30, DARK)).join(HULL.skin([s0, 25, 35, s1], list(np.linspace(q0, q1, 5)), "darkmetal", None, out=-.30))
    if detail() < 2:
        for x, m, r in ((-.42, V.ORANGE, .05), (-.25, STEEL, .08), (-.08, V.ORANGE, .05), (.09, V.BRONZE, .08), (.27, V.ORANGE, .05), (.42, STEEL, .05)):
            out.join(V.pipe([(x, y(s0), 2.58), (x, y(s1), 2.58)], r, m))
        for s in np.arange(16.5, 44, 2.0):                              # saddles over the lines
            out.join(P.box(1.06, .14, .025, V.TITAN, .006, (0, y(s), 2.675)))
            for x in (-.50, -.34, -.155, -.02, .19, .34, .50):
                out.join(P.box(.025, .14, .23, V.TITAN, .006, (x, y(s), 2.56))).join(V.bolts([(x, y(s), 2.687)], .016, .012))
        skin.frame((s0, s1, q0, q1), .06, bolts=.6)
    for a, b in ((16.0, 22.0), (23.0, 29.5), (30.5, 37.0), (38.0, 44.0)):
        for q0, q1 in ((.405, .419), (.581, .595)):
            skin.vent(skin.cut(a, b, q0, q1), .16, 15)

    # legs: the nose leg folds aft under the crew deck, the main legs fold aft beside the engine room
    nose_s, main_s = ORIGIN+27.9, ORIGIN-19.8
    qn = V.q_below(HULL, 66, .75)
    for sg, side in ((1, "right"), (-1, "left")):
        hole = skin.cut(63.7, 68.6, *((0, qn) if sg > 0 else (1-qn, 1)))
        skin.well(hole, 1.7)
        skin.cover(f"gear_door_nose_{side}", hole, "gear", 92, "high" if sg > 0 else "low", 0, .29, .08)
        q = sorted((V.q_below(HULL, 18.6, sg*4.70), V.q_below(HULL, 18.6, sg*6.12)))
        hole = skin.cut(16.3, 21.0, *q)
        skin.well(hole, 1.8)
        skin.cover(f"gear_door_{side}", hole, "gear", 88, "high" if sg > 0 else "low", 0, .29, .08)
        leg = ship.part(f"gear_{side}", (sg*5.46, y(main_s), -3.05))
        leg.join(P.gear_leg(-GROUND-3.05, 2, .74, .40, .17, .74))
        ship.moves(leg, "gear", turn=90, axis="x", start=.31, end=1, rest=1)
        ship.foot(f"gear_{side}", (sg*5.46, y(main_s), GROUND))
    leg = ship.part("gear_nose", (0, y(nose_s), -3.12))
    leg.join(P.gear_leg(-GROUND-3.12, 2, .55, .30, .14, .62))
    ship.moves(leg, "gear", turn=90, axis="x", start=.31, end=1, rest=1)
    ship.foot("gear_nose", (0, y(nose_s), GROUND))

    for s, end in zip(LIFT_S, ("aft", "fore")):
        for sg, side in ((1, "right"), (-1, "left")):
            q = sorted((V.q_below(HULL, s, sg*(LIFT_X-.95)), V.q_below(HULL, s, sg*(LIFT_X+.92))))
            hole = skin.cut(s-1, s+1, *q)
            skin.well(hole, 2.5, top=-1.35)
            skin.cover(f"lift_cover_{end}_{side}", hole, "lift", 96, end, thick=.09)
            if detail() < 2:
                out.join(V.lift_engine(LIFT_R, 2.4).at(sg*LIFT_X, y(s), -3.88))
            ship.engine(f"engine_lift_{end}_{side}", (sg*LIFT_X, y(s), -3.9), (0, 0, -1), LIFT_R, "lift", bay="lift")

    def wing(sg, side, flip):
        uv = wing_uv(sg)
        for u0, u1 in ((0, 1.8), (19.6, WING.span)):
            out.join(flip(WING.piece(u0, u1, 0, 1, uv=uv, step=1.6)))
        out.join(flip(V.fixed(WING, 1.8, 19.6, [(u0, u1, .84) for _, u0, u1 in FLAPS], uv)))
        for name, u0, u1 in FLAPS:
            V.control(ship, f"{name}_{side}", f"flap_{side}", WING, sg, flip, u0, u1, .84, -26, uv, .04)
        for k, p in enumerate(PANELS):
            V.heat_panel(ship, f"panel_{side}_{k+1}", WING, sg, flip, *p, uv, 26, big=2.6, ribs=18, text=None if k else "12")
        out.join(flip(WING.lines((1.74, 4.8, 7.25, 10, 12.85, 15.8, 19.66), ((1.8, 19.6, .81),), (.25, .55), PANELS, 2.8, every=.16)))
        out.join(flip(WING.say("NO STEP", 4.8, .79, .20, V.LINEP, sg, lift=.008)))
        tip = WING.at(WING.span, .5)
        out.join(flip(V.tip_pod(.24, 9.5).at(*tip)))
        for d in (1, -1):
            ship.engine(f"engine_tip_{'up' if d > 0 else 'down'}_{side}", (sg*tip[0], tip[1], tip[2]+.24*d), (0, 0, d), .13, "small")
        out.join(flip(FIN.piece(0, .8, .74, 1, INKS, fin_uv))).join(flip(V.fixed(FIN, 0, 7.45, [(.8, 7.45, .74)], fin_uv, INKS)))
        out.join(flip(FIN.lines((.8, 3.2, 4.9), ((.8, 7.45, .74),), (.35,), sides=(-1, 1), big=2.6, every=.30))).join(flip(FIN.say("12", 5.55, .40, 1.05, V.PALE, sg, -1, .005, "y"))).join(flip(FIN.say("HALLORAN VOLT", 2.3, .37, .55, V.LINEP, sg, -1, .005, "y")))
        V.control(ship, f"rudder_{side}", f"rudder_{side}", FIN, sg, flip, .8, 7.45, .74, 25*sg, fin_uv, .03, mats=INKS)
        if detail() < 2:
            out.join(flip(P.nav_light("lightgreen" if sg > 0 else "lightred", .08).turned("x", -90).at(tip[0], tip[1]+4.6, tip[2])))
            top = FIN.at(7.45, .3)
            out.join(P.nav_light("light", .06).at(sg*top[0], top[1], top[2]-.03))
        ship.lamp(f"light_nav_{side}", (sg*(tip[0]+.2), tip[1]+4.6, tip[2]), "#54F08A" if sg > 0 else "#FF3A26", .8, 12, "nav")
    V.both(ship, wing)

    for name, s, q in (("nose_side", 76.2, .27), ("nose_up", 76.2, .42), ("nose_down", 76.6, .12), ("tail_side", 9.0, .27)):
        V.jets(skin, name, s, q, 4, .115)
    V.belly_camera(ship, (0, y(69.2), HULL.params(69.2)[1]-.010))
    ship.lamp("light_landing", (0, y(74), -3.85), "#FFF4E0", 20, 220, "landing", (0, .8, -.6))
    skin.number("12", PATCH)
    for port in (False, True):
        skin.say("HALLORAN VOLT", 53.0, -.62, port, .92, V.PALE, .006)
        skin.say("MERIDIAN", 41.0, -.62, port, .92, V.PALE, .006)
        skin.say("KEEP CLEAR 60 M", 10.4, .4, port, .20, V.LINEP, .006)
        for s, w in ((24.2, "FUEL"), (32.3, "WATER"), (46.5, "POWER"), (68.0, "RESCUE")):
            V.hatch(skin, s, -2.35 if s < 60 else -1.0, port, .80, .55, w)
        if fine():
            for s, z, w in ((70.6, .28, "RESCUE"),):
                skin.say(w, s, z-.32, port, .13, V.LINEP, .006)
    mast(ship, skin)
    if fine():
        out.join(P.rod((0, y(88), -2.9), (0, y(90), -2.94), .03, STEEL, 14)).join(P.lathe([(.085, 0), (.065, .13), (.03, .26)], V.TITAN, 24).moved(P.between((0, y(88.45), -2.909), (0, y(90), -2.94))))
        for sg in (1, -1):
            for ds in (0, .5):
                out.join(V.lamp_eye(HULL, 77.35+ds, .5+sg*.36, .13))
            for s in (48.5, 58):                                        # hand rails on the roof for the ground crew
                p = [HULL.point(s+k, .5+sg*.045, .30) for k in (0, 1.47, 2.93, 4.4)]
                out.join(P.tube([HULL.point(s, .5+sg*.045, -.01), p[0], *p[1:], HULL.point(s+4.4, .5+sg*.045, -.01)], .02, V.ORANGE, 12, .08))
                for k in (1.47, 2.93):
                    out.join(P.rod(HULL.point(s+k, .5+sg*.045, -.01), HULL.point(s+k, .5+sg*.045, .29), .018, V.ORANGE, 12)).join(F.flange(.02, V.TITAN), V.on_hull(HULL, s+k, .5+sg*.045))
        for s, l in ((14, "lightred"), (50, "light")):
            out.join(P.nav_light(l, .07).at(0, y(s), HULL.params(s)[2]-.004))
        for s, h in ((48.6, .9), (60.5, .6)):                           # aerials on their feet
            z = HULL.params(s)[2]
            out.join(P.slab([(y(s), z-.05), (y(s)+.5, z-.05), (y(s)+.18, z+h), (y(s)+.05, z+h)], -.016, .016, V.COMP).moved(YZ)).join(P.slab(P.rounded(.16, .66, .07), 0, .02, V.TITAN).at(0, y(s)+.25, z-.006))
            out.join(V.bolts([(a, y(s)+.25+b, z+.014) for a in (-.055, .055) for b in (-.24, 0, .24)], .012, .008))
    V.shapes(ship, HULL, (5.5, 15, 32, 56, 69, 78, 88))
    ship.shape("nozzle", [(3*np.cos(a), y(b), -.6+3*np.sin(a)) for a in np.arange(0, 6.28, .785) for b in (0, 5.5)])
    V.blade_shape(ship, V.Blade(WING.a[:3], WING.root, -1), "wing_root")
    V.blade_shape(ship, V.Blade(np.r_[WING.a[2:]], WING.root, -1), "wing_far")
    V.blade_shape(ship, FIN, "fin")


def mast(ship, skin):
    """The button for the belly ramp hangs on a mast that folds down with the legs, for the floor is far above anybody's head."""
    s, x, z = 62.95, 1.76, GROUND+1.42
    hole = skin.cut(61.05, 63.15, V.q_below(HULL, 62, x-.20), V.q_below(HULL, 62, x+.20))
    skin.well(hole, .445)
    skin.cover("gear_door_mast", hole, "gear", 95, "high", 0, .35, .03)
    top = np.array([x, y(s), -3.79])
    arm = ship.part("gear_mast", tuple(top))
    whole, ship.outside = ship.outside, Mesh()
    V.button(ship, "door_ramp", (x, y(s)+.02, z), (0, 1, 0), V.ORANGE, 0)
    box, ship.outside = ship.outside, whole
    g = box.join(P.box(.07, .07, top[2]-z-.16, V.TITAN, .010, (x, y(s)-.05, (top[2]+z+.16)/2))).join(P.box(.17, .035, .30, V.TITAN, .008, (x, y(s)-.105, z+.06)))
    g.join(P.rod((x-.15, y(s)-.05, top[2]-.02), (x+.15, y(s)-.05, top[2]-.02), .024, STEEL, 14)).join(P.tube([(x+.045, y(s)-.05, top[2]-.04), (x+.045, y(s)-.05, z+.20)], .009, BLACK, 8))
    arm.join(g.at(*-top))
    ship.moves(arm, "gear", turn=88, axis="x", start=.3, end=1, rest=1)


# ---------------------------------------------------------------- the ramp
def belly_ramp(ship, skin):
    """The way aboard: hinged at its aft edge, it drops its nose to the ground."""
    a, b, x = RAMP
    turn, hz, run = 26.0, -3.96, b-a
    H = np.array([0, y(a), hz])
    ramp = ship.part("door_ramp", tuple(H))
    for q in ((0, RQ), (1-RQ, 1)):
        hole = skin.cut(a, b, *q)
        ramp.join(HULL.patch(*hole, "paint", skin.regs[1].uv, thick=.03, gap=.012, inner=DARK).at(*-H))
    top = lambda d: .40-(.33)*d/run                                     # the wedge thins towards the ground
    X = lambda s: float(HULL.point(s, RQ)[0])                           # the edge of the hole comes in a little towards the nose
    v = [(e*(X(a+d)-.03), d, z) for d in (.03, run-.03) for e in (-1, 1) for z in (.03, top(d))]
    ramp.join(Mesh().add(v, [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)], V.COMP))
    tilt = math.degrees(math.atan2(-.33, run))
    at = chain(T(0, 0, top(0)), rot("x", tilt))                         # y runs down the ramp, z out of its top
    L = run/math.cos(math.radians(tilt))
    if detail() < 2:
        ramp.join(P.box(2*x-.46, L-.12, .02, "grate", .004, (0, L/2, .010)), at)
        for sg in (1, -1):
            m = T(sg*((X(a)+X(b))/2-.075), L/2, 0) @ rot("z", sg*math.degrees(math.atan2(X(a)-X(b), run)))
            ramp.join(P.box(.05, L-.06, .06, V.TITAN, .008, (0, 0, .030)), at @ m).join(P.box(.05, L-.10, .008, V.LINEP, 0, (0, 0, .064)), at @ m)
        ramp.join(P.box(2*X(b)-.08, .14, .05, V.TITAN, .010, (0, L-.09, .022)), at)                                # the edge that meets the ground
    if fine():
        for d in np.arange(.40, L-.25, .42):                            # bars to brace a boot against
            ramp.join(P.box(2*x-.50, .055, .022, V.TITAN, .006, (0, d, .030)), at).join(V.bolts([(k, d, .041) for k in (-1.15, -.4, .4, 1.15)], .012, .007), at)
        for d in (L*.33, L*.66):
            ramp.join(P.box(2*x-.50, .07, .008, V.LINEP, 0, (0, d+.10, .024)), at)
        for k in np.linspace(-1.2, 1.2, 5):                             # hinge knuckles
            ramp.join(P.cyl(.055, .30, V.TITAN, 18).turned("y", 90).at(k-.15, 0, .16))
        ramp.join(P.cyl(.028, 2*x-.12, STEEL, 14).turned("y", 90).at(-x+.06, 0, .16))
    ship.moves(ramp, "door_ramp", turn=-turn, axis="x")
    ship.door("door_ramp", (0, y(a), LOW), (2*x-.1, 2.3), ("lobby", "outside"), True, seconds=6)
    c, s_ = math.cos(math.radians(turn)), math.sin(math.radians(turn))
    p = [np.array([0, H[1]+d*c+top(d)*s_, hz-d*s_+top(d)*c]) for d in (0, run)]
    L, ang = np.linalg.norm(p[1]-p[0]), math.degrees(math.atan2(p[1][2]-p[0][2], p[1][1]-p[0][1]))
    nrm = np.array([0, -math.sin(math.radians(ang)), math.cos(math.radians(ang))])
    ship.solid(tuple((p[0]+p[1])/2-nrm*.05), (2*x-.1, L, .1), rot("x", ang), "ramp", "door_ramp", "open")
    ship.solid((0, y((a+b)/2), hz+.18), (2*x, run, .30), rot("x", tilt), "floor", "door_ramp", "shut")
    ship.solid((0, y(a)+.12, LOW-.06), (2*x-.1, .32, .08), kind="floor")      # sill over the hinge
    ship.inside.join(P.box(2*x-.1, .34, .03, V.TITAN, .008, (0, y(a)+.13, LOW-.005)))
    ship.entry("entry", (0, H[1]+run*c+1.6, GROUND), "door_ramp")
    # the edges of the opening, from the belly up to the lobby floor
    o = ship.outside
    for sg in (1, -1):
        side = lambda e0, e1, z0, z1, c=a, d=b: P.slab(([(sg*(X(s)+e0), y(s)) for s in np.linspace(c, d, 7)]+[(sg*(X(s)+e1), y(s)) for s in np.linspace(d, c, 7)])[::sg], z0, z1, DARK)
        o.join(side(.004, .20, -3.985, -3.47))
        if fine():
            o.join(side(-.018, .05, -3.645, -3.595, a+.1, b-.1))                   # seal, and the locks that hold the ramp shut
            for d in (1.2, 5.0):
                o.join(P.box(.080, .22, .13, V.TITAN, .008, (sg*(X(a+d)+.016), y(a+d), -3.72))).join(P.box(.05, .07, .07, STEEL, .010, (sg*(X(a+d)-.002), y(a+d), -3.72)))
    for s in (a-.03, b+.03):
        o.join(P.box(2*x+.2, .05, .56, DARK, 0, (0, y(s), -3.75)))


# ---------------------------------------------------------------- lower deck
def slide_door(name, joins, x=0, w=1.1, h=2.05, **k):
    return dict(name=name, x=x, w=w, h=h, joins=joins, **k)


def at_wall(s, z, sg, back=0.0, hull=HULL):
    """On the side wall of a room at height z, looking inboard."""
    return R.panel_frame((sg*(rooms._hw(hull, s, z, .14)-back), y(s), z), (-sg, 0, 0))


def lower(ship):
    ins = ship.inside
    R.room(ship, NARROW, "engine_room", "Engine room", ENGINE, HOLD, LOW, LOWC, 0)
    R.room(ship, WIDE, "hold", "Hold", HOLD, LOBBY, LOW, LOWC, 0, floor_mat="deck")
    R.room(ship, NARROW, "lobby", "Boarding lobby", LOBBY, FRONT, LOW, LOWC, 0, floor_mat="deck", ceil_mat="lining", wall_mat="lining",
           floor_hole=(RAMP[0], RAMP[1], -RAMP[2], RAMP[2]),
           ceil_hole=[((51.1, 55.2, 1.86, 3.14), (0, 9)), ((51.1, 55.2, -3.14, -1.86), (-9, 0))])          # the two stairwells
    R.partition(ship, NARROW, ENGINE, LOW, LOWC, clad=(0, 1))
    R.partition(ship, WIDE, HOLD, LOW, LOWC, [slide_door("door_engine", ("engine_room", "hold"), airtight=True)])
    R.partition(ship, WIDE, LOBBY, LOW, LOWC, [slide_door("door_hold", ("hold", "lobby"), w=2.7, h=2.25, airtight=True)], mats=("composite", "lining"), tone=(R.HARD, R.SHELL))
    R.partition(ship, NARROW, FRONT, LOW, LOWC, clad=(1, 0), mats=("lining", "composite"), tone=(R.SHELL, R.HARD))

    # ---- engine room: the thrust chamber through the aft wall, four parts down each side
    M.chamber(ship, y(ENGINE)+.05, -2.36, LOW, LOWC, y(HOLD)-.05)
    ship.solid((0, y(ENGINE)+1.3, -2.4), (2.5, 2.6, 2.2), kind="furniture")
    if fine():
        for sg in (1, -1):
            ins.join(R.cables([(sg*1.35, y(ENGINE)+.05, LOWC-.04), (sg*1.35, y(HOLD)-.05, LOWC-.04)], 4, .022, .06, every=1.4))
            for z in (LOW+.10, LOW+.22):                                # bilge lines behind the machines
                ins.join(V.pipe([(sg*3.33, y(ENGINE)+.05, z), (sg*3.33, y(HOLD)-.05, z)], .035, V.BRONZE if z < LOW+.2 else STEEL))
        for s in (14.0, 16.62, 19.37, 22.12, 24.4):
            ins.join(R.hoop(NARROW, s, LOW, LOWC, r=.045))
        R.dress(ship, NARROW, [(12.6, 13.93), (24.47, 25.9)], LOW, LOWC)
    for k, (r, l) in enumerate((("reactor", "cooler"), ("long_drive", "shield"), ("engines", "tanks"), ("scanner", "air_plant"))):
        for use, sg in ((r, 1), (l, -1)):
            R.unit(ship, use, (sg*3.28, y(15.25+2.75*k), LOW), (-sg, 0, 0), 2.1, 1.95, 1.0)
    R.fuses(ship, (2.2, y(HOLD)-.075, -2.0), (0, -1, 0))
    R.extinguisher(ship, (1.2, y(HOLD)-.064, LOW+.55), (0, -1, 0))
    for k, s in enumerate((17.5, 22.5)):
        R.lamp(ship, f"light_engine_{k+1}", (0, y(s), LOWC), 3.2, 12.0, 13, width=.12)
    # the engineer's desk
    ship.term("term_engine_panel", (-2.2, y(HOLD)-.32, -2.1), "engineer", (0, -1, 0))
    f = R.panel_frame((-2.2, y(HOLD)-.05, LOW), (0, -1, 0))
    ins.join(P.box(1.5, .035, .48, "composite", .008, (0, .76, .24)), f).join(P.box(1.52, .02, .02, V.TITAN, .004, (0, .76, .485)), f)
    for x in (-.68, .68):
        ins.join(P.slab([(0, 0), (0, -.34), (.40, 0)][::-1], -.012, .012, V.TITAN).moved(np.array([[0, 0, 1, x], [0, 1, 0, .742], [1, 0, 0, 0], [0, 0, 0, 1.0]])), f)
    ins.join(P.box(1.4, .80, .06, V.COMP, .012, (0, 1.40, .03)), f)
    ins.join(P.box(.30, .10, .24, DARK, .006, (-2.2, y(HOLD)-.15, -2.0)))
    R.screen(ship, "screen_engine", (-2.2, y(HOLD)-.215, -2.0), .72, .42, 0)
    for x in (-.55, .55):
        for k, z in enumerate((1.16, 1.38, 1.60)):
            ins.join(R.gauge(.07, 50-40*k+30*np.sign(x)).at(x, z, .06), f)
    ins.join(R.lights(8, .05).at(0, 1.70, .06), f).join(R.switches(8), chain(f, T(-.25, .778, .20), rot("x", -90), rot("z", 90)))
    ins.join(R.mug().turned("z", 200).at(-1.65, y(HOLD)-.26, LOW+.778))
    ins.join(M.bench_seat(True).at(-2.2, y(HOLD)-1.2, LOW))
    ship.solid((-2.2, y(HOLD)-1.25, LOW+.4), (.6, .7, .8), kind="furniture")
    ship.seat("seat_engineer", (-2.2, y(HOLD)-1.2, LOW+.52), (-2.2, y(HOLD)-1.15, LOW+1.25), "engineer")

    # ---- hold: four files of crates, two high, with a road down the middle
    n = 16
    for sx in (-4.25, -2.85, 2.85, 4.25):
        for e in (-.68, .68):
            ins.join(P.box(.05, 22.8, .010, V.LINEP, 0, (sx+e, y(38), LOW+.003)))
        for k in range(n):
            for z in (0, 1.17):
                ship.crate_slot((sx, y(27.4+1.41*k), LOW+z))
    if detail() < 1:
        posts = [26.7+1.41*k for k in range(0, n+1, 2)]
        for s in posts:
            for sg in (1, -1):
                ins.join(P.box(2.9, .05, .010, V.LINEP, 0, (sg*3.55, y(s), LOW+.0045)))
                ins.join(R.hoop(WIDE, s, LOW, LOWC, r=.05, sides=(sg,)))
                for x in (.70,):                                         # lashing points let into the deck
                    ins.join(P.lathe([(.075, 0), (.070, .012), (.052, .012), (.045, .004), (0, .004)], V.TITAN, 12).at(sg*3.55+x, y(s)+.12, LOW)).join(P.rod((sg*3.55+x-.045, y(s)+.12, LOW+.010), (sg*3.55+x+.045, y(s)+.12, LOW+.010), .008, STEEL, 8))
        for a, b in zip(posts, posts[1:]):
            R.dress(ship, WIDE, [(a, b)], LOW, LOWC, rail=1.05, soft=False)
            for sg in (1, -1):
                ins.join(R.on_wall(V.grip(b-a-.35, V.ORANGE, .020, .028), WIDE, (a+b)/2, LOW+1.95, sg < 0, .14, .012))
        R.dress(ship, WIDE, [(26.05, 26.66), (49.3, 49.95)], LOW, LOWC, rail=1.05, soft=False)
        M.crane(ship, 1.9, y(26.3), y(49.7), y(46.5), LOWC)
        for x in (-.55, .55):
            ins.join(R.cables([(x, y(HOLD)+.05, LOWC-.03), (x, y(LOBBY)-.05, LOWC-.03)], 4, .018, .05, every=2.0))
    for k, s in enumerate((29.5, 35, 41, 46.5)):
        R.lamp(ship, f"light_hold_{k+1}", (0, y(s), LOWC), 3.0, 5.0, 11, width=.14)
    ship.term("term_cargo", (1.75, y(LOBBY)-.12, -2.1), "cargo", (0, -1, 0))
    ins.join(R.status(.44, .52), R.panel_frame((1.75, y(LOBBY)-.062, -2.1), (0, -1, 0)))

    # ---- boarding lobby: ramp ahead, a stair each side
    rise, r0, r1 = UP-LOW, 51.0, 55.2
    ang = math.degrees(math.atan2(rise, r1-r0))
    for sg in (1, -1):
        ins.join(P.steps(rise, r1-r0, 1.2, 14, "grate", V.COMP, False).at(sg*2.5, y(r0), LOW))
        for k in range(14) if fine() else ():
            ins.join(P.box(1.19, .03, .037, V.LINEP, .004, (sg*2.5, y(r0)+.30*k+.012, LOW+.2*(k+1)-.0175)))
        L = math.hypot(rise, r1-r0)
        nrm = np.array([0, -math.sin(math.radians(ang)), math.cos(math.radians(ang))])
        ship.solid(tuple(np.array([sg*2.5, y((r0+r1)/2), (UP+LOW)/2])-nrm*.06), (1.24, L, .12), rot("x", ang), "ramp")
        if detail() < 2:
            for e in (-1, 1):                                           # hand rails on the strings
                x, slope = sg*2.5+e*.62, rise/(r1-r0)
                ins.join(P.tube([(x, y(r0)-.18, LOW), (x, y(r0)-.18, LOW+.92), (x, y(r0)+.05, LOW+.95), (x, y(r1)-.12, UP+.86)], .021, V.ORANGE, 12, .10))
                for t in (.02, .34, .67, .97):
                    z = LOW+rise*t
                    ins.join(P.rod((x, y(r0)+(r1-r0)*t, z-.05), (x, y(r0)+(r1-r0)*t, z+.05*slope+.90), .016, V.ORANGE, 12))
        g = sg*(RAMP[2]+.08)                                            # guard rails beside the ramp opening
        ins.join(M.railing([(g, y(56.3), LOW+1.0), (g, y(62.35), LOW+1.0), (0, y(62.35), LOW+1.0)], LOW))
        ship.solid((g, y(59.3), LOW+.5), (.05, 6.0, 1.0), kind="rail")
        for s in (57.3, 59.3, 61.3):                                    # fold-down benches
            ins.join(M.jump_bench(1.62), R.panel_frame((sg*3.40, y(s), LOW), (-sg, 0, 0)))
        ship.solid((sg*3.18, y(59.3), LOW+.25), (.44, 5.7, .5), kind="furniture")
        if fine():
            for s in (50.6, 53.2, 55.9, 58.3, 60.3, 62.4):
                ins.join(R.hoop(NARROW, s, LOW, LOWC, r=.045, sides=(sg,)))
            R.dress(ship, NARROW, [(50.68, 53.1), (53.3, 55.8)], LOW, LOWC, sides=(sg,), rail=.9, soft=False, hard=R.SHELL)
            R.dress(ship, NARROW, [(56.0, 58.2), (58.4, 60.2), (60.4, 62.3)], LOW, LOWC, sides=(sg,), rail=1.10, low=False, bar=False, mat=M.PIPE)
    ship.solid((0, y(62.35), LOW+.5), (3.2, .05, 1.0), kind="rail")
    M.lobby_things(ship, HULL, y, LOW, LOBBY)
    ship.wells = [((sg*2.5-.64, -.9, -y(55.2)), (sg*2.5+.64, -.9, -y(51.1))) for sg in (1, -1)]                   # see R.sort_rooms
    f = R.panel_frame((0, y(FRONT)-.05, -1.65), (0, -1, 0))             # the ship's name on a framed board
    ins.join(P.ring(P.rounded(2.44, .54, .05), P.rounded(2.36, .46, .03), 0, .045, V.TITAN), f).join(P.slab(P.rounded(2.38, .48, .03), .014, .030, V.PALE), f)
    ins.join(R.raised(K.letters("MERIDIAN", .22, pal(V.INK, .5)), .006).at(-.18, .04, .029), f).join(R.raised(K.letters("12", .22, V.REDP), .006).at(.92, .04, .029), f).join(P.box(2.30, .05, .006, V.REDP, 0, (0, -.17, .031)), f)
    ship.term("term_ramp", (-1.7, y(LOBBY)+.12, -2.1), "doors", (0, 1, 0))
    ins.join(R.switch_box(.20, .30), R.panel_frame((-1.7, y(LOBBY)+.062, -2.1), (0, 1, 0)))
    R.extinguisher(ship, (1.75, y(LOBBY)+.064, LOW+.55), (0, 1, 0))
    for k, s in enumerate((53, 59)):
        R.lamp(ship, f"light_lobby_{k+1}", (0, y(s), LOWC), 3.4, 6.5, 11, width=.14)


# ---------------------------------------------------------------- upper deck
def windows(ship, skin, s0, s1):
    """Cuts the windows between s0 and s1 and returns the holes for the lining. Far off they are only panes on the skin."""
    got, e = [], .035
    for s in WINDOWS:
        if not s0 < s < s1:
            continue
        for port, (a, b) in ((False, WQ), (True, (1-WQ[1], 1-WQ[0]))):
            hole = (s-WW/2, s+WW/2, a, b)
            got.append(hole)
            o, tall, mid = ship.outside, (b-a)*HULL.perimeter(s), (a+b)/2
            if not fine():
                o.join(HULL.skin([hole[0], hole[1]], [a, b], "glass", None, out=.02))
                continue
            skin.cut(*hole)
            for out, flip in ((-.03, 0), (-.05, 1)):
                g = HULL.skin([hole[0], hole[1]], [a, mid, b], "glass", None, out=out)
                o.join(g.flipped() if flip else g)
            o.join(HULL.jamb(*hole, .135, V.TITAN, .3))
            o.join(V.lay(P.ring(P.rounded(WW+2*e, tall+2*e, .10, 6), P.rounded(WW-.03, tall-.03, .07, 6), -.004, .014, V.TITAN), HULL, s, mid, .003))
            z0, z1 = (HULL.point(s, q, -.14)[2] for q in (a, b))
            ship.inside.join(R.on_wall(V.sliced(P.ring(P.rounded(WW+.10, z1-z0+.12, .11, 5), P.rounded(WW-.03, z1-z0-.02, .07, 5), -.02, .028, R.SHELL), 9, .2), HULL, s, (z0+z1)/2, port))
    return got


def trim(ship, a, b, mat=V.REDP):
    """Red line under the windows."""
    n = max(1, round((b-a)/3.0))
    for k in range(n):
        p, q = a+(b-a)*k/n, a+(b-a)*(k+1)/n
        for port in (False, True):
            z = HULL.point((p+q)/2, WQ[0])[2]-.13
            ship.inside.join(R.on_wall(V.sliced(P.slab([(-(q-p)/2, -.022), ((q-p)/2, -.022), ((q-p)/2, .022), (-(q-p)/2, .022)], 0, .010, mat), 1.0, .1), HULL, (p+q)/2, z, port, .14, .002))


def upper(ship, skin):
    ins = ship.inside
    def room(name, label, a, b, hoops, **k):
        R.room(ship, HULL, name, label, a, b, UP, UPC, 1, holes=windows(ship, skin, a, b), **{"floor_mat": "deck", "ceil_mat": "lining", **k})
        for s in hoops if fine() else ():
            ins.join(R.hoop(HULL, s, UP, UPC, r=.045))
    room("bar", "Bar", BAR, WASH, (18.25, 19.55, 22.15, 23.6))
    ship.data["rooms"][-1].update(min=[-5.65, UP, -y(WASH)], max=[5.65, UPC, -y(BAR)])       # as far as a head can go under the curve of the wall
    room("washrooms", "Washrooms", WASH, CABIN, ())
    ship.data["rooms"][-1].update(min=[-1.3, UP, -y(CABIN)], max=[1.3, UPC, -y(WASH)])       # the passage: the two rooms beside it have their own names
    room("cabin", "Passenger cabin", CABIN, HALL, [ROWS[k]+.49 for k in range(1, 17, 3)])
    room("crew", "Crew quarters", CREW, COCKPIT, ())
    R.partition(ship, HULL, BAR, UP, UPC, clad=(0, 0))
    R.partition(ship, HULL, WASH, UP, UPC, [slide_door("door_bar", ("bar", "washrooms"), w=1.3)], clad=(1, 0))
    R.partition(ship, HULL, CABIN, UP, UPC, [slide_door("door_wash", ("washrooms", "cabin"), w=1.3)], clad=(0, 1))
    R.partition(ship, HULL, HALL, UP, UPC, [slide_door("door_cabin_left", ("cabin", "hall"), x=-1.5, w=1.2, airtight=True, slide=1),
                                            slide_door("door_cabin_right", ("cabin", "hall"), x=1.5, w=1.2, airtight=True, slide=-1)], mats=("composite", "lining"), tone=(R.HARD, R.SHELL))
    R.partition(ship, HULL, CREW, UP, UPC, [slide_door("door_crew", ("hall", "crew"), w=1.0, airtight=True)], mats=("lining", "composite"), tone=(R.SHELL, R.HARD))
    for a, b in ((BAR+.1, 20.42), (CABIN+.1, HALL-.1), (HALL+.1, CREW-.1)):
        trim(ship, a, b)
    cabin(ship)
    washrooms(ship)
    bar(ship)
    hall(ship, skin)
    crew(ship)


def cabin(ship):
    """Nine across, two aisles, lockers along the walls and bags overhead."""
    ins = ship.inside
    row = M.seat_row((-.6, 0, .6))
    for k, s in enumerate(ROWS):
        for j, x in enumerate((-3.0, 0, 3.0)):
            ins.join(row, T(x, y(s), UP))
            ship.solid((x, y(s)-.13, UP+.5), (1.84, .46, 1.0), kind="furniture")
            for i, dx in enumerate((-.6, 0, .6)):
                ship.seat(f"seat_{k+1}{'ABCDEFGHJ'[j*3+i]}", (x+dx, y(s), UP+.50), (x+dx, y(s)+.05, UP+1.22), "passenger")
    for x in [a+b for a in (-3.0, 0, 3.0) for b in (-.6, 0, .6)]:       # the rails the seats stand on
        ins.join(P.box(.09, ROWS[-1]-ROWS[0]+.9, .012, V.TITAN, 0, (x, y((ROWS[0]+ROWS[-1])/2)-.05, UP+.002)))
    a, b = CABIN+.2, HALL-.2
    mid, length = y((a+b)/2), b-a
    for sg in (1, -1):
        # lockers from the aisle seats out to the wall
        x0, top = 4.2, UP+.42
        xs = (x0, 9) if sg > 0 else (-9, -x0)
        ins.join(rooms.floor(HULL, a, b, top, .11, "composite", True, xs=xs, step=1.2)).join(P.box(.06, length, .035, V.TITAN, .008, (sg*(x0+.02), mid, top-.010)))
        ins.join(P.box(.02, length, .40, V.COMP, 0, (sg*(x0+.03), mid, UP+.205))).join(P.box(.10, length, .06, BLACK, 0, (sg*(x0+.06), mid, UP+.03)))
        n = 19
        for k in range(n):
            f = R.panel_frame((sg*(x0+.02), y(a)+length*(k+.5)/n, UP+.235), (-sg, 0, 0))
            ins.join(R.plate(length/n-.016, .31, R.HARD, .016, .02, 0), f)
            if fine():
                ins.join(V.grip(.14, V.ORANGE, .007, .026).at(0, .08, .016), f)
        for s in (a, b):
            ins.join(R.cross_wall(HULL, s, sg*(x0+.02), sg*9, UP, top, .03, .12))
        ship.solid((sg*4.75, mid, UP+.21), (1.1, length, .42), kind="furniture")
        # bins: a rounded box along the ceiling with a door for every row
        o = [(2.50, UPC), (2.47, UPC-.10), (2.47, UPC-.24), (2.50, UPC-.31), (2.58, UPC-.355), (3.55, UPC-.355), (3.66, UPC-.32), (3.72, UPC-.22), (3.72, UPC)]
        g = P.slab(o, -length/2, length/2, "lining").moved(np.array([[1, 0, 0, 0], [0, 0, 1, mid], [0, 1, 0, 0], [0, 0, 0, 1.0]]))
        ins.join(g if sg > 0 else g.mirrored())
        ins.join(P.rod((sg*2.40, y(CABIN)+.05, UPC-.30), (sg*2.40, y(HALL)-.05, UPC-.30), .017, V.ORANGE, 14))
        for q, e in ((y(CABIN)+.05, -90), (y(HALL)-.05, 90)):
            ins.join(F.flange(.017, V.TITAN).turned("x", e).at(sg*2.40, q, UPC-.30))
        for k in range(n):
            q = y(a)+length*(k+.5)/n
            f = R.panel_frame((sg*2.47, q, UPC-.17), (-sg, 0, 0))
            ins.join(R.plate(length/n-.02, .17, R.SHELL, .012, .03, 0), f).join(P.box(.16, .03, .014, V.ORANGE, .004, (0, -.045, .014)), f)
            ins.join(P.box(.10, .03, .06, V.TITAN, .004, (sg*2.435, q-length/n/2, UPC-.30))) if k else None
        if fine():
            for s in ROWS:                                              # reading lamps and air for each seat
                c = chain(T(sg*3.0, y(s)+.12, UPC-.355), rot("x", 180))
                ins.join(P.box(1.5, .13, .014, R.SHELL, .004, (0, 0, .007)), c)
                for x in (-.6, 0, .6):
                    ins.join(P.lathe([(.034, .014), (.026, .022), (0, .018)], [V.TITAN, "lightwarm"], 12).at(x-.05, 0, 0), c)
                    ins.join(P.lathe([(.030, .014), (.018, .028), (0, .020)], [DARK, BLACK], 12).at(x+.05, 0, 0), c)
        for x in (1.02, 2.0):
            ins.join(P.box(.05, length, .010, V.LINEP, 0, (sg*x, mid, UP+.003)))
    for k, s in enumerate((30, 35.6, 41.2, 46.8)):                      # a strip over each aisle, one real light between them
        for x in (-1.5, 1.5):
            ins.join(P.box(.22, 4.9, .03, V.TITAN, .008, (x, y(s), UPC-.015))).join(P.box(.15, 4.8, .010, "light", .003, (x, y(s), UPC-.033)))
        ship.lamp(f"light_cabin_{k+1}", (0, y(s), UPC-.15), "#EEF3FF", 6.0, 11)
    R.screen(ship, "screen_cabin", (0, y(HALL)-.15, 1.15), 1.6, .8, 0)
    ins.join(P.box(1.0, .06, .5, V.TITAN, .01, (0, y(HALL)-.075, 1.15)))


def washrooms(ship):
    """Two each side of a passage: two basins at the hull, two stalls against the forward wall."""
    ins = ship.inside
    for sg, side in ((1, "right"), (-1, "left")):
        name = f"wash_{side}"
        R.side_wall(ship, HULL, sg*1.3, WASH+.05, CABIN-.05, UP, UPC, [(f"door_{name}", 25.6, .9, 2.0, ("washrooms", name))], clad=False)
        ship.room(name, "Washroom", (min(sg*1.4, sg*5.93), y(WASH), UP), (max(sg*1.4, sg*5.93), y(CABIN), UPC), 1)
        ship.data["rooms"].insert(0, ship.data["rooms"].pop())      # first, because it stands inside another room
        back = sg*5.62
        for s in (25.40, 26.56):
            f = R.panel_frame((back, y(s), UP), (-sg, 0, 0))
            ins.join(R.cabinet(1.14, .88, .56, [(1, 2, "door")], R.SHELL, "bare", bowl=0), f)
            ins.join(P.upright(R.mirror(.62, .60), R.lean(lambda q, z: at_wall(q, z, sg, .003)[:3, 3], s, .75, .64, .64), .65, .63, .35, R.SHELL))
            if fine():
                ins.join(P.lathe([(.030, 0), (.033, .01), (.033, .09), (.014, .105), (.014, .125), (0, .128)], pal("#3E6E6A", .3), 20).moved(R.UPRIGHT).at(.34, .88, .16), f)
        ship.solid((sg*5.34, y(25.98), UP+.45), (.62, 2.36, .9), kind="furniture")
        ship.term(f"term_wash_{side}", (sg*5.0, y(26.0), UP+.9), "wash", (-sg, 0, 0))
        front, x0, w = 26.32, 1.40, 1.02
        for k in range(3):                                              # stall sides, on feet, under a head rail
            x = sg*(x0+.03+w*k) if k else None
            if x is None:
                continue
            ins.join(P.box(.030, CABIN-.05-front, 1.75, R.SHELL, .006, (x, y((front+CABIN-.05)/2), UP+1.03))).join(P.box(.04, .04, 2.0, V.TITAN, .006, (x, y(front)+.02, UP+1.0)))
            ship.solid((x, y((front+CABIN-.05)/2), UP+1.0), (.05, CABIN-.05-front, 2.0))
        ins.join(P.box(2*w+.06, .045, .05, V.TITAN, .008, (sg*(x0+w), y(front)+.02, UP+2.02)))
        for k in range(2):
            c = sg*(x0+.03+w*(k+.5))
            ins.join(R.toilet().turned("z", 180).at(c, y(CABIN)-.062, UP))
            ship.solid((c, y(CABIN)-.36, UP+.22), (.42, .62, .44), kind="furniture")
            h = c+sg*(w/2-.05)                                          # folding door, parked open against the side
            for j in (0, 1):
                ins.join(P.box(.022, .42, 1.72, R.SHELL, .006, (h-sg*.030*j, y(front)+.26, UP+1.03)))
                ins.join(P.cyl(.007, 2.01, STEEL, 10).at(h-sg*.030*j, y(front)+.034, UP)) if j == 0 else None
            ins.join(V.grip(.14, V.ORANGE, .007, .03).turned("z", 90).moved(R.panel_frame((h-sg*.041, y(front)+.42, UP+1.05), (-sg, 0, 0))))
            if fine():                                                  # paper on its roll, a flush plate
                f = R.panel_frame((c, y(CABIN)-.052, UP), (0, -1, 0))
                ins.join(R.plate(.24, .16, V.TITAN, .010, .02).at(0, 1.08, 0), f).join(P.cyl(.035, .010, "lightgreen", 20).at(-.05, 1.08, .010), f).join(P.cyl(.024, .010, STEEL, 20).at(.06, 1.08, .010), f)
                g = R.panel_frame((c+sg*(-w/2+.018 if k else -w/2-.084), y(CABIN)-.42, UP+.72), (sg, 0, 0))
                ins.join(P.lathe([(.0065, -.05), (.052, -.05), (.055, -.047), (.055, .047), (.052, .05), (.0065, .05), (.0065, -.05)], V.PALE, 24).turned("y", 90).at(0, 0, .075), g).join(V.grip(.13, STEEL, .007, .075), g)
        if fine():                                                      # pale walls, towels, a bin
            g = R.panel_frame((0, y(WASH)+.052, UP), (0, 1, 0))
            for k in range(3):
                for z, h in ((.52, .90), (1.52, 1.02)):
                    ins.join(R.plate(1.16, h, R.SHELL).at(sg*(2.0+1.2*k), z, 0), g)
            g = R.panel_frame((0, y(CABIN)-.052, UP), (0, -1, 0))
            for k in range(3):
                ins.join(R.plate(.98, 1.95, R.SHELL, .008).at(-sg*(1.92+1.02*k), 1.05, 0), g)
            g = R.panel_frame((sg*3.2, y(WASH)+.066, UP), (0, 1, 0))
            ins.join(R.towel(.34).at(0, 1.25, 0), g).join(R.towel(.34, .42, V.PALE).at(.62, 1.25, 0), g)
            ins.join(P.lathe([(.13, 0), (.135, .01), (.135, .46), (.128, .47), (.09, .48), (.085, .47), (0, .47)], [V.TITAN]*5+[BLACK], 28).at(sg*4.35, y(WASH)+.22, UP))
        R.lamp(ship, f"light_wash_{side}", (sg*2.9, y(25.6), UPC), 1.0, 2.8, 5)
    if fine():                                                          # the passage
        for sg in (1, -1):
            g = R.panel_frame((sg*1.255, y(26.75), UP), (-sg, 0, 0))
            ins.join(R.plate(1.1, .85).at(0, .52, 0), g).join(R.quilt(1.1, 1.2).at(0, 1.62, 0), g)
    R.lamp(ship, "light_wash_passage", (0, y(26), UPC), 1.6, 2.2, 5)


def bar(ship):
    """A long counter, stools bolted to the deck, benches at the windows."""
    ins = ship.inside
    f = R.panel_frame((0, y(19.48), UP), (0, -1, 0))                    # the barman's side
    ins.join(R.cabinet(6.4, 1.02, .58, [(1, 8, "door"), (.28, 8, "drawer")], top=None), f)
    ins.join(P.slab(P.rounded(6.64, .80, .10, 6), 1.022, 1.062, "composite").at(0, y(19.22), UP)).join(P.ring(P.rounded(6.66, .82, .11, 6), P.rounded(6.63, .79, .095, 6), 1.016, 1.068, V.TITAN).at(0, y(19.22), UP))
    g = R.panel_frame((0, y(19.49), UP), (0, 1, 0))                     # the drinkers' side: red quilt, lit from under the top
    for k in range(4):
        ins.join(R.quilt(1.56, .72, M.PIPE, .24, .035).at(-2.4+1.6*k, .60, 0), g)
        ins.join(P.box(.035, .80, .04, V.TITAN, .006, (-3.2+1.6*k, .60, .02)), g)
    ins.join(P.box(.035, .80, .04, V.TITAN, .006, (3.2, .60, .02)), g).join(P.box(6.4, .018, .03, "lightwarm", 0, (0, .998, .025)), g).join(P.box(6.42, .022, .05, V.TITAN, .004, (0, .978, .025)), g)
    ins.join(P.rod((-3.2, .17, .16), (3.2, .17, .16), .022, V.ORANGE, 16), g)        # foot rail
    for x in np.linspace(-3.1, 3.1, 6):
        ins.join(P.tube([(x, .10, 0), (x, .10, .16), (x, .15, .16)], .012, V.TITAN, 10, .03), g).join(F.flange(.012, V.TITAN).at(x, .10, 0), g)
    ship.solid((0, y(19.2), UP+.53), (6.6, .74, 1.06), kind="furniture")
    h = R.panel_frame((0, y(BAR)+.05, UP), (0, 1, 0))                   # shelves of bottles behind
    ins.join(R.cabinet(6.0, .92, .44, [(1, 6, "door")], top="bare", bowl=1.4), h)
    ins.join(P.box(6.0, 1.10, .012, pal("#8E9294", .12, 1), 0, (0, 1.52, .006)), h).join(P.ring(P.rounded(6.08, 1.18, .03), P.rounded(5.98, 1.08, .02), 0, .024, V.TITAN).at(0, 1.52, 0), h)
    ship.solid((0, y(17.78), UP+.9), (6.0, .46, 1.8), kind="furniture")
    ship.term("term_bar", (0, y(19.6), UP+1.05), "kitchen", (0, 1, 0))
    rng = np.random.default_rng(12)
    for z in (1.24, 1.68):
        for x in (-1.5, 1.5):
            ins.join(R.shelf(2.92, .20), h @ T(x, z, .012))
        ins.join(P.box(5.8, .012, .012, "lightwarm", 0, (0, z-.026, .19)), h)
        for x in np.arange(-2.80, 2.85, .34) if fine() else ():
            if abs(x) < .12:
                continue
            i = rng.integers(6)
            if i == 5:
                ins.join(M.glass().moved(R.UPRIGHT), h @ T(x, z, .11))
            else:
                ins.join(M.bottle(rng.uniform(.22, .33), ("#7A2A20", "#C79A45", "#CFCBC2", "#3D5A4E", "#4F565A")[i], ("#CFCBC2", "#1B1A1A", "#D9B52F")[rng.integers(3)]).moved(R.UPRIGHT), h @ T(x, z, .10+rng.uniform(-.015, .015)))
    ins.join(M.coffee_machine().turned("z", 180).at(-2.0, y(17.80), UP+.92)) if fine() else None
    if fine():
        ins.join(M.beer_taps().turned("z", 180).turned("z", 180).at(1.9, y(19.24), UP+1.064))
        for k in range(5):
            ins.join(M.glass().at(.75+.085*k, y(17.74)+.08*(k % 2), UP+.92))
        ins.join(P.slab(P.rounded(.34, .24, .03), 0, .02, "wood").at(-.5, y(17.80), UP+.92)).join(R.kettle().at(-1.1, y(17.80), UP+.92))
    for x in np.linspace(-2.5, 2.5, 5):
        ins.join(M.stool().at(x, y(20.12), UP))
        ship.solid((x, y(20.12), UP+.38), (.34, .34, .76), kind="furniture")
    for sg in (1, -1):
        for s in (21.55, 23.35):
            ins.join(M.table(1.1, .74).at(sg*4.76, y(s), UP))
            ship.solid((sg*4.76, y(s), UP+.4), (1.1, .74, .76), kind="furniture")
        ins.join(M.bench(4.0, .54, .36), R.panel_frame((sg*5.88, y(22.45), UP), (-sg, 0, 0)))
        ins.join(rooms.floor(HULL, 20.45, 24.45, UP+.90, .11, V.TITAN, True, xs=(5.86, 9) if sg > 0 else (-9, -5.86)))         # sill behind the bench
        for s in (20.45, 24.45):
            ins.join(R.cross_wall(HULL, s, sg*5.85, sg*9, UP, UP+.90, .03, .12))
        ship.solid((sg*5.64, y(22.45), UP+.25), (.66, 4.0, .5), kind="furniture")
        R.dress(ship, HULL, [(BAR+.06, 20.4)], UP, UPC, sides=(sg,), rail=.80, high=False, soft=False)
    R.lamp(ship, "light_bar_aft", (0, y(20.0), UPC), 4.5, 4.5, 8, across=True, width=.16, color="#FFE2B8")
    R.lamp(ship, "light_bar", (0, y(22.6), UPC), 2.4, 4.0, 8, width=.16)


def hall(ship, skin):
    """Stair hall, over the lobby: two stairwells with rails, and the purser's desk."""
    ins = ship.inside
    a, b, w0, w1 = 51.1, 55.2, 1.86, 3.14
    for sg in (1, -1):
        xs = (0, 9) if sg > 0 else (-9, 0)
        hole = (a, b, w0, w1) if sg > 0 else (a, b, -w1, -w0)
        ins.join(rooms.floor(HULL, HALL, CREW, UP, .11, "deck", True, hole, xs=xs))
        ins.join(rooms.floor(HULL, HALL-.35, CREW+.35, UP-.02, .11, "darkmetal", True, hole, step=1.7, xs=xs))      # a second skin, so nothing shows through the joints of the deck
        X0, X1 = (0, 5.9) if sg > 0 else (-5.9, 0)
        rooms.sheet(ship, (X0, y(HALL)), (X1, y(CREW)), UP-.06, .12, "floor", ((hole[2], y(a)), (hole[3], y(b))))
        ins.join(M.railing([(sg*(w0-.06), y(b), UP+1.0), (sg*(w0-.06), y(a)-.06, UP+1.0), (sg*(w1+.06), y(a)-.06, UP+1.0), (sg*(w1+.06), y(b), UP+1.0)], UP))
        for x in (w0-.06, w1+.06):
            ship.solid((sg*x, y((a+b)/2), UP+.5), (.05, b-a, 1.0), kind="rail")
        ship.solid((sg*2.5, y(a)-.06, UP+.5), (w1-w0, .05, 1.0), kind="rail")
        for x in (w0, w1):
            ins.join(P.box(.02, b-a+.02, .42, V.TITAN, 0, (sg*x, y((a+b)/2), UP-.205)))
        for s in (a, b):
            ins.join(P.box(w1-w0, .02, .42, V.TITAN, 0, (sg*2.5, y(s), UP-.205)))
        ins.join(P.box(w1-w0, .06, .012, V.LINEP, 0, (sg*2.5, y(b)+.05, UP+.004)))
        if fine():
            R.dress(ship, HULL, [(HALL+.06, 51.95), (52.15, 54.55), (54.75, CREW-.06)], UP, UPC, sides=(sg,), rail=.80, high=False, soft=False)
            for s in (52.05, 54.65):
                ins.join(R.hoop(HULL, s, UP, UPC, r=.045, sides=(sg,)))
    ins.join(rooms.floor(HULL, HALL, CREW, UPC, .11, "lining", False))
    ins.join(R.lining(HULL, HALL, CREW, UP, UPC, .14, "lining", holes=windows(ship, skin, HALL, CREW)))
    # The hull leans in, so one box as high as the hall would stand a metre inside its lower half.
    for k, (low, high) in enumerate(((5.42, 4.95), (5.38, 4.89), (5.32, 4.82))):
        for sg in (1, -1):
            ship.solid((sg*low, y(HALL+1.25+2.5*k), UP+.45), (.3, 2.5, .9))
            ship.solid((sg*high, y(HALL+1.25+2.5*k), (UP+.9+UPC)/2), (.3, 2.5, UPC-UP-.9))
    ship.room("hall", "Stair hall", (-5.2, y(HALL), UP), (5.2, y(CREW), UPC), 1)
    for k, s in enumerate((52, 56)):
        R.lamp(ship, f"light_hall_{k+1}", (0, y(s), UPC), 2.0, 6.0, 11, width=.16)
    M.hall_things(ship, HULL, y, UP, UPC, HALL, CREW)
    # the purser's desk: a counter for passengers on the forward side, drawers on the other
    c = y(52.6)
    ins.join(R.cabinet(1.2, 1.0, .46, [(1, 2, "door"), (.35, 2, "drawer")]), R.panel_frame((0, c+.24, UP), (0, -1, 0)))
    ins.join(P.slab(P.rounded(1.32, .64, .09, 6), 1.0, 1.036, "composite").at(0, c, UP)).join(P.ring(P.rounded(1.34, .66, .10, 6), P.rounded(1.31, .63, .085, 6), .994, 1.042, V.TITAN).at(0, c, UP))
    f = R.panel_frame((0, c+.242, UP), (0, 1, 0))
    ins.join(R.quilt(1.14, .56, M.PIPE, .22, .03).at(0, .58, 0), f).join(P.box(1.18, .014, .025, "lightwarm", 0, (0, .97, .02)), f).join(R.plate(1.14, .18, R.HARD).at(0, .18, 0), f)
    if fine():
        ins.join(R.status(.30, .18).moved(chain(T(-.32, c-.05, UP+1.05), rot("z", 180), rot("x", 60)))).join(P.box(.26, .16, .06, DARK, .01, (-.32, c-.05, UP+1.066)))
        ins.join(P.lathe([(.055, 0), (.055, .008), (.045, .030), (.020, .050), (.006, .054), (.006, .066), (0, .068)], [BLACK]+[V.BRONZE]*5, 24).at(.42, c+.18, UP+1.038))            # desk bell
        ins.join(P.tube([(.46, c-.20, UP+1.04), (.46, c-.20, UP+1.30), (.34, c-.10, UP+1.42)], .010, STEEL, 12, .06)).join(P.lathe([(.034, 0), (.034, .012), (.010, .020)], V.TITAN, 20).at(.46, c-.20, UP+1.037))
        ins.join(P.lathe([(.055, 0), (.062, .010), (.045, .060), (.014, .085), (0, .088)], [V.ORANGE]*4, 24).join(P.cyl(.050, .004, "lightwarm", 20).at(0, 0, -.002)).moved(chain(T(.33, c-.09, UP+1.36), rot("x", -14))))
        ins.join(R.mug().turned("z", 130).at(.12, c-.16, UP+1.037))
    ship.solid((0, y(52.6), UP+.5), (1.3, .6, 1.04), kind="furniture")
    ship.term("term_purser", (0, y(52.95), UP+1.05), "passengers", (0, 1, 0))


def crew(ship):
    """Four bunks to port in a built-in block, suits, a table and a kitchen to starboard."""
    ins = ship.inside
    x, face, H = -4.15, -3.72, UPC-UP
    for k, s in enumerate((58.9, 61.6)):
        ins.join(R.cabinet(2.06, .40, .80, [(1, 3, "drawer")]), R.panel_frame((x-.41, y(s), UP), (1, 0, 0)))
        for j, z in enumerate((UP+.45, UP+1.45)):
            ins.join(R.bunk(2.0, (.80, .62)[j], pal(("#7A2A20", "#3C4650")[j], .95), 3+k*2+j).at((x, -4.04)[j], y(s), z))      # the hull leans in over the upper one
            ins.join(P.tube([(x+.40, y(s)-.42, z), (x+.40, y(s)-.42, z+.24), (x+.40, y(s)+.90, z+.24), (x+.40, y(s)+.90, z)], .013, V.TITAN, 12, .05)).join(P.rod((x+.40, y(s)-.42, z+.13), (x+.40, y(s)+.90, z+.13), .008, V.TITAN, 10))
            f = at_wall(s-.55, z+.42, -1) if j else R.panel_frame((x-.408, y(s)+.55, z+.50), (1, 0, 0))
            ins.join(R.plate(.13, .09, R.SHELL, .012, .02), f).join(P.box(.09, .04, .008, "lightwarm", 0, (0, 0, .013)), f)
        ins.join(P.box(.02, 2.04, 1.00, "composite", 0, (x-.42, y(s), UP+.90))).join(P.box(.02, 2.04, H-2.02, V.COMP, 0, (face-.05, y(s), (UP+2.02+UPC)/2)))
        ins.join(P.box(.80, 2.04, .02, "composite", 0, (x-.02, y(s), UP+2.02)))
        for g in (-.51, .51):
            ins.join(R.front(.98, H-2.08), R.panel_frame((face-.04, y(s)+g, (UP+2.02+UPC)/2), (1, 0, 0)))
        for dy in (-1.045, 1.045):
            ins.join(R.cross_wall(HULL, s+dy, face, -9, UP, UPC, .05, .12)).join(P.box(.03, .066, H, V.TITAN, .006, (face+.005, y(s)+dy, (UP+UPC)/2)))
        ins.join(F.ladder(1.62, .34, V.ORANGE).turned("z", 90).at(face+.045, y(s)-.72, UP))
        for t in (-.17, .17):
            ins.join(P.tube([(face+.045, y(s)-.72+t, UP+1.56), (x+.40, y(s)-.72+t, UP+1.56), (x+.40, y(s)-.72+t, UP+1.42)], .013, V.ORANGE, 10, .02))
        ship.solid((x-.1, y(s), UP+1.0), (1.05, 2.1, 2.0), kind="furniture")
        ship.term(f"term_bunk_{1 if s < 60 else 2}", (x+.45, y(s), UP+.6), "bunk", (1, 0, 0))
    ship.solid((-4.4, y(60.25), UP+1.3), (1.36, .62, 2.6))
    ins.join(R.cabinet(.56, H-.01, .30, [(1, 1, "door"), (1, 1, "door")]), R.panel_frame((face-.33, y(60.25), UP), (1, 0, 0)))           # cupboard between the bunks
    # suits, boxed in between two walls so that nothing shows behind them
    for s in (58.2, 58.86):
        R.suit_locker(ship, (4.25, y(s), UP), (-1, 0, 0), .62, 1.85, .5, s > 58.5)
    for s in (57.86, 59.20):
        ins.join(R.cross_wall(HULL, s, 3.74, 9, UP, UPC, .05, .12))
    ins.join(P.box(.04, 1.30, H-1.86, V.COMP, .006, (3.80, y(58.53), (UP+1.86+UPC)/2))).join(R.front(1.24, H-1.92), R.panel_frame((3.778, y(58.53), (UP+1.86+UPC)/2), (-1, 0, 0)))
    ship.term("term_suit", (3.7, y(58.5), .3), "suit", (-1, 0, 0))
    # kitchen
    f = R.panel_frame((4.70, y(61.75), UP), (-1, 0, 0))
    ins.join(R.cabinet(2.6, .94, .66, [(1, 4, "door"), (.30, 4, "drawer")], top="bare", bowl=.55), f)
    ins.join(rooms.floor(HULL, 60.45, 63.05, UP+.94, .11, "bare", True, xs=(4.69, 9)))
    ins.join(R.cross_wall(HULL, 60.45, 4.68, 9, UP, UP+.94, .03, .12))
    ship.solid((4.42, y(61.75), UP+.47), (.80, 2.62, .94), kind="furniture")
    f2 = R.panel_frame((4.30, y(61.75), UP+1.52), (-1, 0, 0))
    ins.join(R.cabinet(2.5, .52, .34, [(1, 4, "door")], foot=0), f2)
    for s in (60.50, 63.00):
        ins.join(R.cross_wall(HULL, s, 3.99, 9, UP+1.52, UP+2.04, .03, .12))
    if fine():
        ins.join(P.box(2.2, .012, .03, "lightcool", 0, (0, -.010, .28)), f2)
        ins.join(R.on_wall(R.bent_plate(2.5, .50, R.SHELL), HULL, 61.75, UP+1.22, False))
        ins.join(R.hob(.56, .40).turned("x", -90).at(-.55, .94, .36), f).join(R.kettle().moved(R.UPRIGHT).turned("y", 150).at(1.12, .94, .34), f)
        for k, m in enumerate((V.REDP, V.PALE, V.REDP, V.PALE)):
            ins.join(R.mug(m).moved(R.UPRIGHT).turned("y", 40+40*k).at(-.02-.105*(k % 2), .94, .14+.11*(k//2)), f)
        ins.join(R.first_aid(.36, .28), at_wall(59.85, .35, 1, .01))
        R.dress(ship, HULL, [(59.28, 60.40)], UP, UPC, sides=(1,), rail=.80, high=False, soft=False)
    ins.join(M.table(.86, 1.36).at(1.9, y(61.4), UP))
    ship.solid((1.9, y(61.4), UP+.4), (.86, 1.36, .76), kind="furniture")
    for dy in (-.98, .98):
        ins.join(M.stool(.46).at(1.9, y(61.4)+dy, UP))
    ship.term("term_galley", (4.0, y(61.6), UP+.95), "kitchen", (-1, 0, 0))
    R.lamp(ship, "light_crew", (0, y(60.5), UPC), 2.4, 4.5, 8, width=.14)


# ---------------------------------------------------------------- cockpit
def cockpit(ship, skin):
    ins = ship.inside
    a, step, b = COCKPIT, 64.9, DASH
    R.partition(ship, HULL, a, UP, UPC, [slide_door("door_cockpit", ("crew", "cockpit"), w=.95, airtight=True)])
    top = max(HULL.point(a, q, -.14)[2] for q in np.linspace(.3, .7, 41))-.01                 # the wall goes on up to the skin, over the crew room's ceiling
    ins.join(rooms.wall(HULL, a, UPC-.02, top, .08, "composite", forward=True, rows=1))
    ship.solid((0, y(a), (UPC+top)/2), (6.0, .1, top-UPC), kind="wall")
    ship.room("cockpit", "Cockpit", (-3.0, y(a), UP), (3.0, y(b), UPC), 1)
    ins.join(rooms.floor(HULL, a, step, UP, .08, "deck")).join(rooms.floor(HULL, step, b, FLIGHT, .08, "deck"))
    rooms.sheet(ship, (-5, y(a)), (5, y(step)), UP-.06, .12)
    rooms.sheet(ship, (-5, y(step)), (5, y(b)), FLIGHT-.06, .12)
    ins.join(rooms.wall(HULL, step, UP, FLIGHT, .08, "composite", forward=False, rows=1))
    for sg in (-1, 1):
        for k in range(2):
            ins.join(R.plate(1.55, .30), R.panel_frame((sg*(1.65+1.62*k), y(step), (UP+FLIGHT)/2), (0, -1, 0)))
    ins.join(P.box(8.6, .05, .025, V.TITAN, .006, (0, y(step)+.02, FLIGHT))).join(P.box(1.4, .055, .030, V.LINEP, .006, (0, y(step)+.02, FLIGHT)))
    ins.join(P.box(1.4, .36, .185, "composite", .01, (0, y(step)-.18, UP+.0925))).join(P.box(1.38, .34, .015, "grate", .003, (0, y(step)-.18, UP+.1925))).join(P.box(1.41, .04, .022, V.LINEP, .004, (0, y(step)-.345, UP+.190)))
    ship.solid((0, y(step)-.18, UP+.1), (1.4, .36, .2), kind="floor")
    ins.join(rooms.floor(HULL, b-.1, CANOPY[1]-.01, -.25, .08, "composite", step=.5))         # shelf under the front glass
    R.nose_wall(ship, HULL, CANOPY[1]-.02, -.3, .06)
    s = HULL.lines(.5, (CANOPY[0],), a, b)
    qa, qb = Q(67, UP-.45), Q(67, UP-.45, True)
    back = [v for v in s if v <= CANOPY[0]]
    ins.join(HULL.skin(back, list(np.linspace(qa, qb, 61)), "composite", None, out=-.14).flipped())
    front = [v for v in s if v >= CANOPY[0]]
    for q0, q1 in ((qa, CANOPY[2]), (CANOPY[3], qb)):
        ins.join(HULL.skin(front, list(np.linspace(q0, q1, 20)), "composite", None, out=-.14).flipped())
        q = CANOPY[2] if q0 == qa else CANOPY[3]                        # sill between wall and glass
        v = [HULL.point(k, q, o) for k in front for o in (-.02, -.15)]
        f = [(i*2, i*2+1, i*2+3, i*2+2) for i in range(len(front)-1)]
        ins.join(Mesh().add(v, f+[k[::-1] for k in f], V.TITAN))
    ring = [HULL.point(CANOPY[0], q, -.12) for q in np.linspace(CANOPY[2], CANOPY[3], 60)]
    ins.join(P.tube(ring, .08, V.TITAN, 16))
    R.side_solids(ship, HULL, a, b, UP, 1.0, .14, 1.6)
    rooms.partition(ship, HULL, b, FLIGHT-.4, .40, mats=("composite", "composite"))
    for k, z in ((64.75, UP), (66.1, FLIGHT)):
        n = 61 if fine() else 13
        ins.join(P.tube([HULL.point(k, q, -.175) for q in np.linspace(Q(k, z), Q(k, z, True), n)], .042, V.TITAN, 12))
    if fine():
        for port in (False, True):
            for t0, t1, z in ((63.6, 64.68, UP), (64.95, 66.02, FLIGHT), (66.18, 67.5, FLIGHT)):
                ins.join(R.on_wall(R.bent_plate(t1-t0-.06, .72), HULL, (t0+t1)/2, z+.44, port, .15, .004, True)).join(R.on_wall(R.quilt(t1-t0-.06, .95), HULL, (t0+t1)/2, z+1.34, port, .15, .004, True))
            for t0, t1 in ((67.75, 69.1), (69.2, 70.5)):
                ins.join(R.on_wall(R.bent_plate(t1-t0-.06, .52), HULL, (t0+t1)/2, FLIGHT+.34, port, .15, .004, True))

    # one pilot, dead centre and well forward
    ys, up = y(68.9), .74
    ins.join(R.console(.54, .80, up).at(0, ys-.04, FLIGHT))
    ins.join(R.tub_seat().at(0, ys, FLIGHT+up-.006))
    for sg in (-1, 1):                                                  # panels round the plinth
        ins.join(R.plate(.70, up-.12), R.panel_frame((sg*.271, ys-.04, FLIGHT+up/2), (sg, 0, 0))).join(R.plate(.46, up-.12), R.panel_frame((0, ys-.04+sg*.401, FLIGHT+up/2), (0, sg, 0)))
    ship.solid((0, ys-.1, FLIGHT+.45), (.6, .95, .9), kind="furniture")
    ship.seat("seat_pilot", (0, ys, FLIGHT+up+.36), (0, ys+.02, FLIGHT+up+1.12), "pilot")
    R.cockpit_controls(ship, 0, ys, FLIGHT+up-.12, .39)
    DZ, d = .80, y(70.38)                                               # the dash rises with the seat
    m = R.dash(ship, d, y(b)-.05, 3.6, DZ, .70, 11)
    for x in (-1.62, -.62, .62, 1.62):                                  # its legs
        ins.join(P.box(.05, .50, .50, V.TITAN, .008, (x, d+.44, FLIGHT+.25)))
    ship.solid((0, d+.45, FLIGHT+.35), (3.6, .8, .7), kind="furniture")
    for name, x, w, h in (("screen_main", 0, .80, .40), ("screen_map", -.96, .69, .414), ("screen_load", .96, .69, .414)):
        R.screen(ship, name, (x, d+.065, DZ-.34), w, h, 11)             # clear of the cowl above and of the panel behind
        ins.join(R.lights(5, .035).at(x, -.030, .002), m)
    for k, (x, z, use) in enumerate(((-.508, -.17, "gear"), (-.508, -.27, "lights"), (.508, -.17, "mode"), (.508, -.27, "panels"))):
        ins.join(R.key(use.upper(), ("lightgreen", "lightgreen", "lightamber", V.ORANGE)[k]).at(x, z, .002), m)
        ship.term(f"term_{use}", (x, d+.10, DZ-.05+z), use, (0, -1, 0), 1.6)
    for x, t in ((-.51, 30), (.51, -50), (-1.55, 60), (1.55, -10)):
        ins.join(R.gauge(.062, t).at(x, -.39 if abs(x) < 1 else -.20, .002), m)
    for sg in (-1, 1):
        ins.join(R.gauge(.062, 20*sg).at(sg*1.55, -.38, .002), m).join(R.switches(7).turned("z", 90).at(sg*1.05, -.58, .002), m)
    ins.join(R.switches(9).turned("z", 90).at(0, -.61, .002), m)
    R.pedals(ship, 0, d+.26, FLIGHT+.42, .14, .10)
    # navigator to port, scanner to starboard, a step behind
    for sg, role, name in ((-1, "navigator", "seat_navigator"), (1, "scanner", "seat_scanner")):
        x, yy = sg*1.75, y(67.0)
        ins.join(M.bench_seat(True).at(x, yy, FLIGHT))
        ship.solid((x, yy-.05, FLIGHT+.4), (.6, .65, .8), kind="furniture")
        ship.seat(name, (x, yy, FLIGHT+.52), (x, yy+.05, FLIGHT+1.25), role)
        f = R.panel_frame((x, yy+1.28, FLIGHT), (0, -1, 0))
        for e in (-.50, .50):                                           # desk on two pedestals, knees between them
            ins.join(R.cabinet(.28, .70, .44, [(1, 1, "drawer"), (1, 1, "drawer")]).at(e, 0, 0), f)
        ins.join(P.box(1.34, .035, .56, "composite", .010, (0, .717, .27)), f).join(P.box(1.33, .026, .02, V.TITAN, .005, (0, .717, .552)), f).join(P.box(.74, .55, .02, V.COMP, 0, (0, .42, .02)), f)
        ins.join(R.plate(1.24, .56), R.panel_frame((x, yy+1.281, FLIGHT+.38), (0, 1, 0)))
        ship.solid((x, yy+1.02, FLIGHT+.4), (1.34, .54, .8), kind="furniture")
        R.screen(ship, f"screen_{role}", (x, yy+.96, FLIGHT+1.03), .70, .40, 14)
        ins.join(P.box(.10, .10, .26, V.TITAN, .01, (x, yy+1.06, FLIGHT+.85))).join(P.box(.34, .24, .02, V.TITAN, .006, (x, yy+1.06, FLIGHT+.745)))
        ins.join(R.status(.24, .17).moved(chain(f, T(-.50*sg, .775, .22), rot("x", -35)))).join(P.box(.22, .10, .10, DARK, .01, (-.50*sg, .775, .19)), f)
        if fine():                                                      # keys under the screen
            c = chain(f, T(0, .735, .44), rot("x", -82))
            ins.join(P.box(.46, .15, .018, DARK, .006, (0, 0, .009)), c)
            for i in range(12):
                for j in range(4):
                    ins.join(P.box(.026, .024, .008, V.ORANGE if i == 11 and j == 0 else R.HARD, 0, (-.198+.036*i, -.050+.033*j, .021)), c)
            ins.join(R.mug(V.PALE).turned("z", 90*sg).at(x+.45*sg, yy+.86, FLIGHT+.735))
    R.extinguisher(ship, (1.0, y(a)+.064, UP+.50), (0, 1, 0))
    if fine():
        for sg in (1, -1):
            ins.join(R.pull(HULL.point(69.0, CANOPY[2] if sg > 0 else CANOPY[3], -.02), "y", (-sg, 0, 0), .4))
            z = lambda k: HULL.point(k, .5, -.14)[2]-.06
            ins.join(R.cables([(sg*.5, y(k), z(k)) for k in (a+.05, 64.3, 65.0, 65.8, 66.6, 67.5)], 4, .018, .05, ends=(1, 0)))
    R.lamp(ship, "light_cockpit", (0, y(65.42), HULL.point(65.42, .5, -.14)[2]-.02), 1.1, 7.0, 10, width=.10)
    R.glow(ship, "light_dash", (-1.6, d-.006, DZ-.045), (1.6, d-.006, DZ-.045), (0, -.38, .45), 3, 4)
    R.rail_glow(ship, HULL, CANOPY, 67.8, 70.2, -.16, .5, 5, 5)
