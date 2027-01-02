"""Ostrell Heavy's shared parts: faceted hulls, separate armour plates, turrets and tight sloped rooms.

Used by stoat, stoat_crew, mastiff and patience. Flat faces only: nothing Ostrell builds is curved
except a gun barrel and a rocket. Build axes: +X starboard, +Y nose, +Z up.
"""
import math
import numpy as np
import shipkit
from shipkit import Hull, Mesh, T, chain, detail, fine, parts as K, prims as P, rooms, rot
from shipkit.fittings import collar, door_button, flange
from shipkit.mats import STEEL, pal
from .looks import *
from .looks import front
from .furniture import bench, bunks, console, counter, gunrack, kettle, lockers, medbed, mirror, mug, table, washroom
from .machines import cradle, unit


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

    def __init__(self, hull, s0, s1, qs, size=(.9, 2.2), holes=(), seed=3, saw=.22, tooth=.22, square_ends=False):
        """qs: extra q edges on the starboard side; the creases are always edges. size: plate lengths.
        square_ends: no saw joint where a cut round an opening took away the plate that fits into it."""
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
        if square_ends:
            ends = [{(c[i], c[2], c[3]) for c in self.cells if c[5+i]} for i in (0, 1)]
            self.cells = [(a, b, q0, q1, tone, t0 and (a, q0, q1) in ends[1], t1 and (b, q0, q1) in ends[0])
                          for a, b, q0, q1, tone, t0, t1 in self.cells]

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
        """dark_below: plates under this q are belly colour. Only shades and dirt: edges, bolts and letters are real."""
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
            for w, al in ((16, .07), (9, .09)):                  # grime gathers towards the gaps
                reg.line(o+o[:1], w, "#2A2A28", alpha=al)

    def build(self, ship, uv, group, lift=.035, gap=.012, mat="paint", where="outside", every=.30, head=.010):
        """group(cell) -> part name. Each named part is one plate group the game can knock off.
        every: metres between bolts; plates over 4 m long go without."""
        parts = {}
        h = self.h
        self.lift, self.placed = lift, []
        for c in self.cells:
            name = group(c)
            if name is None:
                continue
            m = parts.get(name) or parts.setdefault(name, ship.part(name, where=where))
            o = self.outline(c, gap if fine() else 0)
            if not fine():
                o = [(c[1], c[2]), (c[1], c[3]), (c[0], c[3]), (c[0], c[2])]
            n = len(o)
            us = [uv(s, q) for s, q in o] if uv else None
            first = len(m.f)
            v = [h.point(s, q, lift) for s, q in o]
            strips = self._strips(c, gap, lift) if fine() else None
            if strips:
                for p in strips:
                    m.add([h.point(*k, lift) for k in p], [(0, 1, 2), (0, 2, 3)], mat, [uv(*k) for k in p] if uv else None)
            else:
                m.add(v, [tuple(range(n))], mat, us)
            if fine():
                low = min(c[2], 1-c[3]) < h.cq(2)-1e-4
                m.add(v+[h.point(s, q, -.002) for s, q in o], [(k, n+k, n+(k+1) % n, (k+1) % n) for k in range(n)], (BLACK if low else DGREY) if mat == "paint" else mat)
                self.placed.append((c, m, m.f[first:first+(len(strips)*2 if strips else 1)]))
                if every and c[1]-c[0] < 4:
                    self._bolt(m, c, lift, gap, every, head)
        return parts

    def _strips(self, c, gap, lift):
        """Bands across a plate on a twisted part of the hull, narrow enough to follow it. None for a flat plate."""
        a, b, q0, q1, _, t0, t1 = c
        p = [np.array(self.h.point(s, q, lift)) for s, q in ((a, q0), (b, q0), (b, q1), (a, q1))]
        n = np.cross(p[1]-p[0], p[3]-p[0])
        if abs(np.dot(p[2]-p[0], n)) < .003*np.linalg.norm(n):
            return None
        g = gap/self.h.perimeter((a+b)/2)
        line = lambda s, saw, d: [(x+d, q) for x, q in self._saw(s, q0+g, q1-g)] if saw else [(s+d, q0+g), (s+d, q1-g)]
        lo, hi = line(a, t0, gap), line(b, t1, -gap)
        qs = sorted({round(q, 9) for _, q in lo+hi} | set(np.linspace(q0+g, q1-g, 5)))
        at = lambda row, q: float(np.interp(q, [k for _, k in row], [x for x, _ in row]))
        return [[(at(hi, u), u), (at(hi, v), v), (at(lo, v), v), (at(lo, u), u)] for u, v in zip(qs, qs[1:]) if v-u > 1e-7]

    def _bolt(self, m, c, lift, gap, every, r):
        a, b, q0, q1 = c[:4]
        per = self.h.perimeter((a+b)/2)
        e = gap+.045
        deep = .10 if c[5] else 0                               # clear of the teeth
        w, t = b-a-2*e-deep, (q1-q0)*per-2*e
        if w < .10 or t < .06:
            return
        nx, nq = max(2, round(w/every)+1), max(2, round(t/every)+1)
        S, Q = np.linspace(a+e+deep, b-e, nx), np.linspace(q0+e/per, q1-e/per, nq)
        spots = [(s, q) for s in S for q in (Q[0], Q[-1])]+[(s, q) for q in Q[1:-1] for s in (S[0], S[-1])]
        p = [np.array(self.h.point(*k, lift)) for k in ((a, q0), (b, q0), (b, q1))]
        n = np.cross(p[1]-p[0], p[2]-p[0])
        f = P.between((0, 0, 0), n if np.linalg.norm(n) else (0, 0, 1))
        top = P.lathe([(r, 0), (r*.9, r*.6)], DARK if min(q0, 1-q1) < self.h.cq(2)-1e-4 else STEEL, 6, cap1=True, smooth=False).moved(f)
        for s, q in spots:
            m.join(top.at(*self.h.point(float(s), float(q), lift)))

    def say(self, text, s, q, high, mat=None, font="Barlow-SemiBold.ttf"):
        """Stencil on the plate at (s, q), kept inside that one plate and lost with it."""
        if not fine():
            return
        port = q > .5
        for c, m, top in self.placed:
            if c[0] <= s <= c[1] and c[2] <= q <= c[3]:
                word = K.letters(text, high, mat or pal("#D9DAD6", .6), font)
                a, b = word.bounds()
                per = self.h.perimeter(s)
                roomy = min((c[1]-c[0]-.26)/(b[0]-a[0]), ((c[3]-c[2])*per-.16)/high)
                if roomy < .45:
                    return
                k = min(1, roomy)
                half, up = (b[0]-a[0])*k/2+.13, (high*k/2+.08)/per
                s, q = float(np.clip(s, c[0]+half, c[1]-half)), float(np.clip(q, c[2]+up, c[3]-up))
                g = K.on_skin(word.moved(np.diag([k, k, 1, 1])), self.h, s, q, port, self.lift+.0035)
                n = np.subtract(self.h.point(s, q, 1), self.h.point(s, q))
                m.join(on_mesh(g, m, top, n, .003))
                return


def raised(g, n, depth=.012):
    """Give flat lettering sides that go back along n, down into what it stands on."""
    n = np.asarray(n, float)/np.linalg.norm(n)*depth
    seen, sides = {}, []
    spot = lambda k: tuple(np.round(g.v[k], 5))
    for f, *_ in g.f:
        for a, b in zip(f, f[1:]+f[:1]):
            seen[spot(a), spot(b)] = a, b
    mat = g.f[0][1]
    for (p, q), (a, b) in seen.items():
        if (q, p) not in seen:
            sides.append((np.array(g.v[b]), np.array(g.v[a])))
    for b, a in sides:
        g.add([tuple(b), tuple(a), tuple(a-n), tuple(b-n)], [(0, 1, 2, 3)], mat)
    return g


def on_mesh(g, m, faces, n, out, bend=True):
    """Drop a thin mesh onto some flat faces of another along n, so that it never sinks into them."""
    n = n/np.linalg.norm(n)
    tris = np.array([[m.v[f[0][i]] for i in (0, k, k+1)] for f in faces for k in range(1, len(f[0])-1)], float)
    up = np.cross(tris[:, 1]-tris[:, 0], tris[:, 2]-tris[:, 0])
    big = np.abs(up @ n) > .004
    tris, up = tris[big], up[big]
    up /= np.linalg.norm(up, axis=1)[:, None]
    if bend and (np.abs(up @ up.T) < .9998).any():              # a plate with a fold: letters need points to bend at
        for _ in range(2):
            v, f = list(g.v), []
            for ids, *rest in g.f:
                if len(ids) != 3 or max(np.linalg.norm(np.subtract(v[ids[i]], v[ids[i-1]])) for i in range(3)) < .035:
                    f.append((ids, *rest))
                    continue
                a = len(v)
                v += [tuple((np.array(v[ids[i]])+v[ids[(i+1) % 3]])/2) for i in range(3)]
                f += [(t, *rest[:-1], None) for t in ((ids[0], a, a+2), (a, ids[1], a+1), (a+2, a+1, ids[2]), (a, a+1, a+2))]
            g.v, g.f = v, f
    a, e, f = tris[:, 0], tris[:, 1]-tris[:, 0], tris[:, 2]-tris[:, 0]
    h = np.cross(n, f)
    det = (e*h).sum(1)

    def fall(p):
        """How far along n the faces are from each point, the highest if there are several."""
        r = p[:, None]-a
        u, q = (r*h).sum(2)/det, np.cross(r, e)
        w, t = q @ n/det, (q*f).sum(2)/det
        t = np.where((u > -.01) & (w > -.01) & (u+w < 1.01) & (np.abs(t) < .15), t, -9)
        return t.max(1)
    v = np.array(g.v, float)
    t = fall(v)
    v += np.where(t > -9, t, 0)[:, None]*n
    ids = np.array([q[0] for q in g.f if len(q[0]) == 3])
    if len(ids):                                                # between its corners it must stay above the faces too
        c = v[ids]
        t = fall(np.concatenate([c.mean(1), *[(c[:, k]+c[:, k-1])/2 for k in range(3)]]))
        out += max(0, float(t[t > -9].max(initial=0)))
    g.v = [tuple(p) for p in v+n*out]
    return g


def plates_on(hull, s0, s1, q0, q1, uv, lift=.03, gap=.012, every=.30):
    """Raised armour on a door or hatch, one plate to each flat of the hull."""
    pl = Plating.__new__(Plating)
    pl.h, pl.tooth = hull, .22
    qs = [q0]+[q for q in hull.corners() if q0+.004 < q < q1-.004]+[q1]
    pl.cells = [(s0, s1, a, b, 0, False, False) for a, b in zip(qs, qs[1:])]
    class Holder:
        def part(self, *a, **k):
            return Mesh()
    return pl.build(Holder(), uv, lambda c: "door", lift, gap, every=every)["door"]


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
        m.add(top+g, [(k, 4+k, 4+(k+1) % 4, (k+1) % 4) for k in range(4)], DGREY if mat == "paint" else mat)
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


def lay(m, p, n, up):
    """Stand a flat or +Z fitting on any face: at p, looking along n, its top towards `up`."""
    n, up = np.asarray(n, float)/np.linalg.norm(n), np.asarray(up, float)
    x = np.cross(up, n)
    x /= np.linalg.norm(x)
    f = np.eye(4)
    f[:3, 0], f[:3, 1], f[:3, 2], f[:3, 3] = x, np.cross(n, x), n, p
    return m.moved(f)


def pod(hull, x1, y0, y1, levels, mat, cut):
    """Faceted blister on the starboard side: its inner edge stops in the thickness of the hull. levels: (z, inset, tail, nose) going up."""
    def skin(y, z):
        return min(hull.half_width(y+hull.o, max(z, hull.point(y+hull.o, 0)[2]+.02))-.012, x1-cut-.01)
    rings = []
    for z, i, a, b in levels:
        X, Y0, Y1 = x1-i, y0+i+a, y1-i-b
        rings.append([(skin(Y0, z), Y0, z), (X-cut, Y0, z), (X, Y0+cut, z), (X, Y1-cut, z), (X-cut, Y1, z), (skin(Y1, z), Y1, z)])
    m, n = Mesh(), 6
    mats = mat if isinstance(mat, list) else [mat]*(len(rings)-1)
    for k, (a, b) in enumerate(zip(rings, rings[1:])):
        m.add(a+b, [(i, i+1, n+i+1, n+i) for i in range(1, 4)], mats[k])
        for (u, v), way in (((0, 1), 1), ((5, 4), -1)):        # ends, cut to the bulge of the hull
            for t0, t1 in zip((0, .2, .4, .6, .8), (.2, .4, .6, .8, 1)):
                lo, hi = (tuple(np.array(a[v])*(1-t)+np.array(b[v])*t) for t in (t0, t1))
                m.add([(skin(*lo[1:]), *lo[1:]), lo, hi, (skin(*hi[1:]), *hi[1:])], [(0, 1, 2, 3)[::way]], mats[k])
    def cap(r):
        return [(skin(y, r[0][2]), float(y), r[0][2]) for y in np.linspace(r[0][1], r[5][1], 7)][::-1]+r[1:5]
    lid = cap(rings[-1])
    m.join(P.sheet([(float(x), float(y)) for x, y, _ in lid], [], lid[0][2], mats[-1]))
    base = cap(rings[0])
    return m.add(base, [tuple(range(len(base)))[::-1]], mats[0])


def saddle(hull, x0, x1, y0, y1, z, mat, cut, nose, tail):
    """Faceted fairing on the starboard shoulder, its foot cut to the hull. z: height of its top."""
    qs = np.linspace(hull.cq(3)+.004, .5, 60)
    def ground(x, y):
        p = np.array([hull.point(y+hull.o, q) for q in qs])
        return float(np.interp(-x, -p[:, 0], p[:, 2]))-.012
    m = Mesh()
    ys = [y0, *np.linspace(y0+tail, y1-nose, 6), y1]
    rows = []
    for y in ys:
        t = min(1, (y-y0)/tail if y < y0+tail else (y1-y)/nose)
        mid = (x0+x1)/2
        w = (x1-x0)/2*(.35+.65*t)
        a, b = mid-w, min(mid+w, float(hull.point(y+hull.o, qs[0])[0]))
        ga, gb = ground(a, y), ground(b, y)
        top = max(ga, gb)+.03+(z-max(ga, gb)-.03)*t
        rows.append([(b, y, gb), (b-cut*t*.4, y, max(gb+.01, top-cut*t)), (b-cut*t*1.2, y, top), (a+cut*t*.8, y, top), (a, y, max(ga+.01, top-cut*t)), (a, y, ga)])
    for a, b in zip(rows, rows[1:]):
        m.add(a+b, [(i, 6+i, 7+i, i+1) for i in range(5)], mat)
    return m.add(rows[0], [tuple(range(6))], mat).add(rows[-1], [tuple(range(6))[::-1]], mat)


def open_face(m, z, holes, mat):
    """Cut openings, each (x0, x1, y0, y1) or a list of points, in the flat face that closes a mesh at height z, seen from below."""
    keep = []
    for f in m.f:
        p = np.array([m.v[k] for k in f[0]])
        if np.ptp(p[:, 2]) < 1e-6 and abs(p[0, 2]-z) < 1e-6:
            outline = [(float(x), float(y)) for x, y, _ in (p if np.cross(p[1]-p[0], p[2]-p[1])[2] > 0 else p[::-1])]
        else:
            keep.append(f)
    m.f = keep
    loops = [h if isinstance(h, list) else [(h[0], h[2]), (h[1], h[2]), (h[1], h[3]), (h[0], h[3])] for h in holes]
    return m.join(P.sheet(outline, loops, z, mat).flipped())


def shaft(x0, x1, y0, y1, z, tops, mat=DARK, ribs=True):
    """Lined well above an opening in the belly at z. tops: ceiling as (y, height) from aft to front. x0, x1 and z may be functions of y."""
    line = [(y0, tops[0][1])]+[t for t in tops if y0 < t[0] < y1]+[(y1, tops[-1][1])]
    bot, x0, x1 = (v if callable(v) else (lambda y, v=v: v) for v in (z, x0, x1))
    m = Mesh()
    for (a, za), (b, zb) in zip(line, line[1:]):
        if b-a < 1e-6:
            continue
        m.add([(x0(a), a, za), (x1(a), a, za), (x1(b), b, zb), (x0(b), b, zb)], [(3, 2, 1, 0)], mat)
        for x, s in ((x0, 1), (x1, -1)):
            m.add([(x(a), a, bot(a)), (x(b), b, bot(b)), (x(b), b, zb), (x(a), a, za)], [(0, 1, 2, 3)[::s]], mat)
    for y, s, h in ((y0, 1, line[0][1]), (y1, -1, line[-1][1])):
        m.add([(x0(y), y, bot(y)), (x1(y), y, bot(y)), (x1(y), y, h), (x0(y), y, h)], [(3, 2, 1, 0)[::s]], mat)
    if ribs and fine():
        for y in np.linspace(y0+.12, y1-.12, max(2, round((y1-y0)/.35))):
            h = float(np.interp(y, [q for q, _ in line], [q for _, q in line]))
            m.join(P.box(x1(y)-x0(y), .03, .035, DGREY, .004, ((x0(y)+x1(y))/2, y, h-.017)))
            for x, s in ((x0, 1), (x1, -1)):
                m.join(P.box(.03, .03, h-bot(y)-.04, DGREY, .004, (x(y)+s*.015, y, (h+bot(y))/2)))
        for i, c in enumerate((ORANGE, STEEL)):                 # pipes along one side
            d, h = .055+i*.028, min(h for _, h in line)-.05
            m.join(P.rod((x0(y0)+d, y0+.01, h), (x0(y1)+d, y1-.01, h), .009, c, 10))
    return m


def pit(points, z, top, mat=DARK):
    """Well of any outline (counter-clockwise from above) over an opening in the belly at z."""
    n, m = len(points), Mesh()
    v = [(x, y, h) for h in (z, top) for x, y in points]
    m.add(v, [(k, n+k, n+(k+1) % n, (k+1) % n) for k in range(n)], mat).join(P.sheet(points, [], top, mat).flipped())
    if fine():
        for k, (a, b) in enumerate(zip(points, points[1:]+points[:1])):
            a, b = np.array([*a, 0.]), np.array([*b, 0.])
            d = (b-a)/np.linalg.norm(b-a)
            i = np.array([-d[1], d[0], 0])*.02
            m.join(beam(a+i+(0, 0, top-.03), b+i+(0, 0, top-.03), .04, DGREY))
            for t in np.linspace(.15, .85, max(1, round(np.linalg.norm(b-a)/.5))) if np.linalg.norm(b-a) > .3 else ():
                q = a+(b-a)*t+i
                m.join(beam(q+(0, 0, z+.03), q+(0, 0, top-.03), .035, DGREY))
    return m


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
    out.join(hull.cap(s+depth, "darkmetal", out=-wall))            # not "throat", which glows with the engine
    if fine():
        for k in range(n):                                      # bolts round the rim, as drawn
            p, q = np.array(a[k]), np.array(a[(k+1) % n])
            i, j = np.array(b[k]), np.array(b[(k+1) % n])
            m = max(1, int(np.linalg.norm(q-p)/.28))
            for t in (np.arange(m)+.5)/m:
                c0 = ((p+(q-p)*t)+(i+(j-i)*t))/2
                out.join(P.cyl(.018, .012, STEEL, 6).turned("x", 90).at(c0[0], c0[1], c0[2]))
    for k, (x, z, r, y) in enumerate(bells):
        out.join(bell(r, r*1.75, 48).moved(chain(T(x, y, z), rot("x", -90))))
        ship.engine(f"engine_main_{k+1}", (x, y, z), (0, -1, 0), r)


def bell(r, length, n):
    """Rocket bell whose coolant pipes start and end in ring mains."""
    m = K.bell(r, length, n=n)
    if fine():
        for t in (.10, .96):
            m.join(torus(r*(.32+.68*(1-t)**.62)+.045, .026, "darkmetal", 40, 10).at(z=length*t))
    return m


def lift_engine(ship, name, x, y, z, r, doors=True, across=False):
    """Lift rocket with its mouth just inside the belly at z, behind two doors that open with `lift`.
    across: hinge the doors at the front and back edges, where the sides are close to something."""
    ship.outside.join(bell(r, r*1.2, 40 if r < 1.5 else 56).at(x, y, z))
    ship.outside.join(P.ring(P.rounded(r*2.5, r*2.5, .02, 1), P.rounded(r*2.19, r*2.19, .02, 1), -.05, .012, DGREY).at(x, y, z))
    ship.engine(name, (x, y, z-.05), (0, 0, -1), r, "lift", bay="lift" if doors else None)
    if doors:
        tag = name.split("engine_")[-1]
        for s in (1, -1):
            if across:
                d = ship.part(f"panel_{tag}_{'r' if s > 0 else 'l'}", (x, y+s*r*1.08, z-.055))
                d.join(bay_door(r*1.08-.001, r*2.2, lip=s > 0).turned("z", 90).moved(np.diag([1, -s, 1, 1])))
                ship.moves(d, "lift", turn=s*95, axis="x")
                continue
            d = ship.part(f"panel_{tag}_{'r' if s > 0 else 'l'}", (x+s*r*1.08, y, z-.055))
            d.join(bay_door(r*1.08-.001, r*2.2, lip=s > 0).moved(np.diag([-s, 1, 1, 1])))
            ship.moves(d, "lift", turn=s*-100, axis="y")


def bay_door(reach, length, thick=.03, lip=False):
    """Flat armoured door: hinge line on Y at the origin, reaching to +X, outside facing down.
    lip: a strip behind the edge that reaches under the door it meets, so the joint shows nothing."""
    m = P.box(reach-.008, length, thick*.6, DARK, .005, (reach/2, 0, -thick*.45))
    if lip:
        m.join(P.box(.045, length-.08, .004, BLACK, 0, (reach-.009, 0, -.002)))
    if detail() == 2:
        return m
    m.join(P.ring(P.rounded(reach-.02, length-.02, .006, 1), P.rounded(reach-.09, length-.09, .004, 1), -thick*.15, thick*.5, DGREY).at(reach/2, 0, 0))
    if fine():
        n = max(1, round(length/.35))
        for y in np.linspace(-length/2, length/2, n+1)[1:-1]:
            m.join(P.box(reach-.08, .03, thick*.6, DGREY, .003, (reach/2, y, thick*.12)))
        for y in np.linspace(-length/2+.10, length/2-.10, max(2, round(length/.5))):
            m.join(P.cyl(.013, .09, STEEL, 14).turned("x", 90).at(-.002, y+.045, thick*.1)).join(P.box(.09, .05, .008, STEEL, .002, (.05, y, thick*.55)))
        c = [(x, y, thick*.78) for x in (.028, reach-.028) for y in np.linspace(-length/2+.06, length/2-.06, max(3, round(length/.2)))]
        m.join(K.bolts([(x, -y, z) for x, y, z in c], .006, .005, washer=False).moved(rot("x", 180)))
    return m


def leg(ship, name, x, y, z, drop, r, folds, fold_deg=88, pad=None, strut=.07, door_z=None, group="gear", well=None, half=None):
    """Leg with wheels, or a pad for the big VTOL ships, drawn down. folds: +1 forward, -1 aft.
    door_z: height of the two doors over its well, or None for no doors of its own. half: half width of the well."""
    p = ship.part(name, (x, y, z))
    p.join(P.gear_pad(drop, pad, strut) if pad else P.gear_leg(drop, 2, r, r*.62, strut))
    ship.moves(p, group, turn=-fold_deg*folds, axis="x", rest=1, start=.3)
    ship.foot(name, (x, y, z-drop), group)
    if door_z is not None:
        y0, y1, w = well_box(y, drop, r, folds, pad, half)
        for s in (1, -1):
            d = ship.part(f"{name}_door_{'r' if s > 0 else 'l'}", (x+s*w, (y0+y1)/2, door_z))
            d.join(bay_door(w+.001, y1-y0-.012, .035, lip=s > 0).moved(np.diag([-s, 1, 1, 1])))
            ship.moves(d, group, turn=s*-95, axis="y", end=.3)


def well_box(y, drop, r, folds, pad=None, half=None):
    """y0, y1 and half width of the well a folding leg needs."""
    w, ln = half or max(pad or 0, r*1.3)+.06, drop+r*.35
    a, b = y-folds*r*.9, y+folds*ln
    return min(a, b), max(a, b), w


def jets(ship, name, p, n, rows=2, cols=2, scale=1.0):
    """Small thruster block at p, firing along n."""
    m = np.eye(4)
    m[:3] = P.between(p, np.add(p, n))[:3]
    if detail() < 2:
        ship.outside.join(K.thrusters(cols, rows, skin=DGREY).moved(chain(m, np.diag([scale, scale, scale, 1]))))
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
def clamp_z(hull, s, k):
    return float(hull.point(s, hull.cq(k))[2])


def _levels(hull, s, lo, hi):
    """Heights of the wall's bends between lo and hi."""
    return [lo]+[z for z in (clamp_z(hull, s, k) for k in range(1, len(hull.t)-1)) if lo+.01 < z < hi-.01]+[hi]


def _call(v, s):
    return float(v(s)) if callable(v) else float(v)


def lining(hull, s0, s1, lo, hi, inset, mat, holes=(), step=.8):
    """Walls that follow the hull exactly from lo to hi, which are heights or functions of s. holes as for Hull.skin."""
    m = Mesh()
    wide = lambda s, z: max(.05, hull.half_width(s, z, inset))
    for side in (1, -1):
        mine = [h for h in holes if (h[2]+h[3] > 1) == (side < 0)]
        ss = hull.lines(step, [e for h in mine for e in h[:2]], s0, s1)
        for a, b in zip(ss, ss[1:]):
            mid = (a+b)/2
            here = [h for h in mine if h[0] < mid < h[1]]
            fs = [lambda s, k=k: clamp_z(hull, s, k) for k in range(1, len(hull.t)-1)]
            fs += [lambda s, q=q: float(hull.point(s, q)[2]) for h in here for q in h[2:]]
            rows = []
            for f in [lambda s: _call(lo, s)]+fs+[lambda s: _call(hi, s)]:
                rows.append([min(max(f(s), _call(lo, s)), _call(hi, s)) for s in (a, b)])
            rows.sort(key=sum)
            for (za, zb), (zc, zd) in zip(rows, rows[1:]):
                if zc-za < 1e-4 and zd-zb < 1e-4:
                    continue
                zm = (za+zb+zc+zd)/4
                if any(hull.point(mid, min(h[2:], key=lambda q: hull.point(mid, q)[2]))[2] < zm < max(hull.point(mid, q)[2] for q in h[2:]) for h in here):
                    continue
                v = [(side*wide(a, za), a-hull.o, za), (side*wide(b, zb), b-hull.o, zb), (side*wide(b, zd), b-hull.o, zd), (side*wide(a, zc), a-hull.o, zc)]
                keep = [i for i in range(4) if np.linalg.norm(np.subtract(v[i], v[i-1])) > 1e-5]
                m.add(v, [tuple(keep)[::-side]], mat)
    return m


def rib(hull, s, z0, z1, inset=.14, depth=.1, width=.1, mat=RIB):
    """A frame that follows the walls from floor to ceiling on both sides, cut level at both ends."""
    m, y = Mesh(), s-hull.o
    zs = _levels(hull, s, z0, z1)
    for side in (1, -1):
        x = [hull.half_width(s, z, inset) for z in zs]
        o = [(side*(a+.02), z) for a, z in zip(x, zs)]
        i = [(side*max(.05, a-depth), z) for a, z in zip(x, zs)]
        w, t, n = width/2, .014, len(zs)
        def bar(outer, inner, hw):
            v = [(a, y+d, z) for d in (-hw, hw) for row in (outer, inner) for a, z in row]
            for k in range(n-1):
                for q in ((n+k, 3*n+k, 3*n+k+1, n+k+1), (k, n+k, n+k+1, k+1), (3*n+k, 2*n+k, 2*n+k+1, 3*n+k+1)):
                    m.add([v[j] for j in q], [(0, 1, 2, 3)[::side]], mat)
        bar(o, i, w)
        if fine():                                             # flange against the wall, bolted every 30 cm
            foot = [(a-side*.034, z) for a, z in o]
            bar(o, foot, w+.045)
            for (xa, za), (xb, zb) in zip(foot, foot[1:]):
                L = math.hypot(xb-xa, zb-za)
                nrm = np.array([-side*(zb-za), 0, side*(xb-xa)])/max(L, 1e-6)
                for u in np.linspace(.12, L-.10, max(1, round(L/.32/LEAN[0]))) if L > .25 else ():
                    p = np.array([xa+(xb-xa)*u/L, y, za+(zb-za)*u/L])
                    for e in (-1, 1):
                        m.join(aim(P.lathe([(.009, 0), (.008, .007)], STEEL, 6, cap1=True, smooth=False), p+(0, e*(w+.022), 0), nrm))
    return m


def wall_frame(hull, y, z, side, inset=.14):
    """Where a thing hangs on a sloped cabin wall: X along the ship, Y up the wall, +Z into the room."""
    s, e = y+hull.o, .03
    hw = lambda a, b: hull.half_width(a, b, inset)
    p = np.array([side*hw(s, z), y, z])
    u = np.array([side*(hw(s, z+e)-hw(s, z-e)), 0, 2*e])
    t = np.array([side*(hw(s+e, z)-hw(s-e, z)), 2*e, 0])
    u /= np.linalg.norm(u)
    n = np.cross(u, t)*(1 if side > 0 else -1)
    n /= np.linalg.norm(n)
    x = np.cross(u, n)
    m = np.eye(4)
    m[:3, 0], m[:3, 1], m[:3, 2], m[:3, 3] = x, np.cross(n, x), n, p
    return m


def wall_fit(hull, y, z, side, inset, w, h):
    """wall_frame for a flat plate w by h: laid across the wall's own twist, just clear of its highest corner."""
    f = wall_frame(hull, y, z, side, inset)
    dy, dz = abs(f[1, 0])*w/2, f[2, 1]*h/2
    a, b, c, d = (wall_frame(hull, y+i*dy, z+j*dz, side, inset)[:3, 3] for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1)))
    v = c+d-a-b
    n = np.cross(v, b+c-a-d)
    n *= np.sign(n @ f[:3, 2])/np.linalg.norm(n)
    v /= np.linalg.norm(v)
    p = (a+b+c+d)/4
    f[:3, 0], f[:3, 1], f[:3, 2] = np.cross(v, n), v, n
    f[:3, 3] = p+n*max((q-p) @ n for q in (a, b, c, d, wall_frame(hull, y, z, side, inset)[:3, 3]))
    return f


def square_lamp(ship, name, x, y, z, energy=1.0, reach=6.0):
    ship.inside.join(P.box(.42, .56, .05, BLACK, .01, (x, y, z-.025))).join(P.box(.32, .46, .012, "light", 0, (x, y, z-.056)))
    if fine():
        for e in (-1, 1):
            ship.inside.join(P.box(.012, .50, .016, BLACK, .002, (x+e*.06, y, z-.064)))
            for d in (-1, 1):
                ship.inside.join(P.cyl(.010, .008, STEEL, 6).at(x+e*.185, y+d*.255, z-.058))
    ship.lamp(name, (x, y, z-.2), "#F4F6FF", energy, reach)


def alert_lamp(ship, x, y, z, side):
    """Red lamp in a wire guard on a side wall. In a room made by `room` it finds the wall by itself."""
    m = P.box(.24, .11, .05, BLACK, .012, (0, 0, .025)).join(P.box(.18, .06, .035, "lightred", .012, (0, 0, .058)))
    if fine() and getattr(ship, "walls", None):
        for q in (-.05, 0, .05):
            m.join(P.tube([(q, -.045, .045), (q, -.045, .09), (q, .045, .09), (q, .045, .045)], .004, STEEL, 8, .02))
    hull = getattr(ship, "walls", None)
    if hull:
        f = wall_frame(hull, y, z, side)
    else:
        f = chain(T(x+side*.10, y, z), rot("z", 90 if side < 0 else -90), rot("x", 90))
        m.join(P.box(.10, .06, .05, STEEL, 0, (0, 0, -.02)))
    ship.inside.join(m.moved(f))


def wall_dress(ship, hull, bays, z0, z1, holes, inset, keep, seed):
    """Fill the walls between the ribs: bolted covers low down, junction boxes, vents and cable runs higher up."""
    rng, ins = np.random.default_rng(seed), ship.inside
    low_words = ("DRAIN", "CABLES", "HEATER", "FUEL LINE", "VALVES", "TEST")
    for i, (a, b) in enumerate(bays):
        for side in (1, -1):
            s, w = (a+b)/2, b-a-.26
            y = s-hull.o
            if w < .3 or any((h[2]+h[3] > 1) == (side < 0) and h[0] < b and h[1] > a for h in holes):
                continue
            zs = _levels(hull, s, z0, z1)
            for k, (za, zb) in enumerate(zip(zs, zs[1:])):
                L = math.hypot(hull.half_width(s, zb)-hull.half_width(s, za), zb-za)
                if L < .34:
                    continue
                busy = any(sd == side and ya < b-hull.o and yb > a-hull.o and zl < zb and zh > za for sd, ya, yb, zl, zh in keep)
                f = wall_frame(hull, y, (za+zb)/2, side, inset)
                if (za+zb)/2 < z0+.75:
                    size = min(w*.86, 1.1), min(L*.66, .62)
                    m = bolted(*size, RIB, .012)
                    m.join(words(low_words[int(rng.integers(6))], .028).at(0, min(L*.66, .62)*.28, .012))
                    ins.join(m.moved(wall_fit(hull, y, (za+zb)/2, side, inset, *size)))
                elif not busy and (i+k+(side > 0)) % 3 == 0:
                    size = min(w*.8, .62), min(L*.5, .30)
                    ins.join(louvre(*size, 6).moved(wall_fit(hull, y, (za+zb)/2, side, inset, *size)))
                elif not busy and (i+k+(side > 0)) % 3 == 1 and not (lean() and i % 2):   # junction box, its conduits running up the wall
                    c = (i*7 % 3-1)*w*.18
                    m = P.box(.24, .30, .07, DGREY, .008, (c, 0, .035)).join(P.box(.21, .27, .008, RIB, .003, (c, 0, .072)))
                    m.join(K.bolts([(c+p*.09, q*.12, .076) for p in (-1, 1) for q in (-1, 1)], .007, .005)).join(lamp("lightgreen").at(c+.05, .07, .076))
                    m.join(words(("PUMP", "LAMPS", "DOORS", "AIR")[(i+k) % 4], .022).at(c, -.05, .076))
                    ins.join(m.moved(f))
                    for j, col in enumerate((BLACK, ORANGE, STEEL)[:2 if lean() else 3]):
                        q = c+(j-1)*.065
                        p0 = (f @ [q, .15, .024, 1])[:3]
                        path = [p0]+[np.array(wall_frame(hull, float(p0[1]), z, side, inset)[:3, 3])+wall_frame(hull, float(p0[1]), z-.02 if z > z1-.05 else z, side, inset)[:3, 2]*.024 for z in zs[k+1:-1]+[z1+.022]]
                        ins.join(pipe(path, .010, col, .04, (True, False), 10))
                elif not busy:
                    size = min(w*.8, .9), min(L*.55, .5)
                    ins.join(bolted(*size, DGREY, .012).moved(wall_fit(hull, y, (za+zb)/2, side, inset, *size)))


class Ship(shipkit.Ship):
    """Rooms between slanted walls: a face belongs to the room whose stretch of hull it stands in, however far out it is."""
    def _wide(self, work, *a, **k):
        rooms, doors, hull = self.data["rooms"], self.data["doors"], getattr(self, "walls", None)
        if not hull:
            return work(*a, **k)
        def inside(a, b):
            return all(b["min"][i]-.3 < a["min"][i] and a["max"][i] < b["max"][i]+.4 for i in (0, 1, 2))
        inner = {r["name"] for r in rooms for q in rooms if q is not r and inside(r, q)}
        w = max(abs(hull.half_width(s, z)) for r in rooms for s in np.linspace(hull.o-r["max"][2], hull.o-r["min"][2], 9) for z in np.linspace(r["min"][1], r["max"][1], 9))
        wide = [r if r["name"] in inner else {**r, "min": [-w, *r["min"][1:]], "max": [w, *r["max"][1:]]} for r in rooms]
        self.data.update(rooms=wide, doors=[d for d in doors if not inner & set(d["joins"])])
        self.true = rooms, doors
        try:
            return work(*a, **k)
        finally:
            self.data.update(rooms=rooms, doors=doors)

    def _split(self, *a, **k):
        return self._wide(super()._split, *a, **k)

    def _small(self, *a, **k):
        return self._wide(super()._small, *a, **k)

    def _openings(self, *a, **k):
        rooms, doors = self.data["rooms"], self.data["doors"]
        self.data["rooms"], self.data["doors"] = getattr(self, "true", (rooms, doors))
        try:
            return super()._openings(*a, **k)
        finally:
            self.data["rooms"], self.data["doors"] = rooms, doors


def room(ship, hull, name, label, s0, s1, z0, z1, deck, holes=(), lamps=None, pipes=True, rails=ORANGE,
         ribs=1.5, walk=.7, red=True, energy=1.0, inset=.14, no_rib=(), keep=(), pipe_x=.62, wall_mat="panelgrey",
         floor_mat="deckdark", ceil_mat="panelgrey", floor_hole=None, ceil_hole=None, seed=1):
    """An Ostrell room: grey plate walls, frames, grey ceiling with pipes, grab rails, slatted walkway.
    keep: stretches of wall that something else hangs on, as (side, y0, y1, z0, z1). pipe_x: where the ceiling pipes start."""
    ins, o = ship.inside, hull.o
    ship.walls = hull
    low = [(h, sill(hull, h)) for h in holes if hull.point(h[0], h[2])[2] < z0+.5]
    cuts = [s0]+sorted(e for h, _ in low for e in h[:2])+[s1]
    for a, b in zip(cuts, cuts[1:]):                           # the floor stops at the sill of a side door
        xs = next(((-9, x) for h, x in low if h[0] < (a+b)/2 < h[1]), None)
        ins.join(rooms.floor(hull, a, b, z0, inset-.03, floor_mat, True, floor_hole, xs=xs))
    ins.join(rooms.floor(hull, s0, s1, z1, inset-.03, ceil_mat, False, ceil_hole))
    ins.join(lining(hull, s0, s1, z0, z1, inset, wall_mat, holes))
    wide = lambda s, z, i=inset: rooms._hw(hull, s, z, i)
    w = min(wide(s, z0+.3) for s in (s0, (s0+s1)/2, s1))
    ship.room(name, label, (-w, s0-o, z0), (w, s1-o, z1), deck)
    W = 2*max(wide(s, z, 0) for s in (s0, s1) for z in (z0, z0+1))
    rooms.sheet(ship, (-W/2, s0-o), (W/2, s1-o), z0-.06, .12, "floor", rooms._rect(hull, floor_hole))
    for side in (1, -1):
        gaps = sorted(h[:2] for h, _ in low if (h[2]+h[3] > 1) == (side < 0))
        edges = [s0]+[e for c in gaps for e in c]+[s1]
        for a, b in zip(edges[::2], edges[1::2]):
            n = max(1, round((b-a)/2.5))
            for i in range(n):
                p, q = a+(b-a)*i/n, a+(b-a)*(i+1)/n
                for lo, hi in ((z0, z0+.9), (z0+.9, z1)):
                    x = min(wide(s, z) for s in (p, q) for z in (lo+.02, min(hi, z0+1.75)))
                    ship.solid((side*(x+.15), (p+q)/2-o, (lo+hi)/2), (.3, q-p, hi-lo))
    n = max(1, round((s1-s0)/ribs))
    at = []
    for i in range(n+1):
        s = min(max(s0+(s1-s0)*i/n, s0+.1), s1-.1)
        if not any(a-.12 < s < b+.12 for a, b in [h[:2] for h in holes]+list(no_rib)):
            ins.join(rib(hull, s, z0, z1, inset))
            at.append(s)
    for h in holes:                                            # and one to either side of a door
        for s in (h[0]-.10, h[1]+.10):
            if s0+.12 < s < s1-.12 and min((abs(s-q) for q in at), default=9) > .3:
                ins.join(rib(hull, s, z0, z1, inset))
                at.append(s)
    if fine():                                                 # frames across the ceiling, over the pipes
        for s in at:
            if not ceil_hole or not ceil_hole[0]-.1 < s < ceil_hole[1]+.1:
                ins.join(P.box(2*wide(s, z1-.02), .10, .016, RIB, .004, (0, s-o, z1-.008)))
    alarms = []
    for e in (-1, 1) if red else ():
        s = s1-.32
        for h in holes:
            if (h[2]+h[3] > 1) == (e < 0) and h[0]-.35 < s < h[1]+.35:
                s = h[0]-.38
        alarms.append((e, s))
    if fine():
        at = sorted(at)
        wall_dress(ship, hull, list(zip(at, at[1:])), z0, z1, holes, inset, [*keep, *((e, s-o-.16, s-o+.16, z1-.58, z1-.42) for e, s in alarms)], seed)
    if walk:
        for a, b in ([(s0, s1)] if not floor_hole else [(s0, floor_hole[0]), (floor_hole[1], s1)]):
            a, b = a+(.06 if a == s0 else 0), b-(.06 if b == s1 else 0)   # clear of the doors' own track
            if b-a > .1:
                ins.join(P.box(walk, b-a, .02, "grate", 0, (0, (a+b)/2-o, z0+.01)))
                for e in (-1, 1):
                    ins.join(P.box(.03, b-a, .026, TAG, 0, (e*(walk/2+.03), (a+b)/2-o, z0+.013)))
    y0, y1 = s0-o+.05, s1-o-.05                                # faces of the bulkheads
    top = min(wide(s, z1-.05) for s in (s0+.05, (s0+s1)/2, s1-.05))
    if pipes and fine():
        for e in (-1, 1):
            for j, (r, m) in enumerate(((.045, "bare"), (.025, COPPER), (.022, rails or ORANGE), (.018, STEEL))[:3 if lean() else 4]):
                x = e*(pipe_x+j*.10)
                if abs(x) < top-.06:
                    ins.join(pipe([(x, y0, z1-.07), (x, y1, z1-.07)], r, m))
                    for y in np.linspace(y0+.35, y1-.35, max(2, round((s1-s0)/1.3/LEAN[0]))):
                        ins.join(clamp_on(r, .07).at(x, y, z1-.07))
    if rails:
        for e in (-1, 1):
            gaps = sorted(h[:2] for h in holes if (h[2]+h[3] > 1) == (e < 0))
            edges = [s0+.14]+[v for c in gaps for v in (c[0]-.16, c[1]+.16)]+[s1-.14]
            for a, b in zip(edges[::2], edges[1::2]):
                if b-a > .5:
                    grab_rail(ship, hull, a-o, b-o, z1-.27, e, rails, inset)
    lamps = max(1, round((s1-s0)/2.6)) if lamps is None else lamps
    for i in range(lamps):
        square_lamp(ship, f"light_{name}_{i+1}", 0, s0+(s1-s0)*(i+.5)/lamps-o, z1, energy)
    for e, s in alarms:
        alert_lamp(ship, e*(wide(s, z1-.50)-.1), s-o, z1-.50, e)


def grab_rail(ship, hull, y0, y1, z, side, mat, inset=.14):
    """Rail along a sloped wall just under the ceiling, both ends turned into the wall, on bolted brackets."""
    ins = ship.inside
    wall = lambda y: hull.half_width(y+hull.o, z, inset)
    ins.join(pipe([(side*wall(y0), y0, z), (side*(wall(y0)-.15), y0, z), (side*(wall(y1)-.15), y1, z), (side*wall(y1), y1, z)], .018, mat, .07))
    for y in np.linspace(y0, y1, max(2, round((y1-y0)/1.3)+1))[1:-1]:
        x = np.interp(y, (y0, y1), (wall(y0)-.15, wall(y1)-.15))
        ins.join(P.rod((side*x, y, z), (side*wall(y), y, z), .011, STEEL, 10))
        ins.join(aim(flange(.013) if not lean() else collar(.012, STEEL, .02), (side*wall(y), y, z), (-side, 0, 0)))


def bulkhead(ship, hull, s, z0, z1, doors=(), inset=.14, thick=.1, signs=("", ""), plain=(), most=None):
    """Partition in Ostrell colours, with a hazard sill, orange-lined doors and bolted stiffening plates.
    signs: what to write beside the door on the aft and the forward face. plain: faces (-1 aft, 1 forward) to leave bare.
    most: widest plate on (face, side), where something stands against the wall."""
    for d in doors:
        d.setdefault("frame", ORANGE if d.get("airtight") else RIB)
        d.setdefault("stripe", YELLOW)
    rooms.partition(ship, hull, s, z0, z1, doors, inset, thick, ("panelgrey", "panelgrey"))
    if not fine():
        return
    y, ins = s-hull.o, ship.inside
    for d in doors:
        for e in (-1, 1):
            ins.join(P.box(d["w"], .08, .012, YELLOW, 0, (d["x"], y+e*.12, z0+.008)))
    clear = max([abs(d["x"])+d["w"]/2+.13 for d in doors] or [.04])
    for face in (-1, 1):
        if face in plain:
            continue
        put_on = lambda m, x, z: ins.join(front(m).turned("z", 0 if face < 0 else 180).at(x, y+face*thick/2, z))
        for z, h in ((z0+.55, .62), (z0+1.35, .62)):
            if z+h/2 > z1-.1:
                continue
            for e in (-1, 1):
                w = min(hull.half_width(s, z+d, inset) for d in (-h/2, h/2))-.12-clear
                w = min(w, 1.5, (most or {}).get((face, e), 9))
                if w > .22:
                    put_on(bolted(w, h, RIB if z > z0+1 else DGREY, .010, .24), e*(clear+w/2), z)
        text = signs[0] if face < 0 else signs[1]
        if text and doors:
            put_on(words(text, .045, YELLOW).at(0, 0, .010), -face*(clear+.24), z0+1.56)


def fire_bottle(ship, x, y, z, turn=0, back=0.0):
    """Fire bottle in its bracket; the wall is behind it. turn 0: the wall is at +Y. z: height of its foot."""
    ship.inside.join(bottle_bracket(back).moved(chain(T(x, y, z), rot("z", turn))))


def sill(hull, hole):
    """x of the floor's edge at a side door: the stair behind the shut door needs the rest."""
    return float(hull.point((hole[0]+hole[1])/2, hole[2])[0])-.17


# ------------------------------------------------------------------ furniture. Fronts face -Y unless said
def put(ship, mesh, x, y, z, size=None, turn=0, kind="furniture"):
    """Stand a thing on the floor at (x, y, z), turned about Z, with a box people bump into."""
    ship.inside.join(mesh.moved(chain(T(x, y, z), rot("z", turn))))
    if size:
        ship.solid((x, y, z+size[2]/2), size, rot("z", turn), kind=kind)


def screen(ship, name, at, n, w, h, up=(0, 0, 1)):
    """A glowing screen at `at` facing n, its own part so the interface can draw on it."""
    n, up = np.asarray(n, float)/np.linalg.norm(n), np.asarray(up, float)
    r = np.cross(-n, up)
    r /= np.linalg.norm(r)
    u = np.cross(n, r)
    m = np.eye(4)
    m[:3, 0], m[:3, 1], m[:3, 2], m[:3, 3] = r, u, n, at
    b = P.box(w+.05, h+.05, .05, BLACK, .012, (0, 0, -.028))
    if fine() and getattr(ship, "walls", None):                # a ship that makes its own rooms makes its own housings
        b.join(P.ring(P.rounded(w+.05, h+.05, .014, 2), P.rounded(w+.004, h+.004, .006, 2), -.012, .008, DGREY))
        b.join(P.box(w*.7, h*.6, .02, DGREY, .005, (0, 0, -.060)))
        b.join(P.box(.05, .008, .003, "lightgreen", 0, (w/2-.03, -h/2-.012, .009)))
    ship.inside.join(b.moved(m))
    p = ship.part(name, at, where="inside")
    p.add([tuple(r*x*w/2+u*y*h/2+n*.002) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))], [(0, 1, 2, 3)], "screen")
    ship.screen(name, p, (w, h))


def wall_screen(ship, hull, name, y, z, side, w, h, tilt=0.0, inset=.14):
    """Screen on a bracket that stands off a sloped cabin wall."""
    f = wall_frame(hull, y, z, side, inset)
    n = f[:3, 2]
    face = np.array([-side, 0, .05+tilt])
    p = f[:3, 3]+n*.03+face*(.07+h*.32*abs(np.dot(f[:3, 1], (-side, 0, 0))))
    ship.inside.join(bolted(.20, .16, DGREY, .012, .13).moved(f))
    b = p-face/np.linalg.norm(face)*.065
    for e in (-.05, .05):
        a = (f @ [e, 0, .01, 1])[:3]
        ship.inside.join(P.rod(a, b+f[:3, 0]*e, .012, STEEL, 12))
    if fine():
        up = (f @ [.14, .16, .012, 1])[:3]
        ship.inside.join(pipe([up, up+n*.03, b+(0, .03, .05), b+(0, .03, 0)], .007, BLACK, .05, (True, False), 8))
    screen(ship, name, tuple(p), tuple(face), w, h)
    return p


def seat():
    m = P.seat(DGREY, SEAT, SEAT)
    if fine():                                                 # harness of padded webbing
        v, straps = np.asarray(m.v, float), Mesh()
        straps.v, straps.f = m.v, [f for f in m.f if f[1] == "canvas"]
        piece = straps.pieces()
        for run in np.unique(piece):
            ids = sorted({k for f, r in zip(straps.f, piece) if r == run for k in f[0]})
            q = v[ids]-v[ids].mean(0)
            n = np.linalg.svd(q, full_matrices=False)[2][2]
            v[ids] += np.outer(q @ n, n)*.8
        m.v = [tuple(p) for p in v]
    return m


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
        n = -f-r*o*.5+np.array([0, 0, .12])
        screen(ship, f"screen_{role}_{i+1}", tuple(s), tuple(n), min(.46, w/screens-.05), .32)
        b = s-n/np.linalg.norm(n)*.07                          # each on its own post at the back of the desk
        foot = np.array([*b[:2], z+.775])+f*.05
        ship.inside.join(P.tube([foot, [*foot[:2], b[2]-.03], b+(0, 0, .03)], .016, STEEL, 12, .04)).join(P.box(.10, .10, .010, STEEL, .002, tuple(foot+(0, 0, .010))))
    ship.seat(f"seat_{role}", tuple(c+[0, 0, .52]), tuple(c+[0, 0, 1.25]), role, tuple(f))


def fuses(ship, name, x, y, z, side):
    """Cabinet of eight glass fuses on a side wall. side: +1 on the starboard wall. In a room made by `room` it lies against the wall."""
    w, h = .66, .58
    m = P.box(w, h, .07, DGREY, .010, (0, 0, .035)).join(P.box(w-.06, h-.06, .004, BLACK, 0, (0, 0, .072)))
    m.join(P.ring(P.rounded(w, h, .012, 2), P.rounded(w-.05, h-.05, .008, 2), .066, .135, RIB))
    for i in range(4):
        for j in range(2):
            cx, cy = -.225+i*.15, -.125+j*.24
            f = P.lathe([(.017, 0), (.017, .11)], "lightamber", 18)
            for a in (-.018, .100):
                f.join(P.cyl(.024, .028, BRONZE, 20, bevel=.004 if not lean() else 0).at(z=a))
            m.join(f.turned("x", -90).at(cx, cy-.055, .100))
            if fine():
                for a in (-.055, .055):                         # spring clips, a name for each
                    m.join(P.box(.018, .012, .034, COPPER, .002, (cx, cy+a, .088)))
                m.join(words(("GUNS", "SHIELD", "DRIVE", "PUMPS", "AIR", "COOLER", "LAMPS", "SCAN")[i+4*(1-j)], .013, screws=False).at(cx, cy-.092, .074))
    if fine():
        m.join(words("FUSES", .03, YELLOW).at(0, h/2+.045, .010)).join(P.box(.26, .09, .012, DGREY, .003, (0, h/2+.045, .004)))
        for e in (-1, 1):
            m.join(P.cyl(.012, .10, STEEL, 12).turned("x", 90).at(-w/2-.004, e*h*.3+.05, .10))
            m.join(pipe([(e*.10, -h/2+.01, .035), (e*.10, -h/2-.12, .035), (e*.10, -h/2-.12, -.002)], .014, BLACK if e > 0 else ORANGE, .04, (False, True)))
    hull = getattr(ship, "walls", None)
    f = wall_frame(hull, y, z, side) if hull else chain(T(x+side*.05, y, z), rot("z", -90*side), rot("x", 90))
    ship.inside.join(m.moved(f))
    at = (f @ [0, 0, .11, 1])[:3]
    ship.term(name, tuple(at), "fuses", (-side, 0, 0))


def bay(ship, kind, x, y, z, size, turn=0, solid=True, reach=1.3, hang=0.0):
    """Fit a ship part where a person can reach it. turn: which way its front looks, 0 is aft.
    hang: for tanks slung from the ceiling, how far up that is."""
    m = unit(kind, *size, hang)
    ship.inside.join(m.moved(chain(T(x, y, z), rot("z", turn))))
    if solid:
        ship.solid((x, y, z+size[2]/2), size, rot("z", turn), kind="furniture")
    f = (rot("z", turn) @ np.array([0, -1, 0, 0]))[:3]
    at = np.array([x, y, z+size[2]*.6])+f*size[1]/2
    ship.term(f"term_{kind}", tuple(at), kind, tuple(f), reach)


def feed_lines(ship, x0, x1, y0, y1, z0, ceil, r=.03):
    """Pair of pipes from the aft end of slung tanks up to the ceiling and back into the bulkhead at y1."""
    z = ceil-r-.07
    for e in (-1, 1):
        ship.inside.join(pipe([(e*x0, y0, z0), (e*x0, y0-.22, z0), (e*x1, y0-.55, z), (e*x1, y1, z)], r, "bare" if e > 0 else ORANGE, .10, n=16))
        if fine():
            for y in np.linspace(y0-.8, y1+.3, max(2, round((y0-y1-1.1)/1.1)+1)):
                ship.inside.join(clamp_on(r, ceil-z).at(e*x1, y, z))


# ------------------------------------------------------------------ way in
def side_ramp(ship, hull, hole, floor, inside_room, uv, width, treads=None, open_deg=None, name="door_entry", button=None, start=.16):
    """A side panel that hinges out below the sill and carries a flight of level steps on its back. The panel is bent like the
    hull, so with the door shut the whole flight lies in the hollow of the bend. Starboard side.
    Call it after the rooms: their floors stop at `sill`, and their floor boxes are trimmed here.
    button: y of the door button, or None for beside the forward edge. start: how far beyond the hinge the first step down begins."""
    s0, s1, q0, q1 = hole
    mid, y, ground = (s0+s1)/2, (s0+s1)/2-hull.o, ship.data["ground"]
    a, b = np.array(hull.point(mid, q0)), np.array(hull.point(mid, q1))
    p = ship.part(name, tuple(a))
    p.join(hull.patch(*hole, "darkmetal", None, thick=.06, inner=RIB).at(*-a))
    g = .012/hull.perimeter(mid)
    p.join(plates_on(hull, s0+.012, s1-.012, q0+5*g, q1-g, uv, .03).at(*-a))
    if fine():                                                 # piano hinge along the sill
        w, k = (s1-s0-.06)/9, (s0+s1)/2-hull.o
        for i in range(9):
            (p if i % 2 else ship.outside).join(P.cyl(.016, w-.004, STEEL, 14).turned("x", -90).at(*((0, 0, 0) if i % 2 else (a[0], y, a[2]))).at(0, (i-4.5)*w+.002, 0))
    ln = float(np.hypot(*(b-a)[[0, 2]]))
    down = math.asin(min(.95, (a[2]-ground)/ln))
    lean = math.atan2(b[0]-a[0], b[2]-a[2])                     # how far the shut panel already leans out
    turn = math.degrees(math.pi/2+down-lean) if open_deg is None else open_deg
    ship.moves(p, name, turn=turn, axis="y", end=.85)
    back = rot("y", -turn)                                      # from the open pose to the shut one, about the hinge
    # the line through the treads' front edges, from the edge of the floor to the ground
    xs, foot = sill(hull, hole), float(a[0]+math.sqrt(ln*ln-(a[2]-ground)**2))
    ramp = math.atan2(floor-ground, foot-xs)
    # the sill box is the first step down; the flight starts beyond the hinge, where it clears the panel's bend
    zp, x0 = float(a[2])-.015, float(a[0])+start
    rise, run = zp-ground, foot-x0
    ang = math.atan2(rise, run)
    if math.degrees(max(ang, ramp)) > 44.5:
        raise ValueError(f"{name}: steps at {math.degrees(max(ang, ramp)):.0f} degrees")
    n = treads or math.ceil(rise/.225)
    dr, dg = rise/n, run/n
    d, nrm = np.array([math.cos(ang), 0, -math.sin(ang)]), np.array([math.sin(ang), 0, math.cos(ang)])
    top = np.array([x0, y, zp])
    steps, W = Mesh(), width*.80
    steps.join(P.box(start-.03, W, .018, "grate", .003, (float(a[0])+.02+start/2, y, zp-.009)))
    for i in range(1, n):
        c = (x0+(i-.5)*dg+.005, y, zp-i*dr-.016)
        steps.join(P.box(dg+.03, W, .032, "grate", .004, c)).join(P.box(.035, W, .038, YELLOW, .004, (x0+i*dg+.005, y, c[2]-.001)))
    if detail() < 2:
        t0, t1 = .07, (rise-.17)/-d[2]
        turned = rot("y", turn)
        for e in (-1, 1):
            off = np.array([0, e*(W/2+.018), 0])-nrm*.085
            steps.join(beam(top+d*t0+off, top+d*t1+off, .13, YELLOW, .03))
            if fine():
                for i in range(1, n):                          # tread ends bolted through the side
                    steps.join(aim(P.cyl(.011, .010, STEEL, 6), top+((i-.5)*dg, e*(W/2+.032), -i*dr-.016), (0, e, 0)))
            for q in np.linspace(q0, q1, 7)[1:-1]:             # struts down to the panel
                w = (turned @ np.r_[np.array(hull.point(mid, q, -.05))-a, 1])[:3]+a
                w[1] = y+off[1]
                t = float(np.dot(w-top, d))
                u = top+d*t+off-nrm*.05
                if t0 < t < t1 and np.linalg.norm(u-w) > .06:
                    steps.join(beam(w, u, .035, STEEL)).join(P.box(.10, .06, .012, STEEL, .002).moved(P.between(w, u)))
    p.join(steps.at(*-a).moved(back))
    # hand rails: they lie across the treads until the stair is down, then stand up
    if detail() < 2:
        for e, tag in ((1, "a"), (-1, "b")):
            q = top+d*.38+np.array([0, e*(W/2+.018), 0])+nrm*(.030 if e > 0 else .068)
            L = (rise-.10)/-d[2]-.38
            post = lambda t: [q+d*t, q+d*t+np.array([0, 0, .84])]
            r = P.tube([*post(.06), *post(L-.12)[::-1]], .017, YELLOW, 12, .09)
            r.join(P.rod(post(L*.5)[0], post(L*.5)[1], .014, YELLOW, 10)).join(P.rod(post(.06)[0]+(0, 0, .42), post(L-.12)[0]+(0, 0, .42), .012, YELLOW, 10))
            r.join(P.rod(q, q+d*(L-.06), .016, STEEL, 12))
            part = ship.part(f"{name}_rail_{tag}", tuple(a+(back @ np.r_[q-a, 1])[:3]), name)
            part.join(r.at(*-q).moved(rot(d, 90*e)).moved(back))
            ship.moves(part, name, turn=-90*e, axis=(back @ np.r_[d, 0])[:3], start=.91 if e > 0 else .82, end=1 if e > 0 else .91)
    # what people walk on and into
    fall, L = np.array([foot-xs, 0, ground-floor]), math.hypot(foot-xs, ground-floor)
    ship.solid(tuple(np.array([xs, y, floor])+fall/2-nrm*(.03+dr*.25)), (L, width, .06), rot("y", math.degrees(ramp)), "ramp", name, "open")
    L = math.hypot(rise, run)
    for e in (-1, 1):
        ship.solid(tuple(top+d*(.22+L)/2+np.array([0, e*(W/2+.05), .45])), (L-.35, .03, .75), rot("y", math.degrees(ang)), "wall", name, "open")
    ship.solid((xs+.05, y, floor+1.0), (.14, s1-s0, 2.0), door=name)
    ship.door(name, (xs, y, floor), (width, float(b[2]-floor)), (inside_room, "outside"), airtight=True, seconds=3)
    ship.entry("entry", (foot+.5, y, ground), name)
    out = ship.outside
    out.join(hull.jamb(*hole, .16, DGREY))
    # sill: a yellow edge, and the box under it that the foot of the stair stands in
    y0, y1, zb = s0-hull.o, s1-hull.o, float(a[2])-.03
    out.join(P.box(.05, y1-y0, .03, YELLOW, .004, (xs-.024, y, floor-.0135)))
    out.add([(xs, y0, floor-.02), (xs, y1, floor-.02), (xs, y1, zb), (xs, y0, zb)], [(3, 2, 1, 0)], DGREY)
    out.add([(xs, y0, zb), (a[0]-.02, y0, zb), (a[0]-.02, y1, zb), (xs, y1, zb)], [(0, 1, 2, 3)], DGREY)
    out.join(P.box(a[0]-.02-xs, y1-y0-.02, .014, "grate", .002, ((xs+a[0]-.02)/2, y, zp-.007)))
    for yy, s in ((y0, 1), (y1, -1)):
        x2 = float(a[0])+max(0, (floor-a[2]))*.9
        out.add([(xs-.02, yy, zb), (a[0], yy, zb), (x2, yy, floor+.02), (xs-.02, yy, floor+.02)], [(3, 2, 1, 0)[::s]], DGREY)
    zd = ground+1.42
    yb = y1+.34 if button is None else button
    door_button(ship, name, (hull.half_width(yb+hull.o, zd)+.17, yb, zd), (1, 0, 0), bracket=.30)
    for f in ship.data["solids"]:
        if f["kind"] == "floor" and abs(-f["pos"][2]-y) < f["half"][2]+width/2 and f["pos"][0]+f["half"][0] > xs:
            lo = f["pos"][0]-f["half"][0]
            f["pos"][0], f["half"][0] = round((lo+xs)/2, 4), round((xs-lo)/2, 4)
    return foot


def stencil(reg, text, s, q, px, port, color="#D9DAD6"):
    """Small stencilled marking; the cut bars make it read as sprayed through a plate."""
    reg.text(text, s, q, px, color, font="Barlow-SemiBold.ttf", turn=port, tracking=px*.06, alpha=.85)
