"""Harrow's own parts, shared by the Pick, Drudge and Slow Lorry.

Every Harrow ship is a flat-sided wedge with outside ribs, sitting between two long side boxes
("runners"). The runners hold the lift engines and the legs, and their tops are railed walkways.
The feet slide straight up; their black undersides are the heat doors.
"""
import math
import numpy as np
from shipkit import Hull, T, chain, detail, fine, prims as P, rot
from shipkit import mats
from shipkit.mats import BLACK, BRASS, COPPER, DARK, GREY, RED, STEEL, pal
from shipkit.mesh import Mesh
from shipkit.paint import periodic_noise, rgb

YEL, GRY, BLK = "#C08F2E", "#8F8E88", "#1C1A18"
YELLOW, PLATE, SOOT = pal(YEL, .55), pal(GRY, .55, .2), pal(BLK, .82)
DULL, LAG, PIPERED = pal("#8A6A28", .65), pal("#B9B3A4", .9), pal("#7E2A20", .5)
PIPEBLUE, OLIVE, CREAM = pal("#35506A", .5), pal("#5D6146", .7), pal("#CFC6AE", .7)
WARM = "#FFC98A"
# Harrow's surfaces: colour, roughness, metal, tile size in metres, pattern
mats.TILE.setdefault("harrow_wall", ("#5B4032", .70, .2, 1.6, "plates"))
mats.TILE.setdefault("harrow_grey", ("#77756F", .62, .3, 1.6, "plates"))
mats.TILE.setdefault("harrow_yellow", (YEL, .58, .1, 2.0, "plates"))
WALL, GREYWALL, YPLATE = "harrow_wall", "harrow_grey", "harrow_yellow"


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


def hoop(hull, s, q0, q1, w=.14, d=.1, mat=YELLOW):
    """Outside rib round the hull from q0 to q1. Stands 4 mm above a strake of the same depth, so they never flicker."""
    d += .004
    qs = [q0]+[q for q in hull.corners() if q0+1e-4 < q < q1-1e-4]+[q1]
    v = [hull.point(s+e*w/2, q, o) for q in qs for e, o in ((-1, -.03), (-1, d), (1, d), (1, -.03))]
    f = [(4*i+k, 4*i+4+k, 4*i+4+(k+1) % 4, 4*i+(k+1) % 4) for i in range(len(qs)-1) for k in range(3)]
    e = 4*(len(qs)-1)
    return _out(Mesh().add(v, f+[(0, 1, 2, 3), (e+3, e+2, e+1, e)], mat))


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
def rust(reg, a0, b0, a1, b1, amount=.3, color="#5E3218", seed=0, blob=.8, run=0):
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
    A.col[s] += (rgb(color)-A.col[s])*m[..., None]*.7
    A.rough[s] += (.86-A.rough[s])*m


def drips(reg, pts, length=.5, port=False, color="#4E2A16", alpha=.35):
    """Rust runs below bolts and hinges. pts are (a, b); length in b units, downhill."""
    rng = reg.at.rng
    for a, b in pts:
        ln = length*float(rng.uniform(.35, 1))*(1 if port else -1)
        for t in (1, .6, .3):
            reg.line([(a, b), (a, b+ln*t)], 1.5+2.5*(1-t), color, alpha=alpha*.45)


def hazard(reg, a0, b0, a1, b1, pitch=.25, colors=(YEL, BLK)):
    """Diagonal warning stripes."""
    reg.rect(a0, b0, a1, b1, colors[0])
    kb = (b1-b0)
    ratio = (reg.h/(reg.b[1]-reg.b[0]))/(reg.w/(reg.a[1]-reg.a[0]))
    lean = kb*ratio
    a = a0-lean
    while a < a1:
        p = [(a, b0), (a+pitch/2, b0), (a+pitch/2+lean, b1), (a+lean, b1)]
        q = [(min(a1, max(a0, x)), y) for x, y in p]
        if a >= a0 and a+pitch/2+lean <= a1:
            reg.poly(q, colors[1])
        a += pitch


def paint_hull(reg, hull, ribs, name="HARROW", number="", at=None, size=90, grey=(), roof=ROOF, seed=3, heat_nose=None):
    """The standard Harrow scheme: black heat plates below, bolted yellow above, some grey replacements.
    ribs: s of the outside ribs (panels end there). at: s of the maker's name. grey: (s0, s1, face, t0, t1).
    heat_nose: s ahead of which everything is black."""
    s0, s1 = hull.s0, hull.s1
    rng = np.random.default_rng(seed)
    reg.fill(YEL, rough=.55)
    edges = sorted({s0, s1, *ribs})
    faces = range(len(hull.d)-1)
    for port in (False, True):
        low = [hull.face(0, 0, port), hull.face(1, 1, port)]
        bands = [hull.face(f, t, port) for f in faces if f >= 2 for t in ((0, .5) if f == 2 else (0,))]+[.5]
        reg.panels(edges, sorted(bands), tone=.05, rivet=True, skip=.05, wide_px=2.2)
        for a, b, f, t0, t1 in grey:
            q0, q1 = sorted((hull.face(f, t0, port), hull.face(f, t1, port)))
            reg.rect(a, q0, b, q1, GRY, rough=.5, metal=.25)
            for e in edges:
                if a <= e <= b:
                    reg.seam([(e, q0), (e, q1)], 2)
            reg.seam([(a, q0), (b, q0)], 2)
            reg.seam([(a, q1), (b, q1)], 2)
        q0, q1 = sorted((hull.face(2, 0, port), .5))
        rust(reg, s0, q0, s1, q1, .13, "#6B4420", seed+port, 1.6)
        rust(reg, s0, q0, s1, q1, .05, "#472312", seed+4+port, .5, run=1 if not port else -1)
        for e in edges[1:-1]:
            pts = [(e+float(rng.uniform(-.12, .12)), hull.face(f, t, port)) for f in faces if f >= 2 for t in rng.uniform(.2, 1, 2)]
            drips(reg, pts, .035, port)
        reg.chips(s0, q0, s1, q1, int((s1-s0)*9), "#4A4642", 2.2)
        reg.chips(s0, q0, s1, q1, int((s1-s0)*4), "#8C867B", 1.6)
        reg.tiles(s0, min(low), s1, max(low), 44, BLK, .05)
        rust(reg, s0, min(low), s1, max(low), .10, "#3A332C", seed+9, 2)
        if at is not None:
            reg.text(name, at, hull.face(2, .74, port), size, "#1B1917", turn=port, tracking=size*.16)
        if number:
            reg.text(number, s0+(s1-s0)*.06, hull.face(2, .8, port), size*.45, "#E8E2D2", turn=port, tracking=size*.05)
    if heat_nose is not None:
        reg.tiles(heat_nose, 0, s1, 1, 40, "#2A2826", .06)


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
                m.join(P.cyl(w*.24, .012, BLACK, 10).turned("x", 90*s).at(0, -s*(h/2-.004), holes*(k+.5)))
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
                m.join(P.rod((p[0]*h, p[1]*h, z0), (q[0]*h, q[1]*h, z1), bar*.42, mat, 5))
                if square and fine():
                    m.join(P.rod((p[0]*h, p[1]*h, z0), (q[0]*h, q[1]*h, z0), bar*.42, mat, 5))
    return m.moved(P.between(a, b))


def ribs_on(hull, s0, s1, face, port, rows=4, t0=.1, t1=.9, h=.12, d=.06, mat=YELLOW, gap=.18):
    """Pressed stiffening bars lying along one panel."""
    m = Mesh()
    if detail() > 1:
        return m
    for k in range(rows):
        q = hull.face(face, t0+(t1-t0)*(k+.5)/rows, port)
        m.join(strake(hull, s0+gap, s1-gap, q, h, d, mat, 50))
    return m


def leg(ship, name, x, y, z, ground, pad=.6, strut=.2, stages=2, mat=YELLOW):
    """Foot that slides straight up until its black underside closes the hole in a runner's floor at height z.
    Hangs from (x, y, z). stages=2 telescopes, for legs longer than the runner is deep."""
    drop = z-ground                                             # how far the pad travels
    each = drop/stages
    if stages == 2:
        a = ship.part(name, (x, y, z))
        a.join(P.box(strut*1.9, strut*1.9, each+.3, mat, .02, (0, 0, -each/2+.145)))
        a.join(P.box(strut*2.3, strut*2.3, .14, "darkmetal", .015, (0, 0, -each+.05)))
        ship.moves(a, "gear", slide=-each, axis="z", start=.1, end=.9, rest=1)
        # The foot is a child, so its own travel is on top of the sleeve's.
        f = ship.part(name+"_foot", (x, y, z), parent=name)
    else:
        f = ship.part(name, (x, y, z))
    ship.moves(f, "gear", slide=.04-each, axis="z", start=.1, end=.9, rest=1)   # 4 cm proud: covers the sleeve
    top = -each+.25 if stages == 2 else .3
    f.join(P.box(strut*1.4, strut*1.4, top+drop-.12, pal("#77756F", .45, .7), .015, (0, 0, (top-drop+.12)/2)))
    if fine():
        for k in range(int((drop-each)/(strut*1.75))):
            for s in (-1, 1):
                f.join(P.cyl(strut*.3, .012, BLACK, 10).turned("x", -90*s).at(0, s*(strut*.7-.002), -drop+strut*(2.25+1.75*k)))
        for s in (-1, 1):
            f.join(P.tube([(s*strut*.95, strut*.6, top-.1), (s*strut*.95, strut*.6, -drop+.3)], strut*.14, STEEL, 8))
    eight = [(pad*math.cos(math.radians(22.5+45*k)), pad*math.sin(math.radians(22.5+45*k))) for k in range(8)]
    f.join(P.slab(eight, -drop, -drop+pad*.13, SOOT))
    f.join(P.slab([(a*.9, b*.9) for a, b in eight], -drop+pad*.13, -drop+pad*.2, mat))
    f.join(P.cyl(pad*.42, pad*.22, "darkmetal", 12, r2=strut*.95).at(z=-drop+pad*.2))
    if detail() < 2:
        for k in range(4):
            f.join(P.slab([(strut*.6, 0), (pad*.8, 0), (strut*.7, pad*.45)], -.02, .02, mat).turned("x", 90)
                   .turned("z", 90*k+45).at(z=-drop+pad*.2))
    ship.foot(name, (x, y, ground))


def lift_engine(ship, i, x, y, z, r, cover=True, thrust=1.0):
    """Lift rocket in a runner: a bell in a dark well, mouth at height z, with two sliding heat doors under it.
    Leave a square hole of side lift_hole(r) in the runner's floor."""
    w, h = lift_hole(r), r*1.7
    o = ship.outside
    c = T(x, y, z)
    v = [(a*w/2, b*w/2, k) for k in (0, h) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    o.join(Mesh().add(v, [(k, (k+1) % 4, 4+(k+1) % 4, 4+k)[::-1] for k in range(4)]+[(4, 5, 6, 7)[::-1]], SOOT), c)
    o.join(P.bell(r, r*1.15, hoops=3, n=28), T(x, y, z+.06))
    if detail() < 2:
        for a in range(4):
            o.join(P.rod((r*.5, 0, r*1.35), (w/2, 0, r*1.6), r*.06, STEEL).turned("z", 90*a+45), c)
        o.join(P.ring([(a*(w/2+.09), b*(w/2+.09)) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))],
                      [(a*w/2, b*w/2) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))], -.025, .02, YELLOW), c)
    name = f"engine_lift_{i}"
    ship.engine(name, (x, y, z), (0, 0, -1), r, "lift", thrust, bay="lift" if cover else None)
    if cover:
        for s in (-1, 1):                                        # leaves part along the ship, just under the floor
            p = ship.part(f"panel_lift_{i}_{'f' if s > 0 else 'a'}", (x, y+s*w/4, z-.055))
            p.join(P.box(w+.06, w/2, .05, "tile", .008))
            if fine():
                p.join(P.box(w*.8, .06, .03, DULL, 0, (0, -s*w*.2, -.03)))
            ship.moves(p, "lift", slide=s*w*.52, axis="y")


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


def walkway(ship, pts, z, side=1, posts=1.5, h=1.0, mat=YELLOW):
    """Handrail with a knee bar round the outer edge of a runner. pts: (x, y) corners."""
    m = Mesh()
    if detail() > 1:
        return
    for k in ((h, h*.5) if fine() else (h,)):
        m.join(P.tube([(x*side, y, z+k) for x, y in pts], .022, mat, 6))
    for k, ((ax, ay), (bx, by)) in enumerate(zip(pts, pts[1:])):
        n = max(1, round(math.hypot(bx-ax, by-ay)/posts))
        for i in range(1 if k else 0, n+1):                    # corners have one post, not two
            t = i/n
            x, y = ax+(bx-ax)*t, ay+(by-ay)*t
            m.join(P.rod((x*side, y, z), (x*side, y, z+h), .02, mat, 6))
        if fine():
            m.join(P.box(max(.02, abs(bx-ax)), max(.02, abs(by-ay)), .1, mat, 0, (side*(ax+bx)/2, (ay+by)/2, z+.06)))
    ship.outside.join(m)


def light_bar(n=4, w=.34, h=.16, gap=.1):
    """Row of work lamps facing +Y, standing on z = 0, centred."""
    m = P.box(n*(w+gap), .08, .06, DARK, .01, (0, 0, .05))
    for i in range(n):
        x = (i-(n-1)/2)*(w+gap)
        m.join(P.box(w, .16, h, DARK, .015, (x, .02, .09+h/2)))
        m.join(P.box(w*.88, .02, h*.76, "light", 0, (x, .108, .09+h/2)))
    return m


def main_engine(ship, i, x, y, z, r, length=None, thrust=1.0):
    """Main rocket with its thrust frame, mouth at y, firing aft."""
    ln = length or r*1.7
    ship.outside.join(P.bell(r, ln, hoops=6), chain(T(x, y, z), rot("x", -90)))
    ship.engine(f"engine_main_{i}", (x, y, z), (0, -1, 0), r, thrust=thrust)


def small_thrusters(ship, hull, places, r=.07, pitch=.2):
    """Blocks of small thrusters on the skin. places: (s, q). Numbers carry on if called again for another hull."""
    n = sum(e["kind"] == "small" for e in ship.data["engines"])
    for k, (s, q) in enumerate(places, n):
        if detail() < 2:
            ship.outside.join(P.thruster_block(2, 2, pitch, r), hull.on(s, q))
        m = hull.on(s, q)
        ship.engine(f"engine_small_{k+1}", m[:3, 3], m[:3, 2], r*2, "small")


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
    """Harrow bulkhead door: yellow frame, dished steel leaf with a handwheel, sliding into the wall."""
    turn = rot("z", 90) if along_y else np.eye(4)
    ship.inside.join(P.door_frame(w, h, GAP+.1, YELLOW, .1), T(*c) @ turn)
    leaf = ship.part(name, c, where="inside")
    m = P.box(w-.01, .05, h-.01, "harrow_grey", .01, (0, 0, h/2))
    for s in (-1, 1):
        m.join(P.box(w*.8, .012, .09, stripe, 0, (0, s*.029, h*.62)))
        m.join(P.box(w*.8, .012, .05, DARK, 0, (0, s*.029, h*.2)))
        if fine():
            m.join(handwheel(.13, RED).moved(np.diag([1, 1, .2, 1])).turned("x", -90*s).at(0, s*.026, h*.47))   # flat, so it clears the wall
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


def dress(ship, x, side, y0, y1, z0, z1, seed=1, every=1.3, clear=()):
    """Fill a bare side wall: yellow uprights and cross rails, cable runs, junction boxes, dials and tags.
    x: the wall. side: 1 if the room is towards +x. clear: (y0, y1) stretches to leave alone."""
    if not fine():
        return
    rng, m = np.random.default_rng(seed), ship.inside
    wall = chain(T(x, 0, 0), rot("z", 90*side), rot("x", 90))    # +Z into the room, +Y up, X along the wall
    free = lambda a, b: not any(a < d and b > c for c, d in clear)
    n = max(1, round((y1-y0)/every))
    ys = [y0+(y1-y0)*i/n for i in range(n+1)]
    for y in ys:
        if free(y-.05, y+.05):
            m.join(P.box(.07, .07, z1-z0, YELLOW, .008, (x+side*.036, y, (z0+z1)/2)))
    for a, b in zip(ys, ys[1:]):
        if not free(a, b):
            continue
        c, w = (a+b)/2, b-a-.09
        for h in (.95, 1.72):
            m.join(P.box(.05, w, .05, YELLOW, .006, (x+side*.026, c, z0+h)))
        m.join(P.box(.02, w, .8, GREYWALL, 0, (x+side*.011, c, z0+.52)))
        for k in range(3):                                       # conduit behind the rails, bending at random
            u = z0+1.08+.055*k
            m.join(P.rod((x+side*.03, a+.04, u), (x+side*.03, b-.04, u), .014, (BLACK, STEEL, PIPERED)[k], 6))
        def fix(what, along, up):
            m.join(what, chain(T(0, c+along, z0+up), wall))
        pick, h = rng.permutation(5)[:2], 1.42
        for k, what in enumerate(pick):
            u = (k-.5)*w*.5
            if what == 0:
                fix(P.box(.3, .34, .14, GREYWALL, .012, (0, 0, .07)).join(P.box(.18, .05, .01, YELLOW, 0, (0, .08, .145))), u, h)
                m.join(P.rod((x+side*.05, c+u, z0+h-.17), (x+side*.05, c+u, z0+1.1), .016, STEEL, 6))
            elif what == 1:
                fix(gauges(1, .1, (int(rng.integers(20, 300)),)), u, h)
            elif what == 2:
                fix(switches(3, 4, .06, int(rng.integers(99))), u, h)
            elif what == 3:
                fix(handwheel(.12, (RED, YELLOW)[int(rng.integers(2))]), u, h)
                m.join(P.rod((x+side*.03, c+u, z0+1.1), (x+side*.03, c+u, z0+1.68), .03, PIPEBLUE, 8))
            else:
                fix(P.box(.22, .28, .008, CREAM, 0, (0, 0, .01)), u, h)
        if rng.random() < .5:
            for k in range(5):
                m.join(P.box(.03, w*.5, .02, BLACK, 0, (x+side*.022, c, z0+.35+.06*k)))


def handwheel(r=.18, mat=RED, spokes=5):
    """Valve wheel standing on z = 0, axis +Z."""
    k = 20
    ring = [(r*math.cos(2*math.pi*i/k), r*math.sin(2*math.pi*i/k), .07) for i in range(k+1)]
    m = P.tube(ring, r*.09, mat, 6)
    for i in range(spokes):
        t = 2*math.pi*i/spokes
        m.join(P.rod((0, 0, .06), (r*math.cos(t), r*math.sin(t), .07), r*.055, mat, 5))
    m.join(P.cyl(r*.13, .1, "darkmetal", 8))
    return m


def pipe(points, r, mat, clamps=1.2, flange=True, corner=None):
    """Pipe with steel clamps, and flanges at both ends."""
    m = P.tube(points, r, mat, 12, corner if corner is not None else r*2.5)
    if not fine():
        return m
    for a, b in zip(points, points[1:]):
        ln = float(np.linalg.norm(np.subtract(b, a)))
        f = P.between(a, b)
        for i in range(max(0, int(ln/clamps))):
            m.join(P.lathe([(r, -.02), (r*1.12+.004, -.015), (r*1.12+.004, .015), (r, .02)], "darkmetal", 12), f @ T(0, 0, clamps*(i+.5)))
        if flange and ln > r*8:
            for z in (r*3, ln-r*3):
                m.join(P.cyl(r*1.5, r*.35, "darkmetal", 12), f @ T(0, 0, z))
    return m


def pipes(ship, x, z, y0, y1, side, spec=None):
    """A bank of pipes along a wall at x (side = which way the wall faces: 1 if the room is towards +x).
    spec: (height above z, radius, material)."""
    spec = spec or [(.0, .05, LAG), (.17, .06, YELLOW), (.36, .08, PIPEBLUE), (1.15, .035, STEEL), (1.3, .06, PIPERED), (1.46, .03, STEEL)]
    for dz, r, mat in spec:
        ship.inside.join(pipe([(x+side*(r+.05), y0, z+dz), (x+side*(r+.05), y1, z+dz)], r, mat))
    if fine():
        n = max(1, int((y1-y0)/2.6))
        for i in range(n):
            dz, r, _ = spec[(i*2+1) % len(spec)]
            y = y0+(y1-y0)*(i+.5)/n
            ship.inside.join(handwheel(.13+.03*(i % 2), RED if i % 2 else YELLOW).turned("y", 90*side).at(x+side*(2*r+.05), y, z+dz))


def gauges(n=3, r=.09, needles=(30, 200, 110)):
    """Plate of round dials on z = 0 facing +Z, in a row along X."""
    m = P.box(n*r*2.5+.06, r*3.4, .02, "harrow_grey", .005, (0, 0, .01))
    for i in range(n):
        x = (i-(n-1)/2)*r*2.5
        m.join(P.lathe([(r, .02), (r, .055), (r*.88, .06), (r*.86, .04)], BRASS, 20).at(x))
        m.join(P.cyl(r*.86, .02, CREAM, 20).at(x, 0, .022))
        t = math.radians(needles[i % len(needles)])
        m.join(P.rod((x, 0, .045), (x+r*.7*math.cos(t), r*.7*math.sin(t), .045), .005, BLACK, 4))
    return m


def switches(cols, rows, pitch=.07, seed=1):
    """Panel of toggles and small lamps on z = 0 facing +Z."""
    rng = np.random.default_rng(seed)
    m = P.box(cols*pitch+.06, rows*pitch+.06, .025, DARK, .006, (0, 0, .0125))
    for i in range(cols):
        for j in range(rows):
            x, y, k = (i-(cols-1)/2)*pitch, (j-(rows-1)/2)*pitch, rng.random()
            if k < .22:
                m.join(P.cyl(.010, .012, ("lightamber", "lightgreen", "lightred")[int(rng.integers(3))], 6).at(x, y, .024))
            elif k < .4:
                m.join(P.cyl(.018, .02, (RED, CREAM)[int(rng.integers(2))], 8).at(x, y, .024))
            else:
                m.join(P.rod((x, y, .024), (x, y+(.012 if k > .7 else -.012), .055), .005, STEEL, 5))
    return m


def bulb(ship, name, pos, energy=1.0, reach=6.0):
    """Caged warm bulb hanging from a ceiling at pos, with its light."""
    m = P.cyl(.06, .05, "darkmetal", 10).at(z=-.05)
    m.join(P.lathe([(0, -.17), (.035, -.155), (.042, -.1), (.03, -.05)], "lightwarm", 10))
    if fine():
        for k in range(4):
            c, s = math.cos(math.pi*k/2+.4), math.sin(math.pi*k/2+.4)
            m.join(P.tube([(.058*c, .058*s, -.04), (.062*c, .062*s, -.15), (0, 0, -.20)], .005, "darkmetal", 4))
    ship.inside.join(m.at(*pos))
    ship.lamp(name, (pos[0], pos[1], pos[2]-.24), WARM, energy, reach)


def hose_coil(r=.26, mat=BLACK, turns=4):
    """Hose hung on a peg, on a wall at z = 0 facing +Z."""
    k = 18*turns
    p = [(r*(1+.05*math.sin(i*.9))*math.cos(2*math.pi*i/18), r*1.25*math.sin(2*math.pi*i/18), .05+.035*(i/18)) for i in range(k+1)]
    return P.tube(p, .018, mat, 6).join(P.cyl(.03, .26, STEEL, 8).at(0, r*1.2, 0))


def toolbox():
    return P.box(.5, .24, .22, RED, .02, (0, 0, .11)).join(P.handle(.2, STEEL).at(0, 0, .22))


def locker(w=.6, d=.45, h=1.9, mat=OLIVE):
    """Steel locker standing on the origin, back towards +Y."""
    m = P.box(w, d, h, mat, .012, (0, 0, h/2))
    m.join(P.box(w*.92, .012, h*.94, mat, .004, (0, -d/2-.005, h/2)))
    for k in range(4):
        m.join(P.box(w*.5, .008, .015, BLACK, 0, (0, -d/2-.012, h*.82+k*.035)))
    return m.join(P.box(.03, .04, .14, STEEL, .005, (w*.36, -d/2-.03, h*.5)))


def bunk(length=1.95, w=.75, curtain=OLIVE):
    """Bunk along Y, standing on the origin, open towards -X."""
    m = P.box(w, length, .06, YELLOW, .01, (0, 0, .32))
    m.join(P.box(w-.06, length-.08, .13, "cloth", .04, (0, 0, .41)))
    m.join(P.box(w-.16, .36, .1, CREAM, .04, (0, length/2-.26, .52)))
    m.join(P.box(w-.04, length*.55, .035, pal("#7A3B2A", .95), .015, (0, -length*.18, .485)))
    m.join(P.box(.04, length*.4, .12, YELLOW, .01, (-w/2, -length*.2, .42)))
    return m


PARTS = {"reactor": ("#7E2A20", "Reactor"), "cooler": ("#35506A", "Cooler"), "shield": ("#8F8E88", "Shield"),
         "long_drive": ("#B8923A", "Long drive"), "air_plant": ("#C9C2AE", "Air plant"), "scanner": ("#5D6146", "Scanner"),
         "engines": ("#5A5752", "Engines"), "tanks": ("#A9A59A", "Tanks")}


def bay(ship, kind, pos, face=(0, -1, 0), size=1.0, number=""):
    """One of the eight ship parts in its frame, with a drawer that pulls out. pos: middle of the back foot line,
    face: the way it opens. About 0.9 x 0.7 x 1.1 m at size 1. Adds the switch point, drawer motion and solid."""
    w, d, h = .9*size, .62*size, 1.12*size
    f = np.asarray(face, float)
    turn = rot("z", math.degrees(math.atan2(f[0], -f[1])))      # drawn facing -Y
    c = T(*pos) @ turn
    m = Mesh()
    for sx in (-1, 1):
        for y in (-d+.03, -.03):
            m.join(P.box(.05, .05, h, YELLOW, .006, (sx*(w/2-.025), y, h/2)))
    for z in (.05, h-.025):
        for y in (-d+.03, -.03):
            m.join(P.box(w, .045, .045, YELLOW, .006, (0, y, z)))
    ship.inside.join(m, c)
    name = f"bay_{kind}{number}"
    p = ship.part(name, pos, where="inside")
    body, col = Mesh(), pal(PARTS[kind][0], .55, .2)
    body.join(P.box(w-.13, d-.1, h-.16, col, .025, (0, -d/2, h/2)))
    front = -d+.045
    if kind in ("reactor", "tanks", "air_plant"):
        body.join(P.cyl(w*.3, h*.72, "bare" if kind != "reactor" else col, 20, bevel=.03).at(0, -d*.62, h*.12))
        for z in (.25, .6):
            body.join(P.lathe([(w*.3, 0), (w*.33, .01), (w*.33, .05), (w*.3, .06)], "darkmetal", 20).at(0, -d*.62, h*z))
    elif kind == "cooler":
        for k in range(9):
            body.join(P.box(w-.22, .03, .02, STEEL, 0, (0, front-.012, h*(.2+.065*k))))
    elif kind in ("engines", "long_drive"):
        for s in (-1, 1):
            body.join(P.cyl(w*.13, h*.6, COPPER if kind == "long_drive" else "bare", 14).at(s*w*.2, -d*.78, h*.14))
    else:
        for k in range(4):
            body.join(P.box(w-.26, .03, .12*size, DARK, .01, (0, front-.012, h*(.2+.15*k))))
    body.join(gauges(2, .06*size).turned("x", 90).at(-w*.12, front-.03, h*.82))
    body.join(P.box(.09, .02, .06, "lightgreen", 0, (w*.27, front-.02, h*.82)))
    for s in (-1, 1):
        body.join(P.handle(.2, RED).turned("y", 90).turned("x", 90).at(s*(w/2-.1), front-.01, h*.42))
    p.join(body, turn)
    ship.moves(p, name, slide=.55*size, axis=tuple(turn[:3, 1]*-1))
    b = (c @ np.array([0, -d/2, h/2, 1]))[:3]
    ship.solid(b, (w, d, h) if abs(f[1]) > .5 else (d, w, h), kind="furniture")
    ship.term(name, (c @ np.array([0, -d-.02, h*.6, 1]))[:3], kind, face)
    ship.data["bays"].append({"name": name, "part": kind, "size": size})


def screen(ship, name, pos, w=.32, h=.24, tilt=20, yaw=0, frame=DARK):
    """Cockpit screen facing the pilot (-Y), tilted back. name: screen_course, screen_load, screen_systems,
    screen_flight or screen_radar."""
    m = chain(T(*pos), rot("z", yaw), rot("x", 90-tilt))
    ship.inside.join(P.box(w+.05, h+.05, .05, frame, .012, (0, 0, -.028)), m)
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
