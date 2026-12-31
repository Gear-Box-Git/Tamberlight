"""Every finished ship must pass the checker. Run it on all of them, whoever built them, after changing the checker."""
import glob
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import check                                            # noqa: E402

SHIPS = os.path.join(HERE, "..", "..", "..", "client", "assets", "ships")


class EveryShip(unittest.TestCase):
    def test_passes_the_checker(self):
        folders = sorted(os.path.dirname(p) for p in glob.glob(os.path.join(SHIPS, "*", "*_out_lod0.glb")))
        self.assertGreater(len(folders), 10)
        for f in folders:
            with self.subTest(ship=os.path.basename(f)):
                self.assertEqual(check.check(f)[0], [])


if __name__ == "__main__":
    unittest.main()
