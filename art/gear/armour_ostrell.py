"""Ostrell armour: flat angled plates in warship grey over a tan uniform, a slit window, a radio and room for magazines.
Light "Scout", medium "Line", heavy "Breach", and the powered "Bulwark", which carries itself on its own legs."""
import math
import sys

import kit  # noqa: F401  (loads Blender first)
import bmesh
from mathutils import Vector

from worn import JOINTS, TORSO_SKIN as BODY, Ball, Worn, limb

GREY, DARK, STEEL, RUBBER, WEB = "ostrell_grey", "ostrell_dark", "dark_steel", "rubber", "canvas_olive"
LEVEL = {"light": 0, "medium": 1, "heavy": 2, "powered": 3}


# ---- shapes ------------------------------------------------------------------
def slab(k, skin, rows, mat, cols=2, off=0.008, thick=0.010, bevel=0.0016, ridge=0.0, flare=None):
    """Flat-faced plate. rows: (t, first angle, last angle) from one end to the other; unequal rows cut the corners.
    ridge raises the middle columns, flare[j] adds height to row j."""
    layers = []
    bm = bmesh.new()
    for top in (0, 1):
        grid = []
        for j, (t, a0, a1) in enumerate(rows):
            h = off + (thick if top else 0) + (flare[j] if flare else 0)
            grid.append([bm.verts.new(skin.at(t, a0 + (a1 - a0) * i / cols, h + (ridge if 0 < i < cols else 0))) for i in range(cols + 1)])
        layers.append(grid)
    n = len(rows) - 1
    for g in layers:
        for j in range(n):
            for i in range(cols):
                bm.faces.new((g[j][i], g[j][i + 1], g[j + 1][i + 1], g[j + 1][i]))
    edge = [(0, i) for i in range(cols)] + [(j, cols) for j in range(n)] + [(n, i) for i in range(cols, 0, -1)] + [(j, 0) for j in range(n, 0, -1)]
    for q, (j, i) in enumerate(edge):
        j2, i2 = edge[(q + 1) % len(edge)]
        bm.faces.new((layers[0][j][i], layers[0][j2][i2], layers[1][j2][i2], layers[1][j][i]))
    return k._add(bm, mat, bevel, 2, angle=9)


def cut(t0, t1, a0, a1, corner=0.18):
    """Rows for a plate with its four corners cut off."""
    dt, da = (t1 - t0) * corner, (a1 - a0) * corner
    return [(t0, a0 + da, a1 - da), (t0 + dt, a0, a1), (t1 - dt, a0, a1), (t1, a0 + da, a1 - da)]


def side(s, rows):
    """Mirror torso rows onto the left."""
    return rows if s > 0 else [(t, -b, -a) for t, a, b in rows]


def hull(k, rows, mat, bevel=0.003, at=(0, 0, 0), cuts=(), angle=9):
    """Stack of flat-sided loops: rows of (z, [(x, y)...]) closed top and bottom."""
    bm = bmesh.new()
    loops = [[bm.verts.new((x + at[0], y + at[1], z + at[2])) for x, y in pts] for z, pts in rows]
    for a, b in zip(loops, loops[1:]):
        for i in range(len(a)):
            j = (i + 1) % len(a)
            bm.faces.new((a[i], a[j], b[j], b[i]))
    bm.faces.new(loops[0])
    bm.faces.new(loops[-1])
    return k._add(bm, mat, bevel, 2, cuts, angle=angle)


def eight(w, front, back, nose, nape, cheek, ear, grow=0.0):
    """Eight-sided loop: half width, front and back y, half widths of the front and back faces, y where the sides start and end."""
    g, h = grow, grow * 0.41
    pts = [(nose + h, front + g), (w + g, cheek + h), (w + g, ear - h), (nape + h, back - g)]
    return pts + [(-x, y) for x, y in reversed(pts)]


def hexbolt(k, skin, t, a, off, r=0.0045):
    k.bolt(skin, t, a, off, r, "steel", True, 0.6)


def pouch(k, skin, t, a, off, size, mat=WEB, flap=DARK):
    w, h, d = size
    k.block(skin, t, a, off, size, mat, 0.004)
    k.block(skin, t, a, off + d - 0.001, (w * 1.05, h * 0.42, 0.004), mat, 0.0015, shift=(0, h * 0.31, 0))
    k.block(skin, t, a, off + d + 0.002, (w * 0.28, h * 0.50, 0.003), flap, 0.001, shift=(0, h * 0.20, 0))


# ---- helmet ------------------------------------------------------------------
def helmet(w):
    if w == "powered":
        return bulwark_helmet()
    k, n = Worn(f"ostrell_{w}_helmet"), LEVEL[w]
    g = (0.0, 0.006, 0.012)[n]

    def loop(width, front, back, nose, nape, cheek=0.060, ear=-0.085, grow=0.0):
        return eight(width, front, back, nose, nape, cheek, ear, g + grow)

    lo, hi = 1.636, 1.692 - 0.008 * n
    with k.on("chest"):
        k.seat(0.106, "canvas_olive" if n == 1 else DARK, STEEL, 2)
        k.lathe([(1.490, 0.084), (1.490, 0.106), (1.498, 0.112), (1.520, 0.112), (1.526, 0.107), (1.526, 0.103), (1.518, 0.101)], STEEL, (0, -0.002, 0), (90, 0, 0), 8 * 5)
        k.gasket(1.526, 0.1015, seg=40)
        if n:  # neck guard, in flat lengths
            r, top = (0.124, 1.556) if n == 1 else (0.134, 1.590)
            for i in range(8):
                q = math.radians(i * 45)
                if n == 1 and i in (2, 6):
                    continue
                high = top - 0.014 if i in (7, 0, 1) else top
                wide = r * 0.418
                rows = [(1.492, r), (high, r + 0.016)]
                bm = bmesh.new()
                f, x = Vector((math.sin(q), math.cos(q), 0)), Vector((math.cos(q), -math.sin(q), 0))
                vs = [[bm.verts.new(f * (rr + o) + x * sx * wide * (1 + 0.13 * j) + Vector((0, -0.002, z))) for sx, o in ((-1, 0), (1, 0), (1, 0.009), (-1, 0.009))]
                      for j, (z, rr) in enumerate(rows)]
                bm.faces.new(vs[0])
                bm.faces.new(vs[1])
                for c in range(4):
                    bm.faces.new((vs[0][c], vs[0][(c + 1) % 4], vs[1][(c + 1) % 4], vs[1][c]))
                k._add(bm, GREY, 0.002, 2, angle=20)
    with k.on("head"):
        # Neck cloth, jaw, window, crown, then the back shell that joins jaw to crown.
        k._skin(Ball((0, -0.004, 1.600), (0.092, 0.104, 0.095)), 0.3, 0.96, "skin_cloth", 8, 24)
        hull(k, [(1.552, loop(0.074, 0.096, -0.090, 0.030, 0.040, 0.040, -0.060)), (1.580, loop(0.100, 0.134, -0.122, 0.034, 0.052)),
                 (1.620, loop(0.113, 0.146, -0.140, 0.044, 0.060)), (lo, loop(0.113, 0.142, -0.142, 0.050, 0.062))], GREY)
        hull(k, [(lo - 0.012, loop(0.1075, 0.1335, -0.10, 0.050, 0.050)), (hi + 0.012, loop(0.1075, 0.1335, -0.10, 0.050, 0.050))], "visor_blue", 0.0015)
        hull(k, [(hi, loop(0.115, 0.146, -0.144, 0.054, 0.062)), (hi + 0.020, loop(0.114, 0.138, -0.144, 0.052, 0.062)),
                 (1.762, loop(0.094, 0.092, -0.118, 0.044, 0.050, 0.044, -0.074)), (1.788, loop(0.056, 0.048, -0.074, 0.028, 0.032, 0.020, -0.045))], GREY)
        rear = [(-0.113 - g, 0.046), (-0.113 - g, -0.085), (-0.062, -0.142 - g), (0.062, -0.142 - g), (0.113 + g, -0.085), (0.113 + g, 0.046)]
        hull(k, [(lo - 0.002, rear), (hi + 0.002, rear)], GREY, 0.0)
        # Dark lip round the window.
        for z in (lo, hi):
            edge = [p for p in loop(0.1135, 0.1435, -0.143, 0.051, 0.062, grow=0.0004)]
            path = [edge[-3], edge[-2], edge[-1], edge[0], edge[1], edge[2]]
            path[0], path[-1] = (path[1][0], 0.026), (path[-2][0], 0.026)
            k.sweep([(x, y, z) for x, y in path], 0.0034, DARK, 6, n=0)
        # Ear pieces.
        for s in (1, -1):
            x = s * (0.112 + g)
            k.lathe([(0, 0), (0, 0.031), (0.012, 0.031), (0.018, 0.025), (0.018, 0)], DARK, (x, -0.026, 1.640), (0, 0, -90 * s), 8)
            k.lathe([(0.016, 0), (0.016, 0.014), (0.022, 0.012), (0.022, 0)], "steel", (x, -0.026, 1.640), (0, 0, -90 * s), 16)
            for i in range(3):  # breather slots in the jaw
                k.box((s * (0.078 + g + i * 0.007), 0.107 + g - i * 0.0085, 1.601), (0.004, 0.006, 0.020), "bore", 0, (0, 0, -s * 50))
            if n:  # cheek plates
                k.plate([(0.062, 1.632), (-0.010, 1.632), (-0.030, 1.604), (-0.022, 1.568), (0.034, 1.562), (0.056, 1.588)], 0.010, GREY, 0.002, x=s * (0.114 + g))
        k.box((0.104 + g, -0.058, 1.700), (0.014, 0.016, 0.026), DARK, 0.002)
        k.tube(0, 0.075, 0.0016, "bore", (0.104 + g, -0.058, 1.708), rot=(90, 0, 0), sides=8)
        if n == 0:
            k.text("OH", (0, 0.1265, 1.7215), 0.013, "ink_pale", rot=(38, 0, 180))
        if n:  # raised rib over the crown and lamp
            hull(k, [(hi + 0.028, eight(0.021, 0.137 + g, -0.140 - g, 0.013, 0.013, 0.128, -0.130)), (1.770, eight(0.019, 0.090 + g, -0.114 - g, 0.012, 0.012, 0.080, -0.105)),
                     (1.7955 + g * 0.4, eight(0.016, 0.046, -0.068, 0.010, 0.010, 0.038, -0.060))], DARK, 0.002)
            y, z = (0.050, 1.722) if n == 1 else (0.030, 1.766)
            k.box((-0.110 - g * (3 - 2 * n) + (0.006 if n == 2 else 0), y, z), (0.036, 0.040, 0.020), DARK, 0.003)
            k.box((-0.110 - g * (3 - 2 * n) + (0.006 if n == 2 else 0), y + 0.0205, z), (0.026, 0.002, 0.013), "lamp", 0.0005)
        if n == 2:  # brow shade and side slabs
            hull(k, [(1.690, loop(0.121, 0.166, -0.02, 0.062, 0.09, 0.066, -0.01)), (1.700, loop(0.121, 0.166, -0.02, 0.062, 0.09, 0.066, -0.01)),
                     (1.726, loop(0.116, 0.136, -0.02, 0.054, 0.09, 0.056, -0.01))], GREY, 0.002)
            for s in (1, -1):
                k.plate([(0.010, 1.752), (-0.092, 1.746), (-0.104, 1.680), (-0.070, 1.670), (0.010, 1.684)], 0.012, GREY, 0.002, x=s * 0.131)
            k.plate([(-0.166, 1.600), (-0.166, 1.700), (-0.150, 1.728), (-0.146, 1.590)], 0.110, GREY, 0.002)
    k.empty("lamp", (-0.110 - g, 0.075, 1.722), parent="head")
    return k.export("armour")


# ---- chest -------------------------------------------------------------------
def radio(k, a=40):
    k.block(BODY, 1.372, a, 0.024, (0.040, 0.084, 0.026), DARK, 0.004)
    k.block(BODY, 1.376, a, 0.0495, (0.028, 0.018, 0.0015), "screen", 0.0004)
    k.block(BODY, 1.377, a, 0.0510, (0.016, 0.003, 0.0004), "readout", 0)
    for i in range(4):
        k.block(BODY, 1.356 - i * 0.006, a, 0.050, (0.024, 0.0025, 0.001), "bore", 0)
    p, _ = BODY.frame(1.408, a, 0.030)
    k.tube(0, 0.066, 0.0036, RUBBER, (p.x + 0.010, p.y, p.z), rot=(90, 0, 0), sides=10)


def chest(w):
    if w == "powered":
        return bulwark_chest()
    k, n = Worn(f"ostrell_{w}_chest"), LEVEL[w]
    thick = (0.010, 0.015, 0.021)[n]
    top = 0.012 + thick
    with k.on("chest"):
        # Dark carrier under the plates, then the split front.
        k.patch(BODY, (1.185, 1.425), (-54, 54), DARK, 0.004, 0.006, 9, across=12, along=5, bevel=0.0015)
        low = (1.262, 1.205, 1.196)[n]
        out = (38, 44, 48)[n]
        for s in (1, -1):
            slab(k, BODY, side(s, [(low, 1.8, out - 14), (low + 0.028, 1.8, out), (1.360, 1.8, out), (1.408, 1.8, out - 14)]), GREY, 2, 0.010, thick, 0.002, ridge=0.003)
            hexbolt(k, BODY, 1.394, s * 6, top + 0.0005)
            hexbolt(k, BODY, low + 0.014, s * 6, top + 0.0005)
            for i in range(3):  # vents
                k.block(BODY, low + 0.036 + i * 0.009, s * (out - 11), top + 0.001, (0.026, 0.0034, 0.0012), "bore", 0, shift=(0, 0, -0.0006))
            # Straps over the shoulder.
            k.harness(s, 0.086, 1.390, 1.360, 0.040, 0.0045, DARK)
            k.block(BODY, 1.418, s * 42, 0.010, (0.044, 0.014, 0.007), "steel", 0.002)
        k.words(BODY, 1.372, 22, top + 0.0036, "117", 0.017, "ink_pale")
        k.words(BODY, 1.376, -22, top + 0.0036, "OSTRELL HEAVY", 0.0065, "ink_pale")
        slab(k, BODY, cut(1.200, 1.415, 150, 210, 0.15), GREY, 3, 0.003, 0.009)
        k.band(BODY, (1.225, 1.262), DARK, 0.003, 0.004, (52, 308))
        if n >= 1:  # sides and the row under the collar
            for s in (1, -1):
                slab(k, BODY, side(s, cut(1.190, 1.300, 62, 116, 0.16)), GREY, 2, 0.008, 0.010 if n == 1 else 0.011)
        if n == 2:  # throat and second layer
            for s in (1, -1):
                slab(k, BODY, side(s, [(1.405, 2, 42), (1.432, 2, 50), (1.452, 2, 44)]), GREY, 2, 0.012, 0.012, 0.002, flare=[0.012, 0.008, 0.0])
                slab(k, BODY, side(s, cut(1.300, 1.392, 7, 36, 0.2)), DARK, 1, 0.033, 0.009, 0.002)
        radio(k, 47)
        # Magazines across the front.
        spots = ((-17, 17), (-39, -13, 13, 39), (-47, -28, -9.5, 9.5, 28, 47))[n]
        for a in spots:
            z = 1.150 if n else 1.205
            k.block(BODY, z, a, 0.006, (0.046, 0.086, 0.026), WEB, 0.004)
            k.block(BODY, z, a, 0.009, (0.036, 0.022, 0.018), STEEL, 0.002, shift=(0, 0.048, 0))
            k.block(BODY, z, a, 0.031, (0.014, 0.070, 0.0035), DARK, 0.001, shift=(0, 0.008, 0))
            k.block(BODY, z, a, 0.031, (0.049, 0.012, 0.003), DARK, 0.001, shift=(0, -0.022, 0))
    with k.on("spine"):
        if n:
            for s in (1, -1):
                slab(k, BODY, side(s, cut(1.052, 1.108, 2.5, 36, 0.2)), GREY, 2, 0.006, thick * 0.8)
                slab(k, BODY, side(s, cut(1.060, 1.150, 60 if n == 1 else 52, 96, 0.2)), GREY, 2, 0.004 if n == 2 else 0.006, thick * (0.42 if n == 2 else 0.7))
        else:
            k.band(BODY, (1.115, 1.150), DARK, 0.003, 0.004)
    with k.on("hips"):
        k.band(BODY, (0.996, 1.036), DARK, 0.004, 0.006, bevel=0.0015)
        k.block(BODY, 1.016, 0, 0.010, (0.056, 0.040, 0.010), STEEL, 0.004)
        k.block(BODY, 1.016, 0, 0.0195, (0.036, 0.022, 0.003), "steel", 0.0015)
        for a in ((-62,), (-34, -62), (-34, 34, -62))[n]:
            pouch(k, BODY, 0.992, a, 0.011, (0.052, 0.066, 0.026))
        # Holster, right side.
        k.block(BODY, 0.985, 122, 0.008, (0.060, 0.050, 0.010), DARK, 0.004)
        k.block(BODY, 0.985, 122, 0.017, (0.048, 0.082, 0.022), DARK, 0.007, shift=(0, -0.006, 0))
        k.block(BODY, 0.985, 122, 0.020, (0.030, 0.050, 0.020), "bore", 0.004, turn=14, shift=(0.010, 0.050, 0))
        k.block(BODY, 0.985, 122, 0.038, (0.012, 0.060, 0.0035), WEB, 0.001, shift=(0, 0.020, 0))
        if n == 2:  # groin and hip lames
            slab(k, BODY, [(0.985, -16, 16), (0.955, -17, 17), (0.932, -10, 10)], GREY, 2, 0.012, 0.012, 0.002, ridge=0.004)
    return k.export("armour")


# ---- arms --------------------------------------------------------------------
def arms(w):
    if w == "powered":
        return bulwark_arms()
    k, n = Worn(f"ostrell_{w}_arms"), LEVEL[w]
    thick = (0.007, 0.011, 0.015)[n]
    for s in (1, -1):
        upper, fore = limb("upper_arm", s), limb("forearm", s)
        with k.on("upper_arm", s):
            # Lames from the top down, each tucked under the one above.
            count = (2, 3, 4)[n]
            first, step = -0.17, (0.20, 0.195, 0.19)[n]
            reach = (54, 62, 72)[n]
            for i in range(count):
                t0 = first + i * step
                h = 0.012 + (count - 1 - i) * (0.003, 0.0045, 0.007)[n]
                wide = reach - i * 5
                # The upper two make way for a collar together.
                with k.on("shoulder" if i == 0 or n and i == 1 else "upper_arm", s):
                    slab(k, upper, [(t0, 90 - wide * 0.72, 90 + wide * 0.72), (t0 + step * 0.45, 90 - wide, 90 + wide), (t0 + step * 1.02, 90 - wide, 90 + wide), (t0 + step * 1.22, 90 - wide * 0.8, 90 + wide * 0.8)],
                         GREY, 3, h, thick, 0.002, flare=[-0.022 if i == 0 else 0.0, 0.0, 0.003 + n * 0.003, 0.004 + n * 0.004])
                    for a in (-0.72, 0.72) if i else ():
                        hexbolt(k, upper, t0 + step * 0.92, 90 + wide * a, h + thick + 0.003 + n * 0.002, 0.004)
            k.band(upper, (0.36, 0.42) if n == 0 else (0.60, 0.65), DARK, 0.003, 0.003, (150, 390))
        with k.on("forearm", s):
            slab(k, fore, cut(0.22, 0.82, 28 if n < 2 else 14, 132 if n < 2 else 150, 0.16), GREY, 3, 0.007, thick, 0.002)
            for t in (0.32, 0.72):
                k.band(fore, (t - 0.025, t + 0.025), DARK, 0.003, 0.003, (125, 395))
            if n:
                slab(k, fore, cut(-0.10, 0.17, 120, 240, 0.26), GREY, 2, 0.013, 0.010, 0.002, ridge=0.012)
                if s > 0:  # the left one carries the slate there
                    k.block(fore, 0.50, 80, 0.018 + n * 0.004, (0.040, 0.066, 0.009), DARK, 0.002)
            if n == 2:
                slab(k, fore, cut(0.28, 0.76, 58, 108, 0.2), DARK, 1, 0.022, 0.012, 0.002)
    return k.export("armour")


# ---- legs --------------------------------------------------------------------
def legs(w):
    if w == "powered":
        return bulwark_legs()
    k, n = Worn(f"ostrell_{w}_legs"), LEVEL[w]
    thick = (0.007, 0.011, 0.016)[n]
    for s in (1, -1):
        thigh, shin = limb("thigh", s), limb("shin", s)
        with k.on("thigh", s):
            for t in (0.24, 0.46):
                k.band(thigh, (t - 0.018, t + 0.018), DARK, 0.003, 0.003)
            if n == 2:
                slab(k, thigh, cut(0.20, 0.62, -34, 50, 0.16), GREY, 3, 0.008, thick, 0.002)
                slab(k, thigh, [(0.185, 60, 120), (0.42, 56, 124), (0.56, 72, 110)], GREY, 2, 0.012, thick, 0.002, flare=[0, 0.010, 0.014])
            else:
                pouch(k, thigh, 0.34, 20 if n else 60, 0.007, (0.082, 0.098, 0.028))
                if n:
                    pouch(k, thigh, 0.34, 88, 0.007, (0.074, 0.098, 0.028))
            # Plate above the knee.
            if n:
                slab(k, thigh, cut(0.63, 0.82, -46, 46, 0.2), GREY, 3, 0.009, thick, 0.002)
        with k.on("knee", s):
            k.knee_pad(s, (-0.100, 0.100), (-45, 45), 0.003)  # under the lowest of its flat faces
            slab(k, shin, [(-0.115, -34, 34), (-0.06, -52, 52), (0.055, -52, 52), (0.115, -30, 30)], GREY, 2 if n < 2 else 3, 0.014, thick + 0.003, 0.002, ridge=0.008)
            if n == 2:
                for a in (72, -72):  # knee wings
                    slab(k, shin, [(-0.075, *sorted((a - 14, a + 14))), (0.03, *sorted((a - 18, a + 18))), (0.085, *sorted((a - 8, a + 8)))], GREY, 1, 0.012, 0.014, 0.002)
        with k.on("shin", s):
            k.band(shin, (0.02, 0.055), DARK, 0.003, 0.003, (50, 310))
            low = (0.50, 0.70, 0.735)[n]
            wide = (34, 50, 62)[n]
            slab(k, shin, [(0.155, -wide * 0.8, wide * 0.8), (0.21, -wide, wide), (low - 0.10, -wide * 0.95, wide * 0.95), (low, -wide * 0.55, wide * 0.55)], GREY, 2, 0.008, thick, 0.002, ridge=0.004)
            for t in ((0.30, 0.42), (0.30, 0.60), (0.30, 0.60))[n]:
                k.band(shin, (t - 0.018, t + 0.018), DARK, 0.003, 0.003, (wide - 4, 364 - wide))
            if n:
                for a in (-0.7, 0.7):
                    hexbolt(k, shin, 0.235, wide * a, 0.0085 + thick)
            if n == 2:
                slab(k, shin, cut(0.18, 0.62, 132, 228, 0.18), GREY, 2, 0.008, thick, 0.002)
    return k.export("armour")


# ---- boots and gloves --------------------------------------------------------
def boots(w):
    if w == "powered":
        return bulwark_boots()
    k, n = Worn(f"ostrell_{w}_boots"), LEVEL[w]
    for s in (1, -1):
        shin, fore = limb("shin", s), limb("forearm", s)
        with k.on("foot", s):
            foot = k.boot(s, DARK, RUBBER, thick=(0.014, 0.018, 0.024)[n], tread=0.007, heel=RUBBER, fat=1.02 + 0.03 * n)
            if n:  # toe cap
                slab(k, foot, [(0.74, -84, 84), (0.80, -92, 92), (0.93, -92, 92), (0.985, -80, 80)], GREY if n == 2 else RUBBER, 6, 0.003, 0.006 + n * 0.002, 0.002)
            for i in range(5):  # laces up the instep
                t = 0.62 - i * 0.055
                k.line(foot, [(t, -34), (t - 0.012, 0), (t - 0.03, 34)], 0.0021, "cord", 0.002, 5, n=3)
                k.line(foot, [(t, 34), (t - 0.012, 0), (t - 0.03, -34)], 0.0021, "cord", 0.003, 5, n=3)
            if n == 2:
                slab(k, foot, cut(0.42, 0.68, -52, 52, 0.2), GREY, 2, 0.006, 0.010, 0.002)
        with k.on("shin", s):
            high = (0.80, 0.785, 0.785)[n]
            k.band(shin, (high, 1.02), DARK, 0.002, 0.007, steps=28, bevel=0.002)
            k.band(shin, (high - 0.004, high + 0.02), RUBBER, 0.004, 0.008, steps=28, bevel=0.002)
            for i in range(4):
                t = high + 0.055 + i * 0.045
                k.line(shin, [(t, -26), (t + 0.018, 0), (t + 0.036, 26)], 0.0021, "cord", 0.011, 5, n=3)
                k.line(shin, [(t, 26), (t + 0.018, 0), (t + 0.036, -26)], 0.0021, "cord", 0.012, 5, n=3)
            if n:
                for a in (90, -90):
                    slab(k, shin, cut(0.83, 0.99, a - 30, a + 30, 0.22), GREY, 1, 0.010, 0.009, 0.002)
        # Glove: cuff, faceted back plate, knuckle bar. Fingers belong to the body.
        x, y, z = JOINTS["hand"]
        back = Ball((x * s + 0.008 * s, y + 0.010, z - 0.055), (0.027, 0.046, 0.058), 2.6, s)
        with k.on("hand", s):
            slab(k, back, cut(0.22, 0.60, 54, 126, 0.2), GREY if n else DARK, 2, 0.001, 0.005 + n * 0.002, 0.001)
            for i in range(4):
                k.box((x * s + 0.034 * s, y + 0.041 - i * 0.021, z - 0.091), (0.011 + n * 0.002, 0.018, 0.018), GREY if n == 2 else DARK, 0.003)
        with k.on("forearm", s):
            k.band(fore, (0.89, 1.00), DARK, 0.006, 0.006, steps=24, bevel=0.002)
            if n:
                slab(k, fore, cut(0.885, 0.995, 40, 140, 0.2), GREY, 2, 0.0135, 0.006, 0.0015)
    return k.export("armour")


# ---- pack --------------------------------------------------------------------
def webbing(k, y, z0, z1, wide, gap=0.030, slope=0.0):
    """Rows of flat loops across a pack, sewn down at even steps. The face is at y."""
    rows = int((z1 - z0) / gap)
    for i in range(rows):
        z = z0 + gap * (i + 0.5)
        k.box((0, y - 0.0015 + slope * (z - z0), z), (wide, 0.004, 0.014), WEB, 0.0008)
        count = max(3, int(wide / 0.034))
        for j in range(count + 1):
            k.box((-wide / 2 + 0.004 + (wide - 0.008) * j / count, y - 0.004 + slope * (z - z0), z), (0.004, 0.002, 0.015), DARK, 0)


def pack(w):
    if w == "powered":
        return bulwark_pack()
    k, n = Worn(f"ostrell_{w}_pack"), LEVEL[w]
    wide, z0, z1, deep = ((0.25, 1.130, 1.440, 0.095), (0.32, 1.030, 1.465, 0.130), (0.37, 0.930, 1.480, 0.165))[n]
    y = -0.158
    back = y - deep
    with k.on("chest"):
        k.box((0, -0.150, 1.310), (0.180, 0.022, 0.200), DARK, 0.004)
        # Body: flat back, slanted top and bottom.
        k.plate([(y, z0 + 0.010), (y, z1), (y - deep * 0.45, z1), (back, z1 - 0.055), (back, z0 + 0.045), (y - deep * 0.60, z0)], wide, GREY, 0.005)
        for s in (1, -1):  # corner frame
            k.plate([(y + 0.002, z0), (y + 0.002, z1 + 0.008), (y - deep * 0.47, z1 + 0.008), (back - 0.008, z1 - 0.052), (back - 0.008, z0 + 0.042), (y - deep * 0.62, z0 - 0.008)], 0.016, DARK, 0.002,
                    x=s * (wide / 2 - 0.006), holes=[[(y - 0.022, z0 + 0.055), (y - 0.022, z1 - 0.025), (y - deep * 0.42, z1 - 0.025), (back + 0.018, z1 - 0.070), (back + 0.018, z0 + 0.062)]])
        webbing(k, back - 0.001, z0 + 0.050, z1 - 0.062 - (0.10 if n else 0), wide - 0.040)
        if n:  # hard lid on the upper back with the air readout
            k.box((0, back - 0.010, z1 - 0.108), (wide * 0.60, 0.024, 0.080), DARK, 0.005)
            k.box((0, back - 0.0225, z1 - 0.094), (wide * 0.30, 0.002, 0.016), "readout", 0.0005)
            for i in range(3):
                k.box((0, back - 0.0225, z1 - 0.120 - i * 0.008), (wide * 0.40, 0.002, 0.0035), "bore", 0)
            for s in (1, -1):  # side pockets
                r = 0.050 if n == 1 else 0.060
                k.plate([(y - 0.020, z0 + 0.05), (y - 0.020, z0 + 0.24), (y - deep * 0.55, z0 + 0.24), (y - deep * 0.85, z0 + 0.20), (y - deep * 0.85, z0 + 0.05)], r, WEB, 0.006, x=s * (wide / 2 + r / 2 + 0.002))
                k.box((s * (wide / 2 + r / 2 + 0.002), y - deep * 0.45, z0 + 0.225), (r + 0.004, deep * 0.62, 0.040), DARK, 0.006)
        else:
            k.box((0, back - 0.004, z1 - 0.064), (wide * 0.36, 0.010, 0.022), DARK, 0.002)
            k.box((0, back - 0.0095, z1 - 0.064), (wide * 0.24, 0.002, 0.009), "readout", 0.0005)
        if n == 2:  # air bottles up top, bedroll plate below
            k.lathe([(-0.165, 0), (-0.165, 0.030), (-0.152, 0.040), (0.152, 0.040), (0.165, 0.030), (0.165, 0)], DARK, (0, y - 0.072, z1 + 0.036), (0, 0, 90), 8)
            for x in (-0.09, 0.09):
                k.box((x, y - 0.072, z1 + 0.036), (0.026, 0.084, 0.084), GREY, 0.010)
        # Grab handle.
        top = z1 + (0.090 if n == 2 else 0.0)
        if n < 2:
            k.sweep([(-0.050, y - 0.030, top - 0.004), (-0.044, y - 0.030, top + 0.024), (0.044, y - 0.030, top + 0.024), (0.050, y - 0.030, top - 0.004)], 0.0065, RUBBER, 8, n=0)
        if n:
            k.text("OSTRELL HEAVY", (0, back - 0.0225, z1 - 0.0775), 0.0085, "ink_pale", rot=(90, 0, 0))
    return k.export("armour")


# ---- Bulwark, the powered suit -------------------------------------------------
def motor(k, at, r, wide, s, mat=GREY):
    """Round drive motor with its axle across the body."""
    rot = (0, 0, -90 * s)
    k.lathe([(-wide * 0.5, 0), (-wide * 0.5, r * 0.92), (-wide * 0.3, r), (wide * 0.3, r), (wide * 0.42, r * 0.88), (wide * 0.42, 0)], mat, at, rot, 16, 0.002)
    k.lathe([(wide * 0.3, 0), (wide * 0.3, r * 0.62), (wide * 0.56, r * 0.58), (wide * 0.56, r * 0.30), (wide * 0.50, r * 0.28), (wide * 0.50, 0)], STEEL, at, rot, 24)
    for i in range(6):
        q = math.tau * i / 6
        c = Vector(at) + Vector((s * wide * 0.42, math.cos(q) * r * 0.76, math.sin(q) * r * 0.76))
        k.lathe([(-0.002, 0), (-0.002, 0.006), (0.005, 0.006), (0.006, 0.004), (0.006, 0)], "steel", tuple(c), rot, 6)


def beam(k, a, b, wide, deep, mat=GREY, bevel=0.004):
    """Square strut between two points. deep is front to back."""
    a, b = Vector(a), Vector(b)
    axis = (b - a).normalized()
    x = Vector((1, 0, 0))
    x = (x - axis * x.dot(axis)).normalized()
    y = axis.cross(x)
    bm = bmesh.new()
    rows = [[bm.verts.new(p + x * sx * wide / 2 + y * sy * deep / 2) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for p in (a, b)]
    bm.faces.new(rows[0])
    bm.faces.new(rows[1])
    for i in range(4):
        bm.faces.new((rows[0][i], rows[0][(i + 1) % 4], rows[1][(i + 1) % 4], rows[1][i]))
    return k._add(bm, mat, bevel, 2, angle=20)


def ram(k, a, b, r=0.013):
    """Hydraulic ram: dark sleeve and bright rod."""
    a, b = Vector(a), Vector(b)
    m = a.lerp(b, 0.58)
    k.sweep([tuple(a), tuple(m)], r, STEEL, 14, n=0)
    k.sweep([tuple(a.lerp(b, 0.5)), tuple(b)], r * 0.55, "steel", 12, n=0)
    for p in (a, b):
        k.lathe([(-r * 1.1, 0), (-r * 1.1, r * 1.3), (r * 1.1, r * 1.3), (r * 1.1, 0)], STEEL, tuple(p), (0, 0, 90), 14)


def bulwark_helmet():
    """A low turret sunk in the collar of the hull."""
    k = Worn("ostrell_powered_helmet")

    def loop(w, f, b, nose, nape, cheek=0.070, ear=-0.090):
        return eight(w, f, b, nose, nape, cheek, ear)
    with k.on("chest"):  # Closes the well inside the collar wall, which showed the bare neck from above.
        k.seat(0.114, DARK, STEEL, 3, high=1.556)
    with k.on("head"):
        hull(k, [(1.545, loop(0.125, 0.150, -0.140, 0.055, 0.065)), (1.600, loop(0.146, 0.186, -0.160, 0.060, 0.075)), (1.640, loop(0.146, 0.182, -0.164, 0.066, 0.078))], GREY, 0.004)
        hull(k, [(1.625, loop(0.134, 0.164, -0.12, 0.062, 0.06)), (1.685, loop(0.134, 0.164, -0.12, 0.062, 0.06))], "visor_blue", 0.0015)
        hull(k, [(1.674, loop(0.150, 0.200, -0.166, 0.072, 0.080)), (1.690, loop(0.150, 0.196, -0.166, 0.072, 0.080)), (1.752, loop(0.126, 0.122, -0.140, 0.056, 0.064)),
                 (1.792, loop(0.080, 0.062, -0.088, 0.038, 0.042, 0.030, -0.055))], GREY, 0.004)
        rear = [(-0.146, 0.026), (-0.146, -0.090), (-0.078, -0.164), (0.078, -0.164), (0.146, -0.090), (0.146, 0.026)]
        hull(k, [(1.636, rear), (1.678, rear)], GREY, 0)
        for x in (-0.050, 0.050):  # bars in front of the window
            k.box((x, 0.172, 1.656), (0.010, 0.012, 0.046), STEEL, 0.002)
        for s in (1, -1):
            k.box((s * 0.156, 0.045, 1.722), (0.030, 0.070, 0.036), DARK, 0.005)
            k.box((s * 0.156, 0.081, 1.722), (0.022, 0.002, 0.024), "lamp", 0.0005)
            k.plate([(0.020, 1.752), (-0.096, 1.744), (-0.110, 1.600), (-0.040, 1.582), (0.020, 1.610)], 0.016, GREY, 0.003, x=s * 0.150)
            for i in range(4):
                k.box((s * (0.096 + i * 0.008), 0.151 - i * 0.0098, 1.602), (0.005, 0.008, 0.030), "bore", 0, (0, 0, -s * 51))
        hull(k, [(1.700, eight(0.030, 0.186, -0.168, 0.020, 0.020, 0.170, -0.150)), (1.762, eight(0.028, 0.110, -0.134, 0.018, 0.018, 0.098, -0.122)), (1.803, eight(0.024, 0.052, -0.080, 0.015, 0.015, 0.040, -0.070))], DARK, 0.003)
    k.empty("lamp", (0, 0.205, 1.722), parent="head")
    return k.export("armour")


def bulwark_chest():
    k = Worn("ostrell_powered_chest")

    def loop(w, f, b, nose, nape, cheek, ear):
        return eight(w, f, b, nose, nape, cheek, ear)
    with k.on("chest"):
        # One thick hull: narrow at the ribs where the arms swing, wide and deep at the front.
        hull(k, [(1.165, loop(0.176, 0.170, -0.136, 0.085, 0.10, 0.085, -0.085)), (1.215, loop(0.184, 0.236, -0.140, 0.100, 0.11, 0.100, -0.085)),
                 (1.350, loop(0.184, 0.262, -0.142, 0.110, 0.12, 0.110, -0.090)), (1.440, loop(0.176, 0.216, -0.142, 0.104, 0.12, 0.085, -0.090)),
                 (1.486, loop(0.158, 0.165, -0.138, 0.090, 0.11, 0.070, -0.085))], GREY, 0.005)
        # Collar wall the helmet sits down into.
        r = 0.170
        for i in range(8):
            q = math.radians(i * 45)
            high = 1.548 if i in (0, 1, 7) else 1.590
            k.box((math.sin(q) * r, math.cos(q) * (r + 0.010) - 0.004, (1.480 + high) / 2), (r * 0.80, 0.020, high - 1.480), GREY, 0.004, (0, 0, -45 * i))
        # Split front plate standing off the hull, and its handling eyes.
        for s in (1, -1):
            pts = [(0.006, 1.232), (0.076, 1.232), (0.096, 1.258), (0.096, 1.334), (0.006, 1.334)]
            bm = bmesh.new()
            face = lambda z: 0.236 + (z - 1.215) * 0.1926
            back = [bm.verts.new((s * x, face(z) - 0.004, z)) for x, z in pts]
            front = [bm.verts.new((s * x, face(z) + 0.022, z)) for x, z in pts]
            bm.faces.new(back)
            bm.faces.new(front)
            for i in range(5):
                j = (i + 1) % 5
                bm.faces.new((back[i], back[j], front[j], front[i]))
            k._add(bm, GREY, 0.003, 2, angle=12)
            for x, z in ((0.018, 1.246), (0.018, 1.322), (0.084, 1.322)):
                k.lathe([(-0.002, 0), (-0.002, 0.008), (0.005, 0.008), (0.007, 0.005), (0.007, 0)], "steel", (s * x, face(z) + 0.022, z), (0, 0, 0), 6)
            # Rails down the flanks and grab handles.
            k.sweep([(s * 0.150, 0.198, 1.392), (s * 0.164, 0.226, 1.386), (s * 0.170, 0.216, 1.270), (s * 0.154, 0.180, 1.258)], 0.0085, RUBBER, 10, n=3)
        k.text("BULWARK", (0.050, 0.2755, 1.306), 0.017, "ink_pale", rot=(101, 0, 180))
        k.text("04", (-0.050, 0.2755, 1.302), 0.030, "ink_pale", rot=(101, 0, 180))
        for i in range(5):  # intake
            k.box((0, 0.246 - i * 0.0068, 1.378 + i * 0.012), (0.120, 0.012, 0.0055), "bore", 0.001, (30, 0, 0))
        k.box((0, 0.228, 1.200), (0.110, 0.030, 0.034), DARK, 0.005)
        k.box((0, 0.2435, 1.200), (0.080, 0.002, 0.014), "screen", 0.0005)
        k.box((-0.012, 0.2448, 1.200), (0.048, 0.001, 0.006), "readout", 0)
    with k.on("spine"):
        for i, (z, d) in enumerate(((1.128, 0.012), (1.092, 0.008), (1.056, 0.005))):  # belly lames
            slab(k, BODY, [(z + 0.024, -74, 74), (z, -80, 80), (z - 0.018, -72, 72)], GREY if i % 2 == 0 else DARK, 5, d, 0.014, 0.003)
        k.band(BODY, (1.045, 1.150), RUBBER, 0.004, 0.006, (70, 290))
    with k.on("hips"):
        k.band(BODY, (0.975, 1.036), STEEL, 0.006, 0.020, bevel=0.004, steps=20)
        slab(k, BODY, [(1.030, -26, 26), (0.955, -30, 30), (0.905, -14, 14)], GREY, 2, 0.022, 0.018, 0.003, ridge=0.010)
        slab(k, BODY, [(1.030, 150, 210), (0.950, 148, 212), (0.910, 164, 196)], GREY, 2, 0.022, 0.016, 0.003)
        for s in (1, -1):  # hip shells
            slab(k, BODY, side(s, [(0.972, 40, 76), (0.925, 36, 80), (0.895, 44, 72)]), GREY, 1, 0.016, 0.016, 0.003)
            slab(k, BODY, side(s, [(0.972, 106, 144), (0.915, 104, 146), (0.880, 112, 138)]), GREY, 1, 0.016, 0.016, 0.003)
        for s in (1, -1):  # yoke out to the hip motors
            # No wider than this, or the forearms of someone standing at ease hang in them.
            k.box((s * 0.186, 0, 0.990), (0.040, 0.100, 0.060), STEEL, 0.006)
            motor(k, (s * 0.210, 0.0, 0.930), 0.054, 0.040, s)
    return k.export("armour")


def bulwark_arms():
    k = Worn("ostrell_powered_arms")
    for s in (1, -1):
        upper, fore = limb("upper_arm", s), limb("forearm", s)
        with k.on("upper_arm", s):
            slab(k, upper, cut(0.44, 0.88, 30, 150, 0.15), GREY, 3, 0.012, 0.022, 0.003)
            k.band(upper, (0.50, 0.92), RUBBER, 0.004, 0.006, steps=20)  # from below the block: higher up it met the collar
        with k.on("shoulder", s):
            # Shoulder block: a faceted box over the joint.
            outline = [(0.160, 1.478), (0.215, 1.545), (0.318, 1.520), (0.368, 1.440), (0.362, 1.330), (0.318, 1.322), (0.306, 1.410), (0.270, 1.462)]
            bm = bmesh.new()
            loops = []
            for y, f in ((-0.118, 0.84), (-0.085, 1.0), (0.080, 1.0), (0.120, 0.84)):
                mx, mz = 0.270, 1.440
                loops.append([bm.verts.new((s * (mx + (x - mx) * f), y, mz + (z - mz) * f)) for x, z in outline])
            for a, b in zip(loops, loops[1:]):
                for i in range(len(a)):
                    j = (i + 1) % len(a)
                    bm.faces.new((a[i], a[j], b[j], b[i]))
            bm.faces.new(loops[0])
            bm.faces.new(loops[-1])
            k._add(bm, GREY, 0.004, 2, angle=9)
            k.box((s * 0.3665, 0, 1.385), (0.012, 0.110, 0.060), DARK, 0.003, (0, s * 3, 0))
            k.text("04", (s * 0.3745, 0, 1.385), 0.040, "ink_pale", rot=(90, 0, 90 * s))
        with k.on("forearm", s):
            j = Vector(JOINTS["forearm"])
            motor(k, (s * (j.x + 0.074), j.y, j.z), 0.046, 0.034, s)
            hullrows = [(0.14, 0, 360), (0.24, 0, 360), (0.74, 0, 360), (0.86, 0, 360)]
            bm = bmesh.new()
            # Thin on the side towards the body, which the arms cross when aiming.
            loops = [[bm.verts.new(fore.at(t, 22.5 + a * 45, h if a < 4 else 0.010 + h * 0.15)) for a in range(8)] for (t, *_), h in zip(hullrows, (0.012, 0.032, 0.036, 0.018))]
            for a, b in zip(loops, loops[1:]):
                for i in range(8):
                    q = (i + 1) % 8
                    bm.faces.new((a[i], a[q], b[q], b[i]))
            bm.faces.new(loops[0])
            bm.faces.new(loops[-1])
            k._add(bm, GREY, 0.004, 2, angle=9)
            slab(k, fore, cut(0.30, 0.70, 62, 118, 0.2), DARK, 1, 0.034, 0.014, 0.003)
            ram(k, fore.at(0.10, 0, 0.022), fore.at(0.62, 0, 0.046), 0.011)
    return k.export("armour")


def bulwark_legs():
    k = Worn("ostrell_powered_legs")
    for s in (1, -1):
        thigh, shin = limb("thigh", s), limb("shin", s)
        knee, hip, ankle = Vector(JOINTS["shin"]), Vector(JOINTS["thigh"]), Vector(JOINTS["foot"])
        kx = knee.x + 0.106
        with k.on("thigh", s):
            slab(k, thigh, cut(0.20, 0.80, -42, 64, 0.14), GREY, 3, 0.016, 0.028, 0.004)
            slab(k, thigh, cut(0.28, 0.74, 140, 220, 0.16), GREY, 2, 0.012, 0.020, 0.003)
            k.band(thigh, (0.24, 0.76), RUBBER, 0.004, 0.006, steps=24)
            # Strut from the hip motor to the knee motor.
            beam(k, (s * 0.222, 0, 0.870), (s * kx, 0.008, 0.545), 0.032, 0.058)
            ram(k, (s * 0.222, 0.050, 0.850), (s * kx, 0.056, 0.560), 0.012)
        with k.on("knee", s):
            k.knee_pad(s, (-0.130, 0.115), (-41, 49), 0.010)
            slab(k, shin, [(-0.150, -30, 36), (-0.07, -48, 58), (0.07, -48, 58), (0.13, -30, 36)], GREY, 3, 0.022, 0.028, 0.004, ridge=0.008)
        with k.on("shin", s):
            motor(k, (s * kx, knee.y, knee.z), 0.056, 0.046, s)
            slab(k, shin, [(0.17, -46, 56), (0.24, -56, 70), (0.66, -56, 70), (0.76, -40, 50)], GREY, 3, 0.014, 0.030, 0.004, ridge=0.006)
            slab(k, shin, cut(0.18, 0.74, 130, 230, 0.16), GREY, 2, 0.012, 0.026, 0.003)
            k.band(shin, (0.18, 0.74), RUBBER, 0.004, 0.006, steps=24)
            beam(k, (s * kx, 0.004, 0.450), (s * (ankle.x + 0.100), -0.012, 0.180), 0.030, 0.052)
            ram(k, (s * kx, -0.046, 0.440), (s * (ankle.x + 0.098), -0.054, 0.220), 0.011)
    return k.export("armour")


def bulwark_boots():
    k = Worn("ostrell_powered_boots")
    for s in (1, -1):
        shin, fore = limb("shin", s), limb("forearm", s)
        x, y, z = JOINTS["foot"]
        cx = x + 0.012
        with k.on("foot", s):
            def loop(w, f, b, nose, nape):
                return [(s * cx + px, py) for px, py in eight(w, f, b, nose, nape, f - 0.05, b + 0.035)]
            hull(k, [(0.000, loop(0.084, 0.232, -0.120, 0.044, 0.050)), (0.028, loop(0.088, 0.240, -0.126, 0.048, 0.054))], RUBBER, 0.004)
            hull(k, [(0.026, loop(0.084, 0.236, -0.122, 0.046, 0.052)), (0.072, loop(0.082, 0.226, -0.120, 0.042, 0.050)), (0.110, loop(0.074, 0.140, -0.114, 0.040, 0.046)),
                     (0.142, loop(0.066, 0.076, -0.096, 0.036, 0.042))], GREY, 0.004)
            motor(k, (s * (x + 0.092), -0.012, 0.110), 0.036, 0.032, s, STEEL)
            for i in range(4):
                k.box((s * cx, 0.200 - i * 0.022, 0.0885 + i * 0.0098), (0.070, 0.006, 0.006), DARK, 0.001, (-24, 0, 0))
        with k.on("shin", s):
            k.band(shin, (0.80, 1.00), RUBBER, 0.003, 0.012, steps=24, bevel=0.003)
        with k.on("forearm", s):
            k.band(fore, (0.88, 1.00), STEEL, 0.006, 0.016, steps=16, bevel=0.003)
        hx, hy, hz = JOINTS["hand"]
        back = Ball((hx * s + 0.008 * s, hy + 0.010, hz - 0.055), (0.029, 0.048, 0.060), 2.6, s)
        with k.on("hand", s):
            slab(k, back, cut(0.12, 0.66, 40, 140, 0.18), GREY, 2, 0.002, 0.014, 0.002)
            for i in range(4):
                k.box((hx * s + 0.038 * s, hy + 0.041 - i * 0.021, hz - 0.094), (0.018, 0.019, 0.024), DARK, 0.003)
    return k.export("armour")


def bulwark_pack():
    k = Worn("ostrell_powered_pack")
    with k.on("chest"):
        k.box((0, -0.156, 1.310), (0.200, 0.030, 0.240), DARK, 0.004)
        k.plate([(-0.166, 1.010), (-0.166, 1.500), (-0.240, 1.540), (-0.330, 1.500), (-0.372, 1.420), (-0.372, 1.120), (-0.320, 1.010)], 0.360, GREY, 0.008)
        # The cell: a drawer with its charge showing.
        k.box((0, -0.376, 1.268), (0.210, 0.030, 0.250), DARK, 0.006)
        k.box((0, -0.390, 1.268), (0.180, 0.012, 0.220), "steel", 0.004)
        k.box((0, -0.3965, 1.322), (0.130, 0.004, 0.060), "screen", 0.001)
        for i in range(6):
            k.box((-0.050 + i * 0.020, -0.3988, 1.322), (0.013, 0.001, 0.036), "readout" if i < 5 else DARK, 0)
        k.text("CELL 1800", (0, -0.3965, 1.272), 0.016, "ink_pale", rot=(90, 0, 0))
        k.sweep([(-0.060, -0.394, 1.205), (-0.056, -0.424, 1.205), (0.056, -0.424, 1.205), (0.060, -0.394, 1.205)], 0.0085, RUBBER, 10, n=0)
        for s in (1, -1):
            # Cooling fins and exhausts.
            for i in range(8):
                k.box((s * 0.192, -0.262, 1.120 + i * 0.030), (0.040, 0.130, 0.008), STEEL, 0.001)
            k.box((s * 0.182, -0.262, 1.225), (0.020, 0.150, 0.260), DARK, 0.003)
            k.lathe([(1.440, 0), (1.440, 0.040), (1.570, 0.040), (1.585, 0.034), (1.585, 0.026), (1.550, 0.026), (1.550, 0)], STEEL, (s * 0.120, -0.262, 0), (90, 0, 0), 28)
            k.hose([(s * 0.140, -0.300, 1.030), (s * 0.146, -0.300, 0.992), (s * 0.146, -0.226, 0.992), (s * 0.140, -0.226, 1.030)], 0.014, n=6, rib=0.009, sides=10)
        for x in (-0.15, 0.15):
            for z in (1.060, 1.460):
                k.lathe([(-0.002, 0), (-0.002, 0.010), (0.006, 0.010), (0.008, 0.007), (0.008, 0)], "steel", (x, -0.346 if z < 1.2 else -0.352, z), (0, 0, 180), 6)
    return k.export("armour")


if __name__ == "__main__":
    want = sys.argv[1:]
    names = {f.__name__: f for f in (helmet, chest, arms, legs, boots, pack)}
    for weight in LEVEL:
        if any(v in LEVEL for v in want) and weight not in want:
            continue
        for name, make in names.items():
            if name in want or not any(v in names for v in want):
                make(weight)
