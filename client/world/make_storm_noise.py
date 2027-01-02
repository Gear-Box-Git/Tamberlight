"""Makes storm_noise.png: a seamless block of noise, 64 slices of 64 x 64 laid out 8 by 8, which Godot imports as a 3D
picture. R is broad and smooth, G is heaps with creases between them, like the face of a cloud. Both average a half.

Run: python client/world/make_storm_noise.py client/world/storm_noise.png
"""
import sys
import numpy as np
from PIL import Image

N = 64
rng = np.random.default_rng(31)
at = (np.stack(np.meshgrid(*[np.arange(N)] * 3, indexing="ij"), -1) + 0.5) / N


def smooth(cells):
    """Gradient noise with this many cells to a side."""
    g = rng.standard_normal((cells, cells, cells, 3))
    g /= np.linalg.norm(g, axis=-1, keepdims=True)
    p = at * cells
    i = np.floor(p).astype(int)
    f = p - i
    u = f ** 3 * (f * (f * 6 - 15) + 10)
    out = 0
    for c in np.ndindex(2, 2, 2):
        k = (i + c) % cells
        w = np.prod(np.where(np.array(c) == 1, u, 1 - u), -1)
        out = out + w * (g[k[..., 0], k[..., 1], k[..., 2]] * (f - c)).sum(-1)
    return out


def heaps(cells):
    """Round tops: how near the nearest of scattered points is."""
    seeds = (np.stack(np.meshgrid(*[np.arange(cells)] * 3, indexing="ij"), -1) + rng.uniform(0.1, 0.9, (cells, cells, cells, 3))) / cells
    best = np.full((N, N, N), 9.0)
    for s in seeds.reshape(-1, 3):
        d = np.abs(at - s)
        d = np.minimum(d, 1 - d)
        best = np.minimum(best, (d ** 2).sum(-1))
    return 1 - np.sqrt(best) * cells


def even(x, spread):
    return np.clip((x - x.mean()) / x.std() * spread + 0.5, 0, 1)


broad = even(smooth(4) + 0.35 * smooth(8), 0.19)
lumps = even(heaps(7) + 0.5 * heaps(15), 0.20)
block = np.stack([broad, lumps, np.full_like(broad, 0)], -1)  # slice, row, column
sheet = block.reshape(8, 8, N, N, 3).transpose(0, 2, 1, 3, 4).reshape(8 * N, 8 * N, 3)
Image.fromarray((sheet * 255).round().astype(np.uint8)).save(sys.argv[1], optimize=True)
