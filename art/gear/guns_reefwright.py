"""Reefwright guns: grown bone arms round a dark core, scales over scales, amber pods, no screws. See GUNS.md."""
import math
import random

import bpy  # first: it makes bmesh and mathutils importable
from guns_calloway import SIZES, Loft
from kit import Kit
from mathutils import Vector, noise


def grow(ob, amount=0.0006, size=90.0, seed=0.0):
    """Make a cast shape look grown: push the surface in and out with soft noise."""
    me = ob.data
    normals = [v.normal.copy() for v in me.vertices]
    for v, n in zip(me.vertices, normals):
        v.co += n * amount * noise.noise(Vector((v.co.x * size + seed, v.co.y * size * 0.6, v.co.z * size)))
    return ob


def bone(k, points, r, mat="reef_bone", sides=10, radii=None, n=4, flat=1.0, knots=0.0008):
    return grow(k.sweep(points, r, mat, sides, n=n, radii=radii, flat=flat), knots, 70, k.random.random() * 50)


def bead(k, at, r, mat="reef_amber", along=1.0, rot=(0, 0, 0)):
    """Smooth resin bead, in place of any screw."""
    prof = [(-r * along * math.cos(math.radians(a)), r * math.sin(math.radians(a))) for a in range(0, 181, 20)]
    prof[0], prof[-1] = (-r * along, 0), (r * along, 0)
    k.lathe(prof, mat, at, rot, 14, angle=80)


def scales(k, rows, mat, slant=0.35, over=0.45, lift=0.0022, sides=24, top=True, build=3):
    """Overlapping shells. rows are Loft sections from muzzle to tail; each scale's tail edge
    rides over the next, and its edge leans back like a fish's."""
    rows = [tuple(r) + (2, 0)[len(r) - 4:] for r in rows]
    for i in range(len(rows) - 1):
        a, b = rows[i], rows[i + 1]
        y0, y1 = a[0], b[0] + (b[0] - a[0]) * over
        mid = [(p + q) / 2 for p, q in zip(a, b)]
        end = [q + (q - p) * over * 0.4 for p, q in zip(a, b)]
        secs = [(y0, a[1], a[2] * 0.97, a[3] * 0.97, *a[4:]),
                ((y0 + y1) / 2, mid[1], mid[2] + lift * 0.7, mid[3] + lift * 0.7, *a[4:]),
                (y1 + 0.0012, end[1], end[2] + lift, end[3] + lift, *a[4:]),
                (y1, end[1], end[2] + lift - 0.0018, end[3] + lift - 0.0018, *a[4:])]
        ob = Loft(secs, build).build(k, mat, sides)
        zc = end[1]
        for v in ob.data.vertices:
            # Lean and scallop the tail edge only.
            tail = max(0.0, min(1.0, (v.co.y - y0) / (y1 - y0)))
            rel = (v.co.z - zc) / max(end[3], 1e-6)
            v.co.y += tail * (-(rel if top else -rel) * slant * abs(y1 - y0) - 0.0016 * math.cos(v.co.x / end[2] * 9))
        grow(ob, 0.0007, 60, i * 9.7)


def pod(k, at, length, r, tilt=0.0):
    """Amber cell in a cage of ribs, capped with a bone knuckle at each end."""
    x, y, z = at
    prof = [(length * (i / 14 - 0.5), r * math.sin(math.pi * (0.045 + 0.91 * i / 14)) ** 0.62) for i in range(15)]
    k.lathe([(prof[0][0], 0)] + prof + [(prof[-1][0], 0)], "reef_amber", at, (tilt, 0, 0), 26, angle=70)
    c, s = math.cos(math.radians(tilt)), math.sin(math.radians(tilt))
    put = lambda px, py, pz: (x + px, y + py * c - pz * s, z + py * s + pz * c)
    for j in range(7):
        a = math.tau * (j + 0.5) / 7
        pts = []
        for i in range(9):
            t = i / 8
            rr = r * math.sin(math.pi * (0.05 + 0.90 * t)) ** 0.62 + 0.0009
            twist = a + 0.35 * math.sin(math.pi * t) * (1 if j % 2 else -0.6)
            pts.append(put(rr * math.cos(twist), length * (t - 0.5) * 1.02, rr * math.sin(twist)))
        bone(k, pts, 0.0016 * (r / 0.02) ** 0.5, sides=8, n=2, radii=(1.5, 0.9, 1.0, 0.9, 1.5), knots=0.0003)
    for e in (-1, 1):
        cap = put(0, e * length * 0.525, 0)
        bead(k, cap, r * 0.40, "reef_bone", 1.0, (tilt, 0, 0))
        bead(k, put(0, e * length * 0.485, 0), r * 0.52, "reef_dark", 0.35, (tilt, 0, 0))


def vines(k, start, end, side, mat="reef_copper", twigs=5, r=0.0011, rng=None):
    """A branching vein lying on a skin at x = side."""
    a, b = Vector(start), Vector(end)
    main = [tuple(a + (b - a) * t / 4 + Vector((0, 0.002 * math.sin(t * 2.2), 0.0015 * math.cos(t * 1.7)))) for t in range(5)]
    main = [(side, y, z) for _, y, z in main]
    k.sweep(main, r, mat, 6, radii=(1.3, 1, 0.6))
    across = Vector((0, -(b - a).z, (b - a).y)).normalized()
    for i in range(twigs):
        t = (i + 0.7) / (twigs + 0.5)
        p = a + (b - a) * t
        way = across * (1 if i % 2 else -1) * 0.011 + (b - a).normalized() * 0.007
        k.sweep([(side, p.y, p.z), (side, p.y + way.y * 0.5, p.z + way.z * 0.62), (side, p.y + way.y, p.z + way.z)], r * 0.7, mat, 5, n=3, radii=(1, 0.4))


def grip(k, top=(-0.004, 0.030), foot=(-0.038, -0.064), rx=0.0135, ry=0.0190, cord=5):
    """Bone handle bound with cord, amber where it meets the body, flared foot."""
    (ty, tz), (fy, fz) = top, foot
    at = lambda t: (ty + (fy - ty) * t, tz + (fz - tz) * t)
    grow(Loft([(*at(0), rx * 1.05, ry * 1.1), (*at(0.2), rx * 1.0, ry * 1.0), (*at(0.55), rx * 1.0, ry * 1.0), (*at(0.82), rx * 0.92, ry * 0.86),
               (*at(0.93), rx * 1.02, ry * 0.98), (*at(1.0), rx * 1.22, ry * 1.20), (*at(1.02), rx * 1.10, ry * 1.08)], 4).build(k, "reef_bone", 24, (0, 0.003)), 0.0006, 70)
    a, b = at(0.27), at(0.82)
    k.wrap((0, *a), (0, *b), rx * 1.02 + 0.0003, ry * 1.02 + 0.0003, 12, 0.0022, "cord", cord)
    bead(k, (0, *at(0.10)), ry * 0.90, "reef_amber", 0.62, (90 - math.degrees(math.atan2(tz - fz, ty - fy)) * -1 + 0, 0, 0))


def trigger(k, y, z):
    with k.node("trigger", (0, y, z + 0.014)):
        bone(k, [(0, y, z + 0.016), (0, y + 0.005, z + 0.002), (0, y + 0.003, z - 0.008), (0, y + 0.0075, z - 0.017)], 0.0023, "reef_dark", 10, radii=(1.5, 1.1, 0.95, 0.8), flat=1.5, knots=0.0002)


def guard(k, pts):
    bone(k, pts, 0.0036, sides=10, radii=(1.35, 1.0, 0.95, 1.0, 1.4), knots=0.0005)


def arms(k, y0, y1, z, spread, r, core_r, sag=0.0, ties=8, x=0.0085, splay=0.004):
    """Upper and lower pairs of bone arms laced together round the core, ending in spikes."""
    length = y1 - y0
    line = lambda up, side: [(side * x * (1.0 + 0.25 * math.sin(math.pi * t)) * (1 - 0.25 * t), y0 + length * t,
                              z + up * (spread * (1 - 0.42 * t) + 0.0025 * math.sin(math.pi * t * 1.4) + splay * max(0, t - 0.86) * 7) - sag * t)
                             for t in (0, 0.14, 0.32, 0.52, 0.72, 0.87, 1.0)]
    for up in (1, -1):
        for side in (1, -1):
            bone(k, line(up, side), r, sides=10, radii=(0.45, 1.20, 1.0, 0.92, 0.85, 0.70, 0.10), knots=0.0011)
    for side in (1, -1):
        for i in range(ties):
            t = 0.17 + 0.62 * i / ties
            t2 = t + 0.62 / ties * (1 if i % 2 else 0.75)
            h0, h1 = spread * (1 - 0.42 * t), spread * (1 - 0.42 * t2)
            up = 1 if i % 2 else -1
            xx = side * x * 1.12
            bone(k, [(xx, y0 + length * t, z + up * h0 - sag * t), (xx * 1.06, y0 + length * (t + t2) / 2, z), (xx, y0 + length * t2, z - up * h1 - sag * t2)],
                 0.0016, sides=7, n=3, knots=0.0003)


def clasp(k, y, z, hx, hz, width=0.013, r=0.0030):
    """Bone band round the arms, pinned with amber beads."""
    band = Loft([(y - width / 2, z, hx, hz, 2.8), (y - width / 4, z, hx + 0.0014, hz + 0.0014, 2.8), (y + width / 4, z, hx + 0.0014, hz + 0.0014, 2.8), (y + width / 2, z, hx, hz, 2.8)], 3)
    inside = Loft([(y - width, z, hx - 0.0022, hz - 0.0022, 2.8), (y + width, z, hx - 0.0022, hz - 0.0022, 2.8)], 1).build(k, "cut", 28)
    grow(band.build(k, "reef_bone", 28, cuts=(k._cutter(inside),)), 0.0004, 80, y * 40)
    for side in (1, -1):
        for dz in (hz * 0.62, -hz * 0.62):
            bead(k, (side * (hx + 0.0008), y, z + dz), r, along=0.7, rot=(0, 0, 90))


def core(k, y0, y1, z, r):
    """The dark working barrel with a lens at the end and collars along it."""
    k.lathe([(y0, 0), (y0, r * 1.15), (y0 + 0.02, r * 1.15), (y0 + 0.024, r), (y1 - 0.030, r), (y1 - 0.028, r * 1.22), (y1 - 0.002, r * 1.22), (y1, r * 1.12), (y1, r * 0.75), (y1 - 0.010, r * 0.62), (y1 - 0.010, 0)],
            "reef_dark", (0, 0, z), sides=28)
    k.lathe([(y1 - 0.0100, r * 0.6), (y1 - 0.0065, r * 0.35), (y1 - 0.0055, 0)], "reef_amber", (0, 0, z), sides=20, angle=80)
    n = max(3, int((y1 - y0) / 0.035))
    for i in range(1, n):
        y = y0 + (y1 - y0) * i / n
        k.tube(y, y + 0.005, r * 1.10, "blued", (0, 0, z), sides=24)
    for side in (1, -1):  # the copper nerve that carries the charge
        k.sweep([(side * r * 0.9, y0, z + r * 0.5), (side * r * 1.05, y0 + (y1 - y0) * 0.3, z + r * 0.3), (side * r * 1.02, y0 + (y1 - y0) * 0.65, z + r * 0.45),
                 (side * r * 1.05, y1 - 0.030, z + r * 0.2)], 0.0013, "reef_copper", 7)


def sight(k, y, z, length, r, stem, parent="body"):
    """Bone spyglass held on a curling stem."""
    with k.node("std_sight", (0, y, z), parent=parent):
        cz = z + stem
        prof = [(-0.5, 0), (-0.5, 0.80), (-0.47, 0.98), (-0.36, 1.0), (-0.30, 0.90), (-0.22, 1.0), (-0.14, 0.89), (-0.06, 0.98), (0.02, 0.88), (0.10, 0.97), (0.18, 0.88), (0.28, 0.99), (0.44, 1.02), (0.5, 0.94), (0.5, 0.72), (0.42, 0.68), (0.42, 0)]
        grow(k.lathe([(length * a, r * b) for a, b in prof], "reef_bone", (0, y, cz), sides=24, angle=60), 0.0004, 90)
        k.lathe([(-0.002, 0), (-0.002, r * 0.66), (0.0018, r * 0.45), (0.0026, 0)], "reef_amber", (0, y + length * 0.43, cz), sides=20, angle=80)
        k.lathe([(0, 0), (-0.0006, r * 0.62), (0.0006, r * 0.62), (0.0006, 0)], "glass", (0, y - length * 0.5, cz), sides=20)
        for e in (-1, 1):
            bone(k, [(0, y + e * length * 0.62, z - 0.003), (0, y + e * length * 0.42, z + stem * 0.18), (0, y + e * length * 0.20, z + stem * 0.62 - r * 0.6), (0, y + e * length * 0.16, cz - r * 0.6)],
                 0.0034, sides=10, radii=(1.6, 0.95, 0.85, 1.1), knots=0.0004, flat=1.3)


def tag(k, at, words, side=1, size=0.0062):
    k.text(words, at, size, "ink", side, font="BarlowCondensed-SemiBold.ttf", depth=0.0004, spacing=1.15)


def stock(k, y0, y1, z_top0, z_low0, z_top1, z_low1, rng):
    """Two bone arms to a butt bow, with a veined copper skin stretched between."""
    top = [(0, y0 + 0.012, z_top0), (0, y0 + (y1 - y0) * 0.35, z_top0 - 0.002), (0, y0 + (y1 - y0) * 0.72, z_top1 + 0.0035), (0, y1, z_top1)]
    low = [(0, y0 + 0.012, z_low0), (0, y0 + (y1 - y0) * 0.35, z_low0 + (z_low1 - z_low0) * 0.27), (0, y0 + (y1 - y0) * 0.72, z_low0 + (z_low1 - z_low0) * 0.72), (0, y1, z_low1)]
    bone(k, top, 0.0092, sides=16, radii=(1.15, 1.0, 1.0, 1.1), knots=0.0012, flat=1.05)
    bone(k, low, 0.0085, sides=16, radii=(1.2, 1.0, 0.95, 1.1), knots=0.0012, flat=1.05)
    skin = []
    from kit import smooth
    skin += [(p[1], p[2]) for p in smooth(top, 5)]
    skin += [(p[1], p[2]) for p in smooth(low, 5)][::-1]
    k.plate(skin, 0.0050, "reef_copper", 0)
    for side in (0.0027, -0.0027):
        for t in (0.20, 0.42, 0.64, 0.86):
            y = y0 + (y1 - y0) * t
            hi = z_top0 + (z_top1 - z_top0) * t - 0.007
            lo = z_low0 + (z_low1 - z_low0) * t ** 1.05 + 0.007
            vines(k, (0, y + 0.004, hi), (0, y - 0.006, lo), side, twigs=3 + int(3 * t))
    zc, hh = (z_top1 + z_low1) / 2, (z_top1 - z_low1) / 2 + 0.013
    bow = Loft([(y1 + 0.006, zc, 0.0085, hh * 0.86, 2.4), (y1 - 0.002, zc, 0.0135, hh * 0.96, 2.4), (y1 - 0.010, zc, 0.0160, hh, 2.4), (y1 - 0.016, zc, 0.0150, hh * 0.98, 2.4)], 4).build(k, "reef_bone", 32, (0, 0.004))
    for v in bow.data.vertices:
        v.co.y += 0.010 * ((v.co.z - zc) / hh) ** 2 * -1 + 0.004
    grow(bow, 0.0008, 60)
    for z in (z_top1, z_low1):
        for s in (1, -1):
            bead(k, (s * 0.0080, y1 + 0.010, z), 0.0052, along=0.8, rot=(0, 0, 90))


def lever(k, y, z, x):
    """A little bone tail on the left that flips up or down."""
    with k.node("mode_lever", (-x, y, z)):
        bead(k, (-x, y, z), 0.0055, along=0.7, rot=(0, 0, 90))
        bone(k, [(-x - 0.0025, y, z), (-x - 0.0045, y + 0.010, z + 0.001), (-x - 0.0040, y + 0.021, z + 0.004)], 0.0022, sides=9, radii=(1.5, 1.0, 0.5), knots=0.0002)


def gill(k, y, z, w, h):
    """The breathing flap at the back that slides with every shot."""
    with k.node("bolt", (0, y, z)):
        for i in range(3):
            grow(Loft([(y - 0.004 - i * 0.007, z, w * (0.95 - i * 0.16), h * (0.95 - i * 0.16)), (y - 0.009 - i * 0.007, z, w * (0.80 - i * 0.16), h * (0.80 - i * 0.16))], 3).build(k, "reef_dark" if i != 1 else "reef_copper", 24, (0.001, 0.002)), 0.0003)


def finish(k, name, muzzle, eject, left, eye):
    for n, p in (("muzzle", muzzle), ("eject", eject), ("hand_right", (0, 0, 0)), ("hand_left", left), ("eye", eye)):
        k.empty(n, p)
    SIZES[name] = k.export("guns")


def tide():
    k = Kit("reef_tide")
    rng = random.Random(41)
    Z = 0.066
    core(k, 0.110, 0.548, Z, 0.0098)
    arms(k, 0.150, 0.556, Z, 0.0190, 0.0072, 0.0098, ties=9)
    clasp(k, 0.255, Z, 0.0165, 0.0255)
    clasp(k, 0.390, Z, 0.0150, 0.0215, 0.011, 0.0026)
    # Pale scales on top run tail over tail to the stock; dark ones close the belly.
    scales(k, [(0.214, Z, 0.0165, 0.0245, 2.3), (0.150, Z + .001, 0.0205, 0.0285, 2.3), (0.098, Z + .001, 0.0225, 0.0305, 2.3), (0.048, Z, 0.0225, 0.0290, 2.3), (0.002, Z - .002, 0.0205, 0.0255, 2.3), (-0.040, Z - .004, 0.0170, 0.0210, 2.3)], "reef_bone")
    scales(k, [(0.196, Z - .024, 0.0110, 0.0105), (0.156, Z - .029, 0.0135, 0.0125), (0.120, Z - .031, 0.0148, 0.0135), (0.086, Z - .031, 0.0150, 0.0135), (0.052, Z - .030, 0.0150, 0.0135), (0.018, Z - .028, 0.0145, 0.0130), (-0.016, Z - .024, 0.0130, 0.0115)], "reef_dark", top=False, lift=0.0016)
    grip(k)
    trigger(k, 0.046, 0.010)
    guard(k, [(0, 0.012, 0.026), (0, 0.016, 0.004), (0, 0.042, -0.018), (0, 0.078, -0.010), (0, 0.092, 0.030)])
    stock(k, -0.040, -0.366, Z + 0.004, Z - 0.026, Z - 0.004, -0.050, rng)
    lever(k, 0.004, Z - 0.022, 0.0172)
    gill(k, -0.052, Z - 0.003, 0.0150, 0.0150)
    # Pod under the arms, held by two hooks.
    with k.node("mag", (0, 0.205, Z - 0.030)):
        pod(k, (0, 0.207, Z - 0.053), 0.150, 0.0200)
    for y, z in ((0.302, Z - 0.053), (0.120, Z - 0.050)):
        bone(k, [(0, y - (0.012 if y > 0.2 else -0.014), z - 0.001), (0, y, z), (0, y + (0.012 if y > .2 else -0.004), z + 0.012), (0, y + (0.016 if y > .2 else 0.0), z + 0.034)], 0.0046, radii=(0.7, 1.0, 1.0, 1.3), knots=0.0005)
    with k.node("std_front_grip", (0, 0.345, Z - 0.018)):
        bone(k, [(0, 0.368, Z - 0.012), (0, 0.352, Z - 0.026), (0, 0.334, Z - 0.036), (0, 0.330, Z - 0.043)], 0.0058, radii=(1.3, 1.1, 0.8, 0.35), knots=0.0004, flat=1.2)
    sight(k, 0.100, Z + 0.032, 0.074, 0.0125, 0.0245)
    tag(k, (0.0246, 0.072, Z + 0.003), "REEFWRIGHT", 1)
    k.empty("mount_sight", (0, 0.100, Z + 0.032))
    k.empty("mount_front_grip", (0, 0.345, Z - 0.018))
    k.empty("mount_light", (0.0150, 0.390, Z + 0.004))
    k.empty("mount_magazine", (0, 0.205, Z - 0.030))
    finish(k, "reef_tide", (0, 0.548, Z), (0, -0.075, Z + 0.004), (0, 0.300, Z - 0.030), (0, -0.090, Z + 0.0565))


def polyp():
    k = Kit("reef_polyp")
    Z = 0.058
    core(k, 0.050, 0.166, Z, 0.0072)
    arms(k, 0.058, 0.171, Z, 0.0135, 0.0048, 0.0072, ties=4, x=0.0065, splay=0.003)
    clasp(k, 0.112, Z, 0.0122, 0.0172, 0.009, 0.0020)
    scales(k, [(0.082, Z, 0.0125, 0.0165, 2.3), (0.050, Z + .001, 0.0148, 0.0190, 2.3), (0.020, Z + .001, 0.0155, 0.0195, 2.3), (-0.008, Z, 0.0145, 0.0180, 2.3), (-0.032, Z - .002, 0.0120, 0.0150, 2.3)], "reef_bone", lift=0.0016, slant=0.18, over=0.30)
    scales(k, [(0.066, Z - .017, 0.0092, 0.0078), (0.042, Z - .020, 0.0108, 0.0088), (0.018, Z - .020, 0.0110, 0.0090), (-0.006, Z - .018, 0.0105, 0.0085)], "reef_dark", top=False, lift=0.0012)
    grip(k, (-0.004, 0.036), (-0.030, -0.058), 0.0122, 0.0175, 8)
    # A thorn that hooks over the hand.
    bone(k, [(0, 0.004, Z - 0.012), (0, -0.026, Z - 0.0155), (0, -0.046, Z - 0.0195), (0, -0.062, Z - 0.0165)], 0.0060, radii=(1.2, 1.2, 0.9, 0.35), flat=1.4, knots=0.0004)
    trigger(k, 0.038, 0.011)
    guard(k, [(0, 0.010, 0.022), (0, 0.016, 0.000), (0, 0.040, -0.012), (0, 0.064, -0.002), (0, 0.074, 0.036)])
    gill(k, -0.030, Z - 0.002, 0.0128, 0.0155)
    with k.node("mag", (0, 0.112, Z - 0.018)):
        pod(k, (0, 0.110, Z - 0.030), 0.064, 0.0120)
    for y, out in ((0.149, 1), (0.077, -1)):
        bone(k, [(0, y - out * 0.004, Z - 0.030), (0, y + out * 0.001, Z - 0.027), (0, y + out * 0.002, Z - 0.012)], 0.0030, radii=(0.8, 1, 1.2), knots=0.0003)
    sight(k, 0.022, Z + 0.0195, 0.034, 0.0068, 0.0125)
    tag(k, (0.0168, 0.028, Z + 0.001), "REEFWRIGHT", 1, 0.0046)
    k.empty("mount_sight", (0, 0.022, Z + 0.0195))
    k.empty("mount_light", (0.0125, 0.112, Z + 0.002))
    k.empty("mount_magazine", (0, 0.112, Z - 0.018))
    finish(k, "reef_polyp", (0, 0.166, Z), (0, -0.055, Z), (0, 0.004, -0.018), (0, -0.42, Z + 0.032))


def fan():
    k = Kit("reef_fan")
    rng = random.Random(9)
    Z = 0.066
    core(k, 0.110, 0.330, Z, 0.0125)
    # Eight short throats spread sideways, webbed like a fan of coral.
    tips = []
    for i in range(8):
        a = math.radians(-21 + 6 * i)
        x0, x1 = 0.0025 * (i - 3.5), 0.0025 * (i - 3.5) + 0.120 * math.tan(a)
        d = -math.degrees(math.atan2(x1 - x0, 0.120))
        length = 0.118 / math.cos(a)
        k.lathe([(0, 0), (0, 0.0040), (length * 0.7, 0.0044), (length * 0.9, 0.0062), (length, 0.0070), (length, 0.0048), (length - 0.012, 0.0034), (length - 0.012, 0)], "reef_dark", (x0, 0.318, Z), (0, 0, d), 14)
        k.lathe([(length - 0.0118, 0.0034), (length - 0.0095, 0.0018), (length - 0.009, 0)], "reef_amber", (x0, 0.318, Z), (0, 0, d), 14, angle=80)
        tips.append((x0, x1))
    for up in (1, -1):
        for i in range(9):
            t = (i - 4) / 4
            x1 = 0.120 * math.tan(math.radians(24 * t)) + 0.011 * t
            bone(k, [(0.0135 * t, 0.300, Z + up * 0.0145), (0.0135 * t + x1 * 0.30, 0.350, Z + up * 0.0125), (0.0135 * t + x1 * 0.72, 0.402, Z + up * 0.0100), (0.0135 * t + x1 * 1.02, 0.446 + 0.004 * (1 - abs(t)), Z + up * 0.0125)],
                 0.0030, sides=8, radii=(1.5, 1.1, 0.95, 0.2), knots=0.0004)
        web = []
        for i in range(13):
            t = (i - 6) / 6
            web.append((0.0135 * t + 0.120 * math.tan(math.radians(24 * t)) * 0.70 + 0.008 * t, 0.400 - 0.006 * (i % 2), Z + up * 0.0100))
        bone(k, web, 0.0024, sides=6, n=2, knots=0.0003)
        web2 = [(0.0135 * t + 0.120 * math.tan(math.radians(24 * t)) * 0.36, 0.358 - 0.004 * (i % 2), Z + up * 0.0122) for i, t in enumerate([j / 4 for j in range(-4, 5)])]
        bone(k, web2, 0.0022, sides=6, n=3, knots=0.0003)
    arms(k, 0.150, 0.330, Z, 0.0190, 0.0072, 0.0125, ties=4, x=0.0100, splay=0.0)
    clasp(k, 0.305, Z, 0.0205, 0.0205, 0.014)
    clasp(k, 0.240, Z, 0.0175, 0.0240, 0.012, 0.0026)
    scales(k, [(0.200, Z, 0.0175, 0.0245, 2.3), (0.146, Z + .001, 0.0215, 0.0285, 2.3), (0.096, Z + .001, 0.0230, 0.0300, 2.3), (0.048, Z, 0.0225, 0.0285, 2.3), (0.004, Z - .002, 0.0200, 0.0250, 2.3), (-0.034, Z - .004, 0.0165, 0.0205, 2.3)], "reef_bone")
    scales(k, [(0.176, Z - .024, 0.0110, 0.0105), (0.140, Z - .029, 0.0135, 0.0125), (0.106, Z - .031, 0.0148, 0.0135), (0.072, Z - .031, 0.0150, 0.0135), (0.038, Z - .029, 0.0148, 0.0132), (0.004, Z - .026, 0.0138, 0.0122)], "reef_dark", top=False, lift=0.0016)
    grip(k)
    trigger(k, 0.046, 0.010)
    guard(k, [(0, 0.012, 0.026), (0, 0.016, 0.004), (0, 0.042, -0.018), (0, 0.078, -0.010), (0, 0.092, 0.030)])
    stock(k, -0.034, -0.288, Z + 0.004, Z - 0.026, Z - 0.004, -0.046, rng)
    gill(k, -0.046, Z - 0.003, 0.0145, 0.0145)
    with k.node("mag", (0, 0.185, Z - 0.030)):
        pod(k, (0, 0.187, Z - 0.056), 0.118, 0.0230)
    for y, z in ((0.262, Z - 0.056), (0.114, Z - 0.053)):
        front = y > 0.2
        bone(k, [(0, y - (0.012 if front else -0.012), z - 0.001), (0, y, z), (0, y + (0.008 if front else -0.003), z + 0.014), (0, y + (0.010 if front else 0.0), z + 0.036)], 0.0046, radii=(0.7, 1.0, 1.0, 1.3), knots=0.0005)
    with k.node("std_front_grip", (0, 0.300, Z - 0.020)):
        bone(k, [(0, 0.312, Z - 0.014), (0, 0.300, Z - 0.028), (0, 0.288, Z - 0.042), (0, 0.286, Z - 0.050)], 0.0062, radii=(1.3, 1.1, 0.85, 0.35), knots=0.0004, flat=1.2)
    sight(k, 0.094, Z + 0.032, 0.040, 0.0105, 0.0190)
    tag(k, (0.0250, 0.072, Z + 0.003), "REEFWRIGHT", 1)
    k.empty("mount_sight", (0, 0.094, Z + 0.032))
    k.empty("mount_front_grip", (0, 0.300, Z - 0.020))
    k.empty("mount_light", (0.0180, 0.240, Z + 0.004))
    k.empty("mount_magazine", (0, 0.185, Z - 0.030))
    finish(k, "reef_fan", (0, 0.448, Z), (0, -0.070, Z + 0.004), (0, 0.270, Z - 0.034), (0, -0.090, Z + 0.051))


if __name__ == "__main__":
    import sys
    for make in (tide, polyp, fan):
        if len(sys.argv) < 2 or make.__name__ in sys.argv[1:]:
            make()
