#!/usr/bin/env python3
"""Measures faults in finished models that a picture can miss. Needs numpy.

    python3 tools/inspect/measure.py client/assets/ships/tern/tern_out_lod0.glb [more .glb files] [--place corrin_hangar] [--json out.json]

For each file it lists:
  floating   a piece that touches nothing: how far it is from its nearest neighbour
  flicker    two surfaces in the same plane, facing the same way, that overlap (they flicker as you move)
  paper      a panel under 3 mm thick and over 25 cm wide, standing clear of everything
  open       a single sheet with nothing behind it: its back is not drawn, so you can see through it
  stretch    paint pulled more than 5 times longer one way than the other
Moving parts are measured where the file has them, which is shut and stowed, with the gear down.

With --place it stands every piece of that place where the game puts it, and lists pieces that touch nothing
and pieces pushed more than 3 cm into each other.
"""
import argparse, json, struct, sys
from collections import defaultdict
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
TOUCH = 0.006
TYPES = {5120: "i1", 5121: "u1", 5122: "<i2", 5123: "<u2", 5125: "<u4", 5126: "<f4"}
WIDTH = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}


def matrix(nd):
    """Where a node of a model file stands in its parent."""
    m = np.eye(4)
    if "matrix" in nd:
        m = np.array(nd["matrix"], float).reshape(4, 4).T
    else:
        x, y, z, w = nd.get("rotation", (0, 0, 0, 1))
        m[:3, :3] = np.array([[1-2*(y*y+z*z), 2*(x*y-z*w), 2*(x*z+y*w)], [2*(x*y+z*w), 1-2*(x*x+z*z), 2*(y*z-x*w)],
                              [2*(x*z-y*w), 2*(y*z+x*w), 1-2*(x*x+y*y)]]) * np.array(nd.get("scale", (1, 1, 1)))
        m[:3, 3] = nd.get("translation", (0, 0, 0))
    return m


def load(path):
    """Every triangle: corners (n,3,3), uv (n,3,2), part names, materials, double sided."""
    b = Path(path).read_bytes()
    n = struct.unpack("<I", b[12:16])[0]
    g, blob = json.loads(b[20:20 + n]), b[28 + n:]

    def read(i):
        a = g["accessors"][i]
        v = g["bufferViews"][a["bufferView"]]
        t, w = np.dtype(TYPES[a["componentType"]]), WIDTH[a["type"]]
        at, step = v.get("byteOffset", 0) + a.get("byteOffset", 0), v.get("byteStride", 0)
        if step and step != t.itemsize * w:
            raw = np.frombuffer(blob, "u1", step * (a["count"] - 1) + t.itemsize * w, at)
            idx = np.arange(a["count"])[:, None] * step + np.arange(t.itemsize * w)
            out = np.frombuffer(raw[idx].tobytes(), t).reshape(-1, w)
        else:
            out = np.frombuffer(blob, t, a["count"] * w, at).reshape(-1, w)
        if a.get("normalized"):
            out = out.astype("f8") / np.iinfo(t).max
        return out

    mats = g.get("materials", [{"name": "none"}])
    P, U, names, M = [], [], [], []

    def go(i, base):
        nd = g["nodes"][i]
        m = base @ matrix(nd)
        if "mesh" in nd:
            for q in g["meshes"][nd["mesh"]]["primitives"]:
                p = read(q["attributes"]["POSITION"]).astype("f8") @ m[:3, :3].T + m[:3, 3]
                k = read(q["indices"]).reshape(-1, 3).astype(int) if "indices" in q else np.arange(len(p)).reshape(-1, 3)
                P.append(p[k])
                uv = q["attributes"].get("TEXCOORD_0")
                U.append(read(uv).astype("f8")[k] if uv is not None else np.full((len(k), 3, 2), np.nan))
                names.extend([nd.get("name", str(i))] * len(k))
                M.extend([q.get("material", 0)] * len(k))
        for c in nd.get("children", ()):
            go(c, m)

    for r in g["scenes"][g.get("scene", 0)]["nodes"]:
        go(r, np.eye(4))
    P, U = np.concatenate(P), np.concatenate(U)
    names, M = np.array(names), np.array(M)
    area = np.linalg.norm(np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]), axis=1) / 2
    ok = area > 1e-10
    return P[ok], U[ok], names[ok], np.array([m.get("name", "") for m in mats])[M[ok]], np.array([m.get("doubleSided", False) for m in mats])[M[ok]], area[ok]


def pieces(P, names):
    """Splits triangles into pieces joined corner to corner, within one part."""
    part = np.unique(names, return_inverse=True)[1]
    key = np.concatenate([np.round(P.reshape(-1, 3) / 1e-4), np.repeat(part, 3)[:, None]], axis=1).astype(np.int64)
    mix = np.array([0x9E3779B97F4A7C15, 0xC2B2AE3D27D4EB4F, 0x165667B19E3779F9, 0x27D4EB2F165667C5], np.uint64)     # one number for each corner: far quicker to sort
    key = (key.astype(np.uint64) * mix).sum(1, dtype=np.uint64)
    v = np.unique(key ^ (key >> np.uint64(29)), return_inverse=True)[1].reshape(-1, 3)
    root = np.arange(v.max() + 1)

    def find(x):
        while True:
            y = root[x]
            if np.array_equal(y, x):
                return x
            root[x] = root[y]
            x = root[x]

    a, b = np.concatenate([v[:, 0], v[:, 1]]), np.concatenate([v[:, 1], v[:, 2]])
    while True:
        ra, rb = find(a), find(b)
        d = ra != rb
        if not d.any():
            break
        np.minimum.at(root, np.maximum(ra[d], rb[d]), np.minimum(ra[d], rb[d]))
    return np.unique(find(v[:, 0]), return_inverse=True)[1], v


def nearest(points, T, block=4_000_000):
    """For each point: distance to each triangle. Returns (points, triangles) distances and side (+ in front)."""
    a, ab, ac = T[:, 0], T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]
    n = np.cross(ab, ac)
    n /= np.linalg.norm(n, axis=1)[:, None]
    ap = points[:, None] - a[None]
    h = np.einsum("ptk,tk->pt", ap, n)
    d00, d01, d11 = (ab * ab).sum(1), (ab * ac).sum(1), (ac * ac).sum(1)
    d20, d21 = np.einsum("ptk,tk->pt", ap, ab), np.einsum("ptk,tk->pt", ap, ac)
    den = d00 * d11 - d01 * d01
    v, w = (d11 * d20 - d01 * d21) / den, (d00 * d21 - d01 * d20) / den
    inside = (v >= 0) & (w >= 0) & (v + w <= 1)
    out = np.where(inside, np.abs(h), np.inf)
    for i in range(3):
        s, e = T[:, i], T[:, (i + 1) % 3] - T[:, i]
        q = points[:, None] - s[None]
        t = np.clip(np.einsum("ptk,tk->pt", q, e) / (e * e).sum(1), 0, 1)
        out = np.minimum(out, np.linalg.norm(q - t[..., None] * e[None], axis=2))
    return out, h


def spread(T, area, most):
    """Points on a surface: corners, middles of edges, middles of faces, and more on big faces."""
    pts = [T.reshape(-1, 3), (T[:, 0] + T[:, 1]) / 2, (T[:, 1] + T[:, 2]) / 2, T.mean(1)]
    pts = np.unique(np.round(np.concatenate(pts), 4), axis=0)
    if len(pts) > most:
        pts = pts[np.linspace(0, len(pts) - 1, most).astype(int)]
    return pts


def touching(P, piece, area, reach=0.35):
    """Joins pieces that touch. Returns group of each piece, and gap from each to its nearest other piece."""
    k = piece.max() + 1
    order = np.argsort(piece, kind="stable")
    at = np.searchsorted(piece[order], np.arange(k + 1))
    lo = np.full((k, 3), np.inf); hi = -lo
    np.minimum.at(lo, piece, P.min(1)); np.maximum.at(hi, piece, P.max(1))
    group = np.arange(k)

    def top(x):
        while group[x] != x:
            group[x] = group[group[x]]
            x = group[x]
        return x

    tlo, thi = P.min(1), P.max(1)
    gap = np.full(k, np.inf)
    for i in np.argsort(np.linalg.norm(hi - lo, axis=1)):
        mine = P[order[at[i]:at[i + 1]]]
        near = np.nonzero(((lo <= hi[i] + TOUCH) & (hi >= lo[i] - TOUCH)).all(1))[0]
        near = near[near != i]
        done = False
        for grow in (TOUCH, reach):
            near = np.nonzero(((lo <= hi[i] + grow) & (hi >= lo[i] - grow)).all(1))[0]
            near = near[near != i]
            if grow == reach and done:
                break
            for j in near:
                if done and top(i) == top(j):
                    continue
                t = order[at[j]:at[j + 1]]
                t = t[((tlo[t] <= hi[i] + grow) & (thi[t] >= lo[i] - grow)).all(1)]
                if not len(t):
                    continue
                other = P[t]
                best = np.inf
                # my corners against its faces, then its corners against mine
                a = spread(mine, None, 160)
                for s in range(0, len(other), 20000):
                    best = min(best, nearest(a, other[s:s + 20000])[0].min())
                if best > TOUCH:
                    b = spread(other, None, 4000)
                    b = b[((b >= lo[i] - grow) & (b <= hi[i] + grow)).all(1)][:600]
                    if len(b):
                        best = min(best, nearest(b, mine[:6000])[0].min())
                if best > TOUCH and crosses(mine, other):
                    best = 0.0
                gap[i] = min(gap[i], best)
                if best <= TOUCH:
                    done = True
                    a_, b_ = top(i), top(j)
                    group[max(a_, b_)] = min(a_, b_)
    return np.array([top(i) for i in range(k)]), gap, lo, hi


def crosses(A, B):
    """True if an edge of one goes through a face of the other."""
    for S, T in ((A, B), (B, A)):
        S, T = S[:1500], T[:3000]
        for i in range(3):
            o, d = S[:, i], S[:, (i + 1) % 3] - S[:, i]
            e1, e2 = T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]
            h = np.cross(d[:, None], e2[None])
            a = np.einsum("stk,tk->st", h, e1)
            with np.errstate(divide="ignore", invalid="ignore"):
                s = o[:, None] - T[None, :, 0]
                u = np.einsum("stk,stk->st", s, h) / a
                q = np.cross(s, e1[None])
                v = np.einsum("sk,stk->st", d, q) / a
                t = np.einsum("tk,stk->st", e2, q) / a
                if ((np.abs(a) > 1e-14) & (u >= 0) & (v >= 0) & (u + v <= 1) & (t >= 0) & (t <= 1)).any():
                    return True
    return False


def flicker(P, names, mats, piece, area, apart=1.0):
    """Overlapping triangles in one plane, facing one way, from different pieces. Pairs further apart than `apart` metres are left out."""
    n = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0])
    n /= np.linalg.norm(n, axis=1)[:, None]
    d = (P[:, 0] * n).sum(1)
    found = defaultdict(float)
    where = {}
    keep = np.nonzero(area > 4e-6)[0]
    bins = defaultdict(set)
    for shift in (0.0, 0.5):
        key = np.concatenate([np.round(n[keep] * 200 + shift), np.round(d[keep, None] / 0.0006 + shift)], axis=1).astype(np.int64)
        u, inv, count = np.unique(key, axis=0, return_inverse=True, return_counts=True)
        inv = inv.reshape(-1)
        order = np.argsort(inv, kind="stable")
        ends = np.cumsum(count)
        for c in np.nonzero(count > 1)[0]:
            ids = keep[order[ends[c] - count[c]:ends[c]]]
            if len(np.unique(piece[ids])) < 2 or len(ids) > 6000:
                continue
            axis = np.argmax(np.abs(n[ids[0]]))
            flat = np.delete(P[ids], axis, axis=2)
            lo, hi = flat.min(1), flat.max(1)
            for i in range(len(ids)):
                o = np.nonzero((lo[i + 1:] < hi[i] - 1e-4).all(1) & (hi[i + 1:] > lo[i] + 1e-4).all(1) & (piece[ids[i + 1:]] != piece[ids[i]]))[0] + i + 1
                for j in o:
                    a, b = (i, j) if area[ids[i]] <= area[ids[j]] else (j, i)
                    if (min(ids[a], ids[b]), max(ids[a], ids[b])) in bins:
                        continue
                    if abs((P[ids[a]].mean(0) - P[ids[b], 0]) @ n[ids[b]]) > apart:
                        continue
                    w = np.array([[1/3, 1/3, 1/3], [.6, .2, .2], [.2, .6, .2], [.2, .2, .6], [.1, .45, .45], [.45, .1, .45], [.45, .45, .1]])
                    q, t = w @ flat[a], flat[b]
                    e = t[1:] - t[0]
                    det = e[0, 0] * e[1, 1] - e[0, 1] * e[1, 0]
                    if abs(det) < 1e-12:
                        continue
                    r = q - t[0]
                    x = (r[:, 0] * e[1, 1] - r[:, 1] * e[1, 0]) / det
                    y = (e[0, 0] * r[:, 1] - e[0, 1] * r[:, 0]) / det
                    share = ((x > 0.01) & (y > 0.01) & (x + y < 0.99)).mean()
                    if share > 0:
                        bins[(min(ids[a], ids[b]), max(ids[a], ids[b]))] = {1}
                        k = tuple(sorted([(names[ids[a]], mats[ids[a]]), (names[ids[b]], mats[ids[b]])]))
                        found[k] += share * area[ids[a]]
                        if share * area[ids[a]] > where.get(k, (0,))[0]:
                            where[k] = (share * area[ids[a]], P[ids[a]].mean(0))
    return [(k, s, where[k][1]) for k, s in found.items()]


def stretch(P, U, area):
    e1, e2 = P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]
    x = np.linalg.norm(e1, axis=1)
    ex = e1 / x[:, None]
    y1 = (e2 * ex).sum(1)
    y2 = np.linalg.norm(e2 - y1[:, None] * ex, axis=1)
    u1, u2 = U[:, 1] - U[:, 0], U[:, 2] - U[:, 0]
    c0 = u1 / x[:, None]
    c1 = (u2 - y1[:, None] * c0) / y2[:, None]
    J = np.stack([c0, c1], 2)
    J = np.nan_to_num(J)
    s = np.linalg.svd(J, compute_uv=False)
    return s[:, 0] / np.maximum(s[:, 1], s[:, 0] * 1e-4 + 1e-12), s


def spot(p):
    return [round(float(x), 2) for x in p]


def measure(path, painted=("paint", "lining"), floats=True):
    P, U, names, mats, two, area = load(path)
    piece, v = pieces(P, names)
    k = piece.max() + 1
    first = np.unique(piece, return_index=True)[1]
    size = np.bincount(piece, area)
    out = []
    if floats:
        group, gap, lo, hi = touching(P, piece, area)
        whole = np.bincount(group, size, minlength=k)
        # each part may hang on another part that moves with it, so look at groups over the whole file
        big = whole.argmax()
        for g in np.unique(group):
            if g == big:
                continue
            of = np.nonzero(group == g)[0]
            l, h = lo[of].min(0), hi[of].max(0)
            if whole[g] < 1e-4:
                continue
            out.append(dict(kind="floating", part=names[first[of[0]]], material=mats[first[of[0]]], at=spot((l + h) / 2), size=spot(h - l), gap=round(float(min(gap[of].min(), 9)), 3), area=round(float(whole[g]), 3)))
    for (a, b), s, at in flicker(P, names, mats, piece, area):
        if s > 0.0004:
            out.append(dict(kind="flicker", part=a[0], material=a[1], other=f"{b[0]}/{b[1]}", at=spot(at), area=round(float(s), 4)))
    # open sheets and paper
    e = np.sort(np.concatenate([v[:, [0, 1]], v[:, [1, 2]], v[:, [2, 0]]]), axis=1)
    who = np.tile(piece, 3)
    u, inv, count = np.unique(e, axis=0, return_inverse=True, return_counts=True)
    edge = np.bincount(who, (count[inv.reshape(-1)] == 1).astype(float), minlength=k)
    n = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]) / 2
    for i in np.nonzero(size > 0.03)[0]:
        t = piece == i
        pts = P[t].reshape(-1, 3)
        c = pts.mean(0)
        axes = np.linalg.svd(pts[:: max(1, len(pts) // 3000)] - c, full_matrices=False)[2]
        w = np.ptp((pts - c) @ axes.T, axis=0)
        row = dict(part=names[first[i]], material=mats[first[i]], at=spot((pts.min(0) + pts.max(0)) / 2), size=spot(np.sort(w)[::-1]), area=round(float(size[i]), 3))
        if edge[i] and not two[t].all():
            out.append(dict(kind="open", edges=int(edge[i]), **row))
        elif w.min() < 0.003 and np.sort(w)[1] > 0.25:
            out.append(dict(kind="paper", **row))
    ratio, s = stretch(P, U, area)
    bad = (ratio > 5) & np.isin(mats, painted) & (area > 1e-5)
    for name in np.unique(names[bad]):
        t = bad & (names == name)
        i = np.nonzero(t)[0][area[t].argmax()]
        if area[t].sum() > 0.01:
            out.append(dict(kind="stretch", part=name, material=mats[i], area=round(float(area[t].sum()), 3), share=round(float(area[t].sum() / area[names == name].sum()), 3), worst=round(float(min(ratio[t].max(), 999)), 1), at=spot(P[i].mean(0))))
    return out


def place(name):
    """Pieces of a place that touch nothing, and small ones pushed into each other. A big town is measured near where people go."""
    import checks
    import space
    s = space.place(name)
    names, whose = np.unique(s.names.astype(str), return_inverse=True)         # one name for each piece put in the place
    k = len(names)
    order = np.argsort(whose, kind="stable")
    at = np.searchsorted(whose[order], np.arange(k + 1))
    lo, hi = np.minimum.reduceat(s.lo[order], at[:-1]), np.maximum.reduceat(s.hi[order], at[:-1])
    size = np.bincount(whose, s.skin)
    a, b, _, _ = checks.contacts(s, quick=True)
    a, b = whose[a], whose[b]
    pairs = np.unique(np.sort(np.c_[a, b][a != b], axis=1), axis=0).reshape(-1, 2)
    group = checks.groups(k, pairs[:, 0], pairs[:, 1])
    whole = np.bincount(group, size, minlength=k)
    out = []
    for g in np.unique(group):
        if g == whole.argmax():
            continue
        of = np.flatnonzero(group == g)
        own = np.isin(whose, of)
        pts = np.concatenate([s.points(i)[:60] for i in np.flatnonzero(own)[:40]])
        gap = min(s.cast(pts, d, 3.0, skip=own)[1].min() for d in np.vstack([np.eye(3), -np.eye(3)]))
        out.append(dict(kind="floating", part=", ".join(sorted({names[i] for i in of}))[:80], at=spot((lo[of].min(0) + hi[of].max(0)) / 2), size=spot(hi[of].max(0) - lo[of].min(0)), gap=round(float(gap), 3)))
    # a corner of one is inside the other if the first thing it meets each way is the other's back
    small = ((hi - lo).max(1) < 3) & ~np.char.startswith(names, "own:")
    for i, j in pairs[small[pairs].all(1)]:
        if not ((hi[i] > lo[j] + .03) & (hi[j] > lo[i] + .03)).all():
            continue
        deep = 0.0
        for x, y in ((i, j), (j, i)):
            p = np.concatenate([np.r_[s.points(q), s.T[s.mine(q)].mean(1)] for q in order[at[x]:at[x + 1]]])
            p = p[((p > lo[y] + .01) & (p < hi[y] - .01)).all(1)]
            if not len(p):
                continue
            p = p[np.linspace(0, len(p) - 1, min(len(p), 300)).astype(int)]
            d6 = np.repeat(np.array([(1, 0, 0), (0, 1, 0), (0, 0, 1), (-1, 0, 0), (0, 0, -1)], float), len(p), 0)      # not down: both may stand on the floor
            h, t = s.cast(np.tile(p, (5, 1)), d6, 3.0, skip=whose == x)
            q = np.maximum(h, 0)
            back = (h >= 0) & (whose[s.piece[q]] == y) & ((s.n[q] * d6).sum(1) > 0)
            inside = back.reshape(5, -1).all(0)
            if inside.any():
                deep = max(deep, float(t.reshape(5, -1).min(0)[inside].max()))
        if deep > .03:
            out.append(dict(kind="overlap", part=names[i], other=names[j], at=spot((np.maximum(lo[i], lo[j]) + np.minimum(hi[i], hi[j])) / 2), deep=round(deep, 3)))
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("files", nargs="*")
    p.add_argument("--place", action="append", default=[])
    p.add_argument("--painted", default="paint,lining")
    p.add_argument("--json")
    p.add_argument("--most", type=int, default=25)
    a = p.parse_args()
    found = {f: measure(f, a.painted.split(",")) for f in a.files}
    found.update({f"place {n}": place(n) for n in a.place})
    for f, rows in found.items():
        print(f"\n{f}")
        for kind in ("floating", "flicker", "paper", "open", "stretch", "overlap"):
            some = sorted((r for r in rows if r["kind"] == kind), key=lambda r: -(r.get("area") or r.get("deep") or r.get("gap") or 0))
            if some:
                print(f"  {kind}: {len(some)}")
            for r in some[:a.most]:
                print("    " + "  ".join(f"{x}={y}" for x, y in r.items() if x != "kind"))
    if a.json:
        Path(a.json).write_text(json.dumps(found, indent=1))


if __name__ == "__main__":
    main()
