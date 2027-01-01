"""Calloway & Finch furniture, made by hand: turned legs, fluted leather, piped cushions, moulded doors.
Everything faces +Y and stands on z = 0. Small ships call set_soft(2), plain decks set_soft(1), and the Nocturne with its hundreds of seats set_soft(0)."""
import math
import numpy as np
from shipkit import Mesh, T, chain, detail, fine, fittings as F, parts, prims as P, rot
from shipkit.mats import BLACK, DARK, STEEL, pal
from shipkit.print import size as sheet_size, spine

IVORY_C, COPPER_C, BRASS_C, GOLD_C, BELLY_C = "#EFE3CD", "#A25A2C", "#B08A4A", "#B98D45", "#4A3B32"
IVORY, COPPER, BRASS = pal(IVORY_C, .28), pal(COPPER_C, .35, .7), pal("#C39A55", .22, .95)
CREAM, GREEN, SHADE = pal("#E6DAC2", .8), pal("#3F5A4C", .9), pal("#FFF1D6", .7)
CHINA, MARBLE, BOTTLE, LEAF = pal("#F4F0E6", .2), pal("#D8D0C2", .18), pal("#2C3B2A", .1), pal("#3E5B36", .7)
LINEN, VELVET, CORD, SOIL = pal("#EEE7D8", .9), pal("#4A6153", .95), pal("#4E2817", .6), pal("#2E2219", .95)
HOSE, CORK, MIRROR = pal("#1B1917", .7), pal("#B08A5E", .9), pal("#C8D0D2", .04, 1)
LEATHER, WEB = "leather", pal("#2F4A44", .8)
SOFT = 2


def set_soft(k):
    global SOFT
    SOFT = k


def rich():
    return fine() and SOFT > 1


def lean():
    return SOFT < 1


# ---------------------------------------------------------------- shapes
def box(sx, sy, sz, mat, bevel=0.0, at=(0, 0, 0)):
    """The kit's box, but the Nocturne's laths and small fittings do without their bevels."""
    return P.box(sx, sy, sz, mat, bevel if SOFT > 1 or sorted((sx, sy, sz))[0 if lean() else 1] > (.25 if lean() else .3) else 0, at)


def sides(n, r):
    """How many sides a round thing gets: as asked on the small ships, on the Nocturne no more than its size needs."""
    if SOFT > 1:
        return n
    q = math.sqrt(r)
    return min(n, round(max(5, 22*q, (r >= .035)*(8+14*q)) if lean() else max(5, 32*q, (r >= .035)*(10+18*q))))


def lathe(profile, mat, n=24, cap0=False, cap1=False, **kw):
    """The kit's lathe. On the Nocturne it also leaves out rings that nobody could tell from a straight line."""
    if SOFT < 2:
        pr, c = [tuple(p) for p in profile], list(mat) if isinstance(mat, list) else [mat]*(len(profile)-1)
        i = 1
        while i < len(pr)-1:
            a, b, q = np.array(pr[i-1]), np.array(pr[i+1]), np.array(pr[i])
            l = np.linalg.norm(b-a)
            far = abs((b-a)[0]*(q-a)[1]-(b-a)[1]*(q-a)[0])/l if l > 1e-9 else 1
            if c[i-1] == c[i] and far < (min(.009, .07*max(r for r, _ in profile)) if lean() else .0055) and len(pr) > 3:
                pr.pop(i)
                c.pop(i)
            else:
                i += 1
        if fine():
            return spin(pr, c, sides(n, max(r for r, _ in pr)), cap0, cap1)
        profile, mat = pr, c
    return P.lathe(profile, mat, n, cap0, cap1, **kw)


def spin(pr, mats, n, cap0=False, cap1=False):
    """Plain surface of revolution with exactly n sides."""
    m = Mesh()
    ring = lambda r, z: [(r*math.cos(2*math.pi*k/n), r*math.sin(2*math.pi*k/n), z) for k in range(n)] if r > 1e-6 else [(0.0, 0.0, z)]
    rows, base = [ring(*p) for p in pr], [0]
    for r in rows:
        m.v += r
        base.append(len(m.v))
    for i, c in enumerate(mats):
        a, b, na, nb = base[i], base[i+1], len(rows[i]), len(rows[i+1])
        for k in range(n):
            j = (k+1) % n
            q = [a+k, a+j, b+j, b+k] if na > 1 and nb > 1 else [a, b+j, b+k] if nb > 1 else [a+k, a+j, b] if na > 1 else None
            if q:
                m.f.append((tuple(q), c, True, None))
    if cap0 and len(rows[0]) > 1:
        m.f.append((tuple(range(n))[::-1], mats[0], False, None))
    if cap1 and len(rows[-1]) > 1:
        m.f.append((tuple(range(base[-2], base[-1])), mats[-1], False, None))
    return m


def cyl(r, h, mat, n=16, r2=None, bevel=0.0):
    return P.cyl(r, h, mat, n, r2, bevel) if SOFT > 1 else lathe([(r, 0), (r if r2 is None else r2, h)], mat, n, True, True)


def rod(a, b, r, mat, n=8):
    return cyl(r, float(np.linalg.norm(np.subtract(b, a))), mat, n).moved(P.between(a, b))


def tube(points, r, mat, n=8, corner=0.0):
    if SOFT < 2 and corner <= .03 and r < .012:
        corner = 0
    if SOFT < 2 and corner and len(points) > 2:                     # corners cut once, not rounded
        p = [np.asarray(q, float) for q in points]
        out = [p[0]]
        for u, v, w in zip(p, p[1:], p[2:]):
            a, b = u-v, w-v
            c = min(corner*.7, np.linalg.norm(a)*.45, np.linalg.norm(b)*.45)
            out += [v+a/np.linalg.norm(a)*c, v+b/np.linalg.norm(b)*c]
        points, corner = out+[p[-1]], 0
    return P.tube(points, r, mat, sides(n, r), corner)


def foot(r, mat=BRASS):
    """Round foot plate on z = 0 for a bar of radius r."""
    return F.flange(r, mat) if SOFT > 1 else lathe([(r*2.1, 0), (r*2.1, .004), (r*1.0, .010)], mat, 10)


def offset(o, d):
    """Move a counter-clockwise outline inwards by d."""
    p = np.asarray(o, float)
    a, b = p-np.roll(p, 1, 0), np.roll(p, -1, 0)-p
    a, b = (q/np.maximum(1e-9, np.linalg.norm(q, axis=1))[:, None] for q in (a, b))
    n = np.stack([-(a+b)[:, 1], (a+b)[:, 0]], 1)
    n /= np.maximum(.2, (n*np.stack([-a[:, 1], a[:, 0]], 1)).sum(1))[:, None]
    return p+n*d


def loft(rings, mat, smooth=True, bottom=False, top=True):
    """Skin through rings of points that run counter-clockwise, lowest first. mat: one, or one per gap."""
    n = len(rings[0])
    m = Mesh()
    m.v = [tuple(map(float, p)) for r in rings for p in r]
    for i in range(len(rings)-1):
        c = mat[i] if isinstance(mat, list) else mat
        m.f += [((i*n+k, i*n+(k+1) % n, (i+1)*n+(k+1) % n, (i+1)*n+k), c, smooth, None) for k in range(n)]
    first, last = (mat[0], mat[-1]) if isinstance(mat, list) else (mat, mat)
    if bottom:
        m.f.append((tuple(range(n))[::-1], first, False, None))
    if top:
        m.f.append((tuple(range((len(rings)-1)*n, len(rings)*n)), last, smooth, None))
    return m


def cloth(v, f, mat, smooth=True, gap=.0015):
    """Thin sheet seen from both sides: its back is a second sheet a hair behind the first."""
    v = np.asarray(v, float)
    n = np.zeros_like(v)
    for q in f:
        n[list(q)] += np.cross(v[q[1]]-v[q[0]], v[q[2]]-v[q[0]])
    n /= np.maximum(1e-12, np.linalg.norm(n, axis=1))[:, None]
    return Mesh().add(v, f, mat, smooth=smooth).add(v-n*gap, [q[::-1] for q in f], mat, smooth=smooth)


def plump(outline, z0, z1, mat, r=.04, crown=.012, under=False, k=None):
    """Cushion of any convex outline: round upper edge, swollen top. under: rounds the lower edge as well."""
    o = np.asarray(outline, float)
    r = min(r, (z1-z0)*(.49 if under else .95))
    k = k or (4 if rich() else 2)
    at = lambda d, z: [(x, y, z) for x, y in offset(o, d)]
    arc = np.radians(np.linspace(0, 90, k+1))
    low = [at(r*(1-math.sin(t)), z0+r*(1-math.cos(t))) for t in arc] if under else [at(0, z0)]
    high = [at(r*(1-math.cos(t)), z1-r*(1-math.sin(t))) for t in arc]
    top, c = np.asarray(high[-1]), o.mean(0)
    for s in ((.72, .36) if k > 3 and crown else (.55,) if crown and SOFT > 1 else ()):
        high.append([(c[0]+(x-c[0])*s, c[1]+(y-c[1])*s, z1+crown*(1-s*s)) for x, y, _ in top])
    return loft(low+high, mat, True, True)


def soft(sx, sy, sz, mat, at=(0, 0, 0), r=None, crown=.01, corner=None, piped=None, k=None):
    """Cushion centred on `at`. piped: a cord sewn round its upper edge."""
    r = r or min(sx, sy, sz)*.36
    k = k or (4 if rich() and max(sx, sy) > .55 else 3 if rich() else 2 if max(sx, sy) > .30 else 1)
    o = P.rounded(sx, sy, min(corner or r*1.2, sx*.45, sy*.45), k)
    m = plump(o, -sz/2, sz/2, mat, r, crown, True, k if rich() else min(k, 2))
    if piped and rich():
        q = [(x, y, sz/2-r*.30) for x, y in offset(o, r*.02)]
        m.join(tube(q+[q[0]], .005, piped, 5))
    return m.at(*at)


def sweep(pts, nrm, prof, mats, puff=0.0):
    """Drag a profile along a path on the floor. prof(i) gives (outwards, up) points, up the outer side and down the inner.
    Travel goes clockwise seen from above when nrm points outwards. puff: how far the ends swell."""
    ring = lambda p, n, q: [(p[0]+n[0]*d, p[1]+n[1]*d, z) for d, z in q]
    secs = [ring(p, n, prof(i)) for i, (p, n) in enumerate(zip(pts, nrm))]
    n = len(secs[0])
    if puff:
        for end, i in ((0, 0), (-1, -1)):
            s = np.asarray(secs[end])
            c = s.mean(0)
            nx, ny = nrm[i]
            way = np.array((ny, -nx, 0))*(-1 if end == 0 else 1)
            for a, b in ((.7, .90), (1.0, .66))[1 if lean() else 0:]:
                extra = [tuple(q) for q in c+(s-c)*b+way*puff*a]
                secs.insert(0, extra) if end == 0 else secs.append(extra)
    m = Mesh()
    m.v = [tuple(map(float, p)) for s in secs for p in s]
    for i in range(len(secs)-1):
        for k in range(n):
            j = (k+1) % n
            m.f.append(((i*n+k, i*n+j, (i+1)*n+j, (i+1)*n+k), mats[k] if isinstance(mats, list) else mats, True, None))
    c = mats[len(mats)//2] if isinstance(mats, list) else mats
    m.f.append((tuple(range(n))[::-1], c, True, None))
    m.f.append((tuple(range((len(secs)-1)*n, len(secs)*n)), c, True, None))
    return m


def turned(h, r, mat="walnut", tip=BRASS, n=9):
    """Turned leg from the floor to z = h, thickest at the shoulder, with a brass toe."""
    if lean() and mat == "walnut":
        mat = pal("#5B3322", .4)                                        # too slim to show its grain
    if not rich():
        return P.lathe([(r*.42, 0), (r*.5, h*.16), (r, h*.9)], [tip, mat], 6) if not lean() else spin([(r*.45, 0), (r*.5, h*.18), (r, h)], [tip, mat], 5, False, True)
    p = [(r*.36, 0), (r*.46, .006), (r*.50, h*.17), (r*.56, h*.18), (r*.60, h*.45), (r*.92, h*.70), (r*1.02, h*.76), (r*.80, h*.82), (r*.62, h*.84), (r*1.05, h*.88), (r*1.05, h*.92), (r*.75, h*.94), (r*.9, h)]
    return lathe(p, [tip]*3+[mat]*9, n)


def raised(w, h, mat, frame=None, deep=.012):
    """Moulded panel on z = 0, facing +Z: a frame, a groove and a raised field."""
    q = lambda a, b, z: [(x, y, z) for x, y in ((a/2, b/2), (-a/2, b/2), (-a/2, -b/2), (a/2, -b/2))]
    e = min(.035, w*.16, h*.16)
    rings = [q(w, h, 0), q(w-.004, h-.004, deep), q(w-2*e, h-2*e, deep), q(w-2*e-.014, h-2*e-.014, deep*.45), q(w-2*e-.05*min(1, w*3), h-2*e-.05*min(1, h*3), deep*.9)]
    if fine() and lean():
        return loft([rings[0], rings[2], q(w-2*e-.02, h-2*e-.02, deep*.25)], [frame or mat, mat], False)
    if fine() and SOFT < 2:
        return loft([rings[0]]+rings[2:], [frame or mat, mat, mat], False)
    return loft(rings if fine() else rings[:2], [frame or mat, frame or mat, mat, mat][:4 if fine() else 1], False)


FRONT = rot("x", -90)                                                # lays a thing that faces +Z against a front that faces +Y


def on_front(m, x, y, z, turn=0):
    return m.turned("z", turn).moved(FRONT).at(x, y, z)


def knob(r=.013, mat=BRASS):
    return lathe([(r*1.1, 0), (r*.5, .004), (r*.45, .010), (r, .016), (r*.9, .023), (0, .026)] if rich() else [(r*.6, 0), (r, .016), (0, .024)], mat, 12)


def ferrule(r, mat=BRASS):
    """Moulded ring where a pipe goes into something, on z = 0."""
    w = max(.006, r*.8)
    p = [(r+w, 0), (r+w, .010), (r+w*.45, .014), (r+w*.35, .032), (r*.98, .034)]
    return lathe(p if rich() else [p[0], p[1], p[4]], mat, 14 if r > .012 else 8)


def pipe(pts, r, mat=BRASS, corner=.06, ends=(True, True)):
    """Pipe with a bolted ring where each end goes into something."""
    m = tube(pts, r, mat, 10, corner)
    for e, (a, b) in zip(ends, ((pts[0], pts[1]), (pts[-1], pts[-2]))):
        if e and fine():
            m.join(ferrule(r, mat).moved(P.between(a, b)))
    return m


# ---------------------------------------------------------------- seats
def u_path(w, d, r, flutes, arms=2):
    """Round three sides of a seat: front right, along the back, front left. Points, outward normals and how far each is round the back (0 arm, 1 back)."""
    step = 4 if rich() else 2
    flutes = flutes if rich() else max(2, round(flutes*.5))
    x, y = w/2, d/2
    way = [((x, y), (1, 0), 0.0), ((x, -y+r), (1, 0), .0)]
    for t in np.linspace(0, 90, 7 if rich() else 4)[1:]:
        c, s = math.cos(math.radians(t)), math.sin(math.radians(t))
        way.append(((x-r+r*c, -y+r-r*s), (c, -s), t/90))
    for q in np.linspace(x-r, -x+r, flutes*step+1)[1:-1]:
        way.append(((q, -y), (0, -1), 1.0))
    left = [((-p[0], p[1]), (-n[0], n[1]), b) for p, n, b in way[:len(way)-(flutes*step-1)][::-1]]
    way += left
    return [a for a, _, _ in way], [b for _, b, _ in way], [c for *_, c in way], len(way[:len(way)-(flutes*step-1)-len(left)]) , step


def tub(w, d, back=.82, arm=.60, mat=LEATHER, shell="walnut", thick=.13, r=.20, flutes=6, seats=1, z=.20):
    """Club chair or sofa: fluted back and arms in one sweep, a polished shell outside, loose cushions inside."""
    pts, nrm, up, first, step = u_path(w, d, r, flutes)
    flutes = flutes if rich() else max(2, round(flutes*.5))
    n = len(pts)
    top = [arm+(back-arm)*(3*u*u-2*u**3) for u in up]
    k = 5 if rich() else 3
    def prof(i):
        h, t = top[i], thick
        in_flat = first <= i+1 <= n-first
        f = .020*abs(math.sin(math.pi*((i+1-first) % step)/step)) if up[i] == 1.0 and in_flat else .0
        lean = .04*up[i]
        a = np.linspace(0, math.pi, k+1)
        dome = [(-t/2+t/2*math.cos(q)-(f if q > 1.7 else 0), h-t/2+t/2*math.sin(q)) for q in a]
        return [(0, z), (.012, h*.55)]+dome+[(-t-f, h*.62), (-t-f-lean, z+.18), (-t-lean, z)]
    m = sweep(pts, nrm, prof, [shell, shell]+[mat]*(k+4), .012)
    m.join(P.slab(P.rounded(w-.03, d-.02, r*.8, 6 if rich() else 2), z-.055, z+.012, "walnut"))
    iw, idp = w-2*thick-.01, d-thick-.03
    for s in range(seats):
        cw = iw/seats
        x = (s-(seats-1)/2)*cw
        if lean():
            m.join(plump(P.rounded(cw-.006, idp, .06, 1), z+.02, z+.235, mat, .05, .018).at(x, thick/2+.018, 0))
            continue
        m.join(soft(cw-.006, idp, .22, mat, (x, thick/2+.018, z+.125), .05, .018, .06, CORD))
    lx, ly = w/2-.09, d/2-.09
    for a in (-1, 1):
        for b in (-1, 1):
            m.join(turned(z+.016, .026).at(a*lx, b*ly, 0))
    if w > 2.3:
        for b in (-1, 1):
            m.join(turned(z+.016, .026).at(0, b*ly, 0))
    return m


def pillow(s=.38, mat=VELVET, thick=.13):
    """Square scatter cushion lying on z = 0, pinched at the corners and piped."""
    k = 5 if rich() else 3
    g = np.linspace(-1, 1, 2*k-1)
    def at(a, b, side):
        pinch = 1-.10*(1-abs(a)**2)*abs(b)**4-.10*(1-abs(b)**2)*abs(a)**4
        h = max(0, (1-a**4)*(1-b**4))**.5
        return (a*s/2*(1-.07*(1-b*b)*a*a)*pinch/pinch, b*s/2*(1-.07*(1-a*a)*b*b), side*thick/2*h)
    m, n = Mesh(), len(g)
    for side in (1, -1):
        v = [at(a, b, side) for a in g for b in g]
        f = [(i*n+j, (i+1)*n+j, (i+1)*n+j+1, i*n+j+1) for i in range(n-1) for j in range(n-1)]
        m.add(v, f if side > 0 else [q[::-1] for q in f], mat, smooth=True)
    if rich():
        e = [(a, -1) for a in g]+[(1, b) for b in g[1:]]+[(a, 1) for a in g[-2::-1]]+[(-1, b) for b in g[-2::-1]]
        m.join(tube([at(a, b, 1) for a, b in e], .005, BRASS if mat == VELVET else CORD, 5))
    return m.at(0, 0, thick/2)


def armchair(mat=LEATHER):
    return tub(.74, .70, .82, .60, mat)


def sofa(length=1.9, mat=LEATHER):
    n = max(2, round(length/(.95 if lean() else .7)))
    m = tub(length, .78, .82, .62, mat, flutes=max(6, round(length/.115 if rich() else length/.2)), seats=n, thick=.14)
    if rich():
        for s, c in ((1, VELVET), (-1, CREAM)):
            m.join(pillow(.36, c).turned("x", 68).turned("z", s*-14).at(s*(length/2-.36), -.10, .50))
    return m


def ring_sofa(r=1.6, a0=200, a1=340, mat=CREAM):
    """Curved sofa round the origin, its walnut back outside. Angles in degrees from +X."""
    L = math.radians(a1-a0)*r
    nf = max(4, round(L/(.13 if rich() else .36)))
    step = 4 if rich() else 2
    def arc(rad, n, b0=a0, b1=a1):
        t = np.radians(np.linspace(b1, b0, n+1))
        return [(rad*math.cos(q), rad*math.sin(q)) for q in t], [(math.cos(q), math.sin(q)) for q in t]
    k = 5 if rich() else 2
    a = np.linspace(0, math.pi, k+1)
    def back(i):
        f = .018*abs(math.sin(math.pi*(i % step)/step))
        return [(0, .22), (.015, .60)]+[(-.07+.07*math.cos(q)-(f if q > 1.7 else 0), .75+.07*math.sin(q)) for q in a]+[(-.14-f, .55), (-.19-f, .40), (-.19, .22)]
    m = sweep(*arc(r+.17, nf*step), back, ["walnut", "walnut"]+[mat]*(k+4), .015)
    n = max(6, round(L/(.16 if rich() else .30)))
    m.join(sweep(*arc(r, n), lambda i: [(.15, .05), (.15, .24), (-.40, .24), (-.40, .05)], "walnut"))
    m.join(sweep(*arc(r, n), lambda i: [(.155, .235), (.155, .25), (-.41, .25), (-.41, .235)], BRASS))
    m.join(sweep(*arc(r, max(4, n//2), a0+1, a1-1), lambda i: [(.10, 0), (.10, .06), (-.35, .06), (-.35, 0)], DARK))
    seats = max(2, round(L/(1.05 if lean() else .7)))
    for s in range(seats):
        b0, b1 = a0+(a1-a0)*s/seats+.45, a0+(a1-a0)*(s+1)/seats-.45
        q = [(-.03, .25), (-.03, .40), (-.07, .435), (-.20, .447), (-.36, .435), (-.425, .40), (-.44, .34), (-.42, .25)]
        m.join(sweep(*arc(r, max(3, round((b1-b0)/(5 if rich() else 13))), b0, b1), lambda i: q[1:4]+q[5:7] if lean() else q, mat, .02))
    return m


def solid_arc(ship, x, y, z, r, a0, a1, deep=.6, high=.8):
    n = max(2, round((a1-a0)/30))
    for k in range(n):
        a = math.radians(a0+(a1-a0)*(k+.5)/n)
        rr = r-.12
        ship.solid((x+rr*math.cos(a), y+rr*math.sin(a), z+high/2), (deep, rr*math.radians((a1-a0)/n)*1.05, high), rot("z", math.degrees(a)), "furniture")


def chair(mat=LEATHER):
    """Dining chair: sprung seat, turned front legs, raked back with a padded panel."""
    seat = [(.235, .21), (-.235, .21), (-.195, -.20), (.195, -.20)]
    o = []
    for i, c in enumerate(seat):                                     # soften the corners of the tapered seat
        p, q, c = np.array(seat[i-1]), np.array(seat[(i+1) % 4]), np.array(c)
        a, b = c+(p-c)/np.linalg.norm(p-c)*.05, c+(q-c)/np.linalg.norm(q-c)*.05
        o += [tuple((1-t)**2*a+2*t*(1-t)*c+t*t*b) for t in np.linspace(0, 1, 4 if rich() else 2)]
    m = plump(o, .43, .50, mat, .035, .014)
    m.join(P.slab([(x*1.01, y*1.01) for x, y in o], .385, .434, "walnut"))
    for s in (-1, 1):
        m.join(turned(.39, .021).at(s*.19, .165, 0))
        p = [(s*.165, -.20, .0), (s*.165, -.175, .40), (s*.165, -.215, .66), (s*.165, -.27, .90)]
        m.join(tube(p if rich() else [p[0], p[1], p[3]] if not lean() else [(s*.165, -.155, 0), p[3]], .015, "walnut", 8 if rich() else 4))
    back = P.rounded(.37, .36, .07, 4 if rich() else 1)
    b = chain(T(0, -.232, .715), rot("x", 101))
    m.join(plump(back, -.02, .030, mat, .028, .008, k=1 if lean() else None), chain(b, rot("x", 180)))
    m.join(P.slab(P.rounded(.40, .39, .075, 4), -.004, .018, "walnut").moved(b) if rich() else P.slab(P.rounded(.40, .39, .075, 1), -.002, .021, "walnut").moved(b) if lean() else P.sheet(P.rounded(.40, .39, .075, 1), [], .021, "walnut").moved(b))
    return m


def stool(mat=LEATHER, h=.74):
    m = lathe([(.20, 0), (.20, .010), (.17, .022), (.05, .04), (.028, .07), (.024, h-.16), (.05, h-.12), (.13, h-.10), (0, h-.10)], BRASS, 24)
    m.join(tube([(.15*math.cos(t), .15*math.sin(t), .26) for t in np.linspace(0, 2*math.pi, 25 if rich() else 13)], .009, BRASS, 8))
    for a in (0, 120, 240):
        m.join(rod((.02, 0, .26), (.15, 0, .26), .007, BRASS, 6 if not rich() else 8).turned("z", a))
    m.join(lathe([(.12, h-.10), (.185, h-.095), (.195, h-.075), (.185, h-.065), (.15, h-.068)], "walnut", 24))
    o = [(.18*math.cos(t), .18*math.sin(t)) for t in np.linspace(0, 2*math.pi, 24 if rich() else 14, endpoint=False)]
    return m.join(plump(o, h-.07, h, mat, .035, .014))


def seat(mat=LEATHER):
    """Helm seat on a turned brass column: piped cushions and padded arms in a moulded walnut shell, a stitched pocket behind."""
    m = lathe([(.21, 0), (.21, .012), (.19, .022), (.07, .045), (.045, .08), (.038, .20), (.050, .22), (.050, .34), (.13, .37), (.13, .44)], [DARK]+[BRASS]*4+["darkmetal"]*2+[BRASS]*2, 24)
    m.join(plump(P.rounded(.52, .50, .10, 5 if rich() else 3), .385, .43, "walnut", .02, 0, True))
    m.join(soft(.49, .48, .11, mat, (0, .015, .475), .042, .014, .09, CORD, 4))
    b = chain(T(0, -.235, .54), rot("x", 10), T(0, -.088, .385), rot("x", 90))
    m.join(plump(P.rounded(.55, .86, .12, 6 if rich() else 4), -.012, .030, "walnut", .024, .012), b)
    if not fine():
        return m.join(box(.48, .82, .09, mat, 0, (0, 0, -.05)), b)
    for s in (-1, 1):                                                # steel straps carry the back from under the pan
        m.join(tube([(s*.13, -.10, .379), (s*.13, -.350, .384), (s*.13, -.376, .62)], .012, STEEL, 8, .05))
    for k in range(3):                                               # three pads up the back, then the headrest
        m.join(soft(.47, .185, .085, mat, (0, -.29+k*.19, -.050), .036, .012, .05, k=3), b)
    m.join(soft(.34, .19, .11, mat, (0, .325, -.062), .045, .012, .07, CORD, 3), b)
    m.join(P.slab(P.rounded(.36, .24, .04, 3), .026, .050, mat).at(0, -.18, 0), b)
    m.join(tube([(x, y, .050) for x, y in ((-.17, -.075), (0, -.085), (.17, -.075))], .006, CORD, 6), b)
    for s in (-1, 1):
        m.join(tube([(s*.24, .10, .41), (s*.315, .10, .44), (s*.315, .12, .69)], .013, BRASS, 10, .04)).join(tube([(s*.24, -.16, .41), (s*.315, -.16, .44), (s*.315, -.14, .69)], .013, BRASS, 10, .04))
        m.join(soft(.075, .36, .045, mat, (s*.315, -.005, .685), .02, .004, .03))
        if rich():
            for y in (-.34, .34):
                m.join(cyl(.012, .006, BRASS, 12, bevel=.002).at(s*.22, y, .032), b)
    return m.join(harness(b))


def harness(back):
    """Four-point harness laid out on a helm seat: two shoulder straps, two lap straps, a brass turn buckle. back: the frame of the backrest."""
    m = Mesh()
    at = lambda *p: tuple((back @ np.array((*p, 1.0)))[:3])
    def web(pts, wide):
        v = [tuple(np.add(p, np.multiply(wide, e))) for p in pts for e in (-1, 1)]
        m.join(cloth(v, [(2*i, 2*i+1, 2*i+3, 2*i+2) for i in range(len(pts)-1)], WEB, False, .003))
    for s in (-1, 1):
        web([at(s*.085, .245, -.030), at(s*.085, .222, -.098), at(s*.085, .19, -.110), at(s*.080, -.10, -.110), at(s*.068, -.30, -.110), (s*.050, -.150, .562), (s*.026, .012, .561)], (.021, 0, 0))
        web([(s*.262, -.115, .425), (s*.250, -.105, .500), (s*.205, -.085, .549), (s*.10, -.025, .558), (s*.02, .022, .560)], (0, .021, 0))
        m.join(box(.052, .010, .036, BRASS, .002, at(s*.080, -.08, -.112)), None) if rich() else None
        m.join(box(.030, .050, .040, BRASS, .003, (s*.262, -.115, .420)))
    return m.join(lathe([(.038, .557), (.040, .562), (.040, .572), (.034, .578), (0, .579)], BRASS, 16).at(0, .022, 0)).join(box(.050, .012, .007, WEB, .002, (0, .022, .581)))


# ---------------------------------------------------------------- tables, lamps, things on them
def table(r=.45, h=.45, top="walnut", stem=BRASS):
    m = lathe([(0, h-.036), (r*.90, h-.036), (r*.97, h-.030), (r, h-.018), (r, h-.010), (r-.008, h-.001), (r-.02, h), (0, h)], [top]*3+[BRASS]+[top]*3, 40 if rich() else max(16, round(34*math.sqrt(r))))
    if not rich():
        m = lathe([(min(.12, r*.4)-.004, h-.036), (r*.95, h-.034), (r, h-.020), (r-.004, h), (0, h)] if lean() else [(0, h-.036), (r*.95, h-.034), (r, h-.020), (r, h-.006), (r-.012, h), (0, h)], top, 40)
    foot = min(.30, r*.62)
    p = [(foot, 0), (foot, .010), (foot*.86, .022), (foot*.40, .035), (.034, .075), (.026, .12), (.030, h*.45), (.040, h*.60), (.024, h*.72), (.040, h*.76), (.03, h*.80), (min(.12, r*.4), h-.036)]
    return m.join(lathe(p if rich() else [p[k] for k in (0, 2, 4, 5, 7, 11)] if lean() else p[::2]+p[-1:], stem, 24 if rich() else 12))


def lamp(h=.42, r=.15):
    """Table lamp: turned brass, a pleated shade that glows, a finial on top."""
    b, t = h*.52, h*.94
    m = lathe([(r*.52, 0), (r*.52, .010), (r*.44, .018), (r*.16, .030), (r*.13, h*.12), (r*.30, h*.24), (r*.26, h*.32), (r*.10, h*.40), (r*.08, h*.58)][::1 if rich() else 2]+[(r*.045, t-.004)], BRASS, 18 if rich() else 12)
    n = 28 if rich() else 12 if lean() else 18
    f = lambda q, z, w: [(q*(1+w*(k % 2))*math.cos(2*math.pi*k/n), q*(1+w*(k % 2))*math.sin(2*math.pi*k/n), z) for k in range(n)]
    m.join(loft([f(r, b, .035), f(r*.62, t, .035)], "lightwarm", True, False, False))
    m.join(loft([f(r*.97, b, .035), f(r*.60, t, .035)], SHADE, True, False, False).flipped())
    for q, z in ((r*1.02, b), (r*.635, t))[:2 if rich() else 0 if lean() else 1]:
        m.join(lathe([(q*.965, z-.005), (q*1.03, z-.005), (q*1.03, z+.005), (q*.965, z+.005), (q*.965, z-.005)][0 if rich() else 1:None if rich() else 4], BRASS, 28 if rich() else 16))
    if not rich():                                                      # a bar across the shade holds it on the stem
        m.join(box(r*1.27, .006, .004, BRASS, 0, (0, 0, t-.006)))
    if rich():
        for a in (0, 120, 240):
            m.join(rod((.004, 0, t-.004), (r*.63, 0, t-.004), .0025, BRASS, 6).turned("z", a))
        m.join(lathe([(.008, t-.01), (.004, t+.008), (.010, t+.018), (.007, t+.028), (0, t+.032)], BRASS, 12))
        m.join(rod((r*.35, 0, b-.045), (r*.35, 0, t-.003), .0016, BRASS, 6)).join(lathe([(0, 0), (.005, .004), (.004, .012), (0, .016)], BRASS, 8).at(r*.35, 0, b-.06))
    return m


def wineglass(h=.17):
    return lathe([(.032, 0), (.030, .003), (.005, .008), (.0035, h*.45), (.022, h*.56), (.034, h*.74), (.030, h)] if rich() else [(.030, 0), (.004, .006), (.004, h*.5), (.034, h*.74), (.030, h)][::2 if lean() else 1], "glassclear", 16 if rich() else 8)


def place_setting():
    """Plate and side plate, folded napkin, knife, fork and a glass. The diner sits at -Y."""
    n = 28 if rich() else 12
    m = lathe([(.075, 0), (.125, .012), (.127, .015), (.120, .0145), (.080, .006), (0, .006)] if rich() else [(.09, 0), (.127, .014), (.08, .006), (0, .006)], [CHINA]*2+[BRASS]+[CHINA]*2 if rich() else CHINA, n)
    if rich():
        m.join(box(.05, .15, .012, LINEN, .005, (0, -.005, .014))).join(box(.046, .146, .008, LINEN, .003, (.003, -.002, .023)))
        m.join(lathe([(.027, -.012), (.030, -.012), (.030, .012), (.027, .012)], BRASS, 14).turned("y", 0).moved(np.diag([1, 1, .55, 1])).turned("x", 90).at(0, 0, .018))
        for x, tines in ((-.165, True), (.165, False)):
            m.join(box(.010, .10, .004, BRASS, .001, (x, -.045, .004))).join(box(.014 if tines else .017, .075, .003, BRASS, .001, (x, .043, .004)))
    return m.join(wineglass().at(.17, .12, 0))


KINDS = {                                                          # profile (radius, height) and which gaps are wrapped in paper
    "claret": ([(.030, 0), (.037, .004), (.037, .07), (.037, .15), (.037, .19), (.030, .215), (.014, .235), (.0135, .285), (.0155, .287), (.0155, .297), (0, .297)], 3),
    "flute": ([(.030, 0), (.034, .004), (.034, .08), (.034, .13), (.031, .18), (.022, .24), (.013, .29), (.013, .325), (.016, .327), (.015, .345), (0, .347)], 3),
    "squat": ([(.040, 0), (.052, .006), (.054, .04), (.052, .10), (.046, .125), (.020, .145), (.016, .155), (.016, .190), (.020, .192), (.020, .215), (0, .217)], 2),
    "decanter": ([(.050, 0), (.066, .008), (.068, .035), (.050, .085), (.022, .125), (.015, .155), (.022, .180), (.012, .186), (.022, .205), (.018, .228), (0, .238)], 0)}
GLASSES = (BOTTLE, pal("#5A2A16", .1), pal("#7C5A22", .12), pal("#C9C2A8", .1), pal("#3A1418", .1), pal("#2F4A58", .1))
WRAPS = (pal("#7A2A22", .7), pal("#2C4438", .7), pal("#C2A05A", .4, .6), pal("#26303E", .7))


def bottle(kind="claret", glass=BOTTLE, wrap=0):
    pr, band = KINDS[kind]
    c = [glass]*(len(pr)-1)
    if band:
        c[band-1] = WRAPS[wrap % 4]
        c[-4:] = [WRAPS[(wrap+1) % 4] if kind != "squat" else CORK]*4
    if not rich():
        keep = [0, 1, 2, 3, 5, 6, 7, len(pr)-1] if band else [1, 2, 3, 5, 6, 8, len(pr)-1]
        pr, c = [pr[k] for k in keep], [c[min(k, len(c)-1)] for k in keep[:-1]]
        pr[0] = (pr[0][0], 0)
    return lathe(pr, c, 16 if rich() else 8)


def bottles(n=8, seed=1, w=.9):
    """A row of bottles in kinds and families, each standing clear of the next."""
    rng = np.random.default_rng(seed)
    m, names = Mesh(), list(KINDS)
    for k in range(n):
        kind = names[int(rng.choice(4, p=(.42, .20, .24, .14)))]
        m.join(bottle(kind, GLASSES[int(rng.integers(6))], int(rng.integers(4))).turned("z", 360*rng.random()).at((k-(n-1)/2)*w/n+rng.uniform(-.006, .006), rng.uniform(-.015, .015), 0))
    return m


def tray(r=.17):
    """Brass tray with a decanter and two tumblers."""
    m = lathe([(r*.96, 0), (r, .018), (r*.985, .018), (r*.95, .004), (0, .004)], BRASS, 28)
    m.join(bottle("decanter", GLASSES[2]).at(-.03, -.05, .004))
    for x, y in ((.07, .045), (-.045, .085)):
        m.join(lathe([(.030, 0), (.034, .075), (.031, .075), (.027, .008), (0, .008)], "glassclear", 14).at(x, y, .005))
    return m


def books_row(w, h, seed, gap=0.0):
    """Bound books standing along X, spines to +Y at y = 0, w metres of them under a shelf h metres up. The spines are printed."""
    rng = np.random.default_rng(seed)
    cols = [pal(c, .6) for c in ("#5A2A1E", "#2F4238", "#7A5A32", "#2C3440", "#4A1F1F", "#3B2A20")]
    page = pal("#E4D9BF", .9)
    m, x, last = Mesh(), -w/2, 0.0
    while True:
        run, sheet = int(rng.integers(3 if lean() else 1, 9 if lean() else 6)), f"spine_{int(rng.integers(1, 17)):02}"      # sets share a size and a binding
        sw, sh = sheet_size("nocturne", sheet)
        k = h*(.66+.26*rng.random())
        t, dp, c = max(.018, sw/sh*k*rng.uniform(.9, 1.1)), .15+.05*rng.random(), cols[int(rng.integers(6))]
        run = min(run, int((w/2-gap-x)/t))
        if run < 1:
            return m
        for i in range(run):
            a, b = x+.0006, x+t-.0006
            m.join(spine("nocturne", sheet, b-a, k).turned("z", 180).at((a+b)/2, 0, 0))
            if rich():                                                  # boards round a block of pages
                m.add([(a, 0, k), (b, 0, k), (b, -dp, k), (a, -dp, k), (a, 0, 0), (b, 0, 0), (b, -dp, 0), (a, -dp, 0)], [(4, 0, 3, 7), (1, 5, 6, 2)], c)
                m.add([(a, -.004, k-.004), (b, -.004, k-.004), (b, -dp, k-.004), (a, -dp, k-.004)], [(3, 2, 1, 0)][::-1], page).add([(a, 0, k), (b, 0, k), (b, -.004, k), (a, -.004, k)], [(3, 2, 1, 0)], c)
            x += t
        if not rich():
            a = x-run*t
            v = [(a, 0, 0), (x, 0, 0), (x, -dp, 0), (a, -dp, 0), (a, 0, k), (x, 0, k), (x, -dp, k), (a, -dp, k)]
            m.add(v, [(3, 7, 4, 0), (6, 2, 1, 5)] if lean() else [(0, 4, 7, 3), (5, 1, 2, 6)], c).add(v[4:], [(3, 2, 1, 0)], pal("#84704A", .7))                  # gilt edges, gone brown


def globe(r=.11):
    m = lathe([(r*.62, 0), (r*.62, .012), (r*.2, .03), (.012, .05), (.012, r*.55)], "walnut", 20)
    c = r*1.12+.045
    m.join(lathe([(r*math.sin(t), c-r*math.cos(t)) for t in np.linspace(0, math.pi, 13)], [pal("#8B6B3E", .4)]*4+[pal("#B48A52", .4)]*4+[pal("#7A4A30", .4)]*4, 24))
    q = [(r*1.12*math.cos(t), 0, c+r*1.12*math.sin(t)) for t in np.linspace(-1.9, 1.9, 19)]
    return m.join(tube(q, .005, BRASS, 8))


# ---------------------------------------------------------------- cabinets
def carcass(w, d, z0, z1, mat="walnut"):
    """Cabinet body without a top, so bowls and sinks have somewhere to go."""
    m = box(w, .02, z1-z0, mat, .004, (0, d/2-.01, (z0+z1)/2)).join(box(w, .02, z1-z0, mat, 0, (0, -d/2+.01, (z0+z1)/2)))
    for s in (-1, 1):
        m.join(box(.02, d-.04, z1-z0, mat, .004, (s*(w/2-.01), 0, (z0+z1)/2)))
        if fine() and d > .3:
            m.join(raised(d-.08, z1-z0-.06, mat, None, .006).moved(chain(T(s*w/2, 0, (z0+z1)/2), rot("y", 90*s), rot("z", 90))))
    return m


def counter(w, d, z, mat=MARBLE, holes=(), thick=.035):
    """Stone top with a round nose, z its upper face. holes: outlines cut through it."""
    o = P.rounded(w, d, .014, 3 if rich() else 1)
    e = thick/2
    ring = [[(x, y, q) for x, y in offset(o, i)] for i, q in ((.006, z-thick), (0, z-e*1.4), (0, z-e*.6), (.006, z))[0 if rich() else 1:]]
    if not rich():
        ring[0] = [(x, y, z-thick) for x, y, _ in ring[0]]
    open_ = lean() and len(holes) > 0
    m = loft(ring, mat, True, not open_, False)
    if open_:                                                          # the hole goes right through
        m.join(P.sheet([(x, y) for x, y, _ in ring[0]], [list(h) for h in holes], z-thick, mat).flipped())
    inner = [tuple(p) for p in offset(o, .006)]
    m.join(P.sheet(inner, [list(h) for h in holes], z, mat))
    for h in holes:
        m.join(loft([[(x, y, z-thick) for x, y in h], [(x, y, z) for x, y in h]], mat, False, False, False).flipped())
    return m


def fronts(w, h, x0, z0, d, n, drawers=0, mat="walnut"):
    """Doors, or a row of drawers over them, on the front of a cabinet at y = d."""
    m = Mesh()
    top = min(.17, h*.26) if drawers else 0
    out = .002 if lean() else .010
    for k in range(n):
        x, cw = x0+(k-(n-1)/2)*w/n, w/n-.008
        dh = h-top-(.008 if top else 0)
        m.join(on_front(raised(cw, dh, mat), x, d, z0+dh/2))
        hx = x+cw/2*(1 if k % 2 == 0 and n > 1 else -1)*.86 if n > 1 else x+cw*.42
        m.join(on_front(knob(), hx, d+out, z0+dh*.80))
        if rich():
            for z in (.14, .86):
                m.join(cyl(.005, .035, BRASS, 8).at(x-(hx-x)/abs(hx-x)*(cw/2+.002), d+.010, z0+dh*z-.017))
        if top:
            m.join(on_front(raised(cw, top, mat), x, d, z0+h-top/2))
            for s in ((-1, 1) if cw > .5 else (0,)):
                m.join(on_front(knob(), x+s*cw*.28, d+out, z0+h-top/2))
    return m


def sideboard(w=1.2, h=.8, d=.42, top=MARBLE, holes=(), feet=True):
    """Cabinet with moulded doors under drawers, on turned feet, or on a plinth where it is built in."""
    base = .10
    m = carcass(w, d, base, h-.034)
    if feet and w < 3:
        m.join(box(w-.02, d-.02, .02, "walnut", .004, (0, 0, base-.006)))
        for a in (-1, 1):
            for b in (-1, 1):
                m.join(turned(base+.008, .024).at(a*(w/2-.05), b*(d/2-.05), 0))
    else:
        m.join(box(w-.036, d-.09, base+.02, DARK, 0, (0, -.02, base/2+.01))).join(box(w-.05, .006, .016, BRASS, 0, (0, d/2-.063, base-.012)))
    n = max(1, round(w/(.5 if rich() else .95 if lean() else .75)))
    m.join(fronts(w-.03, h-.034-base-.02, 0, base+.01, d/2, n, h > .7 and not holes))
    return m.join(counter(w+.03, d+.05, h, top, holes))


def tap(h=.24, reach=.15, mat=BRASS):
    """Swan-neck tap with a cross handle either side, on z = 0, spout to +Y."""
    m = lathe([(.024, 0), (.024, .008), (.014, .018), (.012, .05)], mat, 16)
    m.join(tube([(0, 0, .04), (0, 0, h-.03), (0, reach*.3, h), (0, reach*.75, h), (0, reach, h-.05), (0, reach, h-.09)], .010, mat, 12, .06))
    m.join(cyl(.013, .014, mat, 14).at(0, reach, h-.10))
    for s in (-1, 1):
        if lean():
            m.join(spin([(.018, 0), (.010, .012), (.010, .05), (0, .058)], [mat]*2+[CHINA], 6).at(s*.085, 0, 0)).join(box(.055, .010, .010, mat, 0, (s*.085, 0, .046)))
            continue
        m.join(lathe([(.018, 0), (.018, .006), (.009, .014), (.009, .042), (.013, .050), (.012, .058), (0, .060)], [mat]*4+[CHINA]*2, 14).at(s*.085, 0, 0))
        for a in (0, 90) if rich() else (0,):
            m.join(rod((-.027, 0, .044), (.027, 0, .044), .0045, mat, 8).turned("z", a+20).at(s*.085, 0, 0))
    return m


def towel(w=.26, h=.42, mat=LINEN):
    """Towel over a brass bar that stands out from a wall at y = 0, bar at z = 0."""
    m = tube([(-w/2-.05, 0, 0), (-w/2-.05, .06, 0), (w/2+.05, .06, 0), (w/2+.05, 0, 0)], .007, BRASS, 8, .02)
    for s in (-1, 1):
        m.join(on_front(foot(.009, BRASS), s*(w/2+.05), 0, 0))
    path = [(.047, -h*.8), (.047, -.02), (.050, .008), (.060, .013), (.070, .008), (.075, -.02), (.076, -h)]
    v = [(x, y+.004*math.sin(i*2.1+x*30)*(z < -.05), z) for i, (y, z) in enumerate(path) for x in np.linspace(-w/2, w/2, 7)]
    f = [(i*7+k, i*7+k+1, (i+1)*7+k+1, (i+1)*7+k) for i in range(6) for k in range(6)]
    return m.join(cloth(v, f, mat))


def basin(w=.8, mirror=True):
    """Wash stand: china bowl on a marble top, swan-neck tap, mirror in a brass frame."""
    m = sideboard(w, .84, .44)
    bowl = [(.055, 0), (.075, .012), (.150, .050), (.195, .105), (.200, .118), (.194, .122), (.184, .112), (.140, .060), (.06, .026), (.022, .022)]
    m.join(lathe([(.075, 0)]+bowl[3::2] if lean() else bowl, CHINA, 36 if rich() else 20).at(0, .04, .84))
    m.join(lathe([(.024, .0225), (.020, .027), (.006, .025), (0, .025)], BRASS, 18).at(0, .04, .84))
    m.join(tap(.26, .13).at(0, -.165, .84))
    if rich():                                                         # soap in a dish, tooth glass
        m.join(lathe([(.03, 0), (.05, .012), (.046, .013), (.028, .004), (0, .004)], CHINA, 20).at(w*.36, .10, .84)).join(soft(.05, .032, .018, pal("#C9B58E", .5), (w*.36, .10, .854), .008))
        m.join(lathe([(.028, 0), (.034, .09), (.031, .09), (.025, .006), (0, .006)], "glassclear", 16).at(-w*.37, -.03, .84))
    if mirror:
        a, b = P.rounded(w*.8, .72, .10, 6 if rich() else 3), P.rounded(w*.8-.05, .67, .085, 6 if rich() else 3)
        g = P.ring(a, b, 0, .022, BRASS).join(P.slab(b, .002, .010, MIRROR))
        m.join(on_front(g, 0, -.205, 1.50)).join(box(w, .03, 1.09, "walnut", .004, (0, -.220, 1.375)))
        for s in (-1, 1):
            m.join(lathe([(.022, 0), (.022, .02), (.030, .03), (.034, .11), (.026, .13), (0, .135)], [BRASS]*2+["lightwarm"]*3, 14).at(s*(w*.4+.06), -.165, 1.50))
            m.join(rod((s*(w*.4+.06), -.215, 1.507), (s*(w*.4+.06), -.165, 1.507), .008, BRASS, 8))
    return m


def toilet():
    """China bowl with a walnut seat and a boxed-in cistern."""
    egg = lambda q, z, y=0: [(q*math.cos(t), y+q*(1.25 if math.sin(t) > 0 else .9)*math.sin(t), z) for t in np.linspace(0, 2*math.pi, 28 if rich() else 13, endpoint=False)]
    m = loft([egg(.125, 0), egg(.13, .02), egg(.105, .10), egg(.115, .20), egg(.165, .32), egg(.19, .38), egg(.19, .40)], CHINA, True, False, False)
    m.join(loft([egg(.196, .403), egg(.200, .412), egg(.196, .424), egg(.185, .428), egg(.125, .428), egg(.12, .415), egg(.12, .36)], "walnut", True, False, False))
    m.join(loft([egg(.13, .39), egg(.09, .30), egg(.05, .26)], CHINA, True, False, False)).join(cyl(.055, .004, pal("#A9BEC0", .05), 20).at(0, 0, .262))
    lid = P.slab([(x, y) for x, y, _ in egg(.196, 0)], -.010, .010, "walnut")
    m.join(lid.moved(chain(T(0, -.185, .425), rot("x", 82), T(0, .19, 0))))
    for s in (-1, 1):
        m.join(box(.022, .060, .032, BRASS, 0, (s*.075, -.190, .430)))
    m.join(box(.46, .15, .83, "walnut", .008, (0, -.295, .415))).join(on_front(raised(.40, .70, "walnut"), 0, -.22, .42)).join(counter(.48, .17, .845).at(0, -.295, 0))
    m.join(box(.13, .10, .05, CHINA, .012, (0, -.19, .385)))
    return m.join(cyl(.024, .010, BRASS, 18, bevel=.003).at(0, -.295, .845))


def shower(w=.85):
    """Marble tray, brass-framed glass on +X and a rain head. The other sides stand against walls."""
    m = box(w, w, .06, MARBLE, .010, (0, 0, .03)).join(lathe([(.05, 0), (.05, .004), (0, .004)], BRASS, 20).at(0, 0, .061))
    m.join(box(.010, w-.05, 1.90, "glassclear", 0, (w/2-.02, 0, 1.03)))
    for y in (-w/2+.012, w/2-.012):
        m.join(box(.024, .024, 1.96, BRASS, .004, (w/2-.02, y, 1.04)))
    m.join(box(.024, w, .024, BRASS, .004, (w/2-.02, 0, 2.01)))
    m.join(box(.02, w, 2.12, MARBLE, .004, (-w/2-.008, 0, 1.06)))
    x, y = -w/2+.03, 0
    m.join(tube([(x, y, 1.0), (x, y, 2.05), (x+.26, y, 2.05), (x+.26, y, 2.0)], .011, BRASS, 12, .08))
    m.join(lathe([(0, .05), (.02, .04), (.095, .012), (.10, 0), (0, 0)][::-1], BRASS, 28).at(x+.26, y, 1.95))
    for z in (1.0, 1.55):
        m.join(rod((x-.03, y, z), (x, y, z), .010, BRASS, 8)).join(foot(.011, BRASS).turned("y", 90).at(x-.03, y, z))
    for s in (-1, 1):
        m.join(lathe([(.02, 0), (.02, .02), (.028, .03), (.028, .045), (0, .05)], BRASS, 14).turned("y", 90).at(x-.03, y+s*.10, 1.0))
    return m


def wardrobe(w=1.0, h=2.0, d=.5):
    m = carcass(w, d, .10, h-.05)
    m.join(box(w-.04, d-.06, .10, DARK, 0, (0, -.01, .05))).join(box(w+.01, d+.01, .03, "walnut", .006, (0, 0, .11)))
    o = [(x, y) for x, y in ((w/2, d/2), (-w/2, d/2), (-w/2, -d/2), (w/2, -d/2))]
    g = lambda e, z: [(x+math.copysign(e, x), y+(e if y > 0 else 0), z) for x, y in o]
    m.join(loft([g(0, h-.06), g(.008, h-.05), g(.012, h-.035), g(.028, h-.015), g(.030, h), g(.0, h)], "walnut", False, False))      # cornice
    n = max(1, round(w/.5))
    if n == 1:
        m.join(on_front(raised(w-.03, h-.22, "walnut"), 0, d/2, h/2+.02))
    for k in range(n):
        x, cw = (k-(n-1)/2)*(w-.03)/n, (w-.03)/n-.006
        if n > 1:
            m.join(on_front(raised(cw, (h-.22)*.62, "walnut"), x, d/2, h-.10-(h-.22)*.31))
            m.join(on_front(raised(cw, (h-.22)*.37, "walnut"), x, d/2, .13+(h-.22)*.185))
        s = 1 if n == 1 or k % 2 == 0 else -1
        hx = x+s*(cw/2-.035)
        m.join(tube([(hx, d/2+.010, h*.44), (hx, d/2+.042, h*.44+.012), (hx, d/2+.042, h*.56-.012), (hx, d/2+.010, h*.56)], .007, BRASS, 10, .02))
        if rich():
            for z in (.2, .5, .8):
                m.join(cyl(.006, .05, BRASS, 8).at(x-s*(cw/2+.001), d/2+.012, .12+(h-.22)*z))
    return m


def dresser(w=.6, h=.8, d=.4, rows=3):
    """Chest of drawers with brass drop handles."""
    m = carcass(w, d, .09, h-.034)
    for a in (-1, 1):
        for b in (-1, 1):
            m.join(turned(.106, .024).at(a*(w/2-.05), b*(d/2-.05), 0))
    m.join(box(w-.02, d-.02, .02, "walnut", .004, (0, 0, .092)))
    z, H = .10, h-.034-.115
    for k in range(rows):
        q = H*(1.25-.25*k)/(sum(1.25-.25*i for i in range(rows)))
        m.join(on_front(raised(w-.03, q-.008, "walnut"), 0, d/2, z+q/2))
        for s in (-1, 1):
            x = s*w*.24
            for e in (-1, 1):
                m.join(on_front(knob(.008), x+e*.035, d/2+(.001 if lean() else .009), z+q*.58))
            m.join(tube([(x-.035, d/2+.030, z+q*.58), (x-.030, d/2+.034, z+q*.58-.022), (x+.030, d/2+.034, z+q*.58-.022), (x+.035, d/2+.030, z+q*.58)], .004, BRASS, 8, .015))
        z += q
    return m.join(counter(w+.03, d+.03, h, "walnut"))


def pan(r=.085, h=.10, lid=True):
    """Copper pan with a brass handle."""
    m = lathe([(0, 0), (r*.96, 0), (r, .006), (r, h), (r*1.04, h+.003), (r*.96, h+.003), (r*.95, h-.004)], COPPER, 28)
    m.join(tube([(r*.98, 0, h*.72), (r+.05, 0, h*.80), (r+.17, 0, h*.88)], .007, BRASS, 8, .03))
    if lid:
        return m.join(lathe([(r*1.02, h+.004), (r*1.02, h+.009), (r*.5, h+.022), (.012, h+.026), (.010, h+.034), (.016, h+.042), (0, h+.050)], [COPPER]*4+[BRASS]*2, 28))
    return m.join(lathe([(r*.95, h-.004), (r*.95, .008), (0, .008)], pal("#D9D3C8", .25, .9), 28))


def galley(w=2.0, tall=True):
    """Kitchen run: a sink you could wash up in, a hob with its knobs, pans, and cupboards above."""
    d, h = .58, .92
    sx, hx = -w*.24, w*.24
    sink = [(x+sx, y+.02) for x, y in P.rounded(min(.44, w*.36), .36, .05, 2 if lean() else 5)]
    m = sideboard(w, h, d, MARBLE, [sink], False)
    m.join(loft([[(sx+(x-sx)*1.01, .02+(y-.02)*1.01, h-.02) for x, y in sink], [(sx+(x-sx)*.95, .02+(y-.02)*.95, h-.17) for x, y in sink], [(sx+(x-sx)*.80, .02+(y-.02)*.80, h-.19) for x, y in sink]], pal("#C9CCCB", .28, .85), True, False, False))
    m.join(P.slab([(sx+(x-sx)*.80, .02+(y-.02)*.80) for x, y in sink], h-.194, h-.190, pal("#C9CCCB", .28, .85))).join(lathe([(.035, 0), (.030, .003), (0, .002)], BRASS, 20).at(sx, .02, h-.189))
    m.join(tap(.28, .17).at(sx, -.205, h))
    hw = min(.50, w*.42)
    m.join(P.ring(P.rounded(hw+.016, .436, .026, 4), P.rounded(hw, .42, .02, 4), h, h+.011, BRASS).at(hx, 0, 0)).join(P.slab(P.rounded(hw, .42, .02, 4), h, h+.007, BLACK).at(hx, 0, 0))
    spots = [(hx+a*hw*.24, b*.10) for a, b in ((-1, -1), (1, -1), (-1, 1), (1, 1))]
    for x, y in spots:
        for q in (.075, .045):
            m.join(lathe([(q, 0), (q, .004), (q-.006, .004), (q-.006, 0)], COPPER, 28).at(x, y, h+.007))
    m.join(pan(.075, .10).turned("z", 200).at(spots[0][0], spots[0][1], h+.009)).join(pan(.070, .05, False).turned("z", -60).at(spots[3][0], spots[3][1], h+.009))
    for k in range(4):
        m.join(on_front(lathe([(.017, 0), (.017, .014), (.013, .020), (0, .020)], BRASS, 16), hx+(k-1.5)*.07, d/2+.013, h-.065))
    if rich():
        m.join(box(.20, .26, .018, "wood", .005, (0, .05, h+.009))).join(lathe([(.035, 0), (.045, .01), (.045, .11), (.047, .115), (.047, .13), (.012, .145), (0, .15)], [CHINA]*3+["wood"]*3, 20).at(w*.45, -.18, h))
        for k in range(3):
            m.join(lathe([(.032, 0), (.034, .005), (.034, .08), (.036, .085), (.030, .10), (0, .105)], [COPPER]*3+[BRASS]*2, 18).at(-w*.06+k*.085, -.215, h))
    if tall:
        z0, z1 = 1.45, 2.05
        m.join(box(w, .32, z1-z0, "walnut", .006, (0, -.13, (z0+z1)/2))).join(fronts(w-.02, z1-z0-.03, 0, z0+.015, .03, max(2, round(w/(1.1 if lean() else .5))))).join(box(w*.95, .025, .012, "lightwarm", 0, (0, .0, z0-.007)))
        m.join(box(w, .012, z0-h, MARBLE, 0, (0, -.284, (z0+h)/2)))
        m.join(tube([(-w*.42, -.275, 1.34), (-w*.42, -.24, 1.34), (w*.42, -.24, 1.34), (w*.42, -.275, 1.34)], .007, BRASS, 10, .02))
        for k in range(4 if lean() else max(3, round(w/.35))):                         # ladle, whisk, slice, hung from the rail
            x = -w*.38+k*.12
            m.join(tube([(x, -.240, 1.346), (x, -.230, 1.343), (x, -.232, 1.32), (x, -.235, 1.14)], .004, BRASS, 6, .01))
            m.join((lathe([(0, 0), (.025, .006), (.036, .03), (.033, .03), (0, .010)], COPPER, 16) if k % 2 else P.slab(P.rounded(.06, .09, .015, 3), 0, .004, STEEL).turned("x", 90)).at(x, -.235, 1.115 if k % 2 else 1.11))
    return m


def bar(w=2.2):
    """Counter for drinks. Guests on +Y: moulded panels, a foot rail, a brass-edged marble top. Behind: shelves of glasses."""
    m = box(w-(0 if lean() else .008), .03, .98, "walnut", .004, (0, .215, .53)).join(box(w-.02, .40, .03, "walnut", 0, (0, 0, .10))).join(box(w-.02, .36, .03, "walnut", .004, (0, .01, .55)))
    for s in (-1, 1):
        m.join(box(.035, .46, 1.0, "walnut", .006, (s*(w/2-.0175), 0, .53)))
    m.join(box(w-.07, .36, .085, DARK, 0, (0, .01, .0425)))
    n = max(2, round(w/.62))
    for k in range(n):
        x = (k-(n-1)/2)*w/n
        m.join(on_front(raised(w/n-.05, .72, "walnut"), x, .230, .54))
    for k in range(n+1):
        x = -w/2+.03+k*(w-.06)/n
        m.join(box(.045, .02, .86, "walnut", .005, (x, .238, .54)))
        m.join(tube([(x, .245, .24), (x, .33, .24), (x, .33, .20)], .009, BRASS, 8 if rich() else 6, .03 if rich() else 0)).join(on_front(foot(.010, BRASS), x, .248, .24))
    m.join(rod((-w/2, .33, .20), (w/2, .33, .20), .019, BRASS, 12))
    for s in (-1, 1):
        m.join(lathe([(0, 0), (.024, .004), (.027, .016), (.019, .03)][::-1], BRASS, 16).turned("y", -90*s).at(s*(w/2+.018), .33, .20))
    m.join(box(w-.04, .012, .02, "lightwarm", 0, (0, .252, 1.004)))
    m.join(box(w+.03, .60, .024, "walnut", .006, (0, .02, 1.034))).join(counter(w+.06, .62, 1.082, MARBLE).at(0, .02, 0))
    if fine():
        for k in range(int((w-.2)/(.14 if rich() else .45))):
            x = -w/2+.12+k*(.14 if rich() else .45)
            m.join(lathe([(.030, 0), (.034, .085), (.031, .085), (.027, .008), (0, .008)] if k % 3 else [(.036, 0), (.05, .06), (.045, .06), (.03, .01), (0, .01)], "glassclear" if k % 3 else COPPER, 12 if rich() else 8).at(x, -.02, .565))
        m.join(tray().at(-w*.30, .06, 1.082))
        m.join(lathe([(.040, 0), (.045, .01), (.046, .13), (.036, .165), (.022, .175), (.022, .205), (.018, .212), (0, .214)], [BRASS, pal("#D8D8D4", .12, 1)]+[pal("#D8D8D4", .12, 1)]*3+[BRASS]*2, 24).at(w*.33, -.05, 1.082))
        if rich():
            for x in (.24, .40):
                m.join(wineglass().at(w*x, .10, 1.082))
    return m


def shelf(w=1.6, rows=2, seed=3):
    """Drinks shelves against a wall at y = 0: sides, mouldings, a brass bar that keeps the bottles in, light under each board."""
    h = rows*.42+.06
    m = box(w, .012, h, "walnut", 0, (0, .006, h/2))
    for s in (-1, 1):
        m.join(box(.025, .20, h, "walnut", .005, (s*(w/2-.0125), .10, h/2)))
    m.join(box(w+.03, .225, .025, "walnut", .007, (0, .108, h)))
    for k in range(rows):
        z = .03+k*.42
        m.join(box(w-.05, .185, .022, "walnut", .004, (0, .10, z)))
        m.join(rod((-w/2+.02, .185, z+.075), (w/2-.02, .185, z+.075), .005, BRASS, 8))
        m.join(box(w-.10, .010, .008, "lightwarm", 0, (0, .175, z+.398)))
        if fine():
            m.join(bottles(round((w-.1)/(.16 if lean() else .10)), seed+k, w-.10).at(0, .10, z+.011))
    return m


def bookcase(w=2.6, h=2.4, seed=1):
    """Bookcase with a cornice, a cupboard below and five shelves of leather spines."""
    d = .36
    m = box(w, .02, h-.1, "walnut", 0, (0, -.17, h/2))
    for s in (-1, 1):
        m.join(box(.04, d, h-.06, "walnut", .006, (s*(w/2-.02), 0, h/2-.02)))
    m.join(box(.035, d-.02, h-.5, "walnut", .004, (0, -.005, h/2+.2)))
    m.join(box(w+.05, d+.05, .05, "walnut", .014, (0, .012, h-.025))).join(box(w+.02, d+.02, .04, "walnut", .010, (0, .006, h-.07)))
    m.join(box(w-.06, d-.05, .43, "walnut", 0, (0, -.02, .215+.04))).join(fronts(w-.10, .40, 0, .06, d/2-.045, 4)).join(box(w, d+.02, .06, "walnut", .008, (0, .004, .03)))
    rows = 4 if lean() else 5
    step = (h-.62)/rows
    for r in range(rows):
        z = .50+r*step
        m.join(box(w-.07, d-.02, .024, "walnut", .004, (0, -.005, z)))
        for s in (-1, 1):
            m.join(books_row(w/2-.10, step-.05, seed*31+r*7+(s > 0), .16*((r+(s > 0)) % 3 == 1)).at(s*(w/4-.005), .125, z+.013))
    return m


# ---------------------------------------------------------------- beds and cloth
def drape(w, l, top, drop, mat, crown=.03, waves=.007, foot=True):
    """Quilt over a mattress: w x l is the mattress, `top` its height, `drop` how far the edge hangs. The turned-down edge is at -Y."""
    a, r = w/2+.022, .05
    def bend(p, half):                                                 # distance over the edge: how far out and how far down
        s, p = math.copysign(1, p), abs(p)
        if p <= half-r:
            return s*p, 0.0
        q = p-(half-r)
        if q < r*math.pi/2:
            return s*(half-r+r*math.sin(q/r)), r*(1-math.cos(q/r))
        return s*half, r+q-r*math.pi/2
    side = a-r+r*math.pi/2+drop-r
    k = 5 if rich() else 2 if lean() else 3
    us = list(np.linspace(-side, -(a-r)-r*1.571, 3 if rich() else 2)[:-1])+list(np.linspace(-(a-r)-r*1.571, -(a-r), k))+list(np.linspace(-(a-r), a-r, 9 if rich() else 4 if lean() else 5)[1:-1])
    us += [-u for u in us[::-1] if u < -(a-r)+1e-9]
    b = l/2+(.022 if foot else 0)
    ends = b-r+r*math.pi/2+drop-r if foot else b
    vs = list(np.linspace(-l/2, b-r, 9 if rich() else 4 if lean() else 5))+([b-r+q for q in np.linspace(0, r*1.571, k)[1:]]+list(np.linspace(b-r+r*1.571, ends, 3 if rich() else 2)[1:]) if foot else [])
    m = Mesh()
    g = []
    for v in vs:
        y, dy = bend(v, b) if foot and v > 0 else (v, 0)
        for u in us:
            x, dx = bend(u, a)
            z = top+crown*(1-(x/a)**2)*(1-max(0, y/b)**6)-max(dx, dy)
            puff = waves*(math.sin(u*17+v*5)+math.sin(v*13-u*4))
            x += math.copysign(.006+abs(puff)*1.2, x)*(dx > r*.5)
            y += (.006+abs(puff)*1.2)*(dy > r*.5)
            g.append((x, y, z+puff*(max(dx, dy) < r)+(.4*puff if max(dx, dy) > drop*.8 else 0)))
    n = len(us)
    m.add(g, [(i*n+j, i*n+j+1, (i+1)*n+j+1, (i+1)*n+j) for i in range(len(vs)-1) for j in range(n-1)], mat, smooth=True)
    hem = [i*n for i in range(len(vs))]+([(len(vs)-1)*n+j for j in range(1, n)] if foot else [])+[i*n+n-1 for i in range(len(vs))][::-1][1 if foot else 0:]
    c = np.array((0, 0, 0.0))
    inner = [tuple(np.array(g[i])*(1-.02/max(.2, math.hypot(*g[i][:2])))*np.array((1, 1, 0))+np.array((0, 0, g[i][2]+.012))+c) for i in hem]
    e = [(i, i+1, len(hem)+i+1, len(hem)+i) for i in range(len(hem)-1)]
    m.join(cloth([g[i] for i in hem]+inner, e, mat))
    if not rich() and not foot:
        return m
    roll = [(u, q) for u, q in ((x, z) for x, _, z in g[:n])]         # turned-down head end, thick as a quilt
    m.join(cloth_roll([(x*1.004, -l/2, z-.008) for x, z in roll], .017, mat))
    return m


def cloth_roll(pts, r, mat):
    """Rolled edge of bedding, its ends rounded off."""
    m = tube(pts, r, mat, 8)
    for a, b in ((pts[0], pts[1]), (pts[-1], pts[-2])) if not lean() else ():
        m.join(lathe([(r, -.002), (r*.92, r*.35), (r*.6, r*.75), (0, r*.9)], mat, 8).moved(P.between(a, 2*np.array(a)-b)))
    return m


def tufted(w, h, mat=LEATHER, nx=5, nz=2, deep=.07):
    """Buttoned leather panel facing +Y, centred on x, standing on z = 0, its back at y = 0."""
    k = 4 if rich() else 2
    X, Z = np.linspace(0, nx, nx*k+1), np.linspace(0, nz, nz*k+1)
    v = []
    for z in Z:
        for x in X:
            q = abs(math.sin(math.pi*(x+z)/2)*math.sin(math.pi*(x-z)/2))
            e = min(1, 6*min(x/nx, 1-x/nx)*w/.2, 6*min(z/nz, 1-z/nz)*h/.2)
            v.append(((x/nx-.5)*w, deep*max(.05, e**.5)*(.40+.60*q**.5), z/nz*h))
    n = len(X)
    m = Mesh().add(v, [(i*n+j+1, i*n+j, (i+1)*n+j, (i+1)*n+j+1) for i in range(len(Z)-1) for j in range(n-1)], mat, smooth=True)
    m.join(box(w, .012, h, mat, 0, (0, .004, h/2)))
    if rich():
        for i in range(1, nx):
            for j in range(1, nz):
                if (i+j) % 2 == 0:
                    m.join(on_front(lathe([(.011, 0), (.009, .005), (0, .007)], mat, 10), (i/nx-.5)*w, deep*.40-.002, j/nz*h))
    return m


def bed(w=1.4, l=2.0, quilt=VELVET):
    """Head at -Y: walnut rails on turned feet, a deep mattress, a quilt that hangs clear of it, a buttoned headboard."""
    m = Mesh()
    for s in (-1, 1):
        m.join(box(.035, l+.02, .16, "walnut", .010, (s*(w/2+.0175), 0, .22)))
    m.join(box(w+.07, .035, .20, "walnut", .010, (0, l/2+.0275, .22))).join(box(w, l, .03, DARK, 0, (0, 0, .17)))
    for a in (-1, 1):
        for b in (-1, 1):
            m.join(turned(.15, .030).at(a*(w/2-.04), b*(l/2-.05), 0)) if b > 0 or not lean() else None
    m.join(soft(w-.012, l-.02, .24, LINEN, (0, .005, .33), .06, .010, .07, pal("#CFC4AC", .9)))
    q = l*.66
    m.join(drape(w-.010, q, .462, .15, quilt, .028).at(0, l/2-q/2-.01, 0))
    m.join(cloth_roll([(x, l/2-q-.02-.055, .462+.024*(1-(2*x/w)**2)) for x in np.linspace(-w/2+.02, w/2-.02, 9)], .020, LINEN))     # sheet turned back over it
    band = drape(w+.004, .34, .478, .17, COPPER_CLOTH, .030, .004, False)
    m.join(band.at(0, l/2-.46, 0))
    n = 1 if w < 1.3 else 2
    for k in range(n):
        x = (k-(n-1)/2)*w*.47
        pw = min(.66, w/n-.08)
        for e, (z, tilt, c) in enumerate(((.455, 8, LINEN), (.520, 34, LINEN))[0 if rich() else 1:]):
            g = pillow(.42, c, .13).moved(np.diag([pw/.42, 1, 1, 1]))
            m.join(g.turned("x", tilt).at(x, -l/2+.25-.04*e, z-.012+.02*e))
    m.join(box(w+.10, .05, 1.02, "walnut", .012, (0, -l/2-.035, .51))).join(box(w+.14, .075, .035, "walnut", .010, (0, -l/2-.035, 1.03)))
    m.join(tufted(w-.02, .48, LEATHER, max(4, 2*round(w/.36)), 2, .07).at(0, -l/2-.010, .50))
    return m


COPPER_CLOTH = pal("#8E4F2C", .95)


def curtain(h, w=.22, mat=VELVET, tied=True, back=True):
    """Gathered cloth hanging from z = h to z = 0, facing +Y, caught back by a cord."""
    folds = max(2, round(w/.055)) if rich() else max(2, round(w/(.21 if lean() else .15)))
    per = 6 if rich() and w < .2 else 3 if lean() else 4
    n = folds*per+1
    rows = [(1, 1, 1), (.93, .92, 1), (.62, .80, 1), (.40, .46, .8), (.36, .46, .8), (.2, .66, 1), (0, .76, 1)] if tied else [(1, 1, 1), (.9, .94, 1), (0, 1.0, 1)]
    if not rich():
        rows = [rows[0], rows[2], rows[3], rows[-1]] if tied else [rows[0], rows[-1]]
    amp = min(.032, w/folds*.35)
    v = [(w*b*(k/(n-1)-.5), amp*c*math.sin(2*math.pi*k/per)+(.010*math.sin(k*.9) if z < .3 else 0), z*h) for z, b, c in rows for k in range(n)]
    f = [((i+1)*n+k+1, (i+1)*n+k, i*n+k, i*n+k+1) for i in range(len(rows)-1) for k in range(n-1)]
    m = cloth(v, f, mat, True, .003) if back else Mesh().add(v, f, mat, smooth=True)
    if tied and fine():
        o = [(w*.27*math.cos(t), (amp+.012)*math.sin(t), h*(.385+.012*math.cos(t))) for t in np.linspace(0, 2*math.pi, 13 if rich() else 7 if lean() else 9)]
        m.join(tube(o, .007, BRASS, 5 if rich() else 3) if not lean() else box(w*.56, 2*amp+.03, .022, BRASS, 0, (0, 0, h*.385)))
        if rich():
            m.join(lathe([(0, 0), (.012, .01), (.010, .05), (.006, .058), (.009, .07), (0, .08)], BRASS, 8).at(w*.20, amp+.008, h*.385-.075))
    return m


def rug(w, l, border=.16):
    """Lies on the floor: a bound edge, a plain band, a copper line, rings in the middle."""
    k = 10 if rich() else 3 if lean() else 5
    r = min(.25, w*.3)
    a = P.rounded(w, l, r, k)
    b, c = (P.rounded(w-2*e, l-2*e, max(.05, r-e), k) for e in (border, border+.018)) if lean() else (offset(a, border), offset(a, border+.018))
    at = lambda o, z: [(x, y, z) for x, y in o]
    dark = pal("#2C3532", .95)
    m = loft([at(a, 0), at(offset(a, .004), .010), at(offset(a, .02), .013), at(b, .013), at(c, .013)][1 if lean() else 0:], [CORD, CORD, dark, pal("#9C5C38", .8)][1 if lean() else 0:], False, False, False)
    if lean():
        m.v[:len(a)] = [(x, y, 0) for x, y in a]
    m.f.append((tuple(range(len(m.v), len(m.v)+len(c))), "rug", False, None))
    m.v += at(c, .013)
    return m


# ---------------------------------------------------------------- plants, lamps, pictures
def leaves(h=.6, n=9, seed=4, kind="broad", mat=LEAF):
    """Leaves growing from z = 0, bending under their own weight."""
    rng = np.random.default_rng(seed)
    m = Mesh()
    wide = {"broad": .055, "sword": .028, "fern": .042}[kind]
    k = 5 if rich() else 2
    for i in range((n*3//4 if lean() else n) if fine() else max(3, n//3)):
        a, l, up = math.radians(137.5*i)+rng.uniform(-.2, .2), h*rng.uniform(.65, 1.05), math.radians(rng.uniform(55, 86) if kind == "sword" else rng.uniform(38, 80))
        p, run, v = np.zeros(2), up, []
        for j in range(k+1):
            t = j/k
            w = wide*h/.6*(math.sin(math.pi*min(1, .10+.90*t))**.7 if j < k else .02)*(.35 if j == 0 else 1)
            c = np.array((math.cos(a), math.sin(a)))
            side = np.array((-c[1], c[0]))*w
            mid = (*(c*p[0]), p[1])
            v += [(mid[0]-side[0], mid[1]-side[1], mid[2]), (mid[0], mid[1], mid[2]-w*.35), (mid[0]+side[0], mid[1]+side[1], mid[2])]
            p = p+np.array((math.cos(run), math.sin(run)))*l/k
            run -= math.radians(16 if kind == "sword" else 26)*rng.uniform(.6, 1.2)*3/k
        f = [(3*j+q, 3*j+3+q, 3*j+4+q, 3*j+1+q) for j in range(k) for q in (0, 1)]
        m.join(cloth(v, f, mat))
    return m


def plant(h=.7):
    """Palm in a china pot with a brass foot."""
    m = lathe([(.115, 0), (.120, .012), (.105, .03), (.145, .12), (.172, .25), (.180, .27), (.176, .285), (.160, .28), (.150, .25)], [BRASS]*2+[CHINA]*6, 28)
    m.join(lathe([(.156, .252), (.08, .262), (0, .265)], SOIL, 18))
    return m.join(leaves(h, 15 if rich() else 9, 4, "broad").at(0, 0, .25)).join(leaves(h*1.25, 7 if rich() else 4, 9, "sword", pal("#55703F", .7)).at(0, 0, .25))


def halo(r=.7):
    """Ring lamp hanging on three rods from a rose on the ceiling at z = 0."""
    n = 44
    m = lathe([(r-.035, -.160), (r-.035, -.195), (r-.028, -.200), (r+.028, -.200), (r+.035, -.195), (r+.035, -.160), (r+.022, -.150), (r-.022, -.150), (r-.035, -.160)], BRASS, n)
    m.join(lathe([(r-.024, -.204), (r+.024, -.204)], "lightwarm", n))
    m.join(lathe([(.0, -.05), (.035, -.045), (.05, -.03), (.09, -.015), (.10, 0)], BRASS, 24))
    for k in range(3):
        a = 2*math.pi*k/3
        c, s = math.cos(a), math.sin(a)
        m.join(rod((r*c, r*s, -.155), (.03*c, .03*s, -.035), .005, BRASS, 8)).join(lathe([(.016, 0), (.012, .012), (.006, .02)], BRASS, 10).at(r*c, r*s, -.152))
    return m


def sconce():
    """Wall lamp: a brass plate at y = 0, a curled arm, a pleated shade that glows. z = 0 is the plate's middle."""
    m = on_front(lathe([(.045, 0), (.045, .006), (.030, .014), (.014, .020), (0, .024)], BRASS, 18), 0, 0, 0)
    m.join(tube([(0, .015, 0), (0, .07, -.045), (0, .12, -.02), (0, .12, .03)], .007, BRASS, 8, .03)).join(lathe([(.005, .025), (.026, .032), (.012, .040), (.010, .075), (.004, .15)], BRASS, 12).at(0, .12, 0)).join(box(.092, .005, .004, BRASS, 0, (0, .12, .148)))
    n = 16 if rich() else 10 if lean() else 12
    f = lambda q, z: [(q*(1+.04*(k % 2))*math.cos(2*math.pi*k/n), .12+q*(1+.04*(k % 2))*math.sin(2*math.pi*k/n), z) for k in range(n)]
    m.join(loft([f(.065, .07), f(.040, .17)], "lightwarm", True, False, False)).join(loft([f(.063, .07), f(.038, .17)], SHADE, True, False, False).flipped())
    for q, z in ((.066, .07), (.041, .17)) if not lean() else ():
        m.join(lathe([(q-.002, z-.004), (q+.003, z-.004), (q+.003, z+.004), (q-.002, z+.004)], BRASS, n).at(0, .12, 0))
    return m


def panels(ship, a, b, z0, z1, mat="walnut", w=.75, gap=.05, frame=None):
    """Row of moulded panels on a flat wall between two floor points. The room is on the left going from a to b."""
    if not fine():
        return
    a, b = np.array(a, float), np.array(b, float)
    L = float(np.linalg.norm(b-a))
    n = max(1, round(L/w))
    turn = math.degrees(math.atan2(*(b-a)[::-1]))
    m = Mesh()
    for k in range(n):
        m.join(on_front(raised(L/n-gap, z1-z0, mat, frame), (k+.5)*L/n, 0, (z0+z1)/2))
    ship.inside.join(m.moved(chain(T(a[0], a[1], 0), rot("z", turn))))


def portiere(ship, x, y, z, turn, w, h):
    """Curtain drawn to one side of an open archway w x h, on a brass rod inside its head."""
    if not fine():
        return
    m = rod((-w/2, 0, h-.07), (w/2, 0, h-.07), .011, BRASS, 10)
    for s in (-1, 1):
        m.join(foot(.012, BRASS).turned("y", -90*s).at(s*(w/2-.002), 0, h-.07))
    c = curtain(h-.13, w*.42).at(-w*.27, 0, .02)
    for k in range(5):
        q = -w*.27+w*.42*((k+.5)/5-.5)
        c.join(tube([(q, .019*math.cos(t), h-.078+.019*math.sin(t)) for t in np.linspace(0, 2*math.pi, 11 if rich() else 7)], .0035, BRASS, 5 if rich() else 3))
    ship.inside.join(m.join(c).moved(chain(T(x, y, z), rot("z", turn))))


def picture(ship, x, y, z, turn, w=.8, h=.55, seed=1):
    """Framed landscape: ridge behind ridge at dusk, the ringed world low over them."""
    rng = np.random.default_rng(seed)
    q = lambda e, d: [((w/2+e)*a, (h/2+e)*b, d) for a, b in ((1, 1), (-1, 1), (-1, -1), (1, -1))]
    t = min(.05, h*.09)
    m = loft([q(t, 0), q(t*.85, .030), q(t*.2, .030), q(0, .012)], ["walnut", "walnut", BRASS], False, False, False) if lean() else \
        loft([q(t, 0), q(t, .018), q(t*.85, .030), q(t*.45, .024), q(t*.2, .030), q(0, .020), q(0, .012)], [BRASS]+["walnut"]*3+[BRASS]*2, False, False, False)
    sky = ("#33405A", "#6F6478", "#B08478", "#D9A878", "#E8C692")
    hills = ("#9A7A78", "#75575A", "#573C3C", "#3A2A28", "#2A211E")
    n = 17 if rich() else 7 if lean() else 9
    xs = np.linspace(-w/2, w/2, n)
    lines = [np.full(n, h/2-k*h*.115) for k in range(len(sky))]
    for k in range(len(hills)):
        amp = h*(.05+.015*k)
        a, b = rng.uniform(0, 6, 2)
        lines.append(np.minimum(lines[-1]-.004, -h*.02-k*h*.10+amp*np.sin(xs/w*(5+k)+a)+amp*.5*np.sin(xs/w*(13+3*k)+b)))
    lines.append(np.full(n, -h/2))
    lines = [np.maximum(l, -h/2+.001*(len(lines)-i)) if 0 < i < len(lines)-1 else l for i, l in enumerate(lines)]
    for l0, l1, c in zip(lines, lines[1:], sky+hills):
        m.add([(a, b, .010) for a, b in zip(xs, l1)]+[(a, b, .010) for a, b in zip(xs, l0)], [(i, i+1, n+i+1, n+i) for i in range(n-1)], pal(c, .75))
    sx, sr = w*rng.uniform(-.25, .25), h*.085
    m.join(cyl(sr, .0035, pal("#F2DDB4", .7), 28).at(sx, h*.20, .010))
    ship.inside.join(on_front(m, 0, 0, 0, 180).moved(chain(T(x, y, z), rot("z", turn))))


def extinguisher():
    """The kit's extinguisher in its bracket. The wall is at y = 0, the bottle in front of it at +Y, its foot at z = 0."""
    m = P.extinguisher().turned("z", 180).at(0, .098, .008) if not lean() else plain_bottle().at(0, .098, .008)
    m.join(box(.10, .014, .46, "walnut", .005, (0, .007, .26)))
    for z in (.10, .34):
        m.join(lathe([(.0765, z), (.0800, z), (.0800, z+.022), (.0765, z+.022)], BRASS, 28).at(0, .098, .008)).join(box(.05, .024, .022, BRASS, .002, (0, .018, z+.019)))
    m.join(box(.09, .17, .006, BRASS, .002, (0, .095, .004)))
    for z in (.05, .47) if not lean() else ():
        m.join(on_front(cyl(.008, .003, BRASS, 10), 0, .014, z))
    return m


def plain_bottle():
    """The same extinguisher with fewer faces, for the liner's long walls."""
    m = spin([(.050, 0), (.0695, .02), (.0695, .40), (.050, .445), (.021, .463), (.021, .48)], [P.RED]*4+[BRASS], 12)
    m.join(P.lathe([(.0708, .10), (.0708, .235)], CHINA, 8, arc=110).turned("z", 35)).join(P.lathe([(.0716, .207), (.0716, .230)], BLACK, 8, arc=110).turned("z", 35))
    m.join(box(.030, .026, .040, BRASS, 0, (0, 0, .500))).join(on_front(cyl(.0145, .012, CHINA, 8), 0, .012, .497))
    m.join(box(.105, .022, .006, BLACK, 0, (-.055, 0, .525)).turned("y", 0)).join(box(.10, .020, .006, BLACK, 0, (-.055, 0, .500)))
    return m.join(P.tube([(.012, 0, .494), (.080, 0, .485), (.090, 0, .40), (.086, 0, .16)], .009, BLACK, 5)).join(cyl(.014, .05, BLACK, 6).at(.086, 0, .115))


def trunk(color="#6E4A33", s=1.1, h=1.05):
    """Travelling trunk on the scale of a cargo crate: leather panels, walnut battens, brass corners, straps and locks."""
    c = pal(color, .6)
    m = box(s-.03, s-.03, h-.05, c, .02, (0, 0, h/2+.01))
    for z in (.03, h-.03):
        for a in (-1, 1):
            m.join(box(s, .05, .06, "walnut", .008, (0, a*(s/2-.02), z))).join(box(.05, s-.09, .06, "walnut", .008, (a*(s/2-.02), 0, z)))
    for a in (-1, 1):
        for b in (-1, 1):
            m.join(box(.055, .055, h-.12, "walnut", .008, (a*(s/2-.0225), b*(s/2-.0225), h/2)))
            for z in (h-.03,) if lean() else (.03, h-.03):
                m.join(box(.10, .10, .07, BRASS, .012, (a*(s/2-.044), b*(s/2-.044), z)))
    for x in (-s*.24, s*.24):                                          # straps right round, with buckles
        m.join(box(.05, s+.006, h-.10, LEATHER, .003, (x, 0, h/2+math.copysign(.006, x)))).join(box(.05, s-.04, .006, LEATHER, 0, (x, math.copysign(.006, x), h-.012)))
        for a in (-1, 1) if rich() else ():
            g = P.ring(P.rounded(.075, .055, .01, 2), P.rounded(.052, .034, .006, 2), 0, .008, BRASS)
            m.join(on_front(g, x, s/2+.003, h*.62) if a > 0 else on_front(g, x, s/2+.003, h*.62).turned("z", 180))
    for a in (0,) if lean() else (0, 180):
        g = box(.09, .012, .11, BRASS, .004, (0, s/2-.008, h*.78)).join(cyl(.012, .006, DARK, 12).turned("x", -90).at(0, s/2-.003, h*.76))
        g.join(tube([(-.10, s/2-.016, h*.48), (-.09, s/2+.035, h*.47), (.09, s/2+.035, h*.47), (.10, s/2-.016, h*.48)], .012, LEATHER, 10, .03))
        for x in (-.10, .10):
            g.join(box(.04, .010, .05, BRASS, .003, (x, s/2-.011, h*.48)))
        m.join(g.turned("z", a))
    return m


# ---------------------------------------------------------------- machines
def gauge(r=.04, turn=30):
    """Brass-rimmed dial on z = 0 facing +Z, with ticks, a red mark and a needle."""
    m = lathe([(r*1.12, 0), (r*1.12, .012), (r*1.02, .020), (r*.94, .020), (r*.94, .013)], BRASS, 20).join(lathe([(r*.95, .012), (0, .012)], CHINA, 20))
    if fine():
        for k in range(9 if rich() else 5):
            a = 225-270*k/(8 if rich() else 4)
            m.join(box(r*.20, r*.05, .001, BLACK if k < 7 else P.RED, 0, (r*.78, 0, .0155)).turned("z", a))
        m.join(P.slab([(-r*.2, -r*.05), (r*.72, -r*.012), (r*.72, r*.012), (-r*.2, r*.05)], .0165, .0185, BLACK).turned("z", 90-turn)).join(cyl(r*.10, .008, BRASS, 10).at(z=.0125))
    return m


def handwheel(r=.06, mat=BRASS):
    """Valve wheel on its stem, on z = 0, turned about Z."""
    m = cyl(r*.14, r*.75, STEEL, 10).join(lathe([(r*.34, 0), (r*.34, r*.12), (r*.2, r*.2)], mat, 14))
    ring = [(r*math.cos(t), r*math.sin(t), r*.70) for t in np.linspace(0, 2*math.pi, 19 if rich() else 11 if lean() else 13)]
    m.join(tube(ring, r*.11, pal("#8E2A1E", .5), 7 if rich() else 4 if lean() else 5))
    for a in range(0, 360, 120 if lean() else 72):
        m.join(rod((0, 0, r*.66), (r*.96, 0, r*.70), r*.06, mat, 6 if rich() else 4).turned("z", a))
    return m.join(cyl(r*.2, r*.18, mat, 12, bevel=.002).at(z=r*.60))


def controls(w, h=.17):
    """Enamelled strip for a machine, centred, facing +Y at y = 0: a dial, eight glass fuses, lamps and switches."""
    m = box(w, .022, h, IVORY, .004, (0, -.011, 0))
    dial = min(.045, w*.075)
    m.join(on_front(gauge(dial, 40), -w/2+dial*1.5, 0, .01))
    fw = min(.26, w*.42)
    m.join(box(fw+.025, .012, .088, DARK, .002, (0, -.004, .004)))
    m.join(box(fw+.03, .014, .008, BRASS, .001, (0, .004, .052))).join(box(fw+.03, .014, .008, BRASS, .001, (0, .004, -.044)))
    nf = 5 if lean() else 8
    for k in range(nf):
        x, r = (k-(nf-1)/2)*fw/nf, min(.011, fw/8*.38)*8/nf
        m.join(cyl(r*.35, .056, "lightamber" if k != nf-3 else DARK, 6).at(x, .012, -.024))
        if rich():
            m.join(cyl(r, .050, "glassclear", 10).at(x, .012, -.021))
        for z in (-.037, .028):
            m.join(cyl(r*1.12, .015, BRASS, 7).at(x, .012, z)) if not lean() else None
    x0 = fw/2+.03
    room = w/2-x0-.02
    for k, c in enumerate(("lightgreen", "lightgreen", "lightamber")):
        x = x0+room*(k+.5)/3
        m.join(on_front(lathe([(.009, 0), (.009, .005), (.0065, .006), (.006, .009), (0, .012)], [BRASS]*2+[c]*2, 12), x, 0, .042))
    for k in range(2):
        x = x0+room*(k+.5)/2
        m.join(on_front(lathe([(.013, 0), (.013, .004), (.006, .008)], BRASS, 12), x, 0, -.02)).join(rod((x, .006, -.02), (x, .028, -.008 if k else -.032), .0035, STEEL, 8))
    if fine() and not lean():
        for a in (-1, 1):
            for b in (-1, 1):
                m.join(on_front(cyl(.005, .002, BRASS, 8), a*(w/2-.012), 0, b*(h/2-.012)))
    return m


def vessel(r, h, mat, band=COPPER, window=None):
    """Pressure vessel standing on z = 0: skirt, domed ends, a bolted flange, straps, and a sight glass that shows it working."""
    y = min(r*.55, h*.18)
    dome = [(r*math.cos(t), h-y+y*math.sin(t)) for t in np.linspace(0, math.pi/2, 6 if rich() else 4)]
    m = lathe([(r*.80, 0), (r*.80, .02), (r*.72, .03), (r*.72, y*.5), (r*.93, y*.75), (r, y)]+dome[:-1]+[(0, h)], [DARK]*3+[mat]*(len(dome)+2), 32)
    f = h*.70
    m.join(lathe([(r, f-.022), (r+.028, f-.022), (r+.028, f-.002), (r+.022, f), (r+.028, f+.002), (r+.028, f+.022), (r, f+.022)], [band]*2+[DARK]*2+[band]*2, 32))
    n = max(8, min(20, round(2*math.pi*r/(.055 if rich() else .16))))
    n = 8 if lean() else n
    if not lean():
        m.join(parts.bolts([(q*1, b, f+.022) for q, b, _ in parts.round_about(r+.015, n)], .007, .008, BRASS, False))
    for z in (h*.30, h*.46):
        m.join(lathe([(r, z-.010), (r+.006, z-.008), (r+.006, z+.008), (r, z+.010)], band, 32))
    if window:
        w = min(.05, r*.40)
        g = lathe([(w*1.5, -.03), (w*1.5, .012), (w*1.4, .018), (w, .018), (w, .008)], BRASS, 24).join(lathe([(w, .008), (0, .010)], window, 20))
        if not lean():
            g.join(parts.bolts(parts.round_about(w*1.25, 8 if rich() else 4, .018), .0045, .004, STEEL, False))
        m.join(on_front(g, 0, r-.004, h*.38))
    return m


def machine(kind, w=.7, h=1.5, d=.5):
    """One of the eight parts a crew can reach: a walnut cabinet, open in front, with the working part behind a brass rail."""
    t, ch = .032, .17
    m = box(w-.03, .02, h-.04, IVORY, 0, (0, -d/2+.01, h/2))
    for s in (-1, 1):
        m.join(box(t, d, h, "walnut", .007, (s*(w/2-t/2), 0, h/2)))
        if fine():
            m.join(raised(d-.08, h-.16, "walnut", None, .006).moved(chain(T(s*w/2, 0, h/2), rot("y", 90*s), rot("z", 90))))
    m.join(box(w-2*t, d-.03, .10, "walnut", .004, (0, 0, .05))).join(box(w+.02, d+.02, .032, "walnut", .008, (0, 0, h-.008)))
    if fine():                                                         # air slots in the plinth
        q = .045 if rich() else .60 if lean() else .16
        for k in range(int((w-.16)/q)):
            m.join(box(q*.58, .006, .045, DARK, 0, (-w/2+.08+q*(.29+k), d/2-.0135, .05)))
    tall = h > 1.8
    cw = min(w-2*t+.006, .9)
    top = h-.05-ch                                                      # lower edge of the control strip
    zc = 1.42 if tall else top+ch/2
    if tall:                                                            # on its own post, where a hand can reach it
        m.join(box(cw+.03, .06, ch+.05, "walnut", .008, (0, d/2-.025, zc))).join(controls(cw).at(0, d/2+.018, zc))
        for s in (-1, 1):
            m.join(rod((s*cw*.4, d/2-.03, .10), (s*cw*.4, d/2-.03, zc-ch/2), .016, BRASS, 10)).join(foot(.016, BRASS).at(s*cw*.4, d/2-.03, .10))
    else:
        m.join(controls(cw).at(0, d/2-.015, zc)).join(box(w-2*t, d-.07, .016, "walnut", 0, (0, -.02, top-.012)))
    m.join(box(w*.7, .012, .012, "lightwarm", 0, (0, d/2-.05, (h-.034 if tall else top-.026))))
    z0, z1 = .10, (h-.07 if tall else top-.03)
    H, W, D = z1-z0, w-2*t-.03, d-.10
    g = _works(kind, W, H, D)
    m.join(g.at(0, -.015, z0))
    zr = z0+min(H*.52, .95)
    m.join(rod((-w/2+t, d/2-.028, zr), (w/2-t, d/2-.028, zr), .010, BRASS, 10))
    for s in (-1, 1):
        m.join(foot(.010, BRASS).turned("y", -90*s).at(s*(w/2-t), d/2-.028, zr))
    if fine():                                                         # name plate hung on the rail
        m.join(box(.17, .004, .045, BRASS, .001, (0, d/2-.012, zr-.040)))
        for s in (-1, 1):
            m.join(tube([(s*.06, d/2-.012, zr-.022), (s*.06, d/2-.012, zr+.006), (s*.06, d/2-.028, zr+.014)], .003, BRASS, 6))
    return m


def _works(kind, W, H, D):
    """The working part of a machine in a W x D x H space standing on the origin."""
    m, back = Mesh(), -D/2-.03
    n = max(1, round(W/(.95 if rich() else 2.4)))
    lines = max(1, round(W/(.95 if rich() else 1.7 if lean() else 1.35)))
    if kind in ("reactor", "drive"):
        r = min(W/n*.36, D*.38)
        for k in range(n):
            x = (k-(n-1)/2)*W/n
            if kind == "reactor":
                vh = H*.80
                m.join(vessel(r, vh, BRASS, COPPER, "lightamber").at(x, 0, 0))
                m.join(lathe([(r*.42, 0), (r*.42, .04), (r*.34, .05)], STEEL, 20).at(x, 0, vh-.035))
                for i in range(3 if W < 1.5 else 5):                    # control rods and their cables
                    a = 2*math.pi*i/(3 if W < 1.5 else 5)+.5
                    px, py = x+r*.24*math.cos(a), r*.24*math.sin(a)
                    m.join(lathe([(r*.09, 0), (r*.09, H*.07), (r*.05, H*.08), (r*.05, H*.11), (0, H*.113)], [DARK, BRASS, STEEL, STEEL], 12).at(px, py, vh+.010))
                    m.join(tube([(px, py, vh+H*.115), (px, py, vh+H*.15), (px*.6+x*.4, back*.6, vh+H*.16), (px*.6+x*.4, back, vh+H*.10)], max(.006, r*.028), HOSE, 8, .05))
                for s in (-1, 1):                                        # coolant round it and back to the hull
                    e = min(r+.055+r*.1, W/n/2-.02)
                    a = r*.10
                    m.join(pipe([(x+s*r*.70, r*.55, .20*vh), (x+s*e, r*.35, .20*vh), (x+s*e, r*.10, .60*vh), (x+s*e, back, .60*vh)], a, COPPER, .05))
                    m.join(pipe([(x+s*r*.72, -r*.45, .12*vh), (x+s*r*.72, back, .12*vh)], a, BRASS, .03))
            else:
                m.join(vessel(r, H*.78, "darkmetal", BRASS, "lightcool").at(x, 0, 0))
                for i in range(9 if rich() else 4 if lean() else 5):                     # field windings
                    z = H*(.10+.040*i)
                    m.join(lathe([(r*.98, z), (r*1.10, z+.004), (r*1.13, z+H*.013), (r*1.10, z+H*.026), (r*.98, z+H*.03)], COPPER, 32).at(x, 0, 0)) if i not in (5, 6) or not rich() else None
                for i in range(3):                                       # bus bars on china insulators
                    px = x+(i-1)*r*.55
                    m.join(lathe([(r*.12, 0), (r*.15, H*.02), (r*.10, H*.03), (r*.15, H*.045), (r*.10, H*.06), (r*.05, H*.07), (0, H*.09)], CHINA, 14).at(px, 0, H*.765))
                    m.join(tube([(px, 0, H*.845), (px, 0, H*.90), (px, back, H*.90)], r*.045+.003, COPPER, 8, .04)).join(ferrule(r*.045+.003).moved(P.between((px, back, H*.90), (px, 0, H*.90))))
    elif kind == "cooler":                                              # radiator core between two tanks, pump in front
        q = min(.05, W*.07)
        for z in (H*.24, H*.90):
            m.join(rod((-W/2+.02, 0, z), (W/2-.02, 0, z), q, BRASS, 20))
            for s in (-1, 1):
                m.join(lathe([(q*1.25, 0), (q*1.25, .016), (q*.6, .028), (0, .030)], COPPER, 18).turned("y", 90*s).at(s*(W/2-.035), 0, z))
        cols, fins = max(5, min(12, round(W/.07))), max(10, min(24, round(H/.05)))
        for k in range(cols):
            x = (k-(cols-1)/2)*(W-.16)/(cols-1)
            m.join(rod((x, 0, H*.24), (x, 0, H*.90), .010, COPPER, 8))
        for k in range(fins):
            m.join(box(W-.10, D*.42, .004, COPPER, 0, (0, 0, H*(.29+.56*k/(fins-1)))))
        pr = min(.075, D*.24)
        m.join(lathe([(pr*.9, 0), (pr, .01), (pr, .16), (pr*.75, .185), (pr*.4, .19), (0, .19)], DARK, 24).turned("y", 90).at(-.05, D*.10, H*.09+.01))
        for a in range(0, 360, 30):
            m.join(box(.13, .004, .012, DARK, 0, (.03, 0, pr+.004)).turned("x", a).at(0, D*.10, H*.09+.01)) if rich() else None
        m.join(lathe([(pr*1.25, 0), (pr*1.25, .05), (pr*.9, .07), (0, .072)], BRASS, 24).turned("y", -90).at(-.05, D*.10, H*.09+.01)).join(box(.24, pr*1.7, .03, STEEL, .005, (.02, D*.10, .015)))
        m.join(pipe([(-.09, D*.10, H*.09+pr), (-.09, D*.10, H*.17), (-W*.34, 0, H*.17), (-W*.34, 0, H*.24-q*.9)], .020, BRASS, .05, (True, True)))
        m.join(pipe([(W*.36, 0, H*.90-q*.2), (W*.36, back, H*.90-q*.2)], .022, BRASS, .03, (False, True)))
        m.join(handwheel(min(.055, W*.09)).turned("x", -90).at(W*.30, D*.12, H*.17)).join(pipe([(W*.30, back, H*.17), (W*.30, D*.12, H*.17)], .018, BRASS, .02, (True, False)))
    elif kind == "shield":                                              # stacked coils on china posts
        r = min(W*.34, D*.40)
        for k in range(n):
            x = (k-(n-1)/2)*W/n
            r = min(W/n*.38, D*.42)
            tb = min(r*.17, H*.026)
            m.join(lathe([(r*1.05, 0), (r*1.05, .025), (r*.5, .035), (r*.42, .06), (r*.36, H*.08), (r*.36, H*.86), (r*.46, H*.88), (r*.46, H*.92), (0, H*.93)], [DARK]*3+["darkmetal"]*3+[BRASS]*2, 28).at(x, 0, 0))
            nc = 8 if rich() else 5 if lean() else 6
            zs = [H*(.14+.66*i/(nc-1)) for i in range(nc)]
            for z in zs:
                m.join(lathe([(r+tb*math.cos(a), z+tb*math.sin(a)) for a in np.linspace(-math.pi, math.pi, 5 if lean() else 7)], COPPER, 32).at(x, 0, 0))
            for a in (45, 135, 225, 315):                                # posts hold every ring
                px, py = x+r*math.cos(math.radians(a)), r*math.sin(math.radians(a))
                m.join(rod((px, py, .02), (px, py, H*.84), tb*.55, CHINA, 10))
            m.join(tube([(x+r, 0, zs[-1]), (x+r+tb, 0, zs[-1]+tb*2), (x+r*.6, back*.7, H*.90), (x+r*.6, back, H*.90)], .010, HOSE, 8, .04)).join(ferrule(.010).moved(P.between((x+r*.6, back, H*.90), (x+r*.6, 0, H*.90))))
            m.join(tube([(x-r, 0, zs[0]), (x-r-tb, 0, zs[0]-tb*2), (x-r*.8, back*.7, H*.07), (x-r*.8, back, H*.07)], .010, HOSE, 8, .04)).join(ferrule(.010).moved(P.between((x-r*.8, back, H*.07), (x-r*.8, 0, H*.07))))
            if fine():
                m.join(lathe([(r*.37, H*.47), (r*.375, H*.48), (r*.375, H*.52), (r*.37, H*.53)], "lightcool", 24).at(x, 0, 0))
    elif kind in ("air", "tanks"):
        k2 = 2*lines if W < 1.5 else 2*lines-1
        r = min(W/k2*.40, D*.36)
        zt = H*.70
        c = IVORY if kind == "air" else COPPER
        for k in range(k2):
            x = (k-(k2-1)/2)*W/k2
            m.join(lathe([(r*.80, 0), (r*.80, .02), (r*.6, .022), (r*.75, r*.25), (r, r*.6), (r, zt*.82), (r*.92, zt*.90), (r*.62, zt*.97), (r*.24, zt), (r*.24, zt+.03)], [DARK]*2+[c]*7, 28).at(x, 0, 0))
            for z in (zt*.28, zt*.66)[lean():]:                                   # straps to the back wall
                m.join(lathe([(r, z-.013), (r+.004, z-.012), (r+.004, z+.012), (r, z+.013)], BRASS, 28).at(x, 0, 0)).join(box(r*.7, abs(back)-r*.80, .024, BRASS, .002, (x, (back-r*.80)/2, z)))
            m.join(box(.045, .045, .05, BRASS, .006, (x, 0, zt+.05))).join(handwheel(min(.04, r*.6)).at(x, 0, zt+.075))
            zp = zt+.05
            m.join(tube([(x, -.02, zp), (x, back*.72, zp), (x, back*.72, H*.93)], .011, BRASS, 8, .04))
            if kind == "tanks" and rich():                              # level glass
                m.join(rod((x, r+.022, zt*.36), (x, r+.022, zt*.58), .007, "lightamber", 8))
                for z in (zt*.34, zt*.60):
                    m.join(box(.024, .034, .02, BRASS, .003, (x, r+.012, z)))
        m.join(pipe([(-W/2, back*.72, H*.93), (W/2, back*.72, H*.93)], .017, BRASS, .02))
        m.join(on_front(gauge(min(.045, W*.09), 70), 0, back*.72+.018, H*.93)) if k2 % 2 == 0 else None
    elif kind == "engines":                                             # fuel manifold: four lines, each with its valve and flange
        k4 = 4 if W < 1.5 or lean() else 6
        q = min(.028+.010*(W > 1.5)+.012*lean(), W*.045)
        for z in (H*.12, H*.86):
            m.join(pipe([(-W/2, -D*.18, z), (W/2, -D*.18, z)], q*1.5, "darkmetal" if z < H/2 else BRASS, .02))
        for k in range(k4):
            x = (k-(k4-1)/2)*W/k4
            c = (BRASS, COPPER)[k % 2]
            m.join(tube([(x, -D*.18, H*.12), (x, D*.08, H*.12+q), (x, D*.08, H*.86-q), (x, -D*.18, H*.86)], q, c, 12, .07))
            for z in (H*.28, H*.70)[:1 if lean() else 2]:                                     # flanged joints
                m.join(lathe([(q, z-.014), (q*1.9, z-.014), (q*1.9, z+.014), (q, z+.014)], STEEL, 18).at(x, D*.08, 0))
                if not lean():
                    m.join(parts.bolts([(x+a, D*.08+b, z+.014) for a, b, _ in parts.round_about(q*1.5, 6 if rich() else 4)], .004, .006, BRASS, False))
            zv = H*(.42 if k % 2 else .54)
            m.join(lathe([(q, zv-q*1.4), (q*1.5, zv-q*.6), (q*1.5, zv+q*.6), (q, zv+q*1.4)], c, 16).at(x, D*.08, 0)).join(handwheel(min(.05, W/k4*.42)).turned("x", -90).at(x, D*.08+q*1.3, zv))
        m.join(on_front(gauge(min(.05, W*.08), 20), 0, -D*.18+q*1.45, H*.86))
    else:                                                                # scanner: sliding trays of instruments
        rows = max(3, min(4 if lean() else 6, round(H/.21)))
        u = H*.94/rows
        for k in range(rows):
            z = .012+k*u+u/2
            m.join(box(W, D*.80, u-.014, DARK, .004, (0, -.01, z)))
            for s in (-1, 1):                                            # runners in the cabinet's sides
                m.join(box(.026, D*.74, .014, STEEL, 0, (s*(W/2+.007), -.01, z)))
            y = D*.40-.01
            m.join(box(W-.02, .010, u-.03, pal("#8B8576", .4, .5), .003, (0, y+.004, z)))
            for s in (-1, 1):
                m.join(tube([(s*(W/2-.035), y+.006, z-u*.26), (s*(W/2-.035), y+.036, z-u*.26), (s*(W/2-.035), y+.036, z+u*.26), (s*(W/2-.035), y+.006, z+u*.26)], .005, BRASS, 5, .008))
            y += .010
            if k % 3 == 0:                                               # a round trace tube
                q = min(.060, u*.34)
                m.join(on_front(lathe([(q*1.2, 0), (q*1.2, .010), (q, .012), (q, .004)], BRASS, 24).join(lathe([(q, .004), (0, .010)], pal("#12352B", .15), 24)), -W*.18, y, z))
                m.join(tube([(-W*.18+q*.8*a, y+.0125, z+q*.4*math.sin(a*7)*(1-a*a)) for a in np.linspace(-1, 1, 17)], .0018, "lightgreen", 6))
            elif k % 3 == 1:
                m.join(on_front(gauge(min(.045, u*.28), 100), -W*.24, y, z)).join(on_front(gauge(min(.045, u*.28), 20), -W*.06, y, z))
            else:
                for j in range(9):
                    m.join(box(W*.40, .005, .005, BLACK, 0, (-W*.12, y, z-u*.24+j*u*.06)))
            for j in range(4):
                m.join(on_front(lathe([(.011, 0), (.010, .014), (0, .015)], BRASS, 12), W*(.12+.075*j), y, z-u*.16))
                m.join(on_front(lathe([(.006, 0), (.005, .004), (0, .005)], "lightgreen" if (j+k) % 4 else "lightamber", 8), W*(.12+.075*j), y, z+u*.14))
    return m
