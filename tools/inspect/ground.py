"""Faults underfoot and at eye height, along every floor a person can walk to. Used by checks.py.

  trips    a lip of 2 to 12 cm across a floor, at least 30 cm long, or a slot 10 to 30 cm wide that a foot goes into
  flicker  two surfaces in one plane where somebody walking can see them: they shimmer as the player moves
  gaps     a slit between walls, floor and roof of a closed room, through which the outside shows (slits.py)

The floor is walked from every arrival point, door, control and resident of a place, or from the rooms of a ship, ten centimetres at a
time, through shut doors. Steps of a stair (more than 12 cm) and ramps are not trips.
"""
import re

import numpy as np

import measure
import slits
import space
from space import UP

OFF = .0137                # beside the seams of tiles, which stand on round numbers and let a ray through
GRID, CLIMB, TALL, EYE = .10, .32, 1.80, 1.65
LOW, HIGH = .021, .12
TIGHT = .00015              # tape 0.4 mm proud of its box draws cleanly
LONG = .30
LIMIT = 250_000             # cells; a town is walked only this far
DOOR = {"door", "bay", "gate", "hatch"}
NATURE = re.compile("rock|sand|snow|ice_|soil|dirt|gravel|ground|terrain|regolith|grass|rubble|heap|scrap|plant|moss|workings/timber")       # the last: sleepers of a mine railway


def _down(s, x, z, y, skip, up=CLIMB + .05, down=CLIMB + .05):
    h, t = s.cast(np.c_[x, y + up, z], -UP, up + down, skip=skip)
    ok = h >= 0
    return np.where(ok, y + up - t, np.nan), np.where(ok, np.abs(s.n[np.maximum(h, 0), 1]), 0), np.where(ok, s.piece[np.maximum(h, 0)], -1)


def _roomy(s, x, y, z, skip):
    """Nothing in the way of a person's middle from above the knee to the top of the head."""
    good = np.ones(len(x), bool)
    for dx, dz in ((0, 0), (.15, 0), (-.15, 0), (0, .15), (0, -.15)):
        h, _ = s.cast(np.c_[x + dx, y + CLIMB, z + dz], UP, TALL - CLIMB, skip=skip)
        good &= h < 0
    return good


def skips(s):
    """Doors are walked through."""
    names = s.names.astype(str)
    if s.kind == "ship":
        doors = {m["part"] for m in s.data.get("motions", []) if re.match("door|hatch|bay", m.get("group", m["part"]))} | {q["name"] for q in s.data.get("doors", [])}
        return np.isin(names, list(doors))
    return np.isin(np.char.replace(names, "own:", ""), [q["name"] for q in s.data.get("points", []) if q.get("moves") and q["kind"] in DOOR])


def starts(s):
    if s.kind == "place":
        return space.people(s.data)
    out = []
    for r in s.data.get("rooms", []):
        lo, hi = np.array(r["min"], float), np.array(r["max"], float)
        out += [(x, lo[1] + .05, z) for x in np.arange(lo[0] + .3, hi[0] - .2, .5) for z in np.arange(lo[2] + .3, hi[2] - .2, .5)]
    return np.array(out, float).reshape(-1, 3)


def walk(s, skip):
    """Every cell of floor somebody can walk to: grid x, grid z, height, flatness, piece."""
    p = starts(s)
    if not len(p):
        return np.zeros((0, 2), int), *(np.zeros(0),) * 2, np.zeros(0, int)
    near = p[:, [0, 2]]
    i = np.round((near - OFF) / GRID).astype(int)
    y = p[:, 1]
    done, keep, total = [np.zeros(0, np.int64)] * 3, [], 0

    def key(i, y):
        return ((i[:, 0] + 2 ** 19) << 30) + ((i[:, 1] + 2 ** 19) << 10) + np.clip(np.floor(y / .7).astype(int) + 512, 0, 1023)

    while len(i) and total < LIMIT:
        _, one = np.unique(key(i, y), return_index=True)
        i, y = i[one], y[one]
        x, z = i[:, 0] * GRID + OFF, i[:, 1] * GRID + OFF
        f, flat, q = _down(s, x, z, y, skip)
        ok = ~np.isnan(f) & (flat > .7)
        if s.kind == "place":
            for k in range(0, len(x), 4000):
                at = np.c_[x[k:k + 4000], z[k:k + 4000]]
                ok[k:k + 4000] &= (((at[:, None] - near[None]) ** 2).sum(2) < 12 ** 2).any(1)
        i, x, z, f, flat, q = i[ok], x[ok], z[ok], f[ok], flat[ok], q[ok]
        k = key(i, f)
        new = ~np.isin(k, np.concatenate(done))             # a wave only ever meets the waves just before it
        i, x, z, f, flat, q, k = i[new], x[new], z[new], f[new], flat[new], q[new], k[new]
        if not len(i):
            break
        g = _roomy(s, x, f, z, skip)
        done = [*done[1:], k]
        i, f, flat, q = i[g], f[g], flat[g], q[g]
        keep.append((i, f, flat, q)); total += len(i)
        i, y = np.concatenate([i + d for d in ((1, 0), (-1, 0), (0, 1), (0, -1))]), np.tile(f, 4)
    if not keep:
        return np.zeros((0, 2), int), *(np.zeros(0),) * 2, np.zeros(0, int)
    i, f, flat, q = (np.concatenate(c) for c in zip(*keep))
    _, one = np.unique(key(i, f), return_index=True)
    return i[one], f[one], flat[one], q[one]


def _runs(at, most=.16):
    """Groups points that lie within reach of each other."""
    left, out = np.ones(len(at), bool), []
    while left.any():
        todo, mine = [int(np.flatnonzero(left)[0])], []
        left[todo[0]] = False
        while todo:
            k = todo.pop(); mine.append(k)
            n = np.flatnonzero(left & (np.abs(at - at[k]) < [most, .06, most]).all(1))
            left[n] = False; todo += n.tolist()
        out.append(np.array(mine))
    return out


def trips(s, cells, skip, row):
    i, f, flat, q = cells
    names = np.array([s.label(k) for k in range(s.count)])
    soft = np.array([bool(NATURE.search(n)) for n in names])
    out = []
    for d in ((1, 0), (0, 1)):
        d = np.array(d)
        ok = flat > .97
        j, y = i[ok], f[ok]
        x = j * GRID + OFF
        # the floor 10 cm further on, and flat ground on both sides of the edge
        at = [_down(s, x[:, 0] + d[0] * k * GRID, x[:, 1] + d[1] * k * GRID, y, skip) for k in (-1, 1, 2)]
        rise = at[1][0] - y
        good = (np.abs(at[0][0] - y) < .004) & (np.abs(at[2][0] - at[1][0]) < .004) & (at[1][1] > .97) & (at[2][1] > .97) & (np.abs(rise) > LOW) & (np.abs(rise) < HIGH)
        k = np.flatnonzero(good)
        if len(k):
            a, b = np.zeros(len(k)), np.full(len(k), GRID)        # close in on the edge: a slope has none
            for _ in range(4):
                m = (a + b) / 2
                h = _down(s, x[k, 0] + d[0] * m, x[k, 1] + d[1] * m, y[k], skip)[0]
                low = np.abs(h - y[k]) < np.abs(h - y[k] - rise[k])
                a, b = np.where(low, m, a), np.where(low, b, m)
            ya = _down(s, x[k, 0] + d[0] * a, x[k, 1] + d[1] * a, y[k], skip)[0]
            yb = _down(s, x[k, 0] + d[0] * b, x[k, 1] + d[1] * b, y[k], skip)[0]
            sharp = np.abs(yb - ya) > .8 * np.abs(rise[k])
            edge = np.c_[x[k, 0] + d[0] * a, np.maximum(y[k], y[k] + rise[k]) + .5, x[k, 1] + d[1] * a]
            for way in (1, -1):                                   # people step over it: not the foot of a locker or a wall
                h, _ = s.cast(edge, [d[0] * way, 0, d[1] * way], .6, skip=skip)
                sharp &= h < 0
            k, a = k[sharp], a[sharp]
            p = np.c_[x[k, 0] + d[0] * a, np.maximum(y[k], y[k] + rise[k]), x[k, 1] + d[1] * a]
            upper = np.where(rise[k] > 0, at[1][2][k], q[ok][k])
            for g in _runs(p):
                long = np.ptp(p[g], axis=0).max() + GRID
                u = np.bincount(upper[g]).argmax()
                if long < LONG or soft[u]:
                    continue
                out.append(row("trips", "lip across the floor", s, u, p[g].mean(0), high=round(float(np.median(np.abs(rise[k][g]))), 3), run=round(float(long), 1)))
        # a slot: floor, nothing for 4 to 30 cm, and floor again at the same height
        for wide in (1, 2, 3):
            over = [_down(s, x[:, 0] + d[0] * n * GRID, x[:, 1] + d[1] * n * GRID, y, skip, down=.12)[0] for n in range(1, wide + 2)]
            hole = np.all([np.isnan(o) for o in over[:-1]], axis=0) & (np.abs(over[-1] - y) < .02)
            for n in (-2, -1, wide + 2, wide + 3):                # floor on both sides, not the narrow top of a rail
                hole &= np.abs(_down(s, x[:, 0] + d[0] * n * GRID, x[:, 1] + d[1] * n * GRID, y, skip, down=.12)[0] - y) < .02
            k = np.flatnonzero(hole)
            if wide == 1 and len(k):                              # wider than a crack
                k = k[sum(np.isnan(_down(s, x[k, 0] + d[0] * (GRID + e), x[k, 1] + d[1] * (GRID + e), y[k], skip, down=.12)[0]) for e in (-.04, -.02, .02, .04)) >= 2]
            over = np.c_[x[k, 0] + d[0] * GRID * (wide + 1) / 2, y[k] + .5, x[k, 1] + d[1] * GRID * (wide + 1) / 2]
            for way in (1, -1):                                   # people walk across it: not where two kick rails meet in a corner
                free = s.cast(over, [d[0] * way, 0, d[1] * way], .6, skip=skip)[0] < 0
                k, over = k[free], over[free]
            if not len(k):
                continue
            p = np.c_[x[k, 0] + d[0] * GRID * (wide + 1) / 2, y[k], x[k, 1] + d[1] * GRID * (wide + 1) / 2]
            for g in _runs(p):
                long = np.ptp(p[g], axis=0).max() + GRID
                if long < LONG or soft[q[ok][k[g[0]]]]:
                    continue
                out.append(row("trips", "slot in the floor", s, q[ok][k[g[0]]], p[g].mean(0), wide=round(wide * GRID, 1), run=round(float(long), 1)))
    return out


def flicker(s, cells, row):
    """Only what somebody can see from where they can stand, within six metres."""
    i, f, _, _ = cells
    if not len(i):
        return []
    eyes = np.c_[i[:, 0] * GRID + OFF, f + EYE, i[:, 1] * GRID + OFF]
    _, one = np.unique(np.round(eyes / [1.0, 1.5, 1.0]).astype(int), axis=0, return_index=True)
    eyes = eyes[one]
    lo, hi = s.T.min(1), s.T.max(1)
    near = np.zeros(len(s.T), bool)
    for e in eyes:
        near |= ((lo < e + 4) & (hi > e - 4)).all(1)
    parts = np.array([s.label(k) for k in range(s.count)])[s.piece]
    t = np.flatnonzero(near)
    out = []
    for (a, b), share, at in measure.flicker(s.T[t], parts[t], s.mats[t], s.piece[t], s.area[t], TIGHT):
        if share < 8e-3:
            continue
        v = eyes - at
        way = np.linalg.norm(v, axis=1)
        k = np.argsort(way)[:40]
        k = k[way[k] < 6]
        if not len(k):
            continue
        d = v[k] / way[k, None]
        # the point itself is a surface: stop just short of it
        h, _ = s.cast(eyes[k], -d, way[k] - .03)
        if (h < 0).any():
            mats = {a[0].split("/")[-1], b[0].split("/")[-1]}
            if len(mats) == 1:                       # the same paint twice in one plane shows nothing
                continue
            out.append(dict(check="flicker", what="two surfaces in one plane", part=str(a[0]), other=str(b[0]), at=[round(float(x), 2) for x in at], area=round(float(share), 3)))
    return sorted(out, key=lambda r: -r["area"])


def gaps(s):
    if s.kind != "place" or not any(p.get("interior") for p in s.data.get("probes", [])):
        return []
    return [dict(check="gaps", what="slit to the outside", part=f"room at {r['y'][0]} to {r['y'][1]} high", at=r["at"], wide=r["wide"], times=r["times"]) for r in slits.slits(s)]
