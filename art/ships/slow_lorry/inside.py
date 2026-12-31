"""Rooms of the Slow Lorry. Bow block: seven decks round one stair. Then a corridor under the load to the engineer's hall."""
import math
import numpy as np
from shipkit import T, chain, fine, prims as P, rot
from shipkit.mats import BLACK, DARK, RED, STEEL, pal
from drudge import harrow as H
from shipkit.mesh import Mesh
from .plan import *

WOOD = pal("#7A5335", .5)
G = H.GAP/2
SX = (STAIR["x0"]+STAIR["x1"])/2                                 # middle of the stair's fore door
LY = STAIR["y1"]-STAIR["land"]/2                                 # middle of a deck landing
FORE = STAIR["y1"]+H.GAP                                         # rooms ahead of the stair start here


def bulb(ship, name, pos, energy, reach):
    """Rooms here are three times the size of a small ship's, so the bulbs are brighter."""
    H.bulb(ship, name, pos, energy*3.6, reach*1.3)


def put(ship, mesh, x, y, z, size=None, turn=0):
    """Furniture with an optional solid (w, d, h) standing on z."""
    ship.inside.join(mesh, T(x, y, z) @ rot("z", turn))
    if size:
        w, d, h = size if turn % 180 == 0 else (size[1], size[0], size[2])
        ship.solid((x, y, z+h/2), (w, d, h), kind="furniture")


def on_wall(ship, mesh, x, y, z, face):
    """Things drawn on z = 0 facing +Z, hung on a wall that faces +x, -x, +y or -y."""
    a = {"+x": rot("z", 90), "-x": rot("z", -90), "+y": rot("z", 180), "-y": np.eye(4)}[face]
    ship.inside.join(mesh, chain(T(x, y, z), a, rot("x", 90)))


def table(w, d, top="wood"):
    m = P.box(w, d, .05, top, .012, (0, 0, .74))
    for x in (-1, 1):
        m.join(P.box(.07, d*.8, .05, H.YELLOW, 0, (x*(w/2-.2), 0, .03)))
        m.join(P.box(.07, .07, .7, H.YELLOW, 0, (x*(w/2-.2), 0, .37)))
    return m


def bench(w):
    return P.box(w, .36, .07, "leather", .02, (0, 0, .43)).join(P.box(w-.3, .06, .4, H.YELLOW, 0, (0, 0, .2)))


def frames(ship, x0, x1, ys, z, top):
    for y in ys:
        H.portal(ship, x0, x1, y, z, top)


def door(side, name, at, a, b, slide=1, z=0, w=.95, h=2.05):
    return dict(side=side, at=at, w=w, h=h, name=name, joins=(a, b), slide=slide, z=z)


def gap(side, at, z=0, w=.95, h=2.05):
    return dict(side=side, at=at, w=w, h=h, z=z, kind="gap")


def glass(side, floor):
    return [dict(side="+x" if side > 0 else "-x", at=y, w=WW, h=WH, z=z-WH/2-floor, kind="window")
            for sd, y, z in WINDOWS if sd == side and abs(z-floor-1.05) < .1]


def stairwell(ship):
    x0, x1, y0, y1, land = (STAIR[k] for k in ("x0", "x1", "y0", "y1", "land"))
    z0, top = DECKS[0], DECKS[-1]+HEAD
    cuts = [gap("-x", LY, z-z0) for z in (DECKS[0], DECKS[1], DECKS[3])]
    cuts += [gap("+y", SX, z-z0) for z in DECKS[1:]]
    H.box_room(ship, "stair", "Stairwell", (x0, y0, z0), (x1, y1, top), 1, cuts, walls=H.GREYWALL)
    w = (x1-x0-.1)/2
    a, b = x0+w/2, x1-w/2
    run = y1-y0-2*land
    for k, z in enumerate(DECKS[:-1]):
        if k:
            landing(ship, x0, x1, y1-land, y1, z)
        landing(ship, x0, x1, y0, y0+land, z+2)
        flight(ship, (a, y1-land, z), 2, run, w-.12, (0, -1), rails=False)
        flight(ship, (b, y0+land, z+2), 2, run, w-.12, (0, 1), rails=False)
        if fine():                                               # one rail between the flights
            m = (a+b)/2
            ship.inside.join(P.tube([(m, y1-land, z+.95), (m, y0+land, z+2.95), (m, y0+land-.12, z+2.95), (m, y1-land, z+4.9)], .022, H.YELLOW, 6, .05))
            for t in (.02, .5, .98):
                y = y1-land-run*t
                ship.inside.join(P.rod((m, y, z+2*t-.1), (m, y, z+2*t+.95), .016, H.YELLOW, 6))
        bulb(ship, f"light_stair_{k+1}", (SX, y0+.35, z+3.7), 1.1, 6)
        bulb(ship, f"light_landing_{k+1}", (SX+.5, y1-.35, z+3.9), .7, 5)
        on_wall(ship, P.box(.6, .3, .03, H.YELLOW, 0), x1-.02, LY, z+1.7, "-x")
    landing(ship, x0, x1, y1-land, y1, DECKS[-1])


def flight(ship, *a, **k):
    """Stairs with plate treads: grating is too dark in a tall shaft."""
    m = Mesh()
    m.pivot = (0, 0, 0)
    H.stairs(ship, *a, part=m, **k)
    m.f = [(i, "deck" if t == "grate" else t, s, u) for i, t, s, u in m.f]
    ship.inside.join(m)


def landing(ship, x0, x1, y0, y1, z):
    ship.inside.join(P.box(x1-x0, y1-y0, .05, "deck", 0, ((x0+x1)/2, (y0+y1)/2, z-.025)))
    ship.inside.join(P.box(x1-x0, .05, .14, H.YELLOW, 0, ((x0+x1)/2, y0 if y0 > STAIR["y0"]+1 else y1, z-.08)))
    ship.solid(((x0+x1)/2, (y0+y1)/2, z-.05), (x1-x0, y1-y0, .1), kind="floor")


def hold(ship):
    x, y0, y1, z = 7.0, 77.5, 90.8, HOLD_Z
    r = RAMP
    hole = (-r["half"], r["y"], r["half"], r["y"]+r["long"])
    st = (3.0, 78.6, 4.3, 83.6)                                  # stair up to the suit room
    H.box_room(ship, "hold", "Small hold", (-x, y0, z), (x, y1, DECKS[0]-.12), 0, walls=H.WALL, floor="deck",
               floor_holes=[hole], ceil_holes=[st])
    flight(ship, (3.65, 78.7, z), 4.0, 4.9, 1.1, (0, 1))
    frames(ship, -x, x, (78.2, 84.2, 90.2), z, DECKS[0]-.12)
    for i, (cx, cy) in enumerate([(a, b) for a in (-6.2, -4.85) for b in np.arange(80.6, 90, 1.45)]+[(6.2, b) for b in np.arange(80.6, 90, 1.45)]):
        ship.crate_slot((cx, cy, z))
        if i % 4 != 3:
            put(ship, P.crate(("#5D6146", "#9A5A2C", "#B4AE9D")[i % 3]), cx, cy, z, (1.2, 1.2, 1.15))
    for s in (-1, 1):
        ship.inside.join(P.box(.1, r["long"]+.2, .015, H.YELLOW, 0, (s*(r["half"]+.1), r["y"]+r["long"]/2, z+.008)))
    ship.inside.join(P.box(.2, 12.5, .3, H.YELLOW, .02, (0, 84.2, DECKS[0]-.35)))   # hoist beam over the ramp
    ship.inside.join(P.box(.5, .6, .5, H.GREYWALL, .04, (0, 86, DECKS[0]-.75)))
    ship.inside.join(P.rod((0, 86, DECKS[0]-1), (0, 86, DECKS[0]-1.9), .02, STEEL))
    on_wall(ship, H.switches(5, 3, .08), -1.9, y0+.02, z+1.35, "+y")
    ship.term("term_ramp", (-1.9, y0+.05, z+1.35), "door_boarding", (0, 1, 0))
    for i, (a, b) in enumerate(((-3.2, 81), (-3.2, 87.5), (5, 86))):
        bulb(ship, f"light_hold_{i+1}", (a, b, DECKS[0]-.13), 1.6, 9)
    return st


def deck_one(ship, st):
    z, c, top = DECKS[0], CORRIDOR, DECKS[0]+HEAD
    # suit room over the hold
    H.box_room(ship, "suit_room", "Suit room", (-4.6, FORE, z), (5.2, 88, top), 1,
               [door("-y", "door_suit", 0, "corridor_1", "suit_room", w=1.2)], floor_holes=[st], walls=H.GREYWALL, floor="deck")
    for i, y in enumerate(np.arange(78, 86.5, .75)):
        put(ship, H.locker(.65, .5, 1.95), -4.3, y, z, (.65, .5, 1.95), 90)
    put(ship, bench(3), -2.4, 81, z, (3, .4, .46), 90)
    rail = [(st[0]-.06, st[3]-.1), (st[0]-.06, st[1]), (st[2]+.06, st[1]), (st[2]+.06, st[3]-.1)]
    ship.inside.join(P.rail([(a, b, z+1) for a, b in rail], .022))
    for s in (st[0]-.06, st[2]+.06):
        ship.solid((s, (st[1]+st[3])/2, z+.5), (.04, st[3]-st[1], 1.0), kind="rail")
    ship.solid(((st[0]+st[2])/2, st[1]-.02, z+.5), (st[2]-st[0], .04, 1.0), kind="rail")
    for x in (-3, 0, 3):                                         # helmets on the end wall
        put(ship, H.locker(1.0, .45, 1.2, H.GREYWALL), x, 87.75, z, (1, .45, 1.2))
        ship.inside.join(P.cyl(.16, .3, "canvas", 14, bevel=.05).at(x, 87.7, z+1.2))
    ship.term("term_suits", (-4.0, 82, z+1.2), "suits", (1, 0, 0))
    frames(ship, -4.6, 5.2, (76.4, 84.6, 87.2), z, top)
    H.pipes(ship, 5.2, z+.35, FORE+.1, 87.9, -1, [(1.3, .06, H.PIPERED), (1.5, .1, H.LAG), (1.75, .05, STEEL)])
    for i, y in enumerate((78.5, 86)):
        bulb(ship, f"light_suit_{i+1}", (.6, y, top), 1.4, 8)
    for x in (1.9,):
        put(ship, P.extinguisher(), x, FORE+.15, z+.02)


def deck_rooms(ship):
    z = DECKS[1]
    H.box_room(ship, "workshop", "Workshop", (-1.6, FORE, z), (6, 84, z+HEAD), 2, [door("-y", "door_workshop", SX, "stair", "workshop")], floor="deck")
    for y in (78.5, 81.5):
        put(ship, table(2.4, .8, "bare"), 5.55, y, z, (2.4, .8, .8), 90)
        on_wall(ship, P.box(2.4, 1.0, .02, H.OLIVE, 0), 5.98, y, z+1.6, "-x")
        if fine():
            for k in range(7):
                ship.inside.join(P.rod((5.93, y-1+.32*k, z+1.3+.1*(k % 2)), (5.93, y-1+.32*k, z+1.85), .018, STEEL if k % 3 else RED, 6))
    ship.inside.join(P.box(.3, .4, .25, H.PIPEBLUE, .03, (5.4, 78, z+.9)))
    ship.inside.join(P.box(.5, .24, .22, RED, .02, (5.4, 82, z+.88)))
    put(ship, H.locker(1.2, .6, 1.9, H.GREYWALL), -1.3, 80, z, (1.2, .6, 1.9), 90)
    put(ship, H.locker(1.2, .6, 1.9, H.GREYWALL), -1.3, 81.3, z, (1.2, .6, 1.9), 90)
    for k in range(3):
        put(ship, P.crate(("#8E2F22", "#5D6146", "#9A5A2C")[k], .8, .7), -.9+.95*k, 83.5, z, (.8, .8, .7))
    ship.term("term_workbench", (5.2, 81.5, z+.9), "workbench", (-1, 0, 0))
    frames(ship, -1.6, 6, (76.4, 79.3, 82.4), z, z+HEAD)
    H.pipes(ship, -1.6, z+.3, FORE+.1, 79, 1)
    on_wall(ship, H.hose_coil(), 3.6, 83.98, z+1.5, "-y")
    bulb(ship, "light_workshop_1", (2, 78, z+HEAD), 1.4, 8)
    bulb(ship, "light_workshop_2", (2, 82, z+HEAD), 1.2, 7)

    H.box_room(ship, "sick_bay", "Sick bay", (-4.4, 68.4, z), (CORRIDOR, 75.2, z+HEAD), 2,
               [door("+x", "door_sick", LY, "stair", "sick_bay", -1)], walls="ribbed", floor="deck", ceil="lining")
    for i, y in enumerate((70, 72.4)):
        b = P.box(.85, 2.0, .12, "cloth", .04, (0, 0, .62)).join(P.box(.8, 1.95, .5, "lining", .03, (0, 0, .29)))
        b.join(P.box(.6, .35, .1, H.CREAM, .04, (0, .75, .72)))
        put(ship, b, -3.35, y, z, (.85, 2, .7), 90)
        on_wall(ship, P.box(.5, .35, .05, DARK, .01), -4.38, y, z+1.6, "+x")
        on_wall(ship, P.box(.42, .27, .01, "lightgreen", 0, (0, 0, .055)), -4.38, y, z+1.6, "+x")
    put(ship, H.locker(1.4, .5, 1.9, "lining"), -1, 68.7, z, (1.4, .5, 1.9), 180)
    on_wall(ship, P.box(.4, .13, .02, RED, 0).join(P.box(.13, .4, .021, RED, 0)), .6, 68.42, z+1.7, "+y")
    ship.term("term_medical", (-2.3, 72.2, z+.9), "medical_bed", (1, 0, 0))
    ship.inside.join(P.strip_light(3).turned("z", 90).at(-1, 71.6, z+HEAD))
    ship.lamp("light_sick", (-1, 71.6, z+HEAD-.2), "#FFF4E0", 3, 10)

    z = DECKS[2]
    H.box_room(ship, "mess", "Mess", (.6, FORE, z), (WALL_X, 83.4, z+HEAD), 3,
               [door("-y", "door_mess", SX, "stair", "mess")]+glass(1, z), floor="deck")
    for x in (6, 9.6):
        put(ship, table(2.4, .95), x, 80, z, (2.4, .95, .78), 90)
        for s in (-1, 1):
            put(ship, bench(2.2), x+s*.85, 80, z, None, 90)
        if fine():
            for k in range(3):
                ship.inside.join(P.cyl(.04, .09, RED if k % 2 else H.CREAM, 10).at(x+.2*(-1)**k, 79.3+.6*k, z+.765))
    k = P.box(5, .65, .9, H.OLIVE, .02, (0, 0, .45)).join(P.box(5.05, .7, .04, "bare", .01, (0, 0, .92)))
    k.join(P.box(1.0, .1, .5, DARK, .02, (-1.2, -.34, .45))).join(P.box(5, .4, .7, "harrow_grey", .02, (0, .13, 1.95)))
    for i in range(4):
        k.join(P.cyl(.12, .015, BLACK, 14).at(-1.5+.3*(i % 2), -.13+.3*(i//2), .94))
    k.join(P.cyl(.13, .2, RED, 14, r2=.09).at(-.6, .05, .94))
    put(ship, k, 3.4, 83.03, z, (5, .65, .95))
    ship.term("term_galley", (3.4, 82.6, z+1), "galley", (0, -1, 0))
    H.pipes(ship, .6, z+.3, FORE+.1, 82.5, 1)
    frames(ship, .6, WALL_X, (75.6, 78, 80.5, 82.7), z, z+HEAD)
    for i, x in enumerate((3, 8)):
        bulb(ship, f"light_mess_{i+1}", (x, 79.4, z+HEAD), 1.6, 9)
    on_wall(ship, H.hose_coil(), 5.6, FORE+.02, z+1.5, "+y")

    z = DECKS[3]
    H.box_room(ship, "bunks", "Bunks", (.6, FORE, z), (WALL_X, 85, z+HEAD), 4,
               [door("-y", "door_bunks", SX, "stair", "bunks")]+glass(1, z), floor="deck")
    for i, x in enumerate((1.5, 3.9, 6.3, 8.7)):
        m = H.bunk().join(H.bunk().at(0, 0, 1.15))
        for sx in (-1, 1):
            for y in (-.95, .95):
                m.join(P.box(.05, .05, 2.1, H.YELLOW, 0, (sx*.36, y, 1.05)))
        m.join(P.box(.02, .8, .85, H.OLIVE if i % 2 else pal("#7A3B2A", .95), 0, (-.42, .5, 1.95)))
        put(ship, m, x, 83.95, z, (.8, 2, 2.1))
        put(ship, H.locker(.6, .45, 1.9), x+.8, 84.7, z, (.6, .45, 1.9))
    put(ship, table(1.8, .9), 8.6, 78.6, z, (1.8, .9, .78))
    for s in (-1, 1):
        put(ship, bench(1.8), 8.6, 78.6+s*.85, z)
    frames(ship, .6, WALL_X, (75.6, 78, 80.5, 82.7), z, z+HEAD)
    for i, x in enumerate((3.4, 8.6)):
        bulb(ship, f"light_bunks_{i+1}", (x, 80.4, z+HEAD), 1.3, 9)

    H.box_room(ship, "washroom", "Washroom", (-3.4, 69.5, z), (CORRIDOR, 75.2, z+HEAD), 4,
               [door("+x", "door_wash", LY, "stair", "washroom", -1)], walls="ribbed", floor="deck", ceil="lining")
    for k in range(3):
        y = 70.3+1.25*k
        ship.inside.join(P.box(1.2, .05, 2.1, "harrow_grey", .01, (-2.8, y+.6, z+1.05)))
        ship.solid((-2.8, y+.6, z+1.05), (1.2, .05, 2.1))
        ship.inside.join(P.rod((-3.3, y, z), (-3.3, y, z+2.1), .02, STEEL)).join(P.cyl(.1, .04, STEEL, 12).at(-3.15, y, z+2.08))
    b = P.box(2.6, .5, .15, "bare", .03, (0, 0, .82))
    for k in range(3):
        b.join(P.cyl(.17, .02, DARK, 16).at(-.85+.85*k, -.02, .895)).join(P.rod((-.85+.85*k, .2, .9), (-.85+.85*k, .05, 1.1), .015, STEEL))
    put(ship, b, 0, 69.8, z, (2.6, .5, .9), 180)
    on_wall(ship, P.box(2.6, .7, .02, "bare", 0), 0, 69.52, z+1.6, "+y")
    ship.inside.join(P.strip_light(2.4).at(-.6, 72.5, z+HEAD))
    ship.lamp("light_wash", (-.6, 72.5, z+HEAD-.2), "#FFF4E0", 2.6, 9)

    z = DECKS[4]
    H.box_room(ship, "captain", "Captain's cabin", (1.0, FORE, z), (WALL_X, 83, z+HEAD), 5,
               [door("-y", "door_captain", SX, "stair", "captain")]+glass(1, z), floor="deck", walls=H.OLIVE)
    put(ship, H.bunk(2.0, 1.2), 1.75, 81.6, z, (1.2, 2, .6), 180)
    put(ship, table(2.2, 1.1), 8.8, 79.5, z, (2.2, 1.1, .78), 90)
    put(ship, P.seat(H.YELLOW, "leather"), 10.2, 79.5, z, None, 90)
    put(ship, H.locker(1.2, .5, 2.0, WOOD), 4.2, 82.7, z, (1.2, .5, 2))
    put(ship, H.locker(2.4, .4, 1.1, WOOD), 7, 82.75, z, (2.4, .4, 1.1))
    if fine():
        for k in range(14):
            ship.inside.join(P.box(.05, .2, .24+.05*(k % 3), (RED, H.OLIVE, H.CREAM, H.PIPEBLUE)[k % 4], 0, (6.1+.08*k, 82.75, z+1.24)))
        ship.inside.join(P.box(.6, .4, .01, H.CREAM, 0, (8.7, 79.2, z+.77)))
    ship.inside.join(P.box(3.4, 2.4, .02, pal("#6B2A1E", .95), 0, (8, 79.3, z+.012)))
    ship.term("term_log", (8.4, 79.5, z+.85), "log", (-1, 0, 0))
    frames(ship, 1, WALL_X, (75.6, 78, 80.5, 82.6), z, z+HEAD)
    bulb(ship, "light_captain_1", (4.5, 79.3, z+HEAD), 1.2, 7)
    bulb(ship, "light_captain_2", (9.6, 79.3, z+HEAD), 1.2, 7)

    z = DECKS[5]
    H.box_room(ship, "instruments", "Instrument room", (.4, FORE, z), (5.6, 83.4, z+HEAD), 6, [door("-y", "door_instruments", SX, "stair", "instruments")], floor="deck")
    for k in range(6):
        put(ship, rack(k), 5.22, 77+1.1*k, z, (1.0, .7, 2.1), -90)
        put(ship, rack(k+6), .78, 77+1.1*k, z, (1.0, .7, 2.1), 90)
    ship.term("term_signals", (4.8, 79.2, z+1.2), "signals", (-1, 0, 0))
    frames(ship, .4, 5.6, (76.3, 83.2), z, z+HEAD)
    bulb(ship, "light_instruments_1", (3, 77.6, z+HEAD), 1.2, 7)
    bulb(ship, "light_instruments_2", (3, 81.6, z+HEAD), 1.2, 7)


def rack(k):
    m = P.box(1.0, .68, 2.1, "harrow_grey", .02, (0, 0, 1.05))
    for i in range(4):
        m.join(P.box(.86, .03, .36, DARK, .006, (0, -.35, .4+.45*i)))
    m.join(H.switches(9, 3, .08, 50+k).turned("x", 90).at(0, -.36, 1.75-.45*(k % 2)))
    return m.join(H.gauges(3, .08).turned("x", 90).at(0, -.36, 1.3-.45*(k % 2)))


def bridge(ship):
    z, x, y0, y1 = DECKS[-1], BRIDGE["x"], BRIDGE["y0"], BRIDGE["y1"]
    top, sill, head = z+HEAD, BRIDGE["sill"], BRIDGE["top"]
    side = [dict(side=s, at=87.7, w=7.0, h=head-sill-.45, z=sill+.45, kind="window") for s in ("+x", "-x")]
    H.box_room(ship, "bridge", "Bridge", (-x, y0, z), (x, y1, top), 7,
               [door("-y", "door_bridge", SX, "stair", "bridge"),
                dict(side="+y", at=0, w=2*x-.2, h=head-sill, z=sill, kind="window")]+side, walls=H.GREYWALL, floor="deck")
    # pilot sits right at the glass on a low step
    ship.inside.join(P.box(3.4, 2.6, .2, "deck", .02, (0, 90.0, z+.1)))
    ship.inside.join(P.box(3.4, .06, .21, H.YELLOW, 0, (0, 88.7, z+.1)))
    ship.solid((0, 90, z+.1), (3.4, 2.6, .2), kind="floor")
    py = 90.0
    put(ship, P.seat(H.YELLOW, "leather"), 0, py, z+.2)
    ship.solid((0, py, z+.45), (.6, .6, .5), kind="furniture")
    ship.seat("seat_pilot", (0, py, z+.72), (0, py+.12, z+1.55), "pilot")
    for s in (-1, 1):                                            # consoles either side, so the view ahead stays open
        c = P.box(.5, 1.5, .62, H.GREYWALL, .03, (0, 0, .31)).join(P.box(.52, 1.52, .04, DARK, .01, (0, 0, .64)))
        put(ship, c, s*.85, py+.35, z+.2, (.5, 1.5, .66))
        ship.inside.join(H.switches(5, 9, .07, 7+s).at(s*.85, py-.05, z+.86))
    for k in range(3):
        ship.inside.join(P.rod((.72+.1*k, py+.45, z+.85), (.72+.1*k, py+.52, z+1.05), .013, STEEL))
        ship.inside.join(P.cyl(.03, .05, (RED, H.YELLOW, BLACK)[k], 10).at(.72+.1*k, py+.52, z+1.05))
    ship.inside.join(P.rod((-.72, py+.4, z+.85), (-.72, py+.4, z+1.08), .02, BLACK))
    H.screen(ship, "screen_course", (-1.02, 91.05, z+1.0), .44, .33, 25, 22)
    H.screen(ship, "screen_systems", (1.02, 91.05, z+1.0), .44, .33, 25, -22)
    H.screen(ship, "screen_load", (0, 91.15, z+.5), .44, .33, 50)
    for s in (-1, 1):                                            # arms that carry the screens
        ship.inside.join(P.rod((s*1.02, 91.12, z+.86), (s*1.02, 91.12, z+1.0), .03, DARK))
    ship.inside.join(P.rod((0, 91.3, z), (0, 91.3, z+.4), .04, DARK))
    ship.term("term_flight", (.72, py+.3, z+.9), "flight", (0, -1, 0))
    # two desks behind and to the sides
    for s, role, name in ((-1, "navigator", "navigator"), (1, "scanner", "scanner")):
        X = s*3.9
        desk(ship, X, 90.2, z, 2.4)
        put(ship, P.seat(H.YELLOW, "leather"), X, 89.1, z, (.6, .6, .6))
        ship.seat("seat_"+name, (X, 89.1, z+.52), (X, 89.2, z+1.28), role)
        ship.term("term_"+name, (X, 89.95, z+.9), role, (0, -1, 0))
        H.screen(ship, "screen_flight" if s < 0 else "screen_radar", (X, 90.42, z+1.13), .52, .39, 15)
        ship.inside.join(H.switches(6, 4, .07, 20+s).at(X-.75, 90.05, z+.8))
        ship.inside.join(H.gauges(3, .07).turned("x", 60).at(X+.8, 90.35, z+1.0))
    # engineer's board on the starboard side
    X = 5.55
    for y in (79, 80.2, 81.4):
        put(ship, rack(int(y)), X+.05, y, z, (1.0, .7, 2.1), -90)
    put(ship, P.seat(H.YELLOW, "leather"), 4.3, 80.2, z, (.6, .6, .6), -90)
    ship.seat("seat_engineer", (4.3, 80.2, z+.52), (4.4, 80.2, z+1.28), "engineer", (1, 0, 0))
    ship.term("term_engineer", (5.1, 81.0, z+1.2), "power", (-1, 0, 0))
    # chart table, lockers, kettle
    put(ship, table(2.6, 1.5, "wood"), -2.6, 80.5, z, (2.6, 1.5, .78))
    ship.inside.join(P.box(1.9, 1.0, .01, H.CREAM, 0, (-2.6, 80.5, z+.772)))
    ship.term("term_chart", (-2.6, 79.8, z+.85), "map", (0, -1, 0))
    for k in range(3):
        put(ship, H.locker(.8, .5, 1.95), -4.8+.85*k, 75.65, z, (.8, .5, 1.95), 180)
    on_wall(ship, H.hose_coil(), -5.98, 78, z+1.5, "+x")
    put(ship, P.extinguisher(), 1.8, 75.5, z)
    frames(ship, -x, x, (77.6, 83.6), z, top)
    ship.inside.join(P.box(2*x, .3, .22, DARK, .02, (0, 90.6, top-.13)))
    for k in (-2.5, 0, 2.5):
        ship.inside.join(H.switches(12, 2, .08, 33).turned("x", 180).at(k, 90.6, top-.24))
    ship.inside.join(P.tube([(-1.3, 91.3, top-.3), (-1.3, 91.3, top-.5), (1.3, 91.3, top-.5), (1.3, 91.3, top-.3)], .02, H.YELLOW, 8, .06))
    for i, (a, b) in enumerate(((0, 79.5), (-3.5, 86), (3.5, 86))):
        bulb(ship, f"light_bridge_{i+1}", (a, b, top), .9, 8)


def desk(ship, x, y, z, w):
    m = P.box(w, .7, .74, H.GREYWALL, .03, (0, 0, .37)).join(P.box(w+.04, .74, .04, DARK, .01, (0, 0, .76)))
    put(ship, m, x, y, z, (w, .7, .78))


def corridor(ship):
    """Main corridor, nose to tail under the containers, in eight closed sections."""
    c, z, top = CORRIDOR, DECKS[0], DECKS[0]+HEAD
    edges = [75.2]+[62.0-126.0*k/7 for k in range(8)]
    n = len(edges)-1
    for i in range(n):
        y1, y0 = edges[i]-(G if i else 0), edges[i+1]+G
        name = f"corridor_{i+1}"
        cut = [gap("+y", 0, w=1.2)]
        if i == 0:
            cut.append(door("+x", "door_stair", LY, "stair", "corridor_1", -1))
        cut.append(door("-y", f"door_corridor_{i+1}", 0, name, f"corridor_{i+2}" if i < n-1 else "engine_hall", 1 if i % 2 else -1, w=1.2))
        H.box_room(ship, name, f"Main corridor {i+1}", (-c, y0, z), (c, y1, top), 1, cut, floor="grate")
        ins = ship.inside
        for s in (-1, 1):
            ins.join(P.box(.07, y1-y0, .012, H.YELLOW, 0, (s*.75, (y0+y1)/2, z+.006)))
            ins.join(P.box(.55, y1-y0, .02, "deck", 0, (s*1.22, (y0+y1)/2, z+.004)))
        k = max(2, round((y1-y0)/3))
        ys = [y0+(y1-y0)*(j+.5)/k for j in range(k)]
        for y in ys:
            H.portal(ship, -c, c, y, z, top, .1, .14, gusset=.42)
        near = y0+.5, (y1-.5 if i else 73.2)
        H.pipes(ship, -c, z+.3, *near, 1)
        ins.join(H.pipe([(c-.2, near[0], top-.2), (c-.2, near[1], top-.2)], .1, H.YELLOW, 3))
        ins.join(H.pipe([(c-.38, near[0], top-.12), (c-.38, near[1], top-.12)], .045, H.PIPERED, 3))
        ins.join(P.box(.5, near[1]-near[0], .16, "harrow_grey", .02, (-.75, sum(near)/2, top-.12)))      # duct
        if fine():                                               # cable bundle overhead
            for j, m in enumerate((RED, BLACK, H.YELLOW, BLACK, H.PIPERED, H.OLIVE)):
                ins.join(P.rod((-.05+.06*j, near[0], top-.10-.02*(j % 2)), (-.05+.06*j, near[1], top-.10-.02*((j+1) % 2)), .016, m, 5))
        for j, (a, b) in enumerate(zip(ys, ys[1:])):             # starboard wall: something between every pair of frames
            y = (a+b)/2
            if i == 0 and b > 71.5:
                continue
            kind = (i*2+j) % 5
            if kind == 0:
                put(ship, H.locker(.9, .3, 1.95, H.GREYWALL), c-.15, y-.48, z, (.9, .3, 1.95), -90)
                put(ship, H.locker(.9, .3, 1.95, H.GREYWALL), c-.15, y+.48, z, (.9, .3, 1.95), -90)
            elif kind == 1:
                on_wall(ship, P.box(1.4, 1.3, .1, "harrow_grey", .02), c, y, z+1.35, "-x")
                on_wall(ship, H.gauges(4, .1), c-.1, y, z+1.72, "-x")
                on_wall(ship, H.switches(12, 6, .08, i+j), c-.1, y, z+1.18, "-x")
            elif kind == 2:
                for d in (-.13, .13):
                    put(ship, P.extinguisher(), c-.12, y+d, z+.35)
                on_wall(ship, P.box(.6, .3, .03, RED, .005), c, y, z+1.35, "-x")
            elif kind == 3:
                on_wall(ship, H.hose_coil(), c-.01, y, z+1.35, "-x")
            else:
                on_wall(ship, P.box(1.0, .7, .25, H.OLIVE, .03, (0, 0, .125)), c, y, z+1.3, "-x")
                on_wall(ship, H.handwheel(.2), c-.25, y, z+1.3, "-x")
        for j, y in enumerate(np.linspace(y0+3, y1-3, 3) if i else (68.5,)):
            bulb(ship, f"light_corridor_{i+1}_{j+1}", (.45, float(y)+.2, top), 1.1, 7)


def hall(ship):
    """Engineer's hall: the eight big parts in two rows, fuel mains running aft down the middle."""
    lo, hi = HALL
    z, top = lo[2], hi[2]
    H.box_room(ship, "engine_hall", "Engineer's hall", lo, hi, 1, [gap("+y", 0, w=1.2)], walls=H.GREYWALL)
    kinds = ["shield", "cooler", "air_plant", "scanner", "reactor", "long_drive", "engines", "tanks"]
    for i, k in enumerate(kinds):
        s = 1 if i % 2 else -1
        y = -68.5-4.6*(i//2)
        H.bay(ship, k, (s*8.9, y, z), (-s, 0, 0), 1.7)
        on_wall(ship, H.gauges(4, .16), s*8.98, y, z+2.7, "-x" if s > 0 else "+x")
        ship.inside.join(H.pipe([(s*8.6, y+1.6, z), (s*8.6, y+1.6, top)], .16, (H.PIPERED, H.PIPEBLUE, H.LAG, H.YELLOW)[i//2], 1.5))
    for y in np.arange(-87, -64, 4.6):
        H.portal(ship, lo[0], hi[0], y+.3, z, top, .3, .35, gusset=1.3)
    for x in (-1.3, 1.3):                                        # fuel mains overhead, dropping to the thrust wall
        ship.inside.join(H.pipe([(x, -64.4, top-1.1), (x, -86, top-1.1), (x, -87.9, top-1.1)], .5, H.LAG if x < 0 else H.PIPERED, 2.3, corner=.5))
    for s in (-1, 1):
        ship.inside.join(P.box(.8, 23, .25, "harrow_grey", .02, (s*4.5, -76, top-.6)))
        for y in (-84.5, -77, -69.5):
            bulb(ship, f"light_hall_{'r' if s > 0 else 'l'}_{int(-y)}", (s*4.5, y, top-.75), 2.4, 11)
    for s in (-1, 1):                                            # marked lanes in front of the parts
        for x in (s*2.2, s*6.6):
            ship.inside.join(P.box(.12, 22.4, .012, H.YELLOW, 0, (x, -76.4, z+.008)))
        ship.inside.join(P.box(4.2, 22.4, .008, "deck", 0, (s*4.4, -76.4, z+.004)))
    # turbopump row on the centre line, with a rail round it
    for k in range(3):
        y = -76-3.4*k
        m = P.cyl(.75, 1.9, "bare", 24, bevel=.06).join(P.cyl(.95, .25, H.YELLOW, 24)).join(P.cyl(.4, 2.6, "darkmetal", 16).at(z=1.8))
        for a in range(6):
            m.join(P.rod((.62*math.cos(a*1.047), .62*math.sin(a*1.047), 1.88), (.62*math.cos(a*1.047), .62*math.sin(a*1.047), 2.0), .05, STEEL, 6))
        m.join(H.gauges(2, .1).turned("x", 90).at(0, -.8, 1.3)).join(H.handwheel(.28).turned("y", 90).at(.74, 0, 1.1))
        put(ship, m, 0, y, z, (1.7, 1.7, 3))
    # engineer's desk facing aft wall gauges
    desk(ship, 3.2, -66.2+1, z, 2.2)
    ship.inside.join(H.switches(16, 5, .08, 4).at(3.2, -65.25, z+.8))
    ship.inside.join(H.gauges(5, .12).turned("x", 70).at(3.2, -64.95, z+1.2))
    put(ship, P.seat(H.YELLOW), 3.2, -66.4, z, (.6, .6, .6))
    ship.seat("seat_hall", (3.2, -66.4, z+.52), (3.2, -66.3, z+1.28), "engineer")
    ship.term("term_hall", (3.2, -65.6, z+.9), "power", (0, -1, 0))
    put(ship, H.toolbox(), -2.2, -67, z)
    put(ship, P.extinguisher(), -1.2, -64.3, z)


def build(ship):
    st = hold(ship)
    deck_one(ship, st)
    stairwell(ship)
    deck_rooms(ship)
    bridge(ship)
    corridor(ship)
    hall(ship)
