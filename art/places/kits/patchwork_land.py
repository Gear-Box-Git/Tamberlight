"""Patchwork Union on the ground: what the Union builds when there is weather, dirt and a horizon.

Shares paint, walls and doors with patchwork.py. Ground sites stand on a footing whose top is y=0 and whose sides go
down FOOT metres, so the land under it only has to be flat to within that. Ramps carry people and rovers off its edge.
"""
import math

import numpy as np

from ..kit.mesh import I3, Mesh, rx, ry, rz
from ..kit.place import Kit
from .patchwork import CREAM, GREEN, GREY, ORANGE, PAINT, hand, heap, lattice, paint, pick

KIT = Kit("patchwork_land")
piece = KIT.piece
FOOT = 3.0


# ---------------------------------------------------------------- ground works
def footing(m, rects, mat="apron", color=1.0, holes=()):
    """Made ground: (x0, x1, z0, z1) slabs that may touch but not overlap. `holes` are left out for rooms with floors."""
    for hx0, hx1, hz0, hz1 in holes:
        out = []
        for x0, x1, z0, z1 in rects:
            a, b, c, d = max(x0, hx0), min(x1, hx1), max(z0, hz0), min(z1, hz1)
            if a >= b or c >= d:
                out.append((x0, x1, z0, z1))
            else:
                out += [r for r in ((x0, x1, z0, c), (x0, x1, d, z1), (x0, a, c, d), (b, x1, c, d)) if r[1] - r[0] > 1e-6 and r[3] - r[2] > 1e-6]
        rects = out
    for x0, x1, z0, z1 in rects:
        m.slab(mat, x0, x1, -FOOT, 0, z0, z1, skip="-y", color=color)
        m.collide((x1 - x0, FOOT, z1 - z0), ((x0 + x1) / 2, -FOOT / 2, (z0 + z1) / 2))
    return m


def ramp(m, x, z, yaw, width=5.0, mat="apron", color=1.0, run=12.0, drop=2.4):
    """Slope leaving the footing at (x, z), downhill along +Z turned by `yaw`."""
    r, a, t = ry(yaw), math.degrees(math.atan2(drop, run)), 0.5
    q = r @ rx(a)
    size = (width, t, math.hypot(run, drop))
    at = np.array([x, 0, z]) + r @ np.array([0, -drop / 2, run / 2]) - q[:, 1] * t / 2
    m.box(mat, size, at, q, skip="-y", color=color)
    m.collide(size, at, q)
    return m


def octagon(m, a, y, mat="grating", trim="yellow", t=0.25):
    """Eight-sided deck, `a` from the middle to each flat side, top at y."""
    c = a / math.cos(math.pi / 8)
    ring = [(c * math.cos(t0), c * math.sin(t0)) for t0 in np.radians(22.5 + 45 * np.arange(8))]
    m.prism("steel_dark", ring, t - 0.03, (0, y - t, 0), color=0.7)
    m.prism(mat, ring, 0.0, (0, y - 0.01, 0), bottom=False)
    side = 2 * a * math.tan(math.pi / 8)
    for k in range(8):
        q = ry(45 * k)
        m.box(trim, (side + 0.1, t + 0.05, 0.1), q @ np.array([0, y - t / 2, a]), q, bevel=0.02)
        if k < 4:
            m.collide((side, t, 2 * a), (0, y - t / 2, 0), q)
    return m


def rail(m, a, b, mat="yellow", solid=True):
    """Hand rail between two points at floor height."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    up, L = np.array([0, 1.0, 0]), float(np.linalg.norm(b - a))
    for h in (0.55, 1.05):
        m.rod(mat, a + up * h, b + up * h, 0.024, seg=6)
    n = max(1, round(L / 1.6))
    for i in range(n + 1):
        p = a + (b - a) * i / n
        m.rod(mat, p, p + up * 1.05, 0.026, seg=6)
    if solid:
        d = (b - a) / L
        q = np.column_stack([d, up, np.cross(d, up)])
        m.collide((L + 0.1, 1.1, 0.26), (a + b) / 2 + up * 0.55, q)
    return m


def clad(m, x0, x1, z0, z1, y0, y1, seed, zone=0, openings=(), roof=True, cell=1.3, t=0.42, skip=()):
    """Outside of a rectangular room: mismatched sheet, `t` clear of the room's own walls.
    `openings` are (side, centre, width, height) with side "x-", "x+", "z-" or "z+", measured from y0."""
    g = np.random.default_rng(seed)
    x0, x1, z0, z1 = x0 - t, x1 + t, z0 - t, z1 + t
    for side, q, w, at in (("z-", ry(180), x1 - x0, (0, z0)), ("z+", I3, x1 - x0, (0, z1)), ("x-", ry(-90), z1 - z0, (x0, 0)), ("x+", ry(90), z1 - z0, (x1, 0))):
        if side in skip:
            continue
        mid = np.array([(x0 + x1) / 2, y0, z1 if side == "z+" else z0]) if side[0] == "z" else np.array([x1 if side == "x+" else x0, y0, (z0 + z1) / 2])
        along = q[:, 0]
        c0 = float(along @ mid)
        cols = [(c * (1 if along.sum() > 0 else -1) - c0, ww, h) for s, c, ww, h in openings if s == side]
        n, k = max(1, round(w / cell)), max(1, round((y1 - y0) / cell))
        dx, dy = w / n, (y1 - y0) / k
        for i in range(n):
            for j in range(k):
                a, b = -w / 2 + dx * i, dy * j
                if any(a < c + ww / 2 + 0.02 and a + dx > c - ww / 2 - 0.02 and b < h - 0.02 for c, ww, h in cols):
                    # cut the sheet round the opening
                    c, ww, h = next(o for o in cols if a < o[0] + o[1] / 2 + 0.02 and a + dx > o[0] - o[1] / 2 - 0.02)
                    bits = [(a, min(a + dx, c - ww / 2), b, b + dy), (max(a, c + ww / 2), a + dx, b, b + dy),
                            (max(a, c - ww / 2), min(a + dx, c + ww / 2), max(b, h), b + dy)]
                else:
                    bits = [(a, a + dx, b, b + dy)]
                col, d = pick(g, zone + i // 4), 0.07 + 0.06 * g.random()
                for u0, u1, v0, v1 in bits:
                    if u1 - u0 > 0.05 and v1 - v0 > 0.05:
                        m.box(PAINT, (u1 - u0 - 0.02, v1 - v0 - 0.02, d), mid + q @ np.array([(u0 + u1) / 2, (v0 + v1) / 2, d / 2]), q, bevel=0.01, color=col)
        for c, ww, h in cols:
            for s in (-1, 1):
                m.box("rust", (0.12, h, t + 0.2), mid + q @ np.array([c + s * (ww / 2 + 0.05), h / 2, -t / 2 + 0.1]), q, bevel=0.01)
            m.box("rust", (ww + 0.2, 0.12, t + 0.2), mid + q @ np.array([c, h + 0.05, -t / 2 + 0.1]), q, bevel=0.01)
    for x in (x0, x1):
        for z in (z0, z1):
            m.box("steel_dark", (0.22, y1 - y0, 0.22), (x, (y0 + y1) / 2, z))
    if roof:
        n = max(1, round((x1 - x0) / 1.2))
        d = (x1 - x0 + 0.5) / n
        for i in range(n):
            m.box(PAINT, (d + 0.03, 0.05, z1 - z0 + 0.5), (x0 - 0.25 + d * (i + 0.5), y1 + 0.08 + 0.03 * (i % 2), (z0 + z1) / 2), rz(1.5 if i % 2 else -1.5), bevel=0,
                  color=pick(g, zone + 1 + i // 5))
        m.collide((x1 - x0, 0.3, z1 - z0), ((x0 + x1) / 2, y1, (z0 + z1) / 2))
    return m


def barrel(m, r, z0, z1, mat, color=1.0, rib="yellow", every=2.0, seg=16, solid=True, both=True):
    """Half-round vault along Z on the ground: the lining, its ribs and what stops you walking through it."""
    m.sheet(mat, lambda u, v: (r * math.cos(math.pi * u), r * math.sin(math.pi * u), z0 + (z1 - z0) * v), seg, max(1, round((z1 - z0) / 2)), color=color, both=both)
    n = round((z1 - z0) / every)
    for i in range(n + 1):
        z = z0 + (z1 - z0) * i / n
        m.tube(rib, [((r - 0.04) * math.cos(t), (r - 0.04) * math.sin(t), z) for t in np.linspace(0, math.pi, seg + 1)], 0.07, seg=6, caps=False)
    if solid:
        for k in range(8):
            q = rz(22.5 * k + 11.25)
            m.collide((0.3, 2 * r * math.tan(math.pi / 16), z1 - z0), q @ np.array([r + 0.13, 0, 0]) + [0, 0, (z0 + z1) / 2], q)
    return m


def gable(m, r, z, door=None, mat=PAINT, color=1.0, t=0.2, cy=0.0):
    """Flat end for a barrel (or a drum with its middle `cy` up), with a (width, height) doorway in the middle."""
    low = math.asin(cy / r)
    arc = [(r * math.cos(a), -cy - r * math.sin(a)) for a in np.linspace(-low, math.pi + low, 19)]
    if door:
        w, h = door
        arc += [(-w / 2, 0), (-w / 2, -h), (w / 2, -h), (w / 2, 0)]
        for s in (-1, 1):
            m.collide(((r - w / 2), r * 0.8, t), (s * (r + w / 2) / 2, r * 0.4, z))
        m.collide((w, r + cy - h, t), (0, (r + cy + h) / 2, z))
    else:
        m.collide((2 * r, r * 0.9, t), (0, r * 0.45, z))
    m.prism(mat, arc, t, (0, 0, z - t / 2), rx(90), color=color)
    return m


def pad(p, m, name, x, z, r=9.0, size=(26, 24, 26), y=0.0):
    """Painted landing circle, its lamps and the volume ships use."""
    ring = lambda q: [(q * math.cos(t), q * math.sin(t)) for t in np.linspace(0, 2 * math.pi, 40, endpoint=False)]
    m.prism("paint_white", ring(r), 0.004, (x, y + 0.006, z), holes=[ring(r - 0.4)], bottom=False, color=0.75)
    for a in range(4):
        m.box("yellow", (0.35, 0.004, 2.2), np.array([x, y + 0.008, z]) + ry(90 * a) @ np.array([0, 0, r - 1.8]), ry(90 * a), bevel=0)
    for a in range(8):
        p.put("pw_deck_lamp", np.array([x, y, z]) + ry(45 * a + 22.5) @ np.array([0, 0, r + 0.8]), solid=False)
    p.volume(name, "pad", (x, y + size[1] / 2, z), size)


# ---------------------------------------------------------------- yard
def cube(m, seed):
    """Crushed scrap, 1.6 m."""
    g = np.random.default_rng(seed)
    m.box("rust", (1.5, 1.5, 1.5), (0, 0.78, 0), bevel=0.08, color=0.42)
    for f in range(6):
        q = ry(90 * f) if f < 4 else rx(90 if f == 4 else -90)
        for _ in range(13):
            s = g.uniform(0.18, 0.62, 2)
            c = q @ np.array([*g.uniform(-0.75 + s / 2, 0.75 - s / 2), 0.735 + 0.03 * g.random()]) + [0, 0.78, 0]
            m.box(PAINT, (s[0], s[1], 0.05), c, q @ rz(g.uniform(-9, 9)) @ rx(g.uniform(-5, 5)), bevel=0, color=pick(g, int(g.integers(6))) * g.uniform(0.35, 0.8))
    return m


for _i in range(3):
    cube(KIT.add(f"pl_cube_{'abc'[_i]}", Mesh(), 260), _i).collide((1.56, 1.56, 1.56), (0, 0.78, 0))


@piece(far=300)
def pl_fence_4(m):
    """Yard fence, 4 m along X: hull panels stood on end. Seen from both sides."""
    g = np.random.default_rng(3)
    x = -2.0
    while x < 1.95:
        w = min(0.5 + 0.7 * g.random(), 2 - x)
        h = 2.3 + 0.9 * g.random()
        m.box(PAINT, (w - 0.02, h, 0.07), (x + w / 2, h / 2 - 0.1, 0.03 * g.normal()), bevel=0.01, color=pick(g, int(x + 3)))
        x += w
    for y in (0.5, 1.9):
        m.box("rust", (4, 0.09, 0.09), (0, y, 0.09), bevel=0)
    m.collide((4.02, 2.7, 0.26), (0, 1.35, 0))


@piece(far=120)
def pl_tyre(m):
    """Rover tyre lying flat, 1.3 m across."""
    m.lathe("rubber", [(0.34, 0.04), (0.55, 0), (0.65, 0.07), (0.65, 0.36), (0.55, 0.42), (0.34, 0.38), (0.34, 0.04)], seg=20)
    for i in range(20):
        q = ry(18 * i)
        m.box("rubber", (0.06, 0.4, 0.09), q @ np.array([0.655, 0.21, 0]), q, bevel=0)
    m.collide((1.1, 0.42, 1.1), (0, 0.21, 0))


@piece(far=250)
def pl_rover(m):
    """Six-wheel rover with one wheel off and its lid up, 4.6 m long, nose to +Z."""
    m.box(PAINT, (1.7, 0.5, 4.2), (0, 0.95, 0), bevel=0.1, color=paint(ORANGE))
    m.box("steel_dark", (1.3, 0.25, 4.3), (0, 0.68, 0))
    m.box(PAINT, (1.65, 0.8, 1.7), (0, 1.55, -0.5), bevel=0.15, color=paint(CREAM))
    m.box("glass_dark", (1.5, 0.55, 0.05), (0, 1.62, 0.37), rx(-12), bevel=0)
    for s in (-1, 1):
        m.box("glass_dark", (0.04, 0.45, 1.2), (s * 0.83, 1.66, -0.5), bevel=0)
        for k, z in enumerate((-1.5, 0, 1.5)):
            m.rod("steel", (s * 0.6, 0.55, z), (s * 0.95, 0.55, z), 0.07)
            if (s, k) != (1, 2):
                m.lathe("rubber", [(0.2, 0), (0.48, 0.02), (0.55, 0.08), (0.55, 0.34), (0.48, 0.4), (0.2, 0.42)], (s * 0.85, 0.55, z), rz(-90 * s), seg=16)
                m.cyl("steel", 0.2, 0.05, (s * 1.24, 0.55, z), rz(-90 * s), seg=10)
    m.box(PAINT, (1.5, 0.05, 1.3), (0, 1.75, 1.55), rx(-52), color=paint(ORANGE))
    m.box("steel_dark", (1.1, 0.3, 1.1), (0, 1.25, 1.35), bevel=0.05)
    m.box("yellow", (0.3, 0.45, 0.3), (0.95, 0.23, 1.5))
    m.collide((2.4, 1.9, 4.4), (0, 0.98, 0))


@piece(far=400)
def pl_rib(m):
    """Half a ship's frame stood up as an arch, 12 m wide, 7 m high."""
    pts = [(6.0 * math.cos(t), 7.0 * math.sin(t)) for t in np.linspace(0, math.pi, 15)]
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        m.beam("rust", (x0, y0, 0), (x1, y1, 0), 0.34, 0.22)
        m.beam("steel_dark", (x0 * 0.92, y0 * 0.92, 0), (x1 * 0.92, y1 * 0.92, 0), 0.08)
        m.beam("steel_dark", (x0 * 0.92, y0 * 0.92, 0), (x1, y1, 0), 0.06)
    for s in (-1, 1):
        m.collide((0.6, 3.0, 0.5), (s * 5.85, 1.5, 0))


@piece()
def pl_tower_crane(m):
    """Yard crane: 24 m mast, jib along +X, a claw hanging at 14 m out. The ladder up its -Z side is the site's to add."""
    t = Mesh()
    lattice(t, 0.8, 24, mat="yellow", chord=0.16, web=0.08, bays=12, seed=4, solid=False)
    m.merge(t, (0, 12, 0), rx(-90))
    m.box("steel_dark", (3.4, 0.8, 3.4), (0, 0.4, 0), bevel=0.05, solid=True)
    m.box(PAINT, (1.7, 1.9, 1.7), (1.9, 22.6, 0.3), bevel=0.08, color=paint(GREEN))
    m.box("glass_dark", (0.05, 1.0, 1.4), (2.78, 22.9, 0.3), bevel=0)
    for y, z in ((24.2, -0.6), (24.2, 0.6), (25.4, 0)):
        m.box("yellow", (30, 0.16, 0.16), (9, y, z), bevel=0)
    for i in range(20):
        x = -6 + 1.5 * i
        for z in (-0.6, 0.6):
            m.beam("yellow", (x, 24.2, z), (x + 0.75, 25.4, 0), 0.07)
            m.beam("yellow", (x + 0.75, 25.4, 0), (x + 1.5, 24.2, z), 0.07)
    m.box("concrete", (2.4, 1.6, 1.6), (-4.6, 23.4, 0), bevel=0.05)
    m.rod("steel", (0, 24, 0), (0, 28, 0), 0.1)
    for x in (-5.5, 16):
        m.rod("steel_dark", (0, 28, 0), (x, 25.4, 0), 0.04, seg=5)
    for z in (-0.1, 0.1):
        m.rod("black", (14, 24.2, z), (14, 9.6, z), 0.025, seg=5)
    m.cyl("red", 0.35, 0.6, (14, 9.0, 0), seg=12)
    for i in range(5):
        q = ry(72 * i)
        for (r0, y0), (r1, y1) in zip(((0.25, 9.0), (0.95, 8.5), (0.9, 7.6)), ((0.95, 8.5), (0.9, 7.6), (0.2, 7.1))):
            m.beam("rust", q @ np.array([r0, y0, 0]) + [14, 0, 0], q @ np.array([r1, y1, 0]) + [14, 0, 0], 0.26, 0.15)
    m.collide((1.7, 23.2, 1.7), (0, 12.4, 0)).collide((30, 1.4, 1.4), (9, 24.8, 0))


@piece(far=300)
def pl_press(m):
    """Scrap press, 5 x 3.4 m, 5 m high, a cube half out of its mouth (+Z)."""
    for x in (-2.2, 2.2):
        for z in (-1.4, 1.4):
            m.box("yellow", (0.5, 5, 0.5), (x, 2.5, z), bevel=0.04)
    m.box("steel_dark", (5, 0.6, 3.4), (0, 0.3, 0), bevel=0.05)
    m.box(PAINT, (5, 0.9, 3.4), (0, 4.7, 0), bevel=0.06, color=paint(ORANGE))
    m.box("steel", (3.6, 0.5, 2.6), (0, 2.9, 0), bevel=0.04)
    for x in (-1.1, 1.1):
        m.cyl("steel_bright", 0.22, 1.3, (x, 3.1, 0), seg=14)
    for s in (-1, 1):
        m.box("rust", (0.15, 2.4, 2.6), (s * 1.95, 1.7, 0), bevel=0)
    cube(m, 9)
    hand(m, "HANDS OUT", 0.5, (0, 4.5, 1.7), seed=4)
    m.collide((5, 5.1, 3.4), (0, 2.55, 0))


# ---------------------------------------------------------------- farm
@piece()
def pl_glass_4(m):
    """4 m of greenhouse, 3 m radius, along Z: cockpit canopies riveted edge to edge."""
    barrel(m, 3.0, -2, 2, "glass", rib="white", every=2.0, seg=10)
    for s in (-1, 1):
        m.box(PAINT, (0.12, 0.7, 4), (s * 3.0, 0.3, 0), bevel=0.01, color=paint(GREEN))
        a = math.radians(45)
        m.box("steel", (0.06, 0.06, 4), (s * 3 * math.cos(a), 3 * math.sin(a), 0), bevel=0)
    m.box("steel", (0.08, 0.08, 4), (0, 2.97, 0), bevel=0)


def bed(m, seed, leaf, fruit=None, h=0.8):
    """Raised planting bed 1.3 x 3.8 m along Z, in a split fuel tank."""
    g = np.random.default_rng(seed)
    m.box(PAINT, (1.3, 0.5, 3.8), (0, 0.25, 0), bevel=0.06, color=pick(g, seed))
    m.box("clay", (1.18, 0.02, 3.68), (0, 0.5, 0), bevel=0, color=0.35)
    for i in range(3):
        for j in range(9):
            x, z = -0.4 + 0.4 * i + g.normal(0, 0.04), -1.65 + 0.41 * j + g.normal(0, 0.04)
            k = h * (0.7 + 0.5 * g.random())
            for n in range(8):
                q = ry(45 * n + 50 * g.random()) @ rx(28 + 25 * g.random())
                m.box("foliage", (0.09, k, 0.005), np.array([x, 0.5, z]) + q @ np.array([0, k / 2, 0]), q, bevel=0, color=np.array(leaf) * (0.7 + 0.3 * g.random()))
            if fruit and g.random() < 0.7:
                m.sphere("skin_fruit", 0.06, (x + g.normal(0, 0.08), 0.5 + k * 0.6, z + g.normal(0, 0.08)), seg=7, rings=4, color=fruit)
    m.collide((1.3, 0.9, 3.8), (0, 0.45, 0))


bed(KIT.add("pl_bed_greens", Mesh(), 90), 1, (0.8, 1.0, 0.7), h=0.45)
bed(KIT.add("pl_bed_red", Mesh(), 90), 2, (0.6, 0.85, 0.5), "#B03A22", 1.1)
bed(KIT.add("pl_bed_gold", Mesh(), 90), 3, (1.0, 0.95, 0.45), "#D9A033", 0.9)


@piece()
def pl_wind_pump(m):
    """Many-bladed wind pump on a 9 m lattice, blades to +Z."""
    for a in range(4):
        q = ry(90 * a + 45)
        m.beam("steel", q @ np.array([1.5, 0, 0]), q @ np.array([0.25, 9, 0]), 0.12)
        for k in range(4):
            r0, r1 = 1.5 - 1.25 * k / 4, 1.5 - 1.25 * (k + 1) / 4
            m.beam("steel", q @ np.array([r0, 2.25 * k, 0]), ry(90) @ q @ np.array([r1, 2.25 * (k + 1), 0]), 0.06)
    m.cyl("rust", 0.2, 1.1, (0, 9.1, -0.4), rx(90), seg=10)
    for i in range(14):
        q = rz(360 / 14 * i)
        m.box(PAINT, (0.42, 1.5, 0.03), q @ np.array([0, 1.25, 0]) + [0, 9.1, 0.8], q @ ry(24), bevel=0, color=paint([CREAM, ORANGE, GREY][i % 3]))
    m.lathe("steel", [(1.95, -0.03), (2.02, -0.03), (2.02, 0.03), (1.95, 0.03)], (0, 9.1, 0.8), rx(90), seg=28)
    m.box(PAINT, (0.04, 1.0, 1.6), (0, 9.2, -1.9), bevel=0, color=paint(GREEN))
    m.beam("steel", (0, 9.1, -0.4), (0, 9.1, -1.4), 0.08)
    m.collide((2.0, 9, 2.0), (0, 4.5, 0))


@piece()
def pl_water_tower(m):
    """Round tank off a gas skimmer on four legs, 12 m."""
    for a in range(4):
        q = ry(90 * a + 45)
        m.beam("yellow", q @ np.array([3.1, 0, 0]), q @ np.array([2.2, 7.2, 0]), 0.28)
        m.beam("rust", q @ np.array([3.0, 0.6, 0]), ry(90) @ q @ np.array([2.3, 6.6, 0]), 0.1)
        m.beam("rust", ry(90) @ q @ np.array([3.0, 0.6, 0]), q @ np.array([2.3, 6.6, 0]), 0.1)
        m.collide((0.5, 7.2, 0.5), q @ np.array([2.65, 3.6, 0]))
    m.sphere(PAINT, 3.0, (0, 9.2, 0), seg=28, rings=16, squash=0.92, color=paint(CREAM))
    m.lathe("rust", [(3.0, -0.12), (3.1, -0.12), (3.1, 0.12), (3.0, 0.12)], (0, 9.2, 0), seg=28)
    m.cyl("steel", 0.18, 6.6, seg=10)
    m.box("red", (0.5, 0.9, 0.4), (0, 0.45, 0.3), bevel=0.04)
    m.collide((5.2, 5.4, 5.2), (0, 9.2, 0)).collide((0.6, 3, 0.8), (0, 1.5, 0.15))


# ---------------------------------------------------------------- cold places
@piece(far=80)
def pl_stove(m):
    """Stove made from a small rocket bell, 2 m, with a hot grate to +Z."""
    m.lathe("rust", [(0.95, 0), (0.8, 0.35), (0.55, 0.85), (0.3, 1.3), (0.2, 1.5), (0.2, 2.0)], seg=22)
    m.box("black", (0.62, 0.4, 0.3), (0, 0.4, 0.62), rx(-28), bevel=0.03)
    m.box("lamp_amber", (0.46, 0.24, 0.02), (0, 0.43, 0.79), rx(-28), bevel=0, color=0.7)
    for x in (-0.15, 0, 0.15):
        m.box("black", (0.03, 0.28, 0.03), (x, 0.44, 0.81), rx(-28), bevel=0)
    m.lathe("steel", [(1.0, 0.05), (1.05, 0.08), (1.0, 0.11)], seg=22)
    m.cyl("teal", 0.13, 0.2, (0.42, 1.02, 0.1), seg=12)
    m.collide((1.6, 1.9, 1.6), (0, 0.95, 0))


@piece(far=200)
def pl_drift(m):
    """Wind-packed snow or dust, about 7 x 4 m and 1.1 m high. Tint it to suit the moon."""
    g = np.random.default_rng(2)
    a = g.uniform(0, 6.28, 6)

    def f(u, v):
        t, d = 2 * math.pi * u, v
        r = 1 + 0.12 * math.sin(2 * t + a[0]) + 0.08 * math.sin(3 * t + a[1])
        return 3.5 * r * d * math.cos(t), 1.2 * (1 - d * d) ** 1.4 - 0.12, 2.0 * r * d * math.sin(t)

    m.sheet("paint_white", lambda u, v: f(-u, v), 24, 7, both=True)
    m.collide((4.6, 0.7, 2.6), (0, 0.33, 0))


@piece()
def pl_balloon(m):
    """Weather balloon on 16 m of line."""
    m.lathe(PAINT, [(0, 14.2), (0.35, 14.3), (1.2, 15.2), (1.75, 16.4), (1.8, 17.2), (1.4, 18.3), (0.7, 18.9), (0, 19.0)], seg=22, color=paint(ORANGE, 0.95))
    for i in range(8):
        q = ry(45 * i)
        m.tube(PAINT, [q @ np.array([r, y, 0]) for r, y in ((0.36, 14.3), (1.22, 15.2), (1.78, 16.4), (1.83, 17.2), (1.42, 18.3), (0.7, 18.92))], 0.03, seg=5, color=paint(CREAM), caps=False)
    m.rod("black", (0, 0.4, 0), (0, 14.2, 0), 0.015, seg=5)
    m.box("steel_dark", (0.5, 0.35, 0.5), (0, 12.8, 0))
    m.sphere("lamp_red", 0.09, (0, 12.55, 0), seg=8, rings=4)
    m.box("steel_dark", (0.7, 0.4, 0.5), (0, 0.2, 0), solid=True)


@piece()
def pl_vane(m):
    """Cup wind gauge and vane, 2.4 m."""
    m.rod("steel", (0, 0, 0), (0, 2.2, 0), 0.035)
    for i in range(3):
        d = ry(120 * i) @ np.array([0.5, 0, 0])
        m.rod("steel", (0, 2.2, 0), d + [0, 2.2, 0], 0.015, seg=5)
        m.sphere("red", 0.12, d + [0, 2.2, 0], seg=10, rings=5)
    m.box(PAINT, (0.02, 0.3, 0.5), (0, 1.7, -0.6), bevel=0, color=paint(ORANGE))
    m.rod("steel", (0, 1.7, -0.6), (0, 1.7, 0.6), 0.018, seg=5)


@piece()
def pl_turbine(m):
    """Upright wind turbine for bad weather, 5 m."""
    m.cyl("steel_dark", 0.35, 0.3, seg=12)
    m.rod("steel", (0, 0, 0), (0, 5, 0), 0.09)
    for i in range(3):
        q = ry(120 * i)
        pts = [q @ np.array([1.1 * math.sin(math.pi * t) + 0.06, 1.4 + 3.4 * t, 0]) for t in np.linspace(0, 1, 9)]
        for a, b in zip(pts, pts[1:]):
            m.beam(PAINT, a, b, 0.05, 0.3, color=paint([CREAM, ORANGE, GREEN][i]))
    m.collide((0.5, 5, 0.5), (0, 2.5, 0))


# ---------------------------------------------------------------- shared by land and den
@piece(far=100)
def pl_radio_rack(m):
    """Two bays of radio gear from five makers, 1.6 m wide, 2.2 m high."""
    g = np.random.default_rng(14)
    m.box("steel_dark", (1.6, 2.2, 0.55), (0, 1.1, 0), bevel=0.02, solid=True)
    for s in (-0.4, 0.4):
        y = 0.12
        while y < 1.95:
            h = [0.14, 0.2, 0.3][g.integers(3)]
            m.box(PAINT, (0.72, h - 0.02, 0.04), (s, y + h / 2, 0.29), bevel=0.006, color=pick(g, int(g.integers(6))))
            for k in range(int(g.integers(2, 6))):
                m.box(["lamp_green", "lamp_amber", "lamp_red"][g.integers(3)], (0.025, 0.025, 0.01), (s - 0.28 + 0.09 * k, y + h / 2, 0.315), bevel=0, color=0.6)
            if h > 0.25:
                m.box("screen_lit", (0.2, 0.16, 0.01), (s + 0.2, y + h / 2, 0.315), bevel=0, color=0.4)
            y += h
    for x in (-0.6, 0.1, 0.5):
        m.tube("black", [(x, 2.2, -0.1), (x, 2.45, -0.1), (x + 0.2, 2.6, -0.25)], 0.03, seg=6)


@piece(far=100)
def pl_bar(m):
    """Bar counter 3.6 m, built on a torpedo case, bottles behind. Faces +Z."""
    m.box(PAINT, (3.6, 0.95, 0.5), (0, 0.475, 0), bevel=0.12, color=paint("#6F7274"))
    m.box("timber_dark", (3.8, 0.07, 0.75), (0, 1.0, 0.05), bevel=0.02)
    for i in range(5):
        m.box("yellow", (0.12, 0.96, 0.51), (-1.6 + 0.8 * i, 0.475, 0), bevel=0.01)
    m.box("timber", (3.4, 1.7, 0.08), (0, 1.35, -1.35))
    for j in range(3):
        m.box("timber_dark", (3.4, 0.05, 0.28), (0, 0.9 + 0.5 * j, -1.2))
        for i in range(11):
            c = ["teal", "red", "lamp_amber", "glass_dark"][(i * 3 + j) % 4]
            m.cyl(c, 0.05, 0.26, (-1.5 + 0.3 * i, 0.93 + 0.5 * j, -1.2), seg=8, r2=0.025, color=0.6)
    for x in (-1.2, -0.4, 0.4, 1.2):
        m.cyl(PAINT, 0.2, 0.08, (x, 0.68, 0.85), seg=12, color=paint(ORANGE))
        m.cyl("steel_dark", 0.04, 0.68, (x, 0, 0.85), seg=8)
    m.collide((3.8, 1.05, 0.8), (0, 0.52, 0.05)).collide((3.4, 2.2, 0.4), (0, 1.1, -1.25))


@piece(far=80)
def pl_mattress(m):
    """Bed roll on a pallet, 2 x 0.9 m along X."""
    m.box("timber", (2.0, 0.12, 0.9), (0, 0.06, 0))
    m.box("linen", (1.9, 0.14, 0.82), (0, 0.19, 0), bevel=0.05)
    m.box("cloth", (1.25, 0.06, 0.86), (0.3, 0.28, 0), bevel=0.03, color=GREEN)
    m.box("linen", (0.36, 0.1, 0.6), (-0.7, 0.3, 0), bevel=0.04)
    m.collide((2.0, 0.3, 0.9), (0, 0.15, 0))


heap(KIT.add("pl_heap_big", Mesh(), 400), 7, 5.0, 4.2, 520, core=0.8)


# ---------------------------------------------------------------- building helpers
def holed_floor(m, y, x0, x1, z0, z1, hx0, hx1, hz0, hz1, t=0.3, mat=PAINT, color=None):
    """Slab with its top at y and a stairwell left out of it."""
    color = paint("#7A776F") if color is None else color
    for a, b, c, d in ((x0, hx0, z0, z1), (hx1, x1, z0, z1), (hx0, hx1, z0, hz0), (hx0, hx1, hz1, z1)):
        if b - a > 0.02 and d - c > 0.02:
            m.slab(mat, a, b, y - t, y, c, d, bevel=0, color=color, solid=True)
    return m


def shaft(m, x0, x1, z0, z1, y0, y1, t=0.1, mat="steel_dark"):
    """Four walls round a stairwell or ladder hole, outside the given opening."""
    for a, b, c, d in ((x0 - t, x0, z0 - t, z1 + t), (x1, x1 + t, z0 - t, z1 + t), (x0, x1, z0 - t, z0), (x0, x1, z1, z1 + t)):
        m.slab(mat, a, b, y0, y1, c, d, bevel=0, solid=True)
    return m


def porch(m, at, yaw, length, w=2.2, h=2.6, floor=False):
    """Lined passage from a room's door to the outer skin, running along +Z from `at`."""
    t, q = Mesh(), ry(yaw)
    for s in (-1, 1):
        t.slab("rust", *sorted((s * w / 2, s * (w / 2 + 0.12))), 0, h, 0, length, bevel=0.01, solid=True)
    t.slab("rust", -w / 2 - 0.12, w / 2 + 0.12, h, h + 0.12, 0, length, bevel=0.01, solid=True)
    t.slab("lamp_warm", -0.4, 0.4, h - 0.03, h, length / 2 - 0.05, length / 2 + 0.05, bevel=0)
    if floor:
        t.slab("steel", -w / 2, w / 2, -0.3, 0, 0, length, bevel=0, solid=True)
    m.merge(t, at, q)
    return m


def drum(m, r, y0, y1, seed, cuts=(), windows=0.2, seg=20):
    """A hull stood on end. `cuts` are (low, high) boxes in the site's own axes."""
    local = [((a[0], -b[2], a[1]), (b[0], -a[2], b[1])) for a, b in cuts]
    from .patchwork import hull
    t = hull(Mesh(), r, y0, y1, seed, seg=seg, cuts=local, windows=windows)
    m.merge(t, (0, 0, 0), rx(-90))
    return m


def climb(p, name, at, height, label="Climb"):
    """The point people use to go up or down a ladder standing at `at`."""
    p.point(name, "ladder", at, 1.6, label=label)
    p.points[-1].update(origin=np.asarray(at, float), travel=(0, height, 0))


def board(m, words, at, yaw=0.0, size=0.5, back=GREEN, ink=CREAM, tilt=0.0, seed=1):
    """Painted name board, facing +Z before `yaw`."""
    q = ry(yaw) @ rz(tilt)
    w = size * (0.6 * len(words) + 0.9)
    m.box(PAINT, (w, size * 1.6, 0.06), np.asarray(at, float), q, bevel=0.01, color=paint(back))
    hand(m, words, size, np.asarray(at, float) + q @ np.array([0, -size / 2, 0.03]), q, color=ink, seed=seed)
    return m
