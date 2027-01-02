"""Nothing flickers: a bolt level with its frame is lifted out of it when a model is written, and doors that slide into a wall keep
their handle and window as they were drawn. Reported from the Tern on 2 January 2027."""
import os
import sys
import tempfile
import unittest

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, ".."), os.path.join(HERE, "../../../tools/inspect")]
import bpy  # noqa: E402,F401
import level  # noqa: E402
import measure  # noqa: E402
from shipkit import prims as P  # noqa: E402
from shipkit.mats import GREEN, RED  # noqa: E402
from shipkit.ship import Ship  # noqa: E402


def first(m, x, z, way):
    """The material and depth of what somebody in front of a door sees at (x, z), looking along way * Y."""
    v, best = np.array(m.v), (9, None)
    for idx, mat, *_ in m.f:
        for i in range(1, len(idx) - 1):
            a, b, c = v[idx[0]], v[idx[i]], v[idx[i + 1]]
            e = np.array([b - a, c - a]).T[[0, 2]]
            if abs(np.linalg.det(e)) < 1e-12:
                continue
            s, t = np.linalg.solve(e, [x - a[0], z - a[2]])
            if s >= 0 and t >= 0 and s + t <= 1:
                y = (a + s * (b - a) + t * (c - a))[1] * way
                best = min(best, (y, mat), key=lambda q: q[0])
    return best[1], -best[0]


class Level(unittest.TestCase):
    def written(self, lifted):
        ship = Ship("probe", "test", 1, -1)
        ship.outside.join(P.box(1, 1, .1, P.STEEL)).join(P.cyl(.006, .01, P.DARK, 6).at(.2, .2, .04))
        keep, level.lift = level.lift, level.lift if lifted else lambda path: 0
        try:
            with tempfile.TemporaryDirectory() as d:
                ship.export(d)
                path = os.path.join(d, "probe_out_lod0.glb")
                return len(level.faults(path)), round(float(measure.load(path)[0][..., 1].max()), 5)
        finally:
            level.lift = keep

    def test_a_bolt_level_with_its_plate_is_found_and_lifted_when_written(self):
        self.assertEqual(self.written(False), (1, .05))
        self.assertEqual(self.written(True), (0, .05), "a model must not grow, or crates no longer stack")

    def test_a_door_shows_its_handle_in_front_of_the_stripe_from_both_sides(self):
        for way in (-1, 1):
            m = P.door_leaf(.89, 1.99, stripe=GREEN, thick=.05)
            self.assertEqual(first(m, min(.89 * .40, .445 - .055), .995, way)[0], RED)
            self.assertEqual(first(m, 0, .995, way)[0], GREEN)

    def test_a_door_has_a_window_right_through_and_fits_in_its_wall(self):
        m = P.door_leaf(.89, 1.99, stripe=GREEN, thick=.05)
        mat, depth = first(m, 0, 1.99 * .74, 1)
        self.assertEqual((mat, round(abs(depth), 4)), ("glass", 0))
        self.assertLess(np.abs(np.array(m.v)[:, 1]).max(), .046)

    def test_nothing_aboard_the_tern_lies_level(self):
        self.assertEqual(level.faults(level.ASSETS / "ships/tern/tern_in.glb"), [])


if __name__ == "__main__":
    unittest.main()
