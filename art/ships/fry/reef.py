"""Reefwright's own shapes, shared by the Fry, Conger and Shoal.

Everything is grown: overlapping ceramic scales, scalloped wings with copper skin between ribs,
round-cornered openings, and rooms made of ribbed chambers. A `surf` below is any function
(u, v, out) -> point; `out` pushes away from the solid side.
"""
import copy
import math
import numpy as np
from shipkit import Atlas, Hull, Mesh, T, chain, detail, fine, prims as P, rot
from shipkit.loft import pchip
from shipkit.mats import COPPER, DARK, STEEL, pal
from shipkit import mesh, parts
from .grown import *  # noqa: F401,F403  (the ships use R.seat, R.bunk and the rest from here)
from .grown import AMBER, FRONT, INK, IVORY, bud, curve, egg, facing, frame, held, led, limb, loft, plate, pull, some, spare, stud, vein

BONE, EDGE, SKIN, COOL = "#D2CCBD", "#4A4744", "#9C5C38", "#DDF0F2"
SIDES = ((1, "right"), (-1, "left"))
SEAM = .012                                                 # the gap round anything shut, metres


# ---------------------------------------------------------------- small helpers
def sheet(surf, us, vs, mat, uv=None, out=0.0, smooth=True, ref=None):
    """Grid on a surface. out may be a number or a function (i, j) of the grid indices."""
    f = out if callable(out) else (lambda i, j: out)
    v = [surf(u, w, f(i, j)) for i, u in enumerate(us) for j, w in enumerate(vs)]
    n = len(vs)
    q = [(i*n+j, i*n+j+1, (i+1)*n+j+1, (i+1)*n+j) for i in range(len(us)-1) for j in range(n-1)]
    uvs = [[uv(us[k//n], vs[k % n]) for k in face] for face in q] if uv else None
    m = Mesh().add(v, q, mat, uvs, smooth)
    if ref is not None:
        return facing(m, ref)
    s = 0.0                                                    # each face is held against the way out right there
    for (idx, *_), (i, j) in zip(m.f, [(i, j) for i in range(len(us)-1) for j in range(n-1)]):
        a, b, c = (np.asarray(m.v[k], float) for k in (idx[0], idx[1], idx[2]))
        t = (us[i]+us[i+1])/2, (vs[j]+vs[j+1])/2
        s += float(np.dot(np.cross(b-a, c-a), np.subtract(surf(*t, .1), surf(*t, 0))))
    return m if s > 0 else m.flipped()


def strip(a, b, mat, ref, away=False, smooth=True, closed=True, uv=None):
    """Band between two lines with the same number of points, seen from ref unless away."""
    if uv is None:
        m = loft([a, b], mat, ref, away, closed)
        if not smooth:
            m.f = [(i, q, False, u) for i, q, _, u in m.f]
        return m
    n = len(a)
    f = [(k, (k+1) % n, n+(k+1) % n, n+k) for k in range(n if closed else n-1)]
    return facing(Mesh().add(list(a)+list(b), f, mat, [[uv[k] for k in q] for q in f], smooth), ref, away)


def fill(pts, mat, ref, away=True):
    """Flat cap inside a loop."""
    return facing(Mesh().add(pts, [tuple(range(len(pts)))], mat), ref, away)


def angles(end, n, closed=False):
    """n angles from 0 to end that always meet the corners of the square."""
    ts = np.linspace(0, end, n, endpoint=not closed)
    for c in np.arange(math.pi/4, end, math.pi/2):
        ts[np.argmin(abs(ts-c))] = c
    return ts


def oval(n_sharp, count):
    """Round-cornered loop in -1..1, and the matching points on the square around it."""
    out = []
    for t in angles(2*math.pi, count, True):
        c, s = math.cos(t), math.sin(t)
        k = max(abs(c), abs(s))
        out.append(((math.copysign(abs(c)**(2/n_sharp), c), math.copysign(abs(s)**(2/n_sharp), s)), (c/k, s/k)))
    return [a for a, _ in out], [b for _, b in out]


class Opening:
    """A round-cornered hole in a surface, described by the square cell (u0, u1, v0, v1) it is cut from."""

    def __init__(self, surf, cell, sharp=4, scale=.92, count=48):
        self.surf, self.cell = surf, cell
        self.count = (max(20, count*2//3) if spare() else count) if fine() else count//2 if mesh.ROUND > .5 else 16
        self.loop, self.square = oval(sharp, self.count)
        self.scale = scale
        self.mid = ((cell[0]+cell[1])/2, (cell[2]+cell[3])/2)
        self.half = ((cell[1]-cell[0])/2, (cell[3]-cell[2])/2)

    def uvw(self, p, k=1.0):
        return self.mid[0]+self.half[0]*p[0]*k, self.mid[1]+self.half[1]*p[1]*k

    def ring(self, k=1.0, out=0.0, square=False):
        """Points of the loop scaled by k, pushed out."""
        return [self.surf(*self.uvw(p, k*(1 if square else self.scale)), out) for p in (self.square if square else self.loop)]

    def between(self, k, t):
        """Loop points a part t of the way from the square cell to the round hole at scale k, in cell units."""
        return [tuple(a*(1-t)+b*t*k*self.scale for a, b in zip(p, q)) for p, q in zip(self.square, self.loop)]

    def fitted(self):
        """This opening drawn in all round by one seam, however large or long it is."""
        o = copy.copy(self)
        k = [float(np.linalg.norm(np.subtract(self.surf(*self.uvw((a, b), self.scale)), self.surf(*self.uvw((-a, -b), self.scale)))))/2 for a, b in ((1, 0), (0, 1))]
        o.half = tuple(h*(1-SEAM/m) for h, m in zip(self.half, k))
        return o

    def collar(self, mat, uv=None, lift=.03, depth=.12, inner=None):
        """The round lip that turns the square cell into a round hole."""
        ref = self.surf(*self.mid, -1.0)
        a = min(.09, 1/self.scale-1)
        steps = [(self.between(1+a, t), 0) for t in ((0, .3, .65) if fine() else (0,))]
        steps += [(self.between(1+a*k, 1), lift*o) for k, o in (((1, .25), (.75, .75), (.45, 1), (.18, .95), (0, .70)) if fine() else ((1, .5), (0, .7)))]
        rows = [[self.surf(*self.uvw(p), o) for p in ps] for ps, o in steps]
        uvs = [[uv(*self.uvw(p)) for p in ps] if uv else None for ps, _ in steps]
        m = Mesh()
        for p, q, u, v in zip(rows, rows[1:], uvs, uvs[1:]):
            m.join(strip(p, q, mat, ref, True, uv=u+v if uv else None))
        base = {}                                              # one skin, so the light runs smoothly over the lip
        ids = [base.setdefault(tuple(round(c, 6) for c in p), len(base)) for p in m.v]
        m.v, m.f = list(base), [(tuple(ids[k] for k in i), *r) for i, *r in m.f]
        m.join(strip(self.ring(1.03, -.012, True), rows[0], mat, ref, True, uv=[uv(*self.uvw(p, 1.03)) for p in self.square]+uvs[0] if uv else None))
        return m.join(strip(rows[-1], self.ring(1, -depth), inner or IVORY, self.surf(*self.mid, -depth/2)))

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
        self = self.fitted()
        m = self.disc(mat, 0, 1.0, uv=uv)
        if detail() == 1 and spare():                          # all in one material from afar
            inner = mat
        if detail() < 2:
            tint = uv if inner == mat else None
            e = [uv(*self.uvw(p, self.scale)) for p in self.loop]*2 if tint else None
            m.join(self.disc(inner, -thick, 1.0, uv=tint, away=False))
            m.join(strip(self.ring(1), self.ring(1, -thick), inner, self.surf(*self.mid, -thick/2), True, uv=e))
        if fine():                                             # stiff rim inside
            q = self.ring(.90, -thick)
            m.join(limb([*q, q[0]], thick*.40, "bone"))
        return m


# ---------------------------------------------------------------- scales
class Scale:
    """One plate: leading edge at u0, rounded trailing edge at u1, from v0 to v1."""
    def __init__(self, u0, u1, v0, v1, tone, bare=False):
        """bare: no plate lies over the leading edge, so that end is rounded too."""
        self.u0, self.u1, self.v0, self.v1, self.tone, self.bare = u0, u1, v0, v1, tone, bare

    def rear(self, w):
        """Trailing edge at w in -1..1."""
        return self.u1-(self.u1-self.u0)*.45*(1-math.sqrt(max(0, 1-abs(w)**2.6*.97)))

    def front(self, w):
        return self.u0+(self.u1-self.rear(w))*.75 if self.bare else self.u0

    def outline(self, n=9):
        ws = np.linspace(-1, 1, n)
        mid, h = (self.v0+self.v1)/2, (self.v1-self.v0)/2
        front = [(self.front(w), mid+h*w) for w in ws] if self.bare else [(self.u0, self.v0), (self.u0, self.v1)]
        return [front[0]]+[(self.rear(w), mid+h*w) for w in ws]+front[:0:-1]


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


def lay(surf, scales, uv, height, mat="paint", end=None):
    """The scales as real plates, each trailing edge standing proud of the next one. Those that hang over `end` get an underside."""
    m = Mesh()
    if detail() == 2:
        return m
    big = fine() and mesh.ROUND > .8
    nv = 13 if big else 9 if fine() else 5
    ws = np.linspace(-1, 1, nv) if not fine() else np.sin(np.linspace(-1, 1, nv)*1.35)/math.sin(1.35)
    cols = [(w, True) for w in ws]
    if fine():
        cols = [(-1, False)]+cols+[(1, False)]                 # the sides go down to the skin too
    nv = len(cols)
    for s in scales:
        mid, h = (s.v0+s.v1)/2, (s.v1-s.v0)/2
        lip = abs(s.u1-s.u0)*.012
        step = [(0, .05, 0), (.35, .38, 0), (.72, .73, 0), (.97, 1, 0), (1, .88, 0), (1, .5, .6), (1, None, .6)] if big else [(0, None, 0), (0, .3, 0), (.5, .6, 0), (1, 1, 0), (1, None, 0)] if fine() and spare() else [(0, .05, 0), (.5, .52, 0), (1, 1, 0), (1, None, 0)] if fine() else [(0, .05, 0), (1, 1, 0), (1, None, 0)]
        if s.bare and fine() and not spare():                  # nothing hides the front, so it has an edge as well
            step = [(0, None, 0), (0, .3, 0), (.1, .42, 0)]+[(t, max(up, .3+.4*t) if up else up, over) for t, up, over in step[1:]]
        pts, uvs = [], []
        for t, up, over in step:
            for w, on in cols:
                u, v = s.front(w)+(s.rear(w)-s.front(w))*t+math.copysign(lip*over, s.u1-s.u0), mid+h*w
                pts.append(surf(u, v, -.02 if up is None or not on else height*up*(1-.55*abs(w)**4)))
                uvs.append(uv(u, v))
        f = [(i*nv+j, i*nv+j+1, (i+1)*nv+j+1, (i+1)*nv+j) for i in range(len(step)-1) for j in range(nv-1)]
        g = facing(Mesh().add(pts, f, mat, uvs, True), surf((s.u0+s.u1)/2, mid, -1.0))
        if end is not None and s.u1 < end+.05:
            low = [surf(s.front(w)+(s.rear(w)-s.front(w))*t, mid+h*w, -.02) for t in (0, .35, .7, 1) for w, _ in cols]
            g.join(facing(Mesh().add(low, [(i*nv+j, i*nv+j+1, (i+1)*nv+j+1, (i+1)*nv+j) for i in range(3) for j in range(nv-1)], "darkmetal", smooth=True), surf((s.u0+s.u1)/2, mid, -1.0), False))
        m.join(g)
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
        e = o[1:14]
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
        self.ribs, self.scallop, self.m, self.low = list(ribs), scallop, m, None

    def root(self, hull, deep):
        """Cut the root off where it is `deep` metres inside the hull, so that it does not stand in the rooms."""
        cs, low = np.linspace(0, 1, 9), []
        for c in cs:
            t = 0.0
            while t < .5 and all(hull.half_width(p[1]+hull.o, p[2])-abs(p[0]) > deep and p[1]+hull.o > hull.s0 for p in (self.point(c, t+.01, 0, u) for u in (1, -1))):
                t += .01
            low.append(t)
        self.low = lambda c: float(np.interp(c, cs, low))
        return self

    def raw(self, c, t, out=0.0, up=1):
        if self.low:
            t = max(t, self.low(c))
        x, le, te, z, h = (float(f(t)) for f in self.f)
        r = self.ribs
        for a, b in zip(r, r[1:]):
            if a <= t <= b:
                te += min(self.scallop, .22*(le-te))*max(0, math.sin(math.pi*(t-a)/(b-a)))**.8
        q = min(max(c, 0), 1)
        s = 10*(.2969*math.sqrt(q)-.126*q-.3516*q*q+.2843*q**3-.1015*q**4)
        p = np.array([x, le+(te-le)*c, z+up*(h*s+.004*min(1, q/.0015)+out)])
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
               flap="flap", gills=True, copper=True, only=None, flap_turn=28, gill_turn=-42, lag=.4, hull=None, straight=False, slot=.006):
    """A pair of wings: ceramic front, heat gills that lift, copper skin, ribs and flaps.
    top and under are the painted regions, (c, t) in 0..1. straight: no bow in the flaps' hinge lines. slot: the gap before a flap, in c."""
    lod = detail()
    if straight:
        w = _Straight(w, t_flaps, c_gill[1], c_hinge)
    dt = (.018 if spare() else .012, .05 if spare() else .03, .08)[lod]
    lead = [np.r_[0, .0015, .005, .012, .025, .05], np.r_[0, .01, .05], np.r_[0, .05]][lod]
    cs = [np.r_[.05, .09, .15, .24, .34, c_gill[0]], np.r_[.05, .12, .25, c_gill[0]], np.r_[.05, .15, c_gill[0]]][lod]
    aft = [np.linspace(c_gill[0], c_hinge, 6), np.linspace(c_gill[0], c_hinge, 3), np.r_[c_gill[0], c_hinge]][lod]
    skin = "copperskin" if copper else "paint"
    for side, word in SIDES:
        if only and word != only:
            continue
        O = ship.outside
        up, dn = w.surf(1, side), w.surf(-1, side)
        tt = w.ts(0, 1, dt)
        mid = w.point(.4, .5, 0, 1, side)
        for f in (up, dn):                                     # the burnt leading edge, one clean line
            O.join(sheet(f, lead, tt, "paint:"+EDGE, lambda c, t: top.uv(c+.10, t)))
        O.join(sheet(up, cs, tt, "paint", top.uv))
        if lod == 2 and gills:                                 # far off the shut gill covers are the skin itself
            b = max(b for b in w.ribs if b <= .93)
            a = _clear_of(hull, w, w.ribs[0], w.ribs[1], c_gill, scale_h, gill_turn)
            a = w.ribs[1] if a is None else a
            mid = [a, *(t for t in tt if a < t < b), b]
            O.join(sheet(up, aft, [t for t in tt if t < a]+[a], skin, None if copper else top.uv))
            O.join(sheet(up, aft, [b]+[t for t in tt if t > b], skin, None if copper else top.uv))
            O.join(sheet(up, c_gill, mid, "paint", top.uv))
            O.join(sheet(up, [c_gill[1], c_hinge], mid, skin, None if copper else top.uv))
        else:
            O.join(sheet(up, aft, tt, skin, None if copper else top.uv))
        O.join(sheet(dn, list(cs)+list(aft)[1:], tt, "paint", under.uv))
        for s in scales:                                       # the first row ends round against the burnt edge
            s.bare = s.bare or s.u0 < min(q.u0 for q in scales)+1e-6
        O.join(lay(up, scales, top.uv, scale_h))
        # tip and root are closed by their own thinness; the open slot at the hinge is not
        for k, (t0, t1) in enumerate(t_flaps):
            _flap(ship, w, side, f"{flap}_{word}"+(f"_{k+1}" if len(t_flaps) > 1 else ""), f"{flap}_{word}",
                  t0, t1, c_hinge, dt, skin, top, under, rib_r, flap_turn, slot)
        edge = [0]+[e for f in t_flaps for e in f]+[1]
        for a, b in zip(edge[::2], edge[1::2]):                 # fixed trailing edge between flaps
            if b-a > 1e-6:
                t2, c2 = w.ts(a, b, dt), np.linspace(c_hinge, 1, 3 if lod < 2 else 2)
                O.join(sheet(up, c2, t2, skin, None if copper else top.uv))
                O.join(sheet(dn, c2, t2, "paint", under.uv))
                O.join(strip([up(1, t) for t in t2], [dn(1, t) for t in t2], "bone", w.point(.5, (a+b)/2, 0, 0, side), True, closed=False))
                for t in (a, b) if lod < 2 else ():
                    if 0 < t < 1:
                        O.join(strip([up(c, t) for c in c2], [dn(c, t) for c in c2], "bone", w.point(.9, (a+b)/2, 0, 0, side), True, closed=False))
        if lod < 2:
            for r in w.ribs[1:-1]:
                inflap = any(a <= r <= b for a, b in t_flaps)
                O.join(_rib(w, r, side, .2, c_hinge-.005 if inflap else 1.02, rib_r))
        if gills and lod < 2:
            r = w.ribs
            for k, (a, b) in enumerate(zip(r, r[1:])):
                if b > .93:
                    continue
                m = (b-a)*(rib_r+SEAM)/min(np.linalg.norm(np.subtract(w.point(c, b, 0, 1, side), w.point(c, a, 0, 1, side))) for c in c_gill)      # a seam from the ribs
                a, b = _clear_of(hull, w, a+m, b-m, c_gill, scale_h, gill_turn), b-m
                if a is None:
                    continue
                _gill(ship, w, side, f"panel_{word}_{k+1}", a, b, c_gill, top, scale_h, gill_turn, k/len(r)*lag, 1-lag+k/len(r)*lag)


class _Straight:
    """A wing whose lines of equal c, behind the gills, are bent so that c_hinge runs straight along every flap. A bowed hinge would swing out through the wing."""
    def __init__(self, w, flaps, c_gill, c_hinge):
        self.w, self.cg, self.ch, self.at = w, c_gill, c_hinge, []
        mid = lambda c, t: (np.asarray(w.point(c, t, 0, 1))+w.point(c, t, 0, -1))/2
        for t0, t1 in flaps:
            a, b = mid(c_hinge, t0), mid(c_hinge, t1)
            u, ts, cs = (b-a)/np.linalg.norm(b-a), np.linspace(t0, t1, 120), np.linspace(c_gill+.01, .99, 60)
            off = lambda p: (p[1]-a[1])*u[0]-(p[0]-a[0])*u[1] if abs(u[0]) > .3 else p[1]-a[1]-(p[2]-a[2])*u[1]/u[2]
            self.at.append((ts, [float(np.interp(0, [-off(mid(c, t)) for c in cs], cs)) for t in ts]))

    def __getattr__(self, k):
        return getattr(self.w, k)

    def c(self, c, t):
        for ts, cs in self.at:
            if c > self.cg and ts[0] < t < ts[-1]:
                return float(np.interp(c, (self.cg, self.ch, 1, 2), (self.cg, np.interp(t, ts, cs), 1, 2)))
        return c

    def point(self, c, t, *a, **k):
        return self.w.point(self.c(c, t), t, *a, **k)

    def surf(self, up=1, side=1):
        return lambda c, t, out=0.0: self.point(c, t, out, up, side)


def _gill_hinge(w, side, c, t0, t1):
    """The leading edge of a gill cover bows forward: its axis lies under the foremost point, so that no part of it dips."""
    pv, ax = _hinge(w, side, c, t0, t1, 1)
    e = np.asarray(ax)/np.linalg.norm(ax)
    f = np.array([-e[1], e[0], 0])/math.hypot(*e[:2])          # forward along the wing
    ahead = max(float((np.asarray(w.point(c, t, 0, 1, side))-pv) @ f) for t in np.linspace(t0, t1, 9))
    return tuple(np.asarray(pv)+f*max(0, ahead)), ax


def _clear_of(hull, w, t0, t1, c, h, turn):
    """Where the inner edge of a gill cover must start so that it stays outside the hull all the way up.
    None if hardly any of it would be left."""
    if hull is None or w.point(c[0], t0)[0] > max(hull.half_width(s, .3) for s in np.linspace(hull.s0, hull.s1, 20))+1:
        return t0
    for t in np.arange(t0, t0+(t1-t0)*.7, (t1-t0)*.02):
        pv, ax = _gill_hinge(w, 1, c[0], t, t1)
        ps = np.array([w.point(q, t, o, 1)-np.array(pv) for q in np.linspace(*c, 6) for o in (0, h*1.3)])
        ax = np.asarray(ax)/np.linalg.norm(ax)
        far = lambda p: p[0]-hull.half_width(p[1]+hull.o, p[2])
        if all(far(p) > .03+h for a in np.linspace(0, turn, 9) for p in ps @ np.asarray(rot(ax, a))[:3, :3].T+pv):
            return float(t)
    return None


def _rib(w, t, side, c0, c1, r):
    n = 9 if fine() else 4
    return limb([w.point(c, t, r*.35, 1, side) for c in np.linspace(c0, c1, n)],
                [r*(.35+.9*math.sin(math.pi*min(1, .12+.80*(1-k/(n-1))))) for k in range(n)], "bone", 8, bend=0 if spare() else 12, ends=not spare())


def _hinge(w, side, c, t0, t1, up=0):
    """Pivot and an axis that always runs towards starboard, so +turn drops a trailing edge."""
    a, b = (np.asarray(w.point(c, t, 0, 1, side))*.5+np.asarray(w.point(c, t, 0, -1, side))*.5 if not up
            else np.asarray(w.point(c, t, 0, 1, side)) for t in (t0, t1))
    return tuple((a+b)/2), tuple((b-a)*side)


def _flap(ship, w, side, name, group, t0, t1, c0, dt, skin, top, under, rib_r, turn, slot=.006):
    pv, ax = _hinge(w, side, c0, t0, t1)
    f = ship.part(name, pv)
    g = Mesh()
    wide, deep = (np.linalg.norm(np.subtract(w.point(*a, 0, 1, side), w.point(*b, 0, 1, side))) for a, b in (((c0, t0), (c0, t1)), ((c0, (t0+t1)/2), (1, (t0+t1)/2))))
    e = (t1-t0)*min(.012, (.012 if name.startswith("rudder") else .05)/wide)   # no wider than a hand on the largest wings, a seam on a fin
    t2, c2 = w.ts(t0+e, t1-e, dt), np.linspace(c0+slot, 1, (4, 3, 2)[detail()])
    up, dn = w.surf(1, side), w.surf(-1, side)
    g.join(sheet(up, c2, t2, skin, top.uv if skin == "paint" else None))
    g.join(sheet(dn, c2, t2, "paint", under.uv))
    if detail() < 2:
        ref = w.point(1, (t0+t1)/2, 0, 1, side)
        # a round nose about the hinge, in a cove: however far it turns, no sky shows between it and the wing
        mid = lambda c, t: (np.asarray(up(c, t))+dn(c, t))/2
        nose, cove = [], []
        for t in t2:
            m, n = mid(c0, t), (np.asarray(up(c0, t))-dn(c0, t))/2
            fwd = mid(c0-.02, t)-m
            per, thick = np.linalg.norm(fwd)/.02, np.linalg.norm(n)
            fwd *= thick/np.linalg.norm(fwd)
            nose.append([up(c2[0], t), *(tuple(m+(n*math.sin(p)+fwd*math.cos(p))*.9) for p in np.linspace(math.pi/2, -math.pi/2, 7 if fine() else 3)), dn(c2[0], t)])
            cove.append(c0-(thick+.012)/per)
        for a, b in zip(zip(*nose), list(zip(*nose))[1:]):
            g.join(strip(list(a), list(b), "bone", mid((c0+c2[0])/2, (t0+t1)/2), True, closed=False))
        for ring in (nose[0], nose[-1]):
            g.join(fill(ring, "bone", mid(c0, (t0+t1)/2), True))
        g.join(strip([up(1, t) for t in t2], [dn(1, t) for t in t2], "bone", w.point(c2[0], (t0+t1)/2, 0, 0, side), True, closed=False))
        for t in (t2[0], t2[-1]):
            g.join(strip([up(c, t) for c in c2], [dn(c, t) for c in c2], "bone", w.point(c2[1], (t0+t1)/2, 0, 1, side), True, closed=False))
        for r in w.ribs[1:-1]:
            if t0 < r < t1:
                g.join(_rib(w, r, side, c0+slot+.004, 1.03, rib_r*.8))
        if slot*deep/(1-c0) > .05:                             # a wide slot has a lip over it, or the sky shows through the wing
            lip = sheet(up, [c0-.002, c0+slot*1.5], t2, "bone", out=.012)
            ship.outside.join(lip).join(sheet(up, [c0-.002, c0+slot*1.5], t2, "bone", out=.012).flipped())
        # the closed back of the cove left on the wing
        ship.outside.join(strip([up(c, t) for c, t in zip(cove, t2)], [dn(c, t) for c, t in zip(cove, t2)], "bone", w.point(.4, (t0+t1)/2, 0, 1, side), True, closed=False))
    f.join(g.at(*[-q for q in pv]))
    ship.moves(f, group, turn=-turn, axis=ax)               # +1 lifts the trailing edge


def _gill(ship, w, side, name, t0, t1, c, top, h, turn, start, end):
    """A ceramic cover that lifts to let the copper below shed heat. The veins under it glow only when it is open."""
    pv, ax = _gill_hinge(w, side, c[0], t0, t1)
    part = ship.part(name, pv)
    nt, nc = ((17, 4), (4, 3), (2, 2))[detail()]
    up = w.surf(1, side)
    ts, k = np.sin(np.linspace(-1, 1, nt)*1.4)/math.sin(1.4), (t1-t0)/2
    mid = (t0+t1)/2
    def at(i, j, o):
        rear = c[1]-(c[1]-c[0])*.35*(1-math.sqrt(max(0, 1-abs(ts[j])**2.6*.97)))
        cc = c[0]+(rear-c[0])*i/(nc-1)
        return up(cc, mid+k*ts[j], o), top.uv(cc, mid+k*ts[j])
    g = Mesh()
    ref = up(c[0]+.05, mid, -1.0)
    for o, away in ((h*1.3, True), (h*.35, False)):
        v, uv = zip(*[at(i, j, o) for i in range(nc) for j in range(nt)])
        f = [(i*nt+j, i*nt+j+1, (i+1)*nt+j+1, (i+1)*nt+j) for i in range(nc-1) for j in range(nt-1)]
        g.join(facing(Mesh().add(v, f, "paint", list(uv), True), ref, away))
    if detail() < 2:
        ring = [(0, j) for j in range(nt)]+[(i, nt-1) for i in range(1, nc)]+[(nc-1, j) for j in range(nt-2, -1, -1)]+[(i, 0) for i in range(nc-2, 0, -1)]
        A, B = [at(*q, h*1.3) for q in ring], [at(*q, 0) for q in ring]          # the rim reaches the skin: no slit when shut
        g.join(strip([a[0] for a in A], [b[0] for b in B], "paint", up((c[0]+c[1])/2, mid, h), True, uv=[a[1] for a in A]+[b[1] for b in B]))
    part.join(g.at(*[-q for q in pv]))
    ship.moves(part, "panels", turn=turn, axis=ax, start=round(start, 3), end=round(end, 3))
    if fine():
        for v in (-.45, .1, .55):
            pts = [up(c[0]+(c[1]-c[0])*q, mid+k*(v+.16*math.sin(9*q+7*v)), .004) for q in np.linspace(.15, .82, 7)]
            ship.outside.join(limb(pts, h*.14, "lightamber", 4, bend=0 if spare() else 12))


# ---------------------------------------------------------------- the outside of the body
class Body:
    """Collects openings in the hull, then makes the skin round them."""

    def __init__(self, ship, hull, reg):
        self.ship, self.hull, self.reg, self.holes, self.bare, self.panes = ship, hull, reg, [], [], []

    def cut(self, cell, sharp=4, scale=.92, count=48):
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
        self.panes.append(tuple(cell))
        O = self.ship.outside
        O.join(o.collar("paint", self.uv, .04, depth if inner is None else .035))   # the room's own tunnel goes on from the pane
        O.join(o.disc(glass, -.03, 1.0))
        if detail() < 2:
            O.join(limb([*(p := o.ring(1.0, .035)), p[0]], frame, "bone", 8))
            for k in range(bars):
                y = -1+2*(k+1)/(bars+1)
                e = math.sqrt(max(.05, 1-abs(y)**4))**.5*.93
                O.join(limb([o.surf(*o.uvw((x*e, y), o.scale), -.02) for x in np.linspace(-1, 1, 6)], frame*.7, "bone", 6))
        if inner is not None and fine():
            i, ins = Opening(inner, cell, sharp), self.ship.inside
            mid, look = np.mean([o.ring(1, -.03), i.ring(1, 0)], (0, 1)), i.surf(*i.mid, -1.0)
            ins.join(loft([i.ring(1.04, 0, True), i.ring(1.085, .0), i.ring(1.06, -.012)], "grown", look, False))   # lining up to the round frame
            ins.join(strip(o.ring(1, -.035), i.ring(1, .01), IVORY, mid))
            ins.join(o.disc(glass, -.034, 1.0, away=False))
            ins.join(limb([*(p := i.ring(1.03, -.02)), p[0]], frame*1.15, "bone", 12))
        return o

    def well(self, name, group, cell, hinge, turn, depth, start=0.0, end=1.0, sharp=5, lean=0.0, cap="darkmetal"):
        """A covered hollow in the belly for a leg or a lift engine. hinge: the edge 'u0', 'u1', 'v0' or 'v1'. lean: how far its roof lies to starboard of its mouth."""
        o = self.cut(cell, sharp)
        O, h = self.ship.outside, self.hull
        O.join(o.collar("paint", self.uv, .02, .05, "darkmetal"))
        if detail() < 2:
            low, z = o.ring(1, -.05), o.surf(*o.mid)[2]+depth
            top = [(x*.98+.02*o.surf(*o.mid)[0]+lean, y, z) for x, y, _ in low]
            c = np.mean(low+top, 0)
            O.join(strip(low, top, "darkmetal", c))
            O.join(fill(top, cap, c, False))
            if fine() and group in ("gear", "bay_probe"):                     # ribs round the walls and a pipe down each side
                size = float(np.linalg.norm(np.subtract(o.surf(cell[0], o.mid[1]), o.surf(cell[1], o.mid[1]))))
                r = min(.05, size*.014)
                for t in (.35, .72):
                    p = [np.asarray(a)*(1-t)+np.asarray(b)*t for a, b in zip(low, top)]
                    O.join(limb([*(q := [a+(c-a)*.012 for a in p]), q[0]], r, "bone", 8, 25))
                for k in (0, len(top)//2):
                    a, b, e = (np.asarray(top[(k+j) % len(top)]) for j in (-len(top)//9, 0, len(top)//9))
                    O.join(vein([v+(c-v)*[g, g, 0]-np.array([0, 0, r*q]) for v, g, q in ((a, .10, 0), (a, .12, 2.5), (b, .12, 3), (e, .12, 2.5), (e, .10, 0))], r*.7, COPPER))
        # the hinge lies along the door's own edge, not the hole's: pivot and edge agree, so the edge stays in its seam
        f = o.fitted()
        k = "uv".index(hinge[0])
        edge = lambda t, out=0.0: np.asarray(o.surf(*f.uvw((t, -1 if hinge == "v0" else 1) if k else (-1 if hinge == "u0" else 1, t), o.scale), out))
        a, b = edge(-.5), edge(.5)
        ax = (b-a)/np.linalg.norm(b-a)
        q = edge(0)+((a+b)/2-edge(0))/2                        # half way between the middle of the edge and the ends of it
        into = np.asarray(o.surf(*o.mid))-q
        into -= ax*(into @ ax)
        far = float(np.linalg.norm(into))
        into /= far
        nr = edge(0, 1.0)-edge(0)
        nr /= np.linalg.norm(nr)
        pv = tuple(q+(into-nr)*.012)
        leaf = self.ship.part(name, pv)
        if detail() < 2 or group == "gear":                    # far off the skin has no holes, so small covers are not needed
            g = o.leaf("paint", self.uv, .04)
            if fine():                                         # two curved arms from the door to barrels on the hinge line
                r = min(.09, .012+far*.05)
                wide = float(np.linalg.norm(edge(1)-edge(-1)))
                reach = far*(.5 if group == "gear" else .34)
                knuckle = max(.018, r*.6)
                at = lambda t, i, d: pv+ax*t+into*i-nr*d
                for t in (-.26, .26) if sharp > 3 else (-.17, .17):
                    t *= wide
                    g.join(limb([at(t, reach, .05), at(t, reach*.55, .03+r*1.6), at(t, r, .02+r), at(t, 0, 0)], [r*.8, r, r*.8, knuckle*.9], IVORY, 8, ends=False))
                    barrel = [at(t-r, 0, 0), at(t+r, 0, 0)]
                    O.join(limb(barrel, knuckle, "bone", 10, ends=False))
                    O.join(limb([at(t, r*1.5, min(depth*.8, r*3)), at(t, r*.6, r*1.2), at(t, 0, 0)], [r, r*.8, knuckle*.9], "bone", 8, ends=False))
            leaf.join(g.at(*[-c for c in pv]))
        a, b = q-ax, q+ax
        mid = np.asarray(o.surf(*o.mid))-pv                   # open downwards, whichever way the edge runs
        s = 1 if np.cross(ax, mid)[2] < 0 else -1
        self.ship.moves(leaf, group, turn=turn*s, axis=tuple(ax), start=start, end=end)
        return o

    def finish(self, step, count, scales=(), height=.03, plain=(), nose=None, belly=.15, burnt=EDGE):
        """plain: cells left without raised scales, for lettering. nose: where the burnt end begins. belly: q where the baked belly begins;
        a row of dark plates covers that line, so its edge is a real one."""
        d, h, hull = detail(), self.holes, self.hull
        hull.cuts = ()
        keep = clear(clear(scales, list(plain)+self.bare), h, .05, .004)
        if nose:                                               # its edge lies under the first row of dark plates
            first = [s for s in keep if s.u0 > nose]
            lead = min((s.u0-.55*(s.u0-s.u1) for s in first), default=nose)
            high = max((hull.point(lead, v)[2] for s in first for v in (s.v0, s.v1)), default=0)
            hull.colour_area("paint:"+burnt, lambda s, z: s-lead-(nose-lead)*min(1, max(0, (z-high)/(hull.s1-nose)/.12+1)))
        cut = h if d < 2 else self.panes                       # far off only the windows are open
        sl = hull.lines(step*(1, 2, 5)[d], [e for c in cut for e in c[:2]])
        ql = hull.qlines((count, count//2, count//4)[d], [e for c in cut for e in c[2:]])
        O = self.ship.outside
        O.join(hull.skin(sl, ql, "paint", self.uv, cut))
        dark = [s for s in keep if nose and s.u0 > nose]
        O.join(lay(hull.point, [s for s in keep if s not in dark], self.uv, height, end=hull.s0))
        O.join(lay(hull.point, dark, lambda s, q: self.uv(max(hull.s0, s-(hull.s1-nose)*2), q), height, "paint:"+burnt))
        n = max(8, int((hull.s1-hull.s0)/(step*2.6)))
        ds, rng = (hull.s1-hull.s0-.2)/n, np.random.default_rng(n)
        for port in (False, True):
            row = []
            for i in range(n):
                a = hull.s1-.1-ds*i
                lo, hi = belly-.030, belly+.012+rng.uniform(-.004, .012)
                row.append(Scale(a, max(hull.s0, a-ds*1.9), *((lo, hi) if not port else (1-hi, 1-lo)), 0, True))
            O.join(lay(hull.point, clear(row, h+self.bare, .02, .002), lambda s, q: self.uv(s, q+(.16 if q < .5 else -.16)), height*.8, "paint:#5F5B55", end=hull.s0))

    def tail(self, depth, mat="darkmetal"):
        """Closes the open end at the tail with a shallow bowl."""
        h, n = self.hull, (72, 24, 12)[detail()]
        s = h.s0
        edge = [h.point(s, q) for q in np.linspace(0, 1, n, endpoint=False)]
        c = np.mean(edge, 0)
        prev = edge
        for k, d in ((.985, -depth*.05), (.955, -depth*.05), (.93, 0), (.86, depth), (.45, depth*1.1)) if fine() else ((.93, 0), (.86, depth), (.45, depth*1.1)):
            nxt = [(c[0]+(p[0]-c[0])*k, p[1]+d, c[2]+(p[2]-c[2])*k) for p in edge]
            self.ship.outside.join(strip(prev, nxt, "bone" if d <= 0 else mat, (c[0], c[1]-50, c[2])))
            prev = nxt
        self.ship.outside.join(fill(prev, mat, (c[0], c[1]-50, c[2]), False))


def spine(ship, hull, s0, s1, r, step, bare=()):
    """The seam along the back where the two halves grew together: a low ridge of knuckles. bare: stretches (s, s) left smooth."""
    if detail() == 2:
        return
    n = int((s1-s0)/step)
    for k in range(n):
        s, e = s0+step*k, .5+.5*math.sin(math.pi*(k+.5)/n)
        if any(s < b and s+step > a for a, b in bare):
            continue
        pts = [hull.point(s+step*v, .5, r*e*.15) for v in (.06, .3, .7, .94)]
        ship.outside.join(limb(pts, [r*.45*e, r*e, r*.9*e, r*.4*e], "bone", 8, bend=0 if spare() else 12))


def pad(ship, hull, y, r, height, side=1):
    """A flat ceramic bed for a turret of radius r on the middle of the roof, or of the belly with side -1. It is as high in every
    level of detail. height: how far the plates round it stand up."""
    v, s0, s1 = 0 if side < 0 else .5, y+hull.o-3.2*r, y+hull.o+2*r
    top = max(hull.point(s, v)[2]*side for s in np.linspace(s0, s1, 9))+height+.05*r
    n = (48, 32, 24)[detail()]
    loop = [(math.copysign(abs(math.cos(t))**.4, math.cos(t)), math.copysign(abs(math.sin(t))**.4, math.sin(t))) for t in np.linspace(0, 2*math.pi, n, endpoint=False)]
    row = lambda k, z: [(a*(1.6*r+k), y-.6*r+b*(3.1*r+k), z*side) for a, b in loop]
    ship.outside.join(loft([row(.40*r, top-.75*r), row(.22*r, top-.18*r), row(.10*r, top-.04*r), row(0, top)], "bone", (0, y, (top-3*r)*side), cap1=True))


def rocket(ship, name, pos, r, length, share, kind="main", bay=None):
    """A bell in a grown ceramic collar. Main engines point aft, lift engines down."""
    n = 64 if fine() else 20
    if kind == "main":
        m = P.bell(r, length, n=44, hoops=4) if spare() and fine() else parts.bell(r, length, n=n)
        n = 44 if spare() and fine() else n
        c = [(r*1.10, length*.33), (r*1.14, length*.315), (r*1.20, length*.33), (r*1.30, length*.42), (r*1.39, length*.60), (r*1.42, length*.80), (r*1.38, length*1.15), (r*1.3, length*1.5)]
        m.join(P.lathe(c, "bone", n))
        if fine() and not spare():                             # rings the cooling pipes run between
            for t in (.10, .95):
                a = r*(.32+.68*(1-t)**.62)
                m.join(P.lathe([(a-.01, length*t-.030), (a+.050, length*t-.028), (a+.074, length*t-.012), (a+.074, length*t+.012), (a+.050, length*t+.028), (a-.01, length*t+.030)], "darkmetal", n))
        m.join(P.lathe([(r*.86, length*.5), (r*1.04, length*.37), (r*1.10, length*.33)], "bone", n).flipped())
        if fine():                                             # feed pipes from the collar into the bell
            for a in range(4 if spare() else 8):
                m.join(vein([(r*1.06, 0, length*.40), (r*.98, 0, length*.42), (r*.86, 0, length*.50), (r*.70, 0, length*.56)], r*.03, COPPER).turned("z", 45*a+10))
        m = m.turned("x", -90)
    else:
        m = P.bell(r, length, n=32 if fine() else 20, hoops=2 if spare() else 5)      # behind covers until the ship hovers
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
    """A row of small round rocket nozzles standing in a pebble-shaped pad. The pad lies along the skin as it runs there (which
    surf's own way out does not know, where the hull narrows), clear of the plates, on a collar that goes down to the hull."""
    c = np.asarray(surf(u, v, .0))
    z = np.cross(np.subtract(surf(u+.05, v, 0), surf(u-.05, v, 0)), np.subtract(surf(u, v+.004, 0), surf(u, v-.004, 0)))
    z /= np.linalg.norm(z)*np.sign(z @ (np.asarray(surf(u, v, .5))-c))
    m = frame(c, z, np.asarray(surf(u+du, v, 0))-c) @ rot("z", -90)
    w, h = r*(3.0*(count-1)+4.6), r*4.4
    g, lift = Mesh(), 0.0
    if detail() < 2:
        at = [T((k-(count-1)/2)*r*3.0, 0, 0) for k in range(count)]
        rim = egg(w, h, 2.9, 40)
        top, _ = _under(ship.outside, m, [(x*k, y*k) for x, y in rim for k in (.97, .8, .55, .3, 0)], r*8)
        lift = max(0.0, float(np.nanmax(top))-r*.25)           # nothing stands up into the cups
        _, low = _under(ship.outside, m, [(x*1.04, y*1.04) for x, y in rim], r*8)
        foot = [(x*1.04, y*1.04, min(-1.2*r, (v if v == v else 0)-lift-.3*r)) for (x, y), v in zip(rim, low)]
        g.join(loft([foot]+[[(x*k, y*k, o*r) for x, y in rim] for k, o in ((1.0, -.02), (.97, .16), (.90, .30), (.80, .36), (.3, .37))], "bone", None, True, True, False, True))
        for q in at:
            out = [(1.42, .33, STEEL), (1.40, .42, STEEL), (1.12, .45, "darkmetal"), (.92, .75, "darkmetal"), (.96, 1.15, "darkmetal"), (1.08, 1.55, parts.SCORCH), (1.05, 1.62, parts.SCORCH), (1.0, 1.60, parts.SCORCH)]
            inn = [(1.0, 1.60), (.80, 1.10), (.52, .70), (.32, .46), (0, .44)]
            if spare():
                out, inn = [out[k] for k in (0, 2, 3, 5, 7)], [inn[k] for k in (0, 2, 4)]
            g.join(P.lathe([(r*a, r*b) for a, b, _ in out], [c for *_, c in out], 16 if spare() else 20), q)
            g.join(P.lathe([(r*a, r*b) for a, b in inn], "throat", 16 if spare() else 20), q)
            if fine() and not spare():
                g.join(parts.bolts(parts.round_about(r*1.28, 6, r*.43, 15), r*.085, r*.07, washer=False), q)
    ship.outside.join(g.moved(m @ T(0, 0, lift)))
    ship.engine(name, tuple(c+z*(r*1.4+lift)), fires, r, "small")


def _under(mesh, m, pts, reach):
    """How high, in the frame m, the highest and the lowest skin of mesh lie under each point (x, y). nan where there is none."""
    v = np.c_[np.asarray(mesh.v, float), np.ones(len(mesh.v))] @ np.linalg.inv(m).T
    t = v[[(i[0], i[k], i[k+1]) for i, *_ in mesh.f for k in range(1, len(i)-1)], :3]
    p = np.asarray(pts, float)
    lo, hi = t.min(1), t.max(1)
    t = t[(lo[:, :2] <= p.max(0)).all(1) & (hi[:, :2] >= p.min(0)).all(1) & (hi[:, 2] > -reach) & (lo[:, 2] < reach)]
    a, e, f = t[:, 0], t[:, 1]-t[:, 0], t[:, 2]-t[:, 0]
    den = e[:, 0]*f[:, 1]-e[:, 1]*f[:, 0]
    ok = np.abs(den) > 1e-12
    a, e, f, den = a[ok], e[ok], f[ok], den[ok]
    top, low = np.full(len(p), np.nan), np.full(len(p), np.nan)
    for k, q in enumerate(p):
        d = q-a[:, :2]
        i, j = (d[:, 0]*f[:, 1]-d[:, 1]*f[:, 0])/den, (e[:, 0]*d[:, 1]-e[:, 1]*d[:, 0])/den
        z = a[:, 2]+i*e[:, 2]+j*f[:, 2]
        z = z[(i >= -1e-9) & (j >= -1e-9) & (i+j <= 1+1e-9) & (np.abs(z) < reach)]
        if len(z):
            top[k], low[k] = z.max(), z.min()
    return top, low


def lens(ship, surf, u, v, r, lift=0.0):
    """The round sensor eye beside the cockpit: glass over a dark iris in a grown ring. lift: how high the plates round it stand."""
    c = np.asarray(surf(u, v, lift))
    d = np.asarray(surf(u, v, .5+lift))-c
    g = P.lathe([(r*1.70, -r*.45-lift*1.3), (r*1.55, -r*.05), (r*1.42, r*.14), (r*1.28, r*.24), (r*1.14, r*.26), (r*1.04, r*.20), (r*1.0, r*.06)], "bone", 28)
    g.join(P.lathe([(r*1.01, r*.05), (r*.94, r*.10), (r*.90, r*.06)], COPPER, 28))
    g.join(P.lathe([(r*.92, r*.04), (r*.84, r*.19), (r*.66, r*.31), (r*.40, r*.39), (r*.18, r*.42), (0, r*.43)], pal("#12191B", .05), 28))
    if fine():
        g.join(P.lathe([(r*.43, r*.383), (r*.40, r*.402), (r*.35, r*.408)], pal("#2E4A50", .15), 28))
    ship.outside.join(g.moved(frame(c, d)))


def belly_eye(ship, surf, u, r):
    """A lens on the keel for landing by hand. Reefwright's brow windows look out and up, not down."""
    lens(ship, surf, u, 0, r)
    ship.mark("cam_belly", tuple(surf(u, 0, r*.42+.04)))


def leg(ship, name, x, y, z, ground, turn, r, w, strut, wheels=2, start=.25, bay=None):
    """A leg drawn hanging down from z that folds flat into its well. bay: half width of the well, for the mounts its pivot turns in."""
    p = ship.part("gear_"+name, (x, y, z))
    track = w*(1.9 if wheels > 1 else 1.7)
    g = parts.leg(z-ground, r, w, strut, track, wheels=wheels)
    if fine():                                                 # grown shoulders round the pivot
        g.join(limb([(0, 0, -strut*2.6), (0, 0, -strut*.4), (0, 0, strut*.9)], [strut*1.34, strut*1.75, strut*1.5], "bone"))
    p.join(g if detail() < 2 else g.recolour("darkmetal"))
    b = bay or strut*5.5
    if fine():
        for s in (-1, 1):
            ship.outside.join(limb([(x+s*strut*3.2, y, z), (x+s*max(strut*3.6, b*.85), y, z+strut*.2), (x+s*b*1.22, y, z+strut*.9)], [strut*1.25, strut*1.1, strut*1.9], "bone"))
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


def arch(w, h, n, sharp=3.2, square=False, even=False):
    """Doorway outline from the right foot over the top to the left foot: (x, z). even: the points are spaced so that a curved wall
    is followed as closely up the sides as over the top."""
    out, ts = [], angles(math.pi, n)
    if even:
        up = round((n-1)*h/(2*h+w))
        a = [math.atan2(k/up, 1) for k in range(up)]
        ts = a+[math.atan2(1, 1-2*k/(n-1-2*up)) for k in range(n-2*up)]+[math.pi-t for t in a[::-1]]
    for t in ts:
        c, s = math.cos(t), max(0, math.sin(t))
        k = max(abs(c), s)
        if square:
            out.append((c/k*w/2, s/k*h))
        else:
            u, v = math.copysign(abs(c)**(2/sharp), c), s**(2/sharp)
            out.append((u*w/2*(1-.12*(1-v)**2), v*h))
    return out


def _even(pts, n):
    """n points spaced evenly along a line, and its corners."""
    p = np.asarray(pts, float)
    p = p[np.r_[True, np.linalg.norm(np.diff(p, axis=0), axis=1) > 1e-6]]
    way = np.diff(p, axis=0)
    long = np.linalg.norm(way, axis=1)
    way /= long[:, None]
    d = np.r_[0, np.cumsum(long)]
    turns = d[1:-1][(way[:-1]*way[1:]).sum(1) < .9]
    ts = [t for t in np.linspace(0, d[-1], n) if not len(turns) or min(abs(turns-t)) > d[-1]/n*.2]
    return [tuple(np.interp(t, d, p[:, k]) for k in range(3)) for t in sorted([*ts, *turns])]


def _between(pts, lo, hi):
    """The part of a line from height lo to hi, cut exactly there."""
    out = []
    for a, b in zip(pts, pts[1:]):
        out += [a] if lo <= a[2] <= hi else []
        cut = [(v-a[2])/(b[2]-a[2]) for v in (lo, hi) if min(a[2], b[2]) < v < max(a[2], b[2])]
        out += [tuple(np.add(a, np.subtract(b, a)*t)) for t in sorted(cut)]
    return out+([pts[-1]] if lo <= pts[-1][2] <= hi else [])


def _inward(rim, inner, c):
    """For each point of the rim the place where its line to c crosses inner, so the band between them never folds."""
    r = np.asarray(inner, float)
    a, b = r[:-1][:, [0, 2]]-c, r[1:][:, [0, 2]]-c
    e, out = b-a, []
    for p in rim:
        d = np.array([p[0]-c[0], max(p[2]-c[1], 0)])
        den = d[0]*e[:, 1]-d[1]*e[:, 0]
        ok = np.abs(den) > 1e-12
        q = np.where(ok, den, 1)
        t, u = (a[:, 0]*e[:, 1]-a[:, 1]*e[:, 0])/q, (a[:, 0]*d[1]-a[:, 1]*d[0])/q
        hit = t[ok & (t > 0) & (u >= -1e-6) & (u <= 1+1e-6)]
        k = float(hit.max()) if len(hit) else None
        out.append((c[0]+d[0]*k, r[0][1], c[1]+d[1]*k) if k else tuple(min(inner, key=lambda w: math.hypot(w[0]-p[0], w[2]-p[2]))))
    return out


class Inside:
    """Chambers and the doorways between them. add() rooms, link() them, then finish()."""

    def __init__(self, ship, origin_s, hull=None):
        self.ship, self.o, self.hull, self.c = ship, origin_s, hull, {}
        ship.caves, ship.caves_o = self.c, origin_s

    def add(self, name, label, s0, s1, hw, z0, h, deck=0, cx=0.0, ribs=2.4, cave=None, wall="grown", floor="resin",
            floor_hole=None, lit=1.0, rib=(.34, .16), sharp=2.6, skip=(), decks=None, tint=COOL, glow=1.0):
        """floor_hole: (s0, s1, x0, x1). ribs: spacing in metres, 0 for none. skip: cells cut from the lining. glow: how broad its light lines are."""
        cv = cave or Cave(self.o, s0, s1, hw, z0, h, cx, sharp=sharp)
        self.c[name] = dict(name=name, label=label, s0=s0, s1=s1, z0=z0, deck=deck, cave=cv, ribs=ribs, wall=wall, floor=floor,
                            hole=floor_hole, holes=list(skip), cuts=[], lit=lit, rib=rib, ends={}, decks=decks, tint=tint, glow=glow)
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
        o = arch(w+.008, h+.004, some(49))           # its edge runs in the frame, so no slit shows
        for s, word in ((1, "a"), (-1, "b")):
            p = sh.part(name+"_"+word, centre, where="inside")
            half = [q for q in o if q[0]*s >= -1e-6]
            half = [(-.002*s, half[-1][1] if s > 0 else half[0][1])]+(half[::-1] if s > 0 else half)
            half += [(a, 0) for a in np.linspace(half[-1][0], -.002*s, 6 if not spare() else 3)[1:]]+[(-.002*s, c) for c in np.linspace(0, half[0][1], 14 if not spare() else 5)[1:-1]]
            mid = np.mean([(min(c[0] for c in half), 0), (max(c[0] for c in half), h)], 0)
            inset = lambda i: [(a+(mid[0]-a)*min(1, i/(w*.25)), c+(mid[1]-c)*min(1, i/(h*.5))) for a, c in half]
            g = Mesh()
            keep = (0, 2, 4, 6, 7) if spare() else range(8)
            for d in (-1, 1):                                  # a soft panel on each face, round into the edge, with a grip
                put = lambda pts, o: [(a, d*o, c) if along == "x" else (d*o, a, c) for a, c in pts]
                back = (0, 0, h/2)
                g.join(loft([put(inset(i), o) for i, o in ((0, 0), (0, .020), (.004, .027), (.012, .030))], "bone", back))
                g.join(loft([put(inset(i), o) for i, o in np.array(((.012, .030), (.045, .030), (.052, .034), (.066, .044), (.09, .050), (w*.12, .054), (w*.18, .056), (w*.25, .057)))[list(keep)]], "grown", back))
                if fine():
                    at = frame(put([(s*.075, 1.02)], .049)[0], put([(0, 0)], 1)[0])
                    grab = pull(.26, IVORY, .009, .010).turned("z", 90)
                    if spare():                                # one surface less on every leaf
                        grab.f = [(i, "bone", *q) for i, _, *q in grab.f]
                    g.join(held(grab) if spare() else grab, at)
                    if not spare():
                        g.join(led("lightcool", .006), at @ T(0, .20, 0))
            p.join(g)
            sh.moves(p, name, slide=s*(w/2+.05), axis=along)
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
                self.ship.inside.join(plate(w*1.5, deep*2, rise+.018, "bone", 6, .03, n=48).at(x, y, low-.02))
                self.ship.solid((x, y+d*deep/2, low+rise/2), (w*1.3, deep, rise), kind="floor")
        self._leaves(name, (x, y, z), w, h, (A["name"], B["name"]), "x", leaf, airtight)

    def _end_wall(self, R, s, d):
        """One end of a room: a plain wall, or one band of wall per doorway."""
        cv, z0, y = R["cave"], R["z0"], s-self.o
        W, top = cv.hw+.1, z0+cv.h
        doors = sorted(R["ends"].get(s, ()), key=lambda q: q[3])
        skin = R["wall"]
        gap = .07 if doors or not isinstance(cv, Inset) else 0  # the leaves slide between the walls of two rooms
        y += d*gap
        edge = self._outline(R, s+d*gap, some(61))
        if fine():                                             # a round bead where wall meets lining
            r, zm = .035 if cv.hw < 3 else .06 if cv.hw < 6 else .10, z0+cv.h*.45
            rows = []
            for t in np.radians((-20, 15, 50, 85, 120)):
                u, v = r*math.sin(t), r*math.cos(t)            # u into the room, v towards its middle
                rows.append([(a-v*(a-cv.cx)/(g := math.hypot(a-cv.cx, c-zm)), b+d*(.004+u), c-v*(c-zm)/g) for a, b, c in edge])
            self.ship.inside.join(loft(rows, "grown", (cv.cx, y-d*5, zm), True, False))
        if not doors:
            self.ship.inside.join(fill(edge, skin, (cv.cx, y+d*3, z0+1), False))
            self.ship.solid((cv.cx, y-d*.06, z0+cv.h/2), (2*W, .12, cv.h))
            return
        o = self._outline(R, s+d*.07, 241)
        for k, (x, w, h, zd) in enumerate(doors):
            lo = z0-1 if k == 0 else zd
            hi = doors[k+1][3] if k+1 < len(doors) else top+1
            band = _between(o, lo, hi)
            if zd > z0+.5 and k == 0:                           # nothing opens at the bottom: close it
                low = _between(o, z0-9, zd)
                band = _between(o, zd, hi)
                self.ship.inside.join(fill(low, R["wall"], (cv.cx, y+d*3, z0+1), False))
                self.ship.solid((cv.cx, y-d*.04, (z0+zd)/2), (2*W, .12, zd-z0))
            elif zd > z0+.05 and k == 0:                        # a raised sill: wall below the doorway too
                self.ship.inside.join(fill([(a, y+d*.012, c) for a, _, c in o if c <= zd+.02], R["wall"], (cv.cx, y+d*3, z0+.1), False))
            self._plate(R, _even(band, some(61)), y, d, (x, w, h), zd)
            hi = min(hi, top)
            for sd in (1, -1):
                e = cv.cx+sd*W
                a = x+sd*w/2
                self.ship.solid(((a+e)/2, y-d*.04, (zd+hi)/2), (abs(e-a), .12, hi-zd))
            self.ship.solid((x, y-d*.04, (zd+h+hi)/2), (w, .12, max(.05, hi-zd-h)))

    def _outline(self, R, s, n):
        cv = R["cave"]
        q0, q1 = cv.q_at(s, R["z0"]-.02), cv.q_at(s, R["z0"]-.02, True)
        out = [cv.point(s, q) for q in np.linspace(q0, q1, n)]
        if out[0][2] > R["z0"]-.01:                            # inside a hull it ends a little higher: down to the floor
            out = [(*out[0][:2], R["z0"]-.02)]+out[1:-1]+[(*out[-1][:2], R["z0"]-.02)]
        return out

    def _plate(self, R, rim, y, d, door, zd):
        """End wall with a grown lip round the doorway; d points into the room."""
        n = len(rim)
        x, w, h = door
        loop = lambda k, dy: [(x+a*k, y+dy, zd+c*(1+(k-1)*.5)) for a, c in arch(w, h, n)]
        look = (x, y+d*5, zd+1)
        ins = self.ship.inside
        lip = [(1.42, .0), (1.36, .012), (1.29, .035), (1.23, .062), (1.17, .080), (1.10, .084), (1.05, .074), (1.015, .050), (1.0, .015)]
        ins.join(strip(rim, _inward(rim, loop(1.38, 0), (x, zd)), R["wall"], look, closed=False))
        ring = loft([loop(k, d*o) for k, o in lip], "bone", (x, y-d*3, zd+1), True, False)
        ins.join(held(ring) if spare() else ring)
        ins.join(strip(loop(1.0, d*.015), loop(1.0, -d*.07), "bone", (x, y, zd+1), closed=False))
        ins.join(facing(Mesh().add([(x-w*.62, y-d*.07, zd+.004), (x+w*.62, y-d*.07, zd+.004), (x+w*.62, y+d*.085, zd+.004), (x-w*.62, y+d*.085, zd+.004)],
                                   [(0, 1, 2, 3)], "bone"), (x, y, zd+5), False))

    def mouth(self, R, at, g, h, q0, q1, n, even=True):
        """Lining from the square cut in a wall to a doorway with a round head; returns the edge of the round hole."""
        cv, mid = R["cave"], (R["s0"]+R["s1"])/2
        per = (cv.hull if isinstance(cv, Inset) else cv).perimeter(mid)
        flat = [[(at+a*(1-t)+c*t, q0+(q1-q0)*(b*(1-t)+d*t)/h) for (a, b), (c, d) in zip(arch(2*g, h, n, square=True, even=even), arch(2*g, h, n, 3.0, even=even))] for t in (0, .35, .7, 1)]
        under = [(.05, .012), (0, 0)] if not spare() else [(.18, .020), (.03, .003)]
        flat = [[(at+(s-at)*(1+k), q+(q-(q0+q1)/2)*k) for s, q in flat[0]] for k, _ in under]+flat[1:]     # tucked behind the wall round it
        rows = [[cv.point(*p, under[k][1] if k < 2 else 0) for p in r] for k, r in enumerate(flat)]
        uvs = [[(s/1.6, q*per/1.6) for s, q in r] for r in flat]
        for p, q, u, v in zip(rows, rows[1:], uvs, uvs[1:]):
            g = strip(p, q, R["wall"], (cv.cx, at-self.o, R["z0"]+1), closed=False, uv=u+v)
            self.ship.inside.join(held(g) if spare() else g)
        return rows[-1]

    def _side(self, name, A, B, w, h, at, leaf, airtight):
        """Doorway through the flanks of two rooms lying side by side."""
        y, z = at-self.o, A["z0"]
        assert abs(A["z0"]-B["z0"]) < .4, f"{name}: floors differ"
        ea, eb = A["cave"].cx+A["cave"].hw, B["cave"].cx-B["cave"].hw
        xm = (ea+eb)/2
        n, ins = some(49), self.ship.inside
        g = w/2+.16
        for R, port, d in ((A, False, -1), (B, True, 1)):
            cv = R["cave"]
            q0, q1 = cv.q_at(at, z-.2, port), cv.q_at(at, min(z+h+.12, z+cv.h*.93), port)
            R["holes"].append((at-g, at+g, min(q0, q1), max(q0, q1)))
            R["cuts"].append((at-w/2-.05, at+w/2+.05, port))
            hole = self.mouth(R, at, g, h, q0, q1, n)
            loop = lambda k, dx: [(xm+dx, y+a*k, z+c*(1+(k-1)*.5)) for a, c in arch(w, h, n, even=True)]
            c = (xm+d*.4, y, z+1)
            first = [np.asarray(p) for p in loop(1.16, d*.115)]
            ease = [[p*(1-t)+q*t+np.array([d*.030*math.sin(math.pi*t), 0, 0]) for p, q in zip(map(np.asarray, hole), first)] for t in (0, .12, .3, .55, .8, 1)]
            ring = loft(ease+[loop(k, d*o) for k, o in ((1.11, .118), (1.06, .108), (1.02, .085), (1.0, .05), (1.0, 0))], "bone", (xm-d*3, y, z+1), True, False)
            ins.join(held(ring) if spare() else ring)
            edge = cv.cx-d*cv.half_width(at, z)                # floor from room to doorway
            x0, x1 = sorted((edge+d*.03, xm))
            v = [(x0, y-g-.1, z-.006), (x1, y-g-.1, z-.006), (x1, y+g+.1, z-.006), (x0, y+g+.1, z-.006)]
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
        ss = cv.lines(1.2 if spare() else .6, [s0+.06, s1-.06]+[e for h in R["holes"] for e in h[:2]], s0, s1)
        qs = Hull.lines(Hull.__new__(Hull), (q1-q0)/some(49 if cv.hw < 4 else 73), [q for h in R["holes"] for q in h[2:] if q0 < q < q1], q0, q1)
        per = cv.hull.perimeter(mid) if isinstance(cv, Inset) else cv.perimeter(mid)
        m = Hull.skin(cv, ss, qs, R["wall"], lambda s, q: (s/1.6, q*per/1.6), R["holes"])
        ins.join(held(m.flipped()) if spare() and R["holes"] else m.flipped())   # doorways are let into it, so its edges stay
        self._floor(R)
        for s, d in ((s0, 1), (s1, -1)):
            self._end_wall(R, s, d)
        w = min(cv.half_width(s, z0+.4, .15) for s in (s0+.02, mid, s1-.02))
        w = max(w, cv.hw-.5) if not isinstance(cv, Inset) else w                             # the soft light reaches .6 m past it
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
            W = R["rib"][0]
            for k in range(n):                                 # an arch next to a doorway steps aside, so that it stays whole
                s = s0+(s1-s0)*(k+.5)/n
                for h in R["holes"]:
                    if h[0]-W*.8 < s < h[1]+W*1.1:
                        s = h[0]-W*.8 if s < (h[0]+h[1])/2 else h[1]+W*1.1
                if s0+W*.9 < s < s1-W*1.2 and not any(h[0]-W*.75 < s < h[1]+W for h in R["holes"]):
                    self._rib(R, s, q0, q1)
        if isinstance(cv, Inset):                              # a cockpit has no arches, only two long light lines
            for a in (.31, .69):
                L = s1-s0
                line = lambda o, da, n: [cv.point(s, a+da+.010*math.sin(6*(s-s0)/L), o) for s in np.linspace(s0+.14, s0+L*.74, n)]
                side = 1 if a < .5 else -1
                ins.join(limb(line(-.034, 0, 16), .013, "lightcool"))
                ins.join(limb(line(-.010, -side*.008, 16), [.012]+[.034]*14+[.012], "bone"))
        n = max(1, round((s1-s0)/(4.5 if cv.hw < 3 else 6)))
        for k in range(n):
            s = s0+(s1-s0)*(k+.5)/n
            for j, zf in enumerate(R["decks"] or [z0]):         # brighter in wide rooms, one per gallery in tall ones
                x = cv.cx if not R["decks"] else cv.cx+cv.hw*.72*(1 if (k+j) % 2 else -1)
                sh.lamp(f"light_{R['name']}_{k+1}"+(f"_{j+1}" if j else ""), (x, y(s), min(cv.point(s, .5)[2]-.35-1.6*R["rib"][1]*bool(R["ribs"]), zf+3.0)), R["tint"],
                        round(R["lit"]*max(1, cv.hw/1.7)**1.25, 2), max(6, cv.hw*2.5))

    def _floor(self, R):
        cv, h, z0 = R["cave"], R["hole"], R["z0"]
        m = Mesh()
        ss = cv.lines(.6, h[:2] if h else (), R["s0"], R["s1"])
        for a, b in zip(ss, ss[1:]):
            past = .03+.3*getattr(cv, "gap", 0)               # under the foot of the wall
            wa, wb = cv.half_width(a, z0)+past, cv.half_width(b, z0)+past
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
        qs = np.linspace(q0, q1, some(57) if fine() else 21)
        near = [h for h in R["holes"] if h[0]-W < s < h[1]+W]
        runs, run = [], []
        for q in qs:
            if any(h[2]-.012 < q < h[3]+.012 for h in near):
                runs, run = runs+[run], []
            else:
                run.append(q)
        flat = cv.point(s, q0, -D)[2] > R["z0"]-.02            # where the wall runs out into the floor, the foot sinks in like a root
        for r in runs+[run]:
            if len(r) < 4:
                continue
            m = []
            prof = [(-.62, -.10), (-.56, .30), (-.47, .62), (-.33, .87), (-.15, .985), (0, 1), (.15, .985), (.33, .87), (.47, .62), (.56, .30), (.62, -.10)]
            prof = [prof[k] for k in (0, 2, 5, 8, 10)] if spare() else prof
            for k, q in enumerate(r):
                t = abs(2*(q-q0)/(q1-q0)-1)                    # 1 at the foot, 0 overhead
                cut = min(1, .15+.35*min(k if r[0] > q0+1e-6 else 9, len(r)-1-k if r[-1] < q1-1e-6 else 9))
                w, d = W*(.75+.9*t**5)*(.4+.6*cut), D*(.75+.5*t**6)*cut
                if flat:
                    e = min(1, (1-t)/.16)
                    w, d = W*(.75+.35*t**5)*(.4+.6*cut)*(.55+.45*e), D*.75*cut*math.sin(e*math.pi/2)-.05*(1-e)
                m.append([cv.point(s+w*u, q, .02-d*e) for u, e in prof])
            c = (cv.cx, s-self.o, R["z0"]+1.1)
            g = loft(m, "bone", c, False, False)
            self.ship.inside.join(held(g) if spare() else g)
        for a, b in ((.10, .40), (.90, .60)):                  # light lines
            g = [q0+(q1-q0)*v for v in np.linspace(a, b, 12)]
            if not any(h[2] < q < h[3] for h in near for q in g):
                at = lambda k, u, o: cv.point(s+W*(.66+.22*math.sin(math.pi*k/11))+u*(.2+.8*math.sin(math.pi*min(1, .08+.84*k/11))), g[k], -o)
                if spare():                                    # half a round bar, open towards the wall
                    self.ship.inside.join(held(loft([[at(k, u, o) for k in range(12)] for u, o in ((-.021*R["glow"], .045), (0, .081), (.021*R["glow"], .045))], "lightcool", (cv.cx, s-self.o, R["z0"]+1.2), False, False)))
                else:
                    self.ship.inside.join(limb([at(k, 0, .06) for k in range(12)], [.007]+[.013]*10+[.007], "lightcool"))
        for v in (.44, .56):                                   # lamp blisters either side of the crown
            q = q0+(q1-q0)*v
            if not any(h[2] < q < h[3] for h in near):
                k = (q1-q0)*.022
                o = Opening(cv.point, (s+W*.7, s+W*.7+.42, q-k, q+k), 2.4, count=32 if not spare() else 20)
                self.ship.inside.join(strip(o.ring(1.12, .0), o.ring(1.02, -.028), "bone", (cv.cx, s-self.o, R["z0"]+1), closed=True))
                self.ship.inside.join(o.disc("lightcool", -.03, 1.0, rings=1, away=False))


# ---------------------------------------------------------------- things in the rooms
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
def picture(hull, body_scales, wing_scales, *, dark_from, belly=.15, seed=3, size=4096, per_m=110,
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
                    last = e+w > belly+wob(s)                   # the last plate up the flank
                    sc = Scale(s+ds*1.3, s-ds*.2, max(0, a), min(1, a+w), float(rng.normal(0, 1)), last)
                    paint_scales(body, [sc], "#5F5B55" if rng.random() > .12 else "#77726A", 1.0, 3, "#2A2825", glow())
    # dark burnt nose
    pts = [(dark_from-.03*L*(.5+.5*math.sin(q*31)+.35*math.sin(q*67)), q) for q in np.linspace(0, 1, 60)]
    body.poly(pts+[(hull.s1, 1), (hull.s1, 0)], rough=.48, heat=.6)       # its colour is cut into the mesh
    cracks(body, 70, (hull.s0, hull.s1), (.16, .84), (L*.008, .008), seed+1)
    body.streaks(hull.s0+L*.05, .2, hull.s1-L*.05, .8, 60, L*.03, "#5A5145", .14)
    # wings
    top.fill(BONE)
    paint_scales(top, wing_scales)
    for r in (top, under):
        r.poly([(0, 0)]+[(.045+.018*math.sin(t*40)+.012*math.sin(t*93), t) for t in np.linspace(0, 1, 90)]+[(0, 1)], rough=.45, heat=.7)
    under.fill("#5F5B55")
    under.rect(0, 0, 1.05, 1, heat=.2)
    nc, nt = wing_cells
    cells = [Scale(i/nc-.02, (i+1.25)/nc, max(0, (j-(i % 2)*.5)/nt), min(1, (j+1-(i % 2)*.5)/nt), float(rng.normal(0, 1)))
             for i in range(nc-1, -1, -1) for j in range(nt+1)]
    for c in cells:
        if c.v1 > c.v0:
            paint_scales(under, [c], "#5F5B55" if rng.random() > .1 else "#77726A", 1.0, 3, "#2A2825", glow())
    cracks(top, 60, (.05, .95), (0, 1), (.012, .006), seed+2)
    return at, body, top, under


def name_on(ship, hull, text, s, q, high, color=EDGE):
    """The ship's name on both sides, as real shapes. The plates round it must be left out: see name_cells."""
    if detail() < 2:
        m = parts.letters(text, high, pal(color, .5))
        if spare():
            skirt(bend(m, high*.35), .05)
        for port in (False, True):
            g = parts.on_skin(m, hull, s, 1-q if port else q, port, .03 if spare() else .005 if fine() else .02)
            ship.outside.join(held(g) if spare() else g)


def skirt(m, deep):
    """Flat letters with sides that go down into the skin."""
    count = {}
    for f in m.f:
        for a, b in zip(f[0], f[0][1:]+f[0][:1]):
            count[a, b] = f[1]
    n, m.v = len(m.v), list(m.v)+[(x, y, z-deep) for x, y, z in m.v]
    m.f = m.f+[((b, a, a+n, b+n), mat, False, None) for (a, b), mat in count.items() if (b, a) not in count]
    return m


def bend(m, most):
    """Split the triangles of m until no edge is longer than `most`, so that it can follow a curve."""
    todo, done = [f[0] for f in m.f], []
    mat, mids = m.f[0][1:], {}
    while todo:
        f = todo.pop()
        d, k = max((math.dist(m.v[f[i]], m.v[f[(i+1) % 3]]), i) for i in range(3))
        if d <= most:
            done.append(f)
            continue
        a, b, c = f[k], f[(k+1) % 3], f[(k+2) % 3]
        key = min(a, b), max(a, b)
        if key not in mids:
            mids[key] = len(m.v)
            m.v.append(tuple((p+q)/2 for p, q in zip(m.v[a], m.v[b])))
        todo += [(a, mids[key], c), (mids[key], b, c)]
    m.f = [(f, *mat) for f in done]
    return m


def name_cells(hull, text, s, q, high):
    """The two cells to keep free of raised plates."""
    w, h = high*len(text)*.40+high*.4, high*.95/hull.perimeter(s)
    return [(s-w, s+w, q-h, q+h), (s-w, s+w, 1-q-h, 1-q+h)]


def porthole(ship, body, inside, room, cell, at):
    """Round window from a room through to the hull. cell is the hole in the hull."""
    R, h = inside.c[room], body.hull
    cv = R["cave"]
    o = body.window(cell, 2.3, depth=.035)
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


def ramp_door(ship, body, inside, name, room, cell, at, w, h, floor, ground, tongue=0.0, airtight=True):
    """Side door in the starboard hull that drops to the ground, its inner face the way up.
    tongue: extra length that slides out from under the leaf once it is down."""
    hull, R = body.hull, inside.c[room]
    cv, o = R["cave"], inside.o
    op = body.cut(cell, 6, .95, 64)
    low = oval(14, len(op.loop))[0]                            # square feet, so that the lip stays out of the way
    op.loop = [q if p[1] < 0 else p for p, q in zip(op.loop, low)]
    ship.outside.join(op.collar("paint", body.uv, .03, .05))
    body.bare.append((cell[0]-.08, cell[1]+.08, cell[2]-.45/hull.perimeter(at), cell[2]))        # the open leaf lies against the skin there
    y = at-o
    a, b = hull.point(cell[0], cell[2]), hull.point(cell[1], cell[2])
    hinge = (min(a[0], b[0])-.01, y, floor-.02)
    # tunnel between room and hull
    g = w/2+.10
    q0, q1 = cv.q_at(at, floor-.2), cv.q_at(at, floor+min(h+.12, cv.h*.92))
    R["holes"].append((at-g, at+g, q0, q1))
    R["cuts"].append((at-w/2-.05, at+w/2+.05, False))
    if fine():
        n = 61
        inner = inside.mouth(R, at, g, h, q0, q1, n, False)
        zc = [hull.q_at(at, floor+c) for _, c in arch(w, h, n)]
        outer = [hull.point(at+u, q, -.055) for (u, _), q in zip(arch(w, h, n), zc)]
        c = (hinge[0]-.2, y, floor+1)
        ship.inside.join(strip(inner, outer, "bone", c, closed=False))
        rim = [hull.point(at+u, cell[2]-.01+(cell[3]-cell[2]+.02)*v, -.056) for u, v in arch(cell[1]-cell[0]+.1, 1, n, square=True)]
        ship.inside.join(strip(outer, rim, "bone", (hinge[0]+3, y, floor+1), closed=False))
        x0 = cv.cx+cv.half_width(at, floor)-.05
        ship.inside.join(Mesh().add([(x0, y-w/2, floor+.004), (hinge[0]+.05, y-w/2, floor+.004), (hinge[0]+.05, y+w/2, floor+.004), (x0, y+w/2, floor+.004)], [(0, 1, 2, 3)], R["floor"]))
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
        g_ = plate(width, length, .06, mat, 7, .018, n=56).at(z=-.03)
        if detail() < 2:
            for k in range(int(length/.3)):
                v = -length/2+.18+k*.3
                g_.join(limb([(-width*.40, v, .026), (width*.40, v, .026)], .014, INK))
        return g_.moved(m)
    leaf.join(deck(reach*.93, reach*.485, .03, w*.84, "resin"))
    if detail() < 2:                                           # its sides go down to the curved leaf
        rim = [(a, b+reach*.485) for a, b in egg(w*.82, reach*.92, 7, 56)]
        up = [np.array([0, a, 0])+d*b+nrm*.02 for a, b in rim]
        low_ = [np.array(hull.point(at+p[1], hull.q_at(at+p[1], p[2]+hinge[2]), -.06))-hinge for p in up]
        leaf.join(strip(up, low_, "bone", d*reach/2, True))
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
    zb = hull.point((s0+s1)/2, 0)[2]
    dip = z0-(zb+.18)
    pre = math.degrees(math.atan2(dip, s1-s0))
    full = math.degrees(math.asin((z0-ground)/math.hypot(s1-s0, dip)))
    k = (z0-zb+.10)*math.tan(math.radians(full-pre))+.24       # the end below the hinge slopes, or it would swing into the hull ahead
    op = body.cut((s0-.15, s1-k, -dq, dq), 9, .985, 40)
    ship.outside.join(op.collar("paint", body.uv, .04, .1, "darkmetal"))
    if fine():                                                 # sides of the hole
        up = [(w/2, y0, z0), (w/2, y1, z0), (-w/2, y1, z0), (-w/2, y0, z0)]
        dn = [(a*1.02, b if b == y0 else b-k, zb+.05) for a, b, _ in up]
        ship.inside.join(strip(up, dn, "darkmetal", (0, (y0+y1)/2, z0-.4), smooth=False))
        ship.inside.join(limb([*[(a*1.03, b+(.06 if b > y0 else -.06), z0) for a, b, _ in up], (w/2*1.03, y0-.06, z0)], .06, "bone", bend=0))
    pv = (0, y1, z0)
    L = s1-s0
    leaf = ship.part(name, pv)
    g = op.leaf("paint", body.uv, .08).at(*[-q for q in pv])
    if detail() < 2:
        k, aft = w/2-.06, k+.06
        top, low = [(k, 0, 0), (k, -L, -dip), (-k, -L, -dip), (-k, 0, 0)], [(k, -aft, zb+.05-z0), (k, -L, zb+.05-z0), (-k, -L, zb+.05-z0), (-k, -aft, zb+.05-z0)]
        g.join(strip(top, low, "bone", (0, -L/2, -dip*.7), True, smooth=False))
        g.join(facing(Mesh().add(top, [(0, 1, 2, 3)], "resin"), (0, -L/2, -9)))
        for j in range(int(L/.45)):
            t = (j+.5)/int(L/.45)
            g.join(limb([(-k*.94, -L*t, -dip*t+.004), (k*.94, -L*t, -dip*t+.004)], .024, INK))
    leaf.join(g)
    ship.moves(leaf, name, turn=full-pre, axis="x")
    ship.door(name, (0, y1, z0), (w, 3.0), (room, "outside"), True, seconds=6)
    for ang, when in ((pre, "shut"), (full, "open")):
        r, n = math.radians(ang), math.hypot(L, dip)
        ship.solid((0, y1-math.cos(r)*n/2, z0-math.sin(r)*n/2-.05), (w, n, .1), rot("x", ang), "ramp", name, when)
    ship.entry(name.replace("bay_", ""), (0, y1-math.cos(math.radians(full))*math.hypot(L, dip)-1.0, ground), name)


def door_button(ship, door, at, faces, root=None):
    """The control that works an outside door from the ground: a lit pod on the skin, or hanging from `root` on a stalk
    that folds away with the wheels."""
    f = np.asarray(faces, float)/np.linalg.norm(faces)
    p = np.asarray(at, float)
    if detail() < 2:
        M = frame(p, f)
        g = plate(.24, .32, .075, "bone", 2.8, .030, sink=.10 if root is None else .02, n=40).join(plate(.17, .24, .005, INK, 3, .002, n=36).at(z=.0745))
        g.join(stud(.040, "lightgreen").at(0, -.025, .079))
        if fine():
            g.join(parts.letters("DOOR", .034, IVORY).at(0, .062, .0805))
            for k in (-1, 1):
                g.join(P.slab([(-.016, 0), (.016, 0), (0, .022)] if k > 0 else [(-.016, 0), (0, -.022), (.016, 0)], 0, .002, IVORY).at(k*.026, -.092, .0795))
            g.join(limb([(-.085, .115, .055), (-.055, .150, .090), (0, .162, .100), (.055, .150, .090), (.085, .115, .055)], .014, IVORY)).join(limb([(-.045, .144, .092), (0, .154, .100), (.045, .144, .092)], .009, "light").at(0, -.012, -.006))
        if root is not None:
            b = p-f*.03
            r = np.asarray(root, float)
            g2 = limb([r+[0, 0, .05], r*.7+b*.3-f*.10, r*.25+b*.75-f*.10, b+[0, 0, .05]-f*.02, b-[0, 0, .10]], [.10, .055, .045, .05, .035], "bone")
            post = ship.part("gear_post_"+door, tuple(r))
            post.join(g2.join(bud(.07, "bone"), frame(r, (0, 0, -1))).join(g.moved(M)).at(*-r))
            ship.moves(post, "gear", turn=78, axis="x", start=.3, rest=1)
        else:
            ship.outside.join(g.moved(M))
    ship.button(door, tuple(p+f*.09))
    ship.lamp("light_"+door+"_button", tuple(p+f*.20+[0, 0, .16]), "#FFE9C4", .5, 2.2, "cabin")


def button_on(ship, hull, door, s, z):
    """A door button on the starboard skin."""
    q = hull.q_at(s, z)
    c = np.asarray(hull.point(s, q))
    n = np.asarray(hull.point(s, q, .5))-c
    door_button(ship, door, c, n)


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
        M = 72 if fine() else N
        fa = [a0+turn*2*math.pi*k/M for k in range(M+1)]
        fz = [z0+(z1-z0)*k/M for k in range(M+1)]
        for o, mat, away in ((0, "resin", True), (-.22, "bone", False)):
            m = Mesh()
            v = [pos(r, a, z+o) for a, z in zip(fa, fz) for r in (r_in-.1, (r_in+r_out)/2, r_out)]
            m.add(v, [(3*k+j, 3*k+j+1, 3*k+j+4, 3*k+j+3) for k in range(M) for j in (0, 1)], mat, smooth=True)
            ins.join(facing(m, (0, cy, z0-50), away))
        for k in range(4, M, 4):                               # raised lines underfoot
            ins.join(limb([pos(r, fa[k], fz[k]+.002) for r in (r_in+.25, r_out-.30)], .014, INK))
        ins.join(limb([pos(r_out-.02, a, z-.10) for a, z in zip(th, zs)], .13, "bone", 8))
        ins.join(vein([pos(r_out-.05, th[2], zs[2]), pos(r_out-.05, th[2], zs[2]+.75)]+[pos(r_out-.05, a, z+1.0) for a, z in zip(th[3:-3], zs[3:-3])]+[pos(r_out-.05, th[-3], zs[-3]+.75), pos(r_out-.05, th[-3], zs[-3])], .030, IVORY))
        ins.join(held(limb([pos(r_out-.21, a, z-.226) for a, z in zip(fa[::2], fz[::2])], .024, "lightcool", 5)))
        for k in range(2, N-1, 2):
            if 3 < k < N-3:
                ins.join(vein([pos(r_out-.05, th[k], zs[k]), pos(r_out-.08, th[k], zs[k]+.45), pos(r_out-.05, th[k], zs[k]+1.0)], .016, IVORY, (1, 0)))
        L = 2*math.pi*r_out/N
        for k in range(N):
            a, z = (th[k]+th[k+1])/2, (zs[k]+zs[k+1])/2
            rise = math.degrees(math.atan2(zs[k+1]-zs[k], 2*math.pi*mid/N))
            t = math.degrees(a)+(0 if turn > 0 else 180)        # local +Y runs up the ramp
            ship.solid(pos(mid, a, z-.06), (r_out-r_in, L*1.08, .12), chain(rot("z", t), rot("x", rise)), "ramp")
            if 2 <= k < N-2:
                ship.solid(pos(r_out+.03, a, z+.5), (.06, L*1.1, 1.0), rot("z", t), "rail")
    ps = [(1.5, 0), (1.15, .5), (.9, 2), (.86, (floors[-1]-floors[0])*.5), (1.0, floors[-1]-floors[0]+1), (1.7, cv.z0+cv.h-floors[0]-.35), (2.6, cv.z0+cv.h-floors[0])]
    ins.join(P.lathe([(q[1]*r_in*.95, q[2]) for q in curve([(0, *q) for q in ps])[0]], "bone", 40).at(0, cy, floors[0]))
    ship.solid((0, cy, (floors[0]+floors[-1])/2+1.5), (r_in*1.5, r_in*1.5, floors[-1]-floors[0]+3))
    # galleries
    hole = r_out+.04
    y0, y1 = R["s0"]-inside.o, R["s1"]-inside.o
    for z in floors[1:]:
        n = 96
        ring = [pos(hole, 2*math.pi*k/n, z) for k in range(n)]
        def edge(p):                                           # from the well out to the walls, along a ray
            dx, dy = p[0], p[1]-cy
            lo, k = 0.0, 9.0
            for _ in range(26):
                t = (lo+k)/2
                yy = cy+dy*t
                if y0 <= yy <= y1 and abs(dx*t) <= cv.half_width(yy+inside.o, z)+.03:
                    lo = t
                else:
                    k = t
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
        ins.join(limb([pos(hole+.01, 2*math.pi*k/36, z-.03) for k in range(37)], .075, "bone"))                      # round edge of the well
        ins.join(vein([pos(hole+.12, arcs[0], z), pos(hole+.12, arcs[0], z+.77)]+[pos(hole+.12, a, z+1.02) for a in arcs[1:-1]]+[pos(hole+.12, arcs[-1], z+.77), pos(hole+.12, arcs[-1], z)], .030, IVORY))
        for a in arcs[3:-1:3]:
            ins.join(vein([pos(hole+.12, a, z), pos(hole+.15, a, z+.45), pos(hole+.12, a, z+1.02)], .016, IVORY, (1, 0)))
        for a, b in zip(arcs[::3], arcs[3::3]):
            c = (a+b)/2
            ship.solid(pos(hole+.12, c, z+.5), (.06, hole*(b-a)*1.02, 1.0), rot("z", math.degrees(c)), "rail")
