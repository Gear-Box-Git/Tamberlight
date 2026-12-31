"""Makes the close-up pictures of the ground: python3 make_ground.py <folder>

Each covers 2 m and repeats without a seam. R brightness, G height, B and A slope along the picture's
x and y (128 = level). ground.gdshader lays them on; colours come from world.gd.
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter
from scipy.spatial import cKDTree

N = 1024
METRES = 2.0
PX = METRES / N
y, x = np.mgrid[0:N, 0:N] * PX
fx, fy = np.meshgrid(np.fft.fftfreq(N) * N, np.fft.fftfreq(N) * N)
f = np.hypot(fx, fy)
f[0, 0] = 1


def noise(rng, power, low, high, stretch=1.0):
    """Repeating noise. `low` and `high` are waves per picture; `stretch` draws it out along x."""
    g = np.hypot(fx * stretch, fy)
    g[0, 0] = 1
    band = np.where((g >= low) & (g <= high), g ** -power, 0)
    n = np.fft.ifft2(np.fft.fft2(rng.standard_normal((N, N))) * band).real
    return n / n.std()


def unit(a):
    low, high = np.percentile(a, [0.2, 99.8])
    return np.clip((a - low) / (high - low), 0, 1)


def pebbles(rng, count, small, large, sunk=0.45):
    """Heights in metres of rounded stones lying in the ground, and which stone each spot is on (0 = none)."""
    high = np.zeros((N, N))
    which = np.zeros((N, N))
    for _ in range(count):
        r = small * (large / small) ** (rng.random() ** 2.5)
        cx, cy, a = rng.random() * METRES, rng.random() * METRES, rng.random() * np.pi
        long, wide = r * rng.uniform(1.0, 1.5), r * rng.uniform(0.7, 1.0)
        reach = int(long / PX) + 2
        ix, iy = int(cx / PX), int(cy / PX)
        rows, cols = np.arange(iy - reach, iy + reach + 1), np.arange(ix - reach, ix + reach + 1)
        dx, dy = np.meshgrid(cols * PX - cx, rows * PX - cy)
        u, v = (dx * np.cos(a) + dy * np.sin(a)) / long, (dy * np.cos(a) - dx * np.sin(a)) / wide
        # Flat-topped and a little angular, like river gravel broken by frost.
        d = (np.abs(u) ** 2.4 + np.abs(v) ** 2.4) ** (1 / 2.4)
        h = r * ((1 - np.clip(d, 0, 1) ** 3) ** 0.6 - sunk)
        at = np.ix_(rows % N, cols % N)
        on = (h > high[at]) & (d < 1)
        high[at] = np.where(on, h, high[at])
        which[at] = np.where(on, rng.uniform(0.2, 1.0), which[at])
    return high, which


def cells(rng, count, stretch=1.0):
    """Distance to the nearest crack between shards, metres, and a value for each shard."""
    p = rng.random((count, 2)) * [METRES, METRES * stretch]
    size = [METRES, METRES * stretch]
    # Cracks wander a little, as they do in real stone.
    u, v = (x + noise(rng, 1.6, 2, 60) * 0.007) % METRES, (y + noise(rng, 1.6, 2, 60) * 0.005) % METRES
    d, i = cKDTree(p, boxsize=size).query(np.dstack([u, v * stretch]).reshape(-1, 2) % size, k=2)
    return (d[:, 1] - d[:, 0]).reshape(N, N), rng.random(count)[i[:, 0]].reshape(N, N)


def save(name, bright, height, bumps=1.0):
    height = height - height.mean()
    gx = (np.roll(height, -1, 1) - np.roll(height, 1, 1)) / (2 * PX) * bumps
    gy = (np.roll(height, -1, 0) - np.roll(height, 1, 0)) / (2 * PX) * bumps
    u8 = lambda a: (np.clip(a, 0, 1) * 255).round().astype(np.uint8)
    # A slope of 1 fills the range.
    Image.fromarray(np.dstack([u8(bright), u8(unit(height)), u8(gx * 0.5 + 0.502), u8(gy * 0.5 + 0.502)]), "RGBA").save(Path(sys.argv[1]) / f"ground_{name}.png")
    print(name, "steepest", np.percentile(np.hypot(gx, gy), 99).round(2), "brightness", bright.mean().round(3))


def sand():
    rng = np.random.default_rng(1)
    # Wind ripples a hand apart, steeper on the lee side, that fork and fade.
    drift = noise(rng, 2.2, 1, 6) * 0.035
    waves = 16
    phase = (y + drift) / METRES * waves
    s = phase % 1.0
    ripple = np.where(s < 0.68, s / 0.68, (1 - s) / 0.32)
    ripple = ripple ** 1.4 * unit(noise(rng, 2.0, 1, 5)) ** 0.7
    ripple = gaussian_filter(ripple, 2.0, mode="wrap")
    grains = noise(rng, 0.0, 170, 512)
    stones, which = pebbles(rng, 900, 0.0025, 0.016)
    height = ripple * 0.012 + noise(rng, 1.6, 4, 90) * 0.0006 + grains * 0.00010 + stones
    bright = 0.5 + 0.12 * (ripple - 0.4) + 0.06 * grains + 0.03 * noise(rng, 1.2, 3, 60)
    # Dark grains gather in the troughs.
    bright -= 0.10 * np.clip(noise(rng, 0.4, 60, 400) - 1.1, 0, 1) * (1 - ripple)
    bright = np.where(which > 0, 0.22 + 0.45 * which + 0.03 * grains, bright)
    save("sand", bright, height)


def snow():
    rng = np.random.default_rng(2)
    # Hard wind-cut snow over ice: long low scallops, bare glassy patches, fine frost.
    cut = noise(rng, 1.9, 2, 40, stretch=0.6)
    lips = np.clip(cut, -0.4, 1.6)
    bare = gaussian_filter(np.clip((-cut - 0.6) / 0.5, 0, 1), 4, mode="wrap")
    crack, _ = cells(rng, 26)
    line = np.exp(-((crack / 0.004) ** 2))
    frost = noise(rng, 0.2, 120, 512)
    height = lips * 0.006 + frost * 0.00016 * (1 - bare) + noise(rng, 1.5, 8, 120) * 0.0007 * (1 - bare) - line * 0.002 * bare
    bright = 0.56 + 0.06 * np.clip(cut, -1, 1.5) + 0.035 * frost * (1 - bare) - 0.17 * bare + 0.16 * line * bare
    save("snow", bright, height)


def dust():
    rng = np.random.default_rng(3)
    # Powder with clods, grit and small pits.
    height = noise(rng, 1.7, 2, 200) * 0.0045
    for _ in range(70):
        r = 0.008 * 6 ** (rng.random() ** 2)
        cx, cy = rng.random(2) * METRES
        dx, dy = (x - cx + 1) % METRES - 1, (y - cy + 1) % METRES - 1
        d = np.hypot(dx, dy) / r
        height += r * 0.28 * (np.where(d < 1, d * d - 0.7, 0.3 * np.exp(-((d - 1) * 3.0) ** 2)))
    clods = np.clip(noise(rng, 0.9, 25, 160) - 0.9, 0, 2)
    grains = noise(rng, 0.1, 120, 512)
    stones, which = pebbles(rng, 650, 0.002, 0.016, 0.3)
    height = height + clods * 0.0022 + grains * 0.00012 + stones
    bright = 0.5 + 0.05 * noise(rng, 1.3, 2, 60) + 0.05 * grains + 0.05 * clods
    bright = np.where(which > 0, 0.25 + 0.5 * which + 0.03 * grains, bright)
    save("dust", bright, height)


def rock():
    rng = np.random.default_rng(4)
    # Bedded stone: thin sheets broken into shards, pitted and grainy.
    big, tone = cells(rng, 46, stretch=2.2)
    fine, small = cells(rng, 420, stretch=1.8)
    split = np.exp(-((big / 0.006) ** 2))
    hair = np.exp(-((fine / 0.0025) ** 2)) * (noise(rng, 1.5, 1, 8) > 0.2)
    sheets = noise(rng, 1.1, 3, 140, stretch=5.0)
    grains = noise(rng, 0.2, 100, 512)
    pits = np.clip(noise(rng, 0.7, 30, 200) - 1.5, 0, 2)
    hump = noise(rng, 1.8, 2, 40)
    height = (tone - 0.5) * 0.016 + hump * 0.005 + (small - 0.5) * 0.003 + sheets * 0.0012 + grains * 0.00018 - split * 0.008 - hair * 0.002 - pits * 0.003
    height = gaussian_filter(height, 0.8, mode="wrap")
    bright = 0.53 + (tone - 0.5) * 0.16 + (small - 0.5) * 0.07 + 0.055 * sheets + 0.045 * grains - 0.26 * split - 0.12 * hair - 0.1 * pits
    save("rock", bright, height)


for make in (sand, snow, dust, rock):
    make()
