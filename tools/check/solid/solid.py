"""Finds what people can see but walk through, and what stops them that they cannot see. See README.md."""
import argparse
import json
import pathlib
import re
import sys

import numpy as np

import shapes

HERE = pathlib.Path(__file__).resolve().parent
CELL = 0.15      # metres between the columns looked at
STEP = 0.42      # the server's people step up this much
TALL = 1.80
WIDE = 0.25      # the server's people are 0.3 m from middle to side; less, so that nobody is called stuck
DROP = 3.0
FINE = 0.01      # square metres of drawn surface for each point looked at
NEAR = 0.3       # a solid thing further than this from anything drawn is unseen
LAND = 300.0     # square metres: undrawn floors this big stand in for the ground
SMALL = 0.3      # smaller finds are left out
# Things people may pass through. Counted, but not faults.
SOFT = re.compile(r"foliage|leaf|leaves|plant|grass|vine|moss|cloth|curtain|cable|wire|hose|rope|glow|beam|smoke|steam|"
                  r"holo|decal|flag|banner|awning|net\b|lamp|strip|light|screen|linen|blanket|water|bunting|chain", re.I)


def columns(boxes, lo, shape, fat=0.0):
    """Where upright lines on the grid go through each box: (column, bottom, top, box)."""
    out = []
    half = boxes.half.copy()
    if fat:
        flat = np.abs(boxes.rot[:, 1, :]) < 0.7
        half += fat * flat
    else:  # or a thin rail would slip between the lines
        half = np.where(np.abs(boxes.rot[:, 1, :]) < 0.7, np.maximum(half, CELL / 2 + 0.001), half)
    reach = np.einsum("nij,nj->ni", np.abs(boxes.rot), half)
    for n in range(len(boxes)):
        a = np.maximum(np.ceil((boxes.at[n, [0, 2]] - reach[n, [0, 2]] - lo) / CELL), 0).astype(int)
        b = np.minimum(np.floor((boxes.at[n, [0, 2]] + reach[n, [0, 2]] - lo) / CELL), np.array(shape) - 1).astype(int)
        if (b < a).any():
            continue
        i, j = np.meshgrid(np.arange(a[0], b[0] + 1), np.arange(a[1], b[1] + 1), indexing="ij")
        i, j = i.ravel(), j.ravel()
        from_ = np.stack([lo[0] + i * CELL, np.zeros(len(i)), lo[1] + j * CELL], 1) - boxes.at[n]
        p, v = from_ @ boxes.rot[n], boxes.rot[n][1]
        near, far = np.full(len(i), -np.inf), np.full(len(i), np.inf)
        for k in range(3):
            if abs(v[k]) < 1e-9:
                far[np.abs(p[:, k]) > half[n, k]] = -np.inf
            else:
                x, y = (-half[n, k] - p[:, k]) / v[k], (half[n, k] - p[:, k]) / v[k]
                near, far = np.maximum(near, np.minimum(x, y)), np.minimum(far, np.maximum(x, y))
        ok = far > near + 1e-6
        out.append(np.stack([i[ok] * shape[1] + j[ok], near[ok], far[ok], np.full(ok.sum(), n)], 1))
    out = np.concatenate(out) if out else np.zeros((0, 4))
    return out[np.argsort(out[:, 0], kind="stable")]


class ByColumn:
    """Rows sorted by column number, to be looked up many at a time."""

    def __init__(self, col):
        self.col = col.astype(np.int64)

    def each(self, wanted):
        """Pairs up: yields (which of wanted, row) arrays until every row in those columns is given."""
        first, last = np.searchsorted(self.col, wanted, "left"), np.searchsorted(self.col, wanted, "right")
        who = np.arange(len(wanted))
        while True:
            left = first < last
            if not left.any():
                return
            who, first, last = who[left], first[left], last[left]
            yield who, first
            first = first + 1


class Walk:
    """Everywhere people get to on foot from the given spots."""

    def __init__(self, boxes, spots):
        self.boxes = boxes
        self.lo = self.shape = None
        self.col = self.h = np.zeros(0)
        reach = boxes.reach()
        near = spots.min(0)[[0, 2]] - 60, spots.max(0)[[0, 2]] + 60
        self.lo = np.maximum((boxes.at - reach).min(0)[[0, 2]] - 1, near[0])
        hi = np.minimum((boxes.at + reach).max(0)[[0, 2]] + 1, near[1])
        self.shape = tuple(np.ceil((hi - self.lo) / CELL).astype(int) + 1)
        plain = columns(boxes, self.lo, self.shape)
        self.fat = columns(boxes, self.lo, self.shape, WIDE)
        self.fat_by, self.plain, self.plain_by = ByColumn(self.fat[:, 0]), plain, ByColumn(plain[:, 0])
        level = (np.abs(boxes.rot[:, 1, :]).max(1) > 0.7)[plain[:, 3].astype(int)]
        col, h = plain[level, 0].astype(np.int64), plain[level, 2]
        ok = ~self.blocked(col, h)
        col, h = col[ok], h[ok]
        order = np.lexsort((h, col))
        col, h = col[order], h[order]
        new = np.ones(len(col), bool)
        new[1:] = (np.diff(col) != 0) | (np.diff(h) > 0.02)
        col, h = col[new], h[new]
        by, seen = ByColumn(col), np.zeros(len(col), bool)
        at = np.stack([self.lo[0] + col // self.shape[1] * CELL, h, self.lo[1] + col % self.shape[1] * CELL], 1)
        for s in spots:
            d = at - s
            seen |= (np.hypot(d[:, 0], d[:, 2]) < 0.8) & (np.abs(d[:, 1]) < 0.6)
        edge = np.nonzero(seen)[0]
        while len(edge):
            new = []
            for di, dj in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                j = col[edge] % self.shape[1] + dj
                to = col[edge] + di * self.shape[1] + dj
                good = (j >= 0) & (j < self.shape[1])
                for who, row in by.each(to[good]):
                    up = h[row] - h[edge[good][who]]
                    ok = (up <= STEP) & (up >= -DROP)
                    row = row[ok][~self.shut(h[edge[good][who[ok]]], col[row[ok]], h[row[ok]])]
                    row = row[~seen[row]]
                    seen[row] = True
                    new.append(row)
            edge = np.unique(np.concatenate(new)) if new else []
        self.col, self.h, self.at, self.by = col[seen], h[seen], at[seen], ByColumn(col[seen])

    def shut(self, above, col, h):
        """Whether a floor or a ledge in that column stops someone who steps off `above` from landing at `h`."""
        out = np.zeros(len(col), bool)
        down = np.nonzero(above - h > 0.05)[0]
        for who, row in self.plain_by.each(col[down]):
            k = down[who]
            out[k] |= (self.plain[row, 2] > h[k] + 0.05) & (self.plain[row, 1] < above[k] + TALL)
        return out

    def blocked(self, col, h):
        """No room for someone standing here."""
        out = np.zeros(len(col), bool)
        for who, row in self.fat_by.each(col):
            out[who] |= (self.fat[row, 1] < h[who] + TALL) & (self.fat[row, 2] > h[who] + STEP + 0.01)
        return out

    def column(self, p):
        i = np.round((p[:, [0, 2]] - self.lo) / CELL).astype(np.int64)
        bad = (i < 0).any(1) | (i >= np.array(self.shape)).any(1)
        return np.where(bad, -1, i[:, 0] * self.shape[1] + i[:, 1])

    def someone_at(self, p, low=0.45, high=1.75):
        """Whether the middle of someone's body, between these heights, goes over each point."""
        out = np.zeros(len(p), bool)
        for who, row in self.by.each(self.column(p)):
            up = p[who, 1] - self.h[row]
            out[who] |= (up > low) & (up < high)
        return out


def scatter(tris, what, rng):
    """Points spread over triangles: (points, triangle's owner, unit normal, area each stands for)."""
    n = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])
    size = np.linalg.norm(n, axis=1)
    many = np.maximum(np.ceil(size / 2 / FINE), 1).astype(int)
    i = np.repeat(np.arange(len(tris)), many)
    u, v = rng.random((2, len(i)))
    over = u + v > 1
    u, v = np.where(over, 1 - u, u), np.where(over, 1 - v, v)
    p = tris[i, 0] + u[:, None] * (tris[i, 1] - tris[i, 0]) + v[:, None] * (tris[i, 2] - tris[i, 0])
    return p, what[i], (n / np.maximum(size, 1e-12)[:, None])[i], (size / 2 / many)[i]


def near_people(walk, tris, room=0.6):
    """Which triangles come near anywhere people get to."""
    if not len(walk.at) or not len(tris):
        return np.zeros(len(tris), bool)
    wide = 1.0
    lo, hi = walk.at.min(0) - 2, walk.at.max(0) + 3
    n = np.ceil((hi - lo) / wide).astype(int) + 2
    grid = np.zeros(n, np.int32)
    at = ((walk.at - lo) / wide).astype(int)
    for up in (0, 1, 2):
        grid[at[:, 0], np.minimum(at[:, 1] + up, n[1] - 1), at[:, 2]] = 1
    total = np.pad(grid.cumsum(0).cumsum(1).cumsum(2), ((1, 0),) * 3)
    a = np.clip(((tris.min(1) - room - lo) / wide).astype(int), 0, n - 1)
    b = np.clip(((tris.max(1) + room - lo) / wide).astype(int) + 1, 0, n)
    away = (tris.max(1) + room < lo).any(1) | (tris.min(1) - room > hi).any(1)
    out = 0
    for k in range(8):
        pick = np.where([[k >> x & 1 for x in range(3)]], b, a)
        out = out + (-1) ** (3 - bin(k).count("1")) * total[pick[:, 0], pick[:, 1], pick[:, 2]]
    return (out > 0) & ~away


class Near:
    """Tells whether any of a cloud of points is within about NEAR of others."""

    GRID = 0.15

    def __init__(self, p):
        self.lo = p.min(0) - 1 if len(p) else np.zeros(3)
        self.keys = np.unique(self._key(np.floor((p - self.lo) / self.GRID).astype(np.int64)))

    def _key(self, i):
        return (i[:, 0] << 42) + (i[:, 1] << 21) + i[:, 2]

    def of(self, p):
        i = np.floor((p - self.lo) / self.GRID).astype(np.int64)
        out = np.zeros(len(p), bool)
        r = range(-2, 3)
        for d in sorted(((a, b, c) for a in r for b in r for c in r), key=lambda d: sum(x * x for x in d)):
            left = np.nonzero(~out)[0]
            if sum(x * x for x in d) > 6 or not len(left):
                break
            k = self._key(i[left] + d)
            at = np.minimum(np.searchsorted(self.keys, k), len(self.keys) - 1)
            out[left] = self.keys[at] == k if len(self.keys) else False
        return out


def lumps(p, what, area, gap=0.4):
    """Joins points of one thing that are close to each other: (thing, low corner, high corner, area)."""
    out = []
    for w in np.unique(what):
        mine = np.nonzero(what == w)[0]
        cell, inverse = np.unique(np.floor(p[mine] / gap).astype(int), axis=0, return_inverse=True)
        inverse = inverse.ravel()
        index = {tuple(c): i for i, c in enumerate(cell)}
        group = -np.ones(len(cell), int)
        for start in range(len(cell)):
            if group[start] >= 0:
                continue
            group[start], todo = start, [start]
            while todo:
                x, y, z = cell[todo.pop()]
                for a in (-1, 0, 1):
                    for b in (-1, 0, 1):
                        for c in (-1, 0, 1):
                            k = index.get((x + a, y + b, z + c))
                            if k is not None and group[k] < 0:
                                group[k] = start
                                todo.append(k)
        for g in np.unique(group):
            q = mine[group[inverse] == g]
            out.append((int(w), p[q].min(0), p[q].max(0), float(area[q].sum())))
    return out


def finds(kind, names, found):
    out = []
    for w, a, b, area in found:
        if (b - a).max() >= SMALL and area >= 0.04:
            out.append({"kind": kind, "what": names[w], "at": [round(float(v), 1) for v in (a + b) / 2],
                        "size": [round(float(v), 1) for v in b - a], "area": round(area, 2), "soft": kind == "land" or kind in ("ghost", "hole") and bool(SOFT.search(names[w]))})
    return sorted(out, key=lambda f: -f["area"])


def side_points(boxes, only):
    """Points over the upright faces of boxes: (point, way out, box, area)."""
    out = []
    for n in np.nonzero(only)[0]:
        for k in range(3):
            if abs(boxes.rot[n][1, k]) > 0.7:
                continue
            a, b = [x for x in range(3) if x != k]
            ha, hb = boxes.half[n, a], boxes.half[n, b]
            na, nb = (min(max(int(np.ceil(2 * h / 0.15)), 1), 4000) for h in (ha, hb))
            u, v = np.meshgrid((np.arange(na) + 0.5) / na * 2 - 1, (np.arange(nb) + 0.5) / nb * 2 - 1, indexing="ij")
            for side in (-1, 1):
                q = np.zeros((u.size, 3))
                q[:, a], q[:, b], q[:, k] = u.ravel() * ha, v.ravel() * hb, side * boxes.half[n, k]
                way = boxes.rot[n][:, k] * side
                p = q @ boxes.rot[n].T + boxes.at[n]
                out.append((p, np.repeat(way[None], len(p), 0), np.full(len(p), n), np.full(len(p), 4 * ha * hb / len(p))))
    return [np.concatenate(x) for x in zip(*out)] if out else [np.zeros((0, 3)), np.zeros((0, 3)), np.zeros(0, int), np.zeros(0)]


def look(drawn, boxes, spots, hollow, land=0.2):
    """Every find in one place or ship, and some numbers about it. `land` is how far the open ground lies under it."""
    if not len(boxes) or not len(spots):
        return [], {"floor": 0.0}
    walk, rng = Walk(boxes, spots), np.random.default_rng(1)
    if not len(walk.at):
        return [], {"floor": 0.0}
    keep = near_people(walk, drawn.tris)
    p, what, normal, area = scatter(drawn.tris[keep], drawn.what[keep], rng)
    out = []
    # Sand, snow and dust blown over a yard's edge run on down under the open ground, which the game makes solid itself.
    buried = np.array([n.split("/")[-1].startswith("blown_") for n in drawn.names])[what] & (p[:, 1] < 0.02 - land)
    ghost = walk.someone_at(p) & ~buried
    out += finds("ghost", drawn.names, lumps(p[ghost], what[ghost], area[ghost]))

    # Drawn floor, level with where someone stands beside it, with nothing solid there.
    flat = np.nonzero((np.abs(normal[:, 1]) > 0.9) & ~buried)[0]
    col = walk.column(p[flat])
    beside = np.zeros(len(flat), bool)
    for di, dj in ((2, 0), (-2, 0), (0, 2), (0, -2)):
        for who, row in walk.by.each(np.where(col < 0, -1, col + di * walk.shape[1] + dj)):
            beside[who] |= np.abs(walk.h[row] - p[flat[who], 1]) < 0.1
    flat, col = flat[beside], col[beside]
    held = walk.blocked(col, p[flat, 1])
    for who, row in walk.plain_by.each(col):
        held[who] |= (walk.plain[row, 1] < p[flat[who], 1] + 0.3) & (walk.plain[row, 2] > p[flat[who], 1] - 0.3)
    flat = flat[~held]
    out += finds("hole", drawn.names, lumps(p[flat], what[flat], area[flat]))

    seen = Near(p)
    # Upright solid faces people run into.
    q, way, box, size = side_points(boxes, (np.abs(boxes.at - np.clip(boxes.at, walk.at.min(0), walk.at.max(0))) <= boxes.reach() + 2).all(1))
    met = walk.someone_at(q + way * (WIDE + CELL), 0.45, 1.75)
    q, box, size = q[met], box[met], size[met]
    bare = ~seen.of(q)
    if bare.any():
        bare[bare] = ~inside(boxes, q[bare], box[bare])
    out += finds("unseen", boxes.names, lumps(q[bare], box[bare], size[bare]))
    # Floors nobody can see. Big slabs are where the land goes, which the game draws and stops people at itself.
    air = np.nonzero(~seen.of(walk.at))[0]
    under = np.zeros(len(air), int)
    for who, row in walk.plain_by.each(walk.col[air]):
        same = np.abs(walk.plain[row, 2] - walk.h[air[who]]) < 0.021
        under[who[same]] = walk.plain[row[same], 3]
    wide = np.where([n == "ground" for n in boxes.names], np.inf, 4 * np.prod(boxes.half[:, [0, 2]], 1))
    for land in (False, True):
        k = (wide[under] >= LAND) == land
        got = finds("land" if land else "air", boxes.names, lumps(walk.at[air[k]], under[k], np.full(k.sum(), CELL * CELL)))
        out += [f for f in got if f["area"] > 0.5]
    out += [{"kind": "door", "what": n, "at": [0, 0, 0], "size": [0, 0, 0], "area": 0.0, "soft": False} for n in hollow]
    return out, {"floor": round(len(walk.at) * CELL * CELL, 1)}


def inside(boxes, p, but):
    out = np.zeros(len(p), bool)
    reach = boxes.reach()
    lo, hi = p.min(0), p.max(0)
    for n in np.nonzero(((boxes.at + reach >= lo) & (boxes.at - reach <= hi)).all(1))[0]:
        out |= (but != n) & (np.abs((p - boxes.at[n]) @ boxes.rot[n]) < boxes.half[n] - 1e-4).all(1)
    return out


def balls(size):
    """The server's outline of a ship: `balls` in crates/tl-sim/src/hull.rs."""
    long, high, wide = (s / 2 for s in size)
    body, tip = high * 0.8, high * 0.25
    out = [((0, 0, (long - body) * (i / 3 - 1)), body) for i in range(7)]
    out += [((side * max(wide * reach - tip, 0), 0, long * 0.3), tip) for side in (-1, 1) for reach in (0.5, 0.75, 1.0)]
    return out


def outside(name):
    """How far the drawn hull sticks out of what the server stops at walls, and how much of it stops people."""
    parts = shapes.hull(name)
    tris = np.concatenate([t for _, t in parts])
    what = np.repeat(np.arange(len(parts)), [len(t) for _, t in parts])
    p, what, _, area = scatter(tris, what, np.random.default_rng(1))
    if len(p) > 400_000:
        pick = np.random.default_rng(2).choice(len(p), 400_000, replace=False)
        area = area * area.sum() / area[pick].sum()
        p, what, area = p[pick], what[pick], area[pick]
    size = shapes.ship_size(name)
    out = np.min([np.linalg.norm(p - c, axis=1) - r for c, r in balls(size)], 0)
    d = shapes.ship_file(name)
    solid = np.full(len(p), np.inf)
    for s in d["solids"]:
        if s.get("when") == "open":
            continue
        q = np.abs((p - s["pos"]) @ shapes.quat(s["quat"])) - s["half"]
        solid = np.minimum(solid, np.linalg.norm(np.maximum(q, 0), axis=1))
    worst = {}
    for i in np.argsort(-out)[:2000]:
        worst.setdefault(parts[what[i]][0], (round(float(out[i]), 1), [round(float(v), 1) for v in p[i]]))
    lo, hi = p.min(0), p.max(0)
    return {"drawn": [round(float(v), 1) for v in (hi - lo)[[2, 1, 0]]], "server": size, "pokes_m": round(float(out.max()), 1),
            "out_share": round(float(area[out > 0.3].sum() / area.sum()), 2),
            "bare_share": round(float(area[solid > 0.35].sum() / area.sum()), 2),
            "worst": sorted(([k, *v] for k, v in worst.items()), key=lambda w: -w[1])[:5]}


def everything():
    for f in sorted(shapes.PLACES.glob("*.json")):
        d = json.loads(f.read_text())
        if "colliders" in d and "own" in d:
            yield f.stem, "place"
    for f in sorted(shapes.SHIPS.iterdir()):
        if (f / f"{f.name}.json").exists():
            yield f.name, "ship"


def examine(name, kind):
    found, numbers = look(*(shapes.place if kind == "place" else shapes.ship)(name), land=shapes.land(name))
    if kind == "ship" and (shapes.ROOT / f"data/ships/{name}.ron").exists():
        numbers["outside"] = outside(name)
    return {"finds": found, **numbers}


def tally(r):
    """What the baseline holds: square metres of each kind of fault, and how far the hull sticks out."""
    out = {}
    for f in r["finds"]:
        if not f["soft"]:
            out[f["kind"]] = round(out.get(f["kind"], 0) + (f["area"] or 1), 1)
    if "outside" in r:
        out["pokes_m"], out["bare_share"] = r["outside"]["pokes_m"], r["outside"]["bare_share"]
    return out


def worse(now, before):
    """Kinds of fault there is more of than the baseline allows. A little room, as the points are scattered."""
    return [f"{k}: {v}, was {before.get(k, 0)}" for k, v in now.items() if v > before.get(k, 0) * 1.05 + (0.5 if k in ("ghost", "hole", "unseen", "air") else 0.05)]


def main():
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument("names", nargs="*", help="places or ships; all of them if none are given")
    a.add_argument("--json", type=pathlib.Path, help="write every find here")
    a.add_argument("--accept", action="store_true", help="make what is found now the new baseline")
    a.add_argument("--top", type=int, default=6)
    a = a.parse_args()
    known = dict(everything())
    if missing := [n for n in a.names if n not in known]:
        sys.exit(f"nothing called {', '.join(missing)}")
    file = HERE / "baseline.json"
    base, all_, bad = json.loads(file.read_text()) if file.exists() else {}, {}, 0
    for name in a.names or known:
        r = all_[name] = examine(name, known[name])
        now = tally(r)
        print(f"{name}: {r['floor']} m2 of floor, {now or 'nothing wrong'}", flush=True)
        for f in [f for f in r["finds"] if not f["soft"]][:a.top]:
            print(f"    {f['kind']:6} {f['area']:7} m2  {f['what']} at {f['at']}, {f['size']}")
        if "outside" in r:
            print(f"    outside {r['outside']}")
        if a.accept:
            base[name] = now
        elif new := worse(now, base.get(name, {})):
            bad += 1
            print("    WORSE: " + "; ".join(new))
    if a.json:
        a.json.write_text(json.dumps(all_, indent=1))
    if a.accept:
        file.write_text(json.dumps(base, indent=1, sort_keys=True) + "\n")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
