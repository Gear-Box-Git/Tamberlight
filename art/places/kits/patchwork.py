"""Patchwork Union station kit: rooms cut from other makers' ships, joined by welded frames.

Outline cues: a partial wheel with lattice filling the gap, and old hulls in the middle.
Everything painted uses the white panel material tinted per panel, so a hull of forty colours is still one draw.

Pivots follow station.py. Room pieces are named pw_<donor>_<part> on the 4 m grid:
  pw_<donor>_wall, _wall_door, _floor, _ceiling, and door_leaf(donor) for the leaf that fits its hole.
Every donor's doorway is a different size: see DOORS. Leave a 1 m gap between rooms and fill it with collar().
Long outside pieces run along Z, centred. pw_wheel_* pieces have the wheel's centre towards -X.
"""
import math

import numpy as np

from ..kit.materials import linear
from ..kit.mesh import I3, SANS, Mesh, _layout, _rgb, catenary, rx, ry, rz
from ..kit.place import Kit
from .station import stairs

KIT = Kit("patchwork")
piece = KIT.piece
PAINT = "white_panel"
_BASE = np.array(linear("#DAD8D2"))


def paint(hexcol, k=1.0):
    """Tint that makes PAINT come out as this colour."""
    return np.clip(_rgb(hexcol) / _BASE * k, 0, 1)


ORANGE, GREEN, CREAM, GREY = "#B5693A", "#6F7F5C", "#D7CDBA", "#A6A29A"
BLUE, OCHRE, RED, DARK, BROWN, BONE, SAGE = "#4C5A70", "#B08F45", "#9A4A38", "#55564F", "#5E4638", "#D2CCBD", "#8B9384"
# What each stretch of hull was cut from. The first colours are the commonest.
DONORS = [
    [CREAM, CREAM, GREY, GREEN, CREAM, ORANGE],
    [GREY, GREY, "#8C8E90", GREY, BLUE, CREAM],
    [ORANGE, OCHRE, CREAM, ORANGE, BROWN, GREY],
    [GREEN, CREAM, SAGE, GREEN, GREY, OCHRE],
    [CREAM, GREY, BLUE, RED, CREAM, OCHRE],
    [BROWN, DARK, ORANGE, GREY, BROWN, RED],
]


def pick(g, zone):
    """Paint for one panel: mostly the stretch's own two colours, sun-bleached and grimy, never bright."""
    pal = DONORS[zone % len(DONORS)] if g.random() < 0.88 else DONORS[g.integers(len(DONORS))]
    c = paint(pal[min(int(g.exponential(1.5)), len(pal) - 1)])
    grey, k = c.mean(), 0.2 + 0.25 * g.random()
    return (c * (1 - k) + grey * k) * (0.6 + 0.35 * g.random())


def hand(m, s, size, at=(0, 0, 0), rot=I3, color=CREAM, seed=1, depth=0.006, track=0.08):
    """Hand-painted lettering: every letter a little off."""
    g = np.random.default_rng(seed)
    adv = [_layout(c, SANS, 0)[1] / 700 * size if c != " " else size * 0.35 for c in s]
    x = -(sum(adv) + track * size * (len(s) - 1)) / 2
    for c, a in zip(s, adv):
        if c != " ":
            k = size * (0.92 + 0.16 * g.random())
            r = rot @ rz(float(g.normal(0, 3.5)))
            m.text(PAINT, c, k, np.asarray(at, float) + rot @ np.array([x + a / 2, g.normal(0, 0.03) * size, 0]), r, depth, color=paint(color))
        x += a + track * size
    return m


# ---------------------------------------------------------------- hulls
def _hit(cuts, p):
    return any(((p > lo) & (p < hi)).all(1).any() for lo, hi in cuts)


def hull(m, r, z0, z1, seed, seg=24, cuts=(), at=(0, 0), windows=0.12, ribs=True, solid=True):
    """Patched drum along Z. `cuts` are (low, high) boxes where the skin is left out, for tunnels and doors."""
    g = np.random.default_rng(seed)
    cx, cy = at
    cuts = [(np.asarray(a, float), np.asarray(b, float)) for a, b in cuts]
    da = 360 / seg
    w = 2 * r * math.sin(math.radians(da / 2))

    def corners(a, a2, lo, hi, rr):
        return np.array([[cx + rr * math.cos(t), cy + rr * math.sin(t), z] for t in np.radians(np.linspace(a, a2, 4)) for z in np.linspace(lo, hi, 4)])

    z, zone, left = z0, int(g.integers(6)), 0
    while z < z1 - 0.05:
        L = min(1.3 + 1.6 * g.random(), z1 - z)
        if z1 - z - L < 0.8:
            L = z1 - z
        if left <= 0:
            zone, left = int(g.integers(6)), 2 + int(g.integers(4))
            if ribs and z > z0:  # weld band where two donors meet
                mat, col = [("yellow", 1), ("steel", 1), ("black", 1)][g.integers(3)]
                for i in range(seg):
                    if not _hit(cuts, corners(da * i, da * (i + 1), z - 0.2, z + 0.2, r)):
                        q = rz(da * (i + 0.5))
                        m.box(mat, (0.34, w + 0.08, 0.26), q @ np.array([r * 0.99 + 0.1, 0, z]) + [cx, cy, 0], q, skip="-x-y+y", color=col)
        left -= 1
        for i in range(seg):
            a = da * i
            if _hit(cuts, corners(a, a + da, z, z + L, r)):
                continue
            q, c = rz(a + da / 2), r * math.cos(math.radians(da / 2))
            P = np.array([[c - 0.07, y, zz] for y, zz in ((-w / 2, z), (w / 2, z), (w / 2, z + L), (-w / 2, z + L))])
            m.add("steel_dark", P @ q.T + [cx, cy, 0], np.tile(q[:, 0], (4, 1)), P[:, 1:], [(0, 1, 2), (0, 2, 3)], 0.6)
            if g.random() < 0.035:
                continue
            split = 2 if L > 1.9 and g.random() < 0.35 else 1
            for k in range(split):
                l2 = L / split
                zc = z + l2 * (k + 0.5)
                t = 0.1 + 0.05 * g.random()
                m.box(PAINT, (t, w - 0.05, l2 - 0.05), q @ np.array([c - 0.06 + t / 2, 0, zc]) + [cx, cy, 0], q, skip="-x", color=pick(g, zone))
                if g.random() < windows:
                    m.box("window_warm" if g.random() < 0.7 else "glass_dark", (0.05, w * 0.22, 0.6), q @ np.array([c + 0.1, 0, zc]) + [cx, cy, 0], q, skip="-x")
        z += L
    for _ in range(int((z1 - z0) * r / 14)):  # boxes, vents and tanks somebody bolted on
        a, zz, s = g.random() * 360, z0 + 1 + (z1 - z0 - 2) * g.random(), 0.3 + 0.9 * g.random(3)
        q = rz(a)
        c = q @ np.array([r + s[0] * 0.3, 0, zz]) + [cx, cy, 0]
        if not _hit([(a - 1.2, b + 1.2) for a, b in cuts], c[None]):
            m.box(PAINT, s, c, q, skip="-x", color=pick(g, zone))
    if solid:
        facets, step = 12, 2.0
        n = int(math.ceil((z1 - z0) / step))
        for i in range(facets):
            a, run = 30 * i, None
            q = rz(a + 15)
            for k in range(n + 1):
                lo = z0 + step * k
                ok = k < n and not _hit(cuts, corners(a, a + 30, lo, min(lo + step, z1), r * 0.97))
                if ok and run is None:
                    run = lo
                if not ok and run is not None:
                    hi = min(lo, z1)
                    m.collide((0.5, r * 0.52, hi - run), q @ np.array([r * 0.955, 0, (run + hi) / 2]) + [cx, cy, 0], q)
                    run = None
    return m


def dome(m, r, z, sign, seed, seg=24, at=(0, 0), depth=0.6):
    """Patched round end with a docking nozzle, bulging along sign * Z."""
    g = np.random.default_rng(seed)
    lat = [0, 0.3, 0.62, 0.95, 1.25]
    zone = int(g.integers(6))
    da = 360 / seg

    def p(a, t, k=1.0):
        a = math.radians(a)
        return np.array([at[0] + k * r * math.cos(t) * math.cos(a), at[1] + k * r * math.cos(t) * math.sin(a), z + sign * k * r * depth * math.sin(t)])

    m.lathe("steel_dark", [(r * 0.985 * math.cos(t), r * depth * 0.985 * math.sin(t)) for t in np.linspace(0, 1.3, 7)], (*at, z), rx(90 * sign), seg=seg)
    for j in range(4):
        for i in range(seg):
            e, f = 0.4 / math.cos(lat[j] * 0.8), 0.012
            P = np.array([p(da * i + e, lat[j] + f), p(da * (i + 1) - e, lat[j] + f), p(da * (i + 1) - e, lat[j + 1] - f), p(da * i + e, lat[j + 1] - f)])
            n = np.cross(P[1] - P[0], P[3] - P[0])
            n *= np.sign(n @ (P.mean(0) - [at[0], at[1], z])) / np.linalg.norm(n)
            m.add(PAINT, P, np.tile(n, (4, 1)), [(0, 0), (1.5, 0), (1.5, 1.5), (0, 1.5)], [(0, 1, 2), (0, 2, 3)], pick(g, zone))
    top, k = r * depth * 0.93, r / 6
    m.lathe("steel", [(1.9 * k, top - 0.5), (1.9 * k, top + 0.5 * k), (1.5 * k, top + 0.9 * k), (1.1 * k, top + 0.9 * k)], (*at, z), rx(90 * sign), seg=20)
    m.lathe("orange_panel", [(1.1 * k, top + 0.9 * k), (0.8 * k, top + 0.4 * k), (0, top + 0.4 * k)], (*at, z), rx(90 * sign), seg=20)
    m.collide((r * 1.4, r * 1.4, r * depth), (*at, z + sign * r * depth / 2))
    return m


WHEEL_R, WHEEL_TUBE, WHEEL_STEP = 60.0, 7.5, 11.25


for _i in range(4):
    _m = hull(KIT.add(f"pw_wheel_{'abcd'[_i]}", Mesh()), WHEEL_TUBE, -6.65, 6.65, 60 + _i, seg=20, windows=0.09, ribs=_i % 2 == 0, solid=False)
    for _e in (-1, 1):
        _m.lathe(["yellow", "black", "steel", "black"][_i], [(7.2, -0.3), (7.95, -0.3), (7.95, 0.3), (7.2, 0.3)], (0, 0, _e * 5.95), rx(90), seg=20)
    _m.collide((11.2, 11.2, 12.4), (0, 0, 0)).collide((15, 6, 12.4), (0, 0, 0)).collide((6, 15, 12.4), (0, 0, 0))
for _s, _n in ((-1, "pw_wheel_end_a"), (1, "pw_wheel_end_b")):
    dome(KIT.add(_n, Mesh()), WHEEL_TUBE, 0, _s, 70 + _s, seg=20, depth=0.3)


def lattice(m, half, length, mat="yellow", chord=0.45, web=0.22, bays=4, seed=0, solid=True):
    """Square welded boom along Z. Odd members are a different colour, because they were spares."""
    g = np.random.default_rng(seed)
    d = length / bays
    for x in (-half, half):
        for y in (-half, half):
            m.box(mat, (chord, chord, length), (x, y, 0), bevel=0, skip="-z+z")
    for i in range(bays):
        z = -length / 2 + d * i
        for f in range(4):
            q = rz(90 * f)
            p = lambda *v: q @ np.array(v, float)
            odd = lambda: ["rust", "steel_dark", "orange_panel"][g.integers(3)] if g.random() < 0.18 else mat
            m.beam(odd(), p(-half, half, z), p(half, half, z), web)
            m.beam(odd(), p(-half, half, z), p(half, half, z + d) if i % 2 else p(half, half, z + d), web * 0.8)
            m.beam(odd(), p(half, half, z), p(-half, half, z + d), web * 0.8)
    if solid:
        m.collide((2 * half + chord, 2 * half + chord, length), (0, 0, 0))
    return m


@piece()
def pw_wheel_lattice(m):
    """The missing part of the wheel: 12 m of open frame with one work lamp."""
    lattice(m, 4.3, 12.9, bays=3, chord=0.55, web=0.3, seed=3)
    m.beam("steel_dark", (-4.3, 0, 0), (4.3, 0, 0), 0.3)
    m.sphere("lamp_cool", 0.55, (-4.7, 0, 0), seg=10, rings=6)


lattice(KIT.add("pw_spoke_12", Mesh()), 1.9, 12, seed=1)
lattice(KIT.add("pw_spoke_dark_12", Mesh()), 1.9, 12, mat="steel_dark", seed=2)


@piece()
def pw_mast(m):
    """Whip mast with a red lamp, 9 m."""
    m.cyl("steel_dark", 0.35, 0.6, seg=8)
    m.rod("steel", (0, 0.5, 0), (0, 9, 0), 0.09, seg=6)
    m.sphere("lamp_red", 0.32, (0, 9.1, 0), seg=10, rings=6)


@piece()
def pw_wreck_wedge(m):
    """Grey faceted fighter hull, stripped, 22 m. Lies along Z with the nose at -Z."""
    out = [(-0.9, -11), (0.9, -11), (2.6, -2), (7.5, 6), (7.5, 9), (2.4, 10), (-2.4, 10), (-7.5, 9), (-7.5, 6), (-2.6, -2)]
    m.prism(PAINT, out, 0.7, (0, -0.35, 0), color=paint("#6F7274"))
    m.prism(PAINT, [(x * 0.62, z * 0.85) for x, z in out], 1.0, (0, 0.35, 0), color=paint("#8C8E90"))
    m.prism(PAINT, [(x * 0.3, z * 0.6 + 1) for x, z in out], 0.8, (0, 1.3, 0), color=paint("#7C8084"))
    m.box("glass_dark", (1.1, 0.5, 3), (0, 1.75, -5.2), rx(8), bevel=0.15)
    for x in (-1.5, -0.5, 0.5, 1.5):
        m.lathe("steel_dark", [(0.42, 0), (0.6, 1.3), (0.5, 1.3), (0.3, 0.3)], (x, 0.5, 9.4), rx(90), seg=12)
    for s in (-1, 1):
        m.box(PAINT, (0.18, 2.6, 3), (s * 4.2, 1.6, 7.6), rz(-24 * s), color=paint("#2F3133"))
        m.box("steel_dark", (1.6, 0.06, 2.0), (s * 3.1, 0.4, 4), bevel=0)  # panels already sold
    m.collide((6, 2.6, 21), (0, 0.8, 0)).collide((15, 1.2, 4), (0, 0, 7))


@piece()
def pw_wreck_shuttle(m):
    """White round-nosed hull with its side open and ribs showing, 16 m along Z."""
    for i in range(6):
        z = -4 + 2.2 * i
        m.lathe("steel", [(1.95, -0.08), (2.15, -0.08), (2.15, 0.08), (1.95, 0.08)], (0, 0, z), rx(90), seg=16)
    g = np.random.default_rng(8)
    for i in range(5):
        for k in range(16):
            if (k in (0, 1, 2, 3) and i > 1) or g.random() < 0.12:
                continue
            q = rz(22.5 * k + 11.25)
            m.box(PAINT, (0.08, 0.82, 2.1), q @ np.array([2.1, 0, -2.9 + 2.2 * i]), q, bevel=0, color=paint("#1F4A38" if k in (4, 11) else "#E4DDD2", 0.8 + 0.2 * g.random()))
    m.lathe(PAINT, [(2.12, 0), (1.95, 1.3), (1.4, 2.6), (0.6, 3.4), (0, 3.6)], (0, 0, -4), rx(-90), seg=16, color=paint("#E4DDD2"))
    m.box("steel_dark", (3.4, 0.12, 11), (0, -0.9, 1.5), bevel=0)
    m.box(PAINT, (0.2, 3, 2.6), (0, 3.3, 6.2), rx(-18), color=paint("#1F4A38"))
    m.collide((4, 4, 15), (0, 0, 0))


@piece()
def pw_box_home(m):
    """Freight box turned into a room, 6 x 2.6 x 2.6 m, lit at one end (+X)."""
    m.box(PAINT, (6, 2.6, 2.6), (0, 1.3, 0), bevel=0.05, solid=True)
    for i in range(14):
        for s in (-1, 1):
            m.box(PAINT, (0.2, 2.2, 0.07), (-2.75 + 0.42 * i, 1.3, s * 1.32), bevel=0)
    for y in (0.08, 2.52):
        for s in (-1, 1):
            m.box("steel_dark", (6.06, 0.16, 0.12), (0, y, s * 1.3), bevel=0)
    for z in (-0.65, 0.65):
        m.box("steel_dark", (0.04, 1.0, 0.9), (3.02, 1.5, z), bevel=0)
        m.box("window_warm", (0.03, 0.8, 0.7), (3.05, 1.5, z), bevel=0)


# ---------------------------------------------------------------- deck
def deck(m, seed):
    """4 m of flight deck: somebody's belly plate, patched. Surface at y=0."""
    g = np.random.default_rng(seed)
    m.box("steel_dark", (4, 0.3, 4), (0, -0.19, 0), skip="-x+x-z+z", color=0.7)
    xs = [-2, float(g.uniform(-0.9, 0.9)), 2]
    zs = [-2, float(g.uniform(-1.2, -0.2)), float(g.uniform(0.4, 1.3)), 2]
    for i in range(2):
        for j in range(3):
            c = [DARK, "#6F7274", "#55564F", GREY, ORANGE, "#6B655E", OCHRE][min(int(g.exponential(1.6)), 6)]
            m.slab(PAINT, xs[i] + 0.012, xs[i + 1] - 0.012, -0.04, 0, zs[j] + 0.012, zs[j + 1] - 0.012, bevel=0.006, color=paint(c, 0.6 + 0.3 * g.random()))
            for x in (xs[i] + 0.1, xs[i + 1] - 0.1):
                for z in (zs[j] + 0.1, zs[j + 1] - 0.1):
                    m.box("steel", (0.05, 0.006, 0.05), (x, 0.003, z), bevel=0)
    m.collide((4, 0.3, 4), (0, -0.15, 0))


for _i in range(4):
    deck(KIT.add(f"pw_deck_{'abcd'[_i]}", Mesh()), 80 + _i)


@piece(far=250)
def pw_deck_lamp(m):
    """Low lamp for the edge of a deck."""
    m.box("steel_dark", (0.3, 0.16, 0.3), (0, 0.08, 0))
    m.sphere("lamp_amber", 0.11, (0, 0.18, 0), seg=10, rings=5, half=True)


@piece()
def pw_crane(m):
    """Deck crane: lattice jib reaching 11 m along +Z from the foot, with a claw."""
    m.cyl("steel_dark", 1.1, 0.5, seg=16)
    m.cyl("yellow", 0.75, 2.2, (0, 0.5, 0), seg=14)
    m.box(PAINT, (1.7, 1.8, 1.9), (0, 3.5, -0.4), bevel=0.08, color=paint(ORANGE))
    m.box("glass_dark", (1.3, 0.9, 0.06), (0, 3.8, 0.56), bevel=0)
    m.box("steel_dark", (1.5, 1.2, 1.2), (0, 3.4, -1.9), bevel=0.1)
    a, b = np.array([0, 4.3, 0.4]), np.array([0, 10.5, 11.0])
    d = (b - a) / 9
    for x in (-0.45, 0.45):
        for y in (0, 0.9):
            m.beam("rust", a + [x, y, 0], b + [x * 0.6, y * 0.6, 0], 0.13)
        for i in range(9):
            m.beam("yellow", a + d * i + [x, 0, 0], a + d * (i + 1) + [x, 0.88, 0], 0.07)
            m.beam("yellow", a + d * i + [x, 0.88, 0], a + d * i + [-x, 0, 0], 0.06)
    for x in (-0.12, 0.12):
        m.rod("black", b + [x, 0, 0], (x, 6.4, 11), 0.025, seg=5)
    m.cyl("red", 0.32, 0.5, (0, 5.9, 11), seg=12)
    for i in range(5):
        q = ry(72 * i)
        pts = [(0.25, 6.0), (0.75, 5.7), (0.9, 5.2), (0.7, 4.7), (0.25, 4.45)]
        for (r0, y0), (r1, y1) in zip(pts, pts[1:]):
            m.beam("rust", q @ np.array([r0, y0, 0]) + [0, 0, 11], q @ np.array([r1, y1, 0]) + [0, 0, 11], 0.24, 0.14)
    m.collide((2.0, 4.6, 2.4), (0, 2.3, -0.5))


@piece(far=160)
def pw_fuel_pump(m):
    """Two mismatched tanks, a hand pump and a coiled hose. Used from +Z."""
    for x, h, c in ((-0.75, 2.5, CREAM), (0.65, 2.0, ORANGE)):
        m.cyl(PAINT, 0.6, h, (x, 0.15, -0.4), seg=16, bevel=0.2, color=paint(c))
        for y in (0.6, h - 0.35):
            m.lathe("steel_dark", [(0.6, -0.05), (0.64, -0.05), (0.64, 0.05), (0.6, 0.05)], (x, y, -0.4), seg=16)
    m.box("steel_dark", (2.7, 0.15, 1.5), (0, 0.075, -0.2), bevel=0.02)
    m.box("red", (0.5, 0.9, 0.35), (0, 0.8, 0.4), bevel=0.04)
    m.box("screen_lit", (0.32, 0.18, 0.02), (0, 1.08, 0.58), bevel=0, color=0.6)
    m.rod("steel_bright", (0.27, 0.95, 0.4), (0.55, 1.3, 0.4), 0.02)
    for k in range(4):
        m.lathe("rubber", [(0.27, -0.03), (0.33, 0), (0.27, 0.03)], (0.95, 0.55, 0.42 + 0.06 * k), rx(90), seg=16)
    m.tube("rubber", catenary((0.95, 0.85, 0.5), (0.1, 0.8, 0.6), 0.35), 0.03, seg=6)
    m.collide((2.7, 2.4, 1.5), (0, 1.2, -0.2))


def heap(m, seed, r=2.2, h=1.7, n=46, core=1.0):
    """Scrap pile."""
    g = np.random.default_rng(seed)
    m.lathe("rust", [(r * core, 0), (r * 0.7 * core, h * 0.4 * core), (r * 0.3 * core, h * 0.75 * core), (0, h * 0.85 * core)], seg=9, color=0.5)
    for _ in range(n):
        d = r * math.sqrt(g.random())
        a, y = g.random() * 360, h * 0.9 * (1 - d / r) + 0.08
        q = ry(a) @ rx(g.uniform(-50, 50)) @ rz(g.uniform(-50, 50))
        at = ry(a) @ np.array([d, y, 0])
        u = g.random()
        if u < 0.55:
            m.box(PAINT, (g.uniform(0.4, 1.3), 0.04, g.uniform(0.3, 0.9)), at, q, bevel=0, color=pick(g, int(g.integers(6))))
        elif u < 0.75:
            m.rod(["steel", "rust", "yellow"][g.integers(3)], at - q[:, 0] * 0.6, at + q[:, 0] * 0.6, 0.04, seg=6, caps=True)
        elif u < 0.88:
            m.lathe("steel_dark", [(0.36, -0.05), (0.44, -0.05), (0.44, 0.05), (0.36, 0.05)], at, q, seg=12)
        else:
            m.box(["steel_dark", "steel", "rust"][g.integers(3)], g.uniform(0.2, 0.55, 3), at, q, bevel=0.02)
    m.collide((r * 1.5, h * 0.8, r * 1.5), (0, h * 0.4, 0))


heap(KIT.add("pw_heap_a", Mesh(), 200), 1)
heap(KIT.add("pw_heap_b", Mesh(), 200), 2, 1.5, 1.1, 30)


@piece(far=500)
def pw_debris(m):
    """A loose cluster of floating plate, about 12 m across. Nothing solid."""
    g = np.random.default_rng(5)
    for _ in range(12):
        q = ry(g.random() * 360) @ rx(g.random() * 360)
        m.box(PAINT, (g.uniform(0.3, 1.1), 0.05, g.uniform(0.3, 0.9)), g.normal(0, 3.2, 3), q, bevel=0, color=pick(g, int(g.integers(6))))


# ---------------------------------------------------------------- donor rooms
# donor: (door width, door height, trim material, trim tint)
DOORS = {
    "harrow": (2.4, 2.9, "yellow", 1.0),
    "ostrell": (1.8, 2.3, PAINT, paint("#6F7274")),
    "reef": (1.6, 2.5, PAINT, paint("#9C5C38")),
    "dray": (1.3, 2.2, PAINT, paint("#1F4A38")),
    "calloway": (1.2, 2.45, "timber_dark", 1.0),
    "volt": (1.1, 2.15, "red", 1.0),
    "patch": (2.0, 2.4, "rust", 1.0),
}
STYLE = {  # panel width, height, material, tint choices
    "harrow": (1.0, 2.0, PAINT, ["#8F8E88", "#827F78", "#8F8E88", "#7A6A58"]),
    "ostrell": (1.333, 1.0, PAINT, ["#6F7666", "#79806F", "#666D5F"]),
    "reef": (0.5, 4.0, PAINT, [BONE, "#C8C1B0"]),
    "dray": (2.0, 1.333, PAINT, ["#E4DDD2", "#DDD6CA"]),
    "calloway": (1.0, 4.0, PAINT, ["#EFE3CD"]),
    "volt": (2.0, 1.0, "black", [1.0, 0.8]),
    "patch": (0.8, 0.8, PAINT, None),
}


def _around(hole, w, h):
    if not hole:
        return [(-w / 2, w / 2, 0, h)]
    a, b = hole
    return [(-w / 2, -a / 2, 0, h), (a / 2, w / 2, 0, h), (-a / 2, a / 2, b, h)]


def donor_wall(m, donor, w=4.0, h=4.0, door=False, t=0.3):
    """Wall in one maker's manner. `door` is True for that maker's own doorway, or (width, height) to match a leaf from
    another maker on the far side of the frame."""
    dw, dh, trim, tint = DOORS[donor]
    if isinstance(door, tuple):
        dw, dh = door
    parts = _around((dw, dh) if door else None, w, h)
    cw, ch, mat, tints = STYLE[donor]
    g = np.random.default_rng(sum(map(ord, donor)) + 7 * bool(door))

    def strip(mt, y0, y1, z0, z1, x0=-w / 2, x1=w / 2, **k):
        for a, b, c, d in parts:
            a, b, c, d = max(a, x0), min(b, x1), max(c, y0), min(d, y1)
            if b - a > 0.02 and d - c > 0.005:
                m.slab(mt, a, b, c, d, z0, z1, **{"bevel": 0.006, **k})

    for a, b, c, d in parts:
        m.slab("steel_dark", a, b, c, d, -t, -0.05, bevel=0)
        m.collide((b - a, d - c, t), ((a + b) / 2, (c + d) / 2, -t / 2))
    for i in range(round(w / cw)):
        for j in range(max(1, round(h / ch))):
            x, y = -w / 2 + cw * i, ch * j
            col = pick(g, i + j) if tints is None else tints[g.integers(len(tints))]
            col = paint(col, 0.88 + 0.12 * g.random()) if isinstance(col, str) else col
            strip(mat, y + 0.006, y + ch - 0.006, -0.06, 0.018 * g.random() if tints is None else 0, x + 0.006, x + cw - 0.006, color=col, bevel=0.03 if donor == "ostrell" else 0.012)
    if donor == "harrow":
        for i in range(5):
            x = -1.94 + 0.97 * i
            strip("yellow" if i % 4 == 0 else "steel_dark", 0, h, 0, 0.1, x - 0.06, x + 0.06)
        strip("rust", 3.3, 3.42, 0.1, 0.22)
        strip("steel", 3.52, 3.6, 0.1, 0.18)
    elif donor == "ostrell":
        strip("orange", 1.08, 1.13, 0.05, 0.1)
        strip("steel_dark", 0, 0.3, 0, 0.05)
        for x in (-1.7, 1.7):
            strip("black", 2.62, 2.78, 0, 0.012, x - 0.12, x + 0.12)
    elif donor == "reef":
        for i in range(8):
            x = -1.75 + 0.5 * i
            for a, b, c, d in parts:
                if a <= x - 0.05 and x + 0.05 <= b:
                    m.cyl(PAINT, 0.13, d - c, (x, c, -0.03), seg=10, caps=False, color=paint(BONE if i % 2 else "#C2B9A6"))
        strip("lamp_warm", 3.0, 3.03, 0.02, 0.1, color=0.35)
        strip(PAINT, 0, 0.18, 0, 0.12, color=paint("#9C5C38"))
    elif donor == "dray":
        strip(PAINT, 1.02, 1.12, 0, 0.03, color=paint("#1F4A38"))
        strip(PAINT, 0, 0.12, 0, 0.02, color=paint("#6B655E"))
    elif donor == "calloway":
        strip("timber_dark", 0, 1.1, 0, 0.03)
        strip("gold_foil", 1.1, 1.125, 0, 0.04)
        strip("gold_foil", 3.4, 3.412, 0, 0.006)
        strip("timber_dark", 3.86, 4.0, 0, 0.06)
    elif donor == "volt":
        strip("red", 1.2, 1.24, 0, 0.006)
        for i in range(9):
            for j in range(5):
                strip("steel_bright", 0.03 + 0.98 * j, 0.06 + 0.98 * j, 0, 0.008, -1.9 + 0.47 * i, -1.87 + 0.47 * i, bevel=0)
    elif donor == "patch":
        strip("steel_dark", 0, 0.14, 0, 0.03)
    if door:
        for s in (-1, 1):
            m.slab(trim, *sorted((s * dw / 2, s * (dw / 2 + 0.12))), 0, dh + 0.12, -t - 0.02, 0.06, bevel=0.02, color=tint)
        m.slab(trim, -dw / 2, dw / 2, dh, dh + 0.12, -t - 0.02, 0.06, bevel=0.02, color=tint)
    return m


def donor_floor(m, donor, hatch=False):
    if donor == "harrow":
        m.box("steel_dark", (4, 0.2, 4), (0, -0.16, 0), skip="-x+x-z+z", color=0.6)
        g = np.random.default_rng(4)
        m.box("grating", (0.96, 0.02, 4), (0, -0.01, 0), bevel=0)  # drain channel down the middle
        for x in (-1.25, 1.25):
            for z in (-1, 1):
                m.box(PAINT, (1.485, 0.05, 1.985), (x, -0.025, z), bevel=0.008, color=paint("#6E6A62", 0.75 + 0.25 * g.random()))
        for x in (-0.49, 0.49):
            m.box("yellow", (0.03, 0.05, 4), (x, -0.024, 0), bevel=0)
    elif donor == "ostrell":
        for i in range(8):
            m.box(PAINT, (3.98, 0.05, 0.46), (0, -0.025, -1.75 + 0.5 * i), bevel=0.01, color=paint("#55584F"))
        m.box("steel_dark", (4, 0.2, 4), (0, -0.16, 0), skip="-x+x-z+z", color=0.5)
    elif donor == "calloway":
        m.box("timber", (4, 0.3, 4), (0, -0.15, 0), skip="-x+x-z+z-y")
    else:
        c = {"reef": "#A79F8E", "dray": "#7F8A7E", "volt": "#2A2A2B", "patch": "#7A776F"}[donor]
        g = np.random.default_rng(9)
        m.box("steel_dark", (4, 0.2, 4), (0, -0.16, 0), skip="-x+x-z+z", color=0.5)
        for i in range(2):
            for j in range(2):
                m.box(PAINT, (1.985, 0.05, 1.985), (-1 + 2 * i, -0.025, -1 + 2 * j), bevel=0.008,
                      color=paint(c if donor != "patch" or g.random() < 0.5 else [BROWN, SAGE, GREY][g.integers(3)], 0.8 + 0.2 * g.random()))
    m.collide((4.04, 0.3, 4.04), (0, -0.15, 0))


def donor_ceiling(m, donor):
    c = {"harrow": "#5E5C57", "ostrell": "#5F665A", "reef": "#BDB5A4", "dray": "#DDD6CA", "calloway": "#EFE3CD", "volt": "#222223", "patch": "#7C7A72"}[donor]
    m.box(PAINT, (3.98, 0.06, 3.98), (0, 0.03, 0), bevel=0.01, color=paint(c))
    if donor == "harrow":
        for x in (-1.4, 1.1, 1.4):
            m.rod("rust" if x > 0 else "steel", (x, -0.2, -2), (x, -0.2, 2), 0.09, seg=10)
        for z in (-1, 1):
            m.sphere("lamp_warm", 0.13, (0, -0.22, z), seg=10, rings=6)
            for a in range(4):
                m.rod("steel_dark", (0, -0.42, z), ry(90 * a) @ np.array([0.18, -0.02, 0]) + [0, 0, z], 0.012, seg=5)
    elif donor == "ostrell":
        for z in (-1, 1):
            m.box("steel_dark", (0.8, 0.08, 0.8), (0, -0.02, z))
            m.box("lamp_cool", (0.62, 0.02, 0.62), (0, -0.065, z), bevel=0)
    elif donor == "reef":
        for i in range(4):
            z = -1.5 + i
            m.rod(PAINT, (-2, -0.03, z), (2, -0.03, z), 0.13, seg=10, color=paint(BONE))
        m.box("lamp_cool", (3.6, 0.02, 0.05), (0, -0.06, 0), bevel=0, color=0.6)
    elif donor == "dray":
        for x in (-0.8, 0.8):
            m.box("lamp_cool", (0.16, 0.03, 3.4), (x, -0.015, 0), bevel=0)
    elif donor == "calloway":
        m.box("timber_dark", (2.6, 0.05, 2.6), (0, -0.02, 0))
        m.box("lamp_warm", (2.2, 0.02, 2.2), (0, -0.05, 0), bevel=0, color=0.35)
        m.box("timber_dark", (2.0, 0.04, 2.0), (0, -0.07, 0))
    elif donor == "volt":
        m.box("lamp_cool", (0.06, 0.03, 3.8), (0, -0.015, 0), bevel=0)
    else:
        m.box("lamp_warm", (0.2, 0.03, 1.4), (0.5, -0.015, 0.3), ry(14), bevel=0)


for _d in DOORS:
    donor_wall(KIT.add(f"pw_{_d}_wall", Mesh()), _d)
    donor_wall(KIT.add(f"pw_{_d}_wall_door", Mesh()), _d, door=True)
    donor_floor(KIT.add(f"pw_{_d}_floor", Mesh()), _d)
    donor_ceiling(KIT.add(f"pw_{_d}_ceiling", Mesh()), _d)


@piece()
def pw_harrow_floor_hatch(m):
    """Grating floor with a 1.2 m square ladder hole in the middle."""
    for a, b, c, d in ((-2, -0.6, -2, 2), (0.6, 2, -2, 2), (-0.6, 0.6, -2, -0.6), (-0.6, 0.6, 0.6, 2)):
        m.slab("steel_dark", a, b, -0.3, -0.06, c, d, bevel=0, color=0.6)
        m.slab("grating", a, b, -0.02, 0, c, d, bevel=0)
        m.collide((b - a, 0.3, d - c), ((a + b) / 2, -0.15, (c + d) / 2))
    for s in (-1, 1):
        m.slab("yellow", s * 0.6 - 0.04, s * 0.6 + 0.04, -0.3, 0.012, -0.64, 0.64)
        m.slab("yellow", -0.6, 0.6, -0.3, 0.012, s * 0.6 - 0.04, s * 0.6 + 0.04)


def door_leaf(donor):
    """Leaf for that donor's doorway, built on its own origin at floor level. Slide it by its width, or up by its height.
    The calloway leaf hangs from its left edge instead: stand it at x = -0.6 and turn it."""
    m = Mesh()
    w, h, trim, tint = DOORS[donor]
    z = -0.17
    if donor == "harrow":  # ribbed shutter, goes up
        m.box("yellow", (w + 0.04, h + 0.02, 0.07), (0, h / 2, z), bevel=0.01)
        for i in range(9):
            m.box("yellow", (w, 0.12, 0.11), (0, 0.2 + 0.31 * i, z), bevel=0.02, color=0.75)
        for i in range(7):
            m.box("black", (0.16, 0.34, 0.112), (-1.05 + 0.35 * i, 0.22, z), rz(-35), bevel=0)
    elif donor == "ostrell":
        m.box(PAINT, (w + 0.04, h + 0.02, 0.1), (0, h / 2, z), bevel=0.03, color=tint)
        for i in range(6):
            m.box("black", (0.16, 0.16, 0.106), (w / 2 - 0.12, 0.25 + 0.36 * i, z), rz(45), bevel=0)
        m.box(PAINT, (w * 0.6, h * 0.55, 0.13), (-0.15, h * 0.55, z), bevel=0.05, color=paint("#8C8E90"))
        m.box("orange", (0.5, 0.05, 0.17), (-0.15, 1.05, z))
    elif donor == "reef":
        m.box(PAINT, (w + 0.04, h + 0.02, 0.06), (0, h / 2, z), bevel=0.02, color=paint("#4A4744"))
        for i in range(5):
            m.box(PAINT, (w * 0.96, 0.62, 0.05), (0, 0.32 + 0.48 * i, z), rx(-5), bevel=0.02, color=paint(BONE, 0.85 + 0.03 * i))
    elif donor == "dray":
        m.box(PAINT, (w + 0.04, h + 0.02, 0.07), (0, h / 2, z), bevel=0.02, color=paint("#E4DDD2"))
        m.box(PAINT, (w * 0.8, 0.7, 0.09), (0, 0.5, z), bevel=0.03, color=paint("#1F4A38"))
        m.box("glass_dark", (0.5, 0.5, 0.1), (0, 1.62, z), bevel=0.04)
    elif donor == "calloway":
        m.box("timber", (w, h, 0.06), (w / 2, h / 2, z), bevel=0.01)
        for y, k in ((0.62, 0.8), (1.7, 1.05)):
            m.box("timber_dark", (w * 0.72, k, 0.075), (w / 2, y, z), bevel=0.02)
        m.cyl("gold_foil", 0.035, 0.16, (w - 0.12, 1.05, z - 0.08), rx(90), seg=10)
        m.collide((w, h, 0.09), (w / 2, h / 2, z))
        return m
    elif donor == "volt":
        m.box("black", (w + 0.04, h + 0.02, 0.05), (0, h / 2, z), bevel=0.01)
        m.box("plastic_orange", (0.06, 0.4, 0.12), (w / 2 - 0.16, 1.1, z), bevel=0.02)
        m.text("paint_white", "44", 0.42, (0, 1.4, z + 0.026))
        m.text("paint_white", "44", 0.42, (0, 1.4, z - 0.026), ry(180))
    else:  # two halves of two different hatches
        for s, c in ((-1, CREAM), (1, ORANGE)):
            m.box(PAINT, (w / 2 + 0.01, h + 0.02, 0.09), (s * w / 4, h / 2, z), bevel=0.02, color=paint(c))
        m.box("rust", (0.1, h, 0.12), (0, h / 2, z), bevel=0.01)
        for f in (-1, 1):
            m.lathe("steel", [(0.17, -0.02), (0.21, 0), (0.17, 0.02)], (0.5, 1.15, z + 0.1 * f), rx(90), seg=16)
            m.box("steel", (0.36, 0.03, 0.03), (0.5, 1.15, z + 0.1 * f), bevel=0)
    m.collide((w + 0.04, h + 0.02, 0.1), (0, h / 2, z))
    return m


def collar(m, w=2.6, h=3.0, depth=0.44, floor=1.0):
    """Welded frame between two rooms 1 m apart. Passage along Z, centred, w x h inside."""
    for s in (-1, 1):
        m.slab("rust", *sorted((s * w / 2, s * (w / 2 + 0.25))), 0, h + 0.25, -depth / 2, depth / 2, bevel=0.02)
        m.collide((0.25, h + 0.25, depth), (s * (w / 2 + 0.125), (h + 0.25) / 2, 0))
        for i in range(6):
            m.box("steel", (0.05, 0.12, depth * 0.8), (s * (w / 2 - 0.01), 0.3 + i * h / 6, 0), rx(12), bevel=0.02)
    m.slab("rust", -w / 2, w / 2, h, h + 0.25, -depth / 2, depth / 2, bevel=0.02)
    m.collide((w, 0.25, depth), (0, h + 0.125, 0))
    m.slab("steel", -w / 2, w / 2, -0.12, 0.008, -floor / 2, floor / 2, bevel=0.01, color=0.8)
    m.slab("yellow", -w / 2, w / 2, 0.008, 0.012, -0.06, 0.06, bevel=0)
    m.collide((w, 0.3, floor), (0, -0.15, 0))
    return m


collar(KIT.add("pw_collar", Mesh()))
collar(KIT.add("pw_collar_tunnel", Mesh()), 2.4, 2.6, 0.72, 1.3)  # stands 0.65 m from the room's wall face


def tunnel(m, seed, window=True):
    """4 m of walkway along Z, 2.4 x 2.6 m inside, hung in a welded frame."""
    g = np.random.default_rng(seed)
    for i in range(4):
        m.slab(PAINT, -1.2, 1.2, -0.05, 0, -2 + i + 0.008, -1 + i - 0.008, bevel=0.008, color=paint(["#6E6A62", "#5E5C57", "#7A6A58"][g.integers(3)], 0.75 + 0.25 * g.random()))
    m.box("steel_dark", (2.8, 0.18, 4), (0, -0.21, 0), skip="-z+z", color=0.6)
    m.collide((2.8, 0.3, 4.04), (0, -0.15, 0)).collide((2.8, 0.2, 4.04), (0, 2.7, 0))  # a little long, so rows have no seams
    for s in (-1, 1):
        m.collide((0.2, 2.6, 4.04), (s * 1.3, 1.3, 0))
        for i in range(4):
            z = -1.5 + i
            for y0, y1 in ((0, 1.0), (1.0, 1.9), (1.9, 2.6)):
                if window and i in (1, 2) and y0 == 1.0:
                    continue
                c = pick(g, i)
                m.slab(PAINT, *sorted((s * 1.2, s * 1.4)), y0 + 0.01, y1 - 0.01, z - 0.49, z + 0.49, bevel=0.012, color=c)
        if window:
            m.slab("glass", s * 1.3 - 0.01, s * 1.3 + 0.01, 1.0, 1.9, -1, 1, bevel=0)
            for z in (-1, 0, 1):
                m.slab("steel_dark", s * 1.3 - 0.06, s * 1.3 + 0.06, 1.0, 1.9, z - 0.03, z + 0.03, bevel=0)
        m.rod("yellow", (s * 1.12, 0.95, -2), (s * 1.12, 0.95, 2), 0.02, seg=6)
    for i in range(4):
        m.slab(PAINT, -1.4, 1.4, 2.6, 2.74, -2 + i + 0.01, -1 + i - 0.01, bevel=0.01, color=pick(g, 1))
    m.box("lamp_warm", (0.12, 0.04, 1.0), (0.3, 2.58, 0), ry(6), bevel=0)
    for x in (-1.85, 1.85):
        for y in (-0.6, 3.1):
            m.box("yellow", (0.16, 0.16, 4), (x, y, 0), bevel=0, skip="-z+z")
    for z in (-2, 0):
        for x in (-1.85, 1.85):
            m.beam("yellow", (x, -0.6, z), (x, 3.1, z), 0.12)
            m.beam("rust" if z else "yellow", (x, -0.6, z), (x, 3.1, z + 2), 0.09)
        for y in (-0.6, 3.1):
            m.beam("yellow", (-1.85, y, z), (1.85, y, z), 0.12)


tunnel(KIT.add("pw_tunnel_a", Mesh()), 1)
tunnel(KIT.add("pw_tunnel_b", Mesh()), 2)
tunnel(KIT.add("pw_tunnel_blind", Mesh()), 3, window=False)


# ---------------------------------------------------------------- whole rooms, for sites
def room(p, donor, x0, x1, z0, z1, y=0.0, rows=1, doors=None, no_floor=(), no_ceiling=(), ceiling=None, upper=None, skip=()):
    """Line a box with one maker's walls, floor and ceiling. `doors` maps (side, coordinate) to a doorway size."""
    doors = dict(doors or {})
    ends = {"x-": (x0, 90, z0, z1), "x+": (x1, -90, z0, z1), "z-": (z0, 0, x0, x1), "z+": (z1, 180, x0, x1)}
    for side, (c, yaw, a, b) in ends.items():
        for i in range(round((b - a) / 4)):
            t = a + 2 + 4 * i
            for j in range(rows):
                if (side, j) in skip:
                    continue
                at = (c, y + 4 * j, t) if side[0] == "x" else (t, y + 4 * j, c)
                size = doors.pop((side, t), None) if j == 0 else None
                if size:
                    w = donor_wall(Mesh(), donor, door=size)
                    p.own_mesh(f"wall_{len(p.own)}", Mesh().merge(w, at, ry(yaw)))
                else:
                    p.put(f"pw_{upper if j and upper else donor}_wall", at, yaw)
    assert not doors, doors
    for i in range(round((x1 - x0) / 4)):
        for k in range(round((z1 - z0) / 4)):
            c = (x0 + 2 + 4 * i, z0 + 2 + 4 * k)
            if c not in no_floor:
                p.put(f"pw_{donor}_floor", (c[0], y, c[1]))
            if c not in no_ceiling:
                p.put(f"pw_{ceiling or donor}_ceiling", (c[0], y + 4 * rows, c[1]))
                p.collide((4, 0.2, 4), (c[0], y + 4 * rows + 0.1, c[1]))


def leaf(p, name, donor, at, yaw, seconds, up=False):
    w, h = DOORS[donor][:2]
    m, r = door_leaf(donor), ry(yaw)
    at = np.asarray(at, float)
    if donor == "calloway":  # hung on its left edge
        p.moving(name, "door", m, at + r @ np.array([-w / 2, 0, 0]), (0, 0, 0), seconds, yaw, use_at=at, rot_deg=90.0)
    else:
        p.moving(name, "door", m, at, (0, h, 0) if up else tuple(r @ np.array([w + 0.05, 0, 0])), seconds, yaw, use_at=at)


# ---------------------------------------------------------------- props
def _odd_parts(m, g, x0, x1, y, z, n):
    """Loose ship parts along a shelf."""
    for i in range(n):
        x = x0 + (x1 - x0) * (i + 0.5) / n
        s, u = 0.1 + 0.16 * g.random(), g.random()
        if u < 0.4:
            m.box(PAINT, (s * 1.5, s * 1.6, s * 1.4), (x, y + s * 0.8, z), ry(g.uniform(-30, 30)), bevel=0.01, color=pick(g, i))
        elif u < 0.65:
            m.cyl("steel", s * 0.6, s * 1.8, (x, y, z), seg=10, color=0.6 + 0.4 * g.random())
        elif u < 0.85:
            m.cyl("teal" if u < 0.75 else "rust", s * 0.8, 0.1, (x, y, z), seg=12, r2=s * 0.5)
        else:
            m.sphere("gold_foil", s * 0.7, (x, y + s * 0.7, z), seg=10, rings=6)


@piece(far=100)
def pw_stall(m):
    """Shop counter: a wing panel across two drums, with an awning. Used from +Z."""
    g = np.random.default_rng(31)
    for x, c in ((-1.0, "blue_grey"), (1.0, "red")):
        m.cyl(c, 0.3, 0.86, (x, 0, 0), seg=14)
    m.prism(PAINT, [(-1.75, -0.42), (1.6, -0.5), (1.8, 0.3), (-1.55, 0.42)], 0.08, (0, 0.86, 0), color=paint(ORANGE))
    _odd_parts(m, g, -1.5, 0.6, 0.94, -0.05, 6)
    m.box("steel_dark", (0.4, 0.3, 0.05), (1.15, 1.12, 0.0), rx(-12))
    m.box("screen_lit", (0.34, 0.24, 0.01), (1.15, 1.123, 0.03), rx(-12), bevel=0, color=0.6)
    for x in (-1.7, 1.7):
        m.rod("steel", (x, 0, -0.6), (x, 2.5, -0.6), 0.03)
    m.sheet("cloth", lambda u, v: (-1.8 + 3.6 * u, 2.5 - 0.35 * v - 0.12 * math.sin(math.pi * u) * v, -0.6 + 1.3 * v), 8, 4,
            color=lambda u, v: BLUE if int(u * 8) % 2 else CREAM)
    m.collide((3.5, 0.95, 0.9), (0, 0.475, 0))


@piece(far=100)
def pw_shelf(m):
    """Rack of odd parts, 2.4 m wide."""
    g = np.random.default_rng(32)
    for x in (-1.2, 1.2):
        for z in (-0.25, 0.25):
            m.box("steel_dark", (0.06, 2.3, 0.06), (x, 1.15, z), bevel=0)
    for j in range(4):
        y = 0.15 + 0.62 * j
        m.box("timber" if j % 2 else "steel", (2.4, 0.04, 0.55), (0, y, 0), bevel=0)
        _odd_parts(m, g, -1.1, 1.1, y + 0.02, 0, 7)
    m.collide((2.46, 2.3, 0.6), (0, 1.15, 0))


@piece(far=100)
def pw_job_board(m):
    """Job board: a hatch door with a screen let in and paper slips. Used from +Z."""
    for x in (-0.8, 0.8):
        m.box("rust", (0.08, 2.2, 0.08), (x, 1.1, -0.06), bevel=0)
        m.box("rust", (0.08, 0.06, 0.6), (x, 0.03, 0), bevel=0)
    m.box(PAINT, (1.9, 1.35, 0.08), (0, 1.5, 0), bevel=0.04, color=paint(GREEN))
    m.box("steel_dark", (0.95, 0.72, 0.05), (-0.36, 1.42, 0.04))
    m.box("screen_lit", (0.87, 0.64, 0.01), (-0.36, 1.42, 0.068), bevel=0, color=0.5)
    g = np.random.default_rng(3)
    for i in range(7):
        m.box("linen", (0.17, 0.22, 0.004), (0.36 + 0.21 * (i % 3), 1.15 + 0.27 * (i // 3), 0.045), rz(g.uniform(-9, 9)), bevel=0)
    hand(m, "WORK GOING", 0.17, (0, 1.93, 0.04), seed=2)
    m.collide((1.9, 2.2, 0.3), (0, 1.1, 0))


@piece(far=80)
def pw_bunk(m):
    """Two-high bunk, 2 m along X, open to +Z."""
    for x in (-1.02, 1.02):
        for z in (-0.42, 0.42):
            m.box("timber_dark", (0.07, 2.0, 0.07), (x, 1.0, z))
    for y, c in ((0.45, BLUE), (1.45, ORANGE)):
        m.box("timber", (2.0, 0.1, 0.86), (0, y - 0.05, 0))
        m.box("linen", (1.92, 0.14, 0.8), (0, y + 0.07, 0), bevel=0.05)
        m.box("cloth", (1.25, 0.06, 0.84), (0.3, y + 0.16, 0), bevel=0.03, color=c)
        m.box("linen", (0.36, 0.1, 0.6), (-0.74, y + 0.18, 0), bevel=0.04)
    for i in range(4):
        m.rod("gold_foil", (0.72, 0.3 + 0.36 * i, 0.47), (1.0, 0.3 + 0.36 * i, 0.47), 0.015, seg=6)
    m.collide((2.1, 2.0, 0.92), (0, 1.0, 0))


@piece(far=80)
def pw_table(m):
    """Cable drum table with four odd stools."""
    m.cyl("timber", 0.75, 0.06, (0, 0.7, 0), seg=20)
    m.cyl("timber", 0.6, 0.06, seg=20)
    m.cyl("timber_dark", 0.28, 0.64, (0, 0.06, 0), seg=14)
    for x, z, c in ((0.2, 0.3, "teal"), (-0.35, -0.1, "white"), (0.35, -0.3, "red")):
        m.cyl(c, 0.045, 0.1, (x, 0.76, z), seg=10)
    m.collide((1.3, 0.76, 1.3), (0, 0.38, 0))
    for i, c in enumerate((ORANGE, CREAM, BLUE, GREEN)):
        q = ry(90 * i + 45) @ np.array([1.15, 0, 0])
        m.cyl(PAINT, 0.2, 0.07, q + [0, 0.42, 0], seg=12, color=paint(c))
        m.cyl("steel_dark", 0.05, 0.42, q, seg=8)
        m.collide((0.36, 0.48, 0.36), q + [0, 0.24, 0])


@piece(far=80)
def pw_galley(m):
    """Galley front 3.2 m wide: stove, sink, cupboards, hanging mugs. Faces +Z."""
    m.box(PAINT, (3.2, 0.88, 0.62), (0, 0.44, 0), bevel=0.02, color=paint("#E4DDD2"))
    m.box("steel", (3.24, 0.04, 0.66), (0, 0.9, 0))
    for i in range(4):
        m.box(PAINT, (0.76, 0.7, 0.02), (-1.2 + 0.8 * i, 0.48, 0.315), color=paint("#1F4A38" if i != 2 else ORANGE))
        m.box("red", (0.22, 0.03, 0.03), (-1.2 + 0.8 * i, 0.76, 0.34))
    for x in (-1.15, -0.65):
        m.cyl("black", 0.18, 0.02, (x, 0.92, 0.02), seg=14)
    m.cyl("red", 0.15, 0.2, (-1.15, 0.94, 0.02), seg=14, r2=0.13)
    m.box("steel_dark", (0.5, 0.02, 0.36), (0.75, 0.925, 0.02), bevel=0)
    m.tube("steel_bright", [(0.75, 0.92, -0.22), (0.75, 1.2, -0.22), (0.75, 1.26, -0.1), (0.75, 1.18, 0)], 0.018, seg=6)
    m.box(PAINT, (3.2, 0.6, 0.34), (0, 1.95, -0.14), bevel=0.02, color=paint("#E4DDD2"))
    for i in range(6):
        m.cyl(["teal", "white", "orange"][i % 3], 0.045, 0.09, (-1.3 + 0.24 * i, 1.5, -0.05), seg=10)
    m.box("lamp_warm", (2.6, 0.02, 0.05), (0, 1.64, 0), bevel=0)
    m.collide((3.24, 0.92, 0.66), (0, 0.46, 0)).collide((3.2, 0.6, 0.34), (0, 1.95, -0.14))


@piece(far=100)
def pw_reactor(m):
    """Grown power pod in a rib cage, wired to things it was never meant to run."""
    m.cyl("steel_dark", 1.0, 0.35, seg=20, bevel=0.05)
    m.sphere("lamp_amber", 0.55, (0, 1.45, 0), seg=18, rings=12, squash=1.3, color=0.5)
    for i in range(7):
        q = ry(360 / 7 * i)
        pts = [(0.85, 0.3), (1.0, 0.9), (0.95, 1.6), (0.65, 2.3), (0.2, 2.65)]
        m.tube(PAINT, [q @ np.array([r, y, 0]) for r, y in pts], 0.1, seg=8, color=paint(BONE))
    m.cyl(PAINT, 0.35, 0.3, (0, 2.55, 0), seg=14, color=paint("#9C5C38"))
    for a, c in ((20, "red"), (140, "yellow"), (250, "blue_grey")):
        q = ry(a)
        m.tube(c, [q @ np.array(v, float) for v in ((0.7, 0.3, 0), (1.3, 0.12, 0.2), (1.9, 0.05, 0.1), (2.3, 0.05, 0.4))], 0.05, seg=6)
    m.collide((1.9, 2.8, 1.9), (0, 1.4, 0))


@piece(far=120)
def pw_engine_stand(m):
    """Rocket engine on a yellow cradle, nozzle to +X."""
    for x in (-0.9, 0.7):
        for s in (-1, 1):
            m.beam("yellow", (x, 0, s * 0.75), (x, 0.95, s * 0.35), 0.1)
        m.beam("yellow", (x, 0.12, -0.75), (x, 0.12, 0.75), 0.1)
    m.beam("yellow", (-0.9, 0.12, 0), (0.7, 0.12, 0), 0.1)
    at, r = np.array([-1.3, 1.4, 0]), rz(-90)
    m.lathe("steel", [(0, 0), (0.42, 0), (0.5, 0.2), (0.5, 0.9), (0.32, 1.25), (0.24, 1.45)], at, r, seg=20)
    m.lathe("rust", [(0.24, 1.45), (0.45, 1.8), (0.68, 2.3), (0.8, 2.8)], at, r, seg=24)
    m.lathe("black", [(0.78, 2.8), (0.64, 2.3), (0.4, 1.8), (0, 1.6)], at, r, seg=24)
    for i in range(6):
        q = rx(60 * i)
        m.tube("gold_foil", [at + q @ np.array(v, float) for v in ((0.2, 0.55, 0), (0.7, 0.62, 0), (1.2, 0.5, 0), (1.5, 0.32, 0))], 0.035, seg=6)
    m.collide((2.9, 2.2, 1.6), (0.1, 1.1, 0))


@piece(far=120)
def pw_cage(m):
    """Locked parts cage, 3.4 x 1.2 x 2.2 m."""
    g = np.random.default_rng(12)
    m.box("steel_dark", (3.4, 0.08, 1.2), (0, 0.04, 0))
    for y in (0.75, 1.45):
        m.box("steel", (3.3, 0.04, 1.1), (0, y, 0), bevel=0)
    for y in (0.08, 0.77, 1.47):
        _odd_parts(m, g, -1.5, 1.5, y, 0.1, 6)
        _odd_parts(m, g, -1.5, 1.5, y, -0.25, 5)
    m.box("orange", (3.4, 0.06, 1.2), (0, 2.2, 0))
    for z in (-0.58, 0.58):
        for i in range(12):
            m.box("steel", (0.025, 2.1, 0.025), (-1.68 + 3.36 * i / 11, 1.12, z), bevel=0)
    m.box("yellow", (0.16, 0.2, 0.08), (0.2, 1.1, 0.62))
    m.collide((3.4, 2.24, 1.2), (0, 1.12, 0))


@piece(far=80)
def pw_lamps(m):
    """String of odd bulbs, 6 m along X, hung from its ends at y=0."""
    c = catenary((-3, 0, 0), (3, 0, 0), 0.5, 18)
    m.tube("black", c, 0.012, seg=5, caps=False)
    for i in range(1, 18, 2):
        m.sphere(["lamp_warm", "lamp_amber", "lamp_warm", "lamp_red"][i // 2 % 4], 0.06, c[i] - [0, 0.08, 0], seg=8, rings=5, color=0.7)


@piece(far=120)
def pw_console(m):
    """Control desk from three cockpits, 3 m wide. Used from +Z, looking out over the top to -Z."""
    m.box(PAINT, (3, 0.75, 0.6), (0, 0.375, 0), bevel=0.04, color=paint(GREY))
    m.box("steel_dark", (3.04, 0.05, 0.75), (0, 0.8, 0.03), rx(10))
    for x, w, c in ((-1.05, 0.7, "#D5E9EA"), (-0.1, 0.9, "#FFA640"), (0.95, 0.75, "#6BE08E")):
        m.box("steel_dark", (w + 0.08, 0.4, 0.05), (x, 1.05, -0.2), rx(-18))
        m.box("screen_lit", (w, 0.32, 0.01), (x, 1.055, -0.17), rx(-18), bevel=0, color=paint(c, 0.5))
    g = np.random.default_rng(6)
    for i in range(26):
        m.cyl(["red", "yellow", "white", "teal"][g.integers(4)], 0.018, 0.03, (g.uniform(-1.4, 1.4), 0.81, g.uniform(0.1, 0.3)), seg=8)
    m.collide((3.04, 1.2, 0.75), (0, 0.6, 0))


def stairs_for(rise, run, width=1.1):
    """The station kit's stair as a new mesh."""
    return stairs(Mesh(), rise, run, width)


def ladder(m, h):
    """Rungs 0.5 m wide climbing from the origin, facing +Z, wall side at -Z."""
    for x in (-0.25, 0.25):
        m.rod("yellow", (x, 0, 0), (x, h, 0), 0.025, seg=8)
    for i in range(int(h / 0.3)):
        m.rod("steel_bright", (-0.25, 0.2 + 0.3 * i, 0), (0.25, 0.2 + 0.3 * i, 0), 0.016, seg=6)
    return m
