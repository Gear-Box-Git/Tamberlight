"""Reefwright Fry: 17 m scout. A small manta: all wing, one long grown room, and a glass brow.

Numbers follow data/ships/fry.ron: lift engines at (1.44, +-3.06), feet at 5.27 ahead and 3.74 behind.
"""
import functools
import math
import numpy as np
from shipkit import Hull, Ship, T, chain, detail, fine, prims as P, rot
from . import reef as R

LENGTH, ORIGIN, GROUND = 17.0, 7.6, -2.052
FLOOR = -.80

# s, half width, belly, roof, widest point, roof sharpness, belly sharpness
HULL = Hull([(.75, 1.55, -.72, 1.05, .15, 2.4, 2.8), (2.5, 2.0, -1.12, 1.42, .05, 2.3, 3.6), (5, 2.35, -1.2, 1.62, 0, 2.3, 4),
             (8.5, 2.4, -1.2, 1.68, 0, 2.3, 4), (11, 2.05, -1.2, 1.66, 0, 2.3, 4), (13, 1.72, -1.18, 1.52, -.05, 2.3, 3.6),
             (14.5, 1.42, -1.08, 1.08, -.15, 2.2, 3), (15.8, 1.08, -.95, .42, -.3, 2.1, 2.6), (17, .62, -.72, -.12, -.42, 2, 2.2)],
            ORIGIN, round_nose=1.5)
y = lambda s: s-ORIGIN

# t, x, leading edge, trailing edge, height, half thickness
WING = R.Wing([(0, 1.74, y(11.0), y(1.6), .05, .62), (.12, 2.2, y(10.75), y(1.75), .06, .42), (.3, 3.6, y(10.05), y(2.1), .12, .24),
               (.55, 5.4, y(8.75), y(2.5), .26, .16), (.78, 6.95, y(6.6), y(2.2), .46, .10), (.92, 7.7, y(4.2), y(1.4), .66, .06),
               (1, 8.0, y(1.5), y(.3), .84, .025)], [0, .17, .30, .43, .56, .69, .82, .93, 1], .55)
FIN_M = chain(T(1.25, y(2.3), .92), rot("y", -62))
FIN = R.Wing([(0, 0, 1.5, -1.0, 0, .10), (.5, .65, .75, -1.25, 0, .07), (1, 1.32, -.25, -1.75, 0, .025)], [0, .25, .5, .75, 1], .16, FIN_M).root(HULL, 0.12)

DOOR = (11.45, 12.70, HULL.q_at(12.07, FLOOR-.02), HULL.q_at(12.07, 1.28))
NOSE, NAME = 15.93, ("FRY", 10.2, .30, .34)                 # where the burnt nose begins; text, s, q, height
BROW = (14.05, 15.95, .355, .645)
PORT = (11.6, 12.5, 1-HULL.q_at(12.05, .85), 1-HULL.q_at(12.05, .15))


def scales():
    return (R.rows(16.0, 1.0, .17, .83, 13, 9, 5), R.rows(.03, .369, .1, .97, 4, 13, 6))


@functools.cache
def paint():
    body, wing = scales()
    return R.picture(HULL, body, wing, dark_from=NOSE, seed=11, per_m=180,
                     wing_cells=(9, 22))


def build():
    ship = Ship("fry", "Reefwright", LENGTH, GROUND, flies=("wings", "vtol"))
    ship.atlas, reg, top, under = paint()
    out = ship.outside
    body, wing = scales()
    b = R.Body(ship, HULL, reg)

    # engines
    for i, sx in enumerate((-1, 1)):
        R.rocket(ship, f"engine_main_{i+1}", (sx*.74, y(0), .18), .46, .85, .5)
    for i, (sx, yy) in enumerate(((1, -3.06), (-1, -3.06), (1, 3.06), (-1, 3.06))):
        s, q = yy+ORIGIN, HULL.q_at(yy+ORIGIN, -1.17, sx < 0)
        q = next(v for v in np.linspace(0, .25, 400) if HULL.point(s, v)[0] >= 1.44)
        q = q if sx > 0 else 1-q
        dq = .3/HULL.perimeter(s)
        b.well(f"lift_cover_{i+1}", "lift", (s-.32, s+.32, q-dq, q+dq), "u1" if yy < 0 else "u0", 105, .22, sharp=2.4)
        R.rocket(ship, f"engine_lift_{i+1}", (sx*1.44, yy, R.tuck(HULL, s, 1.44, .2, .03)), .2, .1, .25, "lift", "lift")
    R.belly_eye(ship, HULL.point, 13.75, 0.09)
    b.tail(.45)

    # legs, folding aft into covered wells
    q = lambda s, x: next(v for v in np.linspace(0, .25, 600) if HULL.point(s, v)[0] >= x)
    b.well("gear_door_nose", "gear", (11.6, 13.15, -.032, .032), "v1", 95, .375, 0, .3)
    R.leg(ship, "nose", 0, 5.27, -1.0, GROUND, 92, .137, .10, .045, bay=.27)
    for sx, w in ((1, "right"), (-1, "left")):
        a, c = q(3.2, 1.42), q(3.2, 1.90)
        cell = (2.35, 4.05, a, c) if sx > 0 else (2.35, 4.05, 1-c, 1-a)
        b.well("gear_door_"+w, "gear", cell, "v1" if sx > 0 else "v0", 100, .60, 0, .3, lean=sx*.05)
        R.leg(ship, w, sx*1.68, -3.74, -.89, GROUND, 105, .22, .14, .055, 1, bay=.20)

    # rooms: one long hollow, cut in three by ribs
    ins = R.Inside(ship, ORIGIN, HULL)
    nose = R.Inset(HULL, .17, 12.75, 15.95, FLOOR)
    ins.add("cockpit", "Cockpit", 12.75, 15.95, 1.4, FLOOR, 2.2, cave=nose, ribs=0, skip=[BROW], lit=.5)
    cab = ins.add("cabin", "Cabin", 7.6, 12.75, 1.62, FLOOR, 2.24, ribs=1.75, skip=[], rib=(.26, .11))
    ins.add("works", "Engine room", 2.3, 7.6, 1.5, FLOOR, 2.16, ribs=1.8, rib=(.24, .10))
    ins.link("door_cockpit", "cabin", "cockpit", 1.0, 1.98)
    ins.link("door_works", "works", "cabin", .95, 1.98)

    R.ramp_door(ship, b, ins, "door_entry", "cabin", DOOR, 12.075, 1.05, 1.98, FLOOR, GROUND, 0)
    b.window(BROW, 4.5, bars=2, inner=nose.point, frame=.045)
    R.porthole(ship, b, ins, "cabin", PORT, 12.05)
    ins.finish()
    R.fits(ship, ins, HULL, [WING])

    b.finish(.35, 72, body, .035, R.name_cells(HULL, *NAME), NOSE)
    R.name_on(ship, HULL, *NAME)
    R.button_on(ship, HULL, "door_entry", 13.08, -.70)
    R.build_wing(ship, WING, top, under, name="wing", t_flaps=[(.17, .43), (.56, .82)], scales=wing, scale_h=.03, rib_r=.045, hull=HULL)
    R.build_wing(ship, FIN, top, top, name="fin", t_flaps=[(.15, .85)], flap="rudder", gills=False, copper=False, c_gill=(.44, .6), c_hinge=.66,
                 rib_r=.03, flap_turn=24)

    R.spine(ship, HULL, 2.0, 13.8, .05, .42)
    # small jets, sensor eyes, lamps
    for sd, w in R.SIDES:
        m = lambda v: v if sd > 0 else 1-v
        R.jets(ship, f"jet_nose_{w}", HULL.point, 13.55, m(.31), .3, (sd, 0, .2), .05)
        R.jets(ship, f"jet_tail_{w}", HULL.point, 1.5, m(.33), .3, (sd, 0, .3), .05)
        R.jets(ship, f"jet_belly_{w}", HULL.point, 10.2, m(.10), .3, (0, 0, -1), .045)
        R.lens(ship, HULL.point, 13.4, m(.405), .13, .035)
        tip = WING.point(.35, .985, 0, 1, sd)
        out.join(P.nav_light("lightgreen" if sd > 0 else "lightred", .05).at(*tip))
        ship.lamp(f"nav_{w}", tip, "#54F08A" if sd > 0 else "#FF3A26", .5, 4, "nav")
        ship.lamp(f"landing_{w}", (sd*.5, y(15.6), -.95), "#FFF4E0", 3, 60, "landing", (0, .8, -.6))
    tail_shape(ship)
    furnish(ship)
    return ship


def tail_shape(ship):
    qs = (0, .1, .2, .3, .4, .5, .6, .7, .8, .9)
    for n, a in (("tail", (.75, 5)), ("middle", (5, 11)), ("nose", (11, 14.5, 16.8))):
        ship.shape(n, [HULL.point(s, q) for s in a for q in qs])
    for sd, w in R.SIDES:
        ship.shape("wing_"+w, [WING.point(c, t, 0, u, sd) for t in (.1, .55, 1) for c in (.02, .3, .98) for u in (1, -1)])


def furnish(ship):
    if detail():
        return
    ins, F = ship.inside, FLOOR
    # cockpit
    R.seat(ship, "seat_pilot", (0, y(13.88), F), "pilot", eye=.86)
    R.console(ship, 0, y(14.8), F, 1.7, [("screen_left", -.48, .36, .23), ("screen_main", 0, .44, .26), ("screen_right", .48, .36, .23)], h=.62)
    ship.term("term_pilot", (.55, y(14.4), F+.8), "controls", (0, -1, 0), 1.6)
    # cabin: watch seat and scanner to port, bed and locker to starboard
    R.seat(ship, "seat_scanner", (-.63, y(8.75), F), "scanner", turn=90)
    R.desk(ship, -1.38, y(8.75), F, 90, "screen_scanner", .6, .42, 1.16)
    R.bunk(ship, 1.02, y(8.95), F, 1.95, .76, 1)
    R.organ(ship, "scanner", -.95, y(10.1), F, .75, 90, (1, 0, 0))
    R.locker(ship, 1.30, y(10.55), F, (-1, 0, 0), .66, .46, 1.72)
    ship.term("term_locker", (1.03, y(10.6), F+1), "locker", (-1, 0, 0), 1.5)
    R.term_pod(ship, "term_door", (1.0, y(11.18), F+1.2), "door_entry", (-1, 0, 0), 1.5)
    R.dress(ship, "cabin", .80)
    # engine room: seven parts in two rows with a path between them
    for kind, sx, s in (("reactor", -1, 6.75), ("cooler", 1, 6.75), ("shield", -1, 5.55), ("air", 1, 5.55), ("drive", -1, 4.35), ("tanks", 1, 4.35),
                        ("engines", -1, 3.2)):
        R.organ(ship, kind, sx*.92, y(s), F, .78, 90*sx, (-sx, 0, 0))
    ship.term("term_power", (0, y(2.68), F+1.1), "power", (0, 1, 0), 1.3)
    R.wall_fit(ship, R.pod("power"), (.55, y(2.9), F+1.2), (0, -1, 0))
    R.screen(ship, "screen_power", (.0, y(2.52), F+1.25), .6, .42, turn=180)
    R.dress(ship, "works", .82, False)
    ins.join(P.crate("#6E675A", .62, .6).at(.75, y(3.1), F))
    ship.crate_slot((.75, y(3.1), F), .62)
    ship.solid((.75, y(3.1), F+.3), (.62, .62, .6), kind="furniture")
    R.extinguisher(ship, -.95, y(12.3), F, (0, -1, 0))
