"""Makes ground_noise.png: seamless noise. R broad, G cracks, B and A the slope of R (128 = level)."""
import sys
import numpy as np
from PIL import Image

N = 512
rng = np.random.default_rng(117)
fx, fy = np.meshgrid(np.fft.fftfreq(N) * N, np.fft.fftfreq(N) * N)
f = np.hypot(fx, fy)
f[0, 0] = 1


def noise(power, low, high):
    band = np.where((f >= low) & (f <= high), f ** -power, 0)
    n = np.fft.ifft2(np.fft.fft2(rng.standard_normal((N, N))) * band).real
    return n / n.std()


broad = noise(1.5, 2, 200)
cracks = np.clip(np.abs(noise(1.3, 4, 60)) * 1.6, 0, 1)
gx = np.roll(broad, -1, 1) - np.roll(broad, 1, 1)
gy = np.roll(broad, -1, 0) - np.roll(broad, 1, 0)
s = 0.22 / np.hypot(gx, gy).std()
u8 = lambda a: (np.clip(a, 0, 1) * 255).round().astype(np.uint8)
Image.fromarray(np.dstack([u8(broad * 0.18 + 0.5), u8(cracks), u8(gx * s + 0.5), u8(gy * s + 0.5)]), "RGBA").save(sys.argv[1])
