"""Dray & Sons armour: the plain suit everyone starts in. Pale rounded plates on flight grey, orange stripe, labels on everything."""
import math
import sys

from worn import JOINTS, TORSO_SKIN as BODY, Ball, Worn, limb

PALE, GREY, TRIM, DARK = "dray_white", "dray_grey", "dray_orange", "rubber"


def helmet(w):
    k = Worn(f"dray_{w}_helmet")
    grow = {"light": 1.0, "medium": 1.03, "heavy": 1.08}[w]
    shell = Ball((0, 0.004, 1.655), (0.138 * grow, 0.158 * grow, 0.150 * grow), 2.15)
    with k.on("chest"):
        k.seat(0.114, "rubber", "dark_steel")
        k.lathe([(1.492, 0.088), (1.492, 0.114), (1.500, 0.122), (1.524, 0.122), (1.530, 0.115), (1.530, 0.110), (1.522, 0.108)], "dark_steel", (0, -0.002, 0), (90, 0, 0), 44)
        k.gasket(1.530, 0.1085, seg=44)
        for i in range(8):
            q = math.tau * (i + 0.5) / 8
            k.box((math.sin(q) * 0.121, math.cos(q) * 0.121 - 0.002, 1.512), (0.020, 0.010, 0.014), "steel", 0.002, (0, 0, -math.degrees(q)))
    with k.on("head"):
        k._skin(shell, 0.004, 0.83, PALE, 40, 56, None)
        face = ((0.300, 0.690), (-78, 78))
        k.patch(shell, *face, DARK, -0.004, 0.010, 3.2, across=22, along=14)
        k.patch(shell, (0.330, 0.665), (-71, 71), "visor", 0.002, 0.006, 3.0, dome=0.006, across=26, along=18, bevel=0.001)
        k.rim(shell, *face, 0.0048, "dark_steel", 3.2, off=0.006, count=64)
        # The stripe, front to back over the top.
        for a, t0 in ((0, 0.292), (180, 0.70)):
            k.sweep([tuple(shell.at(t0 * i / 20 + 0.001, a, 0.0004)) for i in range(21)], 0.021, TRIM, 8, flat=0.07, n=0)
        for s in (1, -1):
            k.lathe([(0, 0.0), (0, 0.032), (0.014, 0.034), (0.022, 0.030), (0.022, 0.0)], GREY, (s * 0.130 * grow, -0.010, 1.640), (0, 0, -90 * s), 28)
            k.lathe([(0.018, 0.0), (0.018, 0.020), (0.026, 0.018), (0.026, 0.0)], TRIM if w != "light" else "steel", (s * 0.130 * grow, -0.010, 1.640), (0, 0, -90 * s), 24)
            k.tube(0.0, 0.050, 0.0125, GREY, (s * 0.128 * grow, 0.052, 1.712), sides=20)
            k.tube(0.048, 0.054, 0.0105, "lamp", (s * 0.128 * grow, 0.052, 1.712), sides=20)
        k.words(shell, 0.42, 128, 0.0004, "DRAY", 0.022, GREY)
        k.words(shell, 0.42, -128, 0.0004, "DRAY", 0.022, GREY)
        k.words(shell, 0.74, 180, 0.0004, "LIFT HERE", 0.008, "ink")
        if w != "light":  # chin guard
            k.patch(shell, (0.695, 0.815), (-62, 62), GREY, 0.0, 0.012, 5, across=18, along=6)
            for i in range(-3, 4):
                k.block(shell, 0.755, i * 9, 0.011, (0.006, 0.018, 0.003), DARK, 0.001)
        if w == "heavy":  # brow plate and rear plate
            k.patch(shell, (0.195, 0.292), (-66, 66), GREY, 0.0, 0.012, 6, across=20, along=5)
            k.patch(shell, (0.36, 0.70), (138, 222), GREY, 0.0, 0.012, 5, across=12, along=8)
    k.empty("lamp", (0, 0.120, 1.712), parent="head")
    return k.export("armour")


def chest(w):
    k = Worn(f"dray_{w}_chest")
    thick = {"light": 0.008, "medium": 0.013, "heavy": 0.017}[w]
    with k.on("chest"):
        k.patch(BODY, (1.150, 1.405), (-47, 47), PALE, 0.006, thick, 4.2, dome=0.006, across=20, along=16, taper=(0.86, 0.92), bevel=0.004, segments=3)
        top = 0.007 + thick
        k.block(BODY, 1.255, 0, top + 0.004, (0.074, 0.046, 0.016), DARK, 0.005)
        k.block(BODY, 1.258, 0, top + 0.0195, (0.052, 0.030, 0.0016), "screen", 0.0006)
        for i, wide in enumerate((0.034, 0.024, 0.030)):
            k.block(BODY, 1.2665 - i * 0.008, 0, top + 0.0209, (wide, 0.0026, 0.0004), "readout", 0, shift=((wide - 0.044) / 2, 0, 0))
        for a in (-26, 26):
            k.line(BODY, [(1.330, a), (1.275, a * 0.95), (1.250, a * 0.55)], 0.0058, DARK, top + 0.007, 10)
            k.bolt(BODY, 1.332, a, top + 0.004, 0.009, "steel", False)
        k.words(BODY, 1.372, 24, top + 0.0018, "DRAY & SONS", 0.0085, "ink")
        k.words(BODY, 1.372, -24, top + 0.0018, "137", 0.018, "ink")
        k.words(BODY, 1.192, 24, top + 0.0022, "AIR", 0.009, TRIM)
        k.words(BODY, 1.192, -24, top + 0.0022, "PATCH", 0.009, TRIM)
        for a in (-24, 24):
            k.line(BODY, [(1.204, a - 9), (1.204, a + 9)], 0.0014, TRIM, top + 0.0024, 6, n=0)
        # Harness straps over the shoulders and round the sides.
        for s in (1, -1):
            k.harness(s, 0.084, 1.350, 1.360, 0.034, 0.004, GREY)
        k.band(BODY, (1.205, 1.240), GREY, 0.003, 0.004, (44, 316))
        k.patch(BODY, (1.200, 1.420), (148, 212), GREY, 0.004, 0.007, 5, across=12, along=10)
        if w == "heavy":
            k.patch(BODY, (1.300, 1.418), (-40, 40), GREY, 0.007 + thick, 0.010, 5, across=16, along=8, taper=(1, 0.9))
            k.words(BODY, 1.372, 0, 0.0185 + thick, "FREIGHT", 0.016, "ink_pale")
            k.patch(BODY, (1.185, 1.385), (54, 92), PALE, 0.005, 0.007, 4, across=8, along=10)
            k.patch(BODY, (1.185, 1.385), (-92, -54), PALE, 0.005, 0.007, 4, across=8, along=10)
    with k.on("spine"):
        k.patch(BODY, (1.072, 1.140), (-34, 34), GREY, 0.005, 0.010, 4.5, across=14, along=6, taper=(0.86, 1.0))
        if w != "light":
            for s in (1, -1):
                k.patch(BODY, (1.075, 1.170), sorted((s * 42, s * 78)), PALE, 0.005, 0.010, 4.5, across=8, along=6)
    with k.on("hips"):
        k.band(BODY, (1.000, 1.034), DARK, 0.004, 0.005)
        k.block(BODY, 1.017, 0, 0.009, (0.050, 0.036, 0.009), "steel", 0.003)
        for a in (-38, 38):
            k.block(BODY, 0.988, a, 0.010, (0.046, 0.060, 0.022), GREY, 0.005)
            k.block(BODY, 1.006, a, 0.031, (0.048, 0.022, 0.003), PALE, 0.001)
        for a in (92, -92):
            k.block(BODY, 0.975, a, 0.010, (0.075, 0.105, 0.034), DARK, 0.007)
            k.block(BODY, 1.004, a, 0.043, (0.078, 0.040, 0.004), GREY, 0.0015)
            k.block(BODY, 0.986, a, 0.046, (0.016, 0.018, 0.003), "steel", 0.001)
    return k.export("armour")


def arms(w):
    k = Worn(f"dray_{w}_arms")
    thick = {"light": 0.006, "medium": 0.010, "heavy": 0.013}[w]
    for s in (1, -1):
        upper, fore = limb("upper_arm", s), limb("forearm", s)
        with k.on("shoulder", s):
            k.patch(upper, (-0.16, 0.42), (30, 150), PALE, 0.012, thick, 4.0, dome=0.006, across=14, along=12, taper=(0.72, 1.0), bevel=0.003, segments=3,
                    lift=lambda u, v: -0.020 * max(0, -v - 0.25) ** 1.5)
            k.line(upper, [(0.24, 42), (0.24, 138)], 0.0022, TRIM, 0.0135 + thick, 6)
            k.words(upper, 0.10, 90, 0.0185 + thick, "DS", 0.026, GREY)
        with k.on("upper_arm", s):
            k.band(upper, (0.30, 0.36), GREY, 0.003, 0.004, (150, 390))
            if w == "heavy":
                k.patch(upper, (0.46, 0.80), (38, 142), GREY, 0.008, 0.011, 4.5, across=12, along=8)
        with k.on("forearm", s):
            # Padding that meets the sleeve all round the guard.
            k.patch(fore, (0.245, 0.875), (24.5, 131.5), DARK, -0.003, 0.0115, 4.0, dome=0.0015, across=12, along=10, taper=(1.0, 0.86), bevel=0.003, segments=3)
            k.patch(fore, (0.26, 0.86), (28, 128), PALE, 0.006, thick, 4.0, dome=0.003, across=12, along=10, taper=(1.0, 0.86), bevel=0.003, segments=3)
            if s > 0:
                # A label that follows the curve. The left guard carries the slate there.
                k.patch(fore, (0.44, 0.68), (58, 98), GREY, 0.0078 + thick, 0.0028, 6.0, across=10, along=8, bevel=0.0008)
                k.words(fore, 0.56, 78, 0.0111 + thick, "DS", 0.020, PALE)
            if w != "light":
                k.patch(fore, (-0.05, 0.16), (110, 230), GREY, 0.010, 0.010, 2.6, dome=0.008, across=12, along=8)
            for t in (0.36, 0.76):
                k.band(fore, (t - 0.03, t + 0.03), GREY, 0.003, 0.003, (120, 395))
    return k.export("armour")


def legs(w):
    k = Worn(f"dray_{w}_legs")
    thick = {"light": 0.006, "medium": 0.011, "heavy": 0.014}[w]
    for s in (1, -1):
        thigh, shin = limb("thigh", s), limb("shin", s)
        with k.on("thigh", s):
            for i, (t0, t1) in enumerate(((0.22, 0.38), (0.385, 0.545), (0.55, 0.70))):
                k.patch(thigh, (t0, t1), (-30, 62), PALE, 0.006, thick, 7, dome=0.004, across=12, along=5, bevel=0.003, segments=3, taper=(1.0 - i * 0.05, 0.95 - i * 0.05))
            k.words(thigh, 0.30, 16, 0.0115 + thick, "LEFT" if s < 0 else "RIGHT", 0.011, GREY)
            for t in (0.29, 0.62):
                k.band(thigh, (t - 0.02, t + 0.02), GREY, 0.003, 0.003, (55, 335))
            if w == "heavy":
                k.patch(thigh, (0.20, 0.66), (72, 130), GREY, 0.006, 0.012, 5, across=8, along=10)
        with k.on("knee", s):
            k.knee_pad(s, (-0.10, 0.092), (-48, 48), 0.012)
            for i in range(3):
                k.patch(shin, (-0.10 + i * 0.066, -0.040 + i * 0.066), (-48, 48), GREY, 0.012, 0.012, 5, dome=0.008, across=12, along=4, bevel=0.003)
        with k.on("shin", s):
            k.patch(shin, (0.17, 0.72), (-46, 46), PALE, 0.006, thick, 5, dome=0.004, across=12, along=12, taper=(1.0, 0.86), bevel=0.003, segments=3)
            k.line(shin, [(0.22, 0), (0.68, 0)], 0.0016, GREY, 0.0105 + thick, 6, n=0)
            for t in (0.28, 0.62):
                k.band(shin, (t - 0.02, t + 0.02), GREY, 0.003, 0.003, (44, 316))
            if w != "light":
                k.patch(shin, (0.22, 0.66), (140, 220), GREY, 0.006, thick, 5, across=8, along=8)
    return k.export("armour")


def boots(w):
    k = Worn(f"dray_{w}_boots")
    for s in (1, -1):
        shin, fore = limb("shin", s), limb("forearm", s)
        with k.on("foot", s):
            k.boot(s, GREY, DARK, thick=0.014 if w == "light" else 0.020, tread=0.006, toe=DARK if w == "light" else "steel" if w == "heavy" else PALE, heel=DARK, fat=1.04)
        with k.on("shin", s):
            k.band(shin, (0.80, 1.00), GREY, 0.002, 0.007, steps=30, bevel=0.002)
            for t in (0.83, 0.93):
                k.band(shin, (t - 0.018, t + 0.018), DARK, 0.008, 0.004, steps=30)
                k.block(shin, t, 62, 0.012, (0.024, 0.018, 0.005), "steel", 0.0015)
        glove(k, s, GREY, PALE, w)
        with k.on("forearm", s):
            k.band(fore, (0.88, 1.00), GREY, 0.006, 0.007, steps=28, bevel=0.002)
            k.band(fore, (0.92, 0.95), TRIM, 0.0128, 0.0012, steps=28, bevel=0)
    return k.export("armour")


def glove(k, s, cloth, plate, w):
    """Back-of-hand plate and knuckles. Fingers belong to the body."""
    x, y, z = JOINTS["hand"]
    back = Ball((x * s + 0.008 * s, y + 0.010, z - 0.055), (0.027, 0.046, 0.058), 2.6, s)
    with k.on("hand", s):
        k.patch(back, (0.20, 0.66), (52, 128), plate, 0.000, 0.005, 5, across=10, along=8, bevel=0.0015)
        for i in range(4):
            k.box((x * s + 0.034 * s, y + 0.041 - i * 0.021, z - 0.092), (0.010, 0.017, 0.016), cloth, 0.004)


def pack(w):
    k = Worn(f"dray_{w}_pack")
    wide, tall, deep = {"light": (0.31, 0.40, 0.140), "medium": (0.36, 0.47, 0.175), "heavy": (0.40, 0.54, 0.215)}[w]
    y = -0.152 - deep / 2
    z = 1.478 - tall / 2
    with k.on("chest"):
        k.box((0, y, z), (wide, deep, tall), PALE, 0.022, segments=4)
        for zz in (z - tall * 0.28, z + tall * 0.24):
            k.box((0, y, zz), (wide + 0.004, deep + 0.004, 0.007), GREY, 0.002)
        k.box((0, y - deep / 2 - 0.004, z + 0.01), (wide * 0.52, 0.022, tall * 0.56), GREY, 0.008)
        for i in range(5):
            k.box((0, y - deep / 2 - 0.016, z + tall * 0.20 - i * 0.012), (wide * 0.30, 0.003, 0.005), DARK, 0.001)
        k.box((0, y - deep / 2 - 0.016, z - tall * 0.10), (wide * 0.40, 0.003, 0.010), TRIM, 0.001)
        k.box((0, y - deep / 2 - 0.016, z + tall * 0.245), (wide * 0.16, 0.003, 0.012), "readout", 0.001)
        k.text("DRAY & SONS", (0, y - deep / 2 - 0.0160, z - tall * 0.03), 0.012, "ink_pale", rot=(90, 0, 0))
        # Air bottles down both sides.
        for s in (1, -1):
            r = 0.026 if w == "light" else 0.032
            k.lathe([(z - tall * 0.42, 0), (z - tall * 0.42, r * 0.6), (z - tall * 0.38, r), (z + tall * 0.30, r), (z + tall * 0.36, r * 0.5), (z + tall * 0.40, r * 0.4), (z + tall * 0.40, 0)],
                    GREY, (s * (wide / 2 + r * 0.55), y - 0.005, 0), (90, 0, 0), 22)
            for zz in (z - tall * 0.24, z + tall * 0.18):
                k.lathe_ring([(zz, r), (zz, r + 0.003), (zz + 0.016, r + 0.003), (zz + 0.016, r), (zz, r)], DARK, (s * (wide / 2 + r * 0.55), y - 0.005, 0), (90, 0, 0), 22)
        # Carry handle.
        top = z + tall / 2
        k.sweep([(-0.055, y, top - 0.005), (-0.052, y, top + 0.022), (0.052, y, top + 0.022), (0.055, y, top - 0.005)], 0.0065, DARK, 10)
        # Back plate that meets the shared mount.
        k.box((0, -0.147, 1.310), (0.170, 0.020, 0.200), DARK, 0.004)
        if w == "heavy":
            k.lathe([(-wide * 0.46, 0), (-wide * 0.46, 0.040), (wide * 0.46, 0.040), (wide * 0.46, 0)], "canvas_grey", (0, y, z - tall / 2 - 0.040), (0, 0, 90), 24)
            for x in (-0.10, 0.10):
                k.box((x, y, z - tall / 2 - 0.040), (0.024, 0.086, 0.086), DARK, 0.018)
    return k.export("armour")


def main(pieces):
    for w in ("light", "medium", "heavy"):
        for make in pieces:
            make(w)


if __name__ == "__main__":
    want = sys.argv[1:]
    main([f for f in (helmet, chest, arms, legs, boots, pack) if not want or f.__name__ in want])
