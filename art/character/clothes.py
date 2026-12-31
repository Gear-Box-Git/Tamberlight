"""Builds work clothes for every body: `python art/character/clothes.py`.

A roomy coverall with sewn-on pockets, knee patches and a zip, bloused over work boots, with a belt through loops.
clothes_sim.py cuts and hangs the cloth; the boots' leather and the machinery come from suits.py. PersonRig hides
the skin suit under it, so an undershirt fills the neck.

The coverall is painted nearly white and coloured by its material, "suit", so that anybody can have their own
colour. Boots, belt, undershirt and metal use "suit_gear" and keep theirs. Both materials are the files
work_suit.tres and work_gear.tres (the .import files name them): they add a fine weave and leather grain, which
repeat over the second UV set, to the pictures baked here.

TL_WORK_ONLY=body_m builds only that body. TL_SUIT_NOBAKE=1 leaves the pictures alone.
"""
import os

import numpy as np
from scipy.ndimage import gaussian_filter

import clothes_sim as K
import mh
import suits as S
from clothes_paint import paint_part
from suits import bvh, frame, lathe, limb_xy, one_bone, polar, rbox, ribbon, smooth, unit

S.FILES = dict(model="work", picture="work")
S.TINT = (.105, .165, .200)                     # washed blue, linear
S.BUDGET = {"coverall": (23000, 5200, 1700), "boots": (5200, 1300, 640), "belt": (2600, 560, 130)}
FAR = ("cloth_l", "cloth_r", "collar", "undershirt", "cuff", "chest", "chest_flap", "seat", "thigh", "thigh_flap", "knee", "waistbelt", "boot", "sole",
       "boot_collar")
WEAVE = .046                                     # metres that one repeat of the fine pictures covers
METAL = ("zip", "button", "metal", "slider")


def neck_ring(b):
    """The hole for the neck: an ordinary collar, not a helmet's ring."""
    k = S.scale(b)
    n = b.joints["neck_01"]
    return dict(c=np.array([0, n[1] - .010 * k, n[2] - .010 * k]), R=S.rot([1, 0, 0], -15), r=.084 * k, k=k)


S.neck_ring = neck_ring
S.paint_part = paint_part


def box(cx, cy, hw, hh, r=.012, n=72):
    """Outline of a rounded rectangle."""
    return S.round_poly([(cx - hw, cy - hh), (cx + hw, cy - hh), (cx + hw, cy + hh), (cx - hw, cy + hh)], r, n)


def inside(o, x, y):
    """Distance inside a closed outline; negative outside."""
    p = np.stack([x, y], -1)
    a, d = o, np.roll(o, -1, 0) - o
    out, odd = np.empty(len(p)), np.empty(len(p), bool)
    for i in range(0, len(p), 4000):
        q = p[i:i + 4000, None] - a
        t = np.clip((q * d).sum(-1) / (d * d).sum(-1), 0, 1)
        out[i:i + 4000] = np.linalg.norm(q - t[..., None] * d, axis=-1).min(1)
        cross = (q[..., 1] < 0) != (q[..., 1] < d[:, 1])
        odd[i:i + 4000] = (cross & (q[..., 0] < q[..., 1] * d[:, 0] / np.where(d[:, 1] == 0, 1, d[:, 1]))).sum(1) % 2 == 1
    return np.where(odd, out, -out)


class Work(S.Suit):
    def __init__(self, name, cl, folds, canon=None):
        self.b, self.cl, self.name = S.shaped(name), cl, name
        # The seat stretches evenly between the legs.
        W = self.b.weights[cl.src]
        L, on = S.laplacian(cl.Q0, len(W)), K.crotch(self.b.verts[cl.src], self.b.joints)[:, None]
        for _ in range(12):
            W = W + on * (L @ W - W)
        weights = self.b.weights.copy()
        weights[cl.src] = W
        self.b = self.b._replace(weights=weights)
        self.canon = canon or self
        self.J, self.k = self.b.joints, S.scale(self.b)
        self.ring = neck_ring(self.b)
        self.beltline = self.J["spine_01"][1] + .035
        self.parts, self.hits, self.under, self.near = [], {}, [], []
        self.cloth(folds)
        if canon is None:                        # find what lies under the pockets, and flatten that
            self.pockets()
            m = np.zeros(len(self.B3))
            m[np.unique(self.Q3[np.concatenate(self.near)])] = 1
            L = S.laplacian(self.Q3, len(m))
            for _ in range(5):
                m = .5 * m + .5 * (L @ m)
            self.lies = m
            self.parts, self.hits, self.under = [], {}, []
            del self.tri_tree
            self.cloth(self.folds)
        self.tree = bvh(self.P3, self.Q3)
        self.cw = S.cKDTree(self.C2)
        self.boots()
        self.pockets()
        self.front()
        self.collar()
        self.cuffs()
        self.belt()
        self.trim()
        for p in self.parts:
            assert np.isfinite(p.P).all(), p.name

    def add(self, p):
        if p.paint in METAL:
            p.info["mat"] = "gear"
        return super().add(p)

    # ---- cloth

    def cloth(self, folds):
        cl, J = self.cl, self.J
        Q2, _, M2 = cl.levels[1]
        Q3, m3, _ = cl.levels[2]
        B2 = M2 @ cl.cage(self.b)
        fr = self.frames(B2, Q2)
        if folds is None:
            _, q = K.sim(cl, self.b, self.ring)
            d = q - B2
            L2 = S.laplacian(Q2, len(d))
            d = d + .5 * (L2 @ d - d)
            # Above the cuffs and the boots the simulation crumples finer than its own mesh.
            t = np.maximum(*(S.seg_t(B2, J["lowerarm_" + s], J["hand_" + s]) for s in "lr"))
            fine = smooth(t, .25, .45) * (np.abs(B2[:, 0]) > .2) * (B2[:, 1] > 1.0) + (1 - smooth(B2[:, 1], .32, .36))
            for _ in range(12):
                d = d + .5 * fine[:, None] * (L2 @ d - d)
            d *= np.minimum(1, .035 / np.maximum(np.linalg.norm(d, axis=1), 1e-9))[:, None]
            # Limbs, and the cloth under the pockets, become symmetric; the rest of the torso keeps its own folds.
            mir = S.cKDTree(B2).query(B2 * [-1, 1, 1])[1]
            left = B2[:, 0] < 0
            dm, w = d[mir] * [-1, 1, 1], self.limbs(B2, M2 @ self.b.weights[cl.src])[:, None]
            d = np.where(left[:, None], d, d * (1 - w) + dm * w)
            d[np.abs(B2[:, 0]) < 1e-6, 0] = 0
            d *= (1 - .6 * K.crotch(B2, J))[:, None]
            d *= (1 - .75 * np.exp(-((B2[:, 1] - self.beltline) / .022) ** 2) * (np.abs(B2[:, 0]) < .24))[:, None]
            self.folds = folds = np.einsum("nij,nj->ni", fr, d)
        C2 = B2 + np.einsum("nij,ni->nj", fr, folds) * self.k
        # Tuck the trousers into the boots and the sleeves into the cuffs.
        P0 = self.b.verts[cl.src]
        L = S.laplacian(cl.Q0, len(P0))
        tight = S.taubin(P0, L, 4)
        tight = M2 @ (tight + S.normals(tight, cl.Q0) * .006)
        top = self.boot_top = .262 * self.k
        s = 1 - smooth(B2[:, 1], top - .020, top + .004)
        for sd in "lr":
            t = S.seg_t(B2, J["lowerarm_" + sd], J["hand_" + sd])
            s = np.maximum(s, smooth(t, .82, .88) * (np.sign(B2[:, 0]) == (-1 if sd == "l" else 1)) * (np.abs(B2[:, 0]) > .2))
        C2 = C2 * (1 - s[:, None]) + tight * s[:, None]
        # The trousers belly out over the boot's rim, hang a little below it, and turn in behind it.
        skin = bvh(self.b.verts, S.tris(self.tights()))
        for sd, sx in (("l", -1), ("r", 1)):
            f = self.leg_frames(sd)["calf"]
            fit = self.ring_fit(skin, f, (J["calf_l"][1] - top) / (J["calf_l"][1] - J["foot_l"][1]), 4)
            rel = C2 - f["o"]
            h = rel @ f["a"]
            rad = rel - np.outer(h, f["a"])
            rho = np.linalg.norm(rad, axis=1)
            rim = fit(np.arctan2(rad @ f["d1"], rad @ f["d0"])) + .0290
            hh = B2[:, 1] - top
            g, near = smooth(hh, .002, .012), 1 - smooth(hh, .030, .075)
            want = np.minimum(rho, rim - .016) * (1 - g) + np.maximum(rho, rim + .005) * g
            on = (B2[:, 0] * sx > 0) & (np.abs(B2[:, 0]) < .3) & (hh < .08)
            C2 = C2 + rad * (on * near * (want / np.maximum(rho, 1e-6) - 1))[:, None]
            C2[:, 1] -= .021 * self.k * on * g * (1 - smooth(hh, .012, .055))
        # Round the neck the cloth runs up between the undershirt and the collar's stand.
        g = self.ring
        nf, fit = self.neck_fit()
        rel = C2 - nf["o"]
        h, rad = rel @ nf["a"], rel - np.outer(rel @ nf["a"], nf["a"])
        rho = np.linalg.norm(rad, axis=1)
        want = fit(np.arctan2(rad @ nf["d1"], rad @ nf["d0"])) + (.0080 + 1.1 * np.maximum(-.014 - h / self.k, 0)) * self.k
        w = (1 - smooth(rho - want, .036, .066)) * smooth(h, -.055, -.040) * (rho < .2)
        C2 = C2 - rad * (w * np.maximum(1 - want / np.maximum(rho, 1e-6), 0))[:, None]
        over = np.maximum(h - .016 * self.k, 0) * (rho < .13)
        C2 = C2 - np.outer(over, nf["a"])
        W2 = M2 @ self.b.weights[cl.src]
        L2 = S.laplacian(Q2, len(W2))
        for _ in range(14):
            W2 = .5 * W2 + .5 * (L2 @ W2)
        # Under the arms the cloth hangs in a pouch that would turn inside out when the arm comes forward or up.
        def pit(wide):
            far = [np.linalg.norm(B2 - J["upperarm_" + sd] - np.array([sx * .009, -.105, 0]) * self.k, axis=1) for sd, sx in (("l", -1), ("r", 1))]
            return np.exp(-(np.minimum(*far) / (wide * self.k)) ** 2)[:, None]
        near, wider = pit(.055), pit(.080)
        for _ in range(80):
            C2 = C2 + .6 * near * (L2 @ C2 - C2)
            W2 = W2 + .6 * wider * (L2 @ W2 - W2)
        self.C2, self.W2 = C2, W2 / W2.sum(1, keepdims=True)
        first = self.canon is self
        self.B3 = m3 @ B2 if first else self.canon.B3
        P = m3 @ C2
        if first:
            self.limb = self.limbs(self.B3, m3 @ (M2 @ self.b.weights[cl.src]))
            self.bell = self.creases(self.B3, self.limb)
            self.twin = S.cKDTree(self.B3).query(self.B3 * [-1, 1, 1])[1]
        P = P + S.normals(P, Q3) * (self.canon.bell * self.k)[:, None]
        # What is sewn on lies a little flatter than the folds under it.
        L3 = S.laplacian(Q3, len(P))
        flat = P
        for _ in range(24):
            flat = flat + .5 * (L3 @ flat - flat)
        m = getattr(self.canon, "lies", np.zeros(len(P)))[:, None]
        P, W3 = P * (1 - m) + flat * m, m3 @ self.W2
        # What is sewn on is made for the left and mirrored, so the right must match it to the hair.
        c = self.canon
        w = (c.limb * (c.B3[:, 0] > 1e-6))[:, None]
        same = lambda v, sign: v * (1 - w) + (v[c.twin] * sign) * w
        P, flat, W3 = same(P, [-1, 1, 1]), same(flat, [-1, 1, 1]), W3 * (1 - w) + W3[c.twin][:, S.MIRROR] * w
        x = c.B3[:, 0]                            # neither half of the seat folds over the other
        P[:, 0] = np.where(np.abs(x) < 1e-6, 0, np.where(x < 0, np.minimum(P[:, 0], .3 * np.maximum(x, -.004)), np.maximum(P[:, 0], .3 * np.minimum(x, .004))))
        N = S.normals(P, Q3)
        self.P3, self.Q3, self.W3, self.Nflat = P, Q3, W3, S.normals(flat, Q3)
        if first:
            self.cloth_uv(Q3)
            self.sleeve_uv()
        for sd, (F, vi, uv, ch) in self.canon.halves.items():
            self.add(S.Part("cloth_" + sd, "coverall", P[vi], F, uv, W3[vi], "c", ch, np.zeros((len(vi), 3)), "cloth", N[vi], base=self.canon.B3[vi]))

    def sleeve_uv(self):
        """Unrolls the sleeves round the arm, cut along both sides. Flattened as they fall, the forearms are
        nearly closed tubes and shrink to a tenth."""
        F, vi, uv, ch = self.halves["l"]
        B, fr = self.B3[vi], self.arm_frames("l")
        su, tu = limb_xy(B, fr["upper"])
        sl, tl = limb_xy(B, fr["lower"])
        low = smooth(su, fr["upper"]["L"] - .06, fr["upper"]["L"] + .06)
        wrap = lambda a: (a + np.pi) % (2 * np.pi) - np.pi
        round_, along = tu + wrap(tl - tu) * low, su * (1 - low) + (fr["upper"]["L"] + sl) * low
        arm = np.isin(ch, (2, 3))
        f = arm[F].all(1)
        c = np.cos(round_)[F].mean(1)
        label = np.where(f, np.where(c > 0, 3, 2), ch[F[:, 0]])
        old, at = np.unique(np.c_[F.ravel(), label.repeat(4)], axis=0, return_inverse=True)
        k, ch = old.T
        uv = uv[k].copy()
        for n, mid in ((2, np.pi), (3, 0)):
            on = (ch == n) & arm[k]
            uv[on] = np.stack([wrap(round_[k] - mid) * .056, along[k]], -1)[on]
        F = at.reshape(-1, 4)
        self.halves = {"l": (F, vi[k], uv, ch), "r": (F[:, ::-1], self.halves["r"][1][k], uv.copy(), ch)}

    def limbs(self, B, W):
        lim = [S.JI[n + s] for n in ("upperarm", "lowerarm", "hand", "thigh", "calf", "foot") for s in ("_l", "_r")]
        w = smooth(W[:, lim].sum(1), .02, .30)
        x, y = np.abs(B[:, 0]), B[:, 1]
        front = B[:, 2] < self.J["neck_01"][2]
        for cy, hh, on in ((self.J["spine_03"][1] + .075, .066, front), (self.beltline - .115, .09, x < .2)):
            w = np.maximum(w, on * smooth(np.minimum(np.minimum(x - .03, .150 - x), hh - np.abs(y - cy)), -.03, .0))
        return w

    def creases(self, B, w):
        """Sharper folds than the simulation makes, where cloth bunches: height in metres."""
        left = self._creases(B * np.where(B[:, :1] > 0, [-1, 1, 1], 1))
        return self._creases(B) * (1 - w) + left * w

    def _creases(self, B):
        J, h = self.J, np.zeros(len(B))
        n1, n2 = S.fbm(B, 13, 2, 71), S.fbm(B, 13, 2, 72)
        warp = (S.fbm(B, 9, 2, 73) - .5) * .05

        def bunch(s, arc, pitch, tilt, amp):
            """Slanting folds both ways that come and go, so they join in zigzags."""
            out = 0
            for sg, n in ((1, n1), (-1, n2)):
                f = np.abs(np.cos(np.pi * (s + sg * tilt * arc + warp) / pitch)) ** .8
                out = out + f * smooth(n, .42, .62) * amp
            return out

        y0, belt = J["thigh_l"][1], self.beltline
        ax = np.abs(B[:, 0])
        sd = np.where(B[:, 0] < 0, 0, 1)
        for i, s in enumerate("lr"):
            on = sd == i
            arm = on & (ax > .19) & (B[:, 1] > 1.0)
            f = self.arm_frames(s)
            su, tu = limb_xy(B, f["upper"])
            sl, tl = limb_xy(B, f["lower"])
            q, th = np.where(su < f["upper"]["L"], su - f["upper"]["L"], sl), np.where(su < f["upper"]["L"], tu, tl)
            m = np.exp(-(q / .055) ** 2) * (.35 + .65 * smooth(-np.cos(th), -.5, .5)) * arm
            h += bunch(q, th * .055, .024, .35, .0052 * m)
            m = np.exp(-((sl - f["lower"]["L"] * .74) / .022) ** 2) * arm
            h += bunch(sl, th * .045, .027, .20, .0030 * m)
            m = np.exp(-((su - .105) / .045) ** 2) * (.45 + .55 * smooth(-np.cos(tu), -.4, .6)) * arm
            h += bunch(su, tu * .060, .036, .50, .0046 * m)
            f = self.leg_frames(s)
            leg = on & (ax < .33) & (B[:, 1] < y0 - .08)
            st, tt = limb_xy(B, f["thigh"])
            sc, tc = limb_xy(B, f["calf"])
            up = st < f["thigh"]["L"]
            q, th = np.where(up, st - f["thigh"]["L"], sc), np.where(up, tt, tc)
            m = np.exp(-((q - .01) / .075) ** 2) * smooth(-np.cos(th), -.55, .4) * leg
            h += bunch(q, th * .075, .031, .32, .0068 * m)
            m = smooth(B[:, 1], .262, .285) * np.exp(-((B[:, 1] - .30) / .045) ** 2) * leg
            h += bunch(B[:, 1], th * .06, .030, .12, .0060 * m)
            m = np.exp(-((st - .20) / .09) ** 2) * smooth(np.cos(tt), -.1, .6) * leg      # long folds down the thigh
            h += bunch(tt * .095, st, .042, .30, .0030 * m)
        # Folds fan out from the crotch and from the armpits.
        for cx, cy, amp, r0, on in ((.0, y0 - .085, .0060, .110, ax < .24), (.185, J["upperarm_l"][1] - .115, .0050, .090, ax < .21)):
            dx, dy = ax - cx, B[:, 1] - cy
            r, a = np.hypot(dx, dy), np.arctan2(dy, np.abs(dx) + 1e-6)
            fan = np.abs(np.cos(a * 5.2 + warp * 40 + 2 * n1)) ** .8 * smooth(n2, .40, .58)
            h += amp * fan * smooth(r, .02, .06) * np.exp(-(r / r0) ** 2) * on
        # Gathered by the belt.
        m = (np.exp(-((B[:, 1] - belt - .042) / .030) ** 2) + .7 * np.exp(-((B[:, 1] - belt + .046) / .024) ** 2)) * smooth(np.abs(B[:, 1] - belt), .019, .032) * (ax < .24) * smooth(ax, .02, .05)
        arc = np.arctan2(B[:, 0], -(B[:, 2] - J["spine_01"][2])) * .15
        h += .0036 * m * np.abs(np.cos(np.pi * (arc + warp * .8) / .031)) ** .8 * smooth(n1, .36, .6)
        return h

    # ---- things sewn on the cloth

    def lay(self, name, project, x, y, h):
        """Points at height h over the cloth. `project` gives rays on body_m; every body reuses what they hit."""
        c = self.canon
        if name not in c.hits:
            o, d = project(np.asarray(x, float), np.asarray(y, float))
            tri, ba, T = np.zeros(len(o), int), np.zeros((len(o), 3)), S.tris(c.Q3)
            if not hasattr(c, "tri_tree"):
                c.tri_tree = bvh(c.P3, T)
            for i in range(len(o)):
                p, _, f, _ = c.tri_tree.ray_cast(o[i].tolist(), d[i].tolist(), 1.)
                assert p is not None, f"{name} misses the cloth at {x[i]:.3f} {y[i]:.3f}"
                a, b, q = c.P3[T[f]]
                M = np.stack([b - a, q - a], 1)
                u, v = np.linalg.lstsq(M, np.array(p) - a, rcond=None)[0]
                tri[i], ba[i] = f, (1 - u - v, u, v)
            c.hits[name] = T[tri], ba, tri
        T, ba, _ = c.hits[name]
        get = lambda v: np.einsum("nkj,nk->nj", v[T], ba)
        n = unit(get(self.Nflat))
        self.skin = get(self.W3)
        return get(self.P3) + n * np.asarray(h)[:, None]

    def patch(self, name, project, o, th, swell=lambda x, y, e: 0 * x, side="l", R=.0013, lip=-.005, paint="patch", cover=True, **kw):
        """A piece of cloth with outline o sewn on, thicker by swell(x, y, distance from the edge)."""
        def surf(x, y, h):
            e = inside(o, x, y)
            low = smooth(h, 0, th * .5)
            return self.lay(name, project, x, y, h + low * swell(x, y, e))
        self.add(S.shell(name, "coverall", surf, o, th, lambda p: self.skin, side, R=R, lip=lip, paint=paint, ref=np.array([0, 0, 0.]), **kw))
        p = self.parts[-1]
        n = np.cross(p.P[p.T[:, 1]] - p.P[p.T[:, 0]], p.P[p.T[:, 2]] - p.P[p.T[:, 0]]).sum(0)
        if n @ self.Nflat[self.canon.hits[name][0][:, 0]].mean(0) < 0:
            p.T, p.N = p.T[:, ::-1], -p.N
        if cover and self.canon is self:        # the cloth hidden under it goes
            lo, hi = o.min(0), o.max(0)
            X, Y = [a.ravel() for a in np.meshgrid(np.arange(lo[0], hi[0], .002), np.arange(lo[1], hi[1], .002))]
            e = inside(o, X, Y)
            on = e > -.002
            self.lay(name + "?", project, X[on], Y[on], 0 * X[on])
            hit = self.hits.pop(name + "?")[2] % len(self.Q3)
            self.near.append(hit)
            self.under.append(np.setdiff1d(hit, hit[e[on] < .0065]))
        return p

    def strip(self, name, project, path, width, th, side="c", paint="strip", lip=-.004, mesh="coverall", **kw):
        """A narrow piece along a path of canonical (x, y)."""
        path = np.asarray(path, float)
        t = unit(np.gradient(path, axis=0))
        w = width / 2
        r = min(.0011, th * .6)
        cs = np.array([(-w, lip), (-w, th - r), (-w + r * .3, th - r * .3), (-w + r, th), (-w * .3, th), (w * .3, th), (w - r, th), (w - r * .3, th - r * .3), (w, th - r), (w, lip)])
        q = path[:, None] + cs[None, :, :1] * np.stack([-t[:, 1], t[:, 0]], -1)[:, None]
        h = np.broadcast_to(cs[None, :, 1], q.shape[:2]).copy()
        h[0], h[-1] = lip, lip                    # the ends go into the cloth
        s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))]
        P = self.lay(name, project, q[..., 0].ravel(), q[..., 1].ravel(), h.ravel())
        x = np.r_[0, np.cumsum(np.linalg.norm(np.diff(cs, axis=0), axis=1))]
        uv = np.stack(np.broadcast_arrays(x[None], s[:, None]), -1).reshape(-1, 2)
        f = np.stack(np.broadcast_arrays(cs[None, :, 0], s[:, None], w - np.abs(cs[None, :, 0])), -1).reshape(-1, 3)
        Q = S.grid_quads(len(path), len(cs))
        n = np.cross(P[Q[:, 2]] - P[Q[:, 0]], P[Q[:, 3]] - P[Q[:, 1]]).sum(0)
        if n @ self.Nflat[self.canon.hits[name][0][:, 0]].mean(0) < 0:
            Q = Q[:, ::-1]
        return self.add(S.Part(name, mesh, P, Q, uv, self.skin, side, f=f, paint=paint, length=s[-1], width=width, **kw))

    def spot(self, name, project, x, y, h):
        """A rigid place on the cloth: a frame whose axis points out, and its weights."""
        d = .006
        P = self.lay(name, project, np.array([x, x + d, x]), np.array([y, y, y + d]), np.zeros(3))
        w = self.skin[0]
        n = unit(np.cross(P[1] - P[0], P[2] - P[0]))
        T, _, _ = self.canon.hits[name]
        if n @ self.Nflat[T[0, 0]] < 0:
            n = -n
        up = unit(P[2] - P[0] - n * ((P[2] - P[0]) @ n))
        return dict(o=P[0] + n * h, a=n, L=1., d0=up, d1=np.cross(n, up)), lambda p: np.tile(w, (len(p), 1))

    def button(self, name, fr, W, side="l", r=.0068, mesh="coverall"):
        k = r / .0068
        prof = np.array([(.0060, -.002), (.0068, .0002), (.0068, .0014), (.0060, .0024), (.0050, .0023), (.0044, .0016), (.0, .0016)]) * k
        self.add(lathe(name, mesh, fr, prof, W, side, 20, paint="button", disc=True))

    def level(self, back=False):
        z = 1. if back else -1.
        return lambda x, y: (np.stack([x, y, np.full(len(x), z * .5)], 1), np.tile([0, 0, -z], (len(x), 1)))

    def round_leg(self, part, s0, r, turn=0.):
        """Rays at a leg: x is the way round it (outward), y up from s0 along it."""
        fr = self.canon.leg_frames("l")[part]
        out = -1 if fr["d1"][0] > 0 else 1

        def go(x, y):
            p, d = polar(fr, out * (x / r + turn), (s0 - y) / fr["L"], np.full(len(x), .22))
            return p, -d
        return go

    def pockets(self):
        J = self.canon.J
        front, back = self.level(), self.level(True)

        def pocket(name, project, o, th, puff, flap=None, flap_th=.0022, buttons=(), point=0.):
            """A pocket that bulges by puff, and a flap that hangs over its mouth."""
            body = lambda x, y, e: puff * smooth(e, .0, .030)
            self.patch(name, project, o, th, body, paint="pocket")
            if flap is None:
                return
            cx, top, hw, hh = flap
            f = S.round_poly([(cx - hw, top - hh), (cx, top - hh - point), (cx + hw, top - hh), (cx + hw, top), (cx - hw, top)], (.006, .010, .006, .003, .003), 72)
            over = lambda x, y: (lambda e: (th + puff * smooth(e, 0, .030)) * smooth(e, -.004, .003))(inside(o, x, y))
            curl = lambda x, y: .0016 * smooth(top - y, hh * .6, hh)       # it lifts where it hangs free
            self.patch(name + "_flap", project, f, flap_th, lambda x, y, e: over(x, y) + curl(x, y), lip=.0004, paint="flap", cover=False, top=top)
            for i, (bx, by) in enumerate(buttons):
                fr, W = self.spot(f"{name}_b{i}", project, bx, by, 0)
                fr["o"] = fr["o"] + fr["a"] * (float(over(np.array([bx]), np.array([by]))[0]) + flap_th + float(curl(bx, by)))
                self.button(f"{name}_button{i}", fr, W)

        y = J["spine_03"][1] + .075
        pocket("chest", front, box(-.088, y - .006, .052, .060), .0020, .0050, (-.088, y + .062, .054, .032), buttons=[(-.088, y + .024)], point=.012)
        y = self.canon.beltline - .125
        pocket("seat", back, S.round_poly([(-.151, y + .062), (-.151, y - .050), (-.090, y - .068), (-.029, y - .050), (-.029, y + .062)], .006, 72), .0020, .0022)
        leg = self.round_leg("thigh", .245, .100, 1.45)
        pocket("thigh", leg, box(0, 0, .072, .088, .010), .0024, .0150, (0, .098, .076, .050), .0026, [(-.048, .060), (.048, .060)])
        L = self.canon.leg_frames("l")["thigh"]["L"]
        o = S.round_poly([(-.056, -.115), (.056, -.115), (.066, -.02), (.060, .096), (-.060, .096), (-.066, -.02)], .022, 88)
        self.patch("knee", self.round_leg("thigh", L - .012, .085, 0.), o, .0036, lambda x, y, e: .0012 * smooth(e, 0, .02), lip=-.009, paint="knee")
        # Hand pockets are slits with a welt.
        y = self.canon.beltline
        s = np.linspace(0, 1, 16)[:, None]
        self.strip("slit", front, np.array([-.098, y - .040]) * (1 - s) + np.array([-.146, y - .175]) * s, .014, .0024, "l", "welt")

    def front(self):
        """A zip from the collar to the crotch between two stitched facings."""
        c = self.canon
        self.zip_top = c.J["neck_01"][1] - .044
        y = np.linspace(c.J["thigh_l"][1] + .012, self.zip_top, 78)
        line = lambda x: np.stack([np.full(len(y), x), y], 1)
        go = self.level()
        self.strip("zip", go, line(0.), .0104, .0018, paint="zip", res=1.5)
        for n, x in (("l", -.0140), ("r", .0140)):
            self.strip("facing_" + n, go, line(x), .0190, .0032, paint="facing", inner=-np.sign(x))
        fr, W = self.spot("slider", go, 0., self.zip_top - .012, .0032)
        M = np.stack([np.cross(fr["d0"], fr["a"]), fr["d0"], fr["a"]], 1)
        self.add(rbox("slider", "coverall", fr["o"], M, (.0088, .0125, .0042), .0014, W, "c", "slider", skip=("z-",), n=4))
        tip = unit(fr["a"] * .16 - fr["d0"])
        n = unit(fr["a"] - tip * (fr["a"] @ tip))
        M2 = np.stack([np.cross(-tip, n), -tip, n], 1)
        self.add(rbox("pull", "coverall", fr["o"] + fr["a"] * .0028 + tip * .0150, M2, (.0062, .0250, .0015), .0007, W, "c", "slider", n=4, hole=True))

    def collar(self):
        """A shirt collar, open at the front, folded over its own stand; and an undershirt in the gap."""
        g, k = self.ring, self.k
        fr, fit = self.neck_fit()
        nc = 61
        u = np.linspace(-1, 1, nc)
        # Middle of the cloth: distance from the neck, height, how much of the front stays open, how far down the points go.
        mid = [(.0125, -.016, .10, 0), (.0115, -.010, .10, 0), (.0112, -.002, .11, 0), (.0112, .012, .13, 0), (.0118, .025, .15, 0),
               (.0135, .0320, .16, 0), (.0170, .0342, .17, 0), (.0205, .0325, .18, 0), (.0245, .024, .20, .1), (.0290, .012, .24, .3),
               (.0335, -.001, .30, .6), (.0375, -.014, .36, .9), (.0395, -.0200, .39, 1.)]
        C, m = np.zeros((len(mid), nc, 3)), len(mid)
        for i, (a, h, gap, tip) in enumerate(mid):
            th = np.pi + u * (np.pi - gap)
            pt = tip * smooth(np.abs(u), .70, 1.0)
            C[i] = polar(fr, th, (h - .020 * pt) * k / fr["L"], fit((th + np.pi) % (2 * np.pi) - np.pi) + (a + .006 * pt) * k)[0]
        # The fall lies on the shoulders.
        row = np.repeat(np.arange(m), nc)
        for _ in range(3):
            D = self.push(C.reshape(-1, 3), row >= 9, .0070).reshape(C.shape) - C
            D[7:] = gaussian_filter(D[7:], (1.0, 3.0, 0), mode="nearest")
            C = C + D
        C = self.push(C.reshape(-1, 3), row >= 10, .0050)
        C = C.reshape(m, nc, 3)
        G = S.grid_quads(m, nc)
        n = S.normals(C.reshape(-1, 3), G).reshape(C.shape)
        if (n[1] * (C[1] - g["c"])).sum() < 0:
            n = -n
        # Two faces and a rounded rim.
        t = .0013
        end = np.ones(nc); end[[0, -1]] = .25
        rows = [C[i] + n[i] * t * end[:, None] for i in range(m)]
        rim = C[-1] + unit(C[-1] - C[-2]) * t
        rows += [rim] + [C[i] - n[i] * t * end[:, None] for i in range(m)[::-1]]
        A = np.array(rows)
        sr = np.r_[0, np.cumsum(np.linalg.norm(np.diff(A[:, nc // 2], axis=0), axis=1))]
        X = np.broadcast_to(u * .30, A.shape[:2])
        Y = np.broadcast_to(sr[:, None], A.shape[:2])
        # Close the two front ends.
        R = len(A)
        Q = S.grid_quads(R, nc)
        idx = np.arange(R * nc).reshape(R, nc)
        ends = []
        for j, flip in ((0, False), (nc - 1, True)):
            q = np.stack([idx[:m, j][:-1], idx[:m, j][1:], idx[::-1][:m, j][1:], idx[::-1][:m, j][:-1]], -1)
            ends.append(q[:, ::-1] if flip else q)
        P = A.reshape(-1, 3)
        out = np.cross(P[Q[:, 2]] - P[Q[:, 0]], P[Q[:, 3]] - P[Q[:, 1]])[:nc - 1]
        if (out * n[0, :-1]).sum() < 0:
            Q, ends = Q[:, ::-1], [q[:, ::-1] for q in ends]
        N = S.normals(P, Q)
        # The hidden side is left out: thinned for distance it would cut through the side that is seen.
        Q = np.concatenate([Q.reshape(R - 1, nc - 1, 4)[m - 2:].reshape(-1, 4), *ends])
        edge = np.minimum(np.abs(sr[m] - Y), (1 - np.abs(X) / .30) * .30)
        s = np.clip(np.r_[np.arange(m), m - 1, np.arange(m)[::-1]] / (m - 1), 0, 1)[:, None].repeat(nc, 1).ravel()
        up_w = (.45 * (1 - smooth(s, .30, .75)) + .03)[:, None]
        W = self.cloth_w(P) * (1 - up_w) + one_bone(len(P), "neck_01") * up_w
        f = np.stack([X, Y, edge], -1).reshape(-1, 3)
        self.add(S.Part("collar", "coverall", P, Q, np.stack([X, Y], -1).reshape(-1, 2), W, "c", f=f, paint="collar", N=N))
        # The undershirt covers the lower edge of the head's skin, as the skin suit is hidden under all this.
        prof = [(.0130, -.040), (.0100, -.030), (.0065, -.018), (.0050, -.004), (.0050, .012), (.0046, .026), (.0050, .0365), (.0046, .0395), (.0030, .0412), (.0010, .0400), (.0, .030)]
        W = lambda p: self.cloth_w(p) * .5 + one_bone(len(p), "neck_01") * .5
        self.add(lathe("undershirt", "coverall", fr, [(a * k, h * k) for a, h in prof], W, "c", n=64, rfun=fit, paint="knit", uv_r=.07, mat="gear"))
        p = self.parts[-1]
        low = p.f[:, 1] < .004
        for _ in range(3):
            p.P = self.push(p.P, low, -.0070)

    def push(self, P, on, gap):
        """Moves points to at least `gap` outside the cloth, or inside it when gap is negative."""
        P = P.copy()
        for i in np.where(on)[0]:
            q, n, _, _ = self.tree.find_nearest(P[i].tolist())
            q, n = np.array(q), np.array(n)
            d = (P[i] - q) @ n
            if np.linalg.norm(P[i] - q) < .06 and (d < gap if gap > 0 else d > gap):
                P[i] += n * (gap - d)
        return P

    def neck_fit(self):
        """A frame up the neck, and the neck's radius round it."""
        g = self.ring
        fr = frame(g["c"], g["c"] + g["R"][:, 1] * .1, np.array([0, 0, -1.]))
        return fr, self.ring_fit(bvh(self.b.verts, S.tris(self.tights())), fr, .22, 3, .2)

    def tights(self):
        if not hasattr(Work, "_tights"):
            _, _, faces, groups = S.mh.load_base()
            Work._tights = np.array([[i for i, _ in f] for f, g in zip(faces, groups) if g == "helper-tights"])
        return Work._tights

    def cuffs(self):
        """Bands at the wrists, lapped over and buttoned."""
        fr = self.arm_frames("l")["lower"]
        P = self.P3
        x, _ = limb_xy(P, fr)
        s = (x > fr["L"] * .82) & (x < fr["L"] * .92) & (P[:, 0] < -.25)
        d = P[s] - fr["o"]
        d = d - np.outer(d @ fr["a"], fr["a"])
        c = (d.max(0) + d.min(0)) / 2
        fr = dict(fr, o=fr["o"] + c)
        fit = self.ring_fit(self.tree, fr, .87, 3)
        lap = lambda a: .0024 * smooth(a, -.42, -.36) * (1 - smooth(a, .3, 1.6))
        r = lambda a: fit(a) + lap(a)
        y = fr["L"] * .842
        prof = [(-.006, y - .001), (.0020, y - .0014), (.0042, y - .0004), (.0050, y + .002), (.0050, y + .012), (.0047, y + .024), (.0050, y + .040), (.0044, y + .0425), (.0030, y + .0435), (.0012, y + .043), (.0004, y + .040), (-.0005, y + .026)]
        self.add(lathe("cuff", "coverall", fr, prof, "lowerarm_l", n=88, rfun=r, paint="cuff", uv_r=.036))
        a = np.array([-.16])
        q, d = polar(fr, a, np.array([(y + .021) / fr["L"]]), r(a) + .0048)
        self.button("cuff_button", dict(o=q[0], a=d[0], L=1., d0=fr["a"], d1=np.cross(d[0], fr["a"])), "lowerarm_l", r=.0062)

    # ---- straps

    def hoop(self, name, mesh, corners, r, o, M, W, side, n=8, paint="metal"):
        """A closed wire through rounded corners in the plane of M's first two columns."""
        c = S.round_poly(corners, .006, 40)
        c = np.vstack([c, c[:1]])
        t = unit(np.roll(np.vstack([c[1:], c[1:2]]), 0, 0) - np.vstack([c[-2:-1], c[:-1]]))
        nn = np.stack([t[:, 1], -t[:, 0]], -1)
        A = np.linspace(0, 2 * np.pi, n + 1)
        X = c[:, None] + r * np.cos(A)[None, :, None] * nn[:, None]
        Z = np.broadcast_to(r * .8 * np.sin(A), X.shape[:2])
        P = np.concatenate([X, Z[..., None]], -1).reshape(-1, 3)
        Q = S.face_out(P, S.grid_quads(len(c), n + 1), np.repeat(np.c_[c, 0 * c[:, :1]], n + 1, 0))
        if np.linalg.det(M) < 0:
            Q = Q[:, ::-1]
        s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(c, axis=0), axis=1))]
        uv = np.stack(np.broadcast_arrays(A[None] * r, s[:, None]), -1).reshape(-1, 2)
        self.add(S.Part(name, mesh, P @ M.T + o, Q, uv, W(P), side, f=np.c_[uv, uv[:, :1] * 0 + .01], paint=paint))

    def strap(self, name, mesh, fr, t, r, width, th, at, tail, W, side, n=72, wire=.0021, keeper=True):
        """A leather strap round a frame, through a wire buckle at angle `at`, its end lying on it for `tail` radians."""
        A = np.linspace(-np.pi, np.pi, n, endpoint=False)
        path, d = polar(fr, A, np.full(n, t), r(A))
        self.add(ribbon(name, mesh, path, d, width, th, W, side, closed=True, paint="leather", mat="gear"))
        sg = np.sign(tail)
        B = np.linspace(at - sg * .010 / .15, at + tail, 26)
        lift = np.interp(np.abs(B - at), [0, .012 / r(at), .03 / r(at)], [.0012, .0010, .0004]) + th
        path, d = polar(fr, B, np.full(26, t), r(B) + lift)
        self.add(ribbon(name + "_end", mesh, path, d, width * .94, th, W, side, paint="leather", mat="gear", end=True))
        p = self.parts[-1]                              # cut to a point
        s = smooth(p.f[:, 1], p.info["length"] - width * .45, p.info["length"])
        mid = np.repeat(path, 8, 0)
        b = unit(np.cross(d, np.gradient(path, axis=0))).repeat(8, 0)
        x = ((p.P - mid) * b).sum(1)
        p.P = p.P - b * (x * s * .72)[:, None]
        q, dd = polar(fr, np.array([at]), np.array([t]), r(np.array([at])) + 2 * th + .0012 + wire * .5)
        n0, y = dd[0], unit(fr["a"] - dd[0] * (fr["a"] @ dd[0]))
        M = np.stack([unit(np.cross(y, n0)) * sg, y, n0], 1)
        if M[:, 0] @ (polar(fr, np.array([at + sg * .1]), np.array([t]), r(np.array([at])))[0][0] - q[0]) < 0:
            M[:, 0] *= -1
        w0 = W(q)[0]
        rigid = lambda p: np.tile(w0, (len(p), 1))
        hh, wl = width / 2 + wire * 1.6, width * .62
        self.hoop(name + "_buckle", mesh, [(-wl * .5, -hh), (wl * .5, -hh), (wl * .5, hh), (-wl * .5, hh)], wire, q[0], M, rigid, side)
        pin = np.array([[-wl * .5, 0, .0008], [-wl * .38, 0, .0020], [0, 0, .0016], [wl * .3, 0, .0018], [wl * .56, 0, .0026]])
        self.add(S.tube(name + "_pin", mesh, S.spline(pin, 10) @ M.T + q[0], wire * .72, rigid, side, 8, paint="metal"))
        if keeper:
            self.loop(name + "_keeper", mesh, fr, at + sg * (wl * .5 + .016) / r(at), t, r, width + .003, th * 2 + .0010, .0085, W, side, "leather", mat="gear")

    def loop(self, name, mesh, fr, at, t, r, tall, out, width, W, side, paint, sewn=None, **kw):
        """A band up over a strap. `sewn`: its ends run on over the cloth and are stitched down."""
        h = tall / 2
        ys = np.array([-h - .0015, -h - .0010, -h * .92, -h * .5, 0, h * .5, h * .92, h + .0010, h + .0015])
        rs = np.array([-.004, out * .5, out, out, out, out, out, out * .5, -.004])
        if sewn is not None:
            ys = np.r_[-h - .0085, -h - .0080, -h - .0025, ys[2:-2], h + .0025, h + .0080, h + .0085]
            rs = np.r_[0, 0, 0, rs[2:-2], 0, 0, 0]
        a = np.full(len(ys), at)
        tt = t + ys / fr["L"]
        base = r(a)
        p, d = polar(fr, a, tt, base + rs)
        if sewn is not None:
            o, _ = polar(fr, a, tt, 0 * a)
            hit = S.cast(self.tree, o, d, .4, outer=False)
            for i in (0, 1, 2, -3, -2, -1):
                p[i] = o[i] + d[i] * (hit[i] + (-.008 if i in (0, -1) else .0012))
        self.add(ribbon(name, mesh, p, d, width, .0018, W, side, paint=paint, **kw))

    def belt(self):
        J, c = self.J, self.canon
        y, z = self.beltline, J["spine_01"][2]
        fr = frame(np.array([0, y - .1, z]), np.array([0, y + .1, z]), np.array([0, 0, -1.]))
        fit = self.ring_fit(self.tree, fr, .5, 9, .4)
        r = lambda a: fit(a) + .0006 + .0026 * np.exp(-(np.asarray(a) / .20) ** 4)
        W = self.cloth_w
        for p in self.parts:                      # the belt holds down whatever would stand over it
            if p.name in ("cloth_l", "cloth_r"):
                rel = p.P - fr["o"]
                h = rel @ fr["a"]
                rad = rel - np.outer(h, fr["a"])
                rho = np.linalg.norm(rad, axis=1)
                a = np.arctan2(rad @ fr["d1"], rad @ fr["d0"])
                on = (np.abs(h - fr["L"] / 2) < .026) & (np.abs(p.P[:, 0]) < .23) & (rho < .26)
                p.P = p.P - rad * (on * np.maximum(1 - (r(a) - .0012) / np.maximum(rho, 1e-6), 0))[:, None]
        self.strap("waistbelt", "belt", fr, .5, r, .038, .0034, 0., 1.05, W, "c", 96)
        for i, a in enumerate((.62, 1.45, 2.45)):
            for s in (1, -1):
                extra = .0036 if (i == 0 and s > 0) else 0
                self.loop(f"beltloop{i}{'lr'[s > 0]}", "coverall", fr, a * s * (1.15 if i == 0 and s > 0 else 1), .5, r, .043, .0040 + extra, .0125, W, "c", "tab", sewn=True)
        self.loop("beltloop3", "coverall", fr, np.pi, .5, r, .043, .0040, .0125, W, "c", "tab", sewn=True)

    def boots(self):
        """suits.py's boots, with sewn straps in place of its blocks and a pull tab."""
        n = len(self.parts)
        super().boots()
        mine = [p for p in self.parts[n:] if not p.name.startswith(("boot_strap", "boot_buckle"))]
        self.parts = self.parts[:n] + mine
        for p in mine:
            p.info["mat"] = "gear"
        J, k = self.J, self.k
        boot = next(p for p in mine if p.name == "boot")
        fr = self.leg_frames("l")["calf"]
        fr = dict(fr, d0=unit(np.array([0, 0, -1.]) - fr["a"] * -fr["a"][2]))
        fr["d1"] = np.cross(fr["a"], fr["d0"])
        tree = bvh(boot.P, boot.T)
        near = S.cKDTree(boot.P)
        W = lambda p: boot.W[near.query(p)[1]]
        out = -1. if fr["d1"][0] > 0 else 1.
        for j, (yy, wd) in enumerate(((.205 * k, .024), (.128 * k, .026))):
            t = (J["calf_l"][1] - yy) / (J["calf_l"][1] - J["foot_l"][1])
            fit = self.ring_fit(tree, fr, t, 7)
            self.strap(f"boot_strap{j}", "boots", fr, t, lambda a, fit=fit: fit(a) + .0006, wd, .0030, out * -.95 * -1, out * 1.05, W, "l", 52, .0018)
        # A loop at the back to pull them on by.
        top = self.boot_top
        t = (J["calf_l"][1] - top) / (J["calf_l"][1] - J["foot_l"][1])
        r = self.ring_fit(tree, fr, t + .05, 4)(np.array([np.pi]))[0]
        s = np.array([[.040, .0012], [.030, .0016], [.012, .0070], [-.004, .0095], [-.020, .0100], [-.028, .0070], [-.024, .0040], [-.010, .0030]])
        p, d = polar(fr, np.full(8, np.pi), t + s[:, 0] / fr["L"], r + s[:, 1])
        p = S.spline(p, 18)
        tan = unit(np.gradient(p, axis=0))
        side = np.cross(fr["a"], d[0])
        self.add(ribbon("pull_tab", "boots", p, np.cross(side, tan) * np.sign((np.cross(side, tan)[0] @ d[0])), .016, .0020, W, "l", paint="leather", mat="gear"))

    def trim(self):
        """Cloth that nothing can show goes, on both halves alike."""
        c = self.canon
        if c is self:
            hid = np.zeros(len(self.Q3), bool)
            for f in self.under:
                hid[f] = True
            hid |= self.B3[self.Q3][..., 1].max(1) < self.boot_top - .045        # inside the boots
            self.shown = ~hid[self.left_faces]
        for p in self.parts:
            if p.name in ("cloth_l", "cloth_r"):
                F = c.halves[p.name[-1]][0][c.shown]
                p.T = S.tris(F)


class Glb(mh.Glb):
    def mesh(self, name, prims):
        super().mesh(name, prims)
        for p, d in zip(self.j["meshes"][-1]["primitives"], prims):
            p["attributes"]["TEXCOORD_1"] = self._acc(np.asarray(d["uv2"], np.float32), "VEC2", 34962)


def export(s, lv):
    """As in suits.py, with the second UV set."""
    g = Glb(s.J)
    tex = [g.texture(None, m, uri=f"tex/work_{n}") for n, m in (("color.jpg", "image/jpeg"), ("normal.png", "image/png"), ("orm.jpg", "image/jpeg"))]
    pbr = dict(baseColorTexture={"index": tex[0]}, metallicRoughnessTexture={"index": tex[2]})
    rest = dict(normalTexture={"index": tex[1]}, occlusionTexture={"index": tex[2]}, doubleSided=True)
    mats = {"suit": g.material("suit", pbrMetallicRoughness=dict(pbr, baseColorFactor=[*S.TINT, 1.]), **rest),
            "gear": g.material("suit_gear", pbrMetallicRoughness=pbr, **rest)}
    total = 0
    for mesh in S.BUDGET:
        prims = {}
        for p, c in zip(s.parts, s.canon.parts):
            assert p.name == c.name and len(p.P) == len(c.P), (p.name, c.name)
            if p.mesh != mesh or not len(c.low[lv]):
                continue
            t, vi = S.compact(c.low[lv])
            uv2 = np.full((len(vi), 2), 2.5 / 512) if p.paint in METAL else c.uv[vi] / WEAVE
            for m in ((1, -1) if p.side == "l" else (1,)):
                P, N, W = p.P[vi] * [m, 1, 1], p.N[vi] * [m, 1, 1], p.W[vi]
                tt = t if m > 0 else t[:, ::-1]
                W = W if m > 0 else W[:, S.MIRROR]
                Tn, w = S.tangents(P, N, c.auv[vi], tt)
                a = prims.setdefault(c.info.get("mat", "suit"), dict(pos=[], normal=[], uv=[], uv2=[], weights=[], tangent=[], tris=[], n=0))
                for key, v in dict(pos=P, normal=N, uv=c.auv[vi], uv2=uv2, weights=W, tangent=np.c_[Tn, w], tris=tt + a["n"]).items():
                    a[key].append(v)
                a["n"] += len(P)
        out = []
        for m in sorted(prims, key=lambda m: m != "suit"):
            a = prims[m]
            a.pop("n")
            total += sum(len(t) for t in a["tris"])
            out.append(dict({k: np.concatenate(v) for k, v in a.items()}, material=mats[m]))
        g.mesh(mesh, out)
    f = f"{S.OUT}/work_{s.name}{'' if lv == 0 else f'_lod{lv}'}.glb"
    g.save(f)
    return total


def reduce_all(s):
    """Far away only the big pieces stay, so that they keep enough triangles to hold their shape."""
    S.reduce_all(s)
    every, near = s.parts, {p.name: p.low[:2] for p in s.parts}
    s.parts = [p for p in every if p.name in FAR]
    S.reduce_all(s)
    s.parts = every
    for p in every:
        p.low = near[p.name] + [p.low[2] if p.name in FAR else np.zeros((0, 3), int)]


def main():
    cl = K.Cloth()
    canon = Work("body_m", cl, None)
    S.log("built body_m")
    dens = S.atlas(canon.parts)
    reduce_all(canon)
    if not os.environ.get("TL_SUIT_NOBAKE"):
        # Belts and straps sit at another height on every body, so they leave no shadow in the shared picture.
        everything = canon.parts
        strapped = lambda p: p.mesh == "belt" or p.name.startswith(("boot_strap", "beltloop"))
        for belt in (True, False):
            canon.parts = [p for p in everything if strapped(p) == belt]
            S.ambient(canon)
        # Cloth under a pocket's rim would be black in blotches as wide as its vertices are apart.
        canon.parts = [p for p in everything if p.paint in ("cloth", "collar", "cuff", "knit")]
        kept = {p.name: p.ao for p in canon.parts}
        S.ambient(canon)
        for p in canon.parts:                     # light still reaches into collars and trouser ends
            p.ao = np.maximum(p.ao if p.paint == "cloth" else kept[p.name], .5 if p.paint != "knit" else .35)
        canon.parts = everything
        for p in canon.parts:
            if p.paint in ("pad", "leather", "pocket"):
                p.ao = np.maximum(p.ao, .45)
        S.bake(canon, dens)
    for n in os.environ.get("TL_WORK_ONLY", " ".join(S.BODIES)).split():
        s = canon if n == "body_m" else Work(n, cl, canon.folds, canon)
        S.log(n, [export(s, lv) for lv in range(3)])


if __name__ == "__main__":
    main()
