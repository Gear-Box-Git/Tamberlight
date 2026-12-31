"""Ostrell Heavy guns: SP-2, PD-3, Pattern 9, LR-9 and SG-8.

Everything but the sidearm is built round one receiver, as the maker promises. The shapes are
all flat facets: a six-sided upper, a slotted eight-sided shroud and an open triangular stock.
"""
import math
import sys

from kit import Kit, rounded, slot

BORE = 0.080          # bore line above the middle of the grip
RAIL = BORE + 0.0375  # top of the rail
BACK, FRONT = -0.064, 0.168   # ends of the shared receiver
GREY, DARK = "ostrell_grey", "ostrell_dark"


def bar(k, section, y0, y1, mat, bevel=0.001, cuts=(), **kw):
    """Push a cross-section [(x, z)...] along the barrel from y0 to y1."""
    ob = k.plate(section, y1 - y0, mat, bevel, at=(0, (y0 + y1) / 2, 0), rot=(0, 0, 90), cuts=cuts, **kw)
    # Facets here meet at shallow angles; keep every one of them crisp.
    ob.modifiers["bevel"].angle_limit = math.radians(15)
    ob.data.set_sharp_from_angle(angle=math.radians(15))
    return ob


def octagon(w, z0, z1, cx, cz):
    """Eight-sided section, w wide, corners cut by cx across and cz up."""
    h = w / 2
    return [(-h, z0 + cz), (-h + cx, z0), (h - cx, z0), (h, z0 + cz), (h, z1 - cz), (h - cx, z1), (-h + cx, z1), (-h, z1 - cz)]


def rail(k, y0, y1, z=RAIL, w=0.019):
    k.box((0, (y0 + y1) / 2, z - 0.0045), (w - 0.005, y1 - y0, 0.005), DARK, 0.0006, segments=1)
    n = int((y1 - y0) / 0.0125)
    for i in range(n):
        k.box((0, y0 + (i + 0.5) * (y1 - y0) / n, z - 0.0017), (w, 0.0052, 0.0034), DARK, 0.0006, segments=1)


def receiver(k, spec):
    port = k.cut_box((0.020, 0.060, BORE + 0.004), (0.026, 0.074, 0.019))
    track = k.cut_plate(slot(-0.018, 0.108, BORE + 0.0135, 0.0056), 0.012, x=-0.019)
    panels = []
    for s in (1, -1):
        panels.append(k.cut_box((s * 0.0205, -0.030, BORE + 0.002), (0.004, 0.040, 0.013)))
        panels.append(k.cut_box((s * 0.0205, 0.136, BORE + 0.003), (0.004, 0.036, 0.015)))
    bar(k, octagon(0.038, BORE - 0.019, BORE + 0.029, 0.0085, 0.014), BACK, FRONT, GREY, 0.0011, [port, track] + panels)
    rail(k, BACK + 0.004, FRONT - 0.001)
    # Lower: trigger housing, then a deep well that slants back at the front.
    k.plate([(BACK + 0.002, 0.064), (BACK + 0.002, 0.050), (-0.044, 0.041), (0.082, 0.041), (0.086, 0.018), (0.152, 0.014),
             (0.166, 0.045), (0.166, 0.064)], 0.0315, GREY, 0.0012,
            cuts=[k.cut_box((s * 0.0165, 0.122, 0.036), (0.003, 0.046, 0.022)) for s in (1, -1)])
    for s in (1, -1):
        k.box((s * 0.0152, 0.122, 0.036), (0.0012, 0.040, 0.0165), DARK, 0.0005, segments=1)
        for i in range(4):
            k.box((s * 0.0158, 0.122, 0.030 + i * 0.004), (0.0014, 0.036, 0.0016), GREY, 0.0003, segments=1)
    k.plate([(0.083, 0.0195), (0.083, 0.0145), (0.155, 0.0105), (0.157, 0.0155)], 0.0355, DARK, 0.001)
    # Shoulder where the shroud bolts on, and the seam above the lower.
    bar(k, octagon(0.0425, BORE - 0.0215, BORE + 0.0285, 0.0095, 0.0145), FRONT - 0.010, FRONT + 0.004, DARK, 0.0011)
    k.box((0, 0.045, 0.0628), (0.0328, 0.205, 0.0016), "bore", 0)
    k.screws([(-0.052, 0.056), (0.074, 0.056), (0.160, 0.056)], 0.0158, r=0.0034)
    k.screws([(FRONT - 0.003, BORE + 0.009), (FRONT - 0.003, BORE - 0.006)], 0.0213, r=0.0026, hexed=True)
    # Case deflector behind the port.
    k.plate([(0.012, BORE + 0.014), (0.021, BORE + 0.014), (0.021, BORE - 0.005), (0.016, BORE - 0.005)], 0.006, GREY, 0.001, x=0.0205)
    # Markings.
    k.text("OSTRELL HEAVY", (-0.0197, 0.030, BORE - 0.0010), 0.0068, "ink_pale", -1, spacing=1.1)
    k.text(spec["mark"], (-0.0197, 0.030, BORE - 0.0085), 0.0048, "ink_pale", -1, "BarlowCondensed-SemiBold.ttf")
    k.text(spec["mark"], (0.0197, 0.128, BORE - 0.0085), 0.0048, "ink_pale", 1, "BarlowCondensed-SemiBold.ttf")
    k.text("OH", (0.0190, -0.030, BORE + 0.002), 0.0090, "ink_pale", 1)
    k.text("OH", (-0.0190, -0.030, BORE + 0.002), 0.0090, "ink_pale", -1)
    # Bolt in the port, with its handle through the left side.
    with k.node("bolt", (0, 0.060, BORE)):
        k.tube(0.024, 0.096, 0.0112, "milled", (0, 0, BORE + 0.003))
        k.box((0.0108, 0.052, BORE + 0.0045), (0.0040, 0.040, 0.0085), "dark_steel", 0.0008)
        k.box((-0.0175, 0.092, BORE + 0.0135), (0.018, 0.012, 0.0044), "dark_steel", 0.0008)
        k.tube(-0.007, 0.007, 0.0058, "dark_steel", (-0.0285, 0.092, BORE + 0.0135), sides=8, rot=(0, 0, 90))
        for i in range(3):
            k.lathe_ring([(-0.0045 + i * 0.004, 0.005), (-0.0045 + i * 0.004, 0.0063), (-0.0030 + i * 0.004, 0.0063),
                          (-0.0030 + i * 0.004, 0.005), (-0.0045 + i * 0.004, 0.005)], "dark_steel", (-0.0285, 0.092, BORE + 0.0135), (0, 0, 90), 8)
    # Trigger, flat guard, controls.
    k.plate([(0.020, 0.042), (0.024, 0.011), (0.031, 0.006), (0.070, 0.006), (0.084, 0.018), (0.084, 0.024), (0.079, 0.0225),
             (0.068, 0.0105), (0.033, 0.0105), (0.0285, 0.014), (0.026, 0.042)], 0.0125, DARK, 0.0009)
    trigger(k, 0.050, 0.042)
    for s in (1, -1):
        k.box((s * 0.0168, 0.076, 0.047), (0.0035, 0.013, 0.009), DARK, 0.0010)
    if spec["modes"] > 1:
        k.tube(0, 0.0014, 0.0085, DARK, (-0.0158, -0.020, 0.053), rot=(0, 0, 90))
        for i in range(spec["modes"]):
            k.box((-0.0163, 0.0005 - i * 0.0045, 0.0592 - i * 0.0008), (0.0008, 0.0022, 0.0022), ("ink_pale", "ink_pale", "warn_red")[i + 3 - spec["modes"]], 0)
        with k.node("mode_lever", (-0.017, -0.020, 0.053)):
            k.tube(0.0010, 0.0050, 0.0062, "dark_steel", (-0.0158, -0.020, 0.053), rot=(0, 0, 90), sides=16)
            k.plate([(-0.024, 0.0555), (-0.024, 0.0505), (0.000, 0.0490), (0.003, 0.0515), (0.001, 0.0545)], 0.0036, "dark_steel", 0.0009, x=-0.0212)
    # Sling loop.
    k.sweep([(-0.0150, -0.052, 0.050), (-0.0245, -0.053, 0.049), (-0.0245, -0.061, 0.045), (-0.0150, -0.061, 0.045)], 0.0015, "steel", 8)


def trigger(k, y, z):
    with k.node("trigger", (0, y, z)):
        k.plate([(y - 0.006, z + 0.004), (y + 0.006, z + 0.004), (y + 0.0045, z - 0.010), (y + 0.0065, z - 0.021), (y + 0.0035, z - 0.0255),
                 (y - 0.0005, z - 0.024), (y - 0.0005, z - 0.012)], 0.0066, "steel", 0.0010)


def grip(k):
    with k.node("std_handle"):
        shape = [(-0.030, 0.047), (0.019, 0.047), (0.0205, 0.030), (0.011, 0.012), (0.011, -0.002), (-0.005, -0.050),
                 (-0.053, -0.050), (-0.046, -0.024), (-0.034, 0.018), (-0.038, 0.030)]
        k.plate(shape, 0.0275, DARK, 0.0050, segments=3)
        k.plate([(-0.056, -0.048), (-0.002, -0.048), (-0.003, -0.056), (-0.056, -0.056)], 0.0305, DARK, 0.0014)
        for s in (1, -1):
            for r in range(8):
                for c in range(5):
                    z = 0.018 - r * 0.0066
                    k.box((s * 0.0137, -0.026 + c * 0.0072 + (r % 2) * 0.0032 - (0.018 - z) * 0.30, z), (0.0016, 0.0034, 0.0034), DARK, 0.0005,
                          rot=(45, 0, 0), segments=1)
        for i in range(4):
            k.box((0, 0.0090 - i * 0.0035, -0.006 - i * 0.0105), (0.019, 0.003, 0.0040), DARK, 0.0009, rot=(-18, 0, 0))


def stock(k, end, heavy=True):
    """Buffer bar plus an open triangle. end is the back of the butt pad."""
    with k.node("std_stock"):
        k.tube(end + 0.075, BACK + 0.004, 0.0142, "dark_steel", (0, 0, BORE - 0.002), sides=8, edge=0.0015)
        bar(k, octagon(0.036, BORE - 0.020, BORE + 0.020, 0.009, 0.012), BACK - 0.012, BACK + 0.001, DARK, 0.0011)
        for i in range(4):
            k.box((0, BACK - 0.025 - i * 0.012, BORE - 0.0165), (0.010, 0.0065, 0.005), "dark_steel", 0.0008)
        if not heavy:
            for s in (1, -1):
                k.tube(end + 0.012, BACK - 0.002, 0.0048, "steel", (s * 0.0135, 0, BORE + 0.010), sides=12)
            k.plate([(end + 0.006, BORE + 0.020), (end + 0.022, BORE + 0.020), (end + 0.022, BORE - 0.062), (end + 0.014, BORE - 0.078),
                     (end + 0.006, BORE - 0.078)], 0.036, GREY, 0.0022, holes=[slot(end + 0.0105, end + 0.0175, BORE - 0.046, 0.0065)])
            k.plate([(end + 0.018, BORE + 0.018), (end + 0.095, BORE + 0.018), (end + 0.082, BORE - 0.018), (end + 0.018, BORE - 0.024)],
                    0.032, GREY, 0.0022)
            pad(k, end, BORE - 0.080, BORE + 0.022, 0.034)
            return
        top, low = BORE + 0.022, BORE - 0.098
        front = end + 0.165
        k.plate([(end + 0.010, top), (front, top), (front, BORE - 0.021), (front - 0.034, BORE - 0.026), (end + 0.042, low),
                 (end + 0.010, low)], 0.031, GREY, 0.0022,
                holes=[[(end + 0.030, BORE - 0.028), (front - 0.052, BORE - 0.028), (end + 0.034, low + 0.022), (end + 0.030, low + 0.022)]],
                cuts=[k.cut_plate(slot(end + 0.034, front - 0.018, BORE + 0.001, 0.0070), 0.006, x=s * 0.0165) for s in (1, -1)])
        # Cheek pad on two posts, clamp and butt pad.
        k.plate([(end + 0.016, top - 0.002), (end + 0.016, top + 0.010), (end + 0.024, top + 0.0135), (front - 0.014, top + 0.0135),
                 (front - 0.003, top - 0.002)], 0.029, DARK, 0.0030, segments=3)
        for i in range(7):
            k.box((0, end + 0.038 + i * 0.015, top + 0.0136), (0.022, 0.0055, 0.0012), DARK, 0.0004, segments=1)
        k.screws([(end + 0.050, top + 0.004), (front - 0.030, top + 0.004)], 0.0145, r=0.0036)
        k.screws([(front - 0.010, BORE - 0.012), (end + 0.022, low + 0.012)], 0.0155, r=0.0030)
        k.box((0, front - 0.022, BORE - 0.028), (0.020, 0.030, 0.008), DARK, 0.0018)
        k.text("OH", (0.0158, end + 0.021, BORE - 0.046), 0.011, "ink_pale", 1)
        pad(k, end, low - 0.003, top + 0.004, 0.034)


def pad(k, end, z0, z1, w):
    n = int((z1 - z0) / 0.0075)
    k.plate([(end + 0.003, z0 + 0.004), (end + 0.012, z0), (end + 0.012, z1), (end + 0.003, z1 - 0.004)], w, "rubber", 0.0018)
    for i in range(n):
        k.box((0, end + 0.0025, z0 + 0.008 + i * (z1 - z0 - 0.014) / (n - 1)), (w - 0.004, 0.005, 0.0038), "rubber", 0.0010, segments=1)


def shroud(k, end, rows=2):
    """Slotted eight-sided shroud with a flat rail that carries on from the receiver."""
    y0 = FRONT + 0.004
    with k.node("std_shroud", (0, FRONT, BORE)):
        n = max(2, round((end - y0 - 0.020) / 0.043))
        step = (end - y0 - 0.020) / n
        cuts = [k.cut_tube(y0 - 0.01, end + 0.01, 0.0140, (0, 0, BORE))]
        for i in range(n):
            a = y0 + 0.010 + i * step
            for r in range(rows):
                z = BORE + 0.0085 - r * 0.0150
                lean = 0.004
                cuts.append(k.cut_plate([(a + 0.005, z - 0.0042), (a + step - 0.009, z - 0.0042), (a + step - 0.005, z + 0.0042),
                                         (a + 0.005 + lean, z + 0.0042)], 0.08))
        bar(k, octagon(0.0385, BORE - 0.0205, BORE + 0.0290, 0.0095, 0.0115), y0, end, GREY, 0.0010, cuts)
        rail(k, y0 + 0.003, end - 0.002)
        k.lathe_ring([(end - 0.003, 0.0085), (end - 0.003, 0.0148), (end + 0.0015, 0.0148), (end + 0.0015, 0.0085), (end - 0.003, 0.0085)],
                     "dark_steel", (0, 0, BORE))
        k.screws([(y0 + 0.006, BORE + 0.0005), (end - 0.006, BORE + 0.0005)], 0.0193, r=0.0024, hexed=True)
        for i in range(n):  # lower fixing strip
            k.box((0, y0 + 0.010 + (i + 0.5) * step, BORE - 0.0213), (0.013, step * 0.55, 0.0030), DARK, 0.0008, segments=1)


def barrel(k, tip, r=0.0080, fluted=False):
    with k.node("std_barrel", (0, FRONT, BORE)):
        k.lathe([(FRONT, 0), (FRONT, r + 0.0045), (FRONT + 0.090, r + 0.0035), (FRONT + 0.105, r + 0.0006), (tip - 0.022, r), (tip - 0.020, r - 0.0012),
                 (tip, r - 0.0012), (tip, 0.0042), (tip - 0.012, 0.0042), (tip - 0.012, 0)], "dark_steel", (0, 0, BORE), sides=28)
        if fluted:
            for s in (1, -1):
                k.box((s * (r - 0.0002), tip - 0.110, BORE), (0.0016, 0.130, 0.0034), "bore", 0.0004, segments=1)
        for i in range(4):  # thread the muzzle parts screw on to
            y = tip - 0.017 + i * 0.0032
            k.lathe_ring([(y, r - 0.002), (y, r - 0.0004), (y + 0.0014, r - 0.0004), (y + 0.0014, r - 0.002), (y, r - 0.002)],
                         "steel", (0, 0, BORE), sides=12)


def muzzle(k, y0, y1, r):
    """Six-sided muzzle piece with slanted side ports."""
    with k.node("std_muzzle", (0, y0, BORE)):
        n = min(4, max(2, int((y1 - y0 - 0.020) / 0.010)))
        cuts = [k.cut_tube(y0 + 0.018, y1 + 0.01, r * 0.45, (0, 0, BORE))]
        for i in range(n):
            y = y0 + 0.016 + i * (y1 - y0 - 0.026) / max(1, n - 1)
            cuts.append(k.cut_plate([(y, BORE - r * 0.45), (y + 0.0045, BORE - r * 0.45), (y + 0.0070, BORE + r * 0.55), (y + 0.0025, BORE + r * 0.55)], 0.06))
        ob = k.lathe([(y0 - 0.019, r * 0.66), (y0 - 0.019, r * 0.96), (y0 + 0.008, r * 0.96), (y0 + 0.012, r), (y1 - 0.003, r), (y1, r - 0.002),
                 (y1, 0.001)], "dark_steel", (0, 0, BORE), (0, 30, 0), 6, 0.0008, cuts)
        ob.modifiers["bevel"].angle_limit = math.radians(15)
        ob.modifiers["bevel"].segments = 1
        ob.data.set_sharp_from_angle(angle=math.radians(15))


def irons(k, front, rear=-0.050):
    """Folding sights: a notched plate behind and a guarded post ahead, both on the receiver rail."""
    with k.node("std_sight", (0, 0.03, RAIL)):
        for y in (rear, front):
            k.box((0, y, RAIL + 0.0030), (0.0225, 0.015, 0.0070), DARK, 0.0012)
            k.screw((0.0112, y, RAIL + 0.003), r=0.0026)
        k.plate([(-0.0085, RAIL + 0.004), (0.0085, RAIL + 0.004), (0.0085, RAIL + 0.021), (0.0060, RAIL + 0.025), (0.0022, RAIL + 0.025), (0.0022, RAIL + 0.020),
                 (-0.0022, RAIL + 0.020), (-0.0022, RAIL + 0.025), (-0.0060, RAIL + 0.025), (-0.0085, RAIL + 0.021)], 0.0042, DARK, 0.0006,
                at=(0, rear, 0), rot=(0, 0, 90))
        for s in (1, -1):
            k.plate([(front - 0.005, RAIL + 0.004), (front + 0.005, RAIL + 0.004), (front + 0.003, RAIL + 0.0245), (front - 0.001, RAIL + 0.0245)],
                    0.0020, DARK, 0.0006, x=s * 0.0080)
        k.box((0, front, RAIL + 0.0130), (0.0022, 0.0030, 0.0145), "dark_steel", 0.0004)
        k.box((0, front - 0.0016, RAIL + 0.0190), (0.0012, 0.0006, 0.0012), "readout", 0)


def ribbed_mag(k, drop, y0=0.093, y1=0.147, w=0.0235, kick=0.018, window=False):
    """Straight at the top so it drops clear, then one hard kink forward."""
    top, knee, foot = 0.052, -0.030 if drop > 0.12 else -0.010, 0.014 - drop
    kick = kick if drop > 0.06 else 0
    with k.node("mag", (0, 0.120, 0.014)):
        k.plate([(y0, top), (y0, knee), (y0 + kick, foot + 0.008), (y1 + kick, foot + 0.012), (y1, knee + 0.004), (y1, top)], w, DARK, 0.0022)
        n = int((0.004 - foot - 0.018) / 0.0115)
        for i in range(n):
            z = 0.000 - i * 0.0115
            shift = kick * max(0, (knee - z) / (knee - foot))
            for s in (1, -1):
                k.box((s * w / 2, (y0 + y1) / 2 + shift + 0.004, z), (0.0024, (y1 - y0) * 0.62, 0.0044), DARK, 0.0009, rot=(6, 0, 0))
                if window:
                    k.box((s * w / 2, y0 + shift + 0.0065, z), (0.0010, 0.0040, 0.0050), "brass", 0.0003, segments=1)
        k.plate([(y0 + kick - 0.004, foot + 0.010), (y0 + kick - 0.004, foot), (y1 + kick + 0.005, foot + 0.003), (y1 + kick + 0.005, foot + 0.014)],
                w + 0.004, DARK, 0.0016)
        k.box((0, (y0 + y1) / 2, top + 0.002), (w * 0.45, (y1 - y0) * 0.75, 0.006), "brass", 0.0020)


def drum_mag(k):
    cy, cz, r = 0.120, -0.062, 0.066
    with k.node("mag", (0, 0.120, 0.014)):
        k.plate([(0.093, 0.052), (0.093, -0.010), (0.147, -0.010), (0.147, 0.052)], 0.0235, DARK, 0.0022)
        k.plate([(0.086, 0.008), (0.078, -0.022), (0.162, -0.022), (0.154, 0.008)], 0.046, DARK, 0.0022)
        k.lathe([(-0.033, 0), (-0.033, r - 0.006), (-0.027, r), (0.027, r), (0.033, r - 0.006), (0.033, 0)], DARK, (0, cy, cz), (0, 0, 90), 12, 0.0010)
        for s in (1, -1):
            k.lathe([(0.030, 0.049), (0.0355, 0.049), (0.0368, 0.047), (0.0368, 0)], GREY, (0, cy, cz), (0, 0, -90 * s), 24)
            for i in range(10):
                a = math.tau * i / 10
                k.box((s * 0.0370, cy + 0.0375 * math.cos(a), cz + 0.0375 * math.sin(a)), (0.0012, 0.0150, 0.0034), "bore", 0.0003,
                      rot=(math.degrees(a), 0, 0), segments=1)
            k.lathe([(0.036, 0.021), (0.0385, 0.021), (0.0395, 0.0195), (0.0395, 0)], DARK, (0, cy, cz), (0, 0, -90 * s), 24)
            if s > 0:
                k.text("120", (s * 0.0397, cy, cz), 0.013, "ink_pale", s)


def legs(k, y, length=0.215):
    """Two legs folded forward under the shroud."""
    z = BORE - 0.0225
    with k.node("std_front_grip", (0, y, z)):
        k.box((0, y, z - 0.0050), (0.030, 0.026, 0.0110), DARK, 0.0018)
        for s in (1, -1):
            k.tube(-0.004, 0.004, 0.0072, "dark_steel", (s * 0.0165, y + 0.004, z - 0.008), rot=(0, 0, 90), sides=16)
            at = (s * 0.0165, y + 0.004, z - 0.010)
            k.tube(0.0, length * 0.60, 0.0056, "dark_steel", at, sides=10, rot=(-2.5, 0, 0))
            k.tube(length * 0.52, length * 0.95, 0.0040, "steel", at, sides=10, rot=(-2.5, 0, 0))
            k.tube(length * 0.55, length * 0.62, 0.0070, DARK, at, sides=8, rot=(-2.5, 0, 0))
            k.lathe([(length * 0.93, 0.004), (length * 0.94, 0.0075), (length * 0.985, 0.0075), (length, 0.004), (length, 0)], "rubber", at, (-2.5, 0, 0), 14)


def long_arm(name, mark, modes, rear, shroud_end, tip, front, *, br=0.0080, mr=0.0125, heavy=True, mag=0.165, extra=()):
    k = Kit(name)
    receiver(k, {"mark": mark, "modes": modes})
    grip(k)
    stock(k, rear, heavy)
    shroud(k, shroud_end)
    barrel(k, tip, br, "fluted" in extra)
    muzzle(k, tip, front, mr)
    irons(k, 0.150)
    under = BORE - 0.0225
    if "drum" in extra:
        drum_mag(k)
    elif "slim" in extra:
        ribbed_mag(k, mag, 0.104, 0.138, 0.021, 0.0, True)
        k.plate([(0.094, 0.040), (0.094, 0.0130), (0.1035, 0.0130), (0.1035, 0.040)], 0.026, DARK, 0.0010)
        k.plate([(0.1385, 0.040), (0.1385, 0.0130), (0.148, 0.0130), (0.148, 0.040)], 0.026, DARK, 0.0010)
    else:
        ribbed_mag(k, mag)
    if "legs" in extra:
        fy = shroud_end - 0.030 - (0.10 if "drum" in extra else 0)
        legs(k, fy)
    elif "slant" in extra:
        fy = FRONT + 0.055
        with k.node("std_front_grip", (0, fy, under)):
            k.plate([(fy - 0.048, under + 0.001), (fy + 0.050, under + 0.001), (fy + 0.050, under - 0.010), (fy + 0.030, under - 0.034), (fy + 0.016, under - 0.040),
                     (fy - 0.006, under - 0.036), (fy - 0.048, under - 0.010)], 0.026, DARK, 0.0032, segments=3)
            for i in range(5):
                for s in (1, -1):
                    k.box((s * 0.0132, fy + 0.018 - i * 0.008, under - 0.017 + i * 0.001), (0.0014, 0.0030, 0.020), DARK, 0.0005, rot=(24, 0, 0), segments=1)
    else:
        fy = shroud_end - 0.070
        with k.node("std_front_grip", (0, fy, under)):
            k.plate([(fy - 0.020, under + 0.001), (fy + 0.022, under + 0.001), (fy + 0.020, under - 0.006), (fy + 0.010, under - 0.021), (fy + 0.003, under - 0.021),
                     (fy - 0.006, under - 0.009), (fy - 0.020, under - 0.006)], 0.020, DARK, 0.0018)
    if "carry" in extra:
        # Carrying handle swung to the left of the sight line.
        y = FRONT + 0.050
        k.box((-0.0235, y, BORE + 0.010), (0.012, 0.030, 0.018), DARK, 0.0018)
        k.sweep([(-0.024, y, BORE + 0.014), (-0.040, y, BORE + 0.040), (-0.044, y + 0.004, BORE + 0.066), (-0.044, y + 0.030, BORE + 0.074),
                 (-0.044, y + 0.115, BORE + 0.074)], 0.0050, "dark_steel", 12)
        k.tube(y + 0.034, y + 0.128, 0.0105, "rubber", (-0.044, 0, BORE + 0.074), sides=16, edge=0.002)
        for i in range(6):
            k.lathe_ring([(y + 0.042 + i * 0.012, 0.0095), (y + 0.042 + i * 0.012, 0.0115), (y + 0.047 + i * 0.012, 0.0115),
                          (y + 0.047 + i * 0.012, 0.0095), (y + 0.042 + i * 0.012, 0.0095)], "rubber", (-0.044, 0, BORE + 0.074), sides=10)
    k.empty("mount_sight", (0, 0.050, RAIL))
    k.empty("mount_muzzle", (0, tip, BORE))
    k.empty("mount_barrel", (0, FRONT, BORE))
    k.empty("mount_shroud", (0, FRONT, BORE))
    k.empty("mount_front_grip", (0, fy, under))
    k.empty("mount_light", (0.0205, shroud_end - 0.045, BORE))
    k.empty("mount_stock", (0, BACK, BORE))
    k.empty("mount_magazine", (0, 0.120, 0.014))
    k.empty("mount_handle", (0, 0, 0))
    k.empty("muzzle", (0, front, BORE))
    k.empty("eject", (0.022, 0.060, BORE + 0.004))
    k.empty("hand_right", (0, 0, 0))
    k.empty("hand_left", (0, min(shroud_end - 0.06, FRONT + 0.13), BORE - 0.022))
    k.empty("eye", (0, max(rear + 0.13, -0.17), RAIL + 0.021))
    return k.export("guns")


def sidearm():
    k = Kit("ostrell_sp2")
    b, top = 0.060, 0.0755
    # Frame with a stepped dust cover and a square, flat guard.
    k.plate([(-0.047, 0.046), (-0.050, 0.041), (-0.040, 0.030), (0.020, 0.030), (0.052, 0.030), (0.066, 0.034), (0.128, 0.034), (0.134, 0.039),
             (0.134, 0.0475), (-0.047, 0.0475)], 0.0235, DARK, 0.0011)
    k.plate([(0.014, 0.033), (0.016, 0.006), (0.021, 0.0015), (0.050, 0.0015), (0.061, 0.011), (0.065, 0.034), (0.0605, 0.034), (0.0565, 0.013),
             (0.0485, 0.0055), (0.0225, 0.0055), (0.0195, 0.009), (0.0185, 0.033)], 0.0110, DARK, 0.0008)
    for i in range(4):
        k.box((0, 0.082 + i * 0.012, 0.0335), (0.0190, 0.0065, 0.0040), DARK, 0.0006, segments=1)
    trigger(k, 0.034, 0.033)
    k.screws([(0.044, 0.0385), (-0.036, 0.0395)], 0.0118, r=0.0022)
    k.box((-0.0126, 0.020, 0.0425), (0.0024, 0.024, 0.0042), "dark_steel", 0.0008)
    k.box((-0.0128, -0.026, 0.0425), (0.0030, 0.016, 0.0050), "dark_steel", 0.0008)
    k.text("SP-2  9 mm", (0.0120, 0.094, 0.0412), 0.0050, "ink_pale", 1, "BarlowCondensed-SemiBold.ttf")
    k.text("OSTRELL HEAVY", (-0.0120, 0.094, 0.0412), 0.0042, "ink_pale", -1)
    # Grip core stays with the frame so the magazine has a well; panels are the handle.
    core = [(-0.034, 0.036), (0.012, 0.036), (0.008, 0.014), (0.0065, -0.008), (-0.0030, -0.044), (-0.0440, -0.044), (-0.0385, -0.010), (-0.0310, 0.014)]
    k.plate(core, 0.0215, DARK, 0.0030, segments=3)
    with k.node("std_handle"):
        for s in (1, -1):
            k.plate([(-0.0315, 0.028), (0.0050, 0.028), (0.0040, -0.006), (-0.0055, -0.041), (-0.0405, -0.041), (-0.0350, -0.008), (-0.0285, 0.014)],
                    0.0060, GREY, 0.0018, x=s * 0.0118)
            for r in range(8):
                for c in range(4):
                    z = 0.018 - r * 0.0066
                    k.box((s * 0.0148, -0.0245 + c * 0.0070 + (r % 2) * 0.0030 - (0.018 - z) * 0.18, z), (0.0014, 0.0032, 0.0032), GREY, 0.0005, rot=(45, 0, 0), segments=1)
        for i in range(3):
            k.box((0, 0.0070 - i * 0.0030, 0.004 - i * 0.0125), (0.0150, 0.0030, 0.0040), DARK, 0.0009, rot=(-13, 0, 0))
    with k.node("mag", (0, -0.018, -0.044)):
        k.plate([(-0.030, 0.030), (0.004, 0.030), (0.0035, 0.004), (-0.0070, -0.0445), (-0.0400, -0.0445), (-0.0340, -0.002)], 0.0170, "dark_steel", 0.0015)
        k.plate([(-0.0470, -0.0445), (0.0000, -0.0445), (0.0010, -0.0525), (-0.0470, -0.0525)], 0.0255, DARK, 0.0016)
        k.box((0, -0.012, 0.0315), (0.0090, 0.024, 0.0050), "brass", 0.0018)
    # Slide, chamfered hard along the top.
    with k.node("bolt", (0, 0.0, b)):
        section = [(-0.0132, 0.048), (0.0132, 0.048), (0.0132, 0.0655), (0.0075, top), (-0.0075, top), (-0.0132, 0.0655)]
        port = k.cut_box((0.0085, 0.040, 0.0690), (0.0140, 0.036, 0.0150))
        cuts = [port, k.cut_tube(0.10, 0.17, 0.0068, (0, 0, b))]
        for s in (1, -1):
            cuts += [k.cut_plate([(y, 0.0500), (y + 0.0026, 0.0500), (y + 0.0062, 0.0665), (y + 0.0036, 0.0665)], 0.0024, x=s * 0.0134)
                     for y in [-0.040 + i * 0.0058 for i in range(5)] + [0.106 + i * 0.0058 for i in range(3)]]
            cuts.append(k.cut_box((s * 0.0136, 0.080, 0.0580), (0.0020, 0.034, 0.0080)))
        bar(k, section, -0.052, 0.146, GREY, 0.0010, cuts)
        k.box((0.0040, 0.040, 0.0660), (0.0125, 0.034, 0.0110), "milled", 0.0010)
        k.box((0, -0.0525, 0.0590), (0.0140, 0.0030, 0.0130), DARK, 0.0010)
        k.text("OH", (0.0127, 0.080, 0.0580), 0.0070, "ink_pale", 1)
        k.text("OH", (-0.0127, 0.080, 0.0580), 0.0070, "ink_pale", -1)
        with k.node("std_sight", (0, 0, top), "bolt"):
            k.plate([(-0.0075, top - 0.001), (0.0075, top - 0.001), (0.0060, top + 0.0068), (0.0018, top + 0.0068), (0.0018, top + 0.0032), (-0.0018, top + 0.0032),
                     (-0.0018, top + 0.0068), (-0.0060, top + 0.0068)], 0.0080, DARK, 0.0006, at=(0, -0.041, 0), rot=(0, 0, 90))
            k.plate([(0.128, top - 0.001), (0.140, top - 0.001), (0.138, top + 0.0066), (0.1355, top + 0.0066)], 0.0030, DARK, 0.0005)
            for s in (1, -1):
                k.box((s * 0.0039, -0.0452, top + 0.0045), (0.0016, 0.0006, 0.0016), "readout", 0)
            k.box((0, 0.1345, top + 0.0042), (0.0014, 0.0040, 0.0014), "readout", 0, rot=(60, 0, 0))
        k.empty("mount_sight", (0, -0.010, top))
    k.tube(0.030, 0.149, 0.0062, "steel", (0, 0, b), inner=0.0044, depth=0.020)
    k.tube(0.100, 0.1455, 0.0036, "dark_steel", (0, 0, 0.0500), sides=12)
    with k.node("std_muzzle", (0, 0.146, b)):
        k.lathe_ring([(0.1462, 0.0060), (0.1462, 0.0078), (0.1520, 0.0078), (0.1530, 0.0070), (0.1530, 0.0046), (0.1462, 0.0060)], "dark_steel", (0, 0, b), sides=24)
    k.empty("mount_muzzle", (0, 0.146, b))
    k.empty("mount_light", (0, 0.100, 0.0315))
    k.empty("mount_magazine", (0, -0.018, -0.044))
    k.empty("mount_handle", (0, 0, 0))
    k.empty("muzzle", (0, 0.153, b))
    k.empty("eject", (0.0135, 0.040, 0.070))
    k.empty("hand_right", (0, 0, 0))
    k.empty("hand_left", (0, 0.004, -0.012))
    k.empty("eye", (0, -0.36, top + 0.0066))
    return k.export("guns")


GUNS = {
    "ostrell_sp2": sidearm,
    "ostrell_pd3": lambda: long_arm("ostrell_pd3", "PD-3  9 mm", 2, -0.236, 0.302, 0.340, 0.374, br=0.0070, mr=0.0110, heavy=False, mag=0.205,
                                    extra=("slim", "slant")),
    "ostrell_p9": lambda: long_arm("ostrell_p9", "PATTERN 9  6.8 mm", 3, -0.306, 0.425, 0.532, 0.584),
    "ostrell_lr9": lambda: long_arm("ostrell_lr9", "LR-9  10.2 mm", 1, -0.330, 0.500, 0.885, 0.960, br=0.0098, mr=0.0170, mag=0.085,
                                    extra=("legs", "fluted")),
    "ostrell_sg8": lambda: long_arm("ostrell_sg8", "SG-8  8.6 mm", 1, -0.330, 0.520, 0.780, 0.850, br=0.0105, mr=0.0165,
                                    extra=("legs", "drum", "carry")),
}

if __name__ == "__main__":
    for gun in sys.argv[1:] or GUNS:
        GUNS[gun]()
