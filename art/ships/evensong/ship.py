"""Calloway & Finch Evensong, 43 m yacht with a saloon in its glass nose.
Sizes, feet and lift engines follow data/ships/evensong.ron."""
import functools
import numpy as np
from shipkit import guns, Atlas, Hull, Ship, T, chain, detail, fine, fittings as F, prims as P, rot, set_round
from linnet import calloway as C

LENGTH, ORIGIN, GROUND = 43.0, 20.5, -4.28
LOW, LOWTOP, MAIN, TOP, BELT = -2.1, .05, .25, 2.75, .27
HULL = Hull([(2.0, 1.2, -.55, 1.95, .7, 2, 2), (6, 2.3, -1.75, 2.8, .5, 2.1, 2.3), (12, 3.0, -2.55, 3.25, .3, 2.3, 2.8),
             (20, 3.3, -2.75, 3.4, .2, 2.4, 3), (28, 3.25, -2.75, 3.3, .1, 2.4, 3), (34, 2.9, -2.5, 2.75, -.1, 2.2, 2.6),
             (39, 2.15, -1.95, 1.45, -.4, 2.1, 2.2), (43, 1.2, -1.35, -.05, -.62, 2, 2)], ORIGIN, round_nose=3.8)
Y = lambda s: s-ORIGIN
Q = HULL.q_at
WQ = (Q(21, .72), Q(21, 2.32))
WINDOWS = [(14.1+k*1.27, 15.02+k*1.27, *WQ) for k in range(12)]
PQ = (Q(21, -.98), Q(21, -.56))
PORTS = [(12.6+k*1.27, 13.02+k*1.27, *PQ) for k in range(13) if k not in (9, 10)]
DOOR = (24.5, 25.6)
WELL = (24.65, 27.85, -2.35, -1.25)
BELLY = -2.05
G0, G1, QTOP = 29.35, 38.2, Q(29.35, 2.3)
NOSE = C.Nose(HULL, G0, G1, BELT, QTOP, tidy=True)

WING = [((3.0, Y(24.1), -1.5), (2.3, Y(8.6), -1.4), .72), ((4.2, Y(20.6), -1.42), (4.2, Y(7.7), -1.32), .62), ((8, Y(14.2), -1.12), (8, Y(6.4), -1.0), .36),
        ((12, Y(8.9), -.5), (12, Y(4.9), -.45), .18), ((15.45, Y(4.1), .5), (15.45, Y(2.5), .48), .05)]
FIN = [((.75, Y(9.9), 2.55), (.4, Y(2.5), 1.75), .42), ((1.75, Y(7.0), 3.95), (1.75, Y(2.2), 3.65), .26), ((2.35, Y(4.9), 4.7), (2.35, Y(1.7), 4.5), .14), ((2.95, Y(2.9), 5.28), (2.95, Y(1.2), 5.25), .05)]
WFLAPS, WPANELS = [(.22, .44), (.46, .66), (.68, .90)], [(.20, .40, .14, .68), (.42, .60, .15, .68), (.62, .80, .16, .66)]
FFLAPS, FPANELS = [(.32, .82)], [(.34, .56, .16, .68), (.58, .82, .16, .68)]


def mirror(rows):
    return [((-l[0], *l[1:]), (-t[0], *t[1:]), k) for l, t, k in rows]


@functools.cache
def paint():
    at = Atlas(4096, 4096, C.IVORY_C, .28, seed=43)
    at.px_per_m = 95
    hull = at.region(4080, 2000, (0, 43), (0, 1))
    C.paint_hull(hull, HULL, [6, 9.5, 13.6, 19.0, 24.09, G0, 34.5])
    regs = {}
    for name, rows, up, w in (("wing", WING, (0, 0, 1), 2030), ("fin", FIN, (1, 0, 0), 900)):
        s = C.Sail(rows, up)
        for side in ("up", "low"):
            regs[name+side] = at.region(w, 900, (0, s.span), (0, 1))
        C.paint_sail(regs[name+"up"], regs[name+"low"], s, WPANELS if name == "wing" else FPANELS, flaps=WFLAPS if name == "wing" else FFLAPS)
    return at, hull, regs


def outside(ship, uv, regs):
    out = ship.outside
    holes = [ship.stair]
    ps = lambda h: (h[0], h[1], 1-h[3], 1-h[2])
    for w in WINDOWS+PORTS:
        for h in (w, ps(w)):
            C.window(ship, HULL, h, uv, .34 if w in WINDOWS else .21, .06 if w in WINDOWS else .035, .14, lap=True)
            holes.append(h)
    qn = .52/HULL.perimeter(33)
    for k, h in enumerate(((31.2, 34.3, 0, qn), (31.2, 34.3, 1-qn, 1))):
        C.belly_hole(ship, HULL, f"gear_door_nose_{k+1}", *h, uv, "gear", .75, belly=BELLY)
        holes.append(h)
    C.bay_box(ship, HULL, 31.2, 34.3, qn, 1.05)
    C.leg(ship, "gear_nose", (0, 13.3, -2.05), (0, 13.3, GROUND), .36, .2, .085, wheels=2)
    for sg, n in ((1, "right"), (-1, "left")):
        q0, q1 = .062, .130                                       # its top edge stays under the wing
        h = (8.05, 11.6, q0, q1) if sg > 0 else (8.05, 11.6, 1-q1, 1-q0)
        C.belly_hole(ship, HULL, f"gear_door_{n}", *h, uv, "gear", 1.45, outer=False, belly=BELLY, upright=True)
        holes.append(h)
        C.leg(ship, f"gear_{n}", (sg*1.75, -9.46, -1.75), (sg*2.73, -9.46, GROUND), .42, .24, .1, (-.19*sg, -1, .23), wheels=2)
    for i, (x, y) in enumerate(((2.34, 7.74), (-2.34, 7.74), (2.34, -7.74), (-2.34, -7.74))):
        h = C.lift_engine(ship, HULL, i+1, x, y, -2.4, .36, uv, 1.2, length=.13)
        C.belly_hole(ship, HULL, f"hatch_lift_{i+1}", *h, uv, "lift", .18, 150, 0, 1, outer=False, belly=BELLY)
        ship.lift_bays.append(h)
        holes.append(h)
    C.main_engine(ship, 1, 0, Y(0), .7, 1.12, 2.4)
    step = (.55, 1.4, 3.4)[detail()]
    sl = HULL.lines(step, sorted({e for h in holes for e in h[:2] if e < G0}), HULL.s0, G0)
    b, t = NOSE.belt(G0), QTOP
    ql = HULL.qlines((72, 30, 14)[detail()], sorted({round(e, 6) for h in holes for e in h[2:]}|{b, t, 1-b, 1-t, .5}))
    out.join(C.tiled(HULL.skin(sl, ql, "paint", uv, [h for h in holes if h[1] <= G0]), HULL, BELLY))
    out.join(P.slab([HULL.point(2.0, q)[::2] for q in ql[:-1]], 0, .03, C.COPPER).moved(chain(T(0, Y(2.0), 0), rot("x", 90))))
    NOSE.build(ship, uv, (.5, 1.2, 3.0)[detail()], (30.7, 32.05, 33.4, 34.75, 36.1, 37.4, 38.7, 39.9, 41.0), 3, .024,
               floor=MAIN, inset=.12, cut=[h for h in holes if h[1] > G0 and h[0] > 31], belly=BELLY)
    C.trim(ship, HULL, BELT, BELLY, 2.5, G0, 2.7, holes, .03)
    C.stripe(ship, HULL, BELT-.10, .012, C.COPPER, G0, 41.5, holes)
    C.lettering(ship, HULL, "EVENSONG", .38, 33.2, -.44, gap="  ")
    C.lettering(ship, HULL, "CALLOWAY & FINCH", .15, 10.4, -.24, gap=" ")
    for sg, n in ((1, "right"), (-1, "left")):
        w = C.Sail(WING if sg > 0 else mirror(WING), hull=HULL)
        w.build(ship, n, WFLAPS, WPANELS, regs["wingup"].uv, regs["winglow"].uv, side=n)
        f = C.Sail(FIN if sg > 0 else mirror(FIN), (sg, 0, 0), meet=HULL)
        f.build(ship, "fin_"+n, FFLAPS, FPANELS, regs["finup"].uv, regs["finlow"].uv, group="rudder", side=n)
        tip = WING[-1][0]
        C.nav(ship, f"light_nav_{n}", (sg*tip[0], tip[1]-.6, tip[2]+.01), (sg, 0, 0), "lightgreen" if sg > 0 else "lightred", "#54F08A" if sg > 0 else "#FF3A26", .05)
        C.dock_ring(ship, HULL, 11.6, Q(11.6, 1.35, sg < 0), .6)
        ship.shape(f"wing_{n}", [(sg*p[0], p[1], p[2]+d) for l, t_, k in (WING[0], WING[2], WING[4]) for p in (l, t_) for d in (-k/2, k/2)])
    C.nav(ship, "light_nav_top", (0, Y(18), HULL.params(18)[2]), (0, 0, 1), "light", "#FFF4E0", .06)
    C.jets(ship, HULL, [(f"{a}_{b}", s, v) for a, s in (("fore", 37.6), ("aft", 5.2)) for b, v in
                        (("right", .2), ("left", .8), ("down_right", .09), ("down_left", .91))]+[("aft_up_right", 5.2, .37), ("aft_up_left", 5.2, .63)], .05)
    ship.shape("hull", [HULL.point(s, v) for s in (2, 8, 20, 30, 38, 42.9) for v in (.02, .13, .25, .38, .5, .62, .75, .87)])


def lower(ship):
    C.salon(ship, HULL, "works", "Works", 11.75, 15.0, LOW, LOWTOP, 0, PORTS[:2], floor="deck", low="walnut")
    C.divider(ship, HULL, 11.75, LOW, LOWTOP, dado=.95)
    for kind, s, sg in (("reactor", 12.55, 1), ("drive", 12.55, -1), ("engines", 13.45, 1), ("tanks", 13.45, -1), ("cooler", 14.35, 1), ("shield", 14.35, -1)):
        C.bay(ship, kind, sg*(HULL.half_width(s-.4, LOW+.1, .14)-.30), Y(s), LOW, 90*sg, .88, 1.55, .58)
    C.console(ship, "engineer", 0, Y(12.74), LOW, .9, .76, 2, .4, 58)
    C.put(ship, C.stool(h=.50), 0, Y(12.05), LOW)
    ship.seat("seat_engineer", (0, Y(12.05), LOW+.51), (0, Y(12.1), LOW+1.24), "engineer")
    wall_kit(ship, 1.25, 14.95, LOW, 180)
    C.salon(ship, HULL, "hold", "Hold", 15.0, 19.9, LOW, LOWTOP, 0, [p for p in PORTS if 15 < p[0] < 19.5], floor="deck", low="slats", beams=False)
    C.divider(ship, HULL, 15.0, LOW, LOWTOP, [dict(name="door_works", u=0, w=1.0, h=2.0, joins=("works", "hold"), airtight=True)], dado=.95)
    for k in range(3):
        for sg in (-1, 1):
            x, s = sg*1.55, 15.85+k*1.35
            ship.inside.join(P.crate_place(mat=C.BRASS).at(x, Y(s), LOW))
            ship.crate_slot((x, Y(s), LOW))
    wall_kit(ship, 1.0, 19.85, LOW, 180)
    # two guest cabins off a passage, each with its own wash corner
    C.salon(ship, HULL, "passage", "Passage", 19.9, 23.9, LOW, LOWTOP, 0, [p for p in PORTS if 19.9 < p[0] < 23.5], record=False, beams=False)
    ship.room("passage", "Passage", (-.65, Y(19.9), LOW), (.65, Y(23.9), LOWTOP), 0)
    C.divider(ship, HULL, 19.9, LOW, LOWTOP, [dict(name="door_hold", u=0, w=1.0, h=2.0, joins=("hold", "passage"), airtight=True)], dado=.95)
    C.put(ship, C.rug(.8, 3.4, .1), 0, Y(21.9), LOW+.001)
    for sg, n in ((1, "right"), (-1, "left")):
        C.divider(ship, HULL, sg*.7, LOW, LOWTOP, [dict(name=f"door_cabin_{n}", u=23.2, w=.86, h=2.0, joins=(f"cabin_{n}", "passage"), slide=-1)], True, (19.95, 23.85), dado=.95)
        a, b = sorted((sg*.75, sg*2.9))
        ship.room(f"cabin_{n}", "Guest cabin", (a, Y(19.95), LOW), (b, Y(23.85), LOWTOP), 0)
        C.put(ship, C.bed(1.1, 1.95), sg*2.06, Y(21.03), LOW, 0, (1.17, 2.0, .5))
        C.put(ship, C.wardrobe(.8, 1.95, .42), sg*.97, Y(22.25), LOW, -90*sg, (.8, .46, 1.95))
        C.put(ship, C.basin(.66), sg*2.24, Y(22.42), LOW, 90*sg, (.66, .44, .84))
        span = (1.72, 3.2) if sg > 0 else (-3.2, -1.72)
        ship.inside.join(P.box(.04, .84, LOWTOP-LOW, "walnut", .004, (sg*2.485, Y(22.42), (LOW+LOWTOP)/2)))
        C.divider(ship, HULL, 22.85, LOW, LOWTOP, span=span, thick=.06)
        C.divider(ship, HULL, sg*1.72, LOW, LOWTOP, [dict(name="arch", u=23.40, w=.72, h=2.0, leaf=False, joins=())], True, (22.82, 23.85), thick=.06)
        C.wall_end(ship, sg*1.72, Y(22.815), LOW, LOWTOP, .068, .02)
        C.light(ship, f"light_wash_{n}", sg*2.2, Y(23.3), LOWTOP, .3, 2.5)
        C.portiere(ship, sg*1.72, Y(23.40), LOW, 90*sg, .72, 2.0)
        C.put(ship, C.toilet(), sg*2.14, Y(23.40), LOW, 90*sg, (.46, .8, .85))
        C.put(ship, C.rug(.72, 1.0, .1), sg*1.22, Y(23.2), LOW+.001)
        if fine():
            for x, s, turn in ((1.25, 19.95, 0), (.75, 21.0, -90)):
                ship.inside.join(C.sconce().turned("z", turn*sg).at(sg*x, Y(s), LOW+1.5))
            ship.inside.join(C.sconce().turned("z", 90*sg).at(sg*.65, Y(20.4), LOW+1.55))
        C.picture(ship, sg*.65, Y(21.5), LOW+1.5, 90*sg, .75, .5, 20+sg)
        C.picture(ship, sg*2.0, Y(19.95), LOW+1.5, 0, .7, .42, 30+sg)
        C.light(ship, f"light_cabin_{n}", sg*1.35, Y(22.0), LOWTOP, .5, 4)
    # lobby with the boarding stair and the way up
    C.salon(ship, HULL, "lobby", "Lobby", 23.9, 28.5, LOW, LOWTOP, 0, [p for p in PORTS if 23.9 < p[0] < 28], [ship.stair], ceil_hole=WELL, beams=False)
    C.divider(ship, HULL, 23.9, LOW, LOWTOP, [dict(name="door_passage", u=0, w=1.0, h=2.0, joins=("passage", "lobby"))], dado=.95)
    C.stairs(ship, -1.8, Y(24.80), LOW, MAIN-LOW, 3.05, .95)
    C.well(ship, HULL, WELL, LOWTOP, MAIN)
    C.put(ship, C.rug(1.5, 3.2), .55, Y(26.0), LOW+.001)
    C.put(ship, C.sofa(1.5), 1.98, Y(27.04), LOW, 90, (1.5, .78, .8))
    for sg in (1, -1) if fine() else ():                             # boxes over the lift rockets, where they come up behind the wall
        ship.inside.join(P.box(.40, .94, .20, "walnut", .008, (sg*2.42, Y(28.24), LOW+.10))).join(P.box(.42, .96, .022, "walnut", .008, (sg*2.42, Y(28.24), LOW+.21)))
    C.put(ship, C.plant(.7), -1.0, Y(28.05), LOW, 140, (.34, .34, .6))
    C.put(ship, C.sideboard(.8, .80, .34), 1.0, Y(28.24), LOW, 180, (.8, .36, .8))
    C.put(ship, C.lamp(.38, .13), 1.22, Y(28.24), LOW+.80)
    C.picture(ship, .92, Y(28.45), -.55, 180, .8, .5, 3)
    wall_kit(ship, 1.0, 23.95, LOW, 0)
    if fine():
        for x, s, turn in ((-1.0, 23.95, 0), (-1.75, 28.45, 180)):
            ship.inside.join(C.sconce().turned("z", turn).at(x, Y(s), LOW+1.55))
    ship.term("term_door", (2.35, Y(24.3), -1.0), "door", (-1, 0, 0))
    C.salon(ship, HULL, "stores", "Stores", 28.5, 30.9, LOW, LOWTOP, 0, [p for p in PORTS if p[0] > 28.5 and p[1] < 30.8], beams=False)
    C.divider(ship, HULL, 28.5, LOW, LOWTOP, [dict(name="door_stores", u=-.1, w=.9, h=2.0, joins=("lobby", "stores"))], dado=.95)
    C.divider(ship, HULL, 30.9, LOW, LOWTOP, dado=.95)
    C.bay(ship, "air", 1.95, Y(29.7), LOW, 90, .9, 1.55, .58)
    C.bay(ship, "scanner", -1.95, Y(29.7), LOW, -90, .9, 1.55, .58)
    C.put(ship, C.sideboard(1.5, .62, .40), 0, Y(30.63), LOW, 180, (1.5, .42, .62))
    ship.inside.join(C.shelf(1.5, 2, 9).moved(chain(T(0, Y(30.85), LOW+1.0), rot("z", 180))))
    for n, s, x in (("works", 13.5, 0), ("hold", 17.6, 0), ("passage", 21.9, 0), ("lobby", 26.4, .6), ("stores", 29.7, 0)):
        C.light(ship, f"light_{n}", x, Y(s), LOWTOP, .95, 6)


def wall_kit(ship, x, s, z, turn):
    """Extinguisher on a wall across the ship."""
    if fine():
        ship.inside.join(C.extinguisher().turned("z", turn).at(x, Y(s), z+.40))


def upper(ship):
    ins = ship.inside
    C.divider(ship, HULL, 13.6, MAIN, TOP, inset=.1)
    drop = lambda s0, s1, sides: C.curtains(ship, HULL, [w for w in WINDOWS if s0 < w[0] and w[1] < s1], MAIN+.05, 2.04, .14, .24, sides)
    # owner's suite, with a bathroom walled off in its port fore corner
    C.salon(ship, HULL, "suite", "Owner's suite", 13.6, 19.0, MAIN, TOP, 1, [w for w in WINDOWS if w[1] < 19], beams=False)
    C.put(ship, C.rug(2.6, 3.0), .2, Y(15.15), MAIN+.001)
    C.put(ship, C.bed(1.8, 2.05), 0, Y(14.8), MAIN, 0, (1.87, 2.1, .5))
    for sg in (-1, 1):
        C.put(ship, C.table(.24, .5), sg*1.30, Y(13.98), MAIN, 0, (.4, .4, .5))
        C.put(ship, C.lamp(), sg*1.30, Y(13.98), MAIN+.5)
    C.picture(ship, 0, Y(13.65), MAIN+1.62, 0, 1.3, .62, 7)
    C.put(ship, C.wardrobe(1.5, 2.05, .5), 1.55, Y(18.69), MAIN, 180, (1.5, .5, 2.05))
    C.put(ship, C.armchair(), 2.2, Y(16.9), MAIN, 90, (.74, .70, .8))
    C.put(ship, C.table(.24, .5), 2.42, Y(16.15), MAIN, 0, (.4, .4, .5))
    C.put(ship, C.lamp(), 2.42, Y(16.15), MAIN+.5)
    C.put(ship, C.dresser(1.0, .82, .42, 3), -2.35, Y(15.7), MAIN, -90, (1.0, .44, .82))
    C.divider(ship, HULL, 16.465, MAIN, TOP, span=(-3.3, -.85), thick=.08)
    C.divider(ship, HULL, -.85, MAIN, TOP, [dict(name="arch", u=17.75, w=.85, h=2.08, leaf=False, joins=())], True, (16.43, 18.95), thick=.08)
    C.wall_end(ship, -.85, Y(16.42), MAIN, TOP, .088, .02)
    C.light(ship, "light_bath", -1.75, Y(17.8), TOP, .6, 4)
    C.portiere(ship, -.85, Y(17.75), MAIN, -90, .85, 2.08)
    C.put(ship, C.basin(.9), -1.42, Y(18.70), MAIN, 180, (.9, .46, .9))
    C.put(ship, C.toilet(), -2.30, Y(18.56), MAIN, 180, (.46, .8, .85))
    C.put(ship, C.shower(.85), -2.08, Y(16.94), MAIN, 0)
    ship.solid((-1.68, Y(16.94), MAIN+1.0), (.04, .85, 2.0), kind="furniture")
    C.put(ship, C.halo(.5), 0, Y(17.2), TOP)
    drop(13.7, 16.4, (-1,))
    drop(13.7, 19, (1,))
    if fine():
        for w in WINDOWS[2:4]:
            C.blind(ship, HULL, w, .14, .75, -1)
        ins.join(C.towel(.4, .6).turned("z", 0).at(-1.25, Y(16.505), MAIN+1.35))
        ins.join(C.sconce().turned("z", 90).at(-.89, Y(16.85), MAIN+1.65)).join(C.sconce().turned("z", -90).at(-.81, Y(18.55), MAIN+1.65))
    # dining room
    C.salon(ship, HULL, "dining", "Dining room", 19.0, 24.09, MAIN, TOP, 1, [w for w in WINDOWS if 19 < w[0] and w[1] < 24], beams=False)
    C.divider(ship, HULL, 19.0, MAIN, TOP, [dict(name="door_suite", u=0, w=1.0, h=2.08, joins=("suite", "dining"))])
    C.put(ship, C.rug(2.6, 4.0), 0, Y(21.7), MAIN+.001)
    C.dining(ship, 0, Y(21.7), MAIN, 2.9, 1.1, 4)
    C.put(ship, C.halo(.7), 0, Y(21.7), TOP)
    for sg in (-1, 1):
        C.put(ship, C.sideboard(1.3, .85), sg*1.6, Y(19.32), MAIN, 0, (1.3, .46, .85))
        C.put(ship, C.lamp(), sg*1.95, Y(19.32), MAIN+.85)
        C.put(ship, C.tray(), sg*1.35, Y(19.34), MAIN+.85)
        C.picture(ship, sg*1.5, Y(19.05), MAIN+1.62, 0, 1.1, .6, 12+sg)
        C.picture(ship, sg*1.65, Y(24.04), MAIN+1.5, 180, 1.0, .7, 15+sg)
    drop(19.0, 24.05, (1, -1))
    # gallery: bar, galley and the head of the stairs
    C.salon(ship, HULL, "gallery", "Gallery", 24.09, 29.35, MAIN, TOP, 1, [w for w in WINDOWS if w[0] > 24.05], floor_hole=WELL, beams=False)
    C.divider(ship, HULL, 24.09, MAIN, TOP, [dict(name="door_dining", u=0, w=1.2, h=2.08, joins=("dining", "gallery"))])
    C.rail(ship, [(-2.4, Y(24.60)), (-1.2, Y(24.60)), (-1.2, Y(27.85))], MAIN)
    C.put(ship, C.bar(2.4), 1.35, Y(26.1), MAIN, 90, (2.4, .6, 1.1))
    C.put(ship, C.sideboard(2.4, .47, .4), 2.72, Y(26.1), MAIN, 90, (2.4, .42, .47))     # under the window sills
    if fine():
        ins.join(C.bottles(16, 6, 2.1).turned("z", 90).at(2.76, Y(26.1), MAIN+.47))
        for w in [w for w in WINDOWS if w[0] > 24.05]:
            C.blind(ship, HULL, w, .14, .42, 1)
        for x in (1.0, -1.0):
            ins.join(C.sconce().at(x, Y(24.14), MAIN+1.65))
    wall_kit(ship, 1.75, 24.14, MAIN, 0)
    drop(24.05, 29.3, (-1,))
    for k in range(3):
        C.put(ship, C.stool(), .62, Y(25.4+k*.72), MAIN, 0, (.3, .3, .74))
    C.put(ship, C.halo(.5), 0, Y(28.4), TOP)
    # saloon in the glass, and the helm in front of it
    C.salon(ship, HULL, "saloon", "Saloon", G0, 34.6, MAIN, TOP, 1, (), inset=.12, wide=2.71, sides=(), light=False, beams=False, ceil="skip")
    C.salon(ship, HULL, "helm", "Helm", 34.6, 38.0, MAIN, TOP, 1, (), inset=.12, sides=(), light=False, beams=False, ceil="skip")
    C.side_solids(ship, HULL, G0, 38.0, MAIN, TOP, .12, piece=.7)
    C.divider(ship, HULL, G0, MAIN, TOP, [dict(name="arch", u=0, w=2.0, h=2.2, leaf=False, joins=())], inset=.07)
    C.divider(ship, HULL, G0, TOP, NOSE.roof(G0), inset=.07, solid=False, skirt=False)      # the bulkhead goes on up to the roof of the nose
    C.put(ship, C.rug(3.9, 4.0, .22), 0, Y(31.9), MAIN+.001)
    C.put(ship, C.ring_sofa(1.55, 285, 435), .15, Y(31.9), MAIN)
    C.solid_arc(ship, .15, Y(31.9), MAIN, 1.6, 285, 435)
    C.put(ship, C.table(.55, .42, C.MARBLE), .35, Y(31.9), MAIN, 0, (.8, .8, .42))
    C.put(ship, C.lamp(), .50, Y(32.12), MAIN+.42)
    C.put(ship, C.tray(), .30, Y(31.72), MAIN+.42)
    C.put(ship, C.armchair(), -1.9, Y(31.0), MAIN, -60, (.74, .70, .8))
    C.put(ship, C.armchair(), -1.95, Y(32.9), MAIN, -115, (.74, .70, .8))
    C.put(ship, C.table(.25, .5), -2.35, Y(31.8), MAIN, 0, (.4, .4, .5))
    C.put(ship, C.lamp(), -2.35, Y(31.8), MAIN+.5)
    for sg in (-1, 1):
        C.put(ship, C.plant(.9), sg*2.25, Y(30.15), MAIN, 170 if sg < 0 else 40, (.36, .36, .7))
        C.rail(ship, [(sg*.75, Y(34.6)), (sg*2.35, Y(34.6))], MAIN, .9)
        if fine():
            ins.join(C.sconce().at(sg*1.35, Y(G0+.05), MAIN+1.65))
    C.put(ship, C.halo(.9), 0, Y(31.9), NOSE.roof(31.9)+.02)
    for x, n, role in ((-.55, "seat_pilot", "pilot"), (.55, "seat_scanner", "scanner")):
        C.put(ship, C.seat(), x, Y(35.9), MAIN, 0, (.52, .5, .55))
        ship.seat(n, (x, Y(35.9), MAIN+.52), (x, Y(35.97), MAIN+1.24), role)
    C.console(ship, "helm", 0, Y(36.85), MAIN, 2.0, .62, 4, .42, 55)
    C.desk_light(ship, "light_helm_desk", 0, Y(36.85), MAIN, 2.0, .42, .62, 4, 1.3, 3)
    C.yoke(ship, -.55, Y(36.62), MAIN+.64)
    ship.solid((0, Y(37.4), 1.2), (4, .1, 2.0))
    for n, s, x, z in (("suite", 16.1, 0, TOP), ("dining", 19.7, 0, TOP), ("dining_2", 23.4, 0, TOP), ("gallery", 26.2, 0, TOP), ("gallery_2", 29.0, 0, TOP)):
        C.light(ship, f"light_{n}", x, Y(s), z, 1.3, 7)
    ship.lamp("light_saloon", (0, Y(31.9), TOP-.35), "#FFD9A8", 1.0, 8)
    ship.lamp("light_helm", (0, Y(35.3), TOP-.3), "#FFD9A8", 1.0, 6)
    ship.mark("cam_belly", tuple(HULL.point(36.5, 0, .06)))     # the long nose hides the ground from the helm


def build():
    C.set_soft(2)
    set_round(.7)
    ship = Ship("evensong", "Calloway & Finch", LENGTH, GROUND, flies=("wings", "vtol"))
    ship.atlas, hull, regs = paint()
    ship.stair = C.airstair(ship, HULL, "door_entry", *DOOR, LOW, -.08, "lobby", hull.uv, 2, slope=37, inset=.14, seconds=5, belly=BELLY)
    ship.lift_bays = []
    outside(ship, hull.uv, regs)
    C.set_soft(1)
    lower(ship)
    C.set_soft(2)
    upper(ship)
    for h in ship.lift_bays if fine() else ():
        C.box_in(ship, HULL, h, .18)
    x, _, z = HULL.point(26.15, HULL.q_at(26.15, -2.3))
    F.door_button(ship, "door_entry", (x-.10, Y(26.15), GROUND+1.62), (1, 0, 0), C.IVORY, .04)
    C.hood_strip(ship, x-.10, Y(26.15), GROUND+1.62)
    if fine():                                                       # the box hangs under the turn of the hull on two brass stays
        for d in (-.07, .07):
            ship.outside.join(C.pipe([(x-.19, Y(26.15)+d, GROUND+1.82), (x-.19, Y(26.15)+d, z+.10)], .014, C.BRASS, ends=(True, False)))
    guns.turret(ship, "turret_1", (0, 2.15), "Fine Line", 5, "Calloway")
    for p in ship.parts:                                             # stands at the same height in every model of the ship
        if p.name.startswith("turret_1"):
            up = round(p.pivot[2], 2)-p.pivot[2]
            p.pivot = (*p.pivot[:2], p.pivot[2]+up)
    for t in ship.data["turrets"]:
        t["pivot"][1] = round(t["pivot"][1]+up, 4)
    return C.finish(ship)
