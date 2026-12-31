"""Makes the small tiling surface textures shared by all gear.

Each is one RGBA picture: R,G surface slope, B light and dark, A roughness (0.5 = no change).
Everything is generated from noise here; nothing is taken from elsewhere.
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image

N = 512
OUT = Path(__file__).resolve().parents[2] / "client" / "assets" / "gear" / "tex"
rng = np.random.default_rng(117)
X, Y = np.meshgrid(np.arange(N) / N, np.arange(N) / N)


def noise(fx, fy, falloff=1.0):
    """Tiling noise with features about 1/fx by 1/fy of the tile, scaled to -1..1."""
    kx = np.fft.fftfreq(N, 1 / N)[None, :] / fx
    ky = np.fft.fftfreq(N, 1 / N)[:, None] / fy
    k = np.sqrt(kx ** 2 + ky ** 2)
    band = np.exp(-(k ** 2)) if falloff == 0 else 1 / (1 + k ** 2) ** falloff
    band[0, 0] = 0
    a = np.fft.ifft2(np.fft.fft2(rng.standard_normal((N, N))) * band).real
    return a / np.abs(a).max()


def save(name, height, tone, rough, depth):
    dx = (np.roll(height, -1, 1) - np.roll(height, 1, 1)) * depth
    dy = (np.roll(height, -1, 0) - np.roll(height, 1, 0)) * depth
    im = np.stack([0.5 - dx, 0.5 - dy, 0.5 + 0.5 * tone, 0.5 + 0.5 * rough], -1)
    OUT.mkdir(parents=True, exist_ok=True)
    Image.fromarray((np.clip(im, 0, 1) * 255).astype(np.uint8), "RGBA").save(OUT / f"{name}.png", optimize=True)


def scratches(count, length):
    a = np.zeros((N, N))
    for _ in range(count):
        x, y, t = rng.random(2).tolist() + [rng.normal(0, 0.5)]
        n = int(rng.uniform(0.2, 1) * length)
        s = np.arange(n)
        a[(y * N + s * np.sin(t)).astype(int) % N, (x * N + s * np.cos(t)).astype(int) % N] = rng.uniform(0.3, 1)
    return a


def metal():
    fine, blotch, s = noise(180, 180), noise(6, 6, 1.5), scratches(130, 90)
    save("metal", fine * 0.15 - s * 0.35, blotch * 0.35 + s * 0.25 + fine * 0.1, blotch * 0.55 - s * 0.3, 0.35)


def brushed():
    lines, blotch = noise(4, 260, 1.5), noise(5, 5, 1.5)
    save("brushed", lines * 0.5, lines * 0.25 + blotch * 0.2, blotch * 0.4 + lines * 0.3, 0.35)


def wood():
    warp = noise(2, 5, 2) * 0.12 + noise(3, 14, 2) * 0.03
    rings = np.sin((Y + warp) * 2 * np.pi * 9) * 0.5 + 0.5
    pores = np.clip(noise(14, 230, 1.2) - 0.22, 0, 1) * 2.2
    figure = noise(3, 9, 1.8)
    save("wood", -pores, 0.45 - rings ** 3 * 0.75 - pores * 0.7 + figure * 0.35, pores * 0.8 + figure * 0.2, 0.6)


def canvas():
    a = np.sin(X * 2 * np.pi * 64) * np.sign(np.sin(Y * 2 * np.pi * 32))
    b = np.sin(Y * 2 * np.pi * 64) * np.sign(np.sin(X * 2 * np.pi * 32))
    weave, wear = np.maximum(a, b), noise(5, 5, 1.5)
    save("canvas", weave * 0.5 + noise(8, 8, 1.5), wear * 0.35 + weave * 0.18, wear * 0.2 + 0.2, 0.35)


def leather():
    pts = rng.random((900, 2))
    near, second = np.full((N, N), 9.0), np.full((N, N), 9.0)
    for px, py in pts:
        dx, dy = np.abs(X - px), np.abs(Y - py)
        d = np.minimum(dx, 1 - dx) ** 2 + np.minimum(dy, 1 - dy) ** 2
        second = np.where(d < near, near, np.minimum(second, d))
        near = np.minimum(near, d)
    cell = np.clip((np.sqrt(second) - np.sqrt(near)) * 60, 0, 1)
    wear = noise(4, 4, 1.5)
    save("leather", cell * 0.6, wear * 0.4 + cell * 0.2 - 0.1, -cell * 0.25 + wear * 0.3, 0.35)


def polymer():
    grain, blotch = noise(120, 120, 0), noise(5, 5, 1.5)
    save("polymer", grain * 0.6, blotch * 0.18, blotch * 0.3 + grain * 0.1, 0.35)


def ceramic():
    lines = np.sin((X + noise(2, 3, 2) * 0.10) * 2 * np.pi * 14)
    fine, blotch = noise(50, 12, 1.2), noise(3, 3, 1.5)
    save("ceramic", lines * 0.45 + fine * 0.35, lines * 0.16 + blotch * 0.3 + fine * 0.15, blotch * 0.4, 0.45)


if __name__ == "__main__":
    for make in (metal, brushed, wood, canvas, leather, polymer, ceramic):
        if len(sys.argv) < 2 or make.__name__ in sys.argv[1:]:
            make()
