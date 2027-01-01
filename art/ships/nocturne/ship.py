"""Calloway & Finch Nocturne, 180 m liner on two slim outrigger keels. It lowers itself on eight lift rockets
in the keels, so the guests feel nothing. Sizes, feet and lift engines follow data/ships/nocturne.ron."""
import functools
import math
import types
import numpy as np
from shipkit import guns, Atlas, Hull, Ship, T, chain, detail, fine, fittings as F, prims as P, rooms, rot, set_round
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
DEEP = types.SimpleNamespace(o=ORIGIN, s0=HULL.s0, s1=HULL.s1, half_width=lambda s, z, d=0: HULL.half_width(s, z, d+.25))      # the sails' roots go well into the skin
NOSE = C.Nose(HULL, G0, G1, BELT, QTOP)
RAMP = (88.0, 98.0)
BELLY = -8.4

SIDE = [((11.0, Y(47), .3), (7.0, Y(14), 1.0), 1.7), ((14, Y(36), .7), (14, Y(10.5), 1.1), 1.2), ((18.5, Y(22.5), 2.1), (18.5, Y(6.8), 2.3), .6), ((21.95, Y(10.5), 4.2), (21.95, Y(3.6), 4.2), .15)]
FIN = [((3.6, Y(40), 11.6), (1.8, Y(10), 7.4), 1.7), ((6.2, Y(28), 14.6), (6.2, Y(8), 13.3), 1.1), ((8.6, Y(17.5), 17.6), (8.6, Y(5.4), 17.1), .6), ((10.6, Y(9), 19.9), (10.6, Y(3.2), 19.8), .15)]
SPANELS = [(.26, .46, .13, .84), (.48, .68, .14, .84), (.70, .88, .16, .82)]
FPANELS = [(.24, .46, .15, .82), (.48, .68, .15, .82), (.70, .88, .17, .80)]


KEEL_BELLY = -9.3


class Keel(Hull):
    """One of the slim keels beside the main hull."""
    def __init__(self, sg):
        super().__init__([(13, .5, -8.2, -6.9, -7.6, 2, 2), (24, 1.9, -9.55, -5.5, -7.6, 2, 2.4), (60, 2.4, -9.8, -5.2, -7.5, 2, 2.6),
                          (122, 2.4, -9.8, -5.2, -7.5, 2, 2.6), (155, 1.95, -9.6, -5.5, -7.6, 2, 2.4), (169, .7, -8.4, -7.0, -7.7, 2, 2)], ORIGIN, round_nose=6)
        self.x = 13.0*sg

    def point(self, s, q, out=0.0):
        p = super().point(s, q, out)
        return (p[0]+self.x, p[1], p[2])


def tucked(p, sg):
    """The keels run through the turn of the hull. Whatever lies inside it is folded back against the skin, out of the cabins."""
    s = p[1]+ORIGIN
    w = float(HULL.half_width(s, p[2]))-.06 if HULL.s0 < s < HULL.s1 else 0
    return (sg*w, p[1], p[2]) if w > 0 and abs(p[0]) < w else p


def keel_floor(k, s, x):
    """Height of a keel's skin x metres from its middle line."""
    return max(p[2] for p in (k.point(s, q) for q in np.linspace(0, .25, 200)) if abs(p[0]-k.x) <= x)


def mirror(rows):
    return [((-l[0], *l[1:]), (-t[0], *t[1:]), k) for l, t, k in rows]


@functools.cache
def paint():
    at = Atlas(8192, 4096, C.IVORY_C, .28, seed=180)
    at.px_per_m = 40
    hull = at.region(8180, 2500, (0, 180), (0, 1))
    C.paint_hull(hull, HULL, [12, 22, 34, 46, PIER(0), PIER(4), PIER(9), PIER(13), PIER(18), G0, 147, 158, 168])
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
    return at, hull, regs, keel


def clamshell(ship, hull, name, s0, s1, half, uv, group, depth, end=.3, cap=True, thick=.06, aft=True):
    """Two doors that meet under the keel line. Returns the holes."""
    q = half/hull.perimeter((s0+s1)/2)
    holes = [(s0, s1, 0, q), (s0, s1, 1-q, 1)]
    for k, h in enumerate(holes):
        C.belly_hole(ship, hull, f"{name}_{k+1}", *h, uv, group, depth, 95, 0, end, True, cap, thick, belly=BELLY if hull is HULL else KEEL_BELLY)
    C.bay_box(ship, hull, s0, s1, q, depth, cap, aft)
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
                C.window(ship, HULL, h, uv, r, .10 if wins is not PORTS else .06, .30, inner=C.CREAM if used(w, wins) else None, bead=bead)
                holes.append(h)
                if not used(w, wins):                              # rooms nobody can enter: drawn curtains, some with a light on
                    out.join(HULL.skin([h[0]-.1, h[1]+.1], [h[2]-.002, h[3]+.002], "lightwarm" if lit.random() < .3 else pal("#CDB891", .9), None, (), -.28))
    holes += clamshell(ship, HULL, "gear_door_nose", 133.6, 147.0, 1.5, uv, "gear", 3.2)
    C.leg(ship, "gear_nose", (0, 55.8, -9.7), (0, 55.8, GROUND), 1.0, .6, .3, wheels=2)
    holes += clamshell(ship, HULL, "hatch_gangway", RAMP[0]+.6, RAMP[1]+.2, 1.75, uv, "door_entry", 2.2, .35, False, .1, False)
    step = (1.6, 6.0, 9.0)[detail()]
    sl = HULL.lines(step, sorted({e for h in holes for e in h[:2] if e < G0}), HULL.s0, G0)
    b, t = NOSE.belt(G0), QTOP
    ql = HULL.qlines((80, 28, 16)[detail()], sorted({round(e, 6) for h in holes for e in h[2:]}|{b, t, 1-b, 1-t, .5}))
    # the nose leg's doors straddle the glass line, so the skin aft of it is cut there too
    nose_doors = [h for h in holes if h[1] > G0]
    aft = [h for h in holes if h[1] <= G0]+[(h[0], G0, h[2], h[3]) for h in nose_doors]
    skin = HULL.skin(sl, ql, "paint", uv, aft)
    k = Keel(1)                                                   # the hull stops where it is buried in the keels, whose bays are there
    sunk = lambda x, y, z: k.s0 < y+ORIGIN < k.s1 and abs(abs(x)-k.x) < k.half_width(y+ORIGIN, z)-.05
    buried = [sunk(*p) for p in skin.v]
    skin.f = [f for f in skin.f if not all(buried[i] for i in f[0])]
    clear_bays(skin, k)
    out.join(C.tiled(skin, HULL, BELLY))
    out.join(P.slab([HULL.point(5, q)[::2] for q in ql[:-1]], 0, .1, C.COPPER).moved(chain(T(0, Y(5), 0), rot("x", 90))))
    NOSE.build(ship, uv, (1.5, 3.6, 8.0)[detail()], (138.6, 141.8, 145, 148.2, 151.4, 154.6, 157.8, 161, 164.2, 167.4, 170.6, 173.6), 5, .07, inset=.3,
               cut=[(G0, h[1], h[2], h[3]) for h in nose_doors], belly=BELLY)
    first = len(out.f)
    C.trim(ship, HULL, BELT, BELLY, 7, G0, 8, holes, .09, .025)
    out.f[first:] = [f for f in out.f[first:] if not all(sunk(*out.v[i]) for i in f[0])]
    for z in (3.5, 6.75):
        C.stripe(ship, HULL, z, .055, C.GILT, 50, G0, holes, .006)
    C.stripe(ship, HULL, BELT-.30, .035, C.COPPER, G0, 176, holes, .006)
    if fine():
        b, t = NOSE.belt(G0), QTOP                                  # a lap behind the joint between the nose and the rest
        for q0, q1 in ((0, b), (t, 1-t), (1-b, 1)):
            out.join(C.tiled(HULL.skin([G0-.05, G0+.004], list(np.linspace(q0, q1, 16)), "paint", uv, nose_doors, -.006), HULL, BELLY))
    plain, letters = len(out.v), len(out.f)
    C.lettering(ship, HULL, "NOCTURNE", 1.35, 151, -4.4, gap="  ", out=.008)
    if detail() < 2:
        g = C.parts.letters(" ".join("CALLOWAY & FINCH"), .50, C.INK, C.SERIF)
        C.parts.cut(g, C.INK, ((0, 1, 0), 0.0), only=C.INK)
        for port in (False, True):
            out.join(C.parts.on_skin(g, HULL, 38, HULL.q_at(38, -4.4, port), port, .008))
    lay_on(out, plain, letters)
    C.main_engine(ship, 1, 0, Y(0), 3.0, 3.5, 7.5)
    n_lift = 0
    for sg, n in ((1, "right"), (-1, "left")):
        k = Keel(sg)
        kh = []
        for y in (64.8, 32.4, -32.4, -64.8):
            n_lift += 1
            s = y+ORIGIN
            lip = max(keel_floor(k, s+a, 1.36) for a in (-1.3, 0, 1.3))
            out.join(C.nozzle(1.25, 1.5, 23).at(13.0*sg, y, lip+.10))
            ship.engine(f"engine_lift_{n_lift}", (13.0*sg, y, -9.6), (0, 0, -1), 1.25, "lift")
            ship.solid((13.0*sg, y, -9.0), (2.1, 2.1, .5))           # nobody climbs further up the bell
            kh += clamshell(ship, k, f"hatch_lift_{n_lift}", s-1.6, s+1.6, 1.4, kuv, "lift", 1.2, 1.0, True, .06)
        for y, m in ((0.0, "mid"), (-39.6, "aft")):
            s = y+ORIGIN
            kh += clamshell(ship, k, f"gear_door_{m}_{n}", s-12.6, s+.9, 1.35, kuv, "gear", 2.7)
            C.leg(ship, f"gear_{m}_{n}", (13.0*sg, y, -8.35), (15.1*sg, y, GROUND), 1.0, .5, .3, (0, -1, .01), wheels=2)
        for s0, s1 in ((120.8, 124.0), (77.4, 90.9)):              # amidships the hull's skin comes down to the bays' inner edge: a dark lip behind that joint
            x, z = 11.66*sg, KEEL_BELLY-.24
            out.add([(x, Y(s0), z), (x, Y(s1), z), (x-.45*sg, Y(s1), z), (x-.45*sg, Y(s0), z)], [(0, 1, 2, 3)[::-sg]], C.DARK)
        kl = k.lines((3.0, 9, 16)[detail()], sorted({e for h in kh for e in h[:2]}))
        kq = k.qlines((36, 12, 8)[detail()], sorted({round(e, 6) for h in kh for e in h[2:]}))
        skin = C.tiled(k.skin(kl, kq, "paint", kuv, kh), k, KEEL_BELLY)
        flat = [tucked(p, sg) for p in skin.v]
        skin.f = [f for f in skin.f if not all(flat[i] is not skin.v[i] for i in f[0])]      # nothing is left of the keel inside the hull
        edge = 13-abs(k.point(90, 1.37/k.perimeter(90))[0]-k.x)      # beside a bay they fold back to its edge at most, not into it
        flat = [(sg*min(abs(p[0]), edge), *p[1:]) if p is not q and p[2] < -8.5 and any(h[0]-.01 < p[1]+ORIGIN < h[1]+.01 for h in kh) else p for p, q in zip(flat, skin.v)]
        skin.v = flat
        out.join(skin)
        ring = [k.point(k.s0+.02, q) for q in np.linspace(0, 1, (25, 13, 7)[detail()])[:-1]]      # copper plate over the tail
        mid = np.mean(ring, 0)
        out.add([*ring, mid], [(i, (i+1) % len(ring), len(ring)) for i in range(len(ring))], C.COPPER)
        for z, w_, c in ((-7.5, .06, C.GILT), (-7.62, .025, C.COPPER)):
            C.stripe(ship, k, z, w_, c, 16, 166, kh, .006, sides=(sg,))
        for s0, s1 in ((20, 34), (146, 158)):                      # blades that carry the keel ends
            blade = C.Sail([((13.0*sg, Y(s1), -6.6), (13.0*sg, Y(s0), -6.6), .8), ((5.0*sg, Y(s1-1), -3.6), (5.0*sg, Y(s0+3), -3.6), 1.0)], (0, 0, 1))
            blade.build(ship, f"blade_{n}_{s0}", up_uv=lambda a, c: kuv(60+a, .35+.1*c), low_uv=lambda a, c: kuv(60+a, .35+.1*c))
        sail = C.Sail(SIDE if sg > 0 else mirror(SIDE), hull=DEEP)
        sail.build(ship, n, (), SPANELS, regs["sideup"].uv, regs["sidelow"].uv, side=n)
        fin = C.Sail(FIN if sg > 0 else mirror(FIN), (sg, 0, 0), meet=HULL)
        fin.build(ship, "fin_"+n, (), FPANELS, regs["finup"].uv, regs["finlow"].uv, side=n)
        for nm, p in ((f"light_nav_{n}", (21.92*sg, Y(7), 4.2)), (f"light_nav_keel_{n}", (13*sg, Y(168.4), -7.6))):
            C.nav(ship, nm, p, (sg, 0, 0) if "keel" not in nm else (0, 1, 0), "lightgreen" if sg > 0 else "lightred", "#54F08A" if sg > 0 else "#FF3A26", .18)
        C.dock_ring(ship, HULL, 49.0, Q(49, 5.2, sg < 0), 1.5)
        ship.shape(f"keel_{n}", [k.point(s, q) for s in (14, 30, 90, 150, 168) for q in (.05, .25, .5, .75, .95)])
        ship.shape(f"sail_{n}", [(sg*p[0], p[1], p[2]+d) for l, t_, kk in (SIDE[0], SIDE[2], SIDE[3]) for p in (l, t_) for d in (-kk/2, kk/2)])
    C.nav(ship, "light_nav_top", (0, Y(100), HULL.params(100)[2]), (0, 0, 1), "light", "#FFF4E0", .2)
    C.jets(ship, HULL, [(f"{a}_{b}", s, v) for a, s in (("fore", 165), ("aft", 14)) for b, v in
                        (("right", .2), ("left", .8), ("down_right", .07), ("down_left", .93))]+[("aft_up_right", 14, .4), ("aft_up_left", 14, .6)], .22)
    if detail() < 2:                                               # skylight ribs and an aerial spine along the roof
        ridge = [HULL.point(s, .5, .05) for s in np.linspace(46, 132, 20)]
        out.join(P.tube(ridge, .10, C.BRASS, 6))
        for a, b in (ridge[1::-1], ridge[-2:]):
            out.join(P.lathe([(.10, 0), (.15, .02), (.15, .10), (.09, .20), (0, .24)], C.BRASS, 12).moved(P.between(b, 2*np.array(b)-a)))
    ship.shape("hull", [HULL.point(s, v) for s in (5, 25, 60, 115, 150, 170, 179) for v in (.02, .13, .25, .38, .5, .62, .75, .87)])


def roof_edge(ship):
    """Closes the slot between the nose's roof and its lining, above the glass."""
    ss = [s for s in NOSE.lines(1.5) if s <= G1+1e-6]
    deep = lambda s: -.03-.27*max(0, 1-((s-G0)/(G1-G0))**4)-.01
    for port in (False, True):
        a, b = ([C.skin_at(HULL, s, 1-NOSE.top(s) if port else NOSE.top(s), f(s)) for s in ss] for f in (deep, lambda s: -.003))
        ship.inside.join(C.cloth(a+b, [(i, len(ss)+i, len(ss)+i+1, i+1) for i in range(len(ss)-1)], C.BRASS))


def clear_bays(skin, k):
    """The hull's skin runs through the keels. Cut it away inside their bays."""
    for y, a, b, half, deep in [(y, 1.6, 1.6, 1.4, 1.2) for y in (64.8, 32.4, -32.4, -64.8)]+[(y, 12.6, .9, 1.35, 2.7) for y in (0, -39.6)]:
        s = y+ORIGIN+(b-a)/2
        w = min(abs(k.point(e, half/k.perimeter(s))[0]-k.x) for e in (y-a+ORIGIN, s, y+b+ORIGIN))-.05      # a hair under the doors' edges, so no slit shows
        top = k.point(s, 0)[2]+deep+.05
        for sg in (1, -1):
            C.parts.cut(skin, "gone", ((0, 1, 0), y-a+.01), ((0, -1, 0), .01-y-b), ((sg, 0, 0), 13-w), ((-sg, 0, 0), -13-w), ((0, 0, -1), -top))
    skin.f = [f for f in skin.f if f[1] != "gone"]


def lay_on(out, v0, f0, up=.006):
    """Move the lettering (everything from point v0, face f0 on) onto the flat faces of the skin under it."""
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
    if len(out.v) == v0:
        return
    near = [f[0] for f in out.f[:f0] if f[1] in ("paint", "tile")]
    tree = BVHTree.FromPolygons([Vector(p) for p in out.v[:v0]], near)
    for i in range(v0, len(out.v)):
        at, n, *_ = tree.find_nearest(Vector(out.v[i]), .2)
        if at:
            out.v[i] = tuple(at+n*up)


def used(w, wins):
    """Does a walkable room lie behind this window?"""
    lo, hi = {id(TALL): (PIER(4), G0), id(UPPER): (PIER(13), G0), id(PORTS): (PIER(5), PIER(18))}[id(wins)]
    return lo < (w[0]+w[1])/2 < hi


def gangway(ship):
    """A cleated gangway: the first half swings down through the belly, the second slides out of it, and handrails rise out of both."""
    s0, s1 = RAMP
    a, L, W = 33.0, s1-s0-.15, 2.6
    drop = D0-GROUND
    total = drop/math.sin(math.radians(a))
    top = ship.part("door_entry", (0, Y(s0), D0))
    low = ship.part("door_entry_lower", (0, Y(s0), D0), parent="door_entry")
    for part, z, w, name, begin in ((top, 0, W, "door_entry", .72), (low, -.18, W-.24, "door_entry_lower", .90)):
        b = 0 if part is top else .4                               # the lower half starts clear of the hinge
        m = C.box(w-.1, L-b, .10, "parquet", .01, (0, (L+b)/2, z-.05))
        for x in (-1, 1):
            m.join(C.box(.06, L-b, .26, C.BRASS, .012, (x*(w/2-.03), (L+b)/2, z-.05))).join(C.box(.012, L-b-.3, .03, "lightwarm", 0, (x*(w/2-.066), (L+b)/2, z+.045)))
        for k in range(int(L/.45)):
            m.join(C.box(w-.16, .05, .018, C.BRASS, .005, (0, .3+k*.45, z+.008))) if .3+k*.45 > b else None
        if fine():
            for k in range(1, 5):                                  # bearers underneath
                m.join(C.box(w-.14, .08, .10, "darkmetal", .01, (0, k*L/5, z-.15)))
        m.join(C.rod((-w/2+.04, L, z-.05), (w/2-.04, L, z-.05), .05, C.BRASS, 12))
        part.join(m)
        if detail() < 2:
            for sg, n in ((1, "right"), (-1, "left")):
                r, x = C.Mesh(), sg*(w/2+(.035 if part is top else -.10))
                ys = np.linspace(1.0 if part is top else L*.38, L-.3, 6 if part is top else 4)
                for y in ys:
                    r.join(C.rod((x, y, z-1.04), (x, y, z-.02), .020, C.BRASS, 10))
                r.join(C.tube([(x, ys[0]-.18, z-.08), (x, ys[0], z-.01), (x, ys[-1], z-.01), (x, ys[-1]+.18, z-.08)], .032, "walnut", 12, .08))
                for h in (.38, .70):
                    r.join(C.rod((x, ys[0], z-1.04+h), (x, ys[-1], z-1.04+h), .010, C.CORD, 8))
                rail = ship.part(f"{name}_rail_{n}", (0, Y(s0), D0), parent=name)
                rail.join(r)
                ship.moves(rail, "door_entry", slide=.98, axis="z", start=begin, end=min(1, begin+.12))
    ship.moves(top, "door_entry", turn=-a, axis="x", start=.35, end=.72)
    ship.moves(low, "door_entry", slide=total-L, axis="y", start=.68, end=.90)
    ship.door("door_entry", (0, Y(s0+.6), D0), (W, 2.4), ("arrivals", "outside"), airtight=True, seconds=9)
    ca, sa = math.cos(math.radians(a)), math.sin(math.radians(a))
    c = np.array((0, Y(s0)+total/2*ca, D0-total/2*sa))-np.array((0, .05*sa, .05*ca))
    ship.solid(tuple(c), (W, total, .1), rot("x", -a), "ramp", "door_entry", "open")
    ship.solid((0, Y((s0+s1)/2), D0-.06), (3.2, s1-s0, .12), kind="floor", door="door_entry")
    ship.entry("entry", (0, Y(s0)+total*ca+1.0, GROUND), "door_entry")
    # sides of the well between the floor and the belly, above the belly doors
    for x in (-1.63, 1.63):
        ship.inside.join(C.box(.06, s1-s0, 2.2, "slats", 0, (x, Y((s0+s1)/2), D0-1.105)))
    for s in (s0-.10, s1+.03):
        ship.inside.join(C.box(3.36, .06, 2.2, "slats", 0, (0, Y(s), D0-1.12)))
    ship.inside.join(C.box(3.36, .66, .05, "slats", 0, (0, Y(s0+.30), D0-2.20)))
    for s in (s0-.05, s1+.01):                                     # the floor's edge, seen from the stair
        ship.inside.join(C.box(3.36, .12, .03, C.BRASS, 0, (0, Y(s), D0-.02)))
    if fine():                                                     # brass nosing round the opening
        for x in (-1.66, 1.66):
            ship.inside.join(C.box(.10, s1-s0+.1, .03, C.BRASS, .008, (x, Y((s0+s1)/2), D0+.006)))


def door_post(ship):
    """The lit box that works the gangway hangs on the starboard leg, where a hand can reach it from the ground."""
    leg = next(p for p in ship.parts if p.name == "gear_mid_right")
    out = ship.outside
    n, f = len(out.v), len(out.f)
    F.door_button(ship, "door_entry", (15.1, 1.12, GROUND+1.55), (0, 1, 0), C.IVORY, .85)
    base = len(leg.v)
    leg.v += [(x-13.0, y, z+8.35) for x, y, z in out.v[n:]]
    leg.f += [(tuple(i-n+base for i in ids), *rest) for ids, *rest in out.f[f:]]
    out.v, out.f = out.v[:n], out.f[:f]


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
WX = 9.45                                                         # and the works, where the hull is slimmer, before that


def lamps(ship, name, xs, ss, z, energy, reach=18):
    """Real lamps on a grid, with small brass downlights between them."""
    for i, s in enumerate(ss):
        for j, x in enumerate(xs):
            C.light(ship, f"light_{name}_{i+1}{'abcd'[j]}", x, Y(s), z, energy*.55, reach)
            if fine():
                for dx, ds in ((1.6, 1.6), (-1.6, -1.6)):
                    ship.inside.join(P.sheet(circle(.07, 10), [], 0, "lightwarm").flipped().at(x+dx, Y(s+ds), z-.006))


def orrery(r=1.9):
    """Ondra, her rings and three moons in brass, on a marble drum."""
    m = C.lathe([(r*.8, 0), (r*.8, .45), (r*.84, .5), (0, .5)], [C.MARBLE, C.BRASS, C.MARBLE], 40)
    m.join(C.cyl(.05, 1.4, C.BRASS, 12).at(z=.5))
    ball = lambda q, mat: C.lathe([(q*math.sin(t), -q*math.cos(t)) for t in np.linspace(0, math.pi, 15)], mat, 28)
    m.join(ball(.55, C.COPPER).at(z=2.1))
    tilt = rot("x", 18)
    for a, b in ((.72, .98), (1.02, 1.14)):
        g = C.lathe([(b, -.006), (b, .006), (a, .006), (a, -.006), (b, -.006)], C.BRASS, 56)
        m.join(g.moved(tilt).at(z=2.1))
    m.join(C.rod((-1.9, 0, 2.1), (1.9, 0, 2.1), .012, C.BRASS, 6))                                      # the axle every ring is pinned to
    for q, a, d, mat in ((1.35, 40, .16, pal("#9C5A38", .5)), (1.65, 170, .11, C.CHINA), (1.9, 285, .08, pal("#7C7A74", .6))):
        ring = [(q*math.cos(t), q*math.sin(t), 2.1) for t in np.linspace(0, 2*math.pi, 49)]
        m.join(C.tube(ring, .012, C.BRASS, 5))
        m.join(ball(d, mat).at(q*math.cos(math.radians(a)), q*math.sin(math.radians(a)), 2.1))
    return m


def clad(ship, wall, at, u0, u1, z, gaps=(), low=(.17, 1.02), high=None, w=2.3):
    """Moulded panels on a flat wall. wall: fore, aft, right or left of the room; `at` is its face; u runs across the ship or along it.
    gaps: (middle, width) of doors."""
    e = [u0]+[v for g in sorted(gaps) for v in (g[0]-g[1]/2-.10, g[0]+g[1]/2+.10)]+[u1]
    for a, b in zip(e[::2], e[1::2]):
        if b-a < .3:
            continue
        p, q = {"aft": ((a, Y(at)), (b, Y(at))), "fore": ((b, Y(at)), (a, Y(at))), "right": ((at, Y(a)), (at, Y(b))), "left": ((at, Y(b)), (at, Y(a)))}[wall]
        C.panels(ship, p, q, z+low[0], z+low[1], "walnut", w)
        if high:
            C.panels(ship, p, q, z+high[0], z+high[1], C.CREAM, w)


def sconces(ship, spots):
    """spots: (x, s, z, turn); turn 0 looks to the nose."""
    if fine():
        for x, s, z, turn in spots:
            ship.inside.join(C.sconce().turned("z", turn).at(x, Y(s), z))


def on_wall(ship, x, s, z, turn):
    """Extinguisher in its bracket."""
    if fine():
        ship.inside.join(C.extinguisher().turned("z", turn).at(x, Y(s), z+.45))


def switchboard(w=2.0, h=1.9):
    """Tall walnut board against a wall at y = 0, facing +Y: dials, rows of lamps and knife switches."""
    m = C.box(w, .16, h, "walnut", .012, (0, .08, h/2)).join(C.box(w+.06, .22, .05, "walnut", .014, (0, .10, h+.02))).join(C.box(w-.14, .012, h-.95, C.IVORY, .003, (0, .165, h/2+.36)))
    for k in range(3):
        m.join(C.on_front(C.gauge(.12 if k == 1 else .085, 20+50*k), (k-1)*w*.28, .171, h-.30))
    for k in range(6):
        x = (k-2.5)*w*.14
        m.join(C.on_front(C.lathe([(.022, 0), (.022, .008), (.014, .010), (0, .020)], [C.BRASS]*2+["lightgreen" if k % 4 else "lightamber"], 12), x, .171, h-.56))
        m.join(C.box(.05, .012, .16, pal("#1D1A18", .5), .003, (x, .176, h-.80)))
        for z in (-.055, .055):
            m.join(C.box(.030, .020, .022, C.BRASS, 0, (x, .190, h-.80+z)))
        up = k % 3 != 1
        m.join(C.box(.016, .012, .12, C.COPPER, 0, (x, .200, h-.80)) if up else C.box(.016, .10, .012, C.COPPER, 0, (x, .240, h-.855))).join(C.box(.020, .05, .03, C.CORK, .004, (x, .225, h-.735) if up else (x, .30, h-.855)))
    return m.join(C.on_front(C.raised(w-.12, .72, "walnut"), 0, .16, .42))


def circle(r, n=12):
    return [(r*math.cos(a), r*math.sin(a)) for a in np.linspace(0, 2*math.pi, n, endpoint=False)]


def tool_board(w=1.8, h=.8):
    """Tools on a walnut board against a wall at y = 0, each on its brass pegs, its foot at z = 0."""
    m = C.box(w, .03, h, "walnut", .008, (0, .015, h/2)).join(C.box(w+.04, .07, .03, "walnut", .008, (0, .03, h)))
    steel, y = C.STEEL, .045
    for k in range(5):                                             # spanners, long to short
        l, x = .46-.06*k, -w/2+.14+k*.13
        z = h-.12-l
        m.join(C.box(.022, .010, l-.06, steel, .003, (x, y, z+l/2)))
        for q in (z, z+l):
            m.join(P.ring(circle(.034), circle(.017), -.007, .007, steel).turned("x", 90).at(x, y, q))
        m.join(C.rod((x, .02, z+l+.012), (x, .065, z+l+.012), .006, C.BRASS, 8))
    for k in range(4):                                             # screwdrivers through a rail
        x = -w/2+.86+k*.085
        m.join(C.rod((x, .065, h-.46), (x, .065, h-.26), .005, steel, 8)).join(C.lathe([(.008, 0), (.015, .015), (.013, .06), (.016, .10), (0, .115)], (C.COPPER_CLOTH, C.VELVET)[k % 2], 10).at(x, .065, h-.26))
    m.join(C.box(.36, .07, .022, "walnut", .004, (-w/2+.99, .06, h-.275)))
    for k, l in enumerate((.34, .28)):                             # hammers
        x = w/2-.36+k*.20
        m.join(C.rod((x, .06, h-.16-l), (x, .06, h-.14), .013, "wood", 10)).join(C.box(.13, .036, .036, steel, .006, (x, .06, h-.13)))
        for s in (-1, 1):
            m.join(C.rod((x+s*.03, .02, h-.155), (x+s*.03, .075, h-.155), .006, C.BRASS, 8))
    m.join(C.rod((-w/2+.10, .052, .10), (w/2-.10, .052, .10), .006, C.BRASS, 8))
    for k in range(5):                                             # pliers over the lower rail
        x = -.32+k*.20
        for s in (-1, 1):
            m.join(C.tube([(x+s*.006, .062, .14), (x+s*.022, .062, .04), (x+s*.018, .062, -.02)], .006, pal("#7A2A22", .5), 6))
        m.join(C.box(.026, .014, .05, steel, .004, (x, .062, .155)))
    return m


def bench(w=2.4):
    """Workbench facing +Y: a thick top on a cabinet, a vice bolted to it."""
    m = C.sideboard(w, .90, .62, "walnut", feet=False)
    x, z = -w*.33, .90
    m.join(C.box(.16, .20, .03, C.STEEL, .004, (x, .20, z+.015))).join(C.box(.11, .13, .09, "darkmetal", .012, (x, .17, z+.07))).join(C.box(.15, .045, .09, "darkmetal", .008, (x, .24, z+.11)))
    m.join(C.box(.15, .045, .09, "darkmetal", .008, (x, .32, z+.11))).join(C.box(.06, .20, .05, "darkmetal", .006, (x, .30, z+.055))).join(C.rod((x, .34, z+.055), (x, .43, z+.055), .013, C.STEEL, 10)).join(C.rod((x-.09, .42, z+.055), (x+.09, .42, z+.055), .007, C.STEEL, 8))
    for y in (.265, .295):
        m.join(C.box(.15, .008, .035, C.STEEL, .002, (x, y, z+.135)))
    m.join(C.box(.42, .20, .16, pal("#7A2A22", .45), .012, (w*.27, .02, z+.08))).join(C.box(.43, .21, .02, pal("#7A2A22", .45), .006, (w*.27, .02, z+.17)))
    return m.join(C.tube([(w*.27-.09, .02, z+.18), (w*.27-.08, .02, z+.215), (w*.27+.08, .02, z+.215), (w*.27+.09, .02, z+.18)], .009, C.BRASS, 8, .02))


def pipe_wall(ship, sg, s0, s1, wall):
    """Three mains along the works' side wall, held off it by clamps, with a drop to each machine."""
    if not fine():
        return
    for k, (r, c) in enumerate(((.10, C.COPPER), (.07, C.BRASS), (.05, C.IVORY))):
        z, x = C0-.34-k*.26, sg*(wall-.30)
        ship.inside.join(C.pipe([(x, Y(s0), z), (x, Y(s1), z)], r, c))
        for s in np.arange(s0+1.6, s1-.6, 3.0):
            ship.inside.join(C.lathe([(r+.002, -.03), (r+.02, -.03), (r+.02, .03), (r+.002, .03)], C.STEEL, 16).turned("x", 90).at(x, Y(s), z)).join(C.box(.26-r, .06, .04, C.STEEL, 0, (sg*(wall-.05-(.26-r)/2), Y(s), z)))
        for s in (55, 59, 63):
            y = Y(s+(k-1)*.45)
            ship.inside.join(C.pipe([(x, y, z), (sg*(8.4+.22*k), y, z), (sg*(8.4+.22*k), y, D0+2.1-.4*k), (sg*7.08, y, D0+2.1-.4*k)], r*.6, c, .18))


def arrivals_deck(ship):
    kw = dict(inset=.3, beams=False, sides=(), xs=(-KX, KX), light=False)
    face = KX-.05
    for sg in (-1, 1):                                             # side walls, straight, inboard of the keels
        for a, b, low in ((52.0, 66.0, "walnut"), (66.0, 84.0, "slats"), (84.0, PIER(18), "walnut")):
            C.divider(ship, HULL, sg*(WX if a < 60 else KX), D0, C0, (), True, (a, b), mats=(low, low), dado=1.1)
    C.salon(ship, HULL, "works", "Works", 52.0, 66.0, D0, C0, 0, floor="deck", low="walnut", dado=D0+1.1, **{**kw, "xs": (-WX, WX)})
    C.divider(ship, HULL, 52.0, D0, C0, inset=.27, dado=1.1, span=(-WX, WX))
    for k, (kind, s) in enumerate((("reactor", 63), ("drive", 59), ("engines", 55), ("cooler", 63), ("shield", 59), ("tanks", 55))):
        sg = 1 if k < 3 else -1
        C.bay(ship, kind, sg*6.2, Y(s), D0, 90*sg, 2.8, 2.8, 1.8)
    C.bay(ship, "air", 2.6, Y(53.1), D0, 0, 2.2, 2.6, 1.6)
    C.put(ship, bench(2.8), -2.4, Y(52.42), D0, 0, (2.8, .66, .9))
    C.put(ship, tool_board(2.2), -2.4, Y(52.05), D0+1.25)
    for sg in (-1, 1):
        pipe_wall(ship, sg, 52.05, 65.95, WX)
        C.put(ship, switchboard(), sg*3.4, Y(65.95), D0, 180, (2.0, .4, 1.9))
        clad(ship, "right" if sg > 0 else "left", sg*(WX-.05), 52.1, 65.9, D0)
    C.beams(ship, .05-WX, WX-.05, [Y(s) for s in (54.6, 58.2, 61.8, 65.0)], C0, .16, .22)
    on_wall(ship, 1.6, 65.95, D0, 180)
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
            ship.inside.join(P.crate_place(mat=C.BRASS).at(x, y, D0))
    C.beams(ship, -face, face, [Y(s) for s in (69, 72.5, 76, 79.5, 83)], C0, .16, .22)
    for sg in (-1, 1):                                             # luggage racks for the small cases down both walls
        rack(ship, sg*(face-.30), Y(75), D0, 90*sg, 14.0, rng)
        on_wall(ship, sg*1.7, 66.05, D0, 0)
    # arrivals: down the gangway to the pad, up the stair to the cabins
    C.salon(ship, HULL, "arrivals", "Arrivals", 84.0, PIER(18), D0, C0, 0, dado=D0+1.1, floor_hole=(*RAMP, -1.6, 1.6), ceil_hole=H0, **kw)
    C.divider(ship, HULL, 84.0, D0, C0, [dict(name="door_hold", u=5, w=1.6, h=2.3, joins=("hold", "arrivals"), airtight=True)], inset=.27, dado=1.1, span=(-KX, KX))
    C.divider(ship, HULL, PIER(18), D0, C0, inset=.27, dado=1.1, span=(-KX, KX))
    gangway(ship)
    C.rail(ship, [(-1.76, Y(RAMP[0]+.4)), (-1.76, Y(RAMP[1]+.1)), (1.76, Y(RAMP[1]+.1)), (1.76, Y(RAMP[0]+.4))], D0)
    flight(ship, -6, 100.0, D0, D1, 5.8)
    C.well(ship, HULL, H0, C0, D1)
    C.put(ship, C.bar(5.0), 0, Y(110.2), D0, 180, (5.0, .7, 1.1))
    C.put(ship, C.sideboard(5.0, .92, .5), 0, Y(112.45), D0, 180, (5.0, .52, .92))
    if fine():
        for sg in (-1, 1):
            ship.inside.join(C.shelf(1.7, 2, 40+sg).moved(chain(T(sg*2.7, Y(112.75), D0+1.15), rot("z", 180))))
    C.picture(ship, 0, Y(112.75), D0+1.95, 180, 2.4, 1.1, 8)
    high = (1.28, 2.75)
    clad(ship, "aft", 84.05, -face, face, D0, [(5, 1.6)], high=high)
    clad(ship, "fore", 112.75, -face, face, D0, [(0, 7.4)], high=high)
    for sg in (-1, 1):
        clad(ship, "right" if sg > 0 else "left", sg*face, 84.1, 112.7, D0, high=high)
        for s in (90.5, 104.6):
            C.picture(ship, sg*(face-.02), Y(s), D0+2.0, 90*sg, 1.7, .95, int(s)+sg)
        C.put(ship, C.rug(3.6, 6.0, .3), sg*6.2, Y(90.5), D0+.001)
        C.put(ship, C.sofa(3.0), sg*8.9, Y(90.5), D0, 90*sg, (3.0, .78, .8))
        C.put(ship, C.table(.6, .42, C.MARBLE), sg*6.6, Y(90.5), D0, 0, (1, 1, .42))
        C.put(ship, C.lamp(.45, .16), sg*6.6, Y(90.5), D0+.42)
        for y in (88.2, 92.8):
            C.put(ship, C.armchair(), sg*6.2, Y(y), D0, 0 if y < 90 else 180, (.74, .70, .8))
        C.put(ship, C.plant(1.3), sg*3.4, Y(84.6), D0, 0, (.36, .36, .9))
        C.put(ship, C.plant(1.3), sg*4.5, Y(112.1), D0, 0, (.36, .36, .9))
        sconces(ship, [(sg*(face-.01), s, D0+1.95, 90*sg) for s in (95.5, 109.0)])
    C.put(ship, C.sideboard(3.4, 1.05, .6, "walnut", feet=False), 6.4, Y(103.8), D0, 180, (3.4, .65, 1.05))      # porters' desk and the cases left at it
    C.put(ship, C.lamp(.45, .16), 7.6, Y(103.8), D0+1.05)
    for x, s, q, h, c in ((8.9, 106.5, .85, .8, "#6E4A33"), (9.1, 107.7, .7, .6, "#3F5A4C"), (8.0, 106.9, .6, .5, "#7A5A3A")):
        C.put(ship, C.trunk(c, q, h), x, Y(s), D0, 12, (q, q, h))
    columns(ship, [(sg*3.4, s) for sg in (-1, 1) for s in (99.6, 107.6)], D0, C0, .17)
    C.beams(ship, -face, face, [Y(s) for s in (87, 91, 95, 99, 107, 111)], C0, .14, .20)
    on_wall(ship, 3.2, 84.05, D0, 0)
    ship.term("term_door", (2.0, Y(87.2), D0+1.1), "door", (0, 1, 0))
    ship.inside.join(C.box(.3, .3, 1.05, "walnut", .02, (2.0, Y(87.2), D0+.53))).join(C.box(.26, .26, .03, C.BRASS, .006, (2.0, Y(87.2), D0+1.07)))
    lamps(ship, "works", (-3.4, 3.4), (55.5, 62), C0, 3.4)
    lamps(ship, "hold", (-3.4, 3.4), (70, 79), C0, 3.4)
    lamps(ship, "arrivals", (-6, 6), (88, 97, 107), C0, 4.2)
    if fine():
        for sg in (-1, 1):
            ship.inside.join(C.box(.05, PIER(18)-84.4, .04, "lightwarm", 0, (sg*(face-.03), Y((84+PIER(18))/2), C0-.05)))


def rack(ship, x, y, z, turn, w, rng):
    """Two-deck luggage rack on brass posts with bars in front, a few cases on each deck. Faces +Y before turning."""
    if not fine():
        return
    m, n = C.Mesh(), round(w/2)
    for k in range(n+1):
        for q in (-.24, .24):
            m.join(C.rod(((k/n-.5)*w, q, 0), ((k/n-.5)*w, q, 1.75), .022, C.BRASS, 8))
    for h in (.35, 1.10):
        for q in (-.18, 0, .18):
            m.join(C.box(w, .11, .025, "walnut", 0, (0, q, h)))
        m.join(C.rod((-w/2, .24, h+.12), (w/2, .24, h+.12), .012, C.BRASS, 8))
        u = -w/2+.5
        while u < w/2-.6:
            q, t = .45+.35*rng.random(), .20+.22*rng.random()
            if rng.random() < .52:
                c = pal(("#6E4A33", "#3F5A4C", "#7A5A3A", "#5A2A1E")[int(rng.integers(4))], .6)
                m.join(C.box(q, .40, t, c, .02, (u+q/2, -.02, h+.013+t/2)))
                for e in (.22, .78):
                    m.join(C.box(.035, .406, t+.005, C.CORD, 0, (u+q*e, -.02, h+.013+t/2)))
                m.join(C.tube([(u+q*.40, .18, h+t*.60), (u+q*.41, .222, h+t*.62), (u+q*.59, .222, h+t*.62), (u+q*.60, .18, h+t*.60)], .010, C.CORD, 6))
            u += q+.12
    C.put(ship, m, x, y, z, turn, (w, .55, 1.75))


def cabin(ship, sg, k, a0, wall):
    """Double cabin: bed under one porthole, and a bathroom with a curtained arch round the other."""
    face = sg*(wall+.05)
    end, bx = a0+6.35, 11.25
    C.put(ship, C.bed(1.7, 2.05), sg*12.2, Y(a0+1.17), D1, 0, (1.77, 2.1, .5))
    C.picture(ship, sg*12.2, Y(a0+.05), D1+1.65, 0, 1.2, .62, 40+k*2+(sg > 0))
    C.put(ship, C.table(.24, .5), sg*10.98, Y(a0+.42), D1, 0, (.4, .4, .5))
    C.put(ship, C.lamp(), sg*10.98, Y(a0+.42), D1+.5)
    C.put(ship, C.wardrobe(1.4, 2.1, .5), face+sg*.26, Y(a0+2.9), D1, -90*sg, (1.4, .52, 2.1))
    C.put(ship, C.armchair(), sg*13.15, Y(a0+3.55), D1, 112*sg, (.74, .70, .8))
    C.put(ship, C.rug(1.7, 1.9, .14), sg*11.1, Y(a0+3.2), D1+.001)
    span = (bx-.04, 99) if sg > 0 else (-99, .04-bx)
    C.divider(ship, HULL, a0+4.24, D1, C1, span=span, inset=.27, thick=.08)
    C.divider(ship, HULL, sg*bx, D1, C1, [dict(name="arch", u=a0+5.6, w=.85, h=2.15, leaf=False, joins=())], True, (a0+4.20, end), thick=.08)
    C.portiere(ship, sg*bx, Y(a0+5.6), D1, 90*sg, .85, 2.15)
    C.put(ship, C.basin(.9), sg*12.0, Y(a0+6.09), D1, 180, (.9, .46, .9))
    C.put(ship, C.toilet(), sg*13.1, Y(a0+5.95), D1, 180, (.46, .8, .85))
    C.put(ship, C.shower(.85), sg*13.2, Y(a0+4.72), D1, 180 if sg > 0 else 0)
    ship.solid((sg*12.80, Y(a0+4.72), D1+1.0), (.04, .85, 2.0), kind="furniture")
    sconces(ship, [(sg*(bx-.04), a0+4.75, D1+1.6, 90*sg)])


def screen(h=2.35, l=2.3):
    """Ward curtain along Y: a rail on two hangers from the ceiling, the linen drawn back to the wall end."""
    m = C.rod((0, -l/2, h), (0, l/2, h), .014, C.BRASS, 8)
    for y in (-l/2+.1, l/2-.1):
        m.join(C.rod((0, y, h), (0, y, C1-D1), .010, C.BRASS, 8)).join(C.foot(.012).flipped().moved(np.diag([1, 1, -1.0, 1])).at(0, y, C1-D1))
    m.join(C.lathe([(0, 0), (.024, .005), (.018, .03), (.014, .03)][::-1], C.BRASS, 10).turned("x", -90).at(0, l/2, h))
    c = C.curtain(h-.215, .8, C.LINEN, False).turned("z", 90).at(0, -l/2+.45, .19)
    for k in range(6):
        y = -l/2+.12+k*.13
        c.join(C.tube([(.022*math.cos(t), y, h-.010+.022*math.sin(t)) for t in np.linspace(0, 2*math.pi, 9)], .004, C.BRASS, 5))
    return m.join(c)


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
        C.divider(ship, HULL, sg*core, D1, C1, [dict(name=f"door_clinic_{n}", u=78, w=1.2, h=2.2, joins=("clinic", f"passage_{n}"))], True, (s0, s1-.045), dado=1.1)
        C.divider(ship, HULL, sg*wall, D1, C1, [dict(name=f"door_cabin_{n}_{k+1}", u=s0+6.4*k+5.4, w=1.0, h=2.2, joins=(f"cabin_{n}_{k+1}", f"passage_{n}"), slide=-1) for k in range(4)], True, (s0, s1-.045), dado=1.1)      # clear of the doors in the wall ahead
        C.put(ship, C.rug(1.2, 24.0, .1), sg*8.3, Y(84.0), D1+.001)
        clad(ship, "left" if sg > 0 else "right", sg*(core+.05), s0+.1, s1-.1, D1, [(78, 1.2)])
        clad(ship, "right" if sg > 0 else "left", sg*(wall-.05), s0+.1, s1-.1, D1, [(s0+6.4*k+5.4, 1.0) for k in range(4)])
        for k in range(4):
            a0 = s0+6.4*k
            C.picture(ship, sg*(core+.07), Y(a0+3.2+(.6 if k == 1 else 0)), D1+1.75, -90*sg, 1.1, .7, 60+k*2+(sg > 0))
            sconces(ship, [(sg*(wall-.05), a0+2.4, D1+1.75, 90*sg)])
            if k:
                lim = (wall, 99) if sg > 0 else (-99, -wall)
                C.divider(ship, HULL, a0, D1, C1, span=lim, inset=.27, dado=1.1)
            lo, hi = sorted((sg*(wall+.05), sg*14.3))
            ship.room(f"cabin_{n}_{k+1}", f"Cabin {k*2+(1 if sg > 0 else 2)}", (lo, Y(a0+.05), D1), (hi, Y(a0+6.35), C1), 1)
            cabin(ship, sg, k, a0, wall)
            C.light(ship, f"light_cabin_{n}_{k+1}", sg*11.3, Y(a0+3.4), C1, 1.6, 7)
        for s in (76, 92):
            C.light(ship, f"light_passage_{n}_{s}", sg*8.3, Y(s), C1, 1.4, 9)
        on_wall(ship, sg*(core+.05), 85.0, D1, -90*sg)
    C.divider(ship, HULL, 84.0, D1, C1, span=(-core, core), dado=1.1)
    ship.room("clinic", "Clinic", (-core+.05, Y(s0+.05), D1), (core-.05, Y(83.95), C1), 1)
    ship.room("galley", "Galley", (-core+.05, Y(84.05), D1), (core-.05, Y(s1-.05), C1), 1)
    c = core-.05
    # clinic: four beds with curtains between them, a couch under a lamp, a sink to scrub up in, the doctor's desk
    for k in range(4):
        x = -5.1+3.4*k
        C.put(ship, C.bed(1.0, 2.0, C.LINEN), x, Y(72.4), D1, 0, (1.07, 2.1, .5))
        C.put(ship, C.dresser(.55, .78, .42), x+1.1, Y(71.52), D1, 0, (.55, .44, .78))
        if k:
            C.put(ship, screen(), x-1.7, Y(72.45), D1)
        if fine():                                                 # pulse screen on a bracket over the bed
            m = C.box(.46, .07, .30, "walnut", .015, (0, .06, 0)).join(C.on_front(P.slab(P.rounded(.36, .20, .03, 3), 0, .004, pal("#12352B", .15)), 0, .095, .02))
            m.join(C.tube([(-.16, .101, .02), (-.05, .101, .02), (-.02, .101, .07), (.01, .101, -.03), (.03, .101, .02), (.16, .101, .02)], .003, "lightgreen", 6))
            for q in (-1, 0, 1):
                m.join(C.on_front(C.knob(.012), q*.09, .095, -.115))
            ship.inside.join(m.at(x, Y(71.225), D1+1.45))
        ship.term(f"bay_bed_{k+1}", (x, Y(73.9), D1+.9), "bed", (0, 1, 0))
    C.put(ship, couch(), 0, Y(78.6), D1, 0, (.75, 2.0, .85))
    C.put(ship, C.halo(.5), 0, Y(78.6), C1)
    C.put(ship, C.sideboard(6.0, .92, .6, C.CHINA, feet=False), 0, Y(83.62), D1, 180, (6.0, .64, .92))
    for x in (-2.2, 2.2):
        C.put(ship, C.basin(.8), x*2.2, Y(83.70), D1, 180, (.8, .46, .9))
        if fine():
            ship.inside.join(jars(1.4, 5+int(x)).turned("z", 180).at(x*.8, Y(83.78), D1+.92))
        C.put(ship, C.wardrobe(1.6, 2.1, .5), math.copysign(c-.27, x), Y(81.7), D1, math.copysign(90, x), (1.6, .52, 2.1))
    C.picture(ship, 0, Y(83.95), D1+1.95, 180, 1.8, .9, 77)
    C.put(ship, C.sideboard(1.7, .75, .7, "walnut"), -5.6, Y(77.6), D1, 0, (1.7, .72, .75))
    C.put(ship, C.chair(), -5.6, Y(78.5), D1, 180, (.45, .45, .8))
    C.put(ship, C.lamp(), -6.2, Y(77.55), D1+.75)
    clad(ship, "fore", 83.95, -c, c, D1, [(0, 10.4)])
    # galley: ranges on the after wall, an island to cook at and one to serve from, cold stores by the door
    for x in (-3.4, 3.4):
        C.put(ship, C.galley(4.6), x, Y(84.36), D1, 0, (4.6, .6, .95))
        C.put(ship, C.galley(4.6, False), x, Y(87.6), D1, 0, (4.6, .6, .95))
        C.put(ship, C.sideboard(4.0, .95, .8, C.MARBLE, feet=False), x, Y(91.2), D1, 0, (4.0, .85, .95))
        C.put(ship, C.wardrobe(2.2, 2.2, .7), x*1.15, Y(96.38), D1, 180, (2.2, .72, 2.2))
        for s, w in ((87.30, 4.5), (90.78, 3.9)):                      # the islands' backs
            C.panels(ship, (x+w/2, Y(s)), (x-w/2, Y(s)), D1+.13, D1+.86, "walnut", 1.1)
        if fine():
            for q in range(4):
                ship.inside.join(cloche().at(x-1.3+q*.85, Y(91.2), D1+.95))
            ship.inside.join(pan_rack(3.6).at(x, Y(87.6), C1))
    on_wall(ship, 1.1, 96.75, D1, 180)
    for n, a, b in (("clinic", s0, 84), ("galley", 84, s1)):
        ship.inside.join(rooms.floor(HULL, a+.06, b-.06, D1+.004, .3, "lining", True, xs=(-core+.05, core-.05)))
        lamps(ship, n, (-3.6, 3.6), ((a+b)/2,), C1, 4.0, 11)
    # stair hall
    C.salon(ship, HULL, "stair_hall", "Stair hall", s1, PIER(18), D1, C1, 1, hall, inset=.3, floor_hole=H0, ceil_hole=H1, beams=False)
    C.divider(ship, HULL, PIER(18), D1, C1, inset=.27, dado=1.1)
    guard(ship, H0, D1, 1)
    flight(ship, 6, 105.6, D1, D2, 5.8, -1)
    C.well(ship, HULL, H1, C1, D2)
    C.put(ship, C.rug(6.0, 9.0, .4), 0, Y(104.6), D1+.001)
    C.put(ship, C.ring_sofa(1.8, 200, 340), 0, Y(107), D1)
    C.solid_arc(ship, 0, Y(107), D1, 1.85, 200, 340)
    C.put(ship, C.table(.6, .45, C.MARBLE), 0, Y(107), D1, 0, (.9, .9, .45))
    C.put(ship, C.lamp(.45, .16), 0, Y(107), D1+.45)
    clad(ship, "fore", 112.75, -13.6, 13.6, D1, high=(1.28, 2.75))
    clad(ship, "aft", 96.85, -13.6, 13.6, D1, [(-8.3, 1.4), (0, 1.4), (8.3, 1.4)], low=(.17, 2.75))
    for sg in (-1, 1):
        C.put(ship, C.sideboard(3.0, .9, .5), sg*7, Y(112.4), D1, 180, (3.0, .55, .9))
        for x in (-1, 1):
            C.put(ship, C.lamp(.5, .18), sg*7+x*1.1, Y(112.4), D1+.9)
        C.picture(ship, sg*7, Y(112.73), D1+2.0, 180, 1.5, .85, 20+sg)
        C.put(ship, C.rug(2.6, 5.0, .3), sg*11.6, Y(105.6), D1+.001)
        C.put(ship, C.sofa(2.4), sg*12.7, Y(105.6), D1, 90*sg, (2.4, .78, .8))
        C.put(ship, C.table(.5, .42, C.MARBLE), sg*11.2, Y(105.6), D1, 0, (.8, .8, .42))
        C.put(ship, C.plant(1.3), sg*12.8, Y(98.0), D1, 0, (.36, .36, .9))
        C.put(ship, C.plant(1.3), sg*12.8, Y(111.7), D1, 0, (.36, .36, .9))
        sconces(ship, [(sg*4.2, 96.86, D1+1.9, 0), (sg*2.6, 112.74, D1+1.9, 180)])
    columns(ship, [(sg*3.3, s) for sg in (-1, 1) for s in (99.4, 110.4)], D1, C1, .17)
    C.beams(ship, -14.0, 14.0, [Y(s) for s in (98.6, 107.4, 111.2)], C1, .14, .20)
    lamps(ship, "stair_hall", (-8.5, 0, 8.5), (100, 109), C1, 3.2)


def couch():
    """Examination couch: a padded top on a turned pedestal, a roll of linen at its head."""
    m = C.lathe([(.36, 0), (.36, .03), (.12, .08), (.09, .14), (.09, .55), (.14, .60), (.30, .66)], [C.BRASS]*3+["darkmetal"]*2+[C.BRASS], 20)
    m.join(C.box(.62, 1.9, .05, "walnut", .015, (0, 0, .685))).join(C.soft(.66, 1.30, .12, C.LEATHER, (0, .28, .77), .05, .010, .06)).join(C.soft(.66, .60, .12, C.LEATHER, (0, 0, 0), .05, .010, .06).turned("x", -22).at(0, -.66, .87))
    m.join(C.rod((-.36, -.99, .90), (.36, -.99, .90), .008, C.BRASS, 8)).join(C.cyl(.055, .56, C.LINEN, 16).turned("y", 90).at(-.28, -.99, .90))
    for s in (-1, 1):
        m.join(C.tube([(s*.30, -.94, .70), (s*.36, -.99, .74), (s*.36, -.99, .90)], .010, C.BRASS, 8, .03))
    return m


def jars(w, seed):
    """Apothecary's jars with brass lids, and a kidney dish, along a counter."""
    rng, m = np.random.default_rng(seed), C.Mesh()
    for k in range(int(w/.17)):
        q, h, c = .045+.02*rng.random(), .10+.11*rng.random(), (C.CHINA, pal("#5A2A16", .1), pal("#8FA8A0", .12))[int(rng.integers(3))]
        m.join(C.lathe([(q*.9, 0), (q, .008), (q, h*.8), (q*.75, h*.92), (q*.75, h), (q*.85, h), (q*.85, h+.018), (q*.25, h+.022), (q*.3, h+.036), (0, h+.04)], [c]*5+[C.BRASS]*4, 12).at(-w/2+k*.17, .02*rng.random(), 0))
    return m


def cloche(r=.15):
    """Domed cover on a serving dish."""
    return C.lathe([(r*1.25, 0), (r*1.32, .014), (r*1.05, .010), (r, .016), (r, .05), (r*.86, .10), (r*.5, .145), (.012, .155), (.010, .17), (.020, .18), (.014, .195), (0, .197)], [C.CHINA]*2+[pal("#D8D8D4", .12, 1)]*6+[C.BRASS]*3, 24)


def pan_rack(w=3.6):
    """Pans on hooks from two brass rails, hung by rods from the ceiling at z = 0."""
    m, z = C.Mesh(), -.62
    for y in (-.16, .16):
        m.join(C.rod((-w/2, y, z), (w/2, y, z), .012, C.BRASS, 8))
    for x in (-w/2+.15, w/2-.15):
        m.join(C.rod((x, -.16, z), (x, .16, z), .010, C.BRASS, 8))
        for y in (-.16, .16):
            m.join(C.rod((x, y, z), (x, y, 0), .008, C.BRASS, 8)).join(C.lathe([(.04, 0), (.035, -.012), (.01, -.02)], C.BRASS, 10).flipped().at(x, y, 0))
    for k in range(8):
        x, y, r = -w/2+.36+k*(w-.72)/7, .16*(-1)**k, .085+.012*(k % 4)
        m.join(C.tube([(x, y, z+.012), (x, y+.014, z), (x, y+.004, z-.05)], .004, C.BRASS, 5))
        g = C.spin([(0, 0), (r*.92, 0), (r, .010), (r*1.02, .075), (r*.97, .075), (r*.93, .012), (0, .010)], [C.COPPER]*6, 14).join(C.box(.024, .19, .007, C.BRASS, .002, (0, r+.085, .062)))
        m.join(g.turned("x", 90).at(x, y+.064, z-.05-.17-r))
    return m


def columns(ship, pts, z0, z1, r=.22):
    for x, s in pts:
        m = C.lathe([(r*1.7, 0), (r*1.7, .10), (r*1.15, .16), (r, .3), (r*.9, (z1-z0)*.7), (r*1.2, (z1-z0)-.5), (r*2.6, z1-z0)], ["walnut", C.BRASS, C.BRASS, pal(C.IVORY_C, .4), pal(C.IVORY_C, .4), C.BRASS], 20)
        C.put(ship, m, x, Y(s), z0, 0, (r*2.4, r*2.4, 2.0))


def tall_curtains(ship, wins):
    C.curtains(ship, HULL, wins, D2+.05, 4.66, .3, .62)


def grand_deck(ship):
    a, b, c = PIER(4), PIER(13), PIER(18)
    win = lambda p, q: [w for w in TALL if p < w[0] and w[1] < q]
    kw = dict(inset=.3)
    C.divider(ship, HULL, a, D2, C2, inset=.27, dado=3.1)
    # dining saloon: ten round tables of eight
    C.salon(ship, HULL, "dining", "Dining saloon", a, b, D2, C2, 2, win(a, b), **kw, wide=13.85)
    clad(ship, "aft", a+.05, -13.4, 13.4, D2, [(0, 6.6)], low=(.17, 1.0), high=None)
    clad(ship, "fore", b-.05, -13.4, 13.4, D2, [(0, 2.4)], low=(.17, 1.0))
    for w in ((1.12, 2.95),):                                      # tall fields over the dado
        clad(ship, "aft", a+.05, -13.4, 13.4, D2, [(0, 6.6)], low=w)
        clad(ship, "fore", b-.05, -13.4, 13.4, D2, [(0, 2.4)], low=w)
    C.divider(ship, HULL, b, D2, C2, [dict(name="door_dining", u=0, w=2.4, h=2.8, joins=("dining", "grand_hall"), slide=1)], inset=.27, dado=3.1)
    k = 0
    for i in range(4):
        for sg in (-1, 1):
            x, s = sg*(8.0 if i % 2 else 6.4), 73.0+i*6.4
            k += 1
            round_table(ship, x, Y(s), D2)
    C.put(ship, C.rug(4.2, 26.0, .4), 0, Y(82.5), D2+.001)
    C.put(ship, C.sideboard(6, 1.0, .6), 0, Y(68.42), D2, 0, (6, .65, 1.0))
    if fine():
        for x in (-2.4, -.8, .8, 2.4):
            ship.inside.join((C.tray(.2) if abs(x) < 1 else cloche(.18)).at(x, Y(68.42), D2+1.0))
    C.picture(ship, 0, Y(68.05), D2+2.6, 0, 6.0, 2.0, 12)
    for s in (75, 82.4, 89.8):
        C.put(ship, C.halo(1.5), 0, Y(s), C2)
        lamps(ship, f"dining_{int(s)}", (-8.2, 0, 8.2), (s,), C2, 5.5, 20)
    columns(ship, [(sg*3.2, s) for sg in (-1, 1) for s in (75, 82.4, 89.8)], D2, C2)
    # grand hall
    C.salon(ship, HULL, "grand_hall", "Grand hall", b, c, D2, C2, 2, win(b, c), floor_hole=H1, ceil_hole=H2, **kw, wide=13.85)
    guard(ship, H1, D2, -1)
    flight(ship, -6, 100.0, D2, D3, 8.1)
    C.well(ship, HULL, H2, C2, D3)
    for w in ((.17, 1.0), (1.12, 2.95)):
        clad(ship, "aft", b+.05, -13.4, 13.4, D2, [(0, 2.4)], low=w)
        clad(ship, "fore", c-.05, -13.4, 13.4, D2, [(0, 2.4)], low=w)
    for sg in (-1, 1):
        C.picture(ship, sg*6.4, Y(c-.07), D2+2.2, 180, 2.6, 1.3, 90+sg)
        C.picture(ship, sg*6.4, Y(b+.07), D2+2.2, 0, 2.6, 1.3, 94+sg)
        sconces(ship, [(sg*x, c-.06, D2+2.2, 180) for x in (10.2,)]+[(sg*x, b+.06, D2+2.2, 0) for x in (10.2,)])
    C.put(ship, C.rug(5.0, 12.0, .4), 0, Y(104.8), D2+.001)
    for sg in (-1, 1):
        C.put(ship, C.sofa(3.0), sg*12.4, Y(104.8), D2, 90*sg, (3.0, .78, .8))
        C.put(ship, C.plant(1.5), sg*11.6, Y(111.6), D2, 0, (.36, .36, .9))
        C.put(ship, C.plant(1.5), sg*2.6, Y(98), D2, 0, (.36, .36, .9))
    C.put(ship, orrery(), 0, Y(104.8), D2)
    ship.solid((0, Y(104.8), D2+.5), (2.8, 2.8, 1.0), kind="furniture")
    C.put(ship, C.halo(2.4), 0, Y(104.8), C2)
    lamps(ship, "grand_hall", (-9.5, 0, 9.5), (100.5, 109), C2, 5.5, 20)
    # long bar and card room
    C.salon(ship, HULL, "card_room", "Card room", c, G0, D2, C2, 2, win(c, G0), **kw, wide=13.85)
    C.divider(ship, HULL, c, D2, C2, [dict(name="door_cards", u=0, w=2.4, h=2.8, joins=("grand_hall", "card_room"))], inset=.27, dado=3.1)
    C.put(ship, C.bar(9.0), 10.0, Y(124.2), D2, 90, (9.0, .7, 1.1))
    C.put(ship, C.sideboard(9.0, .72, .5), 12.6, Y(124.2), D2, 90, (9.0, .55, .72))      # its top is level with the window sills
    if fine():
        ship.inside.join(C.bottles(30, 6, 8.4).turned("z", 90).at(12.6, Y(124.2), D2+.72))
    for i in range(6):
        C.put(ship, C.stool(), 9.2, Y(120.7+i*1.4), D2, 0, (.3, .3, .74))
    for w in ((.17, 1.0), (1.12, 2.95)):
        clad(ship, "aft", c+.05, -13.2, 13.2, D2, [(0, 2.4)], low=w)
        clad(ship, "fore", G0-.05, -12.8, 12.8, D2, [(0, 4.0)], low=w)
    for sg in (-1, 1):
        C.picture(ship, sg*6.6, Y(c+.07), D2+2.2, 0, 2.4, 1.2, 98+sg)
        C.picture(ship, sg*6.6, Y(G0-.07), D2+2.2, 180, 2.4, 1.2, 102+sg)
        sconces(ship, [(sg*9.4, c+.06, D2+2.2, 0), (sg*9.4, G0-.06, D2+2.2, 180)])
    for i, (x, s) in enumerate(((-9.0, 117.8), (-9.0, 124.2), (-9.0, 130.6), (-2.2, 121.0), (-2.2, 127.4))):
        C.put(ship, C.rug(2.8, 2.8, .2), x, Y(s), D2+.001)
        C.put(ship, card_table(i), x, Y(s), D2, 0, (.9, .9, .72))
        for q in range(4):
            t = math.radians(90*q)
            C.put(ship, C.chair(), x+.72*math.cos(t), Y(s)+.72*math.sin(t), D2, 90*q+90, (.46, .46, .8))
    for s in (118, 130):
        C.put(ship, C.halo(1.4), 0, Y(s), C2)
        lamps(ship, f"cards_{s}", (-8.6, 0, 9.4), (s,), C2, 5.5, 20)
    columns(ship, [(sg*6.0, s) for sg in (-1, 1) for s in (118, 130)], D2, C2)
    on_wall(ship, 1.6, c+.05, D2, 0)
    # the saloon under the glass
    C.salon(ship, HULL, "saloon", "Saloon", G0, 162.0, D2, C2, 2, (), sides=(), light=False, beams=False, ceil="skip", inset=.3, wide=10.12)
    C.divider(ship, HULL, G0, D2, C2, [dict(name="arch_saloon", u=0, w=4.0, h=3.4, leaf=False, joins=())], inset=.3, dado=3.6)
    if fine():                          # the deck runs out to the glass and on to the tip, so nobody looks down into bare hull
        z, m = D2-.01, C.Mesh()
        ss = list(np.linspace(G0+.05, HULL.s1-.05, 40))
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
            C.put(ship, C.armchair(), sg*x, Y(s-.35), D2, -70*sg, (.74, .70, .8))      # turned to the glass
            C.put(ship, C.table(.3, .5), sg*(x+.1), Y(s+.45), D2, 0, (.4, .4, .5))
            C.put(ship, C.lamp(), sg*(x+.1), Y(s+.45), D2+.5)
        C.put(ship, C.plant(1.8), sg*4.0, Y(136.6), D2, 0, (.36, .36, .9))
    for p, q in ((a, b), (b, c), (c, G0)):
        tall_curtains(ship, win(p, q))


def card_table(seed=0):
    """Square table with a baize top in a walnut rim, a hand of cards out on it."""
    m = C.lathe([(.26, 0), (.26, .02), (.08, .05), (.045, .10), (.06, .34), (.035, .48), (.06, .58), (.20, .66)], [C.BRASS]*2+["walnut"]*5, 16)
    q = lambda e, z: [(x, y, z) for x, y in C.offset(P.rounded(.92, .92, .08, 4), e)]
    m.join(C.loft([q(.02, .66), q(0, .675), q(0, .705), q(.012, .715), q(.075, .715), q(.080, .708)], "walnut", False, True, False)).join(P.slab([(x, y) for x, y, _ in q(.078, 0)], .700, .708, pal("#2F4A3C", .95)))
    if fine():
        rng = np.random.default_rng(seed)
        for k in range(4):                                         # four fans of cards and the pack
            for i in range(3):
                m.join(P.sheet([(-.029, .046), (.029, .046), (.029, .134), (-.029, .134)], [], .7095+.0032*i, C.CHINA if k != 1 else pal("#7A2A22", .5)).turned("z", (i-1)*15).at(0, -.38, 0).turned("z", 90*k+rng.uniform(-8, 8)))
        m.join(C.box(.058, .088, .022, pal("#7A2A22", .5), .002, (.05, .02, .7195)).turned("z", 25))
        for k in range(4):
            m.join(C.cyl(.02, .004+.004*k, (C.IVORY, C.COPPER, pal("#26303E", .6), C.BRASS)[k], 12).at(-.12+.05*(k % 2), .03+.05*(k//2), .709))
    return m


def round_table(ship, x, y, z, n=6):
    """Table for six under a cloth that hangs in folds, laid for dinner."""
    k = 48 if fine() else 24
    ring = lambda r, h, w: [((r+w*math.cos(i*math.pi/3))*math.cos(2*math.pi*i/k), (r+w*math.cos(i*math.pi/3))*math.sin(2*math.pi*i/k), h) for i in range(k)]
    m = C.lathe([(.42, 0), (.40, .03), (.07, .08), (.055, .5)], [C.BRASS, "walnut", "walnut"], 20).join(C.loft([ring(.985, .46, .022), ring(.95, .735, .002), ring(.93, .752, 0)], C.LINEN, True, False, True)).join(C.lamp(.40, .13).at(0, 0, .752))
    for i in range(n):
        a = 360*i/n+30
        m.join(C.chair().at(0, -1.17, 0).turned("z", a))
        if fine():
            m.join(C.place_setting().at(0, -.70, .753).turned("z", a))
    C.put(ship, m, x, y, z)
    ship.solid((x, y, z+.4), (2.2, 2.2, .8), None, kind="furniture")


def bridge_deck(ship):
    a, b = PIER(13), PIER(19)
    win = lambda p, q: [w for w in UPPER if p < w[0] and w[1] < q]
    C.divider(ship, HULL, a, D3, C3, inset=.27)
    C.salon(ship, HULL, "library", "Library", a, b, D3, C3, 3, win(a, b), inset=.3, floor_hole=H2, beams=False, wide=12.85)
    guard(ship, H2, D3, 1)
    for x in (-9.5, -6.2, -2.6, 2.6, 6.2, 9.5):
        C.put(ship, C.bookcase(2.6, 2.4, int(x*10)+100), x, Y(a+.25), D3, 0, (2.6, .4, 2.4))
    for sg in (-1, 1):
        s = 106 if sg > 0 else 113
        C.put(ship, C.rug(4.0, 4.0, .3), sg*8, Y(s), D3+.001)
        C.put(ship, C.table(.5, .5), sg*8, Y(s), D3, 0, (.8, .8, .5))
        C.put(ship, C.lamp(.5, .18), sg*8, Y(s), D3+.5)
        for q in range(4):
            t = math.radians(90*q)
            C.put(ship, C.armchair(), sg*8+1.4*math.cos(t), Y(s)+1.4*math.sin(t), D3, 90*q+90, (.74, .70, .8))
    C.put(ship, C.rug(6.5, 13.0, .4), 0, Y(107), D3+.001)
    clad(ship, "fore", b-.05, -12.6, 12.6, D3, [(0, 1.8)], low=(.17, 2.6))
    for sg in (-1, 1):
        C.picture(ship, sg*5.6, Y(b-.07), D3+1.9, 180, 2.2, 1.2, 110+sg)
        sconces(ship, [(sg*x, b-.06, D3+1.9, 180) for x in (3.4, 7.8)])
    if fine():
        for s in (105.6, 108.4):
            ship.inside.join(C.lamp(.46, .17).at(0, Y(s), D3+.755))
        ship.inside.join(C.globe(.17).at(.1, Y(107.0), D3+.755))
    C.put(ship, C.dining_table(5.0, 1.5), 0, Y(107), D3, 0, (1.5, 5.0, .78))
    for k in range(3):
        for sg in (-1, 1):
            C.put(ship, C.chair(), sg*1.0, Y(105.4+k*1.6), D3, 90*sg, (.45, .45, .8))
    # winter garden
    C.salon(ship, HULL, "garden", "Winter garden", b, G0, D3, C3, 3, win(b, G0), inset=.3, floor="lining", low=pal("#3F5A4C", .7), beams=False, wide=12.85)
    C.divider(ship, HULL, b, D3, C3+.04, [dict(name="door_garden", u=0, w=1.8, h=2.3, joins=("library", "garden"))], inset=.27)
    rng = np.random.default_rng(12)
    C.put(ship, orchard(rng), 0, Y(125.6), D3)
    ship.solid((0, Y(125.6), D3+.6), (3.9, 3.9, 1.2), kind="furniture")
    for sg in (-1, 1):
        for s in (119.5, 125.5, 131.5):
            C.put(ship, planter(rng), sg*7.4, Y(s), D3, 0, (3.2, 4.2, 1.2))
            C.put(ship, C.sofa(1.8), sg*4.6, Y(s), D3, 90*sg, (1.8, .78, .8))
    # bridge: a gallery above the saloon, open at the front
    end = 151.0
    C.salon(ship, HULL, "bridge", "Bridge", G0, end, D3, C3, 3, (), inset=.9, sides=(), light=False, beams=False, ceil="skip", wide=10.12)
    ship.inside.join(rooms.floor(HULL, G0, end, D3-.28, .87, pal(C.IVORY_C, .6), False))
    for z0, z1 in ((C2, D3), (C3, NOSE.roof(G0, .3)-.01)):      # the bulkhead goes on between the decks and up to the roof
        C.divider(ship, HULL, G0, z0, z1, inset=.3, mats=(C.CREAM, C.CREAM), solid=False, skirt=False)
    C.divider(ship, HULL, G0, D3, C3, [dict(name="door_bridge", u=0, w=1.6, h=2.3, joins=("garden", "bridge"), airtight=True)], inset=.3)
    edge = [s for s in np.linspace(G0+.2, end, 8)]
    for sg in (-1, 1):
        C.rail(ship, [(sg*(HULL.half_width(s, D3, 1.0)), Y(s)) for s in edge], D3)
        ship.inside.join(C.tube([(sg*HULL.half_width(s, D3, .88), Y(s), D3-.14) for s in edge], .14, C.BRASS, 8))
    w = HULL.half_width(end, D3, 1.0)
    C.rail(ship, [(q, Y(end-.05)) for q in (-w, -1.1, 1.1, w)], D3, wood=.018)      # no post in front of the pilot
    ship.inside.join(C.box(2*w+.3, .1, .28, C.BRASS, .02, (0, Y(end), D3-.14)))
    C.put(ship, C.rug(5.0, 8.0, .4), 0, Y(142), D3+.001)
    C.console(ship, "helm", 0, Y(149.7), D3, 3.0, .66, 5, .5, 55)
    C.desk_light(ship, "light_helm_desk", 0, Y(149.7), D3, 3.0, .5, .66, 5, 3.5, 5)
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


def planter(rng, w=3.2, l=4.2):
    """Walnut bed on a plinth with moulded sides and a capping you can lean on, full of leaves of three kinds."""
    m = C.box(w-.16, l-.16, .08, DARK, 0, (0, 0, .04)).join(C.box(w-.02, l-.02, .45, "walnut", 0, (0, 0, .29)))
    for a, u, d in ((0, w, l), (90, l, w), (180, w, l), (270, l, w)):
        n = round(u/1.05)
        for k in range(n):
            m.join(C.on_front(C.raised(u/n-.06, .36, "walnut"), (k-(n-1)/2)*u/n, d/2-.01, .29).turned("z", a))
        m.join(C.box(u+.06, .14, .04, "walnut", .010, (0, d/2-.04, .53)).turned("z", a))
    m.join(C.box(w-.14, l-.14, .06, C.SOIL, 0, (0, 0, .47)))
    for i in range(9 if fine() else 3):
        h, kind = .55+.75*rng.random(), ("broad", "sword", "fern")[int(rng.integers(3))]
        m.join(C.leaves(h, 9, int(rng.integers(99)), kind, (C.LEAF, pal("#55703F", .7), pal("#4B6B52", .7))[int(rng.integers(3))]).at(rng.uniform(-w/2+.35, w/2-.35), rng.uniform(-l/2+.35, l/2-.35), .49))
    return m


def orchard(rng):
    """Round planter with a small tree, a walnut bench round it."""
    m = C.lathe([(1.42, 0), (1.42, .08), (1.5, .08), (1.5, .52), (1.44, .54), (1.40, .52), (1.40, .46)], [DARK]+["walnut"]*5, 40)
    m.join(C.lathe([(1.50, .40), (1.92, .40), (1.96, .42), (1.96, .435), (1.92, .45), (1.50, .45)], "walnut", 40)).join(C.lathe([(1.41, .48), (0, .52)], C.SOIL, 24))
    for k in range(10):
        a = 36*k
        m.join(C.turned(.40, .035).at(1.82, 0, 0).turned("z", a)).join(C.box(.40, .05, .05, "walnut", 0, (1.70, 0, .375)).turned("z", a))
    bark = pal("#5B4634", .9)
    m.join(C.tube([(0, 0, .4), (.06, .03, 1.1), (-.04, .05, 1.7), (.02, 0, 2.1)], .075, bark, 10, .3))
    for k in range(9 if fine() else 4):                            # boughs, each with its spray of leaves
        a, q, z = 2.4*k, .45+.45*rng.random(), 1.85+.65*rng.random()
        tip = (q*math.cos(a), q*math.sin(a), z)
        m.join(C.tube([(0, .02, 1.35+.05*k), (tip[0]*.5, tip[1]*.5, z-.12), tip], .022, bark, 6, .1))
        m.join(C.leaves(.42, 14, k, "broad").at(*tip)).join(C.leaves(.34, 9, k+20, "broad", pal("#55703F", .7)).moved(np.diag([1, 1, -1.0, 1])).at(*tip))
    for k in range(9):
        m.join(C.leaves(.35+.2*rng.random(), 9, k+40, ("fern", "broad")[k % 2]).at(1.12*math.cos(.7*k), 1.12*math.sin(.7*k), .49))
    return m


def _walls():
    """Faces of the bulkheads that furniture stands against: axis, direction into the wall, where, floor, ceiling, from, to."""
    k, s0, s1, b, c = KX-.05, PIER(5), PIER(13), PIER(13), PIER(18)
    out = [(1, e, Y(s)-e*.05, lo, hi, -14, 14) for s, e, lo, hi in ((52, -1, D0, C0), (66, 1, D0, C0), (66, -1, D0, C0), (84, 1, D0, C0), (84, -1, D0, C0), (c, 1, D0, C0), (s0, -1, D1, C1), (84, 1, D1, C1), (84, -1, D1, C1), (s1, 1, D1, C1),
            (s1, -1, D1, C1), (c, 1, D1, C1), (PIER(4), -1, D2, C2), (b, 1, D2, C2), (b, -1, D2, C2), (c, 1, D2, C2), (c, -1, D2, C2), (G0, 1, D2, C2), (b, -1, D3, C3), (PIER(19), 1, D3, C3), (G0, -1, D3, C3))]
    return out+[(0, e, e*k, D0, C0, Y(66), Y(c)) for e in (-1, 1)]+[(0, e, e*(WX-.05), D0, C0, Y(52), Y(66)) for e in (-1, 1)]


WALLS = _walls()


def undersides(ship):
    """Leave out faces nobody can see: those that look straight down just above a deck, and backs that stand against a wall."""
    m, decks = ship.inside, np.array((D0, D1, D2, D3))
    v, keep = np.array(m.v), []
    for f in m.f:
        p = v[list(f[0])]
        n = np.cross(p, np.roll(p, -1, 0)).sum(0)
        l, z = np.linalg.norm(n), p[:, 2].mean()
        below = decks[decks <= z+.02]
        if l < 1e-9 or any(n[a]*e > .985*l and lo-.05 < p[:, 2].min() and p[:, 2].max() < hi+.05 and np.all((c-p[:, a])*e > -.03) and np.all((c-p[:, a])*e < .075)
                           and q0 < p[:, 1-a].min() and p[:, 1-a].max() < q1 for a, e, c, lo, hi, q0, q1 in WALLS):
            continue
        if not (l > 1e-9 and n[2] < -.985*l and len(below) and z-below[-1] < .12):
            keep.append(f)
    m.f = keep


def split_wide(ship, parts):
    """The walls lean in, so the boxes told to the game stop short of them. To share the faces out by room, take the boxes as wide as the walls ever get."""
    wide = {"dining": 14.4, "grand_hall": 14.4, "card_room": 14.4, "library": 14.4, "garden": 14.4, "saloon": 14.4, "bridge": 13.2}
    mine = [r for r in ship.data["rooms"] if r["name"] in wide]
    was = [(r["min"][0], r["max"][0]) for r in mine]
    for r in mine:
        r["min"][0], r["max"][0] = -wide[r["name"]], wide[r["name"]]
    parts = type(ship)._split(ship, parts)
    for r, (lo, hi) in zip(mine, was):
        r["min"][0], r["max"][0] = lo, hi
    garden, rest = (next(p for p in parts if p.name == n) for n in ("room_garden", "rooms"))      # what sticks through the bulkhead shows on the bridge
    past = [min(garden.v[k][1] for k in f[0]) > Y(G0)+.02 for f in garden.f]
    ids = sorted({k for f, out in zip(garden.f, past) if out for k in f[0]})
    new = {k: len(rest.v)+i for i, k in enumerate(ids)}
    rest.v += [garden.v[k] for k in ids]
    rest.f += [(tuple(new[k] for k in f[0]), *f[1:]) for f, out in zip(garden.f, past) if out]
    garden.f = [f for f, out in zip(garden.f, past) if not out]
    print("  past the bulkhead:", sum(past))
    return parts


def build():
    C.set_soft(0)
    set_round(.6)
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
    if fine():
        door_post(ship)
        undersides(ship)
        C.unseen(ship, HULL)
        roof_edge(ship)
    if fine():                                                     # the saloon goes up past the open front of the bridge: one space, so the game draws both together
        rooms_ = ship.data["rooms"]
        rooms_.sort(key=lambda r: r["name"] == "saloon")
        rooms_[-1]["max"][1] = C3
        ship._split = lambda parts: split_wide(ship, parts)
    for k, (y, side) in enumerate(((22.5, "up"), (-22.5, "down"))):
        guns.turret(ship, f"turret_{k+1}", (0, y), "Fine Line", 6, "Calloway", side, scale=1.25)
    for k, (side, *at) in enumerate((("right", 47.2, -8), ("left", 15.8, -8), ("right", -15.8, -8), ("left", -47.2, -8))):
        guns.turret(ship, f"guard_{k+1}", at, "Lash", 4, "Calloway", side, scale=1.3)
    return C.finish(ship)
