"""Calloway & Finch guns: gloss walnut, engraved steel and copper on one long curve. See GUNS.md."""
import math
import random

import bpy  # first: it makes bmesh and mathutils importable
import bmesh
from kit import Kit, arc, rounded, slot, smooth
from mathutils import Vector

SIZES = {}


class Loft:
    """A sculpted form along a path in the side view.

    Each section is (y, z, half width, half height, power, egg). power 2 is an ellipse and
    higher numbers are squarer. egg above 0 narrows the top, below 0 the bottom.
    """

    def __init__(self, sections, n=5):
        full = [tuple(s) + (2, 0)[len(s) - 4:] for s in sections]  # fill in power and egg
        self.rows = smooth_rows(full, n)
        self.n = n

    def _frame(self, i):
        a, b = self.rows[max(0, i - 1)], self.rows[min(len(self.rows) - 1, i + 1)]
        t = Vector((0, b[0] - a[0], b[1] - a[1])).normalized()
        return Vector((0, -t.z, t.y))

    def point(self, along, turn, lift=0.0):
        """Point on the surface. along counts sections; turn is degrees from +X towards the top."""
        f = min(max(along * self.n, 0), len(self.rows) - 1.0001)
        i = int(f)
        f -= i
        a, b = self.rows[i], self.rows[i + 1]
        y, z, hw, hh, p, egg = (a[j] + (b[j] - a[j]) * f for j in range(6))
        up = (self._frame(i) * (1 - f) + self._frame(i + 1) * f).normalized()
        return self._ring(y, z, hw + lift, hh + lift, p, egg, up, math.radians(turn))

    @staticmethod
    def _ring(y, z, hw, hh, p, egg, up, a):
        c, s = math.cos(a), math.sin(a)
        s2 = math.copysign(abs(s) ** (2 / p), s)
        return Vector((hw * math.copysign(abs(c) ** (2 / p), c) * (1 - egg * s2), y, z)) + up * hh * s2

    def build(self, k, mat, sides=28, round_ends=(0.0, 0.0), cuts=(), angle=45):
        """round_ends is how far, in metres, each end is domed."""
        bm = bmesh.new()
        rows = [(r, self._frame(i)) for i, r in enumerate(self.rows)]
        for end, size in ((0, round_ends[0]), (-1, round_ends[1])):
            if size:
                r, up = rows[end]
                forward = Vector((0, up.z, -up.y)) * (-1 if end == 0 else 1)
                extra = []
                for q in (30, 55, 75, 88):
                    c, s = math.cos(math.radians(q)), math.sin(math.radians(q))
                    grow = min(size / max(r[2], r[3]), 1.0)
                    f = 1 - grow + grow * c
                    extra.append(((r[0] + forward.y * size * s, r[1] + forward.z * size * s, r[2] * f, r[3] * f) + tuple(r[4:]), up))
                rows = extra[::-1] + rows if end == 0 else rows + extra
        rings = [[bm.verts.new(self._ring(*r, up, math.tau * s / sides)) for s in range(sides)] for r, up in rows]
        for a, b in zip(rings, rings[1:]):
            for s in range(sides):
                q = (s + 1) % sides
                bm.faces.new((a[s], a[q], b[q], b[s]))
        bm.faces.new(rings[0])
        bm.faces.new(rings[-1])
        return k._add(bm, mat, cuts=cuts, angle=angle)


def smooth_rows(rows, n):
    """Catmull-Rom through rows of numbers."""
    get = lambda i: rows[max(0, min(len(rows) - 1, i))]
    out = []
    for i in range(len(rows) - 1):
        a, b, c, d = get(i - 1), get(i), get(i + 1), get(i + 2)
        for s in range(n):
            t = s / n
            out.append(tuple(0.5 * (2 * q + (r - p) * t + (2 * p - 5 * q + 4 * r - w) * t * t + (3 * q - p - 3 * r + w) * t ** 3)
                             for p, q, r, w in zip(a, b, c, d)))
    return out + [tuple(rows[-1])]


def chequer(k, loft, a0, a1, t0, t1, lines, mat="walnut", edge=None, taper=0.35):
    """Cut-look diamond grip panel laid on a loft between two sections and two angles, both sides."""
    def at(u, v, lift):
        # The panel narrows to a point at the far end.
        mid, half = (t0 + t1) / 2, (t1 - t0) / 2 * (1 - taper * abs(2 * u - 1) ** 2)
        return u, mid + half * (2 * v - 1), lift
    for side in (1, -1):
        def spot(u, v, lift=0.0001):
            u, turn, lift = at(u, v, lift)
            return tuple(loft.point(a0 + (a1 - a0) * u, turn if side > 0 else 180 - turn, lift))
        for d in (1, -1):
            for i in range(-lines, lines * 2):
                pts = []
                for s in range(9):
                    u = s / 8
                    v = i / lines + d * u * 1.2
                    if 0 <= v <= 1:
                        pts.append(spot(u, v))
                if len(pts) > 1:
                    k.sweep(pts, 0.00035, mat, 4, n=0)
        rim = [spot(u / 8, 0, 0.0002) for u in range(9)] + [spot(1, v / 5, 0.0002) for v in range(1, 6)] + \
              [spot(1 - u / 8, 1, 0.0002) for u in range(1, 9)] + [spot(0, 1 - v / 5, 0.0002) for v in range(1, 5)]
        k.sweep(rim, 0.00055, edge or mat, 5, closed=True, n=0)


def scrolls(k, spots, x, mat="steel", bow=None):
    """Raised leaf scrolls on both sides. spots are (y, z, size, turn, hand); bow(y, z) shifts x to follow a curve."""
    for y, z, size, turn, hand in spots:
        for side in (1, -1):
            pts = []
            for i in range(13):
                a = i / 12 * math.radians(560)
                r = size * (1 - i / 12) ** 0.8 + size * 0.06
                yy, zz = y + r * math.cos(a * hand + turn), z + r * math.sin(a * hand + turn)
                pts.append((side * (x + (bow(yy, zz) if bow else 0)), yy, zz))
            k.sweep(pts, 0.00042, mat, 4, n=0, radii=(1.0, 1.3, 0.8))


def scroll_field(outline_half, y0, y1, zc, step, rng):
    """Fill a pointed oval with scrolls that touch but do not cross."""
    spots = []
    n = int((y1 - y0) / step)
    for i in range(n + 1):
        y = y0 + (y1 - y0) * i / n
        half = outline_half(y)
        rows = max(1, int(half * 2 / step))
        for j in range(rows):
            z = zc + (j - (rows - 1) / 2) * step
            if half > step * 0.55:
                spots.append((y + (step / 2 if j % 2 else 0), z, step * 0.50, rng.uniform(0, 6.28), 1 if (i + j) % 2 else -1))
    return spots


def copper_trigger(k, y, z, scale=1.0):
    with k.node("trigger", (0, y, z + 0.010 * scale)):
        pts = [(y - .002, z + .012), (y + .004, z + .012), (y + .0045, z), (y + .0085, z - .011), (y + .013, z - .017),
               (y + .010, z - .0195), (y + .003, z - .013), (y - .002, z - .002)]
        pts = [(y + (a - y) * scale, z + (b - z) * scale) for a, b in pts]
        k.plate(smooth(pts, 4, closed=True), 0.0065, "copper", 0.0016, segments=3)


def screw_pair(k, spots, x):
    k.screws(spots, x, r=0.0026, mat="copper")


def sporting():
    k = Kit("cal_sporting")
    rng = random.Random(212)
    # One piece of walnut from butt to fore-end tip.
    stock = Loft([(-0.343, -0.048, 0.0190, 0.0620, 2.4, 0.10), (-0.290, -0.040, 0.0205, 0.0575, 2.3, 0.12),
                  (-0.210, -0.0235, 0.0200, 0.0480, 2.2, 0.14), (-0.150, -0.0095, 0.0190, 0.0350, 2.1, 0.10),
                  (-0.105, -0.0065, 0.0182, 0.0295, 2.0, 0.04), (-0.072, -0.0135, 0.0180, 0.0345, 2.0, 0), (-0.045, -0.0160, 0.0180, 0.0360, 2.0, 0),
                  (-0.012, -0.0040, 0.0176, 0.0245, 2.0, 0),
                  (0.035, 0.0100, 0.0195, 0.0240, 2.3, 0), (0.085, 0.0175, 0.0212, 0.0245, 2.8, -0.02),
                  (0.180, 0.0195, 0.0215, 0.0230, 2.9, -0.04), (0.270, 0.0215, 0.0208, 0.0215, 2.6, -0.06),
                  (0.360, 0.0235, 0.0205, 0.0205, 2.3, -0.06), (0.440, 0.0270, 0.0180, 0.0175, 2.2, -0.04),
                  (0.500, 0.0305, 0.0158, 0.0145, 2.1, 0)], 5)
    # An oval window through the butt, rimmed in copper: the maker's outline cue.
    window = smooth([(-0.262, -0.052), (-0.225, -0.034), (-0.178, -0.027), (-0.166, -0.034), (-0.190, -0.052), (-0.232, -0.068), (-0.258, -0.067)],
                    5, closed=True)
    bed = k.cut_tube(0.030, 0.75, 0.0159, (0, 0, 0.045), sides=28)
    well = k.cut_box((0, 0.150, 0.0), (0.0215, 0.076, 0.05))
    stock.build(k, "walnut_gloss", 36, cuts=(k.cut_plate(window, 0.1), bed, well))
    for s in (1, -1):
        rim = []
        for y, z in window:
            i = min(range(len(stock.rows)), key=lambda j: abs(stock.rows[j][0] - y))
            r = stock.rows[i]
            s2 = max(-0.98, min(0.98, (z - r[1]) / r[3]))
            sin = math.copysign(abs(s2) ** (r[4] / 2), s2)
            rim.append((s * (r[2] * (1 - sin ** 2) ** (1 / r[4]) * (1 - r[5] * s2) - 0.0002), y, z))
        k.sweep(rim, 0.0011, "copper", 8, closed=True, n=0)
    # Black fore-end tip behind a copper ring, dark butt pad behind a copper line.
    Loft([(0.500, 0.0305, 0.0160, 0.0147), (0.503, 0.0306, 0.0160, 0.0147)], 1).build(k, "copper", 36, cuts=(bed,))
    Loft([(0.503, 0.0306, 0.0158, 0.0145), (0.535, 0.0325, 0.0145, 0.0128), (0.556, 0.0340, 0.0120, 0.0100)], 5).build(
        k, "cal_black", 36, (0, 0.008), cuts=(bed,))
    Loft([(-0.3455, -0.0482, 0.0190, 0.0622, 2.4, 0.10), (-0.343, -0.048, 0.0191, 0.0621, 2.4, 0.10)], 1).build(k, "copper", 36)
    Loft([(-0.352, -0.049, 0.0186, 0.0620, 2.4, 0.10), (-0.3455, -0.0482, 0.0190, 0.0622, 2.4, 0.10)], 2).build(k, "leather_dark", 36, (0.003, 0))
    # Raised cheek piece on the left.
    Loft([(-0.285, -0.018, 0.0060, 0.0180), (-0.235, -0.010, 0.0225, 0.0260), (-0.175, -0.0045, 0.0220, 0.0220), (-0.130, -0.001, 0.0060, 0.0130)], 6).build(
        k, "walnut_gloss", 28, cuts=(k.cut_box((0.03, -0.2, 0), (0.06, 0.3, 0.2)), k.cut_plate(window, 0.1)))
    # Copper cap where the grip swell ends.
    k.lathe([(-0.006, 0), (-0.006, 0.0135), (0, 0.0140), (0.0014, 0.0128), (0.0018, 0)], "copper", (0, -0.0610, -0.0490), (-78, 0, 0), 28, squash=1.0)
    chequer(k, stock, 5.0, 6.9, -48, 24, 7, "walnut_gloss", "walnut_gloss")
    chequer(k, stock, 11.2, 13.2, -52, 14, 6, "walnut_gloss", "walnut_gloss")
    # Receiver: round bridge over the wood, with the engraved plate let into each side.
    port = k.cut_box((0.014, 0.150, 0.056), (0.030, 0.070, 0.020))
    k.lathe([(0.012, 0), (0.012, 0.0130), (0.018, 0.0152), (0.250, 0.0156), (0.262, 0.0150), (0.262, 0)], "milled", (0, 0, 0.045), sides=36, cuts=(port,))
    k.box((0, 0.150, 0.046), (0.021, 0.068, 0.006), "bore", 0)
    half = lambda y: 0.0132 * max(0.0, 1 - abs((y - 0.150) / 0.118) ** 2.2)
    leaf = [(0.150 + 0.118 * math.cos(t), 0.0245 + half(0.150 + 0.118 * math.cos(t)) * math.copysign(1, math.sin(t))) for t in
            [math.tau * i / 48 for i in range(48)]]
    k.plate(leaf, 0.0440, "engraved", 0.0010, cuts=(well,))
    scrolls(k, [p for p in scroll_field(half, 0.052, 0.244, 0.0245, 0.0078, rng) if abs(p[0] - 0.150) > 0.0145], 0.0220, "steel")
    for s in (1, -1):
        k.sweep([(s * 0.0221, y, z) for y, z in leaf], 0.0006, "copper", 5, closed=True, n=0)
        k.lathe([(0, 0), (0, 0.0098), (0.0008, 0.0092), (0.0011, 0)], "copper", (s * 0.0219, 0.150, 0.0245), (0, 0, -90 * s), 28)
        finch(k, s, 0.0229, 0.150, 0.0245, 0.0062)
    # Barrel, with a sling ring under the wood.
    k.lathe([(0.255, 0), (0.255, 0.0150), (0.285, 0.0146), (0.330, 0.0118), (0.480, 0.0098), (0.838, 0.0086), (0.838, 0)], "blued", (0, 0, 0.045), sides=32)
    for y, r in ((0.268, 0.0150), (0.310, 0.0131)):
        k.tube(y, y + 0.0018, r + 0.0004, "copper", (0, 0, 0.045), sides=32)
    k.lathe([(0.560, 0.0100), (0.563, 0.0112), (0.572, 0.0112), (0.575, 0.0100)], "blued", (0, 0, 0.045), sides=28)
    k.sweep([(0, 0.4600, 0.012), (0.005, 0.4600, 0.006), (0.0065, 0.4600, -0.002), (0, 0.4600, -0.008), (-0.0065, 0.4600, -0.002), (-0.005, 0.4600, 0.006)], 0.0011, "blued", 8, closed=True)
    k.lathe([(0, 0), (0, 0.0035), (0.005, 0.0030), (0.006, 0)], "copper", (0, 0.4600, 0.0145), (-90, 0, 0), 14)
    k.text("CALLOWAY & FINCH", (0.01105, 0.380, 0.0455), 0.0050, "copper", 1, spacing=1.2, depth=0.0006)
    k.text("VANTRY  No. 212", (0.01020, 0.445, 0.0455), 0.0046, "copper", 1, spacing=1.2, depth=0.0006)
    # Bolt: polished, with a jewelled body and a round knob.
    with k.node("bolt", (0, 0.010, 0.045)):
        k.lathe([(-0.034, 0), (-0.033, 0.0060), (-0.026, 0.0095), (-0.008, 0.0118), (0.012, 0.0118), (0.012, 0)], "milled", (0, 0, 0.045), sides=32)
        k.tube(-0.0125, -0.0105, 0.0122, "copper", (0, 0, 0.045), sides=32)
        k.tube(-0.040, -0.032, 0.0036, "copper", (0, 0, 0.045), sides=20)
        k.tube(0.012, 0.215, 0.0082, "milled", (0, 0, 0.0475), sides=28)
        k.sweep([(0.006, 0.000, 0.046), (0.021, -0.001, 0.043), (0.030, -0.004, 0.033), (0.037, -0.008, 0.019)], 0.0042, "milled", 14, radii=(1.35, 1.1, 0.9, 0.85))
        k.lathe([(-0.0095, 0), (-0.0090, 0.0030), (-0.0075, 0.0060), (-0.004, 0.0086), (0, 0.0095), (0.004, 0.0086), (0.0075, 0.0060), (0.009, 0.0030), (0.0095, 0)],
                "steel", (0.0395, -0.010, 0.012), (90, 0, 0), 24)
    k.box((-0.0195, 0.020, 0.0390), (0.004, 0.018, 0.007), "milled", 0.0012)
    # Guard bow and trigger.
    k.sweep([(0, 0.103, -0.006), (0, 0.098, -0.022), (0, 0.078, -0.034), (0, 0.050, -0.034), (0, 0.028, -0.024), (0, 0.004, -0.0215)], 0.0024, "blued", 12, flat=2.3)
    copper_trigger(k, 0.052, -0.013)
    k.box((0, 0.060, -0.0085), (0.012, 0.074, 0.006), "blued", 0.0012)
    # Flush four-round magazine.
    with k.node("mag", (0, 0.150, 0.000)):
        k.box((0, 0.150, 0.006), (0.0200, 0.072, 0.034), "blued", 0.0015)
        k.plate(rounded(0.1125, -0.0110, 0.1875, -0.0020, 0.003), 0.0250, "blued", 0.0014)
        k.box((0, 0.150, -0.0115), (0.017, 0.060, 0.0016), "engraved", 0.0006)
        k.tube(-0.0065, 0.0065, 0.0024, "copper", (0, 0.1095, -0.0060), rot=(0, 0, 90), sides=14)
    # Folding leaf and bead.
    with k.node("std_sight", (0, 0.226, 0.0605)):
        k.box((0, 0.226, 0.0617), (0.011, 0.036, 0.0030), "blued", 0.0010)
        k.plate([(0.236, 0.0625), (0.2395, 0.0625), (0.2375, 0.0720), (0.2345, 0.0720)], 0.0125, "blued", 0.0006, cuts=(k.cut_plate(arc(0.236, 0.0722, 0.05, 0, 0, 1) + [(0.2, 0.0705), (0.2, 0.08)], 0.0022),))
        k.box((0, 0.212, 0.0645), (0.006, 0.010, 0.0030), "copper", 0.0008)
    k.plate([(0.796, 0.0520), (0.826, 0.0520), (0.824, 0.0590), (0.819, 0.0630)], 0.0032, "blued", 0.0007)
    k.lathe([(0, 0), (0.0003, 0.0011), (0.0022, 0.0013), (0.003, 0)], "copper", (0, 0.8175, 0.0632), sides=12)
    with k.node("std_muzzle", (0, 0.838, 0.045)):
        k.lathe([(0.8375, 0), (0.8375, 0.0100), (0.841, 0.0104), (0.853, 0.0104), (0.8565, 0.0092), (0.8572, 0.0062), (0.8545, 0.0055), (0.8300, 0.0055), (0.830, 0)], "copper", (0, 0, 0.045), sides=32)
        k.tube(0.8300, 0.8320, 0.0053, "bore", (0, 0, 0.045))
    k.empty("mount_sight", (0, 0.226, 0.0605))
    k.empty("mount_muzzle", (0, 0.838, 0.045))
    k.empty("mount_magazine", (0, 0.150, 0.022))
    common(k, muzzle=(0, 0.857, 0.045), eject=(0.015, 0.150, 0.056), left=(0, 0.350, 0.004), eye=(0, -0.120, 0.0705))
    SIZES["cal_sporting"] = k.export("guns")


def finch(k, side, x, y, z, s):
    """A small bird in flight, the house mark."""
    shape = [(-1.0, -0.05), (-0.45, 0.02), (-0.15, 0.85), (0.12, 0.80), (0.18, 0.25), (0.50, 0.30), (0.78, 0.18), (1.0, 0.08), (0.74, 0.0),
             (0.45, -0.22), (0.05, -0.30), (-0.40, -0.22), (-0.95, -0.40)]
    k.plate([(y + a * s, z + b * s) for a, b in shape], 0.0006, "engraved", 0, x=side * x)


def lower(k, since, dz):
    """Move everything built since a mark up or down, with its cutters, pivots and markers."""
    parts, pivots, empties = since
    meshes = set()
    for ob, _ in k.parts[parts:]:
        meshes.add(ob.data)
        meshes.update(m.object.data for m in ob.modifiers if m.type == "BOOLEAN")
    for me in meshes:
        for v in me.vertices:
            v.co.z += dz
    for name in list(k.pivots)[pivots:]:
        k.pivots[name][0].z += dz
    for e in k.empties[empties:]:
        e[1].z += dz


def common(k, muzzle, eject, left, eye):
    k.empty("muzzle", muzzle)
    k.empty("eject", eject)
    k.empty("hand_right", (0, 0, 0))
    k.empty("hand_left", left)
    k.empty("eye", eye)


def regent():
    k = Kit("cal_regent")
    Z = 0.0640
    # Slide: one ivory curve that rises to the brow and falls away to the muzzle.
    with k.node("bolt", (0, 0.05, Z)):
        slide = Loft([(-0.0480, 0.0590, 0.0120, 0.0125, 3.4, 0.05), (-0.0380, 0.0620, 0.0136, 0.0165, 3.6, 0.08), (0.000, 0.0635, 0.0142, 0.0180, 3.8, 0.10),
                      (0.060, 0.0635, 0.0142, 0.0178, 3.8, 0.10), (0.115, 0.0625, 0.0138, 0.0165, 3.6, 0.10), (0.1500, 0.0610, 0.0130, 0.0148, 3.2, 0.08),
                      (0.1610, 0.0600, 0.0120, 0.0132, 3.0, 0.05)], 5)
        port = k.cut_plate(slot(0.030, 0.070, 0.0705, 0.0120), 0.03, x=0.014)
        bore = k.cut_tube(0.12, 0.2, 0.0082, (0, 0, Z))
        cuts = [port, bore]
        slide.build(k, "cal_ivory", 40, (0.004, 0.004), cuts=cuts)
        for i in range(6):
            y = -0.0320 + i * 0.0052
            for s in (1, -1):
                k.sweep([(s * (slide.point(1 + 0.7 * i / 6, t)[0] - 0.0002), y + 0.0012 * j, 0.0635 + 0.0180 * math.sin(math.radians(t)))
                         for j, t in enumerate((-30, -15, 0, 15, 30))], 0.0008, "bore", 6, n=0)
        k.plate(slot(0.028, 0.072, 0.0705, 0.0140), 0.0120, "copper", 0.0010, x=0.0055)
        k.plate(slot(0.034, 0.066, 0.0705, 0.0080), 0.0008, "bore", 0, x=0.0117)
        for s in (1, -1):
            for i, y1 in enumerate((0.146, 0.136, 0.126)):
                a = 5 + i * 0
                pts = [tuple(slide.point(3 + 1.0 * t / 6 * (1.1 - i * 0.12), 0, 0.0002)) for t in range(7)]
                z = 0.0700 - i * 0.0062
                line = [(s * (abs(p[0]) - 0.0004), 0.0800 + (y1 - 0.0800) * t / 6, z) for t, p in enumerate(pts)]
                k.sweep(line, 0.0007, "copper", 6, n=0)
            k.sweep([(s * 0.0138, -0.030, 0.0478), (s * 0.0141, 0.040, 0.0472), (s * 0.0138, 0.100, 0.0472), (s * 0.0126, 0.150, 0.0482)], 0.0008, "copper", 6)
        with k.node("std_sight", (0, -0.034, 0.080), parent="bolt"):
            k.plate([(-0.040, 0.0755), (-0.024, 0.0785), (-0.026, 0.0862), (-0.036, 0.0862)], 0.0170, "cal_black", 0.0010,
                    cuts=(k.cut_box((0, -0.032, 0.0865), (0.0030, 0.03, 0.006)),))
            k.plate([(0.138, 0.0740), (0.152, 0.0725), (0.145, 0.0822), (0.142, 0.0822)], 0.0030, "copper", 0.0006)
        k.empty("mount_sight", (0, -0.012, 0.0805))
    k.tube(0.130, 0.1600, 0.0078, "copper", (0, 0, Z), sides=28)
    with k.node("std_muzzle", (0, 0.160, Z)):
        k.lathe([(0.1595, 0), (0.1595, 0.0080), (0.1630, 0.0092), (0.1735, 0.0092), (0.1765, 0.0082), (0.1772, 0.0060), (0.1750, 0.0049), (0.1500, 0.0049), (0.150, 0)], "copper", (0, 0, Z), sides=32)
        k.tube(0.1500, 0.1515, 0.0048, "bore", (0, 0, Z))
    # Frame: a slim black boat under the slide.
    k.plate(smooth([(-0.052, 0.047), (-0.045, 0.0480), (0.060, 0.0480), (0.148, 0.0480), (0.1530, 0.0440), (0.1440, 0.0355), (0.060, 0.0325), (0.004, 0.0300), (-0.050, 0.0320), (-0.0565, 0.0400)],
                   3, closed=True), 0.0240, "cal_black", 0.0040, segments=4)
    k.tube(0.140, 0.1575, 0.0038, "copper", (0, 0, 0.0420), sides=20)
    screw_pair(k, [(0.020, 0.0400), (0.064, 0.0405), (0.128, 0.0415)], 0.0118)
    for s in (1, -1):
        k.text("Calloway & Finch", (s * 0.0121, 0.096 if s > 0 else 0.092, 0.0400), 0.0068, "copper", s, spacing=1.1)
    # Tang that sweeps over the hand.
    k.plate(smooth([(-0.045, 0.0465), (-0.030, 0.040), (-0.028, 0.026), (-0.038, 0.0275), (-0.052, 0.0365), (-0.0580, 0.0405), (-0.0565, 0.0445)], 4, closed=True), 0.0200, "cal_black", 0.0035, segments=3)
    with k.node("hammer", (0, -0.044, 0.050)):
        k.plate(smooth([(-0.043, 0.046), (-0.040, 0.058), (-0.052, 0.0735), (-0.0600, 0.0745), (-0.0595, 0.068), (-0.052, 0.056), (-0.050, 0.047)], 4, closed=True),
                0.0070, "copper", 0.0012, holes=(arc(-0.0545, 0.0685, 0.0024, 0, 337, 15),))
    # Handle: black waist, walnut cheeks with a copper line, white ring in each.
    with k.node("std_handle", (0, 0, 0)):
        core = Loft([(-0.0060, 0.0360, 0.0112, 0.0250, 3.0), (-0.0080, 0.0150, 0.0112, 0.0215, 3.0), (-0.0085, -0.0100, 0.0112, 0.0215, 3.0), (-0.0170, -0.0400, 0.0115, 0.0240, 3.0),
                     (-0.0230, -0.0600, 0.0115, 0.0255, 3.0)], 5)
        core.build(k, "cal_black", 36, cuts=(k.cut_box((0, -0.0125, -0.02), (0.0170, 0.0255, 0.12), (-14, 0, 0)),))
        for s in (1, -1):
            cheek = Loft([(-0.0060, 0.0215, 0.0062, 0.0130, 2.4), (-0.0085, 0.0080, 0.0085, 0.0160, 2.3), (-0.0095, -0.0100, 0.0088, 0.0150, 2.3), (-0.0140, -0.0290, 0.0088, 0.0165, 2.3),
                          (-0.0185, -0.0460, 0.0080, 0.0165, 2.4), (-0.0210, -0.0540, 0.0055, 0.0120, 2.4)], 5)
            before = len(k.parts)
            cheek.build(k, "walnut_gloss", 32, (0.005, 0.004))
            rim = [cheek.rows[i] for i in range(len(cheek.rows))]
            front = [(0, r[0], r[1], r[3], cheek._frame(i)) for i, r in enumerate(rim)]
            loop = [(0.0012, y + f.y * (h + .0006), z + f.z * (h + .0006)) for _, y, z, h, f in front]
            loop += [(0.0012, y - f.y * (h + .0006), z - f.z * (h + .0006)) for _, y, z, h, f in front[::-1]]
            top, bottom = rim[0], rim[-1]
            loop.insert(len(front), (0.0012, bottom[0] - .001, bottom[1] - .0052))
            loop.append((0.0012, top[0], top[1] + .0055))
            k.sweep(loop, 0.0009, "copper", 6, closed=True, n=2)
            for i in range(8):
                pts = []
                for j in range(7):
                    v = -0.72 + 0.24 * j
                    pts.append(tuple(cheek.point(0.75 + i * 0.44 + j * 0.10, math.degrees(math.copysign(math.asin(abs(v) ** 1.15), v)), -0.0001)))
                if not 2.0 < 0.75 + i * 0.44 < 2.9:
                    k.sweep(pts, 0.0005, "copper", 5, n=0)
            p = cheek.point(2.62, 0)
            k.lathe_ring([(-0.001, 0.0031), (0.0006, 0.0034), (0.0006, 0.0046), (-0.001, 0.0048), (-0.001, 0.0031)], "cal_ivory", tuple(p), (0, 0, -90), 28)
            p = cheek.point(1.75, 0)
            k.screw(tuple(p), 0.0026, 1, "copper")
            for ob, _ in k.parts[before:]:
                for v in ob.data.vertices:
                    v.co.x = (v.co.x + 0.0088) * s
                if s < 0:
                    ob.data.flip_normals()
        k.box((0, -0.0245, -0.0622), (0.0235, 0.0530, 0.0030), "copper", 0.0010, rot=(-13, 0, 0), cuts=(k.cut_box((0, -0.0235, -0.062), (0.0172, 0.0300, 0.02), (-14, 0, 0)),))
    with k.node("mag", (0, -0.0060, 0.030)):
        k.box((0, -0.0120, -0.0150), (0.0160, 0.0240, 0.0980), "blued", 0.0015, rot=(-14, 0, 0))
        k.box((0, -0.0275, -0.0672), (0.0215, 0.0500, 0.0055), "cal_black", 0.0018, rot=(-13, 0, 0))
        k.box((0, -0.0282, -0.0705), (0.0150, 0.0360, 0.0014), "copper", 0.0005, rot=(-13, 0, 0))
    k.sweep([(0, 0.0130, 0.0060), (0, 0.0230, -0.0040), (0, 0.0480, -0.0060), (0, 0.0680, 0.0060), (0, 0.0740, 0.0240), (0, 0.0700, 0.0360)], 0.0024, "cal_black", 12, flat=1.9)
    copper_trigger(k, 0.0360, 0.0200, 0.95)
    for s in (1, -1):
        k.tube(0, 0.0030, 0.0045, "copper", (s * 0.0115, -0.030, 0.0420), rot=(0, 0, -90 * s), sides=20)
        k.box((s * 0.0140, -0.0200, 0.0428), (0.0022, 0.0180, 0.0036), "copper", 0.0010, rot=(6, 0, 0))
    k.empty("mount_muzzle", (0, 0.160, Z))
    k.empty("mount_magazine", (0, -0.0060, 0.030))
    k.empty("mount_handle", (0, 0, 0))
    common(k, muzzle=(0, 0.1772, Z), eject=(0.014, 0.050, 0.0705), left=(0, 0.004, -0.018), eye=(0, -0.42, 0.0850))
    SIZES["cal_regent"] = k.export("guns")


def brace():
    k = Kit("cal_brace")
    rng = random.Random(77)
    LO, HI = 0.0350, 0.0590
    stock = Loft([(-0.3490, -0.0440, 0.0185, 0.0600, 2.4, 0.10), (-0.2900, -0.0360, 0.0200, 0.0560, 2.3, 0.13), (-0.2000, -0.0200, 0.0198, 0.0455, 2.2, 0.15),
                  (-0.1200, -0.0060, 0.0182, 0.0310, 2.1, 0.08), (-0.0550, -0.0005, 0.0165, 0.0215, 2.0, 0), (0.0000, 0.0030, 0.0162, 0.0195, 2.0, 0),
                  (0.0300, 0.0115, 0.0185, 0.0235, 2.3, 0), (0.0480, 0.0205, 0.0208, 0.0290, 2.8, 0)], 5)
    window = smooth([(-0.268, -0.052), (-0.228, -0.033), (-0.176, -0.0235), (-0.163, -0.030), (-0.190, -0.049), (-0.236, -0.066), (-0.264, -0.066)], 5, closed=True)
    stock.build(k, "walnut_gloss", 36, cuts=(k.cut_plate(window, 0.1),))
    for s in (1, -1):
        rim = []
        for y, z in window:
            i = min(range(len(stock.rows)), key=lambda j: abs(stock.rows[j][0] - y))
            r = stock.rows[i]
            s2 = max(-0.98, min(0.98, (z - r[1]) / r[3]))
            sin = abs(s2) ** (r[4] / 2)
            rim.append((s * (r[2] * (1 - sin ** 2) ** (1 / r[4]) * (1 - r[5] * s2) - 0.0002), y, z))
        k.sweep(rim, 0.0011, "copper", 8, closed=True, n=0)
    Loft([(-0.3515, -0.0442, 0.0185, 0.0602, 2.4, 0.10), (-0.3490, -0.0440, 0.0186, 0.0601, 2.4, 0.10)], 1).build(k, "copper", 36)
    Loft([(-0.3570, -0.0450, 0.0180, 0.0600, 2.4, 0.10), (-0.3515, -0.0442, 0.0185, 0.0602, 2.4, 0.10)], 2).build(k, "leather_dark", 36, (0.003, 0))
    chequer(k, stock, 3.6, 5.6, -44, 44, 7, "walnut_gloss", "walnut_gloss")
    mark = (len(k.parts), len(k.pivots), len(k.empties))
    # Action: a deep engraved body whose back edge is a leaf let into the wood.
    side = smooth([(0.030, 0.0430), (0.044, 0.0620), (0.064, 0.0715), (0.090, 0.0720), (0.094, 0.0700)], 5)
    body = side + [(0.0945, 0.0270), (0.1340, 0.0270), (0.1370, 0.0180)] + smooth([(0.1320, 0.0080), (0.0950, 0.0010), (0.0560, -0.0010), (0.0360, 0.0060), (0.0220, 0.0180)], 5)
    k.plate(body, 0.0440, "engraved", 0.0045, segments=4)
    half = lambda y: 0.028 * max(0.0, 1 - abs((y - 0.0660) / 0.030) ** 3)
    spots = scroll_field(half, 0.046, 0.086, 0.0380, 0.0080, rng) + [(0.103 + i * 0.0095, 0.0155 + (i % 2) * 0.002, 0.0046, rng.uniform(0, 6), 1 - 2 * (i % 2)) for i in range(4)]
    scrolls(k, [p for p in spots if math.hypot(p[0] - 0.0660, p[1] - 0.0380) > 0.0130], 0.0221, "steel")
    for s in (1, -1):
        k.lathe([(0, 0), (0, 0.0098), (0.0008, 0.0092), (0.0011, 0)], "copper", (s * 0.0219, 0.0660, 0.0380), (0, 0, -90 * s), 28)
        finch(k, s, 0.0229, 0.0660, 0.0380, 0.0062)
        k.lathe([(0, 0), (0, 0.0062), (0.0010, 0.0055), (0.0010, 0)], "copper", (s * 0.0218, 0.1220, 0.0185), (0, 0, -90 * s), 24)
        k.sweep([(s * 0.0190, 0.0340, 0.0480), (s * 0.0190, 0.0250, 0.0330), (s * 0.0186, 0.0220, 0.0180), (s * 0.0186, 0.0310, 0.0060)], 0.0010, "copper", 6)
    k.box((0, 0.0700, 0.0722), (0.0110, 0.0440, 0.0030), "engraved", 0.0010)
    # Opening lever on top, pushed aside by the thumb.
    with k.node("lever", (0, 0.0680, 0.0740)):
        k.tube(-0.0020, 0.0030, 0.0058, "copper", (0, 0.0680, 0.0745), rot=(90, 0, 0), sides=24)
        k.sweep([(0, 0.0680, 0.0752), (0, 0.0520, 0.0745), (0, 0.0360, 0.0680), (0.0005, 0.0220, 0.0600)], 0.0026, "engraved", 12, flat=1.7, radii=(1.2, 0.9, 1.0, 1.5))
    # Guard and single trigger.
    k.sweep([(0, 0.1000, 0.0020), (0, 0.0960, -0.0180), (0, 0.0740, -0.0310), (0, 0.0470, -0.0300), (0, 0.0260, -0.0170), (0, -0.0200, -0.0070), (0, -0.0500, -0.0105)], 0.0023, "blued", 12, flat=2.3)
    copper_trigger(k, 0.0500, -0.0095)
    # Barrels drop on the hinge pin.
    with k.node("barrels", (0, 0.1220, 0.0185)):
        for z in (LO, HI):
            k.lathe([(0.0950, 0.0082), (0.0950, 0.0138), (0.1150, 0.0136), (0.1900, 0.0122), (0.4200, 0.0112), (0.7340, 0.0110), (0.7340, 0.0090), (0.7000, 0.0090), (0.7000, 0)],
                    "blued", (0, 0, z), sides=32)
        k.box((0, 0.1230, (LO + HI) / 2), (0.0290, 0.0560, 0.0260), "blued", 0.0030)
        for s in (1, -1):
            k.box((s * 0.0040, 0.4150, (LO + HI) / 2), (0.0035, 0.6300, 0.0070), "blued", 0.0010)
        ribs = [slot(0.150 + i * 0.047, 0.190 + i * 0.047, 0.0724, 0.0028) for i in range(12)]
        k.plate([(0.0980, 0.0690), (0.7300, 0.0690), (0.7300, 0.0762), (0.0980, 0.0762)], 0.0070, "blued", 0.0006, holes=ribs)
        for i in range(26):
            k.box((0, 0.105 + i * 0.0032, 0.0763), (0.0060, 0.0014, 0.0008), "blued", 0)
        k.lathe([(-0.0030, 0), (-0.0020, 0.0014), (0, 0.0019), (0.0020, 0.0014), (0.0030, 0)], "copper", (0, 0.7240, 0.0775), sides=14)
        for y in (0.1000, 0.1560):
            for z in (LO, HI):
                k.tube(y, y + 0.0016, 0.0142 if y < .12 else 0.0133, "copper", (0, 0, z), sides=32)
        fore = Loft([(0.1420, 0.0200, 0.0205, 0.0170, 2.8), (0.1900, 0.0210, 0.0215, 0.0190, 2.6), (0.2700, 0.0215, 0.0212, 0.0185, 2.4), (0.3400, 0.0235, 0.0195, 0.0160, 2.3), (0.3800, 0.0265, 0.0165, 0.0125, 2.2)], 5)
        bed = k.cut_tube(0.12, 0.45, 0.0119, (0, 0, LO), sides=28)
        fore.build(k, "walnut_gloss", 36, cuts=(bed,))
        Loft([(0.3800, 0.0265, 0.0167, 0.0127, 2.2), (0.3825, 0.0267, 0.0167, 0.0127, 2.2)], 1).build(k, "copper", 36, cuts=(bed,))
        Loft([(0.3825, 0.0267, 0.0164, 0.0124, 2.2), (0.3980, 0.0285, 0.0135, 0.0095, 2.1)], 5).build(k, "cal_black", 36, (0, 0.006), cuts=(bed,))
        chequer(k, fore, 0.45, 2.7, -66, -4, 6, "walnut_gloss", "walnut_gloss")
        k.text("CALLOWAY & FINCH", (0.0119, 0.2500, HI + 0.001), 0.0062, "copper", 1, spacing=1.3, depth=0.0005)
        k.text("SPORTING ARMS  VANTRY", (-0.0119, 0.2500, HI + 0.001), 0.0055, "copper", -1, spacing=1.3, depth=0.0005)
        with k.node("std_muzzle", (0, 0.7340, (LO + HI) / 2), parent="barrels"):
            for z in (LO, HI):
                k.lathe([(0.7335, 0.0090), (0.7335, 0.0116), (0.7370, 0.0120), (0.7590, 0.0120), (0.7630, 0.0108), (0.7630, 0.0088), (0.7335, 0.0088)], "copper", (0, 0, z), sides=32)
                k.tube(0.7345, 0.7360, 0.0089, "bore", (0, 0, z))
        k.empty("mount_muzzle", (0, 0.7340, (LO + HI) / 2))
        k.empty("muzzle", (0, 0.7630, (LO + HI) / 2))
        k.empty("eject", (0, 0.0950, HI))
        k.empty("hand_left", (0, 0.2600, 0.0030))
    with k.node("bolt", (0, 0.0880, 0.0470)):  # the locking bar between the barrels
        k.box((0, 0.0920, (LO + HI) / 2), (0.0240, 0.0050, 0.0060), "milled", 0.0008)
    lower(k, mark, -0.0100)
    k.empty("hand_right", (0, 0, 0))
    k.empty("eye", (0, -0.1200, 0.0710))
    SIZES["cal_brace"] = k.export("guns")


if __name__ == "__main__":
    import sys
    for make in (sporting, regent, brace):
        if len(sys.argv) < 2 or make.__name__ in sys.argv[1:]:
            make()
