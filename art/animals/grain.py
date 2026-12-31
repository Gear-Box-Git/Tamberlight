"""Fine relief for skins seen from close by: python grain.py. Five tiling pictures in client/animals/grain.

Red and green hold the slope along the picture's two axes, blue the height. The skin shader lays them on
from three sides, in the space of the resting body, so there is no seam and no stretching.
"""
import os
import numpy as np
from scipy.spatial import cKDTree

S = 512
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../client/animals/grain")
rng = np.random.default_rng(7)
Y, X = np.meshgrid((np.arange(S) + 0.5) / S, (np.arange(S) + 0.5) / S, indexing="ij")
P = np.stack([X, Y], -1)


def norm(a, clip=0.5):
    lo, hi = np.percentile(a, [clip, 100 - clip])
    return np.clip((a - lo) / (hi - lo), 0, 1)


def fog(lo, hi, stretch=1.0, power=1.0):
    """Noise with between lo and hi waves across the picture; stretch > 1 draws it out along Y."""
    f = np.fft.fftfreq(S, 1 / S)
    fy, fx = np.meshgrid(f * stretch, f, indexing="ij")
    k = np.hypot(fx, fy)
    band = (k >= lo) * np.exp(-(k / hi) ** 4) / np.maximum(k, 1) ** power
    return norm(np.real(np.fft.ifft2(np.fft.fft2(rng.normal(size=(S, S))) * band)))


def cells(n, wobble=0.0, stretch=1.0, even=0.85):
    """Distance to the nearest and second nearest of n x n loosely spaced points, in cell widths, and which."""
    m = max(1, int(round(n / stretch)))
    gx, gy = np.meshgrid(np.arange(n), np.arange(m), indexing="ij")
    p = np.stack([(gx + 0.5 + 0.5 * (gy % 2) + even * rng.uniform(-0.5, 0.5, gx.shape)) / n, (gy + 0.5 + even * rng.uniform(-0.5, 0.5, gx.shape)) / m], -1).reshape(-1, 2) % 1
    q = P + wobble * (np.stack([fog(1, 12), fog(1, 12)], -1) - 0.5)
    k = np.array([n, m])
    d, i = cKDTree(p * k, boxsize=k).query((q % 1) * k * 0.999999, k=2)
    return d[..., 0], d[..., 1], i[..., 0]


def save(name, h, slope):
    """slope: how steep the steepest places come out."""
    from PIL import Image
    h = norm(h, 0.1)
    gy, gx = [(np.roll(h, -1, a) - np.roll(h, 1, a)) for a in (0, 1)]
    top = np.percentile(np.hypot(gx, gy), 99)
    g = np.clip(np.stack([gx, gy], -1) / top * slope, -1, 1) * 0.5 + 0.5
    h = np.clip(0.5 + (h - h.mean()), 0, 1)
    Image.fromarray((np.dstack([g, h]) * 255 + 0.5).astype(np.uint8)).save(f"{OUT}/{name}.png", optimize=True)


def main():
    os.makedirs(OUT, exist_ok=True)
    smooth = lambda x, a, b: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))

    # thick dry hide: islands between creases, each island creased again, and pores
    a, b, _ = cells(9, 0.10, 1.4)
    c, d, _ = cells(30, 0.03, 1.25)
    save("hide", 0.55 * smooth(b - a, 0, 0.35) + 0.42 * smooth(d - c, 0, 0.45) + 0.25 * fog(3, 60) + 0.10 * fog(40, 200), 0.9)

    # short coat: hairs lying along Y, in tufts
    h = 0.75 * fog(24, 170, 9, 0.35) + 0.5 * fog(8, 60, 5, 0.6) + 0.25 * fog(2, 14, 2)
    save("coat", h, 0.9)

    # shell: low rounded grains of many sizes, with pits
    a, _, i = cells(20, 0.02)
    c, _, j = cells(46, 0.0)
    size = rng.uniform(0.25, 0.62, 5000)
    bump = np.sqrt(np.clip(1 - (a / size[i]) ** 2, 0, 1)) * size[i]
    e, _, k = cells(26, 0.0)
    pit = smooth(e, 0.10, 0.26) * 1.0 + (rng.random(5000)[k] > 0.45) * (1 - smooth(e, 0.10, 0.26))
    save("shell", bump + 0.35 * np.sqrt(np.clip(1 - (c / 0.5) ** 2, 0, 1)) * (rng.random(5000)[j] > 0.4) + 0.30 * pit + 0.35 * fog(2, 80), 0.8)

    # wet skin without scales: fine lines running with the body, and slime pores
    a, _, k = cells(18, 0.0, 1.6)
    pore = np.where(rng.random(5000)[k] > 0.35, 1.0, smooth(a, 0.05, 0.16))
    save("slick", 0.45 * fog(10, 90, 5, 0.5) + 0.35 * fog(2, 20, 2) + 0.55 * pore, 0.55)

    # gas bag: a net of fibres under thin skin
    a, b, _ = cells(8, 0.16, 1.5)
    c, d, _ = cells(26, 0.05, 1.5)
    save("bag", -0.8 * np.exp(-((b - a) / 0.10) ** 2) * -1 + 0.45 * np.exp(-((d - c) / 0.16) ** 2) + 0.5 * fog(2, 30) + 0.12 * fog(40, 200), 0.7)


main()
