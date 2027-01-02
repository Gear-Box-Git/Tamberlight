"""Makes broken_stone.png: seamless freshly broken rock. R height, G cracks (1 in the crack), B and A the slope of the height (128 = level)."""
import sys
import numpy as np
from PIL import Image

N = 512
rng = np.random.default_rng(41)
v, u = np.meshgrid((np.arange(N) + 0.5) / N, (np.arange(N) + 0.5) / N, indexing="ij")
fx, fy = np.meshgrid(np.fft.fftfreq(N) * N, np.fft.fftfreq(N) * N)
f = np.hypot(fx, fy)
f[0, 0] = 1


def noise(power, low, high):
    n = np.fft.ifft2(np.fft.fft2(rng.standard_normal((N, N))) * np.where((f >= low) & (f <= high), f ** -power, 0)).real
    return n / n.std()


def chips(count, lean):
    """Flat faces that meet in sharp edges: at each spot the highest of many leaning pyramids, each with its own number of sides."""
    best = np.full((N, N), -9.0)
    x, y = u + 0.008 * warp[0], v + 0.008 * warp[1]
    for a, b in rng.random((count, 2)):
        dx, dy = (x - a + 0.5) % 1 - 0.5, (y - b + 0.5) % 1 - 0.5
        turn, sides, way, tip = rng.random() * 6.3, rng.integers(3, 6), rng.random() * 6.3, lean * rng.random() ** 0.5
        fall = np.max([np.cos(turn + 6.2832 * k / sides) * dx + np.sin(turn + 6.2832 * k / sides) * dy for k in range(sides)], axis=0)
        best = np.maximum(best, 0.35 * rng.random() / count ** 0.5 - 1.5 * fall - 0.5 * np.hypot(dx, dy) + tip * (np.cos(way) * dx + np.sin(way) * dy))
    return best


def slope(h):
    return (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * N / 2, (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * N / 2


def crack(count, wide, share):
    """Lines along the borders between cells, open along only a share of their length."""
    first, second = np.full((N, N), 9.0), np.full((N, N), 9.0)
    x, y = u + 0.011 * warp[0], v + 0.011 * warp[1]
    for a, b in rng.random((count, 2)):
        d = np.hypot((x - a + 0.5) % 1 - 0.5, ((y - b + 0.5) % 1 - 0.5) * 1.5)
        first, second = np.minimum(first, d), np.maximum(first, np.minimum(second, d))
    where = noise(1.5, 1, 9)
    gate = np.clip((where - np.quantile(where, 1 - share)) * 2, 0, 1)
    gap = second - first
    return np.clip(1 - gap / np.maximum(np.hypot(*slope(gap)), 0.7) / (wide * (0.4 + 0.6 * gate)), 0, 1) * np.minimum(1, gate * 3)


warp = noise(1.6, 2, 40), noise(1.6, 2, 40)
cracks = np.maximum(crack(9, 0.007, 0.5), crack(40, 0.005, 0.35) * 0.7)
high = chips(45, 1.3) + 0.5 * chips(420, 1.3) + 0.0018 * noise(0.8, 20, 220)
high -= 0.02 * cracks
gx, gy = slope(high)
s = 0.22 / np.hypot(gx, gy).mean()
low, top = np.quantile(high, [0.01, 0.99])
u8 = lambda a: (np.clip(a, 0, 1) * 255).round().astype(np.uint8)
Image.fromarray(np.dstack([u8((high - low) / (top - low)), u8(cracks), u8(gx * s + 0.502), u8(gy * s + 0.502)]), "RGBA").save(sys.argv[1], optimize=True)
