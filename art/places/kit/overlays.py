"""Pictures that the game lays on by itself (client/places/materials.gd), not any model: wear over walls and floors, the
grain of coarse floors and of rock up close, and the grass of lawns.

Those that lie over another picture are half see-through, because Godot takes as much away from the bumps below as they
cover. What they darken is twice as dark to make up for it, and the game doubles the bumps.

python -m art.places.kit.overlays [client/assets/places/tex]"""
import sys

import numpy as np
from PIL import Image


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def wear(size=1024):
    """Broad patches, faint runs and scuffs, which the game lays over every wall and floor (PlaceMaterials.worn)."""
    rng = np.random.default_rng(8)
    f = np.fft.fftfreq(size) * size
    fx, fy = np.meshgrid(f, f)

    def part(lo, hi, steep, ax=1, ay=1):
        q = np.hypot(fx / ax, fy / ay)
        a = np.where(q > 0, 1 / np.maximum(q, lo) ** steep, 0) * np.exp(-(q / hi) ** 2)
        z = np.fft.ifft2(np.fft.fft2(rng.standard_normal((size, size))) * a).real
        lo, hi = np.percentile(z, (1, 99))
        return np.clip((z - lo) / (hi - lo), 0, 1)

    big, mid, fine, runs = part(1.5, 40, 1.9), part(6, 160, 1.5), part(60, 500, 0.7), part(1, 200, 1.3, 18, 1)
    stain = smooth(0.62, 0.9, big * 0.6 + mid * 0.4)
    scuff = smooth(0.80, 0.95, part(14, 400, 1.0, 1, 7)) * smooth(0.5, 0.75, mid)
    v = 1 - 0.16 * big - 0.10 * mid - 0.05 * fine - 0.10 * stain - 0.07 * smooth(0.6, 1, runs) * big - 0.09 * scuff
    v = np.clip(v / np.percentile(v, 97), 0, 1)
    dirt = stain * 0.5 + 0.3 * big  # a little brown
    return np.stack([v, v * (1 - 0.02 * dirt), v * (1 - 0.055 * dirt)], 2)


COVER = 0.5


def over(c):
    """The picture that darkens what is below it to `c` of its light."""
    c = np.clip(1 - (1 - c) / COVER, 0, 1)
    c = np.where(c <= 0.0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - 0.055)
    a = np.full(c.shape[:2] + (1,), COVER)
    return Image.fromarray((np.concatenate([c, a], 2) * 255).round().astype("u1"), "RGBA")


def bumps_of(x, y):
    """From slopes along the picture's x and y."""
    n = np.stack([-x, y, np.ones_like(x)], 2)
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    return Image.fromarray(((n * 0.5 + 0.5) * 255 + 0.5).astype("u1"))


def floor_grain(size=2048, metres=5.3):
    """The wear again, with the grit, pits and hairline scratches of a slab that is walked on. For floors whose own picture is
    so wide that they blur under your feet."""
    from PIL import ImageDraw
    rng = np.random.default_rng(31)
    f = np.fft.fftfreq(size) * size
    q = np.hypot(*np.meshgrid(f, f))

    def part(lo, hi, steep):
        a = np.where((q >= lo) & (q <= hi), np.maximum(q, 1) ** -steep, 0)
        z = np.fft.ifft2(np.fft.fft2(rng.standard_normal((size, size))) * a).real
        return z / z.std()

    grit, lumps = part(250, 1000, 0.3), part(40, 300, 0.9)
    pits = np.clip(part(90, 420, 0.4) - 2.3, 0, 1.2)
    lines = Image.new("F", (size, size), 0.0)
    d = ImageDraw.Draw(lines)
    for _ in range(420):
        x, y = rng.random(2) * size
        turn, long = rng.random() * 6.283, rng.uniform(20, 190)
        dx, dy, deep = np.cos(turn) * long, np.sin(turn) * long, rng.uniform(0.2, 1.0)
        for ox in (-size, 0, size):
            for oy in (-size, 0, size):
                d.line([(x + ox, y + oy), (x + ox + dx, y + oy + dy)], fill=deep, width=1)
    lines = np.asarray(lines)
    base = np.asarray(Image.fromarray((wear() * 255).round().astype("u1")).resize((size, size), Image.BICUBIC)) / 255.0
    v = np.clip(1 - 0.028 * np.abs(grit) - 0.03 * np.clip(lumps, 0, 3) - 0.22 * pits + 0.03 * lines, 0, 1)
    high = 0.00016 * grit + 0.0004 * lumps      # metres. Nothing that is plainly a dent: on some models the picture lies mirrored, and dents would stand out
    px = metres / size
    x = (np.roll(high, -1, 1) - np.roll(high, 1, 1)) / (2 * px)
    y = (np.roll(high, -1, 0) - np.roll(high, 1, 0)) / (2 * px)
    return over(base * v[..., None]), bumps_of(x, y)


def rock_grain():
    """The moon's own bedded stone (client/world/make_ground.py), for rock whose picture is as wide as a wall."""
    z = np.asarray(Image.open("client/world/ground_rock.png")).astype(float) / 255.0
    v = z[..., 0]
    rng = np.random.default_rng(32)
    f = np.fft.fftfreq(len(v)) * len(v)
    q = np.hypot(*np.meshgrid(f, f))
    grit = np.fft.ifft2(np.fft.fft2(rng.standard_normal(v.shape)) * np.where((q > 70) & (q < 420), 1 / np.maximum(q, 1) ** 0.5, 0)).real
    grit /= grit.std()
    v = np.clip(1 + (v - np.percentile(v, 85)) * 0.6 - 0.035 * np.abs(grit), 0.76, 1)
    x = np.clip(z[..., 2] - 0.502, -0.25, 0.25) * 0.5 + 0.07 * (np.roll(grit, -1, 1) - np.roll(grit, 1, 1))
    y = np.clip(z[..., 3] - 0.502, -0.25, 0.25) * 0.5 + 0.07 * (np.roll(grit, -1, 0) - np.roll(grit, 1, 0))
    return over(np.repeat(v[..., None], 3, 2)), bumps_of(x, y)


def turf(size=1024, blades=15000):
    """A metre of mown grass from above, for the sod under the blades of a lawn: the picture and its bumps. Grey-green, since
    each sod has colours of its own (PlaceMaterials.turf)."""
    from PIL import ImageDraw
    rng = np.random.default_rng(20)
    a, h = Image.new("RGB", (size, size), (40, 38, 26)), Image.new("F", (size, size), 0.0)
    da, dh = ImageDraw.Draw(a), ImageDraw.Draw(h)
    for i in range(blades):
        up = i / blades                                      # the last drawn lie on top
        x, y = rng.random(2) * size
        turn, long, wide = rng.random() * 6.283, rng.uniform(22, 52), rng.uniform(1.6, 3.2)
        dx, dy = np.cos(turn), np.sin(turn)
        bend = rng.normal(0, 0.18) * long
        mid = (x + dx * long * 0.55 - dy * bend, y + dy * long * 0.55 + dx * bend)
        tip = (x + dx * long, y + dy * long)
        shape = [(x - dy * wide, y + dx * wide), (mid[0] - dy * wide * 0.8, mid[1] + dx * wide * 0.8), tip,
                 (mid[0] + dy * wide * 0.8, mid[1] - dx * wide * 0.8), (x + dy * wide, y - dx * wide)]
        b = (0.34 + 0.66 * up) * rng.uniform(0.72, 1.0)
        dry = rng.random() < 0.05
        col = tuple(int(255 * b * k) for k in ((1.0, 0.93, 0.62) if dry else (0.90 + rng.normal(0, 0.05), 0.97, 0.80)))
        for ox in (-size, 0, size):
            for oy in (-size, 0, size):
                if -60 < x + ox < size + 60 and -60 < y + oy < size + 60:
                    at = [(px + ox, py + oy) for px, py in shape]
                    da.polygon(at, fill=col)
                    dh.polygon(at, fill=float(0.25 + 0.75 * up + rng.uniform(-0.08, 0.08)))
    z = np.asarray(h)
    z = sum(np.roll(z, (i, j), (0, 1)) for i in (-1, 0, 1) for j in (-1, 0, 1)) / 9
    n = np.stack([(np.roll(z, 1, 1) - np.roll(z, -1, 1)) * 2.2, (np.roll(z, -1, 0) - np.roll(z, 1, 0)) * 2.2, np.ones_like(z)], 2)
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    return a, Image.fromarray(((n * 0.5 + 0.5) * 255 + 0.5).astype("u1"))


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else "client/assets/places/tex"
    worn = wear()
    over(worn).save(f"{out}/wear_a.png", optimize=True)
    over(1 - 0.28 * (1 - worn[::2, ::2])).save(f"{out}/wear_clean_a.png", optimize=True)  # for rooms that somebody cleans every night
    for name, (light, bumps) in {"grain_floor": floor_grain(), "grain_rock": rock_grain()}.items():
        light.save(f"{out}/{name}_a.png", optimize=True)
        bumps.save(f"{out}/{name}_n.jpg", quality=92, subsampling=0)
    grass, bumps = turf()
    grass.save(f"{out}/turf_a.jpg", quality=90)
    bumps.save(f"{out}/turf_n.jpg", quality=92, subsampling=0)
