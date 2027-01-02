"""Snow, sand or dust blown over the edge of a yard, so that a slab does not end in one clean line on the land."""
import functools
import json
import math
import re

import numpy as np

from .mesh import Mesh, _rgb, rx, ry


MEAN = {"sand": 0.632, "salt": 0.632, "snow": 0.738, "bare ice": 0.738 / 0.96, "dust": 0.682}       # how bright each texture is as a whole, in linear light


def _land(kind, k=0.3):
    """The colour of open ground, `k` of the way from its pale to its red, to go with a texture that is not white."""
    pale, red = PAINT[kind]
    return tuple((_rgb(pale) * (1 - k) + _rgb(red) * k) / MEAN[kind])


def blown(m, outline, seed=1, wide=(3.4, 5.6), drop=1.1, mat="snow", color=1.0, lap=0.0, gaps=(), turn=0.0, land=0.2):
    """From the edge of a convex XZ outline with its top at y=0 down into the ground, never the same width twice.
    `lap` is how far it may lie over the slab, metres. `gaps` are (x, z, radius) kept clear, where a ramp leaves.
    `turn` is the way the place faces, so that the rows in the sand run on from those of the land, and
    `land` how far the open ground lies under it: see `lie`."""
    pts = np.asarray(outline, float)
    mid, g = pts.mean(0), np.random.default_rng(seed)
    rim = np.vstack([p0 + (p1 - p0) * np.linspace(0, 1, max(1, round(np.hypot(*(p1 - p0)) / 1.2)), endpoint=False)[:, None]
                     for p0, p1 in zip(pts, np.roll(pts, -1, 0))])
    n = len(rim)
    ph, a = g.random(7) * 6.28, np.linspace(0, 2 * math.pi, n, endpoint=False)
    along = np.hypot(*(np.roll(pts, -1, 0) - pts).T).sum()
    wave = lambda metres, p: np.sin(round(along / metres) * a + p)      # whole waves, so that the ends meet
    w = 0.5 + 0.22 * wave(22, ph[0]) + 0.17 * wave(10, ph[1]) + 0.11 * wave(5.5, ph[2])
    w = wide[0] + (wide[1] - wide[0]) * np.clip(w, 0, 1)
    over = lap * np.clip(0.4 + 0.3 * wave(17, ph[4]) + 0.25 * wave(8, ph[5]) + 0.2 * wave(5, ph[6]), 0, 1)
    to, fro = np.roll(rim, -1, 0) - rim, rim - np.roll(rim, 1, 0)
    corner = (to * fro).sum(1) < 0.7 * np.hypot(*to.T) * np.hypot(*fro.T)
    near = np.array([min((np.hypot(*(c - r)) for c in rim[corner]), default=99.0) for r in rim])
    over = np.where(corner, np.minimum(1.5 * np.maximum(np.roll(over, 1), np.roll(over, -1)) + 0.3, 0.55), np.minimum(over, 0.33 * near))      # little at a corner, or the two sides would cross there and fold
    out = np.roll(rim, -1, 0) - np.roll(rim, 1, 0)
    out = np.column_stack([out[:, 1], -out[:, 0]]) / np.linalg.norm(out, axis=1)[:, None]
    out *= np.sign((out * (rim - mid)).sum(1))[:, None]
    out[corner] *= 1.2       # the sand goes on round a corner, not across it
    low = np.zeros(n)
    for x, z, r in gaps:
        low = np.maximum(low, np.clip((r + 1.2 - np.hypot(*(rim - [x, z]).T)) / 1.2, 0, 1))

    def fall(v):       # runs out level where it meets the land, and only then goes under it
        t = min(v / TOE, 1)
        return (land + UNDER) * (0.35 * t + 0.65 * t * t * (3 - 2 * t)) + (drop - land - UNDER) * max(v - TOE, 0) / (1 - TOE)

    def f(u, v):
        k, j = round(u * n) % n, round(v * 9)
        v = TOE * max(j - 1, 0) / 7 if j < 9 else 1      # one row just where the level part ends
        x, z = rim[k] + out[k] * (w[k] * v + (0.05 if j else -0.6 - over[k]))       # laps over the edge of the yard
        top = (0.015 + 0.04 * min(over[k], lap) if j else -0.012) - 0.9 * low[k]
        return x, top - fall(v) + 0.03 * math.sin(9 * a[k] + ph[3]) * math.sin(math.pi * min(v / TOE, 1)), z
    q = Mesh().sheet(mat, f, n, 9, color=color, both=False)
    m.merge(lay(q, turn))
    _solid(m, rim, out, w * TOE * 0.88, low, corner, -land - 0.02)      # to where the land is, which is solid itself
    return m


def _solid(m, rim, out, w, low, corner, foot):
    """Boxes from the rim down to y = `foot`, `w` metres out: one for each few steps along it, as wide as the sand is there, and
    two across each corner. None where it is `low`."""
    def ramp(mid, e, across, deep):
        r = ry(math.degrees(math.atan2(e[0], e[1]))) @ rx(math.degrees(math.atan2(0.02 - foot, deep)))
        c = mid + e * deep / 2
        m.collide((across, 0.4, math.hypot(0.02 - foot, deep)), np.array([c[0], (0.02 + foot) / 2, c[1]]) - r @ np.array([0, 0.2, 0]), r)

    n, k0 = len(rim), 0
    near = corner | np.roll(corner, 1) | np.roll(corner, -1)
    out = out * w[:, None] * 1.06
    for k in range(1, n + 1):
        if k < n and k - k0 < 2 and not near[k] and not near[k0] and (low[k] > 0.1) == (low[k0] > 0.1):
            continue
        k0, k1, all_ = k, k % n, np.arange(k0, k + 1) % n
        a, b, oa, ob = rim[all_[0]], rim[k1], out[all_[0]], out[k1]
        d = (b - a) / np.hypot(*(b - a))
        e = np.array([d[1], -d[0]])
        e *= np.sign(e @ (oa + ob))
        if low[all_].max() < 0.1:
            side = [q @ d for q in (a, b, *([] if corner[all_[0]] else [a + oa]), *([] if corner[k1] else [b + ob]))]
            ramp(d * (min(side) + max(side)) / 2 + e * (a @ e), e, max(side) - min(side), (0.35 * max(oa @ e, ob @ e) + 0.65 * min(oa @ e, ob @ e)))
    for k in np.flatnonzero(corner & (low < 0.1)):
        for t in (-22.5, 22.5):
            e = (ry(t) @ np.array([out[k][0], 0, out[k][1]]))[[0, 2]]
            deep = np.hypot(*e) * 0.9
            ramp(rim[k], e / np.hypot(*e), deep / 2, deep)


def lay(q, turn=0.0):
    """Turns a sheet of sand or snow face up and paints it from above, so that nothing is stretched, its rows along the land's."""
    c, e = math.cos(math.radians(turn)), math.sin(math.radians(turn))
    for parts in q.parts.values():
        for ps in parts:
            ps[1][ps[1][:, 1] < 0] *= -1
            ps[2][:] = ps[0][:, [0, 2]] @ np.array([[c, e], [-e, c]])       # east and south
    return q


def field(m, x0, x1, z0, z1, mat, color, cell=1.5, seed=3):
    """A level yard of sand or snow at y = 0, lighter and darker in patches as the land is, so that its texture does not show as a grid."""
    g = np.random.default_rng(seed)
    waves = [(*(g.normal(0, 1, 2) / s), g.random() * 6.28) for s in (7.0, 5.0, 3.5, 2.5, 2.0)]

    def shade(u, v):
        x, z = x0 + (x1 - x0) * u, z0 + (z1 - z0) * v
        return np.asarray(color) * (1 + 0.07 * sum(math.sin(a * x + b * z + c) for a, b, c in waves))
    return m.sheet(mat, lambda u, v: (x0 + (x1 - x0) * u, 0.0, z1 + (z0 - z1) * v), max(1, round((x1 - x0) / cell)), max(1, round((z1 - z0) / cell)),
                   color=lambda u, v: shade(u, 1 - v), both=False)


def tongues(m, rect, n, seed=1, clear=(), **kind):
    """What the wind has left lying on a yard of (x0, x1, z0, z1): `n` long thin patches, none within r of a place (x, z, r) in `clear`."""
    g = np.random.default_rng(seed)
    x0, x1, z0, z1 = rect
    done = []
    for _ in range(60 * n):
        if len(done) == n:
            break
        long, wide = g.uniform(4, 11), g.uniform(1.0, 2.6)
        long = min(long, 0.5 * (x1 - x0))
        x, z = g.uniform(x0 + 0.62 * long, x1 - 0.62 * long), g.uniform(z0 + wide, z1 - wide)
        near = lambda a, b: math.hypot(max(abs(a - x) - 0.6 * long, 0), b - z) - 0.8 * wide
        if any(near(a, b) < r for a, b, r in clear) or any(near(a, b) < 3 for a, b in done):
            continue
        done.append((x, z))
        ph = g.random(4) * 6.28

        def f(u, v):
            t = -2 * math.pi * u
            r = v * (1 + 0.16 * math.sin(2 * t + ph[0]) + 0.13 * math.sin(3 * t + ph[1]) + 0.1 * math.sin(5 * t + ph[2]) + 0.03 * math.sin(7 * t + ph[3]))
            return x + long / 2 * r * math.cos(t), 0.05 * (1 - v * v) - 0.006 * v, z + wide / 2 * r * math.sin(t) * (1 - 0.35 * math.cos(t))
        m.merge(lay(Mesh().sheet(kind["mat"], f, 72, 5, color=kind["color"], both=False), kind.get("turn", 0.0)))
    return m


def round_yards(m, rects, seed=1, gaps=(), clear=(), **k):
    """`blown` round yards of (x0, x1, z0, z1) that touch, but not where they meet each other or the rectangles in `clear`."""
    for i, (x0, x1, z0, z1) in enumerate(rects):
        c = [(x0, z0), (x1, z0), (x1, z1), (x0, z1)]
        meet = []
        for (ax, az), (bx, bz) in zip(c, c[1:] + c[:1]):
            for t in np.linspace(0, 1, 2 + int(math.hypot(bx - ax, bz - az))):
                x, z = ax + (bx - ax) * t, az + (bz - az) * t
                if any(a - 0.1 < x < b + 0.1 and d - 0.1 < z < e + 0.1 for n, (a, b, d, e) in enumerate([*rects, *clear]) if n != i):
                    meet.append((x, z, 0.8))
        blown(m, c, seed + i, gaps=[*gaps, *meet], **k)
    return m


TOE = 0.8       # how far out a drift meets it
UNDER = 0.07    # and how far under it the level part ends, metres, so that it has met it by then wherever it is thickest

# what lies about on each kind of ground: the colours of client/world/world.gd over the mean of the texture
PAINT = {"sand": ("#AD805C", "#996749"), "salt": ("#DBD1BF", "#DBD1BF"), "snow": ("#C9D0D6", "#B4BEC8"), "bare ice": ("#7F98A8", "#7F98A8"), "dust": ("#85827D", "#736F69")}
SAND = dict(mat="blown_sand", color=_land("sand"))
SALT = dict(mat="blown_sand", color=_land("salt"))
ICE = dict(mat="blown_snow", color=_land("snow"))
DUST = dict(mat="blown_dust", color=_land("dust"))


# how much darker than its tone says the land round a place is, where it lies in a hollow of the clouds that ground.gdshader paints. Measured from above
SHADE = {"windfall": 0.92}


@functools.cache
def _sites():
    """Which way each outpost faces, and how far the open ground lies under its yard: 0.2 m unless `under` says otherwise."""
    with open("data/world/sites.ron") as f:
        found = re.findall(r'scene: "(\w+)"([^\n]*)\n\s*place: Ground\([^)]*heading: ([-\d.]+)', f.read())
    return {name: (float(turn), float((re.search(r"under: ([\d.]+)", rest) or [0, 0.2])[1])) for name, rest, turn in found}


def lie(p, kind):
    """One of the kinds above as it lies at the place `p`: as red as the land there, and with its rows turned the way the land's run."""
    soil = "salt" if kind is SALT else kind["mat"][6:]
    if soil == "snow" and _ground()[p.name]["salt"] > 0.9:      # the wind has swept it clean there
        soil = "bare ice"
    red = min(max((0.75 - _ground()[p.name]["tone"]) / 0.5, 0), 1)
    return {**kind, "color": tuple(c * SHADE.get(p.name, 1) for c in _land(soil, red)), "turn": heading(p), "land": _sites()[p.name][1]}


@functools.cache
def _ground():
    """What the land round each outpost is painted with: crates/tl-world/examples/site_ground.rs writes it."""
    with open("art/places/kit/land.json") as f:
        return json.load(f)


def heading(p):
    return _sites()[p.name][0]
