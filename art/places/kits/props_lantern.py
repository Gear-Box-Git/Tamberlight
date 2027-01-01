"""Growing things and garden furniture for Lantern Gardens, made to be looked at from arm's length.

Plants are built the way they grow: soil, then stem, then twigs, then leaves that are joined to something. Counts are kept
low by spending triangles on outlines: `foliage` draws an oval folded leaf in 4 triangles and a grass blade in 1.
`at` is where a thing stands, `yaw` turns it, and its front is +Z before that, as in props.py."""
import math

import numpy as np

from ..kit import leaves
from ..kit.mesh import I3, SANS, Mesh, _font, _layout, _rgb, align_y, rx, ry, rz, smooth_path
from ..kit.screens import PAGES
from .props import INK, put

LEAF = "lantern_leaf"
PRINTED = "lantern_leaf_cut"     # leaves whose outline and veins come from the sheet in kit/leaves.py
FAR = False         # while `afar` runs, plants are made with few triangles, for the copies drawn from a distance
SOIL = "#4A3829"
BARK = "timber_dark"
CLOTHS = ("#7E9A62", "#B5734C", "#8FA9B0", "#C2A25C")

PAGES.update({
    "lantern_shop": ("LONG TABLE", [("APPLES", "3 KG"), ("BREAD", "TODAY"), ("HONEY", "9"), ("!EGGS", "SOLD")]),
    "lantern_bench": ("TRAY 14", [("SPROUTED", 0.86), ("WATER", 0.6), ("LIGHT", "14 H"), ("!THIN OUT", "FRI")]),
    "lantern_fuel": ("PUMP", [("FLOW", "READY"), ("TANK", 0.7), ("!HOSE", "STOWED")]),
    "lantern_ward": ("BED", [("PULSE", "64"), ("AIR", "98"), ("REST", 0.8)]),
    "lantern_theatre": ("SURGERY", [("LAMPS", "ON"), ("AIR", 0.97), ("NEXT", "14:20"), ("!TRAY", "COUNTED")]),
    "lantern_desk": ("VISITORS", [("HEARTS", "4"), ("BONES", "3"), ("SLEEP", "5"), ("!DOCTOR", "ON LAWN")]),
    "lantern_radio": ("RADIO", [("BAND", "SILL 3"), ("STORM", "19 H"), ("!CALLS", "1")]),
    "lantern_wind": ("WIND", [("NOW", "14 M/S"), ("GUST", "22 M/S"), ("FROM", "NNW"), ("NIGHT", 0.8)]),
    "lantern_snow": ("SNOW", [("FALL", "4 CM"), ("DEPTH", 0.64), ("!DRIFT", "NORTH")]),
    "lantern_spring": ("SPRING", [("POOL", "39 C"), ("VENT", "88 C"), ("FLOW", 0.55)]),
    "lantern_air": ("PRESSURE", [("NOW", "71 KPA"), ("TREND", "DOWN"), ("!STORM", "19 H")]),
    "lantern_calls": ("CALLS", [("SEED VAULT", "WELL"), ("HALE", "WELL"), ("!CREW 6", "LATE")]),
})


def afar(fn, *a, **k):
    """Runs fn(*a, **k) making the same plants, each leaf in its place, out of far fewer triangles."""
    global FAR
    FAR = True
    try:
        return fn(*a, **k)
    finally:
        FAR = False


# ---------------------------------------------------------------- leaves
def _strip(st, tip=True):
    """Leaf from stations (along, half width, lift): a middle rib and two edges, closed by a point if `tip`."""
    v, t = [(0, 0, 0)], []
    for k, (u, w, y) in enumerate(st):
        a = len(v)
        v += [(u, -w, y), (u, 0, 0), (u, w, y)]
        t += [(0, a, a + 1), (0, a + 1, a + 2)] if k == 0 else [(a - 3, a, a + 1), (a - 3, a + 1, a - 2), (a - 2, a + 1, a + 2), (a - 2, a + 2, a - 1)]
    if tip:
        a = len(v)
        v.append((1, 0, 0))
        t += [(a - 3, a, a - 2), (a - 2, a, a - 1)]
    return np.array(v, float), np.array(t)


SHAPES = {
    "blade": (np.array([(0, -0.5, 0), (0, 0.5, 0), (1, 0, 0)], float), np.array([(0, 1, 2)])),
    "oval": (np.array([(0, 0, 0), (0.27, -0.44, 0.1), (0.66, -0.37, 0.09), (1, 0, 0), (0.66, 0.37, 0.09), (0.27, 0.44, 0.1)], float),
             np.array([(0, 1, 2), (0, 2, 3), (0, 3, 4), (0, 4, 5)])),
    "strap": _strip([(0.45, 0.5, 0.06)]),
    "long": _strip([(0.28, 0.42, 0.08), (0.65, 0.4, 0.07)]),
    "chard": _strip([(0.16, 0.34, -0.05), (0.48, 0.5, 0.1), (0.8, 0.38, -0.07)]),
    "ruffle": _strip([(0.3, 0.33, 0.1), (0.68, 0.52, -0.05), (1.0, 0.3, 0.1)], tip=False),   # lettuce
    "cup": _strip([(0.25, 0.37, 0.05), (0.7, 0.54, 0.2), (1.0, 0.25, 0.27)], tip=False),           # cabbage
    "far": (np.array([(0, 0, 0), (0.5, -0.5, 0.05), (1, 0, 0), (0.5, 0.5, 0.05)], float), np.array([(0, 1, 2), (0, 2, 3)])),
}


# The same leaves for PRINTED: a little larger all round than the outline on the sheet, which does the rest.
_CARD = (np.array([(0, 0, 0), (0.2, -0.5, 0.1), (0.72, -0.5, 0.1), (1.02, 0, 0), (0.72, 0.5, 0.1), (0.2, 0.5, 0.1)], float),
         np.array([(0, 1, 2), (0, 2, 3), (0, 3, 4), (0, 4, 5)]))
CARDS = {"oval": ("oval", _CARD), "strap": ("long", _CARD), "long": ("long", _CARD),
         "chard": ("oval", _strip([(0.2, 0.5, -0.05), (0.5, 0.5, 0.1), (0.8, 0.42, -0.06)])),
         "ruffle": ("frill", _strip([(0.3, 0.42, 0.1), (0.66, 0.6, -0.05), (1.02, 0.6, 0.1)], tip=False)),
         "cup": ("frill", _strip([(0.3, 0.42, 0.06), (0.7, 0.6, 0.2), (1.02, 0.6, 0.27)], tip=False)),
         "sprig": ("sprig", (np.array([(0, -0.55, 0), (0, 0.55, 0), (1.02, -0.5, -0.1), (1.02, 0.5, -0.1)], float), np.array([(0, 2, 1), (1, 2, 3)])))}


def foliage(m, at, out, size, rng, colors, shape="oval", width=0.6, droop=0.15, jitter=0.0, shade=1.0, vary=0.18, rib=1.3, up=0.35, mat=LEAF, face=None, soft=0.4, vein=None):
    """Leaves of one shape, one per row of `at`, growing along `out`. `size` is the length, `width` its width over length.
    `droop` bends the tip down, `shade` darkens each leaf (inside a plant), `rib` lightens the middle, `face` is where the
    upper side looks (default up). `vein` is the colour of a thick middle rib standing proud of the leaf."""
    at = np.asarray(at, float).reshape(-1, 3)
    n = len(at)
    thin = FAR and shape != "blade"
    printed = mat == LEAF and not FAR and shape in CARDS and np.min(width) >= 0.2  # narrower ones are blades and reeds
    cell = None
    if printed:
        cell, (v, t) = CARDS[shape]
        mat, rib = PRINTED, 1.0
    else:
        v, t = SHAPES["far" if thin else shape]
    d = np.broadcast_to(np.asarray(out, float), (n, 3)) + (rng.normal(0, jitter, (n, 3)) if jitter else 0)
    d = d / np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-6)
    f = np.broadcast_to(np.asarray((0, 1, 0) if face is None else face, float), (n, 3)) + rng.normal(0, 0.22, (n, 3))
    s = np.cross(d, f)
    s /= np.maximum(np.linalg.norm(s, axis=1, keepdims=True), 1e-6)
    nn = np.cross(s, d)
    L = (np.broadcast_to(size, n) * rng.uniform(0.78, 1.2, n))[:, None, None]
    u, w, y = v[:, 0][None, :, None], v[:, 1][None, :, None], v[:, 2][None, :, None]
    P = at[:, None] + L * (d[:, None] * u + s[:, None] * w * width + nn[:, None] * y * width * 1.6) - np.array([0, 1.0, 0]) * L * droop * u * u
    N = nn[:, None] - s[:, None] * np.sign(w) * 0.55 + d[:, None] * soft * u + [0, up, 0]
    flip = np.where(nn[:, 1] < -0.1, -1.0, 1.0)[:, None, None]
    N = N * flip
    N /= np.maximum(np.linalg.norm(N, axis=2, keepdims=True), 1e-9)
    pal = np.array([_rgb(c) for c in colors])
    c = pal[rng.integers(len(pal), size=n)] * (rng.uniform(1 - vary, 1 + vary, n) * np.broadcast_to(shade, n))[:, None]
    tone = np.where(v[:, 1] == 0, rib, 1.0) * (0.72 + 0.34 * v[:, 0]) if shape != "blade" else 0.55 + 0.55 * v[:, 0]
    if printed:
        tone = tone * 1.2  # the sheet is a little darker than white
    C = np.clip(c[:, None] * tone[None, :, None], 0, 1)
    k = len(v)
    if FAR and n > 3:           # every other leaf, larger about its own middle
        P, N, C = P[::2], N[::2], C[::2]
        P = P.mean(1, keepdims=True) + (P - P.mean(1, keepdims=True)) * (1.4 if thin else 1.8)
        n = len(P)
    I = (np.arange(n)[:, None, None] * k + t[None]).reshape(-1, 3)
    m.add(mat, P.reshape(-1, 3), N.reshape(-1, 3), np.tile(leaves.place(cell, v[:, 0], v[:, 1]) if printed else v[:, :2] * 0.05, (n, 1)), I, C.reshape(-1, 3))
    if vein and not FAR:
        t = np.unique(v[v[:, 1] == 0, 0])
        t = np.append(t[:-1], 0.95 * t[-1])
        c = at[:, None] + L * d[:, None] * t[None, :, None] - np.array([0, 1.0, 0]) * L * droop * (t * t)[None, :, None] + nn[:, None] * L * 0.012
        o = s[:, None] * L * (0.034 * (1 - 0.85 * t))[None, :, None]
        q = np.stack([c - o, c + o], 2).reshape(n, -1, 3)
        k = np.arange(len(t) - 1)[:, None] * 2
        I = (np.arange(n)[:, None, None] * 2 * len(t) + np.vstack([k + [0, 1, 3], k + [0, 3, 2]])[None]).reshape(-1, 3)
        m.add(mat, q.reshape(-1, 3), np.repeat(nn * np.sign(flip[:, 0]) + [0, up, 0], 2 * len(t), 0), np.zeros((n * 2 * len(t), 2)), I, vein)
    return m


def limb(m, pts, r0, r1, seg=5, mat=BARK, color=1.0, power=1.0):
    """Branch or stalk along `pts`, thinning from r0 to r1. Wood grain runs along it."""
    p = np.asarray(pts, float)
    if FAR:
        if r0 < 0.0085:
            return m
        p, seg = p[[0, len(p) // 2, -1]] if len(p) > 4 and r0 > 0.02 else p[[0, -1]], 3 if r0 < 0.05 else 5
    t = np.gradient(p, axis=0)
    t /= np.linalg.norm(t, axis=1, keepdims=True)
    n = align_y(t[0])[:, 0]
    th = np.linspace(0, 2 * math.pi, seg + 1)
    run = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))])
    r = r0 + (r1 - r0) * (run / run[-1]) ** power
    P, N, U = [], [], []
    for i in range(len(p)):
        n = n - t[i] * (n @ t[i])
        n /= np.linalg.norm(n)
        ring = np.outer(np.cos(th), n) + np.outer(np.sin(th), np.cross(t[i], n))
        P.append(p[i] + r[i] * ring)
        N.append(ring)
        U.append(np.column_stack([np.full_like(th, run[i]), th * r0]))
    o = seg + 1
    k = (np.arange(len(p) - 1)[:, None] * o + np.arange(seg)).ravel()
    for i, way in ((0, -1), (-1, 1)) if not FAR else ():       # sawn ends, where they are thick enough to look into
        if r[i] >= 0.006:
            fan = np.array([(0, j, j + 1) for j in range(1, seg - 1)])
            m.add(mat, P[i][:-1], np.tile(t[i] * way, (seg, 1)), U[i][:-1], fan, color)
    return m.add(mat, np.vstack(P), np.vstack(N), np.vstack(U), np.vstack([np.column_stack([k, k + 1, k + o + 1]), np.column_stack([k, k + o + 1, k + o])]), color)


def stalks(m, a, b, w, color):
    """Thin leaf stalks from a to b, one tapering sliver each."""
    a, b = np.asarray(a, float).reshape(-1, 3), np.asarray(b, float).reshape(-1, 3)
    d = b - a
    s = np.cross(d, [0.01, 1.0, 0.02])
    s *= w / np.maximum(np.linalg.norm(s, axis=1, keepdims=True), 1e-9)
    n = np.cross(s, d)
    n *= np.where(n[:, 1:2] < 0, -1, 1) / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    k = len(a)
    return m.add(LEAF, np.stack([a - s, a + s, b + d * 0.05], 1).reshape(-1, 3), np.repeat(n, 3, 0), np.zeros((3 * k, 2)), np.arange(3 * k).reshape(-1, 3), color)


def stick(m, mat, a, b, w, h=None, bevel=0.006, color=1.0, solid=False):
    """Timber from a to b with the grain along it. Upright: w is its X size and h its Z size. Lying: w is its height, h its width."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    L = np.linalg.norm(b - a)
    d = (b - a) / L
    c = np.array([1.0, 0, 0]) if abs(d[1]) > 0.9 else np.array([0, 1.0, 0])
    c = c - d * (c @ d)
    c /= np.linalg.norm(c)
    return m.box(mat, (L, w, h or w), (a + b) / 2, np.column_stack([d, c, np.cross(d, c)]), bevel=bevel, color=color, solid=solid)


def plank(m, mat, size, at, rot=I3, bevel=0.005, color=1.0):
    """Upright board (x wide, y high, z thick) with the grain running up it."""
    return m.box(mat, (size[1], size[0], size[2]), at, rot @ rz(90), bevel=bevel, color=color)


def _thin(r, tol):
    """The outline r with every corner dropped that lies within `tol` of a straight line between those kept."""
    r = np.asarray(r)
    if len(r) < 5:
        return r

    def cut(a):
        if len(a) < 3:
            return [a[0]]
        d = a[-1] - a[0]
        n = np.array([-d[1], d[0]]) / max(np.linalg.norm(d), 1e-9)
        e = np.abs((a - a[0]) @ n) if np.linalg.norm(d) > 1e-6 else np.linalg.norm(a - a[0], axis=1)
        k = int(e.argmax())
        return [a[0]] if e[k] < tol else cut(a[:k + 1]) + cut(a[k:])
    k = int(np.linalg.norm(r - r[0], axis=1).argmax())
    q = np.array(cut(r[:k + 1]) + cut(np.vstack([r[k:], r[:1]])))
    return q if len(q) > 2 else r


def print_label(m, mat, s, size, at=(0, 0, 0), rot=I3, color=1.0):
    """Flat print for small tags: Mesh.text with a third of the triangles. Centred, `at` on the baseline."""
    glyphs, width = _layout(s, SANS, 0.0)
    cap = _font(SANS)[2]
    k = size / cap
    e = cap * (0.055 if size < 0.022 else 0.035)
    for x, rings in glyphs:
        for outer, holes in rings:
            f = lambda r: np.column_stack([(r[:, 0] + x - width / 2) * k, -r[:, 1] * k])
            m.prism(mat, f(_thin(outer, e)), 0, at, rot @ rx(90), [f(_thin(h, e)) for h in holes], color, bottom=False)
    return m


# ---------------------------------------------------------------- soil and wood
def soil(m, w, d, y, seed=0, at=(0, 0, 0), nx=24, nz=5, amp=0.02, clods=24, color=SOIL, fine=None):
    """Turned earth filling a tray of w by d: uneven, darker where it's damp, with clods on it."""
    g = np.random.default_rng(seed)
    q = g.random(8) * 6.28
    f = lambda x, z: (math.sin(x * 9 + q[0]) * math.sin(z * 11 + q[1]) + 0.6 * math.sin(x * 23 + z * 7 + q[2]) + 0.5 * math.sin(z * 31 - x * 5 + q[3])) / 2.1
    if FAR:
        nx, nz, clods = max(2, nx // 6), 1, 0
    base = _rgb(color)
    x0, y0, z0 = at
    pt = lambda u, v: ((u - 0.5) * w, (0.5 - v) * d)
    tone = lambda u, v: base * (0.95 + 0.3 * f(*pt(u, v)) + 0.16 * math.sin(u * 40 + v * 23 + q[5]))
    m.sheet("clay", lambda u, v: (x0 + pt(u, v)[0], y0 + y + amp * f(*pt(u, v)), z0 + pt(u, v)[1]), nx, nz, color=tone, both=False)
    for _ in range(clods):
        x, z = g.uniform(-0.47, 0.47) * w, g.uniform(-0.45, 0.45) * d
        r = g.uniform(0.008, 0.024)
        (fine or m).lathe("clay", [(r, -r * 0.3), (r * 0.7, r * 0.5), (0, r * 0.7)], (x0 + x, y0 + y + amp * f(x, z), z0 + z), ry(90 * g.random()), seg=4, color=base * g.uniform(0.8, 1.5), crease=80)
    return m


def drip(m, x0, x1, y, z, foot, step=0.4):
    """Watering line: a valve on a riser at x0 that comes out of the ground, an elbow, and a hose along the bed with drippers, pegged at x1."""
    m.lathe("steel_dark", [(0, foot), (0.05, foot), (0.05, foot + 0.02), (0.02, foot + 0.03)], (x0, 0, z), seg=12, crease=50)
    path = smooth_path([(x0, foot, z), (x0, y + 0.02, z), (x0 + 0.04, y + 0.07, z), (x0 + 0.12, y + 0.05, z), (x0 + 0.22, y + 0.008, z)], 3)
    m.tube("rubber", path, 0.011, 6)
    m.rod("steel_dark", (x0, foot + 0.22, z), (x0, foot + 0.30, z), 0.019, seg=8, caps=True)
    m.box("plastic", (0.018, 0.014, 0.075), (x0 - 0.024, foot + 0.26, z), bevel=0.004, color="#A83428")
    m.rod("rubber", (x0 + 0.22, y + 0.008, z), (x1, y + 0.008, z), 0.009, seg=6, caps=True)
    n = int((x1 - x0 - 0.3) / step)
    for i in range(n):
        x = x0 + 0.42 + step * i
        if x < x1 - 0.05:
            m.lathe("steel_dark", [(0, -0.014), (0.012, -0.014), (0.012, 0.012), (0, 0.016)], (x, y + 0.008, z), seg=5)
    return m


def fruit(m, kind, r, at, rng, color=None, seg=9, stalk=0.0, fine=None, lies=False):
    """One fruit hanging or lying with its middle at `at`: orange, apple, tomato, pear, plum or lemon.
    `lies` leaves out the underside of one among others in a crate."""
    c = _rgb(color or {"orange": "#D9812B", "apple": "#A83424", "tomato": "#B8321F", "pear": "#A9A44A", "plum": "#5B3150", "lemon": "#D9B83C"}[kind])
    prof = {"orange": [(0, -0.95), (0.55, -0.83), (0.93, -0.35), (0.95, 0.3), (0.55, 0.82), (0, 0.92)],
            "apple": [(0, -0.72), (0.35, -0.86), (0.82, -0.45), (1.0, 0.15), (0.72, 0.72), (0.28, 0.78), (0, 0.6)],
            "tomato": [(0, -0.78), (0.72, -0.6), (1.0, 0.0), (0.66, 0.62), (0, 0.6)],
            "pear": [(0, -0.9), (0.62, -0.75), (0.9, -0.15), (0.55, 0.65), (0.33, 1.15), (0, 1.35)],
            "plum": [(0, -1.0), (0.6, -0.75), (0.85, 0), (0.6, 0.75), (0, 1.0)],
            "lemon": [(0, -1.25), (0.2, -1.05), (0.75, -0.55), (0.82, 0.3), (0.25, 1.0), (0, 1.15)]}[kind]
    prof = np.array(prof) * r
    if FAR:
        prof, seg = prof[[0, len(prof) // 2, -1]] * [1.1, 1], 3
    elif seg < 7:           # small ones among leaves
        prof = prof[[0, 1, len(prof) // 2 + (len(prof) > 5), -1]] if kind != "tomato" else np.array([(0, -0.78), (0.86, -0.5), (0.94, 0.25), (0, 0.6)]) * r
    if lies:
        prof = prof[prof[:, 1] > -0.4 * r]
    q = Mesh().lathe("skin_fruit", prof, seg=seg, color=c, crease=85)
    if kind == "apple":     # a paler, greener cheek
        g = np.array([1.15, 2.2, 1.2])
        q.shade(lambda p: 1 + (g - 1) * np.clip(p[:, 1:2] / r * 0.6 + p[:, :1] / r * 0.4, 0, 1))
    top = prof[-1, 1]
    if stalk:
        limb(q, [(0, top - 0.004, 0), (0.003, top + stalk, 0)], 0.0035, 0.0025, 3, LEAF, "#5B5A2E")
    if kind == "tomato":
        a = np.arange(5) * 1.257
        o = np.column_stack([np.cos(a), np.full(5, -0.05), np.sin(a)])
        foliage(q if fine is None else fine, np.tile([0, top + 0.004, 0] if fine is None else np.add(at, (0, top + 0.004, 0)), (5, 1)), o, r * 1.05, rng, ("#4C7034",), "blade", 0.42, 0.35)
    return m.merge(q, at, ry(rng.random() * 360) @ rx(rng.normal(0, 9)))


# ---------------------------------------------------------------- trees
def trunk(m, pts, r0, r1, flare=0.7, seg=11, color=0.95):
    """Trunk along pts from under the ground, with root ridges where it meets the soil."""
    p = smooth_path(pts, 4)
    n = len(p) - 1
    ln = np.linalg.norm(p[-1] - p[0])

    def fn(u, v):
        i = min(int(u * n), n - 1)
        c = p[i] + (p[i + 1] - p[i]) * (u * n - i)
        a = v * 2 * math.pi
        k = math.exp(-u * ln / 0.17)
        r = (r0 + (r1 - r0) * u) * (1 + flare * k * (1 + 0.55 * math.cos(5 * a + 0.8)) + 0.05 * math.sin(3 * a + 5 * u))
        return c + np.array([math.cos(a) * r, 0, -math.sin(a) * r])
    if FAR:
        n, seg, p = 2, 6, p[[0, n // 3, n]]
    q = Mesh().sheet(BARK, fn, n, seg, color=lambda u, v: color * (0.82 + 0.3 * abs(math.sin(9 * v + 6 * u)) + 0.1 * u), both=False)
    for ps in q.parts.values():
        for pos, nrm, *_r in ps:       # normals must look outwards whichever way the sheet was wound
            c = np.repeat(np.array([p[min(i, n)] for i in range(n + 1)]), seg + 1, 0)
            s = np.einsum("ij,ij->i", nrm, pos - c) < 0
            nrm[s] *= -1
    return m.merge(q)


def tree(m, h, spread, seed, kind=None, colors=("#4F7234",), blobs=9, subs=6, twigs=3, per=8, leaf=0.265, width=0.7, fruits=18, fork=0.42, mound=0.42):
    """A tree whose leaves sit on twigs, twigs on branches and branches on the trunk, standing in a small mound of mulch."""
    g = np.random.default_rng(seed)
    f = h * fork
    lean = g.normal(0, 0.1, 2) * h / 4
    s = h / 5
    top = np.array([lean[0], f, lean[1]])
    trunk(m, [(0, -0.06, 0), (lean[0] * 0.15, f * 0.3, lean[1] * 0.4), (lean[0] * 0.7, f * 0.7, lean[1] * 0.6), top + [0, 0.12 * s, 0]], 0.125 * s, 0.085 * s)
    if mound:
        q = Mesh()
        q.sheet("clay", lambda u, v: ((0.02 + mound * u * (1 + 0.1 * math.sin(3 * v * 6.283))) * math.cos(v * 6.283), 0.07 * (1 - u ** 2) - 0.012,
                                      -(0.02 + mound * u * (1 + 0.1 * math.sin(3 * v * 6.283))) * math.sin(v * 6.283)), 1 if FAR else 4, 6 if FAR else 14,
                color=lambda u, v: _rgb(SOIL) * (0.8 + 0.35 * abs(math.sin(17 * v + 9 * u))), both=False)
        for ps in q.parts.values():
            for _, nrm, *_r in ps:
                nrm[nrm[:, 1] < 0] *= -1
        m.merge(q)
    A, D, S, F, tw = [], [], [], [], []
    mid = np.array([0, f + (h - f) * 0.45, 0])
    for i in range(blobs):
        a, u = 2.4 * i + 0.6 * g.random(), (i + 0.5) / blobs
        rr = spread * (0.28 + 0.5 * math.sin(math.pi * (0.25 + 0.6 * u)))
        c = np.array([math.cos(a) * rr, f + (h - f) * (0.16 + 0.66 * u), math.sin(a) * rr])
        if i in (blobs - 2, blobs - 3):
            c[[0, 2]] *= 0.5
        if i == blobs - 1:      # one leader fills the top
            c = np.array([lean[0], h - spread * 0.42, lean[1]])
        r = spread * g.uniform(0.42, 0.56)
        j = top + [0, 0.1 * s * (i % 3) - 0.08 * s, 0]
        path = smooth_path([j, (j * 0.55 + c * 0.45) + [0, 0.1 * s, 0], c], 3)
        limb(m, path, 0.055 * s, 0.018 * s, 6, color=0.9)
        for k in range(subs):
            o = g.normal(0, 1, 3) + (c - mid) / np.linalg.norm(c - mid) * 0.9
            o /= np.linalg.norm(o)
            b0 = path[[-1, -1, -2, -2, -3, -4][k % 6]]
            e = c + o * [1, 0.72, 1] * r * g.uniform(0.6, 0.85)
            e[1] = max(e[1], f * 0.95)
            limb(m, [b0, e], 0.019 * s, 0.009 * s, 4, color=0.9)
            for w in range(twigs):
                q = o + g.normal(0, 0.75, 3) + [0, 0.1, 0]
                q /= np.linalg.norm(q)
                st = b0 + (e - b0) * (0.2 + 0.8 * (w + 1) / twigs)
                en = st + q * r * 0.46
                tw.append((st, en))
                x = np.linspace(0.15, 1, per)[:, None]
                side = np.cross(q, [0, 1, 0.1])
                side /= np.linalg.norm(side)
                alt = np.where(np.arange(per) % 2, 1, -1)[:, None]
                A.append(st + (en - st) * x)
                D.append(q * 0.75 + side * alt * (1.05 - 0.6 * x) + [0, 0.1, 0])
                S.append(np.clip(0.62 + 0.5 * (np.linalg.norm((A[-1] - mid) / [spread, h - f, spread], axis=1)), 0.55, 1.1))
                F.append((st + en) / 2)
    if not FAR:
        stalks(m, *np.swapaxes(np.array(tw), 0, 1), 0.007 * s, "#6B6A42")
    foliage(m, np.vstack(A), np.vstack(D), leaf, g, colors, "oval", width, 0.26, 0.22, np.concatenate(S))
    if kind:
        F = np.array(F)
        out = np.linalg.norm((F - mid)[:, [0, 2]], axis=1)
        pick = g.permutation(np.argsort(-out)[:fruits * 2])[:fruits]
        for p in F[pick]:
            r = {"orange": 0.043, "apple": 0.041}[kind] * g.uniform(0.85, 1.1)
            col = {"orange": ("#D9812B", "#CF7A22", "#C99A35"), "apple": ("#A83424", "#B4452C", "#9A8F3C")}[kind][g.integers(3)]
            fruit(m, kind, r, p - [0, r + 0.05, 0], g, col, 7, 0.055)
    m.collide((0.36 * max(s, 0.8), f, 0.36 * max(s, 0.8)), (0, f / 2, 0))
    return m


def dead_tree(m, h=3.8, seed=67, color=0.75):
    g = np.random.default_rng(seed)
    trunk(m, [(0, -0.05, 0), (0.04, 0.8, 0.02), (-0.05, 1.7, 0.03), (0.02, 2.5, 0)], 0.17, 0.09, color=color)
    for i in range(9):
        a, y = 2.4 * i, 1.35 + 0.13 * i
        d = np.array([math.cos(a), 0.0, math.sin(a)])
        q = np.array([0, y + 0.8, 0]) + d * (1.0 - 0.05 * i)
        e = q + d * 0.8 + [0, g.uniform(0.2, 0.9), 0]
        p = smooth_path([(0, y, 0), q, e], 4)
        limb(m, p, 0.06, 0.012, 6, color=color)
        for _ in range(5):
            k = g.integers(3, len(p))
            t = p[k] + g.normal(0, 0.28, 3) + d * 0.2 + [0, 0.3, 0]
            limb(m, [p[k], (p[k] + t) / 2 + g.normal(0, 0.04, 3), t], 0.013, 0.004, 4, color=color)
            limb(m, [(p[k] + t) / 2, t + g.normal(0, 0.16, 3)], 0.007, 0.003, 3, color=color)
    m.collide((0.4, 2.4, 0.4), (0, 1.2, 0))
    return m


def tree_ring(m, r, h, at=(0, 0, 0), mat="brick", cap="timber", seed=0, seg=28):
    """Round raised bed for one tree: a wall, a seat-wide capping and earth. Stand the tree `h - 0.04` above `at`."""
    at = np.asarray(at, float)
    m.lathe(mat, [(r, 0), (r, h - 0.03)], at, seg=seg)
    m.lathe(cap, [(r - 0.16, h - 0.08), (r - 0.16, h), (r + 0.03, h), (r + 0.03, h - 0.045), (r, h - 0.045)][::-1], at, seg=seg)
    g = np.random.default_rng(seed)
    m.sheet("clay", lambda u, v: at + [(r - 0.15) * u * math.cos(6.2832 * v), h - 0.06 + 0.02 * math.sin(9 * u + 12 * v) * u * (1 - u), (r - 0.15) * u * math.sin(6.2832 * v)],
            4, seg, color=lambda u, v: _rgb(SOIL) * (0.85 + 0.3 * abs(math.sin(31 * v + 7 * u))), both=False)
    for ps in m.parts["clay"][-1:]:
        ps[1][ps[1][:, 1] < 0] *= -1
    n = int(26 * r)
    a, d = g.random(n) * 6.28, (r - 0.22) * np.sqrt(g.uniform(0.15, 1, n))
    o = at + np.column_stack([d * np.cos(a), np.full(n, h - 0.06), d * np.sin(a)])
    tuft(m, o, 0.2, g, 9)
    for k in range(8):
        q = ry(45 * k)
        m.collide((2 * r * math.tan(math.pi / 8), h, 0.2), at + q @ np.array([0, h / 2, r - 0.1]), q)
    m.collide((1.4 * r, h, 1.4 * r), at + [0, h / 2 - 0.02, 0])
    return m


# ---------------------------------------------------------------- small plants
GREEN = ("#5E8A3A", "#4C7A34", "#759C48", "#4B7434")


def tuft(m, o, size, g, n=8, colors=GREEN, width=0.09, spread=0.5, droop=0.35):
    """Clumps of strap leaves, one clump per row of `o`."""
    o = np.repeat(np.asarray(o, float).reshape(-1, 3), n, 0)
    a = g.random(len(o)) * 6.28
    k = spread * g.uniform(0.2, 1.3, len(o))
    foliage(m, o, np.column_stack([np.cos(a) * k, np.ones(len(o)), np.sin(a) * k]), size, g, colors, "strap", width, droop)
    return m


def rosette(m, o, n, size, g, colors, shape, width, lo, hi, droop=0.08, inner=0.55, rise=0.0, clear=0.02):
    """Leaves in a spiral round each point of `o`: flat outer leaves first, upright small ones inside. They start `clear` metres out."""
    for p in np.asarray(o, float).reshape(-1, 3):
        a = np.arange(n) * 2.4 + g.random() * 6
        t = np.linspace(0, 1, n)
        e = lo + (hi - lo) * t
        d = np.column_stack([np.cos(a) * np.cos(e), np.sin(e), np.sin(a) * np.cos(e)])
        face = np.column_stack([-np.cos(a) * np.sin(e), np.cos(e), -np.sin(a) * np.sin(e)]) + [0, 0.05, 0]
        foliage(m, p + (d * [0.02, 0, 0.02] if clear == 0.02 else np.column_stack([np.cos(a), 0 * a, np.sin(a)]) * clear) + np.outer(t, [0, rise, 0]), d, size * (1 - (1 - inner) * t), g, colors, shape, width, droop, 0.06, 0.8 + 0.35 * t, face=face)
    return m


def flowers(m, o, g, colors, h=0.2, r=0.035, petals=5):
    """Single flowers on stalks from each point of `o`: petals round a raised eye, and two leaves up the stalk."""
    for p in np.asarray(o, float).reshape(-1, 3):
        t = p + [g.normal(0, 0.035), h * g.uniform(0.75, 1.25), g.normal(0, 0.035)]
        limb(m, [p, (p + t) / 2 + [g.normal(0, 0.008), 0, 0], t], 0.0035, 0.0022, 3, LEAF, "#5C7A38")
        a = np.arange(petals) * 6.2832 / petals + g.random()
        d = np.column_stack([np.cos(a), np.full(petals, 0.28), np.sin(a)])
        c = colors[g.integers(len(colors))]
        foliage(m, np.tile(t, (petals, 1)), d, r, g, (c,), "oval", 0.95, 0.1, 0.03, vary=0.06, rib=0.85, soft=0)
        m.lathe(LEAF, [(r * 0.27, -0.002), (r * 0.22, r * 0.16), (0, r * 0.22)], t, seg=6, color="#B98A2E", crease=80)
        b = g.random() * 6.28
        foliage(m, [p + (t - p) * 0.35, p + (t - p) * 0.6], [(math.cos(b), 0.5, math.sin(b)), (-math.cos(b), 0.6, -math.sin(b))], 0.075, g, GREEN, "oval", 0.42, 0.2)
    return m


def fern(m, at, size, g, fronds=13, colors=("#4C7A34", "#5E8A3A", "#3F6A30"), pairs=12):
    """Arching fronds with paired leaflets, from one crown."""
    at = np.asarray(at, float)
    for i in range(fronds):
        a, l = 2.4 * i + 0.3 * g.random(), size * g.uniform(0.75, 1.1)
        k = 0.45 + 0.75 * (i / fronds)
        d, s = np.array([math.cos(a), 0, math.sin(a)]), np.array([-math.sin(a), 0, math.cos(a)])
        t = np.linspace(0, 1, pairs + 1)[:, None]
        p = at + d * l * t * k * (1 - 0.1 * t) + np.array([0, 1.0, 0]) * l * (1.25 * t - (0.55 + 0.45 * k) * t * t) * (1.15 - 0.45 * k)
        limb(m, p[::3] if pairs % 3 == 0 else p, 0.006, 0.0015, 3, LEAF, "#6B7A3A")
        q, u = p[1:], t[1:, 0]
        w = l * 0.24 * np.sin(np.pi * np.minimum(0.18 + 0.86 * u, 1)) + 0.012
        tan = np.gradient(q, axis=0)
        tan /= np.linalg.norm(tan, axis=1, keepdims=True)
        for e in (-1, 1):
            foliage(m, q, s * e + tan * 0.45, w, g, colors, "strap", 0.3, 0.12, 0.05, 0.75 + 0.3 * u, face=np.cross(s, tan) * np.where(np.cross(s, tan)[:, 1:2] < 0, -1, 1))
    return m


# ---------------------------------------------------------------- crops
def bed_frame(m, L, W, H, g, fine=None):
    """Planked bed with corner irons, screws and grain running the right way. Returns the inside size."""
    fine = fine or m
    for s in (-1, 1):
        for y in (0.123, 0.363):
            m.box("timber", (L, 0.235, 0.045), (0, y, s * (W / 2 - 0.0225)), bevel=0 if FAR else 0.008, color=0.85 + 0.2 * g.random())
            m.box("timber", (W - 0.092, 0.235, 0.045), (s * (L / 2 - 0.0225), y, 0), ry(90), bevel=0 if FAR else 0.008, color=0.8 + 0.2 * g.random())
        if FAR:
            continue
        for x in (-L / 2 + 0.06, 0, L / 2 - 0.06):
            m.box("steel_dark", (0.075, H - 0.02, 0.008), (x, H / 2 - 0.01, s * (W / 2 + 0.004)), bevel=0, skip="-z" if s > 0 else "+z")
            for y in (0.06, 0.18, 0.30, 0.42):
                fine.lathe("steel_dark", [(0.009, 0), (0.008, 0.004), (0, 0.005)], (x, y, s * (W / 2 + 0.008)), rx(90 * s), seg=6, color=2.2)
    return L - 0.09, W - 0.09


def crop(m, kind, L, W, y, g, fine=None):
    """Plants of one kind over a bed L by W with its earth at height y. Parts too small to see from a few metres go to `fine`."""
    fine = m if fine is None else fine
    X = lambda n, e=0.28: np.linspace(-L / 2 + e, L / 2 - e, n)
    if kind == "lettuce":
        for r, z in enumerate((-0.35, 0, 0.35)):
            o = [(x + g.normal(0, 0.015) + 0.07 * (r % 2), y - 0.01, z + g.normal(0, 0.015)) for x in X(14)]
            c = ("#8FB04E", "#A4BF5E", "#7C9F43") if r != 1 else ("#6E4A44", "#7D8A46", "#855048")
            rosette(m, o, 9, 0.225, g, c, "ruffle", 1.0, 0.3, 1.3, 0.1)
    elif kind == "cabbage":
        for r, z in enumerate((-0.26, 0.26)):
            o = np.array([(x + g.normal(0, 0.02) + 0.1 * r, y - 0.01, z + g.normal(0, 0.015)) for x in X(11, 0.32)])
            rosette(m, o, 7, 0.33, g, ("#7F9C86", "#6C8C78", "#88A488"), "cup", 0.9, 0.24, 0.5, 0.1, 0.8, clear=0.05)
            for p in o:
                k = g.uniform(0.9, 1.12)
                m.lathe(LEAF, np.array([(0.105, 0.06), (0.118, 0.125), (0.08, 0.205), (0, 0.232)]) * k, p, seg=5 if FAR else 9, color="#9DB58E", crease=85)
                rosette(m, p + [0, 0.0, 0], 5, 0.215 * k, g, ("#8FAA8C", "#9DB58E"), "cup", 0.95, 1.0, 1.25, -0.03, 1.0, clear=0.118 * k)
    elif kind == "chard":
        for r, z in enumerate((-0.27, 0.27)):
            for i, x in enumerate(X(12)):
                o = np.array([x + 0.1 * r + g.normal(0, 0.015), y - 0.01, z])
                n = 8
                a, e = np.arange(n) * 2.4 + g.random() * 6, np.linspace(0.62, 1.4, n)
                d = np.column_stack([np.cos(a) * np.cos(e), np.sin(e), np.sin(a) * np.cos(e)])
                stem = ("#A82A38", "#C08A2E", "#B5445A")[(i // 3 + r) % 3]
                ln = g.uniform(0.15, 0.21, n)
                b = o + np.column_stack([np.cos(a), 0 * a, np.sin(a)]) * 0.018
                for k in range(n):
                    limb(m, [b[k], b[k] + d[k] * ln[k]], 0.009, 0.006, 3 if k < 6 else 4, LEAF, stem)
                face = np.column_stack([-np.cos(a) * np.sin(e), np.cos(e), -np.sin(a) * np.sin(e)]) + [0, 0.15, 0]
                foliage(m, b + d * (ln * 0.96)[:, None], d + [0, -0.12, 0], 0.27, g, ("#3F6A34", "#4C7A3A", "#355C2E"), "chard", 0.74, 0.3, 0.07, face=face, rib=1.25, vein=stem)
    elif kind in ("tomato", "bean"):
        hg = 1.72 if kind == "tomato" else 1.95
        for x in (-L / 2 + 0.06, L / 2 - 0.06):
            stick(m, "timber_pale", (x, y - 0.25, 0), (x, y + hg + 0.09, 0), 0.05, bevel=0.006)
            stick(m, "timber_pale", (x, y - 0.1, 0.3), (x, y + 0.9, 0.01), 0.03, bevel=0.004)
        stick(m, "timber_pale", (-L / 2 + 0.03, y + hg + 0.07, 0), (L / 2 - 0.03, y + hg + 0.07, 0), 0.045, bevel=0.006)
        n = 11
        for i, x in enumerate(X(n, 0.32)):
            z = 0.02 * (-1) ** i
            if kind == "tomato":    # one stem wound up a string
                fine.rod("paper", (x, y, z), (x, y + hg + 0.05, 0), 0.0022, seg=3, color="#CDBf9A".upper())
            else:                   # one bamboo cane
                m.rod("timber_pale", (x, y - 0.1, z), (x, y + hg + 0.05, 0), 0.0085, seg=3 if FAR else 5, color="#E0C98A")
                fine.rod("paper", (x, y + hg + 0.03, -0.026), (x, y + hg + 0.03, 0.026), 0.012, seg=5, color="#CDBF9A")
            top = hg * g.uniform(0.84, 0.97)
            t = np.linspace(0, 1, 8 if kind == "tomato" else 10)
            w = 2.2 * 6.28 * t + g.random() * 6
            rr = 0.022 if kind == "tomato" else 0.016
            st = np.column_stack([x + rr * np.cos(w), y - 0.02 + top * t, z * (1 - t) + rr * np.sin(w)])
            limb(m, st, 0.0105 if kind == "tomato" else 0.006, 0.004, 3, LEAF, "#647F40")
            k = 12 if kind == "tomato" else 24
            f = np.linspace(0.07, 1, k)
            p = np.column_stack([np.interp(f, t, st[:, j]) for j in range(3)])
            a = np.arange(k) * 2.4 + g.random() * 6
            ln = (0.24 if kind == "tomato" else 0.15) * (1.1 - 0.55 * f) * g.uniform(0.85, 1.15, k)
            d = np.column_stack([np.cos(a) * 0.8, np.full(k, 0.34), np.sin(a)])
            d /= np.linalg.norm(d, axis=1, keepdims=True)
            side = np.column_stack([-np.sin(a), 0 * a, np.cos(a)])
            e = p + d * ln[:, None] - [0, 0.02, 0]
            stalks(fine, p, e, 0.004, "#647F40")
            sz = np.where(f > 0.9, 0.6, 1.0)
            c = GREEN if kind == "tomato" else ("#6B9440", "#5E8A3A", "#7DA24E")
            if kind == "tomato":
                foliage(m, e, d + [0, -0.35, 0], 0.225 * sz, g, c, "oval", 0.68, 0.28, 0.08)
                for s in (-1, 1):
                    foliage(m, p + (e - p) * 0.9, d * 0.5 + side * s, 0.18 * sz, g, c, "oval", 0.64, 0.25, 0.08)
                    foliage(m, p + (e - p) * 0.5, d * 0.35 + side * s, 0.14 * sz, g, c, "oval", 0.64, 0.25, 0.08, 0.85)
            else:
                foliage(m, e, d + [0, -0.55, 0], 0.185 * sz, g, c, "oval", 0.86, 0.25, 0.08)
                for s in (-1, 1):
                    foliage(m, e, d * 0.25 + side * s + [0, -0.3, 0], 0.16 * sz, g, c, "oval", 0.88, 0.25, 0.08)
            if kind == "tomato":
                for q in range(3):      # trusses: ripe at the bottom, green at the top
                    b = np.array([np.interp(0.16 + 0.24 * q, t, st[:, j]) for j in range(3)])
                    s = (-1) ** (q + i)
                    tip = b + [g.normal(0, 0.05), -0.05, 0.15 * s]
                    limb(m, [b, tip], 0.004, 0.0025, 3, LEAF, "#647F40")
                    for v in range(3 - (q > 0)):
                        r = g.uniform(0.028, 0.038)
                        col = (("#B8321F", "#A92B1C"), ("#C8502A", "#B8321F"), ("#8FA03C", "#A3A040"))[q][g.integers(2)]
                        fruit(m, "tomato", r, tip + [0.038 * (v - 0.8), -0.028 - 0.026 * v, 0.02 * s * (v - 1)], g, col, 5, 0, fine)
            else:
                for q in range(6):
                    b = p[g.integers(3, k - 2)]
                    s = g.choice((-1, 1))
                    foliage(m, [b + [0.01, -0.01, 0.02 * s], b + [-0.01, -0.01, 0.024 * s]], (0.05, -1, 0.35 * s), 0.17, g, ("#88A850", "#7FA04A"), "strap", 0.09, 0.05, 0.12, rib=1.15)
    elif kind == "wheat":
        n = 500
        i = np.arange(n)
        big = 1.0
        o = np.column_stack([-L / 2 + 0.06 + (L - 0.12) * ((i * 0.61803) % 1), np.full(n, y - 0.01), -W / 2 + 0.06 + (W - 0.12) * ((i + 0.5) / n)]) + g.normal(0, 0.012, (n, 3)) * [1, 0, 1]
        h = g.uniform(0.66, 0.84, n)
        d = np.column_stack([g.normal(0.05, 0.05, n), np.ones(n), g.normal(0, 0.05, n)])
        if FAR:         # every other stalk, twice as thick
            n, i, o, h, d, big = n // 2, i[::2], o[::2], h[::2], d[::2], 1.9
        top = o + d * h[:, None]
        gold = ("#B99B55", "#A98C4A", "#C6AC68", "#A3904E")
        for _ in range(1):          # the straw: one sliver each, turned every way
            f = np.column_stack([np.cos(i * 2.4), 0 * d[:, 0], np.sin(i * 2.4)])
            sd = np.cross(d, f)
            sd /= np.linalg.norm(sd, axis=1, keepdims=True)
            P = np.stack([o - sd * 0.0048 * big, o + sd * 0.0048 * big, top + sd * 0.0034 * big, top - sd * 0.0034 * big], 1).reshape(-1, 3)
            m.add(LEAF, P, np.repeat(np.cross(sd, d) + [0, 0.5, 0], 4, 0), np.zeros((4 * n, 2)), (np.arange(n)[:, None, None] * 4 + np.array([(0, 1, 2), (0, 2, 3)])).reshape(-1, 3),
                  np.clip(np.repeat(_rgb("#B99C58") * g.uniform(0.75, 1.15, (n, 1)), 4, 0) * np.tile([0.5, 0.5, 1.15, 1.15], n)[:, None], 0, 1))
        ln = g.uniform(0.105, 0.14, n)[:, None]
        a = d + np.column_stack([g.normal(0.35, 0.2, n), np.zeros(n), g.normal(0, 0.25, n)])     # the ear nods
        a /= np.linalg.norm(a, axis=1, keepdims=True)
        s1 = np.cross(a, [0.3, 0.1, 1.0])
        s1 /= np.linalg.norm(s1, axis=1, keepdims=True)
        s2 = np.cross(a, s1)
        ring = [s1 * math.cos(t) + s2 * math.sin(t) for t in (0, 2.094, 4.189)]
        b0 = top - a * 0.006
        P = np.stack([b0] + [b0 + a * ln * 0.38 + r * 0.0135 * big for r in ring] + [b0 + a * ln], 1)
        N = np.stack([-a] + ring + [a], 1)
        T = np.array([(0, 1, 2), (0, 2, 3), (0, 3, 1), (4, 1, 2), (4, 2, 3), (4, 3, 1)][3 if FAR else 0:])
        col = np.array([_rgb(c) for c in gold])[g.integers(4, size=n)] * g.uniform(0.9, 1.25, (n, 1))
        m.add(LEAF, P.reshape(-1, 3), N.reshape(-1, 3), np.zeros((5 * n, 2)), (np.arange(n)[:, None, None] * 5 + T).reshape(-1, 3), np.clip(np.repeat(col, 5, 0) * np.tile([0.7, 1, 0.78, 0.9, 1.2], n)[:, None], 0, 1))
        for r in ring[:1]:              # beard
            foliage(fine, b0 + a * ln * 0.45, a + r * 0.22, 0.12, g, gold, "blade", 0.02, 0.02, 0.04, rib=1)
        for q, l in ((0.3, 0.34), (0.55, 0.3)):
            foliage(m, o + d * (h * q)[:, None], d * 0.6 + g.normal(0, 0.5, (n, 3)), l, g, ("#A3904E", "#B09A58", "#8F8A4A"), "blade", 0.075, 0.5)
    elif kind == "berry":
        for r, z in enumerate((-0.27, 0.27)):
            for x in X(13):
                o = np.array([x + 0.12 * r + g.normal(0, 0.015), y, z + g.normal(0, 0.015)])
                m.lathe("clay", [(0.045, -0.04), (0.02, 0.01), (0, 0.014)], o, seg=5, color="#5A4030")
                n = 9
                a, e = np.arange(n) * 2.4 + g.random() * 6, np.linspace(0.4, 1.2, n)
                d = np.column_stack([np.cos(a) * np.cos(e), np.sin(e), np.sin(a) * np.cos(e)])
                t = o + d * g.uniform(0.13, 0.19, n)[:, None]
                stalks(fine, np.tile(o, (n, 1)), t, 0.0035, "#7A8A44")
                h, s = np.column_stack([np.cos(a), 0 * a + 0.1, np.sin(a)]), np.column_stack([-np.sin(a), 0 * a + 0.12, np.cos(a)])
                foliage(m, t, h, 0.14, g, GREEN, "oval", 0.85, 0.18, 0.06)
                for k in (-1, 1):
                    foliage(m, t, h * 0.2 + s * k, 0.122, g, GREEN, "oval", 0.85, 0.18, 0.06)
                for k in range(0 if FAR else 3):
                    b = g.random() * 6.28
                    q = o + np.array([math.cos(b) * 0.2, 0.035, math.sin(b) * 0.2])
                    w = (o + q) / 2 + [0, 0.075, 0]
                    stalks(fine, [o + [0, 0.006, 0], w], [w, q + [0, 0.012, 0]], 0.0028, "#7A8A44")
                    if k:
                        m.lathe("skin_fruit", [(0, -0.028), (0.0145, -0.01), (0.0145, 0.009), (0, 0.015)], q, rx(g.normal(0, 12)), seg=4 if FAR else 6, color=("#B5262C", "#A8232A", "#C9604A")[g.integers(3)], crease=85)
                        aa = np.arange(5) * 1.257
                        foliage(fine, np.tile(q + [0, 0.015, 0], (5, 1)), np.column_stack([np.cos(aa), 0 * aa, np.sin(aa)]), 0.018, g, ("#6B8F40",), "blade", 0.5, 0.2)
                    else:
                        aa = np.arange(5) * 1.257
                        foliage(fine, np.tile(q + [0, 0.02, 0], (5, 1)), np.column_stack([np.cos(aa), 0 * aa + 0.25, np.sin(aa)]), 0.016, g, ("#E8E4D6",), "strap", 1.0, 0.05, vary=0.03, rib=1.0)
    return m


def seedlings(m, w, d, at, g, nx=5, nz=3, colors=("#7FA04A", "#6B9440", "#8FB04E"), size=0.045):
    """Black nursery tray divided into cells, each with a plug of earth and a seedling."""
    at = np.asarray(at, float)
    m.box("plastic", (w, 0.006, d), at + [0, 0.003, 0], bevel=0, color="#1E2022")
    for s in (-1, 1):
        m.box("plastic", (w, 0.055, 0.006), at + [0, 0.0275, s * (d / 2 - 0.003)], bevel=0.002, color="#1E2022")
        m.box("plastic", (0.006, 0.055, d), at + [s * (w / 2 - 0.003), 0.0275, 0], bevel=0.002, color="#1E2022")
    for i in range(1, nx):
        m.box("plastic", (0.005, 0.048, d - 0.01), at + [-w / 2 + w * i / nx, 0.026, 0], bevel=0, color="#1E2022")
    for i in range(1, nz):
        m.box("plastic", (w - 0.01, 0.048, 0.005), at + [0, 0.026, -d / 2 + d * i / nz], bevel=0, color="#1E2022")
    soil(m, w - 0.012, d - 0.012, 0.038, int(g.integers(999)), at, 14, 8, 0.004, 0)
    for i in range(nx):
        for j in range(nz):
            o = at + [-w / 2 + w * (i + 0.5) / nx, 0.036, -d / 2 + d * (j + 0.5) / nz]
            h = g.uniform(0.03, 0.06)
            t = o + [g.normal(0, 0.004), h, g.normal(0, 0.004)]
            limb(m, [o, t], 0.0022, 0.0016, 3, LEAF, "#9DB068")
            for lv, k in ((1.0, 2), (0.55, 2)):
                a = g.random() * 3 + np.array([0, 3.1416])
                foliage(m, np.tile(o + (t - o) * lv, (2, 1)), np.column_stack([np.cos(a), np.full(2, 0.5 if lv == 1 else 0.2), np.sin(a)]), size * (0.8 if lv < 1 else 1), g, colors, "oval", 0.6, 0.15)
    return m


# ---------------------------------------------------------------- pots, crates and shop goods
@put
def clay_pot(m, r=0.09, h=0.16, plant=None, seed=0):
    """Clay pot with a rolled rim and a saucer. plant: None (empty), "herb", "flower" or "fern"."""
    g = np.random.default_rng(seed)
    c = ("#B06A48", "#A86044", "#BA7A56")[seed % 3]
    m.lathe("clay", [(0, 0), (r * 1.1, 0), (r * 1.25, 0.018), (r * 1.2, 0.02), (r * 1.05, 0.008), (0, 0.008)], seg=14, color=c, crease=50)
    m.lathe("clay", [(0, 0.008), (r * 0.7, 0.008), (r * 0.95, h * 0.76), (r * 1.06, h * 0.77), (r * 1.1, h * 0.98), (r * 1.04, h), (r * 0.95, h * 0.96), (r * 0.9, h * 0.86)], seg=16, color=c, crease=50)
    m.lathe("clay", [(r * 0.92, h * 0.87), (r * 0.5, h * 0.9), (0, h * 0.91)], seg=14, color=SOIL, crease=80)
    if plant == "herb":
        n = 60
        a, k = g.random(n) * 6.28, np.sqrt(g.random(n))
        for i in range(9):
            b = 2.4 * i
            t = np.array([math.cos(b) * r * 1.1, h + r * g.uniform(1.0, 1.9), math.sin(b) * r * 1.1])
            limb(m, [(t[0] * 0.3, h * 0.88, t[2] * 0.3), t], 0.0025, 0.0015, 3, LEAF, "#6B7A3A")
            f = np.linspace(0.3, 1, 7)[:, None]
            p = np.array([t[0] * 0.3, h * 0.88, t[2] * 0.3]) * (1 - f) + t * f
            aa = np.arange(7) * 2.4
            foliage(m, p, np.column_stack([np.cos(aa), np.full(7, 0.5), np.sin(aa)]), r * 0.62, g, GREEN, "oval", 0.62, 0.15)
    elif plant == "flower":
        o = [(math.cos(2.4 * i) * r * 0.09 * i ** 0.5 * 2.2, h * 0.88, math.sin(2.4 * i) * r * 0.09 * i ** 0.5 * 2.2) for i in range(9)]
        flowers(m, o, g, (("#D9A53A", "#D8CDBA"), ("#B5503C", "#D8CDBA"), ("#8A5B8E", "#D9A53A"))[seed % 3], r * 1.9, r * 0.36)
        rosette(m, (0, h * 0.88, 0), 9, r * 1.4, g, GREEN, "strap", 0.4, 0.4, 1.0)
    elif plant == "fern":
        fern(m, (0, h * 0.88, 0), r * 4.2, g)


@put
def goods_jar(m, color, label="", h=0.17, r=0.05, lid="#B58A5C"):
    """Shop jar, light enough for a shelf of them: glossy filling behind glass, cork or tin lid, printed label."""
    m.lathe("enamel", [(r * 0.94, 0), (r, 0.007), (r, h * 0.78), (r * 0.82, h * 0.9)], seg=10, color=color, crease=50)
    m.lathe("enamel", [(r * 1.002, h * 0.66), (r * 1.03, h * 0.78), (r * 0.85, h * 0.92)], seg=10, color="#D3DCD8", crease=60)
    m.lathe("plastic", [(r * 0.84, h * 0.9), (r * 0.88, h * 0.91), (r * 0.88, h), (0, h)], seg=10, color=lid, crease=40)
    w = 0.85
    m.sheet("paper", lambda u, v: ((r + 0.0012) * math.sin((u - 0.5) * 2 * w), h * (0.2 + 0.36 * v), (r + 0.0012) * math.cos((u - 0.5) * 2 * w)), 6, 1, color="#E9E0C9", both=False)
    if label:
        s = min(0.02, 0.066 / len(label) / 0.5)
        print_label(m, "plastic", label, s, (0, h * 0.38 - s / 2, r + 0.0022), color=INK)


@put
def bottle(m, color="#3E5A34", label="", h=0.27, r=0.036):
    m.lathe("enamel", [(r * 0.92, 0), (r, 0.006), (r, h * 0.6), (r * 0.75, h * 0.7), (r * 0.36, h * 0.8), (r * 0.34, h * 0.94), (r * 0.42, h * 0.95), (r * 0.42, h * 0.975), (r * 0.29, h * 0.98)], seg=10, color=color, crease=40)
    m.lathe("plastic", [(r * 0.29, h * 0.97), (r * 0.27, h * 1.01), (0, h * 1.012)], seg=8, color="#A98A62")
    m.sheet("paper", lambda u, v: ((r + 0.001) * math.sin((u - 0.5) * 1.9), h * (0.16 + 0.3 * v), (r + 0.001) * math.cos((u - 0.5) * 1.9)), 6, 1, color="#E4DAC2", both=False)
    if label:
        s = min(0.018, 0.05 / len(label) / 0.5)
        print_label(m, "plastic", label, s, (0, h * 0.31 - s / 2, r + 0.0018), color=INK)


@put
def loaf(m, l=0.24, color="#B07A42"):
    """Round-ended loaf with slashes in the crust."""
    f = lambda u, v: np.array([l / 2 * math.cos(math.pi * u), 0.052 * max(math.sin(math.pi * u), 0) ** 0.55 * (1 + 0.92 * math.sin(math.pi * v)) - 0.006 * (v in (0, 1)),
                               0.058 * max(math.sin(math.pi * u), 0) ** 0.55 * math.cos(math.pi * v)]) * [1, 1 if 0 < v < 1 else 0, 1]
    m.sheet("paper", f, 12, 6, color=lambda u, v: _rgb(color) * (0.75 + 0.6 * abs(v - 0.5) if int(u * 12) % 3 else 1.55 - abs(v - 0.5) * 1.6), both=False)
    for ps in m.parts["paper"][-1:]:
        s = np.einsum("ij,ij->i", ps[1], ps[0] - [0, 0.03, 0]) < 0
        ps[1][s] *= -1


@put
def sack(m, w=0.4, h=0.5, d=0.28, color="#B59A6E", label="", seed=0, tied=True):
    """Full cloth sack standing up, slumped, with its neck tied by cord."""
    q = np.random.default_rng(seed).random(4) * 6.28
    prof = [(0.82, 0), (1.0, 0.06), (1.05, 0.3), (0.98, 0.6), (0.72, 0.8), (0.24, 0.9), (0.2, 0.94), (0.38, 1.04), (0.3, 1.05)]
    if not tied:
        prof = prof[:4] + [(0.93, 0.8), (0.97, 0.88), (0.99, 0.84), (0.9, 0.78), (0.8, 0.72)]
    n = len(prof) - 1

    def fn(u, v):
        r, y = prof[int(round(u * n))]
        a = v * 2 * math.pi
        k = 1 + 0.05 * math.sin(3 * a + q[0] + 4 * u) + 0.12 * math.sin(9 * a + q[1]) * max(0, u - 0.55) * tied
        sq = 1 / max(abs(math.cos(a)) ** 3 + abs(math.sin(a)) ** 3, 0.4) ** 0.33
        return (w / 2 * r * k * sq * math.cos(a), h * y * (1 + 0.02 * math.sin(2 * a + q[2])), -d / 2 * r * k * sq * math.sin(a))
    m.sheet("linen", fn, n, 20, color=color, both=False)
    for ps in m.parts["linen"][-1:]:
        s = np.einsum("ij,ij->i", ps[1], (ps[0] - [0, h * 0.45, 0]) * [1, 0.3, 1]) < 0
        ps[1][s] *= -1
    if tied:
        m.lathe("timber_pale", [(0.105 * w, h * 0.905), (0.125 * w, h * 0.92), (0.105 * w, h * 0.935)], seg=12, crease=80)
    if label:
        s = min(h * 0.16, w * 0.62 / len(label) / 0.52)
        ink = Mesh()
        print_label(ink, "plastic", label, s, (0, h * 0.36, 0), color="#3A4A32")
        for ps in ink.parts.values():       # laid on the bulge of the cloth
            for v, *_r in ps:
                v[:, 2] = d / 2 * np.interp(v[:, 1] / h, [p[1] for p in prof[:5]], [p[0] for p in prof[:5]]) * 1.05 * (1 - np.abs(np.clip(v[:, 0] / (w / 2 * 1.05), -1, 1)) ** 3) ** 0.333 + 0.003
        m.merge(ink)


@put
def fruit_crate(m, kinds=("apple",), w=0.6, d=0.4, h=0.2, seed=0, rows=(6, 4), r=0.043):
    """Slatted crate with corner posts, packed with fruit in rows, some with a leaf on."""
    g = np.random.default_rng(seed)
    for s in (-1, 1):
        for y in (0.045, 0.14):
            m.box("timber_pale", (w, 0.075, 0.01), (0, y, s * (d / 2 - 0.005)), bevel=0, color=0.85 + 0.25 * g.random())
            m.box("timber_pale", (d - 0.022, 0.075, 0.01), (s * (w / 2 - 0.005), y, 0), ry(90), bevel=0, color=0.85 + 0.25 * g.random())
        for e in (-1, 1):
            stick(m, "timber_pale", (s * (w / 2 - 0.022), 0.0, e * (d / 2 - 0.022)), (s * (w / 2 - 0.022), h + 0.01, e * (d / 2 - 0.022)), 0.022, bevel=0, color=0.8)
    for i in range(4):
        m.box("timber_pale", (w - 0.02, 0.008, d / 4 - 0.012), (0, 0.012, -d / 2 + d * (i + 0.5) / 4), bevel=0, color=0.8 + 0.2 * g.random())
    m.box("paper", (w - 0.024, 0.004, d - 0.024), (0, h * 0.42, 0), bevel=0, color="#8E9A72")
    A, D = [], []
    for i in range(rows[0]):
        for j in range(rows[1]):
            k = kinds[(i * len(kinds)) // rows[0]]
            rr = r * g.uniform(0.92, 1.06)
            p = np.array([(-0.5 + (i + 0.5) / rows[0]) * (w - 0.07) + (0.012 if j % 2 else -0.012), h * 0.42 + rr * 0.9, (-0.5 + (j + 0.5) / rows[1]) * (d - 0.06)])
            fruit(m, k, rr, p, g, None, 8, 0.016 if k in ("apple", "pear") else 0, lies=True)
            if g.random() < 0.3:
                A.append(p + [0, rr * 0.85, 0]), D.append((g.normal(), 0.25, g.normal()))
    for _ in range(rows[0] * rows[1] // 4):     # a few on top, in the hollows
        i, j = g.integers(rows[0] - 1), g.integers(rows[1] - 1)
        k = kinds[(i * len(kinds)) // rows[0]]
        fruit(m, k, r * 0.98, ((-0.5 + (i + 1) / rows[0]) * (w - 0.07), h * 0.42 + r * 2.15, (-0.5 + (j + 1) / rows[1]) * (d - 0.06)), g, None, 8, 0.016, lies=True)
    if A:
        foliage(m, A, D, 0.06, g, GREEN, "oval", 0.5)


@put
def boot_pair(m, seed=0, tall=0.0):
    """Garden shoes, a pair, toes to +Z: a sole, a round toe and an open collar. `tall` metres of shaft makes them wellingtons."""
    g = np.random.default_rng(seed)
    c = ("#3F5A3C", "#6B4A34", "#7A3A2E", "#3C4650")[seed % 4]
    prof = [(-0.136, 0.003, 0.07), (-0.13, 0.026, 0.092), (-0.11, 0.038, 0.105), (-0.05, 0.036, 0.09), (0.0, 0.04, 0.082), (0.06, 0.048, 0.062), (0.11, 0.043, 0.046), (0.132, 0.024, 0.032), (0.14, 0.003, 0.016)]
    e = len(prof) - 1
    for s in (-1, 1):
        x0 = s * 0.06

        def fn(u, v, x0=x0, s=s):
            z, w, h = [np.interp(u * e, range(e + 1), [p[i] for p in prof]) for i in range(3)]
            a = math.pi * v
            return (x0 + w * math.cos(a) * (1 + 0.12 * s * (math.cos(a) > 0) * (u > 0.5)), 0.018 + h * max(math.sin(a), 0) ** 0.75, z)
        m.sheet("plastic", fn, 2 * e, 8, color=c, both=False)
        for ps in m.parts["plastic"][-1:]:
            t = np.einsum("ij,ij->i", ps[1], ps[0] - [x0, 0.04, 0]) < 0
            ps[1][t] *= -1
        o = [(x0 + p[1] * 1.06, p[0]) for p in prof] + [(x0 - p[1] * 1.06, p[0]) for p in prof[::-1]]
        m.prism("rubber", o, 0.02, (0, 0, 0))
        a = np.linspace(0, 6.2832, 13)
        if tall:
            y = 0.1 + tall
            q = Mesh().lathe("plastic", [(0.043, 0.07), (0.046, 0.13), (0.053, y * 0.7), (0.057, y), (0.06, y + 0.002), (0.06, y + 0.012), (0.054, y + 0.012), (0.052, y - 0.02), (0.048, y * 0.75), (0, y * 0.7)],
                             seg=16, color=c, crease=45)
            m.merge(q, (x0, 0, -0.062), scale=(0.9, 1, 1.2))
            m.box("plastic", (0.02, 0.05, 0.002), (x0 + s * 0.0535, y - 0.03, -0.062), ry(90), bevel=0, color=_rgb(c) * 1.8)
            continue
        m.tube("plastic", np.column_stack([x0 + 0.03 * np.cos(a), 0.112 + 0.012 * np.cos(a + 1.57), -0.065 + 0.045 * np.sin(a)]), 0.006, 5, color=_rgb(c) * 1.4, caps=False)
        m.cyl("black", 0.028, 0.002, (x0, 0.108, -0.065), rx(6), seg=10)


@put
def watering_can(m, color="#6E8474"):
    m.lathe("enamel", [(0, 0), (0.095, 0), (0.1, 0.006), (0.1, 0.2), (0.104, 0.206), (0.1, 0.212), (0.092, 0.205), (0.092, 0.08), (0, 0.075)], seg=24, color=color, crease=45)
    m.sheet("enamel", lambda u, v: (0.098 * math.cos(math.pi * (v - 0.5)), 0.21 + 0.022 * u, 0.098 * math.sin(math.pi * (v - 0.5)) * (1 - 0.4 * u) ), 2, 12, color=color)
    limb(m, smooth_path([(0.095, 0.05, 0), (0.19, 0.12, 0), (0.27, 0.225, 0)], 4), 0.02, 0.011, 10, "enamel", color)
    m.lathe("steel_satin", [(0.011, 0), (0.036, 0.04), (0.036, 0.046), (0, 0.05)], (0.265, 0.218, 0), rz(-40), seg=16, crease=40)
    m.tube("enamel", smooth_path([(-0.098, 0.05, 0), (-0.17, 0.1, 0), (-0.15, 0.22, 0), (-0.05, 0.285, 0), (0.05, 0.25, 0), (0.085, 0.21, 0)], 4), 0.0075, 7, color=color)


@put
def trowel(m):
    """Hand trowel lying flat along X."""
    m.sheet("steel_clean", lambda u, v: (0.02 + 0.13 * u, 0.012 - 0.01 * (1 - (2 * v - 1) ** 2), (v - 0.5) * 0.075 * (1 - u ** 3) + 0), 6, 4)
    m.tube("steel_clean", [(0.03, 0.008, 0), (0.0, 0.02, 0), (-0.03, 0.02, 0)], 0.005, 6)
    m.lathe("timber_pale", [(0, 0), (0.011, 0.002), (0.014, 0.03), (0.011, 0.07), (0.015, 0.1), (0.008, 0.11), (0, 0.111)], (-0.025, 0.02, 0), rz(90), seg=12, crease=70)


@put
def microscope(m):
    """Bench microscope facing +Z: foot, arm, stage with a slide, three lenses and a sloping eyepiece."""
    c = "#D8D4C8"
    m.box("plastic", (0.13, 0.028, 0.19), (0, 0.014, 0.0), bevel=0.01, color=c)
    m.cyl("lamp_warm", 0.017, 0.004, (0, 0.028, 0.035), seg=16, color=0.25)
    m.tube("plastic", smooth_path([(0, 0.02, -0.07), (0, 0.13, -0.085), (0, 0.23, -0.06), (0, 0.27, -0.01)], 5), 0.021, 12, color=c)
    m.box("plastic", (0.12, 0.01, 0.11), (0, 0.105, 0.025), bevel=0.003, color=INK)
    m.box("steel_satin", (0.03, 0.014, 0.05), (0, 0.095, -0.045), bevel=0.003)
    m.box("glass_clear", (0.06, 0.0015, 0.022), (0, 0.111, 0.035), bevel=0)
    for x in (-0.036, 0.036):
        m.box("steel_clean", (0.012, 0.003, 0.045), (x, 0.112, 0.03), bevel=0)
    m.lathe("steel_satin", [(0, 0), (0.026, 0.004), (0.028, 0.02), (0.02, 0.03)], (0, 0.218, 0.03), rx(12), seg=18, crease=50)
    for k in range(3):
        q = ry(120 * k) @ rx(20)
        m.cyl("steel_clean", 0.0085, 0.05, (0, 0.225, 0.03), rx(12) @ q @ rx(180), seg=12, r2=0.006)
    m.lathe("plastic", [(0.025, 0), (0.028, 0.02), (0.02, 0.05), (0.016, 0.055), (0.016, 0.115), (0.019, 0.118), (0.019, 0.135), (0.012, 0.137), (0, 0.133)], (0, 0.245, 0.02), rx(38), seg=18, color=INK, crease=45)
    for s in (-1, 1):
        m.rod("plastic", (s * 0.018, 0.12, -0.083), (s * 0.048, 0.12, -0.083), 0.021, seg=16, caps=True, color=INK)


# ---------------------------------------------------------------- beds and seats
@put
def soft_pillow(m, w=0.6, d=0.38, h=0.13, color="#D9D2C2", seed=0):
    """Pillow lying flat, light enough for a ward of them, with a dent where a head was."""
    q = np.random.default_rng(seed).random(3) * 6.28
    for s in (1, -1):
        def face(p, r, s=s):
            u, v = math.sin((p - 0.5) * math.pi), math.sin((r - 0.5) * math.pi)
            f = max((1 - u * u) * (1 - v * v), 0) ** 0.4
            f += (0.05 * math.sin(6 * u + 3 * v + q[0]) - 0.22 * math.exp(-5 * (u * u + v * v)) * (s > 0)) * f
            return (w / 2 * u * (1 - 0.06 * (1 - v * v)), h * (0.3 + 0.7 * f if s > 0 else 0.3 - 0.3 * f), d / 2 * v * (1 - 0.06 * (1 - u * u)))
        m.sheet("linen", face, 10, 8 if s > 0 else 4, color=color, both=False)


@put
def duvet(m, w, l, drop=0.14, color=CLOTHS[0], fold="#D9D2C2", seed=0, thick=0.05, hang=True):
    """Bed cover lying over a mattress w wide, from its foot at +Z to a turned-back edge at -Z. `at` is on the mattress top.
    It hangs `drop` over both sides and the foot, or stops at the mattress edge with hang=False."""
    q = np.random.default_rng(seed).random(5) * 6.28
    c1 = _rgb(color)
    e = drop if hang else 0.02
    a, b = w / 2, l

    def over(t, half, n):       # t in -1..1 across: flat, rounded over the edge, then down
        s = (half + e + 0.03) * t
        if abs(s) <= half:
            return s, 0.0
        k = abs(s) - half
        return math.copysign(half + 0.028 * min(k / 0.03, 1), s), -k

    def fn(u, v):
        x, dx = over(2 * u - 1, a, 0)
        z = b * v
        dz = 0.0
        if hang and v > 0.86:
            k = (v - 0.86) / 0.14
            z = b * 0.86 + (b * 0.14 + 0.028) * min(k * 2, 1)
            dz = -(e + 0.03) * max(0, 2 * k - 1)
        soft = 0.014 * math.sin(7 * x + 4 * z + q[0]) * math.sin(5 * z + q[1]) + 0.008 * math.sin(15 * z - 9 * x + q[2])
        y = thick * (1 - 0.5 * (abs(2 * u - 1) ** 6)) + soft if dx == 0 and dz == 0 else 0.012
        out = 0.008 * math.sin(16 * z + q[3]) * (dx < 0)
        return (x + math.copysign(out, x), y + min(dx, dz), z + 0.008 * math.sin(14 * x + q[4]) * (dz < 0))
    m.sheet("cloth", fn, 14, 12, color=lambda u, v: c1 * (0.92 + 0.12 * math.sin(2 * math.pi * 9 * u) ** 2) if abs(2 * u - 1) < 0.99 else c1 * 0.8, both=False)
    # the turned-back sheet at the head end: a soft roll across the bed
    m.sheet("linen", lambda u, v: ((a + 0.022) * (2 * u - 1), 0.012 + (thick * 1.15) * math.sin(math.pi * (0.08 + 0.92 * v)) ** 0.6 * (1 - 0.35 * abs(2 * u - 1) ** 6), -0.03 + 0.27 * v), 12, 6, color=fold, both=False)


@put
def slat_bed_end(m, w, h, mat="timber", color=1.0):
    """Bed end: two posts, two rails and upright slats, facing +Z."""
    for s in (-1, 1):
        stick(m, mat, (s * (w / 2 - 0.03), 0, 0), (s * (w / 2 - 0.03), h, 0), 0.06, 0.05, 0.01, color)
        m.sphere(mat, 0.03, (s * (w / 2 - 0.03), h + 0.008, 0), seg=12, rings=6, color=color)
    for y in (h - 0.08, 0.3):
        stick(m, mat, (-w / 2 + 0.05, y, 0), (w / 2 - 0.05, y, 0), 0.08, 0.026, 0.006, color)
    n = max(3, round(w / 0.16))
    for i in range(n):
        x = -w / 2 + w * (i + 0.5) / n
        if abs(x) < w / 2 - 0.07:
            plank(m, mat, (0.07, h - 0.42, 0.016), (x, 0.34 + (h - 0.42) / 2, 0), color=color)


@put
def stool(m, h=0.46):
    m.lathe("timber_pale", [(0, h - 0.04), (0.15, h - 0.04), (0.172, h - 0.025), (0.172, h - 0.008), (0.15, h), (0.05, h - 0.006), (0, h - 0.007)], seg=24, crease=50)
    for k in range(4):
        d = ry(90 * k + 45) @ np.array([1.0, 0, 0])
        limb(m, [d * 0.175, d * 0.14 + [0, h * 0.5, 0], d * 0.1 + [0, h - 0.035, 0]], 0.012, 0.017, 10, "timber")
        e = ry(90 * k + 135) @ np.array([1.0, 0, 0])
        y = 0.15 + 0.05 * (k % 2)
        m.rod("timber", d * 0.163 + [0, y, 0], e * 0.163 + [0, y, 0], 0.0085, seg=8)
    m.collide((0.32, h, 0.32), (0, h / 2, 0))


@put
def chair(m, seat="#7E9A62"):
    """Spindle-backed chair, front to +Z, with a tied cushion."""
    m.box("timber_pale", (0.42, 0.035, 0.4), (0, 0.44, 0), bevel=0.014)
    for x in (-1, 1):
        for z in (-1, 1):
            limb(m, [(x * 0.2, 0, z * 0.19), (x * 0.17, 0.43, z * 0.155)], 0.013, 0.018, 10, "timber")
        m.rod("timber", (x * 0.19, 0.17, -0.18), (x * 0.19, 0.17, 0.18), 0.009, seg=8)
    m.rod("timber", (-0.19, 0.17, 0.0), (0.19, 0.17, 0.0), 0.009, seg=8)
    for i in range(5):
        x = -0.16 + 0.08 * i
        m.rod("timber", (x, 0.45, -0.17), (x * 1.12, 0.86, -0.235), 0.0085, seg=8)
    m.sheet("timber", lambda u, v: ((u - 0.5) * 0.44, 0.85 + 0.07 * v + 0.02 * math.sin(math.pi * u), -0.235 - 0.02 * math.sin(math.pi * u) + 0.014 * 0), 8, 1)
    m.sheet("timber", lambda u, v: ((u - 0.5) * 0.44, 0.85 + 0.07 * v + 0.02 * math.sin(math.pi * u), -0.25 - 0.02 * math.sin(math.pi * u)), 8, 1)
    for v in (0, 1):
        m.sheet("timber", lambda u, w, v=v: ((u - 0.5) * 0.44, 0.85 + 0.07 * v + 0.02 * math.sin(math.pi * u), -0.235 - 0.015 * w - 0.02 * math.sin(math.pi * u)), 8, 1)
    soft_pillow(m, (0, 0.455, 0.0), 0, 0.38, 0.36, 0.045, seat, 3)
    m.collide((0.42, 0.46, 0.42), (0, 0.23, 0)).collide((0.42, 0.5, 0.08), (0, 0.7, -0.22))


@put
def rug(m, w, d, color="#A8634A", edge="#D8CDBA", fringe=True, seed=0):
    """Woven rug with bands, a border and a fringe at both ends (along X)."""
    c0, c1 = _rgb(color), _rgb(edge)

    def tone(u, v):
        a, b = min(u, 1 - u) * w, min(v, 1 - v) * d
        if 0.09 < a < 0.23 or 0.08 < b < 0.18:
            return c1
        return c0 * (0.88 if int(u * w / 0.22) % 2 else 1.05)
    nx = max(8, int(w / 0.11))
    m.sheet("cloth", lambda u, v: ((u - 0.5) * w, 0.011 + 0.0015 * math.sin(9 * u * w + 5 * v * d), (0.5 - v) * d), nx, max(8, int(d / 0.09)), color=tone, both=False)
    for s in (-1, 1):
        m.box("cloth", (w, 0.011, 0.012), (0, 0.0055, s * d / 2), bevel=0, color=c0 * 0.7)
        m.box("cloth", (0.012, 0.011, d), (s * w / 2, 0.0055, 0), bevel=0, color=c0 * 0.7)
        if fringe:
            g = np.random.default_rng(seed)
            n = int(d / 0.03)
            z = np.linspace(-d / 2 + 0.01, d / 2 - 0.01, n)
            foliage(m, np.column_stack([np.full(n, s * w / 2), np.full(n, 0.008), z]), (s, 0, 0), 0.06, g, (edge,), "blade", 0.16, 0.08, 0.12, mat="cloth", vary=0.08, rib=1)


@put
def round_rug(m, r, color="#A8634A", edge="#D8CDBA", seg=48):
    """Braided round rug."""
    c0, c1 = _rgb(color), _rgb(edge)
    n = max(6, int(r / 0.14))
    for i in range(n):
        a, b = r * i / n, r * (i + 1) / n
        pr = [(b, 0.0), (b - 0.02, 0.013), (a + 0.02 if a else 0, 0.013), (a, 0.004)]
        m.lathe("cloth", pr, seg=seg, color=c1 if i in (n - 2, n // 2) else c0 * (0.85 + 0.3 * (i % 2)), crease=80)


@put
def meal(m, seed=0, cup="#C07A55"):
    """One place laid at a table: a plate with food on it, a cup, and a fork and knife. Diner sits at +Z."""
    g = np.random.default_rng(seed)
    r = 0.115
    m.lathe("enamel", [(0, 0), (r * 0.62, 0), (r, 0.017), (r, 0.02), (r * 0.62, 0.008), (0, 0.007)], seg=22, color="#D8D2C4", crease=60)
    k = seed % 4
    if k == 0:      # stew and bread
        m.lathe("plastic", [(r * 0.6, 0.008), (r * 0.4, 0.018), (0, 0.022)], seg=14, color="#7A3F1E", crease=80)
        for _ in range(9):
            m.sphere("skin_fruit", g.uniform(0.007, 0.012), (g.normal(0, 0.028), 0.02, g.normal(0, 0.028)), seg=6, rings=4, color=("#B5602F", "#8FA03C", "#C9A25A")[g.integers(3)])
        loaf(m, (0.075, 0.012, -0.03), 50, 0.1)
    elif k == 1:    # greens and tomato
        rosette(m, (0, 0.008, 0), 10, 0.075, g, ("#8FB04E", "#7C9F43"), "ruffle", 0.9, 0.1, 0.8)
        for i in range(4):
            fruit(m, "tomato", 0.014, (0.05 * math.cos(1.6 * i), 0.026, 0.05 * math.sin(1.6 * i)), g, None, 7)
    elif k == 2:    # finished: crumbs and a core
        fruit(m, "apple", 0.02, (0.02, 0.024, 0.01), g, "#C9B98A", 8, 0.014)
        for _ in range(8):
            m.box("paper", (0.005, 0.004, 0.005), (g.normal(0, 0.035), 0.0105, g.normal(0, 0.035)), ry(90 * g.random()), bevel=0, color="#A9824E")
    else:           # bread, cheese and a pear
        loaf(m, (-0.02, 0.008, -0.03), 20, 0.12)
        m.prism("plastic", [(0, 0), (0.06, 0.012), (0.055, 0.035)], 0.025, (-0.02, 0.009, 0.02), color="#D8B45A")
        fruit(m, "pear", 0.022, (0.055, 0.03, 0.005), g, None, 9, 0.012)
    m.lathe("clay", [(0, 0), (0.032, 0), (0.038, 0.08), (0.034, 0.082), (0.03, 0.02), (0, 0.016)], (0.15, 0, -0.08), seg=16, color=cup, crease=50)
    m.lathe("plastic", [(0.0325, 0.055), (0, 0.055)], (0.15, 0, -0.08), seg=12, color="#4A2A16")
    m.box("steel_clean", (0.011, 0.0025, 0.1), (0.15, 0.002, 0.045), bevel=0)
    m.box("steel_clean", (0.017, 0.0015, 0.06), (0.15, 0.002, -0.034), bevel=0)
    m.box("steel_clean", (0.009, 0.0025, 0.12), (-0.15, 0.002, 0.03), bevel=0)
    for i in range(4):
        m.box("steel_clean", (0.0025, 0.002, 0.045), (-0.1575 + 0.005 * i, 0.002, -0.052), bevel=0)
    m.box("steel_clean", (0.0175, 0.002, 0.012), (-0.15, 0.002, -0.03), bevel=0)


# ---------------------------------------------------------------- pipes
def flue(m, at, y0, y1, r=0.08, collar=True):
    """Stove pipe from y0 up through a roof at y1, with a clamp ring every metre and a collar plate where it goes through."""
    at = np.asarray(at, float)
    m.cyl("black", r, y1 - y0 + 0.02, at + [0, y0, 0], seg=20, caps=False)
    for y in np.arange(y0 + 0.02, y1 - 0.15, 1.0):
        m.lathe("steel_dark", [(r, y - 0.02), (r + 0.008, y - 0.015), (r + 0.008, y + 0.015), (r, y + 0.02)], at, seg=20)
    if collar:
        m.lathe("steel_dark", [(r, y1 - 0.09), (r + 0.03, y1 - 0.08), (r + 0.13, y1 - 0.015), (r + 0.13, y1 + 0.02)], at, seg=20, crease=30)
    return m


def cowl(m, at, y0, h=0.7, r=0.08):
    """The same pipe outside the roof: flashing, a stub and a rain hat."""
    at = np.asarray(at, float)
    m.lathe("steel_dark", [(r + 0.22, y0 - 0.02), (r + 0.02, y0 + 0.12), (r, y0 + 0.12)], at, seg=20)
    m.cyl("black", r, h, at + [0, y0 + 0.02, 0], seg=20)
    for k in range(3):
        d = ry(120 * k) @ np.array([r - 0.01, 0, 0])
        m.rod("steel_dark", at + d + [0, y0 + h - 0.12, 0], at + d + [0, y0 + h + 0.08, 0], 0.008, seg=5)
    m.lathe("steel_dark", [(0, y0 + h + 0.05), (r + 0.08, y0 + h + 0.05), (r + 0.08, y0 + h + 0.065), (0, y0 + h + 0.15)], at, seg=20)
    return m


@put
def single_bed(m, w=1.0, l=2.0, color=CLOTHS[0], seed=0):
    """Timber bed with slatted ends, a mattress in a sheet, a cover and a pillow. Head to -Z, middle at the origin."""
    slat_bed_end(m, (0, 0, -l / 2 - 0.03), 0, w + 0.06, 1.0)
    slat_bed_end(m, (0, 0, l / 2 + 0.03), 0, w + 0.06, 0.66)
    for s in (-1, 1):
        m.box("timber", (l + 0.02, 0.16, 0.03), (s * (w / 2 - 0.0), 0.27, 0), ry(90), bevel=0.006)
    m.box("linen", (w - 0.03, 0.2, l - 0.04), (0, 0.42, 0), bevel=0.045, color="#D9D2C2")
    duvet(m, (0, 0.515, -l / 2 + 0.52), 0, w - 0.03, l - 0.56, 0.13, color, seed=seed)
    soft_pillow(m, (0, 0.505, -l / 2 + 0.24), 4, w * 0.68, 0.4, 0.14, seed=seed)
    m.collide((w + 0.06, 0.55, l + 0.1), (0, 0.275, 0))


@put
def curtain(m, w, h, color="#C9D2B8", folds=6, depth=0.035):
    """Drawn-back curtain hanging from its rings, `at` is the middle of its top edge."""
    m.sheet("linen", lambda u, v: ((u - 0.5) * w * (1 - 0.12 * math.sin(math.pi * v)), -h * v, depth * (0.55 + 0.45 * v) * math.sin(u * folds * 6.283 + 0.6 * v)), folds * 6, 5, color=color)
    for i in range(folds):
        x = (-0.5 + (i + 0.25) / folds) * w
        m.lathe("steel_satin", [(0.014, -0.0025), (0.019, -0.0025), (0.019, 0.0025), (0.014, 0.0025), (0.014, -0.0025)], (x, 0.012, 0), rz(90), seg=12)


# ---------------------------------------------------------------- lamps, desks and fittings
@put
def wall_lamp(m, warm=True):
    """Caged round lamp, back to a wall at z=0."""
    m.cyl("steel_dark", 0.11, 0.025, (0, 0, 0), rx(90), seg=24, bevel=0.006)
    m.lathe("lamp_warm" if warm else "lamp_cool", [(0.08, 0.02), (0.082, 0.05), (0.06, 0.09), (0.03, 0.105), (0, 0.108)], rot=rx(90), seg=20, color=0.6, crease=80)
    for a in (0, 90):
        t = np.linspace(-1.35, 1.35, 9)
        m.tube("steel_dark", [rz(a) @ np.array([0.1 * math.sin(k), 0, 0.02 + 0.105 * math.cos(k)]) for k in t], 0.005, 6)
    m.lathe("steel_dark", [(0.092, 0.05), (0.098, 0.055), (0.092, 0.06), (0.086, 0.055), (0.092, 0.05)], rot=rx(90), seg=20)


@put
def shelter_screen(m, page_name, size=(0.5, 0.32)):
    """Screen on a stub foot for a desk, facing +Z, leaning back a little."""
    from ..kit.screens import page
    w, h = size
    m.box("plastic", (w * 0.42, 0.014, 0.17), (0, 0.007, 0), bevel=0.005, color="#3C4643")
    q = rx(-8)
    c = np.array([0, 0.1 + h / 2 + 0.02, 0])
    m.beam("plastic", (0, 0.004, -0.03), c + q @ np.array([0, -h * 0.2, -0.016]), 0.04, color="#3C4643")
    m.box("plastic", (w + 0.045, h + 0.045, 0.026), c, q, bevel=0.009, color="#3C4643")
    page(m, page_name, size, c + q @ np.array([0, 0, 0.0165]), q)
    for i in range(3):
        m.box("black", (w * 0.6, 0.006, 0.006), c + q @ np.array([0, -0.04 + 0.04 * i, -0.0122]), q, bevel=0)


@put
def keys(m, w=0.34):
    """Keyboard lying flat, front to +Z."""
    m.box("plastic", (w, 0.012, 0.13), (0, 0.008, 0), rx(3), bevel=0.004, color="#3C4643")
    n = int((w - 0.02) / 0.022)
    for r in range(4):
        for i in range(n):
            if r == 3 and 3 <= i < n - 4:
                continue
            m.box("plastic", (0.0185, 0.005, 0.0225), (-w / 2 + 0.02 + 0.022 * i, 0.0178 - 0.0013 * r, -0.042 + 0.027 * r), rx(3), bevel=0, color="#C9C6BA" if (i + r) % 9 else "#B5734C", skip="-y")
    m.box("plastic", (0.022 * (n - 7) - 0.004, 0.005, 0.0225), (-w / 2 + 0.02 + 0.022 * (n - 2) / 2, 0.0146, 0.039), rx(3), bevel=0, color="#C9C6BA", skip="-y")


@put
def hand_radio(m, page_name="lantern_radio"):
    """Table radio, 0.42 m wide, front to +Z: speaker, screen, dial and a handset on a curly cord."""
    from ..kit.screens import page
    m.box("plastic", (0.42, 0.2, 0.2), (0, 0.11, 0), bevel=0.012, color="#4F6A5C")
    for x in (-0.16, 0.16):
        m.box("rubber", (0.05, 0.012, 0.16), (x, 0.006, 0), bevel=0.002)
    m.box("plastic", (0.4, 0.18, 0.006), (0, 0.11, 0.1005), bevel=0.002, color="#2B3330")
    page(m, page_name, (0.17, 0.11), (0.0, 0.13, 0.1065))
    for i in range(7):
        m.box("black", (0.09, 0.006, 0.006), (-0.145, 0.07 + 0.014 * i, 0.1025), bevel=0)
    m.cyl("steel_satin", 0.028, 0.018, (0.145, 0.14, 0.103), rx(90), seg=20, bevel=0.003)
    m.box("paper", (0.002, 0.014, 0.001), (0.145, 0.155, 0.1215), bevel=0)
    for i in range(3):
        m.cyl("plastic", 0.009, 0.01, (0.11 + 0.034 * i, 0.08, 0.103), rx(90), seg=12, color=("#A03024", "#D8D2C4", "#D8D2C4")[i])
    m.box("steel_dark", (0.03, 0.09, 0.05), (0.225, 0.12, 0.02), bevel=0.004)
    m.box("plastic", (0.045, 0.12, 0.05), (0.262, 0.13, 0.03), bevel=0.012, color="#24292B")
    t = np.linspace(0, 1, 60)
    m.tube("rubber", np.column_stack([0.262 + 0.012 * np.cos(t * 75) - 0.06 * t * t, 0.07 - 0.12 * np.sin(np.pi * np.minimum(t * 1.0, 1)) * 0.45 - 0.0 * t, 0.03 + 0.075 * t + 0.012 * np.sin(t * 75)]), 0.0028, 4)
    m.rod("steel_satin", (-0.18, 0.2, -0.07), (-0.24, 0.62, -0.07), 0.003, seg=6, caps=True)


@put
def surgeon_lamp(m, drop=1.0):
    """Theatre lamp hung from the ceiling at the origin: a mount, two jointed arms and a dish of cool lamps facing down."""
    m.cyl("enamel", 0.12, 0.05, (0, -0.05, 0), seg=24, bevel=0.01, color="#D8DCD6")
    m.rod("enamel", (0, -0.05, 0), (0, -0.4, 0), 0.028, seg=14, color="#D8DCD6")
    m.cyl("enamel", 0.045, 0.09, (0, -0.47, 0), seg=16, bevel=0.01, color="#B9C4BE")
    m.rod("enamel", (0, -0.42, 0), (0.45, -0.46, 0), 0.024, seg=14, color="#D8DCD6")
    m.cyl("enamel", 0.04, 0.09, (0.45, -0.51, 0), seg=16, bevel=0.01, color="#B9C4BE")
    m.rod("enamel", (0.45, -0.46, 0), (0.45, -drop + 0.12, 0), 0.02, seg=12, color="#D8DCD6")
    c = (0.45, -drop, 0)
    m.lathe("enamel", [(0.3, 0.0), (0.315, 0.02), (0.3, 0.06), (0.16, 0.11), (0.05, 0.13), (0, 0.13)], c, seg=32, color="#D8DCD6", crease=50)
    m.lathe("steel_satin", [(0.0, 0.012), (0.3, 0.0)], c, seg=32)
    for i in range(7):
        d = np.array([0.0, 0, 0]) if i == 0 else ry(60 * i) @ np.array([0.18, 0, 0])
        m.lathe("lamp_cool", [(0, -0.002), (0.062, 0.002), (0.062, 0.01)], np.add(c, d), seg=18, color=0.55)
        m.lathe("steel_satin", [(0.062, 0.006), (0.066, -0.006), (0.072, 0.008)], np.add(c, d), seg=18)
    m.rod("enamel", np.add(c, (0, -0.09, 0)), np.add(c, (0, 0.0, 0)), 0.016, seg=12, caps=True, color="#B9C4BE")


@put
def batten(m, length, hang=0.5, w=0.34, tubes=2, warm="#FFF0D2", every=3.0):
    """Grow lamp along X with its light at y=0 looking down: a folded cream hood, long tubes, and wires going `hang` metres up."""
    m.prism("white", [(-w / 2, 0.0), (w / 2, 0.0), (w * 0.28, -0.075), (-w * 0.28, -0.075)], length, (-length / 2, 0, 0), np.array([[0, 1, 0], [0, 0, -1], [1, 0, 0]], float), color="#E6DDC4")
    for i in range(tubes):
        z = (i - (tubes - 1) / 2) * w * 0.42
        m.rod("lamp_cool", (-length / 2 + 0.05, -0.012, z), (length / 2 - 0.05, -0.012, z), 0.015, seg=8, color=warm)
        for s in (-1, 1):
            m.box("steel_dark", (0.05, 0.04, 0.045), (s * (length / 2 - 0.03), -0.008, z), bevel=0)
    n = max(2, round(length / every) + 1)
    for i in range(n):
        x = (-0.5 + i / (n - 1)) * (length - 0.4)
        m.rod("steel_satin", (x, 0.07, 0), (x, hang, 0), 0.005, seg=5)
        m.box("steel_dark", (0.04, 0.02, 0.06), (x, 0.085, 0), bevel=0)


@put
def floodlight(m, w=0.6, h=0.3, warm=True, tilt=None):
    """Yard lamp facing +Z: a finned housing in a yoke, whose pivot stands on whatever carries it."""
    out, m = m, Mesh()
    m.box("steel_dark", (w, h, 0.1), (0, 0, 0), bevel=0.015)
    m.box("steel_dark", (w + 0.03, h + 0.03, 0.025), (0, 0, 0.05), bevel=0.006)
    m.box("lamp_warm" if warm else "lamp_cool", (w - 0.05, h - 0.05, 0.004), (0, 0, 0.0625), bevel=0, color=0.8)
    for i in range(7):
        m.box("steel_dark", (0.012, h * 0.8, 0.05), (-w * 0.4 + w * 0.8 * i / 6, 0, -0.07), bevel=0)
    m.tube("steel_dark", [(-w / 2 - 0.03, 0, 0), (-w / 2 - 0.03, -h / 2 - 0.06, -0.02), (w / 2 + 0.03, -h / 2 - 0.06, -0.02), (w / 2 + 0.03, 0, 0)], 0.012, 8)
    m.rod("steel_satin", (-w / 2 - 0.045, 0, 0), (w / 2 + 0.045, 0, 0), 0.016, seg=10, caps=True)
    out.merge(m, (0, 0, 0), np.eye(3) if tilt is None else tilt)


@put
def table_lantern(m, h=0.24):
    """Small brass lantern with a ring to carry it by."""
    c = "#C79A5A"
    m.lathe("steel", [(0, 0), (0.062, 0), (0.066, 0.008), (0.055, 0.02), (0, 0.022)], seg=20, color=c, crease=50)
    m.lathe("lamp_warm", [(0, 0.022), (0.026, 0.024), (0.034, 0.06), (0.028, 0.12), (0.012, 0.14), (0, 0.142)], seg=16, color=0.45, crease=80)
    for a in range(4):
        d = ry(90 * a) @ np.array([0.05, 0, 0])
        m.rod("steel", d + [0, 0.018, 0], d + [0, h - 0.05, 0], 0.0035, seg=6, color=c)
    m.lathe("steel", [(0, h - 0.07), (0.062, h - 0.075), (0.06, h - 0.065), (0.03, h - 0.03), (0.012, h - 0.02), (0.012, h - 0.008), (0, h - 0.005)], seg=20, color=c, crease=40)
    a = np.linspace(0, 2 * math.pi, 15)
    m.tube("steel", np.column_stack([0.03 * np.cos(a), h + 0.022 + 0.03 * np.sin(a), 0 * a]), 0.0028, 6, color=c)


@put
def cupboards(m, w, d=0.55, h=0.9, n=4, mat="satin", color="#D5E5D0", top="tile_white", drawers=(1,), depth_top=0.04):
    """Run of floor cupboards, back at -Z: toe space, doors and drawer stacks with handles, a worktop."""
    m.box("black", (w - 0.08, 0.09, d - 0.1), (0, 0.045, -0.03), bevel=0)
    m.box(mat, (w, h - 0.09 - depth_top, d - 0.03), (0, 0.09 + (h - 0.09 - depth_top) / 2, -0.015), bevel=0.003, color=_rgb(color) * 0.8)
    m.box(top, (w + 0.03, depth_top, d + 0.03), (0, h - depth_top / 2, 0.01), bevel=0.006)
    b = w / n
    bar = lambda a, c: (m.rod("steel_satin", a, c, 0.006, seg=8, caps=True))
    z = d / 2 - 0.02
    for i in range(n):
        x = -w / 2 + b * (i + 0.5)
        if i in drawers:
            k = (h - 0.09 - depth_top) / 3
            for j in range(3):
                y = 0.09 + k * (j + 0.5)
                m.box(mat, (b - 0.008, k - 0.008, 0.02), (x, y, z), bevel=0.003, color=color)
                bar((x - 0.07, y + k * 0.25, z + 0.035), (x + 0.07, y + k * 0.25, z + 0.035))
                for e in (-0.055, 0.055):
                    m.rod("steel_satin", (x + e, y + k * 0.25, z + 0.008), (x + e, y + k * 0.25, z + 0.035), 0.004, seg=6)
        else:
            m.box(mat, (b - 0.008, h - 0.098 - depth_top, 0.02), (x, 0.09 + (h - 0.09 - depth_top) / 2, z), bevel=0.003, color=color)
            e = x + (b / 2 - 0.05) * (1 if i % 2 == 0 else -1)
            bar((e, h - 0.27, z + 0.035), (e, h - 0.13, z + 0.035))
            for y in (h - 0.26, h - 0.14):
                m.rod("steel_satin", (e, y, z + 0.008), (e, y, z + 0.035), 0.004, seg=6)


def round_pool(m, at, r, rim=0.45, width=0.3, water=0.33, mat="concrete", color="#D8CDBC", floor="#5E8E88", seed=0, lilies=0, seg=40):
    """Round raised basin with a coping, a sloping floor you can see, and clear water that meets the wall."""
    at = np.asarray(at, float)
    m.lathe(mat, [(r + width, 0), (r + width, rim - 0.07), (r + width + 0.03, rim - 0.06), (r + width + 0.03, rim), (r - 0.03, rim), (r - 0.03, rim - 0.06), (r, rim - 0.07), (r, 0.06)], at, seg=seg, color=color)
    m.lathe("tile_white", [(r, 0.06), (r * 0.7, 0.03), (0, 0.02)], at, seg=seg, color=floor, crease=80)
    m.lathe(mat, [(r - 0.006, water - 0.035), (r - 0.006, water + 0.015)][::-1], at, seg=seg, color=_rgb(color) * 0.4)      # wet line
    m.lathe("glass", [(r, water), (0, water)], at, seg=seg)
    g = np.random.default_rng(seed)
    for i in range(lilies):
        a, d, s, a0 = 2.4 * i + g.random(), r * g.uniform(0.35, 0.8), g.uniform(0.1, 0.17), g.random() * 6.28
        c = at + [d * math.cos(a), water + 0.003, d * math.sin(a)]
        m.sheet(LEAF, lambda u, v: c + [s * u * math.cos(a0 + 0.22 + 5.84 * v), 0.012 * max(0, u - 0.7) / 0.3, s * u * math.sin(a0 + 0.22 + 5.84 * v)], 3, 16,
                color=lambda u, v: _rgb("#5E8A3A") * (0.75 + 0.3 * (int(v * 16.01) % 2)), both=False)
        for ps in m.parts[LEAF][-1:]:
            ps[1][ps[1][:, 1] < 0] *= -1
    return m


def specimen(m, at, yaw, k):
    """A pressed plant in a timber frame, 0.42 x 0.56 m, with its seed label under it. Centred, back to the wall. `k` picks the plant."""
    g = np.random.default_rng(600 + k)
    q = Mesh()
    q.box("paper", (0.38, 0.52, 0.008), (0, 0, 0.004), bevel=0, color="#E6DFCB")
    for s in (-1, 1):
        q.box("timber", (0.42, 0.024, 0.026), (0, s * 0.268, 0.013), bevel=0.004)
        q.box("timber", (0.024, 0.512, 0.026), (s * 0.198, 0, 0.013), bevel=0.004)
    green = _rgb(("#5E7A3A", "#7A8A46", "#4F6B44", "#8A8248", "#6A7F58")[k % 5])
    z0, bend, top = 0.0086, 0.05 * (g.random() - 0.5), 0.2
    stem = lambda t: np.array([bend * math.sin(2.6 * t), -0.16 + (top + 0.16) * t, z0])
    q.tube(LEAF, [stem(t) for t in np.linspace(0, 1, 9)], 0.0022, 5, color=green * 0.7)

    def leaf(p, way, l, w, tone, z):
        u = np.array([math.cos(way), math.sin(way)])
        v = np.array([-u[1], u[0]])
        o = [p[:2] + u * l * t + v * w * y for t, y in ((0, 0), (0.18, 0.62), (0.42, 1.0), (0.7, 0.72), (1, 0), (0.7, -0.72), (0.42, -1.0), (0.18, -0.62))]
        mid = p[:2] + u * l * 0.45
        pts = [(*mid, z + 0.0012)] + [(*a, z) for a in o]
        q.add(LEAF, pts, [(0, 0, 1)] * 9, [(0, 0)] * 9, [(0, 1 + i, 1 + (i + 1) % 8) for i in range(8)], tone)
        q.beam(LEAF, (*p[:2], z + 0.0014), (*(p[:2] + u * l * 0.92), z + 0.0014), 0.0016, 0.0006, bevel=0, color=tone * 0.7)

    shape, n = k % 4, 5 + k % 3
    for i in range(n):
        t = 0.16 + 0.74 * i / (n - 1)
        for s in (-1, 1):
            p = stem(t + (0.04 if s > 0 and shape % 2 else 0))
            rise = (0.5, 0.95, 0.25, 0.7)[shape] + 0.25 * (g.random() - 0.5)
            l = (0.11, 0.13, 0.085, 0.1)[shape] * (1.15 - 0.6 * t)
            leaf(p, rise if s > 0 else math.pi - rise, l, l * (0.24, 0.1, 0.36, 0.17)[shape], green * (0.85 + 0.35 * g.random()), z0 + 0.0006 * (i % 3) + 0.0003 * (s > 0))
    tip = stem(1.0)
    if k % 3 == 0:      # a flower, pressed flat
        for i in range(7):
            leaf(tip, i * 0.8976, 0.036, 0.011, _rgb(("#C8A23A", "#A9503A", "#8A6AA0")[k % 9 // 3]) * (0.9 + 0.2 * g.random()), z0 + 0.003 + 0.0002 * i)
        q.cyl(LEAF, 0.009, 0.002, tip + [0, 0, 0.005], rx(90), seg=12, color="#6A4A24")
    elif k % 3 == 1:    # an ear of grain
        for i in range(9):
            leaf(tip + [0, 0.012 * i - 0.02, 0], 1.571 + (0.5 if i % 2 else -0.5), 0.022, 0.005, _rgb("#B8964E"), z0 + 0.003 + 0.0002 * i)
    else:
        leaf(tip, 1.571, 0.06, 0.014, green, z0 + 0.003)
    q.printed("lantern", f"seed_{1 + (k * 7) % 60:02d}", at=(0, -0.215, 0.0084), hold="flat")
    m.merge(q, at, ry(yaw))


def specimens(m, at, yaw, cols, rows, first=0):
    """Pressed plants hung in rows. `at` is the middle of the lot, on the wall."""
    for i in range(cols):
        for j in range(rows):
            specimen(m, np.asarray(at, float) + ry(yaw) @ np.array([0.5 * (i - (cols - 1) / 2), 0.64 * ((rows - 1) / 2 - j), 0]), yaw, first + i * rows + j)
