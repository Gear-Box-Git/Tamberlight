"""Vantry canyon kit: far-off city blocks, bridges, tram, and the furniture of the landing pad.

Pivots
  cy_block_*  90 m of terrace street as one piece. The front edge of the terrace is z=0, looking to
              +Z over the drop; buildings climb the slope behind. Made to be seen from 100 m or more.
  cy_bridge_* 46 m of bridge along X, deck at y=0.
  pt_*        port furniture. Stands on y=0, front to +Z.
"""
import math

import numpy as np

from ..kit.mesh import Mesh, catenary, rx, ry, rz
from ..kit.place import Kit
from .station import truss

KIT = Kit("canyon")
piece = KIT.piece
STOREY = 3.0
TERRACE_SLOPE = 0.13

PLASTERS = ["#CDBFA6", "#B9A68C", "#A9A49A", "#8E9696", "#B98A62", "#A4603F", "#D8D0C0", "#8A5A42"]


def quad(m, mat, at, u, v, color=1.0):
    """Flat rectangle: centre, half-width vector, half-height vector."""
    at, u, v = (np.asarray(a, float) for a in (at, u, v))
    n = np.cross(u, v)
    n /= np.linalg.norm(n)
    lu, lv = np.linalg.norm(u), np.linalg.norm(v)
    m.add(mat, [at - u - v, at + u - v, at + u + v, at - u + v], [n] * 4,
          [(-lu, lv), (lu, lv), (lu, -lv), (-lu, -lv)], [(0, 1, 2), (0, 2, 3)], color)


# ---------------------------------------------------------------- city blocks
def pane(m, on, *a):
    """Window. Dark ones are nearly black plaster, so a whole block draws with three materials."""
    quad(m, "window_warm", *a) if on else quad(m, "plaster", *a, color=0.035)


def house(m, g, at, w, d, floors, base=8.0):
    """One simple building with its foundation, centred at `at` on the ground."""
    x, y, z = at
    h = floors * STOREY + 0.6
    brick = g.random() < 0.42
    mat = "brick" if brick else "plaster"
    tone = 0.75 + 0.35 * g.random() if brick else None
    from ..kit.mesh import _rgb
    col = tone * np.ones(3) if brick else np.minimum(_rgb(PLASTERS[g.integers(len(PLASTERS))]) / _rgb("#CDBFA6") * (0.85 + 0.2 * g.random()), 1.0)
    m.slab(mat, x - w / 2, x + w / 2, y, y + h, z - d / 2, z + d / 2, skip="-y+y-z", color=col)
    m.slab("brick", x - w / 2 - 0.2, x + w / 2 + 0.2, y - base, y + 0.25, z - d / 2, z + d / 2 + 0.2, skip="-y-z", color=0.55)
    m.slab(mat, x - w / 2 - 0.18, x + w / 2 + 0.18, y + h, y + h + 0.55, z - d / 2, z + d / 2 + 0.18, skip="-z", color=col * 0.85)
    top = y + h + 0.55
    nx, nz = max(2, round(w / 3.1)), max(2, round(d / 3.1))
    lit = 0.05 + 0.2 * g.random()
    tall = 0.62 if g.random() < 0.6 else 0.85
    for f in range(floors):
        yy = y + 0.6 + STOREY * (f + 0.5)
        for i in range(nx):
            if g.random() < 0.06:
                continue
            on = g.random() < lit
            pane(m, on, (x - w / 2 + w * (i + 0.5) / nx, yy, z + d / 2 + 0.05), (0.5, 0, 0), (0, tall, 0))
        for s in (-1, 1):
            for i in range(nz):
                if g.random() < 0.25:
                    continue
                on = g.random() < lit
                pane(m, on, (x + s * (w / 2 + 0.05), yy, z - d / 2 + d * (i + 0.5) / nz), (0, 0, -s * 0.5), (0, tall, 0))
        if g.random() < 0.22:
            bw = w * (0.3 + 0.5 * g.random())
            bx = x + (w - bw) * (g.random() - 0.5)
            m.slab("plaster", bx - bw / 2, bx + bw / 2, yy - 1.5, yy - 0.5, z + d / 2, z + d / 2 + 1.1, skip="-z", color=col * 0.7)
    u = g.random()
    if u < 0.4:
        q = 0.3 + 0.3 * g.random()
        m.slab(mat, x - w * q / 2, x + w * q / 2, top, top + 2.6, z - d * 0.4, z, skip="-y", color=col * 0.95)
        pane(m, False, (x, top + 1.3, z + 0.05), (0.5, 0, 0), (0, 0.9, 0))
    if u > 0.55:
        m.cyl("plaster", 1.0, 1.7, (x + w * 0.25, top + 0.5, z + d * 0.15), seg=8, color=0.12)
    return h


def block(m, seed, length=90.0, rows=((-7, 3, 6), (-19, 4, 8), (-32, 6, 12)), wall=True):
    """A stretch of terrace: rows are (z of the row, fewest and most floors)."""
    g = np.random.default_rng(seed)
    for z, lo, hi in rows:
        x = -length / 2 + 2 * g.random()
        top = 0
        while x < length / 2 - 7:
            w = 7 + 6 * g.random()
            w = min(w, length / 2 - x)
            d = 8 + 3.5 * g.random()
            if g.random() < 0.93:
                f = int(g.integers(lo, hi + 1))
                house(m, g, (x + w / 2, -z * TERRACE_SLOPE + 0.3, z + 1.5 * (g.random() - 0.5)), w, d, f)
                top = max(top, f)
            x += w + (0.0 if g.random() < 0.55 else 1.0 + 3.0 * g.random())
        hgt = (lo + hi) / 2 * STOREY
        m.collide((length, hgt + 8, 11), (0, -z * TERRACE_SLOPE + (hgt - 8) / 2, z))
    if wall:  # brick retaining wall with buttresses along the drop
        m.slab("brick", -length / 2, length / 2, -9, 0.9, 0.0, 0.9, skip="-y-z", color=0.7)
        for i in range(int(length / 7)):
            m.slab("brick", -length / 2 + 7 * i + 3, -length / 2 + 7 * i + 4.2, -9, 0.3 + 0.8 * g.random(), 0.9, 1.8, skip="-y-z", color=0.6)
    for i in range(4):  # street lamps along the edge
        m.sphere("window_warm", 0.4, (-length * 0.375 + length * 0.25 * i, 5.4, -1.0), seg=5, rings=3)
        m.beam("plaster", (-length * 0.375 + length * 0.25 * i, 0, -1.0), (-length * 0.375 + length * 0.25 * i, 5.2, -1.0), 0.16, color=0.15)
    for _ in range(5):  # stairs between rows
        x = (g.random() - 0.5) * (length - 8)
        m.beam("plaster", (x, 0.5, -1), (x, 5.2, -36), 1.8, 0.8, color=0.5)
    return m


for _i in range(5):
    block(KIT.add(f"cy_block_{'abcde'[_i]}", Mesh()), 100 + _i)
for _i in range(2):
    block(KIT.add(f"cy_block_low_{'ab'[_i]}", Mesh()), 200 + _i, rows=((-6, 2, 4), (-18, 3, 6)))
block(KIT.add("cy_block_short", Mesh()), 301, length=36, rows=((-7, 3, 5), (-19, 4, 8), (-32, 6, 10)))


_N = np.random.default_rng(8).random((97, 97))


def _noise2(x, y):
    i, j = int(math.floor(x)), int(math.floor(y))
    f, g = x - i, y - j
    f, g = f * f * (3 - 2 * f), g * g * (3 - 2 * g)
    n = lambda a, b: _N[a % 97, b % 97]
    return (n(i, j) * (1 - f) + n(i + 1, j) * f) * (1 - g) + (n(i, j + 1) * (1 - f) + n(i + 1, j + 1) * f) * g


def cliff(m, seed, w=150.0, h=62.0, run=15.0):
    """Layered rock face, standing on y=0 and leaning back `run` metres over its height. Hard beds
    stick out, soft ones are cut back, and the edges curl into the ground behind."""
    g = np.random.default_rng(seed)
    beds = [-2.0]
    while beds[-1] < h + 2:
        beds.append(beds[-1] + (1.2 + 4.2 * g.random() if len(beds) % 2 else 0.5 + 1.2 * g.random()))
    out = [g.random() for _ in beds]
    ys = [y for a, b in zip(beds, beds[1:]) for y in (a + 0.12, b - 0.12)]
    nu, o = 40, seed * 7.3
    P, C = [], []
    for u in np.linspace(0, 1, nu + 1):
        x = (u - 0.5) * w
        edge = min(1, min(u, 1 - u) * 12)
        for k, y in enumerate(ys):
            b = k // 2
            hard = b % 2 == 0
            y1 = y + 1.6 * (_noise2(x / 26 + o, b * 0.35) - 0.5)
            bulge = 6.5 * _noise2(x / 15 + o, y / 34) + 2.6 * _noise2(x / 5.2 + o, y / 12 + 9)
            d = 0.6 + bulge * (1.0 if hard else 0.72) + (1.4 * out[b] if hard else -1.0) + 0.8 * _noise2(x / 2.9, b * 3.1 + o)
            P.append((x, y1, -run * y / h + d * edge - 2.2 * (1 - edge)))
            t = (0.80 + 0.2 * out[b]) if hard else 0.42
            C.append((t, t * (0.95 if hard else 0.9), t * (0.90 if hard else 0.82)))
    P, C = np.array(P).reshape(nu + 1, len(ys), 3), np.array(C)
    # flat-shaded across beds, smooth along them
    N = np.cross(np.gradient(P, axis=0), np.gradient(P, axis=1))
    N /= np.linalg.norm(N, axis=2, keepdims=True)
    U = np.stack([P[..., 0], -P[..., 1]], 2)
    c = len(ys)
    i, j = np.meshgrid(np.arange(nu), np.arange(c - 1), indexing="ij")
    k = (i * c + j).ravel()
    m.add("cliff", P, N, U, np.vstack([np.column_stack([k, k + 1, k + c + 1]), np.column_stack([k, k + c + 1, k + c])]), C)


for _i in range(3):
    cliff(KIT.add(f"cy_cliff_{'abc'[_i]}", Mesh()), 3 + _i)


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
def tram_car(m, number):
    """Hanging car. The origin is on the cable; the floor is 5.2 m below. Travels along +-X."""
    m.box("red", (5.6, 1.0, 2.5), (0, -4.7, 0), bevel=0.12)
    m.box("white", (5.6, 0.35, 2.5), (0, -2.75, 0), bevel=0.12)
    m.box("glass_dark", (5.4, 1.35, 2.36), (0, -3.6, 0), bevel=0.05)
    for x in (-2.7, -0.95, 0.95, 2.7):
        for z in (-1.2, 1.2):
            m.box("white", (0.12, 1.4, 0.08), (x, -3.6, z), bevel=0)
    m.box("lamp_warm", (4.6, 0.04, 0.3), (0, -2.94, 0), bevel=0)
    for s in (-1, 1):
        m.box("lamp_warm", (0.04, 0.16, 0.3), (2.81 * s, -4.6, 0.7), bevel=0)
        m.text("paint_white", str(number), 0.45, (0, -4.88, 1.26 * s), ry(0 if s > 0 else 180))
    m.beam("steel_dark", (0, -2.6, 0), (0, -0.2, 0), 0.22)
    m.box("steel_dark", (2.2, 0.35, 0.4), (0, -0.05, 0), bevel=0.05)
    for x in (-0.85, 0.85):
        m.rod("steel", (x, 0.1, -0.12), (x, 0.1, 0.12), 0.24, seg=12, caps=True)
    return m


@piece()
def cy_tram_stop(m):
    """Platform with a roof; the cable passes 7 m over the deck (y=0). Cars stop on both sides in z."""
    m.box("concrete", (18, 1, 4.4), (0, -0.5, 0), bevel=0.05, solid=True)
    for s in (-1, 1):
        m.box("yellow", (18, 0.02, 0.25), (0, 0.01, s * 2.0), bevel=0)
    m.box("brick", (10, 16, 3.6), (0, -9, 0), bevel=0, skip="+y-y")
    for x in (-6, 6):
        m.beam("rust", (x, 0, 0), (x, 9.2, 0), 0.6)
        m.beam("rust", (x, 8.6, -4.2), (x, 8.6, 4.2), 0.45)
        for s in (-1, 1):
            m.beam("rust", (x, 6.5, 0), (x, 8.6, 3 * s), 0.25)
            m.rod("rust", (x - 0.2, 7.2, 3 * s), (x + 0.2, 7.2, 3 * s), 0.5, seg=12, caps=True)
            m.beam("rust", (x, 8.4, 3 * s), (x, 7.2, 3 * s), 0.18)
    m.box("sign_green", (19, 0.25, 9.4), (0, 9.2, 0), bevel=0.05)
    for x in (-4, 0, 4):
        m.box("lamp_warm", (1.4, 0.06, 0.2), (x, 8.3, 0), bevel=0)


# ---------------------------------------------------------------- port furniture
@piece(far=300)
def pt_rail(m):
    """Kerb and low rail, 3.87 m long along X, walkers on the +Z side."""
    for i in range(4):
        m.box("yellow" if i % 2 else "black", (0.96, 0.24, 0.34), (-1.45 + 0.967 * i, 0.12, 0), bevel=0.04)
    for x in (-1.45, 0.48):
        m.rod("steel", (x, 0.2, -0.05), (x, 1.05, -0.05), 0.03)
    for y in (0.62, 1.05):
        m.rod("steel", (-1.95, y, -0.05), (1.95, y, -0.05), 0.028)
    m.collide((3.95, 1.1, 0.34), (0, 0.55, 0))


@piece(far=250)
def pt_deck_lamp(m):
    m.cyl("steel_dark", 0.2, 0.06, seg=12)
    m.cyl("lamp_amber", 0.12, 0.075, seg=10)


@piece(far=250)
def pt_deck_lamp_green(m):
    m.cyl("steel_dark", 0.2, 0.06, seg=12)
    m.cyl("lamp_green", 0.12, 0.075, seg=10)


@piece(far=600)
def pt_mast(m):
    """Port light, 8 m, with a flat head reaching to +Z."""
    m.cyl("steel_dark", 0.13, 8, seg=10, r2=0.09)
    m.box("concrete", (0.7, 0.5, 0.7), (0, 0.25, 0), bevel=0.05)
    m.box("steel_dark", (0.36, 0.1, 2.2), (0, 8, 0.9), bevel=0.02)
    m.box("lamp_warm", (0.26, 0.02, 1.9), (0, 7.94, 0.95), bevel=0)
    m.collide((0.7, 8, 0.7), (0, 4, 0))


@piece()
def pt_hut(m):
    """White port hut, 6 x 3.4 m, green roof, windows and hatch to +Z."""
    m.slab("white", -3, 3, 0, 2.7, -1.7, 1.7, bevel=0.03)
    m.slab("green", -3.35, 3.35, 2.7, 2.9, -2.05, 2.05, bevel=0.03)
    m.slab("concrete", -3.1, 3.1, 0, 0.14, -1.8, 1.8)
    for x in (-2.1, -0.8, 0.5):
        m.box("steel_dark", (1.02, 1.0, 0.06), (x, 1.65, 1.7), bevel=0.02)
        m.box("glass_dark", (0.88, 0.86, 0.08), (x, 1.65, 1.71), bevel=0)
    m.box("green", (0.95, 2.05, 0.08), (2.0, 1.1, 1.7), bevel=0.02)
    m.box("steel_bright", (0.04, 0.14, 0.12), (1.65, 1.1, 1.74))
    m.box("lamp_warm", (0.3, 0.1, 0.14), (2.0, 2.35, 1.76), bevel=0.02)
    for s in (-1, 1):
        m.box("glass_dark", (0.06, 0.86, 1.4), (3.0 * s, 1.65, 0), bevel=0)
    m.box("wall_panel", (0.9, 0.6, 0.7), (-1.8, 3.2, -0.5), bevel=0.03)
    m.rod("steel_dark", (2.4, 2.9, -1), (2.4, 5.6, -1), 0.03)
    m.text("green", "PORT OFFICE", 0.24, (-0.8, 2.32, 1.705))
    m.collide((6.2, 2.9, 3.6), (0, 1.45, 0))


def wheels(m, xs, z, r, w=0.22):
    for x in xs:
        for s in (-1, 1):
            m.cyl("rubber", r, w, (x, r, s * z - w / 2), rx(90), seg=18, bevel=0.03)
            m.cyl("steel", r * 0.5, w + 0.04, (x, r, s * z - w / 2 - 0.02), rx(90), seg=12)


@piece()
def pt_fuel_dolly(m):
    """Fuel tank on a wheeled bed, 7 m long along X, pump box at +X."""
    m.box("steel_dark", (7, 0.22, 2.0), (0, 0.85, 0), bevel=0.03)
    wheels(m, (-2.9, -1.8, 2.6), 1.0, 0.42)
    m.lathe("white", [(0, -2.1), (0.7, -2.08), (1.0, -1.9), (1.12, -1.6), (1.12, 1.6), (1.0, 1.9), (0.7, 2.08), (0, 2.1)],
            (-1.1, 2.1, 0), rz(-90), seg=28)
    for x in (-2.6, -1.1, 0.4):
        m.lathe("steel_dark", [(1.12, -0.09), (1.18, -0.09), (1.18, 0.09), (1.12, 0.09)], (x, 2.1, 0), rz(-90), seg=28)
        m.box("steel_dark", (0.2, 0.5, 1.6), (x, 1.15, 0))
    m.box("green", (1.7, 1.9, 1.9), (2.4, 1.92, 0), bevel=0.06)
    for i in range(5):
        m.box("black", (1.1, 0.05, 0.02), (2.4, 2.2 + 0.09 * i, 0.955), bevel=0)
    m.box("steel", (0.6, 0.5, 0.04), (2.4, 1.6, 0.95))
    m.rod("steel_bright", (2.2, 1.6, 0.98), (2.6, 1.6, 0.98), 0.03)
    m.text("red", "FUEL", 0.4, (-1.85, 1.95, 1.17), depth=0.02)
    m.beam("steel_dark", (3.5, 0.8, 0), (4.6, 0.35, 0), 0.1)
    m.collide((7, 3.2, 2.2), (0, 1.6, 0))


@piece()
def pt_power_cart(m):
    """Yellow ground-power cart, 2.6 m along X."""
    m.box("yellow", (2.6, 1.15, 1.4), (0, 1.0, 0), bevel=0.06)
    m.box("steel_dark", (2.4, 0.2, 1.2), (0, 0.36, 0))
    wheels(m, (-0.9, 0.9), 0.66, 0.26, 0.16)
    m.box("black", (0.9, 0.05, 0.8), (0.3, 1.6, 0), bevel=0.02)
    for i in range(6):
        m.box("black", (0.9, 0.045, 0.02), (0.6, 0.75 + 0.09 * i, 0.705), bevel=0)
    m.box("steel_dark", (0.8, 0.42, 0.03), (-0.65, 1.2, 0.7))
    for x in (-0.85, -0.6):
        m.cyl("paint_white", 0.09, 0.02, (x, 1.24, 0.715), rx(90), seg=14)
    m.box("lamp_green", (0.07, 0.07, 0.03), (-0.38, 1.28, 0.715), bevel=0)
    m.rod("steel_dark", (-1.3, 0.5, 0), (-2.1, 0.75, 0), 0.03)
    m.collide((2.7, 1.6, 1.4), (0, 0.8, 0))


def stall(m, seed):
    """Market stall 3 x 2 m with an arched cloth roof (white; tint it) over a stocked counter."""
    g = np.random.default_rng(seed)
    for x in (-1.5, 1.5):
        for z in (-1.0, 1.0):
            m.rod("steel_dark", (x, 0, z), (x, 2.3, z), 0.025)
    roof = lambda u, v: (-1.75 + 3.5 * u, 2.25 + 0.75 * math.sin(math.pi * (0.08 + 0.84 * u)) + 0.02 * math.sin(40 * u), -1.25 + 2.5 * v)
    m.sheet("cloth", roof, 14, 2)
    for s in (0, 1):
        m.sheet("cloth", lambda u, v: np.add(roof(u, s), (0, -v * (0.16 + 0.09 * abs(math.sin(u * math.pi * 7))), 0)), 42, 1, color=0.85)
    m.box("wall_panel", (2.6, 0.92, 0.75), (0, 0.46, 0.4), bevel=0.02)
    m.box("timber_pale", (2.8, 0.05, 0.9), (0, 0.945, 0.4))
    cols = ["#B5532B", "#C9983A", "#5E7A3C", "#8E2F22", "#D8C79A"]
    for i in range(4):
        x = -1.0 + 0.66 * i
        m.box("timber", (0.56, 0.16, 0.5), (x, 1.05, 0.45), bevel=0.01)
        for _ in range(9):
            m.sphere("skin_fruit", 0.065, (x + 0.42 * (g.random() - 0.5), 1.15 + 0.04 * g.random(), 0.45 + 0.36 * (g.random() - 0.5)), seg=8, rings=5, color=cols[(i + seed) % 5])
    m.box("timber", (0.7, 0.5, 0.5), (0.9, 0.25, -0.7), bevel=0.01)
    m.rod("steel_dark", (0, 2.9, 0), (0, 2.35, 0), 0.008, seg=5)
    m.sphere("lamp_warm", 0.06, (0, 2.3, 0), seg=10, rings=6)
    m.collide((2.8, 1.0, 0.95), (0, 0.5, 0.4))


stall(KIT.add("pt_stall_a", Mesh(), 300), 1)
stall(KIT.add("pt_stall_b", Mesh(), 300), 3)


@piece()
def pt_board(m):
    """Overhead departures board: gantry 12 m wide along X, three screens, 4.6 m clear."""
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
            m.box("black", (3.6, 1.25, 0.14), o + r @ np.array([0, 5.25, 0.36]), r, bevel=0.02)
            for k, (a, p, st) in enumerate(rows):
                y = 5.65 - 0.225 * k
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
