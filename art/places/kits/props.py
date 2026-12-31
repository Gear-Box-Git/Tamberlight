"""Small real things to set down on benches, shelves and counters. Each function adds to a Mesh.
`at` is where the thing stands (its lowest point), `yaw` turns it, and its front is +Z before that."""
import math

import numpy as np

from ..kit.mesh import I3, Mesh, _rgb, rx, ry, rz, smooth_path
from ..kit.screens import page

INK = "#26282A"


def put(fn):
    """The function draws at the origin; callers say where: thing(m, at, yaw, ...)."""
    def placed(m, at=(0, 0, 0), yaw=0.0, *a, scale=1.0, tilt=I3, **k):
        q = Mesh()
        fn(q, *a, **k)
        return m.merge(q, at, ry(yaw) @ tilt, scale)
    placed.__doc__ = fn.__doc__
    return placed


def print_round(m, s, size, r, y, color=INK, mat="plastic"):
    """Lettering wrapped round a jar or a drum of radius r, its middle to +Z, baseline at y."""
    q = Mesh().text(mat, s, size, depth=0.0, color=color)
    for name, ps in q.parts.items():
        for p, n, uv, c, i in ps:
            # long flat strokes would cut the corner, so let the letters stand a hair proud
            m.add(name, np.column_stack([r * np.sin(p[:, 0] / r), p[:, 1] + y, r * np.cos(p[:, 0] / r)]),
                  np.column_stack([np.sin(p[:, 0] / r), 0 * p[:, 0], np.cos(p[:, 0] / r)]), uv, i, c)


# ---------------------------------------------------------------- soft things
def _skin(m, mat, grid, color, uv):
    """A closed smooth surface from a grid of points that wraps round in its first direction."""
    g = np.asarray(grid, float)
    du = np.roll(g, -1, 0) - np.roll(g, 1, 0)
    dv = np.gradient(g, axis=1)
    n = np.cross(du, dv)
    ln = np.linalg.norm(n, axis=2, keepdims=True)
    n = np.where(ln > 1e-9, n / np.maximum(ln, 1e-9), 0)
    mid = g.mean((0, 1))
    if (n * (g - mid)).sum() < 0:
        n = -n
    a, b = g.shape[:2]
    g, n = np.concatenate([g, g[:1]]), np.concatenate([n, n[:1]])
    U = np.stack(np.meshgrid(np.linspace(0, uv[0], a + 1), np.linspace(0, uv[1], b), indexing="ij"), 2)
    i, j = np.meshgrid(np.arange(a), np.arange(b - 1), indexing="ij")
    k = (i * b + j).ravel()
    m.add(mat, g, n, U, np.vstack([np.column_stack([k, k + 1, k + b + 1]), np.column_stack([k, k + b + 1, k + b])]), color)


def _ring(a, b, r, n):
    """`n` points round a rounded rectangle of half sizes a, b."""
    r = min(r, a - 1e-4, b - 1e-4)
    p = []
    for cx, cz, s in ((a - r, b - r, 0), (-a + r, b - r, 90), (-a + r, -b + r, 180), (a - r, -b + r, 270)):
        for t in np.linspace(0, 90, 5):
            p.append((cx + r * math.cos(math.radians(s + t)), cz + r * math.sin(math.radians(s + t))))
    p = np.array(p + p[:1])
    run = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))])
    s = np.linspace(0, run[-1], n, endpoint=False)
    return np.column_stack([np.interp(s, run, p[:, 0]), np.interp(s, run, p[:, 1])])


@put
def cushion(m, size, mat="cloth", color=1.0, crown=0.035, sag=0.015, piping=True, seed=0, pipe_color=None):
    """Box cushion, size (x, height, z): soft sides, a crown that dips where people sit, and piped seams."""
    a, h, b = size[0] / 2, size[1], size[2] / 2
    g = np.random.default_rng(seed)
    q = g.random(4) * 6.28
    n = 56
    inner = min(a, b) * 0.96
    prof = [(inner, 0.004), (0.03, 0.0), (0.008, 0.008), (0.0, 0.02), (-0.009, h * 0.5), (0.0, h - 0.02), (0.008, h - 0.008)]
    prof += [(d, None) for d in np.concatenate([[0.022, 0.045, 0.08], np.linspace(0.13, inner, 6)])]
    grid = np.zeros((n, len(prof), 3))
    for j, (d, y) in enumerate(prof):
        r = _ring(a - d, b - d, max(0.05 - d * 0.3, 0.012), n)
        if y is None:
            t = 1 - (1 - min(d / (min(a, b)), 1)) ** 3
            y = h - 0.004 + crown * t - sag * np.clip(1 - (r[:, 0] / (a * 0.8)) ** 2, 0, 1) * np.clip(1 - (r[:, 1] / (b * 0.8)) ** 2, 0, 1)
            y = y + 0.0035 * np.sin(r[:, 0] * 21 + q[0] + 2 * np.sin(r[:, 1] * 9 + q[1])) * t
        elif abs(d + 0.009) < 1e-6:  # the sides pucker a little
            y = y + 0 * r[:, 0]
            r = r * (1 + 0.004 * np.sin(np.arange(n)[:, None] * 0.9 + q[2]))
        grid[:, j] = np.column_stack([r[:, 0], np.broadcast_to(y, n), r[:, 1]])
    _skin(m, mat, grid, color, (2 * (a + b) * 2, h + 2 * min(a, b)))
    if piping:
        c = _rgb(color) * 0.62 if pipe_color is None else pipe_color
        for y in (0.018, h - 0.012):
            r = _ring(a + 0.001, b + 0.001, 0.05, n)
            r = np.vstack([r, r[:1]])
            m.tube(mat, np.column_stack([r[:, 0], np.full(len(r), y), r[:, 1]]), 0.0055, 6, color=c, caps=False)


@put
def pillow(m, size, mat="cloth", color=1.0, seed=0, dent=0.0):
    """Stuffed pillow lying flat, size (x, thickness, z): full in the middle, corners pinched, a seam round the edge."""
    a, h, b = size[0] / 2, size[1] / 2, size[2] / 2
    q = np.random.default_rng(seed).random(4) * 6.28
    k = 16

    def edge(u, v):
        return a * u * (1 - 0.07 * (1 - v * v)), b * v * (1 - 0.07 * (1 - u * u))
    for s in (1, -1):
        def face(p, r, s=s):
            u, v = 2 * p - 1, 2 * r - 1
            u, v = math.sin(u * math.pi / 2), math.sin(v * math.pi / 2)  # more points near the edge
            x, z = edge(u, v)
            f = max((1 - u ** 2) * (1 - v ** 2), 0) ** 0.42
            crease = 0.05 * math.sin(7 * u + 3 * v + q[0]) * (abs(u) + abs(v)) * f + 0.04 * math.sin(11 * v - 5 * u + q[1]) * f
            f = f + crease - (dent * math.exp(-6 * (u * u + v * v)) if s > 0 else 0)
            return (x, h * (1 + s * f), z)
        m.sheet(mat, face, k, k, color=color, both=False)
    t = np.linspace(-1, 1, 14)
    path = [edge(u, -1) for u in t] + [edge(1, v) for v in t[1:]] + [edge(u, 1) for u in t[::-1][1:]] + [edge(-1, v) for v in t[::-1][1:]]
    m.tube(mat, np.array([(x, h, z) for x, z in path]), 0.005, 5, color=_rgb(color) * 0.7 if not isinstance(color, float) else color * 0.7, caps=False)


# ---------------------------------------------------------------- kitchen
@put
def mug(m, color="#C9C2B4"):
    m.lathe("enamel", [(0, 0), (0.033, 0), (0.036, 0.004), (0.036, 0.008), (0.040, 0.014), (0.041, 0.09), (0.0425, 0.095), (0.041, 0.097),
                       (0.037, 0.093), (0.036, 0.014), (0.030, 0.008), (0, 0.008)], seg=22, color=color, crease=50)
    m.lathe("plastic", [(0.0365, 0.074), (0, 0.074)], seg=18, color="#3A2114")  # tea
    a = np.linspace(-1.5, 1.5, 11)
    m.tube("enamel", np.column_stack([0.038 + 0.028 * np.cos(a), 0.052 + 0.028 * np.sin(a), 0 * a]), 0.0055, 7, color=color)


@put
def jar(m, label, fill="#C9A36A", glass=True, h=0.17, r=0.052, glaze="#A9794E"):
    """Storage jar with a cork lid and a paper label: clear glass showing what's in it, or glazed clay."""
    if glass:
        m.lathe("plastic", [(0, 0.002), (r - 0.006, 0.002), (r - 0.0035, 0.008), (r - 0.0035, h * 0.72), (r * 0.5, h * 0.76), (0, h * 0.74)], seg=22, color=fill, crease=50)
        m.lathe("glass_clear", [(0, 0), (r - 0.004, 0), (r, 0.006), (r, h * 0.86), (r - 0.007, h * 0.95), (r - 0.007, h)], seg=24, crease=50)
    else:
        m.lathe("enamel", [(0, 0), (r - 0.004, 0), (r, 0.008), (r, h * 0.84), (r - 0.007, h * 0.95), (r - 0.007, h)], seg=24, color=glaze, crease=50)
        m.lathe("enamel", [(r + 0.0006, h * 0.1), (r + 0.0006, h * 0.02 + 0.006)][::-1], seg=24, color="#6E4B33")
    m.lathe("plastic", [(0, h - 0.012), (r - 0.011, h - 0.012), (r - 0.009, h), (r + 0.001, h + 0.002), (r + 0.002, h + 0.018), (r - 0.004, h + 0.022), (0, h + 0.022)],
            seg=22, color="#B58A5C", crease=50)
    m.lathe("plastic", [(0, h + 0.022), (0.011, h + 0.022), (0.013, h + 0.034), (0.007, h + 0.041), (0, h + 0.042)], seg=14, color="#8E6840", crease=60)
    w = 0.95  # the label wraps round the front
    m.sheet("paper", lambda u, v: ((r + 0.0012) * math.sin((u - 0.5) * 2 * w), h * (0.30 + 0.36 * v), (r + 0.0012) * math.cos((u - 0.5) * 2 * w)),
            10, 1, color="#E9E0C9", both=False)
    size = min(0.024, 1.5 * r / max(len(label), 1) / 0.45)
    print_round(m, label, size, r + 0.0018, h * 0.48 - size / 2)


@put
def kettle(m, color="#8E2F22"):
    """Enamelled hob kettle: domed body, lid with a knob, a curved spout to +X and an arched handle over the top."""
    m.lathe("enamel", [(0, 0), (0.088, 0), (0.098, 0.008), (0.104, 0.03), (0.102, 0.06), (0.090, 0.092), (0.066, 0.115), (0.052, 0.121)], seg=32, color=color, crease=60)
    m.lathe("steel_clean", [(0.099, 0.0065), (0.1035, 0.010), (0.1035, 0.015), (0.101, 0.017)], seg=32)
    m.lathe("enamel", [(0.056, 0.119), (0.057, 0.123), (0.045, 0.131), (0.02, 0.138), (0, 0.139)], seg=28, color=color, crease=60)
    m.lathe("steel_clean", [(0.056, 0.1175), (0.0585, 0.1185), (0.0585, 0.1225), (0.056, 0.1235)], seg=28)
    m.lathe("plastic", [(0.006, 0.137), (0.006, 0.146), (0.013, 0.150), (0.015, 0.158), (0.010, 0.166), (0, 0.168)], seg=16, color=INK, crease=60)
    c = np.array([(0.078, 0.052), (0.105, 0.060), (0.126, 0.082), (0.138, 0.110), (0.152, 0.128)])  # spout, thinning to the tip
    c = smooth_path(np.column_stack([c, 0 * c[:, 0]]), 5)
    r = np.linspace(0.022, 0.010, len(c))
    t = np.gradient(c, axis=0)
    t /= np.linalg.norm(t, axis=1, keepdims=True)
    side, th = np.array([0, 0, 1.0]), np.linspace(0, 2 * np.pi, 15)
    P = np.array([[c[i] + r[i] * (math.cos(a) * np.cross(side, t[i]) + math.sin(a) * side) for a in th] for i in range(len(c))])
    m.sheet("enamel", lambda u, v: P[int(round(u * (len(c) - 1))), int(round(v * 14))], len(c) - 1, 14, color=color)
    m.rod("black", c[-1] - t[-1] * 0.004, c[-1] - t[-1] * 0.0035, r[-1] - 0.001, seg=12, caps=True)
    for s in (-1, 1):  # ears on the shoulders, and the hoop that swings in them
        m.box("steel_clean", (0.016, 0.026, 0.012), (s * 0.077, 0.112, 0), rz(-s * 38), bevel=0.003)
        m.rod("steel_clean", (s * 0.082, 0.118, -0.009), (s * 0.082, 0.118, 0.009), 0.005, caps=True)
    a = np.linspace(0.12, math.pi - 0.12, 19)
    hoop = np.column_stack([0.0825 * np.cos(a), 0.108 + 0.115 * np.sin(a), 0 * a])
    m.tube("steel_clean", hoop, 0.004, 7)
    m.tube("plastic", hoop[5:14], 0.0105, 10, color=INK)


@put
def hob(m, w=0.6, d=0.46):
    """Glass hob let into the worktop: four ringed plates of two sizes, a marked touch strip, one plate still warm."""
    m.box("steel_clean", (w + 0.012, 0.004, d + 0.012), (0, 0.002, 0), bevel=0.0015)
    m.box("enamel", (w, 0.006, d), (0, 0.004, 0), bevel=0.002, color="#0B0C0D")
    y = 0.0080
    ring = lambda r, x, z, c, t=0.0016: m.lathe("plastic", [(r - t, y), (r + t, y)][::-1], (x, 0, z), seg=40, color=c)
    for x, z, r in ((-0.155, -0.105, 0.09), (0.155, -0.105, 0.075), (-0.155, 0.095, 0.075), (0.155, 0.095, 0.09)):
        for k in (1.0, 0.62):
            ring(r * k, x, z, "#A9ACAE")
        for a in range(4):
            m.box("plastic", (0.02, 0.0004, 0.002), (x + r * 1.12 * math.cos(a * math.pi / 2), y, z + r * 1.12 * math.sin(a * math.pi / 2)), ry(-90 * a), bevel=0, color="#A9ACAE")
    flat = rx(-90)
    for i, s in enumerate("1234"):
        x = -0.135 + 0.09 * i
        ring(0.013, x, d / 2 - 0.032, "#A9ACAE", 0.0008)
        m.text("plastic", s, 0.011, (x, y, d / 2 - 0.0265), flat, 0.0003, color="#D6D8D8")
    m.box("lamp_red", (0.006, 0.0005, 0.006), (-0.235, y, d / 2 - 0.032), bevel=0, color=0.35)
    m.text("plastic", "ON", 0.009, (-0.21, y, d / 2 - 0.0275), flat, 0.0003, color="#D6D8D8")


@put
def sink(m, w=0.5, d=0.36, depth=0.19):
    """Pressed steel basin to drop in a worktop hole of w by d: rolled rim, rounded walls, a floor that falls to the drain."""
    n = 64
    prof = [(-0.022, 0.0), (-0.021, 0.004), (-0.004, 0.0045), (0.003, 0.0), (0.006, -0.03), (0.012, -depth + 0.045), (0.024, -depth + 0.016), (0.05, -depth + 0.004),
            (0.09, -depth), (min(w, d) / 2 - 0.045, -depth - 0.004)]
    grid = np.zeros((n, len(prof), 3))
    for j, (i, y) in enumerate(prof):
        r = _ring(w / 2 - i, d / 2 - i, max(0.055 - i * 0.2, 0.03), n)
        if j == len(prof) - 1:  # round, where the drain sits
            a = np.arctan2(r[:, 1], r[:, 0])
            r = np.column_stack([0.043 * np.cos(a), 0.043 * np.sin(a)])
        grid[:, j] = np.column_stack([r[:, 0], np.full(n, y), r[:, 1]])
    g = np.concatenate([grid, grid[:1]])
    du, dv = np.roll(grid, -1, 0) - np.roll(grid, 1, 0), np.gradient(grid, axis=1)
    nn = np.cross(du, dv)
    nn /= np.maximum(np.linalg.norm(nn, axis=2, keepdims=True), 1e-9)
    nn = nn * np.where(nn[:, 5:9, 1].mean() < 0, -1, 1)
    nn = np.concatenate([nn, nn[:1]])
    b = len(prof)
    i, j = np.meshgrid(np.arange(n), np.arange(b - 1), indexing="ij")
    k = (i * b + j).ravel()
    c = np.repeat(np.clip(1 + g[..., 1] / depth * 0.45, 0.5, 1)[..., None], 3, 2).reshape(-1, 3)
    m.add("steel_satin", g, nn, np.zeros((len(g) * b, 2)), np.vstack([np.column_stack([k, k + 1, k + b + 1]), np.column_stack([k, k + b + 1, k + b])]), c)
    y = -depth - 0.004
    m.lathe("steel_clean", [(0.046, y), (0.043, y + 0.003), (0.034, y + 0.001), (0.030, y - 0.006)][::-1], seg=28, crease=60)
    m.lathe("black", [(0.031, y - 0.008), (0, y - 0.008)], seg=20)
    for a in range(6):  # drain slots
        p = np.array([0.018 * math.cos(a * math.pi / 3), y - 0.004, 0.018 * math.sin(a * math.pi / 3)])
        m.box("steel_clean", (0.024, 0.0025, 0.004), p, ry(-60 * a), bevel=0)
    m.cyl("steel_clean", 0.007, 0.006, (0, y - 0.006, 0), seg=12)


@put
def tap(m):
    """Mixer tap: round base on the worktop, swan neck reaching +Z, lever on the right."""
    m.lathe("steel_clean", [(0.03, 0), (0.03, 0.006), (0.024, 0.010), (0.021, 0.014), (0.021, 0.075), (0.017, 0.082), (0.0, 0.083)], seg=24, crease=50)
    a = np.linspace(0, math.pi, 15)
    neck = [(0, 0.07, 0), (0, 0.17, 0)] + [(0, 0.20 + 0.08 * math.sin(t), 0.08 - 0.08 * math.cos(t)) for t in a] + [(0, 0.165, 0.16)]
    m.tube("steel_clean", neck, 0.0115, 12)
    m.cyl("steel_clean", 0.014, 0.022, (0, 0.145, 0.16), seg=16, bevel=0.002)
    m.cyl("black", 0.010, 0.001, (0, 0.1443, 0.16), seg=14)
    m.rod("steel_clean", (0.018, 0.05, 0), (0.044, 0.05, 0), 0.013, seg=16, caps=True)
    m.beam("steel_clean", (0.036, 0.052, 0), (0.052, 0.13, 0.012), 0.012, 0.007, bevel=0.002)
    m.box("plastic", (0.006, 0.006, 0.001), (0.0, 0.055, 0.0212), bevel=0, color="#2C5A9A")
    m.box("plastic", (0.006, 0.006, 0.001), (0.0, 0.043, 0.0212), bevel=0, color="#A03024")


@put
def plant(m, s=1.0, seed=3, leaves=22):
    """A spider plant in a glazed pot with a saucer: long arching leaves with a pale stripe and rounded edges."""
    g = np.random.default_rng(seed)
    m.lathe("enamel", [(0, 0), (0.095, 0), (0.108, 0.012), (0.104, 0.014), (0.09, 0.008), (0, 0.008)], seg=30, color="#7A6A58", crease=50)
    m.lathe("enamel", [(0, 0.008), (0.068, 0.008), (0.074, 0.016), (0.094, 0.115), (0.101, 0.118), (0.103, 0.14), (0.099, 0.144), (0.093, 0.141), (0.089, 0.122)],
            seg=32, color="#A65E3C", crease=50)
    m.lathe("clay", [(0.0905, 0.124), (0.05, 0.131), (0, 0.133)], seg=20, color="#5A4536", crease=80)
    for i in range(leaves):
        a = 6.283 * i / leaves * 2.6 + 0.5 * g.random()
        l, up = 0.20 + 0.15 * g.random(), 1.15 + 0.75 * g.random() - 0.4 * (i / leaves)
        d, side = np.array([math.cos(a), 0, math.sin(a)]), np.array([-math.sin(a), 0, math.cos(a)])
        w, tw, green = 0.017 + 0.007 * g.random(), 0.5 * (g.random() - 0.5), 0.75 + 0.4 * g.random()

        def leaf(u, v, d=d, side=side, l=l, up=up, w=w, tw=tw):
            c = v * 2 - 1
            wide = w * (math.sin(math.pi * min(0.16 + 0.42 * u, 1)) * (1 - u ** 5) ** 0.8 + 0.0004)
            y = up * u - 1.45 * u * u
            return np.array([0, 0.128, 0]) + d * (0.012 + l * u * (1 - 0.12 * u)) + np.array([0, l * y + 0.35 * wide * abs(c), 0]) + side * (c * wide + tw * l * u * u * 0.4)
        stripe = lambda u, v, k=green: np.array([1.35, 1.25, 1.15]) * k if abs(v - 0.5) < 0.13 else np.array([0.72, 0.9, 0.62]) * k
        m.sheet("leaf", leaf, 12, 4, color=stripe, both=False)
    if s != 1.0:
        for mat, ps in m.parts.items():
            m.parts[mat] = [(p * s, n, uv, c, i) for p, n, uv, c, i in ps]


@put
def bowl_of_fruit(m):
    m.lathe("enamel", [(0, 0), (0.05, 0), (0.055, 0.008), (0.115, 0.04), (0.14, 0.07), (0.143, 0.073), (0.137, 0.072), (0.108, 0.046), (0.05, 0.014), (0, 0.012)],
            seg=32, color="#CFC8BA", crease=60)
    for x, y, z, r, c in ((-0.045, 0.053, 0.02, 0.038, "#C7771F"), (0.045, 0.055, 0.03, 0.039, "#9A2F1C"), (0.0, 0.052, -0.05, 0.037, "#A9A03A"), (0.002, 0.098, 0.0, 0.037, "#9A2F1C")):
        m.lathe("enamel", [(0, -r * 0.82), (r * 0.5, -r * 0.86), (r * 0.9, -r * 0.4), (r, 0.05 * r), (r * 0.86, r * 0.6), (r * 0.45, r * 0.88), (0.12 * r, r * 0.78), (0, r * 0.7)],
                (x, y, z), rz(14), seg=18, color=c, crease=80)
        m.rod("plastic", (x, y + r * 0.68, z), (x + 0.004, y + r * 1.08, z), 0.0018, seg=5, color="#4A3220")


@put
def plate(m, color="#CFC8BA", r=0.12):
    m.lathe("enamel", [(0, 0), (r * 0.6, 0), (r * 0.66, 0.006), (r, 0.018), (r, 0.021), (r * 0.64, 0.010), (0, 0.008)], seg=30, color=color, crease=60)


# ---------------------------------------------------------------- workshop
@put
def laptop(m, screen="notes", color="#5C6266"):
    """Rugged service laptop, 0.36 wide, open at a working angle, with keys and a readable page."""
    m.box("plastic", (0.36, 0.022, 0.25), (0, 0.013, 0), bevel=0.006, color=color)
    for x in (-0.15, 0.15):
        for z in (-0.1, 0.1):
            m.cyl("rubber", 0.01, 0.003, (x, 0, z), seg=10)
    m.box("plastic", (0.31, 0.001, 0.115), (0, 0.0242, -0.035), bevel=0, color="#1B1D1F")
    for r in range(5):
        n = 13 if r < 4 else 7
        for i in range(n):
            w = 0.0195 if r < 4 else (0.1 if i == 3 else 0.0255)
            x = -0.144 + 0.024 * i if r < 4 else (-0.142 + 0.03 * i if i < 3 else (0.0 if i == 3 else 0.082 + 0.03 * (i - 4)))
            m.box("plastic", (w, 0.004, 0.0165), (x, 0.0262, -0.079 + 0.0215 * r), bevel=0.0012, color="#3A3E41" if i or r else "#B5602F")
    m.box("plastic", (0.085, 0.001, 0.048), (0, 0.0242, 0.075), bevel=0, color="#33373A")
    lid = rx(-18)
    hinge = np.array([0, 0.024, -0.122])
    at = lambda x, y, z: hinge + lid @ np.array([x, y, z])
    m.box("plastic", (0.36, 0.25, 0.014), at(0, 0.128, -0.007), lid, bevel=0.005, color=color)
    m.box("plastic", (0.335, 0.222, 0.002), at(0, 0.128, 0.0005), lid, bevel=0, color="#15171A")
    page(m, screen, (0.31, 0.196), at(0, 0.128, 0.0022), lid)
    for x in (-0.12, 0.12):
        m.rod("steel_satin", (x - 0.022, 0.026, -0.122), (x + 0.022, 0.026, -0.122), 0.007, seg=10, caps=True)


def _hex(r, turn=0.0):
    a = np.radians(np.arange(6) * 60 + turn)
    return np.column_stack([r * np.cos(a), r * np.sin(a)])


@put
def spanner(m, l=0.22):
    """Combination spanner lying flat along X: open jaw one end, ring at the other."""
    w, r = l * 0.045, l * 0.085
    out = [(-l / 2 + r * 1.3, -w)] + [(l / 2 - r * 1.35, -w)]
    a = np.radians(np.linspace(-150, 150, 17))
    out += [(l / 2 - r + r * math.cos(t) * -1 * -1, r * math.sin(t)) for t in a]
    out += [(l / 2 - r * 1.35, w), (-l / 2 + r * 1.3, w)]
    a = np.radians(np.linspace(35, 160, 8))
    out += [(-l / 2 + r * math.cos(t), r * 1.05 * math.sin(t)) for t in a]
    out += [(-l / 2 - r * 0.8, r * 0.52), (-l / 2 - r * 0.05, r * 0.45), (-l / 2 + r * 0.25, 0), (-l / 2 - r * 0.05, -r * 0.45), (-l / 2 - r * 0.8, -r * 0.52)]
    out += [(-l / 2 + r * math.cos(t), -r * 1.05 * math.sin(t)) for t in a[::-1]]
    m.prism("steel_clean", out, l * 0.028, holes=[_hex(r * 0.58)[::-1] + (l / 2 - r, 0)])


@put
def screwdriver(m, color="#B5602F", l=0.24):
    q = rz(-90)
    m.lathe("plastic", [(0, 0), (0.012, 0.002), (0.0155, 0.012), (0.0155, 0.07), (0.011, 0.085), (0.0125, 0.095), (0.006, 0.102), (0, 0.102)], (-l / 2, 0.0155, 0), q, seg=8, color=color, crease=20)
    m.rod("steel_clean", (-l / 2 + 0.1, 0.0155, 0), (l / 2 - 0.012, 0.0155, 0), 0.0032)
    m.box("steel_clean", (0.016, 0.0016, 0.007), (l / 2 - 0.007, 0.0155, 0), bevel=0)


@put
def hammer(m):
    m.beam("timber_pale", (-0.15, 0.016, 0), (0.13, 0.016, 0), 0.022, 0.028, bevel=0.006)
    m.rod("steel_satin", (0.12, 0.018, -0.052), (0.12, 0.018, 0.03), 0.0155, seg=16, caps=True)
    m.rod("steel_satin", (0.12, 0.018, 0.03), (0.12, 0.018, 0.045), 0.018, seg=16, caps=True)
    m.beam("steel_satin", (0.12, 0.018, -0.05), (0.12, 0.018, -0.1), 0.026, 0.012, bevel=0.002)


@put
def vice(m):
    """Bench vice, 0.3 m, jaws opening to +Z, bolted down."""
    c = "#2F5A5C"
    m.cyl("plastic", 0.075, 0.03, seg=24, bevel=0.004, color=c)
    for a in range(4):
        m.cyl("steel_satin", 0.01, 0.008, (0.056 * math.cos(a * 1.57 + 0.78), 0.03, 0.056 * math.sin(a * 1.57 + 0.78)), seg=6)
    m.box("plastic", (0.09, 0.07, 0.16), (0, 0.064, -0.02), bevel=0.012, color=c)
    m.box("plastic", (0.13, 0.075, 0.05), (0, 0.127, -0.015), bevel=0.01, color=c)
    m.box("steel_satin", (0.13, 0.03, 0.012), (0, 0.15, 0.015), bevel=0.002)
    m.box("plastic", (0.05, 0.045, 0.22), (0, 0.083, 0.09), bevel=0.006, color=c)
    m.box("plastic", (0.13, 0.12, 0.045), (0, 0.104, 0.105), bevel=0.012, color=c)
    m.box("steel_satin", (0.13, 0.03, 0.012), (0, 0.15, 0.078), bevel=0.002)
    m.box("steel_satin", (0.075, 0.024, 0.052), (0.01, 0.156, 0.047), bevel=0.003)  # a part being worked on
    m.box("steel_satin", (0.12, 0.05, 0.05), (0, 0.187, -0.02), bevel=0.006)
    m.rod("steel_clean", (0, 0.083, 0.19), (0, 0.083, 0.235), 0.013, seg=16, caps=True)
    m.rod("steel_clean", (-0.09, 0.083 + 0.05, 0.222), (0.09, 0.083 - 0.05, 0.222), 0.0055)
    for s in (-1, 1):
        m.sphere("steel_clean", 0.0095, (-0.09 * s, 0.083 + 0.05 * s, 0.222), seg=10, rings=6)


@put
def toolbox(m, color="#9A3B2C"):
    """Steel toolbox, 0.46 wide, with its lid shut and a carrying handle."""
    m.box("plastic", (0.46, 0.153, 0.21), (0, 0.0765, 0), bevel=0.006, color=color)
    m.prism("plastic", [(-0.108, 0), (0.108, 0), (0.108, 0.02), (0.05, 0.06), (-0.05, 0.06), (-0.108, 0.02)], 0.464, (-0.232, 0.152, 0), np.array([[0, 1, 0], [0, 0, 1], [1, 0, 0]], float), color=color)
    m.box("plastic", (0.466, 0.004, 0.217), (0, 0.153, 0), bevel=0, color=INK)
    for x in (-0.14, 0.14):
        m.box("steel_clean", (0.035, 0.05, 0.006), (x, 0.147, 0.108), bevel=0.002)
        m.box("steel_clean", (0.045, 0.012, 0.012), (x, 0.170, 0.108), bevel=0.003)
        m.box("steel_satin", (0.02, 0.026, 0.016), (x * 0.72, 0.222, 0), bevel=0.003)
    m.tube("steel_satin", smooth_path([(-0.1, 0.228, 0), (-0.09, 0.252, 0), (0, 0.258, 0), (0.09, 0.252, 0), (0.1, 0.228, 0)], 5), 0.005, 7)
    m.rod("rubber", (-0.055, 0.2565, 0), (0.055, 0.2565, 0), 0.012, seg=12, caps=True)
    m.text("plastic", "BAY 07", 0.035, (0, 0.06, 0.1055), depth=0.0008, color="#D8D2C4")


@put
def bench_lamp(m):
    """Sprung work lamp on a heavy base, lit, head over +Z."""
    m.cyl("plastic", 0.085, 0.022, seg=28, bevel=0.006, color="#1F4A38")
    m.cyl("steel_satin", 0.016, 0.03, (0, 0.02, 0), seg=14)
    a, b, c = np.array([0, 0.045, 0]), np.array([0, 0.36, -0.13]), np.array([0, 0.56, 0.14])
    for x in (-0.014, 0.014):
        m.rod("steel_clean", a + (x, 0, 0), b + (x, 0, 0), 0.005)
        m.rod("steel_clean", b + (x, 0, 0), c + (x, 0, 0), 0.005)
    for q in (a, b, c):
        m.rod("steel_satin", q - (0.022, 0, 0), q + (0.022, 0, 0), 0.012, seg=12, caps=True)
    r = rx(-28)
    m.lathe("plastic", [(0.075, -0.115), (0.066, -0.06), (0.036, -0.012), (0.028, 0.03), (0.012, 0.042), (0, 0.042)], c - (0, 0.006, 0), r, seg=28, color="#1F4A38", crease=60)
    m.lathe("plastic", [(0.0, -0.03), (0.032, -0.022), (0.063, -0.062), (0.074, -0.1145)], c - (0, 0.006, 0), r, seg=28, color="#D8D2C4", crease=60)
    m.rod("steel_satin", c - (0, 0.006, 0) + r @ np.array([0, -0.045, 0]), c - (0, 0.006, 0) + r @ np.array([0, -0.01, 0]), 0.012, caps=True)
    m.sphere("lamp_warm", 0.03, c - (0, 0.006, 0) + r @ np.array([0, -0.066, 0]), seg=16, rings=8, color=0.5)


@put
def bins(m, cols=4, rows=2, seed=1):
    """Rack of open-fronted parts bins with labels and something in each."""
    g = np.random.default_rng(seed)
    w, h, d = 0.115, 0.095, 0.16
    W = cols * (w + 0.006) + 0.012
    m.box("steel_satin", (W, rows * (h + 0.012) + 0.03, 0.004), (0, (rows * (h + 0.012) + 0.03) / 2, -d / 2 - 0.004), bevel=0)
    for x in (-W / 2, W / 2):
        m.box("steel_satin", (0.004, rows * (h + 0.012) + 0.03, d * 0.9), (x, (rows * (h + 0.012) + 0.03) / 2, -d * 0.05), bevel=0)
    for r in range(rows):
        y = 0.006 + r * (h + 0.012)
        m.box("steel_satin", (W, 0.004, d * 0.9), (0, y - 0.004, -d * 0.05), bevel=0)
        for c in range(cols):
            x = (c - (cols - 1) / 2) * (w + 0.006)
            col = ("#2C5A7A", "#A33A26", "#B8923A", "#3E6B4C")[(c + r) % 4]
            wall = lambda s, p: m.box("plastic", s, p, bevel=0, color=col)
            wall((w, 0.003, d), (x, y, 0))
            wall((w, h, 0.003), (x, y + h / 2, -d / 2 + 0.002))
            for s in (-1, 1):
                m.prism("plastic", [(-d / 2, 0), (d / 2, 0), (d / 2, 0.045), (d / 2 - 0.05, h), (-d / 2, h)], 0.003, (x + s * w / 2 - (0.003 if s > 0 else 0), y, 0),
                        np.array([[0, 1, 0], [0, 0, 1], [1, 0, 0]], float), color=col)
            wall((w, 0.045, 0.003), (x, y + 0.0225, d / 2 - 0.0015))
            m.box("paper", (0.06, 0.02, 0.001), (x, y + 0.024, d / 2 + 0.0005), bevel=0, color="#E9E0C9")
            m.text("plastic", ("M4", "M6", "M8", "FUSE", "SEAL", "PIN", "CLIP", "NUT")[(c + r * cols) % 8], 0.012, (x, y + 0.018, d / 2 + 0.001), depth=0.0004, color=INK)
            heap = lambda u, v, x=x, y=y: (x + (u - 0.5) * (w - 0.006), y + 0.012 + 0.016 * math.sin(math.pi * u) * math.sin(math.pi * v) + 0.004 * math.sin(40 * u + 23 * v), (v - 0.5) * (d - 0.006))
            m.sheet("steel_satin", heap, 9, 9, color=0.35, both=False)
            for k in range(7):
                u, v = 0.18 + 0.64 * g.random(), 0.3 + 0.55 * g.random()
                p = np.array(heap(u, v)) - (0, 0.001, 0)
                if (c + r) % 2:
                    m.cyl("steel_clean", 0.009, 0.007, p, rx(60 * g.random()) @ rz(50 * g.random()), seg=6)
                else:
                    m.rod("steel_satin", p, np.array(p) + (0.03 * (g.random() - 0.5), 0.004, 0.03), 0.004, seg=6, caps=True)


@put
def tin(m, color="#B8923A", label="GREASE", r=0.05, h=0.12):
    m.lathe("enamel", [(0, 0), (r, 0), (r + 0.002, 0.002), (r, 0.004), (r, h - 0.004), (r + 0.002, h - 0.002), (r, h), (r - 0.006, h), (r - 0.007, h - 0.004), (0, h - 0.004)], seg=26, color=color)
    m.sheet("paper", lambda u, v: ((r + 0.0008) * math.sin((u - 0.5) * 2.2), h * (0.25 + 0.5 * v), (r + 0.0008) * math.cos((u - 0.5) * 2.2)), 12, 1, color="#E4DCC8", both=False)
    s = min(0.026, 1.7 * r / len(label) / 0.45)
    print_round(m, label, s, r + 0.0016, h * 0.5 - s / 2)


@put
def meter(m):
    """Hand-held test meter with a dial, a small screen and two leads."""
    m.box("plastic", (0.09, 0.035, 0.17), (0, 0.018, 0), bevel=0.008, color="#C99A2E")
    m.box("plastic", (0.076, 0.002, 0.15), (0, 0.0362, 0), bevel=0, color="#24272A")
    flat = rx(-90)
    m.box("screen_page", (0.062, 0.001, 0.034), (0, 0.0376, -0.045), bevel=0)
    m.text("screen_ink", "23.9", 0.018, (0, 0.0382, -0.037), flat, 0.0003)
    m.cyl("plastic", 0.021, 0.009, (0, 0.037, 0.02), seg=20, bevel=0.002, color="#4A4E52")
    m.box("paper", (0.003, 0.001, 0.016), (0, 0.0465, 0.012), bevel=0)
    for s, c in ((-1, "#8E221A"), (1, "#17181A")):
        path = smooth_path([(s * 0.02, 0.03, 0.08), (s * 0.03, 0.012, 0.11), (s * 0.09, 0.005, 0.13), (s * 0.13, 0.005, 0.05), (s * 0.1, 0.008, -0.03)], 6)
        m.tube("plastic", path, 0.0028, 6, color=c)
        m.rod("plastic", (s * 0.1, 0.008, -0.03), (s * 0.088, 0.008, -0.1), 0.005, caps=True, color=c)
        m.rod("steel_clean", (s * 0.088, 0.008, -0.1), (s * 0.084, 0.008, -0.125), 0.0015)


@put
def rag(m, color="#A5452E", seed=2):
    q = np.random.default_rng(seed).random(4) * 6
    m.sheet("cloth", lambda u, v: ((u - 0.5) * 0.26 * (1 - 0.15 * math.sin(3 * v)), 0.001 + 0.018 * (math.sin(9 * u + q[0]) * math.sin(7 * v + q[1])) ** 2 + 0.01 * (1 + math.sin(13 * u - 8 * v + q[2])),
                                   (v - 0.5) * 0.24 * (1 + 0.12 * math.sin(4 * u + q[3]))), 18, 18, color=color)


@put
def clipboard(m, title="CHECKS", lines=8):
    """A clipboard lying flat with a filled-in form."""
    m.box("plastic", (0.23, 0.005, 0.32), (0, 0.0025, 0), bevel=0.001, color="#7A5C43")
    m.box("paper", (0.205, 0.001, 0.28), (0, 0.0056, 0.012), bevel=0, color="#E6DFCE")
    flat = rx(-90)
    m.text("plastic", title, 0.016, (-0.09, 0.0062, -0.09), flat, 0.0003, align="l", color=INK)
    for i in range(lines):
        z = -0.06 + 0.023 * i
        m.box("plastic", (0.10 + 0.02 * ((i * 7) % 3), 0.0003, 0.003), (-0.03 + 0.01 * ((i * 7) % 3), 0.0063, z), bevel=0, color="#6A6C6E")
        m.box("plastic", (0.009, 0.0003, 0.009), (0.082, 0.0063, z), bevel=0, color="#2C5A7A" if i < 5 else "#B9B3A4")
    m.box("steel_clean", (0.1, 0.012, 0.03), (0, 0.010, -0.143), bevel=0.003)


@put
def carton(m, size, color="#A07A4E", label="", seed=0, code=True):
    """Cardboard box, size (x, y, z), shut with tape, with a printed label on the front. code: bar code under the words."""
    w, h, d = size
    m.box("paper", (w, h, d), (0, h / 2, 0), bevel=0.004, color=color)
    m.box("plastic", (w + 0.0014, 0.0008, 0.05), (0, h, 0), bevel=0, color="#C7AE84")
    for s in (-1, 1):
        m.box("plastic", (0.0008, 0.07, 0.05), (s * (w / 2 + 0.0004), h - 0.035, 0), bevel=0, color="#C7AE84")
    lw, lh = min(w * 0.5, 0.2), min(h * 0.45, 0.13)
    x = (-0.18 if seed % 2 else 0.18) * w
    m.box("paper", (lw, lh, 0.001), (x, h * 0.45, d / 2 + 0.0005), bevel=0, color="#ECE6D8")
    s = min(lh * 0.32, lw * 0.85 / max(len(label), 1) / 0.5)
    m.text("plastic", label, s, (x, h * 0.45 + lh * (0.1 if code else -0.14), d / 2 + 0.001), depth=0.0005, color=INK)
    for i in range(12 if code else 0):
        m.box("plastic", (lw * (0.02 + 0.02 * ((i * 5 + seed) % 3)), lh * 0.28, 0.0004), (x - lw * 0.4 + lw * 0.072 * i, h * 0.45 - lh * 0.25, d / 2 + 0.0012), bevel=0, color=INK)


@put
def tote(m, size, color="#2F5A5C", label="", lid=True):
    """Moulded storage tote, size (x, y, z): tapered, ribbed, with a clipped lid, handles and a label card."""
    w, h, d = size
    for y0, y1, k in ((0, h * 0.86, 0.94), (h * 0.86, h, 1.0)):
        m.box("plastic", (w * k, y1 - y0, d * k), (0, (y0 + y1) / 2, 0), bevel=0.012, color=color)
    n = max(2, int(w / 0.14))
    for i in range(n + 1):
        x = -w * 0.44 + w * 0.88 * i / n
        for s in (-1, 1):
            m.box("plastic", (0.014, h * 0.74, 0.012), (x, h * 0.44, s * d * 0.47), bevel=0.004, color=color)
    if lid:
        m.box("plastic", (w + 0.014, 0.022, d + 0.014), (0, h + 0.004, 0), bevel=0.007, color=_rgb(color) * 0.6)
        m.box("plastic", (w * 0.82, 0.008, d * 0.78), (0, h + 0.017, 0), bevel=0.003, color=_rgb(color) * 0.6)
    for s in (-1, 1):
        m.box("plastic", (0.02, 0.06, d * 0.3), (s * (w / 2 + 0.002), h * 0.9, 0), bevel=0.005, color=INK)
    m.box("paper", (0.17, 0.075, 0.0015), (0, h * 0.52, d * 0.47 + 0.0068), bevel=0, color="#ECE6D8")
    m.text("plastic", label, min(0.034, 0.15 / max(len(label), 1) / 0.5), (0, h * 0.52 - 0.012, d * 0.47 + 0.0075), depth=0.0006, color=INK)


def book(m, at, w, h, d, color, title=""):
    """An upright book, spine to +Z, bottom centre at `at`: cover boards, page block, a title down the spine."""
    x, y, z = at
    for s in (-1, 1):
        m.box("plastic", (0.0025, h, d), (x + s * (w / 2 - 0.00125), y + h / 2, z), bevel=0.0008, color=color)
    m.box("plastic", (w, h, 0.004), (x, y + h / 2, z + d / 2 - 0.002), bevel=0.0015, color=color)
    m.box("paper", (w - 0.005, h - 0.008, d - 0.008), (x, y + h / 2, z - 0.002), bevel=0, color="#D9CDB2")
    for k in (0.12, 0.88):
        m.box("plastic", (w * 0.96, 0.003, 0.0006), (x, y + h * k, z + d / 2 + 0.0002), bevel=0, color="#C8A860")
    if title:
        m.text("plastic", title, min(w * 0.42, h * 0.62 / len(title) / 0.5), (x - w * 0.18, y + h * 0.5, z + d / 2 + 0.0002), rz(-90), 0.0004, color="#D8C79A")


def book_rack(m, at, books, d=0.15, lean=2, angle=8.0, color="#4B4E4C"):
    """A row of books from x = 0 at `at`, the last `lean` tipped against the rest, in a folded steel tray with a bar across the front.
    books: (width, height, colour, title). Returns how long it is."""
    x0, y0, z0 = at
    x, tall, a = 0.0, 0.0, math.radians(angle)
    for i, (w, h, c, t) in enumerate(books):
        q = Mesh()
        book(q, (w / 2, 0, 0), w, h, d, c, t)
        if i < len(books) - lean or not tall:
            m.merge(q, (x0 + x, y0 + 0.002, z0))
            x += w + 0.001
        else:
            if i == len(books) - lean:  # its top corner rests on the last upright book
                x += min(tall, h * math.cos(a)) * math.tan(a)
            m.merge(q, (x0 + x, y0 + 0.002, z0), rz(angle))
            x += w / math.cos(a) + 0.0005
        tall = h
    n = x + 0.004
    m.box("satin", (n, 0.002, d + 0.006), (x0 + n / 2, y0 + 0.001, z0), bevel=0, color=color)
    m.box("satin", (n, 0.03, 0.002), (x0 + n / 2, y0 + 0.016, z0 - d / 2 - 0.002), bevel=0, color=color)
    for s in (-0.0015, n + 0.0015):
        m.box("satin", (0.003, 0.11, d + 0.022), (x0 + s, y0 + 0.055, z0 + 0.008), bevel=0.001, color=color)
    m.rod("steel_clean", (x0 - 0.007, y0 + 0.05, z0 + d / 2 + 0.013), (x0 + n + 0.007, y0 + 0.05, z0 + d / 2 + 0.013), 0.0032, seg=10, caps=True)
    return n


@put
def armature(m):
    """An aircraft pump half stripped on its stand: flanges, bolts, a winding of copper."""
    m.box("plastic", (0.26, 0.012, 0.18), (0, 0.006, 0), bevel=0.002, color=INK)
    for x in (-0.085, 0.085):
        m.box("steel_satin", (0.014, 0.085, 0.12), (x, 0.054, 0), bevel=0.002)
    q = rz(-90)
    m.lathe("steel_satin", [(0, 0), (0.026, 0), (0.026, 0.03), (0.062, 0.032), (0.062, 0.046), (0.05, 0.048), (0.05, 0.12), (0.062, 0.122), (0.062, 0.136), (0.034, 0.14), (0.034, 0.17), (0.013, 0.172), (0.013, 0.215), (0, 0.215)],
            (-0.115, 0.105, 0), q, seg=28)
    for i in range(9):
        m.lathe("steel_satin", [(0.050, -0.004), (0.0555, 0), (0.050, 0.004)], (-0.055 + 0.0085 * i, 0.105, 0), q, seg=24, color="#B06A3C", crease=60)
    for a in range(6):
        t = a * math.pi / 3
        m.rod("steel_clean", (0.02, 0.105 + 0.054 * math.sin(t), 0.054 * math.cos(t)), (0.034, 0.105 + 0.054 * math.sin(t), 0.054 * math.cos(t)), 0.006, seg=6, caps=True)
