"""What every Burrow & Daughters place needs: rock with holes in it, pads, locks, stairs and rooms."""
import math

import numpy as np

from ..kit import drift
from ..kit.mesh import Mesh, _rgb, align_y, rx, ry
from ..kits import burrow as B
from ..kits import props_burrow as pb
from ..kits import props_lantern as pl

WARM_LIGHT = "#FFC98A"
FLAT = rx(-90)


def facing(d):
    """Rotation that turns +Z to direction d."""
    return align_y(d) @ rx(-90)


def surface_nets(f, lo, hi, h):
    """Mesh of f = 0 on a grid of size h: (points, triangles). Triangles wind so that they face where f > 0."""
    n = np.ceil((np.asarray(hi) - lo) / h).astype(int) + 1
    ax = [lo[i] + h * np.arange(n[i]) for i in range(3)]
    v = np.stack([f(np.stack(np.meshgrid([x], ax[1], ax[2], indexing="ij"), 3))[0] for x in ax[0]])
    neg = v < 0
    tot, cnt = np.zeros((*(n - 1), 3)), np.zeros(n - 1)
    cr = [(a >> 0 & 1, a >> 1 & 1, a >> 2 & 1) for a in range(8)]
    cut = lambda o: tuple(slice(o[i], n[i] - 1 + o[i]) for i in range(3))
    for a in cr:
        for k in range(3):
            if a[k]:
                continue
            b = tuple(a[i] + (i == k) for i in range(3))
            va, vb = v[cut(a)], v[cut(b)]
            hit = neg[cut(a)] != neg[cut(b)]
            t = np.where(hit, va / np.where(hit, va - vb, 1), 0)
            for i in range(3):
                tot[..., i] += np.where(hit, a[i] + (t if i == k else 0), 0)
            cnt += hit
    has = cnt > 0
    ids = np.full(n - 1, -1)
    ids[has] = np.arange(has.sum())
    P = (np.argwhere(has) + tot[has] / cnt[has][:, None]) * h + lo
    T = []
    for k in range(3):
        u, w = (k + 1) % 3, (k + 2) % 3
        s0, s1 = [slice(1, n[i] - 1) for i in range(3)], [slice(1, n[i] - 1) for i in range(3)]
        s0[k], s1[k] = slice(0, n[k] - 1), slice(1, n[k])
        e = np.argwhere(neg[tuple(s0)] != neg[tuple(s1)])
        o = np.ones(3, int)
        o[k] = 0
        e = e + o
        q = []
        for du, dw in ((1, 1), (0, 1), (0, 0), (1, 0)):
            c = e.copy()
            c[:, u] -= du
            c[:, w] -= dw
            q.append(ids[tuple(c.T)])
        q = np.stack(q, 1)
        back = ~neg[tuple(s0)][tuple((e - o).T)]
        q[back] = q[back][:, ::-1]
        T += [q[:, [0, 1, 2]], q[:, [0, 2, 3]]]
    return P, np.vstack(T)


def right_way(P, N, T, flat=False):
    """Gives corners of their own to triangles that the smooth normals would turn inside out (or to all, if `flat`)."""
    g = np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]])
    ln = np.linalg.norm(g, axis=1)
    T, g = T[ln > 1e-9], g[ln > 1e-9] / ln[ln > 1e-9, None]
    bad = np.ones(len(T), bool) if flat else (N[T].sum(1) * g).sum(1) < 0.15
    n = len(P)
    T, own = T.copy(), T[bad]
    T[bad] = n + np.arange(3 * len(own)).reshape(-1, 3)
    return np.vstack([P, P[own].reshape(-1, 3)]), np.vstack([N, np.repeat(g[bad], 3, axis=0)]), T


# ---------------------------------------------------------------- rock made from distance fields
def ell(p, c, s):
    """Rough distance to an ellipsoid. Negative is inside."""
    q = (p - np.asarray(c, float)) / s
    r = np.linalg.norm(q, axis=-1)
    return (r - 1) * r / np.maximum(np.linalg.norm(q / s, axis=-1), 1e-6)


def slab(p, lo, hi, soft=0.0):
    """Distance to a box, with rounded corners if `soft`."""
    lo, hi = np.asarray(lo, float), np.asarray(hi, float)
    q = np.abs(p - (lo + hi) / 2) - (hi - lo) / 2 + soft
    return np.linalg.norm(np.maximum(q, 0), axis=-1) + np.minimum(q.max(-1), 0) - soft


def rough(p, amp, size, seed):
    return amp * (B.fbm(p / size, 3, seed) - 0.5)


def foot(d, q, k=2.5, land=-0.2):
    """Heaps the foot of a hill `d` out onto open ground at y = `land`, over about `k` metres, so that the two do not meet in a line.
    Past that the surface runs on down under the land: see `sunk` in `Rock.mesh`."""
    g = q[..., 1] - land + 0.04 + 0.12 * np.maximum(d, 0)
    return np.minimum(d, g) - np.maximum(k - np.abs(d - g), 0) ** 2 / (4 * k)


def beds(p, seed=90):
    """Paints a hill of Oru: beds of stone where it is steep, as on the cliffs of client/world/world.gd, and the sand of the land `p` where it can lie."""
    sand = np.array(drift.lie(p, drift.SAND)["color"]) * drift.MEAN["sand"]
    mid, dark, pale = (_rgb(c) for c in ("#A86E4D", "#73442F", "#CC9E75"))

    def paint(P, N):
        h = P[:, 1] + 2.4 * B.fbm(P / [23, 60, 23], 2, seed)
        bed = np.sin(h * 1.9) + 0.7 * np.sin(h * 3.7 + 1.3)
        c = mid + (dark - mid) * np.clip(bed - 0.2, 0, 1)[:, None] * 0.7
        c = c + (pale - c) * np.clip(-bed - 0.5, 0, 1)[:, None] * 0.5
        lies = np.clip((N[:, 1] - 0.62 + 0.3 * (B.fbm(P / 5.0, 3, seed + 1) - 0.5)) / 0.2, 0, 1)
        lies = np.maximum(lies, np.clip((3.0 + 5 * (B.fbm(P / [9, 30, 9], 2, seed + 2) - 0.5) - P[:, 1]) / 2.0, 0, 1))[:, None]      # and it is heaped along the foot
        return (0.72 * c + (sand - 0.72 * c) * lies) / 0.603      # the mean of the texture
    return paint


class Rock:
    """Rock where f(points) < 0, inside the box lo..hi."""

    def __init__(self, f, lo, hi):
        self.f, self.lo, self.hi = f, np.asarray(lo, float), np.asarray(hi, float)

    def mesh(self, cell=1.5, tint=B.GREY, mat="hill_stone", seed=80, clear=(), bores=(), flat=False, vary=0.7, sunk=None):
        """`clear` lists boxes (lo, hi) of doorways that the cut face of the rock would otherwise hang across.
        `flat` gives every face its own direction, for broken stone. `vary` is how uneven the colour is, and `tint` may be a function of the points and their normals. What lies wholly under y = `sunk` is left out.
        `mat` is one that wraps, as the faces get no uv. `bores` lists tunnels (yaw, from, to, floor) that run out from the origin towards -Z before `yaw`."""
        P, T = surface_nets(self.f, self.lo, self.hi, cell)
        if sunk is not None:
            T = T[P[T][..., 1].max(1) > sunk]
        for lo, hi in clear:
            T = T[~np.all((P[T].max(1) > np.asarray(lo, float)) & (P[T].min(1) < np.asarray(hi, float)), axis=1)]
        for yaw, r0, r1, y in bores:  # round holes for tunnels: points inside move out to the edge, so the hole is clean
            q = P @ ry(yaw)
            x, h = q[:, 0], (q[:, 1] - y - 1.5) * 1.2
            k = np.maximum(np.abs(x), np.abs(h)) / 1.95
            on = (k < 1) & (-q[:, 2] > r0) & (-q[:, 2] < r1)
            T = T[~on[T].all(1)]
            q[on, 0], q[on, 1] = x[on] / np.maximum(k[on], 0.05), h[on] / np.maximum(k[on], 0.05) / 1.2 + y + 1.5
            w = np.array([(i, j, 6 - i - j) for i in range(7) for j in range(7 - i)]) / 6.0
            c = np.einsum("kv,tvi->tki", w, q[T])  # a face may cross the tunnel with all its corners outside
            T = T[~((np.abs(c[..., 0]) < 1.74) & (c[..., 1] > y + 0.03) & (c[..., 1] < y + 2.9) & (-c[..., 2] > r0) & (-c[..., 2] < r1)).any(1)]
            P = q @ ry(yaw).T
        e = np.eye(3) * cell * 0.6
        N = np.stack([self.f(P + e[i]) - self.f(P - e[i]) for i in range(3)], 1)
        N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-9)
        P, N, T = right_way(P, N, T, flat)
        col = np.clip((1 - 0.08 * vary + vary * (B.fbm(P / 7.0, 3, seed) - 0.5))[:, None] * (tint(P, N) if callable(tint) else np.asarray(tint)), 0, 1)
        use, inv = np.unique(T, return_inverse=True)
        return Mesh().add(mat, P[use], N[use], np.zeros((len(use), 2)), inv.reshape(-1, 3), col[use])

    def solids(self, p, cell=4.0, keep_out=()):
        """Coarse boxes that stay under the surface. `keep_out` lists boxes (lo, hi) of rooms with walls of their own."""
        n = np.ceil((self.hi - self.lo) / cell).astype(int)
        c = np.stack(np.meshgrid(*[self.lo[i] + cell * (np.arange(n[i]) + 0.5) for i in range(3)], indexing="ij"), 3)
        on = self.f(c) < -0.75 * cell
        for a, b in keep_out:
            on &= ~np.all((c + cell / 2 > np.asarray(a) - 0.4) & (c - cell / 2 < np.asarray(b) + 0.4), axis=3)
        for i, j, k in np.argwhere(on):
            if not on[i, j, k]:
                continue
            i1, j1, k1 = i + 1, j + 1, k + 1
            while i1 < n[0] and on[i1, j, k]:
                i1 += 1
            while k1 < n[2] and on[i:i1, j, k1].all():
                k1 += 1
            while j1 < n[1] and on[i:i1, j1, k:k1].all():
                j1 += 1
            on[i:i1, j:j1, k:k1] = False
            q0, q1 = self.lo + cell * np.array([i, j, k]), self.lo + cell * np.array([i1, j1, k1])
            p.collide(q1 - q0, (q0 + q1) / 2)

    def skin(self, p, cell=4.0, near=None, keep_out=(), sink=0.1, thick=None, fine=False):
        """Tilted slabs that follow the surface closely, so that nobody sinks into a slope. `near(points)` picks where they are
        wanted; `thick` ones leave no room to stand between them and `solids`; `keep_out` lists boxes (lo, hi) that people walk in. `solids` fills the inside for ships.
        `fine` fits each to what it covers and breaks up those that don't lie well: many more pieces, for hills that people walk over."""
        grad = lambda P, e: np.stack([self.f(P + d) - self.f(P - d) for d in np.eye(3) * e], 1) / (2 * e)

        def settle(P, w):
            """Points near the surface brought on to it, the way it faces there, and how far off it is under a piece of `w`."""
            for _ in range(3):
                g = grad(P, 0.3)
                P = P - g * (self.f(P) / np.maximum((g * g).sum(1), 0.25))[:, None]
            N = grad(P, w * 0.375)
            N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-9)
            R = np.array([align_y(n) for n in N]).reshape(-1, 3, 3)
            over = np.array([self.f(P + R[:, :, 0] * a * w + R[:, :, 2] * b * w) for a in (-0.4, 0, 0.4) for b in (-0.4, 0, 0.4)])
            return P, N, R, over

        P, _ = surface_nets(self.f, self.lo, self.hi, cell)
        t, w, count = thick or cell * 0.4, cell * 1.2, 0
        while len(P):
            P, N, R, over = settle(P, w)
            lift, split, on = np.zeros(len(P)), np.zeros(len(P), bool), np.ones(len(P), bool)
            if fine:
                flat = (N[:, 1] > 0.6) | (P[:, 1] < 2.0)       # where it can be stood on or walked up to, in the middle of what it covers; elsewhere no ledge may stick out
                lift = np.where(flat, (over.max(0) + over.min(0)) / 2, np.clip(over.max(0), 0, 0.5))
                split = (over.max(0) - over.min(0) > 0.4) & (w > 1.2)
                on = ~split & (over.max(0) < 0.9)           # one that hangs out over a sawn edge is left out
            T = np.full(len(P), t)
            if fine:        # nor may the underside or an end of a thick one come out of the rock somewhere else
                out = lambda deep: np.max([self.f(P - N * (sink + lift + deep)[:, None] + R[:, :, 0] * a * w + R[:, :, 2] * b * w) for a in (-0.5, 0, 0.5) for b in (-0.5, 0, 0.5)], 0)
                for thin in (t / 2, t / 4, 0.3):
                    T = np.where(np.maximum(out(T), out(T / 2)) > 0, min(thin, t), T)
                on &= out(0 * T) < 0.35
            C = P - N * (T / 2 + sink + lift)[:, None]
            if near is not None:
                on &= near(P)
                split &= near(P)
            half = np.abs(N) * T[:, None] / 2 + np.sqrt(np.maximum(1 - N * N, 0)) * w * 0.62
            for a, b in keep_out:
                on &= ~np.all((C + half > np.asarray(a, float)) & (C - half < np.asarray(b, float)), axis=1)
            for c, r, deep in zip(C[on], R[on], T[on]):
                p.collide((w, deep, w), c, r)
            count += int(on.sum())
            P = np.concatenate([P[split] + (R[split][:, :, 0] * a + R[split][:, :, 2] * b) * w / 4 for a in (-1, 1) for b in (-1, 1)])
            w = w / 2 * 1.1
        return count

    def hit(self, at, d):
        """First point of the surface from `at` along `d`, and the way it faces."""
        at, d = np.asarray(at, float), np.asarray(d, float) / np.linalg.norm(d)
        q = at + d * np.arange(0, 260, 0.25)[:, None]
        k = np.nonzero(self.f(q) < 0)[0]
        assert len(k), "missed the rock"
        q = q[k[0]]
        n = np.array([self.f(q + e) - self.f(q - e) for e in np.eye(3) * 1.5])
        return q, n / np.linalg.norm(n)

    def stand(self, p, piece, at, d, scale=1.0, sink=0.5, turn=0.0, lean=None, solid=True):
        """Stand a piece on the surface. `lean` replaces the surface's own direction."""
        q, n = self.hit(at, d)
        n = n if lean is None else np.asarray(lean, float) / np.linalg.norm(lean)
        p.put(piece, q - n * sink, scale=scale, rot=align_y(n) @ ry(turn), solid=solid)
        return q, n


# ---------------------------------------------------------------- parts of places
def doorway(p, name, at, yaw=0, mat="orange_panel", label=""):
    """Bulkhead with a sliding leaf in a tunnel."""
    p.put("bw_bulkhead", at, yaw)
    p.moving(name, "door", B.door_leaf(mat, label), at, ry(yaw) @ np.array([-1.32, 0, 0]), 0.9, yaw=yaw, radius=1.8)


def room_lamp(p, room, at, yaw=0.0, x=0.0, z=0.0, piece="bw_lamp_big", **k):
    """Hang a lamp from the rock over a point of a room piece. `at` and `yaw` are the room's own."""
    p.put(piece, np.asarray(at, float) + ry(yaw) @ np.array([x, B.roof(room, x, z), z]), yaw, **k)


def roof_over(m, x, z):
    """Height of the lowest vault over (x, z) in a mesh, for hanging things from rock that a site made itself."""
    best = []
    for q, n, uv, c, i in m.parts[B.STONE]:
        t = q[i]
        a, b, c = t[:, 0], t[:, 1], t[:, 2]
        d = (b[:, 0] - a[:, 0]) * (c[:, 2] - a[:, 2]) - (c[:, 0] - a[:, 0]) * (b[:, 2] - a[:, 2])
        d = np.where(np.abs(d) < 1e-9, np.nan, d)
        u = ((x - a[:, 0]) * (c[:, 2] - a[:, 2]) - (c[:, 0] - a[:, 0]) * (z - a[:, 2])) / d
        v = ((b[:, 0] - a[:, 0]) * (z - a[:, 2]) - (x - a[:, 0]) * (b[:, 2] - a[:, 2])) / d
        y = a[:, 1] + u * (b[:, 1] - a[:, 1]) + v * (c[:, 1] - a[:, 1])
        best += list(y[(u >= 0) & (v >= 0) & (u + v <= 1) & (y > 1.9)])
    return float(min(best))


SAGE, OCHRE, BLUE, ROSE = "#6F8F80", "#B08A4E", "#5C7484", "#9A6450"


class Walls:
    """Things fixed to the walls of one room. `side` is w, e, n (by the arch) or s (the far wall), and `a` runs along it:
    along z for w and e, along x for n and s. The mesh is in the place's own axes, and `turn` is how the room stands in them."""
    FACE = {"w": 90, "e": -90, "n": 0, "s": 180}

    def __init__(self, p, m, o, half, turn=0):
        self.p, self.m, self.o, self.half, self.turn = p, m, np.asarray(o, float), half, turn
        self.face = {k: v + turn for k, v in self.FACE.items()}

    def at(self, side, a, y=0.0, off=0.0):
        d = self.half - off
        return self.o + ry(self.turn) @ np.array({"w": (-d, y, a), "e": (d, y, a), "n": (a, y, -d), "s": (a, y, d)}[side], float)

    def put(self, name, side, a, off=0.05, **k):
        self.p.put(name, self.at(side, a, 0, off), self.face[side], **k)

    def fix(self, draw, side, a, y, *args, off=0.0, **k):
        draw(self.m, self.at(side, a, y, off), self.face[side], *args, **k)

    def boards(self, sides, color, arch=2.3, high=1.06, arches="n"):
        """Painted boards to waist height under a timber rail. They stop short of the arch, on the sides that have one."""
        h = self.half
        for side in sides:
            for a, b in ((-h + 0.002, -arch), (arch, h - 0.002)) if side in arches else ((-h + 0.002, h - 0.002),):  # into the corners: the boards of two walls meet
                n = round((b - a) / 0.2)
                w = (b - a) / n
                self.m.box("timber_dark", (b - a, high - 0.02, 0.016), self.at(side, (a + b) / 2, high / 2, 0.006), ry(self.face[side]), bevel=0, color=0.6)  # dark joints
                for i in range(n):
                    c = np.asarray(B._rgb(color)) * (0.92 + 0.12 * ((i * 7 + len(side)) % 5) / 4)
                    self.m.box("white", (w - 0.008, high - 0.1, 0.018), self.at(side, a + w * (i + 0.5), 0.1 + (high - 0.1) / 2, 0.011), ry(self.face[side]), bevel=0.003, color=c, skip="-z-y+y")
                for y, t, d, k in ((0.055, 0.11, 0.026, "timber_dark"), (high + 0.02, 0.05, 0.036, "timber"), (high - 0.05, 0.1, 0.008, "timber_dark")):
                    self.m.box(k, (b - a - (0.06 if side in "ns" and side not in arches else 0), t, d), self.at(side, (a + b) / 2, y, d / 2), ry(self.face[side]), bevel=0.004)

    def grab_rail(self, side, a, b, y=0.86):
        """A rail to walk along with a bad leg, on brackets, its ends turned back to the wall."""
        r = lambda s, d: self.at(side, s, y, d)
        self.m.tube("timber_pale", [r(a, 0.02), r(a, 0.065), r(a + 0.02, 0.085), r(b - 0.02, 0.085), r(b, 0.065), r(b, 0.02)], 0.019, 12)
        for s in np.linspace(a, b, max(3, round((b - a) / 0.9) + 1))[1:-1]:
            self.m.tube("steel_satin", [r(s, 0.02), r(s, 0.085)], 0.009, 8)

    def quilt(self, side, a, y, w, h, i):
        """A quilt hung to be looked at, from a pole on two pegs."""
        r = lambda s, d, e=0.0: self.at(side, s, y + h / 2 + 0.03 + e, d)
        self.m.rod("timber_dark", r(a - w / 2 - 0.09, 0.05), r(a + w / 2 + 0.09, 0.05), 0.014, seg=14, caps=True)
        for s in (a - w / 2 - 0.04, a + w / 2 + 0.04):
            self.m.rod("timber", r(s, 0.0, -0.016), r(s, 0.075, -0.016), 0.01, seg=10, caps=True)
        B.quilt(self.m, w, h, self.at(side, a, y, 0.04), ry(self.face[side]) @ rx(90), B.QUILTS[i % len(B.QUILTS)], seed=i)

    def herbs(self, side, a, cols, rows=1, first=0, y=1.78):
        """Pressed plants in frames, hung in rows."""
        pl.specimens(self.m, self.at(side, a, y, 0.002), self.face[side], cols, rows, first)

    def board(self, side, a, sheets, y=1.72):
        n = len(sheets)
        self.fix(pb.notice_board, side, a, y, sheets, cols=max(3, math.ceil(n / 2)) if n > 3 else n, w=0.16 + 0.31 * (max(3, math.ceil(n / 2)) if n > 3 else n), h=0.84 if n > 3 else 0.5, off=0.0)

    def sheet(self, side, a, kind, name, y=1.62):
        self.m.printed(kind, name, at=self.at(side, a, y, 0.002), rot=ry(self.face[side]), hold="two")


def family_room(p, at, yaw, i, beds, bare=False):
    """Two bunk beds, a dresser and a rug in a 6 m room whose arch faces +Z before `yaw`. Each `i` has its own colours and
    things on the walls; a `bare` one is left for its place to fill."""
    q, at = ry(yaw), np.array(at, float)
    put = lambda n, x, z, a=0, y=0.0, **k: p.put(n, q @ np.array([x, y, z]) + at, yaw + a, **k)
    p.put("bw_room_6", at, yaw)
    put("bw_bunk_" + "abc"[i % 3], -1.5, -2.9)
    put("bw_bunk_" + "abc"[(i + 1) % 3], 1.3, -2.9)
    put("bw_dresser", 2.92, 0.6, -90)
    put("bw_rug", -0.2, 0.2, 90 if i % 2 else 0)
    put("bw_chair", -2.2, 1.7, 130)
    room_lamp(p, "bw_room_6", at, yaw)
    p.light(q @ np.array([0, 2.7, 0.2]) + at, "#FFC080", 2.2, 7, far=40)
    p.probe(at + [0, 1.9, 0], (6.6, 4, 6.6), "#A08468", 0.45)
    for n, x in zip(beds, (-1.5, 1.3)):
        p.point(n, "bed", q @ np.array([x, 0, -1.5]) + at, 1.3, label="Sleep")
    if bare:
        return
    m = Mesh()
    r = Walls(p, m, at, 3.0, yaw + 180)
    r.boards("wen", (OCHRE, SAGE, ROSE, BLUE, "#A58A6A", "#7C8C5C")[i % 6], 1.9, 0.98)
    r.quilt("w", 1.2, 1.9, 1.4, 1.2, i + 1)
    r.fix(pb.sampler, "w", -2.05, 1.72, i)
    r.put("bw_hooks_2", "e", 0.7, 0.04)
    r.fix(pb.clock, "n", 2.45, 2.1, hour=(5 * i + 7) % 12, minute=(17 * i) % 60)
    kind = ("b_map", "b_cards", "b_find", "b_wed", "b_school", "b_quilt", "b_year", "b_soup", "b_listen", "b_birth")
    r.sheet("n", -2.5, "burrow", kind[i % 10])
    if i % 3 == 0:
        r.board("e", -1.6, [kind[(i + k) % 10] for k in (3, 5, 8)])
    elif i % 3 == 1:
        r.fix(pb.reading_shelf, "e", -1.6, 1.5, i)
    else:
        r.quilt("e", -1.7, 1.9, 1.1, 0.9, i + 2)
    p.own_mesh("_".join(("walls", beds[0])), m, far=45, indoors=True)


def lock(p, name, at, yaw=0, out="white_panel", inside="orange_panel"):
    """Airlock 4 m long, centred on `at`. Its outer door is at the -Z end before `yaw`."""
    at, q = np.asarray(at, float), ry(yaw)
    p.put("bw_lock_4", at, yaw)
    doorway(p, f"door_{name}_out", at + q @ np.array([0, 0, -1.55]), yaw, out)
    doorway(p, f"door_{name}_in", at + q @ np.array([0, 0, 1.55]), yaw, inside)
    p.light(at + [0, 2.3, 0], "#FFE3C0", 1.6, 5, far=40)
    size = np.abs(q @ np.array([3.6, 3.4, 3.1]))
    p.volume(f"interior_{name}", "interior", at + [0, 1.6, 0], size)


def tunnel_run(p, a, b, lamps=True, y=0.0):
    """Tunnels from (x, z) to (x, z) in a straight line along x or z. The length is a multiple of 2 m."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    L = np.linalg.norm(b - a)
    t, yaw = (b - a) / L, 0 if abs(b[0] - a[0]) < 0.01 else 90
    s, i = 0.0, 0
    while L - s > 1.9:
        k = 4 if L - s > 3.9 else 2
        c = a + t * (s + k / 2)
        p.put("bw_tunnel_2" if k == 2 else f"bw_tunnel_4{'abc'[i % 3]}", (c[0], y, c[1]), yaw)
        if lamps and k == 4:
            p.put("bw_bulk_lamp", (c[0], y + 2.93, c[1]), rot=ry(yaw) @ rx(90))
            p.light((c[0], y + 2.45, c[1]), WARM_LIGHT, 1.6, 6.5, far=45)
        s, i = s + k, i + 1


def pad(p, x, z, y=0.0, number="1", nx=4, nz=11, r=11.0):
    """Landing deck of 8 x 4 m pieces, centred on (x, z), with a marked ring. A Tern needs 4 x 11 of them."""
    for i in range(nx):
        for j in range(nz):
            p.put("bw_deck", (x + 8 * (i - (nx - 1) / 2), y, z + 4 * (j - (nz - 1) / 2)))
    m = Mesh()
    for i in range(72):
        if i % 6 != 5:
            t = math.radians(5 * i)
            m.box("yellow", (0.3, 0.008, 0.93 * r / 11), (x + r * math.cos(t), y + 0.004, z + r * math.sin(t)), ry(-5 * i), bevel=0)
    m.text("paint_white", number, 4.0, (x, y + 0.002, z + 2), FLAT, 0.006, color=0.85)
    for sx in (-1, 1):
        for j in range(3):
            c = (x + sx * (4 * nx - 0.5), y, z + (j - 1) * (2 * nz - 0.6))
            m.cyl("steel_dark", 0.12, 0.35, c, seg=20, bevel=0.02)
            m.sphere("lamp_green" if sx > 0 else "lamp_red", 0.13, np.array(c) + [0, 0.42, 0], seg=18, rings=10, color=0.6)
    p.own_mesh(f"pad_marks_{number}", m)
    p.volume(f"pad_{number}", "pad", (x, y + 5, z), (8 * nx, 10, 4 * nz))
    p.spawn(f"ship_pad_{number}", (x, y, z), 0)


def rails(p, a, b, y=0.0):
    """Guard rail from (x, z) to (x, z)."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    L = np.linalg.norm(b - a)
    n = max(1, round(L / 2.2))
    yaw = math.degrees(math.atan2(-(b - a)[1], (b - a)[0]))
    for i in range(n):
        c = a + (b - a) * (i + 0.5) / n
        p.put("st_rail_2", (c[0], y, c[1]), yaw, scale=(L / n / 2, 1, 1))


def barrel(x, z, along="z", y=0.0, half=2.0):
    """Box for `Rock.mesh(clear=...)`: the airlock or tunnel centred on (x, z)."""
    a, b = (1.7, half) if along == "z" else (half, 1.7)
    return (x - a, y - 0.4, z - b), (x + a, y + 2.9, z + b)


def wall(m, w, h, holes, rot, at, mat=B.STONE, color=B.WARM, t=0.4, rings=True):
    """Flat wall, face at local z=0 looking to +Z, from x=-w/2 to w/2 and y=0 to h, with tunnel arches at (x, y)."""
    q = Mesh()
    out = np.array([(w / 2, 0), (w / 2, h), (-w / 2, h), (-w / 2, 0)], float)
    low = [k for k in holes if k[1] == 0]
    if low:
        out = np.vstack([out, *[(B.ARCH + [x, 0])[::-1] for x, _ in sorted(low)]])
    # an arch above the ground is cut a hair low, because a tunnel's own floor lies in it
    B.upright(q, mat, out, t, (0, 0, -t), holes=[B.ARCH + [x, y - 0.012] for x, y in holes if y > 0], color=color)
    for i, (x, y) in enumerate(holes if rings else ()):
        g = Mesh()
        B.hoop(g, B.ARCH, 0.5, 0.34, 0.068, seed=3 + i)
        q.merge(g, (x, y, -0.05))
    B.wall_boxes(q, -w / 2, w / 2, 0, h, [(x + B.ARCH_HOLE[0], x + B.ARCH_HOLE[1], y, y + B.ARCH_HOLE[3]) for x, y in holes], -t, 0)
    m.merge(q, at, rot)


def stairwell(p, name, at, yaw=0, storeys=3):
    """Rock stairwell, 3.6 x 7.8 m inside, going up 4 m a storey. You come in at the +Z end.
    With an odd number of storeys you leave at the -Z end, otherwise at the +Z end."""
    H, W, D = 4.0 * storeys + 3.4, 3.6, 7.8
    m, q, at = Mesh(), ry(yaw), np.asarray(at, float)
    s = Mesh()
    top = 4.0 * storeys
    wall(s, W, H, [(0, 0)] + ([(0, top)] if storeys % 2 == 0 else []), ry(180), (0, 0, D / 2), rings=False)
    wall(s, W, H, [(0, top)] if storeys % 2 else [], ry(0), (0, 0, -D / 2))
    for x, a in ((-W / 2, 90), (W / 2, -90)):
        wall(s, D, H, [], ry(a), (x, 0, 0))
        # boards along the foot of the rock, and a lead with its clips that joins the lamps
        s.box("timber_dark", (0.03, 1.0, D - 0.06), (x - math.copysign(0.015, x), 0.5, 0), bevel=0)
        for i in range(39):
            s.box("white", (0.02, 0.9, 0.188), (x - math.copysign(0.038, x), 0.55, -3.8 + 0.2 * i), bevel=0.003, color=np.asarray(B._rgb(SAGE)) * (0.92 + 0.03 * (i * 7 % 5)))
        s.box("timber", (0.05, 0.05, D - 0.06), (x - math.copysign(0.04, x), 1.02, 0), bevel=0.004)
    s.tube("rubber", [(-W / 2 + 0.03, 1.05, 0.2), (-W / 2 + 0.03, H - 0.05, 0.2)], 0.014, 8)
    for i in range(int(H)):
        s.box("steel_satin", (0.02, 0.03, 0.06), (-W / 2 + 0.03, 1.3 + i * 0.98, 0.2), bevel=0.002)
    for i in range(storeys - 1):  # how high you have come, on the wall you climb towards
        e = -1 if i % 2 == 0 else 1
        face = ry(0 if e < 0 else 180)
        o = np.array([0, 4.0 * (i + 1), e * D / 2])
        s.text("white", f"{4 * (i + 1)} m", 0.62, o + face @ np.array([0.95, 1.55, 0.006]), face, 0.008, B.SERIF, color=(0.86, 0.80, 0.68))
        pb.sampler(s, o + face @ np.array([-0.35, 1.72, 0.002]), 0 if e < 0 else 180, seed=i + 1)
    s.box(B.STONE, (W, 0.4, D), (0, H + 0.2, 0), bevel=0, color=B.WARM, solid=True)
    s.box("concrete", (W, 0.3, D), (0, -0.15, 0), bevel=0, color=(0.62, 0.52, 0.42))
    s.collide((W + 0.2, 0.3, D + 0.2), (0, -0.15, 0))
    a = math.degrees(math.atan2(4.0, 5.1))
    for i in range(storeys):
        e = -1 if i % 2 == 0 else 1  # which way this flight climbs
        p.put("st_stair_4", at + q @ np.array([-0.85 * e, 4 * i, -2.55 * e]), yaw + (0 if e < 0 else 180), scale=(1, 1, 1.0625))
        s.box("grating", (W, 0.05, 1.38), (0, 4 * i + 3.975, e * 3.23), bevel=0)
        s.box("steel_dark", (W, 0.2, 0.1), (0, 4 * i + 3.86, e * 2.58), bevel=0)
        s.collide((W, 0.2, 1.38), (0, 4 * i + 3.9, e * 3.23))
        for x, w in ((0, 0.06), (-1.75, 0.3), (1.75, 0.3)):  # handrail, and the slot between the stair and each wall
            s.collide((w, 0.8, 6.4), (x, 4 * i + 2.75, 0), rx(-a * e))
        p.put("bw_bulk_lamp", at + q @ np.array([-W / 2 + 0.02, 4 * i + 2.6, 0]), yaw + 90)
        p.light(at + q @ np.array([0, 4 * i + 2.9, 0]), WARM_LIGHT, 2.0, 7, far=40)
    e = -1 if storeys % 2 else 1
    g = at + q @ np.array([0.88 * e, top, 2.52 * e])  # rail at the top, over the flight below
    p.put("st_rail_2", g, yaw, scale=(0.88, 1, 1), solid=False)
    s.collide((1.76, 1.1, 0.3), (0.88 * e, top + 0.55, 2.5 * e))
    m.merge(s, at, q)
    p.own_mesh(name, m)


def signs(p, items, name="signs"):
    """Painted boards: (text, at, yaw, size)."""
    m = Mesh()
    for text, at, yaw, size in items:
        m.merge(B.sign(text, size=size), at, ry(yaw))
    p.own_mesh(name, m, solid=False)


def yard(p, x0, x1, z0, z1):
    """Slab collider just under the levelled land, so that a walk check has ground to stand on."""
    p.collide((x1 - x0, 0.4, z1 - z0), ((x0 + x1) / 2, -0.42, (z0 + z1) / 2))


def ground(p, x0, x1, z0, z1, color):
    """Plain levelled land, for pictures and checks only: the world hides this group and draws its own."""
    m = Mesh().box("concrete", (x1 - x0, 0.06, z1 - z0), ((x0 + x1) / 2, -0.035, (z0 + z1) / 2), bevel=0, color=np.asarray(color) * 0.8)
    p.own_mesh("ground", m, group="standin_terrain", solid=False)


def underfloor(p, x0, x1, z0, z1, y=-0.45):
    """Dark ground under a run of rooms, so that no hairline between two floors shows the sky below."""
    p.own_mesh("underfloor", Mesh().box("black", (x1 - x0, 0.05, z1 - z0), ((x0 + x1) / 2, y, (z0 + z1) / 2), bevel=0, skip="-x+x-z+z"), solid=False, shadow=False)


def big_arch(m, w, h, pr, z=0.0, turn=0.0, mat=B.STONE, color=B.WARM, t=0.4, at=(0, 0, 0)):
    """Flat wall w x h with one big arch in the middle, looking to +Z before `turn`."""
    q = Mesh()
    out = np.vstack([[(w / 2, 0), (w / 2, h), (-w / 2, h), (-w / 2, 0)], pr[::-1]])
    B.upright(q, mat, out, t, (0, 0, -t), color=color)
    x, y = np.abs(pr[:, 0]).max(), pr[:, 1].max()
    B.wall_boxes(q, -w / 2, w / 2, 0, h, [(-x, x, 0, y)], -t, 0)
    m.merge(q, ry(turn) @ np.array([0, 0, z]) + at, ry(turn))
