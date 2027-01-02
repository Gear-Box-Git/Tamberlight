"""Empty suits in lockers are the suit that people wear. They used to be tubes and boxes, one kind in each ship."""
import glob
import os
import re
import sys
import unittest
import numpy as np

SHIPS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, SHIPS)
from shipkit import pressure_suit as S


class Suits(unittest.TestCase):
    def test_stands_in_a_locker(self):
        for body, high in (("m", 1.9), ("f", 1.8), ("m2", 1.9), ("f2", 1.75)):
            with self.subTest(body):
                m = S.suit("#C9A23A", "#E8E8E4", body)
                v = np.asarray(m.v)
                self.assertAlmostEqual(v[:, 2].min(), 0, delta=.002)
                self.assertLess(v[:, 2].max(), high)
                self.assertLess(np.ptp(v[:, 0]), .66)
                self.assertLess(len(m.f), 20500)
                self.assertTrue(1.3 < S.neck(body) < 1.7)

    def test_wears_its_own_pictures(self):
        """Every piece but the dark ones keeps its place on the suit's pictures, where the folds and seams are."""
        m = S.suit("#C9A23A", "#E8E8E4")
        looks = {mat for _, mat, *_ in m.f}
        self.assertEqual(looks - {S.VISOR, S.DARK}, {"worn", "worn:#C9A23A:cloth", "worn:#E8E8E4:plate"})
        self.assertTrue(all(uv is not None for _, mat, _, uv in m.f if mat.startswith("worn")))
        self.assertEqual(S.tint("worn")[3], 0)

    def test_without_helmet_or_pack(self):
        whole, bare = S.suit(), S.suit(leave=("helmet", "pack"))
        self.assertLess(np.asarray(bare.v)[:, 2].max(), np.asarray(whole.v)[:, 2].max()-.15)
        self.assertLess(np.asarray(bare.v)[:, 1].max(), np.asarray(whole.v)[:, 1].max()-.05)
        self.assertNotIn(S.VISOR, {mat for _, mat, *_ in bare.f})

    def test_nobody_models_one_by_hand(self):
        for path in glob.glob(os.path.join(SHIPS, "*", "*.py")):
            text = open(path, encoding="utf-8").read()
            for name, body in re.findall(r"^def (suit|helmet)\(.*?\n(.*?)(?=^\S|\Z)", text, re.S | re.M):
                if "shipkit" not in path:
                    self.assertIn("pressure_suit", body, f"{name} in {os.path.relpath(path, SHIPS)} is a shape of its own")


if __name__ == "__main__":
    unittest.main()
