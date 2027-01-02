"""The service hatch and the eight units that slide into it. Writes client/assets/units/*.glb.

    /opt/tl/venv/bin/python art/units/build.py            all of them
    /opt/tl/venv/bin/python art/units/build.py hatch tanks

Everything here is written in Godot's axes, metres: +X right, +Y up, +Z towards the person. The modelling kit is the one
guns and armour use (art/gear/kit.py), which wants +Y forward and +Z up, so the small functions below turn one into the other.
Nothing but material names is stored: client/engineering/unit_look.gd says what each looks like.
"""
import math
import sys
from contextlib import contextmanager
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "gear"))
import kit  # noqa: E402  (it loads bpy, which makes bmesh importable)
import bmesh  # noqa: E402
from mathutils import Vector  # noqa: E402

kit.OUT = kit.ROOT / "client" / "assets"

# The opening, in the hatch's own space. A unit's origin sits at SEAT when it is home.
SEAT = (-0.042, 0.0, 0.0)
OPEN_W, OPEN_H = 0.470, 0.350
MOUTH_Z = 0.005
# A unit, in its own space.
W, H = 0.460, 0.340
CONSOLE_W = 0.272
FACE = 0.030     # the front plate
WING = 0.0085    # set back behind the handles, so that fingers fit
BACK = -0.352    # the plate the connectors stand on
MOST = {"hatch": 900, "unit": 1600}
TURN = {"x": (0, 0, -90), "y": (90, 0, 0), "z": (0, 0, 180)}


def g(x, y, z):
    return (x, -z, y)


class Model(kit.Kit):
    """Kit in Godot's axes, with cheap shapes: these are small things on 22 ships, not guns held to the eye."""

    def block(self, at, size, mat, bevel=0.0, rot=(0, 0, 0)):
        """rot is about Godot's x, y and z."""
        ob = self.box(g(*at), (size[0], size[2], size[1]), mat, bevel, (rot[0], -rot[2], rot[1]), segments=1)
        return ob

    def span(self, lo, hi, mat, bevel=0.0):
        return self.block([(a + b) / 2 for a, b in zip(lo, hi)], [b - a for a, b in zip(lo, hi)], mat, bevel)

    def turned(self, axis, at, profile, mat, sides=12, angle=35, ends="b"):
        """Profile [(along the axis, radius)...] turned about an axis through `at`. Only the ends named are closed: a is the
        first, b the last. An end that stands on something is left out."""
        bm = bmesh.new()
        rings = [[bm.verts.new((r * math.cos(math.tau * i / sides), y, r * math.sin(math.tau * i / sides))) for i in range(sides)]
                 if r else [bm.verts.new((0, y, 0))] for y, r in profile]
        for a, b in zip(rings, rings[1:]):
            for i in range(sides):
                j = (i + 1) % sides
                bm.faces.new(dict.fromkeys((a[i % len(a)], a[j % len(a)], b[j % len(b)], b[i % len(b)])))
        for name, one in (("a", rings[0]), ("b", rings[-1])):
            if name in ends and len(one) > 2:
                bm.faces.new(one)
        self._place(bm, g(*at), TURN[axis])
        return self._add(bm, mat, angle=angle)

    def rod(self, axis, at, a, b, r, mat, sides=8, ends="ab"):
        return self.turned(axis, at, [(a, r), (b, r)], mat, sides, ends=ends)

    def hoop(self, axis, at, profile, mat, sides=14):
        return self.lathe_ring(profile + profile[:1], mat, g(*at), TURN[axis], sides)

    def bar(self, points, r, mat, sides=6, ends=False):
        """A round bar or pipe through points, with open ends unless told: most run into something."""
        ob = self.sweep([g(*p) for p in points], r, mat, sides, n=0)
        if not ends:
            bm = bmesh.new()
            bm.from_mesh(ob.data)
            bm.faces.ensure_lookup_table()
            bmesh.ops.delete(bm, geom=bm.faces[-2:], context="FACES_ONLY")
            bm.to_mesh(ob.data)
            bm.free()
        return ob

    def flat(self, outline, z, mat):
        """A flat painted shape [(x, y)...] facing the person."""
        bm = bmesh.new()
        bm.faces.new([bm.verts.new(g(x, y, z)) for x, y in outline])
        ob = self._add(bm, mat)
        if ob.data.polygons[0].normal.y > 0:
            ob.data.flip_normals()
        ob["plain"] = ob["ghost"] = True
        return ob

    def prism(self, outline, z0, z1, mat):
        """An outline [(x, y)...] run from z0 to z1."""
        bm = bmesh.new()
        a, b = ([bm.verts.new(g(x, y, z)) for x, y in outline] for z in (z0, z1))
        for i in range(len(outline)):
            j = (i + 1) % len(outline)
            bm.faces.new((a[i], a[j], b[j], b[i]))
        bm.faces.new(a)
        bm.faces.new(b)
        return self._add(bm, mat)

    def bolt(self, x, y, z, r=0.006, mat="steel", high=0.0045):
        self.turned("z", (x, y, z), [(0, r), (high, r)], mat, 5 if self.name == "hatch" else 6)

    def mark(self, name, at, parent=None):
        self.empty(name, g(*at), parent=parent)

    @contextmanager
    def part(self, name, at=(0, 0, 0), parent="body"):
        with self.node(name, g(*at), parent):
            yield

    @contextmanager
    def unshading(self):
        """What is built here casts no baked shade: it moves, or stands in front only some of the time."""
        first = len(self.parts)
        yield
        for ob, _ in self.parts[first:]:
            ob["ghost"] = True


def ring(cx, cy, r, n, a0=0.0, a1=360.0):
    full = abs(a1 - a0) >= 360
    return [(cx + r * math.cos(math.radians(a0 + (a1 - a0) * i / (n if full else n - 1))),
             cy + r * math.sin(math.radians(a0 + (a1 - a0) * i / (n if full else n - 1)))) for i in range(n)]


# ---- the hatch --------------------------------------------------------------------------------------------------

def hatch():
    k = Model("hatch")
    sx, sy = SEAT[0], SEAT[1]
    left, right = sx - OPEN_W / 2, sx + OPEN_W / 2
    low, high = sy - OPEN_H / 2, sy + OPEN_H / 2
    tray = right + 0.008      # the fuse shelf starts here
    inner = 0.279
    with k.part("frame"):
        # Four rims, mitred by overlapping: the long ones run the whole width.
        k.span((-0.300, high, 0), (0.300, 0.225, 0.063), "paint_second", 0.005)
        k.span((-0.300, -0.225, 0), (0.300, low, 0.063), "paint_second", 0.005)
        k.span((-0.299, low - 0.004, 0), (left, high + 0.004, 0.0605), "paint_second")
        k.span((inner, low - 0.004, 0), (0.299, high + 0.004, 0.0636), "paint_second")
        k.span((right, low, 0), (tray, high, 0.044), "steel")
        # The shelf itself, and two brass bars with a clip for every fuse end.
        k.span((tray, low, 0), (inner, high, 0.010), "insulator")
        for x in (tray + 0.0115, inner - 0.0115):
            k.span((x - 0.005, low + 0.010, 0.010), (x + 0.005, high - 0.010, 0.0155), "brass")
        for x in (-0.286, 0.286):
            for y in (-0.204, 0.204):
                k.bolt(x, y, 0.063, 0.0075)
        # Lamp housing.
        k.turned("z", (0.235, 0.201, 0.063), [(0, 0.0155), (0.006, 0.0135), (0.006, 0.0095)], "dark_steel", 8, ends="")
        k.mark("seat", SEAT)
        k.mark("plate_maker", (-0.185, 0.2005, 0.0635))
    with k.part("lamp", (0.235, 0.201, 0.069)), k.unshading():
        k.turned("z", (0.235, 0.201, 0.069), [(0, 0.0095), (0.003, 0.0065)], "lamp", 8)
    with k.part("mouth", (sx, sy, MOUTH_Z)), k.unshading():
        k.flat([(left, low), (right, low), (right, high), (left, high)], MOUTH_Z, "mouth")
    # Fuses, the first at the top. Only the front two thirds of each: nobody can see behind one.
    cx = (tray + inner) / 2
    for i in range(8):
        y = high - 0.0245 - i * 0.043
        with k.part(f"fuse_{i + 1}", (cx, y, 0.029)), k.unshading():
            fuse(k, cx, y, 0.029)
    with k.part("cover", (-0.2935, 0, 0.0670)), k.unshading():
        cover(k)
    return k


def fuse(k, cx, y, z):
    def shell(x0, x1, r0, mat, ends=(), r1=None):
        bm = bmesh.new()
        n = 5
        rows = []
        for x, r in ((x0, r0), (x1, r1 or r0)):
            rows.append([bm.verts.new(g(x, y + r * math.sin(a), z + r * math.cos(a)))
                         for a in [math.radians(-125 + 250 * i / n) for i in range(n + 1)]])
        for i in range(n):
            bm.faces.new((rows[0][i], rows[1][i], rows[1][i + 1], rows[0][i + 1]))
        for e in ends:
            bm.faces.new(rows[e][::-1])
        bm.normal_update()
        bm.faces.ensure_lookup_table()
        if bm.faces[n // 2].normal.y > 0:
            bmesh.ops.reverse_faces(bm, faces=bm.faces)
        add_as_is(k, bm, mat)
    shell(cx - 0.0190, cx + 0.0190, 0.0115, "fuse_glass")
    shell(cx - 0.0315, cx - 0.0185, 0.0132, "fuse_cap", (0,), 0.0119)
    shell(cx + 0.0315, cx + 0.0185, 0.0132, "fuse_cap", (0,), 0.0119)
    k.bar([(cx - 0.019, y - 0.002, z + 0.001), (cx, y + 0.0035, z + 0.002), (cx + 0.019, y - 0.002, z + 0.001)], 0.0013, "fuse_wire", 3)


def add_as_is(k, bm, mat):
    """Open shells, whose way out the kit cannot guess."""
    keep, bmesh.ops.recalc_face_normals = bmesh.ops.recalc_face_normals, lambda *a, **kw: None
    try:
        ob = k._add(bm, mat, angle=60)
    finally:
        bmesh.ops.recalc_face_normals = keep
    ob["plain"] = True
    return ob


def cover(k):
    back, front = 0.0640, 0.0700
    k.span((-0.287, -0.1765, back), (0.290, 0.1765, front - 0.0015), "paint_main", 0.0016)
    # A pressed field stands a little proud, with a turned edge all round it.
    k.span((-0.245, -0.135, front - 0.004), (0.170, 0.135, front + 0.0015), "paint_main", 0.0022)
    # Hinge: two knuckles on the frame's left edge and the straps they carry.
    for y in (-0.120, 0.120):
        k.rod("y", (-0.2935, y, 0.0670), -0.028, 0.028, 0.0062, "steel", 6)
        k.span((-0.288, y - 0.018, front - 0.003), (-0.262, y + 0.018, front + 0.001), "steel")
    # A lining inside. It may not be thicker: a unit at home comes within 2 mm of it.
    k.span((-0.250, -0.150, back - 0.0005), (0.175, 0.150, back + 0.001), "paint_second")
    # Latch: a dished plate and a lever on it that somebody in gloves can get two fingers behind.
    k.span((0.190, -0.075, front - 0.003), (0.270, 0.075, front + 0.0005), "dark_steel")
    k.turned("z", (0.230, 0.045, front - 0.002), [(0, 0.019), (0.013, 0.017)], "steel", 8)
    k.bar([(0.230, 0.050, 0.0825), (0.230, 0.020, 0.0825), (0.230, -0.058, 0.0825)], 0.0068, "paint_trim", 6, True)
    k.mark("plate", (-0.0375, 0.060, front + 0.0021))
    k.mark("handle", (0.230, -0.030, 0.0825))


# ---- what every unit shares -------------------------------------------------------------------------------------

def chassis(k, rails=True, patch=(-0.100, -0.098)):
    """Front plate with a raised console and two handles, a pan to stand on and a back plate with connectors. The kinds put
    their machine in between: x within 0.215, y from -0.148 to 0.168, z from BACK to 0."""
    k.span((-W / 2 + 0.002, -H / 2, -0.006), (W / 2 - 0.002, H / 2, WING), "paint_second")
    k.span((-CONSOLE_W / 2, -H / 2 + 0.003, WING - 0.002), (CONSOLE_W / 2, H / 2 - 0.003, FACE), "paint_main", 0.004)
    for s in (-1, 1):
        x = s * 0.187
        k.bar([(x, -0.108, WING - 0.002), (x, -0.108, 0.044), (x, -0.099, 0.0525), (x, 0.099, 0.0525), (x, 0.108, 0.044),
               (x, 0.108, WING - 0.002)], 0.0068, "steel", 6)
        k.rod("y", (x, 0, 0.0525), -0.075, 0.075, 0.0085, "grip", 6)
        k.mark("hand_right" if s > 0 else "hand_left", (x, 0, 0.0525))
        # Colour of the kind, up both sides of the console.
        k.span((s * (CONSOLE_W / 2 - 0.0145) - 0.006, -0.150, FACE - 0.002), (s * (CONSOLE_W / 2 - 0.0145) + 0.006, 0.150, FACE + 0.0012), "kind")
        # Runners: they ride on the bay's two rails.
        k.span((s * 0.2235 - 0.0055, -0.148, BACK), (s * 0.2235 + 0.0055, -0.118, -0.006), "milled")
        if rails:
            k.span((s * 0.2205 - 0.005, 0.156, BACK), (s * 0.2205 + 0.005, 0.168, -0.006), "paint_second")
    k.span((-0.228, -H / 2, BACK), (0.228, -H / 2 + 0.022, -0.006), "paint_second")
    k.span((-0.228, -H / 2 + 0.022, BACK), (0.228, H / 2 - 0.002 if rails else 0.095, BACK + 0.010), "paint_second")
    # Connectors, inside the last 18 mm.
    k.span((-0.065, -0.030, BACK - 0.014), (0.065, 0.012, BACK), "insulator")
    k.span((-0.055, -0.021, BACK - 0.018), (0.055, 0.003, BACK - 0.014), "brass")
    for x in (-0.135, 0.135):
        k.turned("z", (x, -0.010, BACK), [(-0.018, 0.018), (0, 0.020)], "steel", 8, ends="a")
    for x in (-0.108, 0.108):
        for y in (-0.157, 0.157):
            k.bolt(x, y, FACE, 0.0052)
    k.mark("plate_kind", (-0.030, 0.1385, FACE + 0.0008))
    k.mark("plate_size", (0.078, 0.1385, FACE + 0.0008))
    k.mark("plate_maker", (0, -0.1385, FACE + 0.0008))
    # Somebody's repair, hidden until the game says so.
    px, py = patch
    with k.part("patch"), k.unshading():
        k.block((px, py, FACE + 0.0026), (0.060, 0.048, 0.0030), "patch_plate", 0, (0, 0, 7))
        for a in (-1, 1):
            for b in (-1, 1):
                c, s = math.cos(math.radians(7)), math.sin(math.radians(7))
                x, y = a * 0.024, b * 0.018
                k.turned("z", (px + x * c - y * s, py + x * s + y * c, FACE + 0.0041), [(0, 0.0045), (0.0026, 0)], "steel", 5)


def sign(k, x, y, size, z=FACE):
    """A yellow warning triangle with a dark edge. Returns where to draw in it."""
    for r, mat, up in ((size, "ink", 0.0006), (size * 0.84, "warn_yellow", 0.0012)):
        k.flat([(x + r * math.cos(math.radians(a)), y + r * math.sin(math.radians(a))) for a in (90, 210, 330)], z + up, mat)
    return z + 0.0018


# ---- the eight kinds --------------------------------------------------------------------------------------------

def reactor(k):
    chassis(k)
    # A shielded core: a squat lead pot with a bolted lid, too thick for anything else.
    c = (0, 0, -0.178)
    k.turned("y", c, [(-0.149, 0.158), (-0.085, 0.158), (-0.075, 0.140), (0.045, 0.140)], "lead", 16)
    k.turned("y", c, [(0.040, 0.160), (0.068, 0.160), (0.074, 0.152)], "kind", 16)
    k.turned("y", c, [(0.070, 0.118), (0.108, 0.104), (0.128, 0.058), (0.146, 0.052), (0.162, 0.045)], "milled", 12)
    for i in range(8):
        a = math.radians(22.5 + 45 * i)
        k.turned("y", (0.136 * math.cos(a), 0.074, c[2] + 0.136 * math.sin(a)), [(0, 0.009), (0.011, 0.009)], "steel", 6)
    for s in (-1, 1):  # coolant in and out
        k.bar([(s * 0.10, -0.005, -0.245), (s * 0.165, -0.005, -0.285), (s * 0.175, -0.005, BACK + 0.008)], 0.019, "copper", 8)
        k.span((s * 0.150, -0.148, -0.330), (s * 0.215, 0.10, -0.318), "paint_second")
    # Front: a thick porthole into the shield, and the warning.
    k.hoop("z", (0, 0.046, FACE), [(-0.002, 0.066), (0.012, 0.062), (0.016, 0.050), (0.004, 0.036)], "lead", 14)
    k.turned("z", (0, 0.046, FACE), [(0.001, 0.040), (0.006, 0.030)], "core_glass", 10)
    for i in range(6):
        a = math.radians(60 * i + 30)
        k.bolt(0.055 * math.cos(a), 0.046 + 0.055 * math.sin(a), FACE + 0.012, 0.0048, high=0.006)
    y = -0.082
    z = sign(k, 0, y, 0.050)
    k.flat(ring(0, y, 0.0045, 6), z, "ink")
    for a in (30, 150, 270):
        k.flat(ring(0, y, 0.0205, 4, a - 30, a + 30) + ring(0, y, 0.0075, 3, a + 30, a - 30), z, "ink")
    for s in (-1, 1):  # slanted stripes either side of it
        for i in range(3):
            x = s * (0.066 + i * 0.017)
            k.flat([(x - 0.009, -0.117), (x, -0.117), (x + 0.007, -0.105), (x - 0.002, -0.105)], FACE + 0.0007, "ink")


def cooler(k):
    chassis(k)
    # A block of fins with the pipe going back and forth through it.
    for i in range(15):
        x = -0.196 + i * 0.028
        k.span((x - 0.0016, -0.140, -0.325), (x + 0.0016, 0.150, -0.030), "fin")
    rows = [(-0.085, -0.09), (0.005, -0.09), (0.095, -0.09), (-0.085, -0.25), (0.005, -0.25), (0.095, -0.25)]
    for y, z in rows:
        k.bar([(-0.203, y, z), (0.203, y, z)], 0.011, "copper", 6)
    for s in (-1, 1):
        for z in (-0.09, -0.25):
            lo = -0.085 if s > 0 else 0.005
            k.bar([(s * 0.196, lo, z), (s * 0.209, lo + 0.012, z), (s * 0.212, lo + 0.045, z), (s * 0.209, lo + 0.078, z), (s * 0.196, lo + 0.090, z)], 0.0095, "copper", 6)
    k.bar([(-0.17, 0.158, -0.32), (-0.17, 0.158, -0.035)], 0.0105, "pipe_cold", 6)
    k.bar([(0.17, 0.158, -0.32), (0.17, 0.158, -0.035)], 0.0105, "pipe_hot", 6)
    # Front: the same thing small. Fins, a bend of pipe over them, a cold and a hot tap.
    k.span((-0.108, -0.045, FACE - 0.002), (0.108, 0.108, FACE + 0.001), "dark_steel")
    for i in range(11):
        x = -0.100 + i * 0.020
        k.span((x - 0.0016, -0.042, FACE), (x + 0.0016, 0.105, FACE + 0.011), "fin")
    path = []
    for i, y in enumerate((0.088, 0.050, 0.012, -0.026)):
        s = 1 if i % 2 == 0 else -1
        path += [(-s * 0.086, y, 0.048), (s * 0.086, y, 0.048)]
        if i < 3:
            path += [(s * 0.098, y - 0.010, 0.048), (s * 0.098, y - 0.028, 0.048)]
    k.bar(path, 0.0072, "copper", 6)
    for s, mat in ((-1, "pipe_cold"), (1, "pipe_hot")):
        k.turned("z", (s * 0.040, -0.085, FACE), [(0, 0.026), (0.006, 0.026), (0.006, 0.019), (0.024, 0.019), (0.028, 0.014)], mat, 8)


def shield(k):
    chassis(k, rails=False)
    # Two great field coils standing side by side on white bobbins.
    for s in (-1, 1):
        c = (s * 0.109, 0, -0.178)
        k.turned("y", c, [(-0.148, 0.103), (-0.126, 0.103)], "ceramic", 12)
        k.turned("y", c, [(0.122, 0.103), (0.142, 0.103)], "ceramic", 12)
        prof = []
        for i in range(3):
            y = -0.126 + i * 0.083
            prof += [(y, 0.078), (y + 0.005, 0.093), (y + 0.073, 0.093), (y + 0.078, 0.078)]
        k.turned("y", c, prof, "coil", 12, ends="")
        k.turned("y", c, [(0.140, 0.026), (0.152, 0.026), (0.168, 0.014)], "brass", 8)
    k.bar([(-0.109, 0.158, -0.178), (-0.05, 0.158, -0.178), (0.05, 0.158, -0.178), (0.109, 0.158, -0.178)], 0.007, "kind", 6)
    k.span((-0.03, -0.148, -0.34), (0.03, 0.09, -0.28), "insulator")
    k.span((-0.03, -0.148, -0.075), (0.03, 0.09, -0.006), "insulator")
    # Front: one coil end-on, round a white core.
    y = 0.018
    k.turned("z", (0, y, FACE), [(0, 0.100), (0.004, 0.097)], "ceramic", 16)
    sect = [(0.017 + 0.0145 * math.cos(math.radians(a)), 0.072 + 0.0165 * math.sin(math.radians(a))) for a in range(0, 360, 72)]
    k.hoop("z", (0, y, FACE), sect, "coil", 14)
    k.turned("z", (0, y, FACE), [(0.002, 0.040), (0.014, 0.034), (0.022, 0.018)], "kind", 12)
    for a in (90, 210, 330):
        c, s = 0.072 * math.cos(math.radians(a)), 0.072 * math.sin(math.radians(a))
        k.block((c, y + s, FACE + 0.016), (0.046, 0.016, 0.029), "ceramic", 0, (0, 0, a))


def long_drive(k):
    chassis(k, rails=False)
    # Two heavy capacitors and the ignition rod over them, in a stack of insulators.
    for s in (-1, 1):
        k.span((s * 0.118 - 0.092, -0.148, -0.335), (s * 0.118 + 0.092, 0.030, -0.020), "capacitor", 0.007)
        for z in (-0.275, -0.085):
            k.turned("y", (s * 0.135, 0.030, z), [(0, 0.030), (0.014, 0.018), (0.018, 0.028), (0.040, 0.012)], "ceramic", 7)
        k.span((s * 0.135 - 0.011, 0.068, -0.292), (s * 0.135 + 0.011, 0.073, -0.068), "copper")
        k.span((min(0, s * 0.135), 0.0735, -0.191 + s * 0.09), (max(0, s * 0.135), 0.0785, -0.169 + s * 0.09), "copper")
        k.span((s * 0.118 - 0.0935, -0.095, -0.337), (s * 0.118 + 0.0935, -0.075, -0.018), "kind")
    prof = [(-0.335, 0.030)]
    for i in range(8):
        z = -0.318 + i * 0.030
        prof += [(z, 0.030), (z + 0.009, 0.055)]
    k.turned("z", (0, 0.108, 0), prof + [(-0.082, 0.030)], "ceramic", 10, 25, ends="a")
    k.turned("z", (0, 0.108, 0), [(-0.084, 0.038), (-0.040, 0.038), (-0.040, 0.047), (-0.006, 0.047)], "heat_tint", 12)
    # Front: the butt of the rod in a locking ring, and the sign for high voltage.
    y = 0.030
    k.turned("z", (0, y, FACE), [(0, 0.084), (0.012, 0.080), (0.012, 0.060), (0.002, 0.056)], "milled", 14, ends="")
    for i in range(4):
        a = 45 + 90 * i
        k.block((0.078 * math.cos(math.radians(a)), y + 0.078 * math.sin(math.radians(a)), FACE + 0.011),
                (0.030, 0.026, 0.020), "kind", 0, (0, 0, a))
    k.turned("z", (0, y, FACE), [(0, 0.056), (0.008, 0.034), (0.013, 0.041), (0.019, 0.022), (0.029, 0.018)], "ceramic", 10)
    k.turned("z", (0, y, FACE), [(0.028, 0.011), (0.0310, 0.009)], "heat_tint", 8)
    z = sign(k, -0.0, -0.090, 0.036)
    k.flat([(0.006, -0.073), (-0.008, -0.092), (-0.0015, -0.092)], z, "ink")
    k.flat([(0.0015, -0.089), (0.008, -0.089), (-0.005, -0.107)], z, "ink")


def air_plant(k):
    chassis(k, rails=False)
    # Two pleated filter drums lying side by side, banded, under a fat hose from the blower.
    for s in (-1, 1):
        n = 18
        star = [ring(s * 0.110, -0.040, 0.101 if i % 2 else 0.088, n * 2)[i] for i in range(n * 2)]
        k.prism(star, -0.322, -0.022, "pleat")
        for z0, z1, ends in ((-0.335, -0.308, "ab"), (-0.184, -0.166, ""), (-0.038, -0.010, "ab")):
            k.turned("z", (s * 0.110, -0.040, 0), [(z0, 0.1055), (z1, 0.1055)], "kind", 14, ends=ends)
    k.turned("x", (0, 0.095, -0.265), [(-0.105, 0.040), (-0.095, 0.066), (-0.025, 0.066), (-0.015, 0.050), (0.085, 0.050), (0.095, 0.040)], "milled", 10, ends="ab")
    path = kit.smooth([(-0.06, 0.110, -0.215), (-0.06, 0.118, -0.130), (0.01, 0.120, -0.075), (0.10, 0.115, -0.085), (0.125, 0.055, -0.100)], 2)
    k.bar(path, 0.032, "hose", 7)
    # Front: the two lids, slotted, each with a bar to turn it by.
    for s in (-1, 1):
        x, y = s * 0.058, 0.030
        k.turned("z", (x, y, FACE), [(0, 0.056), (0.012, 0.056), (0.016, 0.050), (0.016, 0.043), (0.010, 0.040)], "kind", 12)
        # Air holes like petals round the middle, none under the bar.
        for turn in (-48, 0, 48, 132, 180, 228):
            c, d = math.cos(math.radians(turn)), math.sin(math.radians(turn))
            petal = [(0.013, -0.003), (0.030, -0.0075), (0.034, 0), (0.030, 0.0075), (0.013, 0.003)]
            k.flat([(x + u * c - v * d, y + u * d + v * c) for u, v in petal], FACE + 0.0104, "ink")
        k.span((x - 0.006, y - 0.041, FACE + 0.008), (x + 0.006, y + 0.041, FACE + 0.026), "ceramic")
    k.turned("z", (-0.028, -0.082, FACE), [(0, 0.020), (0.008, 0.018)], "dark_steel", 10)
    k.turned("z", (0.028, -0.082, FACE), [(0, 0.020), (0.008, 0.018)], "dark_steel", 10)


def scanner(k):
    chassis(k, rails=False)
    # A rack of circuit boards, and a square waveguide over it ending in a horn.
    for i in range(8):
        x = -0.200 + i * 0.0571
        k.span((x - 0.0016, -0.140, -0.325), (x + 0.0016, 0.055, -0.025), "board")
        k.span((x - 0.005, 0.040, -0.20 - 0.02 * (i % 3)), (x + 0.006, 0.062, -0.14), "chip")
    for s in (-1, 1):
        x = s * 0.2016
        for y, z, h, w in ((0.010, -0.080, 0.045, 0.050), (-0.060, -0.085, 0.030, 0.070), (0.005, -0.170, 0.055, 0.055), (-0.070, -0.190, 0.050, 0.040), (-0.030, -0.270, 0.100, 0.045)):
            k.span((x - 0.006 if s < 0 else x, y - h / 2, z - w / 2), (x if s < 0 else x + 0.006, y + h / 2, z + w / 2), "chip" if h < 0.09 else "brass")
    for z in (-0.300, -0.050):
        k.span((-0.214, 0.055, z - 0.009), (0.214, 0.066, z + 0.009), "milled")
    guide = [(0.120, 0.060, -0.315), (0.120, 0.106, -0.315), (0.120, 0.118, -0.300), (0.120, 0.118, -0.215), (0.108, 0.118, -0.195), (0.020, 0.118, -0.195), (0.0, 0.118, -0.183)]
    k.bar(guide, 0.026, "brass", 4)
    for at, size in (((0.120, 0.078, -0.315), (0.060, 0.008, 0.050)), ((0.060, 0.118, -0.195), (0.008, 0.060, 0.056)), ((0.0, 0.118, -0.172), (0.056, 0.056, 0.008))):
        k.block(at, size, "milled")
    horn(k, (0, 0.118), (0.018, 0.014), (0.085, 0.048), -0.170, -0.030)
    # Front: a small screen with an echo on it, the waveguide's other flange, and sockets.
    k.span((-0.108, 0.012, FACE - 0.002), (0.108, 0.112, FACE + 0.010), "dark_steel", 0.003)
    k.flat([(-0.098, 0.021), (0.098, 0.021), (0.098, 0.104), (-0.098, 0.104)], FACE + 0.0104, "screen")
    pts = [(-0.092, 0.040), (-0.055, 0.043), (-0.042, 0.088), (-0.030, 0.040), (0.004, 0.044), (0.016, 0.062), (0.028, 0.041), (0.092, 0.040)]
    for a, b in zip(pts, pts[1:]):
        k.flat([(a[0], a[1] - 0.0012), (b[0], b[1] - 0.0012), (b[0], b[1] + 0.0012), (a[0], a[1] + 0.0012)], FACE + 0.0108, "readout")
    k.span((-0.040, -0.110, FACE - 0.001), (0.040, -0.040, FACE + 0.008), "brass", 0.002)
    k.span((-0.022, -0.090, FACE + 0.008), (0.022, -0.060, FACE + 0.0085), "ink")
    for a in (-1, 1):
        for b in (-1, 1):
            k.bolt(a * 0.032, -0.075 + b * 0.027, FACE + 0.008, 0.0045)
    for x in (0.062, 0.095):
        for y in (-0.055, -0.093):
            k.turned("z", (x, y, FACE), [(0, 0.014), (0.004, 0.014), (0.004, 0.009), (0.020, 0.009)], "kind", 8)


def horn(k, at, small, big, z0, z1):
    bm = bmesh.new()
    rows = []
    for (w, h), z in ((small, z0), (big, z1), ((big[0] - 0.004, big[1] - 0.004), z1), ((small[0], small[1]), z0 + 0.01)):
        rows.append([bm.verts.new(g(at[0] + a * w, at[1] + b * h, z)) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
    for a, b in zip(rows, rows[1:]):
        for i in range(4):
            j = (i + 1) % 4
            bm.faces.new((a[i], a[j], b[j], b[i]))
    bm.faces.new(rows[0])
    bm.faces.new(rows[-1])
    k._add(bm, "brass")


def engines(k):
    chassis(k, rails=False)
    # A propellant pump: finned motor behind, the snail of the pump in front of it, fat pipes with flanges.
    c = (-0.010, 0.022, 0)
    prof = [(-0.338, 0.060), (-0.330, 0.074)]
    for i in range(4):
        z = -0.318 + i * 0.041
        prof += [(z, 0.075), (z + 0.004, 0.092), (z + 0.018, 0.092), (z + 0.022, 0.075)]
    k.turned("z", c, prof, "kind", 9, ends="a")
    snail = [(0.112 * (0.86 + 0.28 * i / 15) * math.cos(math.radians(24 * i + 90)), c[1] + 0.100 * (0.86 + 0.28 * i / 15) * math.sin(math.radians(24 * i + 90))) for i in range(15)]
    k.prism(snail, -0.150, -0.068, "milled")
    k.turned("z", c, [(-0.070, 0.076), (-0.050, 0.068), (-0.050, 0.044), (-0.006, 0.044)], "steel", 12, ends="")
    for z in (-0.290, -0.110):
        k.span((-0.085, -0.148, z - 0.012), (0.065, -0.060, z + 0.012), "paint_second")
    # Out at the side and back over the right; in from the left.
    k.bar([(0.060, 0.085, -0.109), (0.120, 0.092, -0.109), (0.152, 0.088, -0.122), (0.168, 0.084, -0.155), (0.170, 0.082, BACK + 0.008)], 0.026, "pipe_fuel", 7)
    k.bar([(-0.165, -0.100, BACK + 0.008), (-0.165, -0.100, -0.120), (-0.165, -0.060, -0.060), (-0.165, 0.080, -0.055)], 0.024, "pipe_oxide", 7)
    k.turned("x", (0.106, 0.090, -0.109), [(0, 0.041), (0.018, 0.041)], "steel", 8, ends="ab")
    k.turned("z", (0.170, 0.083, -0.270), [(0, 0.037), (0.018, 0.037)], "steel", 8, ends="ab")
    k.turned("z", (-0.165, -0.100, -0.220), [(0, 0.037), (0.018, 0.037)], "steel", 8, ends="ab")
    k.turned("y", (-0.165, 0.040, -0.055), [(0, 0.037), (0.014, 0.037), (0.014, 0.024), (0.080, 0.018)], "steel", 7)
    # Front: two valve wheels over a pipe, and a dial between them.
    k.bar([(-0.108, 0.006, FACE + 0.006), (0.108, 0.006, FACE + 0.006)], 0.013, "pipe_fuel", 8)
    for s in (-1, 1):
        x, y = s * 0.060, 0.006
        k.turned("z", (x, y, FACE), [(0, 0.024), (0.014, 0.022), (0.018, 0.009), (0.031, 0.009)], "milled", 6)
        sect = [(0.025 + 0.0062 * math.cos(math.radians(a)), 0.046 + 0.0062 * math.sin(math.radians(a))) for a in range(45, 405, 90)]
        k.hoop("z", (x, y, FACE), sect, "valve_red", 12)
        for a in (0, 90):
            k.block((x, y, FACE + 0.025), (0.088, 0.008, 0.005), "valve_red", 0, (0, 0, a + 15 * s))
    dial(k, 0, -0.083, 0.030, 40)


def dial(k, x, y, r, needle):
    k.turned("z", (x, y, FACE), [(0, r), (0.014, r), (0.017, r * 0.90), (0.013, r * 0.84)], "dark_steel", 14, ends="")
    k.flat(ring(x, y, r * 0.84, 14), FACE + 0.0135, "paper")
    k.flat(ring(x, y, r * 0.72, 4, -50, 0) + ring(x, y, r * 0.52, 4, 0, -50), FACE + 0.0139, "valve_red")
    a = math.radians(needle)
    c, s = math.cos(a), math.sin(a)
    k.flat([(x - 0.003 * s - c * r * 0.2, y + 0.003 * c - s * r * 0.2), (x + 0.003 * s - c * r * 0.2, y - 0.003 * c - s * r * 0.2), (x + c * r * 0.7, y + s * r * 0.7)], FACE + 0.0144, "ink")


def tanks(k):
    chassis(k, rails=False, patch=(0.060, -0.020))
    # Three pressure bottles in a heap, strapped down, with their necks to a manifold at the back.
    for x, y in ((-0.112, -0.050), (0.112, -0.050), (0.0, 0.070)):
        k.turned("z", (x, y, 0), [(-0.312, 0.022), (-0.285, 0.055), (-0.255, 0.086), (-0.220, 0.096), (-0.075, 0.096), (-0.040, 0.082), (-0.018, 0.045)], "kind", 12, angle=50)
        k.turned("z", (x, y, 0), [(-0.170, 0.0985), (-0.148, 0.0985)], "ceramic", 12, ends="")
        k.turned("z", (x, y, 0), [(-0.340, 0.024), (-0.312, 0.024)], "brass", 6)
    k.span((-0.17, -0.030, BACK + 0.008), (0.17, 0.006, BACK + 0.034), "milled")
    k.span((-0.022, 0.006, BACK + 0.008), (0.022, 0.085, BACK + 0.034), "milled")
    # Front: a big and a small dial, the regulator's tee, and a manifold with four couplings.
    dial(k, -0.056, 0.055, 0.050, 65)
    k.turned("z", (0.066, 0.055, FACE), [(0, 0.040), (0.008, 0.040), (0.012, 0.030), (0.020, 0.026), (0.020, 0.012), (0.026, 0.012)], "brass", 10)
    k.block((0.066, 0.055, FACE + 0.0275), (0.070, 0.012, 0.009), "valve_red", 0, (0, 0, 35))
    k.span((-0.108, -0.098, FACE - 0.002), (0.108, -0.060, FACE + 0.010), "milled", 0.002)
    for i, mat in enumerate(("pipe_cold", "pipe_hot", "pipe_cold", "pipe_hot")):
        x = -0.078 + i * 0.052
        k.turned("z", (x, -0.079, FACE + 0.010), [(0, 0.016), (0.009, 0.016), (0.009, 0.010), (0.022, 0.010)], "brass" if i % 3 else mat, 6)


UNITS = {"reactor": reactor, "cooler": cooler, "shield": shield, "long_drive": long_drive, "air_plant": air_plant,
         "scanner": scanner, "engines": engines, "tanks": tanks}


def main():
    wanted = sys.argv[1:] or ["hatch", *UNITS]
    bad = []
    for name in wanted:
        if name == "hatch":
            k, most = hatch(), MOST["hatch"]
        else:
            k, most = Model(f"unit_{name}"), MOST["unit"]
            UNITS[name](k)
        if k.export("units") > most:
            bad.append(name)
    if bad:
        sys.exit(f"too many triangles: {', '.join(bad)}")


if __name__ == "__main__":
    main()
