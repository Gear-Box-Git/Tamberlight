"""python -m unittest art.places.test_pits     The bays with a sliding roof, held to docs/HANGARS.md. Needs only the committed files."""
import json
import unittest

import numpy as np

from .check import rot
from .kit.place import OUT

# name: inner (wide, long, high) at least, outer (wide, long, high) at most, and the largest ship it takes
SIZES = {"pit_small": ((26, 32, 10), (34, 46, 14), (17, 6, 24)), "pit_medium": ((46, 62, 16), (56, 76, 20), (40, 12, 55))}


def boxes(name, opened):
    """Every solid box as (low, high, point), with the roof open if `opened`."""
    with open(f"{OUT}/{name}.json") as f:
        d = json.load(f)
    travel = {p["name"]: np.array(p["travel"]) for p in d["points"] if p["name"].startswith("door_main_")}
    for c in d["colliders"]:
        at = np.array(c["at"]) + (travel.get(c["point"], 0) if opened else 0)
        e = np.abs(rot(c["rot"])) @ c["half"]
        yield at - e, at + e, c["point"]


class Pits(unittest.TestCase):
    def test_the_open_roof_leaves_the_whole_bay_clear_to_the_sky(self):
        for n, (inner, *_) in SIZES.items():
            hw, hl = inner[0] / 2, inner[1] / 2
            for lo, hi, point in boxes(n, True):
                if hi[1] > inner[2] + 0.2:
                    over = lo[0] < hw - 0.01 and hi[0] > -hw + 0.01 and lo[2] < hl - 0.01 and hi[2] > -hl + 0.01
                    self.assertFalse(over, f"{n}: {point or 'something'} is over the pad at {lo} to {hi}")

    def test_the_shut_roof_covers_the_bay(self):
        for n, (inner, *_) in SIZES.items():
            leaves = [(lo, hi) for lo, hi, p in boxes(n, False) if p.startswith("door_main_")]
            for x in np.linspace(-inner[0] / 2, inner[0] / 2, 41):
                for z in np.linspace(-inner[1] / 2, inner[1] / 2, 81):
                    self.assertTrue(any(lo[0] <= x <= hi[0] and lo[2] <= z <= hi[2] for lo, hi in leaves), f"{n}: no roof over {x:.1f}, {z:.1f}")

    def test_sizes(self):
        for n, (inner, outer, (w, h, long)) in SIZES.items():
            with self.subTest(n):
                for opened in (False, True):
                    b = list(boxes(n, opened))
                    lo, hi = np.min([q[0] for q in b], axis=0), np.max([q[1] for q in b], axis=0)
                    self.assertTrue(hi[0] - lo[0] <= outer[0] and hi[2] - lo[2] <= outer[1] and hi[1] <= outer[2], (n, lo, hi))
                # room for the ship: nothing solid in the space it stands in
                for lo, hi, p in boxes(n, False):
                    hit = lo[0] < w / 2 and hi[0] > -w / 2 and lo[1] < h and hi[1] > 0.05 and lo[2] < long / 2 and hi[2] > -long / 2
                    self.assertFalse(hit, f"{n}: {lo} to {hi} is where the ship stands")

    def test_the_names_the_game_looks_for(self):
        for n in SIZES:
            with open(f"{OUT}/{n}.json") as f:
                d = json.load(f)
            points = {p["name"] for p in d["points"]}
            self.assertLessEqual({"door_main_1", "door_ride_ring_a", "door_ride_ring_b", "ride_ring", "term_ship"}, points)
            self.assertLessEqual({"pad_1", "car_ring"}, {s["name"] for s in d["spawns"]})
            self.assertEqual({g for g in d["groups"].values() if g.startswith("home_")}, {f"home_{i}" for i in range(5, 23)})
            self.assertLessEqual(sum(light["shadow"] for light in d["lights"]), 8)


if __name__ == "__main__":
    unittest.main()
