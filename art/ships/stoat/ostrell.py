"""Ostrell Heavy's shared parts: faceted hulls, separate armour plates, turrets and tight sloped rooms.

Used by stoat, stoat_crew, mastiff and patience. Flat faces only: nothing Ostrell builds is curved
except a gun barrel and a rocket. Build axes: +X starboard, +Y nose, +Z up.
"""
import math
import numpy as np
from shipkit import Hull, Mesh, T, chain, detail, fine, prims as P, rooms, rot
from shipkit.mats import STEEL, pal

LIGHT, MID, BELLY = "#8C8E90", "#6F7274", "#2F3133"
GREY, DGREY, DARK = pal(LIGHT, .52, .2), pal(MID, .55, .2), pal(BELLY, .7, .1)
RIB, SAGE, SEAT = pal("#8B8F8D", .55, .15), pal("#838D82", .55, .1), pal("#33363A", .85)
ORANGE, YELLOW, RED = pal("#C2622D", .5), pal("#B8923A", .5), pal("#9A2F22", .5)
TAG, WEB, BRONZE = pal("#D9D4C6", .8), pal("#B7AD92", .9), pal("#8A6A3E", .35, .9)
BLACK = pal("#17191A", .6, .1)


# ------------------------------------------------------------------ hull
class Facet(Hull):
    """A hull with flat faces. stations: rows of (s, [(x, z), ...]) giving the starboard half of the
    section from the middle of the belly to the middle of the roof. Every row has the same corners,
    so each corner is a straight crease from tail to nose, always at the same q: see `cq`."""

    def __init__(self, stations, origin_s, ref=None):
        self.st = [float(r[0]) for r in stations]
        self.pts = np.array([r[1] for r in stations], float)
        for row in self.pts:                                   # heights must rise for lookups
            for k in range(1, len(row)):
                row[k, 1] = max(row[k, 1], row[k-1, 1]+1e-4)
        self.s0, self.s1, self.o = self.st[0], self.st[-1], origin_s
        ref = len(stations)//2 if ref is None else ref
        d = np.r_[0, np.cumsum(np.hypot(*np.diff(self.pts[ref], axis=0).T))]
        self.t = d/d[-1]
        self._cache = {}

    def _half(self, s):
        key = round(float(s), 5)
        if key not in self._cache:
            p = np.array([[np.interp(key, self.st, self.pts[:, k, c]) for c in (0, 1)] for k in range(len(self.t))])
            self._cache[key] = (p[:, 0], p[:, 1], self.t, float(np.hypot(*np.diff(p, axis=0).T).sum()))
        return self._cache[key]

    def cq(self, k, port=False):
        """q of corner k, counted from the belly."""
        return 1-self.t[k]/2 if port else self.t[k]/2

    def corners(self):
        return sorted({round(float(q), 5) for k in range(len(self.t)) for q in (self.cq(k), self.cq(k, True))} | {0.0, 1.0})

    def lines(self, step, extra=(), lo=None, hi=None):
        lo, hi = self.s0 if lo is None else lo, self.s1 if hi is None else hi
        own = self.corners() if 0 <= lo and hi <= 1 else self.st
        return super().lines(step, list(extra)+[v for v in own if lo < v < hi], lo, hi)

    def qlines(self, count, extra=()):
        return self.lines(1/count, extra, 0.0, 1.0)

    def skin(self, *a, **k):
        m = super().skin(*a, **k)
        m.f = [(i, mat, False, uv) for i, mat, _, uv in m.f]
        return m

    def _cut(self, s0, s1, q0, q1):
        return ([s0]+[s for s in self.st if s0+.02 < s < s1-.02]+[s1],
                [q0]+[q for q in self.corners() if q0+.002 < q < q1-.002]+[q1])

    def patch(self, s0, s1, q0, q1, mat, uv=None, thick=.06, gap=.008, step=.5, inner="panelgrey"):
        gq = gap/self.perimeter((s0+s1)/2)
        sl, ql = self._cut(s0+gap, s1-gap, q0+gq, q1-gq)
        m = self.skin(sl, ql, mat, uv).join(self.skin(sl, ql, inner, None, out=-thick).flipped())
        return m.join(self._ring(sl, ql, thick, inner, True))

    def jamb(self, s0, s1, q0, q1, depth, mat, step=.5):
        return self._ring(*self._cut(s0, s1, q0, q1), depth, mat, False)

    def _ring(self, sl, ql, depth, mat, outward):
        ring = [(s, ql[0]) for s in sl]+[(sl[-1], q) for q in ql[1:]]+[(s, ql[-1]) for s in sl[-2::-1]]+[(sl[0], q) for q in ql[-2:0:-1]]
        n = len(ring)
        vs = [self.point(*p) for p in ring]+[self.point(*p, -depth) for p in ring]
        f = [(k, (k+1) % n, n+(k+1) % n, n+k) for k in range(n)]
        return Mesh().add(vs, [i[::-1] for i in f] if outward else f, mat)

    def outline(self, s, out=0.0):
        """Section corners all the way round, as (x, y, z)."""
        return [self.point(s, q, out) for q in self.corners()[:-1]]

    def cap(self, s, mat, forward=False, out=0.0):
        p = self.outline(s, out)
        return Mesh().add(p, [tuple(range(len(p)))[::-1] if forward else tuple(range(len(p)))], mat)


def section(w, zb, zt, chine, belly=.62, shoulder=.80, roof=.42, up=.62):
    """The Ostrell section: flat belly, sloped lower side, chine, sloped upper side, flat roof."""
    return [(0, zb), (w*belly, zb), (w, chine), (w*shoulder, chine+(zt-chine)*up), (w*roof, zt), (0, zt)]


# ------------------------------------------------------------------ armour
class Plating:
    """Armour laid out once, then used twice: painted on the atlas and built as raised plates."""

    def __init__(self, hull, s0, s1, qs, size=(.9, 2.2), holes=(), seed=3, saw=.22, tooth=.22):
        """qs: extra q edges on the starboard side; the creases are always edges. size: plate lengths."""
        self.h, self.tooth = hull, tooth
        rng = np.random.default_rng(seed)
        half = sorted({round(float(q), 5) for q in qs} | {q for q in hull.corners() if q <= .5})
        self.cells = []
        for q0, q1 in zip(half, half[1:]):
            must = sorted({s0, s1} | {s for s in hull.st if s0 < s < s1})
            edges = []
            for a, b in zip(must, must[1:]):
                x = a
                while b-x > size[1]:
                    x2 = x+rng.uniform(*size)
                    if b-x2 < size[0]*.6:
                        break
                    edges.append((x, x2))
                    x = x2
                edges.append((x, b))
            teeth = [False]+[bool(rng.random() < saw and e[1] not in must) for e in edges]
            for k, (a, b) in enumerate(edges):
                tone = float(rng.normal(0, .05))
                for port in (False, True):
                    c = (a, b, 1-q1, 1-q0) if port else (a, b, q0, q1)
                    self._place(c, holes, tone if not port else float(rng.normal(0, .05)), teeth[k], teeth[k+1])

    def _place(self, c, holes, tone, t0, t1):
        a, b, q0, q1 = c
        for h0, h1, k0, k1 in holes:                            # cut the plate round any opening
            if a < h1-.01 and b > h0+.01 and q0 < k1-1e-4 and q1 > k0+1e-4:
                for p in ((a, h0, q0, q1), (h1, b, q0, q1), (max(a, h0), min(b, h1), q0, k0), (max(a, h0), min(b, h1), k1, q1)):
                    if p[1]-p[0] > .03 and p[3]-p[2] > .0015:
                        self._place(p, holes, tone, False, False)
                return
        self.cells.append((a, b, q0, q1, tone, t0, t1))

    def _saw(self, s, q0, q1):
        n = max(2, 2*round((q1-q0)*self.h.perimeter(s)/self.tooth/2))
        return [(s+(self.tooth*.45 if k % 2 else 0), q0+(q1-q0)*k/n) for k in range(n+1)]

    def outline(self, c, gap=0.0):
        a, b, q0, q1, _, t0, t1 = c
        g = gap/self.h.perimeter((a+b)/2)
        q0, q1 = q0+g, q1-g
        right = [(s-gap, q) for s, q in self._saw(b, q0, q1)] if t1 else [(b-gap, q0), (b-gap, q1)]
        left = [(s+gap, q) for s, q in self._saw(a, q0, q1)] if t0 else [(a+gap, q0), (a+gap, q1)]
        return right+left[::-1]

    def shade(self, c, dark_below):
        return BELLY if min(c[2], 1-c[3]) < dark_below-1e-4 else LIGHT

    def paint(self, reg, dark_below, odd=.13):
        """dark_below: plates under this q are belly colour."""
        rng = np.random.default_rng(11)
        for c in self.cells:
            col = self.shade(c, dark_below)
            r = rng.random()
            if col == LIGHT and r < odd:
                col = MID if r < odd*.75 else "#A3A5A5"
            o = self.outline(c)
            reg.poly(o, col, rough=float(np.clip(.54+rng.normal(0, .05), .4, .7)), metal=.15,
                     heat=.7 if col == BELLY else None)
            reg.poly(o, "#FFFFFF" if c[4] > 0 else "#000000", alpha=min(abs(c[4]), .12))
            loop = o+o[:1]
            reg.line(loop, 5, "#2A2A28", alpha=.28)              # grime gathers in the gaps
            reg.line(loop, 2.2, "#B4B5B3" if col != BELLY else "#6A6B6A", metal=.6, rough=.4, alpha=.40)
            a, b, q0, q1 = c[:4]
            dq = .05/self.h.perimeter((a+b)/2)
            if q1-q0 > dq*4 and b-a > .3:
                for q in (q0+dq, q1-dq):
                    reg.rivets((a+.05, q), (b-.05, q), 17, 1.6, "#3A3B3B", .6, -1)

    def build(self, ship, uv, group, lift=.035, gap=.012, mat="paint", where="outside"):
        """group(cell) -> part name. Each named part is one plate group the game can knock off."""
        parts = {}
        h = self.h
        for c in self.cells:
            name = group(c)
            if name is None:
                continue
            m = parts.get(name) or parts.setdefault(name, ship.part(name, where=where))
            o = self.outline(c, gap if fine() else 0)
            if not fine():
                o = [(c[1], c[2]), (c[1], c[3]), (c[0], c[3]), (c[0], c[2])]
            n, sides = len(o), fine()
            us = [uv(s, q) for s, q in o] if uv else None
            m.add([h.point(s, q, lift) for s, q in o], [tuple(range(n))], mat, us)
            if sides:
                v = [h.point(s, q, lift) for s, q in o]+[h.point(s, q, -.002) for s, q in o]
                m.add(v, [(k, n+k, n+(k+1) % n, (k+1) % n) for k in range(n)], mat, us and us+us)
        return parts


def groups(nose, tail, mid, roof_q, belly_q):
    """The eight plate groups of data/systems. nose, tail, mid in s; roof_q and belly_q on the starboard side."""
    def f(c):
        s, q = (c[0]+c[1])/2, min(c[2], 1-c[3])
        if s > nose:
            return "plate_nose"
        if s < tail:
            return "plate_tail"
        if q >= roof_q-1e-4:
            return "plate_back"
        if q < belly_q-1e-4:
            return "plate_belly"
        return "plate_%s_%s" % ("left" if c[2] >= .5 else "right", "bow" if s > mid else "quarter")
    return f


def slab4(p, lift, gap, mat, uv=None, thick=None):
    """Raised plate on any four corners, counter-clockwise from outside."""
    p = [np.asarray(q, float) for q in p]
    c = sum(p)/4
    n = np.cross(p[2]-p[0], p[3]-p[1])
    n /= np.linalg.norm(n)
    g = []
    for q in p:
        d = c-q
        g.append(q+d/np.linalg.norm(d)*gap*1.4)
    top, m = [q+n*lift for q in g], Mesh()
    m.add(top, [(0, 1, 2, 3)], mat, uv)
    if detail() < 2:
        m.add(top+g, [(k, 4+k, 4+(k+1) % 4, (k+1) % 4) for k in range(4)], mat, uv and list(uv)*2)
    return m


def wedge(lo, hi, z0, z1, mat, cut=.25, top=None, nose=0.0, tail=0.0):
    """Faceted box between lo and hi (x, y): corners cut in plan, ends slope by nose and tail metres.
    top: extra inset of the roof all round."""
    (x0, y0), (x1, y1) = lo, hi
    c, t = cut, top or 0
    def ring(i, a, b):
        X0, X1, Y0, Y1 = x0+i, x1-i, y0+i+a, y1-i-b
        return [(X0+c, Y0), (X1-c, Y0), (X1, Y0+c), (X1, Y1-c), (X1-c, Y1), (X0+c, Y1), (X0, Y1-c), (X0, Y0+c)]
    a, b = ring(0, 0, 0), ring(t, tail, nose)
    if z1 < z0:                                                 # hanging down: keep faces outwards
        a, b, z0, z1 = b, a, z1, z0
    v = [(x, y, z0) for x, y in a]+[(x, y, z1) for x, y in b]
    f = [(k, (k+1) % 8, 8+(k+1) % 8, 8+k) for k in range(8)]+[tuple(range(8, 16)), tuple(range(8))[::-1]]
    return Mesh().add(v, f, mat)


def beam(a, b, w, mat, h=None):
    """Square bar from a to b."""
    ln = float(np.linalg.norm(np.subtract(b, a)))
    return P.box(w, h or w, ln, mat, min(w, h or w)*.18, (0, 0, ln/2)).moved(P.between(a, b))


# ------------------------------------------------------------------ wings and tails
def wing(root, tip, uv, top="paint", under=DARK, flap=.72, plates=(3, 2), lift=.022):
    """Starboard wing with flat faces. root and tip: (x, y of leading edge, y of trailing edge, z, thickness).
    uv(x, y, side) paints the faces called paint, side 1 on top. Returns (wing, flap, hinge a, hinge b, at)
    with everything in ship axes; at(share of span, share of chord, side) is a point on the skin."""
    root, tip = np.array(root, float), np.array(tip, float)
    def at(u, c, side):
        x, le, te, z, t = root+(tip-root)*u
        k = np.interp(c, [0, .06, .38, flap, 1], [0, .45, 1, .72, .06])
        return (x, le+(te-le)*c, z+side*k*t/2)
    def panel(m, u0, u1, c0, c1, side, mat, raise_=0, gap=0):
        p = [at(u0, c0, side), at(u0, c1, side), at(u1, c1, side), at(u1, c0, side)]
        p = p if side > 0 else p[::-1]
        us = [uv(q[0], q[1], side) for q in p] if mat == "paint" else None
        if raise_ and fine():
            m.join(slab4(p, raise_, gap, mat, us))
        else:
            m.add(p, [(0, 1, 2, 3)], mat, us)
    body, fl = Mesh(), Mesh()
    cs = [0, .06, .38, flap]
    for a, b in zip(cs, cs[1:]):
        panel(body, 0, 1, a, b, 1, DGREY if fine() else top)
        panel(body, 0, 1, a, b, -1, under)
        if fine():
            n = plates[0] if a else 1
            for k in range(n):
                panel(body, k/n, (k+1)/n, a, b, 1, top, lift, .01)
    end = [at(1, c, 1) for c in cs[1:]]+[at(1, c, -1) for c in cs[:0:-1]]+[at(1, 0, 1)]
    body.add(end, [tuple(range(len(end)))], under)
    back = [at(0, flap, 1), at(0, flap, -1), at(1, flap, -1), at(1, flap, 1)]
    body.add(back, [(0, 1, 2, 3)], DARK)
    f0 = flap+.012
    panel(fl, .02, .97, f0, 1, 1, top)
    panel(fl, .02, .97, f0, 1, -1, under)
    for u, s in ((.02, 1), (.97, -1)):
        e = [at(u, f0, 1), at(u, f0, -1), at(u, 1, -1), at(u, 1, 1)]
        fl.add(e, [(0, 1, 2, 3)[::s]], DARK)
    e = [at(.02, 1, 1), at(.02, 1, -1), at(.97, 1, -1), at(.97, 1, 1)]
    fl.add(e, [(0, 1, 2, 3)], DARK)
    e = [at(.02, f0, 1), at(.97, f0, 1), at(.97, f0, -1), at(.02, f0, -1)]
    fl.add(e, [(0, 1, 2, 3)], DARK)
    return body, fl, at(.02, f0, 0), at(.97, f0, 0), at


def hinged(ship, name, mesh, a, b, group, turn, parent=None, **k):
    """Make a part that turns about the line a to b."""
    a = np.asarray(a, float)
    p = ship.part(name, tuple(a), parent)
    p.join(mesh.at(*-a))
    ship.moves(p, group, turn=turn, axis=np.asarray(b, float)-a, **k)
    return p


def canopy(rows, zt, frame=DGREY, r=.035):
    """Framed flat-pane canopy. rows from aft to front: (y at base, y at top, half width at base,
    base height, half width at top, top height or None). The front row leans back as the windscreen."""
    m = Mesh()
    B = lambda k, s: (s*rows[k][2], rows[k][0], rows[k][3])
    U = lambda k, s: (s*rows[k][4], rows[k][1], rows[k][5] if rows[k][5] is not None else zt)
    n = len(rows)
    bars = []
    for k in range(n-1):
        for s in (1, -1):
            q = [B(k, s), B(k+1, s), U(k+1, s), U(k, s)]
            m.add(q, [(0, 1, 2, 3)[::s]], "glass")
            bars += [(B(k, s), B(k+1, s)), (U(k, s), U(k+1, s))]
        m.add([U(k, 1), U(k+1, 1), U(k+1, -1), U(k, -1)], [(0, 1, 2, 3)], "glass")
    m.add([B(n-1, 1), B(n-1, -1), U(n-1, -1), U(n-1, 1)], [(0, 1, 2, 3)], "glass")
    m.add([B(0, 1), U(0, 1), U(0, -1), B(0, -1)], [(0, 1, 2, 3)], frame)
    for k in range(n):
        bars += [(B(k, 1), U(k, 1)), (B(k, -1), U(k, -1)), (U(k, 1), U(k, -1))]
    bars += [(B(n-1, 1), B(n-1, -1)), (B(0, 1), B(0, -1))]
    if detail() < 2:
        for a, b in bars:
            m.join(beam(a, b, r*2, frame))
    return m


# ------------------------------------------------------------------ tail, legs, small jets
def stern(ship, hull, depth, bells, wall=.13):
    """Rockets sunk in the open flat tail. bells: (x, z, radius, y of the mouth). Hull skin starts at hull.s0."""
    out, s = ship.outside, hull.s0
    a, b = hull.outline(s), hull.outline(s, -wall)
    n = len(a)
    out.add(a+b, [(k, (k+1) % n, n+(k+1) % n, n+k) for k in range(n)], DGREY)
    c = hull.outline(s+depth, -wall)
    out.add(b+c, [(k, (k+1) % n, n+(k+1) % n, n+k) for k in range(n)], "darkmetal")
    out.join(hull.cap(s+depth, "throat", out=-wall))
    if fine():
        for k in range(n):                                      # bolts round the rim, as drawn
            p, q = np.array(a[k]), np.array(a[(k+1) % n])
            i, j = np.array(b[k]), np.array(b[(k+1) % n])
            m = max(1, int(np.linalg.norm(q-p)/.28))
            for t in (np.arange(m)+.5)/m:
                c0 = ((p+(q-p)*t)+(i+(j-i)*t))/2
                out.join(P.cyl(.018, .012, STEEL, 6).turned("x", 90).at(c0[0], c0[1], c0[2]))
    for k, (x, z, r, y) in enumerate(bells):
        out.join(P.bell(r, r*1.75, outer="darkmetal").moved(chain(T(x, y, z), rot("x", -90))))
        ship.engine(f"engine_main_{k+1}", (x, y, z), (0, -1, 0), r)


def lift_engine(ship, name, x, y, z, r, doors=True):
    """Lift rocket with its mouth just inside the belly at z, behind two doors that open with `lift`."""
    ship.outside.join(P.bell(r, r*1.2, hoops=2, n=28).at(x, y, z))
    ship.outside.join(P.ring(P.rounded(r*2.5, r*2.5, .02, 1), P.rounded(r*2.06, r*2.06, .02, 1), -.05, .012, DGREY).at(x, y, z))
    ship.engine(name, (x, y, z-.05), (0, 0, -1), r, "lift", bay="lift" if doors else None)
    if doors:
        tag = name.split("engine_")[-1]
        for s in (1, -1):
            d = ship.part(f"panel_{tag}_{'r' if s > 0 else 'l'}", (x+s*r*1.08, y, z-.055))
            d.join(P.box(r*1.07, r*2.2, .025, DARK, .006, (-s*r*.535, 0, -.012)))
            ship.moves(d, "lift", turn=s*-100, axis="y")


def leg(ship, name, x, y, z, drop, r, folds, fold_deg=88, pad=None, strut=.07, door_z=None, group="gear"):
    """Leg with wheels, or a pad for the big VTOL ships, drawn down. folds: +1 forward, -1 aft.
    door_z: height of the two doors over its well, or None for no doors."""
    p = ship.part(name, (x, y, z))
    p.join(P.gear_pad(drop, pad, strut) if pad else P.gear_leg(drop, 2, r, r*.62, strut))
    ship.moves(p, group, turn=-fold_deg*folds, axis="x", rest=1, start=.3)
    ship.foot(name, (x, y, z-drop), group)
    if door_z is not None:
        w = max(pad or 0, r*1.3)+.06
        ln = drop*.92+r
        ship.outside.join(P.box(w*2, ln, .02, "throat", 0, (x, y+folds*(ln/2-r), door_z+.02)))
        for s in (1, -1):
            d = ship.part(f"{name}_door_{'r' if s > 0 else 'l'}", (x+s*w, y, door_z))
            d.join(P.box(w*.98, ln, .03, DARK, .008, (-s*w/2, folds*(ln/2-r), 0)))
            ship.moves(d, group, turn=s*-95, axis="y", end=.3)


def jets(ship, name, p, n, rows=2, cols=2, scale=1.0):
    """Small thruster block at p, firing along n."""
    m = np.eye(4)
    m[:3] = P.between(p, np.add(p, n))[:3]
    if detail() < 2:
        ship.outside.join(P.thruster_block(rows, cols).moved(chain(m, np.diag([scale, scale, scale, 1]))))
    ship.engine(name, p, n, .07*scale, "small")


# ------------------------------------------------------------------ guns
def rotary(k=1.0, barrels=6, length=1.5):
    """Pattern 60: grey rotary gun along +Y, trunnion at the origin. k scales with gun size."""
    m = P.box(.26*k, .7*k, .28*k, DGREY, .03*k, (0, .0, 0))
    m.join(P.box(.20*k, .34*k, .10*k, GREY, .02*k, (0, -.1*k, .17*k)))
    f = rot("x", -90)
    if detail() == 2:
        return m.join(P.cyl(.08*k, length*k, "darkmetal", 8).moved(chain(T(0, .3*k, 0), f)))
    for i in range(barrels if fine() else 3):
        t = 2*math.pi*i/(barrels if fine() else 3)
        m.join(P.cyl(.021*k, length*k, "darkmetal", 8).moved(chain(T(.062*k*math.cos(t), .3*k, .062*k*math.sin(t)), f)))
    for y, r in ((.34, .115), (.8, .1), (length+.18, .1)):
        m.join(P.cyl(r*k, .07*k, GREY, 12).moved(chain(T(0, y*k, 0), f)))
    return m


def pike(k=1.0, length=1.3):
    """One plain black barrel with a brass collar, for the Pike Single."""
    f = rot("x", -90)
    m = P.box(.16*k, .5*k, .2*k, BLACK, .02*k)
    m.join(P.cyl(.035*k, length*k, BLACK, 10).moved(chain(T(0, .2*k, 0), f)))
    m.join(P.cyl(.052*k, .16*k, BRONZE, 10).moved(chain(T(0, .35*k, 0), f)))
    return m.join(P.cyl(.055*k, .14*k, BLACK, 10).moved(chain(T(0, (length+.12)*k, 0), f)))


def turret(ship, name, at, w, guns, k, down=False, h=None, facing=0, points=None, low=-10):
    """Faceted turret on the roof, or under the belly. guns: x offsets. points: the hardpoint in data/systems
    for each gun, or None, or a single one for them all. The game aims it: see ship.turret."""
    x, y, z = at
    s = -1 if down else 1
    h = h or w*.42
    ship.outside.join(P.cyl(w*.62, .1, DGREY, 16).at(x, y, z-.05))
    base = ship.part(f"turret_{name}", at)
    L = w*.62
    body = wedge((-w/2, -L), (w/2, L), 0, s*h, GREY, w*.2, w*.10, w*.18, w*.05)
    body.join(wedge((-w*.36, -L*.7), (w*.36, L*.2), s*h, s*h*1.22, DGREY, w*.1, w*.05))
    if fine():
        for e in (-1, 1):
            body.join(P.box(.02, L*.9, h*.45, DGREY, .008, (e*w*.475, 0, s*h*.42)))
            body.join(P.box(w*.16, .02, h*.2, "throat", 0, (e*w*.2, -L*.99, s*h*.5)))
        body.join(P.box(w*.18, .05, h*.18, "glass", .01, (0, L*.80, s*h*.74)))
    f = rot("z", facing)
    base.join(body.moved(f))
    piv = (f @ np.array([0, L*.66, s*h*.45, 1]))[:3]
    g = ship.part(f"turret_{name}_guns", tuple(np.add(at, piv)), base.name)
    for gx in guns:
        g.join(rotary(k).at(gx, 0, 0).moved(f))
    if points and len(points) == 1:                             # several barrels, one hardpoint: it fires from between them
        guns = (0,)
    named = [(p.replace(" ", "_"), tuple((f @ np.array([x, 0, 0, 0]))[:3])) for p, x in zip(points or [name], guns) if p]
    ship.turret(f"turret_{name}", base, g, 1.72*k, rest=tuple((f @ np.array([0, 1, 0, 0]))[:3]), up=(0, 0, s), low=low, guns=named)
    return base


# ------------------------------------------------------------------ rooms
def rib(hull, s, z0, z1, inset=.14, depth=.1, width=.1, mat=RIB):
    """A frame that follows the walls from floor to ceiling on both sides."""
    m, y = Mesh(), s-hull.o
    for port in (False, True):
        a, b = sorted((hull.q_at(s, z0, port), hull.q_at(s, z1, port)))
        qs = [a]+[q for q in hull.corners() if a+.002 < q < b-.002]+[b]
        o = [hull.point(s, q, -inset+.02) for q in qs]
        i = [hull.point(s, q, -inset-depth) for q in qs]
        n = len(qs)
        w = width/2
        v = [(x, y+d, z) for d in (-w, w) for r in (o, i) for x, _, z in r]
        for k in range(n-1):
            m.add([v[j] for j in (n+k, n+k+1, 3*n+k+1, 3*n+k)], [(0, 1, 2, 3)], mat)
            m.add([v[j] for j in (k, k+1, n+k+1, n+k)], [(0, 1, 2, 3)], mat)
            m.add([v[j] for j in (3*n+k, 3*n+k+1, 2*n+k+1, 2*n+k)], [(0, 1, 2, 3)], mat)
    return m


def square_lamp(ship, name, x, y, z, energy=1.0, reach=6.0):
    ship.inside.join(P.box(.42, .56, .05, BLACK, .01, (x, y, z-.025))).join(P.box(.32, .46, .012, "light", 0, (x, y, z-.056)))
    ship.lamp(name, (x, y, z-.2), "#F4F6FF", energy, reach)


def alert_lamp(ship, x, y, z, side):
    ship.inside.join(P.box(.07, .2, .09, BLACK, .015, (x, y, z))).join(P.box(.03, .15, .05, "lightred", .01, (x-side*.04, y, z)))


def room(ship, hull, name, label, s0, s1, z0, z1, deck, holes=(), lamps=None, pipes=True, rails=ORANGE,
         ribs=1.5, walk=.7, red=True, energy=1.0, inset=.14, no_rib=(), **k):
    """An Ostrell room: grey plate walls, frames, dark ceiling with pipes, grab rails, slatted walkway."""
    k = {"wall_mat": "panelgrey", "floor_mat": "deckdark", "ceil_mat": "darkmetal", **k}
    rooms.room(ship, hull, name, label, s0, s1, z0, z1, deck, inset=inset, holes=holes, **k)
    ins, o = ship.inside, hull.o
    n = max(1, round((s1-s0)/ribs))
    for i in range(n+1):
        s = min(max(s0+(s1-s0)*i/n, s0+.1), s1-.1)
        if not any(a-.08 < s < b+.08 for a, b in [h[:2] for h in holes]+list(no_rib)):
            ins.join(rib(hull, s, z0, z1, inset))
    if walk:
        hole = k.get("floor_hole")
        for a, b in ([(s0, s1)] if not hole else [(s0, hole[0]), (hole[1], s1)]):
            if b-a > .1:
                ins.join(P.box(walk, b-a, .02, "grate", 0, (0, (a+b)/2-o, z0+.01)))
                for e in (-1, 1):
                    ins.join(P.box(.03, b-a, .026, TAG, 0, (e*(walk/2+.03), (a+b)/2-o, z0+.013)))
    mid = (s0+s1)/2
    hw = lambda z: min(hull.half_width(s, z, inset) for s in (s0+.05, mid, s1-.05))
    top = max(.3, hw(z1-.05))
    if pipes and fine():
        for e in (-1, 1):
            for j, (r, m) in enumerate(((.045, "bare"), (.025, "darkmetal"), (.018, STEEL), (.022, rails))):
                x = e*(.32+j*.11)
                if abs(x) < top-.05:
                    ins.join(P.rod((x, s0-o+.03, z1-.07), (x, s1-o-.03, z1-.07), r, m, 10))
    if rails:
        for e in (-1, 1):
            x = e*(hw(z1-.28)-.16)
            if abs(x) > .45:
                pts = [(x, s0-o+.12, z1-.26), (x, s1-o-.12, z1-.26)]
                ins.join(P.rod(*pts, .018, rails, 8))
                for y in np.linspace(pts[0][1]+.1, pts[1][1]-.1, max(2, round((s1-s0)/1.6))):
                    ins.join(P.rod((x, y, z1-.26), (x+e*.10, y, z1-.12), .012, BLACK, 6))
    lamps = max(1, round((s1-s0)/2.6)) if lamps is None else lamps
    for i in range(lamps):
        square_lamp(ship, f"light_{name}_{i+1}", 0, s0+(s1-s0)*(i+.5)/lamps-o, z1, energy)
    if red:
        for e in (-1, 1):
            alert_lamp(ship, e*(hw(z1-.45)-.1), s1-o-.35, z1-.45, e)


def bulkhead(ship, hull, s, z0, z1, doors=(), inset=.14, thick=.1):
    """Partition in Ostrell colours, with a hazard sill and orange-lined doors."""
    for d in doors:
        d.setdefault("frame", ORANGE if d.get("airtight") else RIB)
        d.setdefault("stripe", YELLOW)
    rooms.partition(ship, hull, s, z0, z1, doors, inset, thick, ("panelgrey", "panelgrey"))
    if fine():
        for d in doors:
            for e in (-1, 1):
                ship.inside.join(P.box(d["w"], .08, .012, YELLOW, 0, (d["x"], s-hull.o+e*.12, z0+.008)))


# ------------------------------------------------------------------ furniture. Fronts face -Y unless said
def put(ship, mesh, x, y, z, size=None, turn=0, kind="furniture"):
    """Stand a thing on the floor at (x, y, z), turned about Z, with a box people bump into."""
    ship.inside.join(mesh.moved(chain(T(x, y, z), rot("z", turn))))
    if size:
        ship.solid((x, y, z+size[2]/2), size, rot("z", turn), kind=kind)


def lockers(w=1.2, h=1.8, d=.45, cols=2, rows=3, mat="sage"):
    m = P.box(w, d, h, DGREY, .01, (0, 0, h/2))
    for i in range(cols):
        for j in range(rows):
            cw, ch = w/cols, h/rows
            x, z = -w/2+cw*(i+.5), ch*(j+.5)
            m.join(P.box(cw-.03, .03, ch-.03, mat, .012, (x, -d/2-.012, z)))
            if fine():
                m.join(P.handle(.16, BLACK, .01, .035).turned("x", 90).at(x, -d/2-.027, z))
                m.join(P.box(.12, .004, .07, YELLOW if (i+j) % 3 == 1 else TAG, 0, (x, -d/2-.029, z-ch*.28)))
                for e in (-1, 1):
                    m.join(P.box(.035, .03, .06, BLACK, .005, (x+e*cw*.3, -d/2-.035, z+ch/2-.04)))
    return m


def screen(ship, name, at, n, w, h, up=(0, 0, 1)):
    """A glowing screen at `at` facing n, its own part so the interface can draw on it."""
    n, up = np.asarray(n, float)/np.linalg.norm(n), np.asarray(up, float)
    r = np.cross(-n, up)
    r /= np.linalg.norm(r)
    u = np.cross(n, r)
    m = np.eye(4)
    m[:3, 0], m[:3, 1], m[:3, 2], m[:3, 3] = r, u, n, at
    ship.inside.join(P.box(w+.05, h+.05, .05, BLACK, .012, (0, 0, -.028)).moved(m))
    p = ship.part(name, at, where="inside")
    p.add([tuple(r*x*w/2+u*y*h/2+n*.002) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))], [(0, 1, 2, 3)], "screen")
    ship.screen(name, p, (w, h))


def console(w=1.0, d=.5, h=.78):
    """Desk with a sloped switch panel. The person sits on the -Y side."""
    m = P.box(w, d, .14, RIB, .02, (0, 0, h-.07)).join(P.box(w*.86, d*.4, h-.14, DGREY, .01, (0, d*.25, (h-.14)/2)))
    p = P.box(w*.9, .3, .03, BLACK, .008)
    if fine():
        rng = np.random.default_rng(5)
        for i in range(int(w*.8/.07)):
            for j in range(3):
                c = ("lightgreen", RED, TAG, DGREY, "lightamber")[int(rng.choice(5, p=(.12, .12, .3, .38, .08)))]
                p.join(P.box(.032, .03, .03, c, .005, (-w*.39+i*.07, -.09+j*.09, .022)))
    return m.join(p.turned("x", 28).at(0, d*.12, h+.06))


def seat():
    return P.seat(DGREY, SEAT, SEAT)


def station(ship, role, x, y, z, face, w=.95, screens=2, reach=.62):
    """Crew seat with desk and screens. face: 'x+', 'x-', 'y+' or 'y-', the way the person looks."""
    a = {"y+": 0, "x-": 90, "y-": 180, "x+": -90}[face]
    f = (rot("z", a) @ np.array([0, 1, 0, 0]))[:3]
    r = (rot("z", a) @ np.array([1, 0, 0, 0]))[:3]
    c = np.array([x, y, z])
    put(ship, seat(), x, y, z, (.5, .55, .55), a)
    d = c+f*(reach+.2)
    put(ship, console(w), *d, (w, .45, .8), a)
    for i in range(screens):
        o = (i-(screens-1)/2)*(w/screens)
        s = c+f*(reach+.22)+r*o+np.array([0, 0, 1.12])
        screen(ship, f"screen_{role}_{i+1}", tuple(s), tuple(-f-r*o*.5+np.array([0, 0, .12])), min(.46, w/screens-.05), .32)
    ship.seat(f"seat_{role}", tuple(c+[0, 0, .52]), tuple(c+[0, 0, 1.25]), role, tuple(f))


def fuses(ship, name, x, y, z, side):
    """Shelf of eight glass fuses on a side wall. side: +1 on the starboard wall."""
    m = P.box(.62, .1, .56, "darkmetal", .015, (0, 0, 0)).join(P.box(.7, .14, .05, RIB, .012, (0, -.02, .31)))
    for i in range(4):
        for j in range(2):
            c = (-.225+i*.15, -.09, -.13+j*.27)
            m.join(P.cyl(.018, .15, "lightamber", 8).at(c[0], c[1], c[2]-.075))
            for e in (-.085, .075):
                m.join(P.cyl(.028, .03, BRONZE, 10).at(c[0], c[1], c[2]+e-.01))
    ship.inside.join(m.moved(chain(T(x, y, z), rot("z", -90*side))))
    ship.term(name, (x-side*.1, y, z), "fuses", (-side, 0, 0))


UNIT = {"reactor": ("darkmetal", "lightamber"), "cooler": (RIB, "lightgreen"), "shield": (GREY, "lightgreen"),
        "long_drive": ("darkmetal", "lightgreen"), "air_plant": (SAGE, "lightgreen"), "scanner": (GREY, "lightgreen"),
        "engines": ("darkmetal", "lightamber"), "tanks": (RIB, "lightgreen")}


def unit(kind, sx, sy, sz):
    """One of the eight ship parts, standing on its slide-out rails. Each kind reads differently at a glance."""
    mat, lamp = UNIT[kind]
    m = Mesh()
    for e in (-1, 1):
        m.join(P.box(.05, sy, .05, YELLOW, .008, (e*sx*.36, 0, .025)))
    b, h = .05, sz-.05
    if kind in ("reactor", "long_drive", "tanks"):
        r = min(sx, h)/2*.86
        for e in (-1, 1):
            m.join(P.box(sx, .08, h, DGREY, .02, (0, e*(sy/2-.04), b+h/2)))
        m.join(P.cyl(r, sy-.1, mat, 20).turned("x", -90).at(0, -sy/2+.05, b+h/2))
        for t in np.linspace(-.3, .3, 3 if kind != "tanks" else 2):
            m.join(P.cyl(r*1.08, .06, RIB if kind != "reactor" else ORANGE, 20).turned("x", -90).at(0, t*sy-.03, b+h/2))
        if kind == "reactor":
            m.join(P.cyl(r*.35, .02, lamp, 16).turned("x", 90).at(0, -sy/2-.004, b+h/2))
    else:
        m.join(P.box(sx, sy, h, mat, .03, (0, 0, b+h/2)))
        n = 7 if kind in ("cooler", "air_plant") else 0
        for i in range(n if fine() else 0):
            m.join(P.box(sx*.8, .03, h*.045, "darkmetal", 0, (0, -sy/2-.006, b+h*(.25+.09*i))))
        if kind == "shield":
            for e in (-1, 0, 1):
                m.join(P.cyl(sx*.09, h*.16, BRONZE, 12).at(e*sx*.28, 0, sz))
        if kind == "scanner":
            m.join(P.box(sx*.7, .02, h*.4, "screen", 0, (0, -sy/2-.008, b+h*.6)))
    if fine():
        m.join(P.box(.05, .02, .03, lamp, .004, (sx*.36, -sy/2-.012, b+h*.88)))
        m.join(P.box(.16, .006, .07, TAG, 0, (-sx*.25, -sy/2-.012, b+h*.9)))
        m.join(P.handle(min(.3, sx*.5), YELLOW, .014, .05).turned("x", 90).at(0, -sy/2-.01, b+h*.12))
    return m


def bay(ship, kind, x, y, z, size, turn=0, solid=True, reach=1.3):
    """Fit a ship part where a person can reach it. turn: which way its front looks, 0 is aft."""
    m = unit(kind, *size)
    ship.inside.join(m.moved(chain(T(x, y, z), rot("z", turn))))
    if solid:
        ship.solid((x, y, z+size[2]/2), size, rot("z", turn), kind="furniture")
    f = (rot("z", turn) @ np.array([0, -1, 0, 0]))[:3]
    at = np.array([x, y, z+size[2]*.6])+f*size[1]/2
    ship.term(f"term_{kind}", tuple(at), kind, tuple(f), reach)


def bunks(n=2, w=.8, ln=1.95, gap=.95, base=.35):
    """Stack of bunks along Y, open side towards -X."""
    m = Mesh()
    for k in range(n):
        z = base+k*gap
        m.join(P.box(w, ln, .08, RIB, .015, (0, 0, z))).join(P.box(w-.08, ln-.1, .12, pal("#5B6250", .95), .04, (0, 0, z+.1)))
        m.join(P.box(w-.2, .34, .1, TAG, .04, (0, ln/2-.25, z+.2)))
        m.join(P.box(.02, ln*.6, .14, YELLOW, .006, (-w/2, -.2, z+.12)))
    for a in (-1, 1):
        for b in (-1, 1):
            m.join(P.box(.05, .05, base+n*gap-.25, DGREY, .008, (a*(w/2-.03), b*(ln/2-.03), (base+n*gap-.25)/2)))
    return m


def gunrack(w=1.2, n=6):
    m = P.box(w, .1, 1.5, "darkmetal", .015, (0, .05, .85)).join(P.box(w, .3, .06, RIB, .015, (0, -.08, 1.2)))
    m.join(P.box(w, .32, .16, "sage", .02, (0, -.08, .08)))
    for i in range(n):
        x = -w/2+w*(i+.5)/n
        m.join(P.box(.05, .09, .5, BLACK, .01, (x, -.12, .55))).join(P.box(.045, .06, .4, DGREY, .008, (x, -.12, .98)))
        m.join(P.cyl(.014, .35, STEEL, 8).at(x, -.12, 1.18)).join(P.box(.05, .1, .16, SAGE, .01, (x, -.12, .25)))
    return m


def table(w=1.6, d=.75, h=.76):
    return P.box(w, d, .05, RIB, .015, (0, 0, h)).join(P.box(w*.6, .12, h, DGREY, .01, (0, 0, h/2))).join(P.box(w*.7, d*.7, .04, DGREY, .01, (0, 0, .02)))


def bench(w=1.6, d=.38, h=.46):
    return P.box(w, d, .09, SEAT, .025, (0, 0, h-.045)).join(P.box(w*.9, d*.5, h-.09, DGREY, .01, (0, 0, (h-.09)/2)))


def mug(color=None):
    c = pal(color or "#C9C4B4", .45)
    m = P.lathe([(.038, 0), (.04, .09)], c, 12, True).join(P.lathe([(.034, .01), (.036, .09)], c, 12).flipped())
    return m.join(P.tube([(.038, 0, .075), (.065, 0, .07), (.065, 0, .03), (.038, 0, .02)], .006, c, 6))


def counter(w=2.0, d=.6, h=.92):
    """Galley counter: cupboards, hob, sink and kettle."""
    m = lockers(w, h-.05, d, max(2, round(w/.6)), 1).join(P.box(w+.02, d+.04, .05, "bare", .01, (0, 0, h-.025)))
    if fine():
        m.join(P.box(.5, .36, .012, BLACK, .004, (-w*.28, 0, h+.004))).join(P.box(.44, .34, .02, "darkmetal", .004, (w*.26, 0, h)))
        m.join(P.tube([(w*.26, .24, h), (w*.26, .24, h+.28), (w*.26, .06, h+.28), (w*.26, .06, h+.22)], .013, STEEL, 8, .06))
        m.join(P.lathe([(.09, 0), (.1, .03), (.085, .15), (.03, .19), (0, .2)], "bare", 18, True).at(-w*.3, 0, h+.01))
        m.join(P.tube([(-w*.3-.08, 0, h+.12), (-w*.3-.1, 0, h+.27), (-w*.3+.1, 0, h+.27), (-w*.3+.08, 0, h+.12)], .01, BLACK, 6, .05))
    return m


def washroom():
    """Steel toilet and basin against a wall at +Y, 1.1 m wide."""
    m = P.lathe([(.12, 0), (.15, .2), (.2, .4), (.2, .42), (0, .421)], "bare", 18, True).at(-.28, -.1, 0)
    m.join(P.box(.42, .1, .7, RIB, .02, (-.28, .16, .5)))
    m.join(P.box(.42, .34, .12, "bare", .03, (.3, .05, .84))).join(P.box(.34, .02, .45, "bare", .005, (.3, .2, 1.5)))
    return m.join(P.tube([(.3, .18, .9), (.3, .18, 1.06), (.3, .04, 1.04)], .012, STEEL, 8, .04))


def medbed():
    """Sick bay bed along Y with a hood of instruments at the head (+Y)."""
    m = P.box(.8, 2.0, .3, RIB, .04, (0, 0, .5)).join(P.box(.7, 1.9, .1, TAG, .04, (0, 0, .7))).join(P.box(.5, 1.6, .35, DGREY, .02, (0, 0, .18)))
    m.join(P.box(.5, .3, .08, pal("#EDEAE0", .9), .03, (0, .74, .78)))
    return m.join(P.box(.86, .28, .4, GREY, .05, (0, .95, 1.25))).join(P.box(.5, .02, .22, "screen", 0, (0, .80, 1.25))).join(P.box(.3, .1, .8, DGREY, .02, (0, 1.05, .8)))


# ------------------------------------------------------------------ way in
def side_ramp(ship, hull, hole, floor, inside_room, uv, width, treads=7, open_deg=None, name="door_entry"):
    """A side panel that hinges out at the sill and becomes steps down to the ground. Starboard side.
    Call it after the rooms, because it trims their floor boxes back to the sill."""
    s0, s1, q0, q1 = hole
    mid, y = (s0+s1)/2, (s0+s1)/2-hull.o
    a, b = np.array(hull.point(mid, q0)), np.array(hull.point(mid, q1))
    p = ship.part(name, tuple(a))
    p.join(hull.patch(*hole, "paint", uv, thick=.07, inner=RIB).at(*-a))
    ln = float(np.hypot(*(b-a)[[0, 2]]))
    drop = floor-ship.data["ground"]
    down = math.asin(min(.95, drop/ln))
    lean = math.atan2(b[0]-a[0], b[2]-a[2])                     # how far the shut panel already leans out
    turn = math.degrees(math.pi/2+down-lean)
    ship.moves(p, name, turn=turn if open_deg is None else open_deg, axis="y")
    run = math.sqrt(max(.1, ln*ln-drop*drop))
    # steps, drawn where they are when open and turned back to shut
    back = rot("y", -turn)
    if detail() < 2:
        for i in range(treads):
            t = (i+.6)/treads
            p.join(P.box(.2, width*.82, .03, "grate", .004, (run*t+.02, 0, -drop*t+.10)).moved(back))
            for e in (-1, 1):
                p.join(P.box(.16, .02, .12, YELLOW, .004, (run*t+.02, e*width*.42, -drop*t+.05)).moved(back))
    d = math.degrees(math.atan2(drop, run))
    if d < 45:
        ship.solid((a[0]+run/2, y, floor-drop/2), (ln, width, .06), rot("y", d), "ramp", name, "open")
    else:                                                       # too steep to walk up as a slope
        n = max(treads, int(run/.153))                          # a person covers two of these at a time
        for i in range(n):
            ship.solid((a[0]+run*(i+.5)/n, y, floor-drop*i/n-.03), (run/n+.03, width, .06), kind="ramp", door=name, when="open")
    ship.solid((a[0], y, floor+1.0), (.12, width, 2.0), door=name)
    ship.door(name, (a[0], y, floor), (width, float(b[2]-floor)), (inside_room, "outside"), airtight=True, seconds=3)
    ship.entry("entry", (a[0]+run+.5, y, ship.data["ground"]), name)
    ship.outside.join(hull.jamb(*hole, .16, DGREY))
    edge = round(float(a[0]), 4)                                # the floor stops at the sill, so the steps are clear
    for f in ship.data["solids"]:
        if f["kind"] == "floor" and abs(-f["pos"][2]-y) < f["half"][2]+width/2 and f["pos"][0]+f["half"][0] > edge:
            lo = f["pos"][0]-f["half"][0]
            f["pos"][0], f["half"][0] = (lo+edge)/2, (edge-lo)/2


def stencil(reg, text, s, q, px, port, color="#D9DAD6"):
    """Small stencilled marking; the cut bars make it read as sprayed through a plate."""
    reg.text(text, s, q, px, color, font="Barlow-SemiBold.ttf", turn=port, tracking=px*.06, alpha=.85)
