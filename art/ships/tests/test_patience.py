"""The Patience's side armour: a saw joint needs both its plates, or the notch between them shows the frame."""
import os
import sys
import unittest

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


if __name__ == "__main__":
    unittest.main()
