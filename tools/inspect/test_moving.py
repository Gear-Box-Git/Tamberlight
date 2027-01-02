"""`moving.py` tells a surface that flickers from an edge that only moved over, and leaves out what moves by itself."""
import unittest

import numpy as np

import moving


def wall():
    a = np.full((96, 128, 3), 180, np.int16)
    a[:, 60:] = 90
    a[30:33] = 20
    return a


def beside(a):
    """The same view from a hair to the side."""
    b = np.roll(a, 1, 1)
    b[:, 0] = a[:, 0]
    return b


def speckle(a):
    """Two surfaces in one plane: either shows, spot by spot."""
    a = a.copy()
    a[50:70, 20:40] = np.where(np.random.default_rng(1).random((20, 20, 1)) > 0.5, 20, 180)
    return a


class Moving(unittest.TestCase):
    def test_edges_that_move_over_are_fine(self):
        self.assertEqual(moving.compare(wall(), wall(), beside(wall()), 2).sum(), 0)

    def test_a_surface_that_flickers_is_found(self):
        self.assertGreater(moving.compare(wall(), wall(), speckle(beside(wall())), 2).sum(), 100)

    def test_a_screen_that_changes_by_itself_is_not(self):
        self.assertEqual(moving.compare(wall(), speckle(wall()), speckle(beside(wall())), 2).sum(), 0)


if __name__ == "__main__":
    unittest.main()
