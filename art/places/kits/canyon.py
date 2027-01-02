"""Vantry canyon kit: far-off city blocks, bridges, tram, and the furniture of the landing pad.

Pivots
  cy_block_*  90 m of terrace street as one piece. The front edge of the terrace is z=0, looking to
              +Z over the drop; buildings climb the slope behind. Made to be seen from 100 m or more.
  cy_bridge_* 46 m of bridge along X, deck at y=0.
  pt_*        port furniture. Stands on y=0, front to +Z.
"""
import math

import numpy as np

from ..kit.mesh import I3, Mesh, catenary, rx, ry, rz, smooth_path
from ..kit.place import Kit
from ..vantry import goods as VG
from ..vantry.bays import HULL, MEDIUM, SMALL
from ..vantry.goods import CREAM, G, INK
from .station import stairs, truss

KIT = Kit("canyon")
piece = KIT.piece
STOREY = 3.0
TERRACE_SLOPE = 0.13

PLASTERS = ["#CDBFA6", "#BFA684", "#D2BC98", "#A39781", "#BC946E", "#A8694C", "#D8D0C0", "#96644C"]  # sand, cream and clay, and one warm grey: a true grey looks blue beside the red rock


def quad(m, mat, at, u, v, color=1.0):
    """Flat rectangle: centre, half-width vector, half-height vector."""
    at, u, v = (np.asarray(a, float) for a in (at, u, v))
    n = np.cross(u, v)
    n /= np.linalg.norm(n)
    lu, lv = np.linalg.norm(u), np.linalg.norm(v)
    m.add(mat, [at - u - v, at + u - v, at + u + v, at - u + v], [n] * 4,
          [(-lu, lv), (lu, lv), (lu, -lv), (-lu, -lv)], [(0, 1, 2), (0, 2, 3)], color)


# ---------------------------------------------------------------- city blocks
def pane(m, on, *a, frame=None):
    """Window. Dark ones are nearly black plaster, so a whole block draws with few materials. Only a third of the
    lit ones shine by day; the light in the others is too weak to see before dusk."""
    if not on and frame is not None:  # near enough to walk up to: a real window in paint, for the same two triangles
        return room(m, *a, mat="window_dark", color=np.clip(np.asarray(frame) * 1.5 + 0.12, 0, 1))
    if on:
        x, y, z = np.asarray(a[0], float)
        day = math.sin(x * 12.9898 + y * 78.233 + z * 37.719) * 43758.5453 % 1 < 0.33
    quad(m, "window_warm" if day else "window_dusk", *a, color=1.0 if day else 0.05) if on else quad(m, "plaster", *a, color=0.035)


def room(m, at, u, v, mat="window_room", color=1.0):
    """Lit window with one of four painted rooms behind the glass. For walls that people pass close by."""
    at, u, v = (np.asarray(a, float) for a in (at, u, v))
    n = np.cross(u, v)
    k = int(abs(at @ (7.1, 3.7, 5.3))) % 4
    x, y = 0.5 * (k % 2) + 0.004, 0.5 * (k // 2) + 0.004
    m.add(mat, [at - u - v, at + u - v, at + u + v, at - u + v], [n / np.linalg.norm(n)] * 4,
          [(x, y + 0.492), (x + 0.492, y + 0.492), (x + 0.492, y), (x, y)], [(0, 1, 2), (0, 2, 3)], color)


def _opening(m, at, rot, half, tall, frame, door=None, plain=False):
    """Frame, bars and sill round a window whose pane is centred on `at` in the wall, or a whole door when `door` is its colour.
    `plain` is a flat surround only, for a row further back."""
    b = Mesh()
    if plain and door is None:
        b.box("plaster", (2 * half + 0.24, 2 * tall + 0.24, 0.04), (0, 0, 0.02), bevel=0, color=frame, skip="-z")
        m.merge(b, at, rot)
        return
    if door is not None:
        b.box("plaster", (2 * half, 2 * tall, 0.08), (0, 0, 0.04), bevel=0, color=door, skip="-z")
        for y in (-0.45, 0.4):
            b.box("plaster", (1.3 * half, 0.62 * tall, 0.03), (0, y * tall, 0.09), bevel=0, color=door * 0.75, skip="-z")
        b.box("plaster", (0.05, 0.16, 0.06), (0.75 * half, 0, 0.1), bevel=0, color=0.6, skip="-z")
    for s in (-1, 1):
        b.box("plaster", (0.12, 2 * tall + 0.24, 0.17), (s * (half + 0.05), 0, 0.085), bevel=0, color=frame, skip="-z")
    b.box("plaster", (2 * half + 0.1, 0.12, 0.17), (0, tall + 0.05, 0.085), bevel=0, color=frame, skip="-z-x+x")
    if door is None:
        b.box("plaster", (2 * half + 0.4, 0.12, 0.26), (0, -tall - 0.05, 0.13), bevel=0, color=frame * 1.25, skip="-z")
        b.box("plaster", (0.05, 2 * tall, 0.05), (0, 0, 0.075), bevel=0, color=frame, skip="-z-y+y")
        b.box("plaster", (2 * half, 0.05, 0.05), (0, 0.25 * tall, 0.075), bevel=0, color=frame, skip="-z-x+x")
    m.merge(b, at, rot)


def _balcony(m, at, w, color, frame):
    """Slab on brackets with an iron rail; `at` is the middle of its floor at the wall."""
    x, y, z = at
    iron = 0.05
    m.slab("plaster", x - w / 2, x + w / 2, y - 0.16, y, z, z + 1.1, skip="-z", color=color * 0.7)
    for s in (-1, 1):
        m.beam("plaster", (x + s * (w / 2 - 0.3), y - 0.7, z), (x + s * (w / 2 - 0.3), y - 0.14, z + 0.8), 0.1, color=frame)
        for q in (0.12, 1.0):
            m.beam("plaster", (x + s * (w / 2 - 0.04), y + q, z), (x + s * (w / 2 - 0.04), y + q, z + 1.06), 0.05, color=iron)
    for q in (0.12, 1.0):
        m.beam("plaster", (x - w / 2, y + q, z + 1.06), (x + w / 2, y + q, z + 1.06), 0.05, color=iron)
    n = max(4, round(w / 0.28))
    for i in range(n + 1):
        a = x - w / 2 + 0.04 + (w - 0.08) * i / n
        m.beam("plaster", (a, y, z + 1.06), (a, y + 1.0, z + 1.06), 0.03, color=iron)


def house(m, g, at, w, d, floors, base=8.0, lit=None, far=False, near=0):
    """One simple building with its foundation, centred at `at` on the ground. `far` leaves out what is lost
    in the haze from across the canyon: dark side windows, balconies, parapets and tanks. `near` is for walls a few metres from
    where people walk (2) or the row behind those (1): frames and sills, a door at the foot, balconies with a rail and a way out to them."""
    own = np.random.default_rng(int(1e3 * (at[0] + 500)))  # so that `near` leaves the draws from `g`, and the whole layout, alone
    frame = np.array([(0.2, 0.15, 0.11), (0.5, 0.47, 0.4), (0.12, 0.2, 0.19), (0.33, 0.12, 0.09)][own.integers(4)])
    leaf = np.array([(0.10, 0.22, 0.19), (0.32, 0.09, 0.06), (0.16, 0.2, 0.26), (0.22, 0.14, 0.08)][own.integers(4)])
    small = Mesh() if far else m
    trim = Mesh() if far else m  # with `near`, `far` leaves only what throws a shadow worth seeing: walls and balconies
    x, y, z = at
    h = floors * STOREY + 0.6 + 0.02 * int(own.integers(6))  # no two roofs side by side at quite the same height
    brick = g.random() < 0.3
    mat = "brick" if brick else "plaster"
    tone = 0.75 + 0.35 * g.random() if brick else None
    from ..kit.mesh import _rgb
    col = tone * np.ones(3) if brick else np.minimum(_rgb(PLASTERS[g.integers(len(PLASTERS))]) / _rgb("#CDBFA6") * (0.85 + 0.2 * g.random()), 1.0)
    m.slab(mat, x - w / 2, x + w / 2, y, y + h, z - d / 2, z + d / 2, skip="-y+y-z", color=col)
    m.slab("brick", x - w / 2 - 0.2, x + w / 2 + 0.2, y - base, y + 0.25, z - d / 2, z + d / 2 + 0.2, skip="-y-z", color=0.55)
    small.slab(mat, x - w / 2 - 0.18, x + w / 2 + 0.18, y + h, y + h + 0.55, z - d / 2, z + d / 2 + 0.18, skip="-z", color=col * 0.85)
    top = y + h + 0.55
    nx, nz = max(2, round(w / 3.1)), max(2, round(d / 3.1))
    lit = 0.05 + 0.2 * g.random() if lit is None else lit
    tall = 0.62 if g.random() < 0.6 else 0.85
    for f in range(floors):
        yy = y + 0.6 + STOREY * (f + 0.5)
        for i in range(nx):
            if g.random() < 0.06:
                continue
            on = g.random() < lit
            px = x - w / 2 + w * (i + 0.5) / nx
            if near and f == 0 and i == nx // 2:
                _opening(trim, (px, y + 1.32, z + d / 2), I3, 0.5, 1.08, frame, leaf)
                m.slab("brick", px - 0.8, px + 0.8, y - 0.5, y + 0.24, z + d / 2, z + d / 2 + 0.7, skip="-y-z", color=0.8)
                continue
            q = (px, yy, z + d / 2 + 0.05), (0.5, 0, 0), (0, tall, 0)
            room(m, *q) if on and not far else pane(m, on, *q, frame=None if near or far else frame)
            if near:
                _opening(trim, (px, yy, z + d / 2), I3, 0.5, tall, frame, plain=near < 2)
        for s in (-1, 1):
            for i in range(nz):
                if g.random() < 0.25:
                    continue
                on = g.random() < lit
                q = (x + s * (w / 2 + 0.05), yy, z - d / 2 + d * (i + 0.5) / nz), (0, 0, -s * 0.5), (0, tall, 0)
                room(m, *q) if on and not far else pane(m if on else small, on, *q, frame=None if near or far else frame)
                if near:
                    _opening(trim, (x + s * w / 2, yy, z - d / 2 + d * (i + 0.5) / nz), ry(90 * s), 0.5, tall, frame, plain=near < 2)
        if g.random() < 0.22:
            bw = w * (0.3 + 0.5 * g.random())
            bx = x + (w - bw) * (g.random() - 0.5)
            if near:
                if f:  # with a door in place of the window behind it
                    px = x - w / 2 + w * (min(nx - 1, max(0, round((bx - x + w / 2) / w * nx - 0.5))) + 0.5) / nx
                    _balcony(m, (px, yy - 1.35, z + d / 2), min(bw, w - 2 * abs(px - x)), col, frame)
                    _opening(trim, (px, yy + (tall - 1.35) / 2, z + d / 2 + 0.05), I3, 0.5, (tall + 1.35) / 2, frame, leaf)
                continue
            small.slab("plaster", bx - bw / 2, bx + bw / 2, yy - 1.5, yy - 0.5, z + d / 2, z + d / 2 + 1.1, skip="-z", color=col * 0.7)
    u = g.random()
    if u < 0.4:
        q = 0.3 + 0.3 * g.random()
        m.slab(mat, x - w * q / 2, x + w * q / 2, top, top + 2.6, z - d * 0.4, z, skip="-y", color=col * 0.95)
        pane(small, False, (x, top + 1.3, z + 0.05), (0.5, 0, 0), (0, 0.9, 0))
    if u > 0.55:
        small.cyl("plaster", 1.0, 1.7, (x + w * 0.25, top + 0.5, z + d * 0.15), seg=8, color=0.12)
    return h


def _joined(houses, gap=2.8, step=STOREY + 0.2):
    """Fewer boxes for a row of houses where only ships come: neighbours within a storey of each other in height share one, with
    the alley between them, which no ship fits into. The lean-tos, 4.5 m wide, are left out: they mostly stand in the next house."""
    out = []
    for b in sorted(h for h in houses if h[1] - h[0] > 4.9):
        a = out[-1] if out else None
        if a and b[0] - a[1] < gap and max(a[2], b[2]) - min(a[6], b[2]) < step:
            out[-1] = [a[0], max(a[1], b[1]), max(a[2], b[2]), min(a[3], b[3]), max(a[4], b[4]), a[5], min(a[6], b[2])]
        else:
            out.append([*b, b[2]])
    return [b[:6] for b in out]


def block(m, seed, length=90.0, rows=((-7, 3, 6), (-19, 4, 8), (-32, 6, 12)), wall=True, far=False, near=False):
    """A stretch of terrace: rows are (z of the row, fewest and most floors).
    A piece called `<name>_far` stands in for `<name>` beyond a few hundred metres, and casts its shadow unless there
    is a `<name>_shade` for that (client/places/place.gd)."""
    small = Mesh() if far else m
    g = np.random.default_rng(seed)
    # houses crowd round a few towers and leave bare rock between; `crowd` is 1 at a tower and 0 on the rock
    towers = [(length * (g.random() - 0.5) * 0.9, 9 + 9 * g.random(), 0.75 + 0.5 * g.random()) for _ in range(max(2, round(length / 32)))]
    solid = []  # of the row in hand: x from and to, top, z from and to, foot

    def stand(at, w, d, f, **k):
        h = house(m, g, at, w, d, f, **k)
        solid.append([at[0] - w / 2 - 0.18, at[0] + w / 2 + 0.18, at[1] + h + 0.55, at[2] - d / 2, at[2] + d / 2 + 0.18, at[1] - 8])

    crowd = lambda x: max(h * math.exp(-((x - c) / r) ** 2) for c, r, h in towers)
    for k, (z, lo, hi) in enumerate(rows):
        solid.clear()
        x = -length / 2 + 2 * g.random()
        while x < length / 2 - 5:
            c = crowd(x + 4)
            w = min(5.5 + 5.5 * g.random() + 2.5 * (c < 0.5), length / 2 - x)
            d = 8 + 3.5 * g.random()
            if c > 0.16 + 0.12 * g.random():
                f = max(1, round(lo * 0.6 + (hi * 1.35 - lo * 0.6) * min(c, 1.15) * (0.6 + 0.55 * g.random())))
                stand((x + w / 2, -z * TERRACE_SLOPE + 0.3, z + 3.0 * (g.random() - 0.5)), w, d, f, lit=0.12 + 0.4 * g.random() ** 1.5, far=far, near=max(0, 2 - k) * near)
                if f > 5 and g.random() < 0.5 and w > 7:  # a lean-to on the shoulder of a tall one
                    stand((x + w / 2 + (w / 2 + 1.4) * (1 if g.random() < 0.5 else -1), -z * TERRACE_SLOPE + 0.3, z + 2.5), 4.5, 6.5, max(1, f // 3), lit=0.3, far=far, near=max(0, 2 - k) * near)
            x += w + (0.0 if g.random() < 0.6 else 0.6 + 2.0 * g.random())
        for x0, x1, top, z0, z1, foot in solid if near else _joined(solid):  # people climb about on the near ones
            m.collide((x1 - x0, top - foot, z1 - z0), ((x0 + x1) / 2, (top + foot) / 2, (z0 + z1) / 2))
    if wall:  # brick retaining wall with buttresses along the drop, only where houses stand on it
        n = max(4, int(length / 6))
        for i in range(n):
            a = -length / 2 + length * i / n
            if crowd(a + length / n / 2) < 0.2:
                continue
            top = 0.5 + 0.9 * g.random()
            m.slab("brick", a, a + length / n, -9, top, 0.0, 0.9 + 0.5 * g.random(), skip="-z", color=0.62 + 0.14 * g.random())
            small.slab("brick", a + 3, a + 4.2, -9, top - 0.6, 0.9, 1.9, skip="-z", color=0.6)
    for i in range(4):  # street lamps along the edge
        m.sphere("window_warm", 0.4, (-length * 0.375 + length * 0.25 * i, 5.4, -1.0), seg=5, rings=3)
        small.beam("plaster", (-length * 0.375 + length * 0.25 * i, 0, -1.0), (-length * 0.375 + length * 0.25 * i, 5.2, -1.0), 0.16, color=0.15)
    for _ in range(5):  # stairs between rows
        x = (g.random() - 0.5) * (length - 8)
        m.beam("plaster", (x, 0.5, -1), (x, 5.2, -36), 1.8, 0.8, color=0.5)
    return m


for _f in (False, True):
    for _i in range(5):
        block(KIT.add(f"cy_block_{'abcde'[_i]}{'_far' * _f}", Mesh()), 100 + _i, far=_f)
    for _i in range(2):
        block(KIT.add(f"cy_block_low_{'ab'[_i]}{'_far' * _f}", Mesh()), 200 + _i, rows=((-6, 2, 4), (-18, 3, 6)), far=_f)
SHORT = dict(length=36, rows=((-7, 3, 5), (-19, 4, 8), (-32, 6, 10)))
block(KIT.add("cy_block_short", Mesh()), 301, **SHORT)
UNDER = dict(length=36, rows=((-7, 2, 3), (-19, 3, 4), (-32, 3, 5)))  # low enough for the tram to pass over
for _n, _s, _k in (("b", 101, {}), ("c", 102, {}), ("short", 301, SHORT), ("under", 301, UNDER)):  # the ones beside the side pads
    block(KIT.add(f"cy_block_{_n}_near", Mesh()), _s, near=True, **_k)
    block(KIT.add(f"cy_block_{_n}_near_far", Mesh()), _s, far=True, **_k)
    block(KIT.add(f"cy_block_{_n}_near_shade", Mesh()), _s, far=True, near=True, **_k)


def one_wall(m):
    """Brick becomes plaster of the same colour. From where a `_far` piece is seen nobody can tell, and it takes one draw less."""
    from ..kit.mesh import _rgb
    m.parts.setdefault("plaster", []).extend((p, n, uv, c * _rgb("#8D6853") / _rgb("#CDBFA6"), i) for p, n, uv, c, i in m.parts.pop("brick"))


_N = np.random.default_rng(8).random((97, 97))


def _noise2(x, y):
    i, j = int(math.floor(x)), int(math.floor(y))
    f, g = x - i, y - j
    f, g = f * f * (3 - 2 * f), g * g * (3 - 2 * g)
    n = lambda a, b: _N[a % 97, b % 97]
    return (n(i, j) * (1 - f) + n(i + 1, j) * f) * (1 - g) + (n(i, j + 1) * (1 - f) + n(i + 1, j + 1) * f) * g


def dusted(m, steep=0.72, tint=1.05, above=-99.0):
    """Lays dust on the rock faces above `above` that point up. The painted beds would smear along them."""
    for p, n, uv, c, i in m.parts.pop("strata"):
        face = np.cross(p[i[:, 1]] - p[i[:, 0]], p[i[:, 2]] - p[i[:, 0]])
        up = np.abs(face[:, 1]) > steep * np.maximum(np.linalg.norm(face, axis=1), 1e-9)
        up &= p[i][..., 1].mean(1) > above
        m.add("strata", p, n, uv, i[~up], c)
        used, i2 = np.unique(i[up], return_inverse=True)
        m.add("dust", p[used], n[used], p[used][:, [0, 2]], i2.reshape(-1, 3), np.clip(c[used] * tint, 0, 1))


def cliff(m, seed, w=150.0, h=62.0, run=15.0, far=False):
    """Layered rock face, standing on y=0 and leaning back `run` metres over its height. Hard beds
    stick out, soft ones are cut back, and the edges curl into the ground behind. Buttresses stand out every
    40 to 90 m, widest at the foot, with gullies between them."""
    g = np.random.default_rng(seed)
    beds = [-2.0]
    while beds[-1] < h + 2:
        beds.append(beds[-1] + (2.0 + 5.0 * g.random() if len(beds) % 2 else 0.8 + 1.4 * g.random()))
    out = [g.random() for _ in beds]
    ys = [y for a, b in zip(beds, beds[1:]) for y in (a + 0.12, b - 0.12)]
    nu, o = 60, seed * 7.3
    ribs, x = [], -w / 2 + 14 + 14 * g.random()
    while x < w / 2 - 14:
        ribs.append((x, 5 + 5 * g.random(), 4 + 4.5 * g.random()))  # middle, half width, how far out
        x += 34 + 26 * g.random()
    P, C = [], []
    for u in np.linspace(0, 1, nu + 1):
        x = (u - 0.5) * w
        edge = min(1, min(u, 1 - u) * 12)
        for k, y in enumerate(ys):
            b = k // 2
            hard = b % 2 == 0
            y1 = y + 1.6 * (_noise2(x / 26 + o, b * 0.35) - 0.5) + edge * 5.0 * (_noise2(x / 38 + o, y / 90 + 5) - 0.5)
            low = 1 - 0.55 * min(max(y / h, 0), 1)
            rib = max(a * low * math.exp(-abs((x + 3 * _noise2(y / 9 + o, 4.0) - c) / (r * (0.7 + 0.6 * low))) ** 3) for c, r, a in ribs)
            bulge = 4.2 * _noise2(x / 15 + o, y / 34) + 2.6 * _noise2(x / 5.2 + o, y / 12 + 9)
            d = 0.9 + rib + bulge * (1.0 if hard else 0.72) + (2.8 * out[b] if hard else -1.2) + 0.8 * _noise2(x / 2.9, b * 3.1 + o)
            P.append((x, y1, -run * y / h + d * edge - 2.2 * (1 - edge)))
            t = (0.9 + 0.1 * out[b]) if hard else 0.74 + 0.14 * _noise2(x / 19 + o, b * 1.7)
            C.append((t, t, t))
    P, C = np.array(P).reshape(nu + 1, len(ys), 3), np.array(C)
    # flat-shaded across beds, smooth along them
    N = np.cross(np.gradient(P, axis=0), np.gradient(P, axis=1))
    N /= np.linalg.norm(N, axis=2, keepdims=True)
    # the painted layers run level, like the ground's own beyond the panels, and sag a little
    dip = np.array([2.5 * _noise2(q[0] / 40 + o, 2.5) for q in P[:, 0]])[:, None] * np.minimum(1, (w / 2 - np.abs(P[:, 0, :1])) / 20)
    U = np.stack([P[..., 0], -P[..., 1] + dip], 2)
    c = len(ys)
    i, j = np.meshgrid(np.arange(nu), np.arange(c - 1), indexing="ij")
    k = (i * c + j).ravel()
    m.add("strata", P, N, U, np.vstack([np.column_stack([k, k + 1, k + c + 1]), np.column_stack([k, k + c + 1, k + c])]), C)
    if not far:  # the split costs a draw, and on every ledge it would keep the engine from simplifying the rock
        dusted(m, above=h - 8)


for _i in range(3):
    cliff(KIT.add(f"cy_cliff_{'abc'[_i]}", Mesh()), 3 + _i)
    cliff(KIT.add(f"cy_cliff_{'abc'[_i]}_far", Mesh()), 3 + _i, far=True)


def butte(m, seed, w, h):
    """A worn block of rock on the rim, wider than high, closed all round."""
    o = seed * 5.1
    def f(u, v):
        a, y = 2 * math.pi * u, min(1.0, v / 0.7)
        step = math.floor(y * 4) / 4 * 0.6 + y * 0.4
        r = (1 - 0.42 * step) * (0.8 + 0.4 * _noise2(3 * math.cos(a) + o + 9, 3 * math.sin(a) + 9)) * (1.0 if v <= 0.7 else (1 - v) / 0.3)
        x, z = w / 2 * r * math.cos(a), 0.38 * w * r * math.sin(a)
        rim = max(0.0, (v - 0.7) / 0.3)  # 0 at the edge of the top, 1 in its middle, where there are no more spokes to see
        high = 0.8 + 0.35 * (_noise2(math.cos(a) * 1.3 + o + 5, math.sin(a) + 5) * (1 - rim) ** 2 + 0.5 * (1 - (1 - rim) ** 2))
        return (x, h * y * high - 3 + 2.4 * min(1, 3 * rim) * (_noise2(x / 9 + o + 20, z / 9 + 20) - 0.4), z)
    m.sheet("strata", f, 32, 14, lambda u, v: 0.8 + 0.2 * _noise2(min(v, 0.7) * 14, o))
    m.parts["strata"].pop(0)  # the inside
    p, n, *_ = m.parts["strata"][0]
    n[np.linalg.norm(n, axis=1) < 0.5] = (0, 1, 0)  # all spokes meet in one point, which has no side
    dusted(m, tint=0.72)


for _i, (_w, _h) in enumerate(((70, 26), (46, 15), (110, 19))):
    butte(KIT.add(f"cy_butte_{'abc'[_i]}", Mesh()), 11 + _i, _w, _h)


def perch(m, seed, n, floors=(2, 6), far=False):
    """A handful of houses on a masonry shelf part way up a cliff. The rock starts somewhere behind z = -4."""
    small = Mesh() if far else m
    g = np.random.default_rng(seed)
    x = 0.0
    for i in range(n):
        w = 5.0 + 3.5 * g.random()
        step = 2.6 * (i - (n - 1) / 2) * (1 if seed % 2 else -1) + 1.2 * g.random()   # each a little higher than the last
        house(m, g, (x + w / 2 - 3.4 * n, step, -6.5 + 1.5 * g.random()), w, 13.0, int(g.integers(*floors)), base=9.0, lit=0.35, far=far)
        small.slab("brick", x + 0.6 - 3.4 * n, x + 1.7 - 3.4 * n, step - 9, step - 0.4, 0.2, 1.4, skip="-y-z", color=0.6)
        x += w + 0.1
    top = 3 * floors[1]
    m.collide((x, top + 8, 13), (x / 2 - 3.4 * n, (top - 8) / 2, -6.5))


for _f in (False, True):
    for _i, (_n, _s) in enumerate(((3, (2, 6)), (5, (2, 6)), (4, (2, 6)), (3, (5, 12)), (4, (4, 10)))):  # d and e are towers
        perch(KIT.add(f"cy_perch_{'abcde'[_i]}{'_far' * _f}", Mesh()), 401 + _i, _n, _s, far=_f)


for _name, _m in KIT.pieces.items():
    if _name.endswith(("_far", "_shade")) and "brick" in _m.parts:
        one_wall(_m)


@piece(far=1100)
def cy_cliff_stair(m):
    """Zigzag stair up a 62 m cliff, 12 m wide, climbing away from +Z by 15 m."""
    n = 10
    for i in range(n):
        y0, y1 = 62 * i / n, 62 * (i + 1) / n
        z0, z1 = 3 - 15 * i / n, 3 - 15 * (i + 1) / n
        s = 1 if i % 2 else -1
        a, b = (-5 * s, y0, z0), (5 * s, y1, z0)
        m.beam("rust", a, b, 0.5, 1.4)
        m.box("rust", (2.4, 0.25, 3.2), (5.8 * s, y1, (z0 + z1) / 2), bevel=0)
        m.beam("rust", (5.8 * s, y1, z0), (5.0 * s, y1 - 5, z1 - 4), 0.25)


@piece(far=900)
def cy_lamp(m):
    m.sphere("lamp_warm", 0.35, (0, 6.1, 0), seg=6, rings=4)


def bay_ground(m, size, deep):
    """The ground made level for a closed hangar whose floor is at y = 0: a slab, on a ribbed wall that goes down past the edge of the shelf."""
    w, long, _ = size
    m.box("concrete", (w + 2.4, 0.5, long + 2.4), (0, -0.3, 0), bevel=0.05, color=0.8)
    m.collide((w + 2.4, 0.5, long + 2.4), (0, -0.3, 0))
    m.box("concrete", (w + 1.2, deep, long + 1.2), (0, -0.5 - deep / 2, 0), bevel=0, color=0.65, skip="+y-y")
    for k in range(-3, 4):
        for s in (-1, 1):
            m.box("concrete", (0.5, deep, 1.0), (s * (w / 2 + 0.7), -0.5 - deep / 2, k * long / 6.2), bevel=0, color=0.55, skip="+y-y")


def bay_yard(m, size, hull):
    """What stands on the ledge round a closed hangar, which is `hull` (wide, long) outside: rails, lamps, pipes and stores.
    Local -X is the side towards the middle of the canyon. People get here only from the air, so the rails keep them from the edge."""
    w, long, _ = size
    x0, z0, hx, hz = w / 2 + 1.0, long / 2 + 1.0, hull[0] / 2, hull[1] / 2
    for s in (-1, 1):
        for y in (0.55, 1.1):
            m.beam("yellow" if y > 1 else "steel", (s * x0, y, -z0), (s * x0, y, z0), 0.06)
            m.beam("yellow" if y > 1 else "steel", (-x0, y, s * z0), (x0, y, s * z0), 0.06)
        n = round(2 * z0 / 3)
        for i in range(n + 1):
            m.beam("steel", (s * x0, -0.05, -z0 + 2 * z0 * i / n), (s * x0, 1.1, -z0 + 2 * z0 * i / n), 0.07)
        k = round(2 * x0 / 3)
        for i in range(1, k):
            m.beam("steel", (-x0 + 2 * x0 * i / k, -0.05, s * z0), (-x0 + 2 * x0 * i / k, 1.1, s * z0), 0.07)
        m.collide((0.12, 1.15, 2 * z0), (s * x0, 0.55, 0)).collide((2 * x0, 1.15, 0.12), (0, 0.55, s * z0))
        for i in range(5):  # lamps on posts, leaning out over the ledge
            z = -z0 + 2 * z0 * (i + 0.5) / 5
            m.beam("steel_dark", (s * (x0 - 0.12), -0.05, z), (s * (x0 - 0.12), 4.2, z), 0.12)
            m.beam("steel_dark", (s * (x0 - 0.12), 4.15, z), (s * (x0 - 1.0), 4.3, z), 0.09)
            m.box("steel_dark", (0.7, 0.12, 0.34), (s * (x0 - 1.0), 4.3, z), bevel=0)
            m.box("lamp_warm", (0.56, 0.03, 0.24), (s * (x0 - 1.0), 4.23, z), bevel=0)
    for i, (y, r, mat) in enumerate(((0.35, 0.16, "plaster_ochre"), (0.75, 0.11, "blue_grey"), (1.05, 0.08, "rust"))):  # fuel, water and air along the hangar's side
        m.rod(mat, (hx + 0.35, y, -hz + 1), (hx + 0.35, y, hz - 1), r, seg=10)
    for i in range(round(long / 6)):
        z = -hz + 2 + i * (2 * hz - 4) / (round(long / 6) - 1)
        m.box("steel_dark", (0.5, 1.25, 0.16), (hx + 0.3, 0.58, z), bevel=0)
    m.collide((0.6, 1.2, 2 * hz - 2), (hx + 0.3, 0.6, 0))
    for z, h in ((-hz + 5, 2.4), (-hz + 7.6, 1.8)):  # two tanks and some crates on the canyon's side
        m.cyl("white" if h > 2 else "teal", 0.85, h, (-hx - 1.15, -0.05, z), seg=20, bevel=0.1, color=0.8)
        m.collide((1.6, h, 1.6), (-hx - 1.15, h / 2, z))
    for z, y, c in ((hz - 6, 0.0, "orange"), (hz - 7.4, 0.0, "green"), (hz - 6.6, 1.1, "white")):
        m.box(c, (1.2, 1.1, 1.3), (-hx - 1.0, y + 0.55, z), bevel=0.03, color=0.75)
    m.collide((1.2, 2.2, 2.8), (-hx - 1.0, 1.1, hz - 6.7))


bay_ground(KIT.add("cy_bay_ground", Mesh()), MEDIUM, 8.0)
bay_ground(KIT.add("cy_bay_ground_small", Mesh()), SMALL, 24.0)
bay_yard(KIT.add("cy_bay_yard", Mesh(), 900), MEDIUM, HULL["pitmedium"])
bay_yard(KIT.add("cy_bay_yard_small", Mesh(), 900), SMALL, HULL["pitsmall"])


@piece()
def cy_bracket_pad(m):
    """Small landing pad 28 m across, held by struts from a cliff behind (-Z)."""
    m.cyl("plaster", 14, 1.0, (0, -1.0, 0), seg=28, color=0.3)
    m.lathe("rust", [(14, -1.6), (14.5, -1.6), (14.5, 0.25), (14.0, 0.25)], seg=28)
    m.lathe("plaster", [(11, 0.03), (10.4, 0.03)], seg=28, color="#C9A04A")
    for i in range(14):
        a = math.radians(360 * i / 14)
        m.box("window_warm", (0.35, 0.35, 0.35), (13.9 * math.cos(a), 0.5, 13.9 * math.sin(a)), bevel=0)
    for x in (-8, 0, 8):
        m.beam("rust", (x, -1, 9), (x * 0.7, -24, -17), 0.9)
        m.beam("rust", (x, -1.5, 11), (x, -1.5, -18), 0.8)
    m.slab("plaster", -4, 2, 0, 3, -13, -8.5, skip="-y")
    m.collide((26, 1.2, 26), (0, -0.6, 0))


# ---------------------------------------------------------------- small craft
def craft(m, kind):
    """City flyer seen from afar, nose along +X: 0 a round-nosed taxi, 1 a flat hauler with boxes, 2 a winged runabout."""
    P = "plaster"
    ax = rz(-90)  # a lathe's axis onto +X
    if kind == 0:
        m.lathe(P, [(0, -4.6), (1.0, -4.2), (1.5, -1.5), (1.55, 1.5), (1.1, 3.6), (0, 4.8)], (0, 1.9, 0), ax, 12, "#E7DFCF")
        m.lathe(P, [(1.56, -0.6), (1.62, -0.6), (1.62, 0.1), (1.56, 0.1)], (0, 1.9, 0), ax, 12, "#A8392B")
        for s in (-1, 1):
            m.lathe(P, [(0, -2.0), (0.6, -1.8), (0.7, 0.8), (0.45, 1.6), (0, 1.6)], (-2.0, 1.7, s * 2.2), ax, 9, "#6E726F")
            m.beam(P, (-2.0, 1.8, s * 1.2), (-2.0, 1.7, s * 2.0), 0.9, 0.25, color="#CFC6B4")
        m.box(P, (1.6, 1.6, 0.18), (-3.9, 3.5, 0), rz(-24), bevel=0, color="#A8392B")
        top = 2.75
    elif kind == 1:
        m.box(P, (11, 0.7, 3.4), (0, 1.2, 0), bevel=0.15, color="#5E6A66")
        m.box(P, (2.4, 2.0, 2.8), (4.2, 2.4, 0), bevel=0.35, color="#D9A441")
        for k, c in enumerate(("#A5572E", "#DCD5C5", "#3F6B58")):
            m.box(P, (2.2, 1.9, 2.8), (1.4 - 2.45 * k, 2.5, 0), bevel=0.05, color=c)
        for x in (-4.6, 3.6):
            for s in (-1, 1):
                m.lathe(P, [(0, -0.5), (0.95, -0.5), (1.05, 0.4), (0, 0.4)], (x, 1.3, s * 2.6), I3, 9, "#4A4E4C")
        top = 2.7
    else:
        m.lathe(P, [(0, -5.0), (0.8, -4.6), (1.1, -1.0), (0.95, 2.6), (0, 5.4)], (0, 1.6, 0), ax, 10, "#C9D2CF")
        for s in (-1, 1):
            m.prism(P, [(1.4, s * 0.8), (-1.2, s * 5.2), (-2.6, s * 5.2), (-2.8, s * 0.8)][::s], 0.22, (0, 1.4, 0), color="#2F5D4A")
            m.box(P, (1.3, 1.5, 0.14), (-4.1, 2.7, s * 0.8), rx(s * 18) @ rz(-20), bevel=0, color="#2F5D4A")
        top = 2.2
    m.box("window_warm", (0.9, 0.55, 1.5), (4.95 if kind == 1 else 3.0, top - 0.1 if kind != 1 else 2.75, 0), rz(-18), bevel=0)
    for s in (-1, 1):
        m.box("window_warm", (0.3, 0.3, 0.3), (-5.0 if kind else -4.0, 1.7, s * 1.0), bevel=0)
        for x in (-2.4, 2.4):  # skids
            m.beam(P, (x, 1.0, s * 1.1), (x, 0.08, s * 1.5), 0.16, color="#3B3E3D")
        m.beam(P, (-3.2, 0.08, s * 1.5), (3.2, 0.08, s * 1.5), 0.18, color="#3B3E3D")
    return m


for _i in range(3):
    craft(KIT.add(f"cy_craft_{'abc'[_i]}", Mesh()), _i)


# ---------------------------------------------------------------- bridges
@piece()
def cy_bridge_lattice(m):
    truss(m, 46, 7.0, "rust", chord=0.55, web=0.32, bays=8, width=7.0)
    m.slab("rust", -23, 23, -0.1, 0.25, -3.6, 3.6, color=0.6)
    for z in (-3.5, 3.5):
        m.beam("rust", (-23, 1.3, z), (23, 1.3, z), 0.12)
        for i in range(12):
            m.beam("rust", (-23 + 4 * i, 0, z), (-23 + 4 * i, 1.3, z), 0.1)
    for x in (-11.5, 11.5):
        m.sphere("window_warm", 0.3, (x, 5.0, 3.4), seg=6, rings=4)
        m.rod("rust", (x, 0, 3.4), (x, 5, 3.4), 0.08, seg=5)
    m.collide((46, 7.4, 7.4), (0, -3.4, 0))


@piece()
def cy_bridge_houses(m):
    """Old bridge with brick towers standing on it."""
    g = np.random.default_rng(77)
    truss(m, 46, 8.0, "rust", chord=0.7, web=0.4, bays=7, width=10.0)
    m.slab("plaster", -23, 23, -0.3, 0.4, -5.4, 5.4, color=0.6)
    for x in (-15.5, 7.5):
        w = 7 + 2 * g.random()
        for s in (-1, 1):
            house(m, g, (x, 0, s * 3.1), w, 4.0, int(g.integers(3, 6)), base=9)
        m.slab("brick", x - w / 2, x + w / 2, 9, 11.5, -5, 5, color=0.7)
    m.collide((46, 8.8, 10.8), (0, -4, 0)).collide((9, 14, 11), (-15.5, 7, 0)).collide((9, 14, 11), (7.5, 7, 0))


# ---------------------------------------------------------------- tram
CABLE = 7.2  # height of the cable over a platform
TRACK = 3.6  # each way runs this far to its own side: a hand's width from the platform's edge to the car
CAR = {"floor": -CABLE, "room": [2.7, 2.2, 1.15], "doorway": 0.75, "wall": 0.06, "bench": [1.75, 0.45, 0.2], "gate": 0.9}
RAIL = 1.15


@piece()
def cy_tram_car(m):
    """Hanging car with room inside. The origin is on the cable. It goes along +X with the platform on its -Z side,
    where the doorway is. client/places/tram.gd draws the cars and adds the door and the number."""
    f, (rx_, h, rz), door, w = CAR["floor"], CAR["room"], CAR["doorway"], CAR["wall"]
    top, ox, oz = f + h, rx_ + 2 * w, rz + 2 * w
    m.box("steel_dark", (2 * ox, 0.12, 2 * oz), (0, f - 0.06, 0), bevel=0.02)
    m.box("steel_dark", (2 * rx_, 0.012, 2 * rz), (0, f + 0.006, 0), bevel=0)
    m.box("red", (2 * ox, 0.2, 2 * oz), (0, f - 0.2, 0), bevel=0.06)
    m.box("white", (2 * ox + 0.1, 0.16, 2 * oz + 0.1), (0, top + 0.1, 0), bevel=0.06)
    m.box("white", (2 * rx_, 0.02, 2 * rz), (0, top + 0.01, 0), bevel=0)
    low, sill = 0.95, 0.06
    for s in (-1, 1):
        x = s * (rx_ + w)
        m.box("red", (2 * w, low, 2 * oz), (x, f + low / 2, 0), bevel=0.02)
        m.box("white", (2 * w, 0.25, 2 * oz), (x, top - 0.125, 0), bevel=0.02)
        m.box("glass", (0.02, h - low - 0.25, 2 * rz), (x, f + (h + low - 0.25) / 2, 0), bevel=0)
        for z in (-oz + w, oz - w):
            m.box("white", (2 * w, h, 2 * w), (x, f + h / 2, z), bevel=0.01)
        m.box("lamp_warm", (0.04, 0.16, 0.3), (s * (ox + 0.01), f + 0.55, 0.7), bevel=0)
    for z, parts in ((rz + w, ((-rx_, rx_),)), (-rz - w, ((-rx_, -door), (door, rx_)))):
        for a, b in parts:
            mid, ln = (a + b) / 2, b - a
            m.box("red", (ln, low, 2 * w), (mid, f + low / 2, z), bevel=0.02)
            m.box("timber", (ln, 0.03, 2 * w + 0.03), (mid, f + low + 0.01, z), bevel=0.005)
            m.box("glass", (ln, h - low - 0.25, 0.02), (mid, f + (h + low - 0.25) / 2, z), bevel=0)
            for x in (a + 0.04, b - 0.04) if ln < 4 else (a + 0.04, -0.95, 0.95, b - 0.04):
                m.box("white", (0.08, h, 2 * w), (x, f + h / 2, z), bevel=0.01)
        m.box("white", (2 * rx_, 0.25, 2 * w), (0, top - 0.125, z), bevel=0.02)
    m.box("white", (2 * door, 0.014, 0.14), (0, f + 0.007, -rz + 0.02), bevel=0)
    bx, bh, bz = CAR["bench"]
    m.box("timber", (2 * bx, 0.05, 2 * bz), (0, f + bh - 0.025, rz - bz), bevel=0.01)
    for x in (-bx + 0.15, 0, bx - 0.15):
        m.box("steel_dark", (0.06, bh - 0.05, 2 * bz - 0.06), (x, f + (bh - 0.05) / 2, rz - bz), bevel=0)
    for s in (-1, 1):  # rails to hold on to
        m.rod("white", (s * 2.5, top - 0.22, -0.45), (s * 0.2, top - 0.22, -0.45), 0.018)
        for x in (2.5, 0.2):
            m.rod("white", (s * x, top - 0.22, -0.45), (s * x, top, -0.45), 0.018)
    m.box("lamp_warm", (4.2, 0.03, 0.22), (0, top - 0.005, 0.1), bevel=0)
    m.beam("steel_dark", (0, top + 0.15, 0), (0, -0.2, 0), 0.22)
    for s in (-1, 1):
        m.beam("steel_dark", (s * 1.9, top + 0.15, 0), (0, top + 1.5, 0), 0.1)
    m.box("steel_dark", (2.2, 0.35, 0.4), (0, -0.05, 0), bevel=0.05)
    for x in (-0.85, 0.85):
        m.rod("white", (x, 0.1, -0.12), (x, 0.1, 0.12), 0.24, seg=12, caps=True)


@piece()
def cy_tram_door(m):
    """A car's door, shut, in the axes of the car. It slides ahead along the outside by its own width."""
    f, (_, h, rz), wide, w = CAR["floor"], CAR["room"], 2 * CAR["doorway"] + 0.04, CAR["wall"]
    z = -rz - 2 * w - 0.03
    m.box("red", (wide, 0.95, 0.04), (0, f + 0.5, z), bevel=0.008)
    m.box("red", (wide, 0.18, 0.04), (0, f + h - 0.13, z), bevel=0.008)
    m.box("glass", (wide - 0.12, h - 1.2, 0.015), (0, f + (h + 0.76) / 2, z), bevel=0)
    for x in (-wide / 2 + 0.03, 0, wide / 2 - 0.03):
        m.box("red", (0.06, h - 0.1, 0.04), (x, f + h / 2, z), bevel=0.005)


for _n in range(1, 7):  # on both sides of each car
    _m = KIT.add(f"cy_tram_number_{_n}", Mesh())
    for _s in (-1, 1):
        _m.text("white", str(_n), 0.45, (1.9 * _s, CAR["floor"] + 0.25, _s * (CAR["room"][2] + 2 * CAR["wall"] + 0.005)), ry(0 if _s > 0 else 180))


def tram_rail(m, a, b, up=0.0):
    a, b = np.array([a[0], up, a[1]], float), np.array([b[0], up, b[1]], float)
    for y in (0.4, 0.78, RAIL):
        m.beam("yellow" if y == RAIL else "steel_dark", a + (0, y, 0), b + (0, y, 0), 0.05)
    ln = np.linalg.norm(b - a)
    for t in np.linspace(0, 1, max(2, round(ln / 1.8) + 1)):
        m.beam("steel_dark", a + (b - a) * t, a + (b - a) * t + (0, RAIL, 0), 0.06)
    size = np.abs(b - a) + (0.08, 0, 0.08)
    # taller than it looks, so that nobody climbs over it by leaning on the jump key
    m.collide((size[0], 2.4, size[2]), (a + b) / 2 + (0, 1.2, 0))


@piece()
def cy_tram_gate(m):
    """One gate, shut, its feet at the origin. It slides along the rail."""
    g = CAR["gate"]
    for y in (0.4, 0.78, RAIL - 0.02):
        m.beam("red", (-g, y, 0), (g, y, 0), 0.045)
    for x in (-g, 0, g):
        m.beam("red", (x, 0.08, 0), (x, RAIL, 0), 0.045)


@piece()
def cy_tram_rails(m):
    """Along both sides of a platform but for the gates. Its ends have cy_tram_end, the stair or cy_taxi_stand."""
    for s in (-1, 1):
        tram_rail(m, (-8.8, s * 2.1), (-CAR["gate"], s * 2.1))
        tram_rail(m, (CAR["gate"], s * 2.1), (8.8, s * 2.1))


@piece()
def cy_tram_end(m):
    tram_rail(m, (-8.8, -2.1), (-8.8, 2.1))


@piece()
def cy_tram_stair(m):
    """From a platform 6 m down to the port's deck. It turns back on itself: pad 3's walkway comes out just beyond
    it, and people must get past. A light for the pad hangs on the roof."""
    m.box("steel_dark", (2.2, 0.3, 0.3), (0, 9.15, 4.85), bevel=0.02)  # a floodlight for the pad, on the roof's edge
    m.box("lamp_warm", (1.9, 0.02, 0.24), (0, 8.995, 4.85), bevel=0)
    half, far, turn, beside = 3.0, -14.0, -15.8, 3.05
    tram_rail(m, (-8.8, -2.1), (-8.8, -0.85))
    tram_rail(m, (-8.8, 0.85), (-8.8, 2.1))
    m.merge(stairs(Mesh(), half, 5.0, 1.6, nose=0.009), (far, -half, 0), ry(-90))
    m.merge(stairs(Mesh(), half, 5.0, 1.6, nose=0.009), (far + 5.0, -2 * half, beside), ry(90))
    m.box("grating", (far - turn, 0.04, beside + 1.72), ((far + turn) / 2, -half - 0.02, beside / 2), bevel=0)
    m.collide((far - turn, 0.2, beside + 1.72), ((far + turn) / 2, -half - 0.1, beside / 2))
    for z in (-0.8, beside / 2, beside + 0.8):
        m.beam("yellow", (turn, -half - 0.12, z), (far, -half - 0.12, z), 0.1, 0.16)
    for x in (turn + 0.06, far - 0.06):
        m.beam("yellow", (x, -half - 0.12, -0.84), (x, -half - 0.12, beside + 0.84), 0.1, 0.16)
        for z in (-0.78, beside + 0.78):
            m.beam("steel_dark", (x, -2 * half, z), (x, -half - 0.1, z), 0.14)
            m.box("steel_dark", (0.34, 0.03, 0.34), (x, -2 * half + 0.015, z), bevel=0.005)
            m.collide((0.14, half, 0.14), (x, -half * 1.5 - 0.05, z))
    tram_rail(m, (far, -0.83), (turn, -0.83), -half)
    tram_rail(m, (turn, -0.83), (turn, beside + 0.83), -half)
    tram_rail(m, (turn, beside + 0.83), (far, beside + 0.83), -half)
    tram_rail(m, (far - 0.03, 0.86), (far - 0.03, beside - 0.86), -half)


@piece()
def cy_tram_stop(m):
    """Platform with a roof; the cable passes 7 m over the deck (y=0). Cars stop on both sides in z."""
    m.box("concrete", (18, 1, 4.4), (0, -0.5, 0), bevel=0.05, solid=True)
    for s in (-1, 1):
        m.box("yellow", (18, 0.02, 0.25), (0, 0.01, s * 2.0), bevel=0)
    m.box("brick", (10, 39, 3.6), (0, -20.5, 0), bevel=0, skip="+y-y", solid=True)
    for y, h, o in ((-1.35, 0.7, 0.7), (-1.95, 0.5, 0.35), (-4.6, 0.25, 0.3), (-8.4, 0.9, 0.55)):  # stepped head, a band, and the plinth
        m.box("concrete", (10 + o, h, 3.6 + o), (0, y, 0), bevel=0.04, color=0.85)
    for x in (-1, 1):
        for z in (-1, 1):
            m.box("brick", (1.1, 37, 0.5), (x * 4.55, -20.7, z * 1.95), bevel=0, skip="+y-y", color=0.8)
        m.beam("concrete", (x * 5, -3.6, 0), (x * 8.2, -1.0, 0), 0.7, 1.0, color=0.8)  # braces under the long ends
        # benches back to back
        m.box("timber", (2.4, 0.08, 1.0), (x * 3, 0.46, 0), bevel=0.01)
        m.box("timber", (2.4, 0.5, 0.06), (x * 3, 0.78, 0), bevel=0.01)
        m.collide((2.4, 1.0, 1.0), (x * 3, 0.5, 0))
        for q in (-0.9, 0.9):
            m.box("steel_dark", (0.08, 0.44, 0.8), (x * 3 + q, 0.22, 0), bevel=0)
    for x in (-6, 6):
        m.beam("rust", (x, 0, 0), (x, 9.2, 0), 0.6)
        m.collide((0.6, 9.2, 0.6), (x, 4.6, 0))
        m.beam("rust", (x, 8.6, -4.2), (x, 8.6, 4.2), 0.45)
        for s in (-1, 1):
            m.beam("rust", (x, 6.5, 0), (x, 8.6, 3.6 * s), 0.25)
            m.rod("rust", (x - 0.2, 7.2, 3.6 * s), (x + 0.2, 7.2, 3.6 * s), 0.5, seg=12, caps=True)
            m.beam("rust", (x, 8.4, 3.6 * s), (x, 7.2, 3.6 * s), 0.18)
    m.box("sign_green", (19, 0.25, 9.4), (0, 9.2, 0), bevel=0.05)
    for x in (-4, 0, 4):
        m.box("lamp_warm", (1.4, 0.06, 0.2), (x, 8.3, 0), bevel=0)
    for r in (0, 180):  # the board on each long side of the pier
        m.box("sign_green", (6.4, 1.7, 0.12), ry(r) @ np.array([0, -3.2, 1.9]), ry(r), bevel=0.03)
        m.text("paint_white", "TRAM", 1.0, ry(r) @ np.array([0, -3.7, 1.97]), ry(r), depth=0, track=0.15)
        for x in (-2, 2):
            m.box("lamp_warm", (1.2, 0.06, 0.12), ry(r) @ np.array([x, -2.22, 2.25]), ry(r), bevel=0)
            m.beam("steel_dark", ry(r) @ np.array([x, -2.17, 1.8]), ry(r) @ np.array([x, -2.17, 2.25]), 0.05)


# ---------------------------------------------------------------- taxis
CAB = {"floor": 0.0, "room": [1.5, 2.1, 0.9], "doorway": 0.6, "wall": 0.06, "bench": [1.3, 0.45, 0.2], "gate": 0.9}
CAB_LONG = 2.6  # half the length of its hull
BAY = (12.5, 0.8)  # where its middle stands, from the middle of a tram platform
TAXI_POST = (8.62, 1.2)
TAXI_GATE = (BAY[0], -0.33)
SUNK = 0.35  # the bay lies lower, so that the cab's floor is level with the stand
TAXI_PANEL = (1.475, 1.22, -0.5)  # the middle of the list inside, on the end wall ahead
TAXI_ROW = 0.15
TAXI_TO = ("Port", "Old Town", "East Wall", "The Towers")


@piece()
def cy_taxi_cab(m):
    """A cab that flies itself, with room to stand and a bench. The origin is the middle of its floor and it flies
    along +X; the doorway is on the -Z side. client/places/taxis.gd draws the cabs and adds the door."""
    (rx_, h, rz), door, w = CAB["room"], CAB["doorway"], CAB["wall"]
    ox, oz, low = rx_ + 2 * w, rz + 2 * w, 0.95
    m.box("steel_dark", (2 * ox, 0.1, 2 * oz), (0, -0.05, 0), bevel=0.01)
    m.box("steel_dark", (2 * rx_, 0.012, 2 * rz), (0, 0.006, 0), bevel=0)
    m.box("yellow", (2 * ox - 0.1, 0.2, 2 * oz - 0.06), (0, -0.19, 0), bevel=0.05)
    m.box("yellow", (2 * ox + 0.06, 0.14, 2 * oz), (0, h + 0.09, 0), bevel=0.05)
    m.box("white", (2 * rx_, 0.02, 2 * rz), (0, h + 0.01, 0), bevel=0)
    for z in (-0.6, 0.6):  # skids
        m.box("steel_dark", (3.4, 0.05, 0.14), (0, -0.325, z), bevel=0.015)
        for x in (-1.2, 1.2):
            m.box("steel_dark", (0.1, 0.06, 0.08), (x, -0.29, z), bevel=0)
    for s in (-1, 1):  # the ends of the cabin, and a round nose and tail low enough to look out over
        x = s * (rx_ + w)
        m.box("yellow", (2 * w, low, 2 * oz), (x, low / 2, 0), bevel=0.01)
        m.box("white", (2 * w, 0.2, 2 * oz), (x, h - 0.1, 0), bevel=0.01)
        m.box("glass", (0.02, h - low - 0.2, 2 * rz), (x, (h + low - 0.2) / 2, 0), bevel=0)
        for z in (-oz + w, oz - w):
            m.box("white", (2 * w, h, 2 * w), (x, h / 2, z), bevel=0.01)
        end = CAB_LONG - ox
        m.box("yellow", (end, 0.95, 1.5), (s * (ox + end / 2 - 0.03), 0.33, 0), bevel=0.28)
        m.box("steel_dark", (end - 0.2, 0.14, 1.1), (s * (ox + end / 2 - 0.05), -0.17, 0), bevel=0.05)
        for z in (-0.7, 0.7):  # four lift engines, one at each corner
            at = s * (ox + end / 2)
            m.cyl("white", 0.3, 0.78, (at, -0.16, z), seg=18)
            m.cyl("steel_dark", 0.25, 0.1, (at, 0.6, z), seg=18)
            m.cyl("steel_dark", 0.22, 0.1, (at, -0.24, z), seg=18)
        m.box("lamp_warm", (0.03, 0.12 if s > 0 else 0.04, 0.5), (s * (CAB_LONG - 0.02), 0.4, 0), bevel=0)
    for z, parts in ((rz + w, ((-rx_, rx_),)), (-rz - w, ((-rx_, -door), (door, rx_)))):
        for a, b in parts:
            mid, ln = (a + b) / 2, b - a
            m.box("yellow", (ln, low, 2 * w), (mid, low / 2, z), bevel=0.01)
            m.box("glass", (ln, h - low - 0.2, 0.02), (mid, (h + low - 0.2) / 2, z), bevel=0)
            for x in (a + 0.04, b - 0.04):
                m.box("white", (0.08, h, 2 * w), (x, h / 2, z), bevel=0.01)
        m.box("white", (2 * rx_, 0.2, 2 * w), (0, h - 0.1, z), bevel=0.01)
    n = 10  # chequers down the closed side
    for i in range(2 * n):
        if i % 2:
            m.box("steel_dark", (rx_ / n, 0.07, 0.01), (-rx_ + (i + 0.5) * rx_ / n, 0.84 - 0.07 * (i // 2 % 2), oz + 0.004), bevel=0)
    m.box("white", (2 * door, 0.014, 0.1), (0, 0.007, -rz + 0.02), bevel=0)
    bx, bh, bz = CAB["bench"]
    m.box("white", (2 * bx, 0.05, 2 * bz), (0, bh - 0.025, rz - bz), bevel=0.01)
    for x in (-bx + 0.1, bx - 0.1):
        m.box("steel_dark", (0.06, bh - 0.05, 2 * bz - 0.06), (x, (bh - 0.05) / 2, rz - bz), bevel=0)
    m.rod("white", (-1.45, h - 0.2, -0.3), (1.45, h - 0.2, -0.3), 0.018)  # to hold on to
    for x in (-1.2, 1.2):
        m.rod("white", (x, h - 0.2, -0.3), (x, h, -0.3), 0.018)
    m.box("lamp_warm", (1.6, 0.03, 0.16), (0, h - 0.005, 0.15), bevel=0)
    m.box("steel_dark", (0.34, 0.26, 1.1), (0, h + 0.27, 0), bevel=0.04)  # the sign on the roof
    for s in (-1, 1):
        m.text("lamp_warm", "TAXI", 0.2, (s * 0.175, h + 0.2, 0), ry(s * 90), depth=0, track=0.1)
    x, y, z = TAXI_PANEL  # where to: as many lines as there are stands, in their order
    m.box("steel_dark", (0.05, 4 * TAXI_ROW + 0.16, 0.66), (x + 0.02, y, z), bevel=0.012)
    for i, name in enumerate(TAXI_TO):
        row = y + (1.5 - i) * TAXI_ROW
        m.box("steel_dark", (0.01, TAXI_ROW - 0.03, 0.58), (x - 0.008, row, z), bevel=0)
        m.text("white", name.upper(), 0.06, (x - 0.014, row - 0.03, z), ry(-90), depth=0)


@piece()
def cy_taxi_door(m):
    """A cab's door, shut, in the axes of the cab. It slides back along the outside by its own width."""
    (_, h, rz), wide, w = CAB["room"], 2 * CAB["doorway"] + 0.04, CAB["wall"]
    z = -rz - 2 * w - 0.02
    m.box("yellow", (wide, 0.95, 0.03), (0, 0.48, z), bevel=0.006)
    m.box("yellow", (wide, 0.16, 0.03), (0, h - 0.1, z), bevel=0.006)
    m.box("glass", (wide - 0.12, h - 1.14, 0.012), (0, (h + 0.79) / 2, z), bevel=0)
    for x in (-wide / 2 + 0.03, wide / 2 - 0.03):
        m.box("yellow", (0.06, h - 0.1, 0.03), (x, h / 2, z), bevel=0.005)


@piece()
def cy_taxi_glow(m):
    """What the four lift engines blow out, in the axes of the cab. client/places/taxis.gd makes it longer and shorter."""
    for s in (-1, 1):
        for z in (-0.7, 0.7):
            at = s * (CAB_LONG + CAB["room"][0] + 2 * CAB["wall"]) / 2
            m.cyl("lamp_cool", 0.04, 0.5, (at, -0.5, z), seg=12, r2=0.19, caps=False)


@piece()
def cy_taxi_stand(m):
    """A bay for a taxi on the end of a tram platform at +X, in the platform's axes, with a strip to board from, a
    post to call one, and rails that leave nobody in the way of a landing cab. Its gate is a cy_tram_gate."""
    a, b, (x, z), edge, out = 9.0, 15.7, BAY, TAXI_GATE[1] + 0.07, 1.87  # no wider, or a tram that swings round the bend would touch it
    m.box("concrete", (b - a, 1, edge + out + 0.07), ((a + b) / 2, -0.5, (edge - out - 0.07) / 2), bevel=0.03, solid=True)
    m.box("concrete", (b - a, 1 - SUNK, out + 0.07 - edge), ((a + b) / 2, -(1 + SUNK) / 2, (out + 0.07 + edge) / 2), bevel=0.03, solid=True)
    m.box("yellow", (b - a, 0.02, 0.18), ((a + b) / 2, 0.01, -out + 0.15), bevel=0)
    m.box("yellow", (b - a, 0.02, 0.1), ((a + b) / 2, 0.01, edge - 0.17), bevel=0)
    for s in (-1, 1):
        m.box("yellow", (5.4, 0.01, 0.08), (x, -SUNK + 0.005, z + s * 0.98), bevel=0)
        m.box("yellow", (0.08, 0.01, 2.0), (x + s * 2.72, -SUNK + 0.005, z), bevel=0)
        m.beam("concrete", (4.9, -3.4, s * 1.3), (14.2, -0.9, s * 1.3), 0.5, 0.6, color=0.8)
        m.box("lamp_warm", (0.16, 0.05, 0.16), (x + s * 2.85, -SUNK + 0.025, z), bevel=0)
    g, rail = CAB["gate"], edge - 0.07
    tram_rail(m, (8.85, -out), (b - 0.1, -out))
    tram_rail(m, (b - 0.1, -out), (b - 0.1, out))
    tram_rail(m, (8.85, out), (b - 0.1, out))
    tram_rail(m, (9.1, rail), (9.1, out))
    tram_rail(m, (9.1, rail), (x - g, rail))
    tram_rail(m, (x + g, rail), (b - 0.1, rail))
    px, pz = TAXI_POST  # the post
    m.box("steel_dark", (0.3, 0.05, 0.6), (px, 0.025, pz), bevel=0.01)
    m.box("yellow", (0.16, 2.3, 0.46), (px, 1.15, pz), bevel=0.03, solid=True)
    m.box("steel_dark", (0.02, 0.4, 0.38), (px - 0.085, 1.35, pz), bevel=0)
    m.text("yellow", "CALL", 0.1, (px - 0.097, 1.38, pz), ry(-90), depth=0, track=0.1)
    m.cyl("lamp_warm", 0.05, 0.03, (px - 0.09, 1.27, pz), rz(90), seg=12)
    for s in (-1, 1):
        m.text("steel_dark", "TAXI", 0.15, (px + s * 0.083, 1.95, pz), ry(s * 90), depth=0, track=0.05)
    m.box("lamp_warm", (0.1, 0.05, 0.4), (px - 0.09, 2.28, pz), bevel=0)


# ---------------------------------------------------------------- port furniture
def _window(m, at, rot, w, h, blind=0.2):
    b = Mesh()
    for s in (-1, 1):
        b.box("steel_dark", (0.06, h, 0.14), (s * (w / 2 - 0.03), 0, 0), bevel=0.005)
        b.box("steel_dark", (w, 0.06, 0.14), (0, s * (h / 2 - 0.03), 0), bevel=0.005)
    b.box("steel_dark", (0.035, h, 0.05), (0, 0, 0), bevel=0)
    b.box("glass", (w - 0.1, h - 0.1, 0.006), (0, 0, 0.0), bevel=0)
    b.box("wall_panel", (w + 0.12, 0.04, 0.16), (0, -h / 2 - 0.01, 0.09), bevel=0.006)
    for i in range(int(blind * h / 0.045)):
        b.box("white", (w - 0.12, 0.034, 0.003), (0, h / 2 - 0.08 - 0.045 * i, -0.045), rx(35), bevel=0)
    m.merge(b, at, rot)


def wheels(m, xs, z, r, w=0.22):
    """Pairs of tyres with grooved tread, dished rims and wheel nuts."""
    for x in xs:
        for s in (-1, 1):
            t = rx(90 * s)
            c = np.array([x, r, s * z])
            pr = [(r * 0.6, -w / 2), (r * 0.9, -w / 2), (r * 0.985, -w * 0.36)]
            for g in (-0.18, 0.0, 0.18):
                pr += [(r, (g - 0.07) * w), (r * 0.955, (g - 0.04) * w), (r * 0.955, (g + 0.04) * w), (r, (g + 0.07) * w)]
            pr += [(r * 0.985, w * 0.36), (r * 0.9, w / 2), (r * 0.6, w / 2)]
            m.lathe("rubber", pr, c, t, 20, crease=50)
            m.lathe("steel", [(r * 0.62, w * 0.5), (r * 0.58, w * 0.42), (r * 0.5, w * 0.2), (r * 0.2, w * 0.3), (r * 0.18, w * 0.5), (0, w * 0.52)], c, t, 16)
            m.lathe("steel_dark", [(0, -w * 0.4), (r * 0.6, -w * 0.4), (r * 0.7, -w * 0.5), (r * 0.7, -w * 0.515)], c, t, 12)
            for k in range(6):
                a = k * math.pi / 3
                m.rod("steel_bright", c + t @ np.array([r * 0.36 * math.cos(a), w * 0.2, r * 0.36 * math.sin(a)]), c + t @ np.array([r * 0.36 * math.cos(a), w * 0.36, r * 0.36 * math.sin(a)]), 0.05 * r, 6, True)


def _bands(P, N, U, C, I, cuts):
    """Cut a flat drawing across at each height, so that it can be bent round a curve."""
    V, T = [np.concatenate(r) for r in zip(P, N, U, np.broadcast_to(C, (len(P), np.shape(C)[-1])))], [tuple(t) for t in np.asarray(I).reshape(-1, 3)]
    for y in cuts:
        out = []
        for t in T:
            up = [V[k][1] > y for k in t]
            if all(up) or not any(up):
                out.append(t)
                continue
            i = up.index(sum(up) == 1)              # the corner that is alone on its side
            a, b, c = t[i], t[(i + 1) % 3], t[(i + 2) % 3]
            for q in (b, c):
                V.append(V[a] + (V[q] - V[a]) * (y - V[a][1]) / (V[q][1] - V[a][1]))
            ab, ac = len(V) - 2, len(V) - 1
            out += [(a, ab, ac), (ab, b, c), (ab, c, ac)]
        T = out
    V = np.array(V)
    return V[:, :3], V[:, 3:6], V[:, 6:8], V[:, 8:], np.array(T)


def on_tank(m, mat, text, size, x, r, cy, cz, side, color=1.0, up=0.0):
    """Painted lettering that follows a tank lying along X."""
    t = Mesh().text(mat, text, size, depth=0, color=color)
    lo, hi = t.bounds()
    for k, ps in t.parts.items():
        for i, part in enumerate(ps):
            P, N, U, C, I = _bands(*part, np.linspace(lo[1], hi[1], 2 + int(size / 0.05))[1:-1])
            a = (P[:, 1] - (lo[1] + hi[1]) / 2) / r + up
            Q = np.column_stack([x + side * P[:, 0], cy + (r + 0.004) * np.sin(a), cz + side * (r + 0.004) * np.cos(a)])
            M = np.column_stack([0 * a, np.sin(a), side * np.cos(a)])
            ps[i] = (Q, M, U, C, I)
    m.merge(t)


def tow_bar(m, x, z=0.3, reach=1.15, y=0.62):
    """A-frame drawbar with a ring, held up by its spring."""
    for s in (-1, 1):
        m.beam("steel_dark", (x, y, s * z), (x + reach * 0.8, y - 0.2, 0), 0.07)
    m.beam("steel_dark", (x + reach * 0.75, y - 0.19, 0), (x + reach, y - 0.24, 0), 0.08)
    VG.torus(m, "steel", 0.07, 0.02, (x + reach + 0.07, y - 0.25, 0), I3, 16, 7)
    m.rod("steel", (x + reach * 0.5, y - 0.12, 0), (x + reach * 0.5, 0.02, 0), 0.022, 8)
    m.cyl("steel_dark", 0.07, 0.02, (x + reach * 0.5, 0.0, 0), seg=10)


def estop(m, at, rot=I3):
    b = Mesh()
    b.box(G, (0.13, 0.13, 0.05), (0, 0, 0.025), bevel=0.008, color="#D9B23A")
    b.lathe(G, [(0.02, 0.05), (0.02, 0.07), (0.045, 0.075), (0.045, 0.09), (0.03, 0.1), (0, 0.102)], (0, 0, 0), rx(90), 14, "#B0281C")
    m.merge(b, at, rot)


@piece(far=300)
def pt_rail(m):
    """Kerb and rail panel, 3.87 m long along X, walkers on the +Z side. A jump lifts a person 0.8 m, so the rail
    is higher than that off its kerb, and its solid part is too thin to stand on or pull up on."""
    for i in range(4):
        m.box("yellow" if i % 2 else "black", (0.96, 0.24, 0.34), (-1.45 + 0.967 * i, 0.12, 0), bevel=0.04)
    for x in (-1.88, 0, 1.88):
        m.rod("steel", (x, 0.2, -0.05), (x, 1.35, -0.05), 0.03)
        m.cyl("steel_dark", 0.07, 0.02, (x, 0.24, -0.05), seg=8)
    for y in (0.6, 0.97, 1.35):
        m.rod("steel", (-1.95, y, -0.05), (1.95, y, -0.05), 0.028)
    m.collide((3.95, 0.24, 0.34), (0, 0.12, 0)).collide((3.95, 1.15, 0.05), (0, 0.8, -0.05))


def _deck_lamp(m, lamp):
    """Lamp let into the deck: bolted ring, domed lens."""
    m.lathe("steel_dark", [(0.21, 0), (0.2, 0.02), (0.15, 0.045), (0.13, 0.045)], seg=14)
    m.lathe(lamp, [(0.13, 0.04), (0.11, 0.06), (0.06, 0.074), (0, 0.078)], seg=12, crease=80)
    for k in range(6):
        a = k * math.pi / 3
        m.cyl("steel_bright", 0.012, 0.01, (0.178 * math.cos(a), 0.03, 0.178 * math.sin(a)), seg=6)


_deck_lamp(KIT.add("pt_deck_lamp", Mesh(), 250), "lamp_amber")
_deck_lamp(KIT.add("pt_deck_lamp_green", Mesh(), 250), "lamp_green")


@piece(far=600)
def pt_mast(m):
    """Port light, 8 m, with a flat head reaching to +Z."""
    m.cyl("steel_dark", 0.13, 8, seg=10, r2=0.09)
    m.box("concrete", (0.7, 0.5, 0.7), (0, 0.25, 0), bevel=0.05)
    m.box("steel_dark", (0.42, 0.03, 0.42), (0, 0.515, 0), bevel=0.004)
    for x in (-0.16, 0.16):
        for z in (-0.16, 0.16):
            m.cyl("steel_bright", 0.024, 0.045, (x, 0.53, z), seg=6)
            m.beam("steel_dark", (x * 0.9, 0.53, z * 0.9), (x * 0.45, 0.85, z * 0.45), 0.02)
    m.box("steel", (0.12, 0.34, 0.03), (0, 1.25, 0.125), bevel=0.006)   # wiring hatch
    VG.flat(m, G, [(-0.045, 0), (0.045, 0), (0, 0.078)], 0.002, (0, 1.27, 0.14), color="#D9B23A")
    m.box("steel_dark", (0.36, 0.1, 2.2), (0, 8, 0.9), bevel=0.02)
    m.box("lamp_warm", (0.26, 0.02, 1.9), (0, 7.94, 0.95), bevel=0)
    m.collide((0.7, 8, 0.7), (0, 4, 0))


@piece()
def pt_hut(m):
    """White port hut, 6 x 3.4 m, green roof. Real windows on to a lit office with a desk, screen and wall map."""
    wins = [(-2.1, 1.65), (-0.8, 1.65), (0.5, 1.65)]
    box = lambda x, y, w, h: [(x - w / 2, y - h / 2), (x + w / 2, y - h / 2), (x + w / 2, y + h / 2), (x - w / 2, y + h / 2)]
    VG.flat(m, "white", box(0, 1.35, 6, 2.7), 0.12, (0, 0, 1.58), holes=[box(x, y, 0.94, 0.94) for x, y in wins] + [box(2.0, 1.14, 0.95, 1.98)])
    m.slab("white", -3, 3, 0, 2.7, -1.7, -1.58, bevel=0)
    for s in (-1, 1):
        VG.flat(m, "white", box(0, 1.35, 3.16, 2.7), 0.12, (s * 2.88, 0, 0), ry(90 * s), holes=[box(0, 1.65, 1.44, 0.9)])
    m.slab("green", -3.35, 3.35, 2.7, 2.9, -2.05, 2.05, bevel=0.03)
    m.slab("concrete", -3.1, 3.1, 0, 0.14, -1.8, 1.8)
    m.slab("timber_dark", -2.88, 2.88, 0.14, 0.16, -1.58, 1.58, bevel=0)
    for x, y in wins:  # frame, glazing bar, glass, sill, half-drawn slatted blind
        _window(m, (x, y, 1.64), I3, 0.94, 0.94, blind=0.34 if x < -1 else 0.16)
    for s in (-1, 1):
        _window(m, (s * 2.94, 1.65, 0), ry(90 * s), 1.44, 0.9, blind=0.22)
    # door with a small window, closer, handle, kick plate, step and mat
    m.box("green", (0.93, 1.98, 0.05), (2.0, 1.14, 1.62), bevel=0.008)
    m.box("steel_dark", (0.4, 0.5, 0.06), (2.0, 1.62, 1.622), bevel=0.01)
    m.box("window_warm", (0.34, 0.44, 0.064), (2.0, 1.62, 1.622), bevel=0, color=0.5)
    m.box("steel", (0.86, 0.2, 0.004), (2.0, 0.27, 1.647), bevel=0)
    m.box("steel_bright", (0.05, 0.2, 0.008), (1.62, 1.12, 1.648), bevel=0.002)
    m.tube("steel_bright", [(1.62, 1.14, 1.65), (1.62, 1.14, 1.7), (1.74, 1.14, 1.7)], 0.011, 7)
    m.text("paint_white", "OPEN", 0.07, (2.0, 1.25, 1.646), depth=0.001)
    for x in (1.5, 2.5):
        m.box("steel_dark", (0.06, 2.04, 0.15), (x, 1.16, 1.64), bevel=0.006)
    m.box("steel_dark", (1.06, 0.06, 0.15), (2.0, 2.16, 1.64), bevel=0.006)
    m.box("concrete", (1.2, 0.08, 0.4), (2.0, 0.04, 1.98), bevel=0.01)
    m.box("rubber", (0.75, 0.015, 0.3), (2.0, 0.088, 1.98), bevel=0)
    m.box("steel_dark", (0.34, 0.03, 0.22), (2.0, 2.42, 1.8), bevel=0.006)
    m.box("lamp_warm", (0.26, 0.02, 0.14), (2.0, 2.4, 1.81), bevel=0)
    m.text("green", "PORT OFFICE", 0.24, (-0.8, 2.32, 1.7), depth=0.012)
    # inside
    m.box("timber_pale", (2.6, 0.05, 0.7), (-0.9, 0.9, 0.95), bevel=0.008)
    for x in (-2.1, 0.3):
        m.box("steel_dark", (0.05, 0.74, 0.6), (x, 0.52, 0.95), bevel=0)
    m.box("steel_dark", (0.5, 0.34, 0.03), (-1.5, 1.2, 0.8), ry(200), bevel=0.008)
    m.beam("steel_dark", (-1.5, 0.92, 0.82), (-1.5, 1.1, 0.82), 0.05)
    VG.place(m, "desk_lamp", (-0.55, 0.925, 0.9), 200, "#3F6B58")
    VG.place(m, "cup", (-0.9, 0.925, 1.05), 30, "#A8392B")
    VG.card(m, 0.24, 0.32, (-1.0, 0.927, 0.85), rx(-90) @ rz(12))
    VG.card(m, 1.7, 1.05, (-0.8, 1.6, -1.575), color="#B9CDBF")   # chart of the canyon with the pads marked
    g = np.random.default_rng(6)
    for i in range(7):
        y = 1.17 + 0.14 * i
        m.tube(G, [(-1.6 + 0.2 * k, y + 0.05 * math.sin(k * 0.9 + i * 0.5) + 0.02 * g.random(), -1.572) for k in range(9)], 0.004, 3, "#7A6A4A", caps=False)
    for x, y in ((-1.2, 1.5), (-0.8, 1.72), (-0.35, 1.45)):
        m.lathe(G, [(0.04, 0), (0.025, 0)], (x, y, -1.57), rx(90), 12, "#A8392B")
    m.box("blue_grey", (0.9, 1.3, 0.4), (1.3, 0.8, -1.35), bevel=0.01)
    for k in range(4):
        m.box("blue_grey", (0.84, 0.29, 0.02), (1.3, 0.32 + 0.32 * k, -1.14), bevel=0.004, color=1.2)
        m.box("steel_bright", (0.14, 0.02, 0.02), (1.3, 0.36 + 0.32 * k, -1.125), bevel=0)
    m.box("lamp_warm", (1.2, 0.03, 0.14), (-0.6, 2.67, 0), bevel=0)
    # on the roof: cooling unit and aerial; by the door: notice frame and fire bucket
    m.box("wall_panel", (0.9, 0.6, 0.7), (-1.8, 3.2, -0.5), bevel=0.03)
    m.cyl("black", 0.22, 0.012, (-1.8, 3.2, -0.15), rx(90), 18)
    for k in range(5):
        VG.torus(m, "steel", 0.04 + 0.045 * k, 0.004, (-1.8, 3.2, -0.133), rx(90), 18, 4)
    m.rod("steel_dark", (2.4, 2.9, -1), (2.4, 5.6, -1), 0.03)
    for y, w in ((4.6, 0.5), (5.0, 0.42), (5.4, 0.34)):
        m.rod("steel_dark", (2.4 - w, y, -1), (2.4 + w, y, -1), 0.012, 5)
    m.lathe("red", [(0, 0), (0.1, 0), (0.14, 0.26), (0.148, 0.265), (0.135, 0.25), (0, 0.22)], (1.15, 0.0, 1.98), seg=14)
    m.lathe(G, [(0.13, 0.23), (0, 0.25)], (1.15, 0.0, 1.98), seg=14, color="#C9A874")
    m.collide((6.2, 2.9, 3.6), (0, 1.45, 0))


@piece()
def pt_fuel_dolly(m):
    """Fuel bowser on a wheeled bed, 7 m long along X: tank, pump cabinet at +X with gauges, counter, hose reel and nozzle."""
    m.box("steel_dark", (7, 0.14, 1.5), (0, 0.9, 0), bevel=0.02)
    for s in (-1, 1):
        m.box("steel_dark", (7, 0.24, 0.1), (0, 0.85, s * 0.95), bevel=0.012)
        m.box("yellow", (6.9, 0.06, 0.012), (0, 0.9, s * 1.005), bevel=0)
        for x in (-2.35, 2.6):  # mudguards
            n, r, w = 9, 0.52, (0.92 if x < 0 else 0.42)
            f = lambda u, v, x=x, s=s, w=w: (x + (w / 0.42 * 0.5) * 1.05 * math.cos(math.pi * (0.06 + 0.88 * u)), 0.42 + 0.5 * math.sin(math.pi * (0.06 + 0.88 * u)) ** 0.6, s * (0.88 + 0.28 * v))
            m.sheet("steel_dark", f, n, 1, both=True)
    wheels(m, (-2.85, -1.85, 2.6), 1.0, 0.42)
    m.lathe("white", [(0, -2.14), (0.4, -2.11), (0.75, -2.04), (1.0, -1.88), (1.1, -1.7), (1.12, -1.55), (1.12, 1.55), (1.1, 1.7), (1.0, 1.88), (0.75, 2.04), (0.4, 2.11), (0, 2.14)],
            (-1.1, 2.1, 0), rz(-90), seg=36, crease=60)
    for x in (-2.6, -1.1, 0.4):
        m.lathe("steel_dark", [(1.12, -0.06), (1.15, -0.06), (1.15, 0.06), (1.12, 0.06)], (x, 2.1, 0), rz(-90), seg=36)
        m.box("steel_dark", (0.16, 0.5, 1.7), (x, 1.12, 0), bevel=0.01)
        for s in (-1, 1):
            m.rod("steel_bright", (x, 1.32, s * 0.97), (x, 1.46, s * 0.97), 0.02, 6, True)
    for s in (-1, 1):
        on_tank(m, "red", "FUEL", 0.46, -1.85, 1.12, 2.1, 0, s)
        on_tank(m, "steel_dark", "HYDRAZINE FREE  4 000 L", 0.09, -1.85, 1.12, 2.1, 0, s, up=-0.34)
        q = Mesh()  # flame diamond
        VG.flat(q, G, [(-0.17, 0), (0, -0.17), (0.17, 0), (0, 0.17)], 0.002, color="#B0281C")
        VG.flat(q, G, [(-0.05, -0.07), (0.05, -0.07), (0.062, -0.01), (0.03, 0.03), (0.018, 0.0), (-0.004, 0.09), (-0.05, 0.03), (-0.062, -0.02)], 0.001, (0, 0, 0.0022), color=CREAM)
        m.merge(q, (-0.35, 2.1, s * 1.125), ry(0 if s > 0 else 180))
    # filler lid, breather, catwalk rail and ladder at the back
    m.lathe("steel", [(0.3, 1.1), (0.3, 1.18), (0.26, 1.2), (0.05, 1.22), (0, 1.22)], (-1.8, 2.1, 0), seg=18)
    for k in range(6):
        a = k * math.pi / 3
        m.cyl("steel_bright", 0.02, 0.03, (-1.8 + 0.27 * math.cos(a), 3.28, 0.27 * math.sin(a)), seg=6)
    m.tube("steel", [(-0.6, 3.15, 0), (-0.6, 3.4, 0), (-0.55, 3.47, 0), (-0.48, 3.42, 0)], 0.03, 8)
    for z in (-0.2, 0.2):
        m.tube("steel", [(-3.42, 0.95, z), (-3.2, 2.9, z), (-3.16, 2.95, z), (-2.95, 2.96, z)], 0.02, 7)
    for i in range(7):
        q = i / 6.5
        m.rod("steel", (-3.42 + 0.22 * q, 1.0 + 1.95 * q, -0.2), (-3.42 + 0.22 * q, 1.0 + 1.95 * q, 0.2), 0.014, 6)
    # pump cabinet
    m.box("green", (1.7, 1.9, 1.8), (2.4, 1.9, 0), bevel=0.05)
    for s in (-1, 1):
        f = I3 if s > 0 else ry(180)
        o = np.array([2.4, 0, 0])
        P = lambda x, y, z: o + f @ np.array([x, y, z])
        # control panel sunk in the side, under a rain hood
        m.box("steel_dark", (0.86, 0.62, 0.03), P(-0.32, 2.28, 0.9), f, bevel=0.008)
        m.box("steel", (0.92, 0.03, 0.14), P(-0.32, 2.62, 0.95), f @ rx(12), bevel=0.004)
        for i, (x, n_) in enumerate(((-0.58, 30.0), (-0.3, -45.0))):
            VG.dial(m, 0.1, P(x, 2.4, 0.915), f, n_, 9)
        m.box("glass_dark", (0.28, 0.1, 0.01), P(0.0, 2.45, 0.918), f, bevel=0)
        m.text("screen_lit", "0427.5", 0.055, P(0.0, 2.424, 0.924), f, 0, color="#F2C46A")
        for i, c in enumerate(("lamp_green", "lamp_amber", "lamp_red")):
            m.lathe(c, [(0.018, 0), (0.014, 0.012), (0, 0.016)], P(-0.09 + 0.09 * i, 2.32, 0.915), f @ rx(90), 10)
        estop(m, P(0.0, 2.13, 0.915), f)
        for i in range(3):
            m.box("steel_bright", (0.02, 0.06, 0.03), P(-0.62 + 0.12 * i, 2.13, 0.925), f @ rx(-20), bevel=0.004)
            VG.card(m, 0.07, 0.02, P(-0.62 + 0.12 * i, 2.055, 0.916), f)
        m.text("paint_white", "PUMP", 0.09, P(0.42, 2.62, 0.901), f, 0.001)
        for i in range(6):  # louvres
            m.box("green", (0.36, 0.05, 0.02), P(0.5, 2.1 + 0.075 * i, 0.905), f @ rx(30), bevel=0, color=0.6)
        # hose reel in the lower half
        m.box("black", (1.0, 0.86, 0.012), P(-0.24, 1.47, 0.897), f, bevel=0)
        r = f @ rx(90)
        m.lathe("steel", [(0, 0), (0.4, 0), (0.4, 0.015), (0.34, 0.02), (0.12, 0.02)], P(-0.3, 1.47, 0.9), r, 24)
        for i in range(4):
            VG.torus(m, "rubber", 0.2 + 0.045 * i, 0.03, P(-0.3, 1.47, 0.94), r, 22, 6)
        m.lathe("yellow", [(0.13, 0.0), (0.13, 0.09), (0.05, 0.1), (0, 0.1)], P(-0.3, 1.47, 0.9), r, 16)
        # nozzle in its holster
        m.box("steel_dark", (0.16, 0.24, 0.1), P(0.44, 1.5, 0.94), f, bevel=0.01)
        m.tube("steel_bright", [P(0.44, 1.52, 0.97), P(0.44, 1.7, 1.0), P(0.42, 1.8, 1.02)], 0.028, 9)
        m.box("red", (0.05, 0.16, 0.07), P(0.42, 1.86, 1.02), f @ rz(10), bevel=0.012)
        m.tube("steel_dark", [P(0.38, 1.94, 1.02), P(0.33, 1.86, 1.02), P(0.37, 1.78, 1.02)], 0.01, 6)
        m.tube("rubber", smooth_path([P(0.42, 1.94, 1.02), P(0.36, 2.02, 1.03), P(0.2, 1.8, 1.0), P(0.06, 1.55, 0.96)]), 0.026, 8)
    m.box("lamp_amber", (0.12, 0.1, 0.12), (2.4, 2.92, 0), bevel=0.02)
    for z in (-0.7, 0.7):
        m.box("lamp_red", (0.02, 0.07, 0.16), (-3.505, 0.9, z), bevel=0)
    m.box("steel_dark", (0.1, 0.36, 1.2), (3.46, 0.72, 0), bevel=0.01)
    tow_bar(m, 3.5, 0.5)
    m.collide((7, 3.2, 2.2), (0, 1.6, 0))


@piece()
def pt_power_cart(m):
    """Yellow ground-power cart, 2.6 m along X, control side to +Z."""
    m.box("yellow", (2.6, 1.1, 1.36), (0, 1.02, 0), bevel=0.05)
    m.box("steel_dark", (2.66, 0.12, 1.42), (0, 0.44, 0), bevel=0.015)
    m.box("black", (2.62, 0.02, 1.38), (0, 1.36, 0), bevel=0)      # seam of the lifting hood
    wheels(m, (-0.9, 0.9), 0.62, 0.26, 0.16)
    # roof: grille with a fan under it, exhaust with a rain flap, lifting eye
    m.box("black", (0.84, 0.02, 0.84), (0.5, 1.575, 0), bevel=0)
    m.cyl("steel_dark", 0.09, 0.03, (0.5, 1.58, 0), seg=14)
    for k in range(5):
        m.box("steel_dark", (0.34, 0.006, 0.1), (0.5, 1.59, 0), ry(72 * k) @ rx(20), bevel=0)
    for k in range(9):
        m.box("steel", (0.84, 0.014, 0.012), (0.5, 1.615, -0.36 + 0.09 * k), bevel=0)
    for s in (-1, 1):
        m.box("steel", (0.03, 0.04, 0.86), (0.5 + s * 0.42, 1.6, 0), bevel=0.004)
    m.tube("rust", [(-0.9, 1.5, -0.4), (-0.9, 1.9, -0.4), (-0.9, 1.98, -0.36), (-0.9, 2.02, -0.24)], 0.05, 12, caps=False)
    m.lathe("steel_dark", [(0.075, 1.57), (0.075, 1.6), (0.05, 1.6)], (-0.9, 0, -0.4), seg=14)
    VG.torus(m, "steel", 0.06, 0.016, (-0.35, 1.62, 0), rx(90), 14, 6)
    f = 0.68
    # control panel
    m.box("steel_dark", (1.02, 0.62, 0.02), (-0.62, 1.02, f + 0.005), bevel=0.004)
    for x, n_ in ((-0.95, 25.0), (-0.7, -20.0)):
        VG.dial(m, 0.09, (x, 1.17, f + 0.015), I3, n_, 9)
    m.text(G, "VOLTS", 0.028, (-0.95, 1.035, f + 0.0155), depth=0, color=CREAM)
    m.text(G, "AMPS", 0.028, (-0.7, 1.035, f + 0.0155), depth=0, color=CREAM)
    for i, c in enumerate(("lamp_green", "lamp_amber")):
        m.lathe(c, [(0.02, 0), (0.016, 0.012), (0, 0.016)], (-0.5 + 0.07 * i, 1.24, f + 0.015), rx(90), 10)
    m.box("red", (0.035, 0.12, 0.03), (-0.465, 1.12, f + 0.03), rx(-18), bevel=0.006)
    estop(m, (-0.27, 1.17, f + 0.015))
    for i, x in enumerate((-0.97, -0.72, -0.47)):   # three sockets, one with a plug in
        m.cyl("steel", 0.082, 0.03, (x, 0.85, f + 0.01), rx(90), 16)
        m.cyl("black", 0.062, 0.004, (x, 0.85, f + 0.038), rx(90), 16)
        if i < 2:
            for k in range(5):
                a = 1.257 * k + 0.3
                m.cyl("steel_bright", 0.009, 0.004, (x + 0.036 * math.cos(a), 0.85 + 0.036 * math.sin(a), f + 0.041), rx(90), 8)
        else:
            m.cyl(G, 0.066, 0.12, (x, 0.85, f + 0.03), rx(90), 14, color="#A8392B")
            m.tube("plastic_orange", smooth_path([(x, 0.85, f + 0.14), (x + 0.02, 0.76, f + 0.24), (x + 0.12, 0.45, f + 0.2), (x + 0.16, 0.2, f + 0.12), (x + 0.1, 0.06, f + 0.05)]), 0.03, 8)
    VG.flat(m, G, [(-0.07, 0), (0.07, 0), (0, 0.121)], 0.002, (-0.27, 0.8, f + 0.015), color="#D9B23A")
    VG.flat(m, G, [(0.009, 0.092), (-0.022, 0.044), (-0.003, 0.044), (-0.009, 0.012), (0.022, 0.056), (0.003, 0.056)], 0.001, (-0.27, 0.8, f + 0.017), color=INK)
    # louvres, lettering, cable hung on a horn
    for i in range(8):
        m.box("yellow", (0.62, 0.05, 0.02), (0.42, 0.68 + 0.075 * i, f + 0.005), rx(32), bevel=0, color=0.55)
    m.text("black", "GROUND POWER", 0.09, (0.45, 1.43, f + 0.001), depth=0.001)
    m.text("black", "GROUND POWER", 0.16, (0, 1.0, -f - 0.001), ry(180), 0.001)
    for i in range(3):
        VG.torus(m, "plastic_orange", 0.2, 0.028, (1.02, 0.95, f + 0.035 + 0.045 * i), rx(90), 20, 7)
    m.box("steel_dark", (0.1, 0.04, 0.2), (1.02, 1.12, f + 0.09), bevel=0.006)
    for x in (-1.1, 1.1):
        m.box("steel_bright", (0.05, 0.09, 0.02), (x, 1.36, f + 0.01), bevel=0.004)
    for s in (-1, 1):
        m.box("lamp_red", (0.02, 0.06, 0.14), (1.305, 0.75, s * 0.5), bevel=0)
    q = Mesh()
    tow_bar(q, 1.3, 0.3, 0.85, 0.5)
    m.merge(q, (0, 0, 0), ry(180))
    m.collide((2.7, 1.6, 1.4), (0, 0.8, 0))


STALLS = {"fruit": ("#A8402E", ["orange", "apple", "pear", "lemon"]), "veg": ("#2F5A44", ["cabbage", "tomato", "carrots", "aubergine"]),
          "bread": ("#C2723A", ["loaf", "bun", "baguette", "bun"]), "wares": ("#5A6E84", ["lantern", "jar", "teapot", "folded"])}


def stall(m, kind, seed):
    """Market stall 3 x 2 m: striped arched roof, boarded counter to +Z with a cloth skirt, goods in tilted crates."""
    g = np.random.default_rng(seed)
    dye, sells = STALLS[kind]
    for x in (-1.5, 1.5):
        for z in (-1.0, 1.0):
            m.rod("steel_dark", (x, 0, z), (x, 2.55, z), 0.025)  # up to the hoops that carry the cloth
            m.cyl("steel_dark", 0.06, 0.012, (x, 0, z), seg=10)
        m.rod("steel_dark", (x, 2.28, -1.0), (x, 2.28, 1.0), 0.018, 6)
    roof = lambda u, v: (-1.75 + 3.5 * u, 2.25 + 0.75 * math.sin(math.pi * (0.08 + 0.84 * u)) + 0.02 * math.sin(40 * u), -1.25 + 2.5 * v)
    n = 14
    for i in range(n):
        c = dye if i % 2 else "#DDD2BE"
        m.sheet("cloth", lambda u, v: roof((i + u) / n, v), 2, 2, c, both=False)
        for s in (0, 1):
            m.sheet("cloth", lambda u, v: np.add(roof((i + u) / n, s), (0, -v * (0.14 + 0.08 * math.sin(math.pi * u)), 0.01 * (2 * s - 1))), 4, 1, c, both=False)
    for z in (-1.0, 0.0, 1.0):  # hoops that carry the cloth
        m.tube("steel_dark", [np.add(roof(u, 0.5), (0, -0.03, z)) for u in np.linspace(0.07, 0.93, 13)], 0.014, 5)
    for i in range(3):  # counter boards, and the skirt gathered under them
        VG.plank(m, "timber_pale", (1.42, 0.045, 0.29), (-0.71, 0.945, 0.12 + 0.295 * i), seed=i + seed)
        VG.plank(m, "timber_pale", (1.42, 0.045, 0.29), (0.715, 0.945, 0.12 + 0.295 * i), seed=i + seed + 2)
    skirt = lambda u, v: (-1.36 + 2.72 * u, 0.92 * (1 - v) + 0.03, 0.82 + 0.028 * math.sin(75 * u) * (0.35 + 0.65 * v))
    m.sheet("cloth", skirt, 84, 2, np.asarray(VG.rgb(dye)) * 0.85, both=False)
    for s in (-1, 1):
        m.sheet("cloth", lambda u, v: (s * 1.36, 0.92 * (1 - v) + 0.03, 0.82 - 0.8 * u + 0.0 * v), 6, 1, np.asarray(VG.rgb(dye)) * 0.7, both=False)
    for x in (-1.25, 1.25):
        for z in (0.05, 0.75):
            m.box("timber_dark", (0.07, 0.92, 0.07), (x, 0.46, z), bevel=0.004)
    for i, k in enumerate(sells):
        x, t = -0.99 + 0.66 * i, rx(16)
        b = Mesh()
        for s in (-1, 1):
            VG.plank(b, "timber", (0.6, 0.12, 0.016), (0, 0.06, s * 0.27), seed=i + s)
            VG.plank(b, "timber", (0.016, 0.12, 0.54), (s * 0.292, 0.06, 0), seed=i)
        b.box("timber_dark", (0.58, 0.012, 0.54), (0, 0.03, 0), bevel=0)
        w = VG.ITEMS[k][0]
        cs = VG.ITEMS[k][1]
        if k in ("orange", "apple", "pear", "lemon", "tomato", "cabbage"):
            VG.pile(b, k, (0, 0.036, 0), 0.28, 0.255, g, 2 if k != "cabbage" else 1, step=0.088 if k != "cabbage" else 0.19)
        elif k == "baguette":
            for q in range(6):
                b.merge(VG.made(k, cs[q % 2]), (-0.23 + 0.092 * q, 0.036, 0), ry(3 * (g.random() - 0.5)))
        elif k in ("carrots", "aubergine"):
            for q in range(3 if k == "carrots" else 5):
                for h in range(2 if k == "aubergine" else 1):
                    b.merge(VG.made(k, cs[0]), (-0.17 + 0.17 * q if k == "carrots" else -0.2 + 0.1 * q, 0.036, 0.05 if k == "carrots" else -0.13 + 0.25 * h), ry(8 * (g.random() - 0.5)))
        else:
            nx = max(1, int(0.56 / (w + 0.01)))
            nz = 1 if w > 0.25 else 2 if w > 0.13 else 4 if k == "jar" else 3
            if k == "loaf":
                nx = nz = 2
            for q in range(nx):
                for h in range(nz):
                    b.merge(VG.made(k, cs[(q + h) % len(cs)]), (-0.28 + 0.56 * (q + 0.5) / nx, 0.036, -0.25 + 0.5 * (h + 0.5) / nz), ry(16 * (g.random() - 0.5)))
        b.box(G, (0.17, 0.09, 0.008), (0, 0.075, 0.281), bevel=0.002, color="#33393B")
        b.text(G, str(1 + (i * 3 + seed) % 9), 0.055, (0, 0.047, 0.2853), depth=0, color=CREAM)
        m.merge(b, (x, 1.03, 0.4), t)
        m.box("timber_dark", (0.5, 0.1, 0.05), (x, 1.02, 0.18), bevel=0)
    # empties under the back of the stall, a hanging scale and a shaded lamp
    for x, y, a in ((0.85, 0, 8), (0.8, 0.258, -6), (0.1, 0, 3)):
        b = Mesh()
        for s in (-1, 1):
            for k in range(2):
                VG.plank(b, "timber_pale", (0.6, 0.1, 0.014), (0, 0.07 + 0.13 * k, s * 0.2), seed=k)
                VG.plank(b, "timber_pale", (0.014, 0.1, 0.4), (s * 0.3, 0.07 + 0.13 * k, 0), seed=k + 1)
        b.box("timber_dark", (0.58, 0.012, 0.38), (0, 0.02, 0), bevel=0)
        for s in (-1, 1):
            for z in (-1, 1):
                b.box("timber_dark", (0.03, 0.26, 0.03), (s * 0.28, 0.13, z * 0.18), bevel=0)
        m.merge(b, (x, y, -0.65), ry(a))
    m.rod("steel", (-1.0, 2.12, 0.1), (-1.0, 2.78, 0.0), 0.006, 5)
    m.cyl(G, 0.1, 0.05, (-1.0, 2.05, 0.075), rx(90), 18, color="#3F6B58")
    VG.dial(m, 0.082, (-1.0, 2.05, 0.125), needle=25)
    for a in range(3):
        m.rod("steel", (-1.0, 1.97, 0.1), (-1.0 + 0.13 * math.cos(2.1 * a), 1.62, 0.1 + 0.13 * math.sin(2.1 * a)), 0.0025, 4)
    m.lathe("steel_bright", [(0, 0), (0.07, 0.004), (0.14, 0.04), (0.135, 0.04), (0.07, 0.01), (0, 0.006)], (-1.0, 1.58, 0.1), seg=16)
    m.rod("steel_dark", (0.2, 2.94, 0), (0.2, 2.42, 0), 0.008, seg=5)
    m.lathe("steel_dark", [(0.16, 2.3), (0.11, 2.38), (0.03, 2.43), (0.02, 2.47), (0, 2.475)], (0.2, 0, 0), seg=20)
    m.cyl("steel_dark", 0.02, 0.1, (0.2, 2.35, 0), seg=10)
    m.sphere("lamp_warm", 0.05, (0.2, 2.32, 0), seg=10, rings=6)
    m.collide((2.8, 1.0, 0.95), (0, 0.5, 0.4))


for _i, _k in enumerate(STALLS):
    stall(KIT.add(f"pt_stall_{_k}", Mesh(), 160), _k, _i + 1)


@piece()
def pt_board(m):
    """Overhead departures board: gantry 12 m wide along X, three screens, 4.3 m clear."""
    for x in (-6, 6):
        for z in (-0.4, 0.4):
            m.box("steel", (0.16, 6.4, 0.16), (x, 3.2, z), bevel=0.01)
        for i in range(6):
            m.beam("steel", (x, 0.4 + i, -0.4), (x, 1.4 + i, 0.4), 0.05)
        m.box("concrete", (0.7, 0.5, 1.3), (x, 0.25, 0), bevel=0.05)
        m.collide((0.7, 6.4, 1.3), (x, 3.2, 0))
    b = truss(Mesh(), 12, 0.8, "steel", chord=0.09, web=0.05, width=0.8)
    m.merge(b, (0, 6.5, 0))
    rows = [("VANTRY PORT", "PAD", ""), ("CORRIN RING", "1", "ON TIME"), ("SILL STATION", "3", "BOARDING"), ("CORRIN YARDS", "2", "ON TIME"), ("LANTERN GDNS", "5", "HELD: DUST")]
    for i in range(3):
        x = -3.9 + 3.9 * i
        for s in (0, 180):
            r = ry(s)
            c = r @ np.array([x, 0, 0])
            o = np.array([c[0], 0, 0])
            m.box("black", (3.6, 1.25, 0.14), o + r @ np.array([0, 4.95, 0.36]), r, bevel=0.02)
            for q in (-1.5, 1.5):  # hangers
                m.box("steel", (0.06, 0.3, 0.05), o + r @ np.array([q, 5.65, 0.36]), r, bevel=0)
            m.box("steel_dark", (3.66, 0.05, 0.3), o + r @ np.array([0, 5.6, 0.42]), r, bevel=0.008)
            for k, (a, p, st) in enumerate(rows):
                y = 5.35 - 0.225 * k
                mat = "lamp_amber" if k == 0 or "HELD" in st else "screen_lit"
                m.text(mat, a, 0.13, o + r @ np.array([-1.65, y, 0.432]), r, depth=0, align="l")
                m.text(mat, p, 0.13, o + r @ np.array([0.35, y, 0.432]), r, depth=0, align="l")
                if st:
                    m.text(mat, st, 0.13, o + r @ np.array([0.75, y, 0.432]), r, depth=0, align="l")


@piece(far=250)
def pt_barrier(m):
    """White concrete barrier, 2 m."""
    m.prism("paint_white", [(-0.3, 0), (0.3, 0), (0.1, 0.85), (-0.1, 0.85)], 2.0, (1, 0, 0), np.array([[0, -1, 0], [0, 0, 1], [-1, 0, 0]], float) @ ry(0))
    m.collide((2, 0.85, 0.5), (0, 0.42, 0))
