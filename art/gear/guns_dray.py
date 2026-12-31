"""Dray & Sons guns: pressed steel, olive furniture, plain bold labels. Cheap and honest.

The helpers at the top are shared with guns_patchwork.py, whose guns are built from
other people's pieces.
"""
import math
import sys

import kit  # noqa: F401  (loads bpy, which bmesh needs)
import bmesh
from kit import Kit, arc, rounded, slot, smooth

BLACK = "dark_steel"


# ---- shared helpers -------------------------------------------------------
class Gun(Kit):
    """A kit whose bars have an edge loop near each end, so wear stays at the ends."""

    def tube(self, y0, y1, r, mat, at=(0, 0, 0), inner=0.0, sides=24, edge=0.0008, rot=(0, 0, 0), cuts=(), depth=None):
        if y1 - y0 < 0.012 or (inner and depth is None):
            return super().tube(y0, y1, r, mat, at, inner, sides, edge, rot, cuts, depth)
        e, lip = min(edge, r * 0.4), 0.0025
        prof = [(y0, 0), (y0, r - e), (y0 + e, r), (y0 + e + lip, r), (y1 - e - lip, r), (y1 - e, r), (y1, r - e)]
        prof += [(y1, inner), (y1 - depth, inner), (y1 - depth, 0)] if inner else [(y1, 0)]
        return self.lathe(prof, mat, at, rot, sides, 0, cuts)


def run(k, section, y0, y1, mat, bevel=0.0012, segments=2, cuts=(), rings=(), scale=None):
    """Push a cross-section [(x, z)...] along the barrel from y0 to y1.

    An extra edge loop near each end, and at every y in rings, keeps worn corners from
    fading along the whole length. scale(y) -> (x scale, z scale, z centre) tapers it."""
    lip = min(0.004, (y1 - y0) / 4)
    lip = max(lip, bevel * 1.5) if bevel * 4 < y1 - y0 else 0
    stops = sorted({y0, y1, *([y0 + lip, y1 - lip] if lip else []), *[y for y in rings if y0 + lip < y < y1 - lip]})
    bm = bmesh.new()
    loops = []
    for y in stops:
        sx, sz, zc = scale(y) if scale else (1, 1, 0)
        loops.append([bm.verts.new((x * sx, y, zc + (z - zc) * sz)) for x, z in section])
    n = len(section)
    for lo, hi in zip(loops, loops[1:]):
        for i in range(n):
            j = (i + 1) % n
            bm.faces.new((lo[i], lo[j], hi[j], hi[i]))
    bm.faces.new(loops[0])
    bm.faces.new(loops[-1])
    return k._add(bm, mat, bevel, segments, cuts)


def loaf(hw, z0, z1, r_top, r_low=0.003, x=0.0, n=4):
    """Cross-section with a rounded top and nearly square bottom."""
    return ([(x + a, b) for a, b in arc(hw - r_low, z0 + r_low, r_low, -90, 0, 2)]
            + [(x + a, b) for a, b in arc(hw - r_top, z1 - r_top, r_top, 0, 90, n)]
            + [(x + a, b) for a, b in arc(-hw + r_top, z1 - r_top, r_top, 90, 180, n)]
            + [(x + a, b) for a, b in arc(-hw + r_low, z0 + r_low, r_low, 180, 270, 2)])


def both(build):
    for s in (1, -1):
        build(s)


def press(k, outline, hw, mat, h=0.0014, bevel=0.0007, sides=(1, -1)):
    """Raised pressing on the flat side of a sheet steel box."""
    for s in sides:
        k.plate(outline, h * 2, mat, bevel, x=s * hw)


def rivets(k, spots, hw, r=0.0026, mat="steel", sides=(1, -1)):
    for y, z in spots:
        for s in sides:
            k.lathe([(-0.0005, r), (r * 0.35, r * 0.82), (r * 0.55, 0)], mat, (s * hw, y, z), (0, 0, -90 * s), 10)


def ring(k, y0, y1, r, mat, inner, z, x=0.0, sides=24, edge=0.0006):
    k.lathe_ring([(y0, inner), (y0, r - edge), (y0 + edge, r), (y1 - edge, r), (y1, r - edge), (y1, inner), (y0, inner)],
                 mat, (x, 0, z), sides=sides)


def grip(k, mat, top=0.040, lean=0.32, depth=0.046, length=0.112, width=0.029, bevel=0.008, y=0.0, cap=BLACK):
    """Pistol handle centred on the origin, leaning back by `lean` metres per metre."""
    f = lambda z: y + z * lean
    z0, z1, d = top, top - length, depth / 2
    front = smooth([(f(z0) + d - 0.004, z0), (f(z0 - 0.020) + d - 0.004, z0 - 0.020), (f(z0 - 0.050) + d - 0.001, z0 - 0.050),
                    (f(z0 - 0.080) + d - 0.003, z0 - 0.080), (f(z1) + d - 0.002, z1 - 0.005)], 3)
    back = smooth([(f(z1) - d - 0.001, z1 + 0.007), (f(z0 - 0.070) - d - 0.001, z0 - 0.070), (f(z0 - 0.042) - d - 0.001, z0 - 0.042),
                   (f(z0 - 0.018) - d + 0.004, z0 - 0.018), (f(z0) - d - 0.004, z0)], 3)
    k.plate(front + back, width, mat, bevel, segments=4)
    # Heel plate, square to the handle.
    k.box((0, f(z1) - 0.0015, z1 - 0.0005), (width + 0.0006, depth + 0.001, 0.0045), cap, 0.0012, rot=(-14.5, 0, 0))
    return f


def dimples(k, mat, f, hw, rows=7, cols=4, z=0.012, step=0.0085, r=0.0021):
    """Raised dots pressed into a handle."""
    for i in range(rows):
        for j in range(cols):
            zz = z - i * step
            yy = f(zz) + (j - (cols - 1) / 2 + (0.5 if i % 2 else 0) - 0.25) * 0.0075
            for s in (1, -1):
                k.lathe([(-0.0004, r), (r * 0.4, r * 0.7), (r * 0.5, 0)], mat, (s * hw, yy, zz), (0, 0, -90 * s), 6)


def guard(k, y0, y1, top, low, mat=BLACK, r=0.0024, flat=2.4):
    k.sweep([(0, y0, top), (0, y0 + 0.006, low + 0.008), (0, y0 + 0.020, low), (0, y1 - 0.016, low),
             (0, y1 - 0.003, low + 0.009), (0, y1, top)], r, mat, 10, flat=flat)


def trigger(k, y, z, mat="steel"):
    with k.node("trigger", (0, y, z)):
        k.plate(smooth([(y - 0.004, z + 0.004), (y + 0.005, z + 0.004), (y + 0.003, z - 0.010), (y + 0.007, z - 0.023),
                        (y + 0.003, z - 0.024), (y - 0.003, z - 0.011)], 3, closed=True), 0.008, mat, 0.0014)


def lever(k, y, z, hw, mat="steel", side=-1, length=0.024, tilt=20):
    with k.node("mode_lever", (side * hw, y, z)):
        k.tube(0, 0.0045, 0.0065, mat, (side * (hw - 0.001), y, z), rot=(0, 0, -90 * side), sides=16)
        c, s = math.cos(math.radians(tilt)), math.sin(math.radians(tilt))
        k.box((side * (hw + 0.0032), y + c * length / 2, z + s * length / 2), (0.0032, length, 0.0055), mat, 0.001, rot=(tilt, 0, 0))
        k.box((side * (hw + 0.0055), y + c * length, z + s * length), (0.006, 0.005, 0.007), mat, 0.001, rot=(tilt, 0, 0))


def magazine(k, y, z, length, depth, thick, mat, lean=10, curve=16, ribs=4, foot=None, pivot=None, round_at_top=True, bands=0):
    """Pressed box magazine. Leans forward by `lean` degrees and bends by `curve` more on the way down."""
    n = 10
    path, a = [(y, z)], lean
    for i in range(n):
        a = lean + curve * (i + 0.5) / n
        py, pz = path[-1]
        path.append((py + math.sin(math.radians(a)) * length / n, pz - math.cos(math.radians(a)) * length / n))

    def off(i, d):
        t = math.radians(lean + curve * i / n)
        return path[i][0] + d * math.cos(t), path[i][1] + d * math.sin(t)

    with k.node("mag", pivot or (0, y, z)):
        h = depth / 2
        k.plate([off(i, h) for i in range(n + 1)] + [off(i, -h) for i in range(n, -1, -1)], thick, mat, 0.0025, segments=2)
        for r in range(ribs):
            d = -h * 0.66 + r * (h * 1.32 / max(1, ribs - 1))
            for s in (1, -1):
                k.sweep([(s * thick / 2, *off(i, d)) for i in range(4, n)], depth * 0.045, mat, 8, n=2)
        for b in range(bands):
            i = 5 + 2 * b
            t = lean + curve * i / n
            c = path[i]
            k.box((0, *c), (thick + 0.0062, depth + 0.004, 0.013), "tape", 0.001, rot=(t, 0, 0))
        t = lean + curve
        c = path[-1]
        k.box((0, *c), (thick + 0.004, depth + 0.006, 0.008), foot or mat, 0.0018, rot=(t, 0, 0))
        if round_at_top:
            k.lathe([(-0.016, 0), (-0.016, 0.0045), (0.006, 0.0045), (0.009, 0.0032), (0.018, 0.0012), (0.019, 0)], "brass",
                    (0, y, z + 0.0035), sides=12)
    return path[-1]


def rail(k, y0, y1, z, w, mat, tooth=0.010):
    """Flat top strip with cross slots. z is the top face."""
    k.box((0, (y0 + y1) / 2, z - 0.0040), (w * 0.78, y1 - y0, 0.004), mat, 0.0006)
    n = int((y1 - y0) / tooth)
    for i in range(n):
        k.box((0, y0 + (i + 0.5) * (y1 - y0) / n, z - 0.0014), (w, tooth * 0.55, 0.0032), mat, 0.0006)


def loop(k, at, size, mat="steel", r=0.0016, axis="z"):
    """Wire sling loop hanging from a point."""
    x, y, z = at
    w = size
    k.sweep([(x - w / 2, y, z), (x - w / 2, y, z - w * 0.6), (x + w / 2, y, z - w * 0.6), (x + w / 2, y, z)], r, mat, 8, n=3)


def tag(k, y, z, lines, x=0.010):
    """Paper shop tag on a string."""
    k.sweep([(0.002, y, z), (x, y - 0.004, z - 0.010), (x, y - 0.002, z - 0.020)], 0.0005, "cord", 5)
    a = -14
    k.plate([(-0.012, 0.004), (-0.012, -0.040), (0.012, -0.040), (0.012, 0.004), (0.006, 0.010), (-0.006, 0.010)], 0.0007, "paper", 0.0002,
            at=(x, y, z - 0.026), rot=(a, 0, 0))
    ring_at = (x, y - 0.001, z - 0.0205)
    k.tube(-0.0007, 0.0007, 0.0022, "brass", ring_at, rot=(0, 0, 90), sides=10)
    for i, words in enumerate(lines):
        for s in (1, -1):
            k.text(words, (x + s * 0.00045, y - 0.004 - i * 0.0016, z - 0.034 - i * 0.0075), 0.0052, "ink", s,
                   font="BarlowCondensed-SemiBold.ttf", depth=0.0001)


def bore_hole(k, y, r, z, x=0.0):
    """Dark plug that makes a muzzle read as open."""
    k.lathe([(y - 0.004, r), (y + 0.0002, r), (y + 0.0002, 0)], "bore", (x, 0, z), sides=16)


# ---- Number 20 rifle ------------------------------------------------------
def pressed_receiver(k, bore, skin=BLACK, y0=-0.078, y1=0.205, port=True):
    """Two pressed halves riveted together: a rounded lid over a narrower trigger box."""
    cuts = []
    if port:
        cuts = [k.cut_plate(slot(0.012, 0.108, bore + 0.002, 0.018), 0.030, x=0.024)]
    run(k, loaf(0.0215, 0.060, 0.1135, 0.0125), y0, y1, skin, 0.0016, cuts=cuts)
    k.plate([(y0 + 0.012, 0.062), (y0 + 0.012, 0.046), (y0 + 0.022, 0.036), (0.082, 0.036), (0.088, 0.018), (0.150, 0.026),
             (0.158, 0.062)], 0.035, skin, 0.0022)
    # The seam where lid meets box, and long pressings that stiffen the sheet.
    k.box((0, (y0 + y1) / 2, 0.0610), (0.0460, y1 - y0 - 0.006, 0.0026), skin, 0.0006)
    press(k, slot(y0 + 0.014, -0.006, 0.089, 0.017), 0.0215, skin)
    press(k, slot(0.120, 0.194, 0.090, 0.012), 0.0215, skin)
    press(k, slot(y0 + 0.018, 0.076, 0.0715, 0.0055), 0.0215, skin)
    press(k, rounded(0.096, 0.030, 0.146, 0.054, 0.004), 0.0175, skin)
    rivets(k, [(y0 + 0.007, 0.070), (y0 + 0.007, 0.095), (0.112, 0.070), (0.150, 0.070), (0.190, 0.070)], 0.0215)
    rivets(k, [(-0.052, 0.049), (0.062, 0.049)], 0.0175)
    if port:
        with k.node("bolt", (0, 0.012, bore)):
            k.tube(0.004, 0.112, 0.0098, "milled", (0.0062, 0, bore + 0.002), sides=20)
            k.box((0.0150, 0.030, bore + 0.002), (0.004, 0.024, 0.006), "steel", 0.0008)
            k.tube(0.012, 0.036, 0.0032, "steel", (0, 0.098, bore + 0.002), rot=(0, 0, -90), sides=12)
            k.lathe([(0.034, 0.003), (0.038, 0.0062), (0.045, 0.0062), (0.049, 0.004), (0.050, 0)], "steel",
                    (0, 0.098, bore + 0.002), (0, 0, -90), 16)


def hooded_sight(k, y, bore, r, mat=BLACK, height=0.030):
    """Front post inside a round hood, on a clamp."""
    top = bore + r + height - 0.010
    ring(k, y - 0.009, y + 0.009, r + 0.0042, mat, r * 0.95, bore)
    k.plate([(y - 0.009, bore + r), (y + 0.009, bore + r), (y + 0.005, top - 0.006), (y - 0.007, top - 0.006)], 0.0075, mat, 0.0012)
    ring(k, y - 0.0085, y + 0.0085, 0.0092, mat, 0.0074, top, sides=20)
    k.box((0, y, top - 0.003), (0.0016, 0.003, 0.008), mat, 0.0003)
    k.box((0, y, top + 0.0012), (0.0010, 0.0010, 0.0010), "ink_pale", 0)


def rear_sight(k, y, z, eye, mat=BLACK):
    """Folding leaf with a peep, between two ears."""
    k.box((0, y, z + 0.003), (0.024, 0.026, 0.006), mat, 0.001)
    for s in (1, -1):
        k.plate([(y - 0.010, z + 0.004), (y + 0.010, z + 0.004), (y + 0.006, eye + 0.006), (y - 0.004, eye + 0.006)], 0.0024, mat, 0.0006, x=s * 0.0098)
    k.lathe_ring([(y - 0.002, 0.0018), (y - 0.002, 0.0058), (y + 0.002, 0.0058), (y + 0.002, 0.0018), (y - 0.002, 0.0018)], mat, (0, 0, eye), sides=16)
    k.box((0, y, (z + eye) / 2), (0.006, 0.0034, eye - z - 0.009), mat, 0.0006)
    k.tube(-0.013, 0.013, 0.002, "steel", (0, y, z + 0.006), rot=(0, 0, 90), sides=10)


def slotted_muzzle(k, y0, y1, r, z, mat=BLACK):
    cuts = [k.cut_box((0, y0 + (y1 - y0) * f, z), (r * 3, 0.0052, r * 0.75)) for f in (0.38, 0.58, 0.78)]
    k.tube(y0, y1, r, mat, (0, 0, z), inner=r * 0.48, depth=(y1 - y0) * 0.75, cuts=cuts)
    for i in range(3):
        ring(k, y0 + 0.003 + i * 0.0035, y0 + 0.005 + i * 0.0035, r + 0.0008, mat, r * 0.9, z)


def number20():
    k = Gun("dray_no20")
    bore, eye = 0.090, 0.137
    pressed_receiver(k, bore)
    k.text("DRAY & SONS", (-0.0238, 0.046, 0.0885), 0.0085, "ink_pale", -1)
    k.text("No. 20   6.8 mm", (-0.0232, 0.156, 0.0895), 0.0068, "ink_pale", -1, font="BarlowCondensed-SemiBold.ttf")
    k.text("0417", (0.0192, 0.121, 0.042), 0.0065, "ink_pale", 1, font="BarlowCondensed-SemiBold.ttf")
    k.text("SAFE  1  ALL", (-0.0178, 0.032, 0.0545), 0.0046, "ink_pale", -1, font="BarlowCondensed-SemiBold.ttf")
    rail(k, -0.052, 0.060, 0.1185, 0.017, BLACK)
    guard(k, 0.020, 0.086, 0.036, -0.004)
    trigger(k, 0.048, 0.034)
    lever(k, 0.004, 0.047, 0.0178)
    magazine(k, 0.119, 0.044, 0.150, 0.054, 0.027, BLACK, lean=13, curve=15)
    k.box((0, 0.087, 0.012), (0.012, 0.005, 0.018), "steel", 0.001, rot=(16, 0, 0))   # catch
    tag(k, 0.0805, -0.002, ("Dray & Sons", "No. 20", "1,600 cr"), x=0.012)
    with k.node("std_handle"):
        f = grip(k, "dray_olive", top=0.041, width=0.030)
        dimples(k, "dray_olive", f, 0.0150)
    with k.node("std_sight", (0, -0.036, 0.1185)):
        rear_sight(k, -0.036, 0.1185, eye)
    with k.node("std_barrel", (0, 0.205, bore)):
        k.tube(0.200, 0.600, 0.0088, BLACK, (0, 0, bore))
        k.tube(0.200, 0.440, 0.0135, BLACK, (0, 0, bore))
        k.tube(0.200, 0.500, 0.0050, "steel", (0, 0, bore + 0.020))       # gas tube
        k.plate(rounded(0.474, bore - 0.012, 0.506, bore + 0.026, 0.004), 0.021, BLACK, 0.002)
        k.sweep([(0.007, 0.440, bore - 0.006), (0.0085, 0.52, bore - 0.0135), (0.0075, 0.580, bore - 0.0135)], 0.0013, "steel", 6)  # cleaning rod
        ring(k, 0.560, 0.568, 0.0115, BLACK, 0.008, bore)
        hooded_sight(k, 0.540, bore, 0.0088, height=eye - bore + 0.001)
        loop(k, (0, 0.490, bore - 0.010), 0.018)
    with k.node("std_shroud", (0, 0.205, bore)):
        cuts = [k.cut_plate(rounded(0.228 + i * 0.0265, 0.088, 0.241 + i * 0.0265, 0.101, 0.0028, 2), 0.10) for i in range(7)]
        run(k, loaf(0.0225, 0.062, 0.1135, 0.014, 0.010), 0.212, 0.424, "dray_olive", 0.0022, cuts=cuts, rings=(0.222, 0.414))
        for i in range(3):
            press(k, slot(0.230 + i * 0.062, 0.284 + i * 0.062, 0.0745, 0.0050), 0.0225, "dray_olive", h=0.0010)
        for y in (0.2085, 0.4275):
            run(k, loaf(0.0245, 0.060, 0.1155, 0.0145, 0.010), y - 0.004, y + 0.004, BLACK, 0.0012)
        rivets(k, [(0.2085, 0.088), (0.4275, 0.088)], 0.0243, 0.0022)
    with k.node("std_muzzle", (0, 0.590, bore)):
        slotted_muzzle(k, 0.588, 0.643, 0.0112, bore)
    with k.node("std_stock", (0, -0.078, bore)):
        k.plate(rounded(-0.098, 0.052, -0.070, 0.106, 0.004), 0.0415, BLACK, 0.002)
        rivets(k, [(-0.088, 0.064), (-0.088, 0.094)], 0.0207, 0.0030)
        body = [(-0.090, 0.104), (-0.180, 0.105), (-0.306, 0.100), (-0.306, -0.038)] + smooth(
            [(-0.296, -0.038), (-0.262, -0.026), (-0.222, 0.004), (-0.170, 0.036), (-0.125, 0.053), (-0.090, 0.056)], 4)
        windows = [rounded(-0.292, 0.012, -0.254, 0.062, 0.007, 3), rounded(-0.244, 0.030, -0.214, 0.062, 0.006, 3), rounded(-0.204, 0.046, -0.180, 0.062, 0.005, 3)]
        k.plate(body, 0.036, "dray_olive", 0.005, segments=3, holes=windows)
        press(k, slot(-0.290, -0.150, 0.0845, 0.013), 0.018, "dray_olive", h=0.0010)
        k.plate(rounded(-0.318, -0.040, -0.303, 0.103, 0.004), 0.037, "rubber", 0.003, segments=3)
        for i in range(9):
            k.box((0, -0.3178, -0.025 + i * 0.014), (0.030, 0.002, 0.005), "rubber", 0.0006)
        k.box((0, -0.250, -0.0145), (0.012, 0.018, 0.005), "steel", 0.001, rot=(-29, 0, 0))
        loop(k, (0, -0.250, -0.016), 0.018)
        k.text("117", (0.0182, -0.128, 0.076), 0.013, "ink_pale", 1)
        k.box((0, -0.1115, 0.0800), (0.0368, 0.008, 0.050), "dray_green", 0.0005)
    k.empty("mount_sight", (0, 0.004, 0.1185))
    k.empty("mount_muzzle", (0, 0.590, bore))
    k.empty("mount_barrel", (0, 0.205, bore))
    k.empty("mount_shroud", (0, 0.205, bore))
    k.empty("mount_front_grip", (0, 0.330, 0.062))
    k.empty("mount_light", (0, 0.385, 0.1135))
    k.empty("mount_stock", (0, -0.078, bore))
    k.empty("mount_magazine", (0, 0.119, 0.044))
    k.empty("mount_handle", (0, 0, 0))
    k.empty("muzzle", (0, 0.643, bore))
    k.empty("eject", (0.022, 0.060, bore + 0.006))
    k.empty("hand_right", (0, 0, 0))
    k.empty("hand_left", (0, 0.320, 0.062))
    k.empty("eye", (0, -0.150, eye))
    return k.export("guns")


# ---- Courier pistol -------------------------------------------------------
def courier():
    k = Gun("dray_courier")
    bore, hw = 0.057, 0.0135
    # Frame, with the guard as part of the pressing.
    k.plate([(-0.044, 0.044), (-0.052, 0.046), (-0.058, 0.041), (-0.046, 0.030), (-0.036, 0.012), (0.010, 0.012), (0.020, 0.026),
             (0.112, 0.029), (0.115, 0.044)], 0.0235, BLACK, 0.002)
    guard(k, 0.018, 0.068, 0.030, -0.006, r=0.0021, flat=2.2)
    trigger(k, 0.034, 0.028)
    press(k, slot(0.066, 0.108, 0.0365, 0.0055), 0.0118, BLACK, h=0.0008)
    rivets(k, [(-0.020, 0.036), (0.022, 0.036)], 0.0118, 0.0022)
    with k.node("bolt", (0, 0, bore)):
        port = k.cut_box((0.010, 0.034, 0.066), (0.020, 0.034, 0.014))
        run(k, loaf(hw, 0.0445, 0.0725, 0.0085, 0.001), -0.050, 0.112, BLACK, 0.0010, cuts=[port], rings=(0.014, 0.054))
        k.lathe([(0.110, 0.0128), (0.118, 0.0118), (0.1235, 0.0085), (0.1245, 0.0070), (0.1245, 0.0050), (0.116, 0.0050), (0.116, 0)], BLACK, (0, 0, bore + 0.0005))
        for i in range(7):
            both(lambda s: k.box((s * hw, -0.044 + i * 0.0048, 0.058), (0.0012, 0.0020, 0.018), BLACK, 0.0004, rot=(10, 0, 0)))
        k.box((0, -0.041, 0.0750), (0.013, 0.008, 0.006), BLACK, 0.0008, cuts=[k.cut_box((0, -0.041, 0.0775), (0.0030, 0.02, 0.004))])
        k.box((0, 0.103, 0.0750), (0.0030, 0.010, 0.006), BLACK, 0.0006)
        k.box((0, 0.0982, 0.0760), (0.0014, 0.0006, 0.0022), "ink_pale", 0)
        k.text("DRAY & SONS", (-0.0136, 0.054, 0.0585), 0.0070, "ink_pale", -1)
        k.text("Courier 9 mm", (0.0136, 0.080, 0.0550), 0.0055, "ink_pale", 1, font="BarlowCondensed-SemiBold.ttf")
    k.tube(0.018, 0.052, 0.0075, "milled", (0.0035, 0, 0.0640), sides=18)
    with k.node("std_muzzle", (0, 0.116, bore)):
        k.tube(0.110, 0.126, 0.0052, "steel", (0, 0, bore), inner=0.0043, depth=0.010, sides=18)
    # Steel spine of the handle, then olive sides that a new handle replaces.
    f = lambda z: z * 0.30
    k.plate([(-0.034, 0.020), (0.014, 0.020), (f(-0.064) + 0.021, -0.058), (f(-0.064) - 0.027, -0.066)], 0.0195, BLACK, 0.002)
    with k.node("std_handle"):
        side = smooth([(-0.031, 0.018), (0.010, 0.018), (0.009, -0.004), (0.008, -0.030), (0.001, -0.055), (-0.042, -0.060), (-0.038, -0.028),
                       (-0.030, -0.002)], 3, closed=True)
        for s in (1, -1):
            k.plate(side, 0.0070, "dray_olive", 0.0026, x=s * 0.0118, segments=3)
        dimples(k, "dray_olive", lambda z: -0.011 + z * 0.30, 0.0152, rows=6, cols=4, z=0.004, step=0.0088, r=0.0019)
        k.screws([(-0.011, 0.0115)], 0.0152, r=0.0030)
        k.box((0, -0.0335, -0.024), (0.020, 0.008, 0.064), "dray_olive", 0.003, rot=(-17, 0, 0))
    with k.node("mag", (0, -0.006, 0.010)):
        k.plate([(-0.022, 0.030), (0.010, 0.030), (f(-0.066) + 0.015, -0.062), (f(-0.066) - 0.021, -0.068)], 0.0165, "steel", 0.001)
        k.plate([(f(-0.066) + 0.024, -0.0575), (f(-0.066) + 0.026, -0.0650), (f(-0.066) - 0.030, -0.0735), (f(-0.066) - 0.031, -0.0660)], 0.0245, BLACK, 0.0018)
    with k.node("hammer", (0, -0.048, 0.048)):
        k.plate(smooth([(-0.044, 0.044), (-0.050, 0.056), (-0.060, 0.063), (-0.0635, 0.059), (-0.056, 0.050), (-0.052, 0.042)], 3, closed=True), 0.007, "steel", 0.0012)
    k.box((-0.0125, 0.008, 0.0380), (0.0030, 0.028, 0.0045), "steel", 0.0009)
    k.box((-0.0145, -0.004, 0.0385), (0.0040, 0.008, 0.0070), "steel", 0.0009)
    k.tube(0.0095, 0.0130, 0.0032, "steel", (0, 0.013, 0.016), rot=(0, 0, 90), sides=12)   # magazine catch
    loop(k, (0, -0.0360, -0.066), 0.010, r=0.0012)
    k.empty("mount_muzzle", (0, 0.1245, bore))
    k.empty("mount_light", (0, 0.090, 0.029))
    k.empty("mount_magazine", (0, -0.006, 0.010))
    k.empty("mount_handle", (0, 0, 0))
    k.empty("muzzle", (0, 0.126, bore))
    k.empty("eject", (0.013, 0.034, 0.066))
    k.empty("hand_right", (0, 0, 0))
    k.empty("hand_left", (-0.012, 0.012, -0.014))
    k.empty("eye", (0, -0.50, 0.078))
    return k.export("guns")


# ---- Steward short gun ----------------------------------------------------
def steward():
    k = Gun("dray_steward")
    bore, eye = 0.076, 0.118
    # One round pressed tin, like a tea caddy on its side.
    port = k.cut_plate(slot(0.030, 0.088, bore, 0.015), 0.030, x=0.027)
    slit = k.cut_plate(slot(0.095, 0.170, bore + 0.004, 0.0065), 0.030, x=-0.027)
    run(k, loaf(0.0205, 0.052, 0.0985, 0.0145, 0.008), -0.072, 0.196, BLACK, 0.0016, cuts=[port, slit], rings=(0.022, 0.092, 0.173))
    k.plate([(-0.058, 0.056), (-0.058, 0.044), (-0.046, 0.034), (0.074, 0.034), (0.078, 0.008), (0.124, 0.012), (0.130, 0.056)], 0.0305, BLACK, 0.0022)
    press(k, slot(-0.060, 0.016, 0.070, 0.009), 0.0205, BLACK)
    press(k, slot(0.106, 0.182, 0.066, 0.008), 0.0205, BLACK)
    for y in (-0.066, 0.190):
        run(k, loaf(0.0218, 0.0505, 0.0998, 0.0155, 0.009), y - 0.004, y + 0.004, BLACK, 0.0012)
    run(k, loaf(0.0210, 0.0515, 0.0990, 0.0149, 0.0084), 0.006, 0.020, "dray_green", 0.0003)
    rivets(k, [(-0.046, 0.045), (0.062, 0.045), (0.086, 0.020), (0.116, 0.022)], 0.0152, 0.0024)
    k.text("DRAY & SONS", (0.0206, 0.142, 0.0810), 0.0072, "ink_pale", 1)
    k.text("Steward 9 mm", (0.0220, 0.146, 0.0660), 0.0062, "ink_pale", 1, font="BarlowCondensed-SemiBold.ttf")
    k.text("SAFE  1  ALL", (-0.0156, 0.022, 0.0500), 0.0042, "ink_pale", -1, font="BarlowCondensed-SemiBold.ttf")
    rail(k, -0.040, 0.068, 0.1030, 0.015, BLACK)
    guard(k, 0.018, 0.076, 0.035, -0.004)
    trigger(k, 0.044, 0.032)
    lever(k, 0.000, 0.043, 0.0154, length=0.020)
    with k.node("bolt", (0, 0.030, bore)):
        k.tube(0.020, 0.094, 0.0095, "milled", (0.0055, 0, bore), sides=18)
        k.tube(0.010, 0.032, 0.0028, "steel", (0, 0.164, bore + 0.004), rot=(0, 0, 90), sides=12)
        k.lathe([(0.026, 0.0045), (0.030, 0.0068), (0.038, 0.0068), (0.042, 0.004), (0.043, 0)], "dray_olive", (0, 0.164, bore + 0.004), (0, 0, 90), 16)
    magazine(k, 0.101, 0.030, 0.150, 0.034, 0.021, BLACK, lean=9, curve=0, ribs=2)
    k.box((0, 0.0755, 0.004), (0.011, 0.005, 0.018), "steel", 0.001, rot=(9, 0, 0))
    with k.node("std_handle"):
        f = grip(k, "dray_olive", top=0.038, width=0.028, depth=0.043, length=0.104)
        dimples(k, "dray_olive", f, 0.0140, rows=6)
    with k.node("std_sight", (0, -0.028, 0.103)):
        rear_sight(k, -0.028, 0.103, eye)
    with k.node("std_barrel", (0, 0.196, bore)):
        k.tube(0.190, 0.286, 0.0072, BLACK, (0, 0, bore))
        k.tube(0.192, 0.208, 0.0165, "steel", (0, 0, bore), edge=0.002)
        for i in range(12):
            a = math.tau * i / 12
            k.box((0.0165 * math.cos(a), 0.200, bore + 0.0165 * math.sin(a)), (0.0025, 0.013, 0.0025), "steel", 0.0006, rot=(0, -math.degrees(a), 0))
        hooded_sight(k, 0.246, bore, 0.0072, height=eye - bore + 0.003)
        loop(k, (0, 0.222, bore - 0.006), 0.016)
        ring(k, 0.218, 0.226, 0.0105, BLACK, 0.0068, bore)
    with k.node("std_muzzle", (0, 0.278, bore)):
        k.tube(0.276, 0.311, 0.0100, BLACK, (0, 0, bore), inner=0.0050, depth=0.024, cuts=[
            k.cut_tube(-0.03, 0.03, 0.0026, (0, y, bore), (0, 0, 90) if q else (90, 0, 0), 10) for y in (0.290, 0.299) for q in (0, 1)])
    with k.node("std_front_grip", (0, 0.160, 0.052)):
        run(k, loaf(0.0190, 0.030, 0.0535, 0.003, 0.010), 0.134, 0.190, "dray_olive", 0.0030, segments=3)
        for i in range(5):
            k.box((0, 0.142 + i * 0.010, 0.0305), (0.024, 0.0045, 0.003), "dray_olive", 0.0009)
    with k.node("std_stock", (0, -0.072, bore)):
        k.plate(rounded(-0.092, 0.058, -0.068, 0.092, 0.004), 0.030, BLACK, 0.002)
        k.tube(-0.018, 0.018, 0.005, "steel", (0, -0.084, bore), rot=(0, 0, 90), sides=14)
        for s in (1, -1):
            k.sweep([(s * 0.0125, -0.086, 0.086), (s * 0.0125, -0.150, 0.086), (s * 0.0125, -0.216, 0.083)], 0.0042, BLACK, 10)
            k.sweep([(s * 0.0125, -0.088, 0.064), (s * 0.0125, -0.140, 0.048), (s * 0.0125, -0.214, 0.004)], 0.0042, BLACK, 10)
        k.plate(rounded(-0.175, 0.078, -0.120, 0.099, 0.006), 0.034, "dray_olive", 0.004, segments=3)
        k.tube(-0.0125, 0.0125, 0.0034, BLACK, (0, -0.140, 0.048), rot=(0, 0, 90), sides=12)
        k.plate([(-0.212, -0.012), (-0.212, 0.096), (-0.220, 0.100), (-0.2285, 0.094), (-0.2285, -0.010), (-0.220, -0.016)], 0.034, "rubber", 0.0025)
        for i in range(7):
            k.box((0, -0.2282, 0.002 + i * 0.013), (0.028, 0.002, 0.005), "rubber", 0.0006)
    k.empty("mount_sight", (0, 0.014, 0.103))
    k.empty("mount_muzzle", (0, 0.278, bore))
    k.empty("mount_barrel", (0, 0.196, bore))
    k.empty("mount_front_grip", (0, 0.160, 0.052))
    k.empty("mount_light", (0.0205, 0.165, 0.086))
    k.empty("mount_stock", (0, -0.072, bore))
    k.empty("mount_magazine", (0, 0.101, 0.030))
    k.empty("mount_handle", (0, 0, 0))
    k.empty("muzzle", (0, 0.311, bore))
    k.empty("eject", (0.021, 0.060, bore + 0.004))
    k.empty("hand_right", (0, 0, 0))
    k.empty("hand_left", (0, 0.162, 0.036))
    k.empty("eye", (0, -0.110, eye))
    return k.export("guns")


# ---- Porter shotgun -------------------------------------------------------
def shell(k, y, z, x=0.0, rot=(0, 0, 0), mat="warn_red", r=0.0098):
    """One 12 gauge shell, brass end back."""
    k.tube(0.0, 0.012, r + 0.0004, "brass", (x, y, z), rot=rot, sides=16)
    k.tube(0.012, 0.060, r, mat, (x, y, z), rot=rot, sides=16, edge=0.0025)


def pump_wood(k, y0, y1, z, r, mat, ribs=9, inner=0.0128):
    """Ribbed sliding front handle round the shell tube."""
    prof = [(y0, inner), (y0, r - 0.003)]
    for i in range(ribs):
        a = y0 + 0.004 + (y1 - y0 - 0.008) * i / ribs
        w = (y1 - y0 - 0.008) / ribs
        prof += [(a, r - 0.0022), (a + w * 0.3, r), (a + w * 0.7, r)]
    prof += [(y1 - 0.004, r - 0.0022), (y1, r - 0.004), (y1, inner), (y0, inner)]
    k.lathe_ring(prof, mat, (0, 0, z), sides=28)


def porter():
    k = Gun("dray_porter")
    bore, tube_z, eye = 0.088, 0.059, 0.108
    port = k.cut_plate(slot(0.030, 0.112, bore - 0.002, 0.024), 0.030, x=0.026)
    well = k.cut_box((0, 0.124, 0.030), (0.024, 0.056, 0.032))
    side = [(-0.070, 0.050), (-0.070, 0.082)] + arc(-0.050, 0.0835, 0.0200, 175, 90, 5) + arc(0.158, 0.0955, 0.008, 90, 0, 4) + [(0.166, 0.042)] + [(0.060, 0.036), (-0.040, 0.036)]
    k.plate(side, 0.040, BLACK, 0.0050, segments=4, cuts=[port, well])
    k.box((0, 0.124, 0.0445), (0.022, 0.052, 0.003), "steel", 0.0006, rot=(-3, 0, 0))   # shell lifter
    press(k, rounded(-0.046, 0.046, 0.016, 0.092, 0.006), 0.0200, BLACK)
    press(k, slot(0.030, 0.142, 0.0575, 0.008), 0.0200, BLACK)
    rivets(k, [(-0.056, 0.058), (0.022, 0.050), (0.158, 0.050), (0.156, 0.092), (-0.054, 0.084)], 0.0199, 0.0028)
    k.box((0, 0.150, 0.069), (0.0408, 0.007, 0.062), "dray_green", 0.0005, cuts=())
    k.text("DRAY & SONS", (-0.0201, 0.090, 0.084), 0.0100, "ink_pale", -1)
    k.text("Porter 12", (-0.0201, 0.090, 0.0715), 0.0078, "ink_pale", -1, font="BarlowCondensed-SemiBold.ttf")
    k.text("5 shells", (0.0216, 0.090, 0.0575), 0.0055, "ink_pale", 1, font="BarlowCondensed-SemiBold.ttf")
    k.text("117", (0.0216, -0.015, 0.070), 0.013, "ink_pale", 1)
    with k.node("bolt", (0, 0.030, bore)):
        k.tube(0.022, 0.118, 0.0128, "milled", (0.0045, 0, bore - 0.002), sides=22)
        k.box((0.0168, 0.050, bore - 0.002), (0.003, 0.030, 0.007), "steel", 0.0008)
    guard(k, 0.022, 0.088, 0.037, -0.005, "dray_olive", r=0.0032, flat=2.2)
    trigger(k, 0.050, 0.034)
    k.tube(-0.0195, 0.0195, 0.0042, "warn_red", (0, 0.028, 0.0440), rot=(0, 0, 90), sides=12)    # push-through safety
    # Shell tube stays with the body; the barrel above it can be swapped.
    k.tube(0.160, 0.560, 0.0125, BLACK, (0, 0, tube_z))
    k.lathe([(0.556, 0.0140), (0.574, 0.0140), (0.580, 0.0115), (0.580, 0)], "steel", (0, 0, tube_z), sides=16)
    with k.node("pump", (0, 0.340, tube_z)):
        pump_wood(k, 0.250, 0.420, tube_z, 0.0220, "dray_olive", 8)
        for s in (1, -1):
            k.box((s * 0.0135, 0.210, tube_z + 0.004), (0.0026, 0.096, 0.010), "steel", 0.0006)
    with k.node("std_barrel", (0, 0.166, bore)):
        k.tube(0.150, 0.672, 0.0112, BLACK, (0, 0, bore))
        k.tube(0.150, 0.205, 0.0135, BLACK, (0, 0, bore), edge=0.002)
        for y in (0.548, 0.532):
            ring(k, y - 0.004, y + 0.004, 0.0136, BLACK, 0.0105, bore)
        k.plate([(0.528, tube_z + 0.008), (0.552, tube_z + 0.008), (0.552, bore - 0.008), (0.528, bore - 0.008)], 0.012, BLACK, 0.0015)
        ring(k, 0.528, 0.552, 0.0152, BLACK, 0.0120, tube_z)
        k.screws([(0.540, tube_z + 0.015)], 0.0060, r=0.0036)
        loop(k, (0, 0.540, tube_z - 0.013), 0.018)
        k.box((0, 0.652, bore + 0.013), (0.004, 0.018, 0.006), BLACK, 0.0008)
        k.lathe([(0, 0.0024), (0.0030, 0.0020), (0.0044, 0)], "brass", (0, 0.652, bore + 0.0155), (90, 0, 0), 12)
    with k.node("std_muzzle", (0, 0.668, bore)):
        k.tube(0.660, 0.680, 0.0126, "steel", (0, 0, bore), inner=0.0094, depth=0.014, edge=0.0015)
    with k.node("std_sight", (0, 0.0, 0.1035)):
        k.plate([(-0.030, 0.1025), (0.046, 0.1025), (0.040, 0.1065), (-0.014, 0.1085), (-0.026, 0.1115), (-0.030, 0.1115)], 0.011, BLACK, 0.0010,
                cuts=[k.cut_box((0, 0, 0.1110), (0.0036, 0.10, 0.0060))])
    with k.node("std_stock", (0, -0.070, 0.066)):
        body = smooth([(-0.060, 0.086), (-0.076, 0.085), (-0.120, 0.078), (-0.200, 0.084), (-0.290, 0.090)], 4) + [(-0.300, 0.090), (-0.300, -0.042)] + smooth(
            [(-0.290, -0.040), (-0.200, 0.000), (-0.110, 0.028), (-0.066, 0.020), (-0.046, -0.010), (-0.046, -0.044), (-0.044, -0.066)], 4) + smooth(
            [(-0.036, -0.073), (-0.012, -0.075), (-0.003, -0.066), (0.006, -0.030), (0.014, 0.000), (0.019, 0.022), (0.018, 0.0375)], 4) + [(-0.060, 0.0375)]
        k.plate(body, 0.036, "dray_olive", 0.008, segments=4)
        dimples(k, "dray_olive", lambda z: -0.010 + z * 0.28, 0.0180, rows=7, cols=4, z=0.006, step=0.0085)
        press(k, slot(-0.270, -0.130, 0.052, 0.020), 0.0178, "dray_olive", h=0.0012, bevel=0.0009)
        k.plate(rounded(-0.310, -0.046, -0.290, 0.088, 0.006), 0.037, "rubber", 0.0045, segments=3)
        for i in range(8):
            k.box((0, -0.3098, -0.028 + i * 0.014), (0.028, 0.002, 0.005), "rubber", 0.0006)
        k.box((0, -0.240, -0.0245), (0.012, 0.018, 0.006), "steel", 0.001, rot=(17, 0, 0))
        loop(k, (0, -0.240, -0.026), 0.018)
    k.empty("mount_sight", (0, 0.010, 0.1035))
    k.empty("mount_muzzle", (0, 0.668, bore))
    k.empty("mount_barrel", (0, 0.166, bore))
    k.empty("mount_light", (0.013, 0.500, tube_z))
    k.empty("mount_stock", (0, -0.070, 0.066))
    k.empty("muzzle", (0, 0.680, bore))
    k.empty("eject", (0.021, 0.070, bore))
    k.empty("hand_right", (0, 0, 0))
    k.empty("hand_left", (0, 0.335, tube_z - 0.022), parent="pump")
    k.empty("eye", (0, -0.150, eye + 0.004))
    return k.export("guns")


if __name__ == "__main__":
    for make in (number20, courier, steward, porter):
        if len(sys.argv) < 2 or make.__name__ in sys.argv[1:]:
            make()
