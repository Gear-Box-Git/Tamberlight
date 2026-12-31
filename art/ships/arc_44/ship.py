"""Halloran Volt Arc 44: a 19 m one-seat racer. One big rocket with a person lying in front of it."""
import functools
import numpy as np
from shipkit import Atlas, Hull, Ship, T, chain, detail, fine, prims as P, rooms, rot
from shipkit.mats import BLACK, DARK, STEEL, pal
from . import volt as V

LENGTH, ORIGIN, GROUND = 19.0, 8.6, -1.98
FLOOR, CEIL = -.78, 1.28
TAIL, BAY, CABIN, COCKPIT, DASH = 1.7, 4.1, 6.9, 11.4, 15.0            # where the bulkheads are
y = lambda s: s-ORIGIN

HULL = Hull([(TAIL, 1.04, -.80, 1.20, .2, 2, 2), (3.2, 1.28, -.93, 1.36, .12, 2.3, 3.2), (5, 1.36, -.95, 1.42, 0, 2.5, 7),
             (7.6, 1.27, -.95, 1.42, -.05, 2.5, 8), (9.8, 1.24, -.95, 1.42, -.1, 2.45, 8), (12.1, 1.26, -.95, 1.41, -.18, 2.25, 8), (13.2, 1.08, -.93, 1.27, -.2, 2.1, 5),
             (14.4, .88, -.89, .88, -.25, 2.05, 3.6), (15.9, .64, -.83, .22, -.31, 2, 2.9), (17.2, .39, -.75, -.10, -.42, 2, 2.3),
             (18.5, .13, -.64, -.38, -.51, 2, 2)], ORIGIN, round_nose=.14)
Q = HULL.q_at

DOOR = (9.35, 10.25, Q(9.8, FLOOR), Q(9.8, 1.19))
CANOPY = (12.0, 16.0, Q(13.4, .36), Q(13.4, .36, True))
SPINE = (4.3, 9.0, .462, .538)
WING = V.Blade([(0, y(9.4), y(2.7), .22), (.42, y(8.7), y(2.6), .20), (.9, y(7.0), y(2.55), .17), (4.4, y(3.5), y(2.2), .05)], (1.0, -.35), -2)
STRAKE = [(8.6, 1.46), (10.4, 1.41), (12.4, 1.36), (14.2, .92)]           # its outer edge: s, x
FIN = V.Blade([(0, y(4.6), y(2.35), .12), (1.28, y(2.75), y(1.75), .04)], (.62, .95), 60)
PANELS = [(1.05, 2.45, .34, .74), (2.6, 4.0, .30, .70)]
LIFT_X, LIFT_S = .936, (ORIGIN-3.42, ORIGIN+3.42)


@functools.cache
def paint():
    at = Atlas(4096, 3072, V.INK, rough=.4, seed=44)
    at.px_per_m = 200
    hull = V.region_for(at, HULL, 200, LENGTH)
    V.livery(hull, HULL, [TAIL, 2.7, 4.3, 5.9, 7.4, 9.35, 10.25, 11.6, 13.2, 16.0, LENGTH], 16.3, "31", "HALLORAN VOLT", "ARC 44",
             (10.42, 11.42, -.30, .62), .95, tail=2.6, px=200, name_at=12.75, name_z=.02)
    for port in (False, True):                                          # pale line under the canopy, then a yellow one
        lo = lambda z: [(s, Q(s, z-max(0, s-14)*.16, port)) for s in np.linspace(11.75, 16.05, 24)]
        hull.line(lo(.27), 4, V.LINE)
        hull.rect(8.3, Q(9, -.62, port), 9.2, Q(9, -.56, port), V.LINE) if not port else None
        hull.text("RESCUE", 14.6, Q(14.6, .14, port), 9, V.LINE, turn=port)
        hull.text("STEP", 8.8, Q(8.8, -.45, port), 10, V.LINE, turn=port)
    star, left, under, uv = V.wing_uv(at, WING, 150, y(2.0), y(9.5))
    for reg, sg in ((star, 1), (left, -1), (under, 1)):
        m = lambda u, b, sg=sg: (sg*u, b)
        V.paint_blade(reg, WING, m, (.9, 2.5, 3.95), .035, 150, .80)
        if reg is not under:
            for p in PANELS:
                V.paint_heat(reg, WING, m, *p)
            u, b = WING.local(1.7, .54)
            reg.text("31", sg*u, b, 78, V.WHITE)
        else:
            reg.tiles(0, y(2.0), 4.4, y(9.3), 16, "#262422")
    fs, fl, fi, fuv = V.fin_uv(at, FIN, 150, y(1.7), y(4.7))
    for reg, sg in ((fs, 1), (fl, -1), (fi, 1)):
        m = lambda u, b, sg=sg: (sg*b, u)
        V.paint_blade(reg, FIN, m, (.65, 1.1), .06, 150, .72)
        reg.poly([m(*FIN.local(u, c)) for u, c in ((1.1, .06), (1.28, .06), (1.28, 1), (1.1, 1))], V.RED)
    return at, hull, uv, fuv


def build():
    ship = Ship("arc_44", "Halloran Volt", LENGTH, GROUND, flies=("wings", "vtol"))
    ship.atlas, reg, wing_uv, fin_uv = paint()
    skin = V.Skin(ship, HULL, reg, .32, 56)
    inside(ship, skin)
    outside(ship, skin, wing_uv, fin_uv)
    skin.close()
    return ship


def outside(ship, skin, wing_uv, fin_uv):
    out = ship.outside
    # the engine
    out.join(V.nozzle(1.0, 2.5, .3).moved(chain(T(0, y(0), .2), V.AFT)))
    ship.engine("engine_main", (0, y(0), .2), (0, -1, 0), 1.0)
    ring = [HULL.point(TAIL, q)[::2] for q in np.linspace(0, 1, 49 if fine() else 17)[:-1]]
    out.join(P.slab(ring, 0, .02, "foil").moved(chain(T(0, y(TAIL)+.12, 0), rot("x", 90))))
    out.join(P.tube([HULL.point(TAIL, q) for q in np.linspace(0, 1, 49 if fine() else 17)], .035, V.TITAN, 8))

    skin.glass(skin.cut(*CANOPY), (14.2,), .02)
    skin.vent(skin.cut(*SPINE), .09, 0, "darkmetal")
    if detail() < 2:                                                    # the open spine: fuel, power and coolant lines
        for x, m, r in ((-.17, V.ORANGE, .022), (-.09, STEEL, .03), (0, V.ORANGE, .022), (.09, pal("#8A6A3E", .35, .85), .03), (.17, V.ORANGE, .022)):
            out.join(P.rod((x, y(4.34), 1.375), (x, y(8.96), 1.375), r, m))
        for s in np.arange(4.8, 9, .8):
            out.join(P.box(.5, .07, .05, "bare", .01, (0, y(s), 1.40)))
    for a, b in ((4.5, 5.7), (5.8, 7.2), (7.3, 8.5)):
        for q0, q1 in ((.392, .412), (.588, .608)):
            skin.vent(skin.cut(a, b, q0, q1), .05, 9)

    # legs: nose leg folds forward under the dash, main legs fold aft beside the engine
    nose_s, main_s = ORIGIN+5.89, ORIGIN-4.18
    qn = V.q_below(HULL, 15.0, .24)
    for sg, side in ((1, "right"), (-1, "left")):
        hole = skin.cut(14.25, 15.85, *((0, qn) if sg > 0 else (1-qn, 1)))
        skin.cover(f"gear_door_nose_{side}", hole, "gear", 95, "high" if sg > 0 else "low", 0, .35)
        q = sorted((V.q_below(HULL, 3.6, sg*.80), Q(3.6, -.62, sg < 0)))
        hole = skin.cut(2.65, 4.72, *q)
        skin.well(hole, .55)
        skin.cover(f"gear_door_{side}", hole, "gear", 80, "high" if sg > 0 else "low", 0, .35)
        leg = ship.part(f"gear_{side}", (sg*1.092, y(main_s), -.52))
        leg.join(P.gear_leg(-GROUND-.52, 1, .27, .17, .055))
        ship.moves(leg, "gear", turn=-86, axis="x", start=.3, end=1, rest=1)
        ship.foot(f"gear_{side}", (sg*1.092, y(main_s), GROUND))
    skin.well((14.25, 15.85, 0, qn), .5)
    skin.well((14.25, 15.85, 1-qn, 1), .5)
    leg = ship.part("gear_nose", (0, y(nose_s), -.52))
    leg.join(P.gear_leg(-GROUND-.52, 2, .22, .11, .05, .24))
    ship.moves(leg, "gear", turn=86, axis="x", start=.3, end=1, rest=1)
    ship.foot("gear_nose", (0, y(nose_s), GROUND))

    # lift engines behind flush covers
    for i, s in enumerate(LIFT_S):
        for sg, side in ((1, "right"), (-1, "left")):
            q = sorted((V.q_below(HULL, s, sg*(LIFT_X-.25)), V.q_below(HULL, s, sg*min(LIFT_X+.25, HULL.params(s)[0]*.985))))
            hole = skin.cut(s-.27, s+.27, *q)
            out.join(HULL.jamb(*hole, .06, DARK))
            end = "aft" if i == 0 else "fore"
            skin.cover(f"lift_cover_{'aft' if i == 0 else 'fore'}_{side}", hole, "lift", 100, end)
            if detail() < 2:
                out.join(V.lift_engine(.2, .62).at(sg*LIFT_X, y(s), -.87))
            ship.engine(f"engine_lift_{'aft' if i == 0 else 'fore'}_{side}", (sg*LIFT_X, y(s), -.9), (0, 0, -1), .2, "lift", bay="lift")

    # wings, fins, chines
    def wing(sg, side, flip):
        uv = wing_uv(sg)
        cuts = ((0, .5, 0, 1), (.5, 4.2, 0, .8), (4.2, 4.4, 0, 1))
        for u0, u1, c0, c1 in cuts:
            out.join(flip(WING.piece(u0, u1, c0, c1, uv=uv)))
        V.control(ship, f"flap_{side}", f"flap_{side}", WING, sg, flip, .5, 2.3, .8, -26, uv)
        V.control(ship, f"flap_{side}_tip", f"flap_{side}", WING, sg, flip, 2.3, 4.2, .8, -26, uv)
        for k, p in enumerate(PANELS):
            V.heat_panel(ship, f"panel_{side}_{k+1}", WING, sg, flip, *p, uv)
        tip = WING.at(4.4, .5)
        out.join(flip(V.tip_pod(.095, 1.9).at(tip[0], tip[1], tip[2])))
        ship.engine(f"engine_tip_up_{side}", (sg*tip[0], tip[1], tip[2]+.1), (0, 0, 1), .05, "small")
        ship.engine(f"engine_tip_down_{side}", (sg*tip[0], tip[1], tip[2]-.1), (0, 0, -1), .05, "small")
        for a, b in ((8.6, DOOR[0]), DOOR[:2], (DOOR[1], 14.1)):
            bit = V.strake(HULL, STRAKE, a+.01, b-.01, -.35)
            if sg > 0 and a == DOOR[0]:                                 # this length swings out with the door
                door = next(p for p in ship.parts if p.name == "door_entry")
                door.join(bit.at(*[-c for c in door.pivot]))
            else:
                out.join(flip(bit))
        f = fin_uv(sg)
        out.join(flip(FIN.piece(0, .22, .72, 1, uv=f))).join(flip(FIN.piece(0, 1.28, 0, .72, uv=f)))
        V.control(ship, f"rudder_{side}", f"rudder_{side}", FIN, sg, flip, .22, 1.28, .72, 25*sg, f)
        lamp = "lightgreen" if sg > 0 else "lightred"
        if detail() < 2:
            out.join(flip(P.nav_light(lamp, .035).turned("x", -90).at(tip[0], tip[1]+.9, tip[2])))
        ship.lamp(f"light_nav_{side}", (sg*(tip[0]+.1), tip[1]+.9, tip[2]), "#54F08A" if sg > 0 else "#FF3A26", .4, 4, "nav")
    V.both(ship, wing)

    V.jets(ship, HULL, "nose_side", 16.75, .27)
    V.jets(ship, HULL, "nose_up", 16.75, .42)
    V.jets(ship, HULL, "nose_down", 16.75, .13)
    V.jets(ship, HULL, "tail_side", 2.3, .27)
    V.belly_camera(ship, (0, y(11.0), -.97))
    ship.lamp("light_landing", (0, y(16.6), -.80), "#FFF4E0", 6, 80, "landing", (0, .8, -.6))
    if fine():
        out.join(P.rod((0, y(18.4), -.51), (0, y(19), -.53), .012, STEEL, 8))
        for sg in (1, -1):                                              # lamps in the nose, grab rail by the door
            out.join(P.cyl(.05, .02, "light", 14).moved(V.on_hull(HULL, 16.6, .5+sg*.38)))
        out.join(P.handle(.5, V.ORANGE, .014, .05).moved(V.on_hull(HULL, 9.05, Q(9.05, .35))))
        for s in (5.2, 7.9, 11.7):
            out.join(P.nav_light("lightred" if s < 6 else "light", .03).moved(V.on_hull(HULL, s, .555)))
    V.shapes(ship, HULL, (TAIL, 5, 11.5, 14.5, 18.3))
    ship.shape("nozzle", [(np.cos(a), y(b), .2+np.sin(a)) for a in np.arange(0, 6.28, .785) for b in (0, TAIL)])
    V.blade_shape(ship, WING, "wing")
    V.blade_shape(ship, FIN, "fin")


def inside(ship, skin):
    ins = ship.inside
    skin.cut(*DOOR)
    ship.outside.join(HULL.jamb(*DOOR, .14, V.COMP))
    V.airstair(ship, skin, "door_entry", DOOR, FLOOR, GROUND, ("cabin", "outside"), ext=.55)
    walls = dict(wall_mat="composite", floor_mat="grate", ceil_mat="composite")
    rooms.room(ship, HULL, "engine_bay", "Engine bay", BAY, CABIN, FLOOR, CEIL, 0, **walls)
    port = skin.porthole(8.1, .45, .5, .3, True)
    rooms.room(ship, HULL, "cabin", "Cabin", CABIN, COCKPIT, FLOOR, CEIL, 0, holes=[DOOR, port], **walls)
    ins.join(HULL.jamb(*port, .15, V.COMP))
    V.coves(ship, HULL, BAY, CABIN, FLOOR, CEIL)
    V.coves(ship, HULL, CABIN, COCKPIT, FLOOR, CEIL)
    m2 = ("composite", "composite")
    rooms.partition(ship, HULL, BAY, FLOOR, CEIL, mats=m2)
    rooms.partition(ship, HULL, CABIN, FLOOR, CEIL, [dict(name="door_bay", x=0, w=.8, h=1.96, joins=("engine_bay", "cabin"), airtight=True, frame=V.TITAN)], mats=m2)
    rooms.partition(ship, HULL, COCKPIT, FLOOR, CEIL, [dict(name="door_cockpit", x=0, w=.8, h=1.96, joins=("cabin", "cockpit"), airtight=True, frame=V.TITAN)], mats=m2)

    # ---- engine bay: lift engines each side, parts around them
    for sg in (1, -1):
        ins.join(P.box(.52, 1.64, .06, V.TITAN, .01, (sg*.88, y(4.96), .02)))       # shelf over the leg and lift engine
        ins.join(P.box(.03, 1.64, .80, "foil", 0, (sg*.64, y(4.96), -.38)))
        ship.solid((sg*.9, y(4.96), -.36), (.54, 1.64, .84), kind="furniture")
        for s in (4.2, 5.7):
            ins.join(P.box(.05, .05, .84, V.TITAN, .008, (sg*.64, y(s), -.36)))
        ins.join(P.handle(.4, V.ORANGE, .016, .05).moved(V.panel_frame((sg*.622, y(5.2), -.2), (-sg, 0, 0))))
    V.unit(ship, "engines", (0, y(BAY)+.06, FLOOR+.45), (0, 1, 0), .9, 1.0, .34)
    V.unit(ship, "reactor", (1.06, y(4.75), .05), (-1, 0, 0), .8, .82, .36)
    V.unit(ship, "cooler", (-1.06, y(4.75), .05), (1, 0, 0), .8, .82, .36)
    V.unit(ship, "long_drive", (1.08, y(6.32), FLOOR+.05), (-1, 0, 0), .9, .72, .4)
    V.unit(ship, "shield", (-1.08, y(6.32), FLOOR+.05), (1, 0, 0), .9, .72, .4)
    V.unit(ship, "tanks", (-1.06, y(6.32), .12), (1, 0, 0), .9, .62, .34)
    V.fuses(ship, (1.05, y(6.32), .45), (-1, 0, 0))
    V.lamp(ship, "light_bay", (0, y(5.6), CEIL), 1.6, 1.8)

    # ---- cabin: a bunk, a suit, a kettle and room for one crate
    ins.join(V.bunk(1.9, .66).at(-.76, y(8.12), -.32))
    ins.join(P.box(.62, 1.9, .40, "composite", .01, (-.77, y(8.12), -.58)))
    ship.solid((-.76, y(8.12), -.5), (.68, 1.92, .56), kind="furniture")
    ship.term("term_bunk", (-.6, y(8.1), -.25), "bunk", (1, 0, 0))
    ins.join(P.box(.42, 1.35, .86, "composite", .015, (.87, y(7.72), FLOOR+.43)))
    ins.join(P.box(.46, 1.39, .03, V.TITAN, .006, (.86, y(7.72), FLOOR+.875)))
    ship.solid((.87, y(7.72), FLOOR+.44), (.46, 1.39, .88), kind="furniture")
    ship.term("term_galley", (.7, y(7.6), FLOOR+.95), "kitchen", (-1, 0, 0))
    V.suit_locker(ship, (1.02, y(8.86), FLOOR+.02), (-1, 0, 0), .62, 1.56, .42)
    ship.term("term_suit", (.62, y(8.86), .2), "suit", (-1, 0, 0))
    ship.crate_slot((-.62, y(9.75), FLOOR), .8)
    ins.join(P.box(.86, .86, .012, V.LINEP, 0, (-.62, y(9.75), FLOOR+.004))).join(P.box(.80, .80, .014, "grate", 0, (-.62, y(9.75), FLOOR+.005)))
    V.unit(ship, "air_plant", (-1.04, y(10.85), FLOOR+.05), (1, 0, 0), .8, .8, .36)
    V.unit(ship, "scanner", (-1.02, y(10.85), .12), (1, 0, 0), .8, .7, .32)
    V.lamp(ship, "light_cabin", (0, y(8.4), CEIL), 1.6, 1.6)
    V.lamp(ship, "light_cabin_front", (0, y(10.4), CEIL), .8, 1.2)
    ship.term("term_door", (1.02, y(10.5), .25), "doors", (-1, 0, 0))
    if fine():
        for k in range(3):                                              # drawers, orange tabs
            ins.join(P.box(.015, .40, .74, "composite", .006, (.655, y(7.28+.44*k), FLOOR+.43)))
            ins.join(P.box(.02, .12, .03, V.ORANGE, .006, (.642, y(7.28+.44*k), FLOOR+.70)))
        ins.join(P.lathe([(.075, 0), (.08, .02), (.07, .16), (.03, .19), (.02, .21)], STEEL, 18, True, True).at(.88, y(7.35), FLOOR+.89))
        for s in (7.65, 7.78):
            ins.join(P.lathe([(.035, 0), (.04, .09), (.036, .09), (.032, .01)], V.REDP, 14, True).at(.92, y(s), FLOOR+.89))
        ins.join(P.extinguisher().turned("z", -90).at(1.0, y(10.72), FLOOR+.25))
        ins.join(P.box(.10, .34, .26, V.PALE, .02, (1.0, y(11.05), .25))).join(P.box(.012, .12, .035, V.REDP, 0, (.945, y(11.05), .25))).join(P.box(.012, .035, .12, V.REDP, 0, (.945, y(11.05), .25)))
        ins.join(P.box(.06, .16, .22, DARK, .01, (1.08, y(10.5), .25))).join(P.box(.02, .05, .05, "lightgreen", .004, (1.045, y(10.5), .30)))
        ins.join(P.box(.012, 1.7, .10, pal("#3E3D3B", .95), .02, (-.42, y(8.12), -.14)))     # lee cloth on the bunk
    if detail() < 1:
        for s in (5.75, 7.0, 9.2, 10.4):
            ins.join(V.hoop(HULL, s, FLOOR, CEIL-.02))
        for a, b in ((BAY, CABIN), (CABIN, 9.2), (10.4, COCKPIT)):
            for z in (-.05, 1.0):
                ins.join(V.fasteners(HULL, a, b, z))
        for x in (-.42, .42):
            ins.join(V.cables([(x, y(BAY)+.1, CEIL-.05), (x, y(COCKPIT)-.1, CEIL-.05)], 3, .013, .034, (1, 0, 0)))
        for s, x in ((6.5, .3), (8.9, .3), (10.9, -.3)):
            ins.join(V.pull((x, y(s), CEIL-.01), "y", (0, 0, -1), .3))

    cockpit(ship, skin)


def cockpit(ship, skin):
    ins = ship.inside
    a, b = COCKPIT, DASH
    ins.join(rooms.floor(HULL, a, b, FLOOR, .11, "grate"))
    ship.room("cockpit", "Cockpit", (-1.1, y(a), FLOOR), (1.1, y(b), CEIL), 0)
    rooms.sheet(ship, (-1.1, y(a)), (1.1, y(b)), FLOOR-.06, .12)
    V.side_solids(ship, HULL, a, b, FLOOR, .3, .14, 1.2)
    # walls from the floor to the canopy rail, and the roof behind the glass
    s = HULL.lines(.4, (12.0,), a, b)
    for q0, q1 in ((Q(13, FLOOR), CANOPY[2]), (CANOPY[3], Q(13, FLOOR, True))):
        ins.join(HULL.skin(s, list(np.linspace(q0, q1, 8)), "composite", None, out=-.09).flipped())
    ins.join(HULL.skin([a, 12.0], list(np.linspace(CANOPY[2], CANOPY[3], 15)), "composite", None, out=-.09).flipped())
    rooms.partition(ship, HULL, b, FLOOR, .34, mats=("composite", "composite"))
    ins.join(rooms.floor(HULL, b-.06, CANOPY[1]-.01, .02, .05, "composite", step=.25))     # shelf under the front glass
    V.nose_wall(ship, HULL, CANOPY[1]-.012, -.02)
    for sg in (1, -1):                                                  # front lift engines, caged beside the way in
        x, s0 = sg*.90, LIFT_S[1]
        ins.join(P.box(.50, .72, .04, V.TITAN, .01, (x, y(s0), -.10)))
        ins.join(P.box(.03, .72, .66, "foil", 0, (sg*.66, y(s0), -.44)))
        ins.join(P.box(.50, .03, .66, "foil", 0, (x, y(s0+.36), -.44))).join(P.box(.50, .03, .66, "foil", 0, (x, y(s0-.36), -.44)))
        ship.solid((x, y(s0), -.43), (.52, .74, .70), kind="furniture")
        ins.join(P.handle(.3, V.ORANGE, .016, .05).moved(V.panel_frame((sg*.642, y(s0), -.3), (-sg, 0, 0))))
    # one seat, on a plinth so the pilot sees over the nose
    ys, up = y(13.35), .57
    ins.join(P.box(.52, .74, up, "composite", .015, (0, ys-.04, FLOOR+up/2)))
    ins.join(V.tub_seat().at(0, ys, FLOOR+up))
    ship.solid((0, ys-.1, FLOOR+.45), (.56, .9, .9), kind="furniture")
    ship.seat("seat_pilot", (0, ys, FLOOR+up+.36), (0, ys+.02, FLOOR+up+1.12), "pilot")
    V.cockpit_controls(ship, 0, ys, FLOOR+up-.12, .37)
    # dash: a cowl, one screen, three real gauges
    ins.join(P.box(.84, .52, .05, pal("#262524", .95), .02).turned("x", -7).at(0, y(14.72), .37))
    ins.join(P.box(1.0, .04, .66, "composite", .008, (0, y(14.9), 0)))
    V.screen(ship, "screen_main", (0, y(14.50), .16), .50, .28, 14)
    for x in (-.35, .35):
        ins.join(P.lathe([(0, .02), (.055, .02), (.055, .035), (.07, .035), (.07, 0)][::-1], V.TITAN, 20).moved(chain(T(x, y(14.52), .18), rot("x", 76))))
        ins.join(P.cyl(.054, .024, V.PALE, 20).moved(chain(T(x, y(14.52), .18), rot("x", 76))))
        ins.join(P.box(.004, .04, .002, V.REDP).moved(chain(T(x, y(14.52), .18), rot("x", 76), T(0, .015, .026), rot("z", 30))))
    for k, x in enumerate((-.36, -.30, .30, .36)):
        ins.join(P.box(.028, .02, .028, ("lightgreen", "lightgreen", "lightamber", V.ORANGE)[k], .004, (x, y(14.50), .04)))
    for sg in (1, -1):                                                  # pedals and canopy rail handles
        ins.join(P.box(.13, .03, .2, V.TITAN, .008).turned("x", 25).at(sg*.14, y(14.62), FLOOR+.42))
        ins.join(P.rod((sg*.14, y(14.62), FLOOR+.36), (sg*.14, y(14.86), FLOOR+.30), .015, STEEL))
        p = HULL.point(13.3, CANOPY[2] if sg > 0 else CANOPY[3], -.12)
        ins.join(V.pull(p, "y", (-sg, 0, 0), .3))
    ship.term("term_gear", (-.36, y(14.5), .04), "gear", (0, -1, 0), 1.8)
    ship.term("term_lights", (-.30, y(14.5), .04), "lights", (0, -1, 0), 1.8)
    ship.term("term_mode", (.30, y(14.5), .04), "mode", (0, -1, 0), 1.8)
    ship.term("term_panels", (.36, y(14.5), .04), "panels", (0, -1, 0), 1.8)
    ins.join(P.strip_light(.3, .04).turned("z", 90).at(0, y(11.7), 1.26))
    ship.lamp("light_cockpit", (0, y(12.0), 1.15), "#EEF3FF", 1.2, 4)
