"""Cargo that people carry: parcel and mail sack.

Origin: middle of the bottom, as the server places crates. +Y is away from the person carrying
it, +Z up. Everything stays inside the cube that `crate_edge_m` gives in data/goods, because
that cube is what the server stacks and collides.

Beside each model goes a .json: where the hands go and where a label fits.

    python art/gear/cargo.py [name...]
"""
import json
import math
import random
import sys

import kit  # noqa: F401  (loads bpy, which bmesh needs)
import bmesh
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from kit import OUT, Kit

CONDENSED = "BarlowCondensed-SemiBold.ttf"


class Cargo(Kit):
    def __init__(self, name, edge):
        super().__init__(f"{name}_out_lod0")
        self.folder = OUT.parent / "cargo" / name
        self.info = {"edge": edge, "hands": {}, "labels": []}

    def hands(self, x, z):
        """Hands on both sides. The palm goes 2 cm outside x (PALM in cargo_crate.gd). The bar they close round, or lie flat across, is upright."""
        for name, s in (("left", -1), ("right", 1)):
            self.info["hands"][name] = {"pos": godot((s * x, 0, z)), "bar": [0, 1, 0]}

    def card(self, face, at, size):
        """Blank card for the name of what is inside. face: back (towards the person), front or top."""
        rot, faces = {"back": ((90, 0, 0), (0, -1, 0)), "front": ((90, 0, 180), (0, 1, 0)), "top": ((0, 0, 0), (0, 0, 1))}[face]
        thick = 0.0016
        self.box(at, (*size, thick), "paper", 0.0004, rot)
        front = [p + n * thick / 2 for p, n in zip(at, faces)]
        self.empty(face, front)
        self.info["labels"].append({"pos": godot(front), "faces": godot(faces), "size": list(size)})

    def done(self):
        self.export(self.folder)
        (self.folder / f"{self.folder.name}.json").write_text(json.dumps(self.info) + "\n")
        side = {"format": 1, "forward": [{"front": "front", "back": "back"}], "clips": {}}
        (self.folder / f"{self.name}.anim.json").write_text(json.dumps(side) + "\n")


def godot(p):
    return [round(p[0], 4) + 0.0, round(p[2], 4) + 0.0, round(-p[1], 4) + 0.0]


# ---- parcel ---------------------------------------------------------------
def parcel():
    """Brown card box, taped with Dray's green tape and tied with cord."""
    k = Cargo("parcel", 0.4)
    e, t = 0.192, 0.389
    k.box((0, 0, t / 2 + 0.001), (e * 2, e * 2, t), "kraft", 0.006, segments=3)
    # Flaps meet along the middle, under the tape.
    for s in (1, -1):
        k.box((0, s * (e / 2 - 0.0005), t + 0.0018), (e * 2 - 0.004, e - 0.003, 0.0026), "kraft", 0.001)
    k.box((0, 0, t + 0.0035), (e * 2 + 0.002, 0.056, 0.0012), "dray_green", 0.0004)
    for s in (1, -1):
        k.box((s * (e + 0.0004), 0, t - 0.042), (0.0012, 0.056, 0.090), "dray_green", 0.0004)
        for y in (-0.090, 0.090):                # worn card corners taped over
            k.box((s * (e + 0.0004), y, 0.030), (0.0010, 0.050, 0.030), "tape", 0.0003, (4 * s, 0, 0)) if s > 0 else None
    k.text("DRAY & SONS", (-0.055, 0, t + 0.0042), 0.020, "ink_pale", rot=(0, 0, 0))
    # Cord once round each way, pulled a little into the edges.
    r, o, top = 0.0024, e + 0.0022, t + 0.0050
    x0, y0 = 0.118, 0.128
    k.sweep([(x0, -o, 0.0035), (x0, -o, top), (x0, o, top), (x0, o, 0.0035)], r, "cord", 6, True, n=0)
    k.sweep([(-o, y0, 0.0035), (-o, y0, top), (o, y0, top), (o, y0, 0.0035)], r, "cord", 6, True, n=0)
    k.sweep([(x0 - 0.010, y0 - 0.006, top), (x0, y0 - 0.010, top + 0.003), (x0 + 0.009, y0, top + 0.003), (x0, y0 + 0.009, top + 0.003),
             (x0 - 0.009, y0, top + 0.002)], r, "cord", 6, True)
    for s, turnto in ((1, 0.030), (-1, -0.034)):
        k.sweep([(x0, y0, top + 0.002), (x0 + s * 0.022, y0 + 0.024, top + 0.0025), (x0 + s * 0.046, y0 + 0.004, top), (x0 + s * 0.012, y0 - 0.004, top + 0.0025)], r, "cord", 6)
        k.sweep([(x0, y0, top + 0.001), (x0 + s * 0.012, y0 - 0.022, top), (x0 + turnto, y0 - 0.052, top - 0.001)], r, "cord", 6)
    # A card on top and one facing the person. Old marks and a dent beside them.
    k.card("top", (-0.055, -0.100, t + 0.0040), (0.170, 0.100))
    k.card("back", (-0.040, -e - 0.0004, 0.225), (0.200, 0.120))
    k.card("front", (-0.040, e + 0.0004, 0.225), (0.200, 0.120))
    for s in (1, -1):
        r180 = 0 if s < 0 else 180
        k.text("HANDLE WITH CARE", (-0.040, s * (e + 0.0003), 0.100), 0.021, "ink", rot=(90, 0, r180), font=CONDENSED)
        k.box((-0.040, s * (e + 0.0002), 0.080), (0.170, 0.0006, 0.003), "ink", 0)
    k.lathe_ring([(-0.0002, 0.024), (-0.0002, 0.0265), (0.0004, 0.0265), (0.0004, 0.024), (-0.0002, 0.024)], "warn_red", (0.035, -e, 0.330), sides=28)
    k.text("PAID", (0.035, -e - 0.0003, 0.330), 0.015, "warn_red", rot=(90, 12, 0))
    k.hands(e - 0.016, 0.170)
    k.done()


# ---- mail sack ------------------------------------------------------------
def cloth(k, rows, mat, sides=72, seed=4, lumps=0.010, closed=True):
    """Skin over rings (z, half width x, half width y, squareness, folds). Lumps are what is inside."""
    rnd = random.Random(seed)
    waves = [(rnd.randint(2, 6), rnd.uniform(5, 15), rnd.uniform(0, 6.28), rnd.uniform(0.3, 1)) for _ in range(9)]
    bm = bmesh.new()
    rings = []
    for z, hx, hy, sq, folds in rows:
        ring = []
        for i in range(sides):
            a = math.tau * i / sides
            c, s = math.cos(a), math.sin(a)
            big = (abs(c) ** sq + abs(s) ** sq) ** (-1 / sq)
            lump = sum(w * math.sin(n * a + z * f + p) for n, f, p, w in waves) / 9
            flat = 0.25 if abs(s) > 0.8 and 0.12 < z < 0.38 else 1.0     # smooth behind the cards
            fold = folds * (0.6 * math.sin(11 * a + 0.8 * math.sin(3 * a)) + 0.4 * math.sin(17 * a + 1.0))
            m = 1 + (lump * lumps * 9 * flat * (0.0 if folds > 0.02 else 1.0) / 0.25) * 0.35 + fold
            ring.append(bm.verts.new((hx * big * c * m, hy * big * s * m, z)))
        rings.append(ring)
    for a, b in zip(rings, rings[1:]):
        for i in range(sides):
            j = (i + 1) % sides
            bm.faces.new((a[i], a[j], b[j], b[i]))
    if closed:
        bm.faces.new(rings[0][::-1])
    ob = k._add(bm, mat, angle=75)
    ob["plain"] = True
    return ob


def sewn(k, tree, axis, side, at, size, mat, thick=0.004, n=(5, 9)):
    """A flat piece lying on the cloth. axis: 0 on the sides, 1 on the front and back. at and size: across, up."""
    bm = bmesh.new()
    layers = []
    for lift in (-0.004, thick):
        grid = []
        for j in range(n[1]):
            for i in range(n[0]):
                a, z = at[0] + size[0] * (i / (n[0] - 1) - 0.5), at[1] + size[1] * (j / (n[1] - 1) - 0.5)
                start, way = Vector((a, a, z)), Vector((0, 0, 0))
                start[axis], way[axis] = side * 1.0, -side
                spot, normal, *_ = tree.ray_cast(start, way)
                if normal.dot(way) > 0:
                    normal = -normal
                grid.append(bm.verts.new(spot + normal * lift))
        layers.append(grid)
    low, top = layers
    w, h = n
    for j in range(h - 1):
        for i in range(w - 1):
            q = [j * w + i, j * w + i + 1, (j + 1) * w + i + 1, (j + 1) * w + i]
            bm.faces.new([top[v] for v in q])
            bm.faces.new([low[v] for v in q[::-1]])
    rim = [i for i in range(w)] + [j * w + w - 1 for j in range(1, h)] + [(h - 1) * w + i for i in range(w - 2, -1, -1)] + [j * w for j in range(h - 2, 0, -1)]
    for a, b in zip(rim, rim[1:] + rim[:1]):
        bm.faces.new((low[a], low[b], top[b], top[a]))
    ob = k._add(bm, mat, angle=50)
    ob["plain"] = True


def sack():
    """Heavy canvas sack, full of post, drawn shut with a green cord."""
    k = Cargo("mail_sack", 0.6)
    body = [(0.002, 0.180, 0.145, 2.5, 0), (0.005, 0.215, 0.178, 2.6, 0), (0.018, 0.244, 0.206, 2.7, 0), (0.042, 0.260, 0.222, 2.7, 0)]
    body += [(0.042 + 0.0275 * i, 0.262 - 0.0000215 * i ** 3 + 0.004 * math.sin(i * 1.1), 0.224 - 0.000021 * i ** 3 + 0.004 * math.sin(i * 1.1 + 1), 2.7 - 0.03 * i, 0)
             for i in range(1, 13)]
    # Shoulders gather into the neck in folds, then the mouth opens again above the cord.
    body += [(0.402, 0.205, 0.172, 2.3, 0.012), (0.426, 0.180, 0.150, 2.2, 0.025), (0.446, 0.156, 0.132, 2.1, 0.050),
             (0.466, 0.112, 0.098, 2.0, 0.085), (0.482, 0.074, 0.068, 2.0, 0.11), (0.494, 0.056, 0.052, 2.0, 0.12), (0.506, 0.053, 0.049, 2.0, 0.12),
             (0.518, 0.060, 0.056, 2.0, 0.13), (0.540, 0.080, 0.072, 2.0, 0.15), (0.564, 0.096, 0.088, 2.0, 0.16), (0.588, 0.104, 0.098, 2.0, 0.17),
             (0.592, 0.100, 0.094, 2.0, 0.17), (0.586, 0.092, 0.086, 2.0, 0.17), (0.555, 0.070, 0.064, 2.0, 0.15), (0.525, 0.035, 0.030, 2.0, 0.12)]
    skin = cloth(k, body, "canvas_ivory").data
    tree = BVHTree.FromPolygons([v.co for v in skin.vertices], [p.vertices for p in skin.polygons])
    # Cord round the neck twice, with a knot, a toggle and two ends.
    for z in (0.496, 0.505):
        k.sweep([(0.064 * math.cos(a), 0.060 * math.sin(a), z + 0.003 * math.sin(a * 2)) for a in [math.tau * i / 12 for i in range(12)]], 0.0050, "dray_green", 8, True, n=3)
    k.box((0.0, -0.068, 0.499), (0.030, 0.022, 0.030), "dark_steel", 0.005)
    for s, x, z in ((1, 0.062, 0.395), (-1, -0.050, 0.420)):
        k.sweep([(s * 0.006, -0.072, 0.496), (s * 0.026, -0.110, 0.484), (x * 0.9, -0.158, 0.452), (x, -0.206, z)], 0.0045, "dray_green", 8)
        k.tube(-0.012, 0.012, 0.0062, "steel", (x, -0.2085, z - 0.008), rot=(80, 0, 0), sides=12)
    # Webbing: two straps sewn up each side carry a handle.
    for s in (1, -1):
        for y in (-0.062, 0.062):
            sewn(k, tree, 0, s, (y, 0.235), (0.042, 0.250), "dray_green")
            for z in (0.130, 0.335):
                sewn(k, tree, 0, s, (y, z), (0.030, 0.026), "cord", 0.0055, (3, 3))
        root = tree.ray_cast(Vector((s, 0.062, 0.310)), Vector((-s, 0, 0)))[0].x
        k.sweep([(root, -0.062, 0.325), (s * 0.274, -0.046, 0.310), (s * 0.281, -0.018, 0.303), (s * 0.281, 0.018, 0.303), (s * 0.274, 0.046, 0.310), (root, 0.062, 0.325)],
                0.0050, "dray_green", 10, flat=3.6)
    # Cards in leather holders, front and back.
    for face, s in (("back", -1), ("front", 1)):
        k.box((0, s * 0.2215, 0.250), (0.244, 0.020, 0.164), "leather", 0.004)
        k.card(face, (0, s * 0.2320, 0.250), (0.210, 0.130))
        for x in (-0.110, 0.110):
            k.box((x, s * 0.2325, 0.250), (0.014, 0.004, 0.156), "leather_dark", 0.0012)
        k.box((0, s * 0.2325, 0.178), (0.234, 0.004, 0.014), "leather_dark", 0.0012)
    # A mended tear.
    sewn(k, tree, 1, -1, (0.150, 0.090), (0.080, 0.064), "canvas_olive", 0.003)
    k.hands(0.270, 0.303)
    k.done()


ALL = {"parcel": parcel, "mail_sack": sack}

if __name__ == "__main__":
    for name in sys.argv[1:] or ALL:
        ALL[name]()
