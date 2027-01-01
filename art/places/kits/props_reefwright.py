"""Grown things: the shapes Reefwright builds with, and the small goods on its shelves and counters.

vine() and surf() are the two ways anything is grown; puck() is a slab of any outline with a shaped edge.
The goods follow props.py: thing(m, at, yaw, ...) stands at `at` with its front to +Z.
"""
import contextlib
import functools
import math

import mapbox_earcut
import numpy as np

from ..kit.mesh import I3, Mesh, _layout, _font, SANS, align_y, rx, ry, rz, smooth_path
from ..kit.screens import PAGES
from . import props
from .props import put

SHELL = "ceramic_bone"
BONE, BONE_DIM, COPPER, DARK = (0.86, 0.83, 0.74), (0.55, 0.54, 0.48), "#C27A52", (0.30, 0.34, 0.36)
INK = "#26282A"

PAGES.update({
    "reefwright_ship": ("BERTH", [("SHELL", 0.92), ("FUEL", 0.64), ("AIR", 0.88), ("SCALES", "2 CRACKED"), ("!RAMP", "DOWN")]),
    "reefwright_fuel": ("FUEL", [("GOURD 1", 0.9), ("GOURD 2", 0.55), ("GOURD 3", 0.2), ("HOSE", "STOWED"), ("!NO FLAME", "10 M")]),
    "reefwright_jobs": ("JOBS", [("GLAZE", "VANTRY"), ("WATER", "SILL"), ("SEED WEED", "ORU"), ("TWO TO HALE", "FARE"), ("!NEW", "4")]),
    "reefwright_contracts": ("CONTRACTS", [("ICE", "30 DAYS"), ("COPPER", "12 DAYS"), ("ESCORT", "HALE"), ("!SIGN BY", "NOON")]),
    "reefwright_help": ("CALL FOR HELP", ["RESCUE LISTENS", "DAY AND NIGHT", ("MAST", "UP"), ("AIR", 0.9), ("!PRESS", "TO CALL")]),
    "reefwright_vitals": ("BED", [("PULSE", "71"), ("BREATH", "14"), ("WARMTH", "36.8"), ("OXYGEN", 0.97)]),
    "reefwright_clinic": ("CLINIC", [("BEDS FREE", "3"), ("WAIT", "10 MIN"), ("BURNS", "BED 2"), ("!NIGHT BELL", "PRESS")]),
    "reefwright_glaze": ("GLAZE", [("HEAT", 0.7), ("CURE", "18 MIN"), ("SCALE 3", "CRACK"), ("!HOT", "WAIT")]),
    "reefwright_traffic": ("TRAFFIC", [("TERN 117", "BERTHED"), ("CONGER 4", "INBOUND"), ("MOUTH", "CLEAR"), ("!HOLD", "1 SHIP")]),
    "reefwright_station": ("SHELL", [("AIR", 0.94), ("WEIGHT", "1.0"), ("POOLS", 0.81), ("POWER", 0.66), ("!CHAMBER 27", "SEALED")]),
    "reefwright_weather": ("STORM WATCH", [("WIND", "14 M/S"), ("DUST", 0.35), ("FRONT", "6 HOURS"), ("!LANDING", "CARE")]),
    "reefwright_relay": ("RELAY", [("LINK A", 0.92), ("LINK B", 0.71), ("QUEUE", "18"), ("!DISH 2", "ICED")]),
    "reefwright_pay": ("TO PAY", [("ITEMS", "0"), ("TOTAL", "0"), "READY"]),
})


# ---------------------------------------------------------------- weight
TOL = None      # while thrift() is on: metres a rounded thing may lie off its true curve


def _keep(p, tol):
    """Which points of a path to keep so that no dropped one lies further than `tol` from the straight line."""
    p = np.asarray(p, float)
    on, todo = np.zeros(len(p), bool), [(0, len(p) - 1)]
    on[[0, -1]] = True
    while todo:
        a, b = todo.pop()
        if b - a < 2:
            continue
        d, q = p[b] - p[a], p[a + 1:b] - p[a]
        t = np.clip(q @ d / max(d @ d, 1e-12), 0, 1)
        e = np.linalg.norm(q - t[:, None] * d, axis=1)
        k = int(e.argmax())
        if e[k] > tol:
            on[a + 1 + k] = True
            todo += [(a, a + 1 + k), (a + 1 + k, b)]
    return on


def _sides(r, seg, tol, least=6):
    """Sides a round thing of radius r needs to stay within `tol`."""
    if seg <= least or r <= tol * 1.5:
        return min(seg, least)
    return int(np.clip(math.ceil(math.pi / math.acos(1 - tol / r)), least, seg))


def _rows(g, colour, tol):
    """Rows of a grid of points (rows first) that can not be left out."""
    n = len(g)
    if n < 3:
        return np.arange(n)
    q = g if colour is None else np.concatenate([g, colour * tol * 14], 2)
    out, a = [0], 0
    while a < n - 1:
        b = a + 1
        while b + 1 < n:
            c = b + 1
            t = np.arange(1, c - a)
            line = q[a] + (q[c] - q[a]) * (t / (c - a))[:, None, None]
            if np.linalg.norm(q[a + 1:c] - line, axis=2).max() > tol:
                break
            b = c
        out.append(b)
        a = b
    return np.array(out)


@contextlib.contextmanager
def thrift(tol=0.0008):
    """Everything drawn meanwhile, shared props too, gets no more sides, rings and bends than keep it within `tol` metres."""
    global TOL
    was = (TOL, Mesh.lathe, Mesh.tube, Mesh.box, Mesh.prism, props._skin)
    TOL = tol
    _, lathe, tube, box, prism, skin = was

    def lathe_(self, mat, profile, at=(0, 0, 0), rot=I3, seg=24, color=1.0, arc=360.0, crease=35.0):
        pr = np.asarray(profile, float)
        if len(pr) > 2:
            pr = pr[_keep(pr, tol * 0.5)]
        n = _sides(float(pr[:, 0].max()), seg, tol) if arc == 360.0 else seg
        return lathe(self, mat, pr, at, rot, n, color, arc, crease)

    def tube_(self, mat, path, r, seg=8, color=1.0, caps=True):
        p = np.asarray(path, float)
        return tube(self, mat, p[_keep(p, tol)], r, _sides(r, seg, tol, 5), color, caps)

    def box_(self, mat, size, at=(0, 0, 0), rot=I3, bevel=0.01, color=1.0, solid=False, skip=""):
        return box(self, mat, size, at, rot, 0 if bevel < tol * 5 else bevel, color, solid, skip)

    def prism_(self, mat, outline, depth, at=(0, 0, 0), rot=I3, holes=(), color=1.0, bottom=True):
        o, fine = np.asarray(outline, float), tol * (0.35 if depth < 0.004 else 1)     # letters keep more of their shape
        thin = lambda r: np.asarray(r, float)[_keep(np.vstack([r, r[:1]]), fine)[:-1]]
        slim = thin(o)
        if len(slim) > 2:
            o, holes = slim, [h for h in map(thin, holes) if len(h) > 2]
        return prism(self, mat, o, depth, at, rot, holes, color, bottom)

    def skin_(m, mat, grid, color, uv):
        g = np.asarray(grid, float)
        ends = np.concatenate([g, g[:1]])
        g = g[_rows(ends, None, tol * 1.5)[:-1]]
        return skin(m, mat, g[:, _rows(g.transpose(1, 0, 2), None, tol * 1.5)], color, uv)
    Mesh.lathe, Mesh.tube, Mesh.box, Mesh.prism, props._skin = lathe_, tube_, box_, prism_, skin_
    try:
        yield
    finally:
        TOL, Mesh.lathe, Mesh.tube, Mesh.box, Mesh.prism, props._skin = was


# ---------------------------------------------------------------- growing
def surf(m, mat, fn, u, v, centre, inward=False, color=1.0, uv=1.0, keep=None, flat=None):
    """Grid surface fn(U, V) -> points. Faces away from centre(U, V), or towards it if `inward`.
    `keep(U, V)` at the middle of each square leaves holes. `flat`: two axes, e.g. (0, 2), to lay the texture by."""
    U, V = np.meshgrid(u, v, indexing="ij")
    g = np.asarray(fn(U, V), float)
    n = np.cross(np.gradient(g, axis=0), np.gradient(g, axis=1))
    n /= np.maximum(np.linalg.norm(n, axis=2, keepdims=True), 1e-9)
    c = np.broadcast_to(np.asarray(centre(U, V) if callable(centre) else centre, float), g.shape)
    s = np.sign(((g - c) * n).sum(2, keepdims=True).sum())
    n = n * (-s if inward else s)
    run = lambda a: np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(g, axis=a), axis=2).mean(1 - a))])
    t = (np.stack(np.meshgrid(run(0), run(1), indexing="ij"), 2) if flat is None else g[..., list(flat)]) * uv
    i, j = np.meshgrid(np.arange(len(u) - 1), np.arange(len(v) - 1), indexing="ij")
    if keep is not None:
        ok = keep((U[:-1, :-1] + U[1:, 1:]) / 2, (V[:-1, :-1] + V[1:, 1:]) / 2)
        i, j = i[ok], j[ok]
    k, o = (i * len(v) + j).ravel(), len(v)
    idx = np.vstack([np.column_stack([k, k + 1, k + o + 1]), np.column_stack([k, k + o + 1, k + o])])
    if callable(color):
        color = np.asarray(color(U, V), float).reshape(-1, 3)
    if TOL and keep is None:
        c = np.broadcast_to(color, (U.size, 3)).reshape(*U.shape, 3) if np.ndim(color) == 2 else None
        a, b = _rows(g, c, TOL), _rows(g.transpose(1, 0, 2), None if c is None else c.transpose(1, 0, 2), TOL)
        g, n, t = (x[a][:, b] for x in (g, n, t))
        color = color if c is None else c[a][:, b].reshape(-1, 3)
        i, j = np.meshgrid(np.arange(len(a) - 1), np.arange(len(b) - 1), indexing="ij")
        k, o = (i * len(b) + j).ravel(), len(b)
        idx = np.vstack([np.column_stack([k, k + 1, k + o + 1]), np.column_stack([k, k + o + 1, k + o])])
    return m.add(mat, g, n, t, idx, color)


def vine(m, mat, path, r, seg=8, color=1.0, exact=False):
    """Tube with a radius for every point, closed at both ends. Few points are joined by a smooth curve and thick
    tubes get more sides, unless `exact` (things only ever seen from a ship)."""
    p = np.asarray(path, float)
    r = np.broadcast_to(np.asarray(r, float), len(p))
    if not exact:
        if 2 < len(p) <= 12:
            q = smooth_path(np.column_stack([p, r]), 5 if len(p) < 7 else 3)
            p, r = q[:, :3], np.maximum(q[:, 3], r.min() * 0.7)
        w = r.max()
        seg = max(seg, 6 if w < 0.01 else 8 if w < 0.025 else 12 if w < 0.08 else 18 if w < 0.25 else 26)
    if TOL:
        k = _keep(np.column_stack([p, r]), TOL)
        p, r, seg = p[k], r[k], _sides(r.max(), seg, TOL, 5)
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
    U, V = np.meshgrid(np.arange(len(p)), a, indexing="ij")
    g = p[U] + r[U][..., None] * (np.cos(V)[..., None] * F[U][..., 0, :] + np.sin(V)[..., None] * F[U][..., 1, :])
    nn = g - p[:, None]
    nn[0], nn[-1] = -t[0], t[-1]
    nn /= np.maximum(np.linalg.norm(nn, axis=2, keepdims=True), 1e-9)
    run = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))])
    uv = np.stack([V * r.max(), np.broadcast_to(run[:, None], V.shape)], 2)
    k = (np.arange(len(p) - 1)[:, None] * (seg + 1) + np.arange(seg)).ravel()
    o = seg + 1
    return m.add(mat, g, nn, uv, np.vstack([np.column_stack([k, k + 1, k + o + 1]), np.column_stack([k, k + o + 1, k + o])]), color)


def wave(x, seed):
    """Smooth wobble, -1..1, for anything grown."""
    g = np.random.default_rng(seed)
    return sum(np.sin(x * f + g.random() * 6.28) / (i + 1.5) for i, f in enumerate((1.0, 2.3, 4.1, 7.7))) / 1.4


def oval(w, d, power=2.0, bend=0.0, n=64):
    """Outline w by d in the XZ plane, squarer as `power` grows, bowed towards +Z in the middle."""
    a = np.linspace(0, 2 * math.pi, n, endpoint=False)
    s = lambda q: np.sign(q) * np.abs(q) ** (2 / power)
    x, z = s(np.cos(a)), s(np.sin(a))
    p = np.column_stack([x * w / 2, z * d / 2 + bend * (1 - x ** 2)])
    return p


def puck(m, mat, outline, prof, at=(0, 0, 0), rot=I3, color=1.0, holes=(), top=True, bottom=True, crease=40):
    """Slab over an XZ outline (no repeated point). prof is [(inset, y), ...] from the bottom edge up."""
    o = np.asarray(outline, float)
    if TOL:
        o = o[_keep(np.vstack([o, o[:1]]), TOL)[:-1]]
        holes = [np.asarray(h, float)[_keep(np.vstack([h, h[:1]]), TOL)[:-1]] for h in holes]
    if np.sum(o[:, 0] * np.roll(o[:, 1], -1) - np.roll(o[:, 0], -1) * o[:, 1]) < 0:
        o = o[::-1]
    e = np.roll(o, -1, 0) - np.roll(o, 1, 0)
    nn = np.column_stack([e[:, 1], -e[:, 0]]) / np.maximum(np.linalg.norm(e, axis=1, keepdims=True), 1e-9)
    at = np.asarray(at, float)
    pr = np.asarray(prof, float)
    q = np.vstack([np.arange(len(o)), np.roll(np.arange(len(o)), -1)]).T
    run = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(o, axis=0), axis=1))])
    d = np.diff(pr, axis=0)
    ln = np.maximum(np.linalg.norm(d, axis=1), 1e-9)
    fn = np.column_stack([d[:, 1], d[:, 0]]) / ln[:, None]          # (outwards, up)
    up = np.concatenate([[0], np.cumsum(ln)])
    ring = lambda k: np.column_stack([o[:, 0] - nn[:, 0] * pr[k, 0], np.full(len(o), pr[k, 1]), o[:, 1] - nn[:, 1] * pr[k, 0]])
    lim = math.cos(math.radians(crease))
    for i in range(len(d)):
        a = b = fn[i]
        if i and fn[i] @ fn[i - 1] > lim:
            a = fn[i] + fn[i - 1]
        if i + 1 < len(d) and fn[i] @ fn[i + 1] > lim:
            b = fn[i] + fn[i + 1]
        P, N, T = [], [], []
        for k, w in ((i, a), (i + 1, b)):
            w = w / np.linalg.norm(w)
            P.append(ring(k))
            N.append(np.column_stack([nn[:, 0] * w[0], np.full(len(o), w[1]), nn[:, 1] * w[0]]))
            T.append(np.column_stack([run, np.full(len(o), -up[k])]))
        L = len(o)
        idx = np.vstack([np.column_stack([q[:, 0], q[:, 1], q[:, 1] + L]), np.column_stack([q[:, 0], q[:, 1] + L, q[:, 0] + L])])
        m.add(mat, np.vstack(P) @ rot.T + at, np.vstack(N) @ rot.T, np.vstack(T), idx, color)
    for on, k, s in ((bottom, 0, -1), (top, len(pr) - 1, 1)):
        if on:
            c = ring(k)
            rings = [c[:, [0, 2]]] + ([np.asarray(h, float) for h in holes] if s > 0 else [])
            p = np.vstack(rings)
            tri = mapbox_earcut.triangulate_float64(p, np.cumsum([len(r) for r in rings]).astype(np.uint32)).reshape(-1, 3)
            m.add(mat, np.column_stack([p[:, 0], np.full(len(p), pr[k, 1]), p[:, 1]]) @ rot.T + at, np.tile([0, s, 0], (len(p), 1)) @ rot.T, p, tri, color)
    return m


UP = rx(90)  # stands a puck on its edge: outline x stays, outline z becomes height (negative), its top faces +Z


def lozenge(h, r=0.01, y=0.0):
    """Profile for puck(): a slab h thick with rounded edges."""
    return [(r, y), (r * 0.3, y + r * 0.3), (0, y + r), (0, y + h - r), (r * 0.3, y + h - r * 0.3), (r, y + h)]


# ---------------------------------------------------------------- screens
def _fit(s, size, room):
    w = _layout(s, SANS, 0.0)[1] / _font(SANS)[2]
    return min(size, room / max(w, 1e-6))


def egg(a, b, n=56, k=1.0):
    e = np.linspace(0, 2 * math.pi, n + 1)
    return np.column_stack([k * a * np.cos(e) * (1 - 0.10 * np.sin(e)), k * b * np.sin(e), 0 * e])


def oval_screen(m, at, a, b, rot=I3, page="reefwright_jobs", back=0.09):
    """Egg-shaped screen in a bone rim, with a domed back. `at` is the middle of the glass, which faces +Z."""
    at, rot = np.asarray(at, float), np.asarray(rot, float)
    e = egg(a, b, 40 if max(a, b) > 0.15 else 28)
    n = len(e) - 1
    P = np.vstack([[0, 0, 0.0], e])
    m.add("screen_page", P @ rot.T + at, np.tile(rot[:, 2], (n + 2, 1)), P[:, :2], [(0, i, i + 1) for i in range(1, n + 1)])
    vine(m, SHELL, e @ rot.T + at - 0.004 * rot[:, 2], 0.10 * min(a, b), 8, BONE, exact=True)
    s = np.linspace(0, 1, 5)
    dome = lambda U, V: np.stack([np.interp(V, np.arange(n + 1), e[:, 0]) * np.cos(U * math.pi / 2), np.interp(V, np.arange(n + 1), e[:, 1]) * np.cos(U * math.pi / 2),
                                  -0.01 - back * np.sin(U * math.pi / 2)], -1) @ rot.T + at
    surf(m, SHELL, dome, s, np.arange(0, n + 1, 2), at, color=BONE_DIM)
    for y in (-0.12, 0.0, 0.12):  # vents
        z = -0.006 - back * math.sqrt(max(0, 1 - (y / b) ** 2))
        vine(m, "steel_dark", np.array([[-0.3 * a, y, z + 0.008 * back / 0.09], [0, y, z], [0.3 * a, y, z + 0.008 * back / 0.09]]) @ rot.T + at, 0.004, 5, exact=True)
    if page not in PAGES:
        return
    title, rows = PAGES[page]
    chord = lambda y: 0.80 * a * math.sqrt(max(0.05, 1 - (y / b) ** 2)) * (1 - 0.1 * y / b)
    spot = lambda x, y, z=0.0025: at + rot @ np.array([x, y, z])
    step = 1.34 * b / (len(rows) + 1.2)
    y = 0.60 * b
    k = _fit(title, step * 0.60, 1.7 * chord(y + step * 0.5))
    m.text("screen_ink", title, k, spot(0, y), rot, 0.0004)
    bar = lambda mat, x0, x1, y0, y1: m.box(mat, (x1 - x0, y1 - y0, 0.0004), spot((x0 + x1) / 2, (y0 + y1) / 2), rot, bevel=0, skip="-x+x-y+y-z")
    bar("screen_ink", -chord(y), chord(y), y - step * 0.30, y - step * 0.26)
    for i, row in enumerate(rows):
        label, value = (row, None) if isinstance(row, str) else row
        y = 0.60 * b - step * (1.15 + i)
        c = min(chord(y - 0.1 * step), chord(y + 0.4 * step))
        mat = "screen_mark" if label.startswith("!") else "screen_ink"
        label = label.lstrip("!")
        if value is None:
            m.text(mat, label, _fit(label, step * 0.44, 1.9 * c), spot(0, y), rot, 0.0004)
            continue
        k = _fit(label, step * 0.44, 1.0 * c)
        if isinstance(value, str):
            k = min(k, _fit(value, step * 0.44, 0.88 * c))
            m.text(mat, value, k, spot(c, y), rot, 0.0004, align="r")
        else:
            bar(mat, 0.12 * c, c, y, y + step * 0.05)
            bar(mat, 0.12 * c, (0.12 + 0.88 * value) * c, y + step * 0.08, y + step * 0.38)
        m.text(mat, label, k, spot(-c, y), rot, 0.0004, align="l")


@put
def keys(m, cols=8, rows=4, pitch=0.028):
    """A pebble keyboard, keys sunk in a shell tray, one amber key."""
    w, d = cols * pitch + 0.05, rows * pitch + 0.045
    puck(m, SHELL, oval(w, d, 5, n=40), lozenge(0.018, 0.006), color=BONE_DIM)
    for i in range(cols):
        for j in range(rows):
            x, z = (i - (cols - 1) / 2) * pitch, (j - (rows - 1) / 2) * pitch
            m.lathe("plastic", [(0.0115, 0.0175), (0.010, 0.0236), (0, 0.0245)], (x, 0, z), seg=7, crease=80,
                    color="#C77A2E" if (i, j) == (cols - 1, rows - 1) else "#2E4246" if (i + j) % 5 else "#46606A")


@put
def reader(m, page="reefwright_pay"):
    """Small screen on a pebble foot, for a counter."""
    m.lathe(SHELL, [(0.075, 0), (0.078, 0.008), (0.05, 0.02), (0.02, 0.05), (0.016, 0.09)], seg=24, color=BONE, crease=80)
    oval_screen(m, (0, 0.165, 0.012), 0.095, 0.115, rx(-16), page, 0.03)


# ---------------------------------------------------------------- goods
@put
def fold(m, n=3, w=0.27, d=0.2, colors=("#46606E", "#8E5A3C", "#C9C0AF", "#5F7A6A"), t=0.034, seed=0):
    """A pile of folded cloth."""
    g = np.random.default_rng(seed)
    for i in range(n):
        a, b = w * (1 - 0.05 * g.random()), d * (1 - 0.06 * g.random())
        r = 0.012
        puck(m, "cloth", oval(a, b, 9, n=16), [(r * 0.8, 0), (0, t * 0.36), (0.007, t * 0.47), (0.001, t * 0.60), (r * 0.8, t)],
             (0.01 * (g.random() - 0.5), i * t, 0.01 * (g.random() - 0.5)), ry(4 * (g.random() - 0.5)), colors[(i + seed) % len(colors)], bottom=i == 0, crease=75)


@put
def roll(m, l=0.3, r=0.06, color="#46606E"):
    """A rolled blanket or bolt of cloth lying along X, tied twice."""
    q = rz(-90)
    m.lathe("cloth", [(0, 0), (r * 0.86, 0), (r, r * 0.16), (r * 1.01, l / 2), (r, l - r * 0.16), (r * 0.86, l), (0, l)], (-l / 2, r, 0), q, 18, color, crease=60)
    for s in (-1, 1):
        a = np.linspace(0.3, 13, 30)  # the turns of the roll, seen at the ends
        c = r * 0.06 * a / 1.0
        vine(m, "cloth", np.column_stack([0 * a + s * (l / 2 + 0.001), r + np.minimum(c, r * 0.8) * np.cos(a), np.minimum(c, r * 0.8) * np.sin(a)]), 0.0022, 4, 0.25, exact=True)
        m.lathe("leather", [(r * 1.005, -0.009), (r * 1.05, -0.007), (r * 1.05, 0.007), (r * 1.005, 0.009)], (s * l * 0.27, r, 0), q, 18)


@put
def bottle(m, color="#2F5A5C", h=0.2, r=0.036, label="#E4DCC8"):
    """Glazed bottle with a stopper on a wire."""
    m.lathe("enamel", [(0, 0), (r * 0.9, 0), (r, 0.006), (r, h * 0.55), (r * 0.8, h * 0.68), (r * 0.42, h * 0.78), (r * 0.38, h * 0.93), (r * 0.48, h * 0.94), (r * 0.48, h * 0.97)], seg=16, color=color, crease=60)
    m.lathe("timber_pale", [(r * 0.34, h * 0.96), (r * 0.36, h * 1.03), (0, h * 1.035)], seg=16)
    if label:
        m.lathe("paper", [(r + 0.0014, h * 0.18), (r + 0.0014, h * 0.46)], seg=16, color=label)
        m.lathe("enamel", [(r + 0.0032, h * 0.37), (r + 0.0032, h * 0.42)], seg=16, color=color)


@put
def dish(m, r=0.12, color="#C9B79A", fill=None):
    """A shell bowl with a scalloped rim, empty or heaped with grain, salt or powder."""
    a = np.linspace(0, 2 * math.pi, 37)
    def f(U, V, k=0.0):
        q = r * U * (1 + 0.05 * U ** 4 * np.cos(9 * V))
        return np.stack([q * np.cos(V), 0.42 * r * U ** 2.4 + 0.012 - k + 0.004 * U ** 4 * np.cos(9 * V), q * np.sin(V)], -1)
    u = np.linspace(0.3, 1, 5)
    surf(m, "enamel", lambda U, V: f(U, V, 0.006), u, a, (0, 1, 0), color=color)
    surf(m, "enamel", f, np.linspace(0, 1, 6), a, (0, 1, 0), True, color=color)
    vine(m, "enamel", f(0 * a + 1, a) - [0, 0.003, 0], 0.0035, 5, color, exact=True)
    m.lathe("enamel", [(r * 0.42, 0), (r * 0.36, 0.02)], seg=24, color=color)
    if fill:
        top = 0.42 * r * 0.78 ** 2.4 + 0.012
        surf(m, "clay", lambda U, V: np.stack([r * 0.78 * U * np.cos(V), top + 0.5 * r * (1 - U ** 1.4) + 0.004 * np.sin(9 * U + 3 * V), r * 0.78 * U * np.sin(V)], -1),
             np.linspace(0, 1, 6), np.linspace(0, 2 * math.pi, 21), (0, -1, 0), color=fill)


@put
def loaves(m, n=4, seed=0):
    """Round weed loaves on a board, one cut."""
    puck(m, "timber_pale", oval(0.36, 0.22, 4, n=36), lozenge(0.016, 0.004))
    g = np.random.default_rng(seed)
    for i in range(n):
        x, z, r = -0.115 + 0.077 * i, 0.045 * (-1) ** i, 0.047 + 0.006 * g.random()
        m.lathe("clay", [(r * 0.8, 0), (r, r * 0.35), (r * 0.86, r * 0.8), (r * 0.45, r * 1.08), (0, r * 1.14)], (x, 0.016, z), seg=18, color=("#8F5E34", "#A56F3E", "#7C5130")[i % 3], crease=80)
        for s in (-0.25, 0.25):
            e = np.linspace(-0.6, 0.6, 5)
            vine(m, "clay", np.column_stack([x + r * s + 0 * e, 0.0165 + r * 1.14 * np.sqrt(np.clip(1 - (s ** 2 + e ** 2) * 0.72, 0.05, 1)), z + r * e]), 0.0022, 4, "#D9BC8C", exact=True)


@put
def hose(m, r=0.13, turns=4, tube=0.011, color="#1F2224"):
    """A coil of hose lying flat, tied, with copper ends."""
    a = np.linspace(0, turns * 2 * math.pi, turns * 20)
    k = np.minimum(a / (2 * math.pi), turns)
    p = np.column_stack([(r - 0.004 * (k % 2)) * np.cos(a), tube + 1.72 * tube * k, (r - 0.004 * (k % 2)) * np.sin(a)])
    vine(m, "rubber", p, tube, 7, exact=True)
    for i, s in ((0, -1), (-1, 1)):
        t = np.array([0, 0, 1.0]) * s
        m.lathe("steel_satin", [(tube, -0.01), (tube * 1.35, -0.006), (tube * 1.35, 0.024), (tube * 0.9, 0.028), (tube * 0.9, 0.045), (0, 0.045)], p[i], align_y(t), 14, COPPER)
    for q in (0.9, 3.0, 5.2):
        c = np.array([r * math.cos(q), 0, r * math.sin(q)])
        e = np.linspace(0, 2 * math.pi, 15)
        h = 1.72 * tube * turns / 2 + tube
        vine(m, "leather", c + np.outer(np.cos(e) * tube * 1.5, [math.cos(q), 0, math.sin(q)]) + np.outer(h + np.sin(e) * (h + 0.003), [0, 1, 0]), 0.0035, 6)


@put
def valve(m, color=COPPER):
    """A spare valve: ribbed body, two flanges and a hand wheel."""
    q = rz(-90)
    m.lathe("steel_satin", [(0, 0), (0.042, 0), (0.042, 0.012), (0.024, 0.016), (0.034, 0.06), (0.024, 0.104), (0.042, 0.108), (0.042, 0.12), (0, 0.12)], (-0.06, 0.042, 0), q, 26, color)
    m.lathe("steel_satin", [(0.016, 0.06), (0.012, 0.115), (0.02, 0.118), (0.02, 0.126), (0, 0.128)], seg=18, color=color)
    e = np.linspace(0, 2 * math.pi, 29)
    vine(m, "enamel", np.column_stack([0.045 * np.cos(e), 0 * e + 0.122, 0.045 * np.sin(e)]), 0.006, 8, "#7E2E22", exact=True)
    for k in range(3):
        a = k * math.pi / 3
        m.rod("enamel", (0.045 * math.cos(a), 0.122, 0.045 * math.sin(a)), (-0.045 * math.cos(a), 0.122, -0.045 * math.sin(a)), 0.004, 8, color="#7E2E22")


@put
def scale_piece(m, w=0.3, l=0.42, crack=True, tone=(0.80, 0.76, 0.67)):
    """One hull scale lying face up: curved, thick-edged, ribbed, some with a crack."""
    def f(U, V, k=0.0):
        q = np.clip(U, 0, 1) ** 0.5
        x = w / 2 * q * np.sign(np.cos(V)) * np.abs(np.cos(V)) ** 0.8
        z = l / 2 * q * np.sign(np.sin(V)) * np.abs(np.sin(V)) ** 0.8
        return np.stack([x, 0.012 + (0.16 * w + 0.05 * l) * (1 - np.clip(U, 0, 1)) - k + 0.0025 * np.cos(x / w * 40), z], -1)
    u, a = np.linspace(0, 1, 7), np.linspace(0, 2 * math.pi, 33)
    surf(m, SHELL, f, u, a, (0, -1, 0), color=tone)
    surf(m, SHELL, lambda U, V: f(U, V, 0.012), u[::2], a, (0, -1, 0), True, color=np.array(tone) * 0.6)
    vine(m, SHELL, f(0 * a + 1, a, 0.006), 0.0065, 6, tone, exact=True)
    if crack:
        x = np.linspace(-0.42, 0.40, 15)
        z = 0.10 * np.sin(x * 9) + 0.05 * np.sin(x * 31)
        y = 0.0125 + 0.16 * w * (1 - (x * 2) ** 2) + 0.05 * l * (1 - (z * 2) ** 2) + 0.0025 * np.cos(x * 40)
        vine(m, "plastic", np.column_stack([x * w, y, z * l]), np.interp(x, [-.42, 0, .4], [0.001, 0.0028, 0.001]), 4, "#1B1714", exact=True)


@put
def balance(m):
    """Two-pan balance in copper, with weights."""
    m.lathe("steel_satin", [(0, 0), (0.075, 0), (0.08, 0.008), (0.03, 0.02), (0.012, 0.05), (0.009, 0.24), (0.016, 0.25), (0, 0.262)], seg=26, color=COPPER, crease=60)
    vine(m, "steel_satin", [(-0.15, 0.236, 0), (-0.07, 0.25, 0), (0, 0.246, 0), (0.07, 0.25, 0), (0.15, 0.236, 0)], 0.006, 8, COPPER)
    for s in (-1, 1):
        x = s * 0.15
        m.lathe("steel_satin", [(0, 0.07), (0.04, 0.073), (0.062, 0.088), (0.060, 0.089), (0.038, 0.077), (0, 0.075)], (x, 0, 0), seg=26, color=COPPER, crease=60)
        for k in range(3):
            a = 2.1 * k + 0.4
            m.rod("steel_satin", (x + 0.06 * math.cos(a), 0.088, 0.06 * math.sin(a)), (x, 0.236, 0), 0.0012, 6)
    for i, r in enumerate((0.016, 0.013, 0.010)):
        m.lathe("steel_satin", [(0, 0), (r, 0), (r, r * 1.5), (r * 0.4, r * 1.7), (r * 0.55, r * 2.1), (0, r * 2.2)], (0.1 + 0.035 * i, 0, 0.075), seg=16)


@put
def case(m, w=0.3, h=0.09, d=0.2, color="#2F5A5C", mark=False):
    """Soft-cornered shell case with a copper clasp; `mark` puts a cross on it."""
    o = oval(w, d, 5, n=28)
    puck(m, "enamel", o, [(0.012, 0), (0.002, 0.004), (0, 0.012), (0, h * 0.56), (0.003, h * 0.57)], color=color, top=False)
    puck(m, "enamel", o, [(0.003, h * 0.57), (0, h * 0.6), (0, h - 0.014), (0.004, h - 0.004), (0.016, h)], color=color, bottom=False)
    for x in (-0.28 * w, 0.28 * w):
        m.box("steel_satin", (0.026, 0.034, 0.006), (x, h * 0.58, d / 2 * 0.985), bevel=0.002, color=COPPER)
    if mark:
        for a, b in ((0.018, 0.062), (0.062, 0.018)):
            m.box("enamel", (a, 0.0012, b), (0, h + 0.0004, 0), bevel=0, color="#E9E4D8")


@put
def spool(m, color=COPPER, r=0.05, h=0.09):
    """Spool of wire or thread, standing."""
    m.lathe("timber_pale", [(0, 0), (r, 0), (r, 0.009), (r * 0.8, 0.011)], seg=24)
    n = 6
    pr = [(r * 0.8 + 0.0028 * abs(math.sin(k * math.pi / 2)), 0.011 + (h - 0.022) * k / (2 * n)) for k in range(2 * n + 1)]
    m.lathe("steel_satin", pr, seg=18, color=color, crease=80)
    m.lathe("timber_pale", [(r * 0.8, h - 0.011), (r, h - 0.009), (r, h), (0.012, h), (0.012, h - 0.02)], seg=24)


@put
def bandages(m, n=5):
    """A little stack of rolled dressings."""
    for i in range(n):
        x, y = ((i % 3) - 1) * 0.052 + 0.026 * (i // 3), 0.025 + 0.044 * (i // 3)
        m.lathe("cloth", [(0.007, 0.0), (0.012, 0.002), (0.018, 0.0), (0.0235, 0.002), (0.025, 0.004), (0.025, 0.066), (0.0235, 0.07), (0.018, 0.068), (0.012, 0.07), (0.007, 0.068)], (x, y, -0.035), rx(90), 16, "#DDD6C6", crease=70)


@put
def pot(m, r=0.045, h=0.1, color="#A9794E", brush=False):
    """Open glaze pot with drips; `brush` stands one in it."""
    m.lathe("enamel", [(0, 0), (r * 0.8, 0), (r, h * 0.2), (r * 1.04, h * 0.6), (r * 0.86, h * 0.9), (r * 0.96, h), (r * 0.9, h * 1.01), (r * 0.8, h * 0.9)], seg=26, color="#CFC6B2", crease=60)
    m.lathe("enamel", [(r * 0.85, h * 0.82), (0, h * 0.82)], seg=22, color=color)
    for a in (0.4, 1.3, 3.0, 4.4):
        L = h * (0.25 + 0.2 * math.sin(a * 5) ** 2)
        c = np.array([math.cos(a), 0, math.sin(a)])
        vine(m, "enamel", [c * r * 0.93 + [0, h * 0.985, 0], c * r * 0.93 + [0, h * 0.93, 0], c * r * 1.0 + [0, h * 0.8, 0], c * r * 1.03 + [0, h * 0.95 - L, 0]], [0.004, 0.0035, 0.003, 0.005], 6, color)
    if brush:
        a, b = np.array([0.01, h * 0.45, 0.0]), np.array([-r * 1.1, h * 2.1, -r * 0.4])
        m.rod("timber_pale", a * 0.4 + b * 0.6 * 0 + (b - a) * 0.3 + a * 0.6, b, 0.005, 10, caps=True)
        m.rod("steel_satin", a, a + (b - a) * 0.35, 0.007, 12, caps=True, color=COPPER)


@functools.lru_cache(None)
def _gear(name):
    from ..kit.borrow import gear
    return gear(name)


# what stands in one shelf cell, 0.32 wide and 0.26 deep: each entry fills one cell
def _cell_food(m, k, at, g):
    a = lambda x, z=0.0: np.array(at) + [x, 0, z]
    c = ["#C9A36A", "#7E4A2E", "#5F6E3A", "#B9A58A"]
    if k % 6 == 0:
        for i in (-1, 1):
            props.jar(m, a(i * 0.075, 0.02), 10 * i, ("TEA", "SALT", "RICE", "DULSE")[(k + i) % 4], c[(k + i) % 4], glass=False, glaze=("#A9794E", "#5E7F80", "#8A5238")[(k + i) % 3])
    elif k % 6 == 1:
        for i, y in enumerate((0, 0.016, 0.032)):
            props.plate(m, a(-0.02, 0.0) + [0, y, 0], 0, "#CFC8BA" if i % 2 else "#B9C4BE")
        props.mug(m, a(-0.02, 0) + [0, 0.040, 0], 30 + 40 * k, "#7E9A94")
    elif k % 6 == 2:
        for i, h in enumerate((0.2, 0.17, 0.21)):
            bottle(m, a(-0.09 + 0.09 * i, 0.015 * (i % 2)), 0, ("#2F5A5C", "#6E4A2C", "#5F6E3A")[i], h, 0.034)
    elif k % 6 == 3:
        loaves(m, a(0, 0.01), 0, 4, k, scale=0.85)
    elif k % 6 == 4:
        dish(m, a(-0.07), 0, 0.075, "#C9B79A", c[k % 4])
        dish(m, a(0.085, 0.02), 20, 0.066, "#9DB0A8", c[(k + 1) % 4])
    else:
        for i in (-1, 1):
            props.tin(m, a(i * 0.07), -12 * i, ("#9A5A3A", "#2F5A5C")[(i + 1) // 2], ("KELP", "BEANS")[(i + 1) // 2], 0.045, 0.1)


def _cell_parts(m, k, at, g):
    a = lambda x, z=0.0: np.array(at) + [x, 0, z]
    if k % 6 == 0:
        valve(m, a(-0.06), 15)
        valve(m, a(0.09, 0.03), 80, scale=0.7)
    elif k % 6 == 1:
        hose(m, a(0), 0, 0.118, 4, 0.0105)
    elif k % 6 == 2:
        for i in (-1, 1):
            props.tin(m, a(i * 0.068), 8 * i, ("#5E7F80", "#B0713F")[(i + 1) // 2], ("GLAZE", "SEAL")[(i + 1) // 2], 0.05, 0.12)
    elif k % 6 == 3:
        for i in range(3):
            spool(m, a(-0.095 + 0.095 * i, 0.02 * (i % 2)), 0, (COPPER, "#A3A7A9", "#D9C9A0")[i], 0.043, 0.085)
    elif k % 6 == 4:
        for i in range(3):
            scale_piece(m, a(0.01 * i, 0) + [0, 0.028 * i, 0], 6 * i, 0.24, 0.24, False, (0.80 - 0.05 * i, 0.76, 0.67))
    else:
        case(m, a(0), 0, 0.27, 0.1, 0.2, "#7A5C43")
        props.spanner(m, a(0, 0.05) + [0, 0.1, 0], 12, 0.2)


def _cell_cloth(m, k, at, g):
    a = lambda x, z=0.0: np.array(at) + [x, 0, z]
    if k % 4 == 0:
        fold(m, a(0), 0, 5, 0.28, 0.22, seed=k)
    elif k % 4 == 1:
        for x, y in ((-0.068, 0), (0.068, 0), (0, 0.112)):
            roll(m, a(x, 0) + [0, y, 0], 90, 0.23, 0.063, ("#8E5A3C", "#46606E", "#C9C0AF")[int(k + y * 10) % 3])
    elif k % 4 == 2:
        fold(m, a(0), 0, 3, 0.28, 0.22, ("#5F7A6A", "#C9C0AF", "#A5452E"), seed=k)
        spool(m, a(-0.06) + [0, 0.102, 0], 0, "#C9A36A", 0.03, 0.06)
        spool(m, a(0.05, 0.02) + [0, 0.102, 0], 0, "#46606E", 0.03, 0.06)
    else:
        case(m, a(0), 0, 0.28, 0.11, 0.21, "#8E5A3C")
        fold(m, a(0) + [0, 0.11, 0], 0, 2, 0.22, 0.17, seed=k)


def _cell_clinic(m, k, at, g):
    a = lambda x, z=0.0: np.array(at) + [x, 0, z]
    if k % 5 == 0:
        fold(m, a(0), 0, 6, 0.28, 0.22, ("#DDD6C6", "#C9D6D2"), seed=k)
    elif k % 5 == 1:
        for i in range(3):
            bottle(m, a(-0.09 + 0.09 * i, 0.02 * (i % 2)), 0, ("#6E4A2C", "#46606E", "#DDE3DD")[i], (0.17, 0.2, 0.15)[i], 0.034)
    elif k % 5 == 2:
        case(m, a(0), 0, 0.28, 0.1, 0.2, "#7E2E22", True)
        case(m, a(0) + [0, 0.102, 0], 5, 0.22, 0.07, 0.16, "#D8D3C6", False)
    elif k % 5 == 3:
        bandages(m, a(0), 0)
    else:
        for i in (-1, 1):
            props.jar(m, a(i * 0.07, 0.01), 0, ("SALVE", "SWABS")[(i + 1) // 2], glass=False, glaze=("#C9D6D2", "#5E7F80")[(i + 1) // 2])


LABELS = {"home": ("LINEN", "LAMPS", "TWINE", "SOAP"), "food": ("DULSE", "FLOUR", "BEANS", "SALT"), "parts": ("SEALS", "VALVES", "HOSE", "WIRE"),
          "cloth": ("BOOTS", "GLOVES", "THREAD", "LININGS"), "clinic": ("GAUZE", "SPLINTS", "SWABS", "MASKS")}


def label(theme, k):
    """A word for the k-th box on a shelf that holds this kind of thing."""
    words = LABELS.get(theme, LABELS["home"])
    return words[k % len(words)]


def _boxed(m, k, at, theme="home"):
    if k % 2:
        props.carton(m, at, 3, (0.27, 0.2, 0.2), label=label(theme, k), seed=k)
    else:
        props.tote(m, at, -2, (0.28, 0.2, 0.22), ("#2F5A5C", "#7E5A3A", "#46606E")[k % 3], label(theme, k))


def _cell_home(m, k, at, g):
    return (_cell_cloth, _cell_food, _cell_parts, _cell_food, _cell_cloth, _cell_clinic)[k % 6](m, k * 5 + 3, at, g)


CELLS = {"food": _cell_food, "parts": _cell_parts, "cloth": _cell_cloth, "clinic": _cell_clinic, "home": _cell_home}


# ---------------------------------------------------------------- sea life
def coral(m, at, h=0.5, seed=0, color="#A8603F", mat="clay"):
    """Branching coral: a trunk that forks three times, with pale blunt tips."""
    g = np.random.default_rng(seed)

    def grow(p, d, L, r, n):
        q = p + d * L * 0.5 + 0.12 * L * (g.random(3) - 0.5)
        e = p + d * L
        vine(m, mat, smooth_path([p, q, e], 2), np.linspace(r, r * 0.74, 5), 6, color, exact=True)
        if n == 0:
            m.sphere(mat, r * 0.95, e, 6, 4, color="#D9B79A")
            return
        s = g.random() * 6.28
        for i in range(2 if n > 1 else 3):
            a = s + i * 6.28 / (2 if n > 1 else 3)
            t = d + 0.62 * np.array([math.cos(a), 0.15, math.sin(a)])
            grow(e, t / np.linalg.norm(t), L * (0.68 + 0.14 * g.random()), r * 0.74, n - 1)
    grow(np.asarray(at, float), np.array([0.05, 1, 0.03]) / np.linalg.norm([0.05, 1, 0.03]), h * 0.36, h * 0.075, 3)


def brain(m, at, r=0.2, seed=0, color="#C9A27C"):
    """A dome of brain coral, all winding grooves."""
    at = np.asarray(at, float)
    def bump(U, V):
        return np.sin(U * 15 + 2.2 * np.sin(V * 3 + seed) + 1.6 * np.sin(V * 5 - U * 4))
    f = lambda U, V: at + np.stack([np.sin(U) * np.cos(V), 0.72 * np.cos(U), np.sin(U) * np.sin(V)], -1) * (r * (1 + 0.035 * bump(U, V)))[..., None]
    from ..kit.mesh import _rgb
    surf(m, "clay", f, np.linspace(0, 1.75, 14), np.linspace(0, 2 * math.pi, 37), at, color=lambda U, V: (0.72 + 0.28 * bump(U, V))[..., None] * _rgb(color))


def tubes(m, at, h=0.35, seed=0, color="#7E4A52"):
    """A clump of open tube sponges."""
    g = np.random.default_rng(seed)
    for i in range(6):
        a, d = g.random() * 6.28, 0.10 * h * 2 * math.sqrt(i / 6)
        L, r = h * (0.55 + 0.45 * g.random()), 0.10 * h * (0.8 + 0.5 * g.random())
        q = rx(14 * (g.random() - 0.5)) @ rz(24 * (g.random() - 0.5))
        m.lathe("clay", [(0, 0), (r * 0.7, 0), (r * 0.9, L * 0.4), (r * 1.1, L * 0.85), (r * 1.12, L * 0.97), (r * 0.95, L), (r * 0.78, L * 0.95), (r * 0.7, L * 0.6), (0, L * 0.55)],
                np.asarray(at, float) + [d * math.cos(a), 0, d * math.sin(a)], q, 16, color, crease=70)


def blade(m, foot, h, w, lean, yaw, wind=0.0, curl=1.0, tone=1.0, n=9, mat="foliage"):
    """One long leaf with a folded middle and rippled edges, bending over at the tip."""
    foot = np.asarray(foot, float)
    d, s = np.array([math.sin(yaw), 0, math.cos(yaw)]), np.array([math.cos(yaw), 0, -math.sin(yaw)])
    def f(U, V):
        b = lean * U ** 1.8
        y = h * (U - 0.22 * curl * U ** 3)
        side = V * w * np.sin(0.32 + 2.7 * U) ** 0.8
        p = foot + b[..., None] * d + side[..., None] * s
        p[..., 1] += y + np.abs(V) * w * 0.35 + 0.10 * w * V * np.sin(U * 17 + wind)
        return p + (0.10 * h * U * np.sin(U * 5 + wind))[..., None] * s
    surf(m, mat, f, np.linspace(0, 1, n), np.array([-1.0, 0.0, 1.0]), foot - 9 * d + [0, 3, 0], True,
         color=lambda U, V: ((0.62 + 0.38 * U) * (0.82 + 0.25 * np.abs(V)))[..., None] * np.broadcast_to(np.asarray(tone, float), 3))
