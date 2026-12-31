"""Outside plating for stations: things that go on a hull and what they are for. Needs no kit of its own.

A hull is a plain skin in one of the `hull_*` materials, whose texture carries seams, fasteners and small hatches every 8 m.
On it go frames, and between the frames the fittings below. Each fitting faces +Z with the hull at z = 0, centred on (0, 0)."""
import math

import numpy as np

from ..kit.mesh import Mesh, rx, ry, rz


def put(fn):
    def placed(m, at=(0, 0, 0), rot=np.eye(3), *a, **k):
        q = Mesh()
        fn(q, *a, **k)
        return m.merge(q, at, rot, col=False)
    placed.__doc__ = fn.__doc__
    return placed


def _plate(w, h, r, n=4):
    """Outline of a plate with round corners, for prism."""
    out = []
    for sx, sy, a0 in ((1, 1, 0), (-1, 1, 90), (-1, -1, 180), (1, -1, 270)):
        for k in range(n):
            a = math.radians(a0 + 90 * k / (n - 1))
            out.append((sx * (w / 2 - r) + r * math.cos(a), sy * (h / 2 - r) + r * math.sin(a)))
    return np.array(out)


def plate(m, mat, w, h, t, r=0.12, at=(0, 0, 0), hole=None, color=1.0):
    """A flat plate with round corners standing `t` off the hull, perhaps with a round-cornered hole of (w, h, r)."""
    p = _plate(w, h, r) * (1, -1)
    holes = [(_plate(*hole) * (1, -1))[::-1]] if hole else ()
    m.prism(mat, p, t, at, rx(90), holes, color, bottom=False)


def seen_to(m, far):
    """Marks everything in a mesh as not worth drawing from further than `far`. `split` takes the marks apart again."""
    q = Mesh()
    q.col = m.col
    for mat, ps in m.parts.items():
        q.parts.setdefault(mat if "~" in mat else f"{mat}~{far}", []).extend(ps)  # some may be marked already
    return q


def split(m):
    """A mesh with marks -> {far: mesh}, with 0 for what is always drawn. Each is hidden as one, so keep to two or three."""
    out = {0: Mesh()}
    out[0].col = m.col
    for mat, ps in m.parts.items():
        name, _, far = mat.partition("~")
        q = out.setdefault(int(far or 0), Mesh())
        q.parts.setdefault(name, []).extend(ps)
    return out


FAR_PAINT = {"steel": "hull_grey", "steel_bright": "hull_grey", "white": "hull_white", "white_panel": "hull_white", "wall_panel": "hull_white",
             "steel_dark": "hull_dark", "black": "hull_dark", "glass_dark": "hull_dark", "grating": "hull_dark", "blue_grey": "hull_grey"}


def _is_lathe(i, n):
    """True for the band of quads that Mesh.lathe adds: two rings of points."""
    seg = len(i) // 2
    return seg >= 6 and n == 2 * (seg + 1) and (i[:seg, 0] == np.arange(seg)).all() and (i[:seg, 2] == np.arange(seg) + seg + 2).all()


def simpler(m, small, thin=0.12, seg=None, slim=0.0):
    """The same mesh as seen from far off: without parts under `small` long or `slim` wide, bands under `thin` and bevels,
    and with fewer sides to round things. Works on whole boxes, bands and plates, so shapes stay shut."""
    q = Mesh()
    for mat, ps in m.parts.items():
        for p, n, uv, c, i in ps:
            size = np.sort(np.ptp(p, axis=0))
            if size[2] < small or size[1] < slim:
                continue
            if _is_lathe(i, len(p)):
                k = len(i) // 2
                rings = p[:k + 1], p[k + 1:]
                if np.linalg.norm(rings[0] - rings[1], axis=1).max() < thin:
                    continue
                r = max(np.ptp(x, axis=0).max() for x in rings) / 2
                want = max(5, min(k, int(seg or 6 + 1.6 * r)))
                cols = np.unique(np.round(np.linspace(0, k, want + 1)).astype(int))
                keep = np.concatenate([cols, cols + k + 1])
                w, a = len(cols), np.arange(len(cols) - 1)
                p, n, uv, c = p[keep], n[keep], uv[keep], c[keep]
                i = np.vstack([np.column_stack([a, a + 1, a + w + 1]), np.column_stack([a, a + w + 1, a + w])])
            elif len(p) == 24 and len(i) == 44:  # a box: its bevels come after its faces
                i = i[:12]
            q.parts.setdefault(FAR_PAINT.get(mat, mat), []).append((p, n, uv, c, i))
    return q


def views(m, steps=((110, 0.4), (450, 1.0), (1400, 2.6))):
    """How a hull is drawn, from a mesh with marks: [(end of name, mesh, how)]. Everything from nearby; bolts from close up; simpler and
    simpler from each of `steps`, (metres, smallest part); and a plain copy that is never seen and casts the shadows of all the others."""
    s = split(m)
    bolts = s.pop(80, None)
    near = Mesh()
    near.col = m.col
    for q in s.values():
        near.merge(q, col=False)
    out = [("", near, {"far": steps[0][0], "shadow": False})]
    if bolts:
        out.append(("_bolts", bolts, {"far": 80, "shadow": False}))
    for k, (d, small) in enumerate(steps):
        # begins a little before the last one ends, so there is never a gap
        out.append((f"_far{k + 1}", simpler(near, small, small * 0.17, slim=(0, 0.2, 0.45)[k]), {"near": d - 8, "far": steps[k + 1][0] if k + 1 < len(steps) else 0, "shadow": False}))
    shade = Mesh()
    for mat, ps in simpler(near, 1.5, 0.3, slim=0.35).parts.items():
        if not mat.startswith(("lamp", "window", "linen", "screen")):
            shade.parts.setdefault("hull_dark", []).extend(ps)
    return out + [("_shade", shade, {"far": 1500, "shadow": "only"})]


VIEWS = {}


def pieces(kit, name, m, pivot=(0, 0, 0)):
    """Adds a mesh with marks to a kit as the pieces from `views`. Distance is measured from a piece's middle."""
    VIEWS[name] = np.asarray(pivot, float), []
    for end, q, how in views(Mesh().merge(m, -VIEWS[name][0])):
        kit.add(name + end, q, **how)
        VIEWS[name][1].append(name + end)


def put_all(p, name, at=(0, 0, 0), yaw=0.0):
    """Places everything added by `pieces`."""
    pivot, names = VIEWS[name]
    for n in names:
        p.put(n, np.asarray(at, float) + ry(yaw) @ pivot, yaw=yaw)


def own(p, name, m, **k):
    """The same for a model that is there once."""
    for end, q, how in views(m):
        p.own_mesh(name + end, q, **{**how, **k})


_a = np.radians(60 * np.arange(6))
_ring = np.column_stack([np.cos(_a), np.sin(_a), 0 * _a])
HEAD = np.vstack([_ring, _ring * 0.86 + (0, 0, 1)])  # a six-sided bolt head with sloping sides, open at the back
HEAD_OUT = np.vstack([_ring, _ring * 0.4 + (0, 0, 0.9)])
HEAD_TRI = [(k, (k + 1) % 6, 6 + (k + 1) % 6) for k in range(6)] + [(k, 6 + (k + 1) % 6, 6 + k) for k in range(6)] + [(6, 7 + k, 8 + k) for k in range(4)]


def bolts(m, w, h, step, z, r=0.022):
    """Bolt heads round the edge of a plate."""
    for a, b, n in (((-w / 2, h / 2), (w / 2, h / 2), w), ((-w / 2, -h / 2), (w / 2, -h / 2), w), ((-w / 2, -h / 2), (-w / 2, h / 2), h), ((w / 2, -h / 2), (w / 2, h / 2), h)):
        k = max(1, round(n / step))
        for i in range(k):
            t = (i + 0.5) / k
            m.add("steel~80", HEAD * (r, r, 0.012) + (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, z), HEAD_OUT, HEAD[:, :2] * r, HEAD_TRI)


@put
def windows(m, n=4, w=0.9, h=1.0, lit=(1, 1, 0, 1), gap=0.35):
    """A row of windows with round corners in one thick frame, each pane set back, under a hood."""
    W, H = n * w + (n + 1) * gap, h + 0.7
    plate(m, "hull_dark", W + 0.3, H + 0.3, 0.05, 0.25)
    bolts(m, W + 0.18, H + 0.18, 0.55, 0.05)
    p = _plate(W, H, 0.2) * (1, -1)
    xs = [-W / 2 + gap + w / 2 + (w + gap) * i for i in range(n)]
    m.prism("hull_white", p, 0.13, (0, 0, 0.05), rx(90), [((_plate(w, h, 0.18) + (x, 0)) * (1, -1))[::-1] for x in xs], bottom=False)
    for i, x in enumerate(xs):
        on = lit[i % len(lit)]
        m.box("window_warm" if on else "glass_dark", (w, h, 0.01), (x, 0, 0.055), bevel=0, skip="-x+x-y+y-z")
        if on:  # a blind part way down, and something on the sill
            m.box("linen", (w, h * (0.12 + 0.17 * (i % 3)), 0.01), (x, h / 2 - h * (0.06 + 0.085 * (i % 3)), 0.066), bevel=0, skip="-x+x-y+y-z")
    m.box("hull_dark", (W, 0.05, 0.34), (0, H / 2 + 0.02, 0.17), rx(12), bevel=0.012)


@put
def radiator(m, w=5.0, h=3.6):
    """Heat panel: upright fins between two header pipes."""
    plate(m, "hull_dark", w, h, 0.03, 0.08)
    n = int(w / 0.26)
    for i in range(n):
        m.box("white", (0.03, h - 0.7, 0.3), (-w / 2 + 0.2 + (w - 0.4) * i / (n - 1), 0, 0.17), bevel=0, skip="-z")
    for s in (-1, 1):
        y = s * (h / 2 - 0.22)
        m.rod("steel", (-w / 2 - 0.1, y, 0.2), (w / 2 + 0.1, y, 0.2), 0.11, seg=14, caps=True)
        for x in (-w * 0.32, 0, w * 0.32):
            m.box("steel_dark", (0.12, 0.3, 0.24), (x, y, 0.12), bevel=0.02)


@put
def pipes(m, w=8.0, n=4, seed=0):
    """Pipes along X on clamps, one with a valve, one turning into the hull."""
    g = np.random.default_rng(seed)
    y = -0.28 * (n - 1)
    mats = ["steel", "hull_white", "blue_grey", "hull_orange", "steel"]
    for i in range(n):
        r = 0.07 + 0.08 * g.random()
        z, mat = 0.2 + r, mats[(i + seed) % 5]
        if i == n - 1:  # goes in through a collar part of the way along
            x = w * 0.18
            m.tube(mat, [(-w / 2, y, z), (x - 0.3, y, z), (x - 0.1, y, z - 0.03), (x, y, z - 0.12), (x + 0.03, y, -0.02)], r, 14, caps=False)
            m.cyl("steel_dark", r + 0.09, 0.05, (x + 0.02, y, 0), rx(90), seg=18)
        else:
            m.rod(mat, (-w / 2, y, z), (w / 2, y, z), r, seg=14)
        if i == 1:
            m.cyl("steel_dark", r + 0.07, 0.3, (-w * 0.2 - 0.15, y, z), rz(-90), seg=14)
            m.rod("steel", (-w * 0.2, y, z), (-w * 0.2, y, z + 0.32), 0.03)
            a = np.linspace(0, 2 * math.pi, 17)
            m.tube("red", np.column_stack([-w * 0.2 + 0.17 * np.cos(a), y + 0.17 * np.sin(a), 0 * a + z + 0.32]), 0.018, 6, caps=False)
            m.box("red", (0.33, 0.03, 0.02), (-w * 0.2, y, z + 0.32), bevel=0)
        y += 0.56
    for x, k in ((-w / 2, n), (w / 2, n - 1)):  # every run starts and ends in a box on the hull
        m.box("hull_grey", (0.34, 0.56 * k - 0.04, 0.52), (x, -0.28 * (n - k), 0.25), bevel=0.04)
    for x in np.arange(-w / 2 + 0.7, w / 2, 2.2):
        m.box("steel_dark", (0.09, 0.56 * n, 0.08), (x, 0, 0.05), bevel=0.01)
        for i in range(n):
            if i < n - 1 or x < w * 0.18:
                m.box("steel_dark", (0.07, 0.3, 0.12), (x, -0.28 * (n - 1) + 0.56 * i, 0.14), bevel=0.01)


@put
def hatch(m, label="ACCESS", h=2.3):
    """Crew door for suits: thick frame, round-cornered leaf, wheel, hinges, grab rails, a step and a lamp."""
    plate(m, "hull_orange", 2.1, h + 0.7, 0.04, 0.4)
    plate(m, "steel_dark", 1.75, h + 0.36, 0.16, 0.36, hole=(1.3, h - 0.08, 0.28))
    bolts(m, 1.55, h + 0.16, 0.36, 0.16, 0.026)
    plate(m, "hull_white", 1.27, h - 0.11, 0.10, 0.26)
    plate(m, "hull_grey", 0.95, h * 0.36, 0.125, 0.14, at=(0, -h * 0.25, 0))
    a = np.linspace(0, 2 * math.pi, 25)
    m.tube("steel", np.column_stack([0.2 * np.cos(a), 0.2 * np.sin(a) + 0.16, 0 * a + 0.26]), 0.02, 8, caps=False)
    for k in range(3):
        d = rz(120 * k + 30) @ np.array([0.2, 0, 0])
        m.rod("steel", (0, 0.16, 0.26), d + (0, 0.16, 0.26), 0.014)
    m.cyl("steel_dark", 0.06, 0.2, (0, 0.16, 0.08), rx(90), seg=14)
    plate(m, "glass_dark", 0.4, 0.4, 0.11, 0.19, at=(0, h * 0.33, 0))
    for y in (-h * 0.3, h * 0.3):
        m.rod("steel", (-0.7, y - 0.14, 0.2), (-0.7, y + 0.14, 0.2), 0.045, seg=10, caps=True)
        m.box("steel", (0.24, 0.1, 0.05), (-0.6, y, 0.17), bevel=0.01)
    for s in (-1, 1):
        x = s * 1.28
        m.tube("yellow", [(x, -h * 0.4, 0), (x, -h * 0.4, 0.17), (x, -h * 0.38, 0.2), (x, h * 0.38, 0.2), (x, h * 0.4, 0.17), (x, h * 0.4, 0)], 0.028, 10)
    m.box("grating", (1.7, 0.02, 0.6), (0, -h / 2 - 0.5, 0.3), bevel=0)
    for s in (-1, 1):
        m.beam("steel_dark", (s * 0.8, -h / 2 - 0.52, 0.58), (s * 0.8, -h / 2 - 1.0, 0.0), 0.05)
        m.beam("steel_dark", (s * 0.83, -h / 2 - 0.52, 0), (s * 0.83, -h / 2 - 0.52, 0.6), 0.05)
    m.box("steel_dark", (0.5, 0.14, 0.2), (0, h / 2 + 0.55, 0.1), bevel=0.03)
    m.box("lamp_amber", (0.4, 0.02, 0.1), (0, h / 2 + 0.478, 0.12), bevel=0)
    m.text("black", label, 0.17, (0, -h / 2 - 0.27, 0.04), depth=0.001, track=0.08)


@put
def vents(m, w=2.4, h=1.6):
    """Louvred grille with a deep frame."""
    plate(m, "hull_white", w + 0.4, h + 0.4, 0.14, 0.14, hole=(w, h, 0.06))
    bolts(m, w + 0.24, h + 0.24, 0.45, 0.14)
    m.box("black", (w, h, 0.01), (0, 0, 0.01), bevel=0)
    n = int(h / 0.16)
    for i in range(n):
        m.box("steel_dark", (w, 0.012, 0.15), (0, -h / 2 + h * (i + 0.5) / n, 0.075), rx(38), bevel=0)
    m.box("steel_dark", (0.05, h, 0.13), (0, 0, 0.07), bevel=0)


@put
def cabinet(m, w=1.4, h=2.0, d=0.6, label="", mat="hull_white"):
    """Equipment box on feet, with a door, latches, a cable gland and a plate."""
    m.box(mat, (w, h, d), (0, 0, d / 2 + 0.07), bevel=0.05)
    for x in (-w * 0.35, w * 0.35):
        m.box("steel_dark", (0.12, h * 0.9, 0.08), (x, 0, 0.04), bevel=0)
    plate(m, "hull_grey", w * 0.8, h * 0.74, 0.02, 0.07, at=(0, -h * 0.04, d + 0.07))
    for y in (-h * 0.22, h * 0.14):
        m.box("steel", (0.05, 0.14, 0.04), (w * 0.34, y, d + 0.11), bevel=0.01)
    m.tube("rubber", [(-w * 0.2, h / 2 - 0.02, d * 0.5), (-w * 0.2, h / 2 + 0.2, d * 0.5), (-w * 0.24, h / 2 + 0.35, d * 0.3), (-w * 0.25, h / 2 + 0.4, -0.02)], 0.05, 10)
    if label:
        m.text("black", label, 0.13, (0, h * 0.18, d + 0.09), depth=0.001)


@put
def bottles(m, n=3, length=3.0, mat="white"):
    """Round-ended gas bottles side by side along X, in cradles, with a feed pipe."""
    r = 0.38
    prof = [(0, 0), (r * 0.5, 0.05), (r * 0.87, 0.19), (r, r), (r, length - r), (r * 0.87, length - 0.19), (r * 0.5, length - 0.05), (0, length)]
    for i in range(n):
        y = (i - (n - 1) / 2) * 0.92
        m.lathe(mat, prof, (-length / 2, y, r + 0.14), rz(-90), seg=22, crease=70)
        m.lathe("hull_orange", [(r + 0.004, 0), (r + 0.004, 0.16)], (-length * 0.3, y, r + 0.14), rz(-90), seg=22)
        m.rod("steel", (length / 2 - 0.03, y, r + 0.14), (length / 2 + 0.25, y, r + 0.14), 0.05, seg=10)
    m.rod("steel", (length / 2 + 0.25, -(n - 1) * 0.46 - 0.05, r + 0.14), (length / 2 + 0.25, (n - 1) * 0.46 + 0.05, r + 0.14), 0.06, seg=10, caps=True)
    m.rod("steel", (length / 2 + 0.25, 0, 0), (length / 2 + 0.25, 0, r + 0.14), 0.05, seg=10)
    for x in (-length * 0.2, length * 0.24):
        m.box("steel_dark", (0.14, n * 0.92, 0.3), (x, 0, 0.15), bevel=0.02)
        for i in range(n):
            m.lathe("steel_dark", [(r + 0.012, -0.05), (r + 0.012, 0.05)], (x, (i - (n - 1) / 2) * 0.92, r + 0.14), rz(-90), seg=22)


@put
def ladder(m, h=8.0):
    """Hand-over-hand rail for suits: two uprights, rungs, stand-offs."""
    for s in (-1, 1):
        m.rod("yellow", (s * 0.25, -h / 2, 0.24), (s * 0.25, h / 2, 0.24), 0.03, seg=8, caps=True)
        for y in np.arange(-h / 2 + 0.3, h / 2, 2.4):
            m.rod("steel_dark", (s * 0.25, y, 0), (s * 0.25, y, 0.24), 0.025, seg=6)
    for y in np.arange(-h / 2 + 0.2, h / 2, 0.36):
        m.rod("steel", (-0.25, y, 0.24), (0.25, y, 0.24), 0.018, seg=6)


@put
def flood(m, down=True):
    """Floodlight on an arm, shining along the hull."""
    s = -1 if down else 1
    m.box("steel_dark", (0.3, 0.3, 0.06), (0, 0, 0.03), bevel=0.02)
    m.rod("steel_dark", (0, 0, 0.03), (0, 0, 0.75), 0.05, seg=8)
    m.box("steel_dark", (0.7, 0.2, 0.3), (0, 0, 0.85), rx(25 * s), bevel=0.04)
    m.box("lamp_cool", (0.6, 0.012, 0.22), (0, 0.1 * s, 0.85 - 0.0), rx(25 * s), bevel=0)


def frame(m, a, b, out, w=0.7, d=0.5, mat="hull_grey"):
    """Frame from a to b on a hull whose outward direction is `out`: a web, a wide outer flange with a lip, and gussets."""
    a, b, out = (np.asarray(v, float) for v in (a, b, out))
    L = np.linalg.norm(b - a)
    y = (b - a) / L
    r = np.column_stack([np.cross(y, out), y, out])
    q = Mesh()
    q.box(mat, (w * 0.45, L, d), (0, 0, d / 2), bevel=0)
    q.box(mat, (w, L, 0.1), (0, 0, d), bevel=0.025)
    q.box("hull_dark", (w * 0.34, L, 0.02), (0, 0, d + 0.055), bevel=0)
    q.box("steel_dark", (w * 1.25, L, 0.05), (0, 0, 0.025), bevel=0)
    for k in range(max(1, round(L / 2.6))):
        yy = -L / 2 + L * (k + 0.5) / max(1, round(L / 2.6))
        q.box(mat, (w * 0.95, 0.05, d - 0.05), (0, yy, d / 2), bevel=0)
    m.merge(q, (a + b) / 2, r, col=False)


def fit(m, kind, at, rot, w, h, i=0):
    """Fill a bay w by h with something chosen by name."""
    if kind in SMALL:
        q = Mesh()
        _fit(q, kind, at, rot, w, h, i)
        return m.merge(seen_to(q, 450), col=False)
    return _fit(m, kind, at, rot, w, h, i)


SMALL = ("pipes", "hatch", "cabinets", "bottles", "vents")


def _fit(m, kind, at, rot, w, h, i):
    at = np.asarray(at, float)
    p = lambda x, y: at + rot @ np.array([x, y, 0.0])
    if kind == "windows":
        n = max(2, min(5, int((w - 0.8) / 1.35)))
        windows(m, p(0, 0), rot, n, lit=[(1, 1, 0, 1, 1), (0, 1, 1, 0, 1), (1, 0, 1, 1, 0)][i % 3])
    elif kind == "windows2":
        n = max(2, min(5, int((w - 0.8) / 1.35)))
        for s in (-1, 1):
            windows(m, p(0, s * 1.15), rot, n, h=0.9, lit=[(1, 0, 1, 1, 0), (1, 1, 0, 1, 1)][(i + s) % 2])
    elif kind == "radiator":
        radiator(m, p(0, 0), rot, w - 1.4, h - 1.0)
    elif kind == "pipes":
        pipes(m, p(0, 0), rot, w, 4, i)
    elif kind == "hatch":
        hatch(m, p(-w * 0.22, 0), rot, f"ACCESS {i % 9 + 1}")
        cabinet(m, p(w * 0.2, 0.2), rot, 1.5, 2.2, 0.55, "POWER")
    elif kind == "vents":
        for s in (-1, 1):
            vents(m, p(s * w * 0.22, 0), rot, w * 0.32, min(2.0, h * 0.5))
    elif kind == "bottles":
        bottles(m, p(-0.2, 0), rot, min(4, int((h - 0.8) / 0.95)), min(4.6, w - 2.2))
    elif kind == "cabinets":
        for k, (x, ww, hh) in enumerate(((-w * 0.3, 1.5, 2.4), (-w * 0.05, 1.1, 1.7), (w * 0.24, 2.0, 2.0))):
            cabinet(m, p(x, 0), rot, ww, hh, 0.5 + 0.15 * k, ("PUMP", "", "COOLING")[k], ("hull_white", "hull_grey", "hull_white")[k])
    elif kind == "plate":
        q = Mesh()
        plate(q, "hull_white", w - 1.0, h - 0.9, 0.05, 0.35)
        bolts(q, w - 1.2, h - 1.1, 0.5, 0.05)
        m.merge(q, at, rot, col=False)
    elif kind == "plate_orange":
        q = Mesh()
        plate(q, "hull_orange", w - 1.0, h - 0.9, 0.05, 0.35)
        bolts(q, w - 1.2, h - 1.1, 0.5, 0.05)
        m.merge(q, at, rot, col=False)
