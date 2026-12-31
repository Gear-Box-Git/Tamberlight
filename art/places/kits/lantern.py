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

from ..kit.mesh import I3, SERIF, Mesh, rx, ry, rz, smooth_path
from ..kit.place import Kit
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


def tree(m, h, spread, seed, fruit=None, colors=CANOPY, blobs=9, n=130, solid=True):
    g = np.random.default_rng(seed)
    fork = h * 0.42
    lean = g.normal(0, 0.12, 2)
    top = np.array([lean[0], fork, lean[1]])
    m.lathe("timber_dark", [(0.2 * h / 5, 0), (0.12 * h / 5, 0.35), (0.1 * h / 5, 0.9)], seg=8, color=0.95)
    m.tube("timber_dark", [(0, 0.5, 0), (lean[0] * 0.3, fork * 0.6, lean[1] * 0.7), top], 0.09 * h / 5, seg=7)
    for i in range(blobs):
        a, u = 2.4 * i + g.random(), (i + 0.5) / blobs
        rr = spread * (0.25 + 0.6 * math.sin(math.pi * (0.25 + 0.6 * u)))
        c = np.array([math.cos(a) * rr, fork + (h - fork) * (0.18 + 0.68 * u), math.sin(a) * rr])
        m.tube("timber_dark", smooth_path([top, (top + c) / 2 + [0, 0.15, 0], c], 3), 0.032 * h / 5, seg=5, caps=False)
        r = spread * g.uniform(0.42, 0.58)
        p, d = ball(g, n, r, c, 0.75)
        leaves(m, p, d, 0.3 * h / 5, g, colors, 0.55)
        if fruit:
            for q in ball(g, 7, r * 0.95, c, 0.75, 0.9)[0]:
                m.sphere("skin_fruit", 0.055, q, seg=7, rings=4, color=fruit)
    if solid:
        m.collide((0.36, fork, 0.36), (0, fork / 2, 0))
    return m


tree(KIT.add("lg_tree_orange", Mesh()), 3.6, 1.35, 1, "#D9812B")
tree(KIT.add("lg_tree_apple", Mesh()), 4.4, 1.6, 2, "#B23A2A", ("#5F8340", "#4E7236", "#7C984C"))
tree(KIT.add("lg_tree_broad", Mesh()), 7.0, 2.7, 3, blobs=14, n=150)
tree(KIT.add("lg_tree_slim", Mesh()), 6.4, 1.2, 4, colors=("#7F9A4C", "#94AB59", "#69883F"), blobs=10, n=110)


BED_L, BED_W, BED_H = 6.4, 1.15, 0.5


def bed(m, kind, seed):
    """Raised timber bed with one crop, a drip line and an end label."""
    g = np.random.default_rng(seed)
    L, W, H = BED_L, BED_W, BED_H
    for s in (-1, 1):
        for y in (0.13, 0.38):
            m.box("timber", (L, 0.23, 0.05), (0, y, s * (W / 2 - 0.025)), bevel=0.008, color=0.9 + 0.1 * g.random())
            m.box("timber", (0.05, 0.23, W - 0.1), (s * (L / 2 - 0.025), y, 0), bevel=0.008, color=0.85)
        for x in (-L / 2 + 0.06, 0, L / 2 - 0.06):
            m.box("steel_dark", (0.09, H + 0.03, 0.03), (x, H / 2, s * (W / 2 + 0.01)), bevel=0.005)
    m.sheet("clay", lambda u, v: ((u - 0.5) * (L - 0.1), H - 0.05 + 0.02 * math.sin(40 * u) * math.sin(9 * v), (0.5 - v) * (W - 0.1)),
            24, 4, color=SOIL, both=False)
    m.rod("black", (-L / 2, H + 0.01, 0.0), (L / 2, H + 0.01, 0.0), 0.012, seg=5)
    X = lambda n: np.linspace(-L / 2 + 0.25, L / 2 - 0.25, n)
    if kind in ("lettuce", "chard", "cabbage"):
        col = {"lettuce": ("#8FB04E", "#A4BF5E", "#7C9F43"), "chard": ("#3F6A34", "#4C7A3A"), "cabbage": ("#7F9C86", "#6C8C78")}[kind]
        for i, x in enumerate(X(15)):
            for z in (-0.33, 0, 0.33) if kind != "chard" else (-0.25, 0.25):
                o = np.array([x + g.normal(0, 0.02), H - 0.04, z + (0.06 if i % 2 else -0.06)])
                n = 14
                a = np.arange(n) * 2.4 + g.random()
                e = np.linspace(0.25, 1.35, n)
                d = np.column_stack([np.cos(a) * np.cos(e), np.sin(e), np.sin(a) * np.cos(e)])
                if kind == "chard":
                    for q in d[4::2]:
                        m.rod("skin_fruit", o, o + q * 0.26, 0.009, seg=4, color="#B5303C")
                    leaves(m, o + d[4:] * 0.22, d[4:], 0.3, g, col, 0.6, 0.15, 0.1)
                else:
                    leaves(m, o + d * 0.03, d, 0.2 if kind == "lettuce" else 0.24, g, col, 0.95, 0.05, 0.12)
                    if kind == "cabbage":
                        m.sphere("skin_fruit", 0.085, o + [0, 0.1, 0], seg=9, rings=5, color="#A9BE8E")
    elif kind in ("tomato", "bean"):
        hgt = 1.75 if kind == "tomato" else 2.0
        for x in (-L / 2 + 0.1, 0, L / 2 - 0.1):
            m.rod("timber_pale", (x, 0.2, 0), (x, H + hgt, 0), 0.022, seg=6)
        for y in (0.6, 1.2, hgt):
            m.rod("steel_bright", (-L / 2 + 0.1, H + y, 0), (L / 2 - 0.1, H + y, 0), 0.005, seg=4)
        for x in X(13):
            top = H + hgt * g.uniform(0.85, 1.0)
            m.tube("skin_fruit", [(x, H - 0.05, 0), (x + 0.05, H + 0.6, 0.03), (x - 0.03, top, 0)], 0.01, seg=4, color="#5C7A38", caps=False)
            n = 60
            p = np.column_stack([x + g.normal(0, 0.11, n), H + 0.12 + (top - H) * g.random(n) ** 0.85, g.normal(0, 0.12, n)])
            d = np.column_stack([g.normal(0, 0.5, n), np.full(n, 0.1), np.sign(p[:, 2]) * 0.8])
            leaves(m, p, d, 0.21, g, GREENS, 0.6, 0.35)
            for _ in range(6 if kind == "tomato" else 5):
                q = np.array([x + g.normal(0, 0.1), H + 0.2 + (hgt - 0.5) * g.random(), g.choice((-1, 1)) * g.uniform(0.15, 0.24)])
                if kind == "tomato":
                    m.sphere("skin_fruit", g.uniform(0.032, 0.045), q, seg=8, rings=5, color=("#B8321F", "#C8502A", "#8FA03C")[g.integers(3)])
                else:
                    m.rod("skin_fruit", q, q - [0, 0.17, 0], 0.009, seg=4, color="#7FA04A")
    elif kind == "wheat":
        n = 900
        p = np.column_stack([g.uniform(-L / 2 + 0.12, L / 2 - 0.12, n), np.full(n, H - 0.05), g.uniform(-W / 2 + 0.1, W / 2 - 0.1, n)])
        leaves(m, p, (0, 1, 0), 0.8, g, ("#B99B55", "#A98C4A", "#C6AC68"), 0.035, 0.04, 0.09)
        ears = p[:420] + [0, 0.68, 0] + g.normal(0, 0.03, (420, 3))
        leaves(m, ears, (0, 1, 0), 0.17, g, ("#CDB071", "#BE9E58"), 0.24, 0.1, 0.25)
    elif kind == "berry":
        for x in X(16):
            for z in (-0.28, 0.28):
                p, d = ball(g, 26, 0.2, (x, H + 0.05, z), 0.6)
                p[:, 1] = np.maximum(p[:, 1], H - 0.02)
                leaves(m, p, d + [0, 0.5, 0], 0.13, g, GREENS, 0.85, 0.1)
                for q in ball(g, 4, 0.22, (x, H + 0.05, z), 0.35, 0.9)[0]:
                    m.sphere("skin_fruit", 0.026, (q[0], max(q[1], H), q[2]), seg=6, rings=4, color="#B5262C")
    m.collide((L, H, W), (0, H / 2, 0))
    if kind in ("tomato", "bean"):
        m.collide((L - 0.2, 1.8, 0.3), (0, H + 0.9, 0))
    return m


CROPS = ("lettuce", "tomato", "chard", "wheat", "bean", "cabbage", "berry")
for _i, _k in enumerate(CROPS):
    bed(KIT.add(f"lg_bed_{_k}", Mesh(), 150), _k, 50 + _i)


@piece(far=60)
def lg_hedge(m):
    """Clipped hedge 4 m along X, 1 m high."""
    g = np.random.default_rng(6)
    m.box("cloth", (3.9, 0.86, 0.5), (0, 0.45, 0), bevel=0.12, color="#2C4322")
    n = 900
    f = g.random(n)
    p = np.column_stack([g.uniform(-2, 2, n), g.uniform(0.05, 0.98, n), np.where(f < 0.5, -0.28, 0.28)])
    d = np.column_stack([np.zeros(n), np.full(n, 0.3), np.sign(p[:, 2])])
    t = f > 0.7
    p[t] = np.column_stack([g.uniform(-2, 2, t.sum()), np.full(t.sum(), 0.9), g.uniform(-0.28, 0.28, t.sum())])
    d[t] = (0, 1, 0)
    leaves(m, p, d, 0.13, g, CANOPY, 0.7)
    m.collide((4, 1, 0.6), (0, 0.5, 0))


@piece(far=20)
def lg_planter(m):
    """Clay trough of flowers, 1.6 m along X."""
    g = np.random.default_rng(9)
    m.box("clay", (1.6, 0.42, 0.5), (0, 0.21, 0), bevel=0.04, color="#C07A55")
    p, d = ball(g, 260, 0.3, (0, 0.45, 0), 0.8)
    p[:, 0] = g.uniform(-0.72, 0.72, 260)
    p[:, 1] = np.maximum(p[:, 1], 0.42)
    leaves(m, p, d + [0, 0.6, 0], 0.17, g, GREENS, 0.4)
    q = p[:70] + [0, 0.12, 0]
    for k in range(3):
        leaves(m, q, (0, 1, 0), 0.075, g, ("#D9A53A", "#D8CDBA", "#B5503C"), 0.9, 0, 0.9)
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
    m.lathe("white", [(R - 0.1, -0.2), (R + 0.42, -0.2), (R + 0.42, 0.2), (R - 0.1, 0.2)], rot=along, seg=60, color=CREAM)
    m.lathe("white", [(R - 0.1, 0.16), (R - 0.55, 0.16), (R - 0.55, -0.16), (R - 0.1, -0.16)], rot=along, seg=60, color=CREAM)


def cap(m, door):
    """End disc with two rings of lamps. Outside is -Z. `door` is (width, height) at deck level."""
    n = 60
    ring = [(R * math.cos(2 * math.pi * i / n), R * math.sin(2 * math.pi * i / n)) for i in range(n)]
    holes = []
    if door:
        w, h = door
        holes = [[(-w / 2, -AXIS), (w / 2, -AXIS), (w / 2, h - AXIS), (-w / 2, h - AXIS)]]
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
            m.box("steel", (0.75, 0.75, 0.12), pt(a + 5, R * r) + [0, 0, -0.55], rz(a + 5), bevel=0.04)
            m.box("lamp_warm", (0.5, 0.5, 0.05), pt(a + 5, R * r) + [0, 0, -0.63], rz(a + 5), bevel=0.02)
    for i in range(12):    # ribs on the garden side
        if door and 7 <= i <= 10:
            continue            # leaves the airlock clear
        m.box("white", (R * 0.72, 0.2, 0.22), pt(30 * i + 15, R * 0.6) + [0, 0, 0.2], rz(30 * i + 15), bevel=0, color=CREAM)
    g = np.random.default_rng(14)      # ivy climbing the garden side
    a, h = g.uniform(-14.5, 14.5, 3000), g.random(3000) ** 1.7
    top = 5.5 + 3.2 * np.sin(a * 0.55 + 1) + 1.6 * np.sin(a * 1.7)
    if door:
        keep = np.abs(a) > 8.6
        a, h, top = a[keep], h[keep], top[keep]
    p = np.column_stack([a, h * top - AXIS, np.full(len(a), 0.2)])
    q = np.hypot(p[:, 0], p[:, 1])
    p = p[(q < R - 0.6) & (q > R * 0.25)]
    leaves(m, p, (0, -0.2, 1), 0.42, g, CANOPY, 0.8)
    m.lathe("white", [(R * 0.24, 0), (R * 0.24, 0.3), (R * 0.2, 0.3)], (0, 0, 0.1), rx(90), seg=32, color=CREAM)
    if door:
        w, h = door
        side = R - w / 2
        for s in (-1, 1):
            m.collide((side, 2 * R, 0.6), (s * (w + side) / 2, 0, -0.2))
            m.box("yellow", (0.14, h, 0.8), (s * (w / 2 + 0.07), h / 2 - AXIS, -0.2), bevel=0.02)
        m.box("yellow", (w + 0.28, 0.14, 0.8), (0, h - AXIS + 0.07, -0.2), bevel=0.02)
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
            p = np.column_stack([x + g.uniform(-1.4, 1.4, 260), np.full(260, y + 0.15), g.uniform(-3.5, 3.5, 260)])
            leaves(m, p, (0, 1, 0), 0.55, g, GREENS, 0.6, 0.2, 0.7)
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
            n = 200
            p = np.column_stack([s * 8 + g.uniform(-4.2, 4.2, n), np.full(n, 0.65), z + g.uniform(-0.7, 0.7, n)])
            leaves(m, p, (0, 1, 0), 0.7, g, c, 0.5)
    for s in (-1, 1):
        p, d = ball(g, 260, 1.7, (s * 2.6, 3.4, g.uniform(-2, 2)), 0.9)
        leaves(m, p, d, 0.8, g, CANOPY, 0.7)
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
        m.rod("steel", (0, 0.2, z), (0, 1.6, z), 0.035, seg=6)
    for x in (-0.6, 0.6):
        m.rod("steel_bright", (x, 0.02, -3.85), (x, 0.02, 3.85), 0.03, seg=6)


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
        m.box("timber_pale", (1.96, 0.05, 0.232), (0, 0.01, -1.875 + 0.25 * i), bevel=0.006, color=0.85 + 0.15 * ((i * 7) % 5) / 5)


def turf(m, w, d, seed, n, hole=None):
    g = np.random.default_rng(seed)
    m.box("cloth", (w, 0.05, d), (0, 0, 0), bevel=0, skip="-y", color="#4A6A2F")
    p = np.column_stack([g.uniform(-w / 2, w / 2, n), np.full(n, 0.01), g.uniform(-d / 2, d / 2, n)])
    leaves(m, p, (0, 1, 0), 0.12, g, ("#5E8038", "#6F9145", "#4F7230"), 0.22, 0.1, 0.35)


turf(KIT.add("lg_lawn", Mesh()), 4, 4, 20, 1300)


@piece(far=140)
def lg_pond(m):
    """Pond 9 x 6 m with a stone rim, reeds and lilies."""
    g = np.random.default_rng(21)
    k = 40
    out = lambda s, w=0.0: [((4.5 * s + w) * math.cos(t) * (1 + 0.06 * math.sin(3 * t)), (3 * s + w) * math.sin(t) * (1 + 0.08 * math.cos(2 * t)))
                            for t in np.linspace(0, 2 * math.pi, k, endpoint=False)]
    m.prism("rock", out(1), 0.32, (0, 0, 0), holes=[out(0.9)[::-1]], color="#C9BBA6")
    m.prism("glass_dark", out(0.92), 0.2, (0, 0, 0), color="#6FA5A0", bottom=False)
    for i in range(34):
        t = 2 * math.pi * i / 34
        m.sphere("rock", g.uniform(0.18, 0.32), (4.45 * math.cos(t), 0.22, 2.95 * math.sin(t)), seg=7, rings=4, squash=0.6, color="#B5AA9A")
    for c in ((-3, 0.9), (2.7, -1.5), (3.1, 1.0)):
        n = 90
        p = np.column_stack([c[0] + g.normal(0, 0.35, n), np.full(n, 0.18), c[1] + g.normal(0, 0.25, n)])
        leaves(m, p, (0, 1, 0), 1.25, g, GREENS, 0.05, 0.08, 0.12)
    for _ in range(16):
        x, z = g.uniform(-2.4, 2.4), g.uniform(-1.6, 1.6)
        m.cyl("cloth", g.uniform(0.12, 0.22), 0.012, (x, 0.2, z), seg=10, color="#5E8A3A")
    m.collide((9.0, 0.7, 3.4), (0, 0.35, 0)).collide((6.4, 0.7, 5.8), (0, 0.35, 0))


# ---------------------------------------------------------------- cottage
COT_W, COT_D, COT_H = 6.0, 5.0, 2.7


@piece()
def lg_cottage(m):
    """Cottage 6 x 5 m, furnished, floor 6 cm up. Doorway 1.1 m wide in the front, left of centre."""
    g = np.random.default_rng(30)
    W, D, H, t = COT_W, COT_D, COT_H, 0.16
    m.box("timber_pale", (W, 0.12, D), (0, 0, 0), bevel=0, skip="-y", color=0.9)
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
            for a, b, c, d in ((x0 - 0.09, x0, y0, y1 + 0.09), (x1, x1 + 0.09, y0, y1 + 0.09), (x0, x1, y1, y1 + 0.09)) + (
                    ((x0 - 0.12, x1 + 0.12, y0 - 0.07, y0),) if y0 > 0.1 else ()):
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
        m.beam("timber", (s * W / 2, H, -D / 2), (s * W / 2, H, D / 2), 0.14)
    m.beam("timber", (0, H, -D / 2), (0, H, D / 2), 0.14)
    # climbing vine by the door
    n = 420
    p = np.column_stack([-2.55 + g.normal(0, 0.28, n), 2.7 * g.random(n) ** 0.8, np.full(n, D / 2 + 0.05)])
    leaves(m, p, (0, 0.1, 1), 0.19, g, GREENS, 0.75)
    # inside: bed along the left wall, table by the window, stove, shelf
    m.box("timber", (1.1, 0.3, 2.1), (-2.2, 0.25, -1.2), bevel=0.02)
    m.box("linen", (1.02, 0.2, 2.02), (-2.2, 0.48, -1.2), bevel=0.06)
    m.box("cloth", (1.1, 0.08, 1.35), (-2.2, 0.6, -0.82), bevel=0.035, color="#7E9A62")
    m.box("linen", (0.7, 0.14, 0.4), (-2.2, 0.64, -1.95), bevel=0.06)
    m.box("timber", (1.14, 0.9, 0.06), (-2.2, 0.5, -2.27), bevel=0.02)
    m.collide((1.1, 0.62, 2.1), (-2.2, 0.31, -1.2))
    m.cyl("timber", 0.55, 0.05, (1.5, 0.78, 1.0), seg=22, bevel=0.01)
    m.cyl("timber_dark", 0.05, 0.75, (1.5, 0.05, 1.0), seg=8)
    m.cyl("timber_dark", 0.26, 0.04, (1.5, 0.06, 1.0), seg=16)
    m.collide((0.9, 0.8, 0.9), (1.5, 0.43, 1.0))
    for x, z in ((0.75, 0.9), (2.25, 1.15)):
        m.cyl("timber_pale", 0.18, 0.04, (x, 0.46, z), seg=16)
        for a in range(3):
            d = ry(120 * a) @ np.array([0.13, 0, 0])
            m.rod("timber", (x + d[0] * 1.2, 0.06, z + d[2] * 1.2), (x + d[0] * 0.6, 0.46, z + d[2] * 0.6), 0.016, seg=6)
    m.lathe("clay", [(0, 0), (0.05, 0), (0.08, 0.1), (0.05, 0.18), (0.06, 0.2)], (1.55, 0.83, 1.05), seg=12, color="#C07A55")
    leaves(m, np.tile([1.55, 1.0, 1.05], (24, 1)), (0, 1, 0), 0.24, g, ("#D9A53A", "#5E8A3A", "#D8CDBA"), 0.3, 0.2, 0.5)
    m.box("timber_pale", (2.4, 0.86, 0.6), (1.5, 0.49, -2.0), bevel=0.015, color=0.95)
    m.box("tile_white", (2.44, 0.05, 0.64), (1.5, 0.945, -2.0), bevel=0.01)
    m.box("steel_dark", (0.55, 0.02, 0.45), (2.2, 0.98, -2.0), bevel=0.005)
    m.lathe("steel_bright", [(0, 0), (0.12, 0), (0.12, 0.13), (0.125, 0.135)], (2.1, 0.99, -2.0), seg=14)
    for i in range(4):
        m.box("timber", (0.02, 0.6, 0.02), (0.4 + 0.6 * i, 0.5, -1.69), bevel=0)
    m.collide((2.44, 0.97, 0.64), (1.5, 0.485, -2.0))
    m.box("timber", (1.5, 0.04, 0.22), (-1.95, 1.75, -2.23), bevel=0.01)
    for i in range(6):
        m.lathe("clay", [(0, 0), (0.05, 0), (0.06, 0.12), (0.045, 0.16)], (-2.55 + 0.24 * i, 1.77, -2.24), seg=10,
                color=("#C07A55", "#D8CDBA", "#7E9A62")[i % 3])
    m.box("cloth", (2.0, 0.012, 1.5), (0.0, 0.066, 0.3), bevel=0, color="#A8634A")
    m.rod("black", (0.3, 3.4, 0), (0.3, 2.45, 0), 0.008, seg=4)
    m.lathe("steel_dark", [(0.2, 0), (0.05, 0.16), (0.02, 0.2)], (0.3, 2.28, 0), seg=16)
    m.sphere("lamp_warm", 0.055, (0.3, 2.3, 0), seg=10, rings=6)


@piece()
def lg_cottage_door(m):
    """Sliding plank door, 1.2 m, hangs in front of the cottage wall."""
    for i in range(6):
        m.box("green", (0.196, 2.16, 0.045), (-0.5 + 0.2 * i, 1.14, 0), bevel=0.01, color="#D5E5D0")
    for y in (0.35, 1.9):
        m.box("timber", (1.18, 0.14, 0.03), (0, y, 0.035), bevel=0.008)
    for x in (-0.4, 0.4):
        m.box("steel_dark", (0.05, 0.22, 0.02), (x, 2.24, 0.02), bevel=0.004)
    m.rod("steel_bright", (0.42, 0.95, 0.07), (0.42, 1.25, 0.07), 0.013, seg=6, caps=True)
    m.collide((1.2, 2.16, 0.06), (0, 1.14, 0))


# ---------------------------------------------------------------- dock and shared props
for _n, _hole in (("lg_wall", None), ("lg_wall_door", DOOR)):
    _m = wall(KIT.add(_n, Mesh()), mat="white_panel", alt="white_panel", hole=_hole)
    if _hole is None:
        _m.box("timber_pale", (4, 0.16, 0.05), (0, 1.0, 0.02), bevel=0.01)
        _m.box("green", (3.98, 0.86, 0.02), (0, 0.55, 0.012), bevel=0, color="#D5E5D0")


@piece()
def lg_door_leaf(m):
    """Airlock leaf for lg_wall_door and lg_cap_door. Slides 2.5 m."""
    w, h = DOOR
    m.box("white_panel", (w + 0.1, h + 0.04, 0.1), (0, h / 2, 0), bevel=0.02)
    for s in (-1, 1):
        m.box("green", (0.9, 1.0, 0.13), (s * 0.55, 0.65, 0), bevel=0.03, color="#D5E5D0")
        m.box("glass_dark", (0.7, 0.7, 0.13), (s * 0.55, 1.75, 0), bevel=0.05)
    m.box("yellow", (w + 0.1, 0.07, 0.11), (0, 1.27, 0), bevel=0)
    m.collide((w + 0.1, h, 0.12), (0, h / 2, 0))


@piece(far=5)
def lg_gun_locker(m):
    """Weapons stay here. Twelve numbered boxes."""
    m.box("green", (2.4, 2.0, 0.5), (0, 1.0, 0), bevel=0.02, solid=True)
    for i in range(6):
        for j in range(2):
            x, y = -1.0 + 0.4 * i, 0.52 + 0.96 * j
            m.box("green", (0.37, 0.92, 0.03), (x, y, 0.255), bevel=0.01, color="#D5E5D0")
            m.box("steel_bright", (0.05, 0.1, 0.03), (x + 0.12, y, 0.28), bevel=0.006)
            m.box("lamp_green" if (i + j) % 4 else "lamp_red", (0.03, 0.03, 0.01), (x + 0.12, y + 0.11, 0.272), bevel=0, color=0.5)
            m.text("paint_white", str(i + 1 + 6 * j), 0.11, (x - 0.06, y + 0.24, 0.27), depth=0.003)
    m.box("steel_dark", (2.4, 0.3, 0.05), (0, 2.2, 0.1), bevel=0.01)
    m.text("paint_white", "GUNS IN THE LOCKER, PLEASE", 0.12, (0, 2.14, 0.127))


@piece(far=5)
def lg_shoe_rack(m):
    g = np.random.default_rng(33)
    for x in (-0.95, 0.95):
        m.box("timber", (0.04, 1.0, 0.36), (x, 0.5, 0), bevel=0.01)
    for j in range(3):
        m.box("timber_pale", (1.9, 0.03, 0.36), (0, 0.12 + 0.36 * j, 0), bevel=0.006)
        for i in range(6):
            if g.random() < 0.7:
                x = -0.78 + 0.31 * i
                c = ("#6B4A34", "#3C3F42", "#7E8A5A", "#8A5A3A")[g.integers(4)]
                for s in (-0.055, 0.055):
                    m.box("leather", (0.09, 0.07, 0.27), (x + s, 0.17 + 0.36 * j, 0.0), bevel=0.03, color=c)
                    m.box("leather", (0.085, 0.13, 0.11), (x + s, 0.24 + 0.36 * j, -0.08), bevel=0.03, color=c)
    m.box("timber", (2.0, 0.04, 0.4), (0, 1.0, 0), bevel=0.01)
    m.collide((1.95, 1.02, 0.38), (0, 0.51, 0))


@piece(far=70)
def lg_stall(m):
    """Produce shop: counter with fruit, shelves of jars and an awning. The keeper stands behind, towards -Z."""
    from .vantry import FRUIT, awning, crate_fruit, jar
    g = np.random.default_rng(34)
    m.box("timber", (4.0, 0.86, 0.7), (0, 0.43, 0), bevel=0.02)
    for i in range(10):
        m.box("timber_pale", (0.36, 0.74, 0.03), (-1.8 + 0.4 * i, 0.42, 0.36), bevel=0.01, color=0.85 + 0.15 * g.random())
    m.box("timber_pale", (4.2, 0.05, 0.85), (0, 0.885, 0), bevel=0.012)
    for i in range(4):
        crate_fruit(m, (-1.5 + 0.86 * i, 0.93, 0.05), rx(10), g, FRUIT[i % len(FRUIT):][:2] or FRUIT[:2], w=0.76, d=0.55)
    for x in (-2.0, 2.0):
        for z in (-1.9, 0.38):
            m.box("timber", (0.1, 2.75 if z < 0 else 2.45, 0.1), (x, 1.37 if z < 0 else 1.22, z), bevel=0.012)
    m.box("timber", (4.1, 2.3, 0.06), (0, 1.25, -1.95), bevel=0)
    for j in range(3):
        m.box("timber_pale", (3.8, 0.035, 0.28), (0, 0.95 + 0.48 * j, -1.78), bevel=0.006)
        for i in range(17):
            if g.random() < 0.85:
                jar(m, (-1.76 + 0.22 * i, 0.968 + 0.48 * j, -1.78), 0.42, ("#C8792F", "#8FA03C", "#A83A2A", "#D8B45A")[g.integers(4)])
    awning(m, 4.4, 2.3, (0, 2.72, -1.9), c1="#4F7A5C", c2="#E4DAC2", drop=0.35)
    m.box("green", (3.0, 0.5, 0.06), (0, 2.95, -0.2), bevel=0.02, color="#D5E5D0")
    m.text("paint_white", "THE LONG TABLE", 0.24, (0, 2.84, -0.168), font=SERIF, track=0.06)
    m.box("screen_lit", (0.3, 0.2, 0.02), (1.88, 1.05, 0.1), rx(-25), bevel=0, color=0.5)
    m.collide((4.2, 0.95, 0.85), (0, 0.475, 0)).collide((4.1, 2.4, 0.36), (0, 1.2, -1.85))


@piece(far=25)
def lg_potting_bench(m):
    """Seedlings under the good lamp, with a microscope and screen."""
    g = np.random.default_rng(35)
    m.box("timber_pale", (2.6, 0.07, 0.8), (0, 0.9, 0), bevel=0.012)
    m.box("timber", (2.4, 0.04, 0.66), (0, 0.3, 0), bevel=0.01)
    for x in (-1.2, 1.2):
        for z in (-0.32, 0.32):
            m.box("timber", (0.09, 0.88, 0.09), (x, 0.44, z), bevel=0.01)
        m.rod("steel_dark", (x, 0.93, -0.3), (x, 1.95, -0.3), 0.02, seg=6)
    m.box("steel_dark", (2.5, 0.08, 0.3), (0, 1.95, -0.18), bevel=0.02)
    m.box("lamp_cool", (2.3, 0.02, 0.2), (0, 1.9, -0.18), bevel=0, color="#FFF0D2")
    for i in range(3):
        x = -0.95 + 0.62 * i
        m.box("black", (0.54, 0.07, 0.34), (x, 0.97, 0), bevel=0.01)
        for a in range(5):
            for b in range(3):
                o = np.array([x - 0.2 + 0.1 * a, 1.0, -0.1 + 0.1 * b])
                leaves(m, np.tile(o, (6, 1)), (0, 1, 0), 0.1, g, GREENS, 0.5, 0.1, 0.7)
    m.box("steel_dark", (0.2, 0.03, 0.24), (0.72, 0.95, 0.05), bevel=0.008)
    m.box("white", (0.06, 0.3, 0.06), (0.72, 1.1, -0.03), bevel=0.012)
    m.rod("white", (0.72, 1.06, 0.07), (0.72, 1.3, 0.03), 0.028, seg=12, caps=True)
    m.box("steel_dark", (0.42, 0.3, 0.03), (1.05, 1.16, -0.12), rx(-10), bevel=0.01)
    m.box("screen_lit", (0.38, 0.26, 0.01), (1.05, 1.162, -0.1), rx(-10), bevel=0, color=0.6)
    m.lathe("steel_bright", [(0, 0), (0.13, 0), (0.15, 0.26)], (-0.7, 0.32, 0.05), seg=16)
    m.box("linen", (0.45, 0.24, 0.35), (0.2, 0.44, 0), bevel=0.08, color="#B59A6E")
    m.collide((2.6, 0.95, 0.8), (0, 0.475, 0)).collide((2.5, 1.1, 0.2), (0, 1.45, -0.32))


@piece(far=35)
def lg_bench(m):
    """Garden seat, 1.8 m, back towards -Z."""
    for z in (-0.16, -0.03, 0.1, 0.23):
        m.box("timber", (1.8, 0.035, 0.115), (0, 0.45, z), bevel=0.008)
    for y in (0.62, 0.76, 0.9):
        m.box("timber", (1.8, 0.1, 0.03), (0, y, -0.25 - (y - 0.45) * 0.18), rx(-10), bevel=0.008)
    for x in (-0.78, 0.78):
        m.box("steel_dark", (0.05, 0.43, 0.42), (x, 0.215, 0.03), bevel=0.008)
        m.beam("steel_dark", (x, 0.43, -0.21), (x, 0.96, -0.32), 0.04)
    m.collide((1.8, 0.47, 0.5), (0, 0.235, 0.02)).collide((1.8, 0.6, 0.12), (0, 0.7, -0.28))


@piece(far=140)
def lg_lamp_post(m):
    """Small glass lantern on a post, 2.6 m."""
    m.cyl("steel_dark", 0.09, 0.12, seg=10)
    m.cyl("steel_dark", 0.035, 2.2, seg=8)
    m.box("steel_dark", (0.26, 0.03, 0.26), (0, 2.2, 0), bevel=0.006)
    m.box("lamp_warm", (0.13, 0.22, 0.13), (0, 2.34, 0), bevel=0.02, color=0.7)
    for x in (-0.11, 0.11):
        for z in (-0.11, 0.11):
            m.rod("steel_dark", (x, 2.2, z), (x, 2.5, z), 0.01, seg=4)
    m.lathe("steel_dark", [(0.2, 2.5), (0.19, 2.52), (0.04, 2.63), (0, 2.68)], seg=4)
    m.collide((0.16, 2.5, 0.16), (0, 1.25, 0))


@piece(far=140)
def lg_rail(m):
    """Timber hand rail, 4 m along X."""
    for x in (-1.96, 0, 1.96):
        m.box("steel_dark", (0.05, 1.0, 0.05), (x, 0.5, 0), bevel=0)
    m.box("timber", (4, 0.06, 0.11), (0, 1.03, 0), bevel=0.015)
    for y in (0.3, 0.55, 0.8):
        m.rod("steel_bright", (-2, y, 0), (2, y, 0), 0.007, seg=5)
    m.collide((4, 1.08, 0.1), (0, 0.54, 0))


@piece(far=40)
def lg_row_post(m):
    """Row marker. Letter it with row_number()."""
    m.box("timber", (0.07, 1.0, 0.07), (0, 0.5, 0), bevel=0.01)
    m.box("green", (0.42, 0.3, 0.03), (0, 0.98, 0.05), bevel=0.01, color="#D5E5D0")


def row_number(m, n, line=""):
    for s, at in ((1, 0.066), (-1, 0.034)):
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
    """Fuel pump with a hose, 1.9 m."""
    m.box("green", (0.8, 1.7, 0.6), (0, 0.85, 0), bevel=0.05, color="#D5E5D0")
    m.box("steel_dark", (0.6, 0.45, 0.03), (0, 1.35, 0.3), bevel=0.01)
    m.box("screen_lit", (0.5, 0.34, 0.01), (0, 1.36, 0.318), bevel=0, color=0.55)
    m.text("paint_white", "FUEL", 0.16, (0, 0.92, 0.302))
    m.tube("rubber", smooth_path([(0.42, 1.2, 0.1), (0.75, 0.8, 0.15), (0.7, 0.2, 0.2), (0.5, 0.35, 0.25), (0.42, 0.75, 0.2)], 6), 0.035, seg=8)
    m.box("yellow", (0.1, 0.3, 0.16), (0.44, 0.9, 0.2), bevel=0.02)
    m.box("lamp_amber", (0.6, 0.05, 0.4), (0, 1.73, 0), bevel=0.01, color=0.5)
    m.collide((0.85, 1.75, 0.65), (0, 0.875, 0))


@piece()
def lg_hub_frame(m):
    """Lattice arm, 48 m along X, that ties two drums together. Six metres deep."""
    from .station import truss
    truss(m, 48, 6, mat="steel", chord=0.5, web=0.24, bays=8, width=5.0)
    m.rod("white_panel", (-24, -3, 0), (24, -3, 0), 1.5, seg=16)
    for i in range(7):
        m.rod("steel", (-21.2 + 7 * i, -3, 0), (-20.8 + 7 * i, -3, 0), 1.7, seg=16, caps=True)
    m.collide((48, 6.4, 5.6), (0, -3, 0))
