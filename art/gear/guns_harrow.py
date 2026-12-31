"""Harrow guns: Breaker (pump shotgun), Tamper (pump launcher) and Torch 4 (gas cutter).

Plain milled steel, bolts a spanner fits, tube stocks, wood and cord. See GUNS.md for the layout.
"""
import math
import sys

from kit import Kit, arc, rounded, slot, smooth

CONDENSED = "BarlowCondensed-SemiBold.ttf"


# ---- shared shapes -------------------------------------------------------
def grip_outline(top, bottom, front, back, lean):
    """Pistol grip in the side view. lean is how far back the foot sits."""
    h = top - bottom
    return smooth([(back, top), (front, top), (front - lean * 0.30, top - h * 0.30), (front - lean * 0.62 + 0.002, top - h * 0.62),
                   (front - lean, bottom), (back - lean, bottom), (back - lean * 0.62 - 0.003, top - h * 0.62),
                   (back - lean * 0.22 + 0.002, top - h * 0.25)], 4, closed=True)


def clamp(k, y, r, at, mat="steel", width=0.012, ear=1):
    """Band round a tube with a bolted ear on one side."""
    k.lathe_ring([(y, r), (y, r + 0.0028), (y + width, r + 0.0028), (y + width, r), (y, r)], mat, at, sides=28)
    x, _, z = at
    k.box((x + ear * (r + 0.0065), y + width / 2, z), (0.010, width * 0.9, 0.011), mat, 0.0012)
    k.lathe([(-0.0075, 0), (-0.0075, 0.0036), (0.0075, 0.0036), (0.0075, 0)], "dark_steel",
            (x + ear * (r + 0.0072), y + width / 2, z), (90, 0, 0), 6)


def ribbed(y0, y1, r, ribs, depth, end=0.004):
    """Profile of a turned grip with round ribs."""
    prof = [(y0, r - 0.004), (y0 + end, r)]
    n = ribs * 6
    for i in range(n + 1):
        y = y0 + end + (y1 - y0 - 2 * end) * i / n
        prof.append((y, r - depth * (0.5 - 0.5 * math.cos(math.tau * ribs * i / n))))
    return prof + [(y1, r - 0.004)]


def hose(k, points, r, rings, mat="rubber"):
    """Corrugated hose along a curve."""
    path = smooth(points, 10)
    steps = rings * 4
    fine = []
    for i in range(steps + 1):
        f = i / steps * (len(path) - 1)
        a = min(int(f), len(path) - 2)
        t = f - a
        fine.append(tuple(p + (q - p) * t for p, q in zip(path[a], path[a + 1])))
    radii = [1.0 if i % 4 in (1, 2) else 0.80 for i in range(steps + 1)]
    return k.sweep(fine, r, mat, 10, n=0, radii=radii)


def gauge(k, at, r, side=1):
    """Round dial facing +X (side 1) or -X."""
    rot = (0, 0, -90 * side)
    k.lathe_ring([(0, r * 0.9), (0, r * 1.12), (0.007, r * 1.12), (0.009, r * 1.02), (0.009, r * 0.92), (0, r * 0.9)], "steel", at, rot, 32)
    k.tube(0, 0.004, r * 0.95, "ink_pale", at, rot=rot, sides=32, edge=0)
    x = at[0] + side * 0.0044
    for i in range(11):
        a = math.radians(225 - 27 * i)
        c, s = math.cos(a) * -side, math.sin(a)
        size = 0.20 if i % 5 == 0 else 0.12
        mid = r * (0.84 - size / 2)
        k.box((x, at[1] + mid * c * -1, at[2] + mid * s), (0.0006, r * 0.035, r * size), "ink", 0,
              rot=(-math.degrees(math.atan2(c * -1, s)), 0, 0))
    k.box((x + side * 0.0004, at[1] + r * 0.18, at[2] + r * 0.20), (0.0007, r * 0.055, r * 0.80), "warn_red", 0, rot=(-42, 0, 0))
    k.tube(0, 0.0062, r * 0.10, "ink", at, rot=rot, sides=12, edge=0.0004)


def bind(k, a, b, rx, ry, turns, r, mat):
    """Cord wound round a squarish grip, so its corners stay covered."""
    lean = (b[1] - a[1]) / (b[2] - a[2])
    steps = int(turns * 20)
    pts = []
    for i in range(steps + 1):
        t, w = i / steps, math.tau * turns * i / steps
        c, s = math.cos(w), math.sin(w)
        front = ry * math.copysign(abs(s) ** 0.62, s)
        pts.append((rx * math.copysign(abs(c) ** 0.62, c), a[1] + (b[1] - a[1]) * t + front, a[2] + (b[2] - a[2]) * t - front * lean))
    return k.sweep(pts, r, mat, 6, n=0)


def trigger(k, y, z, mat="steel", width=0.007):
    """Curved blade hung at (y, z)."""
    with k.node("trigger", (0, y, z)):
        k.plate(smooth([(y - 0.005, z + 0.006), (y + 0.006, z + 0.006), (y + 0.0035, z - 0.007), (y + 0.0075, z - 0.021),
                        (y + 0.0035, z - 0.0215), (y - 0.003, z - 0.008)], 4, closed=True), width, mat, 0.0010)


# ---- Breaker -------------------------------------------------------------
def breaker():
    k = Kit("harrow_breaker")
    bore, tube = 0.086, 0.050
    # Receiver: one milled block, long flats and cut corners, closed by two bolted side plates.
    shape = [(-0.052, 0.050), (-0.040, 0.034), (0.112, 0.034), (0.122, 0.026), (0.160, 0.026), (0.166, 0.032),
             (0.166, 0.100), (0.160, 0.106), (-0.012, 0.106), (-0.052, 0.088)]
    port = k.cut_box((0.018, 0.104, 0.0845), (0.026, 0.074, 0.025))
    load = k.cut_box((0, 0.118, 0.024), (0.021, 0.066, 0.034))
    k.plate(shape, 0.036, "milled", 0.0016, cuts=(port, load))
    for s in (1, -1):
        y1 = 0.056 if s > 0 else 0.152
        k.plate([(-0.040, 0.054), (-0.032, 0.044), (y1, 0.044), (y1, 0.096), (-0.010, 0.096), (-0.040, 0.083)], 0.0030, "milled",
                0.0008, x=s * 0.0188)
    k.screws([(-0.031, 0.054), (0.046, 0.053), (-0.010, 0.088), (0.046, 0.088)], 0.0202, r=0.0036, hexed=True)
    for y, z in ((0.144, 0.053), (0.144, 0.088), (0.096, 0.053), (0.096, 0.088)):
        k.screw((-0.0202, y, z), 0.0036, -1, hexed=True)
    k.screw((0.0178, 0.156, 0.052), 0.0032, 1)
    k.text("HARROW", (0.0204, 0.010, 0.076), 0.0125, "ink", 1, spacing=1.25)
    k.text("Breaker 0417", (0.0204, 0.010, 0.0645), 0.0070, "ink", 1, font=CONDENSED, spacing=1.05)
    k.text("HARROW", (-0.0204, 0.052, 0.072), 0.0165, "ink", -1, spacing=1.25)
    k.box((0, 0.118, 0.038), (0.019, 0.062, 0.003), "steel", 0.0008, rot=(3, 0, 0))   # shell lifter
    with k.node("bolt", (0, 0.10, 0.0845)):
        k.box((0.0065, 0.104, 0.0845), (0.016, 0.071, 0.0215), "steel", 0.0015)
        k.box((0.0150, 0.080, 0.0845), (0.002, 0.018, 0.008), "dark_steel", 0.0006)
        k.box((0.0155, 0.124, 0.0900), (0.003, 0.028, 0.005), "dark_steel", 0.0006)
    # Safety slab behind the port.
    k.box((-0.0200, 0.024, 0.050), (0.0040, 0.016, 0.006), "warn_red", 0.0010)
    # Trigger and flat strip guard with its own bolts.
    trigger(k, 0.045, 0.034, "steel")
    k.sweep([(0, 0.016, 0.0345), (0, 0.024, 0.012), (0, 0.044, 0.003), (0, 0.068, 0.007), (0, 0.080, 0.024), (0, 0.092, 0.0325)],
            0.0021, "dark_steel", 8, flat=2.8)

    # Magazine tube, end cap and carrier ring.
    k.tube(0.160, 0.556, 0.0128, "steel", (0, 0, tube), sides=28)
    k.lathe([(0.552, 0.0140), (0.556, 0.0155), (0.578, 0.0155), (0.582, 0.0135), (0.584, 0)], "dark_steel", (0, 0, tube), sides=28)
    for i in range(14):
        a = math.tau * i / 14
        k.box((0.0155 * math.cos(a), 0.567, tube + 0.0155 * math.sin(a)), (0.0022, 0.018, 0.0022), "dark_steel", 0.0005,
              rot=(0, -math.degrees(a), 0))
    k.lathe([(0.160, 0), (0.160, 0.0165), (0.174, 0.0165), (0.176, 0.0145), (0.176, 0)], "milled", (0, 0, tube), sides=28)
    # Yoke tying barrel and tube together at the front.
    k.plate(rounded(0.518, tube - 0.004, 0.540, bore + 0.004, 0.003), 0.012, "steel", 0.0012)
    clamp(k, 0.522, 0.0128, (0, 0, tube), "steel", 0.014, -1)
    k.sweep([(0, 0.545, 0.034), (0, 0.548, 0.026), (0, 0.560, 0.022), (0, 0.572, 0.026), (0, 0.574, 0.034)], 0.0016, "steel", 8)

    with k.node("pump", (0, 0.355, tube)):
        k.lathe(ribbed(0.275, 0.430, 0.0245, 11, 0.0034), "walnut", (0, 0, tube), sides=32)
        k.tube(0.264, 0.276, 0.0215, "steel", (0, 0, tube), sides=32)
        k.tube(0.429, 0.440, 0.0215, "steel", (0, 0, tube), sides=32)
        for s in (1, -1):
            k.box((s * 0.0145, 0.215, tube + 0.004), (0.0025, 0.112, 0.008), "steel", 0.0006)
    with k.node("std_barrel", (0, 0.166, bore)):
        k.tube(0.160, 0.618, 0.0118, "blued", (0, 0, bore), inner=0.0093, depth=0.07, sides=32, edge=0.0012)
        k.lathe([(0.1665, 0), (0.1665, 0.0165), (0.190, 0.0165), (0.196, 0.0128), (0.196, 0)], "steel", (0, 0, bore), sides=32)
        # Pierced heat guard over the top half.
        cuts = [k.cut_box((0, 0.36, bore - 0.0175), (0.05, 0.40, 0.040))]
        for i in range(12):
            y = 0.226 + i * 0.0225
            for a in (0, 52, -52):
                c = math.radians(90 + a)
                cuts.append(k._cutter(k.plate(slot(y - 0.0075, y + 0.0075, 0, 0.0062, 4), 0.012, "cut", 0,
                                              at=(0.0155 * math.cos(c), 0, bore + 0.0155 * math.sin(c)), rot=(0, 90 + a * -1, 0))))
        k.lathe_ring([(0.212, 0.0146), (0.212, 0.0160), (0.492, 0.0160), (0.492, 0.0146), (0.212, 0.0146)], "dark_steel", (0, 0, bore),
                     sides=36, cuts=cuts)
        for y in (0.214, 0.476):
            k.lathe_ring([(y, 0.0112), (y, 0.0168), (y + 0.011, 0.0168), (y + 0.011, 0.0112), (y, 0.0112)], "steel", (0, 0, bore), sides=30)
            k.box((0.0185, y + 0.0055, bore), (0.006, 0.010, 0.010), "steel", 0.0010)
            k.screw((0.0215, y + 0.0055, bore), 0.0030, 1, hexed=True)
    with k.node("std_muzzle", (0, 0.602, bore)):
        k.lathe_ring([(0.602, 0.0115), (0.602, 0.0145), (0.606, 0.0155), (0.626, 0.0155), (0.630, 0.0145), (0.630, 0.0094), (0.602, 0.0094),
                      (0.602, 0.0115)], "harrow_yellow", (0, 0, bore), sides=32)
        k.lathe_ring([(0.612, 0.0154), (0.612, 0.0160), (0.617, 0.0160), (0.617, 0.0154), (0.612, 0.0154)], "dark_steel", (0, 0, bore), sides=32)
    with k.node("std_sight", (0, 0.0, 0.1065)):
        for y in (0.020, 0.130):
            k.box((0, y, 0.1085), (0.010, 0.026, 0.005), "dark_steel", 0.0010)
        k.lathe_ring([(-0.002, 0.0034), (-0.002, 0.0062), (0.002, 0.0062), (0.002, 0.0034), (-0.002, 0.0034)], "dark_steel", (0, 0.016, 0.1165), sides=20)
        k.box((0, 0.134, 0.1140), (0.0024, 0.010, 0.009), "dark_steel", 0.0006)
        k.lathe([(-0.0012, 0), (-0.0012, 0.0016), (0.0012, 0.0016), (0.0012, 0)], "brass", (0, 0.1285, 0.1168), sides=12)

    # Grip, bound with cord over a steel core with a lanyard ring.
    k.box((0, -0.006, 0.030), (0.026, 0.046, 0.014), "milled", 0.0020)
    with k.node("std_handle", (0, 0, 0.024)):
        k.plate(grip_outline(0.028, -0.066, 0.016, -0.026, 0.026), 0.026, "leather_dark", 0.007, segments=3)
        bind(k, (0, -0.0055, 0.020), (0, -0.0275, -0.056), 0.0140, 0.0218, 14, 0.0031, "cord")
        k.box((0, -0.0315, -0.0665), (0.032, 0.049, 0.011), "brass", 0.0020, rot=(-13, 0, 0))
        k.lathe_ring([(-0.0018, 0.0065), (-0.0018, 0.0095), (0.0018, 0.0095), (0.0018, 0.0065), (-0.0018, 0.0065)], "steel", (0, -0.034, -0.0790), sides=20)

    # Tube stock with a loop of shells and a ribbed butt.
    k.box((0, -0.054, 0.070), (0.028, 0.012, 0.036), "steel", 0.0020)
    with k.node("std_stock", (0, -0.060, 0.070)):
        k.box((0, -0.0645, 0.070), (0.026, 0.010, 0.034), "dark_steel", 0.0020)
        k.sweep([(0, -0.062, 0.0790), (0, -0.312, 0.0700)], 0.0078, "dark_steel", 16, n=0)
        k.sweep([(0, -0.062, 0.0600), (0, -0.090, 0.0470), (0, -0.312, -0.0320)], 0.0078, "dark_steel", 16, n=4)
        k.sweep([(0, -0.225, 0.0720), (0, -0.225, 0.0010)], 0.0060, "steel", 12, n=0)
        for y, z in ((-0.0705, 0.0787), (-0.302, 0.0703), (-0.302, -0.0288)):
            tilt = 2 if z > 0.03 else 19.5
            k.lathe_ring([(-0.004, 0.0070), (-0.004, 0.0102), (0.004, 0.0102), (0.004, 0.0070), (-0.004, 0.0070)], "steel", (0, y, z), (tilt, 0, 0), 20)
        k.lathe([(-0.034, 0.0085), (-0.032, 0.0098), (0.032, 0.0098), (0.034, 0.0085)], "canvas_olive", (0, -0.140, 0.0762), (2, 0, 0), 20)
        k.box((0, -0.318, 0.020), (0.034, 0.012, 0.128), "milled", 0.0025)
        for i in range(12):
            k.box((0, -0.3265, -0.036 + i * 0.0102), (0.033, 0.0070, 0.0062), "rubber", 0.0014)
        k.box((0.0095, -0.266, 0.032), (0.0035, 0.066, 0.034), "steel", 0.0012)
        k.box((0.0045, -0.266, 0.032), (0.008, 0.030, 0.014), "steel", 0.001)
        for z in (0.0565, 0.012):
            k.box((0.0052, -0.262, z), (0.0050, 0.012, 0.030), "steel", 0.0010)
        for i, colour in enumerate(("warn_red", "dray_olive", "warn_red", "warn_red")):
            y = -0.290 + i * 0.0165
            k.lathe([(-0.027, 0), (-0.027, 0.0078), (-0.025, 0.0084), (-0.024, 0.0074), (-0.012, 0.0074), (-0.012, 0)], "brass", (0.0185, y, 0.032), (90, 0, 0), 16)
            k.lathe([(-0.012, 0), (-0.012, 0.0072), (0.024, 0.0072), (0.027, 0.0060), (0.027, 0)], colour, (0.0185, y, 0.032), (90, 0, 0), 16)
        for z in (0.039, 0.022):
            k.box((0.0262, -0.2655, z), (0.0012, 0.070, 0.0055), "leather", 0.0004)

    k.empty("mount_sight", (0, 0.075, 0.1062))
    k.empty("mount_muzzle", (0, 0.602, bore))
    k.empty("mount_barrel", (0, 0.166, bore))
    k.empty("mount_light", (0, 0.530, 0.044), (0, 180, 0))
    k.empty("mount_stock", (0, -0.060, bore))
    k.empty("mount_handle", (0, 0, 0))
    k.empty("muzzle", (0, 0.630, bore))
    k.empty("eject", (0.022, 0.104, 0.0845))
    k.empty("hand_right", (0, 0, 0))
    k.empty("hand_left", (0, 0.355, tube), parent="pump")
    k.empty("eye", (0, -0.170, 0.1165))
    return k.export("guns")


# ---- Tamper --------------------------------------------------------------
def tamper():
    k = Kit("harrow_tamper")
    bore, tube = 0.074, 0.136
    # Welded box receiver, ribbed outside like the ships. The shell tube rides above the barrel.
    shape = [(-0.062, 0.050), (-0.044, 0.030), (0.140, 0.030), (0.158, 0.044), (0.158, 0.164), (0.150, 0.172), (0.010, 0.172), (-0.062, 0.130)]
    port = k.cut_box((0.034, 0.088, bore + 0.002), (0.030, 0.100, 0.046))
    k.plate(shape, 0.062, "harrow_yellow", 0.0030, cuts=(port,), segments=3)
    for i in range(4):
        y = 0.018 + i * 0.036
        for s in (1, -1):
            k.box((s * 0.0325, y, 0.147), (0.0060, 0.0085, 0.038), "harrow_yellow", 0.0012)
            if s < 0:
                k.box((s * 0.0325, y, 0.066), (0.0060, 0.0085, 0.052), "harrow_yellow", 0.0012)
    k.plate([(-0.044, 0.056), (-0.036, 0.046), (0.004, 0.046), (0.004, 0.122), (-0.018, 0.122), (-0.044, 0.108)], 0.067, "harrow_grey", 0.0014)
    k.screws([(-0.034, 0.056), (-0.004, 0.056), (-0.004, 0.114), (-0.032, 0.102)], 0.0340, r=0.0042, hexed=True)
    k.text("HARROW", (0.0322, 0.074, 0.1130), 0.0130, "ink", 1, spacing=1.2)
    k.text("TAMPER 40", (-0.0322, 0.074, 0.1025), 0.0130, "ink", -1, spacing=1.15)
    k.text("STAND CLEAR BEHIND", (-0.0322, 0.074, 0.0365), 0.0070, "ink", -1, font=CONDENSED, spacing=1.05)
    k.box((0.0325, 0.144, 0.066), (0.0060, 0.0085, 0.052), "harrow_yellow", 0.0012)
    with k.node("bolt", (0, 0.088, bore)):
        k.box((0.0140, 0.088, bore + 0.002), (0.024, 0.098, 0.044), "steel", 0.0020)
        k.box((0.0268, 0.056, bore + 0.002), (0.0030, 0.024, 0.012), "dark_steel", 0.0008)
        k.box((0.0265, 0.112, bore + 0.012), (0.0040, 0.036, 0.007), "dark_steel", 0.0008)
    # Side gauge: how many shells are left.
    k.box((-0.0345, 0.074, 0.138), (0.0050, 0.052, 0.024), "dark_steel", 0.0014)
    for i in range(5):
        k.tube(0, 0.0012, 0.0033, "ink_pale" if i < 4 else "warn_red", (-0.0368, 0.054 + i * 0.010, 0.138), rot=(0, 0, 90), sides=12, edge=0.0003)
    trigger(k, 0.046, 0.030, "steel", 0.009)
    k.sweep([(0, 0.018, 0.031), (0, 0.024, 0.006), (0, 0.046, -0.005), (0, 0.074, 0.000), (0, 0.086, 0.018), (0, 0.092, 0.031)],
            0.0028, "dark_steel", 8, flat=2.6)

    # Barrel, with cooling collars at the back.
    k.tube(0.150, 0.560, 0.0245, "dark_steel", (0, 0, bore), inner=0.0205, depth=0.16, sides=36, edge=0.0016)
    k.lathe([(0.157, 0), (0.157, 0.0310), (0.176, 0.0310), (0.181, 0.0260), (0.181, 0)], "harrow_grey", (0, 0, bore), sides=36)
    k.lathe_ring([(0.546, 0.0244), (0.546, 0.0285), (0.549, 0.0300), (0.576, 0.0300), (0.580, 0.0285), (0.580, 0.0206), (0.546, 0.0206),
                  (0.546, 0.0244)], "harrow_yellow", (0, 0, bore), sides=36)
    for i in range(8):
        a = math.tau * (i + 0.5) / 8
        k.box((0.0300 * math.cos(a), 0.563, bore + 0.0300 * math.sin(a)), (0.0030, 0.020, 0.0060), "dark_steel", 0.0008, rot=(0, -math.degrees(a), 0))
    # Shell tube over it.
    k.tube(0.150, 0.520, 0.0245, "harrow_grey", (0, 0, tube), sides=36, edge=0.0016)
    k.lathe([(0.156, 0), (0.156, 0.0280), (0.170, 0.0280), (0.174, 0.0255), (0.174, 0)], "harrow_grey", (0, 0, tube), sides=36)
    k.lathe([(0.512, 0.0245), (0.514, 0.0275), (0.540, 0.0275), (0.545, 0.0235), (0.545, 0.0100), (0.553, 0.0085), (0.555, 0)], "dark_steel", (0, 0, tube), sides=36)
    for i in range(18):
        a = math.tau * i / 18
        k.box((0.0274 * math.cos(a), 0.527, tube + 0.0274 * math.sin(a)), (0.0024, 0.022, 0.0032), "dark_steel", 0.0006, rot=(0, -math.degrees(a), 0))
    # Two bolted straps hold the pair together.
    for y in (0.196, 0.488):
        for z in (bore, tube):
            k.lathe_ring([(y, 0.0243), (y, 0.0272), (y + 0.018, 0.0272), (y + 0.018, 0.0243), (y, 0.0243)], "steel", (0, 0, z), sides=36)
        for s in (1, -1):
            k.box((s * 0.0200, y + 0.009, (bore + tube) / 2), (0.0080, 0.018, 0.024), "steel", 0.0014)
            k.screw((s * 0.0240, y + 0.009, (bore + tube) / 2), 0.0040, s, hexed=True)
    k.box((0, 0.350, tube + 0.0252), (0.013, 0.250, 0.0050), "harrow_yellow", 0.0012)
    for i in range(9):
        k.box((0, 0.240 + i * 0.0275, tube + 0.0285), (0.014, 0.010, 0.0040), "harrow_yellow", 0.0010)
    with k.node("pump", (0, 0.375, bore)):
        k.lathe(ribbed(0.318, 0.448, 0.0350, 9, 0.0042, 0.005), "walnut", (0, 0, bore), sides=36,
                cuts=(k.cut_box((0, 0.383, bore + 0.050), (0.09, 0.16, 0.038)),))
        for y in (0.306, 0.447):
            k.lathe_ring([(y, 0.0250), (y, 0.0305), (y + 0.013, 0.0305), (y + 0.013, 0.0250), (y, 0.0250)], "steel", (0, 0, bore), sides=36)
        for s in (1, -1):
            k.box((s * 0.0268, 0.240, bore - 0.013), (0.0030, 0.140, 0.011), "steel", 0.0008)
    with k.node("std_sight", (0, 0.060, 0.173)):
        k.box((0, 0.060, 0.1755), (0.020, 0.070, 0.007), "dark_steel", 0.0014)
        k.sweep([(-0.011, 0.032, 0.178), (-0.011, 0.032, 0.206), (0.011, 0.032, 0.206), (0.011, 0.032, 0.178)], 0.0020, "steel", 8, n=0)
        for i, z in enumerate((0.186, 0.193, 0.200)):
            k.box((0, 0.032, z), (0.021, 0.0010, 0.0014), "steel", 0)
        k.box((0, 0.088, 0.186), (0.0026, 0.012, 0.016), "dark_steel", 0.0007)
        k.lathe([(-0.0012, 0), (-0.0012, 0.0018), (0.0012, 0.0018), (0.0012, 0)], "brass", (0, 0.0815, 0.1925), sides=12)

    k.box((0, -0.006, 0.028), (0.032, 0.050, 0.014), "harrow_grey", 0.0020)
    with k.node("std_handle", (0, 0, 0.022)):
        k.plate(grip_outline(0.026, -0.070, 0.018, -0.028, 0.026), 0.030, "leather_dark", 0.008, segments=3)
        bind(k, (0, -0.0065, 0.018), (0, -0.0280, -0.060), 0.0160, 0.0235, 14, 0.0032, "cord")
        k.box((0, -0.0325, -0.0705), (0.036, 0.053, 0.011), "steel", 0.0020, rot=(-13, 0, 0))

    k.box((0, -0.064, 0.090), (0.046, 0.012, 0.062), "steel", 0.0025)
    with k.node("std_stock", (0, -0.070, bore)):
        # Sprung strut: the shoulder plate slides on the inner rod and squeezes the coil.
        k.box((0, -0.0745, 0.090), (0.042, 0.011, 0.058), "dark_steel", 0.0025)
        k.tube(-0.175, -0.074, 0.0165, "harrow_grey", (0, 0, 0.096), sides=30)
        k.tube(-0.292, -0.170, 0.0100, "steel", (0, 0, 0.096), sides=20)
        turns = [(0.0145 * math.cos(t * math.tau / 12), -0.176 - t * 0.00098, 0.096 + 0.0145 * math.sin(t * math.tau / 12)) for t in range(101)]
        k.sweep(turns, 0.0023, "dark_steel", 6, n=0)
        k.sweep([(0, -0.076, 0.071), (0, -0.110, 0.050), (0, -0.288, 0.000)], 0.0070, "dark_steel", 14, n=5)
        k.box((0, -0.284, 0.050), (0.042, 0.013, 0.150), "harrow_grey", 0.0030)
        k.box((0, -0.2935, 0.050), (0.045, 0.012, 0.156), "leather", 0.0050, segments=3)
        for z in (0.012, 0.050, 0.088):
            k.box((0, -0.2992, z), (0.040, 0.0014, 0.0022), "leather_dark", 0)
        k.box((0, -0.125, 0.1160), (0.026, 0.088, 0.011), "leather", 0.0040, segments=3)
        for y in (-0.150, -0.100):
            k.lathe_ring([(y, 0.0163), (y, 0.0182), (y + 0.008, 0.0182), (y + 0.008, 0.0163), (y, 0.0163)], "steel", (0, 0, 0.096), sides=30)

    k.empty("mount_sight", (0, 0.060, 0.1722))
    k.empty("mount_light", (0, 0.563, bore - 0.0315), (0, 180, 0))
    k.empty("mount_stock", (0, -0.070, bore))
    k.empty("mount_handle", (0, 0, 0))
    k.empty("muzzle", (0, 0.580, bore))
    k.empty("eject", (0.036, 0.088, bore))
    k.empty("hand_right", (0, 0, 0))
    k.empty("hand_left", (0, 0.383, bore), parent="pump")
    k.empty("eye", (0, -0.150, 0.193))
    return k.export("guns")


# ---- Torch 4 -------------------------------------------------------------
def torch():
    k = Kit("harrow_torch")
    # Yellow cast box. Everything a gloved hand needs is on the outside.
    box = arc(0.088, 0.050, 0.028, 180, 90, 5) + arc(0.402, 0.050, 0.028, 90, 0, 5) + arc(0.402, -0.056, 0.026, 0, -90, 5) + arc(0.088, -0.056, 0.026, -90, -180, 5)
    k.plate(box, 0.126, "harrow_yellow", 0.014, segments=4)
    for s in (1, -1):
        k.plate(rounded(0.076, -0.064, 0.414, 0.060, 0.010), 0.0030, "harrow_grey", 0.0010, x=s * 0.0635,
                holes=[rounded(0.092, -0.040, 0.238, 0.046, 0.006), rounded(0.258, -0.040, 0.398, 0.046, 0.006)])
        for y, z in ((0.084, 0.052), (0.248, 0.053), (0.406, 0.052), (0.084, -0.056), (0.248, -0.050), (0.406, -0.056)):
            k.screw((s * 0.0650, y, z), 0.0046, s)
    k.text("HARROW", (0.0652, 0.166, 0.0532), 0.0115, "ink", 1, spacing=1.2)
    k.text("TORCH 4", (-0.0652, 0.166, 0.0532), 0.0115, "ink", -1, spacing=1.2)
    k.text("HOT END", (0.0652, 0.328, 0.0532), 0.0090, "ink", 1, font=CONDENSED, spacing=1.05)
    k.text("KEEP HANDS BEHIND BOX", (-0.0652, 0.328, 0.0532), 0.0085, "ink", -1, font=CONDENSED, spacing=1.05)
    gauge(k, (0.0628, 0.136, 0.006), 0.031)
    # Gas valve wheel and spark setting.
    k.tube(0, 0.008, 0.010, "brass", (0.0625, 0.205, -0.004), rot=(0, 0, -90), sides=20)
    k.lathe_ring([(0.008, 0.0110), (0.008, 0.0150), (0.013, 0.0150), (0.013, 0.0110), (0.008, 0.0110)], "warn_red", (0.0625, 0.205, -0.004), (0, 0, -90), 24)
    for a in (0, 60, 120):
        k.box((0.0730, 0.205, -0.004), (0.0035, 0.024, 0.0036), "warn_red", 0.0007, rot=(a, 0, 0))
    k.box((0.0635, 0.302, 0.024), (0.0050, 0.050, 0.022), "dark_steel", 0.0016)
    k.box((0.0662, 0.302, 0.024), (0.0010, 0.040, 0.013), "screen", 0.0003)
    k.box((0.0668, 0.296, 0.024), (0.0006, 0.022, 0.0030), "readout", 0)
    for y, r, m in ((0.350, 0.0085, "brass"), (0.376, 0.0060, "dark_steel")):
        k.lathe([(0, 0), (0, r), (0.009, r * 0.92), (0.011, r * 0.75), (0.011, 0)], m, (0.0625, y, 0.024), (0, 0, -90), 18)
    for s in (1, -1):
        for i in range(4):
            y0, y1 = (0.272, 0.384)
            k.box((s * 0.0640, (y0 + y1) / 2, -0.004 - i * 0.0088), (0.0036, y1 - y0, 0.0042), "dark_steel", 0.0011)
    for i in range(5):   # left side: ribs over the regulator cover
        k.box((-0.0645, 0.112 + i * 0.026, 0.003), (0.0050, 0.009, 0.070), "harrow_yellow", 0.0015)
    k.lathe([(0, 0), (0, 0.016), (0.008, 0.016), (0.010, 0.013), (0.010, 0)], "steel", (-0.0625, 0.328, 0.024), (0, 0, 90), 6)

    # Carrying bar on top, for the other hand.
    k.sweep([(0, 0.128, 0.070), (0, 0.128, 0.128), (0, 0.142, 0.143), (0, 0.302, 0.143), (0, 0.316, 0.128), (0, 0.316, 0.070)], 0.0092, "steel", 18, n=0)
    k.lathe(ribbed(0.152, 0.292, 0.0148, 16, 0.0020), "rubber", (0, 0, 0.143), sides=24)
    for y in (0.128, 0.316):
        k.lathe([(0, 0), (0, 0.0165), (0.006, 0.0165), (0.009, 0.0125), (0.009, 0)], "dark_steel", (0, y, 0.076), (90, 0, 0), 24)

    # D-shaped rear handle with the trigger inside it.
    for z in (0.060, -0.060):
        k.box((0, 0.064, z * 0.72), (0.034, 0.014, 0.026), "dark_steel", 0.0025)
    with k.node("std_handle", (0, 0, 0)):
        k.plate([(0.059, 0.060), (-0.030, 0.060), (-0.055, 0.036), (-0.055, -0.040), (-0.030, -0.066), (0.059, -0.066)], 0.032, "rubber", 0.007,
                segments=3, holes=[rounded(-0.016, -0.036, 0.052, 0.034, 0.012)])
        for i in range(8):
            k.box((0, -0.0555, -0.030 + i * 0.0080), (0.031, 0.0035, 0.0040), "rubber", 0.0010)
    with k.node("trigger", (0, 0.000, 0.012)):
        k.box((0, -0.006, 0.000), (0.013, 0.026, 0.036), "brass", 0.0025, rot=(6, 0, 0))

    # Ribbed cooler, nose and burner.
    k.lathe([(0.424, 0), (0.424, 0.0560), (0.432, 0.0620), (0.448, 0.0620), (0.456, 0.0540), (0.456, 0)], "steel", (0, 0, 0), sides=40)
    fins = [(0.452, 0.040)]
    for i in range(14):
        y = 0.460 + i * 0.0134
        fins += [(y, 0.040), (y + 0.0012, 0.0560), (y + 0.0050, 0.0560), (y + 0.0062, 0.040)]
    k.lathe(fins + [(0.652, 0.040)], "dark_steel", sides=40)
    k.lathe([(0.640, 0), (0.640, 0.0480), (0.648, 0.0520), (0.690, 0.0500), (0.800, 0.0385), (0.804, 0.0335), (0.838, 0.0320), (0.844, 0.0285),
             (0.898, 0.0240), (0.902, 0)], "dark_steel", sides=36)
    k.lathe_ring([(0.888, 0.0060), (0.888, 0.0205), (0.905, 0.0205), (0.909, 0.0165), (0.934, 0.0125), (0.936, 0.0105), (0.936, 0.0060), (0.888, 0.0060)], "heat_tint", sides=28)
    k.tube(0.890, 0.926, 0.0058, "copper", sides=16, inner=0.0025, depth=0.01)
    # Cage keeps the hot end off everything else.
    def ring(y, r, thick):
        k.lathe_ring([(y - thick, r - 0.004), (y - thick, r + 0.0035), (y + thick, r + 0.0035), (y + thick, r - 0.004), (y - thick, r - 0.004)], "harrow_yellow", sides=40)
    ring(0.690, 0.076, 0.0055)
    ring(0.952, 0.046, 0.0085)
    for i in range(4):
        a = math.radians(45 + 90 * i)
        c, s = math.cos(a), math.sin(a)
        k.sweep([(c * r, y, s * r) for y, r in ((0.440, 0.0660), (0.690, 0.0760), (0.945, 0.0465))], 0.0050, "harrow_yellow", 12, n=0)
        k.box((c * 0.0625, 0.440, s * 0.0625), (0.018, 0.015, 0.018), "steel", 0.0020, rot=(0, -math.degrees(a), 0))

    # Tank, held by two straps. It drops straight down once the straps are open.
    tz = -0.134
    with k.node("mag", (0, 0.245, -0.090)):
        prof = [(0.062, 0)] + [(0.062 + 0.042 * (1 - math.cos(math.radians(a))), 0.046 * math.sin(math.radians(a))) for a in range(15, 91, 15)]
        prof += [(0.386 + 0.042 * math.sin(math.radians(a)), 0.046 * math.cos(math.radians(a))) for a in range(0, 76, 15)] + [(0.428, 0)]
        k.lathe(prof, "harrow_grey", (0, 0, tz), sides=36)
        k.text("CUTTING GAS", (0.0464, 0.250, tz + 0.002), 0.0130, "ink", 1, spacing=1.1)
        k.text("CUTTING GAS", (-0.0464, 0.250, tz + 0.002), 0.0130, "ink", -1, spacing=1.1)
        k.lathe_ring([(0.352, 0.0455), (0.352, 0.0464), (0.368, 0.0464), (0.368, 0.0455), (0.352, 0.0455)], "warn_red", (0, 0, tz), sides=36)
        k.lathe([(0.420, 0), (0.420, 0.0130), (0.444, 0.0130), (0.448, 0.0100), (0.456, 0.0100), (0.456, 0)], "brass", (0, 0, tz), sides=6)
        k.lathe([(0, 0.0035), (0.014, 0.0035), (0.014, 0.0080), (0.021, 0.0080), (0.021, 0)], "steel", (0, 0.436, tz + 0.010), (90, 0, 0), 14)
    for y in (0.134, 0.330):
        k.lathe_ring([(y, 0.0462), (y, 0.0486), (y + 0.022, 0.0486), (y + 0.022, 0.0462), (y, 0.0462)], "leather_dark", (0, 0, tz), sides=36)
        k.box((0, y + 0.011, -0.086), (0.062, 0.022, 0.014), "dark_steel", 0.0025)
        k.box((0.0492, y + 0.011, tz + 0.012), (0.0050, 0.026, 0.018), "steel", 0.0014)
    # Hose from the tank valve to the burner.
    hose(k, [(0, 0.450, tz), (0.010, 0.486, tz - 0.002), (0.030, 0.520, tz + 0.020), (0.044, 0.512, tz + 0.058), (0.054, 0.474, tz + 0.084), (0.052, 0.446, tz + 0.104)], 0.0090, 26)
    k.lathe([(-0.008, 0), (-0.008, 0.0115), (0.008, 0.0115), (0.008, 0)], "brass", (0.0525, 0.449, tz + 0.100), (60, 0, 0), 6)
    k.sweep([(0.066, 0.214, -0.010), (0.076, 0.240, -0.034), (0.077, 0.310, -0.056), (0.074, 0.380, -0.052), (0.066, 0.425, -0.030), (0.057, 0.436, -0.020)], 0.0034, "brass", 10)

    k.empty("mount_light", (0, 0.396, 0.078))
    k.empty("mount_handle", (0, 0, 0))
    k.empty("mount_magazine", (0, 0.245, -0.090))
    k.empty("muzzle", (0, 0.962, 0))
    k.empty("eject", (0.066, 0.328, -0.018))
    k.empty("hand_right", (0, 0, 0))
    k.empty("hand_left", (0, 0.222, 0.143))
    k.empty("eye", (0, -0.300, 0.200))
    return k.export("guns")


if __name__ == "__main__":
    for make in (breaker, tamper, torch):
        if len(sys.argv) < 2 or make.__name__ in sys.argv[1:]:
            make()
