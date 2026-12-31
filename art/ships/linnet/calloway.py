"""What makes a ship a Calloway & Finch: one unbroken ivory curve, a glazed nose, sail wings with
copper heat panels, walnut and leather inside. Shared by the Linnet, Evensong and Nocturne.

Axes as in the ship kit: +X starboard, +Y nose, +Z up, metres. s runs from the tail, y = s - origin.
"""
import math
import numpy as np
from shipkit import Mesh, T, chain, detail, fine, prims as P, rooms, rot
from shipkit.loft import pchip
from shipkit.mats import BLACK, DARK, STEEL, pal

IVORY_C, COPPER_C, BRASS_C, GOLD_C, BELLY_C = "#EFE3CD", "#A25A2C", "#B08A4A", "#B98D45", "#4A3B32"
SERIF = "VollkornSC-Bold.ttf"
IVORY, COPPER, BRASS = pal(IVORY_C, .28), pal(COPPER_C, .35, .7), pal("#C39A55", .22, .95)
CREAM, GREEN, SHADE = pal("#E6DAC2", .8), pal("#3F5A4C", .9), pal("#FFF1D6", .7)
CHINA, MARBLE, BOTTLE, LEAF = pal("#F4F0E6", .2), pal("#D8D0C2", .18), pal("#2C3B2A", .1), pal("#3E5B36", .7)
LEATHER = "leather"


# ---------------------------------------------------------------- skin
def strip(hull, ss, lo, hi, n, mat, uv=None, out=0.0, port=False, inside=False):
    """Skin between two edges that may wander: lo(s) and hi(s) give q on the starboard side."""
    m = Mesh()
    rows = []
    for s in ss:
        a, b = lo(s), hi(s)
        rows.append([a+(b-a)*k/n for k in range(n+1)])
    q = (lambda v: 1-v) if port else (lambda v: v)
    m.v = [hull.point(s, q(v), out) for s, r in zip(ss, rows) for v in r]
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


def window(ship, hull, hole, uv, r=.3, margin=.07, inset=.12, inner="walnut", glass="glasscopper", frame="paint", bead=True):
    """A rounded window in a rectangular hole of the skin. Everything follows the hull's curve."""
    s0, s1, q0, q1 = hole
    sc, qc, per = (s0+s1)/2, (q0+q1)/2, hull.perimeter((s0+s1)/2)
    w, h = s1-s0, (q1-q0)*per
    k = (6, 2, 2)[detail()]
    ri, ro = _half_outline(w, h, r, k, (max(2, round(h/.3)), 2, 2)[detail()])(margin)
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
    out.join(band(I, 0, I, -inset, BRASS))
    g = Mesh()
    g.v = [pt(p, -.045) for p in I]
    g.f = [((i, i+1, N-2-i, N-1-i), glass, True, None) for i in range(n-1)]
    out.join(g)
    if fine() and bead:
        c = [pt(p, .004) for p in I]
        c = [p for k, p in enumerate(c) if np.linalg.norm(np.subtract(p, c[k-1])) > 1e-4]
        out.join(P.tube(c+[c[0]], .013, BRASS, 5))
    if fine() and inner:
        ship.inside.join(band(I, -inset, O, -inset, inner))


# ---------------------------------------------------------------- glazed nose
class Nose:
    """Glass from s0 to the tip, between a level belt at height z and a rounded ivory roof cap that ends at s1."""

    def __init__(self, hull, s0, s1, z, qtop):
        self.h, self.s0, self.s1, self.z, self.qt = hull, s0, s1, z, qtop

    def belt(self, s):
        return self.h.q_at(s, self.z)

    def top(self, s):
        x = min(1, max(0, (s-self.s0)/(self.s1-self.s0)))
        return .5-(.5-self.qt)*math.sqrt(max(0, 1-x*x))

    def lines(self, step):
        a = np.linspace(0, math.pi/2, max(6, round((self.s1-self.s0)/step*1.4)))
        ss = [self.s0+(self.s1-self.s0)*math.sin(t) for t in a]
        e = self.h.s1
        t = np.linspace(0, math.pi/2, max(5, round((e-self.s1)/step*1.4)))[1:]
        return ss+[self.s1+(e-self.s1)*math.sin(x) for x in t]

    def build(self, ship, uv, step, bars, rails=2, r=.02, glass="glasscopper", inner="walnut", floor=None, inset=.12, qn=None, cut=()):
        h, ss = self.h, self.lines(step)
        nq = qn or (10, 6, 3)[detail()]
        roof = [s for s in ss if s <= self.s1+1e-6]
        half = lambda s: .5
        out = ship.outside
        for port in (False, True):
            mine = [(c[0], c[1], *((1-c[3], 1-c[2]) if port else c[2:])) for c in cut if (c[2]+c[3] > 1) == port]
            if not mine:
                out.join(strip(h, ss, lambda s: 0, self.belt, nq, "paint", uv, 0, port))
            for a, b, q0, q1 in mine:                                # one hole a side, touching the keel or not
                keep = [s for s in ss if min(abs(s-a), abs(s-b)) > .06]
                aft, mid, fore = [s for s in keep if s < a]+[a], [a]+[s for s in keep if a < s < b]+[b], [b]+[s for s in keep if s > b]
                for run in (aft, fore):
                    out.join(strip(h, run, lambda s: 0, self.belt, nq, "paint", uv, 0, port))
                out.join(strip(h, mid, lambda s: q1, self.belt, nq, "paint", uv, 0, port))
                if q0 > 1e-6:
                    out.join(strip(h, mid, lambda s: 0, lambda s: q0, 2, "paint", uv, 0, port))
            out.join(strip(h, ss, self.belt, self.top, nq, glass, None, -.012, port))
            out.join(strip(h, roof, self.top, half, (6, 4, 2)[detail()], "paint", uv, 0, port))
            if fine():
                ship.inside.join(strip(h, roof, self.top, half, 5, pal(IVORY_C, .6), None, -.09, port, True))
                if floor is not None:
                    fl = [s for s in ss if h.half_width(s, floor) > .25]
                    ship.inside.join(strip(h, fl, lambda s: h.q_at(s, floor), self.belt, 3, inner, None, -inset, port, True))
                    ship.inside.join(strip(h, fl, self.belt, lambda s: self.belt(s)+.004, 1, BRASS, None, -inset, port, True))
        if detail() < 2:
            n = 6 if fine() else 4
            q = (lambda v, p: 1-v if p else v)
            for port in (False, True):
                edge = [h.point(s, q(self.top(s), port), .01) for s in roof]
                out.join(P.tube(edge, r*1.8, BRASS, n))
                low = [h.point(s, q(self.belt(s), port), .01) for s in ss]
                out.join(P.tube(low, r*1.5, BRASS, n))
                for s in bars:
                    a, b = self.belt(s), self.top(s)
                    if b-a > .01:
                        out.join(P.tube([h.point(s, q(v, port), 0) for v in np.linspace(a, b, 12 if fine() else 5)], r, BRASS, n))
                for i in range(1, rails+1):
                    f = i/(rails+1)
                    way = [(s, self.belt(s)+(.5-self.belt(s))*f) for s in ss[:-1]]
                    out.join(P.tube([h.point(s, q(v, port), 0) for s, v in way if v < self.top(s)], r*.9, BRASS, n))


# ---------------------------------------------------------------- sails: wings and tails
def foil(c):
    c = np.clip(c, 0, 1)
    return (.2969*np.sqrt(c)-.126*c-.3516*c*c+.2843*c**3-.1036*c**4)/.10*1.0


class Sail:
    """A lifting surface through rows of (leading edge xyz, trailing edge xyz, thickness), root to tip.
    t runs 0..1 from root to tip and c 0..1 from leading to trailing edge. up: which way is the top side."""

    def __init__(self, rows, up=(0, 0, 1), camber=.015, hull=None, blend=.12):
        """hull: moulds the root to the hull's skin, so nothing pokes into the rooms behind it."""
        self.hull, self.blend = hull, blend
        a = np.array([list(l)+list(t)+[k] for l, t, k in rows], float)
        d = np.linalg.norm(np.diff((a[:, :3]+a[:, 3:6])/2, axis=0), axis=1)
        self.span = float(d.sum())
        t = np.r_[0, np.cumsum(d)]/self.span
        self.f = [pchip(t, a[:, k]) for k in range(7)]
        self.up, self.camber = np.asarray(up, float), camber

    def row(self, t):
        v = np.array([float(f(t)) for f in self.f])
        return v[:3], v[3:6], v[6]

    def pt(self, t, c, side, out=0.0):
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
        return Mesh().add([tuple(p) for p in list(a)+list(b)], f+[q[::-1] for q in f], mat)

    def cs(self, c0=0., c1=1.):
        n = (15, 7, 4)[detail()]
        a = [(1-math.cos(math.pi*k/(n-1)))/2 for k in range(n)]
        return [c0]+[c for c in a if c0+.02 < c < c1-.02]+[c1]

    def ts(self, extra=()):
        n = (22, 9, 5)[detail()]
        keep = sorted({0., 1.}|set(extra))
        return sorted(keep+[t for t in np.linspace(0, 1, n) if min(abs(t-k) for k in keep) > .4/n])

    def build(self, ship, name, flaps=(), panels=(), up_uv=None, low_uv=None, cf=.76, group="flap", side="right"):
        """flaps: (t0, t1). panels: (t0, t1, c0, c1), copper heat panels that open with `panels`."""
        out = ship.outside
        ts = self.ts([e for f in flaps for e in f])
        skip = lambda t, c: c > cf and any(a < t < b for a, b in flaps)
        cs = sorted(set(self.cs(0, cf)+self.cs(cf, 1)))
        out.join(self.surf(ts, cs, 1, "paint", up_uv, 0, skip))
        out.join(self.surf(ts, cs, -1, "paint", low_uv, 0, skip))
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
            n = (6, 3, 2)[detail()]
            tt, cc = list(np.linspace(a, b, n+1)), list(np.linspace(c0, c1, n+1))
            if fine():
                out.join(self.surf(tt, cc, 1, "darkmetal", None, .008))
            hi, lo = self.surf(tt, cc, 1, "paint", up_uv, .034), self.surf(tt, cc, 1, COPPER, None, .014).flipped()
            hi.join(lo)
            ring = [(t, c0) for t in tt]+[(b, c) for c in cc[1:]]+[(t, c1) for t in tt[-2::-1]]+[(a, c) for c in cc[-2::-1]]
            hi.join(self.edge([self.pt(*p, 1, .034)[0] for p in ring], [self.pt(*p, 1, .014)[0] for p in ring], BRASS))
            p0, p1 = self.pt(a, c0, 1, .02)[0], self.pt(b, c0, 1, .02)[0]
            piv, ax = (p0+p1)/2, p1-p0
            part = ship.part(f"panel_{name}_{k+1}", tuple(piv))
            part.join(hi.at(*-piv))
            nrm, back = self.pt((a+b)/2, c0, 1)[1], self.pt((a+b)/2, c1, 1)[0]-piv
            sign = 1 if np.cross(ax, back)@nrm > 0 else -1
            ship.moves(part, "panels", turn=52*sign, axis=tuple(ax), start=.1*(k % 4), end=.6+.1*(k % 4))


def paint_sail(up, low, sail, panels, cf=.76, flaps=()):
    """Ivory with a copper field, dark leading edge and thin gold lines. Regions are span metres by chord 0..1."""
    L = sail.span
    for reg in (up, low):
        reg.rect(0, 0, L, .035, "#3A2E28", rough=.5)
        reg.line([(0, .037), (L, .037)], 2, GOLD_C, rough=.3, metal=.8)
        for a, b in flaps:
            reg.seam([(a*L, cf), (b*L, cf)], 1.6)
        for t in np.linspace(.12, .92, 6):
            reg.seam([(t*L, .04), (t*L, cf)], 1.0, .45)
    for a, b, c0, c1 in panels:
        a, b = a*L, b*L
        up.rect(a, c0, b, c1, COPPER_C, rough=.36, metal=.65)
        n = max(6, int((c1-c0)*34))
        for k in range(n):
            y = c0+(c1-c0)*k/n
            up.rect(a, y, b, y+(c1-c0)/n*.45, "#7E4320", rough=.45, metal=.6, alpha=.65)
            up.line([(a, y), (b, y)], 1.2, "#45240F", height=-2, alpha=.8)
        for x in np.linspace(a, b, max(2, round((b-a)/.9))+1):
            up.line([(x, c0), (x, c1)], 2, GOLD_C, rough=.3, metal=.8)
        up.line([(a, c0), (b, c0), (b, c1), (a, c1), (a, c0)], 3, GOLD_C, rough=.28, metal=.85)


# ---------------------------------------------------------------- hull paint
def level(hull, z, s0, s1, port=False, step=.5):
    return [(s, hull.q_at(s, z, port)) for s in np.linspace(s0, s1, max(3, round((s1-s0)/step)))]


def paint_hull(reg, hull, seams, belt, belly, gold=2.2, tile_px=22):
    """Gloss ivory, hairline gaps, one gold line at height belt and dark tiles below height belly."""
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
    qb = max(hull.q_at(s, belly) for s in np.linspace(a, b, 60))
    tmp = [(s, q) for s, q in level(hull, belly, a, b, False, .3)]
    reg.tiles(a, 0, b, qb, tile_px, BELLY_C, .03)
    reg.tiles(a, 1-qb, b, 1, tile_px, BELLY_C, .03)
    reg.poly(tmp+[(b, qb+.002), (a, qb+.002)], IVORY_C, rough=.28, height=0)
    reg.poly([(s, 1-q) for s, q in tmp]+[(b, 1-qb-.002), (a, 1-qb-.002)], IVORY_C, rough=.28, height=0)
    for port in (False, True):
        reg.line([(s, 1-q if port else q) for s, q in tmp], gold, GOLD_C, rough=.28, metal=.85)
        for dz, w in ((0, gold*1.8), (-.012*(hull.s1-hull.s0)**.5, gold*.7)):
            reg.line(level(hull, belt+dz, a, b, port), w, GOLD_C if dz == 0 else COPPER_C, rough=.28, metal=.85)
    reg.streaks(a, .15, b, .85, 40, .3, "#9A8562", .05)


# ---------------------------------------------------------------- holes in the belly: legs and lift engines
def belly_hole(ship, hull, name, s0, s1, q0, q1, uv, group, depth=.4, turn=95, start=0., end=.35, outer=True, cap=True, thick=.035):
    """Bay with one skin-shaped door hinged along its outer edge (or the inner one)."""
    out = ship.outside
    out.join(hull.jamb(s0, s1, q0, q1, depth, DARK))
    n = 2 if detail() else 4
    if cap:
        out.join(hull.skin(list(np.linspace(s0, s1, n+1)), list(np.linspace(q0, q1, 4)), DARK, None, (), -depth))
    port = q0+q1 > 1
    far = max(q0, q1) if not port else min(q0, q1)
    near = min(q0, q1) if not port else max(q0, q1)
    q = far if outer else near
    piv = hull.point((s0+s1)/2, q)
    part = ship.part(name, piv)
    part.join(hull.patch(s0, s1, q0, q1, "paint", uv, thick=thick, inner=COPPER, step=max(.4, (s1-s0)/8)).at(*[-c for c in piv]))
    a, b = np.array(hull.point(s1, q)), np.array(hull.point(s0, q))
    sg = -1 if port else 1
    ship.moves(part, group, turn=turn*sg*(-1 if outer else 1), axis=tuple(a-b), start=start, end=end)


def leg(ship, name, pivot, foot, r=.2, w=.14, strut=.05, stow=(0, -1, 0), wheels=1, start=.3, end=1.0):
    """Slim brass leg, drawn standing; swings from its pivot until it lies along `stow`."""
    p, f = np.array(pivot, float), np.array(foot, float)
    ax = np.array([f[0], f[1], f[2]+r])-p                          # to the axle
    L = np.linalg.norm(ax)
    part = ship.part(name, pivot)
    part.join(P.cyl(strut*1.5, L*.5, BRASS, 14, bevel=.008).moved(P.between((0, 0, 0), ax)))
    part.join(P.rod(ax*.45, ax, strut, STEEL, 12))
    if detail() < 2:
        for k in (.12, .48):
            part.join(P.cyl(strut*1.8, strut, COPPER, 14).moved(P.between(ax*k, ax*(k+.1))))
        part.join(P.tube([ax*.5+(0, strut*1.6, 0), ax*.72+(0, strut*3.4, 0), ax*.96+(0, strut, 0)], strut*.4, BRASS, 6))
    tr = w*1.9
    part.join(P.rod(ax-(tr/2+w/2, 0, 0), ax+(tr/2+w/2, 0, 0), strut*.7, STEEL, 10) if wheels > 1 else P.rod(ax-(w*.7, 0, 0), ax+(w*.7, 0, 0), strut*.7, STEEL, 10))
    for x in ([0] if wheels == 1 else [-tr/2, tr/2]):
        part.join(P.wheel(r, w, IVORY).at(ax[0]+x, ax[1], ax[2]))
    d1, d2 = ax/L, np.array(stow, float)/np.linalg.norm(stow)
    axis = np.cross(d2, d1)
    ship.moves(part, "gear", turn=math.degrees(math.acos(np.clip(d1@d2, -1, 1))), axis=tuple(axis), rest=1, start=start, end=end)
    ship.foot(name, tuple(foot))


def lift_engine(ship, hull, i, x, y, z, r, uv, pad=1.25, depth=None, length=None):
    """Lift rocket behind a flush cover in the belly. Mouth at (x, y, z)."""
    s = y+hull.o
    a = hull.q_at(s, hull.params(s)[1]+.001)
    qs = np.linspace(0, .25, 400)
    q = min(qs, key=lambda v: abs(hull.point(s, v)[0]-abs(x)))
    dq = r*pad/hull.perimeter(s)
    q0, q1 = max(a, q-dq), q+dq
    if x < 0:
        q0, q1 = 1-q1, 1-q0
    hole = (s-r*pad, s+r*pad, q0, q1)
    ship.outside.join(P.bell(r, length or r*1.5, outer=BRASS, hoops=3, n=28).at(x, y, z))
    ship.engine(f"engine_lift_{i}", (x, y, z), (0, 0, -1), r, "lift")
    return hole


def main_engine(ship, i, x, y, z, r, length, thrust=1.0):
    """One brass rocket nozzle with copper hoops, mouth at y."""
    m = P.bell(r, length, outer=BRASS, hoops=6, n=48)
    if detail() < 2:
        m.join(P.lathe([(r*1.0, .0), (r*1.035, .01), (r*1.035, length*.05), (r*.98, length*.055)], COPPER, 48))
    ship.outside.join(m.moved(chain(T(x, y, z), rot("x", -90))))
    ship.engine(f"engine_main_{i}", (x, y, z), (0, -1, 0), r, "main", thrust)


def jets(ship, hull, spots, r=.05):
    """Small thrusters: spots are (name, s, q). Brass discs with four ports, flush with the skin."""
    for name, s, q in spots:
        p, o = np.array(hull.point(s, q)), np.array(hull.point(s, q, 1.0))
        n = (o-p)/np.linalg.norm(o-p)
        m = P.lathe([(r*3.2, -.02), (r*3.2, .012), (r*2.9, .02), (0, .02)], BRASS, 24)
        for k in range(4):
            c = T(r*1.5*math.cos(math.pi/4+k*math.pi/2), r*1.5*math.sin(math.pi/4+k*math.pi/2), .021)
            m.join(P.lathe([(r, 0), (0, .001)], "throat", 12), c)
        ship.outside.join(m.moved(P.between(p, p+n)))
        ship.engine(f"engine_small_{name}", tuple(p), tuple(n), r*2, "small")


def nav(ship, name, p, n, mat, color, r=.05):
    ship.outside.join(P.nav_light(mat, r).moved(P.between(p, np.add(p, n))))
    ship.lamp(name, tuple(np.add(p, np.multiply(n, .1))), color, .6, 8, "nav")


# ---------------------------------------------------------------- the way in
def airstair(ship, hull, name, s0, s1, z0, z1, room, uv, sections=1, width_in=.12, seconds=4, slope=40, inset=.14, extra=0.):
    """Side door whose inside is a stair. It drops outwards; a second flight folds out of the first.
    Returns the hole to cut in the skin."""
    q0, q1 = hull.q_at((s0+s1)/2, z0), hull.q_at((s0+s1)/2, z1)
    hole = (s0, s1, q0, q1)
    ship.outside.join(hull.jamb(*hole, inset, BRASS))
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
    def flight(l, first, rails=True):
        """Treads and sides in the lowered pose, from the hinge outwards."""
        m = Mesh()
        rise = l*math.sin(math.radians(a))
        n = max(2, round(rise/.21))
        for k in range(n):
            c = dirn*l*(k+.6)/n
            m.join(P.box(.30, w-.1, .035, "walnut", .006, (c[0], 0, c[2]+.10)))
            if fine():
                m.join(P.box(.02, w-.1, .04, BRASS, 0, (c[0]+.15, 0, c[2]+.10)))
        for s in (-1, 1):
            for lo in (0.02,):
                m.join(P.rod(dirn*.05+(0, s*(w/2-.03), .06+lo), dirn*(l-.03)+(0, s*(w/2-.03), .06+lo), .03, BRASS, 8))
        return m
    back = rot("y", -turn)
    part = ship.part(name, tuple(hinge))
    part.join(hull.patch(*hole, "paint", uv, thick=.05, inner=IVORY, step=.16).at(*-hinge))
    part.join(flight(lens[0], True).moved(back))
    ship.moves(part, name, turn=turn, axis="y", end=1.0 if sections == 1 else .6)
    if sections > 1:
        knee = dirn*lens[0]+np.array((0, 0, .12))
        kb = (back @ np.r_[knee, 1])[:3]
        low = ship.part(name+"_lower", tuple(hinge+kb), parent=name)
        low.join(flight(lens[1], False).moved(T(0, 0, -.12)).moved(back))
        ship.moves(low, name, turn=180, axis="y", rest=1, start=.6, end=1.0)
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


def walls(ship, hull, s0, s1, z0, z1, inset, holes=(), doors=(), dado=None, low="walnut", high=CREAM, sides=(1, -1), step=.7):
    """Side walls that follow the hull. holes: windows on both sides. doors: (s0, s1, q0, q1) on the starboard side."""
    ins = ship.inside
    mid = (s0+s1)/2
    at = lambda lv, s: hull.q_at(s, lv[1]) if lv[0] == "z" else lv[1]
    for side in sides:
        port = side < 0
        dd = doors if not port else ()
        lv = [v for v in _levels(hull, z0, z1, dado, holes, dd)]
        qa, qb = at(("z", z0), mid), at(("z", z1), mid)
        lv = sorted((v for v in lv if qa-1e-6 <= at(v, mid) <= qb+1e-6), key=lambda v: at(v, mid))
        ss = hull.lines(step, [e for h in list(holes)+list(dd) for e in h[:2]], s0, s1)
        cut_q = at(("z", dado), mid) if dado else (min(h[2] for h in holes) if holes else None)
        for a, b in zip(lv, lv[1:]):
            m = (at(a, mid)+at(b, mid))/2
            mat = low if cut_q is None or m < cut_q else high
            n = max(1, round((at(b, mid)-at(a, mid))*hull.perimeter(mid)/.45))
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
                    pts = [hull.point(s, (lambda v: 1-v if port else v)(at(("z", dado), s)), -inset-.012) for s in np.linspace(p, q, max(2, round(q-p)))]
                    ins.join(P.tube(pts, .018, BRASS, 5))


def cove(ship, hull, s0, s1, z, inset, sides=(1, -1), mat="lightwarm"):
    """Thin line of light under the edge of the ceiling, on a walnut moulding."""
    if not fine():
        return
    for side in sides:
        ss = hull.lines(1.2, (), s0+.05, s1-.05)
        for a, b in zip(ss, ss[1:]):
            wa, wb = (max(.05, hull.half_width(s, z-.1, inset)) for s in (a, b))
            def quad(xo0, z0_, xo1, z1_, m):
                v = [(side*(wa-xo0), a-hull.o, z0_), (side*(wb-xo0), b-hull.o, z0_), (side*(wb-xo1), b-hull.o, z1_), (side*(wa-xo1), a-hull.o, z1_)]
                ship.inside.add(v, [(0, 1, 2, 3) if side < 0 else (3, 2, 1, 0)], m)
            quad(.0, z-.13, .07, z-.10, "walnut")
            quad(.07, z-.10, .09, z-.055, mat)
            quad(.09, z-.055, .12, z-.002, "walnut")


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
          low="walnut", high=CREAM, light=True, floor_hole=None, ceil_hole=None, sides=(1, -1), beams=True, xs=None, record=True):
    """A room the full width of the hull. holes are windows; doors are openings to the outside, starboard."""
    ins = ship.inside
    ins.join(rooms.floor(hull, s0, s1, z0, inset-.03, floor, True, floor_hole, xs=xs))
    roofed = [s for s in np.linspace(s0, s1, 25) if hull.half_width(s, z1+.03, inset) > .2]      # ends may taper below the ceiling
    c0, c1 = (roofed[0], roofed[-1]) if roofed else (s0, s0)
    if ceil != "skip" and c1 > c0:
        ins.join(rooms.floor(hull, c0, c1, z1, inset-.03, ceil or pal(IVORY_C, .7), False, ceil_hole, xs=xs))
    walls(ship, hull, s0, s1, z0, z1, inset, holes, doors, dado, low, high, sides)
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
            w = hull.half_width(s, z1-.05, inset+.02)
            lo, hi = xs or (-w, w)
            ins.join(P.box(min(w, hi)-max(-w, lo), .07, .045, "walnut", .008, ((min(w, hi)+max(-w, lo))/2, s-hull.o, z1-.022)))
    w = min(max(.05, hull.half_width(s, z0+.3, inset)) for s in (s0, (s0+s1)/2, s1))
    lo, hi = xs or (-w, w)
    if record:
        ship.room(name, label, (max(lo, -w), s0-hull.o, z0), (min(hi, w), s1-hull.o, z1), deck)
    W = max(hull.half_width(s, z0, 0) for s in (s0, s1, (s0+s1)/2))      # no wider, or it is a ledge over the airstair
    a, b = xs or (-W, W)
    rooms.sheet(ship, (max(a, -W), s0-hull.o), (min(b, W), s1-hull.o), z0-.06, .12, "floor", rooms._rect(hull, floor_hole))
    side_solids(ship, hull, s0, s1, z0, z1, inset, doors, sides)


def door_leaf(w, h):
    """Walnut door with a brass porthole and a long brass pull, centred on X, standing on z = 0."""
    m = P.box(w, .05, h, "walnut", .01, (0, 0, h/2))
    if fine():
        for s in (-1, 1):
            m.join(P.lathe([(.17, 0), (.17, .012), (.14, .016)], BRASS, 20).turned("x", -90*s).at(0, s*.025, h*.76))
            m.join(P.lathe([(.14, .008), (0, .0081)], "glass", 20).turned("x", -90*s).at(0, s*.025, h*.76))
            m.join(P.rod((w*.38, s*.06, h*.36), (w*.38, s*.06, h*.62), .012, BRASS, 6))
            m.join(P.box(w*.98, .004, .012, BRASS, 0, (0, s*.027, h*.32)))
    return m


def divider(ship, hull, at, z0, z1, doors=(), along=False, span=None, inset=.12, mats=("walnut", "walnut"), thick=.1, solid=True, dado=None):
    """Wall across the ship at s = at, or lengthwise at x = at over span (s0, s1) when along.
    dado: walnut only up to this height, cream above.
    doors: dicts with name, u (x, or s when along), w, h, joins and optional leaf, slide, airtight."""
    ins = ship.inside
    o = hull.o
    zs = sorted({round(float(z), 4) for z in list(np.linspace(z0, z1, 7))+[z0+d["h"] for d in doors]+([z0+dado] if dado else [])})
    if along:
        ext = lambda z: (span[0], span[1])
        p3 = lambda u, z, k: (at+k*thick/2, u-o, z)
    else:
        lim = span or (-99, 99)
        ext = lambda z: (max(lim[0], -max(.05, hull.half_width(at, z, inset))), min(lim[1], max(.05, hull.half_width(at, z, inset))))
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
        fr = P.door_frame(d["w"], d["h"], thick+.05, BRASS if d.get("leaf", True) else "walnut", min(.06, max(.015, (z1-top)*.9)))
        pos = p3(d["u"], z0, 0)
        turn = (lambda m: m.turned("z", 90)) if along else (lambda m: m)
        ins.join(turn(fr).at(*pos))
        if d.get("leaf", True):
            part = ship.part(d["name"], pos, where="inside")
            part.join(turn(door_leaf(d["w"]-.01, d["h"]-.01)))
            ship.moves(part, d["name"], slide=d.get("slide", 1)*(d["w"]+.02), axis="y" if along else "x")
            ship.door(d["name"], pos, (d["w"], d["h"]), d["joins"], d.get("airtight", False))
            ship.solid(p3(d["u"], z0+d["h"]/2, 0), size(d["w"], d["h"]), door=d["name"])
    if solid and hi-x > .02:
        ship.solid(p3((x+hi)/2, (z0+z1)/2, 0), size(hi-x, z1-z0))


# ---------------------------------------------------------------- furniture: faces +Y, stands on z = 0
def put(ship, mesh, x, y, z, turn=0, solid=None, part=None):
    """Place furniture inside. solid: (width, depth, height) of the box people bump into, before turning."""
    (part or ship.inside).join(mesh.moved(chain(T(x, y, z), rot("z", turn))))
    if solid:
        ship.solid((x, y, z+solid[2]/2), solid, rot("z", turn) if turn % 180 else None, "furniture")


def cushion(sx, sy, sz, mat, at):
    return P.box(sx, sy, sz, mat, min(sx, sy, sz)*.3, at)


def armchair(mat=LEATHER):
    m = cushion(.56, .56, .16, mat, (0, .04, .36))
    n = 5
    for k in range(n):                                             # fluted back
        a = (k-(n-1)/2)/n*1.5
        m.join(cushion(.15, .13, .52, mat, (0, 0, 0)).turned("z", math.degrees(-a)*.55).at(math.sin(a)*.34, -.30+(1-math.cos(a))*.30, .60))
    for s in (-1, 1):
        m.join(cushion(.13, .62, .40, mat, (s*.35, .02, .38)))
        for y in (-.24, .26):
            m.join(P.cyl(.014, .18, "walnut", 8, r2=.02).at(s*.32, y, 0))
    return m.join(P.box(.70, .60, .05, "walnut", .01, (0, 0, .2)))


def sofa(length=1.9, mat=LEATHER):
    m = P.box(length, .74, .06, "walnut", .015, (0, 0, .17))
    n = max(2, round(length/.65))
    w = (length-.3)/n
    for k in range(n):
        x = (k-(n-1)/2)*w
        m.join(cushion(w-.015, .60, .17, mat, (x, .06, .30)))
        for j in range(3):
            m.join(cushion(w/3-.004, .16, .46, mat, (x+(j-1)*w/3, -.28, .60)))
    for s in (-1, 1):
        m.join(cushion(.15, .72, .38, mat, (s*(length/2-.075), .01, .36)))
        m.join(P.cyl(.02, .15, BRASS, 8).at(s*(length/2-.12), .28, 0)).join(P.cyl(.02, .15, BRASS, 8).at(s*(length/2-.12), -.28, 0))
    return m.join(cushion(.34, .12, .34, GREEN, (length/2-.42, -.12, .54)).turned("y", 0))


def ring_sofa(r=1.6, a0=200, a1=340, mat=CREAM):
    """Curved sofa round the origin, its walnut back outside. Angles in degrees from +X."""
    m = Mesh()
    n = max(3, round((a1-a0)/(12 if fine() else 30)))
    prof = [((r-.42, .12), (r-.42, .42), mat), ((r-.42, .42), (r-.02, .42), mat), ((r-.02, .42), (r+.03, .80), mat),
            ((r+.03, .80), (r+.17, .80), mat), ((r+.17, .80), (r+.17, .05), "walnut"), ((r+.17, .05), (r-.38, .05), DARK), ((r-.38, .05), (r-.42, .12), "walnut")]
    ang = np.radians(np.linspace(a0, a1, n+1))
    for (ra, za), (rb, zb), mt in prof:
        v = [(q*math.cos(t), q*math.sin(t), z) for t in ang for q, z in ((ra, za), (rb, zb))]
        m.add(v, [(2*i, 2*i+1, 2*i+3, 2*i+2) for i in range(n)], mt, smooth=True)
    for t, s in ((ang[0], 1), (ang[-1], -1)):
        v = [(q*math.cos(t), q*math.sin(t), z) for (q, z), _, _ in prof]
        f = tuple(range(len(v)))
        m.add(v, [f if s > 0 else f[::-1]], "walnut")
    return m


def solid_arc(ship, x, y, z, r, a0, a1, deep=.6, high=.8):
    n = max(2, round((a1-a0)/30))
    for k in range(n):
        a = math.radians(a0+(a1-a0)*(k+.5)/n)
        rr = r-.12
        ship.solid((x+rr*math.cos(a), y+rr*math.sin(a), z+high/2), (deep, rr*math.radians((a1-a0)/n)*1.05, high), rot("z", math.degrees(a)), "furniture")


def table(r=.45, h=.45, top="walnut", stem=BRASS):
    m = P.lathe([(r-.02, h-.035), (r, h-.02), (r, h-.006), (r-.01, h), (0, h)], top, 28)
    m.join(P.lathe([(0, h-.0351), (r-.02, h-.035)], top, 28))
    return m.join(P.lathe([(r*.5, 0), (r*.48, .02), (r*.14, .05), (.03, .14), (.026, h*.8), (.07, h-.035)], stem, 18))


def lamp(h=.42, r=.15):
    """Table lamp with a cream shade."""
    m = P.lathe([(.07, 0), (.07, .015), (.02, .03), (.03, .10), (.014, .16), (.012, h*.62)], BRASS, 14)
    m.join(P.lathe([(r, h*.55), (r*.62, h)], "lightwarm", 20))
    return m.join(P.lathe([(r*.62, h), (r, h*.55)], SHADE, 20))


def place_setting():
    m = P.lathe([(.12, 0), (.125, .012), (0, .008)], CHINA, 16)
    return m.join(P.lathe([(.03, 0), (.004, .008), (.004, .08), (.032, .11), (.03, .17)], "glassclear", 10).at(.15, .08, 0))


def bottles(n=8, seed=1, w=.9):
    rng = np.random.default_rng(seed)
    m = Mesh()
    for k in range(n):
        c = (BOTTLE, pal("#5A2A16", .1), pal("#7C5A22", .12), pal("#C9C2A8", .1))[int(rng.integers(4))]
        h = .22+.08*rng.random()
        m.join(P.lathe([(.034, 0), (.036, h*.6), (.013, h*.78), (.013, h)], c, 8, True, True).at((k-(n-1)/2)*w/n, 0, 0))
    return m


def sideboard(w=1.2, h=.8, d=.42, top=MARBLE):
    m = P.box(w, d, h-.1, "walnut", .012, (0, 0, h/2+.02))
    m.join(P.box(w+.03, d+.03, .035, top, .01, (0, 0, h-.015)))
    m.join(P.box(w-.06, d-.08, .07, DARK, 0, (0, 0, .035)))
    n = max(1, round(w/.5))
    for k in range(n):
        x = (k-(n-1)/2)*w/n
        m.join(P.box(w/n-.03, .01, h-.2, "walnut", .004, (x, d/2+.004, h/2+.02)))
        if fine():
            m.join(P.rod((x+w/n*.36, d/2+.025, h*.42), (x+w/n*.36, d/2+.025, h*.68), .008, BRASS, 6))
    return m


def bar(w=2.2):
    """Counter with a marble top and a back shelf of bottles. The counter faces +Y."""
    m = P.box(w, .5, 1.0, "slats", .01, (0, 0, .52)).join(P.box(w+.06, .58, .05, MARBLE, .012, (0, .01, 1.06)))
    m.join(P.rod((-w/2, .34, .2), (w/2, .34, .2), .02, BRASS, 8))
    return m.join(P.box(w, .01, .03, "lightwarm", 0, (0, .262, .98)))


def shelf(w=1.6, rows=2, seed=3):
    m = P.box(w, .03, rows*.42+.1, "walnut", 0, (0, 0, (rows*.42+.1)/2))
    for k in range(rows):
        m.join(P.box(w, .16, .025, "walnut", .004, (0, .09, .06+k*.42))).join(P.box(w*.96, .012, .012, "lightwarm", 0, (0, .165, .052+k*.42)))
        if fine():
            m.join(bottles(round(w/.11), seed+k, w*.95).at(0, .09, .075+k*.42))
    return m


def stool(mat=LEATHER, h=.74):
    m = P.lathe([(.18, 0), (.17, .02), (.03, .04), (.024, h-.1)], BRASS, 16)
    return m.join(P.lathe([(0, h-.1), (.17, h-.1), (.19, h-.05), (.17, h), (0, h+.01)], mat, 16))


def rug(w, l, border=.16):
    """Lies on the floor. Rings run in the middle, a plain band with a copper line round the edge."""
    m = P.slab(P.rounded(w, l, .25), 0, .012, pal("#2C3532", .95))
    a, b = P.rounded(w-border*2, l-border*2, .18), P.rounded(w-border*2-.03, l-border*2-.03, .17)
    m.join(P.ring(a, b, .012, .0135, pal("#9C5C38", .8)))
    return m.join(P.slab(b, .0125, .014, "rug"))


def bed(w=1.4, l=2.0):
    """Head at -Y."""
    m = P.box(w+.08, l+.06, .26, "walnut", .02, (0, 0, .2)).join(P.box(w+.16, .08, .95, "walnut", .02, (0, -l/2-.03, .52)))
    m.join(cushion(w, l, .2, CHINA, (0, 0, .42)))
    m.join(cushion(w+.03, l*.62, .1, GREEN, (0, l*.18, .50))).join(P.box(w+.035, .12, .105, COPPER, .02, (0, -l*.12, .50)))
    for x in ([0] if w < 1.1 else [-w/4, w/4]):
        m.join(cushion(min(.6, w*.45), .36, .13, CREAM, (x, -l/2+.24, .57)))
    n = max(3, round(w/.24))
    for k in range(n):
        m.join(cushion(w/n-.01, .07, .42, LEATHER, ((k-(n-1)/2)*w/n, -l/2+.04, .80)))
    return m


def wardrobe(w=1.0, h=2.0, d=.5):
    m = P.box(w, d, h, "walnut", .012, (0, 0, h/2))
    for s in (-1, 1):
        m.join(P.box(w/2-.03, .012, h-.16, "slats", .004, (s*w/4, d/2+.005, h/2+.02)))
        m.join(P.rod((s*.05, d/2+.03, h*.42), (s*.05, d/2+.03, h*.58), .009, BRASS, 6))
    return m


def basin(w=.8, mirror=True):
    m = sideboard(w, .84, .44)
    m.join(P.lathe([(.05, .02), (.17, .09), (.19, .12), (.175, .12), (.15, .085), (0, .03)], CHINA, 20).at(0, .02, .84))
    m.join(P.tube([(0, -.16, .84), (0, -.16, 1.08), (0, -.02, 1.08), (0, -.02, 1.03)], .012, BRASS, 8, .05))
    return m if not mirror else m.join(P.box(w*.8, .02, .7, pal("#C8D0D2", .04, 1), .005, (0, -.2, 1.5))).join(P.box(w*.8, .015, .025, "lightwarm", 0, (0, -.185, 1.88)))


def toilet():
    m = P.lathe([(.12, 0), (.14, .05), (.13, .2), (.2, .38), (.2, .42), (0, .42)], CHINA, 20)
    return m.join(P.box(.42, .16, .36, "walnut", .01, (0, -.27, .6)))


def shower(w=.8):
    m = P.box(w, w, .05, MARBLE, .01, (0, 0, .025)).join(P.box(.02, w, 1.95, "glassclear", 0, (w/2, 0, 1.0)))
    m.join(P.tube([(-w/2+.05, -w/2+.05, 1.0), (-w/2+.05, -w/2+.05, 2.0), (-w/2+.3, -w/2+.3, 2.0)], .014, BRASS, 8, .08))
    return m.join(P.cyl(.1, .02, BRASS, 16).at(-w/2+.3, -w/2+.3, 1.97))


def galley(w=2.0, tall=True):
    m = sideboard(w, .92, .58)
    m.join(P.box(.5, .4, .012, BLACK, .003, (w*.25, 0, .928)))
    for x in (-.11, .11):
        m.join(P.lathe([(.075, 0), (.08, .002), (.07, .003)], COPPER, 16).at(w*.25+x, 0, .934))
    m.join(P.lathe([(.08, 0), (.085, .12), (.08, .12)], COPPER, 16).at(w*.25+.11, 0, .936))
    m.join(P.box(.44, .36, .01, STEEL, 0, (-w*.22, 0, .928))).join(P.tube([(-w*.22, -.2, .92), (-w*.22, -.2, 1.2), (-w*.22, -.04, 1.2), (-w*.22, -.04, 1.14)], .012, BRASS, 8, .06))
    if tall:
        m.join(P.box(w, .34, .55, "walnut", .01, (0, -.11, 1.72))).join(P.box(w*.95, .03, .02, "lightwarm", 0, (0, .03, 1.44)))
    return m


def plant(h=.7):
    m = P.lathe([(.13, 0), (.17, .26), (.16, .28), (0, .25)], CHINA, 16)
    rng = np.random.default_rng(4)
    for k in range(9 if fine() else 3):
        a, tilt, l = k*2.4, 14+30*rng.random(), h*(.6+.4*rng.random())
        m.join(P.slab([(-.004, 0), (.004, 0), (.045, l*.5), (0, l), (-.045, l*.5)], -.002, .002, LEAF).turned("x", 90-tilt).turned("z", math.degrees(a)).at(0, 0, .25))
    return m


def halo(r=.7):
    """Ring lamp hanging from the ceiling at z = 0."""
    m = P.lathe([(r-.04, -.16), (r+.02, -.20), (r+.05, -.14), (r, -.10), (r-.04, -.16)], BRASS, 48)
    m.join(P.lathe([(r-.045, -.19), (r+.01, -.206)], "lightwarm", 48).flipped())
    for k in range(3):
        a = k*2.1
        m.join(P.rod((r*math.cos(a), r*math.sin(a), -.12), (r*math.cos(a), r*math.sin(a), 0), .006, BRASS, 5))
    return m


def curtain(h, w=.22):
    """Gathered cloth, facing +Y."""
    n = 14
    v = [(w*(k/(n-1)-.5)*(1 if z else .8), .03*math.sin(k*2.2), z*h) for z in (0, 1) for k in range(n)]
    f = [(k, n+k, n+k+1, k+1) for k in range(n-1)]
    return Mesh().add(v, f+[g[::-1] for g in f], "canvas", smooth=True)


def seat(mat=LEATHER):
    return P.seat(BRASS, mat, mat)


def console(ship, name, x, y, z, w=1.0, h=.78, screens=2, d=.45, tilt=60, prefix="screen"):
    """Walnut helm desk in front of a seat that faces the nose. Screens are parts so the game can draw on them."""
    m = P.box(w, d, .06, "walnut", .02, (0, 0, h)).join(P.box(w-.1, .06, h, "slats", .01, (0, d*.35, h/2)))
    m.join(P.rod((-w/2, -d/2, h), (w/2, -d/2, h), .018, BRASS, 8))
    sw = min(.42, (w-.1)/screens-.03)
    sh = sw*.62
    for k in range(screens):
        sx = (k-(screens-1)/2)*(sw+.05)
        c = chain(T(sx, d*.18, h+.05+sh/2), rot("x", tilt+15))
        m.join(P.box(sw+.04, sh+.04, .03, "walnut", .008, (0, 0, -.018)), c)
        m.join(P.ring(P.rounded(sw+.03, sh+.03, .02), P.rounded(sw, sh, .015), -.004, .006, BRASS), c)
        p = c @ np.array((0, 0, .002, 1))
        part = ship.part(f"{prefix}_{name}_{k+1}", (x+p[0], y+p[1], z+p[2]), where="inside")
        part.add([(-sw/2, -sh/2, 0), (sw/2, -sh/2, 0), (sw/2, sh/2, 0), (-sw/2, sh/2, 0)], [(0, 1, 2, 3)], "screen")
        part.v = [tuple((rot("x", tilt+15) @ np.r_[q, 1])[:3]) for q in part.v]
        ship.screen(f"{prefix}_{name}_{k+1}", part, (round(sw, 3), round(sh, 3)))
    if fine():
        for k in range(int(w/.09)):
            m.join(P.cyl(.012, .03, BRASS if k % 3 else COPPER, 8).at(-w/2+.06+k*.09, -d*.32, h+.03))
    put(ship, m, x, y, z, 0, (w, d, h+.1))


def yoke(ship, x, y, z, name="stick"):
    p = ship.part(name, (x, y, z), where="inside")
    p.join(P.rod((0, 0, 0), (0, -.06, .16), .014, BRASS, 8))
    p.join(P.tube([(-.13, -.05, .27), (-.14, -.06, .17), (0, -.06, .15), (.14, -.06, .17), (.13, -.05, .27)], .016, "walnut", 8, .05))
    ship.moves(p, "stick", turn=14, axis="x")


KIT = {   # part: (label colour, shape)
    "reactor": "drum", "cooler": "fins", "shield": "coil", "drive": "drum", "air": "bottles", "scanner": "box", "engines": "pipes", "tanks": "bottles"}


def machine(kind, w=.7, h=1.5, d=.5):
    """One of the eight parts a crew can reach: a walnut-edged cabinet with the working part behind a rail. Faces +Y."""
    m = P.box(w, .04, h, IVORY, .01, (0, -d/2+.02, h/2))
    for s in (-1, 1):
        m.join(P.box(.035, d, h, "walnut", .008, (s*(w/2-.0175), 0, h/2)))
    m.join(P.box(w-.07, d-.04, .09, "walnut", .008, (0, 0, .045))).join(P.box(w-.07, d-.04, .04, "walnut", .008, (0, 0, h-.02)))
    m.join(P.box(w*.8, .012, .02, "lightwarm", 0, (0, d*.2, h-.045)))
    sh, r, ch = KIT[kind], min(w*.33, d*.36), h-.45
    if sh == "drum":
        m.join(P.lathe([(r*.7, .12), (r, .2), (r, .12+ch*.8), (r*.7, .12+ch*.9), (0, .12+ch*.92)], BRASS if kind == "reactor" else "darkmetal", 24))
        for k in range(3):
            m.join(P.lathe([(r, 0), (r*1.07, .01), (r*1.07, .04), (r, .05)], COPPER, 24).at(z=.3+k*ch*.25))
        m.join(P.lathe([(r*.35, 0), (r*.35, .03), (0, .03)], "lightamber", 12).turned("x", -90).at(0, r*.98, .3+ch*.3))
    elif sh == "fins":
        for k in range(9 if fine() else 3):
            m.join(P.box(w-.14, d*.6, .018, COPPER, 0, (0, 0, .2+k*ch*.09)))
        for s in (-1, 1):
            m.join(P.rod((s*w*.25, 0, .12), (s*w*.25, 0, .15+ch*.85), .025, BRASS, 8))
    elif sh == "coil":
        m.join(P.cyl(r*.5, ch*.85, "darkmetal", 16).at(z=.12))
        for k in range(7 if fine() else 2):
            t = [(r*math.cos(a), r*math.sin(a), 0) for a in np.linspace(0, 2*math.pi, 17)]
            m.join(P.tube(t, .022, COPPER, 6).at(z=.22+k*ch*.11))
    elif sh == "bottles":
        for s in (-1, 1):
            m.join(P.lathe([(0, .12), (r*.5, .16), (r*.55, .22), (r*.55, .12+ch*.7), (r*.3, .12+ch*.8), (0, .12+ch*.82)], IVORY if kind == "air" else COPPER, 18).at(s*w*.2, 0, 0))
            m.join(P.tube([(s*w*.2, 0, .1+ch*.8), (s*w*.2, 0, .2+ch*.86), (0, -d*.3, .2+ch*.86)], .014, BRASS, 6, .04))
    elif sh == "pipes":
        for k in range(4):
            x = (k-1.5)*w*.18
            m.join(P.tube([(x, -d*.2, .1), (x, 0, .1+ch*.3), (x, 0, .1+ch*.7), (x, -d*.3, .1+ch*.9)], .03, (BRASS, COPPER)[k % 2], 10, .1))
            m.join(P.lathe([(.055, 0), (.06, .02), (.055, .04)], IVORY, 12).at(x, 0, .1+ch*.5))
    else:
        for k in range(4):
            m.join(P.box(w-.12, d*.55, ch*.17, DARK, .008, (0, 0, .24+k*ch*.22))).join(P.box(w*.5, .008, .015, "lightgreen", 0, (0, d*.28, .24+k*ch*.22)))
    m.join(P.rod((-w/2+.04, d/2-.03, h*.62), (w/2-.04, d/2-.03, h*.62), .012, BRASS, 8))          # rail
    if fine():                                                     # shelf of eight glass fuses and a name plate
        for k in range(8):
            m.join(P.cyl(.011, .07, "lightamber" if k != 5 else "glass", 6).at((k-3.5)*w*.09, d/2-.06, h-.2))
        m.join(P.box(w-.08, .06, .02, "walnut", 0, (0, d/2-.06, h-.21))).join(P.box(.22, .006, .05, BRASS, 0, (0, d/2-.02, h*.62-.05)))
    return m


def bay(ship, kind, x, y, z, turn=0, w=.7, h=1.5, d=.5):
    """Put a machine in place with its solid and the point the crew use."""
    put(ship, machine(kind, w, h, d), x, y, z, turn, (w, d, h))
    f = rot("z", turn)[:3, :3] @ np.array((0, 1, 0))
    p = np.array((x, y, z+1.0))+f*d/2
    ship.term(f"term_{kind}", tuple(p), kind, tuple(f), 1.2)


def light(ship, name, x, y, z, energy=.6, reach=5, spot=True, color="#FFD9A8"):
    """A lamp for the game, with a small brass downlight to go with it."""
    if spot and fine():
        ship.inside.join(P.lathe([(.07, 0), (.07, -.012), (.045, -.014)], BRASS, 16).flipped().at(x, y, z))
        ship.inside.join(P.lathe([(.045, -.012), (0, -.0121)], "lightwarm", 16).flipped().at(x, y, z))
    ship.lamp(name, (x, y, z-(1 if reach > 10 else .22)), color, energy, reach)   # lower in tall rooms, or it only lights the ceiling


# ---------------------------------------------------------------- bigger ships: stairs, rails, hatches, cabins
def stairs(ship, x, y, z, rise, run, w=1.0, turn=0, tread="walnut", rails=True):
    """Open stair with walnut treads going up along +Y (before turning) from (x, y, z), and its ramp to walk on."""
    m = P.steps(rise, run, w, max(3, round(rise/.2)), tread, BRASS, rails)
    m = chain(T(x, y, z), rot("z", turn)), m
    ship.inside.join(m[1], m[0])
    a = math.degrees(math.atan2(rise, run))
    c = m[0] @ np.array((0, run/2, rise/2, 1)) - np.array((0, 0, .05/math.cos(math.radians(a)), 0))
    ship.solid(tuple(c[:3]), (w, math.hypot(rise, run)+.1, .1), chain(rot("z", turn), rot("x", a)), "ramp")


def rail(ship, pts, z, h=1.0, glass=True):
    """Brass handrail with glass below it, along (x, y) points on the floor at z."""
    ship.inside.join(P.rail([(a, b, z+h) for a, b in pts], .02, BRASS, True, z))
    for (a, b), (c, d) in zip(pts, pts[1:]):
        L = math.hypot(c-a, d-b)
        t = math.degrees(math.atan2(d-b, c-a))
        if glass:
            ship.inside.join(P.box(L-.06, .01, h-.2, "glassclear", 0, (0, 0, .1+(h-.2)/2)).moved(chain(T((a+c)/2, (b+d)/2, z), rot("z", t))))
        ship.solid(((a+c)/2, (b+d)/2, z+h/2), (L, .06, h), rot("z", t))


def dock_ring(ship, hull, s, q, r=.62):
    """Round docking hatch, closed: brass ring, ivory lid, small port and a lever like a clock hand."""
    p, o = np.array(hull.point(s, q)), np.array(hull.point(s, q, 1.0))
    n = (o-p)/np.linalg.norm(o-p)
    m = P.lathe([(r*1.14, -.25), (r*1.14, .02), (r*1.08, .05), (r, .05), (r*.98, .02)], BRASS, 40)
    m.join(P.lathe([(r*.98, .02), (r*.8, .035), (r*.26, .045)], IVORY, 40)).join(P.lathe([(r*.26, .045), (r*.24, .06), (r*.18, .06), (r*.17, .04)], BRASS, 24))
    m.join(P.lathe([(r*.17, .041), (0, .042)], "glass", 20))
    if detail() < 2:
        for a in (20, 140, 260):
            m.join(P.box(r*.5, .05, .03, BRASS, .008, (r*.56, 0, .055)).turned("z", a))
    sag = max(0, float((p-np.mean([hull.point(s, q+d*r/hull.perimeter(s)) for d in (-1, 1)], 0))@n))      # sit proud of a curved hull
    ship.outside.join(m.moved(P.between(p-n*sag*.1, p+n)))


def dining_table(l=2.4, w=1.0):
    m = P.box(w, l, .05, "walnut", .015, (0, 0, .735))
    for s in (-1, 1):
        m.join(P.lathe([(.3, 0), (.28, .02), (.06, .06), (.05, .6), (.16, .71)], BRASS, 20).at(0, s*l*.28, 0))
        m.join(lamp(.34, .1).at(0, s*l*.22, .76))
    return m


def dining(ship, x, y, z, l=2.4, w=1.0, seats=3, turn=0):
    """Long table laid for dinner, chairs down both sides."""
    m = dining_table(l, w)
    for k in range(seats):
        yy = (k-(seats-1)/2)*l/seats
        for s in (-1, 1):
            m.join(chair().turned("z", 90*s).at(s*(w/2+.18), yy, 0))
            if fine():
                m.join(place_setting().turned("z", 90*s).at(s*(w/2-.2), yy, .76))
    put(ship, m, x, y, z, turn, (w+.9, l, .8))


def chair(mat=LEATHER):
    """Dining chair facing +Y, light enough to use by the dozen."""
    m = P.box(.44, .44, .08, mat, .025, (0, 0, .45)).join(P.box(.42, .06, .42, mat, .025).turned("x", 8).at(0, -.23, .74))
    for a in (-1, 1):
        for b in (-1, 1):
            m.join(P.rod((a*.19, b*.19, 0), (a*.17, b*.17, .42), .012, BRASS, 5))
    return m


def picture(ship, x, y, z, turn, w=.8, h=.55, seed=1):
    """Framed landscape: bands of dusk colour, painted flat."""
    rng = np.random.default_rng(seed)
    m = P.box(w+.07, .03, h+.07, BRASS, .008)
    cols = ("#2E3A4A", "#6B5A62", "#B9805A", "#D9A873", "#5B3A2C", "#2A2320")
    e = np.r_[0, np.sort(rng.random(5)), 1]
    for a, b, c in zip(e, e[1:], cols[::-1]):
        m.join(P.box(w, .006, h*(b-a), pal(c, .7), 0, (0, .017, -h/2+h*(a+b)/2)))
    ship.inside.join(m.moved(chain(T(x, y, z), rot("z", turn))))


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
