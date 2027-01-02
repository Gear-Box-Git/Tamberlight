"""Ready-made parts. All return a Mesh around the origin unless the comment says otherwise.
Everything thins itself out at lower detail."""
import math
import numpy as np
from .mesh import Mesh, T, rot, round_seg, fine, detail
from . import mats
from .mats import pal, STEEL, DARK, BLACK, YELLOW, RED, GREY, GREEN, WHITE


def box(sx, sy, sz, mat, bevel=0.0, at=(0, 0, 0)):
    """Box centred on `at`. bevel cuts the edges so they catch light; dropped at lower detail."""
    hx, hy, hz = sx/2, sy/2, sz/2
    m = Mesh()
    b = min(bevel, hx*.9, hy*.9, hz*.9) if fine() else 0
    if b <= 0:
        v = [(x, y, z) for z in (-hz, hz) for y in (-hy, hy) for x in (-hx, hx)]
        m.add(v, [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)], mat)
        return m.at(*at)
    v, idx = [], {}
    for sgx in (-1, 1):
        for sgy in (-1, 1):
            for sgz in (-1, 1):
                for ax in range(3):
                    p = [sgx*(hx-b), sgy*(hy-b), sgz*(hz-b)]
                    p[ax] = (sgx*hx, sgy*hy, sgz*hz)[ax]
                    idx[sgx, sgy, sgz, ax] = len(v)
                    v.append(p)
    f = []
    def face(ids):
        a, bb, c = (np.asarray(v[i]) for i in ids[:3])
        ids = list(ids)
        if np.dot(np.cross(bb-a, c-a), np.mean([v[i] for i in ids], 0)) < 0:
            ids.reverse()
        f.append(ids)
    S = (-1, 1)
    for ax in range(3):
        o = [k for k in range(3) if k != ax]
        for s in S:
            q = []
            for a, c in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                k = [0, 0, 0]
                k[ax], k[o[0]], k[o[1]] = s, a, c
                q.append(idx[(*k, ax)])
            face(q)
        for a in S:
            for c in S:
                k0, k1 = [0]*3, [0]*3
                k0[ax], k1[ax] = -1, 1
                k0[o[0]] = k1[o[0]] = a
                k0[o[1]] = k1[o[1]] = c
                face([idx[(*k0, o[0])], idx[(*k1, o[0])], idx[(*k1, o[1])], idx[(*k0, o[1])]])
    for a in S:
        for c in S:
            for d in S:
                face([idx[a, c, d, k] for k in range(3)])
    return m.add(v, f, mat).at(*at)


def between(a, b):
    """Transform whose +Z runs from a to b."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    z = (b-a)/np.linalg.norm(b-a)
    x = np.cross((0, 1, 0) if abs(z[1]) < .9 else (1, 0, 0), z)
    x /= np.linalg.norm(x)
    m = np.eye(4)
    m[:3, 0], m[:3, 1], m[:3, 2], m[:3, 3] = x, np.cross(z, x), z, a
    return m


def lathe(profile, mat, n=24, cap0=False, cap1=False, uv=None, arc=360, smooth=True):
    """Spin (radius, z) points round +Z. Points going up in z face outwards.
    mat may be a list with one name per ring. uv(z_index, turn 0..1) -> (u, v)."""
    n = round_seg(n, max(r for r, _ in profile), arc) if smooth else round_seg(n, 0)
    m = Mesh()
    full = arc >= 360
    cols = n if full else n+1
    a = [math.radians(arc)*k/n for k in range(cols)]
    v = [(r*math.cos(t), r*math.sin(t), z) for r, z in profile for t in a]
    for i in range(len(profile)-1):
        r0, r1 = profile[i][0], profile[i+1][0]
        for k in range(n):
            k1 = (k+1) % cols
            ids = [i*cols+k, i*cols+k1, (i+1)*cols+k1, (i+1)*cols+k]
            us = [uv(i, k/n), uv(i, (k+1)/n), uv(i+1, (k+1)/n), uv(i+1, k/n)] if uv else None
            if r0 < 1e-6:
                ids, us = [ids[0], ids[2], ids[3]], us and [us[0], us[2], us[3]]
            elif r1 < 1e-6:
                ids, us = ids[:3], us and us[:3]
            m.f.append((tuple(ids), mat[i] if isinstance(mat, list) else mat, smooth, us))
    m.v = v
    last = (len(profile)-1)*cols
    one = mat if not isinstance(mat, list) else mat[0]
    if cap0:
        m.f.append((tuple(range(cols))[::-1], one, False, None))
    if cap1:
        m.f.append((tuple(range(last, last+cols)), mat[-1] if isinstance(mat, list) else mat, False, None))
    return m


def cyl(r, h, mat, n=16, r2=None, bevel=0.0):
    """Closed cylinder standing on z = 0."""
    r2 = r if r2 is None else r2
    b = bevel if fine() else 0
    p = [(r-b, 0), (r, b), (r2, h-b), (r2-b, h)] if b else [(r, 0), (r2, h)]
    return lathe(p, mat, n, True, True)


def rod(a, b, r, mat, n=8):
    """Closed round bar from a to b."""
    return cyl(r, float(np.linalg.norm(np.subtract(b, a))), mat, n).moved(between(a, b))


def tube(points, r, mat, n=8, corner=0.0):
    """Pipe through points, rounding the corners."""
    p = [np.asarray(q, float) for q in points]
    if corner and detail() < 2:
        out = [p[0]]
        for i in range(1, len(p)-1):
            a, b = p[i-1]-p[i], p[i+1]-p[i]
            c = min(corner, np.linalg.norm(a)*.45, np.linalg.norm(b)*.45)
            a, b = p[i]+a/np.linalg.norm(a)*c, p[i]+b/np.linalg.norm(b)*c
            k = 5 if fine() else 2
            out += [(1-t)**2*a+2*t*(1-t)*p[i]+t*t*b for t in np.linspace(0, 1, k)]
        p = out+[p[-1]]
    n = round_seg(n, r)
    m = Mesh()
    rings, up = [], None
    for i, c in enumerate(p):
        d = (p[min(i+1, len(p)-1)]-p[max(i-1, 0)])
        d /= np.linalg.norm(d)
        if up is None:
            up = np.cross(d, (0, 0, 1) if abs(d[2]) < .9 else (1, 0, 0))
        up = up-d*np.dot(up, d)
        up /= np.linalg.norm(up)
        w = np.cross(d, up)
        rings.append([tuple(c+r*(math.cos(t)*up+math.sin(t)*w)) for t in np.linspace(0, 2*math.pi, n, endpoint=False)])
    f = [(i*n+k, i*n+(k+1) % n, (i+1)*n+(k+1) % n, (i+1)*n+k) for i in range(len(p)-1) for k in range(n)]
    m.add([q for ring in rings for q in ring], f, mat, smooth=True)
    e = (len(p)-1)*n
    m.f.append((tuple(range(n))[::-1], mat, False, None))
    m.f.append((tuple(range(e, e+n)), mat, False, None))
    return m


def slab(outline, z0, z1, mat, side=None, uv=None):
    """Flat plate from a counter-clockwise (x, y) outline. Must be convex or nearly so."""
    n = len(outline)
    v = [(x, y, z0) for x, y in outline]+[(x, y, z1) for x, y in outline]
    m = Mesh()
    m.v = [tuple(map(float, p)) for p in v]
    u = [uv(x, y) for x, y in outline] if uv else None
    m.f = [(tuple(range(n, 2*n)), mat, False, u), (tuple(range(n))[::-1], mat, False, u and u[::-1])]
    m.f += [((k, (k+1) % n, n+(k+1) % n, n+k), side or mat, False, None) for k in range(n)]
    return m


def sheet(outline, holes, z, mat):
    """Flat plate of any shape, seen from above, with holes. outline and each hole: (x, y) points."""
    import bpy  # noqa: F401  (makes mathutils importable)
    from mathutils import Vector
    from mathutils.geometry import delaunay_2d_cdt
    pts, edges = [], []
    for loop in [outline, *holes]:
        a = len(pts)
        pts += [Vector((float(x), float(y))) for x, y in loop]
        edges += [(a+i, a+(i+1) % len(loop)) for i in range(len(loop))]
    def inside(c, poly):
        odd = False
        for (x0, y0), (x1, y1) in zip(poly, poly[1:]+poly[:1]):
            if (y0 > c.y) != (y1 > c.y) and c.x < (x1-x0)*(c.y-y0)/(y1-y0)+x0:
                odd = not odd
        return odd
    v, _, f, *_ = delaunay_2d_cdt(pts, edges, [], 0, 1e-5)
    keep = []
    for t in f:
        p = [v[i] for i in t]
        c = sum(p, Vector((0, 0)))/len(p)
        if inside(c, outline) and not any(inside(c, h) for h in holes):
            keep.append(tuple(t) if (p[1]-p[0]).cross(p[2]-p[0]) > 0 else tuple(t)[::-1])
    return Mesh().add([(p.x, p.y, z) for p in v], keep, mat)


def rounded(w, h, r, k=4):
    """Rounded rectangle outline, counter-clockwise, centred."""
    k = k if fine() else 1
    out = []
    for cx, cy, a0 in ((w/2-r, h/2-r, 0), (-w/2+r, h/2-r, 90), (-w/2+r, -h/2+r, 180), (w/2-r, -h/2+r, 270)):
        out += [(cx+r*math.cos(math.radians(a0+90*i/k)), cy+r*math.sin(math.radians(a0+90*i/k))) for i in range(k+1)]
    return out


def crate_place(size=1.2, mat="pal:#D9A62E:0.6:0", eyes="pal:#A3A19C:0.35:0.9"):
    """Where one crate of real cargo is strapped down: a line on the floor and four lashing eyes. Draw no crate in a place for
    cargo: the game puts the real one there."""
    w, e = size+.04, size/2+.005
    m = ring(rounded(w+.05, w+.05, .05), rounded(w, w, .03), .0005, .004, mat)
    for a in (-1, 1):
        for b in (-1, 1):
            m.join(lathe([(0, .006), (.032, .006), (.036, .001)][::-1], eyes, 16).at(a*e, b*e, 0))
            m.join(tube([(a*e-.022, b*e, .004), (a*e-.018, b*e, .024), (a*e+.018, b*e, .024), (a*e+.022, b*e, .004)], .005, eyes, 6, .008))
    return m


def ring(outer, inner, z0, z1, mat):
    """Frame between two outlines with the same number of points."""
    n = len(outer)
    v = [(x, y, z) for z in (z0, z1) for o in (outer, inner) for x, y in o]
    f = []
    for k in range(n):
        j = (k+1) % n
        f += [(2*n+k, 2*n+j, 3*n+j, 3*n+k), (k, n+k, n+j, j), (k, j, 2*n+j, 2*n+k), (n+k, 3*n+k, 3*n+j, n+j)]
    return Mesh().add(v, f, mat)


# ---------------------------------------------------------------- engines
def bell(r, length, throat=.32, outer="darkmetal", hoops=5, n=40):
    """Rocket bell pointing down -Z, mouth at z = 0, throat at z = +length. Never a fan or intake."""
    k = 9 if fine() else 5 if detail() == 1 else 3
    pr = [(r*(throat+(1-throat)*(1-t)**.62), length*t) for t in np.linspace(0, 1, k)]
    m = lathe(pr, outer, n)
    m.join(lathe([(q*.965, z+.002) for q, z in pr], "throat", n).flipped())
    m.join(lathe([(r*.965, .002), (r, 0)], outer, n).flipped())
    m.join(cyl(r*throat, .02, "throat", n).at(z=length))
    if detail() < 2:
        for t in np.linspace(.08, .72, hoops):
            q = float(np.interp(length*t, [z for _, z in pr], [a for a, _ in pr]))
            w = length*.018
            m.join(lathe([(q, length*t-w), (q+w*1.5, length*t-w*.6), (q+w*1.5, length*t+w*.6), (q, length*t+w)], STEEL, n))
    m.join(cyl(r*throat*1.5, length*.28, "darkmetal", 20, r2=r*throat*1.1).at(z=length+.022))
    return m


def thruster_block(rows=2, cols=2, pitch=.2, r=.07):
    """Small thruster nozzles on a fairing, firing along +Z. Foot on z = 0."""
    from . import parts
    return parts.thrusters(cols, rows, pitch, r)


# ---------------------------------------------------------------- landing gear
def wheel(r=.45, w=.32, hub=GREY):
    """Tyre and hub, axle along X."""
    if detail() < 2 and r > .15:                                # small ones are for trolleys
        from . import parts
        return parts.wheel(r, w, hub)
    b = w*.28
    p = [(r*.62, -w/2), (r-b, -w/2), (r, -w/2+b), (r, w/2-b), (r-b, w/2), (r*.62, w/2)]
    m = lathe(p, "rubber", 28)
    h = [(0, -w*.30), (r*.3, -w*.32), (r*.34, -w*.2), (r*.54, -w*.18), (r*.62, -w/2)]
    m.join(lathe([(a, z) for a, z in h], hub, 28))
    m.join(lathe([(a, -z) for a, z in h], hub, 28).flipped())
    if fine():
        for k in range(6):
            t = math.radians(60*k)
            for s in (-1, 1):
                m.join(cyl(.025, .03, STEEL, 6).at(r*.22*math.cos(t), r*.22*math.sin(t), s*w*.32-.015))
    return m.turned("y", 90)


def gear_leg(length, wheels=2, r=.45, w=.32, strut=.09, track=None):
    """Leg hanging from its pivot at the origin; wheel bottoms at z = -length."""
    track = track or w*1.9
    if detail() < 2:
        from . import parts
        return parts.leg(length, r, w, strut, track, wheels=wheels)
    ax = -length+r
    m = cyl(strut*1.35, length*.45, pal("#D8D4CA", .5), 16, bevel=.01).at(z=-length*.45)
    m.join(cyl(strut, abs(ax)-length*.4, STEEL, 16).at(z=ax))
    m.join(rod((-track/2, 0, ax), (track/2, 0, ax), strut*.8, "darkmetal", 12))
    m.join(rod((-strut*2.2, 0, 0), (strut*2.2, 0, 0), strut*1.1, "darkmetal", 12))
    xs = [0] if wheels == 1 else [-track/2, track/2]
    for x in xs:
        m.join(wheel(r, w), T(x, 0, ax))
    if detail() < 2:                                            # torque links and brake pipe
        m.join(box(.05, .22, .05, DARK, .01, (0, .13, -length*.45)))
        m.join(rod((0, .24, -length*.45), (0, strut, ax+.15), .025, DARK, 6))
        m.join(tube([(strut*1.5, -strut, -.05), (strut*1.5, -strut, -length*.4), (strut*2, 0, ax+.05)], .012, BLACK, 6, .05))
    return m


def gear_pad(length, r=.5, strut=.12):
    """Leg with a wide foot, for VTOL makers."""
    m = cyl(strut*1.4, length*.5, YELLOW, 16, bevel=.01).at(z=-length*.5)
    m.join(cyl(strut, length*.5-.1, STEEL, 16).at(z=-length+.1))
    m.join(lathe([(r, 0), (r, .05), (r*.35, .16), (0, .16)], "darkmetal", 24, cap0=True).at(z=-length))
    return m


# ---------------------------------------------------------------- doors, windows, rails
def window(w, h, frame=STEEL, glass="glass", depth=.05, r=.06, bar=.05):
    """Window on the XY plane looking along +Z. Glass on z = 0, frame stands proud."""
    a, b = rounded(w, h, r), rounded(w-2*bar, h-2*bar, max(.01, r-bar*.4))
    m = ring(a, b, -depth/2, depth/2, frame)
    m.f.append((tuple(range(len(m.v), len(m.v)+len(b))), glass, False, None))
    m.v += [(x, y, 0.0) for x, y in b]
    if fine():
        for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            m.join(cyl(.008, .008, DARK, 6).at(x*(w/2-bar/2), y*(h/2-bar/2-.03), depth/2))
    return m


PROUD = .018                                             # nothing on a sliding leaf stands further out than this: it has to pass inside its wall


def _pull(s, t, at):
    """A cup let into the face of a leaf, with a bar across it to take hold of. s: which face, t: half the thickness, at: (x, z)."""
    w, h, deep = .070, .200, min(.016, t*.75)
    turn = lambda r, y: [(s*-x+at[0], s*y, z+at[1]) for x, z in r]
    edge, lip, hole = rounded(w+.024, h+.024, .020), rounded(w+.018, h+.018, .017), rounded(w, h, .012)
    rows = [turn(edge, t-.002), turn(edge, t+.0052), turn(lip, t+.0070), turn(hole, t+.0070), turn(hole, t-deep)]
    n, m = len(edge), Mesh()
    m.v = [p for r in rows for p in r]
    for i, mat in enumerate((STEEL, STEEL, STEEL, DARK)):
        m.f += [((i*n+k, (i+1)*n+k, (i+1)*n+(k+1) % n, i*n+(k+1) % n), mat, False, None) for k in range(n)]
    m.f.append((tuple(range(4*n, 5*n))[::-1], BLACK, False, None))
    m = m if _outward(m, n) else m.flipped()
    return m.join(rod((at[0], s*(t-.001), at[1]-h/2-.002), (at[0], s*(t-.001), at[1]+h/2+.002), .0075, RED, 10))


def _outward(m, n):
    """True if the flat lip of a cup faces away from the leaf."""
    a, b, c = (np.array(m.v[i]) for i in m.f[2*n][0][:3])
    return np.cross(b-a, c-a)[1]*a[1] > 0


def door_leaf(w, h, mat="lining", stripe=None, thick=.06, port=True, win=(.24, .34), wz=None, side=1):
    """Inside door, centred on X, standing on z = 0, facing -Y and +Y. It slides into its wall, so the pull is let into it and nothing
    stands further out than PROUD. The window goes right through. side: which edge the pull is near."""
    t, wz, pz = thick/2, wz or h*.74, h*.74
    out = [(-w/2, 0), (w/2, 0), (w/2, h), (-w/2, h)]
    within = lambda d: [(-w/2+d, d), (w/2-d, d), (w/2-d, h-d), (-w/2+d, h-d)]
    hole = lambda g: [(x, y+wz) for x, y in rounded(win[0]-2*g, win[1]-2*g, max(.01, .05-g))]
    pull = (side*min(w*.40, w/2-.055), h*.5)
    cup = [(x+pull[0], y+pull[1]) for x, y in rounded(.082, .212, .014)]
    m, bev = Mesh(), .008 if fine() else 0
    port = port and fine()
    face = lambda outline, holes, y: [sheet(outline, holes, y, mat).turned("x", 90)]
    for s in (-1, 1):
        def put(g, s=s):                                 # drawn for the face at -Y; the other is the same one turned over
            m.join(g if s < 0 else g.moved(np.diag([1.0, -1, 1, 1])))
        put(face(within(bev), ([hole(.01)] if port else [])+([cup] if fine() else []), t)[0])
        for z in (h*.25, pz):
            pw, ph = w*.78, h*.36
            if z == pz and port:
                o = [(x, y+pz) for x, y in ((-pw/2, -ph/2), (pw/2, -ph/2), (pw/2, ph/2), (-pw/2, ph/2))]
                i = [(x-math.copysign(.005, x), y-math.copysign(.005, y-pz)) for x, y in o]
                put(face(i, [hole(.01)], t+.010)[0])
                v = [(x, -y, z_) for r, y in ((o, t-.002), (o, t+.005), (i, t+.010)) for x, z_ in r]
                put(Mesh().add(v, [(4*j+k, 4*j+(k+1) % 4, 4*j+4+(k+1) % 4, 4*j+4+k) for j in (0, 1) for k in range(4)], mat))
            else:
                put(box(pw, .012, ph, mat, .005, (0, -(t+.004), z)))
        if stripe:                                       # ends at the rim of the cup instead of running across it
            x0, x1, rim = -w*.49, w*.49, .047
            for a, b in ((x0, pull[0]-rim), (pull[0]+rim, x1)) if fine() else ((x0, x1),):
                if b-a > .006:
                    put(box(b-a, .006, .07, stripe, 0, ((a+b)/2, -(t+.001), h*.5)))
        if fine():
            m.join(_pull(s, t, pull))
    edge = [(within(bev), -t), (out, -t+bev), (out, t-bev), (within(bev), t)] if bev else [(out, -t), (out, t)]
    v = [(x, y, z) for r, y in edge for x, z in r]
    m.add(v, [(4*j+k, 4*j+(k+1) % 4, 4*j+4+(k+1) % 4, 4*j+4+k)[::-1] for j in range(len(edge)-1) for k in range(4)], mat)
    if port:
        rim = [(hole(-.006), t+.008), (hole(-.006), t+.0145), (hole(-.003), t+.0165), (hole(.022), t+.0165), (hole(.024), t+.0145)]
        rows = [(r, -y) for r, y in rim]+[(r, y) for r, y in rim[::-1]]
        n = len(rows[0][0])
        v = [(x, y, z) for r, y in rows for x, z in r]
        m.add(v, [(j*n+k, j*n+(k+1) % n, (j+1)*n+(k+1) % n, (j+1)*n+k) for j in range(len(rows)-1) for k in range(n)], STEEL)
        m.add([(x, 0, z) for x, z in hole(.020)], [tuple(range(n))], "glass")
    return m


def door_frame(w, h, depth=.14, mat=GREY, bar=.09):
    """Frame for a w x h opening, standing on z = 0, opening along Y."""
    m = box(bar, depth, h+bar, mat, .012, (-w/2-bar/2, 0, (h+bar)/2))
    m.join(box(bar, depth, h+bar, mat, .012, (w/2+bar/2, 0, (h+bar)/2)))
    return m.join(box(w+.03, depth-.002, bar-.001, mat, .012, (0, 0, h+(bar-.001)/2)))      # let into the posts, or light shows at the corners


def rail(points, r=.02, mat=YELLOW, posts=True, floor=None):
    """Handrail through points; posts drop to `floor` height (or 1 m)."""
    m = tube(points, r, mat, 8, .08)
    if posts:
        for p in points:
            m.join(rod((p[0], p[1], floor if floor is not None else p[2]-1.0), p, r*.9, mat, 8))
    return m


def handle(length=.25, mat=YELLOW, r=.014, stand=.05):
    """Grab handle along X, standing out along +Z from z = 0."""
    from . import fittings
    return fittings.handle(length, mat, r, stand)


def steps(rise, run, width, n, tread="grate", side=YELLOW, rails=True):
    """Open stair going up along +Y from the origin to (0, run, rise)."""
    m = Mesh()
    for i in range(n):
        m.join(box(width, run/n*1.05, .035, tread, .005, (0, run*(i+.5)/n, rise*(i+1)/n-.018)))
    for s in (-1, 1):
        x = s*(width/2+.02)
        m.join(slab([(0, -.04), (run, rise-.16), (run, rise), (0, .12)], -.02, .02, side)
               .moved(np.array([[0, 0, 1, x], [1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 0, 1.0]])))
        if rails:
            m.join(rail([(x, .1, .95), (x, run-.05, rise+.9)], .018, side, False))
            m.join(rod((x, .1, .05), (x, .1, .95), .015, side))
            m.join(rod((x, run-.05, rise-.1), (x, run-.05, rise+.9), .015, side))
    return m


def ladder(height, width=.42, mat=RED, every=.3, back=None):
    """Ladder standing on the origin, rungs along X, climbed from the -Y side."""
    from . import fittings
    return fittings.ladder(height, width, mat, every, back)


def strip_light(length, width=.12, mat="light"):
    """Ceiling light along Y, face down, top on z = 0."""
    return box(width+.05, length+.05, .04, GREY, .008, (0, 0, -.02)).join(box(width, length, .012, mat, 0, (0, 0, -.045)))


def nav_light(mat="lightred", r=.06):
    """Lamp on z = 0 facing +Z."""
    m = cyl(r*1.3, .025, DARK, 16)
    return m.join(lathe([(r, .025), (r*.85, .06), (r*.4, .085), (0, .09)], mat, 12))


# ---------------------------------------------------------------- things people use
def crate(color="#2F5A47", s=1.2, h=1.15):
    """Cargo crate standing on the origin."""
    c = pal(color, .6)
    m = box(s, s, h, c, .025, (0, 0, h/2))
    if detail() < 2:
        for x in (-1, 1):
            for y in (-1, 1):
                m.join(box(.07, .07, h+.02, "darkmetal", .01, (x*(s/2-.02), y*(s/2-.02), h/2)))
        m.join(box(s*.96, s*.96, .03, DARK, .01, (0, 0, h+.005)))
    if fine():
        for y in (-1, 1):
            m.join(box(.22, .01, .16, pal("#D9D4C6", .8), 0, (.2, y*(s/2+.004), h*.62)))
            m.join(handle(.24, DARK).turned("x", 90 if y < 0 else -90).at(-.2, y*s/2, h*.62))
    return m


def seat(frame=STEEL, cushion="cloth", trim="leather", arms=True):
    """Pilot or crew seat facing +Y, feet on z = 0, hip point near (0, 0, 0.52)."""
    from . import fittings
    return fittings.seat(frame, cushion, trim, arms)


def extinguisher():
    """Fire extinguisher in its wall bracket. Stands on z = 0, back towards +Y: the bracket's back is at y = .08."""
    m = Mesh()
    for q in extinguisher_parts().values():
        m.join(q)
    if fine():
        m.join(box(.052, .007, .40, STEEL, .002, (0, .0765, .205)))                      # back plate, foot and strap
        for z in (.035, .375):
            m.join(cyl(.006, .004, DARK, 8).turned("x", 90).at(0, .073, z))
        m.join(box(.07, .10, .005, STEEL, .001, (0, .025, -.0035))).join(box(.07, .004, .03, STEEL, .001, (0, -.026, .009)))
        m.join(lathe([(.0705, .262), (.0725, .263), (.0725, .285), (.0705, .286)], DARK, 24))
        for s in (-1, 1):
            m.join(box(.006, .05, .022, DARK, 0, (s*.069, .052, .274)))
        m.join(box(.034, .010, .030, STEEL, .002, (0, -.076, .274))).join(box(.018, .006, .036, STEEL, .002, (0, -.082, .280)))
    else:
        m.join(box(.05, .02, .4, STEEL, 0, (0, .07, .2)))
    return m


def extinguisher_parts():
    """The bottle itself, axis up through the origin: body, lever, pin and hose, so that it can also be held and used."""
    r, brass = .0695, pal("#A98B4C", .35, .9)
    shoulder = [(r*math.cos(t)*.86+r*.14*math.cos(t)**.3, .398+.062*math.sin(t)) for t in (0, .3, .6, .9, 1.15, 1.35)]
    if not fine():
        shoulder = shoulder[::2]
    body = lathe([(.030, .006), (.052, .001), (.062, .004), (r-.001, .016), (r, .026)]+shoulder+[(.021, .463), (.021, .470)], RED, 24, True, True)
    body.join(lathe([(r+.0008, .036), (r+.0008, .046)], BLACK, 28))
    if fine():
        body.join(lathe([(.024, .468), (.024, .480), (.019, .483)], brass, 18, True, True))
        from .print import round_label                                                 # here, so that prims needs no printed sheets to load
        body.join(round_label("fire", "bottle", r+.0012, .10))
    body.join(box(.030, .026, .040, brass, .003, (0, 0, .500)))
    body.join(cyl(.0145, .012, DARK, 14, bevel=.002).turned("x", 90).at(0, -.012, .497))   # gauge
    if fine():
        body.join(cyl(.0118, .0008, WHITE, 14).turned("x", 90).at(0, -.0238, .497)).join(box(.0016, .0006, .009, RED, 0, (0, -.0248, .500)))
        body.join(lathe([(.0075, 0), (.0118, 0)], GREEN, 5, arc=80).flipped().turned("z", 50).turned("x", 90).at(0, -.0249, .497))
    body.join(cyl(.008, .022, brass, 10).turned("y", 90).at(.012, 0, .494))
    def strip(p, w, mat):                                                                    # pressed steel channel along x
        out = Mesh()
        for (x0, z0), (x1, z1) in zip(p, p[1:]):
            out.join(box(math.hypot(x1-x0, z1-z0)+.002, w, .004, mat).turned("y", -math.degrees(math.atan2(z1-z0, x1-x0))).at((x0+x1)/2, 0, (z0+z1)/2))
        return out
    body.join(strip([(-.010, .512), (-.045, .512), (-.100, .500), (-.112, .490)], .022, BLACK))
    lever = strip([(.012, .532), (-.030, .536), (-.098, .556), (-.112, .553)], .020, BLACK)
    lever.join(box(.022, .006, .022, BLACK, 0, (.004, .011, .524))).join(box(.022, .006, .022, BLACK, 0, (.004, -.011, .524)))
    pin = tube([(-.014, -.020, .524), (-.014, .018, .524)], .0022, STEEL, 6)
    if fine():
        pin.join(lathe([(.0110, 0), (.0125, -.0015), (.0140, 0), (.0125, .0015), (.0110, 0)], STEEL, 14).turned("y", 90).at(-.014, -.022, .511))
        pin.join(box(.003, .012, .020, YELLOW, .001, (-.014, .021, .513)))
    hose = tube([(.030, 0, .494), (.066, -.002, .492), (.100, -.010, .435), (.094, -.012, .300), (.090, -.010, .215)], .0085, BLACK, 8, .045)
    if fine():
        hose.join(cyl(.0115, .016, STEEL, 12).turned("y", 90).at(.030, 0, .494))
        hose.join(box(.020, .024, .012, DARK, .002, (.077, -.006, .190)))                        # clip on the bottle
    hose.join(lathe([(.0085, 0), (.013, -.008), (.013, -.030), (.0105, -.036), (.017, -.115), (.0185, -.118), (.016, -.115), (.009, -.05)][::-1], BLACK, 14, True).at(.0905, -.010, .218))
    return dict(body=body, lever=lever, pin=pin, hose=hose)


def upright(m, wall, w, h, top, mat):
    """Stands a mirror m (w wide, h high, on z = 0) up straight on a wall that leans in, on a wedge from behind. top: how far
    above its middle its highest part reaches. Laid flat on such a wall a mirror shows the floor and people's knees."""
    wall = np.asarray(wall, float)
    n, up = wall[:3, 2], np.array([0, 0, 1.0])
    z = np.array([n[0], n[1], 0])/math.hypot(n[0], n[1])
    lean = max(0.0, -n[2])/math.hypot(n[0], n[1])                  # metres the wall comes in for each metre up
    f = np.eye(4)
    f[:3, 0], f[:3, 1], f[:3, 2], f[:3, 3] = np.cross(up, z), up, z, wall[:3, 3]+z*lean*top
    o = [(0, top), (-.012, top), (-(top+h/2)*lean-.012, -h/2), (0, -h/2)]
    side = np.array([[0, 0, -1, w/2], [0, 1, 0, 0], [1, 0, 0, 0], [0, 0, 0, 1.0]])
    return Mesh().join(m).join(slab(o, 0, w, mat), side).moved(f)
