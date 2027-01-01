"""Builds the people: client/assets/character/body_*.glb, their LODs and people.json.

    TL_CHAR_SRC=/tmp/src python art/character/body.py [name ...]

The models hold head and neck skin, hands, hair, eyes and a skin suit. Hair, brows and lashes come from groom.py;
client/character/person_import.gd finishes the materials (skin that lets light through, wet eyes) as Godot imports them. The bare body is never written
out, and skin textures are baked only where the kept head and hand faces are. Who people are is in
people.py; `shaped(name)` is re-exported here for other scripts.
"""
import gzip
import io
import json
import os
import sys

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as ndi
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import groom
import mh
from people import PEOPLE, Body, base, shaped  # noqa: F401  (Body, shaped are for importers)

OUT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../client/assets/character"))
TEX = f"{mh.ARA}/textures"
SUIT = 0.0025      # how far the skin suit stands off the skin
REAL = {"head": 2048, "hands": 1024, "eyes": 512, "fabric": 512}


# ---------------------------------------------------------------- small mesh tools
# A mesh is a dict: pos, normal, uv, weights (all per vertex) and tris. Any extra per-vertex array rides along.

def smooth(x, a, b):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


def vertex_normals(pos, tris):
    n = np.zeros_like(pos)
    fn = np.cross(pos[tris[:, 1]] - pos[tris[:, 0]], pos[tris[:, 2]] - pos[tris[:, 0]])
    for i in range(3):
        np.add.at(n, tris[:, i], fn)
    return unit(n)


def triangulate(q):
    return np.concatenate([q[:, [0, 1, 2]], q[:, [0, 2, 3]]])


def attrs(m):
    return [k for k in m if k != "tris"]


def compact(m):
    u, inv = np.unique(m["tris"], return_inverse=True)
    return {**{k: m[k][u] for k in attrs(m)}, "tris": inv.reshape(-1, 3)}


def merge(ms):
    ms = [m for m in ms if len(m["tris"])]
    out = {k: np.concatenate([m[k] for m in ms]) for k in attrs(ms[0])}
    off = np.cumsum([0] + [len(m["pos"]) for m in ms])
    out["tris"] = np.concatenate([m["tris"] + o for m, o in zip(ms, off)])
    return out


def split(m, field, eps=1e-6):
    """Cut a mesh along field == 0. Returns (part above, part below)."""
    f = np.where(np.abs(field) < eps, eps, field)
    pos = f > 0
    c = pos[m["tris"]].sum(1)
    up, down, edges, pairs = [m["tris"][c == 3]], [m["tris"][c == 0]], {}, []

    def cut(a, b):
        k = (min(a, b), max(a, b))
        if k not in edges:
            edges[k] = len(f) + len(pairs)
            pairs.append(k)
        return edges[k]

    for t in m["tris"][(c == 1) | (c == 2)]:
        lone = pos[t].sum() == 1
        i = int(np.argmax(pos[t] == lone))
        a, b, d = t[i], t[(i + 1) % 3], t[(i + 2) % 3]
        ab, ad = cut(a, b), cut(a, d)
        (up if lone else down).append(np.array([[a, ab, ad]]))
        (down if lone else up).append(np.array([[ab, b, d], [ab, d, ad]]))
    out = {}
    if pairs:
        e = np.array(pairs)
        t = (f[e[:, 0]] / (f[e[:, 0]] - f[e[:, 1]]))[:, None]
        for k in attrs(m):
            out[k] = np.concatenate([m[k], m[k][e[:, 0]] * (1 - t) + m[k][e[:, 1]] * t])
        out["normal"] = unit(out["normal"])
    else:
        out = {k: m[k] for k in attrs(m)}
    return compact({**out, "tris": np.concatenate(up)}), compact({**out, "tris": np.concatenate(down)})


def chains(seg):
    """Join (a, b) segments into runs of point ids. A closed run repeats its first point."""
    link = {}
    for a, b in seg:
        if a != b:
            link.setdefault(a, set()).add(b)
            link.setdefault(b, set()).add(a)
    out = []
    while link:
        ends = [k for k, v in link.items() if len(v) == 1]
        a = ends[0] if ends else next(iter(link))
        run = [a]
        while link.get(a):
            b = link[a].pop()
            link[b].discard(a)
            if not link[a]:
                del link[a]
            run.append(b)
            a = b
        link = {k: v for k, v in link.items() if v}
        out.append(run)
    return out


def weld(p, tol=1e-5):
    _, i = np.unique(np.round(p / tol).astype(np.int64), axis=0, return_inverse=True)
    return i.reshape(-1)


def border(m):
    """Open edges of a mesh, as runs of positions, normals and weights."""
    w = weld(m["pos"])
    first = np.zeros(w.max() + 1, int)
    first[w] = np.arange(len(w))
    t = w[m["tris"]]
    e = np.concatenate([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]])
    e = e[e[:, 0] != e[:, 1]]
    _, idx, n = np.unique(np.sort(e, 1), axis=0, return_index=True, return_counts=True)
    return [line(m, first[r]) for r in chains(e[idx[n == 1]].tolist())]


def line(m, ids):
    return {k: m[k][ids] for k in ("pos", "normal", "weights")}


def contour(m, field, mask=None):
    """Runs of points on the surface where field == 0."""
    ok = np.ones(len(m["tris"]), bool) if mask is None else mask[m["tris"]].all(1)
    t = m["tris"][ok]
    w = weld(m["pos"])
    f = np.where(np.abs(field) < 1e-7, 1e-7, field)
    seg, ids, pts = [], {}, []
    for tri in t[(np.sign(f[t]).min(1) < 0) & (np.sign(f[t]).max(1) > 0)]:
        ends = []
        for a, b in ((0, 1), (1, 2), (2, 0)):
            a, b = tri[a], tri[b]
            if f[a] * f[b] < 0:
                k = (min(w[a], w[b]), max(w[a], w[b]))
                if k not in ids:
                    ids[k] = len(pts)
                    pts.append((a, b, f[a] / (f[a] - f[b])))
                ends.append(ids[k])
        seg.append(tuple(ends))
    if not pts:
        return []
    a, b, s = (np.array(x) for x in zip(*pts))
    s = s[:, None]
    p = {k: m[k][a] * (1 - s) + m[k][b] * s for k in ("pos", "normal", "weights")}
    p["normal"] = unit(p["normal"])
    return [{k: v[r] for k, v in p.items()} for r in chains(seg) if len(r) > 3]


def thin(run, longest, tol=0.0005, fine=0.006):
    """Even out a run, then drop points that move the line less than `tol`."""
    closed = np.allclose(run["pos"][0], run["pos"][-1])
    d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(run["pos"], axis=0), axis=1))]
    keep = np.r_[True, np.diff(d) > 1e-6]
    d = d[keep]
    x = np.linspace(0, d[-1], max(int(round(d[-1] / fine)), 4) + 1)
    out = {k: np.stack([np.interp(x, d, c) for c in v[keep].T], 1) for k, v in run.items()}
    for k, passes in (("pos", 2), ("normal", 6)):
        v = np.concatenate([out[k][-2:-1], out[k], out[k][1:2]]) if closed else out[k].copy()
        for _ in range(passes):
            v[1:-1] = v[1:-1] / 2 + (v[:-2] + v[2:]) / 4
        out[k] = v[1:-1] if closed else v
    out["normal"] = unit(out["normal"])
    # Smoothing sinks a line on a bulge, so lift it back out.
    was = np.stack([np.interp(x, d, c) for c in run["pos"][keep].T], 1)
    out["pos"] += out["normal"] * np.einsum("ij,ij->i", was - out["pos"], out["normal"]).clip(0)[:, None]
    p, pick, i = out["pos"], [0], 0
    while i < len(p) - 1:
        j = i + 1
        while j + 1 < len(p) and x[j + 1] - x[i] <= longest:
            c = unit(p[j + 1] - p[i])
            q = p[i + 1:j + 1] - p[i]
            if np.linalg.norm(q - (q @ c)[:, None] * c, axis=1).max() > tol:
                break
            j += 1
        pick.append(j)
        i = j
    out = {k: v[pick] for k, v in out.items()}
    if closed:
        for k in out:
            out[k][-1] = out[k][0]
    return out


def tube(run, radius, sides=4, lift=0.3, flat=1.0, close=True):
    """A half-buried cord along a run: `sides` strips over the top, squashed by `flat`."""
    p, n, w = run["pos"], run["normal"], run["weights"]
    d = np.gradient(p, axis=0)
    if len(p) > 3 and np.allclose(p[0], p[-1]):
        d[0] = d[-1] = p[1] - p[-2]
    d = unit(d)
    side = unit(np.cross(d, n))
    ang = np.linspace(-0.62 * np.pi, 0.62 * np.pi, sides + 1)
    rim = np.sin(ang)[None, :, None] * side[:, None] + flat * np.cos(ang)[None, :, None] * n[:, None]
    nn = unit(np.sin(ang)[None, :, None] * side[:, None] + np.cos(ang)[None, :, None] / flat * n[:, None])
    pos = p[:, None] + rim * radius + n[:, None] * radius * flat * lift
    k = sides + 1
    run_len = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
    uv = np.stack(np.broadcast_arrays(np.arange(k)[None] / sides * 0.1, run_len[:, None] * 25), -1)
    i = np.arange(len(p) - 1)[:, None] * k + np.arange(sides)[None]
    i = i.reshape(-1)
    tris = np.concatenate([np.stack([i, i + k, i + 1], 1), np.stack([i + 1, i + k, i + k + 1], 1)])
    out = dict(pos=pos.reshape(-1, 3), normal=nn.reshape(-1, 3), uv=uv.reshape(-1, 2),
               weights=np.repeat(w, k, 0), tris=tris)
    a = out["pos"][tris]
    fn = np.cross(a[:, 1] - a[:, 0], a[:, 2] - a[:, 0])
    if (fn * out["normal"][tris[:, 0]]).sum() < 0:
        out["tris"] = tris[:, ::-1]
    return out


# ---------------------------------------------------------------- sources

def pack(name):
    d = gzip.decompress(open(f"{mh.ARA}/proxies/{name}.pack", "rb").read())
    k = int.from_bytes(d[4:8], "little")
    head = json.loads(d[8:8 + k])
    kind = {"Uint32Array": "<u4", "Float32Array": "<f4", "Uint8Array": "u1"}
    return head["meta"], {a["name"]: np.frombuffer(d, kind[a["type"]], a["length"], 8 + k + a["offset"])
                          for a in head["arrays"]}


def proxy(s, name, rigid=False):
    """A MakeHuman proxy (hair, brows, lashes) fitted to a shaped body."""
    meta, a = pack(name)
    ref, w = a["refs"].reshape(-1, 3).astype(int), a["weights"].reshape(-1, 3)
    scale = [abs(s.verts[p, i] - s.verts[q, i]) / d for i, (p, q, d) in enumerate(meta["scale"])]
    pos = (s.verts[ref] * w[..., None]).sum(1) + a["offsets"].reshape(-1, 3) * scale * np.array([-1, 1, -1])
    jw = (s.weights[ref] * w[..., None]).sum(1).clip(0)
    if rigid:
        jw = np.eye(len(s.names))[np.full(len(pos), s.names.index("head"))]
    fv, fu = a["faceVerts"].reshape(-1, 4).astype(int), a["faceUVs"].reshape(-1, 4).astype(int)
    uv = a["uvs"].reshape(-1, 2) * [1, -1] + [0, 1]
    return corners(pos, vertex_normals(pos, triangulate(fv)), jw, uv, fv, fu)


def corners(pos, normal, weights, uv, fv, fu):
    """Split vertices where the uv differs."""
    key, inv = np.unique(np.stack([fv.ravel(), fu.ravel()], 1), axis=0, return_inverse=True)
    v, u = key.T
    return dict(pos=pos[v], normal=normal[v], weights=weights[v], uv=uv[u],
                tris=triangulate(inv.reshape(fv.shape)))


def picture(name, mode="RGB"):
    return np.asarray(Image.open(f"{TEX}/{name}").convert(mode), np.float32) / 255


def sample(img, uv):
    h, w = img.shape[:2]
    c = np.stack([uv[..., 1] * h - 0.5, uv[..., 0] * w - 0.5])
    return np.stack([ndi.map_coordinates(img[..., i], c, order=1, mode="nearest") for i in range(img.shape[2])], -1)


def jpg(a, size=None, q=88):
    im = Image.fromarray((np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8))
    if size and size < im.width:
        im = im.resize((size, im.height * size // im.width), Image.LANCZOS)
    f = io.BytesIO()
    im.save(f, "JPEG", quality=q, subsampling=0 if q > 90 else 2)
    return f.getvalue()


def png(a, size=None, colours=64):
    im = Image.fromarray((np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8), "RGBA")
    if size and size < im.width:
        im = im.resize((size, im.height * size // im.width), Image.LANCZOS)
    im = im.quantize(colours, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.NONE)
    f = io.BytesIO()
    im.save(f, "PNG", optimize=True)
    return f.getvalue()


# ---------------------------------------------------------------- baking

def raster(uv, tris, values, w, h):
    """Paint per-vertex `values` into a (h, w) texture. Returns (image, covered)."""
    out, hit = np.zeros((h, w, values.shape[1]), np.float32), np.zeros((h, w), bool)
    p = uv * [w, h] - 0.5
    for t in tris:
        a, b, c = p[t]
        x0, y0 = np.maximum(np.floor(p[t].min(0)).astype(int), 0)
        x1, y1 = np.minimum(np.ceil(p[t].max(0)).astype(int) + 1, [w, h])
        den = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
        if abs(den) < 1e-12 or x1 <= x0 or y1 <= y0:
            continue
        x, y = np.arange(x0, x1)[None], np.arange(y0, y1)[:, None]
        l0 = ((b[1] - c[1]) * (x - c[0]) + (c[0] - b[0]) * (y - c[1])) / den
        l1 = ((c[1] - a[1]) * (x - c[0]) + (a[0] - c[0]) * (y - c[1])) / den
        l2 = 1 - l0 - l1
        m = (l0 > -0.02) & (l1 > -0.02) & (l2 > -0.02)
        if m.any():
            v = values[t]
            out[y0:y1, x0:x1][m] = l0[m][:, None] * v[0] + l1[m][:, None] * v[1] + l2[m][:, None] * v[2]
            hit[y0:y1, x0:x1] |= m
    return out, hit


def bleed(img, hit):
    i = ndi.distance_transform_edt(~hit, return_distances=False, return_indices=True)
    return img[i[0], i[1]]


def warp(m, uv, want):
    """Stretch one island's uvs along each axis, so skin that matters gets more of the picture. `want` is how fine
    each vertex should be. No seams move."""
    t = m["tris"]
    p, q = m["pos"][t], uv[t]
    e1, e2, d1, d2 = p[:, 1] - p[:, 0], p[:, 2] - p[:, 0], q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]
    det = d1[:, 0] * d2[:, 1] - d2[:, 0] * d1[:, 1]
    ok = np.abs(det) > 1e-10
    det = np.where(ok, det, 1)[:, None]
    along = ((e1 * d2[:, 1:] - e2 * d1[:, 1:]) / det, (e2 * d1[:, :1] - e1 * d2[:, :1]) / det)
    out = np.zeros_like(uv)
    for ax in (0, 1):
        need = np.linalg.norm(along[ax], axis=1) * want[t].max(1) * ok
        x = q[..., ax].mean(1)
        lo, hi = uv[:, ax].min(), uv[:, ax].max()
        k = 60
        b = np.clip(((x - lo) / (hi - lo) * k).astype(int), 0, k - 1)
        d = np.array([np.percentile(need[b == i], 85) if (b == i).any() else 0 for i in range(k)])
        d = ndi.gaussian_filter1d(np.maximum(d, 0.12 * d.max()), 1.5, mode="nearest")
        s = np.r_[0, np.cumsum(d)] / d.sum()
        out[:, ax] = np.interp((uv[:, ax] - lo) / (hi - lo), np.linspace(0, 1, k + 1), s)
    return out


def repack(m, w, h, strip, want=None):
    """New uvs for kept skin faces: the biggest island fills the texture, small ones share a strip below it."""
    n = len(m["pos"])
    e = np.concatenate([m["tris"][:, [0, 1]], m["tris"][:, [1, 2]]])
    k, lab = connected_components(coo_matrix((np.ones(len(e)), e.T), (n, n)), False)
    box = [(m["uv"][lab == i].min(0), m["uv"][lab == i].max(0)) for i in range(k)]
    area = [np.prod(b - a) for a, b in box]
    order = np.argsort(area)[::-1]
    big = [i for i in order if area[i] > 0.3 * area[order[0]]]
    small = [i for i in order if i not in big]
    out, g = np.zeros((n, 2)), 6
    main = h - (strip if small else 0)
    for j, i in enumerate(big):
        a, b = box[i]
        cw = w / len(big)
        at = (m["uv"][lab == i] - a) / (b - a)
        if want is not None:
            one = compact({**m, "at": np.zeros((n, 2)), "id": np.arange(n)[:, None], "tris": m["tris"][lab[m["tris"][:, 0]] == i]})
            at = np.zeros((n, 2))
            at[one["id"][:, 0]] = warp(one, one["uv"], want[one["id"][:, 0]])
            at = at[lab == i]
        out[lab == i] = (at * [cw - 2 * g, main - 2 * g] + [j * cw + g, g]) / [w, h]
    cw = w / max(len(small), 1)
    for j, i in enumerate(small):
        a, b = box[i]
        out[lab == i] = ((m["uv"][lab == i] - a) / np.maximum(b - a, 1e-9) * [cw - 2 * g, strip - 2 * g]
                         + [j * cw + g, main + g]) / [w, h]
    return out


def noise(rng, h, w, sigma):
    n = ndi.gaussian_filter(rng.standard_normal((h, w)).astype(np.float32), sigma, mode="wrap")
    return n / n.std()


def normal_map(height, strength):
    gy, gx = np.gradient(height)
    n = unit(np.stack([-gx * strength, gy * strength, np.ones_like(gx)], -1))
    return n * 0.5 + 0.5


def noise3(seed, pos, size):
    """Smooth noise in space, `size` metres across, so it is even whatever the uvs do."""
    v = np.random.default_rng(seed).standard_normal((48, 48, 48)).astype(np.float32)
    q = np.moveaxis(pos / size + seed * 7.31, -1, 0)
    return ndi.map_coordinates(v, q, order=1, mode="grid-wrap") * 1.5


def relief(height, pos, hit):
    """Normal map of a height in metres, using how large each texel is on the skin."""
    sx, sy = (ndi.gaussian_filter(np.linalg.norm(np.gradient(pos, axis=a), axis=-1), 4) for a in (1, 0))
    good = np.median(sx[hit])
    gy, gx = np.gradient(height)
    n = unit(np.stack([-gx / np.clip(sx, good / 4, good * 8), gy / np.clip(sy, good / 4, good * 8), np.ones_like(gx)], -1))
    return n * 0.5 + 0.5


def shut_in(m, others, reach=0.04, rays=96):
    """How open to the sky each vertex is, 0..1: dark in nostrils, ears, between lips and lids, under the chin."""
    import bpy  # noqa: F401  (brings mathutils)
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
    p = np.concatenate([m["pos"]] + [o["pos"] for o in others])
    off = np.cumsum([len(m["pos"])] + [len(o["pos"]) for o in others])
    t = np.concatenate([m["tris"]] + [o["tris"] + k for o, k in zip(others, off)])
    tree = BVHTree.FromPolygons(p.tolist(), t.tolist())
    rng = np.random.default_rng(1)
    w = weld(m["pos"])
    out = np.zeros(w.max() + 1)
    _, first = np.unique(w, return_index=True)
    d = unit(rng.standard_normal((rays, 3)))
    for i, k in enumerate(first):
        n = m["normal"][k]
        o = Vector(m["pos"][k] + n * 0.0004)
        v = unit(d + n * 1.02)
        got = 0.0
        for q in v:
            hit = tree.ray_cast(o, Vector(q), reach)[3]
            got += 1.0 if hit is None else 0.6 * hit / reach
        out[i] = got / rays
    return out[w]


def orm(rough, metal=None, ao=None):
    one = np.ones_like(rough)
    return np.stack([one if ao is None else ao, rough, one * 0 if metal is None else metal], -1)


# ---------------------------------------------------------------- the skin suit

def axis_coords(s, pos, chain, front):
    """(distance along, angle round, distance from) a chain of joints. Angle 0 is towards `front`."""
    a = np.array([s.joints[c] for c in chain])
    best, out = np.full(len(pos), np.inf), np.zeros((len(pos), 3))
    start = 0.0
    for i in range(len(a) - 1):
        d = a[i + 1] - a[i]
        ln = np.linalg.norm(d)
        d = d / ln
        t = (pos - a[i]) @ d
        lo, hi = (-1e9 if i == 0 else 0), (1e9 if i == len(a) - 2 else ln)
        c = a[i] + np.clip(t, lo, hi)[:, None] * d
        r = pos - c
        dist = np.linalg.norm(r, axis=1)
        x = unit(front - d * (front @ d))
        y = np.cross(d, x)
        m = dist < best
        best[m] = dist[m]
        out[m] = np.stack([start + np.clip(t, lo, hi), np.arctan2(r @ y, r @ x), dist], 1)[m]
        start += ln
    return out


def collar(s, pos):
    """Signed height above the neck line, which rises towards the back."""
    j = s.joints["neck_01"]
    d = pos - j
    return d[:, 1] - 0.30 * (d[:, 2] + 0.01) - 0.026


def cuff(s, pos, side):
    """Signed distance past the wrist, towards the fingers."""
    a, b = s.joints[f"lowerarm_{side}"], s.joints[f"hand_{side}"]
    near = np.linalg.norm(pos - b, axis=1) < 0.25
    return np.where(near, (pos - b) @ unit(b - a) + 0.012, -1.0)


def suit(s, skin):
    """The suit as named panels plus trim, from MakeHuman's 'tights' helper, which has no body detail."""
    _, _, faces, groups = base()
    q = np.array([[c[0] for c in f] for f, g in zip(faces, groups) if g == "helper-tights"])
    used, inv = np.unique(q, return_inverse=True)
    q = inv.reshape(-1, 4)
    pos, w = s.verts[used].copy(), s.weights[used]
    tris = triangulate(q)
    e = np.concatenate([tris[:, [0, 1]], tris[:, [1, 2]], tris[:, [2, 0]]])
    a = coo_matrix((np.ones(len(e)), e.T), (len(pos),) * 2).tocsr()
    a = ((a + a.T) > 0).astype(float)
    a = a.multiply(1 / a.sum(1)).tocsr()
    # A sports-top smoothing of the chest and seat.
    hips, chest = s.joints["pelvis"], s.joints["spine_03"]
    area = np.maximum(smooth(-pos[:, 2], 0.03, 0.09) * smooth(-np.abs(pos[:, 1] - chest[1]), -0.22, -0.12),
                      smooth(-np.abs(pos[:, 1] - hips[1] + 0.06), -0.16, -0.08) * (np.abs(pos[:, 0]) < 0.2)) * 0.45
    for _ in range(6):
        pos += (a @ pos - pos) * area[:, None]
    # Keep clear of the skin that stays in the model.
    tree = cKDTree(skin["pos"])
    n = vertex_normals(pos, tris)
    for _ in range(4):
        d, i = tree.query(pos, 4)
        near = d[:, 0] < 0.03
        gap = ((pos[:, None] - skin["pos"][i]) * skin["normal"][i]).sum(-1).min(1)
        pos += n * np.where(near, np.clip(SUIT + 0.0008 - gap, 0, 0.006), 0)[:, None]
        mouth = np.maximum(smooth(collar(s, pos), -0.05, -0.005),
                           np.maximum(*(smooth(cuff(s, pos, sd), -0.05, -0.005) for sd in "lr")))
        gap = np.einsum("ij,ij->i", pos - skin["pos"][i[:, 0]], skin["normal"][i[:, 0]])
        pos -= n * (np.clip(gap - SUIT - 0.0012, 0, 0.008) * mouth * near)[:, None]
    # Boots: thicker, with a flat sole on the floor.
    ankle = s.joints["foot_l"][1]
    boot_top = ankle + 0.045
    pos += n * (0.0025 * smooth(-pos[:, 1], -boot_top - 0.004, -boot_top + 0.004))[:, None]
    pos[:, 1] = np.maximum(pos[:, 1], 0)
    n = vertex_normals(pos, tris)

    m = dict(pos=pos, normal=n, weights=w, uv=np.zeros((len(pos), 2)), tris=tris)
    m = split(m, collar(s, pos))[1]
    for side in "lr":
        m = split(m, cuff(s, m["pos"], side))[1]
    hems = border(m)

    arm_cols = [i for i, n in enumerate(s.names) if n.startswith(("upperarm", "lowerarm", "hand"))]

    def limb(m):
        """Which limb (0 torso, 1 2 arms, 3 4 legs) each vertex is on, and its along / angle / radius."""
        p = m["pos"]
        crotch = s.joints["thigh_l"][1] - 0.085
        kind = np.zeros(len(p), int)
        arm = m["weights"][:, arm_cols].sum(1) > 0.5
        kind[arm] = np.where(p[arm, 0] < 0, 1, 2)
        leg = (p[:, 1] < crotch) & ~arm
        kind[leg] = np.where(p[leg, 0] < 0, 3, 4)
        fwd = np.array([0, 0, -1.0])
        c = np.zeros((5, len(p), 3))
        mid = s.joints["spine_01"][2]
        c[0] = np.stack([p[:, 1], np.arctan2(p[:, 0], -(p[:, 2] - mid)), np.hypot(p[:, 0], p[:, 2] - mid)], 1)
        for i, sd in ((1, "l"), (2, "r")):
            c[i] = axis_coords(s, p, [f"upperarm_{sd}", f"lowerarm_{sd}", f"hand_{sd}"], fwd)
            c[i + 2] = axis_coords(s, p, [f"thigh_{sd}", f"calf_{sd}", f"foot_{sd}"], fwd)
            # Mirror so a positive angle is the outside of the limb on both sides.
            c[i, :, 1] *= 1 if sd == "r" else -1
            c[i + 2, :, 1] *= 1 if sd == "r" else -1
        return kind, c

    kind, c = limb(m)
    out = {"red": [], "silver": [], "seam": [], "boot_trim": []}
    y = m["pos"][:, 1]
    ax = np.abs(m["pos"][:, 0])
    waist, top = s.joints["spine_01"][1], s.joints["upperarm_l"][1]
    # Cooling lines: pairs over the chest, shoulder and back, and down the arms and legs.
    base_x = 0.050 + 0.026 * smooth(y, waist, top) + 0.012 * smooth(-y, -waist, -waist + 0.16)
    for x, col in ((0, "red"), (0.011, "silver"), (-0.022, "silver")):
        for sgn in (-1, 1):
            half = (kind == 0) & (m["pos"][:, 0] * sgn > 0.005) & (y > waist - 0.10)
            out[col] += contour(m, ax - base_x - x, half)
    for i in (1, 2, 3, 4):
        ang, r = c[i, :, 1], np.maximum(c[i, :, 2], 0.02)
        k = kind == i
        lim = k & (y > boot_top + 0.004) if i > 2 else k & (c[i, :, 0] > 0.045)
        at = 1.75 if i < 3 else 0.8
        for off, col in ((0, "red"), (0.011, "silver")):
            f = ang - at - off / r
            out[col] += contour(m, f, lim & (np.abs(f) < 1.2))
    # Panels: one strip from armpit to boot down each side, and one under each arm, in a darker knit.
    j = s.joints
    knots = [j[k] for k in ("foot_l", "calf_l", "thigh_l", "spine_01", "spine_03")]
    at_y = [k[1] for k in knots]
    zc = np.interp(y, at_y, [k[2] for k in knots])
    leg_x = np.interp(y, at_y[:3], [-k[0] for k in knots[:3]])
    wide = np.interp(y, at_y, [0.018, 0.034, 0.050, 0.046, 0.036])
    f = np.minimum(wide - np.abs(m["pos"][:, 2] - zc), (ax - leg_x) * 2)
    pit = j["upperarm_l"][1] - 0.10
    f = np.minimum(f, pit - y)
    arm = kind % 5 % 3 * (kind < 3) > 0
    f[arm] = -0.02
    for i in (1, 2):
        k = kind == i
        a_in = np.abs(np.angle(np.exp(1j * (c[i, k, 1] + 1.45))))
        f[k] = np.minimum((0.60 - a_in) * 0.045, c[i, k, 0] - 0.10)
    m["panel"] = f[:, None]
    boot_f = boot_top - y
    boot, m = split(m, boot_f)
    boot = {k: v for k, v in boot.items() if k != "panel"}
    side, main = split(m, m["panel"][:, 0])
    # Trim along every panel edge, resting on the cloth.
    for run in border(side):
        out["seam"].append(run)
    out["boot_trim"] += border(boot)
    out["seam"] += contour(boot, boot["pos"][:, 1] - 0.013)

    def cloth(m, tile=0.04):
        """Metric uvs round each limb, so the knit is the same size everywhere."""
        m = {k: v for k, v in m.items() if k != "panel"}
        kind, c = limb(m)
        t = m["tris"]
        kt = np.median(kind[t], 1).astype(int)
        rad = [0.15, 0.045, 0.045, 0.07, 0.07]
        co = c[kt[:, None], t]
        an = co[..., 1]
        an = an[:, :1] + np.angle(np.exp(1j * (an - an[:, :1])))
        turns = np.array([max(round(2 * np.pi * r / tile), 1) for r in rad])[kt][:, None]
        uv = np.stack([an / (2 * np.pi) * turns, co[..., 0] / tile], -1)
        key = np.concatenate([t.reshape(-1, 1), np.round(uv.reshape(-1, 2) * 512)], 1).astype(np.int64)
        _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
        v = t.reshape(-1)[first]
        return dict(pos=m["pos"][v], normal=m["normal"][v], weights=m["weights"][v],
                    uv=uv.reshape(-1, 2)[first], tris=inv.reshape(-1, 3))

    cords = lambda runs, r, step, **k: merge([tube(thin(x, step), r, **k) for x in runs])
    return dict(main=cloth(main), side=cloth(side), boot=cloth(boot, 0.05),
                red=cords(out["red"], 0.0024, 0.05, sides=3), silver=cords(out["silver"], 0.0024, 0.05, sides=3),
                seam=merge([cords(out["seam"], 0.0022, 0.05, sides=2, flat=0.45),
                            cords(out["boot_trim"], 0.0035, 0.03, sides=2, flat=0.6),
                            cords(hems, 0.0032, 0.03, sides=4, flat=0.9, lift=0.0)]))


def fabric():
    """A tiling ribbed knit, 4 cm across: colour, normal, roughness."""
    n = REAL["fabric"]
    rng = np.random.default_rng(5)
    y, x = np.mgrid[0:n, 0:n] / n
    ribs, rows = 20, 28
    u = x * ribs
    # A knit stitch: two slanted strands per rib.
    v = y * rows + 0.55 * np.abs((u % 1) - 0.5) * 2
    strand = np.abs(np.sin(np.pi * v)) ** 0.7 * np.abs(np.sin(np.pi * u)) ** 0.5
    h = strand + 0.10 * noise(rng, n, n, 0.8)
    tone = 0.88 + 0.09 * strand + 0.012 * noise(rng, n, n, 14) + 0.03 * noise(rng, n, n, 1)
    col = np.clip(tone, 0, 1.1)[..., None] * np.array([0.80, 0.80, 0.80])
    return col, normal_map(ndi.gaussian_filter(h, 1, mode="wrap"), 0.9), orm(np.clip(0.80 - 0.10 * strand + 0.02 * noise(rng, n, n, 3), 0, 1),
                                        ao=0.75 + 0.25 * strand)


# ---------------------------------------------------------------- head, hands, eyes, hair

def kept_skin(s):
    """Head and hand meshes, cut a little inside the suit openings, with MakeHuman uvs (v down) kept as `src`."""
    pos = s.verts[:13380]
    nrm = vertex_normals(pos, triangulate(s.faces[..., 0]))
    uv = s.uvs * [1, -1] + [0, 1]
    m = corners(pos, nrm, s.weights[:13380], uv, s.faces[..., 0], s.faces[..., 1])
    head = split(m, collar(s, m["pos"]) + 0.028)[0]
    # Hands also pass the neck height test when nothing else is there, so keep the part round the head only.
    c = s.joints["head"]
    head = compact({**head, "tris": head["tris"][np.linalg.norm(head["pos"][head["tris"]].mean(1) - c, axis=1) < 0.3]})
    hands = merge([split(m, cuff(s, m["pos"], sd) + 0.022)[0] for sd in "lr"])
    for x in (head, hands):
        x["src"] = x["uv"].copy()
    return head, hands


def tuck(s, head):
    """Make the throat move with collars, so it neither comes through nor leaves a gap on looking up."""
    f = collar(s, head["pos"])
    ref = head["weights"][np.abs(f + 0.012) < 0.010].mean(0)
    front = smooth(-head["pos"][:, 2], -s.joints["neck_01"][2], -s.joints["neck_01"][2] + 0.05)
    k = (smooth(-f, -0.036, -0.012) * front)[:, None]
    head["weights"] = head["weights"] * (1 - k) + ref * k


def eye_shape(s, side):
    """Centre and radii of the eyeball MakeHuman fits behind the lids."""
    _, a = pack("eyes_high-poly")
    ref, w = a["refs"].reshape(-1, 3).astype(int), a["weights"].reshape(-1, 3)
    p = (s.verts[ref] * w[..., None]).sum(1)
    p = p[(p[:, 0] < 0) == (side == "l")]
    return (p.min(0) + p.max(0)) / 2, (p.max(0) - p.min(0)) / 2


IRIS = 0.0060


def shut(s, eyes, lids):
    """Closes the eyes: a function that adds the shape `shut` to a mesh. MakeHuman's closing lids, stretched
    to meet on this person's face and kept off the eyeball."""
    pos, tris = s.verts[:13380], triangulate(s.faces[..., 0])
    move = np.zeros_like(pos)
    for side, (c, r), (line, _) in zip(("left", "right"), eyes, lids):
        i, d = mh.load_target(f"expression/units/caucasian/eye-{side}-closure")
        i, d = i[i < 13380], mh.to_game(d[i < 13380])
        one = np.zeros_like(pos)
        one[i] = d
        # How much of it brings the upper edge down to the lower one, all along the eye.
        after = line + _carry(pos, one, line)
        x = np.linspace(line[:, 0].min(), line[:, 0].max(), 40)[4:-4]
        up = line[:, 1] > np.interp(line[:, 0], line[[line[:, 0].argmin(), line[:, 0].argmax()], 0],
                                    line[[line[:, 0].argmin(), line[:, 0].argmax()], 1])

        def gap(p):
            edge = [np.interp(x, *p[k][np.argsort(p[k][:, 0])][:, :2].T) for k in (up, ~up)]
            return edge[0] - edge[1]

        was, now = gap(line), gap(after)
        part = ndi.gaussian_filter1d(np.clip((was + 0.0004) / np.maximum(was - now, 1e-4), 0.3, 1.6), 3, mode="nearest")
        d = d * np.interp(pos[i, 0], x, part)[:, None]
        # Clear of the ball and its cornea.
        q = pos[i] + d - c
        far = np.linalg.norm(q / r, axis=1)
        clear = 1 + (0.0006 + 0.0007 * smooth(-np.hypot(q[:, 0], q[:, 1]), -IRIS * 1.5, -IRIS * 0.5)) / r.mean()
        near = (np.linalg.norm(d, axis=1) > 0.001) & (q[:, 2] < 0)
        q *= np.where(near, np.maximum(1, clear / far), 1)[:, None]
        move[i] = q + c - pos[i]
    turn = vertex_normals(pos + move, tris) - vertex_normals(pos, tris)

    def close(m, strand=0):
        """`strand`: points in one hair, root first. It goes with its root and swings down with the lid."""
        go, spin = _carry(pos, move, m["pos"]), _carry(pos, turn, m["pos"])
        if strand:
            root = m["pos"].reshape(-1, strand, 3)[:, :2].mean(1).repeat(strand, 0)
            down = _carry(pos, move, root)
            a = -1.25 * np.clip(-down[:, 1] / 0.006, 0, 1)

            def swing(v):
                return np.stack([v[:, 0], v[:, 1] * np.cos(a) - v[:, 2] * np.sin(a), v[:, 1] * np.sin(a) + v[:, 2] * np.cos(a)], 1)
            go, spin = root + down + swing(m["pos"] - root) - m["pos"], swing(m["normal"]) - m["normal"]
        m.setdefault("shapes", {})["shut"] = go, spin
    return close


# What sets one face apart from the next, from MakeHuman's sliders. Each works from -1 to 1.
FACES = {
    "nose": {"nose/nose-scale-horiz-incr": 0.6, "nose/nose-scale-vert-incr": 0.5, "nose/nose-scale-depth-incr": 0.6, "nose/nose-width3-incr": 0.4},
    "hook": {"nose/nose-hump-incr": 0.9, "nose/nose-point-down": 0.5},
    "chin": {"chin/chin-prominent-incr": 0.7, "chin/chin-height-incr": 0.7},
    "jaw": {"chin/chin-width-incr": 0.8, "chin/chin-bones-incr": 0.8},
    "cheeks": {f"cheek/{s}-cheek-{k}-incr": 0.8 for s in "lr" for k in ("volume", "inner")},
    "mouth": {"mouth/mouth-scale-horiz-incr": 0.8},
    "lips": {"mouth/mouth-upperlip-volume-incr": 0.7, "mouth/mouth-lowerlip-volume-incr": 0.7,
             "mouth/mouth-upperlip-height-incr": 0.3, "mouth/mouth-lowerlip-height-incr": 0.3},
    "old": {"head/head-age-incr": 0.8, "mouth/mouth-laugh-lines-in": 0.6, "mouth/mouth-angles-down": 0.4},
}


def faces(s, eyes):
    """A function that adds the shapes in FACES to a head. The eyes, brows and hair stay put, so the skin round them must."""
    pos, tris = s.verts[:13380], triangulate(s.faces[..., 0])
    still = smooth(np.min([np.linalg.norm(pos - c, axis=1) for c, _ in eyes], 0), 0.020, 0.034)
    still = still * smooth(-pos[:, 1], -eyes[0][0][1] - 0.022, -eyes[0][0][1] - 0.004)
    still = still * smooth(collar(s, pos), 0.0, 0.03)
    was, moves = vertex_normals(pos, tris), {}
    for name, mix in FACES.items():
        move = np.zeros_like(pos)
        for target, w in mix.items():
            i, d = mh.load_target(target)
            np.add.at(move, i[i < 13380], mh.to_game(d[i < 13380]) * w)
        move *= still[:, None]
        moves[name] = move, vertex_normals(pos + move, tris) - was

    def add(m):
        m.setdefault("shapes", {}).update({n: (_carry(pos, d, m["pos"]), _carry(pos, t, m["pos"])) for n, (d, t) in moves.items()})
    return add


def _carry(pos, move, at):
    """What moves points `pos` by `move`, for points `at` between them."""
    d, k = cKDTree(pos).query(at, 4)
    w = 1 / np.maximum(d, 1e-6) ** 3
    return (move[k] * (w / w.sum(1, keepdims=True))[..., None]).sum(1)


def eyeball(s, side):
    c, r = eye_shape(s, side)
    segs, rings = 36, [0, 9, 17, 22, 27, 36, 46, 56, 68, 84, 100]
    th = np.radians(rings)[:, None]
    ph = np.linspace(0, 2 * np.pi, segs + 1)[None]
    d = np.stack(np.broadcast_arrays(np.sin(th) * np.cos(ph), np.sin(th) * np.sin(ph), -np.cos(th)), -1)
    pos = d * r
    rho = np.hypot(pos[..., 0], pos[..., 1])
    pos[..., 2] -= 0.0007 * smooth(-rho, -IRIS * 1.1, 0)     # the cornea stands proud
    toe = (1 if side == "l" else -1) * 0.018                 # eyes meet about 2 m away
    rot = np.array([[np.cos(toe), 0, -np.sin(toe)], [0, 1, 0], [np.sin(toe), 0, np.cos(toe)]])
    arc = np.minimum(rho, 0.0155)
    uv = 0.5 + np.stack([np.cos(ph) * arc, -np.sin(ph) * arc], -1) / (2 * 0.0157)
    k = segs + 1
    i = (np.arange(len(rings) - 1)[:, None] * k + np.arange(segs)[None]).ravel()
    tris = np.concatenate([np.stack([i, i + k, i + k + 1], 1), np.stack([i, i + k + 1, i + 1], 1)])
    pos = pos.reshape(-1, 3) @ rot.T
    a = pos[tris]
    fn = np.cross(a[:, 1] - a[:, 0], a[:, 2] - a[:, 0])
    ok = np.linalg.norm(fn, axis=1) > 1e-12
    flip = (fn * a.mean(1)).sum() < 0
    tris = tris[ok][:, ::-1] if flip else tris[ok]
    n = vertex_normals(pos, tris)
    w = weld(pos)
    acc = np.zeros((w.max() + 1, 3))
    np.add.at(acc, w, n)
    jw = np.eye(len(s.names))[np.full(len(pos), s.names.index("head"))]
    return dict(pos=pos + c, normal=unit(acc[w]), uv=uv.reshape(-1, 2), weights=jw, tris=tris)


# Outer and inner colour of the iris.
IRIS_RGB = {"brownlight": ((104, 76, 44), (150, 104, 52)), "green": ((82, 106, 92), (140, 132, 84)),
            "darkbrown": ((58, 36, 24), (92, 56, 32))}


def eye_texture(colour, lids, eyes):
    """Eye white and iris. The picture is 31.4 mm across, x runs outwards from the nose. Alpha is unused."""
    n = REAL["eyes"]
    rng = np.random.default_rng(9)
    y, x = (np.mgrid[0:n, 0:n] + 0.5) / n * 2 - 1
    x, y = x * 0.0157, -y * 0.0157
    rho, an = np.hypot(x, y), np.arctan2(y, x)
    r = rho / IRIS
    # Fibres: noise that changes quickly round the iris and slowly along it.
    turn = (an / (2 * np.pi)) % 1
    f = np.zeros((n, n))
    for k, amp, drift in ((90, 1.0, 1.2), (170, 0.7, 2.5), (36, 0.7, 0.6)):
        grid = ndi.gaussian_filter1d(rng.standard_normal((k, 24)), 0.6, axis=1)
        f += amp * ndi.map_coordinates(grid, [turn * k + 0.4 * np.sin(r * 9), np.clip(r, 0, 1.2) * 4 * drift], order=1, mode="grid-wrap")
    f /= f.std()
    outer, inner = (np.array(c) / 255 for c in IRIS_RGB[colour])
    k = smooth(r + 0.03 * f, 0.42, 0.68)[..., None]
    iris = inner * (1 - k) + outer * k
    iris = iris * (1 + 0.20 * f * smooth(r, 0.34, 0.5))[..., None]
    iris *= 1 + 0.35 * (np.exp(-((r - 0.52 - 0.02 * f) / 0.05) ** 2))[..., None]
    iris *= 1 - 0.72 * smooth(r, 0.80, 0.99)[..., None]
    pupil = smooth(r, 0.33, 0.375)[..., None]
    iris = iris * pupil + 0.012 * (1 - pupil)
    # White, with a warmer rim and a few fine vessels from the corners.
    white = np.ones((n, n, 3)) * np.array([0.83, 0.795, 0.765])
    veins = Image.new("L", (n * 2, n * 2), 0)
    draw = ImageDraw.Draw(veins)
    for _ in range(70):
        side = rng.choice([-1, 1])
        a = (0 if side > 0 else np.pi) + rng.normal(0, 0.55)
        q, d = np.array([np.cos(a), np.sin(a)]) * 0.0145, a + np.pi
        for _ in range(rng.integers(8, 22)):
            d += rng.normal(0, 0.30)
            to = q + 0.00035 * np.array([np.cos(d), np.sin(d)])
            draw.line([tuple((v * [1, -1] / 0.0157 / 2 + 0.5) * 2 * n) for v in (q, to)], int(rng.uniform(50, 150)), 2)
            q = to
    veins = np.asarray(veins.resize((n, n), Image.BOX), np.float32) / 255
    white *= 1 - ndi.gaussian_filter(veins, 0.6)[..., None] * np.array([0.12, 0.55, 0.50])
    white *= 1 + 0.02 * noise(rng, n, n, 6)[..., None]
    pink = smooth(np.abs(x) + 0.25 * np.abs(y), 0.0080, 0.0138)[..., None]
    white *= 1 - pink * np.array([0.05, 0.24, 0.24])
    s = smooth(r + 0.012 * f, 0.93, 1.06)[..., None]
    img = iris * (1 - s) + white * s
    # The lids shade the eye along their edges, more so the upper one.
    edge, mids = [], []
    for (pts, _), (c, _) in zip(lids, eyes):
        q = (pts - c) * [np.sign(c[0]), 1, 1]
        im = Image.new("L", (n, n), 0)
        ImageDraw.Draw(im).polygon([tuple(v) for v in (q[:, :2] * [1, -1] / 0.0157 / 2 + 0.5) * n], fill=1)
        edge.append(ndi.distance_transform_edt(np.asarray(im)) * 0.0314 / n)
        mids.append((q[:, 1].max() + q[:, 1].min()) / 2)
    gap, y = np.mean(edge, 0), y - np.mean(mids)
    over = smooth(y, -0.002, 0.003)
    img *= 1 - (0.30 + 0.32 * over)[..., None] * np.exp(-np.clip(gap, 0, 1) / (0.0009 + 0.0011 * over))[..., None] * np.array([0.92, 1, 1])
    return img


def beard_area(q, nose, mouth, eye):
    """How thickly a beard grows at points `q`, 0..1."""
    back = smooth(q[..., 2], nose[2] + 0.050, nose[2] + 0.088)              # up in front of the ear, to meet the hair
    b = smooth(-q[..., 1] + 0.045 * back, -nose[1] + 0.000, -nose[1] + 0.016)
    b = np.maximum(b * smooth(np.abs(q[..., 0]), 0.0, 0.004), b * (q[..., 1] < mouth[1]))
    line = mouth[1] + 0.003 + 0.066 * back
    b = b * np.maximum(smooth(-q[..., 1], -line - 0.012, -line + 0.016), smooth(-np.abs(q[..., 0]), -0.030, -0.022))
    b = b * smooth(q[..., 1], mouth[1] - 0.080, mouth[1] - 0.052)
    b = b * (1 - np.exp(-(((q - nose - [0, 0, 0.004]) / [0.017, 0.010, 0.016]) ** 4).sum(-1)))
    return b * smooth(-q[..., 2], -eye[2] - 0.088, -eye[2] - 0.070)


def nose_and_mouth(s, head, eye):
    """The tip of the nose and the middle of the mouth."""
    edges = []
    for lip in ("upper", "lower"):              # MakeHuman's own sliders know which vertices are lips
        i, d = mh.load_target(f"mouth/mouth-{lip}lip-volume-incr")
        i, d = i[i < 13380], np.linalg.norm(d[i < 13380], axis=1)
        p = s.verts[i[d > 0.45 * d.max()]]
        edges += [p.min(0), p.max(0)]
    mouth = np.mean(edges, 0)
    p = head["pos"]
    return p[np.argmin(p[:, 2] + 9 * (np.abs(p[:, 0]) > 0.01) + 9 * (p[:, 1] < mouth[1] + 0.012) + 9 * (p[:, 1] > eye[1]))], mouth


def skin_maps(name, s, head, hands, sc, eyes, lids, balls, brow, who=None, layers=None):
    """Bake colour, normal and roughness for the kept skin only. `who` changes things about the person. With `layers`, a
    dictionary, what a player can choose (beard shadow, brows, make-up) is put in there as masks and not painted on."""
    p = {**PEOPLE[name], **(who or {})}
    seed = sum(map(ord, name))
    rng = np.random.default_rng(seed)
    # `aged` mixes in the matching old skin.
    skins = [(p["skin"], 1 - p.get("aged", 0)), ("old_" + p["skin"].split("_", 1)[1], p.get("aged", 0))]
    full, bare = (sum(picture(f"skin_{k}{x}.jpg") * w for k, w in skins if w) for x in ("", "_bare"))
    mul = np.array(p["skin_mul"], np.float32)
    hair_rgb = np.array(p["hair_rgb"]) / 255
    deep = smooth(-np.array(p["skin_mul"]).mean() * full.mean(), -0.5, -0.3)      # how dark the skin is
    eye = np.mean([c for c, _ in eyes], 0)
    out = {}
    for part, m, w, h, strip in (("head", head, REAL["head"], REAL["head"], 150),
                                 ("hands", hands, REAL["hands"], REAL["hands"], 0)):
        want = None
        if part == "head":
            q = m["pos"]
            az, el = sc.angles(q)
            want = 0.22 + 0.78 * smooth(-q[:, 2], -eye[2] - 0.055, -eye[2] - 0.028) * smooth(-el, -45, -25) \
                * smooth(q[:, 1], eye[1] - 0.115, eye[1] - 0.085)
            want = np.maximum(want, 0.55 * np.maximum(sc.ear, smooth(-q[:, 2], -eye[2] - 0.095, -eye[2] - 0.055) * smooth(-el, -45, -25)))
        m["uv"] = repack(m, w, h, strip, want)
        ear = sc.ear if part == "head" else np.zeros(len(m["pos"]))
        ao = shut_in(m, balls if part == "head" else [])
        vals = np.concatenate([m["src"], m["pos"], m["normal"], ao[:, None], ear[:, None]], 1)
        img, hit = raster(m["uv"], m["tris"], vals, w, h)
        img = bleed(img, hit)
        src, pos, ao = img[..., :2], img[..., 2:5], img[..., 8]
        zone = ndi.binary_dilation(hit, iterations=3)
        at = pos[zone]

        def spread(count, gap, weight=None):
            """Random points on this skin, about evenly `gap` apart when `count` is high enough."""
            t = m["tris"]
            a = np.linalg.norm(np.cross(m["pos"][t[:, 1]] - m["pos"][t[:, 0]], m["pos"][t[:, 2]] - m["pos"][t[:, 0]]), axis=1)
            if weight is not None:
                a = a * weight(m["pos"][t].mean(1))
            i = rng.choice(len(t), count, p=a / a.sum())
            q = np.einsum("ij,ijk->ik", rng.dirichlet([1, 1, 1], count), m["pos"][t[i]])
            if gap:
                near = cKDTree(q).query(q, 2)
                q = q[~((near[0][:, 1] < gap) & (near[1][:, 1] < np.arange(len(q))))]
            return q

        def field(v, rest=0.0):
            o = np.full((h, w), rest, np.float32)
            o[zone] = v
            return o

        def away(q, k=1, reach=0.004):
            d = cKDTree(q).query(at, k, distance_upper_bound=reach, workers=-1)[0]
            return np.where(np.isfinite(d), d, reach)

        source = sample(full, src)
        lum = source.mean(-1)
        broad = ndi.gaussian_filter(lum, 9)
        fine = ndi.gaussian_filter(lum, 1.5) - broad
        col = source * mul
        mottle = 0.6 * noise3(seed, pos, 0.009) + 0.4 * noise3(seed + 1, pos, 0.0035) + 0.25 * noise3(seed + 2, pos, 0.0012)
        col *= 1 + mottle[..., None] * np.array([0.012, 0.026, 0.028]) * (1 - 0.3 * deep)
        tone = noise3(seed + 3, pos, 0.022)[..., None]
        col *= 1 + tone * np.array([0.010, -0.012, -0.016])
        # Skin is a net of tiny cells with fine grooves between them, and pores where the grooves meet.
        cells = spread(200000 if part == "head" else 130000, 0)
        d = away(cells, 2, 0.003)
        groove = field(np.exp(-((d[:, 1] - d[:, 0]) / 0.00012) ** 2))
        if part == "head":
            near = lambda c, r: np.exp(-(((pos - c) / r) ** 2).sum(-1))
            nose, mouth = nose_and_mouth(s, head, eye)
            face = smooth(-pos[..., 2], -eye[2] - 0.07, -eye[2] - 0.02)
            wing = near(nose + [0, 0, 0.010], [0.020, 0.016, 0.020])
            cheek = sum(near(nose + [sg * 0.036, 0.006, 0.026], [0.024, 0.022, 0.030]) for sg in (-1, 1))
            brow_y = eye[1] + 0.045
            forehead = near([0, brow_y + 0.012, nose[2] + 0.02], [0.050, 0.022, 0.045])
            chin = near(mouth + [0, -0.028, 0], [0.020, 0.014, 0.03])
            ears = ndi.gaussian_filter(img[..., 9], 2)
            # Pores.
            pore_at = spread(60000, 0.0004)
            deepness = field(np.exp(-(away(pore_at) / 0.00020) ** 2))
            pore = deepness * (0.20 + 0.9 * wing + 0.75 * cheek + 0.35 * forehead + 0.4 * chin).clip(0, 1.2)
            # Lips: where the picture is redder than its surroundings, near the mouth.
            red = source[..., 0] / np.maximum(source[..., 1], 0.05)
            box = smooth(-np.abs(pos[..., 0]), -0.032, -0.026) * smooth(-np.abs(pos[..., 1] - mouth[1]), -0.017, -0.012) * (pos[..., 2] < mouth[2] + 0.03)
            skin_red = np.median(red[(box > 0) & (np.abs(pos[..., 1] - mouth[1]) > 0.013)])
            lip_red = np.percentile(red[(box > 0.9) & hit], 88)
            lips = ndi.gaussian_filter(smooth(red, skin_red + 0.25 * (lip_red - skin_red), skin_red + 0.75 * (lip_red - skin_red)) * box, 2)
            crease = np.abs(np.sin(pos[..., 0] / 0.00042 + 2.2 * noise3(seed + 5, pos, 0.004) + 14 * (pos[..., 1] - mouth[1]) / 0.01 * np.sign(pos[..., 0]) * 0.25))
            crease = (1 - crease) ** 2 * (0.6 + 0.4 * noise3(seed + 6, pos, 0.002)).clip(0, 1.4)
            # Lines across the forehead, more with age.
            old = np.clip((p["age"] - 28) / 40, 0.1, 1)
            wave = (pos[..., 1] - brow_y) / 0.0085 + 0.35 * noise3(seed + 7, pos * [0.4, 1, 1], 0.012) + 4.0 * (pos[..., 0] / 0.09) ** 2
            lines = np.exp(-(((wave % 1) - 0.5) / 0.09) ** 2) * near([0, brow_y + 0.018, nose[2] + 0.02], [0.040, 0.018, 0.05]) \
                * smooth(noise3(seed + 8, pos * [0.3, 1, 1], 0.010), -0.6, 0.6) * old
            height = -0.000075 * groove * (1 - lips) * (0.5 + 0.5 * face) - 0.00019 * pore * (1 - lips) \
                + 0.0010 * fine * (0.3 + 0.7 * face) - 0.00008 * crease * lips - 0.00022 * lines \
                + 0.000025 * noise3(seed + 9, pos, 0.0016)
            col *= 1 - (0.10 * pore + 0.030 * groove * (1 - lips) + 0.14 * crease * lips + 0.08 * lines)[..., None] * np.array([0.7, 1, 1.05])

            # Blood near the surface: nose, cheeks, ears, chin; a cooler, duller lower face; a paler forehead.
            blood = 0.40 * wing + 0.50 * cheek + 0.9 * ears + 0.3 * chin
            blood = blood * (1 + 0.35 * noise3(seed + 10, pos, 0.006) + 0.2 * noise3(seed + 11, pos, 0.002))
            col *= 1 + blood[..., None] * np.array([0.03, -0.075, -0.070]) * (1 - 0.55 * deep)
            col *= 1 + forehead[..., None] * np.array([0.02, 0.025, 0.0])
            tint = np.array([1.02, 0.80, 0.80]) if deep < 0.5 else np.array([1.02, 0.90, 0.92])
            col = col * (1 - lips[..., None] * (1 - tint) * 0.8)
            # Freckles, and a few moles.
            f_at = spread(2600, 0, lambda q: np.exp(-((q - nose - [0, 0.01, 0.02]) / [0.05, 0.035, 0.05]).__pow__(2).sum(1)) + 0.05)
            size = 0.0004 + 0.0007 * rng.random(len(f_at)) ** 3
            fd, fi = cKDTree(f_at).query(at, distance_upper_bound=0.004, workers=-1)
            spot = field(np.where(np.isfinite(fd), np.exp(-(fd / size[np.minimum(fi, len(size) - 1)]) ** 2), 0))
            col *= 1 - spot[..., None] * np.array([0.10, 0.17, 0.20]) * p.get("freckles", 0.5)
            if layers is not None:
                lid, line = np.zeros((h, w), np.float32), np.zeros((h, w), np.float32)
                layers.update(freckles=spot, lips=lips, blush=cheek.clip(0, 1), shadow=lid, liner=line, pos=pos, hit=hit, nose=nose, mouth=mouth, zone=zone)
            m_at = spread(14, 0)
            mole = field(np.exp(-(away(m_at) / 0.0008) ** 4))
            col *= 1 - mole[..., None] * np.array([0.38, 0.5, 0.55])
            height += 0.0002 * mole

            rough = 0.59 + 0.05 * noise3(seed + 12, pos, 0.006) + 0.08 * groove + 0.10 * pore
            shine = (0.8 * near(nose + [0, 0.004, 0.004], [0.013, 0.022, 0.018]) + forehead + 0.5 * chin).clip(0, 1)
            rough -= 0.10 * shine
            rough += 0.10 * smooth(pos[..., 2], eye[2] + 0.015, eye[2] + 0.05)
            rough = rough * (1 - lips) + (0.40 + 0.10 * crease) * lips

            # Lids: thin, a little darker and pinker, wet along the edge.
            for (c, r), (pts, _) in zip(eyes, lids):
                bag = near(c + [0, -r[1] * 0.98, -r[2] * 0.7], [0.016, 0.0065, 0.02])
                col *= 1 - bag[..., None] * np.array([0.07, 0.11, 0.07])
                over = near(c + [0, r[1] * 0.62, -r[2] * 0.9], [0.017, 0.0055, 0.02])
                col *= 1 - over[..., None] * np.array([0.04, 0.07, 0.06])
                d = field(away(np.concatenate([pts * (1 - k) + np.roll(pts, 1, 0) * k for k in (0, 0.33, 0.66)]), 1, 0.006), 0.006)
                rim = np.exp(-(d / 0.0011) ** 2)
                col = col * (1 - rim[..., None] * np.array([0.08, 0.20, 0.18]))
                rough = rough * (1 - rim) + 0.22 * rim
                # The dark root line of the upper lashes.
                liner = np.exp(-(d / 0.0009) ** 2) * smooth(pos[..., 1], c[1] - 0.001, c[1] + 0.003)
                col = col * (1 - 0.55 * liner[..., None]) + hair_rgb * 0.3 * 0.55 * liner[..., None]
                if layers is not None:
                    lid[:] = np.maximum(lid, near(c + [0, r[1] * 0.50, -r[2] * 0.8], [0.019, 0.0072, 0.02]) * smooth(pos[..., 1], c[1] - 0.001, c[1] + 0.003))
                    line[:] = np.maximum(line, np.exp(-(d / 0.0021) ** 2) * (0.35 + 0.65 * smooth(pos[..., 1], c[1] - 0.001, c[1] + 0.003)))

            def hairs(roots, way, size, wide, n=7):
                """Cover of short hairs painted from `roots`."""
                q = roots[:, None] + unit(way)[:, None] * (np.linspace(0, 1, n)[None] * size)[..., None]
                return field(np.exp(-(away(q.reshape(-1, 3), 1, 0.002) / wide) ** 2))

            if layers is not None:
                thickly = lambda q: beard_area(q, nose, mouth, eye)
                roots = spread(60000, 0.00025, lambda q: thickly(q) + 1e-4)
                down = np.array([0, -1, -0.15]) + rng.normal(0, 0.3, (len(roots), 3))
                layers["stubble"] = thickly(pos) * (1 - lips) * (0.28 + 0.72 * hairs(roots, down, rng.uniform(0.0003, 0.0008, (len(roots), 1)), 0.000095))
            elif p["stubble"]:
                beard = lambda q: beard_area(q, nose, mouth, eye)
                jaw = beard(pos) * (1 - lips)
                roots = spread(60000, 0.00025, lambda q: beard(q) + 1e-4)
                down = np.array([0, -1, -0.15]) + rng.normal(0, 0.3, (len(roots), 3))
                white = rng.random(len(roots)) < p["grey"]
                a1 = hairs(roots[~white], down[~white], rng.uniform(0.0003, 0.0007, ((~white).sum(), 1)), 0.000085)
                col *= 1 - jaw[..., None] * p["stubble"] * np.array([0.20, 0.16, 0.11]) * (1 - 0.5 * deep)
                a1 = (a1 * jaw * p["stubble"] * 0.8).clip(0, 0.85)[..., None]
                col = col * (1 - a1) + hair_rgb * 0.40 * a1
                if white.any():
                    a2 = hairs(roots[white], down[white], rng.uniform(0.0005, 0.0012, (white.sum(), 1)), 0.000085)
                    a2 = (a2 * jaw * p["stubble"] * 1.1).clip(0, 0.8)[..., None]
                    col = col * (1 - a2) + np.array([0.60, 0.58, 0.55]) * a2
                    height += 0.00008 * a2[..., 0]
                height += 0.00008 * a1[..., 0]
                rough += 0.05 * jaw
            # Soft roots under the brows.
            q = brow[0][brow[1] > 0.3]
            ba = ndi.gaussian_filter(field(np.exp(-(away(q, 1, 0.006) / 0.0011) ** 2)), 4)[..., None] * 0.42 * p.get("brow_paint", 1.0)
            if layers is not None:
                layers["brows"] = ba[..., 0]
                ba = ba * 0
            col = col * (1 - ba) + hair_rgb * 0.75 * ba
            # Under the hair: skin first shows between the roots, then not at all.
            def under(sc):
                on = 1 - smooth(ears, 0.2, 0.6)
                depth = sc.depth(pos)
                thick = smooth(depth + 0.0016 * noise3(seed + 13, pos, 0.004), -0.001, 0.010) * on
                root = ndi.gaussian_filter(field(np.exp(-(away(sc.paint(), 1, 0.002) / 0.00016) ** 2)), 0.6) * on
                return depth, root, (0.62 * thick + 0.55 * root * smooth(depth, -0.004, 0.002)).clip(0, 0.92)[..., None]
            if layers is not None:
                layers["under"] = {k: under(c)[2][..., 0] for k, c in layers.pop("crops", {}).items()} or layers.get("under")
            depth, root, a = under(sc)
            a = a * (layers is None)
            ground = np.array([0.30, 0.29, 0.28]) * (0.45 + 0.55 * p["grey"]) if p["grey"] > 0.5 else hair_rgb * 0.62
            if p["hair"] in ("ponytail", "bun"):       # these are dyed any colour, so the edge is shaded skin
                edge = (1 - smooth(depth, 0.006, 0.020))[..., None]
                ground = ground * (1 - edge) + col * np.array([0.60, 0.55, 0.52]) * edge
            col = col * (1 - a) + ground * (0.75 + 0.45 * root[..., None]) * a
            rough = rough * (1 - a[..., 0]) + 0.95 * a[..., 0]
            ao = ao * (1 - 0.6 * a[..., 0])
            height *= 1 - 0.7 * a[..., 0]
        else:
            # Longer creases across the hand's back and finger joints come from the source picture.
            height = -0.000090 * groove + 0.0016 * fine + 0.00003 * noise3(seed + 9, pos, 0.0016)
            col *= 1 - 0.05 * groove[..., None] * np.array([0.7, 1, 1])
            joints = [s.joints[f"{f}_0{k}_{sd}"] for f in ("index", "middle", "ring", "pinky") for k in (1, 2, 3) for sd in "lr"]
            red = np.zeros((h, w), np.float32)
            for c in joints:
                red += np.exp(-(((pos - c) / 0.011) ** 2).sum(-1))
            red = red.clip(0, 1)[..., None] * (1 + 0.4 * noise3(seed + 10, pos, 0.005))[..., None]
            col *= 1 + red * np.array([0.03, -0.07, -0.07]) * (1 - 0.6 * deep)
            rough = 0.54 + 0.05 * noise3(seed + 12, pos, 0.006) + 0.07 * groove
        # Deep folds go dark and warm, not grey.
        shut = (1 - img[..., 8]).clip(0, 1)[..., None]
        col *= 1 - smooth(shut, 0.25, 1.0) * np.array([0.52, 0.68, 0.68])
        keep = ndi.binary_dilation(hit, iterations=8)[..., None]
        mean = col[hit].mean(0)
        col = np.where(keep, col, mean)            # nothing but kept skin reaches the file
        out[part] = (col, np.where(keep, relief(height, pos, hit), [0.5, 0.5, 1]),
                     orm(np.where(keep[..., 0], np.clip(rough, 0.1, 1), 0.6), ao=np.where(keep[..., 0], 0.25 + 0.75 * ao, 1)))
    return out


def brow_points(brow, alpha):
    """Points over the brow cards with their opacity."""
    g = [(i / 12, j / 12) for i in range(13) for j in range(13 - i)]
    a, b = np.array(g).T
    l = np.stack([1 - a - b, a, b], 1)
    p = np.einsum("kc,tcd->tkd", l, brow["pos"][brow["tris"]]).reshape(-1, 3)
    u = np.einsum("kc,tcd->tkd", l, brow["uv"][brow["tris"]]).reshape(-1, 2)
    return p, sample(alpha[..., None], u)[..., 0]


def grow(name, s, head):
    """Everything hairy on a head. Returns (scalp, {level: hair mesh}, brow points with cover, brows).
    A ponytail is apart, under level + " tail", because a helmet has no room for it."""
    p = PEOPLE[name]
    eye = np.mean([eye_shape(s, sd)[0] for sd in "lr"], 0)
    # MakeHuman's own ear sliders know which vertices are ears.
    ear = np.zeros(len(s.verts))
    for sd in "lr":
        i, d = mh.load_target(f"ears/{sd}-ear-wing-incr")
        ear[i] = np.linalg.norm(d, axis=1)
    ear = smooth(ear[cKDTree(s.verts[:13380]).query(head["pos"])[1]] / ear.max(), 0.0, 0.08)
    sc = groom.Scalp(head, ear, eye, p["hair"], p.get("hairline", 0), seed=sum(map(ord, name)))
    rng = np.random.default_rng(12)
    groom.whole_skin(sc, head, rng)
    fitted = proxy(s, f"eyebrows_{p['brows']}", True)
    brow = brow_points(fitted, picture(f"eyebrows_{p['brows']}.png", "RGBA")[..., 3])
    brows = groom.brow_hairs(sc, *brow, s.names, rng, p.get("brow_hairs", 150), p.get("brow_thick", 1.0), p.get("brow_longer", 0.0))
    if p["hair"] == "short":
        hair = {"": groom.short_hair(sc, s.names), "_lod1": groom.join([
            groom.short_hair(sc, s.names, 420, 3, 2.1), groom.cap(sc, s.names, 0.002)])}
        far = [groom.cap(sc, s.names, 0.006)]
    elif p["hair"] == "curls":
        hair = {"": groom.curls(sc, s.names), "_lod1": groom.curls(sc, s.names, 3)}
        far = [groom.curls(sc, s.names, 1)]
    else:
        back, few = (groom.tail, dict(count=26, k=5, wide=2.0)) if p["hair"] == "ponytail" else (groom.bun, dict(count=34, k=5, wide=2.0))
        g = p["grey"]
        # Each level is the drawn-back hair, and last what it is tied into.
        levels = {"": [groom.tied_hair(sc, s.names, grey=g), back(sc, s.names)],
                  "_lod1": [groom.tied_hair(sc, s.names, 130, 5, 2.1, g), groom.cap(sc, s.names, 0.0015), back(sc, s.names, **few)],
                  "_lod2": [groom.cap(sc, s.names, 0.003), back(sc, s.names, count=4, k=3, wide=2.0)]}
        if p["hair"] != "ponytail":
            return sc, {lod: groom.join(m) for lod, m in levels.items()}, brow, brows
        hair = {lod: groom.join(m[:-1]) for lod, m in levels.items()}
        return sc, {**hair, **{lod + " tail": m[-1] for lod, m in levels.items()}}, brow, brows
    hair["_lod2"] = groom.join(far)
    return sc, hair, brow, brows


# ---------------------------------------------------------------- output

def decimate(m, target):
    """Collapse decimation in Blender, which carries uvs and weights along."""
    if len(m["tris"]) <= target:
        return m
    import bpy
    w = weld(m["pos"])
    first = np.zeros(w.max() + 1, int)
    first[w[::-1]] = np.arange(len(w))[::-1]
    t = w[m["tris"]]
    ok = (t[:, 0] != t[:, 1]) & (t[:, 1] != t[:, 2]) & (t[:, 0] != t[:, 2])
    t, tc = t[ok], m["tris"][ok]
    me = bpy.data.meshes.new("d")
    me.from_pydata(m["pos"][first].tolist(), [], t.tolist())
    uv = me.uv_layers.new(name="uv")
    order = np.array([l.vertex_index for l in me.loops]).reshape(-1, 3)
    assert (order == t).all()
    uv.data.foreach_set("uv", m["uv"][tc].astype(np.float32).ravel())
    ob = bpy.data.objects.new("d", me)
    bpy.context.scene.collection.objects.link(ob)
    wv = m["weights"][first]
    used = np.flatnonzero(wv.max(0) > 0.001)
    for j in used:
        g = ob.vertex_groups.new(name=str(j))
        for i in np.flatnonzero(wv[:, j] > 0.001):
            g.add([int(i)], float(wv[i, j]), "REPLACE")
    mod = ob.modifiers.new("d", "DECIMATE")
    mod.ratio = target / len(t)
    ev = ob.evaluated_get(bpy.context.evaluated_depsgraph_get())
    r = ev.to_mesh()
    r.calc_loop_triangles()
    pos = np.array([v.co for v in r.vertices])
    nw = np.zeros((len(pos), m["weights"].shape[1]))
    for v in r.vertices:
        for g in v.groups:
            nw[v.index, used[g.group]] = g.weight
    nw /= np.maximum(nw.sum(1, keepdims=True), 1e-9)
    lt = np.array([x.loops for x in r.loop_triangles])
    vt = np.array([x.vertices for x in r.loop_triangles])
    luv = np.array([x.uv for x in r.uv_layers[0].data])
    ev.to_mesh_clear()
    bpy.data.objects.remove(ob)
    bpy.data.meshes.remove(me)
    key = np.concatenate([vt.reshape(-1, 1), np.round(luv[lt].reshape(-1, 2) * 8192)], 1).astype(np.int64)
    _, f, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
    v = vt.reshape(-1)[f]
    # Take shading from the full mesh, so LODs light the same way.
    _, near = cKDTree(m["pos"]).query(pos)
    return dict(pos=pos[v], normal=m["normal"][near][v], uv=luv[lt].reshape(-1, 2)[f], weights=nw[v],
                tris=inv.reshape(-1, 3))


def ride_on(line, cloth, was, spare=0.0015, most=0.012):
    """Lifts a cord until it lies on the cloth `cloth` as high as it did on `was`: with fewer triangles the two part ways."""
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree

    def tree(ms):
        off = np.cumsum([0] + [len(m["pos"]) for m in ms[:-1]])
        return BVHTree.FromPolygons(np.concatenate([m["pos"] for m in ms]).tolist(),
                                    np.concatenate([m["tris"] + k for m, k in zip(ms, off)]).tolist())

    def over(t, p):
        at, n, _, _ = t.find_nearest(Vector(p))
        return (Vector(p) - at).dot(n), n

    old, new = tree(was), tree(cloth)
    w, t = weld(line["pos"]), line["tris"]
    _, first = np.unique(w, return_index=True)
    pos, t = line["pos"][first], w[t]
    high = np.array([over(old, p)[0] for p in pos]) + spare
    way = np.array([over(new, p)[1] for p in pos])
    up = np.zeros(len(pos))
    spots = np.array([[1, 0, 0], [0, 1, 0], [0, 0, 1], [.5, .5, 0], [0, .5, .5], [.5, 0, .5], [1 / 3] * 3])
    for _ in range(8):
        now = pos + way * up[:, None]
        need = np.zeros(len(pos))
        for tri in t:
            for share in spots:
                short = share @ high[tri] - over(new, share @ now[tri])[0]
                k = tri[share > 0]
                need[k] = np.maximum(need[k], short)
        if need.max() < 1e-4:
            break
        up = np.minimum(up + need, most)
    return {**line, "pos": line["pos"] + (way * up[:, None])[w]}


LODS = {"": dict(skin_hands=5400, tex=1),
        "_lod1": dict(skin_head=3400, skin_hands=900, main=950, side=360, boot=360, red=260, silver=380, seam=0,
                      eyes=300, lashes=0, wet=0, tex=0.5),
        "_lod2": dict(skin_head=620, skin_hands=280, main=460, side=170, boot=110, red=0, silver=0, seam=0,
                      eyes=48, brows=0, lashes=0, wet=0, tex=0.125)}


def build(name, cloth):
    p, s = PEOPLE[name], shaped(name)
    head, hands = kept_skin(s)
    wear = suit(s, merge([head, hands]))
    tuck(s, head)
    eyes = [eye_shape(s, sd) for sd in "lr"]
    lids = [groom.lid_line(head, *e) for e in eyes]
    balls = [eyeball(s, sd) for sd in "lr"]
    sc, hair, brow, brows = grow(name, s, head)
    maps = skin_maps(name, s, head, hands, sc, eyes, lids, balls, brow)
    lashes = groom.lashes(lids, eyes, s.names, np.random.default_rng(2))
    wet = groom.tears(lids, eyes, s.names)
    eye_img = eye_texture(p["eyes"], lids, eyes)
    if p["hair"] == "curls":
        hair_img, hair_high = groom.curl_picture(p["grey"])
        hair_rgb = np.ones(3)
    else:
        hair_img, hair_high = groom.atlas()
        hair_rgb = np.array(p["hair_rgb"]) / 255 / 0.62       # the picture's middle grey
    fine = groom.fine_picture()
    parts = dict(skin_head=head, skin_hands=hands, eyes=merge(balls), brows=brows, lashes=lashes, wet=wet, **wear)
    close, vary = shut(s, eyes, lids), faces(s, eyes)

    report = {}
    for lod, want in LODS.items():
        k = want["tex"]
        g = mh.Glb(s.joints)

        def mat(nm, maps3, factor=(1, 1, 1), rough=1.0, metal=0.0, normal=1.0, q=88, **more):
            d = dict(pbrMetallicRoughness=dict(baseColorFactor=[*factor, 1.0], metallicFactor=metal,
                                               roughnessFactor=rough), **more)
            if maps3:
                col, nor, om = (g.texture(jpg(a, max(int(a.shape[1] * k), 64), z), "image/jpeg")
                                for a, z in zip(maps3, (q, 85, 80)))
                d["pbrMetallicRoughness"].update(baseColorTexture=dict(index=col),
                                                 metallicRoughnessTexture=dict(index=om))
                d["normalTexture"] = dict(index=nor, scale=normal)
                if nm.startswith("skin"):
                    d["occlusionTexture"] = dict(index=om)
            return g.material(nm, **d)

        def card(nm, img, rough, cut, rgb, high=None, colours=128):
            size = max(int(img.shape[1] * k), 64)
            more = {}
            if high is not None and k > 0.3:
                bump = normal_map(ndi.gaussian_filter(high, 0.8), 2.6)
                more["normalTexture"] = dict(index=g.texture(jpg(bump, size, 84), "image/jpeg"))
            t = g.texture(png(img, size, colours), "image/png")
            return g.material(nm, alphaMode="MASK", alphaCutoff=cut, doubleSided=True, **more,
                              pbrMetallicRoughness=dict(baseColorTexture=dict(index=t), metallicFactor=0.0, roughnessFactor=rough,
                                                        baseColorFactor=[*(float(x) for x in np.asarray(rgb) ** 2.2), 1.0]))

        lodded = {n: m if n not in want else decimate(m, want[n]) for n, m in parts.items()
                  if want.get(n, 1)}
        if lod and "red" in lodded:
            for n in ("red", "silver"):
                lodded[n] = ride_on(lodded[n], [lodded[k] for k in ("main", "side")], [parts[k] for k in ("main", "side")])
        lodded["hair"] = hair[lod]
        if not lod:             # from further off nobody sees a blink
            for n, strand in (("skin_head", 0), ("lashes", 8), ("wet", 0)):
                close(lodded[n], strand)
        if lod != "_lod2":
            vary(lodded["skin_head"])
        prim = lambda n, material: {**lodded[n], "material": material}
        g.mesh("skin_head", [prim("skin_head", mat("skin_head", maps["head"], q=90))])
        g.mesh("skin_hands", [prim("skin_hands", mat("skin_hands", maps["hands"], q=90))])
        knit = mat("suit_knit", cloth, (0.075, 0.078, 0.086))
        kt = {x: g.j["materials"][knit][x] for x in ("normalTexture",)}
        kp = g.j["materials"][knit]["pbrMetallicRoughness"]

        def knit_as(nm, factor, rough=1.0):
            return g.material(nm, pbrMetallicRoughness={**kp, "baseColorFactor": [*factor, 1.0],
                                                        "roughnessFactor": rough}, **kt)

        prims = [prim("main", knit), prim("side", knit_as("suit_side", (0.030, 0.032, 0.037))),
                 prim("boot", knit_as("suit_boot", (0.022, 0.022, 0.024), 0.85))]
        if "red" in lodded:
            prims += [prim("red", g.material("line_red", pbrMetallicRoughness=dict(
                          baseColorFactor=[0.36, 0.022, 0.018, 1], metallicFactor=0.0, roughnessFactor=0.42))),
                      prim("silver", g.material("line_silver", pbrMetallicRoughness=dict(
                          baseColorFactor=[0.55, 0.56, 0.58, 1], metallicFactor=0.85, roughnessFactor=0.38)))]
        if "seam" in lodded:
            prims.append(prim("seam", g.material("suit_seam", pbrMetallicRoughness=dict(
                baseColorFactor=[0.016, 0.016, 0.018, 1], metallicFactor=0.0, roughnessFactor=0.7))))
        g.mesh("suit_skin", prims)
        et = g.texture(jpg(eye_img, max(int(REAL["eyes"] * k), 64), 92), "image/jpeg")
        g.mesh("eyes", [prim("eyes", g.material("eyes", pbrMetallicRoughness=dict(
            baseColorTexture=dict(index=et), metallicFactor=0.0, roughnessFactor=0.06)))])
        if "brows" in lodded:
            g.mesh("brows", [prim("brows", card("brows", fine, 0.7, 0.35, np.array(p.get("brow_rgb", p["hair_rgb"])) / 255 * 1.05))])
        if "lashes" in lodded:
            g.mesh("lashes", [prim("lashes", card("lashes", fine, 0.6, 0.35, np.array(p["hair_rgb"]) / 255 * 0.25)),
                              prim("wet", g.material("wet", alphaMode="BLEND", pbrMetallicRoughness=dict(
                                  baseColorFactor=[0.75, 0.55, 0.5, 1], metallicFactor=0.0, roughnessFactor=0.08)))])
        strands = card("hair", hair_img, 0.7, 0.5 if p["hair"] == "curls" else 0.4, hair_rgb, hair_high)
        g.mesh("hair", [prim("hair", strands)])
        if lod + " tail" in hair:
            lodded["hair_tail"] = hair[lod + " tail"]
            g.mesh("hair_tail", [prim("hair_tail", strands)])
        info = facts(name, s, wear)
        g.j["asset"]["extras"] = {"person": info}
        path = f"{OUT}/{name}{lod}.glb"
        g.save(path)
        mh.externalise(path)
        tris = {n: len(m["tris"]) for n, m in lodded.items()}
        report[lod or "full"] = sum(tris.values())
        print(name, lod or "full", sum(tris.values()), f"{os.path.getsize(path) / 1e6:.2f} MB", tris, flush=True)
    return {**info, "tris": report}


def facts(name, s, wear):
    """Numbers the game needs. Metres, character space (feet at y=0, facing -Z, left = -X)."""
    r = lambda v: [round(float(x), 4) for x in np.ravel(v)]
    e = {sd: eye_shape(s, sd) for sd in "lr"}
    eye = (e["l"][0] + e["r"][0]) / 2 - [0, 0, e["l"][1][2]]
    main = wear["main"]["pos"]
    j = s.joints
    chest = main[(np.abs(main[:, 1] - j["spine_03"][1] - 0.05) < 0.03) & (np.abs(main[:, 0]) < 0.12)]
    palm = {}
    for sd in "lr":
        k = [j[f"{f}_01_{sd}"] for f in ("index", "middle", "ring", "pinky")]
        across, along = k[0] - k[3], np.mean(k, 0) - j[f"hand_{sd}"]
        n = unit(np.cross(across, along)) * (1 if sd == "r" else -1)
        c = (j[f"hand_{sd}"] + np.mean(k, 0)) / 2
        v = s.verts[:13380]
        near = v[np.linalg.norm(v - c, axis=1) < 0.03]
        # The palm side is the one the thumb folds towards.
        if (j[f"thumb_03_{sd}"] - c) @ n < 0:
            n = -n
        palm[f"palm_offset_{sd}"] = r(c + n * ((near - c) @ n).max() - j[f"hand_{sd}"])
        palm[f"palm_normal_{sd}"] = r(n)
    return dict(name=name, age=PEOPLE[name]["age"], height=PEOPLE[name]["height"], eye=r(eye),
                eye_offset=r(eye - j["head"]), eye_l=r(e["l"][0]), eye_r=r(e["r"][0]), **palm, sole=0.0,
                # Seated on a flat seat, the hip joint is this far above it.
                seat_height=round(float(j["calf_l"][1] + 0.0), 4),
                hip_above_seat=round(float(j["thigh_l"][1] - main[np.abs(main[:, 1] - j["thigh_l"][1] + 0.05) < 0.03][:, 1].min()), 4),
                chest_depth=round(float(np.ptp(chest[:, 2])), 4), collar=r(j["neck_01"] + [0, 0.026, 0]))


def main():
    os.makedirs(OUT, exist_ok=True)
    names = sys.argv[1:] or list(PEOPLE)
    path = f"{OUT}/people.json"
    info = json.load(open(path)) if os.path.exists(path) else {}
    cloth = fabric()
    for n in names:
        info[n] = build(n, cloth)
    with open(path, "w") as f:
        json.dump({n: info[n] for n in PEOPLE if n in info}, f, indent=1)


if __name__ == "__main__":
    main()
