"""Builds the people: client/assets/character/body_*.glb, their LODs and people.json.

    TL_CHAR_SRC=/tmp/src python art/character/body.py [name ...]

The models hold head and neck skin, hands, hair, eyes and a skin suit. The bare body is never written
out, and skin textures are baked only where the kept head and hand faces are. Who people are is in
people.py; `shaped(name)` is re-exported here for other scripts.
"""
import gzip
import io
import json
import os
import sys

import numpy as np
from PIL import Image, ImageFilter
from scipy import ndimage as ndi
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mh
from people import PEOPLE, Body, base, shaped  # noqa: F401  (Body, shaped are for importers)

OUT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../client/assets/character"))
TEX = f"{mh.ARA}/textures"
SUIT = 0.0025      # how far the skin suit stands off the skin
REAL = {"head": 2048, "hands": 1024, "hair": 1024, "eyes": 512, "fabric": 512}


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


def repack(m, w, h, strip):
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
        out[lab == i] = ((m["uv"][lab == i] - a) / (b - a) * [cw - 2 * g, main - 2 * g] + [j * cw + g, g]) / [w, h]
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


def eye_shape(s, side):
    """Centre and radii of the eyeball MakeHuman fits behind the lids."""
    _, a = pack("eyes_high-poly")
    ref, w = a["refs"].reshape(-1, 3).astype(int), a["weights"].reshape(-1, 3)
    p = (s.verts[ref] * w[..., None]).sum(1)
    p = p[(p[:, 0] < 0) == (side == "l")]
    return (p.min(0) + p.max(0)) / 2, (p.max(0) - p.min(0)) / 2


IRIS = 0.0060


def eyeball(s, side):
    c, r = eye_shape(s, side)
    segs, rings = 24, [0, 9, 17, 22, 27, 36, 48, 64, 82, 100]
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


def eye_texture(colour):
    n = REAL["eyes"]
    src = picture(f"eyes_{colour}.png")
    y, x = (np.mgrid[0:n, 0:n] + 0.5) / n * 2 - 1
    # In the source the left eye is centred at (0.2895, 0.710) with an iris radius of 0.115.
    k = 0.115 * 0.0157 / IRIS
    img = sample(src, np.stack([0.2895 + x * k, 0.710 + y * k], -1))
    r = np.hypot(x, y) * 0.0157 / IRIS
    white = r > 1.04
    sclera = smooth(r, 0.98, 1.08)[..., None]
    grey = img.mean(-1, keepdims=True)
    img = np.where(white[..., None], img * 0.55 + grey * 0.45, img)
    img = (img * 0.45 + grey * np.array([0.60, 0.55, 0.47])) * (1 - sclera) * 1.1 + img * sclera * np.array([0.86, 0.82, 0.78])
    img *= 1 - 0.35 * np.exp(-((r - 1.0) / 0.07) ** 2)[..., None]
    img *= 1 - 0.40 * smooth(-y * 0.0157, 0.0018, 0.0062)[..., None]          # shade under the upper lid
    img *= 1 - 0.22 * smooth(np.abs(x) * 0.0157, 0.008, 0.014)[..., None]
    pink = smooth(np.abs(x) * 0.0157, 0.0075, 0.0135)[..., None] * sclera
    img *= 1 - pink * np.array([0.0, 0.10, 0.10])
    return img


def skin_maps(name, s, head, hands, brow):
    """Bake colour, normal and roughness for the kept skin only."""
    p = PEOPLE[name]
    rng = np.random.default_rng(sum(map(ord, name)))
    # `aged` mixes in the matching old skin.
    skins = [(p["skin"], 1 - p.get("aged", 0)), ("old_" + p["skin"].split("_", 1)[1], p.get("aged", 0))]
    full, bare = (sum(picture(f"skin_{k}{x}.jpg") * w for k, w in skins if w) for x in ("", "_bare"))
    mul = np.array(p["skin_mul"], np.float32)
    out = {}
    for part, m, w, h, strip in (("head", head, REAL["head"], REAL["head"], 190),
                                 ("hands", hands, REAL["hands"], REAL["hands"], 0)):
        m["uv"] = repack(m, w, h, strip)
        vals = np.concatenate([m["src"], m["pos"], m["normal"]], 1)
        img, hit = raster(m["uv"], m["tris"], vals, w, h)
        img = bleed(img, hit)
        src, pos = img[..., :2], img[..., 2:5]
        nrm = img[..., 5:8]
        col = sample(full, src)
        lum = col.mean(-1)
        fine = lum - ndi.gaussian_filter(lum, 7)
        pores = np.minimum(noise(rng, h, w, 1.3), 0.4) + 0.5 * noise(rng, h, w, 2.6)
        height = fine * 14 + 0.10 * pores
        col = col * mul
        col *= 1 + (0.014 * pores + 0.018 * noise(rng, h, w, 28))[..., None]
        blotch = noise(rng, h, w, 22)[..., None]
        col *= 1 + blotch * np.array([0.012, -0.012, -0.012])
        rough = 0.62 + 0.03 * noise(rng, h, w, 9) - 0.035 * pores
        if part == "head":
            gap = np.abs(sample(full, src) - sample(bare, src)).sum(-1)
            scalp = np.clip(gap / np.percentile(gap[hit], 85) * 1.6, 0, 1)
            e = [eye_shape(s, sd) for sd in "lr"]
            eye_y, eye_z = e[0][0][1], e[0][0][2]
            scalp *= smooth(pos[..., 1] - 0.55 * pos[..., 2], eye_y + 0.015 - 0.55 * eye_z, eye_y + 0.05 - 0.55 * eye_z) \
                + smooth(pos[..., 2], eye_z + 0.075, eye_z + 0.10) \
                + smooth(pos[..., 2], eye_z + 0.045, eye_z + 0.07) * smooth(pos[..., 1], eye_y - 0.01, eye_y + 0.015)
            scalp = ndi.gaussian_filter(np.clip(scalp, 0, 1), 3)
            out["scalp"], out["pos"] = scalp, pos
            tint = np.array(p["hair_rgb"]) / 255
            stub = lum[..., None] / 0.5 * tint
            col = col * (1 - 0.55 * scalp[..., None]) + stub * 0.55 * scalp[..., None]
            mouth = s.verts[list(range(14590, 14598))].mean(0)
            nose = head["pos"][np.argmin(head["pos"][:, 2] + 9 * (np.abs(head["pos"][:, 0]) > 0.01)
                                         + 9 * (head["pos"][:, 1] < mouth[1] + 0.012)
                                         + 9 * (head["pos"][:, 1] > eye_y))]
            near = lambda c, r: np.exp(-(((pos - c) / r) ** 2).sum(-1))
            # Blood near the surface: nose, cheeks, ears.
            red = 0.8 * near(nose + [0, 0, 0.004], 0.014)
            for sg in (-1, 1):
                red += 0.6 * near(nose + [sg * 0.042, 0.004, 0.03], [0.022, 0.018, 0.03])
            red = np.clip(red * (1 + 0.25 * noise(rng, h, w, 8)), 0, 1.2)
            dark = 1 - 0.55 * smooth(-lum.mean(), -0.45, -0.25)
            col *= 1 + red[..., None] * np.array([0.03, -0.06, -0.05]) * dark
            # Tired eyes.
            for c, r in e:
                bag = near(c + [0, -r[1] * 0.98, -r[2] * 0.7], [0.016, 0.0065, 0.02])
                col *= 1 - bag[..., None] * np.array([0.10, 0.15, 0.10])
                gap = np.abs(np.linalg.norm((pos - c) / r, axis=-1) - 1) * r.mean()
                front = pos[..., 2] < c[2] - 0.25 * r[2]
                rim = smooth(-gap, -0.0022, -0.0006) * front
                rough = rough * (1 - rim) + 0.16 * rim
                col *= 1 - rim[..., None] * np.array([0.02, 0.14, 0.12])
            # Sun spots and freckles.
            spots = smooth(noise(rng, h, w, 5) + 0.35 * noise(rng, h, w, 60), 2.7, 3.7)
            col *= 1 - 0.13 * spots[..., None] * np.array([0.7, 1.0, 1.15])
            if p["stubble"]:
                jaw = smooth(-pos[..., 1], -nose[1] - 0.004, -nose[1] + 0.022)
                jaw *= smooth(pos[..., 1], mouth[1] - 0.085, mouth[1] - 0.05)
                jaw *= smooth(-pos[..., 2], -eye_z - 0.085, -eye_z - 0.055)
                lip = np.exp(-((pos - mouth - [0, 0, 0]) / [0.024, 0.0095, 0.05]).__pow__(2).sum(-1) ** 2)
                jaw *= 1 - lip
                hairs = smooth(noise(rng, h, w, 0.75), 0.5, 1.6)
                grey = ndi.gaussian_filter(rng.random((h, w)), 1) < 0.41 + 0.18 * p["grey"]
                hc = np.where(grey[..., None], np.array([0.62, 0.60, 0.57]), tint * 0.75)
                a = (jaw * p["stubble"] * (0.26 + 0.34 * hairs))[..., None]
                col = col * (1 - a) + hc * a
                rough += 0.06 * jaw
                height += 0.10 * jaw * hairs
            # The skin under the brow cards, so brows have soft roots and survive in LODs.
            d, i = cKDTree(brow[0]).query(pos.reshape(-1, 3)[::1], distance_upper_bound=0.004, workers=-1)
            ba = np.where(np.isfinite(d), np.r_[brow[1], 0][np.minimum(i, len(brow[1]))], 0).reshape(h, w)
            ba = ndi.gaussian_filter(ba, 5)[..., None] * 0.55
            col = col * (1 - ba) + tint * 0.8 * ba
            shine = near(nose, 0.016) + 0.7 * near([0, eye_y + 0.045, nose[2] + 0.02], [0.03, 0.02, 0.03])
            rough -= 0.09 * np.clip(shine, 0, 1)
            lips = np.exp(-((((pos - mouth) / [0.022, 0.0085, 0.05]) ** 2).sum(-1)) ** 2)
            rough -= 0.12 * lips
            rough = rough * (1 - scalp) + 0.75 * scalp
            height *= 1 - 0.6 * scalp
        else:
            palm = np.zeros((h, w))
            rough += 0.05
            col *= 1 + 0.03 * noise(rng, h, w, 40)[..., None] * np.array([1, -0.6, -0.6])
        keep = ndi.binary_dilation(hit, iterations=8)[..., None]
        mean = col[hit].mean(0)
        col = np.where(keep, col, mean)            # nothing but kept skin reaches the file
        out[part] = (col, np.where(keep, normal_map(height, 0.55), [0.5, 0.5, 1]),
                     orm(np.where(keep[..., 0], np.clip(rough, 0.1, 0.95), 0.6)))
    return out


def brow_points(brow, alpha):
    """Points over the brow cards with their opacity."""
    g = [(i / 12, j / 12) for i in range(13) for j in range(13 - i)]
    a, b = np.array(g).T
    l = np.stack([1 - a - b, a, b], 1)
    p = np.einsum("kc,tcd->tkd", l, brow["pos"][brow["tris"]]).reshape(-1, 3)
    u = np.einsum("kc,tcd->tkd", l, brow["uv"][brow["tris"]]).reshape(-1, 2)
    return p, sample(alpha[..., None], u)[..., 0]


def hair_picture(name, m, rgb, grey, size, fallback=None):
    """Recolour a hair texture, keep only what the mesh uses."""
    img = picture(f"{name}.png", "RGBA")
    if img.shape[0] > size:
        img = np.asarray(Image.open(f"{TEX}/{name}.png").convert("RGBA").resize((size, size), Image.BOX), np.float32) / 255
    a = img[..., 3]
    lum = img[..., :3].mean(-1)
    solid = a > 0.4
    mid, sd = np.median(lum[solid]), lum[solid].std()
    # Paint strands, not painted-in shine: squash the broad tone, keep the fine one.
    broad = ndi.gaussian_filter(np.where(solid, lum, mid), 14 * size / 1024)
    t = 1 + np.clip((lum - broad) / (sd + 0.02) * 0.48 + (broad - mid) / (sd + 0.02) * 0.10, -0.75, 0.9)
    rng = np.random.default_rng(3)
    col = t[..., None] * np.array(rgb) / 255
    if grey:
        g = smooth(t - 1 + noise(rng, *lum.shape, 40) * 0.3, 0.55 - 0.9 * grey, 1.15 - 0.9 * grey)
        col = col * (1 - g[..., None] * 0.7) + 0.55 * t[..., None] * g[..., None] * 0.7
    _, hit = raster(m["uv"] % 1.0001, m["tris"], np.zeros((len(m["uv"]), 1)), *a.shape[::-1])
    a = np.where(ndi.binary_dilation(hit, iterations=3), a, 0)
    col = bleed(col, a > 0.35)
    return np.concatenate([col, np.clip(a * 1.25, 0, 1)[..., None]], -1)


def cropped_hair(s, head, maps, p):
    """Short tight hair: thin shells over the scalp, each keeping fewer curls than the one below."""
    scalp = maps["scalp"]
    m = {k: head[k] for k in ("pos", "normal", "weights", "uv", "tris")}
    f = sample(scalp[..., None], m["uv"])[..., 0]
    m = compact({**m, "tris": m["tris"][(f[m["tris"]].max(1) > 0.15) & (m["uv"][m["tris"]][..., 1].max(1) < 0.905)]})
    n = 1024
    atlas = np.zeros((2 * n, 2 * n, 4), np.float32)
    rng = np.random.default_rng(11)
    curl = noise(rng, n, n, 1.5) + 0.7 * noise(rng, n, n, 3.2)
    sc = np.asarray(Image.fromarray(scalp).resize((n, n), Image.BOX))
    temple = smooth(-np.asarray(Image.fromarray(maps["pos"][..., 1]).resize((n, n))), -s.joints["head"][1] - 0.10,
                    -s.joints["head"][1] - 0.02)
    g = smooth(noise(rng, n, n, 1.1) + 1.5 * temple, 1.3 - 1.8 * p["grey"], 2.4 - 1.8 * p["grey"])[..., None]
    dark = np.array([0.075, 0.066, 0.06])
    parts = []
    for i in range(4):
        x, y = i % 2, i // 2
        up = 0.0008 + 0.0013 * i
        t = m.copy()
        t["pos"] = m["pos"] + m["normal"] * up
        t["uv"] = (m["uv"] + [x, y]) / 2
        parts.append(t)
        a = smooth(curl - (-0.9 + 0.75 * i) - 5.0 * (1 - smooth(sc, 0.25 + 0.06 * i, 0.95)), -0.25, 0.25)
        c = (dark * (0.75 + 0.22 * i) * (1 - g) + g * (0.24 + 0.06 * i)) * (1 + 0.08 * curl[..., None])
        atlas[y * n:(y + 1) * n, x * n:(x + 1) * n] = np.concatenate([c, a[..., None]], -1)
    return merge(parts), atlas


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


LODS = {"": dict(skin_hands=5400, hair=3400, tex=1),
        "_lod1": dict(skin_head=3400, skin_hands=900, main=950, side=360, boot=360, red=260, silver=380, seam=0,
                      eyes=300, brows=0, lashes=100, hair=1000, tex=0.5),
        "_lod2": dict(skin_head=620, skin_hands=280, main=460, side=170, boot=110, red=0, silver=0, seam=0,
                      eyes=48, brows=0, lashes=0, hair=300, tex=0.125)}


def build(name, cloth):
    p, s = PEOPLE[name], shaped(name)
    head, hands = kept_skin(s)
    wear = suit(s, merge([head, hands]))
    tint = np.array(p["hair_rgb"]) / 255
    brows, lashes = proxy(s, f"eyebrows_{p['brows']}", True), proxy(s, f"eyelashes_{p['lashes']}", True)
    brow_img = hair_picture(f"eyebrows_{p['brows']}", brows, np.array(p["hair_rgb"]) * 0.8, p["grey"] * 0.6, 512)
    # Lower lashes read as eyeliner at this size, so only the upper ones stay.
    low = lashes["pos"][lashes["tris"]].mean(1)
    lid = np.where(low[:, 0] < 0, eye_shape(s, "l")[0][1], eye_shape(s, "r")[0][1])
    lashes = compact({**lashes, "tris": lashes["tris"][low[:, 1] > lid]})
    lash_img = picture(f"eyelashes_{p['lashes']}.png", "RGBA").copy()
    lash_img[..., :3] = tint * 0.25
    lash_img[..., 3] = np.clip(lash_img[..., 3] * 1.1, 0, 1)
    maps = skin_maps(name, s, head, hands, brow_points(brows, brow_img[..., 3]))
    if p["hair"] == "cropped":
        hair, hair_img = cropped_hair(s, head, maps, p)
    else:
        hair = proxy(s, f"hair_{p['hair']}")
        hair_img = hair_picture(f"hair_{p['hair']}", hair, p["hair_rgb"], p["grey"], REAL["hair"])
    eyes = merge([eyeball(s, "l"), eyeball(s, "r")])
    eye_img = eye_texture(p["eyes"])
    parts = dict(skin_head=head, skin_hands=hands, eyes=eyes, brows=brows, lashes=lashes, hair=hair, **wear)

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
            return g.material(nm, **d)

        def card(nm, img, rough, cut, colours=64, relief=0):
            size = max(int(img.shape[1] * k), 64)
            more = {}
            if relief and k > 0.3:
                h = ndi.gaussian_filter(img[..., :3].mean(-1), 0.7)
                h = np.clip(h / np.median(h[img[..., 3] > 0.5]), 0.4, 1.8)
                more["normalTexture"] = dict(index=g.texture(jpg(normal_map(h, relief), size, 82), "image/jpeg"))
            t = g.texture(png(img, size, colours), "image/png")
            return g.material(nm, alphaMode="MASK", alphaCutoff=cut, doubleSided=True, **more,
                              pbrMetallicRoughness=dict(baseColorTexture=dict(index=t), metallicFactor=0.0,
                                                        roughnessFactor=rough))

        lodded = {n: m if n not in want else decimate(m, want[n]) for n, m in parts.items()
                  if want.get(n, 1)}
        prim = lambda n, material: {**lodded[n], "material": material}
        g.mesh("skin_head", [prim("skin_head", mat("skin_head", maps["head"], q=90))])
        g.mesh("skin_hands", [prim("skin_hands", mat("skin_hands", maps["hands"]))])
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
            g.mesh("brows", [prim("brows", card("brows", brow_img, 0.75, 0.55))])
        if "lashes" in lodded:
            g.mesh("lashes", [prim("lashes", card("lashes", lash_img, 0.7, 0.5, 16))])
        g.mesh("hair", [prim("hair", card("hair", hair_img, 0.72, 0.42 if k > 0.3 else 0.12, relief=0 if p["hair"] == "cropped" else 2.2))])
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
