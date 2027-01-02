"""Halloran Volt Arc 44: a 19 m one-seat racer. One big rocket with a person lying in front of it."""
import functools
import numpy as np
from shipkit import Atlas, Hull, Ship, T, chain, detail, fine, fittings as F, parts as K, prims as P, rooms, rot
from shipkit.mats import BLACK, DARK, STEEL, pal
from . import volt as V, fitout as R

LENGTH, ORIGIN, GROUND = 19.0, 8.6, -1.98
FLOOR, CEIL = -.78, 1.28
TAIL, BAY, CABIN, COCKPIT, DASH = 1.7, 4.1, 6.9, 11.4, 15.0            # where the bulkheads are
y = lambda s: s-ORIGIN

HULL = Hull([(TAIL, 1.04, -.80, 1.20, .2, 2, 2), (3.2, 1.28, -.93, 1.36, .12, 2.3, 3.2), (5, 1.36, -.95, 1.42, 0, 2.5, 7),
             (7.6, 1.27, -.95, 1.42, -.05, 2.5, 8), (9.8, 1.24, -.95, 1.42, -.1, 2.45, 8), (12.1, 1.26, -.95, 1.41, -.18, 2.25, 8), (13.2, 1.08, -.93, 1.27, -.2, 2.1, 5),
             (14.4, .88, -.89, .88, -.25, 2.05, 3.6), (15.9, .64, -.83, .22, -.31, 2, 2.9), (17.2, .39, -.75, -.10, -.42, 2, 2.3),
             (18.5, .13, -.64, -.38, -.51, 2, 2)], ORIGIN, round_nose=.14)
Q = HULL.q_at

DOOR = (9.35, 10.25, Q(9.8, FLOOR), Q(9.8, 1.235))
CANOPY = (12.0, 16.0, Q(13.4, .36), Q(13.4, .36, True))
SPINE = (4.3, 9.0, .462, .538)
WING = V.Blade([(0, y(9.4), y(2.7), .22), (.42, y(8.7), y(2.6), .20), (.9, y(7.0), y(2.55), .17), (4.4, y(3.5), y(2.2), .05)], (1.0, -.35), -2)
STRAKE = [(8.6, 1.46), (10.4, 1.41), (12.4, 1.36), (14.2, .92)]           # its outer edge: s, x
FIN = V.Blade([(0, y(4.6), y(2.35), .12), (1.28, y(2.75), y(1.75), .04)], (.62, .95), 60)
PANELS = [(1.05, 2.45, .34, .74), (2.6, 4.0, .30, .70)]
LIFT_X, LIFT_S = .936, (ORIGIN-3.42, ORIGIN+3.42)


SEAMS = [2.7, 4.35, 5.9, 7.45, 9.05, 10.6, 11.55, 13.2, 14.05]
PATCH = (10.52, 11.42, -.29, .61)


@functools.cache
def paint():
    at = Atlas(3072, 2048, V.WHITE, rough=.45, seed=44)
    at.px_per_m = 100
    hull = V.region_for(at, HULL, 100, LENGTH)
    V.picture(hull, HULL, SEAMS, 16.3, PATCH)
    V.livery(HULL, 16.3, PATCH, tail=4.6)
    star, left, uv = V.wing_uv(at, WING, 100, y(2.0), y(9.5))
    for reg, sg in ((star, 1), (left, -1)):
        V.paint_blade(reg, [sg*u for u in (0, .5, 1.6, 2.5, 3.4, 4.4)], np.linspace(y(2), y(9.5), 6), [V.outline(WING, *p, sg) for p in PANELS])
    fs, fl, fi, fuv = V.fin_uv(at, FIN, 100, y(1.7), y(4.7))
    for reg in (fs, fl, fi):
        V.paint_blade(reg, [reg.a[0]+(reg.a[1]-reg.a[0])*t for t in (0, .4, .7, 1)], (0, .22, .65, 1.1, 1.28))
    return at, hull, uv, fuv


def build():
    ship = Ship("arc_44", "Halloran Volt", LENGTH, GROUND, flies=("wings", "vtol"))
    ship.atlas, reg, wing_uv, fin_uv = paint()
    skin = V.Skin(ship, HULL, reg, .30, 96, SEAMS, V.ROWS)
    inside(ship, skin)
    outside(ship, skin, wing_uv, fin_uv)
    skin.close()
    R.weave(ship)
    return ship


def outside(ship, skin, wing_uv, fin_uv):
    out = ship.outside
    # the engine
    out.join(V.nozzle(1.0, 2.5, .3).moved(chain(T(0, y(0), .2), V.AFT)))
    ship.engine("engine_main", (0, y(0), .2), (0, -1, 0), 1.0)
    V.tail_end(ship, HULL, TAIL, .2, 1.0, 2.5)

    skin.glass(skin.cut(*CANOPY), (14.2,), .02)
    hole = skin.cut(*SPINE)
    out.join(HULL.jamb(*hole, .09, DARK)).join(HULL.skin(list(np.linspace(hole[0], hole[1], 6)), list(np.linspace(hole[2], hole[3], 5)), "darkmetal", None, out=-.09))
    if detail() < 2:                                                    # the open spine: fuel, power and coolant lines
        for x, m, r in ((-.17, V.ORANGE, .022), (-.09, STEEL, .03), (0, V.ORANGE, .022), (.09, V.BRONZE, .03), (.17, V.ORANGE, .022)):
            out.join(V.pipe([(x, y(SPINE[0]), 1.375), (x, y(SPINE[1]), 1.375)], r, m))
        for s in np.arange(4.8, 9, .8):                                 # saddles over them
            out.join(P.box(.44, .06, .014, V.TITAN, .004, (0, y(s), 1.411)))
            for x in (-.215, -.13, -.045, .045, .13, .215):
                out.join(P.box(.016, .06, .08, V.TITAN, .004, (x, y(s), 1.37)))
                out.join(V.bolts([(x, y(s), 1.418)], .008, .006))
        skin.frame(SPINE, .025)
    for a, b in ((4.5, 5.7), (5.8, 7.2), (7.3, 8.5)):
        for q0, q1 in ((.392, .412), (.588, .608)):
            skin.vent(skin.cut(a, b, q0, q1), .05, 9)

    # legs: nose leg folds forward under the dash, main legs fold aft and in, where the hull is deep enough for a wheel
    nose_s, main_s = ORIGIN+5.89, ORIGIN-4.18
    qn = V.q_below(HULL, 15.0, .29)
    for sg, side in ((1, "right"), (-1, "left")):
        hole = skin.cut(14.25, 15.98, *((0, qn) if sg > 0 else (1-qn, 1)))
        skin.cover(f"gear_door_nose_{side}", hole, "gear", 95, "high" if sg > 0 else "low", 0, .35, step=.07)
        q = sorted((V.q_below(HULL, 3.6, sg*.68), Q(3.6, -.62, sg < 0)))
        hole = skin.cut(2.65, 4.72, *q)
        skin.well(hole, .75, top=-.03)
        skin.cover(f"gear_door_{side}", hole, "gear", 80, "high" if sg > 0 else "low", 0, .35, step=.07)
        leg = ship.part(f"gear_{side}", (sg*1.092, y(main_s), -.52))
        leg.join(P.gear_leg(-GROUND-.52, 1, .27, .17, .055, .21))
        V.fold(ship, leg, (-sg*.232, -1.16, .16), .36)
        ship.foot(f"gear_{side}", (sg*1.092, y(main_s), GROUND))
    skin.well((14.25, 15.98, 0, qn), .5, top=-.385)
    skin.well((14.25, 15.98, 1-qn, 1), .5, top=-.385)
    leg = ship.part("gear_nose", (0, y(nose_s), -.52))
    leg.join(P.gear_leg(-GROUND-.52, 2, .22, .11, .05, .24))
    ship.moves(leg, "gear", turn=-86, axis="x", start=.3, end=1, rest=1)
    ship.foot("gear_nose", (0, y(nose_s), GROUND))

    # lift engines behind flush covers
    for i, s in enumerate(LIFT_S):
        for sg, side in ((1, "right"), (-1, "left")):
            q = sorted((V.q_below(HULL, s, sg*(LIFT_X-.25)), V.q_below(HULL, s, sg*min(LIFT_X+.25, HULL.params(s)[0]*.985))))
            hole = skin.cut(s-.27, s+.27, *q)
            skin.well(hole, .7, top=-.20)                               # a bay for the whole engine, up inside the casing over it
            end = "aft" if i == 0 else "fore"
            skin.cover(f"lift_cover_{'aft' if i == 0 else 'fore'}_{side}", hole, "lift", 100, end, step=.07)
            if detail() < 2:
                out.join(V.lift_engine(.2, .62).at(sg*LIFT_X, y(s), -.87))
            ship.engine(f"engine_lift_{'aft' if i == 0 else 'fore'}_{side}", (sg*LIFT_X, y(s), -.9), (0, 0, -1), .2, "lift", bay="lift")

    # wings, fins, chines
    def wing(sg, side, flip):
        uv = wing_uv(sg)
        for u0, u1 in ((0, .9), (4.2, 4.4)):                            # the flap starts at the wing's kink
            out.join(flip(WING.piece(u0, u1, 0, 1, uv=uv)))
        out.join(flip(V.fixed(WING, .9, 4.2, [(.9, 2.3, .8), (2.3, 4.2, .8)], uv)))
        V.control(ship, f"flap_{side}", f"flap_{side}", WING, sg, flip, .9, 2.3, .8, -26, uv)
        V.control(ship, f"flap_{side}_tip", f"flap_{side}", WING, sg, flip, 2.3, 4.2, .8, -26, uv)
        for k, p in enumerate(PANELS):
            V.heat_panel(ship, f"panel_{side}_{k+1}", WING, sg, flip, *p, uv, big=.8, ribs=12, text=None if k else "31")
        out.join(flip(WING.lines((.95, 2.52, 4.1), ((.9, 4.2, .8),), skip=PANELS)))
        out.join(flip(WING.say("NO STEP", 3.2, .755, .05, V.LINEP, sg)))
        tip = WING.at(4.4, .5)
        out.join(flip(V.tip_pod(.095, 1.9).at(tip[0], tip[1], tip[2])))
        ship.engine(f"engine_tip_up_{side}", (sg*tip[0], tip[1], tip[2]+.1), (0, 0, 1), .05, "small")
        ship.engine(f"engine_tip_down_{side}", (sg*tip[0], tip[1], tip[2]-.1), (0, 0, -1), .05, "small")
        for a, b in ((8.6, DOOR[0]), DOOR[:2], (DOOR[1], 14.1)):
            bit = V.strake(HULL, STRAKE, a+.01, b-.01, -.35, tips=(a == 8.6, b == 14.1))
            if sg > 0 and a == DOOR[0]:                                 # this length swings out with the door
                door = next(p for p in ship.parts if p.name == "door_entry")
                door.join(bit.at(*[-c for c in door.pivot]))
            else:
                out.join(flip(bit))
        f = fin_uv(sg)
        paint_ = (V.INKP, V.INKP)
        out.join(flip(FIN.piece(0, .22, .72, 1, paint_, f))).join(flip(V.fixed(FIN, .27, 1.28, [(.22, 1.28, .72)], f, paint_)))
        V.control(ship, f"rudder_{side}", f"rudder_{side}", FIN, sg, flip, .22, 1.28, .72, 25*sg, f, mats=paint_)
        out.join(flip(FIN.lines((.22, .66), ((.22, 1.28, .72),), (.4,), sides=(-1, 1))))
        out.join(flip(FIN.say("31", .60, .42, .34, V.PALE, sg, -1, along="y")))
        lamp = "lightgreen" if sg > 0 else "lightred"
        if detail() < 2:
            out.join(flip(P.nav_light(lamp, .035).turned("x", -90).at(tip[0], tip[1]+.93, tip[2])))
        ship.lamp(f"light_nav_{side}", (sg*(tip[0]+.1), tip[1]+.9, tip[2]), "#54F08A" if sg > 0 else "#FF3A26", .4, 4, "nav")
    V.both(ship, wing)

    V.jets(skin, "nose_side", 16.75, .27, r=.045)
    V.jets(skin, "nose_up", 16.75, .42, r=.045)
    V.jets(skin, "nose_down", 16.75, .13, r=.045)
    V.jets(skin, "tail_side", 2.3, .27)
    V.belly_camera(ship, (0, y(11.0), -.97))
    ship.lamp("light_landing", (0, y(16.6), -.80), "#FFF4E0", 6, 80, "landing", (0, .8, -.6))
    # names and numbers
    skin.number("31", PATCH)
    for port in (False, True):
        skin.say("HALLORAN VOLT", 12.85, .03, port, .19, V.PALE)
        skin.say("ARC 44", 7.2, .02, port, .34, V.PALE)
        skin.say("RESCUE", 14.7, .055, port, .055, V.LINEP)
        V.hatch(skin, 5.2, .10, port, .52, .34, "FUEL")
        V.hatch(skin, 14.7, -.14, port, .34, .22, "PULL TO OPEN")
    V.door_outline(skin, DOOR)
    V.button(ship, "door_entry", (HULL.half_width(8.95, -.68)+.155, y(8.95), -.68), (1, 0, 0), V.ORANGE, .14)
    if fine():
        out.join(P.rod((0, y(18.4), -.51), (0, y(19), -.53), .012, STEEL, 12))
        out.join(P.lathe([(.034, 0), (.026, .05), (.012, .09)], V.TITAN, 20).moved(P.between((0, y(18.5), -.513), (0, y(19), -.53))))
        for sg in (1, -1):                                              # lamps in the nose
            out.join(V.lamp_eye(HULL, 16.15, .5+sg*.38))
        V.grab(ship, HULL, 9.12, Q(9.12, .35), .4)
        for s in (5.2, 7.9, 11.7):
            out.join(P.nav_light("lightred" if s < 6 else "light", .03).moved(V.on_hull(HULL, s, .555)))
    V.shapes(ship, HULL, (TAIL, 5, 11.5, 14.5, 18.3))
    ship.shape("nozzle", [(np.cos(a), y(b), .2+np.sin(a)) for a in np.arange(0, 6.28, .785) for b in (0, TAIL)])
    V.blade_shape(ship, WING, "wing")
    V.blade_shape(ship, FIN, "fin")


def side_frame(s, z, sg, back=0.0):
    """On the side wall of a room at height z, looking inboard."""
    return R.panel_frame((sg*(rooms._hw(HULL, s, z, .14)-back), y(s), z), (-sg, 0, 0))


def inside(ship, skin):
    ins = ship.inside
    skin.cut(*DOOR)
    ship.outside.join(HULL.jamb(*DOOR, .14, V.COMP))
    V.airstair(ship, skin, "door_entry", DOOR, FLOOR, GROUND, ("cabin", "outside"))
    legs = [(BAY, 4.86, *sorted((V.q_below(HULL, 4.4, -.9 if p else .9), Q(4.4, -.20, p)))) for p in (False, True)]             # open behind the casings, where the legs swing
    R.room(ship, HULL, "engine_bay", "Engine bay", BAY, CABIN, FLOOR, CEIL, 0, floors=((BAY, 4.85, .72), (4.85, CABIN, 0)), holes=legs)
    port = skin.porthole(8.1, .45, .5, .3, True)
    R.room(ship, HULL, "cabin", "Cabin", CABIN, COCKPIT, FLOOR, CEIL, 0, holes=[DOOR, port])
    ins.join(HULL.jamb(*port, .15, V.COMP)).join(R.porthole_trim(HULL, 8.1, .45, .5, .3, True))
    R.partition(ship, HULL, BAY, FLOOR, CEIL, clad=(0, 0), gaps=((-1.0, .5, .62), (1.0, .5, .62)))      # the legs fold up through here, behind the casings
    R.partition(ship, HULL, CABIN, FLOOR, CEIL, [dict(name="door_bay", x=0, w=.8, h=1.96, cut=(.13, .16), joins=("engine_bay", "cabin"), airtight=True)])
    R.partition(ship, HULL, COCKPIT, FLOOR, CEIL, [dict(name="door_cockpit", x=0, w=.8, h=1.96, cut=(.13, .16), joins=("cabin", "cockpit"), airtight=True)])

    # ---- engine bay: casings over the legs and lift engines, machines on them and forward of them
    for sg in (1, -1):
        R.casing(ship, (sg*1.12, y(4.97), FLOOR), (-sg, 0, 0), 1.62, .82, .48, [(1, 3, "slats")], lambda p: p[1] > y(4.2) and abs(p[0]) < 1.10 and p[2] > FLOOR+.072)
        ship.solid((sg*.9, y(4.96), -.36), (.54, 1.64, .84), kind="furniture")
    top = FLOOR+.82
    R.unit(ship, "engines", (0, y(BAY)+.06, FLOOR), (0, 1, 0), .9, 1.5, .36)
    R.unit(ship, "reactor", (1.06, y(4.75), top), (-1, 0, 0), .8, .82, .36)
    R.unit(ship, "cooler", (-1.06, y(4.75), top), (1, 0, 0), .8, .82, .36)
    R.unit(ship, "long_drive", (1.08, y(6.32), FLOOR), (-1, 0, 0), .9, .80, .4)
    R.unit(ship, "shield", (-1.08, y(6.32), FLOOR), (1, 0, 0), .9, .80, .4)
    R.unit(ship, "tanks", (-1.06, y(6.32), top), (1, 0, 0), .9, .66, .36)
    R.fuses(ship, (rooms._hw(HULL, 6.32, .45, .14), y(6.32), .42), (-1, 0, 0))
    R.lamp(ship, "light_bay", (0, y(5.6), CEIL), 1.6, 1.8)

    # ---- cabin: a bunk, a suit, a kettle and room for one crate
    ins.join(R.cabinet(1.9, .40, .60, [(1, 3, "drawer")]), R.panel_frame((-1.07, y(8.12), FLOOR), (1, 0, 0)))
    ins.join(R.bunk(1.9, .66).at(-.76, y(8.12), -.33))
    ship.solid((-.76, y(8.12), -.5), (.68, 1.92, .56), kind="furniture")
    ship.term("term_bunk", (-.6, y(8.1), -.25), "bunk", (1, 0, 0))
    f = R.panel_frame((1.09, y(7.72), FLOOR), (-1, 0, 0))
    ins.join(R.cabinet(1.35, .89, .43, [(1, 3, "door"), (.36, 3, "drawer")], top="bare", bowl=.0), f)
    ship.solid((.87, y(7.72), FLOOR+.44), (.46, 1.39, .88), kind="furniture")
    ship.term("term_galley", (.7, y(7.6), FLOOR+.95), "kitchen", (-1, 0, 0))
    ins.join(R.hob(.40, .30).turned("x", -90).at(-.44, .89, .22), f)
    ins.join(R.kettle().turned("y", 0).moved(R.UPRIGHT).turned("y", 150).at(.42, .89, .20), f)
    ins.join(R.shelf(1.2, .17), side_frame(7.72, .56, 1))
    for k, m in enumerate((V.REDP, V.PALE, V.REDP, V.PALE)):
        ins.join(R.mug(m).moved(R.UPRIGHT).turned("y", 60+25*k).at(-.40+.13*k, 0, .085), side_frame(7.72, .56, 1))
    for k, m in enumerate(("bare", V.PALE, "bare")):                    # food tins with lids
        ins.join(P.lathe([(.05, 0), (.052, .006), (.052, .13), (.055, .132), (.055, .150), (.050, .154), (0, .155)], [m]*3+[DARK]*3, 28).moved(R.UPRIGHT).at(.22+.13*k, 0, .085), side_frame(7.72, .56, 1))
    R.suit_locker(ship, (1.02, y(8.84), FLOOR), (-1, 0, 0), .62, 1.58, .44)
    ship.term("term_suit", (.62, y(8.86), .2), "suit", (-1, 0, 0))
    ship.crate_slot((-.62, y(9.75), FLOOR), .8)
    ins.join(R.ring_mark(.88, .88).at(-.62, y(9.75), FLOOR))
    R.unit(ship, "air_plant", (-1.04, y(10.85), FLOOR), (1, 0, 0), .8, .85, .38)
    R.unit(ship, "scanner", (-1.02, y(10.85), FLOOR+.85), (1, 0, 0), .8, .72, .34)
    R.lamp(ship, "light_cabin", (0, y(8.4), CEIL), 1.6, 1.6)
    R.lamp(ship, "light_cabin_front", (0, y(10.4), CEIL), .8, 1.2)
    x = rooms._hw(HULL, 10.58, .2, .14)
    ship.term("term_door", (x-.08, y(10.58), .2), "doors", (-1, 0, 0))
    ins.join(R.switch_box(), side_frame(10.58, .2, 1, .020))
    R.extinguisher(ship, (rooms._hw(HULL, 10.82, -.3, .14)-.016, y(10.82), -.52), (-1, 0, 0))
    ins.join(R.first_aid(), side_frame(11.08, .25, 1, .024))
    if detail() < 1:
        for s in (5.75, 7.0, 9.26, 10.36):
            ins.join(R.hoop(HULL, s, FLOOR, CEIL))
        R.dress(ship, HULL, [(BAY+.05, 5.7), (5.8, CABIN-.05)], FLOOR, CEIL, rail=.82, low=False)
        R.dress(ship, HULL, [(7.05, 9.2)], FLOOR, CEIL, rail=.50, sides=(-1,), low=False, skip=[(7.8, 8.4, 0)])
        for a, b, sg in ((7.05, 7.78, -1), (8.42, 9.2, -1)):            # quilts each side of the window
            ins.join(R.on_wall(R.quilt(b-a-.06, 1.28), HULL, (a+b)/2, .42, sg < 0, out=.001))
        R.dress(ship, HULL, [(9.31, 10.31)], FLOOR, CEIL, sides=(-1,))
        R.dress(ship, HULL, [(10.41, 11.35)], FLOOR, CEIL, rail=.85, low=False, sides=(-1,))
        R.dress(ship, HULL, [(10.45, 11.35)], FLOOR, CEIL, rail=.85, sides=(1,))
        ins.join(R.on_wall(R.bent_plate(1.36, .44, V.PALE), HULL, 7.72, .34, False)).join(R.on_wall(R.quilt(2.04, .50), HULL, 8.12, .92, False))
        for x in (-.42, .42):
            ins.join(R.cables([(x, y(BAY)+.05, CEIL-.022), (x, y(CABIN)-.05, CEIL-.022)], 3))
            ins.join(R.cables([(x, y(CABIN)+.05, CEIL-.022), (x, y(COCKPIT)-.05, CEIL-.022)], 3))
        for s, x in ((6.5, .24), (8.9, .24), (9.7, .24), (11.0, -.24)):
            ins.join(R.pull((x, y(s), CEIL), "y", (0, 0, -1), .3))

    cockpit(ship, skin)


def cockpit(ship, skin):
    ins = ship.inside
    a, b = COCKPIT, DASH
    ins.join(rooms.floor(HULL, a, b, FLOOR, .07, "grate", hole=(14.24, b, -.275, .275)))     # the nose leg folds up under the dash
    ship.room("cockpit", "Cockpit", (-.62, y(a), FLOOR), (.62, y(b), CEIL), 0)
    rooms.sheet(ship, (-1.1, y(a)), (1.1, y(b)), FLOOR-.06, .12)
    R.side_solids(ship, HULL, a, b, FLOOR, .3, .14, 1.2)
    # walls from below the floor to the canopy rail, and the roof behind the glass
    s = HULL.lines(.15, (12.0,), a, b)
    for q0, q1 in ((.09, CANOPY[2]), (CANOPY[3], .91)):
        ins.join(HULL.skin(s, list(np.linspace(q0, q1, 19)), "composite", None, out=-.09).flipped())
    ins.join(HULL.skin([a, 12.0], list(np.linspace(CANOPY[2], CANOPY[3], 33)), "composite", None, out=-.09).flipped())
    if fine():
        for sg in (False, True):
            qs = np.linspace(Q(13, FLOOR, sg), CANOPY[3 if sg else 2], 18)
            for t in (12.62, 13.4, 14.2):                               # ribs from the floor to the rail
                ins.join(P.tube([HULL.point(t, q, -.10) for q in qs]+[HULL.point(t, qs[-1], -.015)], .024, V.TITAN, 12))
            for t0, t1 in ((12.70, 13.32), (13.48, 14.12)):
                for z, h in ((-.42, .44), (.05, .36)):
                    ins.join(R.on_wall(R.bent_plate(t1-t0-.06, h) if z < 0 else R.quilt(t1-t0-.06, h), HULL, (t0+t1)/2, z, sg, .09, .003))
    R.partition(ship, HULL, b, FLOOR, .34, clad=(0, 0), gaps=((0, .55, .40),))
    ins.join(rooms.floor(HULL, b-.06, CANOPY[1]-.01, .02, .05, "composite", step=.25))     # shelf under the front glass
    R.nose_wall(ship, HULL, CANOPY[1]-.012, -.02)
    for sg in (1, -1):                                                  # front lift engines, cased beside the way in
        x, s0 = sg*.90, LIFT_S[1]
        case = R.cabinet(.74, .69, .46, [(1, 1, "slats")], top=V.TITAN).moved(R.panel_frame((sg*1.12, y(s0), FLOOR), (-sg, 0, 0)))
        ins.join(R.over_engine(case, FLOOR, sg))
        ship.solid((x, y(s0), -.43), (.52, .74, .70), kind="furniture")
    # one seat, on a plinth so the pilot sees over the nose
    ys, up = y(13.35), .57
    ins.join(R.console(.50, .74, up).at(0, ys-.04, FLOOR))
    ins.join(R.tub_seat().at(0, ys, FLOOR+up))
    ship.solid((0, ys-.1, FLOOR+.45), (.56, .9, .9), kind="furniture")
    ship.seat("seat_pilot", (0, ys, FLOOR+up+.36), (0, ys+.02, FLOOR+up+1.12), "pilot")
    R.cockpit_controls(ship, 0, ys, FLOOR+up-.12, .37)
    # dash: a cowl, one screen, three real gauges
    f = R.dash(ship, y(14.44), y(DASH)-.05, .96, .40, .36, 14)
    R.screen(ship, "screen_main", (0, y(14.535), .165), .50, .28, 14)
    for x, t in ((-.36, 40), (.36, -70)):
        ins.join(R.gauge(.055, t).at(x, -.13, .002), f)
    for name, use, x, mat in (("gear", "gear", -.40, "lightgreen"), ("lights", "lights", -.315, "lightgreen"), ("mode", "mode", .315, "lightamber"), ("panels", "panels", .40, V.ORANGE)):
        ins.join(R.key(name.upper(), mat).at(x, -.275, .002), f)
        ship.term("term_"+name, (x, y(14.57), .06), use, (0, -1, 0), 1.8)
    ins.join(R.lights(5, .035).at(0, -.022, .002), f)
    R.pedals(ship, 0, y(14.62), -.10)
    g = P.box(.60, .75, .41, "composite", .02, (0, y(14.595), FLOOR+.205))     # cover over the nose leg, and a rest for the heels
    g.join(R.plate(.52, .66, V.TITAN, .008, .02).at(0, y(14.59), FLOOR+.41)).join(R.louvre(.36, .18), R.panel_frame((0, y(14.22), FLOOR+.21), (0, -1, 0)))
    v = np.asarray(g.v)                                                 # open below and ahead
    g.f = [f for f in g.f if v[list(f[0])][:, 2].max() > FLOOR+.03 and v[list(f[0])][:, 1].min() < y(14.94)]
    ins.join(g)
    ship.solid((0, y(14.59), FLOOR+.2), (.58, .74, .42), kind="furniture")
    for sg in (1, -1):                                                  # canopy rail handles
        p = HULL.point(13.0, CANOPY[2] if sg > 0 else CANOPY[3], -.02)
        ins.join(R.pull(p, "y", (-sg, 0, 0), .3))
    roof = HULL.point(11.72, .5, -.09)[2]
    R.lamp(ship, "light_cockpit", (0, y(11.72), roof), .34, 1.2, 4, True)
    R.glow(ship, "light_dash", (-.40, y(14.44)-.006, .355), (.40, y(14.44)-.006, .355), (0, -.39, .17), 2.4, 2.6)
    R.rail_glow(ship, HULL, CANOPY, 12.7, 14.1, -.11, .16, 1.8, 3)
