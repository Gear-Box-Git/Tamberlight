"""Calloway & Finch armour: gloss ivory panels edged in copper over a tailored suit, brown leather, a round gold face shield.
Packs are made like fine luggage. Light sets show mostly cloth; heavy ones close up into a full front with broad pauldrons."""
import math
import sys

from worn import JOINTS, TORSO_SKIN as BODY, Ball, Surface, Torso, Worn, limb

from mathutils import Matrix, Vector

IVORY, COPPER, BRASS, HIDE, DARK, GOLD = "cal_ivory", "copper", "brass", "leather", "leather_dark", "visor_gold"
WEIGHTS = ("light", "medium", "heavy")


class Cap(Surface):
    """Shoulder dome with no pole in the way. t runs from the top (0) outwards and down (0.5 is straight out),
    a is 0 in the middle, 90 at the front, -90 at the back."""
    rise = -1

    def __init__(self, side, radii=(0.083, 0.094, 0.081)):
        x, y, z = JOINTS["upper_arm"]
        self.c, self.r, self.side = Vector((x * side, y, z - 0.004)), radii, side
        self.unit = 1 / (math.pi * radii[0])

    def middle(self, t):
        return self.c

    def skin(self, t, a):
        q, p = math.pi * t, math.radians(a)
        return self.c + Vector((self.side * math.sin(q) * math.cos(p) * self.r[0], math.sin(p) * self.r[1], math.cos(q) * math.cos(p) * self.r[2]))


def pick(w, *three):
    return three[WEIGHTS.index(w)]


def panel(k, skin, t, a, off=0.005, thick=0.006, edge=0.0022, shape=6.0, taper=(1.0, 1.0), dome=0.004, across=12, along=12, **more):
    """Ivory panel on a slightly larger copper backing, which shows as a thin bright edge."""
    mid = (t[0] + t[1]) / 2
    r = (skin.skin(mid, (a[0] + a[1]) / 2) - skin.middle(mid)).length
    dt, da = edge * skin.unit, math.degrees(edge / r)
    base = min(0.0026, thick * 0.45)
    k.patch(skin, (t[0] - dt, t[1] + dt), (a[0] - da, a[1] + da), COPPER, off, base, shape, 0, across, along, taper, bevel=0, **more)
    k.patch(skin, t, a, IVORY, off + base * 0.6, thick - base * 0.6, shape, dome, across, along, taper, bevel=0.0026, segments=2, **more)
    return off + thick


def sided(side, a0, a1):
    """Angle range on the torso for the right (+1) or left (-1)."""
    return tuple(sorted((a0 * side, a1 * side)))


def buckle(k, skin, t, a, off, wide, high):
    """Open square buckle with a tongue."""
    at, rot = skin.frame(t, a, off)
    m = Matrix.Rotation(math.radians(rot[2]), 3, "Z") @ Matrix.Rotation(math.radians(rot[1]), 3, "Y") @ Matrix.Rotation(math.radians(rot[0]), 3, "X")
    bar = 0.0042
    for x, y, sx, sy in ((0, high / 2, wide, bar), (0, -high / 2, wide, bar), (-wide / 2, 0, bar, high + bar), (wide / 2, 0, bar, high + bar), (0, 0, bar * 0.8, high)):
        k.box(tuple(at + m @ Vector((x, y, 0.002))), (sx, sy, 0.004), BRASS, 0.0011, rot)
    k.box(tuple(at + m @ Vector((wide * 0.22, 0, 0.0042))), (wide * 0.56, bar * 0.7, 0.003), BRASS, 0.0008, rot)


def helmet(w):
    k = Worn(f"calloway_{w}_helmet")
    radii = pick(w, (0.138, 0.148, 0.146), (0.144, 0.155, 0.150), (0.164, 0.176, 0.164))
    z = pick(w, 1.664, 1.666, 1.676)
    globe = Ball((0, 0.004, z), radii)
    with k.on("chest"):  # Stacked neck ring.
        r = pick(w, 0.108, 0.112, 0.122)
        k.seat(r + 0.002, HIDE, BRASS, 2)
        k.lathe([(1.489, 0.078), (1.489, r + 0.004), (1.493, r + 0.008), (1.499, r + 0.008), (1.503, r + 0.004), (1.503, 0.078)], BRASS, (0, -0.002, 0), (90, 0, 0), 48)
        rings = pick(w, 4, 4, 5)
        for i in range(rings):
            b, q = 1.5035 + i * 0.0125, r + 0.0015 * (i % 2)
            k.lathe([(b, 0.080), (b, q), (b + 0.003, q + 0.0045), (b + 0.0085, q + 0.0045), (b + 0.0115, q), (b + 0.0115, 0.080)],
                    HIDE if i in (1, 2) else COPPER, (0, -0.002, 0), (90, 0, 0), 48)
        if w != "light":  # Stand-up collar, open at the front.
            high, out = pick(w, 0, 1.566, 1.606), pick(w, 0, 0.150, 0.177)
            flare = Torso([(1.488, 0.128, 0.128, 0.130, -0.002), (high, out, out * 0.98, out * 0.99, -0.004), (1.70, out, out, out, -0.004)], 2.0)
            open_a = pick(w, 0, 62, 46)
            k.patch(flare, (1.490, high), (open_a, 360 - open_a), IVORY, 0.0, 0.0065, 4.5, across=44, along=8, bevel=0.002)
            k.rim(flare, (1.490, high), (open_a, 360 - open_a), 0.0024, COPPER, 4.5, off=0.0033, count=88, sides=6)
            if w == "heavy":
                k.line(flare, [(1.545, a) for a in range(open_a + 14, 348 - open_a, 6)], 0.0014, COPPER, 0.0068, 6, n=0)
    with k.on("head"):
        k._skin(globe, 0.004, 0.86, IVORY, 28, 48)["least_shade"] = 0.85
        mid, th, ah = pick(w, 0.475, 0.475, 0.480), pick(w, 0.292, 0.300, 0.305), pick(w, 60, 62, 64)
        face, wide = (mid - th, mid + th), (-ah, ah)
        k.patch(globe, face, wide, IVORY, -0.002, 0.007, 2.3, across=26, along=26, bevel=0.002, segments=1)
        k.patch(globe, (mid - th * 0.94, mid + th * 0.94), (-ah * 0.94, ah * 0.94), GOLD, 0.0, 0.006, 2.2, dome=0.011, across=26, along=26, bevel=0.0008, segments=1)
        k.rim(globe, (mid - th * 0.955, mid + th * 0.955), (-ah * 0.955, ah * 0.955), 0.0030, COPPER, 2.2, off=0.0062, count=72)
        # Seam over the crown and down the back.
        k.sweep([tuple(globe.at(t, 180, 0.0002)) for t in [i / 24 * 0.80 for i in range(25)]], 0.0011, COPPER, 6, n=0)
        for s in (1, -1):  # Hinge bosses of the face shield.
            at, rot = (s * (radii[0] - 0.003), 0.004, z - 0.012), (0, 0, -90 * s)
            k.lathe([(0, 0), (0, 0.021), (0.006, 0.021), (0.009, 0.018), (0.009, 0.0)], IVORY, at, rot, 28)
            k.lathe([(0.008, 0), (0.008, 0.0150), (0.012, 0.0150), (0.016, 0.0105), (0.017, 0.0)], COPPER, at, rot, 28)
        k.words(globe, 0.70, 180, 0.0002, "C & F", 0.013, COPPER)
        if w == "heavy":  # Sun brow over the shield, with a slim lamp each side.
            k.patch(globe, (0.105, 0.195), (-68, 68), IVORY, 0.0, 0.008, 4, across=26, along=5, bevel=0.0025, bend=0.75, taper=(0.9, 1.0))
            for s in (1, -1):
                k.tube(-0.030, 0.026, 0.0110, COPPER, (s * 0.148, 0.030, z + 0.092), sides=22)
                k.tube(0.024, 0.029, 0.0088, "lamp", (s * 0.148, 0.030, z + 0.092), sides=18)
    k.empty("lamp", (0, 0.130, z + 0.09), parent="head")
    return k.export("armour")


def brooch(k, t, a, off):
    """Small copper finch: wings, body and tail."""
    at, rot = BODY.frame(t, a, off)
    m = Matrix.Rotation(math.radians(rot[2]), 3, "Z") @ Matrix.Rotation(math.radians(rot[1]), 3, "Y") @ Matrix.Rotation(math.radians(rot[0]), 3, "X")
    for path, r, radii in ((((-0.012, 0.006), (-0.004, 0.001), (0.0, 0.0), (0.004, 0.001), (0.012, 0.006)), 0.0026, [0.35, 1, 1.25, 1, 0.35]),
                           (((0, 0.005), (0, -0.003), (0.001, -0.010)), 0.0024, [1.0, 1.1, 0.4])):
        k.sweep([tuple(at + m @ Vector((x, y, 0.0010))) for x, y in path], r, COPPER, 8, n=5, radii=radii)


def chest(w):
    k = Worn(f"calloway_{w}_chest")
    thick = pick(w, 0.007, 0.010, 0.013)
    with k.on("chest"):
        if w == "heavy":  # One closed front: two halves meeting on a hinged seam.
            for s in (1, -1):
                top = panel(k, BODY, (1.160, 1.400), sided(s, 1.2, 56), 0.006, thick, taper=(0.92, 0.94), dome=0.007, across=12, along=12, shape=9)
                panel(k, BODY, (1.180, 1.340), sided(s, 60, 98), 0.005, 0.009, across=8, along=10)
                panel(k, BODY, (1.408, 1.442), sided(s, 3, 58), 0.006, 0.008, across=12, along=4, dome=0.002, taper=(1, 0.86))
            seam = 0
        else:
            for s in (1, -1):
                top = panel(k, BODY, (1.168, 1.392), sided(s, 5.5 if s > 0 else 8.5, 45 if w == "light" else 50), 0.005, thick, taper=(0.90, 0.96), dome=0.006, along=14)
                if w == "medium":
                    panel(k, BODY, (1.185, 1.330), sided(s, 60, 96), 0.004, 0.007, across=8, along=10)
            seam = 7.0
        for z in (1.195, 1.245, 1.305, 1.360):  # Copper hinge pins down one edge.
            a = seam if seam else 0
            k.block(BODY, z, a, top - 0.003 if not seam else top - 0.001, (0.0085, 0.015, 0.0045), COPPER, 0.0016)
            k.bolt(BODY, z, a, top + 0.003, 0.0030, BRASS, False)
        brooch(k, 1.350, -27, top + 0.0045)
        k.line(BODY, [(1.350, 17), (1.350, 38)], 0.0009, COPPER, top + 0.0030, 6, n=4)
        # Two slim leather braces up to the shoulders, and a flat back panel for the pack to sit against.
        for s in (1, -1):
            k.harness(s, 0.062, 1.375, 1.360, 0.022, 0.0035, HIDE)
        k.patch(BODY, (1.190, 1.405), (150, 210), HIDE, 0.003, 0.005, 6, across=12, along=10)
        k.rim(BODY, (1.190, 1.405), (150, 210), 0.0009, "cord", 6, off=0.0084, inset=0.93, count=48, sides=5)
    with k.on("spine"):
        for i, z in enumerate((1.118, 1.066)):
            if w == "heavy":
                for s in (1, -1):
                    panel(k, BODY, (z, z + 0.036), sided(s, 1.5, 56 - i * 6), 0.005, 0.009, across=12, along=4, dome=0.002)
            elif w == "medium" or i == 0:
                panel(k, BODY, (z, z + 0.030), (-40 + i * 5, 40 - i * 5), 0.004, 0.006, across=16, along=4, dome=0.002)
    with k.on("hips"):
        k.band(BODY, (0.998, 1.036), HIDE, 0.003, 0.0050, bevel=0.0014, steps=44)
        for z in (1.0015, 1.0325):
            k.line(BODY, [(z, a) for a in range(-180, 181, 8)], 0.0007, "cord", 0.0082, 5, n=0)
        buckle(k, BODY, 1.017, -5, 0.0080, 0.044, 0.040)
        k.block(BODY, 1.017, -30, 0.0080, (0.012, 0.044, 0.0030), DARK, 0.0010)
        # Pouch with a folded flap, on the person's right.
        k.block(BODY, 0.978, 36, 0.006, (0.076, 0.070, 0.028), HIDE, 0.009)
        k.block(BODY, 0.996, 36, 0.032, (0.080, 0.036, 0.0045), DARK, 0.0020)
        k.bolt(BODY, 0.985, 36, 0.0365, 0.0050, BRASS, False)
        if w != "light":
            k.block(BODY, 0.978, -48, 0.006, (0.060, 0.066, 0.026), HIDE, 0.008)
            k.block(BODY, 0.996, -48, 0.030, (0.064, 0.034, 0.0045), DARK, 0.0020)
            k.bolt(BODY, 0.985, -48, 0.0345, 0.0050, BRASS, False)
        low = pick(w, 0.942, 0.934, 0.932)
        for s in (1, -1):
            panel(k, BODY, (low, 0.992), sided(s, pick(w, 72, 66, 64), pick(w, 100, 108, 116)), 0.004, pick(w, 0.006, 0.008, 0.012), across=10, along=6, dome=0.003)
    return k.export("armour")


def arms(w):
    k = Worn(f"calloway_{w}_arms")
    for s in (1, -1):
        upper, fore = limb("upper_arm", s), limb("forearm", s)
        with k.on("upper_arm" if w == "light" else "shoulder", s):
            if w == "light":
                k.line(upper, [(0.05, 90), (0.95, 90)], 0.0012, COPPER, 0.001, 6, n=0)
            elif w == "medium":
                cap = Cap(s)
                panel(k, cap, (-0.11, 0.47), (-58, 58), 0.003, 0.008, shape=4.5, dome=0.004, across=14, along=14, taper=(0.70, 1.0))
                k.line(cap, [(0.39, a) for a in range(-48, 49, 8)], 0.0012, COPPER, 0.0128, 6, n=0)
                with k.on("upper_arm", s):
                    panel(k, upper, (0.36, 0.78), (58, 122), 0.004, 0.006, across=8, along=12, taper=(1.0, 0.9))
            else:  # Three broad lames, each tucked under the one above.
                cap = Cap(s, (0.094, 0.104, 0.086))
                panel(k, cap, (0.46, 0.60), (-52, 52), 0.004, 0.009, shape=8, dome=0.002, across=14, along=5)
                panel(k, cap, (0.33, 0.49), (-59, 59), 0.011, 0.009, shape=8, dome=0.002, across=14, along=5)
                panel(k, cap, (-0.10, 0.37), (-64, 64), 0.018, 0.010, shape=4.5, dome=0.006, across=16, along=14, taper=(0.66, 1.0))
                k.line(cap, [(0.285, a) for a in range(-54, 55, 9)], 0.0014, COPPER, 0.0300, 6, n=0)
                with k.on("upper_arm", s):
                    panel(k, upper, (0.60, 0.86), (40, 140), 0.004, 0.008, across=12, along=7)
        with k.on("forearm", s):
            t0, wide = pick(w, 0.42, 0.26, 0.20), pick(w, 32, 40, 58)
            top = panel(k, fore, (t0, 0.83), (78 - wide, 78 + wide), 0.004, pick(w, 0.006, 0.008, 0.011), across=12, along=12, taper=(1.0, 0.88))
            k.line(fore, [(t0 + 0.08, 78 - wide * 0.35), (0.76, 78 - wide * 0.35)], 0.0009, COPPER, top + 0.0024, 6, n=5)
            if w == "heavy":
                k.patch(fore, (-0.05, 0.13), (125, 235), HIDE, 0.008, 0.008, 2.6, dome=0.009, across=12, along=8)
                panel(k, fore, (0.28, 0.80), (190, 262), 0.004, 0.008, across=8, along=10)
            for t in pick(w, (0.60,), (0.36, 0.72), (0.36, 0.72)):
                k.band(fore, (t - 0.022, t + 0.022), HIDE, 0.002, 0.0030, (78 + wide - 4, 438 - wide + 4), 22, 0)
    return k.export("armour")


def legs(w):
    k = Worn(f"calloway_{w}_legs")
    for s in (1, -1):
        thigh, shin = limb("thigh", s), limb("shin", s)
        with k.on("thigh", s):
            t1, wide, thick = pick(w, 0.56, 0.78, 0.80), pick(w, 24, 30, 38), pick(w, 0.007, 0.009, 0.013)
            top = panel(k, thigh, (0.20, t1), (90 - wide, 90 + wide), 0.006, thick, across=8, along=10, taper=(1.0, 0.86), dome=0.004)
            k.line(thigh, [(0.235, 90 - wide * 0.45), (t1 - 0.045, 90 - wide * 0.40)], 0.0010, COPPER, top + 0.0024, 6, n=6)
            k.bolt(thigh, t1 - 0.035, 90 + wide * 0.35, top + 0.0008, 0.0036, COPPER, False)
            for t in pick(w, (0.34,), (0.32, 0.64), (0.32, 0.66)):
                k.band(thigh, (t - 0.014, t + 0.014), HIDE, 0.002, 0.0032, (90 + wide - 4, 450 - wide + 4), 26, 0)
            if w == "heavy":
                panel(k, thigh, (0.20, 0.76), (-36, 44), 0.006, 0.011, across=10, along=10, taper=(1.0, 0.86))
            elif w == "medium":
                panel(k, thigh, (0.26, 0.58), (-28, 40), 0.005, 0.007, across=12, along=10, taper=(1.0, 0.90))
        with k.on("knee", s):
            knee = pick(w, 38, 44, 52)
            k.knee_pad(s, (-0.10, 0.125), (-knee, knee), 0.010)
            panel(k, shin, (-0.10, 0.125), (-knee, knee), 0.010, pick(w, 0.007, 0.009, 0.013), shape=4, across=14, along=10, dome=pick(w, 0.007, 0.009, 0.013))
        if w == "light":
            continue
        with k.on("shin", s):
            wide = pick(w, 0, 42, 56)
            top = panel(k, shin, (0.175, 0.728), (-wide, wide), 0.005, pick(w, 0, 0.008, 0.012), across=10, along=10, taper=(1.0, 0.84))
            k.line(shin, [(0.21 + i * 0.045, 0) for i in range(12)], 0.0013, COPPER, top + 0.0042, 6, n=0)
            for t in (0.28, 0.62):
                k.band(shin, (t - 0.015, t + 0.015), HIDE, 0.002, 0.0032, (wide - 5, 365 - wide), 22, 0)
            if w == "heavy":
                panel(k, shin, (0.18, 0.66), (128, 232), 0.005, 0.008, across=8, along=8, taper=(1.0, 0.86))
    return k.export("armour")


def boots(w):
    k = Worn(f"calloway_{w}_boots")
    for s in (1, -1):
        shin, fore = limb("shin", s), limb("forearm", s)
        with k.on("foot", s):
            foot = k.boot(s, HIDE, DARK, thick=pick(w, 0.012, 0.016, 0.022), tread=pick(w, 0.003, 0.006, 0.008), toe=None, heel=None,
                          fat=pick(w, 1.05, 1.08, 1.12))
            k.patch(foot, (0.70 if w == "light" else 0.74, 0.985), (-96, 96), pick(w, HIDE, DARK, IVORY), 0.0008, 0.0055, 5, across=18, along=8, bevel=0.0012, segments=1)
            k.patch(foot, (0.012, 0.17), (-104, 104), DARK, 0.0008, 0.0045, 5, across=16, along=6, bevel=0.0012, segments=1)
            for t in pick(w, (0.52,), (0.47, 0.60), (0.45, 0.56, 0.67)):  # Straps over the instep.
                k.band(foot, (t - 0.020, t + 0.020), DARK, 0.0010, 0.0032, (-105, 105), 18, 0)
                at, rot = foot.frame(t, 66, 0.0035)
                k.box(tuple(at), (0.014, 0.018, 0.005), BRASS, 0.0016, rot)
        with k.on("shin", s):
            fat = pick(w, 0.006, 0.009, 0.013)
            k.band(shin, (0.785, 1.04), HIDE, 0.001, fat, steps=30, bevel=0.0022)
            k.band(shin, (0.790, 0.826), DARK, fat, 0.0035, steps=30, bevel=0)
            k.line(shin, [(0.787, a) for a in range(-180, 181, 12)], 0.0022, COPPER, fat + 0.001, 5, n=0)
            for t in pick(w, (0.90,), (0.875, 0.95), (0.875, 0.95)):
                k.band(shin, (t - 0.016, t + 0.016), DARK, fat + 0.0005, 0.0032, steps=30, bevel=0)
                k.block(shin, t, 70, fat + 0.0035, (0.018, 0.020, 0.0045), BRASS, 0.0015)
        x, y, z = JOINTS["hand"]
        back = Ball((x * s + 0.008 * s, y + 0.010, z - 0.055), (0.0265, 0.0455, 0.0570), 2.6, s)
        with k.on("hand", s):
            k._skin(back, 0.06, 0.80, HIDE, 12, 20)
            if w == "light":
                for a in (72, 90, 108):
                    k.line(back, [(0.28, a), (0.62, a)], 0.0012, DARK, 0.0006, 6, n=4)
            else:
                panel(k, back, (0.24, 0.62), (54, 126), 0.001, pick(w, 0, 0.005, 0.008), edge=0.0014, across=8, along=6, dome=0.001)
            for i in range(4):
                k.box((x * s + 0.031 * s, y + 0.041 - i * 0.021, z - 0.091), (0.011, 0.0165, 0.015), HIDE, 0.0045)
        with k.on("forearm", s):
            fat = pick(w, 0.006, 0.009, 0.013)
            k.band(fore, (0.885, 0.985), HIDE, 0.004, fat, steps=26, bevel=0.0024)
            k.line(fore, [(0.887, a) for a in range(-180, 181, 12)], 0.0018, COPPER, fat + 0.0035, 5, n=0)
            k.band(fore, (0.985, 1.015), IVORY, 0.003, 0.004, steps=26, bevel=0)
            k.block(fore, 0.94, 78, fat + 0.0035, (0.016, 0.014, 0.004), BRASS, 0.0014)
    return k.export("armour")


def pack(w):
    """A travelling case: ivory sides, leather edges and straps, copper corners."""
    k = Worn(f"calloway_{w}_pack")
    wide, tall, deep = pick(w, (0.230, 0.350, 0.072), (0.292, 0.410, 0.108), (0.370, 0.480, 0.160))
    y, z = -0.158 - deep / 2, pick(w, 1.262, 1.240, 1.215)
    back = y - deep / 2
    with k.on("chest"):
        k.box((0, -0.150, 1.300), (0.150, 0.022, 0.190), DARK, 0.004)
        k.box((0, y, z), (wide, deep, tall), IVORY, pick(w, 0.020, 0.016, 0.012), segments=4)
        for x in (-1, 1):  # Leather binding on the long edges.
            k.box((x * (wide / 2 - 0.007), y, z), (0.0165, deep + 0.0030, tall + 0.0030), HIDE, 0.007, segments=3)
        lid = z + tall * 0.24
        k.box((0, y, lid), (wide + 0.0045, deep + 0.0045, 0.0045), COPPER, 0.0015)
        c = pick(w, 0.036, 0.042, 0.054)
        for sx in (-1, 1):
            for sz in (-1, 1):
                k.box((sx * (wide / 2 - c / 2 + 0.003), back + c * 0.45 - 0.0035, z + sz * (tall / 2 - c / 2 + 0.003)), (c, c * 0.9, c), COPPER, 0.0095, segments=4)
                k.lathe([(0, 0), (0, 0.0034), (0.0014, 0.0026), (0.0018, 0)], BRASS, (sx * (wide / 2 - c * 0.45), back - 0.0032, z + sz * (tall / 2 - c * 0.45)), (180, 0, 0), 12)
        # Two leather straps right round, buckled at the back.
        for x in pick(w, (-0.055, 0.055), (-0.072, 0.072), (-0.092, 0.092)):
            k.box((x, y, z), (pick(w, 0.020, 0.024, 0.030), deep + 0.0085, tall + 0.0085), HIDE, 0.0040)
            zz, h = lid - tall * 0.12, pick(w, 0.024, 0.028, 0.034)
            for dx, dz, sx, sz in ((0, h / 2, h * 1.3, 0.0036), (0, -h / 2, h * 1.3, 0.0036), (-h * 0.6, 0, 0.0036, h), (h * 0.6, 0, 0.0036, h), (0, h * 0.2, 0.0030, h * 0.7)):
                k.box((x + dx, back - 0.0060, zz + dz), (sx, 0.0042, sz), BRASS, 0.0010)
            k.box((x, back - 0.0055, zz - h * 1.15), (h, 0.0045, 0.0085), DARK, 0.0014)
        # Lock and maker's plate.
        k.box((0, back - 0.0030, lid - 0.004), (0.030, 0.0060, 0.034), BRASS, 0.0024)
        k.lathe([(0, 0), (0, 0.0040), (0.0012, 0.0040), (0.0012, 0)], DARK, (0, back - 0.0055, lid - 0.008), (180, 0, 0), 14)
        k.box((0, back - 0.0012, z - tall * 0.20), (0.072, 0.0030, 0.026), COPPER, 0.0012)
        k.text("Calloway & Finch", (0, back - 0.0029, z - tall * 0.20), 0.0078, "ink", rot=(90, 0, 0))
        # Rolled handle.
        top = z + tall / 2
        k.sweep([(-0.046, y, top - 0.002), (-0.040, y, top + 0.022), (0, y, top + 0.027), (0.040, y, top + 0.022), (0.046, y, top - 0.002)], 0.0068, HIDE, 10, radii=[0.8, 1, 1.15, 1, 0.8])
        for x in (-0.046, 0.046):
            k.box((x, y, top + 0.004), (0.018, 0.022, 0.009), COPPER, 0.0025)
        if w == "light":  # One slim air flask lying along the bottom.
            flask(k, (0, y, z - tall / 2 - 0.028), 0.024, wide * 0.80, "x")
        elif w == "medium":
            for s in (1, -1):
                flask(k, (s * (wide / 2 + 0.027), y + 0.006, z - 0.045), 0.026, 0.250, "z")
        else:
            for s in (1, -1):
                flask(k, (s * (wide / 2 + 0.033), y + 0.018, z - 0.055), 0.031, 0.320, "z")
            # Rolled travelling rug on the lid.
            k.lathe([(-0.150, 0), (-0.150, 0.036), (-0.144, 0.041), (0.144, 0.041), (0.150, 0.036), (0.150, 0)], "canvas_tan", (0, y - 0.010, top + 0.040), (0, 0, 90), 26)
            for i in range(3):
                for x in (-0.1505, 0.1505):
                    k.lathe_ring([(-0.0010, 0.008 + i * 0.010), (-0.0010, 0.011 + i * 0.010), (0.0010, 0.011 + i * 0.010), (0.0010, 0.008 + i * 0.010), (-0.0010, 0.008 + i * 0.010)],
                                 "leather_dark", (x, y - 0.010, top + 0.040), (0, 0, 90), 20)
            for x in (-0.092, 0.092):
                k.lathe_ring([(-0.013, 0.0405), (-0.013, 0.0445), (0.013, 0.0445), (0.013, 0.0405), (-0.013, 0.0405)], HIDE, (x, y - 0.010, top + 0.040), (0, 0, 90), 26)
    return k.export("armour")


def flask(k, at, r, long, axis):
    """Air bottle: ivory with copper ends and a leather band."""
    rot = (90, 0, 0) if axis == "z" else (0, 0, 90)
    h = long / 2
    k.lathe([(-h + r * 0.5, r), (h - r * 0.7, r)], IVORY, at, rot, 26)
    for sign, tip in ((-1, 0), (1, 1)):
        a = -h + r * 0.55 if sign < 0 else h - r * 0.75
        end = [(a, r + 0.0012), (a + sign * r * 0.25, r + 0.0012), (a + sign * r * 0.62, r * 0.72), (a + sign * r * 0.75, r * 0.36)]
        end += [(a + sign * r * 1.05, r * 0.34), (a + sign * r * 1.05, 0)] if tip else [(a + sign * r * 0.78, 0)]
        k.lathe([(a, 0)] + end, COPPER, at, rot, 26)
    for q in (-0.45, 0.35):
        k.lathe_ring([(h * q, r - 0.001), (h * q, r + 0.0028), (h * q + 0.018, r + 0.0028), (h * q + 0.018, r - 0.001), (h * q, r - 0.001)], HIDE, at, rot, 26)


def main(pieces):
    for w in WEIGHTS:
        for make in pieces:
            make(w)


if __name__ == "__main__":
    want = sys.argv[1:]
    main([f for f in (helmet, chest, arms, legs, boots, pack) if not want or f.__name__ in want])
