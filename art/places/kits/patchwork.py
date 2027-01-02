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

from ..kit.fewer import fewer
from ..kit.materials import linear
from ..kit.mesh import I3, SANS, Mesh, _layout, _rgb, align_y, catenary, rx, ry, rz
from . import props_patchwork as sv
from .props_patchwork import pp
from .props_patchwork import INK
from .station import stairs

KIT = sv.LeanKit("patchwork")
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


def hand(m, s, size, at=(0, 0, 0), rot=I3, color=CREAM, seed=1, depth=0.006, track=0.11):
    """Hand-painted lettering: every letter a little off."""
    g = np.random.default_rng(seed)
    adv = [_layout(c, SANS, 0)[1] / 700 * size if c != " " else size * 0.35 for c in s]
    x = -(sum(adv) + track * size * (len(s) - 1)) / 2
    for c, a in zip(s, adv):
        if c != " ":
            k = size * (0.92 + 0.16 * g.random())
            r = rot @ rz(float(np.clip(g.normal(0, 3), -4, 4)))
            m.text(PAINT, c, k, np.asarray(at, float) + rot @ np.array([x + a / 2, g.normal(0, 0.03) * size, 0]), r, depth, color=paint(color))
        x += a + track * size
    return m


def sign(m, at, rot, size, text, h, color, ink=CREAM, back=0.04, seed=1):
    """Painted board: `at` is the middle of its face, `back` how far behind the face the wall is. Bolted, on spacers if it stands off."""
    at, (w, t) = np.asarray(at, float), size
    r = np.asarray(rot, float)
    m.box(PAINT, (w, t, 0.03), at - r @ np.array([0, 0, 0.015]), r, bevel=0.004, color=paint(color))
    for x in (-1, 1):
        for y in (-1, 1):
            c = np.array([x * (w / 2 - 0.05), y * (t / 2 - 0.05), 0])
            sv.bolt(m, at + r @ c, r @ rx(90), 0.013)
            if back > 0.032:
                m.rod("steel_dark", at + r @ (c - [0, 0, 0.03]), at + r @ (c - [0, 0, back + 0.01]), 0.016, seg=10, caps=False)
    hand(m, text, h, at + r @ np.array([0, -0.47 * h, 0]), r, color=ink, seed=seed)
    return m


# ---------------------------------------------------------------- hulls
def _hit(cuts, p):
    return any(((p > lo) & (p < hi)).all(1).any() for lo, hi in cuts)


def _rim(a, b, edge=0.07, step=0.4):
    """Where the rivets sit round a sheet of a by b metres."""
    u, v = (np.linspace(edge - k / 2, k / 2 - edge, max(2, round(k / step) + 1)) for k in (a, b))
    return [(x, s * (b / 2 - edge)) for x in u for s in (-1, 1)] + [(s * (a / 2 - edge), y) for y in v[1:-1] for s in (-1, 1)]


def hull(m, r, z0, z1, seed, seg=24, cuts=(), at=(0, 0), windows=0.12, ribs=True, solid=True, facets=12, rivets=None):
    """Patched drum along Z. `cuts` are (low, high) boxes where the skin is left out, for tunnels and doors. Sheets whose middle
    lies between the two heights `rivets` show their rivets: give it where somebody can walk up to the skin."""
    g, hue = np.random.default_rng(seed), np.random.default_rng(seed + 900)
    run, tone = 0, None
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
                own = pick(g, zone)
                if run <= 0:  # neighbours came off the same ship: paint changes every few sheets, not at every one
                    run, tone = int(hue.integers(3, 9)), own
                run -= 1
                m.box(PAINT, (t, w - 0.05, l2 - 0.05), q @ np.array([c - 0.06 + t / 2, 0, zc]) + [cx, cy, 0], q, skip="-x", color=tone * (0.9 + 0.18 * hue.random()))
                top = q @ np.array([c - 0.06 + t, 0, zc]) + [cx, cy, 0]
                if rivets and rivets[0] < top[1] < rivets[1]:
                    for a_, b_ in _rim(w - 0.05, l2 - 0.05, step=0.65):
                        m.cyl("steel_satin", 0.014, 0.007, top + q @ np.array([0, a_, b_]), q @ rz(-90), seg=6, color=0.75)
                if g.random() < windows:
                    m.box("steel_dark", (0.12, w * 0.22 + 0.12, 0.72), q @ np.array([c + 0.06, 0, zc]) + [cx, cy, 0], q, skip="-x", bevel=0.012)
                    m.box("window_warm" if g.random() < 0.7 else "glass_dark", (0.05, w * 0.22, 0.6), q @ np.array([c + 0.1, 0, zc]) + [cx, cy, 0], q, skip="-x", bevel=0)
                    m.box("steel_dark", (0.03, w * 0.22, 0.03), q @ np.array([c + 0.12, 0, zc]) + [cx, cy, 0], q, skip="-x", bevel=0)
        z += L
    for _ in range(int((z1 - z0) * r / 14)):  # boxes, vents and tanks somebody bolted on
        a, zz, s = g.random() * 360, z0 + 1 + (z1 - z0 - 2) * g.random(), 0.3 + 0.9 * g.random(3)
        q = rz(a)
        c = q @ np.array([r + s[0] * 0.3, 0, zz]) + [cx, cy, 0]
        if not _hit([(a - 1.2, b + 1.2) for a, b in cuts], c[None]):
            m.box(PAINT, s, c, q, skip="-x", color=pick(g, zone), solid=solid)
    if solid:
        step, wide = 2.0, 360 / facets
        n = int(math.ceil((z1 - z0) / step))
        for i in range(facets):
            a, run = wide * i, None
            q = rz(a + wide / 2)
            for k in range(n + 1):
                lo = z0 + step * k
                ok = k < n and not _hit(cuts, corners(a, a + wide, lo, min(lo + step, z1), r * 0.97))
                if ok and run is None:
                    run = lo
                if not ok and run is not None:
                    hi = min(lo, z1)
                    m.collide((0.5, 2 * r * math.sin(math.radians(wide / 2)) + 0.02, hi - run), q @ np.array([r * 0.955, 0, (run + hi) / 2]) + [cx, cy, 0], q)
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

    m.lathe("steel_dark", [(r * 0.995 * math.cos(t), r * depth * 0.995 * math.sin(t)) for t in (*lat, 1.3)], (*at, z), rx(90 * sign), seg=seg)  # a hand behind the plates, bend for bend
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
    D = r * depth
    sv.solid_round(m, ((r * 0.97, 0, D * 0.36), (r * 0.84, D * 0.36, D * 0.68), (r * 0.58, D * 0.68, D * 0.94)), (*at, z), rx(90 * sign))
    return m


WHEEL_R, WHEEL_TUBE, WHEEL_STEP = 60.0, 7.5, 11.25


for _i in range(4):
    _m = hull(KIT.add(f"pw_wheel_{'abcd'[_i]}", sv.Lean()), WHEEL_TUBE, -6.65, 6.65, 60 + _i, seg=20, windows=0.09, ribs=_i % 2 == 0, solid=False)
    for _e in (-1, 1):
        _m.lathe(["yellow", "black", "steel", "black"][_i], [(7.2, -0.3), (7.95, -0.3), (7.95, 0.3), (7.2, 0.3)], (0, 0, _e * 5.95), rx(90), seg=20)
    _m.collide((11.2, 11.2, 12.4), (0, 0, 0)).collide((15, 6, 12.4), (0, 0, 0)).collide((6, 15, 12.4), (0, 0, 0))
for _s, _n in ((-1, "pw_wheel_end_a"), (1, "pw_wheel_end_b")):
    dome(KIT.add(_n, sv.Lean()), WHEEL_TUBE, 0, _s, 70 + _s, seg=20, depth=0.3)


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
            m.beam(odd(), p(-half, half + web * 0.44, z), p(half, half + web * 0.44, z + d), web * 0.8, web * 0.76)
            m.beam(odd(), p(half, half - web * 0.44, z), p(-half, half - web * 0.44, z + d), web * 0.8, web * 0.76)
    if solid:
        m.collide((2 * half + chord, 2 * half + chord, length), (0, 0, 0))
    return m


@piece()
def pw_wheel_lattice(m):
    """The missing part of the wheel: 12 m of open frame with one work lamp."""
    lattice(m, 4.3, 12.9, bays=3, chord=0.55, web=0.3, seed=3)
    m.beam("steel_dark", (-4.3, 0, 0), (4.3, 0, 0), 0.3)
    m.sphere("lamp_cool", 0.55, (-4.7, 0, 0), seg=10, rings=6)


lattice(KIT.add("pw_spoke_12", sv.Lean()), 1.9, 12, seed=1)
lattice(KIT.add("pw_spoke_dark_12", sv.Lean()), 1.9, 12, mat="steel_dark", seed=2)


@piece()
def pw_mast(m):
    """Whip mast with a red lamp, 9 m."""
    m.box("steel_dark", (0.8, 0.05, 0.8), (0, 0.025, 0), bevel=0.006)
    m.cyl("steel_dark", 0.2, 0.6, (0, 0.05, 0), seg=20, bevel=0.02)
    for a in range(4):
        q = ry(90 * a)
        m.prism("steel_dark", [(0.19, 0), (0.37, 0), (0.19, 0.42)], 0.016, q @ np.array([0, 0.05, 0.008]), q @ np.column_stack([(1, 0, 0), (0, 0, -1), (0, 1, 0)]).astype(float))
        sv.bolt(m, ry(90 * a + 45) @ np.array([0.46, 0.05, 0]), r=0.022)
    m.cyl("steel", 0.085, 3.4, (0, 0.6, 0), seg=16)
    m.cyl("steel", 0.06, 5.2, (0, 3.9, 0), seg=14)
    for y in (3.95, 6.6):
        m.lathe("steel_dark", [(0.06, -0.08), (0.1, -0.08), (0.1, 0.06), (0.06, 0.09)], (0, y, 0), seg=16)
    m.tube("rubber", [(0.2, 0.3, 0), (0.13, 0.62, 0), (0.1, 0.8, 0), (0.1, 3.8, 0), (0.075, 4.1, 0), (0.075, 8.9, 0)], 0.014, 6)
    m.lathe("steel_dark", [(0.06, 8.95), (0.17, 8.98), (0.17, 9.03), (0.1, 9.05)], seg=20)
    m.sphere("lamp_red", 0.16, (0, 9.16, 0), seg=18, rings=10)
    m.collide((0.4, 9, 0.4), (0, 4.5, 0))


@piece()
def pw_wreck_wedge(m):
    """Grey faceted fighter hull, stripped, 22 m. Lies along Z with the nose at -Z."""
    out = [(-0.9, -11), (0.9, -11), (2.6, -2), (7.5, 6), (7.5, 9), (2.4, 10), (-2.4, 10), (-7.5, 9), (-7.5, 6), (-2.6, -2)]
    A = np.array(out, float)

    def tier(k0, y0, k1, y1, col, cap=True):
        """Sloping skin between two sizes of the outline, in panels."""
        P0, P1 = [np.column_stack([A[:, 0] * k[0], np.full(10, y), A[:, 1] * k[1] + k[2]]) for k, y in ((k0, y0), (k1, y1))]
        g = np.random.default_rng(int(y0 * 10) + 50)
        for i in range(10):
            j = (i + 1) % 10
            n = max(1, round(np.linalg.norm(P0[j] - P0[i]) / 1.6))
            for c in range(n):
                f = lambda P, t: P[i] + (P[j] - P[i]) * t
                e = 0.006
                q = np.array([f(P0, c / n + e), f(P0, (c + 1) / n - e), f(P1, (c + 1) / n - e), f(P1, c / n + e)])
                nn = np.cross(q[1] - q[0], q[3] - q[0])
                nn /= np.linalg.norm(nn)
                mid = q.mean(0)
                if nn @ (mid * [1, 0, 1] + [0, 0, -1]) + 3 * nn[1] * np.sign(y1 - y0) < 0:
                    nn = -nn
                m.add(PAINT, q, np.tile(nn, (4, 1)), [(0, 0), (1, 0), (1, 1), (0, 1)], [(0, 1, 2), (0, 2, 3)], paint(col, 0.82 + 0.18 * g.random()))
                # lining, so the joints are not slits
                q = np.array([f(P0, c / n), f(P0, (c + 1) / n), f(P1, (c + 1) / n), f(P1, c / n)]) - nn * 0.012
                m.add("steel_dark", q, np.tile(nn, (4, 1)), [(0, 0), (1, 0), (1, 1), (0, 1)], [(0, 1, 2), (0, 2, 3)])
        if cap:
            m.prism(PAINT, [(x * k1[0], z * k1[1] + k1[2]) for x, z in out], 0.0, (0, y1, 0), bottom=False, color=paint(col))
    m.prism("steel_dark", [(x * 0.985, z * 0.99) for x, z in out], 0.09, (0, -0.075, 0), color=0.7)
    tier((0.8, 0.94, 0), -0.62, (1, 1, 0), -0.06, "#6F7274", cap=False)
    m.prism(PAINT, [(x * 0.8, z * 0.94) for x, z in out], 0.02, (0, -0.64, 0), color=paint("#5E6163"))
    tier((1, 1, 0), 0.0, (0.72, 0.88, 0), 0.62, "#7C8084")
    tier((0.62, 0.84, 0), 0.62, (0.4, 0.68, 0.4), 1.34, "#8C8E90")
    tier((0.34, 0.62, 0.8), 1.34, (0.2, 0.48, 1.0), 2.02, "#7C8084")
    # cockpit: frame, dark glass, one pane gone
    q = rx(9)
    m.box("steel_dark", (1.22, 0.1, 3.2), (0, 1.36, -5.4), q, bevel=0.02)
    for s in (-1, 1):
        for k in range(3):
            if (s, k) == (1, 1):
                continue
            m.box("glass_dark", (0.03, 0.62, 0.92), np.array([0, 1.36, -5.4]) + q @ np.array([s * 0.42, 0.28, -0.98 + 0.98 * k]), q @ rz(34 * s), bevel=0)
    for k in range(4):
        for s in (-1, 1):
            c = np.array([0, 1.36, -5.4])
            m.beam("steel_dark", c + q @ np.array([s * 0.6, 0.03, -1.47 + 0.98 * k]), c + q @ np.array([s * 0.24, 0.55, -1.47 + 0.98 * k]), 0.05)
        m.beam("steel_dark", c + q @ np.array([-0.24, 0.55, -1.47 + 0.98 * k]), c + q @ np.array([0.24, 0.55, -1.47 + 0.98 * k]), 0.05)
    for s in (-1, 1):
        m.beam("steel_dark", (0, 1.36, -5.4) + q @ np.array([s * 0.24, 0.55, -1.5]), (0, 1.36, -5.4) + q @ np.array([s * 0.24, 0.55, 1.5]), 0.05)
    m.box("glass_dark", (0.46, 0.02, 2.9), (0, 1.36, -5.4) + q @ np.array([0, 0.55, 0]), q, bevel=0)
    for x in (-1.5, -0.5, 0.5, 1.5):
        m.lathe("steel_dark", [(0.42, 0), (0.5, 0.5), (0.6, 1.3), (0.56, 1.3), (0.45, 0.5), (0.0, 0.2)], (x, 0.5, 9.2), rx(90), seg=28)
    m.box("steel_dark", (4.4, 1.05, 0.3), (0, 0.5, 9.15), bevel=0.02)
    for s in (-1, 1):
        m.box(PAINT, (0.18, 2.6, 3), (s * 4.0, 1.72, 7.4), rz(-24 * s), bevel=0.04, color=paint("#2F3133"))
        m.box("steel_dark", (0.5, 0.2, 3.1), (s * 3.55, 0.68, 7.4), bevel=0.02)
        # bays where panels have been sold: ribs, a pipe, a cut cable bundle strapped down
        m.box("black", (1.6, 0.012, 2.0), (s * 3.0, 0.632, 4), bevel=0)
        for k in range(5):
            m.box("steel_dark", (1.6, 0.07, 0.05), (s * 3.0, 0.66, 3.05 + 0.475 * k), bevel=0)
        m.rod("steel_satin", (s * 2.6, 0.69, 3.05), (s * 2.6, 0.69, 4.95), 0.03, seg=10, caps=True)
        m.rod("rust", (s * 3.3, 0.69, 3.05), (s * 3.3, 0.69, 4.95), 0.045, seg=10, caps=True)
        # landing skids it rests on
        m.box("steel_dark", (0.3, 0.09, 3.0), (s * 3.0, -0.855, 5.5), bevel=0.02)
        for z in (4.6, 6.4):
            m.beam("steel", (s * 3.0, -0.85, z), (s * 2.7, -0.55, z), 0.12)
    m.box("steel_dark", (0.3, 0.09, 1.6), (0, -0.855, -6.5), bevel=0.02)
    m.beam("steel", (0, -0.85, -6.5), (0, -0.55, -6.5), 0.14)
    right = [(-11, 0.9), (-2, 2.6), (6, 7.5), (9, 7.5), (10, 2.4)]
    for y0, y1, a, b, o in ((-0.9, -0.06, 0.92, 0.98, 0), (-0.06, 0.62, 0.87, 0.94, 0), (0.62, 1.34, 0.53, 0.77, 0.2), (1.34, 2.02, 0.28, 0.56, 0.9)):
        cut = [-11, -8, -5, -2, *np.arange(-1.2, 6, 0.8), 6, 9, 9.5, 10] if y0 < 0.6 else [-11, -8, -5, -2, 0, 2, 4, 6, 9, 10]
        for z0, z1 in zip(cut, cut[1:]):
            w = np.interp((z0 + z1) / 2, *zip(*right))
            m.collide((2 * w * a, y1 - y0, (z1 - z0) * b), (0, (y0 + y1) / 2, (z0 + z1) / 2 * b + o))
    m.collide((1.0, 0.6, 3.0), (0, 1.62, -5.4), rx(9)).collide((4.4, 1.05, 1.2), (0, 0.5, 9.9))
    for s in (-1, 1):
        m.collide((0.18, 2.6, 3), (s * 4.0, 1.72, 7.4), rz(-24 * s))


@piece()
def pw_wreck_shuttle(m):
    """White round-nosed hull with its side open and ribs showing, 16 m along Z. Its belly is at y = -2.18; it needs a cradle."""
    circ = lambda r, a, b, n: [(r * math.cos(t), r * math.sin(t)) for t in np.radians(np.linspace(a, b, n))]
    for i in range(6):
        z = -4 + 2.2 * i
        m.lathe("steel", [(1.9, -0.05), (2.07, -0.05), (2.07, 0.05), (1.9, 0.05), (1.9, -0.05)], (0, 0, z), rx(90), seg=48, crease=60)
    g = np.random.default_rng(8)
    n = 16
    for i in range(5):
        for k in range(n):
            if (k in (0, 1, 2, 3) and i > 1) or (g.random() < 0.1 and k not in (11, 12)):
                continue
            a = 22.5 * k
            col = paint("#1F4A38" if k in (4, 11) else "#E4DDD2", 0.8 + 0.2 * g.random())
            z0, z1 = -4 + 2.2 * i + 0.012, -4 + 2.2 * (i + 1) - 0.012
            skin = lambda r: (lambda u, v: (r * math.cos(math.radians(a + 0.35 + 21.8 * u)), r * math.sin(math.radians(a + 0.35 + 21.8 * u)), z0 + (z1 - z0) * v))
            m.sheet(PAINT, skin(2.13), 3, 1, color=col, both=False)
            inner = skin(2.075)
            m.sheet("steel_dark", lambda u, v: inner(1 - u, v), 3, 1, both=False)
            ring = circ(2.13, a + 0.35, a + 22.15, 4) + circ(2.075, a + 22.15, a + 0.35, 4)
            for j in range(8):  # cut edges
                p, q = ring[j], ring[(j + 1) % 8]
                if j in (3, 7):
                    m.add("steel", [(*p, z0), (*q, z0), (*q, z1), (*p, z1)], np.tile(np.append(np.array([-(q[1] - p[1]), q[0] - p[0]]) / -math.dist(p, q), 0), (4, 1)), [(0, 0), (1, 0), (1, 1), (0, 1)], [(0, 1, 2), (0, 2, 3)])
            for zz, d in ((z0, -1), (z1, 1)):
                m.add("steel", [(*p, zz) for p in ring], np.tile((0, 0, d), (8, 1)), ring, [t if d > 0 else t[::-1] for j in range(3) for t in ((j, j + 1, 7 - j - 1), (j, 6 - j, 7 - j))])
    for k in range(4):  # stringers across the open side
        q = rz(22.5 * k + 0.0)
        m.box("steel", (0.08, 0.08, 6.6), q @ np.array([1.98, 0, 3.7]), q, bevel=0)
    m.lathe(PAINT, [(2.13, 0), (2.06, 0.7), (1.9, 1.4), (1.6, 2.1), (1.2, 2.75), (0.75, 3.2), (0.3, 3.5), (0, 3.56)], (0, 0, -4), rx(-90), seg=48, color=paint("#E4DDD2"), crease=60)
    m.cyl("steel_dark", 1.92, 0.04, (0, 0, -4.02), rx(-90), seg=48)
    for a in (-34, 0, 34):  # cockpit panes
        q = rz(-a)
        m.box("steel_dark", (0.98, 0.07, 0.78), q @ np.array([0, 1.73, -5.75]), q @ rx(-23), bevel=0.02)
        m.box("glass_dark", (0.86, 0.09, 0.66), q @ np.array([0, 1.73, -5.75]), q @ rx(-23), bevel=0.02)
    m.box("steel_dark", (3.3, 0.06, 11), (0, -0.96, 1.5), bevel=0)
    for i in range(6):
        m.box("steel", (3.3, 0.14, 0.08), (0, -1.05, -4 + 2.2 * i), bevel=0)
        for x in (-1, 1):
            m.box("steel", (0.06, 0.9, 0.06), (x, -1.5, -4 + 2.2 * i), bevel=0)
    for z in (-2.4, -1.2):  # two seats left in it
        for x in (-0.75, 0.75):
            m.box("leather", (0.5, 0.12, 0.5), (x, -0.5, z), bevel=0.03)
            m.box("leather", (0.5, 0.7, 0.1), (x, -0.12, z + 0.25), rx(8), bevel=0.03)
            m.box("steel_dark", (0.3, 0.4, 0.4), (x, -0.75, z), bevel=0.01)
    # tail: bulkhead, fin on its spar, three engine bells
    m.cyl("steel_dark", 1.98, 0.08, (0, 0, 7.03), rx(90), seg=48)
    m.prism(PAINT, [(4.2, -2.0), (7.0, -2.0), (7.9, -5.0), (6.6, -5.05)], 0.16, (-0.08, 0, 0), np.column_stack([(0, 0, 1), (1, 0, 0), (0, -1, 0)]).astype(float), color=paint("#1F4A38"))
    m.box("steel_dark", (0.3, 0.14, 2.7), (0, 2.12, 5.6), bevel=0.02)
    for x, y in ((0, 0.75), (-0.8, -0.6), (0.8, -0.6)):
        m.lathe("steel_dark", [(0.2, 0), (0.24, 0.2), (0.4, 0.5), (0.56, 0.86), (0.53, 0.86), (0.37, 0.5), (0.18, 0.22), (0, 0.2)], (x, y, 7.08), rx(90), seg=30)
    sv.solid_round(m, ((1.5, -7.4, -6.2), (2.13, -6.2, 7.1)), (0, 0, 0), rx(90))


def cradle(m, z, low, r=2.17):
    """Saddle under the shuttle's round belly at `z` along it, standing on `low` (below the shuttle's axis)."""
    arc = [(r * math.cos(t), r * math.sin(t)) for t in np.radians(np.linspace(215, 325, 15))]
    m.prism("rust", [(x, -y) for x, y in arc] + [(1.9, -low - 0.12), (-1.9, -low - 0.12)], 0.3, (0, 0, z - 0.15), rx(90))
    m.box("steel_dark", (4.2, 0.12, 0.6), (0, low + 0.06, z), bevel=0.02)
    for x in (-1.6, -0.6, 0.6, 1.6):
        m.box("rust", (0.05, 0.5, 0.5), (x, low + 0.3, z), bevel=0.004)
    m.collide((3.8, -low - 1.2, 0.5), (0, (low - 1.2) / 2, z))


@piece()
def pw_box_home(m):
    """Freight box turned into a room, 6 x 2.6 x 2.6 m: two lit windows and a hatch at the +X end, cargo doors at -X."""
    m.box(PAINT, (5.9, 2.44, 2.46), (0, 1.3, 0), bevel=0, solid=False)
    m.collide((6, 2.6, 2.6), (0, 1.3, 0))
    for s in (-1, 1):  # pressed sides
        for i in range(13):
            m.box(PAINT, (0.24, 2.26, 0.05), (-2.7 + 0.45 * i, 1.3, s * 1.25), bevel=0.012, color=0.94 + 0.06 * (i % 2))
    for i in range(12):
        m.box(PAINT, (0.24, 0.03, 2.4), (-2.6 + 0.47 * i, 2.53, 0), bevel=0.008, color=0.92)
    for y in (0.09, 2.51):
        for s in (-1, 1):
            m.box("steel_dark", (5.7, 0.15, 0.1), (0, y, s * 1.25), bevel=0.008)
        for s in (-1, 1):
            m.box("steel_dark", (0.1, 0.15, 2.4), (s * 2.95, y, 0), bevel=0.008)
    for x in (-1, 1):
        for z in (-1, 1):
            m.box("steel_dark", (0.12, 2.3, 0.12), (x * 2.94, 1.3, z * 1.24), bevel=0.008)
            for y in (0.09, 2.51):
                m.box("steel", (0.18, 0.18, 0.18), (x * 2.92, y, z * 1.22), bevel=0.008, color=0.8)
    for z in (-0.72, 0.72):  # windows with a hood
        m.box("steel_dark", (0.06, 1.0, 0.86), (2.96, 1.5, z), bevel=0.01)
        m.box("window_warm", (0.02, 0.8, 0.66), (2.99, 1.5, z), bevel=0, color=0.8)
        m.box("steel_dark", (0.03, 0.8, 0.03), (3.0, 1.5, z), bevel=0)
        m.box("rust", (0.22, 0.02, 0.92), (3.06, 2.04, z), rz(-14), bevel=0)
    for s in (-1, 1):  # cargo doors, long shut
        m.box(PAINT, (0.05, 2.2, 1.12), (-2.97, 1.3, s * 0.575), bevel=0.01, color=0.9)
        for z in (0.2, 0.9):
            m.rod("steel", (-3.02, 0.2, s * z), (-3.02, 2.4, s * z), 0.022, seg=10)
            for y in (0.3, 1.3, 2.3):
                m.box("steel_dark", (0.05, 0.07, 0.09), (-3.0, y, s * z), bevel=0)
        m.box("steel", (0.02, 0.04, 0.34), (-3.045, 1.1, s * 0.36), bevel=0.003)
        for y in (0.4, 1.0, 1.6, 2.2):
            m.box("steel_dark", (0.04, 0.12, 0.08), (-2.99, y, s * 1.16), bevel=0)
    m.cyl("steel_dark", 0.12, 0.35, (1.2, 2.55, 0.6), seg=18)
    m.lathe("steel_dark", [(0.1, 2.88), (0.2, 2.9), (0.2, 2.93), (0, 3.0)], (1.2, 0, 0.6), seg=18)
    m.box("wall_panel_dark", (0.7, 0.36, 0.6), (-1.0, 2.72, -0.5), bevel=0.02)
    for i in range(6):
        m.box("black", (0.56, 0.02, 0.008), (-1.0, 2.6 + 0.045 * i, -0.198), bevel=0)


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
    deck(KIT.add(f"pw_deck_{'abcd'[_i]}", sv.Lean()), 80 + _i)


@piece(far=250)
def pw_deck_lamp(m):
    """Low lamp for the edge of a deck."""
    m.box("steel_dark", (0.3, 0.02, 0.3), (0, 0.01, 0), bevel=0.004)
    for x in (-0.12, 0.12):
        for z in (-0.12, 0.12):
            m.cyl("steel_clean", 0.012, 0.01, (x, 0.02, z), seg=6)
    m.lathe("steel_dark", [(0.12, 0.02), (0.12, 0.09), (0.105, 0.11), (0, 0.11)], seg=22)
    m.lathe("lamp_amber", [(0.09, 0.1), (0.09, 0.16), (0.06, 0.2), (0, 0.21)], seg=20, crease=80, color=0.7)
    for a in range(4):
        d = ry(90 * a + 45)
        m.tube("steel_dark", [d @ np.array(v, float) for v in ((0.108, 0.1, 0), (0.106, 0.17, 0), (0.07, 0.218, 0), (0, 0.23, 0))], 0.006, 6, caps=False)


@piece()
def pw_crane(m):
    """Deck crane: lattice jib reaching 11 m along +Z from the foot, with a claw."""
    m.cyl("steel_dark", 1.1, 0.5, seg=36, bevel=0.03)
    for a in range(12):
        sv.bolt(m, ry(30 * a) @ np.array([0.95, 0.5, 0]), r=0.035)
    m.cyl("yellow", 0.75, 2.2, (0, 0.5, 0), seg=36)
    m.lathe("steel_dark", [(0.75, 2.5), (0.92, 2.5), (0.92, 2.62), (0.75, 2.62)], seg=36)
    for x in (-0.2, 0.2):
        m.rod("steel_dark", (x, 0.5, -0.86), (x, 2.7, -0.86), 0.018, seg=8)
        for y in (0.7, 1.9):
            m.beam("steel_dark", (x, y, -0.7), (x, y, -0.87), 0.03)
    for i in range(7):
        m.rod("steel_dark", (-0.2, 0.62 + 0.3 * i, -0.86), (0.2, 0.62 + 0.3 * i, -0.86), 0.014, seg=8)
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
        m.rod("black", b + [x, 0, 0], (x, 6.4, 11), 0.025, seg=8)
    m.cyl("red", 0.32, 0.5, (0, 5.9, 11), seg=28, bevel=0.03)
    m.rod("steel_dark", b + [-0.45, 0, 0], b + [0.45, 0, 0], 0.09, seg=18, caps=True)  # sheave the ropes come over
    for i in range(5):
        q = ry(72 * i)
        pts = [(0.25, 6.0), (0.75, 5.7), (0.9, 5.2), (0.7, 4.7), (0.25, 4.45)]
        for (r0, y0), (r1, y1) in zip(pts, pts[1:]):
            m.beam("rust", q @ np.array([r0, y0, 0]) + [0, 0, 11], q @ np.array([r1, y1, 0]) + [0, 0, 11], 0.24, 0.14)
    sv.solid_round(m, ((1.1, 0, 0.5), (0.76, 0.5, 2.6)))
    m.collide((0.46, 2.2, 0.3), (0, 1.6, -0.78)).collide((1.7, 1.8, 1.9), (0, 3.5, -0.4)).collide((1.5, 1.2, 1.2), (0, 3.4, -1.9))


@piece(far=160)
def pw_fuel_pump(m):
    """Two mismatched tanks, a pump and a hung-up hose. Used from +Z."""
    m.box("steel_dark", (2.7, 0.1, 1.5), (0, 0.1, -0.2), bevel=0.01)
    for x in (-1.1, 1.1):
        m.box("steel_dark", (0.14, 0.05, 1.5), (x, 0.025, -0.2), bevel=0)
    m.box("yellow", (2.72, 0.05, 0.012), (0, 0.11, 0.552), bevel=0)
    for x, h, c in ((-0.75, 2.5, CREAM), (0.65, 2.0, ORANGE)):
        m.lathe(PAINT, [(0, 0.3), (0.3, 0.32), (0.5, 0.4), (0.6, 0.55), (0.6, h - 0.25), (0.55, h - 0.12), (0.42, h), (0.2, h + 0.07), (0, h + 0.08)], (x, 0, -0.4), seg=44, color=paint(c), crease=50)
        m.lathe("steel_dark", [(0.44, 0.15), (0.5, 0.15), (0.5, 0.42), (0.44, 0.42)], (x, 0, -0.4), seg=36)  # skirt
        m.cyl("steel_satin", 0.13, 0.05, (x, h + 0.06, -0.4), seg=22, bevel=0.006)
        m.rod("steel_satin", (x, h + 0.1, -0.4), (x, h + 0.16, -0.4), 0.014, seg=8)
        sv.handwheel(m, (x, h + 0.16, -0.4), r=0.075)
        for y in (0.7, h - 0.4):  # straps, bolted to a post behind
            m.lathe("steel_dark", [(0.6, -0.04), (0.613, -0.04), (0.613, 0.04), (0.6, 0.04)], (x, y, -0.4), seg=44)
            for s in (-1, 1):
                m.box("steel_dark", (0.012, 0.08, 0.34), (x + s * 0.1, y, -0.86 + 0.0), bevel=0)
                sv.bolt(m, (x + s * 0.106, y, -0.95), rz(-90 * s), 0.012)
        m.box("steel_dark", (0.1, h - 0.35, 0.1), (x, 0.15 + (h - 0.35) / 2, -0.99 + 0.04), bevel=0.005)
        # sight glass
        for y in (0.75, h - 0.45):
            m.rod("steel_satin", (x - 0.2, y, 0.1), (x - 0.2, y, 0.235), 0.016, seg=10, caps=True)
        m.rod("glass_clear", (x - 0.2, 0.75, 0.215), (x - 0.2, h - 0.45, 0.215), 0.013, seg=12)
        m.rod("plastic", (x - 0.2, 0.76, 0.215), (x - 0.2, 0.75 + (h - 1.2) * 0.65, 0.215), 0.008, seg=8, color=ORANGE)
        # low pipe to the pump
        m.tube("steel_satin", sv.smooth_path([(x, 0.34, -0.1), (x, 0.24, 0.1), (x * 0.55, 0.24, 0.2), (-0.05 + 0.1 * np.sign(x), 0.24, 0.3)], 5), 0.03, 12)
        m.lathe(PAINT, [(0.6, -0.004), (0.606, 0), (0.606, 0.3), (0.6, 0.304)], (x, h * 0.55, -0.4), ry(0), seg=44, color=paint(ORANGE if x < 0 else CREAM))
    # pump cabinet
    m.box("red", (0.52, 1.18, 0.36), (0, 0.74, 0.36), bevel=0.02)
    m.box("steel_dark", (0.46, 0.5, 0.008), (0, 0.46, 0.543), bevel=0.002)
    for i in range(6):
        m.box("black", (0.3, 0.012, 0.008), (0, 0.34 + 0.035 * i, 0.548), bevel=0)
    for x in (-0.2, 0.2):
        for y in (0.24, 0.68):
            m.cyl("steel_clean", 0.008, 0.004, (x, y, 0.547), rx(90), seg=8)
    sv.screen(m, "patch_fuel", (0.32, 0.17), (0, 1.17, 0.565), color=DARK, depth=0.03)
    for x in (-0.13, 0.0, 0.13):
        m.cyl("plastic", 0.022, 0.014, (x, 0.97, 0.54), rx(90), seg=18, bevel=0.003, color=(GREEN, OCHRE, RED)[int(round(x / 0.13)) + 1])
    m.text("paint_white", "FUEL", 0.1, (0, 0.77, 0.5395), depth=0.003)
    sv.dial(m, (0, 1.43, 0.42), rx(-12), 0.075, 30)
    m.cyl("steel_satin", 0.02, 0.1, (0, 1.32, 0.42), seg=10)
    # nozzle in its cradle, hose looped over a horn
    m.box("steel_dark", (0.05, 0.16, 0.12), (0.285, 0.98, 0.38), bevel=0.008)
    m.rod("steel_satin", (0.34, 1.12, 0.42), (0.34, 0.86, 0.3), 0.017, seg=12, caps=True)
    m.rod("plastic", (0.34, 1.08, 0.40), (0.34, 1.2, 0.53), 0.026, seg=14, caps=True, color=INK)
    m.tube("steel_satin", sv.smooth_path([(0.34, 1.1, 0.44), (0.34, 1.02, 0.52), (0.34, 1.08, 0.585), (0.34, 1.18, 0.55)], 4), 0.007, 6)
    m.beam("steel_dark", (0.25, 0.75, 0.42), (0.6, 0.75, 0.42), 0.04)
    m.tube("steel_dark", [(0.44, 0.77, 0.3), (0.44, 0.79, 0.42), (0.44, 0.82, 0.56), (0.44, 0.9, 0.6)], 0.016, 8)
    t = np.linspace(-math.pi / 2, math.pi / 2, 9)
    path = [(0.34, 1.2, 0.53), (0.36, 1.26, 0.6), (0.4, 1.1, 0.66), (0.42, 0.7, 0.62)]
    for k in range(3):
        z = 0.56 - 0.055 * k
        path += [(0.47, 0.36 + 0.02 * k, z), (0.6, 0.32, z), (0.66, 0.5, z), (0.56, 0.76, z), (0.44, 0.83, z), (0.33, 0.7, z), (0.35, 0.45, z)]
    path += [(0.4, 0.3, 0.42), (0.33, 0.27, 0.36), (0.25, 0.3, 0.36)]
    m.tube("rubber", sv.smooth_path(path, 4), 0.02, 9)
    m.collide((2.7, 0.14, 1.5), (0, 0.07, -0.2)).collide((0.56, 1.36, 0.4), (0, 0.76, 0.36)).collide((0.46, 1.0, 0.36), (0.47, 0.72, 0.46))
    for x, h in ((-0.75, 2.5), (0.65, 2.0)):
        sv.solid_round(m, ((0.61, 0.14, h),), (x, 0, -0.4))
        m.collide((0.34, h - 0.3, 0.2), (x, h / 2, -0.93))


def heap(m, seed, r=2.2, h=1.7, n=46, core=1.0):
    """Scrap pile: a lumpy mound of small stuff with recognisable pieces lying down its slopes."""
    g = np.random.default_rng(seed)
    w = g.random(6) * 6.28
    top = lambda x, z: h * max(0.0, 1 - (math.hypot(x, z) / r) ** 1.35) * (0.86 + 0.06 * math.sin(3.1 * x + w[0]) + 0.06 * math.sin(3.7 * z + w[1])) + 0.05 * math.sin(7 * x + w[2]) * math.sin(6 * z + w[3])

    def mound(u, v):
        a, d = -2 * math.pi * u, r * 1.0 * v * (1 + 0.05 * math.sin(5 * u * 6.283 + w[4]))
        x, z = d * math.cos(a), d * math.sin(a)
        return (x, top(x, z) - 0.04 - 0.1 * v ** 6, z)
    k = 40 if r > 3 else 28
    m.sheet("rust", mound, k, max(7, k // 3), both=False, color=lambda u, v: 0.32 + 0.3 * abs(math.sin(37 * u * 6.28 + 19 * v)))
    for i in range(n):
        d = r * 0.84 * math.sqrt(g.random())
        t = g.random() * 2 * math.pi
        x, z = d * math.cos(t), d * math.sin(t)
        # lie on the slope: +Y along the mound's normal, with a little disorder
        e = 0.12
        nn = np.array([(top(x - e, z) - top(x + e, z)) / (2 * e), 1.0, (top(x, z - e) - top(x, z + e)) / (2 * e)])
        flat = 1 - (d / r) ** 3  # things at the foot of the pile lie on the ground
        nn = nn * [flat, 1, flat]
        q = align_y(nn) @ ry(g.random() * 360) @ rx(g.normal(0, 11) * flat) @ rz(g.normal(0, 11) * flat)
        at = np.array([x, max(top(x, z), 0.03) + 0.02, z])
        u = i % 12 if i < 24 else int(g.integers(11))
        if u in (0, 3, 5, 7, 9, 10):  # sheet, bent along a line, with a rib and torn holes left bare
            a, b, bend = g.uniform(0.35, 1.15), g.uniform(0.3, 0.8), g.uniform(-28, 28)
            c = pick(g, int(g.integers(6)))
            m.box(PAINT, (a * 0.6, 0.012, b), at, q, bevel=0, color=c)
            q2 = q @ rz(bend)
            m.box(PAINT, (a * 0.5, 0.012, b), at + q[:, 0] * a * 0.3 + q2[:, 0] * a * 0.25, q2, bevel=0, color=c * 0.94)
            if r < 3 or u in (0, 5):
                m.box("steel_dark", (0.03, 0.03, b * 0.94), at - q[:, 0] * a * 0.12 + q[:, 1] * 0.02, q, bevel=0)
                m.box("steel_dark", (0.03, 0.03, b * 0.94), at - q[:, 0] * a * 0.26 + q[:, 1] * 0.02, q, bevel=0)
        elif u in (1, 6):  # pipe with a flange
            L = g.uniform(0.6, 1.5)
            mt = ["steel", "rust", "yellow"][int(g.integers(3))]
            m.rod(mt, at - q[:, 0] * L / 2 + q[:, 1] * 0.03, at + q[:, 0] * L / 2 + q[:, 1] * 0.03, 0.035, seg=7, caps=True)
            m.cyl("steel_dark", 0.07, 0.02, at + q[:, 0] * L / 2 + q[:, 1] * 0.03, align_y(q[:, 0]), seg=8)
        elif u == 2:  # hoop
            m.lathe("steel_dark", [(0.34, -0.03), (0.4, -0.03), (0.4, 0.03), (0.34, 0.03), (0.34, -0.03)], at + q[:, 1] * 0.03, q, seg=14)
        elif u == 4:  # cockpit box
            z0 = g.uniform(0.2, 0.34, 3)
            m.box(PAINT, z0, at + q[:, 1] * 0.06, q, bevel=0.012, color=pick(g, int(g.integers(6))))
            m.box("black", (z0[0] * 0.7, z0[1] * 0.5, 0.01), at + q[:, 1] * 0.06 + q[:, 2] * z0[2] / 2, q, bevel=0)
        elif u == 8:  # small bell nozzle
            m.lathe("rust", [(0, 0), (0.24, 0), (0.2, 0.12), (0.12, 0.27), (0.07, 0.34), (0.1, 0.4), (0.05, 0.3), (0, 0.3)], at, q, seg=12, crease=70)
            m.lathe("black", [(0.23, 0), (0.19, 0.12), (0.11, 0.27), (0, 0.3)][::-1], at, q, seg=12, crease=70)
        else:  # tank end
            m.lathe(PAINT, [(0.3, 0), (0.3, 0.16), (0.24, 0.25), (0.12, 0.3), (0, 0.31)], at - q[:, 1] * 0.06, q, seg=16, color=pick(g, int(g.integers(6))), crease=60)
    f = np.linspace(0, 0.93, 8)
    sv.solid_round(m, [(r * 1.02 * (1 - a / 0.98) ** 0.74, h * a, h * b) for a, b in zip(f, f[1:])])


heap(KIT.add("pw_heap_a", sv.Lean(), 200), 1)
heap(KIT.add("pw_heap_b", sv.Lean(), 200), 2, 1.5, 1.1, 30)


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
    "calloway": (1.2, 2.45, "timber", 1.0),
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


TAKES = {d: ("", "_b", "_c") if d == "patch" else ("", "_b") for d in DOORS}  # stretches of each wall: room() mixes them


def _around(hole, w, h):
    if not hole:
        return [(-w / 2, w / 2, 0, h)]
    a, b = hole
    return [(-w / 2, -a / 2, 0, h), (a / 2, w / 2, 0, h), (-a / 2, a / 2, b, h)]


def rivet(m, x, y, z, color, r=0.011, mat=PAINT):
    """Low round head, painted over with the sheet it holds."""
    a = np.radians(60 * np.arange(6))
    ring = np.column_stack([np.cos(a), np.sin(a)])
    P = np.vstack([np.column_stack([x + r * ring[:, 0], y + r * ring[:, 1], np.full(6, z)]), [(x, y, z + 0.55 * r)]])
    N = np.vstack([np.column_stack([ring * 0.85, np.full(6, 0.53)]), [(0, 0, 1)]])
    m.add(mat, P, N, P[:, :2], [(i, (i + 1) % 6, 6) for i in range(6)], color)  # six triangles: rounded by the light alone


def rivets(m, rect, z, color, pitch=0.4, inset=0.035, **k):
    """A row of heads round the edge of a sheet, evenly spaced. Scraps too narrow for two rows get none."""
    a, b, c, d = rect
    if min(b - a, d - c) < 0.16:
        return
    a, b, c, d = a + inset, b - inset, c + inset, d - inset
    nx, ny = max(1, round((b - a) / pitch)), max(1, round((d - c) / pitch))
    for i in range(nx + 1):
        for y in (c, d):
            rivet(m, a + (b - a) * i / nx, y, z, color, **k)
    for j in range(1, ny):
        for x in (a, b):
            rivet(m, x, c + (d - c) * j / ny, z, color, **k)


def frame(m, mat, rect, z, w, t, color=1.0):
    """Four strips round a rectangle, standing `t` out of a face at z."""
    a, b, c, d = rect
    for q in ((a, b, c, c + w), (a, b, d - w, d), (a, a + w, c + w, d - w), (b - w, b, c + w, d - w)):
        m.slab(mat, *q, z - 0.004, z + t, bevel=0.004, color=color)


def slots(m, rect, z, n, mat="steel_dark", color=1.0):
    """Air slots: a dark opening with slanted blades in it, in a raised frame."""
    a, b, c, d = rect
    m.slab("black", a, b, c, d, z, z + 0.002, bevel=0)
    frame(m, mat, (a - 0.014, b + 0.014, c - 0.014, d + 0.014), z, 0.016, 0.014, color)
    h = (d - c) / n
    for i in range(n):
        m.box(mat, (b - a, h * 0.8, 0.004), ((a + b) / 2, c + h * (i + 0.5), z + 0.007), rx(35), bevel=0, color=color)


def scar(m, rect, z, color, g, kind):
    """What a sheet still carries from the ship it was cut out of. `rect` is the sheet, `kind` a number from 0 to 1."""
    a, b, c, d = rect
    x, y, w, h = (a + b) / 2, (c + d) / 2, b - a, d - c
    if min(w, h) < 0.6:
        return
    if kind < 0.16:  # stiffeners pressed in from behind
        for k in (-1, 0, 1):
            m.slab(PAINT, a + 0.1, b - 0.1, y + k * h * 0.24 - 0.022, y + k * h * 0.24 + 0.022, z - 0.01, z + 0.009, bevel=0.008, color=color)
    elif kind < 0.26:  # a cover over a hole nobody needs now
        m.lathe(PAINT, [(0.17, -0.002), (0.17, 0.008), (0.16, 0.011), (0, 0.011)], (x, y, z), rx(90), seg=22, color=color * 0.82)
        for k in range(8):
            q = rz(45 * k) @ np.array([0.143, 0, 0])
            rivet(m, x + q[0], y + q[1], z + 0.011, 1.0, 0.0095, "steel_satin")
    elif kind < 0.36:
        slots(m, (x - 0.2, x + 0.2, y - 0.09, y + 0.09), z, 5)
    elif kind < 0.52:  # the first owner's stencil, cut off in the middle as often as not
        t = ("NO STEP", "TANK 2", "LIFT HERE", "FRAME 31", "VENT", "HOT")[g.integers(6)]
        dark = color.mean() < 0.45
        m.text("paint_white" if dark else "plastic", t, 0.055, (x, y + (g.random() - 0.5) * h * 0.5, z), rz(0 if g.random() < 0.75 else 180), depth=0.001, track=0.08, color=1.0 if dark else INK)
    elif kind < 0.64:  # a mend: a small plate welded on askew
        q = rz(float(g.uniform(-14, 14)))
        pw, ph = 0.16 + 0.1 * g.random(2)
        at = np.array([x + (g.random() - 0.5) * w * 0.3, y + (g.random() - 0.5) * h * 0.3, z])
        m.box("rust", (2 * pw, 2 * ph, 0.014), at + [0, 0, 0.001], q, bevel=0.003, color=0.9)
        k = [at + q @ np.array([sx * pw, sy * ph, 0.002]) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        for i in range(4):
            sv.weld(m, k[i], k[(i + 1) % 4], 0.0065)


def salvage(g, w, h):
    """Sheets of a wall put together from a few large pieces of other hulls: each piece keeps one paint and its own way of being
    plated, and stands a little in front of or behind the next. Returns (x0, x1, y0, y1, colour, how far it stands out)."""
    todo, done = [(-w / 2, w / 2, 0.0, h)], []
    while todo:
        a, b, c, d = todo.pop()
        x, y = b - a, d - c
        if max(x, y) < 2.3 or x * y < 3.6 or (x * y < 6.5 and g.random() < 0.35):
            done.append((a, b, c, d))
            continue
        k = 0.35 + 0.3 * g.random()
        todo += [(a, a + x * k, c, d), (a + x * k, b, c, d)] if x > y * (0.75 + 0.5 * g.random()) else [(a, b, c, c + y * k), (a, b, c + y * k, d)]
    out, last = [], None
    for a, b, c, d in done:
        col, z, x, y = pick(g, int(g.integers(6))), 0.02 * g.random(), b - a, d - c
        if last is not None and np.abs(col - last).sum() < 0.12:
            col = pick(g, int(g.integers(6)))
        last, way = col, g.random()
        nx, ny = max(1, round(x / 1.3)), max(1, round(y / 1.5))
        if way < 0.25:  # planks upright
            nx, ny = max(2, round(x / 0.42)), 1
        elif way < 0.45:  # planks lying
            nx, ny = 1, max(2, round(y / 0.5))
        out += [(a + x * i / nx, a + x * (i + 1) / nx, c + y * j / ny, c + y * (j + 1) / ny, col * (0.93 + 0.12 * g.random()), z) for i in range(nx) for j in range(ny)]
    return out


def donor_wall(m, donor, w=4.0, h=4.0, door=False, t=0.3, take=0):
    """Wall in one maker's manner. `door` is True for that maker's own doorway, or (width, height) to match a leaf from
    another maker on the far side of the frame. `take` gives another stretch of the same wall, so that a room does not repeat itself."""
    dw, dh, trim, tint = DOORS[donor]
    if isinstance(door, tuple):
        dw, dh = door
    parts = _around((dw + 0.1, dh + 0.06) if door else None, w, h)  # the skin stops under the door trim
    cw, ch, mat, tints = STYLE[donor]
    g = np.random.default_rng(sum(map(ord, donor)) + 7 * bool(door) + 101 * take)
    extra = np.random.default_rng(5 + sum(map(ord, donor)) + 31 * take + 7 * bool(door))

    def strip(mt, y0, y1, z0, z1, x0=-w / 2, x1=w / 2, **k):
        got = []
        for a, b, c, d in parts:
            a, b, c, d = max(a, x0), min(b, x1), max(c, y0), min(d, y1)
            if b - a > 0.02 and d - c > 0.005:
                m.slab(mt, a, b, c, d, z0, z1, **{"bevel": 0.006, **k})
                got.append((a, b, c, d))
        return got

    for a, b, c, d in parts:
        m.slab("steel_dark", a, b, c, d, -t, -0.05, bevel=0)
    for a, b, c, d in _around((dw, dh) if door else None, w, h):
        m.collide((b - a, d - c, t), ((a + b) / 2, (c + d) / 2, -t / 2))
    sheets = [(-w / 2 + cw * i, -w / 2 + cw * (i + 1), ch * j, ch * (j + 1), None, 0.0) for i in range(round(w / cw)) for j in range(max(1, round(h / ch)))] if donor != "patch" else salvage(g, w, h)
    for x0, x1, y0, y1, col, z in sheets:
            if col is None:
                col = tints[g.integers(len(tints))]
                col = paint(col, 0.88 + 0.12 * g.random()) if isinstance(col, str) else col
            col = np.ones(3) * col
            for r in strip(mat, y0 + 0.006, y1 - 0.006, -0.06, z, x0 + 0.006, x1 - 0.006, color=col, bevel=0.03 if donor == "ostrell" else 0.012 if donor != "patch" else 0.006):
                a, b, c, d = r
                if donor == "patch":
                    rivets(m, r, z, col * 0.86, 0.3)
                    scar(m, r, z, col, extra, extra.random())
                elif donor == "ostrell":
                    rivets(m, r, z, 1.0, 0.62, 0.075, r=0.012, mat="steel_satin")
                elif donor == "dray" and d - c > 0.3:  # quarter-turn catches
                    for u in (a + 0.06, b - 0.06) if b - a > 0.3 else ():
                        for v in (c + 0.06, d - 0.06):
                            m.cyl("steel_satin", 0.017, 0.003, (u, v, z), rx(90), seg=12)
                            m.box("black", (0.022, 0.0035, 0.0006), (u, v, z + 0.0032), rz(35), bevel=0)
                elif donor == "volt":
                    rivets(m, r, z, 0.8, 0.49, 0.045, r=0.009, mat="steel_satin")
                elif donor == "calloway" and b - a > 0.5 and d - c > 2.4:  # panelling: a frame let into each bay over the dado
                    frame(m, PAINT, (a + 0.1, b - 0.1, 1.26, 3.26), z, 0.022, 0.011, paint("#E3D4B8"))
    if donor == "harrow":
        for i in range(5):
            x = -1.94 + 0.97 * i
            tone = "yellow" if i % 4 == 0 else "steel_dark"
            for a, b, c, d in strip(tone, 0, h, 0, 0.1, x - 0.06, x + 0.06):
                if b - a < 0.11:
                    continue
                for y in np.arange(c + 0.25, d - 0.1, 0.5):  # the ribs are bolted through the plate behind
                    rivet(m, x, y, 0.1, 1.0, 0.013, "steel_satin")
        for i in range(4):  # two swages pressed in every plate
            a, b = -1.88 + 0.97 * i, -1.88 + 0.97 * i + 0.85
            for y in (0.62, 1.38, 2.62):
                strip(PAINT, y - 0.03, y + 0.03, -0.01, 0.011, a + 0.1, b - 0.1, bevel=0.01, color=paint("#8F8E88", 0.9))
        strip("rust", 3.3, 3.42, 0.1, 0.22)
        strip("steel", 3.52, 3.6, 0.1, 0.18)
        if not door:
            m.text("plastic", ("FRAME 12", "KEEP CLEAR")[take % 2], 0.07, (-0.485 + 0.97 * (take % 2), 1.78, 0.0), depth=0.001, track=0.1, color=INK)
    elif donor == "ostrell":
        strip("steel_dark", 0, 0.3, 0, 0.05)
        ends = [(-w / 2 + 0.22, w / 2 - 0.22)] if not door else [(-w / 2 + 0.22, -dw / 2 - 0.25), (dw / 2 + 0.25, w / 2 - 0.22)]
        for a, b in ends:  # round hand rail, turned back into the wall before each corner and door
            if b - a < 0.35:
                continue
            m.tube("orange", [(a, 1.1, -0.01), (a, 1.1, 0.06), (a + 0.02, 1.1, 0.082), (a + 0.05, 1.1, 0.09), (b - 0.05, 1.1, 0.09), (b - 0.02, 1.1, 0.082), (b, 1.1, 0.06), (b, 1.1, -0.01)], 0.02, 12, caps=False)
            for x in (a, b):
                m.cyl("steel_dark", 0.042, 0.008, (x, 1.1, 0), rx(90), seg=16)
            for x in np.linspace(a, b, max(2, round((b - a) / 1.1) + 1))[1:-1]:
                m.rod("steel_dark", (x, 1.1, 0), (x, 1.1, 0.09), 0.011, seg=8)
                m.cyl("steel_dark", 0.032, 0.006, (x, 1.1, 0), rx(90), seg=14)
        for x in (-1.5, 1.5) if take % 2 == 0 else ():
            slots(m, (x - 0.16, x + 0.16, 2.62, 2.78), 0.0, 4)
        if take % 2 and not door:  # a conduit run with a junction box, in the place of the vents
            m.tube("steel_dark", [(-w / 2 + 0.3, 2.7, -0.01), (-w / 2 + 0.3, 2.7, 0.035), (w / 2 - 0.3, 2.7, 0.035), (w / 2 - 0.3, 2.7, -0.01)], 0.016, seg=10)
            m.box("steel", (0.24, 0.3, 0.09), (0.7, 2.7, 0.045), bevel=0.01)
            for u in (-0.09, 0.09):
                for v in (-0.12, 0.12):
                    rivet(m, 0.7 + u, 2.7 + v, 0.09, 1.0, 0.009, "steel_satin")
            for x in (-1.3, -0.4, 1.4):
                m.box("steel", (0.03, 0.06, 0.055), (x, 2.7, 0.0275), bevel=0.003)
    elif donor == "reef":
        for i in range(8):
            x = -1.75 + 0.5 * i
            for a, b, c, d in parts:
                if a <= x - 0.05 and x + 0.05 <= b:
                    m.cyl(PAINT, 0.13, d - c, (x, c, -0.03), seg=18, caps=False, color=paint(BONE if i % 2 else "#C2B9A6"))
                    for y in np.arange((0.55, 0.78)[take % 2], 3.9, (0.62, 0.71)[take % 2]):  # growth rings, where a day's pour stopped
                        if c + 0.05 < y < d - 0.05:
                            m.lathe(PAINT, [(0.1295, -0.014), (0.135, 0), (0.1295, 0.014)], (x, y + 0.05 * math.sin(3.1 * i + y + take), -0.03), seg=18, color=paint(BONE, 0.9))
        strip(PAINT, 2.965, 3.065, 0.02, 0.118, color=paint("#C2B9A6"))  # holder for the light, clear of the ribs
        strip("lamp_warm", 3.0, 3.03, 0.11, 0.124, color=0.35)
        strip(PAINT, 0, 0.18, 0, 0.12, color=paint("#9C5C38"))
    elif donor == "dray":
        strip(PAINT, 1.02, 1.12, 0, 0.03, color=paint("#1F4A38"))
        strip(PAINT, 0, 0.12, 0, 0.02, color=paint("#6B655E"))
        if not door:  # one hatch to the service space behind, and a vent
            x = (-1.0, 1.0)[take % 2]
            frame(m, PAINT, (x - 0.36, x + 0.36, 0.3, 0.86), 0.0, 0.018, 0.01, paint("#C9C2B6"))
            for u in (-0.24, 0.24):
                m.box("steel_satin", (0.07, 0.03, 0.012), (x + u, 0.82, 0.01), bevel=0.003)
            m.text("plastic", ("AIR FILTER", "WATER")[take % 2], 0.034, (x, 0.58, 0.0), depth=0.001, track=0.06, color=INK)
            slots(m, (-x - 0.24, -x + 0.24, 2.9, 3.06), 0.0, 5, PAINT, paint("#C9C2B6"))
    elif donor == "calloway":
        strip("timber_pale", 0, 1.1, 0, 0.03, color=0.72)
        for i in range(4):  # raised panels in the dado
            strip("timber_pale", 0.22, 0.98, 0.03, 0.042, -1.9 + i, -1.1 + i, bevel=0.01, color=0.86)
        strip("timber", 0, 0.13, 0.03, 0.046)
        strip("gold_foil", 1.1, 1.125, 0, 0.04)
        if not door and take % 2:  # a brass wall lamp, dark, left from the liner
            m.cyl("gold_foil", 0.055, 0.014, (0, 1.95, 0), rx(90), seg=24, bevel=0.003)
            m.tube("gold_foil", [(0, 1.95, 0.01), (0, 1.95, 0.08), (0, 1.97, 0.1), (0, 2.02, 0.1)], 0.009, seg=10)
            m.lathe(PAINT, [(0.055, 0), (0.09, 0.15), (0.086, 0.15), (0.051, 0.0)], (0, 2.02, 0.1), seg=24, color=paint("#D9C7A0"))
        strip("gold_foil", 3.4, 3.412, 0, 0.006)
        strip("timber", 3.86, 4.0, 0, 0.06)
    elif donor == "volt":
        strip("red", 1.2, 1.24, 0, 0.006)
        if not door:
            m.text("paint_white", ("NO HANDHOLD", "PANEL 9B")[take % 2], 0.045, ((-1.0, 1.0)[take % 2], 1.45, 0.0), depth=0.001, track=0.08)
            slots(m, (0.6, 1.4, 2.42, 2.58), 0.0, 4) if take % 2 == 0 else None
    elif donor == "patch":
        strip("steel_dark", 0, 0.14, 0, 0.03)
    if door:
        for s in (-1, 1):
            m.slab(trim, *sorted((s * dw / 2, s * (dw / 2 + 0.12))), 0, dh + 0.12, -t - 0.02, 0.06, bevel=0.02, color=tint)
            for y in np.arange(0.3, dh, 0.55):
                rivet(m, s * (dw / 2 + 0.06), y, 0.06, 1.0, 0.012, "steel_satin" if trim != "timber" else "gold_foil")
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
                for u in (-0.66, 0, 0.66):
                    for v in (-0.91, 0.91):
                        m.cyl("steel_satin", 0.016, 0.0012, (x + u, 0, z + v), seg=8, color=0.7)
        for x in (-0.49, 0.49):
            m.box("yellow", (0.03, 0.05, 4), (x, -0.024, 0), bevel=0)
    elif donor == "ostrell":
        for i in range(8):
            m.box(PAINT, (3.98, 0.05, 0.46), (0, -0.025, -1.75 + 0.5 * i), bevel=0.01, color=paint("#55584F"))
        m.box("steel_dark", (4, 0.2, 4), (0, -0.16, 0), skip="-x+x-z+z", color=0.5)
    elif donor == "calloway":
        m.box("timber_pale", (4, 0.3, 4), (0, -0.15, 0), color=0.66, skip="-x+x-z+z")
    else:
        c = {"reef": "#A79F8E", "dray": "#7F8A7E", "volt": "#2A2A2B", "patch": "#7A776F"}[donor]
        g = np.random.default_rng(9)
        m.box("steel_dark", (4, 0.2, 4), (0, -0.16, 0), skip="-x+x-z+z", color=0.5)
        for i in range(2):
            for j in range(2):
                m.box(PAINT, (1.985, 0.05, 1.985), (-1 + 2 * i, -0.025, -1 + 2 * j), bevel=0.008,
                      color=paint(c if donor != "patch" or g.random() < 0.5 else [BROWN, SAGE, GREY][g.integers(3)], 0.8 + 0.2 * g.random()))
                for u in (-0.9, 0, 0.9):  # flush screws along both long edges
                    for v in (-0.9, 0.9):
                        m.cyl("steel_satin", 0.016, 0.0012, (-1 + 2 * i + u, 0, -1 + 2 * j + v), seg=8, color=0.7)
    m.collide((4.04, 0.3, 4.04), (0, -0.15, 0))


def donor_ceiling(m, donor):
    c = {"harrow": "#5E5C57", "ostrell": "#5F665A", "reef": "#BDB5A4", "dray": "#DDD6CA", "calloway": "#EFE3CD", "volt": "#222223", "patch": "#7C7A72"}[donor]
    m.box(PAINT, (3.98, 0.06, 3.98), (0, 0.03, 0), bevel=0.01, color=paint(c))
    m.box("steel_dark", (4, 0.03, 4), (0, 0.06, 0), bevel=0, color=0.6)  # closes the joints
    if donor == "harrow":
        for x in (-1.4, 1.1, 1.4):
            m.rod("rust" if x > 0 else "steel", (x, -0.2, -2), (x, -0.2, 2), 0.09, seg=20)
            for e in (-1, 1):  # bolted flanges: where two lengths meet they join them, at the last one they close it
                m.lathe("steel_dark", [(0, 0.022), (0.135, 0.022), (0.135, 0), (0.09, 0)], (x, -0.2, 1.977 * e), rx(90 * e), seg=20)
        for z in (-1.5, 0.5):  # straps they hang from
            for x in (-1.4, 1.1, 1.4):
                m.lathe("steel_dark", [(0.091, -0.02), (0.1, -0.02), (0.1, 0.02), (0.091, 0.02)], (x, -0.2, z), rx(90), seg=20)
                m.box("steel_dark", (0.03, 0.12, 0.006), (x, -0.05, z), bevel=0)
        for z in (-1, 1):
            m.lathe("steel_dark", [(0, -0.075), (0.07, -0.075), (0.085, -0.06), (0.14, -0.02), (0.15, 0.002)], (0, 0, z), seg=24)
            m.lathe("lamp_warm", [(0, -0.3), (0.05, -0.29), (0.085, -0.25), (0.095, -0.2), (0.08, -0.13), (0.06, -0.07)], (0, 0, z), seg=22, color=0.6, crease=80)
            for a in range(4):
                d = lambda k, y: ry(90 * a + 45) @ np.array([k, y, 0]) + [0, 0, z]
                m.tube("steel_dark", [d(0.125, -0.02), d(0.128, -0.2), d(0.1, -0.29), d(0.04, -0.33), d(0, -0.335)], 0.006, 6, caps=False)
            m.lathe("steel_dark", [(0.124, -0.205), (0.133, -0.2), (0.124, -0.195)], (0, 0, z), seg=22)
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
    for _i, _n in enumerate(TAKES[_d]):
        donor_wall(KIT.add(f"pw_{_d}_wall{_n}", sv.Lean()), _d, take=_i)
    donor_wall(KIT.add(f"pw_{_d}_wall_door", sv.Lean()), _d, door=True)
    donor_floor(KIT.add(f"pw_{_d}_floor", sv.Lean()), _d)
    donor_ceiling(KIT.add(f"pw_{_d}_ceiling", sv.Lean()), _d)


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
    The calloway leaf hangs from its left edge instead: stand it at x = -0.6 and turn it.
    Nothing on a sliding leaf stands more than 0.07 m from its middle, or it would come through the wall it slides into."""
    m = Mesh()
    w, h, trim, tint = DOORS[donor]
    z = -0.17
    if donor == "harrow":  # ribbed shutter, goes up
        m.box("yellow", (w + 0.04, h + 0.02, 0.07), (0, h / 2, z), bevel=0.01)
        for i in range(9):
            m.box("yellow", (w, 0.12, 0.11), (0, 0.2 + 0.31 * i, z), bevel=0.02, color=0.75)
        m.box("yellow", (w, 0.3, 0.114), (0, 0.17, z), bevel=0.006)  # bottom bar, with slanted stripes painted on both faces
        for i in range(7):
            x = -w / 2 + 0.02 + (w - 0.04) * i / 7
            m.prism("black", [(x, -0.03), (x + 0.16, -0.03), (x + 0.16 + 0.17, -0.31), (x + 0.17, -0.31)] if x + 0.33 < w / 2 else [(x, -0.03), (x + 0.16, -0.03), (w / 2 - 0.01, -0.31), (x + 0.17, -0.31)],
                    0.1165, (0, 0, z - 0.05825), rx(90))
    elif donor == "ostrell":
        m.box(PAINT, (w + 0.04, h + 0.02, 0.1), (0, h / 2, z), bevel=0.03, color=tint)
        e, n = w / 2 + 0.01, 8  # a dark sawtooth down the closing edge, where it bites into the frame
        teeth = [(e, 0.03), *[(e - (0.2 if i % 2 else 0.11), 0.03 + (h - 0.06) * i / (2 * n)) for i in range(2 * n + 1)], (e, h - 0.03)]
        m.prism("steel_dark", [(x, -y) for x, y in teeth], 0.108, (0, 0, z - 0.054), rx(90), color=0.7)
        a, b, c, d = -0.15 - w * 0.3, -0.15 + w * 0.3, h * 0.275, h * 0.825
        m.box(PAINT, (w * 0.6, h * 0.55, 0.13), (-0.15, h * 0.55, z), bevel=0.02, color=paint("#8C8E90"))
        for f in (-1, 1):  # bolts round the raised plate, and a slit to look through
            q = ry(0 if f > 0 else 180)
            for x, y in [(x, y) for x in (a + 0.05, (a + b) / 2, b - 0.05) for y in (c + 0.05, d - 0.05)] + [(a + 0.05, (c + d) / 2), (b - 0.05, (c + d) / 2)]:
                m.cyl("steel_satin", 0.013, 0.006, (x, y, z + 0.065 * f), q @ rx(90), seg=6)
            m.box("steel_dark", (0.5, 0.15, 0.012), (-0.15, 1.62, z + 0.064 * f), bevel=0.003)
            m.box("glass_dark", (0.42, 0.08, 0.004), (-0.15, 1.62, z + 0.07 * f), bevel=0)
        for f in (-1, 1):
            m.box("black", (0.62, 0.13, 0.002), (-0.15, 1.05, z + 0.065 * f), bevel=0)  # pull in a shallow pocket
            m.rod("orange", (-0.44, 1.05, z + 0.052 * f), (0.14, 1.05, z + 0.052 * f), 0.018, seg=12, caps=True)
    elif donor == "reef":
        m.box(PAINT, (w + 0.04, h + 0.02, 0.06), (0, h / 2, z), bevel=0.02, color=paint("#8E8676"))
        for f in (-1, 1):  # five scales a side, each lapped over the one under it
            for i in range(5):
                m.box(PAINT, (w * 0.96, 0.53, 0.016), (0, 0.27 + 0.48 * i, z + 0.041 * f), rx(2.6 * f), bevel=0.007, color=paint(BONE, 0.85 + 0.03 * i))
    elif donor == "dray":
        e, g0, g1 = w / 2 + 0.02, 1.37, 1.87  # a leaf with a hole for its window
        for a, b, c, d in ((-e, e, -0.01, g0), (-e, e, g1, h + 0.01), (-e, -0.25, g0, g1), (0.25, e, g0, g1)):
            m.slab(PAINT, a, b, c, d, z - 0.035, z + 0.035, bevel=0.004, color=paint("#E4DDD2"))
        m.box(PAINT, (w * 0.8, 0.7, 0.09), (0, 0.5, z), bevel=0.03, color=paint("#1F4A38"))
        for a, b, c, d in ((-0.29, 0.29, 1.33, 1.38), (-0.29, 0.29, 1.86, 1.91), (-0.29, -0.24, 1.38, 1.86), (0.24, 0.29, 1.38, 1.86)):
            m.slab("steel_satin", a, b, c, d, z - 0.0425, z + 0.0425, bevel=0.008)
        m.box("glass", (0.508, 0.508, 0.01), (0, 1.62, z), bevel=0)
        for f in (-1, 1):
            m.box("steel_dark", (0.09, 0.32, 0.004), (0.5, 1.11, z + 0.036 * f), bevel=0)
            sv.grip(m, (0.5, 0.98, z + 0.034 * f), (0.5, 1.24, z + 0.034 * f), (0, 0, 0.026 * f), r=0.009)
    elif donor == "calloway":
        m.box("timber_pale", (w, h, 0.06), (w / 2, h / 2, z), bevel=0.01, color=0.74)
        for y, k in ((0.62, 0.8), (1.7, 1.05)):
            m.box("timber_pale", (w * 0.72, k, 0.075), (w / 2, y, z), bevel=0.02, color=0.9)
        for f in (-1, 1):
            q = ry(0 if f > 0 else 180)
            m.box("gold_foil", (0.05, 0.16, 0.004), (w - 0.1, 1.05, z + 0.032 * f), bevel=0.001)
            m.lathe("gold_foil", [(0.011, 0), (0.011, 0.035), (0.026, 0.044), (0.031, 0.06), (0.024, 0.074), (0, 0.078)], (w - 0.1, 1.07, z + 0.033 * f), q @ rx(90), seg=22, crease=70)
        for y in (0.3, 2.1):
            m.rod("gold_foil", (0.0, y - 0.05, z + 0.036), (0.0, y + 0.05, z + 0.036), 0.01, seg=12, caps=True)
        m.collide((w, h, 0.09), (w / 2, h / 2, z))
        return m
    elif donor == "volt":
        m.box("black", (w + 0.04, h + 0.02, 0.05), (0, h / 2, z), bevel=0.01)
        m.box("plastic_orange", (0.06, 0.4, 0.12), (w / 2 - 0.16, 1.1, z), bevel=0.02)
        m.text("paint_white", "44", 0.42, (0, 1.4, z + 0.0245))
        m.text("paint_white", "44", 0.42, (0, 1.4, z - 0.0245), ry(180))
    else:  # two halves of two different hatches
        for s, c in ((-1, CREAM), (1, ORANGE)):
            m.box(PAINT, (w / 2 + 0.01, h + 0.02, 0.09), (s * w / 4, h / 2, z), bevel=0.02, color=paint(c))
        m.box("rust", (0.1, h, 0.12), (0, h / 2, z), bevel=0.01)
        for f in (-1, 1):
            q = ry(0 if f > 0 else 180)
            for y in (0.35, 2.05):  # straps that hold the two halves together
                m.box("steel_satin", (0.5, 0.06, 0.008), (0, y, z + 0.058 * f), bevel=0.002)
                for x in (-0.2, -0.1, 0.1, 0.2):
                    sv.bolt(m, (x, y, z + 0.058 * f), q @ rx(90), 0.0084)
            m.lathe("steel_dark", [(0.2, 0), (0.195, 0.004), (0, 0.004)], (0.5, 1.15, z + 0.044 * f), q @ rx(90), seg=28)  # dished plate
            sv.handwheel(m, (0.5, 1.15, z + 0.0525 * f), q @ rx(90), 0.135, "#8B8F92")
    m.collide((w + 0.04, h + 0.02, 0.1), (0, h / 2, z))
    return m


def collar(m, w=2.6, h=3.0, depth=0.44, floor=1.0):
    """Welded frame between two rooms 1 m apart. Passage along Z, centred, w x h inside."""
    for s in (-1, 1):
        m.slab("rust", *sorted((s * w / 2, s * (w / 2 + 0.25))), 0, h + 0.25, -depth / 2, depth / 2, bevel=0.02)
        m.collide((0.25, h + 0.25, depth), (s * (w / 2 + 0.125), (h + 0.25) / 2, 0))
        for i in range(6):
            y = 0.3 + i * h / 6
            m.box("steel", (0.012, 0.1, depth * 0.9), (s * (w / 2 - 0.004), y, 0), bevel=0.003, color=0.8)  # stitching plates
            for z in (-depth * 0.36, depth * 0.36):
                sv.bolt(m, (s * (w / 2 - 0.01), y, z), rz(90 * s), 0.013)
    m.slab("rust", -w / 2, w / 2, h, h + 0.25, -depth / 2, depth / 2, bevel=0.02)
    m.collide((w, 0.25, depth), (0, h + 0.125, 0))
    m.slab("steel", -w / 2, w / 2, -0.12, 0.008, -floor / 2, floor / 2, bevel=0.01, color=0.8)
    m.slab("yellow", -w / 2, w / 2, 0.008, 0.012, -0.06, 0.06, bevel=0)
    m.collide((w, 0.3, floor), (0, -0.15, 0))
    return m


collar(KIT.add("pw_collar", sv.Lean()))
collar(KIT.add("pw_collar_tunnel", sv.Lean()), 2.4, 2.6, 0.72, 1.3)  # stands 0.65 m from the room's wall face


def tunnel(m, seed, window=True):
    """4 m of walkway along Z, 2.4 x 2.6 m inside, hung in a welded frame."""
    g = np.random.default_rng(seed)
    for i in range(4):
        m.slab(PAINT, -1.2, 1.2, -0.05, 0, -2 + i + 0.008, -1 + i - 0.008, bevel=0.008, color=paint(["#6E6A62", "#5E5C57", "#7A6A58"][g.integers(3)], 0.75 + 0.25 * g.random()))
    m.box("steel_dark", (2.8, 0.18, 4), (0, -0.21, 0), skip="-z+z", color=0.6)
    m.collide((2.8, 0.3, 4.04), (0, -0.15, 0)).collide((2.8, 0.2, 4.04), (0, 2.7, 0))  # a little long, so rows have no seams
    for s in (-1, 1):
        m.collide((0.2, 2.6, 4.04), (s * 1.3, 1.3, 0))
        for y0, y1, z0, z1 in ((-0.2, 1.0, -2, 2), (1.9, 2.62, -2, 2), (1.0, 1.9, -2, -1), (1.0, 1.9, 1, 2)) if window else ((-0.2, 2.62, -2, 2),):
            m.slab("steel_dark", *sorted((s * 1.24, s * 1.36)), y0, y1, z0, z1, bevel=0)  # skin the sheets are bolted to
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
                m.slab("steel_dark", s * 1.3 - 0.07, s * 1.3 + 0.07, 0.99, 1.91, z - 0.03, z + 0.03, bevel=0)
        m.tube("yellow", sv.smooth_path([(s * 1.21, 0.95, -1.9), (s * 1.12, 0.95, -1.9), (s * 1.12, 0.95, 1.9), (s * 1.21, 0.95, 1.9)], 4), 0.02, seg=12)  # both ends turn into the wall
        for z in (-1.5, 1.5):
            m.box("steel_dark", (0.005, 0.09, 0.06), (s * 1.198, 0.93, z), bevel=0)
            m.beam("steel_dark", (s * 1.2, 0.92, z), (s * 1.12, 0.945, z), 0.018)
        for z in (-1.99, 0.0):  # brackets that carry the walkway in its frame
            for y in (-0.2, 2.67):
                m.beam("rust", (s * 1.38, y, z), (s * 1.85, y, z), 0.1, 0.09)
                m.beam("rust", (s * 1.42, y, z), (s * 1.85, y + (0.34 if y > 0 else -0.34), z), 0.06)
    for i in range(4):
        m.slab(PAINT, -1.4, 1.4, 2.6, 2.74, -2 + i + 0.01, -1 + i - 0.01, bevel=0.01, color=pick(g, 1))
    m.box("steel_dark", (1.42 * 2 - 0.1, 0.05, 4), (0, 2.665, 0), bevel=0, skip="-z+z")
    m.box("steel_dark", (0.2, 0.05, 1.12), (0.3, 2.585, 0), ry(6), bevel=0.006)
    m.box("lamp_warm", (0.13, 0.03, 1.0), (0.3, 2.556, 0), ry(6), bevel=0.004, color=0.7)
    for x in (-1.85, 1.85):
        for y in (-0.6, 3.1):
            m.box("yellow", (0.16, 0.16, 4), (x, y, 0), bevel=0, skip="-z+z")
    for z in (-2, 0):
        for x in (-1.85, 1.85):
            m.beam("yellow", (x, -0.6, z), (x, 3.1, z), 0.12)
            m.beam("rust" if z else "yellow", (x, -0.6, z), (x, 3.1, z + 2), 0.09)
        for y in (-0.6, 3.1):
            m.beam("yellow", (-1.85, y, z), (1.85, y, z), 0.112)


tunnel(KIT.add("pw_tunnel_a", sv.Lean()), 1)
tunnel(KIT.add("pw_tunnel_b", sv.Lean()), 2)
tunnel(KIT.add("pw_tunnel_blind", sv.Lean()), 3, window=False)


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
                    d = upper if j and upper else donor
                    p.put(f"pw_{d}_wall{TAKES[d][(i + 2 * j + 'x-x+z-z+'.index(side) // 2) % len(TAKES[d])]}", at, yaw)
    assert not doors, doors
    for i in range(round((x1 - x0) / 4)):
        for k in range(round((z1 - z0) / 4)):
            c = (x0 + 2 + 4 * i, z0 + 2 + 4 * k)
            if c not in no_floor:
                p.put(f"pw_{donor}_floor", (c[0], y, c[1]))
            if c not in no_ceiling:
                p.put(f"pw_{ceiling or donor}_ceiling", (c[0], y + 4 * rows, c[1]))
                p.collide((4, 0.2, 4), (c[0], y + 4 * rows + 0.1, c[1]))
    edges(p, donor, x0, x1, z0, z1, y, rows, upper, set(skip))


TRIMS = {"harrow": ("rust", 1.0, 0.13), "ostrell": (PAINT, paint("#55584F"), 0.07), "reef": (PAINT, paint("#C2B9A6"), 0.15), "dray": (PAINT, paint("#DDD6CA"), 0.06),
         "calloway": ("timber", 1.0, 0.07), "volt": ("steel_dark", 0.8, 0.06), "patch": ("steel", 0.7, 0.07)}


def edges(p, donor, x0, x1, z0, z1, y, rows, upper, skip):
    """Angle iron down the corners and round the top of a room, so that no light comes through where the walls meet."""
    m = Mesh()
    have = lambda side, j: (side, j) not in skip
    for j in range(rows):
        mat, col, k = TRIMS[upper if j and upper else donor]
        a, b = y + 4 * j, y + 4 * (j + 1)
        for sx, x in (("x-", x0), ("x+", x1)):
            for sz, z in (("z-", z0), ("z+", z1)):
                if have(sx, j) and have(sz, j):
                    m.slab(mat, *sorted((x - 0.02 * np.sign(x1 + x0 - 2 * x), x + k * np.sign(x1 + x0 - 2 * x))), a, b, *sorted((z - 0.02 * np.sign(z1 + z0 - 2 * z), z + k * np.sign(z1 + z0 - 2 * z))), bevel=0.012, color=col)
        if j == rows - 1:
            for side, z in (("z-", z0), ("z+", z1)):
                if have(side, j):
                    m.slab(mat, x0, x1, b - k * 0.8, b + 0.02, *sorted((z - 0.02 * np.sign(z1 + z0 - 2 * z), z + k * 0.8 * np.sign(z1 + z0 - 2 * z))), bevel=0.01, color=col)
            for side, x in (("x-", x0), ("x+", x1)):
                if have(side, j):
                    m.slab(mat, *sorted((x - 0.02 * np.sign(x1 + x0 - 2 * x), x + k * 0.8 * np.sign(x1 + x0 - 2 * x))), b - k * 0.8 + 0.003, b + 0.017, z0, z1, bevel=0.01, color=col)
    for side, c in (("z-", z0), ("z+", z1), ("x-", x0), ("x+", x1)):  # sill under the walls, where the floor plates stop short
        if have(side, 0):
            o = -1 if side[1] == "-" else 1
            u = sorted((c - 0.05 * o, c + 0.3 * o))
            m.slab("steel_dark", *((x0, x1, y - 0.06, y - 0.004, *u) if side[0] == "z" else (*u, y - 0.063, y - 0.007, z0, z1)), bevel=0, color=0.7)
    if m.parts:
        p.own_mesh(f"edges_{len(p.own)}", m, solid=False)


def leaf(p, name, donor, at, yaw, seconds, up=False, swing=False):
    """`swing`: hung on its left edge and opens to its own +Z, for walls too narrow to slide along."""
    w, h = DOORS[donor][:2]
    m, r = door_leaf(donor), ry(yaw)
    at = np.asarray(at, float)
    if donor == "calloway":  # hung on its left edge; opens into its own room, for the passage behind is shorter than the leaf
        n = sv.Lean()
        n.merge(m, (0, 0, 0.134))  # the line through its hinges is the one it turns on
        p.moving(name, "door", n, at + r @ np.array([-w / 2, 0, -0.134]), (0, 0, 0), seconds, yaw, use_at=at, rot_deg=-90.0)
    elif swing:
        n = sv.Lean()
        n.merge(m, (w / 2, 0, 0.125))  # inner face on the hinge line
        for y in (0.3, h / 2, h - 0.3):  # hinges
            n.cyl("steel_dark", 0.016, 0.16, (0, y - 0.08, 0.014), seg=12)
            n.box("steel_dark", (0.22, 0.05, 0.006), (0.11, y, 0.0025), bevel=0)
        p.moving(name, "door", n, at + r @ np.array([-w / 2, 0, -0.125]), (0, 0, 0), seconds, yaw, use_at=at, rot_deg=-90.0)
    else:
        p.moving(name, "door", m, at, (0, h, 0) if up else tuple(r @ np.array([w + 0.05, 0, 0])), seconds, yaw, use_at=at)


# ---------------------------------------------------------------- props
def upright(m, x, z, h, mat="steel_dark", w=0.05):
    """Angle-iron post with slots and a foot plate."""
    s, t = np.sign(x) or 1, np.sign(z) or 1
    m.box(mat, (w, h, 0.005), (x - s * w / 2 + s * 0.0025, h / 2 + 0.005, z), bevel=0)
    m.box(mat, (0.005, h, w), (x, h / 2 + 0.005, z - t * w / 2 + t * 0.0025), bevel=0)
    m.box(mat, (0.09, 0.006, 0.09), (x - s * 0.02, 0.003, z - t * 0.02), bevel=0)
    for k in range(int(h / 0.15)):
        m.box("black", (0.02, 0.008, 0.0062), (x - s * w * 0.55, 0.12 + 0.15 * k, z), bevel=0)


def rack(m, w, d, levels, h, mats=("steel", "timber"), back=True):
    """Bolted angle-iron racking, `w` along X. Shelf tops are at `levels`."""
    for x in (-w / 2, w / 2):
        for z in (-d / 2, d / 2):
            upright(m, x, z, h)
        for a, b in ((0.1, h * 0.5), (h * 0.5, h - 0.1)):
            m.beam("steel_dark", (x, a, -d / 2 + 0.03), (x, b, d / 2 - 0.03), 0.004, 0.025)
    if back:
        m.beam("steel_dark", (-w / 2 + 0.03, 0.12, -d / 2 - 0.004), (w / 2 - 0.03, h - 0.12, -d / 2 - 0.004), 0.025, 0.004)
        m.beam("steel_dark", (w / 2 - 0.03, 0.12, -d / 2 - 0.009), (-w / 2 + 0.03, h - 0.12, -d / 2 - 0.009), 0.025, 0.004)
    for j, y in enumerate(levels):
        mat = mats[j % len(mats)]
        if mat == "timber":
            n = 3
            for i in range(n):
                k = (d - 0.02) / n
                m.box(mat, (w - 0.012, 0.028, k - 0.006), (0, y - 0.014, -d / 2 + 0.01 + k * (i + 0.5)), bevel=0.003, color=(1, 0.86, 0.94)[(i + j) % 3])
        else:
            m.box(mat, (w - 0.012, 0.004, d - 0.012), (0, y - 0.002, 0), bevel=0, color=0.8)
        for z in (-1, 1):
            m.box("steel_dark", (w - 0.004, 0.04, 0.016), (0, y - 0.048 if mat == "timber" else y - 0.024, z * (d / 2 - 0.014)), bevel=0)
            for x in (-1, 1):
                sv.bolt(m, (x * (w / 2 - 0.03), y - 0.03, z * (d / 2 + 0.002)), rx(90 * z), 0.008)


def stall(m, seed, goods):
    """Shop counter: a wing panel across two drums, with an awning. Used from +Z."""
    g = np.random.default_rng(seed)
    for x, c in ((-1.0, "blue_grey"), (1.0, "red")):
        m.lathe(c, [(0, 0), (0.296, 0), (0.302, 0.008), (0.292, 0.02), (0.292, 0.27), (0.306, 0.285), (0.292, 0.3), (0.292, 0.56), (0.306, 0.575), (0.292, 0.59), (0.292, 0.83), (0.303, 0.842), (0.303, 0.86), (0, 0.86)], (x, 0, 0), seg=32, crease=50)
        m.box("steel_satin", (0.5, 0.006, 0.05), (x, 0.857, 0.2), bevel=0.001)
    edge = [(-1.75, -0.42), (1.6, -0.5), (1.8, 0.3), (-1.55, 0.42)]
    m.prism(PAINT, edge, 0.06, (0, 0.872, 0), color=paint(ORANGE))
    m.prism("steel_satin", [(x * 0.985, z * 0.95) for x, z in edge], 0.012, (0, 0.8605, 0))  # torn-off skin under it
    for x in (-1.45, -0.7, 0.05, 0.8, 1.5):  # rib lines and rivets of the wing it was
        m.box("steel_dark", (0.006, 0.0012, 0.66), (x, 0.9325, -0.05), ry(3), bevel=0)
        for k in range(6):
            m.lathe("steel_satin", [(0.006, 0.932), (0.004, 0.9345), (0, 0.9345)], (x + 0.03, 0, -0.32 + 0.11 * k), seg=6)
    if goods == "food":
        sv.crate_box(m, (-1.3, 0.932, 0.02), 6, (0.42, 0.16, 0.34), fill=("#A8301E", "#C2502A"), seed=1)
        sv.crate_box(m, (-0.82, 0.932, 0.0), -4, (0.42, 0.16, 0.34), fill=("#6E8A3A", "#8E9A3A"), seed=2)
        sv.crate_box(m, (-0.34, 0.932, 0.03), 3, (0.42, 0.16, 0.34), fill=("#C08A30", "#A8602A"), seed=3)
        sv.sack(m, (0.1, 0.932, -0.12), -8, "BEANS", seed=3, size=(0.28, 0.36, 0.2))
        pp.jar(m, (0.36, 0.932, -0.18), 10, "HONEY", glass=False)
        pp.jar(m, (0.48, 0.932, -0.14), -6, "CHUTNEY", "#7A3A1E")
        sv.can_food(m, (0.45, 0.932, 0.08), 4, 5, 3)
    elif goods == "papers":
        m.box("plastic", (0.5, 0.006, 0.36), (-0.75, 0.935, 0.05), bevel=0.001, color="#3A2A22")
        pp.clipboard(m, (-0.72, 0.938, 0.05), 6, "pat_crew")
        sv.avionics(m, (-1.3, 0.932, -0.06), 14, (0.33, 0.2, 0.32), GREEN, "STAMP", "glass")
        pp.bench_lamp(m, (-0.25, 0.932, -0.2), 20)
        for i, c in enumerate(("#6B2A22", "#2C4A5A", "#4A5236", "#6B2A22", "#3A3A3A")):
            pp.book(m, (0.12 + 0.035 * i, 0.932, -0.15), 0.03, 0.2, 0.15, c, "")
        pp.mug(m, (0.02, 0.932, 0.12), 30, "#C9C2B4")
        pp.toolbox(m, (0.5, 0.932, -0.02), -8, "#4C5A70")
    else:
        sv.row(m, g, -1.42, 0.78, 0.932, -0.06, 0.36, sv._parts(g), budget=8000)
    # till: a scale plate, a screen on a bent stand
    at = np.array([1.18, 0.932, -0.02])
    m.box("steel_satin", (0.3, 0.012, 0.2), at + [0, 0.006, 0], bevel=0.003)
    for s in (-1, 1):
        m.beam("steel_satin", at + [s * 0.06, 0.01, -0.06], at + [s * 0.06, 0.2, -0.012], 0.02, 0.008)
    r = rx(-14)
    sv.screen(m, "patch_till", (0.3, 0.18), at + [0, 0.2, 0.03], r, color=DARK, depth=0.04)
    m.tube("rubber", [at + [0.02, 0.16, -0.03], at + [0.05, 0.06, -0.12], at + [0.08, 0.004, -0.2], at + [0.1, -0.02, -0.42], at + [0.1, -0.3, -0.36], at + [0.06, -0.5, -0.24]], 0.006, 6)
    # awning on four poles, laced to a frame
    p0, p1 = (-0.56, 2.46), (0.62, 2.12)
    for x in (-1.78, 1.86):
        m.rod("steel", (x, 0.01, p0[0]), (x, p0[1], p0[0]), 0.022, seg=14, caps=True)
        m.cyl("steel_dark", 0.07, 0.012, (x, 0, p0[0]), seg=18)
        m.rod("steel", (x, p0[1] - 0.012, p0[0] - 0.03), (x, p1[1] - 0.012, p1[0]), 0.017, seg=12, caps=True)
        m.rod("steel", (x, 1.72, p0[0]), (x, 2.27, 0.1), 0.012, seg=10)
        for y, z in ((p0[1], p0[0]), (1.72, p0[0])):
            m.lathe("steel_dark", [(0.023, -0.03), (0.03, -0.03), (0.03, 0.03), (0.023, 0.03)], (x, y - 0.03, z), seg=14)
    for y, z in (p0[::-1], p1[::-1]):
        m.rod("steel", (-1.84, y - 0.012, z), (1.92, y - 0.012, z), 0.017, seg=12, caps=True)
        for x in (-1.84, 1.92):  # rubber ends
            m.rod("rubber", (x - 0.02, y - 0.012, z), (x + 0.02, y - 0.012, z), 0.021, seg=12, caps=True)
    m.rod("steel", (-1.78, 1.0, p0[0]), (1.86, 1.0, p0[0]), 0.014, seg=10)

    def cover(u, v):
        x = -1.78 + 3.64 * u
        y = p0[1] + (p1[1] - p0[1]) * v + 0.008 - 0.055 * math.sin(math.pi * v) * (0.5 + 0.5 * math.sin(math.pi * u) ** 0.5)
        return (x, y, p0[0] + (p1[0] - p0[0]) * v)
    stripes = [BLUE, CREAM]
    for i in range(12):  # sewn from strips, so the colours meet in a clean line
        m.sheet("cloth", lambda u, v, i=i: cover((i + u) / 12, v), 2, 8, color=_rgb(stripes[i % 2]) * (0.85 + 0.15 * g.random()), both=False)
        m.sheet("cloth", lambda u, v, i=i: (-1.78 + 3.64 * (i + u) / 12, p1[1] + 0.006 - v * (0.13 + 0.05 * math.sin(math.pi * u)), p1[0] + 0.02 + 0.012 * v * math.sin(9 * (i + u))), 4, 2, color=_rgb(stripes[i % 2]) * 0.9, both=False)
    for i in range(13):
        m.lathe("rubber", [(0.019, -0.006), (0.024, 0), (0.019, 0.006)], (-1.76 + 3.6 * i / 12, p0[1] - 0.012, p0[0]), rz(90), seg=10)
    m.collide((3.5, 0.95, 0.9), (0, 0.475, 0))
    for x in (-1.78, 1.86):
        m.collide((0.06, 2.4, 0.06), (x, 1.2, p0[0]))


for _n, _s, _k in (("pw_stall", 31, "parts"), ("pw_stall_food", 34, "food"), ("pw_stall_papers", 35, "papers"), ("pw_stall_b", 36, "parts")):
    stall(KIT.add(_n, sv.Lean(), 100), _s, _k)


def shelf(m, seed, goods="parts"):
    """Rack of odd things, 2.4 m wide, four levels. Front to +Z."""
    g = np.random.default_rng(seed)
    levels = (0.16, 0.78, 1.36, 1.92)
    rack(m, 2.4, 0.5, levels, 2.3, ("steel", "timber") if seed % 2 else ("timber", "steel"))
    src = sv._larder(g) if goods == "food" else sv._parts(g)
    for j, y in enumerate(levels):
        top = (levels + (2.6,))[j + 1] - 0.05
        sv.row(m, g, -1.14, 1.14, y, 0, top - y, src, budget=(500, 1500, 1500, 900)[j], food=goods == "food")
    m.box("paper", (0.16, 0.05, 0.001), (-0.7, 1.336 if seed % 2 else 1.312, 0.2445), bevel=0, color="#E6DFCE")
    m.text("plastic", "AS SEEN" if goods == "parts" else "FOOD", 0.03, (-0.7, 1.321 if seed % 2 else 1.297, 0.245), depth=0.0005, color=INK)
    m.collide((2.46, 2.3, 0.56), (0, 1.15, 0))


for _n, _s, _k in (("pw_shelf", 32, "parts"), ("pw_shelf_b", 43, "parts"), ("pw_shelf_c", 58, "parts"), ("pw_shelf_food", 61, "food")):
    shelf(KIT.add(_n, sv.Lean(), 100), _s, _k)


@piece(far=100)
def pw_job_board(m):
    """Job board: a hatch door with a screen let in, and the slips people have pinned up, each with its tag. Used from +Z."""
    for x in (-0.8, 0.8):
        m.box("rust", (0.07, 2.2, 0.07), (x, 1.1, -0.08), bevel=0.006)
        m.box("rust", (0.09, 0.05, 0.62), (x, 0.025, -0.02), bevel=0.006)
        for s in (-1, 1):
            m.beam("rust", (x, 0.05, -0.08 + s * 0.24), (x, 0.36, -0.08 + s * 0.03), 0.035)
        for y in (1.0, 1.95):
            m.box("steel_satin", (0.11, 0.07, 0.006), (x, y, 0.043), bevel=0.001)
            for s in (-1, 1):
                sv.bolt(m, (x + s * 0.035, y, 0.046), rx(90), 0.009)
    m.box("rust", (1.6, 0.05, 0.05), (0, 0.6, -0.08), bevel=0.004)
    m.box(PAINT, (1.9, 1.35, 0.08), (0, 1.5, 0), bevel=0.04, color=paint(GREEN))
    m.box(PAINT, (1.78, 1.23, 0.02), (0, 1.5, -0.042), bevel=0.01, color=paint(GREEN, 0.7))
    for y in (1.2, 1.8):  # its ribs behind
        m.box("steel_dark", (1.7, 0.05, 0.035), (0, y, -0.06), bevel=0.004)
    sv.screen(m, "patch_jobs", (0.87, 0.6), (-0.36, 1.42, 0.075), color=DARK, depth=0.045)
    m.tube("rubber", [(-0.36, 1.1, -0.05), (-0.36, 1.02, -0.09), (-0.6, 0.8, -0.12), (-0.77, 0.6, -0.12), (-0.77, 0.06, -0.12), (-0.77, 0.012, -0.35)], 0.009, 6)
    m.box("timber", (0.6, 0.78, 0.018), (0.54, 1.45, 0.047), bevel=0.004)
    for i, slip in enumerate(("cut", "pilot", "dues", "salv", "paint", "music", "kid", "teach", "part")):
        x, y, q = 0.355 + 0.185 * (i % 3), 1.695 - 0.245 * (i // 3), rz((-2, 1.5, 3, 0.5, -2.5, 1, -1, 2, -1.5)[i])
        m.printed("patchwork", "w_" + slip, (x, y, 0.0562), q, pins=i)
        c = np.array([x, y, 0.066]) + q @ np.array([0.062, 0.094, 0])  # its tag
        m.lathe("steel_satin", [(0.016, -0.009), (0.016, 0.0015), (0, 0.0015)], c, rx(90), seg=14, color="#C09A50")
        m.text("plastic", str(i + 1), 0.017, c + [0, -0.0085, 0.0018], depth=0.0003, color=INK)
    hand(m, "WORK GOING", 0.17, (0, 1.93, 0.04), seed=2)
    m.collide((1.9, 2.2, 0.3), (0, 1.1, -0.02))


def bunk(m, seed, cloths=(BLUE, ORANGE)):
    """Two-high bunk, 2 m along X, open to +Z, ladder at the +X end."""
    for x in (-1.0, 1.0):
        for z in (-0.42, 0.42):
            m.box("timber", (0.07, 1.95, 0.07), (x, 0.985, z), bevel=0.006)
            m.box("steel_satin", (0.082, 0.05, 0.082), (x, 0.025, z), bevel=0.003)
        for y in (0.34, 0.62, 1.34, 1.62):
            m.box("timber", (0.03, 0.12, 0.77), (x, y, 0), bevel=0.004)
    for j, y in enumerate((0.45, 1.45)):
        for z in (-0.425, 0.425):
            m.box("timber", (1.93, 0.13, 0.03), (0, y - 0.09, z), bevel=0.004)
            for s in (-1, 1):
                m.box("steel_satin", (0.05, 0.08, 0.004), (s * 0.93, y - 0.09, z + np.sign(z) * 0.0165), bevel=0.001)
                for k in (-0.02, 0.02):
                    sv.bolt(m, (s * 0.93, y - 0.09 + k, z + np.sign(z) * 0.0185), rx(90 * np.sign(z)), 0.006)
        for i in range(9):
            m.box("timber_pale", (0.09, 0.018, 0.82), (-0.88 + 0.22 * i, y - 0.04, 0), bevel=0.002, color=0.85 + 0.03 * (i % 4))
        sv.bedding(m, (0, y - 0.031, 0), 0, 1.88, 0.78, cloths[j], seed=seed + j, slept=(seed + j) % 2 == 0)
    m.box("timber", (1.2, 0.07, 0.025), (-0.33, 1.68, 0.424), bevel=0.004)  # keeps the top sleeper in
    m.box("timber", (0.05, 0.38, 0.025), (0.25, 1.525, 0.447), bevel=0)
    for x in (0.55, 0.95):  # ladder hung over the rail
        m.box("steel_satin", (0.03, 1.72, 0.012), (x, 0.86, 0.478), bevel=0.002)
        m.box("steel_satin", (0.03, 0.012, 0.055), (x, 1.44, 0.453), bevel=0.002)
        m.box("rubber", (0.036, 0.02, 0.03), (x, 0.01, 0.478), bevel=0.003)
    for i in range(5):
        m.rod("steel_satin", (0.55, 0.28 + 0.28 * i, 0.478), (0.95, 0.28 + 0.28 * i, 0.478), 0.013, seg=12)
    m.box("plastic", (0.05, 0.09, 0.05), (-0.945, 1.05, -0.36), bevel=0.008, color=DARK)  # reading lamp
    m.lathe("lamp_warm", [(0.016, 0), (0.02, -0.02), (0, -0.026)][::-1], (-0.94, 1.008, -0.36), seg=12, color=0.3)
    m.collide((2.07, 1.96, 0.92), (0, 0.98, 0))


bunk(KIT.add("pw_bunk", sv.Lean(), 80), 0)
bunk(KIT.add("pw_bunk_b", sv.Lean(), 80), 5, (GREEN, RED))


@piece(far=80)
def pw_table(m):
    """Cable drum table with four odd stools."""
    q = np.linspace(0, 2 * math.pi, 40, endpoint=False)
    for y, r in ((0.7, 0.75), (0, 0.6)):  # boards of a cable drum, clamped by a steel tyre
        for i in range(7):
            a, b = -r + 2 * r * i / 7, -r + 2 * r * (i + 1) / 7
            xs = np.linspace(a + 0.003, b - 0.003, 7 if i in (0, 6) else 4)
            top = [(x, math.sqrt(max(r * r - x * x, 0))) for x in xs]
            m.prism("timber", top + [(x, -z) for x, z in top[::-1]], 0.055, (0, y + (0 if y else 0.004), 0), color=(1, 0.86, 0.95, 0.8, 0.98, 0.88, 1)[i])
        m.lathe("steel_satin", [(r - 0.004, y + 0.006), (r + 0.004, y + 0.006), (r + 0.004, y + 0.05), (r - 0.004, y + 0.05)], seg=32, color=0.7)
    m.lathe("timber_dark", [(0.28, 0.058), (0.28, 0.7)], seg=20)
    for y in (0.16, 0.6):
        m.lathe("steel_satin", [(0.27, y - 0.02), (0.285, y - 0.02), (0.285, y + 0.02), (0.27, y + 0.02)][1:3], seg=20, color=0.6)
    for a in range(4):
        sv.bolt(m, (0.2 * math.cos(a * 1.571 + 0.4), 0.755, 0.2 * math.sin(a * 1.571 + 0.4)), r=0.013)
    m.cyl("steel_satin", 0.05, 0.004, (0, 0.755, 0), seg=20, color=0.7)
    pp.mug(m, (0.24, 0.755, 0.34), 30, "#2F5A5C")
    pp.mug(m, (-0.4, 0.755, -0.12), 200, "#C9C2B4")
    pp.plate(m, (-0.36, 0.755, 0.2), 0, "#CFC8BA", 0.11)
    m.rod("steel_clean", (-0.47, 0.763, 0.1), (-0.46, 0.763, 0.28), 0.0035, seg=6, caps=True)
    pp.jar(m, (0.04, 0.755, -0.16), 160, "SALT", "#D8D2C4", h=0.1, r=0.035)
    sv.solid_round(m, ((0.75, 0, 0.755),))
    for i, c in enumerate((ORANGE, CREAM, BLUE, GREEN)):
        at = ry(90 * i + 45) @ np.array([1.12, 0, 0])
        sv.stool(m, at, 20 * i, c)
        m.collide((0.36, 0.48, 0.36), at + [0, 0.24, 0])


@piece(far=80)
def pw_galley(m):
    """Galley front 3.2 m wide: stove, sink, cupboards, hanging mugs. Faces +Z. It stands by itself: the top
    cupboards are carried by the back panel."""
    white, green = "#D8D0C2", "#1F4A38"
    m.box("steel_dark", (3.14, 0.09, 0.5), (0, 0.045, -0.04), bevel=0)
    m.box("satin", (3.2, 0.79, 0.565), (0, 0.485, -0.0225), bevel=0, skip="+y", color=_rgb(white))
    # top, cut round the sink
    a, b, c, d = 0.5, 1.0, -0.16, 0.2
    for x0, x1, z0, z1 in ((-1.62, a, -0.31, 0.33), (b, 1.62, -0.31, 0.33), (a, b, -0.31, c), (a, b, d, 0.33)):
        m.slab("steel_satin", x0, x1, 0.88, 0.92, z0, z1, bevel=0)
    m.box("steel_clean", (3.24, 0.03, 0.004), (0, 0.9, 0.332), bevel=0.001)
    pp.sink(m, (0.75, 0.92, 0.02), 0, 0.5, 0.36, 0.17)
    pp.tap(m, (0.75, 0.92, -0.225), 0)
    pp.hob(m, (-0.95, 0.92, 0.03), 0, 0.6, 0.46)
    for i in range(4):  # doors off four different ships
        x, col = -1.2 + 0.8 * i, (green, green, ORANGE, green)[i]
        m.box("black", (0.78, 0.76, 0.004), (x, 0.49, 0.2605), bevel=0)
        m.box("satin", (0.764, 0.744, 0.022), (x, 0.49, 0.273), bevel=0.005, color=_rgb(col))
        m.box("satin", (0.6, 0.5, 0.004), (x, 0.44, 0.285), bevel=0.002, color=_rgb(col) * 0.85)
        s = 1 if i % 2 == 0 else -1
        sv.grip(m, (x + s * 0.3, 0.6, 0.284), (x + s * 0.3, 0.76, 0.284), (0, 0, 0.034), r=0.007)
        for y in (0.22, 0.76):
            m.rod("steel_satin", (x - s * 0.385, y - 0.035, 0.286), (x - s * 0.385, y + 0.035, 0.286), 0.007, seg=10, caps=True)
    # back panel and what hangs on it
    m.box("steel_satin", (3.2, 1.36, 0.02), (0, 1.58, -0.31), bevel=0, color=0.8)
    for x in (-0.8, 0, 0.8):
        m.box("steel_dark", (0.004, 0.72, 0.002), (x, 1.28, -0.2995), bevel=0)
    m.box("satin", (3.2, 0.6, 0.3), (0, 1.95, -0.15), bevel=0.006, color=_rgb(white))
    for i in range(4):
        x = -1.2 + 0.8 * i
        m.box("black", (0.78, 0.565, 0.003), (x, 1.95, 0.0005), bevel=0)
        m.box("satin", (0.77, 0.555, 0.018), (x, 1.95, 0.0105), bevel=0.004, color=_rgb(white if i != 1 else "#8B9384"))
        s = 1 if i % 2 == 0 else -1
        m.box("steel_clean", (0.012, 0.09, 0.016), (x + s * 0.34, 1.75, 0.026), bevel=0.003)
        for y in (1.74, 2.16):
            m.rod("steel_satin", (x - s * 0.386, y - 0.03, 0.02), (x - s * 0.386, y + 0.03, 0.02), 0.006, seg=8, caps=True)
    m.rod("steel_clean", (-1.45, 1.52, -0.19), (0.1, 1.52, -0.19), 0.007, seg=10, caps=True)
    for x in (-1.45, 0.1):
        m.sphere("steel_clean", 0.012, (x, 1.52, -0.19), seg=10, rings=6)
    for x in (-1.4, -0.68, 0.05):
        m.beam("steel_clean", (x, 1.52, -0.19), (x, 1.66, -0.19), 0.01)
    for i in range(6):
        x = -1.28 + 0.24 * i
        m.tube("steel_clean", [(x, 1.53, -0.19), (x + 0.012, 1.522, -0.178), (x + 0.012, 1.49, -0.17), (x, 1.478, -0.172), (x - 0.01, 1.488, -0.176)], 0.003, 5, caps=False)
        pp.mug(m, (x + 0.02, 1.405, -0.18), 180, ("#2F5A5C", "#C9C2B4", "#B9502A")[i % 3], tilt=rz(-12))
    pp.kettle(m, (-1.1, 0.928, -0.07), 20)
    m.lathe("steel_satin", [(0, 0.002), (0.1, 0), (0.11, 0.008), (0.112, 0.13), (0.116, 0.134), (0.108, 0.132), (0.104, 0.02), (0, 0.016)], (-0.79, 0.928, 0.12), seg=30, crease=50)
    m.tube("steel_satin", [(-0.68, 1.04, 0.13), (-0.6, 1.05, 0.15), (-0.5, 1.05, 0.18)], 0.009, 8)
    m.box("timber_pale", (0.36, 0.02, 0.24), (0.0, 0.93, 0.06), ry(6), bevel=0.004)
    m.beam("steel_clean", (0.03, 0.944, 0.05), (0.16, 0.944, 0.09), 0.003, 0.03)
    m.beam("plastic", (-0.07, 0.946, 0.02), (0.03, 0.946, 0.05), 0.014, 0.024, bevel=0.004, color=INK)
    for i, (n, f) in enumerate((("TEA", "#3A2A18"), ("SALT", "#D8D2C4"), ("SUGAR", "#C9A878"))):
        pp.jar(m, (1.18 + 0.13 * i, 0.92, -0.2), 5 * i, n, f)
    pp.rag(m, (1.35, 0.92, 0.12), 20, "#7E8E90")
    m.box("steel_satin", (2.6, 0.02, 0.05), (0, 1.64, -0.05), bevel=0.002)
    m.box("lamp_warm", (2.5, 0.006, 0.03), (0, 1.629, -0.05), bevel=0, color=0.6)
    m.collide((3.24, 0.92, 0.66), (0, 0.46, 0)).collide((3.2, 0.62, 0.34), (0, 1.95, -0.15))


@piece(far=100)
def pw_reactor(m):
    """Grown power pod in a rib cage, wired to things it was never meant to run. Panel to +Z."""
    m.lathe("steel_dark", [(0, 0), (1.0, 0), (1.03, 0.02), (1.03, 0.09), (1.0, 0.11), (1.0, 0.3), (0.95, 0.35), (0.6, 0.35), (0.52, 0.42), (0.42, 0.42)], seg=44)
    for a in range(14):
        t = a * 2 * math.pi / 14
        sv.bolt(m, (0.973 * math.cos(t), 0.324, 0.973 * math.sin(t)), align_y((math.cos(t), 1, math.sin(t))), r=0.018)
    # the pod: amber body, darker veins and growth rings, held top and bottom in cups
    ang = np.linspace(-math.pi / 2, math.pi / 2, 21)
    m.lathe("pane_amber", np.column_stack([np.maximum(0.55 * np.cos(ang), 0), 1.45 + 0.72 * np.sin(ang)]), seg=40, crease=80)
    for i in range(9):
        t0 = 2 * math.pi * i / 9
        pts = [((0.555 * math.cos(s)) * math.cos(t0 + 0.35 * math.sin(2 * s + i)), 1.45 + 0.727 * math.sin(s), (0.555 * math.cos(s)) * math.sin(t0 + 0.35 * math.sin(2 * s + i))) for s in np.linspace(-1.2, 1.2, 14)]
        m.tube("plastic", pts, 0.012, 6, color="#5A2E14")
    for s in (-0.75, -0.2, 0.42, 0.85):
        m.lathe("plastic", [(0.552 * math.cos(s) - 0.002, 1.45 + 0.722 * math.sin(s) - 0.012), (0.562 * math.cos(s), 1.45 + 0.725 * math.sin(s)), (0.552 * math.cos(s) - 0.002, 1.45 + 0.722 * math.sin(s) + 0.012)], seg=40, color="#6A3A18", crease=80)
    m.lathe("lamp_amber", [(0.36, 0.0), (0.38, 0.012), (0.36, 0.024)], (0, 0.75, 0), seg=36, color=0.3)
    m.lathe("steel_dark", [(0.42, 0.4), (0.46, 0.44), (0.4, 0.78), (0.36, 0.8)], seg=36)
    for i in range(7):
        q = ry(360 / 7 * i + 25)
        pts = sv.smooth_path([(0.85, 0.3), (1.0, 0.9), (0.95, 1.6), (0.65, 2.3), (0.2, 2.65)], 3)
        m.tube(PAINT, [q @ np.array([r, y, 0]) for r, y in pts], 0.09, seg=10, color=paint(BONE))
        m.lathe("steel_dark", [(0.09, -0.02), (0.15, -0.02), (0.15, 0.03), (0.1, 0.05)], q @ np.array([0.86, 0.36, 0]), q, seg=18)
        for y in (0.9, 1.6):  # clamps, with a hoop of pipe between them
            k = np.interp(y, [0.3, 0.9, 1.6, 2.3], [0.85, 1.0, 0.95, 0.65])
            m.lathe("steel_satin", [(0.092, -0.025), (0.102, -0.025), (0.102, 0.025), (0.092, 0.025)], q @ np.array([k, y, 0]), q, seg=16)
    t = np.linspace(0, 2 * math.pi, 45)
    for y, r in ((0.9, 1.1), (1.6, 1.05)):
        m.tube("steel_satin", np.column_stack([r * np.cos(t), 0 * t + y, r * np.sin(t)]), 0.018, 8, caps=False)
    m.lathe(PAINT, [(0.0, 2.5), (0.3, 2.48), (0.36, 2.56), (0.36, 2.8), (0.3, 2.86), (0.12, 2.88), (0, 2.88)], seg=32, color=paint("#9C5C38"), crease=50)
    m.lathe("steel_dark", [(0.12, 2.1), (0.34, 2.08), (0.3, 2.28), (0.12, 2.52), (0, 2.52)], seg=32)
    for a in range(8):
        sv.bolt(m, (0.365 * math.cos(a * 0.785), 2.68, 0.365 * math.sin(a * 0.785)), ry(-45 * a) @ rz(-90), 0.014)
    # panel
    m.box("steel_dark", (0.5, 0.95, 0.2), (0, 0.62, 1.12), bevel=0.01)
    r = rx(-12)
    sv.screen(m, "patch_power", (0.36, 0.26), (0, 1.2, 1.2), r, "plastic", DARK)
    m.box("steel_satin", (0.12, 0.12, 0.12), (0, 1.08, 1.13), bevel=0.004)
    sv.dial(m, (-0.13, 0.86, 1.22), r=0.055, needle=60)
    sv.dial(m, (0.03, 0.86, 1.22), r=0.055, needle=-20)
    m.box("plastic", (0.1, 0.17, 0.02), (0.17, 0.84, 1.225), bevel=0.003, color=OCHRE)
    m.beam("plastic", (0.17, 0.82, 1.23), (0.17, 0.9, 1.3), 0.024, 0.02, bevel=0.004, color=RED)
    m.box("steel_dark", (0.06, 0.05, 0.16), (0.0, 0.3, 1.02), bevel=0)
    # leads: from glands on the plinth, along the floor, into three boxes
    for a, c, l, name in ((20, "red", 1.75, "HALL"), (150, "yellow", 1.7, "LAMPS"), (250, "blue_grey", 1.72, "DECK")):
        q = ry(a)
        m.lathe("steel_satin", [(0.05, 0), (0.09, 0), (0.09, 0.02), (0.07, 0.05), (0.05, 0.05)], q @ np.array([0.985, 0.2, 0]), q @ rz(-90), seg=18)
        m.tube(c, [q @ v for v in sv.smooth_path([(0.98, 0.2, 0), (1.14, 0.19, 0), (1.25, 0.1, 0.02), (1.36, 0.055, 0.04), (l - 0.2, 0.05, 0.03), (l - 0.1, 0.08, 0), (l, 0.09, 0)], 5)], 0.045, seg=12)
        sv.junction(m, q @ np.array([l + 0.08, 0, 0]), a - 90, (GREY, OCHRE, GREEN)[a % 3], name, 1)
        m.collide((0.34, 0.2, 0.24), q @ np.array([l + 0.08, 0.1, 0]), ry(a - 90))
    m.collide((1.9, 2.8, 1.9), (0, 1.4, 0)).collide((0.5, 1.4, 0.25), (0, 0.7, 1.12))


@piece(far=120)
def pw_engine_stand(m):
    """Rocket engine on a yellow cradle, nozzle to +X."""
    for x in (-1.0, -0.4):
        for s in (-1, 1):
            m.beam("yellow", (x, 0.03, s * 0.75), (x, 0.98, s * 0.4), 0.09, bevel=0.006)
            m.box("yellow", (0.2, 0.03, 0.2), (x, 0.015, s * 0.77), bevel=0.004)
            for k in (-0.065, 0.065):
                sv.bolt(m, (x + k, 0.03, s * 0.83), r=0.014)
            m.box("yellow", (0.012, 0.22, 0.24), (x + 0.05, 0.14, s * 0.68), bevel=0)
        m.box("yellow", (0.085, 0.085, 1.4), (x, 0.13, 0), bevel=0.006)
        # saddle the engine lies in, and the strap over it
        t = np.radians(np.linspace(205, 335, 13))
        R = 0.52
        m.prism("yellow", [(R * math.cos(a), R * math.sin(a)) for a in t] + [((R + 0.09) * math.cos(a), (R + 0.09) * math.sin(a)) for a in t[::-1]], 0.085, (x + 0.0425, 1.4, 0), np.column_stack([(0, 0, 1), (-1, 0, 0), (0, 1, 0)]).astype(float))
        t = np.linspace(-0.55, math.pi + 0.55, 22)
        for a, b in zip(t, t[1:]):
            q = (a + b) / 2
            m.box("steel_satin", (0.05, 0.006, R * (b - a) * 1.06), (x, 1.4 + (R + 0.003) * math.sin(q), (R + 0.003) * math.cos(q)), rx(-math.degrees(q) + 90) , bevel=0, color=0.8)
        m.box("steel_satin", (0.09, 0.05, 0.05), (x, 1.4 + R + 0.02, 0.1), rx(11), bevel=0.004)
    m.box("yellow", (1.62, 0.08, 0.08), (-0.2, 0.13, 0), bevel=0.006)
    m.box("yellow", (0.085, 0.085, 1.3), (0.62, 0.13, 0), bevel=0.006)  # foot under the bell, or it would tip
    for s in (-1, 1):
        m.box("yellow", (0.16, 0.09, 0.16), (0.62, 0.045, s * 0.57), bevel=0.004)
        m.beam("yellow", (0.62, 0.16, s * 0.1), (-0.36, 0.72, s * 0.44), 0.06)
    at, r = np.array([-1.3, 1.4, 0]), rz(-90)
    m.lathe("steel", [(0, 0), (0.36, 0.0), (0.42, 0.03), (0.44, 0.08), (0.5, 0.2), (0.515, 0.24), (0.515, 0.32), (0.5, 0.34), (0.5, 0.86), (0.515, 0.88), (0.515, 0.94), (0.5, 0.96), (0.43, 1.1), (0.32, 1.25), (0.25, 1.36), (0.235, 1.45), (0.26, 1.5)], at, r, seg=48, crease=40)
    m.lathe("steel_dark", [(0.25, 1.42), (0.36, 1.42), (0.36, 1.47), (0.25, 1.47)], at, r, seg=40)
    bell = [(0.24, 1.46), (0.29, 1.56), (0.38, 1.72), (0.5, 1.95), (0.61, 2.22), (0.71, 2.5), (0.8, 2.8)]
    m.lathe("rust", bell, at, r, seg=48, crease=70)
    m.lathe("black", [(a - 0.018, y) for a, y in bell][::-1] + [(0, 1.46)], at, r, seg=48, crease=70)
    m.lathe("rust", [(0.78, 2.79), (0.82, 2.79), (0.82, 2.82), (0.782, 2.82)], at, r, seg=48)
    for y, k in ((1.9, 0.478), (2.2, 0.602), (2.5, 0.71)):
        m.lathe("steel_dark", [(k, y - 0.015), (k + 0.02, y), (k + 0.003, y + 0.015)], at, r, seg=48)
    for a in range(12):
        t = math.radians(30 * a + 15)
        sv.bolt(m, at + [1.47, 0.32 * math.cos(t), 0.32 * math.sin(t)], r, 0.014)
    # pump, plumbing and gimbal on the blind end
    m.lathe("steel_dark", [(0, -0.22), (0.05, -0.22), (0.06, -0.12), (0.16, -0.08), (0.2, 0.0)], at, r, seg=24)
    for a, c in ((0, "gold_foil"), (75, "steel_satin"), (150, "gold_foil"), (215, "steel_satin"), (290, "gold_foil")):
        q = rx(a + 20)
        path = sv.smooth_path([(0.12, 0.40, 0), (0.12, 0.56, 0), (0.2, 0.6, 0), (0.62, 0.6, 0), (1.08, 0.6, 0), (1.3, 0.52, 0), (1.44, 0.42, 0), (1.445, 0.3, 0)], 3)
        m.tube(c, [at + q @ v for v in path], 0.024, seg=10)
        for x in (0.3, 0.9):
            m.box("steel_satin", (0.03, 0.09, 0.062), at + q @ np.array([x, 0.58, 0]), q, bevel=0.003)
    m.box(PAINT, (0.34, 0.2, 0.26), at + [0.62, 0.62, 0.0], bevel=0.015, color=paint(GREEN))
    m.box("steel_satin", (0.26, 0.05, 0.2), at + [0.62, 0.515, 0], bevel=0.003)
    m.box("paper", (0.16, 0.07, 0.001), at + [0.62, 0.63, 0.1307], bevel=0, color="#E6DFCE")
    m.text("plastic", "RUNS", 0.045, at + [0.62, 0.61, 0.1313], depth=0.0006, color=INK)
    m.collide((1.8, 0.8, 1.6), (-0.2, 0.4, 0))
    sv.solid_round(m, ((0.62, -1.3, 0.1), (0.5, 0.1, 0.7), (0.8, 0.7, 1.5)), (0, 1.4, 0), rz(-90))


@piece(far=120)
def pw_cage(m):
    """Locked parts cage, 3.4 x 1.2 x 2.2 m, a hinged gate in the +Z side."""
    g = np.random.default_rng(12)
    m.box("steel_dark", (3.4, 0.06, 1.2), (0, 0.05, 0), bevel=0.006)
    for x in (-1.5, 0, 1.5):
        m.box("steel_dark", (0.12, 0.02, 1.1), (x, 0.01, 0), bevel=0)
    for x in (-1.68, 1.68):
        for z in (-0.58, 0.58):
            m.box("steel_dark", (0.05, 2.12, 0.05), (x, 1.14, z), bevel=0.004)
    for y in (0.75, 1.45):
        m.box("steel", (3.3, 0.02, 0.85), (0, y - 0.01, -0.13), bevel=0, color=0.8)
        for z in (-0.54, 0.29):
            m.box("steel_dark", (3.32, 0.045, 0.016), (0, y - 0.032, z), bevel=0)
        for x in (-1.1, 0, 1.1):
            m.box("steel_dark", (0.03, 0.03, 0.84), (x, y - 0.035, -0.13), bevel=0)
            m.box("steel_dark", (0.025, 0.72, 0.025), (x, y - 0.38, -0.54), bevel=0)
    src = sv._parts(g)
    for y in (0.08, 0.75, 1.45):
        sv.row(m, g, -1.58, 1.58, y, -0.1, 0.62, src, gap=0.05, budget=2400 if y > 0.1 else 1200)
    m.box("orange", (3.4, 0.05, 1.2), (0, 2.215, 0), bevel=0.006)
    n = 24
    for i in range(1, n):
        x = -1.68 + 3.36 * i / n
        m.rod("steel", (x, 0.08, -0.58), (x, 2.2, -0.58), 0.008, seg=5)
        if not -0.5 < x < 0.5:
            m.rod("steel", (x, 0.08, 0.58), (x, 2.2, 0.58), 0.008, seg=5)
    for s in (-1, 1):
        for i in range(1, 8):
            z = -0.58 + 1.16 * i / 8
            m.rod("steel", (s * 1.68, 0.08, z), (s * 1.68, 2.2, z), 0.008, seg=5)
        for y in (0.75, 1.45):
            m.box("steel_dark", (0.012, 0.03, 1.12), (s * 1.68, y, 0), bevel=0)
    for y in (0.75, 1.45):
        m.box("steel_dark", (3.32, 0.03, 0.012), (0, y, -0.58), bevel=0)
        for s in (-1, 1):
            m.box("steel_dark", (1.18, 0.03, 0.012), (s * 1.09, y, 0.58), bevel=0)
    # gate
    for x in (-0.5, 0.5):
        m.box("steel_dark", (0.04, 2.1, 0.04), (x, 1.135, 0.58), bevel=0.004)
    for x in (-0.455, 0.455):
        m.box("yellow", (0.035, 2.04, 0.03), (x, 1.14, 0.59), bevel=0.003)
    for y in (0.135, 1.1, 2.145):
        m.box("yellow", (0.88, 0.035, 0.03), (0, y, 0.59), bevel=0.003)
    for i in range(1, 7):
        x = -0.44 + 0.88 * i / 7
        m.rod("steel", (x, 0.14, 0.59), (x, 2.14, 0.59), 0.008, seg=8)
    for y in (0.4, 1.85):
        m.rod("steel_satin", (-0.478, y - 0.06, 0.612), (-0.478, y + 0.06, 0.612), 0.012, seg=12, caps=True)
        for s in (-1, 1):
            m.box("steel_satin", (0.05, 0.05, 0.006), (-0.478 + s * 0.026, y + s * 0.025, 0.606), bevel=0)
    m.box("steel_satin", (0.17, 0.05, 0.008), (0.46, 1.1, 0.61), bevel=0.002)
    t = np.linspace(0, math.pi, 9)
    m.tube("steel_clean", [(0.5 + 0.02 * math.cos(a), 1.075 + 0.028 * math.sin(a), 0.628) for a in t], 0.0045, 6)
    m.box("steel_satin", (0.062, 0.056, 0.026), (0.5, 1.048, 0.628), bevel=0.005, color="#C09A50")
    m.cyl("black", 0.005, 0.0006, (0.5, 1.04, 0.641), rx(90), seg=10)
    m.box("paper", (0.24, 0.07, 0.002), (0, 1.1, 0.606), bevel=0, color="#B8923A")
    m.text("plastic", "ASK FIRST", 0.036, (0, 1.083, 0.6072), depth=0.0006, color=INK)
    m.collide((3.4, 2.24, 1.2), (0, 1.12, 0))


@piece(far=80)
def pw_lamps(m):
    """String of odd bulbs, 6 m along X, hung from its ends at y=0."""
    sv.lamp_string(m, (-3, 0, 0), (3, 0, 0), 0.5)


def console(m, pages=("patch_wheel", "patch_deck", "patch_air"), seed=6):
    """Control desk from three cockpits, 3 m wide. Used from +Z, looking out over the top to -Z."""
    g = np.random.default_rng(seed)
    cols = (paint(GREY), paint(GREEN), paint("#8C8E90"))
    # three pedestals with knee room between, bolted to a common skid
    for z in (-0.24, 0.2):
        m.box("steel_dark", (2.96, 0.05, 0.05), (0, 0.025, z), bevel=0.004)
    for x, w in ((-1.33, 0.34), (-0.3, 0.3), (1.33, 0.34)):
        m.box(PAINT, (w, 0.72, 0.5), (x, 0.41, -0.02), bevel=0.012, color=cols[int(abs(x) > 1 and x > 0)])
        m.box("steel_dark", (w - 0.05, 0.6, 0.006), (x, 0.41, 0.2325), bevel=0.002)
        for s in (-1, 1):
            for y in (0.15, 0.67):
                m.cyl("steel_clean", 0.008, 0.004, (x + s * (w / 2 - 0.045), y, 0.2355), rx(90), seg=8)
        for k in range(5):
            m.box("black", (w * 0.5, 0.009, 0.007), (x, 0.22 + 0.025 * k, 0.2362), bevel=0)
            m.box("black", (w * 0.6, 0.009, 0.007), (x, 0.4 + 0.03 * k, -0.271), bevel=0)
    m.box(PAINT, (2.96, 0.5, 0.012), (0, 0.5, -0.25), bevel=0.003, color=paint(DARK))
    # desk: three plates that nearly match
    r = rx(10)
    p = lambda x, y, z: np.array([0, 0.8, 0.03]) + r @ np.array([x, y, z])
    for x0, x1, c in ((-1.52, -0.62, GREY), (-0.61, 0.5, DARK), (0.51, 1.52, "#8C8E90")):
        m.box(PAINT, (x1 - x0, 0.045, 0.74), p((x0 + x1) / 2, 0, 0), r, bevel=0.008, color=paint(c, 0.55))
    m.box("steel_satin", (3.05, 0.055, 0.014), p(0, 0, 0.375), r, bevel=0.003)
    for x in (-0.615, 0.505):
        sv.weld(m, p(x, 0.022, -0.35), p(x, 0.022, 0.35), 0.007)
    q = rx(-16)
    for (x, w), name, c in zip(((-1.06, 0.68), (-0.06, 0.86), (1.0, 0.72)), pages, (DARK, "#3A3F3A", BLUE)):
        sv.screen(m, name, (w, 0.36), (x, 1.13, -0.15), q, color=c)
        for s in (-1, 1):
            m.beam("steel_satin", (x + s * w * 0.3, 0.8, -0.19), (x + s * w * 0.3, 1.13, -0.2), 0.035, 0.012)
        m.tube("rubber", sv.smooth_path([(x, 1.0, -0.2), (x + 0.04, 0.95, -0.29), (x + 0.06, 0.8, -0.32), (x + 0.02, 0.6, -0.3), (x, 0.52, -0.25)], 4), 0.012, 7)
    y = 0.0225
    # keyboard in the middle, switch rows and knobs on the wings, a throttle quadrant
    m.box("plastic", (0.44, 0.016, 0.15), p(-0.06, y + 0.008, 0.2), r, bevel=0.004, color="#1B1D1F")
    for i in range(4):
        for k in range(12):
            m.box("plastic", (0.027, 0.006, 0.026), p(-0.06 - 0.187 + 0.034 * k, y + 0.019, 0.148 + 0.034 * i), r, bevel=0, color="#4A4E52" if (i * 7 + k) % 11 else ORANGE)
    for x0 in (-1.3, 0.72):
        m.box("steel_satin", (0.56, 0.004, 0.25), p(x0 + 0.24, y + 0.002, 0.17), r, bevel=0.001, color=0.5)
        for i in range(8):
            up = 14 if g.random() < 0.6 else -14
            at = p(x0 + 0.068 * i, y + 0.004, 0.1)
            m.cyl("steel_satin", 0.009, 0.005, at, r, seg=10)
            m.cyl("steel_clean", 0.003, 0.022, at, r @ rx(up), seg=6, r2=0.0045)
            c = ["#9A3B2C", "#B8923A", "#C9C2B4", "#2F5A5C"][int(g.integers(4))]
            m.box("plastic", (0.026, 0.012, 0.026), p(x0 + 0.068 * i, y + 0.01, 0.16), r, bevel=0.003, color=c)
            m.box("paper", (0.034, 0.0006, 0.009), p(x0 + 0.068 * i, y + 0.0043, 0.13), r, bevel=0, color="#C9C2B4")
        for i in range(4):
            at = p(x0 + 0.05 + 0.13 * i, y + 0.004, 0.24)
            m.lathe("plastic", [(0.024, 0), (0.022, 0.018), (0.018, 0.02), (0, 0.02)], at, r, seg=18, color=INK)
            m.box("paper", (0.003, 0.0008, 0.016), at + r @ np.array([0, 0.0205, -0.008]), r, bevel=0)
    m.box("plastic", (0.16, 0.05, 0.22), p(0.36, y + 0.025, 0.16), r, bevel=0.008, color=DARK)
    for i, a in enumerate((25, 5)):
        x = 0.33 + 0.06 * i
        m.box("black", (0.012, 0.008, 0.18), p(x, y + 0.048, 0.16), r, bevel=0)
        e = p(x, y + 0.03, 0.16)
        m.beam("steel_clean", e, e + r @ rx(a) @ np.array([0, 0.11, 0]), 0.008)
        m.box("plastic", (0.036, 0.03, 0.03), e + r @ rx(a) @ np.array([0, 0.12, 0]), r @ rx(a), bevel=0.007, color=(RED, INK)[i])
    pp.mug(m, p(-0.5, y, 0.2), 40, "#B9502A", tilt=r)
    m.collide((3.04, 1.2, 0.75), (0, 0.6, 0))


console(KIT.add("pw_console", sv.Lean(), 120))
for _n, _p in (("ledger", ("patch_scale", "patch_ledger", "patch_till")), ("watch", ("patch_air", "patch_mouth", "patch_power")),
               ("relay", ("patch_dish", "patch_relay", "patch_power")), ("weather", ("patch_wind", "patch_cone", "patch_line"))):
    console(KIT.add(f"pw_console_{_n}", sv.Lean(), 120), _p, len(_n))


def seat(m, color=RED):
    """Pilot's seat on a pedestal, facing -Z, 0.62 m wide."""
    c = _rgb(color) / _rgb("#6B452F")
    m.lathe("steel_dark", [(0, 0), (0.24, 0), (0.25, 0.01), (0.24, 0.025), (0.09, 0.05), (0.07, 0.07), (0.07, 0.32), (0, 0.32)], seg=28, crease=50)
    for a in range(6):
        sv.bolt(m, (0.2 * math.cos(a * 1.047), 0.031, 0.2 * math.sin(a * 1.047)), r=0.012)
    m.box("steel_dark", (0.4, 0.04, 0.42), (0, 0.34, 0), bevel=0.004)
    m.box("plastic", (0.56, 0.06, 0.56), (0, 0.385, -0.01), bevel=0.02, color=DARK)
    pp.cushion(m, (0, 0.41, -0.02), 0, (0.54, 0.1, 0.52), "leather", c, crown=0.02, sag=0.02, seed=1)
    q = rx(12)
    b = np.array([0, 0.44, 0.24])
    m.box("plastic", (0.56, 0.78, 0.06), b + q @ np.array([0, 0.4, 0.06]), q, bevel=0.025, color=DARK)
    pp.cushion(m, b + q @ np.array([0, 0.33, 0.035]), 0, (0.5, 0.09, 0.56), "leather", c, crown=0.02, sag=0.0, seed=2, tilt=q @ rx(-90))
    pp.cushion(m, b + q @ np.array([0, 0.72, 0.03]), 0, (0.34, 0.08, 0.17), "leather", c, crown=0.015, sag=0.0, seed=3, tilt=q @ rx(-90))
    for s in (-1, 1):
        m.box("plastic", (0.06, 0.035, 0.36), (s * 0.31, 0.68, -0.0), bevel=0.012, color=INK)
        m.beam("steel_satin", (s * 0.29, 0.4, 0.12), (s * 0.31, 0.67, 0.12), 0.03, 0.012)
        m.tube("cloth", sv.smooth_path([b + q @ np.array([s * 0.1, 0.62, -0.075]), b + q @ np.array([s * 0.12, 0.4, -0.08]), b + q @ np.array([s * 0.16, 0.12, -0.075]), (s * 0.2, 0.545, 0.1), (s * 0.27, 0.53, 0.02)], 4), 0.014, 6, color="#8A8272")
    m.collide((0.64, 0.55, 0.62), (0, 0.27, 0)).collide((0.6, 0.85, 0.2), (0, 0.85, 0.32))


seat(KIT.add("pw_seat", sv.Lean(), 80))


def stairs_for(rise, run, width=1.1):
    """The station kit's stair as a new mesh."""
    return stairs(Mesh(), rise, run, width)


def ladder(m, h, wall=None):
    """Rungs 0.5 m wide climbing from the origin, facing +Z, wall side at -Z. Feet, and between the two heights in
    `wall` stand-offs that reach 0.2 m back."""
    for x in (-0.25, 0.25):
        m.rod("yellow", (x, 0, 0), (x, h, 0), 0.025, seg=12, caps=True)
        m.box("steel_dark", (0.1, 0.012, 0.12), (x, 0.006, 0), bevel=0.002)
        for y in np.arange(wall[0], wall[1], 2.0) if wall else ():
            m.box("steel_dark", (0.04, 0.05, 0.2), (x, y, -0.1), bevel=0.004)
            m.box("steel_dark", (0.09, 0.12, 0.012), (x, y, -0.2), bevel=0.002)
    for i in range(int(h / 0.3)):
        m.rod("steel_bright", (-0.25, 0.2 + 0.3 * i, 0), (0.25, 0.2 + 0.3 * i, 0), 0.016, seg=10)
    return m


# Furniture and goods go in a file of their own, so that a wall does not bring a canteen with it.
fewer(KIT, 420)
GOODS = sv.LeanKit("patchwork_goods")
_all = list(KIT.pieces)
for _n in _all[_all.index("pw_stall"):]:
    GOODS.pieces[_n], GOODS.far[_n], GOODS.how[_n] = KIT.pieces.pop(_n), KIT.far.pop(_n), KIT.how.pop(_n, {})
