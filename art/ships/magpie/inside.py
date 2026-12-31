"""Rooms: engine room, hold, workshop, mess, lobby, nose, and the wheelhouse up the stair."""
import numpy as np
from shipkit import Mesh, T, chain, fine, prims as P, rooms, rot
from shipkit.mats import BLACK, COPPER, DARK, GREY, RED, STEEL, YELLOW, pal
from stray import patchwork as W
from .hull import BAY, CAB, CABTOP, CEIL, DOOR, FLOOR, HULL, LOW, PORTS, Q, y
from .outside import BASE, TOP, ZB, ZT, normal

S = dict(engine=(3.6, 8.9), hold=(8.9, 17.4), shop=(17.4, 21.0), mess=(21.0, 24.4), lobby=(24.4, 27.7), nose=(27.7, 31.0))
STAIR = (24.65, 27.45, -1.06, .82)                           # foot s, top s, x, width


def hull_at(s, z, inset=.17, port=False):
    return HULL.point(s, Q(s, z, port), -inset)


def rib(ship, s, z1, mat=YELLOW, r=.05):
    qs = np.linspace(Q(s, FLOOR), Q(s, z1-.03), 11)
    side = [HULL.point(s, q, -.2) for q in qs]
    ship.inside.join(P.tube(side+[(-p[0], p[1], p[2]) for p in side[::-1]], r, mat, 6))


def bulkhead(ship, s, z1, a, b, style, x, w, h, slide, mats):
    leaf, stripe, frame = W.STYLE[style]
    name = f"door_{a}_{b}"
    rooms.partition(ship, HULL, s, FLOOR, z1, [dict(name=name, x=x, w=w, h=h, joins=(a, b), airtight=True, slide=slide, stripe=stripe, frame=frame)], mats=mats)
    part = next(p for p in ship.parts if p.name == name)
    part.f = [(i, leaf if m == "lining" else m, sm, u) for i, m, sm, u in part.f]
    hw = w/2+.16                                             # welded collar
    for d in (-.13, .13):
        ship.inside.join(P.tube([(x-hw, y(s)+d, FLOOR), (x-hw, y(s)+d, FLOOR+h+.16), (x+hw, y(s)+d, FLOOR+h+.16), (x+hw, y(s)+d, FLOOR)], .04, YELLOW, 6, .08))


def inside(ship, reg, sh):
    if not fine():
        return
    ins, F = ship.inside, FLOOR
    side = lambda a, b: [h for h in PORTS+[DOOR] if a < h[0] and h[1] < b]
    room = lambda n, label, z1, wall, floor, ceil, **k: rooms.room(ship, HULL, n, label, *S[n], F, z1, 0, wall_mat=wall, floor_mat=floor, ceil_mat=ceil, holes=side(*S[n]), **k)
    room("engine", "Engine room", 1.6, "plate", "grate", "ribbed")
    room("hold", "Salvage hold", CEIL, "ribbed", "deck", "darkmetal", ceil_hole=(10.0, 16.4, -1.25, 1.25))
    room("shop", "Workshop", CEIL, pal(W.GREEN, .7), "deck", "lining")
    room("mess", "Mess and bunks", CEIL, "lining", "wood", "canvas")
    f0, f1, sx, sw = STAIR
    hole = (24.75, f1, sx-sw/2-.05, sx+sw/2+.05)
    room("lobby", "Suit lobby", LOW, "lining", "grate", "lining", ceil_hole=hole)
    room("nose", "Scanner room", LOW, pal("#6A7268", .65), "deck", "ribbed")
    rooms.partition(ship, HULL, S["engine"][0], F, 1.6, mats=("lining", "plate"))
    bulkhead(ship, 8.9, CEIL, "engine", "hold", "harrow", -.6, 1.1, 2.05, 1, ("plate", "ribbed"))
    bulkhead(ship, 17.4, CEIL, "hold", "shop", "ostrell", .3, 1.5, 2.3, -1, ("ribbed", pal(W.GREEN, .7)))
    bulkhead(ship, 21.0, CEIL, "shop", "mess", "calloway", -.1, .85, 2.0, 1, (pal(W.GREEN, .7), pal(W.TEAL, .7)))
    bulkhead(ship, 24.4, CEIL, "mess", "lobby", "reef", .35, 1.0, 2.1, 1, (pal("#A5563A", .7), "lining"))
    bulkhead(ship, 27.7, LOW, "lobby", "nose", "volt", .5, .9, 1.98, -1, ("lining", pal("#6A7268", .65)))
    rooms.partition(ship, HULL, S["nose"][1], F, LOW, mats=(pal("#6A7268", .65), "lining"))
    for h in PORTS:                                          # portholes from inside
        ins.join(HULL.jamb(*h, .16, STEEL))
        p, n = normal((h[0]+h[1])/2, (h[2]+h[3])/2)
        c = p-n*.15
        ins.join(P.lathe([(.39, 0), (.39, .04), (.31, .05), (.3, -.1)], STEEL, 20), P.between(c, c-n))
        ship.solid((p[0]-np.sign(p[0])*.02, p[1], p[2]), (.12, .5, .5))
    for h in PORTS:
        sg = -1 if h[2] > .5 else 1
        for lo, hi in ((F, -.3), (.6, LOW)):
            zc = min(HULL.half_width(h[0], z) for z in (lo+.05, hi))
            ship.solid((sg*(zc+.05), y((h[0]+h[1])/2), (lo+hi)/2), (.2, h[1]-h[0]+.02, hi-lo))
    ins.join(HULL.jamb(*DOOR, .22, YELLOW))
    for s, z, m in ((5.2, 1.6, YELLOW), (7.0, 1.6, YELLOW), (9.7, CEIL, YELLOW), (16.7, CEIL, YELLOW), (18.3, CEIL, STEEL), (22.6, CEIL, COPPER), (29.3, LOW, pal(W.ORANGE))):
        rib(ship, s, z, m)
    for s in (11.2, 12.6, 14.0, 15.4):                       # hold ribs stop at the roof doors
        for port in (0, 1):
            ins.join(P.tube([hull_at(s, z, .2, port) for z in np.linspace(F, CEIL-.05, 10)], .055, YELLOW, 6))
    # coaming round the roof doors
    zt = 2.33
    a, b = y(10.0), y(16.4)
    for sg in (-1, 1):
        q = [(sg*1.25, a, CEIL), (sg*1.25, b, CEIL), (sg*1.45, b, 2.12), (sg*1.45, a, 2.12)]
        ins.add(q if sg < 0 else q[::-1], [(0, 1, 2, 3)], YELLOW)
        ship.solid((sg*1.5, (a+b)/2, 2.1), (.3, b-a, .5))
    for yy, fw in ((a, 1), (b, -1)):
        q = [(1.25, yy, CEIL), (-1.25, yy, CEIL), (-1.45, yy, 2.1), (-.7, yy, zt), (.7, yy, zt), (1.45, yy, 2.1)]
        ins.add(q if fw > 0 else q[::-1], [tuple(range(6))], YELLOW)
    ship.solid((0, y(13.2), 2.4), (2.8, 6.4, .1), door="bay_top")

    for n, top, m in (("engine", 1.6, "plate"), ("hold", CEIL, "ribbed"), ("shop", CEIL, pal(W.GREEN, .7)), ("mess", CEIL, "lining"), ("lobby", LOW, "lining"), ("nose", LOW, DARK)):
        for z in (F, top):
            W.seal(ship, HULL, *S[n], z, m, [DOOR] if n == "lobby" and z < 0 else ())
    engine_room(ship, sh)
    hold(ship, sh)
    shop(ship, sh)
    mess(ship, sh)
    lobby(ship, sh, hole)
    nose(ship, sh)
    wheelhouse(ship, sh, hole)


def engine_room(ship, sh):
    F, ins = FLOOR, ship.inside
    W.put(ship, W.reactor(.62, 2.1), .75, y(4.9), F, 0, (1.5, 1.5, 2.4))
    ship.term("term_reactor", (.4, y(5.75), F+1.1), "reactor", (0, 1, 0), 1.3)
    W.put(ship, W.machine(1.5, .7, 2.0, pal(W.OCHRE), 3), 2.2, y(7.3), F, -90, (1.5, .7, 2.1))
    ship.term("term_engines", (1.4, y(7.3), F+1.1), "engines", (-1, 0, 0))
    W.put(ship, W.machine(1.3, .55, 1.7, pal(W.SLATE), 4), -2.12, y(7.4), F, 90, (1.3, .55, 1.8))
    ship.term("term_cooler", (-1.5, y(7.4), F+1.0), "cooler", (1, 0, 0))
    W.put(ship, W.machine(1.4, .55, 1.9, pal(W.CREAM), 6), -2.0, y(5.8), F, 90, (1.4, .55, 2.0))
    ship.term("term_shield", (-1.4, y(5.8), F+1.0), "shield", (1, 0, 0))
    W.put(ship, W.machine(1.3, .5, 1.6, pal(W.ORANGE), 8), -.95, y(3.75), F, 180, (1.3, .5, 1.7))
    ship.term("term_drive", (-.95, y(4.3), F+1.0), "long_drive", (0, 1, 0), 1.3)
    ins.join(W.pipes([(-1.6, y(4.0), 1.3), (-1.6, y(8.6), 1.3)], 4, .05, .13, 0, (1, 0, 0)))
    ins.join(W.pipes([(1.9, y(8.6), .9), (1.9, y(5.0), .9), (.9, y(4.9), .9)], 3, .045, .12, 2))
    for k, s in enumerate((6.1, 8.2)):
        ins.join(P.lathe([(.16, -.015), (.175, 0), (.16, .015)], RED, 16).turned("y", 90).at(1.78, y(s), .9))
    for s in (5.2, 7.6):
        W.light(ship, f"engine_{int(s)}", -.4, y(s), 1.58, True, 1.0, 6)


def hold(ship, sh):
    F, ins = FLOOR, ship.inside
    for i, (x, s, c) in enumerate(((-1.35, 10.6, W.ORANGE), (-1.35, 12.0, W.GREEN), (1.35, 10.6, W.BLUE), (1.35, 12.0, W.CREAM),
                                   (-1.35, 13.4, None), (1.35, 13.4, None), (-1.35, 14.8, None), (1.35, 14.8, None))):
        ship.crate_slot((x, y(s), F))
        ins.join(P.ring(P.rounded(1.3, 1.3, .08), P.rounded(1.2, 1.2, .06), 0, .012, YELLOW).at(x, y(s), F))
        if c and i in (0, 3):
            W.put(ship, P.crate(c), x, y(s), F, 0, (1.2, 1.2, 1.2))
    # somebody's engine bell and a heap that will be sorted one day
    W.put(ship, P.bell(.55, 1.0, .4, COPPER, 6), 1.5, y(14.8), F, 0, (1.0, 1.0, 1.3))
    rng = np.random.default_rng(7)
    for k in range(9):
        c = pal((W.ORANGE, W.GREEN, W.CREAM, W.GREYP, W.RUST)[k % 5], .7, .2)
        m = P.box(rng.uniform(.4, 1.0), rng.uniform(.3, .8), .035, c, .006).moved(chain(rot("x", rng.uniform(-14, 14)), rot("z", rng.uniform(0, 180))))
        ins.join(m.at(-1.5+rng.uniform(-.25, .25), y(14.8)+rng.uniform(-.3, .3), F+.12+k*.06))
    ship.solid((-1.5, y(14.8), F+.32), (1.1, 1.2, .64), kind="furniture")
    ins.join(sh.plate("hold").at(.3, y(17.25), 1.32))
    for sg in (-1, 1):                                       # strap rails
        ins.join(P.rail([hull_at(9.6, -.4, .24, sg < 0), hull_at(16.8, -.4, .24, sg < 0)], .025, YELLOW, False))
    W.put(ship, W.drum(W.ORANGE), 2.0, y(16.6), F, 0, (.6, .6, .9))
    W.put(ship, W.drum(W.GREYP), 1.75, y(9.35), F, 0, (.6, .6, .9))
    ins.join(P.box(.16, .3, .4, pal(W.ORANGE), .02, hull_at(16.3, .1, .24)))
    ship.term("term_bay", tuple(hull_at(16.3, .0, .4)), "bay_top", (-1, 0, 0))
    ship.term("term_tanks", tuple(hull_at(9.6, -.3, .5, True)), "tanks", (1, 0, 0))
    ins.join(W.machine(.8, .3, 1.3, pal(W.GREEN), 9).turned("z", 90).at(-2.42, y(9.6), F+.1))
    for k, (x, s) in enumerate(((-1.75, 11), (1.75, 11), (-1.75, 15.2), (1.75, 15.2))):
        W.light(ship, f"hold_{k}", x, y(s), CEIL-.02, k % 2 == 0, .9, 7)


def shop(ship, sh):
    F, ins = FLOOR, ship.inside
    W.put(ship, W.bench(2.4, 11), 2.4, y(19.2), F, -90, (2.4, .7, 1.0))
    W.put(ship, W.shelf(1.5, 2.1, .45, 5, 5), -2.35, y(18.5), F, 90, (1.5, .5, 2.1))
    W.put(ship, W.shelf(1.2, 2.1, .45, 6, 5), -2.35, y(20.1), F, 90, (1.2, .5, 2.1))
    W.put(ship, W.stool(W.BLUE), 1.35, y(19.6), F, 0, (.36, .36, .5))
    W.put(ship, P.cyl(.2, 1.3, pal(W.RUST, .4), 14, bevel=.05).join(P.cyl(.2, 1.3, pal(W.BLUE, .4), 14, bevel=.05).at(.42)), 1.6, y(20.65), F, 0, (.9, .45, 1.3))
    ins.join(P.extinguisher().turned("z", 90).at(-1.05, y(17.65), F+.5))
    ship.term("term_bench", (1.75, y(19.0), F+1.0), "workbench", (-1, 0, 0))
    ship.term("term_lockers", (-1.8, y(18.5), F+1.0), "locker", (1, 0, 0))
    W.light(ship, "shop_a", 1.2, y(19.2), CEIL, False, 1.7, 6, 1.6)
    W.light(ship, "shop_b", -.9, y(19.4), CEIL, True, 1.0, 5)


def mess(ship, sh):
    F, ins = FLOOR, ship.inside
    W.put(ship, W.galley(2.0), 2.42, y(22.7), F, -90, (2.0, .6, 1.0))
    W.put(ship, W.bunk(W.ORANGE, 2, 1.95), -1.85, y(23.25), F, 0, (.85, 2.0, 1.6))
    W.put(ship, W.table(1.1, .75), -1.2, y(21.62), F, 0, (1.1, .75, .78))
    ins.join(P.cyl(.04, .09, pal(W.TEAL), 10).at(-1.0, y(21.7), F+.77)).join(W.plant(.7, 2).at(-1.5, y(21.55), F+.77))
    W.put(ship, P.box(.32, .9, .45, pal(W.BLUE, .9), .05, (0, 0, .22)), -2.05, y(21.6), F, 0, (.4, .9, .45))
    for k in range(7):                                       # bunk curtain, pushed back
        ins.join(P.cyl(.05, 1.85, pal("#8A4630", .95), 8).at(-1.36+.02*(k % 2), y(22.35+k*.075), F+.1))
    ins.join(P.rod((-1.36, y(22.2), F+1.97), (-1.36, y(24.3), F+1.97), .015, STEEL, 6))
    ins.join(sh.plate("mess").turned("z", -90).at(2.02, y(22.7), .62))
    ship.term("term_bunk", (-1.4, y(23.3), F+.7), "bunk", (1, 0, 0))
    ship.term("term_galley", (1.75, y(22.7), F+1.0), "galley", (-1, 0, 0))
    W.light(ship, "mess", .2, y(21.9), CEIL, True, 1.3, 5)
    W.light(ship, "mess_b", .4, y(23.6), CEIL, True, .9, 4)


def lobby(ship, sh, hole):
    F, ins = FLOOR, ship.inside
    f0, f1, sx, sw = STAIR
    W.stair(ship, (sx, y(f0), F), (sx, y(f1), CAB), sw)
    for k, c in enumerate((W.ORANGE, W.GREEN)):              # suits on hooks
        W.put(ship, W.locker(.6, 1.9, .42, pal(c, .6)), 2.3, y(26.65+k*.64), F, -90, (.6, .45, 1.9))
    ship.term("term_suits", (1.8, y(26.95), F+1.1), "suit_locker", (-1, 0, 0))
    ins.join(P.box(.12, .2, .3, pal(W.ORANGE), .01, (1.95, y(24.75), -.2)))
    ship.term("term_door", (1.8, y(24.75), -.2), "door_entry", (-1, 0, 0))
    W.put(ship, W.machine(.9, .4, 1.6, pal(W.CREAM), 13), -2.35, y(25.6), F, 90, (.9, .4, 1.7))
    ship.term("term_air", (-1.9, y(25.4), F+1.0), "air_plant", (1, 0, 0), 1.5)
    W.light(ship, "lobby", .8, y(25.4), LOW, True, .7, 4)
    W.light(ship, "lobby_b", .9, y(27.0), LOW, False, .4, 4, .6)


def nose(ship, sh):
    F, ins = FLOOR, ship.inside
    W.put(ship, W.console(1.5, pal(W.SLATE), seed=8), -.55, y(30.35), F, 0, (1.5, .5, .8))
    for n, dx, a in (("radar", -.36, 12), ("scan", .36, -12)):
        W.screen(ship, n, -.55+dx, y(30.6), F+1.02, 18, a, .44)
    ins.join(P.seat(STEEL, pal(W.BLUE, .9), "leather").at(-.55, y(29.6), F))
    ship.solid((-.55, y(29.55), F+.3), (.56, .56, .6), kind="furniture")
    ship.seat("seat_scanner", (-.55, y(29.6), F+.52), (-.55, y(29.68), F+1.24), "scanner")
    W.put(ship, W.machine(.9, .5, 1.7, pal(W.ORANGE), 15), 1.2, y(30.85), F, 0, (.9, .5, 1.8))
    ship.term("term_scanner", (1.0, y(30.2), F+1.0), "scanner", (0, -1, 0))
    W.put(ship, W.shelf(1.2, 1.8, .4, 14, 4), 2.2, y(29.2), F, -90, (1.2, .45, 1.8))
    W.put(ship, W.bunk(W.GREEN, 1, 1.8), -1.95, y(28.75), F, 0, (.8, 1.8, .7))
    ins.join(W.pipes([(-1.6, y(27.9), LOW-.14), (-1.4, y(30.8), LOW-.14)], 4, .035, .1, 1, (1, 0, 0)))
    W.light(ship, "nose", .4, y(29.0), LOW, True, 1.5, 5)
    W.light(ship, "nose_b", -.55, y(30.0), LOW, False, .8, 4, .6, 90)


def wheelhouse(ship, sh, hole):
    F, ins = CAB, ship.inside
    f0, f1, sx, sw = STAIR
    s0, s1 = 24.25, 30.15
    X = 1.5
    d = W.Deck(ship)
    # floor with the stairwell; walls are the wheelhouse's own, drawn with the outside
    holes = [(hole[2]+X, hole[3]+X, hole[0]-s0, hole[1]-s0)]
    ins.join(W.panel((-X, y(s0), F), (1, 0, 0), (0, 1, 0), 2*X, s1-s0, holes, "wood"))
    d._slab(-X, X, y(s0), y(s1), F-.06, [(hole[2], hole[3], y(hole[0]), y(hole[1]))], "floor")
    ship.room("cockpit", "Wheelhouse", (-1.4, y(s0), F), (1.4, y(s1), CABTOP), 1)
    roof = [(sg*(TOP[i][0]-.05), y(TOP[i][1])+(.05 if i == 0 else 0), CABTOP) for sg, i in ((1, 0), (1, 2), (1, 3), (-1, 3), (-1, 2), (-1, 0))]
    ins.add(roof, [tuple(range(6))[::-1]], "ribbed")
    for sg in (-1, 1):                                       # lining below the windows
        for i in range(3):
            a, b = BASE[i], BASE[i+1]
            k = .06
            q = [(sg*(a[0]-k), y(a[1]), F), (sg*(b[0]-k), y(b[1])-k*(i == 2), F), (sg*(b[0]-k), y(b[1])-k*(i == 2), ZB+.02), (sg*(a[0]-k), y(a[1]), ZB+.02)]
            ins.add(q if sg < 0 else q[::-1], [(0, 1, 2, 3)], "lining")
        ship.solid((sg*1.58, y(27.2), 2.35), (.16, 6.2, 2.3))
        ship.solid((sg*1.3, y(30.6), 2.35), (.8, .5, 2.3), rot("z", sg*30))
        for i in (1, 2):
            ins.join(P.tube([(sg*(BASE[i][0]-.09), y(BASE[i][1]), F), (sg*(BASE[i][0]-.09), y(BASE[i][1]), ZB), (sg*(TOP[i][0]-.09), y(TOP[i][1]), CABTOP)], .04, YELLOW, 6))
    ins.add([(.94, y(31.22), F), (-.94, y(31.22), F), (-.94, y(31.22), ZB+.02), (.94, y(31.22), ZB+.02)], [(3, 2, 1, 0)], "lining")
    ins.add([(-1.6, y(24.08), F), (1.6, y(24.08), F), (1.42, y(24.42), CABTOP+.02), (-1.42, y(24.42), CABTOP+.02)], [(3, 2, 1, 0)], pal(W.TEAL, .7))
    ins.add([(-1.6, y(30.15), F), (1.6, y(30.15), F), (1.0, y(31.25), F+.6), (-1.0, y(31.25), F+.6)], [(0, 1, 2, 3)], DARK)
    ship.solid((0, y(24.15), 2.35), (3.2, .2, 2.4))
    ship.solid((0, y(30.6), 2.35), (3.2, .4, 2.3))
    # rail round the stairwell, open at the front where the stair arrives
    x1, a = hole[3]+.04, y(hole[0])-.02
    ins.join(P.rail([(x1, y(f1)-.15, F+1), (x1, a, F+1), (-1.42, a, F+1)], .022, YELLOW, floor=F))
    ship.solid((x1, (a+y(f1))/2-.1, F+.5), (.05, y(f1)-a-.2, 1.0))
    ship.solid(((x1-1.42)/2, a, F+.5), (x1+1.42, .05, 1.0))
    W.helm(ship, 0, y(29.0), F, lift=.28, style=(YELLOW, pal(W.ORANGE, .9), "leather"))
    # crane driver looks back over the hold; engineer's board on the right
    ins.join(P.seat(STEEL, pal(W.GREEN, .9), "canvas").at(.98, y(27.6), F))
    ship.solid((.98, y(27.55), F+.3), (.56, .56, .6), kind="furniture")
    ship.seat("seat_crane", (.98, y(27.6), F+.52), (.98, y(27.68), F+1.24), "engineer")
    W.put(ship, W.console(.8, pal(W.OCHRE), seed=19), 1.0, y(28.3), F, 0, (.8, .5, .8))
    W.screen(ship, "crane", 1.0, y(28.5), F+.95, 24, 0, .34)
    ship.term("term_crane", (.75, y(28.1), F+.8), "crane", (0, -1, 0))
    W.put(ship, W.machine(1.1, .3, 1.5, pal(W.CREAM), 21), 1.46, y(25.5), F, -90, (1.1, .3, 1.6))
    ship.term("term_power", (1.0, y(25.5), F+1.0), "power", (-1, 0, 0))
    ins.join(W.plant(.9, 3).at(.7, y(30.35), F+.42)).join(P.rod((-.5, y(30.0), CABTOP), (-.5, y(30.0), CABTOP-.2), .003, BLACK, 4))
    ins.join(P.box(.09, .015, .12, pal(W.ORANGE), .004, (-.5, y(30.0), CABTOP-.26)))
    W.light(ship, "cab_a", .2, y(26.2), CABTOP, True, .6, 4)
    W.light(ship, "cab_b", 0, y(28.4), CABTOP, False, .35, 4, .7, 90)
