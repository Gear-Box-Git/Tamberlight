"""What makes a ship a Calloway & Finch: one unbroken ivory curve, a glazed nose, sail wings with
copper heat panels, walnut and leather inside. Shared by the Linnet, Evensong and Nocturne.

Axes as in the ship kit: +X starboard, +Y nose, +Z up, metres. s runs from the tail, y = s - origin.
"""
import math
import numpy as np
from shipkit import Mesh, T, chain, detail, fine, fittings as F, parts, prims as P, rooms, rot
from shipkit.loft import pchip
from shipkit.mats import BLACK, DARK, STEEL, pal
from linnet import furnish
from linnet.furnish import *  # noqa: F401,F403  (ships reach the furniture through this module)

SERIF = "VollkornSC-Bold.ttf"
BELLY_FAR = pal(BELLY_C, .75)
GILT, INK, EDGE = pal(GOLD_C, .28, .85), pal("#4A2A1C", .45), pal("#3A2E28", .5)


# ---------------------------------------------------------------- skin
def skin_at(hull, s, q, out=0.0):
    """Point on the skin; on the ridge and the keel `out` runs straight up and down, so both halves meet."""
    if out and min(q, 1-q, abs(q-.5)) < 1e-6:
        x, y, z = hull.point(s, q)
        return (0.0, y, z+(out if abs(q-.5) < 1e-6 else -out))
    return hull.point(s, q, out)


_wall = {}


def wall_q(hull, s, z, inset, port=False):
    """q where a wall lying `inset` inside the skin is at height z, or the ridge where it never gets that high."""
    key = (id(hull), round(s, 4), round(z, 4), round(inset, 4))
    if key not in _wall:
        a, b = 0.0, .5
        for _ in range(22):
            m = (a+b)/2
            a, b = (m, b) if skin_at(hull, s, m, -inset)[2] < z else (a, m)
        _wall[key] = (a+b)/2 if b < .4999 else .5
    q = _wall[key]
    return 1-q if port else q


def wall_x(hull, s, z, inset):
    """Half width of a room at height z, measured to the face of its wall."""
    return max(.03, abs(skin_at(hull, s, wall_q(hull, s, z, inset), -inset)[0]))


def strip(hull, ss, lo, hi, n, mat, uv=None, out=0.0, port=False, inside=False):
    """Skin between two edges that may wander: lo(s) and hi(s) give q on the starboard side."""
    m = Mesh()
    rows = []
    for s in ss:
        a, b = lo(s), hi(s)
        rows.append([a+(b-a)*k/n for k in range(n+1)])
    q = (lambda v: 1-v) if port else (lambda v: v)
    m.v = [skin_at(hull, s, q(v), out(s) if callable(out) else out) for s, r in zip(ss, rows) for v in r]
    for i in range(len(ss)-1):
        for j in range(n):
            c = [(i, j), (i+1, j), (i+1, j+1), (i, j+1)]
            if port != inside:
                c.reverse()
            ids = [a*(n+1)+b for a, b in c]
            keep = [k for k in range(4) if np.linalg.norm(np.subtract(m.v[ids[k]], m.v[ids[k-1]])) > 1e-6]
            if len(keep) > 2:
                m.f.append((tuple(ids[k] for k in keep), mat, True,
                            [uv(ss[c[k][0]], q(rows[c[k][0]][c[k][1]])) for k in keep] if uv else None))
    return m


def weld(mesh):
    """Share corners between neighbouring sheets of one material, so light runs over the joins unbroken."""
    seen, new, v = {}, [], []
    mats = {}
    for idx, mat, *_ in mesh.f:
        for i in idx:
            mats.setdefault(i, mat)
    for i, p in enumerate(mesh.v):
        key = (round(p[0], 3), round(p[1], 3), round(p[2], 3), mats.get(i))
        if key not in seen:
            seen[key] = len(v)
            v.append(p)
        new.append(seen[key])
    faces = []
    for idx, mat, sm, uv in mesh.f:
        ids = [new[i] for i in idx]
        if len(set(ids)) == len(ids):
            faces.append((tuple(ids), mat, sm, uv))
        else:                                                     # a sliver folded by the rounding: keep what is left of it
            keep = [k for k in range(len(ids)) if ids[k] != ids[k-1]]
            if len({ids[k] for k in keep}) == len(keep) > 2:
                faces.append((tuple(ids[k] for k in keep), mat, sm, uv and [uv[k] for k in keep]))
    mesh.v, mesh.f = v, faces


def _half_outline(w, h, r, k, sides):
    """Right half of a rounded rectangle from bottom to top, with the matching point on the box around it."""
    def make(m):
        x, y, rr = w/2-m, h/2-m, max(.001, min(r, w/2-m, h/2-m))
        inner, outer = [], []
        for cy, a0 in ((-y+rr, -90), (y-rr, 0)):
            for i in range(k+1):
                t = math.radians(a0+90*i/k)
                c, s = math.cos(t), math.sin(t)
                inner.append((x-rr+rr*c, cy+rr*s))
                g = (rr+m)/max(abs(c), abs(s))
                outer.append((x-rr+g*c, cy+g*s))
            if a0 < 0:
                for i in range(1, sides):
                    v = (-y+rr)+(2*y-2*rr)*i/sides
                    inner.append((x, v))
                    outer.append((w/2, v))
        return inner, outer
    return make


def window(ship, hull, hole, uv, r=.3, margin=.07, inset=.12, inner=CREAM, glass="glasscopper", frame="paint", bead=True, lap=False):
    """A rounded window in a rectangular hole of the skin. Everything follows the hull's curve. lap: the bead's ends run into each other."""
    s0, s1, q0, q1 = hole
    sc, qc, per = (s0+s1)/2, (q0+q1)/2, hull.perimeter((s0+s1)/2)
    w, h = s1-s0, (q1-q0)*per
    k = ((8 if w > .6 else 6) if furnish.SOFT > 1 else 6, 2, 2)[detail()]                # even, or the corners of the hole stay open
    shape = _half_outline(w, h, r, k, (max(2, round(h/(.3 if furnish.SOFT > 1 else .8))), 2, 2)[detail()])
    ri, ro = shape(margin)
    n = len(ri)
    ring = lambda half: half+[(-a, b) for a, b in half[::-1]]
    I, O = ring(ri), ring(ro)
    N = len(I)
    pt = lambda p, out: hull.point(sc+p[0], qc+p[1]/per, out)
    def band(a, oa, b, ob, mat, uvs=False):
        m = Mesh()
        v = [pt(p, oa) for p in a]+[pt(p, ob) for p in b]
        f = [(i, (i+1) % N, N+(i+1) % N, N+i) for i in range(N)]
        t = None
        if uvs:
            c = [uv(sc+p[0], qc+p[1]/per) for p in list(a)+list(b)]
            t = [[c[i] for i in g] for g in f]
        return m.add(v, f, mat, t, True)
    out = ship.outside
    out.join(band(O, 0, I, 0, frame, frame == "paint"))
    if fine():                                                    # laps behind the skin round it
        out.join(band([(x*(1+.05/w), y*(1+.05/h)) for x, y in O], -.006, O, -.006, frame, frame == "paint"))
    flat = detail() and furnish.SOFT < 1                         # from afar the liner's glass lies level with its frame
    if not flat:
        out.join(band(I, 0, I, -inset-(.024 if furnish.SOFT < 1 else 0), BRASS))
    g = Mesh()
    g.v = [pt(p, 0 if flat else -.045) for p in I]
    g.f = [((i, i+1, N-2-i, N-1-i), glass, True, None) for i in range(n-1)]
    out.join(g)
    if fine() and bead:
        c = [pt(p, .004) for p in I]
        c = [p for k, p in enumerate(c) if np.linalg.norm(np.subtract(p, c[k-1])) > 1e-4]
        out.join(P.tube(c+c[:2 if lap else 1], .013, BRASS, 8 if furnish.SOFT else 5))
    if fine() and inner:                                          # wall up to the hole, then a moulded walnut frame round it
        lap, up = (.06, .006) if furnish.SOFT else (.12, .015)
        ship.inside.join(band(I, -inset, [(x*(1+lap/w), y*(1+lap/h)) for x, y in O], -inset+up, inner))      # laps behind the wall round it
        g = min(.06, margin+.012)
        rims = [(margin+.002, .004), (margin+.002, .022), (margin-g*.25, .030), (margin-g*.75, .024), (margin-g, .001)][::1 if w > .6 and furnish.SOFT > 1 else 2]
        if furnish.SOFT < 1:
            rims = [(margin+.002, .023), (margin-g, .001)]
        for (a, da), (b, db) in zip(rims, rims[1:]):
            ship.inside.join(band(ring(shape(a)[0]), -inset-da, ring(shape(b)[0]), -inset-db, "walnut"))


# ---------------------------------------------------------------- glazed nose
class Nose:
    """Glass from s0 to the tip, between a level belt at height z and a rounded ivory roof cap that ends at s1."""

    def __init__(self, hull, s0, s1, z, qtop, tidy=False):
        """tidy: a hoop where the glass begins takes the ends of the long bars, and a sleeve covers each joint on the ridge."""
        self.tidy = tidy
        self.h, self.s0, self.s1, self.z, self.qt = hull, s0, s1, z, qtop

    def belt(self, s):
        return self.h.q_at(s, self.z)

    def top(self, s):
        x = min(1, max(0, (s-self.s0)/(self.s1-self.s0)))
        return .5-(.5-self.qt)*math.sqrt(max(0, 1-x*x))

    def roof(self, s, inset=.12):
        """Height of the lining over the middle of the room."""
        return float(skin_at(self.h, s, .5, -.03-(inset-.03)*max(0, 1-((s-self.s0)/(self.s1-self.s0))**4))[2])

    def lines(self, step):
        a = np.linspace(0, math.pi/2, max(6, round((self.s1-self.s0)/step*1.4)))
        ss = [self.s0+(self.s1-self.s0)*math.sin(t) for t in a]
        e = self.h.s1
        t = np.linspace(0, math.pi/2, max(5, round((e-self.s1)/step*1.4)))[1:]
        return ss+[self.s1+(e-self.s1)*math.sin(x) for x in t]

    def build(self, ship, uv, step, bars, rails=2, r=.02, glass="glasscopper", inner="walnut", floor=None, inset=.12, qn=None, cut=(), belly=None):
        h, ss = self.h, self.lines(step)
        nq = qn or (10, 6, 3)[detail()]
        roof = [s for s in ss if s <= self.s1+1e-6]
        half = lambda s: .5
        out = Mesh()
        for port in (False, True):
            mine = [(c[0], c[1], *((1-c[3], 1-c[2]) if port else c[2:])) for c in cut if (c[2]+c[3] > 1) == port]
            mine = sorted((max(a, ss[0]), b, q0, q1) for a, b, q0, q1 in mine)       # holes one after another along the ship, touching the keel or not
            keep = [s for s in ss if all(min(abs(s-a), abs(s-b)) > .06 for a, b, *_ in mine)]
            stops = [ss[0]]+[e for a, b, *_ in mine for e in (a, b)]+[ss[-1]]
            if self.tidy:                                         # the same rows from end to end, so the skin meets corner to corner beside the holes
                lv = [0]+sorted({round(float(q), 7) for c in mine for q in c[2:] if q > 1e-6})
                for k, (a, b) in enumerate(zip(stops, stops[1:])):
                    way = [a]+[s for s in keep if a < s < b]+[b]
                    for lo, hi in zip(lv, lv[1:]+[None]) if b-a > 1e-6 else ():
                        if k % 2 and hi and mine[k//2][2]-1e-6 < lo and hi < mine[k//2][3]+1e-6:
                            continue
                        n = max(2, math.ceil(nq*((hi or self.belt(ss[0]))-lo)/self.belt(ss[0])))
                        out.join(strip(h, way, lambda s: lo, lambda s: hi or self.belt(s), n, "paint", uv, 0, port))
            for a, b in zip(stops[::2], stops[1::2]) if not self.tidy else ():
                if b-a > 1e-6:
                    out.join(strip(h, [a]+[s for s in keep if a < s < b]+[b], lambda s: 0, self.belt, nq, "paint", uv, 0, port))
            for a, b, q0, q1 in mine if not self.tidy else ():
                mid = [a]+[s for s in keep if a < s < b]+[b]
                out.join(strip(h, mid, lambda s: q1, self.belt, nq, "paint", uv, 0, port))
                if q0 > 1e-6:
                    out.join(strip(h, mid, lambda s: 0, lambda s: q0, 2, "paint", uv, 0, port))
                for e in [e for e in (a, b) if e > ss[0]] if fine() else ():                  # a lap behind the joints beside the hole
                    out.join(strip(h, [e-.05, e+.05], lambda s: q1+.0002, self.belt, nq*3, "paint", uv, -.004, port))
            out.join(strip(h, ss, self.belt, self.top, nq, glass, None, -.012, port))
            out.join(strip(h, roof, self.top, half, (6, 4, 2)[detail()], "paint", uv, 0, port))
            if fine():
                deep = lambda s: -.03-(inset-.03)*max(0, 1-((s-self.s0)/(self.s1-self.s0))**4)
                ship.inside.join(strip(h, roof, self.top, half, 8, pal(IVORY_C, .6), None, deep, port, True))
                if floor is not None:
                    fl = [s for s in ss if s < h.s1-.02]
                    thin = lambda s: -min(inset, max(.012, h.half_width(s, self.z)*.3))
                    sill = lambda s: max(wall_q(h, s, floor, -thin(s)), self.belt(s)-.0)
                    if self.z-floor > .05:
                        ship.inside.join(strip(h, fl, lambda s: min(self.belt(s), wall_q(h, s, floor, -thin(s))), self.belt, 4, inner, None, thin, port, True))
                    for o0, o1, m in ((lambda s: thin(s), lambda s: -.004, BRASS),):      # sill from the lining to the glass
                        a, b = ([skin_at(h, s, 1-self.belt(s) if port else self.belt(s), f(s)) for s in fl] for f in (o0, o1))
                        n = len(fl)
                        f = [(i, n+i, n+i+1, i+1) for i in range(n-1)]
                        ship.inside.join(cloth(a+b, f, m))
        if fine():                                                # walnut arch where the glass meets the cabin
            b = self.belt(self.s0)
            qs = np.linspace(b*.98, 1-b*.98, 73)
            rows = [[skin_at(h, self.s0+.012, q, o) for q in qs] for o in (-.006, -inset-.07)]
            n = len(qs)
            arch = [(i, i+1, n+i+1, n+i) for i in range(n-1)]
            ship.inside.add(rows[0]+rows[1], [q[::-1] for q in arch] if furnish.SOFT < 1 else arch, "walnut", smooth=True)      # the liner's is seen from the nose
            if floor is not None:                                 # the deck runs on to the tip under the glass
                fl = [s for s in ss if s < h.s1-.02 and (not self.tidy or h.half_width(s, floor) > .05)]        # no further than there is ship round it
                w = [max(.01, h.half_width(s, floor)-.02) if h.half_width(s, floor) else .01 for s in fl]
                n = len(fl)
                y = [s-h.o for s in fl]
                ship.inside.add([(-a, b, floor-.004) for a, b in zip(w, y)]+[(a, b, floor-.004) for a, b in zip(w, y)], [(i, n+i, n+i+1, i+1) for i in range(n-1)], "parquet")
        ship.outside.join(tiled(out, h, belly) if belly is not None else out)
        out = ship.outside
        tip, e = np.array(h.point(h.s1, 0)), h.s1-(.006 if h.s1 < 30 else .015)                # turned brass cap on the very tip
        tr = float(h.half_width(e, tip[2]) or .1)
        d = r*2.4                                               # stands clear of the bars that end behind it
        out.join(P.lathe([(tr*1.3, -.05 if h.s1 > 30 else -.012), (tr*1.3, d*.2), (tr*.95, d*.6), (tr*.4, d*.95), (0, d)], BRASS, (28, 16, 8)[detail()]).turned("x", -90).at(*tip))
        back = .05 if h.s1 < 30 else .1
        while self.tidy and back < .5 and min(h.half_width(h.s1-back, tip[2]), tip[2]-h.point(h.s1-back, 0)[2]) < tr*2.6+.02:
            back += .01                                         # as far forward as it goes without coming out through the skin
        if fine():
            ship.inside.join(P.lathe([(tr*2.6, .0), (tr*2.4, .012), (tr*.8, .022), (0, .024)], BRASS, 24).turned("x", 90).at(tip[0], tip[1]-back, tip[2]))
        if detail() < 2:
            n = 10 if fine() else 4
            q = (lambda v, p: 1-v if p else v)
            lo, hi = self.s1, h.s1                                # where the belt runs up onto the ridge every bar meets in one brass boss
            for _ in range(30):
                mid = (lo+hi)/2
                lo, hi = (mid, hi) if self.belt(mid) < .4999 else (lo, mid)
            end = np.array(h.point(lo, .5))
            out.join(P.lathe([(r*4.4, -r*2), (r*4.4, r*1.2), (r*3.4, r*2.2), (0, r*2.8)], BRASS, 24 if fine() else 10).moved(P.between(end, h.point(lo, .5, .5))))
            for port in (False, True):
                edge = [h.point(s, q(self.top(s), port), .01) for s in roof]
                out.join(P.tube(edge, r*1.8, BRASS, n))
                low = [h.point(s, q(self.belt(s), port), .01) for s in ss]
                out.join(P.tube(low, r*1.5, BRASS, n))
                for s in bars:
                    a, b = self.belt(s), self.top(s)
                    if b-a > .01:
                        out.join(P.tube([h.point(s, q(v, port), 0) for v in np.linspace(a, b, 26 if fine() else 5)], r, BRASS, n))
                for i in range(1, rails+1):
                    f = i/(rails+1)
                    way = [(s, self.belt(s)+(.5-self.belt(s))*f) for s in ss if s < lo-.02]
                    way = [(s, v) for s, v in way if v < self.top(s)]
                    if self.tidy and way[0][0] > self.s0+1e-6:            # start it under the edge of the roof
                        a, b = self.s0, way[0][0]
                        for _ in range(30):
                            mid = (a+b)/2
                            a, b = (a, mid) if self.belt(mid)+(.5-self.belt(mid))*f < self.top(mid) else (mid, b)
                        way.insert(0, (b, self.top(b))) if way[0][0]-b > .01 else None
                    out.join(P.tube([h.point(s, q(v, port), 0) for s, v in way]+[tuple(end)], r*.9, BRASS, n))
                if self.tidy:
                    a, b = self.belt(self.s0), self.top(self.s0)
                    out.join(P.tube([h.point(self.s0, q(v, port), .01) for v in np.linspace(a, b, 26 if fine() else 5)], r*2, BRASS, n))
                    for v in (a, b) if fine() else ():
                        out.join(P.lathe([(0, -r*2.6), (r*1.84, -r*1.84), (r*2.6, 0), (r*1.84, r*1.84), (0, r*2.6)], BRASS, 16).at(*h.point(self.s0, q(v, port), .01)))
            for s in bars if self.tidy and fine() else ():
                if self.belt(s) < .49 and self.top(s) > .4999:
                    out.join(P.lathe([(r*.9, -r*2), (r*1.35, -r*1.8), (r*1.35, r*1.8), (r*.9, r*2)], BRASS, 16).turned("y", 90).at(*h.point(s, .5)))


# ---------------------------------------------------------------- sails: wings and tails
def foil(c):
    c = np.clip(c, 0, 1)
    return (.2969*np.sqrt(c)-.126*c-.3516*c*c+.2843*c**3-.1036*c**4)/.10*1.0


EDGE_C = (.032, .038)


class Sail:
    """A lifting surface through rows of (leading edge xyz, trailing edge xyz, thickness), root to tip.
    t runs 0..1 from root to tip and c 0..1 from leading to trailing edge. up: which way is the top side."""

    def __init__(self, rows, up=(0, 0, 1), camber=.015, hull=None, blend=.12, meet=None):
        """hull: moulds the root to the hull's skin, so nothing pokes into the rooms behind it.
        meet: a hull the surface stands up from; it then starts where it leaves the skin."""
        self.hull, self.blend, self.start = hull, blend, None
        a = np.array([list(l)+list(t)+[k] for l, t, k in rows], float)
        d = np.linalg.norm(np.diff((a[:, :3]+a[:, 3:6])/2, axis=0), axis=1)
        self.span = float(d.sum())
        t = np.r_[0, np.cumsum(d)]/self.span
        self.f = [pchip(t, a[:, k]) for k in range(7)]
        self.up, self.camber = np.asarray(up, float), camber
        if meet:
            cc, tt = np.linspace(0, 1, 15), np.linspace(0, .28, 57)
            def within(p):
                return abs(p[0]) < meet.half_width(float(np.clip(p[1]+meet.o, meet.s0, meet.s1)), p[2], .02)
            self.start = cc, [max([0]+[t for t in tt if within(self._pt(t, c, 0)[0])]) for c in cc]

    def row(self, t):
        v = np.array([float(f(t)) for f in self.f])
        return v[:3], v[3:6], v[6]

    def pt(self, t, c, side, out=0.0):
        if self.start and t < .30:
            t0 = float(np.interp(c, *self.start))
            t = t0+t*(1-t0/.30)
        p, n = self._pt(t, c, side, out)
        if self.hull and t < self.blend:
            r = self._pt(0, c, side, out)[0]
            x = max(.05, self.hull.half_width(float(np.clip(r[1]+self.hull.o, self.hull.s0, self.hull.s1)), r[2], .05))
            p = p+np.array((math.copysign(x, r[0])-r[0], 0, 0))*(1-t/self.blend)
        return p, n

    def _pt(self, t, c, side, out=0.0):
        le, te, th = self.row(t)
        e = .01
        a, b = self.row(max(0, t-e)), self.row(min(1, t+e))
        n = np.cross(te-le, (b[0]+b[1]-a[0]-a[1])/2)
        n /= np.linalg.norm(n)
        if n@self.up < 0:
            n = -n
        return le+(te-le)*c+n*(side*(th/2*float(foil(c))+out)+self.camber*4*c*(1-c)*np.linalg.norm(te-le)), n

    def surf(self, ts, cs, side, mat, uv=None, out=0.0, skip=None):
        m = Mesh()
        g = [[self.pt(t, c, side, out) for c in cs] for t in ts]
        m.v = [tuple(p) for r in g for p, _ in r]
        w = len(cs)
        for i in range(len(ts)-1):
            for j in range(w-1):
                if skip and skip((ts[i]+ts[i+1])/2, (cs[j]+cs[j+1])/2):
                    continue
                ids = [i*w+j, (i+1)*w+j, (i+1)*w+j+1, i*w+j+1]
                a, b, c = (np.array(m.v[ids[k]]) for k in (0, 1, 2))
                nn = np.cross(b-a, c-a)
                tt = [(ts[i], cs[j]), (ts[i+1], cs[j]), (ts[i+1], cs[j+1]), (ts[i], cs[j+1])]
                if nn@g[i][j][1]*side < 0:
                    ids.reverse()
                    tt.reverse()
                m.f.append((tuple(ids), mat, True, [uv(x*self.span, y) for x, y in tt] if uv else None))
        return m

    def edge(self, a, b, mat):
        """Joins two runs of points with a strip that is seen from both sides."""
        n = len(a)
        f = [(i, i+1, n+i+1, n+i) for i in range(n-1)]
        return cloth([tuple(p) for p in list(a)+list(b)], f, mat, False)

    def cs(self, c0=0., c1=1.):
        n = (15, 7, 4)[detail()]
        a = [(1-math.cos(math.pi*k/(n-1)))/2 for k in range(n)]
        return [c0]+[c for c in a if c0+.02 < c < c1-.02]+[c1]

    def ts(self, extra=()):
        n = (22, 9, 5)[detail()]
        keep = sorted({0., 1.}|set(extra))
        return sorted(keep+[t for t in np.linspace(0, 1, n) if min(abs(t-k) for k in keep) > .4/n])

    def build(self, ship, name, flaps=(), panels=(), up_uv=None, low_uv=None, cf=.76, group="flap", side="right", edge=True):
        """flaps: (t0, t1). panels: (t0, t1, c0, c1), copper heat panels that open with `panels`."""
        out = ship.outside
        ts = self.ts([e for f in flaps for e in f])
        lead = EDGE_C if detail() < 2 and edge else (0, 0)          # dark leading edge and a gold line, cut in
        skip = lambda t, c: c < lead[1] or (c > cf and any(a < t < b for a, b in flaps))
        cs = sorted(set(c for c in self.cs(0, cf)+self.cs(cf, 1) if min(abs(c-e) for e in EDGE_C) > .012)|set(EDGE_C)) if detail() < 2 else sorted(set(self.cs(0, cf)+self.cs(cf, 1)))
        out.join(self.surf(ts, cs, 1, "paint", up_uv, 0, skip))
        out.join(self.surf(ts, cs, -1, "paint", low_uv, 0, skip))
        if lead[1]:
            for side_ in (1, -1):
                out.join(self.surf(ts, [c for c in cs if c <= lead[0]], side_, EDGE)).join(self.surf(ts, lead, side_, GILT))
        out.join(self.edge([self.pt(1, c, 1)[0] for c in cs], [self.pt(1, c, -1)[0] for c in cs], IVORY))
        for k, (a, b) in enumerate(flaps):
            tt = [t for t in ts if a-1e-9 <= t <= b+1e-9]
            out.join(self.edge([self.pt(t, cf, 1)[0] for t in tt], [self.pt(t, cf, -1)[0] for t in tt], DARK))
            for e in (a, b):
                cc = [c for c in cs if c >= cf]
                out.join(self.edge([self.pt(e, c, 1)[0] for c in cc], [self.pt(e, c, -1)[0] for c in cc], DARK))
            g = .012/self.span
            tt = [a+g]+[t for t in tt if a+2*g < t < b-2*g]+[b-g]
            cc = self.cs(cf+.008, 1)
            mesh = self.surf(tt, cc, 1, "paint", up_uv).join(self.surf(tt, cc, -1, "paint", low_uv))
            mesh.join(self.edge([self.pt(t, cc[0], 1)[0] for t in tt], [self.pt(t, cc[0], -1)[0] for t in tt], IVORY))
            for e in (tt[0], tt[-1]):
                mesh.join(self.edge([self.pt(e, c, 1)[0] for c in cc], [self.pt(e, c, -1)[0] for c in cc], IVORY))
            p0, p1 = ((self.pt(e, cf, 1)[0]+self.pt(e, cf, -1)[0])/2 for e in (a, b))
            piv, ax = (p0+p1)/2, p1-p0
            if ax@(np.array((1, 0, 0)) if abs(self.up[2]) > .5 else np.array((0, 0, 1))) < 0:
                ax = -ax
            part = ship.part(f"{group}_{name}_{k+1}", tuple(piv))
            part.join(mesh.at(*-piv))
            # a positive flap value lifts the trailing edge, as the flight model sends it
            ship.moves(part, f"{group}_{side}", turn=-26 if group == "flap" else 26, axis=tuple(ax))
        for k, (a, b, c0, c1) in enumerate(panels):
            n = ((6 if furnish.SOFT > 1 else 3), 3, 2)[detail()]
            tt, cc = list(np.linspace(a, b, n+1)), list(np.linspace(c0, c1, n+1))
            ridged = Mesh()
            if fine():
                if furnish.SOFT < 1:                                  # the liner's panels are long: their tray keeps to the facets of the skin, or paint shows through it
                    g = [[a]+[v for v in vs if a+e < v < b-e]+[b] for vs, a, b, e in ((ts, a, b, .004), (cs, c0, c1, .01))]
                    out.join(self.surf(*g, 1, "darkmetal", None, .010))
                else:
                    out.join(self.surf(tt, cc, 1, "darkmetal", None, .008))
                ribs = 18 if furnish.SOFT > 1 else 12              # pressed ribs along the panel
                w = (c1-c0)/ribs
                lines = [(c0, .034)]
                for i in range(ribs):
                    lines += [(c0+w*(i+.12), .034), (c0+w*(i+.22), .043), (c0+w*(i+.78), .043), (c0+w*(i+.88), .034)]
                lines.append((c1, .034))
                v = [tuple(self.pt(t, c, 1, h)[0]) for t in tt for c, h in lines]
                q = len(lines)
                f = [(i*q+j, (i+1)*q+j, (i+1)*q+j+1, i*q+j+1) for i in range(n) for j in range(q-1)]
                a_, b_, c_ = (np.array(v[i]) for i in f[0][:3])
                if np.cross(b_-a_, c_-a_)@self.pt(a, c0, 1)[1] < 0:
                    f = [g[::-1] for g in f]
                ridged.add(v, f, COPPER)
            if fine() and furnish.SOFT < 1:
                cc = list(np.linspace(c0, c1, 9))                      # the rim bends with the ribs
            hi, lo = (ridged if fine() else self.surf(tt, cc, 1, COPPER, None, .034)), self.surf(tt, cc, 1, COPPER, None, .014).flipped()
            hi.join(lo)
            ring = [(t, c0) for t in tt]+[(b, c) for c in cc[1:]]+[(t, c1) for t in tt[-2::-1]]+[(a, c) for c in cc[-2::-1]]
            hi.join(self.edge([self.pt(*p, 1, .034)[0] for p in ring], [self.pt(*p, 1, .014)[0] for p in ring], BRASS))
            p0, p1 = self.pt(a, c0, 1, .02)[0], self.pt(b, c0, 1, .02)[0]
            piv, ax = (p0+p1)/2, p1-p0
            if furnish.SOFT < 1:                                       # the liner's long panels turn together, side by side
                way = self.pt(panels[-1][1], c0, 1)[0]-self.pt(panels[0][0], c0, 1)[0]
                ax = ax/np.linalg.norm(ax)*.25+way/np.linalg.norm(way)*.75
            part = ship.part(f"panel_{name}_{k+1}", tuple(piv))
            part.join(hi.at(*-piv))
            nrm, back = self.pt((a+b)/2, c0, 1)[1], self.pt((a+b)/2, c1, 1)[0]-piv
            sign = 1 if np.cross(ax, back)@nrm > 0 else -1
            ship.moves(part, "panels", turn=52*sign, axis=tuple(ax), start=.1*(k % 4) if furnish.SOFT else 0, end=.6+.1*(k % 4) if furnish.SOFT else .9)


def paint_sail(up, low, sail, panels, cf=.76, flaps=()):
    """Ivory with hairline seams. Regions are span metres by chord 0..1. Colours are cut into the mesh, not painted."""
    L = sail.span
    for reg in (up, low):
        for a, b in flaps:
            reg.seam([(a*L, cf), (b*L, cf)], 1.6)
        for t in np.linspace(.12, .92, 6):
            reg.seam([(t*L, .04), (t*L, cf)], 1.0, .45)


# ---------------------------------------------------------------- hull paint
def level(hull, z, s0, s1, port=False, step=.5):
    return [(s, hull.q_at(s, z, port)) for s in np.linspace(s0, s1, max(3, round((s1-s0)/step)))]


def paint_hull(reg, hull, seams):
    """Gloss ivory with hairline gaps. Lines, letters and the dark belly are laid on in `trim`."""
    a, b = hull.s0, hull.s1
    reg.fill(IVORY_C, rough=.28)
    rng = reg.at.rng
    for s0, s1 in zip([a]+list(seams), list(seams)+[b]):
        for q0 in np.arange(0, 1, .125):
            t = float(rng.normal(0, .012))
            reg.rect(s0, q0, s1, q0+.125, "#FFFFFF" if t > 0 else "#8A7758", alpha=min(abs(t), .03), rough=float(np.clip(.28+rng.normal(0, .02), .2, .36)))
    for s in seams:
        reg.seam([(s, 0), (s, 1)], 1.0, .5, 2)
    for q in (.36, .43, .57, .64):
        reg.seam([(a, q), (b, q)], .9, .35, 2)
    reg.streaks(a, .15, b, .85, 40, .3, "#9A8562", .05)


_edge = {}


def edge(hull, z):
    """The curve where the dark belly at height z ends, as (s, q) on the starboard side. The tiles are cut and the gold line laid
    along this same one: cut at one height, a coarse skin steps out in corners wherever the belly is shallow."""
    key = (id(hull), z, detail())
    if key not in _edge:
        ss = np.linspace(hull.s0, hull.s1, 2000)
        under = [s for s in ss if hull.params(s)[1] < z]
        a, b = under[0], under[-1]
        t = np.linspace(0, math.pi, (97, 49, 17)[detail()])          # closer together at the ends, where it turns in across the keel
        s = a+(b-a)*(1-np.cos(t))/2
        q = np.array([hull.q_at(v, z) for v in s])
        q[0] = q[-1] = 0
        flat = np.c_[s, [v*hull.perimeter(u) for u, v in zip(s, q)]]
        keep = {0, len(s)-1}
        def bend(i, j):                                               # keep only the points the curve bends at: every one of them cuts the skin
            if j-i > 1:
                a, v = flat[i], flat[j]-flat[i]
                d = [abs(v[0]*(p[1]-a[1])-v[1]*(p[0]-a[0])) for p in flat[i+1:j]]
                k = int(np.argmax(d))
                if d[k]/np.linalg.norm(v) > hull.s1*5e-4:
                    keep.add(i+1+k)
                    bend(i, i+1+k)
                    bend(i+1+k, j)
        bend(0, len(s)-1)
        keep = sorted(keep)
        _edge[key] = s[keep], q[keep]
    return _edge[key]


def _q(hull, s, x, z):
    """q (port and starboard alike) of the point of the section at s that lies nearest (x, z)."""
    px, pz, d, _ = hull._half(float(np.clip(s, hull.s0, hull.s1)))
    p, a = np.array((abs(x), z)), np.c_[px[:-1], pz[:-1]]
    v = np.c_[px[1:], pz[1:]]-a
    t = np.clip(((p-a)*v).sum(1)/np.maximum((v*v).sum(1), 1e-18), 0, 1)
    i = int(np.argmin(((a+v*t[:, None]-p)**2).sum(1)))
    return float(d[i]+(d[i+1]-d[i])*t[i])/2


def _split(poly, vals, new):
    """A polygon's corners where vals is at least 0, and where it is at most 0."""
    hi, lo = [], []
    for i, c in enumerate(poly):
        j = (i+1) % len(poly)
        if vals[i] >= 0:
            hi.append(c)
        if vals[i] <= 0:
            lo.append(c)
        if vals[i]*vals[j] < 0:
            x = new(c, poly[j], vals[i]/(vals[i]-vals[j]))
            hi.append(x)
            lo.append(x)
    return hi, lo


def _union(pieces, v, old, es, eq):
    """The slices of one face put together again, without the points along its own straight sides that only the slicing needed."""
    side = {(a[0], b[0]): a for p in pieces for a, b in zip(p, p[1:]+p[:1]) if a[0] != b[0]}
    rim = {a: (b, c) for (a, b), c in side.items() if (b, a) not in side}
    if not rim:
        return pieces
    loop, k = [], next(iter(rim))
    while k in rim:
        k2, c = rim.pop(k)
        loop.append(c)
        k = k2
    if rim:                                                           # in more than one part: leave it sliced
        return pieces
    i = 0
    while len(loop) > 3 and i < len(loop):
        a, b, c = loop[i-1], loop[i], loop[(i+1) % len(loop)]
        u, w = np.subtract(v[b[0]], v[a[0]]), np.subtract(v[c[0]], v[b[0]])
        if b[0] not in old and abs(float(np.interp(b[2], es, eq, 0, 0))-b[3]) > 1e-6 and np.linalg.norm(np.cross(u, w)) <= 1e-7*np.linalg.norm(u)*np.linalg.norm(w)+1e-12:
            del loop[i]
        else:
            i += 1
    return [loop]


def tiled(m, hull, z, at=(0, 0, 0)):
    """Dark heat tiles on everything painted below the belly's edge at height z. at: where the mesh's origin sits on the ship."""
    if hasattr(hull, "x"):                                            # the liner's keels carry no line on the edge: one height does
        parts.cut(m, "tile", ((0, 0, -1), at[2]-z))
    es, eq = edge(hull, z) if not hasattr(hull, "x") else (None, None)
    out, made, qs = [], {}, {}
    def corner(k, uv):
        if k not in qs:
            x, y, h = np.add(m.v[k], at)
            s = y+hull.o
            qs[k] = s, _q(hull, s, x, h)
        return k, uv, *qs[k]                                          # point, texture place, s, q
    def new(a, b, t):
        w = tuple(u+(v-u)*t for u, v in zip(m.v[a[0]], m.v[b[0]]))
        key = tuple(round(float(c), 6) for c in w)
        if key not in made:
            made[key] = len(m.v)
            m.v.append(w)
        return (made[key], tuple(u+(v-u)*t for u, v in zip(a[1], b[1])) if a[1] else None, a[2]+(b[2]-a[2])*t, a[3]+(b[3]-a[3])*t)
    def keep(poly, mat, smooth, uv):
        ids = [c[0] for c in poly]
        if len(set(ids)) > 2:
            out.append((tuple(ids), mat, smooth, [c[1] for c in poly] if uv else None))
    for ids, mat, smooth, uv in m.f:
        if mat != "paint" or es is None:
            out.append((ids, mat, smooth, uv))
            continue
        poly = [corner(k, u) for k, u in zip(ids, uv or [None]*len(ids))]
        below = [float(np.interp(c[2], es, eq, 0, 0))-c[3] for c in poly]
        lo, hi = min(c[2] for c in poly), max(c[2] for c in poly)
        cuts = [float(v) for v in es if lo+1e-6 < v < hi-1e-6]
        at_cuts = [float(np.interp(v, es, eq)) for v in cuts]
        most, least = max(at_cuts, default=0), min(at_cuts, default=1)
        if max(below) <= 1e-6 and most <= min(c[3] for c in poly)+1e-6:
            out.append((ids, mat, smooth, uv))
        elif min(below) >= -1e-6 and least >= max(c[3] for c in poly)-1e-6:
            out.append((ids, "tile", smooth, uv))
        else:
            parts_ = {"tile": [], mat: []}
            for cut_at in cuts+[None]:
                if cut_at is None:
                    piece, poly = poly, []
                else:
                    poly, piece = _split(poly, [c[2]-cut_at for c in poly], new)
                if len(piece) < 3:
                    continue
                g = [float(np.interp(c[2], es, eq, 0, 0))-c[3] for c in piece]
                dark, pale = _split(piece, g, new) if max(g) > 1e-6 else ([], piece)
                parts_["tile"].append(dark)
                parts_[mat].append(pale)
            for name, pieces in parts_.items():
                for p in _union([p for p in pieces if len({c[0] for c in p}) > 2], m.v, set(ids), es, eq):
                    keep(p, name, smooth, uv)
    m.f = out
    spots = {}
    def place(k):
        if k not in spots:
            x, y, h = np.add(m.v[k], at)
            s = float(np.clip(y+hull.o, hull.s0, hull.s1))
            px, pz, d, half = hull._half(s)
            i = int(np.argmin((px-abs(x-getattr(hull, "x", 0)))**2+(pz-h)**2))
            spots[k] = (s/1.6, math.copysign(d[i]*half, x-getattr(hull, "x", 0))/1.6)
        return spots[k]
    m.f = [(i, c, sm, [place(k) for k in i] if c == "tile" else uv) for i, c, sm, uv in m.f]
    return m


def stripe(ship, hull, z, w, mat, s0, s1, holes=(), out=.003, step=None, sides=(1, -1)):
    """Thin line along the skin at height z, broken at the holes."""
    if detail() == 2:
        return
    step = (step or hull.s1/90)*(1, 4)[detail()]
    for side in sides:
        port = side < 0
        qz = lambda s: hull.q_at(s, z, port)
        mine = [h for h in holes if h[2]-1e-6 <= qz((h[0]+h[1])/2) <= h[3]+1e-6 and h[1] > s0 and h[0] < s1]
        ends = [s0]+sorted(e for h in mine for e in h[:2])+[s1]
        for a, b in zip(ends[::2], ends[1::2]):
            if b-a > .01:
                ship.outside.join(strip(hull, hull.lines(step, (), a, b), lambda s: hull.q_at(s, z-w/2), lambda s: hull.q_at(s, z+w/2), 1, mat, None, out, port))


def trim(ship, hull, belt, belly, s0, s1, tail, holes, w=.016, out=.003):
    """Gold line with a thin copper one under it from s0 to s1, and a gold edge along the belly tiles."""
    stripe(ship, hull, belt, w, GILT, s0, s1, holes, out)
    stripe(ship, hull, belt-w*2.6, w*.42, COPPER, s0, s1, holes, out)
    belly_line(ship, hull, belly, w*.6, tail, holes)


def belly_line(ship, hull, z, w, tail, holes, out=.007):
    """Gold line of even width on the edge of the belly tiles, from `tail` on, broken at the holes."""
    if detail() == 2:
        return
    es, eq = edge(hull, z)
    ss = sorted({float(v) for v in es if v > tail} | {float(v) for v in hull.lines(hull.s1/45*(1, 2)[detail()], (), max(tail, es[0]), es[-1])} | {float(e) for h in holes for e in h[:2] if max(tail, es[0]) < e < es[-1]} | {float(max(tail, es[0]))})
    for side in (1, -1):
        rows = []
        for s in ss:
            q = float(np.interp(s, es, eq))
            p, near = np.array(hull.point(s, q)), []
            for ds, dq in ((.01, 0), (0, .001)):                      # along the ship and round it: they give the skin's normal
                near.append(np.subtract(hull.point(min(hull.s1, s+ds), q+dq), hull.point(max(hull.s0, s-ds), max(0, q-dq))))
            n = np.cross(near[1], near[0])
            n *= np.sign(n @ np.subtract(hull.point(s, q, 1.0), p))/(np.linalg.norm(n) or 1)
            i = ss.index(s)
            a, b = ss[max(0, i-1)], ss[min(len(ss)-1, i+1)]
            across = np.cross(n, np.subtract(hull.point(b, float(np.interp(b, es, eq))), hull.point(a, float(np.interp(a, es, eq)))))
            across /= np.linalg.norm(across) or 1
            if q < 1e-6:                                              # where the sides meet under the keel both end on the same two points
                across = np.array((0.0, math.copysign(1, across[1]), 0.0))
            rows.append([(p+across*k*w/2+n*out)*(side, 1, 1) for k in (-1, 1)])
        for (s, a), (t, b) in zip(zip(ss, rows), zip(ss[1:], rows[1:])):
            mid, q = (s+t)/2, float(np.interp((s+t)/2, es, eq))
            q = q if side > 0 else 1-q
            if any(h[0] < mid < h[1] and h[2]-1e-6 <= q <= h[3]+1e-6 for h in holes):
                continue
            quad = [a[0], a[1], b[1], b[0]]
            up = np.cross(quad[1]-quad[0], quad[3]-quad[0])+np.cross(quad[3]-quad[2], quad[1]-quad[2])
            away = np.subtract(hull.point(mid, q), (0, mid-hull.o, hull.params(mid)[3]))
            ship.outside.add([tuple(map(float, v)) for v in quad], [(0, 1, 2, 3) if up @ away > 0 else (3, 2, 1, 0)], GILT)


def lettering(ship, hull, text, high, s, z, mat=INK, gap=" ", sides=(False, True), out=.004):
    """Serif capitals laid on the skin as real shapes, middle at (s, z)."""
    if detail() == 2:
        return
    g = parts.letters(gap.join(text), high, mat, SERIF)
    lo, hi = g.bounds()
    for ax, a, b, d in ((0, lo[0], hi[0], max(.10, high)), (1, lo[1], hi[1], max(.05, high/6))) if fine() else ():      # cut fine enough to follow the curve
        for v in np.arange(a+d, b, d):
            parts.cut(g, mat, (np.eye(3)[ax], float(v)), only=mat)
    for port in sides:
        ship.outside.join(parts.on_skin(g, hull, s, hull.q_at(s, z, port), port, out))


def root_fillet(ship, hull, sail, hole, uv, sides=(1, -1)):
    """Skin over the corner of a belly hole that would show above the wing. sail: the starboard wing. hole: its starboard hole."""
    s0, s1, _, q1 = hole
    low = np.array([sail.pt(0, c, -1)[0] for c in np.linspace(1, 0, 60)])
    lo = lambda s: hull.q_at(s, float(np.interp(s-hull.o, low[:, 1], low[:, 2])))
    hi = q1+.01/hull.perimeter(s0)
    ss = [s for s in np.linspace(s0-.01, s1, 80) if lo(s) < hi]
    for sg in sides if len(ss) > 1 and detail() < 2 else ():
        ship.outside.join(strip(hull, ss, lo, lambda s: hi, 3, "paint", uv, .003, sg < 0))


def clear(mesh, x0, x1, y0, y1, z):
    """Take away whatever part of a mesh lies inside x0..x1, y0..y1 and below z."""
    v = np.array(mesh.v)
    lo, hi = np.array((x0, y0, -99)), np.array((x1, y1, z))
    near = [bool((v[list(f[0])].max(0) > lo).all() and (v[list(f[0])].min(0) < hi).all()) for f in mesh.f]
    far = [f for f, n in zip(mesh.f, near) if not n]
    mesh.f = [f for f, n in zip(mesh.f, near) if n]
    for mat in {f[1] for f in mesh.f}:
        parts.cut(mesh, "gone", ((1, 0, 0), x0), ((-1, 0, 0), -x1), ((0, 1, 0), y0), ((0, -1, 0), -y1), ((0, 0, -1), -z), only=mat)
    mesh.f = far+[f for f in mesh.f if f[1] != "gone" and len(set(f[0])) == len(f[0]) > 2]


def wall_end(ship, x, y, z0, z1, wx, wy):
    """Post on the bare end of a thin wall."""
    ship.inside.join(box(wx, wy, z1-z0-.002, "walnut", .004, (x, y, (z0+z1)/2)))


def hood_strip(ship, x, y, z, mat=IVORY):
    """Joins the little hood to the top of a door button at (x, y, z) that looks to starboard."""
    if fine():
        ship.outside.join(box(.05, .22, .016, mat, .003, (x, y, z+.212)))


# ---------------------------------------------------------------- holes in the belly: legs and lift engines
def belly_hole(ship, hull, name, s0, s1, q0, q1, uv, group, depth=.4, turn=95, start=0., end=.35, outer=True, cap=True, thick=.035, belly=None, upright=False):
    """Bay with one skin-shaped door hinged along its outer edge (or the inner one). belly: height of the tile line.
    upright: the bay's outer wall stands straight up, for wheels too wide for walls that close in."""
    out = ship.outside
    mid = q0 < 1e-9 or q1 > 1-1e-9                                    # half of a bay under the keel line; `clamshell` lines the whole of it
    if upright:
        cap = False
        near, far = (q0, q1) if q0+q1 < 1 else (q1, q0)
        ss, n = np.linspace(s0, s1, (9, 5, 3)[detail()]), (6, 3, 2)[detail()]
        def top(s, t):
            a, b = hull.point(s, near, -depth), hull.point(s, far)
            return (a[0]+(b[0]-a[0])*t, a[1], a[2])
        ring = [(s, 0) for s in ss]+[(s1, t) for t in np.linspace(0, 1, n+1)[1:]]+[(s, 1) for s in ss[-2::-1]]+[(s0, t) for t in np.linspace(1, 0, n+1)[1:-1]]
        k, c = len(ring), len(ss)
        v = [hull.point(s, near+(far-near)*t) for s, t in ring]+[top(s, t) for s, t in ring]
        f = [(i, (i+1) % k, k+(i+1) % k, k+i) for i in range(k)]
        m = Mesh().add(v, f if q0+q1 < 1 else [q[::-1] for q in f], DARK)
        f = [(2*i, 2*i+1, 2*i+3, 2*i+2) for i in range(c-1)]
        out.join(m.add([top(s, t) for s in ss for t in (0, 1)], [q[::-1] for q in f] if q0+q1 < 1 else f, DARK))
    elif not mid:
        out.join(hull.jamb(s0, s1, q0, q1, depth, DARK, .12 if furnish.SOFT > 1 else .5))
    n = 2 if detail() else 4
    if cap and not mid:
        out.join(hull.skin(list(np.linspace(s0, s1, n+1)), list(np.linspace(q0, q1, 4)), DARK, None, (), -depth))
    port = q0+q1 > 1
    far = max(q0, q1) if not port else min(q0, q1)
    near = min(q0, q1) if not port else max(q0, q1)
    q = far if outer else near
    piv = hull.point((s0+s1)/2, q)
    part = ship.part(name, piv)
    skin = hull.patch(s0, s1, q0, q1, "paint", uv, thick=thick, inner=COPPER, step=max(.4, (s1-s0)/8) if furnish.SOFT < 2 else max(.12, (s1-s0)/12))
    if belly is not None and detail() == 1 and furnish.SOFT < 1:      # from afar the liner's many hatches do with a plain dark belly
        for i, (ids, mat, *rest) in enumerate(skin.f):
            if mat == "paint" and np.mean([skin.v[k][2] for k in ids]) < belly:
                skin.f[i] = (ids, BELLY_FAR, rest[0], None)
    elif belly is not None:
        tiled(skin, hull, belly)
    if fine() and q1-q0 > .02:                                     # pressed ribs and hinge straps on the inside
        qm = lambda t: q0+(q1-q0)*t
        for sr in np.linspace(s0+.12, s1-.12, max(2, round((s1-s0)/(.35 if furnish.SOFT > 1 else 1.6)))):
            deep = -thick-(.03 if furnish.SOFT < 1 else .008)           # the liner's doors bend more between the points of a rib
            a, b = hull.point(sr, qm(.10), deep), hull.point(sr, qm(.90), deep)
            skin.join(P.tube([a, hull.point(sr, qm(.5), deep), b], min(.018, thick*.4), IVORY, 8))
        for t in (.08, .92):
            skin.join(P.tube([hull.point(v, qm(t), -thick-.008) for v in np.linspace(s0+.06, s1-.06, 7)], min(.014, thick*.35), IVORY, 8))
    part.join(skin.at(*[-c for c in piv]))
    a, b = np.array(hull.point(s1, q)), np.array(hull.point(s0, q))
    sg = -1 if port else 1
    ship.moves(part, group, turn=turn*sg*(-1 if outer else 1), axis=tuple(a-b), start=start, end=end)


def bay_box(ship, hull, s0, s1, half, depth, cap=True, aft=True):
    """Straight-sided lining of a bay that lies across the keel line. half: its width to each side along the skin, in q."""
    k, n = (7, 5, 3)[detail()], (9, 5, 3)[detail()]
    ss, qs = np.linspace(s0, s1, n), np.linspace(-half, half, k)
    top = max(hull.point(s, 0)[2] for s in (s0, s1))+depth
    m = Mesh()
    def wall(low, flip):
        c = len(low)
        m.add([tuple(p) for p in low]+[(p[0], p[1], top) for p in low], [q[::-1] if flip else q for q in [(i, i+1, c+i+1, c+i) for i in range(c-1)]], DARK)
    wall([hull.point(s, half) for s in ss], True)
    wall([hull.point(s, 1-half) for s in ss], False)
    if aft:
        wall([hull.point(s0, q % 1) for q in qs], True)
    wall([hull.point(s1, q % 1) for q in qs], False)
    if cap:
        right, left = ([(*hull.point(s, q % 1)[:2], top) for s in ss] for q in (half, -half))      # it narrows with the hull
        m.add(left+right, [(i, i+1, n+i+1, n+i) for i in range(n-1)], DARK)
    ship.outside.join(m)


def tyre(r, w, hub=IVORY, outer=0):
    """Wheel for a liner's many legs, axle along X: two grooves in the tread, a dished hub with cooling holes on the side people see."""
    q = r*.60
    side = [(q, .40), (q*1.05, .47), (r*.80, .50), (r*.90, .475), (r*.965, .40), (r*.99, .31)]
    tread = [p for z in (.13,) for p in ((r, z+.022), (r-r*.022, z+.014), (r-r*.022, z-.014), (r, z-.022))] if fine() else []
    m = P.lathe([(a, -z*w) for a, z in side+tread]+[(a, z*w) for a, z in (side+tread)[::-1]], "rubber", 48 if fine() else 24)
    dish = [(q*1.07, .455), (q*1.07, .485), (q*.95, .42), (q*.88, .25), (q*.52, .20), (q*.48, .27), (q*.31, .32), (q*.27, .40), (0, .40)]
    face, plain = (P.lathe([(a, z*w) for a, z in dish], hub, n if fine() else n//2) for n in (32, 18))
    if fine():
        for x, y, _ in parts.round_about(q*.70, 8):
            face.join(P.lathe([(q*.13, 0), (q*.12, .008), (q*.095, .003), (0, .003)], [hub, hub, BLACK], 12).at(x, y, w*.236))
        face.join(parts.bolts(parts.round_about(q*.41, 8, w*.285, 22), q*.040, .012, washer=False)).join(P.cyl(q*.16, .012, STEEL, 6).at(z=w*.40))
    m.join(plain if outer < 0 else face).join((plain if outer > 0 else face).moved(np.diag([1.0, 1, -1, 1])))
    return m.turned("y", 90)


def leg(ship, name, pivot, foot, r=.2, w=.14, strut=.05, stow=(0, -1, 0), wheels=1, start=.3, end=1.0):
    """Slim brass leg, drawn standing; swings from its pivot until it lies along `stow`. Its piston, links and brake hose are all there."""
    p, f = np.array(pivot, float), np.array(foot, float)
    ax = np.array([f[0], f[1], f[2]+r])-p                          # to the axle
    L = float(np.linalg.norm(ax))
    part = ship.part(name, pivot)
    tr = w*1.9
    if detail() == 2:
        part.join(P.cyl(strut*1.5, L*.5, BRASS, 8).moved(P.between((0, 0, 0), ax))).join(P.rod(ax*.45, ax, strut, STEEL, 6))
    else:
        down = P.between((0, 0, 0), ax)
        z, q = L*.52, strut
        prof = [(0, -.02), (q*1.5, -.02), (q*1.9, 0), (q*1.9, .05), (q*1.45, .07), (q*1.45, z*.30), (q*1.75, z*.32), (q*1.75, z*.38), (q*1.45, z*.40),
                (q*1.45, z-q*1.4), (q*1.8, z-q*1.2), (q*1.8, z-.012), (q*1.6, z), (q*1.05, z+.004)]
        part.join(P.lathe(prof, [BRASS]*6+[COPPER]*2+[BRASS]*2+[COPPER]*3, 28).moved(down))
        part.join(P.cyl(q, L-z-q*.2, parts.CHROME, 24).at(z=z).moved(down))
        part.join(P.rod((-q*2.6, 0, 0), (q*2.6, 0, 0), q*1.05, STEEL, 18))                       # trunnion
        part.join(P.box(q*2.4, q*2.4, q*2.2, BRASS, q*.3).at(*(ax*(1-q*1.0/L))))                 # fork over the axle
        up = np.array(ax)/L
        fore = np.array((0, 1, 0))-up*up[1]
        fore /= np.linalg.norm(fore)
        a, b = ax*(z-q*.8)/L+fore*q*1.6, ax*(1-q*1.2/L)+fore*q*1.1
        k = (a+b)/2+fore*min(L*.13, q*(4 if furnish.SOFT else 2.3))
        part.join(parts.strap(a, k, q*1.0, q*.7, q*.42, IVORY)).join(parts.strap(b, k, q*1.0, q*.7, q*.42, IVORY)).join(P.rod(k-(q*.6, 0, 0), k+(q*.6, 0, 0), q*.16, STEEL, 10))
        if fine():
            side = np.cross(up, fore)*(-1 if f[0] > 1e-6 else 1)       # the hose runs down the inner side
            c = lambda t, o, e=0: ax*t+side*o+fore*e
            hose = [c(.04, q*1.62), c(.50, q*1.95), c(.62, q*3.0, -q*2.2), c(.80, q*2.8, -q*2), ax+side*q*1.1]
            part.join(P.tube(hose, max(.007, q*.16), HOSE, 8, L*.06))
            for t in (.12, .26, .46):
                part.join(P.box(q*.7, q*.7, q*.35, STEEL, q*.08).moved(chain(P.between((0, 0, 0), ax), T(0, 0, L*t))).at(*(side*q*1.55)))
            part.join(parts.bolts([(q*1.6*math.cos(t), q*1.6*math.sin(t), .05) for t in np.linspace(0, 2*math.pi, 8, endpoint=False)], q*.12, q*.12, STEEL, False).moved(down))
    ends = (tr/2+w/2 if wheels > 1 else w*.62)
    part.join(P.rod(ax-(ends, 0, 0), ax+(ends, 0, 0), strut*.7, STEEL, 12))
    for x in ([0] if wheels == 1 else [-tr/2, tr/2]):
        if detail() < 2:
            part.join((parts.wheel if furnish.SOFT else tyre)(r, w, IVORY, 0 if wheels == 1 and furnish.SOFT > 1 else int(np.sign(x)) or (1 if f[0] >= 0 else -1)).at(ax[0]+x, ax[1], ax[2]))
        else:
            part.join(P.wheel(r, w, IVORY).at(ax[0]+x, ax[1], ax[2]))
    d1, d2 = ax/L, np.array(stow, float)/np.linalg.norm(stow)
    axis = np.cross(d2, d1)
    ship.moves(part, "gear", turn=math.degrees(math.acos(np.clip(d1@d2, -1, 1))), axis=tuple(axis), rest=1, start=start, end=end)
    ship.foot(name, tuple(foot))


def lift_engine(ship, hull, i, x, y, z, r, uv, pad=1.25, sink=.05, length=None):
    """Lift rocket behind a flush cover in the belly. z: where the flight model puts it. The belly slopes here and the rooms
    start right behind it, so the bell lies square to the skin and its jet is bent half way to straight down. Returns the hole."""
    s = y+hull.o
    a = hull.q_at(s, hull.params(s)[1]+.001)
    qs = np.linspace(0, .25, 400)
    q = min(qs, key=lambda v: abs(hull.point(s, v)[0]-abs(x)))
    dq = r*pad/hull.perimeter(s)
    q0, q1 = max(a, q-dq), q+dq
    if x < 0:
        q0, q1 = 1-q1, 1-q0
    p = np.array(hull.point(s, (q0+q1)/2))                          # its lip just behind the cover
    n = np.array(hull.point(s, (q0+q1)/2, 1.0))-p
    mouth = p-n*(sink+.02)
    ship.outside.join(nozzle(r, length or r*1.5, 32).moved(P.between(mouth, p-n)))
    way = n/np.linalg.norm(n)+(0, 0, -1)
    ship.engine(f"engine_lift_{i}", tuple(mouth), tuple(way/np.linalg.norm(way)), r, "lift")
    return s-r*pad, s+r*pad, q0, q1


def box_in(ship, hull, hole, depth, mat="walnut"):
    """Keeps the rooms out of a shallow bay in the belly: takes away what reaches into it, and shows its back as a low box indoors."""
    s0, s1, q0, q1 = hole
    sm, qm = (s0+s1)/2, (q0+q1)/2
    mid, e = np.array(hull.point(sm, qm)), .006
    n = np.array(hull.point(sm, qm, 1.0))-mid
    n /= np.linalg.norm(n)
    flat = np.array(hull.point(sm, q1))-hull.point(sm, q0)
    flat /= np.linalg.norm(flat)
    inner = [np.array(hull.point(s, q, -depth)) for s in (s0, sm, s1) for q in (q0, qm, q1)]
    planes = [((0, 1, 0), s0-hull.o-e), ((0, -1, 0), -(s1-hull.o)-e), (tuple(n), min(float(n@c) for c in inner)-e),
              (tuple(flat), float(flat@hull.point(sm, q0))-e), (tuple(-flat), -float(flat@hull.point(sm, q1))-e)]
    m = ship.inside
    for old in {f[1] for f in m.f}:
        parts.cut(m, "gone", *planes, only=old)
    m.f = [f for f in m.f if f[1] != "gone"]
    k = 4
    back = hull.skin(list(np.linspace(s0-e, s1+e, k)), list(np.linspace(q0, q1, k)), mat, None, (), -depth-e).flipped()
    m.join(back).join(hull.jamb(s0-e, s1+e, q0, q1, depth+e, mat).flipped())


def nozzle(r, length, n=48, throat=.32):
    """Brass bell pointing down -Z, mouth at z = 0: rolled copper lip, hoops, coolant pipes between two ring mains, an injector plate at the throat."""
    k = (14, 6, 3)[detail()]
    pr = [(r*(throat+(1-throat)*(1-t)**.62), length*t) for t in 1-np.linspace(1, 0, k)**1.25]
    at = lambda t: float(np.interp(length*t, [q for _, q in pr], [a for a, _ in pr]))
    m = lathe(pr, BRASS, n)
    m.join(lathe([(q*.972, z+.002) for q, z in pr], "throat", n).flipped())
    if detail() == 2:
        return m.join(cyl(r*throat, .02, "throat", n).at(z=length))
    e = r*.045
    m.join(lathe([(r*.985+e*math.cos(t), e*.55+e*math.sin(t)) for t in np.linspace(-math.pi, math.pi, 11 if fine() else 5)], COPPER, n))
    c = r*.034
    deep = length > r                                                # on a shallow bell what is outside would come through the wall
    for t in (.14, .90) if deep else (.14,):                         # ring mains
        q = at(t)+c*1.2
        m.join(lathe([(q+c*1.5*math.cos(a), length*t+c*1.5*math.sin(a)) for a in np.linspace(-math.pi, math.pi, 11 if fine() else 5)], COPPER, n))
    for t in np.linspace(.26, .78, 5) if deep else ():
        w = r*.016
        m.join(lathe([(at(t)-.002, length*t-w), (at(t)+w*1.5, length*t-w*.6), (at(t)+w*1.5, length*t+w*.6), (at(t)-.002, length*t+w)], STEEL, n))
    if fine() and furnish.SOFT > 1:
        for t in (.30, .62):
            z, q = length*t, at(t)
            m.join(lathe([(q*.972, z-r*.026), (q*.955, z-r*.013), (q*.955, z+r*.013), (q*.965, z+r*.03)], "throat", n).flipped())
        for a in range(8 if deep else 0):
            m.join(tube([(at(t)+c*1.7, 0, length*t) for t in (.14, .30, .46, .62, .76, .90)], c, COPPER, 8).turned("z", 45*a+15))
        for q, k in ((.30, 6), (.58, 12), (.82, 18)):
            for x, y, _ in parts.round_about(r*throat*q, k):
                m.join(cyl(r*.026, r*.03, BRASS, 6).at(x, y, length-r*.034))
    m.join(lathe([(0, length), (r*throat*.99, length)], "throat", 36).flipped())
    return m.join(cyl(r*throat*(1.5 if deep else 1), length*.28, BRASS, 28, r2=r*throat*(1.1 if deep else 1)).at(z=length+.004))


def main_engine(ship, i, x, y, z, r, length, thrust=1.0):
    """One brass rocket nozzle with copper lip and pipes, mouth at y."""
    ship.outside.join(nozzle(r, length, 72).moved(chain(T(x, y, z), rot("x", -90))))
    ship.engine(f"engine_main_{i}", (x, y, z), (0, -1, 0), r, "main", thrust)


def jets(ship, hull, spots, r=.05):
    """Small thrusters: spots are (name, s, q). Four nozzles on a brass plate that lies on the skin, square to it."""
    for name, s, q in spots:
        p = np.array(hull.point(s, q))
        along, round_ = (np.subtract(hull.point(s+a, q+b), hull.point(s-a, q-b)) for a, b in ((.05, 0), (0, .002)))
        n = np.cross(round_, along)                                  # the hull narrows to its ends: square to the section is not square to the skin
        n *= np.sign(n @ np.subtract(hull.point(s, q, 1.0), p))/np.linalg.norm(n)
        R = r*3.3
        m = P.lathe([(R, -R*.35), (R, .006), (R*.94, .012), (0, .012)], BRASS, 32 if furnish.SOFT else 24)
        if fine() or detail() == 1 and furnish.SOFT:
            for k in range(4):
                a = math.pi/4+k*math.pi/2
                c = T(r*1.55*math.cos(a), r*1.55*math.sin(a), 0)
                m.join(P.lathe([(r*1.16, .012), (r*1.16, .012+r*.25), (r*1.02, .012+r*.34), (r*.96, .012+r*.25)], COPPER, 20 if furnish.SOFT else 12), c)
                m.join(P.lathe([(r*.98, .012+r*.30), (r*.55, .0145), (0, .0142)], ["throat", BLACK], 20 if furnish.SOFT else 12), c)
        if fine():
            m.join(parts.bolts([(R*.84*math.cos(t), R*.84*math.sin(t), .012) for t in np.linspace(0, 2*math.pi, 12 if furnish.SOFT else 6, endpoint=False)], R*.035, R*.02, STEEL, False))
        ship.outside.join(m.moved(P.between(p, p+n)))
        ship.engine(f"engine_small_{name}", tuple(p), tuple(n), r*2, "small")


def nav(ship, name, p, n, mat, color, r=.05):
    ship.outside.join(P.nav_light(mat, r).moved(P.between(p, np.add(p, n))))
    ship.lamp(name, tuple(np.add(p, np.multiply(n, .1))), color, .6, 8, "nav")


# ---------------------------------------------------------------- the way in
KNEE = .235                                                       # the lower flight folds over the upper one with both pairs of rails between them


def airstair(ship, hull, name, s0, s1, z0, z1, room, uv, sections=1, width_in=.12, seconds=4, slope=40, inset=.14, belly=None, belt=None, line=.016):
    """Side door whose inside is a stair. It drops outwards; a second flight folds out of the first, and rails swing up beside both.
    Returns the hole to cut in the skin."""
    q0, q1 = hull.q_at((s0+s1)/2, z0), hull.q_at((s0+s1)/2, z1)
    hole = (s0, s1, q0, q1)
    ship.outside.join(hull.jamb(*hole, inset, BRASS, .1))
    hinge, tip = np.array(hull.point((s0+s1)/2, q0)), np.array(hull.point((s0+s1)/2, q1))
    drop = hinge[2]-ship.data["ground"]
    leaf = np.linalg.norm(tip-hinge)
    if sections == 1:
        a = math.degrees(math.asin(min(.9, (drop-.05)/leaf)))
        lens = [leaf]
    else:
        a = slope
        total = (drop-.05)/math.sin(math.radians(a))
        lens = [leaf, total-leaf]
    v = tip-hinge
    turn = 90+a-math.degrees(math.atan2(v[0], v[2]))
    w = s1-s0-.1
    dirn = np.array((math.cos(math.radians(a)), 0, -math.sin(math.radians(a))))
    def flight(l, first):
        """Treads between two brass strings, in the lowered pose, from the hinge outwards."""
        m = Mesh()
        rise = l*math.sin(math.radians(a))
        n = max(2, round(rise/.20))
        go = l*math.cos(math.radians(a))/n
        for k in range(n):
            c = dirn*l*(k+.55)/n
            deep = min(.29, go+.05)
            m.join(P.box(deep, w-.12, .030, "walnut", .008, (c[0], 0, c[2]+.105)))
            if fine():
                m.join(P.box(.024, w-.12, .036, BRASS, .008, (c[0]+deep/2+.004, 0, c[2]+.104)))
                for g in (-.055, -.02, .015):                      # grip strips let into the tread
                    m.join(P.box(.012, w-.22, .004, HOSE, .001, (c[0]+g+.02, 0, c[2]+.121)))
                for s in (-1, 1):
                    m.join(P.box(deep*.72, .02, .05, BRASS, .004, (c[0], s*(w/2-.065), c[2]+.070)))
        tilt = rot("y", a)
        for s in (-1, 1):                                          # strings: deep brass sections with a walnut face
            m.join(P.box(l-.05, .034, .13, BRASS, .008, (l/2, 0, 0)).moved(tilt).at(0, s*(w/2-.035), .070))
            m.join(P.box(l-.10, .008, .07, "walnut", .002, (l/2, 0, 0)).moved(tilt).at(0, s*(w/2-.014), .070))
        return m

    def hand(l, i, own, base, parent, begin):
        """Rails on one flight. They lie flat on the treads until the stair is down."""
        if detail() == 2:
            return
        for s, n in ((-1, "aft"), (1, "fore")):
            up_ = .148 if s > 0 else .205                                 # the aft rail folds down on top of the other
            foot = np.array((0, s*(w/2-.035), up_))
            m = Mesh()
            hi = min(.86, w-.10)+.148-up_
            t0 = (hi*math.sin(math.radians(a))+.26)/l                  # folded, a post's head lies this much nearer the hinge
            posts = [t0, (t0+.92)/2, .92] if l > 1.6 else [t0, .90]
            for t in posts:
                c = dirn*l*t
                m.join(P.rod(c, c+(0, 0, hi), .013, BRASS, 10))
                m.join(P.cyl(.012, .05 if s > 0 else .08, BRASS, 10).at(c[0], c[1], c[2]-(.05 if s > 0 else .08)))
            pts = [dirn*(l*posts[0]-.08)+(0, 0, hi+.01), dirn*l*posts[0]+(0, 0, hi), dirn*l*posts[-1]+(0, 0, hi), dirn*(l*posts[-1]+(.34 if sections > 1 and i == 1 else .10))+(0, 0, hi-.01)]
            m.join(P.tube(pts, .018, "walnut", 12, .05))
            for e, d in ((pts[0], pts[1]), (pts[-1], pts[-2])):
                m.join(P.lathe([(.019, 0), (.021, .008), (.012, .024), (0, .026)], BRASS, 14).moved(P.between(e, 2*np.array(e)-d)))
            for h in (.38, .68):                                    # slack cords between the posts
                sag = [dirn*l*(posts[0]+(posts[-1]-posts[0])*t)+(0, 0, hi*h-.03*math.sin(math.pi*((t*(len(posts)-1)) % 1))) for t in np.linspace(0, 1, 13)]
                m.join(P.tube(sag, .008, CORD, 8))
            at = np.array(own)+(back @ np.r_[foot+base, 1])[:3]
            rail_ = ship.part(f"{name}_rail_{n}{i}", tuple(at), parent=parent)
            rail_.join(m.moved(back))
            along = (back @ np.r_[dirn, 1])[:3]
            ship.moves(rail_, name, turn=-s*90, axis=tuple(along), rest=1, start=begin+(.5*(1-begin) if s > 0 else 0), end=1.0)      # the upper one rises first
    back = rot("y", -turn)
    part = ship.part(name, tuple(hinge))
    skin = hull.patch(*hole, "paint", uv, thick=.05, inner=IVORY, step=.10 if fine() else .16)
    if belly is not None:
        tiled(skin, hull, belly)
    if belt is not None and detail() < 2:
        for z, h, c in ((belt, line, GILT), (belt-line*2.6, line*.42, COPPER)):
            skin.join(strip(hull, list(np.linspace(s0+.012, s1-.012, 8)), lambda s: hull.q_at(s, z-h/2), lambda s: hull.q_at(s, z+h/2), 1, c, None, .003))
    part.join(skin.at(*-hinge))
    part.join(flight(lens[0], True).moved(back))
    ship.moves(part, name, turn=turn, axis="y", end=.9 if sections == 1 else .55)
    hand(lens[0], 1, hinge, np.zeros(3), name, .9 if sections == 1 else .92)
    if sections > 1:
        knee = dirn*lens[0]+np.array((0, 0, KNEE))
        kb = (back @ np.r_[knee, 1])[:3]
        low = ship.part(name+"_lower", tuple(hinge+kb), parent=name)
        low.join(flight(lens[1], False).moved(T(0, 0, -KNEE)).moved(back))
        ship.moves(low, name, turn=180, axis="y", rest=1, start=.55, end=.92)
        hand(lens[1], 2, hinge+kb, np.array((0, 0, -KNEE)), name+"_lower", .92)
    if fine():                                                     # worn brass sill
        ship.inside.join(P.box(inset+.10, s1-s0-.02, .012, BRASS, .004, (hinge[0]-(inset+.10)/2-.01, (s0+s1)/2-hull.o, z0+.007)))
    y = (s0+s1)/2-hull.o
    ship.door(name, (hinge[0], y, z0), (round(s1-s0-.02, 3), round(z1-z0, 3)), (room, "outside"), airtight=True, seconds=seconds)
    ship.solid((hinge[0]-.05, y, (z0+z1)/2), (.14, s1-s0, z1-z0), door=name)
    L = sum(lens)
    mid = hinge+dirn*L/2
    nrm = np.array((math.sin(math.radians(a)), 0, math.cos(math.radians(a))))
    c = mid-nrm*.05+np.array((0, 0, .06))
    ship.solid(tuple(c), (L+.1, w, .1), rot("y", a), "ramp", name, "open")
    ship.solid((hinge[0]-.12, y, z0-.06), (.5, s1-s0, .12), kind="floor")
    ship.entry(name.replace("door_", ""), (hinge[0]+dirn[0]*L+.7, y, ship.data["ground"]), name)
    return hole


# ---------------------------------------------------------------- rooms
def _levels(hull, z0, z1, dado, holes, doors):
    fl = [("z", z0), ("z", z1)]+([("z", dado)] if dado else [])
    qs = sorted({round(q, 6) for h in list(holes) for q in h[2:]}|{round(d[3], 6) for d in doors})
    return fl+[("q", q) for q in qs]


def walls(ship, hull, s0, s1, z0, z1, inset, holes=(), doors=(), dado=None, low="walnut", high=CREAM, sides=(1, -1), step=None, marks=()):
    """Side walls that follow the hull. holes: windows on both sides. doors: (s0, s1, q0, q1) on the starboard side."""
    ins = ship.inside
    mid, step = (s0+s1)/2, step or (.7 if furnish.SOFT else 1.6)
    at = lambda lv, s: .5 if lv == ("z", z1) and s in marks else wall_q(hull, s, lv[1], inset) if lv[0] == "z" else lv[1]      # marks: where the ceiling ends in the slope
    for side in sides:
        port = side < 0
        dd = doors if not port else ()
        lv = [v for v in _levels(hull, z0, z1, dado, holes, dd)]
        qa, qb = at(("z", z0), mid), at(("z", z1), mid)
        lv = sorted((v for v in lv if qa-1e-6 <= at(v, mid) <= qb+1e-6), key=lambda v: at(v, mid))
        ss = hull.lines(step, [e for h in list(holes)+list(dd) for e in h[:2]]+list(marks), s0, s1)
        cut_q = at(("z", dado), mid) if dado else (min(h[2] for h in holes) if holes else None)
        for a, b in zip(lv, lv[1:]):
            m = (at(a, mid)+at(b, mid))/2
            mat = low if cut_q is None or m < cut_q else high
            n = max(1, round((at(b, mid)-at(a, mid))*hull.perimeter(mid)/min(.45, max(.16, hull.perimeter(mid)/50))))
            run = []
            def flush():
                if len(run) > 1:
                    ins.join(strip(hull, run, lambda s: at(a, s), lambda s: max(at(a, s), at(b, s)), n, mat, None, -inset, port, True))
            for p, q in zip(ss, ss[1:]):
                c = (p+q)/2
                shut = any(h[0]-1e-6 < c < h[1]+1e-6 and h[2]-1e-6 < m < h[3]+1e-6 for h in holes) or \
                    any(h[0]-1e-6 < c < h[1]+1e-6 and m < h[3]+1e-6 for h in dd)
                if shut:
                    flush()
                    run = []
                else:
                    run = run or [p]
                    run.append(q)
            flush()
        if fine() and high != low and cut_q is not None:
            spans, x = [], s0
            for h in sorted(dd):
                spans.append((x, h[0]))
                x = h[1]
            for p, q in spans+[(x, s1)]:
                if q-p > .2 and not holes:
                    pts = [hull.point(s, (lambda v: 1-v if port else v)(at(("z", dado), s)), -inset-.012) for s in np.linspace(p, q, max(2, round((q-p)*2)))]
                    ins.join(tube(pts, .018, BRASS, 8))


def cove(ship, hull, s0, s1, z, inset, sides=(1, -1), mat="lightwarm"):
    """Thin line of light under the edge of the ceiling, on a walnut moulding."""
    if not fine():
        return
    n = max(2, round((s1-s0)/max(.35, hull.s1/90)))
    ss = np.linspace(s0+.02, s1-.02, n+1)
    for side in sides:
        prof = [(-.02, -.14), (.06, -.125), (.075, -.105), (.075, -.085), (.095, -.050), (.12, -.045), (.125, -.002)]
        rows = [[(side*(wall_x(hull, s, z-.10, inset)-o), s-hull.o, z+d) for o, d in prof] for s in ss]
        k = len(prof)
        for j in range(k-1):
            f = [(2*i, 2*i+1, 2*i+3, 2*i+2) for i in range(n)]
            ship.inside.add([p for r in rows for p in r[j:j+2]], f if side > 0 else [q[::-1] for q in f], mat if j == 3 else "walnut", smooth=True)
        for s, e in ((ss[0], -1), (ss[-1], 1)) if furnish.SOFT else ():      # end blocks
            v = [(side*(wall_x(hull, s, z-.10, inset)-o), s-hull.o+e*.004, z+d) for q, d in prof for o in (-.03, q+.006)]
            f = [(2*j, 2*j+1, 2*j+3, 2*j+2) for j in range(k-1)]
            ship.inside.add(v, f if side*e < 0 else [q[::-1] for q in f], "walnut", smooth=False)


def skirting(ship, runs, z, h=.10):
    """Moulded board along the foot of a wall. runs: lists of (x, y, inwards x, inwards y)."""
    if not fine():
        return
    prof = [(.018, 0), (.018, h*.72), (.012, h*.82), (.012, h*.92), (.0, h)]
    for run in runs:
        v = [(x+a*o, y+b*o, z+d) for x, y, a, b in run for o, d in prof]
        k, n = len(prof), len(run)
        f = [(i*k+j, i*k+j+1, (i+1)*k+j+1, (i+1)*k+j) for i in range(n-1) for j in range(k-1)]
        (x0, y0, a, b), (x1, y1, *_) = run[0], run[-1]
        if (x1-x0)*b-(y1-y0)*a <= 0:                                # so that it faces the room
            f = [q[::-1] for q in f]
        ship.inside.add(v, f, "walnut", smooth=False)


def wall_skirting(ship, hull, s0, s1, z, inset, doors=(), sides=(1, -1)):
    for side in sides:
        e = [s0]+[v for c in sorted(d[:2] for d in doors) for v in c]+[s1] if side > 0 else [s0, s1]
        runs = []
        for a, b in zip(e[::2], e[1::2]):
            if b-a > .05:
                runs.append([(side*wall_x(hull, s, z+.05, inset), s-hull.o, -side, 0) for s in np.linspace(a, b, max(2, round((b-a)/max(.35, hull.s1/90))))])
        skirting(ship, runs, z)


def side_solids(ship, hull, s0, s1, z0, z1, inset, doors=(), sides=(1, -1), piece=2.0):
    for side in sides:
        cuts = sorted(d[:2] for d in doors) if side > 0 else []
        e = [s0]+[v for c in cuts for v in c]+[s1]
        for a, b in zip(e[::2], e[1::2]):
            if b-a < .02:
                continue
            n = max(1, round((b-a)/piece))
            for i in range(n):
                p, q = a+(b-a)*i/n, a+(b-a)*(i+1)/n
                mid = min(z1, z0+.9)
                for lo, hi in ((z0, mid), (mid, z1)):
                    w = min(hull.half_width(s, z, inset) for s in (p, q) for z in (lo+.02, min(hi, z0+1.75)))
                    if hi-lo > .02:
                        ship.solid((side*(max(.02, w)+.15), (p+q)/2-hull.o, (lo+hi)/2), (.3, q-p, hi-lo))


def salon(ship, hull, name, label, s0, s1, z0, z1, deck, holes=(), doors=(), inset=.14, floor="parquet", ceil=None, dado=None,
          low="walnut", high=CREAM, light=True, floor_hole=None, ceil_hole=None, sides=(1, -1), beams=True, xs=None, record=True, wide=None):
    """A room the full width of the hull. holes are windows; doors are openings to the outside, starboard.
    wide: half width to tell the game, where the walls lean in so far that the corners of a box would be outside."""
    ins = ship.inside
    ins.join(rooms.floor(hull, s0, s1, z0, inset-.03, floor, True, floor_hole, xs=xs))
    roofed = [s for s in np.linspace(s0, s1, 161) if wall_q(hull, s, z1, inset) < .4999]      # ends may taper below the ceiling
    c0, c1 = (roofed[0], roofed[-1]) if roofed else (s0, s0)
    if ceil != "skip" and c1 > c0:
        ins.join(rooms.floor(hull, c0, c1, z1, inset-.03, ceil or pal(IVORY_C, .7), False, ceil_hole, xs=xs))
    walls(ship, hull, s0, s1, z0, z1, inset, holes, doors, dado, low, high, sides, marks=[c for c in (c0, c1) if s0+.01 < c < s1-.01])
    wall_skirting(ship, hull, s0, s1, z0, inset, doors, sides)
    if light and c1-c0 > .3:
        cove(ship, hull, c0, c1, z1, inset, sides)
    if beams and fine():
        n = max(1, round((s1-s0)/2.4))
        for i in range(1, n):
            s = s0+(s1-s0)*i/n
            if not c0 < s < c1:
                continue
            if ceil_hole and ceil_hole[0]-.1 < s < ceil_hole[1]+.1:
                continue
            w = wall_x(hull, s, z1-.05, inset)-.10
            lo, hi = xs or (-w, w)
            ins.join(box(min(w, hi)-max(-w, lo), .07, .045, "walnut", .008, ((min(w, hi)+max(-w, lo))/2, s-hull.o, z1-.022)))
    w = min(max(.05, hull.half_width(s, z0+.3, inset)) for s in (s0, (s0+s1)/2, s1))
    if hull.s1 > 30:                                                    # as wide as the room gets, so that the game finds every way to see into it
        w = max(hull.half_width(s, z, inset) for s in np.linspace(s0, s1, 5) for z in np.linspace(z0, z1, 6))
    w = wide or w
    lo, hi = xs or (-w, w)
    if record:
        ship.room(name, label, (max(lo, -w), s0-hull.o, z0), (min(hi, w), s1-hull.o, z1+(.02 if ceil_hole else 0)), deck)
    W = max(hull.half_width(s, z0, 0) for s in (s0, s1, (s0+s1)/2))      # no wider, or it is a ledge over the airstair
    a, b = xs or (-W, W)
    rooms.sheet(ship, (max(a, -W), s0-hull.o), (min(b, W), s1-hull.o), z0-.06, .12, "floor", rooms._rect(hull, floor_hole))
    side_solids(ship, hull, s0, s1, z0, z1, inset, doors, sides)


def door_leaf(w, h):
    """Walnut door with a real round port, moulded panels and flush brass pulls, so it slides into its wall. Centred on X, on z = 0."""
    t, zp, r = .046, h*.76, min(.15, w*.18)
    ring = lambda q, n=40 if furnish.SOFT > 1 else 24 if furnish.SOFT else 16: [(q*math.cos(a), zp+q*math.sin(a)) for a in np.linspace(0, 2*math.pi, n, endpoint=False)]
    if not fine():
        return box(w, t, h, "walnut", 0, (0, 0, h/2))
    m = Mesh()
    out = [(-w/2, 0), (w/2, 0), (w/2, h), (-w/2, h)]
    face = P.sheet(out, [ring(r)], t/2, "walnut").moved(chain(rot("z", 180), rot("x", 90)))            # onto +Y
    m.join(face).join(face.turned("z", 180))
    m.add([(x, y, z) for x, z in out for y in (-t/2, t/2)], [(0, 2, 3, 1), (2, 4, 5, 3), (4, 6, 7, 5), (6, 0, 1, 7)], "walnut")
    rim = [(r*.86, -.030), (r*1.16, -.030), (r*1.20, -.024), (r*1.20, .024), (r*1.16, .030), (r*.86, .030), (r*.82, .024), (r*.82, -.024), (r*.86, -.030)]
    hoop = lathe(rim, BRASS, 40) if furnish.SOFT else furnish.spin([rim[k] for k in (2, 3, 5, 0, 2)], [BRASS]*4, 16)
    m.join(hoop.turned("x", 90).at(0, 0, zp))
    m.join(cyl(r*.83, .004, "glass", 32).turned("x", 90).at(0, .002, zp))
    for s in (-1, 1):
        g = Mesh()
        g.join(raised(w*.72, h*.40, "walnut", None, .006).at(0, h*.27, 0)).join(raised(w*.72, h*.075, "walnut", None, .006).at(0, h*.535, 0))
        pull = P.rounded(.045, .20, .022, 6 if furnish.SOFT > 1 else 2)                        # dished pull, let into the edge stile
        g.join(P.ring(P.rounded(.060, .215, .029, 6 if furnish.SOFT > 1 else 2), pull, 0, .005, BRASS).at(w*.43, h*.47, 0)).join(P.slab(pull, .0, .002, DARK).at(w*.43, h*.47, 0))
        g.join(box(w*.98, .035, .004, BRASS, .001, (0, .022, .002)))
        for a in range(8) if furnish.SOFT > 1 else ():
            g.join(cyl(.005, .003, STEEL, 6).at(r*1.01*math.cos(a*.785+.4), zp+r*1.01*math.sin(a*.785+.4), .030-t/2))
        m.join((g if s > 0 else g.mirrored()).moved(chain(T(0, t/2, 0), rot("z", 180), rot("x", 90))).turned("z", 0 if s > 0 else 180))
    return m


def divider(ship, hull, at, z0, z1, doors=(), along=False, span=None, inset=.12, mats=("walnut", "walnut"), thick=.1, solid=True, dado=None, skirt=True):
    """Wall across the ship at s = at, or lengthwise at x = at over span (s0, s1) when along.
    dado: walnut only up to this height, cream above.
    doors: dicts with name, u (x, or s when along), w, h, joins and optional leaf, slide, airtight."""
    ins = ship.inside
    o = hull.o
    zs = sorted({round(float(z), 4) for z in list(np.linspace(z0, z1, 7 if along else 25))+[z0+d["h"] for d in doors]+([z0+dado] if dado else [])})
    if along:
        ext = lambda z: (span[0], span[1])
        p3 = lambda u, z, k: (at+k*thick/2, u-o, z)
    else:
        lim = span or (-99, 99)
        ext = lambda z: (max(lim[0], -wall_x(hull, at, z, inset-.035)), min(lim[1], wall_x(hull, at, z, inset-.035)))
        p3 = lambda u, z, k: (u, at-o+k*thick/2, z)
    for k, mat in ((-1, mats[0]), (1, mats[1])):
        m = Mesh()
        for a, b in zip(zs, zs[1:]):
            (l0, r0), (l1, r1) = ext(a), ext(b)
            cuts, x0, x1 = [], l0, l1
            for d in sorted(doors, key=lambda d: d["u"]):
                if (a+b)/2 < z0+d["h"]:
                    e = d["u"]-d["w"]/2
                    cuts.append((x0, e, x1, e))
                    x0 = x1 = d["u"]+d["w"]/2
            cuts.append((x0, r0, x1, r1))
            for c0, c1, c2, c3 in cuts:
                if max(c1-c0, c3-c2) > .005:
                    f = (0, 1, 2, 3) if (k > 0) == along else (3, 2, 1, 0)
                    if not along:
                        f = (3, 2, 1, 0) if k > 0 else (0, 1, 2, 3)
                    m.add([p3(c0, a, k), p3(c1, a, k), p3(c3, b, k), p3(c2, b, k)], [f], CREAM if dado and a >= z0+dado-1e-6 else mat)
        ins.join(m)
        gaps = [(d["u"]-d["w"]/2-.06, d["u"]+d["w"]/2+.06) for d in sorted(doors, key=lambda d: d["u"])]
        (l0, r0) = ext(z0+.05)
        cuts = [l0+(0 if along else .035)]+[v for g in gaps for v in g]+[r0-(0 if along else .035)]
        skirting(ship, [] if not skirt else [[(*p3(a, z0, k)[:2], *((k, 0) if along else (0, k))), (*p3(b, z0, k)[:2], *((k, 0) if along else (0, k)))] for a, b in zip(cuts[::2], cuts[1::2]) if b-a > .04], z0)
        if dado:
            zd = z0+dado
            l0, r0 = ext(zd)
            cuts = [l0]+[v for g in gaps for v in g]+[r0]
            for a, b in zip(cuts[::2], cuts[1::2]):
                if b-a > .06 and fine():
                    ins.join(rod(tuple(np.add(p3(a, zd, k), (k*.012, 0, 0) if along else (0, k*.012, 0))), tuple(np.add(p3(b, zd, k), (k*.012, 0, 0) if along else (0, k*.012, 0))), .018, BRASS, 8))
    lo = min(ext(z)[0] for z in zs) if not along else span[0]
    hi = max(ext(z)[1] for z in zs) if not along else span[1]
    size = (lambda du, dz: (thick, du, dz)) if along else (lambda du, dz: (du, thick, dz))
    x = lo
    for d in sorted(doors, key=lambda d: d["u"]):
        a, b, top = d["u"]-d["w"]/2, d["u"]+d["w"]/2, z0+d["h"]
        if solid and a-x > .02:
            ship.solid(p3((x+a)/2, (z0+z1)/2, 0), size(a-x, z1-z0))
        if z1-top > .03:
            ship.solid(p3(d["u"], (top+z1)/2, 0), size(d["w"], z1-top))
        ship.solid(p3(d["u"], z0-.06, 0), (.5, d["w"]+.2, .12) if along else (d["w"]+.2, .5, .12), kind="floor")
        x = b
        bar, brass = min(.06, max(.015, (z1-top)*.9)), BRASS if d.get("leaf", True) else "walnut"
        if furnish.SOFT < 1:
            fr = box(d["w"], thick+.05, bar, brass, 0, (0, 0, d["h"]+bar/2))
            for e in (-1, 1):
                fr.join(box(bar, thick+.05, d["h"]+bar, brass, 0, (e*(d["w"]+bar)/2, 0, (d["h"]+bar)/2)))
        else:
            fr = P.door_frame(d["w"], d["h"], thick+.05, brass, bar)
        pos = p3(d["u"], z0, 0)
        turn = (lambda m: m.turned("z", 90)) if along else (lambda m: m)
        ins.join(turn(fr).at(*pos))
        if d.get("leaf", True):
            two = d.get("two")                                          # a pair of leaves where the wall is too short for one
            for e in (-1, 1) if two else (0,):
                part = ship.part(d["name"]+("_b" if e > 0 else ""), pos, where="inside")
                part.join(turn(door_leaf(d["w"]/(2 if two else 1)+(.012 if two else .024), d["h"]+.012).at(e*(d["w"]/4+.006), 0, 0)))
                ship.moves(part, d["name"], slide=e*(d["w"]/2+.01) if two else d.get("slide", 1)*(d["w"]+.02), axis="y" if along else "x")
            ship.door(d["name"], pos, (d["w"], d["h"]), d["joins"], d.get("airtight", False))
            ship.solid(p3(d["u"], z0+d["h"]/2, 0), size(d["w"], d["h"]), door=d["name"])
    if solid and hi-x > .02:
        ship.solid(p3((x+hi)/2, (z0+z1)/2, 0), size(hi-x, z1-z0))


# ---------------------------------------------------------------- putting furniture in rooms (the furniture is in furnish.py)
def put(ship, mesh, x, y, z, turn=0, solid=None, part=None):
    """Place furniture inside. solid: (width, depth, height) of the box people bump into, before turning."""
    (part or ship.inside).join(mesh.moved(chain(T(x, y, z), rot("z", turn))))
    if solid:
        ship.solid((x, y, z+solid[2]/2), solid, rot("z", turn) if turn % 180 else None, "furniture")


def curtains(ship, hull, wins, z0, h, inset, w=.2, sides=(1, -1), ends=(True, True)):
    """Curtains down a row of windows: one brass rail on brackets along each side, a ring at every fold."""
    if not fine() or not wins:
        return
    zr = z0+h+.045
    x_at = lambda s: wall_x(hull, s, zr, inset)-.075
    a, b = wins[0][0]-w*1.15, wins[-1][1]+w*1.15
    n = max(2, round((b-a)/max(.3, hull.s1/90)))
    rich_ = furnish.SOFT > 1
    for side in sides:
        pole = [(side*x_at(s), s-hull.o, zr) for s in np.linspace(a, b, n+1)]
        ship.inside.join(tube(pole, .011 if rich_ else .018, BRASS, 10))
        for e, d in ((pole[0], pole[1]), (pole[-1], pole[-2])):
            ship.inside.join(lathe([(.014, -.01), (.020, 0), (.010, .012), (.024, .035), (.018, .055), (0, .064)], BRASS, 12).moved(P.between(e, 2*np.array(e)-d)))
        spots = [e for e, on in zip((wins[0][0]-w*.62, wins[-1][1]+w*.62), ends) if on]
        for u, v in zip(wins, wins[1:]):                             # one in a narrow gap, else one each side of it
            spots += [(u[1]+v[0])/2] if v[0]-u[1] < 2.3*w or furnish.SOFT < 2 else [u[1]+w*.62, v[0]-w*.62]
        for m in sorted([(u[1]+v[0])/2 for u, v in zip(wins, wins[1:])]+[a+.02, b-.02]):         # brackets
            x = x_at(m)
            ship.inside.join(rod((side*x, m-hull.o, zr), (side*(x+.080), m-hull.o, zr+.012), .007, BRASS, 8)).join(foot(.010, BRASS).turned("y", -90*side).at(side*(x+.075), m-hull.o, zr+.012))
        for i, s in enumerate(spots):
            m = curtain(h, w, back=rich_)
            lean = max(0.0, wall_x(hull, s, z0+.385*h, inset)-.085-x_at(s))      # caught back against a wall that bellies outwards
            m.v = [(p[0], p[1]-lean*min(1, max(0, (1-p[2]/h)/.615)), p[2]) for p in m.v]
            m = m.moved(chain(T(side*x_at(s), s-hull.o, z0), rot("z", 90*side)))
            if furnish.SOFT < 1:                                        # a heading band over the rail
                m.join(box(.05, w+.02, .075, VELVET, 0, (side*x_at(s), s-hull.o, zr-.012)))
            for k in range(3 if rich_ else 2 if furnish.SOFT else 0):
                y = s-hull.o+w*((k+.5)/(3 if rich_ else 2)-.5)
                r = .019 if rich_ else .028 if furnish.SOFT else .036
                m.join(tube([(side*x_at(s)+r*math.cos(t), y, zr-.010+r*math.sin(t)) for t in np.linspace(0, 2*math.pi, 9 if rich_ else 7 if furnish.SOFT else 5)], .0035 if rich_ else .005, BRASS, 5 if rich_ else 3))
                if furnish.SOFT:
                    m.join(rod((side*x_at(s), y, zr-.010-r), (side*x_at(s), y, z0+h-.012), .003, BRASS, 6))
            ship.inside.join(m)


def blind(ship, hull, win, inset, drop=.30, side=1, mat=VELVET):
    """Pleated blind drawn up over a window, for places where a curtain would hang in the way."""
    if not fine():
        return
    s0, s1 = win[0]-.06, win[1]+.06
    port = side < 0
    z1 = hull.point((s0+s1)/2, win[3])[2]+.055
    at = lambda s, z, o: skin_at(hull, s, wall_q(hull, s, z, inset, port), -inset-o)
    ship.inside.join(tube([at(s, z1, .045) for s in np.linspace(s0-.02, s1+.02, 4)], .020, BRASS, 12))
    for s, e in ((s0-.02, -1), (s1+.02, 1)):                         # turned ends on the roller
        a, b = np.array(at(s, z1, .045)), np.array(at(s+e*.05, z1, .045))
        ship.inside.join(lathe([(.020, -.004), (.026, 0), (.026, .008), (.012, .014), (.015, .026), (0, .034)], BRASS, 12).moved(P.between(a, b)))
    for s, e in ((s0+.01, -1), (s1-.01, 1)):                          # and on the bar at its foot
        a, b = np.array(at(s, z1-drop-.015, .055)), np.array(at(s+e*.05, z1-drop-.015, .055))
        ship.inside.join(lathe([(.010, -.006), (.0125, -.004), (.0125, .005), (.007, .012), (0, .014)], BRASS, 10).moved(P.between(a, b)))
    for s in (s0-.01, s1+.01):
        ship.inside.join(rod(at(s, z1, 0), at(s, z1, .045), .010, BRASS, 8))
    k = 9
    ss = np.linspace(s0+.015, s1-.015, 5)
    rows = [[at(s, z1-.01-drop*i/k, .050+.012*(i % 2)) for s in ss] for i in range(k+1)]
    f = [(i*5+j, (i+1)*5+j, (i+1)*5+j+1, i*5+j+1) for i in range(k) for j in range(4)]
    ship.inside.join(cloth([p for r in rows for p in r], f, mat, False, .004))
    ship.inside.join(tube([at(s, z1-drop-.015, .055) for s in np.linspace(s0+.01, s1-.01, 4)], .010, "walnut", 8))
    a = np.array(at((s0+s1)/2, z1-drop-.02, .055))
    ship.inside.join(rod(a, a-(0, 0, .07), .0022, CORD, 6)).join(lathe([(0, 0), (.009, .006), (.006, .024), (0, .028)], "walnut", 10).at(a[0], a[1], a[2]-.095))


def console(ship, name, x, y, z, w=1.0, h=.78, screens=2, d=.45, tilt=60, prefix="screen"):
    """Walnut helm desk in front of a seat that faces the nose. Screens are parts so the game can draw on them."""
    top = [(d/2, .0), (d/2, -.05), (-d/2+.03, -.05), (-d/2, -.035), (-d/2, -.012), (-d/2+.012, 0)]
    m = box(w, d, .046, "walnut", .014, (0, 0, h-.005))
    m.join(rod((-w/2+.02, -d/2-.004, h+.004), (w/2-.02, -d/2-.004, h+.004), .012, BRASS, 12))
    for s in (-1, 1):                                                # end panels, a moulded front, a foot rail
        m.join(box(.035, d-.04, h-.02, "walnut", .008, (s*(w/2-.03), .01, (h-.02)/2))).join(raised(d-.12, h-.16, "walnut", None, .006).moved(chain(T(s*(w/2-.0125), .01, h/2), rot("y", 90*s), rot("z", 90))))
    m.join(box(w-.08, .025, h-.03, "walnut", 0, (0, d*.32, (h-.03)/2)))
    n = max(1, round(w/.55))
    for k in range(n):
        for a in (-1, 1):
            g = on_front(raised((w-.10)/n-.02, h-.18, "walnut", None, .008), (k-(n-1)/2)*(w-.10)/n, .0125, h*.47)
            m.join((g if a > 0 else g.turned("z", 180)).at(0, d*.32, 0))
    m.join(box(w-.06, d*.45, .13, "walnut", .006, (0, d*.12, h-.09)))
    sw = min(.42, (w-.1)/screens-.03)
    sh = sw*.62
    c0 = chain(T(0, d*.18, h+.05+sh/2), rot("x", tilt+15))
    back = screens*(sw+.05)
    m.join(box(back+.02, sh+.07, .045, "walnut", .014, (0, 0, -.030)), c0)
    for s in (-1, 1):                                                # the screen board stands on brass brackets
        m.join(rod((s*back*.36, d*.38, h), (s*back*.36, d*.18+.05, h+.05+sh*.45), .010, BRASS, 10)).join(foot(.011, BRASS).at(s*back*.36, d*.38, h+.018))
    if fine():
        m.join(raised(back-.05, sh, "walnut", None, .006).moved(chain(c0, T(0, 0, -.0525), rot("x", 180))))
    for k in range(screens):
        sx = (k-(screens-1)/2)*(sw+.05)
        c = chain(T(sx, d*.18, h+.05+sh/2), rot("x", tilt+15))
        o = P.rounded(sw+.034, sh+.034, .02)
        m.join(loft([[(a, b, -.008) for a, b in o], [(a, b, .006) for a, b in o], [(a, b, .010) for a, b in offset(o, .006)], [(a, b, .001) for a, b in offset(o, .015)]], BRASS, False, False, False), c)
        p = c @ np.array((0, 0, .002, 1))
        part = ship.part(f"{prefix}_{name}_{k+1}", (x+p[0], y+p[1], z+p[2]), where="inside")
        part.add([(-sw/2, -sh/2, 0), (sw/2, -sh/2, 0), (sw/2, sh/2, 0), (-sw/2, sh/2, 0)], [(0, 1, 2, 3)], "screen")
        part.v = [tuple((rot("x", tilt+15) @ np.r_[q, 1])[:3]) for q in part.v]
        ship.screen(f"{prefix}_{name}_{k+1}", part, (round(sw, 3), round(sh, 3)))
    if fine():                                                       # an enamelled strip of knobs, switches and lamps along the desk
        y0, zt = -d*.27, h+.018
        m.join(box(w-.10, .085, .008, IVORY, .003, (0, y0, zt+.002)))
        for e in (-1, 1):
            for b in (-1, 1):
                m.join(cyl(.004, .002, BRASS, 8).at(e*(w/2-.06), y0+b*.034, zt+.006))
        pitch = .062 if furnish.SOFT else .13
        for k in range(int((w-.16)/pitch)):
            u, kind = -w/2+.105+k*pitch, k % 6
            if kind in (0, 3):
                m.join(lathe([(.017, 0), (.017, .004), (.012, .007), (.0115, .022), (.009, .025), (0, .025)], [BRASS]*2+[BLACK]*2+[BRASS], 16).at(u, y0, zt+.006)).join(box(.003, .012, .002, CHINA, 0, (u, y0+.004, zt+.032)))
            elif kind in (1, 4):
                for q in (-.013, .013):
                    m.join(cyl(.007, .004, BRASS, 10).at(u+q, y0, zt+.006)).join(rod((u+q, y0, zt+.008), (u+q, y0+(.010 if (k+q > k) else -.010), zt+.030), .0032, STEEL, 8))
            elif kind == 2:
                m.join(gauge(.021, 20+13*k % 200).at(u, y0+.004, zt+.006))
            else:
                for q, c in ((-.018, "lightgreen"), (.004, "lightamber")):
                    m.join(lathe([(.007, 0), (.007, .004), (.005, .005), (0, .009)], [BRASS, BRASS, c], 10).at(u, y0+q, zt+.006))
    put(ship, m, x, y, z, 0, (w, d, h+.1))


def desk_light(ship, name, x, y, z, w, d, h, screens, energy, reach, color="#FFD9A8"):
    """A lit line in a brass trough at the foot of a console's screens; the same numbers as the console. Without it a helm is black in space."""
    half = screens*(min(.42, (w-.1)/screens-.03)+.05)/2
    at = np.array((x, y+d*.18-.055, z+h+.018))
    m = box(2*half, .022, .010, BRASS, .003, (0, 0, .005)).join(box(2*half, .005, .024, BRASS, .002, (0, .0115, .012)))
    m.join(rod((-half+.012, -.001, .015), (half-.012, -.001, .015), .005, "lightwarm", 8))
    ship.inside.join(m.at(*at))
    ship.lamp(name, tuple(at+(0, -.24, .36)), color, energy, reach)


def yoke(ship, x, y, z, name="stick"):
    """Control wheel on a brass column. The column stands on the floor; z is where the wheel pivots."""
    p = ship.part(name, (x, y, z), where="inside")
    p.join(rod((0, 0, -.01), (0, -.06, .16), .013, BRASS, 12)).join(lathe([(0, -.022), (.026, -.018), (.030, 0), (.022, .016), (.014, .022)], BLACK, 18))
    p.join(tube([(-.135, -.035, .305), (-.145, -.05, .20), (-.11, -.06, .155), (0, -.06, .15), (.11, -.06, .155), (.145, -.05, .20), (.135, -.035, .305)], .015, "walnut", 12, .05))
    p.join(lathe([(.034, -.016), (.040, -.006), (.040, .006), (.030, .016), (0, .018)], BRASS, 24).turned("x", 70).at(0, -.062, .155))
    for s in (-1, 1):                                                 # stitched grips and thumb switches
        p.join(tube([(s*.1365, -.037, .290), (s*.145, -.050, .215)], .0185, CORD, 14)).join(lathe([(.0155, 0), (.013, .008), (0, .010)], BRASS, 14).at(s*.1348, -.034, .303))
        p.join(cyl(.006, .006, P.RED if s > 0 else BRASS, 12).turned("x", 90).at(s*.118, -.074, .163))
    ship.moves(p, "stick", turn=14, axis="x")
    floor_ = z-_desk(ship, z)
    m = lathe([(.034, z-floor_-.030), (.030, z-floor_-.012), (.024, z-floor_-.008)], BRASS, 20)
    m.join(lathe([(.075, 0), (.075, .010), (.050, .022), (.024, .040), (.024, z-floor_-.04), (.034, z-floor_-.030)], BRASS, 24))
    ship.inside.join(m.at(x, y, floor_))


def _desk(ship, z):
    """Height of z above the floor of the room it is in."""
    return z-max(r["min"][1] for r in ship.data["rooms"] if r["min"][1] < z-.3)


def bay(ship, kind, x, y, z, turn=0, w=.7, h=1.5, d=.5):
    """Put a machine in place with its solid and the point the crew use."""
    put(ship, machine(kind, w, h, d), x, y, z, turn, (w, d, h))
    f = rot("z", turn)[:3, :3] @ np.array((0, 1, 0))
    p = np.array((x, y, z+1.0))+f*d/2
    ship.term(f"term_{kind}", tuple(p), kind, tuple(f), 1.2)


def light(ship, name, x, y, z, energy=.6, reach=5, spot=True, color="#FFD9A8"):
    """A lamp for the game, with a small brass downlight to go with it."""
    if spot and fine():
        ship.inside.join(lathe([(.07, 0), (.07, -.012), (.045, -.014)], BRASS, 16).flipped().at(x, y, z))
        ship.inside.join(lathe([(.045, -.012), (0, -.0121)], "lightwarm", 16).flipped().at(x, y, z))
    ship.lamp(name, (x, y, z-(1 if reach > 10 else .22)), color, energy, reach)   # lower in tall rooms, or it only lights the ceiling


# ---------------------------------------------------------------- bigger ships: stairs, rails, hatches, cabins
def beams(ship, x0, x1, ss, z, deep=.12, wide=.16):
    """Walnut beams across a flat ceiling at height z, with a bracket under each end."""
    if fine():
        for s in ss:
            ship.inside.join(box(x1-x0, wide, deep, "walnut", .012, ((x0+x1)/2, s, z-deep/2)))
            for x, e in ((x0, 1), (x1, -1)):
                g = P.slab([(0, 0), (0, -.36), (.05, -.36), (.34, -.05), (.34, 0)], -wide*.3, wide*.3, "walnut")
                g = g.moved(np.array([[1, 0, 0, 0], [0, 0, -1, 0], [0, 1, 0, 0], [0, 0, 0, 1.0]]))
                ship.inside.join((g if e > 0 else g.turned("z", 180)).at(x, s, z-deep))


def well(ship, hull, hole, z0, z1):
    """Walnut lining round a stairwell, from the ceiling below to the floor above."""
    s0, s1, x0, x1 = hole
    y0, y1, h, z = s0-hull.o, s1-hull.o, z1-z0+.014, (z0+z1)/2
    m = box(x1-x0+.08, .04, h, "walnut", .006, ((x0+x1)/2, y0-.018, z)).join(box(x1-x0+.08, .04, h, "walnut", .006, ((x0+x1)/2, y1+.018, z)))
    ship.inside.join(m.join(box(.04, y1-y0, h, "walnut", .006, (x0-.018, (y0+y1)/2, z))).join(box(.04, y1-y0, h, "walnut", .006, (x1+.018, (y0+y1)/2, z))))


def flight_of_steps(rise, run, w, carpet=True):
    """Closed walnut stair along +Y: bullnosed treads, brass risers' edges, a runner, turned balusters and a walnut handrail."""
    n = max(3, round(rise/.19))
    a, L = math.atan2(rise, run), math.hypot(rise, run)
    go, up = run/n, rise/n
    m = Mesh()
    for i in range(n):
        y, z = go*(i+.5), up*(i+1)
        m.join(box(w, go+.03, .034, "walnut", .012, (0, y-.012, z-.017)))
        m.join(box(w-.03, .014, up-.030, "walnut", 0, (0, go*i+.010, z-up/2-.018)))
        if carpet and fine():
            q = w*.62
            m.add([(-q/2, y+go/2, z+.004), (-q/2, y-go/2-.018, z+.004), (-q/2, y-go/2-.030, z-.010), (-q/2, go*i+.000, z-.036), (-q/2, go*i+.000, z-up+.004),
                   (q/2, y+go/2, z+.004), (q/2, y-go/2-.018, z+.004), (q/2, y-go/2-.030, z-.010), (q/2, go*i+.000, z-.036), (q/2, go*i+.000, z-up+.004)],
                  [(k+1, k+6, k+5, k) for k in range(4)], VELVET)
            m.join(rod((-q/2-.03, go*i-.008, z-up+.012), (q/2+.03, go*i-.008, z-up+.012), .006, BRASS, 8))
    for s in (-1, 1):
        x = s*(w/2+.02)
        side = [(-.02, 0), (.10, 0), (run+.0, rise-.20), (run+.0, rise+.0), (run-.02, rise+.035), (0, up+.06), (-.02, up+.04)]
        m.join(P.slab(side, -.02, .02, "walnut").moved(np.array([[0, 0, 1, x], [1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 0, 1.0]])))
        if fine():
            for i in range(0, n, 1 if furnish.SOFT > 1 else 2 if furnish.SOFT else 3):
                y = go*(i+.6)
                z = up*(i+1)
                top = rise*y/run+.92+up*.3
                m.join(lathe([(.010, 0), (.010, .10), (.016, .14), (.010, .18), (.007, .30), (.010, top-z-.10), (.014, top-z-.06), (.008, top-z)] if furnish.SOFT > 1 else [(.012, 0), (.008, .3), (.009, top-z)], BRASS, 8).at(x, y, z))
        for y in (.03, run-.06):                                       # newel posts
            z = max(0, up*math.floor(y/go)) if y > .1 else 0
            t = rise*y/run+1.02+up*.3
            m.join(lathe([(.034, 0), (.034, .30), (.024, .33), (.028, .37), (.020, .45), (.026, t-z-.10), (.034, t-z-.06), (.034, t-z), (.020, t-z+.015), (.034, t-z+.045), (.026, t-z+.075), (0, t-z+.085)], ["walnut"]*8+[BRASS]*3, 16).at(x, y, z))
        m.join(tube([(x, .05, up*.3+.945), (x, run-.08, rise*(run-.08)/run+.92+up*.3+.02)], .026, "walnut", 14))
    return m


def stairs(ship, x, y, z, rise, run, w=1.0, turn=0, tread="walnut", rails=True):
    """Walnut stair going up along +Y (before turning) from (x, y, z), and its ramp to walk on."""
    m = flight_of_steps(rise, run, w)
    m = chain(T(x, y, z), rot("z", turn)), m
    ship.inside.join(m[1], m[0])
    a = math.degrees(math.atan2(rise, run))
    c = m[0] @ np.array((0, run/2, rise/2, 1)) - np.array((0, 0, .05/math.cos(math.radians(a)), 0))
    ship.solid(tuple(c[:3]), (w, math.hypot(rise, run)+.1, .1), chain(rot("z", turn), rot("x", a)), "ramp")
    for s in (-1, 1):                                                # rails and strings stop people at the sides
        q = m[0] @ np.array((s*(w/2+.02), run*.57, rise*.57+.5, 1))
        ship.solid(tuple(q[:3]), (.05, math.hypot(rise, run)*.86, .9), chain(rot("z", turn), rot("x", a)), "wall")


def rail(ship, pts, z, h=1.0, glass=True, wood=.026):
    """Walnut handrail on brass posts with clamped glass below it, along (x, y) points on the floor at z."""
    m = tube([(a, b, z+h) for a, b in pts], wood, "walnut", 14, .08)
    m.join(tube([(a, b, z+h-wood*1.38) for a, b in pts], wood*.4, BRASS, 8, .08))
    e = [(pts[0], pts[1]), (pts[-1], pts[-2])]
    for (a, b), (c, d) in e if fine() else ():
        m.join(lathe([(.026, 0), (.030, .006), (.024, .020), (0, .026)], BRASS, 16).moved(P.between((a, b, z+h), (2*a-c, 2*b-d, z+h))))
    for (a, b), (c, d) in zip(pts, pts[1:]):
        L = math.hypot(c-a, d-b)
        t = math.degrees(math.atan2(d-b, c-a))
        bays = max(1, round(L/(1.4 if furnish.SOFT > 1 else 2.0 if furnish.SOFT else 2.6)))
        for k in range(bays+1):
            if k == bays and (c, d) != tuple(pts[-1]):
                continue
            q = (a+(c-a)*k/bays, b+(d-b)*k/bays, z)
            post = [(.045, 0), (.045, .008), (.022, .022), (.016, .05), (.016, h-.06), (.022, h-.045), (.012, h-.03)]
            m.join(lathe(post if furnish.SOFT else [post[k] for k in (0, 1, 3, 4, 6)], BRASS, 14 if furnish.SOFT else 8).at(*q))
        for k in range(bays) if glass else ():
            u = L/bays
            g = box(u-.09, .010, h-.22, "glassclear", 0, (0, 0, .10+(h-.22)/2))
            for s in (-1, 1):
                for v in (.18, h-.20):
                    g.join(box(.055, .026, .045, BRASS, .006, (s*(u/2-.035), 0, v)))
            m.join(g.moved(chain(T(a+(c-a)*(k+.5)/bays, b+(d-b)*(k+.5)/bays, z), rot("z", t))))
        ship.solid(((a+c)/2, (b+d)/2, z+h/2), (L, .06, h), rot("z", t))
    ship.inside.join(m)


def dock_ring(ship, hull, s, q, r=.62):
    """Round docking hatch, closed: brass ring, ivory lid, small port and a lever like a clock hand."""
    p, o = np.array(hull.point(s, q)), np.array(hull.point(s, q, 1.0))
    n = (o-p)/np.linalg.norm(o-p)
    m = lathe([(r*1.14, -.25), (r*1.14, .02), (r*1.08, .05), (r, .05), (r*.98, .02)], BRASS, 40)
    m.join(lathe([(r*.98, .02), (r*.8, .035), (r*.26, .045)], IVORY, 40)).join(lathe([(r*.26, .045), (r*.24, .06), (r*.18, .06), (r*.17, .04)], BRASS, 24))
    m.join(lathe([(r*.17, .041), (0, .042)], "glass", 20))
    if detail() < 2:
        for a in (20, 140, 260):
            m.join(box(r*.5, .05, .03, BRASS, .008, (r*.56, 0, .055)).turned("z", a))
    sag = max(0, float((p-np.mean([hull.point(s, q+d*r/hull.perimeter(s)) for d in (-1, 1)], 0))@n))      # sit proud of a curved hull
    ship.outside.join(m.moved(P.between(p-n*sag*.1, p+n)))


def dining_table(l=2.4, w=1.0):
    """Long walnut table with an inlaid brass line, on turned pedestals with splayed feet."""
    q = lambda e, z: [(x, y, z) for x, y in offset(P.rounded(w, l, .09, 6), e)]
    m = loft([q(.03, .705), q(.004, .715), q(0, .728), q(0, .742), q(.008, .752), q(.012, .755), q(.07, .755)], "walnut", False, True, False)
    m.join(loft([q(.07, .755), q(.078, .755)], BRASS, False, False, False)).join(loft([q(.078, .755), q(.080, .755)], "walnut", False))
    n = max(2, round(l/1.7))
    for k in range(n):
        y = (k-(n-1)/2)*l*(.56 if n == 2 else .36)
        m.join(lathe([(.05, .10), (.075, .13), (.085, .20), (.050, .30), (.040, .42), (.065, .55), (.050, .60), (.15, .70), (.15, .71)], "walnut", 24).at(0, y, 0))
        for a in (45, 135, 225, 315):
            leg_ = tube([(.02, 0, .22), (.14, 0, .19), (w*.32, 0, .035)], .026, "walnut", 10, .08).join(lathe([(0, 0), (.030, .002), (.032, .02), (.024, .045), (0, .05)], BRASS, 14).at(w*.32, 0, 0))
            m.join(leg_.turned("z", a).at(0, y, 0))
    return m


def candles(h=.34):
    """Brass candlestick with three electric candles."""
    m = lathe([(.060, 0), (.060, .008), (.020, .025), (.012, .06), (.018, .10), (.010, .14), (.010, h-.10), (.016, h-.08)], BRASS, 20)
    for a in (90, 210, 330):
        x, y = .085*math.cos(math.radians(a)), .085*math.sin(math.radians(a))
        m.join(tube([(0, 0, h-.13), (x*.6, y*.6, h-.15), (x, y, h-.12), (x, y, h-.09)], .005, BRASS, 5, .02))
        m.join(lathe([(.004, 0), (.016, 0), (.018, .006), (.011, .007), (.011, .085), (.006, .092), (.008, .105), (.004, .122), (0, .128)], [BRASS]*3+[CHINA]*2+["lightwarm"]*3, 10).at(x, y, h-.09))
    return m


def dining(ship, x, y, z, l=2.4, w=1.0, seats=3, turn=0):
    """Long table laid for dinner, chairs down both sides."""
    m = dining_table(l, w)
    for s in (-1, 1):
        m.join(candles().at(0, s*l*.26, .755))
    if fine():                                                       # fruit in a brass bowl
        m.join(lathe([(.05, 0), (.05, .01), (.03, .02), (.12, .05), (.16, .09), (.152, .09), (.11, .058), (0, .035)], BRASS, 28).at(0, 0, .755))
        for a, c in ((0, "#8E2F22"), (72, "#B4872E"), (144, "#7A8A3A"), (216, "#8E2F22"), (288, "#B4872E")):
            f = lathe([(0, 0), (.022, .004), (.037, .025), (.034, .052), (.014, .066), (0, .060)], pal(c, .4), 16)
            m.join(f.at(.075*math.cos(math.radians(a)), .075*math.sin(math.radians(a)), .806))
        m.join(lathe([(0, 0), (.022, .004), (.037, .025), (.034, .052), (.014, .066), (0, .060)], pal("#A0522A", .4), 16).at(0, 0, .822))
    for k in range(seats):
        yy = (k-(seats-1)/2)*l/seats
        for s in (-1, 1):
            m.join(chair().turned("z", 90*s).at(s*(w/2+.16), yy, 0))
            if fine():
                m.join(place_setting().turned("z", 90*s).at(s*(w/2-.22), yy, .755))
    put(ship, m, x, y, z, turn, (w+.9, l, .8))


def unseen(ship, hull, low=.35):
    """Leave out the faces of the rooms that nobody can lay eyes on: the backs of cupboards, the ends of rails inside walls, whatever is under a plinth.
    Rays go out from each face; it stays if one of them reaches a place where an eye can be, `low` above a floor or outside a window."""
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
    from mathutils.geometry import tessellate_polygon
    m = ship.inside
    V = [Vector(p) for p in m.v]
    tris = []                                                         # the tree would fill the sink's hole in a worktop, so cut up what has many corners
    for f in m.f:
        if not f[1].startswith("glass"):
            ids = f[0]
            tris += [ids] if len(ids) < 5 else [[ids[k] for k in t] for t in tessellate_polygon([[V[i] for i in ids]])]
    tree = BVHTree.FromPolygons(V, tris)
    rooms_ = [(r["min"][0]-.02, r["max"][0]+.02, -r["max"][2]-.02, -r["min"][2]+.02, r["min"][1]+low, r["max"][1]) for r in ship.data["rooms"]]
    zs = np.linspace(hull.point(hull.s1*.5, 0)[2], hull.point(hull.s1*.5, .5)[2], 24)
    wide, WAYS = {}, 200

    clear = {}

    def eye(p):
        x, y, z = p
        if any(a < x < b and c < y < d and e < z < f for a, b, c, d, e, f in rooms_):
            k = (round(x*10), round(y*10), round(z*10))                  # out in the open, not shut up in a cupboard
            if k not in clear:
                clear[k] = (tree.find_nearest(p, .3)[3] or 1) > .19
            return clear[k]
        k = (round(y), int(np.argmin(np.abs(zs-z))))
        if k not in wide:
            wide[k] = float(hull.half_width(min(max(k[0]+hull.o, hull.s0), hull.s1), zs[k[1]]))
        return abs(x) > wide[k]
    k = np.arange(WAYS)+.5
    phi, th = np.arccos(1-2*k/WAYS), math.pi*(1+5**.5)*k
    ways = np.c_[np.cos(th)*np.sin(phi), np.sin(th)*np.sin(phi), np.cos(phi)][np.random.default_rng(3).permutation(WAYS)]
    steps = (.2, .3, .45, .7, 1.0, 1.4, 2.0, 2.8, 4.0, 6.0, 8.5, 12.0)

    def seen(ids):
        p = [V[i] for i in ids]
        c = sum(p, Vector())/len(p)
        n = sum(((p[i]-p[0]).cross(p[i+1]-p[0]) for i in range(1, len(p)-1)), Vector())
        if n.length < 1e-10:
            return False
        size = math.sqrt(n.length)
        n.normalize()
        out = [Vector(w) for w in ways[ways@np.array(n) > .06]]
        spots = [c]+([c+(q-c)*t for q in p for t in ((.9,) if size < .12 else (.55, .92))] if size > .015 else [])
        if max((q-c).length for q in p) > .3:                           # a long wall may only show between the things in front of it
            for q in [p] if len(p) == 4 else [(p[0], p[i], p[i+1], p[0]) for i in range(1, len(p)-1)]:
                nu, nv = (math.ceil(max((q[a]-q[b]).length, (q[e]-q[f]).length)/.3) for a, b, e, f in ((0, 1, 2, 3), (1, 2, 3, 0)))
                spots += [q[0].lerp(q[1], u).lerp(q[3].lerp(q[2], u), v) for u in (np.arange(nu)+.5)/nu for v in (np.arange(nv)+.5)/nv]
        for at in spots:
            o = at+n*(.0045 if size > .3 else .0015)                     # big ones show round the raised panels that lie on them
            for d in out:
                hit = tree.ray_cast(o, d, 12.1)[3] or 12.1
                if any(eye(o+d*t) for t in steps if t < hit):
                    return True
        return False
    m.f = [f for f in m.f if f[1].startswith("glass") or seen(f[0])]


FAR = {"rubber": BLACK, "darkmetal": DARK, "throat": BLACK, "walnut": pal("#5B3322", .4), "slats": pal("#50291B", .4), "parquet": pal("#64392A", .4), "grate": DARK, "bare": STEEL}


def finish(ship):
    """Last step of every build: weld the skin and, for the far model, draw each moving part in one go."""
    if detail() == 2:
        legs = {m["part"] for m in ship.data["motions"] if m["rest"]}
        for p in ship.parts:
            if p.where != "outside":
                continue
            if p.name in legs and p.parent not in legs | {None, "hull"}:
                p.f = []        # a stair folded behind its door: the kit folds the door into the hull this far away
                continue
            spot = next((u[0] for _, m, _, u in p.f if m == "paint" and u), None)
            if spot and p is not ship.outside:
                p.f = [(i, "paint", s, u if m == "paint" and u else [spot]*len(i)) for i, m, s, u in p.f]
            else:
                p.f = [(i, FAR.get(m, m), s, u) for i, m, s, u in p.f]
    weld(ship.outside)
    return ship
