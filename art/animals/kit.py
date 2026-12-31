"""Modelling and animation kit for the animals.

Everything here uses the game's axes: metres, +Y up, -Z forward, +X right.
Blender is only used to unwrap the surface and bake its textures; the .glb is
written directly, so there is no axis conversion to get wrong.

Joints have no rest rotation. A joint's rotation is therefore a plain turn
about the game axes: +X nose up, +Y turn left, +Z roll left.
"""
import os
import io, json, math, struct
import numpy as np

FPS = 30


# ---------------------------------------------------------------- small maths
def v3(*a):
    return np.array(a, dtype=float)


def unit(a):
    a = np.asarray(a, float)
    return a / max(np.linalg.norm(a), 1e-12)


def rx(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])


def ry(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])


def rz(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])


def euler(x=0.0, y=0.0, z=0.0):
    return ry(y) @ rx(x) @ rz(z)


def frame(d, hint):
    """Orthonormal frame with first column along d and second near hint."""
    x = unit(d)
    y = unit(np.asarray(hint) - x * np.dot(hint, x))
    return np.stack([x, y, np.cross(x, y)], 1)


def quat(m):
    """Rotation matrix to (x, y, z, w)."""
    t = np.trace(m)
    if t > 0:
        s = math.sqrt(t + 1) * 2
        q = [(m[2, 1] - m[1, 2]) / s, (m[0, 2] - m[2, 0]) / s, (m[1, 0] - m[0, 1]) / s, s / 4]
    else:
        i = int(np.argmax(np.diag(m)))
        j, k = (i + 1) % 3, (i + 2) % 3
        s = math.sqrt(max(1 + m[i, i] - m[j, j] - m[k, k], 1e-12)) * 2
        q = [0, 0, 0, (m[k, j] - m[j, k]) / s]
        q[i], q[j], q[k] = s / 4, (m[j, i] + m[i, j]) / s, (m[k, i] + m[i, k]) / s
    return unit(q)


def ease(x):
    x = min(max(x, 0.0), 1.0)
    return x * x * x * (x * (6 * x - 15) + 10)


def keys(t, *pts):
    """Eased curve through (time, value) points. Values may be arrays."""
    if t <= pts[0][0]:
        return np.asarray(pts[0][1], float) if np.ndim(pts[0][1]) else pts[0][1]
    for (t0, a), (t1, b) in zip(pts, pts[1:]):
        if t <= t1:
            e = ease((t - t0) / (t1 - t0))
            return np.asarray(a, float) * (1 - e) + np.asarray(b, float) * e
    return pts[-1][1]


SETTLED = False      # set while building clips that must begin and end in a shared pose


def wave(p, phase=0.0):
    """Sine of p turns. In settled clips it is shifted to pass through zero at p = 0."""
    w = math.sin(2 * math.pi * (p + phase))
    return w - math.sin(2 * math.pi * phase) if SETTLED else w


def outward(V, T):
    """Turn a closed surface the right way out if it is inside out."""
    a, b, c = V[T[:, 0]], V[T[:, 1]], V[T[:, 2]]
    return T if np.einsum("ij,ij->i", a, np.cross(b, c)).sum() > 0 else T[:, ::-1]


# ---------------------------------------------------------------- the creature
class Creature:
    def __init__(self, name, voxel, tris, seed=1):
        self.name, self.voxel, self.tris = name, voxel, tris
        self.bones, self.order = {}, []          # name -> (parent, head)
        self.prims, self.parts, self.legs = [], [], {}
        self.clips, self.meta, self.spread = [], {}, 14
        self.clench = 0.0        # and this much tighter, so lips meet
        self.gape = 0.0          # the jaw is modelled this far open, so there is a mouth inside; clips shut it
        self.rng = np.random.default_rng(seed)
        self.bone("root", None, (0, 0, 0))

    def bone(self, name, parent, head):
        assert name not in self.bones and (parent is None or parent in self.bones), name
        self.bones[name] = (parent, np.asarray(head, float))
        self.order.append(name)
        return name

    def chain(self, prefix, parent, pts):
        out = []
        for i, p in enumerate(pts):
            parent = self.bone(f"{prefix}{i + 1}", parent, p)
            out.append(parent)
        return out

    def ajar(self, p):
        """Where a point of the shut lower jaw is while modelling, with the jaw hanging open."""
        return self.head("jaw") + rx(-self.gape) @ (np.asarray(p, float) - self.head("jaw"))

    def shut(self, V):
        """The other way: points of the open jaw as they lie when it is shut."""
        return self.head("jaw") + (V - self.head("jaw")) @ rx(-self.gape)

    def head(self, b):
        return self.bones[b][1]

    # -- soft body, merged into one skin
    def tube(self, bones, pts, radii, k=0.05, flat=None):
        """Round cones between points; bones[i] owns the piece from pts[i]."""
        for i in range(len(pts) - 1):
            self.prims.append(("cone", bones[min(i, len(bones) - 1)], np.asarray(pts[i], float),
                               np.asarray(pts[i + 1], float), radii[i], radii[i + 1],
                               k if i == 0 else k * 0.12, flat))

    def blob(self, bone, c, r, k=0.05, rot=None, sign=1):
        self.prims.append(("blob", bone, np.asarray(c, float), np.asarray(r, float),
                           np.eye(3) if rot is None else rot, None, k, sign))

    @staticmethod
    def _dist(p, P):
        if p[0] == "cone":
            _, _, a, b, ra, rb, _, flat = p
            ab = b - a
            t = np.clip(((P - a) @ ab) / max(ab @ ab, 1e-9), 0, 1)
            d = P - a - t[..., None] * ab
            if flat is not None:
                d = d / np.asarray(flat, float)
            return np.linalg.norm(d, axis=-1) - (ra + (rb - ra) * t)
        _, _, c, r, rot, _, _, _ = p
        q = (P - c) @ rot
        k0 = np.linalg.norm(q / r, axis=-1)
        k1 = np.linalg.norm(q / (r * r), axis=-1)
        return k0 * (k0 - 1) / np.maximum(k1, 1e-9)

    def _bounds(self, p):
        if p[0] == "cone":
            s = np.max(p[7]) if p[7] is not None else 1
            r = max(p[4], p[5]) * max(s, 1)
            return np.minimum(p[2], p[3]) - r, np.maximum(p[2], p[3]) + r
        r = np.max(p[3])
        return p[2] - r, p[2] + r

    def skin_mesh(self):
        from skimage.measure import marching_cubes
        h = self.voxel
        bs = [self._bounds(p) for p in self.prims]
        lo = np.min([b[0] for b in bs], 0) - 4 * h
        hi = np.max([b[1] for b in bs], 0) + 4 * h
        n = np.ceil((hi - lo) / h).astype(int) + 1
        F = np.full(n, 10 * h + 1.0, np.float32)
        for p, (a, b) in zip(self.prims, bs):
            k = p[6]
            i0 = np.maximum(((a - k * 1.5 - 3 * h - lo) / h).astype(int), 0)
            i1 = np.minimum(((b + k * 1.5 + 3 * h - lo) / h).astype(int) + 2, n)
            g = np.stack(np.meshgrid(*[lo[j] + h * np.arange(i0[j], i1[j]) for j in range(3)],
                                     indexing="ij"), -1)
            d = self._dist(p, g).astype(np.float32)
            S = tuple(slice(i0[j], i1[j]) for j in range(3))
            f = F[S]
            if p[0] == "blob" and p[7] < 0:      # carve
                u = np.clip(0.5 - 0.5 * (f + d) / k, 0, 1)
                F[S] = f * (1 - u) + (-d) * u + k * u * (1 - u)
            else:
                u = np.clip(0.5 + 0.5 * (f - d) / k, 0, 1)
                F[S] = f * (1 - u) + d * u - k * u * (1 - u)
        V, T, _, _ = marching_cubes(F, 0.0, spacing=(h, h, h))
        return V + lo, outward(V + lo, T)

    def skin_weights(self, V, T):
        """Weight by closeness to each bone's flesh, limited to neighbouring bones."""
        names = self.order
        D = np.full((len(V), len(names)), 1e9)
        R = np.zeros(len(names))
        for p in self.prims:
            if p[0] == "blob" and p[7] < 0:
                continue
            i = names.index(p[1])
            D[:, i] = np.minimum(D[:, i], self._dist(p, V))
            r = 0.5 * (p[4] + p[5]) if p[0] == "cone" else float(np.min(p[3]))
            R[i] = max(R[i], r)
        # joints up to two steps apart may share skin; anything further is another limb
        n = len(names)
        A = np.eye(n, dtype=bool)
        for i, b in enumerate(names):
            if self.bones[b][0]:
                j = names.index(self.bones[b][0])
                A[i, j] = A[j, i] = True
        near = (A.astype(int) @ A.astype(int)) > 0
        best = np.argmin(D, 1)
        fall = np.maximum(R[best] * 0.22, self.voxel)[:, None]
        W = np.exp(-np.clip((D - D[np.arange(len(V)), best][:, None]) / fall, 0, 50))
        W *= near[best]
        W /= W.sum(1, keepdims=True)
        # spread along the surface so no two neighbours are pulled apart
        from scipy.sparse import coo_matrix, diags
        E = np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]])
        E = np.concatenate([E, E[:, ::-1]])
        M = coo_matrix((np.ones(len(E)), (E[:, 0], E[:, 1])), shape=(len(V),) * 2).tocsr()
        M = diags(1 / np.maximum(np.asarray(M.sum(1)).ravel(), 1)) @ M
        for _ in range(self.spread):
            W = 0.5 * W + 0.5 * (M @ W)
        return self._norm(W)

    @staticmethod
    def _norm(W):
        keep = np.argsort(-W, 1)[:, :4]
        M = np.zeros_like(W)
        np.put_along_axis(M, keep, np.take_along_axis(W, keep, 1), 1)
        M[M < 0.01] = 0
        return M / M.sum(1, keepdims=True)

    # -- separate hard or thin parts: teeth, claws, eyes, plates, fins
    def part(self, V, T, weights, col, rough=0.5, bump=0.0, glow=0.0, facet=False, detail=0.6, thin=0.0,
             eye=0, rest=None, stick=None):
        """weights: bone name, a list of {bone: weight} per vertex, or "skin" to move with the skin beneath.

        col: a colour, one per vertex, a function of the points, or None (or a number) for the skin's own colour
        (times that number). detail: strength of the fine relief. thin: how much light comes through.
        eye: 1 an eye, 2 a dark bead; `rest` is then the direction from the middle of the ball, +Z looking out.
        stick: (point, depth) moves the part so that the point lies on the skin, that far above it; a third entry is a direction to
        turn until it stands straight off the skin.
        """
        V = np.asarray(V, float)
        T = outward(V - V.mean(0), np.asarray(T, int))
        if facet:                                    # hard edges: no shared corners
            V, T = V[T].reshape(-1, 3), np.arange(T.size).reshape(-1, 3)
        n, tint = len(V), None
        if callable(col):
            col = col(V)
        elif col is None or np.ndim(col) == 0:
            tint, col = 1.0 if col is None else float(col), np.ones(3)
        full = lambda x: np.broadcast_to(np.asarray(x, float), (n,)).copy()
        self.parts.append(dict(V=V, T=T, who=weights, tint=tint, stick=stick,
                               col=np.broadcast_to(np.asarray(col, float), (n, 3)).copy(),
                               rough=full(rough), bump=full(bump), glow=full(glow), detail=full(detail),
                               thin=full(thin), eye=full(eye), rest=None if rest is None else np.asarray(rest, float)))

    def settle(self, V, N, W, col):
        """Parts that follow the skin take their place, colour and weights from it."""
        from scipy.spatial import cKDTree
        tree = cKDTree(V)
        for p in self.parts:
            if p["stick"] is not None:
                at, deep = np.asarray(p["stick"][0], float), p["stick"][1]
                d, i = tree.query(at, k=6)
                w = 1 / np.maximum(d, 1e-9)
                n = unit(N[i].T @ w)
                near = V[i].T @ (w / w.sum())
                if len(p["stick"]) > 2:                   # and turns to face the way the skin does there
                    a, b = unit(p["stick"][2]), n
                    v, k = np.cross(a, b), 1 + a @ b
                    K = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
                    p["V"] = at + (p["V"] - at) @ (np.eye(3) + K + K @ K / k).T
                p["V"] += n * (np.dot(near - at, n) + deep)
            if p["tint"] is not None or p["who"] == "skin":
                d, i = tree.query(p["V"], k=4)
                w = 1 / np.maximum(d, 1e-6) ** 2
                w /= w.sum(1, keepdims=True)
                if p["tint"] is not None:
                    p["col"] = (col[i] * w[..., None]).sum(1) * p["tint"]
                    if "shade" in p:
                        p["col"] = p["col"] * p["shade"][:, None]
                if p["who"] == "skin":
                    p["W"] = self._norm((W[i] * w[..., None]).sum(1))
            if "W" not in p:
                p["W"] = self.part_weights(p)

    def part_weights(self, p):
        W = np.zeros((len(p["V"]), len(self.order)))
        if isinstance(p["who"], str):
            W[:, self.order.index(p["who"])] = 1
        else:
            for i, w in enumerate(p["who"]):
                for b, x in w.items():
                    W[i, self.order.index(b)] = x
        return W

    def loft(self, bone, pts, radii, col, sides=12, steps=4, hint=None, ridges=None, rough=0.45, bump=0.1, **k):
        """Smooth round body through the points. A radius may be (along hint, across it).

        bone: a name, or a list with one name per span; neighbours then share the skin at each joint.
        ridges: (how many, how deep) lengthwise ribs, as on a horn.
        """
        from scipy.interpolate import CubicSpline, PchipInterpolator
        P = np.array([np.asarray(p, float) for p in pts])
        R = np.array([np.broadcast_to(np.asarray(r, float), (2,)) for r in radii])
        n = len(P)
        at = np.concatenate([[0], np.cumsum(np.maximum(np.linalg.norm(np.diff(P, axis=0), axis=1), 1e-9))])
        at /= at[-1]
        ts = np.concatenate([np.linspace(at[i], at[i + 1], steps, endpoint=False) for i in range(n - 1)] + [[1.0]])
        C = CubicSpline(at, P)(ts) if n > 2 else P[0] + ts[:, None] * (P[1] - P[0])
        Q = np.maximum(PchipInterpolator(at, R)(ts), 1e-5) if n > 2 else R[0] + ts[:, None] * (R[1] - R[0])
        D = np.gradient(C, ts, axis=0)
        D /= np.linalg.norm(D, axis=1, keepdims=True)
        # round off both ends
        end = lambda i, w: [(C[i] + D[i] * w * Q[i].min() * a, Q[i] * b, D[i], ts[i]) for a, b in (((0.30, 0.86), (0.48, 0.55), (0.56, 0.02)) if sides > 9 else ((0.35, 0.70), (0.50, 0.02)))]
        rows = (end(0, -1)[::-1] if sides > 9 else []) + list(zip(C, Q, D, ts)) + end(len(C) - 1, 1)
        h = np.asarray(hint if hint is not None else (0.03, 1, 0.02) if abs(D[0][1]) < 0.9 else (0, 0.02, 1), float)
        V, who, S = [], [], []
        ang = 2 * math.pi * np.arange(sides) / sides
        for c, q, d, t in rows:
            f = frame(d, h)
            h = f[:, 1]                               # carried along, so the body does not twist
            rib = 1 - (ridges[1] * (0.5 - 0.5 * np.cos(ang * ridges[0])) if ridges else 0 * ang)
            V.append(c + (rib * np.cos(ang))[:, None] * q[0] * f[:, 1] + (rib * np.sin(ang))[:, None] * q[1] * f[:, 2])
            S.append(np.full(sides, t))
            if not isinstance(bone, str):
                x = np.interp(t, at, np.arange(n))
                i = min(int(x), n - 2); g = x - i; w = {bone[i]: 1.0}
                if g < 0.3 and i > 0: w = {bone[i]: 0.5 + g / 0.6, bone[i - 1]: 0.5 - g / 0.6}
                if g > 0.7 and i < n - 2: w = {bone[i]: 0.5 + (1 - g) / 0.6, bone[i + 1]: 0.5 - (1 - g) / 0.6}
                who += [w] * sides
        V, S, m = np.concatenate(V), np.concatenate(S), len(rows)
        j = np.arange(sides); j2 = (j + 1) % sides
        T = np.concatenate([np.concatenate([np.stack([i * sides + j, i * sides + j2, (i + 1) * sides + j2], 1),
                                            np.stack([i * sides + j, (i + 1) * sides + j2, (i + 1) * sides + j], 1)]) for i in range(m - 1)]
                           + [np.stack([np.zeros(sides - 2, int), j[2:], j[1:-1]], 1),
                              np.stack([np.zeros(sides - 2, int), j[1:-1], j[2:]], 1) + (m - 1) * sides])
        if callable(col) and col.__code__.co_argcount == 2:
            col = col(V, S)                           # also told how far along it is, 0 to 1
        self.part(V, T, bone if isinstance(bone, str) else who, col, rough, bump, **k)

    def horn(self, bone, pts, radii, col, sides=8, rough=0.45, bump=0.15, flat=1.0, glow=0.0, facet=False, **k):
        """Tapered curved spike. The last radius may be near zero. facet: an ice splinter with flat faces."""
        if not facet:
            return self.loft(bone, pts, [(r, r * flat) for r in radii], col, max(sides, 5), 2 if sides < 10 else 3, None, k.pop("ridges", None), rough, bump, glow=glow, **k)
        pts = [np.asarray(p, float) for p in pts]
        V, T = [], []
        for i, (p, r) in enumerate(zip(pts, radii)):
            d = pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]
            f = frame(d, (0.03, 1, 0.02) if abs(unit(d)[1]) < 0.9 else (0, 0.02, 1))
            for s in range(sides):
                a = 2 * math.pi * s / sides
                V.append(p + r * (math.cos(a) * f[:, 1] + flat * math.sin(a) * f[:, 2]))
        for i in range(len(pts) - 1):
            for s in range(sides):
                a, b = i * sides + s, i * sides + (s + 1) % sides
                c, d = a + sides, b + sides
                T += [(a, b, d), (a, d, c)]
        V += [pts[0], pts[-1]]
        n = len(pts) * sides
        for s in range(sides):
            T.append((n, (s + 1) % sides, s))
            T.append((n + 1, n - sides + s, n - sides + (s + 1) % sides))
        self.part(V, T, bone, col, rough, bump, glow, facet, **k)

    def nail(self, bone, pts, radii, col, fold=0.24, sides=14, **k):
        """A claw growing out of a fold of skin, so that no edge shows where it goes in."""
        self.horn(bone, pts, radii, col, sides, **k)
        p, q = np.asarray(pts[0], float), np.asarray(pts[1], float)
        self.ring(bone, p * 0.8 + q * 0.2, q - p, radii[0] * 0.97, radii[0] * fold, 0.8)

    def ring(self, bone, c, axis, r, thick, col=None, flat=1.0, seg=24, sides=6, **k):
        f = frame(axis, (0.03, 1, 0.02) if abs(unit(axis)[1]) < 0.9 else (0, 0.02, 1))
        V, T = [], []
        for i in range(seg):
            a = 2 * math.pi * i / seg
            o = math.cos(a) * f[:, 1] + math.sin(a) * flat * f[:, 2]
            for j in range(sides):
                b = 2 * math.pi * j / sides
                V.append(np.asarray(c, float) + o * (r + thick * math.cos(b)) + f[:, 0] * thick * 1.5 * math.sin(b))
                x, y, i2, j2 = i * sides, i, (i + 1) % seg * sides, (j + 1) % sides
                T += [(x + j, i2 + j, i2 + j2), (x + j, i2 + j2, x + j2)]
        # `outward` works from the middle, which lies outside a ring; the sum still comes out right
        self.part(V, T, bone, col, k.pop("rough", 0.7), k.pop("bump", 0.5), **k)

    @staticmethod
    def dome(rings, seg, far=math.pi):
        """Points and triangles of a unit ball around +Z, cut off at the angle `far`; one point at each pole."""
        shut = far > 3.14
        th, ph = np.linspace(0, far, rings + 1)[1:rings if shut else rings + 1], 2 * math.pi * np.arange(seg) / seg
        U = np.stack([np.outer(np.sin(th), np.cos(ph)), np.outer(np.sin(th), np.sin(ph)), np.outer(np.cos(th), np.ones(seg))], -1).reshape(-1, 3)
        U = np.concatenate([[[0, 0, 1.0]], U] + ([[[0, 0, -1.0]]] if shut else []))
        j = np.arange(seg); k = (j + 1) % seg
        T = [np.stack([0 * j, 1 + j, 1 + k], 1)]
        for i in range(len(th) - 1):
            a = 1 + i * seg
            T += [np.stack([a + j, a + seg + j, a + seg + k], 1), np.stack([a + j, a + seg + k, a + k], 1)]
        if shut:
            a = 1 + (len(th) - 1) * seg
            T.append(np.stack([a + j, 0 * j + len(U) - 1, a + k], 1))
        return U, np.concatenate(T)

    def ball(self, bone, c, r, col, rough=0.08, seg=14, glow=0.0, **k):
        U, T = self.dome(max(4, seg * 2 // 3), seg)
        self.part(np.asarray(c, float) + U * np.broadcast_to(np.asarray(r, float), (3,)), T, bone, col, rough, 0.0, glow, **k)

    def eye(self, bone, c, r, look, kind=1, up=(0, 1, 0), opening=(1.0, 0.72), lid=0.42, tint=0.75, seg=26, stick=None):
        """An eyeball that the shader paints (iris, pupil, blinking), held by two lids.

        look: which way it faces. opening: half width and height of the gap, as sines. lid: how far the lids
        spread over the skin, in eye radii; 0 leaves a bare ball.
        """
        F = frame(look, up)
        F = np.stack([np.cross(F[:, 1], F[:, 0]), F[:, 1], F[:, 0]], 1)     # columns: across, up, out
        c = np.asarray(c, float)
        U, T = self.dome(seg // 2, seg, math.pi * 0.66)
        bulge = 1 + 0.07 * np.clip((U[:, 2] - 0.72) / 0.28, 0, 1) ** 1.5    # the cornea stands out a little
        self.part(c + (U * bulge[:, None] * r) @ F.T, T, bone, (0.02, 0.018, 0.016), 0.05, 0.0, detail=0.0, eye=kind, rest=U, stick=stick)
        if not lid:
            return
        m, V, T, C = 40, [], [], []
        # rings from the wet edge, over the rim of the lid and down into the skin: (spread, distance out)
        prof = [(0.00, 0.99), (0.02, 1.07), (0.09, 1.13), (0.20, 1.14), (0.42, 1.09), (0.70, 0.98), (1.0, 0.80)]
        for e, (s, out) in enumerate(prof):
            for j in range(m):
                a = 2 * math.pi * j / m
                x, y = math.cos(a), math.sin(a)
                # almond: pointed corners, upper lid fuller than the lower
                w, h = opening[0], opening[1] * (1.0 if y > 0 else 0.86)
                gap = np.array([w * x, h * y * (1 - 0.25 * x * x)])
                g = np.linalg.norm(gap)
                th = math.asin(min(g, 0.995)) + s * lid * (1.15 if y > 0 else 0.95) * 1.5
                q = gap / max(g, 1e-9)
                V.append(c + r * out * (F @ np.array([q[0] * math.sin(th), q[1] * math.sin(th), math.cos(th)])))
                C.append((0.45, 0.7, 0.85, 0.95, 1.0, 1.0, 1.0)[e] * (tint + (1 - tint) * s))
            if e:
                for j in range(m):
                    a, b = (e - 1) * m + j, (e - 1) * m + (j + 1) % m
                    T += [(a, b, b + m), (a, b + m, a + m)]
        T = np.array(T)
        V = np.array(V)
        f = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]])
        if np.einsum("ij,ij->", f, V[T[:, 0]] - c) < 0:
            T = T[:, ::-1]
        self.part(V, T, bone, 1.0, np.repeat([0.25, 0.35, 0.55, 0.65, 0.7, 0.75, 0.75], m), 0.25, detail=0.8, stick=stick)
        self.parts[-1].update(T=T, shade=np.array(C))

    def sheet(self, grid, weights, col, thick=0.004, rough=0.5, bump=0.3, glow=0.0, thin=0.0, detail=0.4):
        """Thin fin from a grid of points [n][m], closed on both sides."""
        G = np.asarray(grid, float)
        n, m = G.shape[:2]
        du, dv = np.gradient(G, axis=0), np.gradient(G, axis=1)
        N = np.cross(du, dv)
        N /= np.maximum(np.linalg.norm(N, axis=-1, keepdims=True), 1e-9)
        P, w = G.reshape(-1, 3), [x for row in weights for x in row]
        half = (np.broadcast_to(np.asarray(thick, float), (n, m)) / 2).reshape(-1, 1)
        V = np.concatenate([P + N.reshape(-1, 3) * half, P - N.reshape(-1, 3) * half])
        T, o = [], n * m
        for i in range(n - 1):
            for j in range(m - 1):
                a, b, c, d = i * m + j, i * m + j + 1, (i + 1) * m + j, (i + 1) * m + j + 1
                T += [(a, c, d), (a, d, b), (a + o, d + o, c + o), (a + o, b + o, d + o)]
        rim = [i * m for i in range(n)] + [(n - 1) * m + j for j in range(1, m)] + \
              [i * m + m - 1 for i in range(n - 2, -1, -1)] + [j for j in range(m - 2, 0, -1)]
        for a, b in zip(rim, rim[1:] + rim[:1]):
            T += [(a, a + o, b + o), (a, b + o, b)]
        c = np.asarray(col, float)
        rough, thin = [np.concatenate([np.asarray(x, float).reshape(-1)] * 2) if np.ndim(x) == 2 else x for x in (rough, thin)]
        if c.ndim == 3:
            c = np.concatenate([c.reshape(-1, 3)] * 2)
        g = np.asarray(glow, float)
        if g.ndim == 2:
            g = np.concatenate([g.reshape(-1)] * 2)
        self.part(V, T, w + w, c, rough, bump, g, detail=detail, thin=thin)

    # ------------------------------------------------------------ legs
    def leg(self, name, bones, tip, contact=None):
        """bones: [upper, lower, (cannon,) pad]. tip is the end of the last bone."""
        self.legs[name] = dict(bones=bones, tip=np.asarray(tip, float),
                               contact=np.asarray(tip if contact is None else contact, float))


class Pose:
    """World turn of every joint for one frame, solved from the root outwards."""

    def __init__(self, c):
        self.c, self.L, self.move, self.world, self.scale = c, {}, {}, {}, {}

    def turn(self, b, x=0.0, y=0.0, z=0.0):
        self.L[b] = self.L.get(b, np.eye(3)) @ euler(x, y, z)

    def shift(self, b, x=0.0, y=0.0, z=0.0):
        self.move[b] = self.move.get(b, 0) + v3(x, y, z)

    def solve(self):
        W = {}
        for b in self.c.order:
            par, h = self.c.bones[b]
            if par is None:
                R, p = np.eye(3), h.copy()
            else:
                Rp, pp = W[par]
                R, p = Rp, pp + Rp @ (h - self.c.head(par))
            if b in self.move:
                p = p + R @ self.move[b]
            if b in self.world:
                R = self.world[b]
            elif b in self.L:
                R = R @ self.L[b]
            W[b] = (R, p)
        self.W = W
        return W

    def plant(self, leg, contact, pad=0.0, yaw=0.0, cannon=0.0, tilt=None):
        """Put a leg's contact point at `contact` (body space).

        pad: pitch of the foot, + lifts the toe, - lifts the heel.
        cannon: extra pitch of the bone above the foot. tilt: extra turn for both, when lying.
        """
        c, L = self.c, self.c.legs[leg]
        bs = L["bones"]
        W = self.solve()
        tilt = np.eye(3) if tilt is None else tilt
        Rf = tilt @ ry(yaw) @ rx(pad)
        foot = np.asarray(contact, float) - Rf @ (L["contact"] - c.head(bs[-1]))
        self.world[bs[-1]] = Rf
        end = foot
        if len(bs) == 4:
            Rc = tilt @ ry(yaw) @ rx(cannon)
            self.world[bs[2]] = Rc
            end = foot - Rc @ (c.head(bs[3]) - c.head(bs[2]))
        a, b, e = c.head(bs[0]), c.head(bs[1]), c.head(bs[2])
        hip = W[bs[0]][1]
        Rbody = W[c.bones[bs[0]][0]][0]
        l1, l2 = np.linalg.norm(b - a), np.linalg.norm(e - b)
        d = end - hip
        D = np.linalg.norm(d)
        self.short = max(0.0, D - (l1 + l2) * 0.9995)
        D = min(max(D, abs(l1 - l2) * 1.02), (l1 + l2) * 0.9995)
        d = unit(d)
        rest = unit(e - a)
        bend0 = (b - a) - rest * np.dot(b - a, rest)
        # swing the resting bend direction with the leg, so knees never flip
        ax = np.cross(Rbody @ rest, d)
        s, cs = np.linalg.norm(ax), float(np.dot(Rbody @ rest, d))
        Q = np.eye(3)
        if s > 1e-9:
            k = ax / s
            K = np.array([[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]])
            Q = np.eye(3) + s * K + (1 - cs) * K @ K
        bend = unit(Q @ (Rbody @ bend0))
        x = (l1 * l1 - l2 * l2 + D * D) / (2 * D)
        y = math.sqrt(max(l1 * l1 - x * x, 0))
        knee = hip + d * x + bend * y
        tip = hip + d * D
        n = np.cross(d, bend)
        n0 = np.cross(rest, unit(bend0))
        self.world[bs[0]] = frame(knee - hip, n) @ frame(b - a, n0).T
        self.world[bs[1]] = frame(tip - knee, n) @ frame(e - b, n0).T
        return self.short


def ground_point(home, v, w, side, t):
    """Where a planted point sits in body space t seconds after mid-stance."""
    n = 16
    pos = np.zeros(3)
    for i in range(n):
        s = t * (i + 0.5) / n
        pos += ry(w * s) @ v3(side, 0, -v) * t / n
    return ry(-w * t) @ (np.asarray(home, float) - pos)


def foot_path(u, home, T, duty, lift, v=0.0, w=0.0, side=0.0):
    """Body-space position of a foot at phase u, and its progress.

    Returns (point, planted, q): q runs 0..1 through whichever half it is in.
    """
    u %= 1.0
    half = duty * T / 2
    if u < duty:
        q = u / duty
        return ground_point(home, v, w, side, -half + q * 2 * half), True, q
    q = (u - duty) / (1 - duty)
    A, B = (ground_point(home, v, w, side, s) for s in (half, -half))
    e = 1e-3
    dA = (A - ground_point(home, v, w, side, half - e)) / e
    dB = (ground_point(home, v, w, side, -half + e) - B) / e
    air = (1 - duty) * T
    # leave with the ground, hold back the overshoot
    m = 0.6
    q2, q3 = q * q, q * q * q
    p = (2 * q3 - 3 * q2 + 1) * A + (q3 - 2 * q2 + q) * dA * air * m \
        + (3 * q2 - 2 * q3) * B + (q3 - q2) * dB * air * m
    p[1] = np.asarray(home)[1] + lift * (math.sin(math.pi * q) ** 1.5) * (1.15 - 0.3 * q)
    return p, False, q


# ---------------------------------------------------------------- clips
def add_clip(c, name, seconds, fn, loop=True, speed=0.0, turn=0.0, side=0.0,
             contacts=None, events=None, start="idle", end="idle", fade=0.0, **extra):
    """fn(p, u, t) fills a Pose for progress u in 0..1 (t = seconds).

    fade: ease out of the idle pose over this many seconds, for falls that let go of the ground.
    """
    global SETTLED
    travels = bool(speed or turn or side)
    fps = 2 * FPS if travels and seconds < 1 else FPS     # quick feet need finer steps
    SETTLED = not travels
    n = max(2, int(round(seconds * fps)))
    seconds = n / fps
    frames, worst = [], 0.0
    for i in range(n + 1):
        u = 0.0 if (loop and i == n) else i / n
        p = Pose(c)
        short = fn(p, u, u * seconds) or 0.0
        worst = max(worst, short)
        if c.gape:
            p.turn("jaw", x=c.gape + c.clench)
        p.solve()
        frames.append(p)
    SETTLED = False
    if worst > 1e-3 * max(1, c.meta.get("size", 1)):
        print(f"  ! {c.name}/{name}: a leg is {worst:.3f} m short")
    R = {b: np.stack([f.W[b][0] for f in frames]) for b in c.order}
    ch = {}
    for b in c.order:
        par = c.bones[b][0]
        loc = R[b] if par is None else np.einsum("nji,njk->nik", R[par], R[b])
        q = np.stack([quat(m) for m in loc])
        if name == "idle":
            c.idle0 = getattr(c, "idle0", {}) | {b: (q[0], frames[0].move.get(b, 0) + v3(0, 0, 0))}
        if fade:
            q0, m0 = c.idle0[b]
            for i, f in enumerate(frames):
                k = ease(i / fps / fade)
                a = q0 if q0 @ q[i] > 0 else -q0
                q[i] = unit(a * (1 - k) + q[i] * k)
                if b in f.move or np.any(m0):
                    f.move[b] = m0 * (1 - k) + f.move.get(b, 0) * k
        for i in range(1, len(q)):
            if q[i] @ q[i - 1] < 0:
                q[i] = -q[i]
        if np.abs(q - np.array([0, 0, 0, 1.0])).max() > 1e-5:
            ch[(b, "rotation")] = q
        if any(b in f.move for f in frames):
            base = c.head(b) - (c.head(par) if par else 0)
            ch[(b, "translation")] = np.stack([base + f.move.get(b, 0) for f in frames])
        if any(b in f.scale for f in frames):
            ch[(b, "scale")] = np.stack([np.broadcast_to(f.scale.get(b, 1.0), 3) for f in frames])
    c.clips.append(dict(name=name, n=n, seconds=seconds, ch=ch, fps=fps))
    m = dict(seconds=round(seconds, 4), loop=loop, speed=speed, turn=turn, side=side)
    if not loop:
        m.update(start=start, end=end)
    if contacts:
        m["contacts"] = contacts
    if events:
        m["events"] = events
    m.update(extra)
    c.meta.setdefault("clips", {})[name] = m


# ---------------------------------------------------------------- unwrap and bake
MOST = 59000            # triangles of one animal, all told; tools/check/budget allows 60,000


def simplify(V, T, most):
    """Fewer triangles between the same points, taken first where nobody sees it: flat hide and the backs of thin things."""
    if len(T) <= most:
        return T
    import ctypes as C
    from meshoptimizer._loader import lib
    fn, z, q = lib.meshopt_simplify, C.c_size_t, C.c_void_p
    fn.restype, fn.argtypes = z, [q, q, z, q, z, z, z, C.c_float, C.c_uint, q]
    t, v, out = np.ascontiguousarray(T, np.uint32), np.ascontiguousarray(V, np.float32), np.zeros(T.size, np.uint32)
    n = fn(out.ctypes.data, t.ctypes.data, t.size, v.ctypes.data, len(v), 12, most * 3, 1.0, 0, None)
    return out[:n].reshape(-1, 3).astype(np.int64)


def finish(c, paint, detail, out, size=2048):
    """paint(c, V, N, W) -> dict(col, rough, bump, glow) for the skin."""
    import bpy, os
    from PIL import Image
    bpy.ops.wm.read_factory_settings(use_empty=True)
    V, T = c.skin_mesh()
    me = bpy.data.meshes.new("skin")
    me.from_pydata(V.tolist(), [], T.tolist())
    ob = bpy.data.objects.new("skin", me)
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    s = ob.modifiers.new("s", "SMOOTH"); s.factor, s.iterations = 0.5, 4
    d = ob.modifiers.new("d", "DECIMATE"); d.ratio = min(1, c.tris / len(T)); d.use_symmetry = False
    dg = bpy.context.evaluated_depsgraph_get()
    m2 = ob.evaluated_get(dg).to_mesh()
    m2.calc_loop_triangles()
    V = np.array([v.co[:] for v in m2.vertices])
    N = np.array([v.normal[:] for v in m2.vertices])
    T = np.array([t.vertices[:] for t in m2.loop_triangles])
    W = c.skin_weights(V, T)
    look = paint(c, V, N, W)
    skin = (V, N, W)
    full = lambda k, dflt: np.broadcast_to(np.asarray(look.get(k, dflt), float), (len(V),)).copy()
    c.settle(V, N, W, np.clip(look["col"], 0, 1))
    P = [dict(V=V, T=T, W=W, col=look["col"], rough=full("rough", 0.7), bump=full("bump", 1.0), glow=full("glow", 0.0),
              detail=full("detail", 1.0), thin=full("thin", 0.0), eye=full("eye", 0.0), rest=None)] + c.parts
    off = np.cumsum([0] + [len(p["V"]) for p in P])
    T = np.concatenate([p["T"] + o for p, o in zip(P, off)])
    T = simplify(np.concatenate([p["V"] for p in P]), T, MOST)
    kept, T = np.unique(T, return_inverse=True)
    T = T.reshape(-1, 3)
    cat = lambda k: np.concatenate([p[k] for p in P])[kept]
    V, W, col = cat("V"), cat("W"), np.clip(cat("col"), 0, 1)
    rough, bump, glow = cat("rough"), cat("bump"), cat("glow")
    rest = np.concatenate([p["V"] if p["rest"] is None else p["rest"] for p in P])[kept]
    fine = np.stack([cat("detail"), cat("thin")], 1)

    bpy.data.objects.remove(ob)
    me = bpy.data.meshes.new(c.name)
    me.from_pydata(V.tolist(), [], T.tolist())
    me.shade_smooth()
    for nm, r, g, b in (("col", *col.T), ("mask", rough, bump, glow)):
        a = me.attributes.new(nm, "FLOAT_COLOR", "POINT")
        a.data.foreach_set("color", np.stack([r, g, b, np.ones(len(V))], 1).astype(np.float32).ravel())
    a = me.attributes.new("own", "FLOAT_COLOR", "POINT")
    a.data.foreach_set("color", np.repeat((kept < len(skin[0])).astype(np.float32), 4))
    ob = bpy.data.objects.new(c.name, me)
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(70), island_margin=0.002, area_weight=0.3)
    bpy.ops.object.mode_set(mode="OBJECT")

    mat = bpy.data.materials.new("m"); mat.use_nodes = True
    me.materials.append(mat)
    nt = mat.node_tree; nt.nodes.clear()
    nd = lambda t, **k: _node(nt, t, **k)
    lk = nt.links.new
    texco = nd("ShaderNodeTexCoord")
    acol, mask = nd("ShaderNodeAttribute", attribute_name="col"), nd("ShaderNodeAttribute", attribute_name="mask")
    sep = nd("ShaderNodeSeparateColor"); lk(mask.outputs["Color"], sep.inputs[0])
    height, tint = _detail(nt, texco, detail)
    bmp = nd("ShaderNodeBump"); bmp.inputs["Distance"].default_value = detail["depth"]
    lk(height, bmp.inputs["Height"]); lk(sep.outputs[1], bmp.inputs["Strength"])
    hsv = nd("ShaderNodeHueSaturation"); lk(acol.outputs["Color"], hsv.inputs["Color"])
    mix = nd("ShaderNodeMix"); mix.inputs["A"].default_value = 1.0
    lk(sep.outputs[1], mix.inputs["Factor"]); lk(tint, mix.inputs["B"]); lk(mix.outputs[0], hsv.inputs["Value"])
    em = nd("ShaderNodeEmission"); bs = nd("ShaderNodeBsdfDiffuse"); lk(bmp.outputs[0], bs.inputs["Normal"])
    mo = nd("ShaderNodeOutputMaterial")
    tex = nd("ShaderNodeTexImage")

    sc = bpy.context.scene
    sc.render.engine = "CYCLES"; sc.cycles.device = "CPU"; sc.cycles.samples = 1
    sc.render.bake.margin = 6
    w = bpy.data.worlds.new("w"); sc.world = w

    def bake(kind, src, dim, samples=1):
        img = bpy.data.images.new(kind, dim, dim, float_buffer=True)
        img.colorspace_settings.name = "Non-Color"
        tex.image = img; nt.nodes.active = tex
        for l in list(mo.inputs["Surface"].links): nt.links.remove(l)
        if kind in ("NORMAL", "AO"):
            lk(bs.outputs[0], mo.inputs["Surface"])
            sc.cycles.samples = samples
            bpy.ops.object.bake(type=kind)
        else:
            lk(src, em.inputs["Color"]); lk(em.outputs[0], mo.inputs["Surface"])
            sc.cycles.samples = samples
            bpy.ops.object.bake(type="EMIT")
        a = np.empty(dim * dim * 4, np.float32); img.pixels.foreach_get(a)
        bpy.data.images.remove(img)
        return a.reshape(dim, dim, 4)[::-1, :, :3]

    A = bake("COL", hsv.outputs[0], size)
    # The skin is painted point by point of the picture, so markings are as sharp as it allows.
    geo = nd("ShaderNodeNewGeometry")
    here, way = bake("WHERE", geo.outputs["Position"], size), bake("WAY", geo.outputs["Normal"], size)
    for l in list(acol.outputs["Color"].links): nt.links.remove(l)
    hsv.inputs["Color"].default_value = (1, 1, 1, 1)
    shade, own = bake("SHADE", hsv.outputs[0], size), nd("ShaderNodeAttribute", attribute_name="own")
    A = _repaint(c, paint, skin, A, shade, here, way, bake("OWN", own.outputs["Color"], size)[..., 0] > 0.5)
    M = bake("MASK", mask.outputs["Color"], size // 2)
    Nm = bake("NORMAL", None, size)
    sc.world.light_settings.distance = c.meta["size"] * 0.25
    AO = bake("AO", None, size // 2, 12)

    def jpg(a, q=90):
        f = io.BytesIO(); Image.fromarray((np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8)).save(f, "JPEG", quality=q, subsampling=0)
        return f.getvalue()
    srgb = np.where(A <= 0.0031308, A * 12.92, 1.055 * np.maximum(A, 1e-9) ** (1 / 2.4) - 0.055)
    images = dict(col=jpg(srgb, 88), nor=jpg(Nm, 92),
                  orm=jpg(np.stack([AO[..., 0], M[..., 0], np.zeros_like(M[..., 0])], -1), 88))
    if glow.max() > 0:
        images["glow"] = jpg(np.repeat(M[..., 2:3], 3, -1) * np.array(c.meta.get("glow", (0.4, 0.9, 1.0))), 88)

    # split vertices where the unwrap cuts them
    nl = len(me.loops)
    uv = np.empty(nl * 2, np.float32); me.uv_layers.active.data.foreach_get("uv", uv); uv = uv.reshape(-1, 2)
    li = np.empty(nl, np.int32); me.loops.foreach_get("vertex_index", li)
    nrm = np.empty(len(V) * 3, np.float32); me.vertices.foreach_get("normal", nrm); nrm = nrm.reshape(-1, 3)
    uq, inv = np.unique(np.concatenate([li[:, None], np.round(uv * 16384).astype(int)], 1), axis=0, return_inverse=True)
    first = np.full(len(uq), -1); first[inv.ravel()[::-1]] = np.arange(nl)[::-1]
    vi = uq[:, 0]
    uvs = uv[first]; uvs[:, 1] = 1 - uvs[:, 1]
    legs = [i for i, b in enumerate(c.order) if any(b in L["bones"] for L in c.legs.values())]
    limb = np.clip(W[:, legs].sum(1), 0, 1) if legs else np.zeros(len(V))
    # for the skin shader: which way the skin faced at rest, where it was, and how to treat it
    lean = np.abs(nrm) ** 4
    lean = (lean / np.maximum(lean.sum(1, keepdims=True), 1e-9))[:, :2]
    extra = [lean[vi], rest[vi][:, :2], np.stack([rest[:, 2], cat("eye")], 1)[vi], fine[vi], np.stack([limb, 0 * limb], 1)[vi]]
    write_glb(c, V[vi], nrm[vi], uvs, W[vi], inv.reshape(-1, 3), images, out, extra)
    # flat colours for quick looks without a renderer
    c.meta["tris"] = len(T)
    c.meta["bounds"] = [np.round(V.min(0), 3).tolist(), np.round(V.max(0), 3).tolist()]
    print(f"{c.name}: {len(T)} triangles, {len(c.order)} joints, {len(c.clips)} clips, "
          f"{os.path.getsize(out) / 1e6:.1f} MB")


def _repaint(c, paint, skin, A, shade, here, way, own):
    from scipy.spatial import cKDTree
    A = A.copy()
    tree, at = cKDTree(skin[0]), np.argwhere(own)
    for k in range(0, len(at), 200000):
        i, j = at[k:k + 200000].T
        P, N = here[i, j].astype(float), way[i, j].astype(float)
        N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-9)
        d, n = tree.query(P, k=3)
        w = 1 / np.maximum(d, 1e-6)
        W = (skin[2][n] * (w / w.sum(1, keepdims=True))[..., None]).sum(1)
        A[i, j] = np.clip(paint(c, P, N, W)["col"], 0, 1) * shade[i, j]
    return A


def _node(nt, t, **k):
    n = nt.nodes.new(t)
    for a, b in k.items():
        setattr(n, a, b)
    return n


def _detail(nt, tc, d):
    """Skin relief from cells (scales, pores) and folds (wrinkles, coat)."""
    lk = nt.links.new
    mp = _node(nt, "ShaderNodeMapping"); mp.inputs["Scale"].default_value = d.get("stretch", (1, 1, 1))
    lk(tc.outputs["Object"], mp.inputs[0])
    vo = _node(nt, "ShaderNodeTexVoronoi", feature="F1"); vo.inputs["Scale"].default_value = d["cells"]
    lk(mp.outputs[0], vo.inputs["Vector"])
    n1 = _node(nt, "ShaderNodeTexNoise"); n1.inputs["Scale"].default_value = d["folds"]
    n1.inputs["Detail"].default_value = 8; n1.inputs["Roughness"].default_value = 0.62
    n1.inputs["Distortion"].default_value = d.get("warp", 0.6)
    lk(mp.outputs[0], n1.inputs["Vector"])
    a = _node(nt, "ShaderNodeMath", operation="MULTIPLY"); a.inputs[1].default_value = -d.get("cell_mix", 0.5)
    lk(vo.outputs["Distance"], a.inputs[0])
    h = _node(nt, "ShaderNodeMath", operation="MULTIPLY_ADD"); h.inputs[1].default_value = d.get("fold_mix", 1.0)
    lk(n1.outputs[0], h.inputs[0]); lk(a.outputs[0], h.inputs[2])
    n2 = _node(nt, "ShaderNodeTexNoise"); n2.inputs["Scale"].default_value = d.get("blotch", 3.0)
    n2.inputs["Detail"].default_value = 6
    lk(tc.outputs["Object"], n2.inputs["Vector"])
    s = _node(nt, "ShaderNodeMath", operation="MULTIPLY_ADD"); s.inputs[1].default_value = d.get("blotch_mix", 0.5)
    lk(n2.outputs[0], s.inputs[0]); s.inputs[2].default_value = 0.85 - d.get("blotch_mix", 0.5) * 0.5
    t = _node(nt, "ShaderNodeMath", operation="MULTIPLY_ADD"); t.inputs[1].default_value = d.get("dirt", 0.5)
    lk(h.outputs[0], t.inputs[0]); lk(s.outputs[0], t.inputs[2])
    return h.outputs[0], t.outputs[0]


# ---------------------------------------------------------------- .glb writer
def write_glb(c, V, N, UV, W, T, images, out, extra=()):
    blob, views, acc = bytearray(), [], []

    def view(data, target=None):
        while len(blob) % 4: blob.append(0)
        views.append(dict(buffer=0, byteOffset=len(blob), byteLength=len(data)) | ({"target": target} if target else {}))
        blob.extend(data)
        return len(views) - 1

    def accessor(a, ctype, kind, target=None, minmax=False):
        d = dict(bufferView=view(a.tobytes(), target), componentType=ctype, count=len(a), type=kind)
        if minmax:
            b = a.reshape(len(a), -1)
            d.update(min=b.min(0).tolist(), max=b.max(0).tolist())
        acc.append(d)
        return len(acc) - 1

    f32 = lambda a: np.ascontiguousarray(a, np.float32)
    ji = np.argsort(-W, 1)[:, :4]
    jw = np.take_along_axis(W, ji, 1)
    jw = jw / jw.sum(1, keepdims=True)
    ji = np.where(jw > 0, ji, 0)
    names = c.order
    idx = {b: i for i, b in enumerate(names)}
    nodes = []
    for b in names:
        par, h = c.bones[b]
        n = dict(name=b, translation=(h - (c.head(par) if par else 0)).tolist())
        kids = [idx[k] for k in names if c.bones[k][0] == b]
        if kids: n["children"] = kids
        nodes.append(n)
    nodes.append(dict(name=c.name, mesh=0, skin=0))
    ibm = np.tile(np.eye(4, dtype=np.float32), (len(names), 1, 1))
    for i, b in enumerate(names):
        ibm[i, 3, :3] = -c.head(b)               # column-major
    prim = dict(attributes=dict(
        POSITION=accessor(f32(V), 5126, "VEC3", 34962, True), NORMAL=accessor(f32(N), 5126, "VEC3", 34962),
        TEXCOORD_0=accessor(f32(UV), 5126, "VEC2", 34962),
        JOINTS_0=accessor(ji.astype(np.uint8), 5121, "VEC4", 34962), WEIGHTS_0=accessor(f32(jw), 5126, "VEC4", 34962),
        **{f"TEXCOORD_{i + 1}": accessor(f32(e), 5126, "VEC2", 34962) for i, e in enumerate(extra)}),
        indices=accessor(T.astype(np.uint32).ravel(), 5125, "SCALAR", 34963), material=0)
    ik = list(images)
    folder = os.path.join(os.path.dirname(out), "tex")
    os.makedirs(folder, exist_ok=True)
    for k in ik:
        with open(f"{folder}/{c.name}_{k}.jpg", "wb") as f:
            f.write(images[k])
    img = [dict(name=f"{c.name}_{k}", uri=f"tex/{c.name}_{k}.jpg") for k in ik]
    tx = lambda k: dict(index=ik.index(k))
    mat = dict(name=c.name + "_skin", normalTexture=tx("nor"), occlusionTexture=tx("orm"),
               pbrMetallicRoughness=dict(baseColorTexture=tx("col"), metallicRoughnessTexture=tx("orm"), metallicFactor=0.0))
    if "glow" in images:
        mat.update(emissiveTexture=tx("glow"), emissiveFactor=[1, 1, 1])
    anims = []
    for cl in c.clips:
        t = accessor(f32(np.arange(cl["n"] + 1) / cl["fps"]), 5126, "SCALAR", None, True)
        S, C = [], []
        for (b, path), a in cl["ch"].items():
            S.append(dict(input=t, output=accessor(f32(a), 5126, "VEC4" if path == "rotation" else "VEC3"), interpolation="LINEAR"))
            C.append(dict(sampler=len(S) - 1, target=dict(node=idx[b], path=path)))
        anims.append(dict(name=cl["name"], samplers=S, channels=C))
    g = dict(asset=dict(version="2.0", generator="Tamberlight art/animals"), scene=0,
             scenes=[dict(nodes=[0, len(nodes) - 1])], nodes=nodes,
             meshes=[dict(name=c.name, primitives=[prim])],
             skins=[dict(joints=list(range(len(names))), inverseBindMatrices=accessor(ibm, 5126, "MAT4"), skeleton=0)],
             materials=[mat], textures=[dict(source=i, sampler=0) for i in range(len(img))],
             samplers=[dict(magFilter=9729, minFilter=9987)], images=img, animations=anims)
    while len(blob) % 4: blob.append(0)
    g.update(bufferViews=views, accessors=acc, buffers=[dict(byteLength=len(blob))])
    js = json.dumps(g, separators=(",", ":")).encode()
    js += b" " * (-len(js) % 4)
    with open(out, "wb") as f:
        f.write(struct.pack("<III", 0x46546C67, 2, 28 + len(js) + len(blob)))
        f.write(struct.pack("<II", len(js), 0x4E4F534A) + js)
        f.write(struct.pack("<II", len(blob), 0x004E4942) + bytes(blob))


# ---------------------------------------------------------------- painting helpers
def noise(P, scale, seed=0, octaves=3):
    """Cheap smooth noise in -1..1 from summed waves in random directions."""
    r = np.random.default_rng(seed)
    out, amp, tot = np.zeros(len(P)), 1.0, 0.0
    for _ in range(octaves):
        for _ in range(5):
            d = unit(r.normal(size=3)) * scale * 2 * math.pi * r.uniform(0.6, 1.4)
            out += amp * np.sin(P @ d + r.uniform(0, 7) + 1.3 * np.sin(P @ d[[1, 2, 0]] * 0.7))
        tot += amp * 2.2
        amp *= 0.5; scale *= 2.1
    return np.clip(out / tot, -1, 1)


def mix(a, b, t):
    t = np.clip(np.asarray(t, float), 0, 1)[..., None]
    return np.asarray(a, float) * (1 - t) + np.asarray(b, float) * t


def srgb(h):
    c = np.array([int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)])
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
