"""Harrow's own parts, shared by the Pick, Drudge and Slow Lorry.

Every Harrow ship is a flat-sided wedge with outside ribs, sitting between two long side boxes
("runners"). The runners hold the lift engines and the legs, and their tops are railed walkways.
The feet slide straight up; their black undersides are the heat doors.
"""
import math
import numpy as np
from drudge.things import *
from shipkit import Hull
from shipkit.mats import GREY
from shipkit.paint import periodic_noise, rgb


# ------------------------------------------------------------------ hull
class Frame(Hull):
    """A hull with flat faces and hard corners.
    stations: (s, [(x, z), ...]) with the starboard half outline from the belly's centre to the roof's.
    Every row has the same number of points; straight lines join them. Corners keep the same q all along,
    so seams, holes and ribs can follow them. face(i, t) turns "face i, t of the way up it" into q."""

    def __init__(self, stations, origin_s):
        self.ss = np.array([s for s, _ in stations], float)
        self.pts = np.array([p for _, p in stations], float)
        self.s0, self.s1, self.o = self.ss[0], self.ss[-1], origin_s
        seg = np.linalg.norm(np.diff(self.pts, axis=1), axis=2)
        big = seg[int(np.argmax(seg.sum(1)))]
        self.d = np.r_[0, np.cumsum(big)]/big.sum()
        self.around = 2*big.sum()                                # metres round the biggest section

    def _half(self, s):
        p = np.stack([np.interp(s, self.ss, self.pts[:, k, a]) for a in (0, 1) for k in range(self.pts.shape[1])])
        n = self.pts.shape[1]
        x, z = p[:n], p[n:]+np.arange(n)*1e-6
        return x, z, self.d, float(np.hypot(np.diff(x), np.diff(z)).sum())

    def face(self, i, t=0.0, port=False):
        q = (self.d[i]+(self.d[i+1]-self.d[i])*t)/2
        return 1-q if port else q

    def corners(self):
        return sorted({0.0, .5, 1.0, *(d/2 for d in self.d), *(1-d/2 for d in self.d)})

    def grid(self, step=1.5, holes=()):
        step = step*(1, 2, 4)[detail()]
        s = self.lines(step, [*self.ss, *(e for h in holes for e in h[:2])])
        q = sorted({round(e, 9) for e in [*self.corners(), *(e for h in holes for e in h[2:])]})
        return s, q

    def body(self, mat, uv=None, holes=(), step=1.5):
        """The whole skin, cut for holes, with crisp corners."""
        s, q = self.grid(step, holes)
        return self.skin(s, q, mat, uv, holes)

    def skin(self, *a, **k):
        m = Hull.skin(self, *a, **k)
        m.f = [(i, t, False, u) for i, t, _, u in m.f]
        return m

    def on(self, s, q, out=0.0):
        """Transform for fixing something to the skin: +Z outwards, +Y up the side, X along the hull."""
        a, b = np.array(self.point(s-.05, q)), np.array(self.point(s+.05, q))
        u = np.array(self.point(s, q+.002))-np.array(self.point(s, q-.002))
        y = (b-a)/np.linalg.norm(b-a)
        n = np.cross(y, u)
        n /= np.linalg.norm(n)
        x = y if q <= .5 else -y
        m = np.eye(4)
        m[:3, 0], m[:3, 1], m[:3, 2], m[:3, 3] = x, np.cross(n, x), n, np.array(self.point(s, q))+n*out
        return m

    def ends(self, mat, aft=True):
        """Flat plate over the tail (or the nose)."""
        s = self.s0 if aft else self.s1
        v = [self.point(s, q) for q in self.corners()[:-1]]
        ids = tuple(range(len(v)))
        return Mesh().add(v, [ids if aft else ids[::-1]], mat)


def section(belly, side, roof, zb, z0, z1, zt):
    """Six-point half outline: flat belly, chine, upright side, sloped shoulder, flat roof."""
    return [(0, zb), (belly, zb), (side, z0), (side, z1), (roof, zt), (0, zt)]


BELLY, CHINE, SIDE, SHOULDER, ROOF = range(5)                     # faces of section()


def hoop(hull, s, q0, q1, w=.14, d=.1, mat=YELLOW, bolt=.55):
    """Outside rib round the hull from q0 to q1. Stands 4 mm above a strake of the same depth, so they never flicker.
    bolt: metres between the bolts along it, 0 for none."""
    d += .004
    qs = [q0]+[q for q in hull.corners() if q0+1e-4 < q < q1-1e-4]+[q1]
    v = [hull.point(s+e*w/2, q, o) for q in qs for e, o in ((-1, -.03), (-1, d), (1, d), (1, -.03))]
    f = [(4*i+k, 4*i+4+k, 4*i+4+(k+1) % 4, 4*i+(k+1) % 4) for i in range(len(qs)-1) for k in range(3)]
    e = 4*(len(qs)-1)
    m = _out(Mesh().add(v, f+[(0, 1, 2, 3), (e+3, e+2, e+1, e)], mat))
    if fine() and bolt:
        for a, b in zip(qs, qs[1:]):
            ln = math.dist(hull.point(s, a), hull.point(s, b))
            n = int((ln-w)/bolt)+1 if ln > w*1.5 else 0
            for i in range(n):                                   # the bar's top runs straight from corner to corner
                t = (i+.5)/n
                c = hull.on(s, a+(b-a)*t)
                c[:3, 3] = sum((1-t)*np.array(hull.point(s+e, a, d))+t*np.array(hull.point(s+e, b, d)) for e in (-w/2, w/2))/2-c[:3, 2]*.001
                m.join(bolts([(0, 0, 0)], min(.022, w*.16), .014, CAST), c)
    return m


def strake(hull, s0, s1, q, w=.16, d=.08, mat=YELLOW, step=2.0):
    """Raised bar along the hull, w tall on the skin and standing d proud."""
    ss, g = hull.lines(step*(1, 2, 6)[detail()], hull.ss, s0, s1), w/hull.around/2
    v = [hull.point(s, q+a*g, o) for s in ss for a, o in ((-1, -.02), (-.7, d), (.7, d), (1, -.02))]
    f = [(4*i+k, 4*i+4+k, 4*i+5+k, 4*i+1+k) for i in range(len(ss)-1) for k in range(3)]
    e = 4*(len(ss)-1)
    return _out(Mesh().add(v, f+[(0, 1, 2, 3), (e+3, e+2, e+1, e)], mat))


def _out(m):
    """Turn every face of a bar so it points away from the bar's nearest middle."""
    v = np.asarray(m.v)
    mids = v.reshape(-1, 4, 3).mean(1)
    f = []
    for idx, mat, sm, uv in m.f:
        p = v[list(idx)]
        n, c = np.cross(p[1]-p[0], p[2]-p[1]), p.mean(0)
        used = sorted({i//4 for i in idx})
        mid = mids[used].mean(0) if len(used) > 1 else mids[used[0]+(1 if used[0] == 0 else -1)]
        f.append((idx if np.dot(n, c-mid) > 0 else idx[::-1], mat, sm, uv))
    m.f = f
    return m


# ------------------------------------------------------------------ paint
def rust(reg, a0, b0, a1, b1, amount=.3, color="#5E3218", seed=0, blob=.8, run=0, alpha=.35):
    """Patchy rust over part of a region. amount is roughly the share covered. blob in metres-ish.
    run=+1 or -1 smears it downhill (towards low b, or high b on the port side)."""
    x0, y1 = reg.px(a0, b0)
    x1, y0 = reg.px(a1, b1)
    x0, x1, y0, y1 = (int(round(v)) for v in (min(x0, x1), max(x0, x1), min(y0, y1), max(y0, y1)))
    if x1-x0 < 2 or y1-y0 < 2:
        return
    rng = np.random.default_rng(seed)
    n = 512
    f = periodic_noise(n, n, max(8, min(256, blob*100*reg.at.k*4)), rng, 1.3)
    f = f+.35*periodic_noise(n, n, 5, rng, .5)
    if run:
        f = sum(np.roll(f, run*k*max(1, int(6*reg.at.k)), 0)*(1-k/9) for k in range(8))/4
    cut = np.quantile(f, 1-amount)
    m = np.clip((f-cut)/(np.ptp(f)*.26), 0, 1)
    m = np.tile(m, ((y1-y0)//n+1, (x1-x0)//n+1))[:y1-y0, :x1-x0].astype(np.float32)
    A, s = reg.at, (slice(y0, y1), slice(x0, x1))
    A.col[s] += (rgb(color)-A.col[s])*m[..., None]*alpha
    A.rough[s] += (.86-A.rough[s])*m*alpha


def drips(reg, pts, length=.5, port=False, color="#4E2A16", alpha=.35):
    """Rust runs below bolts and hinges. pts are (a, b); length in b units, downhill."""
    rng = reg.at.rng
    for a, b in pts:
        ln = length*float(rng.uniform(.35, 1))*(1 if port else -1)
        for t in (1, .6, .3):
            reg.line([(a, b), (a, b+ln*t)], 1.5+2.5*(1-t), color, alpha=alpha*.45)


def picture(size, seed, px):
    """The painted atlas all Harrow ships use: pale, holding only dirt and seams. Colours are cut into the mesh by colours()."""
    from shipkit import Atlas
    at = Atlas(*size, PALE, seed=seed)
    at.px_per_m = px
    return at


PALE = "#D2CEC4"


PAINT = {c: "paint:"+c for c in (YEL, GRY, "#7E2A20")}


def dirt(reg, a0, b0, a1, b1, ends, rows, seed=3, run=0, amount=.12):
    """Panels a shade apart, soft rust and grime over a pale region."""
    reg.panels(ends, rows, tone=.035, skip=.05, wide_px=1.6, dark=.18)
    rust(reg, a0, b0, a1, b1, amount, "#8A5A34", seed, 1.6)
    rust(reg, a0, b0, a1, b1, amount*.4, "#6B4024", seed+4, .5, run=run)


def paint_hull(reg, hull, ribs, seed=3):
    """Dirt over the whole hull. ribs: s of the outside ribs (panels end there)."""
    s0, s1 = hull.s0, hull.s1
    rng = np.random.default_rng(seed)
    edges = sorted({s0, s1, *ribs})
    for port in (False, True):
        q0, q1 = sorted((hull.face(2, 0, port), .5))
        rows = sorted([hull.face(2, 0, port), hull.face(2, .5, port), hull.face(3, 0, port), hull.face(4, 0, port), .5])
        dirt(reg, s0, q0, s1, q1, edges, rows, seed+port, -1 if port else 1)
        for e in edges[1:-1]:
            drips(reg, [(e+float(rng.uniform(-.1, .1)), hull.face(f, t, port)) for f in (2, 3) for t in rng.uniform(.2, 1, 2)], .035, port)


def colours(hull, grey=(), heat_nose=None, extra=()):
    """The Harrow scheme as clean cuts: black heat plates below, yellow above, some grey replacement plates.
    grey: (s0, s1, face, t0, t1). heat_nose: s ahead of which everything is black.
    extra: (colour, s0, s1, face, t0, t1, side), laid before the rest; side 1 starboard, -1 port, 0 both."""
    zs = lambda k: lambda s: float(np.interp(s, hull.ss, hull.pts[:, k, 1]))
    chine = zs(2)
    if heat_nose is not None:
        hull.colour_area("tile", lambda s, z: s-heat_nose)
    hull.colour_area("tile", lambda s, z: chine(s)-z)
    for mat, a, b, f, t0, t1, side in [*extra, *((PAINT[GRY], *g, 0) for g in grey)]:
        lo, hi = zs(f), zs(f+1)
        up = lambda s, z, lo=lo, hi=hi, t=t0: z-lo(s)-(hi(s)-lo(s))*t+(1e-4 if hi(s)-lo(s) < 1e-3 else 0)
        down = lambda s, z, lo=lo, hi=hi, t=t1: lo(s)+(hi(s)-lo(s))*t-z+(1e-4 if hi(s)-lo(s) < 1e-3 else -1e-4)
        hull.colour_area(mat, lambda s, z, a=a: s-a, lambda s, z, b=b: b-s, up, down, side=side)
    hull.colour_area(PAINT[YEL])


def seams(ship, hull, qs, s0, s1, blocked=()):
    """Dark 8 mm gaps between plates along the hull, as thin strips on the skin. blocked: holes (s0, s1, q0, q1)."""
    if not fine():
        return
    for q in qs:
        e = .004/hull.around
        cut = sorted([s0, s1, *(x for x in hull.ss if s0 < x < s1), *(c for h in blocked if h[2] <= q <= h[3] for c in h[:2] if s0 < c < s1)])
        for a, b in zip(cut, cut[1:]):
            if not any(h[0] < (a+b)/2 < h[1] and h[2] <= q <= h[3] for h in blocked):
                ship.outside.join(hull.skin([a, b], [q-e, q+e], SLOT, None, out=.0025))


def words(text, high, mat=INK, track=.16, wide=1.12):
    """Harrow's lettering: heavy wide capitals, spaced out, as shapes on z = 0, centred. high is the height of a capital."""
    m, x = Mesh(), 0
    if detail() > 1:
        return m
    tall = np.ptp(np.asarray(parts.letters("H", 1.0, mat).v)[:, 1])
    k = high/tall
    for c in text:
        if c == " ":
            x += high*.42
            continue
        g = parts.letters(c, k, mat)
        v = np.asarray(g.v)
        g.v = [((a-v[:, 0].min())*wide+x, b, z) for a, b, z in g.v]
        x += np.ptp(v[:, 0])*wide+high*track
        m.join(g)
    h = np.asarray(parts.letters("H", k, mat).v)[:, 1].min()+high/2
    return m.at(-(x-high*track)/2, -h, 0)


def bent(m, hull, s, port, mat):
    """Flat mesh for (s, q) with a cut wherever the hull has a crease across it, so that it lies close on both sides."""
    for c in hull.ss:
        x = (c-s)*(-1 if port else 1)
        if m.v and min(p[0] for p in m.v) < x < max(p[0] for p in m.v):
            m = parts.cut(m, mat, ((1, 0, 0), x), only=mat)
    return m


def say(ship, hull, text, s, q, port=False, high=.2, mat=INK, track=.16, out=.005):
    """Lettering on the hull with its middle at (s, q), `out` off it."""
    m = words(text, high, mat, track)
    if m.v:
        ship.outside.join(parts.on_skin(bent(m, hull, s, port, mat), hull, s, q, port, out))


def warn(ship, hull, s, q, w, h, port=False, pitch=.2, mat=INK, out=.005):
    """Slanted warning bars on the hull, w along it and h round it."""
    if detail() < 2:
        ship.outside.join(parts.on_skin(bent(stripes(w, h, pitch, mat), hull, s, port, mat), hull, s, q, port, out))


def quad(p, mat, reg=None, box=None):
    """One flat face through four points (counter-clockwise from outside), painted with region box (a0, b0, a1, b1)."""
    uv = None
    if reg is not None:
        a0, b0, a1, b1 = box or (reg.a[0], reg.b[0], reg.a[1], reg.b[1])
        uv = [[reg.uv(a0, b0), reg.uv(a1, b0), reg.uv(a1, b1), reg.uv(a0, b1)]]
    return Mesh().add(p, [(0, 1, 2, 3)], mat, uv)


# ------------------------------------------------------------------ outside parts
def beam(a, b, w, h=None, mat=YELLOW, holes=0):
    """Square bar from a to b."""
    h = h or w
    ln = float(np.linalg.norm(np.subtract(b, a)))
    m = P.box(w, h, ln, mat, min(w, h)*.08, (0, 0, ln/2))
    if holes and fine():
        for k in range(int(ln/holes)):
            for s in (-1, 1):
                m.join(P.cyl(w*.24, .012, BLACK, 8).turned("x", 90*s).at(0, -s*(h/2-.004), holes*(k+.5)))
    return m.moved(P.between(a, b))


def truss(a, b, size, mat=YELLOW, bar=.05, bays=None, square=True):
    """Lattice girder with four corner bars."""
    ln = float(np.linalg.norm(np.subtract(b, a)))
    n = bays or max(1, round(ln/size))
    m, c = Mesh(), [(-1, -1), (1, -1), (1, 1), (-1, 1)]
    h = size/2
    for x, y in c:
        m.join(P.box(bar, bar, ln, mat, 0, (x*h, y*h, ln/2)))
    if detail() < 2:
        for i in range(n):
            z0, z1 = ln*i/n, ln*(i+1)/n
            for k in range(4):
                p, q = c[k], c[(k+1) % 4]
                if i % 2:
                    p, q = q, p
                m.join(P.rod((p[0]*h, p[1]*h, z0), (q[0]*h, q[1]*h, z1), bar*.42, mat, 8))
                if square and fine():
                    m.join(P.rod((p[0]*h, p[1]*h, z0), (q[0]*h, q[1]*h, z0), bar*.42, mat, 8))
    return m.moved(P.between(a, b))


def ribs_on(hull, s0, s1, face, port, rows=4, t0=.1, t1=.9, h=.12, d=.06, mat=YELLOW, gap=.18):
    """Pressed stiffening bars lying along one panel."""
    m = Mesh()
    if detail() > 1:
        return m
    for k in range(rows):
        q = hull.face(face, t0+(t1-t0)*(k+.5)/rows, port)
        m.join(strake(hull, s0+gap, s1-gap, q, h, d, mat, 8))
    return m


def leg(ship, name, x, y, z, ground, deep, pad=.6, strut=.2, mat=YELLOW):
    """Foot that slides straight up until its black underside closes the hole in a runner's floor at height z.
    Hangs from (x, y, z), in a runner `deep` metres deep. A socket fixed to the well's roof holds a telescope of two
    sleeves and the foot's own strut, each of which stays `lap` inside the one above."""
    drop = z-ground                                             # how far the pad travels
    each, lap, c = drop/3, strut*.8, strut*1.35
    # The socket ends just over where the stowed pad's hub and webs reach.
    low = pad*(.2+.45*(pad*.8-c)/(pad*.8-strut*.6))-.02
    top = low+lap+each                                          # of all three, stowed
    assert pad*.42 < low+.06 and top < deep-.03, (name, low, top)
    o = ship.outside
    o.join(P.box(c*2, c*2, top+.02-low, PLATE, .02, (x, y, z+(low+top+.02)/2)))
    o.join(P.box(c*2+strut*.2, c*2+strut*.2, strut*.3, mat, .01, (x, y, z+low+strut*.15-.012)))  # lip, clear of the socket's own end
    o.join(P.box(c*2.5, c*2.5, strut*.3, mat, .01, (x, y, z+deep*.6-strut*.15)))                  # flange on the roof
    up = None
    for i, (part, half) in enumerate(((name, 1.12), (name+"_mid", .92))):
        a = ship.part(part, (x, y, z), parent=up)
        hi, lo = low+lap-i*each, low-(i+1)*each
        a.join(P.box(strut*half*2, strut*half*2, hi-lo, mat, .02, (0, 0, (hi+lo)/2)))
        if not detail():                                         # far off, a sleeve is one surface
            a.join(P.box(strut*(half*2+.16), strut*(half*2+.16), strut*.4, PLATE, .015, (0, 0, lo+strut*.2-.012)))      # its end clear of the sleeve's, or the two flicker
        ship.moves(a, "gear", slide=-each, axis="z", start=.1, end=.9, rest=1)
        up = part
    # Each is a child of the one above, so its own travel is on top of theirs.
    f = ship.part(name+"_foot", (x, y, z), parent=up)
    ship.moves(f, "gear", slide=.04-each, axis="z", start=.1, end=.9, rest=1)   # 4 cm proud: covers the sleeves
    head = low+lap-2*each
    f.join(P.box(strut*1.4, strut*1.4, head+drop-.12, pal("#77756F", .45, .7), .015, (0, 0, (head-drop+.12)/2)))
    if fine():
        for k in range(int(each/(strut*1.75))):
            for s in (-1, 1):
                f.join(P.cyl(strut*.3, .012, BLACK, 8).turned("x", -90*s).at(0, s*(strut*.7-.002), -drop+strut*(2.25+1.75*k)))
        for s in (-1, 1):
            f.join(P.tube([(s*strut*.72, strut*.4, head-.05), (s*strut*.72, strut*.4, -drop+.3)], strut*.1, STEEL, 8))
    eight = [(pad*math.cos(math.radians(22.5+45*k)), pad*math.sin(math.radians(22.5+45*k))) for k in range(8)]
    f.join(P.slab(eight, -drop, -drop+pad*.13, SOOT))
    f.join(P.slab([(a*.9, b*.9) for a, b in eight], -drop+pad*.13, -drop+pad*.2, mat))
    f.join(P.cyl(pad*.42, pad*.22, "darkmetal", 8, r2=strut*.95).at(z=-drop+pad*.2))
    if detail() < 2:
        for k in range(4):
            f.join(P.slab([(strut*.6, 0), (pad*.8, 0), (strut*.7, pad*.45)], -.02, .02, mat).turned("x", 90)
                   .turned("z", 90*k+45).at(z=-drop+pad*.2))
    ship.foot(name, (x, y, ground))


def lift_hole(r):
    return r*2.35


def runner(ship, x0, x1, y0, y1, z0, z1, side, lifts=(), feet=(), r=.5, pad=.6, mat=YPLATE, taper=.5, chine=.25):
    """The long side box. x0 and x1 are distances out from the middle (inner, outer); side is 1 starboard, -1 port.
    lifts and feet are (x, y), x outwards; the floor gets square holes for both. The ends slope up."""
    o = ship.outside
    m, c = Mesh(), min(chine, (z1-z0)*.45)
    prof = [(x0, z0), (x1-c, z0), (x1, z0+c), (x1, z1-c*.4), (x1-c*.4, z1), (x0, z1)]
    lift_x = lifts[0][0] if lifts else 0
    ys = [l[1] for l in lifts]
    w = lift_hole(r)
    def ring(y, k):                                              # k lifts the bottom at the sloped ends
        return [(x, y, max(z, z0+(z1-z0)*k)) for x, z in prof]
    rows = [ring(y0, .55), ring(y0+taper, 0), ring(y1-taper, 0), ring(y1, .55)]
    v = [p for q in rows for p in q]
    n = len(prof)
    f, t = [], []
    for i in range(3):
        for k in range(n):
            if i == 1 and k == 0 and (ys or feet):
                continue                                         # floor with holes, below
            f.append((i*n+k, i*n+n+k, i*n+n+(k+1) % n, i*n+(k+1) % n)[::-1])
            t.append("tile" if k in (0, 1) else "deck" if k == n-2 else mat)
    m.add(v, [tuple(range(n)), tuple(range(3*n, 4*n))[::-1]], mat)
    for q, u in zip(f, t):
        m.f.append((q, u, False, None))
    if ys or feet:
        holes = [(lift_x-w/2, y-w/2, lift_x+w/2, y+w/2) for y in ys]
        g = pad+.05
        for fx, fy in feet:                                      # dark wells the pads slide up into
            holes.append((fx-g, fy-g, fx+g, fy+g))
            q = [(fx+a*g, fy+b*g, z) for z in (z0, z0+(z1-z0)*.6) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
            well = Mesh().add(q, [(k, (k+1) % 4, 4+(k+1) % 4, 4+k)[::-1] for k in range(4)]+[(7, 6, 5, 4)], SOOT)
            o.join(well if side > 0 else well.mirrored())
        for a, b, c1, d in cells(x0, y0+taper, x1-c, y1-taper, holes):
            m.add([(a, b, z0), (a, d, z0), (c1, d, z0), (c1, b, z0)], [(0, 1, 2, 3)], "tile")
    # make every face point outwards whatever order it was listed in
    mid, V = np.array([(x0+x1)/2, 0, (z0+z1)/2]), np.asarray(m.v)
    g = []
    for idx, u, sm, uv in m.f:
        p = V[list(idx)]
        nn, cc = np.zeros(3), p.mean(0)
        for k in range(1, len(p)-1):
            nn += np.cross(p[k]-p[0], p[k+1]-p[0])
        ref = mid+np.array([0, np.clip(cc[1], y0+taper, y1-taper), 0])
        g.append((idx if np.dot(nn, cc-ref) >= 0 else idx[::-1], u, sm, uv))
    m.f = g
    o.join(m if side > 0 else m.mirrored())
    if detail() < 2:                                             # ribs down the outside
        cuts = np.linspace(y0+taper, y1-taper, max(2, round((y1-y0)/max(1.4, (z1-z0)*.9)))+1)
        for y in cuts:
            for k in range(3 if fine() else 0):
                o.join(P.cyl(.02, .012, CAST, 6).turned("y", 90*side).at(side*(x1+.045), y, z0+c+.12+((z1-z0)-c*1.5-.24)*k/2))
            o.join(P.box(.05, .12*max(1, (z1-z0)/1.6), (z1-z0)-c*1.5, YELLOW, 0, (side*(x1+.02), y, (z0+c+z1-c*.4)/2)))


def cells(x0, y0, x1, y1, holes):
    """Rectangle minus rectangles, as rectangles. holes are (x0, y0, x1, y1)."""
    xs = sorted({x0, x1, *(min(x1, max(x0, h[k])) for h in holes for k in (0, 2))})
    ys = sorted({y0, y1, *(min(y1, max(y0, h[k])) for h in holes for k in (1, 3))})
    out = []
    for a, b in zip(ys, ys[1:]):
        row = None
        for c, d in zip(xs, xs[1:]):
            mx, my = (c+d)/2, (a+b)/2
            if b-a < 1e-6 or d-c < 1e-6 or any(h[0] < mx < h[2] and h[1] < my < h[3] for h in holes):
                row = None
                continue
            if row:
                row[2] = d
            else:
                row = [c, a, d, b]
                out.append(row)
    return [tuple(r) for r in out]


def lift_engine(ship, i, x, y, z, r, cover=True, thrust=1.0, tuck=0):
    """Lift rocket in a runner: a bell in a dark well, mouth at height z, with two sliding heat doors under it.
    Leave a square hole of side lift_hole(r) in the runner's floor.
    tuck: 1 or -1 where the runner ends just fore or aft: that leaf slides back under the other one."""
    w, h = lift_hole(r), r*1.7
    o = ship.outside
    c = T(x, y, z)
    v = [(a*w/2, b*w/2, k) for k in (0, h) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    o.join(Mesh().add(v, [(k, (k+1) % 4, 4+(k+1) % 4, 4+k)[::-1] for k in range(4)]+[(4, 5, 6, 7)[::-1]], SOOT), c)
    o.join(parts.bell(r, r*1.15, n=48), T(x, y, z+.06))
    if detail() < 2:
        o.join(P.cyl(r*.36, r*.36, DARK, 12), c @ T(0, 0, r*1.18)) if fine() else None
        for a in range(4):                                       # struts from the engine's collar to the well's corners
            o.join(P.rod((r*.42, 0, r*1.30), (w*.704, 0, r*1.6), r*.06, STEEL, 8).turned("z", 90*a+45), c)
            if fine():
                o.join(P.tube([(r*.30, .1*r, r*1.45), (r*.75, .1*r, r*1.45), (r*.75, .1*r, h)], r*.05, (LAG, PIPEBLUE, PIPERED, COPPER)[a], 12, r*.12).turned("z", 90*a), c)
                o.join(F.collar(r*.05, STEEL).turned("x", 180).at(r*.75, .1*r, h).turned("z", 90*a), c)
        o.join(P.ring([(a*(w/2+.09), b*(w/2+.09)) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))],
                      [(a*w/2, b*w/2) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))], -.025, .02, YELLOW), c)
    if tuck:                                                     # skirt: the lower leaf slides under it and leaves no slot
        o.join(P.box(w+.18, .05, .09, DARK, 0, (0, tuck*(w/2+.045), -.055)), c)
        for a in (-1, 1):
            o.join(P.box(.05, w/2+.07, .09, DARK, 0, (a*(w/2+.065), tuck*(w/4+.035), -.055)), c)
    name = f"engine_lift_{i}"
    ship.engine(name, (x, y, z), (0, 0, -1), r, "lift", thrust, bay="lift" if cover else None)
    if cover:
        for s in (-1, 1):                                        # leaves part along the ship, just under the floor
            under = s == tuck
            p = ship.part(f"panel_lift_{i}_{'f' if s > 0 else 'a'}", (x, y+s*w/4, z-.055-.08*under))
            p.join(P.box(w+.06, w/2+.08*under, .05, "tile", .008).at(0, -s*.04*under, 0))
            if fine():
                p.join(P.box(w*.8, .06, .03, DULL, .004, (0, -s*w*.2, -.03)))
                for a in (-.38, 0, .38):
                    p.join(P.box(.05, w*.40, .02, DULL, .003, (a*w, 0, -.03)))
            ship.moves(p, "lift", slide=s*w*(-1.02 if under else .52), axis="y")


def walkway(ship, pts, z, side=1, posts=1.5, h=1.0, mat=YELLOW):
    """Handrail with a knee bar round the outer edge of a runner. pts: (x, y) corners."""
    m = Mesh()
    if detail() > 1:
        return
    for k in ((h, h*.5) if fine() else (h,)):
        m.join(P.tube([(x*side, y, z+k) for x, y in pts], .022, mat, 10))
    for k, ((ax, ay), (bx, by)) in enumerate(zip(pts, pts[1:])):
        n = max(1, round(math.hypot(bx-ax, by-ay)/posts))
        for i in range(1 if k else 0, n+1):                    # corners have one post, not two
            t = i/n
            x, y = ax+(bx-ax)*t, ay+(by-ay)*t
            m.join(P.rod((x*side, y, z), (x*side, y, z+h), .02, mat, 10))
            if fine():
                m.join(P.box(.10, .10, .012, mat, .002, (x*side, y, z+.006)))
        if fine():
            m.join(P.box(max(.02, abs(bx-ax)), max(.02, abs(by-ay)), .1, mat, 0, (side*(ax+bx)/2, (ay+by)/2, z+.06)))
    ship.outside.join(m)


def work_lamp(w=.34, h=.20):
    """Square work lamp facing +Y in its yoke, foot on z = 0."""
    z = .10+h/2
    m = P.box(w, .13, h, DARK, .016, (0, -.005, z))
    if detail() > 1:
        return m.join(P.box(w*.88, .02, h*.76, "light", 0, (0, .06, z)))
    m.join(P.ring(P.rounded(w, h, .025), P.rounded(w-.05, h-.05, .012), 0, .030, CAST).turned("x", -90).at(0, .058, z))
    m.join(P.box(w-.05, .006, h-.05, "light", 0, (0, .064, z)))
    if fine():
        for k in range(int(w/.045)):                             # cooling fins behind, bars in front
            m.join(P.box(.006, .05, h*.8, CAST, 0, (-w/2+.035+(w-.07)*k/max(1, int(w/.045)-1), -.09, z)))
        for x in (-w/6, w/6):
            m.join(P.rod((x, .090, z-h/2+.015), (x, .090, z+h/2-.015), .005, CAST, 8))
        for s in (-1, 1):
            m.join(P.box(.012, .05, h*.5+.10, STEEL, .003, (s*(w/2+.012), 0, (h*.5+.10)/2))).join(P.rod((s*(w/2-.005), 0, z), (s*(w/2+.04), 0, z), .022, BLACK, 8))
        m.join(P.box(w+.036, .05, .012, STEEL, .003, (0, 0, .006)))
        m.join(cable([(w*.3, -.07, z), (w*.3, -.13, z-.03), (w*.25, -.10, .02), (w*.25, -.04, .0)], .009, HOSE, 8))
    return m


def light_bar(n=4, w=.34, h=.16, gap=.1):
    """Row of work lamps facing +Y on a bracketed rail, standing on z = 0, centred."""
    ln = n*(w+gap)
    m = P.box(ln, .08, .06, DARK, .01, (0, 0, .07))
    for k in np.linspace(-ln/2+.1, ln/2-.1, max(2, n//2)):
        m.join(P.box(.10, .16, .04, CAST, .006, (k, 0, .02)))
    for i in range(n):
        m.join(work_lamp(w, h+.04).at((i-(n-1)/2)*(w+gap), 0, .10))
    return m


def main_engine(ship, i, x, y, z, r, length=None, thrust=1.0, wall=None):
    """Main rocket, mouth at y, firing aft. wall: y of the tail plate its feed pipes come out of."""
    ln = length or r*1.7
    ship.outside.join(parts.bell(r, ln, n=64), chain(T(x, y, z), rot("x", -90)))
    if wall is not None and fine():                              # feeds from the tail to a ring round the narrow end
        n = y+ln*.86
        at = r*(.32+.68*.14**.62)
        ship.outside.join(torus(at+r*.05, r*.055, CAST, 8, 10).turned("x", 90).at(x, n, z))
        for a, mat in ((20, LAG), (160, PIPEBLUE), (270, LAG)):
            c, q = math.cos(math.radians(a)), math.sin(math.radians(a))
            ship.outside.join(pipe([(x+c*r*.86, wall, z+q*r*.86), (x+c*r*.86, n, z+q*r*.86), (x+c*at, n, z+q*at)], r*.075, mat, 9, flange=0, corner=r*.16))
    ship.engine(f"engine_main_{i}", (x, y, z), (0, -1, 0), r, thrust=thrust)


def small_thrusters(ship, hull, places, r=.07, pitch=.2):
    """Blocks of small thrusters on the skin. places: (s, q). Numbers carry on if called again for another hull."""
    n = sum(e["kind"] == "small" for e in ship.data["engines"])
    for k, (s, q) in enumerate(places, n):
        m = hull.on(s, q)
        if fine():
            ship.outside.join(parts.thrusters(2, 2, pitch, r, YELLOW), m)
        elif detail() < 2:
            ship.outside.join(P.thruster_block(2, 2, pitch, r), m)
        ship.engine(f"engine_small_{k+1}", m[:3, 3], m[:3, 2], r*2, "small")


def door_button(ship, door, at, faces=(1, 0, 0), bracket=.22):
    """F.door_button() with its hood fixed to the box."""
    F.door_button(ship, door, at, faces, bracket=bracket)
    ship.outside.join(P.box(.20, .05, .05, YELLOW, 0, (0, .01, .205)).turned("z", math.degrees(math.atan2(faces[0], -faces[1]))).at(*at))


# ------------------------------------------------------------------ rooms
GAP = .1                                                         # between two rooms that share a wall


def box_room(ship, name, label, lo, hi, deck, openings=(), walls=WALL, floor="grate", ceil="harrow_grey",
             floor_holes=(), ceil_holes=(), skip=(), sills=None):
    """A square-cornered room, with the boxes people bump into. Leave GAP between neighbours.
    openings, one dict each:
      side   "+x" starboard, "-x" port, "+y" fore, "-y" aft
      at, w, h, z     middle along the wall, width, height, height of the sill above the floor (0)
      kind   "door" makes frame and leaf here; "gap" only cuts the hole, for the room on the other side
             or an open way; "window" cuts the picture but stays solid
      name, joins, slide (+1 or -1), airtight, stripe    for doors
    floor_holes / ceil_holes: (x0, y0, x1, y1). skip: sides, "floor" or "ceil" not to draw (still solid)."""
    ins = ship.inside
    (x0, y0, z0), (x1, y1, z1) = lo, hi
    ship.room(name, label, lo, hi, deck)
    e = GAP/2
    if "floor" not in skip:
        for a, b, c, d in cells(x0-e, y0-e, x1+e, y1+e, floor_holes):
            ins.add([(a, b, z0), (c, b, z0), (c, d, z0), (a, d, z0)], [(0, 1, 2, 3)], floor)
    if "ceil" not in skip:
        for a, b, c, d in cells(x0, y0, x1, y1, ceil_holes):
            ins.add([(a, b, z1), (c, b, z1), (c, d, z1), (a, d, z1)], [(3, 2, 1, 0)], ceil)
    for a, b, c, d in cells(x0-e, y0-e, x1+e, y1+e, floor_holes):
        ship.solid(((a+c)/2, (b+d)/2, z0-.05), (c-a, d-b, .1), kind="floor")
    for a, b, c, d in cells(x0-e, y0-e, x1+e, y1+e, ceil_holes):
        ship.solid(((a+c)/2, (b+d)/2, z1+.03), (c-a, d-b, .06), kind="ceiling")
    for side in ("+x", "-x", "+y", "-y"):
        along_y = side[1] == "x"
        u0, u1 = (y0, y1) if along_y else (x0, x1)
        fixed = {"+x": x1, "-x": x0, "+y": y1, "-y": y0}[side]
        sg = 1 if side[0] == "+" else -1
        mine = [o for o in openings if o["side"] == side]
        def hole(o):
            b = z0+o.get("z", 0)
            return (o["at"]-o["w"]/2, b-(1e-3 if not o.get("z") else 0), o["at"]+o["w"]/2, b+o["h"])
        if side not in skip:
            for a, b, c, d in cells(u0, z0, u1, z1, [hole(o) for o in mine]):
                p = [(fixed, a, b), (fixed, c, b), (fixed, c, d), (fixed, a, d)] if along_y else \
                    [(a, fixed, b), (c, fixed, b), (c, fixed, d), (a, fixed, d)]
                flip = (side in ("+x", "-y"))
                ins.add(p, [(3, 2, 1, 0) if flip else (0, 1, 2, 3)], walls)
        for a, b, c, d in cells(u0-e, z0, u1+e, z1, [hole(o) for o in mine if o.get("kind", "door") != "window"]):
            m = fixed+sg*e
            ctr = (m, (a+c)/2, (b+d)/2) if along_y else ((a+c)/2, m, (b+d)/2)
            ship.solid(ctr, (GAP, c-a, d-b) if along_y else (c-a, GAP, d-b))
        for o in mine:
            if o.get("kind", "door") != "door":
                continue
            c = (fixed+sg*e, o["at"], z0) if along_y else (o["at"], fixed+sg*e, z0)
            hatch(ship, o["name"], c, o["w"], o["h"], o["joins"], along_y, o.get("slide", 1), o.get("airtight", True),
                  o.get("stripe", YELLOW))


def hatch(ship, name, c, w, h, joins, along_y=False, slide=1, airtight=True, stripe=YELLOW):
    """Harrow bulkhead door: yellow frame, pressed steel leaf with a flat handwheel and dogs, sliding into the wall."""
    turn = rot("z", 90) if along_y else np.eye(4)
    frame = P.box(w, GAP+.1, .1, YELLOW, .012, (0, 0, h+.05))
    for s in (-1, 1):
        frame.join(P.box(.1, GAP+.1, h+.1, YELLOW, .012, (s*(w/2+.05), 0, (h+.1)/2)))
    frame.join(P.box(w+.1, GAP+.08, .04, CAST, 0, (0, 0, -.008)))          # sill over the crack between the two floors
    ship.inside.join(frame, T(*c) @ turn)
    leaf = ship.part(name, c, where="inside")
    m = P.box(w+.024, .034, h+.012, CAST, 0, (0, 0, h/2+.005))             # its edges run in the frame, so no light shows
    for s in (-1, 1):                                            # drawn on z = 0 facing +Z, then stood against each face
        g = P.ring(P.rounded(w-.02, h-.02, .02), P.rounded(w-.17, h-.17, .06), 0, .010, PLATE)
        g.join(P.box(w-.17, .05, .010, CAST, .002, (0, h*.10, .005))).join(P.box(w-.17, .05, .010, CAST, .002, (0, -h*.26, .005)))
        g.join(P.box(w-.20, .15, .006, stripe, .002, (0, h*.28, .003))).join(stripes(w-.23, .11, .11, INK, .0085).at(0, h*.28))
        if fine():
            g.join(torus(.13, .0085, RED, 14 if LIGHT[0] else 8, 4 if LIGHT[0] else 6).at(0, -h*.05, .0205)).join(P.lathe([(.034, 0), (.030, .026), (0, .026)], RED, 8).at(0, -h*.05, 0))
            for k in range(4):
                g.join(P.rod((0, -h*.05, .018), (.13*math.cos(k*math.pi/2+.5), -h*.05+.13*math.sin(k*math.pi/2+.5), .0205), .0065, RED, 5 if LIGHT[0] else 8))
            for k in (-1, 1):                                    # dogs the wheel throws
                g.join(P.rod((k*.036, -h*.05, .012), (k*(w/2-.05), -h*.05, .012), .008, STEEL, 5 if LIGHT[0] else 10)).join(P.box(.05, .06, .020, STEEL, .003, (k*(w/2-.055), -h*.05, .012)))
            edge = [(k*(w/2-.047), y) for k in (-1, 1) for y in np.linspace(-h/2+.08, h/2-.08, 4 if LIGHT[0] else 8) if abs(y+h*.05) > .06]
            g.join(bolts([(x, y, .010) for x, y in edge], .008, .005))
        m.join(front(g).turned("z", 0 if s < 0 else 180).at(0, s*.017, h/2))
    leaf.join(m, turn)
    ship.moves(leaf, name, slide=slide*(w+.02), axis="y" if along_y else "x")
    ship.door(name, c, (w, h), joins, airtight)
    ship.solid((c[0], c[1], c[2]+h/2), (.06, w, h) if along_y else (w, .06, h), door=name)


def portal(ship, x0, x1, y, z0, z1, w=.09, d=.1, mat=YELLOW, gusset=.28):
    """Yellow frame across a room, against walls and ceiling."""
    m = ship.inside
    for s, x in ((1, x0), (-1, x1)):
        m.join(P.box(w, d, z1-z0-w, mat, .008, (x+s*w/2, y, (z0+z1-w)/2)))
        if gusset:
            m.join(P.slab([(0, 0), (gusset, 0), (0, -gusset)][::-1], -.02, .02, mat)
                   .moved(chain(T(x+s*w, y, z1-w), np.array([[s, 0, 0, 0], [0, 0, 1, 0], [0, 1, 0, 0], [0, 0, 0, 1.0]]))))
    m.join(P.box(x1-x0, d, w, mat, .008, ((x0+x1)/2, y, z1-w/2)))


def skirt(ship, wall, p, a, b, z, clear=(), rub=.95):
    """Kick plate and rubbing strip along a bare wall. wall: the way it faces, "x+" "x-" "y+" "y-", at p, from a to b, floor at z."""
    if not fine():
        return
    cuts = sorted((max(a, c), min(b, d)) for c, d in clear)
    for lo, hi in zip([a]+[d for _, d in cuts], [c for c, _ in cuts]+[b]):
        if hi-lo > .12:
            q = {"x+": (T(p, lo, z), 90), "x-": (T(p, hi, z), -90), "y+": (T(hi, p, z), 180), "y-": (T(lo, p, z), 0)}[wall]
            ship.inside.join(skirting(hi-lo, .16, rub), chain(q[0], rot("z", q[1]), rot("x", 90)))


PARTS = {"reactor": ("#7E2A20", "Reactor"), "cooler": ("#35506A", "Cooler"), "shield": ("#8F8E88", "Shield"),
         "long_drive": ("#B8923A", "Long drive"), "air_plant": ("#C9C2AE", "Air plant"), "scanner": ("#5D6146", "Scanner"),
         "engines": ("#5A5752", "Engines"), "tanks": ("#A9A59A", "Tanks")}


def wall_kit(ln, high, seed=1, every=1.55, clear=(), flat=False):
    """What covers a bare Harrow wall, on z = 0 facing +Z, from x = 0 to ln: uprights, cross rails, kick plates, cable runs,
    and two working things in each bay: switch box, dials, breakers, a valve on its riser, a telephone.
    flat: only what stands less than 8 cm out, for behind crates."""
    rng, m = np.random.default_rng(seed), Mesh()
    free = lambda a, b: not any(a < d and b > c for c, d in clear)
    phone = False
    n = max(1, round(ln/every*.85))
    xs = [ln*i/n for i in range(n+1)]
    for i, x in enumerate(xs):
        if free(x-.05, x+.05):
            x = min(max(x, .035), ln-.035)
            m.join(P.box(.07, high-.004, .07, YELLOW, .008, (x, high/2, .036)))
            m.join(bolts([(x, y, .071) for y in (.12, .80, 1.10, 1.60, 1.86, high-.12) if y < high-.05], .010, .008))
    for a, b in zip(xs, xs[1:]):
        if not free(a, b):
            continue
        c, w = (a+b)/2, b-a-.075
        for h in (.95, 1.72):
            m.join(P.box(w, .05, .05, YELLOW, .006, (c, h, .026)))
        m.join(P.box(w, .80, .016, CAST, .003, (c, .52, .009))).join(screws(w-.06, .74, .017, .007).at(c, .52))
        if rng.random() < .5 and w > .5:
            m.join(louvre(w*.55, .30).at(c, .46, .017))
        for k in range(3):                                       # conduits, clipped to the wall
            y = 1.06+.05*k
            m.join(P.rod((a+.03, y, .03), (b-.03, y, .03), .012, (HOSE, STEEL, PIPERED)[k], 9))
        for u in (-w*.3, w*.3):
            m.join(P.box(.022, .15, .045, STEEL, .003, (c+u, 1.11, .0225)))
        for k, what in enumerate(rng.permutation(5)[:0 if flat else 2 if w > .7 else 1]):
            x, y = c+((k-.5)*w*.5 if w > .7 else 0), 1.43
            if what == 4 and phone:                              # one telephone is enough for a wall
                what = int(rng.integers(4))
            if what == 0:
                m.join(junction(.26, .30).at(x, y))
                m.join(P.rod((x, 1.16, .055), (x, y-.15, .055), .014, STEEL, 10))
            elif what == 1:
                m.join(gauges(1, .095, (int(rng.integers(40, 220)),)).at(x, y)).join(P.tube([(x, 1.11, .03), (x, y-.13, .03)], .010, COPPER, 9))
            elif what == 2:
                m.join(switches(3, 4, .06, int(rng.integers(99))).at(x, y)).join(P.rod((x, 1.16, .02), (x, y-.14, .02), .012, STEEL, 9))
            elif what == 3:                                      # riser between the two rails, with its valve
                m.join(P.rod((x, .965, .055), (x, 1.705, .055), .024, PIPEBLUE, 12))
                m.join(ring_end(.024).turned("x", -90).at(x, .975, .055)).join(ring_end(.024).turned("x", 90).at(x, 1.695, .055))
                m.join(valve(.024, .075, (RED, YELLOW)[int(rng.integers(2))]).turned("z", 90).at(x, y, .055))
            else:
                m.join(intercom().at(x, y-.02))
                phone = True
    return m


def dress(ship, x, side, y0, y1, z0, z1, seed=1, every=1.55, clear=(), flat=False):
    """wall_kit() on a side wall at x. side: 1 if the room is towards +x. clear: (y0, y1) stretches to leave alone."""
    if fine():
        at = (lambda y: y-y0) if side > 0 else (lambda y: y1-y)
        c = [tuple(sorted((at(a), at(b)))) for a, b in clear]
        ship.inside.join(wall_kit(y1-y0, z1-z0, seed, every, c, flat), chain(T(x, y0 if side > 0 else y1, z0), rot("z", 90*side), rot("x", 90)))


def dress_end(ship, y, side, x0, x1, z0, z1, seed=1, every=1.55, clear=()):
    """wall_kit() on an end wall at y. side: 1 if the room is towards +y. clear: (x0, x1) stretches to leave alone."""
    if fine():
        at = (lambda x: x-x0) if side < 0 else (lambda x: x1-x)
        c = [tuple(sorted((at(a), at(b)))) for a, b in clear]
        ship.inside.join(wall_kit(x1-x0, z1-z0, seed, every, c), chain(T(x0 if side < 0 else x1, y, z0), rot("z", 0 if side < 0 else 180), rot("x", 90)))


PARTS = {"reactor": ("#7E2A20", "Reactor"), "cooler": ("#35506A", "Cooler"), "shield": ("#8F8E88", "Shield"),
         "long_drive": ("#B8923A", "Long drive"), "air_plant": ("#C9C2AE", "Air plant"), "scanner": ("#5D6146", "Scanner"),
         "engines": ("#5A5752", "Engines"), "tanks": ("#A9A59A", "Tanks")}


def bay(ship, kind, pos, face=(0, -1, 0), size=1.0, number=""):
    """One of the eight ship parts in its frame, on a sledge that pulls out. pos: middle of the back foot line,
    face: the way it opens. About 0.9 x 0.7 x 1.1 m at size 1. Adds the switch point, drawer motion and solid."""
    w, d, h = .9, .62, 1.12
    f = np.asarray(face, float)
    turn = rot("z", math.degrees(math.atan2(f[0], -f[1])))      # drawn facing -Y
    c = T(*pos) @ turn
    grow = lambda m: scaled(m, size) if size != 1 else m
    m = Mesh()
    for sx in (-1, 1):
        for y in (-d+.03, -.03):
            m.join(P.box(.05, .05, h-.012, YELLOW, .006, (sx*(w/2-.025), y, h/2+.006)))
            m.join(P.box(.10, .09, .012, CAST, .002, (sx*(w/2-.045), y, .006)))
            if fine():
                m.join(bolts([(sx*(w/2-.078), y, .012)], .010, .009))
        m.join(P.box(.035, d-.1, .045, YELLOW, .006, (sx*(w/2-.025), -d/2, h-.025))).join(P.box(.022, d-.08, .05, STEEL, .003, (sx*(w/2-.062), -d/2, .11)))
    m.join(P.box(w-.1, .045, .045, YELLOW, .006, (0, -.03, .05))).join(P.box(w-.1, .045, .045, YELLOW, .006, (0, -d+.03, .05)))
    m.join(P.box(w-.1, .045, .045, YELLOW, .006, (0, -.03, h-.025)))
    if fine():                                                   # plug and hoses at the back
        m.join(P.box(w-.1, .008, h-.30, CAST, .002, (0, -.018, h/2)))
    ship.inside.join(grow(m), c)
    name = f"bay_{kind}{number}"
    p = ship.part(name, pos, where="inside")
    b = P.box(w-.15, d-.10, .03, CAST, .004, (0, -d/2-.01, .125))
    b.join(P.box(w-.15, .02, .11, YELLOW, .005, (0, -d+.02, .165)))
    top = P.box(w-.13, .06, .13, pal(PARTS[kind][0], .55, .2), .008, (0, -d+.05, h-.115))
    for s in (-1, 1):
        top.join(P.box(.03, .035, h-.27, CAST, .004, (s*(w/2-.085), -d+.05, h/2-.03)))
    if fine():
        top.join(front(gauges(2, .043, (150, 60))).at(-w*.22, -d+.02, h-.115)).join(front(switches(4, 1, .05, len(kind))).at(w*.13, -d+.02, h-.115))
        for k, q in enumerate(("lightgreen", "lightamber")):
            top.join(P.cyl(.013, .012, q, 14, bevel=.003).turned("x", 90).at(w*.32+.04*k, -d+.02, h-.115))
        for s in (-1, 1):
            b.join(front(grip(.16, .010, .04, RED)).at(s*(w/2-.20), -d+.010, .165))
        b.join(MACHINES[kind](), T(0, -d/2+.005, .14))
    else:
        b.join(P.box(w-.25, d-.2, h*.6, pal(PARTS[kind][0], .55, .2), .02, (0, -d/2, h*.46)))
    p.join(grow(b.join(top)), turn)
    w, d, h = w*size, d*size, h*size
    ship.moves(p, name, slide=.55*size, axis=tuple(turn[:3, 1]*-1))
    b = (c @ np.array([0, -d/2, h/2, 1]))[:3]
    ship.solid(b, (w, d, h) if abs(f[1]) > .5 else (d, w, h), kind="furniture")
    ship.term(name, (c @ np.array([0, -d-.02, h*.6, 1]))[:3], kind, face)
    ship.data["bays"].append({"name": name, "part": kind, "size": size})


def screen(ship, name, pos, w=.32, h=.24, tilt=20, yaw=0, frame=DARK):
    """Cockpit screen facing the pilot (-Y), tilted back. name: screen_course, screen_load, screen_systems,
    screen_flight or screen_radar."""
    m = chain(T(*pos), rot("z", yaw), rot("x", 90-tilt))
    b = P.box(w+.05, h+.05, .045, frame, .012, (0, 0, -.0255))
    if fine():                                                   # raised bezel, keys along the bottom, vents behind
        b.join(P.ring(P.rounded(w+.05, h+.05, .018), P.rounded(w, h, .004), -.004, .010, frame))
        for k in range(6):
            b.join(P.box(w*.09, .012, .006, CAST, .002, ((k-2.5)*w*.14, -h/2-.0125, .012)))
    ship.inside.join(b, m)
    p = ship.part(name, pos, where="inside")
    a, b = w/2, h/2
    q = Mesh().add([(-a, -b, 0), (a, -b, 0), (a, b, 0), (-a, b, 0)], [(0, 1, 2, 3)], "screen", [[(0, 0), (1, 0), (1, 1), (0, 1)]])
    p.join(q, chain(rot("z", yaw), rot("x", 90-tilt)))
    ship.screen(name, p, (w, h))


def stairs(ship, foot, rise, run, width=.8, along=(0, 1), rails=True, group=None, part=None):
    """Open stair up from foot, with its sloped solid. along: horizontal direction of climb."""
    n = max(3, round(rise/.2))
    turn = rot("z", math.degrees(math.atan2(-along[0], along[1])))
    (part or ship.inside).join(P.steps(rise, run, width, n, "grate", YELLOW, rails), T(*(np.subtract(foot, part.pivot) if part else foot)) @ turn)
    ln, a = math.hypot(run, rise), math.degrees(math.atan2(rise, run))
    c = np.asarray(foot, float)+(turn @ np.array([0, run/2, rise/2-.05, 1]))[:3]
    ship.solid(c, (width, ln+.1, .08), chain(turn, rot("x", a)), "ramp", group, "open")


def ladder(ship, name, foot, height, faces=(0, -1, 0), width=.42, part=None, mat=YELLOW, where=None):
    """Wall ladder with the points people climb between. faces: the side it is climbed from.
    The top landing point is half a metre past the ladder, away from the climber."""
    f = np.asarray(faces, float)
    turn = rot("z", math.degrees(math.atan2(f[0], -f[1])))
    (where or ship.inside).join(P.ladder(height+(.9 if fine() else 0), width, mat), T(*foot) @ turn)
    foot = np.asarray(foot, float)
    ship.ladder(name, foot+f*.45, foot-f*.5+(0, 0, height), faces)


# ------------------------------------------------------------------ checks shared by the three ships
def ron(name):
    """The few numbers a model must share with data/ships/<name>.ron."""
    import os
    import re
    with open(os.path.join(os.path.dirname(__file__), "..", "..", "..", "data", "ships", name+".ron")) as f:
        t = f.read()
    three = r"\(([-\d.]+), ([-\d.]+), ([-\d.]+)\)"
    def points(key):
        return [tuple(map(float, p)) for p in re.findall(three, re.search(key+r": \[(.*?)\]", t, re.S).group(1))]
    return {"size": tuple(map(float, re.search("size: "+three, t).groups())), "lift": points("nozzles"), "feet": points("feet")}


def matches_flight(ship):
    """Faults where the model and the flight data disagree by more than 5 cm, or 0.5% of the length."""
    d, r = ship.data, ron(ship.name)
    far, bad = max(.05, d["length"]*.005), []
    for what, mine, theirs in (("lift engines", [e["pos"] for e in d["engines"] if e["kind"] == "lift"], r["lift"]),
                               ("feet", [g["pos"] for g in d["gear"]], r["feet"])):
        if len(mine) != len(theirs):
            bad.append(f"{len(mine)} {what}, flight data has {len(theirs)}")
        for p in mine:
            if min(np.linalg.norm(np.subtract(p, q)) for q in theirs) > far:
                bad.append(f"{what}: nothing in the flight data near {p}")
    return bad
