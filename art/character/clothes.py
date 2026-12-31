"""Builds work clothes for every body: `python art/character/clothes.py`.

A coverall with pockets and knee patches, tucked into work boots, with a belt. The cloth, its folds, the boots
and all the machinery come from suits.py. PersonRig hides the skin suit under it, so an undershirt fills the neck.

The coverall is painted nearly white and coloured by its material, "suit", so that anybody can have their
own colour. Boots and belt use "suit_gear" and keep theirs.
"""
import numpy as np

import suits as S
from suits import Paint, bvh, frame, lathe, limb_xy, one_bone, polar, rgb, ribbon, smooth

S.FILES = dict(model="work", picture="work")
S.TINT = (.105, .165, .200)                     # washed blue, linear
S.BUDGET = {"coverall": (9000, 2500, 700), "boots": (2800, 800, 420), "belt": (560, 180, 60)}
CLOTH, PATCH, THREAD, TAPE = rgb("#DAD9D4"), rgb("#A3A29E"), rgb("#F4F2EA"), rgb("#FFFFFF")


def neck_ring(b):
    """The hole for the neck: an ordinary collar, not a helmet's ring."""
    k = S.scale(b)
    n = b.joints["neck_01"]
    return dict(c=np.array([0, n[1] - .010 * k, n[2] - .010 * k]), R=S.rot([1, 0, 0], -15), r=.084 * k, k=k)


S.neck_ring = neck_ring
old_sim = S.sim


def crotch(P, J):
    """1 where the legs meet, fading out."""
    y = J["thigh_l"][1]
    return smooth(-np.abs(P[:, 0]), -.11, -.04) * smooth(-np.abs(P[:, 1] - y + .06), -.13, -.05)


def sim(cl, b):
    """The pressure suit's folds, less deep: across the chest, and where the legs meet, which must not fold over."""
    P, q = old_sim(cl, b)
    J = b.joints
    chest = smooth(-np.abs(P[:, 1] - J["spine_03"][1] - .12), -.16, -.08) * (np.abs(P[:, 0]) < .20)
    return P, P + (q - P) * (1 - np.maximum(.65 * chest, .9 * crotch(P, J)))[:, None]


S.sim = sim


def box(x, y, cx, cy, hw, hh, r=.012):
    """Distance inside a rounded rectangle; negative outside."""
    qx, qy = np.abs(x - cx) - hw + r, np.abs(y - cy) - hh + r
    return r - np.hypot(np.maximum(qx, 0), np.maximum(qy, 0)) - np.minimum(np.maximum(qx, qy), 0)


class Work(S.Suit):
    def __init__(self, name, cl, folds, canon=None):
        self.b, self.cl, self.name = S.shaped(name), cl, name
        # The seat stretches evenly between the legs.
        W = self.b.weights[cl.src]
        L, on = S.laplacian(cl.Q0, len(W)), crotch(self.b.verts[cl.src], self.b.joints)[:, None]
        for _ in range(12):
            W = W + on * (L @ W - W)
        weights = self.b.weights.copy()
        weights[cl.src] = W
        self.b = self.b._replace(weights=weights)
        self.canon = canon or self
        self.J, self.k = self.b.joints, S.scale(self.b)
        self.ring = neck_ring(self.b)
        self.parts = []
        self.cloth(folds)
        self.tree = bvh(self.C2, cl.levels[1][0])
        self.cw = S.cKDTree(self.C2)
        for p in self.parts:
            p.mesh, p.info["mat"] = "coverall", "suit"
        self.boots()
        for p in self.parts:
            if p.mesh == "boots":
                p.info["mat"] = "gear"
        self.collar()
        self.cuffs()
        self.belt()
        for p in self.parts:
            assert np.isfinite(p.P).all(), p.name

    def pockets(self, B):
        """Distance inside the nearest pocket and patch, for points on body_m: chest, thigh, knee."""
        J = self.canon.J
        chest = box(np.abs(B[:, 0]), B[:, 1], .088, J["spine_03"][1] + .075, .052, .062)
        chest = np.where((B[:, 2] < J["neck_01"][2]) & (np.abs(B[:, 0]) < .16), chest, -1.)
        thigh, knee = np.full(len(B), -1.), np.full(len(B), -1.)
        for s, sx in (("l", -1), ("r", 1)):
            on = (B[:, 0] * sx > 0) & (B[:, 1] < J["thigh_l"][1] - .06) & (np.abs(B[:, 0]) < .33)
            fr = self.canon.leg_frames(s)["thigh"]
            x, th = limb_xy(B, fr)
            out = sx if fr["d1"][0] > 0 else -sx
            d = (th * out - np.pi / 2 * .92) * .088
            thigh = np.where(on, np.maximum(thigh, box(d, x, 0, .245, .070, .085)), thigh)
            knee = np.where(on, np.maximum(knee, box(th * .080, x, 0, fr["L"] - .005, .078, .115, .03)), knee)
        return chest, thigh, knee

    def bellows(self, B):
        chest, thigh, knee = self.pockets(B)
        return .0025 * smooth(chest, -.002, .010) + .0075 * smooth(thigh, -.003, .012) + .0012 * smooth(knee, -.002, .006)

    def collar(self):
        """Turned-down collar, fitted to the neck."""
        g = self.ring
        up = g["R"][:, 1]
        fr = frame(g["c"], g["c"] + up * .1, np.array([0, 0, -1.]))
        tree = bvh(self.b.verts, S.tris(self.tights()))
        r = self.ring_fit(tree, fr, .22, 3, .2)
        k = self.k
        prof = [(.026, -.026), (.012, -.012), (.0085, .006), (.0085, .026), (.0105, .0315), (.014, .033), (.018, .030),
                (.026, .012), (.036, -.012), (.0385, -.0185), (.036, -.020), (.031, -.015), (.020, .010), (.014, .018)]
        W = lambda p: .55 * self.cloth_w(p) + .45 * one_bone(len(p), "neck_01")
        self.add(lathe("collar", "coverall", fr, [(a * k, h * k) for a, h in prof], W, "c", n=56, rfun=r, paint="collar", uv_r=.08, mat="suit"))
        # The undershirt covers the lower edge of the head's skin, as the skin suit is hidden under all this.
        prof = [(.030, -.032), (.022, -.022), (.010, -.004), (.0045, .018), (.0035, .036), (.0025, .0415), (.0005, .043), (-.002, .040)]
        self.add(lathe("undershirt", "coverall", fr, [(a * k, h * k) for a, h in prof], W, "c", n=40, rfun=r, paint="pad", uv_r=.07, mat="gear"))

    def tights(self):
        if not hasattr(Work, "_tights"):
            _, _, faces, groups = S.mh.load_base()
            Work._tights = np.array([[i for i, _ in f] for f, g in zip(faces, groups) if g == "helper-tights"])
        return Work._tights

    def cuffs(self):
        """Buttoned bands at the wrists."""
        fr = self.arm_frames("l")["lower"]
        P = next(p.P for p in self.parts if p.name == "cloth_l")
        x, _ = limb_xy(P, fr)
        s = (x > fr["L"] * .82) & (x < fr["L"] * .92) & (P[:, 0] < -.25)
        d = P[s] - fr["o"]
        d = d - np.outer(d @ fr["a"], fr["a"])
        c = (d.max(0) + d.min(0)) / 2
        fr = dict(fr, o=fr["o"] + c)
        r = self.ring_fit(self.tree, fr, .87, 2)
        y = fr["L"] * .845
        prof = [(-.003, y - .002), (.0025, y), (.0040, y + .003), (.0040, y + .040), (.0025, y + .043), (.0, y + .043), (-.0005, y + .036)]
        self.add(lathe("cuff", "coverall", fr, prof, "lowerarm_l", n=40, rfun=r, paint="cuff", uv_r=.034, mat="suit"))

    def belt(self):
        y = self.J["spine_01"][1] + .035
        z = self.J["spine_01"][2]
        fr = frame(np.array([0, y - .1, z]), np.array([0, y + .1, z]), np.array([0, 0, -1.]))
        r = self.ring_fit(self.tree, fr, .5, 6, .4)
        A = np.linspace(-np.pi, np.pi, 72, endpoint=False)
        path, d = polar(fr, A, np.full(72, .5), r(A) + .0015)
        self.add(ribbon("waistbelt", "belt", path, d, .036, .0032, self.cloth_w, "c", closed=True, mat="gear"))
        q, d = polar(fr, np.array([0.]), np.array([.5]), r(np.array([0.])) + .005)
        self.buckle("belt_buckle", "belt", q[0], d[0], np.array([0, 1., 0]), (.050, .044, .007), lambda p: np.tile(self.cloth_w(p.mean(0)[None]), (len(p), 1)), "c")
        self.parts[-1].info["mat"] = "gear"


old_paint = S.paint_part


def paint_part(p, P, N, f, uv, ch, ao, s):
    x, y, e = f[:, 0], f[:, 1], f[:, 2]
    n = len(P)
    if p.paint not in ("cloth", "collar", "cuff"):
        return old_paint(p, P, N, f, uv, ch, ao, s)
    t = Paint(n, CLOTH, .88)
    seam = lambda q, d, along, **k: q.seam(d, along, thread=THREAD, **k)
    J = s.J
    ground = np.zeros(n)
    if p.paint == "cuff":
        seam(t, y - y.min() - .006, x, both=False)
        seam(t, y - y.max() + .008, x, both=False)
        t.line(np.where(np.abs(x) < .06, x - .012, 1))
        t.bolts(x, y, [(.022, (y.min() + y.max()) / 2)], .0055)
    elif p.paint == "collar":
        seam(t, e - e.max() * .60, x, both=False)
        t.line(np.where(np.abs(x) < .05, x, 1), .0012, .0012)
    else:
        B = p.texB
        arm, leg = np.isin(ch, (2, 3)), np.isin(ch, (4, 5))
        torso = ~(arm | leg)
        chest, thigh, knee = s.pockets(B)
        ground = np.clip((J["calf_l"][1] + .10 - B[:, 1]) / .5, 0, 1) * leg
        fa, fl = s.arm_frames("l"), s.leg_frames("l")

        def part(mask, draw):
            if mask.any():
                q = Paint(mask.sum(), CLOTH, .88)
                draw(q, B[mask] * np.where(B[mask, :1] > 0, [-1, 1, 1], 1), mask)
                t.c[mask], t.r[mask], t.m[mask], t.h[mask] = q.c, q.r, q.m, q.h

        def sleeve(q, b, mask):
            su, tu = limb_xy(b, fa["upper"])
            sl, tl = limb_xy(b, fa["lower"])
            up = su < fa["upper"]["L"]
            al, th = np.where(up, su, fa["upper"]["L"] + np.maximum(sl, 0)), np.where(up, tu, tl)
            q.over(np.abs(al - .175) < .0125, TAPE, .45)            # reflecting band
            for a in (.160, .190):
                seam(q, al - a, th * .058, both=False, stitch=.001)
            seam(q, al - .045, th * .06)
            seam(q, (np.abs(th) - 1.95) * .055, al)

        def trouser(q, b, mask):
            st, tt = limb_xy(b, fl["thigh"])
            sc, tc = limb_xy(b, fl["calf"])
            K = fl["thigh"]["L"]
            up = st < K
            al, th, r = np.where(up, st, K + np.maximum(sc, 0)), np.where(up, tt, tc), np.where(up, .088, .066)
            out = -1 if fl["thigh"]["d1"][0] > 0 else 1
            for sg in (-1, 1):
                seam(q, np.where(thigh[mask] > -.002, 1, (th * out + sg * np.pi / 2) * r), al)
            kn, po = knee[mask], thigh[mask]
            q.over(smooth(kn, -.0005, .0005), PATCH, .92)
            seam(q, kn - .003, al + th * r, both=False, stitch=.004)
            q.over(np.abs(al - K - .185) < .0125, TAPE, .45)
            q.line(np.where(np.abs(po) < .01, po, 1), .0016, .0014)
            seam(q, np.where(po > 0, po - .001, 1), al + th * r, both=False, stitch=.004)
            flap = st - (.245 - .085 + .048)
            q.line(np.where(po > .001, flap, 1), .0016, .0018)
            seam(q, np.where((po > .001) & (flap < 0), flap + .001, 1), th * r, both=False, stitch=-.004)

        def body(q, b, mask):
            full = B[mask]
            front = ch[mask] == 0
            c = chest[mask]
            wy = J["spine_01"][1] + .035
            v = np.where(front, np.abs(full[:, 0]), 1)
            q.h += .0012 * smooth(-v, -.0205, -.0190)                # flap over the zip
            seam(q, v - .0145, full[:, 1], both=False, stitch=.002)
            q.line(np.where(front, full[:, 0] - .0195, 1), .0010, .0012)
            back = np.where(front, 1, full[:, 1] - J["spine_03"][1] - .13)
            seam(q, back, full[:, 0])                               # yoke
            for sg in (-1, 1):
                seam(q, np.where(front, 1, full[:, 0] - sg * .085 * (1 - .25 * smooth(full[:, 1], wy, wy - .2))), full[:, 1])
            for a in (wy - .030, wy + .030):
                seam(q, full[:, 1] - a, full[:, 0])
            q.line(np.where(np.abs(c) < .01, c, 1), .0014, .0012)
            seam(q, np.where(c > 0, c - .001, 1), full[:, 0] + full[:, 1], both=False, stitch=.0035)
            flap = full[:, 1] - (J["spine_03"][1] + .075 + .062 - .036)
            q.line(np.where(c > .001, flap, 1), .0014, .0016)
            q.bolts(np.abs(full[:, 0]) + (~front) * 9, full[:, 1], [(.088, J["spine_03"][1] + .108)], .0055)

        part(arm, sleeve)
        part(leg, trouser)
        part(torso, body)
    grain, n1, mid = S.noise(P, 900, 3), S.fbm(P, 7, 3, 2), S.noise(P, 330, 8)
    # Woven twill: fine slanting ribs.
    twill = np.sin((uv[:, 0] + uv[:, 1]) * 2 * np.pi / .0024)
    t.h += .00006 * twill + (grain - .5) * .00012
    t.c *= (1 + .05 * twill + (n1 - .5) * .12 + (grain - .5) * .10 + (mid - .5) * .05)[:, None]
    t.over((1 - smooth(ao, .45, .9)) * .30, CLOTH * .45, .94)
    t.over(smooth(ao, .90, 1.0) * .10, TAPE)                          # worn pale on the crests
    # Old oil on the thighs and chest, dust below the knee.
    oil = smooth(S.fbm(P, 16, 3, 61), .60, .72) * smooth(S.fbm(P, 5, 2, 23), .45, .6)
    t.over(oil * .14, CLOTH * .35, .75)
    t.over(ground * (.10 + .4 * smooth(n1, .42, .7)) * .6, S.DUST * 1.3, .95)
    return t


S.paint_part = paint_part


def main():
    cl = S.Cloth()
    canon = Work("body_m", cl, None)
    S.log("built body_m")
    dens = S.atlas(canon.parts)
    S.reduce_all(canon)
    # Belts and straps sit at another height on every body, so they leave no shadow in the shared picture.
    everything = canon.parts
    strapped = lambda p: p.mesh == "belt" or p.name.startswith(("boot_strap", "boot_buckle"))
    for belt in (True, False):
        canon.parts = [p for p in everything if strapped(p) == belt]
        S.ambient(canon)
    canon.parts = everything
    S.bake(canon, dens)
    for n in S.BODIES:
        s = canon if n == "body_m" else Work(n, cl, canon.folds, canon)
        S.log(n, [S.export(s, lv)[1] for lv in range(3)])


if __name__ == "__main__":
    main()
