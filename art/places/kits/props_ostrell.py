"""Ostrell's own small things: service kit, bedding, gauges, wheels, medical gear.

Same rules as props.py: `at` is where the thing stands, `yaw` turns it, its front is +Z. Plain, squared-off, built to be serviced
with gloves on. Anything that is round in life is round here."""
import math

import numpy as np

from ..kit.mesh import I3, Mesh, _rgb, align_y, rx, ry, rz, smooth_path
from .props import INK, _ring, _skin, put

DRAB, KHAKI, SAGE, GREY, DARK = "#5B6250", "#7D7053", "#838D82", "#6F7274", "#2F3133"
LINEN, ORANGE, RED, BRASS = "#C9C0AF", "#C2622B", "#9A3B2C", "#B08A4A"
FACE = rx(90)  # turns something drawn standing on y=0 so that it stands out of a wall towards +Z
SIDE = np.array([[0, 1, 0], [0, 0, 1], [1, 0, 0]], float)  # prism outline (z, y), pushed out along +X


def torus(m, mat, R, r, at=(0, 0, 0), rot=I3, seg=28, n=8, color=1.0):
    a = np.linspace(-math.pi, math.pi, n + 1)
    return m.lathe(mat, np.column_stack([R + r * np.cos(a), r * np.sin(a)]), at, rot, seg, color, crease=80)


def disc(m, mat, r, h, at, rot=FACE, seg=24, bevel=0.0, color=1.0):
    """Round plate standing out of a wall."""
    return m.cyl(mat, r, h, at, rot, seg=seg, bevel=bevel, color=color)


def bolts(m, pts, r=0.009, rot=FACE, mat="steel_satin"):
    for p in pts:
        m.cyl(mat, r, r * 0.7, p, rot, seg=6)


def pad(m, size, at=(0, 0, 0), rot=I3, color=DARK, crown=0.02, mat="cloth", seam=True, n=28, r=0.045):
    """Stuffed pad, size (x, height, z), lying on y=0: soft sides, a crown and a sewn seam. About 500 triangles."""
    a, h, b = size[0] / 2, size[1], size[2] / 2
    k = min(a, b)
    prof = [(k * 0.96, 0), (0.012, 0), (0.0, 0.012), (-0.004, h * 0.55), (0.004, h - 0.012), (0.02, h - 0.002), (0.05, h + crown * 0.45), (k * 0.6, h + crown * 0.95), (k * 0.999, h + crown)]
    grid = np.zeros((n, len(prof), 3))
    for j, (d, y) in enumerate(prof):
        q = _ring(a - d, b - d, max(r - d * 0.3, 0.004), n)
        grid[:, j] = np.column_stack([q[:, 0], np.full(n, y), q[:, 1]])
    q = Mesh()
    _skin(q, mat, grid, color, (4 * (a + b), h + 2 * k))
    if seam:
        q.tube(mat, [(p[0], h - 0.008, p[1]) for p in np.vstack([_ring(a, b, r, n), _ring(a, b, r, n)[:1]])], 0.004, 4, color=_rgb(color) * 0.6, caps=False)
    return m.merge(q, at, rot)


def strap(m, path, w, color=LINEN, mat="cloth", up=(1, 0, 0)):
    """Flat webbing along a path, its width along `up`."""
    p, up = np.asarray(path, float), np.asarray(up, float)
    k = len(p) - 1
    return m.sheet(mat, lambda u, v: p[min(int(round(u * k)), k)] + up * (v - 0.5) * w, k, 1, color=color)


def roll(m, w, h, d, at, color=DRAB, mat="cloth", rot=I3):
    """One rounded fold of cloth: w along X, h high, d deep, the fold to +Z."""
    q = Mesh()
    a = np.linspace(-math.pi / 2, math.pi / 2, 7)
    r = h / 2
    ring = [(-d / 2, 0)] + [(d / 2 - r + r * math.cos(t), r + r * math.sin(t)) for t in a] + [(-d / 2, h)]
    ring = np.array(ring)
    for s in (-1, 1):
        q.prism(mat, ring, 0.0005, (s * (w / 2 - 0.0003), 0, 0), SIDE, color=_rgb(color) * 0.8)
    nr = np.array([(0, -1)] + [(math.cos(t), math.sin(t)) for t in a] + [(0, 1)])
    P, N, U, I = [], [], [], []
    for i in range(len(ring)):
        for s in (-1, 1):
            P.append((s * w / 2, ring[i, 1], ring[i, 0]))
            N.append((0, nr[i, 1], nr[i, 0]))
            U.append((s * w / 2, i * 0.05))
        if i:
            o = 2 * i
            I += [(o - 2, o - 1, o + 1), (o - 2, o + 1, o)]
    q.add(mat, P, N, U, I, color)
    q.box(mat, (w, h, 0.001), (0, h / 2, -d / 2), bevel=0, color=_rgb(color) * 0.8)
    return m.merge(q, at, rot)


@put
def folded(m, w=0.36, d=0.3, cols=(DRAB, KHAKI, LINEN), t=0.045):
    """Folded blankets in a pile: each one is a doubled sheet with its fold to the front and a stripe across it."""
    for i, c in enumerate(cols):
        for k in range(2):
            roll(m, w - 0.006 * ((i * 3 + k) % 3), t, d - 0.012 * ((i + 2 * k) % 3), (0.003 * (i % 3 - 1), (2 * i + k) * (t - 0.001), 0), c)
        roll(m, 0.03, 2 * t + 0.001, d + 0.006, (w * 0.3, 2 * i * (t - 0.001) + 0.002, 0.0), LINEN if c != LINEN else DRAB)


# ---------------------------------------------------------------- fittings
@put
def gauge(m, r=0.06, value=0.6, name="", red=0.8):
    """Round dial on a wall, face to +Z: rim, ticks, a red end and a needle under a domed rim."""
    m.lathe("steel_satin", [(r + 0.004, 0), (r + 0.004, 0.02), (r - 0.002, 0.026), (r - 0.006, 0.022), (r - 0.006, 0.012)], rot=FACE, seg=28, crease=50)
    m.lathe("enamel", [(r - 0.006, 0.012), (0, 0.012)], rot=FACE, seg=24, color="#E4DDD2")
    at = lambda t, q: np.array([q * math.sin(t), q * math.cos(t), 0.0128])
    for i in range(11):
        t = math.radians(-130 + 26 * i)
        c = RED if i / 10 >= red else INK
        k = r * (0.62 if i % 5 == 0 else 0.7)
        m.box("plastic", (r * 0.035, r * 0.82 - k, 0.0006), at(t, (k + r * 0.82) / 2), rz(-math.degrees(t)), bevel=0, color=c)
    t = math.radians(-130 + 260 * value)
    m.beam("plastic", at(t, -r * 0.18) + [0, 0, 0.003], at(t, r * 0.72) + [0, 0, 0.003], r * 0.045, 0.0015, bevel=0, color=RED)
    disc(m, "steel_satin", r * 0.12, 0.006, (0, 0, 0.012), seg=12)
    if name:
        m.text("plastic", name, r * 0.2, (0, -r * 0.55, 0.0128), depth=0.0004, color=INK)


@put
def handwheel(m, r=0.12, color=RED, stem=0.08):
    """Valve wheel on a stem out of a wall."""
    m.cyl("steel_satin", 0.012, stem, rot=FACE, seg=14)
    m.cyl("steel_dark", 0.026, stem * 0.45, rot=FACE, seg=16, bevel=0.004)
    torus(m, "enamel", r, r * 0.11, (0, 0, stem), FACE, 30, 8, color)
    for i in range(4):
        d = rz(45 + 90 * i) @ np.array([0, r, 0])
        m.rod("enamel", (0, 0, stem - 0.004), d + [0, 0, stem], r * 0.075, seg=7, color=color)
    m.cyl("enamel", r * 0.2, 0.022, (0, 0, stem - 0.012), FACE, seg=18, bevel=0.004, color=color)
    m.cyl("steel_clean", r * 0.09, 0.008, (0, 0, stem + 0.01), FACE, seg=6)


def latch(m, at, rot=I3):
    """Over-centre clip, 0.05 x 0.09, on a face to +Z: keeper, hinge pin and lever."""
    q = Mesh()
    q.box("steel_dark", (0.05, 0.03, 0.012), (0, 0.03, 0.006), bevel=0)
    q.box("steel_satin", (0.036, 0.075, 0.007), (0, -0.004, 0.017), rx(5), bevel=0.003)
    q.rod("steel_satin", (-0.026, 0.03, 0.014), (0.026, 0.03, 0.014), 0.005, seg=8, caps=True)
    q.box("steel_satin", (0.03, 0.006, 0.014), (0, -0.044, 0.022), bevel=0)
    return m.merge(q, at, rot)


def card(m, s, at, rot=I3, w=0.13, h=0.05, color="#E4DDD2"):
    """Steel card holder with a stencilled number, on a face to +Z."""
    q = Mesh()
    q.box("steel_satin", (w + 0.014, h + 0.014, 0.003), (0, 0, 0.0015), bevel=0)
    q.box("paper", (w, h, 0.003), (0, 0.001, 0.0035), bevel=0, color=color)
    q.text("plastic", s, h * 0.6, (0, -h * 0.29, 0.0048), depth=0.0006, color=INK)
    return m.merge(q, at, rot)


def pull(m, at, w=0.2, rot=I3, color=None):
    """Bent bar handle on two feet, on a face to +Z."""
    a = w / 2
    q = Mesh()
    q.tube("rubber" if color is None else "enamel", [(-a, 0, 0), (-a, 0, 0.028), (-a + 0.012, 0, 0.042), (a - 0.012, 0, 0.042), (a, 0, 0.028), (a, 0, 0)], 0.009, 8, color=color or 1.0)
    for s in (-1, 1):
        q.cyl("steel_dark", 0.018, 0.005, (s * a, 0, 0), FACE, seg=14)
    return m.merge(q, at, rot)


@put
def extinguisher(m):
    """Red fire bottle clipped to a wall bracket. The wall is at z=0; 0.68 m tall."""
    z = 0.135
    m.box("steel_dark", (0.09, 0.46, 0.012), (0, 0.27, 0.006), bevel=0.003)
    m.box("steel_dark", (0.12, 0.012, 0.13), (0, 0.004, 0.075), bevel=0.003)
    bolts(m, [(0, 0.07, 0.012), (0, 0.46, 0.012)], 0.01)
    m.lathe("enamel", [(0, 0.012), (0.074, 0.012), (0.083, 0.02), (0.088, 0.034), (0.088, 0.44), (0.082, 0.475), (0.064, 0.505), (0.036, 0.525), (0.024, 0.532), (0.024, 0.545)],
            (0, 0, z), seg=32, color="#A02A1E", crease=50)
    m.lathe("enamel", [(0.0886, 0.36), (0.0886, 0.40)], (0, 0, z), seg=32, color="#E4DDD2")
    for y in (0.13, 0.42):  # clip bands with a toggle
        m.lathe("steel_satin", [(0.0885, y - 0.012), (0.091, y - 0.012), (0.091, y + 0.012), (0.0885, y + 0.012)], (0, 0, z), seg=32)
        m.box("steel_satin", (0.016, 0.03, 0.02), (0.06, y, z + 0.074), ry(40), bevel=0.003)
        m.box("steel_dark", (0.05, 0.024, z - 0.07), (0, y, (z - 0.07) / 2 + 0.006), bevel=0)
    m.cyl("steel_clean", 0.021, 0.05, (0, 0.545, z), seg=18, bevel=0.003)  # valve, squeeze levers, pin, gauge
    m.beam("steel_satin", (0, 0.588, z - 0.02), (0, 0.602, z + 0.12), 0.024, 0.007, bevel=0.002)
    m.beam("enamel", (0, 0.603, z - 0.024), (0, 0.66, z + 0.11), 0.026, 0.008, bevel=0.002, color=INK)
    m.rod("steel_clean", (-0.018, 0.603, z - 0.018), (0.018, 0.603, z - 0.018), 0.005, seg=8, caps=True)
    torus(m, "steel_clean", 0.013, 0.0018, (-0.03, 0.592, z + 0.01), rz(90), 16, 5)
    m.rod("steel_clean", (-0.03, 0.603, z + 0.01), (0.02, 0.603, z + 0.01), 0.0025, seg=6)
    gauge(m, (0, 0.565, z + 0.018), 0, 0.016, 0.55)
    m.tube("rubber", smooth_path([(0.018, 0.565, z), (0.06, 0.572, z), (0.105, 0.52, z), (0.112, 0.4, z), (0.108, 0.25, z)], 5), 0.0105, 9)
    m.cyl("plastic", 0.026, 0.13, (0.107, 0.13, z), seg=18, r2=0.012, color=INK)
    m.box("steel_satin", (0.03, 0.02, 0.012), (0.1, 0.27, z), bevel=0.002)
    for i, c in enumerate("FIRE"):  # each letter follows the curve
        a = -19 + (0, 11, 22.5, 37)[i]
        m.text("plastic", c, 0.03, np.array([0, 0.24, z]) + ry(a) @ np.array([0, 0, 0.0878]), ry(a), depth=0.0015, color="#E4DDD2")


@put
def tyre(m, r=0.5, w=0.4, rim=0.55, lugs=20):
    """Cross-country wheel lying on its back: outer face up. Turn it with `tilt`. Tread bars, dished rim, nuts and a hub."""
    k = r * rim
    m.lathe("rubber", [(k, 0.02), (k + 0.02, 0.0), (r * 0.86, 0.0), (r * 0.955, 0.03), (r * 0.965, w - 0.03), (r * 0.86, w), (k + 0.02, w), (k, w - 0.02)], seg=36, crease=40)
    for s in (0, 1):
        for i in range(lugs):
            q = ry(360 * (i + 0.5 * s) / lugs)
            m.box("rubber", (r * 0.085, w * 0.47, 2.3 * r / lugs), q @ np.array([r * 0.955, w * (0.26 + 0.48 * s), 0]), q @ rx(14 if s else -14), bevel=0)
    y = w * 0.72
    m.lathe("steel_satin", [(k, w - 0.015), (k * 0.96, w - 0.005), (k * 0.92, w - 0.02), (k * 0.86, y), (k * 0.6, y - 0.03), (k * 0.42, y + 0.02), (k * 0.36, y + 0.05), (0, y + 0.055)][::-1], seg=32, crease=45, color=0.75)
    m.lathe("steel_dark", [(0, 0.05), (k * 0.86, 0.05), (k * 0.92, 0.02), (k, 0.02)], seg=28)
    for i in range(8):
        p = ry(45 * i) @ np.array([k * 0.62, y - 0.028, 0])
        m.cyl("steel_dark", 0.022 * r / 0.5, 0.03, p, seg=6)
    m.cyl("rubber", 0.006, 0.05, ry(20) @ np.array([k * 0.88, y, 0]), seg=8)


@put
def rifle(m, tone=DRAB, magazine=True):
    """Ostrell service carbine standing on its butt, muzzle up, 1.0 m, its left side to +Z and the magazine to +X:
    open three-cornered stock, flat top rail, long slotted handguard, ribbed magazine."""
    P = lambda o, d, z=0.0, c=INK, mat="plastic", holes=(): m.prism(mat, [(x, -y) for x, y in o], d, (0, 0, z - d / 2), FACE, [[(x, -y) for x, y in h] for h in holes], c)
    P([(-0.03, 0), (0.115, 0), (0.115, 0.02), (0.022, 0.235), (0.022, 0.275), (-0.03, 0.275)], 0.034, c=tone, holes=[[(-0.008, 0.028), (0.075, 0.028), (0.0, 0.2), (-0.008, 0.2)]])
    m.box("rubber", (0.155, 0.018, 0.042), (0.042, 0.004, 0), bevel=0.004)
    P([(-0.03, 0.27), (0.034, 0.27), (0.04, 0.3), (0.04, 0.47), (0.03, 0.5), (-0.03, 0.5)], 0.046, c="#3A3D3F")
    P([(0.036, 0.285), (0.125, 0.25), (0.135, 0.29), (0.038, 0.335)], 0.03, c=INK)  # grip
    m.tube("steel_satin", [(0.038, 0.335, 0), (0.07, 0.34, 0), (0.078, 0.36, 0), (0.07, 0.392, 0), (0.038, 0.396, 0)], 0.0035, 6)
    m.box("steel_clean", (0.026, 0.006, 0.006), (0.052, 0.366, 0), rz(12), bevel=0.001)
    if magazine:
        P([(0.038, 0.4), (0.165, 0.385), (0.172, 0.43), (0.038, 0.455)], 0.024, c=INK)
        for i in range(4):
            m.box("plastic", (0.007, 0.04, 0.028), (0.07 + 0.025 * i, 0.4175 - 0.002 * i, 0), rz(-7), bevel=0, color=INK)
    P([(-0.03, 0.5), (0.03, 0.5), (0.026, 0.78), (-0.026, 0.78)], 0.04, c=tone)  # handguard, slotted on both sides
    for i in range(5):
        for s in (-1, 1):
            m.box("black", (0.012, 0.036, 0.001), (0.002, 0.53 + 0.05 * i, s * 0.0203), bevel=0)
    m.box("plastic", (0.012, 0.47, 0.022), (-0.036, 0.52, 0), bevel=0, color=INK)  # rail along the top
    for i in range(14):
        m.box("plastic", (0.005, 0.016, 0.026), (-0.0435, 0.3 + 0.0335 * i, 0), bevel=0, color=INK)
    m.box("plastic", (0.034, 0.075, 0.036), (-0.062, 0.42, 0), bevel=0.004, color=INK)  # sight
    m.cyl("steel_satin", 0.013, 0.008, (-0.066, 0.4575, 0), seg=16)
    m.box("plastic", (0.03, 0.012, 0.01), (-0.058, 0.755, 0), bevel=0.002, color=INK)
    m.cyl("steel_satin", 0.0085, 0.2, (0, 0.77, 0), seg=14)
    m.cyl("plastic", 0.014, 0.065, (0, 0.94, 0), seg=14, bevel=0.003, color=INK)
    m.box("steel_satin", (0.016, 0.05, 0.002), (0.004, 0.44, 0.0235), bevel=0)  # bolt cover, selector
    m.cyl("steel_satin", 0.006, 0.006, (0.018, 0.34, 0.023), FACE, seg=10)


# ---------------------------------------------------------------- beds
@put
def bed(m, w=1.94, d=0.78, h=0.1, blanket=DRAB, turned=True, seed=0, tidy=True):
    """Made-up bunk, w along X with the head at -X, lying on y=0: ticking mattress, sheet folded over a drawn-up blanket, pillow."""
    g = np.random.default_rng(seed)
    q = g.random(4) * 6
    pad(m, (w, h, d), color="#B7AD92", crown=0.012, r=0.06)
    y0, e = h + 0.012, d / 2 + 0.008

    def drape(x0, x1, lift, low):
        def f(u, v):
            x, s = x0 + (x1 - x0) * u, (v - 0.5) * 2 * (e + low)
            over = max(abs(s) - e + 0.02, 0)
            side = np.sign(s)
            wave = 0.006 * math.sin(x * 7 + q[0] + 3 * math.sin(s * 4 + q[1])) + (0 if tidy else 0.012 * math.sin(x * 11 + s * 9 + q[2]))
            if over <= 0:
                return x, y0 + lift + 0.01 * math.cos(s / e * 1.4) + wave, s
            t = min(over / 0.03, 1.0)
            return x, y0 + lift - 0.014 * t ** 2 - max(over - 0.03, 0), side * (e - 0.02 + 0.022 * math.sin(t * math.pi / 2) + lift + 0.003 * math.sin(x * 13 + q[3]))
        return f
    top = -w / 2 + 0.56
    m.sheet("cloth", drape(top, w / 2 + 0.004, 0.012, 0.075), 26, 18, color=blanket, both=False)
    m.sheet("cloth", lambda u, v: (w / 2 + 0.004, y0 + 0.02 - (y0 - 0.02) * u, (v - 0.5) * 2 * (e + 0.004)), 2, 6, color=_rgb(blanket) * 0.85)
    if turned:
        m.sheet("cloth", drape(top - 0.04, top + 0.17, 0.021, 0.07), 6, 18, color=LINEN)
        m.sheet("cloth", drape(w * 0.18, w * 0.18 + 0.07, 0.0135, 0.074), 2, 18, color="#B7AD92", both=False)
    sleeping_pillow(m, (-w / 2 + 0.24, y0 - 0.006, 0), 90 + (0 if tidy else 9), 0.52, seed)


@put
def sleeping_pillow(m, w=0.5, seed=0):
    """Pillow lying flat, w along X: about 500 triangles."""
    d, h, n = 0.34, 0.11, 24
    g = np.random.default_rng(seed).random(3) * 6
    prof = [(0.98, 0.1), (0.7, 0.0), (0.25, 0.12), (0.04, 0.42), (0.0, 0.5), (0.04, 0.6), (0.25, 0.88), (0.6, 1.0), (0.98, 0.97)]
    grid = np.zeros((n, len(prof), 3))
    for j, (k, y) in enumerate(prof):
        r = _ring(w / 2 * (1 - k) + 0.003, d / 2 * (1 - k) + 0.003, 0.03 * (1 - k) + 0.001, n)
        thin = 1 - 0.5 * (np.abs(r[:, 0]) / (w / 2) * np.abs(r[:, 1]) / (d / 2)) ** 1.5
        yy = 0.5 + (y - 0.5) * thin
        grid[:, j] = np.column_stack([r[:, 0], h * yy + 0.004 * np.sin(r[:, 0] * 25 + g[0]) * np.sin(r[:, 1] * 21 + g[1]) * (y > 0.8), r[:, 1]])
    _skin(m, "cloth", grid, LINEN, (2 * (w + d), 0.5))


# ---------------------------------------------------------------- mess and clinic
@put
def mess_tray(m, food=True, seed=0):
    """Pressed steel tray, 0.38 x 0.27: rolled rim, sunk dishes with a half-eaten meal, knife and fork."""
    from .props import sink
    m.box("steel_satin", (0.37, 0.004, 0.26), (0, 0.006, 0), bevel=0.0015)
    for z in (-0.131, 0.131):
        m.rod("steel_clean", (-0.19, 0.012, z), (0.19, 0.012, z), 0.005, seg=8, caps=True)
    for x in (-0.187, 0.187):
        m.rod("steel_clean", (x, 0.012, -0.131), (x, 0.012, 0.131), 0.005, seg=8, caps=True)
    dishes = ((-0.075, 0.04, 0.2, 0.15), (0.095, 0.045, 0.11, 0.14), (-0.115, -0.08, 0.11, 0.075), (0.02, -0.08, 0.13, 0.075))
    for x, z, w, d in dishes:
        r = _ring(w / 2, d / 2, 0.02, 20)
        for k, (a, b) in enumerate(zip(r, np.roll(r, -1, 0))):
            q = [(x + a[0], 0.0165, z + a[1]), (x + b[0], 0.0165, z + b[1]), (x + b[0] * 0.92, 0.0085, z + b[1] * 0.92), (x + a[0] * 0.92, 0.0085, z + a[1] * 0.92)]
            n = np.array([-(a + b)[0], 0.08, -(a + b)[1]])
            m.add("steel_clean", q, np.tile(n / np.linalg.norm(n), (4, 1)), [(0, 0)] * 4, [(0, 1, 2), (0, 2, 3)])
            q2 = [(x + a[0] * 1.06, 0.008, z + a[1] * 1.06), (x + b[0] * 1.06, 0.008, z + b[1] * 1.06), q[1], q[0]]
            m.add("steel_satin", q2, np.tile([a[0] / w, 0.4, a[1] / d] / np.linalg.norm([a[0] / w, 0.4, a[1] / d]), (4, 1)), [(0, 0)] * 4, [(0, 1, 2), (0, 2, 3)])
    if food:
        g = np.random.default_rng(seed)
        m.lathe("plastic", [(0.062, 0.009), (0.05, 0.018), (0.02, 0.024), (0, 0.025)], (-0.09, 0, 0.04), seg=18, color="#7A4A24", crease=80)
        for i in range(9):
            m.sphere("plastic", 0.009 + 0.004 * g.random(), (-0.09 + 0.09 * (g.random() - 0.5), 0.023, 0.04 + 0.07 * (g.random() - 0.5)), seg=8, rings=4, color=("#A8682E", "#5E7A34", "#8E3A20")[i % 3])
        for i in range(2):
            m.lathe("plastic", [(0, 0.009), (0.04, 0.009), (0.043, 0.016), (0.034, 0.026), (0, 0.03)], (0.09, 0, 0.02 + 0.05 * i), rx(3), seg=16, color="#B98A4E", crease=60)
        m.box("plastic", (0.05, 0.016, 0.03), (0.02, 0.017, -0.08), ry(20), bevel=0.003, color="#D8C27A")
    m.beam("steel_clean", (0.165, 0.014, -0.05), (0.165, 0.014, 0.1), 0.011, 0.002, bevel=0)
    m.beam("steel_clean", (0.178, 0.0165, 0.02), (0.178, 0.0165, 0.1), 0.009, 0.004, bevel=0.001)
    m.beam("steel_clean", (0.178, 0.0165, -0.08), (0.178, 0.0165, 0.02), 0.014, 0.0012, bevel=0)
    for i in range(3):
        m.beam("steel_clean", (0.1605 + 0.0045 * i, 0.014, -0.085), (0.1605 + 0.0045 * i, 0.014, -0.05), 0.002, 0.0015, bevel=0)


@put
def drip_stand(m, h=1.95, bags=1):
    """Drip stand on five castors with a bag, a chamber and a tube that hangs in a loop and clips back on the pole."""
    for i in range(5):
        d = ry(72 * i + 20) @ np.array([0, 0, 1.0])
        m.beam("steel_satin", d * 0.02 + [0, 0.085, 0], d * 0.25 + [0, 0.065, 0], 0.028, 0.02, bevel=0.003)
        m.cyl("rubber", 0.027, 0.018, d * 0.25 + [0, 0.028, 0] - ry(72 * i + 20) @ np.array([0.009, 0, 0]), ry(72 * i + 20) @ rz(-90), seg=18)
        m.cyl("steel_dark", 0.009, 0.03, d * 0.25 + [0, 0.045, 0], seg=10)
    m.cyl("steel_dark", 0.035, 0.05, (0, 0.065, 0), seg=20, bevel=0.005)
    m.cyl("steel_clean", 0.0125, h - 0.1, (0, 0.1, 0), seg=16)
    m.cyl("plastic", 0.022, 0.05, (0, 1.15, 0), seg=16, bevel=0.004, color=INK)
    for s in (-1, 1):
        m.tube("steel_clean", [(0, h - 0.02, 0), (s * 0.07, h, 0), (s * 0.11, h + 0.005, 0), (s * 0.125, h + 0.035, 0)], 0.005, 8)
    for s in (-1, 1)[:bags]:
        x = s * 0.1
        q = Mesh()
        q.lathe("plastic", [(0, -0.25), (0.03, -0.245), (0.052, -0.225), (0.055, -0.19), (0.055, -0.05), (0.045, -0.02), (0.012, -0.006), (0, -0.005)], seg=22, color="#C9D6D4", crease=60)
        q.box("paper", (0.07, 0.09, 0.001), (0, -0.12, 0.0552), bevel=0, color="#E4DDD2")
        q.text("plastic", "SALINE", 0.013, (0, -0.105, 0.056), depth=0.0005, color="#2C5A9A")
        q.text("plastic", "500 ML", 0.01, (0, -0.135, 0.056), depth=0.0005, color=INK)
        m.merge(q, (x, h - 0.012, 0.0), scale=(1, 1, 0.42))
        m.cyl("plastic", 0.009, 0.05, (x, h - 0.32, 0), seg=12, color="#C9D6D4")
        m.tube("plastic", smooth_path([(x, h - 0.3, 0), (x, h - 0.45, 0.01), (x + s * 0.03, 0.95, 0.05), (x * 0.6, 0.84, 0.04), (s * 0.02, 1.17, 0.02)], 7), 0.0028, 5, color="#C9D6D4")


@put
def carton_stack(m, seed=0, names=("GAUZE", "MASKS", "SWABS")):
    from .props import carton
    g = np.random.default_rng(seed)
    y = 0
    for i, n in enumerate(names):
        h = 0.09 + 0.04 * g.random()
        carton(m, (0.01 * (g.random() - 0.5), y, 0), 8 * (g.random() - 0.5), (0.24, h, 0.2), "#D8D2C4", n, i)
        y += h + 0.001


@put
def fuse(m, r=0.03, h=0.24, lit=False):
    """Ship's cartridge fuse standing up: brass caps with a knife blade, a glass body and the wire inside it."""
    for y in (0.0, h - 0.055):
        m.lathe("gold_foil", [(0, y), (r - 0.002, y), (r, y + 0.003), (r, y + 0.052), (r - 0.002, y + 0.055), (0, y + 0.055)], seg=18, crease=40)
    m.cyl("pane_amber" if lit else "ceramic_bone", r * 0.86, h - 0.11, (0, 0.055, 0), seg=18, caps=False)
    m.box("gold_foil", (0.005, 0.03, r * 1.1), (0, h + 0.014, 0), bevel=0)


@put
def hose_reel(m, r=0.34, w=0.2, color="#36393B"):
    """Hose wound on a drum, on a wall: the axle stands out along +Z."""
    k = 0.024
    for z in (0.02, w):
        m.lathe("enamel", [(0.05, -0.006), (r + 0.05, -0.006), (r + 0.056, 0), (r + 0.05, 0.006), (0.05, 0.006)], (0, 0, z), FACE, 36, ORANGE, crease=50)
    m.cyl("steel_dark", r * 0.55, w - 0.02, (0, 0, 0.02), FACE, seg=28)
    n = max(2, int((w - 0.04) / (2 * k)))
    for i in range(n):
        z = 0.03 + k + (w - 0.05 - 2 * k) * i / max(n - 1, 1)
        torus(m, "rubber", r - (0.0 if i % 2 else 0.01), k, (0, 0, z), FACE, 32, 7)
    m.cyl("steel_satin", 0.05, w + 0.03, (0, 0, 0), FACE, seg=20, bevel=0.004)
    for i in range(6):  # holes in the front cheek
        p = rz(60 * i) @ np.array([0, r * 0.72, w + 0.0065])
        disc(m, "black", 0.04, 0.003, p, seg=16)
    m.beam("steel_satin", (0, 0, w + 0.024), (0.16, 0.05, w + 0.024), 0.022, 0.01, bevel=0.002)  # crank
    m.cyl("plastic", 0.014, 0.07, (0.155, 0.048, w + 0.028), FACE, seg=14, bevel=0.003, color=INK)
