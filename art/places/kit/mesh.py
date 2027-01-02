"""Mesh building in numpy. Metres, +Y up, -Z forward, right-handed (the game's own axes).

A Mesh collects triangles per material name. Triangle winding is fixed on export from the
vertex normals, so builders only have to get normals right.
"""
import functools
import math
import os

import mapbox_earcut
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.ttLib import TTFont

from art.print import sheet as paper

FONTS = os.path.join(os.path.dirname(__file__), "..", "fonts")
SANS = "BarlowCondensed-SemiBold.ttf"
SERIF = "VollkornSC-Bold.ttf"
I3 = np.eye(3)


def rx(deg):
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return np.array([[1, 0, 0], [0, c, -s], [0, s, c]], float)


def ry(deg):
    """Positive turns left seen from above (+Z towards +X)."""
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]], float)


def rz(deg):
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]], float)


def align_y(d):
    """Rotation taking +Y to direction d."""
    d = np.asarray(d, float)
    d = d / np.linalg.norm(d)
    ref = np.array([0, 0, 1.0]) if abs(d[2]) < 0.9 else np.array([1.0, 0, 0])
    x = np.cross(d, ref)
    x /= np.linalg.norm(x)
    return np.column_stack([x, d, np.cross(x, d)])


def _rgb(c):
    if isinstance(c, str):
        c = c.lstrip("#")
        c = [(int(c[i:i + 2], 16) / 255) ** 2.2 for i in (0, 2, 4)]
    elif np.isscalar(c):
        c = [c, c, c]
    return np.asarray(c, float)


def half_size(size, at):
    """Half of a solid box's size. Stops the build at the line that made a flat or inside-out box."""
    if min(size) <= 0:
        raise ValueError(f"solid box at {tuple(at)} has size {tuple(size)}: every side must be above zero")
    return np.asarray(size, float) / 2


def open_rings(t, skip=None):
    """The round open ends, 6 to 120 mm in radius, of what the triangles t (N, 3, 3) draw: (points round it, middle, the way out).
    `skip` marks triangles that are not to count."""
    skip = np.zeros(len(t), bool) if skip is None else skip
    _, at = np.unique(np.round(t.reshape(-1, 3) * 2000).astype(int), axis=0, return_inverse=True)
    tri = at.reshape(-1, 3)
    e = np.sort(np.vstack([tri[:, [0, 1]], tri[:, [1, 2]], tri[:, [2, 0]]]), axis=1)
    owner, across = np.tile(np.arange(len(tri)), 3), np.concatenate([tri[:, 2], tri[:, 0], tri[:, 1]])
    where = np.zeros((at.max() + 1, 3))
    where[at.ravel()] = t.reshape(-1, 3)
    _, first, many = np.unique(e, axis=0, return_index=True, return_counts=True)
    first = first[many == 1]
    first = first[~skip[owner[first]] & (e[first, 0] != e[first, 1])]
    if not len(first):
        return
    a, b = e[first].T
    _, ring = connected_components(coo_matrix((np.ones(len(a)), (a, b)), shape=(len(where),) * 2), directed=False)
    order = np.argsort(ring[a], kind="stable")
    for k in np.split(order, np.flatnonzero(np.diff(ring[a][order])) + 1):
        p = where[np.unique(e[first[k]])]
        c = p.mean(0)
        r = np.linalg.norm(p - c, axis=1)
        if not (5 <= len(k) == len(p) <= 40) or not 0.006 < r.max() < 0.12 or r.max() > 1.6 * r.min():
            continue
        way = np.linalg.svd(p - c)[2][2]
        back = (where[across[first[k]]] - c).mean(0) @ way
        if abs(back) >= 0.01:  # less is a flat ring, such as one painted on a sign
            yield p, c, -np.sign(back) * way


def text_width(s, size, font=SANS, track=0.0):
    """How wide Mesh.text() writes `s`, in metres."""
    return _layout(s, font, track)[1] * size / _font(font)[2]


def noted(text):
    """Wraps a text() so that the mesh remembers what was written and where, for writing.py to hold against what it stands on."""
    def write(self, mat, s, size, at=(0, 0, 0), rot=I3, depth=0.004, font=SANS, align="c", color=1.0, track=0.0):
        words, self.words = self.words, []  # a kit's own text() may call this one
        try:
            text(self, mat, s, size, at, rot, depth, font, align, color, track)
        finally:
            self.words = words
        wide = text_width(s, size, font, track)
        left = {"l": 0.0, "c": -wide / 2, "r": -wide}[align]
        words.append((s, size, left, left + wide, depth, np.asarray(at, float), np.asarray(rot, float)))
        return self
    return write


class Mesh:
    words = ()

    def __init__(self):
        self.words = []  # (words, height of a capital, left, right, depth, at, axes as columns)
        self.parts = {}  # material -> list of (pos, nrm, uv, col, idx)
        self.col = []    # colliders: (centre, half, rot3x3)

    # ---- raw -------------------------------------------------------------
    def add(self, mat, pos, nrm, uv, idx, color=1.0):
        pos = np.asarray(pos, float).reshape(-1, 3)
        col = np.broadcast_to(_rgb(color), pos.shape) if np.ndim(color) < 2 else np.asarray(color, float)
        self.parts.setdefault(mat, []).append(
            (pos, np.asarray(nrm, float).reshape(-1, 3), np.asarray(uv, float).reshape(-1, 2), col,
             np.asarray(idx, int).reshape(-1, 3)))
        return self

    def merge(self, other, at=(0, 0, 0), rot=I3, scale=1.0, col=True, tint=1.0):
        at, s = np.asarray(at, float), np.broadcast_to(np.asarray(scale, float), 3)
        t = _rgb(tint)
        for m, ps in other.parts.items():
            for p, n, uv, c, i in ps:
                n2 = (n / s) @ rot.T
                n2 /= np.maximum(np.linalg.norm(n2, axis=1, keepdims=True), 1e-9)
                self.parts.setdefault(m, []).append(((p * s) @ rot.T + at, n2, uv, c * t, i))
        for w, size, x0, x1, deep, a, r in other.words:
            self.words.append((w, size, x0, x1, deep, rot @ (a * s) + at, rot @ (s[:, None] * r)))
        if col:
            for c, h, r in other.col:
                self.col.append((rot @ (np.asarray(c) * s) + at, np.asarray(h) * s, rot @ r))
        return self

    def collide(self, size, at, rot=I3):
        """Solid box for walking and flying against. `at` is its centre."""
        self.col.append((np.asarray(at, float), half_size(size, at), rot))
        return self

    def shade_boxes(self, inset=0.3):
        """Plain boxes a little inside the solid ones, to cast the shadow of something with much detail. For own_mesh(shadow="only")."""
        m = Mesh()
        for c, h, r in self.col:
            h = np.asarray(h, float)
            m.box("concrete", 2 * (h - np.minimum(inset, h * 0.2)), c, r, bevel=0)
        return m

    # ---- solids ----------------------------------------------------------
    def box(self, mat, size, at=(0, 0, 0), rot=I3, bevel=0.01, color=1.0, solid=False, skip=""):
        """Box centred on `at`. Bevel edges share the face normals, so they catch light softly.
        `skip` leaves out hidden faces, e.g. "-y" or "-y+z" (turns the bevel off)."""
        h = np.asarray(size, float) / 2
        b = 0.0 if skip else min(bevel, float(h.min()) * 0.9)
        P, N, U, I = [], [], [], []
        at, wood = np.asarray(at, float), mat.startswith("timber")
        corner = {}
        for ax in range(3):
            u, v = [(2, 1), (0, 2), (0, 1)][ax]
            for sg in (-1, 1):
                if ("+" if sg > 0 else "-") + "xyz"[ax] in skip:
                    continue
                k = len(P)
                for su, sv in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                    p = np.zeros(3)
                    p[ax], p[u], p[v] = sg * h[ax], su * (h[u] - b), sv * (h[v] - b)
                    s3 = [0, 0, 0]
                    s3[ax], s3[u], s3[v] = sg, su, sv
                    corner[(ax, *s3)] = len(P)
                    P.append(p)
                    n = np.zeros(3)
                    n[ax] = sg
                    N.append(n)
                    U.append((p[v], p[u]) if wood and h[v] > h[u] else (p[u], -p[v]))  # the grain follows the long side
                I += [(k, k + 1, k + 2), (k, k + 2, k + 3)]
        if b > 0:
            for a, c in ((0, 1), (0, 2), (1, 2)):
                o = 3 - a - c
                for sa in (-1, 1):
                    for sc in (-1, 1):
                        q = []
                        for so, axs in ((-1, a), (1, a), (1, c), (-1, c)):
                            s3 = [0, 0, 0]
                            s3[a], s3[c], s3[o] = sa, sc, so
                            q.append(corner[(axs, *s3)])
                        I += [(q[0], q[1], q[2]), (q[0], q[2], q[3])]
            for sx in (-1, 1):
                for sy in (-1, 1):
                    for sz in (-1, 1):
                        I.append(tuple(corner[(ax, sx, sy, sz)] for ax in range(3)))
        self.add(mat, np.array(P) @ rot.T + at, np.array(N) @ rot.T, U, I, color)
        if solid:
            self.collide(size, at, rot)
        return self

    def slab(self, mat, x0, x1, y0, y1, z0, z1, **k):
        """Box given by its extents."""
        return self.box(mat, (x1 - x0, y1 - y0, z1 - z0), ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2), **k)

    def beam(self, mat, a, b, w, h=None, **k):
        """Square bar from a to b."""
        a, b = np.asarray(a, float), np.asarray(b, float)
        L = np.linalg.norm(b - a)
        return self.box(mat, (w, L, h or w), (a + b) / 2, align_y(b - a), **{"bevel": 0.0, **k})

    def lathe(self, mat, profile, at=(0, 0, 0), rot=I3, seg=24, color=1.0, arc=360.0, crease=35.0):
        """Spin [(radius, y), ...] about +Y. Travel the profile upwards with the outside on the right."""
        pr = np.asarray(profile, float)
        d = np.diff(pr, axis=0)
        ln = np.maximum(np.linalg.norm(d, axis=1), 1e-9)
        fn = np.column_stack([d[:, 1], -d[:, 0]]) / ln[:, None]
        run = np.concatenate([[0], np.cumsum(ln)])
        th = np.linspace(0, math.radians(arc), seg + 1)
        cs, sn = np.cos(th), np.sin(th)
        rm = max(float(pr[:, 0].max()), 1e-3)
        cosc = math.cos(math.radians(crease))
        for i in range(len(d)):
            if ln[i] < 1e-7:
                continue
            na = nb = fn[i]
            if i and fn[i] @ fn[i - 1] > cosc:
                na = fn[i] + fn[i - 1]
            if i + 1 < len(d) and fn[i] @ fn[i + 1] > cosc:
                nb = fn[i] + fn[i + 1]
            P, N, U = [], [], []
            for (r, y), n, t in ((pr[i], na, run[i]), (pr[i + 1], nb, run[i + 1])):
                n = n / np.linalg.norm(n)
                P.append(np.column_stack([r * cs, np.full_like(cs, y), r * sn]))
                N.append(np.column_stack([n[0] * cs, np.full_like(cs, n[1]), n[0] * sn]))
                U.append(np.column_stack([th * rm, np.full_like(th, -t)]))
            j = np.arange(seg)
            o = seg + 1
            idx = np.vstack([np.column_stack([j, j + 1, j + o + 1]), np.column_stack([j, j + o + 1, j + o])])
            self.add(mat, np.vstack(P) @ rot.T + np.asarray(at, float), np.vstack(N) @ rot.T, np.vstack(U), idx, color)
        return self

    def cyl(self, mat, r, h, at=(0, 0, 0), rot=I3, seg=16, r2=None, caps=True, bevel=0.0, color=1.0):
        """Cylinder or cone standing on `at` along +Y."""
        if seg == 6 and r2 is None and caps and r <= 0.035 and h <= 1.6 * r and mat.startswith("steel"):
            return self.bolt(mat, r, at, rot, h, color)
        r2 = r if r2 is None else r2
        b = min(bevel, h / 3, r / 2)
        pr = [(r, 0), (r2, h)] if b == 0 else [(r - b, 0), (r, b), (r2, h - b), (r2 - b, h)]
        if caps:
            pr = [(0, 0)] + pr + [(0, h)]
        return self.lathe(mat, pr, at, rot, seg, color, crease=50 if b else 30)

    def bolt(self, mat, r, at=(0, 0, 0), rot=I3, h=None, color=1.0):
        """Six-sided bolt head along +Y on its washer, its top edge cut back so that it catches the light. Any low six-sided steel `cyl`
        this small is one. Without these it is a flat dark hexagon from an arm's length. No kit may draw it with fewer sides."""
        h, up = max(h or 0.0, 0.62 * r), 0.0
        if r >= 0.01:
            up = 0.13 * r
            Mesh.lathe(self, mat, [(1.5 * r, 0), (1.44 * r, up), (0.8 * r, up)], at, rot, 12, color, crease=20)
            t = np.linspace(0, 2 * np.pi, 12, endpoint=False)  # its back, for where it stands a little off a curved or sloping face
            ring = np.column_stack([1.5 * r * np.cos(t), 0 * t, 1.5 * r * np.sin(t)])
            self.add(mat, ring @ rot.T + np.asarray(at, float), np.tile([0.0, -1, 0], (12, 1)) @ rot.T, ring[:, [0, 2]], [(0, i, i + 1) for i in range(1, 11)], color)
        return Mesh.lathe(self, mat, [(r, up * 0.5), (r, h - 0.17 * r), (0.8 * r, h), (0, h)], at, rot, 6, color, crease=20)

    def rod(self, mat, a, b, r, seg=8, caps=None, color=1.0):
        """Round bar from a to b. Its ends are closed with a flat face, unless `caps` is False: say so where both are buried."""
        a, b = np.asarray(a, float), np.asarray(b, float)
        L, rot = float(np.linalg.norm(b - a)), align_y(b - a)
        self.cyl(mat, r, L, a, rot, seg, caps=bool(caps), color=color)
        if caps is None:
            seg = len(self.parts[mat][-1][0]) // 2 - 1        # some kits draw it with fewer sides than asked for
            t = np.linspace(0, 2 * np.pi, seg, endpoint=False)
            ring, fan = np.column_stack([r * np.cos(t), 0 * t, r * np.sin(t)]), np.array([(0, i, i + 1) for i in range(1, seg - 1)])
            for y, up in ((0, -1), (L, 1)):
                self.add(mat, (ring + (0, y, 0)) @ rot.T + a, np.tile([0.0, up, 0], (seg, 1)) @ rot.T, ring[:, [0, 2]], fan, color)
        return self

    def sphere(self, mat, r, at=(0, 0, 0), seg=16, rings=8, squash=1.0, color=1.0, half=False):
        a = np.linspace(0 if half else -math.pi / 2, math.pi / 2, rings + 1)
        return self.lathe(mat, np.column_stack([np.maximum(r * np.cos(a), 0), r * squash * np.sin(a)]), at,
                          seg=seg, color=color, crease=80)

    def tube(self, mat, path, r, seg=8, color=1.0, caps=True):
        """Round pipe or cable along a list of points."""
        p = np.asarray(path, float)
        t = np.gradient(p, axis=0)
        t /= np.linalg.norm(t, axis=1, keepdims=True)
        n = align_y(t[0])[:, 0]
        th = np.linspace(0, 2 * math.pi, seg + 1)
        P, N, U = [], [], []
        run = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))])
        for i in range(len(p)):
            n = n - t[i] * (n @ t[i])
            n /= np.linalg.norm(n)
            b = np.cross(t[i], n)
            ring = np.outer(np.cos(th), n) + np.outer(np.sin(th), b)
            P.append(p[i] + r * ring)
            N.append(ring)
            U.append(np.column_stack([th * r, np.full_like(th, run[i])]))
        o = seg + 1
        idx = [(i * o + j, i * o + j + 1, (i + 1) * o + j + 1) for i in range(len(p) - 1) for j in range(seg)]
        idx += [(i * o + j, (i + 1) * o + j + 1, (i + 1) * o + j) for i in range(len(p) - 1) for j in range(seg)]
        self.add(mat, np.vstack(P), np.vstack(N), np.vstack(U), idx, color)
        if caps:
            for e, s in ((0, -1), (len(p) - 1, 1)):
                self.cyl(mat, r, 0.001, p[e], align_y(t[e] * s), seg, color=color)
        return self

    def sheet(self, mat, fn, nu, nv, color=1.0, both=True, uv=None):
        """Curved surface fn(u, v) -> point, u and v in 0..1. `both` adds a back side."""
        u, v = np.linspace(0, 1, nu + 1), np.linspace(0, 1, nv + 1)
        g = np.array([[fn(a, b) for b in v] for a in u], float)
        du, dv = np.gradient(g, axis=0), np.gradient(g, axis=1)
        n = np.cross(du, dv)
        n /= np.maximum(np.linalg.norm(n, axis=2, keepdims=True), 1e-9)
        if uv is None:
            lu = np.linalg.norm(np.diff(g, axis=0), axis=2).mean(1).sum()
            lv = np.linalg.norm(np.diff(g, axis=1), axis=2).mean(0).sum()
        else:
            lu, lv = uv
        U = np.stack(np.meshgrid(u * lu, v * lv, indexing="ij"), 2)
        i, j = np.meshgrid(np.arange(nu), np.arange(nv), indexing="ij")
        k = (i * (nv + 1) + j).ravel()
        o = nv + 1
        idx = np.vstack([np.column_stack([k, k + 1, k + o + 1]), np.column_stack([k, k + o + 1, k + o])])
        c = color
        if callable(color):
            c = np.array([[_rgb(color(a, b)) for b in v] for a in u]).reshape(-1, 3)
        self.add(mat, g, n, U, idx, c)
        if both:
            self.add(mat, g, -n, U, idx, c)
        return self

    def holed(self, mat, x0, x1, y0, y1, z0, z1, hole, color=1.0):
        """Upright plate with a window cut out of it: `hole` is (x0, x1, y0, y1), or (x, y, radius) for a round one."""
        if len(hole) == 3:
            a = np.linspace(0, 2 * np.pi, 40, endpoint=False)
            cut = np.column_stack([hole[0] + hole[2] * np.cos(a), hole[1] + hole[2] * np.sin(a)])
        else:
            a, b, c, d = hole
            cut = np.array([(a, c), (b, c), (b, d), (a, d)], float)
        self.prism(mat, [(x0, -y0), (x1, -y0), (x1, -y1), (x0, -y1)], z1 - z0, (0, 0, z0), rx(90), holes=[cut * [1, -1]], color=color)

    def prism(self, mat, outline, depth, at=(0, 0, 0), rot=I3, holes=(), color=1.0, bottom=True):
        """Extrude a flat XZ outline upwards by `depth`."""
        rings = [np.asarray(outline, float)] + [np.asarray(h, float) for h in holes]
        pts = np.vstack(rings)
        tri = mapbox_earcut.triangulate_float64(pts, np.cumsum([len(r) for r in rings]).astype(np.uint32)).reshape(-1, 3)
        at = np.asarray(at, float)

        def put(p, n, uv, i):
            self.add(mat, np.asarray(p) @ rot.T + at, np.asarray(n, float) @ rot.T, uv, i, color)

        P = np.column_stack([pts[:, 0], np.full(len(pts), depth), pts[:, 1]])
        put(P, np.tile([0, 1, 0], (len(pts), 1)), pts, tri)
        if bottom:
            put(P * [1, 0, 1], np.tile([0, -1, 0], (len(pts), 1)), pts, tri)
        if depth > 0:
            for k, r in enumerate(rings):
                area = 0.5 * np.sum(r[:, 0] * np.roll(r[:, 1], -1) - np.roll(r[:, 0], -1) * r[:, 1])
                sgn = (1 if area > 0 else -1) * (1 if k == 0 else -1)
                a, b = r, np.roll(r, -1, axis=0)
                e = b - a
                ln = np.maximum(np.linalg.norm(e, axis=1), 1e-9)
                nn = np.column_stack([e[:, 1], np.zeros(len(e)), -e[:, 0]]) / ln[:, None] * sgn
                z = np.zeros(len(a))
                q = np.stack([np.column_stack([a[:, 0], z, a[:, 1]]), np.column_stack([b[:, 0], z, b[:, 1]]),
                              np.column_stack([b[:, 0], z + depth, b[:, 1]]), np.column_stack([a[:, 0], z + depth, a[:, 1]])], 1)
                run = np.concatenate([[0], np.cumsum(ln)])
                uv = np.stack([np.column_stack([run[:-1], z]), np.column_stack([run[1:], z]),
                               np.column_stack([run[1:], z - depth]), np.column_stack([run[:-1], z - depth])], 1)
                o = np.arange(len(a))[:, None] * 4
                put(q.reshape(-1, 3), np.repeat(nn, 4, axis=0), uv.reshape(-1, 2),
                    np.vstack([o + [0, 1, 2], o + [0, 2, 3]]))
        return self

    @noted
    def text(self, mat, s, size, at=(0, 0, 0), rot=I3, depth=0.004, font=SANS, align="c", color=1.0, track=0.0):
        """Raised lettering facing +Z before `rot`. `size` is capital height, `at` the baseline."""
        if depth < 0.002:  # print, not relief: a flat face is enough
            at, depth = np.asarray(at, float) + rot @ np.array([0, 0, depth]), 0
        glyphs, width = _layout(s, font, track)
        k = size / _font(font)[2]
        off = {"l": 0, "c": -width / 2, "r": -width}[align]
        stand = rot @ rx(90)  # XZ outline to an upright one facing +Z
        for x, rings in glyphs:
            for outer, holes in rings:
                f = lambda r: np.column_stack([(r[:, 0] + x + off) * k, -r[:, 1] * k])
                self.prism(mat, f(outer), depth, at, stand, [f(h) for h in holes], color, bottom=False)
        return self

    def printed(self, name, sheet, at=(0, 0, 0), rot=I3, **how):
        """One printed sheet of set `name`, centred on `at` and facing +Z before `rot`, with the wall at z = 0.
        It brings its own shadow. The sheets, and what `how` can say, are in art/print/sheet.py."""
        for p in paper.build(name, sheet, **how):
            self.add(p.material, np.array(p.v) @ rot.T + np.asarray(at, float), p.normals() @ rot.T, p.uv, p.triangles())
        return self

    # ---- finishing -------------------------------------------------------
    def shade(self, fn):
        """Multiply vertex colours by fn(points Nx3) -> N or Nx3. Use for grime and darkening."""
        for m, ps in self.parts.items():
            for i, (p, n, uv, c, ix) in enumerate(ps):
                f = np.asarray(fn(p), float)
                ps[i] = (p, n, uv, c * (f[:, None] if f.ndim == 1 else f), ix)
        return self

    def packed(self):
        """material -> (pos, nrm, uv, col, idx) with outward winding."""
        out = {}
        for m, ps in self.parts.items():
            o, I = 0, []
            for p, n, uv, c, i in ps:
                I.append(i + o)
                o += len(p)
            P, N, U, C = (np.vstack([q[k] for q in ps]) for k in range(4))
            I = np.vstack(I)
            g = np.cross(P[I[:, 1]] - P[I[:, 0]], P[I[:, 2]] - P[I[:, 0]])
            keep = np.linalg.norm(g, axis=1) > 1e-10
            I, g = I[keep], g[keep]
            flip = np.einsum("ij,ij->i", g, N[I].sum(1)) < 0
            I[flip] = I[flip][:, ::-1]
            if len(I):
                out[m] = (P, N, U, np.clip(C, 0, 1), I)
        return out

    def tris(self):
        return sum(len(p[4]) for ps in self.parts.values() for p in ps)

    def bounds(self):
        a = np.vstack([p[0] for ps in self.parts.values() for p in ps])
        return a.min(0), a.max(0)


def catenary(a, b, sag, n=12):
    """Hanging cable points from a to b."""
    t = np.linspace(0, 1, n + 1)[:, None]
    p = np.asarray(a, float) * (1 - t) + np.asarray(b, float) * t
    p[:, 1] -= sag * 4 * (t[:, 0] * (1 - t[:, 0]))
    return p


def smooth_path(pts, n=6):
    """Catmull-Rom through pts."""
    p = np.asarray(pts, float)
    q = np.vstack([2 * p[0] - p[1], p, 2 * p[-1] - p[-2]])
    out = []
    for i in range(1, len(q) - 2):
        for t in np.linspace(0, 1, n, endpoint=False):
            a, b, c, d = q[i - 1:i + 3]
            out.append(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    return np.array(out + [p[-1]])


@functools.lru_cache(None)
def _font(name):
    f = TTFont(os.path.join(FONTS, name))
    return f.getGlyphSet(), f.getBestCmap(), f["OS/2"].sCapHeight or 700


@functools.lru_cache(None)
def _layout(s, font, track):
    gs, cmap, cap = _font(font)
    x, out = 0.0, []
    for ch in s:
        g = gs[cmap.get(ord(ch), ".notdef")]
        pen = DecomposingRecordingPen(gs)
        g.draw(pen)
        rings, cur = [], []
        for op, a in pen.value:
            if op == "moveTo":
                cur = [a[0]]
            elif op == "lineTo":
                cur.append(a[0])
            elif op == "qCurveTo":
                p0, pts = cur[-1], list(a)
                for i in range(len(pts) - 1):
                    c = pts[i]
                    e = pts[i + 1] if i == len(pts) - 2 else ((c[0] + pts[i + 1][0]) / 2, (c[1] + pts[i + 1][1]) / 2)
                    for t in (0.34, 0.67, 1):
                        cur.append(tuple((1 - t) ** 2 * p0[k] + 2 * t * (1 - t) * c[k] + t * t * e[k] for k in (0, 1)))
                    p0 = e
            elif op == "curveTo":
                p0 = cur[-1]
                for t in (0.25, 0.5, 0.75, 1):
                    cur.append(tuple((1 - t) ** 3 * p0[k] + 3 * t * (1 - t) ** 2 * a[0][k] + 3 * t * t * (1 - t) * a[1][k]
                                     + t ** 3 * a[2][k] for k in (0, 1)))
            elif op == "closePath" and len(cur) > 2:
                r = np.array(cur if cur[0] != cur[-1] else cur[:-1], float)
                rings.append(r)
        area = [0.5 * np.sum(r[:, 0] * np.roll(r[:, 1], -1) - np.roll(r[:, 0], -1) * r[:, 1]) for r in rings]
        sign = np.sign(max(area, key=abs)) if area else 1
        outer = [(r, []) for r, a in zip(rings, area) if a * sign > 0]
        for r, a in zip(rings, area):
            if a * sign < 0:
                for o, hs in outer:
                    if (o.min(0) <= r.min(0)).all() and (o.max(0) >= r.max(0)).all():
                        hs.append(r)
                        break
        out.append((x, outer))
        x += g.width + track * cap
    return out, x - track * cap
