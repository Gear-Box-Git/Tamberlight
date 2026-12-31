"""Broken rock: single stones, heaps that lie as if they had been tipped out, and ore, which is stone with metal in it.

    heap(m, (x, y, z), 1.4, 0.9, 40, 0.3, seed=3, ore=0.4)
"""
import math

import numpy as np
from scipy.spatial import ConvexHull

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
        for _ in range(7):  # it rolls to the lowest of a few places
            r, w = math.sqrt(g.random()), 2 * math.pi * g.random()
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
