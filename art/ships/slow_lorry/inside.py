"""Rooms of the Slow Lorry. Bow block: seven decks round one stair. Then a corridor under the load to the engineer's hall."""
import math
import numpy as np
from shipkit import T, chain, fine, rot
from shipkit.mats import BLACK, DARK, RED, STEEL, pal
from drudge import harrow as H
from shipkit.mesh import Mesh
from .plan import *
from drudge.things import P

WOOD = pal("#7A5335", .5)
G = H.GAP/2
SX = (STAIR["x0"]+STAIR["x1"])/2                                 # middle of the stair's fore door
LY = STAIR["y1"]-STAIR["land"]/2                                 # middle of a deck landing
FORE = STAIR["y1"]+H.GAP                                         # rooms ahead of the stair start here


def bulb(ship, name, pos, energy, reach):
    """Rooms here are three times the size of a small ship's, so the bulbs are brighter."""
    H.bulb(ship, name, pos, energy*3.6, reach*1.3)


def put(ship, mesh, x, y, z, size=None, turn=0):
    """Something drawn round its middle, with an optional solid (w, d, h) standing on z."""
    ship.inside.join(mesh, T(x, y, z) @ rot("z", turn))
    if size:
        w, d, h = size if turn % 180 == 0 else (size[1], size[0], size[2])
        ship.solid((x, y, z+h/2), (w, d, h), kind="furniture")


BACK = {"-y": 0, "+y": 180, "+x": 90, "-x": -90}


def stand(ship, mesh, wall, p, u, z, size=None):
    """Something drawn with its back at y = 0, set against a wall at p that faces `wall`, u along it. size: (w, d, h) of its solid."""
    x, y = (p, u) if wall[1] == "x" else (u, p)
    c = T(x, y, z) @ rot("z", BACK[wall])
    ship.inside.join(mesh, c)
    if size:
        w, d, h = size
        a = c @ np.array([0, -d/2, h/2, 1])
        ship.solid(tuple(a[:3]), (w, d, h) if wall[1] == "y" else (d, w, h), kind="furniture")


def hang(ship, mesh, wall, p, u, z):
    """Something drawn on z = 0 facing +Z, hung on a wall at p that faces `wall`, u along it."""
    x, y = (p, u) if wall[1] == "x" else (u, p)
    ship.inside.join(mesh, chain(T(x, y, z), rot("z", BACK[wall]), rot("x", 90)))


def skirt(ship, wall, p, a, b, z, clear=(), rub=.95):
    H.skirt(ship, wall[1]+wall[0], p, a, b, z, clear, rub)


def rails(ship, wall, p, a, b, z, spec, through=()):
    """Pipes along a side wall between two end walls."""
    H.pipes(ship, p, z, a, b, 1 if wall[0] == "+" else -1, spec, valves=False, through=through)


def frames(ship, x0, x1, ys, z, top, gusset=0):
    for y in ys:
        H.portal(ship, x0, x1, y, z, top, gusset=gusset)


def door(side, name, at, a, b, slide=1, z=0, w=.95, h=2.05):
    return dict(side=side, at=at, w=w, h=h, name=name, joins=(a, b), slide=slide, z=z)


def gap(side, at, z=0, w=.95, h=2.05):
    return dict(side=side, at=at, w=w, h=h, z=z, kind="gap")


def glass(side, floor):
    return [dict(side="+x" if side > 0 else "-x", at=y, w=WW, h=WH, z=z-WH/2-floor, kind="window")
            for sd, y, z in WINDOWS if sd == side and abs(z-floor-1.05) < .1]


def window_frames(ship, z):
    """Trim round the windows on the starboard side of a cabin."""
    for sd, y, wz in WINDOWS:
        if abs(wz-z-1.05) < .1 and fine():
            hang(ship, P.ring(P.rounded(WW+.16, WH+.16, .06), P.rounded(WW, WH, .02), -.02, .03, H.YELLOW)
                 .join(H.bolts([(a*(WW/2+.045), b*(WH/2-.05), .03) for a in (-1, 1) for b in (-1, 0, 1)], .010, .006)), "-x", WALL_X, y, wz)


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
        if fine():                                               # one rail between the flights, one along each wall
            m = (a+b)/2
            ship.inside.join(P.tube([(m, y1-land, z+.95), (m, y0+land, z+2.95), (m, y0+land-.12, z+2.95), (m, y1-land, z+4.9)], .022, H.YELLOW, 10, .05))
            for t in (.02, .5, .98):
                y = y1-land-run*t
                ship.inside.join(P.rod((m, y, z+2*t-.1), (m, y, z+2*t+.95), .016, H.YELLOW, 8)).join(P.box(.16, .06, .04, H.YELLOW, 0, (m-.05, y, z+2*t-.10)))
            for x, s, za, zb in ((x0, 1, z+.95, z+2.95), (x1, -1, z+4.95, z+2.95)):
                p = [(x+s*.07, y1-land-run*t, za+(zb-za)*t) for t in (.04, .96)]
                ship.inside.join(P.rod(*p, .020, H.YELLOW, 10))
                for t in (.12, .88):
                    q = (x+s*.07, y1-land-run*t, za+(zb-za)*t)
                    ship.inside.join(P.tube([(x, q[1], q[2]-.07), (q[0], q[1], q[2]-.07), q], .010, STEEL, 6, .02)).join(P.box(.008, .07, .09, STEEL, 0, (x+s*.004, q[1], q[2]-.07)))
        bulb(ship, f"light_stair_{k+1}", (SX, y0+.35, z+3.7), 1.1, 6)
        bulb(ship, f"light_landing_{k+1}", (SX+.5, y1-.35, z+3.9), .7, 5)
        ship.inside.join(P.box(.42, .46, .10, "harrow_grey", 0, (SX, y0+.23, z+3.75))).join(P.box(.42, .46, .10, "harrow_grey", 0, (SX+.5, y1-.23, z+3.95)))
        number(ship, k+1, "-x", x1, LY, z+1.55)
    landing(ship, x0, x1, y1-land, y1, DECKS[-1])
    number(ship, len(DECKS), "-x", x1, LY, DECKS[-1]+1.55)
    rails(ship, "-x", x1, y0, y1, DECKS[0]+.3, [(0, .05, H.PIPERED)])
    if fine():                                                   # riser pipes in the aft corner, clamped to the wall at every deck
        for i, (r, m) in enumerate(((.07, H.PIPERED), (.05, STEEL), (.05, H.PIPEBLUE))):
            ship.inside.join(H.pipe([(x0+.14+.19*i, y0+r+.05, z0), (x0+.14+.19*i, y0+r+.05, top)], r, m, 3.9, to=(0, -r-.05, 0)))


def number(ship, n, wall, p, u, z):
    """Deck number on the stair wall, a yard high, in shapes."""
    if fine():
        hang(ship, P.box(.62, .72, .012, H.YELLOW, .003, (0, 0, .006)).join(H.words(str(n), .50, H.INK).at(0, 0, .016))
             .join(H.bolts([(a*.27, b*.32, .012) for a in (-1, 1) for b in (-1, 1)], .010, .005)), wall, p, u, z)


def flight(ship, *a, **k):
    """Stairs with plate treads: grating is too dark in a tall shaft."""
    m = Mesh()
    m.pivot = (0, 0, 0)
    H.stairs(ship, *a, part=m, **k)
    m.f = [(i, "deck" if t == "grate" else t, s, u) for i, t, s, u in m.f]
    ship.inside.join(m)


def landing(ship, x0, x1, y0, y1, z):
    aft = y0 <= STAIR["y0"]+1
    ship.inside.join(P.box(x1-x0, y1-y0, .05, "deck", 0, ((x0+x1)/2, (y0+y1)/2, z-.025)))
    ship.inside.join(P.box(x1-x0, .05, .14, H.YELLOW, 0, ((x0+x1)/2, y1-.025 if aft else y0+.025, z-.12)))
    ship.inside.join(P.box(.05, y1-y0, .10, H.YELLOW, 0, (x0+.025, (y0+y1)/2, z-.10))).join(P.box(.05, y1-y0, .10, H.YELLOW, 0, (x1-.025, (y0+y1)/2, z-.10)))
    ship.solid(((x0+x1)/2, (y0+y1)/2, z-.05), (x1-x0, y1-y0, .1), kind="floor")


def hold(ship):
    x, y0, y1, z, top = 7.0, 77.5, 90.8, HOLD_Z, DECKS[0]-.12
    r = RAMP
    hole = (-r["half"], r["y"], r["half"], r["y"]+r["long"])
    st = (3.0, 78.6, 4.3, 83.6)                                  # stair up to the suit room
    H.box_room(ship, "hold", "Small hold", (-x, y0, z), (x, y1, top), 0, walls=H.WALL, floor="deck",
               floor_holes=[hole], ceil_holes=[st])
    flight(ship, (3.65, 78.7, z), 4.0, 4.9, 1.1, (0, 1))
    c = [(st[0], st[1]), (st[2], st[1]), (st[2], st[3]), (st[0], st[3])]
    for a, b in zip(c, c[1:]+c[:1]):                             # edge of the stair's hole, from this ceiling to the deck above
        ship.inside.add([(*a, top), (*b, top), (*b, DECKS[0]), (*a, DECKS[0])], [(3, 2, 1, 0)], H.YELLOW)
    frames(ship, -x, x, (78.2, 84.2, 90.2), z, top, .28)
    for i, (cx, cy) in enumerate([(a, b) for a in (-6.2, -4.85) for b in np.arange(80.6, 90, 1.45)]+[(6.2, b) for b in np.arange(80.6, 90, 1.45)]):
        ship.crate_slot((cx, cy, z))
        if i % 4 != 3:
            put(ship, H.crate(("#5D6146", "#9A5A2C", "#B4AE9D")[i % 3]), cx, cy, z, (1.2, 1.2, 1.15))
    ins = ship.inside
    for s in (-1, 1):                                            # warning strips round the ramp
        ins.join(P.box(.14, r["long"]+.28, .012, H.YELLOW, 0, (s*(r["half"]+.12), r["y"]+r["long"]/2, z+.006)))
        ins.join(H.stripes(r["long"]+.2, .11, .34, H.INK, 0).turned("z", 90).at(s*(r["half"]+.12), r["y"]+r["long"]/2, z+.016))
        ins.join(P.box(2*r["half"]+.10, .14, .012, H.YELLOW, 0, (0, r["y"]+r["long"]/2+s*(r["long"]/2+.12), z+.006)))
        ins.join(H.stripes(2*r["half"]+.08, .11, .34, H.INK, 0).at(0, r["y"]+r["long"]/2+s*(r["long"]/2+.12), z+.016))
    b = P.box(.05, y1-y0, .16, H.YELLOW, 0, (0, 84.15, top-.21))                      # hoist rail over the ramp
    for q in (-.30, -.115):
        b.join(P.box(.14, y1-y0, .024, H.YELLOW, 0, (0, 84.15, top+q)))
    for y in (y0+.01, y1-.01):
        b.join(P.box(.30, .02, .32, H.CAST, 0, (0, y, top-.20)))
    for y in (78.9, 81.4, 86.7, 89.4):
        b.join(P.box(.26, .16, .104, H.CAST, .006, (0, y, top-.052)))
    ins.join(b)
    if fine():
        ins.join(H.hoist(.7).at(0, 86, top-.312))
        hang(ship, H.switches(5, 3, .08), "+y", y0, -1.9, z+1.35)
        hang(ship, H.intercom(), "+y", y0, -1.45, z+1.4)
        hang(ship, H.gauges(3, .11), "+y", y0, -1.9, z+2.0)
        H.dress_end(ship, y0, 1, -6.9, -2.6, z, z+2.6, 31, 1.7)
        stand(ship, H.extinguisher(), "+y", y0, -.6, z+.45)
        hang(ship, H.hose_coil(.3), "+y", y0, 1.6, z+1.5)
        stand(ship, H.locker(.9, .5, 2.0), "+y", y0, 5.2, z, (.9, .5, 2.0))
        stand(ship, H.locker(.9, .5, 2.0, H.YELLOW), "+y", y0, 6.15, z, (.9, .5, 2.0))
        H.dress_end(ship, y1, -1, -3.6, 5.2, z, z+2.6, 33, 2.1)
    skirt(ship, "+x", -x, y0+.1, y1-.1, z, rub=1.35)
    skirt(ship, "-x", x, y0+.6, y1-.1, z, rub=1.35)
    rails(ship, "+x", -x, y0, y1, z+2.75, [(0, .07, H.PIPEBLUE), (.20, .05, STEEL), (.36, .06, H.PIPERED)], (78.2, 84.2, 90.2))
    rails(ship, "-x", x, y0, y1, z+2.75, [(0, .09, H.LAG), (.24, .05, H.YELLOW)], (78.2, 84.2, 90.2))
    ship.term("term_ramp", (-1.9, y0+.05, z+1.35), "door_boarding", (0, 1, 0))
    for i, (a, b) in enumerate(((-3.2, 81), (-3.2, 87.5), (5, 86))):
        bulb(ship, f"light_hold_{i+1}", (a, b, top), 1.6, 9)
    return st


def deck_one(ship, st):
    z, c, top = DECKS[0], CORRIDOR, DECKS[0]+HEAD
    # suit room over the hold
    x0, x1, y1 = -4.6, 5.2, 88
    H.box_room(ship, "suit_room", "Suit room", (x0, FORE, z), (x1, y1, top), 1,
               [door("-y", "door_suit", 0, "corridor_1", "suit_room", w=1.2)], floor_holes=[st], walls=H.GREYWALL, floor="deck")
    for i in range(9):
        stand(ship, H.locker(.72, .5, 1.95, (H.OLIVE, H.OLIVE, H.YELLOW)[i % 3]), "+x", x0, 78+.75*i, z)
    ship.solid((x0+.25, 81, z+.98), (.5, 6.75, 1.95), kind="furniture")
    put(ship, H.bench(3), -2.4, 81, z, (3, .42, .5), 90)
    rail = [(st[0]-.06, st[3]-.1), (st[0]-.06, st[1]), (st[2]+.06, st[1]), (st[2]+.06, st[3]-.1)]
    ship.inside.join(P.rail([(a, b, z+1) for a, b in rail], .022, H.YELLOW, True, z))
    ship.inside.join(P.tube([(a, b, z+.5) for a, b in rail], .016, H.YELLOW, 10, .04))
    for a, b in rail[1:3]:
        ship.inside.join(P.cyl(.034, .06, H.YELLOW, 8).at(a, b, z+.965))
    for s in (st[0]-.06, st[2]+.06):
        ship.solid((s, (st[1]+st[3])/2, z+.5), (.04, st[3]-st[1], 1.0), kind="rail")
    ship.solid(((st[0]+st[2])/2, st[1]-.02, z+.5), (st[2]-st[0], .04, 1.0), kind="rail")
    for x in (-3, 0, 3):                                         # helmets on the cupboards along the end wall
        stand(ship, H.locker(1.3, .45, 1.15, H.PLATE), "-y", y1, x, z, (1.3, .45, 1.15))
        for k in (-1, 1):
            put(ship, H.helmet(H.CREAM if k > 0 else H.YELLOW).turned("z", 9*k+5*x), x+.32*k, y1-.23, z+1.15)
    for y, m in ((85.0, H.YELLOW), (86.0, H.CREAM)):
        stand(ship, H.suit(m), "-x", x1, y, z, (.65, .45, 1.8))
    ship.term("term_suits", (-4.0, 82, z+1.2), "suits", (1, 0, 0))
    frames(ship, x0, x1, (76.4, 84.6, 87.2), z, top)
    skirt(ship, "+y", FORE, x0+.1, x1-.1, z, [(-.72, .72)])
    skirt(ship, "-x", x1, 76.5, 84.5, z)
    skirt(ship, "+x", x0, FORE+.1, 77.55, z)
    skirt(ship, "+x", x0, 84.7, 87.5, z)
    H.pipes(ship, x1, z+.35, FORE, y1, -1, [(1.32, .06, H.PIPERED), (1.52, .09, H.LAG), (1.77, .05, STEEL)], through=(76.4, 84.6, 87.2), frame=.1)
    if fine():
        hang(ship, H.gauges(4, .10), "+y", FORE, 1.9, z+1.75)
        hang(ship, H.switches(6, 4, .08, 14), "+y", FORE, 1.9, z+1.3)
        hang(ship, H.intercom(), "+y", FORE, 1.25, z+1.45)
        hang(ship, H.helmets(3), "+x", x0, 86.0, z+1.45)
        hang(ship, H.radiator(1.2, .5), "+x", x0, 86.0, z+.45)
        hang(ship, H.medicine(), "+y", FORE, -1.2, z+1.5)
        for k in range(2):                                       # bottles in a rack for the suits
            for j in range(3):
                put(ship, H.bottle(.11, .82, (H.PIPEBLUE, H.LAG)[k]), -4.2+.27*j+.9*k, FORE+.17, z+.03)
        for q in (.30, .72):
            ship.inside.join(P.box(1.75, .03, .05, H.YELLOW, 0, (-3.48, FORE+.30, z+q))).join(P.box(1.75, .30, .02, H.CAST, 0, (-3.48, FORE+.15, z+.02)) if q < .5 else Mesh())
            for x in (-4.36, -3.48, -2.60):
                ship.inside.join(P.box(.04, .32, .05, H.YELLOW, 0, (x, FORE+.16, z+q)))
        ship.solid((-3.48, FORE+.16, z+.45), (1.8, .32, .9), kind="furniture")
        stand(ship, H.extinguisher(), "+y", FORE, 4.0, z+.45)
    for i, y in enumerate((78.5, 86)):
        bulb(ship, f"light_suit_{i+1}", (.6, y, top), 1.4, 8)


def workshop(ship):
    ins, z, x0, x1, y1 = ship.inside, DECKS[1], -1.6, 6, 84
    H.box_room(ship, "workshop", "Workshop", (x0, FORE, z), (x1, y1, z+HEAD), 2, [door("-y", "door_workshop", SX, "stair", "workshop")], floor="deck")
    stand(ship, H.workbench(5.4, .75, .95), "-x", x1, 80, z, (5.45, .8, .95))
    skirt(ship, "+x", x0, FORE+.1, 78.4, z)
    skirt(ship, "+y", FORE, x0+.1, x1-.1, z, [(SX-.57, SX+.57)])
    ship.term("term_workbench", (5.2, 81.5, z+.9), "workbench", (-1, 0, 0))
    frames(ship, x0, x1, (76.4, 79.3, 82.6), z, z+HEAD)
    for k in range(2):
        stand(ship, H.locker(1.2, .6, 1.9, (H.GREYWALL, H.OLIVE)[k]), "+x", x0, 80+1.24*k, z, (1.2, .6, 1.9))
    if fine():
        hang(ship, H.tool_wall(2.9, .95), "-x", x1, 78.0, z+1.68)
        hang(ship, H.wall_cupboard(1.6, .55, .30, H.OLIVE), "-x", x1, 81.0, z+1.75)
        for y, m, a in ((77.8, H.vice(), -90), (78.7, H.spanner(.28), 70), (78.95, H.hammer(), -35), (81.9, H.toolbox(), 80), (80.9, H.jar(.08, .2, H.PIPEBLUE), 0), (81.15, H.jar(.07, .16, RED), 0), (79.9, H.mug(H.CREAM), 200)):
            ins.join(m.turned("z", a).at(5.35 if y == 77.8 else 5.55, y, z+.95))
        for y, m in ((78.0, H.toolbox(H.YELLOW).turned("z", 90)), (81.6, H.jar(.10, .26, H.PIPEBLUE)), (81.9, H.jar(.09, .22, RED)), (82.2, H.jar(.10, .24, H.CREAM))):
            ins.join(m.at(5.6, y, z+.215))
        stand(ship, H.drill_press().at(0, -.27, 0), "-y", y1, 3.9, z, (.5, .6, 1.65))
        put(ship, H.grinder(), 5.1, 83.4, z, (.56, .45, 1.1))
        rack = Mesh()                                            # store shelves across the end wall
        for q in (.12, .72, 1.32, 1.92):
            rack.join(P.box(3.2, .5, .03, H.CAST, 0, (0, -.27, q))).join(P.box(3.2, .03, .07, H.YELLOW, 0, (0, -.52, q+.01)))
        for a in (-1.59, 0, 1.59):
            for b in (-.50, -.04):
                rack.join(P.box(.05, .05, 2.1, H.YELLOW, 0, (a, b, 1.05)))
        for k, (a, q, m) in enumerate(((-1.2, .12, H.toolbox(H.OLIVE)), (-.55, .12, H.jar(.12, .3, H.PIPERED)), (-.25, .12, H.jar(.12, .3, H.PIPEBLUE)), (.5, .12, H.drill_head(.16, .3, 2, 7).at(0, 0, .175)), (1.15, .12, H.toolbox(RED)),
                                       (-1.3, .72, H.bottle(.09, .4, H.PIPEBLUE)), (-1.05, .72, H.bottle(.09, .4, H.LAG)), (-.8, .72, H.bottle(.09, .4, H.PIPERED)), (.4, .72, H.jar(.09, .22, H.CREAM)), (.65, .72, H.jar(.09, .22, H.CREAM)), (1.2, .72, H.toolbox(H.YELLOW)),
                                       (-1.1, 1.32, H.hose_coil(.18, H.HOSE, 2).turned("x", 0).at(0, -.20, .02)), (.55, 1.32, pump(.09, .34)), (1.2, 1.32, H.jar(.11, .28, RED)))):
            rack.join(m.at(a, -.27, q+.016))
        stand(ship, rack, "-y", y1, .35, z)
        hang(ship, H.gauges(3, .1), "+y", FORE, 1.6, z+1.6)
        hang(ship, H.switches(5, 4, .08, 8), "+y", FORE, .8, z+1.5)
        stand(ship, H.extinguisher(), "+y", FORE, 0, z+.45)
    ship.solid((.35, y1-.27, z+1.05), (3.25, .55, 2.1), kind="furniture")
    H.pipes(ship, x0, z+.3, FORE, 79.3-.05, 1, [(.0, .05, H.LAG), (.17, .06, H.YELLOW), (1.5, .06, H.PIPERED), (1.67, .035, STEEL)], through=(76.4,), frame=.1, turn_in=(1,))
    bulb(ship, "light_workshop_1", (2, 78, z+HEAD), 1.4, 8)
    bulb(ship, "light_workshop_2", (2, 82, z+HEAD), 1.2, 7)


def sick_bay(ship):
    ins, z, x0, x1, y0, y1 = ship.inside, DECKS[1], -4.4, CORRIDOR, 68.4, 75.2
    H.box_room(ship, "sick_bay", "Sick bay", (x0, y0, z), (x1, y1, z+HEAD), 2,
               [door("+x", "door_sick", LY, "stair", "sick_bay", -1)], walls="lining", floor="deck", ceil="lining")
    for i, y in enumerate((70.3, 73.1)):                         # head against the port wall
        put(ship, H.sick_bed(seed=i).turned("z", 90), x0+1.04, y, z, (2.0, .9, .85))
        if fine():
            hang(ship, H.monitor(), "+x", x0, y+.62, z+1.62)
            put(ship, H.drip(), x0+.40, y-.72, z)
            rail = H.curtain(2.3, .55, 1.85, pal("#9DB3AC", .95), i+3)
            ins.join(rail.at(x0+.02, y+1.28 if i == 0 else y-1.18, z+2.2))
            for x in (x0+.6, x0+2.32):
                ins.join(P.rod((x, y+1.28 if i == 0 else y-1.18, z+2.2), (x, y+1.28 if i == 0 else y-1.18, z+HEAD), .010, STEEL, 8))
    ship.term("term_medical", (-2.3, 72.2, z+.9), "medical_bed", (1, 0, 0))
    skirt(ship, "+x", x0, y0, y1, z, rub=0)
    skirt(ship, "+y", y0, x0, x1, z, rub=0)
    stand(ship, H.locker(.9, .5, 1.9, H.WHITE), "+y", y0, -1.6, z, (.9, .5, 1.9))
    g = P.box(1.94, .50, .74, H.WHITE, .008, (0, -.25, .44)).join(H.cupboards(1.90, .70, 4, H.WHITE, (2,)).at(0, -.50, .10)).join(H.worktop(2.0, .56, (-.55, -.29, .36, .30)).at(0, 0, .845))
    if fine():
        g.join(H.basin().at(-.55, -.29, .845)).join(H.tap(.20, .12).at(-.55, -.075, .845))
        for k, (r, h, m) in enumerate(((.035, .12, H.PIPEBLUE), (.03, .15, RED), (.04, .10, H.CREAM), (.03, .13, H.OLIVE))):
            g.join(H.jar(r, h, m).at(.35+.11*k, -.13, .845))
        g.join(P.box(.34, .24, .012, STEEL, .003, (.05, -.32, .851)))
        for k in range(4):
            g.join(P.rod((-.06+.07*k, -.40, .862), (-.05+.07*k, -.25, .862), .005, STEEL, 6))
        hang(ship, H.wall_cupboard(1.9, .55, .26, H.WHITE), "+y", y0, .3, z+1.75)
        hang(ship, H.medicine(), "-x", x1, 72.6, z+1.5)
        hang(ship, H.intercom(), "-x", x1, 73.6, z+1.45)
        hang(ship, H.radiator(1.2, .5), "-x", x1, 71.4, z+.45)
        put(ship, H.stool(), -1.0, 71.2, z)
        hang(ship, H.coat(pal("#7FA39B", .9), seed=5), "-x", x1, 71.9, z+1.8)
        stand(ship, H.sofa(1.5, "leather"), "-y", y1, -.8, z, (1.6, .65, .9))
    stand(ship, g, "+y", y0, .3, z, (2.0, .56, .86))
    for y in (70.4, 73.0):
        ship.inside.join(P.strip_light(2.0).turned("z", 90).at(-1, y, z+HEAD))
    ship.lamp("light_sick", (-1, 71.6, z+HEAD-.2), "#FFF4E0", 3, 10)


def mess(ship):
    ins, z, x0, y1 = ship.inside, DECKS[2], .6, 83.4
    H.box_room(ship, "mess", "Mess", (x0, FORE, z), (WALL_X, y1, z+HEAD), 3,
               [door("-y", "door_mess", SX, "stair", "mess")]+glass(1, z), floor="deck")
    for x in (6, 9.6):
        put(ship, H.table(2.4, .95), x, 79.6, z, (2.4, .95, .78), 90)
        for s in (-1, 1):
            put(ship, H.bench(2.2, .36, .46, "leather"), x+s*.85, 79.6, z, (2.2, .36, .46), 90)
        if fine():
            for k in range(3):
                ins.join(H.mug((RED, H.CREAM, H.PIPEBLUE)[k]).turned("z", 70*k).at(x+.25*(-1)**k, 78.9+.6*k, z+.76))
                ins.join(H.dish(.12).at(x-.20*(-1)**k, 79.0+.6*k, z+.76))
            ins.join(H.jar(.035, .10, H.WHITE).at(x, 79.7, z+.76)).join(H.jar(.035, .10, RED).at(x+.09, 79.72, z+.76))
    if fine():
        stand(ship, H.galley(), "-y", y1, 3.4, z)
        stand(ship, H.fridge(), "-y", y1, 1.35, z)
        stand(ship, H.fridge(mat=H.OLIVE), "-y", y1, 5.45, z)
        hang(ship, H.pinned(1.5, .8, "harrow", [("h_cook", -.50, .12, 2), ("h_boots", -.16, .06, -3), ("h_sell", .20, .14, 1), ("h_safety", .53, .04, -2), ("h_meet", -.44, -.20, -1), ("h_rock", .22, -.21, 3)]), "+y", FORE, 8.4, z+1.55)
        hang(ship, H.gauges(2, .08), "+y", FORE, 1.35, z+1.7)
        hang(ship, H.intercom(), "+y", FORE, 4.0, z+1.45)
        hang(ship, H.radiator(1.4, .5), "+y", FORE, 8.4, z+.45)
        hang(ship, H.wall_cupboard(1.5, .55, .28), "-y", y1, 8.2, z+1.7)
        for k in range(2):
            hang(ship, H.coat((H.YELLOW, H.OLIVE)[k], seed=20+k), "+y", FORE, 10.4+.62*k, z+1.75)
        stand(ship, H.sofa(2.8), "-y", y1, 9.6, z)
        stand(ship, H.extinguisher(), "+y", FORE, 4.6, z+.45)
        window_frames(ship, z)
    ship.solid((3.4, y1-.5, z+.47), (3.1, .98, .95), kind="furniture")
    for x in (1.35, 5.45):
        ship.solid((x, y1-.32, z+.95), (.72, .66, 1.9), kind="furniture")
    ship.solid((9.6, y1-.33, z+.45), (2.95, .66, .9), kind="furniture")
    ship.term("term_galley", (3.4, 82.6, z+1), "galley", (0, -1, 0))
    skirt(ship, "+y", FORE, x0+.1, WALL_X-.1, z, [(SX-.57, SX+.57)])
    skirt(ship, "-x", WALL_X, 75.7, 82.6, z, rub=0)
    skirt(ship, "+x", x0, 75.7, 82.6, z)
    H.pipes(ship, x0, z+.3, FORE, y1, 1, [(1.55, .05, H.PIPEBLUE), (1.72, .07, H.LAG), (1.92, .035, STEEL)], through=(75.6, 78, 80.5, 82.7), frame=.1)
    frames(ship, x0, WALL_X, (75.6, 78, 80.5, 82.7), z, z+HEAD)
    for i, x in enumerate((3, 8)):
        bulb(ship, f"light_mess_{i+1}", (x, 79.4, z+HEAD), 1.6, 9)


def bunks(ship):
    ins, z, x0, y1 = ship.inside, DECKS[3], .6, 85
    H.box_room(ship, "bunks", "Bunks", (x0, FORE, z), (WALL_X, y1, z+HEAD), 4,
               [door("-y", "door_bunks", SX, "stair", "bunks")]+glass(1, z), floor="deck")
    for i, x in enumerate((1.5, 4.1, 6.7, 9.3)):
        m = Mesh()
        for k, q in enumerate((0, 1.15)):
            m.join(H.bunk(2.0, .85, (H.RUST, H.PIPEBLUE, H.OLIVE)[(i+k) % 3], 10+2*i+k, 0 if k else 2, blind=(0,)).at(0, 0, q))
            if fine():
                m.join(H.curtain(1.96, .5, (.72, .98)[k], (H.OLIVE, pal("#7A3B2A", .95))[i % 2], 2*i+k).turned("z", -90).at(.525, .98, (1.24, 2.44)[k]))
        for sx in (-.46, .46):
            for y in (-1.005, 1.005):
                m.join(P.box(.06, .06, 2.5, H.YELLOW, 0, (sx, y, 1.25)))
        for q in (1.24, 2.44):
            for y in (-.98, .98):
                m.join(P.box(.05, .03, .03, STEEL, 0, (.505, y, q)))
        m.join(H.bunk_ladder().turned("z", 90).at(.545, -.72, 0))
        put(ship, m, x, y1-1.05, z, (.92, 2.07, 1.8))
        stand(ship, H.locker(.6, .45, 1.9, (H.OLIVE, H.PIPEBLUE)[i % 2]), "-y", y1, x+1.55 if i < 3 else x+1.75, z, (.6, .45, 1.9))
    put(ship, H.table(1.8, .9), 8.6, 78.4, z, (1.8, .9, .78))
    for s in (-1, 1):
        put(ship, H.bench(1.8, .36, .46, "leather"), 8.6, 78.4+s*.85, z, (1.8, .36, .46))
    skirt(ship, "+y", FORE, x0+.1, WALL_X-.1, z, [(SX-.57, SX+.57)])
    skirt(ship, "-x", WALL_X, 75.7, 82.6, z, rub=0)
    if fine():
        ins.join(H.mug(RED).turned("z", 40).at(8.2, 78.5, z+.76)).join(H.mug(H.CREAM).turned("z", 160).at(9.1, 78.2, z+.76))
        hang(ship, H.radiator(1.4, .5), "+y", FORE, 6.4, z+.45)
        hang(ship, H.pinned(1.0, .7, "harrow", [("h_lorry", -.24, .10, -2), ("h_meet", .16, .07, 3), ("h_sell", -.08, -.20, 1)]), "+y", FORE, 6.4, z+1.55)
        for k in range(2):
            hang(ship, H.coat((H.OLIVE, H.YELLOW, H.PIPEBLUE)[k], seed=30+k), "+y", FORE, 8.0+.66*k, z+1.75)
        hang(ship, H.intercom(), "+y", FORE, 4.0, z+1.45)
        stand(ship, H.locker(.9, .45, 1.9, H.YELLOW), "+x", x0, 77.0, z)
        stand(ship, H.locker(.9, .45, 1.9), "+x", x0, 79.2, z)
        stand(ship, H.extinguisher(), "+y", FORE, 4.6, z+.45)
        window_frames(ship, z)
    for y in (77.0, 79.2):
        ship.solid((x0+.23, y, z+.95), (.46, .9, 1.9), kind="furniture")
    frames(ship, x0, WALL_X, (75.6, 78.1, 80.5, 82.7), z, z+HEAD)
    for i, x in enumerate((3.4, 8.6)):
        bulb(ship, f"light_bunks_{i+1}", (x, 80.4, z+HEAD), 1.3, 9)


def washroom(ship):
    ins, z, x0, x1, y0, y1 = ship.inside, DECKS[3], -3.4, CORRIDOR, 69.5, 75.2
    H.box_room(ship, "washroom", "Washroom", (x0, y0, z), (x1, y1, z+HEAD), 4,
               [door("+x", "door_wash", LY, "stair", "washroom", -1)], walls="lining", floor="deck", ceil="lining")
    for k in range(3):                                           # showers along the port wall, a screen between each two
        y = y0+.62+1.25*k
        a = P.rounded(1.18, 1.18, .05)
        ins.join(P.ring(a, P.rounded(1.08, 1.08, .04), 0, .09, H.WHITE).join(P.box(1.1, 1.1, .035, H.WHITE, 0, (0, 0, .0175))).join(P.cyl(.05, .006, STEEL, 14).at(.3, 0, .035)).at(x0+.60, y, z))
        ins.join(P.box(1.2, .012, 1.9, "glassclear", 0, (x0+.60, y+.625, z+1.05)))
        for x in (x0+.02, x0+1.2):
            ins.join(P.box(.04, .04, 2.06, STEEL, 0, (x, y+.625, z+1.03)))
        for q in (.08, 2.04):
            ins.join(P.box(1.2, .04, .04, STEEL, 0, (x0+.60, y+.625, z+q)))
        ship.solid((x0+.60, y+.625, z+1.05), (1.2, .05, 2.1))
        if fine():
            hang(ship, H.shower(1.0), "+x", x0, y, z+1.05)
            ins.join(H.curtain(1.22, .35, 1.85, pal("#B9B4A0", .95), 50+k).turned("z", 90).at(x0+1.2, y-.613, z+2.04))
    skirt(ship, "-x", x1, y0, 74.0, z, rub=0)
    b = P.box(2.64, .50, .74, H.WHITE, .010, (0, -.25, .44)).join(H.cupboards(2.6, .70, 5, H.WHITE).at(0, -.50, .10))
    b.join(P.box(2.7, .56, .035, H.STEEL, .006, (0, -.28, .8275)))
    if fine():
        for k in range(3):
            x = .85*(k-1)
            b.join(P.lathe([(.155, 0), (.175, .012), (.165, .018), (.150, .006), (.10, -.004), (.02, -.006), (0, -.006)][:4]+[(.13, .003), (0, .0025)], H.WHITE, 18).at(x, -.30, .845)).join(P.cyl(.018, .004, STEEL, 10).at(x, -.30, .847))
            b.join(H.tap(.20, .13).at(x, -.09, .845)).join(H.jar(.03, .10, (H.PIPEBLUE, RED, H.OLIVE)[k]).at(x+.26, -.10, .845))
        hang(ship, P.box(2.6, .75, .012, H.CAST, .004, (0, 0, .006)).join(P.box(2.55, .70, .004, "mirror" if "mirror" in H.mats.TILE else pal("#AEB6B8", .06, 1), 0, (0, 0, .015)))
             .join(H.bolts([(a*1.285, q*.36, .012) for a in (-1, 0, 1) for q in (-1, 1)], .008, .006)), "+y", y0, -.15, z+1.55)
    stand(ship, b, "+y", y0, -.15, z, (2.7, .56, .86))
    for k in range(2):                                           # two closets on the starboard wall
        y = 71.45+1.15*k
        stand(ship, H.toilet(), "-x", x1, y, z, (.42, .64, .84))
        if fine():
            hang(ship, P.rod((-.07, 0, .05), (.07, 0, .05), .05, H.WHITE, 14).join(P.box(.17, .02, .055, STEEL, 0, (0, 0, .0275))), "-x", x1, y+.42, z+.75)
    for k in range(3):
        y = 70.87+1.15*k
        ins.join(P.box(1.25, .04, 1.85, "harrow_grey", .006, (x1-.625, y, z+1.10)))
        for x in (x1-.12, x1-1.13):
            ins.join(P.box(.05, .05, .18, STEEL, 0, (x, y, z+.09)))
        ship.solid((x1-.625, y, z+1.05), (1.25, .05, 2.1))
    for y in (70.87, 72.02):
        ins.join(P.box(.035, .10, 1.85, "harrow_grey", 0, (x1-1.24, y+.06, z+1.10))).join(P.box(.035, .42, 1.80, H.OLIVE, .004, (x1-1.24, y+.34, z+1.10)))
        for q in (.45, 1.75):
            ins.join(P.box(.045, .07, .10, STEEL, 0, (x1-1.24, y+.115, z+q)))
    if fine():
        hang(ship, H.towel(.6, .55, pal("#B0652F", .95)), "-y", y1, -2.4, z+1.3)
        hang(ship, H.towel(.6, .55, H.CREAM), "-y", y1, -1.6, z+1.3)
        hang(ship, H.radiator(1.0, .5), "-y", y1, -.2, z+.45)
        hang(ship, H.wall_cupboard(.8, .55, .26, H.WHITE), "-y", y1, -.2, z+1.6)
    for y in (71.6, 73.6):
        ins.join(P.strip_light(1.6).at(-.9, y, z+HEAD))
    ship.lamp("light_wash", (-.6, 72.5, z+HEAD-.2), "#FFF4E0", 2.6, 9)


def captain(ship):
    ins, z, x0, y1 = ship.inside, DECKS[4], 1.0, 83
    H.box_room(ship, "captain", "Captain's cabin", (x0, FORE, z), (WALL_X, y1, z+HEAD), 5,
               [door("-y", "door_captain", SX, "stair", "captain")]+glass(1, z), floor="deck", walls=H.OLIVE)
    put(ship, H.bunk(2.0, 1.2, pal("#7A2F22", .95), 3, 2), x0+.62, y1-1.06, z, (1.2, 2, .6))
    d = P.box(2.2, 1.1, .045, WOOD, .012, (0, 0, .74)).join(P.box(2.12, 1.02, .03, H.YELLOW, 0, (0, 0, .705)))
    for s in (-1, 1):                                            # a desk with two chests of drawers
        d.join(P.box(.52, .96, .64, WOOD, .008, (s*.78, 0, .37))).join(P.box(.46, .88, .05, SOOT, 0, (s*.78, 0, .025)))
        for k in range(3) if fine() else ():
            d.join(H.drawer(.48, .185, WOOD).at(s*.78, -.48, .16+.20*k))
    put(ship, d, 8.8, 79.5, z, (2.2, 1.1, .78), 90)
    put(ship, H.seat(), 10.2, 79.5, z, (.6, .6, .6), 90)
    stand(ship, H.locker(1.2, .5, 2.0, WOOD), "-y", y1, 4.2, z, (1.2, .5, 2))
    c = P.box(2.4, .38, 1.02, WOOD, .008, (0, -.19, .57)).join(P.box(2.3, .33, .08, SOOT, 0, (0, -.19, .04))).join(P.box(2.46, .42, .035, WOOD, .008, (0, -.20, 1.095))).join(H.cupboards(2.34, .94, 4, WOOD).at(0, -.38, .10))
    if fine():
        for k in range(2):                                       # a rack of books with a bar to keep them in, on the wall above
            hang(ship, H.tray(1.15, .24, WOOD, .06).join(H.books(9, 6+k).at(-.50, -.18, 0)).join(H.books(7, 16+k).at(.10, -.18, 0)), "-y", y1, 6.42+1.2*k, z+1.65)
        c.join(H.mug(H.CREAM).at(-.9, -.2, 1.113)).join(H.bottle(.045, .20, pal("#2E4A3A", .2), H.CREAM, False).at(-.6, -.2, 1.113)).join(H.kettle(STEEL).turned("z", 30).at(.8, -.2, 1.113))
        ins.join(H.mug(RED).turned("z", 120).at(8.55, 80.25, z+.763)).join(lamp().turned("z", -30).at(8.6, 78.7, z+.763))
        ins.join(P.box(.42, .60, .012, pal("#2D3A2E", .9), .004, (8.95, 79.5, z+.769)))
        hang(ship, H.pinned(1.2, .8, "harrow", [("h_oreboat", -.30, .10, 1), ("h_lorry", .06, .12, -2), ("h_breaker", .34, -.08, 2)], WOOD), "+y", FORE, 8.6, z+1.55)
        hang(ship, H.radiator(1.3, .5), "+y", FORE, 8.6, z+.45)
        hang(ship, H.gauges(3, .09), "+x", x0, 80.0, z+1.6)
        hang(ship, H.intercom(), "+y", FORE, 4.0, z+1.45)
        hang(ship, H.coat(pal("#39424C", .9), seed=41), "+y", FORE, 6.0, z+1.8)
        stand(ship, H.sofa(2.2), "+x", x0, 78.0, z, (2.3, .66, .9))
        window_frames(ship, z)
    stand(ship, c, "-y", y1, 7, z, (2.4, .4, 1.1))
    ins.join(P.box(3.4, 2.4, .010, pal("#6B2A1E", .95), 0, (8, 79.3, z+.007))).join(P.box(3.1, 2.1, .003, pal("#A5823A", .95), 0, (8, 79.3, z+.0145))).join(P.box(3.0, 2.0, .003, pal("#6B2A1E", .95), 0, (8, 79.3, z+.0185)))
    ship.term("term_log", (8.4, 79.5, z+.85), "log", (-1, 0, 0))
    skirt(ship, "+y", FORE, x0+.1, WALL_X-.1, z, [(SX-.57, SX+.57)])
    skirt(ship, "-x", WALL_X, 75.7, 82.5, z, rub=0)
    frames(ship, x0, WALL_X, (75.6, 78, 80.5, 82.6), z, z+HEAD)
    bulb(ship, "light_captain_1", (4.5, 79.3, z+HEAD), 1.2, 7)
    bulb(ship, "light_captain_2", (9.6, 79.3, z+HEAD), 1.2, 7)


def pump(r, ln, mat=H.PIPEBLUE):
    """H.pump() with its snail casing facing outwards."""
    m = H.pump(r, ln, mat)
    v, c = np.asarray(m.v), np.array([.36*ln, 0, 1.45*r])
    for k, (i, mt, s, u) in enumerate(m.f):
        if mt != H.CAST or not s or len(i) != 4:
            continue
        p = v[list(i)]
        d, far = p.mean(0)-c, np.hypot(*(p-c)[:, 1:].T)
        a = math.atan2(d[2], d[1])
        w = r*(.20+.20*(a % math.tau)/math.tau)                   # the casing is a tube of this radius round `mid`
        mid = c+(.62*r+w)*np.array([0, math.cos(a), math.sin(a)])
        q = p.mean(0)-mid
        if np.ptp(far) > .001*r and abs(np.linalg.norm(q)/w-.95) < .12 and np.dot(np.cross(p[1]-p[0], p[2]-p[0]), q) < 0:
            m.f[k] = (i[::-1], mt, s, u)
    return m


def lamp():
    """Desk lamp on a jointed arm."""
    m = P.lathe([(.075, 0), (.08, .012), (.05, .026), (0, .028)], H.OLIVE, 14).join(P.rod((0, 0, .02), (-.10, 0, .24), .007, STEEL, 8)).join(P.rod((-.10, 0, .24), (.08, 0, .40), .007, STEEL, 8)).join(P.rod((-.10, -.014, .24), (-.10, .014, .24), .014, BLACK, 8))
    s = P.lathe([(.018, .07), (.03, .06), (.075, 0), (.071, 0), (.026, .055), (0, .058)], H.OLIVE, 14).join(P.lathe([(0, .012), (.022, .025), (.016, .055)], "lightwarm", 8).flipped()).flipped()
    return m.join(s, T(.11, 0, .345) @ rot("y", -25))


def instruments(ship):
    ins, z, x0, x1, y1 = ship.inside, DECKS[5], .4, 5.6, 83.4
    H.box_room(ship, "instruments", "Instrument room", (x0, FORE, z), (x1, y1, z+HEAD), 6, [door("-y", "door_instruments", SX, "stair", "instruments")], floor="deck")
    for k in range(5):
        for wall, p, i in (("-x", x1, k), ("+x", x0, k+5)):
            stand(ship, H.rack(i), wall, p, 77.4+1.1*k, z, (1.0, .7, 2.1))
    ship.term("term_signals", (4.8, 79.2, z+1.2), "signals", (-1, 0, 0))
    frames(ship, x0, x1, (76.3, 83.2), z, z+HEAD)
    skirt(ship, "+y", FORE, x0+.1, x1-.1, z, [(SX-.57, SX+.57)])
    if fine():
        for s, p in ((1, x0), (-1, x1)):                         # cable trays over the racks, a drop into each
            x = p+s*.36
            ins.join(P.box(.34, y1-FORE, .015, "grate", 0, (x, (FORE+y1)/2, z+2.36)))
            for a in (-.17, .17):
                ins.join(P.box(.012, y1-FORE, .06, H.CAST, 0, (x+a, (FORE+y1)/2, z+2.385)))
            for y in (76.0, 78.5, 81.0, 83.0):
                for a in (-.18, .18):
                    ins.join(P.rod((x+a, y, z+2.35), (x+a, y, z+HEAD), .006, STEEL, 6))
            for j, m in enumerate((H.HOSE, H.PIPERED, H.PIPEBLUE)):
                ins.join(H.cable([(x-.10+.10*j+.01*math.sin(j+q), q, z+2.392) for q in np.linspace(FORE, y1, 5)], .022, m, 7, 2))
            for k in range(5):
                y = 77.4+1.1*k
                ins.join(H.cable([(x+.08, y-.2, z+2.38), (x+.10, y-.12, z+2.36), (x+.10, y-.08, z+2.24), (x+.06, y-.05, z+2.11)], .016, H.HOSE, 6, 2))
        d = P.box(2.0, .55, .04, H.CAST, .008, (0, -.275, .76))  # a bench to mend sets on
        for a in (-.94, .94):
            d.join(P.box(.05, .50, .74, H.YELLOW, 0, (a, -.27, .37)))
        d.join(P.box(1.9, .04, .30, H.YELLOW, 0, (0, -.03, .55))).join(H.driver(.24).turned("z", 60).at(.3, -.3, .78)).join(H.pliers().turned("z", 15).at(.6, -.3, .78)).join(H.mug(H.PIPEBLUE).at(-.8, -.2, .78))
        d.join(P.box(.46, .34, .16, H.OLIVE, .010, (-.25, -.28, .86))).join(H.on_front(H.gauges(1, .05), -.36, -.45, .86)).join(H.on_front(H.switches(3, 1, .05, 2), -.15, -.45, .86))
        stand(ship, d, "-y", y1, 3.0, z)
        put(ship, H.stool(), 3.0, 82.3, z)
        hang(ship, H.wall_cupboard(1.6, .55, .28, H.GREYWALL), "-y", y1, 3.0, z+1.7)
        hang(ship, H.intercom(), "+y", FORE, 4.0, z+1.45)
        stand(ship, H.extinguisher(), "+y", FORE, 1.4, z+.45)
    ship.solid((3.0, y1-.28, z+.4), (2.0, .55, .8), kind="furniture")
    bulb(ship, "light_instruments_1", (3, 77.6, z+HEAD), 1.2, 7)
    bulb(ship, "light_instruments_2", (3, 81.6, z+HEAD), 1.2, 7)


def bridge(ship):
    ins = ship.inside
    z, x, y0, y1 = DECKS[-1], BRIDGE["x"], BRIDGE["y0"], BRIDGE["y1"]
    top, sill, head = z+HEAD, BRIDGE["sill"], BRIDGE["top"]
    side = [dict(side=s, at=87.7, w=7.0, h=head-sill-.45, z=sill+.45, kind="window") for s in ("+x", "-x")]
    H.box_room(ship, "bridge", "Bridge", (-x, y0, z), (x, y1, top), 7,
               [door("-y", "door_bridge", SX, "stair", "bridge"),
                dict(side="+y", at=0, w=2*x-.2, h=head-sill, z=sill, kind="window")]+side, walls=H.GREYWALL, floor="deck")
    # pilot sits right at the glass on a low step
    ins.join(P.box(3.4, 2.6, .2, "deck", .02, (0, 90.0, z+.1)))
    ins.join(P.box(3.4, .06, .21, H.YELLOW, 0, (0, 88.7, z+.105)))
    ship.solid((0, 90, z+.1), (3.4, 2.6, .2), kind="floor")
    py = 90.0
    put(ship, H.seat(), 0, py, z+.2)
    ship.solid((0, py, z+.45), (.6, .6, .5), kind="furniture")
    ship.seat("seat_pilot", (0, py, z+.72), (0, py+.12, z+1.55), "pilot")
    for s in (-1, 1):                                            # consoles either side, so the view ahead stays open
        c = P.box(.5, 1.5, .55, H.GREYWALL, .02, (0, 0, .345)).join(P.box(.42, 1.42, .07, SOOT, 0, (0, 0, .035))).join(P.box(.54, 1.54, .04, H.CAST, .010, (0, 0, .64)))
        if fine():
            c.join(H.on_side(H.louvre(.5, .28), s).at(s*.25, -.40, .36)).join(H.on_side(P.box(.62, .40, .010, H.PLATE, .002, (0, 0, .005)).join(H.screws(.56, .34, .010)), s).at(s*.25, .32, .36))
            c.join(H.front(H.switches(4, 3, .08, 40+s)).at(0, -.75, .40))
        put(ship, c, s*.85, py+.35, z+.2, (.5, 1.5, .66))
        ins.join(H.switches(4, 6, .09, 7+s).at(s*.85, py-.05, z+.86))
    for k in range(3):
        a = .72+.1*k
        ins.join(P.rod((a, py+.45, z+.85), (a, py+.52, z+1.05), .009, STEEL, 8)).join(P.cyl(.026, .06, (RED, H.YELLOW, BLACK)[k], 12, bevel=.005).turned("x", -20).at(a, py+.515, z+1.04))
    ins.join(P.box(.36, .10, .012, DARK, .003, (.82, py+.46, z+.866)))
    if fine():
        ins.join(H.stick(.42, 4).at(-.72, py+.4, z+.85))
        for s in (-1, 1):
            ins.join(H.pedal().at(s*.18, py+.95, z+.2))
    H.screen(ship, "screen_course", (-1.02, 91.05, z+1.0), .44, .33, 25, 22)
    H.screen(ship, "screen_systems", (1.02, 91.05, z+1.0), .44, .33, 25, -22)
    H.screen(ship, "screen_load", (0, 91.15, z+.5), .44, .33, 50)
    for s in (-1, 1):                                            # arms that carry the screens
        ins.join(P.rod((s*1.02, 91.12, z+.86), (s*1.02, 91.12, z+1.0), .03, STEEL, 10)).join(P.cyl(.055, .012, H.CAST, 12).at(s*1.02, 91.12, z+.86))
    ins.join(P.rod((0, 91.3, z+.2), (0, 91.3, z+.44), .03, STEEL, 10)).join(P.cyl(.07, .012, H.CAST, 12).at(0, 91.3, z+.2))
    ship.term("term_flight", (.72, py+.3, z+.9), "flight", (0, -1, 0))
    # two desks behind and to the sides
    for s, role, name in ((-1, "navigator", "navigator"), (1, "scanner", "scanner")):
        X = s*3.9
        desk(ship, X, 90.2, z, 2.4)
        put(ship, H.seat(), X, 89.1, z, (.6, .6, .6))
        ship.seat("seat_"+name, (X, 89.1, z+.52), (X, 89.2, z+1.28), role)
        ship.term("term_"+name, (X, 89.95, z+.9), role, (0, -1, 0))
        H.screen(ship, "screen_flight" if s < 0 else "screen_radar", (X, 90.42, z+1.13), .52, .39, 15)
        ins.join(P.box(.10, .06, .20, H.CAST, .004, (X, 90.46, z+.88))).join(P.box(.26, .20, .015, H.CAST, .003, (X, 90.44, z+.7875)))
        ins.join(H.switches(5, 4, .08, 20+s).at(X-.75, 90.05, z+.78))
        ins.join(H.gauges(3, .07).join(P.box(.50, .12, .06, H.CAST, 0, (0, 0, -.02))).turned("x", 60).at(X+.8, 90.38, z+.90)).join(P.box(.50, .10, .13, H.CAST, .004, (X+.8, 90.45, z+.845)))
        if fine():
            ins.join(H.mug((RED, H.CREAM)[s > 0]).turned("z", 50*s).at(X+.35, 89.98, z+.78))
    # engineer's board on the starboard side
    X = 5.55
    for k, y in enumerate((79, 80.2, 81.4)):
        stand(ship, H.rack(20+k), "-x", x, y, z, (1.0, .7, 2.1))
    put(ship, H.seat(), 4.3, 80.2, z, (.6, .6, .6), -90)
    ship.seat("seat_engineer", (4.3, 80.2, z+.52), (4.4, 80.2, z+1.28), "engineer", (1, 0, 0))
    ship.term("term_engineer", (5.1, 81.0, z+1.2), "power", (-1, 0, 0))
    # chart table with a raised lip, rolled charts on the shelf below it
    m = P.box(2.6, 1.5, .04, WOOD, .008, (0, 0, .74)).join(P.box(2.3, 1.2, .008, pal("#3D4A42", .9), 0, (0, 0, .764)))
    for s in (-1, 1):
        m.join(P.box(2.6, .035, .035, H.YELLOW, .004, (0, s*.7325, .775))).join(P.box(.035, 1.43, .035, H.YELLOW, .004, (s*1.2825, 0, .775)))
        for t in (-1, 1):
            m.join(P.box(.07, .07, .72, H.YELLOW, .006, (s*1.18, t*.63, .36))).join(P.box(.12, .12, .012, H.CAST, 0, (s*1.18, t*.63, .006)))
    m.join(P.box(2.4, 1.3, .03, H.CAST, .004, (0, 0, .34)))
    if fine():
        m.join(H.charts(4).at(-.6, 0, .355)).join(H.charts(4, 8).at(.45, 0, .355))
        m.join(P.box(.70, .05, .010, STEEL, .002).turned("z", 18).at(.35, .10, .773)).join(P.box(.70, .05, .010, STEEL, .002).turned("z", 18).at(.32, .22, .773)).join(P.box(.02, .14, .008, STEEL).turned("z", 40).at(.55, .23, .780))
        for s in (-1, 1):                                        # dividers lying open
            m.join(P.rod((-.5, -.2, .775), (-.5+s*.05, -.36, .771), .004, H.BRASS, 6))
        m.join(P.cyl(.014, .012, H.BRASS, 10).at(-.5, -.2, .769)).join(H.mug(H.PIPEBLUE).at(-1.05, .5, .768)).join(lamp().at(1.05, .5, .768))
    put(ship, m, -2.6, 80.5, z, (2.6, 1.5, .78))
    ship.term("term_chart", (-2.6, 79.8, z+.85), "map", (0, -1, 0))
    for k in range(3):
        stand(ship, H.locker(.8, .5, 1.95, (H.OLIVE, H.YELLOW, H.OLIVE)[k]), "+y", y0, -4.8+.85*k, z, (.8, .5, 1.95))
    skirt(ship, "+x", -x, y0+.1, y1-.1, z, rub=0)
    skirt(ship, "-x", x, y0+.1, y1-.1, z, rub=0)
    skirt(ship, "+y", y0, -2.6, x-.1, z, [(SX-.57, SX+.57)])
    if fine():
        hang(ship, H.wall_cupboard(1.6, .55, .28, H.OLIVE), "+x", -x, 80.3, z+1.65)
        hang(ship, H.radiator(1.4, .5), "+x", -x, 80.3, z+.45)
        hang(ship, H.pinned(1.3, .8, "harrow", [("h_safety", -.42, .12, -1), ("h_lorry", -.08, .08, 2), ("h_welder", .32, .11, -2), ("h_oreboat", -.24, -.20, 2)]), "+x", -x, 82.4, z+1.5)
        stand(ship, H.sofa(1.6), "+y", y0, -.9, z, (1.7, .66, .9))
        stand(ship, H.extinguisher(), "+y", y0, 1.8, z+.45)
        hang(ship, H.intercom(), "+y", y0, 4.0, z+1.45)
        hang(ship, H.gauges(3, .1), "+y", y0, -.9, z+1.6)
        hang(ship, H.coat(H.YELLOW, seed=51), "+y", y0, 4.7, z+1.8)
    frames(ship, -x, x, (77.6, 83.6), z, top)
    ins.join(P.box(2*x, .3, .22, H.CAST, .02, (0, 90.6, top-.13)))
    for k in (-2.5, 0, 2.5):
        ins.join(H.switches(9, 2, .10, 33+int(k)).turned("x", 180).at(k, 90.6, top-.24))
    ins.join(P.tube([(-1.3, 91.3, top), (-1.3, 91.3, top-.45), (1.3, 91.3, top-.45), (1.3, 91.3, top)], .02, H.YELLOW, 12, .06))
    for i, (a, b) in enumerate(((0, 79.5), (-3.5, 86), (3.5, 86))):
        bulb(ship, f"light_bridge_{i+1}", (a, b, top), .9, 8)


SOOT = H.SOOT


def desk(ship, x, y, z, w):
    """Work desk along X on two chests of drawers, with a dark cloth top; sat at from -Y."""
    m = P.box(w+.04, .74, .045, H.CAST, .010, (0, 0, .7575)).join(P.box(w-.1, .03, .5, H.GREYWALL, 0, (0, .33, .48)))
    for s in (-1, 1):
        m.join(P.box(.52, .66, .66, H.GREYWALL, .008, (s*(w/2-.27), 0, .405))).join(P.box(.46, .60, .12, SOOT, 0, (s*(w/2-.27), 0, .057)))
        for k in range(3) if fine() else ():
            m.join(H.drawer(.48, .19, H.OLIVE).at(s*(w/2-.27), -.33, .19+.205*k))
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
            ins.join(P.box(.55, y1-y0, .02, "deck", 0, (s*1.22, (y0+y1)/2, z+.010)))
        k = max(2, round((y1-y0)/3))
        ys = [y0+(y1-y0)*(j+.5)/k for j in range(k)]
        for y in ys:
            H.portal(ship, -c, c, y, z, top, .1, .14)
        hall_pipes(ship, i, c, z, top, y0, y1, ys)
        H.skirt(ship, "x-", c, y0, y1 if i else LY-.6, z, rub=0)
        for j, (a, b) in enumerate(zip(ys, ys[1:])):             # starboard wall: something between every pair of frames
            y = (a+b)/2
            if (i == 0 and b > 71.5) or not fine():
                continue
            if j % 2 == i % 2 or i == 0:
                corridor_thing(ship, (i+j//2) % 5, i+j, c, y, z)
        for j, y in enumerate(np.linspace(y0+3, y1-3, 3) if i else (68.5,)):
            bulb(ship, f"light_corridor_{i+1}_{j+1}", (.45, float(y)+.2, top), 1.1, 7)


def hall_pipes(ship, i, c, z, top, y0, y1, ys):
    """What runs the length of a corridor section: pipes on the port wall, a duct and cables under the ceiling, end wall to end wall."""
    ins, far = ship.inside, y1
    H.pipes(ship, -c, z+.3, y0, far, 1, [(0, .07, H.LAG), (.22, .09, H.PIPEBLUE), (1.30, .06, H.PIPERED)], valves=False)
    ins.join(P.box(.50, far-y0, .20, "harrow_grey", 0, (-.72, (y0+far)/2, top-.18)))
    if not fine():
        return
    for y in ys:                                                 # duct hangers beside each frame, a grille between
        ins.join(P.box(.56, .05, .23, H.CAST, 0, (-.72, y+.11, top-.175)))
    for a, b in zip(ys[1::3], ys[2::3]):
        ins.join(H.louvre(.34, .34, H.CAST, .085).turned("x", 180).at(-.72, (a+b)/2+.2, top-.28))
    for a in (.62, 1.02):                                        # cable tray to starboard
        ins.join(P.box(.012, far-y0, .06, H.CAST, 0, (a, (y0+far)/2, top-.19)))
    ins.join(P.box(.40, far-y0, .012, "grate", 0, (.82, (y0+far)/2, top-.215)))
    for y in ys:
        ins.join(P.box(.45, .03, .012, H.CAST, 0, (.82, y+.10, top-.227))).join(P.box(.014, .014, .22, STEEL, 0, (.606, y+.10, top-.11))).join(P.box(.014, .014, .22, STEEL, 0, (1.034, y+.10, top-.11)))
    for j, m in enumerate((H.HOSE, H.PIPERED, H.PIPEBLUE)):
        ins.join(H.cable([(.70+.12*j+.012*math.sin(2*j+q+i), q, top-.19) for q in np.linspace(y0, far, 5)], .024, m, 4, 1))
    ins.join(H.pipe([(1.27, y0, top-.24), (1.27, far, top-.24)], .07, H.YELLOW, 4.5, to=(0, 0, .24)))


def corridor_thing(ship, kind, seed, c, y, z):
    """One working thing on the starboard wall of the corridor."""
    if kind == 0:
        for d in (-.48, .48):
            stand(ship, H.locker(.92, .3, 1.95, (H.GREYWALL, H.OLIVE)[d > 0]), "-x", c, y+d, z, (.92, .3, 1.95))
    elif kind == 1:                                              # breaker board on conduits
        hang(ship, P.box(1.5, 1.25, .05, "harrow_grey", .008, (0, 0, .025)).join(H.screws(1.42, 1.17, .05, .010)).join(H.gauges(2, .1).at(-.30, .36, .05)).join(H.junction(.34, .40).at(.48, .33, .05))
             .join(H.switches(6, 3, .13, seed).at(-.13, -.20, .05)).join(H.bulb_row(6, seed).at(.55, -.20, .05)), "-x", c, y, z+1.35)
        for d in (-.4, 0, .4):
            hang(ship, P.rod((d, -.62, .03), (d, -1.32, .03), .020, STEEL, 9), "-x", c, y, z+1.35)
    elif kind == 2:
        stand(ship, H.extinguisher(), "-x", c, y, z+.45)
        hang(ship, H.intercom(), "-x", c, y+.75, z+1.45)
        hang(ship, H.medicine(), "-x", c, y-.8, z+1.45)
    elif kind == 3:
        hang(ship, H.hose_coil(.28), "-x", c, y, z+1.30)
        hang(ship, H.pipe([(-.62, -1.28, .10), (-.62, .10, .10), (-.62, .10, 0)], .045, H.PIPERED, 9, corner=.06).join(H.valve(.045, .10).turned("z", 90).at(-.62, -.35, .10)), "-x", c, y, z+1.30)
    else:                                                        # bilge valve set: two risers joined by a crosspiece
        m = Mesh()
        for d, mat in ((-.38, H.PIPEBLUE), (.38, H.LAG)):
            m.join(H.pipe([(d, -1.30, .13), (d, .45, .13), (d, .45, 0)], .06, mat, 1.6, corner=.08, to=(0, 0, -.13)))
            m.join(H.valve(.06, .13, (RED, H.YELLOW)[d > 0]).turned("z", 90).at(d, .02, .13))
        m.join(P.rod((-.38, -.55, .13), (.38, -.55, .13), .045, STEEL, 12)).join(H.gauges(1, .09).at(0, .15, 0))
        hang(ship, m, "-x", c, y, z+1.30)


def hall(ship):
    """Engineer's hall: the eight big parts in two rows, fuel mains running aft down the middle."""
    lo, hi = HALL
    ins, z, top = ship.inside, lo[2], hi[2]
    H.box_room(ship, "engine_hall", "Engineer's hall", lo, hi, 1, [gap("+y", 0, w=1.2)], walls=H.GREYWALL)
    kinds = ["shield", "cooler", "air_plant", "scanner", "reactor", "long_drive", "engines", "tanks"]
    for i, k in enumerate(kinds):
        s = 1 if i % 2 else -1
        y = -68.5-4.6*(i//2)
        H.bay(ship, k, (s*8.9, y, z), (-s, 0, 0), 1.7)
        w = "-x" if s > 0 else "+x"
        hang(ship, H.gauges(3, .16), w, s*9, y, z+2.7)
        m = (H.PIPERED, H.PIPEBLUE, H.LAG, H.YELLOW)[i//2]
        ins.join(H.pipe([(s*8.66, y+1.6, z), (s*8.66, y+1.6, top)], .16, m, 1.5, to=(s*.34, 0, 0)))
        if fine() and i % 4 in (0, 3):                           # a branch from the riser into the top of the part's frame
            ins.join(H.pipe([(s*8.66, y+1.6, z+2.25), (s*8.66, y+.45, z+2.25), (s*8.66, y+.45, z+1.90)], .07, m, 9, flange=1, corner=.12)).join(H.valve(.07, .15).turned("z", 90).turned("y", -90*s).at(s*8.66, y+1.08, z+2.25))
            ins.join(P.lathe([(.16, -.13), (.175, -.12), (.175, .12), (.16, .13)], H.CAST, 14).at(s*8.66, y+1.6, z+2.25))
    ys = [-66.2-4.6*k for k in range(5)]                         # between the parts, clear of their gauges
    for y in ys:
        H.portal(ship, lo[0], hi[0], y, z, top, .3, .35, gusset=1.3)
    for x in (-1.3, 1.3):                                        # fuel mains overhead, wall to wall
        ins.join(H.pipe([(x, hi[1], top-1.1), (x, lo[1], top-1.1)], .5, H.LAG if x < 0 else H.PIPERED, 4.6, to=(0, 0, 1.1)))
        for y, d in ((lo[1], -90), (hi[1], 90)):
            ins.join(P.lathe([(.74, 0), (.74, .04), (.72, .06), (.5, .06)], H.CAST, 20).turned("x", d).at(x, y, top-1.1))
    for s in (-1, 1):
        ins.join(P.box(.8, 23.9, .25, "harrow_grey", 0, (s*4.5, -76.05, top-.6)))
        for y in ys:
            ins.join(P.box(.06, .06, .17, H.CAST, 0, (s*4.5-.3, y, top-.39))).join(P.box(.06, .06, .17, H.CAST, 0, (s*4.5+.3, y, top-.39)))
        for y in (-84.5, -77, -69.5):
            bulb(ship, f"light_hall_{'r' if s > 0 else 'l'}_{int(-y)}", (s*4.5, y, top-.725), 2.4, 11)
    for s in (-1, 1):                                            # marked lanes in front of the parts
        ins.join(P.box(4.2, 22.4, .008, "deck", 0, (s*4.4, -76.4, z+.004)))
        for x in (s*2.24, s*6.56):
            ins.join(P.box(.12, 22.4, .012, H.YELLOW, 0, (x, -76.4, z+.014)))
    # the three main fuel pumps on the centre line, each fed from one main and feeding the other
    for k in range(3):
        y = -76-3.4*k
        m = P.box(1.1, 2.3, .22, H.CAST, .015, (0, 0, .11)).join(P.box(1.14, 2.34, .03, H.YELLOW, .006, (0, 0, .20)))
        r, ln = .36, 1.25
        m.join(pump(r, ln, (H.PIPEBLUE, H.OLIVE, H.YELLOW)[k]).turned("z", 90).at(0, 0, .22))
        q, h = .36*ln, .22+1.45*r
        if fine():
            a, b = (-1.02*r, q, h+1.35*r), (0, q+.72*r, h)       # outlet and inlet of the pump, in this picture
            m.join(H.pipe([a, (a[0], q, 2.6), (-1.3, q, 2.6), (-1.3, q, top-z-1.58)], .115, H.LAG, 9, flange=False, corner=.2)).join(H.ring_end(.115, True).turned("x", 180).at(a[0], q, a[2]+.10))
            m.join(H.pipe([b, (0, q+.62, h), (1.3, q+.62, h), (1.3, q+.62, top-z-1.58)], .13, H.PIPERED, 9, flange=False, corner=.2)).join(H.valve(.13, .24).turned("y", 90).at(1.3, q+.62, 1.35))
            m.join(H.valve(.115, .22, H.YELLOW).turned("y", 90).turned("z", 180).at(a[0], q, 1.55))
            for x, w in ((-1.3, .115), (1.3, .13)):              # saddles where the branches meet the mains
                m.join(P.box(.46, .46, .10, H.CAST, .012, (x, q+(.62 if x > 0 else 0), top-z-1.60)))
            m.join(P.box(.10, .10, .80, H.YELLOW, .006, (.44, -.95, .62))).join(H.junction(.30, .34).turned("x", 90).at(.44, -1.0, 1.15)).join(H.cable([(.44, -.93, 1.0), (.40, -.80, .75), (.12, -.55, .98)], .016, H.HOSE, 8))
        put(ship, m, 0, y, z, (1.14, 2.34, 1.3))
        ship.solid((1.3, y+q+.62, z+1.3), (.3, .3, 2.6), kind="furniture")
    # engineer's desk
    desk(ship, 3.2, -65.2, z, 2.2)
    ins.join(H.switches(8, 4, .09, 4).at(2.75, -65.30, z+.78))
    ins.join(H.gauges(5, .10).join(P.box(1.24, .16, .06, H.CAST, 0, (0, 0, -.02))).turned("x", 70).at(3.2, -64.98, z+.95)).join(P.box(1.24, .10, .12, H.CAST, .004, (3.2, -64.92, z+.84)))
    put(ship, H.seat(), 3.2, -66.4, z, (.6, .6, .6))
    ship.seat("seat_hall", (3.2, -66.4, z+.52), (3.2, -66.3, z+1.28), "engineer")
    ship.term("term_hall", (3.2, -65.6, z+.9), "power", (0, -1, 0))
    if fine():
        ins.join(H.mug(RED).turned("z", 70).at(4.0, -65.35, z+.78))
        put(ship, H.toolbox(), -2.2, -67, z)
        stand(ship, H.extinguisher(), "-y", hi[1], -1.2, z+.45)
        for k in range(3):
            stand(ship, H.locker(.9, .5, 2.0, (H.OLIVE, H.YELLOW, H.OLIVE)[k]), "-y", hi[1], -3.0-.93*k, z)
        hang(ship, H.radiator(1.4, .5), "-y", hi[1], 6.6, z+.45)
        hang(ship, H.pinned(1.6, .9, "harrow", [("h_safety", -.56, .14, 1), ("h_welder", -.20, .10, -2), ("h_breaker", .16, .16, 2), ("h_boots", .52, .06, -1), ("h_rock", -.38, -.22, -2), ("h_cook", .30, -.20, 3)]), "-y", hi[1], 6.6, z+1.65)
        hang(ship, H.hose_coil(.32), "-y", hi[1], 1.45, z+1.5)
        # aft wall: the thrust wall, with the engines' controls in reach
        for s in (-1, 1):
            H.dress_end(ship, lo[1], 1, *sorted((s*2.3, s*8.9)), z, z+2.7, 63+s, 3.0)
        hang(ship, P.box(2.6, 1.7, .10, "harrow_grey", .012, (0, 0, .05)).join(H.screws(2.46, 1.56, .10, .012)).join(H.gauges(6, .13).at(0, .58, .10)).join(H.switches(12, 4, .11, 71).at(-.45, -.02, .10)).join(H.louvre(2.2, .30).at(0, -.60, .10))
             .join(H.bulb_row(6, 1).at(.62, -.02, .10)).join(H.bulb_row(6, 2).at(.80, -.02, .10)).join(H.bulb_row(6, 4).at(.98, -.02, .10)), "+y", lo[1], 0, z+1.45)
    ship.solid((-3.93, hi[1]-.25, z+1), (2.8, .5, 2.0), kind="furniture")
    skirt(ship, "-x", hi[0], lo[1]+.2, hi[1]-.2, z)
    skirt(ship, "+x", lo[0], lo[1]+.2, hi[1]-.2, z)


def build(ship):
    st = hold(ship)
    deck_one(ship, st)
    stairwell(ship)
    workshop(ship)
    sick_bay(ship)
    mess(ship)
    bunks(ship)
    washroom(ship)
    captain(ship)
    instruments(ship)
    bridge(ship)
    corridor(ship)
    hall(ship)
