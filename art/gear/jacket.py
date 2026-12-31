"""The jackets that mentors earn, and where patches are sewn on: `python art/gear/jacket.py [body_m ...]`.

One bomber jacket for each of the four bodies, worn over the finished pressure suit. It starts from the same clean
cloth cage as the suit (art/character/suits.py), hangs in a short cloth simulation over that suit, and is then cut
along clean lines at hem, cuffs, neck and shoulders. Knitted bands close the cut edges. It takes its bone weights
from the suit beneath it, so the two bend alike.

Colours, zip, seams and badges are drawn by client/gear/jacket.gdshader, so one model serves every jacket. For it:
  UV   metres round and up the body, or round and along the sleeve    UV2  metres sideways and up from the front of the body
  COLOR r ambient shade, g 1 for the front half of the body and 0 for its back
Written to client/assets/gear/looks/jacket_<body>.glb with three discs for a patch on the left upper arm: on the
suit's plates, on the bare suit and on the jacket.

Needs what suits.py needs: run art/character/fetch_sources.sh and set TL_CHAR_SRC.
"""
import hashlib
import json
import os
import struct
import sys

import bpy                                       # first, because it brings mathutils
import numpy as np
from scipy.spatial import cKDTree

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "../.."))
sys.path.insert(0, f"{ROOT}/art/character")
import mh
import suits as S
from suits import bvh, laplacian, normals, seg_t, smooth, taubin, unit

OUT = f"{ROOT}/client/assets/gear/looks"
STANDS_OFF = .07
TRIANGLES = 15000                                # cloth; the bands come on top
HEM = .012                                       # the cut above the lower spine joint, where the band begins
CUFF = .80                                       # along the forearm
SEAM = .06                                       # the shoulder seam along the upper arm
PATCH = .034                                     # radius


def read(path, names):
    """Points, bone weights and triangles of some meshes of a finished model."""
    d = open(path, "rb").read()
    n = struct.unpack_from("<I", d, 12)[0]
    j, blob = json.loads(d[20:20 + n]), d[28 + n:]

    def get(i):
        a = j["accessors"][i]
        v = j["bufferViews"][a["bufferView"]]
        t = {5126: np.float32, 5123: np.uint16, 5125: np.uint32, 5121: np.uint8}[a["componentType"]]
        c = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}[a["type"]]
        return np.frombuffer(blob, t, a["count"] * c, v.get("byteOffset", 0) + a.get("byteOffset", 0)).reshape(-1, c)

    P, W, T, at = [], [], [], 0
    for x in j["nodes"]:
        if x.get("name") not in names:
            continue
        for p in j["meshes"][x["mesh"]]["primitives"]:
            pos, jo, we = (get(p["attributes"][k]).astype(float) for k in ("POSITION", "JOINTS_0", "WEIGHTS_0"))
            w = np.zeros((len(pos), len(S.JN)))
            np.add.at(w, (np.arange(len(pos))[:, None], jo.astype(int)), we)
            P.append(pos), W.append(w), T.append(get(p["indices"]).reshape(-1, 3).astype(int) + at)
            at += len(pos)
    return np.concatenate(P), np.concatenate(W), np.concatenate(T)


class Under:
    """The suit that the jacket lies on."""

    def __init__(self, P, W, T):
        self.P, self.W, self.T = P, W, T
        self.tree, self.near = bvh(P, T), cKDTree(P)

    def weights(self, p, k=16):
        d, i = self.near.query(p, k=k)
        w = 1 / (d + .010) ** 2
        return (self.W[i] * (w / w.sum(1, keepdims=True))[..., None]).sum(1)

    def outside(self, p, gap):
        """Moves points that are closer than `gap` to the suit, or inside it, out."""
        p = p.copy()
        for i in range(len(p)):
            hit, n, _, d = self.tree.find_nearest(p[i].tolist())
            hit, n = np.array(hit), np.array(n)
            side = (p[i] - hit) @ n
            if side < gap and d < .06:
                p[i] += n * (gap - side)
        return p


def arm_t(P, J, a, b, s):
    return np.where(P[:, 0] * (-1 if s == "l" else 1) > .12, seg_t(P, J[a + s], J[b + s]), -9.)


def fields(b):
    """Functions of points and their bone weights that are above 0 on the jacket's side of each cut."""
    limb = [S.JI[n + s] for n in ("upperarm", "lowerarm", "hand") for s in ("_l", "_r")]
    J, k, ring = b.joints, S.scale(b), S.neck_ring(b)

    def forearm(P):
        return np.stack([arm_t(P, J, "lowerarm_", "hand_", s) for s in "lr"]).max(0)

    def upper(P):
        return np.stack([arm_t(P, J, "upperarm_", "lowerarm_", s) for s in "lr"]).max(0)

    def seam(P, W):
        # Over the shoulder a straight seam, and under the arm where the cloth stops moving with it.
        return np.minimum(upper(P) - SEAM, (W[:, limb].sum(1) - .5) * .3)

    def is_arm(P, W):
        return seam(P, W) > 0

    def neck(P, W=None):
        rel = (P - ring["c"]) @ ring["R"]
        # Round the ring at the shoulders, and just beneath it where the chest is nearer than that.
        return np.maximum(np.hypot(rel[:, 0], rel[:, 2]) - ring["r"] - .030 * k, -.052 * k - rel[:, 1])

    def hem(P, W):
        return np.where(is_arm(P, W), 1., P[:, 1] - J["spine_01"][1] - HEM * k)

    def cuff(P, W=None):
        return (CUFF - forearm(P)) * .3
    return dict(hem=hem, cuff=cuff, neck=neck, seam=seam, forearm=forearm, upper=upper, arms=lambda W: W[:, limb].sum(1), is_arm=is_arm)


def cage(cl, b, f):
    """Before it hangs: roomy at the chest and back, close at the bands."""
    J, k = b.joints, S.scale(b)
    P = cl.cage(b)
    W = b.weights[cl.src]
    keep = (f["hem"](P[cl.Q0].mean(1), W[cl.Q0].mean(1)) > -.05) & (f["forearm"](P[cl.Q0].mean(1)) < .93)
    Q, src = S.compact(cl.Q0[keep])
    P, W = P[src], W[src]
    L = laplacian(Q, len(P))
    P = taubin(P, L, 3)
    N = normals(P, Q)
    N = unit(N + .7 * (L @ N))
    arm = smooth(f["upper"](P), -.1, .25)
    y = P[:, 1] - J["spine_01"][1] - HEM * k
    off = .022 - .006 * arm
    off += .012 * np.exp(-((y - .065 * k) / .045) ** 2) * (1 - arm)            # blouses over the band
    off -= .016 * smooth(-y, -.030, .010) * (1 - arm)
    off -= .013 * smooth(f["forearm"](P), .55, .82) * arm
    off += .006 * np.exp(-((f["forearm"](P) - .52) / .14) ** 2) * arm
    for _ in range(3):
        W = .5 * W + .5 * (L @ W)
    return Q, P + N * off[:, None] * k, W


def hang(Q, P, W, under, b, f, frames=45):
    """Cloth simulation over the suit."""
    kept = f"{S.CACHE}/jacket_{hashlib.md5(P.tobytes() + open(__file__).read().split('def hang(')[1].split('def cut(')[0].encode()).hexdigest()[:12]}.npy"
    if os.path.exists(kept):
        return np.load(kept)
    os.makedirs(S.CACHE, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    B = lambda p: np.stack([p[:, 0], -p[:, 2], p[:, 1]], 1)

    def obj(name, p, faces):
        m = bpy.data.meshes.new(name)
        m.from_pydata(B(p).tolist(), [], faces.tolist())
        o = bpy.data.objects.new(name, m)
        bpy.context.collection.objects.link(o)
        return o

    col = obj("suit", under.P, under.T)
    col.modifiers.new("c", "COLLISION")
    col.collision.thickness_outer = .004
    col.collision.cloth_friction = 10
    o = obj("jacket", P, Q)
    J, k = b.joints, S.scale(b)
    arm = f["is_arm"](P, W)
    fore, up = f["forearm"](P), f["upper"](P)
    pin = np.maximum(1 - smooth(f["hem"](P, W), .004, .022), smooth(fore, CUFF - .05, CUFF - .01))
    pin = np.maximum(pin, 1 - smooth(f["neck"](P), .0, .03))
    y = P[:, 1] - J["spine_01"][1] - HEM * k
    grow = np.full(len(P), .22)
    grow = np.maximum(grow, .55 * np.exp(-((y - .07) / .05) ** 2) * ~arm)
    grow = np.maximum(grow, np.exp(-((up - 1.) / .22) ** 2) * (fore < .15))
    grow = np.maximum(grow, np.exp(-((fore - .05) / .28) ** 2) * (fore > 0))
    grow = np.maximum(grow, .95 * np.exp(-((fore - .66) / .10) ** 2))
    grow = np.maximum(grow, .55 * np.exp(-((up - .2) / .18) ** 2))
    front = ~arm & (P[:, 2] < J["spine_01"][2])
    pin = np.maximum(pin, .08 * np.exp(-(P[:, 0] / .02) ** 2) * front)          # the zip is stiff
    for name, w in (("pin", pin), ("grow", grow)):
        g = o.vertex_groups.new(name=name)
        for i in np.where(w > .01)[0]:
            g.add([int(i)], float(w[i]), "REPLACE")
    c = o.modifiers.new("cloth", "CLOTH")
    s = c.settings
    s.quality = 5
    s.mass = .45
    s.tension_stiffness, s.compression_stiffness, s.shear_stiffness, s.bending_stiffness = 24, 14, 8, 6
    s.tension_damping = s.compression_damping = 12
    s.air_damping = 3
    s.vertex_group_mass = "pin"
    s.pin_stiffness = 3
    s.shrink_min, s.shrink_max = 0, -.17
    s.vertex_group_shrink = "grow"
    s.use_pressure = True
    s.uniform_pressure_force = .5
    c.collision_settings.distance_min = .004
    c.collision_settings.collision_quality = 2
    c.point_cache.frame_end = frames
    for fr in range(1, frames + 1):
        bpy.context.scene.frame_set(fr)
    ev = o.evaluated_get(bpy.context.evaluated_depsgraph_get())
    q = np.empty(len(P) * 3, np.float32)
    ev.data.vertices.foreach_get("co", q)
    q = q.reshape(-1, 3)
    q = np.stack([q[:, 0], q[:, 2], -q[:, 1]], 1).astype(float)
    S.log("hung, mean move mm", round(1000 * np.linalg.norm(q - P, axis=1).mean(), 1))
    np.save(kept, q)
    return q


def cut(P, N, W, T, f, both=False):
    """Splits triangles along f = 0 and keeps where it is above, or both sides."""
    v = f(P, W)
    v = np.where(np.abs(v) < 1e-7, 1e-7, v)
    up = v[T] > 0
    n = up.sum(1)
    new, P, N, W = {}, list(P), list(N), list(W)

    def mid(a, c):
        key = (min(a, c), max(a, c))
        if key not in new:
            t = v[key[0]] / (v[key[0]] - v[key[1]])
            P.append(P[key[0]] + (P[key[1]] - P[key[0]]) * t)
            N.append(unit(N[key[0]] + (N[key[1]] - N[key[0]]) * t))
            W.append(W[key[0]] + (W[key[1]] - W[key[0]]) * t)
            new[key] = len(P) - 1
        return new[key]

    above, below = [T[n == 3]], [T[n == 0]]
    for t, u in zip(T[(n == 1) | (n == 2)], up[(n == 1) | (n == 2)]):
        lone = int(np.argmax(u if u.sum() == 1 else ~u))
        a, c, d = t[lone], t[(lone + 1) % 3], t[(lone + 2) % 3]
        x, z = mid(a, c), mid(a, d)
        one, two = [[a, x, z]], [[x, c, d], [x, d, z]]
        (above if u.sum() == 1 else below).append(np.array(one))
        (below if u.sum() == 1 else above).append(np.array(two))
    parts = above + (below if both else [])
    return np.array(P), np.array(N), np.array(W), np.concatenate(parts), set(new.values())


def drape(P, Q, L, tree, near, gap):
    """Lifts cloth in one place over something that stands out beneath it, and the cloth around it with it."""
    N = normals(P, Q)
    for _ in range(4):
        N = unit(N + (L @ N))
    push = np.zeros(len(P))
    for i in np.where(near)[0]:
        hit = tree.ray_cast((P[i] + N[i] * .09).tolist(), (-N[i]).tolist(), .10)
        if hit[0] is not None:
            push[i] = max(.09 - hit[3] + gap, 0)
    wide = push
    for _ in range(14):
        wide = np.maximum(push, L @ wide)
    return P + N * wide[:, None]


def open_armpits(P, N, W, T, b, lift=75, rounds=30):
    """Smooths the cloth under the arms as it lies with them raised, which is when anyone sees it, and puts it back."""
    J, k = b.joints, S.scale(b)
    near = np.zeros(len(P))
    A, move = np.zeros((len(P), 3, 3)), np.zeros((len(P), 3))
    still = np.ones(len(P))
    for s, sx in (("_l", -1), ("_r", 1)):
        joint = J["upperarm" + s]
        pit = joint + np.array([-.030 * sx, -.115, 0]) * k
        near = np.maximum(near, 1 - smooth(np.linalg.norm((P - pit) * [1, 1, .8], axis=1), .07 * k, .15 * k))
        R = S.rot([0, 0, 1], lift * sx)
        w = W[:, [S.JI[n + s] for n in ("upperarm", "lowerarm", "hand")]].sum(1)
        A += w[:, None, None] * R.T
        move += w[:, None] * (joint - joint @ R.T)
        still -= w
    L = laplacian(T, len(P))
    for _ in range(12):
        W = W + (.5 * near)[:, None] * (L @ W - W)
    A += still[:, None, None] * np.eye(3)
    up = np.einsum("ij,ijk->ik", P, A) + move
    q = up
    for _ in range(rounds):
        q = q + (.6 * near)[:, None] * (L @ q - q)
    n = normals(q, T)
    back = np.linalg.inv(A)
    P = np.where(near[:, None] > 0, np.einsum("ij,ijk->ik", q - move, back), P)
    n = unit(np.einsum("ij,ijk->ik", n, back))
    return P, unit(N * (1 - near)[:, None] + n * near[:, None]), W, near


def rim(T, on):
    """The points of `on` that lie on an open edge."""
    e = np.sort(np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]), 1)
    e, c = np.unique(e, axis=0, return_counts=True)
    return np.unique(e[(c == 1) & np.isin(e, list(on)).all(1)])


def band(edge, o, R, tree, tall, way, gap, bulge, rows=7, n=112, far=.24, even=2, tuck=0):
    """A knitted band from a cut edge. `R` has the axis as its second column, `way` is 1 up it or -1 down. `tuck` is how
    far it goes on beneath the cloth, so that the seam shows no hole when it is pulled."""
    rel = (edge - o) @ R
    a = np.arctan2(rel[:, 0], -rel[:, 2])
    i = np.argsort(a)
    th = np.linspace(-np.pi, np.pi, n + 1)
    r0, h0 = (np.interp(th, a[i], x[i], period=2 * np.pi) for x in (np.hypot(rel[:, 0], rel[:, 2]), rel[:, 1]))
    out = np.stack([np.sin(th), 0 * th, -np.cos(th)], 1)
    def soft(x, by):
        """Round the ring, so that a hose or a pouch beneath makes a gentle bulge."""
        w = np.exp(-.5 * (np.arange(-3 * by, 3 * by + 1) / by) ** 2)
        x = np.convolve(np.r_[x[-3 * by - 1:-1], x[:-1], x[:3 * by]], w / w.sum(), "valid")
        return np.append(x, x[0])
    rings, r, lie = [], r0, r0 - gap
    for s in np.linspace(0, 1, rows):
        h = h0 + way * tall * s
        at = np.stack([0 * th, h, 0 * th], 1)
        r = S.cast(tree, at @ R.T + o, out @ R.T, far=far)
        lie = np.where(np.isnan(r), lie, r)
        r = np.maximum.reduce([np.roll(lie[:-1], j) for j in range(-even, even + 1)])
        r = np.maximum(soft(np.append(r, r[0]), even), lie) + gap
        # From the edge of the cloth to the width that lies on the suit.
        want = r + bulge * np.sin(np.pi * min(s * 1.1 + .05, 1.))
        r = np.maximum(r0 + (want - r0) * smooth(s, 0, .45), r) if s else r0
        rings.append((r, h))
    r, h = rings[-1]
    rings += [(r - .004, h + way * .003), (r - .011, h + way * .001), (r - .012, h - way * .012)]     # rolled in
    if tuck:
        rows += 1
        rings.insert(0, (r0 - .002, h0 - way * tuck))
    P = np.concatenate([(out * r[:, None] + np.stack([0 * th, h, 0 * th], 1)) @ R.T + o for r, h in rings])
    m, w = len(rings), n + 1
    Q = np.array([[y * w + x, y * w + x + 1, (y + 1) * w + x + 1, (y + 1) * w + x] for y in range(m - 1) for x in range(n)])
    T = S.tris(Q)
    N = normals(P, T)
    for y in range(m):                             # the band is closed
        N[y * w] = N[y * w + n] = unit(N[y * w] + N[y * w + n])
    mid = np.concatenate([(out + [0, 0, 0]) @ R.T for _ in rings])
    if (N * mid)[:w * rows].sum() < 0:
        T, N = T[:, ::-1], -N
    size = float(np.mean(rings[rows // 2][0]))
    along = np.concatenate([np.full(w, min(max(y - bool(tuck), 0) / (rows - 1 - bool(tuck)), 1)) for y in range(m)])
    uv = np.stack([np.tile(th * size, m), along * tall], 1)
    return P, N, T, uv


def shade(P, N, tree, rays=20, far=.11):
    """How much of the sky each point sees."""
    g = np.random.default_rng(4).normal(size=(rays, 3))
    g = unit(g)
    out = np.ones(len(P))
    for i in range(len(P)):
        d = unit(g + N[i] * 1.02)
        o = P[i] + N[i] * .003
        out[i] = 1 - sum(1 for x in d if tree.ray_cast(o.tolist(), x.tolist(), far)[0] is not None) / rays
    return out


def patch(surface, b, ts=np.linspace(.30, .62, 9)):
    """A disc on the outside of the left upper arm, where the surface is flattest."""
    J, k = b.joints, S.scale(b)
    a, e = J["upperarm_l"], J["lowerarm_l"]
    along = unit(a - e)
    best = None
    for turn in np.radians([-20, -10, 0, 10, 20]):
        side = unit(np.cross(np.cross(along, [-1, 0, 0]), along))
        side = side * np.cos(turn) + np.cross(along, side) * np.sin(turn)
        side = side if side[0] < 0 else -side
        across = np.cross(along, side)
        for t in ts:
            c = a + (e - a) * t
            rho, ph = np.meshgrid(np.linspace(0, 1, 7), np.linspace(0, 2 * np.pi, 33)[:-1], indexing="ij")
            x, y = (rho * np.cos(ph)).ravel(), (rho * np.sin(ph)).ravel()
            o = c + (across * x[:, None] + along * y[:, None]) * PATCH * k
            d = S.cast(surface, o, side, far=.2)
            if np.isnan(d).any():
                continue
            A = np.stack([x * x, x, y, y * y, 1 + 0 * x], 1)
            rough = np.abs(d - A @ np.linalg.lstsq(A, d, rcond=None)[0]).max() + .0002 * abs(np.degrees(turn))
            if best is None or rough < best[0]:
                best = (rough, o, side, d, x, y, rho.ravel(), A)
    rough, o, side, d, x, y, rho, A = best
    # Stiff cloth: it follows the arm but bridges small folds, and nothing beneath comes through.
    flat = A @ np.linalg.lstsq(A, d, rcond=None)[0]
    d = flat + max((d - flat).max(), 0) * .85 + .0016
    P = o + side * d[:, None]
    edge = np.where(rho > .99)[0]
    skirt = P[edge] + (P[edge] - P[:32].mean(0)) * .015 - side * .006
    Q = [[r * 32 + i, r * 32 + (i + 1) % 32, (r + 1) * 32 + (i + 1) % 32, (r + 1) * 32 + i] for r in range(7) for i in range(32)]
    P = np.concatenate([P, skirt])
    T = S.tris(np.array(Q))
    T = T[(np.linalg.norm(np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]]), axis=1) > 1e-10)]
    N = normals(P, T)
    N[:32] = side
    if (N @ side).sum() < 0:
        T, N = T[:, ::-1], -N
    N[-32:] = N[-64:-32]
    N[:32] = side
    x, y = np.r_[x, x[edge]], np.r_[y, y[edge]]
    # Seen from outside, the person's back is to the right on their left arm.
    right = np.cross([0, 1, 0], side)
    flip = np.sign(np.cross(along, side) @ right)
    S.log("  patch lies within", round(rough * 1000, 1), "mm")
    return P, N, T, np.stack([.5 + .5 * x * flip, .5 - .5 * y], 1)


class Glb(mh.Glb):
    def mesh(self, name, prims):
        super().mesh(name, prims)
        for p, d in zip(self.j["meshes"][-1]["primitives"], prims):
            if "uv2" in d:
                p["attributes"]["TEXCOORD_1"] = self._acc(np.asarray(d["uv2"], np.float32), "VEC2", 34962)


def build(name, cl):
    b = S.shaped(name)
    J, k = b.joints, S.scale(b)
    path = f"{ROOT}/client/assets/character/suit_dray_{name}.glb"
    suit = Under(*read(path, ["suit_pressure"]))
    hard = Under(*read(path, ["suit_pressure", "ring_neck"]))
    wrist, collar = Under(*read(path, ["suit_pressure", "gloves"])), Under(*read(path, ["ring_neck"]))
    f = fields(b)
    Q, P, W = cage(cl, b, f)
    n, M = len(P), None
    for _ in range(2):
        Q, m = S.subdivide(Q, n)
        n, M = m.shape[0], m if M is None else m @ M
    P, W = M @ P, M @ W
    ring = S.neck_ring(b)
    high = ((hard.P - ring["c"]) @ ring["R"])[:, 1]
    alone = Under(hard.P, hard.W, hard.T[(high[hard.T].max(1) < -.012 * k) | (hard.T.max(1) < len(suit.P))])
    rel = (P - ring["c"]) @ ring["R"]
    # The skirt of the neck ring stands away from the shoulders, and the pouches on the belt from the hips.
    skirt = bvh(hard.P, alone.T[alone.T.min(1) >= len(suit.P)])
    trunk = bvh(suit.P, suit.T[f["arms"](suit.W)[suit.T].max(1) < .2])
    near = (np.hypot(rel[:, 0], rel[:, 2]) < .27 * k) & (rel[:, 1] > -.16 * k)
    hips = (np.abs(P[:, 1] - J["spine_01"][1] - .03 * k) < .10 * k) & (P[:, 2] < J["spine_01"][2]) & ~f["is_arm"](P, W)
    L = laplacian(Q, len(P))
    P = drape(drape(P, Q, L, skirt, near, .006), Q, L, trunk, hips, .006)
    twin = cKDTree(P * [-1, 1, 1]).query(P)[1]
    P = hang(Q, P, W, alone, b, f)
    P = (P + P[twin] * [-1, 1, 1]) / 2
    P = suit.outside(taubin(P, L, 8), .006)
    P = suit.outside(P + .5 * (L @ P - P), .005)
    P = drape(drape(P, Q, L, skirt, near, .005), Q, L, trunk, hips, .005)
    T, N = S.tris(Q), normals(P, Q)
    T = T[np.stack([f[x](P, W)[T].min(1) > -.02 for x in ("hem", "cuff", "neck")]).all(0)]
    T = S.simplify(T, P, N, .3, TRIANGLES, 0).astype(int)
    used, T = np.unique(T), np.searchsorted(np.unique(T), T)
    P, N, W = P[used], N[used], W[used]
    # Round the neck the jacket lies on that skirt, so there it moves with it.
    rel = (P - ring["c"]) @ ring["R"]
    s = (1 - smooth(np.hypot(rel[:, 0], rel[:, 2]), .185 * k, .25 * k)) * smooth(rel[:, 1], -.16 * k, -.10 * k)
    W = W * (1 - s[:, None]) + collar.weights(P, 40) * s[:, None]
    L = laplacian(T, len(P))
    for _ in range(5):
        W = W + (.5 * (L @ W - W)) * np.minimum(s * 2 + .1, 1)[:, None]
    P, N, W, _ = open_armpits(P, N, W, T, b)
    on = {}
    for x in ("hem", "cuff", "neck"):
        P, N, W, T, on[x] = cut(P, N, W, T, f[x])
    P, N, W, T, _ = cut(P, N, W, T, f["seam"], both=True)
    T = T[np.linalg.norm(np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]]), axis=1) > 1e-10]
    line = {x: rim(T, v) for x, v in on.items()}
    left = P[line["cuff"]][:, 0] < 0
    lines = [line["hem"], line["cuff"][left], line["cuff"][~left], line["neck"]]
    S.log(name, len(T), "triangles, edges of", [len(x) for x in lines])
    bands = []
    for line, kind in zip(lines, ("hem", "cuff", "cuff", "neck")):
        E = P[line]
        if kind == "hem":
            o, R = np.array([0, E[:, 1].mean(), E[:, 2].mean()]), np.eye(3)
            bands.append(band(E, o, R, suit.tree, .062 * k, -1, .007, .004, even=5))
        elif kind == "cuff":
            s = "l" if E[0, 0] < 0 else "r"
            axis = unit(J["hand_" + s] - J["lowerarm_" + s])
            z = unit(np.cross(np.cross(axis, [0, 0, 1.]), axis))
            R = np.stack([np.cross(axis, z), axis, z], 1)
            c = J["lowerarm_" + s] + axis * ((E - J["lowerarm_" + s]) @ axis).mean()
            bands.append(band(E, c, R, wrist.tree, .050 * k, 1, .005, .003, n=64, far=.11))
        else:
            bands.append(band(E, ring["c"], ring["R"], collar.tree, .034 * k, 1, .007, .005, even=3, tuck=.022 * k))

    # Cloth caught on a resting forearm looks right until the arm goes up.
    body = np.unique(T)
    body = body[(f["arms"](W)[body] < .02) & (P[body, 1] < J["spine_03"][1])]
    far = cKDTree(suit.P[f["arms"](suit.W) < .2]).query(P[body])[0].max()
    assert far < STANDS_OFF, f"{b}: the cloth stands {far:.3f} m off the waist"
    # What the shader needs to know of the cloth.
    corner, normal = P[T], N[T]
    arm = f["seam"](P, W)[T].mean(1) > 0
    prims, everything = {}, bvh(np.concatenate([P, hard.P]), np.concatenate([T, hard.T + len(P)]))
    flat = corner.reshape(-1, 3)
    z0 = J["spine_01"][2] - .01
    ang = np.arctan2(flat[:, 0], -(flat[:, 2] - z0)).reshape(-1, 3)
    body = np.stack([ang * .17, corner[..., 1] - J["spine_01"][1]], -1)
    sleeve = np.zeros_like(body)
    for s, sx in (("l", -1), ("r", 1)):
        a, e, h = (J[x + s] for x in ("upperarm_", "lowerarm_", "hand_"))
        t1, t2 = seg_t(flat, a, e), seg_t(flat, e, h)
        low = t2 > 0
        axis = np.where(low[:, None], unit(h - e), unit(e - a))
        c = np.where(low[:, None], e + (h - e) * t2[:, None], a + (e - a) * t1[:, None])
        out = unit(np.cross(np.cross(axis, [sx, 0, 0]), axis))
        fwd = np.cross(axis, out) * -sx
        d = flat - c
        g = np.arctan2((d * fwd).sum(1), (d * out).sum(1)).reshape(-1, 3)
        long = np.where(low, np.linalg.norm(e - a) + t2 * np.linalg.norm(h - e), t1 * np.linalg.norm(e - a)).reshape(-1, 3)
        mine = corner.mean(1)[:, 0] * sx > 0
        sleeve[mine] = np.stack([g * .065, long], -1)[mine]
    for x, turn in ((body, 2 * np.pi * .17), (sleeve, 2 * np.pi * .065)):
        torn = np.ptp(x[..., 0], axis=1) > turn / 2
        x[..., 0] += np.where(torn[:, None] & (x[..., 0] < 0), turn, 0)
    ao = shade(P, N, everything)
    ao = .5 * ao + .5 * (laplacian(T, len(P)) @ ao)
    # The arm is what shades an armpit, and it moves away.
    ao = np.maximum(ao, .62)
    for part, on, uv in (("body", ~arm, body), ("sleeve", arm, sleeve)):
        full = np.concatenate([corner[on], normal[on], uv[on], ao[T[on]][..., None], W[T[on]]], -1).reshape(-1, 9 + W.shape[1])
        u, inv = np.unique(np.round(full, 6), axis=0, return_inverse=True)
        prims[part] = dict(pos=u[:, :3], normal=unit(u[:, 3:6]), uv=u[:, 6:8], ao=u[:, 8], weights=u[:, 9:], tris=inv.reshape(-1, 3))
    at, B = 0, []
    for line, (p, m, t, uv) in zip(lines, bands):
        # Sewn to the cloth at one edge. At the other, hem and cuffs move with the suit, and the collar with the metal ring.
        d, i = cKDTree(P[line]).query(p, k=4)
        w = 1 / (d + .003)
        held = (W[line[i]] * (w / w.sum(1, keepdims=True))[..., None]).sum(1)
        s = smooth(uv[:, 1:] / uv[:, 1].max(), .1, 1.)
        if line is lines[3]:
            rel = (p - ring["c"]) @ ring["R"]
            on_ring = unit(rel * [1, 0, 1]) * ring["r"] @ ring["R"].T + ring["c"]
            B.append((p, m, t + at, uv, held * (1 - s) + collar.weights(on_ring) * s))
        else:
            B.append((p, m, t + at, uv, held * (1 - s) + suit.weights(p) * s))
        at += len(p)
    p, m, t, uv, w = (np.concatenate(x) for x in zip(*B))
    prims["rib"] = dict(pos=p, normal=m, uv=uv, weights=w, ao=.35 + .65 * shade(p, m, everything), tris=t)
    g = Glb(J)
    out = []
    for part, d in prims.items():
        p = d["pos"]
        front = (p[:, 2] < z0).astype(float) if part != "sleeve" else (p[:, 0] < 0).astype(float)
        out.append(dict(pos=p, normal=d["normal"], uv=d["uv"], uv2=np.stack([p[:, 0], p[:, 1] - J["spine_01"][1]], 1), weights=d["weights"],
                        color=np.stack([d["ao"], front, 0 * front, 1 + 0 * front], 1), tris=d["tris"], material=g.material(f"jacket_{part}")))
    g.mesh("jacket", out)
    jp, jt = np.concatenate([d["pos"] for d in out]), []
    at = 0
    for d in out:
        jt.append(d["tris"] + at)
        at += len(d["pos"])
    sewn = g.material("patch")
    layers = {"patch_plates": Under(*read(path, ["suit_pressure", "plates"])), "patch_suit": suit,
              "patch_jacket": Under(jp, np.concatenate([d["weights"] for d in out]), np.concatenate(jt))}
    for layer, u in layers.items():
        p, m, t, uv = patch(u.tree, b)
        g.mesh(layer, [dict(pos=p, normal=m, uv=uv, weights=u.weights(p, 6), tris=t, material=sewn)])
    os.makedirs(OUT, exist_ok=True)
    g.save(f"{OUT}/jacket_{name}.glb")
    S.log(name, "written,", sum(len(d["tris"]) for d in out), "triangles")


def write_fit():
    """Where the jacket begins and ends on each body, for the game to leave out the suit beneath."""
    rows = []
    for name in S.BODIES:
        b = S.shaped(name)
        k, ring = S.scale(b), S.neck_ring(b)
        c, up = ring["c"], ring["R"][:, 1]
        rows.append(f'\t"{name}": [{b.joints["spine_01"][1] + HEM * k:.4f}, Vector3({c[0]:.4f}, {c[1]:.4f}, {c[2]:.4f}), '
                    f'Vector3({up[0]:.4f}, {up[1]:.4f}, {up[2]:.4f}), {ring["r"] + .030 * k:.4f}],')
    text = f"""## Where the jacket's cloth begins and ends on each of the game's people. Made by art/gear/jacket.py; do not edit.
class_name JacketFit

## How far along the forearm the cuff's band begins.
const CUFF := {CUFF}
## The hem's height, the middle of the neck ring, the way that faces, and how far from it the collar's band begins.
const PEOPLE := {{
{chr(10).join(rows)}
}}
"""
    with open(f"{ROOT}/client/gear/jacket_fit.gd", "w", newline="\n") as f:
        f.write(text)


if __name__ == "__main__":
    if sys.argv[1:] == ["fit"]:
        write_fit()
        sys.exit()
    cloth = S.Cloth()
    for who in sys.argv[1:] or S.BODIES:
        build(who, cloth)
    write_fit()
