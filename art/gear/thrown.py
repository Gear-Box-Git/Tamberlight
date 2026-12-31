"""Thrown things (GUN-012) and hand blades (GUN-013).

Thrown things: origin at the centre, top along +Z. `pin` or `cap` comes away before the throw.
Blades: origin at the middle of the grip, blade along +Y, edge down (-Z), `tip` at the point.
"""
import math
import sys

from kit import Kit, arc, rounded, slot, smooth

CONDENSED = "BarlowCondensed-SemiBold.ttf"
UP = (90, 0, 0)   # turns a lathe so its length runs along +Z


def around(count, start=0.0):
    for i in range(count):
        a = math.tau * i / count + start
        yield math.cos(a), math.sin(a), math.degrees(a)


def bend(ob, r):
    """Roll something built flat at x = r, facing +X, round a can of radius r."""
    for v in ob.data.vertices:
        out, a = abs(v.co.x), v.co.y / r
        side = math.copysign(1, v.co.x)
        v.co.x, v.co.y = side * out * math.cos(a), out * math.sin(a)


def label(k, side, r, width, z0, z1, mat):
    """Paper label wrapped on a can."""
    import bmesh
    bm = bmesh.new()
    rows = [[bm.verts.new((side * x, width * (i / 10 - 0.5), z)) for x, z in ((r - 0.001, z0), (r, z0), (r, z1), (r - 0.001, z1))] for i in range(11)]
    for a, b in zip(rows, rows[1:]):
        for i in range(4):
            bm.faces.new((a[i], a[(i + 1) % 4], b[(i + 1) % 4], b[i]))
    bm.faces.new(rows[0])
    bm.faces.new(rows[-1][::-1])
    bend(k._add(bm, mat), r)


def marks(k):
    k.empty("hand_right", (0, 0, 0))


# ---- thrown --------------------------------------------------------------
def ostrell_frag():
    """Eight-sided can of plates, sharp and grey."""
    k = Kit("ostrell_frag")
    k.lathe([(-0.040, 0), (-0.040, 0.024), (-0.034, 0.030), (0.026, 0.030), (0.034, 0.022), (0.034, 0)], "ostrell_dark", (0, 0, 0), UP, 8, 0.0012)
    for c, s, a in around(8, math.tau / 16):
        for z in (-0.0235, -0.0040, 0.0155):
            k.box((c * 0.0282, s * 0.0282, z), (0.0050, 0.0195, 0.0165), "ostrell_grey", 0.0014, (0, 0, a))
    k.lathe([(0.033, 0), (0.033, 0.0150), (0.044, 0.0150), (0.046, 0.0135), (0.046, 0)], "ostrell_dark", (0, 0, 0), UP, 24)
    k.lathe_ring([(0.036, 0.0148), (0.036, 0.0158), (0.040, 0.0158), (0.040, 0.0148), (0.036, 0.0148)], "warn_red", (0, 0, 0), UP, 24)
    k.text("FRAG 2", (0.0308 * math.cos(math.pi / 8), 0.0308 * math.sin(math.pi / 8), -0.0040), 0.0050, "ink_pale", 1, rot=(90, 0, 112.5), spacing=1.05)
    # Flat spoon lever down one side.
    with k.node("lever", (0, -0.012, 0.047)):
        k.box((0, -0.006, 0.0478), (0.012, 0.034, 0.0030), "steel", 0.0010)
        k.box((0, -0.0300, 0.0385), (0.012, 0.0030, 0.022), "steel", 0.0010, (-28, 0, 0))
        k.box((0, -0.0352, 0.0040), (0.012, 0.0026, 0.052), "steel", 0.0010)
    for s in (1, -1):
        k.box((s * 0.0075, -0.0060, 0.0480), (0.0025, 0.014, 0.0100), "ostrell_dark", 0.0008)
    with k.node("pin", (0.012, -0.0060, 0.0505)):
        k.tube(-0.013, 0.013, 0.0013, "steel", (0, -0.0060, 0.0510), rot=(0, 0, -90), sides=10, edge=0.0003)
        k.lathe_ring([(-0.0010, 0.0092), (-0.0010, 0.0114), (0.0010, 0.0114), (0.0010, 0.0092), (-0.0010, 0.0092)], "steel", (0.0225, -0.0060, 0.0510), (0, 0, 0), 28)
    marks(k)
    return k.export("thrown")


def ostrell_flash():
    """Tall pierced tube: the light gets out through the holes."""
    k = Kit("ostrell_flash")
    cuts = []
    for row, z in enumerate((-0.030, -0.010, 0.010, 0.030)):
        for c, s, a in around(4, (row % 2) * math.pi / 4):
            cuts.append(k.cut_tube(-0.012, 0.012, 0.0070, (c * 0.022, s * 0.022, z), (0, 0, a - 90), 18))
    wall = [(-0.046 + 0.0045 * i, 0.0215) for i in range(21)]
    k.lathe_ring(wall + [(y, 0.0195) for y, _ in wall[::-1]] + wall[:1], "ostrell_grey", (0, 0, 0), UP, 32, cuts)
    k.lathe([(-0.044, 0), (-0.044, 0.0130), (0.044, 0.0130), (0.044, 0)], "ink_pale", (0, 0, 0), UP, 24)
    for z0, z1 in ((-0.053, -0.043), (0.041, 0.051)):
        k.lathe([(z0, 0), (z0, 0.0235), (z0 + 0.0015, 0.0250), (z1 - 0.0015, 0.0250), (z1, 0.0235), (z1, 0)], "ostrell_dark", (0, 0, 0), UP, 6, 0.0012)
    k.lathe([(0.050, 0), (0.050, 0.0110), (0.059, 0.0110), (0.061, 0.0095), (0.061, 0)], "ostrell_dark", (0, 0, 0), UP, 24)
    k.lathe_ring([(0.052, 0.0108), (0.052, 0.0118), (0.056, 0.0118), (0.056, 0.0108), (0.052, 0.0108)], "volt_yellow", (0, 0, 0), UP, 24)
    with k.node("lever", (0, -0.010, 0.061)):
        k.box((0, -0.0100, 0.0625), (0.0110, 0.036, 0.0028), "steel", 0.0009)
        k.box((0, -0.0290, 0.0460), (0.0110, 0.0026, 0.034), "steel", 0.0009, (-3, 0, 0))
        k.box((0, -0.0275, 0.0060), (0.0110, 0.0026, 0.050), "steel", 0.0009, (2, 0, 0))
    for s in (1, -1):
        k.box((s * 0.0068, 0.0000, 0.0625), (0.0022, 0.012, 0.0085), "ostrell_dark", 0.0007)
    with k.node("pin", (0.010, 0, 0.065)):
        k.tube(-0.012, 0.012, 0.0012, "steel", (0, 0, 0.0652), rot=(0, 0, -90), sides=10, edge=0.0003)
        k.lathe_ring([(-0.0010, 0.0088), (-0.0010, 0.0108), (0.0010, 0.0108), (0.0010, 0.0088), (-0.0010, 0.0088)], "steel", (0.0210, 0, 0.0652), (0, 0, 0), 28)
    marks(k)
    return k.export("thrown")


def dray_smoke():
    """A plain tin with a big label and a pull cap, sold by the box."""
    k = Kit("dray_smoke")
    k.lathe([(-0.056, 0), (-0.056, 0.0265), (-0.0545, 0.0285), (-0.052, 0.0285), (-0.051, 0.0270), (0.040, 0.0270), (0.041, 0.0285), (0.0435, 0.0285), (0.045, 0.0265),
             (0.045, 0)], "dray_white", (0, 0, 0), UP, 40)
    k.lathe_ring([(-0.034, 0.0268), (-0.034, 0.0274), (0.016, 0.0274), (0.016, 0.0268), (-0.034, 0.0268)], "dray_green", (0, 0, 0), UP, 40)
    for s in (1, -1):
        bend(k.text("SMOKE", (s * 0.0276, 0, -0.004), 0.0130, "dray_white", s, spacing=1.05), 0.0276)
        bend(k.text("25 s", (s * 0.0276, 0, -0.018), 0.0085, "dray_white", s), 0.0276)
        bend(k.text("DRAY & SONS", (s * 0.0272, 0, 0.0275), 0.0060, "dray_green", s, spacing=1.1), 0.0272)
    bend(k.text("Not indoors. We mean it.", (0.0272, 0, -0.042), 0.0050, "ink", 1, font=CONDENSED), 0.0272)
    for c, s, a in around(6):
        k.tube(0, 0.0014, 0.0034, "bore", (c * 0.0185, s * 0.0185, 0.0442), rot=UP, sides=14, edge=0.0003)
    with k.node("cap", (0, 0, 0.046)):
        k.lathe([(0.0448, 0), (0.0448, 0.0120), (0.0540, 0.0120), (0.0565, 0.0100), (0.0565, 0)], "dray_orange", (0, 0, 0), UP, 28)
        for c, s, a in around(12):
            k.box((c * 0.0120, s * 0.0120, 0.0492), (0.0018, 0.0030, 0.0076), "dray_orange", 0.0006, (0, 0, a))
        k.sweep([(-0.0085, 0, 0.0555), (-0.0105, 0, 0.0640), (0, 0, 0.0715), (0.0105, 0, 0.0640), (0.0085, 0, 0.0555)], 0.0020, "dray_orange", 10, flat=1.7)
    marks(k)
    return k.export("thrown")


def halloran_pulse():
    """Copper ring between two black cups."""
    k = Kit("halloran_pulse")
    for i in range(6):
        k.lathe_ring([(-0.0100 + i * 0.0034 + d, r) for d, r in ((0, 0.0220), (0.0004, 0.0268), (0.0017, 0.0285), (0.0030, 0.0268), (0.0034, 0.0220), (0, 0.0220))],
                     "coil", (0, 0, 0), UP, 36)
    for side in (1, -1):
        prof = [(0.0100, 0), (0.0100, 0.0300), (0.0116, 0.0315), (0.0200, 0.0310), (0.0290, 0.0250), (0.0335, 0.0150), (0.0340, 0)]
        k.lathe([(side * y, r) for y, r in prof], "volt_black", (0, 0, 0), UP, 36)
        for c, s, a in around(3, 0.3):
            k.box((c * 0.0305, s * 0.0305, side * 0.0155), (0.0050, 0.0120, 0.0080), "volt_alloy", 0.0014, (0, 0, a))
    for c, s, a in around(3, 0.3):
        k.box((c * 0.0305, s * 0.0305, 0), (0.0034, 0.0075, 0.0260), "volt_alloy", 0.0010, (0, 0, a))
        k.lathe([(0, 0), (0, 0.0024), (0.0012, 0.0024), (0.0016, 0.0016), (0.0016, 0)], "steel", (c * 0.0320, s * 0.0320, 0), (0, 0, a - 90), 6)
    k.lathe_ring([(0.0250, 0.0272), (0.0250, 0.0288), (0.0280, 0.0268), (0.0280, 0.0250), (0.0250, 0.0272)], "volt_red", (0, 0, 0), UP, 36)
    for c, s, a in around(4, 0.8):
        k.box((c * 0.0195, s * 0.0195, 0.0316), (0.0050, 0.0018, 0.0012), "readout", 0, (0, 27, a))
    k.lathe([(0.0330, 0), (0.0330, 0.0098), (0.0390, 0.0098), (0.0390, 0)], "volt_alloy", (0, 0, 0), UP, 24)
    with k.node("cap", (0, 0, 0.039)):
        k.lathe([(0.0392, 0), (0.0392, 0.0112), (0.0440, 0.0112), (0.0455, 0.0098), (0.0455, 0)], "volt_yellow", (0, 0, 0), UP, 6, 0.0010)
        k.box((0, 0, 0.0480), (0.0040, 0.0170, 0.0060), "volt_yellow", 0.0014)
    marks(k)
    return k.export("thrown")


def harrow_foam():
    """Pressure bottle in a yellow guard: throw, wait, and the door is a wall."""
    k = Kit("harrow_foam")
    prof = [(-0.062, 0), (-0.062, 0.0150)] + [(-0.036 - 0.026 * math.sin(math.radians(a)), 0.0300 * math.cos(math.radians(a))) for a in (55, 40, 25, 10)]
    prof += [(-0.036, 0.0300), (0.028, 0.0300)] + [(0.028 + 0.026 * math.sin(math.radians(a)), 0.0300 * math.cos(math.radians(a))) for a in (15, 30, 45, 60)] + [(0.054, 0.0130), (0.054, 0)]
    k.lathe(prof, "harrow_grey", (0, 0, 0), UP, 36)
    for z in (-0.040, 0.026):
        k.lathe_ring([(z, 0.0296), (z, 0.0350), (z + 0.0080, 0.0350), (z + 0.0080, 0.0296), (z, 0.0296)], "harrow_yellow", (0, 0, 0), UP, 36)
    for c, s, a in around(4, math.pi / 4):
        k.box((c * 0.0350, s * 0.0350, -0.0030), (0.0050, 0.0110, 0.0780), "harrow_yellow", 0.0014, (0, 0, a))
        for z in (-0.036, 0.030):
            k.lathe([(0, 0), (0, 0.0036), (0.0024, 0.0036), (0.0030, 0.0028), (0.0030, 0)], "steel", (c * 0.0372, s * 0.0372, z), (0, 0, a - 90), 6)
    for s in (1, -1):
        label(k, s, 0.0304, 0.028, -0.025, 0.015, "paper")
        bend(k.text("FOAM", (s * 0.0305, 0, 0.0070), 0.0098, "warn_red", s, spacing=1.05), 0.0305)
        bend(k.text("Seals a doorway", (s * 0.0305, 0, -0.0050), 0.0050, "ink", s, font=CONDENSED), 0.0305)
        bend(k.text("HARROW", (s * 0.0305, 0, -0.0170), 0.0050, "ink", s, spacing=1.2), 0.0305)
    k.lathe([(0.052, 0), (0.052, 0.0130), (0.060, 0.0130), (0.060, 0)], "brass", (0, 0, 0), UP, 6, 0.0008)
    k.lathe([(0.058, 0), (0.058, 0.0085), (0.070, 0.0085), (0.072, 0.0070), (0.072, 0)], "steel", (0, 0, 0), UP, 20)
    for c, s, a in around(3):
        k.tube(0.006, 0.0165, 0.0030, "brass", (0, 0, 0.0650), rot=(0, 0, a), inner=0.0016, depth=0.004, sides=12)
    with k.node("pin", (0, 0, 0.076)):
        k.lathe([(0.0715, 0), (0.0715, 0.0050), (0.0760, 0.0050), (0.0760, 0)], "warn_red", (0, 0, 0), UP, 16)
        k.lathe_ring([(-0.0020, 0.0088), (-0.0020, 0.0122), (0.0020, 0.0122), (0.0020, 0.0088), (-0.0020, 0.0088)], "warn_red", (0, 0, 0.0858), (0, 0, 0), 28)
    marks(k)
    return k.export("thrown")


def dray_sticky_light():
    """Lamp puck with three rubber feet that grip anything they touch."""
    k = Kit("dray_sticky_light")
    k.lathe([(-0.016, 0), (-0.016, 0.0370), (-0.013, 0.0400), (0.004, 0.0400), (0.008, 0.0370), (0.008, 0)], "dray_white", (0, 0, 0), UP, 40)
    k.lathe_ring([(-0.0095, 0.0398), (-0.0095, 0.0406), (-0.0025, 0.0406), (-0.0025, 0.0398), (-0.0095, 0.0398)], "dray_green", (0, 0, 0), UP, 40)
    k.lathe_ring([(0.0065, 0.0265), (0.0065, 0.0340), (0.0125, 0.0320), (0.0125, 0.0265), (0.0065, 0.0265)], "dray_grey", (0, 0, 0), UP, 36)
    k.lathe([(0.0070, 0.0268), (0.0130, 0.0235), (0.0165, 0.0150), (0.0178, 0)], "lamp", (0, 0, 0), UP, 28)
    for c, s, a in around(6):   # wire guard
        k.sweep([(c * 0.0300, s * 0.0300, 0.0115), (c * 0.0245, s * 0.0245, 0.0185), (c * 0.0085, s * 0.0085, 0.0215)], 0.0013, "steel", 8, n=5)
    k.lathe_ring([(0.0202, 0.0072), (0.0202, 0.0096), (0.0226, 0.0096), (0.0226, 0.0072), (0.0202, 0.0072)], "steel", (0, 0, 0), UP, 24)
    for c, s, a in around(3, math.pi / 6):
        k.box((c * 0.0420, s * 0.0420, -0.0040), (0.0120, 0.0150, 0.0090), "dray_grey", 0.0024, (0, 0, a))
        k.lathe([(-0.0220, 0), (-0.0220, 0.0100), (-0.0190, 0.0105), (-0.0130, 0.0060), (-0.0060, 0.0050), (-0.0060, 0)], "rubber", (c * 0.0430, s * 0.0430, 0), UP, 20)
    k.box((0.0400, 0, -0.0060), (0.0030, 0.0140, 0.0050), "dray_orange", 0.0012)
    bend(k.text("DRAY & SONS", (-0.0407, 0, -0.0060), 0.0050, "dray_white", -1, spacing=1.05), 0.0407)
    # Peel-off cover for the sticky feet.
    with k.node("cap", (0, 0, -0.022)):
        k.lathe([(-0.0245, 0), (-0.0245, 0.0540), (-0.0222, 0.0540), (-0.0222, 0)], "paper", (0, 0, 0), UP, 40)
        k.box((0, 0.0580, -0.0233), (0.0180, 0.0140, 0.0016), "dray_orange", 0.0006)
    marks(k)
    return k.export("thrown")


# ---- blades --------------------------------------------------------------


def ground_blade(k, upper, lower, grind, thick, mat, edge_mat):
    """Two-part blade: flat body above the grind line, wedge below it. Lists run from guard to tip, same length."""
    import bmesh
    h = thick / 2
    bm = bmesh.new()
    rows = []
    for (y, zu), (_, zg), (_, zl) in zip(upper, grind, lower):
        t = h if y < upper[-1][0] - 1e-6 else h * 0.15
        rows.append([bm.verts.new((x, y, z)) for x, z in ((t * 0.55, zu), (t, zu - 0.0012), (t, zg), (0.00025, zl), (-0.00025, zl), (-t, zg), (-t, zu - 0.0012), (-t * 0.55, zu))])
    for a, b in zip(rows, rows[1:]):
        for i in range(8):
            j = (i + 1) % 8
            bm.faces.new((a[i], a[j], b[j], b[i])).material_index = 1 if i in (2, 3, 4) else 0
    bm.faces.new(rows[0])
    bm.faces.new(rows[-1][::-1])
    ob = k._add(bm, mat, angle=12)
    import bpy
    ob.data.materials.append(bpy.data.materials.get(edge_mat) or bpy.data.materials.new(edge_mat))
    ob["plain"] = True
    return ob


def curve(f, y0, y1, n):
    return [(y0 + (y1 - y0) * i / n, f(i / n)) for i in range(n + 1)]


def kettle_knife():
    """A sheep-country working knife: brass, walnut and a long belly."""
    k = Kit("kettle_knife")
    n = 18
    y0, y1 = 0.066, 0.226
    up = curve(lambda t: 0.0135 - 0.0165 * max(0, (t - 0.55) / 0.45) ** 1.7, y0, y1, n)
    lo = curve(lambda t: -0.0155 - 0.0035 * math.sin(math.pi * min(1, t * 1.15)) + 0.0125 * max(0, (t - 0.55) / 0.45) ** 2.2, y0, y1, n)
    gr = [(u[0], l[1] + (u[1] - l[1]) * 0.52) for u, l in zip(up, lo)]
    ground_blade(k, up, lo, gr, 0.0040, "steel", "milled")
    k.text("KETTLE & PIKE", (0.0021, 0.112, 0.0070), 0.0056, "ink", 1, spacing=1.12, depth=0.00015)
    # Finger-grooved walnut on a full tang, pinned with brass.
    grip = smooth([(-0.058, 0.0125), (-0.020, 0.0150), (0.025, 0.0130), (0.056, 0.0130), (0.056, -0.0120), (0.040, -0.0135), (0.026, -0.0095), (0.008, -0.0140),
                   (-0.010, -0.0100), (-0.030, -0.0145), (-0.048, -0.0125), (-0.064, -0.0185), (-0.070, -0.0060)], 5, closed=True)
    k.plate(grip, 0.0230, "walnut", 0.0062, segments=4)
    k.plate([(y, z) for y, z in smooth([(-0.066, 0.0118), (-0.020, 0.0156), (0.025, 0.0136), (0.058, 0.0136), (0.058, 0.0100), (-0.020, 0.0110), (-0.066, 0.0080)], 4, closed=True)], 0.0040, "steel", 0.0006)
    for y in (-0.044, 0.000, 0.040):
        for s in (1, -1):
            k.lathe([(0, 0), (0, 0.0030), (0.0010, 0.0028), (0.0014, 0.0018), (0.0014, 0)], "brass", (s * 0.0112, y, 0.0015), (0, 0, -90 * s), 16)
    k.plate(smooth([(0.056, 0.0170), (0.066, 0.0170), (0.067, 0.0000), (0.069, -0.0220), (0.076, -0.0310), (0.068, -0.0330), (0.060, -0.0260), (0.056, -0.0120)], 4, closed=True), 0.0170, "brass", 0.0024, segments=3)
    k.plate(smooth([(-0.066, 0.0120), (-0.074, 0.0090), (-0.077, -0.0060), (-0.071, -0.0190), (-0.062, -0.0180), (-0.063, -0.0020)], 4, closed=True), 0.0245, "brass", 0.0040, segments=3)
    k.sweep([(0.000, -0.0700, -0.0120), (0.005, -0.0860, -0.0260), (0.002, -0.1040, -0.0500), (-0.004, -0.0960, -0.0640), (-0.006, -0.0830, -0.0420), (-0.002, -0.0720, -0.0140)],
            0.0016, "leather", 8, flat=1.6)
    k.empty("tip", (0, y1, up[-1][1] - 0.002))
    marks(k)
    return k.export("blades")


def ostrell_knife():
    """Flat facets, a straight edge and a saw back. Issued, never sold."""
    k = Kit("ostrell_knife")
    n = 16
    y0, y1 = 0.068, 0.232
    up = curve(lambda t: 0.0130 if t < 0.72 else 0.0130 - 0.0145 * (t - 0.72) / 0.28, y0, y1, n)
    lo = curve(lambda t: -0.0135 if t < 0.80 else -0.0135 + 0.0095 * (t - 0.80) / 0.20, y0, y1, n)
    gr = [(u[0], l[1] + (u[1] - l[1]) * 0.46) for u, l in zip(up, lo)]
    ground_blade(k, up, lo, gr, 0.0052, "ostrell_dark", "milled")
    for i in range(9):   # saw teeth along the back
        y = 0.094 + i * 0.0085
        k.plate([(y, 0.0120), (y + 0.0072, 0.0120), (y + 0.0016, 0.0168)], 0.0030, "dark_steel", 0)
    for s in (1, -1):
        k.plate([(0.078, 0.0036), (0.176, 0.0036), (0.170, 0.0062), (0.078, 0.0062)], 0.0005, "bore", 0, x=s * 0.0026)
    k.plate([(-0.064, 0.0130), (0.056, 0.0130), (0.056, -0.0130), (0.020, -0.0110), (-0.030, -0.0130), (-0.064, -0.0165)], 0.0225, "rubber", 0.0050, segments=3)
    for i in range(9):
        y = -0.048 + i * 0.0110
        k.lathe_ring([(0, 0.0110), (0, 0.0145), (0.0046, 0.0145), (0.0046, 0.0110), (0, 0.0110)], "rubber", (0, y, 0.0002), sides=8)
    k.plate([(0.055, 0.0200), (0.062, 0.0200), (0.070, 0.0150), (0.070, -0.0180), (0.063, -0.0260), (0.055, -0.0260)], 0.0190, "ostrell_grey", 0.0014)
    k.plate([(-0.062, 0.0150), (-0.074, 0.0110), (-0.080, 0.0000), (-0.076, -0.0150), (-0.062, -0.0185)], 0.0210, "ostrell_grey", 0.0016, holes=[slot(-0.0745, -0.0660, -0.0050, 0.0052, 5)])
    k.screws([(0.0625, 0.0110), (0.0625, -0.0140)], 0.0095, r=0.0024)
    k.text("OSTRELL", (-0.0097, 0.0625, 0), 0.0048, "ink_pale", -1, rot=(90, 90, -90))
    k.empty("tip", (0, y1, -0.003))
    marks(k)
    return k.export("blades")


def patchwork_pry_bar():
    """Hexagon bar with a claw at one end, a chisel at the other, and three owners' tape."""
    k = Kit("patchwork_pry_bar")
    # Shaft, flattening to a chisel at the front.
    k.lathe([(-0.110, 0), (-0.110, 0.0100), (0.360, 0.0100), (0.360, 0)], "patch_orange", sides=6, bevel=0.0010, angle=25)
    k.plate([(0.350, 0.0090), (0.385, 0.0085), (0.470, 0.0210), (0.4715, 0.0195), (0.392, -0.0060), (0.350, -0.0090)], 0.0300, "steel", 0.0010,
            taper=lambda y, z: 0.58 if y < 0.36 else (0.74 if y < 0.40 else 1.0))
    # Gooseneck and split claw behind the hand.
    neck = [(0, -0.100, 0), (0, -0.128, 0.0010), (0, -0.152, 0.0110), (0, -0.166, 0.0320), (0, -0.160, 0.0560), (0, -0.140, 0.0720)]
    k.sweep(neck, 0.0105, "patch_orange", 6, n=6, radii=(1, 1, 1, 1, 0.95, 0.82))
    for s in (1, -1):
        k.sweep([(s * 0.0010, -0.146, 0.0690), (s * 0.0068, -0.128, 0.0780), (s * 0.0105, -0.098, 0.0835), (s * 0.0100, -0.074, 0.0820)], 0.0068, "steel", 10, n=6, radii=(1.15, 1.05, 0.75, 0.30))
    # Weld where the claw was grafted on.
    for i in range(9):
        a = math.tau * i / 9
        k.lathe([(-0.0030, 0), (-0.0018, 0.0030), (0.0018, 0.0030), (0.0030, 0)], "dark_steel", (0.0098 * math.cos(a), -0.1035, 0.0098 * math.sin(a)), sides=8)
    # Grip: cord, two sorts of tape and a hose clip.
    from guns_harrow import clamp
    k.wrap((0, -0.048, 0), (0, 0.052, 0), 0.0112, 0.0112, 17, 0.0030, "cord")
    k.lathe([(-0.090, 0), (-0.090, 0.0116), (-0.0885, 0.0126), (-0.052, 0.0126), (-0.050, 0.0116), (-0.050, 0)], "tape", sides=20)
    k.lathe([(0.054, 0), (0.054, 0.0114), (0.055, 0.0122), (0.084, 0.0126), (0.112, 0.0120), (0.113, 0.0112), (0.113, 0)], "rubber", sides=20)
    clamp(k, 0.118, 0.0104, (0, 0, 0), "steel", 0.0085)
    k.lathe_ring([(0.205, 0.0085), (0.205, 0.0112), (0.262, 0.0112), (0.262, 0.0085), (0.205, 0.0085)], "patch_cream", sides=6)
    k.text("NOT YOURS", (0.0104, 0.2335, 0), 0.0074, "warn_red", 1, spacing=1.05)
    k.empty("tip", (0, 0.4705, 0.0200))
    marks(k)
    return k.export("blades")


ALL = (ostrell_frag, ostrell_flash, dray_smoke, halloran_pulse, harrow_foam, dray_sticky_light, kettle_knife, ostrell_knife, patchwork_pry_bar)

if __name__ == "__main__":
    for make in ALL:
        if len(sys.argv) < 2 or make.__name__ in sys.argv[1:]:
            make()
