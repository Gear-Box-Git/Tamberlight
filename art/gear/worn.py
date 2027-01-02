"""Armour kit. Plates are laid onto a stand-in body, so one table of joints and radii sizes them all.

Person faces +Y, up +Z, their right is +X. Every piece is made of nodes named after the part of the
body it rides on (NODES). Each node's pivot is that part's joint, so the game can hang it on a bone.

A Surface is a skin you can lay things on: at(t, a, off) gives the point at t along it, a degrees
round it (0 front, 90 outwards, 180 back, -90 towards the middle) and off metres above the cloth.
"""
import json
import math
from pathlib import Path

import numpy as np

from kit import Kit, smooth  # first: it loads Blender, which provides the next two

import bmesh
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

# Measured from the game's own person in a pressure suit by measure.py, arms hanging.
MEASURED = json.loads((Path(__file__).resolve().parent / "body.json").read_text())
JOINTS = {k: tuple(v) for k, v in MEASURED["joints"].items()}
JOINTS["shoulder"] = JOINTS["upper_arm"]  # caps, which turn only part of the way with the arm
JOINTS["knee"] = JOINTS["shin"]  # and cups, which turn half way with the shin. Draw them on limb("shin")
TIPS = {"upper_arm": "forearm", "forearm": "hand", "thigh": "shin", "shin": "foot"}
SIDED = ("shoulder", "upper_arm", "forearm", "hand", "thigh", "knee", "shin", "foot")
def _mix(table, t):
    if t <= table[0][0]:
        return table[0][1:]
    for a, b in zip(table, table[1:]):
        if t <= b[0]:
            f = (t - a[0]) / (b[0] - a[0])
            f = f * f * (3 - 2 * f) if len(a) > 2 else f
            return [x + (y - x) * f for x, y in zip(a[1:], b[1:])]
    return table[-1][1:]


class Surface:
    def at(self, t, a, off=0.0):
        p = self.skin(t, a)
        return p + self.normal(t, a) * off if off else p

    def normal(self, t, a):
        e = 0.002 * self.unit
        du = self.skin(t, a + 0.5) - self.skin(t, a - 0.5)
        dv = self.skin(t + e, a) - self.skin(t - e, a)
        n = du.cross(dv)
        if n.length < 1e-12:
            n = self.skin(t, a) - self.middle(t)
        n.normalize()
        return n if n.dot(self.skin(t, a) - self.middle(t)) > 0 else -n

    def frame(self, t, a, off=0.0, turn=0.0):
        """Position and rotation of a flat thing on the skin: its x to the viewer's right, y up, z out."""
        z = self.normal(t, a)
        up = self.skin(t + 0.01 * self.unit * self.rise, a) - self.skin(t, a)
        y = (up - z * up.dot(z)).normalized()
        x = y.cross(z)
        m = Matrix((x, y, z)).transposed() @ Matrix.Rotation(math.radians(turn), 3, "Z")
        return self.at(t, a, off), tuple(math.degrees(v) for v in m.to_euler("XYZ"))


def _curve(p, q, r, s, f):
    return 0.5 * (2 * q + (r - p) * f + (2 * p - 5 * q + 4 * r - s) * f * f + (3 * q - p - 3 * r + s) * f ** 3)


def _grid(rows, at, step, t, a):
    """Smooth value from measured rows (one every `step` from `at`) of evenly spaced angles."""
    y = min(max((t - at) / step, 0.0), len(rows) - 1.0)
    j = min(int(y), len(rows) - 2)
    wide = len(rows[0])
    x = (a % 360) / 360 * wide
    i = int(x) % wide
    f, g = x - int(x), y - j
    line = []
    for k in (j - 1, j, j + 1, j + 2):
        r = rows[min(max(k, 0), len(rows) - 1)]
        line.append(_curve(r[i - 1], r[i], r[(i + 1) % wide], r[(i + 2) % wide], f))
    return _curve(*line, g)


class Trunk(Surface):
    """The measured torso. t is height in metres."""
    unit, rise = 1.0, 1

    def __init__(self):
        h, m = MEASURED["heights"], MEASURED["torso"]
        self.at0, self.step, self.rows, self.line = h[0], h[1] - h[0], m["radius"], [[v] * 4 for v in m["middle"]]

    def middle(self, t):
        return Vector((0, _grid(self.line, self.at0, self.step, t, 0), t))

    def skin(self, t, a):
        r = _grid(self.rows, self.at0, self.step, t, a)
        return self.middle(t) + Vector((math.sin(math.radians(a)) * r, math.cos(math.radians(a)) * r, 0))


class Torso(Surface):
    """Any upright shape from a table. t is height in metres."""
    unit, rise = 1.0, 1

    def __init__(self, table, power=2.35):
        self.table, self.power = table, power

    def middle(self, t):
        return Vector((0, _mix(self.table, t)[3], t))

    def skin(self, t, a):
        w, front, back, y = _mix(self.table, t)
        s, c = math.sin(math.radians(a)), math.cos(math.radians(a))
        d = front if c > 0 else back
        r = (abs(s / w) ** self.power + abs(c / d) ** self.power) ** (-1 / self.power)
        return Vector((s * r, y + c * r, t))


class Limb(Surface):
    """t runs 0 to 1 from this joint to the next."""
    rise = -1

    def __init__(self, name, side):
        self.name = name
        flip = Vector((side, 1, 1))
        self.a, self.b = Vector(JOINTS[name]) * flip, Vector(JOINTS[TIPS[name]]) * flip
        along = MEASURED["along"]
        self.at0, self.step, self.rows = along[0], along[1] - along[0], MEASURED["limbs"][name]
        axis = (self.b - self.a)
        self.unit = 1 / axis.length
        axis.normalize()
        self.front = (Vector((0, 1, 0)) - axis * axis.y).normalized()
        self.out = Vector((side, 0, 0))
        self.out = (self.out - axis * self.out.dot(axis) - self.front * self.out.dot(self.front)).normalized()

    def middle(self, t):
        return self.a + (self.b - self.a) * t

    def skin(self, t, a):
        r = _grid(self.rows, self.at0, self.step, t, a)
        return self.middle(t) + (self.front * math.cos(math.radians(a)) + self.out * math.sin(math.radians(a))) * r


class Ball(Surface):
    """Dome or helmet. t is 0 at the top and 1 at the bottom. power above 2 makes it boxier."""
    rise = -1

    def __init__(self, middle, radii, power=2.0, side=1, tilt=0.0):
        self.c, self.r, self.power, self.side, self.tilt = Vector(middle), radii, power, side, tilt
        self.unit = 1 / (math.pi * radii[2])

    def middle(self, t):
        return self.c

    def skin(self, t, a):
        p = math.radians(180 * t)
        d = Vector((math.sin(p) * math.sin(math.radians(a)), math.sin(p) * math.cos(math.radians(a)), math.cos(p)))
        r = sum(abs(v / s) ** self.power for v, s in zip(d, self.r)) ** (-1 / self.power)
        q = Matrix.Rotation(math.radians(self.tilt), 3, "Y") @ (d * r)
        q.x *= self.side
        return self.c + q


class Can(Surface):
    """Upright drum with any outline table [(height, half width, front, back, y)...], for boxy helmets."""
    unit, rise = 1.0, 1

    def __init__(self, table, power=2.0):
        self.t = Torso(table, power)
        self.middle, self.skin = self.t.middle, self.t.skin


TORSO_SKIN = Trunk()


with np.load(Path(__file__).resolve().parent / "body_shell.npz") as _shell:
    SUIT = BVHTree.FromPolygons(_shell["p"].tolist(), _shell["f"].tolist())
# The neck ring of the game's pressure suit, as (y, z) of its front and back edge. Straps pass outside it.
RING = ((0.141, 1.473), (-0.156, 1.545))
RING_WIDE = 0.155


def proud(skin, t, a):
    """How far cloth can stand out past a measured skin here, for straps that must lie on top of folds and pockets."""
    if isinstance(skin, Limb):
        rows = MEASURED["straps"][skin.name]
        j = min(max(round((t - skin.at0) / skin.step), 0), len(rows) - 1)
        i = round((a % 360) / 360 * len(rows[0]))
        most = max(rows[j][(i + k) % len(rows[0])] for k in (-1, 0, 1)) - _grid(skin.rows, skin.at0, skin.step, t, a)
        return min(max(most, 0.0), 0.016)
    if skin is not TORSO_SKIN:
        return 0.0
    most = 0.0
    for da in (-6, 0, 6):
        c, p = skin.middle(t), skin.skin(t, a + da)
        d = (p - c).normalized()
        hit = SUIT.ray_cast(p + d * 0.03, -d, 0.03)
        if hit[0]:
            most = max(most, 0.03 - hit[3])
    return most


def limb(name, side):
    return Limb(name, side)


def shoulder(side, grow=1.0):
    """Dome over the shoulder joint, leaning outwards."""
    c = Vector(JOINTS["upper_arm"])
    return Ball((c.x * side + 0.006 * side, c.y, c.z - 0.004), (0.088 * grow, 0.092 * grow, 0.082 * grow), 2.0, side, 32)


class Worn(Kit):
    """One piece of armour. Use with k.on("chest"): or k.on("shin", side): to choose what it rides on."""

    def export(self, folder, **kw):
        """Helmets, packs and boots are drawn at handy round numbers, then moved onto the measured person."""
        for ob, node in self.parts:
            ob["move"] = [v for row in self.fitting(node) for v in row]
        self.empties = [(n, self.fitting(p) @ Vector(v), r, p) for n, v, r, p in self.empties]
        return super().export(folder, **kw)

    def fitting(self, node):
        if self.name.endswith("_helmet"):
            return Matrix.Translation((0, 0.037, 0.028) if node == "head" else (0, 0.010, 0.028))
        if self.name.endswith("_pack") and "powered" not in self.name:
            return Matrix.Translation((0, -0.012, 0))  # clear of the thickest back plate
        if node.startswith("foot") and not self.name.startswith("stand_in"):
            x = JOINTS["foot"][0] * (1 if node.endswith("_r") else -1)
            return Matrix.Translation((x, -0.0095, -0.022)) @ Matrix.Diagonal((1.12, 1.107, 1.0, 1.0)) @ Matrix.Translation((-x, 0, 0))
        return Matrix.Identity(4)

    def on(self, part, side=1):
        name = part + ("_r" if side > 0 else "_l") if part in SIDED else part
        j = JOINTS["chest" if part == "hose" else part]
        return self.node(name, (j[0] * (side if part in SIDED else 1), j[1], j[2]), None)

    def patch(self, skin, t, a, mat, off=0.004, thick=0.006, shape=5.0, dome=0.0, across=10, along=10, taper=(1.0, 1.0),
              bevel=0.0018, lift=None, angle=35, bend=0.0, segments=2):
        """Plate lying on a skin between t=(t0, t1) and a=(a0, a1).

        shape: outline, from 2 (oval) through 5 (rounded corners) to 40 (square corners).
        taper: width at the t0 and t1 ends. dome: extra height at the middle. lift(u, v): extra height
        anywhere, with u and v from -1 to 1 along a and t. bend: moves the middle of the edges along t.
        Few steps across or along with a small `angle` gives flat facets."""
        bm = bmesh.new()
        layers = []
        ns = shape
        for top in (0, 1):
            grid = []
            for j in range(along + 1):
                row = []
                for i in range(across + 1):
                    u, v = 2 * i / across - 1, 2 * j / along - 1
                    ring = max(abs(u), abs(v))
                    if ring > 1e-9 and ns < 30:
                        x, y = u / ring, v / ring
                        k = ring / (abs(x) ** ns + abs(y) ** ns) ** (1 / ns)
                        u, v = x * k, y * k
                    width = taper[0] + (taper[1] - taper[0]) * (v + 1) / 2
                    tt = (t[0] + t[1]) / 2 + (t[1] - t[0]) / 2 * v + bend * u * u * (t[1] - t[0])
                    aa = (a[0] + a[1]) / 2 + (a[1] - a[0]) / 2 * u * width
                    h = off + (thick + dome * (1 - u * u) * (1 - v * v) if top else 0)
                    if lift:
                        h += lift(u, v)
                    row.append(bm.verts.new(skin.at(tt, aa, h)))
                grid.append(row)
            layers.append(grid)
        for g in layers:
            for j in range(along):
                for i in range(across):
                    bm.faces.new((g[j][i], g[j][i + 1], g[j + 1][i + 1], g[j + 1][i]))
        rim = ([(0, i) for i in range(across)] + [(j, across) for j in range(along)]
               + [(along, i) for i in range(across, 0, -1)] + [(j, 0) for j in range(along, 0, -1)])
        for n, (j, i) in enumerate(rim):
            j2, i2 = rim[(n + 1) % len(rim)]
            bm.faces.new((layers[0][j][i], layers[0][j2][i2], layers[1][j2][i2], layers[1][j][i]))
        return self._add(bm, mat, bevel, segments, angle=angle)

    def knee_pad(self, side, t, a, off, mat="skin_cloth"):
        """Padding that fills a knee cup whose underside is at `off`. Straight legs hide it in the suit. On a bent one, where the
        cup stands away from thigh and shin, it is what you see, and not the inside of the cup."""
        mid, half = (t[0] + t[1]) / 2, (t[1] - t[0]) / 2
        return self.patch(limb("shin", side), (mid - half * 0.92, mid + half * 0.92), (a[0] * 0.92, a[1] * 0.92), mat, -0.034, 0.034 + off + 0.002, 4,
                          across=6, along=6, bevel=0)

    def outline(self, skin, t, a, shape=5.0, taper=(1.0, 1.0), off=0.008, count=40, inset=1.0):
        """Points round the edge of the matching patch, for rims, seams and stitches."""
        pts = []
        for i in range(count):
            q = math.tau * i / count
            x, y = math.cos(q), math.sin(q)
            k = inset / (abs(x) ** shape + abs(y) ** shape) ** (1 / shape)
            u, v = x * k, y * k
            width = taper[0] + (taper[1] - taper[0]) * (v + 1) / 2
            pts.append(tuple(skin.at((t[0] + t[1]) / 2 + (t[1] - t[0]) / 2 * v,
                                     (a[0] + a[1]) / 2 + (a[1] - a[0]) / 2 * u * width, off)))
        return pts

    def rim(self, skin, t, a, r, mat, shape=5.0, taper=(1.0, 1.0), off=0.008, count=40, sides=8, inset=1.0):
        return self.sweep(self.outline(skin, t, a, shape, taper, off, count, inset), r, mat, sides=sides, closed=True, n=0)

    def band(self, skin, t, mat, off=0.002, thick=0.004, a=(-180, 180), steps=36, bevel=0.0012):
        """Strap or ring right round (or part of the way round) between t0 and t1."""
        whole = a[1] - a[0] >= 359.9
        bm = bmesh.new()
        count = steps if whole else steps + 1
        rows = []
        for i in range(count):
            aa = a[0] + (a[1] - a[0]) * i / steps
            up = max(proud(skin, t[0], aa), proud(skin, t[1], aa))
            rows.append([bm.verts.new(skin.at(tt, aa, h + up)) for tt, h in
                         ((t[0], off), (t[0], off + thick), (t[1], off + thick), (t[1], off))])
        for i in range(count if whole else count - 1):
            p, q = rows[i], rows[(i + 1) % count]
            for s in range(4):
                bm.faces.new((p[s], p[(s + 1) % 4], q[(s + 1) % 4], q[s]))
        if not whole:
            bm.faces.new(rows[0])
            bm.faces.new(rows[-1][::-1])
        return self._add(bm, mat, bevel)

    def line(self, skin, path, r, mat, off=0.004, sides=6, flat=1.0, n=5):
        """Tube, seam or cable along [(t, a)...] on a skin."""
        pts = smooth(path, n) if n else path
        return self.sweep([tuple(skin.at(t, a, off + proud(skin, t, a))) for t, a in pts], r, mat, sides=sides, flat=flat, n=0)

    def strap(self, points, width, thick, mat, facing=None, n=6):
        """Flat strap through (x, y, z) points. facing(p) gives the outward direction (default: away from the spine)."""
        path = [Vector(p) for p in smooth(points, n)]
        bm = bmesh.new()
        rows = []
        for i, p in enumerate(path):
            along = (path[min(i + 1, len(path) - 1)] - path[max(i - 1, 0)]).normalized()
            out = facing(p) if facing else Vector((p.x, p.y, 0))
            out = Vector(out)
            out = (out - along * out.dot(along)).normalized()
            wide = along.cross(out) * width / 2
            rows.append([bm.verts.new(q) for q in (p - wide, p + wide, p + wide + out * thick, p - wide + out * thick)])
        for p, q in zip(rows, rows[1:]):
            for s in range(4):
                bm.faces.new((p[s], p[(s + 1) % 4], q[(s + 1) % 4], q[s]))
        bm.faces.new(rows[0])
        bm.faces.new(rows[-1][::-1])
        return self._add(bm, mat, thick * 0.25)

    def harness(self, side, x, front, back, width, thick, mat, off=0.004, steps=26):
        """Strap lying on the suit from the chest (at height front, x out from the middle) over the shoulder,
        outside the neck ring, to the back (at height back)."""
        path = []
        for i in range(181):
            q = math.radians(i)
            out = x + (RING_WIDE + 0.004 + width / 2 - x) * min(1.0, math.sin(q) * 1.12) ** 2.5
            c = Vector((side * out, -0.012, 1.345))
            d = Vector((0, math.cos(q), math.sin(q)))
            # Three rays across the width, so an edge does not sink in where the shoulder slopes.
            far = [0.3 - hit[3] for w in (-0.4, 0, 0.4) if (hit := SUIT.ray_cast(c + Vector((side * w * width, 0, 0)) + d * 0.3, -d))[0]]
            path.append((c + d * (sorted(far)[len(far) // 2] + off), q))
        half = len(path) // 2
        a = next(i for i in range(half) if path[i][0].z >= front)
        b = next(i for i in range(len(path) - 1, half, -1) if path[i][0].z >= back)
        keep = [path[a + round((b - a) * i / steps)][0] for i in range(steps + 1)]
        for _ in range(2):
            keep = [keep[0]] + [(p + q * 2 + r) / 4 for p, q, r in zip(keep, keep[1:], keep[2:])] + [keep[-1]]
        def facing(p):
            hit = SUIT.find_nearest(p)
            return hit[1]
        return self.strap([tuple(p) for p in keep], width, thick, mat, facing, n=2)

    def seat(self, r, mat, clamp, pleats=3, high=1.503, middle=-0.002):
        """Bellows from the suit's neck ring up to a maker's own collar of radius r. Call it on the chest node of a
        helmet, whose parts are moved by `fitting` afterwards."""
        back = self.fitting("chest").inverted()
        front, rear = back @ Vector((0, *RING[0])), back @ Vector((0, *RING[1]))
        c, half = (front + rear) / 2, (front - rear) / 2

        def edge(a, inset=0.0, up=0.0):
            s, q = math.sin(math.radians(a)), math.cos(math.radians(a))
            k = 1 - inset / half.length
            return c + half * q * k + Vector((s * RING_WIDE * k, 0, up))

        def at(t, a):
            low = edge(a, 0.010, 0.002)
            top = Vector((math.sin(math.radians(a)) * r, math.cos(math.radians(a)) * r + middle, max(high, low.z + 0.008)))
            return low.lerp(top, t)

        class Seat(Surface):
            unit, rise = 20.0, 1
            middle = staticmethod(lambda t: Vector((0, 0, 1.3)))
            skin = staticmethod(at)
        self._skin(Seat(), 0.0, 1.0, mat, pleats * 4, 40, lambda t, a: 0.0035 * abs(math.sin(math.pi * pleats * t)) ** 0.7, close=False)
        self.sweep([tuple(edge(i * 7.5, 0.006, 0.004)) for i in range(48)], 0.0062, clamp, sides=8, closed=True, n=0)

    def gasket(self, high, r, middle=-0.002, seg=48):
        """Black rubber that fills a collar just below its lip, for the helmet to sit on. A turned shape closes its own
        ends, so without this the collar has a steel lid, which lies flat under the sun and glares white."""
        self.lathe([(high - 0.010, r), (high - 0.004, r - 0.003), (high - 0.004, 0)], "rubber", (0, middle, 0), (90, 0, 0), seg)

    def bolt(self, skin, t, a, off, r=0.006, mat="steel", hexed=True, tall=0.7):
        """Bolt or rivet standing on a skin."""
        z = skin.normal(t, a)
        rot = tuple(math.degrees(v) for v in Vector((0, 1, 0)).rotation_difference(z).to_euler("XYZ"))
        self.lathe([(-r, 0), (-r, r), (r * tall * 0.7, r), (r * tall, r * 0.75), (r * tall, 0)], mat, skin.at(t, a, off), rot,
                   6 if hexed else 12)

    def block(self, skin, t, a, off, size, mat, bevel=0.002, turn=0.0, cuts=(), shift=(0, 0, 0)):
        """Box on a skin. size is (width, height, depth out); its back sits at off."""
        at, rot = skin.frame(t, a, off, turn)
        m = _euler(rot)
        return self.box(tuple(at + m @ Vector((shift[0], shift[1], size[2] / 2 + shift[2]))), size, mat, bevel, rot, cuts)

    def words(self, skin, t, a, off, text, size, mat, turn=0.0, font="Barlow-Bold.ttf", spacing=1.0):
        at, rot = skin.frame(t, a, off, turn)
        return self.text(text, tuple(at), size, mat, font=font, rot=rot, spacing=spacing)

    def dial(self, skin, t, a, off, r, needle=40, shift=(0, 0)):
        """Pressure gauge facing out."""
        at, rot = skin.frame(t, a, off)
        m = _euler(rot)
        base = at + m @ Vector((shift[0], shift[1], 0))
        turn = tuple(math.degrees(v) for v in (m @ Matrix.Rotation(math.radians(90), 3, "X")).to_euler("XYZ"))
        self.lathe([(-0.004, 0), (-0.004, r), (0.008, r), (0.010, r * 0.93), (0.010, r * 0.86), (0.007, r * 0.84), (0.007, 0)], "brass", tuple(base), turn, 28)
        self.lathe([(0.006, 0), (0.006, r * 0.83), (0.0076, r * 0.83), (0.0076, 0)], "paper", tuple(base), turn, 28)
        for i in range(9):
            q = math.radians(-130 + i * 32.5)
            self.box(tuple(base + m @ Vector((math.sin(q) * r * 0.68, math.cos(q) * r * 0.68, 0.0079))), (0.0009, r * 0.18, 0.0006), "ink", 0,
                     tuple(math.degrees(v) for v in (m @ Matrix.Rotation(-q, 3, "Z")).to_euler("XYZ")))
        q = math.radians(needle)
        self.box(tuple(base + m @ Vector((math.sin(q) * r * 0.25, math.cos(q) * r * 0.25, 0.0085))), (0.0014, r * 0.75, 0.0007), "warn_red", 0,
                 tuple(math.degrees(v) for v in (m @ Matrix.Rotation(-q, 3, "Z")).to_euler("XYZ")))

    def hose(self, points, r, mat="rubber", rib=0.0055, bulge=1.16, n=10, sides=14):
        """Ribbed hose through (x, y, z) points."""
        path = [Vector(p) for p in smooth(points, n)]
        length = sum((b - a).length for a, b in zip(path, path[1:]))
        steps = max(4, int(length / rib) * 2)
        even, radii, walk, k = [], [], 0.0, 0
        for i in range(steps + 1):
            want = length * i / steps
            while k < len(path) - 2 and walk + (path[k + 1] - path[k]).length < want:
                walk += (path[k + 1] - path[k]).length
                k += 1
            seg = path[k + 1] - path[k]
            even.append(tuple(path[k] + seg * min(1.0, (want - walk) / max(seg.length, 1e-9))))
            radii.append(bulge if i % 2 else 0.94)
        return self.sweep(even, r, mat, sides=sides, n=0, radii=radii)

    def boot(self, side, upper, sole, high=0.55, thick=0.012, tread=0.006, toe=None, heel=None, fat=1.0, laces=None, cuff=None):
        """Boot on the foot node: upper, sole and optional toe and heel caps. high: how far up the shin (share)."""
        ax, ay, az = JOINTS["foot"]
        x = ax * side
        # Cross sections along the foot: y, half width, top, middle x drift outwards.
        rows = [(-0.085, 0.022, 0.085, 0.0), (-0.078, 0.036, 0.112, 0.0), (-0.050, 0.047, 0.135, 0.0), (0.000, 0.049, 0.135, 0.002),
                (0.045, 0.050, 0.112, 0.004), (0.090, 0.054, 0.090, 0.006), (0.135, 0.055, 0.076, 0.006), (0.170, 0.048, 0.066, 0.004),
                (0.192, 0.034, 0.054, 0.002), (0.200, 0.018, 0.042, 0.0)]
        base = thick + tread
        foot = _Foot(x, side, rows, base, fat)
        self._skin(foot, 0.0, 1.0, upper, 26, 24)
        self.sole(x, side, rows, thick, tread, sole, fat)
        if toe:
            self.patch(foot, (0.70, 0.995), (-100, 100), toe, 0.002, 0.006, 6, across=16, along=10, bevel=0.0015)
        if heel:
            self.patch(foot, (0.005, 0.20), (-100, 100), heel, 0.002, 0.005, 6, across=14, along=6, bevel=0.0015)
        return foot

    def sole(self, x, side, rows, thick, tread, mat, fat=1.0, lip=0.005):
        edge = []
        for y, w, _, d in rows:
            edge.append((x + side * d + (w * fat + lip), y - (lip if y < -0.08 else 0) + (lip if y > 0.198 else 0)))
        for y, w, _, d in reversed(rows):
            edge.append((x + side * d - (w * fat + lip), y - (lip if y < -0.08 else 0) + (lip if y > 0.198 else 0)))
        edge = [tuple(p) for p in smooth(edge, 3, closed=True)]
        bm = bmesh.new()
        low = [bm.verts.new((px, py, tread)) for px, py in edge]
        high = [bm.verts.new((px, py, tread + thick)) for px, py in edge]
        bm.faces.new(low[::-1])
        bm.faces.new(high)
        for i in range(len(edge)):
            j = (i + 1) % len(edge)
            bm.faces.new((low[i], low[j], high[j], high[i]))
        self._add(bm, mat, 0.0025)
        if tread > 0:
            for i in range(9):
                y = -0.070 + i * 0.030
                if 0.02 < y < 0.05:
                    continue
                w = _mix([(r[0], r[1]) for r in rows], y)[0] * fat
                self.box((x + side * 0.003, y, tread / 2 + 0.001), (w * 1.9, 0.017, tread + 0.002), mat, 0.0015)

    def _skin(self, skin, t0, t1, mat, along, around, wrinkle=None, a0=0.0, close=True, off=0.0):
        """Closed soft tube over a skin. wrinkle(t, a) gives extra height."""
        bm = bmesh.new()
        rings = []
        for j in range(along + 1):
            t = t0 + (t1 - t0) * j / along
            rings.append([bm.verts.new(skin.at(t, a0 + 360 * i / around, off + (wrinkle(t, 360 * i / around) if wrinkle else 0)))
                          for i in range(around)])
        for p, q in zip(rings, rings[1:]):
            for i in range(around):
                bm.faces.new((p[i], p[(i + 1) % around], q[(i + 1) % around], q[i]))
        if close:
            bm.faces.new(rings[0])
            bm.faces.new(rings[-1][::-1])
        ob = self._add(bm, mat, angle=60)
        ob["plain"] = True
        return ob


class _Foot(Surface):
    """t from heel to toe, a = 0 on top, 90 outwards."""
    rise = 1

    def __init__(self, x, side, rows, base, fat):
        self.x, self.side, self.rows, self.base, self.fat = x, side, rows, base, fat
        self.unit = 1 / 0.285

    def _row(self, t):
        return _mix([(r[0], r[1], r[2], r[3]) for r in self.rows], -0.085 + 0.285 * t)

    def middle(self, t):
        w, top, d = self._row(t)
        return Vector((self.x + self.side * d, -0.085 + 0.285 * t, (self.base + top) / 2))

    def skin(self, t, a):
        w, top, d = self._row(t)
        s, c = math.sin(math.radians(a)), math.cos(math.radians(a))
        h = (top - self.base) / 2
        r = (abs(s / (w * self.fat)) ** 2.8 + abs(c / h) ** 2.8) ** (-1 / 2.8)
        return self.middle(t) + Vector((self.side * s * r, 0, c * r))


def _euler(rot):
    return (Matrix.Rotation(math.radians(rot[2]), 3, "Z") @ Matrix.Rotation(math.radians(rot[1]), 3, "Y")
            @ Matrix.Rotation(math.radians(rot[0]), 3, "X"))


def noise(t, a, seed=0.0, fine=1.0):
    """Cheap folds: sums of sines that repeat every 360 degrees."""
    r = math.radians(a)
    return (math.sin(3 * r + 21 * fine * t + seed) * 0.5 + math.sin(5 * r - 34 * fine * t + 2.1 * seed) * 0.3
            + math.sin(2 * r + 55 * fine * t + 0.7 * seed) * 0.35)
