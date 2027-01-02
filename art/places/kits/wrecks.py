"""Small wrecks: ships of the game that came down or went silent, each a place of its own.

A wreck is drawn by the ship's own model, like the wreck of the Patience. The client bites ragged holes in it (client/places/place.gd
and crates/tl-client/src/tear.rs), puts its lamps out and lays the parts it lost near by. What is here makes that solid, and adds
torn plates, what the wind has blown over it, and things to find: the ship's last log and places for crates."""
import json
import math
import os

import numpy as np

from ..kit import drift
from ..kit.borrow import ROOT, Model
from ..kit.mesh import Mesh, rx, ry, rz
from ..kit.place import Place, quat
from ..kit.shell import boxes

GROUND = {"oru": (drift.SAND, "blown_sand"), "sill": (drift.ICE, "blown_snow"), "hale": (drift.DUST, "blown_dust")}
LAND = -0.2                     # the open ground, under a place's own zero
CASE = (0.95, 0.5, 0.55)        # a case of stores: wide, high, deep
LOOSE = ("light", "glass")


def spin(q):
    x, y, z, w = q
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                     [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                     [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])


class Wreck:
    """`turn` is heading, nose up and roll to the right, in degrees; `at` is where the ship's own middle is;
    on the ground its height is found: the lowest corner of any room lies just over the land.
    `bites` are (x, y, z, radius) in the ship's axes. `lost` maps a part of the model to where it lies, (x, y, z, heading, lean, roll),
    or to None if it is nowhere near. `moon` is None in open space, where nothing pulls and nothing has settled."""

    def __init__(self, name, model, moon=None, turn=(0, 0, 0), at=(0, 0, 0), bites=(), lost=None, gear=False, seed=1):
        self.p, self.model, self.moon = Place(name), model, moon
        self.ship = json.load(open(os.path.join(ROOT, f"assets/ships/{model}/{model}.json")))
        self.r, self.at = ry(turn[0]) @ rx(turn[1]) @ rz(-turn[2]), np.asarray(at, float)
        if moon:
            low = min((self.r @ np.array([x, y, z]))[1] for a in self.ship["rooms"] for x in (a["min"][0], a["max"][0]) for y in (a["min"][1],) for z in (a["min"][2], a["max"][2]))
            self.at[1] += LAND + 0.1 - low
        self.bites, self.lost, self.gear = [tuple(map(float, b)) for b in bites], lost or {}, gear
        self.g = np.random.default_rng(seed)
        self.m, self.heaps = Mesh(), 0
        self._ship()
        self._air()

    def out(self, q):
        """From the ship's axes to the place's."""
        return np.asarray(q, float) @ self.r.T + self.at

    def gone(self, q, k=0.9):
        q = np.atleast_2d(q)
        return np.any([np.linalg.norm(q - b[:3], axis=1) < b[3] * k for b in self.bites], 0) if self.bites else np.zeros(len(q), bool)

    def _ship(self):
        s, p = self.ship, self.p
        doors = {d["group"] for d in s["doors"]}
        p.ship = {"model": self.model, "open": sorted(doors), "dark": True, "turn": [round(float(v), 6) for v in quat(self.r)],
                  "at": [round(float(v), 4) for v in self.at], "bites": [list(b) for b in self.bites], "lost": []}
        if self.gear:
            p.ship["open"].append("gear")
        shapes = {}
        for x in Model(f"assets/ships/{self.model}/{self.model}_out_lod1.glb").surfaces():
            if x["material"]["name"].startswith(LOOSE) or (x["node"].startswith("gear") and not self.gear):
                continue
            shapes.setdefault(x["node"], []).append(x["pos"][x["idx"]])
        home = {n: t[:3, 3] for n, _, t in Model(f"assets/ships/{self.model}/{self.model}_out_lod1.glb").nodes()}
        for part, lies in self.lost.items():
            one = {"part": part}
            if lies:
                r, at = ry(lies[3]) @ rx(lies[4]) @ rz(lies[5]), np.array(lies[:3], float)
                one |= {"turn": [round(float(v), 6) for v in quat(r)], "at": [round(float(v), 4) for v in at]}
                own = np.concatenate(shapes[part]).reshape(-1, 3) - home[part]
                lo, hi = own.min(0), own.max(0)
                fits = list(boxes(own.reshape(-1, 3, 3), thick=0.2, pitch=0.5, full=0.8, least=0.8)) or [(np.maximum(hi - lo, 0.1), (lo + hi) / 2, np.eye(3))]
                for size, mid, turn in fits:
                    p.collide(size, r @ mid + at, r @ turn)
            p.ship["lost"].append(one)
        self.solid = [(np.array(x["pos"]), np.array(x["half"]), spin(x["quat"])) for x in s["solids"] if x["door"] is None]
        # its rooms, without the walls that are gone
        for x in s["solids"]:
            if x["door"] is None or x["when"] == "open":        # every door stands open, and its steps are out
                self._solid(2 * np.array(x["half"]), np.array(x["pos"]), spin(x["quat"]))
        rooms = [(np.array(r["min"]), np.array(r["max"])) for r in s["rooms"]]
        skin = np.concatenate([t for n, ts in shapes.items() if n not in self.lost and not n.startswith("door_") for t in ts])
        mid = skin.mean(1)
        skin = skin[~np.any([((mid > a + 0.1) & (mid < b - 0.1)).all(1) for a, b in rooms], 0)]
        k = np.linspace(-0.5, 0.5, 7)
        # Nothing stands in a doorway: what closes it is a door, and that is open.
        self.ways = [(np.array(d["pos"]) + [0, d["size"][1] / 2, 0], d["size"]) for d in s["doors"]]
        self.outer = [m for (m, _), d in zip(self.ways, s["doors"]) if "outside" in d["joins"]]
        for size, at, turn in boxes(skin, thick=0.2, pitch=0.6, full=0.88, least=1.2):
            spots = np.array([(a, 0, c) for a in k for c in k]) * size @ turn.T + at
            if not any(((spots > a + 0.25) & (spots < b - 0.25)).all(1).any() for a, b in rooms):
                self._solid(size, at, turn, self.ways)

    def _solid(self, size, at, turn, ways=()):
        """One box, in smaller ones round a hole and round the doorways `ways`."""
        size = np.array(size, float)      # a copy: it is halved below
        reach = np.linalg.norm(size) / 2
        if not any(np.linalg.norm(at - np.array(b[:3])) < b[3] + reach for b in self.bites) and \
                not any(np.linalg.norm(at - m) < reach + math.hypot(*wide) / 2 + 0.6 for m, wide in ways):
            self.p.collide(size, self.out(at), self.r @ turn)
            return
        k = int(np.argmax(size))
        if size[k] < 0.7:
            half = np.abs(turn) @ (size / 2)
            # A door is as wide along the ship as it is in `size`, and faces out to the side; the front and back ones the other way.
            if not self.gone(at)[0] and not any((np.abs(at - m) - half < [wide[0] / 2, wide[1] / 2, wide[0] / 2]).all() for m, wide in ways):
                self.p.collide(size, self.out(at), self.r @ turn)
            return
        step = np.zeros(3)
        step[k] = size[k] / 4
        size[k] /= 2
        for s in (-1, 1):
            self._solid(size, at + turn @ (s * step), turn, ways)


    def _air(self):
        """Torn open: what air there is comes from outside."""
        for x in self.ship["rooms"]:
            a, b = np.array(x["min"]), np.array(x["max"])
            half = np.array([abs(self.r[i]) @ ((b - a) / 2) for i in range(3)])
            self.p.volume("torn_" + x["name"], "torn", self.out((a + b) / 2), 2 * half)

    # ---- round it --------------------------------------------------------
    def plate(self, at, size, rot, mat="hull_grey", color=0.7):
        """A torn piece of plating: bent along its middle, one end ragged, with two ribs on its back."""
        w, d = size
        n = 7
        g = self.g
        edge = [(w * (i / n - 0.5), d * (0.5 - 0.35 * g.random())) for i in range(n + 1)]
        lower = [(w / 2, -d / 2 + 0.12 * d * g.random()), (-w / 2, -d / 2)]
        bend = 0.16 * (g.random() - 0.3) * d
        m = Mesh().prism(mat, [(a, b) for a, b in edge] + lower, 0.03, color=color)
        for s in (-0.28, 0.25):
            m.box("steel_dark", (0.06, 0.09, d * 0.82), (w * s, -0.06, -0.04 * d), bevel=0.01, color=0.8)
        for parts in m.parts.values():
            for ps in parts:
                ps[0][:, 1] += bend * (2 * ps[0][:, 0] / w) ** 2
        m.collide((w * 0.9, 0.12, d * 0.85), (0, 0, 0))
        self.m.merge(m, np.asarray(at, float), rot)

    def scatter(self, n, mid, wide, size=(0.5, 2.2), mat="hull_grey", color=0.7, clear=3.0):
        """Plates on the ground round `mid`, or adrift."""
        g = self.g
        for _ in range(n):
            while True:
                a, far = g.random() * 2 * math.pi, clear + (wide - clear) * g.random() ** 0.7
                at = np.array([mid[0] + math.cos(a) * far, 0.0, mid[1] + math.sin(a) * far])
                if not self.near(at, 0.9):
                    break
            s = g.uniform(*size)
            if self.moon:
                at[1] = LAND + 0.02 + 0.03 * s
                rot = ry(360 * g.random()) @ rx(g.normal() * 5) @ rz(g.normal() * 5)
            else:
                at[1] = (g.random() - 0.5) * wide * 0.8
                rot = ry(360 * g.random()) @ rx(360 * g.random()) @ rz(360 * g.random())
            self.plate(at, (s, s * g.uniform(0.6, 1.5)), rot, mat, tuple(np.broadcast_to(color, 3) * g.uniform(0.75, 1.1)))

    def near(self, at, gap):
        """Is this under or in the ship?"""
        q = (np.asarray(at, float) - self.at) @ self.r
        rooms = self.ship["rooms"]
        return any(r["min"][0] - gap - 1 < q[0] < r["max"][0] + gap + 1 and r["min"][2] - gap - 2 < q[2] < r["max"][2] + gap + 2 for r in rooms)

    def heap(self, x, z, wide, deep, high, yaw=0.0, lee=0.35):
        """Sand, snow or dust blown against her: steep on one side, a long tail on the other. It can be walked over."""
        kind, mat = GROUND[self.moon]
        color = drift.lie(self.p, kind)["color"]
        g, r = self.g, ry(yaw)
        waves = [(*(g.normal(size=2) * s), g.random() * 6.28, a) for s, a in ((0.35, 0.07), (0.8, 0.035), (1.7, 0.012))]

        # The wind keeps the ways in clear: round each low hole and each way out it has scoured the heap away.
        open_at = [(self.out(b[:3]), b[3]) for b in self.bites] + [(self.out(m), 1.2) for m in self.outer]
        open_at = [(c[[0, 2]], k) for c, k in open_at if c[1] - k < LAND + 1.8]

        def clear(a, b):
            q = (r @ [a * wide / 2, 0, b * deep / 2])[[0, 2]] + [x, z]
            t = min((np.clip((np.linalg.norm(q - c) - 0.9 * k) / 1.8, 0, 1) for c, k in open_at), default=1.0)
            return t * t * (3 - 2 * t)

        def top(a, b):
            k = math.hypot(a, b - lee * (1 - min(a * a, 1)) * 0.5)
            soft = max(1 - k * k, 0) ** 1.4
            return high * soft * clear(a, b) * (1 + sum(w[3] * math.sin(w[0] * a * wide + w[1] * b * deep + w[2]) for w in waves)) - 0.06 * (1 - soft)

        def f(u, v):
            b, a = (2 * u - 1) * 1.15, (2 * v - 1) * 1.15
            return a * wide / 2, self._outside(np.array([x, 0, z]) + r @ [a * wide / 2, top(a, b) + LAND, b * deep / 2]), b * deep / 2
        q = Mesh().sheet(mat, f, 50, 50, color=color, both=False, uv=None)
        self.heaps += 1
        spot = np.array([x, 0.0, z])
        m = Mesh().merge(q, spot, r)
        drift.lay(m)
        n = 9
        cell = np.array([wide, deep]) * 2 / n
        for i in range(n):
            for j in range(n):
                a, b = (2 * (i + 0.5) / n - 1), (2 * (j + 0.5) / n - 1)
                h = top(a, b)
                lie = spot + r @ [a * wide / 2, h + LAND, b * deep / 2]
                if h < 0.06 or self._outside(lie) < lie[1]:
                    continue
                e = 1e-3
                nx, nz = -(top(a + e, b) - top(a - e, b)) / (e * wide), -(top(a, b + e) - top(a, b - e)) / (e * deep)
                up = np.array([nx, 1, nz]) / math.sqrt(nx * nx + nz * nz + 1)
                side = np.cross(up, [0, 0, 1.0])
                side /= np.linalg.norm(side)
                rot = np.stack([side, up, np.cross(side, up)], 1)
                c = np.array([a * wide / 2, h + LAND, b * deep / 2])
                m.collide((cell[0] / 2 / max(side[0], 0.5) * 1.08, 0.5, cell[1] / 2 / max(up[1], 0.5) * 1.08), spot + r @ (c - up * 0.25), r @ rot)
        self.p.own_mesh(f"heap_{self.heaps}", m)

    def _outside(self, at):
        """How high sand that blew to here may lie: under her floor where it would else fill a room."""
        y = at[1]
        for room in sorted(self.ship["rooms"], key=lambda a: -a["min"][1]):
            lo, hi = np.array(room["min"]) - [0.15, 0.25, 0.15], np.array(room["max"]) + [0.15, 0.2, 0.15]
            a, along = (np.array([at[0], 0, at[2]]) - self.at) @ self.r, self.r[1]
            # Where the upright line through here goes in and out of the room.
            with np.errstate(divide="ignore"):
                t = np.stack([(lo - a) / along, (hi - a) / along])
            low, high = t.min(0).max(), t.max(0).min()
            if low < high and y > low:
                y = low
        return y

    # ---- what is in it -----------------------------------------------------
    def log(self, seat="seat_pilot"):
        """The ship's last log, at the pilot's seat. data/world/wrecks.ron has the words."""
        s = next(x for x in self.ship["seats"] if x["name"] == seat)
        by = np.array(s["pos"], float) - 0.9 * np.array(s["faces"], float)
        spots = [np.array([x, a["min"][1], z]) for a in self.ship["rooms"] if abs(a["min"][1] - s["pos"][1]) < 1.6
                 for x in np.arange(a["min"][0] + 0.35, a["max"][0] - 0.3, 0.1) for z in np.arange(a["min"][2] + 0.35, a["max"][2] - 0.3, 0.1)]
        # Behind it, as near as somebody can stand.
        at = next(q for q in sorted(spots, key=lambda q: np.linalg.norm((q - by)[[0, 2]])) if self._free(q + [0, 0.95, 0], np.eye(3), (0.62, 1.5, 0.62)))
        self.p.point("term_log", "terminal", self.out(at), 2.0, label="Ship's log")
        return self

    def finds(self, *outside, inside=1):
        """Cases that somebody may open: on the ground at (x, z), and `inside` more on the floors of her rooms, where there is room
        to stand before them: so many, or the names of the rooms. Each has a point `term_find_N`. The client shows the group `off_term_find_N` until it has been
        opened and `on_term_find_N` after: crates/tl-server/src/wrecks.rs."""
        spots = [self._ground_spot(x, z, self.g.integers(360)) for x, z in outside] + self._floor_spots(inside)
        for i, (at, r) in enumerate(spots):
            name = f"term_find_{i + 1}"
            base, shut, ajar = Mesh(), Mesh(), Mesh()
            w, h, d = CASE
            for y, x, z, size in ((0.02, 0, 0, (w, 0.04, d)), (h / 2, 0, d / 2 - 0.02, (w, h, 0.04)), (h / 2, 0, 0.02 - d / 2, (w, h, 0.04)),
                                  (h / 2, w / 2 - 0.02, 0, (0.04, h, d)), (h / 2, 0.02 - w / 2, 0, (0.04, h, d))):
                base.box("hull_orange", size, (x, y, z), bevel=0.008, color=(0.72, 0.66, 0.6))
            for x in (-0.3, 0.3):
                base.box("steel_dark", (0.07, h * 0.96, d + 0.03), (x, h * 0.48, 0), bevel=0.008)
            base.text("paint_white", "SALVAGE" if i % 2 else "STORES", 0.1, (0, h * 0.5, d / 2 + 0.003), depth=0.003)
            lid = Mesh().box("hull_orange", (w + 0.03, 0.06, d + 0.03), (0, 0.03, 0), bevel=0.012, color=(0.72, 0.66, 0.6))
            for x in (-0.3, 0.3):
                lid.box("steel_dark", (0.075, 0.07, d + 0.05), (x, 0.03, 0), bevel=0.008)
                lid.box("steel", (0.05, 0.1, 0.03), (x, -0.02, d / 2 + 0.03), bevel=0.005)
            shut.merge(lid, (0, h, 0))
            ajar.merge(lid, (0, h - 0.04, -d / 2 - 0.05), rx(-104))
            for mesh, group in ((base, ""), (shut, f"off_{name}"), (ajar, f"on_{name}")):
                self.p.own_mesh(f"{'case' if not group else group}_{i + 1}", Mesh().merge(mesh, at, r), group=group, far=90)
            self.p.collide((w, h, d), at + r @ [0, h / 2, 0], r)
            self.p.point(name, "terminal", at + r @ [0, 0, d / 2 + 0.5], 2.0, label="Salvage")
            self.p.points[-1].update(moves=True, seconds=0.4, origin=at, turn=-104.0)
        return self

    def _ground_spot(self, x, z, yaw):
        """A case on the ground, turned so that somebody can stand before it: what hangs off her side is low in places."""
        body = np.array([(a, y, b) for a in (-0.35, 0, 0.35) for y in np.arange(0.25, 1.9, 0.12) for b in (-0.35, 0, 0.35)])
        for k in range(24 * 20):
            r = ry(float(yaw + 15 * k))
            at = np.array([x, 0, z]) * (1 + 0.25 * (k // 24) / math.hypot(x, z)) + [0, LAND, 0]      # a little further off, if it has to be
            q = at + r @ [0, 0, CASE[2] / 2 + 0.5] + body
            if not any((np.abs((q - c) @ np.asarray(t)) < h).all(1).any() for c, h, t, *_ in self.p.colliders):
                return at, r
        raise ValueError(f"{self.p.name}: nobody can stand by a case at {x}, {z}")

    def _free(self, at, r, size):
        """Is there room for this box, in the ship's axes, with her floor whole under it?"""
        k = [np.linspace(-0.5, 0.5, 4) * s for s in size]
        q = np.array([(a, b, c) for a in k[0] for b in k[1] for c in k[2]]) @ r.T + at
        if self.gone(q + [0, -size[1] / 2, 0], 1.25).any():
            return False
        return not any((np.abs((q - c) @ t) < h).all(1).any() for c, h, t in self.solid)

    def _floor_spots(self, n):
        """Where a case fits on a floor of hers, in the rooms with the most space first, one in each while there are enough."""
        doors = [np.array(d["pos"]) for d in self.ship["doors"]]
        rooms = sorted((r for r in self.ship["rooms"] if not r["name"].startswith(("cockpit", "stairs", "lift", "wash"))),
                       key=lambda r: -(r["max"][0] - r["min"][0]) * (r["max"][2] - r["min"][2]))
        found = []
        if not isinstance(n, int):
            rooms = [next(r for r in rooms if r["name"] == name) for name in n]
            n = len(n)
        for lap in range(n):
            for a in rooms:
                if len(found) == n:
                    return found
                lo, hi = np.array(a["min"]), np.array(a["max"])
                tries = [(x, z, yaw) for x in np.arange(lo[0] + 0.45, hi[0] - 0.4, 0.2) for z in np.arange(lo[2] + 0.45, hi[2] - 0.4, 0.2) for yaw in (0, 90, 180, 270)]
                for i in self.g.permutation(len(tries)):
                    x, z, yaw = tries[i]
                    r, at = ry(yaw), np.array([x, lo[1], z])
                    before = at + r @ [0, 0.95, CASE[2] / 2 + 0.4]
                    if any(np.linalg.norm((d - at)[[0, 2]]) < 1.0 for d in doors) or any(np.linalg.norm(self.out(at) - f[0]) < 2.0 for f in found):
                        continue
                    if self._free(at + [0, 0.1 + CASE[1] / 2, 0], r, (CASE[0] + 0.06, CASE[1], CASE[2] + 0.1)) and self._free(before, r, (0.6, 1.5, 0.6)) \
                            and (lo + 0.3 < before)[[0, 2]].all() and (before < hi - 0.3)[[0, 2]].all():
                        found.append((self.out(at), self.r @ r))
                        break
        assert len(found) == n, f"{self.p.name}: room for {len(found)} of {n} cases"
        return found

    def arrive(self, x, z, yaw):
        """Where somebody stands or floats who comes here in test mode."""
        self.p.spawn("arrive_1", (x, LAND if self.moon else 0.0, z), yaw)
        return self

    def done(self):
        if self.m.parts:
            self.p.own_mesh("torn_plates", self.m)
        return self.p
