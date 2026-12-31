"""One piece of printed paper as a thin mesh: a slight curl, pins or tape, and a soft shadow behind it.

Knows nothing of ships or places. x is right, y is up, z comes out of the wall, in metres, and the sheet is
centred on the origin with the wall at z = 0. `shipkit/print.py` and the place kit's `Mesh.printed()` turn the
result into their own meshes.
"""
import json
import math
from functools import lru_cache
from pathlib import Path

import numpy as np

SETS = Path(__file__).resolve().parent / "sets"
SHADOW = "print_shadow"
LIFT = .0018                # a pinned sheet stands this far off the board where it is held
SHADE = .0007               # and its shadow lies this far off the board, so the two never flicker
PINS = ("pin_red", "pin_blue", "pin_yellow", "pin_green", "pin_white", "steel")
COLS, ROWS = 4, 6


@lru_cache(None)
def load(name):
    return json.loads((SETS / f"{name}.json").read_text())


def size(name, sheet):
    """Width and height in metres."""
    w, h = load(name)["sheets"][sheet]["mm"]
    return w / 1000, h / 1000


def paper_colour(name, sheet):
    return load(name)["sheets"][sheet]["paper"]


class Piece:
    """Vertices, one (u, v) each with v downwards, and faces wound anticlockwise from the front."""

    def __init__(self, material):
        self.material, self.v, self.uv, self.f = material, [], [], []

    def add(self, v, uv, f):
        b = len(self.v)
        self.v += v
        self.uv += uv
        self.f += [tuple(b + i for i in q) for q in f]

    def triangles(self):
        return [(q[0], q[k], q[k + 1]) for q in self.f for k in range(1, len(q) - 1)]

    def normals(self):
        """One smooth normal for each vertex."""
        v, t = np.array(self.v), np.array(self.triangles())
        face, n = np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]]), np.zeros((len(self.v), 3))
        for k in range(3):
            np.add.at(n, t[:, k], face)
        return n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)


def _lift(hold, curl, lean):
    """How far off the wall the paper stands, for u across (-.5 to .5) and t down (0 to 1)."""
    if hold == "flat":
        return lambda u, t: LIFT * .5
    if hold == "four":
        return lambda u, t: LIFT + curl * .45 * math.sin(math.pi * t) * (.35 + .65 * math.cos(math.pi * u))
    if hold == "lying":
        return lambda u, t: .0012 + curl * .5 * (abs(2 * u) ** 3) * (abs(2 * t - 1) ** 3) * (1 if u * lean > 0 else .35)
    return lambda u, t: LIFT + curl * (t ** 2.3) * (.75 + .5 * u * lean + .35 * abs(2 * u) ** 3) + curl * .12 * (1 - t) ** 3 * abs(2 * u) ** 3


def build(name, sheet, hold="one", curl=.010, lean=1, pins=0, scale=1.0, shadow=True):
    """A list of Pieces: the sheet with its pins or tape, then its shadow.

    hold: "one" or "two" pins along the top, "four" pins, "tape" at the top corners, "flat" for a stuck-down card,
    "lying" for a loose sheet on a table, "clip" for paper held at the top by something else.
    curl: how far the loose end stands off, in metres. lean: which bottom corner curls more, 1 or -1.
    pins: which pin colour to start from.
    """
    d = load(name)
    s = d["sheets"][sheet]
    w, h = (q / 1000 * scale for q in s["mm"])
    u0, v0, u1, v1 = s["uv"]
    lift = _lift(hold, curl, lean)
    nx, ny = (1, 1) if hold == "flat" else (COLS, ROWS)
    front = Piece(f"print_{name}")
    at = lambda i, j, dz=0: ((i / nx - .5) * w, (.5 - j / ny) * h, lift(i / nx - .5, j / ny) + dz)
    grid = [(i, j) for j in range(ny + 1) for i in range(nx + 1)]
    q = lambda i, j: (j * (nx + 1) + i, (j + 1) * (nx + 1) + i, (j + 1) * (nx + 1) + i + 1, j * (nx + 1) + i + 1)
    cells = [q(i, j) for j in range(ny) for i in range(nx)]
    front.add([at(i, j) for i, j in grid], [(u0 + (u1 - u0) * i / nx, v0 + (v1 - v0) * j / ny) for i, j in grid], cells)
    if hold not in ("flat", "lying"):            # its blank back, seen from below where the end curls up
        front.add([at(i, j, -.0004) for i, j in grid], [tuple(d["patches"]["back"])] * len(grid), [c[::-1] for c in cells])

    top = h / 2
    if hold in ("one", "two", "four"):
        in_ = .0068                              # close to the edge, clear of the words
        spots = [(0, top - in_)] if hold == "one" else [(-w / 2 + in_, top - in_), (w / 2 - in_, top - in_)]
        if hold == "four":
            spots += [(-w / 2 + in_, in_ - top), (w / 2 - in_, in_ - top)]
        for k, (x, y) in enumerate(spots):
            _pin(front, x, y, lift(x / w, .5 - y / h), d["patches"][PINS[(pins + k * 2) % 5] if pins >= 0 else "steel"])
    elif hold == "tape":
        for sx in (-1, 1):
            _tape(front, sx * (w / 2 - .003), top - .003, -45 * sx + 4 * lean, lift(sx * .5, 0), d["patches"]["tape"])
    out = [front]
    if shadow:
        out.append(_shadow(w, h, lift, nx, ny))
    return out


def _pin(p, x, y, z, uv, n=8):
    rings = [(.0030, 0), (.0040, .0020), (.0030, .0048), (.0011, .0060)]
    v = [(x + r * math.cos(2 * math.pi * k / n), y + r * math.sin(2 * math.pi * k / n), z + dz) for r, dz in rings for k in range(n)]
    f = [(a * n + k, a * n + (k + 1) % n, (a + 1) * n + (k + 1) % n, (a + 1) * n + k) for a in range(len(rings) - 1) for k in range(n)]
    p.add(v, [tuple(uv)] * len(v), f + [tuple(range((len(rings) - 1) * n, len(rings) * n))])


def _tape(p, x, y, deg, z, uv, l=.042, w=.015):
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    v = [(x + a * c - b * s, y + a * s + b * c, z + .0005) for a, b in ((-l / 2, -w / 2), (l / 2, -w / 2), (l / 2, w / 2), (-l / 2, w / 2))]
    p.add(v, [tuple(uv)] * 4, [(0, 1, 2, 3)])


def _shadow(w, h, lift, nx, ny):
    """Dark behind the sheet, fading out past its edge. It is wider, softer and lower where the paper stands further off."""
    nx, ny = max(nx, 2), max(ny, 3)
    edge = ([(i / nx - .5, 0) for i in range(nx)] + [(.5, j / ny) for j in range(ny)]
            + [(.5 - i / nx, 1) for i in range(nx)] + [(-.5, 1 - j / ny) for j in range(ny)])
    inner, outer = [], []
    for u, t in edge:
        z = lift(u, t)
        soft = .0035 + z * .9
        x, y = u * w, (.5 - t) * h - z * .75
        ox, oy = (0 if abs(u) < .499 else math.copysign(1, u)), (1 if t == 0 else -1 if t == 1 else 0)
        inner.append((x - ox * soft * .5, y - oy * soft * .5, SHADE))
        outer.append((x + ox * soft, y + oy * soft, SHADE))
    n = len(edge)
    p = Piece(SHADOW)
    p.add(inner + outer + [(0, 0, SHADE)], [(.98, .5)] * n + [(.02, .5)] * n + [(.98, .5)],
          [(k, (k + 1) % n, n + (k + 1) % n, n + k) for k in range(n)] + [((k + 1) % n, k, 2 * n) for k in range(n)])
    return p
