"""Reefwright's own shapes, shared by the Fry, Conger and Shoal.

Everything is grown: overlapping ceramic scales, scalloped wings with copper skin between ribs,
round-cornered openings, and rooms made of ribbed chambers. A `surf` below is any function
(u, v, out) -> point; `out` pushes away from the solid side.
"""
import math
import numpy as np
from shipkit import Atlas, Hull, Mesh, T, chain, detail, fine, prims as P, rot
from shipkit.loft import pchip
from shipkit.mats import BLACK, COPPER, DARK, STEEL, pal

BONE, EDGE, SKIN, COOL = "#D2CCBD", "#4A4744", "#9C5C38", "#DDF0F2"
CUSHION, AMBER, INK = pal("#3E4548", .8), pal("#B9772F", .4), pal(EDGE, .6)
SIDES = ((1, "right"), (-1, "left"))


# ---------------------------------------------------------------- small helpers
def facing(m, ref, away=True):
    """Turn a sheet over if most of it looks the wrong way. ref is a point on its inner side (or outer, away=False)."""
    s = 0.0
    for idx, *_ in m.f:
        a, b, c = (np.asarray(m.v[i]) for i in (idx[0], idx[1], idx[-1]))
        s += float(np.dot(np.cross(b-a, c-a), (a+b+c)/3-np.asarray(ref)))
    return m if (s > 0) == away else m.flipped()


def sheet(surf, us, vs, mat, uv=None, out=0.0, smooth=True, ref=None):
    """Grid on a surface. out may be a number or a function (i, j) of the grid indices."""
    f = out if callable(out) else (lambda i, j: out)
    v = [surf(u, w, f(i, j)) for i, u in enumerate(us) for j, w in enumerate(vs)]
    n = len(vs)
    q = [(i*n+j, i*n+j+1, (i+1)*n+j+1, (i+1)*n+j) for i in range(len(us)-1) for j in range(n-1)]
    uvs = [[uv(us[k//n], vs[k % n]) for k in face] for face in q] if uv else None
    m = Mesh().add(v, q, mat, uvs, smooth)
    return facing(m, surf(us[len(us)//2], vs[n//2], -1.0) if ref is None else ref)


def strip(a, b, mat, ref, away=False, smooth=True, closed=True, uv=None):
    """Band between two lines with the same number of points, seen from ref unless away."""
    n = len(a)
    f = [(k, (k+1) % n, n+(k+1) % n, n+k) for k in range(n if closed else n-1)]
    uvs = [[uv[k] for k in q] for q in f] if uv else None
    return facing(Mesh().add(list(a)+list(b), f, mat, uvs, smooth), ref, away)


def fill(pts, mat, ref, away=True):
    """Flat cap inside a loop."""
    return facing(Mesh().add(pts, [tuple(range(len(pts)))], mat), ref, away)


def limb(points, radii, mat, n=8):
    """Tapered round bar with round ends."""
    p = [np.asarray(q, float) for q in points]
    r = radii if hasattr(radii, "__len__") else [radii]*len(p)
    n = max(4, n if fine() else n//2)
    up, rings = None, []
    for i, c in enumerate(p):
        d = p[min(i+1, len(p)-1)]-p[max(i-1, 0)]
        d = d/(np.linalg.norm(d) or 1)
        if up is None:
            up = np.cross(d, (0, 0, 1) if abs(d[2]) < .9 else (1, 0, 0))
        up = up-d*np.dot(up, d)
        up /= np.linalg.norm(up)
        w = np.cross(d, up)
        rings += [c+r[i]*(math.cos(t)*up+math.sin(t)*w) for t in np.linspace(0, 2*math.pi, n, endpoint=False)]
    e = (len(p)-1)*n
    f = [(i*n+k, i*n+(k+1) % n, (i+1)*n+(k+1) % n, (i+1)*n+k) for i in range(len(p)-1) for k in range(n)]
    m = Mesh().add(rings, f, mat, smooth=True)
    m.f += [(tuple(range(n))[::-1], mat, True, None), (tuple(range(e, e+n)), mat, True, None)]
    return m


def oval(n_sharp, count):
    """Round-cornered loop in -1..1, and the matching points on the square around it."""
    out = []
    for t in np.linspace(0, 2*math.pi, count, endpoint=False):
        c, s = math.cos(t), math.sin(t)
        k = max(abs(c), abs(s))
        out.append(((math.copysign(abs(c)**(2/n_sharp), c), math.copysign(abs(s)**(2/n_sharp), s)), (c/k, s/k)))
    return [a for a, _ in out], [b for _, b in out]


class Opening:
    """A round-cornered hole in a surface, described by the square cell (u0, u1, v0, v1) it is cut from."""

    def __init__(self, surf, cell, sharp=4, scale=.92, count=32):
        self.surf, self.cell = surf, cell
        self.count = count if fine() else count//2
        self.loop, self.square = oval(sharp, self.count)
        self.scale = scale
        self.mid = ((cell[0]+cell[1])/2, (cell[2]+cell[3])/2)
        self.half = ((cell[1]-cell[0])/2, (cell[3]-cell[2])/2)

    def uvw(self, p, k=1.0):
        return self.mid[0]+self.half[0]*p[0]*k, self.mid[1]+self.half[1]*p[1]*k

    def ring(self, k=1.0, out=0.0, square=False):
        """Points of the loop scaled by k, pushed out."""
        return [self.surf(*self.uvw(p, k*(1 if square else self.scale)), out) for p in (self.square if square else self.loop)]

    def collar(self, mat, uv=None, lift=.03, depth=.12, inner=None):
        """The raised lip that turns the square cell into a round hole."""
        ref = self.surf(*self.mid, -1.0)
        U = lambda k, sq=False: [uv(*self.uvw(p, k*(1 if sq else self.scale))) for p in (self.square if sq else self.loop)] if uv else None
        both = lambda a, b: a+b if uv else None
        m = strip(self.ring(1.03, -.012, True), self.ring(1.06, lift), mat, ref, True, uv=both(U(1.03, True), U(1.06)))
        m.join(strip(self.ring(1.06, lift), self.ring(1, lift*.8), mat, ref, True, uv=both(U(1.06), U(1))))
        return m.join(strip(self.ring(1, lift*.8), self.ring(1, -depth), inner or "bone", self.surf(*self.mid, -depth/2)))

    def disc(self, mat, out=0.0, k=.985, uv=None, rings=4, away=True):
        """The hole filled in, following the surface."""
        ks = np.linspace(0, k, (rings if detail() < 2 else 1)+1)[1:]
        c = self.surf(*self.mid, out)
        v, uvs, n = [c], [uv(*self.mid)] if uv else None, self.count
        for q in ks:
            v += self.ring(q, out)
            if uv:
                uvs += [uv(*self.uvw(p, q*self.scale)) for p in self.loop]
        f = [(0, 1+j, 1+(j+1) % n) for j in range(n)]
        f += [(1+i*n+j, 1+(i+1)*n+j, 1+(i+1)*n+(j+1) % n, 1+i*n+(j+1) % n) for i in range(len(ks)-1) for j in range(n)]
        return facing(Mesh().add(v, f, mat, uvs, True), self.surf(*self.mid, -1.0 if out > -.9 else out-1), away)

    def leaf(self, mat, uv, thick=.06, inner="bone"):
        """A door that fits the hole: outside, inside and edge."""
        m = self.disc(mat, 0, uv=uv)
        if detail() < 2:
            m.join(self.disc(inner, -thick, away=False))
            m.join(strip(self.ring(.985), self.ring(.985, -thick), inner, self.surf(*self.mid, -thick/2), True))
        return m


# ---------------------------------------------------------------- scales
class Scale:
    """One plate: leading edge at u0, rounded trailing edge at u1, from v0 to v1."""
    def __init__(self, u0, u1, v0, v1, tone):
        self.u0, self.u1, self.v0, self.v1, self.tone = u0, u1, v0, v1, tone

    def rear(self, w):
        """Trailing edge at w in -1..1."""
        return self.u1-(self.u1-self.u0)*.45*(1-math.sqrt(max(0, 1-abs(w)**2.6*.97)))

    def outline(self, n=9):
        ws = np.linspace(-1, 1, n)
        mid, h = (self.v0+self.v1)/2, (self.v1-self.v0)/2
        return [(self.u0, self.v0)]+[(self.rear(w), mid+h*w) for w in ws]+[(self.u0, self.v1)]


def rows(u0, u1, v0, v1, nu, nv, seed, lap=1.5, taper=None):
    """Staggered rows of scales from the leading end u0 to the trailing end u1."""
    rng = np.random.default_rng(seed)
    out = []
    du, dv = (u1-u0)/nu, (v1-v0)/nv
    for i in range(nu):                                        # no two rows line up, no two plates match
        cut = [v0+dv*(j+(i % 2)*.5+rng.uniform(-.17, .17)) for j in range(nv+1)]
        cut = [v0]+[c for c in cut if v0+dv*.35 < c < v1-dv*.35]+[v1]
        for lo, hi in zip(cut, cut[1:]):
            out.append(Scale(u0+du*i, u0+du*(i+lap+rng.uniform(-.28, .28)), lo, hi, float(rng.normal(0, 1))))
    return out


def clear(scales, holes, mu=0.0, mv=0.0):
    """Drop scales that would cover an opening (u0, u1, v0, v1)."""
    def hit(s, h):
        a, b = sorted((s.u0, s.u1))
        return a < h[1]+mu and b > h[0]-mu and s.v0 < h[3]+mv and s.v1 > h[2]-mv
    return [s for s in scales if not any(hit(s, h) for h in holes)]


def lay(surf, scales, uv, height):
    """The scales as real plates, each trailing edge standing proud of the next one."""
    m = Mesh()
    if detail() == 2:
        return m
    nv, nu = (7, 4) if fine() else (5, 2)
    ws = np.linspace(-1, 1, nv)
    for s in scales:
        mid, h = (s.v0+s.v1)/2, (s.v1-s.v0)/2*.985
        pts, uvs = [], []
        for i in range(nu+1):
            t = i/nu
            for w in ws:
                u, v = s.u0+(s.rear(w)-s.u0)*t, mid+h*w
                pts.append(surf(u, v, height*(.05+.95*t)*(1-.55*abs(w)**4)))
                uvs.append(uv(u, v))
        for w in ws:
            pts.append(surf(s.rear(w), mid+h*w, -.02))
            uvs.append(uv(s.rear(w), mid+h*w))
        f = [(i*nv+j, i*nv+j+1, (i+1)*nv+j+1, (i+1)*nv+j) for i in range(nu+1) for j in range(nv-1)]
        m.join(facing(Mesh().add(pts, f, "paint", uvs, True), surf((s.u0+s.u1)/2, mid, -1.0)))
    return m


def paint_scales(reg, scales, color=BONE, strength=1.0, ribs=7, dark="#5E584D", heat=None):
    """Tone, growth lines and grime for each plate, laid from the overlapped end first. heat: how much they glow on a hot entry."""
    rng = reg.at.rng
    for s in reversed(scales):                                 # trailing plates first: the one in front lies on top
        t, o = s.tone*.085*strength, s.outline(13)
        reg.poly(o, color, rough=float(np.clip(.52+rng.normal(0, .05), .4, .7)), heat=heat)
        reg.poly(o, "#FFFFFF" if t > 0 else dark, alpha=min(abs(t), .2))
        mid, h = (s.v0+s.v1)/2, (s.v1-s.v0)/2
        for w in np.linspace(-.8, .8, ribs):
            reg.line([(s.u0, mid+h*w*.45), ((s.u0+s.u1)/2, mid+h*w*.8), (s.rear(w), mid+h*w)], 1.2, dark, height=-1.6, alpha=.16*strength)
        e = o[1:-1]
        reg.line(e, 7, dark, alpha=.16*strength)
        reg.line(e, 1.8, "#2E2B27", rough=.8, height=-3, alpha=.6)


def cracks(reg, n, a, b, size, seed, color="#3A352E"):
    """Fine branching cracks. Reefwright cracks instead of rusting."""
    rng = np.random.default_rng(seed)
    for _ in range(n):
        p, h = np.array([rng.uniform(*a), rng.uniform(*b)]), rng.uniform(0, 2*math.pi)
        line = [tuple(p)]
        for _ in range(int(rng.integers(3, 8))):
            h += rng.normal(0, .6)
            p = p+np.array([math.cos(h)*size[0], math.sin(h)*size[1]])
            line.append(tuple(p))
        reg.line(line, .9, color, height=-2, alpha=.55)


# ---------------------------------------------------------------- wings and fins
class Wing:
    """table rows: t, x, y of leading edge, y of trailing edge, z of the middle, half thickness.
    Built for starboard; `side` -1 mirrors. m places a fin. ribs are the t values of the ribs."""

    def __init__(self, table, ribs, scallop, m=None):
        a = np.asarray(table, float)
        self.f = [pchip(a[:, 0], a[:, k]) for k in range(1, 6)]
        self.ribs, self.scallop, self.m = list(ribs), scallop, m

    def raw(self, c, t, out=0.0, up=1):
        x, le, te, z, h = (float(f(t)) for f in self.f)
        r = self.ribs
        for a, b in zip(r, r[1:]):
            if a <= t <= b:
                te += min(self.scallop, .22*(le-te))*max(0, math.sin(math.pi*(t-a)/(b-a)))**.8
        q = min(max(c, 0), 1)
        s = 10*(.2969*math.sqrt(q)-.126*q-.3516*q*q+.2843*q**3-.1015*q**4)
        p = np.array([x, le+(te-le)*c, z+up*(h*s+.004+out)])
        if out and q < .06:                                    # round the leading edge
            p[1] += out*(1-q/.06)*.8
        return p

    def point(self, c, t, out=0.0, up=1, side=1):
        p = self.raw(c, t, out, up)
        if self.m is not None:
            p = (self.m @ np.r_[p, 1])[:3]
        return (side*p[0], p[1], p[2])

    def surf(self, up=1, side=1):
        return lambda c, t, out=0.0: self.point(c, t, out, up, side)

    def ts(self, lo, hi, step):
        keep = sorted({round(v, 5) for v in [lo, hi]+[r for r in self.ribs if lo < r < hi]})
        out = []
        for a, b in zip(keep, keep[1:]):
            out += list(np.linspace(a, b, max(1, round((b-a)/step))+1))[:-1]
        return out+[keep[-1]]


def build_wing(ship, w, top, under, *, name, t_flaps, c_gill=(.44, .68), c_hinge=.82, scales=(), scale_h=.03, rib_r=.05,
               flap="flap", gills=True, copper=True, only=None, flap_turn=28, gill_turn=-42, lag=.4):
    """A pair of wings: ceramic front, heat gills that lift, copper skin, ribs and flaps.
    top and under are the painted regions, (c, t) in 0..1."""
    lod = detail()
    dt = (.012, .03, .08)[lod]
    cs = [np.r_[0, .004, .015, .04, .08, .15, .24, .34, c_gill[0]], np.r_[0, .02, .1, .25, c_gill[0]], np.r_[0, .1, c_gill[0]]][lod]
    aft = [np.linspace(c_gill[0], c_hinge, 6), np.linspace(c_gill[0], c_hinge, 3), np.r_[c_gill[0], c_hinge]][lod]
    skin = "copperskin" if copper else "paint"
    for side, word in SIDES:
        if only and word != only:
            continue
        O = ship.outside
        up, dn = w.surf(1, side), w.surf(-1, side)
        tt = w.ts(0, 1, dt)
        mid = w.point(.4, .5, 0, 1, side)
        O.join(sheet(up, cs, tt, "paint", top.uv))
        O.join(sheet(up, aft, tt, skin, None if copper else top.uv))
        O.join(sheet(dn, list(cs)+list(aft)[1:], tt, "paint", under.uv))
        O.join(lay(up, scales, top.uv, scale_h))
        # tip and root are closed by their own thinness; the open slot at the hinge is not
        for k, (t0, t1) in enumerate(t_flaps):
            _flap(ship, w, side, f"{flap}_{word}"+(f"_{k+1}" if len(t_flaps) > 1 else ""), f"{flap}_{word}",
                  t0, t1, c_hinge, dt, skin, top, under, rib_r, flap_turn)
        edge = [0]+[e for f in t_flaps for e in f]+[1]
        for a, b in zip(edge[::2], edge[1::2]):                 # fixed trailing edge between flaps
            if b-a > 1e-6:
                t2, c2 = w.ts(a, b, dt), np.linspace(c_hinge, 1, 3 if lod < 2 else 2)
                O.join(sheet(up, c2, t2, skin, None if copper else top.uv))
                O.join(sheet(dn, c2, t2, "paint", under.uv))
        if lod < 2:
            for r in w.ribs[1:-1]:
                inflap = any(a <= r <= b for a, b in t_flaps)
                O.join(_rib(w, r, side, .2, c_hinge-.005 if inflap else 1.02, rib_r))
        if gills:
            r = w.ribs
            for k, (a, b) in enumerate(zip(r, r[1:])):
                if b > .93:
                    continue
                m = (b-a)*.07
                _gill(ship, w, side, f"panel_{word}_{k+1}", a+m, b-m, c_gill, top, scale_h, gill_turn, k/len(r)*lag, 1-lag+k/len(r)*lag)


def _rib(w, t, side, c0, c1, r):
    n = 9 if fine() else 4
    return limb([w.point(c, t, r*.35, 1, side) for c in np.linspace(c0, c1, n)],
                [r*(.35+.9*math.sin(math.pi*min(1, .12+.80*(1-k/(n-1))))) for k in range(n)], "bone", 8)


def _hinge(w, side, c, t0, t1, up=0):
    """Pivot and an axis that always runs towards starboard, so +turn drops a trailing edge."""
    a, b = (np.asarray(w.point(c, t, 0, 1, side))*.5+np.asarray(w.point(c, t, 0, -1, side))*.5 if not up
            else np.asarray(w.point(c, t, 0, 1, side)) for t in (t0, t1))
    return tuple((a+b)/2), tuple((b-a)*side)


def _flap(ship, w, side, name, group, t0, t1, c0, dt, skin, top, under, rib_r, turn):
    pv, ax = _hinge(w, side, c0, t0, t1)
    f = ship.part(name, pv)
    g = Mesh()
    e = (t1-t0)*.012
    t2, c2 = w.ts(t0+e, t1-e, dt), np.linspace(c0+.006, 1, (4, 3, 2)[detail()])
    up, dn = w.surf(1, side), w.surf(-1, side)
    g.join(sheet(up, c2, t2, skin, top.uv if skin == "paint" else None))
    g.join(sheet(dn, c2, t2, "paint", under.uv))
    if detail() < 2:
        ref = w.point(1, (t0+t1)/2, 0, 1, side)
        g.join(strip([up(c2[0], t) for t in t2], [dn(c2[0], t) for t in t2], "bone", ref, True, closed=False))
        for t in (t2[0], t2[-1]):
            g.join(strip([up(c, t) for c in c2], [dn(c, t) for c in c2], "bone", w.point(c2[1], (t0+t1)/2, 0, 1, side), True, closed=False))
        for r in w.ribs[1:-1]:
            if t0 < r < t1:
                g.join(_rib(w, r, side, c0+.01, 1.03, rib_r*.8))
        # the closed edge left on the wing
        ship.outside.join(strip([up(c0, t) for t in t2], [dn(c0, t) for t in t2], "bone", w.point(.4, (t0+t1)/2, 0, 1, side), True, closed=False))
    f.join(g.at(*[-q for q in pv]))
    ship.moves(f, group, turn=-turn, axis=ax)               # +1 lifts the trailing edge


def _gill(ship, w, side, name, t0, t1, c, top, h, turn, start, end):
    """A ceramic cover that lifts to let the copper below shed heat. The veins under it glow only when it is open."""
    pv, ax = _hinge(w, side, c[0], t0, t1, 1)
    part = ship.part(name, pv)
    nt, nc = ((7, 5), (4, 3), (2, 2))[detail()]
    up = w.surf(1, side)
    ts, k = np.linspace(-1, 1, nt), (t1-t0)/2
    mid = (t0+t1)/2
    def at(i, j, o):
        rear = c[1]-(c[1]-c[0])*.35*(1-math.sqrt(max(0, 1-abs(ts[j])**2.6*.97)))
        cc = c[0]+(rear-c[0])*i/(nc-1)
        return up(cc, mid+k*ts[j], o), top.uv(cc, mid+k*ts[j])
    g = Mesh()
    ref = up(c[0]+.05, mid, -1.0)
    for o, away in ((h*1.3, True), (h*.35, False)):
        if o < h and detail() == 2:
            continue
        v, uv = zip(*[at(i, j, o) for i in range(nc) for j in range(nt)])
        f = [(i*nt+j, i*nt+j+1, (i+1)*nt+j+1, (i+1)*nt+j) for i in range(nc-1) for j in range(nt-1)]
        g.join(facing(Mesh().add(v, f, "paint", list(uv), True), ref, away))
    if detail() < 2:
        ring = [(0, j) for j in range(nt)]+[(i, nt-1) for i in range(1, nc)]+[(nc-1, j) for j in range(nt-2, -1, -1)]+[(i, 0) for i in range(nc-2, 0, -1)]
        A, B = [at(*q, h*1.3) for q in ring], [at(*q, h*.35) for q in ring]
        g.join(strip([a[0] for a in A], [b[0] for b in B], "paint", up((c[0]+c[1])/2, mid, h), True, uv=[a[1] for a in A]+[b[1] for b in B]))
    part.join(g.at(*[-q for q in pv]))
    ship.moves(part, "panels", turn=turn, axis=ax, start=round(start, 3), end=round(end, 3))
    if fine():
        for v in (-.45, .1, .55):
            pts = [up(c[0]+(c[1]-c[0])*q, mid+k*(v+.16*math.sin(9*q+7*v)), .004) for q in np.linspace(.15, .82, 7)]
            ship.outside.join(limb(pts, h*.14, "lightamber", 4))


# ---------------------------------------------------------------- the outside of the body
class Body:
    """Collects openings in the hull, then makes the skin round them."""

    def __init__(self, ship, hull, reg):
        self.ship, self.hull, self.reg, self.holes = ship, hull, reg, []

    def cut(self, cell, sharp=4, scale=.92, count=32):
        if cell[2] < 0:                                        # across the keel, where q wraps round
            self.holes += [(cell[0], cell[1], 0, cell[3]), (cell[0], cell[1], 1+cell[2], 1)]
            return Opening(lambda s, q, out=0.0: self.hull.point(s, q % 1, out), cell, sharp, scale, count)
        self.holes.append(tuple(cell))
        return Opening(self.hull.point, cell, sharp, scale, count)

    def uv(self, s, q):
        return self.reg.uv(s, abs(q))

    def window(self, cell, sharp=4, bars=0, glass="glass", inner=None, frame=.05, depth=.12):
        """Glazed hole. inner: the surface of the room behind, to join the two with a round tunnel."""
        o = self.cut(cell, sharp)
        O = self.ship.outside
        O.join(o.collar("paint", self.uv, .04, depth))
        O.join(o.disc(glass, -.03, 1.0))
        if detail() < 2:
            O.join(limb([*(p := o.ring(1.0, .035)), p[0]], frame, "bone", 8))
            for k in range(bars):
                y = -1+2*(k+1)/(bars+1)
                e = math.sqrt(max(.05, 1-abs(y)**4))**.5*.93
                O.join(limb([o.surf(*o.uvw((x*e, y), o.scale), -.02) for x in np.linspace(-1, 1, 6)], frame*.7, "bone", 6))
        if inner is not None and fine():
            i = Opening(inner, cell, sharp)
            mid = np.mean([o.ring(1, -.03), i.ring(1, 0)], (0, 1))
            self.ship.inside.join(strip(o.ring(1, -.035), i.ring(1, .01), "bone", mid))
            self.ship.inside.join(o.disc(glass, -.034, 1.0, away=False))
            self.ship.inside.join(limb([*(p := i.ring(1.0, -.02)), p[0]], frame, "bone", 8))
        return o

    def well(self, name, group, cell, hinge, turn, depth, start=0.0, end=1.0, sharp=5, leaves=1, cap="darkmetal"):
        """A covered hollow in the belly for a leg or a lift engine. hinge: the edge 'u0', 'u1', 'v0' or 'v1'."""
        o = self.cut(cell, sharp)
        O, h = self.ship.outside, self.hull
        O.join(o.collar("paint", self.uv, .02, .05, "darkmetal"))
        if detail() < 2:
            low, z = o.ring(1, -.05), o.surf(*o.mid)[2]+depth
            top = [(x*.98+.02*o.surf(*o.mid)[0], y, z) for x, y, _ in low]
            c = np.mean(low+top, 0)
            O.join(strip(low, top, "darkmetal", c))
            O.join(fill(top, cap, c, False))
        u0, u1, v0, v1 = cell
        e = {"u0": ((u0, v0), (u0, v1)), "u1": ((u1, v0), (u1, v1)), "v0": ((u0, v0), (u1, v0)), "v1": ((u0, v1), (u1, v1))}[hinge]
        a, b = (np.asarray(o.surf(*p)) for p in e)
        pv = tuple((a+b)/2)
        leaf = self.ship.part(name, pv)
        if detail() < 2 or group == "gear":                    # far off the skin has no holes, so small covers are not needed
            leaf.join(o.leaf("paint", self.uv, .04).at(*[-q for q in pv]))
        ax = (b-a)/np.linalg.norm(b-a)
        mid = np.asarray(o.surf(*o.mid))-pv                   # open downwards, whichever way the edge runs
        s = 1 if np.cross(ax, mid)[2] < 0 else -1
        self.ship.moves(leaf, group, turn=turn*s, axis=tuple(ax), start=start, end=end)
        return o

    def finish(self, step, count, scales=(), height=.03, plain=()):
        """plain: cells left without raised scales, for lettering."""
        d = detail()
        h = self.holes
        sl = self.hull.lines(step*(1, 2, 5)[d], [e for c in h for e in c[:2]] if d < 2 else ())
        ql = self.hull.qlines((count, count//2, count//4)[d], [e for c in h for e in c[2:]] if d < 2 else ())
        self.ship.outside.join(self.hull.skin(sl, ql, "paint", self.uv, h if d < 2 else ()))
        self.ship.outside.join(lay(self.hull.point, clear(clear(scales, plain), h, .05, .004), self.uv, height))

    def tail(self, depth, mat="darkmetal"):
        """Closes the open end at the tail with a shallow bowl."""
        h, n = self.hull, (40, 24, 12)[detail()]
        s = h.s0
        edge = [h.point(s, q) for q in np.linspace(0, 1, n, endpoint=False)]
        c = np.mean(edge, 0)
        prev = edge
        for k, d in ((.93, 0), (.86, depth), (.45, depth*1.1)):
            nxt = [(c[0]+(p[0]-c[0])*k, p[1]+d, c[2]+(p[2]-c[2])*k) for p in edge]
            self.ship.outside.join(strip(prev, nxt, "bone" if d == 0 else mat, (c[0], c[1]-50, c[2])))
            prev = nxt
        self.ship.outside.join(fill(prev, mat, (c[0], c[1]-50, c[2]), False))


def spine(ship, hull, s0, s1, r, step):
    """The seam along the back where the two halves grew together: a low ridge of knuckles."""
    if detail() == 2:
        return
    n = int((s1-s0)/step)
    for k in range(n):
        s, e = s0+step*k, .5+.5*math.sin(math.pi*(k+.5)/n)
        pts = [hull.point(s+step*v, .5, r*e*.15) for v in (.04, .3, .7, .96)]
        ship.outside.join(limb(pts, [r*.45*e, r*e, r*.9*e, r*.4*e], "bone", 8))


def rocket(ship, name, pos, r, length, share, kind="main", bay=None):
    """A bell in a grown ceramic collar. Main engines point aft, lift engines down."""
    n = 40 if fine() else 20
    m = P.bell(r, length, n=n)
    if kind == "main":
        c = [(r*1.12, length*.35), (r*1.3, length*.42), (r*1.42, length*.8), (r*1.3, length*1.5)]
        m.join(P.lathe(c, "bone", n))
        m.join(P.lathe([(r*.86, length*.5), (r*1.12, length*.35)], "bone", n).flipped())
        m = m.turned("x", -90)
    ship.outside.join(m.at(*pos))
    ship.engine(name, pos, (0, -1, 0) if kind == "main" else (0, 0, -1), r, kind, share, bay)


def tuck(hull, s, x, r, gap=.06):
    """Height for a lift engine's mouth so its whole rim stays behind the closed cover."""
    zs = []
    for a in np.linspace(0, 2*math.pi, 12, endpoint=False):
        px, ps = abs(x)+r*math.cos(a), s+r*math.sin(a)
        q = next(v for v in np.linspace(0, .25, 500) if hull.point(ps, v)[0] >= px)
        zs.append(hull.point(ps, q)[2])
    return max(zs)+gap


def jets(ship, name, surf, u, v, du, fires, r=.06, count=3):
    """A row of small round thruster ports in a pebble-shaped pad."""
    c = np.asarray(surf(u, v, .0))
    d = np.asarray(surf(u, v, .5))-c
    z = d/np.linalg.norm(d)
    x = np.asarray(surf(u+du, v, 0))-c
    x = x-z*np.dot(x, z)
    x /= np.linalg.norm(x)
    m = np.eye(4)
    m[:3, 0], m[:3, 1], m[:3, 2], m[:3, 3] = x, np.cross(z, x), z, c
    g = Mesh()
    if detail() < 2:
        for k in range(count):
            q = T((k-(count-1)/2)*r*3, 0, 0)
            g.join(P.lathe([(r*1.75, -r*.5), (r*1.6, r*.35), (r*1.15, r*.55), (r, r*.3)], "bone", 14), q)
            g.join(P.lathe([(r*.45, -r*.6), (r, r*.3)], "throat", 14).flipped(), q)
            g.join(P.lathe([(0, -r*.58), (r*.45, -r*.6)], "throat", 14).flipped(), q)
    ship.outside.join(g.moved(m))
    ship.engine(name, tuple(c+z*r), fires, r, "small")


def lens(ship, surf, u, v, r):
    """The round sensor eye beside the cockpit: a dark dome in a ring. Never blades."""
    c = np.asarray(surf(u, v, 0))
    d = np.asarray(surf(u, v, .5))-c
    m = P.between(c, c+d)
    g = P.lathe([(r*1.45, -r*.4), (r*1.4, r*.12), (r*1.1, r*.25), (r, r*.1)], "bone", 28)
    g.join(P.lathe([(r, r*.08), (r*.8, r*.26), (r*.45, r*.38), (0, r*.42)], pal("#12191B", .08), 28))
    ship.outside.join(g.moved(m))


def belly_eye(ship, surf, u, r):
    """A lens on the keel for landing by hand. Reefwright's brow windows look out and up, not down."""
    lens(ship, surf, u, 0, r)
    ship.mark("cam_belly", tuple(surf(u, 0, r*.42+.04)))


def leg(ship, name, x, y, z, ground, turn, r, w, strut, wheels=2, start=.25):
    """A leg drawn hanging down from z that folds flat into its well."""
    p = ship.part("gear_"+name, (x, y, z))
    g = P.gear_leg(z-ground, wheels, r, w, strut)
    p.join(g if detail() < 2 else g.recolour("darkmetal"))
    ship.moves(p, "gear", turn=turn, axis="x", start=start, end=1, rest=1)
    ship.foot("gear_"+name, (x, y, ground))


# ---------------------------------------------------------------- rooms
class Cave(Hull):
    """A room-sized hollow, centred on x = cx. Its floor is cut flat at z0."""

    def __init__(self, origin_s, s0, s1, hw, z0, h, cx=0.0, end=.86, sharp=2.6):
        zb, zm = z0-.35, z0+h*.42
        k = min(1.2, (s1-s0)*.3)
        a, b = (hw*end, z0+h*.95), (hw, z0+h)
        rows_ = [(s0, *a), (s0+k, *b), (s1-k, *b), (s1, *a)]
        super().__init__([(s, w, zb, t, zm, sharp, 2.8) for s, w, t in rows_], origin_s)
        self.cx, self.z0, self.h, self.hw = cx, z0, h, hw

    def point(self, s, q, out=0.0):
        x, y, z = super().point(s, q, out)
        return (x+self.cx, y, z)


class Inset:
    """The inside of the hull itself, used as a room: for cockpits, where the windows are."""

    def __init__(self, hull, gap, s0, s1, z0):
        self.hull, self.gap, self.s0, self.s1, self.z0, self.cx, self.o = hull, gap, s0, s1, z0, 0.0, hull.o
        self.h = hull.point((s0*.7+s1*.3), .5)[2]-gap-z0
        self.hw = hull.half_width((s0+s1)/2, z0+.8, gap)

    def point(self, s, q, out=0.0):
        return self.hull.point(s, q, out-self.gap)

    def q_at(self, s, z, port=False):
        return self.hull.q_at(s, z, port)

    def half_width(self, s, z, inset=0.0):
        return self.hull.half_width(s, z, inset+self.gap*1.15)

    def lines(self, *a, **k):
        return self.hull.lines(*a, **k)


def arch(w, h, n, sharp=3.2, square=False):
    """Doorway outline from the right foot over the top to the left foot: (x, z)."""
    out = []
    for t in np.linspace(0, math.pi, n):
        c, s = math.cos(t), max(0, math.sin(t))
        k = max(abs(c), s)
        if square:
            out.append((c/k*w/2, s/k*h))
        else:
            u, v = math.copysign(abs(c)**(2/sharp), c), s**(2/sharp)
            out.append((u*w/2*(1-.12*(1-v)**2), v*h))
    return out


def _even(pts, n):
    """n points spaced evenly along a line."""
    p = np.asarray(pts, float)
    d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
    return [tuple(np.interp(t, d, p[:, k]) for k in range(3)) for t in np.linspace(0, d[-1], n)]


class Inside:
    """Chambers and the doorways between them. add() rooms, link() them, then finish()."""

    def __init__(self, ship, origin_s, hull=None):
        self.ship, self.o, self.hull, self.c = ship, origin_s, hull, {}

    def add(self, name, label, s0, s1, hw, z0, h, deck=0, cx=0.0, ribs=2.4, cave=None, wall="grown", floor="resin",
            floor_hole=None, lit=1.0, rib=(.34, .16), sharp=2.6, skip=(), decks=None, tint=COOL):
        """floor_hole: (s0, s1, x0, x1). ribs: spacing in metres, 0 for none. skip: cells cut from the lining."""
        cv = cave or Cave(self.o, s0, s1, hw, z0, h, cx, sharp=sharp)
        self.c[name] = dict(name=name, label=label, s0=s0, s1=s1, z0=z0, deck=deck, cave=cv, ribs=ribs, wall=wall, floor=floor,
                            hole=floor_hole, holes=list(skip), cuts=[], lit=lit, rib=rib, ends={}, decks=decks, tint=tint)
        return cv

    # -- doorways
    def link(self, name, a, b, w=1.0, h=2.05, at=None, leaf=True, airtight=False, x=None):
        """Doorway between two rooms. End to end if one starts where the other stops, else side by side at `at`."""
        A, B = self.c[a], self.c[b]
        if A["s0"] > B["s0"]:
            A, B = B, A
        if at is None:
            self._end(name, A, B, w, h, leaf, airtight, x)
        else:
            if self.c[a]["cave"].cx > self.c[b]["cave"].cx:
                a, b = b, a
            self._side(name, self.c[a], self.c[b], w, h, at, leaf, airtight)

    def _leaves(self, name, centre, w, h, joins, along, leaf, airtight):
        """Two shell halves that slide apart. along: 'x' or 'y'."""
        sh, (x, y, z) = self.ship, centre
        if not leaf:
            return
        o = arch(w-.02, h-.01, 25)
        for s, word in ((1, "a"), (-1, "b")):
            p = sh.part(name+"_"+word, centre, where="inside")
            half = [q for q in o if q[0]*s >= -1e-6]
            half = [(.004*s, half[-1][1] if s > 0 else half[0][1])]+(half[::-1] if s > 0 else half)+[(.004*s, 0)]
            g = Mesh()
            for d in (-.035, .035):
                pts = [(a, d, c) if along == "x" else (d, a, c) for a, c in half]
                g.join(fill(pts, "grown", (0, 0, h/2)))
                rim = [(a*.86+s*.03, d*1.5, c*.9+.08) if along == "x" else (d*1.5, a*.86+s*.03, c*.9+.08) for a, c in half]
                g.join(strip(pts, rim, "grown", (0, 0, h/2), True))
                g.join(fill(rim, "grown", (0, 0, h/2)))
            q = [[(a, d, c) if along == "x" else (d, a, c) for a, c in half] for d in (-.035, .035)]
            g.join(strip(*q, "grown", (s*w/4, 0, h/2) if along == "x" else (0, s*w/4, h/2), True, smooth=False))
            p.join(g)
            sh.moves(p, name, slide=s*(w/2+.06), axis=along)
        sh.door(name, centre, (w, h), joins, airtight)
        sh.solid((x, y, z+h/2), (w, .07, h) if along == "x" else (.07, w, h), door=name)

    def _end(self, name, A, B, w, h, leaf, airtight, x):
        assert abs(A["s1"]-B["s0"]) < 1e-6, f"{name}: rooms do not meet"
        y, z = A["s1"]-self.o, max(A["z0"], B["z0"])
        x = A["cave"].cx if x is None else x
        for R, s in ((A, A["s1"]), (B, B["s0"])):
            R["ends"].setdefault(s, []).append((x, w, h, z))
        self.ship.solid((x, y, z-.06), (w, .3, .12), kind="floor")
        low = min(A["z0"], B["z0"])
        if .05 < z-low < .5:                                    # a small rise: one broad step and a sill
            d = -1 if A["z0"] < B["z0"] else 1
            for rise, deep in ((z-low, .16), ((z-low)/2, .46)):
                self.ship.inside.join(P.slab(P.rounded(w*1.5, deep*2, .1, 4), low-.02, low+rise-.002, "bone").at(x, y, 0))
                self.ship.solid((x, y+d*deep/2, low+rise/2), (w*1.3, deep, rise), kind="floor")
        self._leaves(name, (x, y, z), w, h, (A["name"], B["name"]), "x", leaf, airtight)

    def _end_wall(self, R, s, d):
        """One end of a room: a plain wall, or one band of wall per doorway."""
        cv, z0, y = R["cave"], R["z0"], s-self.o
        W, top = cv.hw+.1, z0+cv.h
        doors = sorted(R["ends"].get(s, ()), key=lambda q: q[3])
        if not doors:
            self.ship.inside.join(fill(self._outline(R, s, 33), R["wall"], (cv.cx, y+d*3, z0+1), False))
            self.ship.solid((cv.cx, y-d*.06, z0+cv.h/2), (2*W, .12, cv.h))
            return
        o = self._outline(R, s, 241)
        for k, (x, w, h, zd) in enumerate(doors):
            lo = z0-1 if k == 0 else zd
            hi = doors[k+1][3] if k+1 < len(doors) else top+1
            band = [p for p in o if lo <= p[2] <= hi]
            if zd > z0+.5 and k == 0:                           # nothing opens at the bottom: close it
                low = [p for p in o if p[2] <= zd]
                band = [p for p in o if zd <= p[2] <= hi]
                self.ship.inside.join(fill(low, R["wall"], (cv.cx, y+d*3, z0+1), False))
                self.ship.solid((cv.cx, y+d*.03, (z0+zd)/2), (2*W, .12, zd-z0))
            elif zd > z0+.05 and k == 0:                        # a raised sill: wall below the doorway too
                self.ship.inside.join(fill([(a, y+d*.012, c) for a, _, c in o if c <= zd+.02], R["wall"], (cv.cx, y+d*3, z0+.1), False))
            self._plate(R, _even(band, 33), y, d, (x, w, h), zd)
            hi = min(hi, top)
            for sd in (1, -1):
                e = cv.cx+sd*W
                a = x+sd*w/2
                self.ship.solid(((a+e)/2, y+d*.03, (zd+hi)/2), (abs(e-a), .12, hi-zd))
            self.ship.solid((x, y+d*.03, (zd+h+hi)/2), (w, .12, max(.05, hi-zd-h)))

    def _outline(self, R, s, n):
        cv = R["cave"]
        q0, q1 = cv.q_at(s, R["z0"]-.02), cv.q_at(s, R["z0"]-.02, True)
        return [cv.point(s, q) for q in np.linspace(q0, q1, n)]

    def _plate(self, R, rim, y, d, door, zd):
        """End wall with a grown lip round the doorway; d points into the room."""
        n = len(rim)
        x, w, h = door
        loop = lambda k, dy: [(x+a*k, y+dy, zd+c*(1+(k-1)*.5)) for a, c in arch(w, h, n)]
        look = (x, y+d*5, zd+1)
        ins = self.ship.inside
        ins.join(strip(rim, loop(1.42, d*.02), R["wall"], look, closed=False))
        ins.join(strip(loop(1.42, d*.02), loop(1.22, d*.13), "bone", look, closed=False))
        ins.join(strip(loop(1.22, d*.13), loop(1.03, d*.12), "bone", look, closed=False))
        ins.join(strip(loop(1.03, d*.12), loop(1, -d*.02), "bone", (x, y, zd+1), closed=False))
        ins.join(facing(Mesh().add([(x-w*.6, y-.0*d, zd+.004), (x+w*.6, y, zd+.004), (x+w*.6, y+d*.16, zd+.004), (x-w*.6, y+d*.16, zd+.004)],
                                   [(0, 1, 2, 3)], "darkmetal"), (x, y, zd+5), False))

    def _side(self, name, A, B, w, h, at, leaf, airtight):
        """Doorway through the flanks of two rooms lying side by side."""
        y, z = at-self.o, A["z0"]
        assert abs(A["z0"]-B["z0"]) < .4, f"{name}: floors differ"
        ea, eb = A["cave"].cx+A["cave"].hw, B["cave"].cx-B["cave"].hw
        xm = (ea+eb)/2
        n, ins = 33, self.ship.inside
        g = w/2+.16
        for R, port, d in ((A, False, -1), (B, True, 1)):
            cv = R["cave"]
            q0, q1 = cv.q_at(at, z-.2, port), cv.q_at(at, min(z+h+.12, z+cv.h*.93), port)
            R["holes"].append((at-g, at+g, min(q0, q1), max(q0, q1)))
            R["cuts"].append((at-w/2-.05, at+w/2+.05, port))
            hole = [cv.point(at+a, q0+(q1-q0)*c) for a, c in arch(2*g, 1, n, square=True)]
            loop = lambda k, dx: [(xm+dx, y+a*k, z+c*(1+(k-1)*.5)) for a, c in arch(w, h, n)]
            c = (xm+d*.4, y, z+1)
            ins.join(strip(hole, loop(1.12, d*.12), "bone", c, closed=False))
            ins.join(strip(loop(1.12, d*.12), loop(1, d*.05), "bone", c, closed=False))
            ins.join(strip(loop(1, d*.05), loop(1, 0), "bone", (xm, y, z+1), closed=False))
            edge = cv.cx-d*cv.half_width(at, z)                # floor from room to doorway
            x0, x1 = sorted((edge+d*.03, xm))
            v = [(x0, y-g-.1, z-.002), (x1, y-g-.1, z-.002), (x1, y+g+.1, z-.002), (x0, y+g+.1, z-.002)]
            ins.join(facing(Mesh().add(v, [(0, 1, 2, 3)], R["floor"]), (xm, y, z+5), False))
            for sd in (1, -1):
                self.ship.solid(((x0+x1)/2, y+sd*(w/2+.12), z+h/2), (x1-x0, .12, h))
            self.ship.solid(((x0+x1)/2, y, z-.06), (x1-x0+.3, w+.1, .12), kind="floor")
        self._leaves(name, (xm, y, z), w, h, (A["name"], B["name"]), "y", leaf, airtight)

    # -- the rooms themselves
    def finish(self):
        for R in self.c.values():
            self._room(R)

    def _room(self, R):
        sh, ins, cv = self.ship, self.ship.inside, R["cave"]
        s0, s1, z0 = R["s0"], R["s1"], R["z0"]
        y = lambda s: s-self.o
        mid = (s0+s1)/2
        q0, q1 = cv.q_at(mid, z0-.2), cv.q_at(mid, z0-.2, True)
        ss = cv.lines(.6, [e for h in R["holes"] for e in h[:2]], s0, s1)
        qs = Hull.lines(Hull.__new__(Hull), (q1-q0)/28, [q for h in R["holes"] for q in h[2:] if q0 < q < q1], q0, q1)
        m = Hull.skin(cv, ss, qs, R["wall"], None, R["holes"])
        ins.join(m.flipped())
        self._floor(R)
        for s, d in ((s0, 1), (s1, -1)):
            self._end_wall(R, s, d)
        w = min(cv.half_width(s, z0+.4, .15) for s in (s0+.02, mid, s1-.02))
        top = max(cv.point(s, .5)[2] for s in (s0+.05, mid))
        sh.room(R["name"], R["label"], (cv.cx-w, y(s0), z0), (cv.cx+w, y(s1), top), R["deck"])
        # walls people bump into, leaving the doorways open
        for port, sd in ((False, 1), (True, -1)):
            e = [s0]+[v for c in sorted(R["cuts"]) if c[2] == port for v in c[:2]]+[s1]
            for a, b in zip(e[::2], e[1::2]):
                n = max(1, round((b-a)/(.8 if isinstance(cv, Inset) else 3)))
                for k in range(n):
                    p, q = a+(b-a)*k/n, a+(b-a)*(k+1)/n
                    if q-p < .02:
                        continue
                    for lo, hi in ((.03, .8), (.8, 1.8)):
                        x = min(cv.half_width(s, z0+h_, .06) for s in (p, (p+q)/2, q) for h_ in (lo, hi))
                        sh.solid((cv.cx+sd*(x+.1), y((p+q)/2), z0+(lo+hi)/2), (.2, q-p, hi-lo))
        # ribs, the light lines that follow them, and lamps
        if R["ribs"]:
            n = max(1, round((s1-s0)/R["ribs"]))
            for k in range(n):
                self._rib(R, s0+(s1-s0)*(k+.5)/n, q0, q1)
        if isinstance(cv, Inset):                              # a cockpit has no arches, only two long light lines
            for a in (.31, .69):
                pts = [cv.point(s, a+.012*math.sin(4*s), -.03) for s in np.linspace(s0+.25, s0+(s1-s0)*.72, 12)]
                ins.join(limb(pts, .013, "lightcool", 5))
                ins.join(limb([(p[0]*1.01, p[1], p[2]-.04) for p in pts], .03, "bone", 6))
        n = max(1, round((s1-s0)/(4.5 if cv.hw < 3 else 6)))
        for k in range(n):
            s = s0+(s1-s0)*(k+.5)/n
            for j, zf in enumerate(R["decks"] or [z0]):         # brighter in wide rooms, one per gallery in tall ones
                x = cv.cx if not R["decks"] else cv.cx+cv.hw*.72*(1 if (k+j) % 2 else -1)
                sh.lamp(f"light_{R['name']}_{k+1}"+(f"_{j+1}" if j else ""), (x, y(s), min(cv.point(s, .5)[2]-.35, zf+3.0)), R["tint"],
                        round(R["lit"]*max(1, cv.hw/1.7)**1.25, 2), max(6, cv.hw*2.5))

    def _floor(self, R):
        cv, h, z0 = R["cave"], R["hole"], R["z0"]
        m = Mesh()
        ss = cv.lines(.6, h[:2] if h else (), R["s0"], R["s1"])
        for a, b in zip(ss, ss[1:]):
            wa, wb = cv.half_width(a, z0)+.03, cv.half_width(b, z0)+.03
            cuts = [(cv.cx-wa, cv.cx+wa, cv.cx-wb, cv.cx+wb)]
            if h and h[0]-1e-6 < (a+b)/2 < h[1]+1e-6:
                cuts = [(cv.cx-wa, h[2], cv.cx-wb, h[2]), (h[3], cv.cx+wa, h[3], cv.cx+wb)]
            for x0, x1, x2, x3 in cuts:
                m.add([(x0, a-self.o, z0), (x1, a-self.o, z0), (x3, b-self.o, z0), (x2, b-self.o, z0)], [(0, 1, 2, 3)], R["floor"])
        self.ship.inside.join(m)
        from shipkit import rooms
        rooms.sheet(self.ship, (cv.cx-cv.hw, R["s0"]-self.o), (cv.cx+cv.hw, R["s1"]-self.o), z0-.06, .12, "floor",
                    h and ((h[2], h[0]-self.o), (h[3], h[1]-self.o)))

    def _rib(self, R, s, q0, q1):
        """A pale arch, broad at the foot, stopping short of any doorway it meets."""
        cv, (W, D) = R["cave"], R["rib"]
        qs = np.linspace(q0, q1, 37)
        near = [h for h in R["holes"] if h[0]-W < s < h[1]+W]
        runs, run = [], []
        for q in qs:
            if any(h[2]-.012 < q < h[3]+.012 for h in near):
                runs, run = runs+[run], []
            else:
                run.append(q)
        for r in runs+[run]:
            if len(r) < 4:
                continue
            m = []
            for k, q in enumerate(r):
                t = abs(2*(q-q0)/(q1-q0)-1)                    # 1 at the foot, 0 overhead
                cut = min(1, .15+.35*min(k if r[0] > q0+1e-6 else 9, len(r)-1-k if r[-1] < q1-1e-6 else 9))
                w, d = W*(.75+.9*t**5)*(.4+.6*cut), D*(.75+.5*t**6)*cut
                m += [cv.point(s+w*u, q, .02-d*e) for u, e in ((-.62, 0), (-.5, .55), (-.2, 1), (.2, 1), (.5, .55), (.62, 0))]
            f = [(i*6+j, i*6+j+1, (i+1)*6+j+1, (i+1)*6+j) for i in range(len(r)-1) for j in range(5)]
            c = (cv.cx, s-self.o, R["z0"]+1.1)
            self.ship.inside.join(facing(Mesh().add(m, f, "bone", smooth=True), c, False))
        for a, b in ((.10, .40), (.90, .60)):                  # light lines
            g = [q0+(q1-q0)*v for v in np.linspace(a, b, 12)]
            if not any(h[2] < q < h[3] for h in near for q in g):
                pts = [cv.point(s+W*(.66+.22*math.sin(math.pi*k/11)), q, -.02) for k, q in enumerate(g)]
                self.ship.inside.join(limb(pts, .013, "lightcool", 5))
        for v in (.44, .56):                                   # lamp blisters either side of the crown
            q = q0+(q1-q0)*v
            if not any(h[2] < q < h[3] for h in near):
                k = (q1-q0)*.022
                o = Opening(cv.point, (s+W*.7, s+W*.7+.42, q-k, q+k), 2.4, count=16)
                self.ship.inside.join(strip(o.ring(1.1, .0), o.ring(1, -.03), "bone", (cv.cx, s-self.o, R["z0"]+1), closed=True))
                self.ship.inside.join(o.disc("lightcool", -.03, 1.0, rings=1, away=False))


# ---------------------------------------------------------------- things in the rooms
def stool(ship, x, y, z, r=.36, h=.46):
    m = P.lathe([(r*1.25, 0), (r*1.02, .08), (r*.95, h*.6), (r, h-.03)], "grown", 24)
    m.join(P.lathe([(r, h-.03), (r*1.05, h-.015), (r*1.0, h+.01)], "bone", 24))
    m.join(P.lathe([(r, h+.01), (r*.6, h+.02), (0, h+.022)], CUSHION, 24))
    ship.inside.join(m.at(x, y, z))
    ship.solid((x, y, z+h/2), (r*1.8, r*1.8, h), kind="furniture")


def screen(ship, name, pos, w, h, turn=0, tilt=0, stalk=0.0):
    """Oval screen facing -Y before turning; `turn` is about Z in degrees, tilt leans it back."""
    p = ship.part(name, pos, where="inside")
    m = chain(rot("z", turn), rot("x", -tilt))
    n = 28
    ts = np.linspace(0, 2*math.pi, n, endpoint=False)
    e = lambda k, y: [(w/2*k*math.copysign(abs(math.cos(t))**.8, math.cos(t)), y, h/2*k*math.copysign(abs(math.sin(t))**.8, math.sin(t))) for t in ts]
    g = strip(e(1.12, .02), e(1.08, -.03), "bone", (0, 0, 0), True)
    g.join(strip(e(1.08, -.03), e(1, -.012), "bone", (0, -5, 0)))
    g.join(fill(e(1.12, .02), "bone", (0, 0, 0)))
    f = Mesh().add(e(1, -.012), [tuple(range(n))], "screen", [[(.5+.5*x/(w/2), .5+.5*z/(h/2)) for x, _, z in e(1, 0)]])
    g.join(facing(f, (0, -5, 0), False))
    p.join(g.moved(m))
    ship.screen(name, p, (w, h))
    if stalk:
        ship.inside.join(limb([(pos[0], pos[1], pos[2]-h/2), (pos[0], pos[1], pos[2]-h/2-stalk)], [.03, .06], "bone"))


def seat(ship, name, pos, role="crew", turn=0, eye=.73):
    """A shell on a stem. pos is on the floor."""
    x, y, z = pos
    m = P.lathe([(.26, 0), (.2, .04), (.07, .12), (.07, .36), (.2, .42)], "bone", 20)
    for mat, k, o in (("bone", 1, 0), (CUSHION, .86, .035)):   # back and pan as one curl
        pr = [(.27, .47), (.05, .42), (-.17, .44), (-.29, .62), (-.33, .9), (-.36, 1.2), (-.37, 1.42)]
        ws = [.21, .26, .28, .28, .27, .24, .15]
        pts = [(u*w*k, a+o*.8*(j > 2)+(1-k)*.0, c+o*(j < 3)+.05*abs(u)**3*(1 if j < 3 else 0)) if j < 3 else
               (u*w*k, a+o+.09*abs(u)**2.5, c-(1-k)*.3) for j, ((a, c), w) in enumerate(zip(pr, ws)) for u in np.linspace(-1, 1, 7)]
        f = [(j*7+i, j*7+i+1, j*7+i+8, j*7+i+7) for j in range(6) for i in range(6)]
        s = facing(Mesh().add(pts, f, mat, smooth=True), (0, 1.5, 2), False)
        m.join(s)
        if k == 1:
            m.join(s.flipped().at(0, -.02, -.025))
    for s in (-1, 1):
        m.join(limb([(s*.27, -.2, .52), (s*.33, -.05, .66), (s*.33, .2, .68)], [.03, .035, .03], "bone", 6))
        m.join(P.box(.045, .012, .5, "canvas", 0).turned("x", 7).at(s*.1, -.275, .86))
    ship.inside.join(m.turned("z", turn).at(x, y, z))
    a = math.radians(turn)
    f = (-math.sin(a), math.cos(a), 0)
    ship.solid((x, y, z+.3), (.5, .5, .6), kind="furniture")
    ship.seat(name, (x, y, z+.52), (x+f[0]*.06, y+f[1]*.06, z+.52+eye), role, f)


def bunk(ship, x, y, z, length=2.0, w=.85, side=1, levels=1):
    """Bed pod along Y against a wall on `side`."""
    for k in range(levels):
        h = z+.25+k*1.05
        o = P.rounded(w, length, .3, 5)
        m = P.slab(o, 0, .22, "bone").join(P.slab([(a*.9, b*.95) for a, b in o], .22, .34, CUSHION))
        m.join(P.slab([(a*.6, b*.5) for a, b in P.rounded(.8, .5, .12)], .34, .43, pal("#8E8874", .9)).at(0, length*.36, 0))
        m.join(limb([(side*-w/2, -length*.45, .22), (side*-w/2, -length*.3, .42), (side*-w/2, 0, .42), (side*-w/2, length*.1, .22)], .022, "bone", 6))
        ship.inside.join(m.at(x, y, h))
    ship.solid((x, y, z+.3+(levels-1)*.6), (w, length, .6+(levels-1)*1.2), kind="furniture")


def table(ship, x, y, z, r=.55, h=.74):
    m = P.lathe([(.34, 0), (.16, .1), (.1, h*.6), (.3, h-.07), (r, h-.03), (r*1.01, h)], "bone", 28)
    ship.inside.join(m.join(P.lathe([(r*1.01, h), (0, h+.004)], pal("#6C7270", .35), 28)).at(x, y, z))
    ship.solid((x, y, z+h/2), (r*1.5, r*1.5, h), kind="furniture")


def counter(ship, x, y, z, w, d, h=.9, top=pal("#6C7270", .35)):
    """Grown worktop, w along X and d along Y."""
    r = min(w, d)*.4
    m = P.slab(P.rounded(w*.94, d*.94, r*.9, 5), 0, h-.05, "grown").join(P.slab(P.rounded(w, d, r, 5), h-.05, h, top))
    ship.inside.join(m.at(x, y, z))
    ship.solid((x, y, z+h/2), (w, d, h), kind="furniture")


def organ(ship, kind, x, y, z, k=1.0, turn=0, faces=None, name=None):
    """One of the eight ship parts, each a different grown shape on a pulling rail. Also adds its switch point."""
    B, C = "bone", "copperskin"
    m = P.slab(P.rounded(.9, .8, .25), 0, .1, "darkmetal")
    if kind == "reactor":
        m.join(P.lathe([(.18, .1), (.42, .4), (.46, .8), (.36, 1.2), (.12, 1.45), (0, 1.48)], "grown", 28))
        m.join(P.lathe([(.462, .72), (.475, .76), (.475, .84), (.458, .88)], "lightamber", 28))
        for a in range(6):
            t = math.radians(60*a)
            m.join(limb([(q*math.cos(t+.5*v), q*math.sin(t+.5*v), v) for q, v in ((.3, .1), (.46, .4), (.5, .8), (.4, 1.2), (.1, 1.5))], [.06, .05, .045, .04, .05], B))
    elif kind == "cooler":
        for i in range(7):
            m.join(P.lathe([(.12, 0), (.4-.03*abs(i-3), .03), (.4-.03*abs(i-3), .05), (.12, .08)], C, 24).at(0, 0, .2+i*.15))
        m.join(P.cyl(.13, 1.25, B, 16).at(z=.1))
    elif kind == "shield":
        for r, a in ((.42, 0), (.34, 60), (.26, 120)):
            m.join(limb([(r*math.cos(t), 0, r*math.sin(t)) for t in np.linspace(0, 2*math.pi, 25)], .045, B if a else C, 8).turned("z", a).at(0, 0, .72))
        m.join(P.lathe([(0, .55), (.14, .62), (.17, .72), (.14, .82), (0, .89)], pal("#4F6F74", .3), 20))
        m.join(P.cyl(.1, .3, B, 12, r2=.16).at(z=.08))
    elif kind == "drive":
        pr = [(0, -.62), (.12, -.58), (.3, -.25), (.34, 0), (.3, .25), (.12, .58), (0, .62)]
        m.join(P.lathe(pr, "grown", 28).turned("y", 90).at(0, 0, .75))
        for v in (-.4, -.2, 0, .2, .4):
            r = float(np.interp(v, [b for _, b in pr], [a for a, _ in pr]))
            m.join(P.lathe([(r-.01, -.03), (r+.05, -.02), (r+.05, .02), (r-.01, .03)], C if v else B, 24).turned("y", 90).at(v, 0, .75))
        for v in (-.35, .35):
            m.join(limb([(v, 0, .08), (v, 0, .5)], [.12, .08], B))
    elif kind == "air":
        for a, h in ((90, 1.35), (210, 1.15), (330, 1.0)):
            t = math.radians(a)
            m.join(P.lathe([(.16, 0), (.21, .1), (.21, h*.7), (.12, h*.92), (0, h)], pal("#7F938C", .45), 20).at(.22*math.cos(t), .2*math.sin(t), .1))
        m.join(limb([(.0, .2, 1.4), (.0, 0, 1.6), (0, -.1, 1.9)], .05, B))
    elif kind == "scanner":
        m.join(P.lathe([(0, 0), (.3, .06), (.44, .22), (.47, .3)], B, 28).turned("x", 62).at(0, .1, .9))
        m.join(P.lathe([(0, .05), (.28, .1), (.42, .24)], C, 28).flipped().turned("x", 62).at(0, .1, .9))
        m.join(limb([(0, .1, .08), (0, .14, .5), (0, .08, .85)], [.14, .08, .1], B))
    elif kind == "tanks":
        for v in (-.24, .24):
            m.join(P.lathe([(0, 0), (.16, .04), (.23, .16), (.23, 1.2), (.16, 1.34), (0, 1.38)], B, 24).at(v, 0, .1))
            m.join(P.lathe([(.235, .0), (.24, .02), (.24, .1), (.235, .12)], AMBER, 24).at(v, 0, .9))
    elif kind == "engines":
        m.join(P.lathe([(.4, .1), (.3, .3), (.16, .55), (.2, .8), (.3, 1.0), (.22, 1.15), (0, 1.2)], "darkmetal", 28))
        for a in range(4):
            t = math.radians(45+90*a)
            m.join(limb([(.42*math.cos(t), .42*math.sin(t), .1), (.34*math.cos(t), .34*math.sin(t), .7), (.15*math.cos(t), .15*math.sin(t), 1.15)], .035, C, 6))
    ship.inside.join(m.moved(chain(T(x, y, z), rot("z", turn), np.diag([k, k, k, 1.0]))))
    ship.solid((x, y, z+.7*k), (.85*k, .8*k, 1.4*k), kind="furniture")
    f = faces or (0, -1, 0)
    ship.term(name or "term_"+kind, (x+f[0]*.45*k, y+f[1]*.45*k, z+1.0), kind, f, 1.4)


def fits(ship, inside, hull, wings=(), gap=.05):
    """Every room must lie inside the hull (or the thick root of a wing). Raises with the worst place."""
    bad = []
    for R in inside.c.values():
        cv = R["cave"]
        if isinstance(cv, Inset):
            continue
        for s in np.linspace(R["s0"], R["s1"], 9):
            for q in np.linspace(cv.q_at(s, R["z0"]-.15), cv.q_at(s, R["z0"]-.15, True), 25):
                x, y, z = cv.point(s, q)
                if abs(x)+gap <= hull.half_width(s, z):
                    continue
                if any(_in_wing(w, abs(x), y, z) for w in wings):
                    continue
                bad.append((round(abs(x)-hull.half_width(s, z), 2), R["name"], round(s, 1), round(x, 1), round(z, 1)))
    if bad:
        worst = {}
        for b in sorted(bad):
            worst[b[1]] = b
        raise ValueError(f"rooms poke through the hull (by, room, s, x, z): {list(worst.values())}")


def _in_wing(w, x, y, z):
    ts = np.linspace(0, 1, 41)
    t = float(np.interp(x, [w.f[0](q) for q in ts], ts))
    le, te = float(w.f[1](t)), float(w.f[2](t))
    if x < w.f[0](0) or not te < y < le:
        return False
    c = (le-y)/(le-te)
    return w.raw(c, t, 0, -1)[2]+.05 < z < w.raw(c, t, 0, 1)[2]-.05


# ---------------------------------------------------------------- the painted picture
def picture(hull, body_scales, wing_scales, *, name, lettering, dark_from, belly=.15, seed=3, size=4096, per_m=110,
            wing_cells=(9, 26), nose_marks=()):
    """The atlas for a whole ship. Returns atlas, body, wing top and wing underside regions."""
    at = Atlas(size, size, BONE, .54, seed)
    at.px_per_m = per_m
    k = size/4096
    body = at.region(int(4080*k), int(2000*k), (hull.s0, hull.s1), (0, 1))
    top = at.region(int(2030*k), int(2060*k), (0, 1.05), (0, 1))
    under = at.region(int(2030*k), int(2060*k), (0, 1.05), (0, 1))
    rng = np.random.default_rng(seed)
    hot = np.random.default_rng(seed+9)
    glow = lambda: float(hot.uniform(.10, .34))                # each belly plate takes the heat a little differently
    L = hull.s1-hull.s0
    paint_scales(body, body_scales)
    # belly: the same scales, baked dark. The border wanders so it never makes a stripe
    n = max(18, len({round(s.u0, 3) for s in body_scales})*2)
    wob = lambda s: .018*math.sin(s*9/L*2)+.012*math.sin(s*23/L*2+1)
    ds = L/n
    for i in range(n+1):
        s = hull.s0+i*ds
        for lo, hi, cnt in ((0, belly, 5), (1-belly, 1, 5)):
            w = (hi-lo)/cnt
            for j in range(cnt+1):
                a = lo+w*(j-(i % 2)*.5)
                e = a+w/2 if lo == 0 else 1-(a+w/2)
                if e < belly+wob(s) and lo-1e-9 <= a+w/2 <= hi+1e-9:
                    sc = Scale(s+ds*1.3, s-ds*.2, max(lo, a), min(hi, a+w), float(rng.normal(0, 1)))
                    paint_scales(body, [sc], "#5F5B55" if rng.random() > .12 else "#77726A", 1.0, 3, "#2A2825", glow())
    # dark burnt nose
    pts = [(dark_from-.03*L*(.5+.5*math.sin(q*31)+.35*math.sin(q*67)), q) for q in np.linspace(0, 1, 60)]
    body.poly(pts+[(hull.s1, 1), (hull.s1, 0)], EDGE, rough=.48, heat=.6)
    body.line(pts, 5, "#7B756A", alpha=.5)
    cracks(body, 70, (hull.s0, hull.s1), (.16, .84), (L*.008, .008), seed+1)
    body.streaks(hull.s0+L*.05, .2, hull.s1-L*.05, .8, 60, L*.03, "#5A5145", .14)
    for a, q, px in lettering:
        body.text(name, a, q, px*k, EDGE, turn=q > .5, tracking=px*.12)
    # wings
    top.fill(BONE)
    paint_scales(top, wing_scales)
    for r in (top, under):
        r.poly([(0, 0)]+[(.045+.018*math.sin(t*40)+.012*math.sin(t*93), t) for t in np.linspace(0, 1, 90)]+[(0, 1)], EDGE, rough=.45, heat=.7)
    under.fill("#5F5B55")
    under.rect(0, 0, 1.05, 1, heat=.2)
    nc, nt = wing_cells
    cells = [Scale(i/nc-.02, (i+1.25)/nc, max(0, (j-(i % 2)*.5)/nt), min(1, (j+1-(i % 2)*.5)/nt), float(rng.normal(0, 1)))
             for i in range(nc-1, -1, -1) for j in range(nt+1)]
    for c in cells:
        if c.v1 > c.v0:
            paint_scales(under, [c], "#5F5B55" if rng.random() > .1 else "#77726A", 1.0, 3, "#2A2825", glow())
    under.poly([(0, 0)]+[(.05+.02*math.sin(t*37), t) for t in np.linspace(0, 1, 60)]+[(0, 1)], "#3A3835", rough=.5, heat=.7)
    cracks(top, 60, (.05, .95), (0, 1), (.012, .006), seed+2)
    return at, body, top, under


def porthole(ship, body, inside, room, cell, at):
    """Round window from a room through to the hull. cell is the hole in the hull."""
    R, h = inside.c[room], body.hull
    cv = R["cave"]
    o = body.window(cell, 2.3)
    zs = sorted(h.point(at, q)[2] for q in cell[2:])
    port = cell[2] > .5
    q = sorted(cv.q_at(at, z, port) for z in zs)
    mine = (cell[0], cell[1], *q)
    R["holes"].append(mine)
    if fine():
        i = Opening(cv.point, mine, 2.3)
        a, b = o.ring(1, -.035), i.ring(1, -.03)
        ins = ship.inside
        c = np.mean(a+b, 0)
        side = cv.point(at, sum(q)/2, -1.0)
        ins.join(strip(i.ring(1.03, .0, True), i.ring(1.12, -.01), R["wall"], side))
        ins.join(strip(i.ring(1.12, -.01), i.ring(1.06, -.03), "bone", side))
        ins.join(strip(i.ring(1.06, -.03), b, "bone", side))
        ins.join(strip(a, b, "bone", c))
        ins.join(o.disc("glass", -.034, 1.0, away=False))
    return o


def console(ship, x, y, z, w, screens, h=.72, d=.5):
    """Dashboard grown across the front of a seat. screens: name, x, width, height."""
    n = 15
    m = Mesh()
    prof = [(.0, .0), (-.10, h*.6), (-.22, h-.06), (-.18, h), (.12, h+.10), (d, h+.02), (d, 0)]
    pts = [(x+w/2*u, y+a-.16*u*u*(j < 5), z+c-.05*u*u) for j, (a, c) in enumerate(prof) for u in np.linspace(-1, 1, n)]
    f = [(j*n+i, j*n+i+1, (j+1)*n+i+1, (j+1)*n+i) for j in range(len(prof)-1) for i in range(n-1)]
    m.join(facing(Mesh().add(pts, f, "grown", smooth=True), (x, y+.15, z+h*.4)))
    m.join(limb([(x+w/2*u, y-.20-.16*u*u, z+h-.02-.05*u*u) for u in np.linspace(-1, 1, n)], .035, "bone", 8))
    for k in range(9):                                         # pebble switches along the lip
        u = -.8+.2*k
        m.join(P.lathe([(.022, 0), (.02, .014), (0, .018)], (AMBER, STEEL, CUSHION)[k % 3], 10).at(x+w/2*u, y-.05-.16*u*u, z+h+.045-.05*u*u))
    ship.inside.join(m)
    ship.solid((x, y+d/2-.1, z+h/2), (w, d+.2, h), kind="furniture")
    for name, dx, sw, sh in screens:
        u = dx*2/w
        screen(ship, name, (x+dx, y+.02-.16*u*u, z+h+.12+sh*.28), sw, sh, turn=-u*14, tilt=22)


def ramp_door(ship, body, inside, name, room, cell, at, w, h, floor, ground, tongue=0.0, airtight=True):
    """Side door in the starboard hull that drops to the ground, its inner face the way up.
    tongue: extra length that slides out from under the leaf once it is down."""
    hull, R = body.hull, inside.c[room]
    cv, o = R["cave"], inside.o
    op = body.cut(cell, 6, .95, 40)
    ship.outside.join(op.collar("paint", body.uv, .03, .05))
    y = at-o
    a, b = hull.point(cell[0], cell[2]), hull.point(cell[1], cell[2])
    hinge = (min(a[0], b[0])-.01, y, floor-.02)
    # tunnel between room and hull
    g = w/2+.10
    q0, q1 = cv.q_at(at, floor-.2), cv.q_at(at, floor+min(h+.12, cv.h*.92))
    R["holes"].append((at-g, at+g, q0, q1))
    R["cuts"].append((at-w/2-.05, at+w/2+.05, False))
    if fine():
        n = 33
        inner = [cv.point(at+u, q0+(q1-q0)*c) for u, c in arch(2*g, 1, n, square=True)]
        zc = [hull.q_at(at, floor+c) for _, c in arch(w, h, n)]
        outer = [hull.point(at+u, q, -.055) for (u, _), q in zip(arch(w, h, n), zc)]
        c = (hinge[0]-.2, y, floor+1)
        ship.inside.join(strip(inner, outer, "bone", c, closed=False))
        rim = [hull.point(at+u, cell[2]-.01+(cell[3]-cell[2]+.02)*v, -.056) for u, v in arch(cell[1]-cell[0]+.1, 1, n, square=True)]
        ship.inside.join(strip(outer, rim, "bone", (hinge[0]+3, y, floor+1), closed=False))
        x0 = cv.cx+cv.half_width(at, floor)-.05
        ship.inside.join(Mesh().add([(x0, y-w/2, floor), (hinge[0]+.05, y-w/2, floor), (hinge[0]+.05, y+w/2, floor), (x0, y+w/2, floor)], [(0, 1, 2, 3)], "darkmetal"))
    x0 = cv.cx+cv.half_width(at, floor+.9)-.1
    ship.solid(((x0+hinge[0])/2, y, floor-.06), (hinge[0]-x0+.3, w+.1, .12), kind="floor")
    for s in (1, -1):
        ship.solid(((x0+hinge[0])/2+.05, y+s*(w/2+.1), floor+h/2), (hinge[0]-x0+.1, .1, h))
    # the leaf, modelled shut
    top = min((hull.point(s, cell[3]) for s in (cell[0], at, cell[1])), key=lambda p: p[0])     # the hull may taper along the door
    reach = math.hypot(top[0]-hinge[0], top[2]-hinge[2])
    lean = math.degrees(math.atan2(top[0]-hinge[0], top[2]-hinge[2]))      # how far the shut leaf already leans out
    total = reach*.97+tongue
    drop = math.degrees(math.asin(min(.75, (floor-ground)/total)))
    leaf = ship.part(name, hinge)
    leaf.join(op.leaf("paint", body.uv, .07).at(*[-q for q in hinge]))
    d = np.array([math.sin(math.radians(lean)), 0, math.cos(math.radians(lean))])
    nrm = np.array([-d[2], 0, d[0]])                           # towards the room when shut, upwards when open
    def deck(length, middle, lift, width, mat):
        """A flat walkway along the ramp with treads, so feet do not follow the curve of the hull."""
        m = np.eye(4)
        m[:3, 1], m[:3, 2] = d, nrm
        m[:3, 0], m[:3, 3] = np.cross(d, nrm), nrm*lift+d*middle
        g_ = P.slab(P.rounded(width, length, .16, 5), -.03, .03, mat)
        if detail() < 2:
            for k in range(int(length/.3)):
                v = -length/2+.18+k*.3
                g_.join(limb([(-width*.42, v, .03), (width*.42, v, .03)], .016, "darkmetal", 6))
        return g_.moved(m)
    leaf.join(deck(reach*.93, reach*.485, .03, w*.84, "resin"))
    ship.moves(leaf, name, turn=90+drop-lean, axis="y", start=0, end=.7 if tongue else 1)
    if tongue:
        t = ship.part(name+"_tongue", hinge, parent=name)
        L = min(tongue+.35, reach*.95)
        g_ = deck(L, reach*.97-L/2, -.035, w*.76, "bone")
        t.join(g_)
        ship.moves(t, name, slide=tongue, axis=tuple(d), start=.7, end=1)
    ship.door(name, (hinge[0], y, floor), (w, h), (room, "outside"), airtight, seconds=3.5 if tongue else 3)
    ship.solid((hinge[0], y, floor+h/2), (.12, w+.1, h), door=name)
    r = math.radians(drop)
    c = (hinge[0]+math.cos(r)*total/2, y, floor-math.sin(r)*total/2-.05)
    ship.solid(c, (total, w, .08), rot("y", drop), "ramp", name, "open")
    ship.entry(name.replace("door_", ""), (hinge[0]+math.cos(r)*total+.8, y, ground), name)
    ship.mark(name+"_foot", (hinge[0]+math.cos(r)*total, y, ground))


def belly_ramp(ship, body, inside, name, room, s0, s1, w, ground):
    """A wide ramp in the belly under a room, hinged at its forward end. Its inner face is a wedge that
    starts at floor height, so it is a shallow dip in the floor when shut. The room needs floor_hole (s0, s1, -w/2, w/2)."""
    hull, o, R = body.hull, inside.o, inside.c[room]
    z0, y0, y1 = R["z0"], s0-o, s1-o
    dq = (w/2+.15)/hull.perimeter((s0+s1)/2)
    op = body.cut((s0-.15, s1+.15, -dq, dq), 9, .985, 40)
    ship.outside.join(op.collar("paint", body.uv, .04, .1, "darkmetal"))
    zb = hull.point((s0+s1)/2, 0)[2]
    if fine():                                                 # sides of the hole
        up = [(w/2, y0, z0), (w/2, y1, z0), (-w/2, y1, z0), (-w/2, y0, z0)]
        dn = [(a*1.02, b, zb+.05) for a, b, _ in up]
        ship.inside.join(strip(up, dn, "darkmetal", (0, (y0+y1)/2, z0-.4), smooth=False))
        ship.inside.join(limb([*[(a*1.03, b+(.06 if b > y0 else -.06), z0) for a, b, _ in up], (w/2*1.03, y0-.06, z0)], .06, "bone"))
    pv = (0, y1, z0)
    L = s1-s0
    dip = z0-(zb+.18)
    pre = math.degrees(math.atan2(dip, L))
    full = math.degrees(math.asin((z0-ground)/math.hypot(L, dip)))
    leaf = ship.part(name, pv)
    g = op.leaf("paint", body.uv, .08).at(*[-q for q in pv])
    if detail() < 2:
        k = w/2-.06
        top, low = [(k, 0, 0), (k, -L, -dip), (-k, -L, -dip), (-k, 0, 0)], [(k, 0, zb+.05-z0), (k, -L, zb+.05-z0), (-k, -L, zb+.05-z0), (-k, 0, zb+.05-z0)]
        g.join(strip(top, low, "bone", (0, -L/2, -dip*.7), True, smooth=False))
        g.join(facing(Mesh().add(top, [(0, 1, 2, 3)], "resin"), (0, -L/2, -9)))
        for j in range(int(L/.45)):
            t = (j+.5)/int(L/.45)
            g.join(limb([(-k*.94, -L*t, -dip*t+.01), (k*.94, -L*t, -dip*t+.01)], .03, "bone", 6))
    leaf.join(g)
    ship.moves(leaf, name, turn=full-pre, axis="x")
    ship.door(name, (0, y1-L/2, z0), (w, 3.0), (room, "outside"), True, seconds=6)
    for ang, when in ((pre, "shut"), (full, "open")):
        r, n = math.radians(ang), math.hypot(L, dip)
        ship.solid((0, y1-math.cos(r)*n/2, z0-math.sin(r)*n/2-.05), (w, n, .1), rot("x", ang), "ramp", name, when)
    ship.entry(name.replace("bay_", ""), (0, y1-math.cos(math.radians(full))*math.hypot(L, dip)-1.0, ground), name)


def pane(ship, surf, u, v, r, mat="lightwarm"):
    """A far-off porthole on a very large hull: lit glass in a ring, laid on the skin."""
    c = np.asarray(surf(u, v, 0))
    m = P.between(c, np.asarray(surf(u, v, .5)))
    g = P.lathe([(r*1.35, -.05), (r*1.3, .07), (r, .05)], "bone", 14)
    g.join(P.lathe([(r, .04), (0, .05)], mat, 14))
    ship.outside.join(g.moved(m))


def barbel(ship, hull, s, q, length, r, droop):
    """A sensing whisker that trails back from the chin."""
    if detail() == 2:
        return
    a, b = np.asarray(hull.point(s, q, -r)), np.asarray(hull.point(s, q, 1.0))
    n = (b-a)/np.linalg.norm(b-a)
    pts = [a+n*length*(.22*math.sin(1.9*t))+np.array([0, -length*t**1.3, -droop*t*t]) for t in np.linspace(0, 1, 9)]
    ship.outside.join(limb(pts, [r*(1-.85*t) for t in np.linspace(0, 1, 9)], "bone", 8))


def whorl(ship, inside, room, cy, floors, r_in, r_out, start=90, turn=1):
    """A spiral ramp up through the decks of a tall room, one turn per deck, round a grown column.
    floors: heights, lowest first. The upper floors are galleries with a round well for the ramp."""
    R = inside.c[room]
    cv, ins = R["cave"], ship.inside
    N = 28
    pos = lambda r, a, z: (r*math.cos(a), cy+r*math.sin(a), z)
    a0 = math.radians(start)
    mid = (r_in+r_out)/2
    for z0, z1 in zip(floors, floors[1:]):
        th = [a0+turn*2*math.pi*k/N for k in range(N+1)]
        zs = [z0+(z1-z0)*k/N for k in range(N+1)]
        for o, mat, away in ((0, "resin", True), (-.22, "bone", False)):
            m = Mesh()
            v = [pos(r, a, z+o) for a, z in zip(th, zs) for r in (r_in-.1, r_out)]
            m.add(v, [(2*k, 2*k+1, 2*k+3, 2*k+2) for k in range(N)], mat, smooth=True)
            ins.join(facing(m, (0, cy, z0-50), away))
        ins.join(limb([pos(r_out-.02, a, z-.10) for a, z in zip(th, zs)], .13, "bone", 8))
        ins.join(limb([pos(r_out-.05, a, z+1.0) for a, z in zip(th[2:-2], zs[2:-2])], .035, "bone", 6))
        ins.join(limb([pos(r_out-.16, a, z-.20) for a, z in zip(th, zs)], .02, "lightcool", 5))
        for k in range(2, N-1, 2):
            ins.join(limb([pos(r_out-.05, th[k], zs[k]), pos(r_out-.05, th[k], zs[k]+1.0)], .022, "bone", 5))
        L = 2*math.pi*r_out/N
        for k in range(N):
            a, z = (th[k]+th[k+1])/2, (zs[k]+zs[k+1])/2
            rise = math.degrees(math.atan2(zs[k+1]-zs[k], 2*math.pi*mid/N))
            t = math.degrees(a)+(0 if turn > 0 else 180)        # local +Y runs up the ramp
            ship.solid(pos(mid, a, z-.06), (r_out-r_in, L*1.08, .12), chain(rot("z", t), rot("x", rise)), "ramp")
            if 2 <= k < N-2:
                ship.solid(pos(r_out+.03, a, z+.5), (.06, L*1.1, 1.0), rot("z", t), "rail")
    ps = [(1.5, 0), (1.15, .5), (.9, 2), (.86, (floors[-1]-floors[0])*.5), (1.0, floors[-1]-floors[0]+1), (1.7, cv.z0+cv.h-floors[0]-.35), (2.6, cv.z0+cv.h-floors[0])]
    ins.join(P.lathe([(r*r_in/1.0*.95, z) for r, z in ps], "bone", 28).at(0, cy, floors[0]))
    ship.solid((0, cy, (floors[0]+floors[-1])/2+1.5), (r_in*1.5, r_in*1.5, floors[-1]-floors[0]+3))
    # galleries
    hole = r_out+.04
    y0, y1 = R["s0"]-inside.o, R["s1"]-inside.o
    for z in floors[1:]:
        n = 48
        ring = [pos(hole, 2*math.pi*k/n, z) for k in range(n)]
        def edge(p):                                           # from the well out to the walls, along a ray
            dx, dy = p[0], p[1]-cy
            k = min(((y1 if dy > 0 else y0)-cy)/dy if abs(dy) > 1e-6 else 1e9, 1e9)
            for _ in range(6):                                 # the wall's half width depends on where the ray lands
                yy = min(max(cy+dy*k, y0), y1)
                k = min(k, (cv.half_width(yy+inside.o, z)+.03)/abs(dx) if abs(dx) > 1e-6 else 1e9)
            return (dx*k, cy+dy*k, z)
        out = [edge(p) for p in ring]
        # keep the four corners
        for sx in (1, -1):
            for yy in (y0, y1):
                c = (sx*(cv.half_width(yy+inside.o, z)+.03), yy, z)
                i = min(range(n), key=lambda q: math.dist(out[q], c))
                out[i] = c
        for dz, mat, away in ((0, R["floor"], True), (-.25, "bone", False)):
            ins.join(facing(strip([(a, b, z+dz) for a, b, _ in ring], [(a, b, z+dz) for a, b, _ in out], mat, (0, cy, z-50), True), (0, cy, z-50), away))
        ins.join(strip(ring, [(a, b, z-.25) for a, b, _ in ring], "bone", (0, cy, z-.1)))
        W = cv.hw
        for lo, hi in (((-W, y0), (W, cy-hole)), ((-W, cy+hole), (W, y1)), ((-W, cy-hole), (-hole, cy+hole)), ((hole, cy-hole), (W, cy+hole))):
            ship.solid(((lo[0]+hi[0])/2, (lo[1]+hi[1])/2, z-.125), (hi[0]-lo[0], hi[1]-lo[1], .25), kind="floor")
        for k in range(4):                                     # square hole to round hole
            a, q = math.radians(45+90*k), hole*1.23
            ship.solid(pos(q, a, z-.125), (hole*.46, hole*.84, .25), rot("z", 45+90*k), "floor")
        gap = 22
        arcs = np.radians(np.linspace(start+gap, start+360-gap, 40))
        ins.join(limb([pos(hole+.06, a, z+1.02) for a in arcs], .035, "bone", 6))
        for a in arcs[::3]:
            ins.join(limb([pos(hole+.06, a, z), pos(hole+.06, a, z+1.02)], .022, "bone", 5))
        for a, b in zip(arcs[::3], arcs[3::3]):
            c = (a+b)/2
            ship.solid(pos(hole+.06, c, z+.5), (.06, hole*(b-a)*1.02, 1.0), rot("z", math.degrees(c)), "rail")
