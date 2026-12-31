"""Reefwright furniture, machines and fittings, shared by the Fry, Conger and Shoal.

Grown ceramic: every edge is round, slim parts are plain glazed ivory, and whatever hangs on a wall grows out of it.
Fittings are made on z = 0 facing +Z, furniture stands on z = 0 with its front towards -Y.
"""
import math
import numpy as np
from shipkit import Mesh, T, chain, detail, fine, prims as P, rot
from shipkit import mesh
from shipkit.mesh import round_seg
from shipkit.mats import BLACK, COPPER, DARK, STEEL, pal

IVORY, SLATE, CUSHION = pal("#BDB7A5", .42), pal("#6C7270", .35), pal("#3E4548", .8)
AMBER, INK, PEARL = pal("#B9772F", .4), pal("#2A2D2E", .45), pal("#D9D5C8", .38)
SHEET, BLANKET, FACE = pal("#C9C6BA", .9), pal("#7A5B48", .92), pal("#E6E2D6", .5)
TEAL, HOSE = pal("#4F6F74", .3), pal("#1A1B1B", .7)


class Held(str):
    """A material name on a face that slim() leaves alone."""


# ---------------------------------------------------------------- shapes
def cnt(n):
    """Points round a shape, fewer on a ship that has asked for it with set_round()."""
    return max(10, int(round(n*min(1, mesh.ROUND+.1))))


def spare():
    """True on a ship so big that far more of everything must fit in the same number of triangles."""
    return mesh.ROUND <= .5


def some(n):
    """The same for points along a line, always odd so that there is a middle one."""
    return max(5, int(n*min(1, mesh.ROUND+.05))//2*2+1)


def fewer(rows, by=.0045):
    """Which rows of points must stay if the shape may change by up to `by` metres."""
    p = np.asarray(rows, float).reshape(len(rows), -1, np.shape(rows)[-1])
    keep, todo = {0, len(p)-1}, [(0, len(p)-1)]
    while todo:
        a, b = todo.pop()
        if b-a < 2:
            continue
        d = p[b]-p[a]
        t = np.clip(np.einsum("kij,ij->ki", p[a+1:b]-p[a], d)/np.maximum(np.einsum("ij,ij->i", d, d), 1e-12), 0, 1)
        off = np.linalg.norm(p[a+1:b]-p[a]-t[..., None]*d, axis=2).max(1)
        k = int(off.argmax())
        if off[k] > by:
            keep.add(a+1+k)
            todo += [(a, a+1+k), (a+1+k, b)]
    return sorted(keep)


def lathe(profile, mat, n=24, *a, **k):
    if spare() and fine() and isinstance(mat, str):
        profile = [profile[i] for i in fewer([[(r, z)] for r, z in profile], .005)]
        big = max(r for r, _ in profile)
        if big < .06:
            return held(P.lathe(profile, mat, min(n, 9 if big < .015 else 12 if big < .035 else 15), *a, **k))
        return P.lathe(profile, mat, max(cnt(n), min(n, 18), int(42*big**.5)), *a, **k)
    return P.lathe(profile, mat, cnt(n), *a, **k)


def slim(m, most):
    """Takes the least useful edges out of a mesh in place until it has about `most` triangles. Faces with a Held material stay as
    they are: slim round things have no edges to spare."""
    have = m.tris()
    keep = [f for f in m.f if isinstance(f[1], Held)]
    rest = [f for f in m.f if not isinstance(f[1], Held)]
    held = Mesh()
    held.v, held.f = m.v, keep
    left = have-held.tris()
    if have > most and left:
        import bpy
        slots, ids = {}, {}
        faces, slot, uvs = [], [], []
        one = {}                                               # corners that touch are one, so that no seam opens
        same = [one.setdefault(tuple(round(c, 5) for c in v), i) for i, v in enumerate(m.v)]
        for idx, mat, smooth, uv in rest:
            if len({same[i] for i in idx}) < len(idx):
                uv = uv and [c for k, c in enumerate(uv) if same[idx[k]] not in [same[i] for i in idx[:k]]]
                idx = list(dict.fromkeys(same[i] for i in idx))
                if len(idx) < 3:
                    continue
            faces.append([ids.setdefault(same[i], len(ids)) for i in idx])
            slot.append(slots.setdefault((mat, smooth, uv is None), len(slots)))
            uvs += uv if uv else [(0, 0)]*len(idx)
        verts = [m.v[i] for i in ids]
        d = bpy.data.meshes.new("slim")
        d.from_pydata(verts, [], faces)
        for _ in slots:
            d.materials.append(None)
        d.polygons.foreach_set("material_index", slot)
        d.uv_layers.new().data.foreach_set("uv", np.asarray(uvs, float).ravel())
        o = bpy.data.objects.new("slim", d)
        bpy.context.scene.collection.objects.link(o)
        c = o.modifiers.new("slim", "DECIMATE")
        c.ratio = max(.05, (most-held.tris())/left)
        e = o.evaluated_get(bpy.context.evaluated_depsgraph_get())
        r = e.to_mesh()
        names, luv = list(slots), r.uv_layers[0].data
        base = len(held.v)
        out = [tuple(q.co) for q in r.vertices]
        rest = []
        for p in r.polygons:
            mat, smooth, bare = names[p.material_index]
            rest.append((tuple(base+i for i in p.vertices), mat, smooth, None if bare else [tuple(luv[k].uv) for k in p.loop_indices]))
        m.v = list(m.v)+out
        e.to_mesh_clear()
        bpy.data.objects.remove(o)
        bpy.data.meshes.remove(d)
    m.f = [(i, str(mat), *q) for i, mat, *q in keep]+rest
    used = sorted({i for f in m.f for i in f[0]})
    new = {i: k for k, i in enumerate(used)}
    m.v = [m.v[i] for i in used]
    m.f = [(tuple(new[i] for i in idx), *q) for idx, *q in m.f]
    return m


def held(m):
    m.f = [(i, Held(mat), *q) for i, mat, *q in m.f]
    return m


def facing(m, ref, away=True):
    """Turn a sheet over if most of it looks the wrong way. ref is a point on its inner side (or outer, away=False)."""
    s = 0.0
    for idx, *_ in m.f:
        a, b, c = (np.asarray(m.v[i]) for i in (idx[0], idx[1], idx[-1]))
        s += float(np.dot(np.cross(b-a, c-a), (a+b+c)/3-np.asarray(ref)))
    return m if (s > 0) == away else m.flipped()


def curve(points, extra=None, bend=12):
    """Smooth line through points, with more points where it bends. extra: a number per point to carry along."""
    p = np.asarray(points, float)
    e = np.zeros(len(p)) if extra is None else np.asarray(extra, float)
    if len(p) < 3 or detail() == 2:
        return p, e
    shut = np.linalg.norm(p[0]-p[-1]) < 1e-6
    h = np.maximum(np.linalg.norm(np.diff(p, axis=0), axis=1), 1e-9)
    d = np.diff(p, axis=0)/h[:, None]
    t = np.zeros_like(p)
    t[1:-1] = (d[:-1]*h[1:, None]+d[1:]*h[:-1, None])/(h[1:]+h[:-1])[:, None]
    t[0], t[-1] = (2*d[0]-t[1], 2*d[-1]-t[-2]) if not shut else ((d[0]*h[-1]+d[-1]*h[0])/(h[0]+h[-1]),)*2
    unit = t/np.maximum(np.linalg.norm(t, axis=1), 1e-9)[:, None]
    out, val = [], []
    for i in range(len(p)-1):
        turn = sum(math.degrees(math.acos(np.clip(np.dot(a, d[i]), -1, 1))) for a in (unit[i], unit[i+1]))
        k = min(10, max(1, math.ceil(turn/(bend*(1/max(.4, mesh.ROUND) if fine() else 2.5)))))
        for w in np.arange(k)/k:
            out.append((1+2*w)*(1-w)**2*p[i]+w*(1-w)**2*h[i]*t[i]+w*w*(3-2*w)*p[i+1]+w*w*(w-1)*h[i]*t[i+1])
            val.append(e[i]+(e[i+1]-e[i])*(w*w*(3-2*w)))
    return np.array(out+[p[-1]]), np.array(val+[e[-1]])


def limb(points, radii, mat, n=10, bend=12, ends=True):
    """Tapered round bar with round ends, bending smoothly through its points. A line that ends where it starts is a hoop.
    bend=0 keeps the corners. ends=False leaves them flat, for where they are buried. Slim bars are plain ivory: the pattern of the ceramic is too coarse for them."""
    r = radii if hasattr(radii, "__len__") else [radii]*len(points)
    p, r = curve(points, r, bend) if bend else (np.asarray(points, float), np.asarray(r, float))
    if spare() and fine() and bend and len(p) > 3:
        i = fewer(np.c_[p, r][:, None, :], .006)
        i = i if len(i) > 2 or np.linalg.norm(p[0]-p[-1]) > 1e-6 else range(len(p))
        p, r = p[i], r[i]
    big = float(np.max(r))
    if mat == "bone" and big < .06:
        mat = IVORY
    n = 6 if str(mat).startswith("light") else (5 if big < .006 else 6 if big < .014 else 8) if spare() and big < .03 else round_seg(max(n, 10), big) if fine() else (6, 4)[detail()-1]
    shut = len(p) > 3 and np.linalg.norm(p[0]-p[-1]) < 1e-6
    d = np.gradient(p, axis=0) if not shut else np.roll(np.r_[p[:-1], p[:1]], -1, 0)-np.roll(np.r_[p[:-1], p[:1]], 1, 0)
    if shut:
        d[0] = d[-1] = p[1]-p[-2]
        d[-2] = p[-1]-p[-3]
    d /= np.maximum(np.linalg.norm(d, axis=1), 1e-9)[:, None]
    if fine() and not shut and ends:                           # round the ends
        a = [(math.sin(t), math.cos(t)) for t in ((1.35, .75) if big > .012 and not spare() else (1.0,))]
        b = a[::-1]
        k = min(r[0], np.linalg.norm(p[1]-p[0])*2)*.9
        j = min(r[-1], np.linalg.norm(p[-1]-p[-2])*2)*.9
        p = np.r_[[p[0]-d[0]*k*s for s, _ in a], p, [p[-1]+d[-1]*j*s for s, _ in b]]
        r = np.r_[[r[0]*c for _, c in a], r, [r[-1]*c for _, c in b]]
        d = np.r_[[d[0]]*len(a), d, [d[-1]]*len(b)]
    ups, up = [], np.cross(d[0], (0, 0, 1) if abs(d[0][2]) < .9 else (1, 0, 0))
    for q in d:
        up = up-q*np.dot(up, q)
        up /= max(1e-9, np.linalg.norm(up))
        ups.append(up)
    twist = 0.0
    if shut:                                                   # spread what the frame has turned by over the whole hoop
        twist = math.atan2(np.dot(np.cross(ups[-1], ups[0]), d[0]), np.dot(ups[-1], ups[0]))
    ang = np.linspace(0, 2*math.pi, n, endpoint=False)
    v = []
    for i, (c, q, u) in enumerate(zip(p, d, ups)):
        w, a = np.cross(q, u), ang+twist*i/(len(p)-1)
        v.append(c+r[i]*(np.cos(a)[:, None]*u+np.sin(a)[:, None]*w))
    along, size = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]/1.2, 2*math.pi*big/1.2
    m = Mesh()
    m.v = [tuple(map(float, q)) for ring in v for q in ring]
    for i in range(len(p)-1):
        for k in range(n):
            j = (k+1) % n
            uv = [(k/n*size, along[i]), ((k+1)/n*size, along[i]), ((k+1)/n*size, along[i+1]), (k/n*size, along[i+1])]
            m.f.append(((i*n+k, i*n+j, (i+1)*n+j, (i+1)*n+k), mat, True, uv))
    if not shut:
        e = (len(p)-1)*n
        m.f += [(tuple(range(n))[::-1], mat, True, None), (tuple(range(e, e+n)), mat, True, None)]
    return held(m) if big < .045 and spare() else m


def loft(rows, mat, ref=None, away=True, closed=True, cap0=False, cap1=False, size=1.2):
    """Skin over rows of points, all with the same count. mat: one name or one per band. Faces away from ref, its own middle if left out."""
    n, a = len(rows[0]), np.asarray(rows, float)
    if spare() and fine() and len(a) > 2 and isinstance(mat, str):
        a = a[fewer(a, max(.0045, .0022*float(np.ptp(a.reshape(-1, 3), 0).max())))]
    m = Mesh()
    m.v = [tuple(map(float, q)) for r in a for q in r]
    big = a[int(np.argmax([np.ptp(r, 0).sum() for r in a]))]
    lap = np.r_[0, np.cumsum(np.linalg.norm(np.diff(np.r_[big, big[:1]], axis=0), axis=1))]/size
    up = np.r_[0, np.cumsum([np.linalg.norm(q-p, axis=1).mean() for p, q in zip(a, a[1:])])]/size
    for i in range(len(a)-1):
        mm = mat[i] if isinstance(mat, list) else mat
        for k in range(n if closed else n-1):
            j = (k+1) % n
            ids, uv = [i*n+k, i*n+j, (i+1)*n+j, (i+1)*n+k], [(lap[k], up[i]), (lap[k+1], up[i]), (lap[k+1], up[i+1]), (lap[k], up[i+1])]
            m.f.append((tuple(ids), mm, True, uv))
    e = (len(a)-1)*n
    if cap0:
        m.f.append((tuple(range(n))[::-1], mat[0] if isinstance(mat, list) else mat, True, None))
    if cap1:
        m.f.append((tuple(range(e, e+n)), mat[-1] if isinstance(mat, list) else mat, True, None))
    return facing(m, a.reshape(-1, 3).mean(0) if ref is None else ref, away)


def egg(w, h, e=2.5, n=32):
    """Superellipse outline w x h, counter-clockwise. e: 2 is an ellipse, 5 a soft rectangle."""
    n = cnt(n) if fine() else max(8, n//3)
    out = []
    for t in np.linspace(0, 2*math.pi, n, endpoint=False):
        c, s = math.cos(t), math.sin(t)
        out.append((w/2*math.copysign(abs(c)**(2/e), c), h/2*math.copysign(abs(s)**(2/e), s)))
    return out


def rise(shape, rows, mat, cap0=False, cap1=True):
    """Solid from rows of (inset, z): shape(inset) gives the outline that much further in."""
    return loft([[(x, y, z) for x, y in shape(i)] for i, z in rows], mat, None, True, True, cap0, cap1)


def plate(w, l, h, mat, e=5, soft=.012, foot=0.0, sink=0.0, n=32):
    """Flat piece with a round edge. foot: how much narrower it is at the bottom. sink: how far it goes on below z = 0."""
    s = min(soft, h*.9)
    k = [(s*(1-math.cos(a)), h-s+s*math.sin(a)) for a in np.radians((0, 30, 60, 90) if fine() else (0, 90))]
    return rise(lambda i: egg(max(.002, w-2*i), max(.002, l-2*i), e, n), [(foot, -sink)]+([(0, min(foot, h*.5))] if foot else [])+k+[(min(s+.01, min(w, l)*.4), h)], mat)


def pebble(w, l, h, mat, e=2.5, flat=2.0, n=28, rows=9):
    """Soft lump centred on the origin. flat above 2 gives it a flatter top and bottom."""
    n, rows = (n, max(5, round(rows*min(1, mesh.ROUND+.2)))) if fine() else (12, 5)
    a = np.linspace(-1.45, 1.45, rows)
    f = lambda v: math.copysign(abs(v)**(2/flat), v)
    return loft([[(x*f(math.cos(t)), y*f(math.cos(t)), h/2*f(math.sin(t))) for x, y in egg(w, l, e, n)] for t in a], mat, None, True, True, True, True)


def shell(path, widths, thick, mat, curl=None, x=0.0, n=20, e=2.6):
    """Bent board with round rims. path: (y, z) points; widths: half width at each; curl: how far its sides bend towards the
    side on the left of the path."""
    c = np.zeros(len(path)) if curl is None else np.asarray(curl, float)
    p3 = [(0, a, b) for a, b in path]
    p, w = curve(p3, widths, 9)
    _, c = curve(p3, c, 9)
    d = np.gradient(p, axis=0)
    d /= np.linalg.norm(d, axis=1)[:, None]
    if not fine():
        n = 8
    rows = []
    def ring(c_, dd, w_, t_, k_):
        nn = np.array([0, -dd[2], dd[1]])
        return [np.array([x+w_*u, 0, 0])+c_+nn*(k_*u*u+t_*v) for u, v in egg(2, 2, e, n)]
    big = fine() and max(widths) > .1
    def tip(p_, dd, w_, k_, sg):                               # the corners are rounded too
        r, k, e = (min(.07, w_*.45), 1.05, .6) if big else (thick, 2, 1)
        return [ring(p_+sg*dd*r*math.sin(a), dd, w_-r*k*(1-math.cos(a)), thick*math.cos(a)**e, k_) for a in ((1.5, 1.2, .85, .45) if big else (1.3, .5))]
    rows += tip(p[0], d[0], w[0], c[0], -1)
    rows += [ring(*q) for q in zip(p, d, w, [thick]*len(p), c)]
    rows += tip(p[-1], d[-1], w[-1], c[-1], 1)[::-1]
    m = loft(rows, mat, None, True, True, True, True)
    return held(m) if spare() and max(widths) > .25 else m


def patch(surf, w, h, mat, r=.05, thick=.012, soft=.005, sink=.01, u=0.0, v=0.0):
    """Raised panel with round corners laid on a surface (u, v, out) in metres: a door, a lid, a drawer front."""
    k = (7 if mesh.ROUND > .8 else 4 if mesh.ROUND > .5 else 3) if fine() else 2
    s = min(soft, thick*.9)
    rows = []
    for i, o in ((0, -sink), (0, thick-s), (s*.3, thick-s*.3), (s, thick), (min(.03, min(w, h)*.2), thick)):
        rows.append([(a, b, o) for a, b in P.rounded(w-2*i, h-2*i, max(.003, r-i), k)])
    last = rows[-1]
    rows += [[(a*q, b*q, thick) for a, b, _ in last] for q in ((.66, .33, .02) if max(w, h) > .35 and fine() and (surf is not flat or mesh.ROUND > .8) else (.02,))]
    return loft([[surf(u+a, v+b, o) for a, b, o in q] for q in rows], mat, surf(u, v, -1.0), True, True, False, True)


def flat(x, y, o):
    return (x, y, o)


def drape(m, surf, v=0.0):
    """Bends a fitting to the wall it sits on."""
    m.v = [tuple(surf(a, b+v, c+.013)) for a, b, c in m.v]
    return m


def frame(p, z, up=(0, 0, 1)):
    """Place with local +Z along z and local +Y as near to `up` as it gets."""
    z = np.asarray(z, float)/np.linalg.norm(z)
    y = np.asarray(up if abs(np.dot(z, up)) < .95 else (0, 1, 0), float)
    y = y-z*np.dot(y, z)
    y /= np.linalg.norm(y)
    m = np.eye(4)
    m[:3, 0], m[:3, 1], m[:3, 2], m[:3, 3] = np.cross(y, z), y, z, p
    return m


FRONT = frame((0, 0, 0), (0, -1, 0))                           # for fittings on a front that looks along -Y


# ---------------------------------------------------------------- small fittings, on z = 0 facing +Z
def bud(r, mat=IVORY, k=1.0):
    """The swelling where a pipe of radius r grows into something. Every pipe end has one."""
    if r < (.05 if spare() else .02):
        return lathe([(r*(1+1.05*k), -r*.2), (r*(1+.75*k), r*.65), (r*.98, r*2)], mat, 10)
    return lathe([(r*(1+1.1*k), -r*.4), (r*(1+1.0*k), r*.25), (r*(1+.65*k), r*.75), (r*(1+.25*k), r*1.3), (r*.98, r*2.1)], mat, 16)


def vein(points, r, mat=COPPER, ends=(1, 1), cuff=IVORY):
    """A pipe with a swelling at each end, on the first and last point."""
    p, _ = curve(points)
    m = limb(points, r, mat, ends=not all(ends))
    if fine():
        for a, b, on in ((p[0], p[1], ends[0]), (p[-1], p[-2], ends[1])):
            if on:
                m.join(bud(r, cuff), frame(a, b-a))
    return m


def stud(r, mat, h=None):
    """Round push button in a dark well."""
    h = h or r*.55
    m = lathe([(r*1.45, -.002), (r*1.4, h*.4), (r*1.2, h*.55), (r*1.08, h*.3)], INK, 16)
    return m.join(lathe([(r, 0), (r*.97, h*.7), (r*.75, h*.95), (0, h*1.05)], mat, 16))


def led(mat="lightgreen", r=.007):
    if spare():
        return held(P.cyl(r*1.3, r*1.6, mat, 8))
    return lathe([(r*1.7, -.001), (r*1.5, r*.6), (r, r*.6)], INK, 12).join(lathe([(r, r*.5), (r*.7, r*1.1), (0, r*1.3)], mat, 12))


def gauge(r=.05, at=.6):
    """Dial with ticks and a needle. at: 0 to 1."""
    m = lathe([(r*1.22, -.01), (r*1.2, r*.28), (r*1.08, r*.40), (r*1.0, r*.30), (r*.99, r*.14)], IVORY, 24).join(lathe([(r, r*.15), (0, r*.15)], FACE, 24))
    if not fine():
        return m
    if spare():
        return m.join(P.box(r*.80, r*.09, .002, INK, 0, (r*.25, 0, 0)).turned("z", 225-270*at).at(z=r*.15+.003))
    way = lambda t: math.radians(225-270*t)
    for t in np.linspace(0, 1, 9):
        a = way(t)
        m.join(P.box(r*.20, r*.045, .001, INK if t < .8 else pal("#9A2F22", .5), 0, (r*.84, 0, 0)).turned("z", math.degrees(a)).at(z=r*.15+.0015))
    m.join(P.box(r*.80, r*.06, .0015, pal("#9A2F22", .5), 0, (r*.30, 0, 0)).turned("z", math.degrees(way(at))).at(z=r*.15+.004))
    return m.join(P.cyl(r*.11, r*.10, INK, 12).at(z=r*.15))


def valve(r=.07, mat=COPPER, stem=.05):
    """Hand wheel on a stem."""
    pts = [((r+.05*r*math.cos(6*t))*math.cos(t), (r+.05*r*math.cos(6*t))*math.sin(t), stem) for t in np.linspace(0, 2*math.pi, 13)]
    m = limb(pts, r*.15, mat, 10, 20).join(P.cyl(r*.12, stem*1.1, STEEL, 12)).join(pebble(r*.5, r*.5, r*.3, mat, 2, n=14, rows=6).at(z=stem*1.05))
    for a in range(3):
        m.join(limb([(0, 0, stem), (r*math.cos(2.094*a), r*math.sin(2.094*a), stem)], r*.10, mat))
    return m


def pull(w=.12, mat=INK, r=.007, out=.034):
    """Finger pull along X."""
    if spare():
        return limb([(-w/2, 0, -.004), (-w*.40, 0, out*.93), (0, 0, out), (w*.40, 0, out*.93), (w/2, 0, -.004)], r*1.1, mat, bend=0, ends=False)
    return limb([(-w/2, 0, -.004), (-w*.44, 0, out*.75), (-w*.25, 0, out), (w*.25, 0, out), (w*.44, 0, out*.75), (w/2, 0, -.004)], r, mat, bend=30)


def grip(length=.3, mat=IVORY, r=.014, out=.055):
    """Grab handle along X, swelling where it meets the wall."""
    return vein([(-length/2, 0, 0), (-length*.47, 0, out*.7), (-length*.3, 0, out), (length*.3, 0, out), (length*.47, 0, out*.7), (length/2, 0, 0)], r, mat)


def vent(w=.34, h=.16):
    """Air outlet: curved slats in an oval mouth."""
    m = loft([[(a*q, b*q, o) for a, b in egg(w, h, 2.6, 28)] for q, o in ((1.12, -.03), (1.10, .010), (1.04, .018), (.97, .012), (.94, -.012))], IVORY, (0, 0, -5))
    m.join(loft([[(a*q, b*q, -.012) for a, b in egg(w, h, 2.6, 28)] for q in (.95, .02)], INK, (0, 0, -5), cap1=True))
    for y in np.linspace(-h*.32, h*.32, 4):
        x = w/2*.93*(1-abs(2*y/h)**2.6)**(1/2.6)
        m.join(limb([(-x, y, -.004), (0, y+h*.03, .004), (x, y, -.004)], h*.035, IVORY))
    return m


def pod(kind="door", w=.17, h=.25):
    """Control on a wall: what a person presses for a door, the power or the cargo."""
    m = plate(w, h, .045, IVORY, 2.8, .022, sink=.07)
    m.join(plate(w*.72, h*.76, .004, INK, 3, .002).at(z=.0445))
    z = .049
    if kind == "power":
        m.join(gauge(.030, .7).at(0, h*.17, z)).join(lathe([(.022, 0), (.020, .010), (.008, .014)], STEEL, 16).at(0, -.02, z))
        m.join(limb([(0, -.02, z), (0, .000, z+.035), (0, .012, z+.055)], [.006, .006, .009], AMBER))
        for k, c in enumerate(("lightgreen", "lightgreen", "lightamber")):
            m.join(led(c, .005).at((k-1)*.026, -h*.27, z))
        return m
    m.join(stud(.026, "lightgreen").at(0, .025, z)).join(stud(.016, AMBER if kind == "door" else pal("#9A2F22", .4)).at(0, -.045, z))
    for k in (-1, 1):
        m.join(led("lightcool", .0045).at(k*.022, h*.29, z))
    return m


def lamp_bean(l=.16, w=.05, mat="lightwarm"):
    """Small reading light on a wall."""
    m = plate(l, w, .03, IVORY, 2.6, .014, sink=.04)
    return m.join(pebble(l*.8, w*.62, .012, mat, 2.6, n=18, rows=5).at(z=.030))


# ---------------------------------------------------------------- walls
def room_at(ship, p):
    s = p[1]+ship.caves_o
    for R in ship.caves.values():
        cv = R["cave"]
        if R["s0"]-.01 <= s <= R["s1"]+.01 and R["z0"]-.05 <= p[2] <= R["z0"]+cv.h and abs(p[0]-cv.cx) <= cv.half_width(s, max(p[2], R["z0"]+.05))+.05:
            return R
    raise ValueError(f"no room at {tuple(p)}, s {s:.2f}")


def reach(ship, p, d, far=6.0):
    """How far it is from p along d to the wall of the room p is in."""
    p, d = np.asarray(p, float), np.asarray(d, float)/np.linalg.norm(d)
    R = room_at(ship, p)
    cv = R["cave"]
    for t in np.arange(0, far, .01):
        q = p+d*t
        s = q[1]+ship.caves_o
        if not R["s0"]+.07 < s < R["s1"]-.07 or abs(q[0]-cv.cx) >= cv.half_width(s, q[2]):
            return float(t)
    return far


def on_wall(ship, p, d):
    """Frame on the wall seen from p along d: +Z looks back into the room, +Y is up."""
    p, d = np.asarray(p, float), np.asarray(d, float)/np.linalg.norm(d)
    a = np.cross((0, 0, 1), d)
    hit = lambda q: q+d*reach(ship, q, d)
    c = hit(p)
    e = .05
    try:
        n = np.cross(hit(p+a*e)-hit(p-a*e), hit(p+np.array([0, 0, e]))-hit(p-np.array([0, 0, e])))
    except ValueError:
        n = -d
    n = n if np.dot(n, d) < 0 else -n
    return frame(c, n)


def wall_fit(ship, m, p, d):
    """Hang a fitting on the wall seen from p along d."""
    ship.inside.join(m.moved(on_wall(ship, p, d)))


def term_pod(ship, name, pos, use, faces, r=1.4, kind="door", hang=True):
    """A control on the nearest wall behind it, and its switch point."""
    if hang:
        wall_fit(ship, pod(kind), pos, tuple(-c for c in faces))
    ship.term(name, pos, use, faces, r)


# ---------------------------------------------------------------- seats and beds
def stool(ship, x, y, z, r=.36, h=.46):
    """A pod that rises from the floor, with a buttoned cushion."""
    if spare():
        m = lathe([(r*1.38, 0), (r*1.10, .035), (r*.88, h*.32), (r*.85, h*.52), (r*1.02, h-.075)], "grown", 24).join(lathe([(r*1.02, h-.075), (r*1.04, h-.04), (r*.97, h-.02)], IVORY, 24))
        m.join(lathe([(r*.97, h-.02), (r*.98, h+.005), (r*.82, h+.030), (r*.45, h+.040), (0, h+.043)], CUSHION, 24))
        ship.inside.join(m.at(x, y, z))
        ship.solid((x, y, z+h/2), (r*1.8, r*1.8, h), kind="furniture")
        return
    m = lathe([(r*1.38, 0), (r*1.20, .012), (r*1.06, .05), (r*.90, h*.30), (r*.84, h*.5), (r*.90, h*.68), (r*1.0, h*.80), (r*1.03, h-.08), (r*1.02, h-.062), (r*.97, h-.055)], "grown", 28)
    m.join(lathe([(r*.985, h-.058), (r*1.03, h-.045), (r*1.03, h-.03), (r*.97, h-.018)], IVORY, 28))
    m.join(lathe([(r*.95, h-.03), (r*.99, h-.005), (r*.95, h+.022), (r*.80, h+.036), (r*.45, h+.034), (r*.16, h+.024), (r*.05, h+.014), (0, h+.013)], CUSHION, 28))
    if fine():
        m.join(lathe([(r*.075, h+.012), (r*.05, h+.023), (0, h+.025)], IVORY, 12))
    ship.inside.join(m.at(x, y, z))
    ship.solid((x, y, z+h/2), (r*1.8, r*1.8, h), kind="furniture")


def settle(ship, x, y, z, length, faces=1, colour=BLANKET):
    """A long seat grown out of an end wall, with soft cushions. (x, y) is on the wall, faces +1 looks along +Y."""
    d, n = .54, max(1, round(length/.8))
    m = plate(length, d+.10, .34, "grown", 6, .05, .07, n=40).at(0, d/2-.05)
    w = (length-.10)/n
    for k in range(n):
        c = (k-(n-1)/2)*w
        m.join(pebble(w-.012, d-.02, .14, colour, 6, 2.6, n=28, rows=9).at(c, d/2+.02, .385))
        m.join(pebble(w-.03, .15, .44, colour, 5, 3, n=28, rows=9).turned("x", -7).at(c, .075, .70))
    m.join(limb([(-length/2+.04, .02, .55), (-length/2+.10, .03, .93), (0, .03, .975), (length/2-.10, .03, .93), (length/2-.04, .02, .55)], .045, IVORY))
    ship.inside.join(m.turned("z", 0 if faces > 0 else 180).at(x, y, z))
    ship.solid((x, y+faces*d/2, z+.23), (length, d, .46), kind="furniture")


def pendant(ship, x, y, z, top, r=.34):
    """A wide glowing shade on a stalk from the ceiling at height top."""
    m = lathe([(r*.80, .0), (r, .03), (r*.96, .075), (r*.6, .15), (r*.2, .21), (.018, .26)], IVORY, 32).join(lathe([(0, -.02), (r*.5, -.015), (r*.81, .004)], "lightwarm", 32))
    m.join(limb([(0, 0, .22), (0, 0, (top-z)*.6), (0, 0, top-z+.05)], [.022, .018, .05], IVORY))
    ship.inside.join((held(m) if spare() else m).at(x, y, z))


def shelf(ship, x, y, z, length, side, things=5):
    """A shelf along the wall on `side`, with crockery."""
    m = plate(.24, length, .035, IVORY, 6, .012)
    for a in (-.36, 0, .36):
        far = reach(ship, (x, y+a*length, z-.04), (side, 0, 0))+.04
        m.join(limb([(0, a*length, .015), (side*far*.6, a*length, -.05), (side*far, a*length, -.10)], [.018, .022, .04], IVORY))
    for k in range(things):
        m.join((mug((TEAL, PEARL, COPPER)[k % 3]) if k % 3 else bowl(PEARL, .08)).turned("z", 90+50*k).at(0, ((k+.5)/things-.5)*length*.9, .034))
    ship.inside.join(m.at(x, y, z))


SEAT = [(.31, .425), (.20, .452), (.03, .432), (-.15, .440), (-.262, .515), (-.302, .70), (-.336, .95), (-.366, 1.17), (-.392, 1.42)]


def seat(ship, name, pos, role="crew", turn=0, eye=.73):
    """A shell on a stem, with cushions, harness and arm rests. pos is on the floor."""
    x, y, z = pos
    m = lathe([(.30, 0), (.295, .012), (.25, .030), (.14, .055), (.085, .10), (.066, .20), (.070, .28), (.12, .355), (.20, .398), (.21, .41), (.13, .432), (0, .432)], "bone", 28)
    if not spare():
        m.join(lathe([(.069, .185), (.080, .19), (.080, .215), (.069, .22)], INK, 24))
    m.join(limb([(.06, .02, .24), (.17, .03, .27), (.24, .04, .28)], [.008, .007, .009], INK)).join(pebble(.03, .05, .03, AMBER, 2, n=12, rows=5).at(.25, .04, .281))
    m.join(shell(SEAT, [.155, .235, .275, .285, .285, .275, .255, .205, .14], .016, IVORY, [-.02, -.045, -.07, -.085, -.105, -.105, -.08, -.05, -.035], n=24))
    lift = lambda a, b, o: [(p[0]-t[1]*o, p[1]+t[0]*o) for p, t in ((np.array(SEAT[i]), (lambda v: v/np.linalg.norm(v))(np.subtract(SEAT[min(i+1, 8)], SEAT[max(i-1, 0)]))) for i in range(a, b))]
    m.join(shell(lift(0, 4, -.046), [.14, .200, .225, .20], .026, CUSHION, [-.02, -.035, -.05, -.06], n=20))
    m.join(shell(lift(4, 8, -.046), [.18, .215, .205, .16], .026, CUSHION, [-.07, -.08, -.06, -.04], n=20))
    m.join(pebble(.26, .075, .17, CUSHION, 3, 2.2, n=22).turned("x", 7).at(0, -.342, 1.36))
    for s in (-1, 1):
        m.join(shell(lift(4, 8, -.085), [.020]*4, .003, "canvas", x=s*.085, n=8))
        m.join(shell([(p[0], p[1]) for p in lift(1, 4, -.082)], [.018]*3, .003, "canvas", x=s*.115, n=8))
        m.join(limb([(s*.268, -.165, .55), (s*.312, -.14, .620), (s*.33, -.05, .645), (s*.33, .15, .645)], [.020, .024, .022, .018], IVORY))
        m.join(pebble(.075, .30, .042, CUSHION, 3, 2.4, n=20, rows=7).at(s*.33, .02, .672))
    m.join(pebble(.075, .065, .03, INK, 2.6, n=16, rows=6).turned("x", 8).at(0, .035, .522)).join(lathe([(.017, 0), (.014, .006), (0, .008)], pal("#9A2F22", .4), 14).at(0, .035, .536))
    if role == "pilot":                                        # a stick for each hand
        for s in (-1, 1):
            g = limb([(0, 0, 0), (0, .008, .04), (0, .004, .085), (0, .016, .125)], [.013, .018, .016, .021], INK)
            g.join(stud(.006, AMBER).turned("x", -70).at(s*-.006, .036, .124)).join(lathe([(.034, -.004), (.030, .010), (.014, .02)], IVORY, 18))
            m.join(g.at(s*.33, .185, .675)).join(pebble(.075, .085, .05, IVORY, 2.6, n=16, rows=6).at(s*.33, .185, .655))
    ship.inside.join(m.turned("z", turn).at(x, y, z))
    a = math.radians(turn)
    f = (-math.sin(a), math.cos(a), 0)
    ship.solid((x, y, z+.3), (.5, .5, .6), kind="furniture")
    ship.seat(name, (x, y, z+.52), (x+f[0]*.06, y+f[1]*.06, z+.52+eye), role, f)


def bedding(w, l, top, blanket=BLANKET, seed=1):
    """Mattress w x l whose top is at `top`, a tucked-in blanket with its sheet turned down, and a pillow at +Y."""
    a, b, re = w/2, l/2, .045
    half = lambda y: a*max(0, 1-abs(y/b)**4)**.25
    def height(x, y):
        q = ((abs(x)/a)**4+(abs(y)/b)**4)**.25
        d = min(1, max(0, 1-q)*a/re)
        return top-re*(1-math.sqrt(max(0, 1-(1-d)**2)))+.006*(1-q)
    n = 28 if spare() else 36
    rows = [[(x, y, z) for x, y in egg(w-2*i, l-2*i, 4, n)] for i, z in ((0, top-.13), (0, top-re))]
    rows += [[(x*q, y*q, height(x*q, y*q)) for x, y in egg(w, l, 4, n)] for q in ((.985, .93, .8, .02) if spare() else (.992, .975, .94, .88, .6, .3, .02))]
    m = loft(rows, SHEET, (0, 0, top-1), cap1=True)
    def cover(y0, y1, lift, mat, hem, nu=15, nv=20):
        nu, nv = (nu, nv) if not spare() else (9, 5 if nv < 10 else 10)
        g = []
        for j in range(nv+1):
            t = j/nv
            y = y0+(y1-y0)*(1-(1-t)**1.0) if y0 > -b*.9 else -b*.998+(y1+b*.998)*t**1.5
            e = min(1, (y1-y)/hem, (y-y0)/hem if y0 > -b*.9 else 1)
            for i in range(nu+1):
                u = math.sin(math.pi/2*(2*i/nu-1))
                x = u*half(y)*(1.006 if abs(u) > .99 else 1)
                fold = .005*math.sin(9*y+5*x+seed)*math.sin(4*y-7*x+2*seed)+.003*math.sin(17*x+6*y)
                g.append((x, y, height(x, y)+(lift+fold*(1-u**6))*math.sqrt(max(0, 1-(1-e)**2))-.002*(e <= 0)))
        n = nu+1
        q = [(j*n+i, j*n+i+1, (j+1)*n+i+1, (j+1)*n+i) for j in range(nv) for i in range(nu)]
        return facing(Mesh().add(g, q, mat, smooth=True), (0, 0, top-3))
    m.join(cover(-b, l*.075, .016, blanket, .02)).join(cover(l*.05, l*.20, .026 if not spare() else .036, SHEET, .015, 15, 8))
    m.join(pebble(min(.52, w*.72), .32, .11, SHEET, 3.4, 1.7, n=32 if not spare() else 22, rows=11 if not spare() else 16).turned("x", 4).at(0, l*.345, top+.045))
    return held(m) if spare() else m


def bunk(ship, x, y, z, length=2.0, w=.85, side=1, levels=1, turn=0, colour=BLANKET, ladder=True):
    """Bed pod along Y with its back to the wall on `side` (+1 is +X). Two levels get posts and a ladder. turn swings it about Z."""
    m, L = Mesh(), length
    for k in range(levels):
        h = k*1.05
        edge = [(.0, .24), (0, .345), (.006, .362), (.02, .370), (.034, .362), (.040, .345), (.042, .27)]
        low = [(.13, 0), (.12, .015), (.085, .05), (.07, .10), (.03, .17)] if k == 0 else [(.20, .165), (.12, .170), (.05, .19)]
        if spare():
            edge = [edge[i] for i in (0, 1, 3, 5)]
        g = rise(lambda i: egg(w-2*i, L-2*i, 4, 36 if not spare() else 28), [(i, a+h) for i, a in low+edge], "bone", k > 0, True)
        m.join(held(g) if spare() else g)
        m.join(bedding(w-.10, L-.10, .44+h, colour, k+1))
        s = -side
        xr = s*(w/2-.02)
        m.join(vein([(xr, -L*.06, h+.36), (xr, -L*.045, h+.47), (xr, .05*L, h+.52), (xr, L*.20, h+.52), (xr, L*.295, h+.47), (xr, L*.31, h+.36)], .015, IVORY))
        if spare():
            continue
        m.join(vein([(side*w*.30, L*.462, h+.36), (side*w*.30, L*.47, h+.56), (side*w*.24, L*.43, h+.66)], .009, IVORY, (1, 0)))
        m.join(pebble(.07, .10, .045, IVORY, 2.4, n=18, rows=7).at(side*w*.23, L*.415, h+.67)).join(pebble(.05, .075, .012, "lightwarm", 2.4, n=14, rows=5).at(side*w*.23, L*.415, h+.646))
    if levels > 1:
        for a in (-1, 1):
            for b in (-1, 1):
                p = [(a*w*(.412+q), b*L*(.417+q*.3), v) for q, v in ((0, .33), (.03, .7), (.03, 1.0), (-.01, 1.26))]
                m.join(limb(p, [.042, .028, .030, .046], IVORY))
        if ladder:
            xl = -side*(w/2+.055)
            for b in (-.19, .19):
                yb = -L/2+.36+b
                m.join(vein([(xl, yb, 0), (xl, yb, .7), (xl, yb, 1.45), (xl+side*.03, yb, 1.53), (xl+side*.075, yb, 1.50), (xl+side*.08, yb, 1.41)], .016, IVORY, (1, 1)))
            for v in np.arange(.27, 1.40, .28):
                m.join(limb([(xl, -L/2+.17, v), (xl, -L/2+.55, v)], .013, INK))
    ship.inside.join(m.turned("z", turn).at(x, y, z))
    size = (w, L) if round(turn/90) % 2 == 0 else (L, w)
    ship.solid((x, y, z+.3+(levels-1)*.6), (*size, .6+(levels-1)*1.2), kind="furniture")


# ---------------------------------------------------------------- tables, counters and what stands on them
def mug(mat=PEARL):
    m = lathe([(.030, 0), (.036, .006), (.040, .05), (.040, .088), (.0385, .091), (.036, .088), (.035, .02), (0, .018)], mat, 20)
    m.join(lathe([(.0355, .07), (0, .07)], pal("#3A2418", .2), 20))
    return m.join(limb([(.038, 0, .074), (.060, 0, .070), (.064, 0, .045), (.054, 0, .022), (.037, 0, .020)], .0045, mat))


def bowl(mat=PEARL, r=.085):
    return lathe([(r*.45, 0), (r*.5, .004), (r*.85, r*.42), (r, r*.72), (r*.985, r*.75), (r*.95, r*.72), (r*.78, r*.40), (r*.4, .012), (0, .010)], mat, 28)


def table(ship, x, y, z, r=.55, h=.74, things=2):
    m = lathe([(.36, 0), (.35, .012), (.28, .03), (.16, .08), (.095, .20), (.085, h*.55), (.12, h*.78), (.26, h-.07), (r*.85, h-.045), (r*.99, h-.036), (r*1.012, h-.022),
                 (r*1.012, h-.008), (r*1.0, h), (r*.955, h+.001), (r*.945, h-.003)], "bone", 28)
    m.join(lathe([(r*.95, h-.004), (r*.94, h-.002), (0, h-.002)], SLATE, 28))
    for k in range(things if fine() else 0):
        a = 2.2*k+.6
        m.join((mug() if k % 2 == 0 else bowl()).turned("z", 70*k).at(r*.60*math.cos(a), r*.60*math.sin(a), h-.002))
    ship.inside.join((held(m) if spare() and r > .5 else m).at(x, y, z))
    ship.solid((x, y, z+h/2), (r*1.5, r*1.5, h), kind="furniture")


def microscope():
    m = plate(.17, .24, .03, IVORY, 3, .012)
    m.join(limb([(0, .085, .02), (0, .10, .16), (0, .075, .28), (0, .02, .33)], [.026, .022, .022, .028], IVORY))
    m.join(P.cyl(.024, .15, INK, 20, bevel=.004).at(0, 0, .19)).join(P.cyl(.012, .05, STEEL, 16).at(0, 0, .145))
    m.join(limb([(0, 0, .33), (0, -.02, .37), (0, -.075, .42)], .018, INK)).join(plate(.11, .11, .008, INK, 4, .003).at(0, 0, .115))
    m.join(limb([(0, .085, .11), (0, .03, .115)], .012, IVORY))
    for s in (-1, 1):
        m.join(P.cyl(.022, .014, INK, 18, bevel=.003).turned("y", 90*s).at(s*.022, .092, .12))
    return m.join(led("lightcool", .009).at(0, 0, .031))


def tubes(n=6):
    """Sample tubes in a rack."""
    n = min(n, 4) if spare() else n
    m = plate(n*.045+.03, .075, .014, IVORY, 4, .005).join(plate(n*.045+.03, .075, .010, IVORY, 4, .004).at(z=.07))
    for s in (-1, 1):
        m.join(limb([(s*(n*.0225+.004), 0, .008), (s*(n*.0225+.004), 0, .075)], .007, IVORY))
    for k in range(n):
        c = ("#7F938C", "#9C5C38", "#B9772F", "#5E7347")[k % 4]
        m.join(lathe([(.006, .012), (.0125, .020), (.0125, .105)], pal(c, .15), 14).at((k-(n-1)/2)*.045)).join(lathe([(.0145, .100), (.0145, .122), (.011, .126), (0, .126)], INK, 14).at((k-(n-1)/2)*.045))
    return m


def vice():
    """Bench vice: fixed jaw, sliding jaw, screw and its bar."""
    m = lathe([(.075, 0), (.07, .012), (.045, .03), (.04, .06)], "darkmetal", 24)
    m.join(plate(.10, .17, .045, "darkmetal", 3.5, .010).at(0, .01, .055)).join(plate(.13, .045, .075, "darkmetal", 4, .010).at(0, .045, .09))
    m.join(plate(.055, .20, .035, STEEL, 5, .006).at(0, -.07, .065)).join(plate(.13, .040, .095, "darkmetal", 4, .010).at(0, -.075, .07))
    for y in (.020, -.053):
        m.join(P.box(.115, .008, .035, STEEL, .002, (0, y, .145)))
    m.join(P.rod((0, -.09, .082), (0, -.21, .082), .013, STEEL, 16)).join(limb([(-.085, -.195, .082), (.085, -.195, .082)], .006, STEEL))
    for s in (-1, 1):
        m.join(pebble(.018, .018, .018, STEEL, 2, n=12, rows=6).at(s*.088, -.195, .082))
    return m


def tools():
    """Tools on a magnetic strip, for a wall. Facing +Z, handles down."""
    m = plate(.72, .06, .018, IVORY, 5, .007, sink=.03)
    red, z = pal("#9A2F22", .5), .024
    def handle(x, c, l=.10):
        return limb([(x, -.075, z), (x, -.075-l*.5, z), (x, -.075-l, z)], [.010, .014, .012], c)
    for k, x in enumerate((-.29, -.21, -.13)):                 # screwdrivers
        m.join(P.rod((x, .02, z), (x, -.075, z), .0045, STEEL, 10)).join(handle(x, (AMBER, red, INK)[k]))
    m.join(P.box(.026, .20, .007, STEEL, .003, (-.03, -.07, z)))                                # spanner: open jaw above, ring below
    for s in (-1, 1):
        m.join(limb([(-.03+s*.008, .025, z), (-.03+s*.024, .045, z), (-.03+s*.017, .068, z)], .007, STEEL))
    m.join(limb([(-.03+.018*math.cos(t), -.182+.018*math.sin(t), z) for t in np.linspace(0, 2*math.pi, 13)], .006, STEEL))
    m.join(P.rod((.08, .045, z+.008), (.08, -.10, z), .009, pal("#7A5B48", .6), 12)).join(handle(.08, INK, .09))   # hammer
    m.join(P.cyl(.016, .055, STEEL, 18, bevel=.003).turned("y", 90).at(.058, .045, z+.008)).join(limb([(.055, .045, z+.008), (.02, .040, z+.008)], [.013, .005], STEEL))
    for s in (-1, 1):                                          # pliers
        m.join(limb([(.21-s*.010, .055, z), (.21-s*.004, .015, z), (.21+s*.012, -.04, z), (.21+s*.020, -.14, z)], [.006, .009, .009, .008], STEEL if s > 0 else STEEL))
        m.join(limb([(.21+s*.013, -.05, z), (.21+s*.021, -.10, z), (.21+s*.020, -.145, z)], .0105, red))
    m.join(P.cyl(.010, .012, INK, 14).at(.21, .012, z))
    return m.join(P.cyl(.012, .012, STEEL, 6).at(.31, .0, z-.005)).join(limb([(.31, .0, z), (.31, -.15, z)], [.006, .007], STEEL)).join(handle(.31, INK, .06).at(0, -.05, 0))


def tap():
    m = lathe([(.034, 0), (.030, .012), (.018, .03), (.014, .06)], IVORY, 20)
    m.join(limb([(0, 0, .04), (0, 0, .20), (0, -.045, .265), (0, -.115, .255), (0, -.135, .20)], [.013, .012, .011, .011, .013], IVORY))
    return m.join(limb([(.012, 0, .07), (.05, 0, .085), (.085, 0, .10)], [.009, .007, .009], AMBER))


def cooker():
    """Food maker: a soft-cornered cabinet with an oven door, a hatch that fills mugs, and its controls."""
    m = rise(lambda i: egg(.66-2*i, .36-2*i, 5, 40), [(.02, 0), (0, .02), (0, .46), (.008, .485), (.03, .50), (.06, .505)], IVORY)
    m = m.join(patch(flat, .30, .27, INK, .06, .014, .006), chain(T(-.13, -.172, .24), FRONT))
    m.join(patch(flat, .22, .17, pal("#15191A", .08), .045, .004, .002), chain(T(-.13, -.186, .23), FRONT)).join(pull(.20, IVORY, .008), chain(T(-.13, -.185, .345), FRONT))
    m.join(patch(flat, .16, .21, pal("#17191A", .5), .05, .004, .002), chain(T(.17, -.176, .165), FRONT))
    m.join(plate(.15, .11, .016, IVORY, 3, .006).at(.17, -.205, .055)).join(lathe([(.018, 0), (.014, .03), (.02, .05)], STEEL, 16).at(.17, -.20, .225)).join(limb([(.17, -.17, .27), (.17, -.20, .265)], .02, STEEL))
    m.join(mug(), T(.17, -.205, .071))
    for k, c in enumerate(("lightgreen", "lightamber", "lightcool")):
        m.join(led(c, .006), chain(T(.12+.05*k, -.180, .315), FRONT)).join(stud(.011, (AMBER, PEARL, PEARL)[k]), chain(T(.12+.05*k, -.180, .365), FRONT))
    return m


def med_kit():
    """Instrument tray and bottles."""
    m = plate(.34, .20, .012, STEEL, 4, .005).join(limb([(x, y, .016) for x, y in egg(.33, .19, 4, 20)+[egg(.33, .19, 4, 20)[0]]], .005, STEEL))
    for k in range(4):
        m.join(limb([(-.11+.045*k, -.06, .018), (-.11+.045*k, .01, .020), (-.11+.045*k, .065, .018)], [.003, .005, .002], STEEL))
    for k, c in enumerate(("#B9772F", "#7F938C", "#D9D5C8")):
        m.join(lathe([(.022, 0), (.025, .006), (.025, .075), (.012, .095), (.012, .105)], pal(c, .2), 18).at(.24+.065*k, .02)).join(P.cyl(.015, .022, INK, 18, bevel=.003).at(.24+.065*k, .02, .103))
    return m


def drawer(w, h, r, v):
    """The face of a drawer or a door."""
    m = patch(flat, w, h, IVORY, r, .012, v=v)
    return held(m) if spare() else m


def counter(ship, x, y, z, w, d, h=.9, kind="plain", front=None):
    """Grown worktop, w along X and d along Y. front: the way its drawers open, such as (1, 0). It needs clear floor there.
    kind: plain, galley, lab, bench or med decides what stands on it."""
    f = front or ((-math.copysign(1, x), 0) if w < d else (0, -1))
    turn = math.degrees(math.atan2(f[0], -f[1]))
    L, D = (d, w) if abs(f[0]) > .5 else (w, d)
    r = .11
    shape = lambda i: P.rounded(L-2*i, D-2*i, max(.02, r-i), 8)
    m = rise(shape, [(.055, 0), (.055, .07), (.045, .085), (0, .105), (0, h-.045)], "grown", False, False)
    sink = kind == "galley" and L > 1.2
    top = [(.03, h-.062), (-.012, h-.055), (-.020, h-.040), (-.020, h-.018), (-.014, h-.005), (0, h)]
    m.join(rise(shape, top, IVORY, False, False))
    hole = [(-L*.27+a, b-.01) for a, b in egg(.42, min(.34, D*.62), 3, 32)]
    m.join(P.sheet(shape(0), [hole] if sink else [], h, SLATE))
    if sink:
        rows = [[(-L*.27+(a+L*.27)*q, -.01+(b+.01)*q, h+o) for a, b in hole] for q, o in ((1.05, .001), (1.04, .006), (1.0, .006), (.97, -.005), (.92, -.12), (.75, -.15), (.05, -.155))]
        m.join(loft(rows, STEEL, (-L*.27, 0, h+3), False, cap1=True)).join(lathe([(.022, .002), (.018, .003), (0, .001)], INK, 16).at(-L*.27, 0, h-.155))
        m.join(tap(), T(-L*.27, D*.36, h))
    n = max(1, round((L-.16)/.46))
    wide = (L-.16)/n
    for k in range(n):                                         # drawers and doors by turns
        at = chain(T(-(L-.16)/2+wide*(k+.5), -D/2, 0), FRONT)
        if k % 2 == 0:
            for zz, hh in ((.215, .17), (.405, .17), (h-.06-.13, .20))if h > .85 else ((.27, .26), (h-.06-.16, .24)):
                m.join(drawer(wide-.03, hh, .035, zz), at).join(pull(.12), chain(at, T(0, zz+hh*.18, .012)))
        else:
            hh = h-.06-.15
            m.join(drawer(wide-.03, hh, .05, .13+hh/2), at).join(pull(.12).turned("z", 90), chain(at, T(-wide*.36, .13+hh*.72, .012)))
    if fine():
        if kind == "galley":
            m.join(cooker(), T(L*.26, D/2-.185, h)).join(bowl(), T(-L*.27+.30, .02, h)).join(bowl(PEARL, .075), T(-L*.27+.30, .02, h+.012))
        elif kind == "lab":
            m.join(microscope(), T(-L*.28, .0, h)).join(tubes(), T(L*.08, D*.2, h)).join(tubes(5), T(L*.30, -.02, h))
            for k in range(3):
                m.join(lathe([(.040, 0), (.045, .003), (.045, .012), (.043, .013), (0, .012)], pal("#AEB9B4", .1), 24).at(L*.03+.10*k, -D*.24, h))
        elif kind == "bench":
            m.join(vice(), T(-L*.34, -D/2+.14, h)).join(plate(.30, .18, .008, INK, 4, .003), T(L*.05, 0, h))
            for k in range(5):
                m.join(P.cyl(.014, .012, STEEL, 6).at(L*.05-.10+.05*k, .03*(-1)**k, h+.008))
        elif kind == "med":
            m.join(med_kit(), T(-min(.1, L*.1), 0, h))
    ship.inside.join(m.turned("z", turn).at(x, y, z))
    ship.solid((x, y, z+h/2), (w, d, h), kind="furniture")


# ---------------------------------------------------------------- cupboards, suits, stores
def locker(ship, x, y, z, faces, w=.72, d=.46, h=1.86, doors=2):
    """Tall cupboard that grows out of the wall behind it."""
    turn = math.degrees(math.atan2(faces[0], -faces[1]))
    shape = lambda i: egg(w-2*i, d-2*i, 4, 48)
    m = rise(shape, [(-.03, 0), (-.018, .02), (0, .07), (0, h*.5), (0, h-.14), (.012, h-.07), (.045, h-.02), (.09, h), (.14, h+.004)], "bone")
    face = lambda a, b, o: (a*(1+0*o), -(d/2+o)*max(0, 1-abs(2*a/w)**4)**.25, b)
    ww = w*.80/doors
    for k in range(doors):
        c = (k-(doors-1)/2)*(ww+.012)
        m.join(patch(face, ww, h-.34, "grown", .07, .014, .007, u=c, v=.12+(h-.34)/2))
        s = 1 if c < 0 or doors == 1 else -1
        at = lambda a, b: frame(face(a, b, .014), np.subtract(face(a, b, .1), face(a, b, .0)))
        m.join(pull(.16, IVORY, .008).turned("z", 90), at(c+s*ww*.36, h*.52)).join(led("lightgreen", .006), at(c+s*ww*.36, h*.62))
        for j in range(3 if spare() else 0):
            m.join(P.box(ww*.44, .010, .012, INK, 0), at(c, h*.78-.035*j))
        for j in range(0 if spare() else 4):
            m.join(limb([face(c-ww*.22, h*.78-.035*j, .013), face(c, h*.78-.035*j+.005, .017), face(c+ww*.22, h*.78-.035*j, .013)], .006, INK, bend=0))
    ship.inside.join(m.turned("z", turn).at(x, y, z))
    ship.solid((x, y, z+h/2), (w, d, h) if abs(faces[1]) > .5 else (d, w, h), kind="furniture")


def suit(ship, x, y, z, faces, colour="#8B8578"):
    """A pressure suit on its stand: the maker's overlapping bands, round helmet in an ivory hood."""
    turn = math.degrees(math.atan2(faces[0], -faces[1]))
    band, dark = pal(colour, .5), pal("#3E4548", .8)
    m = lathe([(.27, 0), (.26, .014), (.16, .035), (.05, .05), (.035, .10)], "bone", 28).join(limb([(0, .12, .04), (0, .15, .6), (0, .13, 1.2), (0, .04, 1.42)], .022, IVORY))
    for s in (-1, 1):
        m.join(limb([(s*.10, 0, .92), (s*.12, -.01, .72), (s*.125, .0, .50), (s*.13, .01, .20)], [.095, .088, .070, .058], dark))
        m.join(pebble(.125, .29, .12, band, 2.6, 2.4, n=24).at(s*.135, -.045, .115)).join(pebble(.13, .30, .05, HOSE, 2.8, 3, n=24, rows=7).at(s*.135, -.045, .070))
        m.join(limb([(s*.20, 0, 1.36), (s*.275, .0, 1.24), (s*.30, -.02, 1.06), (s*.285, -.07, .86)], [.075, .070, .058, .048], dark))
        m.join(pebble(.085, .10, .15, band, 2.4, n=20).at(s*.283, -.08, .79))
        for v, r in ((.66, .098), (.60, .092), (.36, .076), (.30, .072))[::2 if spare() else 1]:
            m.join(lathe([(r*.80, -.03), (r*1.06, -.024), (r*1.08, .018), (r*.80, .03)], band, 20).at(s*.125, 0, v))
        for t in (0, 1, 2):
            m.join(pebble(.19-.02*t, .20-.02*t, .07, band, 2.4, n=20, rows=7).turned("y", s*-28).at(s*(.225+.025*t), 0, 1.36-.055*t))
    for k in range(6):
        v, r = .93+.085*k, (.155, .150, .158, .175, .190, .185)[k]
        m.join(loft([[(a*q, b*.72*q, v+o) for a, b in egg(2*r, 2*r, 2.4, 30 if not spare() else 34)] for q, o in ((.95, -.055), (1.05, -.045), (1.07, .02), (.98, .05), (.6, .055))], band, None, cap0=True, cap1=True))
    m.join(limb([(-.16, -.115, 1.33), (-.02, -.150, 1.16), (.13, -.125, 1.00)], .014, COPPER))
    m.join(pebble(.13, .06, .10, IVORY, 2.6, n=20).at(0, -.135, 1.20)).join(led("lightgreen", .007), chain(T(-.025, -.166, 1.21), FRONT)).join(led("lightamber", .007), chain(T(.025, -.166, 1.21), FRONT))
    m.join(lathe([(.135, 1.40), (.142, 1.415), (.142, 1.44), (.13, 1.45)], COPPER, 28)).join(pebble(.30, .31, .32, IVORY, 2.1, n=32, rows=13).at(0, .012, 1.575))
    m.join(pebble(.235, .24, .215, pal("#12191B", .06), 2.2, n=30, rows=12).at(0, -.055, 1.58)).join(limb([(a, -.056-.12*math.sqrt(max(0, 1-(a/.1175)**2-(b/.1075)**2)), 1.58+b) for a, b in egg(.186, .166, 2.2, 20)+[egg(.186, .166, 2.2, 20)[0]]], .009, COPPER))
    m.join(pebble(.30, .15, .46, IVORY, 3, 2.6, n=28).at(0, .185, 1.18)).join(vein([(.08, .16, 1.40), (.17, .06, 1.42), (.13, -.10, 1.33), (.05, -.125, 1.24)], .011, HOSE))
    ship.inside.join(m.turned("z", turn).at(x, y, z))
    ship.solid((x, y, z+.9), (.6, .5, 1.8), kind="furniture")


def extinguisher(ship, x, y, z, faces):
    """Hangs in a cradle on the wall behind it, 0.35 m up, near (x, y)."""
    back = np.array([-faces[0], -faces[1], 0.0])
    c = np.array([x, y, z+.60])
    c = c+back*(reach(ship, c, back)-.15)
    turn = math.degrees(math.atan2(faces[0], -faces[1]))
    m = held(P.extinguisher().at(0, 0, -.25))
    for v in (-.14, .10):
        far = reach(ship, c+[0, 0, v], back)+.04
        m.join(limb([(-.075, -.04, v), (-.092, .02, v), (-.05, .085, v), (0, .105, v), (.05, .085, v), (.092, .02, v), (.075, -.04, v)], .010, IVORY))
        m.join(limb([(0, .10, v), (0, far, v)], [.014, .030], IVORY))
    m.join(plate(.20, .20, .018, IVORY, 2, .008).at(0, 0, -.268)).join(limb([(0, .08, -.26), (0, reach(ship, c+[0, 0, -.26], back)+.04, -.24)], [.018, .03], IVORY))
    ship.inside.join(m.turned("z", turn).at(*c))


def desk(ship, x, y, z, turn=0, name=None, w=.6, h=.42, high=1.2):
    """A work place on one foot: a sloping key panel facing -Y before turning, and over it an oval screen if it has a name."""
    m = held(lathe([(.27, 0), (.265, .012), (.20, .035), (.10, .09), (.075, .25), (.075, .50), (.12, .62), (.20, .665), (.14, .675), (.09, .692), (0, .692)], "bone", 28))
    top = lambda a, b, o=0.0: (a, b, .72+.22*b+o)
    n, keep = (30, held) if spare() else (40, lambda q: q)
    m.join(keep(loft([[top(a*(1-i), b*(1-i), o) for a, b in egg(.86, .46, 3.2, n)] for i, o in ((.10, -.06), (.03, -.052), (0, -.035), (0, -.015), (.012, -.004), (.03, 0), (.05, 0))], IVORY, (0, 0, .69), cap0=True)))
    m.join(keep(loft([[top(a*q, b*q, .0005) for a, b in egg(.86, .46, 3.2, n)] for q in (.945, .5, .02)], SLATE, (0, 0, 0), cap1=True)))
    if fine():
        up = lambda a, b: frame(top(a, b, .001), (0, -.22, 1), (0, 1, 0))
        for k in range(12):
            m.join(P.box(.026, .018, .010, ("lightgreen", AMBER, PEARL, PEARL, "lightamber", PEARL)[k*5 % 6], .003 if not spare() else 0), up(-.27+.05*(k % 6), -.10+.05*(k//6)))
        m.join(gauge(.034, .4), up(.12, -.07)).join(gauge(.034, .6), up(.22, -.07)).join(limb([top(-.30, -.165, .004), top(.30, -.165, .004)], .005, "lightcool"))
    if name:
        m.join(limb([(0, .10, .70), (0, .17, .84), (0, .10, high-h*.2)], [.05, .032, .04], IVORY))
    M = chain(T(x, y, z), rot("z", turn))
    ship.inside.join(m.moved(M))
    c = M @ np.array([0, .03, high, 1])
    if name:
        screen(ship, name, tuple(c[:3]), w, h, turn, 12, back=False)
    ship.solid((x, y, z+.4), (.75, .75, .8), kind="furniture")


def planter(ship, x, y, z, seed=0, r=.85):
    """A grown tub with soil and leafy plants."""
    rng = np.random.default_rng(seed)
    m = lathe([(r*.62, 0), (r*.66, .02), (r*.80, .14), (r*.95, .32), (r, .44), (r*1.005, .485), (r*.985, .505), (r*.945, .505), (r*.92, .485), (r*.90, .42)], "bone", 28)
    v = [(0, 0, .455)]+[(r*.91*q*math.cos(t), r*.91*q*math.sin(t), .43+.018*math.sin(5*t+9*q)) for q in (.5, 1) for t in np.linspace(0, 2*math.pi, 24, endpoint=False)]
    f = [(0, 1+k, 1+(k+1) % 24) for k in range(24)]+[(1+k, 25+k, 25+(k+1) % 24, 1+(k+1) % 24) for k in range(24)]
    m.join(Mesh().add(v, f, pal("#3A2B20", .95), smooth=True))
    kinds = (("#4C6340", "#5E7347"), ("#5E7347", "#7C8A4C"), ("#6B4A3C", "#7E6240"))
    for k in range(5 if spare() else 7):
        a, q = k*2.4+rng.uniform(-.2, .2), r*(.16+.10*k)*.95
        c = np.array([q*math.cos(a), q*math.sin(a), .43])
        dark, light = (pal(s, .65) for s in kinds[(k+seed) % 3])
        h = rng.uniform(.35, .85)*(1.15-.08*k)
        lean = np.array([math.cos(a), math.sin(a), 0])*.16
        J = 5 if spare() else 8
        ts = [0]+[.25+.75*(j+1)/J for j in range(J)]
        m.join(limb([c+lean*t*t+[0, 0, h*t] for t in ts], [.012-.008*t for t in ts], dark, bend=0, ends=False))
        for j in range(J):
            t = .25+.75*(j+1)/J
            b, ln = c+lean*t*t+[0, 0, h*t], rng.uniform(.13, .22)*(1.25-.6*t)
            g = leaf(b, 2.4*j+k, ln, ln*.42, light if j % 2 else dark, .5-t*.2+.5*(j == J-1))
            m.join(held(g) if spare() else g)
    ship.inside.join(m.at(x, y, z))
    ship.solid((x, y, z+.3), (r*1.76, r*1.76, .6), kind="furniture")


def leaf(at, turn, length, width, mat, up=.4):
    """One blade, arched, seen from both sides."""
    d, s = np.array([math.cos(turn), math.sin(turn), 0]), np.array([-math.sin(turn), math.cos(turn), 0])
    ts, ws = (0, .2, .45, .72, 1), (.05, .75, 1, .7, .02)
    v = [at+d*length*t*(1-.15*t)+np.array([0, 0, length*(up*t*1.6-1.1*t*t+.10*abs(u))])+s*u*width*w/2 for t, w in zip(ts, ws) for u in (-1, 0, 1)]
    f = [(i*3+j, i*3+j+1, i*3+j+4, i*3+j+3) for i in range(4) for j in range(2)]
    return Mesh().add(v, f, mat, smooth=True).join(Mesh().add(v, [q[::-1] for q in f], mat, smooth=True))


# ---------------------------------------------------------------- screens and dashboards
def screen(ship, name, pos, w, h, turn=0, tilt=0, stalk=0.0, back=True):
    """Oval screen facing -Y before turning; `turn` is about Z in degrees, tilt leans it back. It stands on a stalk of that length,
    or an arm holds it to the wall behind."""
    p = ship.part(name, pos, where="inside")
    m = chain(rot("z", turn), rot("x", -tilt))
    ring = lambda k, o, y: [(x+math.copysign(o, x)*abs(x)/(w/2), y, z+o*z/(h/2)) for x, z in ((a*k, b*k) for a, b in egg(w, h, 2.9, 44))]
    b = min(w, h)*.09
    rows = [ring(.02, 0, .075), ring(.45, 0, .072), ring(.80, 0, .055), ring(1, b*.5, .022), ring(1, b*.95, .002), ring(1, b, -.012), ring(1, b*.8, -.024), ring(1, b*.4, -.029), ring(1, .002, -.024), ring(1, -.001, -.012)]
    g = loft(rows, IVORY, (0, .02, 0), cap0=True)
    e = ring(1, 0, -.013)
    f = Mesh().add(e, [tuple(range(len(e)))], "screen", [[(.5+.5*x/(w/2), .5+.5*z/(h/2)) for x, _, z in e]])
    g.join(facing(f, (0, -5, 0), False))
    p.join(g.moved(m))
    ship.screen(name, p, (w, h))
    c, r = np.asarray(pos, float), chain(rot("z", turn))[:3, :3]
    if stalk:
        o = r @ np.array([0, .05, 0])
        ship.inside.join(limb([c+o, c+o+[0, 0, -h*.45], c+o*.6+[0, 0, -h/2-stalk]], [.026, .022, .034], IVORY))
    elif back:
        d = r @ np.array([0, 1.0, 0])
        t = reach(ship, c, d)
        if t > .10:
            q = max(.022, min(.05, h*.09))
            ship.inside.join(limb([c+d*.05, c+d*(t*.5)+[0, 0, -.02], c+d*(t+.03)], [q*1.2, q, q*1.4], IVORY))
        wall = on_wall(ship, c-d*.02, d)
        ship.inside.join(plate(w*.42+.03, h*.5+.03, .02, IVORY, 2.6, .010, sink=.05).moved(wall))


def console(ship, x, y, z, w, screens, h=.72, d=.5):
    """Dashboard grown across the front of a seat, with foot rests. screens: name, x, width, height."""
    prof = [(d*.72, 0), (.12, 0), (.03, .05), (-.01, h*.35), (-.075, h*.70), (-.205, h-.10), (-.235, h-.055), (-.215, h-.02), (-.10, h+.025), (.06, h+.075), (.20, h+.12), (.30, h+.135), (d*.85, h+.10), (d, h-.02), (d, h*.4)]
    sec, _ = curve([(0, *q) for q in prof+prof[:1]], bend=10)
    us = [-1, -.997, -.985, -.96, -.92]+list(np.linspace(-.85, .85, 17 if fine() else 5))+[.92, .96, .985, .997, 1]
    rows = []
    for u in us:
        k = max(.05, 1-abs(u)**24)**.5
        mid = np.array([0, d*.35, h*.5])
        rows.append([(x+w/2*u, y+q[1]-.16*u*u*max(0, 1-max(0, q[1])/.2)**.5, z+max(0, q[2]-.05*u*u*(q[2] > .1))) for q in (mid+(p-mid)*k for p in sec[:-1])])
    m = loft(rows, "grown", (x, y+d*.35, z+h*.45), cap0=True, cap1=True)
    lip = lambda u, a, o: (x+w/2*u, y+a-.16*u*u*max(0, 1-max(0, a)/.2)**.5, z+float(np.interp(a, [-.215, -.10, .06], [h-.02, h+.025, h+.075]))-.05*u*u+o)
    m.join(limb([lip(u, -.215, -.024) for u in np.linspace(-.97, .97, 11)], .020, IVORY))
    if fine():
        up = lambda p: frame(p, (0, -.33, 1), (0, 1, 0))
        for k in range(18):                                    # keys in groups of three
            u = -.86+.72*(k//3)/2.1+.055*(k % 3)
            if abs(u) < .84:
                m.join(stud(.009, ("lightgreen", AMBER, PEARL, PEARL, "lightamber", PEARL)[k*5 % 6]), up(lip(u, -.135, .001)))
        for u in (-.42, .42):                                  # gauges between the screens
            m.join(gauge(.028, .4+.3*u), up(lip(u*1.02, -.055, .002)))
        for s in (-1, 1):                                      # two levers with round knobs
            m.join(lathe([(.03, -.004), (.026, .008), (.010, .012)], INK, 16), up(lip(s*.09, -.10, 0)))
            a = np.array(lip(s*.09, -.10, 0))
            m.join(limb([a, a+[0, .012, .05], a+[0, .02, .075]], [.006, .005, .006], STEEL)).join(pebble(.026, .026, .026, AMBER if s > 0 else INK, 2, n=14, rows=7).at(*(a+[0, .022, .088])))
            m.join(shell([(y-.02, z+.07), (y+.03, z+.15), (y+.055, z+.23)], [.045, .05, .045], .009, INK, x=x+s*.14, n=12))              # foot rests on arms
            m.join(limb([(x+s*.14, y+.02, z+.13), (x+s*.14, y+.09, z+.14)], .014, IVORY))
    ship.inside.join(m)
    ship.solid((x, y+d/2-.1, z+h/2), (w, d+.2, h), kind="furniture")
    for name, dx, sw, sh in screens:
        u = dx*2/w
        screen(ship, name, (x+dx, y+.07-.14*u*u, z+h+.09+sh*.52), sw, sh, turn=-u*14, tilt=22, stalk=.06)


# ---------------------------------------------------------------- the eight machines
def torus(r, t, mat, n=24, wave=0.0, lobes=6):
    """Ring round Z."""
    return limb([((r+wave*math.cos(lobes*a))*math.cos(a), (r+wave*math.cos(lobes*a))*math.sin(a), 0) for a in np.linspace(0, 2*math.pi, n+1)], t, mat)


def coil(r, w, turns, mat=COPPER):
    """Winding round Z: turns side by side over a width w."""
    turns = 3 if spare() else turns
    t = w/turns/2
    p = []
    for k in range(turns):
        c = w*(k+.5)/turns-w/2
        p += [(r+t*.95*math.sin(a), c-t*math.cos(a)) for a in np.linspace(.3, math.pi-.3, 3)]
    return lathe([(r-.01, -w/2)]+p+[(r-.01, w/2)], mat, 28)


def _reactor(m):
    pr = [(.20, .10), (.33, .22), (.425, .42), (.455, .62), (.452, .70)]
    up = [(.452, .82), (.44, .92), (.385, 1.10), (.27, 1.27), (.17, 1.36), (.15, 1.40)]
    m.join(lathe([tuple(q[1:]) for q in curve([(0, *q) for q in pr])[0]], "grown", 32)).join(lathe([tuple(q[1:]) for q in curve([(0, *q) for q in up])[0]], "grown", 32))
    m.join(lathe([(.43, .69), (.434, .76), (.43, .83)], "lightamber", 32))
    for v in (.70, .82):
        m.join(torus(.455, .020, IVORY, 32).at(z=v))
    for a in range(8):                                         # bars over the glow
        t = math.radians(45*a+22.5)
        m.join(limb([(.462*math.cos(t), .462*math.sin(t), v) for v in (.69, .76, .83)], .014, IVORY, ends=not spare()))
    for v, r in ((.40, .428), (1.02, .415)):
        m.join(coil(r, .13, 5).at(z=v))
        if not spare():
            m.join(torus(r+.006, .013, IVORY, 32).at(z=v-.078)).join(torus(r+.002, .013, IVORY, 32).at(z=v+.078))
    m.join(lathe([(.16, 1.36), (.205, 1.375), (.21, 1.41), (.17, 1.44), (.11, 1.45), (0, 1.455)], IVORY, 28))
    for a in range(5):                                         # control rods
        t = math.radians(72*a)
        m.join(P.cyl(.017, .10, STEEL, 14, bevel=0 if spare() else .003).at(.075*math.cos(t), .075*math.sin(t), 1.44)).join(P.cyl(.024, .022, AMBER, 14, bevel=0 if spare() else .004).at(.075*math.cos(t), .075*math.sin(t), 1.535))
    for a in (60, 120, 240, 300):                              # legs that hold it, from floor to crown
        t = math.radians(a)
        m.join(limb([(q*math.cos(t), q*.92*math.sin(t), v) for q, v in ((.41, .08), (.50, .30), (.545, .70), (.49, 1.08), (.33, 1.32), (.19, 1.41))], [.050, .038, .032, .032, .034, .040], "bone"))
    for a in (30, 150, 210, 330):                              # coolant: down from the crown and into the base
        t = math.radians(a)
        m.join(vein([(q*math.cos(t), q*.9*math.sin(t), v) for q, v in ((.17, 1.40), (.32, 1.43), (.49, 1.20), (.545, .80), (.515, .40), (.42, .09))], .020, COPPER))


def _cooler(m):
    r0 = lambda i: .40-.0060*(i-4)**2
    for i in range(9 if not spare() else 8):                   # wavy fins on a core
        r, v = r0(i), .27+i*(.115 if not spare() else .131)
        rows = [[(q*(1+.035*math.cos(8*t)*(q > .2))*math.cos(t), q*(1+.035*math.cos(8*t)*(q > .2))*math.sin(t), v+o) for t in np.linspace(0, 2*math.pi, 64 if mesh.ROUND > .8 else 40 if spare() else 48, endpoint=False)]
                for q, o in ((.12, -.010), (r-.012, -.008), (r, -.004), (r, .004), (r-.012, .008), (.12, .010))]
        m.join(loft(rows, "copperskin", (0, 0, v)))
    m.join(P.cyl(.13, 1.12, IVORY, 24).at(z=.12))
    for v, k in ((.14, 1), (1.27, -1)):                        # headers top and bottom
        m.join(lathe([(.12, -.05), (.30, -.045), (.34, -.02), (.34, .02), (.30, .045), (.12, .05)], "bone", 32).at(z=v))
    for a in range(6):
        t = math.radians(60*a+30)
        m.join(limb([(.255*math.cos(t), .255*math.sin(t), v) for v in (.14, 1.27)], .021, STEEL)).join(lathe([(.034, .0), (.030, .02), (.021, .03)], IVORY, 14).at(.255*math.cos(t), .255*math.sin(t), .185))
    m.join(lathe([(.12, 1.31), (.14, 1.33), (.11, 1.375), (0, 1.39)], IVORY, 24))
    m.join(vein([(.08, .06, 1.35), (.12, .14, 1.47), (.12, .30, 1.47), (.12, .43, 1.30), (.12, .445, .70), (.12, .40, .08)], .034, IVORY, cuff="bone"))
    m.join(vein([(-.12, .30, .14), (-.12, .42, .17), (-.12, .45, .34), (-.12, .45, .70), (-.12, .43, 1.0), (-.12, .31, 1.24)], .026, COPPER))
    m.join(valve(.075, AMBER, .06), chain(T(.12, .46, .95), frame((0, 0, 0), (.9, .3, 0)))).join(pebble(.09, .09, .11, IVORY, 2.4, n=18).at(.12, .448, .95))


def _shield(m):
    c = .80
    for s in (-1, 1):                                          # fork up from the base to the outer ring's pins
        m.join(limb([(s*.18, 0, .06), (s*.36, 0, .20), (s*.53, 0, .48), (s*.545, 0, c)], [.075, .055, .042, .050], "bone"))
        m.join(P.rod((s*.42, 0, c), (s*.60, 0, c), .024, STEEL, 16)).join(lathe([(.05, 0), (.046, .02), (0, .028)], IVORY, 18).turned("y", 90*s).at(s*.585, 0, c))
        m.join(vein([(s*.14, .10, .10), (s*.34, .09, .24), (s*.50, .065, .50), (s*.545, .045, c-.04)], .011, HOSE))
    m.join(lathe([(.30, .08), (.26, .11), (.12, .16), (.09, .22), (.05, .235), (0, .237)], "bone", 28))
    A = chain(T(0, 0, c), rot("x", 90))
    B, C = chain(T(0, 0, c), rot("z", 62), rot("x", 90)), chain(T(0, 0, c), rot("x", 28), rot("z", 62), rot("y", 90), rot("x", 90))
    for M, r, mat in ((A, .45, "bone"), (B, .355, "copperskin"), (C, .265, "bone")):
        rows = [[((r+.030*math.cos(q))*math.cos(t), (r+.030*math.cos(q))*math.sin(t), .044*math.sin(q)) for q in np.linspace(0, 2*math.pi, 14, endpoint=False)] for t in np.linspace(0, 2*math.pi, 31 if spare() else 45)]
        g = Mesh()
        g.v, N = [q for r_ in rows[:-1] for q in r_], len(rows)-1
        g.f = [((j*14+i, (j+1) % N*14+i, (j+1) % N*14+(i+1) % 14, j*14+(i+1) % 14), IVORY if mat == "bone" else COPPER, True, None) for j in range(N) for i in range(14)]
        g = held(g) if spare() else g
        m.join(g.moved(M))
        if mat == "bone" and r > .4:
            for a in range(0 if spare() else 12):
                m.join(P.cyl(.012, .012, COPPER, 12).at(r*math.cos(.262+a*.5236), r*math.sin(.262+a*.5236), .040), M)
    for s in (-1, 1):                                          # pins: ring to ring, about crossed axes
        m.join(P.rod((0, 0, c+s*.33), (0, 0, c+s*.44), .018, STEEL, 14))
        v = np.array([math.cos(math.radians(62)), math.sin(math.radians(62)), 0])*s
        m.join(P.rod(np.array([0, 0, c])+v*.24, np.array([0, 0, c])+v*.345, .016, STEEL, 14)).join(P.rod(np.array([0, 0, c])+v*.12, np.array([0, 0, c])+v*.25, .013, STEEL, 14))
    m.join(pebble(.33, .33, .33, TEAL, 2, n=32, rows=15).at(z=c)).join(torus(.167, .010, COPPER, 28).at(z=c)).join(torus(.150, .007, "lightcool", 24).at(z=c+.075)).join(torus(.150, .007, "lightcool", 24).at(z=c-.075))


def _drive(m):
    c = .74
    pr = [tuple(q[1:]) for q in curve([(0, a, b) for a, b in ((.05, -.60), (.13, -.565), (.21, -.44), (.265, -.25), (.285, 0), (.265, .25), (.21, .44), (.13, .565), (.05, .60))])[0]]
    M = chain(T(0, 0, c), rot("y", 90))
    at = lambda v: float(np.interp(v, [b for _, b in pr], [a for a, _ in pr]))
    m.join(lathe(pr, "grown", 32), M)
    for s in (-1, 1):
        m.join(lathe([(.06, .56), (.085, .575), (.085, .615), (.05, .635), (0, .64)], IVORY, 24).moved(rot("x", 0 if s > 0 else 180)), M)
        m.join(limb([(s*.36, 0, .07), (s*.35, 0, .28), (s*.34, 0, c-at(.34)+.03)], [.13, .075, .11], "bone"))                                  # saddles
        m.join(torus(at(.345)+.014, .026, IVORY, 32), chain(M, T(0, 0, s*.345)))
    for v in (-.215, -.07, .075, .22):
        r = at(v)+.028
        m.join(coil(r, .095, 5), chain(M, T(0, 0, v)))
        for s in (-1, 1):
            m.join(lathe([(at(v)-.01, -.009), (r+.030, -.007), (r+.034, 0), (r+.030, .007), (at(v)-.01, .009)], IVORY, 32), chain(M, T(0, 0, v+s*.057)))
        m.join(vein([(v, .10, c+.42), (v, .05, c+.40), (v, .0, c+r-.01)], .012, HOSE, (1, 1)))                                                                # lead to the bus bar
    m.join(limb([(-.36, .10, c+.42), (.36, .10, c+.42)], .026, IVORY)).join(vein([(.34, .10, c+.42), (.45, .18, c+.38), (.48, .32, c+.05), (.44, .34, .40), (.36, .30, .08)], .020, COPPER))
    m.join(vein([(-.34, .10, c+.42), (-.45, .18, c+.38), (-.48, .32, c+.05), (-.44, .34, .40), (-.36, .30, .08)], .020, COPPER))
    for s in (-1, 1):
        m.join(limb([(s*.30, .10, c+.42), (s*.335, .06, c+.33), (s*.345, .02, c+at(.345)+.01)], [.016, .016, .022], IVORY))


def _air(m):
    pts = [(.24*math.cos(math.radians(a)), .21*math.sin(math.radians(a)), h) for a, h in ((90, 1.32), (212, 1.14), (328, 1.14))]
    glaze = pal("#7F938C", .35)
    for a, b, h in pts:
        body = [(.15, .10), (.185, .13), (.195, .20), (.195, h-.20), (.185, h-.12), (.145, h-.05), (.10, h-.02)]
        m.join(lathe([tuple(q[1:]) for q in curve([(0, *q) for q in body])[0]], glaze, 28).at(a, b))
        m.join(lathe([(.11, h-.035), (.125, h-.02), (.12, h+.01), (.07, h+.03), (.05, h+.035), (0, h+.036)], IVORY, 24).at(a, b))
        for v in (.26, h-.30):
            m.join(lathe([(.193, -.022), (.205, -.018), (.205, .018), (.193, .022)], "bone", 28).at(a, b, v))
        for v in np.arange(.36, h-.38, .11 if spare() else .055):                                       # scrubber ribs
            m.join(lathe([(.193, -.012), (.200, 0), (.193, .012)], glaze, 28).at(a, b, v))
    (ax, ay, ah), (bx, by, bh), (cx, cy, ch) = pts
    m.join(vein([(bx, by, bh+.03), (bx, by, bh+.13), (bx+.06, by+.10, bh+.20), (ax-.05, ay-.05, ah+.10), (ax-.03, ay, ah+.03)], .024, COPPER))
    m.join(vein([(cx, cy, ch+.03), (cx, cy, ch+.13), (cx-.06, cy+.10, ch+.20), (ax+.05, ay-.05, ah+.10), (ax+.03, ay, ah+.03)], .024, COPPER))
    horn = [(0, 0, .0), (0, .03, .16), (0, -.02, .30), (0, -.15, .36)]
    m.join(limb([(ax, ay+b, ah+.02+c) for _, b, c in horn], [.045, .040, .050, .078], IVORY))                                                         # outlet with slats
    m.join(vent(.15, .13), chain(T(ax, ay-.222, ah+.382), FRONT))
    m.join(limb([(bx, by-.05, .17), (0, by-.13, .15), (cx, cy-.05, .17)], .028, IVORY)).join(valve(.055, AMBER, .06), chain(T(0, by-.15, .16), FRONT))


def _scanner(m):
    M = chain(T(0, .02, .98), rot("x", 58))
    dish = [(0, 0), (.14, .012), (.28, .055), (.40, .13), (.47, .205), (.482, .22), (.478, .232), (.465, .230)]
    inner = lathe([(0, .018), (.14, .030), (.28, .073), (.39, .142), (.465, .230)], "copperskin", 36).flipped()
    m.join(lathe(dish, "bone", 36), M).join(held(inner) if spare() else inner, M)
    for r in (.16, .30):
        m.join(torus(r, .004, IVORY, 28), chain(M, T(0, 0, .036 if r < .2 else .086)))
    for a in range(3):                                         # feed on three struts
        t = math.radians(120*a+30)
        m.join(limb([(.36*math.cos(t), .36*math.sin(t), .118), (.18*math.cos(t), .18*math.sin(t), .30), (.03*math.cos(t), .03*math.sin(t), .41)], .010, IVORY), M)
    m.join(lathe([(.022, .33), (.05, .37), (.055, .42), (.04, .455), (0, .465)], INK, 20), M).join(lathe([(.02, .33), (0, .325)], "lightamber", 16).flipped(), M)
    m.join(lathe([(.16, -.10), (.17, -.07), (.15, .01), (.08, .035)], "bone", 28), M).join(lathe([(0, -.115), (.13, -.112), (.16, -.10)], "bone", 28), M)
    m.join(limb([(0, .10, .07), (0, .16, .35), (0, .17, .62), (0, .10, .88)], [.17, .085, .075, .105], "bone"))
    m.join(lathe([(.098, .60), (.108, .605), (.108, .645), (.098, .65)], INK, 24).at(0, .168))
    m.join(P.rod((-.216, .07, .90), (.216, .07, .90), .035, STEEL, 18))
    for s in (-1, 1):
        m.join(lathe([(.075, 0), (.072, .03), (.05, .045), (0, .048)], IVORY, 20).turned("y", 90*s).at(s*.17, .07, .90))
        m.join(vein([(s*.09, .13, .96), (s*.20, .26, .85), (s*.17, .30, .45), (s*.14, .26, .09)], .013, HOSE))
    m.join(pebble(.26, .20, .34, IVORY, 3.2, 3, n=28).at(.28, .16, .27)).join(led("lightgreen", .008), chain(T(.24, .058, .34), FRONT)).join(led("lightamber", .008), chain(T(.28, .058, .34), FRONT))
    m.join(vein([(.28, .20, .42), (.22, .26, .55), (.10, .20, .60)], .012, COPPER))


def _tanks(m):
    for v in (-.235, .235):
        body = [(.05, .11), (.13, .125), (.195, .19), (.21, .28), (.21, 1.06), (.195, 1.15), (.13, 1.225), (.05, 1.245)]
        m.join(lathe([tuple(q[1:]) for q in curve([(0, *q) for q in body])[0]], PEARL, 32).at(v))
        for z in (.34, .98):                                   # straps back to the frame
            m.join(lathe([(.209, -.026), (.218, -.022), (.218, .022), (.209, .026)], "bone", 32).at(v, 0, z)).join(limb([(v, .20, z), (v*.6, .33, z)], .020, IVORY))
        m.join(held(lathe([(.207, -.036), (.219, -.030), (.219, .030), (.207, .036)], AMBER, 32)).at(v, 0, .82))
        m.join(lathe([(.07, 1.22), (.075, 1.24), (.06, 1.27), (.035, 1.285), (.035, 1.35), (0, 1.352)], IVORY, 24).at(v)).join(valve(.055, COPPER, .05), T(v, 0, 1.345))
        m.join(lathe([(.16, .09), (.215, .105), (.225, .16), (.205, .20)], "bone", 28).at(v))
        g = lambda a, b, o, v=v: (v+(.21+o)*math.sin(a/.21), -(.21+o)*math.cos(a/.21), b)
        m.join(patch(g, .045, .40, INK, .02, .010, .004, u=0, v=.57)).join(limb([g(0, .40, .010), g(0, .57, .010), g(0, .66, .010)], .007, "lightcool"))      # level strip
    for s in (-1, 1):
        m.join(limb([(s*.141, .33, .09), (s*.141, .335, .65), (s*.141, .33, 1.05)], .028, IVORY))
    m.join(vein([(-.20, 0, 1.31), (-.10, -.03, 1.315), (0, -.04, 1.32), (.10, -.03, 1.315), (.20, 0, 1.31)], .018, COPPER)).join(pebble(.09, .08, .08, IVORY, 2.4, n=18).at(0, -.04, 1.32))
    m.join(vein([(0, -.01, 1.32), (0, .16, 1.33), (0, .36, 1.16), (0, .39, .60), (0, .34, .08)], .022, COPPER)).join(gauge(.040, .72), chain(T(0, -.072, 1.32), FRONT))


def _engines(m):
    """Fuel pump: a coiled shell round the pump, its motor on top and the feeds."""
    m.join(lathe([(.36, .09), (.35, .13), (.24, .19), (.20, .26)], "bone", 28)).join(lathe([(.20, .24), (.235, .28), (.245, .40), (.235, .52), (.20, .56)], "darkmetal", 32))
    pts, rad = [], []
    for t in np.linspace(0, 1, 26):                            # the shell grows as it turns, then runs out to the front
        a = math.radians(-100-335*t)
        rad.append(.045+.075*t)
        pts.append(((.215+rad[-1]*.75)*math.cos(a), (.215+rad[-1]*.75)*math.sin(a), .40))
    tang = np.subtract(pts[-1], pts[-2])
    tang = tang/np.linalg.norm(tang)
    end = np.array(pts[-1])
    pts += [tuple(end+tang*.14+[0, 0, .03]), tuple(end+tang*.20+[0, 0, .14]), tuple(end+tang*.20+[0, 0, .30])]
    rad += [.115, .105, .10]
    m.join(limb(pts, rad, "bone", 16)).join(lathe([(.10, -.02), (.135, -.012), (.135, .025), (.11, .04), (.07, .042)], IVORY, 24).at(*pts[-1])).join(lathe([(.115, .03), (.10, .10), (.055, .16), (.045, .20)], COPPER, 24).at(*pts[-1]))
    e = np.array(pts[-1])+[0, 0, .18]
    m.join(vein([tuple(e), tuple(e+[-.02, .03, .20]), (e[0]*.55, .28, 1.28), (0, .34, 1.10), (-.05, .37, .60), (-.05, .33, .08)], .044, COPPER, (0, 1)))
    m.join(lathe([(.20, .54), (.215, .56), (.215, .60), (.165, .63), (.165, .66)], IVORY, 32)).join(lathe([(.16, .64), (.185, .66), (.19, .70), (.19, 1.00), (.18, 1.04), (.13, 1.08), (.06, 1.10), (0, 1.102)], "grown", 32))
    for a in range(16):                                        # cooling fins on the motor
        t = math.radians(22.5*a)
        m.join(limb([(.192*math.cos(t), .192*math.sin(t), v) for v in (.70, .85, 1.0)], [.006, .009, .006], INK, ends=not spare(), bend=0))
    for a in range(10):
        t = math.radians(36*a)
        m.join(P.cyl(.012, .012, STEEL, 6).at(.194*math.cos(t), .194*math.sin(t), .598))
    m.join(lathe([(.05, 1.09), (.055, 1.11), (.04, 1.14), (0, 1.145)], AMBER, 20)).join(vein([(.10, .13, 1.05), (.22, .20, 1.02), (.27, .24, .60), (.24, .28, .09)], .014, HOSE))


MACHINES = dict(reactor=_reactor, cooler=_cooler, shield=_shield, drive=_drive, air=_air, scanner=_scanner, tanks=_tanks, engines=_engines)
HIGH = dict(reactor=.36, cooler=.30, shield=.30, drive=.34, air=.34, scanner=.40, tanks=.34, engines=.34)


def organ(ship, kind, x, y, z, k=1.0, turn=0, faces=None, name=None, roots=True):
    """One of the eight ship parts on its sledge: it pulls out along two rails by the handle in front. Its status panel stands at the
    front corner, and thick roots carry its pipes into the wall behind. Also adds its switch point."""
    f = faces or (0, -1, 0)
    turn = math.degrees(math.atan2(f[0], -f[1]))
    m = plate(1.06, .92, .085, "bone", 3.4, .035, .02).at(0, .0, .02)
    MACHINES[kind](m)
    for s in (-1, 1):
        m.join(P.box(.05, 1.02, .022, "darkmetal", .006, (s*.30, 0, .011)))
        if spare():
            continue
        m.join(lathe([(.032, 0), (.028, .012), (.014, .018), (0, .018)], STEEL, 18).at(s*.42, -.30, .104))                                      # latches
        m.join(limb([(s*.42, -.30, .116), (s*.42, -.37, .125)], [.007, .009], AMBER))
    m.join(grip(.34, IVORY, .014, .05), chain(T(0, -.452, .065), FRONT))
    p = chain(T(-.43, -.38, .09), rot("z", -12))                                                                                    # status panel on its stalk
    h = HIGH[kind]
    m.join(limb([(0, .02, 0), (0, .035, h*.5), (0, .01, h+.035)], [.032, .018, .022], IVORY), p)
    q = chain(p, T(0, -.012, h+.06), frame((0, 0, 0), (0, -.80, .60)))
    m.join(pebble(.20, .16, .07, IVORY, 2.8, 2.6, n=26, rows=9), q).join(gauge(.036, .3+.1*len(kind) % .7), chain(q, T(-.042, .012, .034)))
    for j, c in enumerate(("lightgreen", "lightgreen", "lightamber")):
        m.join(led(c, .006), chain(q, T(.026+.020*j, .034, .033)))
    m.join(stud(.012, AMBER), chain(q, T(.036, -.010, .032))).join(stud(.009, PEARL), chain(q, T(.068, -.012, .031))).join(limb([(-.05, -.045, .031), (.05, -.045, .031)], .004, "lightcool"), q)
    M = chain(T(x, y, z), rot("z", turn), np.diag([k, k, k, 1.0]))
    ship.inside.join(m.moved(M))
    if roots:
        b = np.array([-f[0], -f[1], 0.0])
        a = np.cross((0, 0, 1), b)
        for s, r in ((-.26, .055), (.02, .040), (.24, .048)):
            o = np.array([x, y, z])+a*s*k+b*.38*k
            far = reach(ship, o+[0, 0, .12], b)
            if .08 < far < 2.9:                                # along the floor and into the foot of the wall
                w = o+b*far+a*s*.4
                ship.inside.join(limb([o+[0, 0, .07*k], o+b*min(.16, far*.5)+[0, 0, .05], (o+w)/2+[0, 0, .05], w-b*min(.12, far*.3)+[0, 0, .06], w+b*.14+[0, 0, .085]], [r*.9, r, r*.85, r*1.05, r*1.35], "bone" if s else COPPER))
    ship.solid((x, y, z+.7*k), (.85*k, .8*k, 1.4*k), kind="furniture")
    ship.term(name or "term_"+kind, (x+f[0]*.45*k, y+f[1]*.45*k, z+1.0), kind, f, 1.4)


# ---------------------------------------------------------------- dressing for bare walls
def dress(ship, name, high=.80, hatches=True, sides=(1, -1), every=1.0):
    """Pipes with their saddles along both walls of a room, hatches and air outlets in the bays between the ribs."""
    if not fine():
        return
    R = ship.caves[name]
    cv, o, z0, s0, s1 = R["cave"], ship.caves_o, R["z0"], R["s0"]+.07, R["s1"]-.07
    holes = [h for h in R["holes"]]
    ins = ship.inside
    for side in sides:
        port = side < 0
        zq = lambda s, z: cv.q_at(s, z, port)
        for k, (z, r, mat) in enumerate(((z0+cv.h*high, .024, COPPER), (z0+cv.h*(high+.035)+.03, .016, IVORY))):
            runs, run = [], []
            for s in np.arange(s0, s1+.001, (s1-s0)/max(4, round((s1-s0)/(1.0 if spare() else .35)))):
                q = zq(s, z)
                if any(h[0]-.12 < s < h[1]+.12 and h[2]-.01 < q < h[3]+.01 for h in holes):
                    runs, run = runs+[run], []
                else:
                    run.append((s, q))
            for run in runs+[run]:
                if len(run) < 3:
                    continue
                p = [cv.point(s, q, -.05) for s, q in run]
                a, b = cv.point(*run[0], .03), cv.point(*run[-1], .03)
                ins.join(vein(([a] if run[0][0] > s0+.01 else [])+p+([b] if run[-1][0] < s1-.01 else []), r, mat, (1, 1)))
                if k == 0:
                    for s, q in run[2:-1:3 if not spare() else 4]:
                        c, w = np.array(cv.point(s, q, -.05)), np.array(cv.point(s, q, .03))
                        u = np.array(cv.point(s+.05, q, -.05))-c
                        ins.join(limb([w, c], [.030, .026], IVORY, ends=False)).join(lathe([(r*1.02, -.03), (r*1.45, -.02), (r*1.45, .02), (r*1.02, .03)], IVORY, 12), frame(c, u))
    if not hatches:
        return
    n = max(1, round((s1-s0)/R["ribs"])) if R["ribs"] else max(1, round((s1-s0)/1.8))
    for side in sides:
        port = side < 0
        for k in range(n+1):                                   # bays lie between ribs
            a, b = R["s0"]+(R["s1"]-R["s0"])*(k-.5)/n, R["s0"]+(R["s1"]-R["s0"])*(k+.5)/n
            a, b = max(a+.30, s0+.05), min(b-.12, s1-.05)
            if b-a < .55:
                continue
            s, z = (a+b)/2, z0+min(1.0, cv.h*.42)
            q = cv.q_at(s, z, port)
            w, h = min(.62, b-a-.12), .52
            per = cv.perimeter(s)
            if any(x[0] < s+w/2+.12 and x[1] > s-w/2-.12 and x[2] < q+.45/per and x[3] > q-.45/per for x in holes):
                continue
            surf = lambda u, v, out, s=s, q=q, per=per, d=-1 if port else 1: cv.point(s+u, q+d*v/per, -out)
            at = lambda u, v, surf=surf: frame(surf(u, v, .012), np.subtract(surf(u, v, .10), surf(u, v, 0)))
            if (k+(side > 0)) % 2:
                ins.join(patch(surf, w, h, "grown", .12, .012, .006))
                for u in (-1, 1):
                    ins.join(lathe([(.020, -.014), (.018, .005), (.011, .007), (0, .004)], IVORY, 16), at(u*(w/2-.05), h/2-.07)).join(lathe([(.020, -.014), (.018, .005), (.011, .007), (0, .004)], IVORY, 16), at(u*(w/2-.05), -h/2+.07))
                ins.join(pull(.12, IVORY, .008), at(0, -h*.18)).join(led("lightgreen", .006), at(0, h*.28))
            else:
                ins.join(drape(vent(min(.40, w), .17), surf, .12)).join(drape(grip(.26).at(z=-.018), surf, -.18))
