"""The smallest complete ship: a 12 m VTOL test tub. Copy this to start a new one.

Not a ship in the game. It shows each kit feature once and is built by the tests.
"""
import functools
from shipkit import Atlas, Hull, Ship, T, chain, detail, fine, prims as P, rooms, rot
from shipkit.mats import GREEN, GREY, YELLOW, pal

LENGTH, ORIGIN, GROUND = 12.0, 5.5, -2.0                  # origin: metres from the tail to the empty centre of mass
FLOOR, CEIL = -1.0, 1.2

# s, half width, belly, roof, widest point, roof sharpness, belly sharpness
HULL = Hull([(.8, 1.5, -1.0, 1.1, 0, 3, 5), (3, 1.75, -1.3, 1.5, 0, 3, 6), (8.5, 1.7, -1.3, 1.5, 0, 3, 6),
             (10.5, 1.3, -1.2, .6, -.2, 2.5, 4), (12, .7, -1.0, -.1, -.5, 2.2, 3)], ORIGIN, round_nose=1.2)
Q = lambda s, z, port=False: HULL.q_at(s, z, port)
DOOR = (5.5, 6.7, Q(6.1, FLOOR), Q(6.1, 1.0))             # s0, s1, q0, q1 on the starboard side
GLASS = (9.0, 11.2, Q(9.6, .45), Q(9.6, .45, True))       # wraps over the nose, far enough to see the ground


@functools.cache
def paint():
    """The painted picture for the whole ship. Built once, shared by all detail levels."""
    at = Atlas(2048, 1536, "#E4DDD2", seed=7)
    hull = at.region(1200, 1100, a=(0, 12), b=(0, 1))     # 100 pixels a metre; b goes once round
    hull.panels([0, 2, 4, 5.5, 6.7, 9, 11.2, 12], [.1, .2, .3, .4, .5, .6, .7, .8, .9], rivet=True)
    for port in (False, True):
        lo, hi = Q(5, -.1, port), Q(5, .25, port)
        hull.rect(0, min(lo, hi), 12, max(lo, hi), "#1F4A38")
        hull.text("SAMPLE", 3.8, (lo+hi)/2, 22, "#E4DDD2", turn=port)
        hull.tiles(0, 0, 12, .13) if not port else hull.tiles(0, .87, 12, 1)
    hull.streaks(1, .15, 11, .85, 80)
    return at, hull


def build():
    ship = Ship("sample", "Kit", LENGTH, GROUND, flies=("vtol",))
    ship.atlas, reg = paint()
    out, ins = ship.outside, ship.inside
    y = lambda s: s-ORIGIN

    # hull with two real holes
    step = (.35, .8, 2)[detail()]
    s_lines = HULL.lines(step, DOOR[:2]+GLASS[:2])
    q_lines = HULL.qlines((44, 20, 12)[detail()], DOOR[2:]+GLASS[2:])
    out.join(HULL.skin(s_lines, q_lines, "paint", reg.uv, holes=[DOOR, GLASS]))
    out.join(HULL.patch(*GLASS, "glass", None, thick=.03, gap=0, inner="glass"))
    out.join(HULL.jamb(*DOOR, .12, GREY))
    out.join(P.slab([HULL.point(.8, q)[::2] for q in q_lines[:-1]], 0, .02, "darkmetal")   # tail plate
             .moved(chain(T(0, y(.8), 0), rot("x", 90))))

    # engines: two behind, four underneath round the centre of mass
    for i, x in enumerate((-.7, .7)):
        out.join(P.bell(.5, .9).moved(chain(T(x, y(0), 0), rot("x", -90))))
        ship.engine(f"engine_main_{i+1}", (x, y(0), 0), (0, -1, 0), .5)
    for i, (x, s) in enumerate(((-1.0, 3.0), (1.0, 3.0), (-1.0, 8.0), (1.0, 8.0))):
        out.join(P.bell(.22, .3).at(x, y(s), -1.36))
        ship.engine(f"engine_lift_{i+1}", (x, y(s), -1.36), (0, 0, -1), .22, "lift")

    # legs, drawn hanging down (rest=1), folding aft
    for name, x, s in (("gear_nose", 0, 9.2), ("gear_left", -1.2, 2.2), ("gear_right", 1.2, 2.2)):
        leg = ship.part(name, (x, y(s), -1.1))
        leg.join(P.gear_pad(-GROUND-1.1, .3, .07))
        ship.moves(leg, "gear", turn=-85, axis="x", rest=1)
        ship.foot(name, (x, y(s), GROUND))

    # side door that drops to make a ramp
    hinge = HULL.point(6.1, DOOR[2])
    ramp = ship.part("door_entry", hinge)
    ramp.join(HULL.patch(*DOOR, "paint", reg.uv).at(*[-c for c in hinge]))
    ship.moves(ramp, "door_entry", turn=118, axis="y")
    ship.door("door_entry", (hinge[0], hinge[1], FLOOR), (1.18, 2.0), ("cabin", "outside"), airtight=True, seconds=3)
    ship.solid((hinge[0], hinge[1], 0), (.12, 1.2, 2.0), door="door_entry")
    ship.solid((hinge[0]+.86, hinge[1], -1.52), (2.0, 1.18, .06), rot("y", 28), "ramp", "door_entry", "open")
    ship.entry("entry", (hinge[0]+2.6, hinge[1], GROUND), "door_entry")

    # two rooms fitted to the hull; rooms.* also makes the boxes people bump into
    rooms.room(ship, HULL, "cabin", "Cabin", 4.0, 8.9, FLOOR, CEIL, 0, holes=[DOOR])
    rooms.room(ship, HULL, "store", "Store", 1.8, 4.0, FLOOR, CEIL, 0)
    rooms.partition(ship, HULL, 1.8, FLOOR, CEIL)
    rooms.partition(ship, HULL, 4.0, FLOOR, CEIL, [dict(name="door_store", x=.4, w=.9, h=2.0, joins=("store", "cabin"), slide=-1)])
    rooms.partition(ship, HULL, 8.9, FLOOR, .4)            # low wall under the window
    ship.solid((0, y(9.0), .8), (3, .1, .8))
    up = .6                                                # the seat stands on a step, so the pilot sees over the nose
    ins.join(P.box(.8, .8, up, GREY, .02, (-.5, y(8.2), FLOOR+up/2)))
    ins.join(P.seat().at(-.5, y(8.2), FLOOR+up))
    ship.solid((-.5, y(8.2), FLOOR+.6), (.8, .8, 1.2), kind="furniture")
    ship.seat("seat_pilot", (-.5, y(8.2), FLOOR+up+.52), (-.5, y(8.3), FLOOR+up+1.25), "pilot")
    for name, s in (("light_store", 2.9), ("light_cabin", 6.4)):
        ins.join(P.strip_light(1.2).at(0, y(s), CEIL))
        ship.lamp(name, (0, y(s), CEIL-.15))
    if fine():
        ins.join(P.crate().at(-.8, y(3), FLOOR))
        ins.join(P.extinguisher().at(1.3, y(4.9), FLOOR+.3))
    ship.crate_slot((-.8, y(3), FLOOR))
    ship.solid((-.8, y(3), FLOOR+.6), (1.2, 1.2, 1.2), kind="furniture")
    ship.term("term_power", (1.3, y(7.6), .2), "power", (-1, 0, 0))
    ship.shape("hull", [HULL.point(s, q) for s in (.8, 3, 8.5, 11, 12) for q in (0, .12, .25, .38, .5, .62, .75, .88)])
    return ship
