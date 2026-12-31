"""Builds the starter Dray & Sons pressure suit for every body: `python art/character/suits.py`.

How it works, in order:
  1. A clean cloth cage (MakeHuman's CC0 "tights" helper) is offset from the body and subdivided.
  2. The cloth is grown a few percent and simulated on body_m so real folds bunch at the joints. The
     folds are stored in each vertex's own frame and replayed on the other bodies.
  3. Gloves follow the hand mesh; boots, plates, rings, pack and helmet are parametric, sized by
     casting rays at the suit surface of each body. Everything has the same topology and UVs on every
     body, so one texture set serves all.
     Straps and the belt are fitted first and press the cloth flat beneath them (press_band); plates then do the
     same (under_plate). So they rest on the cloth on every body and in every pose, whatever its folds do.
  4. Dense meshes are baked to a shared atlas, then cut down (meshoptimizer keeps a subset of vertices).

The left side (-X) is modelled and mirrored. Axes are the game axes of mh.py.
Needs numpy, scipy, pillow, bpy, meshoptimizer. TL_SUIT_FAST=1 skips the simulation cache rebuild.
"""
import hashlib, json, os, sys, time, urllib.request
import numpy as np
import scipy.sparse as sp
from scipy.spatial import cKDTree

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import mh
from body import shaped, PEOPLE

OUT = os.path.abspath(f"{HERE}/../../client/assets/character")
CACHE = os.environ.get("TL_SUIT_CACHE", "/tmp/suit_cache")
BODIES = list(PEOPLE)
JN = mh.joint_order()
JI = {n: i for i, n in enumerate(JN)}
MIRROR = np.array([JI[n[:-2] + "_r" if n.endswith("_l") else n[:-2] + "_l" if n.endswith("_r") else n] for n in JN])
T0 = time.time()
FILES = dict(model="suit_dray", picture="suit", sharp=True, normal="jpg")      # what the files are called; clothes.py makes others
TINT = None                                          # colour of the cloth, for clothes that come in many


def log(*a):
    print(f"[{time.time() - T0:6.1f}s]", *a, flush=True)


def smooth(x, a, b):
    t = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


def one_bone(n, name):
    w = np.zeros((n, len(JN)))
    w[:, JI[name]] = 1
    return w


# ------------------------------------------------------------------ mesh helpers

def normals(P, F):
    """Area-weighted vertex normals for tris or quads."""
    if F.shape[1] == 4:
        fn = np.cross(P[F[:, 2]] - P[F[:, 0]], P[F[:, 3]] - P[F[:, 1]])
    else:
        fn = np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]])
    n = np.zeros_like(P)
    for k in range(F.shape[1]):
        np.add.at(n, F[:, k], fn)
    return unit(n)


def tris(Q):
    return np.concatenate([Q[:, [0, 1, 2]], Q[:, [0, 2, 3]]])


def edges_of(Q):
    k = Q.shape[1]
    e = np.stack([Q, np.roll(Q, -1, 1)], -1).reshape(-1, 2)
    u, inv, cnt = np.unique(np.sort(e, 1), axis=0, return_inverse=True, return_counts=True)
    return u, inv.reshape(-1, k), cnt


def subdivide(Q, n, linear=False):
    """One Catmull-Clark (or plain midpoint) step on quads: (new quads, sparse matrix new<-old)."""
    E, fe, cnt = edges_of(Q)
    m, k = len(E), len(Q)
    F = sp.csr_matrix((np.full(k * 4, .25), (np.repeat(np.arange(k), 4), Q.reshape(-1))), (k, n))
    mid = sp.csr_matrix((np.full(m * 2, .5), (np.repeat(np.arange(m), 2), E.reshape(-1))), (m, n))
    if linear:
        V, Em = sp.identity(n, format="csr"), mid
    else:
        inner = cnt == 2
        ef = sp.csr_matrix((np.full(k * 4, .5), (fe.reshape(-1), np.repeat(np.arange(k), 4))), (m, k)) @ F
        Em = sp.diags(np.where(inner, .5, 1.)) @ mid + sp.diags(np.where(inner, .5, 0.)) @ ef
        bnd = np.zeros(n, bool)
        bnd[E[~inner]] = True
        val = np.bincount(E.reshape(-1), minlength=n).astype(float)
        val[val == 0] = 1
        vf = sp.csr_matrix((np.ones(k * 4), (Q.reshape(-1), np.repeat(np.arange(k), 4))), (n, k)) @ F
        ve = sp.csr_matrix((np.ones(m * 2), (E.reshape(-1), np.repeat(np.arange(m), 2))), (n, m)) @ mid
        i = np.where(bnd, 0, 1.)
        V = sp.diags(i / val ** 2) @ vf + sp.diags(2 * i / val ** 2) @ ve + sp.diags(i * (val - 3) / val)
        be = E[~inner]
        adj = sp.csr_matrix((np.full(len(be) * 2, .125), (np.r_[be[:, 0], be[:, 1]], np.r_[be[:, 1], be[:, 0]])), (n, n))
        V = V + adj + sp.diags(np.where(bnd, .75, 0.))
    M = sp.vstack([V, Em, F]).tocsr()
    fc = np.arange(k) + n + m
    out = np.stack([np.stack([Q[:, c], n + fe[:, c], fc, n + fe[:, c - 1]], -1) for c in range(4)], 1).reshape(-1, 4)
    return out, M


def laplacian(Q, n):
    E, _, _ = edges_of(Q)
    A = sp.csr_matrix((np.ones(len(E) * 2), (np.r_[E[:, 0], E[:, 1]], np.r_[E[:, 1], E[:, 0]])), (n, n))
    d = np.maximum(np.asarray(A.sum(1)).ravel(), 1)
    return sp.diags(1 / d) @ A


def taubin(P, L, it, lam=.5, mu=-.53, keep=None):
    for _ in range(it):
        for s in (lam, mu):
            d = L @ P - P
            P = P + s * (d if keep is None else d * keep[:, None])
    return P


def compact(Q):
    """Renumber so only used vertices remain: (faces, old indices)."""
    u, inv = np.unique(Q, return_inverse=True)
    return inv.reshape(Q.shape), u


def bvh(P, F):
    from mathutils.bvhtree import BVHTree
    return BVHTree.FromPolygons(P.tolist(), F.tolist())


def cast(tree, o, d, far=2.0, outer=True):
    """Distance along unit rays to the last (outer) or first hit, nan when missed."""
    o, d = np.broadcast_arrays(np.asarray(o, float), np.asarray(d, float))
    out = np.full(len(o), np.nan)
    for i in range(len(o)):
        if outer:
            h = tree.ray_cast((o[i] + d[i] * far).tolist(), (-d[i]).tolist(), far)
            if h[0] is not None:
                out[i] = far - h[3]
        else:
            h = tree.ray_cast(o[i].tolist(), d[i].tolist(), far)
            if h[0] is not None:
                out[i] = h[3]
    return out


# ------------------------------------------------------------------ cloth

class Cloth:
    """The pressure layer's cage and subdivision matrices; shared by all bodies."""

    def __init__(self):
        _, _, faces, groups = mh.load_base()
        b = shaped("body_m")
        tight = np.array([[i for i, _ in f] for f, g in zip(faces, groups) if g == "helper-tights"])
        c = b.verts[tight].mean(1)
        ring = neck_ring(b)
        # inside the boots and inside the neck ring there is no cloth
        keep = c[:, 1] > b.joints["foot_l"][1] + .045
        rel = (c - ring["c"]) @ ring["R"]
        keep &= ~((np.hypot(rel[:, 0], rel[:, 2]) < ring["r"] - .02) & (rel[:, 1] > -.012))
        keep &= np.maximum(*(np.where((c[:, 0] * sx > .2) & (c[:, 1] > b.joints["thigh_l"][1] - .05), seg_t(c, b.joints["lowerarm_" + sd], b.joints["hand_" + sd]), 0) for sd, sx in (("l", -1), ("r", 1)))) < .93
        self.Q0, self.src = compact(tight[keep])
        self.levels = []
        Q, n, M = self.Q0, len(self.src), None
        for _ in range(3):
            Q, m = subdivide(Q, n)
            n = m.shape[0]
            M = m if M is None else m @ M
            self.levels.append((Q, m, M))
        P = b.verts[self.src]
        d, self.mirror0 = cKDTree(P * [-1, 1, 1]).query(P)
        assert d.max() < .004, d.max()

    def cage(self, b):
        """Offset cage: loose in the legs and arms, closer at the cuffs."""
        P = b.verts[self.src]
        L = laplacian(self.Q0, len(P))
        P = taubin(P, L, 4)
        N = normals(P, self.Q0)
        N = unit(N + .5 * (L @ N))
        J, k = b.joints, scale(b)
        off = np.full(len(P), .016)
        arm = np.abs(P[:, 0]) > .24 * k
        leg = (P[:, 1] < J["thigh_l"][1] - .08) & ~arm
        off[leg] = .026
        off[arm] = .019
        off -= .013 * smooth(P[:, 1], .34 * k, .16 * k) * leg
        # flatten the female chest and the groin: this is a stiff loose garment
        t = np.stack([seg_t(P, J["lowerarm_" + s], J["hand_" + s]) for s in "lr"]).max(0)
        off -= .013 * smooth(t, .5, .85) * arm
        P = P + N * off[:, None] * k
        for _ in range(2):
            P = P + .4 * (L @ P - P) * (~arm)[:, None]
        return (P + P[self.mirror0] * [-1, 1, 1]) / 2


def scale(b):
    return b.joints["neck_01"][1] / shaped("body_m").joints["neck_01"][1]


def seg_t(P, a, b):
    d = b - a
    return (P - a) @ d / (d @ d)


def rot(axis, deg):
    a = np.radians(deg)
    x, y, z = unit(np.asarray(axis, float))
    K = np.array([[0, -z, y], [z, 0, -x], [-y, x, 0]])
    return np.eye(3) + np.sin(a) * K + (1 - np.cos(a)) * K @ K


def head_box(b):
    """Skull, face and ears above the jaw."""
    v = b.verts[:13380]
    return v[(v[:, 1] > b.joints["head"][1] - .005) & (np.abs(v[:, 0]) < .13)]


def neck_ring(b):
    """Centre, tilt and inner radius of the neck ring."""
    k = scale(b)
    n = b.joints["neck_01"]
    c = np.array([0, n[1] - .024 * k, n[2] - .020 * k])
    return dict(c=c, R=rot([1, 0, 0], -15), r=.136 * (.7 + .3 * k), k=k)


def worn_ring(b, name):
    """The neck ring as worn. With a ponytail it sits a little further back, so the hair drops inside it."""
    g = neck_ring(b)
    return dict(g, c=g["c"] + g["R"] @ [0, 0, .008 if name == "body_f" else -.001])


def sim(cl, b, frames=46):
    """Cloth simulation of the grown suit on body_m. Returns displaced level-2 positions."""
    import bpy
    Q, _, M = cl.levels[1]
    cage = cl.cage(b)
    P = M @ cage
    key = hashlib.md5(P.tobytes() + open(__file__).read().split("def sim(")[1].split("\n# ---")[0].encode()).hexdigest()[:12]
    f = f"{CACHE}/sim_{key}.npy"
    if os.path.exists(f):
        return P, np.load(f)
    log("cloth simulation", len(P), "verts")
    os.makedirs(CACHE, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    B = lambda p: np.stack([p[:, 0], -p[:, 2], p[:, 1]], 1)
    inner = b.verts[cl.src]
    L = laplacian(cl.Q0, len(inner))
    inner = M @ (taubin(inner, L, 4) + normals(inner, cl.Q0) * .002)

    def obj(name, p):
        m = bpy.data.meshes.new(name)
        m.from_pydata(B(p).tolist(), [], Q.tolist())
        o = bpy.data.objects.new(name, m)
        bpy.context.collection.objects.link(o)
        return o

    col = obj("body", inner)
    col.modifiers.new("c", "COLLISION")
    col.collision.thickness_outer = .003
    col.collision.cloth_friction = 12
    o = obj("suit", P)
    J = b.joints
    # where it is pinned and where it has extra cloth
    pin, grow = np.zeros(len(P)), np.where(P[:, 1] > J["spine_03"][1] + .03, .15, .4)
    ring = neck_ring(b)
    rel = (P - ring["c"]) @ ring["R"]
    pin = np.maximum(pin, 1 - smooth(np.hypot(rel[:, 0], rel[:, 2]) + 9 * (rel[:, 1] < -.05), ring["r"] + .01, ring["r"] + .05))
    for s in "lr":
        t = seg_t(P, J["lowerarm_" + s], J["hand_" + s])
        side = P[:, 0] * (-1 if s == "l" else 1) > .2
        pin = np.maximum(pin, smooth(t, .80, .88) * side)
        for a, m, e, wa, wb in (("upperarm_", "lowerarm_", "hand_", .30, .42), ("thigh_", "calf_", "foot_", .20, .32)):
            leg = a == "thigh_"
            on = side if not leg else (P[:, 1] < J["thigh_l"][1]) & (P[:, 0] * (-1 if s == "l" else 1) > 0) & ~(np.abs(P[:, 0]) > .33)
            t1, t2 = seg_t(P, J[a + s], J[m + s]), seg_t(P, J[m + s], J[e + s])
            g = np.maximum(np.exp(-((t1 - 1) / wa) ** 2) * (t2 < .2), np.exp(-(t2 / wb) ** 2) * (t2 > 0))
            grow = np.maximum(grow, g * on)
            if leg:
                grow = np.maximum(grow, smooth(t2, .45, .68) * on)
                grow = np.maximum(grow, np.exp(-((t1 - .05) / .16) ** 2) * on * .9)
    pin = np.maximum(pin, 1 - smooth(P[:, 1], J["foot_l"][1] + .055, J["foot_l"][1] + .085))
    waist = np.exp(-((P[:, 1] - (J["spine_01"][1] + .10)) / .07) ** 2) * (np.abs(P[:, 0]) < .24)
    grow = np.maximum(grow, waist)
    belt = np.exp(-((P[:, 1] - (J["spine_01"][1] + .035)) / .014) ** 2) * (np.abs(P[:, 0]) < .24)
    pin = np.maximum(pin, .8 * belt)
    for name, w in (("pin", pin), ("grow", grow)):
        g = o.vertex_groups.new(name=name)
        for i in range(len(P)):
            if w[i] > .01:
                g.add([i], float(w[i]), "REPLACE")
    c = o.modifiers.new("cloth", "CLOTH")
    s = c.settings
    s.quality = 6
    s.mass = .35
    s.tension_stiffness = 20
    s.compression_stiffness = 11
    s.shear_stiffness = 5
    s.bending_stiffness = 7
    s.tension_damping = s.compression_damping = 12
    s.air_damping = 4
    s.vertex_group_mass = "pin"
    s.pin_stiffness = 3
    s.shrink_min, s.shrink_max = -.03, -.34
    s.vertex_group_shrink = "grow"
    s.use_pressure = True
    s.uniform_pressure_force = .6
    c.collision_settings.distance_min = .003
    c.collision_settings.collision_quality = 3
    c.collision_settings.use_self_collision = True
    c.collision_settings.self_distance_min = .003
    c.point_cache.frame_end = frames
    sc = bpy.context.scene
    for fr in range(1, frames + 1):
        sc.frame_set(fr)
    ev = o.evaluated_get(bpy.context.evaluated_depsgraph_get())
    q = np.empty(len(P) * 3, np.float32)
    ev.data.vertices.foreach_get("co", q)
    q = q.reshape(-1, 3)
    q = np.stack([q[:, 0], q[:, 2], -q[:, 1]], 1).astype(float)
    log("simulated, mean move mm", 1000 * np.linalg.norm(q - P, axis=1).mean())
    np.save(f, q)
    return P, q


# ------------------------------------------------------------------ parts

class Part:
    """A dense piece. uv is in canonical metres per chart; `f` carries paint features (x, y, edge)."""

    def __init__(self, name, mesh, P, Q, uv, W, side="l", chart=None, f=None, paint="plate", N=None, res=1.0, **info):
        self.name, self.mesh, self.side, self.paint, self.res, self.info = name, mesh, side, paint, res, info
        T = tris(Q) if Q.shape[1] == 4 else Q
        a = np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]])
        self.T = T[np.linalg.norm(a, axis=1) > 1e-11]
        self.P, self.uv, self.W = P, np.asarray(uv, float), W
        self.out = None             # per vertex: which way a strap lifts off the cloth in the lower levels
        self.chart = np.zeros(len(P), int) if chart is None else chart
        self.f = np.zeros((len(P), 3)) if f is None else np.asarray(f, float)
        if N is None:
            _, i, inv = np.unique(np.round(P * 5e4).astype(np.int64), axis=0, return_index=True, return_inverse=True)
            N = normals(P[i], inv.reshape(-1)[self.T])[inv.reshape(-1)]
        self.N = N


def face_out(P, Q, ref):
    """Wind the faces so they look away from `ref` (a point or per-vertex points)."""
    n = np.cross(P[Q[:, 2]] - P[Q[:, 0]], P[Q[:, -1]] - P[Q[:, 1]] if Q.shape[1] == 4 else P[Q[:, 2]] - P[Q[:, 1]])
    if Q.shape[1] == 3:
        n = np.cross(P[Q[:, 1]] - P[Q[:, 0]], P[Q[:, 2]] - P[Q[:, 0]])
    r = np.asarray(ref) if np.ndim(ref) == 1 else np.asarray(ref)[Q[:, 0]]
    return Q[:, ::-1] if ((P[Q].mean(1) - r) * n).sum() < 0 else Q


def grid_quads(r, c):
    i = np.arange(r * c).reshape(r, c)
    return np.stack([i[:-1, :-1], i[:-1, 1:], i[1:, 1:], i[1:, :-1]], -1).reshape(-1, 4)


def frame(o, end, front):
    """Limb frame: origin, unit axis, length, reference direction and the third axis."""
    L = np.linalg.norm(end - o)
    a = (end - o) / L
    d0 = np.asarray(front, float)
    d0 = unit(d0 - a * (d0 @ a))
    return dict(o=np.asarray(o, float), a=a, L=L, d0=d0, d1=np.cross(a, d0))


def polar(fr, th, t, r):
    th, t, r = np.broadcast_arrays(th, t, r)
    d = np.cos(th)[..., None] * fr["d0"] + np.sin(th)[..., None] * fr["d1"]
    return fr["o"] + fr["a"] * (t * fr["L"])[..., None] + d * r[..., None], d


def fit(tree, fr, th, t, deg=(3, 2), clear=.004, pct=97, far=.45):
    """Smooth radius function r(theta, t) hugging the surface from outside."""
    A, B = np.meshgrid(np.linspace(*th, 27), np.linspace(*t, 15), indexing="ij")
    A, B = A.ravel(), B.ravel()
    p, d = polar(fr, A, B, np.zeros(len(A)))
    r = cast(tree, p, d, far)
    ok = ~np.isnan(r)
    A, B, r = A[ok], B[ok], r[ok]
    bm, bs = np.mean(t), (t[1] - t[0]) / 2
    X = lambda a, b: np.stack([a ** i * ((b - bm) / bs) ** j for i in range(deg[0] + 1) for j in range(deg[1] + 1)], -1)
    w = np.ones(len(r))
    for _ in range(4):
        c = np.linalg.lstsq(X(A, B) * w[:, None], r * w, rcond=None)[0]
        res = r - X(A, B) @ c
        w = np.where(res > 0, 2., 1.)
    lift = np.percentile(r - X(A, B) @ c, pct) + clear
    return lambda a, b: X(np.asarray(a, float), np.asarray(b, float)) @ c + lift


def round_poly(pts, rad, n=88):
    """Closed polygon with rounded corners, resampled to n even points."""
    pts = np.asarray(pts, float)
    rad = np.broadcast_to(rad, len(pts))
    out = []
    for i, p in enumerate(pts):
        a, b = pts[i - 1] - p, pts[(i + 1) % len(pts)] - p
        la, lb = np.linalg.norm(a), np.linalg.norm(b)
        k = min(rad[i], la * .48, lb * .48)
        s = np.linspace(0, 1, 14)[:, None]
        q0, q1 = p + a / la * k, p + b / lb * k
        out.append((1 - s) ** 2 * q0 + 2 * s * (1 - s) * p + s * s * q1)
    q = np.concatenate(out)
    q = np.vstack([q, q[:1]])
    l = np.r_[0, np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))]
    s = np.linspace(0, l[-1], n, endpoint=False)
    return np.stack([np.interp(s, l, q[:, 0]), np.interp(s, l, q[:, 1])], 1)


def shell(name, mesh, surf, outline, th, W, side="l", crown=.0, R=.0035, center=None, paint="plate", ref=None, lip=-.007, **info):
    """A bevelled plate over surf(x, y, h) -> points; outline is in canonical metres."""
    o = np.asarray(outline)
    c = o.mean(0) if center is None else np.asarray(center, float)
    n = len(o)
    rho = np.linalg.norm(o - c, axis=1)
    def dist(p):
        a, b = o, np.roll(o, -1, 0)
        d = b - a
        t = np.clip(((p[:, None] - a) * d).sum(-1) / (d * d).sum(-1), 0, 1)
        return np.linalg.norm(p[:, None] - a - t[..., None] * d, axis=-1).min(1)

    def polar_s(p):
        q = p - c
        a0 = np.arctan2(o[:, 1] - c[1], o[:, 0] - c[0])
        i = np.argsort(a0)
        return np.linalg.norm(q, axis=1) / np.interp(np.arctan2(q[:, 1], q[:, 0]), a0[i], rho[i], period=2 * np.pi)

    top = lambda e, s: th - R * (1 - np.sqrt(np.maximum(1 - (1 - np.minimum(e, R) / R) ** 2, 0))) + crown * (1 - s ** 2)
    rows = []       # (points, edge distance, height, uv)
    for e in (.013, .0075, *(R * (1 - np.sin(np.linspace(0, 1, 6) * np.pi / 2)))):
        p = c + (o - c) * (1 - e / rho)[:, None]
        rows.append((p, np.full(n, e), top(np.full(n, e), 1 - e / rho), p))
    for d, k, h in ((th * .5 - lip * .5, 0, None), (th - lip, 0, lip), (th - lip + .008, .008, lip)):
        d = max(d, R + .0002)
        rows.append((c + (o - c) * (1 - k / rho)[:, None], np.full(n, -d), np.full(n, th - d if h is None else h), c + (o - c) * (1 + d / rho)[:, None]))
    xy, E, H, uv = [np.concatenate(a) for a in zip(*rows)]
    m = len(rows)
    g = np.arange(m * n).reshape(m, n)
    G = np.concatenate([g, g[:, :1]], 1)
    Q = np.stack([G[:-1, :-1], G[:-1, 1:], G[1:, 1:], G[1:, :-1]], -1).reshape(-1, 4)
    from scipy.spatial import Delaunay
    st = np.ptp(o, 0).max() / 13
    gx, gy = np.meshgrid(np.arange(-14, 15), np.arange(-16, 17))
    inn = c + np.stack([(gx + .5 * (gy % 2)) * st, gy * st * .866], -1).reshape(-1, 2)
    inn = inn[(polar_s(inn) < .97)]
    inn = inn[dist(inn) > .013 + st * .45]
    pts = np.concatenate([rows[0][0], inn])
    D = Delaunay(pts).simplices
    cc = pts[D].mean(1)
    D = D[polar_s(cc) * (np.linalg.norm(cc - c, axis=1) > 0) < 1 - .0128 / rho.max()]
    cr = lambda u, v: u[..., 0] * v[..., 1] - u[..., 1] * v[..., 0]
    area = cr(pts[D[:, 1]] - pts[D[:, 0]], pts[D[:, 2]] - pts[D[:, 0]])
    D = np.where((area < 0)[:, None], D[:, ::-1], D)[np.abs(area) > 1e-9]
    base = len(xy)
    ei = dist(inn)
    xy, E, uv = np.concatenate([xy, inn]), np.concatenate([E, ei]), np.concatenate([uv, inn])
    H = np.concatenate([H, top(ei, polar_s(inn))])
    E[:2 * n] = dist(xy[:2 * n])
    D = np.where(D < n, D, D - n + base)
    P = surf(xy[:, 0], xy[:, 1], H).reshape(-1, 3)
    # rings run with the outline; give both sets one winding, then face it outward
    a, b, d_ = xy[Q[0, 0]], xy[Q[0, 1]], xy[Q[0, 2]]
    if cr(b - a, d_ - a) < 0:
        Q = Q[:, ::-1]
    T = np.concatenate([D, tris(Q)])
    ref = P.mean(0) if ref is None else np.asarray(ref)
    nn = np.cross(P[D[:, 1]] - P[D[:, 0]], P[D[:, 2]] - P[D[:, 0]])
    if (nn * (P[D].mean(1) - ref)).sum() < 0:
        T = T[:, ::-1]
    f = np.concatenate([xy, E[:, None]], 1)
    return Part(name, mesh, P, T, uv, W(P) if callable(W) else one_bone(len(P), W), side, f=f, paint=paint, outline=o, **info)


def limb_plate(name, mesh, tree, fr, frc, rbar, t0, outline, th, bone, side="l", th0=0.0, deg=(3, 2), clear=.004, pct=97, over=(), **kw):
    """Plate on a limb. Outline x is arc length at radius rbar, y runs along the axis from t0 (canonical metres)."""
    o = np.asarray(outline)
    a = o[:, 0] / rbar + th0
    b = t0 + o[:, 1] / frc["L"]
    r = fit(tree, fr, (a.min(), a.max()), (b.min(), b.max()), deg, clear, pct)
    if over:                    # stand clear of the straps that pass beneath
        A, B = [q.ravel() for q in np.meshgrid(np.linspace(a.min(), a.max(), 30), np.linspace(-.5, .5, 5))]
        up = 0.
        for q in over:
            t = q["X"](A, B * q["wd"])/ fr["L"]
            m = signed(o, np.c_[(A - th0) * rbar, (t - t0) * frc["L"]]) > 0
            if m.any():
                up = max(up, np.percentile((q["R"](A, B * q["wd"]) + .0038 - r(A, t))[m], 96))
        base = r
        r = lambda a, b: base(a, b) + up
    surf = lambda x, y, h: polar(fr, x / rbar + th0, t0 + y / frc["L"], r(x / rbar + th0, t0 + y / frc["L"]) + h)[0]
    mid = fr["o"] + fr["a"] * fr["L"] * b.mean()
    pt = shell(name, mesh, surf, o, th, bone, side, ref=mid, **kw)
    pt.surf = surf
    pt.plate = (fr, lambda q, x: r(q, x / fr["L"]), lambda q, x: (((q - th0 + np.pi) % (2 * np.pi) - np.pi) * rbar, (x / fr["L"] - t0) * frc["L"]), o)
    return pt


def lathe(name, mesh, fr, prof, W, side="l", n=48, rfun=None, paint="metal", closed_prof=False, uv_r=None, **info):
    """Profile (radius, height) spun about a frame; rfun(theta) adds to the radius."""
    prof = np.asarray(prof, float)
    th = np.linspace(-np.pi, np.pi, n + 1)
    th[-1] = np.pi
    add = np.zeros(n + 1) if rfun is None else rfun(th)
    add[-1] = add[0]
    A, r = np.meshgrid(th, prof[:, 0])
    h = np.broadcast_to(prof[:, 1:2], A.shape)
    P, _ = polar(fr, A, h / fr["L"], r + np.where(r > 1e-6, add[None], 0))
    P[:, -1] = P[:, 0]
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(prof, axis=0), axis=1))]
    rb = prof[:, 0].max() if uv_r is None else uv_r
    uv = np.stack([A * rb, np.broadcast_to(s[:, None], A.shape)], -1).reshape(-1, 2)
    if info.pop("disc", False):         # lay a cap out flat so circles stay round when the mesh is cut down
        uv = np.stack([np.cos(A), np.sin(A)], -1).reshape(-1, 2) * np.repeat(s[-1] - s, n + 1)[:, None]
    Q = grid_quads(*A.shape)
    P = P.reshape(-1, 3)
    # outward = to the left of the profile direction
    f = np.stack([A * rb, h, np.broadcast_to(s[:, None], A.shape)], -1).reshape(-1, 3)
    # faces look outward where the profile is widest (inward for bores)
    nn = normals(P, Q).reshape(A.shape + (3,))
    j = np.argsort(-prof[:, 0])[:max(2, len(prof) // 3)]
    out = sum((nn[i] * (np.cos(th)[:, None] * fr["d0"] + np.sin(th)[:, None] * fr["d1"])).sum() for i in j)
    if (out < 0) != bool(info.pop("bore", False)):
        Q = Q[:, ::-1]
    return Part(name, mesh, P, Q, uv, W(P) if callable(W) else one_bone(len(P), W), side, f=f, paint=paint, **info)


def tube(name, mesh, path, r, W, side="l", n=14, paint="hose", **info):
    path = np.asarray(path, float)
    t = unit(np.gradient(path, axis=0))
    u = unit(np.cross(t[0], [.3, .5, .8]))
    U = []
    for k in t:
        u = unit(u - k * (u @ k))
        U.append(u)
    U = np.array(U)
    V = np.cross(t, U)
    th = np.linspace(0, 2 * np.pi, n + 1)
    r = np.broadcast_to(r, len(path))
    P = path[:, None] + r[:, None, None] * (np.cos(th)[None, :, None] * U[:, None] + np.sin(th)[None, :, None] * V[:, None])
    P[:, -1] = P[:, 0]
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))]
    A, S = np.meshgrid(th * r.max(), s)
    uv = np.stack([A, S], -1).reshape(-1, 2)
    P = P.reshape(-1, 3)
    Q = face_out(P, grid_quads(len(path), n + 1), np.repeat(path, n + 1, 0))
    return Part(name, mesh, P, Q, uv, W(P) if callable(W) else one_bone(len(P), W), side, f=np.c_[uv, uv[:, 1]], paint=paint, **info)


def ribbon(name, mesh, path, nrm, width, th, W, side="l", closed=False, paint="web", **info):
    """A webbing strap along `path` lying on normals `nrm`."""
    path, nrm = np.asarray(path, float), unit(np.asarray(nrm, float))
    if closed:
        path, nrm = np.vstack([path, path[:1]]), np.vstack([nrm, nrm[:1]])
        ext = np.vstack([path[-2:-1], path, path[1:2]])
        t = unit(ext[2:] - ext[:-2])
    else:
        t = unit(np.gradient(path, axis=0))
    b = unit(np.cross(nrm, t))
    w = width / 2
    cs = np.array([(-w, -.002), (-w, th * .6), (-w + .0012, th), (-w * .4, th), (w * .4, th), (w - .0012, th), (w, th * .6), (w, -.002)])
    P = path[:, None] + cs[None, :, :1] * b[:, None] + cs[None, :, 1:] * nrm[:, None]
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))]
    x = np.r_[0, np.cumsum(np.linalg.norm(np.diff(cs, axis=0), axis=1))]
    uv = np.stack(np.broadcast_arrays(x[None], s[:, None]), -1).reshape(-1, 2)
    f = np.stack(np.broadcast_arrays(cs[None, :, 0], s[:, None], w - np.abs(cs[None, :, 0])), -1).reshape(-1, 3)
    P = P.reshape(-1, 3)
    Q = face_out(P, grid_quads(len(path), len(cs)), np.repeat(path - nrm * .05, len(cs), 0))
    return Part(name, mesh, P, Q, uv, W(P) if callable(W) else one_bone(len(P), W), side, f=f, paint=paint, length=s[-1], width=width, **info)


def rbox(name, mesh, o, M, size, r, W, side="c", paint="box", skip=(), n=9, res=1.0, **info):
    """Rounded box centred at o; M columns are its x (right), y (up), z axes; size full extents."""
    h = np.asarray(size, float) / 2
    P, Q, UV, C, F = [], [], [], [], []
    base = 0
    for ax in range(3):
        for sg in (-1, 1):
            name_f = "xyz"[ax] + "-+"[sg > 0]
            if name_f in skip:
                continue
            i, j = [(1, 2), (0, 2), (0, 1)][ax]
            if ax == 0:
                i, j = 2, 1
            gi, gj = [np.unique(np.r_[-h[q] + r * (1 - np.cos(np.linspace(0, np.pi / 2, 5))) , np.linspace(-h[q] + r, h[q] - r, n)[1:-1], h[q] - r * (1 - np.cos(np.linspace(0, np.pi / 2, 5)))]) for q in (i, j)]
            I, Jj = np.meshgrid(gi, gj)
            p = np.zeros(I.shape + (3,))
            p[..., i], p[..., j], p[..., ax] = I, Jj, sg * h[ax]
            core = np.clip(p, -h + r, h - r)
            q = core + unit(p - core) * r
            # the four edge strips continue onto the bevel, so each face owns half of it
            P.append(q.reshape(-1, 3))
            UV.append(np.stack([I, Jj], -1).reshape(-1, 2))
            e = np.minimum(h[i] - np.abs(I), h[j] - np.abs(Jj))
            F.append(np.stack([I, Jj, e], -1).reshape(-1, 3))
            C.append(np.full(I.size, ax * 2 + (sg > 0)))
            g = grid_quads(*I.shape)
            Q.append(face_out(P[-1], g, np.zeros(3)) + base)
            base += I.size
    P = np.concatenate(P) @ np.asarray(M).T + np.asarray(o)
    if np.linalg.det(M) < 0:
        Q = [x[:, ::-1] for x in Q]
    return Part(name, mesh, P, np.concatenate(Q), np.concatenate(UV), W(P) if callable(W) else one_bone(len(P), W), side,
                chart=np.concatenate(C), f=np.concatenate(F), paint=paint, res=res, size=tuple(size), **info)


def spline(pts, n):
    from scipy.interpolate import CubicSpline
    pts = np.asarray(pts, float)
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1) ** .5)]
    return CubicSpline(s, pts)(np.linspace(0, s[-1], n))


def flatten(P, Q0, lab, keep):
    """Unwraps labelled pattern pieces with Blender; per-corner uv in metres, upright."""
    import bpy
    bpy.ops.wm.read_factory_settings(use_empty=True)
    m = bpy.data.meshes.new("u")
    keep = lab < 10
    qs = Q0[keep]
    m.from_pydata(P.tolist(), [], qs.tolist())
    o = bpy.data.objects.new("u", m)
    bpy.context.collection.objects.link(o)
    bpy.context.view_layer.objects.active = o
    o.select_set(True)
    m.uv_layers.new(name="uv")
    E, fe, _ = edges_of(qs)
    lk = lab[keep]
    lo, hi = np.full(len(E), 99), np.full(len(E), -1)
    np.minimum.at(lo, fe.ravel(), np.repeat(lk, 4)); np.maximum.at(hi, fe.ravel(), np.repeat(lk, 4))
    cut = {tuple(e) for e in E[lo != hi]}
    for e in m.edges:
        e.use_seam = tuple(sorted(e.vertices)) in cut
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.unwrap(method="ANGLE_BASED", margin=.01)
    bpy.ops.object.mode_set(mode="OBJECT")
    uv = np.empty(len(m.loops) * 2, np.float32)
    m.uv_layers[0].data.foreach_get("uv", uv)
    uv = uv.reshape(-1, 4, 2).astype(float)
    full = np.zeros((len(Q0), 4, 2))
    full[keep] = uv
    # real-world scale and upright orientation per piece
    for l in np.unique(lk):
        q, u = Q0[lab == l], full[lab == l]
        cr = lambda a, b: a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]
        A2 = np.abs(cr(u[:, 2] - u[:, 0], u[:, 3] - u[:, 1])).sum()
        A3 = np.linalg.norm(np.cross(P[q[:, 2]] - P[q[:, 0]], P[q[:, 3]] - P[q[:, 1]]), axis=1).sum()
        u = u * np.sqrt(A3 / A2)
        y = P[q].reshape(-1, 3)[:, 1]
        f = u.reshape(-1, 2) - u.reshape(-1, 2).mean(0)
        g = f.T @ (y - y.mean())
        a = np.arctan2(g[0], g[1])
        R = np.array([[np.cos(a), -np.sin(a)], [np.sin(a), np.cos(a)]])
        full[lab == l] = (f @ R.T).reshape(-1, 4, 2)
    return full


# ------------------------------------------------------------------ the suit on one body

STRAPS = {      # which limb, bone, metres along it on body_m, width, where the buckle is (radians outboard of the front)
    "thigh_s1": ("thigh", "thigh_", .188, .032, 1.50), "thigh_s2": ("thigh", "thigh_", .272, .032, 1.36),
    "shin_s1": ("calf", "calf_", .128, .026, 1.42), "shin_s2": ("calf", "calf_", .205, .026, 1.42),
    "fore_s1": ("lower", "lowerarm_", .084, .022, 1.75), "fore_s2": ("lower", "lowerarm_", .168, .022, 1.75)}
BELT = .046
BOOT_BANDS = {"collar": (.250, .024), "upper": (.203, .024), "ankle": (.138, .025)}     # height and width on body_m


def signed(o, p):
    """Distance from points to a closed outline, positive inside."""
    a, b = np.asarray(o), np.roll(o, -1, 0)
    d = b - a
    t = np.clip(((p[:, None] - a) * d).sum(-1) / (d * d).sum(-1), 0, 1)
    dist = np.linalg.norm(p[:, None] - a - t[..., None] * d, axis=-1).min(1)
    x, y = p[:, :1], p[:, 1:]
    cross = ((a[:, 1] > y) != (b[:, 1] > y)) & (x < d[:, 0] * (y - a[:, 1]) / np.where(d[:, 1] == 0, 1e-12, d[:, 1]) + a[:, 0])
    return np.where(cross.sum(1) % 2 == 1, dist, -dist)


class Suit:
    """Everything worn by one body. `canon` is the Suit of body_m that fixes UVs and metric outlines."""

    fitted = False      # True: the cloth is pressed flat under straps and plates, so they lie on it everywhere

    def __init__(self, name, cl, folds, canon=None):
        self.fitted = True
        self.b, self.cl, self.name = shaped(name), cl, name
        self.canon = canon or self
        # the seat stretches evenly between the legs
        W, y = self.b.weights[cl.src], self.b.verts[cl.src]
        on = (smooth(-np.abs(y[:, 0]), -.12, -.05) * smooth(-np.abs(y[:, 1] - self.b.joints["thigh_l"][1] + .06), -.13, -.05))[:, None]
        L = laplacian(cl.Q0, len(W))
        for _ in range(16):
            W = W + on * (L @ W - W)
        w = self.b.weights.copy()
        w[cl.src] = W
        self.b = self.b._replace(weights=w)
        self.J, self.k = self.b.joints, scale(self.b)
        self.ring = worn_ring(self.b, name)
        self.parts = []
        self.cloth(folds)
        self.boots()
        self.gloves()
        self.wrist()
        self.neck()
        self.plates()
        self.pack()
        self.helmet()
        for p in self.parts:
            assert np.isfinite(p.P).all(), p.name

    def add(self, p):
        self.parts.append(p)
        return p

    def cloth_w(self, P):
        """Cloth weights around arbitrary points, for straps lying on the cloth."""
        d, i = self.cw.query(P, k=12)
        w = 1 / (d + .004) ** 2
        return (self.W2[i] * (w / w.sum(1, keepdims=True))[..., None]).sum(1)

    # ---- pressure layer
    def cloth(self, folds):
        cl, J = self.cl, self.J
        Q2, _, M2 = cl.levels[1]
        Q3, m3, _ = cl.levels[2]
        cage = cl.cage(self.b)
        B2 = M2 @ cage
        fr = self.frames(B2, Q2)
        if folds is None:
            _, q = sim(cl, self.b)
            d = q - B2
            L2 = laplacian(Q2, len(d))
            for _ in range(2):      # iron out pinched single-vertex creases
                d = d + .5 * (L2 @ d - d)
            # limbs become exactly symmetric; the torso keeps its own folds
            mir = cKDTree(B2).query(B2 * [-1, 1, 1])[1]
            W = M2 @ self.b.weights[cl.src]
            lim = [JI[n + s] for n in ("upperarm", "lowerarm", "hand", "thigh", "calf", "foot") for s in ("_l", "_r")]
            w = smooth(W[:, lim].sum(1), .02, .30)
            left = B2[:, 0] < 0
            dm = d[mir] * [-1, 1, 1]
            d = np.where(left[:, None], d, d * (1 - w[:, None]) + dm * w[:, None])
            mid = np.abs(B2[:, 0]) < 1e-6
            d[mid, 0] = 0
            self.folds = folds = np.einsum("nij,nj->ni", fr, d)
        if self.fitted:         # no folds pinched into the seat seam
            y = np.abs(B2[:, 1] - J["thigh_l"][1] + .06)
            calm = 1 - .9 * smooth(-np.abs(B2[:, 0]), -.075, -.02) * smooth(-y, -.15, -.07)
            folds = folds * calm[:, None]
        C2 = B2 + np.einsum("nij,ni->nj", fr, folds) * self.k
        # tuck the trousers into the boot shafts and the sleeves into the rings
        P0 = self.b.verts[cl.src]
        L = laplacian(cl.Q0, len(P0))
        tight = taubin(P0, L, 4)
        tight = M2 @ (tight + normals(tight, cl.Q0) * .006)
        top = self.boot_top = .262 * self.k
        s = 1 - smooth(B2[:, 1], top - .012, top + .035)
        for sd in "lr":
            t = seg_t(B2, J["lowerarm_" + sd], J["hand_" + sd])
            s = np.maximum(s, smooth(t, .80, .87) * (np.sign(B2[:, 0]) == (-1 if sd == "l" else 1)) * (np.abs(B2[:, 0]) > .2))
        C2 = C2 * (1 - s[:, None]) + tight * s[:, None]
        # high shoulders are pressed down under the neck ring, never through it
        g = self.ring
        rel = (C2 - g["c"]) @ g["R"]
        rho = np.hypot(rel[:, 0], rel[:, 2])
        lid = np.where(rho < g["r"] - .008, -.032, -.013) + .95 * np.maximum(rho - g["r"] - .014, 0)
        near = (rho < g["r"] + .09) & (rel[:, 1] > lid)
        rel[near, 1] = lid[near]
        C2 = rel @ g["R"].T + g["c"]
        W2 = M2 @ self.b.weights[cl.src]
        L2 = laplacian(Q2, len(W2))
        for _ in range(10):
            W2 = .5 * W2 + .5 * (L2 @ W2)
        # cloth under the chest plate stays with the ribs, so raised arms do not push it through
        zc, wc = J["neck_01"][2], .118 * self.k
        y0 = J["spine_03"][1]
        u = (1 - smooth(np.abs(B2[:, 0]), wc, wc + .055)) * smooth(B2[:, 1], y0 - .02, y0 + .05) * (1 - smooth(B2[:, 1], y0 + .29 * self.k, y0 + .36 * self.k)) * (1 - smooth(B2[:, 2], zc - .04, zc + .01))
        W2 = W2 * (1 - .92 * u[:, None]) + one_bone(len(W2), "spine_03") * .92 * u[:, None]
        self.C2, self.W2 = C2, W2 / W2.sum(1, keepdims=True)
        B3 = self.canon.B3 if self.canon is not self else m3 @ B2
        self.B3 = B3
        P = m3 @ C2
        if self.canon is self:
            W3 = m3 @ self.W2
            self.on_arm = W3[:, [JI[n + s] for n in ("upperarm", "lowerarm", "hand") for s in ("_l", "_r")]].sum(1) > .5 * W3.sum(1)
            self.bell = self.bellows(B3)
        P = P + normals(P, Q3) * (self.canon.bell * self.k)[:, None]
        W3 = m3 @ self.W2
        if self.fitted:
            self.Q3 = Q3
            if self.canon is self:      # which leg or side a point belongs to; folds may carry it over the middle
                left = np.repeat(self.left_half(cl.Q0, cage), 64)
                n = [np.bincount(Q3[m].ravel(), minlength=len(P)) > 0 for m in (left, ~left)]
                self.side = n[1].astype(int) - n[0]             # -1 left, 1 right, 0 on the middle line
            q = self.canon.side             # the trouser legs keep to their own side of the middle
            P[:, 0] = np.where(q < 0, np.minimum(P[:, 0], -.0015), np.where(q > 0, np.maximum(P[:, 0], .0015), 0))
            P, W3 = self.press_straps(P, W3 / W3.sum(1, keepdims=True))
        N = normals(P, Q3)
        if self.canon is self:
            self.cloth_uv(Q3)
        for sd, (F, vi, uv, ch) in self.canon.halves.items():
            info = dict(base=self.canon.B3[vi])
            f = np.c_[self.canon.bell[vi], self.canon.valley[vi], self.canon.pleated[vi]] if self.fitted else np.c_[self.canon.bell[vi], np.zeros((len(vi), 2))]
            p = Part("cloth_" + sd, "suit_pressure", P[vi], F, uv, W3[vi], "c", ch, f, "cloth", N[vi], **info)
            self.add(p)
        for sd, (F, vi, uv, ch, down) in self.canon.ankles.items():
            f = np.c_[self.canon.bell[vi], self.canon.valley[vi], self.canon.pleated[vi]]
            self.add(Part("cloth_ankle_" + sd, "ankles", self.in_boots(sd, P, N), F, uv, W3[vi], "c", ch, f, "cloth", N[vi], base=self.canon.B3[vi] - [0, 1, 0] * down[:, None]))
        self.P3, self.Q3 = P, Q3
        if self.fitted:
            self.recloth(P, W3)

    def recloth(self, P, W):
        """Takes over a changed cloth surface; everything made after this sits on it."""
        self.P3, self.W3 = P, W
        N = normals(P, self.Q3)
        for p in self.parts:
            if p.name in ("cloth_l", "cloth_r"):
                vi = self.canon.halves[p.name[-1]][1]
                p.P, p.N, p.W = P[vi], N[vi], W[vi]
            elif p.mesh == "ankles":
                vi = self.canon.ankles[p.name[-1]][1]
                p.P, p.N, p.W = self.in_boots(p.name[-1], P, N), N[vi], W[vi]
        self.C2, self.W2, self.N3 = P, W, N
        self.tree, self.cw = bvh(P, self.Q3), cKDTree(P)

    # ---- straps and the places where they pull the cloth in
    def press_band(self, P, W, fr, v, on, wd, order=6, dip=.0028, bone=None, grip=.9, ease=.0):
        """Smooths the surface round a limb where a strap sits. v: distance from the strap's middle on body_m,
        so the strap crosses the same cloth on every body. Returns the surface, weights, band and its mask."""
        def X(th, v, o):
            q = np.stack([np.ones_like(th)] + [g(j * th) for j in range(1, o + 1) for g in (np.cos, np.sin)], -1)
            return np.concatenate([q, q * (v / .02)[..., None]], -1)
        m = on & (np.abs(v) < wd / 2 + .014 + ease / 2)
        x, th = limb_xy(P, fr)
        rad = P - fr["o"] - x[:, None] * fr["a"]
        r = np.linalg.norm(rad, axis=1)
        w = np.ones(m.sum())
        for _ in range(3):
            A = X(th[m], v[m], order)
            reg = np.eye(A.shape[1]) * .3
            reg[0, 0] = 0
            c = np.linalg.solve((A * w[:, None]).T @ A + reg, (A * w[:, None]).T @ r[m])
            w = 1 / (1 + ((r[m] - A @ c) / .006) ** 2)
        ax = np.linalg.lstsq(X(th[m], v[m], 2), x[m], rcond=None)[0]
        band = dict(fr=fr, wd=wd, R=lambda t, u: X(t, u, order) @ c - dip, X=lambda t, u: X(t, u, 2) @ ax)
        g = on * (1 - smooth(np.abs(v), wd / 2 + .005 + ease / 2, wd / 2 + .019 + ease))
        i = np.where(g > 0)[0]
        P = P.copy()
        P[i] += (g[i] * (band["R"](th[i], np.clip(v[i], -wd / 2 - .012 - ease / 2, wd / 2 + .012 + ease / 2)) - r[i]) / r[i])[:, None] * rad[i]
        if bone:
            q = (grip * on * (1 - smooth(np.abs(v), wd / 2 + .005, wd / 2 + .045)))[:, None]
            W = W * (1 - q) + one_bone(len(W), bone) * q
        return P, W, band, g

    def press_straps(self, P, W):
        c, B = self.canon, self.B3
        self.band, self.under = {}, np.zeros(len(P))
        for name, (fk, bone, y0, wd, _) in STRAPS.items():
            for s, sx in (("r", 1), ("l", -1)):         # the left one is kept, and mirrored when written out
                fr, fc = ({**t.arm_frames(s), **t.leg_frames(s)}[fk] for t in (self, c))
                on = (c.side == sx) & (c.on_arm == (fk in ("upper", "lower")))
                P, W, self.band[name], g = self.press_band(P, W, fr, limb_xy(B, fc)[0] - y0, on, wd, bone=bone + s)
                self.under = np.maximum(self.under, g)
        J = self.J
        v = B[:, 1] - c.J["spine_01"][1] - .035
        m = ~c.on_arm & (np.abs(v) < .02)
        o = np.array([0, P[m, 1].mean(), (P[m, 2].min() + P[m, 2].max()) / 2])
        fr = frame(o, o + [0, 1, 0], [0, 0, -1])
        # the waist line of the cloth dips and climbs on some bodies; the belt follows it only a little
        x, th = limb_xy(P, fr)
        q = lambda t: np.stack([np.ones_like(t), np.cos(t), np.cos(2 * t)], -1)
        line = np.linalg.lstsq(q(th[m]), x[m] - v[m], rcond=None)[0] * [1, .5, .5]
        v = x - q(th) @ line
        even = W[~c.on_arm & (np.abs(v) < BELT / 2)].mean(0)            # the belt bends as one hoop
        q = (.85 * ~c.on_arm * (1 - smooth(np.abs(v), BELT / 2 + .004, .085)))[:, None]
        W = W * (1 - q) + even * q
        P, W, self.band["belt"], g = self.press_band(P, W, fr, v, ~c.on_arm, BELT, 8, .0048, ease=.040)
        self.under = np.maximum(self.under, g)
        return P, W

    def strap(self, name, mesh, band, W=None, side="l", a=(-np.pi, np.pi), n=72, lift=0., paint="web", **info):
        """Webbing round a pressed band; its edges reach into the cloth, so it never shows a gap."""
        fr, w = band["fr"], band["wd"] / 2
        cs = np.array([(-w, -.004), (-w, .0015), (-w + .0009, .0026), (-w * .45, .0030), (w * .45, .0030), (w - .0009, .0026), (w, .0015), (w, -.004)])
        cs[:, 1] += np.where(cs[:, 1] > 0, lift, lift * .8)
        A = np.linspace(*a, n + 1)
        T, V = np.meshgrid(A, cs[:, 0], indexing="ij")
        H = np.broadcast_to(cs[:, 1], T.shape).copy()
        whole = a[1] - a[0] > 6.28
        if not whole:
            H[[0, -1]] = -.001
            T = T.copy(); T[0], T[-1] = T[1] - .004, T[-2] + .004
        P, d = polar(fr, T, band["X"](T, V) / fr["L"], band["R"](T, V) + H)
        if whole:
            P[-1] = P[0]
        s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P[:, 3], axis=0), axis=1))]
        x = np.r_[0, np.cumsum(np.linalg.norm(np.diff(cs, axis=0), axis=1))]
        S = np.broadcast_to(s[:, None], T.shape)
        uv = np.stack([np.broadcast_to(x, T.shape), S], -1).reshape(-1, 2)
        f = np.stack([V, S, w - np.abs(V)], -1).reshape(-1, 3)
        q = grid_quads(*T.shape)
        P, d = P.reshape(-1, 3), d.reshape(-1, 3)
        nn = np.cross(P[q[:, 2]] - P[q[:, 0]], P[q[:, 3]] - P[q[:, 1]])
        q = q[:, ::-1] if (nn * d[q[:, 0]]).sum() < 0 else q
        p = self.add(Part(name, mesh, P, q, uv, (W or self.cloth_w)(P), side, f=f, paint=paint, length=s[-1], width=2 * w, **info))
        p.out = d
        return p

    def on_band(self, band, a, h, v=0.):
        """Point, normal and strap-crossing direction at angle a on a band."""
        at = lambda t, u: polar(band["fr"], np.array([t]), band["X"](np.array([t]), np.array([u])) / band["fr"]["L"], band["R"](np.array([t]), np.array([u])))[0][0]
        across, along = unit(at(a, v + .004) - at(a, v - .004)), unit(at(a + .02, v) - at(a - .02, v))
        n = unit(np.cross(across, along))
        p = at(a, v)
        n = n if n @ (p - band["fr"]["o"] - band["fr"]["a"] * ((p - band["fr"]["o"]) @ band["fr"]["a"])) > 0 else -n
        return p + n * h, n, across

    def strap_set(self, name, mesh, band, a, way, W=None, side="l"):
        """A strap with its buckle at angle a and the loose end stitched down after it."""
        W = W or self.cloth_w
        self.strap(name, mesh, band, W, side)
        R = float(np.mean(band["R"](np.linspace(-3, 3, 20), np.zeros(20))))
        e = sorted((a + way * .012 / R, a + way * .075 / R))
        self.strap(name + "_end", mesh, band, W, side, a=tuple(e), n=8, lift=.0024)
        rigid = lambda p: np.tile(W(p.mean(0)[None])[0], (len(p), 1))
        wd = band["wd"]
        for nm, size, h, sh in (("_b", (.024, wd + .009, .0062), .0040, 0.), ("_bar", (.0055, wd + .001, .0050), .0072, .0)):
            o, n, y = self.on_band(band, a, h)
            p = self.buckle(name + nm, mesh, o, n, y, size, rigid, side)
            p.out = np.tile(n, (len(p.P), 1))

    def under_plate(self, p, bone, hold=.85):
        """Lets the cloth meet the underside of a plate and move with it."""
        fr, rad, xy, o = p.plate
        side = -1 if p.side == "l" else 0
        P, W = self.P3.copy(), self.W3.copy()
        for m in ((1, -1) if side else (1,)):
            M = P * [m, 1, 1]
            x, th = limb_xy(M, fr)
            u, v = xy(th, x)
            cand = np.where((u > o[:, 0].min() - .04) & (u < o[:, 0].max() + .04) & (v > o[:, 1].min() - .04) & (v < o[:, 1].max() + .04) & ((self.canon.side == -m) | (side == 0)))[0]
            q = np.c_[u, v][cand]
            sd = signed(o, q)
            d = M[cand] - fr["o"] - x[cand, None] * fr["a"]
            r = np.linalg.norm(d, axis=1)
            gap = rad(th[cand], x[cand]) - .0010 - r
            g = smooth(sd, -.026, .002) * (1 - smooth(np.abs(gap), .018, .034)) * (1 - self.under[cand])
            P[cand] += ((g * gap / r)[:, None] * d) * [m, 1, 1]
            h = (hold * smooth(sd, -.035, .0) * (1 - smooth(np.abs(gap), .02, .04)))[:, None]
            b = bone if m > 0 or not side else bone[:-1] + "r"
            W[cand] = W[cand] * (1 - h) + one_bone(len(cand), b) * h
        self.recloth(P, W)

    @staticmethod
    def frames(P, Q):
        n = normals(P, Q)
        nb = np.zeros(len(P), int)
        for c in range(4):
            nb[Q[:, c]] = Q[:, (c + 1) % 4]
        t = P[nb] - P
        t = unit(t - n * (t * n).sum(1, keepdims=True))
        return np.stack([n, t, np.cross(n, t)], 1)

    def bellows(self, B):
        """Convoluted rings on the outside of elbows, all round the upper arm, and over the knees."""
        J, h = self.J, np.zeros(len(B))
        self.pleated, self.valley = np.zeros(len(B)), np.zeros(len(B))

        def rows(a, y, pitch, deep):
            nonlocal h
            a = np.asarray(a, float)
            up = ridge(y, pitch)
            h = h + a * (up - .25) * deep
            self.pleated = np.maximum(self.pleated, a)
            self.valley = np.maximum(self.valley, a * (1 - up))
        for s, sx in (("l", -1), ("r", 1)):
            on = B[:, 0] * sx > 0
            fr = self.leg_frames(s)
            x, th = limb_xy(B, fr["thigh"])
            y = x - fr["thigh"]["L"]
            rows(smooth(-np.abs(y), -.084, -.076) * smooth(np.cos(th), -.18, .12) * on * (B[:, 1] < J["thigh_l"][1] - .1) * (np.abs(B[:, 0]) < .33), y, .0235, .0095)
            fr = self.arm_frames(s)
            arm = (B[:, 0] * sx > .15) & self.on_arm
            x, th = limb_xy(B, fr["upper"])
            y = x - fr["upper"]["L"]
            rows(smooth(-np.abs(y + .004), -.068, -.060) * smooth(np.cos(th), -.18, .12) * arm, y, .021, .0080)
            rows(smooth(-np.abs(x - .125), -.036, -.029) * arm * (np.abs(B[:, 0]) > .2), x - .125, .0195, .0062)
        return h

    def arm_frames(self, s):
        J, sx = self.J, -1 if s == "l" else 1
        u, l, h = J["upperarm_" + s], J["lowerarm_" + s], J["hand_" + s]
        elbow = unit(l - u) - unit(h - l)      # points out of the bend
        return dict(upper=frame(u, l, elbow), lower=frame(l, h, np.array([sx * .9, .75, .1])))

    def leg_frames(self, s):
        J, sx = self.J, -1 if s == "l" else 1
        t, c, f = J["thigh_" + s], J["calf_" + s], J["foot_" + s]
        return dict(thigh=frame(t, c, [sx * .12, 0, -1]), calf=frame(c, f, [sx * .12, 0, -1]))

    def cloth_uv(self, Q3):
        """Pattern pieces (front/back of each limb and of the torso), flattened by Blender, cut in halves."""
        cl, b = self.cl, self.b
        Q0, P = cl.Q0, cl.cage(b)
        is_left = self.left_half(Q0, P)
        W = b.weights[cl.src][Q0].mean(1)
        c, N = P[Q0].mean(1), normals(P, Q0)[Q0].mean(1)
        J = b.joints                                            # torso front / back
        lab = (c[:, 2] > np.interp(c[:, 1], [J["thigh_l"][1], J["upperarm_l"][1]], [J["thigh_l"][2], J["upperarm_l"][2]])).astype(int)
        arm = sum(W[:, JI[n + s]] for n in ("upperarm", "lowerarm", "hand") for s in ("_l", "_r")) > .5
        leg = sum(W[:, JI[n + s]] for n in ("thigh", "calf", "foot") for s in ("_l", "_r")) > .5
        for mask, fk, base in ((arm, "a", 2), (leg, "l", 4)):
            for s, sx in (("l", -1), ("r", 1)):
                m = mask & (is_left == (sx < 0))
                if fk == "a":
                    f1, f2 = self.arm_frames(s).values()
                    use2 = seg_t(c, f1["o"], f1["o"] + f1["a"] * f1["L"]) > 1
                    r = np.where(use2[:, None], c - f2["o"], c - f1["o"])
                    back = (r - f1["a"] * (r @ f1["a"])[:, None]) @ f1["d0"] > 0
                else:
                    back = N[:, 2] > 0
                lab[m] = (base + back + (10 if s == "r" else 0))[m]
        lab = self.clean_labels(Q0, lab)
        # the two halves must be cut alike
        look = {tuple(sorted(q)): i for i, q in enumerate(Q0.tolist())}
        lab[is_left] %= 10          # a face just left of the middle may have been taken for the right leg
        for i in np.where(is_left)[0]:
            lab[look[tuple(sorted(cl.mirror0[Q0[i]]))]] = lab[i] + (10 if lab[i] >= 2 else 0)
        self.lab0 = lab
        full = flatten(P, Q0, lab, lab < 10)
        # right limbs borrow the left limb's pattern
        mir = cl.mirror0
        look = {tuple(sorted(q)): i for i, q in enumerate(Q0.tolist())}
        for i in np.where(lab >= 10)[0]:
            j = look[tuple(sorted(mir[Q0[i]]))]
            lab[i] = lab[j]
            for c4 in range(4):
                full[i, c4] = full[j, list(Q0[j]).index(mir[Q0[i, c4]])]
        for _ in range(3):
            mid, cen = (full + np.roll(full, -1, 1)) / 2, full.mean(1)
            full = np.stack([np.stack([full[:, c4], mid[:, c4], cen, mid[:, c4 - 1]], 1) for c4 in range(4)], 1).reshape(-1, 4, 2)
            lab = np.repeat(lab, 4)
        B = self.B3
        mirv = cKDTree(B).query(B * [-1, 1, 1])[1]
        self.left_faces = left = np.where(np.repeat(is_left, 64))[0]       # the halves' faces, in their order
        uvv = {}
        look = {tuple(sorted(q)): i for i, q in enumerate(Q3.tolist())}
        rf = np.array([look[tuple(sorted(q))] for q in mirv[Q3[left]].tolist()])
        order = np.argmax(Q3[rf][:, None, :] == mirv[Q3[left]][:, :, None], axis=2)
        uvR = np.take_along_axis(full[rf], order[..., None], 1)
        key = np.c_[Q3[left].ravel(), lab[left].repeat(4), np.round(full[left].reshape(-1, 2) * 1e6), np.round(uvR.reshape(-1, 2) * 1e6)].astype(np.int64)
        _, idx, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
        F = inv.reshape(-1, 4)
        vi = Q3[left].ravel()[idx]
        ch = lab[left].repeat(4)[idx]
        self.halves = {"l": (F, vi, full[left].reshape(-1, 2)[idx], ch),
                       "r": (F[:, ::-1], mirv[vi], uvR.reshape(-1, 2)[idx], ch)}
        self.ankles = {}
        if self.fitted:         # nothing inside the suit's own boots, where it could only poke out
            top = B[vi[F]][:, :, 1].max(1)
            see = top > self.boot_top - .034            # the halves keep the same faces
            low = top < self.boot_top - .014            # the rest is a mesh of its own, for boots that end lower
            for sd, (F, vi, uv, ch) in self.halves.items():
                for f, to in ((F[low], self.ankles), (F[see], self.halves)):
                    f, i = compact(f)
                    to[sd] = f, vi[i], uv[i], ch[i]
                self.ankles[sd] = self.longer(*self.ankles[sd])

    def longer(self, F, vi, uv, ch, by=.03):
        """The hem of each trouser leg goes on straight down, into the lowest boots. Adds how far each point goes."""
        e = np.stack([F, np.roll(F, -1, 1)], 2).reshape(-1, 2)
        g = np.sort(vi[e], 1)
        _, inv, n = np.unique(g, axis=0, return_inverse=True, return_counts=True)
        y = self.B3[vi][:, 1]
        hem = np.where((n[inv.ravel()] == 1) & (y[e].max(1) < (y.min() + y.max()) / 2))[0]
        q, c = hem // 4, hem % 4
        a, b, up = F[q, c], F[q, (c + 1) % 4], np.r_[F[q, (c + 3) % 4], F[q, (c + 2) % 4]]
        src, first = np.unique(np.r_[a, b], return_index=True)
        d = uv[src] - uv[up[first]]
        new = np.zeros(len(vi), int)
        new[src] = np.arange(len(src)) + len(vi)
        return (np.r_[F, np.c_[b, a, new[a], new[b]]], np.r_[vi, vi[src]], np.r_[uv, uv[src] + unit(d) * by],
                np.r_[ch, ch[src]], np.r_[np.zeros(len(vi)), np.full(len(src), by)])

    def in_boots(self, sd, P, N):
        """Where the cloth of `ankles` lies: a little inside the trouser leg where the two overlap."""
        _, vi, _, _, down = self.canon.ankles[sd]
        out = P[vi] - N[vi] * (.0012 + down * .1)[:, None]
        out[:, 1] -= down * self.k
        return out

    def left_half(self, Q, P):
        """Faces on the wearer's left, found by cutting along the middle line; where the legs meet, folds cross x = 0."""
        from scipy.sparse.csgraph import connected_components
        E, fe, _ = edges_of(Q)
        mid = self.cl.mirror0 == np.arange(len(P))
        fe, f = fe.ravel(), np.arange(len(Q)).repeat(4)
        ok = ~mid[E].all(1)[fe]
        a = sp.csr_matrix((np.ones(ok.sum()), (f[ok], fe[ok])), (len(Q), len(E)))
        n, cc = connected_components(a @ a.T, directed=False)
        x = P[Q].mean(1)[:, 0]
        left = (np.bincount(cc, x) < 0)[cc]
        assert left.sum() * 2 == len(Q) and n == 2, (n, left.sum(), len(Q))
        return left

    @staticmethod
    def clean_labels(Q, lab):
        """Majority filter so pattern edges run straight."""
        E, fe, cnt = edges_of(Q)
        k = len(Q)
        a = sp.csr_matrix((np.ones(k * 4), (np.repeat(np.arange(k), 4), fe.ravel())), (k, len(E)))
        A = (a @ a.T).tolil()
        A.setdiag(0)
        A = A.tocsr()
        ids = np.unique(lab)
        for _ in range(6):
            v = np.stack([A @ (lab == i).astype(float) for i in ids], 1)
            best = ids[v.argmax(1)]
            lab = np.where(v.max(1) >= 3, best, lab)
        # stray islands join their neighbour
        from scipy.sparse.csgraph import connected_components
        for _ in range(3):
            C = A.tocoo()
            same = lab[C.row] == lab[C.col]
            _, cc = connected_components(sp.csr_matrix((np.ones(same.sum()), (C.row[same], C.col[same])), A.shape), directed=False)
            size = np.bincount(cc)
            for i in ids:
                own = np.unique(cc[lab == i])
                for j in own[size[own] < size[own].max()]:
                    m = cc == j
                    nb = lab[C.col[m[C.row] & ~m[C.col]]]
                    if len(nb):
                        lab[m] = np.bincount(nb).argmax()
        return lab

    # ---- boots
    def boots(self):
        J, k, b = self.J, self.k, self.b
        c = self.canon
        if c is self:
            _, _, faces, groups = mh.load_base()
            t = np.array([[i for i, _ in f] for f, g in zip(faces, groups) if g == "helper-tights"])
            m = b.verts[t].mean(1)
            t = t[(m[:, 1] < .275) & (m[:, 0] < 0)]
            q, src = compact(t)
            n, M = len(src), None
            for _ in range(2):
                q, m1 = subdivide(q, n)
                n = m1.shape[0]
                M = m1 if M is None else m1 @ M
            self.boot_topo = (compact(t)[0], src, q, M)
        q0, src, q, M = c.boot_topo
        P = b.verts[src]
        L = laplacian(q0, len(P))
        P = taubin(P, L, 14)
        y = P[:, 1]
        ank, ball = J["foot_l"], J["ball_l"]
        # leather is thickest at the toe box and heel, looser at the shaft
        off = .011 + .010 * smooth(y, .10 * k, .24 * k)
        toe = smooth(P[:, 2], ball[2] + .02, ball[2] - .05)
        off = off + .005 * toe
        P = P + normals(P, q0) * off[:, None]
        # roomy toe box and a flat last
        P[:, 1] += .010 * toe * smooth(P[:, 1], .01, .035)
        P[:, 1] = np.maximum(P[:, 1], -.004)
        P = P + .5 * (L @ P - P) * smooth(P[:, 1], .0, .03)[:, None]
        P = M @ P
        W = M @ b.weights[src]
        ax = c.J["foot_l"]
        Pc = P if c is self else c.boot_P
        self.boot_P = P
        th = np.arctan2(Pc[:, 0] - ax[0], -(Pc[:, 2] - ax[2] - .0))
        # two pattern pieces, inner and outer side, split along the toe-heel line
        if self.fitted:
            fr = self.shin_frame()
            if c is self:
                self.boot_x = limb_xy(P, fr)[0]
                self.boot_cut = J["calf_l"][1] - self.boot_top - .002      # the shaft ends inside its padded collar
            self.boot_W, self.boot_band = W, {}
            for nm, (yy, wd) in BOOT_BANDS.items():
                P, _, self.boot_band[nm], _ = self.press_band(P, W, fr, c.boot_x - (c.J["calf_l"][1] - yy), np.ones(len(P), bool), wd, 6, .0012)
            self.boot_P = P
            Pc = P if c is self else c.boot_P
        if c is self:
            q = q[Pc[q][:, :, 1].max(1) > -.0035]
            if self.fitted:
                q = q[self.boot_x[q].min(1) > self.boot_cut]
            fc = Pc[q].mean(1)
            lat = self.clean_labels(q, (fc[:, 0] < ax[0] + (fc[:, 2] - ax[2]) * .02).astype(int))
            uvc = flatten(Pc, q, lat, lat < 9)
            u, idx, inv = np.unique(np.c_[q.ravel(), lat.repeat(4)], axis=0, return_index=True, return_inverse=True)
            self.boot_uv = q, u[:, 0], u[:, 1], inv.reshape(-1, 4), uvc.reshape(-1, 2)[idx]
        q, vi, ch, F, uv = c.boot_uv
        zc = Pc[vi, 2]
        dx = Pc[vi, 0] - ax[0]
        N = normals(P, q)
        self.add(Part("boot", "boots", P[vi], F, uv, W[vi], "l", ch, np.c_[zc - ax[2], Pc[vi, 1], dx], "boot", N[vi]))
        # sole: outline of the last, pushed out for a welt
        from scipy.spatial import ConvexHull
        low = P[P[:, 1] < .035][:, [0, 2]]
        h = low[ConvexHull(low).vertices]
        o = round_poly(h, .02, 72)
        ctr = np.array([ank[0], (o[:, 1].min() + o[:, 1].max()) / 2])
        A = np.linspace(-np.pi, np.pi, 72, endpoint=False)
        oa = np.arctan2(o[:, 0] - ctr[0], -(o[:, 1] - ctr[1]))
        i = np.argsort(oa)
        o = np.stack([np.interp(A, oa[i], o[i, j], period=2 * np.pi) for j in (0, 1)], 1)
        # waist the inner arch a little
        zz = (o[:, 1] - ctr[1]) / np.ptp(o[:, 1])
        arch = np.exp(-((zz - .10) / .13) ** 2)
        o[:, 0] += np.where(o[:, 0] > ctr[0], -.007, .004) * arch
        o = np.vstack([o, o[:1]])
        nrm = unit(o - ctr)
        self.sole_drop = .022
        rows = [(-.016, .0085), (.001, .0125), (.005, .0125), (.0065, .011), (.0065, .004), (.005, .0035), (.005, .002), (.007, .001), (.007, -.012), (.0055, -.0205), (.003, -.022), (-.012, -.022), (-.03, -.022)]
        rows = np.array(rows)
        R, C = len(rows), len(o)
        S = np.zeros((R, C, 3))
        S[..., [0, 2]] = o[None] + nrm[None] * rows[:, None, :1]
        S[..., 1] = rows[:, 1:2]
        zn = (S[..., 2] - ctr[1]) / np.ptp(o[:, 1])
        # toe spring and heel step
        S[..., 1] += .009 * smooth(zn, -.33, -.52) * (S[..., 1] < .012)
        inst = smooth(zn, .02, .05) * smooth(zn, .19, .16)
        S[..., 1] += inst * .008 * (rows[:, 1:2] < -.015)
        cen = np.broadcast_to(np.array([ctr[0], 0, ctr[1]]), (C, 3)).copy()
        cen[:, 2] = np.clip(o[:, 1], ctr[1] - .09, ctr[1] + .08)
        cen[:, 1] = -.022
        cen[:, 1] += (smooth((cen[:, 2] - ctr[1]) / np.ptp(o[:, 1]), .02, .05) * smooth((cen[:, 2] - ctr[1]) / np.ptp(o[:, 1]), .19, .16)) * .008
        S = np.concatenate([S, cen[None]])
        s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(o, axis=0), axis=1))]
        side = np.r_[0, np.cumsum(np.linalg.norm(np.diff(rows, axis=0), axis=1))]
        P1, P2 = S[:11], S[10:]
        X, Y = np.meshgrid(s, side[:11])
        zmap = lambda p: np.clip((p[..., 2] - ank[2]), -1, 1)
        q = face_out(P1.reshape(-1, 3), grid_quads(*X.shape), np.array([ctr[0], -.0, ctr[1]]))
        q2 = grid_quads(R + 1 - 10, C) + X.size
        if q[0, 0] != grid_quads(*X.shape)[0, 0]:
            q2 = q2[:, ::-1]
        PP = np.concatenate([P1.reshape(-1, 3), P2.reshape(-1, 3)])
        uv = np.concatenate([np.c_[X.ravel(), Y.ravel()], P2.reshape(-1, 3)[:, [0, 2]] - ctr])
        ch = np.r_[np.zeros(X.size, int), np.ones(P2[..., 0].size, int)]
        bl = smooth(PP[:, 2], ball[2] + .035, ball[2] - .02)
        W = one_bone(len(PP), "foot_l") * (1 - bl[:, None]) + one_bone(len(PP), "ball_l") * bl[:, None]
        self.add(Part("sole", "boots", PP, np.concatenate([q, q2]), uv, W, "l", ch, np.c_[uv, PP[:, 1]], "sole", res=.8))
        if self.fitted:
            return self.boot_straps()
        # padded collar and two straps, spun about the shin
        fr = self.leg_frames("l")["calf"]
        fr = dict(fr, d0=unit(np.array([0, 0, -1.]) - fr["a"] * -fr["a"][2]))
        fr["d1"] = np.cross(fr["a"], fr["d0"])
        tree = bvh(P, c.boot_topo[2])
        ty = self.boot_top - .008
        t = (J["calf_l"][1] - ty) / (J["calf_l"][1] - J["foot_l"][1])
        rad = self.ring_fit(tree, fr, t + .03)
        w = one_bone(1, "calf_l")[0]
        prof = [(-.012, .016), (.002, .014), (.0055, .008), (.006, 0), (.0045, -.008), (.0, -.0125), (-.007, -.012), (-.012, -.006), (-.014, .004)]
        self.add(lathe("boot_collar", "boots", fr, [(r, t * fr["L"] + y) for r, y in prof], lambda p: np.tile(w, (len(p), 1)), rfun=rad, paint="pad", uv_r=.06, n=40))
        for j, (yy, wd) in enumerate(((.205 * k, .026), (.128 * k, .028))):
            t = (J["calf_l"][1] - yy) / (J["calf_l"][1] - J["foot_l"][1])
            r = self.ring_fit(tree, fr, t, 6)
            A = np.linspace(-np.pi, np.pi, 44, endpoint=False)
            path, d = polar(fr, A, t - .012 * np.cos(A) * 0, r(A) + .001)
            self.add(ribbon(f"boot_strap{j}", "boots", path, d, wd, .0032, lambda p: self.near_w(p, P, M @ b.weights[src]), closed=True))
            q, d = polar(fr, np.array([-1.15]), np.array([t]), r(np.array([-1.15])) + .005)
            self.buckle(f"boot_buckle{j}", "boots", q[0], d[0], -fr["a"], (.030, wd + .008, .008), lambda p: self.near_w(p, P, M @ b.weights[src]))

    def shin_frame(self):
        fr = self.leg_frames("l")["calf"]
        fr = dict(fr, d0=unit(np.array([0, 0, -1.]) - fr["a"] * -fr["a"][2]))
        fr["d1"] = np.cross(fr["a"], fr["d0"])
        return fr

    def boot_straps(self):
        """Rolled collar on top of the shaft and two buckled straps, all lying on the leather."""
        tree = cKDTree(self.boot_P)

        def W(p):
            d, i = tree.query(p, k=8)
            w = 1 / (d + .003) ** 2
            return (self.boot_W[i] * (w / w.sum(1, keepdims=True))[..., None]).sum(1)
        b = self.boot_band["collar"]
        A = np.linspace(-np.pi, np.pi, 72)
        y0 = float(b["X"](A, A * 0).mean())
        prof = [(-.0030, .0190), (.0020, .0190), (.0052, .0165), (.0078, .011), (.0086, .003), (.0076, -.005), (.0040, -.0108), (-.0015, -.0125), (-.0070, -.0100), (-.0110, -.004), (-.0135, .008)]
        self.add(lathe("boot_collar", "boots", b["fr"], [(r, y0 + y) for r, y in prof], W, rfun=lambda a: b["R"](a, a * 0), paint="pad", uv_r=.06, n=56))
        out = -1 if b["fr"]["d1"][0] > 0 else 1
        for j, nm in enumerate(("upper", "ankle")):
            self.strap_set(f"boot_strap{j}", "boots", self.boot_band[nm], out * 1.25, out, W)

    def near_w(self, p, P, W):
        """One weight set for a rigid bit sitting on a deforming surface."""
        if len(p) > 340:
            return W[cKDTree(P).query(p)[1]]
        i = cKDTree(P).query(p.mean(0))[1]
        return np.tile(W[i], (len(p), 1))

    def ring_fit(self, tree, fr, t, order=4, far=.3):
        """Low-order Fourier radius r(theta) around a limb at t."""
        A = np.linspace(-np.pi, np.pi, 72, endpoint=False)
        p, d = polar(fr, A, np.full(72, t), np.zeros(72))
        r = cast(tree, p, d, far, outer=False)
        r = np.where(np.isnan(r), np.nanmedian(r), r)
        X = lambda a: np.stack([np.ones_like(a)] + [f(j * a) for j in range(1, order + 1) for f in (np.cos, np.sin)], -1)
        c = np.linalg.lstsq(X(A), r, rcond=None)[0]
        up = np.percentile(r - X(A) @ c, 85)
        return lambda a: X(np.asarray(a, float)) @ c + up

    def buckle(self, name, mesh, o, n, along, size, W, side="l"):
        """Small pressed-metal buckle: x across the strap run, y along `along`, z out."""
        y = unit(along - n * (along @ n))
        M = np.stack([np.cross(y, n), y, n], 1)
        return self.add(rbox(name, mesh, o, M, size, min(size) * .3, W, side, "buckle", skip=("z-",), n=4, res=1.3))

    # ---- gloves
    def gloves(self):
        b, J, c = self.b, self.J, self.canon
        if c is self:
            f = b.faces[..., 0]
            m = b.verts[f].mean(1)
            t = seg_t(m, J["lowerarm_l"], J["hand_l"])
            keep = (m[:, 0] < -.3) & (t > .885)
            q, src = compact(f[keep])
            uvq = b.faces[keep][..., 1]
            q1, m1 = subdivide(q, len(src))
            uq, usrc = compact(uvq)
            uq1, um = subdivide(uq, len(usrc), linear=True)
            uv = um @ b.uvs[usrc]
            # islands of the hand's uv layout, scaled to metres
            E, _, _ = edges_of(uq1)
            g = sp.csr_matrix((np.ones(len(E)), (E[:, 0], E[:, 1])), (len(uv),) * 2)
            from scipy.sparse.csgraph import connected_components
            _, isl = connected_components(g, directed=False)
            key = np.c_[q1.ravel(), uq1.ravel()]
            u, inv = np.unique(key, axis=0, return_inverse=True)
            self.glove_topo = (q, src, q1, m1, inv.reshape(-1, 4), u[:, 0], uv[u[:, 1]], isl[u[:, 1]])
        q, src, q1, m1, F, vi, uv, isl = c.glove_topo
        P = b.verts[src]
        L = laplacian(q, len(P))
        P0 = P
        W = b.weights[src]
        fing = sum(W[:, JI[n]] for n in JN if n.endswith("_l") and n.split("_")[0] in ("thumb", "index", "middle", "ring", "pinky"))
        P = taubin(P, L, 10)
        N = normals(P, q)
        P = P + N * (.0043 + .0022 * (1 - fing))[:, None] * (.5 + .5 * self.k)
        P = taubin(P, L, 5)
        P = m1 @ P
        W = m1 @ W
        N = normals(P, q1)
        if c is self:
            x = np.zeros((len(P), 3))
            x[:, 0] = seg_t(P, J["lowerarm_l"], J["hand_l"])
            palm = unit(np.cross(J["index_01_l"] - J["hand_l"], J["pinky_01_l"] - J["hand_l"]))
            back = N @ palm
            mid = (P - J["hand_l"]) @ palm
            self.palm_n = palm if np.corrcoef(P[:, 1], P @ palm)[0, 1] > 0 else -palm
            back = N @ self.palm_n
            # signed distance along each finger to its joints
            dj = np.full(len(P), .1)
            tip = np.zeros(len(P))
            knk = np.full(len(P), .1)
            for fn in ("thumb", "index", "middle", "ring", "pinky"):
                a, m_, e = (J[f"{fn}_0{i}_l"] for i in (1, 2, 3))
                ax1, ax2, ax3 = unit(m_ - a), unit(e - m_), unit(e - m_)
                own = sum(m1 @ b.weights[src][:, JI[f"{fn}_0{i}_l"]] for i in (1, 2, 3)) > .6
                for p, ax in ((m_, unit(ax1 + ax2)), (e, ax3)):
                    d = (P - p) @ ax
                    near = np.linalg.norm(P - p, axis=1) < .03
                    dj = np.where(own & near & (np.abs(d) < np.abs(dj)), d, dj)
                tip = np.maximum(tip, own * smooth((P - e) @ ax3, .008, .013))
            kn = [J[f"{fn}_01_l"] + self.palm_n * .012 for fn in ("index", "middle", "ring", "pinky")]
            for a, m_ in zip(kn[:-1], kn[1:]):          # one moulded bar across the knuckles
                near = a + np.clip(seg_t(P, a, m_), 0, 1)[:, None] * (m_ - a)
                knk = np.minimum(knk, np.linalg.norm(P - near, axis=1))
            self.glove_f = np.c_[dj, back, tip, knk, x[:, 0]]
        dj, back, tip, knk, tw = c.glove_f.T
        # moulded knuckle guard, joint pleats and wrist bellows in real geometry
        h = .0016 * smooth(back, .2, .7) * (np.abs(dj) < .011) * np.cos(dj / .0045 * np.pi) ** 2 * smooth(np.abs(dj), .012, .008)
        h += .0030 * smooth(knk, .0165, .0135) * smooth(back, .1, .5)
        h += .0022 * smooth(np.abs(tw - .985), .055, .04) * ridge((tw - .985) * .29, .0085)
        P = P + N * h[:, None]
        N = normals(P, q1)
        if c is self:
            pp, uu = P[vi][F], uv[F]
            for i in np.unique(isl):
                s = isl[F[:, 0]] == i
                A3 = np.linalg.norm(np.cross(pp[s, 2] - pp[s, 0], pp[s, 3] - pp[s, 1]), axis=1).sum()
                d1, d2 = uu[s, 2] - uu[s, 0], uu[s, 3] - uu[s, 1]
                A2 = np.abs(d1[:, 0] * d2[:, 1] - d1[:, 1] * d2[:, 0]).sum()
                uv[isl == i] *= np.sqrt(A3 / max(A2, 1e-12))
            self.glove_topo = (q, src, q1, m1, F, vi, uv, isl)
        self.palm_offset = float(np.median((P - m1 @ P0)[back < -.7] @ -c.palm_n))
        self.add(Part("glove", "gloves", P[vi], F, uv, W[vi], "l", isl, c.glove_f[vi][:, [0, 1, 2]], "glove", N[vi], res=1.25, more=c.glove_f[vi]))

    def wrist(self):
        fr = self.arm_frames("l")["lower"]
        P = np.concatenate([p.P for p in self.parts if p.name in ("glove", "cloth_l")])
        x, _ = limb_xy(P, fr)
        s = (x > fr["L"] * .84) & (x < fr["L"] * .94) & (P[:, 0] < -.25)
        d = P[s] - fr["o"]
        d = d - np.outer(d @ fr["a"], fr["a"])
        c = (d.max(0) + d.min(0)) / 2
        r = np.percentile(np.linalg.norm(d - c, axis=1), 97) + .0015
        fr = dict(fr, o=fr["o"] + c)
        y0 = fr["L"] * .885
        # suit half: flange, band; glove half: locking band with a step
        self.add(lathe("wrist_suit", "suit_pressure", fr, [(r - .007, y0 - .020), (r + .001, y0 - .020), (r + .003, y0 - .018), (r + .003, y0 - .013), (r + .001, y0 - .012), (r + .001, y0 - .009), (r + .0045, y0 - .007), (r + .0045, y0 + .0015), (r - .004, y0 + .003)], "lowerarm_l", paint="ring", n=56))
        self.add(lathe("wrist_glove", "gloves", fr, [(r - .004, y0 + .002), (r + .005, y0 + .0028), (r + .0065, y0 + .0045), (r + .0065, y0 + .013), (r + .005, y0 + .0145), (r + .002, y0 + .0155), (r + .002, y0 + .019), (r - .001, y0 + .021), (r - .009, y0 + .0215)], "lowerarm_l", paint="ring", n=56))
        for j, a in enumerate((-.35, 2.2)):
            q, d = polar(fr, np.array([a]), np.array([(y0 + .008) / fr["L"]]), np.array([r + .008]))
            self.buckle(f"wrist_latch{j}", "gloves", q[0], d[0], fr["a"], (.016, .016, .007), "lowerarm_l")

    # ---- neck ring
    def neck(self):
        g, J, k = self.ring, self.J, self.k
        r = g["r"]
        fr = dict(o=g["c"], a=g["R"][:, 1], L=1.0, d0=-g["R"][:, 2], d1=np.cross(g["R"][:, 1], -g["R"][:, 2]))
        self.rfr = fr
        prof = [(r + .001, .0135), (r + .003, .0155), (r + .0075, .0155), (r + .009, .014), (r + .009, .008), (r + .0075, .0065), (r + .0075, .0045), (r + .014, .003), (r + .0165, .001), (r + .0165, -.006), (r + .015, -.008), (r + .009, -.0095), (r + .009, -.013), (r - .002, -.013)]
        prof = prof[::-1]
        self.add(lathe("ring_out", "ring_neck", fr, prof, "spine_03", "c", 96, paint="ring", neck=True))
        self.add(lathe("ring_in", "ring_neck", fr, [(r + .001, .0135), (r - .0005, .011), (r - .0005, -.004), (r - .003, -.006), (r - .003, -.012)], "spine_03", "c", 96, paint="ring", neck=True, bore=True))
        # lugs of the locking collar
        for j, a in enumerate(np.radians([28, 90, 152, 208, 270, 332])):
            q, d = polar(fr, np.array([a]), np.array([.0095]), np.array([r + .0105]))
            self.buckle(f"ring_lug{j}", "ring_neck", q[0], d[0], fr["a"], (.022, .009, .007), "spine_03", "c")
        # pleated fabric yoke, sewn to the underside of the ring and to the suit all the way round it
        A = np.linspace(-np.pi, np.pi, 97)
        o = fr["o"] + fr["a"] * .02
        sit = lambda p: 2. - cast(self.tree, p + fr["a"] * .06, -fr["a"], 2., outer=False) - 1.94       # height of the cloth above p's own
        out = .024 + .008 * smooth(-np.cos(A), .2, .9) - .038 * smooth(np.cos(A), .30, .80)      # in front it goes down behind the chest plate
        puff = (1 - .9 * smooth(np.cos(A), .30, .80))[:, None]
        bot, dd = polar(fr, A, np.zeros(97), r + out)
        hb = sit(bot)
        hb = np.where(np.isfinite(hb) & (hb > -.2), hb, np.nan)
        bad = np.isnan(hb)
        hb[bad] = np.interp(A[bad], A[~bad], hb[~bad], period=2 * np.pi)
        F = np.fft.rfft(hb[:-1]); F[9:] = 0
        hb = np.fft.irfft(F, 96); hb = np.minimum(np.r_[hb, hb[0]], -.010)
        top = polar(fr, A, np.full(97, -.0065), np.full(97, r + .0135))[0]
        bot = bot + fr["a"] * (hb + .0012)[:, None]
        rows, ss = [], []
        for t in np.linspace(0, 1, 25):
            rows.append(top * (1 - t) + bot * t + (dd * .7 + fr["a"] * .7) * (.0050 * np.sin(np.pi * t) + .0026 * np.sin(np.pi * t * 4) ** 2) * puff); ss.append(t * .92)
        for w_, h_ in ((.004, .0034), (.009, .0032), (.0105, -.004)):         # flat hem
            q = bot + dd * w_
            hq = sit(q)
            q = q + fr["a"] * np.where(np.isfinite(hq) & (np.abs(hq) < .02), hq, -w_ * .6)[:, None]
            rows.append(q + fr["a"] * h_); ss.append(.92 + w_ / .06)
        S = np.array(rows)
        for i in range(3, len(S) - 1):          # nowhere below the cloth
            h_ = sit(S[i])
            S[i] += fr["a"] * np.clip(np.where(np.isfinite(h_), h_ + .0032, 0), 0, .02)[:, None]
        S[:, -1] = S[:, 0]
        X, Y = np.meshgrid(A * .15, np.array(ss) * .06)
        P = S.reshape(-1, 3)
        q = face_out(P, grid_quads(*X.shape), o - fr["a"] * .05)
        t = np.repeat(np.minimum(ss, 1), 97)[:, None]
        W = one_bone(len(P), "spine_03") * (1 - smooth(t, .1, .95)) + self.cloth_w(P) * smooth(t, .1, .95)
        self.add(Part("yoke", "ring_neck", P, q, np.c_[X.ravel(), Y.ravel()], W, "c", f=np.c_[X.ravel(), Y.ravel(), np.repeat(ss, 97)], paint="gaiter"))
        # soft liner from the ring in to the neck, so the bare head sits in a collar
        nt = bvh(self.b.verts[:13380], self.b.faces[..., 0])
        base = J["neck_01"] + [0, -.022 * k, 0]
        ax = rot([1, 0, 0], -20) @ [0, 1., 0]        # low under the chin, high at the nape
        nfr = frame(base, base + ax * .1, [0, 0, -1])
        ht = .052 * k
        up = (J["head"] - J["neck_01"])
        lr = self.ring_fit(nt, nfr, .40, 4)
        mr = np.median(lr(np.linspace(-np.pi, np.pi, 72)))
        lo_r = lambda a: np.minimum(lr(a), mr * 1.22)
        A = np.linspace(-np.pi, np.pi, 73)
        neckp, nd = polar(nfr, A, np.full(73, .40), lo_r(A) + .0030)
        neck2, _ = polar(nfr, A, np.full(73, -.12), lo_r(A) + .006)
        # match angles by direction so the two loops do not twist
        ringp = np.array([polar(fr, np.array([a]), np.array([-.006]), np.array([r - .002]))[0][0] for a in np.arctan2((nd @ fr["d1"]), (nd @ fr["d0"]))])
        rows, ss = [], []
        for s in np.linspace(0, 1, 12):
            p = (1 - s) ** 2 * ringp + 2 * s * (1 - s) * (neck2 * .75 + ringp * .25 - fr["a"] * .012) + s * s * neckp
            rows.append(p); ss.append(s)
        rows.append(neckp + nd * -.0035 + unit(up) * .0012); ss.append(1.02)
        rows.append(neckp + nd * -.0060 - unit(up) * .004); ss.append(1.06)
        S = np.array(rows)
        X, Y = np.meshgrid(A * .09, np.array(ss) * .085)
        P = S.reshape(-1, 3).copy()
        for i in range(len(P) - 146):           # never let the shoulders show through the liner
            for _ in range(4):
                p, n, _, d = nt.find_nearest(P[i].tolist())
                p, n = np.array(p), np.array(n)
                gap = (P[i] - p) @ n if (P[i] - p) @ n < 0 else d
                if gap >= .0035:
                    break
                P[i] = p + n * .0045
        P[72::73] = P[0::73]
        q = grid_quads(*X.shape)
        nn = normals(P, q)
        if (nn @ fr["a"]).mean() < 0:
            q = q[:, ::-1]
        s = np.repeat(np.minimum(ss, 1), 73)[:, None]
        near = self.b.weights[cKDTree(self.b.verts[:13380]).query(P)[1]]
        W = one_bone(len(P), "spine_03") * (1 - smooth(s, .1, .9)) + near * smooth(s, .1, .9)
        self.add(Part("liner", "ring_neck", P, q, np.c_[X.ravel(), Y.ravel()], W, "c", f=np.c_[X.ravel(), Y.ravel(), s[:, 0]], paint="liner", res=.7))

    # ---- plates
    def plates(self):
        c, k, J = self.canon, self.k, self.J
        T = self.tree
        limb = {**self.arm_frames("l"), **self.leg_frames("l")}
        lc = {**c.arm_frames("l"), **c.leg_frames("l")}
        # chest: one broad plate with a neck scoop
        o = np.array([0, J["spine_03"][1], J["spine_03"][2] * 0 + self.J["neck_01"][2] + .012])
        self.tfr = tf = frame(o, o + [0, J["neck_01"][1] - J["spine_03"][1], 0], [0, 0, -1])
        ct = c.tfr
        w = .148
        out = round_poly([(-w * .78, .270), (-.055, .250), (.055, .250), (w * .78, .270), (w * 1.02, .215), (w * .98, .10), (w * .60, .045), (-w * .60, .045), (-w * .98, .10), (-w * 1.02, .215)],
                         [.035, .03, .03, .035, .05, .05, .04, .04, .05, .05], 144)
        self.chest = self.add(limb_plate("chest", "plates", T, tf, ct, .150, 0, out, .010, "spine_03", "c", deg=(4, 3), clear=.002, crown=.004, pct=72, center=(0, .17), res=1.2))
        B = self.band
        # shoulder caps ride the upper arm
        f = frame(J["upperarm_l"], J["lowerarm_l"], [-.8, .75, 0])
        fc = frame(c.J["upperarm_l"], c.J["lowerarm_l"], [-.8, .75, 0])
        out = round_poly([(-.092, .040), (-.058, -.004), (.058, -.004), (.092, .040), (.080, .102), (.040, .122), (-.040, .122), (-.080, .102)], .035, 112)
        cap = self.add(limb_plate("shoulder", "plates", T, f, fc, .078, 0, out, .0075, "upperarm_l", deg=(4, 3), clear=.002, pct=70, crown=.004))
        out = round_poly([(-.050, .060), (.050, .060), (.047, .150), (.040, .192), (-.040, .192), (-.047, .150)], .022, 96)
        self.fore = self.add(limb_plate("forearm", "plates", T, limb["lower"], lc["lower"], .052, 0, out, .006, "lowerarm_l", deg=(3, 2), crown=.0025, clear=.001, pct=60, over=(B["fore_s1"], B["fore_s2"])))
        out = round_poly([(-.074, .162), (-.03, .148), (.055, .148), (.088, .170), (.082, .25), (.056, .318), (-.045, .318), (-.064, .26)], .034, 112)
        thigh = self.add(limb_plate("thigh", "plates", T, limb["thigh"], lc["thigh"], .098, 0, out, .008, "thigh_l", th0=-.35 if limb["thigh"]["d1"][0] > 0 else .35, crown=.004, clear=.001, pct=60, over=(B["thigh_s1"], B["thigh_s2"])))
        out = round_poly([(-.036, .092), (0, .080), (.036, .092), (.056, .128), (.049, .215), (.030, .234), (-.030, .234), (-.049, .215), (-.056, .128)], .022, 96)
        shin = self.add(limb_plate("shin", "plates", T, limb["calf"], lc["calf"], .066, 0, out, .0075, "calf_l", crown=.004, clear=.001, pct=60, over=(B["shin_s1"], B["shin_s2"])))
        for p, bone, hold in ((self.chest, "spine_03", .9), (cap, "upperarm_l", .7), (self.fore, "lowerarm_l", .9), (thigh, "thigh_l", .9), (shin, "calf_l", .9)):
            self.under_plate(p, bone, hold)
        # straps that hold the limb plates on; they pass under the plate and buckle on the outer side
        for name, (fk, _, _, _, at) in STRAPS.items():
            out = -1 if limb[fk]["d1"][0] > 0 else 1        # which way round is outboard
            self.strap_set(name, "plates", B[name], out * at, out)
        # waist belt with a flat metal buckle and two pouches hanging from it
        bb = B["belt"]
        rigid = lambda p: np.tile(self.cloth_w(p.mean(0)[None])[0], (len(p), 1))
        self.strap("belt", "suit_pressure", bb, None, "c", n=112, lift=.0012)
        way = 1 if bb["fr"]["d1"][0] < 0 else -1
        R = float(bb["R"](np.zeros(1), np.zeros(1))[0])
        self.strap("belt_end", "suit_pressure", bb, None, "c", a=tuple(sorted((way * .02 / R, way * .125 / R))), n=12, lift=.0038)
        for nm, size, h in (("belt_buckle", (.060, .056, .0085), .0062), ("belt_plate", (.040, .034, .0060), .0108)):
            o, n, y = self.on_band(bb, 0., h)
            self.buckle(nm, "suit_pressure", o, n, y, size, rigid, "c")
        for j, a in enumerate((1.12, -1.12)):
            o, n, y = self.on_band(bb, a, .0145)
            y = unit(np.array([0, 1., 0]) - n * n[1])
            M = np.stack([np.cross(y, n), y, n], 1)
            W_ = rigid(o[None])[0]
            hang = lambda p: np.tile(W_, (len(p), 1))
            self.add(rbox(f"pouch{j}", "suit_pressure", o - y * .026, M, (.086, .096, .031), .010, hang, "c", "pouch", n=8))
            self.add(rbox(f"pouch_flap{j}", "suit_pressure", o - y * .003 + n * .0035, M, (.0895, .050, .0325), .0105, hang, "c", "flap", n=6))
            k_ = o - y * .0225 + n * .0195
            self.add(lathe(f"pouch_snap{j}", "suit_pressure", dict(o=k_, a=n, L=1., d0=y, d1=np.cross(n, y)), [(.0068, 0), (.0068, .0014), (.0056, .0024), (.0030, .0030), (0, .0030)], hang, "c", 16, paint="ring", disc=True, whole=True))
        # chest screen module and hose port, sitting on the chest plate
        def on_chest(x, y, h):
            e = 1e-3
            s = self.chest.surf
            g = lambda a, b_: s(np.array([a]), np.array([b_]), np.array([.010 + .004]))[0]
            p = g(x, y)
            ux, uy = unit(g(x + e, y) - g(x - e, y)), unit(g(x, y + e) - g(x, y - e))
            n = np.cross(ux, uy)
            n = n if n[2] < 0 else -n
            return p + n * h, np.stack([np.cross(uy, n), uy, n], 1)
        self.on_chest = on_chest
        s1 = np.sign(self.chest.surf(np.array([.05]), np.array([.17]), np.zeros(1))[0, 0])   # +x of the plate frame in the world
        o, M = on_chest(-.052 * s1, .195, .004)
        self.add(rbox("module", "plates", o, M, (.104, .074, .026), .007, "spine_03", "c", "module", skip=("z-",), n=8, res=1.3))
        o2, w2 = o + M[:, 2] * .0134, one_bone(1, "spine_03")
        gx, gy = np.meshgrid(np.linspace(-.036, .036, 5), np.linspace(-.022, .022, 5))
        P = o2 + gx.ravel()[:, None] * M[:, 0] + (gy.ravel()[:, None] + .006) * M[:, 1]
        q = face_out(P, grid_quads(5, 5), o)
        self.add(Part("screen", "plates", P, q, np.c_[gx.ravel(), gy.ravel()], one_bone(25, "spine_03"), "c", f=np.c_[gx.ravel(), gy.ravel(), gx.ravel() * 0], paint="screen", res=3.0, mat="screen"))
        for j, x in enumerate((-.034, -.012)):
            p = o + M[:, 2] * .012 + M[:, 0] * x - M[:, 1] * .0265
            kf = dict(o=p, a=M[:, 2], L=1., d0=M[:, 1], d1=np.cross(M[:, 2], M[:, 1]))
            self.add(lathe(f"knob{j}", "plates", kf, [(.0065, 0), (.0065, .005), (.0055, .0062), (0, .0062)], "spine_03", "c", 16, paint="knob", disc=True, whole=True, red=j == 0))
        # hose port on the wearer's right
        o, M = on_chest(.066 * s1, .118, 0)
        self.port = (o, M)
        kf = dict(o=o, a=M[:, 2], L=1., d0=M[:, 1], d1=np.cross(M[:, 2], M[:, 1]))
        self.add(lathe("port", "plates", kf, [(.029, -.002), (.029, .004), (.027, .006), (.022, .0065), (.022, .012), (.0205, .0135), (.0165, .0135), (.0155, .012), (.0150, .004), (0, .004)], "spine_03", "c", 40, paint="ring", disc=True))

    # ---- pack
    def pack(self):
        J, k, T = self.J, self.k, self.tree
        ys, yt = J["spine_02"][1] - .02 * k, J["neck_01"][1] - .035 * k
        h = .43 * (.6 + .4 * k)
        cy = yt - h / 2
        # back surface: the pack stands on the furthest point of the back
        ray = np.array([[x, y, 0] for x in np.linspace(-.12, .12, 9) for y in np.linspace(cy - h * .42, cy + h * .42, 12)])
        z = cast(T, ray, np.array([0, 0, 1.]), .5)
        zb = np.nanpercentile(z, 92)
        W, D = .315, .125
        R = rot([1, 0, 0], 0)
        o = np.array([0, cy, zb + .014 + D / 2])
        self.packz = zb
        Mx = np.diag([-1., 1, 1])           # seen from behind, x runs to the viewer's right
        Mx = np.array([[1., 0, 0], [0, 1, 0], [0, 0, 1]])
        add = lambda name, off, size, r, paint="box", **kw: self.add(rbox(name, "pack", o + np.asarray(off), Mx, size, r, "spine_03", "c", paint, **kw))
        add("pack_main", (0, .012, 0), (W, h - .024, D), .024, n=10)
        add("pack_frame", (0, 0, -D / 2 - .008), (W * .80, h * .90, .024), .008, "dark", skip=(), n=4, res=.5)
        add("pack_lid", (0, h / 2 - .050, .006), (W + .010, .072, D + .014), .020, "lid", n=8)
        add("pack_low", (0, -h / 2 + .055, .010), (W * .74, .110, D + .012), .016, "low", n=8)
        # side bottles in clamps
        for sx, s in ((-1, "l"), (1, "r")):
            if s == "r":
                continue
            fr = dict(o=o + [sx * (W / 2 + .022), -.055, .005], a=np.array([0, 1., 0]), L=1., d0=np.array([sx * 1., 0, 0]), d1=np.cross([0, 1., 0], [sx * 1., 0, 0]))
            L = .118
            pr = [(0, -L), (.016, -L), (.026, -L + .006), (.031, -L + .017), (.031, L - .034), (.026, L - .020), (.015, L - .013), (.013, L - .012), (.013, L - .004), (.016, L - .003), (.016, L + .008), (.013, L + .010), (0, L + .010)]
            self.add(lathe("bottle", "pack", fr, pr, "spine_03", "l", 40, paint="bottle"))
            for j, yy in enumerate((-.06, .045)):
                A = np.linspace(-np.pi, np.pi, 40, endpoint=False)
                p, d = polar(fr, A, np.full(40, yy), np.full(40, .0315))
                self.add(ribbon(f"clamp{j}", "pack", p, d, .016, .0026, "spine_03", "l", closed=True, paint="clamp"))
        # carry handle
        ho = o + [0, h / 2 - .014, -.01]
        pts = spline([ho + [-.060, -.008, 0], ho + [-.056, .016, 0], ho + [-.036, .026, 0], ho + [.036, .026, 0], ho + [.056, .016, 0], ho + [.060, -.008, 0]], 22)
        self.add(tube("handle", "pack", pts, .0085, "spine_03", "c", 12, paint="grip"))
        # hose: out of the pack's side, forward round the ribs under the arm, up to the chest port
        po, pM = self.port
        n = pM[:, 2]
        tf = self.tfr
        x1 = 1. if po[0] > 0 else -1.
        ye = cy - h * .20
        a1 = np.arctan2((po - tf["o"]) @ tf["d1"], (po - tf["o"]) @ tf["d0"])
        turn = np.sign(a1)
        p = [np.array([x1 * W * .37, ye, zb + .004]), np.array([x1 * (W * .37 + .020), ye - .001, zb + .001])]
        yp = po[1]
        for q, clear, d in ((2.12, .022, .0), (1.72, .020, -.004), (1.36, .021, -.004), (1.06, .031, .0), (.80, .044, .012)):
            y = ye + (yp - .030 - ye) * smooth(2.4 - q, .0, 1.6) + d
            v = np.cos(q) * tf["d0"] + np.sin(q) * turn * tf["d1"]
            c0 = np.array([tf["o"][0], y, tf["o"][2]])
            r_ = cast(T, np.stack([c0 + [0, e, 0] for e in (-.012, 0, .012)]), v, .4, outer=False)
            at = c0 + v * (np.nanmax(np.where(np.isfinite(r_), r_, .12)) + clear)
            if q > 1.5:
                at[0] = x1 * max(at[0] * x1, W * .37 + (.034 if q > 2 else .040))
            p.append(at)
        a_, b_ = p[-2], p[-1]
        into = unit(b_ - a_)
        c1, c2 = b_ + into * .030, po + n * .062        # one easy bend into the port
        p = p[:-1] + [(1 - t) ** 3 * b_ + 3 * t * (1 - t) ** 2 * c1 + 3 * t * t * (1 - t) * c2 + t ** 3 * (po + n * .012) for t in np.linspace(0, 1, 9)]
        path = spline(p, 200)
        for _ in range(30):
            path[2:-2] = path[2:-2] * .5 + (path[1:-3] + path[3:-1]) * .25
        l = np.r_[0, np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))]
        path = np.stack([np.interp(np.linspace(0, l[-1], 72), l, path[:, i]) for i in range(3)], 1)
        rad = np.full(72, .0125)
        self.add(tube("hose", "pack", path, rad, "spine_03", "c", 18))
        self.hose = path
        i = int(np.linalg.norm(path - p[3], axis=1).argmin())
        t = unit(path[i + 1] - path[i - 1]); u = unit(np.cross(t, [0, 1., .2]))
        self.add(lathe("hose_clip", "pack", dict(o=path[i], a=t, L=1., d0=u, d1=np.cross(t, u)), [(.012, -.008), (.0152, -.008), (.0160, -.0068), (.0160, .0068), (.0152, .008), (.012, .008)], "spine_03", "c", 28, paint="clamp"))
        for nm, i, s in (("fit0", 0, 1), ("fit1", -1, -1)):
            t = unit(path[i + 3 * s if i == 0 else -4] - path[i])
            u = unit(np.cross(t, [0, 1., .2]))
            f = dict(o=path[i], a=t, L=1., d0=u, d1=np.cross(t, u))
            self.add(lathe(nm, "pack", f, [(.012, -.004), (.0205, -.003), (.0215, 0), (.0215, .011), (.0195, .013), (.0175, .014), (.0175, .026), (.0155, .028), (.012, .028)], "spine_03", "c", 32, paint="ring"))
        # shoulder straps: pack top, over the trapezius outside the ring, to the chest plate
        g = self.ring
        ctop = self.chest.surf(np.array([.121]), np.array([.232]), np.array([-.004]))[0]
        xs = -(g["r"] + .047)
        ztop = zb + .02
        zs = np.linspace(ztop, ctop[2] + .004, 44)
        u_ = np.linspace(0, 1, 44)
        xx = (1 - u_) ** 2 * (xs + .020) + 2 * u_ * (1 - u_) * (xs * 2 - (xs + .020 - abs(ctop[0])) / 2) + u_ ** 2 * -abs(ctop[0])
        up = cast(T, np.stack([xx, np.full(44, J["neck_01"][1] - .25), zs], 1), np.array([0, 1., 0]), .5)
        yy = J["neck_01"][1] - .25 + up
        bad = np.isnan(yy)
        yy[bad] = np.interp(np.where(bad)[0], np.where(~bad)[0], yy[~bad])
        yy[-1] = min(yy[-1], ctop[1]); yy[0] = min(yy[0], yt - .03)
        yy = np.convolve(np.r_[[yy[0]] * 6, yy, [yy[-1]] * 6], np.ones(13) / 13, "valid")
        pth = np.stack([xx, yy, zs], 1)
        tdir = unit(np.gradient(pth, axis=0))
        nr = unit(np.cross(tdir, [1., 0, 0]))
        nr = np.where(nr[:, 1:2] < 0, -nr, nr)
        cn = self.N3[self.cw.query(pth, k=200)[1]].mean(1)
        nr = unit(cn - tdir * (cn * tdir).sum(1, keepdims=True))
        s = np.linspace(0, 1, 44)
        def ws(p):
            t = smooth(np.minimum(p[:, 2] - zs[-1], zs[0] - p[:, 2]), .0, .05)[:, None]
            return one_bone(len(p), "spine_03") * (1 - t) + self.cloth_w(p) * t
        self.add(ribbon("strap", "pack", pth + nr * .004, nr, .036, .0035, ws, "l"))

    # ---- helmet
    def helmet(self):
        h = self.J["head"]
        k = .5 + .5 * self.k
        c = h + np.array([0, .052 * k, -.027])
        Ro, Ri = .1590, .1480
        self.hc, self.hri = c, Ri
        TH, LA, L0 = np.radians(61), np.radians(36), np.radians(5)
        n = 3.0

        def warp(a, b):
            m = np.maximum(np.maximum(np.abs(a), np.abs(b)), 1e-9)
            f = 1 / np.maximum((np.abs(a) / m) ** n + (np.abs(b) / m) ** n, 1e-6) ** (1 / n)
            f = np.where(m <= 1, f, f + (1 - f) * smooth(m, 1, 1.38))
            return a * f, b * f

        def pt(a, b, R):
            a, b = warp(a, b)
            th, la = a * TH, np.minimum(L0 + b * LA, np.pi / 2)
            return c + np.asarray(R)[..., None] * np.stack([-np.sin(th) * np.cos(la), np.sin(la), -np.cos(th) * np.cos(la)], -1)

        bot = (np.radians(-44.5) - L0) / LA
        topb = (np.pi / 2 - L0) / LA
        # left half only: a from 0 to pi/TH
        A = np.r_[np.linspace(0, 1, 15), np.linspace(1, np.pi / TH, 27)[1:]]
        Bv = np.r_[np.linspace(bot, -1, 7), np.linspace(-1, 1, 21)[1:], np.linspace(1, topb, 19)[1:]]
        aa, bb = np.meshgrid(A, Bv)
        Q = grid_quads(*aa.shape)
        ca, cb = aa.ravel()[Q].mean(1), bb.ravel()[Q].mean(1)
        hole = (ca < 1) & (np.abs(cb) < 1)
        w = "head"
        for nm, R, rs in (("shell", Ro, 1.1), ("lining", Ri, .35)):
            P = pt(aa, bb, np.full(aa.shape, R)).reshape(-1, 3)
            q, vi = compact(Q[~hole])
            P = P[vi]
            P[np.abs(P[:, 0]) < 1e-9, 0] = 0
            d = unit(P - c)
            ang = np.arccos(np.clip(-d[:, 0], -1, 1))
            az = np.arctan2(d[:, 1], -d[:, 2])
            uv = np.c_[ang * np.cos(az), ang * np.sin(az)] * R
            q = face_out(P, q, c)
            m = np.maximum(aa.ravel()[vi], np.abs(bb.ravel()[vi]))
            f = np.c_[d[:, 0] * R, (bb.ravel()[vi] - bot) * LA * R, (m - 1) * .1]
            N = d.copy()
            if nm == "lining":
                q, N = q[:, ::-1], -N
            self.add(Part(nm, "helmet", P, q, uv, one_bone(len(P), w), "l", f=f, paint=nm, N=N, res=rs, center=c))
        # rim: rolled gasket round the opening
        s = np.linspace(0, 1, 26)
        ea = np.r_[s, np.ones(25), s[::-1][1:]]
        eb = np.r_[np.full(26, -1.), np.linspace(-1, 1, 26)[1:], np.full(25, 1.)]
        prof = [(1.030, Ro - .0005), (1.028, Ro + .0025), (1.018, Ro + .0040), (1.0, Ro + .0044), (.982, Ro + .0038), (.970, Ro + .0020), (.966, Ro - .001), (.962, Ro - .006), (.975, Ri - .0005)]
        # shrink along the outline direction, not through the warp
        a0, b0 = warp(ea, eb)
        S = []
        for m_, R in prof:
            th, la = a0 * m_ * TH, L0 + b0 * m_ * LA
            S.append(c + R * np.stack([-np.sin(th) * np.cos(la), np.sin(la), -np.cos(th) * np.cos(la)], -1))
        S = np.array(S)
        S[np.abs(S[..., 0]) < 1e-9, 0] = 0
        P = S.reshape(-1, 3)
        l = np.r_[0, np.cumsum(np.linalg.norm(np.diff(S[3], axis=0), axis=1))]
        pl = np.r_[0, np.cumsum(np.hypot(np.diff([p[0] * .11 for p in prof]), np.diff([p[1] for p in prof])))]
        X, Y = np.meshgrid(l, pl)
        q = grid_quads(*X.shape)
        nn = normals(P, q)
        if (nn.reshape(S.shape)[3] * (S[3] - c)).sum() < 0:
            q = q[:, ::-1]
        self.add(Part("rim", "helmet", P, q, np.c_[X.ravel(), Y.ravel()], one_bone(len(P), w), "l", f=np.c_[X.ravel(), Y.ravel(), Y.ravel()], paint="rim"))
        # visor
        g = np.linspace(-1, 1, 25)
        aa, bb = np.meshgrid(g, g)
        m = np.maximum(np.abs(aa), np.abs(bb))
        x, y = warp(aa, bb)
        for nm, R, fl in (("visor", Ro - .0012, 1),):
            th, la = x * .975 * TH, L0 + y * .975 * LA
            P = (c + R * np.stack([-np.sin(th) * np.cos(la), np.sin(la), -np.cos(th) * np.cos(la)], -1)).reshape(-1, 3)
            q = face_out(P, grid_quads(25, 25), c)
            self.add(Part("visor", "visor", P, q, np.c_[aa.ravel(), bb.ravel()] * .05, one_bone(len(P), w), "c", N=unit(P - c), paint="visor", mat="visor", res=.1))
        # base ring and gasket
        rb = Ro * np.cos(np.radians(-44.5))
        yb = Ro * np.sin(np.radians(-44.5))
        fr = dict(o=c + [0, yb, 0], a=np.array([0, 1., 0]), L=1., d0=np.array([0, 0, -1.]), d1=np.cross([0, 1., 0], [0, 0, -1.]))
        pr = [(rb - .013, -.004), (rb - .001, -.0045), (rb + .0025, -.003), (rb + .0035, .000), (rb + .0045, .006), (rb + .0035, .009), (rb + .0008, .0095)]
        self.add(lathe("helmet_base", "helmet", fr, pr, w, "c", 64, paint="ring"))
        g = self.ring
        A = np.linspace(-np.pi, np.pi, 65)
        top, d = polar(fr, A, np.full(65, -.002), np.full(65, rb - .006))
        rf = self.rfr
        ang = np.arctan2(d @ rf["d1"], d @ rf["d0"])
        lo, _ = polar(rf, ang, np.full(65, .008), np.full(65, g["r"] - .0045))
        rows = []
        ss = np.linspace(0, 1, 25)
        for s in ss:
            rows.append(top * (1 - s) + lo * s + d * (.0045 * np.sin(s * np.pi * 7) ** 2 - .002))
        P = np.array(rows).reshape(-1, 3)
        X, Y = np.meshgrid(A * rb, ss * .08)
        q = face_out(P, grid_quads(*X.shape), c + [0, yb - .03, 0])
        s = np.repeat(ss, 65)[:, None]
        t = smooth(s, .0, 1.)
        W = one_bone(len(P), "head") * (1 - t) + one_bone(len(P), "spine_03") * t
        self.add(Part("gasket", "helmet", P, q, np.c_[X.ravel(), Y.ravel()], W, "c", f=np.c_[X.ravel(), Y.ravel(), s[:, 0]], paint="gaiter"))
        # hinge pods, brow lamp, rear valve box
        d = unit(np.array([-1., -.06, -.10]))
        o = c + d * (Ro - .004)
        fr = dict(o=o, a=d, L=1., d0=unit(np.cross(d, [0, 0, 1.])), d1=np.cross(d, unit(np.cross(d, [0, 0, 1.]))))
        self.add(lathe("pod", "helmet", fr, [(.036, -.004), (.036, .007), (.034, .0095), (.027, .0105), (.025, .0085), (.021, .0085), (.0195, .0125), (.012, .0135), (0, .0135)], w, "l", 36, paint="pod", disc=True))
        th, la = np.radians(47), np.radians(52)
        n_ = np.array([-np.sin(th) * np.cos(la), np.sin(la), -np.cos(th) * np.cos(la)])
        z = unit(np.array([-.12, .02, -1.])); y = unit(n_ - z * (n_ @ z)); M = np.stack([np.cross(y, z), y, z], 1)
        self.add(rbox("lamp", "helmet", c + n_ * (Ro + .007) + z * .004, M, (.036, .024, .046), .007, w, "l", "lamp", n=4))
        n_ = np.array([0, -.12, .993]); y = unit(np.array([0, 1., 0]) - n_ * n_[1]); M = np.stack([np.cross(y, n_), y, n_], 1)
        self.add(rbox("rear", "helmet", c + n_ * (Ro + .004), M, (.092, .062, .026), .009, w, "c", "rear", skip=("z-",), n=6, res=1.2))


def limb_xy(P, fr):
    """Distance along a limb frame (metres) and signed angle from its reference direction."""
    r = P - fr["o"]
    return r @ fr["a"], np.arctan2(r @ fr["d1"], r @ fr["d0"])


def ridge(x, pitch):
    """Rounded bellows ridges with tight valleys, 0..1."""
    return np.abs(np.cos(np.pi * x / pitch)) ** .7


# ------------------------------------------------------------------ atlas

RES = 2048
SS = int(os.environ.get("TL_SUIT_SS", "2"))       # texture supersampling


def atlas(parts):
    """Places every chart. Fills p.auv (0..1, v down) and p.draw; returns pixels per metre at 2048."""
    ch = {}
    for p in parts:
        p.auv = np.zeros_like(p.uv)
        p.key = {}
        for c in np.unique(p.chart):
            stem = "cloth" if p.name.startswith("cloth") else p.name
            if p.paint in ("buckle", "pouch", "flap") and "size" in p.info:
                stem = (p.paint,) + tuple(np.round(p.info["size"], 3))      # identical small parts share texels
            m = p.chart == c
            u = p.uv[m]
            r = ch.setdefault((stem, c), dict(own=[], lo=u.min(0), hi=u.max(0), res=p.res))
            r["lo"], r["hi"] = np.minimum(r["lo"], u.min(0)), np.maximum(r["hi"], u.max(0))
            r["own"].append((p, m))
    items = list(ch.values())
    for r in items:
        w = (r["hi"] - r["lo"]) * r["res"]
        r["rot"] = w[0] > w[1]
        r["wh"] = w[::-1] if r["rot"] else w

    def pack(d, pad=5):
        rect = [(int(np.ceil(r["wh"][0] * d)) + pad, int(np.ceil(r["wh"][1] * d)) + pad, i) for i, r in enumerate(items)]
        rect.sort(key=lambda a: (-a[1], -a[0]))
        sky = np.zeros(RES, int)
        pos = {}
        for w, h, i in rect:
            if w > RES:
                return None
            top = np.lib.stride_tricks.sliding_window_view(sky, w).max(1)
            x = int(top.argmin())
            y = top[x]
            if y + h > RES:
                return None
            sky[x:x + w] = y + h
            pos[i] = (x + pad / 2, y + pad / 2)
        return pos

    lo, hi = 200., 2500.
    for _ in range(18):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if pack(mid) else (lo, mid)
    pos = pack(lo)
    for i, r in enumerate(items):
        for j, (p, m) in enumerate(r["own"]):
            u = (p.uv[m] - r["lo"]) * r["res"] * lo
            u = u[:, ::-1] if r["rot"] else u
            p.auv[m] = (u + pos[i]) / RES
            if j == 0 or p.name == "cloth_ankle_l" or p.name in ("cloth_r", "cloth_ankle_r") and p.chart[m][0] < 2:
                p.key[p.chart[m][0]] = True
    for p in parts:
        p.draw = np.isin(p.chart[p.T[:, 0]], list(p.key))
    used = sum(np.prod(r["wh"]) for r in items) * lo * lo / RES ** 2
    log(f"atlas {len(items)} charts, {lo:.0f} px/m, boxes cover {used:.0%}")
    return lo


def raster(uv, T, res):
    """Triangle id and two barycentrics per texel (id -1 where empty)."""
    ids = np.full(res * res, -1, np.int32)
    ba = np.zeros((res * res, 2), np.float32)
    q = uv[T] * res - .5
    lo = np.maximum(np.ceil(q.min(1) - .01).astype(int), 0)
    hi = np.minimum(np.floor(q.max(1) + .01).astype(int), res - 1)
    n = np.maximum(hi - lo + 1, 0)
    cnt = n[:, 0] * n[:, 1]
    order = np.where(cnt > 0)[0]
    det = (q[:, 1, 0] - q[:, 0, 0]) * (q[:, 2, 1] - q[:, 0, 1]) - (q[:, 2, 0] - q[:, 0, 0]) * (q[:, 1, 1] - q[:, 0, 1])
    order = order[np.abs(det[order]) > 1e-9]
    cum = np.cumsum(cnt[order])
    start = 0
    while start < len(order):
        base = cum[start - 1] if start else 0
        end = max(np.searchsorted(cum, base + 8_000_000), start + 1)
        t = order[start:end]
        c = cnt[t]
        k = np.repeat(t, c)
        off = np.arange(c.sum()) - np.repeat(np.cumsum(c) - c, c)
        x = lo[k, 0] + off % n[k, 0]
        y = lo[k, 1] + off // n[k, 0]
        a = q[k]
        dx, dy = x - a[:, 0, 0], y - a[:, 0, 1]
        e1, e2 = a[:, 1] - a[:, 0], a[:, 2] - a[:, 0]
        b1 = (dx * e2[:, 1] - e2[:, 0] * dy) / det[k]
        b2 = (e1[:, 0] * dy - dx * e1[:, 1]) / det[k]
        ok = (b1 >= -1e-3) & (b2 >= -1e-3) & (b1 + b2 <= 1.001)
        i = y[ok] * res + x[ok]
        ids[i] = k[ok]
        ba[i] = np.stack([b1[ok], b2[ok]], 1)
        start = end
    return ids, ba


def lerp3(v, T, ids, ba):
    t = T[ids]
    return (v[t[:, 0]] * (1 - ba[:, :1] - ba[:, 1:]) + v[t[:, 1]] * ba[:, :1] + v[t[:, 2]] * ba[:, 1:]).astype(np.float32)


# ------------------------------------------------------------------ paint

def rgb(h):
    h = h.lstrip("#")
    return np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)], np.float32) / 255


DRAY, GREEN, TILE, STRIPE = rgb("#E4DDD2"), rgb("#1F4A38"), rgb("#6B655E"), rgb("#C6482A")
SUITG, FABRIC, WEB, RUBBER, STEEL, DUST = rgb("#86857F"), rgb("#4A4B49"), rgb("#55554F"), rgb("#29292A"), rgb("#A9A8A4"), rgb("#9A8B74")
PRIMER = rgb("#77746D")


def noise(P, f, seed=0):
    """Value noise in 3D, 0..1, f in cycles per metre."""
    p = np.asarray(P, np.float32) * f + 100.
    i = np.floor(p).astype(np.int32)
    t = p - i
    t = t * t * (3 - 2 * t)
    out = np.zeros(len(p), np.float32)
    for c in range(8):
        o = np.array([c & 1, c >> 1 & 1, c >> 2 & 1])
        k = i + o
        h = (k[:, 0].astype(np.uint32) * np.uint32(374761393) + k[:, 1].astype(np.uint32) * np.uint32(668265263) + k[:, 2].astype(np.uint32) * np.uint32(2147483647) + np.uint32(seed * 7919 + 13))
        h = (h ^ (h >> np.uint32(13))) * np.uint32(1274126177)
        h = (h ^ (h >> np.uint32(16))) & np.uint32(0xffff)
        w = np.where(o[0], t[:, 0], 1 - t[:, 0]) * np.where(o[1], t[:, 1], 1 - t[:, 1]) * np.where(o[2], t[:, 2], 1 - t[:, 2])
        out += w * h.astype(np.float32) / 65535
    return out


def fbm(P, f, n=3, seed=0):
    return sum(noise(P, f * 2 ** i, seed + i) * .5 ** i for i in range(n)) / sum(.5 ** i for i in range(n))


_font = {}


def font(size):
    from PIL import ImageFont
    f = f"{CACHE}/Barlow-Bold.ttf"      # SIL OFL; only its rendered letters reach the texture
    if not os.path.exists(f):
        os.makedirs(CACHE, exist_ok=True)
        urllib.request.urlretrieve("https://raw.githubusercontent.com/google/fonts/main/ofl/barlow/Barlow-Bold.ttf", f)
    return _font.setdefault(size, ImageFont.truetype(f, size))


def text(x, y, s, cx, cy, h):
    """Coverage 0..1 of a centred text line of cap height h metres; x right, y up."""
    from PIL import Image, ImageDraw
    fo = font(90)
    b = fo.getbbox(s)
    im = Image.new("L", (b[2] + 20, 120))
    ImageDraw.Draw(im).text((10, 10), s, fill=255, font=fo)
    a = np.asarray(im, np.float32) / 255
    rows = np.where(a.max(1) > .5)[0]
    m = 63 / h                              # Barlow caps are 0.7 em
    u, v = (x - cx) * m + im.width / 2, (rows[0] + rows[-1]) / 2 - (y - cy) * m
    ok = (u > 0) & (v > 0) & (u < im.width - 1) & (v < 119)
    out = np.zeros(len(x), np.float32)
    out[ok] = a[v[ok].astype(int), u[ok].astype(int)]
    return out


class Paint:
    """Texel arrays of one part while it is being painted."""

    def __init__(s, n, base, rough, metal=0.):
        s.c = np.tile(np.asarray(base, np.float32), (n, 1))
        s.r = np.full(n, rough, np.float32)
        s.m = np.full(n, metal, np.float32)
        s.h = np.zeros(n, np.float32)

    def over(s, a, col=None, r=None, m=None):
        a = np.clip(np.asarray(a, np.float32), 0, 1)
        if col is not None:
            s.c += (np.asarray(col, np.float32) - s.c) * a[:, None]
        if r is not None:
            s.r += (r - s.r) * a
        if m is not None:
            s.m += (m - s.m) * a

    def seam(s, d, along, w=.0011, deep=.0007, stitch=.0040, both=True, thread=(.62, .61, .57)):
        """A sewn seam: pinched groove, puckers and a row of stitches each side."""
        d = np.asarray(d, np.float32)
        near = np.exp(-(d / .008) ** 2)
        s.h -= deep * np.exp(-(d / w) ** 2)
        s.h += .00035 * near * np.sin(along * 2 * np.pi / .011 + np.sin(along * 90))
        s.over(.45 * np.exp(-(d / w) ** 2), s.c * .5)
        for k in ((-1, 1) if both else (1,)):
            q = np.abs(d - k * stitch)
            a = (q < .0006) & ((along / .0046) % 1 < .64)
            s.h += np.where(a, .0004, 0) - .0003 * np.exp(-(q / .0014) ** 2)
            s.over(a * .45, thread, .8)

    def line(s, d, w=.0010, deep=.0010, dirt=.55):
        """Panel gap with dust in it."""
        a = np.exp(-(np.asarray(d) / w) ** 4)
        s.h -= deep * a
        s.over(a * dirt, (.20, .18, .155), .85, 0)

    def bolts(s, x, y, pts, r=.0042, metal=True):
        for px, py in pts:
            d = np.hypot(x - px, y - py)
            near = d < r * 2
            if not near.any():
                continue
            s.h += .0011 * smooth(-d, -r, -r * .8) - .0014 * smooth(-d, -r * .5, -r * .42) - .0005 * np.exp(-((d - r * 1.15) / .0006) ** 2)
            s.over(d < r, STEEL * .9, .42, 1.)
            s.over(d < r * .45, (.1, .1, .1), .8, 0)
            s.over(np.exp(-((d - r * 1.2) / .0010) ** 2) * .6, (.27, .24, .2), .85, 0)

    def wear(s, P, e, ao, hands=0., low=0., chips=1.):
        """Painted metal: dust in seams, polish, scratches, then a few chips to primer."""
        n1, n2 = fbm(P, 9, 3, 5), noise(P, 260, 9)
        s.over((1 - smooth(ao, .35, .8)) * .45, s.c * .62 + DUST * .12, .75)
        s.r += (n1 - .5) * .16 - .10 * hands * smooth(n1, .4, .7)
        s.c *= (1 + (fbm(P, 4, 2, 31) - .5) * .07)[:, None]
        s.over(smooth(n1, .50, .78) * .20, DUST * .95, .7)
        # handling grime near edges, chips on the edge itself
        s.over(np.exp(-np.maximum(e, 0) / .006) * (.10 + .15 * hands) * smooth(n1, .35, .65), (.42, .38, .33), .6)
        q = fbm(P, 95, 2, 17) + .10 * (n2 - .5)
        lim = .80 - .075 * chips * (.35 + hands * .4 + low * .5)
        chip = (q > lim + np.clip(np.maximum(e, 0) - .0012, 0, 1) * 55) & (np.abs(e) < .010)
        s.h -= np.where(chip, .00025, 0)
        s.over(chip, PRIMER, .7, 0.)
        core = chip & (q > lim + .035 + np.clip(np.maximum(e, 0) - .0006, 0, 1) * 70)
        s.over(core, STEEL * .8, .42, .9)


def fit_pts(o, inset, n, phase=0.):
    """n points evenly round an outline, inset toward its centre."""
    o = np.asarray(o)
    c = o.mean(0)
    i = ((np.arange(n) + phase) / n * len(o)).astype(int) % len(o)
    v = o[i] - c
    return c + v * (1 - inset / np.linalg.norm(v, axis=1, keepdims=True))


def creases(q, amount, seed):
    """Height of sharp little wrinkles that run round a limb. q: along the limb, then two coordinates across it;
    amount 0..1 says where the cloth is worked."""
    q = np.asarray(q) * [1, 1, 1]
    q = np.c_[q[:, 0] * 58 + 1.8 * noise(q, 13, seed + 5), q[:, 1] * 12, q[:, 2] * 12]
    a = 1 - np.abs(2 * fbm(q, 1, 2, seed) - 1)
    b = 1 - np.abs(2 * fbm(q * [2.3, 1.9, 1.9], 1, 2, seed + 3) - 1)
    return amount * (.0010 * smooth(a, .70, 1.) + .0005 * smooth(b, .75, 1.))


def paint_suit(p, P, uv, f, ch, ao, s):
    """The pressure layer: canvas with pleated joints, felled seams, wear where straps and plates rub."""
    n, J, B = len(P), s.J, p.texB
    valley, pleat = f[:, 1], f[:, 2]
    t = Paint(n, SUITG, .86)
    arm, leg = np.isin(ch, (2, 3)), np.isin(ch, (4, 5))
    tor = ~(arm | leg)
    ground = np.clip((J["calf_l"][1] + .12 - B[:, 1]) / .5, 0, 1) * leg
    fa, fl = s.arm_frames("l"), s.leg_frames("l")
    b = B * np.where(B[:, :1] > 0, [-1, 1, 1], 1)
    joint = smooth(pleat, .30, .36)
    t.over(joint * .92, FABRIC, .80)
    wy = J["spine_01"][1] + .035
    side = b[:, 2] - np.interp(b[:, 1], [J["thigh_l"][1], J["upperarm_l"][1]], [J["thigh_l"][2], J["upperarm_l"][2]])
    out = -1 if fl["thigh"]["d1"][0] > 0 else 1

    def rub(q, v, wd):
        """What a strap leaves on the cloth: dirt packed along its edge, pale polish beside it."""
        e = np.abs(v) - wd / 2
        q.over(np.exp(-(np.maximum(e, 0) / .0022) ** 1.2) * .55, SUITG * .42, .92)
        q.over(np.exp(-((e - .0065) / .003) ** 2) * .16, (.70, .69, .65), .80)
    if arm.any():
        q, m = Paint(arm.sum(), SUITG, .86), arm
        q.c, q.r = t.c[m], t.r[m]
        su, tu = limb_xy(b[m], fa["upper"]); sl, tl = limb_xy(b[m], fa["lower"])
        U = fa["upper"]["L"]
        up = su < U
        al = np.where(up, su, U + np.maximum(sl, 0))
        k = smooth(al, U - .05, U + .05)
        th = np.arctan2((1 - k) * np.sin(tu) + k * np.sin(tl), (1 - k) * np.cos(tu) + k * np.cos(tl))
        q.h += creases(np.c_[al, np.cos(th) * .055, np.sin(th) * .055], .55 * np.exp(-((al - U) / .10) ** 2) * smooth(-np.cos(th), -.1, .5) + .30 * np.exp(-((al - .06) / .05) ** 2) + .16, 51) * (1 - joint[m])
        q.over(np.abs(al - .181) < .009, GREEN, .8)         # green tape round the arm under the shoulder pleats
        for a in (.0855, .1645, .1955, U - .074, U + .068):
            q.seam(al - a, th * .058)
        q.seam(np.where(np.abs(al - U) < .072, (np.abs(th) - 1.62) * .055, 1), al, both=False)
        q.seam((np.abs(th) - 1.95) * .055, al)
        for nm in ("fore_s1", "fore_s2"):
            rub(q, np.where(up, 1, sl - STRAPS[nm][2]), STRAPS[nm][3])
        t.c[m], t.r[m], t.h[m] = q.c, q.r, q.h
    if leg.any():
        q, m = Paint(leg.sum(), SUITG, .86), leg
        q.c, q.r = t.c[m], t.r[m]
        st, tt = limb_xy(b[m], fl["thigh"]); sc, tc = limb_xy(b[m], fl["calf"])
        K = fl["thigh"]["L"]
        up = st < K
        al = np.where(up, st, K + np.maximum(sc, 0))
        k = smooth(al, K - .07, K + .07)
        th = np.arctan2((1 - k) * np.sin(tt) + k * np.sin(tc), (1 - k) * np.cos(tt) + k * np.cos(tc))
        r = .088 + (.066 - .088) * k
        q.h += creases(np.c_[al, np.cos(th) * .08, np.sin(th) * .08], .70 * np.exp(-((al - K) / .09) ** 2) * smooth(-np.cos(th), -.1, .5) + .45 * np.exp(-((al - .06) / .07) ** 2) + .14, 61) * (1 - joint[m])
        z = np.array([0, 0, 1.])                    # outseam with a green tape beside it, up to the belt
        across = lambda fr, x: (b[m] - fr["o"]) @ z - x * fr["a"][2]
        hip = np.where(st < 0, side[m], across(fl["thigh"], st))
        d = hip * (1 - k) + across(fl["calf"], sc) * k
        d = np.where(np.abs(th * out - np.pi / 2) < .9, d, 1)
        q.over(np.abs(d - .013) < .0065, GREEN, .8)
        for a in (.0068, .0192):
            q.seam(np.where(joint[m] > .5, 1, d - a), al, w=.0006, deep=.0003, stitch=.0012 * (1 if a < .01 else -1), both=False)
        q.seam(d, al)
        q.seam((th * out + np.pi / 2) * r, al)
        q.seam(np.where(np.abs(al - K) < .084, (np.abs(th) - 1.66) * r, 1), al, both=False)
        for a in (K - .0905, K + .0905):
            q.seam(al - a, th * r)
        for nm in ("thigh_s1", "thigh_s2"):
            rub(q, np.where(up, st - STRAPS[nm][2], 1), STRAPS[nm][3])
        for nm in ("shin_s1", "shin_s2"):
            rub(q, np.where(up, 1, sc - STRAPS[nm][2]), STRAPS[nm][3])
        t.c[m], t.r[m], t.h[m] = q.c, q.r, q.h
    if tor.any():
        q, m = Paint(tor.sum(), SUITG, .86), tor
        q.c, q.r = t.c[m], t.r[m]
        a = b[m]
        full = B[m]
        q.h += creases(full[:, [1, 0, 2]], .60 * np.exp(-((a[:, 1] - wy - .06) / .045) ** 2) + .30 * np.exp(-((a[:, 1] - wy + .16) / .07) ** 2) + .12, 71)
        for y in (wy - .056, wy + .060, wy + .155):
            q.seam(a[:, 1] - y, full[:, 0] + full[:, 2])
        q.seam(a[:, 0], a[:, 1])
        q.seam(np.abs(a[:, 0]) - .118 - .05 * smooth(a[:, 1], wy, wy + .3), a[:, 1])
        low = a[:, 1] < wy
        fr = fl["thigh"]
        st = limb_xy(a, fr)[0]
        d = np.where(st < 0, side[m], a[:, 2] - fr["o"][2] - st * fr["a"][2])
        d = np.where(low & (np.abs(a[:, 0]) > .08), d, 1)
        q.over(np.abs(d - .013) < .0065, GREEN, .8)
        q.seam(d, a[:, 1])
        t.c[m], t.r[m], t.h[m] = q.c, q.r, q.h
    # canvas: two sets of threads over and under each other
    pitch = .0021
    u, v = uv[:, 0] / pitch * np.pi, uv[:, 1] / pitch * np.pi
    over = np.sin(u + v) * np.sin(u - v)
    t.h += .00010 * over * (1 - .5 * joint)
    grain, n1, mid = noise(P, 900, 3), fbm(P, 7, 3, 2), noise(P, 330, 8)
    t.c *= (1 + .07 * over + (n1 - .5) * .10 + (grain - .5) * .10 + (mid - .5) * .06)[:, None]
    t.h += (grain - .5) * .00010
    # pleats: grime down in the valleys, polish on the crests
    t.over(smooth(valley, .45, .95) * .60, FABRIC * .42, .95)
    t.over(joint * smooth(valley, .22, .02) * (.14 + .22 * smooth(fbm(P, 34, 3, 12), .45, .7)), (.46, .46, .44), .70)
    t.over((1 - smooth(ao, .55, .92)) * .22, SUITG * .5, .92)
    # wear: rubbed pale in small ragged patches, a few old spots
    rag = smooth(fbm(P, 42, 4, 19), .60, .72) * smooth(fbm(P, 8, 2, 29), .45, .62)
    t.over(rag * .16 * (1 - joint), (.72, .71, .68), .90)
    spot = smooth(fbm(P, 70, 3, 83), .70, .76) * smooth(fbm(P, 6, 2, 84), .52, .62)
    t.over(spot * .10, SUITG * .50, .80)
    # dust climbs from the ground, caught in the threads
    t.over(ground * (.08 + .50 * smooth(fbm(P, 26, 4, 6), .46, .66)) * (.75 + .25 * over) * .62, DUST, .95)
    return t


def paint_part(p, P, N, f, uv, ch, ao, s):
    """Colour, roughness, metal and height for the texels of one part. `s` is the canonical Suit."""
    x, y, e = f[:, 0], f[:, 1], f[:, 2]
    k, J, n = p.paint, s.J, len(P)
    grain = noise(P, 900, 3)
    if k == "cloth":
        if s.fitted:
            return paint_suit(p, P, uv, f, ch, ao, s)
        t = Paint(n, SUITG, .86)
        B = p.texB
        bell, limb = x, np.isin(ch, (2, 3, 4, 5))
        dark = smooth(bell, .0003, .0012)
        arm, leg = np.isin(ch, (2, 3)), np.isin(ch, (4, 5))
        ground = np.clip((J["calf_l"][1] + .12 - B[:, 1]) / .5, 0, 1) * leg
        fa, fl = s.arm_frames("l"), s.leg_frames("l")
        if arm.any():
            b = B[arm] * np.where(B[arm, :1] > 0, [-1, 1, 1], 1)
            su, tu = limb_xy(b, fa["upper"])
            sl, tl = limb_xy(b, fa["lower"])
            up = su < fa["upper"]["L"]
            al = np.where(up, su, fa["upper"]["L"] + np.maximum(sl, 0))
            th = np.where(up, tu, tl)
            q = Paint(arm.sum(), SUITG, .86)
            q.over(dark[arm] * .85, FABRIC, .8)
            U = fa["upper"]["L"]
            # green tape round the arm under the shoulder bellows
            q.over(np.abs(al - .181) < .009, GREEN, .8)
            for a in (.0845, .1665, .1955, U - .072, U + .062):
                q.seam(al - a, th * .058)
            q.seam((np.abs(th) - 1.95) * .055, al)
            t.c[arm], t.r[arm], t.h[arm] = q.c, q.r, q.h
        if leg.any():
            b = B[leg] * np.where(B[leg, :1] > 0, [-1, 1, 1], 1)
            st, tt = limb_xy(b, fl["thigh"])
            sc, tc = limb_xy(b, fl["calf"])
            up = st < fl["thigh"]["L"]
            K = fl["thigh"]["L"]
            al, th = np.where(up, st, K + np.maximum(sc, 0)), np.where(up, tt, tc)
            q = Paint(leg.sum(), SUITG, .86)
            q.over(dark[leg] * .85, FABRIC, .8)
            r = np.where(up, .088, .066)
            out = -1 if fl["thigh"]["d1"][0] > 0 else 1
            d = (th * out - np.pi / 2) * r             # outseam with a green tape beside it
            q.over((np.abs(d - .013) < .0065) & (al > .02), GREEN, .8)
            q.seam(d, al)
            q.seam((th * out + np.pi / 2) * r, al)
            for a in (K - .0885, K + .0885, .118):
                q.seam(al - a, th * r)
            # double-layer seat and inside leg
            t.c[leg], t.r[leg], t.h[leg] = q.c, q.r, q.h
        tor = ~limb
        if tor.any():
            b = B[tor]
            q = Paint(tor.sum(), SUITG, .86)
            wy = J["spine_01"][1] + .035
            for a in (wy - .035, wy + .035, wy + .155):
                q.seam(b[:, 1] - a, b[:, 0])
            q.seam((b[:, 0]) * 1.0, b[:, 1])
            q.seam((np.abs(b[:, 0]) - .118 - .05 * smooth(b[:, 1], wy, wy + .3)) * 1.0, b[:, 1])
            t.c[tor], t.r[tor], t.h[tor] = q.c, q.r, q.h
        n1 = fbm(P, 7, 3, 2)
        t.c *= (1 + (n1 - .5) * .16 + (grain - .5) * .10 + (noise(P, 330, 8) - .5) * .06)[:, None]
        t.h += (grain - .5) * .00022 + (noise(P, 330, 8) - .5) * .00012
        # folds hold dust and grey; crests are rubbed lighter
        t.over((1 - smooth(ao, .45, .9)) * .30, SUITG * .55 + DUST * .1, .92)
        t.over(smooth(ao, .90, 1.0) * .08, (.72, .71, .68))
        t.over(ground * (.18 + .55 * smooth(n1, .42, .7)) * .62, DUST, .95)
        return t
    if k == "plate":
        t = Paint(n, DRAY * .96, .52)
        o = p.info["outline"]
        low = {"shin": 1., "thigh": .4, "forearm": .5}.get(p.name, .15)
        if p.name == "chest":
            t.over((y < .083) & (e > .0085), GREEN, .5)
            t.line(y - .083)
            t.line(np.where(y > .083, e - .0135, 1))
            t.bolts(x, y, [(-.116, .225), (.116, .225), (-.128, .165), (.128, .165), (-.118, .100), (.118, .100)])
            t.over(text(x, y, "DRAY & SONS", 0, .066, .0095) * .92, DRAY, .5)
            t.over(text(x, y, "PS-2", -.060, .212, .0105) * .9, GREEN, .55)
            t.over((np.abs(y - .202) < .0009) & (np.abs(x + .060) < .030), STRIPE, .5)
            t.over(text(x, y, "O2 IN", -.066, .161, .0068) * .85, TILE * .6, .6)
            d = np.hypot(x + .066, y - .118)
            t.over(np.abs(d - .034) < .0014, STRIPE, .5)
        elif p.name == "shoulder":
            t.over((y > .078) & (y < .092), GREEN, .5)
            t.line(e - .0125)
            t.bolts(x, y, [(-.058, .012), (.058, .012)])
        else:
            t.line(e - .0105)
            c = o.mean(0)
            t.bolts(x, y, fit_pts(o, .0195, 4, .5), .0038)
            if p.name == "thigh":
                t.line(np.where(e > .0105, y - (c[1] + .045), 1))
        t.wear(P, e, ao, hands=.6 if p.name in ("chest", "forearm") else .3, low=low)
        if low >= .5:                     # knocks: short scratches along the limb
            sc = noise(np.c_[x * 900, y * 45, x * 0], 1, 41) * smooth(fbm(P, 22, 2, 44), .55, .7)
            t.over((sc > .80) * .6, DRAY * .72, .68)
            t.over((1 - smooth(P[:, 1], .18, .50)) * .30 * smooth(fbm(P, 14, 3, 4), .35, .65), DUST, .85)
        return t
    if k in ("ring", "clamp", "buckle"):
        t = Paint(n, STEEL if k == "ring" else rgb("#5B5C5B"), .36 if k == "ring" else .48, 1. if k == "ring" else .85)
        br = noise(np.c_[x * 30, e * 2500, x * 0], 1, 6) if k == "ring" else noise(P, 700, 6)
        t.r += (br - .5) * .16
        t.c *= (1 + (br - .5) * .10 + (fbm(P, 30, 2, 12) - .5) * .14)[:, None]
        if p.info.get("neck") and p.name == "ring_out":
            a = np.arctan2(np.sin(x / .1405), np.cos(x / .1405))
            band = np.abs(e - np.median(e)) < .1
            t.over((np.abs(a) < .035) & band & (y > -.005), STRIPE, .5, 0.)          # alignment mark
            tick = (np.abs((np.degrees(a) / 10 + .5) % 1 - .5) < .035) & (y < -.0005) & (y > -.0055)
            t.over(tick, (.12, .12, .12), .7, 0.)
            t.h -= np.where(tick, .0004, 0)
        t.over((1 - smooth(ao, .35, .85)) * .75, (.20, .185, .165), .8, .1)
        if k == "buckle":
            t.over(np.exp(-np.maximum(e, 0) / .0018) * smooth(noise(P, 160, 3), .35, .6) * .8, STEEL, .35, 1.)
            t.line(e - .0052, .0006, .0008)
        return t
    if k == "web":
        t = Paint(n, WEB, .88)
        rib = np.sin(y * 2 * np.pi / .0032) * np.cos(x * 2 * np.pi / .006)
        t.h += .00016 * rib
        t.c *= (1 + .07 * rib + (grain - .5) * .16 + (fbm(P, 20, 2, 7) - .5) * .2)[:, None]
        for sg in (-1, 1):
            q = np.abs(x - sg * (p.info["width"] / 2 - .0050))
            a = (q < .0007) & ((y / .006) % 1 < .62)
            t.over(a * .85, (.60, .59, .55), .75)
            t.h += np.where(a, .0003, 0)
        if p.name in ("strap", "belt", "belt_end"):
            t.over(np.abs(x) < .0028, GREEN * 1.15, .85)
        t.over(np.exp(-np.maximum(e, 0) / .0015) * .3, (.50, .49, .45), .92)
        t.over((1 - smooth(ao, .4, .85)) * .4, (.17, .155, .135), .92)
        if p.mesh == "boots":
            t.over(.35 * smooth(fbm(P, 24, 3, 3), .4, .7), DUST, .95)
        return t
    if k == "pad":
        t = Paint(n, FABRIC * 1.05, .84)
        a = x / .06
        t.seam((np.abs((a / (np.pi / 4)) % 1 - .5) - .0) * .047, e, both=False, stitch=.004)
        t.h += (grain - .5) * .0002
        t.over((1 - smooth(ao, .4, .85)) * .4, (.15, .14, .12), .92)
        t.over(.25 * smooth(fbm(P, 24, 3, 3), .4, .7), DUST, .95)
        return t
    if k == "boot":
        t = Paint(n, rgb("#4B4741"), .62)
        z, h = x, y                         # fore-aft from the ankle, height
        cap = h - .055 - (z + .125) * .9
        toe = (z < -.118) & (h < .075)
        heel = -(np.hypot(z - .045, (h - .012) * .8) - .066)
        t.h += .0012 * smooth(-(z + .128 + .25 * np.maximum(h - .03, 0)), -.001, .001) * (h < .1)
        t.h += .0012 * smooth(heel, -.001, .001)
        t.over(smooth(-(z + .128 + .25 * np.maximum(h - .03, 0)), -.001, .001) * (h < .1), RUBBER * 1.35, .72)
        t.over(smooth(heel, -.001, .001), RUBBER * 1.35, .72)
        t.seam(np.where(h < .1, z + .124 + .25 * np.maximum(h - .03, 0), 1), h, stitch=.0035, both=True, thread=(.45, .43, .38))
        t.seam(np.where(np.abs(heel) < .02, heel + .004, 1), z + h, stitch=.0035, both=False, thread=(.45, .43, .38))
        t.seam(h - .166, np.arctan2(e, -z) * .06, thread=(.45, .43, .38))
        lea = fbm(P, 210, 2, 14)
        t.h += (lea - .5) * .00035
        t.c *= (1 + (lea - .5) * .2 + (fbm(P, 12, 3, 6) - .5) * .22)[:, None]
        # flex creases across the ball
        cr = np.exp(-((z + .095) / .022) ** 2) * (h > .025) * (h < .11)
        t.h -= .0009 * cr * np.abs(np.sin((z + .3 * noise(P, 40, 2) * .02) * 2 * np.pi / .011)) ** 6
        sc = smooth(fbm(P, 60, 3, 15), .55, .72) * smooth(-(z + .10), .0, .06)
        t.over(sc * .28, rgb("#7B766D"), .85)
        if s.fitted:            # scuffs with an edge to them, and mud dried in the grain
            fine = fbm(P, 150, 3, 77)
            t.over(smooth(fine, .60, .68) * smooth(fbm(P, 30, 2, 78), .48, .62) * .30, rgb("#8C867A"), .88)
            t.over(smooth(-lea, -.42, -.30) * .30, rgb("#2B2824"), .80)
        t.over((1 - smooth(h, .02, .15)) * (.12 + .5 * smooth(fbm(P, 26, 3, 3), .42, .72)) * .62, DUST, .95)
        t.over((1 - smooth(ao, .4, .85)) * .35, (.17, .155, .13), .92)
        return t
    if k == "sole":
        t = Paint(n, RUBBER, .86)
        bot = ch == 1
        z = np.where(bot, y, 0)
        lug = np.minimum(np.abs((z / .019 + np.abs(x) / .05) % 1 - .5) * 2, 1)
        t.h += np.where(bot, .0028 * smooth(lug, .28, .42), 0)
        rib = np.abs((x / .0125) % 1 - .5) * 2
        side = ~bot & (e < -.002) & (e > -.0165)
        t.h += np.where(side, .0016 * smooth(rib, .25, .45), 0)
        t.over(~bot & (e > .0005) & (e < .0033), rgb("#6E6A62"), .85)
        t.over(.16 + .42 * smooth(fbm(P, 30, 3, 5), .38, .68), DUST * .85, .96)
        return t
    if k == "glove":
        g = p.texM
        dj, back, tip, knk, tw = g.T
        t = Paint(n, FABRIC * 1.12, .84)
        palm = smooth(-back, .05, .25)
        cuff = tw < 1.045
        t.c *= (1 + (grain - .5) * .2 + (fbm(P, 40, 2, 5) - .5) * .16)[:, None]
        t.h += (grain - .5) * .0002
        hand = ~cuff
        grip = palm * hand
        u2, v2 = uv[:, 0] / .0042, uv[:, 1] / .0042 * 1.1547
        dots = np.hypot((u2 + .5 * (np.floor(v2) % 2)) % 1 - .5, (v2 % 1 - .5) * .9)
        t.over(grip, RUBBER * 1.25, .70)
        t.h += grip * .00055 * smooth(-dots, -.36, -.24)
        t.over(tip * hand, rgb("#6A665F"), .72)
        t.h += .0006 * smooth(tip, .3, .7)
        sm = np.abs(back) / .9 * .012                       # side seam of each finger
        near = np.exp(-(back / .07) ** 2) * hand
        t.h -= .0006 * near
        t.over(near * .5, FABRIC * .45, .9)
        gu = smooth(-knk, -.0160, -.0150) * smooth(back, .2, .5)
        t.over(gu, TILE * .95, .55)
        t.h -= .0007 * np.exp(-((knk - .0165) / .0008) ** 2) * (back > .2)
        t.over((np.abs(tw - 1.052) < .007) & (back > -2), GREEN, .8)
        t.seam((tw - 1.075) * .29, np.arctan2(P[:, 0], P[:, 2]) * .04 + P[:, 1], both=False)
        t.over(cuff, FABRIC * .85, .85)
        t.over(grip * smooth(fbm(P, 55, 3, 9), .5, .75) * .35, rgb("#6B675F"), .62)
        t.over((1 - smooth(ao, .35, .8)) * .4, (.12, .115, .105), .92)
        return t
    if k == "shell":
        t = Paint(n, rgb("#E6E2DA"), .36)
        ax = np.abs(x)
        t.over(ax < .0185, STRIPE, .38)
        t.over(np.abs(ax - .0235) < .0011, GREEN, .4)
        c = p.info["center"]
        q = P - c
        t.line(np.where(q[:, 2] > -.03, y - .046, 1), .0009, .0009)
        t.line(np.where(e > .0, e - .0125, 1), .0009, .0008)
        t.over((y < .010), GREEN, .42)
        a = np.arctan2(-q[:, 0], -q[:, 2])
        t.bolts(a * .13, y, [(v, .028) for v in np.radians([74, 100, 126, 152])], .0034)
        t.wear(P, np.where(y < .006, y, .02), ao, hands=.5, chips=.8)
        sc = noise(np.c_[a * 40 + y * 60, y * 900, x * 0], 1, 21) * smooth(fbm(P, 16, 2, 23), .55, .72)
        t.over((sc > .82) * .35, DRAY * .8, .6)
        t.over(smooth(q[:, 1], .02, .15) * .10 * smooth(fbm(P, 12, 3, 8), .4, .7), DUST, .7)
        return t
    if k == "lining":
        t = Paint(n, rgb("#33362F"), .92)
        t.h -= .0015 * np.exp(-((np.abs((uv[:, 0] / .035) % 1 - .5) - .5) * .035 / .002) ** 2)
        return t
    if k == "rim":
        t = Paint(n, RUBBER * 1.15, .58)
        t.over((1 - smooth(ao, .35, .8)) * .3, DUST * .6, .9)
        t.over(fbm(P, 60, 2, 3) * .12, DUST, .8)
        return t
    if k == "gaiter":
        t = Paint(n, FABRIC * .82, .84)
        t.c *= (1 + (grain - .5) * .2 + (fbm(P, 25, 2, 5) - .5) * .16)[:, None]
        t.h += (grain - .5) * .0002
        t.over((1 - smooth(ao, .4, .85)) * .35, (.12, .115, .105), .92)
        if p.name == "yoke":
            t.seam((e - .985) * .06, x, both=False, stitch=.003)
        return t
    if k == "liner":
        t = Paint(n, rgb("#3A403B"), .93)
        rib = np.sin(x * 2 * np.pi / .0036)
        t.h += .00028 * rib
        t.c *= (1 + .10 * rib + (grain - .5) * .18)[:, None]
        t.seam((e - .86) * .085, x, both=False, thread=(.40, .43, .39))
        return t
    if k in ("box", "lid", "low", "rear", "module", "dark"):
        base, r = dict(box=(DRAY, .5), lid=(DRAY, .5), low=(GREEN, .5), rear=(rgb("#4F504E"), .55), module=(rgb("#53544F"), .5), dark=(rgb("#3C3D3C"), .6))[k]
        t = Paint(n, base, r)
        w, h, d = p.info["size"]
        rearf, front = ch == 5, ch == 4
        side = ch < 2
        if k == "box":
            t.line(np.where(rearf | side, e - .0205, 1), .0011, .0012)
            v = rearf & (np.abs(x) < .085) & (y > .075) & (y < .125)       # louvres
            sl = np.abs((y / .0085) % 1 - .5) * 2
            t.h -= np.where(v, .0026 * smooth(sl, .3, .55), 0)
            t.over(v & (sl > .5), (.09, .09, .085), .85)
            t.over(np.where(rearf, text(x, y, "DRAY & SONS", 0, .030, .0165), 0) * .95, GREEN, .5)
            t.over(rearf & (np.abs(y - .010) < .0016) & (np.abs(x) < .082), STRIPE, .5)
            for i, sx in enumerate(("LIFE SUPPORT 6 H", "CHECK SEALS")):
                t.over(np.where(rearf, text(x, y, sx, 0, -.005 - i * .0125, .0072), 0) * .85, TILE * .75, .6)
            t.line(np.where(rearf & (np.abs(x) < .118), y + .034, 1), .0010, .0012)
            t.bolts(np.where(rearf, x, 9), y, [(a * (w / 2 - .034), b_) for a in (-1, 1) for b_ in (h / 2 - .115, .0, -h / 2 + .03)])
            tab = rearf & (np.abs(np.abs(x) - .075) < .020) & (np.abs(y + .075) < .012)
            t.over(tab, STRIPE, .5)
            t.over(np.where(rearf, text(np.abs(x) * 0 + x - .075 * np.sign(x), y, "PULL", 0, -.075, .0085), 0), DRAY, .5)
            t.line(np.where(rearf & (np.abs(np.abs(x) - .075) < .0215), np.maximum(np.abs(np.abs(x) - .075) - .0205, np.abs(y + .075) - .0125), 1), .0009, .001)
        if k == "lid":
            t.line(np.where(rearf | side, y + h / 2 - .012, 1), .0011, .0012)
            t.over((np.abs(y - .004) < .0055) & (rearf | side | front), STRIPE, .5)
            t.bolts(np.where(rearf, x, 9), y, [(a * .125, -.016) for a in (-1, 1)])
        if k == "low":
            v = rearf & (np.abs(x) < .085) & (np.abs(y) < .026)
            sl = np.abs((x / .010) % 1 - .5) * 2
            t.h -= np.where(v, .0024 * smooth(sl, .3, .55), 0)
            t.over(v & (sl > .5), (.05, .06, .055), .85)
            t.line(np.where(rearf, e - .013, 1))
        if k == "rear":
            v = rearf & (np.abs(x) < .032) & (np.abs(y) < .016)
            q = np.hypot((x / .0065) % 1 - .5, (y / .0065) % 1 - .5)
            t.over(v & (q < .3), (.03, .03, .03), .9)
            t.h -= np.where(v & (q < .3), .0015, 0)
        if k == "module":
            t.line(np.where(rearf, e - .0058, 1), .0007, .0008)
            bez = rearf & (np.abs(x) < .041) & (np.abs(y - .006) < .027)
            t.over(bez, (.045, .045, .045), .4)
            t.h -= np.where(bez, .0012, 0)
        t.wear(P, e, ao, hands=.4 if k != "dark" else .1, low=.35, chips=.9)
        t.over(np.where(ch == 3, .28, 0) * smooth(fbm(P, 14, 3, 4), .3, .65), DUST, .85)       # dust settles on top
        return t
    if k == "bottle":
        t = Paint(n, rgb("#B9B5AB"), .45)
        t.over((y > .02) & (y < .034), STRIPE, .5)
        t.over(y > .104, STEEL, .4, 1.)
        t.wear(P, np.abs(y + .1), ao, hands=.3, low=.5)
        return t
    if k == "grip":
        t = Paint(n, STRIPE * .92, .62)
        t.h += .0005 * np.abs(np.sin(y * np.pi / .006))
        t.over(smooth(fbm(P, 60, 3, 4), .45, .7) * .35, (.24, .16, .13), .5)
        return t
    if k == "hose":
        t = Paint(n, RUBBER * 1.25, .66)
        rb = np.abs(np.cos(y * np.pi / .0072))
        t.h += .0016 * rb ** .6
        t.over((1 - smooth(rb, .1, .55)) * .4, DUST * .55, .9)
        return t
    if k == "pod":
        t = Paint(n, DRAY, .45)
        r = np.linalg.norm(np.cross(P - p.P.mean(0), unit(p.N[len(p.N) // 2] * 0 + [-1., -.06, -.10])), axis=1)
        t.over(r < .0205, rgb("#4F504E"), .5, .6)
        t.over(np.abs(r - .0300) < .0016, STRIPE, .5)
        t.wear(P, .02 - r * .4, ao, hands=.8)
        t.h -= np.where((r < .012) & (np.abs((P - p.P.mean(0))[:, 1]) < .0018), .0012, 0)
        return t
    if k == "lamp":
        t = Paint(n, rgb("#4A4B49"), .5)
        lens = (ch == 5) & (e > .004)
        t.over(lens, (.80, .80, .76), .12)
        t.h -= np.where(lens, .001 + .0004 * np.abs(np.sin(x * np.pi / .003)), 0)
        t.wear(P, e, ao, hands=.3)
        return t
    if k == "knob":
        t = Paint(n, STRIPE if p.info.get("red") else rgb("#35353A") * 1., .5)
        t.over((1 - smooth(ao, .35, .85)) * .4, (.12, .11, .1), .9)
        return t
    if k == "flap":
        t = Paint(n, SUITG * .84, .88)
        w, h, d = p.info["size"]
        weave = np.sin(x * np.pi / .0021 + y * np.pi / .0021) * np.sin(x * np.pi / .0021 - y * np.pi / .0021)
        t.c *= (1 + .07 * weave + (fbm(P, 12, 3, 2) - .5) * .16 + (grain - .5) * .10)[:, None]
        t.h += .0001 * weave
        t.seam(np.where(np.isin(ch, (0, 1, 5)), y + h / 2 - .0055, 1), x, both=False, stitch=.003, deep=.0002)
        t.seam(np.where(ch == 5, w / 2 - .0055 - np.abs(x), 1), y, both=False, stitch=.003, deep=.0002)
        t.over(np.exp(-np.maximum(e, 0) / .002) * .25 * smooth(fbm(P, 80, 2, 5), .4, .6), (.62, .61, .58), .9)
        t.over(np.where(ch == 3, .3, .06) * smooth(fbm(P, 24, 3, 4), .3, .65), DUST, .92)
        return t
    if k == "pouch":
        t = Paint(n, SUITG * .80, .88)
        w, h, d = p.info["size"]
        t.c *= (1 + (fbm(P, 12, 3, 2) - .5) * .18 + (grain - .5) * .12)[:, None]
        t.h += (grain - .5) * .00022
        fr = np.isin(ch, (0, 1, 5))
        fl = np.where(fr & (not s.fitted), y - (h * .12), 1)
        t.h += .0014 * smooth(fl, -.0006, .0006) * fr
        t.seam(np.where(fr, fl - .0055, 1), x, both=False, deep=.0002)
        t.seam(np.where(ch == 5, e - .010, 1), x + y, both=False, deep=.0003)
        if not s.fitted:
            t.over((ch == 5) & (np.abs(x) < .012) & (y < h * .12 + .012) & (y > h * .12 - .022), GREEN, .85)
            t.h += .0012 * ((ch == 5) & (np.abs(x) < .012) & (y < h * .12 + .012) & (y > h * .12 - .022))
        t.over((1 - smooth(ao, .4, .85)) * .4, (.2, .19, .165), .92)
        t.over(np.where(ch == 3, .3, .06) * smooth(fbm(P, 24, 3, 4), .3, .65), DUST, .92)
        return t
    if k == "screen":
        t = Paint(n, (.012, .020, .020), .34)
        on, dim = np.array([.36, .50, .42]), np.array([.12, .18, .16])
        X = x if (p.P[p.f[:, 0].argmax()] - p.P[p.f[:, 0].argmin()])[0] < 0 else -x
        t.over(text(X, y, "AIR", -.024, .0145, .0050), dim)
        t.over(text(X, y, "5:42", .010, .0125, .0105), on)
        t.over(text(X, y, "PWR 71    TEMP 19", 0, -.0165, .0040), dim)
        bar = (np.abs(y + .004) < .0028) & (np.abs(X) < .031)
        seg = (((X + .031) / .0062) % 1) > .16
        t.over(bar & seg & (X < .017), on * .85)
        t.over(bar & seg & (X >= .017), dim * .6)
        t.over(fbm(P, 70, 2, 3) * .05, DUST, .5)
        return t
    if k == "visor":
        return Paint(n, (.05, .06, .07), .06)
    raise KeyError(k)


# ------------------------------------------------------------------ bake

def neighbours(s):
    """Which parts of the pressure suit shade each other, and from how far. Straps, plates and rings lie a little
    differently on every body, so they leave no soft shadow on the cloth; it gets a crisp line in its paint instead."""
    kinds = {}
    for p in s.parts:
        strap = p.paint in ("web", "buckle")
        kind = ("ends", .02) if p.name.endswith("_end") else ("pouches", .02) if p.name.startswith("pouch") else ("helmet", .07) if p.mesh in ("helmet", "visor") else ("cloth", .04) if p.name.startswith("cloth") else ("straps", .02) if strap else \
            ("pack", .06) if p.mesh == "pack" else ("boots", .04) if p.mesh == "boots" else ("gloves", .05) if p.mesh == "gloves" else ("ring", .03) if p.mesh == "ring_neck" else \
            (p.name if p.name in ("shoulder", "forearm", "thigh", "shin") else "chest", .03)
        kinds.setdefault(kind, []).append(p)
    return [(ps, far) for (_, far), ps in kinds.items()]


def ambient(s, rays=24, far=.07, groups=None):
    """Per-vertex occlusion on the canonical suit. Helmet pieces only see each other."""
    rng = np.random.default_rng(4)
    if groups is None:
        groups = [([p for p in s.parts if p.mesh in ("helmet", "visor")], far), ([p for p in s.parts if p.mesh not in ("helmet", "visor")], far)]
    for g, far in groups:
        if not g:
            continue
        Ps, Ts, n = [], [], 0
        for p in g:
            if p.paint == "visor":
                continue
            for m in ((1, -1) if p.side == "l" and far > .025 else (1,)):       # left and right straps do not meet
                Ps.append(p.P * [m, 1, 1]); Ts.append((p.T[:, ::-1] if m < 0 else p.T) + n)
                n += len(p.P)
        tree = bvh(np.concatenate(Ps), np.concatenate(Ts))
        hit = tree.ray_cast
        for p in g:
            step = (4 if s.fitted else 5) if p.name.startswith("cloth") else 1
            idx = np.arange(0, len(p.P), step)
            o, nn = p.P[idx] + p.N[idx] * .0008, p.N[idx]
            acc = np.zeros(len(idx))
            for _ in range(rays):
                d = unit(nn + unit(rng.normal(size=nn.shape)) * .98)
                for i in range(len(idx)):
                    h = hit(o[i], d[i], far)
                    if h[0] is None:
                        acc[i] += 1
                    else:
                        acc[i] += (h[3] / far) ** .8
            acc /= rays
            if step > 1:
                dd, ii = cKDTree(p.P[idx]).query(p.P, k=5)
                w = 1 / (dd + .0008)
                acc = (acc[ii] * w).sum(1) / w.sum(1)
            p.ao = .38 + .62 * acc if p.name.startswith("cloth") else acc     # folds stay readable, not black
    log("ambient occlusion")


def tangents(P, N, uv, T):
    e1, e2 = P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]]
    d1, d2 = uv[T[:, 1]] - uv[T[:, 0]], uv[T[:, 2]] - uv[T[:, 0]]
    det = d1[:, 0] * d2[:, 1] - d2[:, 0] * d1[:, 1]
    sg = np.where(np.abs(det) > 1e-14, np.sign(det), 0)[:, None]
    t = unit((e1 * d2[:, 1:] - e2 * d1[:, 1:]) * sg)
    b = unit((e2 * d1[:, :1] - e1 * d2[:, :1]) * sg)
    Ta, Ba = np.zeros_like(P), np.zeros_like(P)
    flat = lambda v, n: unit(v - n * (v * n).sum(1, keepdims=True))
    for k in range(3):          # same weighting as MikkTSpace: corner angle, projected on the normal plane
        i, n = T[:, k], N[T[:, k]]
        a, c = flat(P[T[:, (k + 1) % 3]] - P[i], n), flat(P[T[:, k - 1]] - P[i], n)
        w = np.arccos(np.clip((a * c).sum(1), -1, 1))[:, None]
        np.add.at(Ta, i, flat(t, n) * w)
        np.add.at(Ba, i, flat(b, n) * w)
    Tn = unit(Ta - N * (Ta * N).sum(1, keepdims=True))
    bad = np.linalg.norm(Tn, axis=1) < .5
    if bad.any():
        Tn[bad] = unit(np.cross(N[bad], [.31, .77, .55]))
    # image v runs down, so "up" in the normal map is -v
    w = np.where((np.cross(N, Tn) * -Ba).sum(1) < 0, -1., 1.)
    return Tn, w


def bake(s, dens):
    """Paints the atlas from the canonical suit. Returns nothing; writes tex/suit_*."""
    from PIL import Image
    from scipy.ndimage import distance_transform_edt, gaussian_filter
    R = RES * SS
    D = dens * SS
    col = np.zeros((R * R, 3), np.float32)
    orm = np.zeros((R * R, 3), np.float32)
    nrm = np.zeros((R * R, 3), np.float32)
    nrm[:, 2] = 1
    full = np.zeros(R * R, bool)
    for p in s.parts:
        if p.paint == "visor" or not p.draw.any():
            continue
        T = p.T[p.draw]
        ids, ba = raster(p.auv, T, R)
        at = np.where(ids >= 0)[0]
        i, b = ids[at], ba[at]
        get = lambda v: lerp3(np.asarray(v, float), T, i, b)
        P, N, f, uv, ao = get(p.P), unit(get(p.N)), get(p.f), get(p.uv), get(p.ao[:, None])[:, 0]
        if "base" in p.info:
            p.texB = get(p.info["base"])
        if "more" in p.info:
            p.texM = get(p.info["more"])
        ch = p.chart[T[i, 0]]
        t = paint_part(p, P, N, f, uv, ch, ao, s)
        # frames of the finished low mesh, so the map corrects its shading exactly
        lt = p.low[0]
        lt = lt[np.isin(p.chart[lt[:, 0]], list(p.key))]
        Tn, w = tangents(p.P, p.N, p.auv, p.low[0])
        li, lb = raster(p.auv, lt, R)
        l = li[at]
        miss = l < 0
        if miss.any():
            src = np.where(li >= 0)[0]
            _, j = cKDTree(np.c_[src % R, src // R]).query(np.c_[at[miss] % R, at[miss] // R])
            li[at[miss]], lb[at[miss]] = li[src[j]], lb[src[j]]
            l = li[at]
        b2 = lb[at]
        Nl, Tl = unit(lerp3(p.N, lt, l, b2)), lerp3(Tn, lt, l, b2)
        Bl = np.cross(Nl, Tl) * w[lt[l, 0]][:, None]
        n3 = np.stack([(N * unit(Tl)).sum(1), (N * unit(Bl)).sum(1), np.maximum((N * Nl).sum(1), .2)], 1)
        # height detail
        x, y = at % R, at // R
        x0, y0 = x.min(), y.min()
        W, H = x.max() - x0 + 3, y.max() - y0 + 3
        img = np.zeros((H, W), np.float32)
        mask = np.zeros((H, W), bool)
        q = (y - y0 + 1, x - x0 + 1)
        img[q], mask[q] = t.h, True
        near = distance_transform_edt(~mask, return_distances=False, return_indices=True)
        img = img[tuple(near)]
        gy, gx = np.gradient(img)
        k = D * p.res
        n3[:, 0] -= gx[q] * k * n3[:, 2]
        n3[:, 1] += gy[q] * k * n3[:, 2]
        nrm[at] = unit(n3)
        cav = np.clip((img - gaussian_filter(img, 3 * SS))[q] * 500, -.5, 0)
        col[at] = np.clip(t.c, 0, 1)
        orm[at] = np.stack([np.clip(ao ** 1.15 + cav, .05, 1), np.clip(t.r, .05, 1), np.clip(t.m, 0, 1)], 1)
        full[at] = True
    log("painted, texels used", f"{full.mean():.0%}")
    near = distance_transform_edt(~full.reshape(R, R), return_distances=False, return_indices=True)
    k = (near[0] * R + near[1]).ravel()
    os.makedirs(f"{OUT}/tex", exist_ok=True)

    def down(a, sharp=FILES.get("sharp")):
        a = a[k].reshape(R, R, 3)
        if sharp:               # keep every texel painted, only taking the edge off hard lines
            return gaussian_filter(a, (.45, .45, 0))
        return a.reshape(RES, SS, RES, SS, 3).mean((1, 3)) if SS > 1 else a
    c = down(col ** 2.2) ** (1 / 2.2)
    n = unit(down(nrm))
    o = down(orm, False)
    Image.fromarray((c * 255 + .5).astype(np.uint8)).save(f"{OUT}/tex/{FILES['picture']}_color.jpg", quality=88 if FILES.get("sharp") else 93, subsampling=0)
    Image.fromarray(((n * .5 + .5) * 255 + .5).astype(np.uint8)).save(f"{OUT}/tex/{FILES['picture']}_normal.{FILES.get('normal', 'png')}", **(dict(quality=90, subsampling=0) if FILES.get("normal") else dict(optimize=True)))
    Image.fromarray((o * 255 + .5).astype(np.uint8)).save(f"{OUT}/tex/{FILES['picture']}_orm.jpg", quality=93, subsampling=0)
    log("textures written")


# ------------------------------------------------------------------ levels of detail

BUDGET = {  # triangles per mesh at lod0, lod1, lod2
    "suit_pressure": (18000, 4300, 1000), "gloves": (5200, 1300, 340), "boots": (4600, 1200, 300), "plates": (11500, 2700, 640),
    "ankles": (900, 300, 120), "pack": (5600, 1200, 300), "helmet": (4800, 1000, 280), "visor": (420, 120, 40), "ring_neck": (4600, 800, 180)}
LIFT = (0., .0024, .0056)           # straps stand further off the coarser cloth of the lower levels


def simplify(T, P, N, weight, count, options):
    """meshopt_simplifyWithAttributes, called directly because the Python wrapper declares it wrongly."""
    import ctypes as C
    from meshoptimizer._loader import lib
    fn = lib.meshopt_simplifyWithAttributes
    z, p = C.c_size_t, C.c_void_p
    fn.restype, fn.argtypes = z, [p, p, z, p, z, z, p, z, p, z, p, z, C.c_float, C.c_uint, p]
    T = np.ascontiguousarray(T, np.uint32)
    P, N = np.ascontiguousarray(P, np.float32), np.ascontiguousarray(N, np.float32)
    w, out = np.full(3, weight, np.float32), np.zeros(T.size, np.uint32)
    k = fn(out.ctypes.data, T.ctypes.data, T.size, P.ctypes.data, len(P), 12, N.ctypes.data, 12, w.ctypes.data, 3, None, count * 3, 1.0, options, None)
    return out[:k].reshape(-1, 3)


def reduce_all(s):
    """Chooses the triangles of every level on the canonical suit; every body reuses them."""
    for mesh, budget in BUDGET.items():
        ps = [p for p in s.parts if p.mesh == mesh and p.name not in ("cloth_r", "cloth_ankle_r")]
        P = np.concatenate([p.P for p in ps]).astype(np.float32)
        N = np.concatenate([p.N for p in ps]).astype(np.float32)
        own = np.concatenate([np.full(len(p.P), i) for i, p in enumerate(ps)])
        off = np.cumsum([0] + [len(p.P) for p in ps])
        dbl = np.array([2 if p.side == "l" or p.name in ("cloth_l", "cloth_ankle_l") else 1 for p in ps])
        T = np.concatenate([p.T + o for p, o in zip(ps, off)]).astype(np.uint32)
        for p in ps:
            p.low = []
        cur = T
        for lv, want in enumerate(budget):
            fixed = np.isin(own[cur[:, 0]], [i for i, p in enumerate(ps) if p.info.get("whole")]) & (lv == 0)
            kept, cur = cur[fixed], cur[~fixed]
            want = want - len(kept)
            lo, hi, best = 0, len(cur), None
            tgt = int(want / dbl.mean())
            for _ in range(9):
                t = simplify(cur, P, N, (.02, .02, .01)[lv] * (1 if mesh in ("suit_pressure", "ankles", "gloves") else 4), tgt, 0 if lv == 0 else 8 | 32)
                got = dbl[own[t[:, 0]]].sum()
                if got <= want:
                    best = t
                    if got > want * .97:
                        break
                    lo = tgt
                else:
                    hi = tgt
                nxt = (lo + hi) // 2 if hi < len(cur) else int(tgt * want / max(got, 1))
                if nxt == tgt:
                    break
                tgt = nxt
            t = best if best is not None else t
            got = dbl[own[t[:, 0]]].sum()
            log(f"{mesh} lod{lv}: {got} of {want}")
            t = np.concatenate([t, kept])
            for i, p in enumerate(ps):
                p.low.append((t[own[t[:, 0]] == i] - off[i]).astype(np.int64))
            cur = t
    for n in ("cloth_", "cloth_ankle_"):
        a, b = [next((p for p in s.parts if p.name == n + sd), None) for sd in "lr"]
        if a:
            b.low = [t[:, ::-1] for t in a.low]


# ------------------------------------------------------------------ export

def export(s, lv):
    g = mh.Glb(s.J)
    tex = [g.texture(None, m, uri=f"tex/{FILES['picture']}_{n}") for n, m in (("color.jpg", "image/jpeg"), ("normal.jpg", "image/jpeg") if FILES.get("normal") else ("normal.png", "image/png"), ("orm.jpg", "image/jpeg"))]
    base = dict(pbrMetallicRoughness=dict(baseColorTexture={"index": tex[0]}, metallicRoughnessTexture={"index": tex[2]}),
                normalTexture={"index": tex[1]}, occlusionTexture={"index": tex[2]})
    dyed = dict(base, pbrMetallicRoughness=dict(base["pbrMetallicRoughness"], baseColorFactor=[*TINT, 1.]), doubleSided=True) if TINT else base
    # Others dye the suit by the name of its material: keep it one, called "suit".
    mats = {"suit": g.material("suit", **dyed),
            "gear": g.material("suit_gear", **base),
            "screen": g.material("suit_screen", **base, emissiveTexture={"index": tex[0]}, emissiveFactor=[.55, .55, .55]),
            "visor": g.material("suit_visor", alphaMode="BLEND", doubleSided=False,
                                pbrMetallicRoughness=dict(baseColorFactor=[.028, .032, .038, .62], metallicFactor=0., roughnessFactor=.04))}
    total = 0
    for mesh in BUDGET:
        prims = {}
        for p, c in zip(s.parts, s.canon.parts):
            if p.mesh != mesh or not len(c.low[lv]):
                continue
            t, vi = compact(c.low[lv])
            for m in ((1, -1) if p.side == "l" else (1,)):
                P = p.P[vi] if p.out is None else p.P[vi] + p.out[vi] * LIFT[lv]
                P, N, W = P * [m, 1, 1], p.N[vi] * [m, 1, 1], p.W[vi]
                tt = t if m > 0 else t[:, ::-1]
                W = W if m > 0 else W[:, MIRROR]
                Tn, w = tangents(P, N, c.auv[vi], tt)
                a = prims.setdefault(c.info.get("mat", "suit"), dict(pos=[], normal=[], uv=[], weights=[], tangent=[], tris=[], n=0))
                a["pos"].append(P); a["normal"].append(N); a["uv"].append(c.auv[vi]); a["weights"].append(W)
                a["tangent"].append(np.c_[Tn, w]); a["tris"].append(tt + a["n"])
                a["n"] += len(P)
        out = []
        for m, a in prims.items():
            a.pop("n")
            d = {k: np.concatenate(v) for k, v in a.items()}
            if m == "visor":
                d.pop("tangent")
            total += len(d["tris"])
            out.append(dict(d, material=mats[m]))
        g.mesh(mesh, out)
    f = f"{OUT}/{FILES['model']}_{s.name}{'' if lv == 0 else f'_lod{lv}'}.glb"
    g.save(f)
    return f, total


def main():
    cl = Cloth()
    canon = Suit("body_m", cl, None)
    log("built body_m")
    dens = atlas(canon.parts)
    reduce_all(canon)
    if not os.environ.get("TL_SUIT_NOBAKE"):
        ambient(canon, groups=neighbours(canon))
        for p in canon.parts:           # what a buckle covers on one body peeps out on another
            if p.paint == "web":
                p.ao = np.maximum(p.ao, .55)
        bake(canon, dens)
    info = {}
    for n in BODIES:
        s = canon if n == "body_m" else Suit(n, cl, canon.folds, canon)
        files, tri = zip(*(export(s, lv) for lv in range(3)))
        eye = s.b.verts[:13380]
        face = eye[(eye[:, 1] > s.J["head"][1] + .0) & (eye[:, 2] < s.hc[2])]
        info[n] = dict(files=[os.path.basename(f) for f in files], triangles=tri, sole_drop=s.sole_drop,
                       palm_offset=round(s.palm_offset, 4), eye_clearance=round(s.hri - float(np.linalg.norm(face - s.hc, axis=1).max()), 4),
                       helmet_inside_radius=s.hri, helmet_centre_from_head_joint=[round(float(x), 4) for x in s.hc - s.J["head"]],
                       boot_top=round(float(s.boot_top), 4))
        log(n, tri, [f"{os.path.getsize(f) / 1e6:.2f} MB" for f in files])
    json.dump({"dray_starter": dict(
        meshes=list(BUDGET), hides_when_on=["suit_skin", "skin_hands"], textures=["tex/suit_color.jpg", "tex/suit_normal.jpg", "tex/suit_orm.jpg"],
        units="metres; sole_drop = boot sole below the bare sole; palm_offset = glove thickness at the palm; eye_clearance = smallest gap from face to helmet shell",
        bodies=info)}, open(f"{OUT}/suits.json", "w"), indent=1)
    log("done")


if __name__ == "__main__":
    main()
