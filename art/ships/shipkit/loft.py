"""Hulls made by sweeping a rounded section from tail to nose, with real holes and matching doors."""
import math
import numpy as np
from .mesh import Mesh, detail


def pchip(xs, ys):
    """Smooth curve through points that never overshoots them."""
    x, y = np.asarray(xs, float), np.asarray(ys, float)
    h = np.diff(x)
    d = np.diff(y) / h
    m = np.zeros_like(y)
    m[0], m[-1] = d[0], d[-1]
    for i in range(1, len(x) - 1):
        if d[i-1] * d[i] > 0:
            w1, w2 = 2*h[i] + h[i-1], h[i] + 2*h[i-1]
            m[i] = (w1 + w2) / (w1/d[i-1] + w2/d[i])

    def f(q):
        q = np.clip(q, x[0], x[-1])
        i = np.clip(np.searchsorted(x, q) - 1, 0, len(h) - 1)
        t = (q - x[i]) / h[i]
        return ((1+2*t)*(1-t)**2*y[i] + t*(1-t)**2*h[i]*m[i]
                + t*t*(3-2*t)*y[i+1] + t*t*(t-1)*h[i]*m[i+1])
    return f


class Hull:
    """stations: rows of (s, half_width, z_bottom, z_top, z_widest, n_top, n_bottom).

    s runs from the tail (0) to the nose. n is the corner sharpness: 2 is an ellipse, 6 is
    nearly a box. q goes round the section by distance: 0 belly, 0.25 starboard side,
    0.5 roof, 0.75 port side, 1 belly again. origin_s is where s sits at y = 0.
    """

    cuts = ()                   # colour areas, see colour_area. Here, because some makers' hulls have their own __init__

    def __init__(self, stations, origin_s, round_nose=0.0):
        a = np.asarray(stations, float)
        self.s0, self.s1 = a[0, 0], a[-1, 0]
        self.o = origin_s
        self.fn = [pchip(a[:, 0], a[:, k]) for k in range(1, 7)]
        self.round_nose = round_nose
        self._cache = {}

    def colour_area(self, mat, *fields, side=0):
        """Colour part of the painted skin with a clean edge, cut into the mesh instead of the picture.
        fields: functions (s, z) that are above 0 inside the area; all must be. The first area to claim a spot keeps it.
        side: 1 for starboard only, -1 for port only.
        mat: "paint:#RRGGBB" tints the painted picture, any other material replaces it."""
        self.cuts = [*self.cuts, (mat, fields, side)]

    def _cut(self, corners):
        """Split one face. corners: (s, q, point). Gives (material or None, corners)."""
        todo, done = [corners], []
        port = sum(c[1] for c in corners)/len(corners) > .5
        for mat, fields, side in self.cuts:
            if side and (side < 0) != port:
                continue
            rest = []
            for poly in todo:
                for f in fields:
                    a = [f(s, p[2]) for s, _, p in poly]
                    if min(a) >= -1e-6:
                        continue
                    if max(a) <= 1e-6:
                        rest.append(poly)
                        poly = None
                        break
                    ins, outs = [], []
                    for i, c in enumerate(poly):
                        j = (i+1) % len(poly)
                        if a[i] >= 0:
                            ins.append(c)
                        if a[i] <= 0:
                            outs.append(c)
                        if a[i]*a[j] < 0:
                            t = a[i]/(a[i]-a[j])
                            d = poly[j]
                            n = (c[0]+(d[0]-c[0])*t, c[1]+(d[1]-c[1])*t, tuple(u+(w-u)*t for u, w in zip(c[2], d[2])))
                            ins.append(n)
                            outs.append(n)
                    rest.append(outs)
                    poly = ins
                if poly:
                    done.append((mat, poly))
            todo = rest
        return done+[(None, p) for p in todo]

    def tile_uv(self, s, q, size=1.6):
        """Texture place for a tiling material laid along the hull, whole across the keel."""
        return (s/size, (q if q <= .5 else q-1)*self.perimeter((self.s0+self.s1)/2)/size)

    def params(self, s):
        w, zb, zt, zm, nt, nb = (float(f(s)) for f in self.fn)
        if self.round_nose:
            t = (s - (self.s1 - self.round_nose)) / self.round_nose
            if t > 0:
                k = math.sqrt(max(0.0, 1 - t*t))
                w, zb, zt = w*k, zm + (zb-zm)*k, zm + (zt-zm)*k
        return w, zb, zt, zm, nt, nb

    def _half(self, s):
        key = round(s, 5)
        if key not in self._cache:
            w, zb, zt, zm, nt, nb = self.params(s)
            a = np.linspace(-math.pi/2, math.pi/2, 361)
            c, sn = np.cos(a), np.sin(a)
            n = np.where(a > 0, nt, nb)
            x = w * np.abs(c) ** (2/n)
            z = zm + np.where(a > 0, zt-zm, zm-zb) * np.sign(sn) * np.abs(sn) ** (2/n)
            x[0] = x[-1] = 0
            d = np.r_[0, np.cumsum(np.hypot(np.diff(x), np.diff(z)))]
            self._cache[key] = (x, z, d / max(d[-1], 1e-9), d[-1])
        return self._cache[key]

    def point(self, s, q, out=0.0):
        """Point on the skin; out pushes it outwards (negative is inwards)."""
        x, z, d, _ = self._half(s)
        side = 1 if q <= 0.5 else -1
        t = 2*q if q <= 0.5 else 2*(1-q)
        px, pz = float(np.interp(t, d, x)), float(np.interp(t, d, z))
        if out:
            e = 0.004
            ax, az = np.interp(max(0, t-e), d, x), np.interp(max(0, t-e), d, z)
            bx, bz = np.interp(min(1, t+e), d, x), np.interp(min(1, t+e), d, z)
            tx, tz = bx-ax, bz-az
            ln = math.hypot(tx, tz) or 1
            px, pz = px + out*tz/ln, pz - out*tx/ln
        return (side*px, s - self.o, pz)

    def perimeter(self, s):
        return 2 * self._half(s)[3]

    def q_at(self, s, z, port=False):
        """q where the side of the hull is at height z."""
        x, zz, d, _ = self._half(s)
        t = float(np.interp(z, zz, d)) / 2
        return 1 - t if port else t

    def half_width(self, s, z, inset=0.0):
        """Hull half width at height z, for fitting rooms inside."""
        x, zz, _, _ = self._half(s)
        if z < zz[0] or z > zz[-1]:
            return 0.0
        return float(np.interp(z, zz, x)) - inset

    def lines(self, step, extra=(), lo=None, hi=None):
        """Even spacing plus the exact edges you need, without slivers."""
        lo, hi = self.s0 if lo is None else lo, self.s1 if hi is None else hi
        n = max(1, round((hi-lo)/step))
        keep = sorted({round(e, 5) for e in list(extra) + [lo, hi] if lo <= e <= hi})
        out = list(keep)
        for v in np.linspace(lo, hi, n+1):
            if min(abs(v-k) for k in keep) > step*0.3:
                out.append(round(float(v), 5))
        return sorted(out)

    def qlines(self, count, extra=()):
        h = Hull.__new__(Hull)
        return Hull.lines(h, 1/count, extra, 0.0, 1.0)

    def skin(self, s_lines, q_lines, mat, uv=None, holes=(), out=0.0):
        """The skin as a grid. holes are (s0, s1, q0, q1) and must lie on the lines.
        mat is a name or a function (s, q) -> name. uv is a function (s, q) -> (u, v)."""
        m = Mesh()
        idx = {}
        eps = 1e-6
        verts, faces, uvs, fm = [], [], [], []

        def vid(i, j):
            if (i, j) not in idx:
                idx[i, j] = len(verts)
                verts.append(self.point(s_lines[i], q_lines[j], out))
            return idx[i, j]
        for i in range(len(s_lines)-1):
            sm = (s_lines[i]+s_lines[i+1])/2
            for j in range(len(q_lines)-1):
                qm = (q_lines[j]+q_lines[j+1])/2
                if any(a-eps < sm < b+eps and c-eps < qm < d+eps for a, b, c, d in holes):
                    continue
                cor = [(i, j), (i+1, j), (i+1, j+1), (i, j+1)]
                ids = [vid(*c) for c in cor]
                keep = [k for k in range(4)
                        if np.linalg.norm(np.subtract(verts[ids[k]], verts[ids[k-1]])) > 1e-6]
                if len(keep) < 3:
                    continue
                faces.append([ids[k] for k in keep])
                fm.append(mat(sm, qm) if callable(mat) else mat)
                uvs.append([uv(s_lines[cor[k][0]], q_lines[cor[k][1]]) for k in keep] if uv else None)
        base = len(m.v)
        m.v.extend(verts)
        for f, mm, u in zip(faces, fm, uvs):
            m.f.append((tuple(base+k for k in f), mm, True, u))
        return self._coloured(m, s_lines, q_lines, idx, base, uv) if getattr(self, "cuts", ()) and mat == "paint" else m    # some borrow this without being a Hull

    def _coloured(self, m, s_lines, q_lines, idx, base, uv):
        at = {base+k: (s_lines[i], q_lines[j]) for (i, j), k in idx.items()}
        spots = {}
        out = []
        for ids, mat, smooth, u in m.f:
            pieces = self._cut([(*at[k], m.v[k]) for k in ids])
            if len(pieces) == 1 and pieces[0][0] is None:
                out.append((ids, mat, smooth, u))
                continue
            near = {tuple(round(c, 5) for c in m.v[k]): k for k in ids}
            for new, poly in pieces:
                face = []
                for s, q, p in poly:
                    key = tuple(round(float(c), 5) for c in p)
                    k = near.get(key, spots.get(key))
                    if k is None:
                        k = spots[key] = len(m.v)
                        m.v.append(tuple(map(float, p)))
                    if k not in [f[0] for f in face]:
                        face.append((k, s, q))
                if len(face) < 3:
                    continue
                where = uv if (new or mat).startswith("paint") else self.tile_uv
                out.append((tuple(f[0] for f in face), new or mat, smooth, [where(f[1], f[2]) for f in face] if where else None))
        m.f = out
        return m

    def patch(self, s0, s1, q0, q1, mat, uv=None, thick=0.06, gap=0.008, step=0.5, inner="lining", edge=None):
        """A door or panel cut from the skin: outside face, inside face and edges."""
        gq = gap / self.perimeter((s0+s1)/2)
        a, b, c, d = s0+gap, s1-gap, q0+gq, q1-gq
        step = step * (1, 2, 4)[detail()]
        sl = list(np.linspace(a, b, max(2, round((b-a)/step)+1)))
        nq = max(2, round((d-c)*self.perimeter((s0+s1)/2)/step)+1)
        ql = list(np.linspace(c, d, nq))
        m = self.skin(sl, ql, mat, uv)
        m.join(self.skin(sl, ql, inner, None, out=-thick).flipped())
        ring = [(s, c) for s in sl] + [(b, q) for q in ql[1:]] + [(s, d) for s in sl[-2::-1]] + [(a, q) for q in ql[-2:0:-1]]
        n = len(ring)
        vs = [self.point(*p) for p in ring] + [self.point(*p, -thick) for p in ring]
        m.add(vs, [(n+k, n+(k+1) % n, (k+1) % n, k) for k in range(n)], edge or inner)
        return m

    def jamb(self, s0, s1, q0, q1, depth, mat, step=0.5):
        """The four inside faces of a hole, so the hull looks thick."""
        step = step * (1, 2, 4)[detail()]
        sl = list(np.linspace(s0, s1, max(2, round((s1-s0)/step)+1)))
        ql = list(np.linspace(q0, q1, max(2, round((q1-q0)*self.perimeter((s0+s1)/2)/step)+1)))
        ring = [(s, q0) for s in sl] + [(s1, q) for q in ql[1:]] + [(s, q1) for s in sl[-2::-1]] + [(s0, q) for q in ql[-2:0:-1]]
        n = len(ring)
        vs = [self.point(*p) for p in ring] + [self.point(*p, -depth) for p in ring]
        return Mesh().add(vs, [(k, (k+1) % n, n+(k+1) % n, n+k) for k in range(n)], mat)
