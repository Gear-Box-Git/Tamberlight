"""Reefwright outposts: the parts and builders for small sites that stand on a moon.

Every site is measured from its own middle: `pol(r, a)` is r metres out at angle a, 0 being the front (+Z)
and 90 being +X. Ground slabs have their top at y=0 and a skirt 4 m deep, so the terrain should lie
0.2 m or so below y=0. Shells are made with `crust()`: one curved surface becomes an inside, an outside,
doorways, windows and the solid boxes that match.
"""
import math

import numpy as np

from . import props
from ..kit.drift import blown
from ..kit.mesh import Mesh, align_y, rx, ry, smooth_path
from ..kit.place import Kit
from .reefwright import BONE, BONE_DIM, COPPER, INK, SHELL, UP, _mouth, _wave, bedding, blade, leaf, lozenge, oval, puck, rail, surf, thrift, vine

KIT = Kit("reefwright_ground")


def piece(name=None, far=0.0, tol=0.0025):
    """KIT.piece, drawn thriftily."""
    def deco(fn):
        with thrift(tol):
            return KIT.piece(name, far)(fn)
    return deco




def pol(r, a, y=0.0):
    t = np.radians(a)
    return np.stack(np.broadcast_arrays(r * np.sin(t), y, r * np.cos(t)), -1).astype(float)


def paint(rgb, fn=None):
    """Colour function for surf(): rgb times fn(U, V)."""
    return lambda U, V: np.clip((np.ones_like(U) if fn is None else fn(U, V))[..., None] * np.array(rgb), 0, 1)


def solid_rim(m, P, at, deep, high):
    """Solid boxes under a flat top whose outline is P (closed, seen from above), each reaching `deep` in from it."""
    for a0, a1 in zip(P, P[1:]):
        d = a1 - a0
        L, z = np.linalg.norm(d), d / np.linalg.norm(d)
        x = np.array([z[2], 0, -z[0]])
        x *= np.sign(x @ ((a0 + a1) / 2 - at))
        m.collide((deep, high, L + 0.02), (a0 + a1) / 2 - x * deep / 2 - [0, high / 2, 0], np.column_stack([x, [0, 1, 0], np.cross(x, [0, 1, 0])]))


def slab(p, name, rx_, rz_, at=(0, 0, 0), tone=(0.62, 0.60, 0.55), mat="grown_floor", seed=1, wobble=0.05, group="", over=None, pad_z=None):
    """Flat grown ground with a soft edge, rx_ by rz_ metres from the middle. `over` is what the wind has laid over that edge, see
    kit/drift.py, but not where a pad at `pad_z` joins on. Without one it is laid `at` its own height, and runs in under its neighbour."""
    a = np.linspace(0, 360, 97)
    t = np.radians(a)
    k = 1 + wobble * _wave(np.minimum(t, 2 * math.pi - t) * 2, seed)
    at = np.asarray(at, float)
    edge = lambda q: np.interp(q % 360, a, k)
    f = lambda U, V: at + np.stack([(rx_ * edge(V) + 2 * np.clip(U - 1, 0, 1)) * np.clip(U, 0, 1) * np.sin(np.radians(V)),
                                    -4 * np.clip(U - 1, 0, 1),
                                    (rz_ * edge(V) + 2 * np.clip(U - 1, 0, 1)) * np.clip(U, 0, 1) * np.cos(np.radians(V))], -1)
    m = Mesh()
    rings = lambda U, V: 0.9 + 0.07 * np.sin(U * 40 + 2 * np.sin(np.radians(V) * 3)) + 0.05 * _wave(U * 9, seed)
    surf(m, mat, f, np.array([0, .15, .3, .45, .6, .75, .9, 1, 1.3, 2]), a, at - [0, 60, 0], color=paint(tone, rings), flat=(0, 2))
    surf(m, mat, lambda U, V: at + (f(0 * U + 2, V) - at) * np.stack([U, 0 * U + 1, U], -1), np.array([0, 1.0]), a, at + [0, 60, 0], color=0.4)      # an underside
    P = f(np.ones(97), a)      # solid ground: strips inside, and along the edge boxes that follow the outline as drawn
    solid_rim(m, P, at, min(8.0, rx_ * 0.6), 4)
    n = max(5, round(2 * rz_ / 5))
    e = np.linspace(-1, 1, n + 1) * (rz_ - 2.5)
    out = P - at
    for z0, z1 in zip(e, e[1:]):
        half = [np.abs(out[np.sign(out[:, 0]) == s][np.argsort(np.abs(out[np.sign(out[:, 0]) == s, 2] - z))[:2], 0]).min() for z in (z0, z1) for s in (-1, 1)]
        w = max(1.0, min(half) - 0.3)
        m.collide((2 * w, 4, z1 - z0 + 0.02), at + [0, -2, (z0 + z1) / 2])
    if over:
        sand = blown(Mesh(), P[:-1:2, [0, 2]], seed, lap=0.5 if pad_z is None else 1.6,
                     gaps=[] if pad_z is None else [(0, pad_z - 10, 17.5), (0, pad_z + 8, 17.5)], **over)
        m.merge(sand, (0, at[1], 0))
    p.own_mesh(name, m, group=group)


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
          bu=6, bv=12, doors=(), arches=(), windows=(), keep=None, mats=(SHELL, "blue_grey"), solid=True, low=1):
    """Shell from fn(U, V) -> inside surface. u and v are the ends of each range.
    doors and windows are (u0, u1, v0, v1). Doors leave a gap in the solid boxes, windows do not.
    A door's square hole is closed up to its arch by the matching (angle, width, height, axis) in `arches`.
    bu may be the list of heights at which the boxes part, for keeping slopes well away from 45 degrees.
    `keep(U, V)` breaks bits off, in both the look and the boxes."""
    centre = np.asarray(centre, float)
    if abs(v[1] - v[0]) == 360:  # a closed shell: join its ends where no opening is cut
        spans = list(doors) + list(windows)
        s = next(s for s in range(-180, 180, 2) if all((c[2] - 1 - s) // 360 == (c[3] + 1 - s) // 360 for c in spans))
        turn = [-360 * ((c[2] - s) // 360) for c in spans]
        spans = [(c[0], c[1], c[2] + q, c[3] + q) for c, q in zip(spans, turn)]
        arches = [(d[0] + q, *d[1:]) for d, q in zip(arches, turn)]
        doors, windows, v = spans[:len(doors)], spans[len(doors):], (s, s + 360)
    cuts = list(doors) + list(windows)
    grid = lambda ends, n, k, src: np.unique(np.round(np.concatenate([np.linspace(*ends, n)] + [np.clip([c[k], c[k + 1]], *ends) for c in src]), 6))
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
        P, Q = grid(u, bu + 1, 0, doors) if isinstance(bu, int) else np.unique(np.concatenate([bu, *[c[:2] for c in doors]]).clip(*u)), grid(v, bv + 1, 2, doors)
        floor = float(fn(np.array(P[0]), np.array(Q[0]))[1])
        for a0, a1 in zip(P, P[1:]):
            for b0, b1 in zip(Q, Q[1:]):
                if not stay(np.array((a0 + a1) / 2), np.array((b0 + b1) / 2), doors):
                    continue
                k = low if fn(np.array(a0), np.array(b0))[1] - floor < 2.4 else 1       # finer where people walk into it
                for c0, c1 in zip(np.linspace(b0, b1, k + 1), np.linspace(b0, b1, k + 1)[1:]):
                    _quad_box(m, np.array([[fn(np.array(a), np.array(b)) for b in (c0, c1)] for a in (a0, a1)]), centre, t)
    skins = ((lambda A, B: outer(A, B), mats[0], False, out, out_fn), (fn, mats[1], True, ins, ins_fn))
    for hole in windows:
        glass(m, fn, outer, hole, centre, skins)
    for hole, (a, w, h, ax) in zip(doors, arches):
        lo = max(hole[0], u[0])
        mid, half = np.array([lo, (hole[2] + hole[3]) / 2]), np.array([hole[1] - lo, (hole[3] - hole[2]) / 2])
        for skin, lap in zip(skins, (0.12, 0.3)):  # the outside stands further from the middle, so it needs a tighter arch
            P = _arch_on(fn, hole, a, w, h, np.asarray(ax, float), lap)
            d = (P - mid) / half
            Q = mid + d / np.maximum(np.abs(d).max(1), 1e-6)[:, None] * half
            for corner in ((hole[1], hole[2]), (hole[1], hole[3])):  # the two top corners must be met exactly
                Q[np.argmin(np.abs((Q - corner) / half).max(1))] = corner
            Q = mid + (Q - mid) * 1.03  # laps over the edge of the hole, so no hairline shows between two curves
            f, mat, inward, rgb, tone = skin
            at = lambda S, K: (P[K.astype(int)] * (1 - S[..., None]) + Q[K.astype(int)] * S[..., None])
            surf(m, mat, lambda S, K: f(at(S, K)[..., 0], at(S, K)[..., 1]), np.linspace(0, 1, 6), np.arange(len(P)), centre, inward,
                 color=lambda S, K: paint(rgb, tone)(at(S, K)[..., 0], at(S, K)[..., 1]))
    return m


def _arch_on(fn, hole, a, w, h, axis, lap=0.3):
    """Where a porch's arch, seen square on, falls on a shell: (u, v) for each point from one foot over to the other."""
    H = _mouth(w, h, seed=1)
    k = np.maximum(np.abs(H), np.abs(H[::-1]))  # the tunnel may come from either side, so allow for its mirror image
    H = np.sign(H) * k * [1 + lap / w, 1 + lap / 1.5 / h]
    X = ry(a)[:, 0]
    u, v = np.full(len(H), (max(hole[0], 0) + hole[1]) / 2), np.full(len(H), float(a))
    for _ in range(40):
        g = fn(u, v) - axis
        ex, ey = H[:, 0] - g @ X, H[:, 1] - g[:, 1]
        du = (fn(u + 1e-3, v)[:, 1] - g[:, 1] - axis[1]) / 1e-3
        dv = ((fn(u, v + 0.1) - axis) @ X - g @ X) / 0.1
        u = np.clip(u + 0.7 * ey / np.where(np.abs(du) < 0.5, 0.5, du), max(hole[0], 0), hole[1])
        v = np.clip(v + 0.7 * ex / np.where(np.abs(dv) < 0.01, 0.01, dv), hole[2], hole[3])
    return np.column_stack([u, v])


def solid_along(m, path, r, top=2.6, floor=0.0):
    """Solid boxes along a limb, for as much of it as people can walk into."""
    p = np.asarray(path, float)
    r = np.broadcast_to(np.asarray(r, float), len(p))
    for a, b, q, s in zip(p, p[1:], r, r[1:]):
        L = np.linalg.norm(b - a)
        if min(a[1], b[1]) < floor + top and max(a[1], b[1]) > floor - 0.1 and L > 1e-3:
            k = 1.72 * max(q, s)
            m.collide((k, L + 0.1, k), (a + b) / 2, align_y(b - a))


def glass(m, fn, outer, hole, centre, skins, mat="glass", rim=0.11):
    """Rounded window through both skins of a crust: a lined opening, a rim on each side and a pane between them."""
    a0, a1, b0, b1 = hole
    e = np.linspace(0, 2 * math.pi, 57)
    s, c = np.sin(e), np.cos(e)
    sq = lambda q: np.sign(q) * np.abs(q) ** 0.45
    mid, half = np.array([(a0 + a1) / 2, (b0 + b1) / 2]), np.array([(a1 - a0) / 2, (b1 - b0) / 2])
    P = np.column_stack([sq(s), sq(c)]) * 0.98
    Q = P / np.abs(P).max(1)[:, None]          # the square hole, point for point
    P, Q = mid + P * half, mid + Q * half * 1.025      # laps over the edge of the hole, so no hairline shows
    k = np.arange(len(e))
    at = lambda S, K: (P[K.astype(int)] * (1 - S[..., None]) + Q[K.astype(int)] * S[..., None])
    for f, skin, inward, rgb, tone in skins:
        surf(m, skin, lambda S, K: f(at(S, K)[..., 0], at(S, K)[..., 1]), np.linspace(0, 1, 3), k, centre, inward,
             color=lambda S, K: paint(rgb, tone)(at(S, K)[..., 0], at(S, K)[..., 1]))
        vine(m, SHELL, f(P[:, 0], P[:, 1]), rim, 12, BONE, exact=True)
    I, O = fn(P[:, 0], P[:, 1]), outer(P[:, 0], P[:, 1])
    hub = (I.mean(0) + O.mean(0)) / 2
    surf(m, SHELL, lambda S, K: I[K.astype(int)] * (1 - S[..., None]) + O[K.astype(int)] * S[..., None], np.linspace(0, 1, 3), k,
         lambda S, K: np.broadcast_to(hub, (*np.shape(S), 3)), True, color=BONE_DIM)
    pane = lambda A, B: (fn(A, B) + outer(A, B)) / 2
    surf(m, mat, lambda S, K: pane(mid[0] + (P[K.astype(int), 0] - mid[0]) * S, mid[1] + (P[K.astype(int), 1] - mid[1]) * S), np.linspace(0, 1, 4), k, hub * [0, 1, 0])


def indoors(p, name, at, size):
    """The volume that counts as inside a round room: crossed boxes that stay within its wall. The first bears the name."""
    x, y, z = size
    for i, (a, b) in enumerate(((0.92, 0.42), (0.42, 0.92), (0.70, 0.70))):
        p.volume(name if i == 0 else f"{name}_{i + 1}", "interior", at, (x * a, y, z * b))


def two_skins(p, name, m, fn, centre, u=(0, 1), floor=None):
    """Puts a round house into the place as two models: `name`, all that is seen from its room, and `name`_out, its
    outside. The outside goes in the group "hull", which the fill light of the rooms leaves alone, so that no house
    glows by itself at night. `floor` is (material, colour) of a floor for the room, for one that stands on the ground."""
    c = np.asarray(centre, float)
    U, V = np.meshgrid(np.linspace(*u, 60), np.arange(-180, 180, 3.0), indexing="ij")
    g = (fn(U, V) - c).reshape(-1, 3)
    far = np.linalg.norm(g, axis=1)
    g = g / far[:, None]
    skins = Mesh(), Mesh()
    skins[0].col = m.col
    for mat, parts in m.parts.items():
        for pos, nrm, uv, col, idx in parts:
            q = pos[idx].mean(1) - c
            r = np.linalg.norm(q, axis=1)
            d = q / np.maximum(r, 1e-9)[:, None]
            near = np.concatenate([(e @ g.T).argmax(1) for e in np.array_split(d, len(d) // 2000 + 1)])
            out = mat != "glass" and np.median(r - far[near]) > 0.2      # each surface goes whole
            skins[int(out)].parts.setdefault(mat, []).append((pos, nrm, uv, col, idx))
    if floor:
        mat, rgb, y = floor
        a = np.arange(0, 361, 5.0)
        e = fn(0 * a + u[0], a)
        mid = np.array([e[:-1, 0].mean(), 0, e[:-1, 2].mean()])
        edge = (e - mid) * [1, 0, 1] * (1 + 0.15 / np.linalg.norm((e - mid)[:, [0, 2]], axis=1))[:, None]
        surf(skins[0], mat, lambda S, K: mid + [0, y + 0.012, 0] + edge[K.astype(int)] * S[..., None], np.linspace(0, 1, 5), np.arange(len(a)), mid - [0, 60, 0], color=rgb, flat=(0, 2))
    p.own_mesh(name, skins[0])
    p.own_mesh(f"{name}_out", skins[1], group="hull")


def door_hole(fn, a, w, h, axis=(0, 0, 0)):
    """(hole for crust(), distance of the wall from `axis` at the doorway) for a door at angle a."""
    u = np.linspace(0, 1, 400)
    g = fn(u, np.full(400, float(a)))
    k = int(np.argmax(g[:, 1] > axis[1] + h + 0.2))
    low = int(np.argmax(g[:, 1] > axis[1] - 0.05))
    d = np.linalg.norm((g - axis)[:, [0, 2]], axis=1)
    half = math.degrees(math.asin(min(0.95, (w / 2 + 0.2) / d[k])))
    return (float(u[low]) if low > 1 else -1.0, float(u[k]), a - half, a + half), float(d[low]), float(d[k])


def wing(m, w, h, r0, r1, lock, inner, roof=None):
    """The ear of shell beside each porch door: the door rolls across it, hung from its rail."""
    a = np.linspace(0, math.pi / 2, 15)
    x1, top = 1.5 * w + 0.72, h + 0.72
    q = 0.3
    curve = np.column_stack([w / 2 + (x1 - w / 2) * np.sin(a) ** q, top * np.cos(a) ** q])[::-1]   # from the far foot over to the arch
    body = np.vstack([[w / 2 + 0.12, 0], [x1, 0], curve[1:-1], [w / 2, top], [-w / 2 - 0.15, top], [-w / 2 - 0.15, h + 0.25], [0, h + 0.2], [w / 2 - 0.1, h + 0.12], [w / 2 + 0.12, h * 0.75]])
    for on, z in ((lock, r1), (inner, r0)):
        if not on:
            continue
        s = 1 if z == r1 else -1
        cap, far, shape = (lambda x: top * max(1 - ((x - w / 2) / (x1 - w / 2)) ** (2 / q), 0) ** (q / 2)), x1, body
        if s < 0 and roof is not None:  # indoors the ear stays under the roof, falling evenly away from the door
            X = np.linspace(-w / 2 - 0.15, x1, 80)
            top_ = np.array([roof(x, z) for x in X]) - 0.05
            i = int(np.argmin(np.abs(X - w / 2)))
            top_[i:] = np.minimum.accumulate(top_[i:])
            top_[:i] = np.minimum.accumulate(top_[:i][::-1])[::-1]
            full = np.interp(X, curve[::-1][np.argsort(curve[::-1][:, 0]), 0], np.sort(curve[:, 1])[::-1], left=top)
            low = np.minimum(top_, full)
            good = low > 0.55 * h
            good[:i] = True
            n = i + int(np.argmin(good[i:])) if not good[i:].all() else len(X)
            far = X[n - 1]
            for _ in range(3):
                low[1:n - 1] = np.minimum(low[1:n - 1], (low[:n - 2] + low[1:n - 1] + low[2:n]) / 3)
            cap = lambda x: float(np.interp(x, X[:n], low[:n]))
            shape = np.vstack([[w / 2 + 0.12, 0], [far, 0], np.column_stack([X[:n], low[:n]])[::-1], [-w / 2 - 0.15, min(h + 0.25, low[0] - 0.05)], [0, h + 0.2], [w / 2 - 0.1, h + 0.12], [w / 2 + 0.12, h * 0.75]])
        puck(m, SHELL, shape * [1, -1], [(0.04, -0.11), (0.0, -0.07), (0.0, 0.07), (0.04, 0.11)], (0, 0, z), UP, BONE, crease=70)
        for k in np.linspace(0.25, 0.95, 5):  # flutes fanning over it
            x = w / 2 + (far - w / 2) * k
            for f in (1, -1):
                vine(m, SHELL, [(w / 2 + 0.25 + (x - w / 2 - 0.25) * 0.6, 0.0, z + f * 0.10), (w / 2 + 0.2 + (x - w / 2 - 0.2) * 0.85, min(h * 0.6, cap(x) - 0.4), z + f * 0.115), (x - 0.03, min(top * (1 - 0.10 * k ** 6), cap(x)) - 0.08, z + f * 0.09)], [0.03, 0.035, 0.025], 10, BONE_DIM)
        m.collide((far - w / 2, top, 0.24), ((far + w / 2) / 2, top / 2, z))
        bare = lambda x: x > far - 0.1 or cap(x) < h + 0.40        # the ear ends short of the rail here: hang it from the roof
        rail(m_ := Mesh(), w, h, 0.36, s, lambda x: roof(x, z + s * 0.36) if s < 0 and roof is not None and bare(x) else None)
        m.merge(m_, (0, 0, z + s * 0.36))


def porch(p, name, a, r0, r1, w=2.0, h=2.4, axis=(0, 0, 0), lock=True, inner=True, seed=1, room=None):
    """Doorway tunnel from r0 to r1 metres out at angle a, with a door outside and, for an airlock, one inside.
    `room` is the shell surface fn(U, V) the inner end stands in, so that nothing there grows through its roof."""
    m, H = Mesh(), _mouth(w, h, seed=seed)
    roof = None
    if room is not None:
        U, V = np.meshgrid(np.linspace(0, 0.99, 90), np.linspace(-180, 180, 361), indexing="ij")
        g = (room(U, V) - np.asarray(axis, float)).reshape(-1, 3) @ ry(a)

        def roof(x, z):
            near = np.argsort(np.hypot(g[:, 0] - x, g[:, 2] - z))[:3]
            return g[near, 1].max() if np.hypot(*(g[near[0], [0, 2]] - (x, z))) < 0.4 else 0.0
    wing(m, w, h, r0, r1, lock, inner, roof)
    at = lambda U, V, k=1.0: np.stack([H[V.astype(int), 0] * k, H[V.astype(int), 1] * (1 + (k - 1) * w / 2 / h), r0 + (r1 - r0) * U], -1)
    idx, mid = np.arange(33), np.array([0, h / 2, (r0 + r1) / 2])
    k = 1 + 0.4 / w
    ax = lambda U, V: np.stack([0 * U, 0 * U + h * 0.45, r0 + (r1 - r0) * U], -1)
    surf(m, "blue_grey", at, np.linspace(0, 1, 5), idx, ax, True, color=paint((0.6, 0.64, 0.64)))
    surf(m, SHELL, lambda U, V: at(U, V, k), np.linspace(0, 1, 5), idx, ax, color=paint(BONE_DIM))
    for z in (r0, r1):
        q = np.column_stack([H * [1 + 0.3 / w, 1 + 0.17 / h], np.full(33, z)])
        q[0, 1] = q[-1, 1] = -0.1
        vine(m, SHELL, q, 0.24, 20, BONE, exact=True)
    t = np.gradient(H, axis=0)
    t /= np.linalg.norm(t, axis=1, keepdims=True)
    n = np.column_stack([t[:, 1], -t[:, 0]])
    n *= np.sign(((np.array([0, h * 0.45]) - H) * n).sum(1))[:, None]
    for q in np.arange(r0 + 0.7, r1 - 0.3, 0.9):
        for mat, d, r, c in (("steel_dark", 0.004, 0.030, 0.5), ("screen_lit", 0.034, 0.016, 1.0)):
            vine(m, mat, np.column_stack([H + n * d, np.full(33, q)]), r, 9, c, exact=True)
    L = r1 - r0
    m.box("blue_grey", (w + 0.6, 0.1, L + 0.3), mid * [0, 0, 1] + [0, -0.045, 0], bevel=0, color=0.8)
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
        r = R * np.maximum(np.cos(q), 1e-4) ** power * (1 + deep * np.cos(np.radians(V) * ridges) * (1 - np.clip(U, 0, 1)) if ridges else 1)
        return ax + pol(r, V, H * np.sin(q)) * [ratio, 1, 1]
    return fn


def ramp(m, r_out, width, y0, y1, a0, a1, rail=(True, False), step=8.0, mat="blue_grey", tone=(0.75, 0.76, 0.72), axis=(0, 0, 0), kerb=(1.0, 1.0)):
    """Spiral ramp from height y0 at angle a0 to y1 at a1. r_out(y) is its outer edge. rail = (inner, outer).
    `kerb` = how far up the outer and inner edge beads run, where a landing takes over from them."""
    ax = np.asarray(axis, float)
    n = math.ceil(abs(a1 - a0) / step)
    q = np.linspace(0, 1, 2 * n + 1)
    at = lambda U, V, dy=0.0: ax + pol(r_out(y0 + (y1 - y0) * U) - width * V, a0 + (a1 - a0) * U, y0 + (y1 - y0) * U + dy)
    v = np.linspace(0, 1, 4)
    far = np.array([0, 1e4, 0])
    surf(m, mat, at, q, v, ax - far, color=paint(tone, lambda U, V: 0.9 + 0.1 * np.sin(U * n * math.pi * 2)))
    surf(m, SHELL, lambda U, V: at(U, V, -0.28 - 0.15 * np.sin(V * math.pi)), q, v, ax + far, color=paint(BONE_DIM))
    for V in (0, 1):
        vine(m, SHELL, at(q * kerb[V], 0 * q + V, -0.12), 0.17, 12, BONE)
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
        for V, on in ((1, rail[0]), (0, rail[1])):
            if on and k:
                m.collide((L, 1.3, 0.25), at((u0 + u1) / 2, V + (0.13 if V else -0.13) / width, 0.6), ry(yaw))
    n *= 3  # the floor in steps too low to feel
    for k in range(n):
        u = (k + 0.5) / n
        L = r_out(y0 + (y1 - y0) * k / n) * math.radians(abs(a1 - a0) / n) * 1.03
        m.collide((L, 0.42, width), at(u, 0.5) - [0, 0.21, 0], ry(a0 + (a1 - a0) * u))
    return m


def deck(m, r, y, sectors, hub=0.0, step=20.0, mat="blue_grey", tone=(0.75, 0.76, 0.72)):
    """Round floor at height y over the angles in `sectors`, plus a full disc of radius `hub`."""
    parts = [(0.0, r, a, b) for a, b in sectors] + ([(0.0, hub, 0, 360)] if hub else [])
    for r0, r1, a, b in parts:
        n = max(2, round((b - a) / 10))
        f = lambda U, V, dy=0.0: pol(r1 * U, V, y + dy)
        surf(m, mat, f, np.linspace(0, 1, 5), np.linspace(a, b, n + 1), (0, y - 1e4, 0), color=paint(tone), flat=(0, 2))
        surf(m, SHELL, lambda U, V: f(U, V, -0.3), np.linspace(0, 1, 5), np.linspace(a, b, n + 1), (0, y + 1e4, 0), color=paint(BONE_DIM))
        k = max(1, round((b - a) / step))
        for i in range(k):
            c, w = a + (b - a) * (i + 0.5) / k, 2 * r1 * math.tan(math.radians((b - a) / k / 2))
            m.collide((w, 0.3, r1), pol(r1 / 2, c, y - 0.15), ry(c))
    return m


# ---------------------------------------------------------------- pieces
@piece()
def rg_beacon(m):
    """Landing beacon, 11 m: a curved stem with a caged lamp in a shell cup."""
    p = smooth_path([(0, -0.3, 0), (0.1, 3, 0), (0.0, 7, 0.1), (0.35, 10.2, 0.5)], 9)
    vine(m, SHELL, p, np.linspace(0.34, 0.09, len(p)), 24, BONE, exact=True)
    m.lathe(SHELL, [(0.72, -0.05), (0.62, 0.05), (0.42, 0.18), (0.32, 0.45)], seg=36, color=BONE_DIM, crease=80)
    c = p[-1]
    m.lathe(SHELL, [(0.09, -0.06), (0.30, 0.08), (0.5, 0.28), (0.60, 0.55), (0.62, 0.7), (0.58, 0.72), (0.54, 0.55), (0.42, 0.32), (0.2, 0.18), (0, 0.15)], c, seg=40, color=BONE, crease=80)
    m.lathe("steel_satin", [(0.12, 0.14), (0.12, 0.30), (0.2, 0.32), (0.2, 0.36), (0, 0.36)], c, seg=28, color=COPPER)
    m.lathe("lamp_amber", [(0.17, 0.36), (0.2, 0.42), (0.2, 0.62), (0.14, 0.74), (0, 0.78)], c, seg=28, crease=80)
    for k in range(4):
        a = k * math.pi / 2 + 0.4
        d = np.array([math.cos(a), 0, math.sin(a)])
        vine(m, "steel_satin", [c + d * 0.2 + [0, 0.34, 0], c + d * 0.25 + [0, 0.55, 0], c + d * 0.17 + [0, 0.78, 0], c + [0, 0.84, 0]], 0.012, 8, COPPER)
    solid_along(m, p[::3], np.linspace(0.34, 0.09, len(p))[::3], 9)


@piece(far=250)
def rg_sail(m):
    """Copper shade sail, 7 x 5 m, on a bent mast. Gives shade and sheds heat."""
    p = smooth_path([(0, -0.05, -2.6), (0, 2.4, -3.0), (0, 4.4, -1.6), (0, 4.6, 0.6)], 9)
    vine(m, SHELL, p, np.linspace(0.2, 0.05, len(p)), 18, BONE, exact=True)
    m.lathe(SHELL, [(0.42, -0.03), (0.36, 0.03), (0.25, 0.10), (0.19, 0.28)], (0, 0, -2.6), seg=32, color=BONE_DIM, crease=80)
    ribs = np.linspace(-1, 1, 7)

    def web(U, V):
        x = 3.5 * V * (0.35 + 0.65 * np.sqrt(U))
        scallop = 0.35 * np.abs(np.sin((V + 1) * 3 * math.pi)) * U
        return np.stack([x, 4.4 - 0.9 * V ** 2 - 0.5 * (U - 0.5) ** 2 - 0.12 * np.abs(np.sin((V + 1) * 3 * math.pi)), -1.9 + 4.6 * U * (1 - 0.18 * V ** 2) - scallop], -1)
    tone = paint((0.36, 0.13, 0.065), lambda U, V: 0.75 + 0.25 * np.abs(np.cos((V + 1) * 3 * math.pi)))
    surf(m, "cloth", web, np.linspace(0, 1, 13), np.linspace(-1, 1, 73), (0, 0, 0), color=tone)
    q = np.linspace(0, 1, 13)
    for r in ribs:
        vine(m, SHELL, web(q, 0 * q + r) + [0, 0.02, 0], np.linspace(0.07, 0.02, 13), 9, BONE, exact=True)
    v = np.linspace(-1, 1, 73)
    for u in (0.0, 1.0):  # hem
        vine(m, "cloth", web(0 * v + u, v), 0.014, 6, (0.2, 0.07, 0.035), exact=True)
    vine(m, SHELL, web(0 * ribs, ribs) + [0, 0.03, 0], 0.05, 12, BONE)
    solid_along(m, p[::3], np.linspace(0.2, 0.08, len(p))[::3], 3.0)


@piece(far=140)
def rg_crop(m):
    """Raft of three water crops, 3 x 2 m, for a pool: broad leaves, reeds, and a bush with red fruit on stalks."""
    g = np.random.default_rng(11)
    e = np.linspace(0, 2 * math.pi, 41)[:-1]
    edge = np.column_stack([np.sign(np.cos(e)) * np.abs(np.cos(e)) ** 0.7 * 1.5, np.sign(np.sin(e)) * np.abs(np.sin(e)) ** 0.7 * 1.0]) * (1 + 0.025 * np.sin(5 * e))[:, None]
    puck(m, SHELL, edge, [(0.10, -0.02), (0.0, 0.02), (0.0, 0.085), (0.02, 0.105), (0.05, 0.105), (0.07, 0.07)], color=BONE_DIM, crease=70)
    puck(m, "concrete", edge, [(0.06, 0.03), (0.06, 0.08), (0.30, 0.092)], color=(0.24, 0.17, 0.12), crease=80)
    for k in range(18):
        x, z, kind = 2.5 * (g.random() - 0.5), 1.5 * (g.random() - 0.5), k % 3
        s = g.random() * 6.28
        tone = (0.75 + 0.5 * g.random()) * np.array([(0.9, 1, 0.7), (1, 0.95, 0.5), (0.7, 1, 0.8)][kind])
        h = (0.5, 1.25, 0.72)[kind] * (0.75 + 0.5 * g.random())
        for q in range((6, 4, 5)[kind]):
            blade(m, (x, 0.07, z), h * (1 - 0.05 * q), (0.105, 0.017, 0.06)[kind], (0.42, 0.10, 0.30)[kind], s + q * 6.28 / (6, 4, 5)[kind] + 0.3 * g.random(), g.random() * 6, (1.3, 0.3, 0.9)[kind], tone, 6)
        if kind == 1:  # seed heads
            e = np.array([x, h * 0.98, z])
            m.rod("foliage", (x, 0.07, z), e, 0.006, 5)
            m.lathe("clay", [(0, -0.02), (0.018, 0.0), (0.02, 0.10), (0.012, 0.15), (0, 0.16)], e, seg=8, color="#6E4A2C", crease=80)
        if kind == 2:
            for j in range(3):
                a = s + 2.1 * j
                e = np.array([x + 0.12 * math.cos(a), h * (0.55 + 0.1 * j), z + 0.12 * math.sin(a)])
                vine(m, "foliage", [(x, h * 0.2, z), (x + 0.09 * math.cos(a), h * (0.65 + 0.1 * j), z + 0.09 * math.sin(a)), e], 0.006, 5, exact=True)
                m.sphere("skin_fruit", 0.036, e - [0, 0.03, 0], 9, 6, 1.1, "#8E2F22")


@piece(far=300)
def rg_cradle(m):
    """Vehicle cradle, 4 x 6 m: two rows of low jaws with rubber tips, and a copper track set flush in the floor."""
    for s in (-1, 1):
        vine(m, SHELL, [(s * 2.3, 0.02, -2.75), (s * 2.32, 0.10, -1.4), (s * 2.32, 0.10, 1.4), (s * 2.3, 0.02, 2.75)], [0.10, 0.17, 0.17, 0.10], 16, BONE_DIM)
        for k in range(5):
            z = -2.2 + 1.1 * k
            vine(m, SHELL, [(s * 2.36, -0.05, z), (s * 2.38, 0.35, z), (s * 2.15, 0.60, z), (s * 1.94, 0.62, z)], [0.21, 0.15, 0.11, 0.085], 16, BONE)
            m.lathe("rubber", [(0.09, -0.02), (0.115, 0), (0.115, 0.06), (0.09, 0.085), (0, 0.09)], (s * 1.96, 0.62, z), align_y((-s, 0.05, 0)), 24, crease=60)
        m.box("steel_satin", (0.35, 0.02, 6.4), (s * 1.1, 0.002, 0), bevel=0.004, color=COPPER)
        for x in (-0.19, 0.19):
            m.box("steel_dark", (0.02, 0.024, 6.4), (s * 1.1 + x, 0.004, 0), bevel=0.003, color=0.6)
        m.collide((0.62, 0.72, 5.4), (s * 2.2, 0.34, 0))
    for z in (-3, 3):
        m.lathe("steel_satin", [(0.14, -0.01), (0.13, 0.016), (0.10, 0.022), (0.095, 0.012)], (0, 0, z), seg=26, color=COPPER)
        m.lathe("lamp_amber", [(0.096, 0.012), (0.05, 0.022), (0, 0.024)], (0, 0, z), seg=22, crease=80)


@piece()
def rg_lamp(m):
    """Yard lamp, 5 m, hanging its light from a hook."""
    p = smooth_path([(0, -0.2, 0), (0.05, 2.5, -0.1), (0, 4.5, 0.2), (0, 4.9, 1.0), (0, 4.5, 1.4)], 9)
    vine(m, SHELL, p, np.linspace(0.17, 0.05, len(p)), 18, BONE, exact=True)
    m.lathe(SHELL, [(0.40, -0.04), (0.34, 0.03), (0.22, 0.12), (0.165, 0.3)], seg=30, color=BONE_DIM, crease=80)
    m.lathe(SHELL, [(0.35, -0.35), (0.365, -0.34), (0.35, -0.25), (0.29, -0.08), (0.16, 0.05), (0.06, 0.10), (0, 0.10)], p[-1], seg=36, color=BONE, crease=80)
    m.lathe(SHELL, [(0.27, -0.08), (0.35, -0.35)], p[-1], seg=36, color=BONE_DIM)
    m.lathe("lamp_warm", [(0, -0.33), (0.2, -0.28), (0.30, -0.18)], p[-1], seg=30, crease=80)
    solid_along(m, p[::4], np.linspace(0.19, 0.08, len(p))[::4], 3.5)


@piece(far=45, tol=0.0025)
def rg_bedroll(m):
    """A made-up mattress on a groundsheet, with a lantern, a mug and a pack at the head."""
    puck(m, "leather", oval(2.25, 1.05, 8, n=48), [(0, 0.0), (0.004, 0.012)], color=0.6, bottom=False)
    bedding(m, 2.0, 0.84, -0.014, 3, "#5A5F4C", 0.14)
    c = np.array([-1.32, 0, 0.30])  # lantern
    m.lathe("steel_satin", [(0, 0), (0.06, 0), (0.065, 0.01), (0.065, 0.04), (0.045, 0.05)], c, seg=26, color="#6E7A70")
    m.lathe("lamp_warm", [(0.04, 0.05), (0.048, 0.08), (0.048, 0.13), (0.035, 0.155)], c, seg=22, crease=80)
    m.lathe("steel_satin", [(0.05, 0.15), (0.055, 0.155), (0.03, 0.185), (0.012, 0.19), (0, 0.19)], c, seg=26, color="#6E7A70")
    for k in range(4):
        a = k * math.pi / 2
        d = np.array([math.cos(a), 0, math.sin(a)])
        m.rod("steel_satin", c + d * 0.057 + [0, 0.04, 0], c + d * 0.052 + [0, 0.157, 0], 0.003, 7)
    vine(m, "steel_satin", [c + [-0.05, 0.155, 0], c + [-0.055, 0.23, 0], c + [0, 0.27, 0], c + [0.055, 0.23, 0], c + [0.05, 0.155, 0]], 0.003, 7)
    props.mug(m, (-1.28, 0, 0.08), 70, "#7E9A94")
    b = np.array([-1.34, 0, -0.24])  # pack
    props.cushion(m, b, 82, (0.42, 0.24, 0.26), "cloth", "#6E5A44", 0.03, 0.0, seed=4, pipe_color="#3A2E22")
    for s in (-0.1, 0.1):
        q = b + ry(82) @ np.array([s, 0, 0])
        d = ry(82) @ np.array([0, 0, 0.138])
        vine(m, "leather", [q - d + [0, 0.04, 0], q - d * 0.96 + [0, 0.22, 0], q + [0, 0.272, 0], q + d * 0.96 + [0, 0.22, 0], q + d + [0, 0.04, 0]], 0.009, 8)
