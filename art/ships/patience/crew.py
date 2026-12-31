"""Inside the Patience: the hangar, four crew decks round one stair behind it, and the tower over them.

  deck 5 (hangar floor)  hangar, stair, fuel_dock, magazine, engine_deck, port_passage, port_lock
  deck 4                 ready_room, flight_control, both looking over the hangar
  deck 3                 galley, stores
  deck 2                 bunks, sick_bay, washroom
  tower                  captains_cabin, bridge, reached by the lift or its ladder
"""
import math
import numpy as np
from shipkit import T, chain, fine, prims as P, rot
from shipkit.mats import STEEL, pal
from stoat import ostrell as O
from . import decks as D

D5, D4, D3, D2, CAP, BRIDGE = -16.5, -13.0, -9.5, -6.0, 23.3, 26.8
TOP5 = -3.5                                                      # hangar ceiling
STAIR = (-4.7, -62.1, -1.9, -58.0)                               # hole in decks 2 to 4: x0, y0, x1, y1
LIFT = (2.0, -65.6, 4.4, -63.2)


def fit(ship, wreck):
    dk, put = D.Decks(ship), lambda *a, **k: O.put(ship, *a, **k)
    ins, term = ship.inside, ship.term

    door = dk.door
    door("door_hangar_stair", 0, -56, D5, "y", 2.0, 2.4, ("hangar", "stair"), True)
    door("door_fuel_dock", -20, -56, D5, "y", 3.4, 3.0, ("hangar", "fuel_dock"), True)
    door("door_magazine", 16, -56, D5, "y", 3.4, 3.0, ("hangar", "magazine"), True, slide=-1)
    door("door_fuel_stair", -5, -57.1, D5, "x", 1.1, 2.1, ("fuel_dock", "stair"), slide=-1)
    door("door_magazine_stair", 5, -57.1, D5, "x", 1.1, 2.1, ("stair", "magazine"), slide=-1)
    door("door_engine_deck", 0, -66, D5, "y", 1.6, 2.3, ("stair", "engine_control"), True, slide=-1)
    door("way_engine_deck", 0, -72.12, D5, "y", 3.0, 2.6, ("engine_control", "engine_deck"), leaf=False)
    door("door_port_passage", -34.5, -6, D5, "y", 1.2, 2.1, ("hangar", "port_passage"), True)
    door("door_port_lock_inner", -34.5, 18, D5, "y", 1.2, 2.1, ("port_passage", "port_lock"), True)
    for z, port, star in ((D4, "ready_room", "flight_control"), (D3, "galley", "stores"), (D2, "bunks", "sick_bay")):
        door(f"door_{port}", -5, -57.1, z, "x", 1.1, 2.1, ("stair", port), slide=-1)
        door(f"door_{star}", 5, -58.2, z, "x", 1.1, 2.1, ("stair", star), slide=-1)
    door("door_washroom", 0, -66, D2, "y", .95, 2.1, ("stair", "washroom"), slide=-1)
    door("door_captains_cabin", -2, -64.6, CAP, "x", .95, 2.1, ("tower_landing", "captains_cabin"), slide=1)

    # ---------------------------------------------------------- hangar
    yh = (-52, -10, -16.3, -5.0)
    openings = [("x+", *yh), ("x-", -55.9, -10, -16.3, TOP5-.05) if wreck else ("x-", *yh)]
    views = [("y-", 6, 16, -12.1, -10.4), ("y-", -16, -6, -12.1, -10.4), ("y-", -15.6, -6.4, -8.6, -7.2)]
    dk.room("hangar", "Hangar", -42, 42, -56, -6, D5, TOP5, 5, "armourdark", windows=views, openings=openings, dado=None,
            floor_holes=[(-5, -53, 5, -12)], lamps=(0, 0), posts=6, pipes=False)
    hangar(ship, dk, put, wreck)
    dk.room("port_passage", "Port passage", -36, -33, -6, 18, D5, -13.6, 5, lean=("x-", "x+"), lamps=(1, 5), walk=[(-34.9, -34.1, -5.8, 17.8)])
    dk.room("port_lock", "Port lock", -42.2, -33, 18, 22, D5, -13.6, 5, openings=[("x-", 19.4, 20.6, D5, -14.2)], lamps=(2, 1), walk=[(-42, -34, 19.6, 20.4)])
    for i in range(4):
        x = -39.6+i*1.1
        put(D.lockers(.9, 2.0, .42, 1, 1), x, 21.6, D5, (.9, .42, 2.0))
    term("term_port_lock", (-41.6, 18.35, -15.2), "door", (0, 1, 0))
    ins.join(P.box(.3, .1, .4, O.ORANGE, .02, (-41.6, 18.2, -15.2)))

    # ---------------------------------------------------------- the stair
    dk.room("stair", "Stair", -5, 5, -66, -56, D5, D2+3.1, 5, floor_holes=(), lamps=(0, 0), pipes=False, posts=2.5,
            ceil_holes=[(1.4, -65.9, 4.9, -60.1)])
    for z in (D4, D3, D2):
        for u0, u1, v0, v1 in D.grid((-5, 5), (-66, -56), [STAIR, LIFT]):
            ins.add([(u0, v0, z), (u1, v0, z), (u1, v1, z), (u0, v1, z)], [(0, 1, 2, 3)], "deckdark")
            ins.add([(u0, v1, z-.2), (u1, v1, z-.2), (u1, v0, z-.2), (u0, v0, z-.2)], [(0, 1, 2, 3)], "darkmetal")
            ship.solid(((u0+u1)/2, (v0+v1)/2, z-.1), (u1-u0+.04, v1-v0+.04, .2), kind="floor")  # lapped, so no seam
        for x0, y0, x1, y1 in (STAIR, LIFT):                     # edges of the holes
            for a, b in (((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0))):
                ins.join(O.beam((*a, z-.1), (*b, z-.1), .06, O.YELLOW, .24))
        dk.rail((STAIR[2]+.05, STAIR[3]), (STAIR[2]+.05, STAIR[1]-.05), (STAIR[0], STAIR[1]-.05), z=z)
        dk.rail((LIFT[0], LIFT[3]+.05), (LIFT[2]+.4, LIFT[3]+.05), z=z)
    for z in (D5, D4, D3):
        dk.flight(-3.98, -58.0, -60.7, z, 1.75)
        dk.flight(-2.58, -60.7, -58.0, z+1.75, 1.75)
        ins.join(P.box(2.8, 1.4, .06, "grate", 0, (-3.3, -61.4, z+1.72)))
        ship.solid((-3.3, -61.4, z+1.70), (2.8, 1.4, .12), kind="floor")
    for z, t in ((D5, "5"), (D4, "4"), (D3, "3"), (D2, "2")):
        top = z+3.3
        for x, y in ((0, -57), (0.4, -63.4)):
            O.square_lamp(ship, f"light_stair_{t}_{'a' if y > -60 else 'b'}", x, y, top if z != D2 else z+3.1, 3.2, 8)
        ins.join(P.box(.9, .03, .9, O.ORANGE, .01, (2.6, -56.13, z+1.7)))
        n = int(t)
        for i in range(n):                                       # deck number as bars, readable in the dark
            ins.join(P.box(.09, .02, .5, O.TAG, 0, (2.6+(i-(n-1)/2)*.16, -56.155, z+1.7)))
        O.alert_lamp(ship, 4.82, -59.6, z+2.3, 1)
    O.fuses(ship, "term_fuses", 4.84, -61.4, D5+1.3, 1)
    ins.join(P.extinguisher().at(-4.8, -65.6, D5+.02))

    # ---------------------------------------------------------- shaft, landing, lift
    dk.room("tower_shaft", "Tower shaft", 1.4, 5.0, -66, -60, D2+3.1, CAP-.25, 1, lamps=(0, 0), posts=0, pipes=False,
            ceil_holes=[(1.4, -66, 5, -60)], floors=False, record=False, dado=None)
    for i in range(6):
        z = D2+5+i*4.4
        ins.join(P.box(.05, .5, .12, "light", 0, (1.53, -62, z)))
        ship.lamp(f"light_shaft_{i+1}", (2.0, -62, z), "#F4F6FF", .7, 6)
        for a, b in (((1.5, -65.9), (4.9, -65.9)), ((1.5, -60.1), (4.9, -60.1))):
            ins.join(O.beam((*a, z), (*b, z), .14, O.RIB))
    hatch = (3.6, -61.8, 4.9, -60.5)
    dk.room("tower_landing", "Tower landing", -2, 5, -66, -60, CAP, BRIDGE-.25, 1, lamps=(1, 2), pipes=False,
            floor_holes=[LIFT, hatch], ceil_holes=[(-2, -61.9, -.8, -60.6), LIFT], lean=("y+",))
    dk.lift("lift_main", *(LIFT[0], LIFT[2], LIFT[1], LIFT[3]), [D5, D4, D3, D2, CAP, BRIDGE])
    dk.rail((LIFT[0], LIFT[3]+.05), (LIFT[2]+.4, LIFT[3]+.05), z=CAP)
    dk.rail((hatch[0]-.05, hatch[3]+.05), (hatch[2], hatch[3]+.05), z=CAP)
    ins.join(P.ladder(CAP-D2+1.1, .46, O.YELLOW, .3 if fine() else 1).turned("z", -90).at(4.8, -61.2, D2))
    ship.ladder("ladder_shaft", (4.35, -61.2, D2), (3.2, -61.2, CAP), (1, 0, 0))
    ins.join(P.ladder(BRIDGE-CAP+1.1, .46, O.YELLOW).turned("z", 90).at(-1.82, -61.2, CAP))
    ship.ladder("ladder_bridge", (-1.35, -61.2, CAP), (-.45, -61.2, BRIDGE), (-1, 0, 0))

    fuel_dock(ship, dk, put, wreck)
    magazine(ship, dk, put, wreck)
    engine_deck(ship, dk, put, wreck)
    middle_decks(ship, dk, put, wreck)
    galley_and_stores(ship, dk, put, wreck)
    captain(ship, dk, put, wreck)
    bridge(ship, dk, put, wreck)
    dk.hang_doors()


def hangar(ship, dk, put, wreck):
    ins = ship.inside
    for x in (-34, -21, 21, 34, -8, 8):                          # deep roof beams along the ship
        ins.join(P.box(.5, 49.6, .9, O.RIB, .04, (x, -31, TOP5-.45)))
    for y in np.arange(-52, -6, 7):
        ins.join(P.box(83.6, .35, .5, O.DGREY, 0, (0, y, TOP5-.25)))
    for i, x in enumerate((-27.5, -14.5, 0, 14.5, 27.5)):
        for j, y in enumerate((-46, -31, -16)):
            ins.join(P.box(3.0, .7, .2, O.BLACK, .02, (x, y, TOP5-.75))).join(P.box(2.8, .5, .03, "light", 0, (x, y, TOP5-.86)))
            if (i+j) % 2 == 0:
                ship.lamp(f"light_hangar_{i+1}_{j+1}", (x, y, TOP5-1.6), "#EEF2FF", 26, 30)
    for s in (-1, 1):
        for y in (-52.8, -9.2):                                  # door posts with hazard stripes and red lamps
            if wreck and s < 0 and y < -20:
                continue
            ins.join(P.box(.8, .8, 12.4, O.RIB, .06, (s*41.4, y, -10.3)))
            for k in range(9):
                ins.join(P.box(.84, .84, .5, O.YELLOW if k % 2 else O.BLACK, 0, (s*41.4, y, -16.2+k*.5)))
            ins.join(P.box(.3, .4, .5, "lightred", .04, (s*40.9, y, -10)))
        ins.join(P.box(.5, 42, .02, O.YELLOW, 0, (s*40.6, -31, D5+.01)))
        for y0 in (-51, -29.5):                                  # parking boxes: 18 m, room for a crewed Stoat across two
            for x in (10, 38):
                ins.join(P.box(.18, 18.5, .02, O.TAG, 0, (s*x, y0+9.25, D5+.01)))
            for yy in (y0, y0+18.5):
                ins.join(P.box(28, .18, .02, O.TAG, 0, (s*24, yy, D5+.01)))
            for r in (-3, 3):
                ins.join(P.box(1.4, .18, .02, O.YELLOW, 0, (s*24+r, y0+9.2, D5+.01)))
        ins.join(P.box(.2, 41, .02, O.YELLOW, 0, (s*5.5, -32.5, D5+.01)))
        dk.rail((s*5.3, -53.2), (s*5.3, -46), z=D5)
    # overhead crane, cable and hook
    ins.join(P.box(30, 1.1, 1.0, O.YELLOW, .06, (24, -27, TOP5-1.4))).join(P.box(2, 1.8, .9, O.DGREY, .06, (19, -27, TOP5-2.2)))
    ins.join(P.rod((19, -27, TOP5-2.6), (19, -27, -9.4), .04, STEEL, 6)).join(P.box(.5, .3, .6, O.YELLOW, .06, (19, -27, -9.6)))
    if fine():                                                   # pipes and cable trays down the aft wall
        for x in (-37, -35.6, 27, 35, 36.2):
            ins.join(P.rod((x, -55.7, D5), (x, -55.7, TOP5), .14, O.RED if x == 35 else "bare", 10))
        for z in (-9.9, -13.0):
            for a, b in ((-41.5, -19), (19, 41.5)):
                ins.join(P.box(b-a, .4, .12, O.DGREY, 0, ((a+b)/2, -55.7, z)))
    # stores, carts and crates along the walls
    for i, x in enumerate((-38, -36.5, 9, 10.5, 24, 25.5, 27, 30)):
        put(D.lockers(1.4, 2.1, .6, 2, 3), x, -55.4, D5, (1.4, .6, 2.1), 180)
    cr = ("#2F5A47", "#7D8680", "#A9834A", "#6E7F88")
    stacks = [(30+(i % 4)*1.5, -8+-(i//4)*1.5, 0) for i in range(8)]+[(31.5, -8, 1.2), (33, -8, 1.2), (30, -9.5, 1.2)]+[(-14+i*1.5, -7.6, 0) for i in range(4)]
    for i, (x, y, z) in enumerate(stacks):
        if wreck and i % 3 == 1:
            continue
        c = P.crate(cr[i % 4])
        t = 7*((i*37) % 5-2)*(1 if wreck else .15)
        put(c, x, y, D5+z, (1.2, 1.2, 1.2), t)
        if z == 0:
            ship.crate_slot((x, y, D5))
    for i, (x, y, t) in enumerate(((12, -50, 20), (-12, -30, 80), (28, -30, -30), (-30, -12, 10))):
        put(D.cart(), x, y, D5, (1.1, .6, .9), t)
    ship.term("term_ramp", (5.3, -45.2, D5+1.2), "door", (1, 0, 0))
    ins.join(P.box(.16, .3, 1.2, O.DGREY, .02, (5.3, -45.4, D5+.6))).join(P.box(.1, .22, .16, "lightgreen", .01, (5.36, -45.4, D5+1.2)))
    for s, tag in ((1, "right"), (-1, "left")):
        ship.term(f"term_hangar_door_{tag}", (s*40.8, -8.2, D5+1.3), "door", (-s, 0, 0))
        ins.join(P.box(.2, .4, .6, O.ORANGE, .02, (s*41.6, -8.2, D5+1.3)))
    for s in (-1, 1):
        for y in (-41.75, -20.25):
            ship.mark(f"park_{'left' if s < 0 else 'right'}_{'aft' if y < -30 else 'fore'}", (s*24, y, D5))
    if wreck:                                                    # torn floor plates and hanging cable by the hole
        rng = np.random.default_rng(4)
        for i in range(9 if fine() else 0):
            x, y = rng.uniform(-41, -33), rng.uniform(-54, -28)
            pts = [(x, y, TOP5-.3)]
            for k in range(4):
                pts.append(tuple(np.add(pts[-1], (rng.uniform(-.8, .5), rng.uniform(-.7, .7), -rng.uniform(.6, 1.5)))))
            ins.join(P.tube(pts, .05, (O.BLACK, O.RED, "bare")[i % 3], 6, .3))
        for i in range(8):
            x, y = rng.uniform(-41, -30), rng.uniform(-52, -26)
            ins.join(P.box(rng.uniform(.5, 2), rng.uniform(.5, 2), .08, ("darkmetal", "bare")[i % 2], 0).moved(chain(T(x, y, D5+.1), rot("z", rng.uniform(0, 90)), rot("x", rng.uniform(-8, 8)))))
        ship.entry("entry", (-41, -44, D5))


def fuel_dock(ship, dk, put, wreck):
    ins = ship.inside
    dk.room("fuel_dock", "Fuel dock", -30, -5, -72, -56, D5, -13.2, 5, lamps=(4, 2), lean=("y-",), walk=[(-20.6, -19.4, -71, -56.3)])
    for i, x in enumerate((-27, -23.4, -16.6, -13)):             # four cradles, for the four tanks of delivery four
        c = P.box(2.6, 3.6, .03, O.YELLOW, 0, (0, 0, .015)).join(P.box(2.4, 3.4, .035, "deckdark", 0, (0, 0, .018)))
        put(c, x, -64, D5)
        if wreck:
            for y in (-.8, .8):
                put(P.box(1.7, .18, .5, O.YELLOW, .02, (0, 0, .25)), x, -64+y, D5, (1.7, .18, .5))
        else:
            put(D.tank(), x, -64, D5, (1.7, 3.0, 1.9))
        ship.mark(f"fuel_tank_{i+1}", (x, -64, D5+.25))
        ins.join(P.tube([(x, -71.6, D5+.8), (x, -70.6, D5+.8), (x, -70.2, D5+.2), (x+.3, -67.5, D5+.1), (x, -65.9, D5+.9 if not wreck else D5+.1)], .09, O.BLACK, 8, .5))
        ins.join(P.rod((x, -71.6, D5+.4), (x, -71.6, D5+2.4), .12, O.RED, 12)).join(D.valve(.2).turned("z", 180).at(x, -71.45, D5+1.4))
        ship.term(f"term_tank_{i+1}", (x, -71.2, D5+1.3), "fuel", (0, 1, 0))
        ship.crate_slot((x, -64, D5))
    put(O.console(1.4), -7, -70.9, D5, (1.4, .5, .9))
    O.screen(ship, "screen_fuel_dock", (-7, -71.1, D5+1.4), (0, 1, .1), .7, .42)
    ship.term("term_fuel_dock", (-7, -70.6, D5+1.0), "fuel", (0, 1, 0))
    put(D.shelf(2.4, 2.1, .5, 4, 8), -28, -56.5, D5, (2.4, .5, 2.1))


def magazine(ship, dk, put, wreck):
    ins = ship.inside
    dk.room("magazine", "Magazine", 5, 27, -72, -56, D5, -13.2, 5, lamps=(3, 2), lean=("x+", "y-"), walk=[(15.4, 16.6, -71, -56.3)])
    for i, x in enumerate((10, 13, 19, 22)):
        for k in range(1 if wreck and i % 2 else 3):
            ins.join(D.torpedo().at(x, -65.5, D5+.3+k*.75))
        for y in (-1.4, 1.4):
            ins.join(P.box(.12, .16, 2.5, O.YELLOW, .01, (x-.42, -65.5+y, D5+1.25))).join(P.box(.12, .16, 2.5, O.YELLOW, .01, (x+.42, -65.5+y, D5+1.25)))
            for k in range(3):
                ins.join(P.box(.8, .16, .08, O.DGREY, 0, (x, -65.5+y, D5+.26+k*.75)))
        ship.solid((x, -65.5, D5+1.25), (.96, 4.4, 2.5), kind="furniture")
        ship.mark(f"torpedo_rack_{i+1}", (x, -65.5, D5+.3))
    O.station(ship, "loader", 8, -69.6, D5, "x-")
    ins.join(P.box(20, .3, .3, O.YELLOW, .03, (16, -62.4, D5+3.0))).join(P.box(.6, .5, .5, O.DGREY, .04, (13, -62.4, D5+2.8)))
    put(O.gunrack(2.4, 10), 23, -56.35, D5, (2.4, .5, 1.6))


def engine_deck(ship, dk, put, wreck):
    ins = ship.inside
    z = D5
    # the fuel dock and the magazine stand either side of the control room, so the wide deck starts behind them
    dk.room("engine_control", "Engine control", -4.7, 4.7, -72, -66, z, -13.2, 5, lamps=(2, 1), walk=[(-1.0, 1.0, -72, -66.4)])
    dk.room("engine_deck", "Engine deck", -13, 13, -106, -72.24, z, -10.0, 5, lamps=(3, 4), energy=2.6, reach=11, posts=4, pipes=False,
            walk=[(-1.0, 1.0, -78, -72.3), (4.4, 5.8, -103.5, -74), (-5.8, -4.4, -103.5, -74)])
    O.bay(ship, "reactor", 0, -83, z, (4.2, 7, 3.4), 180, reach=1.6)
    O.bay(ship, "long_drive", 0, -95, z, (3.6, 8, 3.2), 180, reach=1.6)
    O.bay(ship, "engines", 0, -104.6, z, (8, 2.0, 3.2), 180, reach=1.6)
    O.bay(ship, "shield", -11, -75.4, z, (3.0, 4, 3.0), 90, reach=1.6)
    O.bay(ship, "cooler", 11, -75.4, z, (3.0, 4, 3.0), -90, reach=1.6)
    O.bay(ship, "tanks", -10.6, -93, z, (3.2, 10, 3.2), 180, reach=1.6)
    O.bay(ship, "air_plant", -11, -81.5, z, (2.6, 3, 2.6), 90, reach=1.6)
    for i, y in enumerate((-81, -86, -91, -96)):                 # four fuel lines, each with valve, vent and cap
        x = 12.35
        ins.join(P.rod((x, y, z), (x, y, -10.05), .22, "bare", 16))
        for zz in (z+.5, z+2.4, z+4.5):
            ins.join(P.cyl(.32, .14, O.DGREY, 16).at(x, y, zz))
        ins.join(P.box(.05, .7, .3, O.RED, .01, (x-.24, y, z+1.9)))
        ins.join(D.valve(.28).turned("z", -90).at(x-.2, y, z+1.25))
        ins.join(P.tube([(x, y+.2, z+.9), (x-.45, y+.45, z+.9), (x-.45, y+.45, z+.35)], .06, O.YELLOW, 8, .12)).join(P.cyl(.1, .1, O.RED, 10).at(x-.45, y+.45, z+.25))
        ship.term(f"term_fuel_line_{i+1}", (x-.4, y, z+1.25), "valve", (-1, 0, 0))
        ship.solid((x, y, z+1.5), (.6, .6, 3.0), kind="furniture")
        ship.mark(f"fuel_line_{i+1}", (x, y, z+1.2))
    if fine():
        for x in (-7, -6.5, 6.6, 7.2, 7.7):
            ins.join(P.rod((x, -105.8, -10.5), (x, -72.6, -10.5), .16 if abs(x) in (7, 7.2) else .09, (O.RED, "bare", O.YELLOW, "bare", "darkmetal")[int(abs(x)*10) % 5], 10))
        for y in range(-104, -73, 5):
            ins.join(P.box(25.6, .3, .45, O.DGREY, 0, (0, y, -10.25)))
    O.station(ship, "engineer_2", 2.6, -69.0, z, "x+")
    fix_role(ship, "engineer")
    O.fuses(ship, "term_fuses_engine", -4.6, -69.6, z+1.3, -1)
    ship.term("term_power", (3.5, -69.0, z+1.1), "power", (-1, 0, 0), 1.6)
    put(D.lockers(1.8, 2.0, .5, 3, 3), -3.4, -66.45, z, (1.8, .5, 2.0))
    put(D.cart(), 8.6, -100, z, (1.1, .6, .9), 40)
    ins.join(P.extinguisher().at(2.0, -66.3, z+.02))
    # hazard lines round the machines, trunking from each to the ceiling, floor pipes with step-overs
    for x, y, w, l in ((0, -83, 4.2, 7), (0, -95, 3.6, 8), (-11, -75.4, 4, 3), (11, -75.4, 4, 3), (-10.6, -93, 3.2, 10), (-11, -81.5, 3, 2.6)):
        for e in (-1, 1):
            ins.join(P.box(.12, l+1.0, .012, O.YELLOW, 0, (x+e*(w/2+.45), y, z+.006))).join(P.box(w+1.0, .12, .012, O.YELLOW, 0, (x, y+e*(l/2+.45), z+.006)))
        ins.join(P.box(min(w, 2)*.5, min(l, 3)*.5, 3.4, "darkmetal", 0, (x, y, -11.7))).join(P.box(min(w, 2)*.6, min(l, 3)*.6, .3, O.ORANGE, 0, (x, y, -12.9)))
    for s, y in ((1, -78), (1, -98.5), (-1, -86.8)):
        for k in range(3):
            ins.join(P.rod((s*2.3, y+k*.28, z+.12), (s*8.9, y+k*.28, z+.12), .1, (O.RED, "bare", O.YELLOW)[k], 8))
        ins.join(P.box(1.4, 1.3, .3, "grate", 0, (s*5.1, y+.28, z+.15)))
        ship.solid((s*5.1, y+.28, z+.15), (1.4, 1.3, .3), kind="floor")
    for y in (-73.5, -89, -101):                                 # a gantry over the machines
        ins.join(P.box(25.6, .35, .35, O.YELLOW, 0, (0, y, -11.0)))
    ins.join(P.box(1.0, 28, .06, "grate", 0, (4.0, -87, -11.4)))
    for y in np.arange(-101, -72, 3.5):
        ins.join(P.rod((3.5, y, -11.4), (3.5, y, -10.3), .02, O.ORANGE, 5)).join(P.rod((4.5, y, -11.4), (4.5, y, -10.3), .02, O.ORANGE, 5))
    for x in (3.5, 4.5):
        ins.join(P.rod((x, -101, -10.4), (x, -73, -10.4), .02, O.ORANGE, 5))
    for x, y in ((-3.2, -89), (3.2, -89)):
        put(O.console(1.4), x, y, z, (1.4, .5, .9), 90 if x > 0 else -90)


def fix_role(ship, role):
    ship.data["seats"][-1]["role"] = role


def middle_decks(ship, dk, put, wreck):
    ins = ship.inside
    # deck 4: pilots wait here, controllers work across the stair
    z, top = D4, D4+3.1
    dk.room("ready_room", "Ready room", -17, -5, -66, -56, z, top, 4, windows=[("y+", -16, -6, -12.1, -10.4)], lamps=(3, 2), lean=("x-", "y-"))
    for i in range(3):
        for j in range(4):
            x, y = -14.6+j*1.9, -64.0+i*1.7
            put(O.seat(), x, y, z, (.5, .55, .55), 90)
            if i == 0 or j == 0:
                ship.seat(f"seat_ready_{i*4+j+1}", (x, y, z+.52), (x, y, z+1.25), "passenger", (-1, 0, 0))
    O.screen(ship, "screen_briefing", (-16.7, -61.5, z+1.0), (1, 0, 0), 1.6, .8)
    put(D.lockers(3.0, 2.0, .5, 5, 2), -7.4, -65.7, z, (3.0, .5, 2.0), 180)
    put(O.gunrack(1.2, 6), -5.32, -60.5, z, (1.2, .4, 1.6), -90)
    dk.room("flight_control", "Flight control", 5, 17, -66, -56, z, top, 4, windows=[("y+", 6, 16, -12.1, -10.4)], lamps=(3, 2), lean=("x+", "y-"), energy=.8)
    for i, x in enumerate((8.4, 11, 13.6)):
        low_station(ship, f"controller_{i+1}", x, -58.6, z)
    put(O.table(2.4, 1.3, .9), 11, -62.4, z, (2.4, 1.3, .9))
    ins.join(P.box(2.1, 1.0, .02, "screen", 0, (11, -62.4, z+.94))).join(P.box(.5, .27, .06, O.GREY, .02, (10.5, -62.3, z+.98))).join(P.box(.3, .15, .05, O.ORANGE, .02, (11.5, -62.6, z+.98)))
    put(D.lockers(2.4, 1.9, .45, 4, 3), 14, -65.65, z, (2.4, .45, 1.9), 180)

    # deck 2: where ninety-six people slept
    z, top = D2, D2+2.9
    dk.room("bunks", "Bunks", -22, -5, -70, -56, z, top, 2, lamps=(4, 2), energy=.7, lean=("x-",), walk=[(-21, -5.2, -57.6, -56.6), (-21, -5.2, -64.4, -63.4)])
    n = 0
    for row, y in enumerate((-60.2, -67.9)):
        for i in range(5):
            x = -20.6+i*3.1
            for k in (0, 1):
                b = O.bunks(3, .8, 1.95, .82, .28)
                put(b if k else b.mirrored(), x+(.42 if not k else -.42)+.0, y, z, (.8, 1.95, 2.3))
                n += 3
            put(D.lockers(1.6, 2.1, .4, 4, 2), x, y+(1.3 if row else -1.3), z, (1.6, .4, 2.1), 180 if row else 0)
    dk.room("sick_bay", "Sick bay", 5, 15.6, -66, -56, z, top, 2, "lining", lamps=(3, 2), lean=("x+",), walk=[(5.2, 15, -59.2, -58.2)])
    for i, x in enumerate((8.6, 11.2, 13.8)):
        put(O.medbed(), x, -64.7, z, (.9, 2.1, .9), 180)
        ins.join(P.rod((x+1.3, -65.6, z+2.3), (x+1.3, -62.6, z+2.3), .015, STEEL, 6)).join(P.box(.04, 1.1, 2.0, pal("#8FA39A", .95), .02, (x+1.3, -65.0, z+1.3)))
        ship.term(f"term_medbed_{i+1}", (x, -63.6, z+.8), "bed", (0, 1, 0))
    put(O.counter(2.6), 12.5, -56.5, z, (2.6, .62, .94))
    put(D.lockers(1.6, 1.9, .42, 3, 4, "lining"), 9.2, -56.4, z, (1.6, .42, 1.9))
    put(D.lockers(2.0, 1.9, .42, 3, 4, "lining"), 15.2, -60.8, z, (2.0, .42, 1.9), -90)
    put(O.table(1.3, .7), 8.4, -60.6, z, (1.3, .7, .8), 90)
    put(D.cart(), 12.4, -61.8, z, (1.1, .6, .9), 15)
    ins.join(P.box(.06, 1.2, 1.2, O.TAG, .02, (15.44, -57.4, z+1.7))).join(P.box(.02, .9, .28, O.RED, 0, (15.40, -57.4, z+1.7))).join(P.box(.02, .28, .9, O.RED, 0, (15.40, -57.4, z+1.7)))
    dk.room("washroom", "Washroom", -5, 5, -74, -66, z, top, 2, "lining", lamps=(2, 1), lean=("y-",))
    for i in range(4):
        x = -3.7+i*2.45
        put(O.washroom(), x, -73.5, z, (1.1, .5, 1.0), 180)
        if i < 3:
            ins.join(P.box(.05, 1.6, 2.0, O.RIB, .01, (x+1.22, -73.0, z+1.0)))
            ship.solid((x+1.22, -73.0, z+1.0), (.06, 1.6, 2.0))
    for i, y in enumerate((-71.0, -69.6, -68.2)):                # showers
        for s in (-1, 1):
            ins.join(P.box(.9, .9, .06, "bare", .01, (s*4.4, y, z+.03))).join(P.tube([(s*4.84, y, z+1.0), (s*4.84, y, z+2.1), (s*4.5, y, z+2.15)], .014, STEEL, 6, .06))
            ins.join(P.box(.9, .04, 1.9, "glassclear", 0, (s*4.4, y+.6, z+1.0)))


def low_station(ship, role, x, y, z, raise_=0.0, w=1.3):
    """Seat facing the nose with its screens kept under the eye line, for people who look out of a window."""
    put = lambda *a: O.put(ship, *a)
    if raise_:
        ship.inside.join(P.box(1.0, 1.1, raise_, O.DGREY, .02, (x, y-.05, z+raise_/2)))
        ship.solid((x, y-.05, z+raise_/2), (1.0, 1.1, raise_), kind="floor")
    put(O.seat(), x, y, z+raise_, (.5, .55, .55))
    put(O.console(w), x, y+.92, z+raise_*.4, (w, .45, .8))
    for i, e in enumerate((-1, 0, 1) if w > 1.2 else (-.5, .5)):
        O.screen(ship, f"screen_{role}_{i+1}", (x+e*.42, y+1.08, z+raise_*.4+.98), (-e*.35, -1, .5), .39, .26)
    ship.seat(f"seat_{role}", (x, y, z+raise_+.52), (x, y+.05, z+raise_+1.25), "crew")


def galley_and_stores(ship, dk, put, wreck):
    ins, z, top = ship.inside, D3, D3+3.1
    dk.room("galley", "Galley", -17, -5, -70, -56, z, top, 3, windows=[("y+", -15.6, -6.4, -8.6, -7.2)], lamps=(3, 3), lean=("x-",), bare=[("x+", -61.0, -58.2)])
    # the long table
    tx = -12.4
    top_ = P.box(1.1, 8.4, .06, "wood", .02, (0, 0, .76))
    for y in (-3.4, 0, 3.4):
        top_.join(P.box(.7, .12, .73, O.DGREY, .02, (0, y, .365)))
    put(top_, tx, -62.6, z, (1.1, 8.4, .8))
    for s in (-1, 1):
        put(O.bench(8.2, .36), tx+s*.95, -62.6, z, (8.2, .36, .46), 90)
        for i in range(0, 5):
            y = -66+i*1.7
            if i in (1, 3) or not wreck:
                ins.join(P.lathe([(.0, .0), (.11, .0), (.14, .03)], O.TAG, 14).at(tx+s*.3, y, z+.795))
    for y in (-61.0, -64.5):
        ins.join(O.mug().at(tx+.2, y, z+.79))
    put(O.counter(4.6), -13.5, -69.55, z, (4.6, .62, .94), 180)
    # the kettle the story turns on, by itself on the end of the counter
    kx, kz = -10.9, z+.93
    put(D.lockers(.9, .88, .6, 1, 1).join(P.box(.92, .64, .05, "bare", .01, (0, 0, .905))), kx+.1, -69.55, z, (.9, .62, .94), 180)
    ins.join(P.cyl(.13, .03, O.BLACK, 16).at(kx, -69.5, kz)).join(P.lathe([(.1, 0), (.125, .03), (.11, .16), (.04, .21), (0, .22)], pal("#8B3A2C", .3, .2), 20, True).at(kx, -69.5, kz+.03))
    ins.join(P.tube([(kx-.09, -69.5, kz+.17), (kx-.11, -69.5, kz+.32), (kx+.11, -69.5, kz+.32), (kx+.09, -69.5, kz+.17)], .011, O.BLACK, 6, .05)).join(P.rod((kx, -69.4, kz+.1), (kx, -69.26, kz+.19), .018, pal("#8B3A2C", .3, .2), 8))
    ship.term("term_kettle", (kx, -69.25, kz+.1), "kettle", (0, 1, 0))
    ship.mark("kettle", (kx, -69.5, kz+.1))
    put(D.lockers(1.0, 2.0, .5, 2, 3), -16.4, -69.6, z, (1.0, .5, 2.0), 180)
    ins.join(P.box(3.6, .3, .7, "sage", .02, (-13.4, -69.75, z+1.9)))                 # wall cupboards and pans
    for i in range(5):
        ins.join(P.cyl(.10+.02*(i % 3), .06, "bare", 12).turned("x", 90).at(-10.2+i*.42, -69.8, z+1.85)).join(P.box(.03, .02, .2, "bare", 0, (-10.2+i*.42, -69.83, z+2.04)))
    ins.join(P.box(.03, 1.6, 1.0, pal("#7A6A4C", .95), .01, (-5.16, -66.6, z+1.6)))
    # thirty-five hooks by the door, a mug on every one
    ins.join(D.hooks().turned("z", -90).at(-5.13, -59.6, z+.75))
    ship.term("term_mugs", (-5.3, -59.6, z+1.3), "look", (-1, 0, 0))
    ship.mark("hooks", (-5.2, -59.6, z+1.3))
    ins.join(broom().at(-5.35, -61.5, z))
    O.fuses(ship, "term_fuses_galley", -5.16, -64.5, z+1.4, 1)

    dk.room("stores", "Stores", 5, 18, -70, -56, z, top, 3, lamps=(3, 2), energy=.8, lean=("x+",), walk=[(5.3, 17.6, -58.8, -57.6)])
    for i, x in enumerate((8.0, 10.6, 13.2, 15.8)):
        for j, y in enumerate((-62.0, -66.2)):
            what = "sheets" if i == 0 else "boxes"
            put(D.shelf(3.6, 2.2, .55, 4, i*2+j+3, what), x, y, z, (3.6, .55, 2.2), 90)
    # "Look under 'fuel, received'. That's my handwriting."
    put(O.table(1.7, .8), 14.6, -56.9, z, (1.7, .8, .78))
    for i in range(3):
        ins.join(P.box(.21, .3, .006, O.TAG, 0).turned("z", (-8, 3, 12)[i]).at(14.1+i*.42, -56.95, z+.79))
        ship.mark(f"delivery_sheet_{i+1}", (14.1+i*.42, -56.95, z+.8))
    ins.join(P.box(.32, .26, .3, pal("#A9834A", .8), .01, (15.25, -56.75, z+.94))).join(P.tube([(13.95, -56.65, z+.78), (13.95, -56.65, z+1.1), (14.05, -56.8, z+1.22)], .012, O.BLACK, 6, .05)).join(P.cyl(.07, .08, "lightwarm", 12).at(14.05, -56.82, z+1.14))
    ship.lamp("light_stores_desk", (14.1, -56.9, z+1.25), "#FFC98A", .4, 3)
    ship.term("term_sheets", (14.6, -57.35, z+.9), "look", (0, -1, 0))
    put(O.seat(), 14.6, -57.75, z, (.5, .5, .5))
    ship.seat("seat_quartermaster", (14.6, -57.75, z+.52), (14.6, -57.7, z+1.25), "passenger")


def broom():
    """Who sweeps a wreck?"""
    return P.rod((0, 0, .12), (.18, .1, 1.45), .014, "wood", 8).join(P.box(.3, .09, .14, pal("#8A7440", .95), .02, (0, 0, .07)))


def captain(ship, dk, put, wreck):
    ins, z = ship.inside, CAP
    dk.room("captains_cabin", "Captain's cabin", -9, -2, -66, -57, z, BRIDGE-.25, 1, lamps=(1, 2), energy=.6, lean=("x-",), walk=())
    ins.join(P.box(3.4, 3.4, .015, pal("#4A3A34", .95), 0, (-5.2, -61.6, z+.008))).join(P.box(3.0, 3.0, .02, pal("#5B6250", .95), 0, (-5.2, -61.6, z+.01)))
    # desk under the lamp, facing the nose
    d = P.box(1.8, .85, .06, "wood", .012, (0, 0, .75))
    for s in (-1, 1):
        d.join(P.box(.45, .75, .7, "wood", .015, (s*.64, 0, .37)))
        for k in range(3):
            d.join(P.box(.38, .02, .19, "wood", .008, (s*.64, -.385, .14+k*.225))).join(P.handle(.12, "bare", .007, .025).turned("x", 90).at(s*.64, -.395, .14+k*.225))
    put(d, -5.2, -58.4, z, (1.8, .85, .78))
    log = P.box(.24, .32, .035, pal("#5B2A22", .7), .006, (0, 0, .018)).join(P.box(.225, .305, .03, O.TAG, 0, (.004, 0, .02))).join(P.box(.02, .4, .004, O.RED, 0, (.03, -.03, .038)))
    ins.join(log.turned("z", 9).at(-5.25, -58.5, z+.78))
    ship.term("term_log", (-5.25, -58.6, z+.85), "look", (0, -1, 0))
    ship.mark("captains_log", (-5.25, -58.5, z+.8))
    ins.join(P.cyl(.09, .02, "bare", 14).at(-4.5, -58.2, z+.78)).join(P.tube([(-4.5, -58.2, z+.8), (-4.5, -58.2, z+1.15), (-4.65, -58.35, z+1.25)], .012, "bare", 6, .06)).join(P.lathe([(.1, 0), (.03, .12)], O.SAGE, 14).at(-4.67, -58.37, z+1.14)).join(P.cyl(.05, .03, "lightwarm", 10).at(-4.67, -58.37, z+1.15))
    ship.lamp("light_captains_desk", (-4.75, -58.45, z+1.2), "#FFC98A", .5, 3.5)
    ins.join(O.mug("#5F7F86").at(-5.85, -58.2, z+.78))
    put(O.seat(), -5.2, -59.35, z, (.5, .5, .5))
    ship.seat("seat_captains_desk", (-5.2, -59.35, z+.52), (-5.2, -59.3, z+1.25), "passenger")
    put(O.bunks(1, .95, 2.0, .9, .35), -8.0, -64.6, z, (.95, 2.0, .7))
    put(D.lockers(1.4, 2.0, .5, 2, 1), -4.6, -65.65, z, (1.4, .5, 2.0), 180)
    put(D.shelf(1.8, 2.0, .36, 5, 21, "sheets"), -2.35, -61.2, z, (1.8, .36, 2.0), -90)
    # armoured shutter over the window, and the road through the Grindstone on the wall
    ins.join(P.box(1.9, .05, .85, O.RIB, .02, (-5.2, -57.14, z+1.75)))
    for k in range(5):
        ins.join(P.box(1.7, .03, .12, O.DGREY, .01, (-5.2, -57.18, z+1.45+k*.15)))
    ins.join(P.box(1.3, .03, .8, "wood", .01, (-7.7, -57.14, z+1.6))).join(P.box(1.2, .01, .7, pal("#2E3A44", .8), 0, (-7.7, -57.16, z+1.6)))
    for i, (x, y) in enumerate(((-.45, -.2), (-.25, -.05), (0, .02), (.2, .16), (.42, .2))):
        ins.join(P.box(.035, .01, .035, O.ORANGE if i < 4 else "lightwarm", 0, (-7.7+x, -57.17, z+1.6+y)))


def bridge(ship, dk, put, wreck):
    ins, z = ship.inside, BRIDGE
    zt = 29.7
    dk.room("bridge", "Bridge", -8.6, 8.6, -66, -50.6, z, zt, 0, windows=[("y+", -8.2, 8.2, z+.85, z+2.72), ("x-", -57.6, -51, z+.85, z+2.72), ("x+", -57.6, -51, z+.85, z+2.72)],
            floor_holes=[LIFT, (-2, -61.9, -.8, -60.6)], lamps=(3, 3), energy=.55, walk=[(-.6, .6, -60, -55.6)], lean=("y-",))
    dk.rail((LIFT[0], LIFT[3]+.05), (LIFT[2]+.05, LIFT[3]+.05), (LIFT[2]+.05, LIFT[1]-.05), z=z)
    dk.rail((-2.05, -60.55), (-2.05, -61.95), (-.75, -61.95), z=z)
    low_station(ship, "pilot", 0, -53.4, z, .4, 1.5)
    fix_role(ship, "pilot")
    stick = ship.part("stick_pilot", (.42, -53.0, z+1.15), where="inside")
    stick.join(P.rod((0, 0, 0), (0, .02, .13), .012, STEEL, 8)).join(P.box(.04, .05, .11, O.BLACK, .012, (0, .02, .17)))
    ship.moves(stick, "stick", turn=20, axis="x")
    lev = ship.part("lever_throttle", (-.42, -53.1, z+1.15), where="inside")
    lev.join(P.rod((0, 0, 0), (0, 0, .11), .012, STEEL, 8)).join(P.box(.05, .09, .04, O.ORANGE, .012, (0, 0, .13)))
    ship.moves(lev, "lever_throttle", turn=-50, axis="x")
    low_station(ship, "scanner", -3.2, -54.4, z)
    fix_role(ship, "scanner")
    low_station(ship, "engineer", 3.2, -54.4, z)
    fix_role(ship, "engineer")
    for i, (x, y, f) in enumerate(((-6.6, -59.2, "x-"), (-6.6, -62.2, "x-"), (6.6, -59.2, "x+"), (6.6, -62.2, "x+"))):
        O.station(ship, f"gunner_{i+1}", x, y, z, f)
        fix_role(ship, "gunner")
    ins.join(P.box(1.3, 1.3, .2, O.DGREY, .03, (0, -57.4, z+.1)))
    ship.solid((0, -57.4, z+.1), (1.3, 1.3, .2), kind="floor")
    put(O.seat(), 0, -57.4, z+.2, (.5, .55, .55))
    ship.seat("seat_captain", (0, -57.4, z+.72), (0, -57.35, z+1.45), "crew")
    O.bay(ship, "scanner", -5.4, -65.3, z, (2.0, .9, 2.0), 180, reach=1.4)
    O.screen(ship, "screen_plot", (-2.6, -65.6, z+1.45), (0, 1, 0), 1.1, .6)
    O.alert_lamp(ship, -8.4, -58.3, z+2.3, -1)
    O.alert_lamp(ship, 8.4, -58.3, z+2.3, 1)
