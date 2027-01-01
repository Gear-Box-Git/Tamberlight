"""What people hang, grow and keep in Reefwright rooms: things made for one room, drawn into the place's own model.

Walls are curved here, so whatever hangs on one is built flat and then laid on it:
    flat = Mesh(); pegs(flat, (0, 1.9), ["coat", "bag"]); wall.lay(room, flat)
In flat space x runs to the right as you face the wall, y is height above the floor and z comes out of the wall.
    Tube(deg, side)            the wall of the spiral at an angle, side 1 outside, -1 inside
    Across(deg, r, w, h, t)    the wall between two rooms, x measured from the middle of its doorway
    Dome(fn, H, a)             the wall of a round house from reefwright_ground.dome()
Things that stand on the floor have their front to +Z and are merged like any other mesh.
"""
import contextlib
import math

import numpy as np
from scipy.interpolate import LinearNDInterpolator

from ..kit.mesh import I3, Mesh, _rgb, align_y, rx, ry, rz, smooth_path
from . import props
from . import props_reefwright as pr
from . import reefwright as rf
from .props_reefwright import (BONE, BONE_DIM, CELLS, COPPER, INK, SHELL, UP, blade, bottle, coral, fold, hose, lozenge, oval, pot, puck, roll, scale_piece, spool, surf, thrift, valve, vine)
from .reefwright import LIFT, STEP, TH, radius, skin_at, spot

CLOTHS = ("#46606E", "#8E5A3C", "#C9C0AF", "#5F7A6A", "#A5452E", "#B08A4A", "#3E4A58")
SEA, RUST, SAND, WEED, INDIGO = "#3F6A70", "#9A4E34", "#C9B58E", "#66754A", "#36445C"


# ---------------------------------------------------------------- walls
class Wall:
    """A wall as a function base(x, y) -> points. Subclasses give base(); the side of the room is `inside`, a point in it."""
    flip = 1

    def _turn(self, inside):
        p, q = self.at(0, 1.4), self.at(0, 1.4, 1.0)
        if (q - p) @ (np.asarray(inside, float) - p) < 0:
            self.flip = -1

    def frame(self, x, y):
        """(point, along, up, out) of the wall at x, y."""
        x, y = np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float))
        s, e = self.flip, 0.02
        p = self.base(s * x, y)
        a = self.base(s * x + e, y) - self.base(s * x - e, y)
        b = self.base(s * x, y + e) - self.base(s * x, y - e)
        a, b = (v / np.linalg.norm(v, axis=-1, keepdims=True) for v in (a * s, b))
        n = np.cross(a, b)
        return p, a, b, n / np.linalg.norm(n, axis=-1, keepdims=True)

    def at(self, x, y, out=0.0):
        p, _, _, n = self.frame(x, y)
        return p + n * np.asarray(out, float)[..., None]

    def lay(self, m, flat, x=0.0, y=0.0):
        """Merge a mesh built in flat space into `m`, bent to lie on the wall, moved along by x and y."""
        for mat, parts in flat.parts.items():
            for p, n, uv, c, i in parts:
                o, a, b, k = self.frame(p[:, 0] + x, p[:, 1] + y)
                q = n[:, :1] * a + n[:, 1:2] * b + n[:, 2:] * k
                m.parts.setdefault(mat, []).append((o + k * p[:, 2:], q / np.maximum(np.linalg.norm(q, axis=1, keepdims=True), 1e-9), uv, c, i))
        for c, h, r in flat.col:
            o, a, b, k = (v[0] for v in self.frame(c[:1] + x, c[1:2] + y))
            m.col.append((o + k * c[2], h, np.column_stack([a, np.cross(k, a), k]) @ r))
        return m

    def fix(self, m, flat):
        """Merge a mesh built in flat space as it is, unbent: boards, shelves and basins. It stands off as far as the wall bulges behind it."""
        lo, hi = flat.bounds()
        x, y = (lo[0] + hi[0]) / 2, (max(lo[1], 0.05) + hi[1]) / 2
        o, a, _, n = self.frame(x, y)
        n = n * [1, 0, 1]
        n /= np.linalg.norm(n)
        b = np.array([0, 1.0, 0])
        a = np.cross(b, n)
        X, Y = np.meshgrid(np.linspace(lo[0], hi[0], 7), np.linspace(max(lo[1], 0.05), hi[1], 5))
        k = ((self.at(X.ravel(), Y.ravel()) - o) @ n).max()
        rot = np.column_stack([a, b, n])
        at = o + n * (k - 0.004) - rot @ [x, y, 0]
        for mat, parts in flat.parts.items():      # what reaches back past z = -0.05 is a root: it goes on until it is in the wall
            for p, nn, uv, c, i in parts:
                q = p @ rot.T + at
                deep = p[:, 2] < -0.05
                if deep.any():
                    q[deep] = self.at(p[deep, 0], p[deep, 1], -0.04)
                m.parts.setdefault(mat, []).append((q, nn @ rot.T, uv, c, i))
        m.col += [(rot @ c + at, h, rot @ r) for c, h, r in flat.col]
        return m

    def stand(self, x, out):
        """(floor point, yaw) for furniture with its back to the wall, `out` metres from where wall and floor meet."""
        p, _, _, n = self.frame(x, 0.05)
        n = n * [1, 0, 1]
        n /= np.linalg.norm(n)
        return p * [1, 0, 1] + n * out, math.degrees(math.atan2(n[0], n[2]))


class Tube(Wall):
    """Wall of the spiral, as skin() draws it."""

    def __init__(self, deg, side, kind="hall"):
        self.th, self.side, self.kind = math.radians(deg), side, kind
        R, r = radius(deg)
        self.R = R + side * rf.FLOOR_W * r
        self._turn(spot(deg, 0, 1.4))

    def base(self, x, y):
        th = self.th + x / self.R
        R = rf.R0 * np.exp(-rf.B * th)
        ph = np.arcsin(np.clip(y / (rf.K * R) - LIFT, -1, 1))
        ph = ph if self.side > 0 else math.pi - ph
        a = th % TH
        if self.kind == "harbour":
            rho = 1.0 - 0.016 * (1 - (a / TH * 4) % 1) ** 3 + 0.004 * rf._wave(ph * 6 + a * 4, 6)
        else:
            rho = 1.0 + 0.008 * np.sin(ph * 9 + 3 * np.sin(a * 12)) + 0.008 * np.sin(a / TH * math.pi)
        return skin_at(th, ph, rho)


class Across(Wall):
    """A septum() and the side of it you look at: 1 from nearer the mouth, -1 from further in."""

    def __init__(self, deg, w, h, t, seed, side):
        self.deg, self.side = deg, side
        r = radius(deg)[1]
        H, O = rf.rays(r, w, h, seed)
        U, V = np.meshgrid(np.linspace(0, 1, 19) ** 1.4, np.arange(33), indexing="ij")
        q = H[V] * (1 - U[..., None]) + O[V] * U[..., None]
        z = rf.hollow(r, t, side, U, V)
        self.z = LinearNDInterpolator(q.reshape(-1, 2), z.ravel())
        self.t = t
        self._turn(spot(deg) + ry(deg)[:, 2] * side * 3 + [0, 1.4, 0])

    def base(self, x, y):
        z = self.z(x, np.maximum(y, 0.03))
        z = np.where(np.isnan(z), self.side * self.t / 2, z)
        return spot(self.deg) + np.stack([x, y, z], -1) @ ry(self.deg).T


class Dome(Wall):
    """Inside of a dome() of height H at angle a. `back`: its middle; `doors`: its door_hole()s. The wall is taken as
    crust() draws it, in flats of five degrees, because a deep flute stands off those by a hand's breadth."""

    def __init__(self, fn, H, a, back=(0, 0, 0), doors=()):
        self.s = next(s for s in range(-180, 180, 2) if all((d[2] - 1 - s) // 360 == (d[3] + 1 - s) // 360 for d in doors))
        self.fn, self.H, self.a, self.y0 = fn, H, a, back[1]
        d = np.linalg.norm(fn(np.array(0.1), np.array(a + 1.0)) - fn(np.array(0.1), np.array(a - 1.0))) / 2
        self.per = 1 / d
        self._turn(np.asarray(back, float) + [0, 1.4, 0])

    def base(self, x, y):
        u = np.arcsin(np.clip((y - self.y0) / self.H, 0, 0.999)) / (math.pi / 2)
        v = (self.a + x * self.per - self.s) / 5
        k = np.floor(v)
        f = (v - k)[..., None]
        return self.fn(u, self.s + 5 * k) * (1 - f) + self.fn(u, self.s + 5 * k + 5) * f


# ---------------------------------------------------------------- on walls (flat space)
@contextlib.contextmanager
def bends():
    """Long straight things drawn meanwhile keep all their points under thrift(), for they will be bent to a wall."""
    was, pr.TOL = pr.TOL, None
    try:
        yield
    finally:
        pr.TOL = was


def hoop(m, mat, P, r, seg=6, color=1.0):
    """A ring of round stuff through the points P, which end where they begin, without a join."""
    P = np.asarray(P, float)[:-1]
    t = np.roll(P, -1, 0) - np.roll(P, 1, 0)
    t /= np.linalg.norm(t, axis=1, keepdims=True)
    a = P - P.mean(0)
    a -= t * (a * t).sum(1, keepdims=True)
    a /= np.linalg.norm(a, axis=1, keepdims=True)
    b = np.cross(t, a)
    V = np.linspace(0, 2 * math.pi, seg + 1)[:-1]
    n = a[:, None] * np.cos(V)[None, :, None] + b[:, None] * np.sin(V)[None, :, None]
    i, j = (k.ravel() for k in np.meshgrid(np.arange(len(P)), np.arange(seg), indexing="ij"))
    k = lambda u, v: (u % len(P)) * seg + v % seg
    idx = np.vstack([np.column_stack([k(i, j), k(i, j + 1), k(i + 1, j + 1)]), np.column_stack([k(i, j), k(i + 1, j + 1), k(i + 1, j)])])
    return m.add(mat, (P[:, None] + n * r).reshape(-1, 3), n.reshape(-1, 3), np.column_stack([i * 0.05, j * 0.02]), idx, color)


def cord(m, a, b, sag=0.0, r=0.004, mat="leather", color=1.0):
    a, b = np.asarray(a, float), np.asarray(b, float)
    t = np.linspace(0, 1, 9)
    p = a + (b - a) * t[:, None]
    p[:, 1] -= sag * 4 * t * (1 - t)
    with bends():
        return vine(m, mat, p, r, 5, color, exact=True)


def coat(m, x, y, color, l=0.95, w=0.25, seed=0):
    """A long coat hung by its loop from a peg at x, y."""
    g = np.random.default_rng(seed)
    q, c = g.random(3) * 6, np.array(_rgb(color))

    def f(U, V):  # U from the collar to the hem, V across the front from edge to edge
        half = np.interp(U, [0, 0.05, 0.13, 0.5, 1], [0.055, 0.10, w * 0.80, w * 0.86, w])
        deep = np.interp(U, [0, 0.06, 0.2, 1], [0.05, 0.07, 0.085, 0.075])
        folds = np.clip(U - 0.15, 0, 1) * (0.022 * np.sin(V * 11 + q[0]) + 0.012 * np.sin(V * 23 + q[1]))
        return np.stack([x + half * np.sin(V * math.pi / 2) + 0.01 * np.sin(U * 5 + q[2]), y + 0.015 - l * U - 0.05 * np.abs(V) * np.clip(1 - U * 6, 0, 1),
                         0.012 + deep * np.cos(V * math.pi / 2) ** 0.7 + folds * np.cos(V * math.pi / 2)], -1)
    surf(m, "cloth", f, np.linspace(0, 1, 15), np.linspace(-1, 1, 29), (x, y - l / 2, -1), color=lambda U, V: (0.86 + 0.14 * np.sin(V * 11 + q[0]))[..., None] * c)
    for s in (-1, 1):  # sleeves
        vine(m, "cloth", [(x + s * w * 0.60, y - 0.115, 0.06), (x + s * w * 0.95, y - 0.22, 0.075), (x + s * (w * 1.02), y - 0.45, 0.072), (x + s * w * 0.98, y - 0.66, 0.08)], [0.055, 0.058, 0.05, 0.047], 10, c * 0.92)
        vine(m, "cloth", [(x + s * w * 0.98, y - 0.64, 0.079), (x + s * w * 0.98, y - 0.67, 0.08)], 0.050, 10, c * 0.6, exact=True)
        k = f(np.array([0.60, 0.60]), np.array([s * 0.32, s * 0.72])) + [0, 0, 0.006]
        vine(m, "cloth", k, 0.008, 5, c * 0.6, exact=True)
    u = np.linspace(0.03, 1, 12)
    vine(m, "cloth", f(u, 0 * u + 0.05) + [0, 0, 0.002], 0.006, 5, c * 0.55, exact=True)  # where it closes
    for k in np.linspace(0.18, 0.62, 4):
        m.lathe("steel_satin", [(0.011, -0.004), (0.011, 0.003), (0, 0.005)], f(np.array(k), np.array(-0.06)) + [0, 0, 0.004], rx(90), 9, COPPER)
    v = np.linspace(-1, 1, 9)
    vine(m, "cloth", f(0 * v + 0.02, v) + [0, 0.005, 0.002], 0.021, 7, c * 0.72, exact=True)  # collar
    cord(m, (x - 0.02, y + 0.01, 0.045), (x + 0.02, y + 0.01, 0.045), -0.03, 0.004)


def bag(m, x, y, color, s=1.0):
    """A canvas bag on a long strap."""
    c = np.array(_rgb(color))
    top = y - 0.34 * s
    b = Mesh()
    props.cushion(b, (0, 0, 0), 0, (0.34 * s, 0.11, 0.26 * s), "cloth", color, 0.03, 0.0, seed=int(s * 10), pipe_color="#2E2A26")
    m.merge(b, (x, top - 0.13 * s, 0.012), rx(90))
    fl = lambda U, V: np.stack([x + 0.172 * s * V, top + 0.012 - 0.15 * s * U, 0.137 + 0.012 * np.sin(U * 3) - 0.02 * V ** 2], -1)
    surf(m, "leather", fl, np.linspace(0, 1, 5), np.linspace(-1, 1, 7), (x, top, -1), color=0.9)
    m.box("steel_satin", (0.03, 0.025, 0.006), (x, top - 0.13 * s, 0.146), bevel=0.002, color=COPPER)
    for e in (-1, 1):
        vine(m, "leather", [(x + e * 0.165 * s, top - 0.05, 0.07), (x + e * 0.15 * s, top + 0.08, 0.06), (x + e * 0.02, y + 0.012, 0.05)], 0.009, 6, c * 0 + 0.8)


def hat(m, x, y, color):
    """Broad sun hat hung on its crown."""
    q = rx(78)
    m.lathe("cloth", [(0.19, 0.0), (0.185, 0.008), (0.10, 0.018), (0.088, 0.03), (0.08, 0.10), (0.05, 0.125), (0, 0.13)], (x, y - 0.10, 0.03), q, 26, color, crease=80)
    m.lathe("leather", [(0.092, 0.024), (0.0895, 0.046)], (x, y - 0.10, 0.03), q, 26)


def scarf(m, x, y, color, l=0.7):
    for s, k in ((-1, 1.0), (1, 0.8)):
        f = lambda U, V: np.stack([x + s * 0.035 + 0.055 * V + 0.01 * np.sin(U * 6 + s), y + 0.005 - l * k * U, 0.05 + 0.014 * np.sin(V * 5 + U * 4) + 0.01 * s], -1)
        stripe = lambda U, V: np.where((U > 0.82) & (U < 0.90), 0.5, 1.0)[..., None] * np.array(_rgb(color))
        surf(m, "cloth", f, np.linspace(0, 1, 18), np.linspace(-1, 1, 7), (x, y - 0.3, -1), color=stripe)
        for v in np.linspace(-0.9, 0.9, 7):
            e = f(np.array(1.0), np.array(v))
            m.rod("cloth", e + [0, 0.02, 0], e - [0, 0.045, 0.002], 0.0028, 4, color=color)


def flask(m, x, y, color):
    """Water flask on a cord."""
    c = (x, y - 0.42, 0.07)
    m.lathe("enamel", [(0, 0), (0.055, 0.0), (0.066, 0.02), (0.07, 0.10), (0.06, 0.17), (0.026, 0.20), (0.026, 0.225)], c, seg=20, color=color, crease=70)
    m.lathe("steel_satin", [(0.03, 0.22), (0.03, 0.25), (0, 0.255)], c, seg=14, color=COPPER)
    for s in (-1, 1):
        cord(m, (x + s * 0.06, y - 0.27, 0.07), (x + s * 0.008, y + 0.01, 0.045), 0, 0.005)
    vine(m, "leather", [(x + 0.07 * math.cos(a), y - 0.27, 0.07 + 0.07 * math.sin(a)) for a in np.linspace(0, 6.2832, 17)], 0.006, 5, exact=True)


WORN = {"coat": coat, "bag": bag, "hat": hat, "scarf": scarf, "flask": flask}


def pegs(m, x, y, things, gap=0.42):
    """A grown peg rail; `things` are (kind, colour) or None for an empty peg."""
    n = len(things)
    L = gap * (n - 1) + 0.34
    with bends():
        vine(m, SHELL, smooth_path([(x - L / 2, y + 0.03, -0.055, 0.02), (x - L / 2 + 0.06, y + 0.035, 0.012, 0.04), (x, y + 0.045, 0.016, 0.045), (x + L / 2 - 0.06, y + 0.035, 0.012, 0.04), (x + L / 2, y + 0.03, -0.055, 0.02)], 4)[:, :3], 0.042, 8, BONE, exact=True)
    for i, t in enumerate(things):
        X = x + gap * (i - (n - 1) / 2)
        vine(m, "steel_satin", [(X, y + 0.025, 0.03), (X, y + 0.012, 0.085), (X, y + 0.045, 0.115)], [0.011, 0.009, 0.012], 8, COPPER)
        if t:
            WORN[t[0]](m, X, y, *t[1:])
    return m


def hanging(m, x, y, w, h, ground=INDIGO, scales=(SEA, SAND, RUST), kind="scales", seed=0):
    """A woven hanging on a copper rod, its top at y: rows of shell scales, waves, or a moon over water."""
    g = np.random.default_rng(seed)
    X = np.linspace(x - w / 2 - 0.09, x + w / 2 + 0.09, 9)
    with bends():
        vine(m, "steel_satin", np.column_stack([X, 0 * X + y, 0 * X + 0.045]), 0.011, 7, COPPER, exact=True)
    for s in (-1, 1):
        m.sphere("steel_satin", 0.02, (x + s * (w / 2 + 0.10), y, 0.045), 10, 6, color=COPPER)
        vine(m, SHELL, [(x + s * (w / 2 + 0.04), y + 0.05, -0.06), (x + s * (w / 2 + 0.04), y + 0.03, 0.03), (x + s * (w / 2 + 0.04), y - 0.012, 0.048)], [0.035, 0.025, 0.017], 9, BONE)
    z = lambda X, Y: 0.034 + 0.008 * np.sin((X - x) * 7 / max(w, 0.6) + seed) * (y - Y) / h
    surf(m, "cloth", lambda U, V: np.stack([x + w * (V - 0.5), y + 0.004 - h * U, z(x + w * (V - 0.5), y - h * U) - 0.006], -1), np.linspace(0, 1, 9), np.linspace(0, 1, 13), (x, y, -9), color=ground, keep=lambda U, V: np.ones(U.shape, bool))
    c = [np.array(_rgb(k)) for k in scales]
    up = np.array([0, 0, 1.0])

    def flat(P, lift, tone, mat="cloth"):
        P = np.asarray(P, float)
        Q = np.column_stack([P, z(P[:, 0], P[:, 1]) + lift])
        m.add(mat, Q, np.tile(up, (len(Q), 1)), P, [(0, i, i + 1) for i in range(1, len(Q) - 1)], tone)
    x0, x1, yt, yb = x - w / 2 + 0.05, x + w / 2 - 0.05, y - 0.09, y - h + 0.10
    if kind == "scales":
        n = max(3, round((x1 - x0) / 0.19))
        d = (x1 - x0) / n
        rows = int((yt - yb) / (d * 0.62))
        for j in range(rows):
            for i in range(n - j % 2):
                cx, cy = x0 + d * (i + 0.5 + 0.5 * (j % 2)), yb + d * 0.55 + (rows - 1 - j) * d * 0.62
                t = np.linspace(math.pi, 2 * math.pi, 9)
                k = c[(j + (i * j) % 2) % len(c)] * (0.85 + 0.25 * g.random())
                for f, s in ((1.0, 0.55), (0.84, 1.0)):
                    flat(np.vstack([[cx, cy + 0.0], np.column_stack([cx + d * 0.5 * f * np.cos(t), cy + d * 0.55 * f * np.sin(t)])]), 0.0015 + 0.0006 * (rows - j) + (0.0003 if f < 1 else 0), k * s)
    else:
        lines = 7 if kind == "waves" else 4
        low = (yt - yb) * (1.0 if kind == "waves" else 0.42)
        X = np.linspace(x0, x1, 25)
        for j in range(lines):
            b = yb + low * (j + 0.3) / lines
            thick = low / lines * (0.42 + 0.12 * (j % 2))
            crest = lambda X: 0.022 * np.sin((X - x0) * 2 * math.pi / (x1 - x0) * (2 + j % 2) + j * 1.9)
            P = np.column_stack([X, b + crest(X)]), np.column_stack([X, b + thick + crest(X)])
            V = np.vstack(P)
            k = np.arange(24)
            m.add("cloth", np.column_stack([V, z(V[:, 0], V[:, 1]) + 0.002]), np.tile(up, (50, 1)), V, np.vstack([np.column_stack([k, k + 1, k + 26]), np.column_stack([k, k + 26, k + 25])]), c[j % len(c)])
        if kind == "moon":
            r = min(w * 0.26, 0.32)
            e = np.linspace(0, 2 * math.pi, 31)
            cy = yt - r - 0.06
            for f, tone in ((1.0, c[1]), (0.72, c[1] * 0.8), (0.66, c[1])):
                flat(np.vstack([[x, cy], np.column_stack([x + r * f * np.cos(e), cy + r * f * np.sin(e)])]), 0.002 + 0.0006 * (1 - f), tone)
            for i in range(9):
                p = np.array([x0 + (x1 - x0) * g.random(), yt - (yt - yb) * 0.45 * g.random()])
                if math.hypot(*(p - (x, cy))) > r + 0.04:
                    flat([p + 0.013 * np.array(q) for q in ((0, 0), (1, 0), (0, 1), (-1, 0), (0, -1), (1, 0))], 0.002, c[1])
    for i in range(int(w / 0.05)):  # fringe
        X = x - w / 2 + 0.025 + 0.05 * i
        m.rod("cloth", (X, y - h + 0.01, float(z(X, y - h))), (X + 0.008 * math.sin(i * 2.1), y - h - 0.07, float(z(X, y - h)) + 0.004), 0.006, 4, color=scales[1])
    return m


def net(m, x, y, w, h, floats=5, seed=0, catch=()):
    """Mending net slung from three pegs, with glass floats. `catch`: bunches of weed hung in it to dry, as x offsets."""
    nx, ny = max(6, int(w / 0.16)), max(5, int(h / 0.16))
    f = lambda U, V: np.stack([x + w * (V - 0.5) * (1 - 0.16 * U), y - h * U * (1 - 0.10 * np.cos(V * 2 * math.pi)) - 0.09 * np.sin(np.pi * ((V * 2) % 1)) * (1 - U * 0.5), 0.035 + 0.05 * np.sin(V * 9 + U * 3) ** 2 * U], -1)
    t = np.linspace(0, 1, ny + 1)
    for i in range(-ny, nx + 1):
        for s in (1, -1):
            V = (i + (t * ny if s > 0 else ny - t * ny)) / nx
            ok = (V >= -1e-6) & (V <= 1 + 1e-6)
            if ok.sum() > 1:
                with bends():
                    vine(m, "cloth", f(t[ok], V[ok]) + [0, 0, 0.003 * s], 0.0038, 3, "#8E7F62", exact=True)
    v = np.linspace(0, 1, 25)
    for U in (0 * v, 0 * v + 1):
        vine(m, "cloth", f(U, v), 0.009, 5, "#B59A6E", exact=True)
    for k in (0.0, 0.5, 1.0):
        p = f(np.array(0.0), np.array(k))
        vine(m, "steel_satin", [p * [1, 1, 0] + [0, 0.0, -0.01], p + [0, -0.012, 0.01], p + [0, 0.03, 0.04]], [0.016, 0.011, 0.012], 8, COPPER)
    for i in range(floats):
        p = f(np.array(1.0), np.array((i + 0.5) / floats))
        r = 0.052 + 0.012 * (i % 2)
        m.sphere("enamel", r, p + [0, -r * 0.6, r * 0.5], 12, 8, color=("#4E8078", "#B5713A", "#5C7FA0")[(i + seed) % 3])
        vine(m, "leather", [p + [r * math.cos(a), -r * 0.6 + 0, r * 0.5 + r * math.sin(a)] for a in np.linspace(0, 6.2832, 13)], 0.005, 4, exact=True)
    for i, X in enumerate(catch):
        bunch(m, x + X, y - 0.10, i + seed)
    return m


def bunch(m, x, y, seed=0, l=0.42, tone=None):
    """A bunch of weed or herbs tied and hung head down."""
    g = np.random.default_rng(seed + 50)
    tone = tone or ((0.95, 1.0, 0.6), (1.25, 0.85, 0.5), (0.7, 0.9, 0.75))[seed % 3]
    q = Mesh()
    for k in range(9):
        blade(q, (0.02 * math.cos(k), 0, 0.02 * math.sin(k)), l * (0.7 + 0.4 * g.random()), 0.022 + 0.014 * g.random(), 0.10 * g.random(), (k - 4) * 0.7, g.random() * 6, 0.3, np.array(tone) * (0.75 + 0.5 * g.random()), 6)
    m.merge(q, (x, y - 0.05, 0.085), rx(180))
    m.lathe("leather", [(0.02, -0.02), (0.027, 0), (0.02, 0.02)], (x, y - 0.05, 0.085), seg=10)
    cord(m, (x, y - 0.03, 0.085), (x, y + 0.01, 0.04), 0, 0.004)
    vine(m, "steel_satin", [(x, y + 0.01, -0.01), (x, y + 0.005, 0.04), (x, y + 0.022, 0.052)], 0.007, 6, COPPER)


def line(m, x0, x1, y, things):
    """A cord between two hooks with things hung along it: bunches, or cloths as colours."""
    for x in (x0, x1):
        vine(m, SHELL, [(x, y + 0.03, -0.02), (x, y + 0.02, 0.04), (x, y - 0.005, 0.10)], [0.045, 0.03, 0.018], 9, BONE)
    sag = 0.05 * (x1 - x0)
    cord(m, (x0, y, 0.10), (x1, y, 0.10), sag, 0.005, "cloth", "#B59A6E")
    for i, t in enumerate(things):
        k = (i + 0.7) / (len(things) + 0.4)
        x, Y = x0 + (x1 - x0) * k, y - sag * 4 * k * (1 - k)
        if isinstance(t, int):
            q = Mesh()
            bunch(q, 0, 0, t)
            m.merge(q, (x, Y - 0.005, 0.012))
        else:
            towel(m, x, Y, 0.10, t, 0.28, 0.42 + 0.08 * (i % 2))


def towel(m, x, y, z, color, w=0.34, l=0.5):
    """A cloth doubled over a rail that runs along x at y, z."""
    c = np.array(_rgb(color))
    s = np.linspace(-0.8, 1, 19)
    f = lambda U, V: np.stack([x + w * (V - 0.5) * (1 - 0.06 * np.abs(U)), y + 0.014 - l * np.maximum(np.abs(U) - 0.03, 0), z + 0.016 * np.sign(U) * np.minimum(np.abs(U) * 20, 1) + 0.008 * np.sin(V * 9 + U * 2) * np.abs(U)], -1)
    surf(m, "cloth", f, s, np.linspace(0, 1, 9), (x, y - l / 2, z), color=lambda U, V: np.where((np.abs(U) > 0.80) & (np.abs(U) < 0.90), 0.55, 1.0)[..., None] * c)


def shelf(m, x, y, w, things, d=0.26):
    """Grown shelf on two brackets. `things`: functions thing(m, at), spread evenly, or (x offset, function)."""
    puck(m, SHELL, np.array([[x - w / 2, 0.0 - 0.02], [x + w / 2, -0.02], [x + w / 2 - 0.05, d], [x - w / 2 + 0.05, d]]), lozenge(0.03, 0.009, y - 0.03), color=BONE)
    for s in (-1, 1):
        X = x + s * (w / 2 - 0.14)
        vine(m, SHELL, [(X, y - 0.22, -0.16), (X, y - 0.22, -0.02), (X, y - 0.16, 0.035), (X, y - 0.05, d * 0.55), (X, y - 0.022, d * 0.85)], [0.03, 0.026, 0.03, 0.026, 0.014], 9, BONE_DIM)
    n = len(things)
    for i, t in enumerate(things):
        X, fn = t if isinstance(t, tuple) else ((i + 0.5) / n * (w - 0.12) - (w - 0.12) / 2, t)
        fn(m, np.array([x + X, y, d * 0.48]))
    return m


def books(n=6, seed=0, lean=True):
    def draw(m, at):
        g = np.random.default_rng(seed)
        x = at[0] - 0.02 * n
        for i in range(n):
            w, h = 0.024 + 0.016 * g.random(), 0.17 + 0.07 * g.random()
            q = Mesh()
            props.book(q, (0, 0, 0), w, h, 0.13 + 0.03 * g.random(), ("#7E2E22", "#2F5A5C", "#8A6A3A", "#3E4A58", "#5F6E3A", "#C9B79A")[int(g.integers(6))])
            tip = -12 if lean and i == n - 1 else 0
            m.merge(q, (x + w / 2 + (0.5 * h * math.sin(math.radians(-tip)) * 0.42 if tip else 0), at[1] + (0.002 if tip else 0), at[2]), rz(-tip))
            x += w + 0.003
    return draw


def cell(theme, k):
    """One cellful of the stock in props_reefwright: food, parts, cloth, clinic or home."""
    return lambda m, at: CELLS[theme](m, k, tuple(at), np.random.default_rng(k))


def thing(fn, yaw=0.0, *a, **k):
    return lambda m, at: fn(m, at, yaw, *a, **k)


def shells(seed=0):
    """Keepsakes: a whorl, a fan and a few pebbles."""
    def draw(m, at):
        g = np.random.default_rng(seed)
        t = np.linspace(0, 5.5 * math.pi, 50)
        r = 0.055 * np.exp(-0.11 * t)
        vine(m, SHELL, np.column_stack([at[0] - 0.07 + r * np.cos(t), at[1] + 0.036 + 0.10 * (1 - np.exp(-0.11 * t)), at[2] + r * np.sin(t)]), 0.036 * np.exp(-0.10 * t) + 0.002, 9, (0.95, 0.80, 0.66), exact=True)
        fan = lambda U, V: np.stack([at[0] + 0.09 + 0.075 * U * np.sin(V), at[1] + 0.005 + 0.12 * U * np.cos(V), at[2] - 0.02 - 0.03 * U + 0.010 * (1 - U ** 2) + 0.004 * U * np.cos(V * 11)], -1)
        surf(m, SHELL, fan, np.linspace(0.02, 1, 6), np.linspace(-1.1, 1.1, 25), at + [0.09, 0, -1], color=lambda U, V: (0.75 + 0.3 * np.cos(V * 11))[..., None] * np.array([0.95, 0.66, 0.5]))
        m.sphere(SHELL, 0.018, at + [0.09, 0.012, -0.015], 8, 6, color=(0.9, 0.7, 0.55))
        for i in range(4):
            m.sphere("rock", 0.014 + 0.008 * g.random(), at + [0.0 + 0.03 * i, 0.011, 0.075], 7, 5, 0.7, ("#8E8A84", "#7A5C43", "#5E6A70")[i % 3])
    return draw


def figure(color="#9A4E34"):
    """A little carved ray on a stand."""
    def draw(m, at):
        m.lathe("timber_pale", [(0, 0), (0.045, 0), (0.045, 0.012), (0.012, 0.02), (0.006, 0.03)], at, seg=16)
        m.rod("steel_satin", at + [0, 0.02, 0], at + [0, 0.15, 0], 0.004, 7, color=COPPER)
        f = lambda U, V: np.stack([at[0] + 0.13 * V * (1 - U ** 2) ** 0.5 * (1 - 0.35 * np.abs(V)), at[1] + 0.155 + 0.05 * np.abs(V) ** 1.7, at[2] + 0.085 * U], -1)
        for k in (0, 1):
            surf(m, "timber_pale", lambda U, V: f(U, V) + [0, 0.011 * (1 if k else -1), 0] * (1 - np.abs(V))[..., None], np.linspace(-0.99, 0.99, 9), np.linspace(-1, 1, 13), at + [0, 0.15 + (-1 if k else 1), 0], color=color)
        vine(m, "timber_pale", [at + [0, 0.155, -0.08], at + [0, 0.165, -0.14], at + [0.01, 0.19, -0.2]], [0.008, 0.005, 0.002], 6, color)
    return draw


def trellis(m, x, w, h, seed=0, trough=True, tone=(0.85, 1.0, 0.7)):
    """Living wall: weed and creeper climbing a copper net out of a bone trough on the floor. Cleans the air of a room without a pool."""
    g = np.random.default_rng(seed)
    d = 0.34
    for k in range(-int(h / 0.32), int(w / 0.32) + 1):
        for s in (1, -1):
            t = np.linspace(0, 1, 9)
            X = -w / 2 + 0.32 * k + (h * t if s > 0 else h * (1 - t))
            ok = (X >= -w / 2 - 1e-6) & (X <= w / 2 + 1e-6)
            if ok.sum() > 1:
                with bends():
                    vine(m, "steel_satin", np.column_stack([x + X, 0.35 + h * t, 0 * t + 0.055 + 0.004 * s])[ok], 0.005, 4, COPPER, exact=True)
    for s in (-1, 1):
        with bends():
            vine(m, SHELL, np.column_stack([np.full(7, x + s * w / 2), np.linspace(0.30, 0.35 + h, 7), np.full(7, 0.055)]), 0.022, 7, BONE, exact=True)
        vine(m, SHELL, [(x + s * w / 2, 0.35 + h, 0.055), (x + s * w / 2, 0.40 + h, 0.02), (x + s * w / 2, 0.42 + h, -0.06)], [0.022, 0.028, 0.045], 8, BONE)
        m.sphere(SHELL, 0.042, (x + s * w / 2, 0.35 + h, 0.055), 10, 8, color=BONE)
    with bends():
        vine(m, SHELL, np.column_stack([np.linspace(x - w / 2, x + w / 2, 9), np.full(9, 0.35 + h), np.full(9, 0.055)]), 0.018, 7, BONE, exact=True)
    o = oval(w + 0.16, d, 6, n=44) + [x, d / 2 + 0.03]
    puck(m, SHELL, o, [(0.05, 0.0), (0.02, 0.03), (0.0, 0.14), (0.015, 0.34), (0.0, 0.38), (0.02, 0.40), (0.05, 0.395), (0.055, 0.34)], color=BONE, crease=70, top=False)
    puck(m, "clay", o, [(0.05, 0.345), (0.06, 0.35)], color="#4A3A2C", bottom=False)
    for X in np.linspace(-w / 2, w / 2, int(w / 0.22)):
        vine(m, SHELL, [(x + X, 0.0, d + 0.005), (x + X, 0.12, d + 0.028), (x + X, 0.36, d + 0.022)], [0.02, 0.014, 0.018], 5, BONE_DIM, exact=True)
    for i in range(int(w * 5)):  # creepers: a stem that wanders up the net with leaves to either side
        X = x - w / 2 + 0.1 + (w - 0.2) * (i + g.random()) / int(w * 5)
        top = (0.45 + 0.55 * g.random()) * h
        t = np.linspace(0, 1, 12)
        P = np.column_stack([X + 0.13 * np.sin(t * (3 + 2 * g.random()) + g.random() * 6) * t, 0.34 + top * t, 0.07 + 0.02 * np.sin(t * 9 + i) + 0.09 * (1 - t) ** 3])
        P[:, 0] = np.clip(P[:, 0], x - w / 2 + 0.03, x + w / 2 - 0.03)
        vine(m, "foliage", P, np.linspace(0.008, 0.003, 12), 4, (0.7, 0.7, 0.45), exact=True)
        for k in range(1, 12):
            for s in (-1, 1):
                L = (0.27 - 0.10 * k / 12) * (0.8 + 0.5 * g.random())
                q = Mesh()
                blade(q, (0, 0, 0), L, L * 0.30, L * 0.35, 0.0, g.random() * 6, 0.9, np.array(tone) * (0.75 + 0.6 * g.random()), 4)
                m.merge(q, P[k], rz(-s * (50 + 40 * g.random())) @ ry(20 * (g.random() - 0.5)), (1, 1, 1))
    for i in range(int(w * 5)):  # low broad leaves along the trough
        X = x - w / 2 + 0.08 + (w - 0.16) * g.random()
        for k in range(4):
            blade(m, (X, 0.345, 0.16 + 0.08 * g.random()), 0.22 + 0.16 * g.random(), 0.05, 0.12, (k - 1.5) * 0.8, g.random() * 6, 1.0, np.array([1.0, 1.0, 0.6]) * (0.7 + 0.5 * g.random()), 6)
    m.collide((w + 0.16, 0.42, d), (x, 0.21, d / 2 + 0.03))
    return m


def pipes(m, x0, x1, y=0.62, tubes=((0.0, 0.045, COPPER), (0.17, 0.032, "#6C7478"), (0.28, 0.022, "#C9C0AF")), valve_at=None, gauge=True):
    """Service run along a wall: water, air and wire, in grown clamps, with a shut-off. Ends turn into the wall."""
    L = x1 - x0
    X = np.linspace(x0, x1, max(5, int(L / 0.5)))
    big = max(r for _, r, _ in tubes)
    off = big + 0.035
    for dy, r, c in tubes:
        mat = "steel_satin" if r > 0.025 else "rubber"
        p = np.vstack([[x0 - 0.10, y + dy, -0.06], [x0 - 0.085, y + dy, off * 0.6], np.column_stack([X, 0 * X + y + dy, 0 * X + off]), [x1 + 0.085, y + dy, off * 0.6], [x1 + 0.10, y + dy, -0.06]])
        with bends():
            vine(m, mat, p, r, 9, c if r > 0.025 else "#3A3E40", exact=True)
        for s, e in ((-1, x0), (1, x1)):  # where it goes in
            m.lathe(SHELL, [(r + 0.055, -0.02), (r + 0.045, 0.012), (r + 0.01, 0.03), (r, 0.03)], (e + s * 0.097, y + dy, 0), rx(90), 14, BONE)
    top = max(t[0] + t[1] for t in tubes)
    for x in np.arange(x0 + 0.25, x1 - 0.1, 0.95):
        vine(m, SHELL, [(x, y - big - 0.07, -0.01), (x, y - big - 0.01, off * 1.2), (x, y + top * 0.5, off + big + 0.018), (x, y + top + 0.01, off * 1.1), (x, y + top + 0.06, -0.01)], [0.04, 0.026, 0.02, 0.022, 0.036], 8, BONE)
    if valve_at is not None:
        c = np.array([valve_at, y, off])
        m.lathe("steel_satin", [(big, -0.09), (big + 0.02, -0.088), (big + 0.02, -0.07), (big + 0.006, -0.066), (big + 0.014, 0), (big + 0.006, 0.066), (big + 0.02, 0.07), (big + 0.02, 0.088), (big, 0.09)], c, rz(90), 18, COPPER)
        m.rod("steel_satin", c, c + [0, 0, 0.14], 0.012, 9, color=COPPER)
        e = np.linspace(0, 2 * math.pi, 25)
        hoop(m, "enamel", c + np.column_stack([0.085 * np.cos(e), 0.085 * np.sin(e), 0 * e + 0.135]), 0.010, 6, "#7E2E22")
        for k in range(3):
            a = k * math.pi / 3
            m.rod("enamel", c + [0.085 * math.cos(a), 0.085 * math.sin(a), 0.135], c + [-0.085 * math.cos(a), -0.085 * math.sin(a), 0.135], 0.006, 6, color="#7E2E22")
        if gauge:
            q = c + [0.34, 0, 0]
            m.rod("steel_satin", q + [0, big * 0.8, 0], q + [0, top + 0.09, 0], 0.010, 8, color=COPPER)
            d = q + [0, top + 0.145, 0.0]
            m.lathe("steel_satin", [(0.05, -0.02), (0.062, -0.02), (0.062, 0.018), (0.054, 0.022), (0.052, 0.014)], d, rx(90), 22, COPPER)
            m.lathe("enamel", [(0.053, 0.014), (0, 0.014)], d, rx(90), 20, "#E4DCC8")
            m.lathe("steel_satin", [(0.05, -0.02), (0, -0.022)], d, rx(90), 18, COPPER)
            for k in range(7):
                t = math.radians(-120 + 40 * k)
                v = np.array([math.sin(t), math.cos(t), 0])
                m.beam("enamel", d + v * 0.036 + [0, 0, 0.016], d + v * 0.048 + [0, 0, 0.016], 0.003, 0.002, color="#8E2F22" if k > 4 else INK)
            m.beam("enamel", d + [0, 0, 0.018], d + [0.022, 0.03, 0.018], 0.004, 0.002, color="#8E2F22")
    return m


def seam(m, pts, seed=0, r=0.011):
    """A crack in the shell, closed with poured copper and held by staples. Everything here cracks, and is mended so it shows."""
    g = np.random.default_rng(seed)
    p = [np.array(pts[0], float)]
    for a, b in zip(pts, pts[1:]):
        a, b = np.array(a, float), np.array(b, float)
        n = max(2, int(np.linalg.norm(b - a) / 0.22))
        side = np.array([-(b - a)[1], (b - a)[0]]) / np.linalg.norm(b - a)
        p += [a + (b - a) * k / n + side * 0.085 * (g.random() - 0.5) * (k < n) for k in range(1, n + 1)]
    p = np.array(p)
    w = r * np.concatenate([[0.25], 0.7 + 0.6 * g.random(len(p) - 2), [0.25]])
    vine(m, "steel_satin", np.column_stack([p, 0 * p[:, 0] + 0.001]), w, 6, COPPER, exact=True)
    for k in range(2, len(p) - 2, 3):
        d = p[k + 1] - p[k]
        d /= np.linalg.norm(d)
        s = np.array([-d[1], d[0]]) * 0.075
        vine(m, "steel_satin", [[*(p[k] - s), -0.01], [*(p[k] - s * 0.95), 0.014], [*(p[k] + s * 0.95), 0.014], [*(p[k] + s), -0.01]], 0.0075, 6, COPPER, exact=True)
    if len(p) > 7:  # a side branch
        k = len(p) // 2
        q = [p[k]]
        for _ in range(4):
            q.append(q[-1] + np.array([0.16 * (1 if seed % 2 else -1), 0.10]) * (0.6 + 0.6 * g.random()))
        q = np.array(q)
        vine(m, "steel_satin", np.column_stack([q, 0 * q[:, 0] + 0.001]), np.linspace(r * 0.8, r * 0.2, 5), 5, COPPER, exact=True)
    return m


def washstand(m, x, y=0.86, color="#7E9A94"):
    """Basin grown out of the wall, a copper tap, a looking-glass and a cloth on a ring."""
    b = Mesh()
    a = np.linspace(0, 2 * math.pi, 31)
    f = lambda U, V, k=0.0: np.stack([0.27 * U * np.cos(V) * (1 + 0.02 * np.cos(9 * V)), 0.15 * U ** 3 - k, 0.19 * U * np.sin(V) * (1 + 0.02 * np.cos(9 * V))], -1)
    surf(b, SHELL, f, np.linspace(0, 1, 7), a, (0, 2, 0), True, color=BONE)
    surf(b, SHELL, lambda U, V: f(U, V, 0.03), np.linspace(0.0, 1, 7), a, (0, 2, 0), color=BONE_DIM)
    hoop(b, SHELL, f(0 * a + 1, a) - [0, 0.014, 0], 0.019, 7, BONE)
    b.lathe("steel_satin", [(0.022, 0.003), (0.018, 0.006), (0, 0.004)], (0, 0, 0), seg=12, color=COPPER)
    m.merge(b, (x, y - 0.15, 0.215))
    vine(m, SHELL, [(x, y - 0.58, -0.14), (x, y - 0.50, -0.02), (x, y - 0.36, 0.06), (x, y - 0.17, 0.19)], [0.05, 0.055, 0.065, 0.09], 11, BONE_DIM)
    vine(m, SHELL, [(x, y - 0.09, -0.14), (x, y - 0.05, 0.05)], [0.14, 0.09], 11, BONE)
    vine(m, "steel_satin", [(x, y + 0.02, -0.14), (x, y + 0.03, -0.02), (x, y + 0.14, 0.04), (x, y + 0.19, 0.11), (x, y + 0.15, 0.17), (x, y + 0.11, 0.175)], 0.011, 9, COPPER)
    vine(m, "steel_satin", [(x + 0.11, y + 0.08, -0.14), (x + 0.11, y + 0.08, 0.05)], 0.010, 8, COPPER)
    for s in (-1, 1):
        m.rod("steel_satin", (x + 0.11, y + 0.08, 0.05), (x + 0.11 + 0.035 * s, y + 0.08, 0.055), 0.007, 7, caps=True, color=COPPER)
    e = np.linspace(0, 2 * math.pi, 33)
    c = np.column_stack([x + 0.17 * np.cos(e), y + 0.62 + 0.24 * np.sin(e), 0 * e + 0.030])
    m.add("mirror", np.vstack([[x, y + 0.62, 0.030], c]), np.tile([0, 0, 1.0], (34, 1)), np.zeros((34, 2)), [(0, i, i + 1) for i in range(1, 33)], 0.8)
    hoop(m, SHELL, c - [0, 0, 0.006], 0.026, 7, BONE)
    vine(m, SHELL, [(x, y + 0.62, -0.14), (x, y + 0.62, 0.027)], [0.10, 0.13], 9, BONE_DIM)
    ring = np.array([x - 0.38, y + 0.12, 0.06])
    vine(m, "steel_satin", [ring + [0.085 * math.cos(t), 0.085 * math.sin(t), 0] for t in np.linspace(0, 2 * math.pi, 21)], 0.006, 6, COPPER, exact=True)
    vine(m, SHELL, [ring + [0, 0.085, -0.20], ring + [0, 0.085, -0.05], ring + [0, 0.085, 0.006]], [0.03, 0.03, 0.014], 8, BONE)
    towel(m, ring[0], ring[1] - 0.083, 0.06, color, 0.15, 0.34)
    m.collide((0.54, 0.30, 0.40), (x, y - 0.13, 0.21))
    return m


def lamp(m, x, y, color="window_warm"):
    """Small wall lamp: a bone cup with a glowing throat."""
    vine(m, SHELL, [(x, y - 0.16, -0.06), (x, y - 0.13, 0.05), (x, y - 0.05, 0.10)], [0.06, 0.035, 0.03], 9, BONE)
    m.lathe(SHELL, [(0.02, -0.06), (0.05, -0.035), (0.085, 0.03), (0.10, 0.10), (0.094, 0.10), (0.078, 0.03), (0.04, -0.02)], (x, y, 0.11), seg=22, color=BONE, crease=80)
    m.lathe(color, [(0.082, 0.05), (0.05, 0.09), (0, 0.105)], (x, y, 0.11), seg=18, crease=80)


def notices(m, x, y, sheets, w=1.05, h=0.62):
    """Board of cork in a bone rim with papers pinned to it."""
    o = oval(w, h, 6, n=48)
    b = Mesh()
    puck(b, "clay", o, [(0.02, -0.07), (0, 0), (0, 0.02)], color="#8A6A4C", bottom=False)
    hoop(b, SHELL, np.column_stack([o[:, 0], 0 * o[:, 0] + 0.018, o[:, 1]])[list(range(48)) + [0]], 0.024, 7, BONE)
    m.merge(b, (x, y, 0), UP)
    n = len(sheets)
    for i, (kind, s) in enumerate(sheets):
        m.printed(kind, s, at=(x + (i - (n - 1) / 2) * (w - 0.16) / n, y + 0.02 * (-1) ** i, 0.0205), rot=rz((-3, 2, -1, 4)[i % 4]), hold=("one", "two", "four")[i % 3], pins=i)


def plates(m, x, y, n=3, seed=0, w=0.44, l=0.56):
    """Hull scales hung on copper hooks, mended or waiting."""
    for i in range(n):
        q = Mesh()
        scale_piece(q, (0, 0, 0), 0, w, l, (i + seed) % 2 == 0, (0.80 - 0.05 * (i % 2), 0.76 - 0.04 * (i % 2), 0.67))
        X = x + (i - (n - 1) / 2) * (w + 0.12)
        m.merge(q, (X, y - l / 2, 0.03), rz(3 * (-1) ** i) @ rx(90))
        vine(m, "steel_satin", [(X, y + 0.05, -0.08), (X, y + 0.05, 0.05), (X, y - 0.005, 0.07), (X, y - 0.035, 0.035)], [0.014, 0.010, 0.009, 0.011], 7, COPPER)


def tools(m, x, y, kinds):
    """Tools on a peg rail, hung by their ends."""
    n = len(kinds)
    pegs(m, x, y, [None] * n, 0.19)
    for i, k in enumerate(kinds):
        X = x + 0.19 * (i - (n - 1) / 2)
        q = Mesh()
        if k == "trowel":
            vine(q, "timber_pale", [(0, 0, 0), (0, -0.12, 0)], 0.014, 8)
            m.rod("steel_satin", (X, y - 0.11, 0.06), (X, y - 0.17, 0.06), 0.006, 7)
            f = lambda U, V: np.stack([0.042 * V * (1 - U ** 3) ** 0.5, -0.17 - 0.15 * U, 0.008 * V ** 2], -1)
            surf(q, "steel_satin", f, np.linspace(0, 0.99, 7), np.linspace(-1, 1, 7), (0, 0, -1))
            surf(q, "steel_satin", lambda U, V: f(U, V) - [0, 0, 0.002], np.linspace(0, 0.99, 7), np.linspace(-1, 1, 7), (0, 0, 1))
        elif k == "rake":
            vine(q, "timber_pale", [(0, 0, 0), (0, -0.62, 0)], 0.012, 8)
            q.rod("steel_satin", (-0.09, -0.62, 0), (0.09, -0.62, 0), 0.008, 7, caps=True)
            for e in np.linspace(-0.085, 0.085, 7):
                vine(q, "steel_satin", [(e, -0.62, 0), (e, -0.68, 0.005), (e, -0.70, 0.03)], 0.004, 5)
        elif k == "pan":
            r = 0.12
            q.lathe("steel_dark", [(0, 0), (r * 0.85, 0), (r, 0.04), (r * 0.97, 0.04), (r * 0.82, 0.006), (0, 0.006)], (0, -0.30, -0.035), rx(90), 22, 0.7)
            vine(q, "steel_dark", [(0, -0.19, 0.0), (0, -0.10, 0.006), (0, 0.0, 0.0)], [0.010, 0.012, 0.010], 7, 0.8)
        elif k == "ladle":
            vine(q, "steel_satin", [(0, 0, 0), (0, -0.28, 0), (0, -0.31, 0.015)], 0.006, 7, COPPER)
            q.lathe("steel_satin", [(0, 0), (0.03, 0.006), (0.045, 0.035), (0.042, 0.035), (0.028, 0.01), (0, 0.004)], (0, -0.34, 0.03), seg=16, color=COPPER)
        elif k == "spanner":
            s = Mesh()
            props.spanner(s, (0, 0, 0), 0, 0.3)
            q.merge(s, (0, -0.148, -0.01), rz(90) @ rx(90))
        elif k == "brush":
            vine(q, "timber_pale", [(0, 0, 0), (0, -0.26, 0)], [0.008, 0.013], 8)
            q.lathe("steel_satin", [(0.017, 0), (0.017, 0.05)], (0, -0.31, 0), seg=12, color=COPPER)
            q.lathe("cloth", [(0, -0.07), (0.012, -0.06), (0.019, 0.0)], (0, -0.31, 0), seg=12, color="#6E5A44")
        elif k == "hose":
            s = Mesh()
            hose(s, (0, 0, 0), 0, 0.15, 5, 0.012)
            q.merge(s, (0, -0.155, -0.035), rx(90))
        m.merge(q, (X, y + 0.01, 0.085))
    return m


# ---------------------------------------------------------------- on the floor
def rug(m, w, d, color=SEA, edge=SAND, n=5):
    """Oval rug braided from rags, flat enough to walk over."""
    a = np.linspace(0, 2 * math.pi, 49)
    c0, c1 = np.array(_rgb(color)), np.array(_rgb(edge))
    for i in range(n):
        u0, u1 = i / n, (i + 1) / n
        c = c1 * 0.85 if i in (n - 1, n // 2) else c0 * (0.72 + 0.2 * (i % 2))
        f = lambda U, V: np.stack([(w / 2 - d / 2 * (1 - U)) * np.sign(np.cos(V)) * np.abs(np.cos(V)) ** 0.85, 0.006 + 0.008 * np.sin((U - u0) / (u1 - u0) * math.pi), d / 2 * U * np.sin(V)], -1)
        surf(m, "cloth", f, np.linspace(max(u0, 0.001), u1, 4), a, (0, -9, 0), color=c)
    hoop(m, "cloth", np.column_stack([w / 2 * np.sign(np.cos(a)) * np.abs(np.cos(a)) ** 0.85, 0 * a + 0.004, d / 2 * np.sin(a)]), 0.007, 5, c1 * 0.7)


def chest(m, color="#2F5A5C", w=0.9, d=0.46, h=0.46, top=()):
    """Sea chest: a shell box with a domed lid, copper bands and rope ends. `top`: functions thing(m, at) on a flat cushion."""
    o = oval(w, d, 7, n=44)
    puck(m, "enamel", o, [(0.03, 0.0), (0.008, 0.02), (0, 0.06), (0, h * 0.70), (0.004, h * 0.71)], color=np.array(_rgb(color)), top=False)
    puck(m, SHELL, o, [(0.0, h * 0.71), (-0.014, h * 0.73), (-0.014, h * 0.80), (0.01, h * 0.90), (0.05, h * 0.97), (0.10, h)], color=BONE, crease=70)
    for x in (-w * 0.3, w * 0.3):
        m.box("steel_satin", (0.045, h * 0.66, 0.008), (x, h * 0.36, d / 2 + 0.001), bevel=0.002, color=COPPER)
        m.box("steel_satin", (0.05, 0.07, 0.014), (x, h * 0.72, d / 2 + 0.014), bevel=0.003, color=COPPER)
    for s in (-1, 1):
        vine(m, "cloth", [(s * w / 2, h * 0.5, -0.08), (s * (w / 2 + 0.04), h * 0.44, -0.05), (s * (w / 2 + 0.05), h * 0.40, 0), (s * (w / 2 + 0.04), h * 0.44, 0.05), (s * w / 2, h * 0.5, 0.08)], 0.011, 7, "#B59A6E")
    for i, t in enumerate(top):
        t(m, np.array([(i - (len(top) - 1) / 2) * 0.36, h, 0.0]))
    m.collide((w, h, d), (0, h / 2, 0))


def basket(m, r=0.24, h=0.34, fill="cloth", seed=0):
    """Woven weed basket: weed, cloths, or loaves in it."""
    g = np.random.default_rng(seed)
    a = np.linspace(0, 2 * math.pi, 29)
    f = lambda U, V: np.stack([r * (0.78 + 0.22 * np.sin(U * 1.7)) * (1 + 0.016 * np.cos(14 * V + math.pi * np.round(U * 9))) * np.cos(V), h * U, r * (0.78 + 0.22 * np.sin(U * 1.7)) * (1 + 0.016 * np.cos(14 * V + math.pi * np.round(U * 9))) * np.sin(V)], -1)
    tone = lambda U, V: (0.8 + 0.2 * np.cos(14 * V + math.pi * np.round(U * 9)))[..., None] * np.array([0.72, 0.56, 0.36])
    surf(m, "cloth", f, np.linspace(0, 1, 10), a, (0, h / 2, 0), color=tone)
    surf(m, "cloth", lambda U, V: f(U, V) * [0.95, 1, 0.95], np.linspace(0, 1, 4), a, (0, h / 2, 0), True, color=(0.4, 0.31, 0.2))
    hoop(m, "cloth", f(0 * a + 1, a), 0.016, 6, (0.62, 0.46, 0.28))
    m.lathe("cloth", [(r * 0.78, 0.004), (0, 0.004)], seg=20, color=(0.4, 0.3, 0.2))
    k = r * 0.92
    if fill == "cloth":
        for i in range(4):
            q = g.random() * 6
            m.sphere("cloth", k * (0.52 + 0.1 * g.random()), (k * 0.42 * math.cos(1.6 * i + q), h * 0.86, k * 0.42 * math.sin(1.6 * i + q)), 10, 7, 0.6, CLOTHS[(i + seed) % 7])
        m.lathe("cloth", [(k, h * 0.84), (0, h * 0.86)], seg=18, color="#8C8377")
    elif fill == "weed":
        m.lathe("foliage", [(k, h * 0.84), (0, h * 0.90)], seg=18, color=0.5)
        for i in range(26):
            b = g.random() * 6.28
            blade(m, (k * 0.7 * math.cos(b) * g.random(), h * 0.84, k * 0.7 * math.sin(b) * g.random()), 0.16 + 0.12 * g.random(), 0.035, 0.16, b, g.random() * 6, 1.3, np.array([0.9, 1, 0.55]) * (0.7 + 0.5 * g.random()), 5)
    else:
        m.lathe("cloth", [(k, h * 0.80), (0, h * 0.84)], seg=18, color="#C9C0AF")
        for i in range(7):
            b = 0.9 * i
            m.lathe("clay", [(0.05, 0), (0.062, 0.02), (0.05, 0.055), (0, 0.068)], (k * 0.58 * (i > 0) * math.cos(b), h * 0.83, k * 0.58 * (i > 0) * math.sin(b)), seg=14, color=("#8F5E34", "#A56F3E", "#7C5130")[i % 3], crease=80)
    m.collide((1.7 * r, h, 1.7 * r), (0, h / 2, 0))


def screen(m, w=1.7, h=1.9, color=SEA, edge=SAND, seed=0):
    """Standing screen between beds: three bowed ribs on grown feet with a cloth laced between them."""
    g = np.random.default_rng(seed)
    bow = lambda V: 0.14 * np.sin(V * math.pi)
    for i, V in enumerate((0.0, 0.5, 1.0)):
        x, z = w * (V - 0.5), float(bow(V))
        vine(m, SHELL, [(x, -0.01, z), (x, 0.10, z), (x, h * 0.5, z), (x, h * (1.02 if i == 1 else 0.96), z)], [0.05, 0.032, 0.026, 0.018], 10, BONE)
        vine(m, SHELL, [(x, 0.02, z - 0.24), (x, 0.045, z - 0.1), (x, 0.06, z), (x, 0.045, z + 0.1), (x, 0.02, z + 0.24)], [0.016, 0.026, 0.034, 0.026, 0.016], 9, BONE)
    top = lambda V: h * (0.93 + 0.06 * np.sin(V * math.pi))
    v = np.linspace(0, 1, 33)
    vine(m, "steel_satin", np.column_stack([w * (v - 0.5), top(v), bow(v)]), 0.009, 7, COPPER, exact=True)
    f = lambda U, V: np.stack([w * (V - 0.5) * 0.985, top(V) - 0.02 - (h * 0.80) * U, bow(V) + (0.014 * np.sin(V * 40 + seed) + 0.008 * np.sin(V * 17)) * (0.35 + 0.65 * U)], -1)
    c0, c1 = np.array(_rgb(color)), np.array(_rgb(edge))
    tone = lambda U, V: np.where(((U > 0.80) & (U < 0.86) | (U > 0.90) & (U < 0.94))[..., None], c1, c0 * (0.9 + 0.12 * np.sin(V * 40 + seed))[..., None])
    surf(m, "cloth", f, np.array([0, .25, .5, .79, .80, .86, .861, .90, .901, .94, .941, 1]), np.linspace(0, 1, 49), (0, h / 2, -50), color=tone)
    for k in range(13):
        p = f(np.array(0.0), np.array(k / 12))
        vine(m, "leather", [p + [0, -0.015, 0.008], p + [0, 0.03, 0.0], p + [0, -0.015, -0.008]], 0.004, 4)
    m.collide((w, h * 0.9, 0.12), (0, h * 0.45, 0.08))


def floor_lamp(m, h=1.55):
    """Reading lamp on a grown stem."""
    m.lathe(SHELL, [(0.17, 0), (0.165, 0.015), (0.07, 0.05), (0.03, 0.12)], seg=24, color=BONE_DIM, crease=80)
    p = [(0, 0.06, 0), (0.02, h * 0.5, 0), (0, h * 0.9, 0.02), (0, h, 0.14), (0, h - 0.06, 0.24)]
    vine(m, SHELL, p, [0.034, 0.024, 0.018, 0.015, 0.013], 9, BONE)
    c = np.array(p[-1])
    m.lathe(SHELL, [(0.125, -0.10), (0.13, -0.095), (0.10, -0.02), (0.04, 0.025), (0, 0.03)], c, seg=24, color=BONE, crease=80)
    m.lathe(SHELL, [(0.095, -0.02), (0.125, -0.10)], c, seg=24, color=BONE_DIM)
    m.lathe("window_warm", [(0, -0.085), (0.06, -0.078), (0.10, -0.05)], c, seg=20, crease=80)
    m.collide((0.3, h, 0.3), (0, h / 2, 0.04))


def side_table(m, r=0.27, h=0.5, things=()):
    """A little table grown like the big ones."""
    m.lathe(SHELL, [(0.17, 0), (0.15, 0.02), (0.06, 0.10), (0.045, 0.25), (0.06, h - 0.10), (0.16, h - 0.035)], seg=22, color=BONE_DIM, crease=80)
    puck(m, SHELL, oval(2 * r, 2 * r, 2.4, n=36), lozenge(0.035, 0.012, h - 0.035), color=BONE)
    for t in things:
        t(m, np.array([0, h, 0.0]))
    m.collide((2 * r, h, 2 * r), (0, h / 2, 0))


def mat(m, w, d, at=(0, 0, 0), color="#8E7F62"):
    """Doormat of old rope laid to and fro, sewn to a thicker rope round its edge."""
    n = max(4, round(d / 0.085))
    for i in range(n):
        x = np.linspace(-w / 2, w / 2, 10)
        vine(m, "cloth", np.column_stack([x, 0 * x + 0.016, d * ((i + 0.5) / n - 0.5) + 0.012 * np.sin(x * 14 + i * 3)]) + at, 0.022, 6, color, exact=True)
    a = np.linspace(0, 2 * math.pi, 41)
    r = np.maximum(np.abs(np.cos(a)), np.abs(np.sin(a))) ** -0.8
    hoop(m, "cloth", np.column_stack([(w / 2) * r * np.cos(a), 0 * a + 0.022, (d / 2 + 0.02) * r * np.sin(a)])[:-1] + at, 0.032, 7, "#5E4A34")


def lute(m):
    """A stringed instrument with a shell belly, 1 m long, standing up. Leans on whatever it is put against."""
    a = np.linspace(0, 2 * math.pi, 33)
    R = lambda V: 0.17 * (1 - 0.28 * np.sin(V)) / (1 + 0.12 * np.sin(V) ** 2)
    belly = lambda U, V: np.stack([R(V) * np.sin(U * math.pi / 2) * np.cos(V), 0.24 + 1.15 * R(V) * np.sin(U * math.pi / 2) * np.sin(V), -0.11 * np.cos(U * math.pi / 2)], -1)
    surf(m, SHELL, belly, np.linspace(0.01, 1, 7), a, (0, 0.24, 1), color=lambda U, V: (0.62 + 0.25 * np.cos(V * 9))[..., None] * np.array([0.85, 0.55, 0.36]))
    e = belly(0 * a + 1, a)
    m.add("timber_pale", np.vstack([[0, 0.24, 0.004], e + [0, 0, 0.002]]), np.tile([0, 0, 1.0], (34, 1)), np.vstack([[0, 0.24], e[:, :2]]), [(0, i, i + 1) for i in range(1, 33)], 1.1)
    vine(m, "timber_dark", e, 0.008, 6, exact=True)
    m.lathe("black", [(0.045, 0.0), (0, 0.0)], (0, 0.27, 0.0062), rx(90), 18)
    m.beam("timber_dark", (0, 0.36, 0.002), (0, 0.92, 0.002), 0.045, 0.026, bevel=0.005)
    m.beam("timber_dark", (0, 0.90, 0.0), (0, 1.06, -0.05), 0.065, 0.018, bevel=0.005)
    m.box("timber_dark", (0.12, 0.016, 0.014), (0, 0.15, 0.010), bevel=0.003)
    for i in range(4):
        x = -0.015 + 0.01 * i
        m.rod("steel_clean", (x * 1.6, 0.15, 0.02), (x, 0.92, 0.018), 0.0009, 4)
        k = 1 if i % 2 else -1
        m.rod("steel_satin", (0.02 * k, 0.96 + 0.022 * i, -0.02 - 0.009 * i), (0.06 * k, 0.96 + 0.022 * i, -0.02 - 0.009 * i), 0.006, 6, caps=True, color=COPPER)


def boots(m):
    """The maker's boots, set down together."""
    b = rf._boots()
    m.merge(b, *rf._seat(b, (0, 0, 0), 8), col=False)


def helmet(m, at, yaw=0.0):
    h = rf._helmet()
    m.merge(h, *rf._seat(h, at, yaw), col=False)


def hamper(m, at, yaw, size, color, label=""):
    """Travelling case of pressed weed board, its lid and corners grown over in shell."""
    w, h, d = size
    q = Mesh()
    o = oval(w, d, 9, n=36)
    puck(q, "satin", o, [(0.012, 0), (0, 0.014), (0, h * 0.80)], color=color, top=False, crease=60)
    puck(q, SHELL, o, [(-0.008, h * 0.78), (-0.010, h * 0.80), (-0.010, h * 0.93), (0.012, h * 0.985), (0.05, h)], color=BONE_DIM, crease=70)
    for s in (-1, 1):
        for X in (-0.3 * w, 0.3 * w):
            q.box("steel_satin", (0.035, 0.07, 0.010), (X, h * 0.77, s * (d / 2 + 0.006)), bevel=0, color=COPPER)
        vine(q, "leather", [(s * w / 2, h * 0.5, -0.06), (s * (w / 2 + 0.018), h * 0.47, 0), (s * w / 2, h * 0.5, 0.06)], 0.008, 5)
    if label:
        k = min(0.045, w * 0.55 / len(label) / 0.55)
        q.box("enamel", (len(label) * k * 0.60 + 0.03, k + 0.03, 0.002), (0, h * 0.42, d / 2 + 0.001), bevel=0, color="#D9D2C0", skip="-z")
        q.text("plastic", label, k, (0, h * 0.42 - k / 2, d / 2 + 0.002), depth=0.0006, color=INK)
    m.merge(q, at, ry(yaw))


def bundle(m, w=1.5, d=1.1, h=1.1, seed=0):
    """Goods for the next ship: crates and sacks on a bone sledge, lashed down under a net."""
    g = np.random.default_rng(seed)
    for s in (-1, 1):
        vine(m, SHELL, [(-w / 2 - 0.26, 0.22, s * d * 0.5), (-w / 2 - 0.15, 0.08, s * d * 0.5), (-w / 2 + 0.05, 0.05, s * d * 0.5), (w / 2 + 0.06, 0.05, s * d * 0.5)], [0.03, 0.042, 0.05, 0.045], 9, BONE)
        for q, r in (((-w / 2 - 0.26, 0.22), 0.05), ((w / 2 + 0.06, 0.05), 0.055)):
            m.sphere(SHELL, r, (*q, s * d * 0.5), 9, 7, color=BONE)
    for x in np.linspace(-w / 2 + 0.05, w / 2, 4):
        vine(m, SHELL, [(x, 0.075, -d / 2), (x, 0.095, 0), (x, 0.075, d / 2)], 0.032, 8, BONE_DIM)
    y = 0.125
    n = max(2, round(w / 0.55))
    top = []
    for i in range(n):
        for j in range(2):
            a, b = w / n - 0.03, d / 2 - 0.03
            H = h * (0.42 + 0.20 * g.random())
            at = (-w / 2 + w * (i + 0.5) / n, y, (j - 0.5) * d / 2)
            if (i + j + seed) % 3 == 0:
                props.tote(m, at, 0 if j else 180, (a, H, b), ("#2F5A5C", "#7E5A3A", "#46606E")[(i + seed) % 3], ("DULSE", "VALVES", "LINEN", "GLAZE")[(i + 2 * j + seed) % 4])
            else:
                hamper(m, at, 0 if j else 180, (a, H, b), ("#8A7C66", "#5E7476", "#7A5A48", "#A09078", "#66705A")[(2 * i + j + seed) % 5], ("SEED WEED", "SCALES", "LAMPS", "TEA")[(i + j + seed) % 4])
            top.append((at, H))
    for i, (at, H) in enumerate(top):
        if (i + seed) % 2 == 0:
            c = np.array([at[0], y + H - 0.02, at[2]])
            if i % 4 == 0:
                roll(m, c, 0, w / n * 0.85, 0.11, CLOTHS[(i + seed) % 7])
            else:
                hamper(m, c, 6, (w / n * 0.7, h * 0.28, d * 0.33), "#7A5A48", "SALT")
    hi = y + h * 0.9
    lift = lambda x: y + max(H for at, H in top if abs(at[0] - x) <= w / n * 0.5 + 0.02) + 0.01
    for x in (-w * 0.28, w * 0.28):  # straps over the load, hooked to the sledge
        t = lift(x)
        s = d / 2 + 0.012
        vine(m, "leather", [(x, 0.10, -s), (x, t - 0.02, -s), (x, t + 0.01, -s + 0.03), (x, t + 0.01, s - 0.03), (x, t - 0.02, s), (x, 0.10, s)], 0.011, 6, exact=True)
        m.box("steel_satin", (0.05, 0.06, 0.02), (x, t * 0.6, s + 0.008), bevel=0.004, color=COPPER)
    m.collide((w + 0.1, hi, d), (0, hi / 2, 0))


def reel(m, color="#1F2224"):
    """Hose wound on an upright bone reel, its nozzle clipped home."""
    for s in (-1, 1):
        vine(m, SHELL, [(s * 0.24, 0.0, 0.30), (s * 0.22, 0.45, 0.10), (s * 0.20, 0.80, 0.0), (s * 0.22, 0.45, -0.10), (s * 0.24, 0.0, -0.30)], [0.045, 0.034, 0.05, 0.034, 0.045], 10, BONE)
        m.lathe("steel_satin", [(0.02, -0.012), (0.36, -0.012), (0.375, 0), (0.36, 0.012), (0.02, 0.012)], (s * 0.145, 0.80, 0), rz(90), 34, COPPER)
    t = np.linspace(0, 2 * math.pi * 6, 150)
    vine(m, "rubber", np.column_stack([-0.115 + 0.23 * t / t[-1], 0.80 + 0.30 * np.cos(t), 0.30 * np.sin(t)]), 0.021, 7, exact=True)
    m.lathe("rubber", [(0.28, -0.13), (0.28, 0.13)], (0, 0.80, 0), rz(90), 26)
    m.rod("steel_satin", (-0.27, 0.80, 0), (0.31, 0.80, 0), 0.02, 12, caps=True, color=COPPER)
    vine(m, "steel_satin", [(0.31, 0.80, 0), (0.33, 0.92, 0.0), (0.33, 0.98, 0.0), (0.42, 0.98, 0.0)], 0.011, 8, COPPER)
    # the end of the hose comes off the top and is pushed into a cup on the foot
    vine(m, "rubber", [(0.115, 1.10, 0.0), (0.12, 1.04, 0.20), (0.15, 0.80, 0.37), (0.20, 0.58, 0.36), (0.235, 0.46, 0.27)], 0.021, 9)
    c = np.array([0.235, 0.34, 0.27])
    m.lathe("steel_satin", [(0.022, 0.14), (0.034, 0.12), (0.034, 0.05), (0.018, 0.0), (0, 0.0)], c, seg=14, color=COPPER)
    m.lathe(SHELL, [(0, -0.05), (0.04, -0.04), (0.055, 0.05), (0.046, 0.05), (0.035, -0.02), (0, -0.02)], c, seg=18, color=BONE)
    vine(m, SHELL, [c + [0, -0.01, -0.03], c + [-0.01, -0.02, -0.07], (0.23, 0.28, 0.16)], [0.02, 0.018, 0.02], 8, BONE)
    m.collide((0.62, 1.15, 0.72), (0.02, 0.57, 0))


def workpiece(m, seed=0):
    """A wing tip on trestles under a tending arm: scales half relaid over its ribs. 2.6 m wide, its top at 1.1 m."""
    for x in (-0.85, 0.85):
        for s in (-1, 1):
            vine(m, SHELL, [(x, 0.0, s * 0.48), (x, 0.40, s * 0.20), (x, 0.74, s * 0.05)], [0.05, 0.035, 0.04], 9, BONE_DIM)
        vine(m, SHELL, [(x, 0.72, -0.62), (x, 0.79, 0), (x, 0.72, 0.62)], [0.03, 0.05, 0.03], 9, BONE)
        vine(m, "rubber", [(x, 0.765, -0.52), (x, 0.835, 0), (x, 0.765, 0.52)], 0.022, 7)
    half = lambda X: 0.72 * (1 - ((X + 0.2) / 1.55) ** 2) ** 0.5
    skin = lambda U, V, k: np.stack([1.3 * U, 0.87 + k * 0.13 * (1 - V ** 2) * (1 - 0.35 * U ** 2), half(1.3 * U) * V], -1)
    u, v = np.linspace(-0.98, 0.98, 13), np.linspace(-1, 1, 13)
    surf(m, "steel_dark", lambda U, V: skin(U, V, 1), u, v, (0, 0, 0), color=0.55)
    surf(m, SHELL, lambda U, V: skin(U, V, -0.35), u, v, (0, 9, 0), color=BONE_DIM)
    for U in np.linspace(-0.9, 0.9, 9):
        vine(m, "steel_satin", skin(0 * v + U, v, 1) + [0, 0.006, 0], 0.014, 6, COPPER, exact=True)
    for s in (-1, 1):
        vine(m, SHELL, skin(u, 0 * u + s, 0), 0.028, 8, BONE, exact=True)
    for U in (-0.98, 0.98):
        for V in (-1, 1):
            m.sphere(SHELL, 0.055, skin(np.array(U), np.array(V), 0), 9, 7, color=BONE)
    vine(m, SHELL, skin(0 * v - 0.98, v, 0.4), 0.05, 8, BONE, exact=True)
    vine(m, SHELL, skin(0 * v + 0.98, v, 0.4), 0.05, 8, BONE, exact=True)
    k = 0
    for i, U in enumerate(np.linspace(-0.80, 0.80, 6)):
        for j, V in enumerate(np.linspace(-0.66, 0.66, 4)):
            k += 1
            if i > 3 and j > 0 or (k + seed) % 9 == 0:
                continue
            q = Mesh()
            scale_piece(q, (0, 0, 0), 0, 0.38, 0.40, (k + seed) % 7 == 0, (0.82 - 0.05 * (k % 3), 0.78 - 0.05 * (k % 3), 0.69))
            p = skin(np.array(U), np.array(V + 0.10 * (i % 2)), 1)
            m.merge(q, p + [0, 0.0 + 0.004 * (i % 2), 0], rx(18 * V) @ ry(90))
    m.collide((2.7, 1.1, 1.2), (0, 0.55, 0))


def toys(m, seed=0):
    """A child's things left on a rug: a boat, blocks and a ball."""
    f = lambda U, V: np.stack([0.14 * U, 0.02 + 0.05 * np.abs(V) ** 2 + 0.02 * U ** 2, 0.045 * V * (1 - U ** 4) ** 0.5], -1)
    surf(m, "timber_pale", f, np.linspace(-0.99, 0.99, 11), np.linspace(-1, 1, 9), (0, 1, 0), color="#9A4E34")
    surf(m, "timber_pale", lambda U, V: f(U, V) * [0.95, 1, 0.9] + [0, 0.004, 0], np.linspace(-0.99, 0.99, 11), np.linspace(-1, 1, 9), (0, 1, 0), True)
    m.rod("timber_pale", (0, 0.02, 0), (0, 0.25, 0), 0.005, 7, caps=True)
    sail = np.array([[0.008, 0.07, 0.0], [0.008, 0.245, 0.0], [0.12, 0.08, 0.012]])
    for s in (1, -1):
        m.add("cloth", sail, np.tile([0, 0, s * 1.0], (3, 1)), sail[:, :2], [(0, 1, 2)], "#D8CDBA")
    for i, c in enumerate(("#B08A4A", "#3F6A70", "#9A4E34", "#66754A", "#B08A4A")):
        m.box("timber_pale", (0.055, 0.055, 0.055), [(0.25, 0.0275, 0.05), (0.315, 0.0275, 0.06), (0.28, 0.0825, 0.055), (0.20, 0.0275, 0.16), (0.36, 0.0275, 0.17)][i], ry(17 * i), bevel=0.004, color=c)
    m.sphere("leather", 0.075, (-0.27, 0.075, 0.10), 16, 10, color=(1.3, 0.8, 0.6))


def lay_rows(m, d0, d1, w, step=2.0):
    """A way marked in the harbour floor: rows of shell scales laid flush from angle d0 to d1, w metres to each side of the middle."""
    t = np.linspace(-math.pi / 2, math.pi / 2, 11)
    n, k = int((d1 - d0) / step), 4
    up = np.array([0, 1.0, 0])
    for i in range(n):
        R = radius(d0 + step * i)[0]
        L = math.radians(step) * R
        for j in range(k - i % 2):
            x0 = w * (2 * (j + 0.5 + 0.5 * (i % 2)) / k - 1)
            for f0, f1, tone, y in ((1.0, 0.91, 0.80, 0.006), (0.78, 0.0, 0.62 if (i + j) % 3 else 0.50, 0.006)):
                ring = lambda f: np.array([spot(d0 + step * (i + 1) - step * f * math.cos(a) * 1.0, x0 + f * w / k * math.sin(a), y) for a in t])
                A = ring(f0)
                B = ring(f1) if f1 else np.array([spot(d0 + step * (i + 1) - 0.1, x0, y)])
                q, o = np.arange(len(t) - 1), len(t)
                idx = np.vstack([np.column_stack([q, q + 1, q + o + 1]), np.column_stack([q, q + o + 1, q + o])]) if f1 else np.column_stack([q * 0 + o, q, q + 1])
                P = np.vstack([A, B])
                m.add(SHELL, P, np.tile(up, (len(P), 1)), P[:, [0, 2]], idx, tone * np.array(BONE))


def growth_lines(m, d0, d1, step, width=0.05, way=(999, 0)):
    """Where the floor of a chamber was laid on, band by band: thin copper let in from wall to wall."""
    for d in np.arange(d0, d1, step):      # `way`: the angle from which a way is marked down the middle, and its half width
        x = np.linspace(-1, 1, 15) * rf.FLOOR_W * radius(d)[1] * 0.985
        bend = 1.1 * (1 - np.linspace(-1, 1, 15) ** 2)      # bowed towards the mouth, as the growth rings of a shell are
        P = np.vstack([[spot(d - bend[k] + s * math.degrees(width / 2 / radius(d)[0]), x[k], 0.0045) for k in range(15)] for s in (-1, 1)])
        q = np.array([k for k in range(14) if d < way[0] - 3 or min(abs(x[k]), abs(x[k + 1])) > way[1]])
        m.add("steel_bright", P, np.tile([0, 1.0, 0], (30, 1)), P[:, [0, 2]], np.vstack([np.column_stack([q, q + 1, q + 16]), np.column_stack([q, q + 16, q + 15])]), "#7A5038")


def stains(m, at, r, seed=0, n=5):
    """Oil and rubber trodden into a floor: thin coats, one over the other."""
    g = np.random.default_rng(seed)
    for i in range(n):
        a = np.linspace(0, 2 * math.pi, 15)[:-1]
        k = r * (0.25 + 0.5 * g.random())
        c = np.asarray(at, float) + [r * (g.random() - 0.5), 0.0032 + 0.0005 * i, r * (g.random() - 0.5)]
        P = c + np.column_stack([k * np.cos(a) * (1 + 0.3 * (g.random(14) - 0.5)), 0 * a, k * np.sin(a) * (0.6 + 0.3 * (g.random(14) - 0.5))])
        m.add("stain", np.vstack([[c], P]), np.tile([0, 1.0, 0], (15, 1)), np.zeros((15, 2)), [(0, 1 + (j + 1) % 14, 1 + j) for j in range(14)])
