"""The sheet of leaves behind the material "lantern_leaf_cut": outlines, ribs and veins, so that a leaf of four triangles
looks like a leaf from a hand's breadth away. It is near white, and the colour comes from the mesh, as in textures.py."""
import numpy as np
from PIL import Image

from .textures import noise

CELLS = {"oval": (0, 0), "long": (1, 0), "frill": (0, 1), "sprig": (1, 1)}


def place(cell, u, w):
    """Where on the sheet a spot of a leaf is: `u` from 0 at the stalk to 1 at the tip, `w` across from -0.625 to 0.625."""
    x, y = CELLS[cell]
    return np.stack([(x + 0.5 + np.asarray(w) / 1.25) / 2, (y + (1.05 - np.asarray(u)) / 1.1) / 2], -1)


def _oval(t):
    return 0.45 * np.sin(np.pi * t ** 0.8) ** 0.75


def _long(t):
    return 0.45 * np.sin(np.pi * t ** 0.75) ** 0.95


def _frill(t):
    return 0.06 + 0.42 * np.clip(t / 0.62, 0, 1) ** 1.2 - 0.36 * np.clip((t - 0.72) / 0.28, 0, 1) ** 2.4


def _leaf(u, w, half, veins, lean, teeth=(1, 0.0), wave=0.0):
    """How far inside the leaf each spot is, how light it is, and how high it stands."""
    t, a = np.clip(u, 0, 1), np.abs(w)
    h = half(t)
    edge = h * (1 - teeth[1] * np.abs(t * teeth[0] % 1 - 0.5) * 2 + wave * np.sin(t * 31 + 2.6 * (w > 0))) - a
    edge = np.where(half is _frill, np.minimum(edge, 0.96 + 0.035 * np.sin(w * 26) - u), edge)
    edge = np.where((u < 0) | (u > 1), -1.0, edge)
    across = np.clip(a / np.maximum(h, 1e-3), 0, 1)
    rib = np.exp(-(a / (0.02 * (1.15 - t))) ** 2)
    p = (t - a * lean) * veins % 1  # side veins leave the rib and lean towards the tip
    side = np.exp(-(np.minimum(p, 1 - p) / 0.08) ** 2) * (1 - across) ** 0.4
    q = (t + a * 1.7) * veins * 3.1 % 1
    net = np.exp(-(np.minimum(q, 1 - q) / 0.12) ** 2)
    tone = 0.84 - 0.04 * net + 0.08 * side + 0.16 * rib - 0.1 * np.clip(1 - edge / 0.04, 0, 1)
    return edge, tone, 6 * (0.5 * across * (1 - 0.6 * side) + 0.012 * net - 0.35 * rib)


def _sprig(u, w):
    """Seven broad leaves up a twig, the later ones over the first."""
    twig = 0.011 - np.abs(w - 0.02 * np.sin(5 * u))
    inside = np.where((u < 0) | (u > 0.75), -1.0, twig)
    tone, high = np.full(u.shape, 0.5), np.zeros(u.shape)
    for k, (b, turn, ln) in enumerate(((0.2, 72, 0.5), (0.26, -68, 0.5), (0.36, 56, 0.5), (0.41, -54, 0.5), (0.5, 36, 0.47), (0.55, -38, 0.44), (0.55, 3, 0.43))):
        s, c = np.sin(np.radians(turn)), np.cos(np.radians(turn))
        x = w - 0.02 * np.sin(5 * b)
        e, t, h = _leaf(((u - b) * c + x * s) / ln, (x * c - (u - b) * s) / ln, _oval, 7, 0.75, (18, 0.07))
        on = e > 0
        tone = np.where(on, t * (0.8 + 0.033 * k), tone * (1 - 0.4 * np.clip(1 + e * 6, 0, 1)))  # each darkens those under it
        high = np.where(on, h * ln + 0.3 * k, high)
        inside = np.maximum(inside, e * ln)
    return inside, tone, high


def build(out, size=1024):
    n = size // 2
    y, x = np.mgrid[0:n, 0:n]
    u, w = 1.05 - 1.1 * (y + 0.5) / n, ((x + 0.5) / n - 0.5) * 1.25
    made = {"oval": _leaf(u, w, _oval, 9, 0.75, (22, 0.07)), "long": _leaf(u, w, _long, 13, 1.5),
            "frill": _leaf(u, w, _frill, 6, 0.6, wave=0.07), "sprig": _sprig(u, w)}
    at = {v: k for k, v in CELLS.items()}
    inside, tone, h = (np.vstack([np.hstack([made[at[0, r]][k], made[at[1, r]][k]]) for r in (0, 1)]) for k in range(3))
    tone = tone * (0.95 + 0.1 * noise(np.random.default_rng(5), 0.05, size=size))
    a = np.clip(0.5 + inside * n / 2.5, 0, 1)
    dx, dy = (np.roll(h, 1, 1) - np.roll(h, -1, 1)) * 3, (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * 3
    nrm = np.stack([np.clip(dx, -0.8, 0.8) * (a > 0.5), np.clip(dy, -0.8, 0.8) * (a > 0.5), np.ones_like(h)], 2)
    nrm /= np.linalg.norm(nrm, axis=2, keepdims=True)
    im = lambda v: Image.fromarray((np.clip(v, 0, 1) * 255 + 0.5).astype(np.uint8))
    im(np.dstack([tone, tone, tone, a])).save(f"{out}/leaves_a.png", optimize=True)
    im(nrm * 0.5 + 0.5).save(f"{out}/leaves_n.jpg", quality=92, subsampling=0)
    im(np.stack([1 + 0 * h, 0.5 + 0.15 * (1 - tone), 0 * h], 2)).save(f"{out}/leaves_r.jpg", quality=88)
