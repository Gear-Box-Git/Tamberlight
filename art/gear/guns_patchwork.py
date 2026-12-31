"""Patchwork Union guns: other makers' pieces, pipe, planks and hose clips. No two alike."""
import math
import sys

from guns_dray import (BLACK, Gun, bore_hole, grip, guard, hooded_sight, lever, magazine, press,
                       pressed_receiver, pump_wood, rail, ring, rivets, run, trigger)
from kit import arc, rounded, slot, smooth


# ---- scrap helpers --------------------------------------------------------
def clip(k, y, r, z, width=0.009, side=1, tilt=0, x=0.0, mat="steel"):
    """Hose clip: a thin band with its worm screw."""
    ring(k, y - width / 2, y + width / 2, r + 0.0010, mat, r - 0.0004, z, x, edge=0.0003)
    a = math.radians(tilt)
    cx, cz = x + side * (r + 0.0035) * math.cos(a), z + (r + 0.0035) * math.sin(a)
    k.box((cx, y, cz), (0.0062, width * 1.15, 0.013), mat, 0.0010, rot=(0, -math.degrees(a) * side, 0))
    k.tube(0, 0.004, 0.0032, mat, (cx, y, cz + 0.0060), rot=(90, 0, 0), sides=6)


def tape(k, y0, y1, r, z, x=0.0, turns=4, mat="tape"):
    """Overlapping turns of cloth tape."""
    w = (y1 - y0) / turns
    for i in range(turns):
        lift = 0.0005 * (i % 2) + 0.0003 * k.random.random()
        ring(k, y0 + i * w - 0.0008, y0 + (i + 1) * w + 0.0008, r + lift, mat, r * 0.9, z, x, edge=0.0002)


def weld(k, points, r=0.0022, step=0.0028, closed=False):
    """Lumpy weld bead along a path."""
    path = smooth(points, 8, closed)
    dense = [path[0]]
    for p in path[1:]:
        if math.dist(p, dense[-1]) >= step / 2:
            dense.append(p)
    wobble = [0.72 + 0.4 * (i % 2) + 0.15 * k.random.random() for i in range(len(dense))]
    return k.sweep(dense, r, "steel", 6, closed=closed, n=0, radii=wobble)


def weld_ring(k, y, r, z, x=0.0):
    weld(k, [(x + r * math.cos(math.tau * i / 10), y, z + r * math.sin(math.tau * i / 10)) for i in range(10)], closed=True)


def cord_handle(k, mat="cord", top=0.040, length=0.106, lean=0.32):
    """Bare steel tang wound with cord, with a ring at the heel."""
    f = lambda z: z * lean
    k.plate([(f(top) - 0.0135, top), (f(top) + 0.0135, top), (f(top - length) + 0.0135, top - length), (f(top - length) - 0.0135, top - length + 0.006)],
            0.014, BLACK, 0.003)
    k.wrap((0, f(top - 0.010), top - 0.010), (0, f(top - length + 0.008), top - length + 0.008), 0.0125, 0.0200, 17, 0.0027, mat, 6)
    k.box((0, f(top - length), top - length - 0.001), (0.028, 0.044, 0.007), "milled", 0.0012, rot=(-17, 0, 0))
    y, z = f(top - length) - 0.002, top - length - 0.011
    k.sweep([(0, y + 0.008 * math.cos(math.tau * i / 10), z + 0.008 * math.sin(math.tau * i / 10)) for i in range(10)], 0.0014, "steel", 8, closed=True, n=2)
    return f


def plank(k, y0, y1, top, neck, butt, thick, words, hole=True):
    """Stock sawn from a board, corners knocked off with a file."""
    outline = [(y1, top), (y0 + 0.012, top + 0.003), (y0, top - 0.004), (y0 + 0.003, butt), (y0 + 0.022, butt - 0.004)] + smooth(
        [(y0 + 0.060, butt + 0.030), (y0 + 0.120, neck - 0.022), (y1 - 0.040, neck - 0.002), (y1, neck)], 4)
    holes = [smooth([(y0 + 0.040, butt + 0.045), (y0 + 0.046, top - 0.028), (y0 + 0.110, top - 0.026), (y0 + 0.118, neck + 0.004)], 4, closed=True)] if hole else []
    k.plate(outline, thick, "plank", 0.0032, segments=2, holes=holes)
    if words:
        k.text(words, (thick / 2 + 0.0002, y0 + 0.078, top - 0.013), 0.016, "ink_pale", 1, spacing=1.35, rot=(90, 3, 90))


def strap(k, y, y0, y1, top, neck, butt, thick, width=0.010):
    """Leather strap round a plank stock, sized to the plank where it sits."""
    curve = smooth([(y0 + 0.060, butt + 0.030), (y0 + 0.120, neck - 0.022), (y1 - 0.040, neck - 0.002), (y1, neck)], 4)
    low = max(z0 + (z1 - z0) * (e - a) / (b - a) for e in (y - width / 2, y + width / 2)
              for (a, z0), (b, z1) in zip(curve, curve[1:]) if a <= e <= b)
    high = top + 0.0035
    k.box((0, y, (low + high) / 2), (thick + 0.0026, width, high - low + 0.0020), "leather", 0.0012)


def nailed_sheet(k, outline, spots, hw, mat, side):
    """Scrap sheet riveted over a joint, standing slightly proud."""
    k.plate(outline, 0.0022, mat, 0.0006, x=side * (hw + 0.0008))
    rivets(k, spots, hw + 0.0018, 0.0027, sides=(side,))


# ---- Two Halves -----------------------------------------------------------
def halves():
    k = Gun("patch_halves")
    bore, tube_z = 0.090, 0.060
    pressed_receiver(k, bore)
    nailed_sheet(k, [(0.118, 0.066), (0.196, 0.064), (0.199, 0.104), (0.150, 0.108), (0.116, 0.101)],
                 [(0.124, 0.071), (0.190, 0.069), (0.192, 0.099), (0.123, 0.096)], 0.0215, "patch_orange", 1)
    nailed_sheet(k, [(-0.068, 0.068), (-0.012, 0.066), (-0.010, 0.103), (-0.066, 0.106)],
                 [(-0.062, 0.073), (-0.017, 0.072), (-0.016, 0.098), (-0.061, 0.100)], 0.0215, "patch_cream", -1)
    k.text("BOTH", (-0.0239, -0.039, 0.0855), 0.0150, "warn_red", -1, spacing=1.1, rot=(90, 4, -90))
    k.text("SAFE  1  ALL", (-0.0178, 0.032, 0.0545), 0.0046, "ink_pale", -1, font="BarlowCondensed-SemiBold.ttf")
    rail(k, -0.052, 0.080, 0.1185, 0.017, BLACK)
    guard(k, 0.020, 0.086, 0.036, -0.004)
    trigger(k, 0.048, 0.034)
    lever(k, 0.004, 0.047, 0.0178, tilt=34)
    magazine(k, 0.119, 0.044, 0.165, 0.054, 0.027, BLACK, lean=13, curve=15, foot="patch_green", bands=1)
    k.box((0, 0.087, 0.012), (0.012, 0.005, 0.018), "steel", 0.001, rot=(16, 0, 0))
    # The joint: two lugs, bolts and a hurried weld.
    k.box((0, 0.211, 0.074), (0.032, 0.014, 0.052), "steel", 0.0020)
    weld(k, [(0.0165, 0.205, 0.050), (0.0225, 0.206, 0.070), (0.0225, 0.206, 0.098)])
    weld(k, [(-0.0165, 0.205, 0.050), (-0.0225, 0.206, 0.070), (-0.0225, 0.206, 0.098)])
    with k.node("std_handle"):
        cord_handle(k)
    with k.node("std_sight", (0, 0.010, 0.1185)):
        old_scope(k, 0.010, 0.1185)
    with k.node("std_barrel", (0, 0.218, bore)):
        k.tube(0.214, 0.630, 0.0095, "blued", (0, 0, bore))
        k.tube(0.214, 0.246, 0.0135, "milled", (0, 0, bore), edge=0.002)
        weld_ring(k, 0.247, 0.0118, bore)
        # Heat shield off a pump gun.
        holes = [k.cut_box((0, 0.278 + i * 0.017, bore + 0.014), (0.0060, 0.0100, 0.02)) for i in range(15)]
        run(k, arc(0, bore, 0.0142, 20, 160, 8) + arc(0, bore, 0.0126, 160, 20, 8), 0.262, 0.532, BLACK, 0, cuts=holes)
        clip(k, 0.256, 0.0140, bore, side=-1, tilt=20)
        tape(k, 0.572, 0.606, 0.0116, bore, turns=3)
        ring(k, 0.546, 0.560, 0.0150, "milled", 0.0092, bore, edge=0.0015)
    with k.node("std_shroud", (0, 0.218, bore)):
        k.tube(0.214, 0.560, 0.0112, "milled", (0, 0, tube_z))
        k.lathe([(0.556, 0.0128), (0.574, 0.0128), (0.578, 0.0105), (0.578, 0)], BLACK, (0, 0, tube_z), sides=14)
        pump_wood(k, 0.312, 0.392, tube_z, 0.0215, "walnut", 6, inner=0.0114)
        ring(k, 0.390, 0.448, 0.0198, "rubber", 0.0114, tube_z, edge=0.0025)
        tape(k, 0.386, 0.436, 0.0204, tube_z, turns=4, mat="tape")
        for y, t in ((0.222, 0), (0.300, 12), (0.456, -10)):
            clip(k, y, 0.0122, tube_z, side=1, tilt=t)
        # One big clip pulls barrel and tube together.
        for y in (0.480, 0.538):
            hoop = [(0.0155, y, bore), (0.0110, y, bore + 0.0118), (0, y, bore + 0.0165), (-0.0110, y, bore + 0.0118), (-0.0155, y, bore), (-0.0150, y, 0.075),
                    (-0.0135, y, tube_z), (-0.0095, y, tube_z - 0.0095), (0, y, tube_z - 0.0132), (0.0095, y, tube_z - 0.0095), (0.0135, y, tube_z), (0.0150, y, 0.075)]
            k.sweep(hoop, 0.0012, "steel", 8, closed=True, flat=4.0, n=4)
            k.box((0.0180, y, 0.076), (0.0070, 0.012, 0.015), "steel", 0.0012)
            k.tube(0, 0.005, 0.0036, "steel", (0.0180, y, 0.083), rot=(90, 0, 0), sides=6)
    with k.node("std_muzzle", (0, 0.622, bore)):
        ring(k, 0.616, 0.628, 0.0145, "brass", 0.0093, bore, edge=0.002)
        holes = [k.cut_tube(-0.03, 0.03, 0.0021, (0, 0.634 + j * 0.0085, bore), (0, a + (18 if j % 2 else 0), 90), 8) for j in range(4) for a in (0, 36, 72, 108, 144)]
        k.lathe_ring([(0.624, 0.0100), (0.624, 0.0140), (0.664, 0.0162), (0.672, 0.0168), (0.674, 0.0158), (0.672, 0.0138), (0.664, 0.0130), (0.630, 0.0100), (0.624, 0.0100)],
                     "brass", (0, 0, bore), sides=30, cuts=holes)
        bore_hole(k, 0.632, 0.0098, bore)
    with k.node("std_stock", (0, -0.078, bore)):
        plank(k, -0.322, -0.082, 0.104, 0.056, -0.034, 0.034, "OURS")
        for s in (1, -1):
            k.plate([(-0.132, 0.072), (-0.128, 0.098), (-0.066, 0.101), (-0.066, 0.066)], 0.0026, "steel", 0.0007, x=s * 0.0184)
        k.screws([(-0.120, 0.085), (-0.098, 0.093), (-0.098, 0.075)], 0.0200, r=0.0046, hexed=True)
        k.plate(rounded(-0.080, 0.056, -0.066, 0.106, 0.003), 0.0400, BLACK, 0.0015)
        strap(k, -0.150, -0.322, -0.082, 0.104, 0.056, -0.034, 0.034)
        k.plate([(-0.335, -0.036), (-0.318, -0.038), (-0.318, 0.106), (-0.330, 0.106)], 0.036, "rubber", 0.0030)
        for i in range(8):
            k.box((0, -0.3335 + i * 0.0003, -0.024 + i * 0.016), (0.030, 0.003, 0.0055), "rubber", 0.0008)
    points(k, bore, sight=(0, 0.010, 0.1185), muzzle=0.674, mount_muzzle=0.622, barrel=(0, 0.218, bore), shroud=(0, 0.218, bore),
           front_grip=(0, 0.340, 0.040), light=(-0.0155, 0.500, 0.082), stock=(0, -0.078, bore), magazine=(0, 0.119, 0.044), handle=True,
           eject=(0.022, 0.060, bore), left=(0, 0.350, 0.038), eye=(0, -0.120, 0.151))
    return k.export("guns")


def points(k, bore, muzzle, mount_muzzle=None, sight=None, barrel=None, shroud=None, front_grip=None, light=None, stock=None, magazine=None,
           handle=False, eject=None, left=None, eye=None, moving=None):
    """All the empties of one gun."""
    kw = {"parent": moving} if moving else {}
    if sight:
        k.empty("mount_sight", sight)
    if mount_muzzle:
        k.empty("mount_muzzle", (0, mount_muzzle, bore), **kw)
    for name, at in (("barrel", barrel), ("shroud", shroud), ("front_grip", front_grip), ("stock", stock), ("magazine", magazine)):
        if at:
            k.empty("mount_" + name, at)
    if light:
        k.empty("mount_light", light, **kw)
    if handle:
        k.empty("mount_handle", (0, 0, 0))
    k.empty("muzzle", (0, muzzle, bore), **kw)
    k.empty("eject", eject)
    k.empty("hand_right", (0, 0, 0))
    k.empty("hand_left", left, **kw)
    k.empty("eye", eye)


def old_scope(k, y, z):
    """Short battered glass, one ring original and one a hose clip."""
    c = z + 0.0325
    k.box((0, y, z + 0.004), (0.020, 0.086, 0.008), BLACK, 0.0012)
    k.screws([(y - 0.030, z + 0.004), (y + 0.030, z + 0.004)], 0.0100, r=0.0034, hexed=True)
    prof = [(-0.082, 0), (-0.082, 0.0135), (-0.086, 0.0140), (-0.086, 0.0170), (-0.070, 0.0172), (-0.056, 0.0165), (-0.048, 0.0128), (-0.044, 0.0122),
            (0.030, 0.0122), (0.034, 0.0126), (0.056, 0.0188), (0.080, 0.0190), (0.084, 0.0185), (0.084, 0.0165), (0.078, 0.0160), (0.078, 0)]
    k.lathe(prof, BLACK, (0, y, c), sides=28)
    for i in range(4):
        ring(k, y - 0.0805 + i * 0.0050, y - 0.0785 + i * 0.0050, 0.0180, "rubber", 0.0165, c)
    k.lathe([(0.0782, 0.0158), (0.0795, 0.009), (0.0800, 0)], "visor_blue", (0, y, c), sides=24)
    k.lathe([(-0.0822, 0.0134), (-0.0832, 0)], "glass", (0, y, c), sides=24)
    k.lathe([(0, 0.0095), (0.007, 0.0095), (0.0085, 0.0085), (0.0085, 0)], BLACK, (0, y - 0.004, c + 0.0115), (90, 0, 0), 18)
    k.lathe([(0, 0.0080), (0.006, 0.0080), (0.0075, 0.007), (0.0075, 0)], "brass", (0.0115, y - 0.004, c), (0, 0, -90), 16)
    ring(k, y - 0.0335, y - 0.0215, 0.0146, "steel", 0.0118, c, edge=0.0015)
    k.box((0, y - 0.0275, z + 0.0140), (0.012, 0.012, 0.014), "steel", 0.0015)
    clip(k, y + 0.024, 0.0126, c, side=-1, tilt=-15)
    k.box((0, y + 0.024, z + 0.0140), (0.011, 0.010, 0.014), "plank", 0.0010)
    tape(k, y + 0.0375, y + 0.052, 0.0176, c, turns=2)


# ---- Rattle ---------------------------------------------------------------
def rattle():
    k = Gun("patch_rattle")
    bore = 0.076
    port = k.cut_plate(slot(0.030, 0.090, bore + 0.001, 0.015), 0.030, x=0.024)
    track = k.cut_plate(slot(-0.050, 0.070, bore + 0.012, 0.0070), 0.030, x=-0.018)
    # Body is a length of water pipe with a screwed cap.
    k.tube(-0.086, 0.150, 0.0190, "steel", (0, 0, bore), cuts=[port, track], sides=28)
    k.lathe([(-0.098, 0), (-0.098, 0.0170), (-0.095, 0.0205), (-0.076, 0.0215), (-0.074, 0.0205), (-0.074, 0.0185)], "patch_green", (0, 0, bore), sides=8)
    weld_ring(k, -0.0725, 0.0192, bore)
    with k.node("bolt", (0, 0.030, bore)):
        k.tube(-0.040, 0.094, 0.0135, "milled", (0.0030, 0, bore), sides=20)
        k.tube(0.008, 0.040, 0.0030, "steel", (0, 0.062, bore + 0.012), rot=(0, 0, 90), sides=10)
        k.tube(0.034, 0.041, 0.0072, "steel", (0, 0.062, bore + 0.012), rot=(0, 0, 90), sides=6, edge=0.0010)
        k.tube(0.027, 0.032, 0.0060, "brass", (0, 0.062, bore + 0.012), rot=(0, 0, 90), sides=14)
    # Folded sheet from a loader door, over the trigger parts.
    k.plate([(-0.066, 0.070), (-0.066, 0.046), (-0.050, 0.034), (0.076, 0.034), (0.080, 0.050), (0.080, 0.070)], 0.030, "patch_orange", 0.0020)
    for s in (1, -1):
        weld(k, [(s * 0.0152, -0.058, 0.0705), (s * 0.0158, -0.030, 0.0700), (s * 0.0154, -0.006, 0.0708)])
        weld(k, [(s * 0.0154, 0.030, 0.0703), (s * 0.0158, 0.052, 0.0708), (s * 0.0154, 0.074, 0.0702)])
    rivets(k, [(-0.052, 0.050), (0.018, 0.0415), (0.068, 0.0445)], 0.0150, 0.0032)
    k.plate(smooth([(-0.036, 0.050), (-0.010, 0.048), (-0.006, 0.061), (-0.030, 0.063)], 4, closed=True), 0.0012, "patch_cream", 0.0004, x=-0.0154)
    k.text("38", (-0.0161, -0.021, 0.0555), 0.0105, "ink", -1)
    k.text("not a toy", (0.0152, -0.018, 0.0560), 0.0092, "ink_pale", 1, rot=(90, -3, 90))
    # Magazine housing: square tube, sawn and welded.
    k.plate([(0.084, 0.066), (0.082, 0.010), (0.124, 0.010), (0.126, 0.066)], 0.0290, "patch_green", 0.0016)
    for s in (1, -1):
        weld(k, [(s * 0.0142, 0.084, 0.0665), (s * 0.0150, 0.104, 0.0670), (s * 0.0142, 0.126, 0.0665)])
    k.box((0, 0.0795, 0.016), (0.012, 0.004, 0.026), "steel", 0.0010, rot=(-10, 0, 0))
    magazine(k, 0.103, 0.030, 0.172, 0.033, 0.0215, BLACK, lean=0, curve=5, ribs=2, foot="patch_cream", bands=2)
    guard(k, 0.018, 0.076, 0.035, -0.003, "steel", r=0.0028, flat=1.0)
    trigger(k, 0.046, 0.032, "brass")
    with k.node("std_handle"):
        # Carved from a chair leg.
        f = grip(k, "walnut", top=0.038, width=0.031, depth=0.042, length=0.104, bevel=0.009, cap="steel")
        for i in range(4):
            z = -0.002 - i * 0.017
            for s in (1, -1):
                k.box((s * 0.0152, f(z), z), (0.0016, 0.026, 0.0026), "leather_dark", 0.0005, rot=(-12, 0, 0))
        k.screws([(0.004, 0.018)], 0.0155, r=0.0040)
    with k.node("std_sight", (0, -0.030, 0.097)):
        k.box((0, -0.030, 0.0975), (0.016, 0.050, 0.006), BLACK, 0.0010)
        k.sweep([(0.007, -0.030, 0.099), (0.007, -0.030, 0.113), (0.0035, -0.030, 0.113), (0, -0.030, 0.108), (-0.0035, -0.030, 0.113), (-0.007, -0.030, 0.113), (-0.007, -0.030, 0.099)],
                0.0013, "steel", 6, n=3)
    with k.node("std_barrel", (0, 0.150, bore)):
        k.tube(0.140, 0.292, 0.0072, "blued", (0, 0, bore))
        k.tube(0.144, 0.162, 0.0215, "milled", (0, 0, bore), sides=6, edge=0.0015)
        # Cooling jacket drilled by hand, so the rows wander.
        holes = []
        for j in range(5):
            for a in (0, 60, 120):
                holes.append(k.cut_tube(-0.03, 0.03, 0.0036, (0, 0.176 + j * 0.0155 + k.random.uniform(-0.001, 0.001), bore), (0, a + 30 * (j % 2) + k.random.uniform(-4, 4), 90), 12))
        k.tube(0.160, 0.252, 0.0158, BLACK, (0, 0, bore), inner=0.0138, cuts=holes, sides=28)
        ring(k, 0.248, 0.256, 0.0168, "steel", 0.0070, bore)
        k.plate([(0.232, bore + 0.0150), (0.250, bore + 0.0150), (0.247, bore + 0.0330), (0.242, bore + 0.0330)], 0.0030, "steel", 0.0006)
        clip(k, 0.262, 0.0080, bore, width=0.007, side=-1, tilt=30)
    with k.node("std_front_grip", (0, 0.196, 0.060)):
        # An old file handle on a clip.
        clip(k, 0.196, 0.0166, bore, side=1, tilt=10, width=0.012)
        k.box((0, 0.196, 0.0575), (0.016, 0.018, 0.010), "steel", 0.0015)
        k.lathe([(0, 0.0105), (0.004, 0.0120), (0.010, 0.0118), (0.012, 0.0092), (0.028, 0.0125), (0.050, 0.0138), (0.068, 0.0110), (0.076, 0.0118), (0.084, 0.0090), (0.087, 0)],
                "plank", (0, 0.196, 0.054), (-90, 0, 0), 20)
        k.lathe_ring([(0.0035, 0.0112), (0.0035, 0.0128), (0.0125, 0.0126), (0.0125, 0.0110), (0.0035, 0.0112)], "brass", (0, 0.196, 0.054), (-90, 0, 0), 20)
    with k.node("std_muzzle", (0, 0.286, bore)):
        k.tube(0.282, 0.318, 0.0115, "brass", (0, 0, bore), inner=0.0052, depth=0.026, edge=0.0015,
               cuts=[k.cut_box((0, y, bore), (0.03, 0.0040, 0.0080)) for y in (0.298, 0.308)])
        k.tube(0.284, 0.292, 0.0132, "brass", (0, 0, bore), sides=6)
    with k.node("std_stock", (0, -0.098, bore)):
        k.tube(-0.112, -0.090, 0.0120, "steel", (0, 0, bore))
        weld_ring(k, -0.100, 0.0126, bore)
        # One bent bar, there and back.
        k.sweep([(0, -0.104, 0.080), (0, -0.160, 0.082), (0, -0.226, 0.086), (0, -0.244, 0.078), (0, -0.246, 0.040), (0, -0.242, -0.004), (0, -0.224, -0.012),
                 (0, -0.186, 0.010), (0, -0.140, 0.048), (0, -0.106, 0.069)], 0.0052, "steel", 10, n=6)
        for i in range(22):   # ridges that make it reinforcing bar
            y = -0.116 - i * 0.0048
            ring(k, y, y + 0.0016, 0.0060, "steel", 0.0040, 0.0803 + (-0.112 - y) * 0.045)
        k.wrap((0, -0.150, 0.0818), (0, -0.206, 0.0846), 0.0074, 0.0074, 12, 0.0026, "leather", 6)
        k.plate([(-0.2415, -0.014), (-0.2415, 0.088), (-0.258, 0.092), (-0.262, 0.080), (-0.262, -0.008), (-0.256, -0.018)], 0.032, "rubber", 0.0035, segments=3)
        for i in range(6):
            k.box((0, -0.2608, 0.004 + i * 0.014), (0.026, 0.004, 0.0060), "rubber", 0.0010, rot=(0, 25 if i % 2 else -25, 0))
    points(k, bore, sight=(0, -0.010, 0.1005), muzzle=0.318, mount_muzzle=0.286, barrel=(0, 0.150, bore), front_grip=(0, 0.196, 0.060),
           light=(0.0158, 0.225, bore), stock=(0, -0.098, bore), magazine=(0, 0.103, 0.030), handle=True, eject=(0.019, 0.060, bore),
           left=(0, 0.196, 0.015), eye=(0, -0.140, 0.112))
    return k.export("guns")


# ---- Choir ----------------------------------------------------------------
def choir():
    k = Gun("patch_choir")
    bore = 0.094
    port = k.cut_box((0.030, 0.096, bore - 0.002), (0.024, 0.066, 0.020))
    feed = k.cut_box((-0.030, 0.096, bore - 0.004), (0.026, 0.070, 0.024))
    run(k, rounded(-0.026, 0.050, 0.026, 0.110, 0.004, 2), -0.104, 0.224, "patch_orange", 0.0020, cuts=[port, feed])
    # Lid from another gun, hinged at the front.
    k.plate([(-0.100, 0.1095), (0.206, 0.1095), (0.206, 0.1180), (0.190, 0.1230), (-0.070, 0.1270), (-0.098, 0.1200)], 0.0490, "patch_cream", 0.0025, segments=3)
    k.tube(-0.029, 0.029, 0.0055, "steel", (0, 0.212, 0.1130), rot=(0, 0, 90), sides=14)
    k.box((0, -0.105, 0.112), (0.020, 0.010, 0.020), "steel", 0.0020)
    press(k, slot(-0.080, 0.050, 0.0995, 0.008), 0.0260, "patch_orange")
    for s in (1, -1):
        weld(k, [(s * 0.0262, 0.136, 0.052), (s * 0.0268, 0.137, 0.078), (s * 0.0262, 0.136, 0.106)], r=0.0026)
    nailed_sheet(k, [(0.146, 0.054), (0.214, 0.058), (0.216, 0.106), (0.144, 0.103)], [(0.152, 0.060), (0.208, 0.064), (0.210, 0.100), (0.151, 0.097)], 0.026, "patch_green", 1)
    nailed_sheet(k, [(0.150, 0.056), (0.216, 0.054), (0.212, 0.104), (0.148, 0.106)], [(0.156, 0.062), (0.210, 0.060), (0.206, 0.098), (0.155, 0.100)], 0.026, "patch_cream", -1)
    k.text("CHOIR", (0.0262, -0.026, 0.074), 0.0230, "ink_pale", 1, spacing=1.15, rot=(90, 2, 90))
    k.text("feed this side", (-0.0262, 0.010, 0.074), 0.0110, "ink_pale", -1)
    k.text("6.8", (0.0286, 0.180, 0.080), 0.0190, "ink", 1)
    rivets(k, [(-0.094, 0.058), (-0.094, 0.090), (0.040, 0.056), (0.130, 0.058)], 0.026, 0.0034)
    with k.node("bolt", (0, 0.064, bore)):
        k.tube(0.040, 0.134, 0.0140, "milled", (0.0080, 0, bore - 0.002), sides=20)
        k.tube(0.018, 0.050, 0.0042, "steel", (0, 0.120, bore - 0.002), rot=(0, 0, -90), sides=10)
        k.lathe([(0.044, 0.005), (0.050, 0.0100), (0.062, 0.0115), (0.070, 0.0085), (0.073, 0)], "walnut", (0, 0.120, bore - 0.002), (0, 0, -90), 18)
    # Trigger box, green, off something smaller.
    k.plate([(-0.080, 0.056), (-0.074, 0.040), (0.066, 0.036), (0.072, 0.054)], 0.034, "patch_green", 0.0022)
    rivets(k, [(-0.062, 0.047), (0.054, 0.0445)], 0.0170, 0.0030)
    guard(k, 0.018, 0.074, 0.038, -0.006, BLACK, r=0.0030, flat=2.0)
    trigger(k, 0.046, 0.034)
    # Tin box of rounds hung underneath, with the belt climbing in at the left.
    with k.node("mag", (0, 0.120, 0.050)):
        k.plate(rounded(0.076, -0.076, 0.206, 0.040, 0.004, 2), 0.082, "patch_green", 0.0020, x=-0.016)
        k.plate(rounded(0.073, 0.036, 0.209, 0.048, 0.003, 2), 0.087, "patch_green", 0.0018, x=-0.016)
        for x in (0.0255, -0.0575):
            k.plate(rounded(0.092, -0.060, 0.190, 0.024, 0.006, 3), 0.0020, "patch_green", 0.0008, x=x)
        k.text("90", (0.0268, 0.122, -0.012), 0.044, "ink_pale", 1)
        k.text("6.8 mm", (0.0268, 0.168, -0.036), 0.0130, "ink_pale", 1)
        k.text("90 ROUNDS", (-0.0588, 0.141, -0.014), 0.0165, "ink_pale", -1)
        k.box((-0.016, 0.2105, 0.024), (0.024, 0.005, 0.040), "steel", 0.0012)
        k.tube(-0.030, -0.002, 0.0030, "steel", (0, 0.2135, 0.012), rot=(0, 0, -90), sides=10)
        k.box((-0.016, 0.0725, 0.020), (0.030, 0.004, 0.030), "steel", 0.0010)
        belt = smooth([(-0.046, 0, 0.044), (-0.050, 0, 0.062), (-0.050, 0, 0.078), (-0.042, 0, 0.0895), (-0.026, 0, 0.0905)], 10)
        spots, last = [], None
        for p in belt:
            if last is None or math.dist(p, last) >= 0.0118:
                spots.append(p)
                last = p
        for x, _, z in spots:
            k.lathe([(0.070, 0), (0.070, 0.0052), (0.102, 0.0050), (0.106, 0.0036), (0.112, 0.0036), (0.124, 0.0012), (0.125, 0)], "brass", (x, 0, z), sides=12)
            ring(k, 0.078, 0.094, 0.0060, BLACK, 0.0046, z, x, sides=12)
    # Carrying handle: bicycle bar with half its rubber, bent over to the right so that the sights are clear.
    k.sweep([(0.014, 0.170, 0.116), (0.026, 0.172, 0.138), (0.040, 0.164, 0.152), (0.046, 0.130, 0.156), (0.048, 0.060, 0.156), (0.049, 0.040, 0.156)], 0.0072, "milled", 12, n=6)
    k.wrap((0.0466, 0.110, 0.1562), (0.0488, 0.044, 0.1562), 0.0084, 0.0084, 15, 0.0024, "tape", 6)
    k.box((0.010, 0.170, 0.122), (0.030, 0.024, 0.010), "steel", 0.0020)
    with k.node("std_handle"):
        cord_handle(k, "tape", top=0.041)
    with k.node("std_sight", (0, -0.040, 0.1265)):
        k.box((0, -0.040, 0.1285), (0.022, 0.034, 0.006), BLACK, 0.0012)
        ring(k, -0.0425, -0.0375, 0.0098, "steel", 0.0076, 0.1440, sides=20)
        k.box((0, -0.040, 0.1330), (0.005, 0.005, 0.008), "steel", 0.0008)
        for a in (0, 90, 180, 270):
            r = math.radians(a + 45)
            k.box((0.0058 * math.cos(r), -0.040, 0.1440 + 0.0058 * math.sin(r)), (0.0044, 0.0008, 0.0007), "steel", 0, rot=(0, -(a + 45), 0))
    with k.node("std_barrel", (0, 0.224, bore)):
        k.tube(0.216, 0.712, 0.0112, "blued", (0, 0, bore))
        k.tube(0.220, 0.248, 0.0240, "steel", (0, 0, bore), sides=8, edge=0.0025)
        # The pipes that name it: each cut to a different length, all to carry heat away.
        pipes = [(50, 0.600, "copper"), (130, 0.540, "steel"), (180, 0.480, "brass"), (0, 0.440, "copper"), (230, 0.560, "copper"), (310, 0.510, "steel")]
        for a, end, mat in pipes:
            c, s = 0.0235 * math.cos(math.radians(a)), 0.0235 * math.sin(math.radians(a))
            k.tube(0.244, end, 0.0084, mat, (c, 0, bore + s), inner=0.0066, depth=0.040, sides=18)
            # Organ mouth: a dark slit near the open end.
            k.box((c + 0.0079 * math.cos(math.radians(a)), end - 0.050, bore + s + 0.0079 * math.sin(math.radians(a))), (0.0016, 0.0050, 0.0100), "bore", 0.0005, rot=(0, -a, 0))
        for y in (0.276, 0.425):
            ring(k, y - 0.005, y + 0.005, 0.0335, "steel", 0.0318, bore, sides=36, edge=0.0004)
            k.box((0.0355, y, bore), (0.0075, 0.013, 0.016), "steel", 0.0012)
            k.tube(0, 0.005, 0.0038, "steel", (0.0355, y, bore + 0.0075), rot=(90, 0, 0), sides=6)
        tape(k, 0.612, 0.650, 0.0130, bore, turns=3)
        hooded_sight(k, 0.676, bore, 0.0112, height=0.1440 - bore + 0.0095 - 0.0112 + 0.0005)
    with k.node("std_front_grip", (0, 0.340, 0.062)):
        k.box((0, 0.340, 0.0565), (0.020, 0.028, 0.012), "steel", 0.0020)
        for s in (1, -1):
            k.sweep([(s * 0.0090, 0.340, 0.052), (s * 0.0330, 0.340, 0.066), (s * 0.0350, 0.340, 0.094), (s * 0.0260, 0.340, 0.120), (0, 0.340, 0.1300)], 0.0014, "steel", 6, flat=4.0)
        # Shovel handle.
        k.lathe([(0, 0.0120), (0.030, 0.0125), (0.040, 0.0110)] + [(0.041, 0.009), (0.041, 0)], "plank", (0, 0.340, 0.052), (-90, 0, 0), 18)
        for s in (1, -1):
            k.sweep([(s * 0.0060, 0.340, 0.018), (s * 0.0300, 0.340, 0.002), (s * 0.0390, 0.340, -0.020), (s * 0.0370, 0.340, -0.040)], 0.0058, "patch_orange", 10)
        k.tube(-0.044, 0.044, 0.0098, "plank", (0, 0.340, -0.041), rot=(0, 0, 90), sides=18, edge=0.003)
    with k.node("std_muzzle", (0, 0.704, bore)):
        holes = [k.cut_tube(-0.04, 0.04, 0.0032, (0, 0.728 + j * 0.0130, bore), (0, a + (22 if j % 2 else 0), 90), 10) for j in range(4) for a in (0, 45, 90, 135)]
        k.lathe_ring([(0.712, 0.0190), (0.712, 0.0212), (0.715, 0.0218), (0.718, 0.0205), (0.772, 0.0205), (0.775, 0.0218), (0.779, 0.0216), (0.780, 0.0200), (0.777, 0.0190), (0.712, 0.0190)],
                     "patch_cream", (0, 0, bore), sides=30, cuts=holes)
        k.tube(0.704, 0.718, 0.0192, "steel", (0, 0, bore), edge=0.0015)
        k.tube(0.700, 0.708, 0.0150, "steel", (0, 0, bore), sides=6)
        k.tube(0.706, 0.752, 0.0112, "blued", (0, 0, bore), inner=0.0058, depth=0.020)
    with k.node("std_stock", (0, -0.104, bore)):
        plank(k, -0.328, -0.106, 0.112, 0.058, -0.030, 0.038, "LOUD", hole=False)
        for s in (1, -1):
            k.plate([(-0.166, 0.070), (-0.164, 0.102), (-0.100, 0.106), (-0.100, 0.062)], 0.0026, BLACK, 0.0008, x=s * 0.0202)
        k.screws([(-0.152, 0.086), (-0.118, 0.097), (-0.118, 0.073)], 0.0218, r=0.0050, hexed=True)
        strap(k, -0.184, -0.328, -0.106, 0.112, 0.058, -0.030, 0.038, 0.014)
        k.box((0.0205, -0.184, 0.082), (0.003, 0.018, 0.014), "brass", 0.0008)
        k.plate([(-0.340, -0.030), (-0.324, -0.036), (-0.324, 0.116), (-0.334, 0.116)], 0.042, "rubber", 0.0035)
        for i in range(9):
            k.box((0, -0.3385 + i * 0.0006, -0.020 + i * 0.015), (0.036, 0.004, 0.0060), "rubber", 0.0010, rot=(0, 20 if i % 2 else -20, 0))
    points(k, bore, sight=(0, 0.000, 0.1265), muzzle=0.780, mount_muzzle=0.704, barrel=(0, 0.224, bore), front_grip=(0, 0.340, 0.062),
           light=(0, 0.300, bore + 0.034), stock=(0, -0.104, bore), magazine=(0, 0.120, 0.050), handle=True, eject=(0.026, 0.096, bore),
           left=(0, 0.340, -0.041), eye=(0, -0.160, 0.144))
    return k.export("guns")


# ---- Bucket ---------------------------------------------------------------
def bucket():
    k = Gun("patch_bucket")
    bore = 0.086
    # Break-open frame: two thick plates and a block, with the hinge pin right through.
    k.plate([(-0.066, 0.110), (-0.074, 0.098), (-0.074, 0.058), (-0.058, 0.040), (0.084, 0.026), (0.100, 0.030), (0.104, 0.044), (0.096, 0.056), (0.052, 0.058), (0.050, 0.118),
             (-0.030, 0.120)], 0.050, "harrow_grey", 0.0040, segments=3)
    k.plate(rounded(-0.060, 0.060, 0.034, 0.102, 0.006), 0.0530, "patch_orange", 0.0012)
    k.screws([(-0.050, 0.070), (-0.050, 0.092), (0.024, 0.070), (0.024, 0.092)], 0.0266, r=0.0044, hexed=True)
    k.text("BUCKET", (0.0268, -0.013, 0.081), 0.0170, "ink_pale", 1, rot=(90, -2, 90))
    k.text("40 mm", (-0.0268, -0.013, 0.081), 0.0150, "ink_pale", -1)
    k.tube(-0.030, 0.030, 0.0080, "steel", (0, 0.086, 0.042), rot=(0, 0, 90), sides=6)
    k.tube(-0.033, 0.033, 0.0045, "brass", (0, 0.086, 0.042), rot=(0, 0, 90), sides=12)
    k.box((0, 0.018, 0.122), (0.018, 0.070, 0.010), "steel", 0.0020)      # latch bar
    with k.node("lever", (0, -0.018, 0.124)):
        k.box((0.004, -0.030, 0.129), (0.012, 0.040, 0.006), "steel", 0.0015, rot=(0, 0, 14))
        k.tube(-0.004, 0.006, 0.0070, "steel", (0, -0.014, 0.126), rot=(90, 0, 0), sides=14)
    with k.node("hammer", (0, -0.066, 0.092)):
        k.plate(smooth([(-0.060, 0.086), (-0.062, 0.106), (-0.074, 0.124), (-0.092, 0.128), (-0.096, 0.121), (-0.084, 0.112), (-0.078, 0.098), (-0.076, 0.086)], 3, closed=True), 0.012, "steel", 0.0018)
    guard(k, 0.018, 0.074, 0.036, -0.008, "steel", r=0.0030, flat=1.6)
    trigger(k, 0.046, 0.034, "brass")
    with k.node("std_handle"):
        cord_handle(k, top=0.050, length=0.118)
    with k.node("std_sight", (0, 0.020, 0.127)):
        # A steel rule, folded up, with holes drilled at the distances that matter.
        k.box((0, 0.020, 0.1290), (0.022, 0.018, 0.005), BLACK, 0.0010)
        k.tube(-0.014, 0.014, 0.0024, "brass", (0, 0.020, 0.1335), rot=(0, 0, 90), sides=10)
        k.box((0, 0.020, 0.1640), (0.0180, 0.0012, 0.0600), "milled", 0.0003,
              cuts=[k.cut_tube(-0.01, 0.01, r, (0, 0.020, z), sides=12) for z, r in ((0.143, 0.0032), (0.156, 0.0028), (0.167, 0.0025), (0.177, 0.0022), (0.186, 0.0020))])
        for i in range(13):
            k.box((0.0072 if i % 2 else 0.0062, 0.0192, 0.1380 + i * 0.0042), (0.0030 if i % 2 else 0.0050, 0.0004, 0.0005), "ink", 0)
    with k.node("barrels", (0, 0.086, 0.042)):
        k.tube(0.054, 0.336, 0.0265, "steel", (0, 0, bore), inner=0.0205, depth=0.250, sides=36, edge=0.0015)
        ring(k, 0.054, 0.066, 0.0290, "milled", 0.0250, bore, sides=36, edge=0.0012)
        weld_ring(k, 0.0675, 0.0272, bore)
        k.box((0, 0.084, 0.052), (0.022, 0.040, 0.020), "steel", 0.0030)
        # Plank under the barrel, held by two clips.
        k.plate(smooth([(0.112, 0.060), (0.112, 0.042), (0.126, 0.036), (0.222, 0.038), (0.236, 0.046), (0.238, 0.062)], 3) + [(0.200, 0.066), (0.140, 0.066)], 0.042, "plank", 0.0060, segments=3)
        for y in (0.128, 0.220):
            hoop = [(0.0282 * math.cos(math.radians(a)), y, bore + 0.0282 * math.sin(math.radians(a))) for a in range(-10, 191, 25)]
            hoop += [(-0.0265, y, 0.060), (-0.0215, y, 0.040), (0, y, 0.0350), (0.0215, y, 0.040), (0.0265, y, 0.060)]
            k.sweep(hoop, 0.0012, "steel", 8, closed=True, flat=4.2, n=3)
            k.box((0.0300, y, 0.066), (0.0075, 0.013, 0.016), "steel", 0.0012)
            k.tube(0, 0.005, 0.0038, "steel", (0.0300, y, 0.0735), rot=(90, 0, 0), sides=6)
        ring(k, 0.250, 0.284, 0.0290, "patch_green", 0.0260, bore, sides=36, edge=0.0012)
        k.text("up", (0.0293, 0.267, bore), 0.0170, "ink_pale", 1)
        # The bucket: bottom cut out, welded on, its own handle still attached.
        k.lathe_ring([(0.292, 0.0258), (0.292, 0.0300), (0.296, 0.0312), (0.372, 0.0432), (0.374, 0.0456), (0.378, 0.0462), (0.380, 0.0445), (0.378, 0.0425), (0.374, 0.0418),
                      (0.300, 0.0295), (0.298, 0.0258), (0.292, 0.0258)], "patch_cream", (0, 0, bore), sides=40)
        for y, r in ((0.318, 0.0349), (0.344, 0.0390)):
            ring(k, y - 0.002, y + 0.002, r + 0.0012, "patch_cream", r - 0.001, bore, sides=40, edge=0.0010)
        weld_ring(k, 0.291, 0.0275, bore)
        for s in (1, -1):
            k.tube(0, 0.0050, 0.0065, "steel", (s * 0.0418, 0.364, bore), rot=(0, 0, -90 * s), sides=12)
        k.sweep([(0.0460, 0.364, bore), (0.0470, 0.352, bore + 0.012), (0.0360, 0.322, bore + 0.040), (0, 0.306, bore + 0.0560 - 0.004), (-0.0360, 0.322, bore + 0.040),
                 (-0.0470, 0.352, bore + 0.012), (-0.0460, 0.364, bore)], 0.0018, "steel", 8)
    with k.node("std_stock", (0, -0.074, bore)):
        plank(k, -0.250, -0.076, 0.100, 0.052, -0.014, 0.036, "", hole=False)
        k.text("mind", (0.0182, -0.196, 0.066), 0.0165, "ink_pale", 1, rot=(90, 3, 90))
        k.text("your feet", (0.0182, -0.196, 0.046), 0.0140, "ink_pale", 1, rot=(90, 3, 90))
        k.box((0, -0.150, 0.066), (0.0378, 0.026, 0.074), "tape", 0.0012, rot=(5, 0, 0))
        k.box((0, -0.136, 0.067), (0.0370, 0.022, 0.070), "tape", 0.0012, rot=(-3, 0, 0))
        k.plate(rounded(-0.092, 0.050, -0.070, 0.104, 0.003), 0.0410, "steel", 0.0018)
        k.plate([(-0.260, -0.014), (-0.246, -0.020), (-0.246, 0.104), (-0.256, 0.104)], 0.042, "rubber", 0.0035)
        for i in range(7):
            k.box((0, -0.2590 + i * 0.0006, -0.004 + i * 0.016), (0.036, 0.004, 0.0065), "rubber", 0.0010, rot=(0, 22 if i % 2 else -22, 0))
    k.empty("mount_sight", (0, 0.020, 0.127))
    k.empty("mount_light", (-0.0290, 0.267, bore), parent="barrels")
    k.empty("mount_stock", (0, -0.074, bore))
    k.empty("mount_handle", (0, 0, 0))
    k.empty("muzzle", (0, 0.380, bore), parent="barrels")
    k.empty("eject", (0, 0.050, bore))
    k.empty("hand_right", (0, 0, 0))
    k.empty("hand_left", (0, 0.172, 0.036), parent="barrels")
    k.empty("eye", (0, -0.140, 0.156))
    return k.export("guns")


if __name__ == "__main__":
    for make in (halves, rattle, choir, bucket):
        if len(sys.argv) < 2 or make.__name__ in sys.argv[1:]:
            make()
