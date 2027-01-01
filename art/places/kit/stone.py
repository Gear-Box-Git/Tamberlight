"""Broken rock: single stones, heaps that lie as if they had been tipped out, and ore, which is stone with metal in it.

    heap(m, (x, y, z), 1.4, 0.9, 40, 0.3, seed=3, ore=0.4)
"""
import functools
import math

import numpy as np
from scipy.spatial import ConvexHull

from .mesh import Mesh

GRID = 0.05


def _turn(g):
    q = g.normal(size=4)
    x, y, z, w = q / np.linalg.norm(q)
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                     [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                     [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])


class Stone:
    """A lump with flat broken faces, about `size` metres across, round the origin."""

    def __init__(self, g, size, points=15):
        d = g.normal(size=(points, 3))
        d /= np.linalg.norm(d, axis=1)[:, None]
        p = d * g.uniform(0.78, 1.0, points)[:, None] * size / 2 * np.array([g.uniform(1.0, 1.35), g.uniform(0.7, 0.95), g.uniform(0.85, 1.1)])
        self.p = p @ _turn(g).T
        h = ConvexHull(self.p)
        self.n, self.d, self.faces = h.equations[:, :3], h.equations[:, 3], h.simplices

    def heights(self, x, z):
        """Under and upper side over the points (x, z). Where under is above upper there is no stone."""
        ny, up, down = self.n[:, 1], self.n[:, 1] > 1e-6, self.n[:, 1] < -1e-6
        y = -(np.outer(x, self.n[:, 0]) + np.outer(z, self.n[:, 2]) + self.d) / np.where(np.abs(ny) > 1e-6, ny, 1)
        return y[:, down].max(1), y[:, up].min(1)

    def draw(self, m, at, mat, color, g, tint=(1.0, 1.0, 1.0)):
        for f, n in zip(self.faces, self.n):
            t = np.cross(n, [0.0, 1.0, 0.0] if abs(n[1]) < 0.8 else [1.0, 0.0, 0.0])
            t /= np.linalg.norm(t)
            b, q = np.cross(n, t), self.p[f]
            nrm = n + 0.35 * q / np.linalg.norm(q, axis=1)[:, None]  # worn edges catch the light a little
            c = color * g.uniform(0.86, 1.08)
            m.add(mat, q + at, nrm / np.linalg.norm(nrm, axis=1)[:, None], np.column_stack([q @ t, q @ b]) + g.random(2) * 4, [[0, 1, 2]], np.array(tint) * c)


def heap(m, at, rx, rz, n, size, seed, ore=0.0, yaw=0.0, mat="stone", ore_mat="ore", color=0.95, tint=(1.0, 1.0, 1.0), wall=False, inside=None, solid=True):
    """Tips `n` stones over an oval of rx by rz metres. Each comes to rest on the floor or on those below it, so none hangs in
    the air. `ore` is the share with metal in them. `wall` keeps to the +Z half and is highest against z = 0, before `yaw`.
    `inside` (half x, half z) keeps whole stones in a box, for tubs and barrows."""
    g = np.random.default_rng(seed)
    at, a = np.asarray(at, float), math.radians(yaw)
    turn = np.array([[math.cos(a), 0, math.sin(a)], [0, 1, 0], [-math.sin(a), 0, math.cos(a)]])
    k = int(math.ceil((max(rx, rz) + size) / GRID))
    H = np.zeros((2 * k + 1, 2 * k + 1))
    sizes = np.sort(size * (0.35 + 0.9 * g.random(n) ** 1.6))[::-1]
    for s in sizes:
        stone, best = Stone(g, s), None
        for _ in range(4):  # it rolls to the lowest of a few places
            r, w = g.random(), 2 * math.pi * g.random()
            x, z = rx * r * math.cos(w), rz * r * math.sin(w)
            if wall:
                z = abs(z)
            lo, hi = stone.p.min(0), stone.p.max(0)
            if inside:
                x = np.clip(x, -inside[0] - lo[0], inside[0] - hi[0])
                z = np.clip(z, -inside[1] - lo[2], inside[1] - hi[2])
            i = np.arange(int(np.ceil((x + lo[0]) / GRID)), int((x + hi[0]) // GRID) + 1)
            j = np.arange(int(np.ceil((z + lo[2]) / GRID)), int((z + hi[2]) // GRID) + 1)
            if not len(i) or not len(j):
                continue
            I, J = (q.ravel() for q in np.meshgrid(i, j, indexing="ij"))
            under, upper = stone.heights(I * GRID - x, J * GRID - z)
            on = under < upper
            if not on.any():
                continue
            I, J = I[on] + k, J[on] + k
            y = (H[I, J] - under[on]).max()
            cost = y + 0.25 * s * (r if not wall else z / rz)
            if best is None or cost < best[0]:
                best = (cost, x, y - 0.1 * s, z, I, J, upper[on])
        if best is None:
            continue
        _, x, y, z, I, J, upper = best
        H[I, J] = np.maximum(H[I, J], upper + y)
        at_ = at + turn @ np.array([x, y, z])
        rich = g.random() < ore
        turned = Stone.__new__(Stone)
        turned.p, turned.n, turned.faces = stone.p @ turn.T, stone.n @ turn.T, stone.faces
        turned.draw(m, at_, ore_mat if rich else mat, color * g.uniform(0.8, 1.05), g, (1.0, 1.0, 1.0) if rich else tint)
    if solid:
        top = float(np.percentile(H[H > 0], 70)) if (H > 0).any() else 0.2
        mid = at + turn @ np.array([0, top / 2, rz * 0.35 if wall else 0])
        m.collide((rx * 1.5, top, rz * (0.9 if wall else 1.5)), mid, turn)
    return H.max()


@functools.cache
def _ball(splits):
    """A ball of even triangles: (points, triangles)."""
    a = (1 + 5 ** 0.5) / 2
    P = [(-1, a, 0), (1, a, 0), (-1, -a, 0), (1, -a, 0), (0, -1, a), (0, 1, a), (0, -1, -a), (0, 1, -a), (a, 0, -1), (a, 0, 1), (-a, 0, -1), (-a, 0, 1)]
    P = [np.array(p) / np.linalg.norm(p) for p in P]
    F = [(0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11), (1, 5, 9), (5, 11, 4), (11, 10, 2), (10, 7, 6), (7, 1, 8),
         (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8), (3, 8, 9), (4, 9, 5), (2, 4, 11), (6, 2, 10), (8, 6, 7), (9, 8, 1)]
    for _ in range(splits):
        half, G = {}, []

        def mid(i, j):
            k = (min(i, j), max(i, j))
            if k not in half:
                q = P[i] + P[j]
                P.append(q / np.linalg.norm(q))
                half[k] = len(P) - 1
            return half[k]
        for i, j, k in F:
            a, b, c = mid(i, j), mid(j, k), mid(k, i)
            G += [(i, a, c), (a, j, b), (c, b, k), (a, b, c)]
        F = G
    return np.array(P), np.array(F)


def boulder(m, seed, size=(1.2, 0.85, 1.0), at=(0, 0, 0), rot=np.eye(3), color=(1.0, 1.0, 1.0), mat="boulder", splits=3, solid=True, sink=0.34):
    """A lump broken off a cliff: flat faces with worn edges, chips and creases, as the loose stones of the open ground have
    (crates/tl-world/src/rock.rs). `size` is half its width, height and depth, and `sink` the share of its height under `at`.
    With a white `color` it takes the colour of the ground from `ground_stone` when it is placed."""
    g = np.random.default_rng(seed)
    d, F = _ball(splits)
    waves = lambda k, n: sum(np.sin(d @ (w / np.linalg.norm(w) * k * g.uniform(0.7, 1.4)) + g.random() * 6.28) for w in g.normal(size=(n, 3))) / n ** 0.5
    h = 1 + 0.10 * waves(2.2, 4)
    for n in g.normal(size=(13, 3)):
        n /= np.linalg.norm(n)
        s = d @ n
        flat = np.where(s > 0.3, g.uniform(0.62, 0.84) / np.maximum(s, 0.3), 9.0)
        t = np.clip(0.5 + 0.5 * (h - flat) / 0.03, 0, 1)        # worn edges, not knife sharp
        h = h + (flat - h) * t - 0.03 * t * (1 - t)
    h = h - 0.035 * np.maximum(0, 1 - 5 * np.abs(waves(6.0, 5))) + 0.014 * waves(15.0, 6)
    size = np.asarray(size, float)
    P = d * h[:, None]
    P = P / np.abs(P).max(0) * size
    N = np.zeros_like(P)
    face = np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]])
    for c in range(3):
        np.add.at(N, F[:, c], face)
    N /= np.linalg.norm(N, axis=1)[:, None]
    up = (N @ np.asarray(rot).T)[:, 1]
    shade = 0.80 + 0.07 * waves(3.0, 4) + 0.12 * np.clip(up - 0.35, 0, 1) - 0.2 * np.clip(-P[:, 1] / size[1] - 0.1, 0, 1)      # dust on top, dark at the foot
    C = np.clip(shade, 0.3, 1)[:, None] * np.asarray(color, float)
    at, rot = np.asarray(at, float) + [0, size[1] * (1 - 2 * sink), 0], np.asarray(rot, float)
    m.add(mat, P @ rot.T + at, N @ rot.T, P[:, [0, 2]], F, C)
    if solid:       # two boxes, one across the other, each as far out as the rock is at that height
        for s in ((0.84, 0.66, 0.56), (0.56, 0.66, 0.84), (0.6, 0.86, 0.6)):
            m.collide(2 * size * s, at, rot)
    return m


STONE = {"oru": "#8F6049", "sill": "#B3BEC7", "hale": "#77736D"}      # `stone` of each moon in client/world/world.gd
MEAN = 0.61        # of the picture on "boulder"


def ground_stone(moon, k=1.0):
    """What to tint a white boulder with, for it to be of the same rock as the loose stones of that moon."""
    c = np.array([(int(STONE[moon][i:i + 2], 16) / 255) ** 2.2 for i in (1, 3, 5)])
    return tuple(np.clip(c / MEAN / 0.8 * k, 0, 1))


def spoil(m, at, r, h, seed, mat, color, stone, foot=-0.5, stones=26, turn=0.0):
    """Waste rock tipped from above: a cone that stands as steep as it can, with runnels down it, a rounded top and a toe that runs out
    level, and lumps that have rolled to its foot. `mat` and `color` are the ground's (see drift.lie), `stone` is ground_stone's."""
    from .drift import lay
    g = np.random.default_rng(seed)
    at, ph = np.asarray(at, float), g.random(9) * 6.28
    low = foot / h

    def top(a, s):
        """Height over `at` at the angle a, s of the way out (1 is the foot)."""
        lumps = 0.09 * math.sin(2 * a + ph[0]) + 0.06 * math.sin(3 * a + ph[1]) + 0.04 * math.sin(5 * a + ph[2])
        t = 1 - s / (1 + lumps)
        y = (t + math.hypot(t, 0.10)) / 2 * 0.99        # straight slope, soft toe
        y = y - 0.05 * math.exp(-(s / 0.11) ** 2)        # rounded where the rock lands
        run = math.sin(11 * a + ph[3] + 1.5 * math.sin(3 * a + ph[4])) + 0.6 * math.sin(23 * a + ph[5] + 2 * s)
        y += 0.018 * run * min(1, max(0, 2.5 * s - 0.3)) * max(0, min(1, 3 * t)) + 0.012 * math.sin(9 * s + 4 * a + ph[6]) * math.sin(7 * a + ph[7])
        return h * (y if s < 1.15 else y + (low - 0.02) * (s - 1.15) / 0.2)

    nu, nv = 84, 20

    def f(u, v):
        a, s = 2 * math.pi * (round(u * nu) % nu) / nu, 1.35 * v ** 0.9
        return at[0] + r * s * math.cos(a), at[1] + top(a, s), at[2] + r * s * math.sin(a)
    base = np.asarray(color, float) * np.ones(3)
    m.merge(lay(Mesh().sheet(mat, f, nu, nv, color=lambda u, v: base * (0.84 + 0.16 * min(1, v * 1.1)), both=False), turn))
    for _ in range(stones):
        a, s = g.random() * 6.28, 1.22 - 0.8 * g.random() ** 2.5
        k = 0.16 + 0.55 * g.random() ** 3
        y = top(a, s)
        boulder(m, int(g.integers(1e6)), k * np.array([g.uniform(1, 1.3), g.uniform(0.65, 0.9), 1]), at + [r * s * math.cos(a), max(y, -0.2), r * s * math.sin(a)], _turn_y(g.random() * 6.28),
                np.array(stone) * g.uniform(0.85, 1.1), splits=2 if k > 0.3 else 1, solid=k > 0.45)
    n = 12      # a ramp under each twelfth of it
    for i in range(n):
        a = 2 * math.pi * (i + 0.5) / n
        y0, y1, s0, s1 = top(a, 0.97), top(a, 0.12), 0.97 * r, 0.12 * r
        long, tilt = math.hypot(y1 - y0, s0 - s1), math.atan2(y1 - y0, s0 - s1)
        R = _turn_y(math.pi / 2 - a) @ np.array([[1, 0, 0], [0, math.cos(tilt), -math.sin(tilt)], [0, math.sin(tilt), math.cos(tilt)]]).T
        for lo, hi in ((0.0, 0.5), (0.5, 1.0)):      # narrower further up
            q, wide = (lo + hi) / 2, s0 + (s1 - s0) * lo
            c = np.array([(s0 + (s1 - s0) * q) * math.cos(a), y0 + (y1 - y0) * q, (s0 + (s1 - s0) * q) * math.sin(a)])
            m.collide((2 * wide * math.tan(math.pi / n), 1.0, long / 2), at + c - R @ np.array([0, 0.5, 0]), R)
    return m


def _turn_y(a):
    return np.array([[math.cos(a), 0, math.sin(a)], [0, 1, 0], [-math.sin(a), 0, math.cos(a)]])
