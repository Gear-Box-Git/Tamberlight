"""Builds what some people have on their heads: client/assets/character/extras_body_*.glb and their LODs.

    TL_CHAR_SRC=/tmp/src python art/character/extras.py [name ...]

Beards and moustaches, glasses, goggles, a head lamp and hats, each its own mesh, fitted to that person's head and
the hair on it. PersonFace picks from them with PersonRig.add_parts(). Beards carry the same face shapes as the head.
Names ending in _up, and hats, come off when a helmet goes on.
"""
import os
import sys

import numpy as np
import scipy.ndimage as ndi
from scipy.spatial import cKDTree

import body
import groom
import mh
from body import OUT, normal_map, jpg, png
from groom import UP, grid, head_weight, join, pick, shade, smooth, strips, unit
from people import PEOPLE, shaped

PLAIN = (0, 0, 1, 1)


# ---------------------------------------------------------------- beards

class Jaw:
    """Where a beard grows, and which way it lies."""

    def __init__(self, s, sc, head, eye):
        self.sc, self.nose = sc, None
        self.nose, self.mouth = body.nose_and_mouth(s, head, eye)
        area = body.beard_area(sc.at, self.nose, self.mouth, eye)
        # MakeHuman's own sliders know which vertices are lips.
        size = np.zeros(13380)
        for t in ("upperlip", "lowerlip"):
            i, d = mh.load_target(f"mouth/mouth-{t}-volume-incr")
            k = i < 13380
            size[i[k]] = np.maximum(size[i[k]], np.linalg.norm(d[k], axis=1))
        lips = s.verts[:13380][size > 0.45 * size.max()]
        self.off_lips = cKDTree(lips).query(sc.at)[0]
        area = area * smooth(self.off_lips, 0.0022, 0.0055)
        # Not on the nose, nor in the nostrils.
        q = sc.at
        on_nose = smooth(-np.abs(q[:, 0] - self.nose[0]), -0.027, -0.021) * smooth(q[:, 1], self.nose[1] - 0.0145, self.nose[1] - 0.0115)
        self.area = area * (1 - on_nose)
        self.lip = smooth(q[:, 1], self.mouth[1] + 0.001, self.mouth[1] + 0.005) * smooth(-np.abs(q[:, 0] - self.nose[0]), -0.036, -0.027)

    def grow(self, names, rng, kind, count, k=4, wide=1.0, grey=0.0):
        """`kind`: full, short or moustache."""
        sc, nose, mouth = self.sc, self.nose, self.mouth
        q = sc.at
        lip = self.lip
        want = self.area * (lip if kind == "moustache" else 1.0)
        i = sc.roots(count, np.where(want > 0.12, want + 0.6 * lip, 0), 0.0013 * wide)
        p, n, a = q[i], sc.n[i], want[i]
        above = lip[i]
        out = np.abs(p[:, 0] - nose[0])
        chin = smooth(-p[:, 1], -mouth[1] + 0.008, -mouth[1] + 0.045) * smooth(-out, -0.055, -0.015)
        size = {"full": 0.015 + 0.015 * chin, "short": 0.0085 + 0.004 * chin, "moustache": np.full(len(i), 0.013)}[kind]
        size = np.where(above > 0.5, {"full": 0.0125, "short": 0.006, "moustache": 0.0135}[kind], size)
        size = size * (0.45 + 0.55 * smooth(a, 0.1, 0.8)) * rng.uniform(0.75, 1.15, len(i))
        # Trimmed over the mouth.
        size = np.where(above > 0.5, np.minimum(size, 0.005 + np.maximum(p[:, 1] - mouth[1] - 0.004, 0) * 1.1 + 0.010 * smooth(out, 0.014, 0.028)), size)
        side = np.sign(p[:, 0] - nose[0]) * smooth(out, 0.0005, 0.006)
        down = np.stack([0.25 * side, np.full(len(i), -1.0), np.full(len(i), -0.10)], 1)
        over = np.stack([side * 1.1, -0.45 - 0.5 * smooth(out, 0.012, 0.028), np.full(len(i), -0.1)], 1)
        way0 = unit(down * (1 - above[:, None]) + over * above[:, None] + rng.normal(0, 0.13, (len(i), 3)))
        lift = {"full": 0.42, "short": 0.75, "moustache": 0.38}[kind] * rng.uniform(0.7, 1.3, len(i))
        layer = rng.uniform(0.0006, {"full": 0.0075, "short": 0.0036, "moustache": 0.0038}[kind], len(i))
        path, nor = [p - n * 0.0008], [n]
        lie = unit(way0 - n * (way0 * n).sum(1, keepdims=True))
        way, at = unit(lie + n * lift[:, None]), path[0]
        for _ in range(k - 1):
            at = at + way * (size / (k - 1))[:, None]
            base, nn, h = sc.surface(at)
            free = (chin * (kind == "full"))[:, None]                # below the chin hair hangs clear of the throat
            on = base + nn * np.maximum(np.minimum(h, layer + 0.001), 0.0008)[:, None]
            at = np.where(h[:, None] < 0.0008, on, on * (1 - free) + at * free)
            lie = unit(way0 - nn * (way0 * nn).sum(1, keepdims=True) * (1 - free))
            way = unit(way * 0.5 + lie)
            path.append(at)
            nor.append(unit(nn + n))
        path, nor = np.stack(path, 1), np.stack(nor, 1)
        along = unit(np.gradient(path, axis=1))
        across = unit(np.cross(along, nor))
        roll = rng.normal(0, 0.3, len(i))[:, None, None]
        across = unit(across * np.cos(roll) + nor * np.sin(roll))
        width = {"full": 0.0085, "short": 0.0070, "moustache": 0.0062}[kind] * wide * rng.uniform(0.75, 1.25, len(i))[:, None] * np.linspace(1, 0.8, k)[None]
        edge = a < 0.45
        tiles = np.where(edge[:, None], pick(rng, groom.SPARSE, len(i)), pick(rng, groom.SHORT, len(i)))
        tiles[edge, 3] = 0.22
        m = strips(path, across, nor, width, tiles, shade(rng, len(i), k, 0.68 + 0.32 * layer / layer.max(), 0.16, grey),
                   head_weight(names, path.shape[:2]))
        m["strand"] = 2 * k
        return m

    def shade_under(self, head, kind):
        """A thin skin of hair beneath, thinning out towards its edge, so no bare skin shows between the locks."""
        near = self.sc.tree.query(head["pos"], 4)
        way = (near[0] < 0.004)
        cover = (self.area * (self.lip if kind == "moustache" else 1.0))[near[1]].mean(1) * way.all(1) * (self.sc.ear < 0.3)
        t = head["tris"][cover[head["tris"]].max(1) > 0.05]
        used, inv = np.unique(t, return_inverse=True)
        p, n, c = head["pos"][used], head["normal"][used], cover[used]
        tile = groom.SOLID
        u, v = np.abs((self.sc.angles(p)[0] / 14) % 2 - 1), np.abs((p[:, 1] / 0.03) % 2 - 1)
        uv = np.stack([tile[0] + (0.1 + 0.8 * u) * tile[2], tile[1] + (0.05 + 0.9 * v) * tile[3]], 1)
        tone = {"full": 0.42, "short": 0.40, "moustache": 0.45}[kind]
        return dict(pos=p + n * (0.0004 + 0.0008 * c)[:, None], normal=n, uv=uv, weights=head["weights"][used], tris=inv.reshape(-1, 3),
                    color=np.concatenate([np.full((len(p), 3), tone), smooth(c, 0.05, 0.75)[:, None] * 0.98], 1))


def far_beard(under, tris, off):
    """The skin of hair alone, in a few triangles, for far away."""
    m = body.decimate(under, tris)
    _, near = cKDTree(under["pos"]).query(m["pos"])
    m["color"] = (under["color"][near] * [1.5, 1.5, 1.5, 2.2]).clip(0, 1)
    m["pos"] = m["pos"] + m["normal"] * off
    return m


def ride(m, s, eyes):
    """Gives a beard the head's face shapes: every hair goes with its root."""
    k = m.pop("strand")
    root = m["pos"].reshape(-1, k, 3)[:, :2].mean(1).repeat(k, 0)
    at = {"pos": root}
    body.faces(s, eyes)(at)
    # Only those that move it, and without normals: a hair moves as one.
    m["shapes"] = {n: (d, None) for n, (d, _) in at["shapes"].items() if np.abs(d).max() > 0.0008}
    return m


# ---------------------------------------------------------------- things to wear

class Hull:
    """How far hair and skin reach from the middle of the head, every way."""

    def __init__(self, sc, hair):
        self.c = sc.c
        p = np.concatenate([sc.at, hair[:, :3]]) - sc.c
        r = np.linalg.norm(p, axis=1)
        az, el = np.arctan2(p[:, 0], -p[:, 2]), np.arcsin(p[:, 1] / r)
        i, j = ((np.degrees(az) + 180) / 5).astype(int) % 72, ((np.degrees(el) + 90) / 5).astype(int).clip(0, 35)
        g = np.zeros((72, 36))
        np.maximum.at(g, (i, j), r)
        g = np.where(g > 0, g, np.median(r))
        g = ndi.maximum_filter(g, (3, 3), mode=("wrap", "nearest"))
        g[:, 34:] = g[:, 34:].max()
        self.g = ndi.gaussian_filter(g, (1.4, 1.2), mode=("wrap", "nearest"))

    def reach(self, az, el):
        """`az` from straight ahead (0) towards +X, and `el` up, in degrees."""
        az, el = np.broadcast_arrays(np.asarray(az, float), np.asarray(el, float))
        at = [((az.ravel() + 180) / 5 - 0.5) % 72, ((el.ravel() + 90) / 5 - 0.5).clip(0, 35)]
        return ndi.map_coordinates(np.concatenate([self.g, self.g[:1]]), at, order=1).reshape(az.shape)

    def at(self, az, el, off=0.0):
        az, el = np.broadcast_arrays(np.asarray(az, float), np.asarray(el, float))
        a, e = np.radians(az), np.radians(el)
        way = np.stack([np.sin(a) * np.cos(e), np.sin(e), -np.cos(a) * np.cos(e)], -1)
        return self.c + way * (self.reach(az, el) + off)[..., None]

    def out(self, p, off):
        """Points `p`, moved out to at least `off` over the hair."""
        d = p - self.c
        r = np.linalg.norm(d, axis=-1)
        az, el = np.degrees(np.arctan2(d[..., 0], -d[..., 2])), np.degrees(np.arcsin(d[..., 1] / r))
        return self.c + d * (np.maximum(r, self.reach(az, el) + off) / r)[..., None]


def sheet(pos, names, shut=True):
    """A grid of points (n, k, 3) as a smooth surface facing away from `pos`'s middle, uv across it."""
    a, b = np.gradient(pos, axis=0), np.gradient(pos, axis=1)
    if shut:                                       # the last column is the first again
        wrap = (pos[:, 1] - pos[:, -2]) / 2
        b = b.copy()
        b[:, 0] = b[:, -1] = wrap
    n = np.cross(a, b)
    size = np.linalg.norm(n, axis=-1, keepdims=True)
    n = np.where(size > 1e-12, n / np.maximum(size, 1e-12), UP)
    mid = pos.reshape(-1, 3).mean(0)
    if ((pos - mid) * n).sum() < 0:
        n = -n
    return grid(pos, n, np.ones((*pos.shape[:2], 4)), names, tile=PLAIN)


def rod(path, wide, high, names, sides=8, up=UP, closed=False):
    """A bar of oval section along `path`."""
    path = np.asarray(path, float)
    along = unit(np.gradient(path, axis=0) if not closed else np.roll(path, -1, 0) - np.roll(path, 1, 0))
    up = np.broadcast_to(np.asarray(up, float), path.shape)
    x = unit(np.cross(along, up))
    y = np.cross(x, along)
    if closed:
        path, x, y = (np.concatenate([v, v[:1]]) for v in (path, x, y))
    t = np.linspace(0, 2 * np.pi, sides + 1)[None, :, None]
    # Rounded-off corners: a super-ellipse.
    c, d = (np.sign(f(t)) * np.abs(f(t)) ** 0.7 for f in (np.cos, np.sin))
    pos = path[:, None] + x[:, None] * c * wide / 2 + y[:, None] * d * high / 2
    nor = unit(x[:, None] * np.cos(t) + y[:, None] * np.sin(t))
    m = grid(pos, nor, np.ones((*pos.shape[:2], 4)), names, tile=PLAIN)
    if closed:
        return m
    ends = []
    for k, sg in ((0, -1), (-1, 1)):
        ring = pos[k]
        flat = np.stack([ring, np.repeat(ring.mean(0)[None], len(ring), 0)])
        ends.append(grid(flat, np.broadcast_to(along[k] * sg, flat.shape), np.ones((*flat.shape[:2], 4)), names, tile=PLAIN))
    return join([m, *ends])


def disc(rim, normal, names, bulge=0.0):
    """A filled outline `rim` (k, 3), its last point the first again."""
    mid = rim.mean(0)
    s = np.linspace(1, 0, 4)[:, None, None]
    pos = mid + (rim - mid)[None] * s + normal * bulge * (1 - s ** 2)
    nor = unit(normal + (rim - mid)[None] * s * bulge * 60)
    return grid(pos, nor, np.ones((*pos.shape[:2], 4)), names, tile=PLAIN)


def outline(wide, high, square, turns=24, drop=0.0):
    """A lens shape in x and y: `square` 1 is an ellipse, less is boxier. The outer top corner is a bit higher."""
    t = np.linspace(0, 2 * np.pi, turns, endpoint=False)
    x, y = (np.sign(f(t)) * np.abs(f(t)) ** square for f in (np.cos, np.sin))
    return np.stack([x * wide / 2 * (1 + 0.06 * y), y * high / 2 + drop * x], 1)


def frame(put, names, half_gap, detail=1.0):
    """The front of a pair of glasses. `put` places points given in its own plane: x to the side, y up, z out.
    Returns (frame, lenses, hinges)."""
    solid, glass, hinge = [], [], []
    for sg in (-1, 1):
        o = outline(0.047, 0.036, 0.78, int(24 * detail), 0.0010)
        x = sg * (half_gap + o[:, 0])
        # The front wraps a little round the face.
        pts = np.stack([x, o[:, 1], -0.0035 * (np.abs(x) / 0.055) ** 2], 1)
        rim = put(pts)
        out = put(pts + [0, 0, 1]) - rim
        solid.append(rod(rim, 0.0036, 0.0030, names, max(int(8 * detail), 4), up=out, closed=True))
        glass.append(disc(np.concatenate([rim, rim[:1]]), unit(out.mean(0)), names, 0.0012))
        far = pts[np.argmax(np.abs(pts[:, 0]))]
        hinge.append(put((far + [sg * 0.004, 0.006, -0.002])[None])[0])
        lug = far * [1, 1, 1] + [0, 0.006, 0]
        solid.append(rod(put(np.stack([lug, far + [sg * 0.004, 0.006, -0.002]])), 0.0026, 0.0046, names, max(int(8 * detail), 4)))
    x = np.linspace(-1, 1, max(int(7 * detail), 3))
    w = half_gap - 0.0215
    solid.append(rod(put(np.stack([x * w, 0.0065 + 0.0022 * (1 - x ** 2), 0.0008 * (1 - x ** 2)], 1)), 0.0028, 0.0034, names, max(int(8 * detail), 4)))
    return solid, glass, hinge


def ears(sc):
    """Where the arms of glasses rest: over the root of each ear, by side -1 and 1."""
    p = sc.head["pos"]
    out = {}
    for sg in (-1, 1):
        e = p[(sc.ear > 0.6) & (p[:, 0] * sg > 0)]
        top = e[:, 1].max()
        near = e[e[:, 1] > top - 0.012]
        # As close to the skull as the ear begins.
        out[sg] = np.array([sg * np.abs(near[:, 0]).min(), top - 0.004, near[:, 2].mean()])
    return out


def arms(hull, sc, hinge, names, off, detail):
    ear, parts = ears(sc), []
    for h in hinge:
        e = ear[np.sign(h[0])]
        t = np.linspace(0, 1, max(int(9 * detail), 5))[:, None]
        line = h * (1 - t) + e * t
        base, n, height = sc.surface(line)
        line = np.where((t > 0.15) & (height[:, None] < off), base + n * off, line)
        hook = line[-1] + np.array([[0, -0.004, 0.012], [0, -0.016, 0.020]])
        base, n, height = sc.surface(hook)
        hook = np.where(height[:, None] < 0.002, base + n * 0.002, hook)
        parts.append(rod(np.concatenate([line, hook]), 0.0022, 0.0040, names, max(int(8 * detail), 4)))
    return parts


def glasses(sc, hull, eyes, nose, names, detail):
    """Reading glasses on the nose."""
    mid = np.mean([c for c, _ in eyes], 0)
    front = min((c - r)[2] for c, r in eyes)
    # The bridge of the nose, where the pads would sit.
    p = sc.whole_at[(np.abs(sc.whole_at[:, 0] - nose[0]) < 0.0025) & (np.abs(sc.whole_at[:, 1] - mid[1] + 0.001) < 0.003)]
    z = min(p[:, 2].min() - 0.0024, front - 0.0125)
    lean = np.radians(7)

    def put(q):
        y, zz = q[:, 1] * np.cos(lean) + q[:, 2] * np.sin(lean), q[:, 2] * np.cos(lean) - q[:, 1] * np.sin(lean)
        return np.stack([mid[0] + q[:, 0], mid[1] - 0.003 + y, z - zz], 1)
    solid, glass, hinge = frame(put, names, np.abs(eyes[0][0][0] - eyes[1][0][0]) / 2 + 0.0005, detail)
    return solid + arms(hull, sc, hinge, names, 0.0022, detail), glass


def pushed_up(hull, el, off):
    """Places flat things against the hair above the brow, `el` degrees up."""
    c = hull.at(0, el, off)
    n = unit(np.array([0, np.sin(np.radians(el - 8)), -np.cos(np.radians(el - 8))]))
    y = unit(np.cross([1.0, 0, 0], n))
    y *= np.sign(y[1])

    def put(q):
        return c + q[:, :1] * np.array([1.0, 0, 0]) + q[:, 1:2] * y + q[:, 2:] * n
    return put


def glasses_up(sc, hull, names, detail):
    base = pushed_up(hull, 41, -0.001)
    solid, glass, hinge = frame(base, names, 0.031, detail)
    ear = ears(sc)
    for h in hinge:
        e = ear[np.sign(h[0])]
        t = np.linspace(0, 1, max(int(9 * detail), 5))[:, None]
        line = h * (1 - t) + e * t
        line = np.where((t > 0.05) & (t < 0.95), hull.out(line, -0.005), line)
        solid.append(rod(line, 0.0022, 0.0040, names, max(int(8 * detail), 4)))
    return solid, glass


def strap(hull, names, front, back, wide=0.022, turns=40):
    """An elastic band round the head, from `front` degrees up over the brow to `back` degrees behind."""
    az = np.linspace(-180, 180, turns + 1)
    el = back + (front - back) * (0.5 + 0.5 * np.cos(np.radians(az)))
    tilt = np.degrees(wide / 2 / 0.095)
    rows = [hull.at(az, el + d * tilt, o) for d, o in ((1, 0.0002), (0.94, 0.0024), (-0.94, 0.0024), (-1, 0.0002))]
    return sheet(np.stack(rows), names)


def goggles(sc, hull, names, detail):
    """Welder's goggles, pushed up."""
    turns = max(int(20 * detail), 10)
    put = pushed_up(hull, 46, 0.010)
    solid, glass = [], []
    for sg in (-1, 1):
        t = np.linspace(0, 2 * np.pi, turns + 1)
        flat = np.stack([sg * 0.0305 + 0 * t, 0 * t, 0 * t], 1)
        ring = lambda r, z: flat + np.stack([np.cos(t) * r, np.sin(t) * r, z + 0 * t], 1)
        skew = lambda r: ring(r, 0) * [1, 1, 0] + np.array([0, 0, 1.0]) * (-0.030 * (np.abs(ring(r, 0)[:, :1]) / 0.055) ** 2)
        rows = [put(skew(0.0265) + [0, 0, -0.012]), put(skew(0.0262) + [0, 0, 0.002]), put(skew(0.0245) * [1, 1, 0.75] + [0, 0, 0.010]),
                put(skew(0.0245) * [1, 1, 0.75] + [0, 0, 0.0135]), put(skew(0.0212) * [1, 1, 0.75] + [0, 0, 0.0135]), put(skew(0.0205) * [1, 1, 0.75] + [0, 0, 0.0105])]
        solid.append(sheet(np.stack(rows), names))
        glass.append(disc(rows[-1], unit(np.cross(rows[-1][turns // 4] - rows[-1][0], rows[-1][turns // 2] - rows[-1][0])) * -1, names, 0.0))
        for g in glass[-1:]:
            if (g["normal"].mean(0) @ (put(np.array([[0, 0, 1.0]])) - put(np.array([[0, 0, 0.0]])))[0]) < 0:
                g["normal"] *= -1
                g["tris"] = g["tris"][:, ::-1]
    solid.append(rod(put(np.array([[-0.008, 0, 0.006], [0, 0, 0.0075], [0.008, 0, 0.006]])), 0.006, 0.010, names, 8))
    return solid, glass, [strap(hull, names, 46, 34 if sc.style in ("ponytail", "bun") else 14, 0.024, 40 if detail == 1 else 16)]


def lamp(sc, hull, names, detail):
    """A head lamp on a band."""
    put = pushed_up(hull, 42, 0.004)
    t = np.linspace(0, 2 * np.pi, max(int(24 * detail), 10) + 1)
    c, d = (np.sign(f(t)) * np.abs(f(t)) ** 0.45 for f in (np.cos, np.sin))
    ring = lambda w, h, z: put(np.stack([c * w, d * h, z + 0 * t], 1))
    rows = [ring(0.031, 0.018, -0.010), ring(0.031, 0.018, 0.012), ring(0.029, 0.016, 0.015), ring(0.022, 0.0125, 0.015), ring(0.021, 0.0115, 0.0125)]
    face = np.stack([c * 0.021, d * 0.0115, 0.0125 + 0 * t], 1)
    n = unit((put(np.array([[0, 0, 1.0]])) - put(np.array([[0, 0, 0.0]])))[0])
    return [sheet(np.stack(rows), names)], [disc(put(face), n, names)], [strap(hull, names, 42, 34 if sc.style in ("ponytail", "bun") else 16, 0.026, 40 if detail == 1 else 16)]


def edge_line(front, side, back):
    return lambda az: np.interp(np.abs(az), [0, 45, 95, 140, 180], [front, (front * 2 + side) / 3, side, (side + back) / 2, back])


def hats(sc, hull, hair, names, detail):
    behind = 26 if sc.style in ("ponytail", "bun") else 2          # above whatever the hair is tied into
    turns, rows = (48, 14) if detail == 1 else (18, 6)
    az = np.linspace(-180, 180, turns + 1)
    out = {}
    # A knitted cap with a turned-up edge.
    low = edge_line(34, 17 if behind > 20 else 15, behind + 2)
    fold = [hull.at(az, low(az) + a, o) for a, o in ((0.5, 0.001), (-0.6, 0.004), (1.5, 0.0075), (13, 0.0078), (15.5, 0.0055))]
    crown = [hull.at(az, low(az) + 14 + (90 - low(az) - 14) * x, 0.0042 + 0.004 * np.sin(np.pi * x)) for x in np.linspace(0, 1, rows)]
    crown[-1] = np.repeat(crown[-2].mean(0)[None], turns + 1, 0) + [0, 0.0015, 0]
    out["hat_knit"] = np.stack(fold + crown)
    # A straw hat and a hard hat: round shells that keep their own shape and stand on the hair.
    for name, brim in (("hat_straw", 0.075), ("hat_hard", 0.016)):
        level, lean = (31.0, 4) if name == "hat_straw" else (11.0, 9)
        ring = hull.at(az, np.maximum(level + lean * np.cos(np.radians(az)), behind + 2 if behind > 20 else 0), 0.004)
        mid = (ring.min(0) + ring.max(0)) / 2
        rx, rz = np.ptp(ring[:, 0]) / 2, np.ptp(ring[:, 2]) / 2
        top = hull.at(az, 90, 0.0)[0][1]
        tilt = np.polyfit(ring[:, 2], ring[:, 1], 1)[0] * 0.8
        a = np.radians(az)
        x, z = np.sin(a), -np.cos(a)

        def round_(r, y):
            px, pz = x * rx * r if np.ndim(r) == 0 else x * rx * r, z * rz * r
            return np.stack([mid[0] + px, mid[1] + y + pz * tilt, mid[2] + pz], 1)
        high = top - mid[1]
        if name == "hat_straw":
            wide = lambda b: 1 + b / rx
            wave = 0.004 * np.sin(2 * a + 0.6)
            pos = [round_(1.0, 0.000), round_(wide(brim * 0.5), -0.0045 + 0.5 * wave), round_(wide(brim), -0.013 + wave), round_(wide(brim + 0.0015), -0.0115 + wave),
                   round_(wide(brim), -0.010 + wave), round_(wide(brim * 0.5), -0.0012 + 0.5 * wave), round_(1.06, 0.0035), round_(1.045, 0.010)]
            pos += [round_(r, y * (high + 0.016)) for r, y in ((1.03, 0.45), (0.99, 0.74), (0.92, 0.90), (0.78, 0.98), (0.5, 1.0), (0.2, 0.985), (0.0, 0.98))]
        else:
            peak = 1 + (0.010 + 0.026 * smooth(np.cos(a), 0.45, 1.0)) / rx
            pos = [round_(1.03, 0.004), round_(peak, -0.004), round_(peak + 0.02, -0.0025), round_(peak, 0.000), round_(1.10, 0.0065)]
            ribs = 1 + 0.02 * np.exp(-(np.sin(a) / 0.16) ** 2)
            pos += [round_(np.sqrt(max(1 - t ** 2.7, 0)) * 1.10 * (ribs if 0.3 < t < 0.97 else 1), 0.0065 + t * (high + 0.034)) for t in np.linspace(0.12, 1, rows)]
        pos = np.stack(pos)
        # The brim bends up over a bun or the root of a ponytail.
        n = 6 if name == "hat_straw" else 4
        near = cKDTree(hair[:, [0, 2]])
        for row in range(n):
            up = np.array([max([hair[i, 1] for i in q], default=-9) for q in near.query_ball_point(pos[row][:, [0, 2]], 0.012)])
            need = np.where(np.abs(az) > 90, (up + 0.005 - pos[row][:, 1]).clip(0, 0.05), 0)
            need = ndi.gaussian_filter1d(ndi.maximum_filter1d(need[:-1], 5, mode="wrap"), 1.6 * turns / 48, mode="wrap")
            pos[row][:, 1] += np.append(need, need[0])
        out[name] = pos
    lo, hi = out["hat_straw"][7], out["hat_straw"][8]
    band = lo + (hi - lo) * np.linspace(0.0, 0.62, 3)[:, None, None]
    d = unit((band - band.mean(1, keepdims=True)) * [1, 0, 1])
    return {k: sheet(v, names) for k, v in out.items()}, sheet(band + d * 0.0016, names)


# ---------------------------------------------------------------- cloth pictures

def knit(n=256, ribs=16):
    y, x = np.mgrid[0:n, 0:n] / n
    u, v = (x * ribs) % 1, (y * ribs + 0.5 * np.abs(((x * ribs * 2) % 1) - 0.5)) % 1
    h = np.sin(np.pi * u) ** 0.6 * (0.55 + 0.45 * np.sin(np.pi * v) ** 0.7)
    return h


def straw(n=256, k=20):
    y, x = np.mgrid[0:n, 0:n] / n
    a, b = np.abs(np.sin(np.pi * x * k)), np.abs(np.sin(np.pi * y * k))
    over = ((np.floor(x * k) + np.floor(y * k)) % 2) > 0
    return np.where(over, a ** 0.5 * (0.7 + 0.3 * b), b ** 0.5 * (0.7 + 0.3 * a))


def picture_of(h, colour, dark):
    rng = np.random.default_rng(3)
    g = dark + (1 - dark) * h + 0.05 * ndi.gaussian_filter(rng.standard_normal(h.shape), 1, mode="wrap")
    return (np.array(colour) * g[..., None]).clip(0, 1)


# ---------------------------------------------------------------- output

def build(name):
    p, s = PEOPLE[name], shaped(name)
    head, _ = body.kept_skin(s)
    body.tuck(s, head)
    eyes = [body.eye_shape(s, sd) for sd in "lr"]
    sc, hair, _, _ = body.grow(name, s, head)
    # Hats go over the hair, not over a bun.
    close = hair[""]["pos"]
    whole = np.concatenate([m["pos"] for n, m in hair.items() if n in ("", " tail")])
    hull, names = Hull(sc, close[sc.tree.query(close)[0] < 0.016]), s.names
    eye = np.mean([c for c, _ in eyes], 0)
    jaw = Jaw(s, sc, head, eye)
    curly = p["hair"] == "curls"
    img, high = groom.atlas()
    tone = np.array(p["hair_rgb"]) / 255 / (0.45 if curly else 0.62)
    grey = 0.55 if curly else p["grey"]
    for level, lod in enumerate(("", "_lod1", "_lod2")):
        g = mh.Glb(s.joints)
        detail = (1.0, 0.5, 0.4)[level]
        k = (1, 0.5, 0.125)[level]

        def plain(nm, rgb, rough, metal=0.0, **more):
            return g.material(nm, pbrMetallicRoughness=dict(baseColorFactor=[*rgb, 1.0], metallicFactor=metal, roughnessFactor=rough), **more)

        def woven(nm, h, colour, dark, repeat, strength):
            tx = dict(extensions=dict(KHR_texture_transform=dict(scale=repeat)))
            g.j["extensionsUsed"] = ["KHR_texture_transform"]
            col = g.texture(jpg(picture_of(h, colour, dark), max(int(256 * k), 64), 88), "image/jpeg")
            nor = g.texture(jpg(normal_map(h, strength), max(int(256 * k), 64), 88), "image/jpeg")
            return g.material(nm, doubleSided=True, pbrMetallicRoughness=dict(baseColorTexture=dict(index=col, **tx), metallicFactor=0.0, roughnessFactor=0.95),
                              normalTexture=dict(index=nor, **tx))

        def mesh(nm, *prims):
            if level == 2 and nm.startswith(("glasses", "goggles", "lamp")):
                return                                         # too small to see from there
            g.mesh(nm, [{**(join(m) if isinstance(m, list) else m), "material": mat} for m, mat in prims if m])

        size = max(int(img.shape[1] * k), 64)
        more = {}
        if k > 0.3:
            more["normalTexture"] = dict(index=g.texture(jpg(normal_map(ndi.gaussian_filter(high, 0.8), 2.6), size, 84), "image/jpeg"))
        t = g.texture(png(img, size, 128), "image/png")
        hairs = g.material("hair", alphaMode="MASK", alphaCutoff=0.4, doubleSided=True, **more, pbrMetallicRoughness=dict(
            baseColorTexture=dict(index=t), metallicFactor=0.0, roughnessFactor=0.7, baseColorFactor=[*(float(x) for x in tone ** 2.2), 1.0]))
        if p["gender"] == "female":
            skull = Hull(sc, s.verts[:13380][np.linalg.norm(s.verts[:13380] - sc.c, axis=1) < 0.135])
            low = jaw.mouth[1] - 0.020
            for nm, side in (("hair_bob", 0), ("hair_half", 1)):
                sc.rng = np.random.default_rng(9)
                n = (1000, 260, 90)[level]
                under = [groom.cap(sc, names, 0.0022)] if not side else []
                mesh(nm, (under + [groom.bob(sc, names, skull.reach, low, n, (9, 6, 4)[level], (1, 2.0, 3.2)[level], side)], hairs))
            crop = groom.Scalp(head, sc.ear, eye, "short", seed=5)
            under = groom.cap(crop, names, 0.0004)              # so the dark skin beneath does not show through light hair
            under["color"][:, :3] = 0.55
            mesh("hair_short", ([groom.short_hair(crop, names), under] if level == 0 else
                                [groom.short_hair(crop, names, 420, 3, 2.1), groom.cap(crop, names, 0.002)] if level == 1 else [groom.cap(crop, names, 0.006)], hairs))
        else:
            for kind, counts in (("full", (1500, 330)), ("short", (1400, 300)), ("moustache", (300, 80))):
                nm = kind if kind == "moustache" else "beard_" + kind
                under = jaw.shade_under(head, kind)
                if level == 2:                                 # one closed shape: single locks fall to crumbs
                    mesh(nm, (far_beard(under, {"full": 150, "short": 110, "moustache": 40}[kind], {"full": 0.007, "short": 0.004, "moustache": 0.005}[kind]), hairs))
                    continue
                m = ride(jaw.grow(names, np.random.default_rng(7), kind, counts[level], (4, 3)[level], (1, 2.0)[level], grey), s, eyes)
                body.faces(s, eyes)(under)
                moves = {n: (np.concatenate([d, under["shapes"][n][0]]), None) for n, (d, _) in m.pop("shapes").items()}
                del under["shapes"]
                mesh(nm, ({**join([m, under]), "shapes": moves}, hairs))
        black = plain("frame", (0.022, 0.020, 0.020), 0.35)
        lens = g.material("lens", alphaMode="BLEND", pbrMetallicRoughness=dict(baseColorFactor=[0.18, 0.20, 0.21, 0.06], metallicFactor=0.0, roughnessFactor=0.05))
        for nm, (solid, glass) in (("glasses", glasses(sc, hull, eyes, jaw.nose, names, detail)), ("glasses_up", glasses_up(sc, hull, names, detail))):
            mesh(nm, (solid, black), (glass if level < 2 else [], lens))
        rubber, band = plain("rubber", (0.030, 0.030, 0.032), 0.8), plain("strap", (0.055, 0.050, 0.045), 0.9, doubleSided=True)
        solid, glass, belt = goggles(sc, hull, names, detail)
        mesh("goggles_up", (solid, rubber), (glass, plain("dark_glass", (0.010, 0.022, 0.016), 0.06)), (belt, band))
        solid, glass, belt = lamp(sc, hull, names, detail)
        mesh("lamp_up", (solid, rubber), (glass, plain("lamp", (0.9, 0.88, 0.8), 0.2, emissiveFactor=[1.0, 0.95, 0.8])), (belt, band))
        shapes, ribbon = hats(sc, hull, whole, names, detail)
        mesh("hat_knit", (shapes["hat_knit"], woven("knit", knit(), (0.60, 0.58, 0.55), 0.45, [4, 2], 3.0)))
        mesh("hat_straw", (shapes["hat_straw"], woven("straw", straw(), (0.80, 0.66, 0.40), 0.55, [6, 6], 2.0)), (ribbon, plain("ribbon", (0.09, 0.035, 0.025), 0.9)))
        mesh("hat_hard", (shapes["hat_hard"], plain("shell", (0.60, 0.33, 0.025), 0.42, doubleSided=True)))
        path = f"{OUT}/extras_{name}{lod}.glb"
        g.save(path)
        mh.externalise(path)
        at = g.j["accessors"]
        print(name, lod or "full", f"{os.path.getsize(path) / 1e6:.2f} MB",
              {m["name"]: sum(at[q["indices"]]["count"] // 3 for q in m["primitives"]) for m in g.j["meshes"]}, flush=True)


if __name__ == "__main__":
    for n in sys.argv[1:] or PEOPLE:
        build(n)
