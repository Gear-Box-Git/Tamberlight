"""Ostrell Stoat, 24 m, crew of three. The same shape stretched, with a triple turret on the back,
a remote one under the belly, and a crew room between the seat and the engines.

Gunner on the left, engineer on the right beside the fuses, pilot through the hatch.
Engines and legs follow data/ships/stoat_crew.ron; seats, guns and parts follow data/systems/stoat_crew.ron.
"""
import functools
from shipkit import fine, prims as P
from stoat import airframe as A, ostrell as O

LENGTH, ORIGIN, GROUND = 24.0, 12.0, -2.972
K = 24/17
FLOOR, CEIL, TUB = -1.28, .92, -.52
# a longer brow than the 17 m ship, so the crew room keeps its headroom up to the cockpit hatch
ROWS = A.ROWS[:4]+[(3.7, 1.42, -1.12, .92, -.15, .50), (4.35, 1.24, -1.08, .80, -.17, .52)]+A.ROWS[5:]
HULL = A.hull(K, LENGTH, ORIGIN, ROWS)
DOOR = (12.35, 13.3, HULL.q_at(12.8, -1.50), HULL.q_at(12.8, .90))    # tall, so the steps it carries are easy to climb
NOSE = dict(y=7.44, drop=-1.05-GROUND, r=.27)
WELL = A.nose_well(HULL, **NOSE)[0]
GLASS = (17.98, 22.05, HULL.cq(4), HULL.cq(4, True))
CANOPY = [(6.0, 6.75, .60), (7.9, 7.9, .58), (10.0, 8.35, .46)]


@functools.cache
def plan():
    pl = O.Plating(HULL, 0, LENGTH, [], (1.0, 2.5), [DOOR, GLASS, *WELL], seed=12, square_ends=True)
    return pl, A.Paint(HULL, K, pl, "PATTERN 24", "12", 12, 95)


def missile():
    """Tally: seeker in the nose, two bands, four strakes and four tail fins, motor at the back. Nose towards +Y."""
    m = P.lathe([(0, .03), (.040, .03), (.052, 0), (.062, .02), (.070, .05), (.070, 1.24)], O.GREY, 28)
    m.join(P.lathe([(.070, 1.24), (.066, 1.32), (.052, 1.42), (.030, 1.48), (0, 1.50)], O.BLACK, 28))
    for z, c in ((.30, O.ORANGE), (.95, O.YELLOW)):
        m.join(P.cyl(.072, .035, c, 28, bevel=.001).at(z=z))
    for a in range(45, 405, 90):
        m.join(P.box(.075, .008, .20, O.DGREY, .002, (.10, 0, .13)).turned("z", a)).join(P.box(.030, .006, .42, O.DGREY, .002, (.080, 0, .66)).turned("z", a))
    return m.turned("x", -90)


def build():
    ship = O.Ship("stoat_crew", "Ostrell Heavy", LENGTH, GROUND, flies=("wings", "vtol"))
    pl, paint = plan()
    A.outside(ship, HULL, pl, paint, K, [DOOR, GLASS, *WELL], ORIGIN, CANOPY, 1.74,
              dict(x=2.4, y=6.6, mesh=lambda: O.pike(1.25)), roof_free=(-3.0,))
    A.nose_gear(ship, HULL, paint.reg.uv, z=-1.05, top=-.66, front=8.4, rise=0, strut=.09, fold=93.5, **NOSE)
    for side, tag in ((-1, "left"), (1, "right")):
        A.main_gear(ship, K, tag, side, 2.1, -5.28, -1.78, -1.78-GROUND, .25, .09)
    O.turret(ship, "top", (0, -1.0, 1.84), 2.1, (-.42, 0, .42), .85, h=.72, points=("top turret left", None, "top turret right"))
    O.turret(ship, "belly", (0, -1.0, -1.70), 1.5, (0,), 1.0, down=True, h=.42, points=("belly turret",))
    if fine():                                                  # four Tally missiles under the chin
        for i, x in enumerate((-.6, -.2, .2, .6)):
            belly = HULL.point(ORIGIN+2, 0)[2]
            ship.outside.join(O.wedge((x-.04, 1.45), (x+.04, 2.55), belly+.03, -1.755, O.DGREY, .015, .01, .10, .06)).join(P.box(.05, .95, .02, "bare", .003, (x, 2.0, -1.764)))
            for y in (1.72, 2.28):
                ship.outside.join(P.box(.09, .06, .035, O.YELLOW, .006, (x, y, -1.782)))
            ship.part(f"missile_{i+1}", (x, 1.25, -1.86)).join(missile())
    o = ORIGIN

    # crew room
    O.room(ship, HULL, "crew_room", "Crew room", o+.1, o+5.9, FLOOR, CEIL, 0, [DOOR], ribs=1.45, energy=.9, seed=5,
           keep=[(1, 2.5, 3.4, -.2, .7)])
    O.bulkhead(ship, HULL, o+5.9, FLOOR, CEIL, [dict(name="door_cockpit", x=0, w=.86, h=1.98, joins=("crew_room", "cockpit"), airtight=True)],
               signs=("COCKPIT", "CREW ROOM"))
    O.station(ship, "gunner", -1.0, 3.75, FLOOR, "y+", w=.95)
    O.station(ship, "engineer", 1.0, 3.75, FLOOR, "y+", w=.95)
    O.fuses(ship, "term_fuses", 1.86, 2.95, .24, 1)
    ship.term("term_power", (1.0, 4.3, -.45), "power", (0, -1, 0), 1.4)
    O.bay(ship, "shield", 1.28, 2.05, FLOOR, (.7, .6, 1.0), -90)
    O.bay(ship, "air_plant", -1.35, 1.5, FLOOR, (.8, .5, .95), 90)
    O.put(ship, O.lockers(.9, 1.0, .4, 2, 2), -1.42, 2.55, FLOOR, (.9, .4, 1.0), 90)
    O.fire_bottle(ship, -.86, .165, FLOOR+.55, 180)

    # engine bay, with one bunk for whoever is off watch
    O.room(ship, HULL, "engine_bay", "Engine bay", o-9.4, o+.1, FLOOR, CEIL, 0, ribs=1.55, walk=.6, seed=3, keep=[(-1, -6.8, -6.0, -.2, .6)])
    O.bulkhead(ship, HULL, o-9.4, FLOOR, CEIL, plain=(-1,))
    O.bulkhead(ship, HULL, o+.1, FLOOR, CEIL, [dict(name="door_engine_bay", x=0, w=.9, h=1.98, joins=("engine_bay", "crew_room"), airtight=True)],
               signs=("CREW ROOM", "ENGINES"))
    O.bay(ship, "reactor", 0, -2.75, FLOOR, (.85, 1.2, 1.05), 180)
    O.bay(ship, "cooler", 1.45, -3.6, FLOOR, (1.0, .7, 1.2), -90)
    O.bay(ship, "long_drive", 0, -5.5, FLOOR, (.85, 1.8, .85), 180)
    O.bay(ship, "tanks", 0, -5.5, .30, (.8, 1.8, .5), 180, solid=False, reach=1.8, hang=CEIL-.80)
    O.bay(ship, "engines", 0, -8.95, FLOOR, (2.0, .7, 1.2), 180)
    O.put(ship, O.bunks(2, .72, 1.95, .85, .4), -1.52, -1.35, FLOOR, (.72, 1.95, 1.5), 180)
    O.put(ship, O.lockers(1.6, 1.1, .4, 3, 2), 1.5, -1.45, FLOOR, (1.6, .4, 1.1), -90)
    O.put(ship, O.lockers(1.2, 1.0, .4, 2, 2, O.SAGE), -1.55, -4.3, FLOOR, (1.2, .4, 1.0), 90)
    O.wall_screen(ship, HULL, "screen_engine", -6.4, .20, -1, .5, .34)
    O.fire_bottle(ship, .88, .035, FLOOR+.55)
    O.feed_lines(ship, .19, .42, -6.38, -9.34, .55, CEIL, .035)

    A.cockpit(ship, HULL, o+5.9, o+9.0, FLOOR, TUB, 1.62, 6.72, 7.55, 8.2, steps=2)
    O.bay(ship, "scanner", 0, 9.45, -.62, (.6, .6, .55), 0, solid=False, reach=2.6)
    O.side_ramp(ship, HULL, DOOR, FLOOR, "crew_room", paint.reg.uv, .95)
    return ship
