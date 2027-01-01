"""Walks every reachable spot of a place on its solid boxes and lists problems.

    python -m art.places.check vantry corrin_hangar

Fails if a point or spawn cannot be reached on foot, with doors open and lifts running.
Also lists open drops of more than 3 m that a player could walk off.
"""
import collections
import json
import os
import sys

import numpy as np

from .kit.place import OUT
from .vantry import canyon

CELL, STEP, HEAD, BODY = 0.25, 0.36, 1.8, 1
# Natural ground that can be stepped onto: how high it is at (x, z).
GROUND = dict.fromkeys(("vantry", "vantry_hall"), lambda x, z: float(canyon.ground(abs(x - canyon.centre(z)))))

# Places that stand at the same origin and open into each other: walked as one.
JOINED = {"vantry": ["vantry_hall"], "vantry_hall": ["vantry"]}


def rot(q):
    x, y, z, w = q
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                     [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                     [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])


TILE = 32  # cells


class Columns:
    """cell -> list of (low, high) solid spans, from vertical rays through each box. Worked out a tile at a time when
    somebody first comes near: most of a canyon is rock that nobody ever stands on."""

    def __init__(self, boxes):
        self.near, self.cells, self.done = collections.defaultdict(list), collections.defaultdict(list), set()
        for at, half, r in boxes:
            # Thin rails could fall between two rays, so level half sizes are at least half a cell.
            half = np.where(np.abs(r[1]) < 0.7, np.maximum(half, CELL / 2 + 0.005), half)
            ext = np.abs(r) @ half
            i0, k0 = (int(np.ceil((at[a] - ext[a]) / CELL)) for a in (0, 2))
            i1, k1 = (int(np.floor((at[a] + ext[a]) / CELL)) for a in (0, 2))
            for i in range(i0 // TILE, i1 // TILE + 1):
                for k in range(k0 // TILE, k1 // TILE + 1):
                    self.near[i, k].append((at, half, r, i0, i1, k0, k1))

    def get(self, cell, none=()):
        tile = (cell[0] // TILE, cell[1] // TILE)
        if tile not in self.done:
            self.done.add(tile)
            self._fill(tile)
        return self.cells.get(cell, none)

    def _fill(self, tile):
        for at, half, r, i0, i1, k0, k1 in self.near.pop(tile, ()):
            i = np.arange(max(i0, tile[0] * TILE), min(i1, tile[0] * TILE + TILE - 1) + 1)
            k = np.arange(max(k0, tile[1] * TILE), min(k1, tile[1] * TILE + TILE - 1) + 1)
            if not len(i) or not len(k):
                continue
            I, K = (g.ravel() for g in np.meshgrid(i, k, indexing="ij"))
            o = np.column_stack([I * CELL - at[0], np.zeros(len(I)), K * CELL - at[2]]) @ r
            d = r[1]
            lo, hi = np.full(len(I), -1e9), np.full(len(I), 1e9)
            for a in range(3):
                if abs(d[a]) < 1e-9:
                    hi[np.abs(o[:, a]) > half[a] + 1e-9] = -2e9
                else:
                    t = np.sort(np.stack([(-half[a] - o[:, a]) / d[a], (half[a] - o[:, a]) / d[a]]), 0)
                    lo, hi = np.maximum(lo, t[0]), np.minimum(hi, t[1])
            on = hi > lo + 1e-6
            for cell, low, high in zip(zip(I[on].tolist(), K[on].tolist()), (lo[on] + at[1]).tolist(), (hi[on] + at[1]).tolist()):
                self.cells[cell].append((low, high))


def way_out(place, start, low, high):
    """Where somebody who can climb anything gets out of the box `low`..`high` with every door shut, or None if the place is shut in."""
    c, r = 0.25, 0.2
    with open(f"{OUT}/{place}.json") as f:
        boxes = json.load(f)["colliders"]
    low, high = np.array(low, float), np.array(high, float)
    n = np.round((high - low) / c).astype(int)
    solid = np.zeros(n, bool)
    for b in boxes:
        m, at, half = rot(b["rot"]), np.array(b["at"]), np.array(b["half"])
        e = np.abs(m) @ half + r
        i0, i1 = np.clip(((at - e - low) / c).astype(int), 0, n), np.clip(((at + e - low) / c).astype(int) + 2, 0, n)
        if (i0 >= i1).any():
            continue
        g = np.stack(np.meshgrid(*(low[k] + c * np.arange(i0[k], i1[k]) for k in range(3)), indexing="ij"), -1) - at
        near = (np.maximum(np.abs(g @ m) - half, 0) ** 2).sum(-1) < r * r
        solid[i0[0]:i1[0], i0[1]:i1[1], i0[2]:i1[2]] |= near
    been = np.zeros(n, bool)
    new = np.array([np.round((np.array(start) - low) / c).astype(int)])
    while len(new):
        been[tuple(new.T)] = True
        new = np.unique(np.vstack([new + s * d for d in np.eye(3, dtype=int) for s in (-1, 1)]), axis=0)
        out = ((new < 0) | (new >= n)).any(1)
        if out.any():
            return tuple(float(x) for x in np.round(low + c * new[out][0], 1))
        new = new[~(solid | been)[tuple(new.T)]]
    return None


# What has a door, a drawer or a screen: where along its width a person faces it, where its front is, and how far it comes out.
OPENS = {"fl_kitchen": ((-1.9, -1.0, 0.0, 1.0, 1.9), 0.62, 0.45), "fl_fridge": ((0.0,), 0.66, 0.45), "fl_seat": ((-1.725, -0.575, 0.575, 1.725), 0.7, 0.3), "fl_bed": ((0.0, 0.7), 1.1, 0.35),
         "fl_wardrobe": ((-0.45, 0.55), 0.62, 0.1), "fl_gunwall": ((-0.5, 0.5), 0.4, 0.35), "fl_trophies": ((0.0,), 0.25, 0.0), "pr_locker": ((-0.4, 0.0, 0.4), 0.25, 0.38),
         "pr_workbench": ((-0.7,), 0.4, 0.35), "pr_workbench_b": ((-0.7,), 0.4, 0.35), "pr_workbench_c": ((-0.7,), 0.4, 0.35),
         "pr_tool_cart_teal": ((0.0,), 0.32, 0.35), "pr_tool_cart_red": ((0.0,), 0.32, 0.35), "pr_tool_cart_yellow": ((0.0,), 0.32, 0.35),
         "pr_terminal": ((0.0,), 0.15, 0.25), "pr_terminal_ship": ((0.0,), 0.15, 0.25), "pr_terminal_door": ((0.0,), 0.15, 0.25), "pr_terminal_lift": ((0.0,), 0.15, 0.25), "hg_panel_service": ((-0.6,), 0.22, 0.45)}
BELOW = {"hg_panel_service": 0.8}  # how far the floor is below the middle of a thing made to hang


def no_room(place, stood):
    """Doors, drawers and screens of a built place that nobody can walk up to with room to open them. `stood` comes from walk()."""
    c = np.array([(x * CELL, y, z * CELL) for (x, z), y in stood])
    out = []
    for (_, piece, _), items in place.inst.items():
        xs, front, reach = OPENS.get(piece, ((), 0, 0))
        for m, at, _ in items:
            for x in xs:
                q = m @ np.array([x, -BELOW.get(piece, 0), front + reach + 0.3]) + at
                near = np.hypot(c[:, 0] - q[0], c[:, 2] - q[2])[np.abs(c[:, 1] - q[1]) < 0.3]
                if not len(near) or near.min() > 0.25:
                    out.append(f"{piece} at {np.round(at, 2).tolist()}: nobody can stand at {np.round(q, 2).tolist()}")
    return out


def tern(at, yaw, shipfile=os.path.join(OUT, "../ships/tern/tern.json")):
    """Walkable boxes of a parked Tern with its outside doors open. `at` is the floor below it."""
    with open(shipfile) as f:
        d = json.load(f)
    c, s = np.cos(np.radians(yaw)), np.sin(np.radians(yaw))
    r = np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])
    up = np.asarray(at, float) - [0, d["ground"], 0]
    return [(r @ b["pos"] + up, np.array(b["half"]), r @ rot(b["quat"])) for b in d["solids"] if b["when"] != "shut"]


def tram_stops(out=OUT):
    """Where people wait on each platform of the tram, and its two gates, shut: crates/tl-sim/src/tram.rs makes those solid."""
    with open(f"{out}/vantry_tram.json") as f:
        d = json.load(f)
    found = []
    for s in d["stops"]:
        c, n = np.cos(np.radians(s["yaw"])), np.sin(np.radians(s["yaw"]))
        r = np.array([[c, 0, n], [0, 1, 0], [-n, 0, c]])
        gates = [(np.array(s["at"]) + r @ [0, 1.2, z], np.array([d["car"]["gate"], 1.2, 0.04]), r) for z in (-2.1, 2.1)]
        found.append((np.array(s["at"]) + r @ [0, 0, 1.35], gates))
    return found


def walk(name, out=OUT, verbose=True, extra=(), goals=(), body=BODY, stood=None):
    """`extra` adds solid boxes, `goals` adds (name, position, reach) that must be reachable, and
    `body` is the walker's half width in cells: 1 for a person, 2 for someone carrying a crate.
    `stood`, a set, is filled with every (cell, height) reached."""
    with open(f"{out}/{name}.json") as f:
        d = json.load(f)
    for other in JOINED.get(name, ()):
        with open(f"{out}/{other}.json") as f:
            e = json.load(f)
        for k in ("points", "colliders", "spawns"):
            d[k] = d[k] + e[k]
    pts = {p["name"]: p for p in d["points"]}
    boxes = list(extra)
    for c in d["colliders"]:
        at, half, r = np.array(c["at"]), np.array(c["half"]), rot(c["rot"])
        p = pts.get(c["point"])
        if p and p["kind"] in ("door", "bay"):
            continue
        boxes.append((at, half, r))
        if p and p["kind"] == "lift" and half[1] < 0.3:  # platform at the far end too
            boxes.append((at + p["travel"], half, r))
    trams = tram_stops(out) if "vantry" in [name, *JOINED.get(name, [])] else []
    boxes += [g for _, gates in trams for g in gates]
    col = Columns(boxes)

    def clear(c, y):
        for i in range(-body, body + 1):
            for k in range(-body, body + 1):
                for lo, hi in col.get((c[0] + i, c[1] + k), ()):
                    if lo < y + HEAD and hi > y + STEP + 0.02:
                        return False
        for lo, hi in col.get(c, ()):  # the end of a sloping box, inside the next one along
            if lo < y - 0.02 and hi > y + 0.02:
                return False
        return True

    floors, ok = {}, {}

    def levels(c):
        if c not in floors:
            floors[c] = sorted({round(hi, 3) for _, hi in col.get(c, ())})
        return floors[c]

    def stand(c, y):
        if (c, y) not in ok:
            ok[(c, y)] = clear(c, y)
        return ok[(c, y)]

    def nearest(at, reach):
        best = None
        n = int(reach / CELL) + 1
        c0 = (round(at[0] / CELL), round(at[2] / CELL))
        for i in range(-n, n + 1):
            for k in range(-n, n + 1):
                c = (c0[0] + i, c0[1] + k)
                for y in levels(c):
                    if -1.9 < y - at[1] < 0.6 and stand(c, y):
                        q = (i * i + k * k) * CELL * CELL + (y - at[1]) ** 2
                        if best is None or q < best[0]:
                            best = (q, c, y)
        return best and (best[1], best[2])

    links = collections.defaultdict(list)
    for p in d["points"]:
        if p["kind"] in ("lift", "ladder") and any(p["travel"]):
            if p["kind"] == "lift":
                a = next((np.array(c["at"]) + [0, c["half"][1], 0] for c in d["colliders"] if c["point"] == p["name"] and c["half"][1] < 0.3),
                         np.array(p["origin"]))
            else:
                a = np.array(p["at"])
            s, e = nearest(a, 1.0), nearest(a + p["travel"], 1.2)
            if s and e:
                links[s].append(e)
                links[e].append(s)
    ends = [n for n in (nearest(at, 0.6) for at, _ in trams) if n]  # from one platform to the next by car
    for s, e in zip(ends, ends[1:]):
        links[s].append(e)
        links[e].append(s)
    start = [n for n in (nearest(s["at"], 0.6) for s in d["spawns"][:1]) if n]
    seen, q, drops = set(start), collections.deque(start), []
    while q:
        c, y = n = q.popleft()
        nxt = list(links.get(n, ()))
        for dc in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            e = (c[0] + dc[0], c[1] + dc[1])
            up = [v for v in levels(e) if abs(v - y) <= STEP]
            nxt += [(e, v) for v in up if stand(e, v)]
            land = name in GROUND and abs(GROUND[name](e[0] * CELL, e[1] * CELL) - y) <= STEP
            if not up and not land and clear(e, y) and not any(y - 3 < v <= y + STEP for v in levels(e)):
                drops.append((round(c[0] * CELL, 1), round(y, 1), round(c[1] * CELL, 1)))
        for m in nxt:
            if m not in seen:
                seen.add(m)
                q.append(m)
    if stood is not None:
        stood |= seen
    near = collections.defaultdict(list)
    for (c, y) in seen:
        near[c].append(y)

    def reached(at, reach, below=2.0):
        n = int(reach / CELL)
        c0 = (round(at[0] / CELL), round(at[2] / CELL))
        return any(-below < y - at[1] < 0.8 for i in range(-n, n + 1) for k in range(-n, n + 1) if i * i + k * k <= n * n
                   for y in near.get((c0[0] + i, c0[1] + k), ()))

    bad = [f"spawn {s['name']} unreachable" for s in d["spawns"] if "_origin_" not in s["name"] and not reached(s["at"], 0.6)]
    bad += [f"point {p['name']} unreachable" for p in d["points"] if not reached(p["at"], p["radius"])]
    bad += [f"{n} unreachable" for n, at, reach in goals if not reached(at, reach, 0.5)]  # on that floor, not under it
    if not start:
        bad.insert(0, "first spawn has no floor")
    if verbose:
        spots = sorted({(round(a / 4) * 4, b, round(c / 4) * 4) for a, b, c in drops})
        print(f"{name}: {len(seen) * CELL * CELL:.0f} m2 walkable, {len(d['points'])} points, {len(bad)} problems, {len(drops)} open-drop cells")
        for b in bad:
            print("  PROBLEM", b)
        for s in spots[:12]:
            print("  open drop near", s)
    return bad, drops


if __name__ == "__main__":
    sys.exit(1 if any([walk(n)[0] for n in sys.argv[1:]]) else 0)
