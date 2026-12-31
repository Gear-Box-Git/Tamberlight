"""Ostrell Stoat, 17 m. One seat, short thick wings, four rockets in a row.

You climb the side steps into the engine bay, squeeze past the reactor and duck forward into the seat.
Engines, legs and guns follow data/ships/stoat.ron; the eight parts follow data/systems/stoat.ron.
"""
import functools
from shipkit import Ship, fine, prims as P
from . import airframe as A, ostrell as O

LENGTH, ORIGIN, GROUND = 17.0, 8.5, -2.296
FLOOR, CEIL, TUB = -1.0, 1.08, -.60
HULL = A.hull(1, LENGTH, ORIGIN, A.ROWS)
DOOR = (8.55, 9.45, HULL.q_at(9, FLOOR), HULL.q_at(9, .98))
GLASS = (10.15, 13.95, HULL.cq(4), HULL.cq(4, True))
CANOPY = [(1.65, 1.95, .44), (3.0, 3.05, .44), (5.45, 4.15, .36)]


@functools.cache
def plan():
    pl = O.Plating(HULL, 0, LENGTH, [], (.8, 2.0), [DOOR, GLASS], seed=7)
    return pl, A.Paint(HULL, 1, pl, "PATTERN 17", "07", 7)


def build():
    ship = Ship("stoat", "Ostrell Heavy", LENGTH, GROUND, flies=("wings", "vtol"))
    pl, paint = plan()
    A.outside(ship, HULL, pl, paint, 1, [DOOR, GLASS], ORIGIN, CANOPY, 1.62,
              dict(x=1.8, y=4.55, mesh=lambda: O.rotary(.9, length=1.35)))
    O.leg(ship, "gear_nose", 0, 5.27, -.72, -.72-GROUND, .22, 1, door_z=-1.02)
    for side, tag in ((-1, "left"), (1, "right")):
        O.leg(ship, f"gear_{tag}", side*1.512, -3.74, -1.25, -1.25-GROUND, .2, -1, door_z=-1.49)

    # engine bay
    O.room(ship, HULL, "engine_bay", "Engine bay", 2.35, 9.8, FLOOR, CEIL, 0, [DOOR], ribs=1.25, walk=.5)
    O.bulkhead(ship, HULL, 2.35, FLOOR, CEIL)
    O.bulkhead(ship, HULL, 9.8, FLOOR, CEIL, [dict(name="door_cockpit", x=0, w=.82, h=1.96, joins=("engine_bay", "cockpit"), airtight=True)])
    O.bay(ship, "reactor", 0, -1.0, FLOOR, (.62, 1.0, .85), 180)
    O.bay(ship, "cooler", 1.22, -2.0, FLOOR, (.7, .34, 1.0), -90)          # flat to the walls, to leave a way past the reactor
    O.bay(ship, "shield", -1.22, -2.0, FLOOR, (.7, .34, 1.0), 90)
    O.bay(ship, "long_drive", 0, -3.6, FLOOR, (.62, 1.3, .62), 180)
    O.bay(ship, "tanks", 0, -3.6, .56, (.62, 1.3, .42), 180, solid=False, reach=1.6)
    O.bay(ship, "engines", 0, -5.72, FLOOR, (1.5, .62, 1.0), 180)
    O.fuses(ship, "term_fuses", -1.42, .1, .05, -1)
    ship.term("term_power", (-1.4, .75, .1), "power", (1, 0, 0))
    O.screen(ship, "screen_power", (-1.44, .75, .12), (1, 0, .1), .42, .3)
    if fine():
        ship.inside.join(P.extinguisher().turned("z", 90).at(-1.05, -.55, FLOOR+.02))
        ship.inside.join(O.lockers(.6, .9, .3, 1, 2).turned("z", -90).at(1.12, -.6, FLOOR))

    # cockpit
    A.cockpit(ship, HULL, 9.8, 14.0, FLOOR, TUB, 1.55, 2.05, 3.15, 3.85)
    O.bay(ship, "air_plant", .78, 2.0, FLOOR, (.36, .3, .5), 0, solid=False, reach=1.4)
    O.bay(ship, "scanner", 0, 5.15, -.55, (.5, .5, .5), 0, solid=False, reach=2.4)
    O.side_ramp(ship, HULL, DOOR, FLOOR, "engine_bay", paint.reg.uv, .9)
    return ship
