"""Reefwright Conger: 30 m explorer. A manta that rides the air, grown round one long ribbed passage.

Numbers follow data/ships/conger.ron: lift engines at (2.52, +-5.4), feet at 9.3 ahead and 6.6 behind.
"""
import functools
import numpy as np
from shipkit import guns, Hull, Ship, T, chain, detail, prims as P, rot, set_round
from fry import reef as R

LENGTH, ORIGIN, GROUND = 30.0, 13.6, -3.36
FLOOR = -1.35
HIGH = -1.0                                                 # the cockpit sits one step up, to see over the nose

# s, half width, belly, roof, widest point, roof sharpness, belly sharpness
HULL = Hull([(1.2, 2.75, -1.25, 1.75, .2, 2.3, 2.8), (4, 3.7, -1.9, 2.4, .1, 2.3, 3.6), (8, 4.35, -2.05, 2.7, 0, 2.3, 4),
             (15, 4.6, -2.05, 2.82, 0, 2.3, 4.2), (19.5, 4.2, -2.05, 2.78, 0, 2.3, 4.2), (22.5, 3.2, -2.0, 2.5, -.05, 2.2, 3.6),
             (25.2, 2.5, -1.85, 1.72, -.2, 2.2, 3), (27.8, 1.8, -1.55, .28, -.5, 2.1, 2.5), (30, 1.05, -1.15, -.3, -.7, 2, 2.2)],
            ORIGIN, round_nose=2.3)
y = lambda s: s-ORIGIN

# t, x, leading edge, trailing edge, height, half thickness
WING = R.Wing([(0, 3.95, y(20.1), y(2.6), .1, .95), (.10, 4.9, y(19.3), y(2.9), .12, .62), (.25, 6.4, y(18.2), y(3.4), .2, .36),
               (.5, 8.9, y(15.9), y(3.9), .44, .24), (.74, 11.3, y(12.6), y(3.6), .82, .16), (.9, 12.85, y(8.8), y(2.6), 1.16, .10),
               (1, 13.5, y(4.4), y(1.2), 1.45, .035)], [0, .12, .22, .32, .42, .52, .62, .72, .82, .92, 1], .85).root(HULL, .2)
FIN_M = chain(T(2.15, y(3.6), 1.75), rot("y", -58))
FIN = R.Wing([(0, 0, 2.1, -1.4, 0, .15), (.5, 1.2, 1.0, -1.8, 0, .10), (1, 2.45, -.55, -2.5, 0, .04)], [0, .2, .4, .6, .8, 1], .24, FIN_M).root(HULL, 0.2)

DOOR = (20.75, 22.45, HULL.q_at(21.6, FLOOR-.03), HULL.q_at(21.6, .98))
BROW = (25.0, 28.3, .355, .645)
NOSE, NAME = 28.75, ("CONGER", 17.6, .33, .5)
PORT = (21.05, 22.15, 1-HULL.q_at(21.6, .95), 1-HULL.q_at(21.6, .0))


def scales():
    return (R.rows(28.9, 1.6, .17, .83, 15, 10, 21), R.rows(.03, .369, .08, .97, 4, 15, 22))


@functools.cache
def paint():
    body, wing = scales()
    return R.picture(HULL, body, wing, dark_from=NOSE, seed=23, per_m=125, wing_cells=(10, 26))


def build():
    set_round(.55)
    ship = Ship("conger", "Reefwright", LENGTH, GROUND, flies=("wings", "vtol"))
    ship.atlas, reg, top, under = paint()
    body, wing = scales()
    b = R.Body(ship, HULL, reg)
    q = lambda s, x: next(v for v in np.linspace(0, .25, 900) if HULL.point(s, v)[0] >= x)

    for i, (x, r) in enumerate(((-1.35, .72), (1.35, .72))):
        R.rocket(ship, f"engine_main_{i+1}", (x, y(0), .22), r, 1.35, .5)
    for i, (sx, yy) in enumerate(((1, -5.4), (-1, -5.4), (1, 5.4), (-1, 5.4))):
        s = yy+ORIGIN
        c, dq = q(s, 2.52), .5/HULL.perimeter(s)
        c = c if sx > 0 else 1-c
        b.well(f"lift_cover_{i+1}", "lift", (s-.52, s+.52, c-dq, c+dq), "u0", 105, .4, sharp=2.4)
        R.rocket(ship, f"engine_lift_{i+1}", (sx*2.52, yy, R.tuck(HULL, s, 2.52, .36, .05)), .36, .2, .25, "lift", "lift")
    R.belly_eye(ship, HULL.point, 24.3, 0.14)
    b.tail(.7)

    b.well("gear_door_nose", "gear", (20.6, 23.35, -.027, .027), "v1", 95, .62, 0, .3)
    R.leg(ship, "nose", 0, 9.3, -1.70, GROUND, 91, .265, .17, .07, bay=.42)
    for sx, w in ((1, "right"), (-1, "left")):
        a, c = q(6, 2.50), q(6, 3.44)
        cell = (4.3, 7.5, a, c) if sx > 0 else (4.3, 7.5, 1-c, 1-a)
        b.well("gear_door_"+w, "gear", cell, "v1" if sx > 0 else "v0", 100, .95, 0, .3, lean=sx*.12)
        R.leg(ship, w, sx*2.94, -6.6, -1.58, GROUND, 103, .34, .2, .085, 2, bay=.32)

    ins = R.Inside(ship, ORIGIN, HULL)
    ins.add("cockpit", "Cockpit", 22.8, 28.2, 1.9, HIGH, 2.6, cave=R.Inset(HULL, .2, 22.8, 28.2, HIGH), ribs=0, skip=[BROW], lit=.6)
    ins.add("lobby", "Lobby", 20.2, 22.8, 2.35, FLOOR, 2.8, ribs=0)
    ins.add("passage", "Main passage", 13.2, 20.2, 1.55, FLOOR, 3.0, ribs=1.75, rib=(.42, .2))
    ins.add("hold", "Hold", 8.0, 13.2, 3.2, FLOOR, 3.1, ribs=1.73, rib=(.42, .2))
    ins.add("works", "Engine room", 3.4, 8.0, 2.5, FLOOR, 2.7, ribs=1.5, rib=(.32, .15))
    ins.add("bunks", "Bunk room", 13.5, 16.6, 1.12, FLOOR, 2.4, cx=-2.98, ribs=1.55, rib=(.24, .1))
    ins.add("galley", "Galley", 16.8, 19.7, 1.05, FLOOR, 2.4, cx=-2.88, ribs=1.45, rib=(.24, .1))
    ins.add("lab", "Survey lab", 13.5, 16.6, 1.12, FLOOR, 2.4, cx=2.98, ribs=1.55, rib=(.24, .1))
    ins.add("sickbay", "Sick bay", 16.8, 19.7, 1.05, FLOOR, 2.4, cx=2.88, ribs=1.45, rib=(.24, .1))
    ins.link("door_cockpit", "lobby", "cockpit", 1.05, 2.05)
    ins.link("door_lobby", "passage", "lobby", 1.5, 2.2, airtight=True)
    ins.link("door_hold", "hold", "passage", 1.5, 2.2)
    ins.link("door_works", "works", "hold", 1.2, 2.05, airtight=True)
    for name, at in (("bunks", 15.05), ("galley", 18.25), ("lab", 15.05), ("sickbay", 18.25)):
        ins.link("door_"+name, "passage", name, .95, 2.0, at=at)

    R.ramp_door(ship, b, ins, "door_entry", "lobby", DOOR, 21.6, 1.5, 2.2, FLOOR, GROUND, 1.75)
    b.window(BROW, 4.5, bars=2, inner=ins.c["cockpit"]["cave"].point, frame=.06)
    R.porthole(ship, b, ins, "lobby", PORT, 21.6)
    ins.finish()
    R.fits(ship, ins, HULL, [WING])

    b.finish(.5, 88, body, .06, R.name_cells(HULL, *NAME), NOSE)
    R.name_on(ship, HULL, *NAME)
    R.button_on(ship, HULL, "door_entry", 23.05, -1.72)
    R.spine(ship, HULL, 3, 23.8, .085, .7, [(13.4, 16.2)])
    R.pad(ship, HULL, 1.5, .5, .05)
    R.build_wing(ship, WING, top, under, name="wing", t_flaps=[(.12, .42), (.52, .82)], scales=wing, scale_h=.05, rib_r=.075, hull=HULL)
    R.build_wing(ship, FIN, top, top, name="fin", t_flaps=[(.12, .88)], flap="rudder", gills=False, copper=False, c_gill=(.44, .6), c_hinge=.66,
                 rib_r=.045, flap_turn=24)

    for sd, w in R.SIDES:
        m = lambda v: v if sd > 0 else 1-v
        R.jets(ship, f"jet_nose_{w}", HULL.point, 23.7, m(.32), .3, (sd, 0, .2), .075)
        R.jets(ship, f"jet_brow_{w}", HULL.point, 23.4, m(.42), .3, (0, 0, 1), .075)
        R.jets(ship, f"jet_tail_{w}", HULL.point, 2.6, m(.33), .3, (sd, 0, .3), .075)
        R.jets(ship, f"jet_belly_{w}", HULL.point, 17.4, m(.09), .3, (0, 0, -1), .07)
        R.lens(ship, HULL.point, 23.9, m(.375), .26, .06)
        for k, qq in enumerate((.17, .21)):
            R.barbel(ship, HULL, 27.7-k*.5, m(qq), 2.6-.6*k, .045, .25)
        tip = WING.point(.35, .985, 0, 1, sd)
        ship.outside.join(P.nav_light("lightgreen" if sd > 0 else "lightred", .08).at(*tip))
        ship.lamp(f"nav_{w}", tip, "#54F08A" if sd > 0 else "#FF3A26", .5, 6, "nav")
        ship.lamp(f"landing_{w}", (sd*.8, y(27), -1.6), "#FFF4E0", 4, 90, "landing", (0, .8, -.6))
    qs = (0, .1, .2, .3, .4, .5, .6, .7, .8, .9)
    for n, a in (("tail", (1.2, 8)), ("middle", (8, 20)), ("nose", (20, 25.2, 29.5))):
        ship.shape(n, [HULL.point(s, v) for s in a for v in qs])
    for sd, w in R.SIDES:
        ship.shape("wing_"+w, [WING.point(c, t, 0, u, sd) for t in (.1, .55, 1) for c in (.02, .3, .98) for u in (1, -1)])
    if not detail():
        furnish(ship)
    guns.turret(ship, "turret_1", (0, 1.5), "Quill", 4, "Reefwright")
    return ship


def furnish(ship):
    F, ins = FLOOR, ship.inside
    fit = lambda m, x, s, z, d: R.wall_fit(ship, m, (x, y(s), z), d)
    # cockpit: pilot ahead, two places behind
    R.seat(ship, "seat_pilot", (0, y(25.0), HIGH), "pilot", eye=.76)
    R.console(ship, 0, y(26.05), HIGH, 2.2, [("screen_left", -.62, .44, .28), ("screen_main", 0, .54, .32), ("screen_right", .62, .44, .28)], h=.62)
    ship.term("term_pilot", (.6, y(25.6), HIGH+.8), "controls", (0, -1, 0), 1.8)
    for sx, n in ((1, "scanner"), (-1, "engineer")):
        R.seat(ship, "seat_"+n, (sx*.92, y(23.9), HIGH), n, -90*sx)
        R.desk(ship, sx*1.78, y(23.9), HIGH, -90*sx, "screen_"+n, .6, .42, 1.16)
    # lobby: suits and their cupboard by the way out, a seat under the round window
    R.term_pod(ship, "term_door", (1.75, y(20.65), F+1.1), "door_entry", (0, 1, 0), 1.6)
    ship.term("term_suits", (-1.75, y(20.65), F+1.1), "locker", (0, 1, 0), 1.6)
    R.locker(ship, -1.42, y(20.50), F, (0, 1, 0), .80, .46, 1.80)
    R.suit(ship, -1.30, y(22.42), F, (0, -1, 0))
    R.stool(ship, -1.78, y(21.6), F, .3, .44)
    R.extinguisher(ship, 1.15, y(22.5), F, (0, -1, 0))
    # passage: two stool pods where the ribs leave room, two oval screens at the forward door
    for sx in (1, -1):
        R.stool(ship, sx*.98, y(16.71), F, .3, .44)
    for sx, n in ((-1, "screen_passage_a"), (1, "screen_passage_b")):
        R.screen(ship, n, (sx*1.16, y(20.06), F+1.5), .30, .44, 0, 0)
    R.dress(ship, "passage", .84)
    # hold
    for sx in (1, -1):
        for s in (9.0, 10.4, 11.8):
            for x in (1.35, 2.62)[:1 if s < 9.5 or sx > 0 and s > 11 else 2]:
                ins.join(P.crate("#6E675A" if sx > 0 else "#7D5A44").at(sx*x+sx*.35*(x < 2), y(s), F))
                ship.crate_slot((sx*x+sx*.35*(x < 2), y(s), F))
                ship.solid((sx*x+sx*.35*(x < 2), y(s), F+.58), (1.2, 1.2, 1.16), kind="furniture")
    R.term_pod(ship, "term_cargo", (1.2, y(13.0), F+1.2), "cargo", (0, -1, 0), 1.3, "power")
    R.extinguisher(ship, -1.35, y(13.0), F, (0, -1, 0))
    R.dress(ship, "hold", .80)
    # engine room: all eight parts, four a side
    for kind, sx, s in (("reactor", -1, 7.2), ("cooler", 1, 7.2), ("shield", -1, 6.15), ("air", 1, 6.15), ("drive", -1, 5.1), ("tanks", 1, 5.1),
                        ("engines", -1, 4.1)):
        R.organ(ship, kind, sx*1.45, y(s), F, .95, 90*sx, (-sx, 0, 0))
    ship.term("term_power", (0, y(3.76), F+1.1), "power", (0, 1, 0), 1.3)
    fit(R.pod("power"), .65, 3.8, F+1.2, (0, -1, 0))
    R.screen(ship, "screen_power", (0, y(3.62), F+1.3), .8, .52, 180)
    R.extinguisher(ship, 1.35, y(3.7), F, (0, 1, 0))
    R.dress(ship, "works", .82, False)
    # bunk room: four beds, one pair along the hull and one across the end
    R.bunk(ship, -3.52, y(15.52), F, 1.95, .72, -1, 2)
    R.bunk(ship, -2.98, y(13.98), F, 1.86, .70, -1, 2, 90, R.pal("#5F7075", .9))
    ship.term("term_bunk", (-3.0, y(14.9), F+.9), "sleep", (1, 0, 0), 1.3)
    # galley
    R.counter(ship, -3.45, y(17.75), F, .6, 1.5, kind="galley")
    R.table(ship, -3.2, y(19.05), F, .42)
    R.stool(ship, -2.4, y(19.25), F, .24)
    ship.term("term_galley", (-3.1, y(17.6), F+1), "food", (1, 0, 0), 1.3)
    # survey lab, with the scanner itself
    R.organ(ship, "scanner", 3.35, y(16.0), F, .8, -90, (-1, 0, 0))
    R.counter(ship, 3.5, y(14.4), F, .6, 1.5, kind="lab")
    R.screen(ship, "screen_lab", (3.62, y(14.4), F+1.5), .7, .45, -90, 6)
    ship.term("term_lab", (3.15, y(14.4), F+1), "samples", (-1, 0, 0), 1.3)
    R.stool(ship, 2.7, y(13.95), F, .22)
    # sick bay
    R.bunk(ship, 3.4, y(18.4), F, 1.95, .75, 1)
    ship.term("term_medbed", (3.0, y(18.2), F+.8), "medical", (-1, 0, 0), 1.3)
    R.counter(ship, 2.85, y(17.10), F, .80, .42, .9, "med", (0, 1))
    for n in ("bunks", "galley", "lab", "sickbay"):
        R.dress(ship, n, .82, n in ("bunks", "sickbay"), (-1,) if n in ("bunks", "galley") else (1,))
