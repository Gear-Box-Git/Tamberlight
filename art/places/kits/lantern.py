"""Lantern Gardens: glass garden drums, crops, trees, cottages and dock fittings.

The drums were cut from the settler ship Lantern. They do not turn: powered plates under the soil give weight.
Pivots
  lg_shell, lg_hoop, lg_cap*, lg_drum_far  sit on the drum axis, which runs along Z. The deck is AXIS metres below it.
  lg_deck, lg_path, lg_lawn, lg_pond   walking surface at y=0.
  lg_bed_*   crop beds, 6.4 m along X, centred.   lg_tree_*   stand on y=0.
  lg_cottage, props   stand on y=0, centred, front to +Z.
"""
import math

import numpy as np

from ..kit.fewer import fewer
from ..kit import borrow, screens
from ..kit.mesh import I3, SERIF, Mesh, rx, ry, rz, smooth_path
from ..kit.place import Kit
from . import props
from . import props_lantern as L
from .station import wall

KIT = Kit("lantern")
piece = KIT.piece

R, AXIS, BAY = 17.0, 6.0, 8.0            # drum radius, axis height over the deck, bay length
EDGE = math.sqrt(R * R - AXIS * AXIS)    # half width of the deck where it meets the glass
CREAM, SOIL = "#E6DDC4", "#5A4636"
GREENS = ("#5E8A3A", "#4C7A34", "#759C48", "#3F6A30")
CANOPY = ("#4F7234", "#3E5E2C", "#628140", "#557A3A")


# ---------------------------------------------------------------- growing things
def leaves(m, at, out, size, rng, colors, width=0.45, droop=0.25, jitter=0.5, mat="cloth"):
    """One folded leaf per row of `at`, growing along `out`. Leaves are shaded as one soft mass."""
    at, n = np.asarray(at, float).reshape(-1, 3), len(np.reshape(at, (-1, 3)))
    out = np.broadcast_to(np.asarray(out, float), (n, 3))
    d = out + rng.normal(0, jitter, (n, 3))
    d /= np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-6)
    side = np.cross(d, rng.normal(0, 1, (n, 3)) * 0.4 + [0, 1, 0])
    side /= np.maximum(np.linalg.norm(side, axis=1, keepdims=True), 1e-6)
    L = (np.broadcast_to(size, n) * rng.uniform(0.7, 1.25, n))[:, None]
    mid = at + d * L * 0.5
    tip = at + d * L - [0, 1, 0] * L * droop
    P = np.stack([at, mid + side * L * width / 2, tip, mid - side * L * width / 2], 1)
    N = np.cross(side, d)
    N *= np.where(N[:, 1:2] < 0, -1, 1)
    N = N + 0.8 * d + [0, 0.5, 0]
    N /= np.linalg.norm(N, axis=1, keepdims=True)
    pal = np.array([[(int(c[i:i + 2], 16) / 255) ** 2.2 for i in (1, 3, 5)] for c in colors])
    C = pal[rng.integers(len(pal), size=n)] * rng.uniform(0.7, 1.2, (n, 1))
    k = np.arange(n)[:, None] * 4
    m.add(mat, P.reshape(-1, 3), np.repeat(N, 4, 0), np.tile([(0, 0), (0.1, 0.05), (0, 0.1), (0.05, 0)], (n, 1)),
          np.vstack([k + [0, 1, 2], k + [0, 2, 3]]), np.repeat(C, 4, 0))
    return m


def ball(rng, n, r, at, squash=1.0, shell=0.55):
    """Points in the outer part of a ball, and the directions pointing out of it."""
    d = rng.normal(0, 1, (n, 3))
    d /= np.linalg.norm(d, axis=1, keepdims=True)
    return np.asarray(at) + d * [1, squash, 1] * (r * rng.uniform(shell, 1, (n, 1))), d


NEAR = 6            # full plants are drawn up to here (measured from the edge of their 48 m cell), simple copies beyond


def grown(name, fn, *a, far=0, **k):
    """A plant twice: with every leaf for close by, and `name`_far for the rest. put_plant() places both."""
    fn(KIT.add(name, Mesh(), NEAR), *a, **k)
    L.afar(fn, KIT.add(name + "_far", Mesh(), far, near=NEAR - 0.6), *a, **k)


def put_plant(p, name, at, yaw=0.0, scale=1.0, tint=None, solid=True):
    p.put(name, at, yaw, scale, tint=tint, solid=solid)
    p.put(name + "_far", at, yaw, scale, tint=tint, solid=False)


grown("lg_tree_orange", L.tree, 3.6, 1.35, 1, "orange")
grown("lg_tree_apple", L.tree, 4.4, 1.6, 2, "apple", ("#5F8340", "#4E7236", "#7C984C"))
grown("lg_tree_broad", L.tree, 7.0, 2.7, 3, colors=CANOPY, blobs=14, leaf=0.42)
grown("lg_tree_slim", L.tree, 6.4, 1.2, 4, colors=("#7F9A4C", "#94AB59", "#69883F"), leaf=0.28, width=0.82, mound=0.36)


BED_L, BED_W, BED_H = 6.4, 1.15, 0.5


def bed(m, fine, kind, seed):
    """Raised timber bed with one crop, a watering line on a valve and a name on a stake. `fine` takes what only shows close up."""
    g = np.random.default_rng(seed)
    L_, W, H = BED_L, BED_W, BED_H
    a, b = L.bed_frame(m, L_, W, H, g, fine)
    y = H - 0.045
    L.soil(m, a, b, y, seed, color="#5E4A30" if kind == "wheat" else L.SOIL, fine=fine)
    L.crop(m, kind, a, b, y, g, fine)
    L.drip(fine, -L_ / 2 - 0.06, L_ / 2 - 0.12, y + 0.01, {"lettuce": 0.175, "tomato": 0.12, "bean": 0.12}.get(kind, 0.0), 0.0)
    x = L_ / 2 - 0.2
    L.stick(fine, "timber_pale", (x, y - 0.05, W / 2 - 0.09), (x, y + 0.2, W / 2 - 0.09), 0.02, 0.012, 0.002)
    fine.box("paper", (0.19, 0.075, 0.01), (x, y + 0.2, W / 2 - 0.08), bevel=0, color="#D8CDB4")
    L.print_label(fine, "paper", {"berry": "BERRIES", "bean": "BEANS", "tomato": "TOMATO"}.get(kind, kind.upper()), 0.034, (x, y + 0.184, W / 2 - 0.0746), color="#1C1C1A")
    m.collide((L_, H, W), (0, H / 2, 0))
    if kind in ("tomato", "bean"):
        m.collide((L_ - 0.2, 1.8, 0.3), (0, H + 0.9, 0))
    return m


CROPS = ("lettuce", "tomato", "chard", "wheat", "bean", "cabbage", "berry")
for _i, _k in enumerate(CROPS):
    bed(KIT.add(f"lg_bed_{_k}", Mesh(), NEAR), KIT.add(f"lg_bed_{_k}_fine", Mesh(), 2, shadow=False), _k, 50 + _i)
    L.afar(bed, KIT.add(f"lg_bed_{_k}_far", Mesh(), 150, near=NEAR - 0.6), Mesh(), _k, 50 + _i)


def put_bed(p, crop, at, yaw=0.0, scale=1.0, tint=None, fine=True):
    """A crop bed in a place, with its screws, watering line, stalks and name, which are drawn only from nearby.
    `fine`: False leaves those out, for a bed nobody can come close to."""
    put_plant(p, f"lg_bed_{crop}", at, yaw, scale, tint)
    if fine:
        p.put(f"lg_bed_{crop}_fine", at, yaw, scale, tint=tint, solid=False)


def hedge(m):
    """Clipped hedge 4 m along X, 1 m high: a dark twiggy middle, short clipped shoots all over, stems going into earth."""
    g = np.random.default_rng(6)
    c = np.array([0.07, 0.085, 0.07])
    prof = [(-0.2, 0.09), (-0.25, 0.3), (-0.25, 0.75), (-0.2, 0.89), (0.0, 0.92), (0.2, 0.89), (0.25, 0.75), (0.25, 0.3), (0.2, 0.09)]
    bump = lambda x, k: 0.02 * math.sin(7 * x + k) + 0.015 * math.sin(17 * x - 2.3 * k)
    m.sheet("foliage", lambda u, v: ((u - 0.5) * 3.9, prof[round(v * 8)][1] + bump(u * 4, v * 8) * 0.5, prof[round(v * 8)][0] * (1 + 2 * bump(u * 4, v * 8 + 1))),
            30, 8, color=lambda u, v: c * (0.75 + 0.5 * abs(math.sin(31 * u + 5 * v))), both=False)
    for s in (-1, 1):
        m.prism("foliage", [(z, -y) for z, y in prof], 0.004, (s * 1.945, 0, 0), np.array([[0, 1, 0], [0, 0, -1], [1, 0, 0]], float), color=c)
    for i in range(13):
        x = -1.8 + 0.3 * i
        L.limb(m, [(x, -0.02, g.normal(0, 0.04)), (x + g.normal(0, 0.05), 0.2, g.normal(0, 0.05))], 0.02, 0.014, 5)
    L.soil(m, 4.0, 0.56, 0.015, 6, nx=16, nz=4, amp=0.012, clods=10)
    n = 1900
    f = g.random(n)
    x = g.uniform(-1.97, 1.97, n)
    y = g.uniform(0.08, 0.92, n)
    P = np.column_stack([x, y, np.where(f < 0.5, -0.272, 0.272)])
    D = np.column_stack([g.normal(0, 0.5, n), np.full(n, 0.55), np.sign(P[:, 2])])
    t = f > 0.72
    P[t] = np.column_stack([x[t], np.full(t.sum(), 0.925), g.uniform(-0.25, 0.25, t.sum())])
    D[t] = np.column_stack([g.normal(0, 0.8, t.sum()), np.ones(t.sum()), g.normal(0, 0.8, t.sum())])
    e = np.arange(n) % 14 == 0
    P[e] = np.column_stack([np.sign(x[e]) * 1.945, y[e], g.uniform(-0.24, 0.24, e.sum())])
    D[e] = np.column_stack([np.sign(x[e]), np.full(e.sum(), 0.5), g.normal(0, 0.5, e.sum())])
    F = np.column_stack([np.zeros(n), np.full(n, 0.45), np.sign(P[:, 2])])
    F[t] = (0, 1, 0)
    F[e] = np.column_stack([np.sign(x[e]), np.full(e.sum(), 0.45), np.zeros(e.sum())])
    L.foliage(m, P, D * [1, 1, 0.45] + [0, 0.25, 0], 0.18, g, CANOPY, "sprig", 0.95, 0.1, 0.35, g.uniform(0.6, 1.2, n), face=F)
    m.collide((4, 1, 0.6), (0, 0.5, 0))


grown("lg_hedge", hedge)


@piece(far=45)
def lg_planter(m):
    """Clay trough of flowers, 1.6 m along X, on three feet, with a rolled rim and drain holes."""
    g = np.random.default_rng(9)
    c = "#C07A55"
    for x in (-0.6, 0, 0.6):
        m.box("clay", (0.1, 0.05, 0.42), (x, 0.025, 0), bevel=0.01, color="#9E6244")
    for s in (-1, 1):
        q = rx(4 * s)
        m.box("clay", (1.56, 0.34, 0.04), (0, 0.215, s * 0.205), q, bevel=0.012, color=c)
        m.box("clay", (0.04, 0.34, 0.41), (s * 0.77, 0.215, 0), rz(-4 * s), bevel=0.012, color=c)
        m.box("clay", (1.64, 0.06, 0.06), (0, 0.39, s * 0.222), bevel=0.018, color="#C88560")
        m.box("clay", (0.06, 0.06, 0.42), (s * 0.79, 0.39, 0), bevel=0.018, color="#C88560")
        m.box("clay", (1.3, 0.05, 0.012), (0, 0.24, s * 0.226), q, bevel=0.005, color="#B06A48")
    m.box("clay", (1.54, 0.03, 0.39), (0, 0.062, 0), bevel=0, color="#8E583C")
    L.soil(m, 1.54, 0.42, 0.375, 9, nx=14, nz=5, amp=0.008, clods=10)
    X = lambda n: np.column_stack([np.linspace(-0.7, 0.7, n) + g.normal(0, 0.02, n), np.full(n, 0.365), g.uniform(-0.15, 0.15, n)])
    L.rosette(m, X(15), 9, 0.17, g, GREENS, "long", 0.36, 0.35, 1.2)
    L.flowers(m, X(17), g, ("#D9A53A", "#D8CDBA", "#B5503C"), 0.24, 0.036)
    L.flowers(m, X(9), g, ("#8A5B8E", "#D8CDBA"), 0.15, 0.028, 6)
    a = X(12)     # trailing stems over the rim
    for i, p in enumerate(a):
        s = (-1) ** i
        q = smooth_path([p, (p[0], 0.45, s * 0.2), (p[0] + 0.03, 0.4, s * 0.275), (p[0] + 0.02, 0.4 - g.uniform(0.08, 0.2), s * 0.275)], 4)
        L.limb(m, q, 0.0035, 0.002, 3, L.LEAF, "#6B7A3A")
        L.foliage(m, q[2:], np.column_stack([g.choice((-1, 1), len(q) - 2) * 0.9, np.full(len(q) - 2, 0.1), np.full(len(q) - 2, s * 0.6)]), 0.055, g, GREENS, "oval", 0.75, 0.2)
    m.collide((1.6, 0.5, 0.5), (0, 0.25, 0))


# ---------------------------------------------------------------- the drum
def pt(a, r=R):
    a = math.radians(a)
    return np.array([r * math.cos(a), r * math.sin(a), 0.0])


SOLID = [a for c in (30, 150, 270) for a in (c - 24, c - 12, c, c + 12, c + 24)]
GLASS = [a for c in (90, 210, 330) for a in (c - 24, c - 12, c, c + 12, c + 24)]
PW = 2 * R * math.sin(math.radians(6))


def shell(m, seed):
    """One 8 m bay: three bands of plate, three of glass."""
    g = np.random.default_rng(seed)
    for a in SOLID:
        q = rz(a)
        m.box("steel_dark", (0.12, PW + 0.03, BAY), pt(a, R - 0.06), q, bevel=0, skip="-z+z")
        m.box("white_panel", (0.05, PW - 0.05, BAY - 0.05), pt(a, R - 0.16), q, bevel=0, skip="+x")
        for k in range(2):
            z = -BAY / 4 + BAY / 2 * k
            c = 0.7 + 0.3 * g.random()
            mat = "wall_panel_dark" if g.random() < 0.1 else "white_panel"
            for s in (-1, 1):
                m.box(mat, (0.12, PW / 2 - 0.05, BAY / 2 - 0.06), pt(a, R + 0.05) + q @ np.array([0, s * PW / 4, z]), q, bevel=0, skip="-x", color=c)
        if g.random() < 0.55:
            s = np.array([0.35, 0.5, 0.7]) * g.uniform(0.6, 1.8, 3)
            m.box(["steel_dark", "steel", "wall_panel"][g.integers(3)], s, pt(a, R + 0.2) + [0, 0, g.uniform(-3, 3)], q, bevel=0, skip="-x")
    for a in GLASS:
        q = rz(a)
        m.box("glass", (0.05, PW, BAY), pt(a, R - 0.04), q, bevel=0, skip="-z+z-y+y")
        for z in (-2, 0, 2):
            m.box("white", (0.12, PW, 0.07), pt(a, R - 0.02) + [0, 0, z], q, bevel=0, skip="-y+y", color=CREAM)
        for s in (-1, 1):
            if s > 0 or a in (60 + 6, 180 + 6, 300 + 6):
                m.box("white", (0.16, 0.1, BAY), pt(a + 6 * s, R - 0.02), rz(a + 6 * s), bevel=0, skip="-z+z", color=CREAM)
        m.box("white", (0.08, 0.05, BAY), pt(a, R - 0.02), q, bevel=0, skip="-z+z", color=CREAM)
    for c in (60, 120, 180, 240, 300, 0):   # heavy edge beam where plate meets glass
        m.box("steel", (0.4, 0.3, BAY), pt(c, R), rz(c), bevel=0, skip="-z+z")
    for k in range(12):
        m.collide((0.5, 2 * R * math.sin(math.radians(15)) + 0.2, BAY), pt(30 * k, R + 0.02), rz(30 * k))
    return m


for _i in range(3):
    shell(KIT.add(f"lg_shell_{'abc'[_i]}", Mesh()), 70 + _i)


@piece()
def lg_hoop(m):
    """Cream frame between bays."""
    along = rx(90)
    m.lathe("white", [(R - 0.1, -0.2), (R + 0.42, -0.2), (R + 0.42, 0.2), (R - 0.1, 0.2), (R - 0.1, -0.2)], rot=along, seg=60, color=CREAM)
    m.lathe("white", [(R - 0.1, 0.16), (R - 0.55, 0.16), (R - 0.55, -0.16), (R - 0.1, -0.16)], rot=along, seg=60, color=CREAM)


def cap(m, door):
    """End disc with two rings of lamps. Outside is -Z. `door` is (width, height) at deck level."""
    n = 60
    ring = [(R * math.cos(2 * math.pi * i / n), R * math.sin(2 * math.pi * i / n)) for i in range(n)]
    holes = []
    if door:
        w, h = door
        holes = [[(-w / 2, -AXIS - 0.03), (w / 2, -AXIS - 0.03),   # the sill lies under the deck
                  (w / 2, h - AXIS), (-w / 2, h - AXIS)]]
    # a prism lies in XZ and rises along Y: stood up, it fills XY and its depth runs towards -Z
    stand = rx(-90)
    for mat, z, d, k in (("steel_dark", 0.0, 0.5, 1.0), ("white_panel", 0.12, 0.1, 0.985)):
        m.prism(mat, [(x * k, y * k) for x, y in ring], d, (0, 0, z), stand, holes,
                color=1.0 if z == 0 else CREAM)
    along = rx(-90)   # +Y of a lathe becomes -Z
    m.lathe("steel_dark", [(R + 0.3, -0.3), (R + 0.3, 0.5), (R - 1.2, 1.5), (R - 1.6, 1.5), (R - 1.6, 0.5)], (0, 0, 0), along, seg=60)
    m.lathe("steel", [(R + 0.46, 0.0), (R + 0.46, 0.35), (R + 0.3, 0.35)], (0, 0, 0), along, seg=60)
    for i in range(24):    # radial plates
        a = 15 * i
        if door and 247 < a < 293:
            continue
        m.box("steel_dark", (R * 0.5, 0.14, 0.2), pt(a, R * 0.62) + [0, 0, -0.58], rz(a), bevel=0, color=0.8)
        for r in (0.52, 0.8):
            if door and abs(pt(a, R * r)[0]) < 3.4 and pt(a, R * r)[1] < 0:
                continue
            m.box("steel", (0.75, 0.75, 0.12), pt(a + 5, R * r) + [0, 0, -0.55], rz(a + 5), bevel=0)
            m.box("lamp_warm", (0.5, 0.5, 0.05), pt(a + 5, R * r) + [0, 0, -0.63], rz(a + 5), bevel=0)
    for i in range(12):    # ribs on the garden side
        if door and 7 <= i <= 10:
            continue            # leaves the airlock clear
        m.box("white", (R * 0.72, 0.2, 0.22), pt(30 * i + 15, R * 0.6) + [0, 0, 0.2], rz(30 * i + 15), bevel=0, color=CREAM)
    g = np.random.default_rng(14)      # ivy climbing the garden side: stems up the wall, leaves along the stems
    A, D = [], []
    for i in range(46):
        x = -14.3 + 28.6 * (i + 0.5) / 46 + g.normal(0, 0.12)
        if door and abs(x) < 8.9:
            continue
        top = max(1.2, (5.0 + 3.2 * math.sin(x * 0.55 + 1) + 1.6 * math.sin(x * 1.7)) * g.uniform(0.6, 1.05))
        if abs(x) < 3.6:         # clear of the plate with the ship's name
            top = min(top, 4.3)
        t = np.linspace(0, 1, 9)
        q = np.column_stack([x + 0.5 * t * math.sin(i) + 0.12 * np.sin(5 * t + i), t * top - AXIS, np.full(9, 0.135)])
        if math.hypot(*q[-1][:2]) > R - 0.8 or np.hypot(q[:, 0], q[:, 1]).max() > R - 0.8:
            q = q[np.hypot(q[:, 0], q[:, 1]) < R - 0.8]
        if len(q) < 3:
            continue
        L.limb(m, q, 0.016, 0.005, 3, color=0.8)
        n = int(5.5 * top)
        f = g.random(n) ** 0.85 * (len(q) - 1)
        k = np.minimum(f.astype(int), len(q) - 2)
        A.append(q[k] + (q[k + 1] - q[k]) * (f - k)[:, None] + np.column_stack([g.normal(0, 0.13, n), g.normal(0, 0.05, n), g.uniform(0.01, 0.07, n)]))
        D.append(np.column_stack([g.normal(0, 0.8, n), np.full(n, -0.5), np.full(n, 0.55)]))
    A, D = np.vstack(A), np.vstack(D)
    L.foliage(m, A, D, 0.25, g, CANOPY, "oval", 0.92, 0.1, 0.1, face=(0, 0.35, 1))
    if door:                # the hub ring stops on the airlock's roof instead of hanging across the door
        t = np.radians(np.linspace(-27, 207, 27))
        c = R * 0.22 * np.column_stack([np.cos(t), np.sin(t), 0 * t]) + [0, 0, 0.25]
        for a, b in zip(c, c[1:]):
            q = rz(math.degrees(math.atan2(b[1] - a[1], b[0] - a[0])))
            m.box("white", (np.linalg.norm(b - a) * 1.09, R * 0.04, 0.3), (a + b) / 2, q, bevel=0, skip="-z", color=CREAM)
    else:
        m.lathe("white", [(R * 0.24, 0), (R * 0.24, 0.3), (R * 0.2, 0.3), (R * 0.2, 0)], (0, 0, 0.1), rx(90), seg=48, color=CREAM)
    if door:
        w, h = door
        side = R - w / 2
        for s in (-1, 1):
            m.collide((side, 2 * R, 0.6), (s * (w + side) / 2, 0, -0.2))
            m.box("yellow", (0.14, h, 0.8), (s * (w / 2 + 0.063), h / 2 - AXIS, -0.2), bevel=0.02)
        m.box("yellow", (w + 0.27, 0.14, 0.81), (0, h - AXIS + 0.063, -0.2), bevel=0.02)
        m.collide((w, R - h + AXIS, 0.6), (0, (R + h - AXIS) / 2, -0.2))
        m.collide((w, R - AXIS, 0.6), (0, -(R + AXIS) / 2, -0.2))
    else:
        m.collide((2 * R, 2 * R, 0.6), (0, 0, -0.2))
        m.lathe("steel_dark", [(3.4, 0.5), (3.4, 1.6), (2.4, 2.4), (2.4, 5.0), (1.6, 5.6), (0, 5.6)], (0, 0, 0), along, seg=28)
        for y in (2.8, 4.2):
            m.lathe("steel", [(2.4, y), (2.65, y), (2.65, y + 0.3), (2.4, y + 0.3)], (0, 0, 0), along, seg=28)
        m.collide((4.8, 4.8, 5.6), (0, 0, -2.8))
    return m


DOOR = (2.4, 2.6)
cap(KIT.add("lg_cap", Mesh()), None)
cap(KIT.add("lg_cap_door", Mesh()), DOOR)


@piece()
def lg_deck(m):
    """Bay of deck, 8 m along Z, wall to wall, with lit racks hung below for the view from outside."""
    g = np.random.default_rng(12)
    w = 2 * EDGE - 0.1
    m.box("clay", (w, 0.3, BAY), (0, -0.15, 0), skip="-x+x-z+z-y", color="#6B5846")
    m.box("steel_dark", (w - 0.6, 0.1, BAY), (0, -0.36, 0), bevel=0, skip="-z+z+y")
    for z in (-2, 2):
        m.box("steel", (w - 1.2, 0.6, 0.2), (0, -0.7, z), bevel=0)
    for s in (-1, 1):
        m.box("white", (0.5, 0.45, BAY), (s * (EDGE - 0.3), -0.2, 0), bevel=0, skip="-z+z", color=CREAM)
        m.box("lamp_cool", (0.12, 0.3, BAY - 0.5), (s * (EDGE - 0.02), -0.55, 0), bevel=0)
        for j in range(2):      # hanging racks
            y, x = -2.4 - 2.2 * j, s * (12.6 - 2.0 * j)
            m.box("steel_dark", (3.0, 0.16, BAY - 0.6), (x, y, 0), bevel=0)
            m.box("cloth", (2.7, 0.1, BAY - 0.9), (x, y + 0.13, 0), bevel=0, color="#38542A")
            p = np.column_stack([x + g.uniform(-1.4, 1.4, 120), np.full(120, y + 0.15), g.uniform(-3.5, 3.5, 120)])
            leaves(m, p, (0, 1, 0), 0.8, g, GREENS, 0.6, 0.2, 0.7)
            m.box("lamp_warm", (0.1, 0.06, BAY - 1), (x, y + 1.7, 0), bevel=0)
            for z in (-3.4, 3.4):
                m.rod("steel", (x, y, z), (x, -0.4, z), 0.04, seg=6)
    m.collide((2 * EDGE + 0.4, 0.4, BAY), (0, -0.2, 0))


@piece()
def lg_farm_low(m):
    """Bay of crops and trees for drums that are only seen from outside."""
    g = np.random.default_rng(13)
    for i in range(3):
        z = -2.7 + 2.7 * i
        for s in (-1, 1):
            c = GREENS if g.random() < 0.7 else ("#B99B55", "#A98C4A")
            m.box("cloth", (8.5, 0.7, 1.5), (s * 8, 0.35, z), bevel=0.15, color=c[0])
            n = 90
            p = np.column_stack([s * 8 + g.uniform(-4.2, 4.2, n), np.full(n, 0.65), z + g.uniform(-0.7, 0.7, n)])
            leaves(m, p, (0, 1, 0), 1.0, g, c, 0.55)
    for s in (-1, 1):
        p, d = ball(g, 130, 1.7, (s * 2.6, 3.4, g.uniform(-2, 2)), 0.9)
        leaves(m, p, d, 1.1, g, CANOPY, 0.75)
    m.box("flagstone", (3, 0.04, BAY), (0, 0.02, 0), bevel=0)


# One bay of a drum seen only from outside, in one piece to save draws
_f = KIT.add("lg_drum_far", Mesh())
for _n, _y in (("lg_shell_b", 0), ("lg_deck", -AXIS), ("lg_farm_low", -AXIS)):
    _f.merge(KIT.pieces[_n], (0, _y, 0))
_f.merge(KIT.pieces["lg_hoop"], (0, 0, BAY / 2))


@piece()
def lg_sunbar(m):
    """Grow lamps, 8 m along Z, hanging from the plate band. Lamp face at y=0 looking down."""
    m.box("white", (1.1, 0.16, 7.7), (0, 0.12, 0), bevel=0.04, color=CREAM)
    for x in (-0.3, 0.3):
        m.box("lamp_cool", (0.36, 0.04, 7.4), (x, 0.02, 0), bevel=0, color="#FFF0D2")
    for z in (-3, 3):
        m.rod("steel", (0, 0.2, z), (0, 1.95, z), 0.035, seg=10)
    for x in (-0.572, 0.572):
        m.rod("steel_bright", (x, 0.06, -3.85), (x, 0.06, 3.85), 0.03, seg=8)


# ---------------------------------------------------------------- ground
@piece()
def lg_path(m):
    """Walk 4 x 4 m of old brick with timber edges, raised 3 cm."""
    m.box("brick", (3.8, 0.06, 4), (0, 0, 0), bevel=0, skip="-y-z+z", color=0.95)
    for s in (-1, 1):
        m.box("timber", (0.1, 0.12, 4), (s * 1.95, 0, 0), bevel=0, skip="-y-z+z")


@piece()
def lg_path_slim(m):
    """Side walk 2 x 4 m of boards."""
    for i in range(16):
        m.box("timber_pale", (1.96, 0.05, 0.232), (0, 0.01, -1.875 + 0.25 * i), bevel=0, skip="-y", color=0.85 + 0.15 * ((i * 7) % 5) / 5)


def turf(m, w, d, seed, n, fine):
    """Lawn: an uneven sod with a cut earth edge, and blades one triangle each, thicker in some places than others."""
    g = np.random.default_rng(seed)
    q = g.random(6) * 6.28
    c = L._rgb("#3C5826")
    # the pattern repeats over 4 m so that tiles meet whichever way they are turned
    k = 2 * math.pi / w
    f = lambda x, z: (math.sin(2 * k * x + q[0]) * math.sin(2 * k * z + q[1]) + 0.7 * math.sin(5 * k * x + q[2]) * math.sin(4 * k * z + q[3])) / 1.7
    m.sheet("lantern_leaf", lambda u, v: ((u - 0.5) * w, 0.025, (0.5 - v) * d), 8, 8,
            color=lambda u, v: c * (0.72 + 0.22 * f((u - 0.5) * w, (0.5 - v) * d)) * (1 if 0 < u < 1 and 0 < v < 1 else 0.95), both=False)
    m.box("clay", (w, 0.05, d), (0, 0, 0), bevel=0, skip="-y+y", color=L.SOIL)
    x, z = g.uniform(-w / 2, w / 2, 2 * n), g.uniform(-d / 2, d / 2, 2 * n)
    keep = np.array([0.55 + 0.45 * f(a, b) for a, b in zip(x, z)]) > g.random(2 * n) * 0.95
    x, z = x[keep][:n], z[keep][:n]
    o = np.column_stack([x, np.full(len(x), 0.02), z])
    L.foliage(fine, o, np.column_stack([g.normal(0, 0.75, len(x)), np.ones(len(x)), g.normal(0, 0.75, len(x))]), 0.115, g,
              ("#5E8038", "#6F9145", "#4F7230", "#7C9A50"), "blade", 0.24, 0.3, 0, 1.15, 0.25)


turf(KIT.add("lg_lawn", Mesh()), 4, 4, 20, 3000, KIT.add("lg_lawn_blades", Mesh(), 14, shadow=False))


def put_lawn(p, at, yaw=0.0, solid=True):
    """4 m square of lawn; the blades are drawn only from nearby."""
    p.put("lg_lawn", at, yaw, solid=solid)
    p.put("lg_lawn_blades", at, yaw, solid=False)


@piece(far=140)
def lg_pond(m):
    """Pond 9 x 6 m: field stones round a clay bowl, a gravel shelf, clear dark water, reeds standing in it and lilies."""
    g = np.random.default_rng(21)
    k = 48
    T = np.linspace(0, 2 * math.pi, k + 1)
    edge = lambda t, s=1.0: np.array([4.5 * s * math.cos(t) * (1 + 0.05 * math.sin(3 * t)), 3 * s * math.sin(t) * (1 + 0.06 * math.cos(2 * t))])
    ring = [(1.02, 0.0), (1.0, 0.16), (0.95, 0.27), (0.9, 0.25), (0.86, 0.18), (0.78, 0.15), (0.66, 0.137), (0.4, 0.132), (0.0, 0.13)]      # the floor stays above the blades of any lawn it is set on
    mud, stone = L._rgb("#4F6650"), L._rgb("#7A6E5C")

    def bowl(u, v):
        s, y = ring[round(u * 8)]
        x, z = edge(v * 2 * math.pi, s)
        return x, y + 0.012 * math.sin(21 * v * 6.283 + 5 * u) * (0 < u < 0.8), -z
    m.sheet("clay", bowl, 8, k, color=lambda u, v: stone if u < 0.3 else stone * 0.6 if u < 0.55 else mud * (0.55 + 0.5 * (1 - u)), both=False)
    for ps in m.parts["clay"][-1:]:
        ps[1][ps[1][:, 1] < 0] *= -1
    w = np.array([edge(t, 0.885) for t in T[:-1]])      # the water runs up under the stones on every side
    m.prism("glass", w, 0.0, (0, 0.215, 0), color=1.0, bottom=False)

    def rock(x, z, y, r, col):
        ph, sq = g.random(4) * 6.28, g.uniform(0.55, 0.8)

        def f(u, v):
            a, b = u * 2 * math.pi, (v - 0.42) * math.pi / 1.16
            rr = r * (1 + math.cos(b) * (0.13 * math.sin(2 * a + ph[0]) + 0.09 * math.sin(3 * a + 4 * b + ph[1])))
            return x + rr * math.cos(a) * math.cos(b), y + rr * sq * math.sin(b), z - rr * math.sin(a) * math.cos(b) * 0.85
        q = Mesh().sheet("concrete", f, 10, 5, color=lambda u, v: L._rgb(col) * (0.62 + 0.42 * v), both=False)
        for ps in q.parts["concrete"]:
            t = np.einsum("ij,ij->i", ps[1], ps[0] - [x, y, z]) < 0
            ps[1][t] *= -1
        m.merge(q)
    tones = ("#D9CCB8", "#C4B8A6", "#B5AA9A", "#CFC0A2", "#A79E92")
    t = 0.0
    while t < 6.2:       # rim stones shoulder to shoulder, small ones tucked outside
        r = g.uniform(0.2, 0.34)
        x, z = edge(t + r / 3.9, 0.96)
        rock(x, z, 0.24, r, tones[g.integers(5)])
        if g.random() < 0.6:
            x, z = edge(t, 1.035)
            rock(x, z, 0.08, g.uniform(0.09, 0.16), tones[g.integers(5)])
        t += 1.72 * r / math.hypot(4.4 * math.sin(t + 0.05), 2.95 * math.cos(t + 0.05))
    for i in range(46):     # pebbles on the shelf, seen through the water
        x, z = edge(g.random() * 6.28, g.uniform(0.7, 0.86))
        m.sphere("concrete", g.uniform(0.025, 0.06), (x, 0.158, z), seg=6, rings=3, squash=0.6, color=tones[g.integers(5)])
    for c in ((-3.0, 0.9), (2.7, -1.45), (3.0, 1.0)):       # reeds and bulrushes rooted on the shelf
        n = 60
        o = np.column_stack([c[0] + g.normal(0, 0.28, n), np.full(n, 0.05), c[1] + g.normal(0, 0.2, n)])
        L.foliage(m, o, np.column_stack([g.normal(0, 0.16, n), np.ones(n), g.normal(0, 0.16, n)]), 1.15, g, GREENS, "strap", 0.026, 0.1, 0, 1.0)
        for i in range(6):
            b = o[i]
            e = b + [g.normal(0, 0.08), g.uniform(1.15, 1.45), g.normal(0, 0.08)]
            L.limb(m, [b, e], 0.005, 0.0035, 4, L.LEAF, "#7A8A4A")
            m.lathe("skin_fruit", [(0, -0.2), (0.014, -0.19), (0.017, -0.1), (0.013, -0.01), (0, 0)], e - [0, 0.03, 0], seg=8, color="#5A3A22", crease=60)
    spots = []
    while len(spots) < 17:
        p = np.array([g.uniform(-2.6, 2.6), g.uniform(-1.6, 1.6)])
        r = g.uniform(0.11, 0.2)
        if all(np.hypot(*(p - q)) > r + s for q, s in spots):
            spots.append((p, r))
    for i, (p, r) in enumerate(spots):       # lily pads: a notch, a turned-up edge and paler veins
        a0 = g.random() * 6.28
        y = 0.2195 + 0.001 * (i % 3)
        m.sheet("lantern_leaf", lambda u, v, p=p, r=r, a0=a0, y=y: (p[0] + r * u * math.cos(a0 + 0.22 + 5.84 * v), y + 0.012 * max(0, u - 0.7) / 0.3, p[1] + r * u * math.sin(a0 + 0.22 + 5.84 * v)),
                3, 16, color=lambda u, v: L._rgb("#5E8A3A") * (0.75 + 0.3 * (int(v * 16.01) % 2) + 0.15 * u), both=False)
        for ps in m.parts["lantern_leaf"][-1:]:
            ps[1][ps[1][:, 1] < 0] *= -1
        if i % 4 == 0:
            c = np.array([p[0] + r * 0.9, 0.22, p[1]])
            for n, e, l in ((8, 0.35, 0.085), (7, 0.8, 0.07), (5, 1.2, 0.05)):
                a = np.arange(n) * 6.283 / n + e
                L.foliage(m, np.tile(c, (n, 1)), np.column_stack([np.cos(a) * math.cos(e), np.full(n, math.sin(e)), np.sin(a) * math.cos(e)]), l, g, ("#E6D5D3", "#D9B4B4"), "strap", 0.42, -0.1, 0.03, vary=0.05, rib=1.0, soft=0)
            m.sphere("lantern_leaf", 0.014, c + [0, 0.018, 0], seg=8, rings=4, color="#D9A53A")
    m.collide((9.0, 0.7, 3.4), (0, 0.35, 0)).collide((6.4, 0.7, 5.8), (0, 0.35, 0))


# ---------------------------------------------------------------- cottage
COT_W, COT_D, COT_H = 6.0, 5.0, 2.7


@piece()
def lg_cottage(m):
    """Cottage 6 x 5 m, furnished, floor 6 cm up. Doorway 1.1 m wide in the front, left of centre."""
    g = np.random.default_rng(30)
    W, D, H, t = COT_W, COT_D, COT_H, 0.16
    m.box("timber_pale", (W - 0.02, 0.12, D - 0.02), (0, 0, 0), bevel=0, skip="-y", color=0.9)
    m.box("timber_pale", (1.1, 0.116, 0.02), (-1.2, 0, D / 2 + 0.0005), bevel=0, skip="-y", color=0.8)      # threshold
    m.collide((W, 0.12, D), (0, 0, 0))

    def side(length, holes, at, yaw):
        """Wall along X facing +Z with (x0, x1, y0, y1) holes. Doors are holes from the floor."""
        q, at = ry(yaw), np.asarray(at, float)
        cuts = sorted(holes)
        x = -length / 2
        parts = []
        for x0, x1, y0, y1 in cuts:
            parts += [(x, x0, 0, H), (x0, x1, y1, H)] + ([(x0, x1, 0, y0)] if y0 > 0.1 else [])
            x = x1
        parts.append((x, length / 2, 0, H))
        for a, b, c, d in parts:
            if b - a > 0.01:
                s, o = (b - a, d - c, t), np.array([(a + b) / 2, (c + d) / 2, 0])
                m.box("white", s, at + q @ o, q, bevel=0, color="#FFFFFF")
                m.collide(s, at + q @ o, q)
        for x0, x1, y0, y1 in cuts:
            for a, b, c, d in ((x0 - 0.09, x0 + 0.006, y0, y1 + 0.09), (x1 - 0.006, x1 + 0.09, y0, y1 + 0.09), (x0, x1, y1 - 0.006, y1 + 0.088)) + (
                    ((x0 - 0.12, x1 + 0.12, y0 - 0.07, y0 + 0.006),) if y0 > 0.1 else ()):
                m.box("timber", (b - a, d - c, t + 0.1), at + q @ np.array([(a + b) / 2, (c + d) / 2, 0]), q, bevel=0.01)
            if y0 > 0.1:
                cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
                m.box("glass", (x1 - x0, y1 - y0, 0.02), at + q @ np.array([cx, cy, 0]), q, bevel=0)
                m.collide((x1 - x0, y1 - y0, 0.06), at + q @ np.array([cx, cy, 0]), q)
                m.box("timber", (0.04, y1 - y0, 0.05), at + q @ np.array([cx, cy, 0]), q, bevel=0)
                m.box("timber", (x1 - x0, 0.04, 0.05), at + q @ np.array([cx, cy, 0]), q, bevel=0)

    side(W, [(-1.75, -0.65, 0, 2.15), (0.5, 2.3, 0.95, 2.05)], (0, 0, D / 2 - t / 2), 0)
    side(W, [(-0.9, 0.9, 1.0, 2.05)], (0, 0, -D / 2 + t / 2), 180)
    side(D - 2 * t, [(-0.6, 0.6, 1.0, 2.05)], (W / 2 - t / 2, 0, 0), 90)
    side(D - 2 * t, [], (-W / 2 + t / 2, 0, 0), -90)
    for x in (-W / 2, W / 2):
        for z in (-D / 2, D / 2):
            m.box("timber", (0.2, H, 0.2), (x * 0.99, H / 2, z * 0.99), bevel=0.02)
    # roof: ridge along X
    rise, over = 1.55, 0.45
    run = D / 2 + over
    ang = math.degrees(math.atan2(rise, D / 2))
    ln = math.hypot(run, run * rise / (D / 2))
    for s in (-1, 1):
        q = rx(ang * s)
        mid = np.array([0, H + rise - run * rise / (D / 2) / 2 + 0.06, s * run / 2])
        m.box("timber", (W + 0.7, 0.1, ln), mid, q, bevel=0)
        m.collide((W + 0.7, 0.14, ln), mid, q)
        rows = 9
        for i in range(rows):
            m.box("sign_green", (W + 0.8, 0.045, ln / rows + 0.08), mid + q @ np.array([0, 0.09, (i + 0.5) * ln / rows - ln / 2]),
                  rx((ang + 2.5) * s), bevel=0.012, color=0.8 + 0.2 * g.random())
    m.rod("timber", (-W / 2 - 0.4, H + rise + 0.16, 0), (W / 2 + 0.4, H + rise + 0.16, 0), 0.1, seg=8, caps=True)
    for s in (-1, 1):    # gables
        P = [(s * (W / 2 - 0.08), H, -D / 2), (s * (W / 2 - 0.08), H, D / 2), (s * (W / 2 - 0.08), H + rise, 0)]
        for e in (-1, 1):
            m.add("white", np.array(P) + [e * 0.07, 0, 0], [(e, 0, 0)] * 3, [(-2, 0), (2, 0), (0, -1.5)], [(0, 1, 2)], "#FFFFFF")
        m.beam("timber", (s * W / 2, H, -D / 2 - 0.02), (s * W / 2, H, D / 2 + 0.02), 0.144)
    m.beam("timber", (0, H, -D / 2 + 0.05), (0, H, D / 2 - 0.05), 0.14)
    # climbing vine by the door: rooted in a strip of earth, tied to the wall
    L.soil(m, 0.9, 0.3, 0.03, 30, (-2.55, 0, D / 2 + 0.17), 8, 3, 0.012, 4)
    A, B = [], []
    for i in range(5):
        x = -2.85 + 0.15 * i
        k = np.linspace(0, 1, 8)
        q = np.column_stack([x + 0.1 * np.sin(4 * k + i) + 0.12 * k * (i - 2), 2.62 * k * (0.86 + 0.07 * (i % 3)), D / 2 + 0.03 + 0.08 * (1 - k) ** 3])
        L.limb(m, q, 0.013, 0.004, 4, color=0.85)
        n = 46
        f = g.random(n) * 6.99
        j = f.astype(int)
        A.append(q[j] + (q[j + 1] - q[j]) * (f - j)[:, None] + np.column_stack([g.normal(0, 0.06, n), g.normal(0, 0.03, n), g.uniform(0.0, 0.03, n)]))
        B.append(np.column_stack([g.normal(0, 0.9, n), np.full(n, -0.35), np.full(n, 0.5)]))
    L.foliage(m, np.vstack(A), np.vstack(B), 0.13, g, GREENS, "oval", 0.85, 0.12, 0.1, face=(0, 0.4, 1))
    # track the door hangs from
    m.box("steel_dark", (2.42, 0.05, 0.02), (-0.62, 2.33, D / 2 + 0.105), bevel=0.003)
    for x in (-1.75, -1.0, -0.25, 0.5):
        m.box("steel_dark", (0.04, 0.05, 0.1), (x, 2.36, D / 2 + 0.05), bevel=0.003)
    # solid parts of what lg_cottage_inside draws
    m.collide((1.1, 0.62, 2.1), (-2.33, 0.31, -1.2))
    m.collide((0.9, 0.8, 0.9), (1.5, 0.43, 1.0))
    m.collide((0.44, 0.9, 0.44), (0.66, 0.5, 0.9)).collide((0.44, 0.9, 0.44), (2.32, 0.5, 1.25))
    m.collide((2.44, 0.97, 0.64), (1.5, 0.485, -2.0))


@piece(far=6)
def lg_cottage_inside(m):
    """What stands in the cottage. Apart so that it is drawn only from nearby; put_cottage() places both."""
    g = np.random.default_rng(31)
    W, D = COT_W, COT_D
    # inside: bed along the left wall, table by the window, kitchen along the back, shelf over the bed
    y = 0.06
    L.single_bed(m, (-2.33, y, -1.2), 0, 1.0, 2.0, "#7E9A62", seed=3)
    m.lathe("timber", [(0, 0.75), (0.5, 0.75), (0.55, 0.765), (0.55, 0.785), (0.535, 0.8), (0, 0.8)], (1.5, y, 1.0), seg=32, crease=50)
    m.lathe("timber_dark", [(0.055, 0.03), (0.075, 0.12), (0.045, 0.22), (0.05, 0.5), (0.09, 0.72), (0.16, 0.75)], (1.5, y, 1.0), seg=18, crease=60)
    for k in range(4):
        e = ry(90 * k + 45) @ np.array([1.0, 0, 0])
        L.limb(m, [np.array([1.5, y + 0.12, 1.0]) + e * 0.05, np.array([1.5, y + 0.07, 1.0]) + e * 0.2, np.array([1.5, y + 0.02, 1.0]) + e * 0.34], 0.03, 0.022, 8, "timber_dark")
    L.chair(m, (0.68, y, 0.9), 84)
    L.chair(m, (2.3, y, 1.25), -110, "#B5734C")
    L.clay_pot(m, (1.62, 0.86, 1.12), 0, 0.06, 0.11, "flower", 0)
    props.mug(m, (1.2, 0.86, 1.0), 200, "#7E9A62")
    props.plate(m, (1.42, 0.86, 0.78))
    L.loaf(m, (1.42, 0.87, 0.78), 25, 0.17)
    # kitchen: 2.44 m of cupboards with a sink let into the top and a hob
    zf, top = -1.72, 0.91
    cx, sx = 1.5, 0.85
    m.box("black", (2.3, 0.1, 0.5), (cx, y + 0.05, -2.03), bevel=0)
    m.box("timber_pale", (2.4, top - 0.12, 0.02), (cx, (top + 0.12) / 2 + y, -2.29), bevel=0)
    for x in (0.31, 2.69):
        m.box("timber_pale", (top - 0.1, 0.02, 0.58), (x, (top + 0.1) / 2 + y, -2.01), rz(90), bevel=0.002)
    m.box("timber_dark", (2.36, top - 0.13, 0.01), (cx, (top + 0.1) / 2 + y, zf - 0.0145), bevel=0)
    for i in range(4):
        x = 0.6 + 0.6 * i
        if i == 2:        # drawers
            for k, (a0, a1) in enumerate(((0.12, 0.42), (0.43, 0.68), (0.69, 0.89))):
                m.box("timber_pale", (0.585, a1 - a0, 0.022), (x, y + (a0 + a1) / 2, zf), bevel=0.004, color=0.95 + 0.05 * k)
                m.rod("steel_satin", (x - 0.06, y + a1 - 0.06, zf + 0.035), (x + 0.06, y + a1 - 0.06, zf + 0.035), 0.006, seg=10, caps=True)
                for e in (-0.05, 0.05):
                    m.rod("steel_satin", (x + e, y + a1 - 0.06, zf + 0.008), (x + e, y + a1 - 0.06, zf + 0.035), 0.004, seg=6)
        else:
            L.plank(m, "timber_pale", (0.585, 0.77, 0.022), (x, y + 0.505, zf), color=0.95 + 0.03 * i)
            L.plank(m, "timber", (0.44, 0.62, 0.006), (x, y + 0.505, zf + 0.011), bevel=0.002, color=1.15)
            h = x + (0.25 if i % 2 == 0 else -0.25)
            m.rod("steel_satin", (h, y + 0.68, zf + 0.035), (h, y + 0.8, zf + 0.035), 0.006, seg=10, caps=True)
            for e in (0.69, 0.79):
                m.rod("steel_satin", (h, y + e, zf + 0.008), (h, y + e, zf + 0.035), 0.004, seg=6)
    hole = [(sx - 0.24, -0.17), (sx - 0.24, 0.17), (sx + 0.24, 0.17), (sx + 0.24, -0.17)]
    m.prism("tile_white", [(0.28, -0.32), (2.72, -0.32), (2.72, 0.32), (0.28, 0.32)], 0.04, (0, y + top - 0.005, -2.0), holes=[hole], color=1.0)
    yt = y + top + 0.035
    props.sink(m, (sx, yt, -2.0), 0, 0.48, 0.34, 0.17)
    props.tap(m, (sx, yt, -2.24), 0)
    props.hob(m, (2.15, yt, -2.0), 0, 0.58, 0.48)
    m.lathe("steel_clean", [(0, 0.003), (0.092, 0), (0.1, 0.01), (0.1, 0.12), (0.104, 0.122), (0.1, 0.125), (0.096, 0.12), (0.096, 0.012), (0, 0.01)], (1.995, yt + 0.008, -1.905), seg=28, crease=50)
    m.lathe("plastic", [(0.0955, 0.08), (0, 0.082)], (1.995, yt + 0.008, -1.905), seg=20, color="#8E4A22")
    for e in (-1, 1):
        m.tube("steel_clean", [(1.995 + e * 0.1, yt + 0.09, -1.93), (1.995 + e * 0.135, yt + 0.095, -1.92), (1.995 + e * 0.135, yt + 0.095, -1.89), (1.995 + e * 0.1, yt + 0.09, -1.88)], 0.005, 6)
    props.kettle(m, (2.3, yt + 0.008, -2.1), 30, "#4F7566")
    m.box("timber", (0.3, 0.018, 0.2), (1.45, yt + 0.009, -1.95), bevel=0.004)
    for k, c in enumerate(("tomato", "tomato", "lemon")):
        L.fruit(m, c, 0.035, (1.38 + 0.075 * k, yt + 0.045, -1.95 + 0.03 * (k % 2)), g)
    L.clay_pot(m, (0.42, yt, -2.18), 40, 0.06, 0.11, "herb", 2)
    # shelf over the bed, on brackets
    m.box("timber", (1.5, 0.03, 0.2), (-2.0, 1.75, -2.235), bevel=0.006)
    for x in (-2.55, -1.45):
        m.box("steel_dark", (0.025, 0.16, 0.012), (x, 1.66, -2.332), bevel=0.002)
        m.beam("steel_dark", (x, 1.6, -2.325), (x, 1.73, -2.17), 0.016)
    for i, (c, t) in enumerate((("#A8602C", "HONEY"), ("#7D8A3C", "SAGE"), ("#A83A2A", "PLUM"), ("#C9A25A", "OATS"))):
        L.goods_jar(m, (-2.62 + 0.13 * i, 1.765, -2.235), 8 * (-1) ** i, c, t)
    for i, (c, h) in enumerate((("#4F6A74", 0.214), ("#8E3B2C", 0.222), ("#5F7F62", 0.213), ("#B08A4A", 0.218))):
        m.box("paper", (0.028, h, 0.145), (-1.98 + 0.031 * i, 1.765 + h / 2, -2.24), bevel=0.003, color=c)
        m.printed("forms", f"cottage_{i + 1}", at=(-1.98 + 0.031 * i, 1.765 + h / 2, -2.1665), hold="flat", shadow=False)
    L.clay_pot(m, (-1.5, 1.765, -2.23), 0, 0.055, 0.1, "fern", 1)
    L.rug(m, (-0.1, y, 0.35), 0, 1.9, 1.3)
    # clothes hooks and a coat by the door
    m.box("timber", (0.7, 0.09, 0.02), (-2.829, 1.75, 0.9), ry(90), bevel=0.004)
    for k in range(4):
        z = 0.64 + 0.17 * k
        m.tube("steel_dark", [(-2.82, 1.77, z), (-2.78, 1.755, z), (-2.765, 1.72, z), (-2.75, 1.74, z)], 0.006, 6)
    m.merge(borrow.garment("f", "#5F7F62", "jacket", 2), (-2.735, 1.7, 0.81), ry(-90))
    m.tube("cloth", [(-2.735, 1.64, 0.79), (-2.752, 1.71, 0.8), (-2.757, 1.735, 0.81), (-2.752, 1.71, 0.82), (-2.735, 1.64, 0.83)], 0.004, 6, color="#4A6550")      # its hanging loop
    L.boot_pair(m, (-2.65, y, 0.75), 90, 1)
    # lamp on a cord from the tie beam
    m.cyl("steel_dark", 0.045, 0.025, (0, 2.605, 0.0), seg=16)
    m.rod("black", (0, 2.61, 0), (0, 2.44, 0), 0.005, seg=6)
    m.lathe("steel_dark", [(0.2, 0), (0.17, 0.05), (0.05, 0.14), (0.025, 0.17), (0, 0.175)], (0, 2.27, 0), seg=28, crease=60)
    m.lathe("white", [(0.0, 0.165), (0.045, 0.133), (0.165, 0.045), (0.196, 0.0)], (0, 2.27, 0), seg=28, crease=60)
    m.sphere("lamp_warm", 0.045, (0, 2.32, 0), seg=16, rings=8, color=0.7)
    m.cyl("black", 0.02, 0.09, (0, 2.35, 0), seg=14)


@piece()
def lg_cottage_door(m):
    """Sliding plank door, 1.2 m, hangs in front of the cottage wall. Battened and with a handle on both faces."""
    for i in range(6):
        L.plank(m, "green", (0.196, 2.16, 0.04), (-0.5 + 0.2 * i, 1.14, 0), bevel=0.008, color="#D5E5D0")
    m.box("green", (1.18, 2.14, 0.012), (0, 1.14, 0), bevel=0, color=0.5)  # the tongues of the planks: no light comes through the joints
    for s in (-1, 1):
        for y in (0.35, 1.9):
            m.box("timber", (1.16, 0.13, 0.022), (0, y, s * 0.03), bevel=0.006)
            for i in range(6):
                m.cyl("steel_satin", 0.007, 0.004, (-0.5 + 0.2 * i, y, s * 0.041), rx(90 * s), seg=8)
        L.stick(m, "timber", (-0.52, 0.44, s * 0.028), (0.52, 1.81, s * 0.028), 0.11, 0.016)
        m.tube("steel_satin", smooth_path([(0.47, 0.95, s * 0.02), (0.47, 0.97, s * 0.065), (0.47, 1.08, s * 0.07), (0.47, 1.19, s * 0.065), (0.47, 1.21, s * 0.02)], 3), 0.009, 8)
        for y in (0.94, 1.22):
            m.cyl("steel_satin", 0.018, 0.005, (0.47, y, s * 0.02), rx(90 * s), seg=12)
    for x in (-0.4, 0.4):       # hangers with a wheel on the track
        m.box("steel_dark", (0.05, 0.36, 0.008), (x, 2.19, 0.026), bevel=0.002)
        m.rod("steel_satin", (x, 2.368, -0.012), (x, 2.368, 0.03), 0.018, seg=16, caps=True)
    m.collide((1.2, 2.16, 0.06), (0, 1.14, 0))


# ---------------------------------------------------------------- dock and shared props
for _n, _hole in (("lg_wall", None), ("lg_wall_door", DOOR)):
    _m = wall(KIT.add(_n, Mesh()), mat="white_panel", alt="white_panel", hole=_hole)
    if _hole:       # painted lining, just proud of the wall's own frame, whose reveal lies in the plane of the steel behind it
        for _s in (-1, 1):
            _m.box("yellow", (0.012, _hole[1], 0.34), (_s * (_hole[0] / 2 - 0.004), _hole[1] / 2, -0.145), bevel=0)
        _m.box("yellow", (_hole[0], 0.012, 0.34), (0, _hole[1] - 0.004, -0.145), bevel=0)
        for _s in (-1, 1):  # the dado runs on to the door frame
            _a, _b = sorted((_s * (_hole[0] / 2 + 0.12), _s * 2))
            _m.slab("timber_pale", _a, _b, 0.92, 1.08, -0.005, 0.045, bevel=0.01)
            _m.slab("green", _a, _b, 0.12, 0.98, 0.002, 0.022, bevel=0, color="#D5E5D0")
            _m.slab("steel_dark", *sorted((_s * (_hole[0] / 2 + 0.1), _s * 2)), 0, 0.14, 0, 0.025, bevel=0.008)
    if _hole is None:
        for _x in (-2, 0):      # a screw where four panels meet, which hides the black hole between their corners
            for _y in (4 / 3, 8 / 3):
                _m.cyl("steel_satin", 0.026, 0.004, (_x, _y, -0.003), rx(90), seg=12)
                _m.box("steel_dark", (0.03, 0.004, 0.001), (_x, _y, 0.0012), rz(40), bevel=0)
        _m.box("timber_pale", (4, 0.16, 0.05), (0, 1.0, 0.02), bevel=0.01)
        _m.box("green", (3.997, 0.86, 0.02), (0, 0.55, 0.012), bevel=0, color="#D5E5D0")


@piece()
def lg_door_leaf(m):
    """Airlock leaf for lg_wall_door and lg_cap_door. Slides 2.5 m. The same on both faces."""
    w, h = DOOR
    # the leaf is open behind its two windows, so that people see who stands on the far side
    W, y0, y1, top = w / 2 + 0.05, 1.42, 2.08, h + 0.02
    for x0, x1, a, b in ((-W, W, -0.02, y0), (-W, W, y1, top), (-W, -0.88, y0, y1), (-0.22, 0.22, y0, y1), (0.88, W, y0, y1)):
        m.slab("white_panel", x0, x1, a, b, -0.05, 0.05, bevel=0)
    for e in (-1, 1):
        m.box("glass", (0.66, 0.66, 0.012), (e * 0.55, 1.75, 0), bevel=0)
    m.box("rubber", (0.012, h, 0.07), (-w / 2 - 0.052, h / 2, 0), bevel=0.004)
    for s in (-1, 1):
        f = lambda x, y, z: (x, y, s * z)
        for e in (-1, 1):
            m.box("green", (0.9, 1.0, 0.012), f(e * 0.55, 0.65, 0.054), bevel=0.004, color="#D5E5D0")
            m.box("green", (0.78, 0.88, 0.01), f(e * 0.55, 0.65, 0.062), bevel=0.004, color="#C4D6BF")
            for x in (-0.41, 0.41):
                for y in (0.19, 1.11):
                    m.cyl("steel_satin", 0.011, 0.005, f(e * 0.55 + x, y, 0.06), rx(90 * s), seg=8)
            for x in (-0.355, 0.355):  # screws in the window seals
                for y in (-0.2, 0.2):
                    m.cyl("steel_satin", 0.009, 0.004, f(e * 0.55 + x, 1.75 + y, 0.066), rx(90 * s), seg=8)
            for a, b, c, d in ((0, 0.355, 0.77, 0.06), (0, -0.355, 0.77, 0.06), (0.355, 0, 0.06, 0.65), (-0.355, 0, 0.06, 0.65)):
                m.box("rubber", (c, d, 0.02), f(e * 0.55 + a, 1.75 + b, 0.056), bevel=0.006)
        for y in (1.34, 2.3):  # joints between the pressed sheets of the leaf
            m.box("steel_dark", (w + 0.06, 0.006, 0.001), f(0, y, 0.0504), bevel=0)
        m.text("steel_dark", "PULL TO OPEN BY HAND", 0.022, f(0, 0.875, 0.0505), ry(0 if s > 0 else 180), depth=0.001, track=0.06)
        m.box("yellow", (w + 0.09, 0.05, 0.006), f(0, 1.275, 0.052), bevel=0)
        m.box("steel_dark", (0.11, 0.26, 0.006), f(0, 1.05, 0.052), bevel=0.002)       # emergency pull, in a dished plate
        m.tube("yellow", smooth_path([f(0, 0.96, 0.05), f(0, 0.97, 0.085), f(0, 1.05, 0.09), f(0, 1.13, 0.085), f(0, 1.14, 0.05)], 3), 0.009, 8)
        m.box("steel_satin", (w - 0.1, 0.1, 0.005), f(0, 0.07, 0.052), bevel=0.001)
    m.collide((w + 0.1, h, 0.12), (0, h / 2, 0))


@piece(far=35)
def lg_gun_locker(m):
    """Weapons stay here. Twelve numbered boxes, each with a door on hinges, a slotted window and a lock."""
    m.box("steel_dark", (2.36, 0.07, 0.44), (0, 0.035, 0), bevel=0.004)
    m.box("green", (2.4, 1.94, 0.5), (0, 1.03, 0), bevel=0.015)
    m.collide((2.4, 2.0, 0.5), (0, 1.0, 0))
    m.box("black", (2.33, 1.87, 0.012), (0, 1.03, 0.25), bevel=0)
    for i in range(6):
        for j in range(2):
            x, y = -0.975 + 0.39 * i, 0.555 + 0.95 * j
            m.box("green", (0.378, 0.935, 0.022), (x, y, 0.262), bevel=0.006, color="#D5E5D0")
            m.box("green", (0.3, 0.44, 0.006), (x, y - 0.18, 0.274), bevel=0.003, color="#BFD2BA")
            m.box("glass_dark", (0.05, 0.3, 0.003), (x - 0.09, y + 0.2, 0.2748), bevel=0)
            for k in range(4):
                m.box("black", (0.16, 0.007, 0.006), (x + 0.04, y - 0.33 - 0.02 * k , 0.277), bevel=0)
            for e in (-0.36, 0.36):
                m.rod("steel_satin", (x - 0.187, y + e - 0.03, 0.274), (x - 0.187, y + e + 0.03, 0.274), 0.007, seg=8, caps=True)
            m.box("steel_dark", (0.07, 0.13, 0.012), (x + 0.125, y + 0.03, 0.277), bevel=0.003)
            m.box("steel_satin", (0.018, 0.075, 0.018), (x + 0.125, y + 0.015, 0.294), bevel=0.005)
            m.cyl("lamp_green" if (i + j) % 4 else "lamp_red", 0.006, 0.002, (x + 0.125, y + 0.08, 0.283), rx(90), seg=10, color=0.35)
            m.text("paint_white", str(i + 1 + 6 * j), 0.09, (x + 0.06, y + 0.26, 0.2735), depth=0.0015)
    m.box("steel_dark", (2.4, 0.3, 0.05), (0, 2.15, 0.1), bevel=0.01)
    for x in (-0.9, 0.9):
        m.box("steel_dark", (0.05, 0.28, 0.02), (x, 2.13, 0.066), bevel=0.003)
    m.text("paint_white", "GUNS IN THE LOCKER, PLEASE", 0.12, (0, 2.09, 0.127), depth=0.002)


@piece(far=35)
def lg_shoe_rack(m):
    """Slatted rack of visitors' boots and garden shoes, three shelves under a bench-high top."""
    g = np.random.default_rng(33)
    for x in (-0.95, 0.95):
        for z in (-0.15, 0.15):
            L.stick(m, "timber", (x, 0, z), (x, 1.17, z), 0.045, bevel=0.006)
        for y in (0.1, 0.46, 0.82):
            m.box("timber", (0.27, 0.05, 0.022), (x, y - 0.03, 0), ry(90), bevel=0.003)
    for j in range(3):
        y = 0.1 + 0.36 * j
        for z in (-0.13, -0.045, 0.04, 0.125):
            m.box("timber_pale", (1.88, 0.02, 0.07), (0, y + 0.004, z), bevel=0.004, color=0.85 + 0.2 * g.random())
        for i in range(6):
            k, x = g.random(), -0.76 + 0.305 * i + g.normal(0, 0.008)
            if k < 0.42:
                L.boot_pair(m, (x, y + 0.014, 0.0), g.normal(0, 5), int(g.integers(9)), 0.2 if j < 2 else 0.24)
            elif k < 0.8:
                L.boot_pair(m, (x, y + 0.014, 0.0), g.normal(0, 6), int(g.integers(9)))
    for z in (-0.12, 0, 0.12):
        m.box("timber", (2.02, 0.03, 0.112), (0, 1.185, z), bevel=0.006, color=0.9 + 0.1 * g.random())
    m.collide((1.95, 1.2, 0.38), (0, 0.6, 0))


@piece(far=70)
def lg_stall(m):
    """Produce shop: counter with fruit, shelves of goods and an awning. The keeper stands behind, towards -Z."""
    from .vantry import awning
    g = np.random.default_rng(34)
    m.box("timber", (4.0, 0.80, 0.66), (0, 0.45, 0), bevel=0.02)
    m.box("timber_dark", (3.9, 0.06, 0.6), (0, 0.03, 0), bevel=0)
    for i in range(20):
        L.plank(m, "timber_pale", (0.19, 0.72, 0.02), (-1.9 + 0.2 * i, 0.46, 0.338), color=0.82 + 0.22 * g.random())
    for y in (0.11, 0.81):
        m.box("timber", (4.02, 0.07, 0.03), (0, y, 0.352), bevel=0.005)
    m.box("timber_pale", (4.2, 0.045, 0.85), (0, 0.8875, 0), bevel=0.012)
    for x in (-2.0, 2.0):
        L.stick(m, "timber", (x, 0, -1.9), (x, 2.75, -1.9), 0.1, bevel=0.012)
        L.stick(m, "timber", (x * 1.055, 0, 0.38), (x * 1.055, 2.45, 0.38), 0.1, bevel=0.012)
        m.beam("steel_dark", (x * 1.03, 2.7, -1.88), (x * 1.055, 2.4, 0.36), 0.03)
    m.box("timber", (4.32, 0.09, 0.07), (0, 2.42, 0.34), bevel=0.008)
    for i in range(11):         # back boards, upright, with a rail on the outside
        L.plank(m, "timber", (0.372, 2.3, 0.03), (-1.87 + 0.374 * i, 1.25, -1.955), color=0.85 + 0.2 * g.random())
    for y in (0.4, 1.4, 2.25):
        m.box("timber_dark", (4.1, 0.09, 0.03), (0, y, -1.985), bevel=0.004)
    for j in range(3):
        y = 0.95 + 0.48 * j
        m.box("timber_pale", (3.84, 0.03, 0.295), (0, y, -1.797), bevel=0.006)
        for x in (-1.9, -0.64, 0.64, 1.9):
            m.box("timber", (0.28, 0.09, 0.025), (x, y - 0.06, -1.79), ry(90), bevel=0.003)
    awning(m, 4.4, 2.3, (0, 2.72, -1.9), c1="#4F7A5C", c2="#E4DAC2", drop=0.35)
    for x in (-1.2, 1.2):       # name board on two stands off the front beam
        L.stick(m, "timber", (x, 2.44, 0.34), (x, 3.15, 0.34), 0.05, bevel=0.006)
    m.box("green", (3.7, 0.5, 0.05), (0, 2.93, 0.39), bevel=0.015, color="#D5E5D0")
    m.text("paint_white", "THE LONG TABLE", 0.24, (0, 2.82, 0.415), font=SERIF, track=0.06)
    m.collide((4.2, 0.95, 0.85), (0, 0.475, 0)).collide((4.1, 2.4, 0.36), (0, 1.2, -1.85))


@piece(far=40)
def lg_stall_goods(m):
    """Everything for sale on lg_stall, with the till and scales. put_stall() places both."""
    g = np.random.default_rng(36)
    for i, k in enumerate((("orange", "lemon"), ("apple",), ("tomato",), ("pear", "plum"))):
        L.fruit_crate(m, (-1.52 + 0.72 * i, 0.91, 0.1), 0, k, 0.64, 0.46, 0.17, i, (7, 5) if k[0] != "tomato" else (8, 6), 0.041 if k[0] != "tomato" else 0.036)
    # till, scales, a paper roll
    m.box("plastic", (0.2, 0.05, 0.17), (1.55, 0.935, -0.12), bevel=0.012, color="#3C4643")
    q = rx(-52)
    m.box("plastic", (0.07, 0.07, 0.05), (1.55, 0.985, -0.115), bevel=0.005, color="#3C4643")
    m.box("plastic", (0.24, 0.17, 0.018), (1.55, 1.02, -0.13), ry(180) @ q, bevel=0.007, color="#3C4643")
    screens.page(m, "lantern_shop", (0.21, 0.14), np.array([1.55, 1.02, -0.13]) + ry(180) @ q @ np.array([0, 0, 0.0122]), ry(180) @ q)
    m.box("enamel", (0.24, 0.07, 0.24), (1.55, 0.945, 0.24), bevel=0.012, color="#D8D2C4")
    m.box("screen_page", (0.1, 0.03, 0.002), (1.55, 0.945, 0.3625), bevel=0)
    m.text("screen_ink", "0.42 KG", 0.016, (1.55, 0.937, 0.3645), depth=0.0005)
    m.lathe("steel_clean", [(0, 0.0), (0.02, 0.0), (0.02, 0.02), (0.13, 0.022), (0.15, 0.034), (0.146, 0.037), (0.128, 0.026), (0, 0.026)], (1.55, 0.98, 0.24), seg=28, crease=40)
    for k in range(4):
        L.fruit(m, "plum", 0.026, (1.55 + 0.045 * math.cos(1.6 * k), 1.032, 0.24 + 0.045 * math.sin(1.6 * k)), g)
    for i, x in enumerate((1.2, 1.36)):
        L.bottle(m, (1.94, 0.91, 0.28 - 0.1 * i), 0, ("#3E5A34", "#8A5A2A")[i], ("OIL", "CIDER")[i])
    names = ("HONEY", "PLUM", "BEANS", "CHILI", "QUINCE", "SALT", "BEET", "OATS")
    cols = ("#B8742A", "#6E2F3E", "#7D8A3C", "#A83A2A", "#D8A84A", "#D8D2C4", "#7A2238", "#C9A25A")
    for j in range(3):
        y = 0.95 + 0.48 * j
        x = -1.82
        while x < 1.75:
            t = int(g.integers(5)) if j < 2 else (0, 0, 1, 3, 3)[g.integers(5)]
            k = int(g.integers(8))
            if t in (0, 1):         # a run of the same jar
                n = int(g.integers(3, 6)) if t == 0 else 2
                for i in range(n):
                    if x > 1.8:
                        break
                    r_, h_ = (0.048, 0.165) if t == 0 else (0.07, 0.24)
                    L.goods_jar(m, (x + r_, y + 0.015, -1.72 + 0.015 * (i % 2)), g.normal(0, 9), cols[k], names[k], h_, r_, ("#B58A5C", "#8E3B2C")[k % 2])
                    x += 2 * r_ + 0.012
            elif t == 2:            # loaves in a basket
                m.box("timber_pale", (0.44, 0.012, 0.25), (x + 0.23, y + 0.022, -1.78), bevel=0)
                for e in (-1, 1):
                    m.box("timber_pale", (0.44, 0.07, 0.01), (x + 0.23, y + 0.055, -1.78 + e * 0.12), rx(8 * e), bevel=0.002)
                    m.box("timber_pale", (0.01, 0.07, 0.24), (x + 0.23 + e * 0.215, y + 0.055, -1.78), rz(-8 * e), bevel=0.002)
                for i in range(3):
                    L.loaf(m, (x + 0.1 + 0.13 * i, y + 0.03, -1.78), 90 + 7 * i, 0.22, ("#B07A42", "#9A6434")[i % 2])
                x += 0.48
            elif t == 3:            # bottles
                for i in range(4):
                    if x > 1.8:
                        break
                    L.bottle(m, (x + 0.04, y + 0.015, -1.73 - 0.02 * (i % 2)), g.normal(0, 12), ("#3E5A34", "#8A5A2A", "#5A2A38")[k % 3], ("OIL", "CIDER", "PLUM")[k % 3], 0.28, 0.037)
                    x += 0.088
            else:                   # small sacks
                for i in range(2):
                    if x > 1.65:
                        break
                    L.sack(m, (x + 0.1, y + 0.012, -1.78), g.normal(0, 8), 0.18, 0.24, 0.16, ("#B59A6E", "#C9BEA6")[i], ("RYE", "PEAS", "OATS", "SALT")[(k + i) % 4], k + i)
                    x += 0.215
            x += 0.07
    for i, (x, t) in enumerate(((-1.6, "FLOUR"), (-1.1, "RYE"), (1.55, "OATS"))):
        L.sack(m, (x, 0, -1.72), 6 * (-1) ** i, 0.42, 0.62, 0.32, "#B59A6E", t, i, i != 1)
    m.sphere("paper", 0.17, (-1.1, 0.33, -1.72), seg=14, rings=6, squash=0.55, color="#B99B66")      # rye in the open sack


def put_stall(p, at, yaw=0.0):
    p.put("lg_stall", at, yaw)
    p.put("lg_stall_goods", at, yaw, solid=False)


def put_cottage(p, at, yaw=0.0, tint=None):
    p.put("lg_cottage", at, yaw, tint=tint)
    p.put("lg_cottage_inside", at, yaw, solid=False)


@piece(far=40)
def lg_potting_bench(m):
    """Seedlings under the good lamp, with a microscope, a screen, tools, pots and compost below."""
    g = np.random.default_rng(35)
    for k in range(4):
        m.box("timber_pale", (2.6, 0.045, 0.196), (0, 0.9125, -0.3 + 0.2 * k), bevel=0.005, color=0.85 + 0.2 * g.random())
    for k in range(4):
        m.box("timber", (2.42, 0.025, 0.15), (0, 0.29, -0.24 + 0.16 * k), bevel=0.004, color=0.85 + 0.2 * g.random())
    for x in (-1.2, 1.2):
        for z in (-0.33, 0.33):
            L.stick(m, "timber", (x, 0, z), (x, 0.89, z), 0.075, bevel=0.008)
        for y in (0.24, 0.84):
            m.box("timber", (0.62, 0.08, 0.03), (x, y, 0), ry(90), bevel=0.004)
        m.rod("steel_dark", (x, 0.93, -0.34), (x, 1.98, -0.34), 0.016, seg=12)
        m.cyl("steel_dark", 0.04, 0.012, (x, 0.935, -0.34), seg=16)
        m.beam("steel_dark", (x, 1.93, -0.34), (x, 1.95, -0.16), 0.022)
    for z in (-0.33, 0.33):
        m.box("timber", (2.4, 0.08, 0.03), (0, 0.84, z), bevel=0.004)
    m.prism("steel_dark", [(-0.15, 0.0), (0.15, 0.0), (0.09, -0.075), (-0.09, -0.075)], 2.5, (-1.25, 1.9, -0.17), np.array([[0, 1, 0], [0, 0, -1], [1, 0, 0]], float))
    for z in (-0.235, -0.105):
        m.rod("lamp_cool", (-1.15, 1.888, z), (1.15, 1.888, z), 0.016, seg=10, color="#FFF0D2")
    m.tube("black", smooth_path([(-1.2, 1.96, -0.22), (-1.215, 1.9, -0.36), (-1.215, 1.4, -0.365), (-1.215, 0.95, -0.37), (-1.215, 0.6, -0.375), (-1.215, 0.32, -0.36), (-1.17, 0.31, -0.3)], 4), 0.006, 6)
    m.box("steel_dark", (0.12, 0.07, 0.08), (-1.12, 0.337, -0.28), bevel=0.006)       # lamp supply
    for i in range(3):
        L.seedlings(m, 0.5, 0.32, (-0.98 + 0.55 * i, 0.935, -0.17), g, 6, 4, (("#7FA04A", "#8FB04E"), ("#5E8A3A", "#6B9440"), ("#8A4A50", "#7FA04A"))[i], 0.04 + 0.012 * i)
        m.box("paper", (0.05, 0.03, 0.0015), (-0.98 + 0.55 * i, 0.985, -0.0085), bevel=0, color="#E9E0C9")
        m.text("black", ("LEEK", "SAGE", "BEET")[i], 0.014, (-0.98 + 0.55 * i, 0.978, -0.0075), depth=0.0006)
    L.trowel(m, (-0.75, 0.935, 0.24), 14)
    L.clay_pot(m, (-0.35, 0.935, 0.2), 0, 0.055, 0.1, "herb", 1)
    for i in range(3):
        m.lathe("clay", [(0.04, 0), (0.055, 0.075), (0.062, 0.076), (0.062, 0.095), (0.056, 0.095), (0.05, 0.07)], (-0.14, 0.935 + 0.022 * i, 0.22), seg=18, color="#B06A48", crease=50)
    L.microscope(m, (0.5, 0.935, 0.12), 12)
    m.box("plastic", (0.13, 0.016, 0.16), (1.0, 0.943, -0.16), bevel=0.005, color="#3C4643")
    q = rx(-8)
    m.beam("plastic", (1.0, 0.94, -0.2), np.array([1.0, 1.17, -0.17]) + q @ np.array([0, -0.05, -0.014]), 0.034, color="#3C4643")
    m.box("plastic", (0.42, 0.28, 0.022), (1.0, 1.17, -0.17), q, bevel=0.007, color="#3C4643")
    screens.page(m, "lantern_bench", (0.385, 0.245), np.array([1.0, 1.17, -0.17]) + q @ np.array([0, 0, 0.0145]), q)
    m.tube("black", smooth_path([(1.0, 1.05, -0.21), (1.03, 0.98, -0.29), (1.05, 0.95, -0.36), (1.05, 0.9, -0.42), (1.05, 0.6, -0.415), (1.05, 0.4, -0.4), (1.05, 0.33, -0.32)], 4), 0.004, 6)
    m.box("steel_dark", (0.14, 0.05, 0.08), (1.05, 0.327, -0.28), bevel=0.006)
    props.mug(m, (1.16, 0.935, 0.18), 30, "#7E9A62")
    L.sack(m, (0.25, 0.302, 0.0), 5, 0.42, 0.44, 0.3, "#B59A6E", "COMPOST", 4)
    L.watering_can(m, (-0.72, 0.302, 0.05), 25)
    for i in range(3):
        L.clay_pot(m, (0.72 + 0.19 * i, 0.302, 0.08 * (-1) ** i), 0, 0.08, 0.15, None, i)
    m.collide((2.6, 0.95, 0.8), (0, 0.475, 0)).collide((2.5, 1.1, 0.2), (0, 1.45, -0.32))


@piece(far=60)
def lg_bench(m):
    """Garden seat, 1.8 m, back towards -Z: timber slats bolted to two cast iron ends with arms."""
    for i, z in enumerate((-0.17, -0.05, 0.07, 0.19)):
        m.box("timber", (1.8, 0.032, 0.105), (0, 0.446 - 0.006 * (i in (1, 2)) + 0.004 * (i == 3), z), bevel=0.008, color=0.9 + 0.1 * (i % 2))
    lean = lambda y: -0.235 - (y - 0.45) * 0.2
    for y in (0.58, 0.72, 0.86):
        m.box("timber", (1.8, 0.1, 0.026), (0, y, lean(y) + 0.012), rx(-11), bevel=0.008, color=0.95)
    for x in (-0.78, 0.78):
        c = lambda *p: smooth_path([(x, y, z) for y, z in p], 4)
        m.tube("steel_dark", c((0.0, 0.25), (0.2, 0.19), (0.42, 0.21)), 0.018, 8)
        m.tube("steel_dark", c((0.0, -0.32), (0.2, -0.22), (0.42, -0.21), (0.6, lean(0.6) - 0.02), (0.93, lean(0.93) - 0.02)), 0.018, 8)
        m.beam("steel_dark", (x, 0.418, -0.22), (x, 0.418, 0.24), 0.03, 0.022)
        m.tube("steel_dark", c((0.18, 0.19), (0.26, 0.02), (0.18, -0.225)), 0.013, 8)
        m.tube("steel_dark", c((0.42, 0.21), (0.55, 0.24), (0.645, 0.2), (0.65, 0.0), (0.66, lean(0.66) - 0.02)), 0.015, 8)
        m.box("timber", (0.36, 0.022, 0.05), (x, 0.67, 0.03), ry(90), bevel=0.008)
        for z in (0.25, -0.32):
            m.box("steel_dark", (0.055, 0.012, 0.07), (x, 0.006, z), bevel=0.003)
        for z in (-0.17, -0.05, 0.07, 0.19):
            m.sphere("steel_satin", 0.009, (x, 0.462, z), seg=8, rings=4, squash=0.5)
        for y in (0.58, 0.72, 0.86):
            m.sphere("steel_satin", 0.009, (x, y, lean(y) + 0.026), seg=8, rings=4)
    m.collide((1.8, 0.47, 0.5), (0, 0.235, 0.02)).collide((1.8, 0.6, 0.12), (0, 0.7, -0.28))


@piece(far=140)
def lg_lamp_post(m):
    """Small glass lantern on a post, 2.6 m: a cast foot, a collar, four glazing bars round a frosted lamp."""
    m.lathe("steel_dark", [(0, 0), (0.11, 0), (0.11, 0.02), (0.075, 0.035), (0.06, 0.12), (0.045, 0.16), (0.045, 0.6), (0.052, 0.61), (0.052, 0.64), (0.034, 0.66), (0.03, 2.1), (0.05, 2.14), (0.05, 2.17), (0.09, 2.2), (0, 2.2)],
            seg=16, crease=40)
    for a in range(4):
        d = ry(90 * a + 45) @ np.array([0.085, 0.02, 0])
        m.cyl("steel_satin", 0.01, 0.01, d, seg=6)
    m.box("steel_dark", (0.25, 0.022, 0.25), (0, 2.21, 0), bevel=0.006)
    m.lathe("steel_dark", [(0.05, 2.22), (0.05, 2.25), (0, 2.25)], seg=14)
    m.lathe("lamp_warm", [(0, 2.25), (0.045, 2.25), (0.058, 2.3), (0.05, 2.42), (0.025, 2.455), (0, 2.46)], seg=16, color=0.6, crease=80)
    for x in (-1, 1):
        for z in (-1, 1):
            m.beam("steel_dark", (x * 0.108, 2.22, z * 0.108), (x * 0.118, 2.505, z * 0.118), 0.014)
        m.box("steel_dark", (0.25, 0.02, 0.018), (0, 2.5, x * 0.118), bevel=0.003)
        m.box("steel_dark", (0.0175, 0.015, 0.232), (x * 0.118, 2.5, 0), bevel=0)
        m.box("steel_dark", (0.226, 0.01, 0.01), (0, 2.36, x * 0.113), bevel=0)
        m.box("steel_dark", (0.01, 0.01, 0.226), (x * 0.113, 2.36, 0), bevel=0)
    m.lathe("steel_dark", [(0, 2.505), (0.2, 2.505), (0.2, 2.52), (0.05, 2.615), (0.045, 2.64), (0.02, 2.65), (0.026, 2.68), (0, 2.71)], rot=ry(45), seg=4, crease=20)
    m.collide((0.16, 2.5, 0.16), (0, 1.25, 0))


def path_light(p, at, energy=2.6, reach=9.0):
    """What a lamp post, or a pair of them, throws on the ground round it. No shadow. `at` is the ground between them."""
    p.light(np.asarray(at, float) + [0, 2.75, 0], "#FFC98A", energy, reach, far=70)


@piece(far=140)
def lg_rail(m):
    """Timber hand rail, 4 m along X, on steel posts with foot plates and three taut wires."""
    for x in (-1.96, 0, 1.96):
        m.box("steel_dark", (0.045, 0.99, 0.012), (x, 0.5, -0.016), bevel=0, skip="-y+y")
        m.box("steel_dark", (0.045, 0.99, 0.012), (x, 0.5, 0.016), bevel=0, skip="-y+y")
        m.box("steel_dark", (0.075, 0.01, 0.14), (x, 0.005, 0), bevel=0, skip="-y")
        m.box("steel_dark", (0.07, 0.012, 0.08), (x, 0.992, 0), bevel=0, skip="+y")
        for y in (0.3, 0.55, 0.8):
            m.rod("steel_bright", (x - 0.03, y, 0), (x + 0.03, y, 0), 0.011, seg=5)
    m.box("timber", (4, 0.055, 0.11), (0, 1.0255, 0), bevel=0.018)
    for y in (0.3, 0.55, 0.8):
        m.rod("steel_bright", (-2, y, 0), (2, y, 0), 0.004, seg=4)
    m.collide((4, 1.08, 0.1), (0, 0.54, 0))


@piece(far=40)
def lg_row_post(m):
    """Row marker. Letter it with row_number()."""
    L.stick(m, "timber", (0, -0.02, 0), (0, 1.17, 0), 0.07, bevel=0.01)
    m.lathe("timber", [(0.048, 1.16), (0.052, 1.17), (0, 1.2)], rot=ry(45), seg=4)
    m.box("green", (0.42, 0.3, 0.02), (0, 0.98, 0.047), bevel=0.006, color="#D5E5D0")
    m.box("timber", (0.42, 0.018, 0.034), (0, 1.139, 0.047), bevel=0.004)
    m.collide((0.4, 1.17, 0.1), (0, 0.585, 0.02))
    for x in (-0.18, 0.18):
        for y in (0.86, 1.1):
            m.cyl("steel_satin", 0.007, 0.003, (x, y, 0.057), rx(90), seg=8)


def row_number(m, n, line=""):
    for s, at in ((1, 0.056),):
        m.text("paint_white", str(n), 0.17, (0, 0.94 if line else 0.9, at), ry(0 if s > 0 else 180))
        if line:
            m.text("paint_white", line, 0.045, (0, 0.865, at), ry(0 if s > 0 else 180))
    return m


@piece()
def lg_pad(m):
    """Landing deck tile 8 x 8 m."""
    m.box("steel_dark", (8, 0.3, 8), (0, -0.2, 0), bevel=0, skip="-x+x-z+z")
    for i in range(4):
        for j in range(2):
            m.box("wall_panel_dark", (1.985, 0.05, 3.985), (-3 + 2 * i, -0.025, -2 + 4 * j), bevel=0.006, color=0.72 + 0.1 * ((i * 3 + j) % 4) / 3)
    for x in (-2, 2):
        m.box("steel", (0.25, 0.6, 8), (x, -0.62, 0), bevel=0)
    m.collide((8, 0.4, 8), (0, -0.2, 0))


@piece()
def lg_fuel_post(m):
    """Fuel pump, 1.9 m: a cabinet with a service door, a meter, and a hose that ends in a nozzle hung in its holster."""
    m.box("concrete", (0.96, 0.1, 0.76), (0, 0.05, 0), bevel=0.015)
    m.box("green", (0.8, 1.6, 0.56), (0, 0.9, 0), bevel=0.04, color="#D5E5D0")
    m.box("steel_dark", (0.86, 0.07, 0.62), (0, 1.73, 0), bevel=0.02)
    m.box("lamp_amber", (0.5, 0.035, 0.012), (0, 1.73, 0.311), bevel=0.003, color=0.3)
    for s in (-1, 1):
        for e in (-1, 1):
            m.cyl("steel_satin", 0.016, 0.012, (s * 0.44, 0.1, e * 0.33), seg=6)
    # service door with hinges, louvres and a lock
    m.box("green", (0.66, 0.74, 0.015), (0, 0.53, 0.284), bevel=0.006, color="#BFD2BA")
    for i in range(5):
        m.box("black", (0.36, 0.01, 0.007), (0, 0.3 + 0.035 * i, 0.291), bevel=0)
        m.box("green", (0.38, 0.012, 0.012), (0, 0.311 + 0.035 * i, 0.293), rx(-28), bevel=0.002, color="#BFD2BA")
    for y in (0.3, 0.76):
        m.rod("steel_satin", (-0.335, y - 0.04, 0.29), (-0.335, y + 0.04, 0.29), 0.009, seg=10, caps=True)
    m.cyl("steel_satin", 0.018, 0.006, (0.27, 0.6, 0.291), rx(90), seg=16)
    m.box("black", (0.004, 0.016, 0.001), (0.27, 0.6, 0.2975), bevel=0)
    # meter
    m.box("steel_dark", (0.6, 0.46, 0.03), (0, 1.36, 0.282), bevel=0.01)
    screens.page(m, "lantern_fuel", (0.48, 0.32), (0, 1.38, 0.301))
    for i in range(3):
        m.cyl("plastic", 0.017, 0.01, (-0.16 + 0.16 * i, 1.17, 0.296), rx(90), seg=16, bevel=0.002, color=("#3E7A4C", "#D8D2C4", "#A03024")[i])
    m.text("paint_white", "FUEL", 0.13, (0, 0.945, 0.2805), depth=0.0025)
    # hose: from a swivel on the cabinet's side, in a loop, to the nozzle in its holster
    m.rod("steel_satin", (0.39, 1.45, -0.1), (0.46, 1.45, -0.1), 0.045, seg=18, caps=True)
    m.rod("steel_satin", (0.46, 1.45, -0.1), (0.5, 1.43, -0.1), 0.03, seg=14, caps=True)
    m.tube("rubber", smooth_path([(0.48, 1.44, -0.1), (0.56, 1.36, -0.1), (0.6, 1.0, -0.08), (0.58, 0.42, 0.0), (0.54, 0.24, 0.1), (0.52, 0.42, 0.18), (0.515, 0.74, 0.17), (0.515, 0.86, 0.16)], 6), 0.024, 12, caps=False)
    m.box("steel_dark", (0.03, 0.32, 0.2), (0.41, 1.04, 0.1), bevel=0.004)
    m.box("steel_dark", (0.13, 0.02, 0.1), (0.47, 1.16, 0.02), bevel=0.004)
    m.box("steel_dark", (0.13, 0.09, 0.012), (0.47, 1.12, -0.03), bevel=0.003)
    m.rod("steel_satin", (0.515, 0.84, 0.163), (0.515, 0.92, 0.15), 0.029, seg=16, caps=True)
    m.tube("yellow", smooth_path([(0.515, 0.9, 0.155), (0.515, 1.0, 0.14), (0.515, 1.1, 0.1), (0.505, 1.15, 0.04)], 4), 0.03, 14)
    m.rod("steel_satin", (0.505, 1.14, 0.045), (0.49, 1.11, -0.09), 0.017, seg=14, caps=True)
    m.tube("yellow", smooth_path([(0.515, 0.93, 0.18), (0.515, 0.97, 0.225), (0.515, 1.06, 0.2), (0.515, 1.12, 0.11)], 4), 0.007, 7)
    m.collide((0.85, 1.75, 0.65), (0, 0.875, 0)).collide((0.2, 1.3, 0.35), (0.52, 0.8, 0.0))


@piece()
def lg_hub_frame(m):
    """Lattice arm, 48 m along X, that ties two drums together. Six metres deep."""
    from .station import truss
    truss(m, 48, 6, mat="steel", chord=0.5, web=0.24, bays=8, width=5.0)
    m.rod("white_panel", (-24, -3, 0), (24, -3, 0), 1.5, seg=16)
    for i in range(7):
        m.rod("steel", (-21.2 + 7 * i, -3, 0), (-20.8 + 7 * i, -3, 0), 1.7, seg=16, caps=True)
    m.collide((48, 6.4, 5.6), (0, -3, 0))


fewer(KIT, 335)
