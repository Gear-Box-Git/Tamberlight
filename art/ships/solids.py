#!/usr/bin/env python3
"""Make everything a person can see on a ship solid: python art/ships/solids.py tern

Reads the finished models and adds turned boxes to "solids" in the ship's JSON until every surface is within a few
centimetres of one. Boxes placed by hand in ship.py stay, and these only fill what they leave. build.py runs this after
every build. Kinds made here: "hull" for the outside, "fitting" for the inside; "leaf" for an outer door standing open.
"""
import copy
import heapq
import json
import math
import os
import sys
import numpy as np
from scipy import ndimage
from scipy.spatial import cKDTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import check                                                                                    # noqa: E402
from shipkit.ship import _tidy                                                                  # noqa: E402

MADE = ("hull", "fitting", "leaf")
OUT, IN = .15, .07                       # how far a box may stand off the surface it covers, outside and in
SMALL = .22                              # nobody bumps into things smaller than this
CLOSE = .06                              # a surface this near an earlier box needs none of its own


# ------------------------------------------------------------ the model, posed
def turn(axis, a):
    x, y, z = axis
    k = np.array([[0, -z, y], [z, 0, -x], [-y, x, 0]])
    return np.eye(3)+np.sin(a)*k+(1-np.cos(a))*k@k


def posed(folder, stem, pose, near=None):
    """name -> triangles in the ship's axes, with the motion groups in `pose` at those values and the rest at 0.
    near: [(lo, hi)], keep only triangles that touch one of these boxes. Big ships need gigabytes otherwise."""
    name = os.path.basename(folder)
    d = json.load(open(os.path.join(folder, name+".json")))
    path = os.path.join(folder, f"{name}_{stem}.glb")
    g = check.load(path)
    alone = check.by_part(path)
    moves = {}
    for m in d["motions"]:
        moves.setdefault(m["part"], []).append(m)
    out = {}
    def walk(i, R, t, base):
        n = g["nodes"][i]
        here = np.array(n.get("translation", (0, 0, 0)), float)
        base = base+here                                   # where its pivot was modelled
        slide, spin = np.zeros(3), np.eye(3)
        for m in moves.get(n["name"], ()):
            v = pose.get(m["group"], 0)-m["rest"]
            if m["kind"] == "slide":
                slide = slide+np.array(m["axis"])*m["amount"]*v
            else:
                spin = spin@turn(np.array(m["axis"])/np.linalg.norm(m["axis"]), m["amount"]*v)
        t = t+R@(here+slide)
        R = R@spin
        if n["name"] in alone:
            tri = (alone.pop(n["name"])-base)@R.T+t
            if near is not None:
                a, b = tri.min(1), tri.max(1)
                tri = tri[np.any([np.all((b > lo) & (a < hi), 1) for lo, hi in near], 0)] if near else tri[:0]
            if len(tri):
                out[n["name"]] = tri
        for c in n.get("children", ()):
            walk(c, R, t, base)
    for i in g["scenes"][0]["nodes"]:
        walk(i, np.eye(3), np.zeros(3), np.zeros(3))
    return out


def pieces(tri):
    """Split a mesh into the pieces that hang together."""
    _, idx = np.unique(np.round(tri.reshape(-1, 3), 3), axis=0, return_inverse=True)
    f = idx.reshape(-1, 3)
    lab = np.arange(idx.max()+1)
    while True:
        low = lab[f].min(1)
        new = lab.copy()
        np.minimum.at(new, f.ravel(), np.repeat(low, 3))
        new = new[new]
        if (new == lab).all():
            break
        lab = new
    k = lab[f[:, 0]]
    order = np.argsort(k, kind="stable")
    return [tri[r] for r in np.split(order, np.flatnonzero(np.diff(k[order]))+1)]


# ------------------------------------------------------------ boxes
def area(tri):
    n = np.cross(tri[:, 1]-tri[:, 0], tri[:, 2]-tri[:, 0])
    a = np.linalg.norm(n, axis=1)
    return n/np.maximum(a, 1e-12)[:, None], a/2


def samples(tri, gap):
    """Points all over the triangles, no further than gap apart."""
    out = [tri.reshape(-1, 3)]
    e = np.stack([tri[:, 1]-tri[:, 0], tri[:, 2]-tri[:, 1], tri[:, 0]-tri[:, 2]], 1)
    n = np.maximum(1, np.ceil(np.linalg.norm(e, axis=2).max(1)/gap).astype(int))
    for k in np.unique(n):
        if k == 1:
            continue
        a, b = np.meshgrid(np.arange(k+1), np.arange(k+1))
        w = np.stack([a, b], -1)[a+b <= k]/k
        t = tri[n == k]
        out.append((t[:, None, 0]*(1-w.sum(1))[None, :, None]+t[:, None, 1]*w[None, :, :1]+t[:, None, 2]*w[None, :, 1:]).reshape(-1, 3))
    p = np.concatenate(out)
    k = np.round((p-p.min(0))/(gap*.5)).astype(np.int64)
    n = k.max(0)+1
    return p[np.unique(k[:, 0]*n[1]*n[2]+k[:, 1]*n[2]+k[:, 2], return_index=True)[1]]


class Box:
    THIN = .02

    def __init__(self, axes, lo, hi):
        self.R = axes                                      # columns are the box's axes
        mid, half = (lo+hi)/2, np.maximum((hi-lo)/2, self.THIN)
        self.at, self.half = axes@mid, half

    def far(self, p):
        """Distance of points from the box, 0 inside it."""
        q = np.abs((p-self.at)@self.R)-self.half
        return np.linalg.norm(np.maximum(q, 0), axis=1)

    def bars(self, ways):
        """Does it stand in one of these doorways? Each is a cloud of points."""
        r = np.abs(self.R)@self.half
        for p, lo, hi in ways:
            if np.all((self.at-r < hi) & (self.at+r > lo)) and np.any(np.all(np.abs((p-self.at)@self.R) < self.half, 1)):
                return True
        return False

    def skin(self, gap):
        """Points all over its faces."""
        out = []
        n = [max(2, int(np.ceil(2*h/gap))+1) for h in self.half]
        for k in range(3):
            i, j = [m for m in range(3) if m != k]
            a, b = np.meshgrid(np.linspace(-1, 1, n[i])*self.half[i], np.linspace(-1, 1, n[j])*self.half[j])
            for s in (-1, 1):
                q = np.zeros((a.size, 3))
                q[:, i], q[:, j], q[:, k] = a.ravel(), b.ravel(), s*self.half[k]
                out.append(q)
        return np.concatenate(out)@self.R.T+self.at

    def entry(self, kind, door=None, when="shut"):
        R = self.R if np.linalg.det(self.R) > 0 else self.R*np.array([1, 1, -1])
        q = quat(R)
        return {"pos": [round(float(v), 3) for v in self.at], "half": [round(float(v), 3) for v in self.half],
                "quat": [round(float(v), 5) for v in q], "kind": kind, "door": door, "when": when if door else None}


def quat(m):
    t = [1+m[0][0]-m[1][1]-m[2][2], 1-m[0][0]+m[1][1]-m[2][2], 1-m[0][0]-m[1][1]+m[2][2], 1+m[0][0]+m[1][1]+m[2][2]]
    k = int(np.argmax(t))
    s = 2*np.sqrt(t[k])
    return [[s/4, (m[0][1]+m[1][0])/s, (m[0][2]+m[2][0])/s, (m[2][1]-m[1][2])/s],
            [(m[0][1]+m[1][0])/s, s/4, (m[1][2]+m[2][1])/s, (m[0][2]-m[2][0])/s],
            [(m[0][2]+m[2][0])/s, (m[1][2]+m[2][1])/s, s/4, (m[1][0]-m[0][1])/s],
            [(m[2][1]-m[1][2])/s, (m[0][2]-m[2][0])/s, (m[1][0]-m[0][1])/s, s/4]][k]


def tightest(tri):
    """The smallest of a few likely boxes round the triangles."""
    v = tri.reshape(-1, 3)
    n, a = area(tri)
    frames = [np.eye(3)]
    c = (v-v.mean(0)).T@(v-v.mean(0))
    frames.append(np.linalg.eigh(c)[1])
    # square to its mean face, with one side along its longest edge or level
    big = n[int(np.argmax(a))]
    side = n*np.where(n@big < 0, -1, 1)[:, None]
    near = side@big > .8
    up = (side[near]*a[near, None]).sum(0)
    up /= max(np.linalg.norm(up), 1e-12)
    e = tri[:, [1, 2, 0]]-tri
    e = e.reshape(-1, 3)
    e = e[np.argsort(-np.linalg.norm(e, axis=1))[:3]]
    for u in (up, big):
        for w in (*e, np.array([0, 0, 1.0]), np.array([1.0, 0, 0]), np.array([0, 1.0, 0])):
            w = w-u*(w@u)
            if np.linalg.norm(w) > 1e-3:
                w = w/np.linalg.norm(w)
                frames.append(np.stack([w, np.cross(u, w), u], 1))
    best = None
    for R in frames:
        q = v@R
        lo, hi = q.min(0), q.max(0)
        size = float(np.prod(np.maximum(hi-lo, .04)))
        if best is None or size < best[0]*.98:
            best = size, R, lo, hi
    return Box(*best[1:])


def cut(tri, n, d):
    """The two halves of a mesh either side of the plane n.p = d."""
    s = tri@n-d
    out = []
    for sign in (1, -1):
        t = s*sign
        inside = t >= -1e-9
        k = inside.sum(1)
        keep = [tri[k == 3]]
        for want in (1, 2):
            m = k == want
            if not m.any():
                continue
            T, S, I = tri[m], t[m], inside[m]
            odd = np.argmax(I if want == 1 else ~I, axis=1)
            r = np.arange(len(T))
            a, b, c = T[r, odd], T[r, (odd+1) % 3], T[r, (odd+2) % 3]
            sa, sb, sc = S[r, odd], S[r, (odd+1) % 3], S[r, (odd+2) % 3]
            ab = a+(b-a)*(sa/(sa-sb))[:, None]
            ac = a+(c-a)*(sa/(sa-sc))[:, None]
            if want == 1:
                keep.append(np.stack([a, ab, ac], 1))
            else:
                keep += [np.stack([ab, b, c], 1), np.stack([ab, c, ac], 1)]
        out.append(np.concatenate(keep))
    return out


class Space:
    """Where a person or their eye can be: the open air round the ship and the rooms, with every door shut."""
    def __init__(self, tris, rooms, ways=(), cell=.10):
        self.ways = ways                                   # doorways, which must stay clear
        v = np.concatenate([t.reshape(-1, 3) for t in tris])
        self.lo, hi = v.min(0)-1, v.max(0)+1
        self.h = max(cell, float((hi-self.lo).max())/420)
        self.n = np.ceil((hi-self.lo)/self.h).astype(int)+1
        p = samples(np.concatenate(tris), self.h*.7)
        self.tree = cKDTree(p)
        full = np.zeros(self.n, bool)
        full[tuple(self.cell(p).T)] = True
        lab, _ = ndimage.label(~full)
        ids = {int(lab[0, 0, 0])}
        for r in rooms:
            a, b = self.cell(np.array(r["min"])+[.3, .3, .3]), self.cell(np.array(r["max"])-[.3, .2, .3])
            got = lab[tuple(slice(i, max(i+1, j)) for i, j in zip(a, b))]
            got = np.bincount(got[got > 0])
            if len(got):
                ids.add(int(got.argmax()))
        self.free = np.isin(lab, list(ids))
        self.seen = ndimage.binary_dilation(self.free, iterations=2)

    def plain(self):
        """The same air with nothing said about doorways."""
        s = copy.copy(self)
        s.ways = ()
        return s

    def cell(self, p):
        return np.clip(((p-self.lo)/self.h).astype(int), 0, self.n-1)

    def open(self, p):
        return self.free[tuple(self.cell(p).T)]

    def shows(self, p):
        return self.seen[tuple(self.cell(p).T)]

    def juts(self, p, tol):
        """Is any of these points in the open and further than tol from everything a person can see?"""
        p = p[self.open(p)]
        return len(p) > 0 and self.tree.query(p, distance_upper_bound=tol+self.h)[0].max() > tol+self.h*.35


def doorways(d):
    """Points all through every doorway, a little inside its frame, closer together than the thinnest box."""
    out = []
    for s in d["solids"]:
        if s["door"] and s["when"] == "shut" and s["kind"] == "wall":
            h = np.array(s["half"], float)
            k = int(np.argmin(h))
            if k == 1 or min(h[1], np.delete(h, k).min()) < .3:
                continue
            h = np.maximum(h-.05, .05)
            h[k] = .60
            g = np.stack(np.meshgrid(*[np.linspace(-a, a, int(np.ceil(2*a/.06))+1) for a in h]), -1).reshape(-1, 3)
            g = g@check.rotmat(s["quat"]).T+np.array(s["pos"])
            out.append((g, g.min(0), g.max(0)))
    return out


def fit(tri, tol, out, space, depth=0):
    """Cover the triangles with boxes that nowhere stand further than tol from what a person sees."""
    if not len(tri):
        return
    b = tightest(tri)
    size = 2*b.half
    if size.max() > SMALL*1.5 and depth < 40:
        if space.juts(b.skin(max(tol, float(size.max())/60)), tol) or b.bars(space.ways):
            # cut it where that leaves the least to cover: across the middle, or peeling a wall off one end
            best = None
            for k in range(3):
                if size[k] < (SMALL if depth <= 16 else max(SMALL, size.max()*.99)):
                    continue
                n, lo = b.R[:, k], float(b.at@b.R[:, k])-size[k]/2
                for f in (.5*size[k], .33*size[k], .67*size[k], tol*.7, size[k]-tol*.7)[:1 if depth > 16 else 5]:
                    two = [t for t in cut(tri, n, lo+f) if len(t)]
                    if len(two) < 2:
                        continue
                    v = sum(float(np.prod(2*tightest(t).half+tol)) for t in two)
                    if best is None or v < best[0]*.97:
                        best = v, two
            if best:
                for t in best[1]:
                    fit(t, tol, out, space, depth+1)
                return
    out.append((b, tri))


class Cover:
    """All boxes so far, to ask how far points are from the nearest."""
    def __init__(self, solids):
        self.at, self.half, self.R, self.rad = [], [], [], []
        for s in solids:
            self.add(np.array(s["pos"], float), np.array(s["half"], float), check.rotmat(s["quat"]))

    def add(self, at, half, R):
        self.at.append(at), self.half.append(half), self.R.append(R), self.rad.append(np.linalg.norm(half))

    def far(self, p, limit):
        best = np.full(len(p), np.inf)
        if not self.at or not len(p):
            return best
        mid = (p.min(0)+p.max(0))/2
        r = np.linalg.norm(p-mid, axis=1).max()
        for i in np.flatnonzero(np.linalg.norm(np.array(self.at)-mid, axis=1) < r+np.array(self.rad)+limit):
            q = np.abs((p-self.at[i])@self.R[i])-self.half[i]
            best = np.minimum(best, np.linalg.norm(np.maximum(q, 0), axis=1))
        return best


def cover(tris, tol, have, space, kind, door=None, when="shut", close=CLOSE):
    """Boxes for all the triangles that `have` leaves bare."""
    todo = []
    for t in tris:
        for p in pieces(t):
            v = p.reshape(-1, 3)
            if np.ptp(v, 0).max() >= SMALL and np.linalg.norm(np.ptp(v, 0)) >= SMALL*1.2:
                todo.append(p)
    todo.sort(key=lambda p: -np.linalg.norm(np.ptp(p.reshape(-1, 3), 0)))
    made = []
    for p in todo:
        q = samples(p, .15)
        q = q[space.shows(q)]
        if not len(q) or have.far(q, close*2).max() <= close:
            continue
        got = []
        fit(p, tol, got, space)
        for b, part in got:
            q = samples(part, .10)
            q = q[space.shows(q)]
            if (2*b.half).max() < .10 or b.bars(space.ways) or not len(q) or have.far(q, close*2).max() <= close:
                continue
            have.add(b.at, b.half, b.R)
            made.append((b, q))
    # drop those that the rest make needless, smallest first
    first = len(have.at)-len(made)
    for i in sorted(range(len(made)), key=lambda i: np.prod(made[i][0].half)):
        have.rad[first+i] = -1e9
        if have.far(made[i][1], close*2).max() > close:
            have.rad[first+i] = np.linalg.norm(made[i][0].half)
    kept = [i for i in range(len(made)) if have.rad[first+i] > 0]
    for k in ("at", "half", "R", "rad"):
        v = getattr(have, k)
        setattr(have, k, v[:first]+[v[first+i] for i in kept])
    return [made[i][0].entry(kind, door, when) for i in kept]


def in_the_way(d, made):
    """Which made boxes stand on the easiest way from an entry to each room, seat and control: index -> [places]."""
    d = {**d, "solids": [s for s in d["solids"] if s["kind"] not in MADE]}
    was, now = check.Walk(d), check.Walk({**d, "solids": d["solids"]+made})
    found = {}
    jump = [(np.array(l["foot"]), np.array(l["top"])) for l in d["ladders"]]
    jump += [(b, a) for a, b in jump]
    goals = [(r["name"], np.array(r["min"])*[.5, 1, .5]+np.array(r["max"])*[.5, 0, .5], 1.2) for r in d["rooms"]]
    goals += [(s["name"], np.array(s["pos"]), .9) for s in d["seats"]]+[(t["name"], np.array(t["pos"]), t["reach"]) for t in d["terms"]]
    boxes = [(np.array(s["pos"]), check.rotmat(s["quat"]), np.array(s["half"])+.03, np.linalg.norm(s["half"])+2.2) for s in made]
    body = np.array([(a*np.cos(t), y, a*np.sin(t)) for y in np.arange(was.STEP, was.TALL+.01, .1) for a in (0, .15, .3) for t in np.linspace(0, 6.28, 8)])
    for e in d["entries"]:
        was.run(e["pos"])
        by = {}
        for c in was.seen:
            by.setdefault(c[:2], []).append(c)
        cost, dist, prev, queue = {}, {}, {}, []
        def fee(c):
            if c not in cost:
                cost[c] = .01 if now.ok(*c) else 1
            return cost[c]
        def near(p):
            i, j = was.cell(p)
            return [c for a in range(-6, 7) for b in range(-6, 7) for c in by.get((i+a, j+b), ()) if abs(c[2]-p[1]) < .5]
        for c in near(e["pos"]):
            heapq.heappush(queue, (fee(c), c, None))
        while queue:
            q, c, p = heapq.heappop(queue)
            if c in dist:
                continue
            dist[c], prev[c] = q, p
            nxt = [n for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1)) for n in by.get((c[0]+a, c[1]+b), ()) if abs(n[2]-c[2]) <= was.STEP]
            x, z = was.lo[0]+c[0]*was.CELL, was.lo[2]+c[1]*was.CELL
            for a, b in jump:
                if math.dist((x, .6*c[2], z), (a[0], .6*a[1], a[2])) < .6:
                    nxt += near(b)
            for n in nxt:
                if n not in dist:
                    heapq.heappush(queue, (q+fee(n), n, c))
        cells = list(dist)
        at = np.array([(was.lo[0]+c[0]*was.CELL, c[2], was.lo[2]+c[1]*was.CELL) for c in cells]).reshape(-1, 3)
        far = np.array([dist[c] for c in cells])
        stuck = {}
        for name, p, reach in goals:
            v = at-p
            ok = np.flatnonzero((np.hypot(v[:, 0], v[:, 2]) < reach) & (v[:, 1] < .6) & (v[:, 1] > -2.1))
            c = cells[ok[np.argmin(far[ok])]] if len(ok) else None
            while c is not None:
                if fee(c) >= 1:
                    stuck.setdefault(c, set()).add(name)
                c = prev[c]
        for c, names in stuck.items():
            p = np.array([was.lo[0]+c[0]*was.CELL, c[2], was.lo[2]+c[1]*was.CELL])
            for i, (o, R, h, rad) in enumerate(boxes):
                if np.linalg.norm(p-o) < rad and np.any(np.all(np.abs((body+p-o)@R) <= h, 1)):
                    found.setdefault(i, set()).update(names)
    return found


def halves(s):
    """A box cut across its longest side."""
    h, k = np.array(s["half"], float), int(np.argmax(s["half"]))
    step = check.rotmat(s["quat"])[:, k]*h[k]/2
    h[k] /= 2
    return [{**s, "pos": [round(float(v), 3) for v in np.array(s["pos"])+step*i], "half": [round(float(v), 3) for v in h]} for i in (-1, 1)]


def clear_way(d, hand, made):
    """Trim boxes that shut someone out of a place they could reach before."""
    gone = 0.0
    for _ in range(16):
        found = in_the_way({**d, "solids": hand}, made)
        if not found:
            break
        keep = [s for i, s in enumerate(made) if i not in found]
        for i, names in found.items():
            s = made[i]
            if max(s["half"]) > .22:
                keep += halves(s)
            else:
                a = sorted(s["half"])
                gone += 4*a[1]*a[2]
                print("  gives way:", s["kind"], s["pos"], "for", len(names), sorted(names)[:2])
        made = keep
    print(f"  gave way: {gone:.1f} m2")
    return made


def bare(folder, far=.20, room=.30, cell=.18):
    """Places where a person would pass through something they can see: [(middle, m2)], doors shut, wheels down.
    far: metres from the nearest solid. room: smallest patch, m2, that lets a person in."""
    folder = os.path.abspath(folder)
    d = json.load(open(os.path.join(folder, os.path.basename(folder)+".json")))
    doors = {x["group"] for x in d["doors"]}
    skip = {m["part"] for m in d["motions"] if m["group"] in doors}
    parts = [(n, t) for stem in ("out_lod1", "in") for n, t in posed(folder, stem, {"gear": 1}).items()]
    ways = doorways(d)
    space = Space([t for _, t in parts], d["rooms"], cell=cell)
    pts = []
    for n, t in parts:
        if n not in skip:
            for p in pieces(t):
                if np.ptp(p.reshape(-1, 3), 0).max() >= SMALL*1.5:
                    q = samples(p, .2)
                    pts.append(q[space.shows(q)])
    p = np.concatenate(pts)
    k = np.floor((p-space.lo)/.2).astype(int)
    p = p[np.unique(k, axis=0, return_index=True)[1]]
    have = Cover([s for s in d["solids"] if not s["door"] or s["when"] == "shut"])
    block = np.floor((p-space.lo)/3).astype(int)
    _, b = np.unique(block, axis=0, return_inverse=True)
    order = np.argsort(b.ravel())
    gone = np.concatenate([p[g][have.far(p[g], 1) > far] for g in np.split(order, np.flatnonzero(np.diff(b.ravel()[order]))+1)])
    if len(gone) and len(ways):
        gone = gone[cKDTree(np.concatenate([w[0] for w in ways])).query(gone)[0] > .35]
    if not len(gone):
        return []
    grid = np.zeros(space.n//2+3, bool)
    at = np.floor((gone-space.lo)/(2*space.h)).astype(int)
    grid[tuple(at.T)] = True
    lab, _ = ndimage.label(grid, np.ones((3, 3, 3)))
    which = lab[tuple(at.T)]
    found = [([round(float(v), 1) for v in gone[which == i].mean(0)], round((which == i).sum()*.04, 2)) for i in np.unique(which)]
    return sorted([f for f in found if f[1] >= room], key=lambda f: -f[1])


def leaks(folder, ball=.25, cell=.1):
    """Rooms from which something as wide as a person's shoulders can get outside with every door shut."""
    folder = os.path.abspath(folder)
    d = json.load(open(os.path.join(folder, os.path.basename(folder)+".json")))
    boxes = [(np.array(s["pos"]), check.rotmat(s["quat"]), np.array(s["half"])) for s in d["solids"] if not s["door"] or s["when"] == "shut"]
    lo = np.min([r["min"] for r in d["rooms"]], 0)-2
    hi = np.max([r["max"] for r in d["rooms"]], 0)+2
    cell = max(cell, (np.prod(hi-lo)/6e7)**(1/3))
    n = np.ceil((hi-lo)/cell).astype(int)+1
    free = np.ones(n, bool)
    for p, R, h in boxes:
        r = np.abs(R)@h+ball
        a, b = np.maximum(np.floor((p-r-lo)/cell), 0).astype(int), np.minimum(np.ceil((p+r-lo)/cell)+1, n).astype(int)
        if np.any(a >= b):
            continue
        g = np.stack(np.meshgrid(*[lo[i]+cell*np.arange(a[i], b[i]) for i in range(3)], indexing="ij"), -1)
        free[tuple(slice(i, j) for i, j in zip(a, b))] &= (np.maximum(np.abs((g-p)@R)-h, 0)**2).sum(-1) > ball**2
    for k in range(3):                                         # all round the edge is outside
        for end in (0, -1):
            free[tuple(end if i == k else slice(None) for i in range(3))] = True
    lab, _ = ndimage.label(free)
    out, bad = lab[0, 0, 0], []
    for r in d["rooms"]:
        a, b = (np.array(r[k], float) for k in ("min", "max"))
        i, j = np.ceil((a-lo)/cell).astype(int), np.floor((b-lo)/cell).astype(int)+1
        at = np.argwhere(lab[tuple(slice(x, y) for x, y in zip(i, j))])+i
        if not len(at):
            continue
        mid = at[np.argmin(((lo+cell*at-(a+b)/2)**2).sum(1))]      # a room's box reaches past its walls, its middle does not
        if lab[tuple(mid)] == out:
            bad.append((r["name"], np.round(lo+cell*mid, 1).tolist()))
    return bad


def fill(folder):
    folder = os.path.abspath(folder)
    path = os.path.join(folder, os.path.basename(folder)+".json")
    d = json.load(open(path))
    hand = [s for s in d["solids"] if s["kind"] not in MADE]
    parts = {g: {m["part"] for m in d["motions"] if m["group"] == g} for g in {m["group"] for m in d["motions"]}}
    doors = {x["group"] for x in d["doors"]}
    outer = {x["group"] for x in d["doors"] if "outside" in x["joins"]}
    skip = set().union(*(parts[g] for g in doors if g in parts)) if doors else set()
    always = [s for s in hand if not s["door"]]
    have = Cover(always)
    new = []
    down = {"gear": 1}
    out = posed(folder, "out_lod1", down)
    inside = posed(folder, "in", down)
    ways = doorways(d)
    space = Space([*out.values(), *inside.values()], d["rooms"], ways)
    new += cover([t for n, t in out.items() if n not in skip], OUT, have, space, "hull", close=.12)
    new += cover([t for n, t in inside.items() if n not in skip], IN, have, space, "fitting")
    for g in sorted(outer & set(parts)):
        there = Cover(always+new+[s for s in hand if s["door"] == g and s["when"] == "open"])
        both = {**posed(folder, "in", {**down, g: 1}), **posed(folder, "out_lod1", {**down, g: 1})}
        air = Space([*out.values(), *both.values()], d["rooms"], ways)
        new += cover([t for n, t in both.items() if n in parts[g]], IN, there, air, "leaf", g, "open", close=.16)
        there = Cover(always+new+[s for s in hand if s["door"] == g and s["when"] == "shut"])
        new += cover([t for n, t in {**inside, **out}.items() if n in parts[g]], OUT, there, space.plain(), "leaf", g, "shut", close=.16)
    new = clear_way(d, hand, new)
    d["solids"] = hand+new
    with open(path, "w") as f:
        f.write(_tidy(d))
    print("  cell", round(space.h, 2))
    return {k: sum(s["kind"] == k for s in new) for k in MADE}


if __name__ == "__main__":
    here = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "client", "assets", "ships")
    for ship in sys.argv[1:]:
        print(ship, fill(os.path.join(here, ship)))
