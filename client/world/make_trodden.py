"""Makes trodden.png: seamless trodden grit with chips of rock in it, 1.3 metres wide on a cave's floor.
R tone (128 = the floor's own), G chips (1 on a chip), B and A the slope of the height (128 = level)."""
import sys
import numpy as np
from PIL import Image

N, WIDE = 1024, 1.3
rng = np.random.default_rng(52)
fx, fy = np.meshgrid(np.fft.fftfreq(N) * N, np.fft.fftfreq(N) * N)
f = np.hypot(fx, fy)
f[0, 0] = 1


def noise(power, low, high):
    n = np.fft.ifft2(np.fft.fft2(rng.standard_normal((N, N))) * np.where((f >= low) & (f <= high), f ** -power, 0)).real
    return n / n.std()


# Heights in millimetres: trodden hollows, clods and sand.
soft = 1.5 * noise(1.8, 3, 40) + 0.5 * noise(1.0, 30, 160) + 0.22 * noise(0.3, 120, 420)
high, chip, tone = soft.copy(), np.zeros((N, N)), np.zeros((N, N))
gather = noise(1.5, 1, 5)  # chips lie together, not evenly
mm = WIDE * 1000 / N
done = 0
while done < 1500:
    x, y = rng.integers(0, N, 2)
    if gather[y, x] < rng.normal(0.3, 0.7):
        continue
    done += 1
    r = min(3.0 * rng.random() ** -0.55, 24.0)  # most are crumbs
    k = int(r * 1.6 / mm) + 2
    v, u = np.mgrid[-k:k + 1, -k:k + 1] * mm
    sides, turn, squash = rng.integers(4, 7), rng.random() * 6.3, 0.6 + 0.4 * rng.random()
    edge = np.max([(np.cos(turn + 6.2832 * s / sides + j) * u + np.sin(turn + 6.2832 * s / sides + j) * v) / o
                   for s, j, o in zip(range(sides), rng.normal(0, 0.25, sides), rng.uniform(squash, 1, sides))], axis=0)
    way = rng.random() * 6.3
    top = np.minimum((r - edge) * 1.1, r * 0.38 + 0.22 * (np.cos(way) * u + np.sin(way) * v))  # a flat leaning top and steep sides
    rows, cols = np.ix_((y + np.arange(-k, k + 1)) % N, (x + np.arange(-k, k + 1)) % N)
    mine = (top > 0) & (soft[rows, cols].mean() + top > high[rows, cols])
    high[rows, cols] = np.where(mine, soft[rows, cols].mean() + top, high[rows, cols])
    chip[rows, cols] = np.where(mine, 1, chip[rows, cols])
    tone[rows, cols] = np.where(mine, rng.normal(0, 0.11), tone[rows, cols])


def blur(a, wide):
    return np.fft.ifft2(np.fft.fft2(a) * np.exp(-2 * (np.pi * f * wide / mm / N) ** 2)).real


high = blur(high, 0.8)
chip = blur(chip, 0.6)
pit = np.clip((high - blur(high, 7)) / 5, -1, 1)  # dust lies dark in the hollows and round each chip
shade = 0.5 + 0.16 * pit + 0.022 * noise(0.2, 100, 500) * (1 - chip) + 0.035 * noise(1.4, 2, 60) + tone * chip
gx, gy = [(np.roll(high, -1, a) - np.roll(high, 1, a)) / (2 * mm) for a in (1, 0)]
u8 = lambda a: (np.clip(a, 0, 1) * 255).round().astype(np.uint8)
Image.fromarray(np.dstack([u8(shade), u8(chip), u8(gx * 0.5 + 0.502), u8(gy * 0.5 + 0.502)]), "RGBA").save(sys.argv[1], optimize=True)
