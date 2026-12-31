"""Lantern Gardens outposts: glass domes, greenhouse tunnels, footings and the things people leave about.

Builders for sites of any size, plus a few set pieces. Round walls are polygons of `n` sides. Side i faces
the direction ry(360 * i / n) @ +Z, so side 0 faces +Z and side n/4 faces +X.
"""
import math

import numpy as np

from ..kit.mesh import I3, SANS, SERIF, Mesh, _font, _layout, rx, ry, rz, smooth_path
from ..kit.place import Kit
from .lantern import CANOPY, CREAM, DOOR, GREENS, ball, leaves

KIT = Kit("lantern_domes")
piece = KIT.piece
BRONZE = "#C79A5A"
PALE_GREEN = "#D5E5D0"


def side(n, i):
    return ry(360.0 * i / n)


def disc(m, mat, r, n, y=0.0, depth=0.4, color=1.0, solid=True, at=(0, 0, 0)):
    """Flat floor with its top at y. `r` is the distance to the middle of a side."""
    c = r / math.cos(math.pi / n)
    o = [(c * math.sin(2 * math.pi * (i + 0.5) / n), c * math.cos(2 * math.pi * (i + 0.5) / n)) for i in range(n)]
    m.prism(mat, o, depth, np.add(at, (0, y - depth, 0)), color=color)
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
              side(n, i + 0.5), bevel=0, color=CREAM)
        if i in doors:
            j = (w - dw) / 2
            for s in (-1, 1):
                m.box("white_panel", (j, h, t), p(s * (dw + j) / 2, h / 2), q, bevel=0)
                m.collide((j, h, t), p(s * (dw + j) / 2, h / 2), q)
                m.box("yellow", (0.09, dh, t + 0.08), p(s * (dw / 2 + 0.03), dh / 2), q, bevel=0.012)
            m.box("white_panel", (dw, h - dh, t), p(0, (h + dh) / 2), q, bevel=0)
            m.box("yellow", (dw + 0.15, 0.09, t + 0.08), p(0, dh + 0.03), q, bevel=0.012)
            m.collide((dw, h - dh, t), p(0, (h + dh) / 2), q)
            continue
        m.collide((w, h, t), p(0, h / 2), q)
        if look == "glass":
            m.box("white_panel", (w, 0.7, t), p(0, 0.35), q, bevel=0)
            m.box("timber", (w, 0.06, t + 0.12), p(0, 0.72), q, bevel=0)
            m.box("glass", (w, h - 0.75, 0.04), p(0, (h + 0.75) / 2), q, bevel=0, skip="-x+x-y+y")
            for k in range(1, max(2, round(w / 1.3))):
                m.box("steel", (0.05, h - 0.75, 0.07), p(-w / 2 + w * k / max(2, round(w / 1.3)), (h + 0.75) / 2), q, bevel=0, skip="-y+y", color=BRONZE)
            m.box("steel", (w, 0.05, 0.07), p(0, h * 0.66), q, bevel=0, skip="-x+x", color=BRONZE)
        else:
            m.box("white_panel", (w, h, t), p(0, h / 2), q, bevel=0)
            m.box("green", (w, 0.85, 0.02), p(0, 0.55, -t / 2 - 0.01), q, bevel=0, color=PALE_GREEN)
            m.box("timber_pale", (w, 0.1, 0.04), p(0, 1.02, -t / 2 - 0.02), q, bevel=0)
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
        m.tube("steel", [at + d @ np.array([0, b, a]) for a, b in prof[:-1]] + [at + np.array([0, rise, 0])], rib, seg=6, color=BRONZE, caps=False)
    for k in range(1, rings + 1):
        a, b = f(k / (rings + 1))
        s = rib * 0.75
        m.lathe("steel", [(a - s, b - s), (a + s, b - s), (a + s, b + s), (a - s, b + s), (a - s, b - s)], at, seg=seg, color=BRONZE)
    if top:
        m.lathe("steel_dark", [(r * 0.07, rise - 0.05), (r * 0.05, rise + r * 0.05), (r * 0.02, rise + r * 0.2), (0, rise + r * 0.2)], at, seg=14)
        m.sphere("lamp_red", 0.05 + r * 0.012, at + [0, rise + r * 0.22, 0], seg=10, rings=6)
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
                m.box("white_panel" if g.random() < 0.85 else "wall_panel_dark", (w - 0.06, ln - 0.06, 0.1), at + q @ mid, q @ rx(tilt), bevel=0,
                      skip="-z", color=0.75 + 0.25 * g.random())
            if windows and k == 0 and i % 2:
                m.box("window_warm", (w * 0.5, ln * 0.35, 0.05), at + q @ (mid + [0, 0, 0.09]), q @ rx(tilt), bevel=0, skip="-z")
    m.lathe("steel_dark", [(neck * 0.35, pr[-1][1] - neck * 2.2), (neck * 0.9, pr[-1][1] - 0.4), (neck, pr[-1][1] + 0.3)], at, seg=20)
    for i in range(12):
        q = ry(30 * i)
        m.beam("steel", at + q @ np.array([0, pr[-1][1] - neck * 2.2, neck * 0.38]), at + q @ np.array([0, pr[-1][1] - 0.3, neck * 0.95]), 0.12)
    return m


def tunnel(m, w, length, h=1.5, rise=2.6, door_a=True, door_b=True, look="glass", bay=2.5):
    """Arched greenhouse along Z, centred, floor at y=0. Doors are framed openings in its ends."""
    f = lambda u: np.array([w / 2 * math.cos(math.pi * u), h + rise * math.sin(math.pi * u)])
    n = max(2, round(length / bay))
    k = 12
    for s in (-1, 1):
        m.box("white_panel", (0.2, h, length), (s * (w / 2 + 0.1), h / 2, 0), bevel=0)
        m.box("timber", (0.3, 0.07, length), (s * (w / 2 + 0.1), h, 0), bevel=0)
        m.collide((0.3, h + 0.4, length), (s * (w / 2 + 0.12), (h + 0.4) / 2, 0))
    for i in range(k):
        a, b = f(i / k), f((i + 1) / k)
        c, ln, ang = (a + b) / 2, np.linalg.norm(b - a), math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))
        solidpane = look == "solid" or (look != "glass" and not 4 <= i < 8)
        m.box("white_panel" if solidpane else "glass", (ln, 0.1 if solidpane else 0.03, length), (c[0], c[1], 0), rz(ang), bevel=0, skip="-x+x-z+z")
        if i % 3 == 0 or i == k - 1:
            m.rod("steel", (a[0], a[1], -length / 2), (a[0], a[1], length / 2), 0.035, seg=5, color=BRONZE)
        if i % 2 == 0:
            e = f((i + 2) / k)
            c, ln, ang = (a + e) / 2, np.linalg.norm(e - a), math.degrees(math.atan2(e[1] - a[1], e[0] - a[0]))
            m.collide((ln, 0.15, length), (c[0], c[1] + 0.05, 0), rz(ang))
    for i in range(n + 1):
        z = -length / 2 + length * i / n
        m.tube("white", [(*f(j / k), z) for j in range(k + 1)], 0.07, seg=6, color=CREAM, caps=False)
    dw, dh = DOOR
    for s, door in ((-1, door_a), (1, door_b)):
        z = s * (length / 2 - 0.1)
        rim = [f(j / 14) for j in range(15)]
        rim = [(w / 2, 0)] + [tuple(v) for v in rim] + [(-w / 2, 0)]
        if door:
            rim = [(dw / 2, 0)] + rim + [(-dw / 2, 0), (-dw / 2, dh), (dw / 2, dh)]
        m.prism("white_panel", [(x, -v) for x, v in rim], 0.16, (0, 0, z - 0.08), rx(90))
        j = (w - dw) / 2 if door else w / 2
        for e in (-1, 1):
            m.collide((j, h + rise, 0.2), (e * (w / 2 - j / 2), (h + rise) / 2, z))
            if door:
                m.box("yellow", (0.09, dh, 0.26), (e * (dw / 2 + 0.03), dh / 2, z), bevel=0.012)
        if door:
            m.box("yellow", (dw + 0.15, 0.09, 0.26), (0, dh + 0.03, z), bevel=0.012)
            m.collide((dw, h + rise - dh, 0.2), (0, (h + rise + dh) / 2, z))
    return m


def footing(m, r, n=24, mat="concrete", color=0.9, depth=4.0, solid=True, at=(0, 0, 0)):
    """Slab a site stands on, top at y=0, reaching `depth` metres into the ground."""
    disc(m, mat, r, n, 0.0, depth, color, solid, at)
    return m


def pad(m, r=17.0, number="1", at=(0, 0, 0), yaw=0.0, solid=True, edge=True):
    """Round landing pad for one Tern. The number reads from `yaw`."""
    at, q = np.asarray(at, float), ry(yaw)
    disc(m, "pad_slab", r, 24, 0.02, 0.6, 1.0, solid, at)
    ring = lambda mat, a, b, y=0.03, c=0.9: m.lathe(mat, [(b, y), (a, y)], at, seg=72, color=c)
    ring("yellow", r - 0.9, r - 0.5)
    ring("paint_white", r * 0.48, r * 0.48 + 0.2)
    m.text("paint_white", number, r * 0.4, at + q @ np.array([0, 0.03, r * 0.2]), q @ rx(-90), depth=0.006)
    for i in range(24):
        d = ry(15 * i + 7.5)
        m.box("steel_dark", (0.24, 0.1, 0.24), at + d @ np.array([0, 0.05, r - 0.25]), d, bevel=0.02)
        m.box("lamp_amber" if i % 6 else "lamp_green", (0.16, 0.05, 0.16), at + d @ np.array([0, 0.12, r - 0.25]), d, bevel=0, color=0.7)
    return m


def gravel(m, r, n, seed, color="#A8714F", keep=lambda x, z: True, size=0.5, at=(0, 0, 0), mat="rock"):
    """Loose stones around a footing."""
    g = np.random.default_rng(seed)
    for _ in range(n):
        a, d = g.random() * 6.283, r * math.sqrt(g.random())
        x, z = d * math.cos(a), d * math.sin(a)
        if keep(x, z):
            s = size * g.uniform(0.2, 1) ** 2
            m.sphere(mat, s, (x + at[0], s * 0.15, z + at[2]), seg=6, rings=3, squash=g.uniform(0.5, 0.9), color=color)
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
        m.box(mat, (width + 0.04, 0.05, run / n + 0.03), at + q @ np.array([0, y - 0.025, z]), q, bevel=0.008)
        m.collide((width, y, run / n + 0.01), at + q @ np.array([0, y / 2, z]), q)
    return m


# ---------------------------------------------------------------- set pieces
@piece()
def ld_leaf(m):
    """Glazed sliding leaf for a ring wall or tunnel doorway. Slides 2.5 m."""
    w, h = DOOR
    m.box("white_panel", (w + 0.06, 0.9, 0.09), (0, 0.45, 0), bevel=0.015)
    m.box("green", (w - 0.5, 0.6, 0.11), (0, 0.45, 0), bevel=0.03, color=PALE_GREEN)
    m.box("glass", (w, h - 1.0, 0.03), (0, (h + 0.8) / 2, 0), bevel=0)
    for x in (-w / 2 + 0.03, 0, w / 2 - 0.03):
        m.box("white", (0.09, h - 0.85, 0.09), (x, (h + 0.85) / 2, 0), bevel=0.01, color=CREAM)
    m.box("white", (w + 0.06, 0.12, 0.09), (0, h - 0.05, 0), bevel=0.01, color=CREAM)
    m.collide((w + 0.06, h, 0.1), (0, h / 2, 0))


@piece()
def ld_turbine(m):
    """Wind turbine 26 m tall, facing +Z."""
    m.cyl("white_panel", 0.75, 24, seg=16, r2=0.4)
    m.box("white_panel", (1.1, 1.1, 2.8), (0, 24.4, 0.2), bevel=0.25)
    m.lathe("white_panel", [(0.55, 0), (0.45, 0.6), (0, 0.95)], (0, 24.4, 1.6), rx(90), seg=14)
    for i in range(3):
        q = rz(120 * i + 17)
        m.sheet("white_panel", lambda u, v: np.array([0, 24.4, 1.9]) + q @ np.array(
            [(v - 0.35) * (1.0 - 0.75 * u) * 1.2, 0.5 + 10.5 * u, 0.35 * (v - 0.35) * (1 - u)]), 10, 2)
    m.sphere("lamp_red", 0.16, (0, 25.15, -0.6), seg=8, rings=5)
    m.collide((1.5, 24, 1.5), (0, 12, 0))


@piece(far=200)
def ld_tank(m):
    """Water tank lying along X, 5 m."""
    m.lathe("white_panel", [(0, -2.5), (0.7, -2.45), (1.1, -2.1), (1.15, -1.8), (1.15, 1.8), (1.1, 2.1), (0.7, 2.45), (0, 2.5)], (0, 1.5, 0), rz(-90), seg=22)
    for x in (-1.5, 0, 1.5):
        m.lathe("steel", [(1.15, -0.05), (1.19, -0.05), (1.19, 0.05), (1.15, 0.05)], (x, 1.5, 0), rz(-90), seg=22)
    for x in (-1.4, 1.4):
        m.box("steel_dark", (0.2, 0.8, 1.7), (x, 0.4, 0), bevel=0.02)
    m.text("sign_green", "WATER", 0.4, (0, 1.4, 1.16), depth=0.01)
    m.collide((5, 2.6, 2.2), (0, 1.35, 0))


@piece(far=60)
def ld_sick_bed(m):
    """Ward bed, head to -Z, 2.1 m."""
    m.box("white", (0.95, 0.12, 2.05), (0, 0.45, 0), bevel=0.02)
    for x in (-0.4, 0.4):
        for z in (-0.9, 0.9):
            m.rod("steel_bright", (x, 0, z), (x, 0.45, z), 0.022, seg=8)
    m.box("linen", (0.9, 0.16, 1.98), (0, 0.58, 0), bevel=0.05)
    m.box("cloth", (0.98, 0.07, 1.25), (0, 0.67, 0.35), bevel=0.03, color="#8FA9B0")
    m.box("linen", (0.62, 0.13, 0.38), (0, 0.71, -0.72), bevel=0.055)
    m.box("timber_pale", (0.98, 0.95, 0.05), (0, 0.55, -1.03), bevel=0.02)
    m.box("timber_pale", (0.98, 0.62, 0.05), (0, 0.38, 1.03), bevel=0.02)
    m.box("timber_pale", (0.45, 0.55, 0.42), (0.85, 0.275, -0.75), bevel=0.015)
    m.lathe("clay", [(0, 0), (0.045, 0), (0.06, 0.12), (0.04, 0.17)], (0.85, 0.55, -0.72), seg=10, color="#D8CDBA")
    g = np.random.default_rng(3)
    leaves(m, np.tile([0.85, 0.7, -0.72], (14, 1)), (0, 1, 0), 0.2, g, ("#D9A53A", "#5E8A3A"), 0.3, 0.2, 0.5)
    m.rod("steel_bright", (-0.7, 0, -0.85), (-0.7, 1.9, -0.85), 0.014, seg=6)
    m.box("screen_lit", (0.3, 0.22, 0.03), (-0.7, 1.45, -0.82), bevel=0, color=0.5)
    m.collide((0.98, 0.75, 2.1), (0, 0.375, 0)).collide((0.45, 0.55, 0.42), (0.85, 0.275, -0.75))


@piece(far=60)
def ld_bunk(m):
    """Two bunks along X, back to -Z, with curtains."""
    for y in (0.35, 1.45):
        m.box("timber", (2.1, 0.12, 0.95), (0, y, 0), bevel=0.015)
        m.box("linen", (2.0, 0.14, 0.86), (0, y + 0.12, 0), bevel=0.05)
        m.box("cloth", (1.3, 0.07, 0.9), (0.33, y + 0.2, 0.01), bevel=0.03, color="#7E9A62" if y < 1 else "#B5734C")
        m.box("linen", (0.38, 0.12, 0.55), (-0.78, y + 0.23, 0), bevel=0.05)
        m.box("lamp_warm", (0.18, 0.05, 0.04), (-0.85, y + 0.75, -0.42), bevel=0.01, color=0.4)
    for x in (-1.08, 1.08):
        for z in (-0.44, 0.44):
            m.box("timber", (0.08, 2.4, 0.08), (x, 1.2, z), bevel=0.01)
    m.box("timber_pale", (2.1, 2.3, 0.04), (0, 1.2, -0.46), bevel=0)
    m.sheet("linen", lambda u, v: (0.7 + 0.36 * u, 2.32 - 1.9 * v, 0.47 + 0.04 * math.sin(u * 28)), 24, 3, color="#C9D2B8")
    m.collide((2.2, 2.4, 0.98), (0, 1.2, 0))


@piece(far=90)
def ld_table(m):
    """Table for eight, 3.2 m along X, with benches and a meal."""
    g = np.random.default_rng(5)
    for i in range(4):
        m.box("timber", (3.2, 0.06, 0.225), (0, 0.76, -0.345 + 0.23 * i), bevel=0.01, color=0.85 + 0.15 * g.random())
    for x in (-1.3, 1.3):
        m.box("timber_dark", (0.12, 0.74, 0.7), (x, 0.37, 0), bevel=0.02)
        for s in (-1, 1):
            m.box("timber_dark", (0.08, 0.42, 0.26), (x, 0.21, s * 0.82), bevel=0.01)
    for s in (-1, 1):
        m.box("timber", (3.1, 0.05, 0.32), (0, 0.445, s * 0.82), bevel=0.012)
        m.collide((3.1, 0.47, 0.32), (0, 0.235, s * 0.82))
    for i in range(7):
        x, z = -1.35 + 0.45 * i, 0.25 * (-1) ** i
        m.lathe("white", [(0, 0), (0.07, 0), (0.13, 0.025), (0.125, 0.03), (0, 0.012)], (x, 0.79, z), seg=16)
        for _ in range(4):
            m.sphere("skin_fruit", 0.022, (x + g.normal(0, 0.035), 0.815, z + g.normal(0, 0.035)), seg=6, rings=4, color=("#B8321F", "#8FA03C", "#D9A53A")[g.integers(3)])
        m.lathe("clay", [(0, 0), (0.035, 0), (0.04, 0.09), (0.034, 0.09), (0, 0.02)], (x + 0.2, 0.79, z * 0.6), seg=10, color="#C07A55")
    m.lathe("timber_pale", [(0, 0), (0.12, 0), (0.2, 0.1), (0.18, 0.1), (0, 0.03)], (0.1, 0.79, 0), seg=16)
    for i in range(8):
        m.sphere("skin_fruit", 0.045, (0.1 + 0.09 * math.cos(i), 0.86 + 0.02 * (i % 3), 0.09 * math.sin(i)), seg=8, rings=5, color=("#D9812B", "#B23A2A")[i % 2])
    m.collide((3.2, 0.8, 0.95), (0, 0.4, 0))


@piece(far=70)
def ld_seed_shelf(m):
    """Seed library: 2.4 m of labelled drawers, 2.6 m high, front to +Z."""
    g = np.random.default_rng(8)
    m.box("timber", (2.4, 2.6, 0.42), (0, 1.3, -0.03), bevel=0.02)
    for i in range(8):
        for j in range(11):
            x, y = -1.05 + 0.3 * i, 0.22 + 0.215 * j
            out = 0.07 if g.random() < 0.04 else 0.0
            m.box("timber_pale", (0.28, 0.195, 0.03 + out), (x, y, 0.19 + out / 2), bevel=0, skip="-z", color=0.75 + 0.25 * g.random())
            m.box("paint_white", (0.12, 0.05, 0.004), (x, y + 0.03, 0.208 + out), bevel=0, skip="-z")
            m.box("steel", (0.05, 0.014, 0.02), (x, y - 0.04, 0.213 + out), bevel=0, skip="-z", color=BRONZE)
    m.box("lamp_warm", (2.2, 0.03, 0.05), (0, 2.63, 0.16), bevel=0, color=0.5)
    m.collide((2.4, 2.6, 0.46), (0, 1.3, 0))


@piece(far=70)
def ld_stove(m):
    """Iron stove with a pipe that rises 3.4 m."""
    m.lathe("black", [(0, 0.2), (0.32, 0.2), (0.36, 0.28), (0.36, 0.85), (0.3, 0.95), (0, 0.97)], seg=20)
    for i in range(4):
        d = ry(90 * i + 45) @ np.array([0.26, 0, 0])
        m.rod("black", (d[0] * 1.2, 0, d[2] * 1.2), (d[0], 0.24, d[2]), 0.03, seg=6)
    m.box("lamp_amber", (0.26, 0.2, 0.02), (0, 0.52, 0.355), bevel=0, color=0.6)
    for x in (-0.07, 0, 0.07):
        m.box("black", (0.02, 0.22, 0.02), (x, 0.52, 0.37), bevel=0)
    m.cyl("black", 0.08, 2.5, (0, 0.95, 0), seg=12)
    m.lathe("steel_bright", [(0, 0), (0.12, 0), (0.13, 0.08), (0.06, 0.17), (0, 0.18)], (0.12, 0.97, 0.08), seg=14)
    m.collide((0.75, 1.1, 0.75), (0, 0.55, 0))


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
        m.box("concrete", (0.5, 0.3, 0.5), f + [0, 0.1, 0], bevel=0.03)
    m.rod("steel", (-1.4, 12.4, 0), (1.4, 12.4, 0), 0.03, seg=6)
    for i in range(3):
        d = ry(120 * i) @ np.array([0.28, 0, 0])
        m.rod("steel", (-1.4, 12.75, 0), np.array([-1.4, 12.75, 0]) + d, 0.012, seg=5)
        m.sphere("white", 0.09, np.array([-1.4, 12.75, 0]) + d, seg=8, rings=5)
    m.rod("steel", (-1.4, 12.4, 0), (-1.4, 12.8, 0), 0.015, seg=5)
    m.box("orange_panel", (0.02, 0.3, 0.7), (1.4, 12.8, 0.25), bevel=0)
    m.rod("steel", (1.4, 12.4, 0), (1.4, 12.9, 0), 0.015, seg=5)
    m.box("white", (0.55, 0.7, 0.55), (0, 1.6, 0.6), bevel=0.03)
    for i in range(5):
        m.box("white", (0.57, 0.03, 0.57), (0, 1.35 + 0.12 * i, 0.6), rx(12), bevel=0)
    m.sphere("lamp_red", 0.1, (0, 13.2, 0), seg=8, rings=5)
    m.collide((0.9, 13, 0.9), (0, 6.5, 0))


@piece(far=90)
def ld_hammock(m):
    """Hammock along X between two posts, 3 m."""
    for x in (-1.5, 1.5):
        m.rod("timber", (x, 0, 0), (x * 1.08, 1.7, 0), 0.05, seg=8, caps=True)
        m.rod("steel_dark", (x * 1.06, 1.5, 0), (x * 0.72, 1.02, 0), 0.01, seg=4)
    m.sheet("cloth", lambda u, v: (-1.05 + 2.1 * u, 1.0 - 0.5 * math.sin(math.pi * u) - 0.16 * math.sin(math.pi * v), (v - 0.5) * (0.35 + 0.55 * math.sin(math.pi * u))),
            16, 8, color=lambda u, v: "#C9D2B8" if int(v * 7.99) % 2 else "#B5734C")
    m.collide((3.2, 1.0, 0.7), (0, 0.5, 0))


@piece(far=120)
def ld_dead_bed(m):
    """A crop bed from the blight year: grey stalks, one side burst."""
    g = np.random.default_rng(66)
    m.box("timber", (6.4, 0.46, 0.05), (0, 0.23, -0.55), bevel=0.008, color=0.55)
    m.box("timber", (3.6, 0.46, 0.05), (-1.4, 0.23, 0.55), bevel=0.008, color=0.55)
    m.box("timber", (2.6, 0.05, 0.4), (1.7, 0.04, 0.95), ry(9), bevel=0.008, color=0.5)
    for x in (-3.2, 3.2):
        m.box("timber", (0.05, 0.46, 1.1), (x, 0.23, 0), bevel=0.008, color=0.5)
    m.sheet("clay", lambda u, v: ((u - 0.5) * 6.3, 0.4 - 0.36 * max(0, (0.5 - v) * 2 * (u > 0.62)) + 0.03 * math.sin(31 * u), (0.5 - v) * 1.1), 30, 5, color="#4A443C", both=False)
    n = 300
    p = np.column_stack([g.uniform(-3, 3, n), np.full(n, 0.36), g.uniform(-0.45, 0.2, n)])
    leaves(m, p, (0, 1, 0), 0.75, g, ("#6B665A", "#57534A", "#7A7363"), 0.05, 0.35, 0.5)
    leaves(m, p[:160], (0, 0.3, 0), 0.3, g, ("#5E5A50", "#4C4940"), 0.6, 0.6, 1.0)
    m.collide((6.4, 0.46, 1.15), (0, 0.23, 0))


@piece()
def ld_dead_tree(m):
    g = np.random.default_rng(67)
    m.lathe("timber_dark", [(0.26, 0), (0.17, 0.4), (0.13, 1.4), (0.1, 2.4)], seg=8, color=0.7)
    for i in range(9):
        a, h = 2.4 * i, 1.4 + 0.14 * i
        d = np.array([math.cos(a), 0.0, math.sin(a)])
        q = np.array([0, h, 0]) + d * 1.0 + [0, 0.8, 0]
        e = q + d * 0.8 + [0, g.uniform(0.2, 0.9), 0]
        m.tube("timber_dark", smooth_path([(0, h, 0), q, e], 3), 0.045, seg=5, color=0.7)
        for _ in range(3):
            f = q + (e - q) * g.random()
            m.rod("timber_dark", f, f + g.normal(0, 0.35, 3) + [0, 0.35, 0], 0.014, seg=4, color=0.7)
    m.collide((0.4, 2.4, 0.4), (0, 1.2, 0))


@piece(far=90)
def ld_still(m):
    """A smuggler's still: copper pot, coil and jars."""
    m.lathe("steel", [(0, 0.35), (0.42, 0.36), (0.5, 0.6), (0.48, 1.0), (0.2, 1.3), (0.1, 1.6), (0, 1.62)], seg=20, color=BRONZE)
    m.box("steel_dark", (0.9, 0.3, 0.9), (0, 0.17, 0), bevel=0.03)
    m.box("lamp_amber", (0.4, 0.1, 0.02), (0, 0.18, 0.46), bevel=0, color=0.5)
    c = [(0, 1.6, 0), (0.5, 1.75, 0)] + [(1.0 + 0.2 * math.cos(t), 1.45 - 0.045 * t, 0.2 * math.sin(t)) for t in np.linspace(0, 19, 60)]
    m.tube("steel", c, 0.022, seg=6, color=BRONZE)
    m.lathe("blue_grey", [(0.3, 0), (0.3, 0.55), (0.28, 0.55), (0.28, 0.05)], (1.0, 0, 0), seg=18)
    for i in range(5):
        m.lathe("glass_dark", [(0, 0), (0.07, 0), (0.07, 0.17), (0.03, 0.22), (0.03, 0.27)], (1.55 + 0.17 * (i % 3), 0, 0.17 * (i // 3)), seg=10)
    m.collide((1.7, 1.4, 1.0), (0.45, 0.7, 0))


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


def swing(p, name, at, yaw, seconds=1.0, way=1, piece_name="ld_leaf"):
    """Sliding door standing at `at`, facing `yaw`; it slides to its own right (or left with way=-1)."""
    r = ry(yaw)
    p.moving(name, "door", Mesh().merge(KIT.pieces[piece_name]), at, r @ np.array([way * (DOOR[0] + 0.1), 0, 0]), seconds, yaw=yaw, radius=2.2)


def ring_door(p, name, r, n, i, y=0.0, at=(0, 0, 0), t=0.24, seconds=1.0):
    """Door leaf for side i of a ring_wall, sliding along its outside."""
    q = side(n, i)
    swing(p, name, np.add(at, q @ np.array([0, y, r + t + 0.1])), 360.0 * i / n, seconds)


def stand_in(p, color, seed, r=900.0, mat="rock"):
    """Ground for the capture tool only. `standin_ship` is the one group the client hides in play."""
    p.own_mesh("standin_ground", ground(Mesh(), r, color, seed, mat), group="standin_ship", solid=False)
