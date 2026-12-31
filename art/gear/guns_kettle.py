"""Kettle & Pike guns: Lever Six, Pocket Five and Twelve. Brass, walnut and blued steel, no power."""
import math
import sys

import bpy  # noqa: F401  first: it makes bmesh importable
import bmesh

from kit import Kit, smooth


def loft(k, stations, mat, sides=24, n=5, power=2.4):
    """Skin over ovals set along the barrel. stations: (y, middle height, half width, half height).
    power 2 is a true oval; higher is squarer."""
    rows = smooth(stations, n) if n else stations
    bm = bmesh.new()
    rings = []
    for y, zc, hx, hz in rows:
        ring = []
        for i in range(sides):
            c, s = math.cos(math.tau * i / sides), math.sin(math.tau * i / sides)
            ring.append(bm.verts.new((hx * math.copysign(abs(c) ** (2 / power), c), y, zc + hz * math.copysign(abs(s) ** (2 / power), s))))
        rings.append(ring)
    for a, b in zip(rings, rings[1:]):
        for i in range(sides):
            j = (i + 1) % sides
            bm.faces.new((a[i], a[j], b[j], b[i]))
    bm.faces.new(rings[0])
    bm.faces.new(rings[-1])
    ob = k._add(bm, mat, angle=50)
    ob["plain"] = True
    return ob


def ring(k, y0, y1, r_in, r_out, mat, at, sides=28, rot=(0, 0, 0)):
    e = min(0.0006, (y1 - y0) * 0.3)
    k.lathe_ring([(y0, r_in), (y0, r_out - e), (y0 + e, r_out), (y1 - e, r_out), (y1, r_out - e), (y1, r_in), (y0, r_in)], mat, at, rot, sides)


def butt(k, stations, end, mat="brass"):
    """Metal plate that follows the back of the stock."""
    y, zc, hx, hz = stations
    loft(k, [(end, zc, hx * 0.90, hz * 0.95), (end + 0.0015, zc, hx + 0.0006, hz + 0.0006), (y + 0.001, zc, hx + 0.0008, hz + 0.0008)], mat, 28, 0)
    for s in (1, -1):
        k.lathe(
            [(-0.0010, 0), (-0.0010, 0.0034), (0.0010, 0.0038), (0.0010, 0)], "steel", (0, end, zc + s * hz * 0.62), sides=16)


def inlay(k, outline, x, mat, line=0.0007):
    """Raised cord line round a panel on both sides."""
    for s in (1, -1):
        k.sweep([(s * x, y, z) for y, z in outline], line, mat, 6, closed=True, n=0)


def trigger(k, y, z, mat="blued", size=1.0):
    k.plate(smooth([(y - 0.005, z + 0.004), (y + 0.005, z + 0.004), (y + 0.0035, z - 0.008 * size), (y + 0.0065, z - 0.020 * size),
                    (y + 0.0030, z - 0.0225 * size), (y - 0.0015, z - 0.014 * size)], 3, closed=True), 0.0062, mat, 0.0010)


def hammer(k, y, z, x=0.0, w=0.0085, size=1.0, lean=0):
    """`lean` is degrees back from upright, for a hammer that must stay below the line of sight."""
    c, s = math.cos(math.radians(lean)), math.sin(math.radians(lean))
    p = lambda a, b: (y + (a * c - b * s) * size, z + (b * c + a * s) * size)
    k.plate(smooth([p(-0.007, -0.010), p(0.007, -0.010), p(0.008, 0.006), p(0.011, 0.020), p(0.007, 0.024), p(0.000, 0.022), p(-0.010, 0.027),
                    p(-0.017, 0.026), p(-0.009, 0.016), p(-0.007, 0.004)], 4, closed=True), w, "blued", 0.0012, x=x)
    for i in range(3):
        k.box((x, *p(-0.0145 + i * 0.003, 0.0268 - i * 0.0003)), (w * 0.9, 0.0012, 0.0012), "blued", 0.0003, segments=1)


def lever_six():
    k = Kit("kettle_lever")
    b = 0.054                    # bore
    tube = b - 0.0235            # magazine tube
    y0, y1, end = 0.062, 0.232, -0.272
    # Receiver: brass, humped over the bolt, stepping down to the barrel.
    top = [(y0, 0.064), (y0 + 0.010, 0.0720), (y0 + 0.045, 0.0755), (y0 + 0.105, 0.0755), (y0 + 0.135, 0.0730), (y1, 0.0715)]
    shell = [(y1, 0.0120)] + smooth(top[::-1], 5) + [(y0, 0.0100), (y0 + 0.030, 0.0040), (y0 + 0.130, 0.0040)]
    port = k.cut_box((0.012, 0.150, 0.0680), (0.020, 0.046, 0.0135))
    k.plate(shell, 0.0320, "brass", 0.0024, segments=3, cuts=[port, k.cut_box((0, y0 - 0.002, 0.0685), (0.0100, 0.050, 0.030))])
    panel = smooth([(y0 + 0.014, 0.018), (y0 + 0.060, 0.0115), (y0 + 0.125, 0.0125), (y1 - 0.012, 0.022), (y1 - 0.012, 0.050), (y0 + 0.110, 0.0565),
                    (y0 + 0.055, 0.0565), (y0 + 0.014, 0.050)], 4, closed=True)
    inlay(k, panel, 0.0161, "brass", 0.0008)
    k.screws([(y0 + 0.022, 0.0265), (y0 + 0.036, 0.0470), (y1 - 0.022, 0.0290), (y1 - 0.024, 0.0150)], 0.0160, r=0.0036, mat="blued")
    k.text("KETTLE & PIKE", (-0.0163, y0 + 0.088, 0.0430), 0.0110, "blued", -1, spacing=1.12)
    k.text("Vantry   No. 4417", (-0.0163, y0 + 0.088, 0.0290), 0.0062, "blued", -1, "BarlowCondensed-SemiBold.ttf", spacing=1.1)
    k.text("No. 4417", (0.0163, y0 + 0.050, 0.0205), 0.0062, "blued", 1, "BarlowCondensed-SemiBold.ttf", spacing=1.1)
    # Loading gate with its saddle ring, right side.
    k.plate(smooth([(0.150, 0.0225), (0.196, 0.0225), (0.202, 0.0310), (0.194, 0.0390), (0.152, 0.0390), (0.146, 0.0310)], 4, closed=True), 0.0022, "blued", 0.0008, x=0.0162)
    k.tube(0, 0.0065, 0.0036, "steel", (0.0155, y0 + 0.058, 0.0410), rot=(0, 0, -90), sides=16)
    k.sweep([(0.0205, y0 + 0.058 + 0.0100 * math.cos(math.tau * i / 14), 0.0310 + 0.0100 * math.sin(math.tau * i / 14)) for i in range(14)], 0.0013, "steel", 8,
            closed=True, n=0)
    with k.node("bolt", (0, 0.150, 0.068)):
        k.box((0.0040, 0.142, 0.0675), (0.0165, 0.080, 0.0115), "blued", 0.0014)
        k.box((0.0128, 0.160, 0.0690), (0.0016, 0.022, 0.0040), "steel", 0.0005)
    with k.node("hammer", (0, y0 + 0.012, 0.050)):
        hammer(k, y0 + 0.010, 0.0520, w=0.0086, size=0.72, lean=55)
    with k.node("trigger", (0, 0.098, 0.006)):
        trigger(k, 0.098, 0.006)
    # Lever: one flat bar, guard and hand loop together, leather round the loop.
    with k.node("lever", (0, 0.178, 0.004)):
        k.plate([(0.080, 0.0050), (0.186, 0.0050), (0.192, 0.0010), (0.186, -0.0030), (0.128, -0.0030), (0.120, -0.0008), (0.080, -0.0008)], 0.0120, "blued", 0.0012,
                holes=[[(0.090, -0.004), (0.108, -0.004), (0.108, 0.008), (0.090, 0.008)]])
        k.sweep([(0, 0.128, -0.0010), (0, 0.121, -0.0140), (0, 0.108, -0.0255), (0, 0.088, -0.0290), (0, 0.068, -0.0290), (0, 0.048, -0.0370), (0, 0.020, -0.0540),
                 (0, -0.012, -0.0650), (0, -0.040, -0.0640), (0, -0.057, -0.0530), (0, -0.057, -0.0420), (0, -0.040, -0.0330), (0, -0.012, -0.0220),
                 (0, 0.030, -0.0085), (0, 0.058, 0.0010), (0, 0.082, 0.0025)], 0.0030, "blued", 10, flat=1.9)
        wrap = [(0, 0.044, -0.0395), (0, 0.020, -0.0540), (0, -0.012, -0.0650), (0, -0.040, -0.0640), (0, -0.057, -0.0530), (0, -0.0575, -0.0440)]
        k.sweep(wrap, 0.0046, "leather", 12, flat=1.5, n=14, radii=[1.0, 1.16, 1.16, 1.0] * 15)
        k.screws([(0.178, 0.0010)], 0.0060, r=0.0034, mat="steel")
    # Stock with brass studs.
    st = [(y0 + 0.002, 0.0370, 0.0155, 0.0290), (0.040, 0.0300, 0.0150, 0.0245), (0.012, 0.0120, 0.0150, 0.0190), (-0.030, 0.0020, 0.0160, 0.0200),
          (-0.090, -0.0080, 0.0180, 0.0300), (-0.170, -0.0170, 0.0195, 0.0425), (end + 0.004, -0.0260, 0.0200, 0.0560)]
    loft(k, st, "walnut", 32)
    butt(k, st[-1], end)
    for i in range(5):
        for s in (1, -1):
            y = -0.110 - i * 0.026
            k.lathe([(-0.002, 0), (-0.002, 0.0040), (0.0004, 0.0036), (0.0018, 0.0018), (0.0021, 0)], "brass", (s * 0.0188, y, 0.0010 + i * 0.0002), (0, 0, -90 * s), 16)
    # Fore end, tube and bands.
    loft(k, [(y1 - 0.001, 0.0375, 0.0160, 0.0220), (y1 + 0.030, 0.0370, 0.0170, 0.0215), (y1 + 0.110, 0.0360, 0.0165, 0.0205), (y1 + 0.186, 0.0365, 0.0148, 0.0195)], "walnut", 32)
    loft(k, [(y1 + 0.184, 0.0368, 0.0154, 0.0200), (y1 + 0.196, 0.0368, 0.0154, 0.0200), (y1 + 0.201, 0.0380, 0.0130, 0.0180)], "brass", 32, 0)
    k.tube(y1, 0.640, 0.0084, "blued", (0, 0, tube), sides=24)
    k.lathe([(0.640, 0.0078), (0.642, 0.0096), (0.652, 0.0096), (0.656, 0.0070), (0.660, 0.0082), (0.664, 0.0060), (0.666, 0)], "brass", (0, 0, tube), sides=24)
    for y in (0.520, 0.612):
        k.box((0, y, (b + tube) / 2), (0.0060, 0.0090, 0.0120), "blued", 0.0010)
        ring(k, y - 0.0045, y + 0.0045, 0.0082, 0.0102, "blued", (0, 0, tube))
        ring(k, y - 0.0045, y + 0.0045, 0.0085, 0.0118, "blued", (0, 0, b))
        k.screws([(y, (b + tube) / 2)], 0.0030, r=0.0024, mat="steel")
    with k.node("std_barrel", (0, y1, b)):
        k.lathe([(y1 - 0.006, 0), (y1 - 0.006, 0.0125), (y1 + 0.004, 0.0125), (y1 + 0.008, 0.0112), (0.684, 0.0102), (0.684, 0)], "blued", (0, 0, b), (0, 22.5, 0), 8, 0.0008)
        k.text("KETTLE & PIKE   .44 LONG", (0, y1 + 0.075, b + 0.0104), 0.0062, "ink_pale", rot=(0, 0, -90), spacing=1.1)
    with k.node("std_muzzle", (0, 0.684, b)):
        k.lathe([(0.682, 0), (0.682, 0.0112), (0.6835, 0.0118), (0.6875, 0.0118), (0.6885, 0.0100), (0.6885, 0.0056), (0.676, 0.0056), (0.676, 0)], "brass", (0, 0, b), sides=28)
    with k.node("std_sight", (0, 0.27, b + 0.010)):
        k.plate([(0.300, b + 0.008), (0.338, b + 0.008), (0.338, b + 0.0105), (0.310, b + 0.0170), (0.304, b + 0.0265), (0.300, b + 0.0265)], 0.0120, "blued", 0.0006,
                cuts=[k.cut_box((0, 0.300, b + 0.0275), (0.0030, 0.030, 0.0060))])
        k.box((0, 0.668, b + 0.0100), (0.0070, 0.020, 0.0040), "blued", 0.0008)
        k.plate(smooth([(0.660, b + 0.010), (0.676, b + 0.010), (0.673, b + 0.0255), (0.667, b + 0.0260)], 3, closed=True), 0.0018, "blued", 0.0004)
        k.lathe([(0.6645, 0), (0.6645, 0.0015), (0.669, 0.0015), (0.669, 0)], "brass", (0, 0, b + 0.0257), sides=12)
    k.empty("mount_sight", (0, 0.120, 0.0755))
    k.empty("mount_muzzle", (0, 0.684, b))
    k.empty("mount_barrel", (0, y1, b))
    k.empty("muzzle", (0, 0.6885, b))
    k.empty("eject", (0.016, 0.150, 0.070))
    k.empty("hand_right", (0, 0, 0))
    k.empty("hand_left", (0, 0.330, 0.020))
    k.empty("eye", (0, -0.110, b + 0.0257))  # over the receiver and the hammer
    return k.export("guns")


def pocket_five():
    k = Kit("kettle_pocket")
    b, cz, cr = 0.062, 0.0495, 0.0190      # bore, cylinder axis and radius
    c0, c1 = 0.040, 0.080
    # Brass frame with a ribbed top strap. The window holds the cylinder.
    frame = [(0.088, 0.0290), (0.092, 0.0360), (0.092, 0.0700), (0.086, 0.0760), (0.030, 0.0760), (0.020, 0.0715), (0.012, 0.0560), (0.004, 0.0480),
             (0.000, 0.0360), (0.010, 0.0250), (0.040, 0.0235), (0.070, 0.0240)]
    k.plate(frame, 0.0185, "brass", 0.0020, segments=3, holes=[[(c0 - 0.0008, 0.0288), (c1 + 0.0008, 0.0288), (c1 + 0.0008, 0.0702), (c0 - 0.0008, 0.0702)]])
    k.box((0, 0.058, 0.0768), (0.0070, 0.056, 0.0030), "brass", 0.0008, cuts=[k.cut_box((0, 0.058, 0.0790), (0.0024, 0.080, 0.0034))])
    # Recoil shields either side, behind the cylinder.
    k.lathe([(c0 - 0.0100, 0.0125), (c0 - 0.0060, 0.0178), (c0 - 0.0010, 0.0185), (c0 - 0.0010, 0)], "brass", (0, 0, cz), sides=32)
    k.plate(smooth([(0.029, 0.041), (0.037, 0.041), (0.038, 0.050), (0.036, 0.058), (0.029, 0.058)], 3, closed=True), 0.0040, "blued", 0.0010, x=0.0168)
    k.screws([(0.016, 0.0400), (0.024, 0.0300), (0.086, 0.0480)], 0.0092, r=0.0030, mat="blued")
    k.text("K&P", (-0.0095, 0.0200, 0.0475), 0.0070, "blued", -1, spacing=1.1)
    with k.node("cylinder", (0, (c0 + c1) / 2, cz)):
        cuts = []
        for i in range(5):
            a = math.radians(90 + 72 * i)
            cuts.append(k.cut_tube(c1 - 0.006, c1 + 0.010, 0.0056, (0.0125 * math.cos(a), 0, cz + 0.0125 * math.sin(a))))
            f = a + math.radians(36)
            cuts.append(k.cut_tube(c0 + 0.016, c1 + 0.010, 0.0062, (0.0225 * math.cos(f), 0, cz + 0.0225 * math.sin(f))))
        k.lathe([(c0, 0), (c0, cr - 0.0008), (c0 + 0.0008, cr), (c1 - 0.002, cr), (c1, cr - 0.002), (c1, 0)], "blued", (0, 0, cz), sides=40, cuts=cuts)
        for i in range(5):
            a = math.radians(90 + 72 * i)
            k.box((cr * math.cos(a), c0 + 0.0075, cz + cr * math.sin(a)), (0.0012, 0.0055, 0.0034), "bore", 0.0003, rot=(0, -math.degrees(a), 0), segments=1)
            k.lathe([(c1 - 0.0085, 0.0052), (c1 - 0.0050, 0.0040), (c1 - 0.0030, 0.0015), (c1 - 0.0028, 0)], "steel", (0.0125 * math.cos(a), 0, cz + 0.0125 * math.sin(a)), sides=14)
        k.tube(c1, c1 + 0.0012, 0.0050, "steel", (0, 0, cz), sides=16)
    # Six-sided barrel over a full-length lug that hides the ejector rod.
    k.lathe([(0.088, 0), (0.088, 0.0112), (0.0915, 0.0112), (0.0940, 0.0100), (0.1700, 0.0096), (0.1710, 0.0086), (0.1710, 0.0056), (0.1580, 0.0056), (0.1580, 0)],
            "blued", (0, 0, b), (0, 30, 0), 6, 0.0009)
    k.plate(smooth([(0.090, 0.056), (0.090, 0.0425), (0.120, 0.0425), (0.150, 0.0460), (0.160, 0.0540), (0.160, 0.0580)], 3, closed=True), 0.0105, "blued", 0.0022, segments=3)
    k.tube(0.138, 0.160, 0.0022, "steel", (0, 0, 0.0465), sides=12)
    k.lathe([(0.157, 0), (0.157, 0.0042), (0.162, 0.0042), (0.163, 0.0030), (0.163, 0)], "brass", (0, 0, 0.0465), sides=16)
    k.text(".44 LONG", (-0.0088, 0.1280, b), 0.0055, "ink_pale", -1, "BarlowCondensed-SemiBold.ttf", spacing=1.1)
    k.plate(smooth([(0.150, b + 0.0070), (0.168, b + 0.0070), (0.167, b + 0.0130), (0.162, b + 0.0165), (0.157, b + 0.0130)], 3, closed=True), 0.0022, "blued", 0.0005)
    k.lathe([(0.1605, 0), (0.1605, 0.0013), (0.1640, 0.0013), (0.1640, 0)], "brass", (0, 0, b + 0.0158), sides=12)
    # Guard, trigger, hammer.
    k.sweep([(0, 0.073, 0.0260), (0, 0.075, 0.0120), (0, 0.064, 0.0005), (0, 0.044, -0.0010), (0, 0.027, 0.0060), (0, 0.0150, 0.0200), (0, 0.0110, 0.0280)], 0.0023, "brass", 10, flat=1.9)
    with k.node("trigger", (0, 0.045, 0.024)):
        trigger(k, 0.045, 0.024, size=0.85)
    with k.node("hammer", (0, 0.014, 0.052)):
        hammer(k, 0.0120, 0.0600, w=0.0075, size=0.76)
    # Grip: brass strap round two walnut cheeks, curling to a round foot.
    out = smooth([(0.0060, 0.0290), (0.0100, 0.0140), (0.0040, -0.0060), (-0.0020, -0.0240), (-0.0040, -0.0400), (-0.0140, -0.0500), (-0.0320, -0.0480),
                  (-0.0430, -0.0360), (-0.0380, -0.0160), (-0.0270, 0.0060), (-0.0180, 0.0260), (-0.0100, 0.0420), (0.0020, 0.0480)], 4, closed=True)
    k.plate(out, 0.0130, "brass", 0.0020, segments=3)
    with k.node("std_handle"):
        inner = smooth([(0.0030, 0.0260), (0.0070, 0.0130), (0.0010, -0.0060), (-0.0050, -0.0250), (-0.0070, -0.0390), (-0.0150, -0.0465), (-0.0300, -0.0445),
                        (-0.0390, -0.0345), (-0.0345, -0.0160), (-0.0235, 0.0060), (-0.0140, 0.0240), (-0.0060, 0.0340)], 4, closed=True)
        for s in (1, -1):
            k.plate(inner, 0.0120, "walnut", 0.0052, x=s * 0.0095, segments=4)
            k.lathe([(0, 0), (0, 0.0062), (0.0008, 0.0062), (0.0012, 0.0050), (0.0012, 0)], "brass", (s * 0.0153, -0.0130, -0.0060), (0, 0, -90 * s), 20)
            k.screw((s * 0.0163, -0.0130, -0.0060), r=0.0030, side=s, mat="blued")
    k.sweep([(0.0085 * math.cos(math.tau * i / 14), -0.0300 - 0.002, -0.0560 + 0.0085 * math.sin(math.tau * i / 14)) for i in range(14)], 0.0013, "steel", 8, closed=True, n=0)
    k.tube(-0.0040, 0.0060, 0.0030, "steel", (0, -0.0310, -0.0480), rot=(90, 0, 0), sides=12)
    k.empty("mount_handle", (0, 0, 0))
    k.empty("muzzle", (0, 0.171, b))
    k.empty("eject", (0.017, c0, 0.050))
    k.empty("hand_right", (0, 0, 0))
    k.empty("hand_left", (0, 0.004, -0.012))
    k.empty("eye", (0, -0.36, b + 0.0165))
    return k.export("guns")


def twelve():
    k = Kit("kettle_twelve")
    b, sx, r = 0.050, 0.0118, 0.0112
    a0, face, end, tip = 0.040, 0.112, -0.300, 0.736
    # Brass action: rounded side bars ahead of a standing face, blued straps.
    side = smooth([(a0, 0.0100), (0.070, 0.0060), (0.110, 0.0060), (0.150, 0.0100), (0.172, 0.0220), (0.168, 0.0330), (0.150, 0.0370), (0.118, 0.0400),
                   (face, 0.0480), (face - 0.004, 0.0600), (0.092, 0.0600), (0.066, 0.0520), (a0, 0.0420)], 3, closed=True)
    k.plate(side, 0.0400, "brass", 0.0030, segments=3, cuts=[k.cut_box((0, 0.160, 0.0500), (0.0310, 0.092, 0.046))])
    for s in (1, -1):
        k.lathe([(-0.0200, 0), (-0.0200, 0.0132), (0, 0.0136), (0, 0)], "brass", (s * sx, face, b), sides=24)
        plate = smooth([(0.050, 0.0220), (0.075, 0.0125), (0.110, 0.0125), (0.128, 0.0220), (0.112, 0.0330), (0.086, 0.0420), (0.060, 0.0360)], 4, closed=True)
        k.plate(plate, 0.0024, "blued", 0.0008, x=s * 0.0205)
        k.sweep([(s * 0.0219, y, z) for y, z in smooth([(0.055, 0.0230), (0.077, 0.0155), (0.108, 0.0155), (0.121, 0.0220), (0.108, 0.0300), (0.086, 0.0375), (0.063, 0.0335)], 4, closed=True)],
                0.0005, "brass", 6, closed=True, n=0)
        k.text("KETTLE & PIKE", (s * 0.0218, 0.088, 0.0230), 0.0056, "brass", s, spacing=1.05)
        k.tube(0, 0.0018, 0.0062, "steel", (s * 0.0195, 0.150, 0.0220), rot=(0, 0, -90 * s), sides=20)
        k.screw((s * 0.0213, 0.150, 0.0220), r=0.0040, side=s, mat="blued")
    # Two outside hammers on one axle line.
    with k.node("hammer", (0, 0.078, 0.036)):
        for s in (1, -1):
            hammer(k, 0.0780, 0.0480, x=s * 0.0250, w=0.0070, size=1.0)
            k.lathe([(0, 0.0075), (0.0070, 0.0070), (0.0085, 0.0045), (0.0085, 0)], "blued", (s * 0.0200, 0.0780, 0.0380), (0, 0, -90 * s), 20)
    for s in (1, -1):  # strikers the hammers fall on
        k.lathe([(-0.016, 0), (-0.016, 0.0042), (-0.002, 0.0042), (0, 0.0028), (0, 0)], "steel", (s * 0.0200, face - 0.008, 0.0625), (0, 0, -s * 12), 14)
    # Thumb lever on top opens the barrels.
    with k.node("lever", (0, 0.086, 0.0610)):
        k.lathe([(-0.003, 0), (-0.003, 0.0078), (0.0030, 0.0074), (0.0045, 0.0050), (0.0045, 0)], "blued", (0, 0.086, 0.0610), (90, 0, 0), 20)
        k.box((0, 0.062, 0.0625), (0.0070, 0.040, 0.0040), "blued", 0.0014, rot=(9, 0, 0))
        k.lathe([(-0.0065, 0), (-0.0065, 0.0042), (0.0065, 0.0042), (0.0065, 0)], "blued", (0, 0.043, 0.0605), (0, 0, 90), 14)
    with k.node("trigger", (0, 0.070, 0.008)):
        trigger(k, 0.056, 0.0080, "blued", 0.9)
        trigger(k, 0.078, 0.0080, "blued", 0.9)
    k.sweep([(0, 0.112, 0.0070), (0, 0.108, -0.0100), (0, 0.092, -0.0210), (0, 0.066, -0.0230), (0, 0.044, -0.0180), (0, 0.030, -0.0100), (0, 0.004, -0.0125), (0, -0.030, -0.0195)],
            0.0024, "blued", 10, flat=2.0)
    # Straight-wristed stock.
    st = [(a0 + 0.004, 0.0265, 0.0185, 0.0180), (0.018, 0.0150, 0.0165, 0.0185), (-0.012, 0.0045, 0.0155, 0.0180), (-0.050, -0.0060, 0.0165, 0.0220),
          (-0.120, -0.0190, 0.0190, 0.0360), (-0.210, -0.0320, 0.0205, 0.0500), (end + 0.004, -0.0420, 0.0210, 0.0620)]
    loft(k, st, "walnut", 32)
    butt(k, st[-1], end)
    k.box((0, 0.022, 0.0330), (0.0090, 0.060, 0.0030), "brass", 0.0010, rot=(19, 0, 0))
    # Shell loops of leather laced to the stock.
    loft(k, [(-0.232, -0.0345, 0.0222, 0.0550), (-0.228, -0.0340, 0.0228, 0.0550), (-0.170, -0.0264, 0.0218, 0.0462), (-0.166, -0.0258, 0.0212, 0.0452)], "leather", 32, 0)
    for i in range(4):
        y = -0.221 + i * 0.0150
        z = -0.0300 + i * 0.0020
        x = 0.0290
        k.tube(-0.030, 0.026, 0.0062, "warn_red", (x, y, z), rot=(90, 0, 0), sides=16)["plain"] = True
        k.tube(-0.039, -0.029, 0.0066, "brass", (x, y, z), rot=(90, 0, 0), sides=16)
        ring(k, -0.012, 0.008, 0.0060, 0.0078, "leather", (x, y, z), 16, (90, 0, 0))
    # Everything ahead of the hinge tips down together.
    with k.node("barrels", (0, 0.150, 0.022)):
        for s in (1, -1):
            k.lathe([(face + 0.0005, 0), (face + 0.0005, r + 0.0022), (face + 0.060, r + 0.0018), (face + 0.200, r), (tip, r - 0.0012), (tip, 0.0088), (tip - 0.030, 0.0088),
                     (tip - 0.030, 0)], "blued", (s * sx, 0, b), sides=28)
        k.plate([(face + 0.0005, b + 0.0080), (tip - 0.004, b + 0.0060), (tip - 0.004, b + 0.0105), (face + 0.0005, b + 0.0138)], 0.0068, "blued", 0.0008)
        k.plate([(face + 0.001, b - 0.0080), (tip - 0.004, b - 0.0060), (tip - 0.004, b - 0.0085), (face + 0.200, b - 0.0100), (face + 0.080, b - 0.0250), (face + 0.001, b - 0.0250)],
                0.0200, "blued", 0.0010)
        k.text("KETTLE & PIKE  VANTRY", (sx, face + 0.110, b + r + 0.0012), 0.0058, "ink_pale", rot=(0, 0, -90), spacing=1.1)
        k.lathe([(tip - 0.016, 0), (tip - 0.016, 0.0016), (tip - 0.010, 0.0016), (tip - 0.010, 0)], "brass", (0, 0, b + 0.0118), sides=14)
        loft(k, [(0.1735, 0.0290, 0.0190, 0.0150), (0.200, 0.0300, 0.0205, 0.0160), (0.300, 0.0330, 0.0215, 0.0155), (0.390, 0.0370, 0.0185, 0.0110), (0.404, 0.0385, 0.0150, 0.0085)], "walnut", 32)
        loft(k, [(0.401, 0.0385, 0.0160, 0.0094), (0.411, 0.0385, 0.0155, 0.0090), (0.416, 0.0390, 0.0120, 0.0070)], "brass", 28, 0)
        for s in (1, -1):
            k.lathe([(0, 0.0060), (0.0010, 0.0060), (0.0016, 0.0050), (0.0016, 0)], "brass", (s * 0.0209, 0.280, 0.0325), (0, 0, -90 * s), 20)
        k.empty("mount_muzzle", (0, tip, b))
        k.empty("muzzle", (0, tip + 0.004, b))
        k.empty("hand_left", (0, 0.300, 0.020))
        with k.node("std_muzzle", (0, tip, b), "barrels"):
            for s in (1, -1):
                ring(k, tip - 0.0050, tip + 0.0040, 0.0086, r + 0.0008, "brass", (s * sx, 0, b))
    k.empty("eject", (0, face, b))
    k.empty("hand_right", (0, 0, 0))
    k.empty("eye", (0, -0.150, b + 0.0175))  # clear of the thumb lever
    return k.export("guns")


GUNS = {"kettle_lever": lever_six, "kettle_pocket": pocket_five, "kettle_twelve": twelve}

if __name__ == "__main__":
    for gun in sys.argv[1:] or GUNS:
        GUNS[gun]()
