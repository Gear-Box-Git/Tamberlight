"""Harrow armour: mine wear. Thick dented yellow steel with bolts a spanner can turn, leather, canvas, a caged window
and hoses on the outside. Light is the Surface shift set, medium the Day shift, heavy the Deep shift."""
import math
import sys

from worn import JOINTS, TORSO_SKIN as BODY, Ball, Can, Worn, _euler, limb  # first: loads Blender

from mathutils import Vector

YELLOW, STEEL, DARK = "harrow_yellow", "steel", "dark_steel"
LEATHER, CANVAS, RUBBER, GREY = "leather_dark", "canvas_tan", "rubber", "harrow_grey"
UP = (90, 0, 0)  # turns a lathe's axis from forward to up


def dents(seed, deep=0.0016):
    """Shallow knocks in a plate, for patch(lift=...)."""
    def f(u, v):
        return deep * (math.sin(3.1 * u + 2.3 * v + seed) * math.sin(2.7 * v - 1.9 * u + seed * 1.7) - 0.3 * math.sin(6.3 * u * v + seed))
    return f


def edge_bolts(k, skin, t, a, off, angles, shape=5.0, taper=(1.0, 1.0), r=0.0062, inset=0.88, mat=STEEL, hexed=True):
    """Bolts just inside the edge of the matching patch. angles go round it from its right side."""
    for q in angles:
        q = math.radians(q)
        x, y = math.cos(q), math.sin(q)
        n = inset / (abs(x) ** shape + abs(y) ** shape) ** (1 / shape)
        u, v = x * n, y * n
        width = taper[0] + (taper[1] - taper[0]) * (v + 1) / 2
        k.bolt(skin, (t[0] + t[1]) / 2 + (t[1] - t[0]) / 2 * v, (a[0] + a[1]) / 2 + (a[1] - a[0]) / 2 * u * width, off, r, mat, hexed)


def sheet(k, skin, t, a, off, thick, seed, shape=5.0, dome=0.004, taper=(1.0, 1.0), mat=YELLOW, bolts=(), lip=0.0032, across=16, along=12, r=0.0062):
    """Pressed steel sheet with a rolled edge, dents and bolts."""
    k.patch(skin, t, a, mat, off, thick, shape, dome, across, along, taper, bevel=0.002, lift=dents(seed))
    if lip:
        k.rim(skin, t, a, lip, mat, shape, taper, off + thick * 0.8, 72 if across > 18 else 40, 6, 0.985)
    edge_bolts(k, skin, t, a, off + thick, bolts, shape, taper, r)


def upright(k, profile, mat, at=(0, 0, 0), sides=40):
    return k.lathe(profile, mat, at, UP, sides)


def valve(k, at, rot, r=0.018):
    """Red hand wheel. rot turns +Y to where it faces."""
    m = _euler(rot)
    p = Vector(at)
    k.lathe([(0, 0), (0, r * 0.45), (0.010, r * 0.40), (0.014, r * 0.22), (0.020, r * 0.22), (0.022, 0)], "brass", at, rot, 16)
    ring = [tuple(p + m @ Vector((math.cos(math.tau * i / 28) * r * 0.88, 0.016, math.sin(math.tau * i / 28) * r * 0.88))) for i in range(28)]
    k.sweep(ring, r * 0.17, "warn_red", 8, closed=True, n=0)
    for i in range(5):
        q = math.tau * i / 5
        k.sweep([tuple(p + m @ Vector((0, 0.017, 0))), tuple(p + m @ Vector((math.cos(q) * r * 0.86, 0.016, math.sin(q) * r * 0.86)))], r * 0.10, "warn_red", 6, n=0)


def buckle(k, skin, t, a, off, wide=0.026, tall=0.024):
    for dx, dy, w, h in ((-0.5, 0, 0.004, 1), (0.5, 0, 0.004, 1), (0, 0.5, 1, 0.004), (0, -0.5, 1, 0.004), (0.05, 0, 0.9, 0.003)):
        k.block(skin, t, a, off, (wide * w if w == 1 or w == 0.9 else w, tall * h if h == 1 else h, 0.004), "brass" if skin is BODY else STEEL, 0, shift=(dx * wide, dy * tall, 0))


# ---- helmets -------------------------------------------------------------
def collar(k, high, bolts=12):
    with k.on("chest"):
        k.seat(0.128, "canvas_tan", STEEL, 3, middle=-0.004)
        upright(k, [(1.489, 0.086), (1.489, 0.128), (1.496, 0.133), (1.504, 0.133), (1.508, 0.126), (1.508, 0.086)], RUBBER, (0, -0.004, 0), 44)
        upright(k, [(1.507, 0.086), (1.507, 0.134), (1.511, 0.138), (1.516, 0.138), (1.520, 0.130), (1.524, 0.130), (high - 0.004, 0.136), (high, 0.132), (high, 0.127), (high - 0.008, 0.125)], STEEL, (0, -0.004, 0), 48)
        k.gasket(high, 0.1255, -0.004)
        for i in range(bolts):
            q = math.tau * (i + 0.5) / bolts
            k.lathe([(0, 0), (0, 0.0045), (0.003, 0.0040), (0.004, 0)], STEEL, (math.sin(q) * 0.132, math.cos(q) * 0.132 - 0.004, 1.499), (0, 0, -math.degrees(q)), 8)


def port(k, side, x, y, z, r=0.022):
    """Air port with a brass union and a screwed plug."""
    turn = (0, 0, -90 * side)
    k.lathe([(-0.012, 0), (-0.012, r * 1.45), (-0.002, r * 1.45), (0.001, r * 1.2), (0.001, 0)], DARK, (side * x, y, z), turn, 24)
    k.lathe([(0, 0), (0, r), (0.010, r), (0.010, 0)], "brass", (side * x, y, z), turn, 6)
    k.lathe([(0.009, 0), (0.009, r * 0.78), (0.018, r * 0.74), (0.020, r * 0.62), (0.020, 0)], STEEL, (side * x, y, z), turn, 18)


def lamp(k, at, r, long, rot=(0, 0, 0), mat=YELLOW):
    k.lathe([(-long, 0), (-long, r * 0.55), (-long * 0.6, r * 0.9), (-0.006, r), (0.004, r * 1.1), (0.010, r * 1.1), (0.010, r * 0.92), (0.004, r * 0.88), (0.004, 0)], mat, at, rot, 26)
    k.lathe([(0.003, 0), (0.003, r * 0.87), (0.007, r * 0.6), (0.008, 0)], "lamp", at, rot, 22)


def cage(k, skin, t, bars, rungs, off, r, foot):
    """Bars bent over a window. foot: how far past the window the bars are fixed."""
    for b in bars:
        k.sweep([tuple(skin.at(z, b, h)) for z, h in ((t[0] - foot, 0.0), (t[0] - foot * 0.8, off * 0.8), (t[0] + 0.01, off), ((t[0] + t[1]) / 2, off + 0.003),
                                                      (t[1] - 0.01, off), (t[1] + foot * 0.8, off * 0.8), (t[1] + foot, 0.0))], r, STEEL, 8, n=2)
        for z in (t[0] - foot, t[1] + foot):
            k.bolt(skin, z, b, 0.0, r * 1.5, STEEL)
    for z in rungs:
        side = max(bars) + 9
        k.sweep([tuple(skin.at(z, -side + 2 * side * i / 16, off + 0.001 - (0.6 * off if i in (0, 16) else 0))) for i in range(17)], r, STEEL, 8, n=0)


def helmet(w):
    k = Worn(f"harrow_{w}_helmet")
    collar(k, 1.532 if w != "light" else 1.526, 12 if w != "light" else 8)
    {"light": lamp_cap, "medium": caged, "heavy": lantern}[w](k)
    return k.export("armour")


def lamp_cap(k):
    """Round miner's cap with a brim over a plain bucket and an oval window."""
    can = Can([(1.522, 0.108, 0.112, 0.112, 0.0), (1.545, 0.118, 0.126, 0.124, 0.0), (1.600, 0.124, 0.138, 0.134, 0.0), (1.690, 0.126, 0.140, 0.140, 0.0), (1.705, 0.124, 0.138, 0.138, 0.0)], 2.5)
    cap = Ball((0, -0.004, 1.690), (0.136, 0.154, 0.118), 2.2)
    with k.on("head"):
        k._skin(can, 1.522, 1.702, GREY, 14, 48)
        k._skin(cap, 0.004, 0.50, YELLOW, 16, 48)
        # Brim, longer at the front.
        z, pts = 1.690, []
        for i in range(48):
            q = math.tau * i / 48
            reach = 0.012 + 0.026 * max(0, math.cos(q)) ** 2
            pts.append((math.sin(q) * (0.136 + reach * 0.9), math.cos(q) * (0.154 + reach) - 0.004, z - 0.006 * max(0, math.cos(q)) ** 2))
        k.sweep(pts, 0.0042, YELLOW, 8, closed=True, n=0)
        inner = [(math.sin(math.tau * i / 48) * 0.140, math.cos(math.tau * i / 48) * 0.160 - 0.004, z + 0.001) for i in range(48)]
        flat_ring(k, inner, pts, 0.005, YELLOW)
        # Three pressed ribs along the cap.
        for x in (-24, 0, 24):
            k.sweep([tuple(cap.at(0.02 + 0.42 * abs(i) / 8, x if i > 0 else 180 - x, 0.001)) for i in range(-8, 9)], 0.006, YELLOW, 8, flat=0.6, n=0)
        t, a = (1.555, 1.668), (-52, 52)
        k.patch(can, t, a, DARK, -0.002, 0.007, 3.4, across=18, along=10)
        k.patch(can, (1.563, 1.660), (-46, 46), "visor_gold", 0.003, 0.004, 3.2, dome=0.004, across=20, along=12, bevel=0.0008)
        k.rim(can, t, a, 0.0052, STEEL, 3.4, off=0.007, count=52)
        cage(k, can, (1.560, 1.655), (0,), (), 0.022, 0.0036, 0.010)
        # Lamp on a bracket at the front of the cap, with its lead running over the back.
        k.box((0, 0.140, 1.752), (0.034, 0.030, 0.040), DARK, 0.004)
        lamp(k, (0, 0.176, 1.752), 0.030, 0.034)
        k.sweep([(0.012, 0.142, 1.772), tuple(cap.at(0.10, 10, 0.006)), tuple(cap.at(0.10, 168, 0.006)), tuple(cap.at(0.34, 176, 0.006)), tuple(can.at(1.62, 178, 0.004))], 0.0036, RUBBER, 8)
        for s in (1, -1):
            port(k, s, 0.124, -0.010, 1.615, 0.018)
        k.words(cap, 0.36, 90, 0.0012, "HARROW", 0.020, "ink")
        k.words(cap, 0.36, -90, 0.0012, "HARROW", 0.020, "ink")
    k.empty("lamp", (0, 0.190, 1.752), parent="head")


def flat_ring(k, inner, outer, thick, mat):
    import bmesh
    bm = bmesh.new()
    n = len(inner)
    rows = [[bm.verts.new((x, y, z + h)) for x, y, z in pts] for pts, h in ((inner, 0), (outer, 0), (outer, thick), (inner, thick))]
    for p, q in zip(rows, rows[1:] + rows[:1]):
        for i in range(n):
            j = (i + 1) % n
            bm.faces.new((p[i], p[j], q[j], q[i]))
    return k._add(bm, mat, 0.001)


def caged(k):
    """Low square box with a wide window behind bars and a lamp on one side."""
    can = Can([(1.530, 0.118, 0.122, 0.122, 0), (1.545, 0.132, 0.140, 0.136, 0), (1.560, 0.136, 0.146, 0.142, 0), (1.745, 0.136, 0.146, 0.146, 0),
               (1.768, 0.130, 0.139, 0.139, 0), (1.778, 0.112, 0.120, 0.120, 0)], 4.2)
    with k.on("head"):
        k._skin(can, 1.530, 1.778, YELLOW, 22, 64, lambda t, a: 0.0009 * math.sin(math.radians(4 * a) + 31 * t))
        t, a = (1.590, 1.712), (-55, 55)
        k.patch(can, t, a, DARK, -0.003, 0.010, 6, across=26, along=8)
        k.patch(can, (1.600, 1.702), (-51, 51), "visor_gold", 0.004, 0.005, 6, across=28, along=8, bevel=0.0008)
        k.rim(can, t, a, 0.0062, STEEL, 6, off=0.009, count=60)
        cage(k, can, t, (-42, -21, 0, 21, 42), (1.651,), 0.026, 0.0042, 0.014)
        # Stiffening straps over the roof.
        for x in (-0.062, 0.062):
            k.box((x, 0, 1.779), (0.022, 0.212, 0.008), DARK, 0.002)
            for y in (-0.088, 0, 0.088):
                k.lathe([(0, 0), (0, 0.006), (0.005, 0.005), (0.005, 0)], STEEL, (x, y, 1.783), UP, 6)
        k.band(can, (1.540, 1.556), STEEL, 0.000, 0.004, steps=56)
        for s in (1, -1):
            port(k, s, 0.136, -0.020, 1.615, 0.020)
            k.block(can, 1.700, s * 108, 0.0, (0.050, 0.044, 0.004), DARK, 0.002)
            for i in range(4):
                k.block(can, 1.714 - i * 0.009, s * 108, 0.003, (0.036, 0.004, 0.003), RUBBER, 0.001)
        k.box((0.146, 0.062, 1.722), (0.024, 0.036, 0.030), DARK, 0.004)
        lamp(k, (0.158, 0.098, 1.722), 0.025, 0.044, mat=GREY)
        k.words(can, 1.665, 180, 0.0012, "HARROW", 0.026, "ink")
        k.block(can, 1.610, 180, 0.0, (0.090, 0.034, 0.003), STEEL, 0.001)
    k.empty("lamp", (0.158, 0.110, 1.722), parent="head")


def lantern(k):
    """The tall one: a square drum with rounded corners, a deep window, a heavy cage and a carrying ring."""
    can = Can([(1.530, 0.126, 0.130, 0.130, 0), (1.542, 0.140, 0.150, 0.146, 0), (1.556, 0.144, 0.155, 0.152, 0), (1.846, 0.144, 0.155, 0.155, 0),
               (1.866, 0.137, 0.147, 0.147, 0), (1.876, 0.118, 0.126, 0.126, 0)], 3.6)
    knocks = lambda t, a: 0.0013 * math.sin(math.radians(4 * a) + 23 * t) * math.sin(math.radians(3 * a) - 37 * t)
    with k.on("head"):
        k._skin(can, 1.530, 1.876, YELLOW, 24, 60, knocks)
        # Base flanges and lid.
        for z, h, off, mat in ((1.540, 0.012, 0.003, STEEL), (1.558, 0.006, 0.002, STEEL), (1.836, 0.014, 0.001, YELLOW)):
            k.band(can, (z, z + h), mat, 0.0, off + 0.003, steps=52)
        k.box((0, -0.004, 1.877), (0.170, 0.180, 0.008), YELLOW, 0.003)
        for x, y in ((-0.072, 0.074), (0.072, 0.074), (-0.072, -0.082), (0.072, -0.082)):
            k.lathe([(0, 0), (0, 0.007), (0.006, 0.006), (0.006, 0)], STEEL, (x, y, 1.880), UP, 6)
        # Carrying ring, folded back.
        for s in (1, -1):
            k.box((s * 0.046, -0.006, 1.886), (0.014, 0.022, 0.018), DARK, 0.003)
        k.sweep([(-0.046, -0.006, 1.890), (-0.044, -0.046, 1.898), (0, -0.066, 1.901), (0.044, -0.046, 1.898), (0.046, -0.006, 1.890)], 0.0052, STEEL, 10)
        # Window and its heavy frame.
        t, a = (1.592, 1.822), (-47, 47)
        k.patch(can, t, a, DARK, -0.003, 0.012, 7, across=26, along=14)
        k.patch(can, (1.604, 1.810), (-42, 42), "visor_gold", 0.004, 0.007, 7, across=28, along=14, bevel=0.0008)
        k.rim(can, t, a, 0.0088, STEEL, 7, off=0.011, count=64, sides=10)
        cage(k, can, t, (-34, -11.5, 11.5, 34), (1.722,), 0.030, 0.0050, 0.016)
        k.sweep(k.outline(can, (1.580, 1.834), (-51, 51), 7, off=0.017, count=60), 0.0044, DARK, 8, closed=True, n=0)
        for s in (1, -1):
            port(k, s, 0.145, -0.012, 1.690, 0.021)
            for z in (1.600, 1.780):
                k.bolt(can, z, s * 118, 0.0, 0.0065)
                k.bolt(can, z, s * 152, 0.0, 0.0065)
        k.box((0.150, 0.040, 1.775), (0.020, 0.030, 0.026), DARK, 0.004)
        lamp(k, (0.162, 0.082, 1.775), 0.024, 0.044, mat=GREY)
        # Seam and maker's plate at the back.
        k.block(can, 1.700, 180, 0.0, (0.012, 0.255, 0.004), YELLOW, 0.0015)
        for i in range(6):
            k.bolt(can, 1.590 + i * 0.044, 180, 0.004, 0.0042, STEEL, False)
        k.words(can, 1.735, 128, 0.0014, "HARROW", 0.024, "ink")
        k.words(can, 1.735, -128, 0.0014, "HARROW", 0.024, "ink")
    k.empty("lamp", (0.162, 0.094, 1.775), parent="head")


# ---- chest ---------------------------------------------------------------
def braces(k, x, width, low=1.375, back=1.345):
    """Leather shoulder straps with buckles."""
    for s in (1, -1):
        k.harness(s, x - 0.008, low, back, width, 0.005, LEATHER)


def instruments(k, t, top, dials, wide):
    """Black steel panel with gauges and the red air valve."""
    at, rot = BODY.frame(t, 0, top)
    k.block(BODY, t, 0, top - 0.004, (wide, 0.052, 0.020), DARK, 0.003)
    xs = {1: (-0.020,), 2: (-0.036, 0.004)}[dials]
    for i, x in enumerate(xs):
        k.dial(BODY, t, 0, top + 0.016, 0.0215 if i == 0 else 0.018, (38, -62)[i], (x, 0))
    valve(k, (at.x - wide / 2 + 0.019, at.y + 0.014, at.z), (0, 0, 0), 0.0155)
    for x in (-1, 1):
        for y in (-1, 1):
            k.block(BODY, t, 0, top + 0.015, (0.005, 0.005, 0.002), STEEL, 0.001, shift=(x * (wide / 2 - 0.005), y * 0.021, 0))


def belt(k, w):
    with k.on("hips"):
        t = (0.996, 1.036)
        k.band(BODY, t, LEATHER, 0.004, 0.006, steps=48)
        for a in (0,):
            buckle(k, BODY, 1.016, a, 0.010, 0.056, 0.048)
        k.block(BODY, 1.016, 13, 0.010, (0.014, 0.046, 0.004), LEATHER, 0.0015)
        spots = {"light": (62,), "medium": (48, -62), "heavy": (40, -40, 88, -88)}[w]
        for a in spots:
            size = (0.058, 0.066, 0.030) if abs(a) < 80 else (0.070, 0.078, 0.036)
            k.block(BODY, 0.984, a, 0.008, size, LEATHER, 0.007)
            k.block(BODY, 1.000, a, 0.008 + size[2] - 0.003, (size[0] + 0.004, size[1] * 0.52, 0.005), LEATHER, 0.002)
            k.block(BODY, 0.984, a, 0.012 + size[2] - 0.003, (0.009, 0.009, 0.004), "brass", 0.0015)
        if w != "heavy":  # ring of keys and a rag loop
            k.sweep([tuple(BODY.at(0.985 + 0.018 * math.cos(math.tau * i / 16), -95 + 7 * math.sin(math.tau * i / 16), 0.013)) for i in range(16)], 0.0026, STEEL, 6, closed=True, n=0)


def back(k, t, a, seed):
    k.patch(BODY, t, a, YELLOW, 0.003, 0.008, 6, across=12, along=8, bevel=0.002, lift=dents(seed, 0.001))
    for s in (1, -1):
        for z in (t[0] + 0.018, t[1] - 0.018):
            k.bolt(BODY, z, 180 + s * (a[1] - a[0]) * 0.40, 0.011, 0.0055, tall=0.5)


def chest(w):
    k = Worn(f"harrow_{w}_chest")
    with k.on("chest"):
        if w == "light":
            t, a, taper = (1.165, 1.372), (-46, 46), (1.0, 0.70)
            sheet(k, BODY, t, a, 0.005, 0.007, 1.0, 5, 0.004, taper, bolts=(38, 142, 218, 322), along=14)
            braces(k, 0.092, 0.032, 1.350)
            at, rot = BODY.frame(1.300, 0, 0.016)
            k.dial(BODY, 1.285, 0, 0.016, 0.024, 38, (-0.022, 0))
            valve(k, (-0.030, at.y + 0.001, 1.285), (0, 0, 0), 0.016)
            k.words(BODY, 1.205, 0, 0.0185, "HARROW", 0.018, "ink")
            k.band(BODY, (1.185, 1.215), LEATHER, 0.002, 0.004, (46, 314), 30, bevel=0)
            for s in (1, -1):
                buckle(k, BODY, 1.200, s * 62, 0.006, 0.030, 0.036)
        elif w == "medium":
            t, a, taper = (1.150, 1.392), (-54, 54), (0.92, 0.90)
            sheet(k, BODY, t, a, 0.006, 0.009, 2.0, 7, 0.006, taper, bolts=(35, 90, 145, 180, 215, 270, 325, 0))
            for z in (1.186, 1.222, 1.352):  # rolled ribs
                k.line(BODY, [(z, -38 + 9.5 * i) for i in range(9)], 0.0070, YELLOW, 0.0185, 8, n=3)
            instruments(k, 1.288, 0.022, 1, 0.092)
            braces(k, 0.100, 0.036, 1.372)
            back(k, (1.200, 1.390), (150, 210), 2.5)
            k.band(BODY, (1.178, 1.212), LEATHER, 0.002, 0.004, (56, 304), 30, bevel=0)
            for s in (1, -1):
                buckle(k, BODY, 1.195, s * 66, 0.006, 0.030, 0.042)
        else:
            t, a, taper = (1.118, 1.402), (-62, 62), (0.72, 0.93)
            sheet(k, BODY, t, a, 0.008, 0.011, 3.0, 5, 0.012, taper, bolts=(22, 50, 76, 104, 130, 158, 200, 232, 254, 286, 308, 340), along=16, across=20, lip=0.0048, r=0.0075)
            instruments(k, 1.292, 0.030, 2, 0.128)
            # Plate over the lower half, with a crimped wire where the two meet.
            k.sweep([tuple(BODY.at(1.212 + 0.0018 * (i % 2), -44 + 88 * i / 44, 0.029)) for i in range(45)], 0.0030, STEEL, 6, n=0)
            k.block(BODY, 1.166, -13, 0.026, (0.056, 0.030, 0.003), GREY, 0.001, turn=-4)
            k.words(BODY, 1.166, -13, 0.0294, "HARROW", 0.0105, "ink", turn=-4)
            k.block(BODY, 1.166, 14, 0.026, (0.046, 0.028, 0.002), "paper", 0.0005, turn=3)
            k.words(BODY, 1.166, 14, 0.0284, "PIT 6", 0.0115, "ink", turn=3)
            braces(k, 0.104, 0.042, 1.375)
            back(k, (1.165, 1.400), (144, 216), 3.5)
            for s in (1, -1):  # side plates
                side = sorted((s * 68, s * 122))
                sheet(k, BODY, (1.120, 1.222), side, 0.005, 0.008, 4 + s, 6, 0.003, bolts=(40, 140, 220, 320), across=10, along=8, mat=DARK, lip=0)
    with k.on("spine"):
        if w == "medium":
            sheet(k, BODY, (1.056, 1.132), (-40, 40), 0.004, 0.008, 6.0, 6, 0.003, bolts=(20, 160, 200, 340), along=5, mat=GREY)
        if w == "heavy":  # two overlapping belly lames
            for i, z in enumerate((1.044, 1.078)):
                sheet(k, BODY, (z, z + 0.046), (-52, 52), 0.004 + i * 0.004, 0.006, 7.0 + i, 9, 0.002, bolts=(8, 172), along=4, across=20, mat=DARK if i else GREY, lip=0.0025)
    belt(k, w)
    return k.export("armour")


# ---- arms ----------------------------------------------------------------
def stripe(k, skin, t, a=(-180, 180), off=0.003):
    """Reflective band with stitching."""
    k.band(skin, t, "reflective", off, 0.0022, a, 34, bevel=0)
    for z in (t[0] + 0.012, t[1] - 0.012):
        span = a[1] - a[0]
        for i in range(0, 26, 2):
            k.line(skin, [(z, a[0] + span * i / 26), (z, a[0] + span * (i + 0.8) / 26)], 0.0007, "ink", off + 0.0024, 4, n=0)


def dome(k, s, grow, depth, seed):
    """Pressed shoulder dome with a rolled lip. depth is the share of the ball it covers."""
    x, y, z = JOINTS["upper_arm"]
    ball = Ball(((x + 0.030) * s, y, z + 0.021), (0.114 * grow, 0.114 * grow, 0.100 * grow), 2.0, s, 38)
    k._skin(ball, 0.004, depth, YELLOW, 16, 40, lambda t, a: 0.0018 * math.sin(math.radians(3 * a) + seed) * math.sin(9 * t + seed), close=True)
    k.sweep([tuple(ball.at(depth, a, -0.001)) for a in range(0, 360, 9)], 0.0058, YELLOW, 8, closed=True, n=0)
    return ball


def arms(w):
    k = Worn(f"harrow_{w}_arms")
    for s in (1, -1):
        upper, fore = limb("upper_arm", s), limb("forearm", s)
        with k.on("shoulder", s):
            if w == "light":  # a small cap with a canvas short sleeve
                k.patch(upper, (-0.09, 0.21), (38, 142), YELLOW, 0.012, 0.007, 3.4, 0.006, 14, 10, (0.72, 1.0), 0.002,
                        lambda u, v: dents(s + 1)(u, v) - 0.020 * max(0, -v - 0.25) ** 1.5)
                for a in (50, 130):
                    k.bolt(upper, 0.17, a, 0.021, 0.006)
                with k.on("upper_arm", s):
                    k.band(upper, (0.36, 0.44), CANVAS, 0.002, 0.008, (4, 176), steps=30, bevel=0.003)
                    stripe(k, upper, (0.27, 0.35), (4, 176))
            elif w == "medium":  # flat boards that jut past the arm
                x, y, z = JOINTS["upper_arm"]
                for i, (dz, wide, deep, tilt) in enumerate(((0.068, 0.122, 0.190, 16), (0.036, 0.104, 0.172, 40))):
                    k.box((s * (x + 0.024 + i * 0.044), y, z + dz + 0.030 - i * 0.012), (wide, deep, 0.012), YELLOW if i == 0 else GREY, 0.004, (0, s * tilt, 0), segments=3)
                    for yy in (-0.066, 0.066):
                        q = math.radians(tilt)
                        k.lathe([(0, 0), (0, 0.0068), (0.005, 0.005), (0.005, 0)], STEEL, (s * (x + 0.024 + i * 0.044 + 0.030 * math.cos(q)), y + yy, z + dz + 0.030 - i * 0.012 - 0.030 * math.sin(q) + 0.006), (90, s * tilt, 0), 6)
                k.box((s * (x + 0.024), y, z + 0.084), (0.070, 0.130, 0.018), LEATHER, 0.008, (0, s * 14, 0))
                with k.on("upper_arm", s):
                    sheet(k, upper, (0.10, 0.36), (34, 146), 0.008, 0.007, s + 4, 6, 0.003, bolts=(30, 150), mat=DARK, across=12, along=7, lip=0)
                    stripe(k, upper, (0.42, 0.52), (-14, 194))
            else:
                ball = dome(k, s, 1.0, 0.42, s + 2.0)
                for a in (62, 118):
                    k.bolt(ball, 0.365, a, 0.0, 0.0085)
                k.words(ball, 0.20, 90, 0.0022, "6", 0.050, "ink")
        with k.on("upper_arm", s):
            if w == "heavy":
                sheet(k, upper, (0.18, 0.40), (12, 168), 0.018, 0.007, s + 5, 9, 0.002, bolts=(), mat=STEEL, across=18, along=6, lip=0.003)
                sheet(k, upper, (0.35, 0.52), (20, 160), 0.012, 0.006, s + 6, 9, 0.002, bolts=(), mat=STEEL, across=18, along=5, lip=0.003)
                for a in (38, 142):
                    k.bolt(upper, 0.335, a, 0.025, 0.0075)
                stripe(k, upper, (0.55, 0.68), (-14, 194), off=0.005)
        with k.on("forearm", s):
            if w != "light":
                big = w == "heavy"
                k.patch(fore, (-0.10, 0.16) if big else (-0.06, 0.12), (112, 236), DARK, 0.010, 0.008, 2.6, 0.016 if big else 0.008, 14, 10, bevel=0.002)
                k.band(fore, (0.17, 0.23), LEATHER, 0.003, 0.004, steps=28, bevel=0)
                t = (0.26, 0.84) if big else (0.36, 0.82)
                sheet(k, fore, t, (22, 142) if big else (40, 124), 0.007, 0.008 if big else 0.006, s + 8, 6, 0.004, (1.0, 0.86), bolts=(50, 130, 230, 310), across=12, along=10, mat=YELLOW)
                if big:
                    for z in (0.44, 0.62):
                        k.line(fore, [(z, 34 + 12 * i) for i in range(9)], 0.0055, YELLOW, 0.018, 8, n=2)
            else:
                stripe(k, fore, (0.62, 0.72))
                k.patch(fore, (-0.06, 0.14), (118, 236), LEATHER, 0.007, 0.006, 3, 0.004, 12, 8)
            for z in ((0.36, 0.74) if w == "heavy" else (0.78,)):
                k.band(fore, (z - 0.035, z + 0.035), LEATHER, 0.003, 0.0035, steps=28, bevel=0)
                buckle(k, fore, z, -30, 0.0065, 0.020, 0.024)
    return k.export("armour")


# ---- legs ----------------------------------------------------------------
def knee(k, shin, size, mat, seed):
    """Forged knee cup in a leather cradle."""
    t, a = (-0.115 * size, 0.115 * size), (-52 * size ** 0.5, 52 * size ** 0.5)
    k.patch(shin, (t[0] * 1.02, t[1] * 1.25), (a[0] * 1.12, a[1] * 1.12), LEATHER, 0.004, 0.006, 4, 0.0, 14, 8)
    k.patch(shin, t, a, mat, 0.010, 0.007, 3.4, 0.022 * size, 18, 12, bevel=0.002, lift=dents(seed, 0.0012))
    for s in (1, -1):
        k.bolt(shin, 0.0, a[1] * 0.90 * s, 0.018, 0.006, tall=0.9)


def pads(k, thigh, t, a, seed):
    """Riveted leather thigh pad."""
    k.patch(thigh, t, a, LEATHER, 0.004, 0.007, 6, 0.003, 14, 12, (1.0, 0.86), bevel=0.003)
    edge_bolts(k, thigh, t, a, 0.011, range(8, 368, 30), 6, (1.0, 0.86), 0.0036, 0.92, "brass")


def legs(w):
    k = Worn(f"harrow_{w}_legs")
    for s in (1, -1):
        thigh, shin = limb("thigh", s), limb("shin", s)
        with k.on("thigh", s):
            if w == "light":
                pads(k, thigh, (0.42, 0.80), (-34, 58), s)
            else:
                pads(k, thigh, (0.185, 0.76), (-40, 66), s)
            if w == "heavy":
                sheet(k, thigh, (0.19, 0.50), (74, 142), 0.007, 0.009, s + 1, 6, 0.004, bolts=(45, 135, 225, 315), across=10, along=9)
                sheet(k, thigh, (0.47, 0.70), (76, 138), 0.004, 0.008, s + 2, 6, 0.003, bolts=(225, 315), across=10, along=7, mat=STEEL)
            for z in ((0.66,) if w == "light" else (0.34, 0.66)):
                k.band(thigh, (z - 0.022, z + 0.022), LEATHER, 0.0035 if w != "heavy" else 0.002, 0.004, (62, 322), 28, bevel=0)
                buckle(k, thigh, z, 178, 0.0075, 0.026, 0.026)
        with k.on("knee", s):
            size = {"light": 0.86, "medium": 0.94, "heavy": 1.04}[w]
            k.knee_pad(s, (-0.115 * size, 0.140 * size), (-54 * size ** 0.5, 54 * size ** 0.5), 0.003, LEATHER)
            knee(k, shin, size, DARK, s + 3)
        with k.on("shin", s):
            if w == "light":
                stripe(k, shin, (0.42, 0.52))
            else:
                big = w == "heavy"
                t, a = ((0.18, 0.735), (-58, 58)) if big else ((0.185, 0.72), (-40, 40))
                shape, taper = (5, (1.0, 0.88)) if big else (14, (1.0, 1.0))
                sheet(k, shin, t, a, 0.006, 0.009, s + 4, shape, 0.008 if big else 0.002, taper, bolts=(48, 132, 228, 312), across=14, along=12)
                if big:
                    k.line(shin, [(0.25, 0), (0.67, 0)], 0.0070, YELLOW, 0.022, 8, n=0)
                    k.patch(shin, (0.22, 0.68), (128, 232), DARK, 0.005, 0.007, 5, 0.003, 12, 8)
                else:  # three upright slats
                    for x in (-22, 0, 22):
                        k.line(shin, [(0.23, x), (0.68, x)], 0.0060, GREY, 0.017, 8, n=0)
                for z in (0.28, 0.62):
                    k.band(shin, (z - 0.024, z + 0.024), LEATHER, 0.002, 0.003, (a[1] - 4, 360 + a[0] + 4), 28, bevel=0)
                    if not big:
                        buckle(k, shin, z, 112, 0.005, 0.022, 0.024)
                stripe(k, shin, (0.42, 0.50), (a[1], 360 + a[0]))
    return k.export("armour")


# ---- boots and gloves ----------------------------------------------------
def boots(w):
    k = Worn(f"harrow_{w}_boots")
    for s in (1, -1):
        shin, fore = limb("shin", s), limb("forearm", s)
        with k.on("foot", s):
            sole = {"light": 0.013, "medium": 0.019, "heavy": 0.025}[w]
            foot = k.boot(s, LEATHER, RUBBER, thick=sole, tread=0.007, toe=DARK if w != "light" else LEATHER, heel=DARK if w == "heavy" else None, fat=1.05 if w != "heavy" else 1.10)
            if w == "heavy":  # instep guard in three plates
                for i in range(3):
                    k.patch(foot, (0.44 + i * 0.085, 0.545 + i * 0.085), (-66, 66), YELLOW, 0.004 + 0.002 * i, 0.006, 7, 0.002, 14, 4)
                x, y, _ = JOINTS["foot"]
                k.box((x * s, 0.216, 0.036), (0.062, 0.012, 0.030), DARK, 0.004)
            elif w == "medium":
                k.patch(foot, (0.46, 0.66), (-50, 50), GREY, 0.004, 0.006, 5, 0.003, 12, 6)
            for i in range(3 if w != "heavy" else 1):  # laces
                z = 0.36 + i * 0.05
                k.line(foot, [(z, -34), (z + 0.012, 0), (z, 34)], 0.0024, "cord", 0.003, 6)
        with k.on("shin", s):
            top = {"light": 0.86, "medium": 0.80, "heavy": 0.78}[w]
            k.band(shin, (top, 1.03), LEATHER, 0.002, 0.008, steps=20, bevel=0.003)
            k.band(shin, (top - 0.0, top + 0.030), CANVAS, 0.004, 0.012, steps=20, bevel=0.005)
            for z in ((0.93,) if w == "light" else (0.875, 0.95)):
                k.band(shin, (z - 0.016, z + 0.016), DARK if w == "heavy" else LEATHER, 0.009, 0.004, steps=28, bevel=0)
                buckle(k, shin, z, 76, 0.013, 0.022, 0.018)
        with k.on("hand", s):
            x, y, z = JOINTS["hand"]
            hand = Ball((x * s + 0.008 * s, y + 0.010, z - 0.055), (0.027, 0.046, 0.058), 2.6, s)
            k.patch(hand, (0.16, 0.70), (46, 134), LEATHER, 0.0, 0.006, 5, 0.0, 10, 8)
            if w != "light":
                k.patch(hand, (0.24, 0.60), (58, 122), YELLOW if w == "heavy" else GREY, 0.006, 0.005, 5, 0.002, 10, 6, lift=dents(s, 0.0008))
            for i in range(4):
                k.box((x * s + 0.034 * s, y + 0.041 - i * 0.021, z - 0.092), (0.012, 0.018, 0.018), DARK if w == "heavy" else LEATHER, 0.004)
        with k.on("forearm", s):  # padded canvas cuff, rolled at both ends
            fat = 0.010 if w == "light" else 0.013
            k.band(fore, (0.885, 1.02), LEATHER, 0.004, fat, steps=18, bevel=0.005)
            k.band(fore, (0.890, 0.925), CANVAS, 0.006, fat + 0.002, steps=18, bevel=0.005)
            k.band(fore, (0.955, 0.985), LEATHER, 0.006 + fat, 0.003, steps=24, bevel=0)
    return k.export("armour")


# ---- packs ---------------------------------------------------------------
def bottle(k, x, y, low, high, r, mat=GREY, bands=2):
    upright(k, [(low, 0), (low, r * 0.55), (low + r * 0.45, r * 0.95), (low + r * 0.7, r), (high - r * 1.1, r), (high - r * 0.5, r * 0.80), (high - r * 0.1, r * 0.36), (high, r * 0.32), (high, 0)], mat, (x, y, 0), 28)
    for i in range(bands):
        z = low + (high - low) * (0.22 + 0.46 * i / max(1, bands - 1))
        k.lathe_ring([(z, r - 0.001), (z, r + 0.004), (z + 0.020, r + 0.004), (z + 0.020, r - 0.001), (z, r - 0.001)], DARK, (x, y, 0), UP, 28)
    k.lathe([(high - 0.004, 0), (high - 0.004, r * 0.42), (high + 0.016, r * 0.42), (high + 0.016, 0)], "brass", (x, y, 0), UP, 6)


def coupling(k, at, to, r):
    """Brass union on the end of a hose, from `at` towards `to`."""
    way = (Vector(to) - Vector(at)).normalized()
    rot = tuple(math.degrees(v) for v in Vector((0, 1, 0)).rotation_difference(way).to_euler("XYZ"))
    k.lathe([(-0.004, 0), (-0.004, r * 1.25), (0.010, r * 1.25), (0.012, r * 1.10), (0.034, r * 1.10), (0.036, r * 0.9), (0.036, 0)], STEEL, at, rot, 20)
    k.lathe([(0.012, 0), (0.012, r * 1.45), (0.026, r * 1.45), (0.026, 0)], "brass", at, rot, 6)


def front_hose(k, s, start, r):
    """Hose from the pack, up beside the helmet, over in front of the shoulder and in to the chest."""
    foot = BODY.at(1.195, 33 * s, 0.040)
    over = [start, (s * 0.205, -0.185, 1.590), (s * 0.217, -0.080, 1.655), (s * 0.220, 0.040, 1.640), (s * 0.216, 0.140, 1.545),
            (s * 0.196, 0.196, 1.420), (s * 0.160, 0.206, 1.300), (foot.x + s * 0.010, foot.y + 0.012, 1.222)]
    with k.on("hose"):  # a node of its own, put away while the wearer sits and the pack hangs on the seat
        k.hose(over, r, rib=0.0068, sides=10)
        if s > 0:  # the fixed ends, for client/gear/hose_swing.gd
            k.empty("hose_in", start)
            k.empty("hose_out", over[-1])
            for i, p in enumerate(over):  # its way there, which hose_swing.gd bends round arms and helmets
                k.empty(f"hose_way_{i}", p)
        end = (foot.x, foot.y - 0.004, foot.z)
        coupling(k, end, over[-1], r)
        k.lathe([(-0.014, 0), (-0.014, r * 1.35), (0.004, r * 1.35), (0.007, r * 1.1), (0.007, 0)], DARK, tuple(BODY.at(1.188, 33 * s, 0.033)), _out(BODY.normal(1.188, 33 * s)), 22)


def _out(z):
    return tuple(math.degrees(v) for v in Vector((0, 1, 0)).rotation_difference(z).to_euler("XYZ"))


def pack(w):
    k = Worn(f"harrow_{w}_pack")
    with k.on("chest"):
        k.box((0, -0.156, 1.300), (0.130, 0.020, 0.220), DARK, 0.004)  # shared mount
        if w == "light":  # one bottle across a small frame, one thin hose
            y = -0.202
            k.box((0, -0.166, 1.275), (0.200, 0.018, 0.300), YELLOW, 0.005)
            bottle(k, -0.030, y - 0.018, 1.100, 1.430, 0.050, YELLOW)
            k.box((0.060, y, 1.250), (0.066, 0.056, 0.130), GREY, 0.006)
            k.box((0.060, y - 0.030, 1.250), (0.044, 0.006, 0.090), DARK, 0.002)
            valve(k, (0.060, y - 0.026, 1.350), (0, 0, 180), 0.018)
            k.box((0.060, y + 0.006, 1.350), (0.046, 0.046, 0.046), DARK, 0.004)
            k.sweep([(-0.030, y - 0.018, 1.440), (-0.020, y - 0.010, 1.475), (0.040, y, 1.470), (0.060, y + 0.004, 1.370)], 0.006, "copper", 10)
            front_hose(k, 1, (0.090, y + 0.004, 1.355), 0.0115)
            coupling(k, (0.084, y + 0.004, 1.355), (0.14, -0.200, 1.41), 0.0115)
        elif w == "medium":  # square box, a bottle slung on one side, one hose
            deep, y = 0.130, -0.222
            k.box((0, y, 1.265), (0.300, deep, 0.400), YELLOW, 0.012, segments=3)
            for z in (1.120, 1.410):
                k.box((0, y, z), (0.308, deep + 0.008, 0.022), DARK, 0.003)
            k.box((0.040, y - deep / 2 - 0.004, 1.265), (0.150, 0.012, 0.210), GREY, 0.004)
            for i in range(6):
                k.box((0.040, y - deep / 2 - 0.011, 1.215 + i * 0.016), (0.112, 0.004, 0.007), RUBBER, 0.001)
            k.text("HARROW", (0.040, y - deep / 2 - 0.0102, 1.335), 0.028, "ink", rot=(90, 0, 0))
            valve(k, (-0.100, y - deep / 2 + 0.002, 1.330), (0, 0, 180), 0.024)
            for z in (1.185, 1.235):
                k.lathe([(0, 0), (0, 0.008), (0.006, 0.006), (0.006, 0)], STEEL, (-0.100, y - deep / 2, z), (0, 0, 180), 6)
            bottle(k, -0.196, y + 0.006, 1.080, 1.440, 0.047, GREY)
            k.box((0.110, y, 1.475), (0.060, 0.060, 0.026), DARK, 0.004)
            k.sweep([(-0.196, y + 0.006, 1.446), (-0.190, y, 1.495), (-0.080, y, 1.505), (0.080, y, 1.486)], 0.007, "copper", 10)
            start = (0.124, y, 1.490)
            front_hose(k, 1, start, 0.0145)
            coupling(k, (0.120, y, 1.484), (0.17, -0.20, 1.56), 0.0145)
            k.sweep([(-0.060, y - 0.01, 1.460), (-0.056, y - 0.01, 1.490), (0.036, y - 0.01, 1.490), (0.040, y - 0.01, 1.460)], 0.0065, DARK, 10)
        else:  # two great bottles in a cage frame with a boiler between, two hoses
            y = -0.232
            k.box((0, y + 0.010, 1.235), (0.250, 0.130, 0.440), YELLOW, 0.014, segments=3)
            for s in (1, -1):
                bottle(k, s * 0.178, y - 0.010, 0.985, 1.470, 0.066, YELLOW if s > 0 else GREY)
                k.sweep([(s * 0.118, y - 0.078, 1.480), (s * 0.122, y - 0.102, 1.440), (s * 0.122, y - 0.102, 1.020), (s * 0.118, y - 0.070, 0.975)], 0.0085, STEEL, 10)
                start = (s * 0.090, y - 0.004, 1.500)
                k.box((s * 0.078, y, 1.478), (0.066, 0.070, 0.036), DARK, 0.005)
                front_hose(k, s, start, 0.0165)
                coupling(k, (s * 0.086, y - 0.002, 1.492), (s * 0.14, -0.21, 1.545), 0.0165)
                k.sweep([(s * 0.178, y - 0.010, 1.478), (s * 0.170, y - 0.030, 1.510), (s * 0.120, y - 0.036, 1.512), (s * 0.090, y - 0.028, 1.484)], 0.0075, "copper", 10)
            for z in (1.060, 1.225, 1.400):
                k.sweep([(-0.122, y - 0.102, z), (0.122, y - 0.102, z)], 0.0070, STEEL, 10, n=0)
            k.box((0, y - 0.060, 1.310), (0.150, 0.026, 0.130), DARK, 0.005)
            for s in (1, -1):
                for z in (1.262, 1.358):
                    k.lathe([(0, 0), (0, 0.007), (0.005, 0.006), (0.005, 0)], STEEL, (s * 0.064, y - 0.073, z), (0, 0, 180), 6)
            valve(k, (0, y - 0.070, 1.310), (0, 0, 180), 0.034)
            k.text("HARROW", (0, y - 0.0555, 1.150), 0.034, "ink", rot=(90, 0, 0))
            for i in range(4):
                k.box((0, y - 0.057, 1.045 + i * 0.016), (0.150, 0.005, 0.008), RUBBER, 0.001)
            k.box((0, y + 0.010, 1.004), (0.200, 0.110, 0.026), DARK, 0.004)
    return k.export("armour")


if __name__ == "__main__":
    want = sys.argv[1:]
    for weight in ("light", "medium", "heavy"):
        if any(x in want for x in ("light", "medium", "heavy")) and weight not in want:
            continue
        slots = [x for x in want if x not in ("light", "medium", "heavy")]
        for make in (helmet, chest, arms, legs, boots, pack):
            if not slots or make.__name__ in slots:
                make(weight)
