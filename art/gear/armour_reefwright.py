"""Reefwright armour: grown, not built. Pale bands slide over each other on dark skin, with a bubble face in a hood.
No straight edges and no bolts: everything is held by copper sinew and bone toggles."""
import math
import sys

from worn import JOINTS, TORSO_SKIN as BODY, Ball, Worn, limb, shoulder

import bmesh
from mathutils import Vector

BONE, DARK, AMBER, SINEW, HIDE = "reef_bone", "reef_dark", "reef_amber", "reef_copper", "leather_dark"


def wave(a, seed):
    r = math.radians(a)
    return math.sin(2 * r + seed) * 0.5 + math.sin(5 * r + seed * 2.3) * 0.35 + math.sin(9 * r - seed) * 0.15


class Reef(Worn):
    def scale(self, skin, t0, t1, a=(-180, 180), off=0.002, flare=0.009, thick=0.004, seed=0.0, mat=BONE, wavy=0.007,
              round=0.35, steps=None, bulge=0.0, sag=0.0, back=None):
        """One overlapping band from its tucked edge t0 to its free edge t1, which lifts away by `flare`.
        wavy: how far the free edge wanders, metres. round: how much the ends of an open band curl up.
        sag: free edge hangs lower in the middle, metres. back: limit on height between 140 and 220 degrees."""
        whole = a[1] - a[0] >= 359.9
        steps = steps or max(8, int((a[1] - a[0]) / 9))
        way = 1 if t1 > t0 else -1
        long = abs(t1 - t0)
        # Section of the band: (share of its length, height above the inner face as a share of thick)
        section = [(0.0, 0.0), (0.0, 0.8), (0.18, 1.0), (0.45, 1.1), (0.72, 1.15), (0.93, 1.05), (1.0, 0.62), (0.985, 0.18), (0.9, 0.0), (0.5, 0.0)]
        bm = bmesh.new()
        rows = []
        for i in range(steps if whole else steps + 1):
            f = i / steps
            if not whole:  # more steps near the ends, where the corners turn
                f = 0.3 * f + 0.7 * (0.5 - 0.5 * math.cos(math.pi * f))
            aa = a[0] + (a[1] - a[0]) * f
            u = 2 * f - 1
            end = 0.0 if whole else min(0.47, round) * long * (1 - max(0.0, 1 - abs(u) ** 5) ** 0.35)
            lower = long + wavy * skin.unit * wave(aa, seed) + sag * skin.unit * (1 - u * u) - end
            upper = 0.0 if whole else end * 0.95
            row = []
            for s, h in section:
                d = upper + (lower - upper) * s
                hh = off + flare * s ** 1.4 * (1 if whole else 1 - 0.8 * u ** 6) + bulge * math.sin(math.pi * min(1, s)) + h * thick
                if back:
                    away = abs((aa % 360) - 180)
                    m = max(0.0, min(1.0, (70 - away) / 28))
                    hh = hh + (min(hh, back * (0.35 + 0.65 * s) * (0.6 + 0.4 * h)) - hh) * m
                row.append(bm.verts.new(skin.at(t0 + way * d, aa, hh)))
            rows.append(row)
        n = len(section)
        for i in range(len(rows) if whole else len(rows) - 1):
            p, q = rows[i], rows[(i + 1) % len(rows)]
            for s in range(n):
                bm.faces.new((p[s], p[(s + 1) % n], q[(s + 1) % n], q[s]))
        if not whole:
            bm.faces.new(rows[0])
            bm.faces.new(rows[-1][::-1])
        return self._add(bm, mat, 0, angle=70)

    def scales(self, skin, t0, t1, count, lap=1.35, seed=0.0, **kw):
        step = (t1 - t0) / count
        for i in range(count):
            self.scale(skin, t0 + step * i, min(t0 + step * (i + lap), t1) if t1 > t0 else max(t0 + step * (i + lap), t1), seed=seed + i * 1.9, **kw)

    def pod(self, at, radii, mat, lean=0.0, side=1, power=2.0, ripple=0.0, count=0, egg=0.0, along=22, around=20):
        """Smooth seed shape. ripple and count give ribs along it; egg makes the bottom fatter."""
        ball = Ball(at, radii, power, side, lean)
        plain = ball.skin

        class Egg(Ball):
            def skin(self, t, a):
                p = plain(t, a)
                d = p - self.c
                k = 1 - egg * d.z / radii[2]
                return self.c + Vector((d.x * k, d.y * k, d.z))
        ball = Egg(at, radii, power, side, lean)
        self._skin(ball, 0.004, 0.996, mat, along, around, (lambda t, a: ripple * math.sin(t * count * math.tau)) if ripple else None)
        return ball

    def knob(self, at, r, mat, flat=0.7):
        self._skin(Ball(at, (r * flat, r, r)), 0.02, 0.98, mat, 8, 12)

    def spine_of(self, points, r, mat, radii=None, sides=10, n=8):
        return self.sweep(points, r, mat, sides=sides, n=n, radii=radii or [0.55, 1.0, 1.1, 0.95, 0.35])


GROW = {"light": 0, "medium": 1, "heavy": 2}


def helmet(w):
    k = Reef(f"reefwright_{w}_helmet")
    g = GROW[w]
    with k.on("chest"):
        rings = (2, 4, 4)[g]
        for i in range(rings):  # ringed copper collar
            z = 1.496 + i * 0.0105
            r = 0.112 + (0.006, 0.010, 0.018)[g] - i * 0.0045
            k.sweep([(math.sin(math.tau * j / 40) * r * (1 + 0.012 * wave(j * 9, i)), math.cos(math.tau * j / 40) * r * 1.04 - 0.002, z + 0.0015 * wave(j * 9, i + 2)) for j in range(40)],
                    0.0068, SINEW, 8, closed=True, n=0)
        k.seat(0.110, HIDE, SINEW, 4)
        k.lathe([(1.489, 0), (1.489, 0.106), (1.532, 0.100), (1.532, 0)], HIDE, (0, -0.002, 0), (90, 0, 0), 40)
    c = (0, 0.004, 1.655)
    with k.on("head"):
        if w == "light":  # a bubble held in a thin bone cradle
            glass = Ball(c, (0.134, 0.146, 0.140))
            k._skin(glass, 0.004, 0.84, "visor_gold", 34, 44)
            k.scale(glass, 0.845, 0.70, off=0.001, flare=0.005, thick=0.006, seed=1.0, wavy=0.010, steps=44)
            for a, top, r in ((180, 0.0, 1.35), (128, 0.10, 0.8), (-128, 0.10, 0.8)):
                k.sweep([tuple(glass.at(0.80 + (top - 0.80) * i / 14, a + 7 * math.sin(i * 0.5) * (a != 180), 0.004)) for i in range(15)], 0.010 * r, BONE, 10, flat=1.5, n=0,
                        radii=[1.3, 1.0, 0.85, 0.75, 0.55, 0.2])
            k.scale(glass, 0.80, 0.45, (142, 218), off=0.002, flare=0.008, thick=0.005, seed=2, sag=0.02, round=0.6)
            for s in (1, -1):
                k.knob((s * 0.130, -0.022, 1.622), 0.018, AMBER)
                k.sweep([tuple(glass.at(0.575 + 0.055 * math.cos(q), s * (99 + 12 * math.sin(q)), 0.005)) for q in [math.tau * i / 16 for i in range(16)]], 0.0050, BONE, 8, closed=True, n=0)
        else:
            big = 1.0 if w == "medium" else 1.05

            class Hood(Ball):
                """Pulled up and back into a soft peak."""
                def skin(self, t, a):
                    p = super().skin(t, a)
                    d = p - self.c
                    up = max(0.0, d.z / self.r[2])
                    rear = max(0.0, -d.y / self.r[1])
                    p.z += 0.016 * up ** 3
                    p.y -= (0.018 if w == "medium" else 0.010) * up * rear
                    return p
            hood = Hood((0, -0.004, 1.652), (0.142 * big, 0.156 * big, 0.152 * big), 2.0)
            k._skin(hood, 0.004, 0.845, BONE, 44, 60, lambda t, a: 0.0012 * wave(a + t * 200, 1) * 0.5)
            wide = 53 if w == "medium" else 40
            tt = (0.262, 0.742) if w == "medium" else (0.330, 0.665)
            # Rolled lip, copper ring, then the bubble.
            k.patch(hood, tt, (-wide, wide), DARK, -0.004, 0.008, 2.0, across=24, along=20, bevel=0)
            k.rim(hood, tt, (-wide, wide), 0.0105, BONE, 2.0, off=0.002, count=52, sides=12)
            k.rim(hood, tt, (-wide, wide), 0.0052, SINEW, 2.0, off=0.009, count=52, sides=8, inset=0.90)
            k.patch(hood, tt, (-wide * 0.88, wide * 0.88), "visor_gold", 0.001, 0.003, 2.0, dome=0.018 if w == "medium" else 0.012, across=26, along=22, bevel=0, taper=(1, 1))
            for s in (1, -1):
                x = 0.143 * big
                k.knob((s * x, -0.012, 1.628), 0.021, AMBER)
                k.sweep([(s * (x - 0.001), -0.012 + 0.022 * math.cos(q), 1.628 + 0.022 * math.sin(q)) for q in [math.tau * i / 18 for i in range(18)]], 0.0055, SINEW, 8, closed=True, n=0)
            if w == "medium":
                k.line(hood, [(0.05, 180), (0.3, 180), (0.55, 180), (0.80, 180)], 0.0055, BONE, 0.001, 8, flat=1.3)
                k.scales(hood, 0.60, 0.84, 2, a=(112, 248), off=0.001, flare=0.007, thick=0.004, seed=3, round=0.5)
            else:  # shell: plates stacked back over the crown
                for i in range(6):
                    t0 = 0.10 + i * 0.118
                    half = 62 + i * 5
                    k.scale(hood, t0, t0 + 0.170, (180 - half, 180 + half), off=0.001, flare=0.013, thick=0.005, seed=i * 1.7, round=0.55, sag=0.006)
                k.scale(hood, 0.10, 0.315, (-66, 66), off=0.001, flare=0.016, thick=0.006, seed=5, round=0.6, sag=0.0, wavy=0.004)  # brow
                k.scale(hood, 0.70, 0.815, (-58, 58), off=0.004, flare=0.008, thick=0.006, seed=6, round=0.5, sag=0.004)
    return k.export("armour")


def node_at(z):
    return "chest" if z > 1.165 else "spine" if z > 1.015 else "hips"


def chest(w):
    k = Reef(f"reefwright_{w}_chest")
    g = GROW[w]
    lift = (0.0, 0.001, 0.004)[g]
    with k.on("chest"):
        # Two breast shells either side of a leaf of bone.
        top, low = (1.412, 1.290) if w == "light" else (1.432, 1.262)
        for s in (1, -1):
            k.scale(BODY, top, low, sorted((s * 7, s * (58 if w == "light" else 82))), off=0.004 + lift, flare=0.007, thick=0.006 + lift / 2, seed=s * 1.4, wavy=0.006, round=0.45, sag=0.010, bulge=0.004)
            if w != "light":
                k.scale(BODY, 1.450, 1.392, sorted((s * 22, s * 78)), off=0.004 + lift, flare=0.010, thick=0.005, seed=s * 2.4 + 1, wavy=0.004, round=0.4, sag=0.004)
        k.patch(BODY, (1.236 if w == "light" else 1.205, top + 0.006), (-12, 12), BONE, 0.010 + lift, 0.007, 1.75, dome=0.006, across=10, along=16, bevel=0)
        k.line(BODY, [(top - 0.012, 0), (1.33, 1.5), (1.255, 0)], 0.0022, SINEW, 0.0225 + lift, 6)
        # Copper sinew under the breast shells, held by amber.
        for s in (1, -1):
            k.line(BODY, [(1.268, s * 9), (1.250, s * 30), (1.262, s * 56), (1.300, s * 88)], 0.0036, SINEW, 0.004, 8)
            if w != "heavy":
                k.harness(s, 0.110, 1.415, 1.430, 0.026, 0.009, BONE)
    rows = []
    if w == "light":  # loose bands: three, with skin between, tied by sinew
        for i, z in enumerate((1.232, 1.158, 1.084)):
            rows.append((z, z - 0.052, (-66 + i * 5, 66 - i * 5)))
    elif w == "medium":  # rib bands: open along the spine
        for i in range(6):
            z = 1.268 - i * 0.041
            rows.append((z, z - 0.056, (-150, 150)))
    else:
        for i in range(8):
            z = 1.285 - i * 0.041
            rows.append((z, z - 0.058, (-180, 180)))
    for i, (z0, z1, a) in enumerate(rows):
        with k.on(node_at((z0 + z1) / 2)):
            k.scale(BODY, z0, max(z1, 0.934), a, off=0.002, flare=(0.006, 0.009, 0.015)[g], thick=(0.005, 0.0045, 0.006)[g], seed=i * 1.9, wavy=0.0055, round=0.4,
                    sag=(0.006, 0.0, 0.0)[g], back=0.0145, steps=44 if g else 22)
            if w == "light":
                for s in (1, -1):
                    k.line(BODY, [(z0 - 0.02, s * (a[1] - 8)), (z0 - 0.03, s * 100), (z0 - 0.022, s * 138), (z0 - 0.030, 180 * s)], 0.0040, SINEW, 0.003, 8)
                    k.block(BODY, z0 - 0.024, s * (a[1] - 10), 0.012, (0.018, 0.012, 0.007), AMBER, 0.0055)
    with k.on("chest"):  # shoulder blades
        n = (0, 2, 3)[g]
        for i in range(n):
            z = 1.435 - i * 0.052
            for s in ((1, -1) if w == "medium" else (1,)):
                a = sorted((s * 104, s * 172)) if w == "medium" else (100, 260)
                k.scale(BODY, z, z - 0.070, a, off=0.002, flare=0.007, thick=0.004, seed=i + s, wavy=0.004, round=0.4, back=0.014)
        if w == "light":
            k.scale(BODY, 1.425, 1.330, (146, 214), off=0.002, flare=0.006, thick=0.004, seed=4, wavy=0.004, round=0.5, sag=0.010, back=0.014)
        # Diagonal strap from the left shoulder with a bone toggle.
        out = 0.024 + lift * 1.6 + (0.004 if g == 2 else 0)
        path = [(1.455, -66), (1.415, -50), (1.355, -36), (1.290, -14), (1.235, 10), (1.196, 30)]
        k.strap([tuple(BODY.at(t, a, out)) for t, a in path], 0.024, 0.003, "canvas_tan", n=8)
        k.block(BODY, 1.235, 10, out + 0.002, (0.034, 0.016, 0.010), BONE, 0.0075, turn=35)
        k.block(BODY, 1.196, 30, out - 0.002, (0.040, 0.030, 0.008), BONE, 0.0060, turn=-52)
    with k.on("hips"):
        if w == "light":
            k.line(BODY, [(1.000, a) for a in range(-180, 180, 30)] + [(1.000, 180)], 0.0060, SINEW, 0.004, 8, flat=1.4)
            k.block(BODY, 1.000, 0, 0.006, (0.040, 0.030, 0.012), BONE, 0.0085)
        else:
            k.scale(BODY, 1.012, 0.952, (-70, 70) if w == "medium" else (-128, 128), off=0.002, flare=0.012 + lift, thick=0.005, seed=9, wavy=0.006, round=0.5, sag=0.004)
        for s in (1, -1):  # seed-shaped pouches
            at = BODY.at(0.985, s * 116, 0.020)
            k.pod(tuple(at), (0.026, 0.034, 0.042), HIDE if w == "light" else DARK, side=s, egg=0.18, along=14, around=16)
            k.knob(tuple(BODY.at(1.000, s * 116, 0.047)), 0.008, AMBER)
    return k.export("armour")


def arms(w):
    k = Reef(f"reefwright_{w}_arms")
    g = GROW[w]
    for s in (1, -1):
        upper, fore = limb("upper_arm", s), limb("forearm", s)
        cap = shoulder(s, (0.98, 1.0, 1.08)[g])
        with k.on("shoulder", s):
            if w == "light":
                k.scale(cap, 0.03, 0.40, (28, 152), off=0.003, flare=0.005, thick=0.005, seed=s, round=0.5, sag=0.012, bulge=0.003)
                with k.on("upper_arm", s):
                    k.line(upper, [(0.30, 20), (0.34, 90), (0.30, 160), (0.36, 250), (0.30, 380)], 0.0040, SINEW, 0.004, 8)
            else:
                k._skin(cap, 0.01, 0.24, BONE, 8, 24, off=0.004 if g < 2 else 0.010)
                for i in range(3):
                    half = 88 - i * 4
                    k.scale(cap, 0.20 + i * 0.115, 0.375 + i * 0.115, (90 - half, 90 + half), off=0.002 + (0.004 if g == 2 else 0), flare=(0, 0.010, 0.014)[g], thick=0.005, seed=i * 2 + s,
                            round=0.35, wavy=0.005)
        with k.on("upper_arm", s):
            if w != "light":
                k.scales(upper, 0.30, 0.52 if w == "medium" else 0.86, 1 if w == "medium" else 3, a=(-20, 200) if w == "medium" else (-46, 226), off=0.002, flare=0.009 - 0.0025 * (g == 2), thick=0.0045, seed=7 + s)
                if w == "medium":
                    k.line(upper, [(0.58, -60), (0.60, 60), (0.57, 180), (0.58, 300)], 0.0036, SINEW, 0.004, 8)
        with k.on("forearm", s):
            if w == "light":
                for i in range(2):
                    k.scale(fore, 0.56 + i * 0.13, 0.72 + i * 0.13, (-40, 220), off=0.002, flare=0.006, thick=0.0045, seed=i + s, wavy=0.005)
            else:
                t0 = 0.24 if w == "medium" else 0.09
                k.scales(fore, t0, 0.855, 4 if w == "medium" else 6, off=0.002, flare=(0, 0.009, 0.011)[g], thick=0.0045, seed=s * 3, wavy=0.005, steps=30)
            if w == "heavy":  # elbow point
                k.scale(fore, -0.10, 0.16, (118, 242), off=0.007, flare=0.006, thick=0.006, seed=4, sag=0.012, round=0.6)
    return k.export("armour")


def legs(w):
    k = Reef(f"reefwright_{w}_legs")
    g = GROW[w]
    for s in (1, -1):
        thigh, shin = limb("thigh", s), limb("shin", s)
        with k.on("thigh", s):
            if w == "light":
                k.scale(thigh, 0.22, 0.42, (18, 132), off=0.003, flare=0.007, thick=0.005, seed=s, round=0.5, sag=0.016)
                k.line(thigh, [(0.30, 132), (0.33, 200), (0.33, 300), (0.29, 378)], 0.0042, SINEW, 0.004, 8)
            else:
                k.scales(thigh, 0.19, 0.74 if w == "medium" else 0.84, 4 if w == "medium" else 6, a=(-38, 118) if w == "medium" else (-42, 222), off=0.002, flare=(0, 0.011, 0.018)[g],
                         thick=0.005, seed=s * 2, wavy=0.007)
                if w == "medium":
                    for t in (0.28, 0.55):
                        k.line(thigh, [(t, 112), (t + 0.02, 180), (t + 0.02, 260), (t, 328)], 0.0040, SINEW, 0.004, 8)
        with k.on("knee", s):
            k.knee_pad(s, (-0.090, 0.075), (-60, 60), 0.010, "reef_dark")
            k.scale(shin, -0.105, 0.085, (-66, 66), off=0.010, flare=0.010 + 0.004 * g, thick=0.006, seed=s, sag=0.008, round=0.6, bulge=0.006)
        with k.on("shin", s):
            if w == "light":  # calf bands sit behind
                for i in range(3):
                    k.scale(shin, 0.20 + i * 0.13, 0.36 + i * 0.13, (62, 298), off=0.002, flare=0.007, thick=0.0045, seed=i * 2 + s, wavy=0.006)
                    k.line(shin, [(0.29 + i * 0.13, -66), (0.305 + i * 0.13, 0), (0.29 + i * 0.13, 66)], 0.0036, SINEW, 0.004, 8)
            else:
                k.scales(shin, 0.09, 0.735, 5 if w == "medium" else 7, a=(-112, 112) if w == "medium" else (-180, 180), off=0.002, flare=(0, 0.010, 0.017)[g], thick=0.005, seed=s * 4, wavy=0.006)
                if w == "medium":
                    for t in (0.30, 0.56):
                        k.line(shin, [(t, 108), (t + 0.02, 180), (t, 252)], 0.0040, SINEW, 0.004, 8)
    return k.export("armour")


def boots(w):
    k = Reef(f"reefwright_{w}_boots")
    g = GROW[w]
    for s in (1, -1):
        shin, fore = limb("shin", s), limb("forearm", s)
        fx = JOINTS["foot"][0] * s
        with k.on("foot", s):
            foot = k.boot(s, HIDE, SINEW, thick=(0.013, 0.014, 0.020)[g], tread=0.0065, fat=(1.04, 1.05, 1.10)[g])
            if w == "light":  # fins: webbed toe fan and a heel fin
                k.scale(foot, 0.66, 0.99, (-92, 92), off=0.001, flare=0.003, thick=0.004, seed=s, wavy=0.004, round=0.2)
                for i in range(5):
                    q = (i - 2) * 0.21
                    tip = (fx + math.sin(q) * 0.088 + s * 0.004, 0.150 + math.cos(q) * 0.092, 0.017)
                    k.sweep([(fx + (i - 2) * 0.018, 0.140, 0.050), (fx + math.sin(q) * 0.065, 0.150 + math.cos(q) * 0.055, 0.036), tip], 0.0045, SINEW, 7, radii=[1, 0.8, 0.35])
                bm = bmesh.new()  # web between the rays
                pts = []
                for i in range(17):
                    q = (i / 16 - 0.5) * 0.84
                    r = 0.086 - 0.010 * abs(math.sin(math.pi * i / 4))
                    pts.append(((fx + (i / 16 - 0.5) * 0.072, 0.140), (fx + math.sin(q) * r * 0.92 + s * 0.004, 0.150 + math.cos(q) * r)))
                a, b, c, d = [], [], [], []
                for (x0, y0), (x1, y1) in pts:
                    a.append(bm.verts.new((x0, y0, 0.049))); b.append(bm.verts.new((x1, y1, 0.018)))
                    c.append(bm.verts.new((x0, y0, 0.045))); d.append(bm.verts.new((x1, y1, 0.014)))
                for i in range(16):
                    for p, q in ((a, b), (b, d), (d, c), (c, a)):
                        bm.faces.new((p[i], p[i + 1], q[i + 1], q[i]))
                bm.faces.new((a[0], b[0], d[0], c[0]))
                bm.faces.new((a[16], c[16], d[16], b[16]))
                k._add(bm, SINEW, 0, angle=60)
            elif w == "medium":  # claws
                k.scales(foot, 0.52, 0.985, 3, a=(-98, 98), off=0.001, flare=0.007, thick=0.0045, seed=s, wavy=0.003, round=0.25)
                for i in range(3):
                    x = fx + (i - 1) * 0.027 + s * 0.004
                    y = 0.190 if i == 1 else 0.180
                    k.sweep([(x, y - 0.020, 0.032), (x + (i - 1) * 0.004, y + 0.006, 0.030), (x + (i - 1) * 0.005, y + 0.013, 0.012)], 0.0100, SINEW, 8, radii=[1.0, 0.9, 0.5])
            else:  # holdfasts: rooted all round
                k.scales(foot, 0.34, 0.985, 4, a=(-100, 100), off=0.001, flare=0.010, thick=0.005, seed=s, wavy=0.003, round=0.2)
                for i in range(11):
                    q = math.radians(-150 + i * 30)
                    px, py = fx + math.sin(q) * 0.056, 0.058 + math.cos(q) * 0.135
                    ox, oy = math.sin(q) * 0.024, math.cos(q) * 0.024
                    if px * s < 0.066:
                        ox *= 0.5
                    k.sweep([(px - ox * 0.6, py - oy * 0.6, 0.052), (px + ox * 0.35, py + oy * 0.35, 0.032), (px + ox * 0.65, py + oy * 0.65, 0.008)], 0.0125, SINEW, 7, radii=[0.8, 1.0, 0.8], n=3)
            if w != "light":
                k.scale(foot, 0.30, 0.02, (-104, 104), off=0.001, flare=0.006, thick=0.0045, seed=3, wavy=0.003, round=0.2)
        with k.on("shin", s):
            k._skin(shin, 0.785, 1.06, HIDE, 6, 24, lambda t, a: 0.0015 * wave(a + t * 300, 1), off=0.005)
            if w == "light":
                k.spine_of([tuple(shin.at(0.80, 180, 0.004)), tuple(shin.at(0.90, 180, 0.020)), tuple(shin.at(1.02, 180, 0.030)), tuple(shin.at(1.10, 180, 0.012))], 0.007, BONE)
                k.line(shin, [(0.86, a) for a in range(-180, 181, 45)], 0.0042, SINEW, 0.008, 8)
            else:
                k.scales(shin, 0.80, 1.02, 2, a=(-180, 180), off=0.006, flare=0.007 + 0.005 * (g == 2), thick=0.0045, seed=s, wavy=0.004)
        with k.on("forearm", s):
            for i in range(3):
                k.line(fore, [(0.905 + i * 0.036, a) for a in range(-180, 181, 30)], 0.0050, SINEW, 0.006 - i * 0.0006, 6, n=2)
        glove(k, s, g)
    return k.export("armour")


def glove(k, s, g):
    x, y, z = JOINTS["hand"]
    back = Ball((x * s + 0.008 * s, y + 0.010, z - 0.055), (0.027, 0.046, 0.058), 2.6, s)
    with k.on("hand", s):
        k.scales(back, 0.16, 0.66, 2 + (g > 0), a=(42, 138), off=0.000, flare=0.004 + 0.001 * g, thick=0.0035, seed=s, wavy=0.003, round=0.4)
        for i in range(4):
            k.knob((x * s + 0.033 * s, y + 0.041 - i * 0.021, z - 0.094), 0.0095, BONE, 0.55)


def pack(w):
    k = Reef(f"reefwright_{w}_pack")
    with k.on("chest"):
        # Root that grips the shared mount.
        k.pod((0, -0.156, 1.300), (0.075, 0.020, 0.120), DARK, power=2.6, along=16)
        if w == "light":  # float: one long amber bladder in a bone cradle
            c = Vector((0, -0.215, 1.270))
            r = (0.066, 0.058, 0.170)
            ball = k.pod(tuple(c), r, AMBER, egg=0.16, along=26, around=26)
            for a in (0, 62, 120, 180, 240, 298):
                k.sweep([tuple(ball.at(0.03 + 0.94 * i / 12, a + 10 * math.sin(i / 12 * math.pi), 0.003)) for i in range(13)], 0.0070, BONE, 8, n=0, radii=[1.3, 0.8, 0.7, 0.8, 1.3])
            for t in (0.36, 0.66):
                k.line(ball, [(t, a) for a in range(-180, 181, 30)], 0.0044, SINEW, 0.010, 8, n=2)
            k.knob((0, -0.215, 1.444), 0.020, BONE, 1.0)
            k.knob((0, -0.215, 1.096), 0.024, BONE, 1.0)
        elif w == "medium":  # gill: a bone keel with soft plates fanned either side
            keel = [(0, -0.190, 1.500), (0, -0.245, 1.440), (0, -0.268, 1.300), (0, -0.255, 1.140), (0, -0.200, 1.040)]
            k.spine_of(keel, 0.024, BONE, [0.6, 1.0, 1.1, 0.9, 0.45], 12, 10)
            k.pod((0, -0.205, 1.275), (0.085, 0.050, 0.200), DARK, power=2.4, along=20)
            for i in range(8):
                f = i / 7
                z = 1.452 - f * 0.350
                wide = 0.150 + 0.050 * math.sin(math.pi * (0.15 + 0.75 * f))
                for s in (1, -1):
                    leaf(k, s, z, wide, 0.066, i)
        else:  # lung: two great ribbed sacs in a cage
            for s in (1, -1):
                c = (s * 0.112, -0.245, 1.255)
                ball = k.pod(c, (0.088, 0.086, 0.225), AMBER, side=s, power=2.2, ripple=0.0022, count=9, egg=0.14, along=40, around=26)
                for i in range(6):
                    t = 0.17 + i * 0.128
                    k.sweep([tuple(ball.at(t + 0.018 * math.sin(math.radians(a)), a, 0.004)) for a in range(35, 326, 15)], 0.0085, BONE, 8, n=0, radii=[0.6, 1.0, 1.0, 1.0, 0.6])
                k.sweep([(s * 0.112, -0.245, 1.470), (s * 0.100, -0.250, 1.515), (s * 0.050, -0.215, 1.540), (0, -0.200, 1.520)], 0.0150, SINEW, 10, radii=[1.3, 1.0, 1.0, 1.1])
            k.spine_of([(0, -0.185, 1.545), (0, -0.310, 1.470), (0, -0.335, 1.270), (0, -0.318, 1.090), (0, -0.200, 1.000)], 0.026, BONE, [0.7, 1.0, 1.1, 1.0, 0.5], 12, 10)
            for i in range(6):
                z = 1.460 - i * 0.075
                k.pod((0, -0.338 + 0.010 * abs(i - 2), z), (0.030, 0.020, 0.036), BONE, egg=0.2, along=10, around=12)
    return k.export("armour")


def leaf(k, s, z, wide, deep, i):
    """One gill plate: a drooping scalloped leaf from the keel outwards."""
    bm = bmesh.new()
    along, layers = 14, []
    for up in (0.0028, -0.0028):
        rows = []
        for j in range(along + 1):
            f = j / along
            x = s * (0.012 + wide * f)
            end = max(0.02, 1 - max(0, (f - 0.55) / 0.45) ** 2.5) ** 0.5  # rounds the tip
            half = deep * (0.30 + 0.70 * math.sin(math.pi * min(1, 0.22 + 0.62 * f))) * end
            y = -0.232 + 0.018 * f
            zz = z - 0.050 * f ** 1.8 + 0.004 * math.sin(f * 9 + i)
            rows.append([bm.verts.new((x, y + half * c * (0.62 if c > 0 else 1.0), zz + up * (1 - 0.6 * abs(c)) - (0.052 if c < 0 else -0.016) * end * abs(c) ** 1.3)) for c in (-1, -0.6, 0, 0.6, 1)])
        layers.append(rows)
    p, q = layers
    for j in range(along):
        for c in range(4):
            bm.faces.new((p[j][c], p[j][c + 1], p[j + 1][c + 1], p[j + 1][c]))
            bm.faces.new((q[j][c], q[j + 1][c], q[j + 1][c + 1], q[j][c + 1]))
        for c in (0, 4):
            bm.faces.new((p[j][c], p[j + 1][c], q[j + 1][c], q[j][c]))
    for j in (0, along):
        for c in range(4):
            bm.faces.new((p[j][c], p[j][c + 1], q[j][c + 1], q[j][c]))
    k._add(bm, BONE if i % 2 == 0 else SINEW, 0, angle=60)
    k.sweep([(s * (0.012 + wide * f), -0.232 + 0.018 * f, z + 0.003 - 0.050 * f ** 1.8 + 0.004 * math.sin(f * 9 + i)) for f in [j / 8 for j in range(9)]], 0.0050, BONE, 6, n=0, radii=[1.3, 1.0, 0.5])


def main(pieces):
    for w in ("light", "medium", "heavy"):
        for make in pieces:
            make(w)


if __name__ == "__main__":
    want = sys.argv[1:]
    main([f for f in (helmet, chest, arms, legs, boots, pack) if not want or f.__name__ in want])
