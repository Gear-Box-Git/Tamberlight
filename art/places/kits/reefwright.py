"""Reefwright station kit: shells grown in chambers, rib halls, no straight lines, no bolts.

A station is one tube wound into a spiral around +Y. Each step of STEP degrees is the same shape,
GROW times smaller, so one shell piece makes the whole station:

    place.put("rf_shell_a", (0, -DEEP * GROW ** i, 0), STEP * i, scale=GROW ** i)

Pivots
  whorl pieces  rf_shell_*, rf_skin*, rf_floor*, rf_lip. Built at step 0 around the spiral's own axis.
                The walking floor is y=0 at every size. Always scale them by GROW ** i.
  rf_*          everything else is life size, stands on y=0 and faces +Z.
In the spiral, `spot(deg, x)` gives a floor point x metres outwards from the middle of the tube.
Reefwright things crack, they do not rust. Light follows the ribs, and is dim and cool; harbours are warm.
"""
import functools
import math

import numpy as np

from ..kit.mesh import I3, Mesh, _rgb, align_y, rx, ry, rz, smooth_path
from ..kit.place import Kit
from . import props
from .props import put
from .props_reefwright import (_boxed, BONE, BONE_DIM, CELLS, COPPER, DARK, INK, SHELL, UP, balance, bandages, blade, bottle, brain, case, coral, dish, fold, hose, label,
                               keys, loaves, lozenge, oval, oval_screen, pot, puck, reader, roll, scale_piece, spool, surf, thrift, tubes, valve, vine)
from .props_reefwright import wave as _wave

KIT = Kit("reefwright")


def piece(name=None, far=0.0, tol=0.0008):
    """KIT.piece for furniture, drawn thriftily."""
    def deco(fn):
        with thrift(tol):
            return KIT.piece(name, far)(fn)
    return deco


AMBER = "pane_amber"

R0 = 44.0          # middle of the tube at step 0, from the axis
WHORL = 2.5        # how much smaller one full turn is
K = 0.415          # tube radius over spiral radius. Neighbouring turns just touch, wall thickness included
STEP = 22.5
B = math.log(WHORL) / (2 * math.pi)
GROW = math.exp(-B * math.radians(STEP))
LIFT = 0.4         # tube centre above the floor, in tube radii
FLOOR_A = math.asin(-LIFT)     # angle around the tube where wall meets floor
FLOOR_W = math.cos(FLOOR_A)    # half floor width, in tube radii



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


# ---------------------------------------------------------------- whorl pieces
TH = math.radians(STEP)


def _outer(th, ph):
    """Outside radius of the shell in tube radii: three growth bands a step, each lapping the next."""
    s = th / TH * 3
    band = 1 - s % 1
    return 1.033 + 0.012 * band ** 2 + 0.004 * np.sin(ph * 26 + 2 * np.sin(th * 9)) + 0.007 * np.sin(ph * 5 + 1)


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
    """Leaf-shaped amber window: a glowing skin with dark veins in a pale rim. Lies on the tube; `rho` is a radius or rho(th, ph)."""
    a0, p0 = t * TH, math.radians(phd)
    lp, lt = 0.15 * size, 0.13 * size
    sg = -1 if inward else 1

    def on(q, w, up):
        """q, w in -1..1 along and across the leaf."""
        A, P = a0 + lt * q, p0 + lp * w
        k = float(rho(np.asarray(A, float), np.asarray(P, float))) if callable(rho) else rho
        return skin_at(A, P, k + sg * (up * 0.32 if inward else up))
    N = 33 if inward else 21
    e = np.linspace(0, 2 * math.pi, N)
    rim = np.array([on(math.cos(x), 0.62 * math.sin(x) * (1 - 0.22 * math.cos(x)), 0.012) for x in e])
    c = on(0, 0, 0.022)
    n = c - skin_at(a0, p0, 0.0)
    n *= sg / np.linalg.norm(n)
    m.add(AMBER if lit else "glass_dark", np.vstack([c, rim]), np.tile(n, (N + 1, 1)), np.zeros((N + 1, 2)),
          [(0, i, i + 1) for i in range(1, N)], 0.9)
    vine(m, SHELL, rim, (0.12 if inward else 0.22) * size ** 0.5, seg=6 if inward else 4, color=BONE, exact=True)
    if lit:
        vine(m, "rust", [on(q, 0.05 * math.sin(4 * q), 0.024) for q in np.linspace(-0.95, 0.95, 9)], 0.05 if inward else 0.09, 4 if inward else 3, 0.5, exact=True)
        for q in (-0.6, -0.25, 0.1, 0.45):
            for s in (-1, 1):
                w = 0.6 * math.sqrt(1 - (q + 0.2) ** 2)
                vine(m, "rust", [on(q, 0, 0.024), on(q + 0.1, s * w * 0.5, 0.02), on(q + 0.28, s * w * 0.88, 0.014)], 0.03 if inward else 0.055, 3, 0.5, exact=True)


def _ring_boxes(m, ph0, ph1, n, sub, skip=None, t=1.0):
    """Solid boxes along the wall between two angles. `skip(k)` leaves out row k."""
    for k in range(n):
        if skip and skip(k):
            continue
        parts = 2 * sub if n == ROWS and k in (0, n - 1) else sub       # finer where people walk along it
        for s in range(parts):
            a, b = TH * s / parts, TH * (s + 1) / parts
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
    u = TH / 3 * np.append((np.arange(3)[:, None] + [0, 0.32, 0.66, 0.985]).ravel(), 3)      # rows where the growth bands bend
    u[0] = -0.004
    v = np.linspace(-math.pi, math.pi, 73)
    if hole:
        u, v = np.linspace(-0.004, TH, 25), v
    surf(m, SHELL, lambda a, p: skin_at(a, p, _outer(a, p)), u, v, lambda a, p: skin_at(a, p, 0), color=_shell_color,
         keep=_hole_keep(hole, 1.5, 0.1))
    G = _outer(*np.meshgrid(u, v, indexing="ij"))

    def lies(a, p):
        """Radius of the shell as drawn, so that what is set into it touches it."""
        a, p = np.clip(np.asarray(a, float), u[0], u[-1]), (np.asarray(p, float) + math.pi) % (2 * math.pi) - math.pi
        i, j = np.clip(np.searchsorted(u, a) - 1, 0, len(u) - 2), np.clip(np.searchsorted(v, p) - 1, 0, len(v) - 2)
        f, h = (a - u[i]) / (u[i + 1] - u[i]), (p - v[j]) / (v[j + 1] - v[j])
        return (G[i, j] * (1 - f) + G[i + 1, j] * f) * (1 - h) + (G[i, j + 1] * (1 - f) + G[i + 1, j + 1] * f) * h
    g = np.random.default_rng(seed)
    ph = np.radians(np.linspace(-62, 150, 28))  # stops short of the turn inside
    fat = 0.034 * K * R0 * (0.75 + 0.35 * np.cos((ph - 0.77) * 0.7))
    vine(m, SHELL, skin_at(0.02 * _wave(ph * 2, seed), ph, 1.060 + 0.006 * _wave(ph * 3, seed + 1)), fat, 9, (0.80, 0.78, 0.72), exact=True)
    for q in range(0 if hole else 7):  # sinews from rib to rib
        p = math.radians(-55 + 31 * q + 10 * g.random())
        x = np.linspace(0, TH, 5)
        vine(m, "steel_dark" if q % 3 else "rust", skin_at(x, p + 0.03 * _wave(x * 9, q + seed), 1.066 - 0.006 * np.sin(x / TH * math.pi)), 0.10, 3, exact=True)
    if not hole:
        for t, d, s in PANES[panes]:
            pane(m, t, d, s, lies, lit=g.random() < 0.85)
    for _ in range(0 if hole else 26):  # small work lights
        t, q = g.random() * TH, math.radians(-60 + 205 * g.random())
        lens = skin_at(t, q, float(lies(t, q)) + 0.001)
        m.sphere("lamp_cool" if g.random() < 0.75 else "lamp_warm", 0.13, lens, 5, 3)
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
    ph = np.linspace(FLOOR_A - 0.05, math.pi - FLOOR_A + 0.05, 49)
    foot = lambda p: np.clip(np.abs(p - math.pi / 2) / (math.pi / 2 - FLOOR_A), 0, 1)
    wide = lambda p: 0.068 + 0.057 * foot(p) ** 5 + 0.008 * _wave(p * 3, 5)     # half width, radians along the spiral
    deep = lambda p: 0.085 + 0.08 * foot(p) ** 6 + 0.055 * np.exp(-((p - math.pi / 2) / 0.13) ** 2) + 0.008 * _wave(p * 4, 8)

    def at(p, w):
        return skin_at(w * wide(p), p, 1.03 - (deep(p) + 0.03) * (1 - np.abs(w) ** 2.6))

    def tone(p, w):
        shade = (0.78 + 0.22 * (1 - np.abs(w) ** 3)) * (0.9 + 0.1 * _wave(p * 11 + w * 3, 9)) * (1 - 0.25 * foot(p) ** 10)
        return np.clip(shade[..., None] * np.array(color), 0, 1)
    surf(m, mat, at, ph, np.sin(np.linspace(-1, 1, 9) * math.pi / 2), lambda p, w: skin_at(p * 0, p, 1.03), color=tone)
    for side in (0, 1):  # solid feet, close at the flare, wider apart above it
        for k in (0, 0.07, 0.18, 0.33, 0.50):
            p = FLOOR_A + k
            p = math.pi - p if side else p
            for part, share in ((0.5, 1.0), (0.75, 0.75), (0.93, 0.45)):  # the rib is round: deep in the middle, thin at its sides
                w, d = float(wide(p)) * part, (float(deep(p)) + 0.026) * share
                a, b = skin_at(0, p, 1.03), skin_at(0, p, 1.03 - d)
                x = (b - a) / np.linalg.norm(b - a)
                z = np.array([0, 0, 1.0])
                m.collide((np.linalg.norm(b - a), 0.17 * K * R0, 2 * w * abs(b[0])), (a + b) / 2, np.column_stack([x, np.cross(z, x), z]))
    q = ph[1:-1]  # along the vertices of the rib, so that it lies true on it
    for s in (-1, 1):  # light let into a groove on each flank, ending in a bone cup at either foot
        run = lambda p, k=math.sin(math.pi / 4): at(np.asarray(p, float), np.full(np.shape(p), s * k))
        path = run(q)
        n = np.cross(run(q + 1e-3) - run(q - 1e-3), run(q, 0.713) - run(q, 0.701))
        n /= np.linalg.norm(n, axis=1, keepdims=True)
        n *= np.sign((n * (skin_at(0 * q, q, 0.0) - path)).sum(1, keepdims=True))
        r = 0.0030 * K * R0
        path = path + n * r * 0.5
        vine(m, "steel_dark", path, r * 1.75, 4, 0.5, exact=True)
        vine(m, "screen_lit", path + n * r * 1.5, r, 4, exact=True)
        for e, d in ((0, 1), (-1, -1)):
            a, b = path[e], path[e + d]
            vine(m, mat, np.linspace(a - (b - a) * 0.8, a + (b - a) * 0.8, 5), r * np.array([2.0, 3.2, 3.6, 3.2, 2.2]), 9, 0.7 * np.array(color), exact=True)


def skin(m, kind="hall", hole=None):
    """Inside of one step with its rib. Kinds: hall (warm panes), pass (dark, cool lamps), harbour (lit cream)."""
    u, v = np.linspace(0, TH, 12), np.linspace(FLOOR_A - 0.12, math.pi - FLOOR_A + 0.12, 49)
    if hole:
        h, top = hole[1], math.asin(hole[2] / (K * R0) - LIFT)
        u = np.unique(np.concatenate([u, [TH / 2 - h, TH / 2 + h]]))
        v = np.unique(np.concatenate([v, [top if hole[0] == 0 else math.pi - top]]))
    back = lambda a, p: skin_at(a, p, 0)
    if kind == "harbour":
        u = TH / 4 * np.append((np.arange(4)[:, None] + [0, 0.25, 0.55, 0.96]).ravel(), 4)

        def rho(a, p):
            s = (a / TH * 4) % 1
            return 1.0 - 0.016 * (1 - s) ** 3 + 0.004 * _wave(p * 6 + a * 4, 6)

        def tone(a, p):
            s = (a / TH * 4) % 1
            return ((0.94 - 0.16 * (s > 0.86) + 0.06 * _wave(p * 8, 2)) * (0.80 + 0.2 * np.sin(np.clip(p, 0, math.pi))))[..., None] * np.array([1.0, 0.96, 0.86])
        surf(m, SHELL, rho_fn(rho), u, v, back, True, tone)
        ph = np.linspace(FLOOR_A - 0.05, math.pi - FLOOR_A + 0.05, 40)
        vine(m, SHELL, skin_at(0 * ph, ph, 1.0), 0.026 * K * R0 * (1 + 0.42 * np.abs(np.cos(ph)) ** 6), 14, (0.95, 0.9, 0.8))
        for side in (0, 1):  # solid feet
            for k in range(2):
                p = FLOOR_A + 0.05 + 0.10 * k
                q, w = skin_at(0, math.pi - p if side else p, 1.0), 0.036 * K * R0
                m.collide((2 * w, 1.95, 1.7 * w), q)
        for d in (52, 78, 104, 130):
            _lamp(m, 0.5, d, "lamp_warm", 0.7, rho)
        return m
    rho = lambda a, p: 1.0 + 0.008 * np.sin(p * 9 + 3 * np.sin(a * 12)) + 0.008 * np.sin(a / TH * math.pi)

    def tone(a, p):
        s = np.sin(a / TH * math.pi)
        return ((0.42 + 0.25 * s) * (0.9 + 0.14 * _wave(p * 13 + a * 5, 12)))[..., None] * np.array([0.92, 1.0, 1.0])
    surf(m, "blue_grey", rho_fn(rho), u, v, back, True, tone, keep=_hole_keep(hole))
    _rib(m, SHELL, (0.80, 0.83, 0.74))
    for d in (76, 104):
        _lamp(m, 0.34, d, "lamp_cool", 1.0, rho)
    if kind == "hall" and not hole:
        for t, d, s in ((0.55, 48, 0.8), (0.55, 132, 0.8)):
            pane(m, t, d, s, lambda a, p: rho(a, p) - 0.001, inward=True)
    return m


def rho_fn(rho):
    return lambda a, p: skin_at(a, p, rho(a, p))


def _lamp(m, t, d, mat, size, rho):
    """Uneven glowing lens in a bone rim, set in the roof whose radius is rho(th, ph)."""
    n = 25
    e = np.linspace(0, 2 * math.pi, n)
    k = 1 + 0.12 * _wave(e * 0 + np.minimum(e, 2 * math.pi - e) * 3, int(d))
    p0 = math.radians(d)
    on = lambda f, up: (lambda A, P: skin_at(A, P, rho(A, P) - up))(t * TH + 0.045 * size * k * f * np.cos(e), p0 + 0.085 * size * k * f * np.sin(e))
    c = skin_at(t * TH, p0, float(rho(np.array(t * TH), np.array(p0))) - 0.016)
    nrm = skin_at(t * TH, p0, 0) - c
    nrm = nrm / np.linalg.norm(nrm)
    g = np.vstack([[c], on(0.5, 0.0145), on(1.0, 0.007)])
    m.add(mat, g, np.tile(nrm, (2 * n + 1, 1)), np.zeros((2 * n + 1, 2)),
          [(0, i, i + 1) for i in range(1, n)] + [(i, i + n, i + n + 1) for i in range(1, n)] + [(i, i + n + 1, i + 1) for i in range(1, n)])
    vine(m, SHELL, on(1.0, 0.003), 0.012 * K * R0 * size, 5, BONE_DIM, exact=True)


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
    w = np.unique(np.concatenate([np.linspace(-1, 1, 17), [-0.985, -0.97, -0.955, -0.94, 0.94, 0.955, 0.97, 0.985]]))
    surf(m, mat, at, np.linspace(0, TH, 10), w, (0, -99, 0), color=tone, flat=(0, 2))
    if not pale:  # a path of shell scales laid flush down the middle, their round ends towards the mouth
        t = np.linspace(-math.pi / 2, math.pi / 2, 15)
        lay = lambda a, x: at(np.asarray(a, float), np.asarray(x, float)) + [0, 0.005, 0]
        for i in range(6):
            for j in range(-3, 4 if i % 2 else 5):
                x0, L = 0.18 * (j + (0.5 if i % 2 else 0)) - (0 if i % 2 else 0.09) + (0 if i % 2 else 0.0), TH / 6
                fade = 1.05 - 0.45 * abs(x0) / 0.63
                rim = lambda k: lay(TH * (i + 1) / 6 - k * L * np.cos(t), x0 + k * 0.09 * np.sin(t))
                a, b = rim(0.985), rim(0.93)
                q = np.arange(len(t) - 1)
                o = len(t)
                P = np.vstack([a, b])
                m.add(SHELL, P, np.tile([0, 1.0, 0], (len(P), 1)), P[:, [0, 2]], np.vstack([np.column_stack([q, q + 1, q + o + 1]), np.column_stack([q, q + o + 1, q + o])]), 0.72 * fade * np.array(BONE))
                if (i + 2 * j) % 3 == 0:
                    P = np.vstack([lay([TH * (i + 1) / 6 - 0.12 * L], [x0]), rim(0.80)])
                    m.add(SHELL, P, np.tile([0, 1.0, 0], (len(P), 1)), P[:, [0, 2]], [(0, k, k + 1) for k in range(1, o)], 0.55 * fade * np.array(BONE))
    for s in range(3):
        a, b = TH * s / 3, TH * (s + 1) / 3
        R, r = radius(math.degrees(a))
        half = FLOOR_W * r
        c = (skin_at(a, 0, 0) + skin_at(b, 0, 0)) / 2
        m.collide((2 * half + 1.8, 0.4, (R + half) * TH / 3 + 0.4), (c[0], -0.2, c[2]), ry(math.degrees((a + b) / 2)))
    return m


for _k in "abc":
    shell(KIT.add(f"rf_shell_{_k}", Mesh()), _k, seed=ord(_k))
skin(KIT.add("rf_skin", Mesh()))
skin(KIT.add("rf_skin_pass", Mesh()), "pass")
skin(KIT.add("rf_skin_harbour", Mesh(), 1500), "harbour")
floor(KIT.add("rf_floor", Mesh()))
floor(KIT.add("rf_floor_harbour", Mesh(), 1500), "concrete", True)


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
    vine(m, SHELL, rim, 0.75 + 0.18 * _wave(np.abs(v) * 7, 22), 16, (0.82, 0.80, 0.74), exact=True)
    for i in range(0, 72, 6):
        d = (rim[i] - skin_at(0, 0, 0)) / np.linalg.norm(rim[i] - skin_at(0, 0, 0))
        vine(m, SHELL, [rim[i] + d * 0.4, rim[i] + d * 1.05], [0.34, 0.16], 12, BONE)
        m.sphere("lamp_red" if i % 12 else "lamp_cool", 0.26, rim[i] + d * 1.15, 14, 7)
    for side in (0, 1):  # solid flanks of the mouth, and the rolled rim where it meets the floor
        p = math.asin(1.2 / (K * R0) - LIFT)
        p = math.pi - p if side else p
        g = [ins(np.array(t), np.array(p)) for t in (0.0, 0.35, 0.7, 1.0)]
        for a, b in zip(g, g[1:]):
            d = (b - a) * [1, 0, 1]
            z = d / np.linalg.norm(d)
            x = np.array([z[2], 0, -z[0]])
            x *= np.sign(x @ ((a + b) / 2 - skin_at(0, 0, 0)))
            m.collide((0.7, 2.8, np.linalg.norm(d) + 0.2), (a + b) / 2 * [1, 0, 1] + [0, 1.2, 0] + x * 0.3, np.column_stack([x, [0, 1, 0], np.cross(x, [0, 1, 0])]))
        q = rim[np.argmin(np.linalg.norm(rim - g[-1], axis=1))]
        m.collide((1.2, 2.8, 1.2), [q[0], 1.2, q[2]])
    # floor out to the kerb
    w = np.linspace(-1, 1, 17)

    def at(t, x):
        g = skin_at(-t * (0.09 + 0.06 * (1 - x ** 2)), np.where(x > 0, FLOOR_A, math.pi - FLOOR_A), np.abs(x) * 1.03)
        g[..., 1] = 0
        return g
    surf(m, "concrete", at, np.linspace(0, 1, 5), w, (0, -99, 0), color=(0.8, 0.79, 0.75), flat=(0, 2))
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
    for x0, x1 in zip(w[:-1], w[1:]):  # solid floor in strips as long as the floor is drawn there, so that it ends at the kerb
        X = np.array([R0 * math.exp(B * 0.1) * (1 + 1.03 * K * FLOOR_W * x) for x in (x0, x1)])
        far = (X * (0.09 + 0.06 * (1 - np.array([x0, x1]) ** 2))).mean()
        m.collide((np.ptp(X) + 0.05, 0.4, far + 1.5), (X.mean(), -0.2, far / 2 - 0.75))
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


def rays(r, w, h, seed):
    """(H, O): points round the doorway of a septum, and where the wall beyond each meets the tube."""
    H = _mouth(w, h, seed=seed)
    a = np.arctan2(H[:, 1], H[:, 0])
    c, s, yc = np.cos(a), np.sin(a), LIFT * r
    out = s * yc + np.sqrt((s * yc) ** 2 + (1.02 * r) ** 2 - yc ** 2)
    return H, np.column_stack([out * c, out * s])


def hollow(r, t, side, U, V):
    """How far along +Z a septum's face stands, U of the way from its doorway to the tube."""
    return side * t / 2 - 0.09 * r * np.sin(U * math.pi) * np.clip(U * 2, 0, 1) + 0.012 * r * np.sin(V * 0.9) * U * (1 - U)


def septum(m, r, w=2.4, h=2.7, t=0.5, seed=1):
    """Wall across the tube at tube radius r, with a doorway. Middle of the floor at the origin, facing +Z."""
    yc = LIFT * r
    H, O = rays(r, w, h, seed)
    for sg in (1, -1):
        def at(U, V):
            k = V.astype(int)
            q = H[k] * (1 - U[..., None]) + O[k] * U[..., None]
            return np.concatenate([q, hollow(r, t, sg, U, V)[..., None]], -1)

        def tone(U, V):
            v = 0.62 + 0.30 * (1 - U) ** 2 + 0.05 * _wave(V * 1.3 + U * 8, 4)
            return np.clip(v, 0, 1)[..., None] * np.array([0.92, 1.0, 1.0])
        surf(m, "blue_grey", at, np.linspace(0, 1, 19) ** 1.4, np.arange(33), (0, yc, -sg * 9 * r), color=tone)
    rim = np.column_stack([H, np.zeros(33)])
    rim[0, 1] = rim[-1, 1] = -0.1
    vine(m, SHELL, rim, t * (0.62 + 0.12 * _wave(np.arange(33) * 0.5, 6)), 22, BONE, exact=True)
    for k in range(2, 32, 4):  # ridges fanning out from the doorway
        u = np.linspace(0.0, 0.99, 11)  # from inside the door's rim, so that no end shows
        root = np.where(u == 0, 0.45, 1.0)
        z = t / 2 - 0.09 * r * np.sin(u * math.pi) * np.clip(u * 2, 0, 1) + 0.012 * r * math.sin(k * 0.9) * u * (1 - u)
        for sg in (1, -1):
            q = np.column_stack([np.outer(1 - u, H[k]) + np.outer(u, O[k]), (z if sg > 0 else z - t) * root])
            vine(m, SHELL, q, 0.012 * r * (0.7 + 1.6 * u ** 3) * root, 8, BONE_DIM, exact=True)
    for sg in (1, -1):  # a thread of light let into the door rim, down to the floor on both sides
        k = 1 + 0.40 * t / np.array([w / 2, h])
        line = np.column_stack([H * k, np.full(33, sg * t * 0.52)])
        line[0, 1] = line[-1, 1] = 0.02
        vine(m, "steel_dark", line, 0.030, 8, 0.5, exact=True)
        vine(m, "screen_lit", line + [0, 0, sg * 0.018], 0.016, 7, exact=True)
    b, top, half = w / 2, r * (1 + LIFT), FLOOR_W * r + 0.6
    for s in (-1, 1):  # the swollen rim of the doorway
        m.collide((0.42 * t / 0.4, h * 0.7, t * 1.5), (s * (b + 0.12), h * 0.35, 0))
    for s in (-1, 1):
        if top > 3.4:
            m.collide((half + r * 0.09 - b, top - 3.4, t), (s * (half + r * 0.09 + b) / 2, (top + 3.4) / 2, 0))
        n = max(4, round((half - b) / 0.8))  # the wall is dished towards -Z; so are its boxes, up to head height
        for k in range(n):
            x0, x1 = b + (half - b) * k / n, b + (half - b) * (k + 1) / n
            u = np.clip((np.linspace(x0, x1, 5) - b) / max(0.1, (FLOOR_W * r - b)), 0, 1)
            z = -0.09 * r * np.sin(u * math.pi) * np.clip(u * 2, 0, 1)
            m.collide((x1 - x0 + 0.02 + (r * 0.09 if k == n - 1 else 0), min(3.4, top), t + np.ptp(z) * 0.5), (s * ((x0 + x1) / 2 + (r * 0.045 if k == n - 1 else 0)), min(3.4, top) / 2, z.mean()))
    m.collide((w, top - h, t), (0, (top + h) / 2, 0))
    return m


PORT = 1.58        # middle of a door's porthole over the floor


def leaf(m, w=2.4, h=2.7, seed=1):
    """Door for a septum: a ridged scallop with a copper pull. It hangs from rail() and rolls sideways. Its copper edge
    lies well behind the wall all round, so that no strip of it shows beside the doorway."""
    H = _mouth(w + 0.45, h + 0.25, n=65, seed=seed)
    skin = lambda sg, U, V: np.concatenate([H[np.asarray(V).astype(int)] * 0.985 * np.asarray(U, float)[..., None],
                                            (sg * (0.05 + 0.05 * (1 - U ** 3) + 0.018 * np.clip(U * 1.6 - 0.3, 0, 1) * np.cos(V * math.pi / 4)))[..., None]], -1)
    v = np.arange(65)
    for sg in (1, -1):
        surf(m, SHELL, lambda U, V: skin(sg, U, V), np.append(np.linspace(0, 0.94, 10), 1), v, (0, h / 2, -sg * 50),
             color=lambda U, V: (0.66 + 0.24 * U + 0.10 * np.cos(V * math.pi / 4) - 0.07 * (np.sin(U * 34) > 0.8) - 0.2 * (U > 0.95))[..., None] * np.array([0.98, 0.95, 0.86]))
        c = np.array([0, 1.05, sg * 0.098])  # dished pull with a bar across it
        q = rx(90 * sg)
        m.lathe("steel_satin", [(0.155, -0.03), (0.155, 0.018), (0.145, 0.026), (0.128, 0.026), (0.12, 0.018), (0.09, 0.004), (0, 0.0)], c, q, 40, COPPER, crease=60)
        vine(m, "steel_satin", [c + [0, -0.125, sg * 0.015], c + [0, -0.09, sg * 0.045], c + [0, 0, sg * 0.055], c + [0, 0.09, sg * 0.045], c + [0, 0.125, sg * 0.015]], 0.014, 12, COPPER)
        m.box("rubber", (w + 0.38, 0.05, 0.012), (0, 0.027, sg * 0.062), bevel=0.003)
        eye = np.array([0, PORT, sg * 0.100])  # a porthole at the height of the eyes: who stands close still sees a door
        m.lathe("steel_satin", [(0.205, -0.045), (0.205, 0.012), (0.19, 0.026), (0.155, 0.026), (0.142, 0.014), (0.142, 0.0)], eye, q, 40, COPPER, crease=60)
        m.lathe("glass_dark", [(0.143, 0.003), (0.09, 0.012), (0, 0.016)], eye, q, 32)
        for k in range(8):
            d = np.array([math.cos(k * math.pi / 4 + 0.39), math.sin(k * math.pi / 4 + 0.39), 0])
            m.lathe("steel_satin", [(0.011, 0.020), (0.010, 0.032), (0, 0.034)], eye + d * 0.173, q, 8, BONE_DIM)
    e = np.column_stack([H, np.zeros(65)])
    vine(m, "steel_satin", e, 0.062, 12, COPPER, exact=True)
    m.box("steel_satin", (w + 0.4, 0.02, 0.11), (0, 0.012, 0), bevel=0.004, color=COPPER)
    for x in (-w * 0.28, w * 0.28):  # hangers up to the rail
        y = float(np.interp(-abs(x), np.sort(H[:33, 0] * -1), H[:33, 1][np.argsort(H[:33, 0] * -1)]))
        vine(m, "steel_satin", [(x, y - 0.08, 0), (x, y + 0.04, 0), (x, h + 0.43, 0)], [0.035, 0.028, 0.024], 12, COPPER)
        m.lathe("steel_dark", [(0, -0.03), (0.06, -0.03), (0.06, -0.012), (0.045, -0.008), (0.045, 0.008), (0.06, 0.012), (0.06, 0.03), (0, 0.03)], (x, h + 0.485, 0), rx(90), 24)
    m.collide((w + 0.4, h + 0.1, 0.16), (0, h / 2, 0))
    return m


def rail(m, w, h, wall=0.36, out=1.0, hang=None):
    """What a leaf() hangs from: a copper rail under a grown beam, over the doorway and on to +X as far as the leaf's
    hangers travel, held off the wall by brackets, with a runner in the floor. `wall` is how far behind it the wall is,
    a number or wall(x); `out` = -1 puts the wall on the +Z side. `hang(x)` is the height of a roof to hang it from where
    there is no wall behind it, or None where there is."""
    x0, x1, y = -w / 2 - 0.1, 1.28 * w + 0.72, h + 0.44
    vine(m, "steel_satin", [(x0, y, 0), ((x0 + x1) / 2, y, 0), (x1, y, 0)], 0.024, 12, COPPER)
    n = max(3, round((x1 - x0) / 1.1) + 1)
    X = np.linspace(x0 + 0.05, x1 - 0.05, n)
    fat = 0.03 + 0.017 * w
    beam = np.linspace(x0 - 0.04, x1 + 0.04, 3 * n)
    vine(m, SHELL, np.column_stack([beam, y + 0.02 + 0.012 * np.cos((beam - X[0]) / (X[1] - X[0]) * 2 * math.pi), 0 * beam - out * (0.06 + fat)]),
         fat + 0.012 * np.cos((beam - X[0]) / (X[1] - X[0]) * 2 * math.pi), 10, BONE, exact=True)
    for x in beam[[0, -1]]:
        m.sphere(SHELL, fat * 1.45, (x, y + 0.02, -out * (0.06 + fat)), 12, 8, color=BONE)
    for x in X:
        d = wall(x) if callable(wall) else wall
        top = hang(x) if hang else None
        if top is None:
            vine(m, SHELL, [(x, y + 0.02, -out * 0.08), (x, y + 0.01, -out * d * 0.6), (x, y - 0.03, -out * d), (x, y - 0.08, -out * (d + 0.10))], [0.05, 0.05, 0.075, 0.12], 12, BONE)
        else:
            vine(m, SHELL, [(x, y, -out * 0.095), (x, (y + top) / 2, -out * 0.11), (x, max(top, y + 0.05) + 0.12, -out * 0.13)], [0.05, 0.05, 0.10], 12, BONE)
        vine(m, SHELL, [(x, y + 0.05, -out * 0.09), (x, y + 0.085, -out * 0.03), (x, y + 0.02, 0)], [0.03, 0.026, 0.03], 9, BONE)
    for x in (x0, x1):
        m.lathe("rubber", [(0, -0.02), (0.05, -0.02), (0.055, 0), (0.05, 0.02), (0, 0.02)], (x, y, 0), rz(90), 18)
    for z in (-0.075, 0.075):
        m.box("steel_satin", (x1 - x0, 0.006, 0.012), ((x0 + x1) / 2, 0.003, z), bevel=0.001, color=COPPER)
    return m


def jamb(m, w, h, seed, z0, z1):
    """Bone lip and rubber seal round a doorway, from the wall at z0 to a leaf() whose face is at z1, so that nobody sees past the door's edge."""
    H = _mouth(w + 0.16, h + 0.08, seed=seed)
    H[0, 1] = H[-1, 1] = 0.0
    s = 1 if z1 > z0 else -1
    surf(m, SHELL, lambda U, V: np.concatenate([H[V.astype(int)] * (1 + 0.03 * U[..., None]), (z0 + (z1 - z0) * U - s * 0.045 * U)[..., None]], -1), np.linspace(0, 1, 2), np.arange(33), (0, h / 2, 0), True, color=BONE)
    surf(m, SHELL, lambda U, V: np.concatenate([H[V.astype(int)] * (1.03 + 0.06 * (1 - U[..., None])), (z0 + (z1 - z0) * U - s * 0.045 * U)[..., None]], -1), np.linspace(0, 1, 2), np.arange(33), (0, h / 2, 0), color=BONE_DIM)
    vine(m, "rubber", np.column_stack([H * 1.03, np.full(33, z1 - s * 0.045)]), 0.024, 8, exact=True)
    return m


# ---------------------------------------------------------------- furniture
@piece(far=60, tol=0.0015)
def rf_stool(m):
    """Stool that rises out of the floor, with a cushion."""
    m.lathe("teal", [(0.325, 0), (0.29, 0.012), (0.235, 0.05), (0.205, 0.13), (0.197, 0.23), (0.205, 0.33), (0.225, 0.385)], seg=28, color=0.8, crease=80)
    for i in range(9):  # growth ribs
        a = 2 * math.pi * i / 9
        r, y = np.array([0.314, 0.281, 0.245, 0.219, 0.206, 0.199, 0.204, 0.224]), np.array([0.0, 0.017, 0.045, 0.085, 0.13, 0.23, 0.32, 0.39])
        vine(m, SHELL, np.column_stack([r * math.cos(a), y, r * math.sin(a)]), [0.02, 0.016, 0.013, 0.010, 0.009, 0.009, 0.010, 0.014], 4, BONE_DIM, exact=True)
    m.lathe(SHELL, [(0.215, 0.372), (0.243, 0.378), (0.256, 0.395), (0.252, 0.412), (0.236, 0.418), (0.0, 0.418)], seg=28, color=BONE, crease=60)
    m.lathe("cloth", [(0.226, 0.417), (0.236, 0.424), (0.239, 0.44), (0.231, 0.455), (0.2, 0.466), (0.12, 0.470), (0.03, 0.462), (0, 0.458)], seg=28, color="#3F5B63", crease=80)
    a = np.linspace(0, 2 * math.pi, 29)
    vine(m, "cloth", np.column_stack([0.2375 * np.cos(a), 0 * a + 0.4425, 0.2375 * np.sin(a)]), 0.0042, 4, "#22353B", exact=True)
    m.lathe("steel_satin", [(0.016, 0.459), (0.012, 0.464), (0, 0.466)], seg=16, color=COPPER, crease=80)
    m.collide((0.5, 0.46, 0.5), (0, 0.23, 0))


def table(m, kind="tea"):
    """Round table on a fluted stem, laid for something."""
    def stem(V, A):
        r = np.interp(V, [0, 0.03, 0.12, 0.3, 0.45, 0.58, 0.66, 0.715], [0.37, 0.35, 0.19, 0.115, 0.11, 0.17, 0.30, 0.44])
        k = r * (1 + 0.075 * np.cos(9 * A) * np.clip(1 - (V / 0.72) ** 6, 0, 1))
        return np.stack([k * np.cos(A), V, k * np.sin(A)], -1)
    V = np.array([0, .015, .03, .055, .085, .12, .17, .23, .3, .38, .45, .52, .58, .63, .67, .70, .718])
    surf(m, SHELL, stem, V, np.linspace(0, 2 * math.pi, 73), lambda v, a: np.stack([0 * v, v, 0 * v], -1),
         color=lambda v, a: (0.86 + 0.14 * np.cos(9 * a))[..., None] * np.array(BONE))
    m.lathe(SHELL, [(0.40, 0.712), (0.60, 0.722), (0.645, 0.733), (0.66, 0.747), (0.65, 0.761), (0.62, 0.768), (0.57, 0.764), (0, 0.764)], seg=56, color=BONE, crease=60)
    m.lathe("steel_satin", [(0.572, 0.7638), (0.571, 0.7668), (0.563, 0.7668), (0.562, 0.7638)], seg=56, color=COPPER)  # inlaid ring
    y = 0.764
    if kind == "tea":
        props.kettle(m, (0.02, y, -0.06), 35, "#5E7F80")
        for a, c in ((20, "#C9C2B4"), (145, "#A9794E"), (265, "#7E9A94")):
            props.mug(m, (0.36 * math.sin(math.radians(a)), y, 0.36 * math.cos(math.radians(a))), a + 60, c)
        dish(m, (-0.2, y, 0.02), 0, 0.075, "#C9B79A", "#D9CDB2")
    elif kind == "meal":
        props.bowl_of_fruit(m, (0, y, 0), 20)
        for a in (30, 150, 270):
            q = np.array([math.sin(math.radians(a)), 0, math.cos(math.radians(a))])
            props.plate(m, q * 0.40 + [0, y, 0], a, "#CFC8BA")
            dish(m, q * 0.40 + [0, y + 0.009, 0], a, 0.062, "#9DB0A8", "#8A5A34" if a != 150 else None)
            s = np.array([q[2], 0, -q[0]])
            spoon(m, q * 0.42 + s * 0.15 + [0, y, 0], a)
        props.mug(m, (0.2, y, 0.24), 100, "#A9794E")
    else:  # stones: a game with a shell board, and a cup of tea
        puck(m, "timber_dark", oval(0.36, 0.36, 3, n=48), lozenge(0.018, 0.005), (0, y, 0))
        g = np.random.default_rng(3)
        for i in range(5):
            for j in range(5):
                x, z = (i - 2) * 0.062, (j - 2) * 0.062
                m.lathe("enamel", [(0.021, 0.0181), (0.018, 0.0184), (0, 0.0184)], (x, y, z), seg=16, color="#2B1D14")
                if g.random() < 0.5:
                    m.lathe("enamel", [(0.015, 0.0184), (0.019, 0.024), (0.013, 0.031), (0, 0.033)], (x, y, z), seg=16, color="#D9CDB2" if g.random() < 0.5 else "#7E2E22", crease=80)
        props.mug(m, (0.34, y, 0.18), 40, "#7E9A94")
        props.mug(m, (-0.30, y, -0.28), 200)
        dish(m, (-0.36, y, 0.16), 0, 0.07, "#C9B79A", "#8E5A3C")
    m.collide((1.1, 0.77, 1.1), (0, 0.385, 0))
    return m


@put
def spoon(m, l=0.17):
    """A flat copper spoon, handle to +Z."""
    vine(m, "steel_satin", [(0, 0.004, -0.02), (0, 0.007, l * 0.3), (0, 0.004, l * 0.62)], [0.0035, 0.0028, 0.0045], 8, COPPER)
    f = lambda U, V: np.stack([0.018 * U * np.cos(V), 0.003 + 0.006 * U ** 2, -0.04 + 0.027 * U * np.sin(V)], -1)
    for s in (False, True):
        surf(m, "steel_satin", f, np.linspace(0, 1, 5), np.linspace(0, 2 * math.pi, 21), (0, 1, 0), s, COPPER)


with thrift(0.001):
    table(KIT.add("rf_table", Mesh(), 90))
with thrift(0.001):
    table(KIT.add("rf_table_meal", Mesh(), 90), "meal")
with thrift(0.001):
    table(KIT.add("rf_table_game", Mesh(), 90), "game")


def screen(m, page):
    """Oval screen on a grown stem, with keys on a small lip. Its use point is about 0.8 m in front."""
    oval_screen(m, (0, 1.42, 0.02), 0.32, 0.41, rx(-6), page)
    vine(m, SHELL, [(0.02, -0.02, -0.19), (0.03, 0.10, -0.18), (0.05, 0.45, -0.17), (0.03, 0.85, -0.13), (0, 1.15, -0.09), (0, 1.38, -0.075)],
         [0.24, 0.13, 0.085, 0.07, 0.062, 0.05], 16, BONE)
    for s in (-1, 1):  # roots
        vine(m, SHELL, [(0.03, 0.22, -0.17), (s * 0.12, 0.05, -0.08), (s * 0.24, -0.01, 0.02)], [0.05, 0.045, 0.02], 10, BONE)
    vine(m, SHELL, [(0.02, 0.80, -0.13), (0, 0.90, -0.02), (0, 0.955, 0.10)], [0.05, 0.045, 0.05], 12, BONE)
    q, at = rx(14), np.array([0, 0.965, 0.13])
    puck(m, SHELL, oval(0.36, 0.2, 3, n=48), [(0.05, -0.03), (0.01, -0.012), (0, 0), (0.004, 0.008), (0.012, 0.01)], at, q, BONE)
    m.merge(keys(Mesh(), (0, 0, 0), 0, 7, 3), at + q @ [0, 0.004, 0], q)
    m.collide((0.42, 1.8, 0.42), (0.02, 0.9, -0.06))
    return m


for _n in ("jobs", "contracts", "ship", "fuel", "clinic", "help"):
    with thrift(0.001):
        screen(KIT.add("rf_screen" if _n == "jobs" else f"rf_screen_{_n}", Mesh(), 90), f"reefwright_{_n}")


def counter(m, w=3.0, bend=0.35, theme="food", worktop=(), solid=True):
    """Bowed counter: ribs on the front, open shelves with stock on the keeper's side. `worktop`: holes in the top."""
    n = 72
    puck(m, "steel_dark", oval(w - 0.42, 0.34, 5, bend, n), [(0, 0), (0, 0.09)], color=0.7, top=False, bottom=False)
    puck(m, SHELL, oval(w - 0.42, 0.40, 5, bend, n), lozenge(0.03, 0.008, 0.085), color=BONE_DIM)
    puck(m, SHELL, oval(w - 0.42, 0.38, 5, bend, n), lozenge(0.024, 0.006, 0.50), color=BONE_DIM)
    x = np.sin(np.linspace(-1, 1, 45) * math.pi / 2)
    edge = lambda k, s, t: np.column_stack([x * (w - 0.25 - t) / 2, bend * (1 - x ** 2) + s * (0.21 - t / 2) * np.clip(1 - np.abs(x) ** 5, 0, 1) ** 0.5])
    front, back = edge(0, 1, 0.0), edge(0, 1, 0.05)
    c = np.array([[-1, 0], [1, 0]]) * (w - 0.25) / 2
    ends = lambda s: np.array([[s * (w - 0.25) / 2, -0.17], [s * (w - 0.25) / 2 - s * 0.03, -0.19], [s * ((w - 0.25) / 2 - 0.03), 0.0]])
    path = np.vstack([ends(-1)[:2], front[1:-1], ends(1)[:2][::-1], ends(1)[2:], back[2:-2][::-1], ends(-1)[2:]])
    m.prism("teal", path, 0.845, (0, 0.10, 0), color=0.8)
    puck(m, "teal", np.array([[-0.012, bend + 0.17], [0.012, bend + 0.17], [0.012, bend - 0.17], [-0.012, bend - 0.17]]), [(0, 0.11), (0, 0.945)], color=0.8, top=False, bottom=False)
    puck(m, SHELL, oval(w, 0.66, 5, bend, n), [(0.09, 0.94), (0.02, 0.945), (0.002, 0.957), (0, 0.968), (0.004, 0.986), (0.014, 0.996), (0.03, 1.0)], color=BONE, holes=worktop)
    for i in range(11):  # ribs up the front
        q = -0.90 + 0.18 * i
        z, X = bend * (1 - q * q) + 0.21 * math.sqrt(1 - abs(q) ** 5), q * (w - 0.25) / 2
        rib = smooth_path([(X, 0.0, z + 0.075, 0.05), (X, 0.10, z + 0.028, 0.036), (X, 0.45, z + 0.008, 0.028), (X, 0.8, z + 0.018, 0.03), (X, 0.955, z + 0.07, 0.045)], 2)
        vine(m, SHELL, rib[:, :3], rib[:, 3], 8, BONE_DIM, exact=True)
    g = np.random.default_rng(len(theme))
    for row, y in enumerate((0.115, 0.524)):  # stock under the counter, seen from behind
        for i, q in enumerate(np.linspace(-0.76, 0.76, 6)):
            at, a = (q * (w - 0.3) / 2, y, bend * (1 - q * q) - 0.02), 180 + math.degrees(math.atan(4 * bend * q / (w - 0.25)))
            k = (i + 3 * row + len(theme)) % 6
            if k in (0, 3):
                props.tote(m, at, a, (0.30, 0.22 + 0.04 * (k == 3), 0.26), ("#2F5A5C", "#7E5A3A")[k // 3], label(theme, i + row))
            elif k in (1, 4):
                props.carton(m, at, a, (0.28 + 0.04 * (k == 4), 0.2 + 0.05 * (k == 1), 0.22), label=label(theme, i + row), seed=i)
            elif k == 2:
                fold(m, at, a, 5, 0.32, 0.24, seed=i + row)
            else:
                case(m, at, a, 0.3, 0.13, 0.24, "#8E5A3C")
    if solid:
        m.collide((w, 1.0, 0.62 + bend * 0.6), (0, 0.5, bend * 0.6))
    return m


def _on(w, bend, x, back=0.0):
    """Place on a counter's top, x metres along it."""
    return np.array([x, 1.0, bend * (1 - (2 * x / w) ** 2) - back])


def kitchen(m):
    """Counter fitted out as a galley: basin, hob and what gets used on them."""
    w, b = 3.0, 0.35
    c = _on(w, b, 0.62) + [0, 0, 0.0]
    e = np.linspace(0, 2 * math.pi, 40, endpoint=False)
    s = lambda q: np.sign(q) * np.abs(q) ** 0.4
    hole = np.column_stack([0.23 * s(np.cos(e)), 0.165 * s(np.sin(e))])
    counter(m, w, b, "food", [hole + c[[0, 2]]])
    m.merge(props.sink(Mesh(), (0, 0, 0), 0, 0.46, 0.33, 0.19), c)
    props.tap(m, c + [0.0, 0, -0.215], 0)
    props.hob(m, _on(w, b, -0.45), 0, 0.56, 0.42)
    props.kettle(m, _on(w, b, -0.60) + [0, 0.008, 0.09], 160, "#8A5238")
    lidded_pot(m, _on(w, b, -0.32) + [0, 0.008, -0.08], 20)
    for i, x in enumerate((-1.18, -1.05)):
        props.mug(m, _on(w, b, x, 0.02 * i), 40 * i, ("#7E9A94", "#C9C2B4")[i])
    puck(m, "timber_pale", oval(0.34, 0.24, 5, n=36), lozenge(0.018, 0.005), _on(w, b, 0.12), ry(8))
    loaves(m, _on(w, b, 0.12) + [0, 0.012, 0], 8, 3, 1, scale=0.8)
    for i, (n, z) in enumerate((("SALT", "#5E7F80"), ("TEA", "#A9794E"))):
        props.jar(m, _on(w, b, 1.12 + 0.13 * i, 0.03), -15, n, glass=False, glaze=z)
    props.rag(m, _on(w, b, 0.98, -0.14), 30, "#7E9A94", scale=0.7)
    return m


@put
def lidded_pot(m, r=0.1, h=0.12, color="#2F5A5C"):
    """Stew pot with two ears and a lid."""
    m.lathe("enamel", [(0, 0), (r * 0.92, 0), (r, 0.01), (r, h - 0.004), (r * 1.04, h), (r * 0.98, h)], seg=36, color=color)
    m.lathe("enamel", [(r * 1.03, h), (r * 1.03, h + 0.006), (r * 0.8, h + 0.02), (r * 0.3, h + 0.03), (0, h + 0.031)], seg=36, color=color, crease=60)
    m.lathe("steel_satin", [(0.007, h + 0.03), (0.007, h + 0.04), (0.018, h + 0.046), (0.016, h + 0.056), (0, h + 0.058)], seg=18, color=COPPER, crease=60)
    for s in (-1, 1):
        vine(m, "enamel", [(s * r * 0.98, h * 0.78, -0.03), (s * (r + 0.032), h * 0.8, -0.018), (s * (r + 0.032), h * 0.8, 0.018), (s * r * 0.98, h * 0.78, 0.03)], 0.006, 8, color)


with thrift(0.0013):
    kitchen(KIT.add("rf_counter", Mesh(), 110))


def clinic_counter(m):
    """Clinic desk: scales, dressings and a screen the nurse can turn."""
    w, b = 3.0, 0.35
    counter(m, w, b, "clinic")
    reader(m, _on(w, b, 0.35, 0.05), 180, "reefwright_clinic")
    keys(m, _on(w, b, 0.35, 0.20), 180, scale=0.9)
    props.clipboard(m, _on(w, b, 0.0, -0.05), 12, "reef_intake")
    balance(m, _on(w, b, -0.55), 5)
    bandages(m, _on(w, b, -0.95), 10)
    for i, (h, c) in enumerate(((0.2, "#6E4A2C"), (0.17, "#46606E"), (0.19, "#DDE3DD"))):
        bottle(m, _on(w, b, 0.82 + 0.1 * i, 0.03 * (i % 2)), 0, c, h)
    case(m, _on(w, b, -1.18, 0.02), 14, 0.26, 0.09, 0.18, "#7E2E22", True)
    return m


with thrift(0.0013):
    clinic_counter(KIT.add("rf_counter_clinic", Mesh(), 110))


def _wares(m, kind, w, b):
    at = lambda x, back=0.0: _on(w, b, x, back)
    reader(m, at(1.15, 0.02), 8)
    if kind == "tea":
        props.kettle(m, at(-1.2, 0.02), -30, "#8A5238")
        lidded_pot(m, at(-0.88), 0, 0.11, 0.13, "#7E2E22")
        for i in range(5):
            props.mug(m, at(-0.52 + 0.105 * i, -0.06 + 0.1 * (i % 2)), 70 * i, ("#7E9A94", "#C9C2B4", "#A9794E")[i % 3])
        loaves(m, at(0.22), 5, 4, 2)
        for i, n in enumerate(("TEA", "MINT", "DULSE")):
            props.jar(m, at(0.52 + 0.125 * i, 0.09), 0, n, glass=False, glaze=("#A9794E", "#5E7F80", "#5F6E3A")[i])
        dish(m, at(0.62, -0.10), 0, 0.09, "#C9B79A", "#7E5A34")
    elif kind == "outfit":
        fold(m, at(-1.2), 8, 5, 0.30, 0.23, seed=1)
        fold(m, at(-0.82), -5, 4, 0.30, 0.23, ("#C9C0AF", "#46606E", "#A5452E"), seed=2)
        m.merge(_helmet(), *_seat(_helmet(), at(-0.36), 20))
        m.merge(_boots(), at(0.06), ry(200))
        roll(m, at(0.52), 12, 0.36, 0.065, "#8E5A3C")
        roll(m, at(0.52) + [0, 0.12, -0.02], 6, 0.33, 0.055, "#5F7A6A")
        spool(m, at(0.86, 0.05), 0, "#C9A36A", 0.032, 0.065)
        spool(m, at(0.93, -0.05), 0, "#46606E", 0.032, 0.065)
    elif kind == "parts":
        valve(m, at(-1.25), 20, scale=1.3)
        props.armature(m, at(-0.9, 0.01), 12, scale=1.1)
        hose(m, at(-0.48), 0, 0.14, 4, 0.012)
        scale_piece(m, at(-0.05), 15, 0.30, 0.34, False)
        props.tin(m, at(0.26, 0.06), 10, "#5E7F80", "GLAZE")
        props.tin(m, at(0.39, 0.02), -14, "#B0713F", "SEAL")
        case(m, at(0.72), -6, 0.32, 0.1, 0.22, "#7A5C43")
        props.spanner(m, at(0.72) + [0, 0.1, 0.03], 10, 0.24)
        props.spanner(m, at(0.72) + [0, 0.1, -0.03], 14, 0.19)
    elif kind == "trade":
        balance(m, at(-1.1), 0, scale=1.25)
        for i, (c, f) in enumerate((("#C9B79A", "#8E5A3C"), ("#9DB0A8", "#D9CDB2"), ("#C9B79A", "#46606E"), ("#9DB0A8", "#A5452E"))):
            dish(m, at(-0.66 + 0.21 * i, 0.06 * (-1) ** i), 0, 0.085, c, f)
        props.clipboard(m, at(0.36, -0.02), -10, "reef_goods")
        case(m, at(0.76, 0.04), 6, 0.3, 0.14, 0.22, "#5A3A28")
        for i in range(4):  # samples of ore
            m.sphere("rock", 0.028 + 0.006 * (i % 2), at(0.64 + 0.075 * i, -0.17) + [0, 0.02, 0], 7, 5, 0.8, ("#8E5A3C", "#5E6A70", "#B08A4A")[i % 3])
    else:
        props.laptop(m, at(-1.15, 0.02), 170)
        case(m, at(-0.72), 10, 0.28, 0.09, 0.2, "#7E2E22", True)
        for i, n in enumerate(("SALT", "RICE")):
            props.jar(m, at(-0.42 + 0.125 * i, 0.04), 0, n, glass=False, glaze=("#5E7F80", "#A9794E")[i])
        for i in range(3):
            bottle(m, at(-0.08 + 0.09 * i, 0.05 * (i % 2)), 0, ("#2F5A5C", "#6E4A2C", "#5F6E3A")[i])
        fold(m, at(0.42), 5, 4, 0.27, 0.21, seed=3)
        props.toolbox(m, at(0.82), -10, "#8A5238", scale=0.8)


@functools.lru_cache(None)
def _helmet(cell=0.012):
    """The maker's helmet, its corners drawn together to a net of `cell` metres: it is only ever seen on a counter."""
    from ..kit.borrow import gear
    m = Mesh()
    for mat, ps in gear("armour/reefwright_light_helmet", ("head",)).parts.items():
        for p, n, uv, c, idx in ps:
            key = np.column_stack([np.round(p / cell), np.round(n * 0.8)]).astype(int)
            _, first, to = np.unique(key, axis=0, return_index=True, return_inverse=True)
            to = to.reshape(-1)
            k = np.bincount(to)[:, None]
            mean = lambda x: np.column_stack([np.bincount(to, x[:, i]) for i in range(x.shape[1])]) / k
            t = to[idx]
            t = t[(t[:, 0] != t[:, 1]) & (t[:, 1] != t[:, 2]) & (t[:, 2] != t[:, 0])]
            nn = mean(np.asarray(n, float))
            m.add(mat, mean(np.asarray(p, float)), nn / np.maximum(np.linalg.norm(nn, axis=1, keepdims=True), 1e-9), uv[first], np.unique(t, axis=0), np.asarray(c)[first])
    return m


@functools.lru_cache(None)
def _boots():
    from ..kit.borrow import boots
    return boots(1)


def _seat(mesh, at, yaw):
    """Where to put a borrowed model so that its lowest point stands at `at`."""
    lo, hi = mesh.bounds()
    r = ry(yaw)
    return np.asarray(at, float) - r @ np.array([(lo[0] + hi[0]) / 2, lo[1], (lo[2] + hi[2]) / 2]), r


STALLS = {"": ("shop", "SHOP", "home"), "_outfit": ("outfit", "CLOTHES", "cloth"), "_tea": ("tea", "TEA AND FOOD", "food"),
          "_trade": ("trade", "TRADE", "parts"), "_parts": ("parts", "PARTS", "parts")}


def stall(m, kind, sign, theme):
    """Counter under a fan of copper skin on bone fingers. The keeper stands behind it."""
    counter(m, 3.4, 0.5, theme)
    _wares(m, kind, 3.4, 0.5)
    root, n = np.array([0, 0.0, -1.5]), 9
    T = []
    for i in range(n):
        a = math.radians(-64 + 128 * i / (n - 1))
        tip = np.array([2.5 * math.sin(a), 2.55 + 0.25 * math.cos(a), -1.3 + 2.7 * math.cos(a)])
        p = smooth_path([root + [0.05 * (i - 4), -0.03, 0], [0.09 * (i - 4), 1.5, -1.62], [0.5 * tip[0], 2.75, -1.3 + 0.35 * (tip[2] + 1.3)], tip], 7)
        T.append(p)
        vine(m, SHELL, p, np.linspace(0.075, 0.018, len(p)), 6, BONE, exact=True)
    T = np.array(T)
    m.lathe(SHELL, [(0.42, -0.01), (0.36, 0.03), (0.28, 0.10), (0.235, 0.2)], root, seg=32, color=BONE_DIM, crease=80)

    def web(U, V):
        i, f = np.minimum(V.astype(int), n - 2), V - np.minimum(V.astype(int), n - 2)
        k = np.round(U).astype(int)
        p = T[i, k] * (1 - f[..., None]) + T[i + 1, k] * f[..., None]
        sag = np.sin(f * math.pi)
        end = (k == T.shape[1] - 1) * sag * 0.16
        p[..., 1] -= 0.07 * sag * (U / T.shape[1])
        return p - end[..., None] * (T[i, -1] - T[i, -3])
    u, v = np.arange(9, T.shape[1]), np.linspace(0, n - 1, 6 * (n - 1) + 1)
    tone = lambda U, V: (0.75 + 0.25 * np.abs(np.cos(V * math.pi)))[..., None] * np.array([0.33, 0.12, 0.06])
    surf(m, "cloth", web, u, v, (0, 0, 0), color=tone)
    for i in (2, 6):  # lamps hung from two of the fingers
        p = T[i][16]
        q = np.array([p[0], 2.28, p[2]])
        m.rod("steel_satin", p, q, 0.006, 8, color=COPPER)
        m.lathe(SHELL, [(0.085, -0.075), (0.09, -0.07), (0.075, -0.01), (0.04, 0.035), (0.012, 0.05), (0, 0.05)], q, seg=26, color=BONE, crease=80)
        m.lathe(SHELL, [(0.070, -0.02), (0.085, -0.075)], q, seg=26, color=BONE_DIM)
        m.lathe("window_warm", [(0, -0.088), (0.04, -0.08), (0.066, -0.055), (0.078, -0.045)], q, seg=26, crease=80)
    # name plate hung from the front of the fan
    a, b = T[3][-3], T[5][-3]
    c = np.array([0, 2.36, (a[2] + b[2]) / 2])
    L = max(0.62, 0.095 * len(sign) + 0.16)
    puck(m, SHELL, oval(L, 0.2, 3, n=52), lozenge(0.03, 0.008, -0.015), c, UP, BONE)
    for s in (1, -1):
        m.text("steel_dark", sign, 0.095, c + [0, -0.047, s * 0.0152], ry(0 if s > 0 else 180), 0.001)
    for p, s in ((a, -1), (b, 1)):
        m.rod("steel_satin", p, c + [s * L * 0.36, 0.085, 0], 0.005, 8, color=COPPER)
    m.collide((0.9, 2.4, 0.3), (0, 1.2, -1.55))
    return m


for _k, _v in STALLS.items():
    with thrift(0.0025 if _k in ("_outfit", "_tea") else 0.002):
        stall(KIT.add(f"rf_stall{_k}", Mesh(), 140), *_v)


def niches(m, theme="home", seed=0):
    """Honeycomb shelf, 2.7 m wide, grown in one piece. Every cell has a flat floor and something in it."""
    g = np.random.default_rng(4 + seed)
    pts = [(x * 0.52 + (0.26 if j % 2 else 0) + (0.0 if j % 2 else 0.0), 0.36 + 0.46 * j) for j in range(4) for x in range(-2, 2 + (j % 2 == 0))]
    a = np.linspace(0, 2 * math.pi, 24, endpoint=False)
    ell = lambda c, k=1.0: np.column_stack([c[0] + 0.225 * k * np.cos(a), -(c[1] + 0.20 * k * np.sin(a))])
    out = np.array([[x, -(1.02 + y * 1.03)] for x, y in oval(2.7, 2.0, 7, n=88)])
    out[:, 0] *= 1 + 0.012 * np.sin(out[:, 1] * 9)
    puck(m, SHELL, out, [(0, -0.16), (0, 0.10), (0.012, 0.128), (0.03, 0.14)], (0, 0, 0), UP, BONE_DIM, [ell(p) for p in pts], bottom=False)
    puck(m, "teal", out, [(0.03, -0.20), (0.005, -0.185), (0, -0.16)], (0, 0, 0), UP, 0.65, top=False)
    for i, p in enumerate(pts):
        e = np.linspace(0, 2 * math.pi, 25)
        tube = lambda U, V: np.stack([p[0] + 0.225 * np.cos(V), p[1] + 0.20 * np.sin(V), U], -1)
        surf(m, SHELL, tube, np.array([-0.155, 0.14]), e, (*p, 0), True, color=lambda U, V: (0.55 + 1.2 * (U + 0.155))[..., None] * np.array(BONE_DIM))
        m.add("teal", np.vstack([[*p, -0.155], np.column_stack([p[0] + 0.225 * np.cos(e), p[1] + 0.20 * np.sin(e), 0 * e - 0.155])]), np.tile([0, 0, 1.0], (26, 1)),
              np.zeros((26, 2)), [(0, q, q + 1) for q in range(1, 25)], 0.5)
        lip = lambda U, V: np.stack([p[0] + (0.231 - 0.017 * np.cos(U)) * np.cos(V), p[1] + (0.206 - 0.017 * np.cos(U)) * np.sin(V), 0.139 + 0.018 * np.sin(U)], -1)
        surf(m, SHELL, lip, np.linspace(-0.2, math.pi, 5), e, (*p, -9), color=BONE)
        y = p[1] - 0.125
        puck(m, SHELL, np.array([[p[0] - 0.176, -0.15], [p[0] + 0.176, -0.15], [p[0] + 0.176, 0.13], [p[0] - 0.176, 0.13]]), [(0, y - 0.012), (0, y)], color=BONE_DIM)
        if i in (1, 5, 8, 11, 14, 16):
            _boxed(m, i + seed, (p[0], y, -0.02), theme)
        else:
            CELLS[theme](m, i * 7 + seed, (p[0], y, -0.005), g)
    for s in (-1, 1):  # feet
        vine(m, SHELL, [(s * 0.95, 0.10, 0.02), (s * 1.02, 0.03, 0.12), (s * 1.06, -0.01, 0.2)], [0.08, 0.07, 0.03], 12, BONE)
        vine(m, SHELL, [(s * 0.95, 0.10, -0.08), (s * 1.02, 0.03, -0.18), (s * 1.06, -0.01, -0.26)], [0.08, 0.07, 0.03], 12, BONE)
    m.box("teal", (2.0, 0.05, 0.16), (0, 0.025, -0.02), bevel=0.01, color=0.4)
    m.collide((2.7, 2.1, 0.36), (0, 1.05, -0.02))
    return m


for _i, _n in enumerate(("home", "food", "parts", "cloth", "clinic")):
    with thrift(0.003):
        niches(KIT.add("rf_niches" if _n == "home" else f"rf_niches_{_n}", Mesh(), 45), _n, _i)


def bedding(m, w, d, y, seed=0, color="#4B6076", drop=0.24):
    """Mattress, pillow and a blanket turned back at the head (-X) and hanging over the front."""
    props.cushion(m, (0, y, 0), 0, (w, 0.15, d), "cloth", "#C4BBA8", 0.02, 0.012, seed=seed, pipe_color="#8E8470")
    top = y + 0.166
    props.pillow(m, (-w / 2 + 0.24, top - 0.012, 0.01), 88, (d * 0.62, 0.13, 0.36), "cloth", "#DDD6C6", seed, 0.3)
    x0, x1 = -w / 2 + 0.62, w / 2 - 0.02
    g = np.random.default_rng(seed)
    q = g.random(4) * 6

    def rug(U, V):  # V from the wall side to the front edge and over it
        s = V * (d + drop)
        over = np.clip(s - (d - 0.01), 0, 1)
        z = -d / 2 + 0.01 + np.minimum(s, d - 0.01) + 0.028 * np.clip(over * 14, 0, 1) ** 0.5 + 0.012 * np.sin(U * 17 + q[0]) * np.clip(over * 6, 0, 1)
        k = np.clip((d - 0.01 - s) * 12, 0, 1)
        yy = top + 0.012 + 0.012 * k * (1 + np.sin(U * 9 + 3 * np.sin(V * 5 + q[1]) + q[2])) + 0.012 * k * np.sin(V * 13 + U * 4 + q[3]) ** 2 - np.maximum(over - 0.006, 0) - 0.01 * (1 - k)
        return np.stack([x0 + (x1 - x0) * U, yy, z], -1)
    u, v = np.linspace(0, 1, 37), np.linspace(0, 1, 27)
    surf(m, "cloth", rug, u, v, (0, 0, 0), color=color)
    for U, V in ((0 * v, v), (0 * v + 1, v), (u, 0 * u + 1)):
        vine(m, "cloth", rug(U, V), 0.007, 7, np.array(_rgb(color)) * 0.8, exact=True)
    s = np.linspace(0, 1, 7)  # the sheet folded back over the blanket
    back = lambda A, V: rug(0 * V + 0.0, V * 0.985) + np.stack([0.17 * A - 0.012, 0.012 + 0.012 * np.sin(A * math.pi), 0 * A], -1)
    surf(m, "cloth", back, s, v, (0, 0, 0), color="#C9C0AF")


@piece(far=110, tol=0.0025)
def rf_bunk(m):
    """Sleeping shell, long side to +Z: a ribbed hood grown over a bed, with a shelf, a lamp and drawers beneath."""
    x = np.sin(np.linspace(-1, 1, 41) * math.pi / 2)
    tall = lambda X: np.sqrt(np.clip(1 - np.abs(X) ** 5, 0, 1))

    def hood(a, X, k=0.0):
        t = tall(X)
        rise = np.where(a < 0, 0.42 * (1 + a / 0.4), 0.42 + (1.26 - k) * np.sin(np.clip(a, 0, math.pi)) * t)
        z = -0.15 - (0.50 - k) * np.cos(np.clip(a, 0, 9)) * (0.35 + 0.65 * t) + 0.018 * np.cos(X * 28) * np.clip(a + 0.4, 0, 1)
        return np.stack([(1.29 - k) * X, rise, z], -1)
    a = np.concatenate([[-0.4, -0.2], np.linspace(0, 2.25, 12)])
    c = lambda A, X: np.stack([1.0 * X, 0 * X + 0.6, 0 * X - 0.1], -1)
    surf(m, SHELL, hood, a, x, c, color=lambda A, X: (0.78 + 0.16 * np.cos(X * 28))[..., None] * np.array([1.0, 0.96, 0.86]))
    surf(m, SHELL, lambda A, X: hood(A, X, 0.03), a, x, c, True, color=lambda A, X: (0.62 + 0.10 * np.cos(X * 28))[..., None] * np.array([0.9, 0.9, 0.84]))
    vine(m, SHELL, hood(np.full(41, 2.25), x, 0.015) * [1, 1, 1], 0.045, 14, BONE)
    # base, with a toe space and two drawers
    puck(m, "steel_dark", oval(2.36, 0.84, 9, n=64), [(0, 0), (0, 0.08)], color=0.6, top=False, bottom=False)
    puck(m, "teal", oval(2.5, 1.0, 9, n=72), [(0.05, 0.07), (0.01, 0.085), (0, 0.11), (0, 0.37)], color=0.75, top=False)
    puck(m, SHELL, oval(2.5, 1.0, 9, n=72), [(0.0, 0.365), (-0.015, 0.375), (-0.018, 0.40), (-0.008, 0.43), (0.012, 0.44), (0.03, 0.43), (0.034, 0.41)], color=BONE)
    for s in (-0.55, 0.55):
        puck(m, "teal", oval(0.94, 0.20, 6, n=56), [(0, -0.01), (0, 0.012), (0.006, 0.018)], (s, 0.225, 0.5), UP, 0.95, bottom=False)
        puck(m, "steel_dark", oval(0.955, 0.215, 6, n=56), [(0, -0.01), (0, 0.005)], (s, 0.225, 0.5), UP, 0.5, bottom=False)
        vine(m, "steel_satin", [(s - 0.09, 0.235, 0.505), (s - 0.07, 0.235, 0.545), (s, 0.235, 0.552), (s + 0.07, 0.235, 0.545), (s + 0.09, 0.235, 0.505)], 0.008, 10, COPPER)
    bedding(m, 2.36, 0.88, 0.41, 5)
    # shelf in the back of the hood
    puck(m, SHELL, np.array([[-0.5, -0.545], [0.75, -0.545], [0.72, -0.37], [-0.47, -0.37]]), lozenge(0.02, 0.005), (0, 0.98, 0), color=BONE)
    for i, (w, h, cc) in enumerate(((0.03, 0.17, "#7E2E22"), (0.024, 0.19, "#2F5A5C"), (0.036, 0.16, "#8A6A3A"))):
        props.book(m, (0.40 + 0.035 * i, 1.0, -0.44), w, h, 0.12, cc)
    props.mug(m, (0.05, 1.0, -0.45), 30, "#7E9A94")
    # reading lamp on a stalk from the hood
    p = hood(np.array(1.75), np.array(-0.55), 0.03)
    q = p + [0.03, -0.17, 0.06]
    vine(m, "steel_satin", [p + [0, 0.02, 0], p + [0.0, -0.08, 0.02], q], 0.006, 8, COPPER)
    m.lathe(SHELL, [(0.05, -0.055), (0.053, -0.05), (0.04, -0.005), (0.015, 0.02), (0, 0.022)], q, seg=24, color=BONE, crease=80)
    m.lathe(SHELL, [(0.038, -0.01), (0.05, -0.055)], q, seg=24, color=BONE_DIM)
    m.lathe("lamp_warm", [(0, -0.050), (0.03, -0.045), (0.046, -0.036)], q, seg=24, crease=80)
    m.collide((2.5, 0.56, 1.0), (0, 0.28, 0)).collide((2.5, 1.68, 0.4), (0, 0.84, -0.47)).collide((2.4, 0.42, 0.75), (0, 1.47, -0.24))


@piece(far=110, tol=0.0025)
def rf_medbed(m):
    """Clinic bed with a scanning arch over it. Long side to +Z, head at -X."""
    o = oval(2.3, 0.96, 5, n=72)
    puck(m, SHELL, o, [(0.20, 0), (0.17, 0.02), (0.19, 0.06), (0.22, 0.14), (0.20, 0.30), (0.12, 0.42), (0.03, 0.50), (0.0, 0.54), (0, 0.60), (0.008, 0.612), (0.03, 0.615)], color=BONE, crease=70)
    pad = dict(mat="plastic", color="#4F7274", crown=0.02, sag=0.008, pipe_color="#2E4A4E")
    props.cushion(m, (0.72, 0.612, 0), 0, (0.72, 0.10, 0.80), **pad)
    props.cushion(m, (0.09, 0.612, 0), 0, (0.52, 0.10, 0.80), **pad)
    q = rz(-20)  # the back rest, raised
    b = Mesh()
    props.cushion(b, (-0.40, 0.012, 0), 0, (0.80, 0.10, 0.80), **pad)
    puck(b, SHELL, oval(0.84, 0.82, 7, n=48), lozenge(0.022, 0.006, -0.012), (-0.41, 0, 0), color=BONE_DIM)
    props.pillow(b, (-0.62, 0.122, 0), 90, (0.52, 0.11, 0.30), "cloth", "#DDD6C6", 2, 0.3)
    m.merge(b, (-0.19, 0.622, 0), q)
    for z in (-0.28, 0.28):  # struts under it
        m.rod("steel_satin", (-0.78, 0.60, z), np.array([-0.19, 0.622, z]) + q @ [-0.60, -0.01, 0], 0.014, 14)
    fold(m, (0.86, 0.722, 0.02), 0, 2, 0.36, 0.56, ("#C9D6D2", "#7E9A94"))
    for s in (-1, 1):  # side rails, folded down on this side
        z, y0, y1 = s * 0.47, 0.57, (0.92 if s < 0 else 0.40)
        rail = [(-0.05, y0, z), (-0.05, y1, z + 0.02 * s), (0.0, y1 + (0.03 if s < 0 else -0.03), z + 0.02 * s), (0.60, y1 + (0.03 if s < 0 else -0.03), z + 0.02 * s), (0.65, y1, z + 0.02 * s), (0.65, y0, z)]
        m.tube("steel_satin", rail, 0.011, 12, COPPER)
        for X in (0.15, 0.30, 0.45):
            m.rod("steel_satin", (X, y0, z), (X, y1 + (0.03 if s < 0 else -0.03), z + 0.02 * s), 0.006, 10, color=COPPER)
        for X in (-0.05, 0.65):
            m.lathe("steel_satin", [(0.022, -0.02), (0.022, 0.02), (0, 0.022)], (X, y0, z), rx(90 * s), 16, COPPER)
    for x in (-0.12, 0.52):  # arch, with its light set along the underside
        p = smooth_path([(x, -0.02, -0.74), (x, 0.5, -0.80), (x, 1.1, -0.79), (x, 1.62, -0.52), (x, 1.80, -0.10), (x, 1.76, 0.22)], 7)
        r = np.linspace(0.10, 0.045, len(p))
        r[0] = 0.15
        vine(m, SHELL, p, r, 16, BONE)
        t = np.gradient(p, axis=0)
        t /= np.linalg.norm(t, axis=1, keepdims=True)
        inner = p + np.column_stack([0 * r, -t[:, 2], t[:, 1]]) * -1 * r[:, None] * -0.985
        vine(m, "screen_lit", inner[12:-3], 0.009, 8)
    o = oval(0.88, 0.26, 3, n=52)  # scanner head across both ribs
    puck(m, SHELL, o, [(0.05, -0.05), (0.012, -0.038), (0, -0.01), (0.008, 0.03), (0.04, 0.052)], (0.2, 1.77, 0.18), color=BONE, crease=70)
    puck(m, "glass_dark", oval(0.66, 0.13, 3, n=40), [(0.004, -0.056), (0, -0.05)], (0.2, 1.77, 0.18), top=False)
    m.box("lamp_cool", (0.44, 0.003, 0.012), (0.2, 1.7135, 0.18), bevel=0.001)
    vine(m, SHELL, [(-0.98, -0.02, -0.66), (-0.98, 0.5, -0.70), (-0.98, 1.0, -0.68), (-0.96, 1.38, -0.62)], [0.10, 0.05, 0.04, 0.035], 12, BONE)
    oval_screen(m, (-0.95, 1.45, -0.53), 0.22, 0.27, ry(18) @ rx(-8), "reefwright_vitals", 0.07)
    # drip bag on a hook from the arch, its tube running to the bed
    h = np.array([-0.30, 1.60, -0.50])
    vine(m, "steel_satin", [(-0.12, 1.66, -0.47), (-0.22, 1.68, -0.48), (-0.30, 1.655, -0.50), h + [0, 0.0, 0.0]], 0.006, 8, COPPER)
    puck(m, "plastic", oval(0.13, 0.20, 4, n=40), [(0.012, -0.018), (0.002, -0.008), (0, 0), (0.002, 0.008), (0.012, 0.018)], h - [0, 0.10, 0], UP, "#C9D6D2", crease=70)
    m.box("enamel", (0.07, 0.05, 0.001), h - [0, 0.12, -0.0185], bevel=0, color="#7E2E22")
    vine(m, "plastic", [h - [0, 0.195, 0], h - [0, 0.45, 0.02], (-0.28, 0.98, -0.44), (-0.18, 0.80, -0.36), (-0.02, 0.735, -0.26)], 0.004, 8, "#B9C4C0")
    m.collide((2.3, 0.75, 0.96), (0, 0.375, 0)).collide((1.0, 1.9, 0.26), (0.2, 0.95, -0.78)).collide((0.3, 1.8, 0.2), (-0.97, 0.9, -0.66))


@piece(tol=0.0025)
def rf_gourd(m):
    """Fuel gourd, 3.6 m tall, held in a copper net, with a pump post in front where its hose hangs."""
    pr = smooth_path([(0.60, 0, 0), (0.72, 0.10, 0), (0.55, 0.32, 0), (0.93, 0.8, 0), (1.27, 1.4, 0), (1.30, 1.95, 0), (1.03, 2.5, 0), (0.62, 2.95, 0), (0.43, 3.22, 0), (0.46, 3.42, 0), (0.30, 3.55, 0)], 5)[:, :2]
    m.lathe(SHELL, np.vstack([pr, [(0.12, 3.58), (0, 3.58)]]), seg=44, color=(0.80, 0.77, 0.69), crease=80)
    P = pr[8:42]
    for i in range(12):
        a = 2 * math.pi * i / 12
        for s in (-1, 1):
            t = a + s * np.linspace(0, 1.05, len(P))
            vine(m, "steel_satin", np.column_stack([(P[:, 0] + 0.008) * np.cos(t), P[:, 1], (P[:, 0] + 0.008) * np.sin(t)])[::3], 0.018, 5, COPPER, exact=True)
    e = np.linspace(0, 2 * math.pi, 49)
    for k in (0, -1):
        vine(m, "steel_satin", np.column_stack([(P[k, 0] + 0.012) * np.cos(e), 0 * e + P[k, 1], (P[k, 0] + 0.012) * np.sin(e)]), 0.03, 8, COPPER, exact=True)
    m.lathe("steel_satin", [(0, 3.56), (0.15, 3.56), (0.15, 3.64), (0.10, 3.66), (0.09, 3.76), (0.12, 3.77), (0.12, 3.82), (0, 3.83)], seg=28, color=COPPER)
    # post
    z = 1.62
    m.lathe(SHELL, [(0.24, -0.01), (0.20, 0.03), (0.12, 0.12), (0.095, 0.5), (0.11, 0.95), (0.16, 1.12), (0.17, 1.2), (0.12, 1.27), (0, 1.29)], (0, 0, z), seg=32, color=BONE, crease=80)
    q = rx(-24)
    c = np.array([0, 1.12, z + 0.15])
    m.lathe("steel_satin", [(0.10, -0.06), (0.10, 0.0), (0.085, 0.008), (0.082, 0.0)], c, q @ rx(90), 32, COPPER)
    m.lathe("enamel", [(0.083, 0.001), (0, 0.001)], c, q @ rx(90), 28, "#E4DCC8")
    for k in range(9):
        t = math.radians(-130 + 32.5 * k)
        d = np.array([math.sin(t), math.cos(t), 0])
        m.beam("enamel", c + q @ (d * 0.062 + [0, 0, 0.003]), c + q @ (d * 0.077 + [0, 0, 0.003]), 0.003, 0.002, color="#8E2F22" if k < 2 else INK)
    m.beam("enamel", c + q @ [0, 0, 0.005], c + q @ [0.045, 0.04, 0.005], 0.004, 0.002, color="#8E2F22")
    m.lathe("enamel", [(0.008, 0), (0.008, 0.007), (0, 0.007)], c, q @ rx(90), 14, INK)
    w = np.array([0.135, 0.82, z])
    m.rod("steel_satin", (0.05, 0.82, z), w, 0.016, 14, color=COPPER)
    vine(m, "enamel", np.column_stack([0 * e + w[0], w[1] + 0.085 * np.cos(e), w[2] + 0.085 * np.sin(e)]), 0.011, 9, "#7E2E22", exact=True)
    for k in range(3):
        t = k * math.pi / 3
        d = np.array([0, math.cos(t), math.sin(t)]) * 0.085
        m.rod("enamel", w - d, w + d, 0.007, 8, color="#7E2E22")
    # feed from the neck down to the post, and the filling hose with its nozzle in a holster
    vine(m, "rubber", [(0, 3.80, 0.06), (0, 4.02, 0.35), (0, 3.85, 0.95), (0, 3.0, 1.50), (0, 2.0, 1.66), (0, 1.27, z)], 0.045, 14)
    n = np.array([-0.17, 0.90, z + 0.03])
    m.lathe("steel_satin", [(0, -0.09), (0.05, -0.09), (0.055, -0.08), (0.055, 0.02), (0.05, 0.02), (0.05, -0.07), (0, -0.07)], n, rz(12), 20, COPPER)
    m.lathe("steel_dark", [(0.03, -0.05), (0.034, 0.06), (0.045, 0.08), (0.045, 0.16), (0.03, 0.18), (0, 0.18)], n, rz(12), 20, 0.8)
    vine(m, "steel_satin", [n + [0.01, 0.10, 0.025], n + [0.02, 0.17, 0.085], n + [-0.01, 0.175, 0.015]], 0.007, 8, COPPER)
    vine(m, "rubber", [n + [-0.035, 0.17, 0], n + [-0.10, 0.30, 0.0], n + [-0.24, 0.10, 0.02], n + [-0.26, -0.45, 0.03], n + [-0.16, -0.80, 0.05], n + [0.02, -0.74, 0.04], (-0.06, 0.32, z)], 0.024, 12)
    for s in ((2.55, 1.15), (1.15, 2.55), (1.95, 1.95)):
        m.collide((s[0], 3.6, s[1]), (0, 1.8, 0))
    m.collide((0.42, 1.3, 0.42), (-0.05, 0.65, z))


@piece(tol=0.005)
def rf_arm(m):
    """Tending arm, 7 m tall: grown in rings, curls over a ship to fuel or mend it. Reaches to +Z."""
    p = smooth_path([(0, 0, 0), (0, 2.2, -0.9), (0, 4.8, -0.8), (0, 6.6, 0.9), (0, 6.5, 3.0), (0, 5.2, 4.1)], 8)
    r = np.linspace(0.62, 0.17, len(p))
    r[:4] = [1.1, 0.85, 0.7, 0.64]
    vine(m, SHELL, np.vstack([[0, -0.05, 0], p]), np.concatenate([[1.15], r]), 14, (0.36, 0.37, 0.35), exact=True)
    t = np.gradient(p, axis=0)
    t /= np.linalg.norm(t, axis=1, keepdims=True)
    for i in range(1, len(p) - 1):
        k = r[i]
        s = min(1.0, k / 0.45)
        m.lathe(SHELL, [(k * 0.98, -0.17 * s), (k * 1.13, -0.13 * s), (k * 1.18, -0.05 * s), (k * 1.10, 0.13 * s), (k * 0.97, 0.18 * s)], p[i], align_y(t[i]), 20, (0.58, 0.56, 0.50), crease=80)
    side = np.column_stack([r * 1.12 + 0.03, 0 * r, 0 * r])  # the feed hose, clipped along one flank
    vine(m, "rubber", (p + side)[2:-1], 0.05, 12, exact=True)
    m.lathe("steel_satin", [(0.14, -0.05), (0.14, 0.03), (0.09, 0.05), (0.075, 0.2)], (p + side)[2] + [0, -0.08, 0.02], align_y(t[2]), 20, COPPER)
    vine(m, "rubber", [(p + side)[2], (0.86, 0.35, -0.12), (1.05, 0.03, 0.05), (1.2, -0.06, 0.2)], 0.05, 12)
    for i in range(4, len(p) - 2, 4):
        m.lathe("steel_satin", [(0.062, -0.04), (0.07, -0.03), (0.07, 0.03), (0.062, 0.04)], (p + side)[i], align_y(t[i]), 18, COPPER, crease=60)
    e = align_y(t[-1])
    m.lathe("steel_satin", [(0.17, -0.02), (0.22, 0.0), (0.22, 0.09), (0.18, 0.11), (0.18, 0.16), (0.205, 0.17), (0.205, 0.23), (0.15, 0.26), (0.13, 0.42), (0.085, 0.52), (0.085, 0.66), (0.07, 0.66), (0.065, 0.55)], p[-1], e, 32, COPPER)
    m.lathe("steel_dark", [(0.066, 0.56), (0, 0.56)], p[-1], e, 20)
    vine(m, "rubber", [(p + side)[-2], p[-1] + e @ [0.26, -0.02, 0], p[-1] + e @ [0.25, 0.2, 0], p[-1] + e @ [0.12, 0.32, 0]], 0.045, 12)
    a = p[-1] + e @ np.array([0, 0.06, -0.21])  # work lamp in a collar
    m.lathe("steel_satin", [(0, -0.06), (0.03, -0.06), (0.06, -0.05), (0.075, 0.03), (0.068, 0.03), (0, 0.02)], a + e @ [0, 0, -0.06], e, 20, COPPER)
    m.lathe("lamp_amber", [(0.068, 0.025), (0.04, 0.04), (0, 0.045)], a + e @ [0, 0, -0.06], e, 18, crease=80)
    m.collide((1.8, 0.65, 1.8), (0, 0.32, -0.05)).collide((1.4, 2.6, 1.6), (0, 1.35, -0.55)).collide((1.25, 3.0, 1.3), (0, 4.0, -0.95))


@piece(far=150, tol=0.0025)
def rf_pool(m):
    """Tide pool, 4 m across, that cleans the air: water, weed and coral in a bone lip."""
    n = 48
    e = np.linspace(0, 2 * math.pi, n + 1)
    k = 1.85 + 0.12 * np.sin(3 * e) + 0.06 * np.sin(5 * e + 1)
    ring = np.column_stack([k * np.cos(e), 0 * e + 0.38, k * np.sin(e)])
    o = ring[:-1][:, [0, 2]]
    vine(m, SHELL, ring, 0.2, 14, BONE, exact=True)
    puck(m, "teal", o, [(-0.14, -0.01), (-0.10, 0.02), (-0.07, 0.10), (-0.10, 0.30)], color=0.7, top=False, bottom=False)
    for i in range(0, n, 3):  # flutes down the side
        d = np.array([math.cos(e[i]), 0, math.sin(e[i])])
        c = ring[i] * [1, 0, 1]
        vine(m, SHELL, [c + d * 0.15, c + d * 0.105 + [0, 0.06, 0], c + d * 0.085 + [0, 0.14, 0], c + d * 0.10 + [0, 0.22, 0], c + d * 0.15 + [0, 0.31, 0]], [0.035, 0.026, 0.022, 0.024, 0.03], 6, BONE_DIM, exact=True)
    puck(m, "glass_dark", o, [(0.16, 0.44), (0.16, 0.4405)], bottom=False, color=1.0)
    vine(m, "screen_lit", np.column_stack([(k - 0.176) * np.cos(e), 0 * e + 0.484, (k - 0.176) * np.sin(e)]), 0.009, 4, exact=True)
    g = np.random.default_rng(7)
    for i in range(30):  # weed grows in clumps from below the water
        c = [(-0.75, 0.55), (0.65, 0.75), (0.15, -0.95), (-0.95, -0.55), (1.05, -0.3)][i % 5]
        x, z = c[0] + 0.30 * (g.random() - 0.5) * 2, c[1] + 0.30 * (g.random() - 0.5) * 2
        h = (0.7 + 0.9 * g.random()) * (0.75 + 0.1 * (i % 5))
        blade(m, (x, 0.40, z), h, 0.04 + 0.03 * g.random(), 0.25 * h, g.random() * 6.28, g.random() * 6, 0.6, (0.8 + 0.5 * g.random()) * np.array([1, 0.95, 0.65]), 10)
    coral(m, (-0.10, 0.40, 0.30), 0.62, 1, "#A8603F")
    coral(m, (0.70, 0.40, -0.80), 0.50, 5, "#B98A5A")
    brain(m, (0.42, 0.42, 0.18), 0.25, 1)
    brain(m, (-0.52, 0.42, -0.20), 0.18, 4, "#9A8A5A")
    tubes(m, (-0.32, 0.42, -0.72), 0.36, 2)
    tubes(m, (0.10, 0.42, 1.12), 0.28, 6, "#A8603F")
    for _ in range(26):  # pebbles at the water line
        a, d = g.random() * 6.28, 1.0 + 0.55 * g.random()
        m.sphere("clay", 0.035 + 0.05 * g.random(), (d * math.cos(a), 0.435, d * math.sin(a)), 8, 3, 0.6, half=True, color= ("#8A7F70", "#6A665E", "#A89880")[g.integers(3)])
    m.collide((3.6, 0.56, 2.7), (0, 0.28, 0)).collide((2.7, 0.56, 3.6), (0, 0.28, 0))


@piece(far=110, tol=0.0025)
def rf_bench(m):
    """Mending bench, 3 m: a sealer on a jointed arm, a vice, and cracked scales waiting for glaze."""
    w, b = 3.0, 0.2
    counter(m, w, b, "parts")
    at = lambda x, back=0.0: _on(w, b, x, back)
    # sealer: heat gun on a grown arm, its cable running back down to the bench
    f = at(-1.12, 0.10)
    m.lathe(SHELL, [(0.12, 0), (0.125, 0.012), (0.08, 0.05), (0.055, 0.1)], f, seg=28, color=BONE, crease=80)
    p = [f + [0, 0.06, 0], f + [-0.05, 0.45, -0.08], f + [0.12, 0.86, -0.02], f + [0.42, 0.92, 0.10], f + [0.60, 0.68, 0.17]]
    vine(m, SHELL, p, [0.06, 0.05, 0.045, 0.038, 0.032], 14, BONE)
    q = align_y((0.35, -1, 0.05))
    m.lathe("steel_satin", [(0, -0.04), (0.036, -0.03), (0.045, 0.0), (0.045, 0.09), (0.036, 0.10), (0.036, 0.15), (0.02, 0.19), (0.012, 0.25), (0.008, 0.25), (0.008, 0.2)], p[-1], q, 26, COPPER)
    for i in range(4):
        m.lathe("steel_satin", [(0.036, -0.004), (0.041, 0), (0.036, 0.004)], p[-1] + q @ [0, 0.108 + 0.012 * i, 0], q, 24, COPPER)
    vine(m, "rubber", [p[-1] + q @ [0, -0.035, 0], p[-1] + [-0.10, 0.12, -0.06], p[3] + [-0.05, 0.075, -0.05], p[2] + [-0.02, 0.07, -0.05], p[1] + [-0.075, 0.05, -0.03], f + [-0.10, 0.06, -0.10], f + [-0.14, 0.008, -0.14]], 0.008, 8)
    m.lathe("steel_satin", [(0.02, 0), (0.02, 0.012), (0.01, 0.02), (0, 0.02)], f + [-0.14, 0, -0.14], seg=16, color=COPPER)
    for i, (x, bk, a, s) in enumerate(((-0.42, -0.02, 14, 1.0), (0.10, 0.02, -20, 1.0))):
        for d in (-0.1, 0.1):
            m.box("rubber", (0.05, 0.016, 0.3), at(x + d, bk) + [0, 0.008, 0], ry(a), bevel=0.005)
        scale_piece(m, at(x, bk) + [0, 0.008, 0], a, 0.34, 0.42, i == 0)
    props.vice(m, at(0.52, -0.02), 0)
    for i, (x, c) in enumerate(((0.76, "#5E7F80"), (0.88, "#B0713F"), (0.80, "#D9CDB2"))):
        pot(m, at(x, (0.06, 0.03, -0.08)[i]), 50 * i, 0.042, 0.09, c, i != 1)
    props.rag(m, at(1.02, -0.13), 20, "#A5452E")
    props.screwdriver(m, at(0.30, -0.22), 25, COPPER)
    props.hammer(m, at(-0.12, -0.27), 190)
    vine(m, SHELL, [at(1.22, 0.08) - [0, 0.01, 0], at(1.22, 0.10) + [0, 0.12, 0], at(1.22, 0.08) + [0, 0.30, 0]], [0.06, 0.035, 0.03], 12, BONE)
    oval_screen(m, at(1.22) + [0, 0.40, 0], 0.18, 0.22, rx(-10), "reefwright_glaze", 0.06)


def console(m, pages, form="reef_storm"):
    """Keeper's desk, sat at from +Z: three oval screens at the back, keys in front, knees between two shell drawers."""
    f = 0.12
    o = oval(2.8, 0.80, 4, -0.22, 88) + [0, f]
    puck(m, SHELL, o, [(0.10, 0.70), (0.02, 0.712), (0, 0.73), (0.006, 0.748), (0.03, 0.756)], color=BONE, crease=70)
    y = 0.756
    for s in (-1, 1):
        c = np.array([s * 0.98, 0, -0.04])
        puck(m, "steel_dark", oval(0.52, 0.46, 6, n=48), [(0, 0), (0, 0.07)], c, color=0.6, top=False, bottom=False)
        puck(m, "teal", oval(0.62, 0.56, 6, n=56), [(0.03, 0.06), (0, 0.08), (0, 0.68), (0.04, 0.71)], c, color=0.8, top=False)
        for i, (y0, h) in enumerate(((0.21, 0.24), (0.43, 0.15), (0.60, 0.15))):
            puck(m, "steel_dark", oval(0.50, h - 0.004, 7, n=40), [(0, -0.01), (0, 0.002)], c + [0, y0, 0.279], UP, 0.4, bottom=False)
            puck(m, "teal", oval(0.488, h - 0.016, 7, n=40), [(0, -0.01), (0, 0.008), (0.005, 0.013)], c + [0, y0, 0.279], UP, 0.95, bottom=False)
            vine(m, "steel_satin", c + [[-0.07, y0, 0.285], [-0.055, y0, 0.318], [0, y0, 0.323], [0.055, y0, 0.318], [0.07, y0, 0.285]], 0.007, 10, COPPER)
    g = lambda q: np.column_stack([np.linspace(-0.68, 0.68, 13), np.full(13, q), -0.14 - 0.22 * (1 - np.linspace(-0.49, 0.49, 13) ** 2) + 0.12])
    surf(m, "teal", lambda U, V: g(0.0)[V.astype(int)] * [1, 0, 1] + np.stack([0 * U, 0.02 + 0.70 * U, 0 * U], -1), np.linspace(0, 1, 2), np.arange(13), (0, 0.3, 9), color=0.7)
    surf(m, "teal", lambda U, V: g(0.0)[V.astype(int)] * [1, 0, 1] + np.stack([0 * U, 0.02 + 0.70 * U, 0 * U], -1), np.linspace(0, 1, 2), np.arange(13), (0, 0.3, -9), color=0.7)
    for i, x in enumerate((-0.86, 0, 0.86)):
        z = f - 0.22 * (1 - (x / 1.4) ** 2) - 0.20
        R = ry(-x * 30) @ rx(-8)
        c = np.array([x, 1.20, z])
        m.lathe(SHELL, [(0.12, 0), (0.125, 0.01), (0.07, 0.035), (0.045, 0.09)], (x, y, z - 0.06), seg=28, color=BONE, crease=80)
        vine(m, SHELL, [(x, y + 0.05, z - 0.06), (x, y + 0.18, z - 0.07), c - R[:, 2] * 0.07], [0.045, 0.036, 0.034], 12, BONE)
        oval_screen(m, c, 0.33, 0.27, R, pages[i], 0.075)
    keys(m, (0, y, 0.20), 0, 13, 4)
    keys(m, (-0.72, y, 0.26), 20, 6, 4)
    for i in range(3):  # sliders in a shell tray
        c, r = np.array([0.62, y, 0.24]), ry(-18)
        if i == 0:
            puck(m, SHELL, oval(0.26, 0.2, 5, n=40), lozenge(0.014, 0.005), c, r, BONE_DIM)
        s = np.array([0.075 * (i - 1), 0.0142, 0])
        m.box("steel_dark", (0.008, 0.001, 0.14), c + r @ s, r, bevel=0)
        m.box("steel_satin", (0.034, 0.014, 0.018), c + r @ (s + [0, 0.007, 0.03 * (i - 1)]), r, bevel=0.004, color=COPPER)
    props.mug(m, (0.92, y, 0.28), 60, "#A9794E")
    props.clipboard(m, (-1.05, y, 0.22), 35, form)
    m.collide((2.8, 0.76, 0.85), (0, 0.38, 0.0)).collide((2.3, 0.75, 0.3), (0, 1.1, -0.18))
    return m


with thrift(0.0013):
    console(KIT.add("rf_console", Mesh(), 110), ("reefwright_traffic", "reefwright_station", "reefwright_ship"), "reef_goods")
with thrift(0.0013):
    console(KIT.add("rf_console_weather", Mesh(), 110), ("reefwright_weather", "reefwright_relay", "reefwright_ship"))
with thrift(0.0013):
    console(KIT.add("rf_console_relay", Mesh(), 110), ("reefwright_relay", "reefwright_station", "reefwright_weather"))


@piece(far=140, tol=0.0025)
def rf_scale_stack(m):
    """Spare hull scales standing in a copper rack, one between each pair of hoops."""
    q = rx(-14)
    r = 0.022
    for i in range(6):
        z = 0.42 - 0.175 * i

        def scale(U, V, k=0.0):
            u = np.clip(U, 0, 1)
            w = 0.60 * np.clip(1 - np.abs(2 * u - 1) ** 3.2, 0, 1) ** 0.5
            x = w * V
            return np.stack([x, 1.42 * u, 0.12 * (1 - (x / 0.6) ** 2) * np.sin(u * 2.6 + 0.25) - k + 0.006 * np.cos(x * 26)], -1) @ q.T + [0.02 * (i % 2), 0.075, z]
        u, v = (1 - np.cos(np.linspace(0, math.pi, 13))) / 2, np.linspace(-1, 1, 13)
        tone = np.array([0.82, 0.79, 0.70]) * (1 - 0.06 * (i % 3))
        lines = lambda U, V: (0.92 + 0.08 * np.cos(U * 40))[..., None] * tone
        surf(m, SHELL, scale, u, v, (0, 0.7, -9), color=lines)
        surf(m, SHELL, lambda U, V: scale(U, V, 0.03), u, v, (0, 0.7, -9), True, color=tone * 0.7)
        edge = np.vstack([scale(u, 0 * u - 1, 0.015), scale(u, 0 * u + 1, 0.015)[::-1]])
        vine(m, SHELL, edge, 0.0165, 5, tone, exact=True)
    for i in range(7):  # hoops
        z = 0.50 - 0.175 * i
        P = [(-0.50, 0.05, z), (-0.50, 0.40, z - 0.09), (-0.38, 0.60, z - 0.14), (0, 0.66, z - 0.155), (0.38, 0.60, z - 0.14), (0.50, 0.40, z - 0.09), (0.50, 0.05, z)]
        vine(m, "steel_satin", P, 0.013, 6, COPPER)
    for x in (-0.50, 0.50):
        vine(m, "steel_satin", [(x, 0.05, 0.62), (x, 0.05, -0.66)], r, 12, COPPER)
        for z in (0.55, -0.60):
            m.lathe("rubber", [(0, 0), (0.04, 0), (0.04, 0.02), (0.025, 0.035), (0, 0.035)], (x, 0, z), seg=18)
    for z in (0.60, -0.62):
        vine(m, "steel_satin", [(-0.5, 0.05, z), (0.5, 0.05, z)], r, 12, COPPER)
    for x in (-0.18, 0.18):
        vine(m, "steel_satin", [(x, 0.055, 0.60), (x, 0.055, -0.62)], 0.016, 10, COPPER)
    m.collide((1.2, 1.45, 1.5), (0, 0.725, -0.12))


@piece(far=400, tol=0.004)
def rf_pad_ring(m):
    """Landing mark: nested growth rings in copper with flush lights, 26 x 42 m."""
    e = np.linspace(0, 2 * math.pi, 145)
    for k, w in ((1.0, 0.35), (0.86, 0.14), (0.70, 0.10)):
        f = lambda q: np.column_stack([13 * q * np.cos(e), 21 * q * np.sin(e)])[:-1]
        m.prism("steel_bright", f(k), 0.05, (0, -0.038, 0), holes=[f(k - w / 15)], color="#8A5238", bottom=False)
    for i in range(24):
        a = 2 * math.pi * i / 24
        c = (13.4 * math.cos(a), 0, 21.4 * math.sin(a))
        m.lathe("steel_satin", [(0.19, -0.04), (0.18, 0.012), (0.13, 0.018), (0.125, 0.008)], c, seg=26, color=COPPER)
        m.lathe("lamp_warm" if i % 6 else "lamp_green", [(0.126, 0.008), (0.07, 0.016), (0, 0.018)], c, seg=22, crease=80)


@piece(tol=0.02)
def rf_whisker(m):
    """Listening whiskers, 16 m, growing from one root."""
    m.lathe(SHELL, [(1.25, -0.06), (1.12, 0.05), (0.85, 0.22), (0.72, 0.45), (0.60, 0.55), (0, 0.6)], seg=36, color=BONE_DIM, crease=80)
    for i in range(5):
        a = math.radians(72 * i)
        d = np.array([math.cos(a), 0, math.sin(a)])
        h = 16 - 2.2 * i
        p = smooth_path([d * 0.4, d * 0.9 + [0, h * 0.3, 0], d * 1.9 + [0, h * 0.7, 0], d * 4.0 + [0, h, 0]], 9)
        vine(m, SHELL, p, np.linspace(0.32, 0.05, len(p)), 16, BONE, exact=True)
        m.lathe("steel_satin", [(0.05, -0.12), (0.11, -0.05), (0.12, 0.0), (0.1, 0.02)], p[-1], seg=16, color=COPPER)
        m.sphere("lamp_red" if i % 2 == 0 else "lamp_cool", 0.10, p[-1] + [0, 0.03, 0], 14, 7)
        for k in range(2):  # solid up to where a person could reach
            q = p[2 + 3 * k]
            m.collide((0.72 - 0.1 * k, h * 0.12, 0.72 - 0.1 * k), q, ry(-72 * i))
    m.collide((1.5, 0.55, 1.5), (0, 0.27, 0))


def bells(m, y, reach, size, n=7, step=0.42):
    """Glowing bells on copper threads from a point at height y."""
    m.lathe(SHELL, [(0, -0.162), (0.02, -0.16), (0.10, -0.10), (0.12, 0.0), (0.07, 0.10), (0.04, 0.22)], (0, y, 0), seg=24, color=BONE, crease=80)
    for i in range(n):
        a, d, q = 2.4 * i, (0.35 + 0.17 * i) * reach, y - 0.55 - step * ((i * 3) % n)
        e = np.array([d * math.cos(a), q, d * math.sin(a)])
        vine(m, "steel_satin", [(0, y - 0.02, 0), (e[0] * 0.8, y - 0.05, e[2] * 0.8), e + [0, 0.09 * size, 0]], 0.010, 8, COPPER)
        m.lathe(SHELL, [(0.285 * size, -0.25 * size), (0.30 * size, -0.26 * size), (0.29 * size, -0.2 * size), (0.26 * size, -0.07 * size), (0.16 * size, 0.06 * size), (0.03 * size, 0.10 * size), (0, 0.10 * size)], e, seg=32, color=BONE, crease=80)
        m.lathe(SHELL, [(0.25 * size, -0.09 * size), (0.285 * size, -0.25 * size)], e, seg=32, color=BONE_DIM)
        m.lathe("window_warm", [(0, -0.28 * size), (0.14 * size, -0.255 * size), (0.22 * size, -0.2 * size), (0.272 * size, -0.15 * size)], e, seg=32, crease=80)


@piece(far=250, tol=0.004)
def rf_lantern(m):
    """Hanging lamps for a high roof: the stem starts 8 m above the origin, the bells hang 6 to 9 m below it."""
    m.lathe(SHELL, [(0.16, 7.2), (0.22, 7.6), (0.45, 7.9), (0.8, 8.1)], seg=32, color=BONE, crease=80)
    vine(m, SHELL, [(0, 8.1, 0), (0, 0, 0), (0.05, -3, 0), (0, -5.5, 0)], [0.17, 0.09, 0.05, 0.05], 12, BONE)
    bells(m, -5.6, 1.0, 1.0)


@piece(far=90, tol=0.003)
def rf_lantern_low(m):
    """Hanging lamps for a low roof: root at the origin, the lowest bell 1.25 m below it."""
    m.lathe(SHELL, [(0.03, -0.16), (0.05, -0.08), (0.12, 0.0), (0.22, 0.10)], seg=28, color=BONE, crease=80)
    vine(m, SHELL, [(0, 0.05, 0), (0.01, -0.2, 0), (0, -0.40, 0)], [0.05, 0.028, 0.03], 12, BONE)
    bells(m, -0.42, 0.42, 0.55, 5, 0.10)


# The game leaves rooms undrawn from far off, and takes a piece for part of a room when its own origin lies in one. The
# middle of the spiral does, so the outside of the shell has its origin DEEP metres above: put it that far (times its
# scale) below where it belongs.
DEEP = 60.0
for _n in ("rf_shell_a", "rf_shell_b", "rf_shell_c", "rf_lip", "rf_whisker"):
    KIT.pieces[_n] = Mesh().merge(KIT.pieces[_n], (0, DEEP, 0))
