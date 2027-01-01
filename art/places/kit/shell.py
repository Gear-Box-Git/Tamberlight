"""Solid boxes for a skin of flat plates, such as the outside of a ship: a few thin ones that lie on what is drawn.

A box for every triangle would be far too many, and boxes that are not turned would stand out from a sloping side.
So triangles that lie in one plane are taken together, and each such sheet is covered with upright rectangles in its
own plane, cut in two wherever a rectangle would bridge a hole.
"""
import numpy as np


def sheets(tris, lean=2.0, step=0.12):
    """Groups of triangles that touch and lie within `step` metres of one plane, `lean` degrees at most apart."""
    n = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])
    size = np.linalg.norm(n, axis=1)
    tris, n = tris[size > 1e-6], (n / np.maximum(size, 1e-12)[:, None])[size > 1e-6]
    d = (tris[:, 0] * n).sum(1)
    left = np.argsort(-size[size > 1e-6])
    taken = np.zeros(len(tris), bool)
    for k in left:
        if taken[k]:
            continue
        like = np.flatnonzero(~taken & (n @ n[k] > np.cos(np.radians(lean))) & (np.abs(tris @ n[k] - d[k]).max(1) < step))
        taken[like] = True
        yield n[k], tris[like]


def _grid(t, u, v, pitch):
    """Which squares of a grid over the sheet are covered."""
    p = np.stack([t @ u, t @ v], -1)
    lo, hi = p.min((0, 1)), p.max((0, 1))
    size = np.maximum(np.round((hi - lo) / pitch).astype(int), 1)
    step = (hi - lo) / size
    got = np.zeros(size, bool)
    for a, b, c in p:
        x0, y0 = np.floor((np.minimum(np.minimum(a, b), c) - lo) / step - 0.5).astype(int).clip(0)
        x1, y1 = np.ceil((np.maximum(np.maximum(a, b), c) - lo) / step + 0.5).astype(int)
        gx, gy = np.meshgrid(lo[0] + (np.arange(x0, min(x1, size[0])) + 0.5) * step[0], lo[1] + (np.arange(y0, min(y1, size[1])) + 0.5) * step[1], indexing="ij")
        area = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
        if abs(area) < 1e-9 or not gx.size:
            continue
        w = [((q[0] - r[0]) * (gy - r[1]) - (q[1] - r[1]) * (gx - r[0])) / area for r, q in ((a, b), (b, c), (c, a))]
        got[x0:x0 + gx.shape[0], y0:y0 + gx.shape[1]] |= np.minimum(np.minimum(w[0], w[1]), w[2]) >= -1e-6
    return got, lo, step


def _cut(got, i0, i1, j0, j1, full):
    """Rectangles of squares, each covered for the greater part."""
    part = got[i0:i1, j0:j1]
    if not part.any():
        return
    i, j = np.flatnonzero(part.any(1)), np.flatnonzero(part.any(0))
    i0, i1, j0, j1 = i0 + i[0], i0 + i[-1] + 1, j0 + j[0], j0 + j[-1] + 1
    part = got[i0:i1, j0:j1]
    if part.mean() >= full or part.size == 1:
        yield i0, i1, j0, j1
        return
    best = None                                   # the cut that leaves the least empty on both sides
    for axis in (0, 1):
        for k in range(1, part.shape[axis]):
            waste = 0
            for half in np.split(part, [k], axis):
                if half.any():
                    a, b = np.flatnonzero(half.any(1)), np.flatnonzero(half.any(0))
                    waste += (a[-1] - a[0] + 1) * (b[-1] - b[0] + 1) - half.sum()
            if best is None or waste < best[0]:
                best = (waste, axis, k)
    _, axis, k = best
    if axis == 0:
        yield from _cut(got, i0, i0 + k, j0, j1, full)
        yield from _cut(got, i0 + k, i1, j0, j1, full)
    else:
        yield from _cut(got, i0, i1, j0, j0 + k, full)
        yield from _cut(got, i0, i1, j0 + k, j1, full)


def boxes(tris, thick=0.3, pitch=0.5, full=0.9, least=0.5):
    """(size, middle, turn) of boxes whose outer face lies on the sheets. Sheets under `least` square metres are left out."""
    tris = np.asarray(tris, float)
    for n, t in sheets(tris):
        if np.linalg.norm(np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]), axis=1).sum() / 2 < least:
            continue
        e = np.concatenate([t[:, (k + 1) % 3] - t[:, k] for k in range(3)])
        long = e[np.argmax(np.linalg.norm(e, axis=1))]
        u = long - n * (long @ n)
        u /= np.linalg.norm(u)
        v = np.cross(n, u)
        got, lo, step = _grid(t, u, v, pitch)
        top = (t @ n).max()
        for i0, i1, j0, j1 in _cut(got, 0, got.shape[0], 0, got.shape[1], full):
            a, b = lo + step * (i0, j0), lo + step * (i1, j1)
            mid = (a + b) / 2
            yield (b[0] - a[0], thick, b[1] - a[1]), u * mid[0] + v * mid[1] + n * (top - thick / 2), np.column_stack([u, n, np.cross(u, n)])
