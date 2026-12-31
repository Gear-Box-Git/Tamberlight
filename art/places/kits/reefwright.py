"""Reefwright station kit: shells grown in chambers, rib halls, no straight lines, no bolts.

A station is one tube wound into a spiral around +Y. Each step of STEP degrees is the same shape,
GROW times smaller, so one shell piece makes the whole station:

    place.put("rf_shell_a", yaw=STEP * i, scale=GROW ** i)

Pivots
  whorl pieces  rf_shell_*, rf_skin*, rf_floor*, rf_lip. Built at step 0 around the spiral's own axis.
                The walking floor is y=0 at every size. Always scale them by GROW ** i.
  rf_*          everything else is life size, stands on y=0 and faces +Z.
In the spiral, `spot(deg, x)` gives a floor point x metres outwards from the middle of the tube.
Reefwright things crack, they do not rust. Light follows the ribs, and is dim and cool; harbours are warm.
"""
import math

import numpy as np

from ..kit.mesh import I3, Mesh, align_y, rx, ry, smooth_path
from ..kit.materials import MATERIALS
from ..kit.place import Kit

KIT = Kit("reefwright")
piece = KIT.piece
# Better looking materials, used as soon as the shared list has them.
SHELL = "ceramic_bone" if "ceramic_bone" in MATERIALS else "white"
AMBER = "pane_amber" if "pane_amber" in MATERIALS else "window_warm"

R0 = 44.0          # middle of the tube at step 0, from the axis
WHORL = 2.5        # how much smaller one full turn is
K = 0.415          # tube radius over spiral radius. Neighbouring turns just touch, wall thickness included
STEP = 22.5
B = math.log(WHORL) / (2 * math.pi)
GROW = math.exp(-B * math.radians(STEP))
LIFT = 0.4         # tube centre above the floor, in tube radii
FLOOR_A = math.asin(-LIFT)     # angle around the tube where wall meets floor
FLOOR_W = math.cos(FLOOR_A)    # half floor width, in tube radii

BONE, BONE_DIM, COPPER, DARK = (0.86, 0.83, 0.74), (0.55, 0.54, 0.48), "#C27A52", (0.30, 0.34, 0.36)


def radius(deg):
    """(distance from the axis, tube radius) at an angle along the spiral."""
    R = R0 * math.exp(-B * math.radians(deg))
    return R, K * R


def spot(deg, x=0.0, y=0.0):
    return ry(deg) @ np.array([radius(deg)[0] + x, y, 0.0])


def skin_at(th, ph, rho):
    """Point on the tube: th along the spiral, ph around the tube (0 outwards, 90 deg up), rho in tube radii."""
    R = R0 * np.exp(-B * th)
    r = K * R
    d = R + rho * r * np.cos(ph)
    return np.stack([d * np.cos(th), r * (LIFT + rho * np.sin(ph)), -d * np.sin(th)], -1)


def surf(m, mat, fn, u, v, centre, inward=False, color=1.0, uv=1.0, keep=None):
    """Grid surface fn(U, V) -> points. Faces away from centre(U, V), or towards it if `inward`.
    `keep(U, V)` at the middle of each square leaves holes."""
    U, V = np.meshgrid(u, v, indexing="ij")
    g = np.asarray(fn(U, V), float)
    n = np.cross(np.gradient(g, axis=0), np.gradient(g, axis=1))
    n /= np.maximum(np.linalg.norm(n, axis=2, keepdims=True), 1e-9)
    c = np.broadcast_to(np.asarray(centre(U, V) if callable(centre) else centre, float), g.shape)
    s = np.sign(((g - c) * n).sum(2, keepdims=True).sum())
    n = n * (-s if inward else s)
    run = lambda a: np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(g, axis=a), axis=2).mean(1 - a))])
    t = np.stack(np.meshgrid(run(0), run(1), indexing="ij"), 2) * uv
    i, j = np.meshgrid(np.arange(len(u) - 1), np.arange(len(v) - 1), indexing="ij")
    if keep is not None:
        ok = keep((U[:-1, :-1] + U[1:, 1:]) / 2, (V[:-1, :-1] + V[1:, 1:]) / 2)
        i, j = i[ok], j[ok]
    k, o = (i * len(v) + j).ravel(), len(v)
    idx = np.vstack([np.column_stack([k, k + 1, k + o + 1]), np.column_stack([k, k + o + 1, k + o])])
    if callable(color):
        color = np.asarray(color(U, V), float).reshape(-1, 3)
    return m.add(mat, g, n, t, idx, color)


def vine(m, mat, path, r, seg=8, color=1.0):
    """Tube with a radius for every point, closed at both ends."""
    p = np.asarray(path, float)
    r = np.broadcast_to(np.asarray(r, float), len(p))
    t = np.gradient(p, axis=0)
    t /= np.maximum(np.linalg.norm(t, axis=1, keepdims=True), 1e-9)
    n, frames = align_y(t[0])[:, 0], []
    for d in t:
        n = n - d * (n @ d)
        n /= np.linalg.norm(n)
        frames.append((n, np.cross(d, n)))
    p = np.vstack([p[:1], p, p[-1:]])
    r = np.concatenate([[1e-4], r, [1e-4]])
    F = np.array([frames[0]] + frames + [frames[-1]])
    a = np.linspace(0, 2 * math.pi, seg + 1)
    ring = lambda U, V: p[U] + r[U][..., None] * (np.cos(V)[..., None] * F[U][..., 0, :] + np.sin(V)[..., None] * F[U][..., 1, :])
    U, V = np.meshgrid(np.arange(len(p)), a, indexing="ij")
    g = ring(U, V)
    nn = g - p[:, None]
    nn[0], nn[-1] = -t[0], t[-1]
    nn /= np.maximum(np.linalg.norm(nn, axis=2, keepdims=True), 1e-9)
    run = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))])
    uv = np.stack([V * r.max(), np.broadcast_to(run[:, None], V.shape)], 2)
    k = (np.arange(len(p) - 1)[:, None] * (seg + 1) + np.arange(seg)).ravel()
    o = seg + 1
    return m.add(mat, g, nn, uv, np.vstack([np.column_stack([k, k + 1, k + o + 1]), np.column_stack([k, k + o + 1, k + o])]), color)


def _wave(x, seed):
    """Smooth wobble, -1..1, for anything grown."""
    g = np.random.default_rng(seed)
    return sum(np.sin(x * f + g.random() * 6.28) / (i + 1.5) for i, f in enumerate((1.0, 2.3, 4.1, 7.7))) / 1.4


# ---------------------------------------------------------------- whorl pieces
TH = math.radians(STEP)


def _outer(th, ph):
    """Outside radius of the shell in tube radii: three growth bands a step, each lapping the next."""
    s = th / TH * 3
    band = 1 - s % 1
    return 1.018 + 0.014 * band ** 2 + 0.005 * np.sin(ph * 26 + 2 * np.sin(th * 9)) + 0.008 * np.sin(ph * 5 + 1)


def _shell_color(th, ph):
    s = th / TH * 3
    lines = 0.10 * np.sin(s * 2 * math.pi * 6) * np.sin(ph * 3 + 2)
    streak = 0.16 * _wave(ph * 9, 3) + 0.10 * _wave(ph * 31 + s, 4)
    v = np.clip(0.60 + streak + lines - 0.20 * (s % 1 > 0.90), 0.16, 0.85)
    return v[..., None] * np.array([1.0, 0.97, 0.91])


PANES = {"a": [(0.52, 62, 1.0), (0.42, 14, 1.15), (0.6, -28, 0.8), (0.5, 128, 0.75)],
         "b": [(0.40, 40, 1.1), (0.64, 92, 0.7), (0.55, -8, 0.8), (0.42, -46, 0.9)],
         "c": [(0.55, 28, 0.9), (0.45, 74, 0.7), (0.5, 112, 0.9)]}


def pane(m, t, phd, size, rho, inward=False, lit=True):
    """Leaf-shaped amber window: a glowing skin with dark veins in a pale rim. Lies on the tube."""
    a0, p0 = t * TH, math.radians(phd)
    lp, lt = 0.15 * size, 0.13 * size
    sg = -1 if inward else 1

    def on(q, w, up):
        """q, w in -1..1 along and across the leaf."""
        return skin_at(a0 + lt * q, p0 + lp * w, rho + sg * up)
    e = np.linspace(0, 2 * math.pi, 29)
    rim = np.array([on(math.cos(x), 0.62 * math.sin(x) * (1 - 0.22 * math.cos(x)), 0.012) for x in e])
    c = on(0, 0, 0.022)
    n = c - skin_at(a0, p0, 0.0)
    n *= sg / np.linalg.norm(n)
    m.add(AMBER if lit else "glass_dark", np.vstack([c, rim]), np.tile(n, (30, 1)), np.zeros((30, 2)),
          [(0, i, i + 1) for i in range(1, 29)], 0.9)
    vine(m, SHELL, rim, 0.22 * size ** 0.5, seg=6, color=BONE)
    if lit:
        vine(m, "rust", [on(q, 0.05 * math.sin(4 * q), 0.024) for q in np.linspace(-0.95, 0.95, 7)], 0.09, 4, 0.5)
        for q in (-0.6, -0.25, 0.1, 0.45):
            for s in (-1, 1):
                w = 0.6 * math.sqrt(1 - (q + 0.2) ** 2)
                vine(m, "rust", [on(q, 0, 0.024), on(q + 0.1, s * w * 0.5, 0.02), on(q + 0.28, s * w * 0.88, 0.014)], 0.055, 4, 0.5)


def _ring_boxes(m, ph0, ph1, n, sub, skip=None, t=1.0):
    """Solid boxes along the wall between two angles. `skip(k)` leaves out row k."""
    for k in range(n):
        if skip and skip(k):
            continue
        for s in range(sub):
            a, b = TH * s / sub, TH * (s + 1) / sub
            p, q = ph0 + (ph1 - ph0) * k / n, ph0 + (ph1 - ph0) * (k + 1) / n
            c = np.array([[skin_at(x, y, 1.0) for y in (p, q)] for x in (a, b)])
            along, across = c[1].mean(0) - c[0].mean(0), c[:, 1].mean(0) - c[:, 0].mean(0)
            L = np.linalg.norm(along)
            z = along / L
            x = across - z * (across @ z)
            x /= np.linalg.norm(x)
            y = np.cross(z, x)
            mid = c.reshape(-1, 3).mean(0)
            if y @ (mid - skin_at((a + b) / 2, 0, 0.0)) < 0:
                x, y = -x, -y
            w = max(np.linalg.norm(c[i, 1] - c[i, 0]) for i in (0, 1))
            m.collide((w + 0.1, t, L * 1.04), mid + y * (t / 2 + 0.1), np.column_stack([x, y, z]))


ROWS = 10


def shell(m, panes="a", hole=None, sub=3, seed=1, solid=True):
    """Outside of one step, with the solid boxes for walls, roof and keel.
    hole = (side, half angle, top) leaves a doorway: side 0 outer wall, 1 inner; top in step-0 metres."""
    u, v = np.linspace(-0.004, TH, 25), np.linspace(-math.pi, math.pi, 73)
    surf(m, SHELL, lambda a, p: skin_at(a, p, _outer(a, p)), u, v, lambda a, p: skin_at(a, p, 0), color=_shell_color,
         keep=_hole_keep(hole, 1.5, 0.1))
    g = np.random.default_rng(seed)
    ph = np.radians(np.linspace(-62, 150, 28))  # stops short of the turn inside
    fat = 0.034 * K * R0 * (0.75 + 0.35 * np.cos((ph - 0.77) * 0.7))
    vine(m, SHELL, skin_at(0.02 * _wave(ph * 2, seed), ph, 1.052 + 0.006 * _wave(ph * 3, seed + 1)), fat, 8, (0.80, 0.78, 0.72))
    for q in range(0 if hole else 7):  # sinews from rib to rib
        p = math.radians(-55 + 31 * q + 10 * g.random())
        x = np.linspace(0, TH, 5)
        vine(m, "steel_dark" if q % 3 else "rust", skin_at(x, p + 0.03 * _wave(x * 9, q + seed), 1.075 - 0.02 * np.sin(x / TH * math.pi)), 0.10, 4)
    if not hole:
        for t, d, s in PANES[panes]:
            pane(m, t, d, s, 1.045, lit=g.random() < 0.85)
    for _ in range(26):  # small work lights
        at = skin_at(g.random() * TH, math.radians(-60 + 205 * g.random()), 1.045)
        m.box("lamp_cool" if g.random() < 0.75 else "lamp_warm", (0.2, 0.2, 0.2), at, bevel=0)
    if solid:
        row = None if not hole else (lambda k: k == (0 if hole[0] == 0 else ROWS - 1))
        _ring_boxes(m, FLOOR_A, math.pi - FLOOR_A, ROWS, sub, row)
        _ring_boxes(m, math.pi - FLOOR_A, 2 * math.pi + FLOOR_A, 4, 1)
    return m


def _hole_keep(hole, grow=1.0, extra=0.0):
    """Which squares of the wall stay when a doorway is cut."""
    if not hole:
        return None
    side, half, top = hole
    hi = top / (K * R0) - LIFT + extra

    def keep(a, p):
        s = (np.sin(p) < hi) & (np.sin(p) > -LIFT - 0.13 - extra) & ((np.cos(p) > 0) == (side == 0))
        return ~(s & (np.abs(a - TH / 2) < half * grow))
    return keep


def _rib(m, mat, color):
    """Arch at the start of a step, floor to floor, wide at the feet, with a cusp at the crown."""
    ph = np.linspace(FLOOR_A - 0.05, math.pi - FLOOR_A + 0.05, 61)
    foot = lambda p: np.clip(np.abs(p - math.pi / 2) / (math.pi / 2 - FLOOR_A), 0, 1)
    wide = lambda p: 0.068 + 0.057 * foot(p) ** 5 + 0.008 * _wave(p * 3, 5)     # half width, radians along the spiral
    deep = lambda p: 0.085 + 0.08 * foot(p) ** 6 + 0.055 * np.exp(-((p - math.pi / 2) / 0.13) ** 2) + 0.008 * _wave(p * 4, 8)

    def at(p, w):
        return skin_at(w * wide(p), p, 1.03 - (deep(p) + 0.03) * (1 - np.abs(w) ** 2.6))

    def tone(p, w):
        shade = (0.78 + 0.22 * (1 - np.abs(w) ** 3)) * (0.9 + 0.1 * _wave(p * 11 + w * 3, 9)) * (1 - 0.25 * foot(p) ** 10)
        return np.clip(shade[..., None] * np.array(color), 0, 1)
    surf(m, mat, at, ph, np.sin(np.linspace(-1, 1, 11) * math.pi / 2), lambda p, w: skin_at(p * 0, p, 1.03), color=tone)
    for side in (0, 1):  # solid feet, three boxes high
        for k in range(3):
            p = FLOOR_A + 0.1 + 0.21 * k
            p = math.pi - p if side else p
            w, d = float(wide(p)) * 0.8, float(deep(p)) + 0.02
            a, b = skin_at(0, p, 1.03), skin_at(0, p, 1.03 - d)
            x = (b - a) / np.linalg.norm(b - a)
            z = np.array([0, 0, 1.0])
            m.collide((np.linalg.norm(b - a), 0.24 * K * R0, 2 * w * abs(b[0])), (a + b) / 2, np.column_stack([x, np.cross(z, x), z]))
    q = np.linspace(-0.27, 1.15, 30)
    for s in (-1, 1):
        for p in (q, math.pi - q):
            vine(m, "screen_lit", skin_at(s * wide(p) * 0.93, p, 0.975 + 0.008 * _wave(q * 6, 3)), 0.0042 * K * R0, 5)


def skin(m, kind="hall", hole=None):
    """Inside of one step with its rib. Kinds: hall (warm panes), pass (dark, cool lamps), harbour (lit cream)."""
    u, v = np.linspace(0, TH, 19), np.linspace(FLOOR_A - 0.12, math.pi - FLOOR_A + 0.12, 45)
    if hole:
        h, top = hole[1], math.asin(hole[2] / (K * R0) - LIFT)
        u = np.unique(np.concatenate([u, [TH / 2 - h, TH / 2 + h]]))
        v = np.unique(np.concatenate([v, [top if hole[0] == 0 else math.pi - top]]))
    back = lambda a, p: skin_at(a, p, 0)
    if kind == "harbour":
        def rho(a, p):
            s = (a / TH * 4) % 1
            return 1.0 - 0.016 * (1 - s) ** 3 + 0.004 * _wave(p * 6 + a * 4, 6)

        def tone(a, p):
            s = (a / TH * 4) % 1
            return ((0.94 - 0.16 * (s > 0.86) + 0.06 * _wave(p * 8, 2)) * (0.80 + 0.2 * np.sin(np.clip(p, 0, math.pi))))[..., None] * np.array([1.0, 0.96, 0.86])
        surf(m, SHELL, rho_fn(rho), u, v, back, True, tone)
        ph = np.linspace(FLOOR_A - 0.05, math.pi - FLOOR_A + 0.05, 40)
        vine(m, SHELL, skin_at(0 * ph, ph, 1.0), 0.026 * K * R0 * (1 + 0.6 * np.abs(np.cos(ph)) ** 6), 8, (0.95, 0.9, 0.8))
        for d in (52, 78, 104, 130):
            _lamp(m, 0.5, d, "lamp_warm", 0.7)
        return m
    rho = lambda a, p: 1.0 + 0.012 * np.sin(p * 9 + 3 * np.sin(a * 12)) + 0.012 * np.sin(a / TH * math.pi)

    def tone(a, p):
        s = np.sin(a / TH * math.pi)
        return ((0.42 + 0.25 * s) * (0.9 + 0.14 * _wave(p * 13 + a * 5, 12)))[..., None] * np.array([0.92, 1.0, 1.0])
    surf(m, "blue_grey", rho_fn(rho), u, v, back, True, tone, keep=_hole_keep(hole))
    _rib(m, SHELL, (0.80, 0.83, 0.74))
    for d in (76, 104):
        _lamp(m, 0.34, d, "lamp_cool", 1.0)
    if kind == "hall" and not hole:
        for t, d, s in ((0.55, 48, 0.8), (0.55, 132, 0.8)):
            pane(m, t, d, s, 0.985, inward=True)
    return m


def rho_fn(rho):
    return lambda a, p: skin_at(a, p, rho(a, p))


def _lamp(m, t, d, mat, size):
    """Uneven glowing patch set in the roof."""
    e = np.linspace(0, 2 * math.pi, 15)
    k = 1 + 0.12 * _wave(e * 0 + np.minimum(e, 2 * math.pi - e) * 3, int(d))
    p0 = math.radians(d)
    rim = skin_at(t * TH + 0.045 * size * k * np.cos(e), p0 + 0.085 * size * k * np.sin(e), 0.972)
    c = skin_at(t * TH, p0, 0.965)
    n = skin_at(t * TH, p0, 0) - c
    m.add(mat, np.vstack([c, rim]), np.tile(n / np.linalg.norm(n), (16, 1)), np.zeros((16, 2)), [(0, i, i + 1) for i in range(1, 15)])
    vine(m, SHELL, rim, 0.012 * K * R0 * size, 5, BONE_DIM)


def floor(m, mat="blue_grey", pale=False):
    """Walking floor of one step. The edges curl up into the wall."""
    def at(a, w):
        c = np.clip((np.abs(w) - 0.93) / 0.07, 0, 1)
        g = skin_at(a, np.where(w > 0, FLOOR_A, math.pi - FLOOR_A), np.abs(w) * 1.02)
        g[..., 1] = c ** 2 * 0.02 * K * R0
        return g

    def tone(a, w):
        path = np.exp(-(w / 0.33) ** 4)
        v = (0.62 + 0.38 * path) * (0.95 + 0.08 * _wave(a * 30 + w * 5, 7))
        return np.clip(v, 0, 1)[..., None] * np.array([1.0, 0.98, 0.92] if pale else [1.0, 0.98, 0.93])
    w = np.unique(np.concatenate([np.linspace(-1, 1, 17), [-0.97, -0.94, 0.94, 0.97]]))
    surf(m, mat, at, np.linspace(-0.004, TH, 9), w, (0, -99, 0), color=tone, uv=1.0)
    for s in range(3):
        a, b = TH * s / 3, TH * (s + 1) / 3
        R, r = radius(math.degrees(a))
        half = FLOOR_W * r
        c = (skin_at(a, 0, 0) + skin_at(b, 0, 0)) / 2
        m.collide((2 * half + 0.6, 0.4, (R + half) * TH / 3 + 0.4), (c[0], -0.2, c[2]), ry(math.degrees((a + b) / 2)))
    return m


for _k in "abc":
    shell(KIT.add(f"rf_shell_{_k}", Mesh()), _k, seed=ord(_k))
skin(KIT.add("rf_skin", Mesh()))
skin(KIT.add("rf_skin_pass", Mesh()), "pass")
skin(KIT.add("rf_skin_harbour", Mesh()), "harbour")
floor(KIT.add("rf_floor", Mesh()))
floor(KIT.add("rf_floor_harbour", Mesh()), "concrete", True)


@piece()
def rf_lip(m):
    """The newest edge of the shell: flares past step 0, deepest overhead, with a rolled rim and dock lights."""
    v = np.linspace(-math.pi, math.pi, 73)
    reach = lambda p: 0.20 + 0.10 * np.sin(p) + 0.018 * _wave(np.abs(p) * 5, 21)
    flare = lambda t: 0.10 * t ** 2
    out = lambda t, p: skin_at(-t * reach(p), p, 1.041 + flare(t) + 0.006 * np.sin(p * 26))
    ins = lambda t, p: skin_at(-t * reach(p), p, 1.0 + flare(t) - 0.012 * (1 - (t * 3) % 1) ** 3)
    back = lambda t, p: skin_at(-t * reach(p), p, 0)
    u = np.linspace(0, 1, 13)
    surf(m, SHELL, out, u, v, back, color=lambda t, p: _shell_color(t * TH, p))
    surf(m, SHELL, ins, u, v, back, True, color=lambda t, p: (0.9 - 0.2 * t)[..., None] * np.array([1.0, 0.95, 0.84]))
    rim = skin_at(-reach(v), v, 1.02 + flare(1))
    rim[-1] = rim[0]
    vine(m, SHELL, rim, 0.75 + 0.18 * _wave(np.abs(v) * 7, 22), 10, (0.82, 0.80, 0.74))
    for i in range(0, 72, 6):
        m.sphere("lamp_red" if i % 12 else "lamp_cool", 0.28, rim[i] + (rim[i] - skin_at(0, 0, 0)) * 0.045, 8, 5)
    # floor out to the kerb
    w = np.linspace(-1, 1, 17)

    def at(t, x):
        g = skin_at(-t * (0.09 + 0.06 * (1 - x ** 2)), np.where(x > 0, FLOOR_A, math.pi - FLOOR_A), np.abs(x) * 1.03)
        g[..., 1] = 0
        return g
    surf(m, "concrete", at, np.linspace(0, 1, 5), w, (0, -99, 0), color=(0.8, 0.79, 0.75))
    # belly wall under the floor edge
    q = np.linspace(math.pi - FLOOR_A, 2 * math.pi + FLOOR_A, 25)
    lo = lambda p: skin_at(-0.07 + 0 * p, p, 1.03)
    f0, f1 = at(np.ones(1), np.array([-1.0]))[0], at(np.ones(1), np.array([1.0]))[0]

    def belly(t, p):
        k = ((p - q[0]) / (q[-1] - q[0]))[..., None]
        a = f0 * (1 - k) + f1 * k
        g = a * (1 - t[..., None]) + lo(p) * t[..., None]
        g[..., 2] += 2.2 * np.sin(t * math.pi) * np.sin(k[..., 0] * math.pi)
        return g
    surf(m, SHELL, belly, np.linspace(0, 1, 11), q, (R0, -5, -20),
         color=lambda t, p: (0.52 + 0.14 * np.cos(t * 22) + 0.1 * _wave(p * 9, 5))[..., None] * np.array([1.0, 0.96, 0.87]))
    edge = at(np.ones(17), w) + [0, 0.45, 0]
    vine(m, SHELL, edge, 0.5, 10, (0.86, 0.83, 0.75))
    for a, b in ((0.0, 0.075), (0.075, 0.15)):
        R, r = R0 * math.exp(B * b), K * R0 * math.exp(B * b)
        c = (skin_at(-a, 0, 0) + skin_at(-b, 0, 0)) / 2
        m.collide((2 * FLOOR_W * r + 1.5, 0.4, (R + FLOOR_W * r) * 0.075 + 0.4), (c[0], -0.2, c[2]), ry(-math.degrees((a + b) / 2)))
    for a, b in zip(edge[:-1:4], edge[4::4]):
        d = b - a
        m.collide((np.linalg.norm(d) + 0.5, 1.1, 0.9), [*((a + b) / 2 * [1, 0, 1] + [0, 0.5, 0])], ry(-math.degrees(math.atan2(d[2], d[0]))))
    for k in range(16):  # shell past step 0
        p0, p1 = 2 * math.pi * k / 16, 2 * math.pi * (k + 1) / 16
        p = (p0 + p1) / 2
        L = float(reach(p))
        a, b = skin_at(0, p, 1.07), skin_at(-L, p, 1.12)
        y = np.array([math.cos(p), math.sin(p), 0])
        z = (b - a) / np.linalg.norm(b - a)
        y = y - z * (y @ z)
        y /= np.linalg.norm(y)
        m.collide((2.2 * K * R0 * math.tan(math.pi / 16) * 1.05, 0.9, np.linalg.norm(b - a)), (a + b) / 2, np.column_stack([np.cross(y, z), y, z]))


# ---------------------------------------------------------------- walls across the tube, and doors
def _mouth(w, h, n=33, seed=1):
    """Doorway outline from right foot over the top to left foot, slightly uneven."""
    a = np.linspace(0, math.pi, n)
    c, s = np.cos(a), np.sin(a)
    k = 1 + 0.035 * _wave(a * 2.2, seed) * np.sin(a)
    return np.column_stack([w / 2 * np.sign(c) * np.abs(c) ** 0.55 * k, h * np.abs(s) ** 0.62 * k])


def septum(m, r, w=2.4, h=2.7, t=0.5, seed=1):
    """Wall across the tube at tube radius r, with a doorway. Middle of the floor at the origin, facing +Z."""
    H = _mouth(w, h, seed=seed)
    a = np.arctan2(H[:, 1], H[:, 0])
    c, s, yc = np.cos(a), np.sin(a), LIFT * r
    out = s * yc + np.sqrt((s * yc) ** 2 + (1.02 * r) ** 2 - yc ** 2)
    O = np.column_stack([out * c, out * s])
    for sg in (1, -1):
        def at(U, V):
            k = V.astype(int)
            q = H[k] * (1 - U[..., None]) + O[k] * U[..., None]
            z = sg * t / 2 - 0.09 * r * np.sin(U * math.pi) * np.clip(U * 2, 0, 1) + 0.012 * r * np.sin(V * 0.9) * U * (1 - U)
            return np.concatenate([q, z[..., None]], -1)

        def tone(U, V):
            v = 0.62 + 0.30 * (1 - U) ** 2 + 0.05 * _wave(V * 1.3 + U * 8, 4)
            return np.clip(v, 0, 1)[..., None] * np.array([0.92, 1.0, 1.0])
        surf(m, "blue_grey", at, np.linspace(0, 1, 15) ** 1.4, np.arange(33), (0, yc, -sg * 9 * r), color=tone)
    rim = np.column_stack([H, np.zeros(33)])
    rim[0, 1] = rim[-1, 1] = -0.1
    vine(m, SHELL, rim, t * (0.62 + 0.12 * _wave(np.arange(33) * 0.5, 6)), 10, BONE)
    for k in range(2, 32, 4):  # ridges fanning out from the doorway
        u = np.linspace(0.04, 0.99, 14)
        z = t / 2 - 0.09 * r * np.sin(u * math.pi) * np.clip(u * 2, 0, 1) + 0.012 * r * math.sin(k * 0.9) * u * (1 - u)
        for sg in (1, -1):
            q = np.column_stack([np.outer(1 - u, H[k]) + np.outer(u, O[k]), z if sg > 0 else z - t])
            vine(m, SHELL, q, 0.012 * r * (0.7 + 1.6 * u ** 3), 7, BONE_DIM)
    for sg in (1, -1):
        k = 1 + 0.62 * t / np.array([w / 2, h])
        vine(m, "screen_lit", np.column_stack([H * k, np.full(33, sg * t * 0.42)])[2:-2], 0.022, 5)
    b, top, half = w / 2, r * (1 + LIFT), FLOOR_W * r + 0.6
    for s in (-1, 1):
        m.collide((half + r * 0.09 - b, top, t), (s * (half + r * 0.09 + b) / 2, top / 2, 0))
    m.collide((w, top - h, t), (0, (top + h) / 2, 0))
    return m


def leaf(m, w=2.4, h=2.7, seed=1):
    """Door for a septum: a ridged scallop. Stands behind the wall and rolls sideways."""
    H = _mouth(w + 0.35, h + 0.2, seed=seed)
    for sg in (1, -1):
        def at(U, V):
            k = V.astype(int)
            z = sg * (0.05 + 0.05 * (1 - U ** 3) + 0.022 * U * np.cos(V * math.pi / 2))
            return np.concatenate([H[k] * U[..., None], z[..., None]], -1)
        surf(m, SHELL, at, np.linspace(0, 1, 9), np.arange(33), (0, h / 2, -sg * 50),
             color=lambda U, V: ((0.62 + 0.3 * U + 0.12 * np.cos(V * math.pi / 2) - 0.25 * (U > 0.93)))[..., None] * np.array([0.98, 0.95, 0.86]))
    vine(m, "steel_bright", np.column_stack([H, np.zeros(33)]), 0.05, 6, COPPER)
    m.lathe("steel_bright", [(0.24, 0.0), (0.24, 0.13), (0.16, 0.16), (0, 0.16)], (0, 1.1, 0), rx(90), 18, COPPER)
    m.lathe("steel_bright", [(0.24, 0.0), (0.24, 0.13), (0.16, 0.16), (0, 0.16)], (0, 1.1, 0), rx(-90), 18, COPPER)
    m.collide((w + 0.3, h + 0.1, 0.16), (0, h / 2, 0))
    return m


# ---------------------------------------------------------------- furniture
def _pod(m, r, h, top="blue_grey", tone=(0.55, 0.6, 0.62), mat="teal", body=0.75):
    """Stool that rises out of the floor."""
    m.lathe(mat, [(r * 1.28, 0), (r * 1.05, h * 0.12), (r * 0.94, h * 0.35), (r * 0.95, h * 0.7), (r, h * 0.92)], seg=26, color=body, crease=80)
    m.lathe(SHELL, [(r * 0.98, h * 0.88), (r * 1.05, h * 0.94), (r * 1.0, h), (r * 0.93, h)], seg=26, color=BONE, crease=80)
    m.lathe(top, [(r * 0.94, h * 0.97), (r * 0.7, h * 1.02), (0, h * 1.03)], seg=26, color=tone, crease=80)


@piece(far=90)
def rf_stool(m):
    _pod(m, 0.42, 0.46)
    m.collide((0.78, 0.46, 0.78), (0, 0.23, 0))


@piece(far=90)
def rf_table(m):
    m.lathe(SHELL, [(0.42, 0), (0.2, 0.08), (0.12, 0.35), (0.2, 0.62), (0.62, 0.71), (0.66, 0.74), (0.62, 0.77), (0, 0.76)], seg=30, color=BONE, crease=70)
    m.cyl("teal", 0.05, 0.1, (0.2, 0.76, 0.1), seg=12).cyl("steel_bright", 0.13, 0.02, (-0.2, 0.76, -0.12), seg=16, color=COPPER)
    m.collide((1.1, 0.77, 1.1), (0, 0.385, 0))


def oval_screen(m, at, a, b, rot=I3, seed=0):
    e = np.linspace(0, 2 * math.pi, 29)
    egg = np.column_stack([a * np.cos(e) * (1 - 0.10 * np.sin(e)), b * np.sin(e), 0 * e])
    P = np.vstack([[0, 0, 0.02], egg]) @ rot.T + np.asarray(at, float)
    f = [(0, i, i + 1) for i in range(1, 29)]
    m.add("teal", P, np.tile(rot[:, 2], (30, 1)), np.zeros((30, 2)), f, 1.0)
    m.add("steel_dark", P - 0.06 * rot[:, 2], np.tile(-rot[:, 2], (30, 1)), np.zeros((30, 2)), f, 0.8)
    vine(m, SHELL, egg @ rot.T + at - 0.015 * rot[:, 2], 0.038, 8, BONE)
    g = np.random.default_rng(seed + 3)
    x = np.linspace(-1, 1, 13)
    for i, y in enumerate((0.5, 0.25, 0.0, -0.25, -0.5)):
        L = a * 0.62 * math.sqrt(1 - y * y) * (0.7 + 0.3 * g.random())
        q = np.column_stack([L * x, b * y + 0.018 * np.sin(x * 7 + i), 0 * x + 0.027])
        vine(m, "screen_lit", q @ rot.T + at, 0.008, 4)


@piece(far=120)
def rf_screen(m):
    """Oval screen on a grown stem. Its use point is about 0.8 m in front."""
    oval_screen(m, (0, 1.42, 0.02), 0.34, 0.44)
    vine(m, SHELL, smooth_path([(0.25, -0.05, -0.22), (0.14, 0.4, -0.16), (0.03, 0.85, -0.08), (0, 1.15, -0.04)], 4),
         np.linspace(0.13, 0.05, 13), 8, BONE)
    m.collide((0.6, 1.8, 0.35), (0.05, 0.9, -0.08))


def _arc_top(m, w, d, y0, y1, bend, mat, color, n=13):
    """Slab with rounded ends, bowed towards +Z in the middle."""
    x = np.linspace(-1, 1, n)
    f = lambda s: np.column_stack([x * w / 2, bend * (1 - x ** 2) + s * d / 2 * np.sqrt(np.clip(1 - np.abs(x) ** 5, 0, 1))])
    m.prism(mat, np.vstack([f(1), f(-1)[::-1][1:-1]]), y1 - y0, (0, y0, 0), color=color)


def counter(m, w=3.0, bend=0.35):
    _arc_top(m, w - 0.25, 0.42, 0, 0.94, bend, "teal", 0.8)
    _arc_top(m, w, 0.66, 0.94, 1.0, bend, SHELL, BONE, 17)
    for i in range(9):  # ribs up the front
        x = -0.88 + 0.22 * i
        z = bend * (1 - x * x) + 0.21 * math.sqrt(1 - abs(x) ** 5)
        X = x * (w - 0.25) / 2
        vine(m, SHELL, [(X, 0, z + 0.10), (X, 0.3, z + 0.02), (X, 0.7, z + 0.02), (X, 0.96, z + 0.09)], [0.06, 0.04, 0.035, 0.05], 6, BONE_DIM)
    m.collide((w, 1.0, 0.62 + bend * 0.6), (0, 0.5, bend * 0.6))
    return m


counter(KIT.add("rf_counter", Mesh(), 110))


@piece(far=140)
def rf_stall(m):
    """Counter under a fan of copper skin on bone fingers. The keeper stands behind it."""
    counter(m, 3.4, 0.5)
    root, n = np.array([0, 0.0, -1.5]), 9
    tips = []
    for i in range(n):
        a = math.radians(-64 + 128 * i / (n - 1))
        tip = np.array([2.5 * math.sin(a), 2.55 + 0.25 * math.cos(a), -1.3 + 2.7 * math.cos(a)])
        p = smooth_path([root + [0.05 * (i - 4), 0, 0], [0.09 * (i - 4), 1.5, -1.62], [0.5 * tip[0], 2.75, -1.3 + 0.35 * (tip[2] + 1.3)], tip], 5)
        tips.append(p)
        vine(m, SHELL, p, np.linspace(0.075, 0.018, len(p)), 6, BONE)
    T = np.array(tips)

    def web(U, V):
        i, f = np.minimum(V.astype(int), n - 2), V - np.minimum(V.astype(int), n - 2)
        k = np.round(U).astype(int)
        p = T[i, k] * (1 - f[..., None]) + T[i + 1, k] * f[..., None]
        sag = np.sin(f * math.pi)
        end = (k == T.shape[1] - 1) * sag[...] * 0.16
        p[..., 1] -= 0.07 * sag * (U / T.shape[1])
        return p - end[..., None] * (T[i, -1] - T[i, -3])
    u, v = np.arange(7, T.shape[1]), np.linspace(0, n - 1, 4 * (n - 1) + 1)
    tone = lambda U, V: (0.75 + 0.25 * np.abs(np.cos(V * math.pi)))[..., None] * np.array([0.33, 0.12, 0.06])
    surf(m, "cloth", web, u, v, (0, 0, 0), color=tone)
    for x in (-0.9, 0.9):
        m.sphere("lamp_warm", 0.09, (x, 2.25, 0.2), 12, 6)
        m.rod("steel_bright", (x, 2.3, 0.2), (x, 2.62, 0.2), 0.012, 5, color=COPPER)
    m.collide((0.9, 2.4, 0.3), (0, 1.2, -1.55))


@piece(far=90)
def rf_niches(m):
    """Honeycomb shelf, 2.4 m wide, with jars, spares and folded goods."""
    g = np.random.default_rng(4)
    pts = [(x * 0.52 + (0.26 if j % 2 else 0), 0.42 + 0.46 * j) for j in range(4) for x in range(-2, 2 + (j % 2 == 0))]
    W = 1.35
    m.box("teal", (2 * W - 0.1, 2.05, 0.12), (0, 1.02, -0.2), bevel=0.05, color=0.6)
    for i, (x, y) in enumerate(pts):
        e = np.linspace(0, 2 * math.pi, 17)
        for z, rr in ((0.12, 0.030), (-0.05, 0.030)):
            vine(m, SHELL, np.column_stack([x + 0.235 * np.cos(e), y + 0.205 * np.sin(e), 0 * e + z]), rr, 5, BONE)
        m.lathe(SHELL, [(0.235, -0.14), (0.235, 0.14)], (x, y, 0), rx(90), 16, BONE_DIM)
        c = [("skin_fruit", "#8A3B22"), ("glass_dark", 1.0), ("skin_fruit", "#5F7A4A"), ("steel_bright", COPPER), ("cloth", "#46606E")][g.integers(5)]
        for q in range(2):
            m.cyl(c[0], 0.055 + 0.02 * g.random(), 0.12 + 0.12 * g.random(), (x - 0.08 + 0.16 * q, y - 0.19, 0), seg=10, bevel=0.01, color=c[1])
    m.collide((2 * W, 2.1, 0.45), (0, 1.05, 0))


@piece(far=110)
def rf_bunk(m):
    """Sleeping shell, long side to +Z: hood, mattress, blanket and a small lamp."""
    def hood(a, x):
        k = np.sqrt(np.clip(1 - x ** 4, 0, 1)) * 0.98 + 0.02
        d = np.maximum(np.cos(a), -0.35)
        return np.stack([1.25 * x, 0.35 + 1.45 * np.sin(np.clip(a, 0, math.pi)) * k, -0.55 + 0.62 * (0.15 - np.cos(a)) * k * 1.0], -1) + 0 * d[..., None]
    a, x = np.linspace(0, 2.25, 15), np.sin(np.linspace(-1, 1, 25) * math.pi / 2)
    ridge = lambda A, X: (0.72 + 0.16 * np.cos(X * 26))[..., None] * np.array([1.0, 0.96, 0.86])
    c = lambda A, X: np.stack([1.0 * X, 0 * X + 0.6, 0 * X - 0.45], -1)
    surf(m, SHELL, hood, a, x, c, color=ridge)
    surf(m, SHELL, hood, a, x, c, True, color=(0.42, 0.45, 0.45))
    edge = hood(np.full(25, 2.25), x)
    vine(m, SHELL, edge, 0.06, 8, BONE)
    _arc_top(m, 2.5, 1.0, 0, 0.42, 0.0, "teal", 0.7, 21)
    _arc_top(m, 2.36, 0.88, 0.42, 0.54, 0.0, "linen", 0.9, 21)
    m.box("blanket_blue", (1.35, 0.07, 0.9), (0.36, 0.55, 0.0), bevel=0.03)
    m.box("linen", (0.42, 0.12, 0.62), (-0.86, 0.6, 0), bevel=0.05)
    m.sphere("lamp_warm", 0.055, (-0.8, 1.25, -0.42), 10, 6)
    m.collide((2.5, 0.56, 1.0), (0, 0.28, 0)).collide((2.4, 1.8, 0.3), (0, 0.9, -0.85))


@piece(far=110)
def rf_medbed(m):
    """Clinic bed with a scanning rib that arches over it. Long side to +Z."""
    _arc_top(m, 2.3, 0.95, 0, 0.62, 0.0, "teal", 0.75, 21)
    _arc_top(m, 2.36, 1.0, 0.62, 0.68, 0.0, SHELL, BONE, 21)
    _arc_top(m, 2.1, 0.8, 0.68, 0.78, 0.0, "linen", 1.0, 21)
    m.box("linen", (0.36, 0.1, 0.5), (-0.8, 0.82, 0), bevel=0.04)
    for x in (-0.15, 0.55):
        p = smooth_path([(x, 0, -0.72), (x, 1.0, -0.86), (x, 1.75, -0.35), (x, 1.72, 0.3)], 6)
        vine(m, SHELL, p, np.linspace(0.13, 0.05, len(p)), 8, BONE)
        vine(m, "screen_lit", p[5:] - [0, 0.0, -0.0] + np.array([0, -0.10, 0.04]), 0.016, 5)
    oval_screen(m, (-0.95, 1.5, -0.55), 0.26, 0.32, rx(-8), 4)
    vine(m, SHELL, [(-0.95, 0.4, -0.7), (-0.95, 0.85, -0.68), (-0.95, 1.22, -0.6)], 0.05, 6, BONE)
    m.collide((2.36, 0.78, 1.0), (0, 0.39, 0)).collide((2.2, 1.9, 0.3), (-0.1, 0.95, -0.78))


@piece()
def rf_gourd(m):
    """Fuel gourd, 3.6 m tall, held in a copper net."""
    pr = [(0.55, 0), (0.7, 0.12), (0.5, 0.35), (0.95, 0.8), (1.3, 1.45), (1.32, 1.9), (1.05, 2.5), (0.62, 2.95), (0.42, 3.25), (0.46, 3.45), (0.2, 3.6), (0, 3.6)]
    m.lathe(SHELL, pr, seg=28, color=(0.80, 0.77, 0.69), crease=80)
    P = np.array(pr[1:9])
    for i in range(10):
        a = 2 * math.pi * i / 10
        for s in (-1, 1):
            t = a + s * np.linspace(0, 0.9, 8)
            vine(m, "steel_bright", np.column_stack([(P[:, 0] + 0.02) * np.cos(t), P[:, 1], (P[:, 0] + 0.02) * np.sin(t)]), 0.028, 5, COPPER)
    vine(m, "rubber", smooth_path([(0, 3.5, 0), (0, 3.9, 0.3), (0.2, 3.4, 1.35), (0.3, 1.2, 1.65), (0.35, 0.05, 1.5)], 6), 0.07, 8)
    m.collide((2.0, 3.6, 2.0), (0, 1.8, 0))


@piece()
def rf_arm(m):
    """Tending arm, 7 m tall: grown in rings, curls over a ship to fuel or mend it. Reaches to +Z."""
    p = smooth_path([(0, 0, 0), (0, 2.2, -0.9), (0, 4.8, -0.8), (0, 6.6, 0.9), (0, 6.5, 3.0), (0, 5.2, 4.1)], 8)
    r = np.linspace(0.62, 0.17, len(p))
    r[:4] = [1.1, 0.85, 0.7, 0.64]
    vine(m, SHELL, p, r, 12, (0.36, 0.37, 0.35))
    t = np.gradient(p, axis=0)
    for i in range(2, len(p) - 1, 2):
        d = t[i] / np.linalg.norm(t[i])
        k = r[i]
        m.lathe(SHELL, [(k * 1.02, -0.17), (k * 1.22, -0.10), (k * 1.12, 0.16), (k * 0.98, 0.2)], p[i], align_y(d), 16, (0.58, 0.56, 0.50), crease=70)
    e = t[-1] / np.linalg.norm(t[-1])
    m.lathe("steel_bright", [(0.12, 0), (0.24, 0.12), (0.2, 0.4), (0.09, 0.62), (0, 0.62)], p[-1], align_y(e), 16, COPPER)
    m.sphere("lamp_amber", 0.07, p[-1] + [0, 0.2, 0.2], 8, 5)
    m.collide((1.5, 5.6, 1.5), (0, 2.8, -0.5))


@piece(far=150)
def rf_pool(m):
    """Tide pool, 4 m across, that cleans the air: water, weed and coral in a bone lip."""
    e = np.linspace(0, 2 * math.pi, 37)
    k = 1.85 + 0.12 * np.sin(3 * e) + 0.06 * np.sin(5 * e + 1)
    ring = np.column_stack([k * np.cos(e), 0 * e + 0.38, k * np.sin(e)])
    vine(m, SHELL, ring, 0.2, 10, BONE)
    m.prism("teal", ring[:-1][:, [0, 2]] * 1.06, 0.36, color=0.7)
    m.prism("glass_dark", ring[:-1][:, [0, 2]] * 0.96, 0.0, (0, 0.44, 0), bottom=False)
    vine(m, "screen_lit", np.column_stack([ring[:, 0] * 0.89, 0 * e + 0.455, ring[:, 2] * 0.89]), 0.018, 5)
    g = np.random.default_rng(7)
    for _ in range(34):
        a, d, h = g.random() * 6.28, 1.45 * math.sqrt(g.random()), 0.5 + 1.5 * g.random()
        x, z, s = d * math.cos(a), d * math.sin(a), g.random() * 6.28
        y = np.linspace(0, 1, 6)
        sway = np.column_stack([x + 0.16 * h * y * np.sin(y * 4 + s), 0.4 + h * y, z + 0.16 * h * y * np.cos(y * 3 + s)])
        wide = np.array([math.cos(s), 0, math.sin(s)]) * 0.07
        blade = lambda U, V: sway[U.astype(int)] + (V * np.sin(0.4 + 2.6 * U / 5))[..., None] * wide
        surf(m, "foliage", blade, np.arange(6), np.array([-1.0, 1.0]), (x, 0, z - 9), color=0.7 + 0.5 * g.random() * np.array([1, 0.9, 0.6]))
    for _ in range(9):
        a, d = g.random() * 6.28, 1.5 * g.random()
        m.sphere("skin_fruit", 0.13 + 0.14 * g.random(), (d * math.cos(a), 0.46, d * math.sin(a)), 10, 6, 0.8, ["#A8603F", "#C9A27C", "#7E4A52"][g.integers(3)])
    m.collide((3.6, 0.56, 2.7), (0, 0.28, 0)).collide((2.7, 0.56, 3.6), (0, 0.28, 0))


@piece(far=110)
def rf_bench(m):
    """Mending bench, 3 m: sealer arm, clamps, cracked scales waiting for glaze."""
    counter(m, 3.0, 0.2)
    p = smooth_path([(-1.1, 1.0, -0.1), (-1.15, 1.6, -0.25), (-0.7, 2.0, -0.05), (-0.35, 1.65, 0.2)], 6)
    vine(m, SHELL, p, np.linspace(0.09, 0.035, len(p)), 8, BONE)
    m.cyl("steel_bright", 0.05, 0.22, p[-1] - [0, 0.2, 0], seg=10, color=COPPER)
    m.sphere("lamp_warm", 0.045, p[-1] + [0.08, 0, 0.05], 8, 5)
    for i, (x, a) in enumerate(((0.1, 10), (0.62, -25), (1.0, 40))):
        q = ry(a)
        dome = lambda U, V: np.stack([0.3 * U * np.cos(V), 1.02 + 0.09 * (1 - U ** 2), 0.22 * U * np.sin(V)], -1) @ q.T + [x, 0, 0.14]
        surf(m, SHELL, dome, np.linspace(0, 1, 5), np.linspace(0, 2 * math.pi, 17), (x, 0, 0.1), color=(0.78, 0.74, 0.66))
        vine(m, "black", dome(np.linspace(-0.9, 0.9, 7), np.full(7, 0.5) + 0.5 * np.sin(np.arange(7) * 2.0)) + [0, 0.004, 0], 0.006, 4)
    oval_screen(m, (1.25, 1.5, -0.2), 0.2, 0.27, rx(-6), 6)
    vine(m, SHELL, [(1.25, 0.98, -0.2), (1.25, 1.1, -0.24), (1.25, 1.26, -0.23)], 0.035, 6, BONE)


@piece(far=110)
def rf_console(m):
    """Keeper's desk: three oval screens over a bowed counter."""
    counter(m, 2.8, 0.45)
    for i, x in enumerate((-0.85, 0, 0.85)):
        R = ry(-x * 28) @ rx(-14)
        z = 0.42 * (1 - (x / 1.4) ** 2) + 0.02
        oval_screen(m, (x, 1.48, z), 0.36, 0.3, R, i)
        vine(m, SHELL, [(x, 0.98, z), (x, 1.1, z - 0.05), (x, 1.24, z - 0.02)], 0.045, 6, BONE)


@piece(far=140)
def rf_scale_stack(m):
    """Spare hull scales leaning in a rack."""
    for i in range(6):
        q = rx(-16 - 2 * i)
        def scale(U, V):
            w = 0.62 * np.sqrt(np.clip(1 - np.abs(2 * U - 1) ** 3, 0, 1))
            return np.stack([w * V, 1.5 * U, 0.12 * (1 - V ** 2)], -1) @ q.T + [0.03 * (i % 2), 0.12, 0.45 - 0.17 * i]
        tone = np.array([0.82, 0.79, 0.70]) * (1 - 0.05 * (i % 3))
        surf(m, SHELL, scale, np.linspace(0, 1, 11), np.linspace(-1, 1, 7), (0, 0.7, -9), color=tone)
        surf(m, SHELL, scale, np.linspace(0, 1, 11), np.linspace(-1, 1, 7), (0, 0.7, -9), True, color=tone * 0.6)
    for x in (-0.45, 0.45):
        vine(m, "steel_bright", [(x, 0.5, -0.95), (x, 0.1, -0.7), (x, 0.08, 0.5), (x, 0.3, 0.62)], 0.045, 6, COPPER)
    m.collide((1.3, 1.5, 1.5), (0, 0.75, -0.1))


@piece(far=400)
def rf_pad_ring(m):
    """Landing mark: nested growth rings in copper with flush lights, 26 x 42 m."""
    e = np.linspace(0, 2 * math.pi, 73)
    for k, w in ((1.0, 0.35), (0.86, 0.14), (0.70, 0.10)):
        f = lambda q: np.column_stack([13 * q * np.cos(e), 21 * q * np.sin(e)])[:-1]
        m.prism("steel_bright", f(k), 0.012, holes=[f(k - w / 15)], color="#8A5238", bottom=False)
    for i in range(24):
        a = 2 * math.pi * i / 24
        m.cyl("lamp_warm" if i % 6 else "lamp_green", 0.12, 0.02, (13.4 * math.cos(a), 0, 21.4 * math.sin(a)), seg=10)


@piece()
def rf_whisker(m):
    """Listening whiskers, 16 m, for the eye of the spiral."""
    for i in range(5):
        a = math.radians(72 * i)
        d = np.array([math.cos(a), 0, math.sin(a)])
        h = 16 - 2.2 * i
        p = smooth_path([d * 0.4, d * 0.9 + [0, h * 0.3, 0], d * 1.9 + [0, h * 0.7, 0], d * 4.0 + [0, h, 0]], 5)
        vine(m, SHELL, p, np.linspace(0.32, 0.05, len(p)), 7, BONE)
        m.sphere("lamp_red" if i % 2 == 0 else "lamp_cool", 0.16, p[-1], 8, 5)


@piece(far=250)
def rf_lantern(m):
    """Hanging lamps, the stem runs from 8 m above the origin to bells 6 to 9 m below it: glowing bells on copper threads."""
    vine(m, SHELL, [(0, 8, 0), (0, 0, 0), (0.05, -3, 0), (0, -5.5, 0)], [0.16, 0.09, 0.05, 0.07], 7, BONE)
    for i in range(7):
        a, d, y = 2.4 * i, 0.35 + 0.17 * i, -6.2 - 0.42 * ((i * 3) % 7)
        e = np.array([d * math.cos(a), y, d * math.sin(a)])
        vine(m, "steel_bright", smooth_path([(0, -5.4, 0), (e[0] * 0.8, -5.6, e[2] * 0.8), e], 4), 0.014, 4, COPPER)
        m.lathe(SHELL, [(0.30, -0.26), (0.27, -0.08), (0.16, 0.06), (0.02, 0.10)], e, seg=14, color=BONE, crease=80)
        m.lathe("window_warm", [(0, -0.30), (0.17, -0.26), (0.25, -0.14)], e, seg=14, crease=80)
