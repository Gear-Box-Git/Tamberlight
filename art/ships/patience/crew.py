"""Inside the Patience: the hangar, four crew decks round one stair behind it, and the tower over them.

  deck 5 (hangar floor)  hangar, stair, fuel_dock, magazine, engine_deck, port_passage, port_lock
  deck 4                 ready_room, flight_control, both looking over the hangar
  deck 3                 galley, stores
  deck 2                 bunks, sick_bay, washroom
  tower                  captains_cabin, bridge, reached by the lift or its ladder
"""
import math
import numpy as np
from shipkit import Mesh, T, chain, fine, prims as P, rot
from shipkit.mats import STEEL, pal
from shipkit.print import printed
from stoat import ostrell as O
from . import decks as D, kit as K
from .outfit import words

D5, D4, D3, D2, CAP, BRIDGE = -16.5, -13.0, -9.5, -6.0, 23.3, 26.8
TOP5 = -3.5                                                      # hangar ceiling
STAIR = (-4.7, -62.1, -1.9, -58.0)                               # hole in decks 2 to 4: x0, y0, x1, y1
LIFT = (2.0, -65.6, 4.4, -63.2)
WELL = (2.0, -65.6, 4.54, -63.2)                                 # its hole in the decks, with room for the wheels on their racks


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
    door("way_engine_deck", 0, -72.12, D5, "y", 3.0, 2.6, ("engine_control", "engine_deck"), leaf=False, thick=.121)
    for y in (-72.3075, -71.9325):                               # the way's frame stops 5 cm short of each wall: close that, or you see along between them
        for s in (-1, 1):
            ins.join(P.box(.09, .065, 2.69, O.RIB, 0, (s*1.545, y, D5+1.345)))
        ins.join(P.box(3.0, .063, .088, O.RIB, 0, (0, y, D5+2.6445)))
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
    dk.room("hangar", "Hangar", -42, 42, -56, -6, D5, TOP5, 5, "armourdark", windows=views, openings=openings, dado_h=2.4,
            floor_holes=[(-5, -53, 5, -12)], lamps=(0, 0), posts=6, frame=(.36, .32), pipes=False, dress=False)
    hangar(ship, dk, put, wreck)
    dk.room("port_passage", "Port passage", -36, -33, -6, 18, D5, -13.6, 5, lean=("x-", "x+"), lamps=(1, 5), walk=[(-34.9, -34.1, -5.8, 17.8)])
    dk.room("port_lock", "Port lock", -42.2, -33, 18, 22, D5, -13.6, 5, openings=[("x-", 19.4, 20.6, D5, -14.2)], lamps=(2, 1), walk=[(-42, -34, 19.6, 20.4)])
    put(K.lockers(3.6, 2.0, .42, 4, 1), -38.1, 21.68, D5, (3.6, .42, 2.0))
    put(K.bench(2.4), -38.2, 18.36, D5, (2.4, .36, .46))
    dk.on_wall("y-", 18, -38.2, D5+1.62, suit_hooks())
    dk.keep(-38.2, 18.2, D5+1.6, 1.3)
    term("term_port_lock", (-41.6, 18.35, -15.2), "door", (0, 1, 0))
    dk.on_wall("y-", 18, -41.6, -15.2, K.doorbox())

    # ---------------------------------------------------------- the stair
    ship.room("stair", "Stair", (-5, -66, D5), (5, -56, D2+3.1), 5)
    # you see up the tall shaft to the tower landing: the game cannot find that hole by itself
    ship.shaft(("stair", "tower_landing"), (1.4, 4.9), (-65.9, -60.1), CAP-.25)
    for z, top in ((D5, D4), (D4, D3), (D3, D2), (D2, D2+3.1)):  # one ring of wall for each deck
        last = z == D2
        dk.room("stair", "Stair", -5, 5, -66, -56, z, top, 5, lamps=(0, 0), pipes=False, posts=2.5, floors=False, record=False,
                ceil_holes=[(1.4, -65.9, 4.9, -60.1)] if last else [(-5, -66, 5, -56)], bare=[("x-", -61.9, -57.8), ("y+", 1.9, 3.3), ("x+", -61.8, -61.0), ("y-", -4.1, -2.7)])
    ins.add([(-5, -66, D5), (5, -66, D5), (5, -56, D5), (-5, -56, D5)], [(0, 1, 2, 3)], "deckdark")
    ship.solid((0, -61, D5-.1), (10.04, 10.04, .2), kind="floor")
    for z in (D4, D3, D2):
        for u0, u1, v0, v1 in D.grid((-5, 5), (-66, -56), [STAIR, WELL]):
            ins.add([(u0, v0, z), (u1, v0, z), (u1, v1, z), (u0, v1, z)], [(0, 1, 2, 3)], "deckdark")
            ins.add([(u0, v1, z-.2), (u1, v1, z-.2), (u1, v0, z-.2), (u0, v0, z-.2)], [(0, 1, 2, 3)], "armourdark")
            ship.solid(((u0+u1)/2, (v0+v1)/2, z-.1), (u1-u0+.04, v1-v0+.04, .2), kind="floor")  # lapped, so no seam
        for y, a, b in ((-64.6, -4.9, 1.97), (-61.3, -1.87, 4.9), (-57.4, -4.9, 4.9)):  # beams and a run of pipe under each deck
            ins.join(P.box(b-a, .10, .16, O.DGREY, 0, ((a+b)/2, y, z-.28)))
        for x, r, m in ((-1.3, .05, O.RED), (-1.12, .035, "bare"), (-.95, .025, O.BLACK)):
            ins.join(K.rod((x, -65.9, z-.31), (x, -56.1, z-.31), r, m, 8))
        for hole in (STAIR, WELL):
            rim(ins, hole, z, .24)
        dk.rail((STAIR[2]+.05, STAIR[3]), (STAIR[2]+.05, STAIR[1]-.05), (STAIR[0], STAIR[1]-.05), z=z)
        dk.rail((LIFT[0], LIFT[3]+.05), (LIFT[2]+.4, LIFT[3]+.05), z=z)
    for z in (D5, D4, D3):
        dk.flight(-3.98, -58.0, -60.7, z, 1.75)
        dk.flight(-2.58, -60.7, -58.0, z+1.75, 1.75)
        ins.join(P.box(2.8, 1.4, .06, "grate", 0, (-3.3, -61.4, z+1.72)))
        for y in (-60.74, -62.06):                               # the landing is a frame bolted to the port wall
            ins.join(P.box(2.86, .08, .18, O.DGREY, 0, (-3.3, y, z+1.66)))
        for x in (-4.75, -1.88):
            ins.join(P.box(.08, 1.4, .18, O.DGREY, 0, (x, -61.4, z+1.66)))
        for y in (-60.9, -61.9):
            ins.join(D.bar((-4.86, y, z+.85), (-2.6, y, z+1.6), .07, O.DGREY)).join(P.box(.05, .2, .3, STEEL, 0, (-4.87, y, z+.85)))
        ins.join(K.tube([(-1.90, -60.75, z+1.75), (-1.90, -60.75, z+2.75), (-1.90, -62.05, z+2.75), (-4.8, -62.05, z+2.75)], .02, O.ORANGE, 8, .03)).join(K.rod((-1.90, -60.75, z+2.25), (-1.90, -62.05, z+2.25), .014, O.ORANGE, 6)).join(K.rod((-1.90, -62.05, z+2.25), (-4.8, -62.05, z+2.25), .014, O.ORANGE, 6))
        for x, y in ((-1.90, -62.05), (-3.3, -62.05), (-4.8, -62.05)):
            ins.join(K.rod((x, y, z+1.7), (x, y, z+2.75), .018, O.ORANGE, 6))
        ship.solid((-3.3, -61.4, z+1.70), (2.8, 1.4, .12), kind="floor")
    for z, t in ((D5, "5"), (D4, "4"), (D3, "3"), (D2, "2")):
        top = z+3.3
        for x, y in ((0, -57), (0.4, -63.4)):
            K.square_lamp(ship, f"light_stair_{t}_{'a' if y > -60 else 'b'}", x, y, top if z != D2 else z+3.1, 3.2, 8)
        ins.join(P.box(.9, .03, .9, O.ORANGE, .01, (2.6, -56.115, z+1.7))).join(K.screws(K.corners(.9, .9, 0, .05)).at(2.6, -56.13, z+1.7))
        ins.join(words("DECK", .13, O.TAG).turned("x", 90).at(2.6, -56.133, z+2.0)).join(words(t, .52, O.TAG).turned("x", 90).at(2.6, -56.133, z+1.60))
        dk.keep(2.6, -56.2, z+1.7, .7)
        O.alert_lamp(ship, 4.866, -59.6, z+2.3, 1)
    for z, port, star in ((D5, "FUEL DOCK", "MAGAZINE"), (D4, "READY ROOM", "FLIGHT CONTROL"), (D3, "GALLEY", "STORES"), (D2, "BUNKS", "SICK BAY")):
        dk.on_wall("x-", -5, -57.1, z+2.42, sign(port))
        dk.on_wall("x+", 5, -58.2, z+2.42, sign(star))
        dk.keep(-4.8, -57.1, z+2.42, .9)                         # no pipe up across a sign
        dk.keep(4.8, -58.2, z+2.42, .9)
    dk.on_wall("y+", -56, 0, D5+2.72, sign("HANGAR"))
    dk.on_wall("y-", -66, 0, D5+2.62, sign("ENGINES"))
    dk.on_wall("y-", -66, 0, D2+2.42, sign("WASHROOM"))
    for y, z in ((-56.2, D5+2.72), (-65.8, D5+2.62), (-65.8, D2+2.42)):
        dk.keep(0, y, z, .9)
    for z in (D4, D2):
        dk.on_wall("y-", -66, -3.4, z+1.65, directory())
        put(K.bench(1.6), -3.4, -65.70, z, (1.6, .36, .46))
        dk.keep(-3.4, -65.9, z+1.65, .8)
    K.fuses(ship, "term_fuses", 4.84, -61.4, D5+1.3, 1)
    for z in (D5, D4, D3, D2):
        if z in (D5, D3):
            dk.on_wall("y-", -66, -3.4, z+1.05, K.fire_point())
            dk.keep(-3.4, -65.9, z+1.05, .6)
        dk.keep(4.8, -62.6, z+1.4, 2.8)
    dk.fires |= {"stair", "engine_control", "hangar", "port_lock"}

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
            floor_holes=[WELL, hatch], ceil_holes=[(-2, -61.9, -.8, -60.6), WELL], lean=("y+",))
    dk.lift("lift_main", *(LIFT[0], LIFT[2], LIFT[1], LIFT[3]), [D5, D4, D3, D2, CAP, BRIDGE])
    dk.rail((LIFT[0], LIFT[3]+.05), (LIFT[2]+.4, LIFT[3]+.05), z=CAP)
    dk.rail((hatch[0]-.05, hatch[3]+.05), (hatch[2], hatch[3]+.05), z=CAP)
    for hole, z in ((WELL, CAP), (hatch, CAP), (WELL, BRIDGE), ((-2, -61.9, -.8, -60.6), BRIDGE)):
        rim(ins, hole, z, .25)
    ins.join(P.box(.13, 1.36, .28, O.YELLOW, 0, (-1.955, -61.25, BRIDGE-.146)))     # over the top of the landing's wall
    ins.join(K.ladder(CAP-D2+1.1).turned("z", -90).at(4.8, -61.2, D2))
    ship.ladder("ladder_shaft", (4.35, -61.2, D2), (3.2, -61.2, CAP), (1, 0, 0))
    ins.join(K.ladder(BRIDGE-CAP+1.1).turned("z", 90).at(-1.80, -61.2, CAP))
    ship.ladder("ladder_bridge", (-1.35, -61.2, CAP), (-.45, -61.2, BRIDGE), (-1, 0, 0))

    dk.on_wall("x-", -2, -64.6, CAP+2.42, sign("CAPTAIN"))
    dk.keep(-1.8, -64.6, CAP+2.42, .9)
    dk.on_wall("x-", -2, -62.5, CAP+1.75, sign("BRIDGE  UP"))
    put(K.lockers(1.6, 1.9, .42, 4, 2), .1, -65.74, CAP, (1.6, .42, 1.9), 180)
    put(K.bench(1.6), .35, -60.28, CAP, (1.6, .36, .46))
    dk.keep(.1, -65.8, CAP+1.0, .9)
    dk.keep(.35, -60.2, CAP+1.0, .9)

    fuel_dock(ship, dk, put, wreck)
    magazine(ship, dk, put, wreck)
    engine_deck(ship, dk, put, wreck)
    middle_decks(ship, dk, put, wreck)
    galley_and_stores(ship, dk, put, wreck)
    captain(ship, dk, put, wreck)
    bridge(ship, dk, put, wreck)
    dk.hang_doors()
    dk.dress()
    plain(ship)


def plain(ship, most=10.0):
    """Every material in a room is one more thing to draw, and from the hangar's end you can see into most of them.
    So bare pipes, bench tops, dark metal and cloth are plain colour all over the ship, and so is a scrap of
    deck plate a few square metres big on the tower landing."""
    to = {"bare": pal("#8A8884", .45, .5), "darkmetal": pal("#33322F", .5, .8), "canvas": pal("#A39A84", .92), "wood": pal("#8A6B48", .7),
          "deckdark": pal("#36393B", .62, .2)}
    m, v = ship.inside, np.array(ship.inside.v)
    rooms = [(np.array(r["min"]), np.array(r["max"])) for r in ship.data["rooms"]]
    found = {}
    for i, f in enumerate(m.f):
        if f[1] in to:
            p = v[list(f[0])]
            c = p.mean(0)[[0, 2, 1]]*(1, 1, -1)
            k = f[1], min(range(len(rooms)), key=lambda j: np.abs(c-np.clip(c, *rooms[j])).sum())
            a = sum(np.linalg.norm(np.cross(p[j]-p[0], p[j+1]-p[0]))/2 for j in range(1, len(p)-1))
            q = found.setdefault(k, [0.0, []])
            q[0] += a
            q[1].append(i)
    for (name, j), (area, faces) in found.items():
        if name != "deckdark" or area < most and ship.data["rooms"][j]["name"] == "tower_landing":
            for i in faces:
                m.f[i] = (m.f[i][0], to[name], *m.f[i][2:])


def sign(text, high=.085):
    """The name of what is through a door, on a bolted plate."""
    t = words(text, high, O.TAG)
    w = (max(v[0] for v in t.v)-min(v[0] for v in t.v) if t.v else len(text)*high*.8)+.16
    m = P.box(w, .02, high+.11, O.DGREY, .004, (0, -.01, 0)).join(K.screws(K.corners(w, high+.11, -.02, .025)))
    return m.join(t.turned("x", 90).at(0, -.0235, -high/2))


def directory():
    """What is on each deck."""
    m = P.box(1.30, .02, .86, O.DGREY, .004, (0, -.01, 0)).join(K.screws(K.corners(1.30, .86, -.02, .035)))
    for i, t in enumerate(("1  CAPTAIN  BRIDGE", "2  BUNKS  SICK BAY", "3  GALLEY  STORES", "4  PILOTS  FLIGHT", "5  HANGAR  ENGINES")):
        m.join(words(t, .072, O.TAG if i % 2 else O.YELLOW).turned("x", 90).at(0, -.0235, .25-i*.15))
    return m


def menu():
    """What the galley is serving, on a card stuck to the cupboard doors."""
    m = P.box(1.50, .012, .40, O.TAG, 0, (0, -.006, 0))
    for t, h, z in (("TODAY", .075, .085), ("BEAN STEW AND FLATBREAD", .062, -.04), ("COFFEE ALL WATCHES", .055, -.15)):
        m.join(words(t, h, O.BLACK).turned("x", 90).at(0, -.0135, z))
    return m


def flight_sign():
    """What the side doors are for, beside their buttons."""
    m = P.box(1.05, .02, .62, O.YELLOW, .004, (0, -.01, 0)).join(K.screws(K.corners(1.05, .62, -.02, .035)))
    for t, h, z in (("FLIGHT DOOR", .115, .17), ("SHIPS ONLY", .10, -.01), ("PEOPLE USE THE RAMP", .061, -.18)):
        m.join(words(t, h, O.BLACK, .16).turned("x", 90).at(0, -.0235, z))
    return m


def rim(ins, hole, z, deep):
    """The four edges of a hole in a deck, so it is as thick as a deck is."""
    x0, y0, x1, y1 = hole
    c, h = z-deep/2+.004, deep+.012
    for x in (x0, x1):
        ins.join(P.box(.06, y1-y0+.06, h, O.YELLOW, 0, (x, (y0+y1)/2, c)))
    for y in (y0, y1):
        ins.join(P.box(x1-x0-.06, .06, h, O.YELLOW, 0, ((x0+x1)/2, y, c)))


def suit_hooks():
    """A rail of hooks with two safety lines on it."""
    m = K.box(0, -.012, 0, 2.0, .024, .10, O.DGREY).join(K.screws(K.corners(2.0, .10, -.024, .03)))
    for i in range(6):
        x = -.85+i*.34
        m.join(K.tube([(x, -.02, .02), (x, -.09, .01), (x, -.10, .06)], .008, STEEL, 6, .02))
        if i in (1, 4):
            for k in range(3):
                m.join(K.tube([(x+(.10+.02*k)*math.sin(t), -.05-.012*k, -.20-.22*math.cos(t)) for t in np.linspace(math.pi, 3*math.pi, 15)], .009, O.ORANGE, 6))
            m.join(K.tube([(x+.02+.03*math.sin(t), -.070, -.45-.05*math.cos(t)) for t in np.linspace(0, 2*math.pi, 11)], .006, STEEL, 6))
    return m


def hangar(ship, dk, put, wreck):
    ins = ship.inside
    for x in (-34, -21, 21, 34, -8, 8):                          # deep roof beams along the ship
        ins.join(P.box(.5, 49.6, .9, O.RIB, .04, (x, -31, TOP5-.45)))
    for y in np.arange(-52, -6, 7):
        ins.join(P.box(83.6, .35, .5, O.DGREY, 0, (0, y, TOP5-.25)))
    for x in (-34, -21, 21, 34, -8, 8):                          # their lower flanges and stiffeners
        ins.join(P.box(.8, 49.6, .06, O.RIB, 0, (x, -31, TOP5-.93)))
        for y in np.arange(-49, -7, 14) if fine() else ():
            ins.join(P.box(.74, .04, .80, O.RIB, 0, (x, y, TOP5-.48)))
    for i, x in enumerate((-27.5, -14.5, 0, 14.5, 27.5)):
        for j, y in enumerate((-46, -31, -16)):
            ins.join(P.box(3.0, .7, .2, O.BLACK, .02, (x, y, TOP5-.75))).join(P.box(2.8, .5, .03, "light", 0, (x, y, TOP5-.86)))
            for e in (-1.2, 1.2):
                ins.join(K.rod((x+e, y, TOP5-.66), (x+e, y, TOP5-.01), .025, STEEL, 6))
            if (i+j) % 2 == 0:
                ship.lamp(f"light_hangar_{i+1}_{j+1}", (x, y, TOP5-1.6), "#EEF2FF", 26, 30)
    for s in (-1, 1):
        for y in (-52.8, -9.2):                                  # door posts with hazard stripes and red lamps
            if wreck and s < 0 and y < -20:
                continue
            ins.join(P.box(.8, .8, 12.4, O.RIB, .06, (s*41.4, y, -10.3)))
            for k in range(9):
                ins.join(P.box(.84, .84, .5, O.YELLOW if k % 2 else O.BLACK, 0, (s*41.4, y, -16.2+k*.5)))
            ins.join(P.box(.10, .5, .62, O.BLACK, .02, (s*40.95, y, -10))).join(P.box(.12, .4, .5, "lightred", .04, (s*40.86, y, -10)))
            ins.join(P.box(1.2, 1.2, .05, "darkmetal", 0, (s*41.4, y, D5+.025)))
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
    # overhead crane: a bridge that runs on the long beams, its trolley, drum, cable and hook
    ins.join(P.box(30, .9, .06, O.YELLOW, 0, (24, -27, TOP5-1.86))).join(P.box(30, .9, .06, O.YELLOW, 0, (24, -27, TOP5-1.17))).join(P.box(30, .5, .66, O.YELLOW, 0, (24, -27, TOP5-1.52)))
    for x in (21, 34):
        for e in (-.7, .7):
            ins.join(P.box(1.0, .20, .30, O.DGREY, .02, (x, -27+e*.8, TOP5-1.04)))
            for q in (-.46, .46):
                ins.join(P.box(.10, .3, .26, O.DGREY, 0, (x+q, -27+e*.8, TOP5-.90)))
    ins.join(P.box(1.6, 1.5, .10, O.DGREY, .02, (19, -27, TOP5-1.95))).join(K.rod((18.4, -27, TOP5-2.3), (19.6, -27, TOP5-2.3), .24, CASTING, 24)).join(P.box(.5, .8, .6, O.YELLOW, .04, (20.0, -27, TOP5-2.3))).join(P.box(.12, .8, .6, O.YELLOW, .02, (18.34, -27, TOP5-2.3)))
    for e in (-.16, .16):
        ins.join(K.rod((19+e, -27.2, TOP5-2.4), (19+e*.6, -27, -9.35), .014, STEEL, 6))
    ins.join(P.box(.42, .20, .50, O.YELLOW, .05, (19, -27, -9.45))).join(K.rod((19, -27.13, -9.36), (19, -26.87, -9.36), .14, STEEL, 18))
    ins.join(K.tube([(19, -27, -9.66), (19, -27, -9.90), (19.12, -27, -10.04), (19.10, -27, -10.24), (18.94, -27, -10.29), (18.82, -27, -10.17)], .045, STEEL, 10, .08))
    wall_fittings(ship, dk, put, wreck)
    for i, x in enumerate((-37.8, 9.7, 25.5, 30)):               # lockers along the aft wall
        w = (2.8, 2.8, 4.2, 1.4)[i]
        put(K.lockers(w, 2.1, .6, round(w/.7), 3), x, -55.15, D5, (w, .6, 2.1), 180)
    places = [(30+(i % 4)*1.5, -8+-(i//4)*1.5) for i in range(8)]+[(-14+i*1.5, -7.6) for i in range(4)]
    for i, (x, y) in enumerate(places):                          # where cargo is strapped down: the game puts the real crates there
        if wreck and i in (1, 4, 7, 10):                      # torn up with the deck
            continue
        cargo_place(ship, x, y, D5)
    for i, (x, y, t) in enumerate(((7.8, -50, 90), (-12, -30.6, 80), (28, -31, -4), (-28.6, -8.8, 10))):
        put(K.cart(), x, y, D5, (1.1, .6, .9), t)
    put(K.tug(), 7.6, -27, D5, (1.3, 2.7, 1.5), 4)
    put(K.ground_power(), -7.8, -31, D5, (1.7, .9, 1.2), 90)
    ship.term("term_ramp", (5.3, -45.2, D5+1.2), "door", (1, 0, 0))
    ins.join(K.pedestal().turned("z", 90).at(5.62, -45.2, D5))
    ship.solid((5.62, -45.2, D5+.65), (.3, .3, 1.3), kind="furniture")
    for s, tag in ((1, "right"), (-1, "left")):
        ship.term(f"term_hangar_door_{tag}", (s*40.8, -8.2, D5+1.3), "door", (-s, 0, 0))
        dk.on_wall("x+" if s > 0 else "x-", s*42, -8.2, D5+1.3, K.doorbox())
        dk.on_wall("x+" if s > 0 else "x-", s*42, -6.72, D5+1.75, flight_sign())
        if fine():
            ins.join(words("SHIPS ONLY   19 METRE DROP", .75, O.YELLOW).turned("z", -90*s).at(s*39.2, -20.5, D5+.012))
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
            ins.join(K.tube(pts, .05, (O.BLACK, O.RED, "bare")[i % 3], 6, .3))
        for i in range(8):
            x, y = rng.uniform(-41, -30), rng.uniform(-52, -26)
            m = P.box(rng.uniform(.5, 2), rng.uniform(.5, 2), .08, ("darkmetal", "bare")[i % 2], 0).moved(chain(T(x, y, D5), rot("z", rng.uniform(0, 90)), rot("x", rng.uniform(-8, 8))))
            ins.join(m.at(0, 0, D5-.004-min(v[2] for v in m.v)))
        ship.entry("entry", (-41, -44, D5))


CASTING = K.CAST


def wall_fittings(ship, dk, put, wreck):
    """What the hangar's end walls carry: mains, cable trays, hoses, fire gear, air grilles, benches and deck rings."""
    if not fine():
        return
    ins, both = ship.inside, (("y-", -56, -55.9), ("y+", -6, -6.1))
    for x, r, m in ((-37, .14, "bare"), (-35.5, .14, "bare"), (27.8, .14, "bare"), (35, .16, O.RED), (36.2, .14, "bare")):
        ins.join(K.rod((x, -55.62, D5), (x, -55.62, TOP5), r, m, 14)).join(K.flange(r).at(x, -55.62, D5))
        for z in (-14.6, -10.6, -6.4):
            ins.join(P.box(.06, .20, .10, STEEL, 0, (x, -55.8, z))).join(K.cyl(r+.02, .06, STEEL, 14).at(x, -55.62, z-.03))
        if x in (35, -35.5):
            ins.join(K.valve(r, .24).turned("z", 180).at(x, -55.62, D5+1.35))
            dk.ship.solid((x, -55.5, D5+1), (.6, .8, 2), kind="furniture")
    for side, line, face in both:
        s = 1 if side == "y+" else -1
        for z, spans in ((-9.7, ((-41.87, 41.87),) if s > 0 else ((-41.87, -17), (17, 41.87))), (-13.05, ((-32, 41.87),) if s > 0 else ((-41.87, -23), (18.5, 41.87)))):
            for a, b in spans:
                for e in (a, b):                                 # where the cables go through the wall
                    if abs(e) < 41:
                        ins.join(P.box(.40, .72, .34, O.DGREY, .02, (e, face-s*.36, z+.05))).join(P.box(.50, .04, .44, O.RIB, 0, (e, face-s*.02, z+.05)))
                ins.join(K.tray(b-a, .40, 4).turned("z", -90).at(a, face-s*.55, z))
                for x in np.arange(a+1.2, b, 3.0):               # brackets
                    ins.join(P.box(.06, .74, .06, O.DGREY, 0, (x, face-s*.37, z-.03))).join(D.bar((x, face-s*.02, z-.5), (x, face-s*.6, z-.05), .05, O.DGREY))
    for x in (-35.8, -28, 1.4, 18.7, 30.3, 36.2):                 # fore wall
        dk.on_wall("y+", -6, x, -7.4, K.vent(1.6, 1.0))
    for x in (-28.6, -23, 24, 30, 37.9):
        dk.on_wall("y-", -56, x, -7.4, K.vent(1.6, 1.0))
    for x in (-31.5, -15.6, 14.4, 27):
        dk.on_wall("y+", -6, x, D5+1.05, K.fire_point())
    for side, line, x in (("y+", -6, -20.1), ("y+", -6, 3.4), ("y+", -6, 20.3), ("y-", -56, -27.5), ("y-", -56, 22)):
        dk.on_wall(side, line, x, D5+1.75, K.reel(.45))
    for side, line, x in (("y+", -6, -36.6), ("y+", -6, -5.6), ("y+", -6, 12.6), ("y-", -56, -17.2), ("y-", -56, 5.4)):
        dk.on_wall(side, line, x, D5+1.6, K.jbox(1.7, 1.2, ("lightgreen", "lightamber", "lightgreen"), True))
    for side, line, x in (("y+", -6, 5.1), ("y-", -56, -4.7), ("y-", -56, -33.2)):
        dk.on_wall(side, line, x, D5+1.55, K.intercom())
    for x in (-22, 7.1):                                         # workshops
        put(K.workbench(2.6), x, -6.62, D5, (2.6, .8, .95))
    put(K.shelf(2.6, 2.1, .5, 4, 11), -28.0, -6.4, D5, (2.6, .5, 2.1))
    put(K.shelf(2.6, 2.1, .5, 4, 12), 17.7, -6.4, D5, (2.6, .5, 2.1))
    for x in (16, 24, 32):                                       # rings to tie ships down to
        for y in (-47, -36, -26, -15):
            for s in (-1, 1):
                if wreck and s < 0 and x > 30 and y < -26:
                    continue
                ins.join(K.cyl(.13, .012, "darkmetal", 7).at(s*x, y, D5)).join(P.box(.20, .03, .03, STEEL, 0, (s*x, y, D5+.022)))
                ins.join(K.tube([(.09*math.cos(t), .02+.09*math.sin(t), 0) for t in np.linspace(0, 2*math.pi, 9)], .013, O.YELLOW, 3).at(s*x, y, D5+.026))
    if not wreck:                                                # chocks waiting by the parking boxes
        for s in (-1, 1):
            for y in (-52.2, -51.9, -10.2, -9.9):
                ins.join(P.slab([(-.16, 0), (.16, 0), (.05, .17), (-.05, .17)], -.11, .11, O.YELLOW).turned("x", 90).turned("z", 90).at(s*20, y, D5+.002))


def fuel_dock(ship, dk, put, wreck):
    ins = ship.inside
    dk.room("fuel_dock", "Fuel dock", -30, -5, -72, -56, D5, -13.2, 5, lamps=(4, 2), lean=("y-",), walk=[(-20.6, -19.4, -71, -56.3)])
    for i, x in enumerate((-27, -23.4, -16.6, -13)):             # four places, for the four tanks of delivery four
        for sx, sy, a, b in ((.12, 3.6, -1.24, 0), (.12, 3.6, 1.24, 0), (2.36, .12, 0, -1.74), (2.36, .12, 0, 1.74)):
            ins.join(P.box(sx, sy, .012, O.YELLOW, 0, (x+a, -64+b, D5+.006)))
        ship.mark(f"fuel_tank_{i+1}", (x, -64, D5+.25))
        end = (x+.35, -66.4, D5+.10)                             # the hose lies ready beside the place
        ins.join(K.tube([(x, -71.30, D5+.80), (x, -70.7, D5+.74), (x+.25, -69.9, D5+.10), (x+.55, -68.2, D5+.10), (x+.2, -66.9, D5+.10), end], .09, K.HOSE, 12, .5))
        for y, z in ((-71.28, D5+.80), end[1:]):                 # couplings
            ins.join(K.lie(K.lathe([(.09, -.09), (.13, -.08), (.13, .08), (.09, .09)], STEEL, 18)).at(x if y < -70 else end[0], y, z))
        ins.join(K.rod((x, -71.58, D5), (x, -71.58, D5+2.95), .12, O.RED, 16)).join(K.flange(.12).at(x, -71.58, D5)).join(K.rod((x, -71.6, D5+.80), (x, -71.3, D5+.80), .09, O.RED, 14))
        ins.join(K.valve(.12, .2).turned("z", 180).at(x, -71.58, D5+1.4)).join(K.gauge(.07, 30*i-45).turned("z", 180).at(x, -71.44, D5+1.95))
        ship.term(f"term_tank_{i+1}", (x, -71.2, D5+1.3), "fuel", (0, 1, 0))
        cargo_place(ship, x, -64, D5)
    put(K.console(1.4), -7, -71.0, D5, (1.4, .5, .9), 180)
    ins.join(P.box(.5, .06, .55, O.DGREY, .01, (-7, -71.19, D5+1.18)))
    O.screen(ship, "screen_fuel_dock", (-7, -71.1, D5+1.4), (0, 1, .1), .7, .42)
    ship.term("term_fuel_dock", (-7, -70.6, D5+1.0), "fuel", (0, 1, 0))
    put(K.shelf(2.4, 2.1, .5, 4, 8), -28, -56.4, D5, (2.4, .5, 2.1))
    put(K.lockers(1.8, 2.0, .5, 3, 1), -25, -56.37, D5, (1.8, .5, 2.0))
    dk.on_wall("x-", -30, -62, D5+1.0, K.grab(.6))


def cargo_place(ship, x, y, z):
    ship.crate_slot((x, y, z))
    ship.inside.join(P.crate_place().at(x, y, z))


def magazine(ship, dk, put, wreck):
    ins = ship.inside
    dk.room("magazine", "Magazine", 5, 27, -72, -56, D5, -13.2, 5, lamps=(3, 2), lean=("x+", "y-"), walk=[(15.4, 16.6, -71, -56.3)], bare=[("y+", 21.7, 24.3), ("y+", 8.3, 10.9)])
    for i, x in enumerate((10, 13, 19, 22)):
        for k in range(1 if wreck and i % 2 else 3):
            ins.join(K.torpedo().at(x, -65.5, D5+.34+k*.75))
        for y in (-1.4, 1.4):
            for e in (-.42, .42):
                ins.join(P.box(.12, .16, 2.5, O.YELLOW, .01, (x+e, -65.5+y, D5+1.25))).join(P.box(.24, .30, .024, "darkmetal", 0, (x+e, -65.5+y, D5+.012)))
            for k in range(3):
                ins.join(P.box(.72, .16, .08, O.DGREY, 0, (x, -65.5+y, D5+.26+k*.75)))
                for e in (-1, 1):                                # chocks, and the strap over each one
                    ins.join(P.box(.05, .16, .24, O.BLACK, 0).turned("y", e*40).at(x+e*.235, -65.5+y, D5+.40+k*.75))
                if not (wreck and i % 2 and k):
                    ins.join(K.tube([(x-.345, -65.5+y, D5+.34+k*.75), (x-.33, -65.5+y, D5+.80+k*.75), (x-.20, -65.5+y, D5+.955+k*.75), (x+.20, -65.5+y, D5+.955+k*.75), (x+.33, -65.5+y, D5+.80+k*.75), (x+.345, -65.5+y, D5+.34+k*.75)], .018, "canvas", 4))
        for e in (-.42, .42):
            ins.join(P.box(.08, 2.64, .08, O.YELLOW, 0, (x+e, -65.5, D5+.12)))
        ship.solid((x, -65.5, D5+1.25), (.96, 4.4, 2.5), kind="furniture")
        ship.mark(f"torpedo_rack_{i+1}", (x, -65.5, D5+.3))
    station(ship, "loader", 8, -69.6, D5, "x-")
    # hoist rail from wall to wall, hung from the ceiling, its trolley, chain and grab
    for z, w in ((3.05, .22), (2.81, .22), (2.93, .06)):
        ins.join(P.box(21.35, w, .05 if w > .1 else .2, O.YELLOW, 0, (15.75, -62.4, D5+z)))
    for x in np.arange(6.5, 27, 3.2):
        ins.join(P.box(.12, .12, .25, O.DGREY, 0, (x, -62.4, D5+3.19)))
    for x, lean in ((5.06, 0), (26.40, -18.4)):                  # a plate on the wall at each end, and a stay down to it
        s = 1 if x < 16 else -1
        ins.join(P.box(.09, .60, .56, O.DGREY, .012).turned("y", lean).at(x, -62.4, D5+2.94)).join(D.bar((x+s*.72, -62.4, D5+2.80), (x+(-.02 if s > 0 else .24), -62.4, D5+2.30), .07, O.DGREY))
        for a in (-.22, .22):
            for b in (-.20, .20):
                ins.join(P.box(.04, .05, .05, STEEL, 0, (x+s*.055+(b*.33 if lean else 0), -62.4+a, D5+2.94+b)))
    ins.join(P.box(.44, .34, .22, O.DGREY, .03, (15.6, -62.4, D5+2.62)))
    for e in (-.12, .12):
        ins.join(K.rod((15.6+e, -62.62, D5+2.86), (15.6+e, -62.18, D5+2.86), .05, STEEL, 12)).join(P.box(.05, .02, .34, O.DGREY, 0, (15.6+e, -62.57, D5+2.76))).join(P.box(.05, .02, .34, O.DGREY, 0, (15.6+e, -62.23, D5+2.76)))
    ins.join(K.rod((15.6, -62.4, D5+2.05), (15.6, -62.4, D5+2.52), .012, STEEL, 6)).join(P.box(.16, .10, .14, O.YELLOW, .02, (15.6, -62.4, D5+2.0)))
    ins.join(K.tube([(15.6, -62.4, D5+1.94), (15.6, -62.4, D5+1.86), (15.67, -62.4, D5+1.80), (15.63, -62.4, D5+1.73), (15.54, -62.4, D5+1.77)], .016, STEEL, 8, .03))
    put(K.gunrack(2.4, 10), 23, -56.15, D5, (2.4, .5, 1.6))
    dk.keep(23, -56.2, D5+1.2, 1.4)
    put(K.workbench(2.4), 9.6, -56.52, D5, (2.4, .8, .95))
    dk.keep(9.6, -56.2, D5+1.4, 1.5)


def engine_deck(ship, dk, put, wreck):
    ins, z, top = ship.inside, D5, -10.0
    # the fuel dock and the magazine stand either side of the control room, so the wide deck starts behind them
    dk.room("engine_control", "Engine control", -4.7, 4.7, -72, -66, z, -13.2, 5, lamps=(2, 1), walk=[(-1.0, 1.0, -72, -66.4)], bare=[("x-", -70, -69.2), ("y+", 1.95, 2.45)])
    dk.room("engine_deck", "Engine deck", -13, 13, -106, -72.24, z, top, 5, lamps=(3, 4), energy=2.6, reach=11, posts=4, frame=(.24, .20), pipes=False,
            walk=[(-1.0, 1.0, -78, -72.3), (4.4, 5.8, -103.5, -74), (-5.8, -4.4, -103.5, -74)])
    for kind, x, y, size, turn in (("reactor", 0, -83, (4.2, 7, 3.4), 180), ("long_drive", 0, -95, (3.6, 8, 3.2), 180), ("engines", 0, -104.6, (8, 2.0, 3.2), 180), ("shield", -11, -75.4, (3.0, 4, 3.0), 90),
                                   ("cooler", 11, -75.4, (3.0, 4, 3.0), -90), ("tanks", -10.6, -93, (3.2, 10, 3.2), 180), ("air_plant", -11, -81.5, (2.6, 3, 2.6), 90)):
        K.bay(ship, kind, x, y, z, size, turn, reach=1.6)
    for i, y in enumerate((-81, -86, -91, -96)):                 # four fuel lines, each with valve, vent and cap
        x = 12.35
        ins.join(K.rod((x, y, z), (x, y, top), .16, "bare", 18)).join(K.flange(.16).at(x, y, z)).join(K.flange(.16).flipped().moved(np.diag([1, 1, -1, 1])).at(x, y, top))
        for zz in (z+2.4, z+4.6):
            ins.join(K.cyl(.20, .06, STEEL, 18).at(x, y, zz-.03)).join(P.box(.55, .10, .06, STEEL, 0, (x+.28, y, zz)))
        ins.join(P.box(.05, .40, .22, O.RED, 0, (x-.185, y, z+1.95))).join(K.cyl(.175, .22, O.RED, 18).at(x, y, z+1.84))
        ins.join(K.valve(.16, .2+i*.3).turned("z", -90).at(x, y, z+1.25))
        ins.join(K.pipe([(x, y+.12, z+.75), (x, y+.42, z+.75), (x, y+.42, z+.30)], .05, O.YELLOW, 10, .1)).join(K.cyl(.075, .09, O.RED, 12).at(x, y+.42, z+.22))
        ship.term(f"term_fuel_line_{i+1}", (x-.84, y, z+1.25), "valve", (-1, 0, 0))
        ship.solid((x, y, z+1.5), (.6, .6, 3.0), kind="furniture")
        ship.mark(f"fuel_line_{i+1}", (x, y, z+1.2))
    if fine():
        for x, r, m in ((-7, .16, O.RED), (-6.5, .09, "bare"), (6.6, .09, O.YELLOW), (7.2, .16, "bare"), (7.7, .09, "darkmetal")):
            ins.join(K.rod((x, -105.88, -10.62), (x, -72.36, -10.62), r, m, 12))
            for y, f in ((-105.88, -90), (-72.36, 90)):          # rings where they go through the end walls
                ins.join(K.cyl(r+.05, .04, STEEL, 14).turned("x", f).at(x, y, -10.62))
        for y in range(-104, -73, 5):
            ins.join(P.box(25.78, .10, .5, O.DGREY, 0, (0, y, top-.25))).join(P.box(25.78, .34, .05, O.DGREY, 0, (0, y, top-.51)))
            for x, r in ((-7, .16), (-6.5, .09), (6.6, .09), (7.2, .16), (7.7, .09)):
                ins.join(P.box(r*2+.08, .12, .04, STEEL, 0, (x, y, -10.62-r-.005)))
    station(ship, "engineer_2", 2.6, -69.0, z, "x+")
    fix_role(ship, "engineer")
    K.fuses(ship, "term_fuses_engine", -4.55, -69.6, z+1.3, -1)
    ship.term("term_power", (3.5, -69.0, z+1.1), "power", (-1, 0, 0), 1.6)
    put(K.lockers(1.8, 2.0, .5, 3, 3), -3.4, -66.40, z, (1.8, .5, 2.0))
    put(K.cart(), 8.6, -100, z, (1.1, .6, .9), 40)
    dk.on_wall("y+", -66, 2.2, z+1.05, K.fire_point())
    dk.keep(2.2, -66.2, z+1.05, .5)
    # hazard lines round the machines, trunks from them to the ceiling
    for x, y, w, l in ((0, -83, 4.2, 7), (0, -95, 3.6, 8), (-11, -75.4, 4, 3), (11, -75.4, 4, 3), (-10.6, -93, 3.2, 10), (-11, -81.5, 3, 2.6)):
        for e in (-1, 1):
            if abs(x+e*(w/2+.45)) < 12.9:
                ins.join(P.box(.12, l+1.0, .012, O.YELLOW, 0, (x+e*(w/2+.45), y, z+.006)))
            a, b = max(-12.9, x-w/2-.5), min(12.9, x+w/2+.5)
            ins.join(P.box(b-a, .12, .010, O.YELLOW, 0, ((a+b)/2, y+e*(l/2+.45), z+.005)))
    for x, y, w, l, low in ((0, -84.2, 1.4, .8, z+3.0), (0, -96.2, .8, 1.2, z+3.0), (11, -75.4, .9, 1.4, z+2.95), (-11.75, -81.5, .7, .8, z+2.55)):
        ins.join(P.box(w, l, top-low, "darkmetal", 0, (x, y, (top+low)/2)))
        for zz in np.linspace(low+.03, top-.55, 4):
            ins.join(P.box(w+.12, l+.12, .06, O.RIB, 0, (x, y, zz)))
        ins.join(P.box(w+.03, l+.03, .16, O.ORANGE, 0, (x, y, (top+low)/2)))
    for e, m in ((-.12, "bare"), (.12, O.RED)):
        ins.join(K.rod((-10.6+e, -88.42, z+2.95), (-10.6+e, -88.42, top), .07, m, 12)).join(K.flange(.07, n=12).moved(np.diag([1, 1, -1, 1])).flipped().at(-10.6+e, -88.42, top))
    # three sets of floor pipes, each from machine to machine, with a plate to step over them
    for k in range(3):
        m, o = (O.RED, "bare", O.YELLOW)[k], k*.28
        for pts in ([(.9, -81.9+o, z+.86), (.9, -81.9+o, z+.12), (9.6+o, -81.9+o, z+.12), (9.6+o, -76.8, z+.12)],
                    [(.3, -97.5+o, z+1.05), (.3, -97.5+o, z+.12), (8.9, -97.5+o, z+.12), (8.9, -97.5+o, z+.0)], [(-.9, -84.55+o, z+.86), (-.9, -84.55+o, z+.12), (-10.3-o, -84.55+o, z+.12), (-10.3-o, -88.1, z+.12)]):
            ins.join(K.pipe(pts, .09, m, 10, .14))
        ins.join(K.flange(.09, n=12).at(8.9, -97.5+o, z))
    for s, y in ((1, -81.9), (1, -97.5), (-1, -84.55)):
        ins.join(P.box(1.4, .80, .03, "grate", 0, (s*5.1, y+.28, z+.27)))
        for e in (-1, 1):
            ins.join(P.box(1.4, .03, .26, O.YELLOW, 0, (s*5.1, y+.28+e*.40, z+.13)))
        ship.solid((s*5.1, y+.28, z+.14), (1.4, .86, .28), kind="floor")
    for y in (-73.6, -89, -101.6):                               # beams across, a cable tray lying on them
        ins.join(P.box(25.78, .30, .05, O.YELLOW, 0, (0, y, -10.86))).join(P.box(25.78, .08, .22, O.YELLOW, 0, (0, y, -10.98))).join(P.box(25.78, .30, .05, O.YELLOW, 0, (0, y, -11.1)))
        for s in (-1, 1):
            ins.join(P.box(.06, .5, .5, STEEL, 0, (s*12.88, y, -10.98)))
    ins.join(K.tray(33.6, .7, 6).at(4.0, -105.95, -10.835))
    for y in (-81.3, -97.6):
        for e in (-.42, .42):
            ins.join(K.rod((4.0+e, y, top), (4.0+e, y, -10.86), .012, STEEL, 6))
        ins.join(P.box(.92, .05, .03, STEEL, 0, (4.0, y, -10.85)))
    for x, y in ((-3.2, -89), (3.2, -89)):
        put(K.console(1.4), x, y, z, (1.4, .5, .95), 90 if x > 0 else -90)
        s = 1 if x > 0 else -1
        ins.join(P.box(.04, 1.1, .42, O.BLACK, 0, (x-s*.19, y, z+1.20))).join(P.box(.05, .10, .40, O.DGREY, 0, (x-s*.22, y, z+1.0)))
        for k, c in enumerate(("lightgreen", "lightamber", "lightgreen")):
            ins.join(P.box(.006, .28, .04, c, 0, (x-s*.167, y-.35+k*.35, z+1.30))).join(K.gauge(.065, 40*k-40).turned("z", 90*s).at(x-s*.17, y-.35+k*.35, z+1.14))


def fix_role(ship, role):
    ship.data["seats"][-1]["role"] = role


def arm(ins, a, b):
    """Bracket behind a screen."""
    ins.join(D.bar(a, b, .05, O.DGREY)).join(P.box(.12, .12, .02, O.DGREY, 0, a))


def station(ship, role, x, y, z, face, w=.95, screens=2):
    """Seat, desk and two screens on arms. face: the way the person looks."""
    a = {"y+": 0, "x-": 90, "y-": 180, "x+": -90}[face]
    f, r = ((rot("z", a) @ np.array(v))[:3] for v in ([0, 1, 0, 0], [1, 0, 0, 0]))
    c = np.array([x, y, z])
    O.put(ship, K.seat(), x, y, z, (.5, .55, .55), a)
    O.put(ship, K.console(w), *(c+f*.86), (w, .45, .9), a)
    for i in range(screens):
        o = (i-(screens-1)/2)*(w/screens)
        s = c+f*.90+r*o+np.array([0, 0, 1.13])
        O.screen(ship, f"screen_{role}_{i+1}", tuple(s), tuple(-f-r*o*.5+np.array([0, 0, .12])), min(.46, w/screens-.05), .32)
        arm(ship.inside, tuple(c+f*1.045+r*o+np.array([0, 0, .79])), tuple(s+f*.05))
    ship.seat(f"seat_{role}", tuple(c+[0, 0, .52]), tuple(c+[0, 0, 1.25]), role, tuple(f))


def low_station(ship, role, x, y, z, raise_=0.0, w=1.3):
    """Seat facing the nose with its screens kept under the eye line, for people who look out of a window."""
    ins, up = ship.inside, raise_*.4
    if raise_:                                                   # a plinth with a grated top, and a step up behind it
        for h, sx, sy, oy in ((raise_, 1.0, 1.1, -.05), (raise_/2, 1.0, .34, -.77)):
            ins.join(P.box(sx, sy, h-.02, O.DGREY, 0, (x, y+oy, z+(h-.02)/2))).join(P.box(sx+.02, sy+.02, .02, "grate", 0, (x, y+oy, z+h-.01))).join(P.box(sx+.03, .03, .035, O.YELLOW, 0, (x, y+oy-sy/2, z+h-.016)))
            ship.solid((x, y+oy, z+h/2), (sx, sy, h), kind="floor")
    O.put(ship, K.seat(), x, y, z+raise_, (.5, .55, .55))
    O.put(ship, K.console(w, h=.78+up), x, y+.92, z, (w, .45, .9+up))
    wide, apart = (.50, .59) if raise_ else (.44, .51)            # a pilot has to read the small print too; far enough apart that no rim hides the next one
    for i, e in enumerate((-1, 0, 1) if w > 1.2 else (-.5, .5)):
        s = (x+e*apart, y+1.08, z+up+(1.11 if raise_ else 1.07))
        O.screen(ship, f"screen_{role}_{i+1}", s, (-e*.45, -1, .5), wide, wide*2/3)
        arm(ins, (x+e*min(apart, w/2-.06), y+1.10, z+up+.79), (s[0], s[1]+.05, s[2]-.03))
    ship.seat(f"seat_{role}", (x, y, z+raise_+.52), (x, y+.05, z+raise_+1.25), "crew")


def middle_decks(ship, dk, put, wreck):
    ins = ship.inside
    # deck 4: pilots wait here, controllers work across the stair
    z, top = D4, D4+3.1
    dk.room("ready_room", "Ready room", -17, -5, -66, -56, z, top, 4, windows=[("y+", -16, -6, -12.1, -10.4)], lamps=(3, 2), lean=("x-", "y-"), bare=[("x+", -61.2, -59.8)])
    for i in range(3):
        for j in range(4):
            x, y = -14.6+j*1.9, -64.0+i*1.7
            put(K.chair(), x, y, z, (.5, .55, .55), 90)
            if i == 0 or j == 0:
                ship.seat(f"seat_ready_{i*4+j+1}", (x, y, z+.52), (x, y, z+1.25), "passenger", (-1, 0, 0))
    O.screen(ship, "screen_briefing", (-16.7, -61.5, z+1.0), (1, 0, 0), 1.6, .8)
    ins.join(P.box(.14, 1.0, .30, O.DGREY, 0, (-16.82, -61.5, z+1.0)))
    dk.keep(-16.7, -61.5, z+1.2, 1.1)
    put(K.lockers(3.0, 1.5, .5, 5, 2), -7.4, -65.62, z, (3.0, .5, 1.5), 180)
    put(K.gunrack(1.2, 6), -5.17, -60.5, z, (1.2, .4, 1.6), -90)
    dk.room("flight_control", "Flight control", 5, 17, -66, -56, z, top, 4, windows=[("y+", 6, 16, -12.1, -10.4)], lamps=(3, 2), lean=("x+", "y-"), energy=.8)
    for i, x in enumerate((8.4, 11, 13.6)):
        low_station(ship, f"controller_{i+1}", x, -58.6, z)
    # the plot table: a lit chart of the deck, a model for every ship on it
    put(K.table(2.4, 1.3, .9, O.DGREY), 11, -62.4, z, (2.4, 1.3, .9))
    ins.join(P.box(2.1, 1.0, .012, "screen", 0, (11, -62.4, z+.906)))
    for s in (-1, 1):
        ins.join(P.box(2.2, .04, .05, O.RIB, 0, (11, -62.4+s*.53, z+.92))).join(P.box(.04, 1.1, .05, O.RIB, 0, (11+s*1.08, -62.4, z+.92)))
    for i in range(1, 8):
        ins.join(P.box(.006, .96, .004, "lightgreen", 0, (11-1.05+i*.2625, -62.4, z+.914)))
    for i in range(1, 4):
        ins.join(P.box(2.06, .006, .004, "lightgreen", 0, (11, -62.9+i*.25, z+.914)))
    for x, y, t, c in ((10.35, -62.25, 0, O.GREY), (10.75, -62.62, 8, O.GREY), (11.45, -62.55, -30, O.ORANGE), (11.75, -62.18, 95, O.TAG)):
        m = P.slab([(-.13, -.10), (.13, -.10), (.13, -.06), (.035, .05), (-.035, .05), (-.13, -.06)], .024, .034, c).join(P.box(.055, .24, .032, c, 0, (0, .01, .036)))
        m.join(P.box(.012, .06, .04, O.DGREY, 0, (0, -.09, .065))).join(P.rod((0, 0, .014), (0, 0, .026), .02, STEEL, 6))
        ins.join(m.turned("z", t).at(x, y, z+.90))
    put(K.lockers(2.4, 1.5, .45, 4, 3), 14, -65.63, z, (2.4, .45, 1.5), 180)

    # deck 2: where ninety-six people slept
    z, top = D2, D2+2.9
    dk.room("bunks", "Bunks", -22, -5, -70, -56, z, top, 2, lamps=(4, 2), energy=.7, lean=("x-",), walk=[(-21, -5.2, -57.6, -56.6), (-21, -5.2, -64.4, -63.4)])
    for row, y in enumerate((-60.2, -67.9)):
        for i in range(5):
            x = -19.9+i*3.1
            for s in (-1, 1):
                put(K.bunks(3, .8, 1.95, .82, .28, s), x+s*.42, y, z, (.8, 1.95, 2.3))
            put(K.lockers(1.6, 2.1, .4, 4, 2), x, y+(1.3 if row else -1.3), z, (1.6, .4, 2.1), 180 if row else 0)
    dk.room("sick_bay", "Sick bay", 5, 15.6, -66, -56, z, top, 2, "lining", lamps=(3, 2), lean=("x+",), walk=[(5.2, 15, -59.2, -58.2)], bare=[("y+", 14.25, 15.25)])
    for i, x in enumerate((8.6, 11.2, 13.8)):
        put(K.medbed(), x, -64.7, z, (.9, 2.1, .9), 180)
        put(K.drip(), x-.72, -65.3, z, (.3, .3, 1.8))
        if i < 2:                                                # drawn half back between the beds
            ins.join(K.rail(2.8, .55).at(x+1.3, -64.45, z+2.30)).join(K.curtain(1.5, 2.0, None, K.CLOTH, i+4).at(x+1.3, -65.05, z+2.30))
        ship.term(f"term_medbed_{i+1}", (x, -63.6, z+.8), "bed", (0, 1, 0))
        dk.keep(x, -65.8, z+1.5, .8)
    put(K.counter(2.6, hob=None), 12.5, -56.46, z, (2.6, .62, .94))
    dk.on_wall("y+", -56, 12.5, z+1.55, K.cupboards(2.4, .65, .3, 4))
    dk.keep(12.5, -56.2, z+1.8, 1.4)
    put(K.lockers(1.6, 1.9, .42, 3, 4, "lining"), 9.2, -56.36, z, (1.6, .42, 1.9))
    put(K.lockers(2.0, 1.5, .42, 3, 3, "lining"), 15.24, -61.2, z, (2.0, .42, 1.5), -90)
    put(K.table(1.3, .7, .76), 8.4, -60.6, z, (1.3, .7, .8), 90)
    put(K.chair(), 7.7, -60.6, z, (.5, .5, .5), -90)
    ins.join(P.box(.21, .30, .02, O.ORANGE, 0, (8.4, -60.5, z+.77))).join(P.box(.19, .27, .006, O.TAG, 0, (8.4, -60.51, z+.783))).join(K.mug("#4F6B53").at(8.55, -61.0, z+.76))
    put(K.trolley(), 12.4, -62.2, z, (.8, .5, .95), 15)
    g = pal("#2F7A55", .6)
    dk.on_wall("y+", -56, 14.75, z+1.75, P.box(.8, .03, .8, O.TAG, .008, (0, -.015, 0)).join(P.box(.56, .012, .18, g, 0, (0, -.034, 0))).join(P.box(.18, .012, .56, g, 0, (0, -.0345, 0))).join(K.screws(K.corners(.8, .8, -.03, .04))))
    dk.keep(14.75, -56.2, z+1.75, .5)

    dk.room("washroom", "Washroom", -5, 5, -74, -66, z, top, 2, "lining", lamps=(2, 1), lean=("y-",), dress=False)
    part = lambda sx, sy, h, x, y, lift=.0: (ins.join(P.box(sx, sy, h-lift, O.RIB, 0, (x, y, z+lift+(h-lift)/2))), ship.solid((x, y, z+h/2), (max(sx, .05), max(sy, .05), h)))
    for i in range(4):
        x = -3.7+i*2.45
        a, b = (-4.88 if i == 0 else x-1.20), (4.88 if i == 3 else x+1.20)
        put(K.toilet(), x+.55, -73.65, z, (.5, .7, .9), 180)
        put(K.basin(), x-.42, -73.665, z, (.6, .4, .9), 180)
        if i < 3:
            part(.04, 1.72, 2.0, x+1.225, -73.04, .12)
        for u, v in ((a, x-.42), (x+.42, b)):                    # the front, with a door folded in against its wall
            part(v-u, .04, 2.0, (u+v)/2, -72.2, .12)
        ins.join(P.box(b-a, .07, .06, O.DGREY, 0, ((a+b)/2, -72.2, z+2.03)))
        d = P.box(.80, .03, 1.80, "sage", .008, (.40, 0, 1.08)).join(K.pull(.12, STEEL, .03).turned("y", 90).at(.70, -.016, 1.05)).join(K.disc(.03, .012, STEEL, 12).at(.70, -.015, 1.25))
        for zz in (.45, 1.7):
            d.join(K.cyl(.014, .12, STEEL, 8).at(0, 0, zz))
        ins.join(d.turned("z", -98).at(x+.43, -72.23, z))
        for u in (a+.06, x-.42, x+.42, b-.06):
            ins.join(P.box(.05, .065, 2.0, O.DGREY, 0, (u, -72.2, z+1.0))).join(P.box(.10, .11, .012, STEEL, 0, (u, -72.2, z+.006)))
        if i < 3:                                                # the wall between two stands on feet as well
            for y in (-73.75, -72.95):
                ins.join(P.box(.05, .05, .13, O.DGREY, 0, (x+1.225, y, z+.065))).join(P.box(.10, .10, .012, STEEL, 0, (x+1.225, y, z+.006)))
    for y in (-71.0, -69.6, -68.2):                              # showers
        for s in (-1, 1):
            ins.join(K.shower(s, 1.34).at(s*4.455, y, z)).join(K.rail(1.34, .82).at(s*3.98, y, z+2.10)).join(K.curtain(.62, 1.95, 5, K.CLOTH, int(y*-10)).at(s*3.98, y-.33, z+2.10))
    for y in (-71.7, -70.3, -68.9, -67.5):
        for s in (-1, 1):
            part(.95, .04, 2.0, s*4.41, y)
            ins.join(P.box(.05, .06, 2.02, STEEL, 0, (s*3.93, y, z+1.01)))
    put(K.bench(1.6), 0, -69.6, z, (1.6, .36, .46))
    dk.on_wall("y+", -66, 2.6, z+1.65, towels())


def towels():
    """Towels on a row of hooks."""
    m = K.box(0, -.012, 0, 1.5, .024, .10, O.RIB)
    for i in range(5):
        x = -.6+i*.3
        m.join(K.tube([(x, -.02, .02), (x, -.07, .01), (x, -.08, .05)], .007, STEEL, 6, .02))
        if i in (0, 2, 3):
            m.join(K.lathe([(.015, .0), (.05, -.10), (.075, -.70), (.07, -.71), (0, -.71)][::-1], (K.CLOTH, "canvas")[i % 2], 10, True).moved(np.diag([1.2, .6, 1, 1])).at(x, -.07, .02))
    return m


def galley_and_stores(ship, dk, put, wreck):
    ins, z, top = ship.inside, D3, D3+3.1
    dk.room("galley", "Galley", -17, -5, -70, -56, z, top, 3, windows=[("y+", -15.6, -6.4, -8.6, -7.2)], lamps=(3, 3), lean=("x-",), bare=[("x+", -61.0, -58.2), ("x+", -67.5, -65.7), ("x+", -64.9, -64.1)])
    # the long table
    tx = -12.4
    put(K.table(8.4, 1.1, .79, "wood", 5), tx, -62.6, z, (8.4, 1.1, .8), 90)
    for s in (-1, 1):
        put(K.bench(8.2), tx+s*.95, -62.6, z, (8.2, .36, .46), 90)
        for i in range(0, 5):
            if i in (1, 3) or not wreck:
                ins.join(K.plate().at(tx+s*.3, -66+i*1.7, z+.79))
    for y in (-61.25, -64.65):
        ins.join(K.mug().at(tx+.2, y, z+.79))
    put(K.counter(4.6), -13.5, -69.55, z, (4.6, .62, .94), 180)
    dk.on_wall("y-", -70, -13.4, z+1.55, K.cupboards(3.6, .7, .32, 6))
    dk.on_wall("y-", -70, -13.4, z+2.02, menu(), .345)
    # the kettle the story turns on, by itself on the end of the counter
    kx, kz = -10.9, z+.92
    put(K.counter(.9, sink=None, hob=None), -10.72, -69.55, z, (.9, .62, .94), 180)
    ins.join(K.kettle(pal("#8B3A2C", .3, .2)).at(kx, -69.5, kz))
    ship.term("term_kettle", (kx, -69.25, kz+.1), "kettle", (0, 1, 0))
    ship.mark("kettle", (kx, -69.5, kz+.1))
    put(K.lockers(.8, 1.5, .5, 2, 2), -16.24, -69.62, z, (.8, .5, 1.5), 180)
    dk.on_wall("y-", -70, -9.35, z+2.0, K.pans(5))
    put(K.lockers(1.4, 2.0, .6, 2, 1, "bare"), -6.3, -69.55, z, (1.4, .6, 2.0), 180)
    for x, r in ((-13.4, 2.0), (-10.0, 1.6), (-6.3, .8)):
        dk.keep(x, -69.8, z+1.7, r)
    dk.on_wall("x+", -5, -66.6, z+1.6, cork())
    dk.keep(-5.2, -69.4, z+.7, .7)
    dk.keep(-5.2, -66.6, z+1.6, .9)
    # thirty-five hooks by the door, a mug on every one
    ins.join(D.hooks().turned("z", -90).at(-5.13, -59.6, z+.75))
    ship.term("term_mugs", (-5.3, -59.6, z+1.3), "look", (-1, 0, 0))
    ship.mark("hooks", (-5.2, -59.6, z+1.3))
    dk.keep(-5.2, -59.6, z+1.3, 1.5)
    ins.join(K.broom().turned("z", 10).at(-5.36, -61.5, z))
    K.fuses(ship, "term_fuses_galley", -5.16, -64.5, z+1.4, 1)

    dk.room("stores", "Stores", 5, 18, -70, -56, z, top, 3, lamps=(3, 2), energy=.8, lean=("x+",), walk=[(5.3, 17.6, -58.8, -57.6)])
    for i, x in enumerate((8.0, 10.6, 13.2, 15.8)):
        for j, y in enumerate((-62.0, -66.2)):
            put(K.shelf(3.6, 2.2, .55, 4, i*2+j+3, "sheets" if i == 0 else "boxes"), x, y, z, (3.6, .55, 2.2), 90)
    # "Look under 'fuel, received'. That's my handwriting."
    put(K.table(1.7, .8, .78, "wood"), 14.6, -56.9, z, (1.7, .8, .78))
    for i in range(3):
        ins.join(delivery(i).turned("z", (-8, 3, 12)[i]).at(14.1+i*.42, -56.95, z+.781))
        ship.mark(f"delivery_sheet_{i+1}", (14.1+i*.42, -56.95, z+.8))
    ins.join(K.carton(.32, .26, .24, pal("#A9834A", .8)).at(15.25, -56.72, z+.78)).join(K.desk_lamp().at(13.95, -56.65, z+.78))
    ship.lamp("light_stores_desk", (14.1, -56.9, z+1.25), "#FFC98A", .4, 3)
    ship.term("term_sheets", (14.6, -57.35, z+.9), "look", (0, -1, 0))
    put(K.chair(), 14.6, -58.0, z, (.5, .5, .5))
    ship.seat("seat_quartermaster", (14.6, -58.0, z+.52), (14.6, -57.95, z+1.25), "passenger")


def cork():
    """The galley's board: what somebody took off the stores and thought worth pinning up."""
    m = K.board(1.6, 1.0)
    for i, (n, x, z, t, s) in enumerate(((18, -.50, .24, -4, 1.9), (24, .02, .29, 2, 1.7), (15, .52, .20, -3, 1.8), (8, -.55, -.10, 3, 1.5), (9, -.27, -.13, -5, 1.5), (12, .17, -.03, 4, 1.8), (16, .56, -.16, -2, 1.7), (1, -.38, -.35, -2, 1.5), (17, .08, -.34, 3, 1.7))):
        m.join(printed("ostrell", f"tag_{n:02d}", hold="one", curl=.006, lean=(-1)**i, pins=i, scale=s).turned("y", t).at(x, -.0205, z))
    return m


def delivery(i):
    """One sheet of 'fuel, received': the stubs off four deliveries, stuck in a column."""
    m = P.box(.21, .3, .003, O.TAG, 0, (0, 0, .0015))
    for k in range(4):
        m.join(printed("ostrell", f"tag_{(i*7+k*5+3) % 24+1:02d}", hold="flat", scale=.93, shadow=False).turned("x", -90).turned("z", (2, -3, 1, -1)[(i+k) % 4]).at(-.035, .108-k*.071, .0036))
    return m


def captain(ship, dk, put, wreck):
    ins, z = ship.inside, CAP
    dk.room("captains_cabin", "Captain's cabin", -9, -2, -66, -57, z, BRIDGE-.25, 1, lamps=(1, 2), energy=.6, lean=("x-",), walk=(), bare=[("y+", -8.45, -6.95), ("y+", -6.25, -4.15)])
    ins.join(P.box(3.4, 3.4, .008, pal("#4A3A34", .95), 0, (-5.2, -61.6, z+.004))).join(P.box(3.0, 3.0, .014, pal("#5B6250", .95), 0, (-5.2, -61.6, z+.007))).join(P.box(2.6, 2.6, .020, pal("#6B4A3C", .95), 0, (-5.2, -61.6, z+.010)))
    # desk under the lamp, facing the nose
    d = P.box(1.8, .85, .05, "wood", .012, (0, 0, .755)).join(P.box(1.6, .03, .50, "wood", 0, (0, .36, .48)))
    for s in (-1, 1):
        d.join(P.box(.45, .75, .66, "wood", 0, (s*.64, 0, .40))).join(P.box(.41, .69, .07, O.BLACK, 0, (s*.64, 0, .035)))
        for k in range(3):
            d.join(P.box(.40, .02, .195, "wood", .006, (s*.64, -.384, .18+k*.215))).join(K.pull(.12, K.COPPER, .03).at(s*.64, -.394, .19+k*.215))
    put(d, -5.2, -58.4, z, (1.8, .85, .78))
    ins.join(K.book().turned("z", 9).at(-5.25, -58.5, z+.78))
    ship.term("term_log", (-5.25, -58.6, z+.85), "look", (0, -1, 0))
    ship.mark("captains_log", (-5.25, -58.5, z+.8))
    ins.join(K.desk_lamp().at(-4.6, -58.25, z+.78))
    ship.lamp("light_captains_desk", (-4.75, -58.45, z+1.2), "#FFC98A", .5, 3.5)
    ins.join(K.mug("#5F7F86").at(-5.85, -58.2, z+.78))
    put(K.chair(), -5.2, -59.35, z, (.5, .5, .5))
    ship.seat("seat_captains_desk", (-5.2, -59.35, z+.52), (-5.2, -59.3, z+1.25), "passenger")
    put(K.bunks(1, .95, 2.0, .9, .35, 1, False), -8.0, -64.6, z, (.95, 2.0, .7))
    put(K.lockers(1.4, 2.0, .5, 2, 1), -4.6, -65.62, z, (1.4, .5, 2.0), 180)
    put(K.shelf(1.8, 2.0, .36, 5, 21, "sheets"), -2.33, -61.2, z, (1.8, .36, 2.0), -90)
    # armoured shutter over the window, and the road through the Grindstone on the wall
    s = P.box(1.9, .05, .95, O.RIB, 0, (0, -.025, 0))
    for k in range(6):
        s.join(P.box(1.66, .03, .115, O.DGREY, .008, (0, -.062, -.325+k*.13)))
    for e in (-1, 1):
        s.join(P.box(.08, .09, .95, STEEL, 0, (e*.87, -.045, 0)))
    s.join(P.box(1.9, .16, .16, O.RIB, .015, (0, -.08, .53))).join(K.pull(.3, O.ORANGE, .05).at(0, -.077, -.32)).join(K.screws(K.corners(1.9, .95, -.05, .04)))
    dk.on_wall("y+", -57, -5.2, z+1.75, s)
    c = P.box(1.2, .012, .7, pal("#2E3A44", .8), 0, (0, -.012, 0))
    for e in (-1, 1):
        c.join(P.box(1.3, .035, .05, "wood", 0, (0, -.0175, e*.375))).join(P.box(.05, .035, .70, "wood", 0, (e*.625, -.0175, 0)))
    pts = [(-.45, -.2), (-.25, -.05), (0, .02), (.2, .16), (.42, .2)]
    for i, (x, y) in enumerate(pts):
        c.join(K.disc(.020, .010, O.ORANGE if i < 4 else "lightwarm", 12).at(x, -.018, y))
        if i:
            c.join(K.rod((pts[i-1][0], -.021, pts[i-1][1]), (x, -.021, y), .004, O.TAG, 4))
    for x, y, r in ((-.38, .16, .07), (.05, -.2, .11), (.40, -.08, .05)):
        c.join(K.lathe([(r-.006, 0), (r, 0), (r, .004), (r-.006, .004)], pal("#7D8E98", .8), 24).turned("x", 90).at(x, -.018, y))
    c.join(words("THE GRINDSTONE", .040, O.TAG).turned("x", 90).at(-.28, -.0215, .30))
    for i, (x, y) in enumerate(pts):
        c.join(words("12345"[i], .038, O.TAG).turned("x", 90).at(x+.035, -.0215, y-.055))
    dk.on_wall("y+", -57, -7.7, z+1.6, c)
    dk.keep(-5.2, -57.2, z+1.75, 1.0)
    dk.keep(-7.7, -57.2, z+1.6, .7)


def bridge(ship, dk, put, wreck):
    ins, z = ship.inside, BRIDGE
    zt = 29.7
    dk.room("bridge", "Bridge", -8.6, 8.6, -66, -50.6, z, zt, 0, windows=[("y+", -8.2, 8.2, z+.85, z+2.72), ("x-", -57.6, -51, z+.85, z+2.72), ("x+", -57.6, -51, z+.85, z+2.72)],
            floor_holes=[WELL, (-2, -61.9, -.8, -60.6)], lamps=(3, 3), energy=.55, walk=[(-.6, .6, -60, -58.2)], lean=("y-",))
    dk.rail((LIFT[0], LIFT[3]+.05), (LIFT[2]+.05, LIFT[3]+.05), (LIFT[2]+.05, LIFT[1]-.05), z=z)
    dk.rail((-2.05, -60.55), (-2.05, -61.95), (-.75, -61.95), z=z)
    low_station(ship, "pilot", 0, -53.4, z, .4, 1.5)
    fix_role(ship, "pilot")
    for x, y in ((.42, -53.0), (-.42, -53.1)):                   # a pod by each hand for the stick and the throttle
        ins.join(P.box(.13, .30, .10, O.DGREY, .015, (x, y, z+1.10))).join(P.box(.07, .10, .70, O.DGREY, 0, (x, y, z+.72))).join(P.box(.115, .27, .008, O.BLACK, 0, (x, y, z+1.150)))
        for k in range(3):
            ins.join(P.box(.02, .02, .012, ("lightgreen", O.RED, "lightamber")[k], 0, (x-.03+k*.03, y-.10, z+1.158)))
    stick = ship.part("stick_pilot", (.42, -53.0, z+1.15), where="inside")
    stick.join(K.lathe([(.04, 0), (.036, .015), (.026, .028), (.014, .04)], K.HOSE, 14, True)).join(K.rod((0, 0, 0), (0, .02, .13), .012, STEEL, 8)).join(P.box(.04, .05, .11, O.BLACK, .012, (0, .02, .17)))
    ship.moves(stick, "stick", turn=20, axis="x")
    lev = ship.part("lever_throttle", (-.42, -53.1, z+1.15), where="inside")
    lev.join(K.rod((0, 0, 0), (0, 0, .11), .012, STEEL, 8)).join(P.box(.05, .09, .04, O.ORANGE, .012, (0, 0, .13)))
    ship.moves(lev, "lever_throttle", turn=-50, axis="x")
    low_station(ship, "scanner", -3.2, -54.4, z)
    fix_role(ship, "scanner")
    low_station(ship, "engineer", 3.2, -54.4, z)
    fix_role(ship, "engineer")
    for i, (x, y, f) in enumerate(((-6.6, -59.2, "x-"), (-6.6, -62.2, "x-"), (6.6, -59.2, "x+"), (6.6, -62.2, "x+"))):
        station(ship, f"gunner_{i+1}", x, y, z, f)
        fix_role(ship, "gunner")
    ins.join(P.box(1.3, 1.3, .18, O.DGREY, 0, (0, -57.4, z+.09))).join(P.box(1.32, 1.32, .02, "grate", 0, (0, -57.4, z+.19)))
    for s in (-1, 1):
        ins.join(P.box(1.34, .03, .035, O.YELLOW, 0, (0, -57.4+s*.66, z+.184))).join(P.box(.03, 1.34, .035, O.YELLOW, 0, (s*.66, -57.4, z+.184)))
    ship.solid((0, -57.4, z+.1), (1.3, 1.3, .2), kind="floor")
    put(K.seat(), 0, -57.4, z+.2, (.5, .55, .55))
    ship.seat("seat_captain", (0, -57.4, z+.72), (0, -57.35, z+1.45), "crew")
    K.bay(ship, "scanner", -5.4, -65.2, z, (2.0, .9, 2.0), 180, reach=1.4)
    O.screen(ship, "screen_plot", (-2.6, -65.6, z+1.45), (0, 1, 0), 1.1, .6)
    ins.join(P.box(.40, .28, .20, O.DGREY, 0, (-2.6, -65.78, z+1.35)))
    dk.keep(-2.6, -65.8, z+1.45, .8)
    O.alert_lamp(ship, -8.465, -58.3, z+2.3, -1)
    O.alert_lamp(ship, 8.465, -58.3, z+2.3, 1)
