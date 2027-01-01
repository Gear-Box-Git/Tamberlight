"""Seamless texture sets made from noise. Albedo is near-white so material colours can tint it.
Each set is <name>_a.jpg (colour), <name>_n.jpg (normal, OpenGL), <name>_r.jpg (AO, roughness, 0)."""
import os
import zlib

import numpy as np
from PIL import Image
from scipy.spatial import cKDTree

S = 1024


def noise(rng, scale, rough=1.0, size=S, aniso=(1, 1)):
    """Tileable noise, 0..1. `scale` is the largest feature as a fraction of the tile."""
    f = np.fft.fftfreq(size) * size
    fx, fy = np.meshgrid(f / aniso[0], f / aniso[1])
    r = np.hypot(fx, fy)
    lo = 1 / scale
    amp = np.where(r > 0, 1 / np.maximum(r, lo) ** (1 + rough), 0) * np.exp(-(lo / np.maximum(r, 1e-6)) ** 4 * 0.2)
    z = np.fft.ifft2(np.fft.fft2(rng.standard_normal((size, size))) * amp).real
    a, b = np.percentile(z, (1, 99))
    return np.clip((z - a) / (b - a), 0, 1)


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def cells(rng, nx, ny, jitter=0.8, size=S):
    """Tileable Voronoi: (distance to the nearest edge in cells, cell number)."""
    pts = np.array([((i + 0.5 + jitter * (rng.random() - 0.5)), (j + 0.5 + jitter * (rng.random() - 0.5)))
                    for j in range(ny) for i in range(nx)])
    y, x = (np.mgrid[0:size, 0:size] + 0.5) / size
    d, k = cKDTree(pts, boxsize=(nx, ny)).query(np.stack([x * nx, y * ny], 2), 2)
    gap = np.abs(pts[k[..., 0]] - pts[k[..., 1]])
    gap = np.hypot(*np.moveaxis(np.minimum(gap, [nx, ny] - gap), -1, 0))
    return (d[..., 1] ** 2 - d[..., 0] ** 2) / gap, k[..., 0]  # twice the true distance to the edge


def rows(rng, nx, ny, gap, bond=0.5, jitter=0.0, size=S):
    """Bricks or planks: (edge mask 0 in gaps, brick number)."""
    y, x = np.mgrid[0:size, 0:size] / size
    r = np.floor(y * ny).astype(int)
    shift = (np.arange(ny) % 2) * bond + jitter * rng.random(ny)
    u = x * nx + shift[r]
    e = np.minimum(np.minimum(u % 1, 1 - u % 1) / nx, np.minimum(y * ny % 1, 1 - y * ny % 1) / ny)
    return smooth(gap * 0.4, gap, e), (np.floor(u).astype(int) % nx) + r * nx


def _hull(rng, size=2048, metres=8.0):
    """Painted station skin, 8 m to the tile: panels of many sizes with sunk seams, fastener rows, small doors and wear."""
    px = size / metres
    big, fine = noise(rng, 0.4, 1.0, size), noise(rng, 0.012, 0.5, size)
    grit = noise(rng, 0.06, 0.8, size)
    a, h, r = np.ones((size, size)), np.zeros((size, size)), np.full((size, size), 0.86)
    seam = np.zeros((size, size))
    todo, panels = [(0.0, 0.0, metres, metres)], []
    while todo:
        x, y, w, d = todo.pop()
        if max(w, d) > 3.1 or (max(w, d) > 1.7 and rng.random() < 0.45):
            t = [0.5, 0.375, 0.625][rng.integers(3)]
            t = round(t * max(w, d) * 4) / 4 / max(w, d)
            if w > d * (0.8 + 0.5 * rng.random()):
                todo += [(x, y, w * t, d), (x + w * t, y, w - w * t, d)]
            else:
                todo += [(x, y, w, d * t), (x, y + d * t, w, d - d * t)]
        else:
            panels.append((x, y, w, d))
    yy, xx = (np.mgrid[0:size, 0:size] + 0.5) / px

    def edge(x, y, w, d, s, rad=0.0):
        """Distance inwards from the edge of a round-cornered box, in metres."""
        qx, qy = np.abs(xx[s] - x - w / 2) - w / 2 + rad, np.abs(yy[s] - y - d / 2) - d / 2 + rad
        return -(np.hypot(np.maximum(qx, 0), np.maximum(qy, 0)) + np.minimum(np.maximum(qx, qy), 0) - rad)

    def area(x, y, w, d):
        return np.s_[max(0, int(y * px)):int((y + d) * px + 1), max(0, int(x * px)):int((x + w) * px + 1)]
    for x, y, w, d in panels:
        s = area(x, y, w, d)
        e = edge(x, y, w, d, s)
        in_ = e >= 0
        a[s] = np.where(in_, 0.90 + 0.10 * rng.random(), a[s])
        r[s] = np.where(in_, 0.78 + 0.16 * rng.random(), r[s])
        seam[s] = np.maximum(seam[s], np.where(in_, 1 - smooth(0.004, 0.010, e), 0))
        step = 0.125
        for along, across, n in ((w, d, 0), (d, w, 1)):  # fasteners in a row just inside each edge
            u, v = ((xx[s] - x), (yy[s] - y)) if n == 0 else ((yy[s] - y), (xx[s] - x))
            du = (u % step) - step / 2
            for q in (0.05, across - 0.05):
                k = np.hypot(du, v - q) * in_ + 9 * ~in_
                if n:  # the corner already has one
                    k = k + 9 * (np.minimum(u, along - u) < 0.12)
                h[s] += 0.5 * (1 - smooth(0.007, 0.012, k)) - 0.25 * smooth(0.011, 0.014, k) * (1 - smooth(0.014, 0.019, k))
                a[s] -= 0.12 * smooth(0.010, 0.014, k) * (1 - smooth(0.014, 0.020, k))
        if min(w, d) > 1.1 and rng.random() < 0.4:  # a small door or cover with its own seam and two latches
            ww, dd = 0.35 + 0.4 * rng.random(), 0.3 + 0.35 * rng.random()
            x0, y0 = x + 0.2 + (w - ww - 0.4) * rng.random(), y + 0.2 + (d - dd - 0.4) * rng.random()
            s = area(x0, y0, ww, dd)
            e = edge(x0, y0, ww, dd, s, 0.07)
            seam[s] = np.maximum(seam[s], 1 - smooth(0.004, 0.009, np.abs(e - 0.012)))
            h[s] += 0.35 * smooth(0.015, 0.03, e)
            a[s] *= 1 - (0.10 * rng.random() + 0.02) * (e > 0.015)
            for q in (0.3, 0.7):
                k = np.maximum(np.abs(xx[s] - x0 - ww * q) - 0.03, np.abs(yy[s] - y0 - 0.05) - 0.012)
                h[s] += 0.5 * (1 - smooth(-0.002, 0.004, k))
                a[s] -= 0.25 * (1 - smooth(0, 0.004, k))
    dirt = np.clip(np.asarray(Image.fromarray((seam * 255).astype(np.uint8)).resize((size // 32,) * 2, Image.BOX).resize((size,) * 2, Image.BICUBIC), float) / 255, 0, 1)
    wear = smooth(0.72, 0.9, grit) * smooth(0.05, 0.25, dirt)
    a = a * (0.95 + 0.07 * big) - 0.45 * dirt * (0.4 + 0.6 * grit) - 0.10 * wear - 0.55 * seam + 0.02 * (fine - 0.5)
    h = h - 1.2 * seam + 0.012 * fine
    return np.repeat(np.clip(a, 0, 1)[..., None], 3, 2), h, np.clip(r + 0.10 * big - 0.05 + 0.15 * wear, 0, 1), 1 - 0.6 * seam, 0.55


def _sets(name, rng):
    n = lambda s, r=1.0, **k: noise(rng, s, r, **k)
    grey = lambda v: np.repeat(np.clip(v, 0, 1)[..., None], 3, 2)
    if name == "metal_paint":
        big, fine = n(0.5), n(0.03, 0.6)
        streak = n(0.25, 0.8, aniso=(5, 0.6))
        scuff = smooth(0.86, 0.95, n(0.08, 0.7)) * smooth(0.5, 0.8, big)
        a = 0.93 + 0.07 * big - 0.04 * smooth(0.6, 1, streak) - 0.07 * scuff + 0.03 * (fine - 0.5)
        return grey(a), 0.25 * fine + 0.15 * big - 0.3 * scuff, 0.80 + 0.2 * big - 0.12 * scuff, np.ones_like(a), 0.2
    if name == "hull":
        return _hull(rng)
    if name in ("concrete", "damp_concrete", "damp_slab"):
        big, mid, fine = n(0.5), n(0.12), n(0.015, 0.3)
        pits = smooth(0.93, 0.98, n(0.012, 0.2))
        a = 0.80 + 0.16 * big + 0.08 * (mid - 0.5) + 0.05 * (fine - 0.5) - 0.18 * pits
        h, r, ao = 0.2 * mid + 0.12 * fine - 0.4 * pits, 0.9 + 0.1 * mid, 1 - 0.3 * pits
        if name == "concrete":
            return grey(a), h, r, ao, 1.2
        y, x = np.mgrid[0:S, 0:S] / S
        if name == "damp_concrete":
            k = 2
            e = np.minimum(np.minimum(x * k % 1, 1 - x * k % 1), np.minimum(y * k % 1, 1 - y * k % 1)) / k
            joint = 1 - smooth(0.0004, 0.0016, e)
            wet = smooth(0.55, 0.92, n(0.38, 1.7, aniso=(0.55, 1.6)))  # thin damp patches that fade out
            r = 0.52 + 0.22 * mid
            line = 0.5
        else:
            e, who = cells(rng, 3, 3, 0.9)
            joint = 1 - smooth(0.002, 0.010, e + 0.008 * (fine - 0.5))
            a = a * (0.97 + 0.05 * rng.random(9)[who])
            pool = n(0.35, 1.3, aniso=(0.7, 1.4))
            wet, near = smooth(0.36, 0.60, pool), smooth(0.27, 0.44, pool)  # long pools, soft at the edge
            r = 0.86 + 0.14 * mid
            line = 0.22
        if name == "damp_concrete":
            a = (a - line * joint) * (1 - 0.24 * wet)
            r = r * (1 - wet) + 0.13 * wet + 0.3 * joint * (1 - wet)
            return grey(a), (h - 0.8 * joint) * (1 - wet) ** 3, r, ao, 0.8
        a = (a - line * joint) * (1 - 0.42 * near - 0.08 * wet)  # damp, so dark and flat, a little before the water starts
        gloss = smooth(0.46, 0.54, wet)  # half-gloss mirrors the sun as a white band, so keep that part thin
        r = r * (1 - gloss) + 0.05 * gloss + 0.3 * joint * (1 - gloss)
        return grey(a), (h - 0.8 * joint) * (1 - near) + 0.12 * near, r, ao, 0.8
    if name == "terrazzo":
        e, who = cells(rng, 60, 60, 1.0)
        tone = rng.random(3600)[who]
        chip = smooth(0.15, 0.35, e) * (tone > 0.45)
        a = 0.93 + 0.05 * n(0.4) - 0.22 * chip * (rng.random(3600)[who] - 0.2)
        return grey(a), 0 * a, 0.75 + 0.25 * n(0.3), np.ones_like(a), 0.1
    if name == "wood":
        edge, who = rows(rng, 1, 10, 0.0016, 0.37, 1.0)
        off = rng.random(10)[who % 10]
        g = n(0.35, 0.8, aniso=(0.07, 5.0))
        ring = 0.5 + 0.5 * np.sin(2 * np.pi * (g * 7 + off * 5))
        fine = n(0.05, 0.4, aniso=(0.05, 2.0))
        a = (0.80 + 0.09 * ring + 0.09 * fine) * (0.86 + 0.16 * off) * (0.72 + 0.28 * edge)
        return np.stack([a, a * 0.97, a * 0.93], 2), 0.05 * ring + 0.12 * fine + 0.35 * edge, 0.82 + 0.18 * fine, 0.75 + 0.25 * edge, 1.0
    if name == "plaster":
        big, mid, fine = n(0.6), n(0.15), n(0.02, 0.4)
        run = n(0.3, 0.9, aniso=(7, 0.5))
        bare = 0.6 * smooth(0.93, 0.98, n(0.25, 0.8))
        a = 0.80 + 0.16 * big - 0.14 * smooth(0.55, 1, run) + 0.06 * (mid - 0.5)
        c = np.stack([a, a * (0.985 - 0.02 * run), a * (0.96 - 0.05 * run)], 2)
        c = c * (1 - bare[..., None]) + np.array([0.62, 0.47, 0.38]) * bare[..., None] * (0.8 + 0.3 * mid[..., None])
        return c, 0.5 * mid + 0.25 * fine - 0.7 * bare, 0.92 + 0.08 * mid, 1 - 0.15 * bare, 0.8
    if name == "brick":
        edge, who = rows(rng, 8, 20, 0.0055)
        t = rng.random(160)[who]
        fine, mid = n(0.03, 0.5), n(0.2)
        a = (0.68 + 0.32 * t) * (0.9 + 0.2 * (fine - 0.5)) * (0.86 + 0.16 * mid)
        c = np.stack([a, a * 0.96, a * 0.93], 2)
        mortar = np.array([0.95, 1.0, 1.0]) * (0.68 + 0.15 * mid[..., None])
        return c * edge[..., None] + mortar * (1 - edge[..., None]), edge * (0.8 + 0.3 * t) + 0.3 * fine, 0.9 + 0.1 * fine, 0.6 + 0.4 * edge, 2.2
    if name == "flagstone":  # worn paving, 0.8 x 0.5 m a stone, sand in the joints and a little damp where feet do not dry it
        edge, who = rows(rng, 5, 8, 0.007, 0.45, 0.6)
        t, tilt, warm = rng.random(40)[who], rng.random(40)[who], rng.random(40)[who]
        big, mid, fine = n(0.5, 0.9), n(0.12), n(0.015, 0.4)
        damp = smooth(0.35, 0.95, big)
        a = (0.74 + 0.26 * t) * (0.84 + 0.2 * mid + 0.12 * (fine - 0.5)) * (1 - 0.16 * damp)
        c = np.stack([a, a * (0.95 + 0.03 * warm), a * (0.88 + 0.08 * warm)], 2)
        sand = np.array([0.72, 0.62, 0.5]) * (0.7 + 0.3 * mid[..., None])
        return c * edge[..., None] + sand * (1 - edge[..., None]), edge * (0.8 + 0.12 * tilt) + 0.16 * mid + 0.05 * fine, 0.95 - 0.22 * damp * edge, 0.6 + 0.4 * edge, 1.5
    if name == "rock":
        layer = n(0.35, 0.7, aniso=(0.25, 1.6))
        band = 0.5 + 0.5 * np.sin(2 * np.pi * (np.mgrid[0:S, 0:S][0] / S * 6 + 1.4 * n(0.6)))
        big, fine = n(0.3), n(0.03, 0.5)
        h = 0.9 * layer + 0.5 * big + 0.25 * fine + 0.25 * band
        a = 0.62 + 0.24 * layer + 0.1 * band + 0.1 * (fine - 0.5)
        return np.stack([a, a * (0.93 + 0.04 * band), a * (0.88 + 0.07 * band)], 2), h, 0.95 + 0 * a, 0.65 + 0.35 * smooth(0.2, 0.6, layer), 2.0
    if name == "strata":  # canyon wall, 60 m a tile: level beds of uneven thickness, cut into blocks, coloured like client/world/ground.gdshader
        y, x = np.mgrid[0:S, 0:S] / S
        big, mid, fine = n(0.5), n(0.12), n(0.02, 0.4)
        at = (y + 0.006 * (big - 0.5) + 0.003 * (mid - 0.5)) % 1
        thick = rng.choice([1.0, 1.4, 2.2, 3.5, 5.0], 22, p=[0.3, 0.25, 0.2, 0.15, 0.1])
        top = np.r_[0, np.cumsum(thick) / thick.sum()]
        bed = np.clip(np.searchsorted(top, at, "right") - 1, 0, 21)
        level = np.minimum(at - top[bed], top[bed + 1] - at)
        count = np.maximum(3, np.round(1 / (thick / thick.sum() * (1.5 + 3.5 * rng.random(22))))).astype(int)  # blocks along each bed
        u = (x + 0.012 * (mid - 0.5)) * count[bed] + rng.random(22)[bed]
        jog = 0.6 * rng.random((22, count.max() + 1))
        k = np.floor(u).astype(int) % count[bed]
        a0, a1 = jog[bed, k], 1 + jog[bed, (k + 1) % count[bed]]
        before = u % 1 < a0
        who = np.where(before, (k - 1) % count[bed], k)
        side = np.where(before, a0 - u % 1, np.minimum(u % 1 - a0, a1 - u % 1)) / count[bed]
        whole = (rng.random(22) < 0.35)[bed]  # some beds are not cracked at all
        crack = np.maximum(1 - smooth(0.0008, 0.0035, level), (1 - smooth(0.0006, 0.0028, side)) * ~whole * smooth(0.3, 0.6, big))
        dark, pale, block = rng.random(22)[bed], rng.random(22)[bed], rng.random((22, count.max()))[bed, who]
        fold = smooth(0.35, 0.85, n(0.25, 0.8, aniso=(0.12, 3.0)))  # thin lines inside a bed
        c = np.array([0.83, 0.70, 0.66]) * np.ones((S, S, 1))
        c += (np.array([0.60, 0.47, 0.44]) - c) * (0.75 * (dark < 0.3))[..., None]
        c += (np.array([1.0, 0.99, 0.98]) - c) * (0.42 * (pale < 0.28))[..., None]
        a = (0.90 + 0.14 * block + 0.10 * (mid - 0.5) + 0.12 * (fine - 0.5) - 0.12 * fold) * (1 - 0.42 * crack)
        out = rng.random(22)[bed] * 0.7 + 0.4 * block
        return c * a[..., None], (0.8 * out + 0.25 * mid + 0.15 * fine) * (1 - crack), 0.95 + 0 * a, 1 - 0.45 * crack, 1.6
    if name == "crazing":
        big, fine = n(0.5), n(0.03, 0.5)
        e1, who = cells(rng, 12, 12, 1.0)
        e2, _ = cells(rng, 24, 24, 1.0)
        crack = 1 - smooth(0.0, 0.05, e1 + 0.05 * (fine - 0.5))
        hair = (1 - smooth(0.0, 0.05, e2)) * smooth(0.5, 0.8, big)
        a = 0.93 + 0.05 * big + 0.03 * rng.random(144)[who] - 0.20 * crack - 0.09 * hair
        return grey(a), 0.7 * big + 0.05 * fine - 0.12 * crack, 0.85 + 0.15 * big, 1 - 0.2 * crack, 0.8
    if name == "tile":
        edge, who = rows(rng, 8, 8, 0.0035, 0.0)
        a = (0.95 + 0.05 * rng.random(64)[who]) * (0.7 + 0.3 * edge)
        return grey(a), edge, 0.6 + 0.4 * (1 - edge), 0.7 + 0.3 * edge, 1.0
    if name == "cloth":  # threads 2 mm apart, uneven, and hardly any in the colour, so that they can't ripple from afar
        y, x = np.mgrid[0:S, 0:S] / S
        big, wob = n(0.4), n(0.08)
        a, b = n(0.02, 0.5, aniso=(0.15, 4)), n(0.02, 0.5, aniso=(4, 0.15))  # thick and thin threads
        w = 0.5 + 0.25 * np.sin(2 * np.pi * x * 256 + 1.5 * wob) + 0.25 * np.sin(2 * np.pi * y * 256 + 1.5 * wob)
        return grey(0.89 + 0.04 * big + 0.04 * (a + b - 1) + 0.02 * w), 0.10 * w + 0.12 * (a + b) + 0.35 * big, 0.95 + 0 * w, 1 + 0 * w, 0.7
    if name == "hide":  # leather: small pebbles and long soft creases
        e, who = cells(rng, 110, 110, 1.0)
        big, crease = n(0.35), n(0.2, 0.8, aniso=(0.4, 1.6))
        peb = smooth(0.0, 0.45, e)
        fold = smooth(0.0, 0.035, np.abs(crease - 0.5))
        a = 0.86 + 0.08 * big + 0.05 * peb - 0.05 * (1 - fold)
        return grey(a), 0.16 * peb + 0.12 * fold + 0.3 * big, 0.86 + 0.14 * (1 - peb), 0.9 + 0.1 * peb, 0.8
    if name == "grating":
        y, x = np.mgrid[0:S, 0:S] / S
        bar = np.maximum((x * 32 % 1) < 0.22, (y * 8 % 1) < 0.10).astype(float)
        return grey(0.85 + 0.1 * n(0.2)), bar * 0.6, 0.9 + 0 * bar, bar, 0.6
    raise KeyError(name)


NAMES = ["metal_paint", "hull", "concrete", "damp_concrete", "damp_slab", "terrazzo", "wood", "plaster", "brick",
         "flagstone", "rock", "strata", "tile", "cloth", "hide", "grating", "crazing"]


def _wear(size=1024):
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
    c = np.stack([v, v * (1 - 0.02 * dirt), v * (1 - 0.055 * dirt)], 2)
    c = np.where(c <= 0.0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - 0.055)
    return Image.fromarray((c * 255).round().astype("u1"))


def _turf(size=1024, blades=15000):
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


def _rooms(size=1024):
    """Four lamplit rooms, two by two, as seen through a window: for walls people pass close by. They glow by themselves."""
    from PIL import ImageDraw, ImageFilter
    half, out = size // 2, Image.new("RGB", (size, size))
    rng = np.random.default_rng(5)
    for k, (wall, cloth, lamp) in enumerate((((214, 164, 104), (150, 60, 44), 0.35), ((190, 170, 130), (72, 104, 98), 0.62), ((206, 146, 92), (196, 170, 120), 0.5), ((176, 156, 120), (92, 76, 110), 0.3))):
        im = Image.new("RGB", (half, half), tuple(int(c * 0.62) for c in wall))
        d, q = ImageDraw.Draw(im), lambda *v: [(x * half, y * half) for x, y in v]
        shade = lambda c, f: tuple(int(x * f) for x in c)
        d.polygon(q((0, 0), (1, 0), (0.8, 0.2), (0.2, 0.2)), shade(wall, 0.8))   # ceiling
        d.polygon(q((0, 1), (1, 1), (0.8, 0.8), (0.2, 0.8)), (74, 48, 32))      # floor
        d.polygon(q((0.2, 0.2), (0.8, 0.2), (0.8, 0.8), (0.2, 0.8)), wall)
        d.rectangle([0.2 * half, 0.77 * half, 0.8 * half, 0.8 * half], (96, 66, 44))
        dark = (58, 40, 30)
        if k % 2 == 0:  # a dresser with plates and a door
            d.rectangle([0.27 * half, 0.5 * half, 0.5 * half, 0.8 * half], dark)
            for y in (0.36, 0.44):
                d.rectangle([0.27 * half, y * half, 0.5 * half, (y + 0.012) * half], dark)
                for i in range(5):
                    x = 0.285 + 0.043 * i
                    d.ellipse([x * half, (y - 0.036) * half, (x + 0.034) * half, y * half], shade((226, 214, 190), 0.75 + 0.25 * rng.random()))
            d.rectangle([0.6 * half, 0.36 * half, 0.74 * half, 0.8 * half], (104, 74, 50))
        else:  # a picture, shelves of books and the back of a chair
            d.rectangle([0.3 * half, 0.32 * half, 0.45 * half, 0.45 * half], dark)
            d.rectangle([0.315 * half, 0.335 * half, 0.435 * half, 0.435 * half], (128, 146, 140))
            for y in (0.42, 0.55, 0.68):
                d.rectangle([0.54 * half, y * half, 0.76 * half, (y + 0.012) * half], dark)
                x = 0.545
                while x < 0.74:
                    b, h = 0.012 + 0.012 * rng.random(), 0.06 + 0.035 * rng.random()
                    d.rectangle([x * half, (y - h) * half, (x + b) * half, y * half], [(140, 58, 44), (62, 92, 84), (188, 152, 84), (74, 66, 92)][rng.integers(4)])
                    x += b + 0.003
        d.polygon(q((0.08, 0.86), (0.62, 0.86), (0.7, 0.93), (0.0, 0.93)), (122, 84, 54))  # table by the window
        d.rectangle([0, 0.93 * half, 0.7 * half, half], (70, 46, 30))
        lx, ly = lamp * half, 0.3 * half
        d.line([lx, 0, lx, ly], (30, 24, 20), 3)
        a = np.asarray(im.filter(ImageFilter.GaussianBlur(1.2)), float)
        y, x = np.mgrid[0:half, 0:half]
        r = np.hypot(x - lx, y - ly * 1.15) / half
        a = a * (0.34 + 1.1 * np.exp(-(r / 0.36) ** 2))[..., None] + np.array([255, 214, 150]) * np.exp(-(r / 0.055) ** 2)[..., None]
        im = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
        d = ImageDraw.Draw(im)
        d.polygon([(lx - 26, ly + 6), (lx + 26, ly + 6), (lx + 9, ly - 16), (lx - 9, ly - 16)], (60, 44, 34))
        for side in (0, 1):  # curtains drawn back, folds lit from behind
            for i in range(7):
                x0, x1 = 0.03 * i, 0.03 * (i + 1)
                c = shade(cloth, 0.55 + 0.4 * (i % 2))
                e = 0.55 + 0.05 * i
                v = [(x0, 0), (x1, 0), (x1 * e, 1), (x0 * e, 1)]
                d.polygon(q(*[(1 - x, y) if side else (x, y) for x, y in v]), c)
        out.paste(im, (half * (k % 2), half * (k // 2)))
    return out


def build(out):
    os.makedirs(out, exist_ok=True)
    _rooms().save(f"{out}/rooms_a.jpg", quality=90)
    _wear().save(f"{out}/wear_a.jpg", quality=92)
    turf, bumps = _turf()
    turf.save(f"{out}/turf_a.jpg", quality=90)
    bumps.save(f"{out}/turf_n.jpg", quality=92, subsampling=0)
    for name in NAMES:
        a, h, r, ao, k = _sets(name, np.random.default_rng(zlib.crc32(name.encode())))
        dx = (np.roll(h, 1, 1) - np.roll(h, -1, 1)) * k * 4
        dy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * k * 4
        nrm = np.stack([dx, dy, np.ones_like(h)], 2)
        nrm /= np.linalg.norm(nrm, axis=2, keepdims=True)
        im = lambda v: Image.fromarray((np.clip(v, 0, 1) * 255 + 0.5).astype(np.uint8))
        if name == "grating":  # holes live in alpha
            im(np.dstack([a, ao])).save(f"{out}/{name}_a.png", optimize=True)
        else:
            im(a).save(f"{out}/{name}_a.jpg", quality=88)
        im(nrm * 0.5 + 0.5).save(f"{out}/{name}_n.jpg", quality=92, subsampling=0)
        im(np.stack([ao, r, 0 * r], 2)).save(f"{out}/{name}_r.jpg", quality=88)
