"""Moving parts that pass through something on their way. Used by checks.py as `moves`.

Every door, hatch, ramp, drawer, panel and leg is put in 13 poses, just as the game puts it (client/ships/ship_model.gd,
client/places/place.gd). Lines through the inside of the part are followed in each pose: one that meets anything else is a crossing.
Left out: crossings that are there in the modelled pose, near the hinge, less than DEEP into the thing, hidden from view,
and a sliding door that goes into the end of its own wall.
"""
import json
import re
import struct

import numpy as np

DEEP = .04
JOINT = .15          # parts of one mechanism share pins and elbows
POSES = 13
HINGE = .10
FREE = re.compile("stick|lever|switch|turret|throttle|pedal|hoist|crane|fuse|yoke|wheel|spoiler|elev|aileron|knob|valve")
BOTH = re.compile("flap_|rudder_")            # these turn both ways from where they rest (client/ships/ship_data.gd, is_signed)
WALL = re.compile("wall|frame|jamb|pocket|door|gate|portal|shell|facade|front")


def turn(axis, by):
    x, y, z = np.asarray(axis, float) / np.linalg.norm(axis)
    c, s = np.cos(by), np.sin(by)
    k = np.array([[0, -z, y], [z, 0, -x], [-y, x, 0]])
    return np.eye(3) + s * k + (1 - c) * k @ k


class Body:
    """One moving part: its triangles as modelled, and pose(v) = (turn, shift) from there."""

    def __init__(self, name, group, own, pose, above=(), slides=None, hinges=()):
        self.name, self.group, self.own, self.pose = name, group, own, pose
        self.above, self.slides, self.hinges = above, slides, hinges


def nodes(path):
    b = path.read_bytes()
    g = json.loads(b[20:20 + struct.unpack("<I", b[12:16])[0]])
    up = {c: i for i, n in enumerate(g["nodes"]) for c in n.get("children", ())}
    return {n["name"]: (np.array(n.get("translation", (0, 0, 0)), float), g["nodes"][up[i]].get("name") if i in up else None) for i, n in enumerate(g["nodes"]) if "name" in n}


def ship_bodies(s, tree, free=FREE):
    """tree: {"out:" or "": nodes(...)}. free: parts to leave out."""
    motions = {}
    for m in s.data.get("motions", []):
        motions.setdefault(m["part"], []).append(m)
    names = s.names.astype(str)
    out = []
    for pre, t in tree.items():
        def chain(n):
            c = []
            while n in t:
                c.append(n)
                n = t[n][1]
            return c
        root = {n: sum((t[c][0] for c in chain(n)), np.zeros(3)) for n in t}
        for n in t:
            up = chain(n)
            by = [c for c in up if c in motions]
            if not by or free.search(n) or not (names == pre + n).any():
                continue
            for group in {m["group"] for c in by for m in motions[c]}:
                if free.search(group):
                    continue

                def pose(v, up=up, group=group, root=root):
                    R, p = np.eye(3), np.zeros(3)
                    for c in up:                                               # from the part itself up to the ship
                        q, at = np.eye(3), np.zeros(3)
                        for m in motions.get(c, []):
                            if m["group"] != group:
                                continue
                            k = m["amount"] * (np.clip((v - m["start"]) / (m["end"] - m["start"]), -1 if BOTH.match(group) else 0, 1) - m["rest"])
                            if m["kind"] == "turn":
                                q = q @ turn(m["axis"], k)
                            else:
                                at = at + np.array(m["axis"]) / np.linalg.norm(m["axis"]) * k
                        o = root[c]
                        R, p = q @ R, q @ p + o - q @ o + at                   # about its own middle, all in ship axes
                    return R, p
                mine = [m for c in by for m in motions[c] if m["group"] == group]
                slide = np.array(mine[0]["axis"]) if all(m["kind"] == "slide" for m in mine) and len({str(m["axis"]) for m in mine}) == 1 else None
                hinge = [(root[c], np.array(m["axis"], float)) for c in up for m in motions.get(c, []) if m["group"] == group and m["kind"] == "turn"]
                out.append(Body(pre + n, group, np.flatnonzero(names == pre + n), pose, {pre + c for c in up[1:]}, slide, hinge))
    return out


def place_bodies(s):
    names = np.array([x.split("@")[0] for x in s.names.astype(str)])
    out = []
    for q in s.data.get("points", []):
        own = np.flatnonzero(names == "own:" + q["name"])
        if not q["moves"] or not len(own):
            continue
        o, go, a = np.array(q["origin"], float), np.array(q["travel"], float), np.radians(q["turn"])

        def pose(v, o=o, go=go, a=a):
            R = turn((0, 1, 0), a * v)
            return R, o - R @ o + go * v
        out.append(Body("own:" + q["name"], q["name"], own, pose, (), None if a or not go.any() else go / np.linalg.norm(go), [(o, np.array([0, 1.0, 0]))] if a else []))
    return out


def lines(s, body, most=2600):
    """Straight lines that stay inside a part: from corner to corner of one piece."""
    rng = np.random.default_rng(4)
    size = s.hi[body.own] - s.lo[body.own]
    big = body.own[np.argsort(-size.max(1))][:80]
    big = big[(s.hi[big] - s.lo[big]).max(1) > .08]
    if not len(big):
        return np.zeros((0, 3)), np.zeros((0, 3))
    w = s.skin[big] ** .5
    A, B, I = [], [], []
    for i, n in zip(big, np.maximum(30, most * w / w.sum()).astype(int)):
        p = s.points(i)
        a, b = p[rng.integers(0, len(p), 3 * n)], p[rng.integers(0, len(p), 3 * n)]
        g = np.linalg.norm(b - a, axis=1) > .06
        m = (s.lo[i] + s.hi[i]) / 2                                            # a hair inside, so faces that touch do not count
        A.append((a + (m - a) * .004)[g]); B.append((b + (m - b) * .004)[g]); I.append(np.full(g.sum(), i))
    A, B, I = np.concatenate(A), np.concatenate(B), np.concatenate(I)
    ok = np.ones(len(A), bool)
    others = np.ones(s.count, bool)
    for t in (.25, .5, .75):
        p = A + (B - A) * t
        near = []
        for ax in np.eye(3):
            d = [only(s, p, ax * k, I) for k in (1, -1)]
            near.append(np.maximum(*d))
        near = np.array(near)
        ok &= (near.min(0) < (.13 if BOTH.match(body.group) else .06)) | (near.max(0) < 9)   # wings and fins are thicker plates
    A, B = A[ok], B[ok]
    if len(A) > most:
        q = rng.permutation(len(A))[:most]
        A, B = A[q], B[q]
    return A, B


def only(s, o, d, who, far=9.0):
    """Distance to the piece itself along d, whatever stands between. 9 if it is not there."""
    out, run, left = np.full(len(o), far), np.zeros(len(o)), np.arange(len(o))
    d = np.broadcast_to(d, o.shape)
    for _ in range(12):
        h, t = s.cast(o[left] + d[left] * run[left, None], d[left], 2.5)
        mine = (h >= 0) & (s.piece[np.maximum(h, 0)] == who[left])
        out[left[mine]] = run[left[mine]] + t[mine]
        go = (h >= 0) & ~mine
        run[left] += t + 3e-5
        left = left[go]
        if not len(left):
            break
    return out


class Team:
    """The parts that move together, in any pose, beside everything that stands still."""

    def __init__(self, s, team):
        from embreex import rtcore_scene
        from embreex.mesh_construction import TriangleMesh
        self.s, self.team = s, team
        self.moved = np.zeros(s.count, bool)
        self.shape, self.edges = {}, {}
        for b in team:
            self.moved[b.own] = True
            T = np.concatenate([s.T[s.mine(i)] for i in b.own])
            q = rtcore_scene.EmbreeScene()
            n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
            self.shape[b.name] = (q, TriangleMesh(q, T.astype("f4")), n / np.maximum(np.linalg.norm(n, axis=1), 1e-20)[:, None],
                                  np.concatenate([np.full(s.at[i + 1] - s.at[i], i) for i in b.own]), T.min((0, 1)), T.max((0, 1)))
            self.edges[b.name] = edges(T)

    def cast(self, b, v, o, d, far):
        """Rays against one part in its pose: triangle or -1, distance, normal, piece."""
        q, _, n, who, lo, hi = self.shape[b.name]
        R, p = b.pose(v)
        o2, d2 = (o - p) @ R, d @ R
        far = np.broadcast_to(np.asarray(far, float), len(o))
        e = o2 + d2 * far[:, None]
        near = np.flatnonzero((np.minimum(o2, e) < hi).all(1) & (np.maximum(o2, e) > lo).all(1))
        hit, dist = np.full(len(o), -1), far.copy()
        if len(near):
            r = q.run(o2[near].astype("f4"), d2[near].astype("f4"), dists=far[near].astype("f4"), query="INTERSECT", output=True)
            g = (r["primID"] >= 0) & (r["tfar"] <= far[near])
            hit[near[g]], dist[near[g]] = r["primID"][g], r["tfar"][g]
        k = np.maximum(hit, 0)
        return hit, dist, n[k] @ R.T, who[k]

    def open(self, b, pts):
        """How far one must see from there: a metre in a room, and out into the open from a ship's hollow skin."""
        rooms = self.s.data.get("rooms", [])
        if not b.name.startswith("out:") or not rooms:
            return np.ones(len(pts))
        lo, hi = np.array([r["min"] for r in rooms]), np.array([r["max"] for r in rooms])
        return np.where(((pts[:, None] > lo - .1) & (pts[:, None] < hi + .1)).all(2).any(1), 1.0, 2.5)

    def shows(self, b, v, i):
        """Where the skins of a part and of piece i meet: can that be seen from a metre away?"""
        s = self.s
        a, c = (self.edges[b.name][k] @ b.pose(v)[0].T + b.pose(v)[1] for k in (0, 1))
        other = next((e for e in self.team if self.moved[i] and i in e.own), None)
        A, C = edges(s.T[s.mine(i)])
        if other is not None:
            R, p = other.pose(v)
            A, C = A @ R.T + p, C @ R.T + p
        lo, hi = np.minimum(A, C).min(0), np.maximum(A, C).max(0)
        g = (np.minimum(a, c) < hi).all(1) & (np.maximum(a, c) > lo).all(1)
        a, c = a[g], c[g]
        lo, hi = (np.minimum(a, c).min(0), np.maximum(a, c).max(0)) if len(a) else (lo, hi)
        g = (np.minimum(A, C) < hi).all(1) & (np.maximum(A, C) > lo).all(1)
        A, C = A[g][:6000], C[g][:6000]
        pts, way = [], []
        for o, e, onto in ((a, c, 0), (A, C, 1)):
            if not len(o):
                continue
            l = np.linalg.norm(e - o, axis=1); d = (e - o) / np.maximum(l, 1e-9)[:, None]
            if onto:
                h, t, n, _ = self.cast(b, v, o, d, l)
            elif other is not None:
                h, t, n, who = self.cast(other, v, o, d, l)
                h = np.where(who == i, h, -1)
            else:
                h, t = s.cast(o, d, l, skip=self.moved)
                n = s.n[np.maximum(h, 0)]
                h = np.where(s.piece[np.maximum(h, 0)] == i, h, -1)
            m = h >= 0
            pts.append((o + d * t[:, None])[m]); way.append(np.where((n * d).sum(1)[:, None] > 0, -n, n)[m])
        if not pts or not sum(map(len, pts)):
            return 0.0, None
        pts, way = np.concatenate(pts), np.concatenate(way)
        q = np.linspace(0, len(pts) - 1, min(len(pts), 16)).astype(int)
        pts, way = pts[q], way[q]
        k = np.arange(40) + .5
        phi, th = np.arccos(1 - 2 * k / 40), np.pi * (1 + 5 ** .5) * k
        D = np.c_[np.cos(th) * np.sin(phi), np.cos(phi), np.sin(th) * np.sin(phi)]
        o = np.repeat(pts + way * .004, 40, 0); D = np.tile(D, (len(pts), 1))
        far = np.repeat(self.open(b, pts), 40)
        blocked = s.cast(o + D * .012, D, far, skip=self.moved)[0] >= 0
        for e in self.team:
            blocked |= self.cast(e, v, o + D * .012, D, far)[0] >= 0
        free = 1 - blocked.reshape(-1, 40).mean(1)
        j = np.argsort(free)[-(len(pts) + 5) // 6]                             # one good spot can be a stray, so not the very best
        return float(free[j]), pts[j]


def boxy(s, i):
    m = s.mine(i)
    return s.area[m][np.abs(s.n[m]).max(1) > .99].sum() > .7 * s.skin[i]


def edges(T, most=9000):
    e = np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]])
    e = e[np.lexsort(e.reshape(-1, 6).T)][::2] if len(e) > 2 * most else e
    if len(e) > most:
        e = e[np.random.default_rng(1).permutation(len(e))[:most]]
    return e[:, 0], e[:, 1]


def crossings(s, bodies, visited=None):
    groups, found = {}, {}
    for b in bodies:
        groups.setdefault(b.group, []).append(b)
    for group, team in groups.items():
        if visited is not None:
            team = [b for b in team if visited((s.lo[b.own].min(0) + s.hi[b.own].max(0)) / 2)]
        if not team:
            continue
        T = Team(s, team)
        for b in team:
            A, B = lines(s, b)
            if not len(A):
                continue
            hits = []
            for v in [None, *np.linspace(-1 if BOTH.match(group) else 0, 1, POSES)]:
                R, p = (np.eye(3), np.zeros(3)) if v is None else b.pose(v)
                if v is not None and np.allclose(R, np.eye(3)) and np.abs(p).max() < 1e-4:
                    continue
                a, c = A @ R.T + p, B @ R.T + p
                l = np.linalg.norm(c - a, axis=1)
                d = (c - a) / l[:, None]

                def note(o, w, h, t, n, who):
                    g = np.flatnonzero(h >= 0)
                    n, at = n[g], o[g] + w[g] * t[g, None]
                    deep = np.minimum(np.abs(((o[g] - at) * n).sum(1)), np.abs(((o[g] + w[g] * l[g, None] - at) * n).sum(1)))
                    hits.append((v, at, n, who[g], deep))
                for o, w in ((a, d), (c, -d)):                                 # from both ends, so both sides of a solid are met
                    h, t = s.cast(o, w, l, skip=T.moved, times=8)
                    k = np.maximum(h, 0)
                    note(o, w, h, t, s.n[k], s.piece[k])
                for e in team if v is not None else ():                        # what moves with it, each in its own pose
                    if e is not b and e.name not in b.above and b.name not in e.above and e.name > b.name:
                        note(a, d, *T.cast(e, v, a, d, l))
            rest = [(x[1][x[4] > .01], x[3][x[4] > .01]) for x in hits if x[0] is None]
            rat, rwho = np.concatenate([x[0] for x in rest]), np.concatenate([x[1] for x in rest])
            maybe = {}
            for v, at, n, who, deep in hits:
                if v is None:
                    continue
                g = deep > np.where(T.moved[who], JOINT, DEEP)
                if len(b.hinges) == 1:                                         # folding things: every hinge has moved by then
                    o, ax = b.hinges[0]
                    g &= np.linalg.norm(np.cross(at - o, ax / np.linalg.norm(ax)), axis=1) > HINGE
                if b.slides is not None:                                       # into the end of its own wall
                    tall = ((s.hi - s.lo)[who, 1] > 1.7) | np.array([bool(WALL.search(str(s.names[i]))) for i in who], bool)
                    bit = (s.hi - s.lo)[who].max(1) < .25                      # a switch or a hook on it
                    g &= ~(tall & (np.abs(n @ b.slides) > .3) | bit)
                for i in np.unique(who[g]):
                    m = np.flatnonzero(g & (who == i))
                    old = rat[rwho == i]
                    if len(old):
                        m = m[(np.linalg.norm(at[m][:, None] - old[None, :400], axis=2) > .08).all(1)]
                    if len(m) >= 3 and (s.hi[i] - s.lo[i]).max() < 4 and boxy(s, i):        # past its end but level with its face is a graze
                        w = np.flatnonzero(who == i)
                        side = np.unique(np.round(n[w] * 1.4), axis=0, return_inverse=True)[1].reshape(-1)
                        if min((deep[w[side == k]].max() for k in range(side.max() + 1) if (side == k).sum() > 1), default=1) < DEEP:
                            continue
                    if len(m) >= 3:
                        j = m[deep[m].argmax()]
                        maybe.setdefault(int(i), []).append((float(deep[j]), float(v), at[j]))
            for i, rows in maybe.items():
                rows = [(d, v, at) for d, v, at in rows]
                tries = {max(rows, key=lambda x: x[0])[1], rows[0][1], rows[-1][1], rows[len(rows) // 2][1]}
                seen = {v: at for v in tries for free, at in [T.shows(b, v, i)] if free > .09 or free > .04 and b.name.startswith("out:")}
                if not seen:
                    continue
                d, v, at = max((x for x in rows if x[1] in seen), key=lambda x: x[0])
                at = seen[v]                                                   # where the skins meet in plain sight
                key = (group, b.name, str(s.names[i]), str(s.mat[i]))
                was = found.get(key)
                if was is None or d > was["deep"]:
                    found[key] = dict(body=b, by=i, at=at, deep=d, worst=v, first=rows[0][1], last=rows[-1][1], things=(was or {"things": 0})["things"] + 1)
                else:
                    was["things"] += 1
    return list(found.values())
