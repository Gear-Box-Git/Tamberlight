"""Snow, sand or dust blown over the edge of a yard, so that a slab does not end in one clean line on the land."""
import functools
import json
import math
import re

import numpy as np

from .mesh import Mesh, _rgb, rx, ry


def _land(pale, red, k=0.3):
    """The colour of open ground, `k` of the way from its pale to its red, to go with the textures, whose mean is 0.66."""
    return tuple((_rgb(pale) * (1 - k) + _rgb(red) * k) / 0.66)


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
    over = np.where(corner, 1.5 * np.maximum(np.roll(over, 1), np.roll(over, -1)) + 0.3, over)     # further, as it goes across the corner
    out = np.roll(rim, -1, 0) - np.roll(rim, 1, 0)
    out = np.column_stack([out[:, 1], -out[:, 0]]) / np.linalg.norm(out, axis=1)[:, None]
    out *= np.sign((out * (rim - mid)).sum(1))[:, None]
    low = np.zeros(n)
    for x, z, r in gaps:
        low = np.maximum(low, np.clip((r + 1.2 - np.hypot(*(rim - [x, z]).T)) / 1.2, 0, 1))

    def fall(v):       # runs out level where it meets the land, and only then goes under it
        t = min(v / TOE, 1)
        return (land + 0.03) * (0.35 * t + 0.65 * t * t * (3 - 2 * t)) + (drop - land) * max(v - TOE, 0) / (1 - TOE)

    def f(u, v):
        k, j = round(u * n) % n, round(v * 9)
        v = max(j - 1, 0) / 8
        x, z = rim[k] + out[k] * (w[k] * v + (0.05 if j else -0.6 - over[k]))       # laps over the edge of the yard
        top = (0.015 + 0.04 * min(over[k], lap) if j else -0.012) - 0.9 * low[k]
        return x, top - fall(v) + 0.05 * math.sin(9 * a[k] + ph[3]) * math.sin(math.pi * min(v / TOE, 1)), z
    q = Mesh().sheet(mat, f, n, 9, color=color, both=False)
    m.merge(lay(q, turn))
    ww = sum(wide) / 2
    slope = [((0, 0.02), (TOE, -land - 0.03)), ((TOE, -land - 0.03), (1, -drop))]

    def solid(at, yaw, across, fan=0.0):
        for (v0, y0), (v1, y1) in slope:      # two flat pieces, as the drift is steeper further out
            r, ln = ry(yaw) @ rx(math.degrees(math.atan2(y0 - y1, ww * (v1 - v0)))), math.hypot(y0 - y1, ww * (v1 - v0))
            c = ry(yaw) @ np.array([0, (y0 + y1) / 2, ww * (v0 + v1) / 2])
            m.collide((across * (1 if isinstance(at, tuple) else (v0 + v1)) + fan * ww * v1, 0.4, ln), np.array([at[0], 0, at[1]]) + c - r @ np.array([0, 0.2, 0]), r)
    way = np.unwrap(np.arctan2(*(np.roll(pts, -1, 0) - pts).T))
    bend = np.abs((way - np.roll(way, 1) + math.pi) % (2 * math.pi) - math.pi)
    bend = np.where(bend < 0.75, bend, 0)       # sharper corners get a fan of their own
    bend = np.maximum(bend, np.roll(bend, -1))
    for i, (p0, p1, p2) in enumerate(zip(np.roll(pts, 1, 0), pts, np.roll(pts, -1, 0))):
        d = p2 - p1
        e = np.array([d[1], -d[0]]) / np.hypot(*d)
        e *= np.sign(e @ (p1 - mid))
        solid(tuple((p1 + p2) / 2), math.degrees(math.atan2(e[0], e[1])), np.hypot(*d), min(bend[i], 0.75))
        a, b = (p1 - p0) / np.hypot(*(p1 - p0)), d / np.hypot(*d)
        if a @ b < 0.7:         # and the fan at a corner
            for turn in (-22.5, 22.5):
                solid(p1, math.degrees(math.atan2(*(a - b))) + turn, ww * 0.8)
    return m


def lay(q, turn=0.0):
    """Turns a sheet of sand or snow face up and paints it from above, so that nothing is stretched, its rows along the land's."""
    c, e = math.cos(math.radians(turn)), math.sin(math.radians(turn))
    for parts in q.parts.values():
        for ps in parts:
            ps[1][ps[1][:, 1] < 0] *= -1
            ps[2][:] = ps[0][:, [0, 2]] @ np.array([[c, e], [-e, c]])       # east and south
    return q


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

# what lies about on each kind of ground: the colours of client/world/world.gd over the mean of the texture
PAINT = {"sand": ("#AD805C", "#996749"), "salt": ("#DBD1BF", "#DBD1BF"), "snow": ("#C9D0D6", "#B4BEC8"), "dust": ("#85827D", "#736F69")}
SAND = dict(mat="blown_sand", color=_land(*PAINT["sand"]))
SALT = dict(mat="blown_sand", color=_land(*PAINT["salt"]))
ICE = dict(mat="blown_snow", color=_land(*PAINT["snow"]))
DUST = dict(mat="blown_dust", color=_land(*PAINT["dust"]))


@functools.cache
def _sites():
    """Which way each outpost faces, and how far the open ground lies under its yard: 0.2 m unless `under` says otherwise."""
    with open("data/world/sites.ron") as f:
        found = re.findall(r'scene: "(\w+)"([^\n]*)\n\s*place: Ground\([^)]*heading: ([-\d.]+)', f.read())
    return {name: (float(turn), float((re.search(r"under: ([\d.]+)", rest) or [0, 0.2])[1])) for name, rest, turn in found}


def lie(p, kind):
    """One of the kinds above as it lies at the place `p`: as red as the land there, and with its rows turned the way the land's run."""
    colors = PAINT["salt" if kind is SALT else kind["mat"][6:]]
    red = min(max((0.75 - _ground()[p.name]["tone"]) / 0.5, 0), 1)
    return {**kind, "color": _land(*colors, red), "turn": heading(p), "land": _sites()[p.name][1]}


@functools.cache
def _ground():
    """What the land round each outpost is painted with: crates/tl-world/examples/site_ground.rs writes it."""
    with open("art/places/kit/land.json") as f:
        return json.load(f)


def heading(p):
    return _sites()[p.name][0]
