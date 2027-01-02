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
                p.collide(np.maximum(hi - lo, 0.1), r @ ((lo + hi) / 2) + at, r)
            p.ship["lost"].append(one)
        # its rooms, without the walls that are gone
        for x in s["solids"]:
            if x["door"] is None:
                self._solid(2 * np.array(x["half"]), np.array(x["pos"]), spin(x["quat"]))
        rooms = [(np.array(r["min"]), np.array(r["max"])) for r in s["rooms"]]
        skin = np.concatenate([t for n, ts in shapes.items() if n not in self.lost and not n.startswith("door_") for t in ts])
        mid = skin.mean(1)
        skin = skin[~np.any([((mid > a + 0.1) & (mid < b - 0.1)).all(1) for a, b in rooms], 0)]
        k = np.linspace(-0.5, 0.5, 7)
        for size, at, turn in boxes(skin, thick=0.2, pitch=0.6, full=0.88, least=1.2):
            spots = np.array([(a, 0, c) for a in k for c in k]) * size @ turn.T + at
            if not any(((spots > a + 0.25) & (spots < b - 0.25)).all(1).any() for a, b in rooms):
                self._solid(size, at, turn)

    def _solid(self, size, at, turn):
        """One box, in smaller ones round a hole."""
        size = np.asarray(size, float)
        reach = np.linalg.norm(size) / 2
        if not any(np.linalg.norm(at - np.array(b[:3])) < b[3] + reach for b in self.bites):
            self.p.collide(size, self.out(at), self.r @ turn)
            return
        k = int(np.argmax(size))
        if size[k] < 0.7:
            if not self.gone(at)[0]:
                self.p.collide(size, self.out(at), self.r @ turn)
            return
        step = np.zeros(3)
        step[k] = size[k] / 4
        size[k] /= 2
        for s in (-1, 1):
            self._solid(size, at + turn @ (s * step), turn)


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

        def top(a, b):
            k = math.hypot(a, b - lee * (1 - min(a * a, 1)) * 0.5)
            soft = max(1 - k * k, 0) ** 1.4
            return high * soft * (1 + sum(w[3] * math.sin(w[0] * a * wide + w[1] * b * deep + w[2]) for w in waves)) - 0.06 * (1 - soft)

        def f(u, v):
            b, a = (2 * u - 1) * 1.15, (2 * v - 1) * 1.15
            return a * wide / 2, top(a, b) + LAND, b * deep / 2
        q = Mesh().sheet(mat, f, 34, 34, color=color, both=False, uv=None)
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
                if h < 0.06:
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

    # ---- what is in it -----------------------------------------------------
    def log(self, seat="seat_pilot"):
        """The ship's last log, at the pilot's seat. data/world/wrecks.ron has the words."""
        s = next(x for x in self.ship["seats"] if x["name"] == seat)
        room = min(self.ship["rooms"], key=lambda r: sum(max(r["min"][k] - s["pos"][k], 0, s["pos"][k] - r["max"][k]) for k in range(3)))
        at = np.array(s["pos"], float) - 0.9 * np.array(s["faces"], float)          # behind it, where somebody can stand
        self.p.point("term_log", "terminal", self.out((at[0], room["min"][1], at[2])), 2.0, label="Ship's log")
        return self

    def finds(self, *spots):
        """Where crates may lie: on the ground (x, z), or adrift in the ship's own axes (x, y, z)."""
        for i, q in enumerate(spots):
            at = (q[0], LAND + 0.01, q[1]) if self.moon else self.out(q)
            self.p.spawn(f"find_{i + 1}", at, float(self.g.integers(360)))
        return self

    def arrive(self, x, z, yaw):
        """Where somebody stands or floats who comes here in test mode."""
        self.p.spawn("arrive_1", (x, LAND if self.moon else 0.0, z), yaw)
        return self

    def done(self):
        if self.m.parts:
            self.p.own_mesh("torn_plates", self.m)
        return self.p
