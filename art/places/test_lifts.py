"""Every lift can be sent from inside it and called from each landing, and nobody can step off it half way or walk in under it.
python -m unittest art.places.test_lifts     Needs only the committed files. That each one goes there and back is crates/tl-server/tests/lifts.rs."""
import glob
import json
import os
import unittest

import numpy as np
from .kit.mesh import ry

HERE = os.path.join(os.path.dirname(__file__), "../../client/assets/places")
WAITS = {("corrin_hangar", "lift_freight")}  # being rebuilt: it gets its buttons with its new shaft
OPEN = {("ostrell_motor_pool", "lift_hoist")}  # a hoist for vehicles on an open floor, 1.8 m high
REACH, HIGH = 1.6, (0.85, 1.45)


def lifts():
    for f in sorted(glob.glob(HERE + "/*.json")):
        d = json.load(open(f))
        for p in d.get("points", []):
            if p["kind"] == "lift" and p.get("moves") and not p["name"].startswith("ride_"):
                yield d, p, os.path.basename(f)[:-5] + " " + p["name"]


def unquat(q):
    x, y, z, w = q
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                     [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                     [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])


class Solid:
    """Everything solid near a lift while it is at `at`, its landing doors shut."""

    def __init__(self, d, lift, at):
        go, mid = np.array(lift["travel"], float), np.array(lift["origin"], float)
        near = [b for b in d["colliders"] if np.linalg.norm(np.maximum(np.abs(np.array(b["at"]) - mid - go * np.clip((b["at"][1] - mid[1]) / go[1], 0, 1)) - np.linalg.norm(b["half"]), 0)) < 5]
        self.names = [b["point"] for b in near]
        self.at = np.array([np.array(b["at"]) + (go * at if b["point"] == lift["name"] else 0) for b in near])
        self.half, self.turn = np.array([b["half"] for b in near]), np.array([unquat(b["rot"]) for b in near])

    def hit(self, points, r=0.0):
        """The names of what any of the points is in."""
        q = np.atleast_2d(points)[:, None] - self.at
        inside = (np.abs(np.einsum("pbi,bij->pbj", q, self.turn)) <= self.half + r).all(-1).any(0)
        return {n or "wall" for n, i in zip(self.names, inside) if i}


def floors(p):
    return [np.array(p["origin"]) + np.array(p["travel"]) * k for k in (0, 1)]


def sent_and_called(d, p):
    assert len(p.get("stops", [])) == 2 and all(0 < len(s) <= 14 for s in p["stops"]), "both floors have a name"
    car = [q for q in p["panels"] if q["rides"]]
    assert car and all(sorted(q["buttons"]) == [0, 1] for q in car), "the car has a button for every floor"
    if (d["name"], p["name"]) not in OPEN:
        calls = [q["buttons"] for q in p["panels"] if not q["rides"]]
        assert sorted(calls) == [[0], [1]], "every landing has a button to call it"
    for q in p["panels"]:
        level = 0 if q["rides"] else q["buttons"][0] if len(q["buttons"]) == 1 else 0
        for k in ((0, 1) if q["rides"] else (level,)):
            solid = Solid(d, p, k)
            at = np.array(q["at"]) + (np.array(p["travel"]) * k if q["rides"] else 0)
            out = ry(q["yaw"]) @ np.array([0, 0, 1.0])
            foot = floors(p)[k][1]
            high = at[1] - foot
            assert HIGH[0] < high < HIGH[1], f"its button hangs {high:.2f} m up"
            # Somebody stands before it: a body 0.6 m wide, 0.5 m from the plate, with a floor to stand on.
            stand = at + out * 0.5
            body = [stand + [x, foot - at[1] + y, z] for x in (-0.25, 0, 0.25) for z in (-0.25, 0, 0.25) for y in (0.5, 1.1, 1.7)]
            hits = solid.hit(body)
            assert not hits, f"{hits} stands where a person would at {stand.round(2)}, floor {k}"
            if d["name"] != "hale_prison" or k == 1 or q["rides"]:  # the mine's floor below is rock, not a box
                ground = stand.copy()
                ground[1] = foot
                assert solid.hit([ground - [0, y, 0] for y in np.arange(-0.1, 0.35, 0.05)]) or abs(foot) < 0.2, f"no floor before the button at {stand.round(2)}"
            # Nothing hides it from there.
            eye = at + out * 0.5 + [0, foot - at[1] + 1.6, 0]
            assert not solid.hit([eye + (at + out * 0.04 - eye) * t for t in np.linspace(0.05, 0.9, 12)]), "something stands before the button"


def no_way_off(d, p):
    half = max(b["half"][0] for b in d["colliders"] if b["point"] == p["name"] and b["half"][1] < 0.12 and b["half"][0] > 0.8)
    high = abs(p["travel"][1])
    low = min(floors(p), key=lambda f: f[1])
    for k in np.linspace(0, 1, 2 + int(high / 0.4)):
        solid = Solid(d, p, k)
        at = floors(p)[0] + np.array(p["travel"]) * k
        away = min(k, 1 - k) * high
        for a in np.arange(0, 360, 90):
            for side in np.arange(-half + 0.3, half - 0.25, 0.3):
                way, along = ry(a) @ np.array([0, 0, 1.0]), ry(a) @ np.array([1.0, 0, 0])
                line = [at + along * side + way * (half - 0.35 + s) for s in np.arange(0, 1.3, 0.06)]
                if away > 0.5:  # a rider: stopped at knee, hip or chest before they are over the edge
                    assert solid.hit([q + [0, y, 0] for q in line for y in (0.5, 1.0, 1.5)], 0.03), f"a way off at {(at + way * half).round(1)}, {away:.1f} m from a landing"
                down = at[1] - low[1]
                if down > 1.0:  # somebody at the bottom, while it is up
                    line = [q - [0, down, 0] for q in line]
                    assert solid.hit([q + [0, y, 0] for q in line for y in (0.5, 1.0)], 0.03), f"a way in under it at {(low + way * half).round(1)}"


class Lifts(unittest.TestCase):
    def every(self, check, but):
        seen = 0
        for d, p, name in lifts():
            if (d["name"], p["name"]) not in but:
                seen += 1
                with self.subTest(name):
                    check(d, p)
        self.assertGreater(seen, 9)

    def test_each_can_be_sent_and_called(self):
        self.every(sent_and_called, WAITS)

    def test_nobody_steps_off_half_way_or_under_it(self):
        self.every(no_way_off, WAITS | OPEN)


if __name__ == "__main__":
    unittest.main()
