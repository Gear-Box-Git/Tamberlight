"""Lantern Gardens outposts: glass domes, greenhouse tunnels, footings and the things people leave about.

Builders for sites of any size, plus a few set pieces. Round walls are polygons of `n` sides. Side i faces
the direction ry(360 * i / n) @ +Z, so side 0 faces +Z and side n/4 faces +X.
"""
import math

import numpy as np

from ..kit.drift import ICE, blown, lay
from ..kit.mesh import I3, SANS, SERIF, Mesh, _font, _layout, align_y, rx, ry, rz, smooth_path
from ..kit import screens
from ..kit.place import Kit
from . import props
from . import props_lantern as L
from .lantern import CANOPY, CREAM, DOOR, GREENS, ball, leaves

KIT = Kit("lantern_domes")
piece = KIT.piece
BRONZE = "#C79A5A"
PALE_GREEN = "#D5E5D0"


def side(n, i):
    return ry(360.0 * i / n)


def disc(m, mat, r, n, y=0.0, depth=0.4, color=1.0, solid=True, at=(0, 0, 0), turn=None):
    """Flat floor with its top at y. `r` is the distance to the middle of a side. Snow takes the `turn` of the drifts round it, or
    their edges show as a cut across it."""
    c = r / math.cos(math.pi / n)
    o = [(c * math.sin(2 * math.pi * (i + 0.5) / n), c * math.cos(2 * math.pi * (i + 0.5) / n)) for i in range(n)]
    q = Mesh().prism(mat, o, depth, np.add(at, (0, y - depth, 0)), color=color)
    m.merge(q if turn is None else lay(q, turn))
    if solid:
        w = 2 * r * math.tan(math.pi / n)
        for i in range(n // 2):      # each box runs right across, side to side
            m.collide((w, depth, 2 * r), np.add(at, (0, y - depth / 2, 0)), side(n, i))
    return m


def ring_wall(m, r, n, h, doors=(), look="glass", y=0.0, gaps=(), at=(0, 0, 0), t=0.24):
    """Wall of n flat sides, inner face at r. `doors` get a framed opening, `gaps` are left out."""
    w = 2 * r * math.tan(math.pi / n)
    at = np.add(at, (0, y, 0))
    dw, dh = DOOR
    for i in range(n):
        if i in gaps:
            continue
        q = side(n, i)
        p = lambda x, yy, z=0.0: at + q @ np.array([x, yy, r + t / 2 + z])
        m.box("white", (0.16, h, t + 0.12), at + side(n, i + 0.5) @ np.array([0, h / 2, (r + t / 2) / math.cos(math.pi / n)]),
              side(n, i + 0.5), bevel=0, skip="-y+y", color=CREAM)
        if i in doors:
            j = (w - dw) / 2
            for s in (-1, 1):
                m.box("white_panel", (j, h, t), p(s * (dw + j) / 2, h / 2), q, bevel=0, skip="-x+x-y+y")
                m.collide((j, h, t), p(s * (dw + j) / 2, h / 2), q)
                m.box("yellow", (0.09, dh, t + 0.08), p(s * (dw / 2 + 0.03), dh / 2 - 0.02), q, bevel=0.012)
                dado(m, p(s * ((dw / 2 + 0.08 + w / 2 - 0.1) / 2), 0, -t / 2), q @ ry(180), w / 2 - dw / 2 - 0.18, 0.75 if look == "glass" else 1.07)
            m.box("white_panel", (dw, h - dh, t), p(0, (h + dh) / 2), q, bevel=0, skip="-x+x-y+y")
            m.box("yellow", (dw + 0.158, 0.09, t + 0.09), p(0, dh + 0.03), q, bevel=0.012)
            m.collide((dw, h - dh, t), p(0, (h + dh) / 2), q)
            continue
        m.collide((w, h, t), p(0, h / 2), q)
        if look == "glass":
            m.box("white_panel", (w, 0.7, t), p(0, 0.35), q, bevel=0, skip="-x+x-y+y")
            m.box("timber", (w, 0.06, t + 0.13), p(0, 0.72), q, bevel=0, skip="-x+x")
            m.box("glass", (w, h - 0.75, 0.04), p(0, (h + 0.75) / 2), q, bevel=0, skip="-x+x-y+y")
            for k in range(1, max(2, round(w / 1.3))):
                m.box("steel", (0.05, h - 0.75, 0.07), p(-w / 2 + w * k / max(2, round(w / 1.3)), (h + 0.75) / 2), q, bevel=0, skip="-y+y", color=BRONZE)
            m.box("steel", (w, 0.05, 0.062), p(0, h * 0.66), q, bevel=0, skip="-x+x", color=BRONZE)
        else:
            m.box("white_panel", (w, h, t), p(0, h / 2), q, bevel=0, skip="-x+x-y+y")
            m.box("green", (w, 0.85, 0.02), p(0, 0.55, -t / 2 - 0.01), q, bevel=0, skip="-x+x+z", color=PALE_GREEN)
            m.box("timber_pale", (w, 0.1, 0.04), p(0, 1.02, -t / 2 - 0.02), q, bevel=0, skip="-x+x+z")
    if gaps:        # the coping stops at an opening
        for i in range(n):
            if i not in gaps:
                a, b = (r - 0.08) * math.tan(math.pi / n), (r + t + 0.2) * math.tan(math.pi / n)
                m.prism("white", [(-a, r - 0.08), (a, r - 0.08), (b, r + t + 0.2), (-b, r + t + 0.2)], 0.3, at + [0, h - 0.05, 0], side(n, i), color=CREAM)
        return m
    m.lathe("white", [(r - 0.08, h - 0.05), (r + t + 0.2, h - 0.05), (r + t + 0.2, h + 0.25), (r - 0.08, h + 0.25), (r - 0.08, h - 0.05)], at, seg=n * 2, color=CREAM)
    return m


def dome(m, r, rise, y=0.0, ribs=12, rings=4, at=(0, 0, 0), top=True, broken=0, solid=True, rib=0.07):
    """Glass dome standing on height y, with bronze ribs and a red lamp on its spire."""
    at = np.add(at, (0, y, 0))
    f = lambda u: (r * math.cos(u * math.pi / 2), rise * math.sin(u * math.pi / 2))
    prof = [f(k / 10) for k in range(11)]
    seg = ribs * 3
    m.lathe("glass", prof, at, seg=seg, crease=60)
    m.lathe("glass", [(a - 0.03 if a > 0.03 else 0, b) for a, b in prof[::-1]], at, seg=seg, crease=60)
    for i in range(ribs):
        d = ry(360 * i / ribs)
        m.tube("steel", [at + d @ np.array([0, b, a]) for a, b in prof[:-1]] + [at + np.array([0, rise, 0])], rib, seg=10, color=BRONZE)
    for k in range(1, rings + 1):
        a, b = f(k / (rings + 1))
        s = rib * 0.75
        m.lathe("steel", [(a - s, b - s), (a + s, b - s), (a + s, b + s), (a - s, b + s), (a - s, b - s)], at, seg=seg, color=BRONZE)
    if top:
        m.lathe("steel_dark", [(r * 0.07, rise - 0.05), (r * 0.05, rise + r * 0.05), (r * 0.02, rise + r * 0.2), (0, rise + r * 0.2)], at, seg=14)
        m.sphere("lamp_red", 0.05 + r * 0.012, at + [0, rise + r * 0.2 + (0.05 + r * 0.012) * 0.75, 0], seg=16, rings=8)
    if solid:
        k = 12
        for j in range(3):
            a0, b0, a1, b1 = *f(j / 3), *f((j + 1) / 3)
            ln, tilt = math.hypot(a1 - a0, b1 - b0), math.degrees(math.atan2(a0 - a1, b1 - b0))
            for i in range(k):
                q = ry(360 * i / k)
                m.collide((2 * a0 * math.tan(math.pi / k), ln, 0.15), at + q @ np.array([0, (b0 + b1) / 2, (a0 + a1) / 2]), q @ rx(-tilt))
    return m


def bowl(m, r, depth, neck, y=0.0, at=(0, 0, 0), seed=1, windows=True):
    """Plated bowl that carries a dome in space, narrowing to `neck`, under a floor at y."""
    g = np.random.default_rng(seed)
    at = np.add(at, (0, y, 0))
    m.lathe("white", [(r - 0.2, -0.55), (r + 0.95, -0.4), (r + 1.0, 0.1), (r + 0.9, 0.2), (r + 0.2, 0.2)], at, seg=60, color=CREAM)
    f = lambda u: (neck + (r - neck) * math.cos(u * math.pi / 2) ** 0.8, -0.5 - depth * math.sin(u * math.pi / 2))
    pr = [f(k / 6) for k in range(7)]
    m.lathe("steel_dark", [(a - 0.12, b) for a, b in pr[::-1]], at, seg=48, crease=20)
    for k in range(6):
        (a0, b0), (a1, b1) = pr[k], pr[k + 1]
        n = max(8, round(a0 * 2.4))
        mid, ln = np.array([0, (b0 + b1) / 2, (a0 + a1) / 2]), math.hypot(a0 - a1, b0 - b1)
        tilt = math.degrees(math.atan2(a0 - a1, b0 - b1))
        for i in range(n):
            q = ry(360 * i / n)
            w = (a0 + a1) * math.sin(math.pi / n)
            if g.random() < 0.94:
                w0, w1, y = a0 * math.sin(math.pi / n) - 0.03, a1 * math.sin(math.pi / n) - 0.03, ln / 2 - 0.03       # plates taper with the bowl
                r = q @ rx(tilt)
                m.prism("white_panel" if g.random() < 0.85 else "wall_panel_dark", [(-w0, -y), (w0, -y), (w1, y), (-w1, y)], 0.1, at + q @ mid - r @ np.array([0, 0, 0.05]), r @ rx(90),
                        bottom=False, color=0.75 + 0.25 * g.random())
            else:
                continue
            if windows and k == 0 and i % 2:
                m.box("window_warm", (w * 0.5, ln * 0.35, 0.05), at + q @ (mid + [0, 0, 0.07]), q @ rx(tilt), bevel=0, skip="-z")
    m.lathe("steel_dark", [(neck * 0.35, pr[-1][1] - neck * 2.2), (neck * 0.9, pr[-1][1] - 0.4), (neck, pr[-1][1] + 0.3)], at, seg=20)
    for i in range(12):
        q = ry(30 * i)
        m.beam("steel", at + q @ np.array([0, pr[-1][1] - neck * 2.2, neck * 0.34]), at + q @ np.array([0, pr[-1][1] - 0.3, neck * 0.88]), 0.12)
    return m


def dado(m, at, q, w, top=0.95):
    """Skirting, painted panels with joints and a rail along the foot of a wall. `at` is on its face at floor height, which looks to +Z."""
    f = lambda x, y, z: np.asarray(at, float) + q @ np.array([x, y, z])
    m.box("steel_dark", (w, 0.11, 0.022), f(0, 0.055, 0.011), q, bevel=0, skip="-z-x+x")
    m.box("timber_pale", (w, 0.09, 0.042), f(0, top - 0.045, 0.021), q, bevel=0, skip="-z-x+x")
    m.box("steel_dark", (w, top - 0.19, 0.004), f(0, (top + 0.02) / 2, 0.002), q, bevel=0, skip="-z-x+x")  # seen in the joints
    n = max(1, round(w / 1.25))
    for i in range(n):
        x = (i + 0.5) * w / n - w / 2
        m.box("green", (w / n - 0.008, top - 0.2, 0.014), f(x, (top + 0.02) / 2, 0.007), q, bevel=0, skip="-z", color=PALE_GREEN)
        if w / n > 0.5:
            for a in (-1, 1):
                for b in (0.17, top - 0.15):
                    m.cyl("steel_satin", 0.008, 0.003, f(x + a * (w / n / 2 - 0.06), b, 0.014), q @ rx(90), seg=6)


def tunnel(m, w, length, h=1.5, rise=2.6, door_a=True, door_b=True, look="glass", bay=2.5):
    """Arched greenhouse along Z, centred, floor at y=0. Doors are framed openings in its ends."""
    f = lambda u: np.array([w / 2 * math.cos(math.pi * u), h + rise * math.sin(math.pi * u)])
    n = max(2, round(length / bay))
    k = 12
    for s in (-1, 1):
        m.box("white_panel", (0.2, h, length), (s * (w / 2 + 0.1), h / 2, 0), bevel=0)
        m.box("timber", (0.3, 0.07, length - 0.02), (s * (w / 2 + 0.1), h, 0), bevel=0)
        m.collide((0.3, h + 0.4, length), (s * (w / 2 + 0.12), (h + 0.4) / 2, 0))
        if look == "glass":     # a low wall of cast pieces: plinth, and a cover strip at every rib, on both faces
            for x, e in ((s * w / 2, -s), (s * (w / 2 + 0.2), s)):
                m.box("steel_dark", (0.016, 0.16, length - 0.02), (x + 0.008 * e, 0.08, 0), bevel=0)
                for i in range(1, n):
                    z = -length / 2 + length * i / n
                    m.box("white", (0.016, h - 0.2, 0.09), (x + 0.008 * e, 0.16 + (h - 0.2) / 2, z), bevel=0.003, color=CREAM)
                    for y in (0.26, h * 0.5, h - 0.14):
                        m.cyl("steel_satin", 0.009, 0.004, (x + 0.016 * e, y, z), rz(-90 * e), seg=8)
        if look != "glass":
            dado(m, (s * w / 2, 0, 0), ry(-90 * s), length - 0.36)
            for i in range(1, n):  # joints between the wall's sheets
                m.box("steel_dark", (0.002, h - 1.0, 0.007), (s * (w / 2 - 0.0005), (h + 0.92) / 2, -length / 2 + length * i / n), bevel=0, color=0.8)
    for i in range(k):
        a, b = f(i / k), f((i + 1) / k)
        c, ln, ang = (a + b) / 2, np.linalg.norm(b - a), math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))
        solidpane = look == "solid" or (look != "glass" and not 4 <= i < 8)
        m.box("white_panel" if solidpane else "glass", (ln + 0.035 * solidpane, 0.1 if solidpane else 0.03, length), (c[0], c[1], 0), rz(ang), bevel=0, skip="-z+z" if i in (3, 8) and look not in ("solid", "glass") else "-x+x-z+z")
        if i % 3 == 0 or i == k - 1:
            m.rod("steel", (a[0], a[1], -length / 2), (a[0], a[1], length / 2), 0.035, seg=10, color=BRONZE)
        if i % 2 == 0:
            e = f((i + 2) / k)
            c, ln, ang = (a + e) / 2, np.linalg.norm(e - a), math.degrees(math.atan2(e[1] - a[1], e[0] - a[0]))
            m.collide((ln, 0.15, length), (c[0], c[1] + 0.05, 0), rz(ang))
    for i in range(n + 1):
        z = -length / 2 + length * i / n
        m.tube("white", [(*f(j / k), z) for j in range(k + 1)], 0.07, seg=10, color=CREAM, caps=False)
    dw, dh = DOOR
    assert not (door_a or door_b) or h + rise * math.sqrt(max(0, 1 - ((dw + 0.17) / w) ** 2)) > dh + 0.07, "the arch cuts the corners of its doorway: raise h"
    for s, door in ((-1, door_a), (1, door_b)):
        z = s * (length / 2 - 0.1)
        rim = [f(j / 14) for j in range(15)]
        rim = [(w / 2, -0.03)] + [tuple(v) for v in rim] + [(-w / 2, -0.03)]
        if door:
            rim = [(dw / 2 + 0.01, -0.03)] + rim + [(-dw / 2 - 0.01, -0.03), (-dw / 2 - 0.01, dh + 0.01), (dw / 2 + 0.01, dh + 0.01)]
        m.prism("white_panel", [(x, -v) for x, v in rim], 0.16, (0, 0, z - 0.08), rx(90))
        j = (w - dw) / 2 if door else w / 2
        if look == "glass" and not door:        # cover strips over the joints of a closed end, and its plinth
            zf = z - s * 0.08
            m.box("steel_dark", (w, 0.16, 0.016), (0, 0.08, zf - s * 0.008), bevel=0)
            m.box("timber", (w, 0.09, 0.04), (0, h, zf - s * 0.02), bevel=0.006)
            for x in (-w / 4, 0, w / 4):
                top = h + rise * math.sqrt(1 - (2 * x / w) ** 2) - 0.07
                m.box("white", (0.09, top - 0.16, 0.016), (x, (top + 0.16) / 2, zf - s * 0.008), bevel=0.003, color=CREAM)
                for y in np.linspace(0.3, top - 0.15, max(3, round(top / 0.7))):
                    if abs(y - h) > 0.08:
                        m.cyl("steel_satin", 0.009, 0.004, (x, y, zf - s * 0.016), rx(-90 * s), seg=8)
        if look != "glass":
            if door:
                for e in (-1, 1):
                    dado(m, (e * (dw / 2 + 0.07 + (j - 0.07) / 2), 0, z - s * 0.08), ry(90 + 90 * s), j - 0.07)
            else:
                dado(m, (0, 0, z - s * 0.08), ry(90 + 90 * s), w)
        for e in (-1, 1):
            m.collide((j, h + rise, 0.2), (e * (w / 2 - j / 2), (h + rise) / 2, z))
            if door:
                m.box("yellow", (0.078 if s < 0 else 0.07, dh, 0.25), (e * (dw / 2 + 0.031 + 0.002 * (s > 0)), dh / 2 - 0.02, z), bevel=0.012)      # a hair wider than a ring wall's frame, which may stand against it
        if door:
            m.box("yellow", (dw + 0.144, 0.078 if s < 0 else 0.07, 0.258), (0, dh + 0.031 + 0.002 * (s > 0), z), bevel=0.012)
            m.collide((dw, h + rise - dh, 0.2), (0, (h + rise + dh) / 2, z))
    return m


def footing(m, r, n=24, mat="grown_floor", color=0.9, depth=4.0, solid=True, at=(0, 0, 0), turn=None):
    """Slab a site stands on, top at y=0, reaching `depth` metres into the ground."""
    disc(m, mat, r, n, 0.0, depth, color, solid, at, turn)
    return m


SNOW = ICE["color"]  # as the snow of Sill


def drift(m, discs, seed=1, lap=0.8, clear=(), **kind):
    """What the wind has laid round the 24-sided slabs in `discs`, as (r, z of the middle), except where one meets another, or
    a place in `clear` (x, z, radius)."""
    for r, z in discs:
        edge = [(r * math.sin(a), z + r * math.cos(a)) for a in np.radians(np.arange(24) * 15 + 7.5)]
        blown(m, edge, seed + round(r), lap=lap, gaps=[*clear, *((0, q, s + 0.3) for s, q in discs if q != z)], **kind)


def pad(m, r=17.0, number="1", at=(0, 0, 0), yaw=0.0, solid=True, edge=True, slab="pad_dry"):
    """Round landing pad for one Tern. The number reads from `yaw`."""
    at, q = np.asarray(at, float), ry(yaw)
    disc(m, slab, r, 24, 0.02, 0.6, 1.0, solid, at)
    ring = lambda mat, a, b, y=0.03, c=0.9: m.lathe(mat, [(b, 0.015), (b, y), (a, y), (a, 0.015)], at, seg=72, color=c)
    ring("yellow", r - 0.9, r - 0.5)
    ring("paint_white", r * 0.48, r * 0.48 + 0.2)
    m.text("paint_white", number, r * 0.4, at + q @ np.array([0, 0.015, r * 0.2]), q @ rx(-90), depth=0.016)
    for i in range(24):
        d = ry(15 * i + 7.5)
        m.box("steel_dark", (0.24, 0.1, 0.24), at + d @ np.array([0, 0.05, r - 0.25]), d, bevel=0.02)
        m.box("lamp_amber" if i % 6 else "lamp_green", (0.16, 0.05, 0.16), at + d @ np.array([0, 0.12, r - 0.25]), d, bevel=0, color=0.7)
    return m


def stone(m, at, r, g, mat="loose_rock", color="#C08E68", squash=0.7):
    """A weathered stone: lumps, a flat or two and a darker foot. Bigger ones get more faces."""
    at, ph = np.asarray(at, float), g.random(5) * 6.28
    nu, nv = (11, 6) if r > 0.25 else (8, 4) if r > 0.08 else (5, 3)
    cut = [(d / np.linalg.norm(d), g.uniform(0.62, 0.85)) for d in g.normal(0, 1, (4, 3))]

    def f(u, v):
        a, b = u * 2 * math.pi, (v - 0.5) * math.pi
        d = np.array([math.cos(a) * math.cos(b), math.sin(b), -math.sin(a) * math.cos(b)])
        k = 1 + math.cos(b) * (0.12 * math.sin(2 * a + ph[0]) + 0.08 * math.sin(3 * a + 3 * b + ph[1]) + 0.05 * math.sin(5 * a - 4 * b + ph[2]))
        for n, h in cut:         # faces where it has split
            k = min(k, h / max(float(d @ n), 1e-3))
        return at + r * k * d * [1, squash, 0.85]
    c = L._rgb(color) * g.uniform(0.85, 1.1)
    q = Mesh().sheet(mat, f, nu, nv, color=lambda u, v: c * (0.6 + 0.45 * v), both=False)
    for ps in q.parts[mat]:
        t = np.einsum("ij,ij->i", ps[1], ps[0] - at) < 0
        ps[1][t] *= -1
    return m.merge(q)


def gravel(m, r, n, seed, color="#C08E68", keep=lambda x, z: True, size=0.5, at=(0, 0, 0), mat="loose_rock", y=-0.2):
    """Loose stones around a footing, on open ground at height y."""
    g = np.random.default_rng(seed)
    for _ in range(n):
        a, d = g.random() * 6.283, r * math.sqrt(g.random())
        x, z = d * math.cos(a), d * math.sin(a)
        if keep(x, z):
            s = size * g.uniform(0.2, 1) ** 2
            stone(m, (x + at[0], y + s * 0.15, z + at[2]), s, g, mat, color, g.uniform(0.5, 0.9))
    return m


def ground(m, r, color, seed, mat="rock", dish=0.6):
    """Stand-in ground for pictures only. See stand_in()."""
    g = np.random.default_rng(seed)
    ph = g.random((6, 3)) * 6.28
    def fn(u, v):
        a, d = u * 2 * math.pi, 4 + r * v * v
        x, z = d * math.cos(a), d * math.sin(a)
        far = min(1.0, max(0.0, (d - 60) / 200))
        y = -0.18 + far * sum((9.0 / (k + 1)) * math.sin(x * 0.006 * (k + 1) + ph[k, 0]) * math.cos(z * 0.007 * (k + 1) + ph[k, 1]) for k in range(5))
        return (x, y, z)
    m.sheet(mat, fn, 72, 40, color=color, both=False)
    for ps in m.parts.values():        # face up whichever way the sheet was wound
        for _, nrm, *_r in ps:
            nrm[nrm[:, 1] < 0] *= -1
    return m


def stair(m, rise, run, width=2.0, at=(0, 0, 0), yaw=0.0, mat="timber", under="brick"):
    """Solid garden steps climbing towards -Z before `yaw`."""
    n, q, at = math.ceil(rise / 0.18), ry(yaw), np.asarray(at, float)
    for i in range(n):
        y = rise * (i + 1) / n
        z = -run * (i + 0.5) / n
        m.box(under, (width, y, run / n), at + q @ np.array([0, y / 2 - 0.03, z]), q, bevel=0, skip="-y")
        m.box(mat, (width + 0.04, 0.05, run / n + 0.03), at + q @ np.array([0, y - 0.025, z + 0.018]), q, bevel=0.008)
        m.collide((width, y, run / n + 0.01), at + q @ np.array([0, y / 2, z]), q)
    return m


# ---------------------------------------------------------------- set pieces
@piece()
def ld_leaf(m):
    """Glazed sliding leaf for a ring wall or tunnel doorway. Slides 2.5 m. +Z faces outward; the back, with its seal, passes close to the frame."""
    w, h = DOOR
    m.box("white_panel", (w + 0.06, 0.9, 0.088), (0, 0.45, 0), bevel=0.012)
    m.box("glass", (w - 0.1, h - 1.03, 0.03), (0, (h + 0.8) / 2, 0), bevel=0)
    for x in (-w / 2 + 0.015, 0, w / 2 - 0.015):
        m.box("white", (0.09, h - 1.0, 0.09), (x, (h + 0.8) / 2, 0), bevel=0.01, color=CREAM)
    m.box("white", (w + 0.062, 0.12, 0.092), (0, h - 0.05, 0), bevel=0.01, color=CREAM)
    m.box("white", (w + 0.062, 0.05, 0.096), (0, 0.915, 0), bevel=0.01, color=CREAM)
    for s in (-1, 1):
        m.box("green", (w - 0.5, 0.6, 0.01), (0, 0.47, s * 0.047), bevel=0.004, color=PALE_GREEN)
        m.box("steel_satin", (w - 0.06, 0.1, 0.005), (0, 0.07, s * 0.046), bevel=0.001)
        for x in (-0.9, 0.9):
            for y in (0.22, 0.72):
                m.cyl("steel_satin", 0.011, 0.005, (x, y, s * 0.051), rx(90 * s), seg=8)
        x = -w / 2 + 0.13      # handle by the leading edge
        if s > 0:
            m.tube("steel_satin", smooth_path([(x, 1.0, 0.04), (x, 1.01, 0.085), (x, 1.15, 0.095), (x, 1.29, 0.085), (x, 1.3, 0.04)], 3), 0.011, 8)
        else:              # a flush pull, or it would run through the door frame
            m.box("steel_satin", (0.066, 0.24, 0.006), (x, 1.15, -0.044), bevel=0.002)
            m.box("rubber", (0.04, 0.19, 0.003), (x, 1.15, -0.0462), bevel=0)
        m.box("white", (0.1, 0.42, 0.03), (x, 1.15, s * 0.028), bevel=0.006, color=CREAM)
    m.box("rubber", (0.012, h - 0.05, 0.06), (-w / 2 - 0.034, h / 2, 0), bevel=0.003)
    for x in (-w / 2 - 0.018, w / 2 + 0.018):       # seal against the frame
        m.box("rubber", (0.022, h, 0.014), (x, h / 2, -0.049), bevel=0, skip="+z")
    m.box("rubber", (w + 0.058, 0.02, 0.014), (0, h, -0.049), bevel=0, skip="+z")
    m.collide((w + 0.06, h, 0.1), (0, h / 2, 0))


@piece()
def ld_turbine(m):
    """Wind turbine 26 m tall, facing +Z."""
    m.cyl("concrete", 1.35, 0.3, seg=24, bevel=0.03)
    m.lathe("steel_dark", [(1.0, 0.3), (1.0, 0.36), (0.78, 0.37)], seg=28)
    for i in range(12):
        m.cyl("steel_satin", 0.03, 0.05, ry(30 * i) @ np.array([0.9, 0.355, 0]), seg=6)
    m.cyl("white_panel", 0.75, 23.9, (0, 0.1, 0), seg=28, r2=0.4)
    for y in (8, 16):
        m.lathe("steel_dark", [(0.75 - 0.35 * y / 24, y - 0.03), (0.765 - 0.35 * y / 24, y - 0.02), (0.765 - 0.35 * y / 24, y + 0.02), (0.75 - 0.35 * y / 24, y + 0.03)], seg=28)
    # door in the foot of the tower
    m.box("white_panel", (0.86, 2.0, 0.3), (0, 1.4, 0.66), bevel=0.03)
    m.box("green", (0.7, 1.84, 0.03), (0, 1.4, 0.816), bevel=0.01, color=PALE_GREEN)
    for y in (0.8, 2.0):
        m.rod("steel_satin", (-0.355, y - 0.06, 0.83), (-0.355, y + 0.06, 0.83), 0.013, seg=10, caps=True)
    m.box("steel_satin", (0.03, 0.16, 0.03), (0.26, 1.4, 0.845), bevel=0.006)
    m.box("yellow", (0.24, 0.2, 0.004), (0, 1.9, 0.832), bevel=0)
    m.text("black", "HIGH VOLTS", 0.035, (0, 1.88, 0.835), depth=0.0004)
    m.box("steel_dark", (0.9, 0.12, 0.3), (0, 0.36, 0.95), bevel=0.01)
    m.box("white_panel", (1.1, 1.1, 2.8), (0, 24.4, 0.2), bevel=0.25)
    m.lathe("white_panel", [(0.55, 0), (0.52, 0.35), (0.4, 0.7), (0.2, 0.9), (0, 0.95)], (0, 24.4, 1.57), rx(90), seg=24, crease=60)
    for i in range(3):
        q = rz(120 * i + 17)

        def blade(u, v):        # a wing: thick and round in front, thin behind, twisted towards the tip
            a = 2 * math.pi * v
            c = (0.55 + 0.75 * min(u * 6, 1)) * (1 - 0.72 * u) * 0.62
            t = 0.16 * (1 - 0.8 * u) * (1 + 0.4 * math.cos(a)) * (1 if u < 0.98 else 0.2)
            x, z = c * (0.3 - 0.0 + math.cos(a)) * -1, t * math.sin(a)
            tw = 0.35 * (1 - u)
            return np.array([0, 24.4, 1.95]) + q @ np.array([x * math.cos(tw) - z * math.sin(tw), 0.12 + 10.88 * u, x * math.sin(tw) + z * math.cos(tw)])
        b = Mesh().sheet("white_panel", blade, 12, 12, both=False)
        for ps in b.parts["white_panel"]:
            c = np.repeat(ps[0].reshape(13, 13, 3).mean(1), 13, 0)
            ps[1][np.einsum("ij,ij->i", ps[1], ps[0] - c) < 0] *= -1
        m.merge(b)
    m.cyl("steel_dark", 0.05, 0.2, (0, 24.93, -0.6), seg=10)
    m.sphere("lamp_red", 0.1, (0, 25.18, -0.6), seg=12, rings=6)
    m.collide((1.5, 24, 1.5), (0, 12, 0))


@piece(far=200)
def ld_tank(m):
    """Water tank lying along X, 5 m: dished ends, saddles, a manhole, a ladder, a gauge and an outlet that goes into the ground."""
    y0 = 1.5
    m.lathe("white_panel", [(0, -2.5), (0.4, -2.47), (0.75, -2.38), (1.0, -2.2), (1.12, -2.0), (1.15, -1.8), (1.15, 1.8), (1.12, 2.0), (1.0, 2.2), (0.75, 2.38), (0.4, 2.47), (0, 2.5)],
            (0, y0, 0), rz(-90), seg=40, crease=40)
    for x in (-1.85, 0, 1.85):
        m.lathe("steel", [(1.15, -0.05), (1.165, -0.04), (1.165, 0.04), (1.15, 0.05)], (x, y0, 0), rz(-90), seg=40)
    a = np.linspace(-math.pi + 0.55, -0.55, 13)
    for x in (-1.4, 1.4):       # saddles cut to the tank's curve
        o = [(1.155 * math.cos(t), -(y0 + 1.155 * math.sin(t))) for t in a] + [(0.85, -0.01), (-0.85, -0.01)]
        m.prism("steel_dark", o, 0.05, (x - 0.025, 0, 0), np.array([[0, 1, 0], [0, 0, -1], [1, 0, 0]], float) @ np.diag([1.0, 1, 1]))
        m.box("steel_dark", (0.24, 0.03, 1.8), (x, 0.015, 0), bevel=0.004)
        for z in (-0.55, 0, 0.55):
            m.box("steel_dark", (0.2, max(0.05, y0 - 1.155 * math.sqrt(1 - (z / 1.155) ** 2)) - 0.01, 0.03), (x, max(0.05, y0 - 1.155 * math.sqrt(1 - (z / 1.155) ** 2)) / 2, z), bevel=0.003)
        for z in (-0.8, 0.8):
            for e in (-0.08, 0.08):
                m.cyl("steel_satin", 0.018, 0.02, (x + e, 0.03, z), seg=6)
    m.cyl("white_panel", 0.3, 0.2, (0.7, y0 + 1.08, 0), seg=24)     # manhole
    m.cyl("steel", 0.36, 0.03, (0.7, y0 + 1.28, 0), seg=24, bevel=0.006)
    for i in range(8):
        m.cyl("steel_satin", 0.016, 0.02, np.array([0.7, y0 + 1.31, 0]) + ry(45 * i) @ np.array([0.32, 0, 0]), seg=6)
    m.tube("steel", [(0.6, y0 + 1.31, 0.0), (0.6, y0 + 1.37, 0.0), (0.8, y0 + 1.37, 0.0), (0.8, y0 + 1.31, 0.0)], 0.012, 8)
    for s in (-1, 1):           # ladder up the front, with stand-offs
        x = 0.7 + 0.2 * s
        m.tube("steel", smooth_path([(x, 0.05, 1.32), (x, 1.5, 1.32), (x, 2.35, 1.12), (x, 2.75, 0.62), (x, 2.7, 0.42)], 5), 0.018, 8)
        m.rod("steel", (x, 1.5, 1.32), (x, 1.5, 1.14), 0.014, seg=8)
        m.box("steel_dark", (0.09, 0.012, 0.09), (x, 0.045, 1.32), bevel=0.003)
    for i in range(8):
        y = 0.3 + 0.28 * i
        z = 1.32 if y < 1.55 else 1.32 - 0.27 * (y - 1.5) ** 1.35
        m.rod("steel", (0.5, y, z), (0.9, y, z), 0.012, seg=8)
    # outlet: flange, valve with a wheel, pipe down into a covered pit
    m.rod("steel", (2.33, 0.75, 0), (2.62, 0.75, 0), 0.05, seg=16)
    m.rod("steel_dark", (2.31, 0.75, 0), (2.34, 0.75, 0), 0.085, seg=16, caps=True)
    m.rod("steel", (2.02, 0.75, 0), (2.33, 0.75, 0), 0.05, seg=16)
    m.sphere("blue_grey", 0.085, (2.5, 0.75, 0), seg=16, rings=8)
    m.rod("steel", (2.5, 0.8, 0), (2.5, 0.95, 0), 0.012, seg=8)
    m.lathe("red", [(0.085 + 0.01 * math.cos(t), 0.01 * math.sin(t)) for t in np.linspace(0, 6.283, 7)], (2.5, 0.94, 0), seg=20, crease=80)
    for i in range(3):
        d = ry(60 * i) @ np.array([0.085, 0, 0])
        m.rod("red", np.array([2.5, 0.94, 0]) - d, np.array([2.5, 0.94, 0]) + d, 0.006, seg=6)
    m.tube("steel", smooth_path([(2.6, 0.75, 0), (2.7, 0.73, 0), (2.74, 0.62, 0), (2.74, 0.02, 0)], 5), 0.05, 16)
    m.lathe("concrete", [(0.24, 0), (0.24, 0.05), (0.05, 0.06)], (2.74, 0, 0), seg=20)
    # sight glass
    m.rod("glass_dark", (1.5, 0.95, 1.2), (1.5, 2.05, 1.2), 0.014, seg=10)
    for y in (0.95, 2.05):
        m.box("steel_satin", (0.04, 0.05, 0.24), (1.5, y, 1.1), bevel=0.006)
        m.rod("steel_satin", (1.5, y - 0.035, 1.2), (1.5, y + 0.035, 1.2), 0.022, seg=12, caps=True)  # the union each end of the glass sits in
        m.cyl("steel_satin", 0.045, 0.02, (1.5, y, 1.155 * math.sqrt(1 - ((y - y0) / 1.155) ** 2) - 0.012), rx(90), seg=14)
    m.text("sign_green", "WATER", 0.4, (-0.93, 1.31, 1.147), depth=0.006)
    m.collide((5, 2.6, 2.2), (0, 1.35, 0)).collide((0.6, 1.0, 0.5), (2.65, 0.5, 0))


@piece(far=60)
def ld_sick_bed(m):
    """Ward bed, head to -Z, 2.1 m: steel frame on castors, side rails, monitor, drip and a cabinet."""
    c = "#D8DCD6"
    for s in (-1, 1):
        m.box("enamel", (0.03, 0.06, 1.98), (s * 0.45, 0.4, 0), bevel=0.008, color=c)
        for z in (-0.86, 0.86):
            m.rod("steel_satin", (s * 0.42, 0.11, z), (s * 0.42, 0.4, z), 0.017, seg=8)
            m.rod("rubber", (s * 0.42 - 0.014, 0.05, z + 0.015), (s * 0.42 + 0.014, 0.05, z + 0.015), 0.05, seg=10, caps=True)
            for e in (-0.02, 0.02):
                m.box("steel_satin", (0.004, 0.09, 0.035), (s * 0.42 + e, 0.08, z + 0.008), bevel=0)
            m.box("steel_satin", (0.044, 0.006, 0.04), (s * 0.42, 0.122, z + 0.005), bevel=0)
        # folded-down side rail
        for y in (0.34, 0.47):
            m.rod("steel_satin", (s * 0.485, y, -0.45), (s * 0.485, y, 0.35), 0.009, seg=8, caps=True)
        for z in (-0.42, -0.05, 0.32):
            m.rod("steel_satin", (s * 0.485, 0.34, z), (s * 0.485, 0.47, z), 0.007, seg=5)
            m.rod("steel_satin", (s * 0.46, 0.4, z), (s * 0.485, 0.4, z), 0.01, seg=5)
    m.box("enamel", (0.88, 0.04, 1.94), (0, 0.435, 0), bevel=0.006, color=c)
    for s in (-1, 1):
        m.rod("steel_satin", (s * 0.435, 0.435, -1.03), (s * 0.435, 0.435, 1.03), 0.014, seg=6)
    m.box("linen", (0.88, 0.15, 1.94), (0, 0.53, 0), bevel=0.04, color="#DDD8CC")
    L.duvet(m, (0, 0.6, -0.5), 0, 0.88, 1.42, 0.1, "#8FA9B0", "#DDD8CC", 4, 0.035)
    L.soft_pillow(m, (0, 0.592, -0.74), 3, 0.6, 0.38, 0.12, "#DDD8CC", 2)
    for z, h in ((-1.03, 1.0), (1.03, 0.72)):       # curved ends with a grip
        for s in (-1, 1):
            m.tube("steel_satin", smooth_path([(s * 0.44, 0.38, z), (s * 0.44, h - 0.08, z), (s * 0.4, h, z), (s * 0.3, h + 0.01, z), (0, h + 0.01, z)], 3), 0.015, 6)
        m.box("timber_pale", (0.865, h - 0.52, 0.018), (0, (h + 0.42) / 2, z), bevel=0.006)
    m.box("plastic", (0.2, 0.27, 0.006), (0.12, 0.6, 1.047), bevel=0.002, color="#7A5C43")       # chart on the foot
    m.printed("forms", "sick_chart", at=(0.12, 0.59, 1.0502), hold="flat", shadow=False)
    m.box("steel_clean", (0.07, 0.02, 0.01), (0.12, 0.725, 1.052), bevel=0.002)
    m.tube("plastic", [(0.2135, 0.52, 1.0535), (0.2135, 0.66, 1.0535)], 0.003, 5, color="#2C5A7A")
    # cabinet: drawer, door, water and flowers
    x, z = 0.85, -0.77
    m.box("timber_pale", (0.45, 0.5, 0.4), (x, 0.3, z), bevel=0.01)
    m.box("steel_dark", (0.41, 0.06, 0.36), (x, 0.03, z), bevel=0.003)
    m.box("timber_pale", (0.47, 0.02, 0.43), (x, 0.56, z + 0.005), bevel=0.006, color=0.9)
    m.box("timber_pale", (0.42, 0.13, 0.016), (x, 0.47, z + 0.205), bevel=0.004, color=1.08)
    m.box("timber_pale", (0.42, 0.3, 0.016), (x, 0.24, z + 0.205), bevel=0.004, color=1.08)
    for y, a, b in ((0.47, -0.05, 0.05),):
        m.rod("steel_satin", (x + a, y, z + 0.23), (x + b, y, z + 0.23), 0.006, seg=8, caps=True)
        for e in (a + 0.01, b - 0.01):
            m.rod("steel_satin", (x + e, y, z + 0.21), (x + e, y, z + 0.23), 0.004, seg=6)
    m.sphere("steel_satin", 0.012, (x - 0.17, 0.3, z + 0.222), seg=6, rings=4)
    L.clay_pot(m, (x + 0.12, 0.57, z - 0.08), 0, 0.045, 0.085, "flower", 0)
    m.lathe("glass_clear", [(0, 0), (0.028, 0), (0.033, 0.1), (0.031, 0.1), (0.026, 0.006)], (x - 0.1, 0.57, z + 0.06), seg=10, crease=50)
    m.box("paper", (0.12, 0.022, 0.17), (x - 0.08, 0.581, z - 0.09), ry(12), bevel=0.003, color="#8E3B2C")
    # stand: five-toed foot, monitor on an arm, a bag and its line
    x, z = -0.72, -0.86
    for i in range(5):
        d = ry(72 * i) @ np.array([0.2, 0, 0])
        m.beam("steel_satin", (x, 0.075, z), (x + d[0], 0.055, z + d[2]), 0.022)
        m.sphere("rubber", 0.024, (x + d[0], 0.024, z + d[2]), seg=6, rings=4)
    m.rod("steel_satin", (x, 0.06, z), (x, 1.92, z), 0.013, seg=10)
    m.tube("steel_satin", [(x - 0.12, 1.95, z), (x - 0.1, 1.92, z), (x + 0.1, 1.92, z), (x + 0.12, 1.95, z)], 0.006, 6)
    m.merge(Mesh().lathe("enamel", [(0, 0), (0.028, 0.012), (0.05, 0.05), (0.05, 0.15), (0.03, 0.18), (0, 0.185)], seg=14, color="#C9DAD8", crease=70), (x - 0.1, 1.735, z), scale=(1, 1, 0.45))
    m.tube("plastic", smooth_path([(x - 0.1, 1.735, z), (x - 0.1, 1.55, z + 0.03), (x - 0.03, 1.2, z + 0.05), (x + 0.06, 0.95, z + 0.05), (x + 0.24, 0.72, z + 0.12), (x + 0.36, 0.645, z + 0.2)], 4), 0.0028, 5, color="#C9DAD8")
    m.box("steel_satin", (0.05, 0.05, 0.05), (x, 1.42, z), bevel=0.006)
    m.box("plastic", (0.3, 0.22, 0.05), (x, 1.42, z + 0.05), bevel=0.012, color="#D8DCD6")
    screens.page(m, "lantern_ward", (0.25, 0.165), (x, 1.43, z + 0.0785))
    m.collide((0.98, 0.75, 2.1), (0, 0.375, 0)).collide((0.45, 0.55, 0.42), (0.85, 0.275, -0.77)).collide((0.32, 1.95, 0.3), (-0.72, 0.975, -0.84))


def round_bunk(p, m, at, yaw, **k):
    """A bunk with its back to a round wall. The gap behind it is boxed in, as anyone who climbed up could drop in there and never get out."""
    p.put("ld_bunk", at, yaw, **k)
    q, at = ry(yaw), np.asarray(at, float)
    m.box("timber_pale", (1.9, 0.03, 0.44), at + q @ np.array([0, 2.385, -0.705]), q, bevel=0.004, color=0.85)
    m.collide((1.9, 2.4, 0.44), at + q @ np.array([0, 1.2, -0.705]), q)


@piece(far=60)
def ld_bunk(m):
    """Two bunks along X, back to -Z, pillows at -X: mattresses, covers, reading lamps, a guard rail, a ladder and a curtain on a rail."""
    for x in (-1.08, 1.08):
        for z in (-0.44, 0.44):
            L.stick(m, "timber", (x, 0, z), (x, 2.4, z), 0.08, bevel=0.01)
        for y in (0.3, 1.4, 2.33):
            m.box("timber", (0.8, 0.09, 0.03), (x, y, 0), ry(90), bevel=0.006)
        for y in (0.75, 1.82):
            m.box("timber", (0.8, 0.07, 0.022), (x, y, 0), ry(90), bevel=0.006)
    for k, y in enumerate((0.3, 1.4)):
        for z in (-0.44, 0.44):
            m.box("timber", (2.08, 0.13, 0.035), (0, y, z), bevel=0.008)
        for i in range(9):
            m.box("timber_pale", (0.09, 0.02, 0.86), (-0.96 + 0.24 * i, y + 0.045, 0), bevel=0)
        m.box("linen", (2.04, 0.14, 0.82), (0, y + 0.125, 0), bevel=0.028, color="#D9D2C2")
        L.duvet(m, (-0.42, y + 0.185, 0), 90, 0.82, 1.42, 0.03, ("#7E9A62", "#B5734C")[k], seed=k + 1, thick=0.045, hang=False)
        L.soft_pillow(m, (-0.76, y + 0.183, 0), 90 + 5 * k, 0.62, 0.38, 0.12, seed=k)
        for i in range(3):      # boards at the back
            m.box("timber_pale", (2.08, 0.3, 0.02), (0, y + 0.3 + 0.305 * i, -0.45), bevel=0.003, color=0.85 + 0.08 * i)
        m.box("steel_dark", (0.05, 0.07, 0.02), (-0.86, y + 0.72, -0.43), bevel=0.004)
        m.tube("steel_satin", smooth_path([(-0.86, y + 0.73, -0.42), (-0.86, y + 0.77, -0.36), (-0.86, y + 0.74, -0.3)], 3), 0.005, 6)
        m.lathe("enamel", [(0.05, -0.05), (0.035, -0.015), (0.015, 0.0), (0, 0.003)], (-0.86, y + 0.74, -0.3), seg=16, color="#4F7566", crease=60)
        m.sphere("lamp_warm", 0.02, (-0.86, y + 0.718, -0.3), seg=10, rings=6, color=0.4)
    m.box("timber", (1.3, 0.07, 0.022), (-0.42, 1.72, 0.44), bevel=0.006)        # guard rail
    L.stick(m, "timber", (0.22, 1.42, 0.44), (0.22, 1.76, 0.44), 0.05, 0.03)
    for s in (-1, 1):                                    # ladder hooked over the top rail
        L.stick(m, "timber_pale", (0.44 + s * 0.17, 0.0, 0.56), (0.44 + s * 0.17, 1.78, 0.485), 0.045, 0.024)
    for i in range(5):
        y = 0.28 + 0.29 * i
        m.rod("timber_pale", (0.27, y, 0.56 - 0.042 * y), (0.61, y, 0.56 - 0.042 * y), 0.015, seg=10)
    m.rod("steel_satin", (-1.06, 2.3, 0.485), (1.06, 2.3, 0.485), 0.01, seg=10)
    for x in (-1.06, 1.06):
        m.box("steel_dark", (0.03, 0.04, 0.03), (x, 2.3, 0.478), bevel=0.004)
    L.curtain(m, (0.88, 2.288, 0.487), 0, 0.32, 1.95, folds=5, depth=0.028)
    m.collide((2.2, 2.4, 0.98), (0, 1.2, 0))


@piece(far=90)
def ld_table(m):
    """Table for eight, 3.2 m along X, with benches and a meal under way."""
    g = np.random.default_rng(5)
    for i in range(4):
        m.box("timber", (3.2, 0.045, 0.226), (0, 0.7675, -0.345 + 0.23 * i), bevel=0.007, color=0.85 + 0.15 * g.random())
    for x in (-1.3, 1.3):       # trestles
        for s in (-1, 1):
            L.stick(m, "timber_dark", (x, 0, s * 0.36), (x, 0.7, s * 0.2), 0.085, 0.07, 0.008)
            L.stick(m, "timber_dark", (x, 0, s * 0.92), (x, 0.42, s * 0.88), 0.07, 0.05, 0.006)
            L.stick(m, "timber_dark", (x, 0, s * 0.72), (x, 0.42, s * 0.76), 0.07, 0.05, 0.006)
            L.stick(m, "timber_dark", (x, 0.395, s * 0.68), (x, 0.395, s * 0.96), 0.05, 0.06, 0.006)
        L.stick(m, "timber_dark", (x, 0.72, -0.42), (x, 0.72, 0.42), 0.06, 0.08, 0.006)
        L.stick(m, "timber_dark", (x, 0.22, -0.32), (x, 0.22, 0.32), 0.06, 0.05, 0.006)
    L.stick(m, "timber_dark", (-1.32, 0.23, 0), (1.32, 0.23, 0), 0.08, 0.04, 0.006)
    for s in (-1, 1):
        for e in (-1, 1):
            m.box("timber", (3.1, 0.04, 0.155), (0, 0.44, s * 0.82 + e * 0.08), bevel=0.01, color=0.9 + 0.1 * g.random())
        L.stick(m, "timber_dark", (-1.3, 0.415, s * 0.82), (1.3, 0.415, s * 0.82), 0.05, 0.05, 0.004)
        m.collide((3.1, 0.47, 0.32), (0, 0.235, s * 0.82))
    for i, x in enumerate((-1.2, -0.4, 0.4, 1.2)):
        for s in (-1, 1):
            if (i, s) == (2, -1):
                continue
            L.meal(m, (x + g.normal(0, 0.02), 0.79, s * 0.26), 0 if s > 0 else 180, i + (2 if s < 0 else 0), ("#C07A55", "#7E9A62", "#4F6A74")[(i + s) % 3])
    m.lathe("timber_pale", [(0, 0), (0.1, 0), (0.17, 0.05), (0.2, 0.1), (0.19, 0.105), (0.16, 0.06), (0.09, 0.015), (0, 0.012)], (0.0, 0.79, -0.02), seg=28, crease=60)
    for i in range(9):
        a, q = 2 * math.pi * i / 7, i < 7
        L.fruit(m, ("orange", "apple", "pear")[i % 3], 0.04, (0.1 * math.cos(a) * q + 0.09 * (i - 7.5) * (not q), 0.855 if q else 0.9, -0.02 + 0.1 * math.sin(a) * q), g, None, 12, 0.014)
    m.lathe("clay", [(0, 0), (0.06, 0), (0.085, 0.06), (0.08, 0.14), (0.05, 0.2), (0.055, 0.235), (0.05, 0.235), (0.045, 0.2), (0, 0.19)], (-0.72, 0.79, 0.0), seg=24, color="#4F7566", crease=60)
    m.tube("clay", smooth_path([(-0.67, 0.995, 0), (-0.6, 0.99, 0), (-0.6, 0.91, 0), (-0.645, 0.87, 0)], 4), 0.009, 8, color="#4F7566")
    m.box("timber", (0.4, 0.02, 0.2), (0.75, 0.8, 0), bevel=0.005)
    L.loaf(m, (0.68, 0.81, 0), 10, 0.26)
    m.sphere("paper", 0.05, (0.86, 0.812, 0.0), seg=14, rings=6, squash=0.25, color="#D9BE92")
    m.box("steel_clean", (0.17, 0.002, 0.022), (0.86, 0.812, 0.075), bevel=0)
    m.rod("timber_dark", (0.945, 0.816, 0.075), (1.04, 0.816, 0.075), 0.009, seg=8, caps=True)
    m.collide((3.2, 0.8, 0.95), (0, 0.4, 0))


SEEDS = {   # which of the 88 printed labels (art/print, set "lantern") each aisle's drawers carry, several drawers to a kind
    "grains": range(1, 34), "roots": range(44, 59), "leaves": [*range(34, 44), *range(71, 78)],
    "fruit": [*range(59, 71), 85], "trees": range(78, 85), "flowers": (86, 87, 88, 27, 29, 31, 30),
}
SHELF_X = [-1.05 + 0.3 * i for i in range(8)]
SHELF_Y = [0.235 + 0.215 * j for j in range(11)]
SHELF_OUT = {(1, 4): 0.16, (5, 6): 0.09, (6, 2): 0.05}


@piece(far=70)
def ld_seed_shelf(m):
    """Seed library: 2.4 m of drawers, 2.6 m high, front to +Z, one or two left open. The labels are apart, in ld_seed_names_*."""
    g = np.random.default_rng(8)
    m.box("timber_dark", (2.32, 0.1, 0.36), (0, 0.05, -0.04), bevel=0.004)
    m.box("timber", (2.36, 2.48, 0.012), (0, 1.35, -0.234), bevel=0)
    for x in (-1.19, 1.19):
        L.plank(m, "timber", (0.44, 2.5, 0.022), (x, 1.35, -0.02), ry(90), bevel=0.004)
    m.box("timber", (2.44, 0.05, 0.48), (0, 2.6, -0.02), bevel=0.012)
    m.box("timber", (2.36, 0.03, 0.42), (0, 0.115, -0.03), bevel=0)
    m.box("black", (2.34, 2.44, 0.01), (0, 1.35, 0.165), bevel=0, color=0.8)
    for i, x in enumerate(SHELF_X):
        for j, y in enumerate(SHELF_Y):
            out = SHELF_OUT.get((i, j), 0.0)
            m.box("timber_pale", (0.286, 0.201, 0.022), (x, y, 0.182 + out), bevel=0.004, color=0.78 + 0.25 * g.random())
            if out:     # a real drawer behind the front, with packets in it
                for s in (-1, 1):
                    m.box("timber_pale", (0.01, 0.15, out + 0.02), (x + s * 0.132, y - 0.01, 0.17 + out / 2), bevel=0)
                m.box("timber_pale", (0.264, 0.008, out + 0.02), (x, y - 0.085, 0.17 + out / 2), bevel=0)
                for k in range(int(out / 0.022)):
                    m.box("paper", (0.11, 0.14, 0.009), (x - 0.06 + 0.12 * (k % 2), y - 0.012 + 0.01 * (k % 3), 0.178 + 0.02 * k), rx(-6), bevel=0, color=("#D8CDB4", "#C9B98A", "#B9C4A4")[k % 3])
            z = 0.193 + out
            m.box("steel", (0.144, 0.056, 0.0055), (x, y + 0.035, z + 0.00045), bevel=0, skip="-z", color=BRONZE)
            a = [(0.034, 0.0), (0.03, 0.017), (0.0, 0.024), (-0.03, 0.017), (-0.034, 0.0)]     # cup pull
            for (x0, d0), (x1, d1) in zip(a, a[1:]):
                n = np.array([d1 - d0, 0.0, x0 - x1])
                n /= np.linalg.norm(n) * (1 if n[2] > 0 else -1)
                P = [(x + x0, y - 0.052, z + d0), (x + x1, y - 0.052, z + d1), (x + x1 * 0.85, y - 0.03, z + d1 * 0.45), (x + x0 * 0.85, y - 0.03, z + d0 * 0.45)]
                m.add("steel", P, np.tile(n + [0, 0.6, 0], (4, 1)), [(0, 0), (0.02, 0), (0.02, 0.02), (0, 0.02)], [(0, 1, 2), (0, 2, 3)], BRONZE)
    m.box("steel_dark", (2.2, 0.03, 0.05), (0, 2.565, 0.2), bevel=0.004)
    m.box("lamp_warm", (2.14, 0.008, 0.03), (0, 2.547, 0.2), bevel=0, color=0.35)
    m.collide((2.4, 2.6, 0.46), (0, 1.3, 0))


for _aisle, _names in SEEDS.items():
    _m, _k = KIT.add(f"ld_seed_names_{_aisle}", Mesh(), 70, shadow=False), 0
    for _j, _y in enumerate(SHELF_Y[::-1]):
        for _i, _x in enumerate(SHELF_X):
            _m.printed("lantern", f"seed_{_names[_k * len(_names) // 88]:02d}", at=(_x, _y + 0.035, 0.1965 + SHELF_OUT.get((_i, 10 - _j), 0.0)), hold="flat", shadow=False)
            _k += 1


def seed_shelf(p, aisle, at, yaw=0.0):
    """A shelf in a place, with the names for its aisle on the drawers."""
    p.put("ld_seed_shelf", at, yaw)
    p.put(f"ld_seed_names_{aisle}", at, yaw, solid=False)


@piece(far=70)
def ld_stove(m):
    """Iron stove with a glazed door, an ash drawer and a kettle. Its pipe stops at 2.2 m: carry it through the roof with props_lantern.flue()."""
    m.lathe("black", [(0, 0.2), (0.3, 0.2), (0.36, 0.23), (0.36, 0.27), (0.335, 0.29), (0.335, 0.8), (0.37, 0.82), (0.37, 0.85), (0.3, 0.88), (0, 0.885)], seg=32, crease=40)
    for y in (0.4, 0.72):
        m.lathe("black", [(0.335, y - 0.012), (0.345, y), (0.335, y + 0.012)], seg=32, crease=80)
    for i in range(4):
        d = ry(90 * i + 45)
        m.tube("black", smooth_path([d @ np.array([0.25, 0.24, 0]), d @ np.array([0.33, 0.14, 0]), d @ np.array([0.3, 0.05, 0]), d @ np.array([0.35, 0.012, 0])], 4), 0.022, 8)
    m.box("black", (0.36, 0.32, 0.05), (0, 0.555, 0.325), bevel=0.012)        # door: frame, embers behind glass, bars
    m.box("glow_dull", (0.25, 0.2, 0.004), (0, 0.565, 0.351), bevel=0)
    for i in range(5):
        m.box("lamp_amber", (0.035, 0.02 + 0.015 * (i % 2), 0.004), (-0.09 + 0.045 * i, 0.485, 0.3545), rz(12 * (-1) ** i), bevel=0.001, color=0.3)
    for s in (-1, 1):
        m.box("black", (0.3, 0.025, 0.02), (0, 0.565 + s * 0.113, 0.355), bevel=0.005)
        m.box("black", (0.025, 0.25, 0.02), (s * 0.137, 0.565, 0.357), bevel=0.005)
    for x in (-0.042, 0.042):
        m.box("black", (0.01, 0.21, 0.012), (x, 0.565, 0.357), bevel=0.003)
    for y in (0.47, 0.66):
        m.rod("black", (-0.18, y - 0.03, 0.35), (-0.18, y + 0.03, 0.35), 0.012, seg=10, caps=True)
    m.rod("steel_dark", (0.165, 0.565, 0.35), (0.165, 0.565, 0.4), 0.009, seg=8)
    m.lathe("steel_bright", [(0.006, 0.0), (0.008, 0.004), (0.008, 0.09), (0, 0.094)], (0.165, 0.565, 0.4), rz(-20), seg=10)
    m.box("black", (0.3, 0.075, 0.05), (0, 0.33, 0.325), bevel=0.008)
    m.sphere("steel_bright", 0.013, (0, 0.33, 0.36), seg=10, rings=6)
    m.lathe("black", [(0.11, 0.88), (0.1, 0.92), (0.08, 0.94)], (0, 0, -0.14), seg=20)
    m.cyl("black", 0.08, 1.27, (0, 0.93, -0.14), seg=20)
    for y in (1.3, 2.15):
        m.lathe("steel_dark", [(0.08, y - 0.02), (0.088, y - 0.015), (0.088, y + 0.015), (0.08, y + 0.02)], (0, 0, -0.14), seg=20)
    m.tube("steel_bright", [(0.08, 1.15, -0.14), (0.125, 1.15, -0.14), (0.125, 1.15, -0.1)], 0.005, 6)      # damper
    m.lathe("black", [(0, 0.886), (0.1, 0.886), (0.1, 0.892), (0, 0.894)], (0.13, 0, 0.1), seg=20)
    props.kettle(m, (0.13, 0.893, 0.1), 35, "#4F7566")
    m.box("concrete", (0.95, 0.03, 1.0), (0, 0.015, 0.05), bevel=0.008)      # hearth
    m.collide((0.75, 1.1, 0.75), (0, 0.55, 0))


def stove(p, m, at, yaw, roof, outside=True):
    """Stove in a place, its pipe carried up to `roof` (height in the place) and a cowl on top if there is a sky to see it."""
    at = np.asarray(at, float)
    p.put("ld_stove", at, yaw)
    c = at + ry(yaw) @ np.array([0, 0, -0.14])
    L.flue(m, c * [1, 0, 1], at[1] + 2.2, roof)
    if outside:
        L.cowl(m, c * [1, 0, 1], roof)


@piece(far=250)
def ld_mast(m):
    """Weather mast 14 m tall with vanes, cups and a snow gauge."""
    for k in range(3):
        d = ry(120 * k) @ np.array([0.35, 0, 0])
        m.rod("steel", d, d + [0, 13, 0], 0.035, seg=6)
        e = ry(120 * (k + 1)) @ np.array([0.35, 0, 0])
        for i in range(13):
            m.rod("steel", d + [0, i, 0], e + [0, i + 1, 0], 0.016, seg=4)
        f = ry(120 * k) @ np.array([5, 0, 0])
        m.rod("steel_bright", f, (0, 11, 0), 0.012, seg=4)
        e = [0, 11, 0] - f        # a yellow sleeve as high as a person, and solid
        e /= np.linalg.norm(e)
        m.rod("yellow", f + e * 0.3, f + e * 2.7, 0.03, seg=8, caps=True)
        m.collide((0.07, 2.5, 0.07), f + e * 1.5, align_y(e))
        m.box("concrete", (0.5, 1.8, 0.5), f - [0, 0.65, 0], bevel=0.03)
    m.rod("steel", (-1.4, 12.4, 0), (1.4, 12.4, 0), 0.03, seg=6)
    for i in range(3):
        d = ry(120 * i) @ np.array([0.28, 0, 0])
        m.rod("steel", (-1.4, 12.75, 0), np.array([-1.4, 12.75, 0]) + d, 0.012, seg=5)
        m.lathe("white", [(0, -0.07), (0.05, -0.055), (0.08, 0.0), (0.075, 0.0), (0.045, -0.05), (0, -0.063)], np.array([-1.4, 12.75, 0]) + d, ry(120 * i) @ rx(90), seg=14, crease=60)
    m.rod("steel", (-1.4, 12.4, 0), (-1.4, 12.8, 0), 0.015, seg=5)
    m.box("orange_panel", (0.012, 0.3, 0.45), (1.4, 12.84, 0.4), bevel=0.003)
    m.rod("steel", (1.4, 12.84, -0.35), (1.4, 12.84, 0.2), 0.012, seg=6)
    m.lathe("steel", [(0.035, 0), (0, 0.1)], (1.4, 12.84, -0.33), rx(-90), seg=8)
    m.rod("steel", (1.4, 12.4, 0), (1.4, 12.9, 0), 0.015, seg=5)
    # instrument screen: a louvred box bolted to the mast, with a door and a cable down to a junction box
    for x in (-0.255, 0.255):
        for z in (0.36, 0.84):
            m.box("white", (0.04, 0.7, 0.04), (x, 1.6, z), bevel=0.004)
    m.box("white", (0.47, 0.64, 0.44), (0, 1.6, 0.6), bevel=0, color=0.45)
    for y in (1.255, 1.945):
        m.box("white", (0.6, 0.03, 0.58), (0, y, 0.6), bevel=0.006)
    for i in range(9):
        y = 1.31 + 0.072 * i
        m.box("white", (0.47, 0.055, 0.008), (0, y, 0.845), rx(-32), bevel=0)
        for s in (-1, 1):
            m.box("white", (0.44, 0.055, 0.008), (s * 0.26, y, 0.6), ry(90 * s) @ rx(-32), bevel=0)
    for y in (1.35, 1.85):
        m.beam("steel", (-0.2, y, 0.0), (-0.2, y, 0.36), 0.03)
        m.beam("steel", (0.2, y, 0.0), (0.2, y, 0.36), 0.03)
        m.beam("steel", (-0.34, y, 0.0), (0.34, y, 0.0), 0.03)
    m.tube("black", smooth_path([(0.05, 1.24, 0.5), (0.05, 1.1, 0.4), (0.05, 0.9, 0.3), (0.05, 0.75, 0.3)], 3), 0.008, 6)
    m.box("steel_dark", (0.22, 0.3, 0.12), (0.05, 0.6, 0.3), bevel=0.01)
    m.beam("steel", (0.05, 0.05, 0.3), (0.05, 0.46, 0.3), 0.04)
    m.cyl("concrete", 0.55, 0.12, seg=20, bevel=0.02)
    m.rod("steel", (0, 12.9, 0), (0, 13.2, 0), 0.02, seg=8)
    m.lathe("steel", [(0.4, 12.93), (0.4, 13.0), (0, 13.0)], seg=3)
    m.sphere("lamp_red", 0.1, (0, 13.2, 0), seg=8, rings=5)
    m.collide((0.9, 13, 0.9), (0, 6.5, 0)).collide((0.62, 0.8, 0.6), (0, 1.6, 0.6)).collide((0.3, 0.8, 0.2), (0.05, 0.4, 0.32))
    for k in range(3):
        m.collide((0.55, 0.8, 0.55), ry(120 * k) @ np.array([5, 0, 0]) - [0, 0.15, 0])


@piece(far=90)
def ld_hammock(m):
    """Hammock along X between two braced posts, 3 m: striped cloth gathered on cords to an iron ring at each end."""
    for s in (-1, 1):
        L.stick(m, "timber", (s * 1.5, 0.02, 0), (s * 1.62, 1.75, 0), 0.09, bevel=0.012)
        L.stick(m, "timber", (s * 1.5 - s * 0.35, 0.05, 0), (s * 1.55, 0.6, 0), 0.06, 0.05)
        m.box("timber", (0.62, 0.07, 0.09), (s * 1.34, 0.035, 0), bevel=0.01)
        m.box("timber", (0.086, 0.06, 0.9), (s * 1.5, 0.03, 0), bevel=0.01)
        m.tube("steel_dark", [(s * 1.6, 1.5, 0), (s * 1.53, 1.5, 0), (s * 1.505, 1.475, 0), (s * 1.53, 1.45, 0)], 0.008, 7)
        c = np.array([s * 1.5, 1.45, 0])
        m.lathe("steel_dark", [(0.03 + 0.005 * math.cos(t), 0.005 * math.sin(t)) for t in np.linspace(0, 6.283, 7)], c, rx(90), seg=14, crease=80)
        for i in range(9):
            v = i / 8
            e = np.array([s * 1.02, 1.03 - 0.1 * math.sin(math.pi * v), (v - 0.5) * 0.62])
            m.rod("linen", c - [s * 0.01, 0.03, 0], e, 0.0035, seg=4)
    band = lambda u, v: ("#C9D2B8", "#B5734C", "#C9D2B8", "#7E9A62")[int(v * 11.99) % 4]
    fn = lambda u, v: (-1.02 + 2.04 * u, 1.03 - 0.5 * math.sin(math.pi * u) - 0.1 * math.sin(math.pi * v) * (1 + 0.7 * math.sin(math.pi * u)), (v - 0.5) * (0.62 + 0.36 * math.sin(math.pi * u)))
    m.sheet("cloth", fn, 16, 24, color=band)
    for v in (0, 1):
        m.tube("cloth", [fn(u, v) for u in np.linspace(0, 1, 15)], 0.009, 6, color="#8E5A3C")
    L.soft_pillow(m, (-0.62, 0.62, 0), 90, 0.5, 0.3, 0.11, "#7E9A62", 1, tilt=rx(24))
    m.collide((3.2, 1.0, 0.7), (0, 0.5, 0))


@piece(far=120)
def ld_dead_bed(m):
    """A crop bed from the blight year: grey stalks in dry earth, one side burst and the earth run out."""
    g = np.random.default_rng(66)
    for y in (0.123, 0.363):
        m.box("timber", (6.4, 0.235, 0.045), (0, y, -0.55), bevel=0.008, color=0.5 + 0.1 * g.random())
        m.box("timber", (3.6 if y < 0.3 else 3.3, 0.235, 0.045), (-1.4 if y < 0.3 else -1.55, y, 0.55), bevel=0.008, color=0.5 + 0.1 * g.random())
        for x in (-3.18, 3.18):
            m.box("timber", (1.06, 0.235, 0.045), (x, y, 0), ry(90), bevel=0.008, color=0.48)
    m.box("timber", (2.6, 0.045, 0.235), (1.75, 0.05, 1.0), ry(9) @ rz(1), bevel=0.008, color=0.5)
    m.box("timber", (1.9, 0.045, 0.235), (2.3, 0.075, 0.86), ry(-14) @ rx(8), bevel=0.008, color=0.42)
    for x, z, s in ((-3.14, -0.576, -1), (0, -0.576, -1), (3.14, -0.576, -1), (-3.14, 0.576, 1), (0.1, 0.576, 1)):
        m.box("rust", (0.075, 0.48, 0.008), (x, 0.24, z), rz(6 if (x, s) == (0.1, 1) else 0), bevel=0.002)
    c = L._rgb("#4A443C")

    def earth(u, v):
        x = (u - 0.5) * 6.3
        z = -0.53 + 1.06 * v
        k = min(1, max(0, (x - 0.35) / 0.5)) * min(1, max(0, (3.1 - x) / 0.3))     # the burst stretch
        s = max(0, (v - 0.35) / 0.65) * k
        z += 0.55 * s * (1 + 0.15 * math.sin(5 * x))
        return x, 0.4 - 0.385 * s ** 0.8 + 0.025 * math.sin(31 * u) * math.sin(9 * v) * (1 - s), z
    m.sheet("clay", earth, 42, 9, color=lambda u, v: c * (0.8 + 0.4 * abs(math.sin(47 * u + 11 * v))), both=False)
    for ps in m.parts["clay"][-1:]:
        ps[1][ps[1][:, 1] < 0] *= -1
    for _ in range(26):
        x, z, r = g.uniform(0.6, 3.0), 0.7 + abs(g.normal(0, 0.35)), g.uniform(0.015, 0.05)
        m.sphere("clay", r, (x, r * 0.4, z), seg=6, rings=3, squash=0.7, color="#4A443C")
    n = 34       # tomato stalks, bent and broken, with leaves hanging on some
    for i in range(n):
        x, z = -3.0 + 6.0 * (i + 0.5) / n + g.normal(0, 0.03), g.uniform(-0.42, 0.12)
        h, a = g.uniform(0.35, 1.0), g.random() * 6.28
        d = np.array([math.cos(a), 0, math.sin(a)])
        q = smooth_path([(x, 0.36, z), np.array([x, 0.4 + h * 0.6, z]) + d * 0.08, np.array([x, 0.4 + h * 0.75, z]) + d * 0.3, np.array([x, 0.4 + h * g.uniform(0.2, 0.6), z]) + d * 0.5], 2)
        L.limb(m, q, 0.011, 0.004, 4, L.LEAF, ("#6B665A", "#57534A", "#7A7363")[i % 3])
        k = g.integers(2, len(q), 7)
        L.foliage(m, q[k], np.column_stack([g.normal(0, 0.6, 7), np.full(7, -0.9), g.normal(0, 0.6, 7)]), 0.14, g, ("#5E5A50", "#4C4940", "#6B6250"), "strap", 0.32, 0.1, 0.1, rib=1.1)
    k = 60
    o = np.column_stack([g.uniform(-3, 0.4, k), np.full(k, 0.415), g.uniform(-0.45, 0.45, k)])
    L.foliage(m, o, np.column_stack([g.normal(0, 1, k), np.full(k, 0.1), g.normal(0, 1, k)]), 0.13, g, ("#5E5A50", "#6B6250", "#4C4940"), "oval", 0.5, 0.05)
    m.collide((6.4, 0.46, 1.15), (0, 0.23, 0))


L.dead_tree(KIT.add("ld_dead_tree", Mesh()))


@piece(far=90)
def ld_still(m):
    """A smuggler's still: a burner, a copper pot with a riveted seam and a gauge, a swan neck to a coil in a water tub, a spout and bottles."""
    m.box("steel_dark", (0.9, 0.3, 0.9), (0, 0.2, 0), bevel=0.02)
    for x in (-0.36, 0.36):
        for z in (-0.36, 0.36):
            m.cyl("steel_dark", 0.035, 0.06, (x, 0, z), seg=12)
    m.box("black", (0.46, 0.17, 0.01), (0, 0.2, 0.448), bevel=0.003)
    for i in range(6):
        m.box("steel_dark", (0.022, 0.17, 0.018), (-0.19 + 0.076 * i, 0.2, 0.458), bevel=0.003)
    for i in range(5):
        m.box("glow_hot", (0.045, 0.03 + 0.02 * (i % 2), 0.002), (-0.152 + 0.076 * i, 0.15 + 0.01 * (i % 2), 0.4535), bevel=0, color=0.5)
    m.rod("steel_satin", (0.45, 0.2, 0.2), (0.55, 0.2, 0.2), 0.012, seg=8)
    m.cyl("red", 0.045, 0.02, (0.55, 0.2, 0.2), rz(-90), seg=16, bevel=0.004)
    m.lathe("steel", [(0, 0.35), (0.38, 0.352), (0.47, 0.42), (0.5, 0.56), (0.5, 0.78), (0.45, 0.96), (0.3, 1.12), (0.2, 1.22), (0.19, 1.3)], seg=36, color=BRONZE, crease=50)
    m.lathe("steel", [(0.5, 0.66), (0.512, 0.665), (0.512, 0.695), (0.5, 0.7)], seg=36, color="#A87E48")
    for i in range(24):
        m.sphere("steel", 0.009, ry(15 * i) @ np.array([0.512, 0.68, 0]), seg=6, rings=4, color=BRONZE)
    m.lathe("steel", [(0.19, 1.29), (0.225, 1.29), (0.225, 1.315), (0.19, 1.32), (0.17, 1.42), (0.09, 1.52), (0.035, 1.56)], seg=28, color=BRONZE, crease=50)
    for i in range(6):
        m.box("steel_satin", (0.02, 0.05, 0.02), ry(60 * i) @ np.array([0.222, 1.3, 0]), ry(60 * i), bevel=0.004)
    m.rod("steel_satin", (0, 0.86, 0.46), (0, 0.86, 0.52), 0.012, seg=8)       # gauge
    m.rod("steel_satin", (0, 0.86, 0.515), (0, 0.86, 0.545), 0.05, seg=22, caps=True)
    m.cyl("paper", 0.043, 0.001, (0, 0.86, 0.545), rx(90), seg=20, color="#E9E0C9")
    m.box("red", (0.003, 0.03, 0.001), (0.007, 0.87, 0.547), rz(-25), bevel=0)
    m.rod("steel", (-0.46, 0.5, 0.15), (-0.62, 0.48, 0.2), 0.018, seg=10, color=BRONZE)       # drain tap
    m.box("steel", (0.02, 0.07, 0.02), (-0.56, 0.52, 0.182), bevel=0.004, color=BRONZE)
    cx = 1.0
    t = np.linspace(0, 6.283 * 3.5, 57)
    neck = smooth_path([(0, 1.54, 0), (0.02, 1.7, 0), (0.18, 1.8, 0), (0.6, 1.72, 0), (cx + 0.05, 1.5, 0), (cx + 0.2, 1.3, 0.0)], 5)
    coil = [(cx + 0.2 * math.cos(a), 1.26 - 0.048 * a, 0.2 * math.sin(a)) for a in t]
    e = coil[-1]
    m.tube("steel", np.vstack([neck[:-1], coil, [(cx + 0.02, e[1] - 0.03, 0.2), (cx + 0.05, e[1] - 0.05, 0.31), (cx + 0.05, e[1] - 0.09, 0.42)]]), 0.021, 8, color=BRONZE)
    m.lathe("blue_grey", [(0, 0.012), (0.27, 0.012), (0.27, 0), (0.29, 0), (0.33, 0.72), (0.34, 0.73), (0.34, 0.75), (0.315, 0.75), (0.31, 0.66)], (cx, 0, 0), seg=30, crease=40)
    for y, r_ in ((0.14, 0.3), (0.58, 0.3225)):
        m.lathe("steel_dark", [(r_ - 0.004, y - 0.02), (r_ + 0.008, y - 0.018), (r_ + 0.009, y + 0.018), (r_, y + 0.02)], (cx, 0, 0), seg=30)
    m.lathe("glass_dark", [(0.31, 0.66), (0, 0.66)], (cx, 0, 0), seg=30, color="#7FA5A0")
    m.box("timber", (0.62, 0.03, 0.34), (1.62, 0.36, 0.12), bevel=0.006)       # bottle bench
    for x in (1.36, 1.88):
        for z in (0.0, 0.24):
            L.stick(m, "timber", (x, 0, z), (x, 0.345, z), 0.04, bevel=0.004)
    for i in range(6):
        L.bottle(m, (1.42 + 0.19 * (i % 3), 0.375, 0.04 + 0.16 * (i // 3)), 20 * i, ("#3E5A34", "#5A4A2A", "#4A5A5E")[i % 3], "", 0.27, 0.04)
    m.lathe("glass_clear", [(0, 0), (0.07, 0), (0.08, 0.02), (0.08, 0.13), (0.04, 0.19), (0.04, 0.22)], (cx + 0.05, 0.0, 0.43), seg=20, crease=50)
    m.lathe("plastic", [(0, 0.004), (0.072, 0.006), (0.075, 0.05), (0, 0.05)], (cx + 0.05, 0.0, 0.43), seg=18, color="#C9A25A")
    m.collide((1.7, 1.4, 1.0), (0.45, 0.7, 0)).collide((0.62, 0.6, 0.36), (1.62, 0.3, 0.12))


def sign(m, text, size, at, rot=I3, w=None, sub=None, font=SERIF):
    """Green board with white lettering, facing +Z before `rot`."""
    at = np.asarray(at, float)
    def width(t, k, fnt, track):
        return _layout(t, fnt, track)[1] * k / _font(fnt)[2]
    w = max(w or 0, width(text, size, font, 0.04) + size, width(sub, size * 0.42, SANS, 0.0) + size if sub else 0)
    h = size * (2.6 if sub else 1.9)
    m.box("green", (w, h, 0.06), at, rot, bevel=0.02, color=PALE_GREEN)
    m.text("paint_white", text, size, at + rot @ np.array([0, size * (0.0 if sub else -0.42), 0.032]), rot, font=font, track=0.04)
    if sub:
        m.text("paint_white", sub, size * 0.42, at + rot @ np.array([0, -size * 0.85, 0.032]), rot)
    return m


@piece()
def ld_far_dome(m):
    """Garden dome 10 m in radius with its bowl, for looking at from outside. Floor at y=0."""
    g = np.random.default_rng(90)
    disc(m, "clay", 10, 20, color="#8A7258", solid=False)
    dome(m, 10, 9.5, 0.2, ribs=12, rings=3, solid=False, rib=0.09)
    bowl(m, 10, 3.6, 1.5, seed=4)
    for i in range(13):
        a, d = 2.4 * i, 1.5 + 5.6 * math.sqrt(i / 13)
        c = np.array([d * math.cos(a), 3.4 + g.random() * 1.2, d * math.sin(a)])
        m.rod("timber_dark", c * [1, 0, 1], c, 0.09, seg=5)
        q, o = ball(g, 130, 1.7, c, 0.75)
        leaves(m, q, o, 0.62, g, CANOPY, 0.7)
    m.cyl("glass_dark", 1.9, 0.05, (3.2, 0, 4.6), seg=20, color="#8FD0C8")
    for i in range(8):
        d = ry(45 * i) @ np.array([0, 1.4, 8.6])
        m.sphere("lamp_warm", 0.13, d, seg=8, rings=5)
    m.collide((16, 18, 16), (0, 3, 0))


def swing(p, name, at, yaw, seconds=1.0, way=1, piece_name="ld_leaf", off=0.0, turn=0.0, inside=False):
    """Sliding door standing at `at`, facing `yaw`; it slides to its own right (or left with way=-1), and `off` metres away from the wall behind it.
    It hangs on rollers from a track over the doorway."""
    r = ry(yaw)
    w, h = DOOR
    if off < 0.02 and piece_name == "ld_leaf":
        t, wall = Mesh(), 1 if inside else -1
        x0, x1 = sorted((-way * (w / 2 + 0.06), way * (w * 1.5 + 0.16)))
        t.slab("steel_dark", x0, x1, h + 0.05, h + 0.12, -0.03, 0.03, bevel=0.006)
        for x in (x0, x1):  # stops
            t.box("rubber", (0.03, 0.09, 0.075), (x, h + 0.085, 0), bevel=0.006)
        for x in np.linspace(x0 + 0.2, x1 - 0.2, 5):
            t.slab("steel_dark", x - 0.03, x + 0.03, h + 0.06, h + 0.11, *sorted((0.0, wall * 0.13)), bevel=0)
        p.own_mesh("track_" + name, Mesh().merge(t, at, r), solid=False, far=90)
    p.moving(name, "door", Mesh().merge(KIT.pieces[piece_name]), at, r @ np.array([way * (DOOR[0] + 0.1), 0, -off]), seconds, yaw=yaw, radius=2.2, rot_deg=turn)


def _clear(r, n):
    """How far from the wall behind it, and how many degrees round, a leaf inside a ring has to come as it opens to pass the sill of the next side."""
    a, e, ends = 2 * math.pi / n, np.linspace(0, 1, 21), np.array([-1, 0, 1]) * (DOOR[0] / 2 + 0.035)
    best = (9.0, 0.0)
    for turn in np.linspace(0, math.pi / n, 9):
        t = turn * e[:, None]
        x = (DOOR[0] + 0.1) * e[:, None] + ends * np.cos(t) + 0.055 * np.sin(t)
        z = r - 0.11 - ends * np.sin(t) + 0.055 * np.cos(t)
        frame = np.where(np.abs(x) < DOOR[0] / 2 + 0.1, r - 0.045, r - 0.01) - z
        sill = ((r - 0.085) - x * math.sin(a)) / math.cos(a) - z
        need = -np.minimum(frame, sill)[1:] / e[1:, None]
        best = min(best, (max(0.0, float(need.max())), math.degrees(turn)))
    return best


def ring_door(p, name, r, n, i, y=0.0, at=(0, 0, 0), t=0.24, seconds=1.0, inside=False):
    """Door leaf for side i of a ring_wall, sliding along its outside, or its inside. There the next side of the wall leans in,
    so the leaf comes away from the wall and turns with it as it opens."""
    off, turn = _clear(r, n) if inside else (0.0, 0.0)
    swing(p, name, np.add(at, side(n, i) @ np.array([0, y, r - 0.11 if inside else r + t + 0.1])), 360.0 * i / n, seconds, off=off, turn=turn, inside=inside)


def stand_in(p, color, seed, r=900.0, mat="rock"):
    """Ground for the capture tool only. `standin_ship` is the one group the client hides in play."""
    p.own_mesh("standin_ground", ground(Mesh(), r, color, seed, mat), group="standin_ship", solid=False)
