"""Calloway & Finch Nocturne, 180 m liner on two slim outrigger keels. It lowers itself on eight lift rockets
in the keels, so the guests feel nothing. Sizes, feet and lift engines follow data/ships/nocturne.ron."""
import functools
import math
import numpy as np
from shipkit import guns, Atlas, Hull, Mesh, Ship, T, chain, detail, fine, prims as P, rooms, rot
from shipkit.mats import DARK, pal
from linnet import calloway as C

LENGTH, ORIGIN, GROUND = 180.0, 90.0, -20.0
HULL = Hull([(5, 3.9, -1.2, 7.4, 3.0, 2, 2), (20, 8.6, -7.2, 11.4, 2.2, 2.1, 2.3), (45, 13.2, -11.2, 13.6, 1.0, 2.3, 2.8),
             (80, 15, -12, 14.3, 0, 2.4, 3), (115, 15, -12, 14.0, 0, 2.4, 3), (145, 12.8, -11, 11.6, -.6, 2.2, 2.7),
             (165, 9.2, -8.6, 6.4, -1.9, 2.1, 2.3), (180, 5.0, -5.8, -.4, -2.9, 2, 2)], ORIGIN, round_nose=15)
Y = lambda s: s-ORIGIN
Q = HULL.q_at
# floors and ceilings: arrivals deck, cabin deck, grand deck, bridge deck
D0, C0, D1, C1, D2, C2, D3, C3 = -9.6, -6.4, -5.8, -2.6, -2.0, 3.2, 3.8, 6.9
PIER = lambda k: 55.2+3.2*k                                       # walls always meet the hull between two windows
row = lambda w, z0, z1: [(53.6+3.2*k-w/2, 53.6+3.2*k+w/2, Q(100, z0), Q(100, z1)) for k in range(26)]
TALL, UPPER, PORTS = row(2.0, -1.25, 2.55), row(1.5, 4.55, 6.15), row(.9, -4.75, -3.85)
G0, G1, BELT, QTOP = 135.6, 160.0, -1.96, Q(135.6, 8.4)
NOSE = C.Nose(HULL, G0, G1, BELT, QTOP)
RAMP = (88.0, 98.0)

SIDE = [((11.0, Y(47), .3), (7.0, Y(14), 1.0), 1.7), ((14, Y(36), .7), (14, Y(10.5), 1.1), 1.2), ((18.5, Y(22.5), 2.1), (18.5, Y(6.8), 2.3), .6), ((21.95, Y(10.5), 4.2), (21.95, Y(3.6), 4.2), .15)]
FIN = [((3.6, Y(40), 11.6), (1.8, Y(10), 7.4), 1.7), ((6.2, Y(28), 14.6), (6.2, Y(8), 13.3), 1.1), ((8.6, Y(17.5), 17.6), (8.6, Y(5.4), 17.1), .6), ((10.6, Y(9), 19.9), (10.6, Y(3.2), 19.8), .15)]
SPANELS = [(.26, .46, .13, .84), (.48, .68, .14, .84), (.70, .88, .16, .82)]
FPANELS = [(.24, .46, .15, .82), (.48, .68, .15, .82), (.70, .88, .17, .80)]


class Keel(Hull):
    """One of the slim keels beside the main hull."""
    def __init__(self, sg):
        super().__init__([(13, .5, -8.2, -6.9, -7.6, 2, 2), (24, 1.9, -9.55, -5.5, -7.6, 2, 2.4), (60, 2.4, -9.8, -5.2, -7.5, 2, 2.6),
                          (122, 2.4, -9.8, -5.2, -7.5, 2, 2.6), (155, 1.95, -9.6, -5.5, -7.6, 2, 2.4), (169, .7, -8.4, -7.0, -7.7, 2, 2)], ORIGIN, round_nose=6)
        self.x = 13.0*sg

    def point(self, s, q, out=0.0):
        p = super().point(s, q, out)
        return (p[0]+self.x, p[1], p[2])


def mirror(rows):
    return [((-l[0], *l[1:]), (-t[0], *t[1:]), k) for l, t, k in rows]


@functools.cache
def paint():
    at = Atlas(8192, 4096, C.IVORY_C, .28, seed=180)
    at.px_per_m = 40
    hull = at.region(8180, 2500, (0, 180), (0, 1))
    C.paint_hull(hull, HULL, [12, 22, 34, 46, PIER(0), PIER(4), PIER(9), PIER(13), PIER(18), G0, 147, 158, 168], -1.96, -8.4, 3.4, 20)
    for port in (False, True):
        hull.text("NOCTURNE", 151, Q(151, -4.4, port), 96, "#4A2A1C", C.SERIF, port, 60)
        hull.text("CALLOWAY & FINCH", 40, Q(40, -4.6, port), 34, "#7A4A2C", C.SERIF, port, 16)
        for w in TALL:                                             # hairline bays and thin gold lines tie the window rows together
            a, b = (1-w[3]-.008, 1-w[2]+.008) if port else (w[2]-.008, w[3]+.008)
            hull.seam([(w[0]-.3, a), (w[0]-.3, b), (w[1]+.3, b), (w[1]+.3, a), (w[0]-.3, a)], 1.2, .45, 2)
        for z in (3.5, 6.75):
            hull.line(C.level(HULL, z, 50, G0, port, 2), 2.2, C.GOLD_C, rough=.28, metal=.85)
    regs = {}
    for name, rows, up, panels in (("side", SIDE, (0, 0, 1), SPANELS), ("fin", FIN, (1, 0, 0), FPANELS)):
        s = C.Sail(rows, up)
        for side in ("up", "low"):
            regs[name+side] = at.region(1100 if side == "up" else 900, 1000, (0, s.span), (0, 1))
        C.paint_sail(regs[name+"up"], regs[name+"low"], s, panels, 1.0)
    keel = at.region(4100, 990, (13, 169), (0, 1))
    k = Keel(1)
    keel.fill(C.IVORY_C, rough=.28)
    for s in range(20, 166, 12):
        keel.seam([(s, 0), (s, 1)], 1.2, .5, 2)
    keel.tiles(13, 0, 169, .10, 18, C.BELLY_C)
    keel.tiles(13, .90, 169, 1, 18, C.BELLY_C)
    for q in (.10, .27, .73, .90):
        keel.line([(13, q), (169, q)], 3, C.GOLD_C, rough=.28, metal=.85)
    return at, hull, regs, keel


def clamshell(ship, hull, name, s0, s1, half, uv, group, depth, end=.3, cap=True, thick=.06):
    """Two doors that meet under the keel line. Returns the holes."""
    q = half/hull.perimeter((s0+s1)/2)
    holes = [(s0, s1, 0, q), (s0, s1, 1-q, 1)]
    for k, h in enumerate(holes):
        C.belly_hole(ship, hull, f"{name}_{k+1}", *h, uv, group, depth, 95, 0, end, True, cap, thick)
    return holes


def outside(ship, uv, regs, kuv):
    out = ship.outside
    holes = []
    far = detail() == 2
    lit = np.random.default_rng(7)
    for wins, r, bead in ((TALL, .95, True), (UPPER, .5, False), (PORTS, .45, False)):
        for w in wins:
            for h in (w, (w[0], w[1], 1-w[3], 1-w[2])):
                if far:
                    out.join(HULL.skin([h[0]+.12, h[1]-.12], [h[2]+.001, h[3]-.001], "glasscopper", None, (), .05))
                    continue
                C.window(ship, HULL, h, uv, r, .10 if wins is not PORTS else .06, .25, bead=bead)
                holes.append(h)
                if not used(w, wins):                              # rooms nobody can enter: drawn curtains, some with a light on
                    out.join(HULL.skin([h[0]-.1, h[1]+.1], [h[2]-.002, h[3]+.002], "lightwarm" if lit.random() < .3 else pal("#CDB891", .9), None, (), -.42))
    holes += clamshell(ship, HULL, "gear_door_nose", 133.6, 147.0, 1.5, uv, "gear", 2.0)
    C.leg(ship, "gear_nose", (0, 55.8, -9.7), (0, 55.8, GROUND), 1.0, .6, .3, wheels=2)
    holes += clamshell(ship, HULL, "hatch_gangway", RAMP[0]+.6, RAMP[1]+.2, 1.75, uv, "door_entry", 2.2, .35, False, .1)
    step = (1.6, 4.0, 9.0)[detail()]
    sl = HULL.lines(step, sorted({e for h in holes for e in h[:2] if e < G0}), HULL.s0, G0)
    b, t = NOSE.belt(G0), QTOP
    ql = HULL.qlines((80, 32, 16)[detail()], sorted({round(e, 6) for h in holes for e in h[2:]}|{b, t, 1-b, 1-t, .5}))
    # the nose leg's doors straddle the glass line, so the skin aft of it is cut there too
    nose_doors = [h for h in holes if h[1] > G0]
    aft = [h for h in holes if h[1] <= G0]+[(h[0], G0, h[2], h[3]) for h in nose_doors]
    out.join(HULL.skin(sl, ql, "paint", uv, aft))
    out.join(P.slab([HULL.point(5, q)[::2] for q in ql[:-1]], 0, .1, C.COPPER).moved(chain(T(0, Y(5), 0), rot("x", 90))))
    NOSE.build(ship, uv, (1.5, 3.6, 8.0)[detail()], (138.6, 141.8, 145, 148.2, 151.4, 154.6, 157.8, 161, 164.2, 167.4, 170.6, 173.6), 5, .07, inset=.3,
               cut=[(G0, h[1], h[2], h[3]) for h in nose_doors])
    C.main_engine(ship, 1, 0, Y(0), 3.0, 3.5, 7.5)
    n_lift = 0
    for sg, n in ((1, "right"), (-1, "left")):
        k = Keel(sg)
        kh = []
        for y in (64.8, 32.4, -32.4, -64.8):
            n_lift += 1
            s = y+ORIGIN
            out.join(P.bell(1.25, 1.5, outer=C.BRASS, hoops=3, n=32).at(13.0*sg, y, -9.6+.12))
            ship.engine(f"engine_lift_{n_lift}", (13.0*sg, y, -9.6), (0, 0, -1), 1.25, "lift")
            kh += clamshell(ship, k, f"hatch_lift_{n_lift}", s-1.6, s+1.6, 1.4, kuv, "lift", 1.2, 1.0, True, .06)
        for y, m in ((0.0, "mid"), (-39.6, "aft")):
            s = y+ORIGIN
            kh += clamshell(ship, k, f"gear_door_{m}_{n}", s-12.6, s+.9, 1.35, kuv, "gear", 1.7)
            C.leg(ship, f"gear_{m}_{n}", (13.0*sg, y, -8.0), (15.1*sg, y, GROUND), 1.0, .5, .3, wheels=2)
        kl = k.lines((3.0, 7, 16)[detail()], sorted({e for h in kh for e in h[:2]}))
        kq = k.qlines((36, 16, 8)[detail()], sorted({round(e, 6) for h in kh for e in h[2:]}))
        out.join(k.skin(kl, kq, "paint", kuv, kh))
        for s0, s1 in ((20, 34), (146, 158)):                      # blades that carry the keel ends
            blade = C.Sail([((13.0*sg, Y(s1), -6.6), (13.0*sg, Y(s0), -6.6), .8), ((5.0*sg, Y(s1-1), -3.6), (5.0*sg, Y(s0+3), -3.6), 1.0)], (0, 0, 1))
            blade.build(ship, f"blade_{n}_{s0}", up_uv=lambda a, c: kuv(60+a, .35+.1*c), low_uv=lambda a, c: kuv(60+a, .35+.1*c))
        sail = C.Sail(SIDE if sg > 0 else mirror(SIDE), hull=HULL)
        sail.build(ship, n, (), SPANELS, regs["sideup"].uv, regs["sidelow"].uv, side=n)
        fin = C.Sail(FIN if sg > 0 else mirror(FIN), (sg, 0, 0))
        fin.build(ship, "fin_"+n, (), FPANELS, regs["finup"].uv, regs["finlow"].uv, side=n)
        for nm, p in ((f"light_nav_{n}", (21.95*sg, Y(7), 4.2)), (f"light_nav_keel_{n}", (13*sg, Y(168.4), -7.6))):
            C.nav(ship, nm, p, (sg, 0, 0) if "keel" not in nm else (0, 1, 0), "lightgreen" if sg > 0 else "lightred", "#54F08A" if sg > 0 else "#FF3A26", .18)
        C.dock_ring(ship, HULL, 49.0, Q(49, 5.2, sg < 0), 1.5)
        ship.shape(f"keel_{n}", [k.point(s, q) for s in (14, 30, 90, 150, 168) for q in (.05, .25, .5, .75, .95)])
        ship.shape(f"sail_{n}", [(sg*p[0], p[1], p[2]+d) for l, t_, kk in (SIDE[0], SIDE[2], SIDE[3]) for p in (l, t_) for d in (-kk/2, kk/2)])
    C.nav(ship, "light_nav_top", (0, Y(100), HULL.params(100)[2]), (0, 0, 1), "light", "#FFF4E0", .2)
    C.jets(ship, HULL, [(f"{a}_{b}", s, v) for a, s in (("fore", 165), ("aft", 14)) for b, v in
                        (("right", .2), ("left", .8), ("down_right", .07), ("down_left", .93))]+[("aft_up_right", 14, .4), ("aft_up_left", 14, .6)], .22)
    if detail() < 2:                                               # skylight ribs and an aerial spine along the roof
        out.join(P.tube([HULL.point(s, .5, .05) for s in np.linspace(46, 132, 20)], .10, C.BRASS, 6))
    ship.shape("hull", [HULL.point(s, v) for s in (5, 25, 60, 115, 150, 170, 179) for v in (.02, .13, .25, .38, .5, .62, .75, .87)])


def used(w, wins):
    """Does a walkable room lie behind this window?"""
    lo, hi = {id(TALL): (PIER(4), G0), id(UPPER): (PIER(13), G0), id(PORTS): (PIER(5), PIER(18))}[id(wins)]
    return lo < (w[0]+w[1])/2 < hi


def gangway(ship):
    """A cleated gangway: the first half swings down through the belly, the second slides out of it."""
    s0, s1 = RAMP
    a, L, W = 32.0, s1-s0-.15, 2.6
    drop = D0-GROUND
    total = drop/math.sin(math.radians(a))
    top = ship.part("door_entry", (0, Y(s0), D0))
    low = ship.part("door_entry_lower", (0, Y(s0), D0), parent="door_entry")
    for part, z, w in ((top, 0, W), (low, -.16, W-.2)):
        m = P.box(w, L, .10, "parquet", .01, (0, L/2, z-.05))
        for x in (-1, 1):
            m.join(P.box(.08, L, .22, C.BRASS, .01, (x*w/2, L/2, z-.03)))
        for k in range(int(L/.45)):
            m.join(P.box(w-.1, .05, .02, C.BRASS, 0, (0, .3+k*.45, z+.01)))
        part.join(m)
    ship.moves(top, "door_entry", turn=-a, axis="x", start=.35, end=.8)
    ship.moves(low, "door_entry", slide=total-L, axis="y", start=.75, end=1.0)
    ship.door("door_entry", (0, Y(s0+.6), D0), (W, 2.4), ("arrivals", "outside"), airtight=True, seconds=9)
    ca, sa = math.cos(math.radians(a)), math.sin(math.radians(a))
    c = np.array((0, Y(s0)+total/2*ca, D0-total/2*sa))-np.array((0, .05*sa, .05*ca))
    ship.solid(tuple(c), (W, total, .1), rot("x", -a), "ramp", "door_entry", "open")
    ship.solid((0, Y((s0+s1)/2), D0-.06), (3.2, s1-s0, .12), kind="floor", door="door_entry")
    ship.entry("entry", (0, Y(s0)+total*ca+1.0, GROUND), "door_entry")
    # sides of the well between the floor and the belly, above the belly doors
    for x in (-1.65, 1.65):
        ship.inside.join(P.box(.06, s1-s0, 2.2, "slats", 0, (x, Y((s0+s1)/2), D0-1.12)))
    for s in (s0-.03, s1+.03):
        ship.inside.join(P.box(3.3, .06, 2.2, "slats", 0, (0, Y(s), D0-1.12)))


def flight(ship, x, s0, z0, z1, run, up=1, w=2.0):
    """Stair between two decks with rails round the opening above. up: +1 climbs towards the nose."""
    C.stairs(ship, x, Y(s0), z0, z1-z0, run, w, 0 if up > 0 else 180)


def opening(x, s0, s1, w=2.0):
    return (s0, s1, x-w/2-.1, x+w/2+.1)


def guard(ship, hole, z, open_end):
    s0, s1, x0, x1 = hole
    a, b = (Y(s0), Y(s1)) if open_end > 0 else (Y(s1), Y(s0))
    C.rail(ship, [(x0, b), (x0, a), (x1, a), (x1, b)], z)


H0 = opening(-6, 101.0, 105.8)                                     # arrivals to cabin deck
H1 = opening(6, 99.8, 104.6)                                       # cabin deck to grand deck
H2 = opening(-6, 103.6, 108.1)                                     # grand deck to library


KX = 10.35                                                        # the lowest deck stops short of the keels


def lamps(ship, name, xs, ss, z, energy, reach=18):
    """Real lamps on a grid, with small brass downlights between them."""
    for i, s in enumerate(ss):
        for j, x in enumerate(xs):
            C.light(ship, f"light_{name}_{i+1}{'abcd'[j]}", x, Y(s), z, energy*.55, reach)
            if fine():
                for dx, ds in ((1.6, 1.6), (-1.6, 1.6), (1.6, -1.6), (-1.6, -1.6)):
                    ship.inside.join(P.lathe([(.07, 0), (.07, -.012), (0, -.014)], "lightwarm", 12).flipped().at(x+dx, Y(s+ds), z))


def orrery(r=1.9):
    """Ondra, her rings and three moons in brass, on a marble drum."""
    m = P.lathe([(r*.8, 0), (r*.8, .45), (r*.84, .5), (0, .5)], [C.MARBLE, C.BRASS, C.MARBLE], 40)
    m.join(P.cyl(.05, 1.4, C.BRASS, 12).at(z=.5))
    ball = lambda q, mat: P.lathe([(q*math.sin(t), -q*math.cos(t)) for t in np.linspace(0, math.pi, 15)], mat, 28)
    m.join(ball(.55, C.COPPER).at(z=2.1))
    tilt = rot("x", 18)
    for a, b in ((.72, .98), (1.02, 1.14)):
        g = P.lathe([(b, -.006), (b, .006), (a, .006), (a, -.006), (b, -.006)], C.BRASS, 56)
        m.join(g.moved(tilt).at(z=2.1))
    for q, a, d, mat in ((1.35, 40, .16, pal("#9C5A38", .5)), (1.65, 170, .11, C.CHINA), (1.9, 285, .08, pal("#7C7A74", .6))):
        ring = [(q*math.cos(t), q*math.sin(t), 2.1) for t in np.linspace(0, 2*math.pi, 49)]
        m.join(P.tube(ring, .012, C.BRASS, 5))
        m.join(ball(d, mat).at(q*math.cos(math.radians(a)), q*math.sin(math.radians(a)), 2.1))
    return m


def arrivals_deck(ship):
    kw = dict(inset=.3, beams=False, sides=(), xs=(-KX, KX), light=False)
    for sg in (-1, 1):                                             # side walls, straight, inboard of the keels
        for a, b, low in ((52.0, 66.0, "walnut"), (66.0, 84.0, "slats"), (84.0, PIER(18), "walnut")):
            C.divider(ship, HULL, sg*KX, D0, C0, (), True, (a, b), mats=(low, low), dado=1.1)
    C.salon(ship, HULL, "works", "Works", 52.0, 66.0, D0, C0, 0, floor="deck", low="walnut", dado=D0+1.1, **kw)
    C.divider(ship, HULL, 52.0, D0, C0, inset=.27, dado=1.1, span=(-KX, KX))
    for k, (kind, s) in enumerate((("reactor", 63), ("drive", 59), ("engines", 55), ("cooler", 63), ("shield", 59), ("tanks", 55))):
        sg = 1 if k < 3 else -1
        C.bay(ship, kind, sg*6.2, Y(s), D0, 90*sg, 2.8, 2.8, 1.8)
    C.bay(ship, "air", 2.6, Y(53.1), D0, 0, 2.2, 2.6, 1.6)
    C.console(ship, "engineer", 0, Y(62.0), D0, 2.6, .76, 4, .5, 58)
    C.put(ship, C.seat(), 0, Y(61.2), D0, 0, (.5, .5, .55))
    ship.seat("seat_engineer", (0, Y(61.2), D0+.52), (0, Y(61.27), D0+1.24), "engineer")
    C.salon(ship, HULL, "hold", "Hold", 66.0, 84.0, D0, C0, 0, floor="deck", low="slats", dado=D0+1.1, **kw)
    C.divider(ship, HULL, 66.0, D0, C0, [dict(name="door_works", u=0, w=1.6, h=2.3, joins=("works", "hold"), airtight=True)], inset=.27, dado=1.1, span=(-KX, KX))
    rng = np.random.default_rng(5)
    for i in range(7):
        for x in (-6.6, -5.1, -3.6, 3.6, 5.1, 6.6):
            y = Y(68.4+i*2.1)
            ship.crate_slot((x, y, D0))
            if rng.random() < .6:
                ship.inside.join(P.box(1.2, 1.2, 1.15, pal(("#6E4A33", "#3F5A4C", "#7A5A3A")[int(rng.integers(3))], .6), .03, (x, y, D0+.58)))
                ship.inside.join(P.box(1.24, .06, 1.17, C.BRASS, 0, (x, y-.3, D0+.58))).join(P.box(1.24, .06, 1.17, C.BRASS, 0, (x, y+.3, D0+.58)))
                ship.solid((x, y, D0+.58), (1.2, 1.2, 1.16), kind="furniture")
    # arrivals: down the gangway to the pad, up the stair to the cabins
    C.salon(ship, HULL, "arrivals", "Arrivals", 84.0, PIER(18), D0, C0, 0, dado=D0+1.1, floor_hole=(*RAMP, -1.6, 1.6), ceil_hole=H0, **kw)
    C.divider(ship, HULL, 84.0, D0, C0, [dict(name="door_hold", u=5, w=1.6, h=2.3, joins=("hold", "arrivals"), airtight=True)], inset=.27, dado=1.1, span=(-KX, KX))
    C.divider(ship, HULL, PIER(18), D0, C0, inset=.27, dado=1.1, span=(-KX, KX))
    gangway(ship)
    C.rail(ship, [(-1.7, Y(RAMP[0]+.4)), (-1.7, Y(RAMP[1]+.1)), (1.7, Y(RAMP[1]+.1)), (1.7, Y(RAMP[0]+.4))], D0)
    flight(ship, -6, 100.0, D0, D1, 5.8)
    C.put(ship, C.bar(5.0), 0, Y(110.4), D0, 180, (5.0, .7, 1.1))
    C.picture(ship, 0, Y(112.7), D0+2.0, 180, 3.2, 1.4, 8)
    for sg in (-1, 1):
        C.put(ship, C.rug(3.6, 6.0, .3), sg*6.2, Y(90.5), D0+.001)
        C.put(ship, C.sofa(3.0), sg*8.9, Y(90.5), D0, 90*sg, (3.0, .74, .8))
        C.put(ship, C.table(.6, .42, C.MARBLE), sg*6.6, Y(90.5), D0, 0, (1, 1, .42))
        for y in (88.2, 92.8):
            C.put(ship, C.armchair(), sg*6.2, Y(y), D0, 0 if y < 90 else 180, (.75, .65, .8))
        C.put(ship, C.plant(1.3), sg*3.4, Y(85.0), D0, 0, (.36, .36, .9))
        C.put(ship, C.plant(1.3), sg*3.6, Y(111.6), D0, 0, (.36, .36, .9))
    ship.term("term_door", (2.0, Y(87.2), D0+1.1), "door", (0, 1, 0))
    ship.inside.join(P.box(.3, .3, 1.05, "walnut", .02, (2.0, Y(87.2), D0+.53))).join(P.box(.26, .26, .03, C.BRASS, 0, (2.0, Y(87.2), D0+1.07)))
    lamps(ship, "works", (-3.4, 3.4), (55.5, 62), C0, 3.4)
    lamps(ship, "hold", (-3.4, 3.4), (70, 79), C0, 3.4)
    lamps(ship, "arrivals", (-6, 6), (88, 97, 107), C0, 4.2)
    if fine():
        for sg in (-1, 1):
            for z in (C0-.05,):
                ship.inside.join(P.box(.05, PIER(18)-84.4, .04, "lightwarm", 0, (sg*(KX-.1), Y((84+PIER(18))/2), z)))


def cabin_deck(ship):
    s0, s1 = PIER(5), PIER(13)
    ports = [p for p in PORTS if s0 < p[0] < PIER(18)]
    aft, hall = [p for p in ports if p[0] < s1], [p for p in ports if p[0] > s1]
    C.salon(ship, HULL, "cabins", "", s0, s1, D1, C1, 1, aft, inset=.3, beams=False, record=False)
    C.divider(ship, HULL, s0, D1, C1, inset=.27)
    core, wall = 7.4, 9.2
    doors = [dict(name="door_passage_left", u=-8.3, w=1.4, h=2.3, joins=("passage_left", "stair_hall")), dict(name="door_passage_right", u=8.3, w=1.4, h=2.3, joins=("passage_right", "stair_hall")),
             dict(name="door_galley", u=0, w=1.4, h=2.3, joins=("galley", "stair_hall"))]
    C.divider(ship, HULL, s1, D1, C1, doors, inset=.27)
    for sg, n in ((1, "right"), (-1, "left")):
        a, b = sorted((sg*(core+.05), sg*(wall-.05)))
        ship.room(f"passage_{n}", "Passage", (a, Y(s0), D1), (b, Y(s1), C1), 1)
        C.divider(ship, HULL, sg*core, D1, C1, [dict(name=f"door_clinic_{n}", u=78, w=1.2, h=2.2, joins=("clinic", f"passage_{n}"))], True, (s0, s1), dado=1.1)
        C.divider(ship, HULL, sg*wall, D1, C1, [dict(name=f"door_cabin_{n}_{k+1}", u=s0+6.4*k+5.4, w=1.0, h=2.2, joins=(f"cabin_{n}_{k+1}", f"passage_{n}"), slide=-1) for k in range(4)], True, (s0, s1), dado=1.1)
        C.put(ship, C.rug(1.2, 24.0, .1), sg*8.3, Y(84.0), D1+.001)
        for k in range(4):
            a0 = s0+6.4*k
            if k:
                lim = (wall, 99) if sg > 0 else (-99, -wall)
                C.divider(ship, HULL, a0, D1, C1, span=lim, inset=.27, dado=1.1)
            lo, hi = sorted((sg*(wall+.05), sg*13.4))
            ship.room(f"cabin_{n}_{k+1}", f"Cabin {k*2+(1 if sg > 0 else 2)}", (lo, Y(a0+.05), D1), (hi, Y(a0+6.35), C1), 1)
            C.put(ship, C.bed(1.7, 2.05), sg*12.2, Y(a0+1.35), D1, 0, (1.8, 2.1, .5))
            C.put(ship, C.table(.24, .5), sg*10.95, Y(a0+.55), D1, 0, (.4, .4, .5))
            C.put(ship, C.lamp(), sg*10.95, Y(a0+.55), D1+.5)
            C.put(ship, C.armchair(), sg*12.8, Y(a0+4.1), D1, 90*sg, (.75, .65, .8))
            C.put(ship, C.wardrobe(1.4, 2.1, .5), sg*9.55, Y(a0+3.2), D1, -90*sg, (1.4, .52, 2.1))
            C.put(ship, C.basin(1.0), sg*11.4, Y(a0+6.05), D1, 180, (1.0, .46, .9))
            C.put(ship, C.toilet(), sg*12.9, Y(a0+5.9), D1, 180, (.45, .7, .8))
            C.put(ship, C.rug(1.8, 2.0, .14), sg*11.2, Y(a0+3.6), D1+.001)
            C.light(ship, f"light_cabin_{n}_{k+1}", sg*11.3, Y(a0+3.4), C1, 1.6, 7)
        for s in (76, 92):
            C.light(ship, f"light_passage_{n}_{s}", sg*8.3, Y(s), C1, 1.4, 9)
    C.divider(ship, HULL, 84.0, D1, C1, span=(-core, core), dado=1.1)
    ship.room("clinic", "Clinic", (-core+.05, Y(s0+.05), D1), (core-.05, Y(83.95), C1), 1)
    ship.room("galley", "Galley", (-core+.05, Y(84.05), D1), (core-.05, Y(s1-.05), C1), 1)
    for k in range(4):
        x = -5.1+3.4*k
        C.put(ship, C.bed(1.0, 2.0), x, Y(72.6), D1, 0, (1.1, 2.1, .5))
        C.put(ship, C.sideboard(.6, .9), x+1.4, Y(71.9), D1, 0, (.6, .46, .9))
        ship.term(f"bay_bed_{k+1}", (x, Y(73.9), D1+.9), "bed", (0, 1, 0))
    C.put(ship, C.sideboard(6.0, .92, .6, C.CHINA), 0, Y(83.4), D1, 180, (6.0, .64, .92))
    for x in (-3.4, 3.4):
        C.put(ship, C.galley(4.6, False), x, Y(89.4), D1, 0, (4.6, .6, .95))
        C.put(ship, C.galley(4.6), x, Y(84.45), D1, 0, (4.6, .6, .95))
        C.put(ship, C.sideboard(4.0, .95, .8, C.MARBLE), x, Y(93.0), D1, 0, (4.0, .85, .95))
    for n, a, b in (("clinic", s0, 84), ("galley", 84, s1)):
        ship.inside.join(rooms.floor(HULL, a+.06, b-.06, D1+.004, .3, "lining", True, xs=(-core+.05, core-.05)))
        lamps(ship, n, (-3.6, 3.6), ((a+b)/2,), C1, 4.0, 11)
    # stair hall
    C.salon(ship, HULL, "stair_hall", "Stair hall", s1, PIER(18), D1, C1, 1, hall, inset=.3, floor_hole=H0, ceil_hole=H1, beams=False)
    C.divider(ship, HULL, PIER(18), D1, C1, inset=.27, dado=1.1)
    guard(ship, H0, D1, 1)
    flight(ship, 6, 105.6, D1, D2, 5.8, -1)
    C.put(ship, C.rug(6.0, 9.0, .4), 0, Y(104.6), D1+.001)
    C.put(ship, C.ring_sofa(1.8, 200, 340), 0, Y(107), D1)
    C.solid_arc(ship, 0, Y(107), D1, 1.85, 200, 340)
    C.put(ship, C.table(.6, .45, C.MARBLE), 0, Y(107), D1, 0, (.9, .9, .45))
    for sg in (-1, 1):
        C.put(ship, C.sideboard(3.0, .9, .5), sg*7, Y(112.4), D1, 180, (3.0, .55, .9))
        C.put(ship, C.lamp(.6, .2), sg*7, Y(112.4), D1+.9)
        C.picture(ship, sg*7, Y(112.7), D1+1.8, 180, 1.8, .9, 20+sg)
    lamps(ship, "stair_hall", (-8.5, 0, 8.5), (100, 109), C1, 3.2)


def columns(ship, pts, z0, z1, r=.22):
    for x, s in pts:
        m = P.lathe([(r*1.7, 0), (r*1.7, .10), (r*1.15, .16), (r, .3), (r*.9, (z1-z0)*.7), (r*1.2, (z1-z0)-.5), (r*2.6, z1-z0)], ["walnut", C.BRASS, C.BRASS, pal(C.IVORY_C, .4), pal(C.IVORY_C, .4), C.BRASS], 20)
        C.put(ship, m, x, Y(s), z0, 0, (r*2.4, r*2.4, 2.0))


def tall_curtains(ship, wins, z0, h, top):
    if fine():
        for w in wins:
            for sg in (1, -1):
                for s in (w[0]-.24, w[1]+.24):
                    x = min(HULL.half_width(s, top, .42), HULL.half_width(s, z0+.1, .42))
                    ship.inside.join(C.curtain(h, .42).moved(chain(T(sg*x, Y(s), z0), rot("z", 90*sg))))


def grand_deck(ship):
    a, b, c = PIER(4), PIER(13), PIER(18)
    win = lambda p, q: [w for w in TALL if p < w[0] and w[1] < q]
    kw = dict(inset=.3)
    C.divider(ship, HULL, a, D2, C2, inset=.27, dado=3.1)
    # dining saloon: ten round tables of eight
    C.salon(ship, HULL, "dining", "Dining saloon", a, b, D2, C2, 2, win(a, b), **kw)
    C.divider(ship, HULL, b, D2, C2, [dict(name="door_dining", u=0, w=2.4, h=2.8, joins=("dining", "grand_hall"), slide=1)], inset=.27, dado=3.1)
    k = 0
    for i in range(5):
        for sg in (-1, 1):
            x, s = sg*(7.6 if i % 2 else 6.0), 72.2+i*5.2
            k += 1
            round_table(ship, x, Y(s), D2)
    C.put(ship, C.rug(4.2, 26.0, .4), 0, Y(82.5), D2+.001)
    C.put(ship, C.sideboard(6, 1.0, .6), 0, Y(68.5), D2, 0, (6, .65, 1.0))
    C.picture(ship, 0, Y(68.07), D2+2.6, 0, 6.0, 2.0, 12)
    for s in (75, 82.4, 89.8):
        C.put(ship, C.halo(1.7), 0, Y(s), C2)
        lamps(ship, f"dining_{int(s)}", (-8.2, 0, 8.2), (s,), C2, 5.5, 20)
    columns(ship, [(sg*3.2, s) for sg in (-1, 1) for s in (75, 82.4, 89.8)], D2, C2)
    # grand hall
    C.salon(ship, HULL, "grand_hall", "Grand hall", b, c, D2, C2, 2, win(b, c), floor_hole=H1, ceil_hole=H2, **kw)
    guard(ship, H1, D2, -1)
    flight(ship, -6, 100.0, D2, D3, 8.1)
    C.put(ship, C.rug(5.0, 12.0, .4), 0, Y(104.8), D2+.001)
    for sg in (-1, 1):
        C.put(ship, C.sofa(3.0), sg*12.4, Y(104.8), D2, 90*sg, (3.0, .74, .8))
        C.put(ship, C.plant(1.5), sg*11.6, Y(111.6), D2, 0, (.36, .36, .9))
        C.put(ship, C.plant(1.5), sg*2.6, Y(98), D2, 0, (.36, .36, .9))
    C.put(ship, orrery(), 0, Y(104.8), D2)
    ship.solid((0, Y(104.8), D2+.5), (2.8, 2.8, 1.0), kind="furniture")
    C.put(ship, C.halo(2.4), 0, Y(104.8), C2)
    lamps(ship, "grand_hall", (-9.5, 0, 9.5), (100.5, 109), C2, 5.5, 20)
    # long bar and card room
    C.salon(ship, HULL, "card_room", "Card room", c, G0, D2, C2, 2, win(c, G0), **kw)
    C.divider(ship, HULL, c, D2, C2, [dict(name="door_cards", u=0, w=2.4, h=2.8, joins=("grand_hall", "card_room"))], inset=.27, dado=3.1)
    C.put(ship, C.bar(9.0), 10.0, Y(124.2), D2, 90, (9.0, .7, 1.1))
    C.put(ship, C.sideboard(9.0, .95, .5), 12.3, Y(124.2), D2, 90, (9.0, .55, .95))
    if fine():
        ship.inside.join(C.bottles(50, 6, 8.4).turned("z", 90).at(12.3, Y(124.2), D2+.95))
    for i in range(7):
        C.put(ship, C.stool(), 9.2, Y(120.6+i*1.2), D2, 0, (.3, .3, .74))
    for i, (x, s) in enumerate(((-8.6, 116.4), (-8.6, 121.6), (-8.6, 126.8), (-8.6, 132), (-3.6, 119), (-3.6, 129.4), (3.4, 119), (3.4, 129.4))):
        C.put(ship, C.rug(2.8, 2.8, .2), x, Y(s), D2+.001)
        C.put(ship, C.table(.55, .7), x, Y(s), D2, 0, (.8, .8, .7))
        C.put(ship, C.lamp(.36, .13), x, Y(s), D2+.7)
        for q in range(4):
            t = math.radians(45+90*q)
            C.put(ship, C.armchair(), x+1.15*math.cos(t), Y(s)+1.15*math.sin(t), D2, 45+90*q+90, (.7, .62, .8))
    for s in (118, 130):
        C.put(ship, C.halo(1.4), 0, Y(s), C2)
        lamps(ship, f"cards_{s}", (-8.6, 0, 9.4), (s,), C2, 5.5, 20)
    columns(ship, [(sg*6.0, s) for sg in (-1, 1) for s in (118, 130)], D2, C2)
    # the saloon under the glass
    C.salon(ship, HULL, "saloon", "Saloon", G0, 162.0, D2, C2, 2, (), sides=(), light=False, beams=False, ceil="skip", inset=.3)
    C.divider(ship, HULL, G0, D2, C2, [dict(name="arch_saloon", u=0, w=4.0, h=3.4, leaf=False, joins=())], inset=.3, dado=3.6)
    if fine():                          # the deck runs on to the tip, past the rail, so nobody looks down into bare hull
        z, m = D2-.01, C.Mesh()
        ss = list(np.linspace(161.8, HULL.s1-.05, 16))
        w = [max(.02, HULL.half_width(s, z)-.03) for s in ss]
        m.v = [(x, Y(s), z) for s, k in zip(ss, w) for x in (-k, k)]
        m.f = [((2*i, 2*i+1, 2*i+3, 2*i+2), "parquet", False, None) for i in range(len(ss)-1)]
        ship.inside.join(m)
    C.side_solids(ship, HULL, G0, 162.0, D2, C2, .3, piece=1.4)
    ship.solid((0, Y(162.2), D2+1.2), (19.6, .3, 2.4))
    C.put(ship, C.rug(7.0, 13.0, .5), 0, Y(149), D2+.001)
    for s in (144.5, 153.5):
        C.put(ship, C.ring_sofa(2.2, 30, 150), 0, Y(s), D2)
        C.put(ship, C.ring_sofa(2.2, 210, 330), 0, Y(s), D2)
        C.solid_arc(ship, 0, Y(s), D2, 2.25, 30, 150)
        C.solid_arc(ship, 0, Y(s), D2, 2.25, 210, 330)
        C.put(ship, C.table(.8, .42, C.MARBLE), 0, Y(s), D2, 0, (1.2, 1.2, .42))
        C.put(ship, C.lamp(.5, .18), 0, Y(s), D2+.42)
        ship.lamp(f"light_saloon_{int(s)}", (0, Y(s), D2+3.0), "#FFD9A8", 9.0, 16)
    for sg in (-1, 1):
        for i, s in enumerate((139, 143, 147, 151)):
            x = HULL.half_width(s, D2+.4, .3)-1.6
            C.put(ship, C.armchair(), sg*x, Y(s-.75), D2, -90*sg+35*sg, (.75, .65, .8))
            C.put(ship, C.armchair(), sg*x, Y(s+.75), D2, -90*sg-35*sg, (.75, .65, .8))
            C.put(ship, C.table(.3, .5), sg*(x+.5), Y(s), D2, 0, (.4, .4, .5))
            C.put(ship, C.lamp(), sg*(x+.5), Y(s), D2+.5)
        C.put(ship, C.plant(1.8), sg*4.0, Y(136.6), D2, 0, (.36, .36, .9))
    tall_curtains(ship, win(a, G0), D2+.12, 4.4, 2.4)


def round_table(ship, x, y, z, n=8):
    m = C.table(.95, .75).join(P.cyl(.93, .012, C.CHINA, 32).at(z=.751)).join(C.lamp(.36, .12).at(0, 0, .763))
    for k in range(n):
        t = 360*k/n+22.5
        m.join(C.chair().at(0, -1.12, 0).turned("z", t))
        if fine():
            m.join(P.lathe([(.12, 0), (.125, .012), (0, .008)], C.CHINA, 12).at(0, -.68, .765).turned("z", t))
            m.join(P.lathe([(.03, 0), (.004, .08), (.032, .11), (.03, .17)], "glassclear", 6).at(.15, -.58, .765).turned("z", t))
    C.put(ship, m, x, y, z)
    ship.solid((x, y, z+.4), (2.2, 2.2, .8), None, kind="furniture")


def bridge_deck(ship):
    a, b = PIER(13), PIER(19)
    win = lambda p, q: [w for w in UPPER if p < w[0] and w[1] < q]
    C.divider(ship, HULL, a, D3, C3, inset=.27)
    C.salon(ship, HULL, "library", "Library", a, b, D3, C3, 3, win(a, b), inset=.3, floor_hole=H2, beams=False)
    guard(ship, H2, D3, 1)
    for x in (-9.5, -6.2, -2.6, 2.6, 6.2, 9.5):
        C.put(ship, books(2.6, 2.4, int(x*10)), x, Y(a+.3), D3, 0, (2.6, .4, 2.4))
    for sg in (-1, 1):
        s = 106 if sg > 0 else 113
        C.put(ship, C.rug(4.0, 4.0, .3), sg*8, Y(s), D3+.001)
        C.put(ship, C.table(.5, .5), sg*8, Y(s), D3, 0, (.8, .8, .5))
        C.put(ship, C.lamp(.5, .18), sg*8, Y(s), D3+.5)
        for q in range(4):
            t = math.radians(90*q)
            C.put(ship, C.armchair(), sg*8+1.4*math.cos(t), Y(s)+1.4*math.sin(t), D3, 90*q+90, (.75, .65, .8))
    C.put(ship, C.rug(6.5, 13.0, .4), 0, Y(107), D3+.001)
    C.put(ship, C.dining_table(5.0, 1.5), 0, Y(107), D3, 0, (1.5, 5.0, .78))
    for k in range(4):
        for sg in (-1, 1):
            C.put(ship, C.chair(), sg*1.0, Y(105.2+k*1.2), D3, 90*sg, (.45, .45, .8))
    # winter garden
    C.salon(ship, HULL, "garden", "Winter garden", b, G0, D3, C3, 3, win(b, G0), inset=.3, floor="lining", low=pal("#3F5A4C", .7), beams=False)
    C.divider(ship, HULL, b, D3, C3, [dict(name="door_garden", u=0, w=1.8, h=2.3, joins=("library", "garden"))], inset=.27)
    rng = np.random.default_rng(12)
    C.put(ship, orchard(rng), 0, Y(125.6), D3)
    ship.solid((0, Y(125.6), D3+.6), (3.9, 3.9, 1.2), kind="furniture")
    for sg in (-1, 1):
        for s in (119.5, 125.5, 131.5):
            bed = P.box(3.2, 4.2, .5, "walnut", .02, (0, 0, .25)).join(P.box(3.0, 4.0, .02, pal("#2E2219", .95), 0, (0, 0, .5)))
            for _ in range(16 if fine() else 4):
                bed.join(C.plant(.7+1.0*rng.random()).turned("z", 360*rng.random()).at(rng.uniform(-1.3, 1.3), rng.uniform(-1.8, 1.8), .26))
            C.put(ship, bed, sg*7.4, Y(s), D3, 0, (3.2, 4.2, 1.2))
            C.put(ship, C.sofa(1.8), sg*4.6, Y(s), D3, 90*sg, (1.8, .74, .8))
    # bridge: a gallery above the saloon, open at the front
    end = 151.0
    C.salon(ship, HULL, "bridge", "Bridge", G0, end, D3, C3, 3, (), inset=.9, sides=(), light=False, beams=False, ceil="skip")
    ship.inside.join(rooms.floor(HULL, G0, end, D3-.28, .87, pal(C.IVORY_C, .6), False))
    C.divider(ship, HULL, G0, D3, C3, [dict(name="door_bridge", u=0, w=1.6, h=2.3, joins=("garden", "bridge"), airtight=True)], inset=.3)
    edge = [s for s in np.linspace(G0+.2, end, 8)]
    for sg in (-1, 1):
        C.rail(ship, [(sg*(HULL.half_width(s, D3, 1.0)), Y(s)) for s in edge], D3)
        ship.inside.join(P.tube([(sg*HULL.half_width(s, D3, .88), Y(s), D3-.14) for s in edge], .14, C.BRASS, 8))
    w = HULL.half_width(end, D3, 1.0)
    C.rail(ship, [(-w, Y(end-.05)), (w, Y(end-.05))], D3)
    ship.inside.join(P.box(2*w+.3, .1, .28, C.BRASS, .02, (0, Y(end), D3-.14)))
    C.put(ship, C.rug(5.0, 8.0, .4), 0, Y(142), D3+.001)
    C.console(ship, "helm", 0, Y(149.7), D3, 3.0, .66, 5, .5, 55)
    for sg, n in ((-1, "left"), (1, "right")):
        C.console(ship, n, sg*3.8, Y(148.6), D3, 1.8, .7, 3, .5, 55)
    for x, s, n, role in ((0, 148.6, "seat_pilot", "pilot"), (-3.8, 147.5, "seat_scanner", "scanner"), (3.8, 147.5, "seat_watch", "crew")):
        C.put(ship, C.seat(), x, Y(s), D3, 0, (.52, .5, .55))
        ship.seat(n, (x, Y(s), D3+.52), (x, Y(s+.07), D3+1.24), role)
    C.yoke(ship, 0, Y(149.42), D3+.68)
    C.put(ship, C.table(1.1, .9, C.MARBLE), 0, Y(142.5), D3, 0, (1.7, 1.7, .9))
    C.bay(ship, "scanner", -4.5, Y(136.5), D3, 0, 1.8, 2.0, 1.0)
    lamps(ship, "library", (-8.5, 0, 8.5), (101, 111), C3, 3.6)
    lamps(ship, "garden", (-7.4, 0, 7.4), (121, 130.5), C3, 3.8)
    for k, s in enumerate((139, 146)):
        ship.lamp(f"light_bridge_{k+1}", (0, Y(s), D3+2.2), "#FFD9A8", 5.5, 14)


def orchard(rng):
    """Round planter with a small tree, benches of walnut round it."""
    m = P.lathe([(1.5, 0), (1.5, .5), (1.95, .5), (1.95, .44), (1.55, .43)], "walnut", 40).join(P.cyl(1.5, .02, pal("#2E2219", .95), 32).at(z=.44))
    m.join(P.tube([(0, 0, .4), (.06, .03, 1.1), (-.04, .05, 1.7), (.02, 0, 2.1)], .07, pal("#5B4634", .9), 8, .3))
    for k in range(40 if fine() else 8):
        a, q, z = 2.4*k, .25+.75*rng.random(), 1.75+.85*rng.random()
        m.join(P.slab([(-.02, 0), (.02, 0), (.14, .22), (0, .46), (-.14, .22)], -.003, .003, C.LEAF).turned("x", 20+50*rng.random()).turned("z", 57.3*a).at(q*math.cos(a), q*math.sin(a), z))
        if k % 4 == 0:
            m.join(P.rod((0, 0, 1.6), (q*math.cos(a), q*math.sin(a), z), .018, pal("#5B4634", .9), 5))
    for k in range(10):
        m.join(C.plant(.6+.4*rng.random()).at(1.15*math.cos(.63*k), 1.15*math.sin(.63*k), .22))
    return m


def books(w, h, seed):
    rng = np.random.default_rng(abs(seed))
    m = P.box(w, .36, h, "walnut", .015, (0, -.02, h/2))
    cols = ("#5A2A1E", "#2F4238", "#7A5A32", "#2C3440", "#8A7A5C", "#4A1F1F")
    pages, step = pal("#D9CDB2", .85), (h-.2)/5
    def book(t, k, c):                                             # spine, two sides and an open top: the rest is never seen
        a, b, e, y0, y1 = -t/2, t/2, .004, .158, .224
        v = [(a, y0, 0), (a, y1, 0), (b, y1, 0), (b, y0, 0), (a, y0, k), (a, y1, k), (b, y1, k), (b, y0, k),
             (a+e, y0, k), (a+e, y1-e, k), (b-e, y1-e, k), (b-e, y0, k)]
        q = Mesh().add(v, [(4, 5, 1, 0), (5, 6, 2, 1), (6, 7, 3, 2), (8, 9, 5, 4), (9, 10, 6, 5), (10, 11, 7, 6)], c)
        return q.join(Mesh().add([(x, y, z-.003) for x, y, z in v[8:]], [(3, 2, 1, 0)], pages))
    for r in range(5):
        z = .12+r*step
        m.join(P.box(w-.1, .012, step-.05, DARK, 0, (0, .152, z+step/2-.02)))
        x, tall, tip = -w/2+.055, 0, 0
        while True:
            t, k = .034+.040*rng.random(), step*(.55+.25*rng.random())
            if tip:                                                # the second of a leaning pair
                turn, tip = tip, 0
            elif tall and rng.random() < .09:                      # one tips against the book before it
                turn = tip = math.radians(rng.uniform(5, 11))
                x += min(tall, k*math.cos(turn))*math.tan(turn)
            else:
                turn = 0
            if x+t/math.cos(turn)+.004 > w/2-.055:
                break
            m.join(book(t-.002, k, pal(cols[int(rng.integers(6))], .7)).at((t-.002)/2, 0, 0).turned("y", -math.degrees(turn)).at(x, 0, z))
            x, tall = x+t/math.cos(turn), k
        m.join(P.box(w-.06, .10, .010, "walnut", 0, (0, .20, z-.005)))
        m.join(P.rod((-w/2+.04, .243, z+.055), (w/2-.04, .243, z+.055), .004, C.BRASS, 6))      # holds them in when the ship turns
        for x in (-w/2+.04, 0, w/2-.04):
            m.join(P.box(.010, .008, .060, C.BRASS, 0, (x, .243, z+.030)))
    return m


def build():
    ship = Ship("nocturne", "Calloway & Finch", LENGTH, GROUND, flies=("vtol",))
    ship.atlas, hull, regs, keel = paint()
    outside(ship, hull.uv, regs, keel.uv)
    if fine():
        arrivals_deck(ship)
        cabin_deck(ship)
        grand_deck(ship)
        bridge_deck(ship)
    else:                                                          # only moving outside parts matter from afar
        gangway(ship)
    for k, (y, side) in enumerate(((22.5, "up"), (-22.5, "down"))):
        guns.turret(ship, f"turret_{k+1}", (0, y), "Fine Line", 6, "Calloway", side, scale=1.25)
    for k, (side, *at) in enumerate((("right", 47.2, -8), ("left", 15.8, -8), ("right", -15.8, -8), ("left", -47.2, -8))):
        guns.turret(ship, f"guard_{k+1}", at, "Lash", 4, "Calloway", side, scale=1.3)
    return C.finish(ship)
