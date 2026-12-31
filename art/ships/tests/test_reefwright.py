"""The finished Fry, Conger and Shoal against the flight data, the kit's own checks and the maker's rules."""
import json
import os
import re
import sys
import unittest
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import check

ROOT = os.path.join(HERE, "..", "..", "..")
SHIPS = ("fry", "conger", "shoal")
PARTS = {"reactor", "cooler", "shield", "drive", "air", "scanner", "engines", "tanks"}


def numbers(text):
    return np.array([[float(v) for v in re.findall(r"-?[\d.]+", t)] for t in re.findall(r"\(([^()]*)\)", text)])


def paired(a, b):
    """Largest distance from any point of b to its nearest in a, and the two counts."""
    return max(np.linalg.norm(np.asarray(a)-p, axis=1).min() for p in b)


class Reefwright(unittest.TestCase):
    def each(self):
        for name in SHIPS:
            folder = os.path.join(ROOT, "client", "assets", "ships", name)
            with open(os.path.join(folder, name+".json")) as f, open(os.path.join(ROOT, "data", "ships", name+".ron")) as g:
                with self.subTest(name):
                    yield name, folder, json.load(f), g.read()

    def test_kit_checks_pass(self):
        for name, folder, _, _ in self.each():
            self.assertEqual(check.check(folder)[0], [])

    def test_engines_feet_and_size_match_the_flight_data(self):
        for name, folder, d, ron in self.each():
            size = numbers(re.search(r"size: (\([^)]*\))", ron)[1])[0]
            tol = size[0]*.01
            self.assertEqual(d["length"], size[0])
            lift = [e["pos"] for e in d["engines"] if e["kind"] == "lift"]
            want = numbers(re.search(r"nozzles: \[(.*?)\]", ron)[1])
            self.assertEqual(len(lift), len(want))
            self.assertLess(paired(lift, want), tol)
            feet, want = [g["pos"] for g in d["gear"]], numbers(re.search(r"feet: \[(.*?)\]", ron)[1])
            self.assertEqual(len(feet), len(want))
            self.assertLess(paired(feet, want), .05)
            box = [v for k, v in check.nodes(check.load(f"{folder}/{name}_out_lod0.glb")).items() if v[1] and not k.startswith(("gear_", "door_", "bay_"))]
            lo, hi = np.min([v[3] for v in box], 0), np.max([v[4] for v in box], 0)
            self.assertAlmostEqual(hi[0]-lo[0], size[2], delta=size[2]*.02)
            self.assertAlmostEqual(hi[1]-lo[1], size[1], delta=size[1]*.05)

    def test_all_eight_parts_can_be_reached_aboard(self):
        for _, _, d, _ in self.each():                         # check.py proves every switch point is walkable
            self.assertLessEqual(PARTS, {t["use"] for t in d["terms"]})

    def test_wings_have_flaps_rudders_and_heat_covers_on_both_sides(self):
        for _, _, d, _ in self.each():
            groups = [m["group"] for m in d["motions"]]
            for g in ("flap_left", "flap_right", "rudder_left", "rudder_right", "panels", "gear", "lift"):
                self.assertIn(g, groups)
            turns = {m["part"]: m for m in d["motions"]}
            for part, m in turns.items():
                if m["group"] == "flap_right":                  # +1 lifts the trailing edge on both sides
                    self.assertLess(m["axis"][0]*m["amount"], 0)
                    self.assertLess(turns[part.replace("right", "left")]["axis"][0]*m["amount"], 0)


if __name__ == "__main__":
    unittest.main()
