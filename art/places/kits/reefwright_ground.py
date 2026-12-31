"""Reefwright outposts: the parts and builders for small sites that stand on a moon.

Every site is measured from its own middle: `pol(r, a)` is r metres out at angle a, 0 being the front (+Z)
and 90 being +X. Ground slabs have their top at y=0 and a skirt 4 m deep, so the terrain should lie
0.2 m or so below y=0. Shells are made with `crust()`: one curved surface becomes an inside, an outside,
doorways, windows and the solid boxes that match.
"""
import math

import numpy as np

from ..kit.mesh import Mesh, ry, smooth_path
from ..kit.place import Kit
from .reefwright import BONE, BONE_DIM, COPPER, SHELL, _mouth, _wave, leaf, surf, vine

KIT = Kit("reefwright_ground")
piece = KIT.piece


def pol(r, a, y=0.0):
    t = np.radians(a)
    return np.stack(np.broadcast_arrays(r * np.sin(t), y, r * np.cos(t)), -1).astype(float)


def paint(rgb, fn=None):
    """Colour function for surf(): rgb times fn(U, V)."""
    return lambda U, V: np.clip((np.ones_like(U) if fn is None else fn(U, V))[..., None] * np.array(rgb), 0, 1)


def slab(p, name, rx_, rz_, at=(0, 0, 0), tone=(0.62, 0.60, 0.55), mat="concrete", seed=1, wobble=0.05):
    """Flat grown ground with a soft edge, rx_ by rz_ metres from the middle."""
    a = np.linspace(0, 360, 73)
    t = np.radians(a)
    k = 1 + wobble * _wave(np.minimum(t, 2 * math.pi - t) * 2, seed)
    at = np.asarray(at, float)
    edge = lambda q: np.interp(q % 360, a, k)
    f = lambda U, V: at + np.stack([(rx_ * edge(V) + 4 * np.clip(U - 1, 0, 1)) * np.clip(U, 0, 1) * np.sin(np.radians(V)),
                                    -4 * np.clip(U - 1, 0, 1) ** 1.5,
                                    (rz_ * edge(V) + 4 * np.clip(U - 1, 0, 1)) * np.clip(U, 0, 1) * np.cos(np.radians(V))], -1)
    m = Mesh()
    rings = lambda U, V: 0.9 + 0.07 * np.sin(U * 40 + 2 * np.sin(np.radians(V) * 3)) + 0.05 * _wave(U * 9, seed)
    surf(m, mat, f, np.array([0, .15, .3, .45, .6, .75, .9, 1, 1.15, 1.35, 1.6, 2]), a, at - [0, 60, 0], color=paint(tone, rings))
    n = max(6, round(2 * rz_ / 2.5))
    z = np.linspace(-1, 1, n + 1) * rz_
    for z0, z1 in zip(z, z[1:]):
        c = (z0 + z1) / 2
        w = rx_ * math.sqrt(max(0.0, 1 - (c / rz_) ** 2)) * 0.98
        m.collide((2 * w, 4, z1 - z0), at + [0, -2, c])
    p.own_mesh(name, m)


def pad(p, at, yaw=0.0, name="pad", **k):
    """Landing ground for a Tern, 40 m long, with its lights. The nose points to +Z before `yaw`."""
    q = np.asarray(at, float)
    assert yaw % 180 == 0, "pads lie along Z"
    slab(p, f"ground_{name}", 16.5, 24, q - [0, 0.04, 0], (0.56, 0.54, 0.50), seed=7, wobble=0.02, **k)
    p.put("rf_pad_ring", q + [0, -0.02, 0], yaw)
    p.spawn("ship_tern", q, yaw)
    p.volume(name, "pad", q + [0, 6, 0], (26, 12, 42))
    p.volume(f"{name}_clear", "keep_clear", q + [0, 25, 0], (30, 50, 46))


def _quad_box(m, c, centre, t, grow=0.1):
    """Solid box for a patch with corners c[2][2]; its face lies on the patch, its thickness goes outwards."""
    mid = c.reshape(-1, 3).mean(0)
    z, x = c[1].mean(0) - c[0].mean(0), c[:, 1].mean(0) - c[:, 0].mean(0)
    L = np.linalg.norm(z)
    if L < 1e-3 or np.linalg.norm(x) < 1e-3:
        return
    z = z / L
    x = x - z * (x @ z)
    x /= np.linalg.norm(x)
    y = np.cross(z, x)
    if y @ (mid - centre) < 0:
        x, y = -x, -y
    w = max(np.linalg.norm(c[i, 1] - c[i, 0]) for i in (0, 1))
    m.collide((w + grow, t, L + grow), mid + y * t / 2, np.column_stack([x, y, z]))


def crust(m, fn, u, v, centre, t=0.35, out=(0.72, 0.70, 0.64), ins=(0.46, 0.50, 0.50), out_fn=None, ins_fn=None,
          bu=6, bv=12, doors=(), windows=(), keep=None, mats=(SHELL, "blue_grey"), solid=True):
    """Shell from fn(U, V) -> inside surface. u and v are the ends of each range.
    doors and windows are (u0, u1, v0, v1). Doors leave a gap in the solid boxes, windows do not.
    `keep(U, V)` breaks bits off, in both the look and the boxes."""
    centre = np.asarray(centre, float)
    cuts = list(doors) + list(windows)
    grid = lambda ends, n, k, src: np.unique(np.round(np.concatenate([np.linspace(*ends, n)] + [[c[k], c[k + 1]] for c in src]), 6))
    U, V = grid(u, 41, 0, cuts), grid(v, 73, 2, cuts)

    def stay(A, B, holes=cuts):
        ok = np.ones(np.shape(A), bool)
        for a0, a1, b0, b1 in holes:
            ok &= ~((A > a0) & (A < a1) & (B > b0) & (B < b1))
        return ok if keep is None else ok & keep(A, B)

    def outer(A, B):
        g = fn(A, B)
        d = g - centre
        return g + d / np.linalg.norm(d, axis=-1, keepdims=True) * t
    surf(m, mats[0], outer, U, V, centre, color=paint(out, out_fn), keep=stay)
    surf(m, mats[1], fn, U, V, centre, True, color=paint(ins, ins_fn), keep=stay)
    if solid:
        P, Q = grid(u, bu + 1, 0, doors), grid(v, bv + 1, 2, doors)
        for a0, a1 in zip(P, P[1:]):
            for b0, b1 in zip(Q, Q[1:]):
                if stay(np.array((a0 + a1) / 2), np.array((b0 + b1) / 2), doors):
                    _quad_box(m, np.array([[fn(np.array(a), np.array(b)) for b in (b0, b1)] for a in (a0, a1)]), centre, t)
    for a0, a1, b0, b1 in windows:
        glass(m, fn, a0, a1, b0, b1)
    return m


def glass(m, fn, a0, a1, b0, b1, mat="glass", rim=0.16):
    """Rounded pane set in a window hole."""
    e = np.linspace(0, 2 * math.pi, 33)
    sq = lambda q: np.sign(q) * np.abs(q) ** 0.45
    A, B = (a0 + a1) / 2 + (a1 - a0) / 2 * sq(np.sin(e)), (b0 + b1) / 2 + (b1 - b0) / 2 * sq(np.cos(e))
    vine(m, SHELL, fn(A, B), rim, 7, BONE)
    surf(m, mat, fn, np.linspace(a0, a1, 5), np.linspace(b0, b1, 5), fn(np.array((a0 + a1) / 2), np.array((b0 + b1) / 2)) * [0, 1, 0])


def door_hole(fn, a, w, h, axis=(0, 0, 0)):
    """(hole for crust(), distance of the wall from `axis` at the doorway) for a door at angle a."""
    u = np.linspace(0, 1, 400)
    g = fn(u, np.full(400, float(a)))
    k = int(np.argmax(g[:, 1] > axis[1] + h + 0.2))
    low = int(np.argmax(g[:, 1] > axis[1] - 0.05))
    d = np.linalg.norm((g - axis)[:, [0, 2]], axis=1)
    half = math.degrees(math.asin(min(0.95, (w / 2 + 0.2) / d[k])))
    return (float(u[low]) if low > 1 else -1.0, float(u[k]), a - half, a + half), float(d[low]), float(d[k])


def porch(p, name, a, r0, r1, w=2.0, h=2.4, axis=(0, 0, 0), lock=True, inner=True, seed=1):
    """Doorway tunnel from r0 to r1 metres out at angle a, with a door outside and, for an airlock, one inside."""
    m, H = Mesh(), _mouth(w, h, seed=seed)
    at = lambda U, V, k=1.0: np.stack([H[V.astype(int), 0] * k, H[V.astype(int), 1] * (1 + (k - 1) * w / 2 / h), r0 + (r1 - r0) * U], -1)
    idx, mid = np.arange(33), np.array([0, h / 2, (r0 + r1) / 2])
    k = 1 + 0.6 / w
    ax = lambda U, V: np.stack([0 * U, 0 * U + h * 0.45, r0 + (r1 - r0) * U], -1)
    surf(m, "blue_grey", at, np.linspace(0, 1, 5), idx, ax, True, color=paint((0.6, 0.64, 0.64)))
    surf(m, SHELL, lambda U, V: at(U, V, k), np.linspace(0, 1, 5), idx, ax, color=paint(BONE_DIM))
    for z in (r0, r1):
        q = np.column_stack([H * (1 + 0.3 / w), np.full(33, z)])
        q[0, 1] = q[-1, 1] = -0.1
        vine(m, SHELL, q, 0.24, 9, BONE)
    for q in np.arange(r0 + 0.7, r1 - 0.3, 0.9):
        vine(m, "screen_lit", np.column_stack([H * 0.985, np.full(33, q)])[3:-3], 0.016, 5)
    L = r1 - r0
    m.box("blue_grey", (w + 0.3, 0.1, L + 0.3), mid * [0, 0, 1] + [0, -0.045, 0], bevel=0, color=0.8)
    m.collide((w + 0.6, 0.3, L + 0.3), mid * [0, 0, 1] + [0, -0.15, 0])
    for s in (-1, 1):
        m.collide((0.3, h + 0.4, L + 0.2), (s * (w / 2 + 0.15), h / 2 + 0.2, mid[2]))
    m.collide((w + 0.6, 0.3, L + 0.2), (0, h + 0.2, mid[2]))
    p.own_mesh(f"porch_{name}", Mesh().merge(m, axis, ry(a)))
    X, Z = ry(a)[:, 0], ry(a)[:, 2]
    for on, n, r in ((lock, f"door_{name}", r1 + 0.36), (inner, f"door_{name}_in", r0 - 0.36)):
        if on:
            at_ = np.asarray(axis, float) + Z * r
            p.moving(n, "door", leaf(Mesh(), w, h, seed), at_, X * (w + 0.5), 0.9, yaw=a, radius=2.2, use_at=at_)


def dome(R, H, ridges=0, deep=0.04, power=0.9, axis=(0, 0, 0), ratio=1.0):
    """Surface for crust(): u from the ground to the crown, v the angle. `ratio` stretches it along X."""
    ax = np.asarray(axis, float)

    def fn(U, V):
        q = np.clip(U, 0, 1) * math.pi / 2
        r = R * np.maximum(np.cos(q), 1e-4) ** power * (1 + deep * np.cos(np.radians(V) * ridges) * (1 - U) if ridges else 1)
        return ax + pol(r, V, H * np.sin(q)) * [ratio, 1, 1]
    return fn


def ramp(m, r_out, width, y0, y1, a0, a1, rail=(True, False), step=8.0, mat="blue_grey", tone=(0.75, 0.76, 0.72), axis=(0, 0, 0)):
    """Spiral ramp from height y0 at angle a0 to y1 at a1. r_out(y) is its outer edge. rail = (inner, outer)."""
    ax = np.asarray(axis, float)
    n = math.ceil(abs(a1 - a0) / step)
    q = np.linspace(0, 1, 2 * n + 1)
    at = lambda U, V, dy=0.0: ax + pol(r_out(y0 + (y1 - y0) * U) - width * V, a0 + (a1 - a0) * U, y0 + (y1 - y0) * U + dy)
    v = np.linspace(0, 1, 4)
    far = np.array([0, 1e4, 0])
    surf(m, mat, at, q, v, ax - far, color=paint(tone, lambda U, V: 0.9 + 0.1 * np.sin(U * n * math.pi * 2)))
    surf(m, SHELL, lambda U, V: at(U, V, -0.28 - 0.15 * np.sin(V * math.pi)), q, v, ax + far, color=paint(BONE_DIM))
    for V in (0, 1):
        vine(m, SHELL, at(q, 0 * q + V, -0.12), 0.17, 7, BONE)
    for V, on in ((1, rail[0]), (0, rail[1])):
        if on:
            s = q[2:]
            vine(m, SHELL, at(s, 0 * s + V, 1.05), 0.05, 6, BONE)
            for k in s[::3]:
                vine(m, SHELL, [at(k, V, -0.05), at(k, V, 1.05)], [0.07, 0.035], 5, BONE)
    for k in range(n):
        u0, u1 = k / n, (k + 1) / n
        c = at((u0 + u1) / 2, 0.5)
        yaw = a0 + (a1 - a0) * (u0 + u1) / 2
        L = r_out(y0 + (y1 - y0) * u0) * math.radians(abs(a1 - a0) / n) * 1.04
        m.collide((L, 0.24, width), c - [0, 0.12, 0], ry(yaw))
        for V, on in ((1, rail[0]), (0, rail[1])):
            if on and k:
                m.collide((L, 1.3, 0.25), at((u0 + u1) / 2, V + (0.13 if V else -0.13) / width, 0.6), ry(yaw))
    return m


def deck(m, r, y, sectors, hub=0.0, step=20.0, mat="blue_grey", tone=(0.75, 0.76, 0.72)):
    """Round floor at height y over the angles in `sectors`, plus a full disc of radius `hub`."""
    parts = [(0.0, r, a, b) for a, b in sectors] + ([(0.0, hub, 0, 360)] if hub else [])
    for r0, r1, a, b in parts:
        n = max(2, round((b - a) / 10))
        f = lambda U, V, dy=0.0: pol(r1 * U, V, y + dy)
        surf(m, mat, f, np.linspace(0, 1, 5), np.linspace(a, b, n + 1), (0, y - 1e4, 0), color=paint(tone))
        surf(m, SHELL, lambda U, V: f(U, V, -0.3), np.linspace(0, 1, 5), np.linspace(a, b, n + 1), (0, y + 1e4, 0), color=paint(BONE_DIM))
        k = max(1, round((b - a) / step))
        for i in range(k):
            c, w = a + (b - a) * (i + 0.5) / k, 2 * r1 * math.tan(math.radians((b - a) / k / 2))
            m.collide((w, 0.3, r1), pol(r1 / 2, c, y - 0.15), ry(c))
    return m


# ---------------------------------------------------------------- pieces
@piece()
def rg_beacon(m):
    """Landing beacon, 11 m: a curved stem with a lamp in a shell cup."""
    p = smooth_path([(0, -0.3, 0), (0.1, 3, 0), (0.0, 7, 0.1), (0.35, 10.2, 0.5)], 6)
    vine(m, SHELL, p, np.linspace(0.34, 0.09, len(p)), 9, BONE)
    m.lathe(SHELL, [(0.12, 0), (0.5, 0.25), (0.62, 0.7), (0.55, 0.72), (0.4, 0.3), (0, 0.15)], p[-1], seg=20, color=BONE, crease=80)
    m.sphere("lamp_amber", 0.28, p[-1] + [0, 0.55, 0], 12, 7)
    m.collide((0.6, 10, 0.6), (0.1, 5, 0.1))


@piece(far=250)
def rg_sail(m):
    """Copper shade sail, 7 x 5 m, on a bent mast. Gives shade and sheds heat."""
    p = smooth_path([(0, 0, -2.6), (0, 2.4, -3.0), (0, 4.4, -1.6), (0, 4.6, 0.6)], 6)
    vine(m, SHELL, p, np.linspace(0.2, 0.05, len(p)), 8, BONE)
    ribs = np.linspace(-1, 1, 7)

    def web(U, V):
        x = 3.5 * V * (0.35 + 0.65 * np.sqrt(U))
        scallop = 0.35 * np.abs(np.sin((V + 1) * 3 * math.pi)) * U
        return np.stack([x, 4.4 - 0.9 * V ** 2 - 0.5 * (U - 0.5) ** 2 - 0.12 * np.abs(np.sin((V + 1) * 3 * math.pi)), -1.9 + 4.6 * U * (1 - 0.18 * V ** 2) - scallop], -1)
    tone = paint((0.36, 0.13, 0.065), lambda U, V: 0.75 + 0.25 * np.abs(np.cos((V + 1) * 3 * math.pi)))
    surf(m, "cloth", web, np.linspace(0, 1, 9), np.linspace(-1, 1, 49), (0, 0, 0), color=tone)
    for r in ribs:
        q = np.linspace(0, 1, 9)
        vine(m, SHELL, web(q, 0 * q + r) + [0, 0.02, 0], np.linspace(0.07, 0.02, 9), 5, BONE)
    m.collide((0.4, 3.4, 0.5), (0, 1.7, -2.8))


@piece(far=140)
def rg_crop(m):
    """Bed of three water crops, 3 x 2 m: broad leaves, reeds and red fruit."""
    g = np.random.default_rng(11)
    for _ in range(26):
        x, z, kind = 2.8 * (g.random() - 0.5), 1.8 * (g.random() - 0.5), g.integers(3)
        h, s = (0.5, 1.3, 0.8)[kind] * (0.7 + 0.6 * g.random()), g.random() * 6.28
        for q in range(4 if kind != 1 else 2):
            a = s + q * 1.6
            d = np.array([math.cos(a), 0, math.sin(a)])
            w = np.array([-d[2], 0, d[0]]) * (0.16, 0.03, 0.09)[kind]
            f = lambda U, V: np.array([x, 0, z]) + (d * (0.5, 0.12, 0.35)[kind]) * (U ** 1.4)[..., None] + np.stack([0 * U, h * np.sin(U * (2.2, 1.6, 1.9)[kind]), 0 * U], -1) + (V * np.sin(0.25 + 2.8 * U))[..., None] * w
            surf(m, "foliage", f, np.linspace(0, 1, 5), np.array([-1.0, 1.0]), (x, -9, z), color=(0.6 + 0.5 * g.random()) * np.array([(0.9, 1, 0.7), (1, 0.95, 0.5), (0.7, 1, 0.8)][kind]))
        if kind == 2:
            m.sphere("skin_fruit", 0.07, (x, h * 0.8, z), 8, 5, color="#8E2F22")


@piece(far=300)
def rg_cradle(m):
    """Vehicle cradle, 4 x 6 m: two low jaws and a copper track set flush in the floor."""
    for s in (-1, 1):
        for k in range(5):
            z = -2.2 + 1.1 * k
            vine(m, SHELL, smooth_path([(s * 2.3, -0.1, z), (s * 2.35, 0.35, z), (s * 1.9, 0.62, z)], 4), np.linspace(0.2, 0.07, 9), 7, BONE)
        m.box("steel_bright", (0.35, 0.02, 6.4), (s * 1.1, 0.005, 0), bevel=0, color=COPPER)
        m.collide((0.55, 0.6, 5), (s * 2.2, 0.3, 0))
    for z in (-3, 3):
        m.cyl("lamp_amber", 0.09, 0.03, (0, 0, z), seg=10)


@piece()
def rg_lamp(m):
    """Yard lamp, 5 m, hanging its light from a hook."""
    p = smooth_path([(0, -0.2, 0), (0.05, 2.5, -0.1), (0, 4.5, 0.2), (0, 4.9, 1.0), (0, 4.5, 1.4)], 5)
    vine(m, SHELL, p, np.linspace(0.17, 0.05, len(p)), 8, BONE)
    m.lathe(SHELL, [(0.36, -0.35), (0.3, -0.1), (0.16, 0.05), (0, 0.08)], p[-1], seg=16, color=BONE, crease=80)
    m.lathe("lamp_warm", [(0, -0.33), (0.2, -0.28), (0.28, -0.18)], p[-1], seg=14, crease=80)
    m.collide((0.35, 4, 0.35), (0, 2, 0))


@piece(far=160)
def rg_bedroll(m):
    """Mattress on driftshell, a lamp and a tin."""
    m.box("linen", (2.0, 0.14, 0.85), (0, 0.13, 0), bevel=0.05, color=0.7)
    m.box("blanket_blue", (1.1, 0.08, 0.95), (0.4, 0.21, 0.02), ry(4), bevel=0.03)
    m.box("cloth", (0.4, 0.13, 0.5), (-0.75, 0.24, 0), ry(-8), bevel=0.05, color="#6E5A44")
    m.cyl("steel", 0.07, 0.16, (-1.2, 0, 0.3), seg=10).sphere("lamp_warm", 0.06, (-1.2, 0.2, 0.3), 8, 5)
