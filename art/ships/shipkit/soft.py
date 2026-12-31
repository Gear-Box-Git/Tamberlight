"""Beds, bedding, curtains and the fittings that hold them. Metres, Z up.

Bedding is laid over the mattress by moving out from its surface, so a blanket can fold and sag but never sink in.
"""
import math
import numpy as np
from .mesh import Mesh, fine, seg
from . import prims as P
from .mats import DARK, STEEL, pal

CHROME = pal("#B9B8B4", .2, 1)
ROUND = .035                                             # edge radius of a mattress


def _grid(rows, mat, uv=None, close=False):
    """Smooth surface through rows of points, facing the side where rows x columns points."""
    n, w = len(rows), len(rows[0])
    v = [p for r in rows for p in r]
    c = w if close else w-1
    f = [(j*w+i, j*w+(i+1) % w, (j+1)*w+(i+1) % w, (j+1)*w+i) for j in range(n-1) for i in range(c)]
    return Mesh().add(v, f, mat, uvs=None if uv is None else [q for r in uv for q in r], smooth=True)


def _crown(x, y, w, l, crown):
    a, b = w/2-ROUND, l/2-ROUND                          # nothing at the rim, where the rounded edge begins
    return crown*max(0, 1-(x/a)**4)*max(0, 1-(y/b)**4)


def mattress(w, l, h=.13, mat="linen", crown=.012, r=ROUND):
    """Mattress in a fitted sheet, standing on z = 0, `w` across X and `l` along Y."""
    n = 5
    rings = [(.012, 0), (0, .012), (0, h-r)]+[(r*(1-math.cos(t)), h-r+r*math.sin(t)) for t in np.linspace(0, math.pi/2, n)[1:]]
    corner = [math.radians(a) for a in np.linspace(0, 90, 5)]
    def outline(d, z):
        a, b, q = w/2-d, l/2-d, max(.045-d*.6, .004)
        out = []
        for cx, cy, s in ((1, 1, 0), (-1, 1, 90), (-1, -1, 180), (1, -1, 270)):
            for t in corner:
                t = t+math.radians(s)
                out.append((cx*(a-q)+q*math.cos(t), cy*(b-q)+q*math.sin(t), z))
        return out
    rows = [outline(d, z) for d, z in rings]
    m = _grid(rows, mat, close=True)
    # the top: a grid whose rim is the last ring's straight box
    nx, ny = 7, 13
    a, b = w/2-r, l/2-r
    top = []
    for j in range(ny):
        y = b*(2*j/(ny-1)-1)
        top.append([(a*(2*i/(nx-1)-1), y, h+_crown(a*(2*i/(nx-1)-1), y, w, l, crown)-(.0006 if j in (0, ny-1) or i in (0, nx-1) else 0)) for i in range(nx)])
    return m.join(_grid(top, mat))


def cushion(w, d, h, mat="leather", buttons=(2, 1), crown=.022, pipe=None, r=.030):
    """Upholstered cushion standing on z = 0, `w` along X and `d` along Y: bulging sides, piped seams, buttons pulled into the top.
    For a back rest turn it up on its edge. pipe: material of the piping, or the same as the cover."""
    pipe = pipe or mat
    n = 4 if fine() else 2
    def outline(e, z, q):
        a, b, out = w/2-e, d/2-e, []
        for cx, cy, s in ((1, 1, 0), (-1, 1, 90), (-1, -1, 180), (1, -1, 270)):
            for t in np.radians(np.linspace(0, 90, n)+s):
                out.append((cx*(a-q)+q*math.cos(t), cy*(b-q)+q*math.sin(t), z))
        return out
    seam = (.012, h-.012)
    rings = [(.016, 0, .030), (.005, .004, .034), (.004, seam[0], .036), (0, h*.35, .040), (0, h*.65, .040), (.004, seam[1], .036), (.012, h-.001, .030), (.026, h+.004, .018), (r+.014, h+.007, .006)]
    m = _grid([outline(e, z, q) for e, z, q in rings], mat, close=True)
    a, b, nx, ny = w/2-r-.014, d/2-r-.014, 9, 9
    at = [((2*(i+.5)/buttons[0]-1)*w/2*.92, (2*(j+.5)/buttons[1]-1)*d/2*.92) for i in range(buttons[0]) for j in range(buttons[1])]
    # lines of the grid crowd in round each button, so its dimple is round and deep
    def lines(half, k, spots):
        base = list(np.linspace(-half, half, k))
        for s in sorted(set(spots)):
            j = int(np.argmin([abs(q-s) for q in base]))
            base[j] = s
        return base
    xs, ys = lines(a, nx, [x for x, _ in at]), lines(b, ny, [y for _, y in at])
    def z(x, y):
        up = crown*(1-(x/a)**4)*(1-(y/b)**4)
        for bx, by in at:
            q = math.hypot(x-bx, y-by)
            up -= (up+.010)*math.exp(-(q/.030)**2)+.006*math.exp(-(q/.10)**2)*(1-(x/a)**4)*(1-(y/b)**4)
        return h+.007+up*(abs(x) < a-1e-9 and abs(y) < b-1e-9)
    m.join(_grid([[(x, y, z(x, y)) for x in xs] for y in ys], mat))
    if fine():
        for x, y in at:
            m.join(P.lathe([(.0125, -.003), (.0120, .001), (.0070, .0035), (0, .004)], pipe, 7).at(x, y, z(x, y)+.001))
        for k in seam:
            loop = outline(.003, k, .036)
            m.join(P.tube(loop+[loop[0]], .0042, pipe, 5))
    return m


class Bed:
    """The shape of a made bed. Lay covers on it with `cover`. Same sizes as the mattress, head to +Y."""

    def __init__(self, w, l, h=.13, crown=.012, r=ROUND, seed=0):
        self.w, self.l, self.h, self.crown, self.r = w, l, h, crown, r
        g = np.random.default_rng(seed)
        self.waves = [(a, 2*math.pi/k, g.uniform(-1.1, 1.1)+(0 if i % 2 else math.pi/2), g.uniform(0, 6.28), g.uniform(0, 6.28))
                      for i, (a, k) in enumerate(((.020, .62), (.013, .40), (.011, .27), (.006, .16)))]

    def fold(self, s, y):
        """How far the cloth stands off the sheet: never below zero, flat where it is tucked in."""
        out = 0
        for a, k, turn, p, q in self.waves:
            t = k*(s*math.cos(turn)+y*math.sin(turn))+p+.9*math.sin(3.1*s+2.3*y+q)
            out += a*((1+math.sin(t))/2)**2
        return out

    def _path(self, low, high, open_to):
        """Points across the bed from the open side (-X) to the wall: core point, normal and distance run."""
        w, h, r = self.w/2, self.h, self.r
        out = []
        for z in np.linspace(open_to, h-r, max(2, 2+int((h-r-open_to)/.05))):
            out.append((-(w-r), z, -1, 0))
        out += [(-(w-r), h-r, -math.cos(t), math.sin(t)) for t in np.linspace(0, math.pi/2, 4)[1:-1]]
        nx = max(8, round((2*w-2*r)/.050))
        out += [(x, h-r, 0, 1) for x in np.linspace(-(w-r), w-r, nx)]
        out += [(w-r, h-r, math.sin(t), math.cos(t)) for t in np.linspace(0, math.pi/2, 4)[1:-1]]
        out += [(w-r, z, 1, 0) for z in (h-r, max(high, .01))]
        return out

    def cover(self, y0, y1, mat, lift=.010, open_to=.02, foot=True, both=False, edge=.012, seed=1):
        """Cloth from y0 (towards the foot) to y1. lift: how far it lies off the sheet. open_to: height its open side
        reaches; below zero it hangs down past the mattress. foot: wrap it over the end of the mattress."""
        w, l, h, r = self.w, self.l, self.h, self.r
        path = self._path(None, .02, open_to)
        g = np.random.default_rng(seed)
        ph = g.uniform(0, 6.28, 3)
        end = -(l/2-r)
        ys = [(y, 0.0) for y in np.linspace(max(y0, end), y1, max(3, round((y1-max(y0, end))/.062)))]
        if foot:
            ys = [(end, a) for a in np.linspace(math.pi/2, 0, 5)[:-1]]+ys
        def point(q, y, phi, extra):
            x, z, nx, nz = q
            s = x+nx*z                                    # something that runs on across the edge
            n = np.array([nx*math.cos(phi), -math.sin(phi), nz*math.cos(phi)])
            side = min(1, max(0, (w/2-abs(x))/.16)) if nz > .5 else 0
            o = lift+self.fold(x, y)*(.18+.82*side*side*(3-2*side))*math.cos(phi)
            if nz < .1 and nx < 0 and open_to < 0:        # the hanging side swings out in soft folds
                d = min(1, (h-z)/max(.05, h-open_to))
                o += .020*d*(1+math.sin(17*y+ph[0]+.8*math.sin(6*y+ph[1])))
            o = -.002 if extra is None else o+extra       # None: right down on the sheet
            top = _crown(x, y, w, l, self.crown) if nz > .99 and phi == 0 else 0
            hem = .008*math.sin(7*x+ph[2]) if phi == 0 and y > y1-.01 else 0
            return tuple(np.array([x, y+hem, z+top])+(r+o)*n)
        rows = [[point(q, y, phi, 0) for q in path] for y, phi in ys]
        run = np.cumsum([0]+[math.dist(a, b) for a, b in zip(rows[-1], rows[-1][1:])])
        along = np.cumsum([0]+[math.dist(a[len(a)//2], b[len(b)//2]) for a, b in zip(rows, rows[1:])])
        size = .4
        uv = [[(u/size, t/size) for u in run] for t in along]
        m = _grid(rows, mat, uv)
        # a rounded lip along the head edge, tucked back under itself
        y, phi = ys[-1]
        lip = []
        for a in np.linspace(0, math.pi, 5):
            lip.append([point(q, y+edge*.5*math.sin(a), phi, -min(edge, lift*.9)*(1-math.cos(a))/2) for q in path])
        lip.append([point(q, y-.004, phi, None) for q in path])
        m.join(_grid(lip, mat, [[(u/size, (along[-1]+.004*k)/size) for u in run] for k in range(6)]))
        if not foot:                                      # and its other edge, turned under the same way
            y, phi = ys[0]
            lip = [[point(q, y-edge*.5*math.sin(a), phi, -min(edge, lift*.9)*(1-math.cos(a))/2) for q in path] for a in np.linspace(math.pi, 0, 5)]
            m.join(_grid(lip, mat, [[(u/size, (.004*k)/size) for u in run] for k in range(5)]))
        if both:                                          # hanging cloth is seen from behind and from its edge
            n = 1+next(i for i, q in enumerate(path) if q[3] > .9)
            back = [[point(q, y, phi, -.006) for q in path[:n]] for y, phi in ys]
            m.join(_grid(back, mat, [r_[:n] for r_ in uv]).flipped())
            m.join(_grid([[r_[0] for r_ in back], [r_[0] for r_ in rows]], mat, [[(0, t/size) for t in along]]*2))
            for e, flip in ((0, False),):
                q = _grid([rows[e][:n], back[e]], mat, [uv[e][:n]]*2)
                m.join(q)
        return m


def bedding(w, l, blanket, h=.13, open_to=.02, seed=0, head=.42, both=False, sheet="linen", puff=.12):
    """A whole made bed on z = 0, head to +Y and open side to -X: mattress, blanket, turned-down sheet and pillow."""
    from . import borrow
    bed = Bed(w, l, h, seed=seed)
    top = l/2-head
    m = mattress(w, l, h, sheet)
    m.join(bed.cover(-l/2, top, blanket, .012, open_to, both=both, seed=seed))
    m.join(bed.cover(top-.17, top+.016, sheet, .021, open_to, foot=False, both=both, edge=.02, seed=seed))
    g = np.random.default_rng(seed+50)
    pw = min(.56, w-.12)
    q = borrow.prop("pillow", (pw, puff, min(.36, head-.07)), seed=seed+3, dent=.12, swap={"cloth": sheet})
    return m.join(q.turned("z", g.uniform(-4, 4)).at(0, l/2-head/2+.02, h+.010))


def curtain(w, h, pleats=6, mat="canvas", amp=.024, seed=0, rail=.010, drop=.045, ring=CHROME):
    """Curtain drawn to `w` wide under a rail along X at z = 0. Rings and hooks included; the hem is at z = -h."""
    g = np.random.default_rng(seed)
    ph, q = g.uniform(0, 6.28), g.uniform(-.5, .5, pleats+1)
    k = 8 if fine() else 4
    nu = pleats*k+1
    ts = [0, .03, .12, .35, .65, .965, 1]
    def sheet(off):
        rows = []
        for t in ts:
            open_, row = .45+.55*min(1, t*2.2), []
            for i in range(nu):
                a = 2*math.pi*i/k
                j = i/k
                wob = float(np.interp(j, range(pleats+1), q))
                x = (i/(nu-1)-.5)*w-.012*open_*math.sin(2*a)+.012*t*wob
                y = amp*open_*(math.sin(a)*(1+.35*wob*t)+.18*t*math.sin(a*.5+ph+2*t))
                row.append((x, y, -drop-(h-drop)*t))
            rows.append(row)
        out = []
        for row, t in zip(rows, ts):
            r = np.asarray(row)
            d = np.gradient(r[:, :2], axis=0)
            n = np.c_[d[:, 1], -d[:, 0]]/np.maximum(np.linalg.norm(d, axis=1), 1e-9)[:, None]
            thick = off*(1.9 if t in (0, .03, .965, 1) else 1)
            out.append([(x+a*thick, y+b*thick, z) for (x, y, z), (a, b) in zip(row, n)])
        return out
    flat = np.cumsum([0]+[math.hypot(2*math.pi*amp/k*1.3, w/(nu-1))]*(nu-1))/.4
    uv = [[(u, t*h/.4) for u in flat] for t in ts]
    a, b = sheet(.0016), sheet(-.0016)
    m = _grid(a, mat, uv).flipped().join(_grid(b, mat, uv))
    for e, turn in ((0, False), (-1, True)):             # top and hem
        s = _grid([a[e], b[e]], mat, [uv[e]]*2)
        m.join(s.flipped() if turn else s)
    for e, turn in ((0, True), (-1, False)):
        s = _grid([[r[e] for r in a], [r[e] for r in b]], mat, [[r[e] for r in uv]]*2)
        m.join(s.flipped() if turn else s)
    m.f = [(f, x, True, u) for f, x, _, u in m.f]
    for j in range(pleats+1):
        x = (j/pleats-.5)*w
        R = rail+.0045
        m.join(P.lathe([(R-.0025, 0), (R, -.0025), (R+.0025, 0), (R, .0025), (R-.0025, 0)], ring, 12).turned("y", 90).turned("x", float(g.uniform(-9, 9))).at(x, 0, -.003))
        m.join(P.tube([(x, 0, -R-.004), (x, -.004, -R-.013), (x, 0, -drop-.008)], .0016, ring, 5))
    return m


def rail(length, r=.010, stand=.05, mat=CHROME, middle=False):
    """Curtain rail along X at y = 0, z = 0, on brackets that reach back to a wall face at y = `stand`."""
    m = P.tube([(-length/2, 0, 0), (length/2, 0, 0)], r, mat, 14)
    for x in (-length/2, length/2):
        m.join(P.cyl(r*1.5, .012, mat, 14, bevel=.002).turned("y", 90).at(x-.006, 0, 0))
    for x in (-length/2+.015, length/2-.015)+((0,) if middle else ()):
        m.join(P.tube([(x, 0, 0), (x, stand, 0)], .006, mat, 8))
        m.join(P.box(.026, .005, .056, mat, .002, (x, stand-.0025, 0)))
        for z in (-.019, .019):
            m.join(P.cyl(.004, .003, DARK, 8).turned("x", 90).at(x, stand-.005, z))
    return m


def grab(length=.25, stand=.06, r=.012, mat=CHROME, plate=(.058, .026), screws=True, bend=.04):
    """Grab handle along X standing out along +Z, on plates screwed down at z = 0."""
    h, b = length/2, min(bend, stand*.75, length/3)
    pts = [(-h, 0, .004)]
    n = 5 if fine() else 2
    pts += [(-h+b-b*math.cos(a), 0, stand-b+b*math.sin(a)) for a in np.linspace(0, math.pi/2, n)]
    pts += [(h-b+b*math.sin(a), 0, stand-b+b*math.cos(a)) for a in np.linspace(0, math.pi/2, n)]
    m = P.tube(pts+[(h, 0, .004)], r, mat, 12)
    for x in (-h, h):
        m.join(P.box(plate[0], plate[1], .005, mat, .002, (x, 0, .0025)))
        m.join(P.lathe([(r+.005, .004), (r-.001, .011)], mat, 12).at(x, 0, 0))
        if screws and fine():
            for s in (-1, 1):
                m.join(P.cyl(.0042, .002, DARK, 8).at(x+s*(plate[0]/2-.008), 0, .0045))
    return m


def shelf(w, d=.15, lip=.05, mat="wood", metal=STEEL):
    """Wall shelf with its top at z = 0, back on y = 0, a rail to stop things sliding off, ends and brackets."""
    m = P.box(w, d, .016, mat, .003, (0, -d/2, -.008))
    for s in (-1, 1):
        m.join(P.box(.012, d, lip+.05, mat, .003, (s*(w/2+.006), -d/2, (lip+.05)/2-.016)))
        m.join(P.box(.018, d*.72, .004, metal, 0, (s*w*.32, -d*.37, -.018)))
        m.join(P.box(.018, .004, .07, metal, 0, (s*w*.32, -.002, -.052)))
        m.join(P.rod((s*w*.32, -.004, -.075), (s*w*.32, -d*.66, -.02), .004, metal, 6))
    return m.join(P.tube([(-w/2, -d+.008, lip), (w/2, -d+.008, lip)], .005, metal, 8))
