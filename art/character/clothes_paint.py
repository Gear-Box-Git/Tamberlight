"""Colour, roughness and relief of the work clothes, texel by texel. Used by clothes.py."""
import numpy as np

import suits as S
from suits import Paint, limb_xy, rgb, smooth

CLOTH, PATCH, THREAD, TAPE = rgb("#CFCEC9"), rgb("#A19F9A"), rgb("#F4F2EA"), rgb("#FFFFFF")
LEATHER, BOOT, SOLE, KNIT, BRASS = rgb("#4A3829"), rgb("#453B33"), rgb("#2B2A29"), rgb("#8E8A82"), rgb("#A8925F")
old_paint = S.paint_part


def stitch(t, d, along, thread=THREAD, w=.00062, pitch=.0036, deep=.0005):
    """One row of lock stitch: thread standing proud in a pulled-in groove, the cloth puckered beside it."""
    d = np.asarray(d, np.float32)
    q = np.abs(d)
    f = (along / pitch) % 1
    a = (q < w) & (f < .66)
    t.h -= deep * np.exp(-(q / .0014) ** 2)
    t.h += .00030 * np.exp(-(q / .005) ** 2) * np.sin(along * 2 * np.pi / .0125 + 1.7 * np.sin(along * 71))
    t.h += np.where(a, .00055 * (1 - (q / w) ** 2), 0)
    t.over(.62 * np.exp(-(q / .0014) ** 2) * ~a, t.c * .40)
    t.over(a * .9, thread, .75)


def felled(t, d, along, wide=.0080, side=1, thread=THREAD):
    """A flat-felled seam: one cloth folded over the other, two rows of stitches."""
    d = np.asarray(d, np.float32) * side
    t.h += .0010 * smooth(d, -.0004, .0004) * (1 - smooth(d, wide, wide + .004))
    t.over(.45 * np.exp(-((d + .0005) / .0007) ** 2), t.c * .4)
    stitch(t, np.where(np.abs(d) < .03, d - .0017, 1), along, thread)
    stitch(t, np.where(np.abs(d) < .03, d - wide + .0014, 1), along + .002, thread)


def cloth_finish(t, P, ao, edge=None):
    """What every piece of the coverall shares: fading, rubbed edges, shade in the folds."""
    grain, n1, mid = S.noise(P, 900, 3), S.fbm(P, 7, 3, 2), S.noise(P, 330, 8)
    t.c *= (1 + (n1 - .5) * .14 + (grain - .5) * .06 + (mid - .5) * .05)[:, None]
    t.h += (mid - .5) * .00010
    t.over((1 - smooth(ao, .45, .9)) * .28, CLOTH * .45, .94)
    t.over(smooth(ao, .90, 1.0) * .08, TAPE)
    if edge is not None:                                     # hems fade first
        t.over(np.exp(-(edge / .0011) ** 2) * (.25 + .3 * smooth(mid, .4, .7)), TAPE, .92)
    oil = smooth(S.fbm(P, 16, 3, 61), .62, .74) * smooth(S.fbm(P, 5, 2, 23), .47, .6)
    t.over(oil * .12, CLOTH * .35, .78)


def dust(t, P, J, on=1.):
    g = np.clip((J["calf_l"][1] + .08 - P[:, 1]) / .5, 0, 1) * on
    t.over(g * (.08 + .32 * smooth(S.fbm(P, 9, 3, 2), .42, .7)) * .6, S.DUST * 1.3, .95)


def coverall(t, p, P, s, ch):
    """Seams and tape of the cloth itself."""
    B, J = p.texB, s.J
    arm, leg = np.isin(ch, (2, 3)), np.isin(ch, (4, 5))
    fa, fl = s.arm_frames("l"), s.leg_frames("l")

    left = np.where(B[:, :1] > 0, [-1, 1, 1], 1)

    def part(mask, draw):
        if mask.any():
            q = Paint(mask.sum(), CLOTH, .88)
            draw(q, B[mask] * left[mask], mask)
            t.c[mask], t.r[mask], t.m[mask], t.h[mask] = q.c, q.r, q.m, q.h

    def tape(q, al, a, arc):
        q.over(np.abs(al - a) < .0125, TAPE, .42)
        q.h += .0005 * smooth(-np.abs(al - a), -.0129, -.0123)
        for sg in (-1, 1):
            stitch(q, al - a - sg * .0112, arc)

    def sleeve(q, b, mask):
        su, tu = limb_xy(b, fa["upper"])
        sl, tl = limb_xy(b, fa["lower"])
        up = su < fa["upper"]["L"]
        al, th = np.where(up, su, fa["upper"]["L"] + np.maximum(sl, 0)), np.where(up, tu, tl)
        tape(q, limb_xy(P[mask] * left[mask], fa["upper"])[0], .175, th * .064)
        felled(q, al - .040, th * .07, side=-1)
        felled(q, np.where(al > .042, (np.abs(th) - 1.95) * .060, 1), al)

    def trouser(q, b, mask):
        st, tt = limb_xy(b, fl["thigh"])
        sc, tc = limb_xy(b, fl["calf"])
        L = fl["thigh"]["L"]
        up = st < L
        al, th, r = np.where(up, st, L + np.maximum(sc, 0)), np.where(up, tt, tc), np.where(up, .100, .080)
        out = -1 if fl["thigh"]["d1"][0] > 0 else 1
        for sg in (-1, 1):
            felled(q, (th * out + sg * np.pi / 2) * r, al)
        tape(q, limb_xy(P[mask] * left[mask], fl["calf"])[0], .150, th * r)

    def body(q, b, mask):
        full = B[mask]
        front = ch[mask] == 0
        wy = s.beltline
        for sg in (-1, 1):                                    # shoulders and back pleats
            felled(q, np.where(front | (full[:, 1] < wy - .066), 1, (full[:, 0] - sg * .098) * -sg), full[:, 1])
        su, tu = limb_xy(b, fa["upper"])                      # the armholes run on from the sleeves
        far = np.linalg.norm(np.cross(b - fa["upper"]["o"], fa["upper"]["a"]), axis=1)
        felled(q, np.where((b[:, 0] < -.125) & (b[:, 1] > J["spine_03"][1] + .03), su - .040 - 1.1 * np.maximum(far - .066, 0), 1), tu * .07, side=-1)
        seat = full[:, 1] < wy - .03
        felled(q, np.where(seat & (~front | (full[:, 1] < J["thigh_l"][1] + .010)), full[:, 0] + .004, 1), full[:, 1])
        back = np.where(front, 1, full[:, 1] - J["spine_03"][1] - .13)
        q.h[np.abs(back) < .0095] = 0
        felled(q, back, full[:, 0], side=-1)
        for a, sg in ((wy - .027, 1), (wy + .027, -1)):       # waistband under the belt
            stitch(q, full[:, 1] - a, full[:, 0])
            q.h += .0008 * smooth((full[:, 1] - a) * sg, -.0030, -.0022) * (np.abs(full[:, 1] - wy) < .031)

    part(arm, sleeve)
    part(leg, trouser)
    part(~(arm | leg), body)
    return leg


def leather(t, P, base, along=None):
    n1, n2 = S.fbm(P, 26, 3, 6), S.fbm(P, 210, 2, 14)
    t.c *= (1 + (n2 - .5) * .16 + (n1 - .5) * .22)[:, None]
    t.r += (n1 - .5) * .14
    t.h += (n2 - .5) * .00016


def paint_part(p, P, N, f, uv, ch, ao, s):
    x, y, e = f[:, 0], f[:, 1], f[:, 2]
    n, J, k = len(P), s.J, p.paint
    t = Paint(n, CLOTH, .88)
    if k == "cloth":
        leg = coverall(t, p, P, s, ch)
        cloth_finish(t, P, ao)
        dust(t, P, J, leg)
        return t
    if k in ("pocket", "flap", "knee", "patch"):
        o = p.info["outline"]
        c = o.mean(0)
        round_ = np.arctan2(y - c[1], x - c[0]) * np.linalg.norm(o - c, axis=1).mean()
        top = p.info.get("top")
        on = e if top is None else np.where(y > top - .012, 1, e)      # a flap is sewn along its top edge
        if k == "knee":
            t = Paint(n, PATCH, .92)
        # along the edge, measured on straight sides so stitches stay even
        lo, hi = o.min(0), o.max(0)
        side = np.minimum(x - lo[0], hi[0] - x) < np.minimum(y - lo[1], hi[1] - y)
        run = np.where(side, y, x)
        stitch(t, on - .0022, run)
        stitch(t, on - .0085, run + .002)
        if k == "pocket":                                             # hem of the mouth
            stitch(t, np.where(x > lo[0] + .004, hi[1] - y - .016, 1), x)
        if k == "flap":
            stitch(t, np.where(y > top - .012, top - y - .0022, 1), x)
            stitch(t, np.where(y > top - .012, top - y - .0085, 1), x)
        if k == "knee":
            for a in (-.062, -.022, .018, .058):
                stitch(t, np.where(e > .009, y - a, 1), x)
            t.h += .0007 * np.abs(np.sin((y + .022) / .040 * np.pi)) ** .6 * smooth(e, .006, .014)
        cloth_finish(t, P, ao, np.maximum(e, 0))
        if k == "knee":
            t.over(smooth(e, .01, .04) * smooth(S.fbm(P, 22, 3, 9), .40, .62) * .22, TAPE * .92, .95)
        dust(t, P, J)
        return t
    if k in ("facing", "welt", "tab", "cuff", "collar"):
        if k == "facing":
            q = x * p.info["inner"]                                  # towards the zip
            stitch(t, p.info["width"] / 2 - q - .0022, y)
            stitch(t, q + p.info["width"] / 2 - .0022, y)
        elif k == "welt":
            stitch(t, e - .0018, y)
            for a in (.004, p.info["length"] - .004):
                bar = np.abs(y - a) < .0016
                t.h += bar * .0006 * np.abs(np.sin(x * np.pi / .0011))
                t.over(bar * .6, THREAD, .8)
        elif k == "tab":
            stitch(t, e - .0020, y)
            L = p.info["length"]
            for a in (.0105, L - .0105):
                bar = (np.abs(y - a) < .0014) & (e > .001)
                t.h += bar * .0006 * np.abs(np.sin(x * np.pi / .0011))
                t.over(bar * .6, THREAD, .8)
        elif k == "cuff":
            m = y - y.min()
            band = m > .003
            stitch(t, np.where(band, m - .0052, 1), x)
            stitch(t, np.where(band, m - .0385, 1), x)
            lapped = x / .036
            stitch(t, np.where(band, (lapped + .36) * .036 - .0025, 1), y)
            t.line((lapped + .385) * .036, .0007, .0010)
        else:
            stitch(t, e - .0030, np.where(np.abs(np.abs(x) - .30) < .012, y, x))
            stitch(t, e - .0085, np.where(np.abs(np.abs(x) - .30) < .012, y, x))
        cloth_finish(t, P, ao, np.maximum(e, 0) if k != "cuff" else None)
        return t
    if k == "zip":
        t = Paint(n, BRASS, .38, 1.)
        side = np.sign(x)
        f1 = (y / .0032 + .25 * side) % 1
        tooth = smooth(np.abs(f1 - .5), .34, .24) * smooth(-np.abs(x), -.0034, -.0028)
        t.h += .0011 * tooth
        t.over((1 - tooth) * .9, (.10, .09, .07), .8, .0)
        t.c *= (1 + (S.noise(P, 420, 5) - .5) * .3)[:, None]
        tape = np.abs(x) > .0036
        t.over(tape, rgb("#3A3936"), .92, 0.)
        t.h[tape] = .0002 * np.sin(y[tape] * 2 * np.pi / .0016)
        return t
    if k in ("slider", "metal"):
        t = Paint(n, BRASS if k == "slider" else rgb("#A9A7A1"), .34, .72)
        br = S.fbm(P, 240, 2, 6)
        t.r += (br - .5) * .3
        t.c *= (1 + (br - .5) * .22)[:, None]
        if p.info.get("hole"):
            q = np.hypot(x, np.maximum(np.abs(y + .007) - .0025, 0))
            on = (ch >= 4) & (q < .0015)
            t.over(on, (.05, .05, .05), .9, 0)
            t.h -= on * .0006
        t.over((1 - smooth(ao, .35, .8)) * .6, (.16, .14, .12), .8, .2)
        return t
    if k == "button":
        t = Paint(n, rgb("#3A3733"), .42)
        r = np.hypot(uv[:, 0], uv[:, 1])
        for a in (-1, 1):
            for b in (-1, 1):
                d = np.hypot(uv[:, 0] - a * .0014, uv[:, 1] - b * .0014)
                t.h -= .0008 * smooth(-d, -.0009, -.0006)
                t.over(smooth(-d, -.0009, -.0006), (.03, .03, .03), .9)
        for a in (-1, 1):                                            # thread between the holes
            q = (np.abs(uv[:, 0] - a * .0014) < .0004) & (np.abs(uv[:, 1]) < .0014)
            t.h += q * .0006
            t.over(q, THREAD * .9, .8)
        t.over(np.exp(-((r - .0050) / .0004) ** 2) * .3, (.55, .52, .48))
        t.over((1 - smooth(ao, .35, .8)) * .5, (.1, .1, .1), .8)
        return t
    if k == "leather":
        t = Paint(n, LEATHER, .55)
        leather(t, P, LEATHER)
        w = p.info["width"] / 2
        t.h -= .0005 * np.exp(-((e - .0052) / .0008) ** 2)
        stitch(t, e - .0036, y, rgb("#B9A67F"), .0005, .0042, .0003)
        if p.info.get("end"):
            L = p.info["length"]
            for i in range(5):                                       # holes
                d = np.hypot(x, y - L * .30 - i * .022)
                t.h -= .0016 * smooth(-d, -.0024, -.0017)
                t.over(smooth(-d, -.0024, -.0019), (.02, .015, .01), .9)
        t.over(np.exp(-np.maximum(e, 0) / .0010) * .5, rgb("#8A6E50"), .62)       # rubbed edges
        t.over((1 - smooth(ao, .4, .85)) * .5, (.07, .055, .04), .8)
        if p.mesh == "boots":
            t.over(.30 * smooth(S.fbm(P, 24, 3, 3), .45, .7), S.DUST * .9, .9)
        return t
    if k == "knit":
        t = Paint(n, KNIT, .93)
        band = y > np.max(y) * .55
        rib = np.abs(np.sin(uv[:, 0] * np.pi / .0030))
        loops = np.abs(np.sin(uv[:, 0] * np.pi / .0016 + .6 * np.sin(uv[:, 1] * np.pi / .0010)))
        h = np.where(band, rib ** .7 * .0008, loops * .00022)
        t.h += h
        t.over((1 - np.where(band, rib, .55 + .45 * loops)) * .42, KNIT * .45)
        t.c *= (1 + (S.noise(P, 500, 4) - .5) * .16 + (S.fbm(P, 20, 2, 5) - .5) * .10)[:, None]
        t.over((1 - smooth(ao, .3, .8)) * .45, KNIT * .35, .95)
        return t
    if k == "pad":
        t = Paint(n, LEATHER * .92, .66)
        a = uv[:, 0] / .06
        leather(t, P, LEATHER)
        d = (np.abs((a / (np.pi / 5)) % 1 - .5)) * .0377
        t.h -= .0012 * np.exp(-(d / .0018) ** 2)
        stitch(t, d - .0002, uv[:, 1], rgb("#B9A67F"))
        t.over((1 - smooth(ao, .4, .85)) * .5, (.08, .065, .05), .9)
        t.over(.22 * smooth(S.fbm(P, 24, 3, 3), .45, .7), S.DUST, .95)
        return t
    if k == "boot":
        return boot(p, P, f, ch, ao)
    if k == "sole":
        t = old_paint(p, P, N, f, uv, ch, ao, s)
        t.c = t.c * .6 + SOLE * .4
        return t
    return old_paint(p, P, N, f, uv, ch, ao, s)


def boot(p, P, f, ch, ao):
    """Oiled leather with a rubber toe cap and heel, a tongue line and creases where the foot bends."""
    z, h, e = f.T                                                    # fore-aft from the ankle, height, sideways
    n = len(P)
    t = Paint(n, BOOT, .50)
    leather(t, P, BOOT)
    thread = rgb("#A89A7C")
    toe = -(z + .128 + .25 * np.maximum(h - .03, 0))
    toe = np.where(h < .1, toe, -1)
    heel = -(np.hypot(z - .045, (h - .012) * .8) - .066)
    counter = -(np.hypot(z - .050, (h - .035) * .75) - .066)
    for d in (toe, heel):
        a = smooth(d, -.0005, .0005)
        t.h += .0014 * a
        t.over(a, S.RUBBER * 1.25, .74)
        t.over(.5 * np.exp(-((d + .0008) / .0008) ** 2), (.05, .045, .04), .9)
    t.h += .0008 * smooth(counter, -.0005, .0005) * (heel < 0)
    stitch(t, np.where(h < .1, toe + .0032, 1), h * 1.2 + np.abs(e), thread, .0006, .0040)
    stitch(t, np.where(h < .1, toe + .0072, 1), h * 1.2 + np.abs(e), thread, .0006, .0040)
    along = np.arctan2(h - .03, z - .05) * .088
    stitch(t, np.where(heel < -.002, counter - .0028, 1), along, thread, .0006, .0040)
    stitch(t, np.where(heel < -.002, counter - .0066, 1), along, thread, .0006, .0040)
    ang = np.arctan2(e, -z - .0)
    shaft = h - .168
    t.h += .0010 * smooth(shaft, -.0005, .0005)
    stitch(t, shaft - .0026, ang * .06, thread, .0006, .0040)
    stitch(t, shaft - .0066, ang * .06, thread, .0006, .0040)
    # creases across the ball and round the ankle
    wob = (S.fbm(P, 30, 2, 2) - .5) * .020
    for c0, w, tilt in ((-.092, .020, .15), (-.028, .022, -.9)):
        q = z + tilt * (h - .07) + wob
        m = np.exp(-((z - c0) / w) ** 2) * smooth(h, .025, .045) * (1 - smooth(h, .105, .15)) * smooth(S.fbm(P, 24, 2, 44), .35, .6)
        t.h -= .0016 * m * np.abs(np.sin(q * np.pi / .0105)) ** 9
        t.over(m * np.abs(np.sin(q * np.pi / .0105)) ** 9 * .4, BOOT * .5, .7)
    scuff = smooth(S.fbm(P, 60, 3, 15), .56, .72) * smooth(-(z + .08), .0, .07)
    t.over(scuff * .18, rgb("#857A6C"), .85)
    t.over((1 - smooth(h, .01, .13)) * (.10 + .34 * smooth(S.fbm(P, 26, 3, 3), .45, .72)) * .6, S.DUST, .95)
    t.over((1 - smooth(ao, .4, .85)) * .40, (.07, .06, .05), .9)
    return t
