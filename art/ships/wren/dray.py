"""Parts the Wren and Gannet share, so both read as Dray & Sons: paint, cab, wings, windows, furniture.

Build axes: +X starboard, +Y nose, +Z up. Meshes come back in ship coordinates unless a comment says otherwise.
"""
import math
import numpy as np
from shipkit import Mesh, T, chain, detail, fine, prims, rot
from shipkit import fittings as F, parts as K, rooms
from shipkit.loft import pchip
from shipkit.mats import BLACK, BRASS, COPPER, DARK, GREEN, GREY, ORANGE, RED, STEEL, WHITE, YELLOW, pal

IVORY, FOREST, TILEGREY, OLIVE = "#E4DDD2", "#1F4A38", "#6B655E", "#7C7F45"
FOREST_CUT = "paint:"+FOREST
CABINET, WORKTOP, LINEN = pal("#DAD7CF", .45), pal("#4A4845", .3), pal("#CFC7B4", .9)
BLUE, RUSSET, MEDBLUE = pal("#4C5E7C", .9), pal("#6B3B26", .6), pal("#3F6EA3", .5)
SHEET, SHADOW, INK, GOLD = pal("#E2DED3", .92), pal("#6E6A62", .8), pal("#2A2927", .5), pal("#B8923A", .5)
SOIL, LEAF, LEAF2, CLAY = pal("#3A2B20", .95), pal("#4C6B3C", .7), pal("#5E7E48", .7), pal("#9A4A2C", .8)


LEAN = False


def lean(on=True):
    """A big ship holds hundreds of these things: build them with fewer facets and without their smallest screws."""
    global LEAN
    LEAN = on


def _wire(points, r, mat):
    """Thin bar or cable through points with four or five smooth-shaded sides."""
    p, n = [np.asarray(q, float) for q in points], 4 if r < .012 else 5
    v, up = [], None
    for i, c in enumerate(p):
        d = p[min(i+1, len(p)-1)]-p[max(i-1, 0)]
        d = d/np.linalg.norm(d)
        up = np.cross(d, (0, 0, 1) if abs(d[2]) < .9 else (1, 0, 0)) if up is None else up-d*np.dot(up, d)
        up = up/np.linalg.norm(up)
        w = np.cross(d, up)
        v += [c+r*(math.cos(t)*up+math.sin(t)*w) for t in np.arange(n)*2*math.pi/n+math.pi/4]
    e = (len(p)-1)*n
    m = Mesh().add(v, [(i+k, i+(k+1) % n, i+n+(k+1) % n, i+n+k) for i in range(0, e, n) for k in range(n)], mat, smooth=True)
    m.f += [(tuple(range(n))[::-1], mat, False, None), (tuple(range(e, e+n)), mat, False, None)]
    return m


class _Shapes:
    """The kit's basic shapes. On a lean ship small round things get fewer sides and small boxes no bevel."""
    def __getattr__(self, k):
        return getattr(prims, k)

    @staticmethod
    def _sides(n, r):
        return n if not (LEAN and fine()) else min(n, 4 if r < .012 else 5 if r < .035 else 7 if r < .09 else n)

    def box(self, sx, sy, sz, mat, bevel=0.0, at=(0, 0, 0)):
        d = sorted((sx, sy, sz))
        return prims.box(sx, sy, sz, mat, 0 if LEAN and (d[0] < .05 or d[2] < .35) else bevel, at)

    def lathe(self, profile, mat, n=24, *a, **k):
        return prims.lathe(profile, mat, self._sides(n, max(q for q, _ in profile)), *a, **k)

    def cyl(self, r, h, mat, n=16, r2=None, bevel=0.0):
        return prims.cyl(r, h, mat, self._sides(n, max(r, r2 or 0)), r2, 0 if LEAN and r < .12 else bevel)

    def rod(self, a, b, r, mat, n=8):
        if LEAN and fine() and r < .026:
            return _wire([a, b], r, mat)
        return prims.rod(a, b, r, mat, self._sides(n, r))

    def tube(self, points, r, mat, n=8, corner=0.0):
        if LEAN and fine() and not corner and r < .026:
            return _wire(points, r, mat)
        if not (LEAN and fine() and corner and r < .09):
            return prims.tube(points, r, mat, self._sides(n, r), corner)
        p, out = [np.asarray(q, float) for q in points], []            # corners cut once instead of rounded
        for k, q in enumerate(p):
            if k in (0, len(p)-1):
                out.append(q)
                continue
            for e in (p[k-1], p[k+1]):
                ln = np.linalg.norm(e-q)
                out.append(q+(e-q)/ln*min(corner*.6, ln*.45))
        return _wire(out, r, mat) if r < .026 else prims.tube(out, r, mat, self._sides(n, r))

    def strip_light(self, length, width=.12, mat="light"):
        if not LEAN:
            return prims.strip_light(length, width, mat)
        return self.box(width+.05, length+.05, .04, GREY, 0, (0, 0, -.02)).join(_flat(width, length, mat).turned("x", 180).at(0, 0, -.044))


P = _Shapes()


def few(n, k):
    return k if LEAN else n


def pad(sx, sy, sz, mat, r=.04, crown=0.0, sag=0.0, k=2, mid=3):
    return F.pad(sx, sy, sz, mat, r, crown, sag, few(k, 1), few(mid, 3 if crown or sag else 2))


def trim_unseen(m, floors, eyes=(.75, 2.0), reach=.3):
    """Drop faces nobody can see. A face stays if some line from it runs through open room, past the height of someone's eyes on one of the
    `floors`, to the front of another face. Backs against walls, undersides of low furniture and tops of high cupboards have no such line."""
    import bpy  # noqa: F401  (makes mathutils importable)
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
    from mathutils.geometry import normal
    corners = [Vector(p) for p in m.v]
    cast = BVHTree.FromPolygons(m.v, [f[0] for f in m.f]).ray_cast
    fan = [(math.cos(a), math.sin(a)*math.cos(b), math.sin(a)*math.sin(b)) for a, k, o in ((0, 1, 0), (.65, 5, 0), (1.15, 8, .3), (1.42, 8, 0)) for b in np.arange(k)*math.tau/k+o]
    bands = [(z+eyes[0], z+eyes[1]) for z in floors]

    def seen(q):
        n = normal(q)
        if n.length < .5:
            return False
        c = sum(q, Vector())/len(q)
        long = max((q[k]-q[k-1]).length for k in range(len(q)))
        spots = [c]
        if long > .05:
            rim = [c+(p-c)*.94 for p in q]
            spots += rim
            if long > .4:
                k = min(5, 1+int(long/.4))
                spots += [rim[i-1].lerp(rim[i], j/k) for i in range(len(q)) for j in range(1, k)]
        off = n*.0008
        spots = [p+off for p in spots]
        e = n.orthogonal().normalized()
        t = n.cross(e)
        for x, y, z in fan:
            d = n*x+e*y+t*z
            up = d.z
            for p in spots:
                a = p.z+reach*up
                for lo, hi in bands:
                    if a < hi if up > 0 else a > lo:
                        break
                else:
                    continue
                hit, face, _, far = cast(p, d)
                if hit is None or far < reach or face.dot(d) >= 0:
                    continue
                b = p.z+far*up
                if any(min(a, b) < hi and max(a, b) > lo for lo, hi in bands):
                    return True
        return False
    keep = []
    for f in m.f:
        q = [corners[k] for k in f[0]]
        if seen(q):
            keep.append(f)
        elif max((p-q[0]).length for p in q) > 1.5 and seen(q[::-1]):    # a wall wound the wrong way round
            keep.append((f[0][::-1], f[1], f[2], f[3][::-1] if f[3] else None))
    m.f = keep
    return m


def handle(length=.25, mat=YELLOW, r=.014, stand=.05):
    """Grab handle along X with a foot at each end, standing out along +Z."""
    if not LEAN:
        return F.handle(length, mat, r, stand)
    h, c = length/2, min(.018, stand*.45)
    if length < .3:
        return _wire([(-h, 0, 0), (-h+c*.6, 0, stand), (h-c*.6, 0, stand), (h, 0, 0)], r*1.1, mat)
    m = P.tube([(-h, 0, 0), (-h, 0, stand-c), (-h+c, 0, stand), (h-c, 0, stand), (h, 0, stand-c), (h, 0, 0)], r, mat, 6)
    for x in (-h, h):
        m.join(P.box(r*4, r*3.4, .008, mat, 0, (x, 0, .004)))
    return m


def drawer(w, h, mat, pull=DARK):
    if not LEAN:
        return F.drawer(w, h, mat, pull)
    m = P.box(w-.008, .018, h-.008, mat, .004, (0, -.009, 0))
    return m.join(handle(.12, pull, .006, .028).turned("x", 90).at(0, -.018, h*.08)) if fine() else m


# ---------------------------------------------------------------- placing things on a hull
def on_hull(hull, s, q, out=0.0):
    """Frame on the skin: X along the ship (kept so text reads right), Y up the side, Z outwards."""
    p = np.array(hull.point(s, q, out))
    a, b = np.array(hull.point(s, max(0, q-.004))), np.array(hull.point(s, min(1, q+.004)))
    up = b-a if q <= .5 else a-b
    up /= np.linalg.norm(up)
    x = np.array([0, 1.0 if q <= .5 else -1.0, 0])
    m = np.eye(4)
    m[:3, 0], m[:3, 1], m[:3, 2], m[:3, 3] = x, up, np.cross(x, up), p
    return m


def window_hole(hull, s, z, w=.5, h=.5, port=False):
    """(s0, s1, q0, q1) of a square window centred at s, z."""
    q = sorted((hull.q_at(s, z-h/2, port), hull.q_at(s, z+h/2, port)))
    return (round(s-w/2, 5), round(s+w/2, 5), *q)


def loops(rows, mat, cap0=False, cap1=False, smooth=True):
    """Skin over rings of points, all the same length. Rings run counter-clockwise seen from where the first one faces."""
    n, m = len(rows[0]), Mesh()
    m.v = [tuple(map(float, p)) for r in rows for p in r]
    for i in range(len(rows)-1):
        c = mat[i] if isinstance(mat, list) else mat
        m.f += [((i*n+k, i*n+(k+1) % n, (i+1)*n+(k+1) % n, (i+1)*n+k), c, smooth, None) for k in range(n)]
    one = mat if not isinstance(mat, list) else mat[0]
    if cap0:
        m.f.append((tuple(range(n))[::-1], one, False, None))
    if cap1:
        m.f.append((tuple(range((len(rows)-1)*n, len(rows)*n)), mat[-1] if isinstance(mat, list) else mat, False, None))
    return m


def hull_ring(hull, s, q, w, h, r, out):
    """Rounded w x h outline round (s, q), laid on the skin `out` metres off it."""
    per, pts, mid = hull.perimeter(s), P.rounded(w, h, r, few(7, 4)), few(4, 1) if fine() else 1
    k, out_ = len(pts)//4, []
    for i, (a, b) in enumerate(zip(pts, pts[1:]+pts[:1])):       # the long sides follow the curve of the hull
        n = mid if i % k == k-1 else 1
        out_ += [(a[0]+(b[0]-a[0])*t/n, a[1]+(b[1]-a[1])*t/n) for t in range(n)]
    return [hull.point(s+x, q+y/per, out) for x, y in out_]


def clip_in(m, hull, side, depth=.03):
    """Push whatever lies deeper than `depth` inside the hull out to that depth and drop what is wholly inside, so it can't show in a room."""
    lim = [hull.half_width(p[1]+hull.o, p[2])-depth for p in m.v]
    deep = [side*p[0] < w for p, w in zip(m.v, lim)]
    m.v = [(side*w, p[1], p[2]) if i else p for p, w, i in zip(m.v, lim, deep)]
    m.f = [f for f in m.f if not all(deep[k] for k in f[0])]
    return m


def framed(hull, s, q, w, h, r, rows, mat):
    """Frame swept round an opening in the skin. rows: (grow, out), from the outer edge inwards and down through the wall."""
    return loops([hull_ring(hull, s, q, w+2*g, h+2*g, max(.004, r+g), o) for g, o in rows], mat)


def windows(ship, hull, holes, depth=.14, solid=True, trim=GREY, r=.07, far=0):
    """Glass, slim frame, deep reveal and inside trim for each hole. The holes must also be given to skin() and room()."""
    for h in holes:
        s, q = (h[0]+h[1])/2, (h[2]+h[3])/2
        w, t = h[1]-h[0]-.012, (h[3]-h[2])*hull.perimeter(s)-.012
        step = (4, 1, 1)[detail()]
        ship.outside.join(hull.skin(list(np.linspace(h[0], h[1], step+1)), list(np.linspace(h[2], h[3], step+1)), "glass", None, out=-.045 if detail() < 2 else far))
        if detail() == 1:
            ship.outside.join(hull.jamb(*h, .06, trim, step=9))
        if fine() and LEAN:
            ship.outside.join(framed(hull, s, q, w, t, r, [(.045, -.004), (.040, .014), (.004, .014), (0, -.05)], trim))
            ship.inside.join(framed(hull, s, q, w, t, r, [(0, -.05), (0, -depth-.012), (.043, -depth-.006)], ["lining", GREY]))
        elif detail() == 0:
            ship.outside.join(framed(hull, s, q, w, t, r, [(.038, -.004), (.038, .003), (.033, .007), (.004, .007), (0, .003), (0, -.05)], trim))
            ship.inside.join(framed(hull, s, q, w, t, r, [(0, -.05), (0, -depth-.006), (.004, -depth-.010), (.035, -depth-.010), (.041, -depth-.006), (.041, -depth+.01)],
                                    ["lining", GREY, GREY, GREY, GREY]))
            for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                m = on_hull(hull, s+x*(w/2-.03), q+y*(t/2+.014)/hull.perimeter(s), -depth-.010)
                ship.inside.join(P.cyl(.005, .003, DARK, 6).flipped().moved(np.diag([1.0, 1, -1, 1])), m)
        if solid and detail() == 0:
            a, b = hull.point(s, h[2]), hull.point(s, h[3])
            z0, z1 = min(a[2], b[2])-.6, max(a[2], b[2])+.4
            x = min(abs(a[0]), abs(b[0]))-.05
            ship.solid((math.copysign(x, a[0]), s-hull.o, (z0+z1)/2), (.2, h[1]-h[0]+.02, z1-z0))


# ---------------------------------------------------------------- clean colour, lettering and lines on a hull
def stripe(hull, line, half, color=FOREST_CUT):
    """Band along both sides, cut into the mesh. line: (s, z) points of its middle."""
    ss, zz = zip(*line)
    f = pchip(ss, zz) if len(line) > 2 else lambda s: np.interp(s, ss, zz)
    hull.colour_area(color, lambda s, z: z-float(f(s))+half, lambda s, z: float(f(s))+half-z)


def split(m, size):
    """Cut long faces up so that a flat thing can bend with a hull."""
    todo, g, seen = [tuple(m.v[k] for k in (f[0][0], a, b)) for f in m.f for a, b in zip(f[0][1:], f[0][2:])], Mesh(), {}
    while todo:
        t = todo.pop()
        e = [math.dist(t[k], t[(k+1) % 3]) for k in range(3)]
        k = e.index(max(e))
        if e[k] > size:
            a, b, c = t[k], t[(k+1) % 3], t[(k+2) % 3]
            h = tuple((u+w)/2 for u, w in zip(a, b))
            todo += [(a, h, c), (h, b, c)]
        else:
            g.f.append((tuple(seen.setdefault(p, len(seen)) for p in t), m.f[0][1], False, None))
    g.v = list(seen)
    return g


def say(ship, hull, text, s, z, high, mat, port=None, out=.003):
    for side in ((False, True) if port is None else (port,)):
        m = K.letters(text, high, mat)
        ship.outside.join(K.on_skin(split(m, .5) if high > .4 and fine() else m, hull, s, hull.q_at(s, z, side), side, out))


def lay(ship, hull, s0, s1, q0, q1, mat, out=.0025, step=.25):
    """Thin plate on the skin, following it."""
    k = max(1, detail()*2)
    ss = np.linspace(s0, s1, max(2, round((s1-s0)/step/k)+1))
    qs = np.linspace(q0, q1, max(2, round((q1-q0)*hull.perimeter((s0+s1)/2)/.12/k)+1))
    ship.outside.join(hull.skin(list(ss), list(qs), mat, None, out=out))


def lay_z(ship, hull, s0, s1, z0, z1, mat, port=None, **k):
    for side in ((False, True) if port is None else (port,)):
        lay(ship, hull, s0, s1, *sorted((hull.q_at((s0+s1)/2, z0, side), hull.q_at((s0+s1)/2, z1, side))), mat, **k)


def panel_gaps(ship, hull, ends, rows, holes=(), low=-9.0, wide=.005, rivets=.10, step=.35, high=9.0, arc=.14, out=.0015):
    """Gaps between panels and the rivets beside them, on the lines the picture was painted to. low, high: heights to stay between."""
    if not fine():
        return
    gap, dot = pal("#2A2723", .8), pal("#A59E92", .5, .3)
    per = hull.perimeter((hull.s0+hull.s1)/2)
    m = ship.outside
    free = lambda s, q: low < hull.point(s, q)[2] < high and not any(a-.05 < s < b+.05 and c-.05/per < q < d+.05/per for a, b, c, d in holes)
    def dots(s, q):
        if rivets and free(s, q):
            c = on_hull(hull, s, q, .0012)
            v = [(c @ (.0055*math.cos(t), .0055*math.sin(t), 0, 1))[:3] for t in np.linspace(0, 2*math.pi, 6, endpoint=False)]
            m.add(v, [range(6)], dot)
    for s in ends:
        qs = np.linspace(0, 1, round(hull.perimeter(s)/arc)+1)
        for a, b in zip(qs, qs[1:]):
            if free(s, (a+b)/2):
                m.join(hull.skin([s-wide/2, s+wide/2], [a, b], gap, None, out=out))
        for q in np.arange(0, 1, rivets/hull.perimeter(s)) if rivets else ():
            dots(s-.028, q), dots(s+.028, q)
    for q in rows:
        ss = np.linspace(ends[0], ends[-1], round((ends[-1]-ends[0])/step)+1)
        for a, b in zip(ss, ss[1:]):
            if free((a+b)/2, q):
                w = wide/2/hull.perimeter((a+b)/2)
                m.join(hull.skin([a, b], [q-w, q+w], gap, None, out=out))
        for s in np.arange(ends[0], ends[-1], rivets) if rivets else ():
            dots(s, q+.028/hull.perimeter(s))


def hatch(ship, hull, s, z, w, h, port, text="", latch=True):
    """Service hatch in the skin: a rounded gap, screws, two latches and a small red name under it."""
    if not fine():
        return
    q, gap = hull.q_at(s, z, port), pal("#2A2723", .8)
    g = P.ring(P.rounded(w, h, .04), P.rounded(w-.012, h-.012, .034), 0, .0005, gap)
    g.f = g.f[::4]
    for x in np.linspace(-w/2+.04, w/2-.04, max(2, round(w/.18))):
        for y in (-1, 1):
            g.join(P.cyl(.007, .0015, STEEL, 8).at(float(x), y*(h/2-.028), 0))
    if text:
        g.join(K.letters(text, .034, pal("#8E2F22", .5)).at(0, -h/2-.045))
    ship.outside.join(K.on_skin(g, hull, s, q, port, .002))
    for x in (-w*.28, w*.28) if latch else ():
        k = -1 if port else 1
        c = on_hull(hull, s+x*k, q+k*(h/2-.075)/hull.perimeter(s), .001)
        ship.outside.join(P.box(.075, .034, .010, STEEL, .003, (0, 0, .005)).join(P.box(.05, .014, .006, RED, .002, (0, 0, .013))), c)


def bay(ship, hull, s0, s1, x0, x1, top, mat="darkmetal", skip=()):
    """Well in the belly between half widths x0 and x1 up to height `top`. Gives the holes to cut in the skin.
    top: a height, or a function (y) -> height. skip: walls to leave out, where it runs on into another: 0 front, 2 rear."""
    s, up = (s0+s1)/2, top if callable(top) else lambda b: top
    qs = np.linspace(0, .25, 400)
    at = lambda x: float(np.interp(abs(x), [hull.point(s, q)[0] for q in qs], qs))
    holes = [(s0, s1, 0.0, at(x1)), (s0, s1, 1-at(x0), 1.0)] if x0 < 0 < x1 else [(s0, s1, at(x0), at(x1)) if x0 >= 0 else (s0, s1, 1-at(x0), 1-at(x1))]
    ss = np.linspace(s0, s1, 7)
    for i, h in enumerate(holes):
        qq, whole = np.linspace(h[2], h[3], 5), len(holes) == 2
        sides = [[(s1, q) for q in qq], [(a, h[3]) for a in ss[::-1]], [(s0, q) for q in qq[::-1]], [(a, h[2]) for a in ss]]
        sides = [e for k, e in enumerate(sides) if k not in skip and not (whole and k == (3 if i == 0 else 1))]
        for e in sides:
            p = [hull.point(*k) for k in e]
            n = len(p)
            ship.outside.add(p+[(a, b, up(b)) for a, b, _ in p], [(k, k+1, n+k+1, n+k) for k in range(n-1)], mat)
        c = [hull.point(a, q) for a, q in ((s0, h[2]), (s1, h[2]), (s1, h[3]), (s0, h[3]))]
        ship.outside.add([(a, b, up(b)) for a, b, _ in c], [(0, 1, 2, 3)], mat)
    return holes


def bay_door(ship, hull, hole, name, group, inner, turn, mat="tile", thick=.028, lod=2, step=.10, hinge=None, **k):
    """Door cut from the skin over one hole of a bay, hinged on the edge at q = inner and swinging down. hinge: q of the pivot, if not that edge."""
    if detail() > lod:
        return None
    s0, s1, q0, q1 = hole
    a, b = (np.array(hull.point(s, inner if hinge is None else hinge)) for s in (s0, s1))
    d = ship.part(name, (a+b)/2)
    m = hull.patch(s0, s1, q0, q1, mat, None, thick, .006, step, K.IVORY)
    if fine():
        far = q0 if inner == q1 else q1
        for t in (.14, .5, .86):
            s = s0+(s1-s0)*t
            i, o = np.array(hull.point(s, inner, -thick)), np.array(hull.point(s, inner+(far-inner)*.8, -thick-.006))
            m.join(P.box(.05, .03, float(np.linalg.norm(o-i)), GREY, .004, (0, 0, float(np.linalg.norm(o-i))/2)), P.between(i, o))
            m.join(P.cyl(.014, .09, STEEL, 10).turned("x", 90).at(*(i+(0, .045, .006))))
    d.join(m.at(*-(a+b)/2))
    ship.moves(d, group, turn=turn, axis=(b-a), **k)
    return d


# ---------------------------------------------------------------- paint
def band(reg, hull, line, half, color=FOREST, port=None, n=60):
    """Stripe along both sides. line: (s, z) points of its middle."""
    ss = np.linspace(line[0][0], line[-1][0], n)
    zz = np.interp(ss, [p[0] for p in line], [p[1] for p in line])
    for side in ((False, True) if port is None else (port,)):
        lo = [(s, hull.q_at(s, z-half, side)) for s, z in zip(ss, zz)]
        hi = [(s, hull.q_at(s, z+half, side)) for s, z in zip(ss, zz)]
        reg.poly(lo+hi[::-1], color, rough=.5)
        reg.line(lo, 1.5, "#2A2723", alpha=.35)
        reg.line(hi, 1.5, "#2A2723", alpha=.35)


def zrect(reg, hull, s0, s1, z0, z1, color, port=None, **k):
    """Painted rectangle on one or both sides, given by height."""
    for side in ((False, True) if port is None else (port,)):
        ss = np.linspace(s0, s1, 9)
        reg.poly([(s, hull.q_at(s, z0, side)) for s in ss]+[(s, hull.q_at(s, z1, side)) for s in ss[::-1]], color, **k)


def label(reg, hull, text, s, z, px, color, port=None, **k):
    for side in ((False, True) if port is None else (port,)):
        reg.text(text, s, hull.q_at(s, z, side), px, color, turn=side, **k)


def paint_hull(reg, hull, ends, rows):
    """The Dray base coat: panels in slightly different shades and soft grime. Gaps, stripes, tiles and lettering are cut in as shapes."""
    reg.panels(ends, rows, tone=.03, skip=0, wide_px=2.5, dark=.22)


def weather(reg, hull, n=160):
    reg.streaks(hull.s0+.5, .12, hull.s1-1, .88, n, length=(hull.s1-hull.s0)*.03)
    reg.chips(hull.s0, .1, hull.s1, .9, n)


# ---------------------------------------------------------------- wings and fins
_C = [0, .02, .06, .14, .3, .5, .75, 1]
_H = [0, .42, .68, .9, 1, .92, .58, .06]
_FINE = [0, .003, .01, .02, .035, .06, .10, .14, .2, .3, .4, .5, .62, .75, .88, 1]
_CURVE = pchip(_C, _H)


def _h(c):
    c = np.asarray(c, float)
    return np.where(c < .02, .42*np.sqrt(np.maximum(c, 0)/.02), _CURVE(c))


def smooth(sections, n):
    """The same wing in about n runs along flowing edges, its own sections kept."""
    a = np.array([np.r_[s[0], s[1], s[2]] for s in sections], float)
    d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(a[:, :3]*(1, .35, 1), axis=0), axis=1))]
    t = np.r_[0, np.concatenate([np.linspace(p, q, max(1, round((q-p)/d[-1]*n))+1)[1:] for p, q in zip(d, d[1:])])]
    v = np.stack([pchip(d, a[:, k])(t) for k in range(7)], 1)
    return [(tuple(map(float, q[:3])), tuple(map(float, q[3:6])), float(q[6]), sections[0][3]) for q in v]


def part_span(sections, u0, u1, axis=0):
    """The run of a foil between two places along its span."""
    us = [s[0][axis] for s in sections]
    def at(u):
        i = min(max(int(np.searchsorted(us, u)), 1), len(us)-1)
        return mix(sections[i-1], sections[i], (u-us[i-1])/(us[i]-us[i-1]))
    return [at(u0)]+[s for s, u in zip(sections, us) if u0+.01 < u < u1-.01]+[at(u1)]


def foil_plate(at, u0, u1, y0, y1, out, mat, side=1, drop=.012, n=4):
    """Thin plate lying on a wing, following it. side: +1 or -1 for the wing it is on."""
    us, ys = np.linspace(u0, u1, n+1), np.linspace(y0, y1, n+1)
    flip = lambda p: (p[0]*side, p[1], p[2])
    m = Mesh().add([flip(at(u, y, out)) for y in ys for u in us], [(j*(n+1)+i, j*(n+1)+i+1, (j+1)*(n+1)+i+1, (j+1)*(n+1)+i)[::side] for j in range(n) for i in range(n)], mat, smooth=True)
    rim = [(u, y0) for u in us]+[(u1, y) for y in ys[1:]]+[(u, y1) for u in us[-2::-1]]+[(u0, y) for y in ys[-2:0:-1]]
    k = len(rim)
    return m.add([flip(at(*q, o)) for o in (out-drop, out) for q in rim], [(i, (i+1) % k, k+(i+1) % k, k+i)[::side] for i in range(k)], mat)


def on_foil(m, at, u, y, along=1, side=1, out=.003, swap=False):
    """Lay flat lettering on a foil round (u, y). swap: the span runs up the letters (fins), otherwise across them (wings). along: -1 reads the other way."""
    g = Mesh()
    g.f = list(m.f)
    for a, b, _ in m.v:
        p = at(u+b, y+along*a, out) if swap else at(abs(side*u+a), y+b, out)
        g.v.append((float(p[0])*side, float(p[1]), float(p[2])))
    return g


def foil_top(sections, axis=0, under=False):
    """Function (span, y) -> how far along the foil's normal its skin lies there, for laying lettering on it. axis: 0 spans in x, 2 in z."""
    a = np.array([np.r_[s[0], s[1], s[2]] for s in sections], float)
    n = np.asarray(sections[0][3], float)
    n = n/np.linalg.norm(n)
    def at(u, y, out=0.0):
        q = [np.interp(u, a[:, axis], a[:, k]) for k in range(7)]
        le, te, t = np.array(q[:3]), np.array(q[3:6]), q[6]
        c = float(np.clip((le[1]-y)/(le[1]-te[1]), 0, 1))
        return le+(te-le)*c+n*(-1 if under else 1)*(t/2*float(_h(c))+out)
    return at


def foil(sections, uv, c0=0.0, c1=1.0, edge=.09, top="paint", under="tile", nose="tilegrey", caps=True, uv_under=None):
    """Loft through sections of (leading edge, trailing edge, thickness, normal), root to tip.
    c0..c1 is the part of the chord to build, so a flap is the same call with the rest of the chord.
    uv(point) -> atlas position for the top, uv_under for `under` if that is "paint" too."""
    keep = sorted({c for c in (_FINE if fine() else _C) if c0 < c < c1 and abs(c-edge) > .012}.union({c0, c1}, {edge} if c0 < edge < c1 else ()))
    if detail() == 2:
        keep = sorted({c0, c1}.union({edge, .4} if c0 == 0 else ()))
    h = _h(keep)
    m, n = Mesh(), len(keep)
    pts = []
    for le, te, t, nrm in sections:
        le, te, nrm = (np.asarray(k, float) for k in (le, te, nrm))
        nrm = nrm/np.linalg.norm(nrm)
        pts.append(([le+(te-le)*c+nrm*t/2*q for c, q in zip(keep, h)], [le+(te-le)*c-nrm*t/2*q for c, q in zip(keep, h)]))
    le0, te0 = np.asarray(sections[0][0], float), np.asarray(sections[0][1], float)
    span = np.asarray(sections[-1][0], float)-le0
    flip = np.dot(np.cross(span, te0-le0), np.asarray(sections[0][3], float)) > 0

    def quad(v, mat, smooth, uv=uv):
        v = [p for k, p in enumerate(v) if np.linalg.norm(p-v[k-1]) > 1e-6]
        if len(v) > 2:
            v = v if flip else v[::-1]
            m.add(v, [range(len(v))], mat, [uv(p) for p in v] if mat == "paint" else None, smooth)
    for (ta, ba), (tb, bb) in zip(pts, pts[1:]):
        for k in range(n-1):
            le = keep[k+1] <= edge+1e-6
            quad([ta[k], tb[k], tb[k+1], ta[k+1]], nose if le else top, True)
            quad([ba[k], ba[k+1], bb[k+1], bb[k]], nose if le else under, True, uv_under or uv)
        quad([ta[-1], tb[-1], bb[-1], ba[-1]], DARK, False)
        if c0 > 0:
            quad([ta[0], ba[0], bb[0], tb[0]], DARK, False)
    if caps:
        for (t, b), first in ((pts[0], True), (pts[-1], False)):
            ring = list(t)+list(b[::-1])
            quad(ring if first else ring[::-1], nose if c0 == 0 else DARK, False)
    return _weld(m)


def _weld(m):
    """Merge repeated points so smooth shading runs across faces. Surfaces meeting at an edge still split by angle."""
    seen, ids, out = {}, [], Mesh()
    for p in m.v:
        k = tuple(round(c, 5) for c in p)
        if k not in seen:
            seen[k] = len(out.v)
            out.v.append(p)
        ids.append(seen[k])
    done = set()
    for i, mat, s, u in m.f:
        j = tuple(ids[k] for k in i)
        if len(set(j)) == len(j) and frozenset(j) not in done:
            done.add(frozenset(j))
            out.f.append((j, mat, s, u))
    return out


def mix(a, b, t):
    """Section part way between two foil sections."""
    return tuple(np.asarray(p, float)+(np.asarray(q, float)-np.asarray(p, float))*t for p, q in zip(a, b))


# ---------------------------------------------------------------- cab
def round_plan(pts, r, k=5):
    """Outline with its corners rounded to about r."""
    out, p = [], [np.asarray(q, float) for q in pts]
    for i, q in enumerate(p):
        a, b = p[i-1]-q, p[(i+1) % len(p)]-q
        la, lb = np.linalg.norm(a), np.linalg.norm(b)
        c = min(r, la*.45, lb*.45)
        a, b = q+a/la*c, q+b/lb*c
        out += [tuple((1-t)**2*a+2*t*(1-t)*q+t*t*b) for t in np.linspace(0, 1, k if fine() else 2)]
    return out


def inset(pts, d):
    """Counter-clockwise outline pulled in by d."""
    p, out = [np.asarray(q, float) for q in pts], []
    for i, q in enumerate(p):
        e = p[(i+1) % len(p)]-p[i-1]
        e /= np.linalg.norm(e)
        out.append(tuple(q+np.array([-e[1], e[0]])*d))
    return out


def lid(outline, z0, z1, top, side, bev=.02):
    """Thick plate with softened edges."""
    if not fine():
        return P.slab(outline, z0, z1, top, side)
    rows = [(bev, z0), (0, z0+bev), (0, z1-bev), (bev*.3, z1-bev*.3), (bev, z1)]
    return loops([[(x, y, z) for x, y in inset(outline, d)] for d, z in rows], [side, side, side, top], True, False).join(
        Mesh().add([(x, y, z1) for x, y in inset(outline, bev)], [tuple(range(len(outline)))], top))


def cab(ship, sill, roof, skirt, z_sill, z_roof, z_skirt, bar=.05, over=.16, thick=.09, blank=0, back_z=None, doorway=None):
    """The raised Dray cab: dark panes in a grey frame over a green skirt, flat roof that overhangs.
    sill, roof, skirt: starboard (x, y) points, rear to front; the port side is mirrored and the plan must be convex.
    back_z: where the rear wall starts, if a doorway passes below it. doorway: (half width, floor, top) of an opening in a rear wall that stands on the skirt.
    blank: how many panes at the rear of each side are solid panels instead of glass. cab_lining() dresses the inside."""
    def loop(p):
        return [tuple(q) for q in p]+[(-x, y) for x, y in p[::-1] if x > 1e-6]
    a, b, c = loop(sill), loop(roof), loop(skirt)
    n, out = len(a), ship.outside
    A, B, C = ([(x, y, z) for x, y in r] for r, z in ((a, z_sill), (b, z_roof), (c, z_skirt)))
    for k in range(n):
        j = (k+1) % n
        back = j == 0
        if back and back_z is not None:
            w = np.interp(back_z, [z_sill, z_roof], [a[0][0], b[0][0]])
            wall = [(-w, a[0][1], back_z), (w, a[0][1], back_z), B[j], B[k]]
            for m, mat, dy in ((out, WHITE, 0), (ship.inside, "lining", .02)):
                m.add([(x, y+dy, z) for x, y, z in wall], [(0, 1, 2, 3)[::1 if m is out else -1]], mat)
            continue
        if back and doorway:
            w, z0, z1 = doorway
            wall = P.sheet([(p[0], p[2]) for p in (C[k], C[j], A[j], B[j], B[k], A[k])], [[(-w, z0), (w, z0), (w, z1), (-w, z1)]], 0, WHITE).turned("x", 90)
            out.join(wall.at(0, a[0][1], 0))
            ship.inside.join(wall.flipped().recolour("lining").at(0, a[0][1]+.02, 0))
            continue
        out.add([C[k], C[j], A[j], A[k]], [(0, 1, 2), (0, 2, 3)], WHITE if back else GREEN)
        solid = back or k < blank or k >= n-1-blank
        out.add([A[k], A[j], B[j], B[k]], [(0, 1, 2, 3)], WHITE if solid else "glass")
        if solid:                                                  # seen from the seats
            s = lambda p: (p[0]*(1-.05/max(1, abs(a[0][0]))), p[1]+.02, p[2])
            ship.inside.add([s(A[k]), s(A[j]), s(B[j]), s(B[k])], [(3, 2, 1, 0)], "lining")
    if detail() < 2:
        ball = P.lathe([(bar*1.12*math.cos(t), bar*1.12*math.sin(t)) for t in np.linspace(-math.pi/2, math.pi/2, 7 if fine() else 4)], GREY, 12)
        for k in range(n):
            out.join(P.rod(A[k], B[k], bar, GREY, 12)).join(ball.at(*A[k])).join(ball.at(*B[k]))
            if k < n-1:
                out.join(P.rod(A[k], A[k+1], bar*1.1, GREY, 12))
                out.join(P.rod(B[k], B[k+1], bar, GREY, 12))
                out.join(P.rod(C[k], C[k+1], bar*.45, pal("#2A2723", .8), 8))        # seal along the foot of the skirt
    cy = sum(p[1] for p in b)/n
    ol = [(x+math.copysign(over, x) if abs(x) > 1e-6 else 0, y+(over if y > cy else -over*.5)) for x, y in b]
    if detail() < 2:
        ol = round_plan(ol, over*1.6)
    out.join(lid(ol, z_roof, z_roof+thick, WHITE, GREEN, thick*.22))
    ship.inside.add([(x*.98, y, z_roof-.02) for x, y in b], [tuple(range(n))[::-1]], "lining")
    return A, B


def skirt_width(sill, roof, skirt, z_sill, z_roof, z_skirt):
    """Function (y, z) -> half width of the cab there."""
    def at(y, z):
        if z < z_sill:
            t, lo, hi = np.clip((z-z_skirt)/(z_sill-z_skirt), 0, 1), skirt, sill
        else:
            t, lo, hi = np.clip((z-z_sill)/(z_roof-z_sill), 0, 1), sill, roof
        p = [(a[0]+(b[0]-a[0])*t, a[1]+(b[1]-a[1])*t) for a, b in zip(lo, hi)]
        return float(np.interp(y, [q[1] for q in p], [q[0] for q in p], right=0, left=p[0][0]))
    return at


def cab_holes(hull, width, s0, s1, step, inside=.03, low=.12):
    """The hull opened under a cab in strips, each just inside the cab's walls, so no skin shows from the seats."""
    out, n = [], round((s1-s0)/step)
    ss = [round(float(s), 4) for s in np.linspace(s0, s1, n+1)]
    for a, b in zip(ss, ss[1:]):
        for q in np.arange(low, .497, .004):
            if all(p[0] < width(p[1], p[2])-inside for p in (hull.point(s, k) for s in (a, (a+b)/2, b) for k in (q, (q+.5)/2))):
                out.append((a, b, round(float(q), 4), round(1-float(q), 4)))
                break
    return out


def clear_cab(m, sill, roof, skirt, z_sill, z_roof, z_skirt, z_floor):
    """Take the parts of the hull skin m that rise into the raised cab out of it."""
    mid = np.array([0, sum(p[1] for p in sill)/len(sill)])
    for lo, z0, up, z1, za, zb in ((skirt, z_skirt, sill, z_sill, z_floor, z_sill+.03), (sill, z_sill, roof, z_roof, z_sill, z_roof+1)):
        planes = [((0, 0, 1), za), ((0, 0, -1), -zb), ((0, 1, 0), sill[0][1])]
        loops_ = [[tuple(p) for p in r]+[(-r[-1][0], r[-1][1])] for r in (lo, up)]
        for a, b, c in zip(loops_[0], loops_[0][1:], loops_[1]):
            for e in (-1, 1):
                p, q, u = (np.array([e*v[0], v[1], z]) for v, z in ((a, z0), (b, z0), (c, z1)))
                n = np.cross(q-p, u-p)
                n = n/np.linalg.norm(n)*(1 if np.dot(n[:2], mid-p[:2]) > 0 else -1)
                planes.append((tuple(n), float(np.dot(n, p))+.02))
        K.cut(m, "gone", *planes)
        m.f = [f for f in m.f if f[1] != "gone"]
    return m


def cab_lining(ship, hull, sill, z_sill, z_floor, gap=.13, bar=.03, front=None, foot=None):
    """Walls round the seats, from the cab's sill down to the floor: ribbed below, a padded band and a sill rail above.
    front: y of the wall ahead of the seats, if it stands closer than the windscreen.
    foot: the plan at the floor, point for point with sill, where the cab's own skirt is the wall and not the hull."""
    ins, m = ship.inside, Mesh()
    pts = []
    for (x0, y0), (x1, y1) in zip(sill, sill[1:]):
        k = max(1, round((y1-y0)/.25))
        pts += [(x0+(x1-x0)*t, y0+(y1-y0)*t) for t in np.arange(k)/k]
    pts.append(sill[-1])
    top = [(x-.05*min(1, x), y-(.05 if y > sill[-2][1]-.01 else 0)) for x, y in pts]
    low = []
    for x, y in top:
        w = hull.half_width(y+hull.o, z_floor+.03, gap)
        low.append((max(.05, w if y < sill[-2][1] else min(w, x*1.2)), y))
    if foot:
        low = []
        for (x0, y0), (x1, y1), (_, a), (_, b) in zip(foot, foot[1:], sill, sill[1:]):
            k = max(1, round((b-a)/.25))
            low += [(x0+(x1-x0)*t, y0+(y1-y0)*t) for t in np.arange(k)/k]
        low.append(foot[-1])
    if front:
        top, low = ([(x, min(y, front)) for x, y in r] for r in (top, low))
    def ring(r):
        return [tuple(p) for p in r]+[(-p[0], p[1], p[2]) for p in r[::-1]]
    def at(t):
        return ring([(a[0]+(b[0]-a[0])*t, a[1]+(b[1]-a[1])*t, z_floor+(z_sill-.01-z_floor)*t) for a, b in zip(low, top)])
    h = z_sill-z_floor
    ts, mats = [0, .09/h, .09/h, 1-.24/h, 1-.24/h, 1], [DARK, DARK, "lining", GREY, "leather"]
    rows = [at(t) for t in ts]
    rows[0], rows[1] = ([(x*.99, y-.01, z) for x, y, z in r] for r in rows[:2])              # skirting board
    rows[4], rows[5] = ([(x*(1-.012/max(.3, abs(x))), y-.012, z) for x, y, z in r] for r in rows[4:])
    n = len(rows[0])
    for r0, r1, mat in zip(rows, rows[1:], mats):
        m.add(r0+r1, [(n+k, n+k+1, k+1, k) for k in range(n-1)], mat, smooth=mat == "leather")
    ins.join(m)
    for a, b in zip(rows[2], rows[3]):                               # battens over the joints of the lining
        ins.join(P.rod(a, b, .009, GREY, 8))
    cap = ring([(x-.004, y-.004, z_sill+.004) for x, y in top])
    ins.join(P.tube(cap, bar, GREY, 10))


def door_button(ship, door, at, faces, **k):
    """The kit's lit box, with its rain hood joined to it."""
    f = np.array(faces, float)
    F.door_button(ship, door, at, faces, bracket=0, **k)
    ship.outside.join(P.box(.24, .04, .03, YELLOW, .004).turned("z", math.degrees(math.atan2(faces[0], -faces[1]))).at(*(np.array(at)-f*.012+(0, 0, .213))))


def see_through(ship, holes):
    """Tell the kit of holes between rooms that it only sees pieces of, as where stairs stand in them. holes: (room, room, low corner, high corner) in ship axes."""
    found = ship._openings
    ship._openings = lambda *a: found(*a)+[{"joins": [a_, b_], "min": [lo[0], lo[2], -hi[1]], "max": [hi[0], hi[2], -lo[1]]} for a_, b_, lo, hi in holes]


def knob(r=.03, mat=YELLOW):
    """Round cap for the top of a post."""
    return P.lathe([(r*.8, -r), (r*1.1, 0), (r*.7, r*.8), (0, r)], mat, 8)


def bells(ship, places, y, r, length, seat=None):
    """Main rockets at (x, z) places with mouths at y, firing aft."""
    for i, (x, z) in enumerate(places):
        m = K.bell(r, length, n=few(72, 44))
        if fine():                                                 # coolant ring that the pipes on the bell run into
            t = .10
            a = r*(.32+.68*(1-t)**.62)+.045
            m.join(P.lathe([(a+.026*math.cos(c), length*t+.026*math.sin(c)) for c in np.linspace(-math.pi, math.pi, 7)], "darkmetal", 32))
        ship.outside.join(m.moved(chain(T(x, y, z), rot("x", -90))))
        ship.engine(f"engine_main_{i+1}", (x, y, z), (0, -1, 0), r, thrust=round(1/len(places), 4))


def thruster(ship, hull, name, s, q, pitch=.2, r=.07, rows=2, cols=2, engine=True):
    m = on_hull(hull, s, q, .0)
    if detail() < 2:
        ship.outside.join(P.thruster_block(rows, cols, pitch, r), m)
    if engine:
        ship.engine(name, m[:3, 3]+m[:3, 2]*.05, m[:3, 2], r, "small")


# ---------------------------------------------------------------- walls and frames fitted to the hull
class _Bare:
    """Takes the records of rooms.room() and drops its sheets."""
    def __init__(self, ship):
        self.ship, self.inside = ship, Mesh()

    def __getattr__(self, k):
        return getattr(self.ship, k)


def edge_q(hull, s, z, gap, port=False):
    """q where a wall standing `gap` inside the skin is at height z."""
    qs = np.linspace(.02, .48, 160)
    zs = np.array([hull.point(s, q, -gap)[2] for q in qs])
    i = int(np.argmax(zs >= z)) or len(qs)-1
    t = (z-zs[i-1])/max(1e-9, zs[i]-zs[i-1])
    q = float(qs[i-1]+(qs[i]-qs[i-1])*t)
    return 1-q if port else q


def shell(ship, hull, s0, s1, z0, z1, gap=.14, holes=(), wall="lining", floor="deck", ceil="lining", rows=18, step=.3,
          boards=(), bands=(), thick=.014, floor_holes=(), ceil_holes=(), skirt=False, cuts=()):
    """Floor, walls and ceiling as one closed skin inside the hull. boards: s of the upright joints between wall boards; bands: heights of the level ones; cuts: s where the skin parts, at walls between rooms."""
    ins, y = ship.inside, lambda s: s-hull.o
    ss = hull.lines(step, [e for h in holes for e in h[:2]]+list(boards)+list(cuts), s0, s1)
    m, edge = Mesh(), {}
    for port in (False, True):
        mine = [h for h in holes if (h[2]+h[3] > 1) == port]
        lo, hi = ([edge_q(hull, s, z, gap, port) for s in ss] for z in (z0, z1))
        edge[port] = lo, hi
        a, b = min(lo+hi), max(lo+hi)
        inner = hull.lines((b-a)/rows, [q for h in mine for q in h[2:] if a+.001 < q < b-.001], a, b)[1:-1]
        def grid(k):
            u, v = sorted((lo[k], hi[k]))
            return [u]+[min(max(q, u), v) for q in inner]+[v]
        g = [grid(k) for k in range(len(ss))]
        doors = [h for h in mine if min(hull.point(h[0], q)[2] for q in h[2:]) < z0+.5]
        plain = [(a, b) for a, b in zip(boards, boards[1:]) if any(a < (h[0]+h[1])/2 < b for h in doors)]
        for k in range(len(ss)-1):
            sm = (ss[k]+ss[k+1])/2
            for j in range(len(g[0])-1):
                c = (g[k][j]+g[k][j+1])/2
                if any(h[0] < sm < h[1] and h[2] < c < h[3] for h in mine):
                    continue
                v = [hull.point(ss[i], g[i][n], -gap) for i, n in ((k, j), (k+1, j), (k+1, j+1), (k, j+1))]
                if min(np.linalg.norm(np.subtract(v[0], v[3])), np.linalg.norm(np.subtract(v[1], v[2]))) > 1e-5:
                    m.add(v, [(3, 2, 1, 0)], SHADOW if boards and not any(a < sm < b for a, b in plain) else wall, smooth=True)
        if boards:
            mid = (s0+s1)/2
            zs = [z0+.10, *bands, z1-.012]
            for a, b in (k for k in zip(boards, boards[1:]) if k not in plain):
                for c, d in zip(zs, zs[1:]):
                    q0, q1 = sorted((edge_q(hull, mid, c, gap, port), edge_q(hull, mid, d, gap, port)))
                    e = .004/hull.perimeter(mid)
                    board(ins, hull, a+.004, b-.004, q0+e, q1-e, gap, gap+thick, wall, mine)
        if boards or skirt:
            for a, b in zip(ss, ss[1:]):                           # skirting along the floor
                if any(h[0] < (a+b)/2 < h[1] for h in doors):
                    continue
                w = [[(p[0]*(1-o/abs(p[0])), p[1], z) for p in (hull.point(s, edge_q(hull, s, z0+.05, gap, port)) for s in (a, b))] for o, z in ((gap+.045, z0), (gap+.045, z0+.085), (gap-.01, z0+.098))]
                for r0, r1 in zip(w, w[1:]):
                    f = [r0[0], r0[1], r1[1], r1[0]]
                    m.add(f, [(0, 1, 2, 3) if port else (3, 2, 1, 0)], DARK)
    ins.join(m)
    for z, k, mat, hs, up in ((z0, 0, floor, floor_holes, True), (z1, 1, ceil, ceil_holes, False)):
        cut = hull.lines(9, [e for h in hs for e in h[:2]]+ss, s0, s1)
        w = np.interp(cut, ss, [hull.point(s, q, -gap)[0] for s, q in zip(ss, edge[False][k])])
        for i in range(len(cut)-1):
            a, b = cut[i], cut[i+1]
            x0, x1 = [-w[i], -w[i+1]], None
            for h in sorted((h for h in hs if h[0] < (a+b)/2 < h[1]), key=lambda h: h[2])+[None]:
                e = [h[2], h[2]] if h else [w[i], w[i+1]]
                v = [(x0[0], y(a), z), (e[0], y(a), z), (e[1], y(b), z), (x0[1], y(b), z)]
                if e[0]-x0[0] > .005:
                    ins.add(v, [(0, 1, 2, 3) if up else (3, 2, 1, 0)], mat)
                x0 = [h[3], h[3]] if h else x0


def board(ins, hull, s0, s1, q0, q1, near, far, mat, holes=()):
    """Wall board following the hull: its face `far` inside the skin, its edges reaching back to `near`. Windows are left open."""
    per = hull.perimeter((s0+s1)/2)
    mine = [(max(a, s0), min(b, s1), max(c, q0), min(d, q1)) for a, b, c, d in holes if a < s1 and b > s0 and c < q1 and d > q0]
    e, bev = .004, .004
    ss = hull.lines(.3, [k for h in mine for k in h[:2]], s0+e, s1-e)
    qs = hull.lines(.09/per, [k for h in mine for k in h[2:]], q0+e/per, q1-e/per)
    ins.join(hull.skin(ss, qs, mat, None, mine, out=-far).flipped())
    def ring(d, out):
        a, b, c, f = s0+d, s1-d, q0+d/per, q1-d/per
        su, qu = np.linspace(a, b, max(2, round((s1-s0)/.3)+1)), np.linspace(c, f, max(2, round((q1-q0)*per/.09)+1))
        return [hull.point(*p, -out) for p in [(s, c) for s in su]+[(b, q) for q in qu[1:]]+[(s, f) for s in su[-2::-1]]+[(a, q) for q in qu[-2:0:-1]]]
    ins.join(loops([ring(0, near), ring(0, far-bev), ring(e, far)], mat, smooth=False).flipped())
    if fine() and (s1-s0) > .3:
        for a in (s0+.05, s1-.05):
            for q in (q0+.05/per, q1-.05/per):
                if not any(h[0]-.04 < a < h[1]+.04 and h[2]-.04/per < q < h[3]+.04/per for h in mine):
                    m = on_hull(hull, a, q, -far)
                    ins.join(P.cyl(.007, .002, STEEL, 8).flipped().moved(np.diag([1.0, 1, -1, 1])), m)


def hoop(ship, hull, s, z0, z1, gap=.14, wide=.075, deep=.04, mat=GREY):
    """Rounded frame round a room: up one wall, over the ceiling and down the other, bolted at the feet."""
    q0, q1 = edge_q(hull, s, z0, gap), edge_q(hull, s, z1, gap)
    p = [np.array(hull.point(s, q, -gap))[[0, 2]] for q in np.linspace(q0, q1, 26)]
    r = .16
    a = p[-1]
    keep = [q for q in p[:-1] if np.linalg.norm(q-a) > r]
    e = np.array([a[0]-r, z1])
    k = keep[-1]
    p = keep+[(1-t)**2*k+2*t*(1-t)*a+t*t*e for t in np.linspace(0, 1, 9)[1:]]+[np.array([x, z1]) for x in (a[0]*.5, 0)]
    p = p+[q*[-1, 1] for q in p[-2::-1]]
    b = .012
    sect = [(-wide/2, -.02), (-wide/2, deep-b), (-wide/2+b*.3, deep-b*.3), (-wide/2+b, deep), (wide/2-b, deep), (wide/2-b*.3, deep-b*.3), (wide/2, deep-b), (wide/2, -.02)]
    rows = []
    for i, c in enumerate(p):
        d = p[min(i+1, len(p)-1)]-p[max(i-1, 0)]
        d /= np.linalg.norm(d)
        nrm = np.array([-d[1], d[0]])
        rows.append([(c[0]+nrm[0]*o, s-hull.o+w, c[1]+nrm[1]*o) for w, o in sect])
    n, m = len(sect), Mesh()
    m.v = [tuple(map(float, q)) for r_ in rows for q in r_]
    m.f = [((i*n+j, i*n+j+1, (i+1)*n+j+1, (i+1)*n+j), mat, True, None) for i in range(len(rows)-1) for j in range(n-1)]
    ship.inside.join(m)
    if fine():
        for sd in (1, -1):
            x = p[0][0]*sd
            ship.inside.join(P.box(.09, wide+.05, .012, mat, .003, (x-sd*.04, s-hull.o, z0+.006)))
            for w in (-1, 1):
                ship.inside.join(P.cyl(.008, .006, DARK, 6).at(x-sd*.055, s-hull.o+w*(wide/2+.010), z0+.012))


def leaf(w, h, stripe=GREEN, thick=.05, win=(.24, .36), mat=CABINET, z=None, flush=False):
    """Sliding door with a real window, a pressed kick plate and a bar to pull on both faces. Centred on X, standing on z = 0."""
    z = z or h*.74
    out = [(-w/2, 0), (w/2, 0), (w/2, h), (-w/2, h)]
    hole = [(x, y+z) for x, y in P.rounded(*win, .05, few(8, 3))]
    m = Mesh()
    face = P.sheet(inset(out, .006), [hole], 0, mat)
    for s in (-1, 1):
        g = face.moved(chain(T(0, s*thick/2, 0), rot("x", 90)))
        m.join(g if s < 0 else g.flipped())
    e, i = out, inset(out, .006)
    m.join(loops([[(x, y, z_) for x, z_ in r] for r, y in ((i, -thick/2), (e, -thick/2+.006), (e, thick/2-.006), (i, thick/2))], mat, smooth=False))
    r = lambda g, y: [(x, y, zz+z) for x, zz in P.rounded(win[0]+2*g, win[1]+2*g, .05+g, few(8, 3))]
    t = thick/2
    m.join(loops([r(.032, -t+.002), r(.028, -t-.007), r(0, -t-.007), r(0, t+.007), r(.028, t+.007), r(.032, t-.002)][few(0, 1):few(6, 5)], GREY))
    m.add(r(.001, 0), [tuple(range(len(r(0, 0))))], "glass")
    for s in (-1, 1):
        m.join(P.box(w-.03, .006, .07, stripe, 0, (0, s*(t+.001), h*.5)))
        if fine():
            m.join(P.box(w-.05, .006, .20, STEEL, .002, (0, s*(t+.001), .13)))
            for x in np.linspace(-w/2+.07, w/2-.07, 4) if not LEAN else ():
                for zz in (.05, .21):
                    m.join(P.cyl(.006, .003, DARK, 6).turned("x", -90*s).at(float(x), s*(t+.004), zz))
            for zz in (h*.42, h*.36, h*.30)[:few(3, 1)]:
                m.join(P.box(w*.7, .008, .018, mat, .003, (0, s*(t+.002), zz)))
            if flush:                                              # a cup let into the leaf, so it clears whatever the leaf slides past
                m.join(P.box(.10, .008, .30, STEEL, .002, (w*.40, s*(t+.002), h*.5))).join(P.box(.066, .008, .25, BLACK, 0, (w*.40, s*(t+.0045), h*.5))).join(P.box(.016, .008, .24, RED, .002, (w*.40, s*(t+.009), h*.5)))
            else:
                m.join(handle(.26, RED, .011, .042).turned("y", 90).turned("z", 90 if s > 0 else -90).at(w*.40, s*(t+.004), h*.5))
    return m


# ---------------------------------------------------------------- small things people touch
def mug(mat=RED):
    m = prims.lathe([(.033, 0), (.038, .008), (.040, .088), (.0365, .090), (.034, .086), (.031, .014), (0, .012)][::few(1, 2)], mat, few(18, 8))
    return m.join(P.tube([(.037, 0, .074), (.066, 0, .066), (.066, 0, .028), (.036, 0, .020)], .007, mat, few(8, 3), few(.02, 0)))


def kettle(mat=RED):
    m = P.lathe([(.085, 0), (.095, .012), (.097, .04), (.088, .085), (.066, .125), (.045, .140), (.045, .146), (.020, .156), (0, .158)][::few(1, 2)], mat, few(24, 12), cap0=True)
    m.join(P.lathe([(.008, .155), (.014, .165), (.014, .178), (0, .184)], BLACK, 12))
    m.join(P.tube([(.08, 0, .055), (.125, 0, .085), (.150, 0, .135)], .013, mat, 10, .04))
    for s in (-1, 1):
        m.join(P.box(.016, .022, .03, STEEL, .003, (0, s*.066, .125)))
    return m.join(P.tube([(0, -.066, .13), (0, -.070, .225), (0, .070, .225), (0, .066, .13)], .009, BLACK, 10, .05))


def pan(r=.10, h=.07):
    m = P.lathe([(r*.94, 0), (r, .008), (r, h), (r-.004, h), (r-.005, .010), (0, .008)], STEEL, 24, cap0=True)
    return m.join(P.box(.05, .024, .008, STEEL, .002, (r+.015, 0, h-.018))).join(P.box(.15, .024, .018, BLACK, .007, (r+.11, 0, h-.018)))


def plant(r=.07, seed=3, leaves=16):
    """Pot with a rim, soil and drooping leaves."""
    rng = np.random.default_rng(seed)
    m = P.lathe([(r*.72, 0), (r*.96, .105), (r*1.08, .106), (r*1.08, .128), (r*.96, .128), (r*.90, .112), (0, .118)], [CLAY]*5+[SOIL], 18, cap0=True)
    for k in range(leaves if not LEAN else min(leaves, 8)):
        a, ln, up = k*2.4+rng.uniform(-.3, .3), rng.uniform(.13, .22), rng.uniform(.5, 1.35)
        v = []
        for t in np.linspace(0, 1, few(6, 4)):
            d, z = ln*t*math.cos(up*.6), .112+ln*(t*math.sin(up)*1.2-.75*t*t)+.03*t
            w = .021*math.sin(math.pi*(.10+.88*t))
            for s, lift in ((-1, .35), (0, 0), (1, .35)):
                v.append((d*math.cos(a)-s*w*math.sin(a), d*math.sin(a)+s*w*math.cos(a), z+w*lift))
        g = Mesh().add(v, [(3*i+j, 3*i+j+1, 3*i+j+4, 3*i+j+3) for i in range(len(v)//3-1) for j in range(2)], (LEAF, LEAF2)[k % 2], smooth=True)
        m.join(g).join(g.flipped())
    return m


def curtain(w, h, mat="canvas", folds=5, amp=.028, rail=None):
    """Cloth hung in folds from rings on a rail: top at z = h, along X. rail: (x0, x1) of the bar it slides on, with nothing holding its ends."""
    n, nz, h = folds*few(8, 4), few(6, 1), h+few(0, .016)
    m, ph, v = Mesh(), .6, []
    for j in range(nz+1):
        t = j/nz                                                   # 0 at the hem
        for i in range(n+1):
            u = i/n
            a = 2*math.pi*folds*u
            wide = 1+.05*(1-t)*math.sin(3*u+1)
            v.append(((u-.5)*w*wide+.010*math.sin(a+ph+2*(1-t)), amp*(1-.35*t)*(math.sin(a)+.22*math.sin(a*.5+3*(1-t))), h*t+.006*math.sin(a*.5)*(1-t)))
    f = [(j*(n+1)+i, j*(n+1)+i+1, (j+1)*(n+1)+i+1, (j+1)*(n+1)+i) for j in range(nz) for i in range(n)]
    m.add(v, f, mat, smooth=True)
    m.join(m.flipped())
    if rail:
        m.join(P.rod((rail[0], 0, h+few(.022, .004)), (rail[1], 0, h+few(.022, .004)), .009, STEEL, few(10, 6)))
    if fine() and not LEAN:
        for k in range(folds):
            x = (-.5+(k+.25)/folds)*w
            t = np.linspace(0, 2*math.pi, 11)
            m.join(P.tube([(x, amp*.4*(1-math.cos(q))*.5+.014*math.sin(q), h+.016+.022*math.cos(q)) for q in t], .0025, STEEL, 6))
    return m


def towel(w=.24, h=.42, mat=ORANGE, seed=0):
    """Folded over a bar along X at z = 0, wall at y = -0.05: the long side hangs in front."""
    rng = np.random.default_rng(seed)
    ph, v, n = rng.uniform(0, 6, 3), [], few(12, 4)
    prof = [(-.018, -h*.55), (-.017, -h*.3), (-.015, -.02), (-.008, .012), (.004, .013), (.014, -.01), (.018, -h*.35), (.020, -h*.7), (.019, -h)][::few(1, 2)]
    for j, (y, z) in enumerate(prof):
        for i in range(n+1):
            u = i/n-.5
            low = min(1, abs(z)/h*1.5)
            v.append((u*w*(1-.04*low), y+.006*low*math.sin(9*u+ph[0]+z*4), z+.008*low*math.sin(4*u+ph[1])))
    g = Mesh().add(v, [(j*(n+1)+i, j*(n+1)+i+1, (j+1)*(n+1)+i+1, (j+1)*(n+1)+i) for j in range(len(prof)-1) for i in range(n)], mat, smooth=True)
    return g.join(g.flipped())


def wall_bar(length, stand=.05, mat=STEEL, r=.008):
    """Bar along X on brackets, wall at y = 0, bar at z = 0."""
    m = P.rod((-length/2, stand, 0), (length/2, stand, 0), r, mat, 10)
    for x in np.linspace(-length/2+.03, length/2-.03, max(2, round(length/.7)+1)):
        m.join(P.box(.016, stand, .016, mat, .003, (float(x), stand/2, 0))).join(P.cyl(.018, .006, mat, 16).turned("x", -90).at(float(x), 0, 0))
    for x in (-length/2, length/2):
        m.join(P.lathe([(r*1.5*math.cos(t), r*1.5*math.sin(t)) for t in np.linspace(-1.57, 1.57, 5)], mat, 10).at(x, stand, 0))
    return m


def extinguisher():
    """Extinguisher in its wall bracket: wall at y = 0, foot on a small shelf at z = 0. Swap P.extinguisher when the kit has a better one."""
    m = P.extinguisher().turned("z", 180).at(0, .105, .016)
    m.join(P.box(.13, .012, .56, STEEL, .004, (0, .006, .27))).join(P.box(.13, .17, .014, STEEL, .004, (0, .095, .008)))
    for z in (.13, .35):
        a = np.linspace(-.25, math.pi+.25, 13)
        m.join(loops([[(r*math.cos(t), .105+r*math.sin(t), zz) for t in a]+[(q*math.cos(t), .105+q*math.sin(t), zz) for t in a[::-1]] for zz, r, q in ((z, .083, .078), (z+.03, .083, .078))], BLACK, True, True, False))
        for s in (-1, 1):
            m.join(P.box(.012, .095, .03, BLACK, .002, (s*.081, .05, z+.015)))
        m.join(P.box(.045, .02, .036, STEEL, .004, (0, .193, z+.015)))
    return m


def _flat(w, h, mat):
    return Mesh().add([(-w/2, -h/2, 0), (w/2, -h/2, 0), (w/2, h/2, 0), (-w/2, h/2, 0)], [(0, 1, 2, 3)], mat)


def gauge(r=.05):
    """Round dial facing +Y, back at y = 0."""
    m = prims.lathe([(r, 0), (r, .022), (r*.93, .028), (r*.86, .026), (r*.86, .018)][::few(1, 2)], STEEL, few(24, 14))
    m.join(P.cyl(r*.88, .002, WHITE, 24).at(z=.018) if not LEAN else prims.lathe([(r*.88, .020), (0, .020)], WHITE, 8))
    if fine():
        for k in range(0, 9, few(1, 4)):
            t = math.radians(225-270*k/8)
            m.join(P.box(r*.16, r*.045, .001, INK) if not LEAN else _flat(r*.16, r*.06, INK).moved(chain(rot("z", math.degrees(t)), T(r*.70, 0, .0208))))
        g = P.slab([(-r*.18, -r*.04), (r*.62, -r*.012), (r*.62, r*.012), (-r*.18, r*.04)], .0212, .0222, RED)
        m.join(g.turned("z", 70)).join(P.cyl(r*.10, .004, INK, few(10, 5)).at(z=.021))
    return m.turned("x", -90)


def valve(r=.07, mat=RED):
    """Hand wheel facing +Y on its spindle, spindle foot at y = 0."""
    m = P.lathe([(r+.009*math.cos(t), .055+.009*math.sin(t)) for t in np.linspace(0, 2*math.pi, few(9, 6))], mat, 26)
    for k in range(3):
        m.join(P.rod((0, 0, .052), (r*math.cos(2.094*k), r*math.sin(2.094*k), .055), .006, mat, 8))
    m.join(P.cyl(.016, .064, STEEL, 12)).join(P.lathe([(.034, 0), (.034, .012), (.024, .016), (.022, .034), (.016, .036)], BRASS, 16))
    return m.turned("x", -90)


def pipe(points, r, mat, corner=.1, ends=(True, True), wide=None):
    """Pipe with a bolted collar where it meets a wall or a machine at each end."""
    if LEAN and r < .05:
        m = P.tube(points, r, mat, 7, corner)
    else:
        m = P.tube(points, r, mat, 12, corner)
    for on, a, b in ((ends[0], points[0], points[1]), (ends[1], points[-1], points[-2])):
        if on:
            w = wide or r
            m.join(P.lathe([(r+w, 0), (r, .030)], STEEL, 7 if r < .06 else 12) if LEAN else F.collar(r, STEEL, wide), P.between(a, b))
    return m


# ---------------------------------------------------------------- bedding: kept in functions of its own, a shared version is coming
def mattress(length, width, h=.12, mat=LINEN):
    """On z = 0, along X, wall at y = 0."""
    m = F.pad(length, width, h, mat, .035, 0, 0, 1, 2) if LEAN else pad(length, width, h, mat, .035, few(.012, 0), 0, 3, 7)
    m = m.at(0, width/2, h/2)
    if fine() and not LEAN:
        for z in (.025, h-.025):                                   # piping
            m.join(P.tube([(x, y, z) for x, y in P.rounded(length+.002, width+.002, .045, 3)+P.rounded(length+.002, width+.002, .045, 3)[:1]], .005, SHEET, 6).at(0, width/2, 0))
    return m


def pillow(w=.34, d=.52, h=.12, mat=SHEET):
    """Soft pillow lying on z = 0, centred."""
    n, k = few(12, 5), few(14, 6)
    top, low = [], []
    for j in range(k+1):
        for i in range(n+1):
            x, y = 2*i/n-1, 2*j/k-1
            f = (max(0, 1-abs(x)**2.6)*max(0, 1-abs(y)**2.6))**.5
            px, py = x*w/2*(1-.07*(1-y*y)*abs(x)), y*d/2*(1-.05*(1-x*x)*abs(y))
            dent = .22*math.exp(-5*(x*x+y*y))
            top.append((px, py, h*f*(1-dent)+.004*math.sin(7*x+3*y)*f))
            low.append((px, py, 0))
    f = [(j*(n+1)+i, j*(n+1)+i+1, (j+1)*(n+1)+i+1, (j+1)*(n+1)+i) for j in range(k) for i in range(n)]
    m = Mesh().add(top, f, mat, smooth=True)
    return m if LEAN else m.join(Mesh().add(low, [q[::-1] for q in f], mat, smooth=True))


def blanket(length, width, drop=.16, mat=BLUE, seed=0, turn=.16, both=False):
    """Blanket over a bed along X with its top at z = 0, wall at y = 0: tucked in at the wall, hanging over the open side,
    its head end (towards -X) folded back to show the sheet."""
    rng = np.random.default_rng(seed)
    ph, nx = rng.uniform(0, 6, 6), few(22, 4)
    def surface(us, x0, x1, lift, grow=0.0):
        v = []
        for i in range(nx+1):
            t = i/nx
            x = x0+(x1-x0)*t
            for u in us:                                           # 0 at the wall, 1 at the open edge, then down
                if u < 0:
                    k = -u/.5
                    y = .002-grow-.010*math.sin(min(1, k*3)*math.pi/2)-.009*k*math.sin(15*x+ph[4])
                    z = lift+.004-.012*min(1, k*4)-drop*k*(1+.05*math.sin(5*x+ph[5]))
                elif u <= 1:
                    y = .01+u*(width-.005)
                    z = lift+.006+.012*math.sin(math.pi*min(1, u*1.05))+.005*math.sin(4*u+9*x+ph[0])+.004*math.sin(15*x+3*u+ph[1])
                    z = max(z, lift+.004)
                else:
                    k = (u-1)/.5
                    y = width+.010+grow+.010*math.sin(min(1, k*3)*math.pi/2)+.009*k*math.sin(17*x+ph[2])+.005*k*math.sin(31*x+ph[3])
                    z = lift+.004-.012*min(1, k*4)-drop*k*(1+.05*math.sin(5*x+ph[4]))
                v.append((x, y, z))
        n = len(us)
        g = Mesh().add(v, [(i*n+j, (i+1)*n+j, (i+1)*n+j+1, i*n+j+1) for i in range(nx) for j in range(n-1)], mat, smooth=True)
        return g if LEAN else g.join(g.flipped())
    us = [0, 1, 1.06, 1.5] if LEAN else [0, .15, .3, .45, .6, .75, .88, .96, 1, 1.03, 1.08, 1.16, 1.27, 1.38, 1.5]
    if both:
        us = [1-u for u in us[:0:-1] if u > 1]+us
    m = surface(us, -length/2, length/2, 0)
    mat = SHEET                                                    # the sheet folded back over the top
    fold = surface(([-.44]+us[1:-1] if both else us[:-1])+[1.44], -length/2-.01, -length/2+turn, .014, .006)
    roll = P.tube([(-length/2-.004, .015, .012), (-length/2-.006, width*.5, .022), (-length/2-.004, width-.005, .012), (-length/2-.004, width+.018, -.012), (-length/2-.004, width+.022, -drop*.8)], .010, SHEET, few(8, 5), few(.03, 0))
    return m.join(fold).join(roll)


def reading_light():
    """Small lamp on an arm, wall at y = 0."""
    m = P.cyl(.032, .014, GREY, 18).turned("x", -90).join(P.tube([(0, .01, 0), (0, .06, .02), (0, .10, -.01)], .006, STEEL, 8, .03))
    return m.join(P.lathe([(.018, .05), (.032, .012), (.034, 0)], CABINET, 18, cap0=True).turned("x", 25).at(0, .108, -.045)).join(P.cyl(.029, .004, "lightwarm", 16).turned("x", 25).at(0, .112, -.043))


def bunk(length=1.95, width=.75, levels=2, first=.40, gap=.90, cover=BLUE, drawers=True, wall=None, head=None):
    """Bunks along X with the wall at y = 0, in one frame from floor to ceiling: mattress, bedding, guard rail, curtain on rings, drawers, ladder.
    wall: function (height) -> how far the wall lies behind y = 0 there, on a curved hull. head: height of the top board."""
    m, wall = Mesh(), wall or (lambda z: 0.0)
    top = head or first+(levels-1)*gap+.88
    lg = length+.05
    for x in (-length/2-.0125, length/2+.0125):                       # end boards, shaped to the wall
        zs = np.linspace(0, top, few(9, 4))
        ol = [(width+.02, 0), (width+.02, top-.05), (width-.03, top)]+[(-max(0, wall(z)-.012), z) for z in zs[::-1]]
        m.join(P.slab(ol, -.0125, .0125, CABINET).moved(np.array([[0, 0, 1, x], [1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 0, 1.0]])))
        if fine():
            m.join(P.tube([(x, width+.02, .01), (x, width+.02, top-.05), (x, width-.03, top)], .0135, GREY, 8, .02))
    for k in range(levels):
        z, back = first+k*gap, max(0, wall(first+k*gap)-.01)
        m.join(P.box(length, width+back, .05, CABINET, 0, (0, (width-back)/2, z-.025)))
        m.join(P.box(length, .024, .15, CABINET, .008, (0, width+.008, z-.005)))
        bed = mattress(length-.03, width-.055+back*.7).at(0, -back*.7, z)
        m.join(bed)
        t = z+.126
        m.join(blanket(length*.68, width-.050, .11, cover if k % 2 == 0 else ORANGE, k).at(length*.145, 0, t))
        m.join(pillow(.36, width*.74, .13).at(-length/2+.22, width/2, t-.006))
        if back > .04:
            m.join(P.box(length-.03, back*.6, .02, SHEET, .005, (0, -back*.55, t-.006)))
        if fine():
            m.join(handle(length*.36, STEEL, .013, .20).at(length*.10, width+.008, z+.068))
            r = z+gap-.075 if k < levels-1 else top-.10
            c = curtain(.30, r-z-.19, folds=5).at(-length/2+.19, width-.028, z+.168)
            m.join(c).join(P.rod((-length/2, width-.028, r), (length/2, width-.028, r), .009, STEEL, 10))
            for x in (-length/2, length/2):
                m.join(P.cyl(.020, .010, STEEL, 16).turned("y", 90 if x < 0 else -90).at(x, width-.028, r))
            m.join(reading_light().at(-length/2+.10, -max(0, wall(z+.5)) if back else 0, z+.50))
    if drawers:
        back = max(0, wall(.2)-.03)
        m.join(P.box(length, width+back-.05, first-.13, CABINET, 0, (0, (width-back-.05)/2, .08+(first-.13)/2)))
        m.join(P.box(length, width-.10, .08, DARK, 0, (0, (width-.10)/2, .04)))
        n = max(2, round(length/.65))
        for j in range(n):
            m.join(drawer(length/n, first-.15, CABINET).turned("z", 180).at(-length/2+length*(j+.5)/n, width-.05, .085+(first-.13)/2))
    if levels > 1:
        x, zt = length/2-.17, first+(levels-1)*gap+.30
        for s in (-1, 1):
            m.join(P.tube([(x+s*.13, width+.035, first+.02), (x+s*.13, width+.055, first+.06), (x+s*.13, width+.055, zt-.05), (x+s*.13, width+.02, zt), (x+s*.13, width+.008, zt-.03), (x+s*.13, width+.008, zt-.25)], .012, RED, few(10, 6), few(.03, 0)))
        for z in np.arange(first+.12, zt-.12, .235):
            m.join(P.rod((x-.13, width+.055, float(z)), (x+.13, width+.055, float(z)), .011, RED, few(10, 6)))
    return m


# ---------------------------------------------------------------- furniture; back against -Y unless said, front +Y
def panel_door(w, h, mat=CABINET, pull=RED, hinges=True):
    """Cupboard door standing out along +Y from y = 0, centred, with a bow handle, a pressed field and two hinges."""
    m = P.box(w-.008, .018, h-.008, mat, .004, (0, .009, 0))
    if fine():
        low = h > 1
        tall = h > .7
        z = 0 if low else (h/2-.09 if not tall else h*.30)
        if tall:
            m.join(handle(.14, pull, .006, .032).turned("y", 90).turned("z", 90).at(w/2-.055, .018, z))
        else:
            m.join(handle(min(.14, w*.4), pull, .006, .030).turned("x", -90).at(0, .018, h/2-.055))
        if w > .3 and h > (.7 if LEAN else .4):
            if LEAN:
                m.join(P.box(w-.11, .003, h-(.14 if tall else .24), mat, .0012, (0, .0195, 0 if tall else -.05)))
                return m
            m.join(P.ring(P.rounded(w-.11, h-(.14 if tall else .24), .02, 2), P.rounded(w-.122, h-(.152 if tall else .252), .018, 2), 0, .003, mat).turned("x", -90).at(0, .017, 0 if tall else -.05))
        for zz in (-h/2+.07, h/2-.07) if hinges else ():
            m.join(P.cyl(.006, .05, STEEL, 8).at(-w/2+.004, .016, zz-.025))
    return m


def cupboard(w, d, h, z=0, doors=2, mat=CABINET, handle=RED, back=0.0, sink=None):
    """Carcass with doors on +Y. From the floor it stands on a dark plinth; hung (z > 1) it has a light rail below. back: extra depth to a wall further off."""
    kick = .09 if z < .2 else 0
    if sink:                                                     # (x0, x1, y0, y1) of the bowl sunk into it
        a, b, c, e = sink
        m = P.box(w, d+back, h-kick-.2, mat, .006, (0, (d-back)/2, z+kick+(h-kick-.2)/2))
        for x0, x1, y0, y1 in ((-w/2, a, -back, d), (b, w/2, -back, d), (a-.01, b+.01, -back, c), (a-.01, b+.01, e, d)):
            m.join(P.box(x1-x0, y1-y0, .21, mat, 0, ((x0+x1)/2, (y0+y1)/2, z+h-.105)))
    else:
        m = P.box(w, d+back, h-kick, mat, .006, (0, (d-back)/2, z+kick+(h-kick)/2))
    if kick:
        m.join(P.box(w-.02, d-.05, kick+.01, DARK, 0, (0, (d-.05)/2, z+kick/2)))
    dw = w/doors
    if not fine():
        return m
    for k in range(doors):
        m.join(panel_door(dw, h-kick-.012, mat, handle).at(-w/2+dw*(k+.5), d, z+kick+(h-kick)/2))
    if z > 1:
        m.join(P.box(w-.02, .02, .03, mat, .004, (0, d-.02, z-.015)))
    elif h > 1.6:
        for x in (-w/2+.06, w/2-.06):                                # stays to the wall above a tall one
            m.join(P.box(.03, .05, .06, STEEL, .004, (x, .025, z+h+.028)))
    return m


def counter(w, d, z, t=.035, mat=WORKTOP, holes=(), back=0.0):
    """Worktop with rounded front edge, top at z, wall at y = 0. holes: outlines cut through."""
    ol = [(-w/2, -back), (w/2, -back), (w/2, d), (-w/2, d)]
    b = .006
    m = loops([[(x, y, zz) for x, y in inset(ol, i)] for i, zz in ((0, z-t), (0, z-b), (b*.3, z-b*.3), (b, z))], mat, True)
    return m.join(P.sheet(inset(ol, b), [list(h) for h in holes], z, mat))


def basin(w=.40, d=.30, deep=.15):
    """Sunk bowl with a rolled rim on z = 0, centred."""
    r = lambda g, z: [(x, y, z) for x, y in P.rounded(w+2*g, d+2*g, .05+g if g > -.05 else .02, 4)]
    m = loops([r(.014, 0), r(.012, .004), r(.002, .004), r(-.004, -.004), r(-.014, -deep+.03), r(-.030, -deep)], STEEL)
    m.join(Mesh().add(r(-.030, -deep), [tuple(range(len(r(0, 0))))], STEEL))
    return m.join(P.lathe([(.026, 0), (.024, .003), (.014, .002), (0, -.002)], DARK, 16).at(0, 0, -deep+.0015))


def tap():
    m = P.lathe([(.026, 0), (.026, .006), (.017, .012), (.015, .05), (.012, .055)], STEEL, 16)
    m.join(P.tube([(0, 0, .05), (0, 0, .24), (0, .14, .24), (0, .14, .20)], .0105, STEEL, 10, .06))
    return m.join(P.rod((.016, 0, .032), (.075, 0, .050), .006, STEEL, 8))


def galley(w=2.0, d=.55, upper=True, back=0.0):
    """Worktop with a sunk sink, hob, kettle, mugs on hooks and a towel rail. The wall is at y = 0, or `back` behind it at worktop height.
    upper=False leaves the wall free for windows."""
    n = max(2, round(w/.55))
    sx, kx = w*.24, -w*.20
    m = cupboard(w, d-.045, .885, 0, n, handle=DARK, back=max(0, back-.04), sink=(sx-.205, sx+.205, d/2-.156, d/2+.156) if fine() else None)
    hole = [(x+sx, y+d/2) for x, y in P.rounded(.408, .308, .05, 4)]
    m.join(counter(w+.02, d, .92, holes=[hole] if fine() else (), back=back))
    if upper:
        m.join(cupboard(w, .32, .55, 1.45, n))
    if not fine():
        return m
    m.join(basin().at(sx, d/2, .92)).join(tap().at(sx, .07-back*.4, .92))
    m.join(P.box(w, .012, .16, STEEL, .003, (0, -back+.006, 1.0)))
    # hob: two rings under a glass top, knobs in front, a fiddle rail so nothing slides off
    m.join(P.box(.46, .36, .008, BLACK, .003, (kx, d/2, .924)))
    for x in (-.11, .11):
        for r in (.085, .055):
            g = P.lathe([(r, 0), (r-.004, 0)], pal("#8A4030", .5), 28).flipped()
            m.join(g.at(kx+x, d/2, .9285))
        m.join(P.lathe([(.017, 0), (.017, .010), (.013, .016), (0, .016)], DARK, 14).turned("x", -90).at(kx+x*.6, d-.002, .895))
    m.join(kettle().turned("z", 205).at(kx-.125, d/2, .928)).join(pan().turned("z", 15).at(kx+.115, d/2, .928))
    for x in (kx-.26, kx+.26):
        m.join(P.rod((x, d/2-.17, .92), (x, d/2-.17, .965), .005, STEEL, 8)).join(P.rod((x, d/2+.17, .92), (x, d/2+.17, .965), .005, STEEL, 8)).join(P.rod((x, d/2-.18, .962), (x, d/2+.18, .962), .005, STEEL, 8))
    # wall: bar with mugs on hooks
    zb, x0, x1 = (1.33, -w*.44, w*.02) if upper else (1.075, -w*.48, -w*.02)
    yb = .035-back
    if upper:
        m.join(P.box(w-.1, .035, .022, GREY, .004, (0, .26, 1.438))).join(P.box(w-.14, .022, .006, "light", 0, (0, .26, 1.425)))
        m.join(wall_bar(x1-x0, .04).at((x0+x1)/2, 0, zb))
        for k, c in enumerate(("#B8923A", "#8F8E88", "#E4DDD2", "#9A2F22", "#4C5E7C")[:max(3, int((x1-x0)/.14))]):
            x = x0+.08+k*.13
            m.join(P.tube([(x, .040, zb+.009), (x, .048, zb-.004), (x, .044, zb-.030), (x, .056, zb-.030)], .0025, STEEL, 6, .006))
            m.join(mug(pal(c, .4)).turned("z", 90).turned("x", 90).at(x, .035, zb-.078).moved(T(0, .01, 0)))
    else:
        for k, c in enumerate(("#B8923A", "#8F8E88", "#E4DDD2")):         # mugs stand in a fiddled tray
            m.join(mug(pal(c, .4)).turned("z", 40+k*50).at(w*.44, .10+k*.125, .935))
        m.join(P.box(.13, .42, .012, "wood", .003, (w*.44, .225, .926))).join(P.ring(P.rounded(.14, .43, .02, 2), P.rounded(.128, .418, .016, 2), 0, .035, "wood").at(w*.44, .225, .92))
    m.join(plant().at(w*.42 if upper else -w*.45, (d*.40), .92))
    # towel over a rail on the cupboard front
    m.join(wall_bar(.36, .05).at(sx, d-.028, .80)).join(towel(.24, .40).at(sx+.02, d+.022, .80))
    return m


def table(w=.75, d=1.1, stools=4):
    """Round-cornered table on a bolted column, stools round it, two mugs and a tablet."""
    ol = P.rounded(w, d, .07, few(5, 2))
    m = loops([[(x, y, z) for x, y in inset(ol, i)] for i, z in ((.006, .72), (0, .726), (0, .754), (.006, .76))[few(0, 1):]], "wood", True, True)
    m.join(P.box(w*.6, d*.6, .02, STEEL, .004, (0, 0, .711)))
    m.join(P.lathe([(.20, 0), (.20, .010), (.07, .022), (.045, .05), (.045, .66), (.09, .70)], STEEL, few(24, 12)))
    if fine():
        for x, y, _ in K.round_about(.165, 6) if not LEAN else ():
            m.join(P.cyl(.010, .008, DARK, 6).at(x, y, .013))
    if d > 1.4:
        m.join(P.box(.06, d*.55, .05, STEEL, .01, (0, 0, .68)))
    for k in range(stools):
        x, y = (-1, 1)[k % 2]*(w/2+.26), (0 if stools < 3 else (-1, 1)[k//2]*d*.27)
        m.join(stool().at(x, y))
    if fine():
        m.join(mug(RED).turned("z", 50).at(-w*.22, d*.18, .76))
        if not LEAN:
            m.join(mug(WHITE).turned("z", 200).at(w*.24, -d*.10, .76))
        m.join(tablet().turned("z", 12).at(.02, -d*.28, .76))
    return m


def tablet():
    return P.box(.25, .18, .010, BLACK, .003, (0, 0, .005)).join(P.box(.215, .15, .001, pal("#1F5A57", .2), 0, (0, 0, .0104)))


def stool():
    m = P.lathe([(.16, 0), (.16, .008), (.06, .022), (.028, .05), (.026, .36), (.10, .395), (.12, .40)] if not LEAN else [(.16, 0), (.16, .010), (.03, .04), (.03, .36), (.12, .40)], STEEL, few(24, 12))
    m.join(P.lathe([(.10, .398), (.155, .405), (.172, .425), (.172, .450), (.155, .468), (.10, .474), (0, .470)][::few(1, 2)], BLUE, few(28, 14)))
    if fine() and not LEAN:
        m.join(P.lathe([(.171, .435), (.175, .438), (.171, .441)], RUSSET, 28))
        for x, y, _ in K.round_about(.135, 4) if not LEAN else ():
            m.join(P.cyl(.009, .006, DARK, 6).at(x, y, .010))
    return m


def boot(side=1, mat=DARK):
    """One suit boot on z = 0, heel at y = 0, toe to +Y: thick sole, ankle strap, open top."""
    t = np.linspace(0, 2*math.pi, few(18, 12), endpoint=False)
    def ring(z, back, front, w):
        v = []
        for a in t:
            c, s = math.cos(a), math.sin(a)
            e = 2/2.6
            u = math.copysign(abs(s)**e, s)
            v.append((w/2*math.copysign(abs(c)**e, c)*(1-.10*max(0, u)**2), (back+front)/2+(front-back)/2*u, z))
        return v
    rows = [ring(0, .004, .292, .108), ring(.028, .0, .298, .114), ring(.030, .006, .290, .104), ring(.055, .004, .288, .104), ring(.085, .004, .262, .100),
            ring(.110, .008, .200, .096), ring(.140, .012, .150, .094), ring(.20, .008, .140, .100), ring(.29, .0, .146, .112), ring(.305, -.002, .148, .114), ring(.303, .008, .138, .096), ring(.20, .020, .128, .080)]
    m = loops(rows, [BLACK, BLACK]+[mat]*7+[GREY]+[BLACK], True, True) if not LEAN else loops([rows[k] for k in (0, 3, 5, 7, 9, 11)], [BLACK, mat, mat, mat, BLACK], True, True)
    if fine():
        for z, f in ((.150, .150), (.235, .142)):
            m.join(P.box(.112, .020, .024, GREY, .004, (0, f-.004, z)))
        m.join(P.box(.02, .012, .032, STEEL, .003, (side*.045, .162, .15)))
    return m


def boots(mat=DARK):
    return Mesh().join(boot(-1, mat).at(-.075)).join(boot(1, mat).at(.075))


def helmet(shell=WHITE, stripe=pal("#B8452A")):
    """Suit helmet standing on z = 0, facing +Y: round shell, gold visor in a rim, orange-red stripe, lamp and neck ring."""
    r, c = .165, .185
    m = P.lathe([(r*math.cos(a), c+r*math.sin(a)) for a in np.linspace(-1.0, math.pi/2, few(13, 7))], shell, 28)
    m.join(P.lathe([(.105, 0), (.118, .004), (.118, .022), (.108, .028), (.108, .040), (.092, .050)], STEEL, 28, cap0=True))
    def at(th, ph, q):
        return (q*math.sin(th)*math.cos(ph), q*math.cos(th)*math.cos(ph), c+q*math.sin(ph))
    n, k = few(12, 8), few(8, 5)
    v = []
    for j in range(k+1):
        for i in range(n+1):
            x, y = 2*i/n-1, 2*j/k-1
            x, y = x*math.sqrt(1-y*y*.35), y*math.sqrt(1-x*x*.35)       # soft corners
            v.append(at(x*1.12, .10+y*.52, r+.006+.010*max(0, 1-x*x)*max(0, 1-y*y)))
    m.add(v, [(j*(n+1)+i+1, j*(n+1)+i, (j+1)*(n+1)+i, (j+1)*(n+1)+i+1) for j in range(k) for i in range(n)], pal("#6A4A20", .12, .8), smooth=True)
    edge = [i for i in range(n+1)]+[j*(n+1)+n for j in range(1, k+1)]+[k*(n+1)+i for i in range(n-1, -1, -1)]+[j*(n+1) for j in range(k-1, 0, -1)]
    m.join(P.tube([v[i] for i in edge+edge[:1]], .008, GREY, few(8, 5)))
    pts = [[(x, r_*math.cos(p), c+r_*math.sin(p)) for p in np.linspace(.75, math.pi-.1, 16)] for x, r_ in ((-.028, math.sqrt((r+.003)**2-.028**2)), (.028, math.sqrt((r+.003)**2-.028**2)))]
    m.add(pts[0]+pts[1], [(k_, 16+k_, 17+k_, k_+1) for k_ in range(15)], stripe, smooth=True)
    for s in (-1, 1):
        m.join(P.lathe([(.040, 0), (.040, .014), (.032, .020), (.012, .020), (0, .017)], GREY, 18).turned("y", 90*s).at(s*(r-.006), -.005, c))
    return m


def suit(boots_on=False):
    """Empty pressure suit on a hanger, its hook at y = 0 on the wall, facing +Y. Neck at z = 1.52, legs end at 0.42."""
    body, soft, plate = pal("#8C8D8A", .85), pal("#77787A", .9), pal("#D9D5CB", .55)
    n = few(18, 10)
    def tube_(rows, mat, wave=0.0):
        t = np.linspace(0, 2*math.pi, n, endpoint=False)
        return loops([[(cx+rx*math.cos(a)*(1+wave*math.sin(5*a+z*9)), cy+ry*math.sin(a)*(1+wave*math.sin(4*a+z*7)), z) for a in t] for z, cx, cy, rx, ry in rows], mat, True, True)
    y = .17
    m = tube_([(.80, 0, y, .165, .105), (.88, 0, y, .170, .11), (.98, 0, y, .155, .10), (1.12, 0, y, .175, .11), (1.30, 0, y, .195, .115), (1.42, 0, y, .165, .10), (1.49, 0, y, .105, .085), (1.52, 0, y, .092, .085)][::few(1, 2)]+([(1.52, 0, y, .092, .085)] if LEAN else []), body, .02)
    m.join(P.lathe([(.088, 1.51), (.104, 1.512), (.104, 1.535), (.090, 1.54), (.082, 1.52)], STEEL, 24).at(0, y, 0))
    m.join(P.tube([(0, .0, 1.80), (0, .02, 1.83), (0, .07, 1.79), (0, y, 1.60), (0, y, 1.47)], .006, STEEL, 8, .03)).join(P.box(.06, .012, .10, STEEL, .003, (0, .006, 1.80)))
    for s in (-1, 1):
        m.join(tube_([(.42, s*.092, y, .066, .074), (.44, s*.092, y, .074, .080), (.56, s*.092, y, .070, .078), (.62, s*.092, y, .080, .088), (.68, s*.092, y, .074, .080), (.84, s*.088, y, .084, .098)][few(0, 1)::few(1, 2)], body, .035))
        arm = [(s*.175, y, 1.38), (s*.225, y, 1.28), (s*.238, y+.005, 1.10), (s*.236, y+.03, .92), (s*.232, y+.05, .82)]
        m.join(P.tube(arm, .058, body, few(14, 7), few(.10, 0)))
        m.join(P.lathe([(.060, 0), (.066, .004), (.066, .022), (.060, .026)][few(0, 1):few(4, 3)], STEEL, 18, not LEAN, not LEAN).moved(P.between(arm[-1], arm[-2])))
        m.join(pad(.085, .070, .15, soft, .028).at(s*.230, y+.055, .745))
        m.join(pad(.16, .19, .10, plate, .045).turned("y", s*28).at(s*.195, y, 1.405))
        m.join(pad(.115, .05, .16, plate, .022).at(s*.092, y+.078, .63))
    m.join(pad(.27, .07, .25, plate, .03).at(0, y+.105, 1.27)).join(pad(.30, .10, .44, plate, .04).at(0, y-.115, 1.22))
    if LEAN:
        return m.join(P.box(.10, .008, .06, BLACK, 0, (.05, y+.142, 1.32))).join(P.box(.03, .012, .03, RED, 0, (-.055, y+.144, 1.33))).join(P.box(.03, .012, .03, YELLOW, 0, (-.055, y+.144, 1.28)))
    if fine():
        m.join(P.box(.10, .008, .06, BLACK, .003, (.05, y+.142, 1.32))).join(P.box(.085, .002, .045, pal("#2E8A6A", .3), 0, (.05, y+.147, 1.32)))
        for k, c in enumerate((RED, YELLOW)):
            m.join(P.lathe([(.016, 0), (.016, .012), (.012, .016), (0, .016)], c, 14).turned("x", -90).at(-.055, y+.138, 1.33-.05*k))
        m.join(P.tube([(.09, y+.13, 1.20), (.15, y+.13, 1.12), (.19, y+.02, 1.16), (.12, y-.10, 1.24)], .013, DARK, 10, .06))
        m.join(P.lathe([(.158, .955), (.164, .96), (.164, .99), (.158, .995)], DARK, 24).moved(chain(T(0, y, 0), np.diag([1, .66, 1, 1.0]))))
    return m


def suit_locker(w=.56, d=.46, h=1.9, back=0.0):
    """Open suit locker: helmet on the shelf, suit on its hook, boots in a tray, a net pocket on the side."""
    m = Mesh()
    for s in (-1, 1):
        m.join(P.box(.022, d+back, h, CABINET, .005, (s*(w/2-.011), (d-back)/2, h/2)))
        m.join(P.box(.032, .022, h, GREY, .006, (s*(w/2-.016), d-.004, h/2)))
    m.join(P.box(w-.02, .012, h, SHADOW, 0, (0, .006, h/2)))
    for z, t in ((.05, .10), (h-.022, .044)):
        m.join(P.box(w-.03, d+back, t, CABINET, .005, (0, (d-back)/2, z)))
    m.join(P.box(w-.03, d-.02, .03, GREEN, .005, (0, d/2, h-.42)))
    if not fine():
        return m
    m.join(P.box(w-.06, .02, .03, STEEL, .004, (0, d-.02, h-.39)))
    m.join(helmet().at(0, d*.50, h-.405))
    m.join(suit().moved(chain(T(0, .012, -.42), np.diag([.84, .95, 1, 1]))))
    tray = P.ring(P.rounded(.40, d-.06, .03, 3), P.rounded(.385, d-.075, .025, 3), 0, .035, DARK).at(0, d/2, .10)
    m.join(tray).join(boots().at(0, .06, .103))
    m.join(P.box(w*.6, .010, .012, "lightwarm", .002, (0, d-.05, h-.442)))
    return m


def locker(w=.5, d=.5, h=1.95, stripe=GREEN):
    """Tall locker: vents, a latch you can grab, a stripe, a card frame and a sloping top nothing is left on."""
    m = P.box(w, d, h-.10, CABINET, .006, (0, d/2, .08+(h-.10)/2)).join(P.box(w-.02, d-.05, .09, DARK, 0, (0, (d-.05)/2, .045)))
    m.join(P.slab([(0, 0), (d, 0), (0, .09)], -w/2, w/2, CABINET).moved(np.array([[0, 0, 1, 0], [1, 0, 0, 0], [0, 1, 0, h-.02], [0, 0, 0, 1.0]])))
    if not fine():
        return m
    zc, dh = .08+(h-.10)/2, h-.12
    m.join(P.box(w-.012, .018, dh, CABINET, .004, (0, d+.009, zc)))
    for z0 in (h*.86, .26):
        for k in range(few(5, 3)):
            m.join(P.box(w*.5, .008, .010, SHADOW, 0, (0, d+.0165, z0-k*.028))).join(P.box(w*.5, .012, .006, CABINET, 0, (0, d+.021, z0+.009-k*.028)))
    m.join(P.box(w-.014, .004, .07, stripe, 0, (0, d+.019, h*.70)))
    m.join(P.box(.05, .012, .17, STEEL, .005, (w/2-.075, d+.022, h*.52))).join(P.box(.030, .004, .11, SHADOW, 0, (w/2-.075, d+.0285, h*.53)))
    m.join(handle(.10, RED, .006, .026).turned("y", 90).turned("z", 90).at(w/2-.075, d+.028, h*.53))
    for z in (.2, h*.5, h-.2):
        m.join(P.cyl(.008, .07, STEEL, 10).at(-w/2+.006, d+.014, z))
    m.join(P.ring(P.rounded(.10, .05, .006, 2), P.rounded(.088, .038, .004, 2), 0, .004, STEEL).turned("x", -90).at(-w*.12, d+.018, h*.62))
    return m


def crate(color="#2F5A47", s=1.2, h=1.15):
    """The kit's cargo crate in fewer faces: ribbed box with corner posts, a lid lip, a plate and handles."""
    m = P.box(s, s, h, pal(color, .6), .025, (0, 0, h/2)).join(P.box(s+.03, s+.03, .05, DARK, 0, (0, 0, h-.01))).join(P.box(s+.03, s+.03, .08, DARK, 0, (0, 0, .04)))
    for x in (-1, 1):
        for y in (-1, 1):
            m.join(P.box(.07, .07, h, "darkmetal", 0, (x*(s/2-.02), y*(s/2-.02), h/2)))
    for y in (-1, 1):
        m.join(handle(.24, DARK).turned("x", -90*y).at(-.2, y*s/2, h*.62))
    return m


def tote(w, d, h, color, seed=0):
    """Storage box with a lipped lid, side grips and a slot for a card, front +Y, standing on z = 0, centred."""
    c = pal(color, .65)
    r = lambda g, k=.02: P.rounded(w-2*g, d-2*g, max(.006, k-g*.5), few(2, 1))
    if LEAN:
        q = lambda g, z: [(-w/2+g, -d/2+g, z), (w/2-g, -d/2+g, z), (w/2-g, d/2-g, z), (-w/2+g, d/2-g, z)]
        m = loops([q(.022, 0), q(.006, h-.05), q(0, h-.045), q(.003, h)], c, False, True, False)
        return m.join(P.box(w*.34, .008, .026, SHADOW, 0, (0, d/2-.010, h*.62)))
    m = loops([[(x, y, z) for x, y in r(g)] for g, z in ((.022, 0), (.018, .006), (.008, h-.045), (.0, h-.040), (.0, h-.012), (.004, h-.004), (.012, h))], c, True, True)
    m.join(P.box(w*.34, .008, .026, SHADOW, .003, (0, d/2-.010, h*.62)))
    if h > .16:
        m.join(P.box(w*.30, .004, .045, STEEL, .001, (0, d/2-.014, h*.30)))
    return m.join(P.box(.03, .012, .035, DARK, .003, (w*.36, d/2-.002, h-.035))).join(P.box(.03, .012, .035, DARK, .003, (-w*.36, d/2-.002, h-.035)))


def rack(w=1.2, d=.4, h=1.8, n=4, fill=True, seed=1):
    """Open shelves on slotted posts: storage boxes, tins and rolls behind a yellow bar on every shelf."""
    rng, m = np.random.default_rng(seed), Mesh()
    for x in (-w/2, w/2):
        for y in (.02, d-.02):
            m.join(P.box(.032, .032, h, GREY, few(.004, 0), (x, y, h/2)))
            if fine() and not LEAN:
                m.join(P.box(.055, .055, .008, GREY, .002, (x, y, .004)))
        for a, b in (((x, .02, .10), (x, d-.02, .50)), ((x, d-.02, h-.5), (x, .02, h-.1))):
            m.join(P.rod(a, b, .006, STEEL, few(8, 4)))
    m.join(P.box(w, .014, .06, GREY, .003, (0, .01, h-.04)))
    for k in range(n):
        z = .12+k*(h-.2)/n
        if LEAN:
            m.join(P.box(w-.03, d, .034, STEEL, 0, (0, d/2, z-.013)))
        else:
            m.join(P.box(w-.03, d, .008, STEEL, 0, (0, d/2, z))).join(P.box(w-.03, .010, .035, STEEL, .002, (0, d-.003, z-.012))).join(P.box(w-.03, .010, .035, STEEL, .002, (0, .003, z-.012)))
        if not (fine() and fill):
            continue
        x, end, room = -w/2+.035, w/2-.035, (h-.2)/n-.06
        while x < end-.14:
            kind = rng.random()
            c = ("#2F5A47", "#A39A84", "#D9D4C6", "#B5602F", "#3F6EA3")[int(rng.integers(5))]
            bw = min(float(rng.uniform(.24, .40))*few(1, 1.7), end-x)
            if kind < few(.62, .80) and bw > .2:
                m.join(tote(bw-.02, d*.86, min(room, float(rng.uniform(.17, .30))), c).at(x+bw/2, d/2, z+.004))
            elif kind < few(.82, .90):                                         # tins
                r = .043
                for i in range(max(1, int(bw/few(.095, .13)))):
                    for j in range(few(2, 1)):
                        if LEAN:
                            r = .056
                            m.join(P.lathe([(r, 0), (r, .130), (r*.96, .142), (0, .140)], [pal(c, .5), STEEL, STEEL], 7).at(x+.07+i*.13, d-.09, z+.004))
                            continue
                        t = P.lathe([(r, 0), (r+.002, .003), (r, .008), (r, .105), (r+.002, .110), (r-.004, .112), (r-.006, .107), (0, .107)], [STEEL, STEEL, pal(c, .5), STEEL, STEEL, STEEL, STEEL], 14)
                        m.join(t.at(x+.05+i*.095, d-.07-j*.10, z+.004))
            else:                                                    # rolls lying front to back
                r = min(.055, room/3)
                for i, j in ((0, 0), (1, 0), (.5, 1))[:few(3, 2)]:
                    if (i+1)*2*r < bw:
                        m.join(P.lathe([(r*.35, 0), (r, 0), (r, d*.8), (r*.35, d*.8), (r*.35, 0)], [SHEET, pal(c, .9), SHEET, SHADOW], few(16, 10)).turned("x", -90).at(x+r+i*2*r, .04, z+.004+r+j*1.74*r))
            x += bw+.012
        m.join(P.rod((-w/2, d+.004, z+.10), (w/2, d+.004, z+.10), .008, YELLOW, 8))
    return m


def fuse_shelf(n=8, w=.8):
    """Glass fuses in spring clips on a wall board, wall at y = 0. Same board as the Tern's engineer's bay."""
    m = P.box(w, .05, .62, DARK, .010, (0, .025, 1.35)).join(P.box(w-.04, .006, .58, pal("#2B2C2B", .7), .002, (0, .052, 1.35)))
    for k in range(n):
        x, z = (k % 4-1.5)*w/4.6, 1.5-(k//4)*.28
        m.join(P.cyl(.026, .135, "lightamber" if k % 5 else "lightwarm", 16).at(x, .1, z-.0675))
        for e in (-.085, .062):
            m.join(P.lathe([(.029, 0), (.031, .002), (.031, .021), (.029, .023)], STEEL, 16, True, True).at(x, .1, z+e))
            if fine():
                m.join(P.box(.030, .046, .014, BRASS, .002, (x, .077, z+e+.011)))
        if fine():
            m.join(P.box(.05, .003, .016, YELLOW, 0, (x, .056, z-.115)))
    if fine():
        for x in (-w/2+.02, w/2-.02):
            for z in (1.06, 1.64):
                m.join(P.cyl(.007, .004, STEEL, 6).turned("x", -90).at(x, .050, z))
        for x in (-w*.3, w*.3):                                     # cables down to the floor
            m.join(P.tube([(x, .030, 1.05), (x, .030, .02)], .014, BLACK, 10)).join(F.collar(.014, STEEL, .012).at(x, .030, .0)).join(P.box(.06, .008, .02, STEEL, .002, (x, .004, .6))).join(P.box(.036, .044, .02, STEEL, .002, (x, .022, .6)))
    return m.join(P.box(w, .012, .045, YELLOW, .002, (0, .054, 1.63)))


def unit(w=.6, d=.6, h=1.1, color="#C9C5BB", lamps=3, kind="plain", back=0.0):
    """A ship system in a frame, wall at y = 0, front +Y. kind: "cooler" has coils and a pump behind bars, "air" strapped bottles and
    filters, "shield" a stack of coils, "plain" a cabinet with a vented access panel. All carry gauges, lamps, a handle and pipes or cables to the wall."""
    c, y = pal(color, .5), d-.02
    m = P.box(w+.03, d+.02, .07, DARK, .010, (0, d/2, .035))
    if back > .02:                                                                            # the housing leans back with the hull
        m.join(P.slab([(0, .07), (d*.45, .07), (d*.45, .07+h), (-back, .07+h)], -w/2, w/2, c).moved(np.array([[0, 0, 1, 0], [1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 0, 1.0]])))
    else:
        m.join(P.box(w, d*.45+back, h, c, .012, (0, d*.225-back/2, .07+h/2)))                    # back half: closed housing
    base, ph = .07, h*.56                                                                     # working bay below, control panel above
    m.join(P.box(w, d-.02, h-ph, c, .012, (0, d/2-.01, base+ph+(h-ph)/2))).join(P.box(w, d-.02, .05, c, .008, (0, d/2-.01, base+.025)))
    if not fine():
        return m.join(P.box(w, d-.05, ph, DARK, 0, (0, d/2-.03, base+ph/2)))
    for s in (-1, 1):
        m.join(P.box(.035, .035, ph, c, .006, (s*(w/2-.0175), y-.0175, base+ph/2)))
    zb, zt, yb, big = base+.05, base+ph, d*.45, w > 1.1
    n = 1 if not big else 2
    if kind == "cooler":
        for i in range(n):
            x = (i-(n-1)/2)*w/n
            ww = w/n-.10
            step = few(.026, .05)
            for k in range(int(ww/step)):                            # fins with a coolant pipe looping through
                m.join(P.box(.004, .10, ph-.22, STEEL, 0, (x-ww/2+.013+k*step, yb+.055, zb+.15+(ph-.22)/2)))
            for k in range(4):
                z = zb+.18+k*(ph-.28)/3
                m.join(P.rod((x-ww/2, yb+.055, z), (x+ww/2, yb+.055, z), .011, COPPER, few(10, 6)))
                if k < 3:
                    e = (1, -1)[k % 2]*ww/2
                    m.join(P.tube([(x+e, yb+.055, z), (x+e*1.10, yb+.055, z), (x+e*1.10, yb+.055, z+(ph-.28)/3), (x+e, yb+.055, z+(ph-.28)/3)], .011, COPPER, few(10, 6), few(.03, 0)))
            m.join(P.lathe([(.055, 0), (.062, .01), (.062, .10), (.05, .12), (.03, .125)], GREEN, 20, True, True).turned("y", 90).at(x-.09, yb+.09, zb+.07))
            m.join(P.cyl(.035, .07, STEEL, 16).turned("y", 90).at(x+.03, yb+.09, zb+.07)).join(P.tube([(x+.07, yb+.09, zb+.07), (x+.07, yb+.09, zb+.2)], .014, COPPER, 10))
    elif kind == "air":
        k = max(2, int((w-.12)/.17))
        for i in range(k):
            x, hh = (i-(k-1)/2)*(w-.12)/k, ph-.09
            r = min(.075, (w-.12)/k/2-.006)
            m.join(P.lathe([(r*.9, 0), (r, .012), (r, hh-.14), (r*.8, hh-.08), (r*.35, hh-.045), (r*.35, hh-.02)], (GREEN, CABINET)[i % 2], 20, True, True).at(x, yb+r+.02, zb+.004))
            m.join(P.cyl(.018, .035, BRASS, 12).at(x, yb+r+.02, zb+hh-.025))
        for z in (zb+ph*.25, zb+ph*.55):
            m.join(P.box(w-.07, .006, .03, YELLOW, .001, (0, yb+2*min(.075, (w-.12)/k/2-.006)+.026, z)))
    elif kind == "shield":
        for i in range(n*2 if w > .5 else 1):
            q = n*2 if w > .5 else 1
            x = (i-(q-1)/2)*(w-.08)/q
            r = min(.13, (w-.08)/q/2-.012, (d-yb)/2)
            m.join(P.cyl(r*.42, ph-.06, STEEL, 16).at(x, yb+r+.005, zb))
            for j in range(int((ph-.12)/few(.075, .15))):
                z = zb+.045+j*few(.075, .15)
                m.join(P.lathe([(r*.5, z-.02), (r*.92, z-.022), (r, z-.010), (r, z+.010), (r*.92, z+.022), (r*.5, z+.02)] if not LEAN else [(r*.45, z-.035), (r, z-.025), (r, z+.025), (r*.45, z+.035)], COPPER if j % 3 else pal("#2D4E73", .5), few(22, 14)).at(x, yb+r+.005, 0))
    else:
        for i in range(n):
            x, ww = (i-(n-1)/2)*w/n, w/n-.075
            m.join(P.box(ww, .018, ph-.075, c, .005, (x, y-.012, zb+.004+(ph-.06)/2)))
            for k in range(7):
                m.join(P.box(ww*.7, .012, .012, INK, 0, (x, y+.001, zb+.06+k*.032))).join(P.box(ww*.7, .014, .006, c, 0, (x, y+.003, zb+.069+k*.032)))
            for a in (-1, 1):
                for z in (zb+.035, zt-.045):
                    m.join(P.cyl(.009, .005, STEEL, few(6, 4)).turned("x", -90).at(x+a*(ww/2-.022), y-.003, z))
            m.join(P.box(ww, .012, ph, SHADOW, 0, (x, y-.03, base+ph/2)))
    # control panel: dials, lamps, switches, handle
    zp = base+ph+(h-ph)/2
    m.join(P.box(w-.07, .008, h-ph-.07, pal("#3E3F3E", .6), .003, (0, d-.018, zp)))
    g = min(.045, (h-ph)*.13)
    for i in range(few(2, 1 if w < .5 else 2) if w < 1 else 3):
        m.join(gauge(g).at(-w/2+.10+i*g*2.5, d-.014, zp+(h-ph)*.16))
    for k in range(lamps):
        m.join(P.lathe([(.010, 0), (.010, .004), (.006, .008), (0, .009)], ("lightgreen", "lightgreen", "lightamber")[k % 3], few(12, 7)).turned("x", -90).at(w/2-.075-k*.045, d-.014, zp+(h-ph)*.22))
    for k in range(few(4, 3)):
        x = w/2-.075-k*.045
        if not LEAN:
            m.join(P.cyl(.008, .004, STEEL, 10).turned("x", -90).at(x, d-.014, zp+(h-ph)*.06))
        m.join(P.rod((x, d-.012, zp+(h-ph)*.06), (x, d+.010, zp+(h-ph)*.06+(.010 if k % 3 else -.010)), .003, STEEL, few(6, 4)))
    m.join(handle(min(.5, w*.5), YELLOW).turned("x", -90).at(0, d-.012, zp-(h-ph)*.26))
    # pipes or cables from the top into the wall
    zz = base+h
    for x, r, mat in ((-w*.28, .026, COPPER), (-w*.10, .026, COPPER)) if kind in ("cooler", "air") else ((-w*.25, .016, BLACK), (-w*.10, .016, BLACK), (.03, .016, RED)):
        m.join(pipe([(x, d*.30, zz), (x, d*.30, zz+.14), (x, -back, zz+.14)], r, mat, .07))
    if kind == "cooler":
        m.join(valve(.05).at(-w*.28, d*.30+.018, zz+.10))
    m.join(P.box(w*.42, d*.30, .05, GREY, .010, (w*.22, d*.35, zz+.022)))
    return m


# ---------------------------------------------------------------- cockpit
def lean_seat():
    """The kit seat's shape for a ship that has six of them: cushions between bolsters, headrest on two bars, belts, arms, sprung legs on rails."""
    m = pad(.36, .47, .10, "canvas", .035, .012).at(0, .03, .47).join(pad(.35, .10, .60, "canvas", .035).turned("x", 10).at(0, -.24, .82))
    m.join(pad(.27, .11, .18, "leather", .04).turned("x", 8).at(0, -.34, 1.30)).join(P.box(.50, .52, .03, STEEL, .008, (0, .02, .405))).join(P.box(.50, .03, .66, STEEL, .008).turned("x", 10).at(0, -.305, .81))
    for s in (-1, 1):
        m.join(pad(.09, .48, .12, "leather", .035).at(s*.215, .03, .474)).join(pad(.09, .13, .58, "leather", .035).turned("x", 10).at(s*.21, -.225, .82))
        m.join(P.rod((s*.07, -.30, 1.05), (s*.07, -.335, 1.25), .008, STEEL, 6)).join(P.box(.04, .008, .52, LINEN, 0).turned("x", 10).at(s*.08, -.182, .85)).join(P.box(.045, .014, .05, STEEL, .003).turned("x", 10).at(s*.08, -.170, .78))
        m.join(pad(.06, .30, .035, "leather", .015).at(s*.29, .02, .70)).join(P.tube([(s*.265, -.12, .42), (s*.29, -.10, .52), (s*.29, -.08, .685)], .013, STEEL, 6))
        for a, b in ((-.18, .20), (.20, -.18)):
            m.join(P.rod((s*.17, a, .05), (s*.17, b, .39), .015, DARK, 6))
        m.join(P.cyl(.028, .02, STEEL, 10).turned("y", 90).at(s*.17-.01, .01, .22)).join(P.box(.05, .60, .035, DARK, .005, (s*.17, .0, .018)))
    m.join(P.rod((-.17, .01, .22), (.17, .01, .22), .012, STEEL, 6))
    return m.join(P.lathe([(.034, 0), (.034, .010), (.024, .014), (.024, .020), (0, .020)], [STEEL]*3+[RED], 12).at(0, .10, .525))


def pilot_seat():
    """The kit seat with a russet headrest and a canvas map pocket behind."""
    if LEAN and fine():
        m = lean_seat()
    else:
        m = P.seat(cushion="canvas", trim="leather")
        for s in (-1, 1) if fine() else ():                        # side plates carry the back, blocks carry the arms, tabs the slide bar
            m.join(P.slab([(-.25, .39), (-.14, .39), (-.29, .70), (-.36, .70)], s*.247-.006, s*.247+.006, STEEL).moved(np.array([[0, 0, 1, 0], [1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 0, 1.0]])))
            m.join(P.box(.04, .05, .03, STEEL, .004, (s*.257, -.16, .41))).join(P.box(.02, .05, .03, STEEL, .002, (s*.10, .265, .378)))
    if fine():
        e = .046 if LEAN else 0                                    # the lean seat's back plate lies further forward
        m.join(P.box(.34, .03, .24, "canvas", .01).turned("x", 10).at(0, -.37+e, .72))
        m.join(P.box(.2, .012, .24, GREEN, 0).turned("x", 10).at(-.04, -.380+e, .86))
    return m


def dash(ship, screens, at, w=1.7, h=.36, depth=.4, levers=0, floor=None):
    """Instrument board facing aft (-Y) with a brown glare shield. at: middle of its lower edge.
    screens: names, port to starboard. Each is its own part, screen_<name>, so the interface can draw on it."""
    names, screens = screens, len(screens)
    x0, y0, z0 = at
    ins = ship.inside
    tilt = 14
    face = lambda x, z, out=0.0: chain(T(x0+x, y0, z0), rot("x", -tilt), T(0, -out, z))
    ins.join(P.box(w, .05, h, pal("#3E3F3E", .6), .01), face(0, h/2))
    ins.join(pad(w+.06, depth, .06, "leather", .028, 0, 0, 3, 7).at(x0, y0+depth/2-.06, z0+h+.02))
    if floor is not None:
        ins.join(P.box(w, .05, z0-floor+.02, pal("#6A6A66", .7), 0, (x0, y0+.18, (z0+floor)/2+.01)))
        ins.join(P.box(w-.02, .22, .02, pal("#6A6A66", .7), 0, (x0, y0+.09, z0+.012)))              # underside of the board
        if fine():
            for x in np.linspace(-w/2+.05, w/2-.05, max(3, round(w/.55)+1)):
                ins.join(P.box(.012, .012, z0-floor, DARK, 0, (x0+float(x), y0+.153, (z0+floor)/2)))
    sw, sh = .3, .22
    for k in range(screens):
        x = (k-(screens-1)/2)*(sw+.1)
        ins.join(P.box(sw+.05, .03, sh+.05, BLACK, .008), face(x, h*.54, .03))
        p = ship.part(f"screen_{names[k]}", face(x, h*.54, .049)[:3, 3], where="inside")
        c = [(-sw/2, 0, -sh/2), (sw/2, 0, -sh/2), (sw/2, 0, sh/2), (-sw/2, 0, sh/2)]
        p.add(c, [(0, 1, 2, 3)], "screen", [[(0, 0), (1, 0), (1, 1), (0, 1)]])
        p.v = [tuple(q) for q in (np.asarray(p.v) @ rot("x", -tilt)[:3, :3].T)]
        ship.screen(f"screen_{names[k]}", p, (sw, sh))
    if fine():
        edge = screens*(sw+.1)/2+.05
        for s in (-1, 1):
            k = 0
            while edge+.05+k*.11 < w/2-.04 and k < 6:
                for r in (0, 1):
                    ins.join(gauge(.045), chain(face(s*(edge+.04+k*.11), h*.36+r*.12, .025), rot("z", 180)))
                k += 1
        for k in range(int(w/.09)):
            m = face(-w/2+.06+k*.09, .035, .025)
            ins.join(P.cyl(.009, .004, STEEL, 10).turned("x", 90), m).join(P.rod((0, 0, 0), (0, -.024, .008 if k % 3 else -.008), .0035, STEEL if k % 5 else RED, 8), m)


def pedals(ship, at):
    """Pair of rudder pedals hung from a bar, for the feet of whoever sits behind them. at: floor under the bar."""
    x, y, z = at
    ins = ship.inside
    ins.join(P.rod((x-.20, y, z+.24), (x+.20, y, z+.24), .012, STEEL, 10))
    for s in (-1, 1):
        ins.join(P.box(.02, .06, .28, GREY, .004, (x+s*.21, y+.01, z+.14))).join(P.rod((x+s*.09, y, z+.24), (x+s*.09, y-.05, z+.10), .010, STEEL, 10))
        ins.join(P.box(.10, .014, .16, DARK, .005).turned("x", -24).at(x+s*.09, y-.065, z+.115))
        for k in range(4):
            ins.join(P.box(.085, .006, .008, BLACK, .001).turned("x", -24).at(x+s*.09, y-.074+.013*(k-1.5), z+.112+.030*(k-1.5)))


def console(ship, at, levers=2, length=.9, h=.62):
    """Centre pedestal along Y with one lever per engine (each its own moving part), toggles, mug, clipboard."""
    x, y, z = at
    ins = ship.inside
    ins.join(P.box(.34, length, h, pal("#6A6A66", .6), .02, (x, y, z+h/2)))
    ins.join(P.box(.32, length*.6, .02, pal("#2E2F2E", .6), .005, (x, y+length*.18, z+h+.01)))
    for k in range(levers):
        lx = x+(k-(levers-1)/2)*.07
        p = ship.part(f"lever_{k+1}", (lx, y+length*.3, z+h), where="inside")
        p.join(P.rod((0, 0, 0), (0, 0, .17), .007, STEEL, 10)).join(pad(.045, .05, .042, YELLOW, .016, k=3).at(0, 0, .19))
        ship.moves(p, f"lever_{k+1}", turn=-50, axis="x")
    if fine():
        for r in range(2):
            for k in range(5):
                q = (x-.12+k*.06, y+.02+r*.07, z+h+.02)
                ins.join(P.cyl(.008, .004, STEEL, 10).at(*q)).join(P.rod(q, (q[0], q[1]+(.008 if (k+r) % 3 else -.008), q[2]+.028), .003, RED if (r, k) == (0, 4) else STEEL, 8))
        ins.join(P.box(.07*levers, .19, .004, BLACK, 0, (x, y+length*.3+.05, z+h+.021)))
        for k in range(levers-1):                                  # rib between the lever slots
            ins.join(P.box(.030, .19, .010, STEEL, .002, (x+(k-(levers-2)/2)*.07, y+length*.3+.05, z+h+.022)))
        ins.join(P.lathe([(.052, 0), (.052, .012), (.046, .014), (.046, .004)], BLACK, 20).at(x-.07, y-length*.3, z+h)).join(mug(WHITE).turned("z", -60).at(x-.07, y-length*.3, z+h+.002))
        ins.join(P.box(.29, length*.30, .005, pal("#2E2F2E", .6), .002, (x, y-length*.3, z+h+.001)))
        ins.join(gauge(.038).turned("x", 90).at(x+.075, y-length*.3, z+h+.003))
        for e in (-1, 1):
            for zz in (.12, h-.12):
                for yy in (-length*.36, length*.36):
                    ins.join(P.cyl(.008, .004, STEEL, 6).turned("y", 90*e).at(x+e*.170, y+yy, z+zz))
            ins.join(P.box(.006, length*.62, h*.42, pal("#5C5C58", .6), .002, (x+e*.171, y, z+h*.52)))


def stick(ship, name, at):
    """Side stick on a short post, moving like the Tern's: pitch at the base, roll in the grip. at: its base."""
    ship.inside.join(P.cyl(.03, .02, BLACK, 10).at(*at))
    a = ship.part(f"stick_pitch_{name}", at, where="inside")
    a.join(P.rod((0, 0, 0), (0, .01, .09), .009, STEEL, 6))
    ship.moves(a, "stick_pitch", turn=-14, axis="x", rest=.5)
    b = ship.part(f"stick_roll_{name}", (at[0], at[1]+.01, at[2]+.09), parent=a.name, where="inside")
    b.join(P.rod((0, 0, 0), (0, 0, .04), .009, STEEL, 6)).join(P.box(.035, .045, .1, BLACK, .012, (0, .002, .07)))
    ship.moves(b, "stick_roll", turn=100, axis="y", rest=.5)


def overhead(ship, at, w=.9, d=.45, up=.1):
    """Panel of toggles hung under the cab roof on four stays, tilted towards the seats. up: gap to the roof."""
    m = P.box(w, d, .06, pal("#2E2F2E", .6), .012)
    if fine():
        for j in range(few(4, 3)):
            for k in range(int(w/few(.08, .13))):
                red = (j*7+k*3) % 17 == 0
                q = (-w/2+.06+k*few(.08, .13), -d/2+.07+j*.1, -.030)
                m.join(P.cyl(.009, .004, STEEL, 10).at(q[0], q[1], q[2]-.004)).join(P.rod(q, (q[0], q[1]+(.010 if (j+k) % 3 else -.010), q[2]-.030), .0035, RED if red else STEEL, 8))
        for k, c in enumerate(("lightred", "lightgreen", "lightgreen", "lightamber")):
            m.join(P.box(.03, .012, .008, c, .002, (-w/4+k*.14, d/2-.03, -.031)))
    m = m.turned("x", 20)
    for x in (-w/2+.08, w/2-.08):
        for y in (-d/2+.05, d/2-.05):
            m.join(P.rod((x, y, y*.36), (x, y, up), .009, GREY, 10)).join(P.cyl(.022, .008, GREY, 14).at(x, y, up-.008))
    ship.inside.join(m.at(*at))


def grab(ship, at, length=.3, m=None):
    ship.inside.join(P.handle(length, YELLOW), chain(T(*at), m if m is not None else np.eye(4)))


# ---------------------------------------------------------------- room dressing
def ceiling_lights(ship, name, x, y0, y1, z, every=2.4, length=1.1, energy=1.0, color="#FFF4E0"):
    """Twin strips along the ceiling with a real lamp between each pair."""
    n = max(1, round((y1-y0)/every))
    for k in range(n):
        y = y0+(y1-y0)*(k+.5)/n
        for s in (-1, 1) if x else (0,):
            ship.inside.join(P.strip_light(min(length, (y1-y0)/n*.8), .1).at(s*x, y, z))
        ship.lamp(f"light_{name}_{k+1}", (0, y, z-.2), color, energy, max(5, every*2.2))


def strap_rail(ship, hull, s0, s1, z, inset=.16, sides=(1, -1), mat=GREEN):
    """Green rail with black studs along the hull lining."""
    n = max(1, round((s1-s0)/1.6))
    for side in sides:
        for k in range(n):
            a, b = s0+(s1-s0)*k/n, s0+(s1-s0)*(k+1)/n
            p = [(side*hull.half_width(s, z, inset), s-hull.o, z) for s in (a+.03, b-.03)]
            m = P.between(*p)
            ln = float(np.linalg.norm(np.subtract(*p)))
            ship.inside.join(P.box(.035, .1, ln, mat, .008, (0, 0, ln/2)) if abs(m[2, 1]) > .5 else P.box(.1, .035, ln, mat, .008, (0, 0, ln/2)), m)
            if fine() and not LEAN:
                ship.inside.join(P.cyl(.025, .05, BLACK, 8).turned("y", -90*side).at(p[0][0], (p[0][1]+p[1][1])/2, z))
            elif fine():                                           # blocks that hold it off the wall
                for t in (.12, .88):
                    ship.inside.join(P.box(.07, .06, .06, DARK, 0, (p[0][0]*(1-t)+p[1][0]*t+side*.04, p[0][1]*(1-t)+p[1][1]*t, z)))


def strap(points, w=.045, mat=YELLOW):
    """Flat webbing pulled tight through points in the X-Z plane, with a ratchet on the middle run."""
    m = Mesh()
    for a, b in zip(points, points[1:]):
        ln = float(np.linalg.norm(np.subtract(b, a)))
        m.join(P.box(.005, w, ln+.004, mat, 0, (0, 0, ln/2)), P.between(a, b))
    return m


def rooms_leaf(ship, name, w, h, **k):
    """Swap the leaf rooms.partition() made for our own, with a window you can see through."""
    p = next(q for q in ship.parts if q.name == name)
    p.v, p.f = [], []
    p.join(leaf(w-.01, h-.01, **k))


def switch(lit="lightgreen"):
    """Wall switch box with a push button and its cable, back at y = 0, facing +Y."""
    m = P.box(.12, .045, .18, YELLOW, .008, (0, .0225, 0)).join(P.box(.10, .006, .16, DARK, .002, (0, .046, 0)))
    m.join(P.lathe([(.030, 0), (.030, .008), (.026, .012), (.026, .006)], STEEL, 20).turned("x", -90).at(0, .048, .025)).join(P.cyl(.024, .012, lit, 20, bevel=.003).turned("x", -90).at(0, .049, .025))
    return m.join(P.tube([(0, .02, .085), (0, .02, .24)], .009, BLACK, 8)).join(F.collar(.009, STEEL, .008).turned("x", 180).at(0, .02, .24))


def against(hull, s, z, side, m, inset=.15, deep=.0):
    """Put furniture with its back at y = 0 against the hull side. deep: how far off the wall."""
    x = side*(min(hull.half_width(s, z, inset), hull.half_width(s, z+1.6, inset))-deep)
    return m.turned("z", 90*side).at(x, s-hull.o, z)


def wall_gap(hull, s, z, inset=.15, deep=.0):
    """Function (height above z) -> how far the lining lies behind the back of furniture placed with against()."""
    x = min(hull.half_width(s, z, inset), hull.half_width(s, z+1.6, inset))-deep
    return lambda h: hull.half_width(s, z+h, inset)-x


# ---------------------------------------------------------------- lettering inside
_GLYPHS = {}


def letters(text, height, mat, font="Barlow-SemiBold.ttf"):
    """Flat lettering cut from the kit's font, centred on the origin and read from +Y (wall at y = 0)."""
    import os
    import bpy
    from shipkit.paint import FONTS
    if text not in _GLYPHS:
        cu = bpy.data.curves.new("sign", "FONT")
        cu.font = bpy.data.fonts.load(os.path.join(FONTS, font), check_existing=True)
        cu.body, cu.align_x, cu.align_y, cu.resolution_u = text, "CENTER", "CENTER", 1
        ob = bpy.data.objects.new("sign", cu)
        me = ob.to_mesh()
        v = np.array([tuple(q.co) for q in me.vertices])
        v[:, :2] -= (v[:, :2].min(0)+v[:, :2].max(0))/2
        f = []
        for p in me.polygons:
            i = list(p.vertices)
            a, b, c = v[i[0]], v[i[1]], v[i[2]]
            f.append(i if np.cross(b-a, c-a)[2] > 0 else i[::-1])
        ob.to_mesh_clear()
        bpy.data.objects.remove(ob)
        _GLYPHS[text] = v/np.ptp(v[:, 1]), f
    v, f = _GLYPHS[text]
    return Mesh().add([(-x*height, 0, y*height) for x, y, _ in v], f, mat)


def sign(text, height=.1, plate=GREEN, ink=WHITE):
    """Wall plate with a name on it, back at y = 0, facing +Y."""
    if not fine():
        return Mesh()
    m = letters(text, height, ink)
    a, b = m.bounds()
    return m.at(0, .017, 0).join(P.box(b[0]-a[0]+height*1.6, .015, height*2.1, plate, .004, (0, .0075, 0)))
