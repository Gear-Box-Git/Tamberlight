#!/usr/bin/env python3
"""Two colours in one plane: a bolt sunk level with its frame, a stripe level with its door. They flicker as the player moves.

    python3 tools/inspect/level.py                         every model against level.json: exit 1 if one has more than it had
    python3 tools/inspect/level.py --show ships/tern/tern_in.glb [...]     where they are, largest first
    python3 tools/inspect/level.py --lift ships/tern/tern_in.glb           mend them in the file; the exporters of models do this themselves
    python3 tools/inspect/level.py --keep                  write down the counts as they are now, after mending some

checks.py looks for the same thing along the floors people walk, and leaves out what is smaller than a hand. This one looks at every model
by itself, down to the size of a small bolt, and tells colours of the shared palette apart. It counts what can be seen: nothing stands
right in front of it. In files of building pieces, and among the parts of a place, only surfaces of one part are compared: they are stored
on top of each other, and checks.py sees them where they stand. A name in level.json is a model with faults nobody has mended yet. Numbers there only ever go down.
"""
import argparse
import json
import multiprocessing
import re
import struct
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import measure  # noqa: E402

ASSETS = HERE.parents[1] / "client/assets"
KNOWN = HERE / "level.json"
LEAVE = ("character/", "animals/")      # skin and cloth over a body are judged in motion
SAME = .00015                           # metres. The depth the game draws with tells 0.2 mm apart at any distance that matters
HAIR, AWAY = .0006, .004                 # metres a surface is lifted: near by, and on what is only drawn from further off
LEAST = 3e-5                            # square metres: a bolt 6 mm across
AFAR = 1e-2                             # square metres, on what is only drawn from further off
FAR = re.compile(r"_lod[12]$|_far\d*$|_shade$")


def colours(U, mats):
    """Materials, with the colours of the palette as materials of their own."""
    cell = np.floor(np.nan_to_num(U.mean(1)) * 32).astype(int)
    return np.array([f"{m} {a},{b}" if m.startswith("palette") else m for m, (a, b) in zip(mats, cell)])


def near(lo, hi, c, most=400_000):
    """Pairs of boxes that overlap and differ in colour, a batch at a time. The boxes are swept along their longer side."""
    k = int(np.argmax(np.ptp(lo, axis=0)))
    order = np.argsort(lo[:, k], kind="stable")
    lo, hi, c = lo[order], hi[order], c[order]
    last = np.searchsorted(lo[:, k], hi[:, k] - 1e-4)
    many = np.maximum(last - np.arange(len(lo)) - 1, 0)
    start = 0
    while start < len(lo):
        end = max(start + 1, int(np.searchsorted(np.cumsum(many[start:]), most)) + start)
        m = many[start:end]
        i = np.repeat(np.arange(start, end), m)
        j = i + 1 + np.arange(len(i)) - np.repeat(np.cumsum(m) - m, m)
        o = 1 - k
        good = (c[i] != c[j]) & (lo[j, o] < hi[i, o] - 1e-4) & (hi[j, o] > lo[i, o] + 1e-4)
        yield order[i[good]], order[j[good]]
        start = end


def level(P, n, area, piece, colour):
    """Every pair of triangles in one plane that face one way, overlap, and differ in piece and colour: the two, the share, a point they share."""
    d = (P[:, 0] * n).sum(1)
    keep = np.flatnonzero(area > 1e-6)
    _, c = np.unique(colour, return_inverse=True)
    c = c.reshape(-1)
    got = [np.zeros((0, 2), int)]
    for shift in (0.0, 0.5):
        key = np.c_[np.round(n[keep] * 200 + shift), np.round(d[keep] / .0006 + shift)].astype(np.int64)
        _, inv, count = np.unique(key, axis=0, return_inverse=True, return_counts=True)
        order, ends = np.argsort(inv.reshape(-1), kind="stable"), np.cumsum(count)
        for g in np.flatnonzero(count > 1):
            ids = keep[order[ends[g] - count[g]:ends[g]]]
            if (c[ids] == c[ids[0]]).all():
                continue
            flat = np.delete(P[ids], np.argmax(np.abs(n[ids[0]])), axis=2)
            for i, j in near(flat.min(1), flat.max(1), c[ids]):
                i, j = ids[i], ids[j]
                good = piece[i] != piece[j]
                got.append(np.sort(np.c_[i[good], j[good]], axis=1))
    pairs = np.unique(np.concatenate(got), axis=0)
    small = area[pairs[:, 0]] <= area[pairs[:, 1]]
    a, b = np.where(small, pairs[:, 0], pairs[:, 1]), np.where(small, pairs[:, 1], pairs[:, 0])
    good = np.abs(((P[a].mean(1) - P[b, 0]) * n[b]).sum(1)) <= SAME
    a, b = a[good], b[good]
    w = np.array([[1/3, 1/3, 1/3], [.6, .2, .2], [.2, .6, .2], [.2, .2, .6], [.1, .45, .45], [.45, .1, .45], [.45, .45, .1]])
    q = np.einsum("wk,tkx->twx", w, P[a])                     # seven points of the smaller one, as shares of the larger one's corners
    e1, e2, r = P[b, 1] - P[b, 0], P[b, 2] - P[b, 0], q - P[b, None, 0]
    twice = np.maximum(2 * area[b], 1e-12)[:, None]
    x = np.einsum("twk,tk->tw", np.cross(r, e2[:, None]), n[b]) / twice
    y = np.einsum("twk,tk->tw", np.cross(e1[:, None], r), n[b]) / twice
    on = (x > 1e-5) & (y > 1e-5) & (x + y < 1 - 1e-5)
    good = on.any(1)
    a, b, on, q = a[good], b[good], on[good], q[good]
    return a, b, on.mean(1) * area[a], np.einsum("tw,twk->tk", on, q) / np.maximum(on.sum(1), 1)[:, None]


def seen(P, n, at, way, inside):
    """Whether somebody could look at each point: of nine ways out from it, one is open for 20 cm and ends at a face turned this way."""
    import embreex.rtcore_scene as rt
    from embreex.mesh_construction import TriangleMesh
    scene = rt.EmbreeScene()
    TriangleMesh(scene, P.astype("f4"))
    side = np.cross(way, np.where(np.abs(way[:, :1]) < .7, [[1., 0, 0]], [[0, 1., 0]]))
    side /= np.linalg.norm(side, axis=1)[:, None]
    up = np.cross(way, side)
    good = np.zeros(len(at), bool)
    for lean, turn in [(0, 0)] + [(a, t) for a in (.5, 1.0) for t in np.arange(4) * np.pi / 2 + a]:
        d = way * np.cos(lean) + (side * np.cos(turn) + up * np.sin(turn)) * np.sin(lean)
        r = scene.run((at + way * .0006).astype("f4"), d.astype("f4"), dists=np.full(len(at), 60, "f4"), query="INTERSECT", output=True)
        hit, far = r["primID"].astype(int), r["tfar"]
        faces = (n[np.maximum(hit, 0)] * d).sum(1) < 0
        good |= np.where(hit < 0, not inside, (far > .2) & faces)
    return good


def stored(path):
    """A file of building pieces or of the parts of a place, which lie on top of each other until the game sets them out."""
    with open(path, "rb") as f:
        size = struct.unpack("<I", f.read(16)[12:])[0]
        return "places kit" in json.loads(f.read(4 + size)[4:])["asset"].get("generator", "")


def pairs(path):
    """Every pair of triangles that flickers in one model, with all its triangles: see `level`."""
    path = Path(path)
    P, U, names, mats, two, area = measure.load(path)
    names, mats = np.array([str(x) for x in names]), colours(U, [str(m) for m in mats])
    piece, _ = measure.pieces(P, names)
    n = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0])
    n /= np.maximum(np.linalg.norm(n, axis=1), 1e-12)[:, None]
    see = np.array(["glass" not in m for m in mats])
    a, b, share, at = level(P[see], n[see], area[see], piece[see], mats[see])
    a, b = np.flatnonzero(see)[a], np.flatnonzero(see)[b]
    if not stored(path):
        good = seen(P, n, at, n[a], path.stem.endswith("_in")) if len(a) else np.zeros(0, bool)
    else:
        good = np.zeros(len(a), bool)
        for name in np.unique(names[a]):
            i, own = np.flatnonzero((names[a] == name) & (names[b] == name)), names == name
            if len(i):
                good[i] = seen(P[own], n[own], at[i], n[a[i]], False)
    return (P, n, area, names, mats, piece), a[good], b[good], share[good], at[good]


def faults(path):
    """Square centimetres, the two colours with their parts, and the place, for everything level in one model."""
    (_, _, _, names, mats, piece), a, b, share, at = pairs(path)
    spots = {}
    for i in range(len(a)):
        k = tuple(sorted((f"{names[a[i]]}/{mats[a[i]]}", f"{names[b[i]]}/{mats[b[i]]}"))) + tuple(sorted((int(piece[a[i]]), int(piece[b[i]]))))
        s = spots.setdefault(k, [0, at[i]])
        s[0] += share[i]
    return sorted(((s * 1e4, k[0], k[1], [round(float(x), 3) for x in p]) for k, (s, p) in spots.items() if s >= least(path, k[0])), reverse=True)


def least(path, name):
    return AFAR if far(path, name) else LEAST


def far(path, name):
    return bool(FAR.search(Path(path).stem) or FAR.search(name.split("/")[0]))


def lift(path, rounds=4):
    """Moves the smaller of two level surfaces a hair out of the larger one, or the larger one in, in the file itself. Every exporter of models ends with this.
    Returns how many surfaces it moved."""
    total = 0
    for turn in range(rounds):
        (P, n, area, names, mats, piece), a, b, share, _ = pairs(path)
        if not len(a):
            break
        d = (P[:, 0] * n).sum(1)
        flats, middle = {}, {}                              # the planes that have a fault, each with its pairs of pieces
        for i, j in sorted(zip(a, b), key=lambda q: -area[q[1]]):   # the largest first: their slope is the most exact
            k = next((q for q in flats if abs(q[3] - d[j]) < 2 * SAME and np.dot(q[:3], n[j]) > .99999), None) if len(flats) < 400 else None
            k = k or (*n[j], d[j])
            middle.setdefault(k, P[j].mean(0))
            flats.setdefault(k, set()).add((int(piece[i]), int(piece[j])))
        move = defaultdict(lambda: np.zeros(3))
        for (x, y, z, e), twos in flats.items():
            way = np.array([x, y, z])
            ours = np.flatnonzero(np.isin(piece, list({p for t in twos for p in t})))
            on = ours[(np.abs(P[ours] @ way - e) < 2 * SAME + 1e-5 * np.linalg.norm(P[ours] - middle[x, y, z, e], axis=2)).all(1)]
            size = defaultdict(float)
            for t in on:
                size[int(piece[t])] += area[t]
            over, up = defaultdict(set), {}
            for p, q in twos:
                small, big = sorted((p, q), key=lambda k: (size[k], k))
                over[small].add(big)
            for p in sorted(size, key=lambda k: (-size[k], -k)):
                up[p] = 1 + max((up.get(q, 0) for q in over[p]), default=-1)
            # on the outside of a part the larger one sinks in instead, so that crates stack and walls meet as they did
            edge = {m: turn < rounds / 2 and (P[names == m] @ way).max() < e + 2 * SAME for m in np.unique(names[on])}
            for p in up:
                mine = on[piece[on] == p]
                step = up[p] - max(up.values()) * edge[names[mine[0]]]
                if not step:
                    continue
                total += 1
                step *= AWAY if far(path, names[mine[0]]) else HAIR
                for c in np.unique(np.round(P[mine].reshape(-1, 3) * 1e5).astype(np.int64), axis=0):
                    k = (names[mine[0]], *c.tolist())
                    if abs(move[k] @ way) < 1e-9:           # a corner goes one way once, and not back again for a face on its other side
                        move[k] = move[k] + way * step
        _move(path, move)
    return total


def _move(path, move):
    """Corners by part name and place, in hundredths of a millimetre, and how far each goes."""
    raw = bytearray(Path(path).read_bytes())
    size = struct.unpack("<I", raw[12:16])[0]
    g, blob = json.loads(raw[20:20 + size]), raw[28 + size:]
    done = set()

    def go(i, base):
        nd = g["nodes"][i]
        m = base @ measure.matrix(nd)
        for q in g["meshes"][nd["mesh"]]["primitives"] if "mesh" in nd else ():
            k = q["attributes"]["POSITION"]
            if k in done:
                continue
            done.add(k)
            acc = g["accessors"][k]
            view = g["bufferViews"][acc["bufferView"]]
            assert acc["componentType"] == 5126 and "byteStride" not in view, path
            p = np.frombuffer(blob, "<f4", acc["count"] * 3, view.get("byteOffset", 0) + acc.get("byteOffset", 0)).reshape(-1, 3)
            world = np.round((p.astype("f8") @ m[:3, :3].T + m[:3, 3]) * 1e5).astype(np.int64)
            name, back = nd.get("name", str(i)), np.linalg.inv(m[:3, :3])
            for v, c in enumerate(world.tolist()):
                way = move.get((name, *c))
                if way is not None:
                    p[v] += (back @ way).astype("f4")
            acc["min"], acc["max"] = p.min(0).tolist(), p.max(0).tolist()
        for c in nd.get("children", ()):
            go(c, m)
    for r in g["scenes"][g.get("scene", 0)]["nodes"]:
        go(r, np.eye(4))
    js = json.dumps(g, separators=(",", ":"), ensure_ascii=False).encode()
    js += b" " * (-len(js) % 4)
    Path(path).write_bytes(struct.pack("<4sII", b"glTF", 2, 28 + len(js) + len(blob)) + struct.pack("<I4s", len(js), b"JSON") + js + struct.pack("<I4s", len(blob), b"BIN\0") + bytes(blob))


def models():
    return [p for p in sorted(ASSETS.rglob("*.glb")) if not str(p.relative_to(ASSETS)).startswith(LEAVE)]


MEND = False


def ready(mend):
    global MEND
    MEND = mend


def one(path):
    if MEND:
        lift(path)
    return str(Path(path).relative_to(ASSETS)), faults(path)


def main():
    a = argparse.ArgumentParser()
    a.add_argument("files", nargs="*")
    a.add_argument("--show", action="store_true")
    a.add_argument("--keep", action="store_true")
    a.add_argument("--lift", action="store_true")
    a.add_argument("--jobs", type=int, default=3)
    a.add_argument("--most", type=int, default=40)
    o = a.parse_args()
    paths = [ASSETS / f for f in o.files] or models()
    with multiprocessing.get_context("spawn").Pool(o.jobs, ready, (o.lift,), maxtasksperchild=4) as pool:
        got = dict(pool.imap_unordered(one, sorted(paths, key=lambda p: -p.stat().st_size), 1))
    if o.show:
        for name in sorted(got, key=lambda k: -len(got[k])):
            if got[name]:
                print(f"{name}: {len(got[name])}")
            for s, x, y, p in got[name][:o.most]:
                print(f"  {s:8.1f} cm2  {x}  |  {y}  at {p}")
    known = json.loads(KNOWN.read_text()) if KNOWN.exists() else {}
    if o.keep:
        known = {k: v for k, v in {**known, **{k: len(v) for k, v in got.items()}}.items() if v}
        KNOWN.write_text("{\n" + ",\n".join(f' "{k}": {v}' for k, v in sorted(known.items())) + "\n}\n")
        return 0
    worse = {k: v for k, v in got.items() if len(v) > known.get(k, 0)}
    for k, v in sorted(worse.items()):
        print(f"{k}: {len(v)} surfaces lie level with another colour and flicker, {known.get(k, 0)} before. See them with level.py --show {k}")
    print(f"{len(got)} models, {sum(map(len, got.values()))} level surfaces, {len(worse)} models worse than before")
    return bool(worse)


if __name__ == "__main__":
    sys.exit(main())
