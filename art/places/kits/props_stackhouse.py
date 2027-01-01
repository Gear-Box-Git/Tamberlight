"""Things people in Stackhouse boxes own, sell, cook and wash. Same rules as props.py: `at` is the lowest point, front is +Z."""
import functools
import math

import numpy as np

from ..kit import screens
from ..kit import mesh
from ..kit.mesh import I3, _rgb, rx, ry, rz, smooth_path
from ..kit.screens import page
from . import props
from .props import INK

UPX = np.array([[0, 1, 0], [0, 0, 1], [1, 0, 0]], float)  # prism: outline (z, y), pushed out along +X

screens.PAGES.update({
    "stack_till": ("SALE", [("ITEMS", "3"), ("TOTAL", "41.50"), ("!DUE", "41.50")]),
    "stack_jobs": ("WORK TODAY", [("JOB 11  TEA, 4 CRATES", "CORRIN"), ("JOB 14  FILTERS", "VANTRY"), ("JOB 23  SPARES", "HARROW"),
                                  ("JOB 32  WATER RUN", "GREENS"), ("!TAKE A SLIP", "THEN GO")]),
    "stack_fuel": ("PUMP 1", [("STATE", "READY"), ("FLOW", 0.0), ("TANK", 0.72), ("!EARTH CLIP", "FIT FIRST")]),
    "stack_ward": ("BED", [("PULSE", "68"), ("AIR", "97"), ("TEMP", "36.8"), ("DRIP", 0.6)]),
    "stack_relay": ("RELAY 3", [("UP LINK", 0.86), ("DOWN LINK", 0.79), ("QUEUE", "12"), ("!STORM", "CH 9")]),
    "stack_relay_b": ("CHANNELS", [("1  CORRIN", "OPEN"), ("4  GREENS", "OPEN"), ("6  PITHEAD", "BUSY"), ("9  STORM", "CLEAR")]),
    "stack_relay_c": ("DISH", [("BEARING", "041"), ("TILT", "35"), ("LOCK", 0.93)]),
    "stack_scan": ("SCAN", [("CHEST", "OK"), ("RIB 6", "OK"), ("!RIB 7", "CRACK")]),
    "stack_theatre": ("THEATRE", [("PULSE", "71"), ("AIR", 0.97), ("GAS", 0.4), ("LAMP", "ON"), ("NEXT", "14:30")]),
    "stack_drill": ("DRILL 2", [("FEED", 0.55), ("BIT", 0.7), ("DUST PUMP", "ON"), ("!FACE", "STAND CLEAR")]),
})


# ---------------------------------------------------------------- weight
def sides(r, seg):
    """How many sides something round needs before its corners show from half a metre."""
    for most, n in ((0.005, 6), (0.01, 8), (0.02, 11), (0.035, 14), (0.06, 18), (0.12, 24), (0.3, 32)):
        if r <= most:
            return min(seg, n)
    return seg


def plain(p, tol):
    """The outline without the points that move it by less than `tol`."""
    if len(p) < 3:
        return p
    d = p[-1] - p[0]
    n = np.linalg.norm(d)
    off = np.linalg.norm(p - p[0], axis=1) if n < 1e-9 else np.abs(d[0] * (p[:, 1] - p[0, 1]) - d[1] * (p[:, 0] - p[0, 0])) / n
    i = int(off.argmax())
    if off[i] <= tol or i in (0, len(p) - 1):
        return p[[0, -1]]
    return np.vstack([plain(p[:i + 1], tol)[:-1], plain(p[i:], tol)])


class Mesh(mesh.Mesh):
    """The kit's mesh with a light hand: small round things get few sides, thin parts lose the edge rounding nobody can see."""

    def box(self, mat, size, at=(0, 0, 0), rot=I3, bevel=0.01, **k):
        if min(size) < 0.026 or bevel < 0.0055:
            bevel = 0
        return super().box(mat, size, at, rot, bevel, **k)

    def lathe(self, mat, profile, at=(0, 0, 0), rot=I3, seg=24, *a, **k):
        r = max(q[0] for q in profile)
        if r < 0.3:
            profile = plain(np.asarray(profile, float), min(0.0025, 0.025 * r))
        return super().lathe(mat, profile, at, rot, sides(r, seg) if seg > 4 else seg, *a, **k)

    def rod(self, mat, a, b, r, seg=8, caps=None, color=1.0):
        return super().rod(mat, a, b, r, sides(r, seg) if seg > 4 else seg, caps, color)     # as many sides for its lids as for itself

    def sphere(self, mat, r, at=(0, 0, 0), seg=16, rings=8, *a, **k):
        seg = min(seg, 8 if r < 0.03 else 10 if r < 0.08 else 99)
        return super().sphere(mat, r, at, seg, min(rings, max(3, seg // 2)), *a, **k)

    def sheet(self, mat, fn, nu, nv, *a, **k):
        if mat in ("cloth", "enamel"):
            nu, nv = (round(0.72 * n) if n > 10 else n for n in (nu, nv))
        return super().sheet(mat, fn, nu, nv, *a, **k)

    def tube(self, mat, path, r, seg=8, color=1.0, caps=True):
        p = np.asarray(path, float)
        keep, run, gone = [0], None, 0.0
        for i in range(1, len(p) - 1):  # leave out points the pipe hardly turns at
            d, e = p[i] - p[keep[-1]], p[i + 1] - p[i]
            n = np.linalg.norm(d) * np.linalg.norm(e)
            if n > 1e-12 and d @ e / n > (0.995 if r < 0.012 else 0.9985):
                continue
            keep.append(i)
        p = p[keep + [len(p) - 1]]
        return super().tube(mat, p, r, max(3 if r < 0.0036 else 4, sides(r, seg) - 2), color, caps)


    def text(self, mat, s, size, at=(0, 0, 0), rot=I3, depth=0.004, font=mesh.SANS, align="c", color=1.0, track=0.0):
        if depth < 0.0055 or size < 0.03:  # too thin to show as relief
            at, depth = np.asarray(at, float) + rot @ np.array([0, 0, min(depth, 0.002)]), 0
        glyphs, width = _letters(s, font, track, 0.012 if size < 0.03 else 0.015 if size < 0.12 else 0.006)
        k = size / mesh._font(font)[2]
        off = {"l": 0, "c": -width / 2, "r": -width}[align]
        for x, rings in glyphs:
            for outer, holes in rings:
                f = lambda r: np.column_stack([(r[:, 0] + x + off) * k, -r[:, 1] * k])
                self.prism(mat, f(outer), depth, at, rot @ rx(90), [f(h) for h in holes], color, bottom=False)
        return self


def put(fn):
    """As in props.py, on the lighter mesh: the function draws at the origin, callers say where."""
    def placed(m, at=(0, 0, 0), yaw=0.0, *a, scale=1.0, tilt=I3, **k):
        q = Mesh()
        fn(q, *a, **k)
        return m.merge(q, at, ry(yaw) @ tilt, scale)
    placed.__doc__ = fn.__doc__
    return placed


@functools.lru_cache(None)
def _letters(s, font, track, fine):
    """The outlines of a line of text with their curves cut to what its size can show."""
    glyphs, width = mesh._layout(s, font, track)
    cap = mesh._font(font)[2]

    def ring(r):
        q = plain(np.vstack([r, r[:1]]), fine * cap)[:-1]
        return q if len(q) > 2 else r
    return [(x, [(ring(np.asarray(o, float)), [ring(np.asarray(h, float)) for h in hs]) for o, hs in rings]) for x, rings in glyphs], width


class _Light:
    """The things in props.py, made on the lighter mesh."""
    def __getattr__(self, name):
        fn = getattr(props, name)
        if not callable(fn):
            return fn

        def light(*a, **k):
            was, props.Mesh = props.Mesh, Mesh
            try:
                return fn(*a, **k)
            finally:
                props.Mesh = was
        return light


T = _Light()


def trim(m, floor=None, wall=None):
    """Drop triangles that cannot be seen: those with no area (the middle of every round cap), those facing down on the
    floor at y=`floor`, and those facing back against a wall at z=`wall`."""
    for ps in m.parts.values():
        for k, (p, n, uv, c, i) in enumerate(ps):
            t = p[i]
            g = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
            area = np.linalg.norm(g, axis=1)
            keep = area > 1e-9
            f = n[i].sum(1)
            if floor is not None:
                keep &= ~((t[..., 1].max(1) < floor + 0.012) & (f[:, 1] < -2.9))
            if wall is not None:
                keep &= ~((t[..., 2].max(1) < wall + 0.012) & (f[:, 2] < -2.9))
            if not keep.all():
                used, new = np.unique(i[keep], return_inverse=True)
                ps[k] = (p[used], n[used], uv[used], c[used], new.reshape(-1, 3))
    for mat in list(m.parts):
        m.parts[mat] = [q for q in m.parts[mat] if len(q[4])]
        if not m.parts[mat]:
            del m.parts[mat]
    return m


# ---------------------------------------------------------------- fixings
def handle(m, at, w=0.14, rot=I3, mat="steel_clean", out=0.03, r=0.005):
    """Bar handle on two feet. Lies along local X at the front of a face at z=0."""
    at = np.asarray(at, float)
    p = lambda x, z: at + rot @ np.array([x, 0, z])
    m.tube(mat, smooth_path([p(-w / 2, -0.002), p(-w / 2, out * 0.7), p(-w / 2 + out * 0.4, out), p(w / 2 - out * 0.4, out), p(w / 2, out * 0.7), p(w / 2, -0.002)], 4), r, 8)


def lever(m, at, rot=I3, side=1):
    """Door lever with its rose and a key barrel below."""
    at = np.asarray(at, float)
    p = lambda x, y, z: at + rot @ np.array([x, y, z])
    m.box("steel_satin", (0.05, 0.19, 0.007), p(0, -0.03, 0.0035), rot, bevel=0.003)
    m.rod("steel_clean", p(0, 0.02, 0.006), p(0, 0.02, 0.045), 0.009, seg=14, caps=True)
    m.tube("steel_clean", smooth_path([p(0, 0.02, 0.043), p(side * 0.02, 0.02, 0.048), p(side * 0.07, 0.02, 0.047), p(side * 0.12, 0.016, 0.043)], 4), 0.0085, 10)
    m.rod("steel_clean", p(0, -0.075, 0.006), p(0, -0.075, 0.012), 0.011, seg=16, caps=True)
    m.box("black", (0.003, 0.010, 0.001), p(0, -0.075, 0.0123), rot, bevel=0)


def bolts(m, spots, r=0.012, h=0.008, rot=I3, mat="steel_satin"):
    for p in spots:
        m.cyl(mat, r, h, p, rot, seg=6)


@put
def castor(m, r=0.05):
    """Swivel castor, its wheel on the floor and its plate at 2.7 r."""
    m.rod("rubber", (-r * 0.3, r, 0), (r * 0.3, r, 0), r, seg=22, caps=True)
    m.rod("steel_satin", (-r * 0.36, r, 0), (r * 0.36, r, 0), r * 0.45, seg=16, caps=True)
    for s in (-1, 1):
        m.beam("steel_satin", (s * r * 0.45, r, 0), (s * r * 0.45, r * 2.3, r * 0.5), 0.006, r * 0.7)
    m.box("steel_satin", (r * 1.1, 0.008, r * 1.1), (0, r * 2.35, r * 0.5), bevel=0.001)
    m.cyl("steel_satin", r * 0.3, r * 0.3, (0, r * 2.35, r * 0.5), seg=14)


# ---------------------------------------------------------------- cooking
@put
def stockpot(m, r=0.22, h=0.3, lid=True, broth="#7A4A22"):
    """Tall steel pot with two riveted handles, and a lid with a knob or a ladle standing in soup."""
    m.lathe("steel_clean", [(0, 0), (r - 0.012, 0), (r, 0.012), (r, h - 0.006), (r + 0.007, h), (r + 0.005, h + 0.005), (r - 0.004, h + 0.002), (r - 0.005, h - 0.09)], seg=22, crease=50)
    for s in (-1, 1):
        a = np.linspace(-0.55, 0.55, 5)
        loop = [(s * r, h * 0.72, -0.05)] + [(s * (r + 0.045 * math.cos(t * 1.4)), h * 0.72 + 0.01, 0.075 * t) for t in a] + [(s * r, h * 0.72, 0.05)]
        m.tube("steel_satin", smooth_path(loop, 1), 0.006, 6)
        for z in (-0.05, 0.05):
            m.box("steel_satin", (0.006, 0.04, 0.03), (s * r * 0.985, h * 0.72, z), ry(-s * math.degrees(z / r)), bevel=0.002)
    if lid:
        m.lathe("steel_clean", [(r + 0.004, h + 0.004), (r + 0.007, h + 0.008), (r + 0.002, h + 0.012), (r * 0.7, h + 0.022), (r * 0.3, h + 0.03), (0, h + 0.032)], seg=22, crease=60)
        m.lathe("plastic", [(0.008, h + 0.03), (0.008, h + 0.042), (0.021, h + 0.047), (0.022, h + 0.058), (0.012, h + 0.064), (0, h + 0.065)], seg=16, color=INK, crease=60)
    else:
        m.lathe("enamel", [(r - 0.004, h - 0.07), (r * 0.6, h - 0.068), (0, h - 0.07)], seg=30, color=broth)
        g = np.random.default_rng(int(r * 1000))
        for _ in range(9):  # onion rings and oil on the soup
            a, q = 6.28 * g.random(), (r - 0.04) * g.random() ** 0.5
            m.lathe("enamel", [(0.012, 0), (0.009, 0.003), (0.005, 0)], (q * math.cos(a), h - 0.069, q * math.sin(a)), seg=6, color=["#8FA85A", "#D8C79A", "#B5622A"][g.integers(3)])
        ladle(m, (r * 0.35, h - 0.16, 0), 30)


@put
def ladle(m):
    m.lathe("steel_clean", [(0, 0), (0.03, 0.008), (0.042, 0.035), (0.040, 0.035), (0.028, 0.011), (0, 0.004)], seg=18, crease=60)
    m.tube("steel_clean", smooth_path([(0.041, 0.03, 0), (0.055, 0.1, 0), (0.085, 0.26, 0), (0.1, 0.32, 0), (0.12, 0.315, 0)], 4), 0.0045, 7)


@put
def burner(m, r=0.14):
    """Gas ring under a pot: cast pan supports and a crown of flames."""
    m.lathe("black", [(r * 1.15, 0), (r * 1.15, 0.006), (r * 0.9, 0.012), (0, 0.012)], seg=30)
    m.lathe("steel_dark", [(r * 0.42, 0.01), (r * 0.42, 0.022), (r * 0.36, 0.028), (0, 0.028)], seg=24, crease=50)
    for k in range(4):
        q = ry(90 * k + 45)
        m.beam("black", q @ np.array([r * 0.35, 0.036, 0]), q @ np.array([r * 1.25, 0.036, 0]), 0.012, 0.009)
        m.beam("black", q @ np.array([r * 1.22, 0.005, 0]), q @ np.array([r * 1.22, 0.04, 0]), 0.012, 0.012)
    for k in range(9):
        a = k * math.pi / 4.5
        m.cyl("lamp_cool", 0.004, 0.012, (r * 0.44 * math.cos(a), 0.016, r * 0.44 * math.sin(a)), seg=4, r2=0.0005, color="#2F63C8")


@put
def bowl(m, color="#D9D2C0", band="#8E3B2C", r=0.085, food=None):
    """Noodle bowl with a painted band. food: None, or the colour of the broth, which brings noodles, greens and an egg."""
    h = r * 0.82
    m.lathe("enamel", [(0, 0), (r * 0.45, 0), (r * 0.47, 0.01), (r * 0.52, 0.012), (r * 0.8, h * 0.42), (r * 0.96, h * 0.8), (r, h), (r * 0.975, h + 0.002), (r * 0.93, h * 0.82), (r * 0.76, h * 0.45), (r * 0.4, 0.016), (0, 0.014)],
            seg=16, color=color, crease=60)
    m.lathe("enamel", [(r * 0.905, h * 0.64), (r * 0.975, h * 0.82)], seg=18, color=band, crease=80)
    if food:
        y = h * 0.74
        m.lathe("enamel", [(r * 0.9, y), (0, y)], seg=22, color=food)
        g = np.random.default_rng(int(r * 1e4))
        for i in range(8):
            a, b, q = 6.28 * g.random(), 1.2 + g.random(), r * (0.25 + 0.4 * g.random())
            t = np.linspace(a, a + b, 5)
            m.tube("plastic", np.column_stack([q * np.cos(t), y + 0.003 + 0.004 * np.sin(np.linspace(0, 3.1, 5)), q * np.sin(t)]), 0.0028, 3, color="#E2C88C")
        m.sphere("enamel", r * 0.27, (r * 0.35, y, r * 0.3), seg=14, rings=5, squash=0.55, half=True, color="#EFE6D2")
        m.sphere("enamel", r * 0.13, (r * 0.35, y + r * 0.09, r * 0.3), seg=10, rings=4, squash=0.6, half=True, color="#D98A1E")
        for i in range(7):
            m.box("plastic", (0.012, 0.002, 0.005), (-r * 0.4 + 0.02 * g.random(), y + 0.005, -r * 0.3 + 0.05 * g.random()), ry(180 * g.random()), bevel=0, color="#5E8A44")


@put
def chopsticks(m, color="#5A3420"):
    for s in (-1, 1):
        m.cyl("plastic", 0.0026, 0.22, (-0.11, 0.004, s * 0.005), rz(-90) @ rx(s * 1.5), seg=6, r2=0.0038, color=color)


@put
def stick_jar(m, color="#33604F", n=9):
    """Jar of chopsticks and spoons."""
    m.lathe("enamel", [(0, 0), (0.034, 0), (0.037, 0.005), (0.037, 0.1), (0.039, 0.104), (0.034, 0.104), (0.033, 0.02), (0, 0.02)], seg=14, color=color, crease=50)
    g = np.random.default_rng(n)
    for i in range(n):
        a = 6.28 * i / n
        d = np.array([math.cos(a), 0, math.sin(a)])
        m.rod("plastic", d * 0.012 + [0, 0.02, 0], d * (0.03 + 0.02 * g.random()) + [0, 0.21 + 0.02 * g.random(), 0], 0.0036, seg=4, caps=True, color="#8A5A34")


@put
def bottle(m, color="#7E2418", cap="#D8D2C4", h=0.19, r=0.03, label=""):
    """Sauce, soap or drink bottle with a neck, a screw cap and a wrap-round label."""
    m.lathe("enamel", [(0, 0), (r - 0.003, 0), (r, 0.004), (r, h * 0.55), (r * 0.9, h * 0.63), (r * 0.42, h * 0.78), (r * 0.38, h * 0.88)], seg=20, color=color, crease=60)
    m.lathe("plastic", [(r * 0.38, h * 0.86), (r * 0.5, h * 0.865), (r * 0.5, h * 0.985), (r * 0.42, h), (0, h)], seg=14, color=cap, crease=50)
    m.lathe("paper", [(r + 0.0007, h * 0.14), (r + 0.0007, h * 0.46)], seg=20, color="#E4DCC8")
    if label:
        s = min(0.018, r * 1.5 / len(label) / 0.5)
        m.text("plastic", label, s, (0, h * 0.3 - s / 2, r + 0.0008), depth=0.0006, color=INK)


@put
def packet(m, size, color, label="", seed=0):
    """Soft foil packet standing up: crimped top and bottom, a bulging middle, a printed band."""
    w, h, d = size
    f = lambda s: lambda u, v: (w * (u - 0.5), h * v, s * d / 2 * (max(0, 4 * u * (1 - u)) ** 0.4) * (max(0, 4 * v * (1 - v)) ** 0.5) * (1 + 0.05 * math.sin(19 * u + seed)))
    for s in (1, -1):
        m.sheet("enamel", f(s), 8, 8, color=color, both=False)
    for y in (0.006, h - 0.006):
        m.box("enamel", (w, 0.012, 0.0015), (0, y, 0), bevel=0, color=_rgb(color) * 0.7)
    m.sheet("paper", lambda u, v: (lambda q: (q[0], q[1], q[2] + 0.0008))(f(1)(0.18 + 0.64 * u, 0.36 + 0.26 * v)), 6, 2, color="#EFE8D6", both=False)
    if label:
        s = min(h * 0.12, w * 0.56 / len(label) / 0.5)
        m.text("plastic", label, s, (0, h * 0.49 - s / 2, d / 2 * 1.0), depth=0.0025, color=INK)


@put
def can(m, color="#4F6A74", h=0.12, r=0.033):
    """Drink can."""
    m.lathe("enamel", [(r * 0.8, 0.006), (r, 0.014), (r, h * 0.86), (r * 0.82, h - 0.004)], seg=20, color=color, crease=60)
    m.lathe("enamel", [(r + 0.0004, h * 0.4), (r + 0.0004, h * 0.62)], seg=20, color="#E4DCC8")
    m.lathe("steel_clean", [(0, 0.008), (r * 0.7, 0.006), (r * 0.78, 0), (r * 0.84, 0.006)], seg=20)
    m.lathe("steel_clean", [(r * 0.84, h - 0.006), (r * 0.86, h), (r * 0.78, h), (r * 0.76, h - 0.006), (0, h - 0.006)], seg=20)
    m.box("steel_clean", (0.012, 0.0015, 0.02), (0, h - 0.004, 0.004), bevel=0)


@put
def folded(m, size=(0.34, 0.09, 0.26), color="#8C8377", n=3, seed=0):
    """A pile of folded cloth: each layer rounded at the fold, not quite square on the last."""
    g = np.random.default_rng(seed)
    w, h, d = size
    t = h / n
    for i in range(n):
        c = color if isinstance(color, str) else color[i % len(color)]
        q = ry(5 * (g.random() - 0.5))
        for j in range(2):
            y = t * (i + 0.25 + 0.5 * j)
            a = np.linspace(-math.pi / 2, math.pi / 2, 6)
            r = t * 0.25
            edge = [(d / 2 - r + r * math.cos(b), y + r * math.sin(b)) for b in a] + [(-d / 2 + 0.01 * g.random(), y + r), (-d / 2 + 0.01 * g.random(), y - r)]
            m.prism("cloth", np.array(edge), w * (1 - 0.02 * g.random()), q @ np.array([-w / 2, 0, 0]), q @ UPX, color=_rgb(c) * (1 if j else 0.86))


GOODS_C = ["#B0653A", "#C9A25A", "#5F7F62", "#D9D2C0", "#8E3B2C", "#4F6A74", "#A98A62", "#C7B7A0"]
STOCK = [("SOAP", "carton"), ("RICE", "packet"), ("TEA", "tin"), ("BEANS", "tin"), ("SALT", "jar"), ("SAUCE", "bottle"), ("NOODLE", "packet"), ("SOUP", "tin"), ("LAMPS", "carton"),
         ("FILTER", "carton"), ("CORDIAL", "bottle"), ("OATS", "packet"), ("CLOTH", "folded"), ("BISCUIT", "carton"), ("GLUE", "tin"), ("LENTIL", "jar")]


def _tin(m, at, r, h, c, name=""):
    """Tin cheap enough to stand in rows: rolled rims, a paper band, the name on one in each run."""
    m.lathe("enamel", [(r - 0.001, 0), (r - 0.001, h - 0.006), (r + 0.001, h - 0.003), (r - 0.004, h), (0, h - 0.002)], at, seg=11, color=c, crease=70)
    m.lathe("paper", [(r + 0.0004, h * 0.24), (r + 0.0004, h * 0.76)], at, seg=11, color="#E4DCC8")
    if name:
        s = min(0.026, 1.5 * r / len(name) / 0.5)
        m.text("plastic", name, s, np.asarray(at, float) + [0, h * 0.5 - s / 2, r + 0.0008], depth=0.001, color=INK)


def _packet(m, at, w, h, d, c, name="", yaw=0.0):
    q = Mesh()
    f = lambda u, v: (w * (u - 0.5), h * v, d / 2 * (max(0, 4 * u * (1 - u)) ** 0.4) * (max(0, 4 * v * (1 - v)) ** 0.5))
    q.sheet("enamel", f, 6, 4, color=c, both=False)
    q.sheet("enamel", lambda u, v: (lambda p: (p[0], p[1], -p[2]))(f(u, v)), 4, 2, color=c, both=False)
    q.sheet("paper", lambda u, v: (lambda p: (p[0], p[1], p[2] + 0.001))(f(1 / 6 + u * 2 / 3, 1 / 3 + v / 3)), 4, 2, color="#EFE8D6", both=False)
    if name:
        s = min(h * 0.12, w * 0.56 / len(name) / 0.5)
        q.text("plastic", name, s, (0, h * 0.49 - s / 2, d / 2 + 0.0015), depth=0.001, color=INK)
    m.merge(q, at, ry(yaw))


def _carton(m, at, s, c, name="", yaw=0.0):
    q = Mesh()
    w, h, d = s
    q.box("paper", s, (0, h / 2, 0), bevel=0.004, color=c)
    q.box("plastic", (w + 0.001, 0.0008, 0.045), (0, h, 0), bevel=0, color="#C7AE84")
    if name:
        q.box("paper", (w * 0.62, h * 0.5, 0.001), (0, h * 0.48, d / 2 + 0.0004), bevel=0, color="#ECE6D8", skip="-z")
        t = min(h * 0.26, w * 0.56 / len(name) / 0.5)
        q.text("plastic", name, t, (0, h * 0.48 - t / 2, d / 2 + 0.001), depth=0.0005, color=INK)
    m.merge(q, at, ry(yaw))


def stock(m, x0, x1, y, z, seed=0, depth=0.36, hmax=0.36, kinds=None, gap=0.02):
    """A shop shelf's worth of goods in runs of the same thing, two deep where they are small. About 1500 triangles a metre."""
    g = np.random.default_rng(seed)
    x, k = x0, int(g.integers(99))
    front = z + depth / 2
    pick = [s for s in STOCK if kinds is None or s[1] in kinds]
    misses = 0
    while x < x1 - 0.1 and misses < 12:
        k += 1 + int(g.integers(3))
        name, kind = pick[k % len(pick)]
        c = GOODS_C[int(g.integers(8))]
        n, was = int(g.integers(2, 5)), x
        if kind in ("tin", "jar"):
            r, h = (0.042 + 0.012 * g.random(), min(0.1 + 0.06 * g.random(), hmax)) if kind == "tin" else (0.046, min(0.16, hmax - 0.03))
            for i in range(n):
                if x + 2 * r > x1:
                    break
                p = (x + r, y, front - r - 0.004)
                if kind == "jar":
                    m.lathe("enamel", [(0, 0), (r - 0.004, 0), (r, 0.008), (r, h * 0.8), (r - 0.01, h * 0.92), (r - 0.01, h * 0.95)], p, seg=14, color=c, crease=50)
                    m.lathe("plastic", [(r - 0.004, h * 0.93), (r - 0.002, h), (0, h)], p, seg=14, color="#8E6840", crease=50)
                    m.lathe("paper", [(r + 0.0005, h * 0.24), (r + 0.0005, h * 0.62)], p, seg=14, color="#E9E0C9")
                    if i == 0:
                        t = 1.5 * r / len(name) / 0.5
                        m.text("plastic", name, min(t, 0.024), np.array(p) + [0, h * 0.43 - min(t, 0.024) / 2, r + 0.0008], depth=0.001, color=INK)
                else:
                    _tin(m, p, r, h, c, name if i == 0 else "")
                    if h * 2 < hmax and i % 2 == 0:
                        _tin(m, (p[0], y + h, p[2]), r, h, c)
                m.cyl("enamel", r, h, (x + r, y, front - 3.3 * r), seg=8, color=c)
                x += 2 * r + 0.008
        elif kind == "bottle":
            r, h = 0.031, min(0.22, hmax)
            for i in range(n):
                if x + 2 * r > x1:
                    break
                for j, zz in enumerate((front - r - 0.004, front - 3.4 * r)):
                    p = (x + r, y, zz)
                    m.lathe("enamel", [(0, 0), (r, 0.002), (r, h * 0.55), (r * 0.86, h * 0.65), (r * 0.42, h * 0.78), (r * 0.38, h * 0.88)], p, seg=11, color=c, crease=60)
                    m.lathe("plastic", [(r * 0.5, h * 0.865), (r * 0.5, h), (0, h)], p, seg=10, color="#D8D2C4", crease=50)
                    if j == 0:
                        m.lathe("paper", [(r + 0.0006, h * 0.14), (r + 0.0006, h * 0.46)], p, seg=14, color="#E4DCC8")
                x += 2 * r + 0.01
        elif kind == "packet":
            w, h = 0.14 + 0.03 * g.random(), min(0.24, hmax)
            for i in range(min(n, 3)):
                if x + w > x1:
                    break
                _packet(m, (x + w / 2, y, front - 0.05), w, h, 0.075, c, name if i == 0 else "", 5 * (g.random() - 0.5))
                _packet(m, (x + w / 2, y, front - 0.15), w, h, 0.075, c)
                x += w + 0.008
        elif kind == "folded":
            if x + 0.32 < x1:
                folded(m, (x + 0.16, y, front - 0.14), 0, (0.3, min(0.2, hmax), 0.26), [c, "#D9D2C0", GOODS_C[k % 8]], 5, k)
                x += 0.33
        else:
            s = (0.16 + 0.12 * g.random(), 0.11 + 0.07 * g.random(), min(depth * 0.9, 0.22 + 0.1 * g.random()))
            if x + s[0] < x1:
                for j in range(max(1, min(int(hmax / s[1]), int(g.integers(1, 4))))):
                    _carton(m, (x + s[0] / 2, y + s[1] * j, front - s[2] / 2 - 0.005), s, c if g.random() < 0.6 else "#A07A4E", name if j == 0 else "", 3 * (g.random() - 0.5))
                x += s[0] + 0.012
        misses = misses + 1 if x == was else 0
        x += gap if x != was else 0


# ---------------------------------------------------------------- shop and house
@put
def till(m, screen="stack_till"):
    """Till: a cash drawer, a keyboard, a screen for the clerk at +Z and a price display on a stalk for the customer behind."""
    m.box("plastic", (0.4, 0.1, 0.38), (0, 0.055, 0), bevel=0.008, color="#3A3E41")
    m.box("black", (0.372, 0.075, 0.003), (0, 0.052, 0.19), bevel=0)
    m.box("plastic", (0.364, 0.068, 0.012), (0, 0.052, 0.194), bevel=0.003, color="#4A4E52")
    m.cyl("steel_clean", 0.009, 0.004, (0.0, 0.066, 0.2), rx(90), seg=16)
    handle(m, (0, 0.035, 0.2), 0.11, out=0.018, r=0.004)
    t = rx(9)
    m.box("plastic", (0.36, 0.022, 0.16), (0, 0.118, 0.085), t, bevel=0.005, color="#5C6266")
    for i in range(10):
        for j in range(4):
            if 6 == i:
                continue
            c = "#B5602F" if (i, j) in ((9, 3), (9, 2)) else "#D8D2C4" if i > 6 else "#2B2E30"
            m.box("plastic", (0.026, 0.008, 0.026), np.array([0, 0.118, 0.085]) + t @ np.array([-0.15 + 0.033 * i, 0.014, -0.05 + 0.033 * j]), t, bevel=0.003, color=c)
    m.rod("plastic", (0, 0.1, -0.08), (0, 0.27, -0.10), 0.018, seg=16, color="#3A3E41")
    q = rx(-14)
    c = np.array([0, 0.33, -0.09])
    m.box("plastic", (0.34, 0.235, 0.026), c + q @ np.array([0, 0, -0.012]), q, bevel=0.007, color="#3A3E41")
    page(m, screen, (0.3, 0.195), c + q @ np.array([0, 0, 0.0025]), q)
    m.box("plastic", (0.2, 0.06, 0.045), (0, 0.27, -0.14), bevel=0.008, color="#3A3E41")
    m.box("screen_page", (0.18, 0.042, 0.002), (0, 0.27, -0.1625), bevel=0)
    m.text("screen_ink", "41.50", 0.028, (0, 0.256, -0.1637), ry(180), 0.0004)


@put
def card_reader(m):
    m.box("plastic", (0.075, 0.022, 0.15), (0, 0.022, 0), rx(12), bevel=0.007, color="#2B2E30")
    m.box("plastic", (0.05, 0.02, 0.05), (0, 0.01, -0.04), bevel=0.003, color="#2B2E30")
    q = rx(12)
    m.box("screen_page", (0.055, 0.001, 0.034), np.array([0, 0.022, 0]) + q @ np.array([0, 0.0115, -0.045]), q, bevel=0)
    for i in range(12):
        m.box("plastic", (0.013, 0.004, 0.009), np.array([0, 0.022, 0]) + q @ np.array([-0.019 + 0.019 * (i % 3), 0.0125, -0.008 + 0.015 * (i // 3)]), q, bevel=0.001,
              color="#C9C2B4" if i < 11 else "#4F7566")


@put
def bell(m):
    """Counter bell."""
    m.lathe("black", [(0, 0), (0.042, 0), (0.044, 0.006), (0.038, 0.012), (0, 0.012)], seg=26)
    m.lathe("steel_clean", [(0.037, 0.014), (0.038, 0.017), (0.034, 0.032), (0.02, 0.045), (0, 0.049)], seg=26, crease=80)
    m.lathe("steel_clean", [(0.004, 0.048), (0.004, 0.056), (0.007, 0.058), (0.005, 0.062), (0, 0.063)], seg=12, crease=60)


@put
def desk_screen(m, screen, w=0.62, color="#33373A"):
    """Desk monitor on a foot, glass w wide and 0.62 w high."""
    h = 0.62 * w
    m.box("plastic", (0.26, 0.012, 0.18), (0, 0.006, 0), bevel=0.004, color=color)
    m.box("plastic", (0.05, 0.16 + h * 0.4, 0.022), (0, 0.08 + h * 0.2, -0.045), bevel=0.004, color=color)
    q = rx(-6)
    c = np.array([0, 0.12 + h / 2, 0])
    m.box("plastic", (w + 0.04, h + 0.045, 0.03), c + q @ np.array([0, -0.004, -0.017]), q, bevel=0.007, color=color)
    for k in range(5):
        m.box("black", (w * 0.4, 0.005, 0.008), c + q @ np.array([0, h * 0.2 + 0.016 * k, -0.029]), q, bevel=0)
    page(m, screen, (w, h), c, q)
    m.box("lamp_green", (0.008, 0.004, 0.002), c + q @ np.array([w * 0.46, -h / 2 - 0.012, -0.002]), q, bevel=0, color=0.35)


@put
def keyboard(m, color="#3A3E41"):
    m.box("plastic", (0.42, 0.016, 0.14), (0, 0.011, 0), rx(3), bevel=0.004, color=color)
    for r in range(5):
        for i in range(17):
            if i == 13:
                continue
            if r == 4 and 3 < i < 9:
                if i == 6:
                    m.box("plastic", (0.115, 0.007, 0.018), (-0.192 + 0.024 * 6, 0.022 - 0.0012 * r, 0.05), rx(3), bevel=0.0015, color="#5C6266")
                continue
            m.box("plastic", (0.02, 0.007, 0.019), (-0.192 + 0.024 * i, 0.022 - 0.0012 * r, -0.047 + 0.0243 * r), rx(3), bevel=0.0015, color="#B5602F" if (r, i) == (0, 0) else "#5C6266")


@put
def gas_bottle(m, color="#4C5A66", h=0.9, r=0.11, band=None):
    """Gas cylinder: foot ring, domed shoulder, valve with a hand wheel and a guard, an optional painted shoulder."""
    y = h - 0.16
    m.lathe("plastic", [(0, 0.012), (r - 0.014, 0.012), (r - 0.012, 0), (r, 0), (r, 0.03), (r, y - r * 0.55)], seg=28, color=color, crease=50)
    m.lathe("plastic", [(r, y - r * 0.55), (r * 0.94, y - r * 0.25), (r * 0.72, y), (r * 0.42, y + r * 0.2), (r * 0.26, y + r * 0.24)], seg=28, color=band or color, crease=70)
    m.lathe("steel_satin", [(r * 0.27, y + r * 0.2), (r * 0.27, y + r * 0.42), (r * 0.17, y + r * 0.46), (r * 0.17, h - 0.06), (0, h - 0.06)], seg=18, crease=50)
    m.rod("steel_satin", (0, h - 0.085, 0), (0, h - 0.085, 0.045), 0.011, seg=12, caps=True)
    m.cyl("steel_clean", 0.015, 0.014, (0, h - 0.085, 0.04), rx(90), seg=6)
    m.lathe("plastic", [(0.026, h - 0.05), (0.031, h - 0.045), (0.031, h - 0.037), (0.026, h - 0.032), (0.021, h - 0.037), (0.021, h - 0.045), (0.026, h - 0.05)], seg=20, color="#8E221A", crease=60)
    for k in range(2):
        m.box("plastic", (0.046, 0.006, 0.006), (0, h - 0.041, 0), ry(90 * k), bevel=0, color="#8E221A")
    m.cyl("steel_satin", 0.007, 0.035, (0, h - 0.065, 0), seg=10)
    for s in (-1, 1):  # guard: a hoop to carry it by
        m.tube("steel_satin", smooth_path([(s * r * 0.62, y - r * 0.12, -r * 0.27), (s * r * 0.62, h - 0.02, -r * 0.27), (s * r * 0.55, h, -r * 0.25), (0, h + 0.003, -r * 0.25)], 4), 0.006, 7)


@put
def washer(m, n="1", load="#4F6A74", open_=0.0):
    """Front-loading washing machine, 0.6 x 0.86 x 0.58 m, back at z=0: glass bowl door, drum with washing in it, drawer, dial."""
    W, H, D, c = 0.6, 0.86, 0.58, "#DAD6CC"
    y0, r0 = 0.42, 0.175
    side = lambda s, a: m.box("enamel", s, a, bevel=0.006, color=c)
    side((W, H - 0.05, 0.02), (0, H / 2 + 0.025, 0.01))
    for s in (-1, 1):
        side((0.02, H - 0.05, D), (s * (W / 2 - 0.01), H / 2 + 0.025, D / 2))
    m.box("enamel", (W + 0.004, 0.026, D + 0.006), (0, H - 0.013, D / 2), bevel=0.007, color="#E8E4DA")
    side((W - 0.02, 0.02, D), (0, 0.06, D / 2))
    m.box("black", (W - 0.06, 0.05, 0.01), (0, 0.055, D - 0.03), bevel=0)
    for x in (-0.25, 0.25):
        for z in (0.06, D - 0.05):
            m.cyl("rubber", 0.022, 0.05, (x, 0, z), seg=14)
    a = np.linspace(0, 2 * math.pi, 41)[:-1]
    f = [(-W / 2 + 0.004, 0.09), (W / 2 - 0.004, 0.09), (W / 2 - 0.004, H - 0.16), (-W / 2 + 0.004, H - 0.16)]
    m.prism("enamel", f, 0.014, (0, 0, D - 0.014), np.array([[1, 0, 0], [0, 0, 1], [0, 1, 0]], float),
            holes=[np.column_stack([r0 * np.cos(a), y0 + r0 * np.sin(a)])[::-1]], color=c)
    q = np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]], float)  # lathe axis towards +Z
    m.lathe("steel_satin", [(0.205, -0.30), (0.215, -0.25), (0.215, -0.05), (0.18, -0.03)][::-1], (0, y0, D), q, seg=36, crease=50)
    m.lathe("steel_satin", [(0.206, -0.30), (0, -0.31)][::-1], (0, y0, D), q, seg=36)
    m.lathe("rubber", [(r0 + 0.004, -0.004), (r0 - 0.008, -0.012), (r0 - 0.002, -0.04)], (0, y0, D), q, seg=40, crease=60)
    for k in range(3):  # lifters
        b = k * 2.094 + 0.5
        m.box("steel_clean", (0.03, 0.05, 0.2), (0.195 * math.cos(b), y0 + 0.195 * math.sin(b), D - 0.17), rz(math.degrees(b) - 90), bevel=0.008)
    g = np.random.default_rng(len(n) + ord(n[-1]))
    for k in range(5):  # what is in the wash
        cc = [load, "#D9D2C0", "#8E3B2C", load, "#C9A25A"][k]
        o, s = np.array([-0.1 + 0.05 * k, y0 - 0.125 + 0.02 * (k % 2), D - 0.12 - 0.05 * g.random()]), 6 * g.random()
        m.sheet("cloth", lambda u, v, o=o, s=s: o + np.array([0.09 * math.sin(math.pi * v) * math.cos(6.283 * u), 0.05 * math.cos(math.pi * v) + 0.012 * math.sin(4 * 6.283 * u + s),
                                                              0.07 * math.sin(math.pi * v) * math.sin(6.283 * u)]), 14, 8, color=cc, both=False)
    # the door: chrome ring, bowl of glass, hinge on the left and a grip on the right
    m.lathe("steel_clean", [(0.165, 0.004), (0.168, 0.024), (0.18, 0.034), (0.2, 0.032), (0.212, 0.02), (0.214, 0.002)][::-1], (0, y0, D), q, seg=44, crease=70)
    m.lathe("glass_clear", [(0.166, 0.018), (0.15, -0.01), (0.12, -0.03), (0, -0.04)], (0, y0, D), q, seg=32, crease=80)
    m.box("plastic", (0.03, 0.1, 0.014), (0.196, y0, D + 0.036), bevel=0.005, color="#3A3E41")
    for y in (-0.05, 0.05):
        m.box("steel_satin", (0.035, 0.03, 0.02), (-0.222, y0 + y, D + 0.008), bevel=0.003)
    # panel
    m.box("plastic", (W - 0.008, 0.125, 0.018), (0, H - 0.092, D - 0.006), bevel=0.004, color="#C9C5BA")
    m.box("black", (0.176, 0.076, 0.001), (-0.185, H - 0.092, D + 0.0032), bevel=0)
    m.box("plastic", (0.17, 0.07, 0.012), (-0.185, H - 0.092, D + 0.004), bevel=0.004, color="#DAD6CC")
    m.box("plastic", (0.1, 0.012, 0.006), (-0.185, H - 0.112, D + 0.011), bevel=0.002, color="#A8A498")
    m.lathe("plastic", [(0.03, 0), (0.028, 0.02), (0.024, 0.023), (0, 0.023)][::1], (0.02, H - 0.092, D + 0.003), q, seg=26, color="#3A3E41", crease=50)
    m.box("paper", (0.003, 0.014, 0.001), (0.02, H - 0.078, D + 0.0265), bevel=0)
    for k in range(9):
        b = math.radians(210 - 30 * k)
        m.box("plastic", (0.002, 0.007, 0.0006), (0.02 + 0.037 * math.cos(b), H - 0.092 + 0.037 * math.sin(b), D + 0.0033), rz(math.degrees(b) - 90), bevel=0, color=INK)
    m.box("screen_page", (0.085, 0.034, 0.002), (0.125, H - 0.085, D + 0.0035), bevel=0)
    m.text("screen_ink", "0:42", 0.02, (0.125, H - 0.095, D + 0.0046), depth=0.0004)
    for k in range(2):
        m.cyl("plastic", 0.009, 0.006, (0.2 + 0.035 * k, H - 0.085, D + 0.003), rx(90), seg=16, color=("#4F7566", "#8E3B2C")[k])
    m.text("plastic", n, 0.045, (0.24, H - 0.24, D), depth=0.0012, color="#33496A")


@put
def vending(m, name="SNACKS", color="#2F5A5C", seed=3):
    """Vending machine 0.95 x 1.9 x 0.78 m, back at z=0: glass front, lit shelves of goods on coils, keypad, coin slot, flap."""
    W, H, D = 0.95, 1.9, 0.75
    x0, x1, y0, y1 = -0.42, 0.2, 0.62, 1.72
    b = lambda s, a, **k: m.box("plastic", s, a, **{"bevel": 0.006, "color": color, **k})
    b((W, H - 0.06, 0.03), (0, H / 2 + 0.03, 0.015))
    for s in (-1, 1):
        b((0.03, H - 0.06, D), (s * (W / 2 - 0.015), H / 2 + 0.03, D / 2))
    b((W, 0.03, D), (0, H - 0.015, D / 2))
    b((W - 0.02, 0.03, D - 0.01), (0, 0.075, D / 2))
    b((W - 0.05, y0 - 0.09, 0.03), (0, (y0 + 0.09) / 2, D - 0.02))
    b((W - 0.05, H - y1 - 0.03, 0.03), (0, (H - 0.03 + y1) / 2, D - 0.02))
    b((W / 2 - 0.02 - x1, y1 - y0, 0.03), ((x1 + W / 2 - 0.02) / 2, (y0 + y1) / 2, D - 0.02))
    b((x0 + W / 2 - 0.02, y1 - y0, 0.03), ((x0 - W / 2 + 0.02) / 2, (y0 + y1) / 2, D - 0.02))
    for x in (-0.4, 0.4):
        for z in (0.08, D - 0.07):
            m.cyl("rubber", 0.03, 0.065, (x, 0, z), seg=14)
    cx, w = (x0 + x1) / 2, x1 - x0
    m.box("enamel", (w, y1 - y0, 0.01), (cx, (y0 + y1) / 2, 0.3), bevel=0, color="#C9CFD0")
    for x in (x0, x1):
        m.box("enamel", (0.008, y1 - y0, D - 0.34), (x, (y0 + y1) / 2, 0.3 + (D - 0.34) / 2), bevel=0, color="#9AA2A4")
    m.box("enamel", (w, 0.008, D - 0.34), (cx, y1, 0.3 + (D - 0.34) / 2), bevel=0, color="#9AA2A4")
    for x in (x0 + 0.014, x1 - 0.014):  # strip lamps up both sides
        m.box("lamp_cool", (0.01, y1 - y0 - 0.06, 0.014), (x, (y0 + y1) / 2, D - 0.05), bevel=0, color=0.3)
    m.box("glass_clear", (w, y1 - y0, 0.006), (cx, (y0 + y1) / 2, D - 0.012), bevel=0)
    for y in (y0, y1):
        m.box("steel_satin", (w + 0.03, 0.016, 0.012), (cx, y, D - 0.004), bevel=0.003)
    for x in (x0, x1):
        m.box("steel_satin", (0.016, y1 - y0, 0.012), (x, (y0 + y1) / 2, D - 0.004), bevel=0.003)
    g = np.random.default_rng(seed)
    for j in range(5):
        y = y0 + 0.03 + 0.212 * j
        m.box("steel_satin", (w - 0.01, 0.008, 0.36), (cx, y, 0.49), bevel=0)
        m.box("paper", (w - 0.01, 0.024, 0.002), (cx, y - 0.002, 0.671), bevel=0, color="#E9E0C9")
        n = 4
        for i in range(n):
            x = x0 + w * (i + 0.5) / n
            m.text("plastic", "ABCDE"[4 - j] + str(i + 1), 0.015, (x, y - 0.009, 0.6722), depth=0.0004, color=INK)
            t = np.linspace(0, 1, 19)
            m.tube("steel_clean", np.column_stack([x + 0.045 * np.cos(18.85 * t), y + 0.055 + 0.045 * np.sin(18.85 * t), 0.35 + 0.31 * t]), 0.002, 3, caps=False)
            c = GOODS_C[int(g.integers(8))]
            k = (i + 2 * j) % 4
            for z in (0.6,) if g.random() < 0.8 else (0.47,):
                if k == 0:
                    can(m, (x, y + 0.004, z), 0, c)
                elif k == 1:
                    _packet(m, (x, y + 0.004, z), 0.115, 0.155, 0.05, c, "SALT")
                elif k == 2:
                    bottle(m, (x, y + 0.004, z), 0, c, h=0.17, r=0.03)
                else:
                    _carton(m, (x, y + 0.004, z), (0.09, 0.12, 0.05), c, "OAT")
    X = 0.325  # the paying side
    z = D - 0.005
    page(m, "stack_till", (0.16, 0.1), (X, 1.5, z + 0.002))
    m.box("steel_satin", (0.18, 0.2, 0.006), (X, 1.31, z + 0.002), bevel=0.002)
    for i in range(12):
        m.box("plastic", (0.036, 0.03, 0.008), (X - 0.048 + 0.048 * (i % 3), 1.38 - 0.045 * (i // 3), z + 0.008), bevel=0.003, color="#2B2E30")
        m.text("screen_ink", "ABCDE1234XYZ"[i], 0.014, (X - 0.048 + 0.048 * (i % 3), 1.373 - 0.045 * (i // 3), z + 0.0122), depth=0.0003)
    m.box("steel_clean", (0.05, 0.06, 0.008), (X - 0.05, 1.14, z + 0.002), bevel=0.002)
    m.box("black", (0.004, 0.032, 0.002), (X - 0.05, 1.145, z + 0.006), bevel=0)
    m.box("plastic", (0.075, 0.05, 0.012), (X + 0.04, 1.14, z + 0.003), bevel=0.003, color="#2B2E30")
    m.box("lamp_green", (0.05, 0.004, 0.002), (X + 0.04, 1.145, z + 0.0095), bevel=0, color=0.3)
    m.box("steel_satin", (0.09, 0.07, 0.008), (X, 0.98, z + 0.002), bevel=0.002)
    m.box("black", (0.066, 0.046, 0.002), (X, 0.98, z + 0.006), bevel=0)
    m.box("black", (0.54, 0.2, 0.004), (cx, 0.37, D - 0.004), bevel=0)  # delivery flap
    m.box("plastic", (0.52, 0.18, 0.008), (cx, 0.37, D + 0.002), rx(-3), bevel=0.003, color="#33373A")
    m.text("plastic", "PUSH", 0.03, (cx, 0.36, D + 0.0068), rx(-3), 0.0008, color="#D8D2C4")
    m.text("plastic", name, 0.075, (0, H - 0.128, D - 0.005), depth=0.003, color="#E4DDD2", track=0.08)
    for k in range(18):  # air slots
        m.box("black", (0.01, 0.08, 0.007), (-0.255 + 0.03 * k, 0.17, D - 0.0065), bevel=0, skip="-z")


# ---------------------------------------------------------------- washing
def _peg(m, p):
    for s in (-1, 1):
        m.box("plastic", (0.009, 0.055, 0.005), np.asarray(p) + [0, -0.008, s * 0.005], rx(s * 4), bevel=0, color="#C7A878")


def hung(m, kind, x, y, w, h, color, g):
    """One wet thing pegged on a line that runs along X at height y. kind: towel, shirt, trousers, sock."""
    q = 6.28 * g.random()
    sway = lambda u, v: 0.012 * math.sin(7 * u + q) * (0.3 + v) + 0.02 * v * math.sin(3 * u + 2 * v + q)
    if kind == "towel":  # doubled over the line
        for s, l in ((1, h), (-1, h * 0.86)):
            m.sheet("cloth", lambda u, v, s=s, l=l: (x + w * u, y + 0.006 - l * v, s * (0.007 + 0.02 * v) + sway(u, v)), 12, 8, color=color, both=False)
        m.sheet("cloth", lambda u, v: (x + w * u, y + 0.006 + 0.006 * math.sin(math.pi * v), 0.007 - 0.014 * v + sway(u, 0)), 12, 3, color=color, both=False)
        for v in (0.86, 0.91):
            m.sheet("cloth", lambda a, b, v=v: (x + w * a, y + 0.006 - h * (v + 0.02 * b), 0.0085 + 0.02 * v + sway(a, v)), 12, 1, color=_rgb(color) * 0.5, both=False)
        ends = (0.06, 0.94)
    elif kind == "sock":
        for s in (0, 1):
            cx = x + 0.05 + 0.13 * s
            path = smooth_path([(cx, y, 0), (cx, y - 0.1, 0.003), (cx + 0.004, y - 0.19, 0.004), (cx + 0.035, y - 0.235, 0.004), (cx + 0.09, y - 0.245, 0.002)], 4)
            m.tube("cloth", path, 0.026, 10, color=color)
            m.tube("cloth", [(cx, y + 0.001, 0), (cx, y - 0.03, 0)], 0.028, 10, color=_rgb(color) * 0.55)
        for s in (0, 1):
            _peg(m, (x + 0.05 + 0.13 * s, y, 0))
        return
    else:
        if kind == "shirt":  # pegged at the shoulders, neck open, sleeves hanging by the sides
            neck = lambda u, d: d * max(0, 1 - ((u - 0.5) / 0.17) ** 2) ** 0.5
            for sg, d, tone in ((1, 0.075, 1.0), (-1, 0.02, 0.8)):
                m.sheet("cloth", lambda u, v, sg=sg, d=d: (x + w / 2 + (u - 0.5) * w * (1 - 0.05 * v), y - neck(u, d) * (1 - v) - h * v, sg * (0.004 + 0.022 * math.sin(math.pi * u) * min(1, 3 * v)) + sway(u, v)), 24, 8, color=_rgb(color) * tone, both=False)
            for sg in (-1, 1):
                a = np.array([x + w / 2 + sg * w * 0.47, y - 0.05, sway(0.5 + sg * 0.47, 0.05)])
                path = smooth_path([a, a + [sg * 0.05, -0.05, 0.004], a + [sg * 0.075, -0.17, 0.008], a + [sg * 0.07, -0.3, 0.006]], 3)
                arm = Mesh().tube("cloth", path - a, 0.055, 12, color=_rgb(color) * 0.93)
                arm.tube("cloth", [path[-1] - a + [0, 0.035, 0], path[-1] - a + [0, 0.0, 0]], 0.0575, 12, color=_rgb(color) * 0.6)
                m.merge(arm, a, scale=(1, 1, 0.3))
        else:
            for s in (-1, 1):
                m.sheet("cloth", lambda u, v, s=s: (x + w / 2 + s * w * 0.235 + w * 0.25 * math.cos(6.283 * u) * (1 - 0.3 * v) + s * 0.012 * v, y - 0.16 * h - h * 0.84 * v, 0.028 * math.sin(6.283 * u) + sway(s, v)),
                        14, 8, color=color, both=False)
            for s in (1, -1):
                m.sheet("cloth", lambda u, v, s=s: (x + w * (0.02 + 0.96 * u), y - 0.2 * h * v, s * 0.028 * math.sin(math.pi * min(max(u, 0.04), 0.96)) + sway(0, 0)), 12, 3, color=color, both=False)
            m.tube("cloth", [(x + w * 0.02, y - 0.012, sway(0, 0)), (x + w * 0.98, y - 0.012, sway(0, 0))], 0.012, 6, color=_rgb(color) * 0.6)
        ends = (0.1, 0.9)
    for e in ends:
        _peg(m, (x + w * e, y, sway(e, 0)))


def key(m, at, color, n, turn=0.0):
    """A room key on a hook, hanging below `at` with a numbered fob. Back at z=0."""
    at, q = np.asarray(at, float), rz(turn)
    p = lambda x, y, z: at + q @ np.array([x, y, z])
    m.tube("steel_clean", [at, at + [0, -0.002, 0.016], at + [0, 0.008, 0.022]], 0.002, 5)
    a = np.linspace(0, 2 * math.pi, 13)
    m.tube("steel_clean", [p(0.011 * math.cos(t), -0.010 + 0.011 * math.sin(t), 0.014) for t in a], 0.0013, 5, caps=False)
    m.cyl("steel_clean", 0.010, 0.002, p(-0.008, -0.03, 0.014), q @ rx(90), seg=14)
    m.box("steel_clean", (0.005, 0.032, 0.002), p(-0.008, -0.052, 0.015), q, bevel=0)
    for k in range(3):
        m.box("steel_clean", (0.004, 0.003, 0.002), p(-0.004, -0.052 - 0.006 * k, 0.015), q, bevel=0)
    m.box("enamel", (0.03, 0.046, 0.004), p(0.014, -0.044, 0.018), q, bevel=0.0015, color=color)
    m.text("plastic", n, 0.013, p(0.014, -0.05, 0.02), q, 0.0004, color="#E4DDD2")


# ---------------------------------------------------------------- plants
def leaves(m, at, n, l, w, seed=0, color=(0.75, 0.95, 0.65), up=(1.2, 2.0), droop=1.3, seg=8, twist=0.4, r0=0.01, tip=5, mat="leaf"):
    """A tuft of arching, folded leaves growing from `at`: `l` long and `w` half wide."""
    g = np.random.default_rng(seed)
    at = np.asarray(at, float)
    for i in range(n):
        a = 2.4 * i + 0.4 * g.random()
        d, s = np.array([math.cos(a), 0, math.sin(a)]), np.array([-math.sin(a), 0, math.cos(a)])
        L, W, U, tw, k = l * (0.65 + 0.5 * g.random()), w * (0.75 + 0.4 * g.random()), up[0] + (up[1] - up[0]) * (1 - i / n), twist * (g.random() - 0.5), 0.7 + 0.45 * g.random()

        def leaf(u, v):
            c = 2 * v - 1
            wide = W * (math.sin(math.pi * min(0.12 + 0.44 * u, 1)) * (1 - u ** tip) ** 0.8 + 0.0003)
            return at + d * (r0 + L * u * 0.8) + [0, L * (U * u - droop * u * u) + 0.4 * wide * abs(c), 0] + s * (c * wide + tw * L * u * u)
        m.sheet(mat, leaf, seg, 2, color=lambda u, v, k=k: np.array(color) * k * (1.25 if abs(v - 0.5) < 0.1 else 1), both=False)


@put
def drum_planter(m, seed=7, n=18, l=0.75, w=0.042, color="#4C5A66", h=0.45):
    """Oil drum cut down for a plant, with its rolled hoop, a hammered-over rim, drain holes and soil."""
    r = 0.29
    m.lathe("plastic", [(0, 0.012), (r - 0.012, 0.012), (r - 0.01, 0), (r + 0.006, 0), (r + 0.008, 0.008), (r + 0.006, 0.018), (r, 0.022), (r, h * 0.55), (r + 0.004, h * 0.58), (r + 0.014, h * 0.61),
                        (r + 0.014, h * 0.64), (r + 0.004, h * 0.67), (r, h * 0.7), (r, h - 0.012), (r + 0.006, h - 0.008), (r + 0.006, h), (r - 0.006, h), (r - 0.008, h - 0.09)], seg=36, color=color, crease=50)
    g = np.random.default_rng(seed)
    m.sheet("clay", lambda u, v: ((r - 0.008) * v * math.cos(6.283 * u), h - 0.045 + 0.02 * (1 - v) + 0.008 * math.sin(9 * u * 6.283) * v * (1 - v) * 4, -(r - 0.008) * v * math.sin(6.283 * u)), 24, 4, color="#4A3628", both=False)
    for k in range(3):
        a = 0.6 + 0.5 * k
        m.cyl("black", 0.012, 0.002, ((r - 0.0005) * math.cos(a), 0.05, (r - 0.0005) * math.sin(a)), ry(-math.degrees(a)) @ rz(-90), seg=12)
    leaves(m, (0, h - 0.05, 0), n, l, w, seed, up=(0.9, 1.9), droop=0.75, twist=0.3, r0=0.03)
    leaves(m, (0.09, h - 0.05, 0.07), 9, l * 0.42, w * 0.8, seed + 1, color=(0.95, 1.15, 0.6), up=(0.7, 1.5))
    leaves(m, (-0.1, h - 0.05, -0.05), 9, l * 0.42, w * 0.8, seed + 2, color=(0.95, 1.15, 0.6), up=(0.7, 1.5))


@put
def fish(m, l=0.24, color="#C9772E"):
    """A carp, nose to +X, floating at its own middle."""
    p = np.array([(-0.42, 0.03), (-0.3, 0.05), (-0.1, 0.1), (0.12, 0.125), (0.3, 0.105), (0.42, 0.06), (0.5, 0.012)]) * l
    prof = [(0.0005, p[0, 0])] + [(r, x) for x, r in p] + [(0.0003, p[-1, 0] + 0.004)]
    q = Mesh().lathe("enamel", prof, rot=rz(-90), seg=14, color=color, crease=80)
    m.merge(q, scale=(1, 1.15, 0.72))
    for s in (-1, 1):
        m.sheet("enamel", lambda u, v, s=s: (-l * (0.40 + 0.2 * u), s * l * 0.13 * u * v + 0.002 * s, l * 0.03 * u), 3, 2, color=_rgb(color) * 0.8)
        m.sheet("enamel", lambda u, v, s=s: (l * (0.2 - 0.14 * u), -0.05 * l, s * l * (0.07 + 0.12 * u * (0.4 + 0.6 * v))), 3, 2, color=_rgb(color) * 0.8)
        m.sphere("black", 0.012 * l * 2, (0.38 * l, 0.03 * l, s * 0.05 * l), seg=8, rings=5)
    m.sheet("enamel", lambda u, v: (l * (0.16 - 0.32 * u), l * (0.12 + 0.07 * v * math.sin(math.pi * min(u + 0.15, 1))), 0), 5, 2, color=_rgb(color) * 0.8)


# ---------------------------------------------------------------- mine, relay, clinic
def rubble(m, at, r, h, seed=0, color="#8E8E96", n=26, mat="concrete"):
    """A heap of broken rock: a rough mound with separate stones on it, r (or (rx, rz)) wide and h high."""
    g = np.random.default_rng(seed)
    a, b = (r, r) if np.isscalar(r) else r
    at, q = np.asarray(at, float), g.random((14, 6))
    top = lambda u, v: h * (1 - v ** 2) + 0.16 * h * (q[int(u * 13.99) % 14, int(v * 5.99)] - 0.5) * (0 < v < 1)
    m.sheet(mat, lambda u, v: at + [a * v * math.cos(6.283 * u), top(u % 1, v), -b * v * math.sin(6.283 * u)], 22, 6, color=_rgb(color) * 0.8, both=False)
    for _ in range(n):
        u, v = g.random(), g.random() ** 0.6 * 0.9
        s = min(a, b) * (0.14 + 0.2 * g.random()) * (0.7 + 0.5 * g.random(3))
        k = Mesh().sphere(mat, 1, seg=6, rings=4, color=_rgb(color) * (0.8 + 0.5 * g.random()))
        for mm, ps in k.parts.items():  # knock the corners about, then give every face its own light
            out = []
            for p, nn, uv, c, i in ps:
                f = 0.85 + 0.3 * np.abs(np.sin(p[:, 0] * 5.1 + p[:, 1] * 7.7 + p[:, 2] * 3.3 + _))
                p = (p * f[:, None])[i].reshape(-1, 3)
                t = p.reshape(-1, 3, 3)
                fn = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
                ok = np.linalg.norm(fn, axis=1) > 1e-6
                t, fn = t[ok], fn[ok]
                fn /= np.linalg.norm(fn, axis=1, keepdims=True)
                fn *= np.sign((fn * t.mean(1)).sum(1))[:, None]
                P = t.reshape(-1, 3)
                out.append((P, np.repeat(fn, 3, 0), P[:, [0, 2]], np.tile(c[0], (len(P), 1)), np.arange(len(P)).reshape(-1, 3)))
            k.parts[mm] = out
        m.merge(k, at + [a * v * math.cos(6.283 * u), top(u, v) - s[1] * 0.2, -b * v * math.sin(6.283 * u)], ry(360 * g.random()) @ rx(40 * g.random()), s)


@put
def ore_tub(m, color="#7A4A34", rock="#8E8E96", seed=0, full=True):
    """Mine tub on rails 0.8 m apart (tops at y=0): a V-bodied tipping skip on a frame, four flanged wheels, buffers, a coupling."""
    out = [(-0.52, 0.98), (-0.55, 0.98), (-0.55, 0.70), (-0.22, 0.34), (0.22, 0.34), (0.55, 0.70), (0.55, 0.98), (0.52, 0.98), (0.52, 0.71), (0.2, 0.37), (-0.2, 0.37), (-0.52, 0.71)]
    m.prism("plastic", out, 1.7, (-0.85, 0, 0), UPX, color=color)
    end = [(-0.55, 0.98), (-0.55, 0.70), (-0.22, 0.34), (0.22, 0.34), (0.55, 0.70), (0.55, 0.98)]
    for s in (-1, 1):
        m.prism("plastic", end, 0.03, (s * 0.865 - 0.015, 0, 0), UPX, color=color)
        m.box("plastic", (0.05, 0.05, 1.16), (s * 0.87, 0.985, 0), bevel=0.008, color=_rgb(color) * 0.7)
        m.box("plastic", (1.74, 0.05, 0.05), (0, 0.985, s * 0.555), bevel=0.008, color=_rgb(color) * 0.7)
        for x in (-0.45, 0, 0.45):
            m.beam("plastic", (x, 0.70, s * 0.565), (x, 0.96, s * 0.565), 0.05, 0.02, color=_rgb(color) * 0.8)
            m.beam("plastic", (x, 0.36, s * 0.235), (x, 0.70, s * 0.562), 0.05, 0.02, color=_rgb(color) * 0.8)
        m.box("steel_dark", (1.9, 0.1, 0.06), (0, 0.25, s * 0.28), bevel=0.006)
        m.prism("steel_dark", [(-0.24, 0.2), (0.24, 0.2), (0.1, 0.42), (-0.1, 0.42)], 0.03, (s * 0.92 - 0.015, 0, 0), UPX)
        m.rod("steel_satin", (s * 0.88, 0.40, 0), (s * 0.97, 0.40, 0), 0.03, seg=16, caps=True)
        m.box("steel_dark", (0.05, 0.12, 0.62), (s * 0.95, 0.25, 0), bevel=0.006)
        for z in (-0.18, 0.18):
            m.rod("steel_dark", (s * 0.95, 0.25, z), (s * 1.0, 0.25, z), 0.05, seg=18, caps=True)
        a = np.linspace(0, 2 * math.pi, 15)
        m.tube("steel_satin", np.column_stack([s * 1.0 + 0.045 * np.cos(a), 0 * a + 0.22, 0.03 * np.sin(a)]), 0.009, 7, caps=False)
        m.rod("steel_satin", (s * 0.52, 0.17, -0.42), (s * 0.52, 0.17, 0.42), 0.022, seg=12)
        for z in (-1, 1):
            q = rx(90 * z)
            m.lathe("steel_satin", [(0, 0.05), (0.05, 0.05), (0.06, 0.02), (0.13, 0.015), (0.14, 0.045), (0.17, 0.045), (0.17, -0.03), (0.195, -0.035), (0.195, -0.05), (0, -0.05)][::-1], (s * 0.52, 0.17, z * 0.4), q, seg=26, crease=45)
            m.box("steel_dark", (0.12, 0.1, 0.05), (s * 0.52, 0.2, z * 0.3), bevel=0.006)
    if full:
        rubble(m, (0, 0.78, 0), (0.8, 0.5), 0.36, seed, rock, 24)


@put
def rock_drill(m, color="#B5602F"):
    """Tracked drilling rig, 3.9 m with its feed, working towards +X: two crawler tracks, an engine housing, a jointed boom, a feed beam and rod."""
    for s in (-1, 1):
        a = np.linspace(math.pi / 2, 3 * math.pi / 2, 9)
        loop = [(-0.95 + 0.24 * math.cos(t), 0.26 + 0.24 * math.sin(t)) for t in a] + [(0.95 - 0.24 * math.cos(t), 0.26 - 0.24 * math.sin(t)) for t in a]
        inner = [(x * 0.985, 0.26 + (y - 0.26) * 0.84) for x, y in loop]
        m.prism("rubber", loop, 0.32, (0, 0, s * 0.62 - 0.16), np.array([[1, 0, 0], [0, 0, 1], [0, 1, 0]], float), holes=[inner[::-1]])
        run = np.array(loop + loop[:1])
        L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(run, axis=0), axis=1))])
        for k in range(38):  # track shoes
            t = L[-1] * k / 38
            x, y = np.interp(t, L, run[:, 0]), np.interp(t, L, run[:, 1])
            x2, y2 = np.interp((t + 0.02) % L[-1], L, run[:, 0]), np.interp((t + 0.02) % L[-1], L, run[:, 1])
            m.box("steel_dark", (0.055, 0.02, 0.33), (x, y, s * 0.62), rz(math.degrees(math.atan2(y2 - y, x2 - x))), bevel=0)
        for x, r in ((-0.95, 0.2), (0.95, 0.2), (-0.45, 0.1), (0, 0.1), (0.45, 0.1)):
            y = 0.26 if r > 0.15 else 0.165
            m.rod("steel_satin", (x, y, s * 0.5), (x, y, s * 0.75), r, seg=26, caps=True)
            m.rod("steel_dark", (x, y, s * 0.75), (x, y, s * 0.775), r * 0.4, seg=16, caps=True)
        m.box("plastic", (1.7, 0.12, 0.18), (0, 0.29, s * 0.62), bevel=0.01, color=color)
    m.box("steel_dark", (1.5, 0.24, 0.92), (0, 0.38, 0), bevel=0.01)
    m.box("plastic", (1.25, 0.62, 0.95), (-0.35, 0.82, 0), bevel=0.05, color=color)
    for s in (-1, 1):
        for k in range(8):
            m.box("black", (0.5, 0.018, 0.008), (-0.5, 0.68 + 0.04 * k, s * 0.474), bevel=0)
        m.box("steel_satin", (0.02, 0.08, 0.02), (0.1, 0.85, s * 0.485), bevel=0.004)
    m.rod("steel_dark", (-0.75, 1.12, 0.3), (-0.75, 1.42, 0.3), 0.045, seg=18, caps=True)
    m.box("steel_dark", (0.3, 0.34, 0.5), (0.2, 1.24, -0.2), rz(12), bevel=0.02)  # controls
    page(m, "stack_drill", (0.36, 0.22), np.array([0.2, 1.24, -0.2]) + rz(12) @ np.array([-0.151, 0.03, 0]), rz(12) @ ry(-90))
    for z in (-0.32, -0.2, -0.08):
        m.rod("steel_clean", (0.13, 1.4, z), (0.09, 1.56, z), 0.007, seg=8)
        m.sphere("plastic", 0.02, (0.09, 1.57, z), seg=12, rings=7, color="#8E221A")
    # boom, its rams, the feed
    m.cyl("steel_dark", 0.2, 0.32, (0.5, 0.5, 0.15), seg=28)
    a, b, c = np.array([0.52, 0.86, 0.15]), np.array([1.25, 1.35, 0.15]), np.array([1.62, 1.18, 0.15])
    for p, r in ((a, 0.11), (b, 0.1), (c, 0.08)):
        m.rod("steel_satin", p - [0, 0, 0.13], p + [0, 0, 0.13], r, seg=22, caps=True)
    m.beam("plastic", a, b, 0.2, 0.16, bevel=0.015, color=color)
    m.beam("plastic", b, c, 0.16, 0.14, bevel=0.012, color=color)
    m.rod("steel_dark", (0.72, 0.62, 0.15), (0.98, 0.93, 0.15), 0.05, seg=16, caps=True)
    m.rod("steel_clean", (0.98, 0.93, 0.15), (1.12, 1.15, 0.15), 0.028, seg=14)
    y = 1.12
    m.box("steel_dark", (2.0, 0.09, 0.16), (1.7, y, 0.34), bevel=0.006)
    m.box("steel_dark", (0.24, 0.2, 0.14), (1.62, y, 0.22), bevel=0.008)
    for z in (0.29, 0.39):
        m.box("steel_clean", (2.0, 0.02, 0.025), (1.7, y + 0.055, z), bevel=0)
    m.box("plastic", (0.56, 0.17, 0.18), (1.05, y + 0.155, 0.34), bevel=0.015, color="#B8923A")
    m.rod("steel_clean", (1.3, y + 0.155, 0.34), (2.95, y + 0.155, 0.34), 0.022, seg=14)
    m.box("steel_dark", (0.05, 0.18, 0.12), (2.66, y + 0.11, 0.34), bevel=0.006)
    m.lathe("steel_clean", [(0.022, 0), (0.045, 0.03), (0.05, 0.09), (0.038, 0.11), (0, 0.115)], (2.9, y + 0.155, 0.34), rz(-90), seg=20)
    for k in range(3):
        m.tube("rubber", smooth_path([(0.15, 1.0, 0.1 + 0.05 * k), (0.5, 1.35 + 0.05 * k, 0.2 + 0.05 * k), (0.8, 1.6, 0.32 + 0.03 * k), (0.95, y + 0.24, 0.3 + 0.04 * k)], 7), 0.016, 8)
    m.lathe("lamp_cool", [(0.05, 0), (0, 0.004)], (0.3, 1.32, 0.3), rz(-90), seg=18, color=0.6)
    m.lathe("steel_dark", [(0, -0.09), (0.05, -0.07), (0.062, 0.0), (0.056, 0.004), (0.05, -0.002)], (0.3, 1.32, 0.3), rz(-90), seg=20)
    m.rod("steel_dark", (0.26, 1.13, 0.3), (0.26, 1.29, 0.3), 0.012, seg=8)


@put
def cap_lamp(m, lit="lamp_green", bay=1):
    """Miner's cap lamp in its charging bay, 0.26 x 0.4 m, back at z=0: a lamp head on a hook, a battery in the cradle, the lead between."""
    m.box("steel_satin", (0.27, 0.02, 0.12), (0, 0.02, 0.06), bevel=0.002)
    for s in (-1, 1):
        m.box("steel_satin", (0.008, 0.07, 0.11), (s * 0.07, 0.06, 0.055), bevel=0)
    m.box("steel_satin", (0.146, 0.03, 0.006), (0, 0.045, 0.112), bevel=0)
    m.box("plastic", (0.125, 0.16, 0.07), (0, 0.11, 0.06), bevel=0.012, color="#26282A")
    m.box("plastic", (0.08, 0.04, 0.002), (0, 0.13, 0.0958), bevel=0, color="#B8923A")
    m.text("plastic", f"{bay:02d}", 0.026, (0, 0.117, 0.0968), depth=0.0005, color=INK)
    q = rx(78)
    c = np.array([0, 0.3, 0.05])
    m.lathe("plastic", [(0, -0.045), (0.022, -0.04), (0.034, -0.015), (0.038, 0.012), (0.034, 0.018), (0.03, 0.013)], c, q, seg=14, color="#26282A", crease=60)
    m.lathe("glass_clear", [(0.031, 0.014), (0, 0.016)], c, q, seg=20)
    m.lathe("steel_clean", [(0.03, 0.012), (0.018, -0.008), (0, -0.014)], c, q, seg=20, crease=80)
    m.box("steel_satin", (0.02, 0.05, 0.05), (0, 0.325, 0.02), bevel=0.003)
    m.tube("rubber", smooth_path([c + [0, 0.02, -0.03], (0.05, 0.33, 0.03), (0.1, 0.24, 0.06), (0.085, 0.14, 0.07), (0.05, 0.19, 0.06)], 3), 0.004, 5)
    m.box(lit, (0.012, 0.012, 0.003), (0.1, 0.04, 0.119), bevel=0, color=0.5)


@put
def radio_set(m, seed=0, w=1.3, h=0.36):
    """Rack drawer of radio gear, w x h, front at z=0: handles, a tuning dial, meters, rows of lamps and switches, a lead. Four different faces."""
    g = np.random.default_rng(seed)
    k = seed % 4
    m.box("plastic", (w, h, 0.02), (0, h / 2, -0.01), bevel=0.003, color=("#4A5054", "#C9C5BA", "#3E4A46", "#4A5054")[k])
    ink = INK if k == 1 else "#D8D2C4"
    q = rx(90)
    for s in (-1, 1):
        handle(m, (s * (w / 2 - 0.035), h / 2, 0), h * 0.55, rz(90), out=0.035, r=0.005)
        for y in (0.03, h - 0.03):
            m.cyl("steel_clean", 0.008, 0.004, (s * (w / 2 - 0.035), y, 0), q, seg=12)

    def knob(x, y, r, c="#1B1D1F"):
        m.lathe("steel_clean", [(r * 1.25, 0), (r * 1.25, 0.003), (r, 0.004)], (x, y, 0), q, seg=10)
        m.lathe("plastic", [(r, 0.003), (r * 0.92, 0.02), (r * 0.8, 0.023), (0, 0.023)], (x, y, 0), q, seg=12, color=c, crease=50)
        a = 6.28 * g.random()
        m.box("paper", (0.002, r * 0.7, 0.0008), (x + r * 0.45 * math.sin(a), y + r * 0.45 * math.cos(a), 0.0235), rz(-math.degrees(a)), bevel=0)

    def meter_(x, y, s):
        m.box("plastic", (s * 1.12, s * 0.86, 0.012), (x, y, 0.006), bevel=0.003, color="#1B1D1F")
        m.box("window_warm", (s, s * 0.72, 0.008), (x, y, 0.009), bevel=0, color=0.35)
        for i in range(7):
            a = math.radians(140 - 100 * i / 6)
            m.box("plastic", (0.0018, s * 0.09, 0.0006), (x + s * 0.5 * math.cos(a), y - s * 0.28 + s * 0.52 * math.sin(a), 0.0133), rz(math.degrees(a) - 90), bevel=0, color=INK)
        a = math.radians(140 - 100 * g.random())
        m.beam("plastic", (x, y - s * 0.28, 0.0142), (x + s * 0.44 * math.cos(a), y - s * 0.28 + s * 0.44 * math.sin(a), 0.0142), 0.002, 0.0008, color="#8E221A")
    if k == 0:
        m.lathe("plastic", [(0.075, 0.003), (0.075, 0.02), (0.06, 0.03), (0, 0.03)], (-0.32, h * 0.5, 0), q, seg=36, color="#1B1D1F", crease=50)
        m.cyl("plastic", 0.012, 0.02, (-0.29, h * 0.5 + 0.035, 0.03), q, seg=14, color="#1B1D1F")
        m.box("window_warm", (0.44, 0.07, 0.008), (0.12, h * 0.68, -0.002), bevel=0, color=0.35)
        for i in range(23):
            m.box("plastic", (0.0018, 0.03 if i % 5 == 0 else 0.018, 0.0006), (-0.08 + 0.018 * i, h * 0.68 + 0.012, 0.0023), bevel=0, color=INK)
        m.box("plastic", (0.003, 0.06, 0.001), (0.02 + 0.2 * g.random(), h * 0.68, 0.003), bevel=0, color="#8E221A")
        for i in range(4):
            knob(-0.06 + 0.12 * i, h * 0.28, 0.02)
        m.text("plastic", "TUNE", 0.02, (-0.32, h * 0.84, 0), depth=0.0006, color=ink)
        meter_(0.47, h * 0.5, 0.13)
    elif k == 1:
        for i in range(3):
            meter_(-0.45 + 0.17 * i, h * 0.62, 0.13)
            knob(-0.45 + 0.17 * i, h * 0.2, 0.018)
        for i in range(10):
            for j in range(3):
                x, y = 0.1 + 0.045 * i, h * 0.25 + 0.085 * j
                m.lathe("steel_clean", [(0.011, 0), (0.011, 0.004), (0.006, 0.004)], (x, y, 0), q, seg=8)
                m.lathe("black", [(0.006, 0.0035), (0, 0.0035)], (x, y, 0), q, seg=8)
        for i, c in enumerate(("#8E221A", "#B8923A", "#33604F")):  # patch leads
            a = np.array([0.1 + 0.045 * i, h * 0.25 + 0.17, 0.0])
            b = np.array([0.33 + 0.09 * i, h * 0.25 + 0.085 * (i % 2), 0.0])
            m.tube("plastic", smooth_path([a, a + [0, 0, 0.035], (a + b) / 2 + [0, -0.12, 0.05], b + [0, 0, 0.035], b], 6), 0.0045, 7, color=c)
    elif k == 2:
        page(m, "stack_relay_b", (0.42, h * 0.8), (-0.3, h * 0.5, 0.002))
        for i in range(8):
            for j in range(2):
                x, y = 0.02 + 0.062 * i, h * (0.3 + 0.4 * j)
                m.cyl("steel_clean", 0.008, 0.005, (x, y, 0), q, seg=6)
                m.rod("steel_clean", (x, y, 0.004), (x, y + (0.012 if g.random() < 0.7 else -0.012), 0.022), 0.003, seg=4, caps=True)
                m.box(("lamp_green", "lamp_amber")[int(g.random() < 0.25)], (0.008, 0.008, 0.002), (x, y + 0.04, 0.001), bevel=0, color=0.4 if g.random() < 0.7 else 0.05)
    else:
        for i in range(6):  # speaker slots
            m.box("black", (0.22, 0.008, 0.008), (-0.42, h * 0.22 + 0.034 * i, -0.0025), bevel=0)
        for i in range(12):
            x = -0.2 + 0.055 * i
            m.box("black", (0.007, h * 0.62, 0.002), (x, h * 0.5, 0.0005), bevel=0)
            m.box("steel_clean", (0.026, 0.03, 0.016), (x, h * (0.28 + 0.4 * g.random()), 0.01), bevel=0.003)
        m.box("lamp_red" if g.random() < 0.3 else "lamp_green", (0.03, 0.01, 0.002), (0.52, h * 0.8, 0.001), bevel=0, color=0.35)
        knob(0.52, h * 0.4, 0.026, "#8E221A")


# ---------------------------------------------------------------- scrap, theatre, sled
def facets(m, mat, tri, colors):
    """Loose flat triangles (n, 3, 3), one colour each, lit face by face."""
    t = np.asarray(tri, float)
    n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
    q = t.reshape(-1, 3)
    for c in np.unique(colors, axis=0):
        k = np.repeat((colors == c).all(1), 3)
        v = q[k]
        m.add(mat, v, np.repeat(n, 3, 0)[k], v[:, :2] + v[:, 2:], np.arange(len(v)).reshape(-1, 3), c)


@put
def bale(m, size=(1.3, 1.1, 1.3), seed=0, colors=("#5A3A2C", "#6B4A38", "#3E4A52", "#6E6A62", "#5E2F28"), n=9):
    """Pressed scrap: a block of crushed painted sheet with two steel straps round it. Stands on y=0."""
    g = np.random.default_rng(seed)
    bump = g.random((n + 1, n + 1, n + 1))
    S = np.asarray(size, float)

    def pt(i, j, k):
        u = np.array([i, j, k]) / n - 0.5
        round_ = 1 - 0.05 * np.sort(np.abs(u) * 2)[1] ** 8
        return u * S * round_ * (1 - 0.085 * bump[i, j, k]) + [0, S[1] / 2, 0]
    tri, col = [], []
    pal = [np.asarray(_rgb(c)) for c in colors]
    mix = g.random((4, 4, 4))
    for ax in range(3):
        for side in (0, n):
            for a in range(n):
                for b in range(n):
                    c = []
                    for da, db in ((0, 0), (1, 0), (1, 1), (0, 1)):
                        q = [0, 0, 0]
                        q[ax], q[(ax + 1) % 3], q[(ax + 2) % 3] = side, a + da, b + db
                        c.append(pt(*q))
                    if side == 0:
                        c = c[::-1]
                    flip = g.random() < 0.5
                    tri += [(c[0], c[1], c[2]), (c[0], c[2], c[3])] if flip else [(c[1], c[2], c[3]), (c[1], c[3], c[0])]
                    k = pal[int((len(pal) - 0.001) * mix[(a * 4 // n + ax) % 4, b * 3 // n, (side > 0) * 2 + ax % 2])]
                    s = 0.8 + 0.1 * round(4 * g.random())
                    col += [k * s, k * s]
    facets(m, "white", tri, np.round(np.array(col), 3))
    for s in (-0.27, 0.27):
        for y in (0.006, S[1] - 0.006):
            m.box("steel_dark", (0.05, 0.012, S[2]), (s * S[0], y, 0), bevel=0)
        for z in (-1, 1):
            m.box("steel_dark", (0.05, S[1], 0.012), (s * S[0], S[1] / 2, z * (S[2] / 2 - 0.006)), bevel=0)


@put
def theatre_table(m, color="#3F5F66"):
    """Operating table 2.0 x 0.6 m, top at 0.92: a foot plate, a lifting column in a bellows, a jointed bed with rails, an arm board."""
    m.box("steel_satin", (1.1, 0.07, 0.56), (0, 0.045, 0), bevel=0.02)
    m.box("steel_dark", (0.34, 0.3, 0.32), (0, 0.23, 0), bevel=0.03)
    prof = [(0.2 if k % 2 else 0.165, 0.38 + 0.03 * k) for k in range(12)]
    m.lathe("rubber", prof, seg=28, crease=20)
    m.box("steel_satin", (0.7, 0.05, 0.44), (0, 0.75, 0), bevel=0.01)
    for s in (-1, 1):
        m.rod("steel_clean", (-0.98, 0.80, s * 0.315), (0.98, 0.80, s * 0.315), 0.011, seg=10, caps=True)
        for x in (-0.9, -0.3, 0.3, 0.9):
            m.box("steel_satin", (0.04, 0.025, 0.04), (x, 0.80, s * 0.295), bevel=0.003)
        m.rod("steel_clean", (s * 0.3, 0.09, 0.2), (s * 0.3, 0.13, 0.36), 0.012, seg=10, caps=True)
        m.box("rubber", (0.12, 0.02, 0.07), (s * 0.3, 0.135, 0.37), rx(-12), bevel=0.006)
    for x, w in ((-0.79, 0.38), (-0.2, 0.76), (0.6, 0.8)):
        m.box("steel_satin", (w, 0.035, 0.56), (x, 0.80, 0), bevel=0.006)
        m.box("leather", (w - 0.01, 0.08, 0.56), (x, 0.865, 0), bevel=0.025, color=color)
    m.box("cloth", (0.3, 0.05, 0.4), (-0.79, 0.925, 0), bevel=0.022, color="#C9D8D2")
    m.box("steel_satin", (0.12, 0.02, 0.6), (-0.35, 0.80, 0.6), bevel=0.005)
    m.box("leather", (0.14, 0.05, 0.56), (-0.35, 0.84, 0.62), bevel=0.02, color=color)
    m.box("plastic", (0.09, 0.16, 0.025), (0.45, 0.71, 0.33), bevel=0.006, color="#33373A")
    for k in range(3):
        for s in (-1, 1):
            m.cyl("plastic", 0.009, 0.004, (0.45 + s * 0.02, 0.66 + 0.04 * k, 0.3425), rx(90), seg=12, color="#9FB8B0")


def theatre_arm(m, top, elbow, wrist, tip, color="#C9C5BA"):
    """Jointed arm from a ceiling plate: drum joints, tapering links and a slim tool with a grip."""
    a, b, c, d = (np.asarray(v, float) for v in (top, elbow, wrist, tip))
    m.cyl("steel_satin", 0.16, 0.05, a - [0, 0.05, 0], seg=32)
    m.rod("plastic", a - [0, 0.03, 0], b, 0.065, seg=24, color=color)
    for p, q, r in ((b, c, 0.055), (c, d + (c - d) * 0.45, 0.042)):
        f = (q - p) / np.linalg.norm(q - p)
        s = np.cross(f, [0, 1, 0])
        s /= np.linalg.norm(s)
        m.rod("plastic", p - s * 0.085, p + s * 0.085, r * 1.75, seg=30, caps=True, color="#4C5A66")
        m.rod("steel_clean", p - s * 0.09, p + s * 0.09, r * 0.8, seg=20, caps=True)
        m.beam("plastic", p, q, r * 2, r * 1.8, bevel=0.012, color=color)
    e = d + (c - d) * 0.45
    f = (d - e) / np.linalg.norm(d - e)
    m.rod("steel_satin", e - f * 0.03, e + f * 0.09, 0.05, seg=24, caps=True)
    m.rod("rubber", e + f * 0.09, e + f * 0.19, 0.022, seg=16, caps=True)
    m.rod("steel_clean", e + f * 0.19, d, 0.006, seg=10, caps=True)
    m.tube("rubber", smooth_path([b + [0.05, 0.1, 0], (b + c) / 2 + [0.08, 0.06, 0], c + [0.08, 0.02, 0], e + [0.05, 0.03, 0]], 6), 0.009, 7)


def theatre_lamp(m, ceil, y, r=0.36):
    """Shadowless lamp: a ceiling stem, a yoke, a shallow round housing with seven lit lenses and a handle to aim it."""
    c = np.array([ceil[0], y, ceil[2]], float)
    m.cyl("steel_satin", 0.12, 0.04, np.asarray(ceil, float) - [0, 0.04, 0], seg=28)
    m.rod("steel_clean", ceil, c + [0, 0.24, 0], 0.024, seg=16)
    m.tube("steel_satin", smooth_path([c + [-r - 0.04, 0.03, 0], c + [-r - 0.04, 0.17, 0], c + [-r * 0.6, 0.25, 0], c + [r * 0.6, 0.25, 0], c + [r + 0.04, 0.17, 0], c + [r + 0.04, 0.03, 0]], 6), 0.014, 10)
    for s in (-1, 1):
        m.rod("steel_dark", c + [s * (r - 0.02), 0.03, 0], c + [s * (r + 0.07), 0.03, 0], 0.024, seg=16, caps=True)
    m.lathe("plastic", [(0, 0.13), (r * 0.45, 0.12), (r * 0.9, 0.07), (r, 0.03), (r, 0), (r * 0.96, -0.006), (r * 0.94, 0.004), (0, 0.004)][::-1], c, seg=44, color="#D8D4C8", crease=40)
    for k in range(7):
        a = k * math.tau / 6
        o = c + ([0.62 * r * math.cos(a), 0, 0.62 * r * math.sin(a)] if k < 6 else np.zeros(3))
        if k < 6:
            m.lathe("steel_clean", [(0.075, 0.004), (0.082, -0.004), (0.075, -0.008), (0.066, 0.002)], o, seg=26)
            m.lathe("lamp_cool", [(0, -0.001), (0.068, 0.001)], o, seg=24, color=0.55)
    m.lathe("rubber", [(0, -0.13), (0.014, -0.128), (0.019, -0.11), (0.014, -0.05), (0.028, 0.004)], c, seg=18)


@put
def ambulance(m, body="#C4C0B4", band="#5E8C7F"):
    """Ambulance sled, 2.2 wide and 4.7 long, nose to -Z: a cab and a box on two spring skis, with doors that look like doors."""
    pro = [(-2.3, 0.95), (-2.32, 1.3), (-1.72, 1.5), (-1.28, 2.18), (-1.0, 2.3), (2.12, 2.3), (2.2, 2.22), (2.2, 0.82), (-2.1, 0.82)]
    n = len(pro)
    tri, w = [], 1.08
    q = lambda k, s, inset=0.0: np.array([s * (w - inset), pro[k % n][1], pro[k % n][0]])
    mid = np.array([0, 1.55, 0])
    inn = [tuple(np.array(v) + (np.array([0, 1.55]) - v) * 0.045) for v in pro]
    for k in range(n):  # skin, with the long edges cut back
        a, b = q(k, -1, 0.07), q(k + 1, -1, 0.07)
        c, d = q(k + 1, 1, 0.07), q(k, 1, 0.07)
        tri += [(a, b, c), (a, c, d)]
        for s in (-1, 1):
            i0, i1 = (np.array([s * w, inn[j % n][1], inn[j % n][0]]) for j in (k, k + 1))
            o0, o1 = q(k, s, 0.07), q(k + 1, s, 0.07)
            f = np.array([s * w, 1.55, 0.2])
            tri += [(o0, i0, i1), (o0, i1, o1), (i0, f, i1)] if s < 0 else [(o0, i1, i0), (o0, o1, i1), (i0, i1, f)]
    t = np.array(tri)
    nn = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
    bad = ((t.mean(1) - mid) * nn).sum(1) < 0
    t[bad] = t[bad][:, ::-1]
    facets(m, "white", t, np.tile(np.asarray(_rgb(body)), (len(t), 1)))
    tilt = math.degrees(math.atan2(0.44, 0.68))
    at = np.array([0, 1.84, -1.5])
    # windscreen on the slope of the nose
    m.box("black", (1.86, 0.74, 0.012), at, ry(180) @ rx(-tilt), bevel=0.004)
    m.box("glass_dark", (1.78, 0.66, 0.012), at + ry(180) @ rx(-tilt) @ np.array([0, 0, 0.006]), ry(180) @ rx(-tilt), bevel=0.003)
    for s in (-1, 1):
        m.beam("rubber", at + ry(180) @ rx(-tilt) @ np.array([s * 0.1, -0.31, 0.018]), at + ry(180) @ rx(-tilt) @ np.array([s * 0.66, -0.1, 0.018]), 0.014, 0.012)
        S = ry(90 * s)
        P = lambda z, y, out=0.0: np.array([s * (w + out), y, z])
        m.box("white", (3.9, 0.2, 0.008), P(0.2, 1.24, 0.003), S, bevel=0, color=band)
        m.box("glass_dark", (0.62, 0.42, 0.01), P(-1.0, 1.84, 0.004), S, bevel=0.003)  # cab window
        m.box("rubber", (0.7, 0.03, 0.02), P(-1.0, 2.07, 0.006), S, bevel=0)
        for z0, z1 in ((-1.42, -0.6), (0.1, 1.5)):  # door seams
            for z in (z0, z1):
                m.box("black", (0.012, 1.26, 0.004), P(z, 1.52, 0.002), S, bevel=0)
            for y in (0.9, 2.15):
                m.box("black", (z1 - z0, 0.012, 0.004), P((z0 + z1) / 2, y, 0.002), S, bevel=0)
        handle(m, P(-0.68, 1.42), 0.16, S, out=0.035, r=0.009)
        handle(m, P(0.22, 1.42), 0.3, S @ rz(90), out=0.045, r=0.011)
        m.box("steel_dark", (1.9, 0.04, 0.03), P(1.1, 2.2, 0.018), S, bevel=0.004)  # slide rail
        m.box("glass_dark", (0.7, 0.34, 0.01), P(1.02, 1.86, 0.004), S, bevel=0.003)
        for a, b in ((0.42, 0.13), (0.13, 0.42)):
            m.box("lamp_green", (a, b, 0.012), P(0.44, 1.8, 0.004), S, bevel=0, color=0.35)
        m.box("steel_satin", (1.3, 0.03, 0.2), P(0.8, 0.72, 0.03), S @ rx(90) @ rx(-90), bevel=0.004)  # step
        for z in (0.25, 1.35):
            m.beam("steel_dark", P(z, 0.86, -0.1), P(z, 0.72, 0.02), 0.03)
        m.box("steel_dark", (0.2, 0.13, 0.05), (s * 0.78, 1.17, -2.305), bevel=0.01)  # lamps
        m.lathe("lamp_cool", [(0, 0.03), (0.05, 0.026)][::-1], (s * 0.78, 1.17, -2.305), rx(-90), seg=22, color=0.6)
        m.box("lamp_red", (0.09, 0.2, 0.02), (s * 0.93, 1.3, 2.205), bevel=0.005, color=0.4)
        # skis: a turned-up runner on two sprung legs
        z = np.array([-2.5, -2.36, -2.12, -1.8, 2.1, 2.3])
        y = np.array([0.42, 0.22, 0.08, 0.04, 0.04, 0.07])
        run = [(-a, b) for a, b in zip(z, y)]
        m.prism("steel_dark", [(a, b + 0.03) for a, b in run] + [(a, b - 0.03) for a, b in run[::-1]], 0.26, (s * 0.92 - 0.13, 0, 0), UPX)
        for zz in (-1.35, 1.45):
            m.box("steel_dark", (0.2, 0.08, 0.34), (s * 0.92, 0.1, zz), bevel=0.01)
            m.beam("steel_dark", (s * 0.92, 0.12, zz), (s * 0.78, 0.9, zz - 0.3), 0.08, 0.08, bevel=0.01)
            m.rod("steel_clean", (s * 0.92, 0.13, zz + 0.1), (s * 0.80, 0.55, zz + 0.22), 0.022, seg=12)
            m.rod("steel_dark", (s * 0.845, 0.4, zz + 0.18), (s * 0.72, 0.9, zz + 0.3), 0.04, seg=16, caps=True)
        m.box("steel_dark", (0.12, 0.2, 0.05), (s * 1.17, 1.72, -1.25), bevel=0.02)  # mirror
        m.rod("steel_dark", (s * 1.05, 1.72, -1.25), (s * 1.12, 1.72, -1.25), 0.012, seg=8)
        m.box("steel_clean", (0.1, 0.17, 0.004), (s * 1.17, 1.72, -1.223), bevel=0)
    # back: two doors with handles, hinges and small windows
    for s in (-1, 1):
        m.box("black", (0.012, 1.24, 0.004), (s * 0.84, 1.54, 2.202), bevel=0)
        m.box("glass_dark", (0.42, 0.34, 0.01), (s * 0.4, 1.9, 2.204), bevel=0.003)
        m.rod("steel_satin", (s * 0.1, 1.0, 2.225), (s * 0.1, 2.12, 2.225), 0.012, seg=12, caps=True)
        m.box("steel_satin", (0.05, 0.2, 0.025), (s * 0.1, 1.42, 2.235), bevel=0.006)
        for yy in (1.1, 1.55, 2.0):
            m.box("steel_dark", (0.05, 0.1, 0.03), (s * 0.86, yy, 2.21), bevel=0.005)
    m.box("black", (0.012, 1.24, 0.004), (0, 1.54, 2.202), bevel=0)
    m.box("white", (1.66, 0.16, 0.006), (0, 1.24, 2.203), bevel=0, color=band)
    m.box("steel_dark", (1.9, 0.1, 0.24), (0, 0.76, 2.24), bevel=0.012)
    m.box("steel_dark", (1.7, 0.16, 0.06), (0, 0.98, -2.33), bevel=0.02)
    m.box("steel_dark", (1.3, 0.05, 0.24), (0, 2.32, -0.85), bevel=0.01)
    for s in (-1, 1):
        m.lathe("lamp_amber", [(0.085, 0.0), (0.085, 0.07), (0.06, 0.1), (0, 0.11)], (s * 0.48, 2.345, -0.85), seg=24, color=0.45)
    m.rod("steel_dark", (0.6, 2.3, 1.7), (0.6, 3.2, 1.7), 0.008, seg=8, caps=True)
    m.box("white", (1.1, 0.14, 0.9), (0, 2.36, 0.9), bevel=0.03, color=body)
    for k in range(6):
        m.box("black", (0.9, 0.012, 0.05), (0, 2.428, 0.6 + 0.12 * k), bevel=0)


@put
def torch_arm(m, color="#B5602F", tip=(-1.5, 1.16, -1.95), base=(0.34, 0.03)):
    """Cutting arm: a bolted post, two swinging box arms on drum joints, a torch on a slide with its flame at `tip`, hoses along it."""
    t = np.array(tip, float)
    m.box("steel_dark", (0.5, 0.03, 0.5), (0, 0.015, 0), bevel=0.005)
    for sx in (-1, 1):
        for sz in (-1, 1):
            m.cyl("steel_satin", 0.022, 0.025, (sx * 0.19, 0.03, sz * 0.19), seg=6)
    m.cyl("plastic", 0.1, 2.35, (0, 0.03, 0), seg=28, color=color)
    y = 2.2
    e = np.array([t[0] * 0.25 - 0.45, y, t[2] * 0.6])
    h = np.array([t[0], y, t[2]])
    m.beam("plastic", (0, y, 0), e, 0.16, 0.12, bevel=0.012, color=color)
    m.beam("plastic", e - [0, 0.17, 0], h - [0, 0.17, 0], 0.13, 0.1, bevel=0.01, color=color)
    m.cyl("steel_dark", 0.13, 0.26, (0, y - 0.13, 0), seg=30)
    m.cyl("steel_dark", 0.11, 0.42, e - [0, 0.27, 0], seg=30)
    m.box("steel_dark", (0.12, 0.5, 0.1), h - [0, 0.3, 0], bevel=0.01)
    m.rod("steel_clean", h - [0, 0.2, 0], (t[0], t[1] + 0.36, t[2]), 0.02, seg=16)
    m.lathe("steel_satin", [(0, 0.40), (0.034, 0.38), (0.034, 0.16), (0.026, 0.13)], t, seg=22, crease=40)
    m.lathe("steel_clean", [(0.026, 0.13), (0.022, 0.05), (0.008, 0.012), (0, 0.012)], t, seg=20)
    m.lathe("lamp_cool", [(0, 0), (0.005, 0.012), (0.003, 0.02)], t, seg=10)
    for s, c in ((-1, "#33604F"), (1, "#8E221A")):
        o = np.array([0.03 * s, 0, 0.03 * s])
        m.tube("plastic", smooth_path([np.array([0.0, 1.0, 0.1]) + o, np.array([0, y + 0.1, 0.06]) + o, (e * 0.5 + [0, y * 0.5 + 0.15, 0]) + o, e + [0, 0.14, 0] + o, (e + h) / 2 + o - [0, 0.06, 0], h + [0, 0.05, 0] + o, h + [0.09, -0.4, 0.03 * s],
                                       t + [0.033, 0.33, 0.012 * s]], 6), 0.011, 8, color=c)


# ---------------------------------------------------------------- farm, garage, fort
@put
def tray(m, kind=0, seed=0):
    """Slatted picking tray 0.8 x 0.56, one layer of produce in it: 0 cabbages, 1 tomatoes, 2 onions."""
    g = np.random.default_rng(seed)
    for z in (-0.18, 0, 0.18):
        m.box("timber_pale", (0.78, 0.01, 0.16), (0, 0.012, z), bevel=0.002)
    for s in (-1, 1):
        for y in (0.045, 0.115):
            m.box("timber_pale", (0.8, 0.058, 0.01), (0, y, s * 0.275), bevel=0.002)
            m.box("timber_pale", (0.01, 0.058, 0.54), (s * 0.395, y, 0), bevel=0.002)
        for t in (-1, 1):
            m.box("timber_pale", (0.025, 0.16, 0.025), (s * 0.376, 0.085, t * 0.257), bevel=0.002)
    if kind == 0:
        for i in range(4):
            for j in range(3):
                at = np.array([-0.28 + 0.187 * i + 0.01 * g.normal(), 0.09, -0.175 + 0.175 * j])
                m.sphere("leaf", 0.075, at, seg=14, rings=9, squash=0.9, color=(0.75, 0.95, 0.6))
                leaves(m, at - [0, 0.05, 0], 7, 0.13, 0.05, i * 7 + j, color=(0.55, 0.8, 0.45), up=(1.1, 1.8), droop=0.9, seg=4, r0=0.055)
    else:
        r = 0.043 if kind == 1 else 0.05
        c = _rgb("#B5382A" if kind == 1 else "#B98A4E")
        for i in range(int(0.7 / (2 * r))):
            for j in range(int(0.5 / (2 * r))):
                at = np.array([-0.35 + r + 2.02 * r * i, 0.02 + r + 0.012 * g.random(), -0.24 + r + 2.02 * r * j])
                k = 0.8 + 0.4 * g.random()
                m.sphere("skin_fruit", r, at, seg=14, rings=8, squash=0.88, color=c * k)
                if kind == 1:
                    m.cyl("leaf", 0.004, 0.012, at + [0, r * 0.84, 0], seg=6)
                    for a in range(5):
                        m.box("leaf", (0.022, 0.001, 0.006), at + ry(72 * a + 30 * k) @ np.array([0.011, r * 0.87, 0]), ry(72 * a + 30 * k) @ rz(-14), bevel=0)
                else:
                    m.lathe("skin_fruit", [(0.014, r * 0.8), (0.006, r * 0.95), (0.009, r * 1.25), (0, r * 1.2)], at, rz(20 * g.normal()), seg=8, color=c * 0.7)


@put
def ice_block(m, size=(1.5, 1.0, 1.0), seed=0):
    """Sawn ice: a block with chipped edges and saw marks down two faces."""
    g = np.random.default_rng(seed)
    S = np.asarray(size, float)
    m.box("paint_white", S, (0, S[1] / 2, 0), bevel=0.035, color="#A9C2D0")
    for k in range(12):
        x = -S[0] / 2 + S[0] * (k + 0.3 + 0.4 * g.random()) / 12
        for s in (-1, 1):
            m.box("paint_white", (0.012, S[1] * 0.9, 0.008), (x, S[1] / 2, s * (S[2] / 2 - 0.0005)), rz(3 * g.normal()), bevel=0, color="#C6D6DF")
    tri = []
    for _ in range(16):  # frost chips along the arrises
        o = np.array([S[0] * (g.random() - 0.5) * 0.95, S[1] * (g.random() > 0.3) * 0.985 + 0.004, g.choice([-1, 1]) * S[2] * 0.49])
        q = [o + 0.07 * (g.random(3) - 0.5) for _ in range(4)]
        tri += [(q[0], q[1], q[2]), (q[0], q[2], q[3]), (q[0], q[3], q[1]), (q[1], q[3], q[2])]
    facets(m, "paint_white", tri + [t[::-1] for t in tri], np.tile(np.asarray(_rgb("#D6E2E8")), (len(tri) * 2, 1)))


@put
def tyre(m, r=0.42, w=0.24, rim="#C4C0B4"):
    """Buggy wheel, axle along X, middle at the origin: blocks of tread, a dished rim with five holes, nuts."""
    q = rz(-90)
    h = w / 2
    m.lathe("rubber", [(r * 0.6, -h * 0.8), (r * 0.75, -h), (r * 0.92, -h * 0.95), (r * 0.965, -h * 0.75), (r * 0.965, h * 0.75), (r * 0.92, h * 0.95), (r * 0.75, h), (r * 0.6, h * 0.8)], (0, 0, 0), q, seg=36, crease=40)
    n = 26
    for k in range(n):
        for s in (-1, 1):
            a = rx(360 * (k + 0.25 * s) / n)
            m.box("rubber", (h * 0.86, 0.03, r * 0.13), a @ np.array([s * h * 0.47, r * 0.975, 0]), a @ ry(s * 18), bevel=0.004, color=1.3)
    for s in (-1, 1):
        m.lathe("plastic", ([(r * 0.62, h * 0.82), (r * 0.6, h * 0.86), (r * 0.56, h * 0.8), (r * 0.52, h * 0.3), (r * 0.28, h * 0.42), (r * 0.24, h * 0.55), (0, h * 0.55)]), (0, 0, 0), rz(-90 * s), seg=36, color=rim, crease=40)
        for k in range(5):
            a = rx(72 * k)
            m.cyl("black", r * 0.055, 0.003, a @ np.array([s * h * 0.365, r * 0.41, 0]), rz(-90 * s), seg=16)
            m.cyl("steel_satin", r * 0.03, 0.012, a @ rx(36) @ np.array([s * h * 0.55, r * 0.15, 0]), rz(-90 * s), seg=6)
        m.cyl("steel_dark", r * 0.085, 0.03, (s * h * 0.55, 0, 0), rz(-90 * s), seg=20)


@put
def buggy(m, color="#B5602F"):
    """Two-seat buggy in for repair, 3.3 m long, nose to -Z: tube frame and cage, engine open at the back, one wheel off and the hub on a stand."""
    T = lambda *p, r=0.022, c=color: m.tube("plastic", smooth_path([np.array(v, float) for v in p], 4), r, 12, color=c)
    for s in (-1, 1):
        T((s * 0.32, 0.42, -1.55), (s * 0.42, 0.36, -1.0), (s * 0.55, 0.34, -0.4), (s * 0.55, 0.34, 0.7), (s * 0.4, 0.42, 1.45))
        T((s * 0.32, 0.66, -1.5), (s * 0.5, 0.78, -0.65), (s * 0.6, 0.80, 0.0), (s * 0.55, 0.72, 0.75), (s * 0.4, 0.68, 1.45))
        T((s * 0.55, 0.36, -0.5), (s * 0.56, 0.8, -0.55), (s * 0.5, 1.45, -0.05), (s * 0.48, 1.55, 0.15), (s * 0.5, 1.5, 0.6), (s * 0.55, 0.74, 0.78), (s * 0.55, 0.36, 0.72), r=0.025)
        T((s * 0.5, 1.48, 0.6), (s * 0.42, 0.7, 1.42), r=0.02)
        for z, y in ((-1.52, 0.54), (1.45, 0.55)):
            m.rod("plastic", (s * 0.32 if z < 0 else s * 0.4, 0.42, z), (s * 0.32 if z < 0 else s * 0.4, 0.67, z), 0.018, seg=10, color=color)
        m.rod("plastic", (s * 0.55, 0.36, 0.1), (s * 0.59, 0.79, 0.1), 0.018, seg=10, color=color)
        m.box("steel_dark", (0.03, 0.34, 0.95), (s * 0.565, 0.58, -0.02), bevel=0.004)  # side panel
        for z in (-1.15, 1.12):  # wishbones, a spring, a hub
            hub = np.array([s * 0.78, 0.42, z])
            for d in (-0.2, 0.2):
                m.rod("steel_dark", (s * 0.42, 0.40, z + d), hub + [0, -0.05, 0], 0.016, seg=10)
                m.rod("steel_dark", (s * 0.42, 0.60, z + d), hub + [0, 0.08, 0], 0.014, seg=10)
            a = np.linspace(0, 2 * math.pi * 7, 64)
            p0, p1 = np.array([s * 0.68, 0.44, z]), np.array([s * 0.48, 0.80, z])
            f = (p1 - p0) / np.linalg.norm(p1 - p0)
            u, v = np.array([0, 0, 1.0]), np.cross(f, [0, 0, 1.0])
            m.tube("plastic", p0 + np.outer(0.1 + 0.75 * a / a[-1], p1 - p0) + 0.04 * (np.outer(np.cos(a), u) + np.outer(np.sin(a), v)), 0.007, 6, color="#B8923A")
            m.rod("steel_clean", p0, p1, 0.014, seg=12, caps=True)
            m.rod("steel_satin", hub - [s * 0.04, 0, 0], hub + [s * 0.08, 0, 0], 0.075, seg=24, caps=True)
            if (s, z) != (1, -1.15):
                tyre(m, hub + [s * 0.17, 0, 0])
        # seat
        m.box("leather", (0.42, 0.1, 0.46), (s * 0.25, 0.46, 0.05), rx(6), bevel=0.035, color="#4A3A30")
        m.box("leather", (0.42, 0.62, 0.09), (s * 0.25, 0.78, 0.33), rx(14), bevel=0.035, color="#4A3A30")
        m.box("steel_dark", (0.36, 0.04, 0.42), (s * 0.25, 0.39, 0.05), bevel=0.005)
        m.lathe("steel_dark", [(0, -0.09), (0.05, -0.07), (0.075, 0), (0.07, 0.005)], (s * 0.26, 0.74, -1.5), rx(-90), seg=24)
        m.lathe("lamp_warm", [(0.07, 0.0), (0, 0.012)], (s * 0.26, 0.74, -1.5), rx(-90), seg=24, color=0.12)
        m.rod("steel_dark", (s * 0.26, 0.62, -1.46), (s * 0.26, 0.70, -1.46), 0.012, seg=8)
    m.rod("plastic", (-0.32, 0.67, -1.52), (0.32, 0.67, -1.52), 0.02, seg=12, color=color)
    m.rod("plastic", (-0.32, 0.42, -1.55), (0.32, 0.42, -1.55), 0.02, seg=12, color=color)
    for y, z, w in ((1.53, 0.08, 0.98), (1.5, 0.6, 1.0), (0.82, -0.55, 1.1), (0.67, 1.45, 0.8), (0.42, 1.45, 0.8)):
        m.rod("plastic", (-w / 2, y, z), (w / 2, y, z), 0.02, seg=12, color=color)
    m.box("grating", (1.06, 0.015, 1.1), (0, 0.345, 0.12), bevel=0)
    m.prism("plastic", [(-0.62, 0.80), (0.38, 0.70), (0.42, 0.66), (-0.62, 0.74)], 0.72, (-0.36, 0, -1.06), UPX, color=color)  # bonnet
    m.box("steel_dark", (0.95, 0.16, 0.05), (0, 0.88, -0.48), rx(-20), bevel=0.012)
    for x in (-0.3, -0.16):
        m.lathe("steel_clean", [(0.05, 0), (0.05, 0.008), (0.044, 0.01)], (x, 0.885, -0.452), rx(70), seg=24)
        m.lathe("window_warm", [(0.044, 0.007), (0, 0.007)], (x, 0.885, -0.452), rx(70), seg=24, color=0.25)
    w = np.array([-0.25, 0.92, -0.26])
    a = np.linspace(0, math.tau, 37)
    m.tube("rubber", w + (rx(62) @ np.column_stack([0.165 * np.cos(a), 0 * a, 0.165 * np.sin(a)]).T).T, 0.014, 10, caps=False)
    for k in range(3):
        m.beam("steel_satin", w, w + rx(62) @ ry(120 * k + 90) @ np.array([0.16, 0, 0]), 0.026, 0.006)
    m.rod("steel_dark", w, (-0.25, 0.72, -0.62), 0.016, seg=12)
    # engine: block, finned heads, a belt, exhaust
    m.box("steel_dark", (0.42, 0.34, 0.5), (0, 0.55, 1.05), bevel=0.02)
    for s in (-1, 1):
        for k in range(7):
            m.box("steel_satin", (0.014, 0.2, 0.42), (s * (0.225 + 0.022 * k), 0.6, 1.05), bevel=0)
        m.box("steel_satin", (0.03, 0.14, 0.36), (s * 0.385, 0.6, 1.05), bevel=0.01)
        m.tube("rust", smooth_path([(s * 0.3, 0.5, 1.2), (s * 0.3, 0.38, 1.35), (s * 0.12, 0.36, 1.5)], 5), 0.025, 12)
    m.rod("rust", (-0.26, 0.36, 1.52), (0.26, 0.36, 1.52), 0.06, seg=22, caps=True)
    m.cyl("plastic", 0.13, 0.09, (0, 0.72, 1.05), seg=30, color="#8E221A")
    m.rod("steel_dark", (0, 0.55, 1.30), (0, 0.55, 1.35), 0.11, seg=28, caps=True)
    # axle stand under the bare hub, the wheel leaning by it
    m.prism("yellow", [(-0.13, 0), (0.13, 0), (0.04, 0.3), (-0.04, 0.3)], 0.03, (0.5, 0, -1.15), UPX)
    m.box("yellow", (0.24, 0.02, 0.28), (0.515, 0.01, -1.15), bevel=0.004)
    m.rod("steel_satin", (0.515, 0.28, -1.15), (0.515, 0.36, -1.15), 0.02, seg=12, caps=True)
    m.box("steel_dark", (0.1, 0.03, 0.1), (0.5, 0.365, -1.15), bevel=0.005)


@put
def searchlight(m, dip=8.0):
    """Drum searchlight 1.3 m across on a yoke and turntable, beam to +Z. Stands on y=0."""
    m.cyl("steel_dark", 0.42, 0.06, seg=36)
    m.cyl("steel_satin", 0.3, 0.12, (0, 0.06, 0), seg=36)
    for s in (-1, 1):
        m.beam("plastic", (s * 0.12, 0.2, 0), (s * 0.74, 0.34, 0), 0.14, 0.08, bevel=0.012, color="#4C5A66")
        m.beam("plastic", (s * 0.74, 0.30, 0), (s * 0.74, 1.12, 0), 0.06, 0.16, bevel=0.012, color="#4C5A66")
        m.rod("steel_satin", (s * 0.6, 1.05, 0), (s * 0.82, 1.05, 0), 0.07, seg=24, caps=True)
    m.box("plastic", (0.4, 0.12, 0.2), (0, 0.22, 0), bevel=0.012, color="#4C5A66")
    q = rx(dip) @ rx(90)
    c = np.array([0, 1.05, 0])
    m.lathe("plastic", [(0, -0.5), (0.3, -0.48), (0.5, -0.36), (0.6, -0.2), (0.62, 0.3), (0.65, 0.32), (0.65, 0.37), (0.61, 0.37), (0.6, 0.3)], c, q, seg=48, color="#33373A", crease=30)
    m.lathe("steel_clean", [(0.6, 0.30), (0.5, 0.12), (0.3, -0.02), (0, -0.07)], c, q, seg=40, crease=60)
    m.lathe("lamp_cool", [(0.13, 0.0), (0.13, 0.07), (0.05, 0.12), (0, 0.12)], c, q, seg=24, color=0.9)
    for k in range(5):
        x = -0.4 + 0.2 * k
        m.box("steel_dark", (2 * math.sqrt(0.36 - x * x), 0.012, 0.03), c + q @ np.array([0, 0.345, x]), q @ rx(90), bevel=0)
    for k in range(8):
        a = math.tau * k / 8
        m.box("steel_dark", (0.04, 0.3, 0.02), c + q @ np.array([0.615 * math.cos(a), -0.02, 0.615 * math.sin(a)]), q @ ry(90 - math.degrees(a)), bevel=0)
    handle(m, c + q @ np.array([0, -0.48, 0]), 0.3, q @ rx(90), out=0.07, r=0.012)
    m.tube("rubber", smooth_path([c + [0.3, -0.35, -0.38], (0.4, 0.35, -0.42), (0.3, 0.1, -0.3), (0.2, 0.1, -0.15)], 6), 0.018, 10)
