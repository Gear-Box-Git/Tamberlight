"""Finds what a careful player would notice, by looking at the shapes themselves:

    python -m art.places.faults corrin_hangar

  floor     places to stand where no floor is drawn under your feet
  cracks    lines of sight from inside a closed room out into the open
  leaks     ways for sunlight to get in between walls
  loose     parts of a prop that touch nothing else of it
  floating  props that hang above the floor, or stand off the wall they belong against
  through   props that pass through one another
  hollow    props drawn where nothing solid is
  open      pipes and rails that end in the air without a cap, so that you look into them
  hidden    screens whose writing cannot be read from in front of them
"""
import importlib
import importlib.util
import sys

import numpy as np
from embreex import rtcore_scene
from embreex.mesh_construction import TriangleMesh
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

from .check import CELL, OPENS, walk
from .kit.drift import _sites
from .kit.materials import MATERIALS
from .kit.mesh import Mesh, open_rings, ry

EPS = 0.004        # metres: parts this close count as touching
PROPS = ("pr_", "fl_", "hg_worklight", "hg_hose_reel", "hg_engine", "hg_stand")
WALLED = {"pr_locker", "fl_kitchen", "fl_seat", "fl_bed", "fl_wardrobe", "fl_gunwall", "fl_trophies"}  # their backs are at the least z
HUNG = {"fl_trophies"}               # fixed to a wall, not standing
SOFT = {"pr_cone"}                   # light enough to walk into
GLASS = [n for n, m in MATERIALS.items() if "alpha" in m]
DOUBLE = [n for n, m in MATERIALS.items() if m.get("double") or m.get("cut")]


class Shapes:
    """Triangles that rays can be shot at. Each has a part number; material tells glass and two-sided ones."""

    def __init__(self):
        self.tris, self.nrm, self.part, self.glass, self.double, self.heap = [], [], [], [], [], []

    def add(self, mesh, m=np.eye(3), at=(0, 0, 0), part=0):
        m = np.asarray(m, float)
        inv = np.linalg.inv(m).T
        for mat, ps in mesh.parts.items():
            for p, n, _, _, i in ps:
                self.tris.append(p[i] @ m.T + at)
                self.nrm.append(n[i].sum(1) @ inv.T)
                k = len(i)
                self.part.append(np.full(k, part) if np.isscalar(part) else part)
                self.glass.append(np.full(k, mat in GLASS))
                self.double.append(np.full(k, mat in DOUBLE or mat == "work_boot"))
                self.heap.append(np.full(k, mat.startswith(("hill_", "blown_"))))
        return self

    def done(self):
        t = np.concatenate(self.tris)
        n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
        keep = np.linalg.norm(n, axis=1) > 1e-12
        n = np.where((n * np.concatenate(self.nrm)).sum(1, keepdims=True) < 0, -n, n)  # the way it faces, as the exporter decides it
        self.t, self.n = t[keep], n[keep] / np.linalg.norm(n[keep], axis=1, keepdims=True)
        self.part, self.glass, self.double, self.heap = (np.concatenate(x)[keep] for x in (self.part, self.glass, self.double, self.heap))
        _, same = np.unique(np.sort(np.round(self.t * 1e4).astype(int).view("i8,i8,i8")[..., 0], axis=1), axis=0, return_inverse=True)
        turned = np.zeros((2, same.max() + 1), bool)  # one triangle laid on another that faces the other way is seen from both sides
        up = (self.n * (1.0, 1.7, 2.9)).sum(1) > 0
        turned[up.astype(int), same.ravel()] = True
        self.double |= turned.all(0)[same.ravel()]
        self.scene = rtcore_scene.EmbreeScene()
        TriangleMesh(self.scene, self.t.astype(np.float32))
        return self

    def shoot(self, o, d, far, stop, most=12):
        """First triangle on each ray that `stop(triangles, ray numbers)` accepts: (distance, triangle or -1)."""
        o, d = np.asarray(o, float), np.asarray(d, float)
        far = np.broadcast_to(np.asarray(far, float), len(o))
        dist, hit = np.full(len(o), np.inf), np.full(len(o), -1)
        go, start = np.arange(len(o)), np.zeros(len(o))
        for _ in range(most):
            if not len(go):
                break
            r = self.scene.run((o[go] + d[go] * start[go, None]).astype(np.float32), d[go].astype(np.float32), output=True)
            k, t = r["primID"], start[go] + r["tfar"]
            ok = (k >= 0) & (t <= far[go])
            go, k, t = go[ok], k[ok], t[ok]
            yes = stop(k, go)
            dist[go[yes]], hit[go[yes]] = t[yes], k[yes]
            go = go[~yes]
            start[go] = t[~yes] + 2e-4
        return dist, hit


def scene(place, hull=False):
    """Everything drawn, with doors shut and lifts down. `hull` adds the outside skin and the ground outside."""
    s = Shapes()
    at = "art.places.sites."
    site = place.name if importlib.util.find_spec(at + place.name) else "patchwork_" + place.name
    for lo, hi in getattr(importlib.import_module(at + site), "WAYS_OUT", ()):  # ways out that are meant count as glass
        q = Mesh().slab("glass", lo[0], hi[0], lo[1], hi[1], lo[2], hi[2], bevel=0)
        s.add(q)
    keep = ("", "hull", "standin_terrain") if hull else ("",)
    moves = {p["name"]: p for p in place.points if p["moves"]}
    for name, mesh in place.own.items():
        if place.parent[name] in keep:
            p = moves.get(name)
            s.add(mesh, ry(p["yaw"]) if p else np.eye(3), p["origin"] if p else np.zeros(3))
    for (_, piece, group), items in place.inst.items():
        if group in keep:
            for m, at, _ in items:
                s.add(place._find(piece)[1], m, at)
    for name, p in moves.items():  # a lift's platform is drawn where it goes as well as where it starts
        if p["kind"] == "lift" and place.parent[name] in keep:
            s.add(place.own[name], ry(p["yaw"]), p["origin"] + np.asarray(p["travel"], float))
    return s.done()


def _spots(points, size, most=40):
    """Up to `most` lines saying where the faults are, grouped so that one long crack is one line."""
    seen = {}
    for p in np.asarray(points, float).reshape(-1, 3):
        seen.setdefault(tuple(np.round(p / size).astype(int)), []).append(p)
    out = sorted((v for v in seen.values() if len(v) > 1), key=len, reverse=True)  # one lone ray is one that slipped between two triangles
    return ["(%.2f, %.2f, %.2f) x%d" % (*np.mean(v, 0), len(v)) for v in out[:most]]


def _sphere(n):
    i = np.arange(n) + 0.5
    z, a = 1 - 2 * i / n, np.pi * (1 + 5 ** 0.5) * i
    r = np.sqrt(1 - z * z)
    return np.column_stack([r * np.cos(a), z, r * np.sin(a)])


def floor(place, s, stood, pitch=0.05, gap=0.06):
    """Under every place to stand, something must be drawn within `gap` of where the feet are.
    On rock and heaps, which are made solid with flat pieces, eight times as far will do, above or below: a hilltop cannot be followed closer."""
    c = np.array([(x * CELL, y, z * CELL) for (x, z), y in stood])
    n = int(round(CELL / pitch))
    off = (np.arange(n) + 0.5) * pitch - CELL / 2
    o = (c[:, None] + np.array([(a, 0.0, b) for a in off for b in off])).reshape(-1, 3)
    o[:, 0] += 0.0007
    o = o[np.argsort(o[:, 0])]  # so that each box need only look at a slice
    up = 0.35
    top = o + (0, up, 0)
    solid, under = np.zeros((2, len(o)), bool)  # cells reach a little past an edge: only look where there is something to stand on
    boxes = list(place.colliders) + [(np.asarray(b[0]) + p["travel"], *b[1:]) for p in place.points if p["kind"] == "lift" for b in place.colliders if b[3] == p["name"]]
    for c, h, r, _ in boxes:
        reach = np.abs(r) @ h + 0.1
        i, j = np.searchsorted(o[:, 0], (c[0] - reach[0], c[0] + reach[0]))
        near = i + np.flatnonzero((np.abs(o[i:j] - c) < reach).all(1))
        under[near] |= (np.abs((o[near] + (0, 0.05, 0) - c) @ r) < np.asarray(h)).all(1)       # feet end up on top of this one instead
        solid[near] |= (np.abs((o[near] - (0, 0.04, 0) - c) @ r) < np.asarray(h)).all(1)
    low = -_sites().get(place.name, (0, 99))[1]       # where an outpost's sand runs out, the land takes over
    solid &= (o[:, 1] > low + 0.02) & ~under
    o, top = o[solid], top[solid]
    dist, hit = s.shoot(top, np.tile([0, -1.0, 0], (len(o), 1)), 0.35 + 8 * gap, lambda k, r: np.where(s.double[k], abs(s.n[k, 1]), s.n[k, 1]) > 0.2)
    bad = (hit < 0) | (dist > up + gap) & ~s.heap[hit]
    k = np.flatnonzero(bad)         # up a slope, what counts is how far off the slope is, not how far down
    d, h = s.shoot(o[k] + (0, 8 * gap + 0.12, 0), np.tile([0, -1.0, 0], (len(k), 1)), 2.0, lambda k, r: s.heap[k] & (s.n[k, 1] > 0.2))
    bad[k[(h >= 0) & (np.abs(d - 8 * gap - 0.12) * s.n[h, 1] < 8 * gap)]] = False
    k = np.flatnonzero(bad)         # and a lip along the edge of a heap counts once it is as wide as a boot is long
    lip = np.zeros(len(o), bool)
    for side in ((0, 0), (0.4, 0), (-0.4, 0), (0, 0.4), (0, -0.4)):
        _, h = s.shoot(o[k] + (side[0], 1.5, side[1]), np.tile([0, -1.0, 0], (len(k), 1)), 4.0, lambda k, r: s.n[k, 1] > 0.05)
        lip[k] |= (h >= 0) & s.heap[h]
    if lip.any():
        _, cell, many = np.unique(np.round(o[lip] / 0.5).astype(int), axis=0, return_inverse=True, return_counts=True)
        bad[np.flatnonzero(lip)[many[cell.ravel()] < 0.5 * (0.5 / pitch) ** 2]] = False
    return _spots(o[bad], 0.5)


def eyes(stood, n=50, seed=3):
    c = np.array([(x * CELL, y, z * CELL) for (x, z), y in stood])
    pick = c[np.random.default_rng(seed).permutation(len(c))[:n]]
    return pick + np.column_stack([0 * pick[:, 0], np.tile([1.62, 0.9, 1.62, 2.0], n)[:len(pick)], 0 * pick[:, 0]])


def across(at):
    """How far sight has to reach to cross the largest room, going by where people stand in it."""
    return max(130.0, 1.5 * float(np.linalg.norm(np.ptp(at, axis=0))))


def cracks(s, at, rays=60000):
    """Lines of sight that leave the room without going through glass. A surface seen from behind isn't drawn, so it hides nothing."""
    d, far = _sphere(rays), across(at)
    out = []
    for i, e in enumerate(at):
        turn = d @ ry(137.5 * i).T  # so that no two eyes look along the same lines
        dist, hit = s.shoot(np.tile(e, (rays, 1)), turn, far, lambda k, r: s.double[k] | s.glass[k] | ((s.n[k] * turn[r]).sum(1) < 0))
        lost = np.flatnonzero(hit < 0)
        if len(lost):  # say where: the last surface passed from behind, or else how far along the room ends
            last, _ = s.shoot(np.tile(e, (len(lost), 1)), turn[lost], far, lambda k, r: np.ones(len(k), bool))
            out.append(e + turn[lost] * np.where(np.isfinite(last), last, 10.0)[:, None])
    return _spots(np.concatenate(out), 0.6) if out else []


def leaks(s, at, rays=60000):
    """Light comes in from outside and is stopped only by surfaces that face it. Glass lets it in, and that is meant."""
    d, far = _sphere(rays), across(at)
    out = []
    for i, e in enumerate(at):
        turn = d @ ry(97.3 * i).T
        dist, hit = s.shoot(np.tile(e, (rays, 1)), turn, far, lambda k, r: s.double[k] | s.glass[k] | ((s.n[k] * turn[r]).sum(1) > 0))
        lost = np.flatnonzero(hit < 0)
        if len(lost):
            first, _ = s.shoot(np.tile(e, (len(lost), 1)), turn[lost], far, lambda k, r: np.ones(len(k), bool))
            out.append(e + turn[lost] * np.where(np.isfinite(first), first, 10.0)[:, None])
    return _spots(np.concatenate(out), 1.0) if out else []


def parts(mesh):
    """Splits a mesh into shapes joined at their corners: (n, 3, 3) triangles, their facing, and a part number for each."""
    s = Shapes().add(mesh)
    t, nr = np.concatenate(s.tris), np.concatenate(s.nrm)
    p = t.reshape(-1, 3)
    _, v = np.unique(np.round(p * 2e4).astype(int), axis=0, return_inverse=True)
    v = v.reshape(-1, 3)
    n = v.max() + 1
    _, lab = connected_components(coo_matrix((np.ones(2 * len(v)), (np.r_[v[:, 0], v[:, 1]], np.r_[v[:, 1], v[:, 2]])), (n, n)), False)
    return t, nr, lab[v[:, 0]]


def loose(mesh, walled=False):
    """Parts that neither touch nor cross the rest, as middles and sizes. The biggest joined lot is the prop itself.
    What is `walled` may also be fixed to the wall at its back."""
    t, nr, lab = parts(mesh)
    s = Shapes()
    s.tris, s.nrm, s.part = [t], [nr], [lab]
    s.glass = s.double = s.heap = [np.zeros(len(t), bool)]
    s.done()
    e = np.concatenate([s.t[:, [0, 1]], s.t[:, [1, 2]], s.t[:, [2, 0]]])
    own = np.tile(s.part, 3)
    d = e[:, 1] - e[:, 0]
    ln = np.linalg.norm(d, axis=1)
    ok = ln > 1e-6
    e, d, ln, own = e[ok], d[ok] / ln[ok, None], ln[ok], own[ok]
    mid = np.concatenate([s.t.mean(1), s.t[:, 0], s.t[:, 1], s.t[:, 2]])  # and straight out of and into each face, for flat contact
    nn, m = np.tile(s.n, (4, 1)), np.tile(s.part, 4)
    o = np.concatenate([e[:, 0] - d * EPS, mid - nn * EPS])
    d, far, own = np.concatenate([d, nn]), np.concatenate([ln + 2 * EPS, np.full(len(mid), 2 * EPS)]), np.concatenate([own, m])
    met = []

    def note(k, r):  # every part along the way counts, so go on to the end
        far_off = s.part[k] != own[r]
        met.append(np.unique(np.column_stack([own[r][far_off], s.part[k][far_off]]), axis=0))
        return np.zeros(len(k), bool)
    s.shoot(o, d, far, note, 60)
    pairs = np.concatenate(met)
    c = s.t.reshape(-1, 3)  # corners that meet corners
    near = cKDTree(c).query_pairs(EPS / 2, output_type="ndarray") if len(c) < 60000 else np.zeros((0, 2), int)
    cp = np.repeat(s.part, 3)
    pairs = np.concatenate([pairs, cp[near]])
    n = lab.max() + 1
    _, g = connected_components(coo_matrix((np.ones(len(pairs)), (pairs[:, 0], pairs[:, 1])), (n, n)), False)
    g = g[s.part]
    area = np.linalg.norm(np.cross(s.t[:, 1] - s.t[:, 0], s.t[:, 2] - s.t[:, 0]), axis=1)
    main = np.argmax(np.bincount(g, area))
    out = []
    for k in np.unique(g):
        if k != main:
            q = s.t[g == k].reshape(-1, 3)
            if walled and q[:, 2].min() < c[:, 2].min() + 0.02:
                continue
            out.append("part at (%.3f, %.3f, %.3f), %.3f x %.3f x %.3f" % (*((q.min(0) + q.max(0)) / 2), *(q.max(0) - q.min(0))))
    return out


def props(place):
    for (_, piece, group), items in place.inst.items():
        if piece.startswith(PROPS) and not group:
            for m, at, _ in items:
                yield piece, m, np.asarray(at, float), place._find(piece)[1]


def points_of(mesh):
    return np.concatenate([p for ps in mesh.parts.values() for p, *_ in ps])


def _nudge(p):
    """Straight up from a corner a ray would run along the sides that meet there, so step a hair aside."""
    return p + np.random.default_rng(1).uniform(-0.0012, 0.0012, p.shape) * (1, 0, 1)


def floating(place):
    """Something must be close under each standing prop, and close behind each one that belongs against a wall."""
    s = Shapes()
    named = list(props(place))
    for i, (piece, m, at, mesh) in enumerate(named):
        s.add(mesh, m, at + (0, 0.0006, 0), i + 1)  # a hair up, or its underside and the floor would be one hit
    moves = {p["name"]: p for p in place.points if p["moves"]}
    for name, mesh in place.own.items():
        if place.parent[name] in ("", "standin_terrain"):
            p = moves.get(name)
            s.add(mesh, ry(p["yaw"]) if p else np.eye(3), p["origin"] if p else np.zeros(3), 0)
    for (_, piece, group), items in place.inst.items():
        if not group and not piece.startswith(PROPS):
            for m, at, _ in items:
                s.add(place._find(piece)[1], m, at, 0)
    if not named:
        return []
    s.done()
    out = []
    for i, (piece, m, at, mesh) in enumerate(named):
        p = points_of(mesh)
        q = p @ m.T + at
        if piece not in HUNG:
            feet = q[q[:, 1] < q[:, 1].min() + 0.012]
            dist, _ = s.shoot(_nudge(feet) + (0, 0.15, 0), np.tile([0, -1.0, 0], (len(feet), 1)), 1.0, lambda k, r: (s.part[k] != i + 1) & (s.n[k, 1] > 0.5), 40)
            gap = np.where(np.isfinite(dist), dist - 0.15, 1.0)  # below zero is sunk in, which nobody sees
            if (gap > 0.03).mean() > 0.5:  # corners may hang over the edge of a crate below, as long as its middle is held up
                low, high = p.min(0) * 0.8 + p.mean(0) * 0.2, p.max(0) * 0.8 + p.mean(0) * 0.2
                grid = np.array([(x, p[:, 1].min() + 0.15, z) for x in np.linspace(low[0], high[0], 6) for z in np.linspace(low[2], high[2], 6)]) @ m.T + at
                dist, _ = s.shoot(_nudge(grid), np.tile([0, -1.0, 0], (len(grid), 1)), 1.0, lambda k, r: (s.part[k] != i + 1) & (s.n[k, 1] > 0.5), 40)
                under = np.where(np.isfinite(dist), dist - 0.15, 1.0)
                if (under < 0.03).mean() > 0.4:
                    continue
                if (under < 0.06).mean() > 0.4:
                    gap = under[under < 0.06]
                out.append(f"{piece} at {np.round(at, 2)}: feet {np.median(gap):.3f} m above what is under them")
        if piece in WALLED:
            pick = p[:, 2] < p[:, 2].min() + 0.012
            back = (p[pick] * (0.98, 0.98, 1) + (0, 0.01, 0) + np.random.default_rng(1).uniform(-0.002, 0.002, (pick.sum(), 3)) * (1, 1, 0)) @ m.T + at
            d = m @ np.array([0, 0, -1.0])
            dist, _ = s.shoot(back - d * 0.05, np.tile(d / np.linalg.norm(d), (len(back), 1)), 1.0, lambda k, r: s.part[k] != i + 1, 40)
            gap = np.median(np.where(np.isfinite(dist), dist - 0.05, 1.0))
            if gap > 0.05:
                out.append(f"{piece} at {np.round(at, 2)}: its back stands {gap:.3f} m off the wall")
    return out


def crosses(tris, lo, hi):
    """Which of these triangles have any part inside a box."""
    c, h = (lo + hi) / 2, (hi - lo) / 2
    t = tris - c
    hit = ((t.min(1) < h) & (t.max(1) > -h)).all(1)
    t = t[hit]
    e = np.stack([t[:, 1] - t[:, 0], t[:, 2] - t[:, 1], t[:, 0] - t[:, 2]], 1)
    ways = [np.cross(e[:, 0], e[:, 1])] + [np.cross(e[:, k], a) for k in range(3) for a in np.eye(3)]
    keep = np.ones(len(t), bool)
    for w in ways:  # apart if there is a way to look at them in which they do not overlap
        d, r = np.einsum("nij,nj->ni", t, w), np.abs(w) @ h
        keep &= (d.min(1) <= r) & (d.max(1) >= -r)
    hit[hit] = keep
    return hit


def through(place, deep=0.03):
    """Pairs of props where an edge of one goes into the other by more than `deep` at both ends."""
    s = Shapes()
    named = list(props(place)) + [("stair", m, np.asarray(at, float), place._find(k[1])[1]) for k, v in place.inst.items() if "stair" in k[1] for m, at, _ in v]
    if not named:
        return []
    for i, (_, m, at, mesh) in enumerate(named):
        s.add(mesh, m, at, i)
    s.done()
    e = np.concatenate([s.t[:, [0, 1]], s.t[:, [1, 2]], s.t[:, [2, 0]]])
    own = np.tile(s.part, 3)
    d = e[:, 1] - e[:, 0]
    ln = np.linalg.norm(d, axis=1)
    ok = ln > 2.5 * deep
    e, d, ln, own = e[ok], d[ok] / ln[ok, None], ln[ok], own[ok]
    dist, hit = s.shoot(e[:, 0] + d * deep, d, ln - 2 * deep, lambda k, r: s.part[k] != own[r], 30)
    got = hit >= 0
    pairs = {tuple(sorted(p)): (e[got][j, 0] + d[got][j] * dist[got][j]) for j, p in enumerate(zip(own[got], s.part[hit[got]]))}
    return [f"{named[a][0]} at {np.round(named[a][2], 2)} and {named[b][0]} at {np.round(named[b][2], 2)}, near {np.round(w, 2)}" for (a, b), w in pairs.items()]


def hollow(place):
    """Props you would expect to bump into: most of what is drawn between knee and head must be in or close to a solid box."""
    out, done = [], set()
    for piece, _, _, mesh in props(place):
        if piece in done or piece in SOFT:
            continue
        done.add(piece)
        t, nr, _ = parts(mesh)
        area = np.linalg.norm(np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]), axis=1)
        c = t.mean(1)
        low = 0.0 if piece in HUNG else 0.25
        ok = (c[:, 1] > low) & (c[:, 1] < 1.8)
        if not ok.any() or np.ptp(c, 0).max() < 0.4:
            continue
        cov = np.zeros(ok.sum(), bool)
        for at, half, r in mesh.col:
            cov |= (np.abs((c[ok] - at) @ r) < half + 0.12).all(1)
        k = (area[ok] * cov).sum() / area[ok].sum()
        if k < 0.7:
            out.append(f"{piece}: only {k:.0%} of it is solid")
    return out


def open_ends(s, clear=0.12):
    """Rings of edges with nothing beyond them: the ends of pipes made without caps. Fine inside a post, not in the air."""
    ends, out = [], []
    for _, c, way in open_rings(s.t, s.double):
        ends.append(c)
        out.append(way)
    if not ends:
        return np.zeros((0, 3))
    ends, out = np.array(ends), np.array(out)
    near = cKDTree(ends).query_pairs(0.004, output_type="ndarray")
    joined = near[(out[near[:, 0]] * out[near[:, 1]]).sum(1) < -0.9].ravel()  # one length of a pipe goes on where another ends
    alone = np.setdiff1d(np.arange(len(ends)), joined)
    if not len(alone):
        return np.zeros((0, 3))
    ends, out = ends[alone], out[alone]
    look = _sphere(120)
    o, d = np.repeat(ends + out * 0.002, 120, 0), np.tile(look, (len(ends), 1))
    front = (d * np.repeat(out, 120, 0)).sum(1) > 0.35
    far, hit = s.shoot(o, d, 1.0, lambda k, i: np.ones(len(k), bool), most=1)
    within = (hit >= 0) & ((s.n[hit] * d).sum(1) > 0) & ~s.double[hit]  # it sees the back of a wall, so it is shut up inside something
    seen = (front & (far > clear) & ~within).reshape(-1, 120).sum(1) / front.reshape(-1, 120).sum(1)
    ends, out = ends[seen > 0.3], out[seen > 0.3]
    # Looking in, a lid or the bottom of a bowl faces you. The inside of a pipe faces away, and is not drawn.
    side = np.cross(out, np.where(np.abs(out[:, :1]) < 0.7, (1.0, 0, 0), (0, 1.0, 0)))
    side /= np.linalg.norm(side, axis=1, keepdims=True)
    empty = np.zeros(len(ends), int)
    for tilt in (side, -side, np.cross(out, side), -np.cross(out, side)):
        d = 0.35 * tilt - out
        d /= np.linalg.norm(d, axis=1, keepdims=True)
        _, hit = s.shoot(ends - d * 0.004, d, 1.0, lambda k, i: np.ones(len(k), bool), most=1)
        empty += (hit < 0) | (((s.n[hit] * d).sum(1) > 0) & ~s.double[hit])
    return ends[empty >= 3]


def hidden(place, s, eye=0.9, enough=0.97):
    """Standing screens that something covers for someone standing before the middle of them."""
    out = []
    for (_, piece, group), items in place.inst.items():
        words = [q for mat, q in place._find(piece)[1].parts.items() if mat in ("screen_ink", "screen_mark")]
        if group or not words or not (piece.startswith(PROPS) or piece in OPENS):
            continue
        t = np.concatenate([p[i] for q in words for p, _, _, _, i in q])
        n = np.concatenate([nn[i].mean(1) for q in words for _, nn, _, _, i in q])
        for m, at, _ in items:
            c = t.mean(1) @ np.asarray(m).T + at
            way = (n @ np.asarray(m).T).mean(0)
            if np.linalg.norm(way) < 0.7:  # writing that faces every way is on a tool, not a screen
                continue
            way /= np.linalg.norm(way)
            to = c.mean(0) + way * eye - c
            far = np.linalg.norm(to, axis=1)
            hit, _ = s.shoot(c + way * 0.004, to / far[:, None], far, lambda k, i: ~s.glass[k], most=4)
            if np.isinf(hit).mean() < enough:
                out.append("%s at (%.2f, %.2f, %.2f): %d%% can be read" % (piece, *at, 100 * np.isinf(hit).mean()))
    return out


def _outdoors(place):
    """Says whether a standing spot is beyond a leaf of the ship's door, which is shut. The leaves stand one behind another, and the room's box takes in them all."""
    leaves = []
    for c, h, r, point in place.colliders:
        c, h, r = np.asarray(c, float), np.asarray(h, float), np.asarray(r)
        if (point or "").startswith("door_main") and h[2] < h[0] and h[2] < h[1]:
            leaves.append((c, h, r, (-c @ r)[2]))  # last, which side of it the place's own middle is

    def beyond(spot):
        at = np.array([spot[0][0] * CELL, spot[1] + 1.0, spot[0][1] * CELL])
        for c, h, r, middle in leaves:
            here = (at - c) @ r
            if here[2] * middle < 0 and abs(here[0]) < h[0] and abs(here[1]) < h[1]:
                return True
        return False
    return beyond


def unread(place, s, floors=(0.0,), enough=0.97):
    """Hanging signs with a post or a beam before their words, for somebody walking up to them along the middle of the way."""
    out = []
    for at, q, w, h in place.signs:
        a, b = (v.ravel() for v in np.meshgrid(np.linspace(-w / 2, w / 2, 24), np.linspace(-h / 2, h / 2, 5)))
        c = at + np.stack([a, b, np.full(len(a), 0.04)], 1) @ q.T
        floor = max(y for y in floors if y < at[1])
        for off in (3.6, 5.0, 6.5):
            eye = at + q @ np.array([0, 0, off])
            eye[1] = floor + 1.65
            to = eye - c
            far = np.linalg.norm(to, axis=1)
            seen = np.isinf(s.shoot(c, to / far[:, None], far, lambda k, i: ~s.glass[k], most=4)[0]).mean()
            if seen < enough:
                out.append("sign at (%.2f, %.2f, %.2f): %d%% can be read from %.1f m" % (*at, 100 * seen, off))
    return out


def look(name, closed=True):
    place = importlib.import_module(f"art.places.sites.{name}").build()
    stood = set()
    walk(name, verbose=False, stood=stood)
    stood = sorted(stood)
    s, whole = scene(place), scene(place, hull=True)
    # A person's eye is never inside a solid thing, so standing spots serve as eyes. Outdoor places have no walls to see past.
    inside = [q for q in stood if any((np.abs(np.array([q[0][0] * CELL, q[1] + 1.0, q[0][1] * CELL]) - c) < h - 0.6).all() for _, kind, c, h, _ in place.volumes if kind == "interior")]
    beyond = _outdoors(place)
    inside = [q for q in inside if not beyond(q)]
    out = {"floor": floor(place, whole, stood)}
    if closed and inside:
        at = eyes(inside)
        out["cracks"] = cracks(s, at)
        if not getattr(importlib.import_module(f"art.places.sites.{name}"), "SUNLESS", False):
            out["leaks"] = leaks(whole, at)
    out["loose"] = [f"{piece}: {x}" for piece, mesh in {p: q for p, _, _, q in props(place)}.items() for x in loose(mesh, piece in WALLED)]
    out["open"] = _spots(np.repeat(open_ends(s), 2, 0), 0.02)
    out["hidden"] = hidden(place, s)
    out["floating"], out["through"], out["hollow"] = floating(place), through(place), hollow(place)
    return out


if __name__ == "__main__":
    bad = 0
    for n in sys.argv[1:]:
        for kind, lines in look(n).items():
            print(f"{n} {kind}: {len(lines)}")
            for x in lines[:40]:
                print("   ", x)
            bad += len(lines)
    sys.exit(bad > 0)
