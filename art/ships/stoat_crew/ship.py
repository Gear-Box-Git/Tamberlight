"""Ostrell Stoat, 24 m, crew of three. The same shape stretched, with a triple turret on the back,
a remote one under the belly, and a crew room between the seat and the engines.

Gunner on the left, engineer on the right beside the fuses, pilot through the hatch.
Engines and legs follow data/ships/stoat_crew.ron; seats, guns and parts follow data/systems/stoat_crew.ron.
"""
import functools
from shipkit import Ship, fine, prims as P
from stoat import airframe as A, ostrell as O

LENGTH, ORIGIN, GROUND = 24.0, 12.0, -2.972
K = 24/17
FLOOR, CEIL, TUB = -1.28, .92, -.52
# a longer brow than the 17 m ship, so the crew room keeps its headroom up to the cockpit hatch
ROWS = A.ROWS[:4]+[(3.7, 1.42, -1.12, .92, -.15, .50), (4.35, 1.24, -1.08, .80, -.17, .52)]+A.ROWS[5:]
HULL = A.hull(K, LENGTH, ORIGIN, ROWS)
DOOR = (12.35, 13.3, HULL.q_at(12.8, FLOOR), HULL.q_at(12.8, .90))    # tall, so the steps it carries are not too steep to climb
GLASS = (17.98, 22.05, HULL.cq(4), HULL.cq(4, True))
CANOPY = [(6.0, 6.75, .60), (7.9, 7.9, .58), (10.0, 8.35, .46)]


@functools.cache
def plan():
    pl = O.Plating(HULL, 0, LENGTH, [], (1.0, 2.5), [DOOR, GLASS], seed=12)
    return pl, A.Paint(HULL, K, pl, "PATTERN 24", "12", 12, 95)


def build():
    ship = Ship("stoat_crew", "Ostrell Heavy", LENGTH, GROUND, flies=("wings", "vtol"))
    pl, paint = plan()
    A.outside(ship, HULL, pl, paint, K, [DOOR, GLASS], ORIGIN, CANOPY, 1.74,
              dict(x=2.4, y=6.6, mesh=lambda: O.pike(1.25)), roof_free=(-3.0,))
    O.leg(ship, "gear_nose", 0, 7.44, -1.05, -1.05-GROUND, .27, 1, door_z=-1.44, strut=.09)
    for side, tag in ((-1, "left"), (1, "right")):
        O.leg(ship, f"gear_{tag}", side*2.1, -5.28, -1.78, -1.78-GROUND, .25, -1, door_z=-2.1, strut=.09)
    O.turret(ship, "top", (0, -1.0, 1.84), 2.1, (-.42, 0, .42), .85, h=.72, points=("top turret left", None, "top turret right"))
    O.turret(ship, "belly", (0, -1.0, -1.70), 1.5, (0,), 1.0, down=True, h=.42, points=("belly turret",))
    if fine():                                                  # four Tally missiles under the chin
        for i, x in enumerate((-.6, -.2, .2, .6)):
            ship.outside.join(P.box(.05, .9, .10, O.DGREY, .01, (x, 2.0, -1.74)))
            m = P.lathe([(.055, 0), (.07, .04), (.07, 1.25), (.045, 1.42), (0, 1.5)], O.GREY, 12, True)
            ship.part(f"missile_{i+1}", (x, 1.25, -1.86)).join(m.turned("x", -90))
    o = ORIGIN

    # crew room
    O.room(ship, HULL, "crew_room", "Crew room", o+.1, o+5.9, FLOOR, CEIL, 0, [DOOR], ribs=1.45, energy=.9)
    O.bulkhead(ship, HULL, o+5.9, FLOOR, CEIL, [dict(name="door_cockpit", x=0, w=.86, h=1.98, joins=("crew_room", "cockpit"), airtight=True)])
    O.station(ship, "gunner", -1.0, 3.75, FLOOR, "y+", w=.95)
    O.station(ship, "engineer", 1.0, 3.75, FLOOR, "y+", w=.95)
    O.fuses(ship, "term_fuses", 1.86, 2.95, -.05, 1)
    ship.term("term_power", (1.0, 4.3, -.45), "power", (0, -1, 0), 1.4)
    O.bay(ship, "shield", 1.28, 2.05, FLOOR, (.7, .6, 1.0), -90)
    O.bay(ship, "air_plant", -1.35, 1.5, FLOOR, (.8, .5, .95), 90)
    O.put(ship, O.lockers(.9, 1.0, .4, 2, 2), -1.42, 2.55, FLOOR, (.9, .4, 1.0), 90)
    if fine():
        ship.inside.join(P.extinguisher().turned("z", 90).at(-1.5, .55, FLOOR+.25))

    # engine bay, with one bunk for whoever is off watch
    O.room(ship, HULL, "engine_bay", "Engine bay", o-9.4, o+.1, FLOOR, CEIL, 0, ribs=1.55, walk=.6)
    O.bulkhead(ship, HULL, o-9.4, FLOOR, CEIL)
    O.bulkhead(ship, HULL, o+.1, FLOOR, CEIL, [dict(name="door_engine_bay", x=0, w=.9, h=1.98, joins=("engine_bay", "crew_room"), airtight=True)])
    O.bay(ship, "reactor", 0, -2.75, FLOOR, (.85, 1.2, 1.05), 180)
    O.bay(ship, "cooler", 1.45, -3.6, FLOOR, (1.0, .7, 1.2), -90)
    O.bay(ship, "long_drive", 0, -5.5, FLOOR, (.85, 1.8, .85), 180)
    O.bay(ship, "tanks", 0, -5.5, .30, (.8, 1.8, .5), 180, solid=False, reach=1.8)
    O.bay(ship, "engines", 0, -8.95, FLOOR, (2.0, .7, 1.2), 180)
    O.put(ship, O.bunks(2, .72, 1.95, .85, .4), -1.45, -1.35, FLOOR, (.72, 1.95, 1.5))
    O.put(ship, O.lockers(1.6, 1.1, .4, 3, 2), 1.5, -1.45, FLOOR, (1.6, .4, 1.1), -90)
    O.put(ship, O.lockers(1.2, 1.0, .4, 2, 2, O.SAGE), -1.55, -4.3, FLOOR, (1.2, .4, 1.0), 90)
    O.screen(ship, "screen_engine", (-1.93, -6.4, -.1), (1, 0, .1), .5, .34)
    if fine():
        ship.inside.join(P.extinguisher().at(1.35, -7.6, FLOOR+.02))
        for x in (-.6, .6):                       # feed lines from the tanks to the rockets
            ship.inside.join(P.tube([(x*.4, -6.4, .5), (x, -7.6, .5), (x, -8.7, -.05)], .05, "bare", 10, .25))

    A.cockpit(ship, HULL, o+5.9, o+9.0, FLOOR, TUB, 1.62, 6.95, 7.55, 8.2, steps=2)
    O.bay(ship, "scanner", 0, 9.45, -.62, (.6, .6, .55), 0, solid=False, reach=2.6)
    O.side_ramp(ship, HULL, DOOR, FLOOR, "crew_room", paint.reg.uv, .95, treads=8)
    return ship
