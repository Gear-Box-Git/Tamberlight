"""Halloran Volt's house style, shared by the Arc 44, Relay and Meridian. The rooms' furniture is in fitout.py.

Needle hull in bare black composite, thin swept wings, one huge heat-tinted nozzle, gold foil in
the vents, red heat panels, white nose with a yellow ring, and orange handles on whatever you pull.
"""
import contextlib
import math
import numpy as np
from shipkit import guns, mesh, Mesh, T, chain, detail, fine, fittings as F, parts as K, prims, rooms, rot
from shipkit.mats import BLACK, COPPER, DARK, STEEL, pal


class Prims:
    """shipkit.prims, but a given number of sides shrinks with set_round too, except on things a metre wide.
    Big ships have hundreds of small round things."""
    def __getattr__(self, name):
        return getattr(prims, name)

    lathe = staticmethod(lambda profile, mat, n=24, *a, **k: prims.lathe(profile, mat, sides(n, max(r for r, _ in profile)), *a, **k))
    cyl = staticmethod(lambda r, h, mat, n=16, *a, **k: prims.cyl(r, h, mat, sides(n, r), *a, **k))
    rod = staticmethod(lambda a, b, r, mat, n=8: prims.rod(a, b, r, mat, sides(n)))

    @staticmethod
    def box(sx, sy, sz, mat, bevel=0.0, at=(0, 0, 0)):
        return prims.box(sx, sy, sz, mat, 0 if spare() and bevel < .009 else bevel, at)

    @staticmethod
    def tube(points, r, mat, n=8, corner=0.0):
        if spare() and detail() == 0:
            p = [np.asarray(q, float) for q in points]
            if corner:                                            # one slanted piece in each bend instead of four
                o = [p[0]]
                for a, b, c in zip(p, p[1:], p[2:]):
                    e = min(corner, np.linalg.norm(a-b)*.45, np.linalg.norm(c-b)*.45)*.75
                    o += [b+(q-b)/np.linalg.norm(q-b)*e for q in (a, c)]
                points, corner = o+[p[-1]], 0
            elif len(p) > 20:
                points = p[:-1:2]+[p[-1]]
        return prims.tube(points, r, mat, sides(n), corner)

    rounded = staticmethod(lambda w, h, r, k=4: prims.rounded(w, h, r, k if mesh.ROUND > .8 else max(2, k-2)))


def sides(n, r=0):
    if spare() and .5 < r < .8:
        return round(n*.8)
    return n if n < 8 or r > .5 else max(7, round(n*min(1, mesh.ROUND*1.15)))


def spare():
    """The biggest ship has to count its triangles."""
    return mesh.ROUND < .6


P = Prims()


@contextlib.contextmanager
def spare_kit():
    """Doors, legs and pads from the shared kit are drawn with these round shapes too while this is open."""
    was = F.collar, F.flange
    ring = lambda r, mat, w: P.lathe([(r+w, 0), (r+w, .010), (r, .016)], mat, 16)
    try:
        K.P = F.P = rooms.P = P
        F.collar, F.flange = (lambda r, mat=STEEL, wide=None: ring(r, mat, wide or r)), (lambda r, mat=STEEL: ring(r, mat, r))
        yield
    finally:
        K.P = F.P = rooms.P = prims
        F.collar, F.flange = was


INK, RED, WHITE, LINE = "#1B1A1A", "#6E1212", "#F0EFEC", "#D9B52F"
ORANGE, COMP, TITAN = pal("#C8591C", .5), pal("#232222", .42, .1), pal("#77736E", .35, .9)
PALE, LINEP, REDP = pal(WHITE, .45), pal(LINE, .5), pal(RED, .5)
GAP, EDGE, BRONZE = pal("#080808", .9), pal("#6A6865", .5), pal("#8A6A3E", .35, .85)
INKP, REDM = "paint:"+INK, "paint:"+RED                          # the picture is pale; the colour is cut into the mesh
# heat tint from the mouth of the nozzle to the throat
TINT = ["#5E4A30", "#8A6A3E", "#A5794A", "#9A6652", "#7D5870", "#5C5C8C", "#6D7F94", "#8C8D8C"]


def mix(colours, t):
    """Colour a share t of the way along a list."""
    x = min(max(t, 0), 1)*(len(colours)-1)
    i = min(int(x), len(colours)-2)
    a, b = (np.array([int(c[j:j+2], 16) for j in (1, 3, 5)]) for c in (colours[i], colours[i+1]))
    return "#%02X%02X%02X" % tuple(int(v) for v in a+(b-a)*(x-i))


def band(low, high, y0, y1, mat):
    """Closed beam between two rows of (x, z) points, y0 to y1 wide. low runs under high, both towards +X."""
    n = len(low)
    v = [(x, y, z) for y in (y0, y1) for row in (low, high) for x, z in row]
    a, b, c, d = 0, n, 2*n, 3*n                                  # low and high at y0, then at y1
    f = []
    for k in range(n-1):
        f += [(a+k, a+k+1, b+k+1, b+k), (c+k, d+k, d+k+1, c+k+1), (a+k, c+k, c+k+1, a+k+1), (b+k, b+k+1, d+k+1, d+k)]
    e = n-1
    f += [(a, b, d, c), (a+e, c+e, d+e, b+e)]
    return Mesh().add(v, f, mat)


def bolts(points, r=.012, h=.008, mat=STEEL, washer=False):
    if spare() and r < .0125 and fine():
        m = Mesh()
        for q in points:
            m.join(P.lathe([(r*1.1, 0), (r*.9, h)], mat, 4, cap1=True, smooth=False).at(*q))
        return m
    return K.bolts(points, r, h, mat, washer)


def grip(length=.25, mat=ORANGE, r=.014, stand=.05):
    """Grab handle along X with a bolted foot at each end, standing out along +Z from z = 0."""
    h = length/2
    m = P.tube([(-h, 0, 0), (-h, 0, stand), (h, 0, stand), (h, 0, 0)], r, mat, 10, 0 if spare() and stand < .03 else min(.03, stand*.7))
    for x in (-h, h) if fine() and length > .16 and not spare() else ():
        m.join(P.lathe([(r*2.1, 0), (r*2.1, .005), (r*1.9, .007), (r*.9, .007)], mat, 14).at(x, 0, 0)).join(bolts([(x+e, 0, .007) for e in (-r*1.5, r*1.5)], r*.32, .003, DARK, False))
    return m


def collar(r, mat=STEEL):
    """Small gland where a pipe goes into something, on z = 0."""
    if r > .034:
        return F.collar(r, mat, r*.8)
    return P.lathe([(r*1.95, 0), (r*1.95, .010), (r*1.45, .013), (r*1.4, .030), (r, .032)], [mat, mat, DARK, mat], 14)


def pipe(points, r, mat, corner=.06, ends=(1, 1), ring=STEEL):
    """Pipe with a bolted collar where each end goes into something."""
    m = P.tube(points, r, mat, 12, corner)
    if fine():
        for on, a, b in ((ends[0], points[0], points[1]), (ends[1], points[-1], points[-2])):
            if on:
                m.join(collar(r, ring), P.between(a, b))
    return m


def sliced(m, dx, dy):
    """Cut a flat mesh into small squares, so that it can bend over a curve."""
    if not m.f:
        return m
    lo, hi = m.bounds()
    mat = m.f[0][1]
    for ax, d in ((0, dx), (1, dy)):
        n = [0, 0, 0]
        n[ax] = 1
        for at in np.arange(lo[ax]+d, hi[ax]-d*.2, d):
            K.cut(m, mat, (tuple(n), float(at)), only=mat)
    return m


# ---------------------------------------------------------------- hull
def q_below(hull, s, x):
    """q where the belly is x metres to starboard (negative: port), measured on the underside."""
    px, pz, d, _ = hull._half(s)
    half = len(px)//2
    t = float(np.interp(abs(x), px[:half+1], d[:half+1]))/2
    return t if x >= 0 else 1-t


def on_hull(hull, s, q, out=0.0):
    """Transform to a place on the skin: z out, x towards the nose, y round the hull."""
    p = np.array(hull.point(s, q, out))
    x = np.subtract(hull.point(min(s+.1, hull.s1-.01), q), hull.point(s-.1, q))
    x /= np.linalg.norm(x)
    y = np.subtract(hull.point(s, min(q+.004, 1)), hull.point(s, max(q-.004, 0)))
    z = np.cross(x, y)
    z /= np.linalg.norm(z)
    m = np.eye(4)
    m[:3, 0], m[:3, 1], m[:3, 2], m[:3, 3] = x, np.cross(z, x), z, p
    return m


def lay(m, hull, s, q, out=.004, inside=False):
    """Bend a small mesh onto the skin with its origin at (s, q). inside: onto the back of it, `out` metres in."""
    per, k = hull.perimeter(s), -1 if q > .5 and not inside else 1
    g = Mesh()
    g.v = [tuple(map(float, hull.point(s+k*x, q+k*y/per, -out-z if inside else out+z))) for x, y, z in m.v]
    g.f = [(i[::-1], a, b, u and u[::-1]) for i, a, b, u in m.f] if inside else list(m.f)
    return g


def rib(hull, s0, s1, qa, qb, o0, o1, mat):
    """Bar lying along the inside of the skin, between two depths."""
    q0, q1 = min(qa, qb), max(qa, qb)
    sl, ql = np.linspace(s0, s1, max(2, round((s1-s0)/.5)+1)), np.linspace(q0, q1, max(2, round((q1-q0)*hull.perimeter(s0)/.12)+1))
    ring = [(s, q0) for s in sl]+[(s1, q) for q in ql[1:]]+[(s, q1) for s in sl[-2::-1]]+[(s0, q) for q in ql[-2:0:-1]]
    n = len(ring)
    m = hull.skin(list(sl), list(ql), mat, None, out=o1).flipped()
    return m.add([hull.point(*p, o) for o in (o0, o1) for p in ring], [(n+k, n+(k+1) % n, (k+1) % n, k) for k in range(n)], mat)


class Skin:
    """Collects the holes in a hull, then makes the skin that has them all, with its panel gaps and rivets.
    regs: one region of the picture, or two that meet at `split`. seams: s of the rings. rows: q of the long gaps."""

    def __init__(self, ship, hull, regs, step=.35, around=52, seams=(), rows=(), split=None, big=1.0):
        self.ship, self.hull, self.regs, self.split = ship, hull, regs if isinstance(regs, tuple) else (regs,), split
        self.step, self.around, self.holes, self.seams, self.rows, self.big = step, around, [], list(seams), list(rows), big
        self.words, self.screws, self.lines = [], [], None

    def uv(self, s):
        return self.regs[self.split is not None and s >= self.split].uv

    def cut(self, *hole):
        self.holes.append(hole)
        return hole

    def blocked(self, s, q, ds=.02, dq=.001):
        return any(a-ds < s < b+ds and c-dq < q < d+dq for a, b, c, d in self.holes)

    def close(self):
        h, k = self.hull, detail()
        s = h.lines(self.step*(1, 2.4, 6)[k], [e for c in self.holes for e in c[:2]]+([self.split] if self.split else [])+(self.seams if k == 0 else []))
        q = h.qlines(int(self.around/(1, 1.8, 3.4)[k]), [e for c in self.holes for e in c[2:]]+(self.rows if k == 0 else []))
        for reg, part in zip(self.regs, (s,) if not self.split else ([v for v in s if v <= self.split], [v for v in s if v >= self.split])):
            self.ship.outside.join(h.skin(part, q, "paint", reg.uv, holes=self.holes))
        self.lines = s, q
        for say in self.words:
            self.write(*say)
        for m, a, b in self.screws:
            f = on_hull(h, a, b)
            f[:3, 3] = self.flat(a, b)
            self.ship.outside.join(m, f)
        if fine():
            self.gaps(s, q)

    def flat(self, s, q):
        """On the flat faces of the skin, which cut the corners of the true curve."""
        (i, x), (j, y) = ((min(max(int(np.searchsorted(x, v))-1, 0), len(x)-2), x) for x, v in zip(self.lines, (s, q)))
        a, c, d, e = x[i], x[i+1], y[j], y[j+1]
        t, u = (s-a)/(c-a), (q-d)/(e-d)
        p = [np.array(self.hull.point(*k)) for k in ((a, d), (c, d), (a, e), (c, e))]
        return (p[0]*(1-t)+p[1]*t)*(1-u)+(p[2]*(1-t)+p[3]*t)*u

    # the skin as something to lay things on, see lay()
    def perimeter(self, s):
        return self.hull.perimeter(s)

    def point(self, s, q, out=0.0):
        return self.flat(s, q)+np.subtract(self.hull.point(s, q, out), self.hull.point(s, q))

    def gaps(self, s_lines, q_lines):
        h, out, b = self.hull, self.ship.outside, self.big
        def strip(s0, s1, q0, q1, mat, up):
            if not self.blocked((s0+s1)/2, (q0+q1)/2, .004, .0001):
                out.join(h.skin([s0, s1], [q0, q1], mat, None, out=up))
        w = .0035*b
        for s in self.seams:
            for a, c in zip(q_lines, q_lines[1:]):
                strip(s-w, s+w, a, c, GAP, .0018)
                strip(s+w, s+w*2.1, a, c, EDGE, .0016)
            per = h.perimeter(s)
            n = int(per/(.17*b*max(1, b*.75)))
            for q in np.arange(.5, n)/n:
                for e in (-.045*b, .045*b):
                    if .10 < q < .90 and not self.blocked(s+e, q):
                        f = on_hull(h, s+e, float(q))
                        f[:3, 3] = self.flat(s+e, q)
                        out.join(P.lathe([(.0070*b, -.002), (.0055*b, .0022)], EDGE, 5, cap1=True, smooth=False), f)
        for q in self.rows:
            for a, c in zip(s_lines, s_lines[1:]):
                e = w/h.perimeter((a+c)/2)
                strip(a, c, q-e, q+e, GAP, .0018)

    def say(self, text, s, z, port, high, mat, out=.004, to=None):
        """Lettering in real shapes, bent over the skin."""
        if detail() == 2:
            return
        g = sliced(K.letters(text, high, mat), .25, max(.02, min(.06*max(1, self.big), high/3)))
        at = g, s, self.hull.q_at(s, z, port), out
        if to:
            to.join(lay(g, self.hull, *at[1:]))
        elif self.lines:
            self.write(*at)
        else:
            self.words.append(at)                                 # once the skin is there

    def write(self, g, s, q, out):
        self.ship.outside.join(lay(g, self, s, q, out))

    def number(self, text, patch, high=.55):
        """Race number on both of its white squares, with the square's edge and fixings."""
        h, (s0, s1, z0, z1) = self.hull, patch
        s = (s0+s1)/2
        for port in (False, True):
            self.say(text, s, (z0+z1)/2, port, (z1-z0)*high, pal(INK, .5))
            if fine():
                a, b = sorted((h.q_at(s, z0+.035, port), h.q_at(s, z1-.035, port)))
                for x in np.linspace(s0+.04, s1-.04, max(3, round((s1-s0)/.14))):
                    for q in (a, b):
                        self.ship.outside.join(K.bolt(.009*self.big, .003, STEEL, False), on_hull(h, float(x), q))

    # -- things that fill a hole --
    def cover(self, name, hole, group, turn, hinge, start=0.0, end=1.0, thick=.04, inner=DARK, step=.25):
        """A flush door over a hole. hinge: which edge stays put, 'fore', 'aft', 'low' or 'high' q.
        step: metres between its points; coarse on a sharp curve, its edges cut across and gape.
        turn is how far it swings; the sign that opens outwards is worked out here."""
        h = self.hull
        s0, s1, q0, q1 = hole
        a, b = {"fore": ((s1, q0), (s1, q1)), "aft": ((s0, q0), (s0, q1)),
                "low": ((s0, q0), (s1, q0)), "high": ((s0, q1), (s1, q1))}[hinge]
        a, b = np.array(h.point(*a)), np.array(h.point(*b))
        ax, mid = (b-a)/np.linalg.norm(b-a), np.array(h.point((s0+s1)/2, (q0+q1)/2))
        out = np.subtract(h.point((s0+s1)/2, (q0+q1)/2, .1), mid)
        sign = 1 if np.dot(np.cross(ax, mid-a), out) > 0 else -1
        part = self.ship.part(name, a)
        m = h.patch(*hole, "paint", self.uv(s0), thick=thick, inner=inner, step=step)
        if fine():                                                # pressed frame, ribs and bolts inside
            per, e = h.perimeter((s0+s1)/2), .02
            d, w = thick-.004, .035*self.big
            for u, v in ((q0+e/per, q0+(e+w)/per), (q1-(e+w)/per, q1-e/per)):
                m.join(rib(h, s0+e, s1-e, u, v, -d, -d-.018, EDGE))
            n = max(2, round((s1-s0)/(.35*self.big)))
            for k, s in enumerate(np.linspace(s0+e+w/2, s1-e-w/2, n+1)):
                m.join(rib(h, s-w/2, s+w/2, q0+(e+w)/per, q1-(e+w)/per, -d, -d-.016, EDGE))
                for q in (q0+(e+w/2)/per, q1-(e+w/2)/per):
                    m.join(K.bolt(.007*self.big, .005, STEEL, False), on_hull(h, float(s), q, -d-.018) @ rot("x", 180))
            for t in (.2, .8):                                    # hinge arms
                p = a+(b-a)*t
                c = p+(mid-(a+b)/2)*.45
                n_ = -out/np.linalg.norm(out)
                m.join(P.tube([p+n_*(thick+.05), (p+c)/2+n_*(thick+.045), c+n_*(thick+.012)], .011*self.big, STEEL, 8, .04))
        part.join(m.at(*-a))
        self.ship.moves(part, group, turn=sign*turn, axis=tuple(ax), start=start, end=end)
        return part

    def well(self, hole, depth, mat="darkmetal", top=None):
        """Dark box behind a hole so you cannot see into the ship, with frames and pipes. depth in metres up from the belly."""
        h, (s0, s1, q0, q1) = self.hull, hole
        out = self.ship.outside
        edge = h.jamb(*hole, .06, DARK, .07)
        if q0 == 0 or q1 == 1:                                   # nothing along the keel, where the other half begins
            edge.f = [f for f in edge.f if max(abs(edge.v[k][0]) for k in f[0]) > .003]
        out.join(edge)
        if detail() == 2:
            return
        p = np.array([h.point(s, q, -.05) for s in (s0, s1) for q in (q0, q1)])
        lo, hi = p.min(0), p.max(0)
        hi[2] = top if top is not None else lo[2]+depth
        c, d = (lo+hi)/2, hi-lo
        n = 9                                                    # walls start at the skin and run straight up, open below
        rows = [[np.array(h.point(s, q, -.05)) for q in np.linspace(q0, q1, n)] for s in (s0, s1)]
        v = [tuple(p) for r in rows for p in r]+[(p[0], p[1], hi[2]) for r in rows for p in r]
        f = [(2*n+j, 2*n+j+1, 3*n+j+1, 3*n+j) for j in range(n-1)]+[(j, j+1, 2*n+j+1, 2*n+j) for j in range(n-1)]
        f += [(n+j, n+j+1, 3*n+j+1, 3*n+j) for j in range(n-1)]+[(0, n, 3*n, 2*n)]*(q0 > 0)+[(n-1, 2*n-1, 4*n-1, 3*n-1)]*(q1 < 1)      # two halves that meet on the keel are one space
        a = np.array(v)
        for i, k in enumerate(f):                                # all of it faces the middle
            p = a[list(k)]
            x = np.cross(p[1]-p[0], p[2]-p[0])+np.cross(p[2]-p[0], p[3]-p[0])
            f[i] = k if np.dot(x, c-p.mean(0)) > 0 else k[::-1]
        out.join(Mesh().add(v, f, mat))
        if fine():
            b = self.big
            for y in np.arange(lo[1]+.2*b, hi[1]-.1*b, .42*b):
                out.join(P.box(d[0], .03*b, .05*b, EDGE, .006, (c[0], y, hi[2]-.026*b)))
            for k, (r, col) in enumerate(((.014, ORANGE), (.010, STEEL), (.017, BRONZE))):
                x = lo[0]+(.05+.045*k)*b if c[0] >= 0 else hi[0]-(.05+.045*k)*b
                out.join(pipe([(x, lo[1], hi[2]-.085*b), (x, hi[1], hi[2]-.085*b)], r*b, col))

    def vent(self, hole, depth=.07, bars=6, mat="foil"):
        """Slot with gold foil behind thin bars, in a bolted frame."""
        h, (s0, s1, q0, q1) = self.hull, hole
        out = self.ship.outside
        out.join(h.jamb(*hole, depth, DARK))
        n = (max(6, round((s1-s0)/self.step)+1), 3, 2)[detail()]
        out.join(h.skin(list(np.linspace(s0, s1, n)), list(np.linspace(q0, q1, 3)), mat, None, out=-depth))
        if fine():
            for s in np.linspace(s0, s1, bars+2)[1:-1]:
                out.join(P.tube([h.point(s, q, -.014) for q in np.linspace(q0, q1, 4)], .010*self.big, "darkmetal", 6 if spare() else 10))
            self.frame(hole, .022*self.big)

    def frame(self, hole, w=.022, mat=TITAN, up=.004, bolts=.25):
        """Flat strip round a hole."""
        h, out, (s0, s1, q0, q1) = self.hull, self.ship.outside, hole
        e = w/h.perimeter((s0+s1)/2)
        sl, ql = h.lines(self.step, (), s0, s1), h.lines(1/self.around, (), q0, q1)
        for a, b in ((sl, [q0-e, q0]), (sl, [q1, q1+e]), ([s0-w, s0], [q0-e, *ql, q1+e]), ([s1, s1+w], [q0-e, *ql, q1+e])):
            out.join(h.skin(a, b, mat, None, out=up))
        for a, b in (((s0-w/2, q0-e/2), (s1+w/2, q0-e/2)), ((s0-w/2, q1+e/2), (s1+w/2, q1+e/2))):
            for s in np.linspace(a[0], b[0], max(2, round((s1-s0)/(bolts*self.big))+1)):
                out.join(K.bolt(w*.26, .003, DARK, False), on_hull(h, float(s), a[1], up))

    def glass(self, hole, frames=(), r=.022, frame=COMP, thick=.03, cols=None):
        """Glazing flush with the skin, with a frame round it and hoops at the given s."""
        h, (s0, s1, q0, q1) = self.hull, hole
        out = self.ship.outside
        out.join(h.patch(*hole, "glass", None, thick=thick, gap=0, step=min(.3, .14*self.big), inner="glass"))
        out.join(h.jamb(*hole, .09, frame, .15))
        if detail() < 2:
            n = (max(14, min(48, round((q1-q0)*h.perimeter((s0+s1)/2)/.07))), 6, 3)[detail()]
            for s in (s0, *frames, s1):
                out.join(P.tube([h.point(s, q, 0) for q in np.linspace(q0, q1, n)], r, frame, 10))
            for q in (q0, q1, *(cols or ())):
                out.join(P.tube([h.point(s, q, 0) for s in np.linspace(s0, s1, n)], r, frame, 10))
        if fine():
            for q in (q0, q1):                                   # screws along the sill
                for s in np.arange(s0+.1, s1-.05, .16*self.big):
                    self.screws.append((K.bolt(.006*self.big, .003, STEEL, False), float(s), q+(.035*self.big if q > .5 else -.035*self.big)/h.perimeter(s)))

    def porthole(self, s, z, w, h_, port):
        """A small window with round corners. Returns its hole, to pass on to the lining as well."""
        h = self.hull
        q = sorted((h.q_at(s, z-h_/2, port), h.q_at(s, z+h_/2, port)))
        hole = self.cut(s-w/2, s+w/2, *q)
        out, mid, tall = self.ship.outside, sum(q)/2, (q[1]-q[0])*h.perimeter(s)
        out.join(h.patch(*hole, "glass", None, thick=.02, gap=0, step=.12, inner="glass"))
        out.join(h.jamb(*hole, .12, COMP, .12))
        a, b = P.rounded(w+.09, tall+.09, .10, 6), P.rounded(w-.05, tall-.05, .06, 6)
        out.join(lay(P.ring(a, b, -.004, .014, TITAN), h, s, mid, .003))
        if fine():
            for x, y in K_round(w+.02, tall+.02):
                out.join(lay(K.bolt(.007, .003, DARK, False).at(x, y, .014), h, s, mid, .003))
        return hole


def K_round(w, h):
    """Places for the screws round a window."""
    return [(x*w/2, y*h/2) for x in (-1, 1) for y in (-.5, .5)]+[(x*w/2, y*h/2) for x in (-.5, 0, .5) for y in (-1, 1)]


def region_for(at, hull, ppm, length):
    """Atlas space for a hull at ppm pixels a metre."""
    per = max(hull.perimeter(s) for s in np.linspace(hull.s0, hull.s1, 30))
    w, h = int(ppm*length), int(ppm*per)
    return at.region(w, h, a=(0, length), b=(0, 1))


ROWS = [.16, .25, .33, .41, .59, .67, .75, .84]


def shade(reg, a_edges, b_edges, clean=()):
    """The picture under the paint: every panel its own shade and gloss, soft grime where they meet. clean: (a, b, a, b) kept pale."""
    rng = reg.at.rng
    reg.fill(WHITE, rough=.46, metal=.05)
    for a0, a1 in zip(a_edges, a_edges[1:]):
        for b0, b1 in zip(b_edges, b_edges[1:]):
            reg.rect(a0, b0, a1, b1, "#000000", alpha=float(rng.uniform(0, .30)), rough=float(rng.uniform(.34, .60)))
    reg.streaks(a_edges[0], b_edges[0]+(b_edges[-1]-b_edges[0])*.12, a_edges[-1], b_edges[-1]-(b_edges[-1]-b_edges[0])*.12, 90, (a_edges[-1]-a_edges[0])*.03, "#5A5145", .3)
    for a0, b0, a1, b1 in clean:
        reg.rect(a0, b0, a1, b1, WHITE, rough=.42, metal=0)


def picture(reg, hull, seams, nose, patch):
    """Shades for a hull's skin. The livery itself is cut into the mesh, see livery()."""
    s0, s1, z0, z1 = patch
    clean = [(nose-.05*hull.s1, 0, hull.s1, 1)]
    for port in (False, True):
        a, b = sorted((hull.q_at((s0+s1)/2, z0, port), hull.q_at((s0+s1)/2, z1, port)))
        clean.append((s0-.02, a-.01, s1+.02, b+.01))
    shade(reg, [0, *seams, hull.s1], [0, *ROWS, 1], clean)
    for e in np.linspace(nose+.2, hull.s1, 5)[1:-1]:
        reg.line([(e, 0), (e, 1)], 2, "#8C8A86", alpha=.25)


def livery(hull, nose, patch, belly=.09, tail=0, ring=None):
    """The house colours as clean shapes in the hull. nose: s where white starts. patch: (s0, s1, z0, z1) of the number square.
    belly: how far up the tiles reach. tail: s up to which heat has tinted the skin."""
    L, ring = hull.s1, ring or .011*hull.s1
    grey = nose+(L-nose)*.52
    ahead = lambda a: lambda s, z: s-a
    behind = lambda a: lambda s, z: a-s
    hull.colour_area("paint:"+LINE, ahead(nose-ring), behind(nose))
    hull.colour_area("paint:#3A3937", ahead(grey), behind(grey+ring*.7))
    hull.colour_area("paint:"+WHITE, ahead(nose))
    s0, s1, z0, z1 = patch
    hull.colour_area("paint:"+WHITE, ahead(s0), behind(s1), lambda s, z: z-z0, lambda s, z: z1-z)
    zb = lambda s: hull.params(s)[1]+belly
    hull.colour_area("tile", lambda s, z: zb(s)-z)
    hull.colour_area(EDGE, lambda s, z: zb(s)+.012+.0004*L-z)
    if tail:                                                    # heat tint, strongest at the tail
        n = (22, 10, 4)[detail()]
        w = (tail-hull.s0)/n
        for k in range(n):
            t = (k+.5)/n
            hull.colour_area("paint:"+mix(["#6B553A", "#5E4B3C", "#4B3C49", "#33364E", "#25262E", INK], t), ahead(hull.s0+w*k-(.01 if k == 0 else 0)), behind(hull.s0+w*(k+1)))
    hull.colour_area(INKP, lambda s, z: 1.0)


# ---------------------------------------------------------------- wings and fins
class Blade:
    """A thin wing or fin. rows: (span, leading y, trailing y, thickness) from root to tip.
    root: where span 0 sits (x, z). cant: 0 is a flat starboard wing, 90 stands upright.
    edge: chord share of the bare metal leading edge. red: span from which the tip is red."""

    def __init__(self, rows, root=(0, 0), cant=0.0, edge=.035, red=None):
        self.a, self.root, self.cant = np.asarray(rows, float), root, math.radians(cant)
        self.span, self.edge, self.red = self.a[-1, 0], edge, red

    def chord(self, u):
        return tuple(float(np.interp(u, self.a[:, 0], self.a[:, k])) for k in (1, 2, 3))

    def local(self, u, c):
        le, te, _ = self.chord(u)
        return u, le+(te-le)*c

    def at(self, u, c, side=0, lift=0.0):
        """Point at span u and chord c (0 leading edge, 1 trailing). side +1 is the top or inboard face."""
        le, te, t = self.chord(u)
        half = .5*t*(min(1, (c/.25))**.55 if c < .25 else 1-.86*((c-.25)/.75)**1.4)
        n = side*(half+lift)
        ca, sa = math.cos(self.cant), math.sin(self.cant)
        return (self.root[0]+u*ca-n*sa, le+(te-le)*c, self.root[1]+u*sa+n*ca)

    def cs(self, c0, c1):
        full = ((0, .004, .012, self.edge, .06, .10, .16, .25, .34, .43, .52, .61, .70, .79, .88, .95, 1),
                (0, self.edge, .12, .25, .55, .8, 1), (0, self.edge, .25, 1))[detail()]
        return sorted({c0, c1} | {c for c in full if c0+.004 < c < c1-.004})

    def us(self, u0, u1, step=.5):
        k = (1, 2, 6)[detail()]
        near = {u0, u1} | {float(r) for r in self.a[:, 0] if u0 < r < u1} | ({self.red} if self.red and u0 < self.red < u1 else set())
        return sorted(near | {float(v) for v in np.linspace(u0, u1, max(2, round((u1-u0)/(step*k))+1)) if min(abs(v-n) for n in near) > step*.2})

    def piece(self, u0, u1, c0, c1, mats=(INKP, "tile"), uv=None, edge=COMP, step=.5):
        """Closed solid between two spans and two chord lines. uv(side, u, y) -> texture place. c1 may be a function of u."""
        aft = c1 if callable(c1) else lambda u: c1
        c1 = aft(u0)
        us, cs = self.us(u0, u1, step), self.cs(c0, c1)
        col = lambda u, c: c0+(c-c0)*(aft(u)-c0)/(c1-c0)
        m = Mesh()
        nu, nc = len(us), len(cs)
        for side, mat in ((1, mats[0]), (-1, mats[1])):
            v = [self.at(u, col(u, c), side) for u in us for c in cs]
            w = [uv(side, *self.local(u, col(u, c))) for u in us for c in cs] if uv else None
            f = {}
            for i in range(nu-1):
                for j in range(nc-1):
                    q = (i*nc+j+1, (i+1)*nc+j+1, (i+1)*nc+j, i*nc+j)
                    k = "bare" if cs[j+1] <= self.edge+1e-6 else REDM if self.red and us[i] >= self.red-1e-6 and mat != "tile" else mat
                    f.setdefault(k, []).append(q if side > 0 else q[::-1])
            base = len(m.v)
            m.v += [tuple(map(float, p)) for p in v]
            for k, faces in f.items():
                m.f += [(tuple(base+i for i in q), k, True, [w[i] for i in q] if w and k.startswith("paint") else None) for q in faces]
        def strip(pts):
            n, pts = len(pts), [(u, col(u, c)) for u, c in pts]
            v = [self.at(u, c, 1) for u, c in pts]+[self.at(u, c, -1) for u, c in pts]
            m.add(v, [(j, j+1, n+j+1, n+j) for j in range(n-1)], edge)
        if c0 > 0:
            strip([(u, c0) for u in us][::-1])
        strip([(u, c1) for u in us])
        strip([(u0, c) for c in cs])
        strip([(u1, c) for c in cs][::-1])
        return m

    def lines(self, ribs, cuts=(), rows=(.30, .57), skip=(), big=1.0, sides=(1,), every=.12):
        """Panel gaps and rivets over the skin. cuts: (span, span, chord) pieces that end at a hinge line. skip: (u0, u1, c0, c1) to leave bare."""
        m = Mesh()
        if not fine():
            return m
        free = lambda u, c: not any(a-.03 < u < b+.03 and p-.01 < c < q+.01 for a, b, p, q in skip) and c < min([k for a, b, k in cuts if a < u < b]+[1])-.004
        w = .003*big
        def quad(p, mat):
            for sd in sides:
                q = [self.at(*k, sd, .0017) for k in p]
                m.add(q, [(3, 2, 1, 0) if sd > 0 else (0, 1, 2, 3)], mat)
        ends = sorted({k for *_, k in cuts})
        for u in ribs:
            cs = sorted(set(self.cs(self.edge, .995)) | set(ends))
            for a, b in zip(cs, cs[1:]):
                if free(u, (a+b)/2):
                    quad([(u-w, a), (u+w, a), (u+w, b), (u-w, b)], GAP)
                    quad([(u+w, a), (u+w*2.1, a), (u+w*2.1, b), (u+w, b)], EDGE)
            ln = self.chord(u)[0]-self.chord(u)[1]
            for c in np.arange(self.edge+.02, .97, every*big*max(1, big*.7)/ln):
                for e in (-.04*big, .04*big):
                    if free(u+e, c) and 0 < u+e < self.span:
                        for sd in sides:
                            p = np.array(self.at(u+e, c, sd))
                            x, y = np.subtract(self.at(u+e+.02, c, sd), p), np.subtract(self.at(u+e, c-.01, sd), p)
                            f = np.eye(4)
                            f[:3, 0] = x/np.linalg.norm(x)
                            f[:3, 2] = np.cross(x, y)/np.linalg.norm(np.cross(x, y))*sd
                            f[:3, 1], f[:3, 3] = np.cross(f[:3, 2], f[:3, 0]), p
                            m.join(P.lathe([(.006*big, -.002), (.005*big, .002)], EDGE, 6, cap1=True, smooth=False), f)
        for c in rows:
            us = self.us(0, self.span)
            for a, b in zip(us, us[1:]):
                e = w/(self.chord(a)[0]-self.chord(a)[1])
                cc = self.cs(0, 1)
                c_ = min(cc, key=lambda k: abs(k-c))
                if free((a+b)/2, c_):
                    quad([(a, c_-e), (b, c_-e), (b, c_+e), (a, c_+e)], GAP)
        return m

    def say(self, text, u, c, high, mat, sign=1, side=1, lift=.004, along="x"):
        """Lettering on one face, to be flipped with the wing: right way up from above with the nose up (along x),
        or read from the side with the span upwards (along y)."""
        if detail() == 2:
            return Mesh()
        g = sliced(K.letters(text, high, mat), .2, .08)
        le, te, _ = self.chord(u)
        y0 = le+(te-le)*c
        out = Mesh()
        for x, y, _ in g.v:
            uu, yy = (u+sign*x, y0+y) if along == "x" else (u+y, y0+sign*x)
            l, t, _ = self.chord(uu)
            out.v.append(tuple(map(float, self.at(uu, min(1, max(0, (yy-l)/(t-l))), side, lift))))
        a = np.array([out.v[i] for i in g.f[0][0][:3]])
        n = np.cross(a[1]-a[0], a[2]-a[0])
        up = np.subtract(self.at(u, c, side, .1), self.at(u, c, side, 0))
        out.f = list(g.f) if np.dot(n, up) > 0 else [(i[::-1], *r) for i, *r in g.f]
        return out


def both(ship, make):
    """Run make(sign, flip) for each side: sign +1 starboard, -1 port; flip mirrors a mesh if needed."""
    make(1, "right", lambda m: m)
    make(-1, "left", lambda m: m.mirrored())


def hinge(blade, u0, u1, c0):
    """A straight hinge line from chord c0 at one end to c0 at the other, over any kink of the blade. Returns
    section(u): its chord there, half the blade's thickness, and what a metre measured square to the line is in chord."""
    y0, y1 = (blade.at(u, c0)[1] for u in (u0, u1))
    square = (u1-u0)/math.hypot(u1-u0, y1-y0)

    def section(u):
        le, te, _ = blade.chord(u)
        c = (y0+(y1-y0)*(u-u0)/(u1-u0)-le)/(te-le)
        h = float(np.linalg.norm(np.subtract(blade.at(u, c, 1), blade.at(u, c))))
        return c, h, 1/(square*abs(te-le))
    return section


def fixed(blade, u0, u1, hinges, uv, mats=(INKP, "tile")):
    """The part of a wing or fin ahead of its hinged edges (hinges: (u0, u1, c0) as given to control). Along each it ends
    in a cove, whose lips reach back over the round nose of the moving part: however that turns, no sky shows between."""
    m, marks = Mesh(), sorted({u0, u1} | {u for a, b, _ in hinges for u in (a, b) if u0 < u < u1})
    for p, q in zip(marks, marks[1:]):
        on = [k for k in hinges if k[0] <= p+1e-6 and q <= k[1]+1e-6]
        if not on or detail() == 2:
            line = hinge(blade, *(on[0] if on else min(hinges, key=lambda k: abs(k[0]-q))))
            m.join(blade.piece(p, q, 0, lambda u: line(u)[0], mats, uv))
            continue
        line = hinge(blade, *on[0])
        cove = lambda u: line(u)[0]-(line(u)[1]+.02)*line(u)[2]
        lip = lambda u: line(u)[0]-.52*line(u)[1]*line(u)[2]
        m.join(blade.piece(p, q, 0, cove, mats, uv))
        us = blade.us(p, q)
        n = len(us)
        for side, mat in ((1, mats[0]), (-1, mats[1])):
            ring = [(u, f(u)) for f in (cove, lip) for u in us]
            v = [blade.at(u, c, side) for u, c in ring]
            w = [uv(side, *blade.local(u, c)) for u, c in ring] if mat.startswith("paint") else None
            f = [(n+i, n+i+1, i+1, i) for i in range(n-1)]
            for faces in (f, [k[::-1] for k in f]):             # both ways: its back shows down the cove
                m.add(v, faces[::side], mat, w, smooth=True)
    return m


def control(ship, name, group, blade, sign, flip, u0, u1, c0, turn, uv, gap=.012, mats=(INKP, "tile"), rest=0):
    """A hinged trailing edge with a round nose about its hinge, to sit in the cove of `fixed`.
    A negative turn lifts it, which is what flaps need: see art/ships/README.md."""
    pts = [np.array(blade.at(u, c0, 0)) for u in (u0, u1)]
    for p in pts:
        p[0] *= sign
    a, b = pts if sign > 0 else pts[::-1]
    part = ship.part(name, tuple(a))
    line, us = hinge(blade, u0, u1, c0), blade.us(u0+gap, u1-gap)
    back = [(c-c0)/(1-c0) for c in blade.cs(c0, 1)]
    back = [0]+[t for t in back if .06 < t < 1]+[1]
    turns = np.linspace(math.pi/2, -math.pi/2, (9, 5, 2)[detail()])
    up = np.array([-math.sin(blade.cant), 0, math.cos(blade.cant)])
    rings, spots = [], []
    for u in us:
        c, h, per = line(u)
        r = h if detail() == 2 else max(h-.012, .6*h)
        aft = [(c+(1-c)*t, None if t else r) for t in back]           # (chord, off the middle), None: on the blade
        nose = [(c-r*math.cos(p)*per, r*math.sin(p)) for p in turns[1:-1]] if detail() < 2 else []
        ring = [(k, n, 1) for k, n in aft[::-1]]+[(k, n, 0) for k, n in nose]+[(k, None if n is None else -n, -1) for k, n in aft]
        rings.append([np.array(blade.at(u, k, side)) if n is None else np.array(blade.at(u, k))+n*up for k, n, side in ring])
        spots.append([uv(side or 1, *blade.local(u, k)) for k, n, side in ring])
    n, top = len(rings[0]), len(back)
    m = Mesh()
    base = [tuple(map(float, p)) for ring in rings for p in ring]
    faces = {}
    for i in range(len(us)-1):
        for k in range(n):
            q = (i*n+k, (i+1)*n+k, (i+1)*n+(k+1) % n, i*n+(k+1) % n)
            mat = mats[0] if k < top-1 else mats[1] if n-top <= k < n-1 else COMP
            faces.setdefault(mat, []).append(q)
    for mat, f in faces.items():
        w = [t for ring in spots for t in ring]
        m.f += [(q, mat, True, [w[j] for j in q] if mat.startswith("paint") else None) for q in f]
    m.v = base
    for i, sg in ((0, -1), (len(us)-1, 1)):                           # the ends, fans about the hinge
        c = line(us[i])[0]
        mid = np.array(blade.at(us[i], c))
        ring = rings[i]
        v = [tuple(map(float, p)) for p in (mid, *ring)]
        f = [(0, 1+k, 1+(k+1) % n) for k in range(n)]
        out = sg*np.array([math.cos(blade.cant), 0, math.sin(blade.cant)])
        turned = sum(np.cross(ring[k]-mid, ring[(k+1) % n]-mid) for k in range(n)) @ out < 0
        m.add(v, [t[::-1] for t in f] if turned else f, COMP)
    part.join(flip(m).at(*-a))
    ship.moves(part, group, turn=turn, axis=tuple(b-a), rest=rest)
    return part


def wing_uv(at, blade, ppm, ymin, ymax):
    """Two regions, starboard top and port top, drawn as seen from above, nose up. The underside is tiled."""
    S = blade.span
    w, h = int(S*ppm), int((ymax-ymin)*ppm)
    star, port = at.region(w, h, a=(0, S), b=(ymin, ymax)), at.region(w, h, a=(-S, 0), b=(ymin, ymax))
    def uv(sign):
        top = star if sign > 0 else port
        return lambda side, u, y: top.uv(sign*u, y)
    return star, port, uv


def fin_uv(at, blade, ppm, ymin, ymax):
    """Outer faces, one for each side, drawn upright; inner faces share one."""
    S = blade.span
    w, h = int((ymax-ymin)*ppm), int(S*ppm)
    star, port, inner = (at.region(w, h, a=(ymin, ymax), b=(0, S)), at.region(w, h, a=(-ymax, -ymin), b=(0, S)),
                         at.region(int(w*.5), int(h*.5), a=(ymin, ymax), b=(0, S)))
    def uv(sign):
        out = star if sign > 0 else port
        return lambda side, u, y: out.uv(sign*y, u) if side < 0 else inner.uv(y, u)
    return star, port, inner, uv


def paint_blade(reg, a_edges, b_edges, glow=()):
    """Shades of a wing or fin. glow: outlines in the region's units that get hot, the heat panels."""
    shade(reg, sorted(a_edges), sorted(b_edges))
    for pts in glow:
        reg.poly(pts, WHITE, rough=.5, metal=.1, heat=.8)


# ---------------------------------------------------------------- engines
def bell_at(r, throat, q):
    return r*(throat+(1-throat)*(1-min(q, 1))**.58)


def nozzle(r, length, throat=.3, hoops=6):
    """The big one. Mouth at z = 0 pointing down -Z, throat at z = +length: rolled lip, a wall of cooling tubes between
    hoops, heat-tinted all the way, and an injector you can see up the inside."""
    k, n = (12 if spare() else 17, 9, 4)[detail()], (int(64*max(1, r)**(.3 if spare() else .5)), 32, 16)[detail()]
    t = np.linspace(0, 1, k)
    pr = [(bell_at(r, throat, q), length*q) for q in t]
    col = [pal(mix(TINT, (a+b)/2), .34, .85) for a, b in zip(t, t[1:])]
    m = P.lathe(pr, col, n)
    m.join(P.lathe([(q*.965, z+.002) for q, z in pr], "throat", n).flipped())
    if detail() == 2:
        return m.join(P.cyl(r*throat, .02, "throat", n).at(z=length))
    lip = r*.022
    m.join(P.lathe([(r*.985+lip*math.cos(a), lip*.4+lip*math.sin(a)) for a in np.linspace(-math.pi, math.pi, (9 if spare() else 13) if fine() else 5)], pal(TINT[0], .3, .9), n))
    for q in np.linspace(.10, .84, hoops):
        a, w = bell_at(r, throat, q), length*.011
        z = length*q
        m.join(P.lathe([(a-r*.01, z-w), (a+w*1.2, z-w*.8)]+[(a+w*1.5, z)]*(not spare())+[(a+w*1.2, z+w*.8), (a-r*.01, z+w)], TITAN, n))
        if fine():
            for j in range(12):                                   # clamps on the hoops
                b = 30*j+15
                m.join(P.box(w*1.6, r*.07, w*2.6, DARK, w*.2).at(a+w*1.4, 0, z).turned("z", b))
    if fine():
        c = 64 if spare() else 76
        for j in range(c):
            a = 2*math.pi*j/c
            for (r0, z0), (r1, z1), mat in zip(pr, pr[1:], col):  # half-round tubes, each a ridge of the wall
                d = math.pi/c*.62
                h0, h1 = r0*(1+.018), r1*(1+.018)
                v = [(x*math.cos(a+e), x*math.sin(a+e), z) for x, e, z in ((r0*.999, -d, z0), (h0, -d*.4, z0), (h0, d*.4, z0), (r0*.999, d, z0), (r1*.999, -d, z1), (h1, -d*.4, z1), (h1, d*.4, z1), (r1*.999, d, z1))]
                m.add(v, [(i, i+1, i+5, i+4) for i in range(3)], mat, smooth=True)
        for q in (.25, .55, .8):                                  # joints inside
            a, z = bell_at(r, throat, q)*.965, length*q
            m.join(P.lathe([(a, z-.01*r), (a*.985, z-.005*r), (a*.985, z+.005*r), (a, z+.01*r)], "throat", n).flipped())
        f = r*throat*.965
        for q, c in ((.0, 1), (.32, 6), (.62, 12), (.86, 20)):
            for x, y, _ in K.round_about(f*q, c):
                m.join(P.lathe([(f*.045, length-.05*r), (f*.06, length-.015*r)], BRONZE, 8).flipped().at(x, y, 0))
                m.join(P.lathe([(f*.06, length-.05*r), (f*.06, length-.01*r)], STEEL, 8).at(x, y, 0))
    m.join(P.lathe([(0, length-.012*r), (r*throat, length-.012*r)], "darkmetal", 36).flipped())
    m.join(P.cyl(r*throat*1.45, length*.22, "darkmetal", 28, r2=r*throat*1.2).at(z=length))
    return m


AFT = rot("x", -90)                                             # turns a nozzle's fire from down to aft


def tail_end(ship, hull, s, z, r, length, throat=.3):
    """Closes the tail round the nozzle: gold foil with quilted straps, a ring at its edge, feed pipes, and the jacks that steer the bell.
    s: where the skin ends. z: height of the engine. The nozzle's mouth is at s = 0."""
    out, y, d = ship.outside, s-hull.o, .12*r
    n = (96, 32, 16)[detail()]
    edge = np.array([hull.point(s, q)[::2] for q in np.linspace(0, 1, n+1)[:-1]])
    edge = np.concatenate([edge, edge[:1]])
    way = edge-np.array([0, z])
    way /= np.linalg.norm(way, axis=1)[:, None]
    hole = np.array([0, z])+way*bell_at(r, throat, (s+d)/length)*1.05
    v, f = [], []
    rows = [edge+(hole-edge)*t for t in (0, .33, .66, 1)]
    deep = [.0, .8, 1, 1.0]
    for row, k in zip(rows, deep):
        v += [(x, y+d*k, h) for x, h in row]
    m = len(edge)
    for i in range(3):
        f += [(i*m+j, i*m+j+1, (i+1)*m+j+1, (i+1)*m+j) for j in range(m-1)]
    a = np.array([v[i] for i in f[0][:3]])
    if np.cross(a[1]-a[0], a[2]-a[0])[1] > 0:
        f = [q[::-1] for q in f]
    out.join(Mesh().add(v, f, "foil", smooth=True))
    out.join(P.tube([(x, y, h) for x, h in edge], .032*r, TITAN, 12))
    if detail() == 2:
        return
    ball = lambda k, t, back=0.0: np.array([hole[k][0]+(edge[k][0]-hole[k][0])*t, y+d*np.interp(1-t, (0, .33, .66, 1), deep)-back, hole[k][1]+(edge[k][1]-hole[k][1])*t])      # on the foil
    at = lambda deg: int(round(deg/360*n)) % n
    out.join(P.tube([tuple(ball(k, .03)) for k in range(0, m)], .02*r, TITAN, 10))
    def bell(k, q, up=0.0):
        a = bell_at(r, throat, q)+up
        return np.array([way[k][0]*a, q*length-hull.o, z+way[k][1]*a])
    for deg in range(0, 360, 30):                                # straps that hold the foil
        k = at(deg+15)
        out.join(P.tube([tuple(ball(k, t, .004*r)) for t in (0, .34, .67, 1)], .010*r, STEEL, 8))
    qm = max(.12, (s/length)*.80)
    for deg in (52, 128, 232, 308):                              # steering jacks
        k = at(deg)
        a, b = ball(k, .55), bell(k, qm*.95, .05*r)
        out.join(P.rod(a, a+(b-a)*.58, .035*r, DARK, 14)).join(P.rod(a+(b-a)*.30, b, .018*r, K.CHROME, 12))
        out.join(P.box(.10*r, .06*r, .10*r, TITAN, .01*r).at(*a)).join(P.box(.09*r, .07*r, .09*r, TITAN, .01*r).at(*b))
    for deg, mat, w in ((18, BRONZE, .05), (90, STEEL, .04), (162, BRONZE, .05), (198, STEEL, .04), (270, BRONZE, .05), (342, STEEL, .04)):
        k = at(deg)
        a, b = ball(k, .62, -.05*r), bell(k, qm, -.008*r)
        out.join(pipe([tuple(a), tuple(a-[0, .35*(s-qm*length), 0]), tuple(b+[way[k][0]*.1*r, 0, way[k][1]*.1*r]), tuple(b)], w*r, mat, .12*r))


def lift_engine(r, h):
    """A lift engine standing in the ship: bell mouth at z = 0, machinery to z = h."""
    m = P.bell(r, h*.42, .36, "darkmetal", 3, 28)
    if detail() < 2:
        m.join(P.cyl(r*.62, h*.24, "bare", 24, bevel=.01).at(z=h*.52))
        m.join(P.lathe([(r*.62, h*.60), (r*.80, h*.60), (r*.80, h*.64), (r*.62, h*.64)], TITAN, 28))
        m.join(P.cyl(r*.42, h*.2, COPPER, 20, bevel=.01).at(z=h*.78))
    if fine():
        m.join(bolts(K.round_about(r*.71, 12, h*.64), r*.04, r*.03))
        for a in (0, 120, 240):
            m.join(P.tube([(r*.5, 0, h*.72), (r*.95, 0, h*.70), (r*.95, 0, h*.42), (r*.34, 0, h*.40)], r*.06, BRONZE, 10, r*.2).turned("z", a+20))
            m.join(P.rod((r*.75, 0, h*.62), (r*.40, 0, h*.95), r*.045, STEEL, 10).turned("z", a+70))
    return m


def tip_pod(r, length):
    """Slim thruster pod lying along Y, for wing tips: seams, a bare nose and a nozzle on each face."""
    p = [(.02*r, -length*.5), (r*.4, -length*.47), (r*.7, -length*.40), (r*.92, -length*.28), (r, -length*.15), (r, length*.15), (r*.9, length*.27), (r*.6, length*.40), (r*.3, length*.47), (.02*r, length*.5)]
    m = P.lathe(p, [TITAN]+[COMP]*6+[TITAN]*2, 28).moved(AFT)
    if fine():
        for y in (-.15, .15):
            m.join(P.lathe([(r+.0015, -.003), (r+.0015, .003)], GAP, 40).moved(chain(T(0, y*length, 0), AFT)))
        for a in (0, 180):
            at = chain(rot("y", a), T(0, 0, r*.62))
            m.join(P.lathe([(r*.30, .1*r), (r*.36, .3*r), (r*.52, .62*r)], "throat", 24).flipped().moved(at)).join(P.cyl(r*.30, .02*r, "darkmetal", 16).moved(at @ T(0, 0, .09*r)))
            m.join(P.lathe([(r*.80, .10*r), (r*.76, .34*r), (r*.64, .46*r), (r*.60, .60*r), (r*.57, .64*r), (r*.52, .62*r)], TITAN, 28).moved(at))
            m.join(bolts(K.round_about(r*.70, 8, .37*r, 22), r*.05, r*.04, DARK, False).moved(at))
    return m


def jets(skin, name, s, q, n=2, r=.05):
    """A row of small thrusters sunk in the skin behind a bolted plate, and its mirror image."""
    ship, hull = skin.ship, skin.hull
    per, pitch = hull.perimeter(s), r*3.1
    w, h, deep = n*pitch+r*.7, r*3.3, r*2.3
    for sg, side in ((1, "right"), (-1, "left")):
        qq = q if sg > 0 else 1-q
        at = on_hull(hull, s, qq)
        ship.engine(f"engine_{name}_{side}", at[:3, 3], at[:3, 2], r, "small")
        if detail() == 2:
            continue
        hole = skin.cut(s-w/2, s+w/2, qq-h/2/per, qq+h/2/per)
        out = ship.outside
        out.join(hull.jamb(*hole, deep, DARK, .1))
        out.join(hull.skin([hole[0], hole[1]], list(np.linspace(hole[2], hole[3], 3)), "darkmetal", None, out=-deep))
        out.join(lay(P.ring(P.rounded(w+r*1.1, h+r*1.1, r*.9, 6), P.rounded(w-.004, h-.004, r*.5, 6), -.004, .008+r*.05, TITAN), hull, s, qq, .002))
        for k in range(n):
            c = at @ T((k-(n-1)/2)*pitch, 0, -deep)
            t = deep+r*.10
            wall = [(r*1.02, t), (r*.95, t*.75), (r*.72, t*.42), (r*.42, t*.18), (r*.42, -t*.2)]          # its foot goes through the floor of the box
            out.join(P.lathe(wall[::-1], [TITAN, TITAN, BRONZE, pal(TINT[4], .35, .8)], 28), c)
            out.join(P.lathe([(r*1.02, t), (r*.94, t+.002), (r*.87, t*.75), (r*.64, t*.42), (r*.34, t*.20), (0, t*.19)], ["bare"]+["throat"]*4, 28), c)
            if fine():
                out.join(P.lathe([(r*1.30, t*.55), (r*1.30, t*.62), (r*.90, t*.62)], STEEL, 24), c)
                out.join(bolts(K.round_about(r*1.14, 0 if spare() else 6, t*.62), r*.07, r*.06, DARK, False), c)
        if fine():
            for x in np.linspace(-1, 1, 2+n):
                for y in (-1, 1):
                    out.join(lay(K.bolt(r*.10, r*.05, STEEL, False).at(x*(w/2+r*.26), y*(h/2+r*.26), .008+r*.02), hull, s, qq, .002))


def heat_panel(ship, name, blade, sign, flip, u0, u1, c0, c1, uv, turn=38, big=1.0, ribs=14, text=None):
    """Red ribbed radiator lying in the wing top. In space it lifts at the back to shed heat; foil below. text: race number on a plate."""
    n = (5, 3, 2)[detail()]
    us, cs = sorted(set(np.linspace(u0, u1, n)) | {float(r) for r in blade.a[:, 0] if u0 < r < u1}), [c0]+[c for c in blade.cs(0, 1) if c0+.01 < c < c1-.01]+[c1]
    nu, nc = len(us), len(cs)
    def sheet(lift, mat, up=True):
        v = [blade.at(u, c, 1, lift) for u in us for c in cs]
        t = [uv(1, *blade.local(u, c)) for u in us for c in cs] if mat.startswith("paint") else None
        f = [(i*nc+j+1, (i+1)*nc+j+1, (i+1)*nc+j, i*nc+j) for i in range(nu-1) for j in range(nc-1)]
        return Mesh().add(v, f if up else [q[::-1] for q in f], mat, t, smooth=True)
    if detail() < 2:
        ship.outside.join(flip(sheet(.003, "foil")))
    low, high = .012*big, .026*big
    g = sheet(high if detail() < 2 else .02, REDM).join(sheet(low, "heatred", False))
    if detail() < 2:
        rim = [(u, c0) for u in us]+[(u1, c) for c in cs[1:]]+[(u, c1) for u in us[-2::-1]]+[(u0, c) for c in cs[-2:0:-1]]
        k = len(rim)
        v = [blade.at(*p, 1, l) for l in (low, high) for p in rim]
        g.add(v, [(i, k+i, k+(i+1) % k, (i+1) % k) for i in range(k)], DARK)
    if fine():
        eu, ec = .05*big, .05*big/(blade.chord(u0)[0]-blade.chord(u0)[1])
        plate = None
        if text:                                                 # flat white plate for the number
            ln, wd = .62*big, .80*big
            um, cm = (u0+u1)/2, (c0+c1)/2
            plate = (um-wd/2, um+wd/2)
        for c in c0+(c1-c0)*(np.arange(ribs)+.5)/ribs:
            w = (c1-c0)/ribs*.22
            pu = [u0+eu]+[float(u) for u in blade.a[:, 0] if u0+eu < u < u1-eu]+[u1-eu]      # straight between the bends of the wing
            for a, b in zip(pu, pu[1:]):
                v = [blade.at(u, cc, 1, l) for u in (a, b) for cc, l in ((c-w*1.6, high), (c-w, high+.014*big), (c+w, high+.014*big), (c+w*1.6, high))]
                t = [uv(1, *blade.local(u, cc)) for u in (a, b) for cc in (c-w, c-w, c+w, c+w)]
                g.add(v, [(j+1, 4+j+1, 4+j, j) for j in range(3)]+[(0, 1, 2, 3), (7, 6, 5, 4)], REDM, t)
        for a, b, c, d in ((u0, u1, c0, c0+ec*.7), (u0, u1, c1-ec*.7, c1), (u0, u0+eu*.7, c0, c1), (u1-eu*.7, u1, c0, c1)):   # frame
            for p, q in zip([x for x in us if a <= x <= b] if b-a > .2 else [a], [x for x in us if a <= x <= b][1:] if b-a > .2 else [b]):
                cc = [c]+[x for x in cs if c < x < d]+[d]
                for e, f in zip(cc, cc[1:]):
                    g.add([blade.at(*k, 1, high+.004*big) for k in ((p, e), (q, e), (q, f), (p, f))], [(3, 2, 1, 0)], TITAN)
        for u in np.linspace(u0+eu*.35, u1-eu*.35, max(3, round((u1-u0)/(.25*big)))):
            for c in (c0+ec*.35, c1-ec*.35):
                p = np.array(blade.at(u, c, 1, high+.003*big))
                g.join(K.bolt(.008*big, .005*big, STEEL, False), T(*p))
        if text:
            p = P.slab(P.rounded(wd, ln, .05*big), 0, .006*big, PALE)
            le, te, _ = blade.chord(um)
            for x, y in P.rounded(wd-.07*big, ln-.07*big, .03*big, 1):
                p.join(K.bolt(.008*big, .003, STEEL, False).at(x, y, .006*big))
            t = K.letters(text, .42*big, pal(INK, .5)).at(z=.009*big)
            p.join(t if sign > 0 else t.mirrored())
            c = np.array(blade.at(um, cm, 1, high+.017*big))
            x = np.subtract(blade.at(um+.1, cm, 1), blade.at(um-.1, cm, 1))
            y = np.subtract(blade.at(um, cm-.03, 1), blade.at(um, cm+.03, 1))
            f = np.eye(4)
            f[:3, 0] = x/np.linalg.norm(x)
            f[:3, 2] = np.cross(x, y)/np.linalg.norm(np.cross(x, y))
            f[:3, 1], f[:3, 3] = np.cross(f[:3, 2], f[:3, 0]), c
            g.join(p, f)
    a, b = (np.array(blade.at(u, c0, 1, .012))*(sign, 1, 1) for u in ((u0, u1) if sign > 0 else (u1, u0)))
    part = ship.part(name, tuple(a))
    part.join(flip(g).at(*-a))
    ship.moves(part, "panels", turn=-turn, axis=tuple(b-a))


def outline(blade, u0, u1, c0, c1, sign=1):
    """Corners of a heat panel in the picture's units."""
    return [(sign*u, blade.local(u, c)[1]) for u, c in ((u0, c0), (u1, c0), (u1, c1), (u0, c1))]


# ---------------------------------------------------------------- legs, buttons
def fold(ship, leg, to, start=.3, end=1.0):
    """Swing a leg, modelled down, up until it lies along `to` (build axes), its axle level all the same."""
    z = -np.array(to, float)/np.linalg.norm(to)
    x = np.array([-z[1], z[0], 0]) if z[1] < 0 else np.array([z[1], -z[0], 0])
    x /= np.linalg.norm(x)
    R = np.stack([x, np.cross(z, x), z], 1)
    turn = math.acos((np.trace(R)-1)/2)
    axis = np.array([R[2, 1]-R[1, 2], R[0, 2]-R[2, 0], R[1, 0]-R[0, 1]])/(2*math.sin(turn))
    ship.moves(leg, "gear", turn=-math.degrees(turn), axis=tuple(axis), start=start, end=end, rest=1)      # at rest when down


def button(ship, door, at, faces, mat=ORANGE, bracket=.22):
    """fittings.door_button, with the hood joined to its box."""
    F.door_button(ship, door, at, faces, mat, bracket)
    if detail() < 2:
        ship.outside.join(P.box(.18, .03, .016, mat, 0, (0, .008, .211)).turned("z", math.degrees(math.atan2(faces[0], -faces[1]))).at(*at))


# ---------------------------------------------------------------- airstairs
def airstair(ship, skin, name, hole, floor, ground, joins, ext=.0, steps=True, seconds=3.0, group=None, over=None):
    """Side door hinged at the floor that swings out to become a stair with level treads, or a ramp if steps is False.
    ext adds a second length that unfolds from its end. Works on either side. The door is the hull skin itself.
    over: lets a ship add to the skin of the door, over(part, transform)."""
    h, (s0, s1, q0, q1) = skin.hull, hole
    group, THICK = group or name, .05
    sg = -1 if q0 > .5 else 1
    sm, wide = (s0+s1)/2, s1-s0
    low, high = (q0, q1) if sg > 0 else (q1, q0)
    H, top = np.array(h.point(sm, low, -THICK)), np.array(h.point(sm, high, -THICK))
    leaf = float(np.hypot(top[0]-H[0], top[2]-H[2]))
    lean = math.degrees(math.atan2((H[0]-top[0])*sg, top[2]-H[2]))   # how far the shut door leans inboard
    drop, whole = H[2]-ground, leaf+ext
    down = math.degrees(math.asin(min(1, (drop-.03)/whole)))
    ca, sa = math.cos(math.radians(down)), math.sin(math.radians(down))
    turn = lean+90+down
    d = T(*-H)
    door = ship.part(name, tuple(H))
    door.join(h.patch(*hole, "paint", skin.uv(s0), thick=THICK, inner="composite", step=.2).moved(d))
    if over:
        over(door, d)
    # local frame of the open stair: a along the leaf, y across, n up out of it, before it swings
    up = (top-H)/leaf
    inn = np.array([up[2]*-sg, 0, up[0]*sg])                     # towards the cabin
    frame = np.eye(4)
    frame[:3, 0], frame[:3, 1], frame[:3, 2] = up, np.cross(inn, up), inn
    level = np.eye(4)                                            # turns a level thing into that frame
    level[:3, 0], level[:3, 2] = (ca, 0, sa), (-sa, 0, ca)
    N = max(2, round(drop/.20))
    rise = drop/N
    walk = .15 if steps else .06                                 # the line people walk on, above the leaf
    x0 = walk/sa                                                 # level part at the sill
    inner = lambda t: (lambda p: (float(np.dot(p, up)), float(np.dot(p, inn))))(np.array(h.point(sm, low+(high-low)*t, -THICK))-H)
    if detail() < 2:
        row = [inner(t) for t in np.linspace(.015, .985, 16 if fine() else 6)]
        roof = lambda a: max(.012, min(walk+.012, a*sa/ca+.012, .05+(leaf-a)*1.2))
        nice = [(a, min(n-.004, roof(a)-.01)) for a, n in row]
        for e in (-1, 1):                                        # cheeks between the skin and the treads
            y = e*(wide/2-.045)
            door.join(band(nice, [(a, roof(a)) for a, _ in row], y-.016, y+.016, COMP).moved(frame))
        def tread(k):
            """Level board number k, 0 at the sill, with its front edge on the walking line."""
            t = min(rise*ca/sa*1.05, .28) if k else x0-.03/ca
            a = (walk*ca+k*rise)/sa
            b = P.box(t, wide-.20 if a > leaf-.08 else wide-.12, .028, "grate", .004, (-t/2, 0, -.014))
            if fine():
                b.join(P.box(.032, wide-.20 if a > leaf-.08 else wide-.12, .031, ORANGE if k == 0 else LINEP, .004, (-.016, 0, -.014)))
            return a, b.moved(chain(T(a, 0, walk), level))
        far = []
        if steps:
            for k in range(N):
                a, b = tread(k)
                far.append((a, b)) if a > leaf-.08 else door.join(b, frame)
        else:
            for a, b, to in ((x0*ca, leaf-.02, door),):
                door.join(P.box(b-a, wide-.12, .03, "grate", .004, ((a+b)/2, 0, walk-.015)).moved(frame))
                door.join(P.box(x0-.03/ca, wide-.12, .03, "grate", .004, (-(x0-.03/ca)/2, 0, -.015)).moved(chain(frame, T(x0*ca, 0, walk), level)))
                for y in (-1, 1):
                    door.join(P.box(b-a, .05, .034, LINEP, .004, ((a+b)/2, y*(wide/2-.09), walk-.014)).moved(frame))
                for q in np.arange(a+.2, b-.1, .30) if fine() else ():
                    door.join(P.box(.03, wide-.30, .016, TITAN, .004, (q, 0, walk+.006)).moved(frame))
        if fine():
            m = P.rod((0, -wide/2+.03, 0), (0, wide/2-.03, 0), .016, STEEL, 12)      # hinge
            for y in np.linspace(-wide/2+.12, wide/2-.12, max(3, round(wide/.3))):
                m.join(P.rod((0, y-.04, .004), (0, y+.04, .004), .020, TITAN, 14))
            for e in (-1, 1):
                m.join(grip(.22, ORANGE, .012, .045).moved(chain(T(leaf-.16, e*(wide/2-.24), inner(.94)[1]), rot("z", 90))))
                m.join(P.box(.10, .06, .02, STEEL, .004, (leaf-.05, e*(wide/2-.12), .008)))        # locks
            door.join(m, frame)
    if ext:
        J = walk+.012
        foot = ship.part(name.replace("door_", "door_step_"), tuple(H+up*leaf+inn*J), parent=name)
        fold = chain(T(leaf, 0, J), rot("y", 180), T(-leaf, 0, -J))      # drawn unfolded, stored folded back
        put = chain(T(*(-up*leaf-inn*J)), frame, fold)
        g = Mesh()
        end = whole-.02
        if detail() < 2:
            for e in (-1, 1):
                y = e*(wide/2-.095)
                g.join(P.box(end-leaf+.10, .024, .075, COMP, .006, ((end+leaf-.10)/2, y, walk-.045)))
                g.join(P.box(.05, .06, .09, BLACK, .012, (end, y, walk-.06)))
            if fine():
                g.join(P.rod((leaf, -wide/2+.03, J), (leaf, wide/2-.03, J), .014, STEEL, 12))
            for a, b in far if steps else ():
                g.join(b)
            if not steps:
                g.join(P.box(end-leaf-.03, wide-.17, .03, "grate", .004, ((leaf+end)/2, 0, walk-.018)))
                for q in np.arange(leaf+.15, end, .30) if fine() else ():
                    g.join(P.box(.03, wide-.30, .012, TITAN, .004, (q, 0, walk+.002)))
        else:
            g.join(P.box(ext, wide-.1, .04, COMP, 0, (leaf+ext/2, 0, walk-.03)))
        foot.join(g, put)
        ship.moves(foot, group, turn=180*sg, axis=(0, 1, 0), start=.45, end=1.0)
    ship.moves(door, group, turn=turn*sg, axis="y", end=.7 if ext else 1.0)
    # what people walk on and bump into
    ship.door(name, (H[0], H[1], floor), (round(wide-.02, 3), round(min(leaf, top[2]-floor), 3)), joins, True, group, seconds)
    ship.solid((H[0]-sg*.05, H[1], (H[2]+top[2])/2), (.26, wide, top[2]-H[2]), door=group)
    ship.solid((H[0]+sg*(x0/2-.12), H[1], floor-.04), (x0+.24, wide-.1, .08), kind="floor", door=group, when="open")
    L = drop/sa
    c = np.array([H[0]+sg*(x0+ca*L/2), H[1], H[2]-sa*L/2])-np.array([sg*sa, 0, ca])*.03
    ship.solid(tuple(c), (L, wide-.06, .06), rot("y", sg*down), "ramp", group, "open")
    ship.solid((H[0]-sg*.16, H[1], floor-.06), (.32, wide, .12), kind="floor")
    if fine():                                                    # sill plate
        ship.inside.join(P.box(.20, wide-.03, .012, TITAN, .004, (H[0]-sg*.13, H[1], floor+.004)))
        for y in np.linspace(-wide/2+.08, wide/2-.08, 5):
            ship.inside.join(K.bolt(.008, .003, DARK, False).at(H[0]-sg*.18, H[1]+y, floor+.010))
    ship.entry("entry" if name == "door_entry" else "entry_"+name.replace("door_", ""), (H[0]+sg*(x0+ca*L+.7), H[1], ground), group)
    return H, down


def door_outline(skin, hole, port_words=None, w=.014, e=.045, mat=LINEP):
    """Thin yellow line round an outside door, a hand's width off its edge."""
    h, (s0, s1, q0, q1) = skin.hull, hole
    if not fine():
        return
    p = h.perimeter((s0+s1)/2)
    lowq = q0 if q0 < .5 else q1
    a, b = (q0, q1+e/p) if lowq == q0 else (q0-e/p, q1)
    sl, ql = h.lines(.2, (), s0-e-w, s1+e+w), h.lines(.02, (), a, b)
    top = [b, b+w/p] if lowq == q0 else [a-w/p, a]
    for s, q in ((sl, top), ([s0-e-w, s0-e], ql), ([s1+e, s1+e+w], ql)):
        skin.ship.outside.join(h.skin(list(s), list(q), mat, None, out=.0035))


# ---------------------------------------------------------------- the rest of the outside
def shapes(ship, hull, cuts, name="hull"):
    """Convex lumps of the outside between the given s values."""
    for k, (a, b) in enumerate(zip(cuts, cuts[1:])):
        ship.shape(f"{name}_{k+1}", [hull.point(s, q) for s in (a, b) for q in np.arange(0, 1, .125)])


def blade_shape(ship, blade, name):
    for sg, n in ((1, "right"), (-1, "left")):
        pts = [blade.at(u, c, s) for u in (0, blade.span*.999) for c in (0.02, .98) for s in (1, -1)]
        ship.shape(f"{name}_{n}", [(sg*p[0], p[1], p[2]) for p in pts])


def strake(hull, edge, s0, s1, z, t=.12, bury=.05, step=.2, tips=(0, 0)):
    """Sharp shelf along the starboard side between s0 and s1. edge: (s, x) points of its outer line.
    Made in lengths, so the bit across a door can move with the door. tips: where the metal edge turns in to the hull, aft and fore."""
    es, ex = zip(*sorted(edge))
    s = [v for v in np.linspace(s0, s1, max(2, round((s1-s0)/(step*(1, 4, 8)[detail()]))+1))]
    v = []
    for k in s:
        a, b = hull.half_width(k, z)-bury, float(np.interp(k, es, ex))
        b = max(b, a+bury*.5)
        w = min(1, (b-a-bury)/.12+.15)
        v += [(a, k-hull.o, z+t*w/2), (b, k-hull.o, z+.006), (b, k-hull.o, z-.006), (a, k-hull.o, z-t*w/2)]
    f = [(i*4+j, i*4+j+1, i*4+j+5, i*4+j+4) for i in range(len(s)-1) for j in range(3)]
    n = (len(s)-1)*4
    m = Mesh().add(v, f+[(3, 2, 1, 0), (n, n+1, n+2, n+3)], "composite")
    if detail() < 2:
        p = [(x, y, z) for x, y, _ in v[1::4]]
        turn = lambda i, e: [(v[4*i][0], p[i][1]+e*(p[i][0]-v[4*i][0])*.5, z)]
        m.join(P.tube(turn(0, -1)*tips[0]+p+turn(len(p)-1, 1)*tips[1], .011, pal("#B9B7B2", .35, .8), 8))
    return m


def belly_camera(ship, at):
    """Small domed camera under the belly for hand landings. The mark is where the view starts: it looks
    straight down with the nose at the top of the picture."""
    if fine():
        g = P.lathe([(.105, .02), (.105, -.012), (.095, -.018), (.064, -.018), (.062, -.004)], TITAN, 28)
        g.join(P.lathe([(0, -.05), (.03, -.045), (.052, -.024), (.06, -.004)], "glass", 24)).join(P.lathe([(0, -.03), (.025, -.028), (.03, 0)], DARK, 20))
        g.join(bolts(K.round_about(.084, 6), .006, .004, DARK, False).moved(chain(T(0, 0, -.018), rot("x", 180))))
        ship.outside.join(g, T(*at))
    ship.mark("cam_belly", (at[0], at[1], at[2]-.06))


def lamp_eye(hull, s, q, r=.05):
    """Landing lamp let into the nose: bezel, reflector and glass."""
    m = P.lathe([(r*1.45, -.004), (r*1.45, .008), (r*1.32, .014), (r*1.08, .014), (r, .004)], TITAN, 32)
    m.join(P.cyl(r*1.02, .006, "light", 28)).join(bolts(K.round_about(r*1.25, 6, .013), r*.08, .003, DARK, False))
    return m.moved(on_hull(hull, s, q))


def grab(ship, hull, s, q, length=.4):
    """Orange bar on the skin beside a door."""
    if fine():
        ship.outside.join(grip(length, ORANGE, .014, .055).moved(on_hull(hull, s, q)))


def hatch(skin, s, z, port, w, h, words=None):
    """Service hatch: a gap, latches, and what is behind it."""
    if not fine():
        return
    hull, q = skin.hull, skin.hull.q_at(s, z, port)
    g = P.ring(P.rounded(w+.010, h+.010, .03), P.rounded(w, h, .025), 0, .0005, GAP)
    g.f = g.f[::4]
    e = P.ring(P.rounded(w+.016, h+.016, .033), P.rounded(w+.010, h+.010, .03), 0, .0004, EDGE)
    e.f = e.f[::4]
    g.join(e)
    for x in (-w*.3, w*.3):
        g.join(P.slab(P.rounded(.05, .022, .010), .0005, .003, STEEL).at(x, -h/2+.03, 0)).join(P.cyl(.006, .002, DARK, 8).at(x, -h/2+.03, .003))
    for x in (-1, 1):
        g.join(K.bolt(.006, .002, STEEL, False).at(x*(w/2-.025), h/2-.025, 0))
    if words:
        g.join(sliced(K.letters(words, .028, LINEP), .1, .05).at(0, -h/2-.045))
    skin.ship.outside.join(lay(g, hull, s, q, .0025))


def turret(ship, hull, *a, **k):
    """guns.turret, standing on the true curve of the hull, so that it hangs in the same place however coarse the skin is."""
    def skin_at(_, here, out, spread, frame):
        z = []
        side = frame[0, 2]
        if abs(side) > .5:                                       # on the flank
            for dx in np.linspace(-spread, spread, 5):
                for dy in np.linspace(-spread, spread, 5):
                    p = frame[:3, :3] @ (here+[dx, dy, 0])
                    z.append(hull.half_width(p[1]+hull.o, p[2]))
            return min(z), max(z)+.006
        for dx in np.linspace(-spread, spread, 5):
            for dy in np.linspace(-spread, spread, 5):
                p = frame[:3, :3] @ (here+[dx, dy, 0])
                up = frame[2, 2] > 0
                q = np.array([hull.point(p[1]+hull.o, t) for t in (np.linspace(.3, .7, 160) if up else np.r_[np.linspace(.8, 1, 80), np.linspace(0, .2, 80)])])
                q = q[np.argsort(q[:, 0])]
                z.append(float(np.interp(p[0], q[:, 0], q[:, 2]))*(1 if up else -1))
        return min(z), max(z)+.006
    was, guns.skin_at = guns.skin_at, skin_at
    try:
        guns.turret(ship, *a, **k)
    finally:
        guns.skin_at = was
