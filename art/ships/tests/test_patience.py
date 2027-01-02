"""The Patience's side armour: a saw joint needs both its plates, or the notch between them shows the frame."""
import os
import sys
import unittest

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from patience import ship                               # noqa: E402


def lone_teeth(cells):
    """Toothed plate ends that the plate beyond does not answer."""
    ends = {(round(c[1], 5), c[2], c[3]) for c in cells if c[6]}
    starts = {(round(c[0], 5), c[2], c[3]) for c in cells if c[5]}
    return ends ^ starts


class Armour(unittest.TestCase):
    def test_no_saw_joint_ends_beside_an_opening(self):
        for wreck in (False, True):
            with self.subTest(wreck=wreck):
                cells = ship.plan(wreck).cells
                self.assertTrue(any(c[5] for c in cells), "the plates are still saw cut")
                self.assertEqual(lone_teeth(cells), set())

    def test_an_unmended_notch_is_seen(self):
        plate = lambda a, b, low, high: (a, b, .1, .2, 0, low, high)
        self.assertTrue(lone_teeth([plate(0, 1, False, True), plate(1, 2, False, False)]))

    def test_every_window_has_a_whole_plate_round_it(self):
        for wreck in (False, True):
            with self.subTest(wreck=wreck):
                lit = next(p for p in ship.build(wreck).parts if p.name == "windows_hull")
                fits = ship.on_plate(wreck)                     # after the build, which decides what the wreck has lost
                panes = [np.array([lit.v[i] for i in f[0]]) for f in lit.f if f[1] in ("lightwarm", ship.DEAD)]
                self.assertGreater(len(panes), 100)
                for p in panes:
                    x, y, z = p.mean(0)
                    s, q = ship.S(y), ship.Q(y, z, x < 0)       # of the frame; the armour stands off it, so look nearby
                    near, q = min((np.linalg.norm(p.mean(0)-ship.HULL.point(s, q+d, ship.LIFT)), q+d) for d in np.linspace(-.003, .003, 61))
                    self.assertTrue(fits(s, q, .5, .31/ship.HULL.perimeter(s)), (x, y, z))
                    self.assertLess(near, .2, "it lies on the armour")


if __name__ == "__main__":
    unittest.main()
