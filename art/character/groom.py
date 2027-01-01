"""Hair, brows and lashes, grown strand by strand from the scalp of a shaped person.

Hair is made of cards: narrow strips, each painted with a lock of strands, that start on the skin and follow the
way the hair is combed. The skin under them is painted with roots (body.py), so the hairline thins out instead of
ending at an edge. Very short curls are shells: copies of the scalp a fraction of a millimetre apart, each showing
less of the curls than the one below.

Places on the head are given as (azimuth, elevation) in degrees round a centre between the ears: azimuth 0 is the
face, 90 an ear, 180 the back. Everything else is metres in game axes.
"""
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as ndi
from scipy.spatial import cKDTree

UP = np.array([0, 1.0, 0])

# Lowest hair at each azimuth.
LINES = {
    "short": [(0, 31), (12, 30), (24, 31), (34, 30), (43, 21), (51, 10), (57, 0), (62, -10), (66, -22), (73, -23),
              (77, -12), (84, -7), (92, -9), (98, -18), (104, -32), (114, -45), (135, -50), (180, -51)],
    "tied": [(0, 32), (12, 31), (24, 29), (34, 24), (43, 15), (51, 5), (57, -4), (63, -14), (71, -17), (76, -11),
             (84, -7), (92, -9), (98, -18), (104, -31), (114, -42), (135, -48), (180, -46)],
}


def smooth(x, a, b):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


class Scalp:
    """The head as a thing to grow hair on: hairline, comb direction and nearest-surface lookups."""

    def __init__(self, head, ear, eye, style, line_shift=0.0, seed=1):
        """`ear` marks the vertices of `head` on an ear, 0..1."""
        self.rng = np.random.default_rng(seed)
        self.head, self.style = head, style
        p = head["pos"]
        out = p[p[:, 0] > p[:, 0].max() - 0.006]
        self.c = np.array([0, eye[1] + 0.02, out[:, 2].mean()])
        self.ear = ear
        self.r = 0.088
        a, e = np.array(LINES["short" if style in ("short", "curls") else "tied"], float).T
        x = np.linspace(0, 180, 361)
        y = ndi.gaussian_filter1d(np.interp(x, a, e), 3, mode="nearest") + line_shift * smooth(-x, -60, -30)
        self.line = (x, y, np.gradient(y, x))
        # Even samples over the skin, to walk along.
        t = head["tris"]
        area = np.linalg.norm(np.cross(p[t[:, 1]] - p[t[:, 0]], p[t[:, 2]] - p[t[:, 0]]), axis=1) / 2
        i = self.rng.choice(len(t), 90000, p=area / area.sum())
        b = self.rng.dirichlet([1, 1, 1], len(i))
        self.at = np.einsum("ij,ijk->ik", b, p[t[i]])
        self.n = unit(np.einsum("ij,ijk->ik", b, head["normal"][t[i]]))
        # Nothing grows on ears, and hair passes over the skull beneath them.
        flat = np.einsum("ij,ij->i", b, ear[t[i]]) < 0.3
        self.at, self.n = self.at[flat], self.n[flat]
        self.tree = cKDTree(self.at)
        d, _ = cKDTree(self.at).query(self.at, 12)
        lone = d[:, -1] > np.percentile(d[:, -1], 99.7)
        self.at, self.n = self.at[~lone], self.n[~lone]
        self.tree = cKDTree(self.at)
        # Smooth normals, so locks lie quietly.
        _, near = self.tree.query(self.at, 40)
        self.n = unit(self.n[near].mean(1))
        self.inside = self.depth(self.at)
        if style in ("ponytail", "bun"):
            az, el = (180, 17) if style == "ponytail" else (180, 6)
            want = self.c + 0.095 * np.array([0, np.sin(np.radians(el)), np.cos(np.radians(el))])
            k = self.tree.query(want)[1]
            self.tie, self.tie_n = self.at[k] * [0, 1, 1], unit(self.n[k] * [0, 1, 1])
        self.whorl = self.c + 0.1 * np.array([0.012, np.sin(np.radians(58)), np.cos(np.radians(58))])

    def angles(self, p):
        d = p - self.c
        flat = np.hypot(d[..., 0], d[..., 2])
        return np.degrees(np.arctan2(np.abs(d[..., 0]), -d[..., 2])), np.degrees(np.arctan2(d[..., 1], flat))

    def depth(self, p):
        """Metres inside the hairline, negative on bare skin."""
        az, el = self.angles(p)
        x, y, g = self.line
        k = np.maximum(np.cos(np.radians(el)), 0.2)
        return np.radians(el - np.interp(az, x, y)) / np.sqrt(1 + (np.interp(az, x, g) / k) ** 2) * self.r

    def flow(self, p, n):
        """The way hair is combed at p, along the skin."""
        if self.style in ("ponytail", "bun"):
            d = self.tie + self.tie_n * 0.004 - p
        else:
            d = unit(p - self.whorl)
            swirl = np.cross(n, d)
            near = np.exp(-(np.linalg.norm(p - self.whorl, axis=-1) / 0.03) ** 2)[..., None]
            az, el = self.angles(p)
            top = smooth(el, 25, 50)[..., None]
            side = np.where(p[..., :1] < 0, 1.0, 1.0)
            d = d + swirl * 0.9 * near + top * side * np.array([0.55, 0, -0.35]) - (1 - top) * UP * 0.8
            back = smooth(az, 95, 130)[..., None] * (1 - top)
            d = d - back * UP * 0.6
        d = d - n * np.einsum("...i,...i->...", d, n)[..., None]
        return unit(d)

    def roots(self, count, weight, gap):
        """Up to `count` points on the skin, denser where `weight` is high, no closer than `gap`."""
        w = np.clip(weight, 0, None)
        i = self.rng.choice(len(self.at), min(count * 6, int((w > 0).sum())), replace=False, p=w / w.sum())
        keep, tree = [], cKDTree(self.at[i])
        gone = np.zeros(len(i), bool)
        for k in range(len(i)):
            if gone[k]:
                continue
            keep.append(i[k])
            gone[tree.query_ball_point(self.at[i[k]], gap)] = True
            if len(keep) >= count:
                break
        return np.array(keep)

    def surface(self, p):
        """Nearest skin point, its normal and p's height over it, all smoothed over a few samples."""
        _, i = self.tree.query(p, 6)
        n = unit(self.n[i].mean(-2))
        q = self.at[i].mean(-2)
        h = np.einsum("...i,...i->...", p - q, n)
        return p - n * h[..., None], n, h

    def paint(self, density=1.0):
        """Points along short painted roots, for the skin under the hair: (points, how dark each is)."""
        d = self.inside
        fade = smooth(d + 0.0025 * self.rng.standard_normal(len(d)), -0.003, 0.007)
        i = self.rng.choice(len(d), int(26000 * density), p=fade / fade.sum())
        p = self.at[i] + self.rng.normal(0, 0.0012, (len(i), 3))
        out = []
        for _ in range(12):
            q, n, _ = self.surface(p)
            out.append(q)
            p = q + self.flow(q, n) * 0.0004 + self.rng.normal(0, 0.00005, q.shape)
        return np.concatenate(out)


# ---------------------------------------------------------------- strips

SHORT = [(i / 8, 0.0, 1 / 8, 0.5) for i in range(8)]
LONG = [(i / 8, 0.5, 1 / 8, 0.5) for i in range(5)]
SPARSE = [(i / 8, 0.5, 1 / 8, 0.5) for i in (5, 6)]
SOLID = (7 / 8, 0.5, 1 / 8, 0.5)


def strips(paths, across, normals, width, tiles, colour, weights):
    """Ribbons along `paths` (n, k, 3), `width` (n, k) wide along `across`. `tiles` (n, 4) are places in the atlas."""
    n, k = paths.shape[:2]
    side = across * width[..., None] / 2
    pos = np.stack([paths - side, paths + side], 2)
    # The edges of a strip turn a little to the side, which rounds each lock.
    nn = unit(np.stack([normals - 0.35 * across, normals + 0.35 * across], 2))
    v = np.linspace(0.004, 0.996, k)[None].repeat(n, 0)
    u = np.stack([np.full((n, k), 0.02), np.full((n, k), 0.98)], 2)
    t = tiles[:, None, None]
    uv = np.stack(np.broadcast_arrays(t[..., 0] + u * t[..., 2], t[..., 1] + v[..., None] * t[..., 3]), -1)
    i = (np.arange(n)[:, None] * k + np.arange(k - 1)[None]).ravel() * 2
    tris = np.concatenate([np.stack([i, i + 1, i + 2], 1), np.stack([i + 1, i + 3, i + 2], 1)])
    out = dict(pos=pos.reshape(-1, 3), normal=nn.reshape(-1, 3), uv=uv.reshape(-1, 2),
               color=np.repeat(colour.reshape(-1, colour.shape[-1]), 2, 0),
               weights=np.repeat(weights.reshape(-1, weights.shape[-1]), 2, 0))
    a = out["pos"][tris]
    fn = np.cross(a[:, 1] - a[:, 0], a[:, 2] - a[:, 0])
    flip = np.einsum("ij,ij->i", fn, out["normal"][tris].mean(1)) < 0
    tris[flip] = tris[flip][:, ::-1]
    return {**out, "tris": tris}


def join(ms):
    keys = [k for k in ms[0] if k != "tris"]
    off = np.cumsum([0] + [len(m["pos"]) for m in ms])
    return {**{k: np.concatenate([m[k] for m in ms]) for k in keys},
            "tris": np.concatenate([m["tris"] + o for m, o in zip(ms, off)])}


def pick(rng, tiles, n):
    return np.array(tiles)[rng.integers(0, len(tiles), n)]


def shade(rng, n, k, inner, spread=0.16, grey=0.0):
    """Vertex colours: darker at the root and in inner layers, and a bit different for each lock."""
    s = np.linspace(0, 1, k)[None]
    v = (0.50 + 0.50 * smooth(s, 0, 0.55)) * (1 + spread * rng.uniform(-1, 1, (n, 1))) * inner[:, None]
    warm = rng.uniform(-0.05, 0.07, (n, 1))
    c = np.stack([v * (1 + warm), v, v * (1 - warm), np.ones_like(v)], -1)
    g = (rng.random(n) < grey)[:, None, None]
    c[..., :3] = np.where(g, c[..., :3] * 1.2 + 0.25, c[..., :3])
    return np.clip(c, 0, 1)


def head_weight(names, shape):
    w = np.zeros((*shape, len(names)))
    w[..., names.index("head")] = 1
    return w


def short_hair(sc, names, count=1900, k=4, wide=1.0, trim=1.0):
    """A plain working haircut: short back and sides, longer and swept across on top. `trim`: how much of it is left."""
    rng = sc.rng
    az, el = sc.angles(sc.at)
    top_all = smooth(el, 18, 46)
    i = sc.roots(count, smooth(sc.inside, -0.001, 0.004) * (1 + 0.6 * top_all + 2 * np.exp(-(np.linalg.norm(sc.at - sc.whorl, axis=1) / 0.022) ** 2)), 0.0022 * wide)
    p, n = sc.at[i], sc.n[i]
    az, el, d = az[i], el[i], sc.inside[i]
    top = smooth(el, 14, 44)
    size = 0.010 + 0.024 * top
    low = smooth(-el, 5, 35)
    size *= 1 - 0.40 * low
    size *= (0.45 + 0.55 * smooth(d, 0.0, 0.016)) * (1 - top) + top * (0.72 + 0.28 * smooth(d, 0.0, 0.02))
    size *= rng.uniform(0.78, 1.18, len(i)) * trim
    lift = np.radians(6 + 25 * top + rng.normal(0, 4, len(i)))
    temple = smooth(-np.abs(az - 52), -28, -10) * smooth(-el, -40, -22)
    lift *= 1 - 0.6 * temple
    size *= 1 - 0.3 * temple
    lift += np.radians(16) * smooth(-d, -0.020, -0.002) * smooth(-az, -55, -25)       # the fringe stands up a little
    flow = sc.flow(p, n)
    crown = np.exp(-(np.linalg.norm(p - sc.whorl, axis=1) / 0.018) ** 2)
    turn = rng.normal(0, 0.20 + 0.10 * top + 1.5 * crown)[:, None]
    flow = unit(flow + np.cross(n, flow) * turn)
    h0 = np.zeros(len(i))
    path, nor = [p - n * 0.0008], [n]
    way = unit(flow * np.cos(lift)[:, None] + n * np.sin(lift)[:, None])
    layer = rng.uniform(0.0008, 0.0022 + 0.007 * top * trim)
    step = size / (k - 1)
    q = path[0]
    for _ in range(k - 1):
        q = q + way * step[:, None]
        base, nn, h = sc.surface(q)
        # Rest on the hair below, and lie down again after the first lift.
        q = base + nn * np.maximum(h, layer * 0.6)[:, None]
        fl = sc.flow(base, nn)
        way = unit(way + 0.55 * fl - nn * (0.30 * np.clip(h / 0.008, 0, 1.5))[:, None] - UP * 0.10)
        path.append(q)
        nor.append(nn)
    path, nor = np.stack(path, 1), np.stack(nor, 1)
    along = unit(np.gradient(path, axis=1))
    across = unit(np.cross(along, nor))
    roll = rng.normal(0, 0.28, len(i))[:, None, None]
    across = unit(across * np.cos(roll) + nor * np.sin(roll))
    lit = unit(nor * 0.8 + unit(np.cross(across, along)) * 0.35)
    width = (0.0065 + 0.0045 * top) * wide * (0.45 + 0.55 * trim) * rng.uniform(0.8, 1.2, len(i))
    width = width[:, None] * np.linspace(1.0, 0.8, k)[None]
    edge = d < 0.004 + 0.005 * (1 - top)
    tiles = np.where(edge[:, None], pick(rng, SPARSE, len(i)), pick(rng, SHORT, len(i)))
    tiles[edge, 3] = 0.25                                 # short pieces of the thin locks
    inner = 0.72 + 0.28 * layer / layer.max()
    return strips(path, across, lit, width, tiles, shade(rng, len(i), k, inner), head_weight(names, path.shape[:2]))


def tied_hair(sc, names, count=680, k=8, wide=1.0, grey=0.0):
    """Hair combed back tight from the hairline to the tie."""
    rng = sc.rng
    rim = sc.inside < 0.006
    w = smooth(sc.inside, -0.0015, 0.002) * np.where(rim, 5.0, 1.0)
    w *= smooth(np.linalg.norm(sc.at - sc.tie, axis=1), 0.02, 0.05)
    i = sc.roots(count, w, 0.0024 * wide)
    p, n, d = sc.at[i], sc.n[i], sc.inside[i]
    layer = np.where(d < 0.006, rng.uniform(0.0022, 0.0052, len(i)), rng.uniform(0.0018, 0.0062, len(i)))
    path, nor = [p - n * 0.0006], [n]
    q = path[0]
    wave = rng.normal(0, 0.10, len(i))
    for j in range(1, k):
        left = np.linalg.norm(sc.tie - q, axis=1)
        go = sc.flow(q, nor[-1])
        go = unit(go + np.cross(nor[-1], go) * (wave * (1 - j / k))[:, None])
        q = q + go * (left / (k - j) * 1.04)[:, None]
        base, nn, _ = sc.surface(q)
        t = j / (k - 1)
        q = base + nn * (layer * smooth(np.array(t), 0, 0.35) + 0.004 * smooth(np.array(t), 0.7, 1))[:, None]
        path.append(q)
        nor.append(nn)
    path, nor = np.stack(path, 1), np.stack(nor, 1)
    along = unit(np.gradient(path, axis=1))
    across = unit(np.cross(along, nor))
    roll = rng.normal(0, 0.10, len(i))[:, None, None]
    across = unit(across * np.cos(roll) + nor * np.sin(roll))
    length = np.linalg.norm(np.diff(path, axis=1), axis=2).sum(1)
    width = 0.0125 * wide * rng.uniform(0.75, 1.25, len(i))[:, None] * np.linspace(1, 0.55, k)[None]
    width *= smooth(length, 0.0, 0.05)[:, None] * 0.5 + 0.5
    tiles = np.where(((d < 0.003) & (rng.random(len(i)) < 0.6))[:, None], pick(rng, SPARSE, len(i)), pick(rng, LONG, len(i)))
    inner = 0.74 + 0.26 * (layer - layer.min()) / np.ptp(layer)
    c = shade(rng, len(i), k, inner, 0.12, grey)
    c[..., :3] *= (1 - 0.35 * smooth(np.linspace(0, 1, k), 0.75, 1.0))[None, :, None]     # shade where it gathers
    return strips(path, across, nor, width, tiles, c, head_weight(names, path.shape[:2]))


def ring(centre, axis, radius, thick, names, colour, sides=6, turns=20, start=None):
    """A torus: the band that holds the hair."""
    a = unit(np.cross(axis, [1.0, 0, 0]))
    b = np.cross(axis, a)
    t = np.linspace(0, 2 * np.pi, turns + 1)[:, None, None]
    s = np.linspace(0, 2 * np.pi, sides + 1)[None, :, None]
    out = np.cos(t) * a + np.sin(t) * b
    nor = np.cos(s) * out + np.sin(s) * axis
    pos = centre + out * radius + nor * thick
    return grid(pos, nor + 0 * pos, np.full((*pos.shape[:2], 4), [*colour, 1.0]), names)


def grid(pos, nor, col, names, tile=SOLID, weights=None):
    """A closed sheet of points as a mesh, painted with solid hair running along its first axis."""
    n, k = pos.shape[:2]
    v, u = np.meshgrid(np.linspace(0.02, 0.98, n), np.linspace(0.05, 0.95, k), indexing="ij")
    uv = np.stack([tile[0] + u * tile[2], tile[1] + v * tile[3]], -1)
    i = (np.arange(n - 1)[:, None] * k + np.arange(k - 1)[None]).ravel()
    tris = np.concatenate([np.stack([i, i + 1, i + k], 1), np.stack([i + 1, i + k + 1, i + k], 1)])
    m = dict(pos=pos.reshape(-1, 3), normal=unit(nor).reshape(-1, 3), uv=uv.reshape(-1, 2), color=col.reshape(-1, 4),
             weights=(head_weight(names, (n, k)) if weights is None else weights).reshape(n * k, -1), tris=tris)
    a = m["pos"][tris]
    fn = np.cross(a[:, 1] - a[:, 0], a[:, 2] - a[:, 0])
    flip = np.einsum("ij,ij->i", fn, m["normal"][tris].mean(1)) < 0
    tris[flip] = tris[flip][:, ::-1]
    return m


def tail(sc, names, count=90, k=9, wide=1.0, length=0.155):
    """A ponytail that stops short of the collar. Its end half follows the back, so a nod does not push it in."""
    rng = sc.rng
    t = np.linspace(0, 1, 40)
    way = unit(sc.tie_n + UP * 0.35)
    line, d = [sc.tie + sc.tie_n * 0.004], way
    for _ in t[1:]:
        d = unit(d - UP * 0.17 + np.array([0, 0, 0.012]))
        line.append(line[-1] + d * length / (len(t) - 1))
    line = np.array(line)
    size = np.interp(t, [0, 0.06, 0.12, 0.45, 0.8, 1], [0.008, 0.0065, 0.0105, 0.0205, 0.0155, 0.006])
    out = unit(np.cross(np.gradient(line, axis=0), [1.0, 0, 0]))
    out *= np.sign(out[:, 1:2] + out[:, 2:3])

    def bone(s):
        w = head_weight(names, s.shape)
        b = 0.42 * smooth(s, 0.2, 1.0)
        w[..., names.index("head")] -= b
        w[..., names.index("spine_03")] = b
        return w

    def tube(s, a, r):
        at = np.stack([np.interp(s, t, c) for c in line.T], -1)
        o = unit(np.stack([np.interp(s, t, c) for c in out.T], -1))
        nor = np.cos(a)[..., None] * o + np.sin(a)[..., None] * np.array([1.0, 0, 0])
        return at + nor * (np.interp(s, t, size) * r)[..., None] * np.array([1.15, 1, 1]), nor

    n = count
    a0 = rng.uniform(0, 2 * np.pi, n)
    lay = rng.uniform(0.72, 1.12, n)
    end = np.where(lay > 0.95, rng.uniform(0.78, 1.0, n), rng.uniform(0.86, 1.0, n))
    s = np.linspace(0, 1, k)[None] * end[:, None]
    a = a0[:, None] + rng.normal(0, 0.35, n)[:, None] * s
    path, nor = tube(s, a, lay[:, None])
    across = unit(np.cross(unit(np.gradient(path, axis=1)), nor))
    width = 0.0135 * wide * rng.uniform(0.7, 1.2, n)[:, None] * np.interp(s, [0, 0.08, 0.4, 1], [0.6, 0.6, 1, 0.75])
    c = shade(rng, n, k, 0.6 + 0.4 * (lay - 0.72) / 0.4, 0.14)
    parts = [strips(path, across, nor, width, pick(rng, LONG, n), c, bone(s))]
    ss, aa = np.meshgrid(np.linspace(0, 0.86, 10), np.linspace(0, 2 * np.pi, 11), indexing="ij")
    path, nor = tube(ss, aa, np.interp(ss, [0, 0.7, 0.86], [0.85, 0.75, 0.15]))
    parts.append(grid(path, nor, np.full((*ss.shape, 4), [0.5, 0.5, 0.5, 1]), names, weights=bone(ss)))
    at, ax = line[3], unit(line[4] - line[2])
    parts.append(ring(at, ax, 0.0072, 0.0026, names, (0.16, 0.15, 0.16)))
    return join(parts)


def bun(sc, names, count=110, k=9, wide=1.0):
    """A coil of hair pinned flat against the back of the head."""
    rng = sc.rng
    ax = sc.tie_n
    a = np.array([1.0, 0, 0])
    b = np.cross(ax, a)
    centre = sc.tie + ax * 0.013
    big, deep = 0.0355, 0.0255

    def ball(th, ph, r=1.0):
        """th from the crown of the bun (0) to its foot (pi/2 and past it), with a dimple in the crown."""
        rad = np.sin(th)[..., None] * (np.cos(ph)[..., None] * a + np.sin(ph)[..., None] * b)
        up = np.cos(th) - 0.42 * np.exp(-(th / 0.42) ** 2)
        pos = centre + (rad * big + up[..., None] * ax * deep) * np.asarray(r)[..., None]
        return pos, unit(rad / big + np.cos(th)[..., None] * ax / deep)

    n = count
    lay = rng.uniform(0.98, 1.10, n)
    s = np.linspace(0, 1, k)[None]
    th = 1.95 - (1.95 - rng.uniform(0.12, 0.5, n)[:, None]) * s
    ph = rng.uniform(0, 2 * np.pi, n)[:, None] + 2.6 * s ** 1.2 + rng.normal(0, 0.15, n)[:, None] * s
    path, nor = ball(th, ph, lay[:, None] + 0 * s)
    across = unit(np.cross(unit(np.gradient(path, axis=1)), nor))
    width = 0.0130 * wide * rng.uniform(0.8, 1.2, n)[:, None] * np.interp(s, [0, 0.5, 1], [1, 1.05, 0.5])
    c = shade(rng, n, k, 0.7 + 0.3 * (lay - 0.98) / 0.12, 0.13)
    c[..., :3] = np.clip(c[..., :3] * (0.45 + 0.55 * np.minimum(smooth(-th, -1.9, -1.3), smooth(th, 0.05, 0.6)))[..., None] * 1.15, 0, 1)
    parts = [strips(path, across, nor, width, pick(rng, LONG, n), c, head_weight(names, path.shape[:2]))]
    tt, pp = np.meshgrid(np.linspace(2.0, 0.0, 10), np.linspace(0, 2 * np.pi, 19), indexing="ij")
    path, nor = ball(tt, pp + 2.6 * (1 - tt / 2.0), 0.97 + 0 * tt)
    parts.append(grid(path, nor, np.full((*tt.shape, 4), [0.45, 0.45, 0.45, 1]), names))
    return join(parts)


def bob(sc, names, reach, low, count=950, k=9, wide=1.0, side=0):
    """Hair to the jaw, with a fringe. `reach(az, el)` is how far head and ears go from sc.c in degrees, `low` the
    height of its ends. `side`: 1 or -1 leaves that side of the head bare."""
    rng = sc.rng
    n = count
    az = rng.uniform(-180, 180, n)
    # From rows over the whole crown, so that later rows lie over the earlier.
    top = rng.uniform(0, 1, n) ** 0.8
    line = np.interp(np.abs(az), *np.array([(0, 38), (30, 36), (45, 26), (60, 4), (75, 0), (100, 0), (130, -25), (180, -30)], float).T)
    e0 = line + 3 + (84 - line) * top
    layer = 0.0035 + 0.0085 * top * rng.uniform(0.75, 1.1, n)
    fringe = smooth(-np.abs(az), -44, -34)
    # Where a lock ends: the brows in front, else the jaw, a little longer in front than at the nape.
    brow = sc.c[1] + 0.012 + rng.normal(0, 0.0022, n)
    jaw = low + 0.016 * smooth(np.abs(az), 100, 180) + rng.normal(0, 0.0035, n)
    s = np.linspace(0, 1, k)[None]
    fine = np.linspace(0, 1, 60)
    path = np.zeros((n, k, 3))
    for j in range(n):
        # Over the skull along one meridian, then straight down from its widest place.
        a = az[j] + rng.normal(0, 3) * fine
        el = e0[j] + (-75 - e0[j]) * fine
        r = reach(a, np.maximum(el, -80)) + layer[j]
        flat, y = r * np.cos(np.radians(el)), r * np.sin(np.radians(el))
        flat = np.maximum.accumulate(flat)
        end = brow[j] if fringe[j] > 0.5 else jaw[j]
        keep = np.linspace(0, 1, k)
        yy = sc.c[1] + y
        stop = np.interp(-end, -yy, fine)
        t = keep * stop
        f = np.interp(t, fine, flat)
        a, yy = np.interp(t, fine, a), np.interp(t, fine, yy)
        if fringe[j] <= 0.5:
            f = f - 0.007 * smooth(-yy, -end - 0.035, -end)              # turned in at the ends
        path[j] = np.stack([np.sin(np.radians(a)) * f, yy, sc.c[2] - np.cos(np.radians(a)) * f], 1)
        path[j, 0] -= unit(path[j, 0] - sc.c) * (layer[j] + 0.001) * 0.8
    nor = unit((path - sc.c) * [1, 0.35, 1])
    if side:
        keep = az * side < 25 + 40 * (np.abs(az) > 90) * rng.uniform(0.6, 1, n)
        path, nor, layer, top = path[keep], nor[keep], layer[keep], top[keep]
        n = len(path)
    along = unit(np.gradient(path, axis=1))
    across = unit(np.cross(along, nor))
    roll = rng.normal(0, 0.12, n)[:, None, None]
    across = unit(across * np.cos(roll) + nor * np.sin(roll))
    width = 0.0135 * wide * rng.uniform(0.75, 1.2, n)[:, None] * (np.linspace(0.8, 0.9, k)[None] - 0.55 * top[:, None] * np.linspace(1, 0, k)[None] ** 2)
    c = shade(rng, n, k, 0.70 + 0.30 * (layer - layer.min()) / np.ptp(layer), 0.13)
    return strips(path, across, nor, width, pick(rng, LONG, n), c, head_weight(names, path.shape[:2]))


def curls(sc, names, layers=8, tall=0.0050, tile=16.0):
    """Tight curls as shells. A vertex colour's alpha decides how much of the curl pattern each shell shows."""
    h = sc.head
    f = sc.depth(h["pos"])
    keep = sc.ear < 0.4
    t = h["tris"][(f[h["tris"]].max(1) > 0) & keep[h["tris"]].all(1)]
    used, t = np.unique(t, return_inverse=True)
    t = t.reshape(-1, 3)
    m = {k: h[k][used] for k in ("pos", "normal", "src", "weights")}
    if layers > 3:
        # Quarter each triangle, for an even hairline.
        e = np.concatenate([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]])
        pair, at = np.unique(np.sort(e, 1), axis=0, return_inverse=True)
        a, b, c = at.reshape(3, -1) + len(used)
        m = {k: np.concatenate([v, (v[pair[:, 0]] + v[pair[:, 1]]) / 2]) for k, v in m.items()}
        t = np.concatenate([np.stack(x, 1) for x in ((t[:, 0], a, c), (a, t[:, 1], b), (c, b, t[:, 2]), (a, b, c))])
    f = sc.depth(m["pos"]) + 0.0015 * np.sin(m["pos"][:, 0] * 900) * np.sin(m["pos"][:, 1] * 700 + m["pos"][:, 2] * 800)
    az, el = sc.angles(m["pos"])
    size = tall * (0.45 + 0.55 * smooth(el, -20, 30)) * (0.12 + 0.88 * smooth(f, 0, 0.022))
    parts = []
    for i in range(layers):
        x = i / (layers - 1) if layers > 1 else 0.3
        at = 0.50 + 0.40 * x                       # of the curl pattern, what is above this shows
        alpha = 0.5 / at * (0.70 + 0.30 * smooth(f, 0.0, 0.020 + 0.006 * x)) * smooth(f, -0.003, 0.002)
        v = 0.42 + 0.58 * x
        parts.append(dict(pos=m["pos"] + m["normal"] * (0.0003 + size * x)[:, None], normal=m["normal"],
                          uv=m["src"] * tile, color=np.stack([v + 0 * f] * 3 + [alpha], 1),
                          weights=m["weights"], tris=t))
    return join(parts)


def cap(sc, names, off=0.0035):
    """One closed skin of hair, for far away."""
    h = sc.head
    f = sc.depth(h["pos"])
    keep = sc.ear < 0.4
    t = h["tris"][(f[h["tris"]].min(1) > -0.002) & keep[h["tris"]].all(1)]
    used, inv = np.unique(t, return_inverse=True)
    p = h["pos"][used] + h["normal"][used] * (off * (0.3 + 0.7 * smooth(f[used], 0, 0.012)))[:, None]
    az, el = sc.angles(p)
    tile = np.array(SOLID)
    # Mirrored runs up and down the solid tile.
    v = np.abs((el / 60) % 2 - 1)
    u = np.abs((az / 20) % 2 - 1)
    uv = np.stack([tile[0] + (0.1 + 0.8 * u) * tile[2], tile[1] + (0.05 + 0.9 * v) * tile[3]], 1)
    return dict(pos=p, normal=h["normal"][used], uv=uv, color=np.full((len(p), 4), [0.8, 0.8, 0.8, 1.0]),
                weights=h["weights"][used], tris=inv.reshape(-1, 3))


# ---------------------------------------------------------------- pictures

def _lines(size, strands, up=3):
    """Draws strands (points, shade, width) onto a clear picture. Returns shade and cover, 0..1."""
    w, h = size
    tone, cover = Image.new("L", (w * up, h * up), 0), Image.new("L", (w * up, h * up), 0)
    a, b = ImageDraw.Draw(tone), ImageDraw.Draw(cover)
    for pts, s, wide in strands:
        for j in range(len(pts) - 1):
            seg = [tuple(pts[j] * up), tuple(pts[j + 1] * up)]
            x = max(int(round(wide[j] * up)), 1)
            a.line(seg, int(s * 255), x)
            b.line(seg, 255, x)
    tone, cover = (np.asarray(x.resize((w, h), Image.BOX), np.float32) / 255 for x in (tone, cover))
    return tone, cover


def atlas(n=1024, seed=4):
    """The picture every head of hair shares, in grey: (n, n, 4) and a height map. See SHORT, LONG, SPARSE, SOLID."""
    rng = np.random.default_rng(seed)
    w, h = n // 8, n // 2
    out, high = np.zeros((n, n, 4), np.float32), np.zeros((n, n), np.float32)
    for row in range(2):
        for col in range(8):
            solid = row and col == 7
            sparse = row and col in (5, 6)
            count = 300 if solid else 15 if sparse else 74 if row else 58
            strands = []
            lean, bend = rng.normal(0, 0.05), rng.normal(0, 0.05)
            order = np.sort(rng.random(count))
            for o in order:
                x0 = rng.uniform(0.0, 1.0) if solid else np.clip(rng.normal(0.5, 0.21), 0.05, 0.95)
                a = 0.0 if solid else rng.uniform(0, 0.10 if not row else 0.16)
                b = 1.0 if solid else (rng.triangular(0.45, 0.98, 1.0) if not row else rng.uniform(0.72, 1.0))
                s = np.linspace(a, b, 14)
                tip = 0.5 + (x0 - 0.5) * (0.42 if not row else 0.80)
                x = x0 + (tip - x0) * s ** 1.6 + (lean * s + bend * np.sin(np.pi * s)) * (0 if solid else 1)
                x = x + rng.normal(0, 0.018) * np.sin(s * rng.uniform(2, 7) + rng.uniform(0, 6))
                x = np.clip(x, 0.03, 0.97) if not solid else x
                wide = rng.uniform(1.2, 2.1) * np.interp(s, [a, a + 0.03, b - 0.25, b], [0.5, 1, 1, 0.35])
                strands.append((np.stack([x * w, s * h], 1), 0.50 + 0.42 * o + rng.uniform(-0.1, 0.1), wide))
            tone, cover = _lines((w, h), strands)
            flat = np.where(cover > 0.02, tone / np.maximum(cover, 0.02), 0)
            i = ndi.distance_transform_edt(cover < 0.3, return_distances=False, return_indices=True)
            flat = flat[i[0], i[1]]
            box = np.s_[row * h:(row + 1) * h, col * w:(col + 1) * w]
            out[box][..., :3] = flat[..., None]
            out[box][..., 3] = 1 if solid else np.clip(cover * 1.15, 0, 1)
            high[box] = flat * (0.4 + 0.6 * cover)
    return out, high


def curl_picture(grey, n=512, seed=6):
    """A tiling patch of tight curls, about 25 mm across. Alpha is how high the curl stands."""
    rng = np.random.default_rng(seed)
    up = 2
    m = n * up
    tone, high = np.zeros((m, m), np.float32), np.zeros((m, m), np.float32)
    y, x = np.mgrid[0:m, 0:m].astype(np.float32)
    silver = ndi.gaussian_filter(rng.standard_normal((16, 16)), 2, mode="wrap")
    silver = silver / silver.std()
    for _ in range(2300):
        cx, cy, r = rng.uniform(0, m), rng.uniform(0, m), rng.uniform(7, 15) * up
        k = int(r * 1.5)
        yy, xx = np.mgrid[-k:k + 1, -k:k + 1]
        a = np.arctan2(yy, xx)
        turn = rng.uniform(0, 6.28)
        rad = np.hypot(xx, yy * rng.uniform(1, 1.4)) / r
        part = ((a + turn) % 6.283) / 6.283                       # a coil that rises along its turn
        ridge = np.exp(-((rad - 0.55 - 0.4 * part) / 0.085) ** 2)
        lift = ridge * (0.40 + 0.6 * part) * rng.uniform(0.7, 1.0)
        iy, ix = (np.arange(-k, k + 1) + int(cy)) % m, (np.arange(-k, k + 1) + int(cx)) % m
        was = high[np.ix_(iy, ix)]
        white = rng.random() < grey + 0.10 * silver[int(cy) * 16 // m, int(cx) * 16 // m]
        s = rng.uniform(0.46, 0.78) if white else rng.uniform(0.13, 0.26)
        win = lift > was
        tone[np.ix_(iy, ix)] = np.where(win & (ridge > 0.3), s, tone[np.ix_(iy, ix)])
        high[np.ix_(iy, ix)] = np.maximum(was, lift)
    i = ndi.distance_transform_edt(tone < 0.05, return_distances=False, return_indices=True)
    tone = tone[i[0], i[1]]
    box = lambda v: v.reshape(n, up, n, up).mean((1, 3))
    tone, high = box(tone), box(high)
    # Spread heights evenly, so shells thin out at a steady pace.
    rank = np.argsort(np.argsort(high.ravel())).reshape(high.shape) / high.size
    a = 0.40 + 0.60 * rank
    return np.concatenate([np.repeat(tone[..., None], 3, 2), a[..., None]], -1), rank


def fine_picture(n=256, seed=8):
    """Brow and lash hairs, white: four thin brow locks above, four lash clumps below."""
    rng = np.random.default_rng(seed)
    out = np.zeros((n, n, 4), np.float32)
    w, h = n // 4, n // 2
    for row in range(2):
        for col in range(4):
            strands = []
            for j in range(6 if not row else (3, 4, 2, 3)[col]):
                x0 = rng.uniform(0.22, 0.78)
                s = np.linspace(0.0, rng.uniform(0.7, 0.98), 12)
                to = 0.5 + rng.normal(0, 0.05) if row else x0 + rng.normal(0, 0.12)
                x = x0 + (to - x0) * s ** 1.4
                wide = (2.2 if not row else 4.2) * np.interp(s / s[-1], [0, 0.15, 0.6, 1], [0.7, 1, 0.8, 0.25])
                strands.append((np.stack([x * w, s * h + 1], 1), rng.uniform(0.75, 1), wide))
            tone, cover = _lines((w, h), strands, 4)
            box = np.s_[row * h:(row + 1) * h, col * w:(col + 1) * w]
            out[box][..., :3] = 1
            out[box][..., 3] = cover
    return out


# ---------------------------------------------------------------- brows, lids and lashes

def lid_line(head, c, r, bins=72):
    """The edge of the lids round one eye: points (bins, 3) by angle, 0 towards +X, 90 up."""
    p, t = head["pos"], head["tris"]
    near = np.linalg.norm(p[t].mean(1) - c, axis=1) < 0.028
    t = t[near]
    g = [(i / 14, j / 14) for i in range(15) for j in range(15 - i)]
    a, b = np.array(g).T
    q = np.einsum("kc,tcd->tkd", np.stack([1 - a - b, a, b], 1), p[t]).reshape(-1, 3) - c
    q = q[(q[:, 2] < -0.25 * r[2]) & (np.linalg.norm(q / r, axis=1) > 0.97)]
    # Lids are open wider than high, so measure angles on a squashed picture of the eye.
    # The middle of the opening is the middle of the widest gap in the skin straight ahead.
    y = np.sort(q[np.abs(q[:, 0]) < 0.0015, 1])
    k = np.argmax(np.diff(y))
    o = np.array([0, (y[k] + y[k + 1]) / 2, 0])
    ang = np.arctan2((q[:, 1] - o[1]) * 2.2, q[:, 0])
    rho = np.hypot((q[:, 1] - o[1]) * 2.2, q[:, 0])
    out = np.zeros((bins, 3))
    mid = np.linspace(-np.pi, np.pi, bins, endpoint=False)
    for i, m in enumerate(mid):
        hit = np.abs(np.angle(np.exp(1j * (ang - m)))) < np.pi / bins * 1.3
        k = np.flatnonzero(hit)
        out[i] = q[k[np.argmin(rho[k])]]
    out = ndi.gaussian_filter1d(out, 1.0, axis=0, mode="wrap")
    return out + c, mid


def lashes(lines, eyes, names, rng, low=True):
    """Curved clumps along both lids of both eyes. `lines` from lid_line, `eyes` (centre, radii)."""
    parts = []
    for (pts, _), (c, r) in zip(lines, eyes):
        sg = np.sign(c[0])                                          # +1 when out is +X
        for up in ((True, False) if low else (True,)):
            a, b = np.argmin(pts[:, 0] * sg), np.argmax(pts[:, 0] * sg)     # the corners, nose side first
            x, y = pts[:, 0], pts[:, 1]
            over = y - np.interp(x * sg, [x[a] * sg, x[b] * sg], [y[a], y[b]])
            sel = over > 0.0004 if up else over < -0.0008
            run = pts[sel][np.argsort(pts[sel][:, 0] * sg)]
            span = (run[:, 0] - x[a]) / (x[b] - x[a])
            run = run[(span > (0.10 if up else 0.25)) & (span < 0.99)]
            d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(run, axis=0), axis=1))]
            n = 40 if up else 18
            x = (np.arange(n) + rng.uniform(0.2, 0.8, n)) / n
            root = np.stack([np.interp(x * d[-1], d, v) for v in run.T], 1)
            out = unit((root - c) / r ** 2)                         # off the eyeball
            side = np.array([sg, 0, 0])
            fan = (x - 0.42)[:, None] * side * (1.0 if up else 0.8)
            size = (0.0068 + 0.0032 * x) if up else np.full(n, 0.0026)
            size = size * rng.uniform(0.75, 1.1, n) * (0.55 + 0.45 * smooth(x, 0, 0.25)) * (1 - 0.25 * smooth(x, 0.9, 1))
            dirs = [unit(out * 1.0 + fan + UP * (-0.05 if up else -0.35) + rng.normal(0, 0.08, (n, 3))),
                    unit(out * 0.8 + fan + UP * (0.45 if up else -0.6)),
                    unit(out * 0.45 + fan + UP * (0.95 if up else -0.7))]
            path = [root + out * 0.0002]
            for v in dirs:
                path.append(path[-1] + v * (size / 3)[:, None])
            path = np.stack(path, 1)
            along = unit(np.gradient(path, axis=1))
            across = unit(np.cross(along, np.broadcast_to(out[:, None], along.shape)))
            nor = unit(np.cross(across, along))
            nor *= np.sign((nor * out[:, None]).sum(-1, keepdims=True))
            width = np.full((n, 4), 0.0024 if up else 0.0013)
            tiles = np.stack([rng.integers(0, 4, n) / 4, np.full(n, 0.5), np.full(n, 0.25), np.full(n, 0.5)], 1)
            col = np.ones((n, 4, 4))
            parts.append(strips(path, across, nor, width, tiles, col, head_weight(names, (n, 4))))
    return join(parts)


def tears(lines, eyes, names):
    """The wet edge between each lid and the eye: a thin strip that rests on both."""
    parts = []
    for (pts, ang), (c, r) in zip(lines, eyes):
        q = pts - c
        q = np.concatenate([q, q[:1]])
        rows = []
        for f, off in ((1.02, 0.00035), (0.965, 0.00038), (0.915, 0.00006)):
            o = pts.mean(0) - c
            v = (q - o) * [f, f, 1] + o
            v[:, 2] = -r[2] * np.sqrt(np.clip(1 - (v[:, 0] / r[0]) ** 2 - (v[:, 1] / r[1]) ** 2, 0.02, 1))
            rows.append(v + unit(v / r ** 2) * off)
        pos = np.stack(rows, 0)
        out = unit(pos / r ** 2)
        lean = unit((pts - pts.mean(0)) * [1, 1, 0])[None]
        lean = np.concatenate([lean, lean[:, :1]], 1)
        nor = unit(out + lean * np.array([-0.2, -0.75, -0.3])[:, None, None])
        col = np.ones((*pos.shape[:2], 4))
        col[..., 3] = np.array([0.5, 0.55, 0.0])[:, None]
        parts.append(grid(pos + c, nor, col, names))
    return join(parts)


def brow_hairs(sc, points, cover, names, rng, count=150, thick=1.0, longer=0.0):
    """Short hairs along each brow. `points`, `cover` say where MakeHuman's fitted brow lies."""
    parts = []
    tree = cKDTree(sc.head["pos"])
    for sg in (-1, 1):
        q = points[(cover > 0.35) & (points[:, 0] * sg > 0)]
        ax = np.abs(q[:, 0])
        lo, hi = np.percentile(ax, [1, 99]) + [0, longer]
        x = np.linspace(lo, hi, 16)
        mid = np.array([np.median(q[np.abs(ax - v) < 0.0025], 0) if (np.abs(ax - v) < 0.0025).any() else [np.nan] * 3 for v in x])
        ok = np.isfinite(mid[:, 0])
        y = np.interp(x, x[ok], ndi.gaussian_filter1d(mid[ok, 1], 1.2))
        z = np.interp(x, x[ok], mid[ok, 2])
        s = rng.beta(1.3, 1.35, count)
        half = 0.0036 * thick * np.interp(s, [0, 0.12, 0.45, 0.8, 1], [0.75, 1.05, 1.0, 0.55, 0.20])
        off = rng.uniform(-1, 1, count) * half
        px = lo + (hi - lo) * s
        p = np.stack([sg * px, np.interp(px, x, y) + off, np.interp(px, x, z)], 1)
        d, i = sc.whole.query(p, 5)
        n = unit(sc.whole_n[i].mean(1))
        p = sc.whole_at[i].mean(1)
        # Up at the nose, then along the brow; hairs above lie down, hairs below point up.
        slope = np.interp(px, x, np.gradient(y, x))
        rise = np.interp(s, [0, 0.10, 0.3, 1], [1.7, 0.95, 0.35, 0.0]) - off / np.maximum(half, 1e-5) * 0.38 + slope
        go = np.stack([np.full(count, sg * 1.0), rise + rng.normal(0, 0.13, count), np.zeros(count)], 1)
        go = unit(go - n * (go * n).sum(1, keepdims=True))
        size = np.interp(s, [0, 0.25, 0.7, 1], [0.0062, 0.0085, 0.0075, 0.0050]) * rng.uniform(0.75, 1.15, count)
        path = np.stack([p - n * 0.0003, p + go * (size * 0.5)[:, None] + n * 0.0009, p + go * size[:, None] + n * 0.0007], 1)
        # Stay on the skin where the brow ridge curves away.
        _, i = sc.whole.query(path[:, 1:].reshape(-1, 3))
        h = np.einsum("ij,ij->i", path[:, 1:].reshape(-1, 3) - sc.whole_at[i], sc.whole_n[i])
        fix = (np.where(h < 0.0005, 0.0005 - h, np.where(h > 0.0013, 0.0013 - h, 0)))[:, None] * sc.whole_n[i]
        path[:, 1:] += fix.reshape(count, 2, 3)
        along = unit(np.gradient(path, axis=1))
        nor = np.repeat(n[:, None], 3, 1)
        across = unit(np.cross(along, nor))
        width = np.full((count, 3), 0.0030)
        tiles = np.stack([rng.integers(0, 4, count) / 4, np.zeros(count), np.full(count, 0.25), np.full(count, 0.5)], 1)
        v = rng.uniform(0.7, 1.15, (count, 1))
        col = np.stack([v, v, v, np.ones_like(v)], -1).repeat(3, 1).clip(0, 1)
        parts.append(strips(path, across, nor, width, tiles, col, head_weight(names, (count, 3))))
    return join(parts)


def whole_skin(sc, head, rng, count=120000):
    """Adds fine samples of all the skin, face included, to `sc`."""
    p, t = head["pos"], head["tris"]
    area = np.linalg.norm(np.cross(p[t[:, 1]] - p[t[:, 0]], p[t[:, 2]] - p[t[:, 0]]), axis=1)
    i = rng.choice(len(t), count, p=area / area.sum())
    b = rng.dirichlet([1, 1, 1], count)
    sc.whole_at = np.einsum("ij,ijk->ik", b, p[t[i]])
    sc.whole_n = unit(np.einsum("ij,ijk->ik", b, head["normal"][t[i]]))
    sc.whole = cKDTree(sc.whole_at)
