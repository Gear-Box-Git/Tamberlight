"""The Harrow ships against the flight data and their own rules: python -m unittest discover -s art/ships/drudge"""
import importlib
import os
import sys
import unittest
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
os.environ["SHIPKIT_QUICK"] = "1"
from drudge import harrow as H
from shipkit.mesh import set_lod

PARTS = {"reactor", "cooler", "shield", "long_drive", "air_plant", "scanner", "engines", "tanks"}


class Harrow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        set_lod(0)
        cls.ships = {n: importlib.import_module(n+".ship").build() for n in ("pick", "drudge", "slow_lorry")}

    def test_feet_and_lift_engines_are_where_the_flight_model_has_them(self):
        for n, s in self.ships.items():
            self.assertEqual(H.matches_flight(s), [], n)

    def test_all_eight_parts_can_be_reached(self):
        for n, s in self.ships.items():
            self.assertEqual({b["part"] for b in s.data["bays"]}, PARTS, n)
            self.assertLessEqual(PARTS, {t["use"] for t in s.data["terms"]}, n)

    def test_no_two_engines_share_a_name(self):
        for n, s in self.ships.items():
            names = [e["name"] for e in s.data["engines"]]
            self.assertEqual(len(names), len(set(names)), n)

    def test_stowed_feet_end_level_with_the_runner_floor(self):
        for n, s in self.ships.items():
            d, r = s.data, H.ron(n)
            floor = r["lift"][0][1]                              # lift engines end at the runner floor too
            for g in d["gear"]:
                travel = sum(m["axis"][1]*m["amount"]*-m["rest"] for m in d["motions"] if m["part"] in [g["name"]+k for k in ("", "_mid", "_foot")])
                self.assertAlmostEqual(g["pos"][1]+travel, floor, delta=.1, msg=f"{n} {g['name']}")

    def test_seams_follow_the_corners(self):
        h = H.Frame([(0, H.section(2, 4, 3, -2, -1, 2, 3)), (10, H.section(1, 2, 1, -1, -.5, .5, 1))], 5)
        for s, x in ((0, 4), (5, 3), (10, 2)):
            self.assertAlmostEqual(h.point(s, h.face(H.SIDE, .5))[0], x, 3)
            self.assertAlmostEqual(h.point(s, h.face(H.SIDE, .5, True))[0], -x, 3)
        self.assertTrue(np.allclose(np.linalg.det(h.on(5, h.face(H.SIDE, .5, True))[:3, :3]), 1))


if __name__ == "__main__":
    unittest.main()
