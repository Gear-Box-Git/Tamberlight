"""Calloway & Finch Linnet, 15 m tourer for two and their luggage. Sizes, feet and lift engines follow data/ships/linnet.ron."""
import functools
import numpy as np
from shipkit import Atlas, Hull, Ship, T, chain, detail, fine, fittings as F, prims as P, rooms, rot
from linnet import calloway as C

LENGTH, ORIGIN, GROUND = 15.0, 7.0, -2.088
FLOOR, CEIL, BELT = -.78, 1.30, -.22
HULL = Hull([(.7, .46, -.22, .74, .26, 2, 2), (2.4, .90, -.80, 1.14, .12, 2.1, 2.3), (4.5, 1.2, -1.18, 1.46, .02, 2.3, 2.8),
             (7, 1.32, -1.29, 1.56, 0, 2.4, 3), (9.5, 1.30, -1.28, 1.53, -.05, 2.4, 3), (12, 1.12, -1.14, 1.22, -.18, 2.2, 2.6),
             (14, .74, -.88, .42, -.34, 2.1, 2.2), (15, .42, -.66, -.06, -.4, 2, 2)], ORIGIN, round_nose=1.3)
Y = lambda s: s-ORIGIN
Q = HULL.q_at
WQ = (Q(6.8, .02), Q(6.8, 1.02))
WINDOWS = [(5.42+k*.95, 6.12+k*.95, *WQ) for k in range(3)]
PORTS = [(3.62+k*.55, 3.92+k*.55, Q(3.9, .42), Q(3.9, .42)+.3/HULL.perimeter(3.9)) for k in range(2)]
DOOR = (8.55, 9.45)
BELLY = -1.02
GLASS0, GLASS1, QTOP = 9.75, 12.7, Q(9.75, 1.12)
NOSE = C.Nose(HULL, GLASS0, GLASS1, BELT, QTOP, tidy=True)

WING = [((1.15, Y(8.35), -.62), (.85, Y(1.9), -.60), .30), ((1.7, Y(7.3), -.60), (1.7, Y(2.05), -.66), .26),
        ((3.4, Y(5.75), -.50), (3.4, Y(2.05), -.54), .17), ((5.6, Y(3.9), -.32), (5.6, Y(1.75), -.35), .09), ((7.5, Y(1.9), -.02), (7.5, Y(1.25), -.03), .03)]
FIN = [((.34, Y(3.5), .78), (.20, Y(1.05), .55), .14), ((.78, Y(2.35), 1.35), (.78, Y(.75), 1.30), .09), ((1.22, Y(1.25), 2.0), (1.22, Y(.45), 2.0), .03)]
WFLAPS, WPANELS = [(.20, .50), (.54, .86)], [(.17, .42, .14, .68), (.47, .74, .16, .66)]
FFLAPS, FPANELS = [(.30, .82)], [(.36, .80, .16, .68)]


def mirror(rows):
    return [((-l[0], *l[1:]), (-t[0], *t[1:]), k) for l, t, k in rows]


@functools.cache
def paint():
    at = Atlas(4096, 2048, C.IVORY_C, .28, seed=15)
    at.px_per_m = 180
    hull = at.region(2700, 1500, (0, 15), (0, 1))
    C.paint_hull(hull, HULL, [2.4, 4.9, 8.4, 9.75, 11.6])
    regs = {}
    for name, rows, up in (("wing", WING, (0, 0, 1)), ("fin", FIN, (1, 0, 0))):
        s = C.Sail(rows, up)
        for side in ("up", "low"):
            regs[name+side] = at.region(1300 if name == "wing" else 560, 480, (0, s.span), (0, 1))
        C.paint_sail(regs[name+"up"], regs[name+"low"], s, WPANELS if name == "wing" else FPANELS, flaps=WFLAPS if name == "wing" else FFLAPS)
    return at, hull, regs


def outside(ship, uv, regs):
    out = ship.outside
    holes = [ship.stair]
    ps = lambda h: (h[0], h[1], 1-h[3], 1-h[2])
    for w in WINDOWS+PORTS:
        for h in (w, ps(w)):
            C.window(ship, HULL, h, uv, .3 if w in WINDOWS else .2, .05 if w in WINDOWS else .03, .11, lap=True)
            holes.append(h)
    # legs: one under the nose, two that splay from the wing roots
    qn = .30/HULL.perimeter(10.6)
    for k, h in enumerate(((10.35, 11.75, 0, qn), (10.35, 11.75, 1-qn, 1))):
        C.belly_hole(ship, HULL, f"gear_door_nose_{k+1}", *h, uv, "gear", .36, belly=BELLY)
        holes.append(h)
    C.bay_box(ship, HULL, 10.35, 11.75, qn, .36)                     # its top stays under the floor of the helm
    C.leg(ship, "gear_nose", (0, 4.65, -.92), (0, 4.65, GROUND), .19, .13, .045, (0, -1, -.10))
    for sg, n in ((1, "right"), (-1, "left")):
        q0, q1 = .052, .118
        h = (2.12, 3.80, q0, q1) if sg > 0 else (2.12, 3.80, 1-q1, 1-q0)
        C.belly_hole(ship, HULL, f"gear_door_{n}", *h, uv, "gear", .49, outer=False, belly=BELLY)
        holes.append(h)
        C.leg(ship, f"gear_{n}", (sg*.52, -3.3, -.74), (sg*1.176, -3.3, GROUND), .2, .14, .045, (-.13*sg, -1, .28))
    # four lift rockets under flush covers
    for i, (x, y) in enumerate(((1.008, 2.7), (-1.008, 2.7), (.925, -2.7), (-.925, -2.7))):              # the aft pair a little further in than in the data, clear of the wing roots
        h = C.lift_engine(ship, HULL, i+1, x, y, -.99, .15, uv, 1.2, length=.13)
        C.belly_hole(ship, HULL, f"hatch_lift_{i+1}", *h, uv, "lift", .16, 150, 0, 1, outer=False, belly=BELLY)
        ship.lift_bays.append(h)
        holes.append(h)
    C.main_engine(ship, 1, 0, Y(0), .26, .46, .95)
    step = (.24, .6, 1.5)[detail()]
    sl = HULL.lines(step, sorted({e for h in holes for e in h[:2] if e < GLASS0}), HULL.s0, GLASS0)
    b, t = NOSE.belt(GLASS0), QTOP
    ql = HULL.qlines((64, 28, 14)[detail()], sorted({round(e, 6) for h in holes for e in h[2:]}|{b, t, 1-b, 1-t, .5}))
    out.join(C.tiled(HULL.skin(sl, ql, "paint", uv, [(h[0], min(h[1], GLASS0), *h[2:]) for h in holes if h[0] < GLASS0]), HULL, BELLY))
    tail = [HULL.point(.7, q)[::2] for q in ql[:-1]]
    out.join(P.slab(tail, 0, .02, C.COPPER).moved(chain(T(0, Y(.7), 0), rot("x", 90))))
    nose_skin(ship, uv, holes)
    C.trim(ship, HULL, BELT, BELLY, .95, GLASS0, 1.0, holes, .014)
    C.stripe(ship, HULL, BELT-.045, .006, C.COPPER, GLASS0, 14.5, holes)
    C.lettering(ship, HULL, "LINNET", .13, 11.35, -.44, gap="  ")
    C.lettering(ship, HULL, "CALLOWAY & FINCH", .055, 3.3, .02, gap=" ")
    for sg, n in ((1, "right"), (-1, "left")):
        w = C.Sail(WING if sg > 0 else mirror(WING), hull=HULL)
        w.build(ship, n, WFLAPS, WPANELS, regs["wingup"].uv, regs["winglow"].uv, side=n)
        if sg > 0:
            C.root_fillet(ship, HULL, w, (2.12, 3.80, .052, .118), uv)
        f = C.Sail(FIN if sg > 0 else mirror(FIN), (sg, 0, 0), meet=HULL)
        f.build(ship, "fin_"+n, FFLAPS, FPANELS, regs["finup"].uv, regs["finlow"].uv, group="rudder", side=n)
        tip, ftip = WING[-1][0], FIN[-1][0]
        C.nav(ship, f"light_nav_{n}", (sg*tip[0], tip[1]-.3, tip[2]+.01), (sg, 0, 0), "lightgreen" if sg > 0 else "lightred", "#54F08A" if sg > 0 else "#FF3A26", .03)
    C.nav(ship, "light_nav_tail", (0, Y(1.6), HULL.params(1.6)[2]), (0, 0, 1), "light", "#FFF4E0", .03)
    C.jets(ship, HULL, [(f"{a}_{b}", s, v) for a, s in (("fore", 13.4), ("aft", 1.6)) for b, v in
                        (("right", .2), ("left", .8), ("up_right", .46 if s < 9 else .13), ("up_left", .54 if s < 9 else .87))], .022)
    ship.shape("hull", [HULL.point(s, v) for s in (.7, 3, 7, 11, 13.5, 15) for v in (.02, .13, .25, .38, .5, .62, .75, .87)])
    for sg, n in ((1, "right"), (-1, "left")):
        ship.shape(f"wing_{n}", [(sg*p[0], p[1], p[2]+d) for l, t_, k in (WING[0], WING[2], WING[4]) for p in (l, t_) for d in (-k/2, k/2)])


def nose_skin(ship, uv, holes):
    """The glazed nose, with the nose leg's doors cut from the ivory below the belt."""
    mine = [h for h in holes if h[1] > GLASS0]
    NOSE.build(ship, uv, (.22, .5, 1.2)[detail()], (10.5, 11.25, 12.0, 12.75, 13.4, 14.0), 2, .014, floor=FLOOR, inset=.09, cut=mine, belly=BELLY)


def inside(ship):
    ins = ship.inside
    # works: all the machinery in one bay you can stand in
    C.salon(ship, HULL, "works", "Works bay", 3.05, 4.95, FLOOR, CEIL-.02, 0, PORTS, inset=.11, floor="deck", low="walnut", dado=.1, beams=False)
    C.divider(ship, HULL, 3.05, FLOOR, CEIL-.02)
    bench, x0, s0, s1 = FLOOR+.445, .23, 3.10, 3.82                      # the legs fold up past the floor here, so the last pair stands on lockers over them
    for sg in (-1, 1):
        a, b = sorted((sg*x0, sg*1.2))
        C.clear(ins, a, b, Y(2.9), Y(s1), bench-.03)
        ins.join(rooms.floor(HULL, s0-.01, s1, bench, .08, "walnut", xs=(a, b)))
        x1 = C.wall_x(HULL, s1, FLOOR+.1, .11)
        ins.join(P.box(.02, s1-s0+.01, .435, "walnut", .004, (sg*(x0+.01), Y((s0+s1)/2), bench-.2275))).join(P.box(x1-x0, .02, .435, "walnut", .004, (sg*(x0+x1)/2, Y(s1)-.01, bench-.2275)))
        ins.join(P.box(.035, s1-s0+.02, .022, "walnut", .008, (sg*(x0+.006), Y((s0+s1)/2)+.01, bench-.004))).join(P.box(x1-x0, .035, .022, "walnut", .008, (sg*(x0+x1)/2, Y(s1)-.006, bench-.004)))
        ship.solid((sg*(x0+x1)/2, Y((s0+s1)/2), FLOOR+.2225), (x1-x0, s1-s0, .445), kind="furniture")
    for kind, s, sg in (("reactor", 4.65, 1), ("cooler", 4.65, -1), ("shield", 4.10, 1), ("drive", 4.10, -1)):
        C.bay(ship, kind, sg*(HULL.half_width(s-.2, FLOOR+.2, .13)-.17), Y(s), FLOOR, 90*sg, .54, 1.12, .34)
    for kind, sg in (("engines", 1), ("tanks", -1)):
        C.bay(ship, kind, sg*(HULL.half_width(3.19, bench+.02, .13)-.13), Y(3.46), bench, 90*sg, .54, .74, .26)
    # cabin: berth, galley, wash corner and the stair door
    C.salon(ship, HULL, "cabin", "Cabin", 5.05, 9.7, FLOOR, CEIL, 0, WINDOWS, [ship.stair], .11, beams=True)
    C.divider(ship, HULL, 5.0, FLOOR, CEIL, [dict(name="door_works", u=0, two=True, w=.82, h=1.97, joins=("works", "cabin"))])
    C.put(ship, C.rug(.95, 3.0), .05, Y(7.2), FLOOR+.001)
    C.put(ship, C.bed(.74, 1.9), -.68, Y(6.15), FLOOR, 0, (.84, 1.96, .5))
    C.put(ship, C.galley(1.15, False), .80, Y(7.72), FLOOR, 90, (1.15, .55, .92))
    C.put(ship, C.basin(.56, False), .82, Y(6.75), FLOOR, 90, (.56, .4, .84))
    C.put(ship, C.dresser(.66, .78, .36), .86, Y(5.50), FLOOR, 90, (.66, .38, .78))
    C.put(ship, C.armchair(), -.66, Y(7.8), FLOOR, -90, (.74, .70, .8))
    C.put(ship, C.table(.2, .5), -.82, Y(8.5), FLOOR, 0, (.36, .36, .5))
    C.put(ship, C.lamp(.34, .11), -.82, Y(8.5), FLOOR+.5)
    C.bay(ship, "air", -.86, Y(9.08), FLOOR, -90, .5, 1.12, .30)
    C.curtains(ship, HULL, WINDOWS, -.03, 1.01, .11, .13, (-1,), (False, True))
    if fine():
        for w in WINDOWS:
            C.blind(ship, HULL, w, .11)
        ins.join(C.extinguisher().turned("z", -90).at(-HULL.half_width(9.52, FLOOR+.4, .115), Y(9.52), FLOOR+.28))
        ins.join(C.lamp(.30, .09).at(.90, Y(5.32), FLOOR+.78))
    # helm: two seats in the glass
    C.salon(ship, HULL, "helm", "Helm", 9.7, 13.0, FLOOR, CEIL, 0, (), inset=.09, sides=(), light=False, beams=False, ceil="skip")
    C.side_solids(ship, HULL, 9.7, 13.0, FLOOR, CEIL, .09, piece=.7)
    C.divider(ship, HULL, 9.7, FLOOR, CEIL, [dict(name="arch", u=0, w=1.05, h=1.99, leaf=False, joins=())], inset=.125)
    C.divider(ship, HULL, 9.7, CEIL, NOSE.roof(9.75, .09), inset=.125, solid=False, skirt=False)      # the bulkhead goes on up to the roof of the nose
    for x, n, role in ((-.42, "seat_pilot", "pilot"), (.42, "seat_guest", "crew")):
        C.put(ship, C.seat(), x, Y(10.95), FLOOR, 0, (.5, .5, .55))
        ship.seat(n, (x, Y(10.95), FLOOR+.52), (x, Y(11.02), FLOOR+1.29), role)
    C.console(ship, "helm", 0, Y(11.95), FLOOR, 1.32, .66, 3, .36, 58)
    C.desk_light(ship, "light_helm_desk", 0, Y(11.95), FLOOR, 1.32, .36, .66, 3, 1.2, 2.6)
    C.yoke(ship, -.42, Y(11.72), FLOOR+.68)
    ship.solid((0, Y(12.3), .3), (2.2, .1, 2.0))
    C.bay(ship, "scanner", .72, Y(9.98), FLOOR, 90, .42, .62, .26)
    C.put(ship, C.rug(.5, .9, .08), 0, Y(10.4), FLOOR+.001)
    ship.term("term_door", (.98, Y(8.42), .25), "door", (-1, 0, 0))
    ship.crate_slot((.1, Y(9.0), FLOOR), .6)
    for n, x, s, e in (("light_works", 0, 4.0, .5), ("light_cabin_1", 0, 6.0, .55), ("light_cabin_2", 0, 8.0, .55), ("light_helm", 0, 10.1, .8)):
        C.light(ship, n, x, Y(s), CEIL, e, 4)


def build():
    C.set_soft(2)
    ship = Ship("linnet", "Calloway & Finch", LENGTH, GROUND, flies=("wings", "vtol"))
    ship.atlas, hull, regs = paint()
    ship.stair = C.airstair(ship, HULL, "door_entry", *DOOR, FLOOR, 1.18, "cabin", hull.uv, inset=.11, belly=BELLY, belt=BELT, line=.014)
    ship.lift_bays = []
    outside(ship, hull.uv, regs)
    inside(ship)
    for h in ship.lift_bays if fine() else ():
        C.box_in(ship, HULL, h, .16)
    x, _, z = HULL.point(9.62, Q(9.62, -.42))
    F.door_button(ship, "door_entry", (x+.12, Y(9.62), -.50), (1, 0, 0), C.IVORY, .10)
    C.hood_strip(ship, x+.12, Y(9.62), -.50)
    return C.finish(ship)
