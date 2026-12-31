"""Finds the parts of walls, floors and roofs that nobody can see through, by looking at what is drawn there.

The server uses them to keep players behind walls out of what it sends. Solid boxes cannot say this: many stand
for a wall with a window, a railing or a rough shape. So each big box is searched for rectangles that are covered
all over, and only those are written. When in doubt a part is left out: then someone is sent who need not be.

Which way a surface faces is ignored. Many walls are only drawn from the inside, and someone who gets behind one
sees through it, but nothing is lost if the people past it are then missing.
"""
import numpy as np

from .materials import MATERIALS
from .mesh import ry

SEE_THROUGH = {"alpha", "cut"}  # glass, and gratings with holes in them
SMALL = 1.0      # metres: nothing narrower than this is worth writing
PITCH = 0.1      # metres between looks, so a hole wider than this is always found
SLACK = 0.3      # how far outside its solid box a wall may be drawn
SLANTS = 300     # slanted looks through each rectangle
MOST = 8         # rectangles from one box
NEAR = 150.0     # metres from where people can stand; past this nobody needs hiding
ALWAYS = 200.0   # things that stop being drawn nearer than this do not hide anyone


def drawn(place):
    """Every triangle that is always there and is not glass: (n, 3, 3)."""
    tris = []

    def take(mesh, m, at):
        for mat, parts in mesh.parts.items():
            if not SEE_THROUGH & MATERIALS[mat].keys():
                tris.extend(np.asarray(p)[i] @ np.asarray(m).T + at for p, _, _, _, i in parts)

    moves = {p["name"]: p for p in place.points if p["moves"]}
    for name, mesh in place.own.items():
        far = place.how.get(name, {}).get("far", 0.0)
        if place.parent[name] or 0 < far < ALWAYS:
            continue
        p = moves.get(name)
        take(mesh, ry(p["yaw"]) if p else np.eye(3), p["origin"] if p else np.zeros(3))
    for (_, piece, group), items in place.inst.items():
        kit, mesh = place._find(piece)
        if group or 0 < kit.far[piece] < ALWAYS:
            continue
        for m, at, _ in items:
            take(mesh, m, at)
    return np.concatenate(tris) if tris else np.zeros((0, 3, 3))


def _cover(t, gu, gv):
    """Which points of the grid have a triangle in front of or behind them (along the third axis)."""
    e1, e2 = t[:, 1, :2] - t[:, 0, :2], t[:, 2, :2] - t[:, 0, :2]
    area = e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0]
    seen = np.zeros((len(gu), len(gv)), bool)
    lo, hi = t[:, :, :2].min(1) - 1e-6, t[:, :, :2].max(1) + 1e-6
    i0, i1 = np.searchsorted(gu, lo[:, 0]), np.searchsorted(gu, hi[:, 0])
    j0, j1 = np.searchsorted(gv, lo[:, 1]), np.searchsorted(gv, hi[:, 1])
    for k in np.flatnonzero((np.abs(area) > 1e-10) & (i0 < i1) & (j0 < j1)):
        a, b, c = t[k, :, :2]
        x, y = gu[i0[k]:i1[k], None], gv[None, j0[k]:j1[k]]
        w = [((q[0] - p[0]) * (y - p[1]) - (q[1] - p[1]) * (x - p[0])) / area[k] for p, q in ((a, b), (b, c), (c, a))]
        seen[i0[k]:i1[k], j0[k]:j1[k]] |= np.minimum(np.minimum(w[0], w[1]), w[2]) >= -1e-6
    return seen


def _largest(m):
    """The biggest all-true rectangle that is at least SMALL both ways: (area, i0, i1, j0, j1), ends included."""
    best, up = (0,), np.zeros(m.shape[1], int)
    least = int(round(SMALL / PITCH))
    for i, row in enumerate(m):
        up = np.where(row, up + 1, 0)
        stack = []  # (start, height)
        for j, h in enumerate([*up.tolist(), 0]):
            start = j
            while stack and stack[-1][1] >= h:
                start, tall = stack.pop()
                if tall > least and j - start > least and (tall - 1) * (j - start - 1) > best[0]:
                    best = ((tall - 1) * (j - start - 1), i - tall + 1, i, start, j - 1)
            stack.append((start, h))
    return best


def _slanted(t, lo, hi, rng):
    """Do slanted looks that go in one face of the rectangle and out of the other all meet something?"""
    a = np.column_stack([rng.uniform(lo[:2], hi[:2], (SLANTS, 2)), np.full(SLANTS, lo[2])])
    b = np.column_stack([rng.uniform(lo[:2], hi[:2], (SLANTS, 2)), np.full(SLANTS, hi[2])])
    # Half of them no steeper than the rectangle is deep, as long looks along a wall say little about gaps in it.
    deep = hi[2] - lo[2]
    b[::2, :2] = np.clip(a[::2, :2] + rng.uniform(-2, 2, (len(a[::2]), 2)) * deep, lo[:2], hi[:2])
    e1, e2 = t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]
    n = np.cross(e1, e2)
    for o, w in zip(a, b - a):
        det = -(n @ w)
        ok = np.abs(det) > 1e-12
        s, dd = o - t[ok, 0], det[ok]
        q = np.cross(s, w)
        k = np.einsum("ij,ij->i", n[ok], s) / dd
        x, y = np.einsum("ij,ij->i", e2[ok], q) / dd, -np.einsum("ij,ij->i", e1[ok], q) / dd
        if not ((k >= -1e-6) & (k <= 1 + 1e-6) & (x >= -1e-6) & (y >= -1e-6) & (x + y <= 1 + 1e-6)).any():
            return False
    return True


def find(place):
    """[(at, half, rotation, point or None)]: a look that goes in through one of the two wide faces, which are across
    the box's own Z, and out through the other sees nothing. `point` is the door that carries it, drawn here shut."""
    tris = drawn(place)
    if not len(tris):
        return []
    lo, hi = tris.min(1), tris.max(1)
    stand = np.array([a for _, a, _ in place.spawns] + [p["at"] for p in place.points]).reshape(-1, 3)
    rng = np.random.default_rng(1)
    out = []
    for at, half, r, point in place.colliders:
        at, half, r = np.asarray(at, float), np.asarray(half, float), np.asarray(r, float)
        thin = int(np.argmin(half))
        turn = np.eye(3)[:, [(thin + 1) % 3, (thin + 2) % 3, thin]]  # its thin side becomes Z
        half, r = half @ turn, r @ turn
        if 2 * min(half[:2]) < SMALL:
            continue
        if len(stand) and np.linalg.norm(np.maximum(np.abs((stand - at) @ r) - half, 0), axis=1).min() > NEAR:
            continue
        box = half + [0, 0, 0 if point else SLACK]
        reach = np.abs(r) @ box
        t = (tris[((lo <= at + reach) & (hi >= at - reach)).all(1)] - at) @ r
        t = t[((t.min(1) <= box) & (t.max(1) >= -box)).all(1)]
        t = t[(np.abs(t[:, :, 2]) <= box[2] + 1e-6).all(1)]  # only what is wholly inside its depth
        if not len(t):
            continue
        gu, gv = (np.linspace(-h, h, int(np.ceil(2 * h / PITCH)) + 1) for h in half[:2])
        left = _cover(t, gu, gv)
        for _ in range(MOST):
            area, *ends = _largest(left)
            if not area:
                break
            i0, i1, j0, j1 = ends
            left[i0:i1 + 1, j0:j1 + 1] = False
            a, b = np.array([gu[i0], gv[j0]]), np.array([gu[i1], gv[j1]])
            here = t[((t[:, :, :2].min(1) <= b) & (t[:, :, :2].max(1) >= a)).all(1)]
            z = here[:, :, 2]
            a, b = np.append(a, z.min() - 0.01), np.append(b, z.max() + 0.01)
            if _slanted(here, a, b, rng):
                out.append((at + r @ ((a + b) / 2), (b - a) / 2, r, point))
    return out
