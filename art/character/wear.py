"""The everyday clothes that shops sell: `python art/character/wear.py [body_m ...] [only=tee,trousers]`.

Each garment starts from a clean cloth cage round the body, hangs in a short cloth simulation over what is worn
beneath it, and is cut along clean lines. Its edges are turned in. It takes its bone weights from the body, so that
all layers bend alike. client/character/cloth.gdshader draws weave, seams, pockets and hems from where a point lies
on the garment, so one model serves every colour and stays sharp up close. For that shader:
  UV    metres round and up the body, or round and along a sleeve or a leg. 0 is the front of the body, the outside of a limb
  UV2   metres to the nearest hem, and to the neck line or the waist
  COLOR r ambient shade, g 1 on the front half, b how surely something closed over the chest hides it, a the same for sleeves
Written to client/assets/character/wear/<garment>_<body>.glb and _lod1, _lod2.

The ids are those of data/clothes/clothes.ron. Needs what suits.py needs: fetch_sources.sh, and TL_CHAR_SRC.
"""
import hashlib
import os
import sys

import bpy                                       # first, because it brings mathutils
import numpy as np
from scipy.spatial import cKDTree

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.abspath(f"{HERE}/../gear")]
import body as B
import clothes                                   # a closer neck for the cloth cage
import jacket as JK
import suits as S
from suits import bvh, laplacian, normals, seg_t, smooth, taubin, unit

OUT = os.path.abspath(f"{HERE}/../../client/assets/character/wear")
LODS = (1., .30, .07)
LIMBS = {"arm": ("upperarm_", "lowerarm_", "hand_"), "leg": ("thigh_", "calf_", "foot_")}


class Who:
    """A body, and where points are on it."""

    def __init__(self, name, cl):
        self.name, self.cl, self.b = name, cl, S.shaped(name)
        self.J, self.k = self.b.joints, S.scale(self.b)
        self.waist = self.J["spine_01"][1] + .035 * self.k
        self.P = self.b.verts[cl.src]
        self.W = self.b.weights[cl.src]
        self.L = laplacian(cl.Q0, len(self.P))
        self.skin = JK.Under(*self.tights())
        self.bare = JK.Under(self.b.verts[:13380], self.b.weights[:13380], B.triangulate(self.b.faces[..., 0]))

    def tights(self):
        """The whole body without its details, feet too."""
        _, _, faces, groups = S.mh.load_base()
        q = np.array([[i for i, _ in f] for f, g in zip(faces, groups) if g == "helper-tights"])
        q, src = S.compact(q)
        return self.b.verts[src], self.b.weights[src], S.tris(q)

    def limb(self, P, kind):
        """Along a limb: 0 to 1 over its upper bone and 1 to 2 over its lower one; below 0 elsewhere."""
        a, m, e = LIMBS[kind]
        out = np.full(len(P), -1.)
        for s, sx in (("l", -1), ("r", 1)):
            j = [self.J[x + s] for x in (a, m, e)]
            up, low = seg_t(P, j[0], j[1]), seg_t(P, j[1], j[2])
            if kind == "arm":
                far = np.linalg.norm(P - j[1] - np.clip(low, 0, 1)[:, None] * (j[2] - j[1]), axis=1)
                on = (P[:, 0] * sx > .12 * self.k) & ((low < 0) | (far < .11 * self.k))
            else:
                on = P[:, 0] * sx >= 0
            out = np.where(on, np.where(low > 0, 1 + low, np.minimum(up, 1)), out)
        return out

    def arms(self, W):
        return W[:, [S.JI[n + s] for n in LIMBS["arm"] for s in "lr"]].sum(1)

    def cuff(self, at, much=.25):
        """A cut across the arms, `at` counted as in limb()."""
        def along(P):
            if at > 1:
                return self.limb(P, "arm")
            # By the upper bone alone: in the crook of the elbow the lower one starts early.
            out = np.full(len(P), -1.)
            for n, sx in (("l", -1), ("r", 1)):
                out = np.where(P[:, 0] * sx > .12 * self.k, seg_t(P, self.J["upperarm_" + n], self.J["lowerarm_" + n]), out)
            return out
        return lambda P, W: np.where(self.arms(W) > .5, (at - along(P)) * much, 1.)

    def line(self, low):
        """A neck line `low` metres under the one that the head's skin is made for, level round the neck."""
        return lambda P, W=None: -low * self.k - self.neck(P)

    def neck(self, P):
        return B.collar(self.b, P)

    def sleeve(self, P, W):
        """Above 0 on a sleeve: over the shoulder a straight seam, under the arm where the cloth goes with it."""
        return np.minimum(self.limb(P, "arm") - .06, (self.arms(W) - .5) * .3)


def cage(w, off, fill=1.):
    """The cloth before it hangs: it bridges the hollows that a body has and a garment has not."""
    cl, J, k, L = w.cl, w.J, w.k, w.L
    P = taubin(w.P, L, 4)
    arms = w.arms(w.W)
    for _ in range(3):
        arms = L @ arms
    y, y0 = P[:, 1].copy(), J["thigh_l"][1]
    f = fill * (1 - arms) * smooth(y, .20 * k, .32 * k) * (1 - smooth(y, J["upperarm_l"][1] - .07 * k, J["upperarm_l"][1]))
    between = np.exp(-((y - y0 + .10 * k) / .09) ** 2) * (np.abs(P[:, 0]) < .05) * (P[:, 2] < J["thigh_l"][2] + .02)
    f = f * (1 - .8 * between)
    for _ in range(45):
        N = normals(P, cl.Q0)
        d = L @ P - P
        P = P + f[:, None] * N * np.maximum((d * N).sum(1), 0)[:, None] * .9
    N = normals(P, cl.Q0)
    N = unit(N + .5 * (L @ N))
    P = P + N * (off(P, arms) * k)[:, None]
    low = (y < y0 - .115 * k) & (arms < .5)
    s = np.sign(P[:, 0])
    P[low, 0] = s[low] * np.maximum(np.abs(P[low, 0]), .007)
    return (P + P[cl.mirror0] * [-1, 1, 1]) / 2


def hang(key, Q, P, pin, grow, under, frames=40, stiff=3., puff=.2, shrink=-.18, mass=.35):
    """Cloth simulation over what lies beneath. `grow` is where there is cloth to spare."""
    code = open(__file__).read().split("def hang(")[1].split("\ndef ")[0]
    kept = f"{S.CACHE}/wear_{key}_{hashlib.md5(P.tobytes() + pin.tobytes() + grow.tobytes() + under.P.tobytes() + repr((stiff, puff, shrink, mass, frames)).encode() + code.encode()).hexdigest()[:12]}.npy"
    if os.path.exists(kept):
        return np.load(kept)
    os.makedirs(S.CACHE, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    turn = lambda p: np.stack([p[:, 0], -p[:, 2], p[:, 1]], 1)

    def obj(name, p, faces):
        m = bpy.data.meshes.new(name)
        m.from_pydata(turn(p).tolist(), [], faces.tolist())
        o = bpy.data.objects.new(name, m)
        bpy.context.collection.objects.link(o)
        return o

    t, v = S.compact(S.simplify(under.T, under.P, normals(under.P, under.T), .1, 9000, 0).astype(int))
    col = obj("under", under.P[v], t)
    col.modifiers.new("c", "COLLISION")
    col.collision.thickness_outer = .003
    col.collision.cloth_friction = 12
    o = obj("cloth", P, Q)
    for name, v in (("pin", pin), ("grow", grow)):
        g = o.vertex_groups.new(name=name)
        for i in np.where(v > .01)[0]:
            g.add([int(i)], float(v[i]), "REPLACE")
    c = o.modifiers.new("cloth", "CLOTH")
    s = c.settings
    s.quality = 5
    s.mass = mass
    s.tension_stiffness, s.compression_stiffness, s.shear_stiffness, s.bending_stiffness = 22, 13, 7, stiff
    s.tension_damping = s.compression_damping = 12
    s.air_damping = 3
    s.vertex_group_mass = "pin"
    s.pin_stiffness = 3
    s.shrink_min, s.shrink_max = 0, shrink
    s.vertex_group_shrink = "grow"
    s.use_pressure = True
    s.uniform_pressure_force = puff
    c.collision_settings.distance_min = .003
    c.collision_settings.collision_quality = 2
    c.point_cache.frame_end = frames
    for fr in range(1, frames + 1):
        bpy.context.scene.frame_set(fr)
    ev = o.evaluated_get(bpy.context.evaluated_depsgraph_get())
    q = np.empty(len(P) * 3, np.float32)
    ev.data.vertices.foreach_get("co", q)
    q = q.reshape(-1, 3)
    q = np.stack([q[:, 0], q[:, 2], -q[:, 1]], 1).astype(float)
    S.log(key, "hung, mean move mm", round(1000 * np.linalg.norm(q - P, axis=1).mean(), 1))
    np.save(kept, q)
    return q


def turned_in(P, N, W, T, f, line, deep=.014, thick=.0022):
    """Gives a cut edge the thickness of a hem: round the rim and back up inside."""
    e = np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]])
    key = np.sort(e, 1)
    _, first, inv, n = np.unique(key, axis=0, return_index=True, return_inverse=True, return_counts=True)
    on = np.zeros(len(P), bool)
    on[line] = True
    e = e[(n[inv.ravel()] == 1) & on[e].all(1)]
    ids = np.unique(e)
    at = np.full(len(P), -1)
    at[ids] = np.arange(len(ids))
    h = 1e-3
    v0 = f(P[ids], W[ids])
    grad = np.stack([(f(P[ids] + h * ax, W[ids]) - v0) / h for ax in np.eye(3)], 1)
    n_ = N[ids]
    up = unit(grad - n_ * (grad * n_).sum(1)[:, None])
    rings = [(P[ids] - up * thick * .4 - n_ * thick * .35, unit(n_ - 1.4 * up)), (P[ids] - up * thick * .4 - n_ * thick, unit(-n_ - up)),
             (P[ids] - n_ * thick * 1.25 + up * deep, -n_)]
    faces, prev = [], lambda x: x
    base = len(P)
    for r in range(len(rings)):
        cur = lambda x, r=r: base + r * len(ids) + at[x]
        a, b = e[:, 0], e[:, 1]
        faces += [np.stack([prev(b), prev(a), cur(a)], 1), np.stack([prev(b), cur(a), cur(b)], 1)]
        prev = cur
    P2, N2 = np.concatenate([P] + [r[0] for r in rings]), np.concatenate([N] + [r[1] for r in rings])
    return P2, N2, np.concatenate([W] + [W[ids]] * 3), np.concatenate([T] + faces)


def places(w, P, W, T, kind):
    """Corner by corner, where each triangle lies on its piece: UV, and whether it is at the front."""
    J, c = w.J, P[T]
    flat = c.reshape(-1, 3)
    mid = c.mean(1)
    uv, limb = np.zeros((len(T), 3, 2)), np.zeros(len(T), bool)
    if kind != "legs":
        limb = w.sleeve(P, W)[T].mean(1) > 0
        z0 = J["spine_01"][2] - .01
        uv = np.stack([np.arctan2(flat[:, 0], -(flat[:, 2] - z0)) * .17, flat[:, 1] - w.waist], -1).reshape(-1, 3, 2)
        turn = np.full(len(T), 2 * np.pi * .17)
    which = "leg" if kind == "legs" else "arm"
    a_, e_, h_ = LIMBS[which]
    for s, sx in (("l", -1), ("r", 1)):
        a, e, h = (J[x + s] for x in (a_, e_, h_))
        t1, t2 = seg_t(flat, a, e), seg_t(flat, e, h)
        low = t2 > 0
        axis = np.where(low[:, None], unit(h - e), unit(e - a))
        o = np.where(low[:, None], e + (h - e) * t2[:, None], a + (e - a) * t1[:, None])
        out = unit(np.cross(np.cross(axis, [sx, 0, 0]), axis))
        fwd = np.cross(axis, out) * -sx
        d = flat - o
        r = .065 if which == "arm" else .095
        g = np.arctan2((d * fwd).sum(1), (d * out).sum(1)) * r
        long = np.where(low, np.linalg.norm(e - a) + t2 * np.linalg.norm(h - e), t1 * np.linalg.norm(e - a))
        mine = mid[:, 0] * sx > 0
        if which == "arm":
            mine &= limb
        uv[mine] = np.stack([g, long], -1).reshape(-1, 3, 2)[mine]
    full = np.where(limb, 2 * np.pi * .065, 2 * np.pi * (.095 if which == "leg" else .17))
    torn = np.ptp(uv[..., 0], axis=1) > full / 2
    uv[..., 0] += np.where(torn[:, None] & (uv[..., 0] < 0), full[:, None], 0)
    return uv, limb


class Cloth:
    """One garment on one body, as it is cut: points, normals, weights and triangles."""

    def __init__(self, w, name, kind, off, keep, pin, grow, under, gap=.004, fill=1., shape=lambda P: P, **sim):
        """`keep` is a dictionary of cuts: each a function of points and weights, above 0 on the cloth's side."""
        cl = w.cl
        self.w, self.name, self.kind, self.keep = w, name, kind, keep
        P, W = shape(cage(w, off, fill)), w.W
        c = np.stack([f(P, W) for f in keep.values()]).min(0)
        on = c[cl.Q0].max(1) > -.060
        Q, src = S.compact(cl.Q0[on])
        P, W = P[src], W[src]
        L = laplacian(Q, len(P))
        for _ in range(3):
            W = .5 * W + .5 * (L @ W)
        n, M = len(P), None
        for _ in range(2):
            Q, m = S.subdivide(Q, n)
            n, M = m.shape[0], m if M is None else m @ M
        P, W = M @ P, M @ W
        cuts = {x: f(P, W) for x, f in keep.items()}
        q = hang(f"{name}_{w.name}", Q, P, np.clip(pin(P, W, cuts), 0, 1), np.clip(grow(P, W, cuts), 0, 1), under, **sim)
        L = laplacian(Q, len(P))
        q = taubin(q, L, 3)
        q = under.outside(q, gap)
        q = under.outside(q + .5 * (L @ q - q), gap)
        T, N = S.tris(Q), normals(q, Q)
        for _ in range(2):
            N = unit(N + .5 * (L @ N))
        self.P, self.N, self.W = q, N, W / W.sum(1, keepdims=True)
        c = np.stack([f(q, self.W) for f in keep.values()]).min(0)
        self.T = T[c[T].min(1) > -.038]

    def bend(self, move):
        """Moves the cloth along its normals, for what is padded or sewn on."""
        self.P = self.P + self.N * move(self.P, self.W)[:, None]
        self.N = normals(self.P, self.T)

    def finish(self, tris, hems):
        """Thins it, cuts it and turns the edges in. `hems` names the cuts whose edge is a hem, and how deep."""
        w = self.w
        T = S.simplify(self.T, self.P, self.N, .3, tris, 0).astype(int)
        used, T = np.unique(T), np.searchsorted(np.unique(T), T)
        P, N, W = self.P[used], self.N[used], self.W[used]
        if self.kind != "legs":
            P, N, W, _ = JK.open_armpits(P, N, W, T, w.b)
        lines = {}
        for x, f in self.keep.items():
            P, N, W, T, lines[x] = JK.cut(P, N, W, T, f)
        if self.kind != "legs":
            P, N, W, T, _ = JK.cut(P, N, W, T, w.sleeve, both=True)
        T = T[np.linalg.norm(np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]]), axis=1) > 1e-10]
        edge = np.stack([self.keep[x](P, W) / g for x, g in hems.items() if x != "neck"] or [np.full(len(P), 9.)]).min(0)
        top = self.keep["neck"](P, W) if "neck" in self.keep else np.full(len(P), 9.)
        n = len(P)
        for x in hems:
            line = JK.rim(T, lines[x])
            P, N, W, T = turned_in(P, N, W, T, self.keep[x], line)
        edge, top = np.r_[edge, np.zeros(len(P) - n)], np.r_[top, np.full(len(P) - n, 9.)]
        self.Pf, self.Nf, self.Wf, self.Tf, self.edge, self.top, self.lines = P, N, W, T, edge, top, {x: JK.rim(T, v) for x, v in lines.items() if x not in hems}
        return self

    def prims(self, seen, hides):
        """`seen` is everything that can shade it."""
        w, P, N, W, T = self.w, self.Pf, self.Nf, self.Wf, self.Tf
        uv, limb = places(w, P, W, T, self.kind)
        ao = JK.shade(P, N, seen)
        L = laplacian(T, len(P))
        ao = np.maximum(.5 * ao + .5 * (L @ ao), .45)
        front = (P[:, 2] < w.J["spine_01"][2] - .01).astype(float)
        cols = np.stack([ao, front, *hides(P, W)], 1)
        out = {}
        for part, on in (("body", ~limb), ("sleeve", limb)):
            if not on.any():
                continue
            t = T[on]
            full = np.concatenate([P[t], N[t], uv[on], np.stack([self.edge, self.top], -1)[t], cols[t], W[t]], -1).reshape(-1, 14 + W.shape[1])
            u, inv = np.unique(np.round(full, 6), axis=0, return_inverse=True)
            out["leg" if self.kind == "legs" else part] = dict(pos=u[:, :3], normal=unit(u[:, 3:6]), uv=u[:, 6:8], uv2=u[:, 8:10], color=u[:, 10:14], weights=u[:, 14:], tris=inv.reshape(-1, 3))
        return out


def join(*layers):
    """Several things worn, as one to lie on."""
    P, W, T, n = [], [], [], 0
    for p, w, t in layers:
        P.append(p), W.append(w), T.append(t + n)
        n += len(p)
    return JK.Under(np.concatenate(P), np.concatenate(W), np.concatenate(T))


def save(name, body, J, lod, meshes):
    """`meshes`: {mesh: {material: arrays}}."""
    g = JK.Glb(J)
    for m, prims in meshes.items():
        g.mesh(m, [dict(d, material=g.material(mat)) for mat, d in prims.items()])
    os.makedirs(OUT, exist_ok=True)
    g.save(f"{OUT}/{name}_{body}{f'_lod{lod}' if lod else ''}.glb")


def bump(x, at, wide):
    return np.exp(-((x - at) / wide) ** 2)


# ------------------------------------------------------------------ garments


def tee(w):
    k = w.k
    arm = lambda P: w.limb(P, "arm")
    off = lambda P, a: .0095 + .012 * a * smooth(arm(P), .15, .6) + .008 * bump(P[:, 1], w.waist + .055 * k, .05) * (1 - a) * smooth(P[:, 1] - w.waist, .012, .045) - .005 * smooth(w.waist - P[:, 1], -.02, .02) * (1 - a)
    keep = dict(hem=lambda P, W: np.where(w.sleeve(P, W) > 0, 1., P[:, 1] - w.waist + .055 * k), cuff=w.cuff(.60, .3), neck=w.line(.023))
    pin = lambda P, W, c: np.maximum.reduce([1 - smooth(c["neck"], .0, .03), (1 - smooth(P[:, 1], w.waist - .005, w.waist + .02)) * (arm(P) < .1)])
    grow = lambda P, W, c: .15 + .5 * bump(P[:, 1], w.waist + .06 * k, .05) + .4 * bump(arm(P), .2, .2) * (arm(P) > 0)
    return Cloth(w, "tee", "top", off, keep, pin, grow, w.skin, stiff=.8), dict(cuff=1.)


def trousers(w, beneath, cargo=False):
    k, J = w.k, w.J
    ankle, y0 = J["foot_l"][1], J["thigh_l"][1]
    leg = lambda P: w.limb(P, "leg")
    more = .005 * cargo
    off = lambda P, a: .0095 + (.009 + more) * smooth(y0 - .02 * k - P[:, 1], 0, .10) + .020 * smooth(leg(P), 1.35, 1.80) + .004 * bump(P[:, 1], y0, .07) * (P[:, 2] > J["thigh_l"][2])
    # The cage ends above the ankle, so its last part is drawn down over the boot.
    down = lambda P: P - np.outer(.082 * k * smooth(leg(P), 1.30, 1.90), [0, 1, 0])
    keep = dict(waist=lambda P, W: np.where(w.arms(W) > .3, -1., w.waist + .019 * k - P[:, 1]), hem=lambda P, W: P[:, 1] - (ankle - .030 * k))
    pin = lambda P, W, c: np.maximum(smooth(P[:, 1], w.waist - .03, w.waist - .005), .04)
    grow = lambda P, W, c: np.maximum.reduce([.08 + 0 * P[:, 1], .8 * bump(leg(P), 1.0, .10), .8 * smooth(leg(P), 1.5, 1.85), .35 * bump(leg(P), .10, .10)])
    g = Cloth(w, "cargo_trousers" if cargo else "trousers", "legs", off, keep, pin, grow, beneath, gap=.006, stiff=1.6, puff=.08, shape=down)
    # The front of the hem rests on the foot and rises with it, or the boot would come through.
    for s, sx in (("l", -1), ("r", 1)):
        on = .9 * smooth(ankle + .085 * k - g.P[:, 1], 0, .075) * smooth(J["foot_" + s][2] + .015 - g.P[:, 2], 0, .03) * (g.P[:, 0] * sx > 0)
        g.W = g.W * (1 - on)[:, None]
        g.W[:, S.JI["foot_" + s]] += on
    return g, dict(waist=1., hem=1.)


def over_hips(w, low):
    """A hem `low` metres under the waist, for what hangs over the belt."""
    return lambda P, W: np.where(w.sleeve(P, W) > 0, 1., P[:, 1] - w.waist + low * w.k)


def work_shirt(w):
    """Sleeves rolled to the elbow, buttons down the front, two pockets."""
    k = w.k
    arm = lambda P: w.limb(P, "arm")
    off = lambda P, a: .0115 + .010 * a * smooth(arm(P), .1, .5) + .010 * bump(P[:, 1], w.waist + .06 * k, .05) * (1 - a) * smooth(P[:, 1] - w.waist, .012, .045) - .006 * smooth(w.waist - P[:, 1], -.02, .02) * (1 - a)
    keep = dict(hem=over_hips(w, .055), cuff=w.cuff(.84, .3), neck=w.line(.022))
    pin = lambda P, W, c: np.maximum.reduce([1 - smooth(c["neck"], .0, .03), (1 - smooth(P[:, 1], w.waist - .005, w.waist + .02)) * (arm(P) < .1),
                                             .08 * bump(P[:, 0], 0, .02) * (P[:, 2] < w.J["spine_01"][2]), .9 * (1 - smooth(c["cuff"], .02, .03)) * (arm(P) > 0)])
    grow = lambda P, W, c: .18 + .6 * bump(P[:, 1], w.waist + .06 * k, .05) * (arm(P) < .1) + .6 * bump(arm(P), .5, .22) * (arm(P) > 0) + .3 * bump(arm(P), .2, .15)
    g = Cloth(w, "work_shirt", "top", off, keep, pin, grow, w.skin, stiff=2.)
    roll = lambda P, W: np.where(w.sleeve(P, W) > 0, .0045 * smooth(-np.abs(keep["cuff"](P, W) - .022), -.024, -.017), 0)
    g.bend(roll)
    return g, dict(cuff=1., neck=1.)


def jumper(w, beneath):
    k = w.k
    arm = lambda P: w.limb(P, "arm")
    hem = over_hips(w, .125)
    off = lambda P, a: .0165 + .004 * a - .007 * a * smooth(arm(P), 1.55, 1.85) + .006 * (1 - a) * bump(P[:, 1], w.waist - .03 * k, .04) - .004 * (1 - a) * smooth(w.waist - .09 * k - P[:, 1], 0, .03)
    keep = dict(hem=hem, cuff=w.cuff(1.93, .25), neck=w.line(.018))
    pin = lambda P, W, c: np.maximum.reduce([1 - smooth(c["neck"], .0, .03), .9 * (1 - smooth(c["hem"], .0, .03)), .9 * (1 - smooth(c["cuff"], .0, .02)) * (arm(P) > 1)])
    grow = lambda P, W, c: .12 + .5 * bump(arm(P), 1.0, .18) + .6 * bump(arm(P), 1.7, .12) + .5 * bump(P[:, 1], w.waist - .04 * k, .05) * (arm(P) < .1)
    return Cloth(w, "jumper", "top", off, keep, pin, grow, beneath, stiff=5.), dict(hem=1., cuff=1.)


def bomber(w, beneath):
    k = w.k
    arm = lambda P: w.limb(P, "arm")
    off = lambda P, a: .032 - .006 * a - .012 * a * smooth(arm(P), 1.45, 1.80) + .008 * (1 - a) * bump(P[:, 1], w.waist - .01 * k, .05) - .010 * (1 - a) * smooth(w.waist - .07 * k - P[:, 1], -.01, .03)
    keep = dict(hem=over_hips(w, .085), cuff=w.cuff(1.84, .25), neck=w.line(.030))
    pin = lambda P, W, c: np.maximum.reduce([1 - smooth(c["neck"], .0, .03), .9 * (1 - smooth(c["hem"], .0, .03)), .9 * (1 - smooth(c["cuff"], .0, .02)) * (arm(P) > 1),
                                             .10 * bump(P[:, 0], 0, .02) * (P[:, 2] < w.J["spine_01"][2])])
    grow = lambda P, W, c: .16 + .35 * bump(arm(P), 1.0, .20) + .45 * bump(arm(P), 1.6, .12) + .6 * bump(P[:, 1], w.waist - .01 * k, .06) * (arm(P) < .1) + .3 * bump(arm(P), .2, .2)
    return Cloth(w, "bomber", "top", off, keep, pin, grow, beneath, gap=.005, stiff=6., mass=.45), {}


def armhole(w):
    """Above 0 on what has no sleeves: as far out as the shoulder, and all round under the arm."""
    pit = w.J["upperarm_l"]
    return lambda P, W: np.where(w.arms(W) > .75, -.06, abs(pit[0]) + .012 * w.k - np.abs(P[:, 0]) + 1.5 * np.maximum(pit[1] - .135 * w.k - P[:, 1], 0))


def gilet(w, beneath):
    k = w.k
    off = lambda P, a: .034 + 0 * a
    hole = armhole(w)
    keep = dict(hem=over_hips(w, .115), cuff=hole, neck=w.line(.030))
    pin = lambda P, W, c: np.maximum(1 - smooth(c["neck"], .0, .03), .15)
    grow = lambda P, W, c: .05 + 0 * P[:, 0]
    g = Cloth(w, "gilet", "top", off, keep, pin, grow, beneath, gap=.006, stiff=8., mass=.4, puff=.1)
    g.bend(lambda P, W: .010 * np.abs(np.sin(np.pi * (P[:, 1] - w.waist) / .062)) ** .6 * smooth(np.minimum(keep["hem"](P, W), np.minimum(hole(P, W), np.abs(P[:, 0]) + .02 * (P[:, 2] > 0))), .004, .022) - .004)
    return g, dict(hem=1., cuff=1.)


def long_coat(w, beneath):
    k = w.k
    arm = lambda P: w.limb(P, "arm")
    off = lambda P, a: .030 - .004 * a - .006 * a * smooth(arm(P), 1.2, 1.85)
    keep = dict(hem=over_hips(w, .10), cuff=w.cuff(1.92, .25), neck=w.line(.030))
    pin = lambda P, W, c: np.maximum.reduce([1 - smooth(c["neck"], .0, .03), .9 * (1 - smooth(c["hem"], .0, .03)), .12 * bump(P[:, 0], 0, .03) * (P[:, 2] < w.J["spine_01"][2])])
    grow = lambda P, W, c: .10 + .35 * bump(arm(P), 1.0, .20) + .25 * bump(arm(P), .2, .2) + .3 * bump(P[:, 1], w.waist + .03, .05) * (arm(P) < .1)
    return Cloth(w, "long_coat", "top", off, keep, pin, grow, beneath, gap=.005, stiff=5., mass=.5), dict(cuff=1.)


def skirt(w, g, beneath):
    """The coat below the hips: one tube from the cut edge down to the shins, open behind and in front for the legs."""
    J, k = w.J, w.k
    edge = g.Pf[g.lines["hem"]]
    c = np.array([0, 0, edge[:, 2].mean()])
    th0 = np.arctan2(edge[:, 0], -(edge[:, 2] - c[2]))
    i = np.argsort(th0)
    n, rows = 144, 30
    th = np.linspace(-np.pi, np.pi, n + 1)
    r0 = np.interp(th, th0[i], np.hypot(edge[:, 0], edge[:, 2] - c[2])[i], period=2 * np.pi)
    y0 = np.interp(th, th0[i], edge[:, 1][i], period=2 * np.pi)
    low = J["calf_l"][1] - .36 * (J["calf_l"][1] - J["foot_l"][1]) - .0
    way = np.stack([np.sin(th), -np.cos(th)], 1)
    U = beneath.P[w.arms(beneath.W) < .3]
    r, rings = r0, []
    for s in np.linspace(0, 1, rows):
        y = y0 + (low - y0) * s
        near = U[np.abs(U[:, 1] - y.mean()) < .035][:, [0, 2]] - c[[0, 2]]
        # As cloth spans from leg to leg: how far the legs reach each way, and never in again further down.
        reach = (near @ way.T).max(0)
        x, z = reach * way[:, 0], reach * way[:, 1]
        hull = np.array([min((reach[j] / max(way[j] @ v, 1e-3) for j in range(n) if way[j] @ v > .2)) for v in way]) + .018
        r = np.maximum(r + .0010 * k, r0 + (np.maximum(hull, r) - r0) * smooth(s, 0, .3)) if s else r0
        flute = .0075 * smooth(s, .1, 1.) * (np.cos(th * 9 + 1.2 * np.sin(2 * th)) + .5 * np.sin(th * 15))
        rings.append(np.stack([(r + flute) * way[:, 0], y, c[2] + (r + flute) * way[:, 1]], 1))
    P = np.stack(rings)
    from scipy.ndimage import gaussian_filter
    P[2:] = gaussian_filter(P, (1.5, 0, 0), mode="nearest")[2:]
    P[:, -1] = P[:, 0]
    s = np.linspace(0, 1, rows)[:, None]
    # Both openings: the edges part a little more the further down they are. In front one side lies over the other.
    opens = smooth(s, .18, .30)
    a = np.broadcast_to(th, P.shape[:2])
    front = np.exp(-(a / .10) ** 2) * opens
    P[..., 2] -= .0035 * front * (a > 0)
    grid, wide = np.arange(rows * (n + 1)).reshape(rows, n + 1), n // 2
    dup = grid[:, wide] * 0 + np.arange(rows) + rows * (n + 1)             # the middle in front, once more for the other side
    flat = np.concatenate([P.reshape(-1, 3), P[:, wide] + np.array([0, 0, .004]) * opens])
    Q = []
    for y in range(rows - 1):
        for x in range(n):
            A, B_, C, D = grid[y, x], grid[y, x + 1], grid[y + 1, x + 1], grid[y + 1, x]
            if x + 1 == wide and y > 5:
                B_, C = (dup[y] if y > 6 else B_), dup[y + 1]
            Q.append([A, B_, C, D])
    T = S.tris(np.array(Q))
    N = normals(flat, T)
    y_, ang = flat[:, 1], np.r_[a.ravel(), np.zeros(rows)]
    if (N[:, 0] * flat[:, 0]).sum() < 0:
        T, N = T[:, ::-1], -N
    # It goes with the thigh on its own side, and below the knee mostly with the shin.
    side = smooth(flat[:, 0], -.045, .045)
    side[-rows:] = 0
    hang_ = np.r_[np.broadcast_to(s, P.shape[:2]).ravel(), s[:, 0]]
    side = .5 + (side - .5) * np.minimum(smooth(hang_, .05, .30) + .25 * np.minimum(np.abs(flat[:, 0]) / .12, 1), 1)
    knee = J["calf_l"][1]
    leg = smooth(w.J["thigh_l"][1] + .06 - y_, 0, .20) * .92
    calf = smooth(knee + .05 - y_, 0, .14) * .85
    W = np.zeros((len(flat), len(S.JN)))
    W[:, S.JI["pelvis"]] = 1 - leg
    for sd, v in (("l", 1 - side), ("r", side)):
        W[:, S.JI["thigh_" + sd]] = leg * v * (1 - calf)
        W[:, S.JI["calf_" + sd]] = leg * v * calf
    # Mostly it goes as the trousers beneath it do, so that they stay beneath, but evenly from leg to leg.
    W = .25 * W + .75 * beneath.weights(flat, 90)
    L = laplacian(T, len(flat))
    for _ in range(25):
        W = W + .5 * (L @ W - W)
    d, j = cKDTree(edge).query(flat, k=4)
    at = 1 / (d + .003)
    held = (g.Wf[g.lines["hem"]][j] * (at / at.sum(1, keepdims=True))[..., None]).sum(1)
    t = smooth(hang_, 0, .22)[:, None]
    W = held * (1 - t) + W * t
    gaps = np.where(hang_ > .2, np.minimum(np.abs(ang), np.pi - np.abs(ang)) * .2, 9.)
    return dict(P=flat, N=N, T=T, W=W, uv=np.stack([ang * .17, y_ - w.waist], 1), edge=np.minimum((hang_.max() - hang_) * (y0.mean() - low), gaps), hang=hang_)


# ------------------------------------------------------------------ bare arms


def arms(w):
    """The skin of both arms, which the head and hands leave out, in the same three tones as they."""
    import scipy.ndimage as ndi
    import looks
    b, J = w.b, w.J
    pos = b.verts[:13380]
    nrm = B.vertex_normals(pos, B.triangulate(b.faces[..., 0]))
    m = B.corners(pos, nrm, b.weights[:13380], b.uvs * [1, -1] + [0, 1], b.faces[..., 0], b.faces[..., 1])
    parts, size = [], (512, 1024)
    for i, s in enumerate("lr"):
        sx = -1 if s == "l" else 1
        a = B.split(m, np.where(m["pos"][:, 0] * sx > .1, np.minimum(w.limb(m["pos"], "arm") - .30, (w.arms(m["weights"]) - .8) * .5), -1.))[0]
        a = B.split(a, .003 - B.cuff(b, a["pos"], s) - .022)[0]
        uv, _ = places(w, a["pos"], np.where(np.arange(len(S.JN)) == S.JI["lowerarm_" + s], 1., 0) + 0 * a["weights"], a["tris"], "arm")
        # The seam of the picture runs down the inside, where the arm hangs against the body.
        t = a["tris"]
        full = np.concatenate([a[x][t] for x in ("pos", "normal", "weights", "uv")] + [uv], -1).reshape(-1, 6 + len(S.JN) + 4)
        u, inv = np.unique(np.round(full, 6), axis=0, return_inverse=True)
        e = 6 + len(S.JN)
        q = u[:, e + 2:]
        lo, hi = q.min(0), q.max(0)
        parts.append(dict(pos=u[:, :3], normal=unit(u[:, 3:6]), weights=u[:, 6:e], src=u[:, e:e + 2], uv=((q - lo) / (hi - lo) * .97 + .015) * [.5, 1] + [.5 * i, 0], tris=inv.reshape(-1, 3)))
    arm = B.merge(parts)
    img, hit = B.raster(arm["uv"], arm["tris"], np.concatenate([arm["src"], arm["pos"]], 1), *size)
    img = B.bleed(img, hit)
    src, at = img[..., :2], img[..., 2:5]
    seed = sum(map(ord, w.name))
    p = B.PEOPLE[w.name]
    mottle = .6 * B.noise3(seed, at, .009) + .4 * B.noise3(seed + 1, at, .0035)
    for tone, t in looks.SKINS.items():
        skin, aged = f"{'middleage' if p['age'] > 30 else 'young'}_{t['race']}_{p['gender']}", min(p.get("aged", .5), .35)
        full = sum(B.picture(f"skin_{x}.jpg") * v for x, v in ((skin, 1 - aged), ("old_" + skin.split("_", 1)[1], aged)) if v)
        col = B.sample(full, src) * np.array(t["skin_mul"])
        col *= 1 + mottle[..., None] * np.array([.012, .026, .028])
        col *= 1 + B.noise3(seed + 3, at, .022)[..., None] * np.array([.010, -.012, -.016])
        B_ = B.jpg(col, None, 88)
        open(f"{OUT}/{w.name}_arms_{tone}.jpg", "wb").write(B_)
    lum = B.sample(full, src).mean(-1)
    high = .0010 * (ndi.gaussian_filter(lum, 1) - ndi.gaussian_filter(lum, 6)) + .00003 * B.noise3(seed + 9, at, .0012)
    open(f"{OUT}/{w.name}_arms_normal.jpg", "wb").write(B.jpg(B.normal_map(high * 1000, 1.2), None, 88))
    for lod, count in enumerate((3600, 900, 260)):
        T = S.simplify(arm["tris"], arm["pos"], arm["normal"], .3, count, 0).astype(int)
        t, vi = S.compact(T)
        save("arms", w.name, w.J, lod, {"skin_arms": {"skin_arms": dict({x: arm[x][vi] for x in ("pos", "normal", "uv", "weights")}, tris=t)}})


# ------------------------------------------------------------------ small things


def plain_prim(P, N, W, T, uv=None, ao=None, edge=None):
    o = np.ones(len(P))
    return dict(pos=P, normal=N, weights=W, tris=T, uv=P[:, :2] if uv is None else uv, uv2=np.stack([9. * o if edge is None else edge, 9. * o], 1),
                color=np.stack([o if ao is None else ao, o, 0 * o, 0 * o], 1))


def both_sides(d):
    """A piece made for the left, and its mirror image."""
    r = dict(d, pos=d["pos"] * [-1, 1, 1], normal=d["normal"] * [-1, 1, 1], weights=d["weights"][:, S.MIRROR], tris=d["tris"][:, ::-1])
    n = len(d["pos"])
    return {k: np.concatenate([d[k], r[k] + n if k == "tris" else r[k]]) for k in d}


def merged(*ds):
    out, n = {k: [] for k in ds[0]}, 0
    for d in ds:
        for k in out:
            out[k].append(d[k] + n if k == "tris" else d[k])
        n += len(d["pos"])
    return {k: np.concatenate(v) for k, v in out.items()}


def of_part(p):
    return plain_prim(p.P, p.N, p.W, p.T, p.uv)


def shoes(w, detail):
    """Canvas shoes: a rubber sole, a low upper with a tongue and laces, and the socks above them."""
    J, k = w.J, w.k
    P, W, T = w.skin.P, w.skin.W, w.skin.T
    ank = J["foot_l"]
    on = (P[T].mean(1)[:, 0] < 0) & (P[T][..., 1].min(1) < ank[1] + .20 * k)
    t, vi = S.compact(T[on])
    p, we = P[vi], W[vi]
    L = laplacian(t, len(p))
    n = len(p)
    q, m = t, None
    p = taubin(p, L, 10)
    for _ in range(2):                            # finer, so that the cut is clean
        p, we, q = halved(p, we, q)
    L = laplacian(q, len(p))
    p = p + .5 * (L @ p - p)
    N = normals(p, q)
    fwd = -(p[:, 2] - ank[2])
    sock = dict(P=p + N * .0022, N=N)
    toe = smooth(fwd, .10 * k, .17 * k)
    up = p + N * (.0055 + .004 * toe)[:, None]
    up[:, 1] = np.maximum(up[:, 1], -.004)
    Nu = normals(up, q)
    opening = lambda x, w_: ank[1] + .004 * k + .016 * k * smooth(x[:, 2] - ank[2], -.02, .05) - .020 * k * bump(-(x[:, 2] - ank[2]), .030 * k, .03 * k) + .05 * smooth(-(x[:, 2] - ank[2]), .05 * k, .09 * k) - x[:, 1]
    Pu, Nu, Wu, Tu, line = JK.cut(up, Nu, we, q, opening)
    Pu, Nu, Wu, Tu = turned_in(Pu, Nu, Wu, Tu, opening, JK.rim(Tu, line), .010, .0030)
    Tu = S.simplify(Tu, Pu, Nu, .3, int(1900 * detail), 0).astype(int)
    Tu, v = S.compact(Tu)
    Pu, Nu, Wu = Pu[v], Nu[v], Wu[v]
    f = Pu[:, 2] - ank[2]
    upper = plain_prim(Pu, Nu, Wu, Tu, np.stack([Pu[:, 0] + Pu[:, 1], Pu[:, 2]], 1), edge=np.maximum(opening(Pu, Wu), 0) + .01)
    keep = lambda x, w_: np.minimum(ank[1] + .17 * k - x[:, 1], x[:, 1] - ank[1] + .035 * k)
    Ps, Ns, Ws, Ts, _ = JK.cut(sock["P"], N, we, q, keep)
    Ts = S.simplify(Ts, Ps, Ns, .3, int(700 * detail), 0).astype(int)
    Ts, v = S.compact(Ts)
    socks = plain_prim(Ps[v], Ns[v], Ws[v], Ts, np.stack([np.arctan2(Ps[v][:, 0] - ank[0], Ps[v][:, 2] - ank[2]) * .045, Ps[v][:, 1]], 1))
    # The sole follows the outline of the shoe and is as thick as a boot's, so that everyone stands on the same floor.
    from scipy.spatial import ConvexHull
    low = up[(up[:, 1] < .035)][:, [0, 2]]
    h = low[ConvexHull(low).vertices]
    c = h.mean(0)
    m = int(56 * max(detail, .4))
    th = np.linspace(-np.pi, np.pi, m, endpoint=False)
    d = np.stack([np.sin(th), np.cos(th)], 1)
    e, e2 = h - c, np.roll(h, -1, 0) - c
    r = np.empty(m)
    for i, v in enumerate(d):
        den = (e2 - e)[:, 1] * v[0] - (e2 - e)[:, 0] * v[1]
        t_ = (e[:, 0] * (e2 - e)[:, 1] - e[:, 1] * (e2 - e)[:, 0]) / np.where(np.abs(den) < 1e-9, 1e-9, den)
        u_ = (e[:, 0] * v[1] - e[:, 1] * v[0]) / np.where(np.abs(den) < 1e-9, 1e-9, den)
        r[i] = max(t_[(u_ > -1e-6) & (u_ < 1 + 1e-6) & (t_ > 0)], default=.05)
    r = np.convolve(np.r_[r[-2:], r, r[:2]], np.ones(5) / 5, "valid") + .0015
    rings = [(-.004, -.022), (.0005, -.0205), (.0015, -.015), (.0010, .004), (.0018, .014), (.0006, .0165), (-.006, .0165)]
    spring = lambda z: .007 * smooth(-(z - ank[2]), .13 * k, .20 * k)
    R = [np.c_[c[0] + d[:, 0] * (r + o), np.full(m, y) + spring(c[1] + d[:, 1] * (r + o)), c[1] + d[:, 1] * (r + o)] for o, y in rings]
    R.insert(0, np.c_[np.full(m, c[0]), np.full(m, -.022), np.full(m, c[1])])
    Ps = np.concatenate(R)
    Q = np.array([[y * m + x, y * m + (x + 1) % m, (y + 1) * m + (x + 1) % m, (y + 1) * m + x] for y in range(len(R) - 1) for x in range(m)])
    To = S.tris(Q)
    To = To[np.linalg.norm(np.cross(Ps[To[:, 1]] - Ps[To[:, 0]], Ps[To[:, 2]] - Ps[To[:, 0]]), axis=1) > 1e-10]
    No = normals(Ps, To)
    if (No * (Ps - [c[0], -.003, c[1]])).sum() < 0:
        To, No = To[:, ::-1], -No
    foot = JK.Under(up, we, q)
    sole = plain_prim(Ps, No, foot.weights(Ps, 24), To, np.stack([np.tile(th * .09, len(R)), Ps[:, 1]], 1))
    parts = {"canvas": upper, "sock": socks, "rubber": sole}
    if detail > .2:
        tree = bvh(up, q)
        laces = []
        for i in range(5 if detail == 1 else 3):
            z = ank[2] - (.062 + i * (.013 if detail == 1 else .024)) * k
            xs = np.linspace(-.019, .019, 9) + ank[0] - .002
            o = np.stack([xs, np.full(9, .2), np.full(9, z) + np.linspace(-.003, .003, 9) * (-1) ** i], 1)
            hit = np.array([tree.ray_cast(a_.tolist(), (0., -1., 0.), .4)[0] for a_ in o], float)
            hit[:, 1] += .0022 - .0035 * (np.abs(np.linspace(-1, 1, 9)) > .95)
            laces.append(of_part(S.tube("lace", "x", S.spline(hit, 10 if detail == 1 else 6), .0019, foot.weights, "l", 6 if detail == 1 else 4)))
        parts["lace"] = merged(*laces)
    return {"low_shoes": {m_: both_sides(d_) for m_, d_ in parts.items()}}


def boots_below(w, lod):
    """The coverall's boots as far as trousers leave them seen: their straps would come through the cloth higher up."""
    d = read_all(f"{OUT}/../work_{w.name}{f'_lod{lod}' if lod else ''}.glb", "boots")
    t, v = S.compact(d["tris"][d["pos"][d["tris"]][..., 1].min(1) < .100 * w.k])
    return {"work_boots": {"boots": {k: (t if k == "tris" else x[v]) for k, x in d.items()}}}


def halved(P, W, T):
    """Every triangle in four."""
    e = np.sort(np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]), 1)
    u, inv = np.unique(e, axis=0, return_inverse=True)
    a, b, c = (inv.ravel().reshape(3, -1) + len(P))
    x, y, z = T.T
    return (np.concatenate([P, P[u].mean(1)]), np.concatenate([W, W[u].mean(1)]),
            np.concatenate([np.stack(t, 1) for t in ((x, a, c), (a, y, b), (c, b, z), (a, b, c))]))


def gloves(w, detail, bare):
    """Over the hand as it is, a little thicker and without its nails and creases. `bare` leaves the finger ends out."""
    b, J = w.b, w.J
    pos = b.verts[:13380]
    t = B.triangulate(b.faces[..., 0])
    far = np.stack([B.cuff(b, pos, s) for s in "lr"]).max(0)
    t = t[(far[t].min(1) > -.075) & (pos[t][..., 0].max(1) < 0)]
    t, vi = S.compact(t)
    P, W = pos[vi], b.weights[:13380][vi]
    L = laplacian(t, len(P))
    P = taubin(P, L, 3 if bare else 7)
    for _ in range(3):
        W = W + .4 * (L @ W - W)
    N = normals(P, t)
    N = unit(N + .6 * (L @ N))
    cuff = lambda x, w_: B.cuff(b, x, "l") + (.030 if bare else .052)
    flare = .010 * (0 if bare else 1) * smooth(-cuff(P, W), -.030, -.002)
    P = P + N * ((.0016 if bare else .0026) + flare)[:, None]
    N = normals(P, t)

    def finger(x, w_):
        out, near = np.full(len(x), 1.), np.full(len(x), 1e9)
        for f, end in (("index", .55), ("middle", .55), ("ring", .55), ("pinky", .6), ("thumb", 1.25)):
            a, m, e = (J[f"{f}_0{i}_l"] for i in (1, 2, 3))
            one, two = seg_t(x, a, m), seg_t(x, m, e)
            at = np.where(two > 0, 1 + two, one)
            d = np.linalg.norm(x - np.where((two > 0)[:, None], m + np.clip(two, 0, 2)[:, None] * (e - m), a + np.clip(one, 0, 1)[:, None] * (m - a)), axis=1)
            out = np.where(d < near, (end - at) * .03, out)
            near = np.minimum(d, near)
        return out
    cuts = [cuff] + ([finger] if bare else [])
    edge = np.full(len(P), 9.)
    for f in cuts:
        P, N, W, t, line = JK.cut(P, N, W, t, f)
        P, N, W, t = turned_in(P, N, W, t, f, JK.rim(t, line), .007, .0014)
    edge = np.stack([np.maximum(f(P, W), 0) for f in cuts]).min(0)
    t = S.simplify(t, P, N, .3, int(4200 * detail), 0).astype(int)
    t, vi = S.compact(t)
    P, N, W = P[vi], N[vi], W[vi]
    d = plain_prim(P, N, W, t, np.stack([P[:, 0] + .4 * P[:, 1], P[:, 2] + .5 * P[:, 1]], 1), edge=edge[vi])
    return {"fingerless_gloves" if bare else "work_gloves": {"glove": both_sides(d)}}


def belts(w, on, detail):
    """The coverall's leather belt, moved on to these trousers, and one of webbing with a flat catch."""
    z = w.J["spine_01"][2]
    o = np.array([0, w.waist, z])

    def reach(a, y=0.):
        d = np.stack([np.sin(a), 0 * a, -np.cos(a)], 1)
        return S.cast(on.tree, o + [0, y, 0] + 0 * d, d, .5), d
    A = np.linspace(-np.pi, np.pi, 181)
    r = np.maximum.reduce([np.nan_to_num(reach(A, y)[0], nan=.1) for y in (-.014, 0., .014)])
    from scipy.ndimage import gaussian_filter1d, maximum_filter1d
    r = np.maximum(gaussian_filter1d(maximum_filter1d(r[:-1], 5, mode="wrap"), 3, mode="wrap"), r[:-1])
    r = np.r_[r, r[0]] + .0008
    path = f"{OUT}/../work_{w.name}{'' if detail == 1 else '_lod1' if detail > .2 else '_lod2'}.glb"
    d = read_all(path, "belt")
    p = d["pos"] + [0, w.waist - (w.J["spine_01"][1] + .035), 0]
    a, rho = np.arctan2(p[:, 0], -(p[:, 2] - z)), np.hypot(p[:, 0], p[:, 2] - z)
    bins = ((a + np.pi) / (2 * np.pi) * 60).astype(int) % 60
    inner = np.array([rho[bins == i].min() if (bins == i).any() else np.nan for i in range(60)])
    ok = ~np.isnan(inner)
    inner = np.interp(np.arange(60), np.arange(60)[ok], inner[ok], period=60)
    inner = gaussian_filter1d(inner, 1.2, mode="wrap")
    at = (np.arange(60) + .5) / 60 * 2 * np.pi - np.pi
    move = np.interp(a, A, r) - np.interp(a, at, inner, period=2 * np.pi) + .0012
    d["pos"] = p + np.stack([np.sin(a), 0 * a, -np.cos(a)], 1) * move[:, None]
    d["weights"] = on.weights(d["pos"], 40)
    n = (120, 48, 24)[(1, .3, .07).index(detail)]
    A2 = np.linspace(-np.pi, np.pi, n, endpoint=False)
    R = np.interp(A2, A, r)
    dd = np.stack([np.sin(A2), 0 * A2, -np.cos(A2)], 1)
    W = lambda q: on.weights(q, 40)
    strap = of_part(S.ribbon("web", "belt", o + dd * R[:, None], dd, .034, .0026, W, "c", closed=True))
    f = o + np.array([0, 0, -1.]) * (np.interp(0, A, r) + .0042)
    w0 = W(f[None])[0]
    still = lambda q: np.tile(w0, (len(q), 1))
    catch = [of_part(S.rbox("catch", "belt", f, np.eye(3) * [1, 1, 1], (.046, .040, .0045), .0018, still, n=4))]
    return {"leather_belt": {"belt": d}, "web_belt": {"web": strap, "catch": merged(*catch)}}


def read_all(path, mesh):
    """Every vertex array of one mesh of a finished model."""
    import json
    import struct
    d = open(path, "rb").read()
    n = struct.unpack_from("<I", d, 12)[0]
    j, blob = json.loads(d[20:20 + n]), d[28 + n:]

    def get(i):
        a = j["accessors"][i]
        v = j["bufferViews"][a["bufferView"]]
        t = {5126: np.float32, 5123: np.uint16, 5125: np.uint32, 5121: np.uint8}[a["componentType"]]
        c = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}[a["type"]]
        return np.frombuffer(blob, t, a["count"] * c, v.get("byteOffset", 0) + a.get("byteOffset", 0)).reshape(-1, c)
    p = next(m for m in j["meshes"] if m["name"] == mesh)["primitives"][0]
    at = {k: get(v).astype(float) for k, v in p["attributes"].items()}
    w = np.zeros((len(at["POSITION"]), len(S.JN)))
    np.add.at(w, (np.arange(len(w))[:, None], at["JOINTS_0"].astype(int)), at["WEIGHTS_0"])
    return dict(pos=at["POSITION"], normal=at["NORMAL"], uv=at["TEXCOORD_0"], uv2=at["TEXCOORD_1"], tangent=at["TANGENT"], weights=w, tris=get(p["indices"]).reshape(-1, 3).astype(int))


class Heads:
    """Hats, each made twice: over hair cut short, and over long hair that is tied back or hangs down."""

    def __init__(self, w):
        import extras
        import groom
        self.w, self.x = w, extras
        s = w.b
        head, _ = B.kept_skin(s)
        B.tuck(s, head)
        eye = np.mean([B.eye_shape(s, sd)[0] for sd in "lr"], 0)
        sc, _, _, _ = B.grow(w.name, s, head)
        tied = groom.Scalp(head, sc.ear, eye, "ponytail", 0, seed=5)
        n = unit(sc.at - sc.c)
        short = sc.at + n * .0055
        self.hulls = {"": extras.Hull(sc, short), "_over": extras.Hull(sc, np.concatenate([sc.at + n * .0075, groom.tied_hair(tied, s.names)["pos"]]))}
        self.head = lambda m: {**m, "weights": np.eye(len(S.JN))[np.full(len(m["pos"]), S.JI["head"])]}

    def make(self, detail):
        out = {}
        turns, rows = {1: (72, 16), .3: (36, 9), .07: (16, 5)}[detail]
        az = np.linspace(-180, 180, turns + 1)
        for kind, hull in self.hulls.items():
            back = 12 if kind else 2
            low = self.x.edge_line(9, 1, back - 12)
            # A cap of six panels with a stiff peak.
            a = np.radians(az)
            pan = .0016 * np.abs(np.sin(a * 3)) ** .5
            rings = [hull.at(az, low(az) + e, o) for e, o in ((1.2, .0015), (0, .0022), (.4, .0036))]
            for x in np.linspace(0, 1, rows)[1:]:
                e = low(az) + (90 - low(az)) * x
                rings.append(hull.at(az, e, .0036 + .012 * np.sin(np.pi * min(x * 1.05, 1)) ** .8 * (.6 + .4 * np.cos(a)) + pan * np.sin(np.pi * x)))
            rings[-1] = np.repeat(rings[-2].mean(0)[None], turns + 1, 0) + [0, .003, 0]
            crown = self.cloth(np.stack(rings), low=.004)
            m = max(int(24 * detail), 8)
            u, v = np.meshgrid(np.linspace(-1, 1, m + 1), np.linspace(0, 1, 6), indexing="ij")
            root = hull.at(u[:, 0] * 58, low(u[:, 0] * 58) + .8, .0030)
            mid = root[m // 2]
            length = .070 * np.sqrt(np.maximum(1 - np.abs(u) ** 2.6, 0))
            lay = lambda lift: root[:, None] + np.stack([0 * u, -.20 * length * v - .006 * (u ** 2) * v * 2 + lift, -length * v], -1)
            top, under = lay(.0012), lay(-.0012)
            edge = np.concatenate([top, under[:, ::-1]], 1)
            N = None
            peak = self.slab(edge)
            button = self.ball(rings[-1][0] - [0, .0015, 0], .0055, 8 if detail == 1 else 5)
            out["cap" + kind] = {"hat": merged(crown, button), "peak": peak}
            # Knitted, with its edge turned up, and a little loose at the top.
            low2 = self.x.edge_line(13, -2, back - 16)
            fold = [hull.at(az, low2(az) + e, o) for e, o in ((.5, .001), (-.6, .004), (1.2, .0075), (13, .0085), (15.5, .0060))]
            crown = [hull.at(az, low2(az) + 14 + (90 - low2(az) - 14) * x, .0050 + .014 * np.sin(np.pi * min(x, .97)) ** .7 * (.5 + .5 * x) * (1 - .4 * np.cos(a))) for x in np.linspace(0, 1, rows)]
            crown[-1] = np.repeat(crown[-2].mean(0)[None], turns + 1, 0) + [0, .002, 0]
            out["beanie" + kind] = {"knit": self.cloth(np.stack(fold + crown), .01)}
            # Thin cloth wound round and round, each turn lying on the last, with a tucked end behind one ear.
            n = {1: 46, .3: 20, .07: 8}[detail]
            az3 = np.linspace(-180, 180, turns * (2 if detail == 1 else 1) + 1)
            a3 = np.radians(az3)
            low3 = self.x.edge_line(13, -2, back - 16)
            rings = [hull.at(az3, low3(az3) + 1.5, .001)]
            for x in np.linspace(0, 1, n):
                e = low3(az3) + (90 - low3(az3)) * x
                wind = (e - 26 * np.cos(a3 - .6) * (1 - x)) / 15.5
                wind2 = (e + 22 * np.cos(a3 + .9) * (1 - x)) / 19.0
                turn = lambda q: (q % 1) ** .55 * smooth(1 - q % 1, 0, .16)
                lump = .0072 * np.maximum(turn(wind), .9 * turn(wind2 + .4)) + .0009 * np.sin(wind * 40) * smooth(1 - x, .0, .3)
                rings.append(hull.at(az3, e, .0035 + lump * smooth(1 - x, 0, .12) + .007 * np.sin(np.pi * x)))
            rings[-1] = np.repeat(rings[-2].mean(0)[None], len(az3), 0) + [0, .001, 0]
            wrap = self.cloth(np.stack(rings), 9.)
            out["head_wrap" + kind] = {"wrap": wrap}
        return out

    def cloth(self, pos, low):
        m = self.head(self.x.sheet(pos, self.w.b.names))
        T = m["tris"]
        P = m["pos"]
        T = T[np.linalg.norm(np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]]), axis=1) > 1e-11]
        n, k = pos.shape[:2]
        i = np.arange(n * k)
        d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(pos[:, k // 2], axis=0), axis=1))]
        uv = np.stack([(i % k) / (k - 1) * .58, d[i // k]], 1)
        c = P.mean(0)
        deep = np.linalg.norm(P - c, axis=1)
        L = laplacian(T, len(P))
        soft = deep
        for _ in range(6):
            soft = soft + .6 * (L @ soft - soft)
        ao = np.clip(1 + (deep - soft) * 160, .45, 1)
        return plain_prim(P, m["normal"], m["weights"], T, uv, ao=ao, edge=d[i // k] + (.012 if low < 9 else 9.))

    def slab(self, pos):
        n, k = pos.shape[:2]
        P = pos.reshape(-1, 3)
        T = S.tris(np.array([[i * k + j, i * k + j + 1, (i + 1) * k + j + 1, (i + 1) * k + j] for i in range(n - 1) for j in range(k - 1)]))
        T = T[np.linalg.norm(np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]]), axis=1) > 1e-11]
        N = normals(P, T)
        mid = N[(n // 2) * k + 2]
        if mid[1] < 0:
            T, N = T[:, ::-1], -N
        W = np.eye(len(S.JN))[np.full(len(P), S.JI["head"])]
        edge = np.minimum(np.abs(pos[..., 2] - pos[:, k // 2 - 1:k // 2, 2]).ravel(), .05)
        return plain_prim(P, N, W, T, P[:, [0, 2]], edge=edge + .008)

    def ball(self, c, r, n):
        c = np.asarray(c).reshape(3)
        t, a = np.meshgrid(np.linspace(0, np.pi / 2, max(n // 2, 3)), np.linspace(0, 2 * np.pi, n + 1), indexing="ij")
        d = np.stack([np.sin(t) * np.cos(a), np.cos(t) * .6, np.sin(t) * np.sin(a)], -1)
        m = self.head(self.x.sheet(c + d * r, self.w.b.names))
        return plain_prim(m["pos"], m["normal"], m["weights"], m["tris"], m["pos"][:, [0, 2]])


class Shirt(clothes.Work):
    """Only what clothes.py's collar needs, over another shirt."""

    def __init__(self, w, g):
        self.b, self.J, self.k, self.ring, self.parts, self.name = w.b, w.J, w.k, clothes.neck_ring(w.b), [], w.name
        self.canon, self.tree, self.g = self, bvh(g.Pf, g.Tf), JK.Under(g.Pf, g.Wf, g.Tf)

    def cloth_w(self, P):
        return self.g.weights(P, 12)


TRIANGLES = dict(tee=9000, work_shirt=10000, jumper=10000, trousers=11000, cargo_trousers=12000, bomber=11000, gilet=10000, long_coat=9000)


def hidden(w, P, W):
    """What a closed coat, and one with sleeves, covers."""
    torso = smooth(P[:, 1], w.waist - .05, w.waist - .02) * smooth(-w.neck(P), .045, .060) * smooth(armhole(w)(P, W), .018, .030)
    sleeve = smooth(1.72 - w.limb(P, "arm"), 0, .1)
    both = smooth(P[:, 1], w.waist - .05, w.waist - .02) * smooth(-w.neck(P), .045, .060)
    return torso, np.where(w.sleeve(P, W) > 0, sleeve, both)


def main():
    only = next((a[5:].split(",") for a in sys.argv[1:] if a.startswith("only=")), None)
    who = [a for a in sys.argv[1:] if not a.startswith("only=")] or S.BODIES
    want = lambda *n: only is None or any(x in only for x in n)
    os.makedirs(OUT, exist_ok=True)
    ring = S.neck_ring
    S.neck_ring = lambda b: dict(ring(b), r=.045 * ring(b)["k"])      # cloth up to the neck all round, for any neck line
    cl = clothes.K.Cloth()
    S.neck_ring = ring
    for name in who:
        w = Who(name, cl)
        if want("arms"):
            arms(w)
        heads = Heads(w) if want("cap", "beanie", "head_wrap") else None
        skin = (w.skin.P, w.skin.W, w.skin.T)
        shod = join(skin, JK.read(f"{OUT}/../work_{name}.glb", ["boots"]))
        made, lying = {}, lambda g: (g.P, g.W, g.T)
        outer = want("jumper", "bomber", "gilet", "long_coat")
        if want("tee"):
            made["tee"] = tee(w)
        if want("trousers", "leather_belt", "web_belt"):
            made["trousers"] = trousers(w, shod)
        if want("cargo_trousers") or outer:
            made["cargo_trousers"] = trousers(w, shod, True)
        if want("work_shirt") or outer:
            made["work_shirt"] = work_shirt(w)
        if outer:
            legs = lying(made["cargo_trousers"][0])
            w.legs = JK.Under(*legs)
            girt = belts(w, JK.Under(*legs), 1)["web_belt"]
            strap = [(girt[m]["pos"], girt[m]["weights"], girt[m]["tris"]) for m in girt]
            made["jumper"] = jumper(w, join(skin, legs, *strap))
            over = join(legs, *strap, lying(made["jumper"][0]), lying(made["work_shirt"][0]))
            for n, f in (("bomber", bomber), ("gilet", gilet), ("long_coat", long_coat)):
                if want(n):
                    made[n] = f(w, over)
        for lod, part in enumerate(LODS):
            small = {}
            if want("work_boots", "low_shoes"):
                small.update(boots_below(w, lod))
                small.update(shoes(w, part))
            if want("work_gloves", "fingerless_gloves"):
                small.update(gloves(w, part, False))
                small.update(gloves(w, part, True))
            if want("leather_belt", "web_belt"):
                small.update(belts(w, JK.Under(*lying(made["trousers"][0])), part))
            if heads:
                small.update(heads.make(part))
            for n, prims in small.items():
                save(n, name, w.J, lod, {n: prims})
            for n, (g, hems) in made.items():
                if not want(n):
                    continue
                g.finish(int(TRIANGLES[n] * part), hems)
                prims = g.prims(bvh(np.concatenate([g.Pf, w.skin.P]), np.concatenate([g.Tf, w.skin.T + len(g.Pf)])), lambda P, W: hidden(w, P, W))
                meshes = {n: prims}
                edges(w, n, g, prims, over if outer else None, lod)
                if n in ("tee", "work_shirt", "jumper", "bomber", "long_coat"):
                    if lod == 0:
                        at = (.34, .40) if n in ("tee", "work_shirt") else (.34, .42, .5)
                        g.patch = JK.patch(JK.Under(g.Pf, g.Wf, g.Tf).tree, w.b, at)
                        g.patch = plain_prim(g.patch[0], g.patch[1], JK.Under(g.Pf, g.Wf, g.Tf).weights(g.patch[0], 6), g.patch[2], g.patch[3])
                    if lod < 2:
                        meshes[n + "_patch"] = {"patch": g.patch}
                save(n, name, w.J, lod, meshes)
                S.log(name, n, lod, {m: len(p["tris"]) for m, p in prims.items()})


def edges(w, n, g, prims, over, lod):
    """Collars, knitted bands and the coat's skirt."""
    k, fine = w.k, (1, .5, .25)[lod]
    if n == "work_shirt" and lod < 2:
        s = Shirt(w, g)
        s.collar()
        c = s.parts[0]
        prims["collar"] = of_part(c)
        y = c.f[:, 1]
        prims["collar"]["color"][:, 2:] = (1 - smooth(y - y.min() - np.ptp(y) * .5, .046 * k, .056 * k))[:, None]      # a coat hides what folds down
    if n not in ("tee", "jumper", "bomber", "gilet", "long_coat"):
        return
    ring = clothes.neck_ring(w.b)
    close = n in ("tee", "jumper")                 # these lie on the neck itself
    lie = w.bare if close else over
    tall = dict(tee=.016, jumper=.030, bomber=.040).get(n, .056) * k
    todo = [(g.lines["neck"], ring["c"], ring["R"], tall, 1, .003 if close else .006, .0015 if close else .003, 96, .24)]
    if n == "bomber":
        h = g.Pf[g.lines["hem"]]
        todo.append((g.lines["hem"], np.array([0, h[:, 1].mean(), h[:, 2].mean()]), np.eye(3), .058 * k, -1, .006, .004, 112, .28))
        for s, sx in (("l", -1), ("r", 1)):
            line = g.lines["cuff"][g.Pf[g.lines["cuff"]][:, 0] * sx > 0]
            axis = unit(w.J["hand_" + s] - w.J["lowerarm_" + s])
            z = unit(np.cross(np.cross(axis, [0, 0, 1.]), axis))
            e = g.Pf[line]
            todo.append((line, w.J["lowerarm_" + s] + axis * ((e - w.J["lowerarm_" + s]) @ axis).mean(), np.stack([np.cross(axis, z), axis, z], 1), .048 * k, 1, .004, .003, 48, .11))
    out = []
    for line, o, R, tall, way, gap, puff, m, far in todo:
        p, nn, t, uv = JK.band(g.Pf[line], o, R, lie.tree, tall, way, gap, puff, rows=7 if lod == 0 else 4, n=max(int(m * fine), 16), far=far, even=3)
        d, i = cKDTree(g.Pf[line]).query(p, k=4)
        v = 1 / (d + .003)
        held = (g.Wf[line[i]] * (v / v.sum(1, keepdims=True))[..., None]).sum(1)
        s = smooth(uv[:, 1:] / uv[:, 1].max(), .1, 1.)
        out.append(plain_prim(p, nn, held * (1 - s) + lie.weights(p) * s, t, uv, ao=np.full(len(p), .9)))
    prims["stand" if n in ("gilet", "long_coat") else "rib"] = merged(*out)
    if n == "long_coat":
        s = skirt(w, g, w.legs)
        T = s["T"] if lod == 0 else S.simplify(s["T"], s["P"], s["N"], .2, int(7000 * LODS[lod]), 1).astype(int)
        o = np.ones(len(s["P"]))
        d = plain_prim(s["P"], s["N"], s["W"], T, s["uv"], edge=s["edge"])
        d["color"][:, 1] = (s["P"][:, 2] < w.J["spine_01"][2]) * o
        t, v = S.compact(T)
        d["color"][:, 2:] = 0
        prims["skirt"] = {x: (t if x == "tris" else y[v]) for x, y in d.items()}


if __name__ == "__main__":
    main()
