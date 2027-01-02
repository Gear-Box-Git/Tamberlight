"""Pouches that hang in the loops of a chest plate (client/gear/chest_load.gd): one for a magazine, one for a grenade,
one for a dressing. Each is made at a round size, its back at y 0 and its middle at the origin, and the game stretches
it to what is in it. Cloth is named "canvas_olive" and webbing "dray_olive"; the game swaps both for the chest's maker.

    python art/gear/pouches.py
"""
import math

from kit import Kit, smooth  # first: it loads Blender, which provides the next two

import bmesh
from mathutils import Vector

CLOTH, WEB, DARK = "canvas_olive", "dray_olive", "rubber"
# Width, height and depth of every pouch here. chest_load.gd knows these too.
WIDE, TALL, DEEP = 0.060, 0.050, 0.030


def sack(k, wide, tall, deep, mat, full=0.10, steps=12, open_top=False, low=0.0):
    """A sewn bag that is fuller in the middle than at its seams, its back flat against the plate."""
    bm = bmesh.new()
    rows = []
    for j in range(steps + 1):
        v = j / steps
        z = (v - 0.5) * tall + low
        # Gathered at the bottom seam, and a little at the mouth.
        fat = (1 - 0.30 * (1 - min(v / 0.22, 1)) ** 2) * (1 + full * math.sin(math.pi * min(v * 1.15, 1)))
        row = []
        for i in range(24):
            q = math.tau * i / 24
            s, c = math.sin(q), math.cos(q)
            r = (abs(s) ** 5 + abs(c) ** 5) ** (-1 / 5)
            x, y = s * r, c * r
            fold = 0.02 * math.sin(3 * q + 9 * v) + 0.012 * math.sin(7 * q - 17 * v)
            row.append(bm.verts.new((x * wide / 2 * (0.97 + 0.03 * fat + fold * 0.5), max(0.0, (y + 1) / 2) * deep * (fat + fold * 2), z)))
        rows.append(row)
    if open_top:  # turned over at the mouth, and dark inside
        for shrink, drop in ((0.93, 0.0), (0.90, 0.006)):
            rows.append([bm.verts.new((v.co.x * shrink, deep / 2 + (v.co.y - deep / 2) * shrink, v.co.z - drop)) for v in rows[steps]])
    for a, b in zip(rows, rows[1:]):
        for i in range(24):
            j = (i + 1) % 24
            bm.faces.new((a[i], a[j], b[j], b[i]))
    bm.faces.new(rows[0][::-1])
    bm.faces.new(rows[-1])
    ob = k._add(bm, mat, angle=60)
    ob["plain"] = True
    return ob


def ribbon(k, points, wide, mat, thick=0.0016, n=4):
    """Webbing laid along (y, z) points in front of the middle."""
    path = [Vector(p) for p in smooth(points, n)]
    out = []
    for i, p in enumerate(path):
        along = (path[min(i + 1, len(path) - 1)] - path[max(i - 1, 0)]).normalized()
        out.append(p + Vector((-along.y, along.x)) * thick)
    return k.plate([tuple(p) for p in path] + [tuple(p) for p in reversed(out)], wide, mat, 0.0004, segments=1)


def loops(k, tall):
    """The two straps that hold it to the plate, which show above and below."""
    for s in (1, -1):
        k.box((s * WIDE * 0.27, 0.0008, 0), (0.011, 0.0028, tall * 1.16), WEB, 0.0006, segments=1)


def stitches(k, z, wide, y):
    for i in range(9):
        k.box(((i - 4) * wide / 9, y, z), (0.0032, 0.0008, 0.0008), "cord", 0)


def snap(k, y, z):
    k.lathe([(0, 0), (0, 0.0042), (0.0012, 0.0042), (0.0022, 0.0028), (0.0022, 0)], "dark_steel", (0, y, z), sides=10)


def magazine():
    k = Kit("pouch_magazine")
    loops(k, TALL)
    sack(k, WIDE, TALL, DEEP, CLOTH, 0.06, open_top=True)
    # A band sewn round the mouth and one round the belly.
    k.plate([(-0.0002, TALL * 0.34), (DEEP * 1.055, TALL * 0.34), (DEEP * 1.055, TALL * 0.505), (-0.0002, TALL * 0.505)], WIDE * 1.03, WEB, 0.0012, segments=2,
            cuts=[k.cut_box((0, DEEP / 2, TALL * 0.5), (WIDE * 0.92, DEEP * 0.90, TALL * 0.5))])
    stitches(k, TALL * 0.36, WIDE * 0.92, DEEP * 1.055)
    k.box((0, DEEP * 0.54, -TALL * 0.16), (WIDE * 1.035, DEEP * 1.10, 0.0090), WEB, 0.0012)
    # The strap over the top that keeps the magazine in, and the tab to pull it by.
    k.box((0, DEEP * 1.10, -TALL * 0.02), (0.0150, 0.0024, TALL * 0.66), WEB, 0.0008)
    snap(k, DEEP * 1.10 + 0.0012, -TALL * 0.20)
    k.box((0, DEEP * 1.14, -TALL * 0.38), (0.0120, 0.0020, 0.0080), DARK, 0.0006)
    k.export("pouches")


def strap():
    """From the front of a pouch over the top of whatever stands in it, which is at z 0, and down behind."""
    k = Kit("pouch_strap")
    ribbon(k, [(DEEP * 1.10, -0.044), (DEEP * 0.98, -0.022), (DEEP * 0.80, -0.006), (DEEP * 0.62, 0.0010), (DEEP * 0.5, 0.0016), (DEEP * 0.34, 0.0006), (DEEP * 0.12, -0.010), (0.0002, -0.030)][::-1], 0.0110, WEB)
    k.export("pouches")


def grenade():
    k = Kit("pouch_grenade")
    loops(k, TALL)
    sack(k, WIDE, TALL, DEEP, CLOTH, 0.16, open_top=True)
    k.plate([(-0.0002, TALL * 0.40), (DEEP * 1.07, TALL * 0.40), (DEEP * 1.07, TALL * 0.505), (-0.0002, TALL * 0.505)], WIDE * 1.03, WEB, 0.0012,
            cuts=[k.cut_box((0, DEEP / 2, TALL * 0.5), (WIDE * 0.92, DEEP * 0.90, TALL * 0.5))])
    k.box((0, DEEP * 1.13, 0.000), (0.0130, 0.0024, TALL * 0.90), WEB, 0.0008)
    snap(k, DEEP * 1.13 + 0.0012, TALL * 0.10)
    k.export("pouches")


def dressing():
    """Shut, with a flap, and the red tab that says what is in it."""
    k = Kit("pouch_dressing")
    loops(k, TALL)
    sack(k, WIDE, TALL, DEEP * 0.94, "canvas_ivory", 0.16)
    flap = ribbon(k, [(-0.0006, TALL * 0.44), (DEEP * 0.10, TALL * 0.535), (DEEP * 0.70, TALL * 0.535), (DEEP * 1.10, TALL * 0.44), (DEEP * 1.17, TALL * 0.16), (DEEP * 1.17, -TALL * 0.02)], WIDE * 1.04, "canvas_ivory", 0.0022)
    flap["plain"] = True
    stitches(k, TALL * 0.03, WIDE * 0.92, DEEP * 1.19 + 0.0016)
    k.box((0, DEEP * 1.20, -TALL * 0.06), (0.0130, 0.0026, TALL * 0.34), "warn_red", 0.0008)
    # A cross, as sewn badges are: two strips of cloth.
    for size in ((0.0150, 0.0010, 0.0046), (0.0046, 0.0012, 0.0150)):
        k.box((0, DEEP * 1.17 + 0.0024, TALL * 0.27), size, "warn_red", 0.0003, segments=1)
    k.export("pouches")


if __name__ == "__main__":
    for make in (magazine, strap, grenade, dressing):
        make()
