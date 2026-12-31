"""Patchwork Union Stray "Small Thanks", 10 m tow boat.

A lifeboat's cabin slung between two engines that never met before, a wall of tyres on the nose for
shoving, and a tow boom on the back. No wings: it stands on four lift engines and pays for it in fuel.
Sizes, feet and engines follow data/ships/stray.ron.
"""
import functools
import numpy as np
from shipkit import Atlas, Hull, Mesh, Ship, T, chain, detail, fine, prims as P, rooms, rot
from shipkit.mats import BLACK, COPPER, DARK, GREY, RED, STEEL, YELLOW, pal
from . import patchwork as W

LENGTH, ORIGIN, GROUND = 10.0, 5.0, -2.7
FLOOR, CEIL = -1.0, 1.18
y = lambda s: s-ORIGIN

HULL = Hull([(1.2, 1.36, -1.22, 1.30, 0, 4, 6), (2.0, 1.5, -1.36, 1.5, 0, 4, 6), (7.5, 1.5, -1.36, 1.56, 0, 4, 6),
             (8.6, 1.34, -1.32, 1.22, -.1, 3.2, 5), (9.4, 1.12, -1.2, .75, -.45, 3, 4)], ORIGIN, round_nose=.45)
Q = lambda s, z, port=False: HULL.q_at(s, z, port)
DOOR = (4.75, 5.65, Q(5.2, FLOOR), Q(5.2, 1.04))
GLASS = (7.95, 9.385, Q(8.5, -.12), Q(8.5, -.12, True))
SIDE = [(6.35, 7.35, Q(6.9, .15), Q(6.9, .8)), (6.35, 7.35, Q(6.9, .8, True), Q(6.9, .15, True))]
BUNKW = (2.6, 3.1, Q(2.9, .35, True), Q(2.9, .05, True))
BUNKW = (2.6, 3.1, min(BUNKW[2:]), max(BUNKW[2:]))


@functools.cache
def paint():
    at = Atlas(2048, 2048, W.CREAM, seed=31)
    rng = np.random.default_rng(31)
    hull = at.region(1300, 1080, (1.2, 9.4), (0, 1))         # 160 pixels a metre
    for s0, s1, donor in ((1.2, 3.1, "green"), (3.1, 4.6, "mixed"), (4.6, 7.6, "orange"), (7.6, 9.4, "cream")):
        W.mosaic(hull, s0, 0, s1, 1, .75, .085, donor, rng, patches=.2)
        hull.line([(s1, 0), (s1, 1)], 7, "#77736B", metal=.8, rough=.4, height=5)      # weld between donors
    hull.tiles(1.2, 0, 9.4, .115, 20)
    hull.tiles(1.2, .885, 9.4, 1, 20)
    hull.rect(5.8, Q(6.8, .92), 7.55, Q(6.8, 1.3), W.CREAM, rough=.5)
    W.brush(hull, "SMALL THANKS", 6.68, Q(6.8, 1.11), .024, W.RUST, .108, 1)
    lo, hi = sorted((Q(5, -.25, True), Q(5, .95, True)))
    hull.rect(4.72, lo, 6.26, hi, W.CREAM, rough=.5)
    W.brush(hull, "SMALL", 5.5, Q(5, .62, True), .044, W.RUST, .215, 3, turn=True)
    W.brush(hull, "THANKS", 5.5, Q(5, .06, True), .044, W.RUST, .182, 4, turn=True)
    hull.streaks(1.5, .13, 9.2, .87, 90, .7, alpha=.2)
    hull.chips(1.3, .12, 9.2, .88, 120)
    sh = W.Sheets(at, 150, rng)
    sh.add("yellow", 4.4, 2.2, (.7, .55))
    sh.add("slate", 4.4, 2.2, (.6, .5))
    sh.add("mixed", 3.4, 1.6, (.5, .4))
    sh.sign("name", "TOW FIRST ASK LATER", 2.0, .2, W.CREAM, W.RUST, 220, .55)
    return at, hull, sh


def outside(ship, hull, sh):
    out = ship.outside
    holes = [DOOR, GLASS, *SIDE, BUNKW]
    s_lines = HULL.lines((.3, .7, 1.6)[detail()], [e for h in holes for e in h[:2]])
    q_lines = HULL.qlines((52, 24, 14)[detail()], [e for h in holes for e in h[2:]])
    out.join(HULL.skin(s_lines, q_lines, "paint", hull.uv, holes=holes))
    for g in holes[1:]:
        out.join(HULL.patch(*g, "glass", None, thick=.03, gap=0, inner="glass"))
        out.join(HULL.jamb(*g, .07, YELLOW if g is GLASS else STEEL))
    out.join(HULL.jamb(*DOOR, .14, YELLOW))
    for s in (1.2,):                                         # tail bulkhead
        ring = [HULL.point(s, q) for q in q_lines[:-1]]
        out.add(ring, [tuple(range(len(ring)))], "darkmetal")
    # welded hoops where one donor stops and the next starts, and the window bars
    if detail() < 2:
        for s, mat, r in ((1.95, STEEL, .035), (3.1, YELLOW, .05), (4.6, YELLOW, .05), (7.6, YELLOW, .05)):
            pts = [HULL.point(s, q, .01) for q in np.linspace(0, 1, 41 if fine() else 21)]
            gap = [p for p in pts]
            out.join(P.tube(gap, r, mat, 6))
        for q in np.linspace(GLASS[2], GLASS[3], 6)[1:-1]:
            out.join(P.tube([HULL.point(s, q, .01) for s in np.linspace(GLASS[0], GLASS[1], 5)], .032, YELLOW, 6))
        for s in GLASS[:2]:
            out.join(P.tube([HULL.point(s, q, .01) for q in np.linspace(GLASS[2], GLASS[3], 17)], .038, YELLOW, 6))
        for a, b, c, d in SIDE+[BUNKW]:
            out.join(P.tube([HULL.point(*p, .01) for p in ((a, c), (a, d), (b, d), (b, c), (a, c))], .025, STEEL, 6, .06))
    if fine():                                               # wipers and a dog-eared nose plate
        for q in (.42, .58):
            out.join(P.rod(HULL.point(9.1, q, .05), HULL.point(8.35, q+.02, .05), .012, BLACK, 6))

    # pushing frame: the front of the ship is a buffer
    f = 9.86
    for x in (-1.05, 1.05):
        for z0, z1 in ((-.95, -1.1), (-.35, -.4)):
            out.join(P.rod((x*.9, y(8.5), z0), (x, y(f-.05), z1), .085, YELLOW, 8))
    out.join(P.rod((-1.05, y(f-.4), -1.05), (1.05, y(f-.4), -.38), .05, YELLOW, 6))
    out.join(P.rod((1.05, y(f-.4), -1.05), (-1.05, y(f-.4), -.38), .05, YELLOW, 6))
    plate = ship.part("push_plate", (0, y(f), -.26))
    plate.join(sh.box("yellow", 3.0, .12, 1.3, (0, -.04, -.52)))
    for k in range(4):
        for j in range(2):
            t = W.tyre(.33, .16) if fine() else P.cyl(.33, .16, "rubber", 12)
            plate.join(t.turned("x", -90).at(-1.08+k*.72, 0, -.84+j*.64))
    if fine():
        for x in (-1.45, 1.45):
            plate.join(P.tube([(x, .1, .1), (x, .05, .3), (x*.8, -.1, .3)], .02, STEEL, 6, .05))

    # two engines from two dead ships, on welded outriggers
    PZ, PX = .32, 2.27
    turn = chain(rot("x", -90))
    yel = [(.40, 0), (.62, .12), (.69, .35), (.69, 2.5), (.62, 2.9), (.38, 3.2), (0, 3.28)]
    sla = [(.44, 0), (.72, .25), (.72, 2.3), (.52, 3.0), (.22, 3.3), (0, 3.3)]
    out.join(sh.drum("yellow", yel, 26, cap0=True), chain(T(PX, y(.95), PZ), turn))
    out.join(_facet(sh, sla, 8), chain(T(-PX, y(.95), PZ), turn))
    for k, x in ((1, -PX), (2, PX)):
        out.join(P.bell(.60, 1.0, .36, COPPER if k == 2 else "darkmetal", 6 if k == 2 else 3), chain(T(x, y(0), PZ), turn))
        ship.engine(f"engine_main_{k}", (x, y(0), PZ), (0, -1, 0), .60)
        sg = np.sign(x)
        for s in (1.7, 3.7):
            out.join(P.box(.7, .16, .16, YELLOW, .02, (sg*1.86, y(s), PZ+.42)))
            out.join(P.rod((sg*1.5, y(s), -.7), (sg*2.0, y(s), PZ-.42), .055, YELLOW, 6))
        if fine():
            out.join(W.pipes([(sg*1.35, y(2.3), 1.1), (sg*1.8, y(2.3), 1.22), (sg*2.1, y(2.5), .92)], 3, .035, .11, k, (0, 1, 0)))
            for s in (1.25, 2.3, 3.4):
                out.join(P.lathe([(.70, -.03), (.75, 0), (.70, .03)], STEEL if k == 2 else pal(W.RUST), 26), chain(T(x, y(s), PZ), turn))
            out.join(P.box(.5, .7, .03, pal(W.CREAM if k == 1 else W.GREEN), .01, (x, y(2.8), PZ+.71)))
            out.join(P.handle(.4).turned("z", 90).at(x+sg*.05, y(2.8), PZ+.72))

    # lift engines, four of a kind for once, in boxes that are not
    for i, (x, s) in enumerate(((1.656, 6.8), (-1.656, 6.8), (1.656, 3.2), (-1.656, 3.2))):
        z = -1.2
        name = ("mixed", "yellow", "slate", "mixed")[i]
        out.join(sh.box(name, .60, .86, .62, (x*1.045, y(s), z+.52), skip="z"))
        out.join(P.box(.60, .86, .02, DARK, 0, (x*1.045, y(s), z+.21)))
        out.join(P.bell(.29, .26, .4, hoops=2, n=24).at(x, y(s), z))
        out.join(P.box(.4, .5, .06, STEEL, .01, (x*1.045, y(s), z+.86)))
        ship.engine(f"engine_lift_{i+1}", (x, y(s), z), (0, 0, -1), .29, "lift")

    # legs slide up into sleeves
    for n, x, s in (("front_right", 1.932, 8.0), ("front_left", -1.932, 8.0), ("rear_left", -1.932, 2.0), ("rear_right", 1.932, 2.0)):
        sg = np.sign(x)
        top = .45 if s > 5 else -.28
        out.join(P.cyl(.15, top+1.0, YELLOW, 14, bevel=.015).at(x, y(s), -1.0))
        out.join(P.box(.4, .22, .22, YELLOW, .02, (sg*1.68, y(s), -.72)))
        if s > 5:
            out.join(P.rod((sg*1.5, y(s-.3), .1), (x, y(s), 0), .05, STEEL, 6))
        leg = ship.part("gear_"+n, (x, y(s), -1.0))
        L = -GROUND-1.0
        leg.join(P.cyl(.095, L-.08+.1, STEEL, 14).at(z=-L+.08))
        leg.join(P.lathe([(.40, 0), (.42, .04), (.36, .1), (.13, .2), (0, .2)], "darkmetal", 20, cap0=True).at(z=-L))
        if fine():
            leg.join(P.tube([(.12, .1, .1), (.2, .1, -L*.5), (.1, .05, -L+.25)], .015, BLACK, 6, .1))
        ship.moves(leg, "gear", slide=-1.3, axis="z", rest=1)
        ship.foot("gear_"+n, (x, y(s), GROUND))

    # tow gear along the back: winch, boom that lies on the roof, hook
    out.join(P.box(1.5, 2.9, .07, "grate", .01, (0, y(2.75), 1.58)))
    for x in (-.7, .7):
        out.join(P.box(.09, 2.9, .14, YELLOW, .01, (x, y(2.75), 1.52)))
    if detail() < 2:
        out.join(W.winch(.62, .2).at(0, y(3.75), 1.61))
    for x in (-.34, .34):
        out.join(P.box(.08, .3, .5, YELLOW, .012, (x, y(1.55), 1.82)))
    boom = ship.part("crane", (0, y(1.55), 1.95))
    boom.join(W.lattice((0, 0, 0), (0, 3.6, .06), .42, .3, 7, YELLOW, .028, .6))
    boom.join(P.cyl(.13, .3, STEEL, 14).turned("y", 90).at(-.15, 3.66, .06))
    boom.join(P.rod((-.34, 0, 0), (.34, 0, 0), .05, DARK, 8))
    if fine():
        boom.join(P.box(.22, .22, .2, RED, .03, (0, 3.45, -.16)))
    ship.moves(boom, "crane", turn=125, axis="x")            # up and over the stern
    # things strapped on
    if detail() < 2:
        lamps = ((-.6, 7.35), (-.2, 7.35), (.2, 7.35), (.6, 7.35))
        out.join(P.box(1.6, .09, .07, YELLOW, .01, (0, y(7.3), 1.66)))
        for x, s in lamps:
            out.join(P.cyl(.09, .1, DARK, 12).turned("x", -90).at(x, y(s), 1.74))
            out.join(P.cyl(.075, .015, "light", 12).turned("x", -90).at(x, y(s+.1), 1.74))
        out.join(P.cyl(.2, 1.1, pal(W.CREAM, .5), 14, bevel=.05).turned("x", -90).at(.95, y(5.9), 1.5))
        out.join(P.rod((-1.05, y(6.2), 1.4), (-1.12, y(5.9), 2.25), .012, STEEL, 5))
        out.join(P.box(.5, .34, .24, pal(W.BLUE), .03, (-.75, y(5.3), 1.64)))
    if fine():
        out.join(P.nav_light("lightred").at(-1.05, y(4.2), 1.42)).join(P.nav_light("lightgreen").at(1.05, y(4.2), 1.42))
        for s, z in ((6.0, -.05), (4.2, -.05)):              # small thrusters
            for sg in (-1, 1):
                q = Q(s, .95, sg < 0)
                p = HULL.point(s, q)
                out.join(P.thruster_block(1, 2, .16, .05).turned("y", sg*90).at(p[0]-sg*.02, y(s), .92))
        for z in (-.7, -.4, -.1, .2, .5, .8, 1.1):           # rungs up the left side
            out.join(P.handle(.32, YELLOW).turned("z", 90).turned("y", -90).turned("x", 90).at(-HULL.half_width(3.9, z), y(3.9), z))
        out.join(sh.box("mixed", 1.7, .07, 1.25, (.1, y(1.18), -.05)))      # access plate, drum and pipes on the tail
        for q in np.linspace(-.7, .9, 7):
            for z in (-.63, .53):
                out.join(P.cyl(.022, .02, STEEL, 6).turned("x", 90).at(q, y(1.145), z))
        out.join(P.cyl(.2, 1.0, pal(W.CREAM, .5), 16, bevel=.05).at(-.95, y(.98), -.75))
        out.join(P.box(.12, .1, .9, YELLOW, .01, (-.95, y(1.17), -.25)))
        out.join(W.pipes([(-.95, y(.98), .25), (-.95, y(.98), .42), (-.2, y(.98), .42), (-.2, y(1.15), .42)], 2, .035, .1))
        out.join(P.box(.7, .1, .16, pal(W.ORANGE), .02, (.4, y(1.1), -.9)))
        out.join(sh.plate("name").at(0, y(1.19), 1.08))
        for x in (-.5, .5):
            out.join(P.box(.2, .03, .1, "lightred", .01, (x, y(1.18), .75)))
    for sg in (-1, 1):
        ship.engine(f"engine_small_{'right' if sg > 0 else 'left'}", (sg*1.52, y(6.0), .92), (sg, 0, 0), .05, "small")
    for k, x in enumerate((-.6, .6)):
        ship.lamp(f"light_work_{k+1}", (x, y(7.5), 1.74), "#FFF4E0", 3, 60, "landing", (0, 1, -.45))
    ship.lamp("light_nav_left", (-1.05, y(4.2), 1.5), "#FF3A26", .4, 5, "nav")
    ship.lamp("light_nav_right", (1.05, y(4.2), 1.5), "#54F08A", .4, 5, "nav")
    ship.mark("tow_hook", (0, y(1.55)-2.0, 4.6))
    ship.mark("push_plate", (0, y(10), -.78))

    # door: the leaf lifts, the steps swing down
    h = HULL.point(5.2, DOOR[3])
    leaf = ship.part("door_entry", h)
    leaf.join(HULL.patch(*DOOR, "paint", hull.uv).at(*[-c for c in h]))
    if fine():
        leaf.join(W.porthole(.14).turned("y", 90).at(1.50-h[0], 0, .45-h[2]))
        leaf.join(P.handle(.25, RED).turned("y", 90).at(1.505-h[0], .28, -.05-h[2]))
    ship.moves(leaf, "door_entry", turn=-100, axis="y", end=.6)
    x0 = HULL.half_width(5.2, FLOOR)-.02
    W.airstair(ship, "step_entry", (x0, y(5.2), FLOOR), GROUND, .8, 1.75, "door_entry", rail=.5, wire=STEEL)
    ship.door("door_entry", (x0, y(5.2), FLOOR), (.88, 2.02), ("cabin", "outside"), airtight=True, seconds=3)
    ship.solid((1.46, y(5.2), 0), (.12, .9, 2.0), door="door_entry")
    ship.solid((1.36, y(5.2), FLOOR-.06), (.3, .9, .12), kind="floor")
    ship.entry("entry", (x0+2.6, y(5.2), GROUND), "door_entry")
    ship.shape("hull", [HULL.point(s, q) for s in (1.2, 2, 7.5, 8.6, 9.3) for q in (0, .12, .25, .38, .5, .62, .75, .88)])
    ship.shape("buffer", [(x, y(s), z) for x in (-1.5, 1.5) for s in (9.7, 10) for z in (-1.43, -.11)])
    for sg, n in ((1, "right"), (-1, "left")):
        ship.shape("engine_"+n, [(sg*PX+a, y(s), PZ+b) for a in (-.6, .6) for b in (-.6, .6) for s in (0, 4.1)])


def _facet(sh, prof, n):
    """An engine cover from a maker that does not do curves."""
    m = Mesh()
    a = [np.pi*(2*k+1)/n for k in range(n)]
    for (r0, z0), (r1, z1) in zip(prof, prof[1:]):
        for k in range(n):
            b, c = a[k], a[(k+1) % n]
            p = lambda r, t, z: (r*np.cos(t), r*np.sin(t), z)
            if r1 < 1e-6:
                continue
            m.join(sh.quad("slate", p(r0, b, z0), p(r0, c, z0), p(r1, c, z1), p(r1, b, z1)))
    r, z = prof[0]
    m.add([(r*np.cos(t), r*np.sin(t), z) for t in a], [tuple(range(n))[::-1]], "darkmetal")
    return m


def inside(ship, sh):
    ins = ship.inside
    if not fine():
        return
    MID = 4.3
    rooms.room(ship, HULL, "cabin", "Cabin", MID, 8.75, FLOOR, CEIL, 0, holes=[DOOR, *SIDE, (7.95, 8.75, GLASS[2], .49), (7.95, 8.75, .51, GLASS[3])],
               wall_mat="lining", floor_mat="grate", ceil_mat="canvas", ceil_hole=(7.95, 8.75, -2, 2))
    rooms.room(ship, HULL, "bunk", "Engine room and bunk", 1.45, MID, FLOOR, CEIL, 0, holes=[BUNKW], wall_mat="plate", floor_mat="deck", ceil_mat="ribbed")
    rooms.partition(ship, HULL, 1.45, FLOOR, CEIL, mats=("lining", "plate"))
    leaf, stripe, frame = W.STYLE["harrow"]
    rooms.partition(ship, HULL, MID, FLOOR, CEIL, [dict(name="door_bunk", x=.35, w=.86, h=1.98, joins=("bunk", "cabin"), slide=-1, stripe=stripe, frame=frame)], mats=("plate", "wood"))
    rooms.partition(ship, HULL, 8.75, FLOOR, -.06)
    ship.solid((0, y(8.8), .7), (3, .1, 1.0))
    for g in SIDE+[BUNKW]:                                   # inside edge of the windows
        ins.join(HULL.jamb(*g, .15, STEEL))
        a, b = y(g[0]), y(g[1])
        ship.solid((np.sign(.5-g[2])*1.45, (a+b)/2, .45), (.1, b-a, 1.0))
        ship.solid((np.sign(.5-g[2])*1.45, (a+b)/2, -.5), (.1, b-a, 1.0))
    ins.join(HULL.jamb(*DOOR, .16, YELLOW))
    # welded ribs, no two hoops from the same boat
    for s, m in ((6.1, YELLOW), (7.55, YELLOW), (2.35, pal(W.RUST)), (3.45, YELLOW)):
        q0, q1 = Q(s, FLOOR), Q(s, CEIL-.02)
        side = [HULL.point(s, q, -.17) for q in np.linspace(q0, q1, 9)]
        ins.join(P.tube(side+[(-p[0], p[1], p[2]) for p in side[::-1]], .035, m, 6))
    for a, b, z0, z1, port, n in ((5.75, 6.3, -.85, -.1, 0, "mixed"), (4.45, 5.9, -.2, .75, 1, "mixed"), (7.1, 7.8, -.9, -.2, 0, "yellow")):
        q0, q1 = sorted((Q(a, z0, port), Q(a, z1, port)))        # odd plates screwed over the lining
        reg = sh.reg[n]
        ins.join(HULL.skin(list(np.linspace(a, b, 3)), list(np.linspace(q0, q1, 4)), "paint",
                           lambda s, q, a=a, q0=q0: reg.uv(s-a+.3, (q-q0)*11+.2), out=-.155).flipped())

    for z in (FLOOR, CEIL):
        W.seal(ship, HULL, MID, 7.9, z, "lining", [DOOR] if z < 0 else ())
        W.seal(ship, HULL, 1.45, MID, z, "plate")
    # the helm: pilot left, one spare seat
    W.helm(ship, -.5, y(7.35), FLOOR, lift=.2, style=(YELLOW, pal(W.GREEN, .9), "leather"))
    ins.join(P.seat(STEEL, pal(W.ORANGE, .9), "canvas").at(.68, y(7.15), FLOOR))
    ship.solid((.68, y(7.1), FLOOR+.3), (.56, .56, .6), kind="furniture")
    ship.seat("seat_tow", (.68, y(7.15), FLOOR+.52), (.68, y(7.23), FLOOR+1.24), "engineer")
    W.put(ship, W.console(.9, pal(W.ORANGE), seed=9), .72, y(8.13), FLOOR, 0, (.9, .5, .8))
    W.screen(ship, "tow", .72, y(8.33), FLOOR+.95, 24, 0, .3)
    ship.term("term_crane", (.72, y(8.0), FLOOR+.8), "crane", (0, -1, 0))
    # left wall: galley the size of a suitcase, and a locker
    W.put(ship, P.box(.42, .8, .82, pal(W.TEAL), .02, (0, 0, .41)).join(P.box(.46, .84, .04, "wood", .006, (0, 0, .84)))
          .join(P.lathe([(.07, 0), (.085, .05), (.06, .12), (.02, .14)], RED, 12, True, True).at(0, .2, .86))
          .join(P.cyl(.035, .08, pal(W.CREAM), 10).at(.05, -.05, .86)).join(P.cyl(.035, .08, pal(W.ORANGE), 10).at(-.06, -.14, .86)),
          -1.12, y(5.55), FLOOR, 0, (.42, .8, .9))
    ins.join(W.plant(.8, 1).at(-1.12, y(5.27), FLOOR+.86))
    W.put(ship, W.locker(.6, 1.8, .34, pal(W.GREEN, .6)), -1.31, y(4.72), FLOOR, 90, (.6, .4, 1.8))
    ship.term("term_locker", (-1.0, y(4.72), 0), "locker", (1, 0, 0))
    ins.join(P.extinguisher().turned("z", -90).at(1.2, y(6.05), FLOOR+.35))
    ins.join(W.pipes([(-.9, y(4.4), CEIL-.1), (-.9, y(7.4), CEIL-.1)], 3, .025, .09, 0, (1, 0, 0)))
    for k, x in enumerate((-.15, .1, .3)):                   # things that hang and swing
        ins.join(P.rod((x, y(7.6), CEIL), (x, y(7.6), CEIL-.16-.05*k), .003, BLACK, 4))
        ins.join(P.box(.05, .01, .07, pal((W.ORANGE, W.CREAM, W.BLUE)[k]), .003, (x, y(7.6), CEIL-.2-.05*k)))
    # aft: bunk over the reactor side, every part bay in reach
    W.put(ship, W.bunk(W.ORANGE, 1, 1.75), -.92, y(2.95), FLOOR, 0, (.82, 1.8, .7))
    ship.term("term_bunk", (-.6, y(3.0), FLOOR+.7), "bunk", (1, 0, 0))
    W.put(ship, W.reactor(.33, 1.35), -.15, y(1.88), FLOOR, 0, (.8, .7, 1.5))
    W.put(ship, W.machine(.72, .36, 1.45, pal(W.OCHRE), 3), 1.3, y(3.62), FLOOR, -90, (.72, .36, 1.6))
    W.put(ship, W.machine(.8, .36, 1.2, pal(W.SLATE), 5), 1.3, y(2.75), FLOOR, -90, (.8, .36, 1.3))
    W.put(ship, W.machine(.6, .34, 1.6, pal(W.CREAM), 7), .85, y(1.6), FLOOR, 180, (.6, .34, 1.7))
    ins.join(W.pipes([(-.15, y(1.7), CEIL-.12), (1.1, y(1.7), CEIL-.12), (1.1, y(4.1), CEIL-.12)], 3, .03, .08, 1))
    for name, use, p, f in (("reactor", "reactor", (-.1, y(2.2), .0), (0, 1, 0)), ("engines", "engines", (.95, y(3.62), -.3), (-1, 0, 0)),
                            ("cooler", "cooler", (.95, y(2.9), -.3), (-1, 0, 0)), ("tanks", "tanks", (.95, y(2.5), -.3), (-1, 0, 0)),
                            ("shield", "shield", (.85, y(1.95), -.3), (0, 1, 0)), ("drive", "long_drive", (.6, y(1.95), .3), (0, 1, 0))):
        ship.term("term_"+name, p, use, f)
    ship.term("term_air", (-1.0, y(5.6), .5), "air_plant", (1, 0, 0))
    ins.join(P.box(.2, .7, .36, pal(W.CREAM), .02, (-1.26, y(5.6), .5)))
    ship.term("term_scanner", (.2, y(8.0), FLOOR+.8), "scanner", (0, -1, 0))
    ship.term("term_power", (1.2, y(5.95), .1), "power", (-1, 0, 0))
    ship.term("term_door", (1.2, y(4.6), .1), "door_entry", (-1, 0, 0))
    ins.join(P.box(.1, .16, .24, pal(W.ORANGE), .01, (1.3, y(4.6), .1)))
    ship.crate_slot((.55, y(5.85), FLOOR), .8)
    W.light(ship, "cabin", .1, y(5.3), CEIL, reach=4)
    W.light(ship, "helm", 0, y(6.7), CEIL, False, .45, 4, .5, 90)
    W.light(ship, "bunk", 0, y(2.9), CEIL, reach=4)


def build():
    ship = Ship("stray", "Patchwork Union", LENGTH, GROUND, flies=("vtol",))
    ship.atlas, hull, sh = paint()
    outside(ship, hull, sh)
    inside(ship, sh)
    return ship
