"""What a moving part of a ship's outside leaves behind as it goes: holes one sees through, and parts that come off. Used by checks.py as `holes`.

Each group is put in five poses, just as the game puts it (swing.py). In each one the part and half a metre round it are looked at from
outside, from many sides. Where a look goes through the back of a surface, which the game does not draw, and on out to the sky, there is a hole.
A part that stood against its neighbours when shut and has nothing within OFF of it on the way is loose in the air.
"""
import re

import numpy as np

import swing

POSES = (0, .25, .5, .75, 1)
SIDES = 26
STEP = .05
OFF = .06
LEAST = .0025         # m2 of hole, seen straight on, worth telling
JET = 12              # how far a flame is followed, in widths of its nozzle
RAYS = 40
LID = re.compile("door|cover|hatch|panel|lid")
CUTS = 12            # edges of a part that have to go through its own door on the way
SKIN = ("paint", "tile", "tilegrey", "bone")
FULL = .2             # share of a thruster's cup that the hull fills
STRUCK = .25          # share of a flame that has to meet something


def bunches(s, team):
    """Parts of one group that touch: one leg with its doors, one cover. Boxes of their shut pose."""
    out = []
    for b in team:
        lo, hi, own = s.lo[b.own].min(0), s.hi[b.own].max(0), [b]
        for o in out[:]:
            if (lo < o[1] + .15).all() and (hi > o[0] - .15).all():
                lo, hi, own = np.minimum(lo, o[0]), np.maximum(hi, o[1]), own + o[2]
                out = [x for x in out if x is not o]
        out.append((lo, hi, own))
    return out


def around(n=SIDES):
    k = np.arange(n) + .5
    phi, th = np.arccos(1 - 2 * k / n), np.pi * (1 + 5 ** .5) * k
    return np.c_[np.cos(th) * np.sin(phi), np.cos(phi), np.sin(th) * np.sin(phi)]


class Still:
    """Everything that does not move with this group."""

    def __init__(self, s, moved):
        from embreex import rtcore_scene
        from embreex.mesh_construction import TriangleMesh
        self.keep = np.flatnonzero(~moved[s.piece])
        self.scene = rtcore_scene.EmbreeScene()
        self._mesh = TriangleMesh(self.scene, s.T[self.keep].astype("f4"))

    def cast(self, o, d, far):
        r = self.scene.run(o.astype("f4"), d.astype("f4"), dists=np.broadcast_to(np.float32(far), len(o)).astype("f4"), query="INTERSECT", output=True)
        h = r["primID"].astype(int)
        good = (h >= 0) & (r["tfar"] <= far)
        return np.where(good, self.keep[np.maximum(h, 0)], -1), np.where(good, r["tfar"], far)


def look(s, T, still, v, o, d, far, thin):
    """First thing met by each ray with the group at v: how far, the piece, and whether it is the back of a single sheet."""
    h, t = still.cast(o, d, far)
    k = np.maximum(h, 0)
    n, who = s.n[k], np.where(h >= 0, s.piece[k], -1)
    for b in T.team:
        h2, t2, n2, w2 = T.cast(b, v, o, d, t)
        g = (h2 >= 0) & (t2 < t)
        t, n, who = np.where(g, t2, t), np.where(g[:, None], n2, n), np.where(g, w2, who)
    return t, who, (who >= 0) & ((n * d).sum(1) > .02) & thin[np.maximum(who, 0)]


def holes(s, bodies):
    # the game draws the outside from both sides (client/ships/ship_files.gd), so only the backs of rooms are not there
    thin = np.array([not n.startswith("out:") and not m.startswith("glass") for n, m in zip(s.names.astype(str), s.mat.astype(str))])
    whole = float(np.linalg.norm(s.hi.max(0) - s.lo.min(0)))
    groups, out = {}, []
    for b in bodies:
        if b.name.startswith("out:"):
            groups.setdefault(b.group, []).append(b)
    for group, team in groups.items():
        T = swing.Team(s, team)
        still = Still(s, T.moved)
        for lo, hi, own in bunches(s, team):
            worst = {}
            for v in POSES:
                a, c = lo.copy(), hi.copy()
                for b in own:
                    R, p = b.pose(v)
                    q = np.concatenate([s.points(i) for i in b.own]) @ R.T + p
                    a, c = np.minimum(a, q.min(0)), np.maximum(c, q.max(0))
                mid, r = (a + c) / 2, np.linalg.norm(c - a) / 2 + .4
                step = max(STEP, r / 60)
                u = np.arange(-r, r, step)
                for w in around():
                    x = np.cross(w, [0, 1, 0] if abs(w[1]) < .9 else [1, 0, 0]); x /= np.linalg.norm(x); y = np.cross(w, x)
                    g = (u[:, None, None] * x + u[None, :, None] * y).reshape(-1, 3) + mid
                    o = g - w * whole
                    d = np.broadcast_to(w, o.shape)
                    t, who, back = look(s, T, still, v, o, d, whole * 2, thin)
                    at = o + d * t[:, None]
                    k = np.flatnonzero(back)                                    # on through the backs: only what ends in the sky is a hole
                    run = t[k].copy()
                    for _ in range(8):
                        if not len(k):
                            break
                        t2, w2, b2 = look(s, T, still, v, o[k] + d[k] * (run + 1e-3)[:, None], d[k], whole * 2, thin)
                        back[k[(w2 >= 0) & ~b2]] = False
                        run, k = (run + 1e-3 + t2)[(w2 >= 0) & b2], k[(w2 >= 0) & b2]
                    back &= ((at > a - .4) & (at < c + .4)).all(1)
                    m = back.reshape(len(u), len(u))                            # a lone ray along an edge is no hole
                    n = m[1:-1, 1:-1] & (m[:-2, 1:-1].astype(int) + m[2:, 1:-1] + m[1:-1, :-2] + m[1:-1, 2:] >= 2)
                    size = n.sum() * step ** 2
                    if size < max(LEAST, 3 * step ** 2):
                        continue
                    full = np.zeros_like(m); full[1:-1, 1:-1] = n
                    k = np.flatnonzero(full.ravel())
                    i = np.bincount(who[k]).argmax()
                    k = k[who[k] == i]
                    if v not in worst or size > worst[v]["size"]:
                        worst[v] = dict(size=size, by=int(i), at=at[k[len(k) // 2]], way=w)
            if worst:
                v = max(worst, key=lambda q: worst[q]["size"])
                out.append(dict(kind="hole", group=group, body=own[0], open=sorted(worst), worst=v, **worst[v]))
            rest = None
            for v in POSES:
                near = gap(s, T, still, own, v)
                if rest is None:
                    rest = near
                elif near > max(OFF, rest + .03):
                    b = own[0]
                    R, p = b.pose(v)
                    out.append(dict(kind="off", group=group, body=b, by=int(b.own[0]), at=R @ ((s.lo[b.own].min(0) + s.hi[b.own].max(0)) / 2) + p, gap=near, rest=rest, worst=v, open=[v]))
                    break
    return out


def gap(s, T, still, own, v, far=.6):
    """From the corners of these parts to the nearest thing that stays, along 26 ways; and back from it."""
    best = far
    W = around()
    rng = np.random.default_rng(2)
    for b in own:
        R, p = b.pose(v)
        q = np.concatenate([s.T[s.mine(i)] for i in b.own])
        q = np.concatenate([q.reshape(-1, 3), q.mean(1)])
        q = (q[rng.permutation(len(q))[:1500]]) @ R.T + p
        o, d = np.repeat(q, len(W), 0), np.tile(W, (len(q), 1))
        best = min(best, float(still.cast(o, d, far)[1].min()))
        lo, hi = q.min(0) - .3, q.max(0) + .3
        c = s.T[still.keep].reshape(-1, 3)
        c = c[((c > lo) & (c < hi)).all(1)]
        if len(c):
            c = c[rng.permutation(len(c))[:1500]]
            o, d = np.repeat(c, len(W), 0), np.tile(W, (len(c), 1))
            best = min(best, float(T.cast(b, v, o, d, far)[1].min()))
    return best


WIDE, DEEP = .015, .08
TELL = .025           # a slit this wide goes on the list


def seams(s, bodies):
    """Slits round a part that is shut: the widest place, and how long the slit is where it is wider than WIDE and deeper than DEEP."""
    groups, out = {}, []
    for b in bodies:
        if b.name.startswith("out:"):
            groups.setdefault(b.group, []).append(b)
    whole = float(np.linalg.norm(s.hi.max(0) - s.lo.min(0)))
    for group, team in groups.items():
        T = swing.Team(s, team)
        still = Still(s, T.moved)
        names = {b.name: k for k, b in enumerate(team)}
        for b in team:
            tri = np.concatenate([np.arange(s.at[i], s.at[i + 1]) for i in b.own])
            P = s.T[tri].mean(1)
            R, p = b.pose(0)
            P, n, area = P @ R.T + p, s.n[tri] @ R.T, s.area[tri]
            k = np.argsort(-area)[:400]
            free = ~((still.cast(P[k] + n[k] * .01, n[k], whole)[0] >= 0))        # skin that looks out into the open
            if (area[k] * free).sum() < .02:
                continue
            w = -(n[k] * (area[k] * free)[:, None]).sum(0)
            if np.linalg.norm(w) < .3 * (area[k] * free).sum():
                continue
            w /= np.linalg.norm(w)
            x = np.cross(w, [0, 1, 0] if abs(w[1]) < .9 else [1, 0, 0]); x /= np.linalg.norm(x); y = np.cross(w, x)
            q = np.concatenate([s.points(i) for i in b.own]) @ R.T + p
            lo, hi = np.array([(q @ x).min(), (q @ y).min()]) - .1, np.array([(q @ x).max(), (q @ y).max()]) + .1
            step = max(.005, (hi - lo).max() / 1200)
            u, v = np.arange(lo[0], hi[0], step), np.arange(lo[1], hi[1], step)
            base = w * ((q @ w).min() - 1.0)
            o = (u[:, None, None] * x + v[None, :, None] * y).reshape(-1, 3) + base
            d = np.broadcast_to(w, o.shape)
            z, who, _ = look(s, T, still, 0, o, d, whole, np.zeros(s.count, bool))
            mine = np.isin(who, b.own).reshape(len(u), len(v))
            z = np.where(who < 0, whole, z).reshape(len(u), len(v))
            best = None
            for ax in (0, 1):
                Z, M = (z, mine) if ax else (z.T, mine.T)
                wide = np.full(Z.shape, np.inf)
                for a in range(1, int(.08 / step) + 2):                        # the near side a steps to the left, the far side c to the right
                    for c in range(1, int(.08 / step) + 2):
                        if (a + c - 1) * step > .08 or a + c - 1 < 2:
                            continue
                        L, m = Z[:, :-(a + c)], M[:, :-(a + c)]
                        Q, K = Z[:, a + c:], M[:, a + c:]
                        C = Z[:, a:-c]
                        g = (C > np.maximum(L, Q) + DEEP) & (m != K) & (np.abs(L - Q) < .05)
                        if a > 1:
                            g &= Z[:, a - 1:-c - 1] > np.maximum(L, Q) + DEEP
                        t = wide[:, a:-c]
                        t[g] = np.minimum(t[g], (a + c - 1) * step)
                g = np.isfinite(wide) & (wide >= max(WIDE, 2 * step))
                lines = g.any(1)
                if lines.sum() * step > .15:
                    f = np.where(g, wide, 0).max(1)
                    i = int(np.argsort(f)[-max(1, lines.sum() // 10)])
                    j = int(np.where(g[i], wide[i], 0).argmax())
                    i2, j2 = (i, j) if ax else (j, i)
                    row = dict(kind="seam", group=group, body=b, by=int(b.own[0]), wide=float(f[i]), long=float(lines.sum() * step), at=o[i2 * len(v) + j2] + w * (z[i2, j2] if z[i2, j2] < 1.5 else 1.0), way=w, worst=0, open=[0])
                    if best is None or row["wide"] * row["long"] > best["wide"] * best["long"]:
                        best = row
            if best:
                out.append(best)
    return out


def jets(s, bodies):
    """Engines and thrusters whose flame strikes the ship: what it meets within JET widths, with everything on the ship shut and then open."""
    groups = {}
    for b in bodies:
        if b.name.startswith("out:"):
            groups.setdefault(b.group, []).append(b)
    teams = {g: swing.Team(s, t) for g, t in groups.items()}
    moved = np.zeros(s.count, bool)
    for T in teams.values():
        moved |= T.moved
    still, out = Still(s, moved), []
    k = np.arange(RAYS) + .5
    spread = np.c_[np.sqrt(k / RAYS) * np.cos(np.pi * (1 + 5 ** .5) * k), np.sqrt(k / RAYS) * np.sin(np.pi * (1 + 5 ** .5) * k)] * .8
    for e in s.data.get("engines", []):
        way, r = np.array(e["fires"], float), e["radius"]
        way /= np.linalg.norm(way)
        side = np.cross(way, (1, 0, 0) if abs(way[0]) < .8 else (0, 1, 0))
        side /= np.linalg.norm(side)
        o = np.array(e["pos"]) + (spread[:, :1] * side + spread[:, 1:] * np.cross(way, side)) * r + way * r * .1
        d, far = np.tile(way, (RAYS, 1)), np.full(RAYS, max(r * JET, 1.0))
        cup = max(r * 1.2, .15) if e["kind"] == "small" else 0.0        # the cups of a thruster stand in front of its mark
        h, t = still.cast(o + way * cup, d, far - cup)
        t = t + cup
        found = [(h >= 0, t, np.where(h >= 0, s.piece[np.maximum(h, 0)], -1), "")]
        for g, T in teams.items():
            for v in (0, .5, 1):
                if g in (e.get("bay"), e["kind"]) and v < 1:        # its own covers are open before it burns
                    continue
                hit, near, who = np.zeros(RAYS, bool), far.copy(), np.full(RAYS, -1)
                for b in T.team:
                    a, t2, _, w = T.cast(b, v, o, d, near)
                    n = (a >= 0) & (t2 < near)
                    hit, near, who = hit | n, np.where(n, t2, near), np.where(n, w, who)
                found.append((hit, near, who, f"{g} {v}"))
        hit, t, who, how = max(found, key=lambda f: f[0].mean())
        if hit.mean() >= STRUCK:
            n = np.flatnonzero(hit)[np.argmin(t[hit])]
            out.append({"engine": e["name"], "kind": e["kind"], "share": float(hit.mean()), "far": float(t[n]), "by": int(who[n]), "how": how, "at": (o + d * t[:, None])[n]})
    return out


def sunk(s):
    """Thrusters set too deep: the hull's own skin fills their cups, so that only a rim sticks out. The worst cup of each thruster."""
    out, done, k = [], set(), np.arange(24) + .5
    a, mid = np.pi * (1 + 5 ** .5) * k, (s.lo + s.hi) / 2
    disc = np.c_[np.sqrt(k / 24) * np.cos(a), np.sqrt(k / 24) * np.sin(a)] * .7
    skin = np.isin(s.mats, SKIN)
    for e in s.data.get("engines", []):
        if e["kind"] != "small":
            continue
        way, r, worst = np.array(e["fires"], float), e["radius"], None
        way /= np.linalg.norm(way)
        u = np.cross(way, (1, 0, 0) if abs(way[0]) < .8 else (0, 1, 0))
        u /= np.linalg.norm(u)
        v = np.cross(way, u)
        for i in np.flatnonzero(np.linalg.norm(mid - e["pos"], axis=1) < max(6 * r, .3)):
            if i in done or s.names[i] != "out:hull" or s.mat[i] in SKIN:
                continue
            q = s.points(i)
            x, y, z = q @ u, q @ v, q @ way
            wide, high = np.ptp(x), np.ptp(y)
            if min(wide, high) < r * .6 or max(wide, high) > r * 5 or max(wide, high) > 1.15 * min(wide, high):
                continue
            R, cx, cy = (wide + high) / 4, (x.max() + x.min()) / 2, (y.max() + y.min()) / 2
            if (np.hypot(x - cx, y - cy) > .8 * R).mean() < .15:         # not a ring
                continue
            done.add(i)
            o = np.outer(cx + disc[:, 0] * R, u) + np.outer(cy + disc[:, 1] * R, v) + way * (z.max() + .02)
            h, t = s.cast(o, -way, np.ptp(z) + .02)
            share = float(((h >= 0) & skin[np.maximum(h, 0)]).mean())
            if share >= FULL and (worst is None or share > worst["share"]):
                worst = {"engine": e["name"], "share": share, "by": int(i), "at": mid[i]}
        if worst:
            out.append(worst)
    return out

def buried(s, bodies):
    """Big engines whose bell something else fills: looking straight in, one meets it near the mouth and never sees the throat."""
    moved, out, k = np.zeros(s.count, bool), [], np.arange(60) + .5
    for b in bodies:
        moved[list(b.own)] = True
    still, a = Still(s, moved), np.pi * (1 + 5 ** .5) * k
    disc = np.c_[np.sqrt(k / 60) * np.cos(a), np.sqrt(k / 60) * np.sin(a)] * .75
    for e in s.data.get("engines", []):
        if e["kind"] == "small":
            continue
        way, r = np.array(e["fires"], float), e["radius"]
        way /= np.linalg.norm(way)
        u = np.cross(way, (1, 0, 0) if abs(way[0]) < .8 else (0, 1, 0))
        u /= np.linalg.norm(u)
        o = np.array(e["pos"]) + (disc[:, :1] * u + disc[:, 1:] * np.cross(way, u)) * r + way * r * .6
        h, t = still.cast(o, np.tile(-way, (60, 1)), np.full(60, 6 * r))
        deep = float(np.median(t) / r - .6)
        if ((h >= 0) & (s.mats[np.maximum(h, 0)] == "throat")).mean() < .3 and deep < .5:
            n = int(np.argsort(t)[29])
            out.append({"engine": e["name"], "deep": deep * r, "by": int(s.piece[h[n]]), "at": o[n] - way * t[n]})
    return out


FAN = np.array([(x, y, z) for x in (-1, 0, 1) for y in (-1, 0, 1) for z in (-1, 0, 1)], float)
FAN /= np.maximum(np.linalg.norm(FAN, axis=1), 1)[:, None]


def pokes(s, bodies):
    """Wheels and legs that stick out through their own doors when shut, or cut through them on the way. `deep` is how far they stand out."""
    groups, out, moved = {}, [], np.zeros(s.count, bool)
    for b in bodies:
        moved[list(b.own)] = True
        if b.name.startswith("out:"):
            groups.setdefault(b.group, []).append(b)
    for g, team in groups.items():
        lids, rest = [b for b in team if LID.search(b.name)], [b for b in team if not LID.search(b.name) and "flap" not in b.name]
        if not lids or not rest:
            continue
        T = swing.Team(s, team)
        moved |= T.moved
        still = Still(s, moved)

        def open_sky(T, lids, at, face):
            """Whether most of the way out from a point is free of hull and doors: a curved door reaches round what lies inside it."""
            d = face + FAN * 1.2
            d /= np.linalg.norm(d, axis=1)[:, None]
            o, far = np.tile(at, (len(d), 1)) + d * .002, np.full(len(d), 2.0)
            shut = still.cast(o, d, far)[0] >= 0
            for k in lids:
                shut |= T.cast(k, 0, o, d, far)[0] >= 0
            return shut.mean() < .5

        for l in lids:
            tri = np.concatenate([np.arange(s.at[i], s.at[i + 1]) for i in l.own])
            R, p = l.pose(0)
            face = s.n[tri[np.argmax(s.area[tri])]] @ R.T
            mid = (np.concatenate([s.points(i) for i in l.own]) @ R.T + p).mean(0)
            if (mid - (0, (s.lo[:, 1].min() + s.hi[:, 1].max()) / 2, mid[2])) @ face < 0:
                face = -face
            for r in rest:
                R, p = r.pose(0)
                q = np.concatenate([s.points(i) for i in r.own]) @ R.T + p
                far = np.full(len(q), .3)
                back, t, _, _ = T.cast(l, 0, q, np.tile(-face, (len(q), 1)), far)
                front = T.cast(l, 0, q, np.tile(face, (len(q), 1)), far)[0]
                deep = np.where((back >= 0) & (front < 0), t, 0)
                i = next((int(i) for i in np.argsort(-deep)[:60] if deep[i] > .01 and open_sky(T, lids, q[i], face)), None)
                if i is not None:
                    out.append({"kind": "shut", "part": r.name, "lid": l.name, "deep": float(deep[i]), "at": q[i], "by": int(l.own[0]), "open": 0})
                    continue
                worst = (CUTS - 1, 0, None)
                for v in (.1, .25, .4, .5, .6, .75, .9, 1):
                    R, p = r.pose(v)
                    a, c = (e @ R.T + p for e in T.edges[r.name])
                    L = np.linalg.norm(c - a, axis=1)
                    a, d, L = a[L > .02], (c - a)[L > .02] / L[L > .02, None], L[L > .02]
                    h, t, _, _ = T.cast(l, v, a, d, L)
                    n = np.flatnonzero(h >= 0)
                    if len(n) > worst[0]:
                        worst = (len(n), v, (a + d * t[:, None])[n].mean(0))
                if worst[2] is not None:
                    out.append({"kind": "way", "part": r.name, "lid": l.name, "deep": 0.0, "at": worst[2], "by": int(l.own[0]), "open": worst[1]})
    return out
