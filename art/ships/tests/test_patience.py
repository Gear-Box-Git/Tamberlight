"""The Patience's side armour: a saw joint needs both its plates, or the notch between them shows the frame."""
import os
import sys
import unittest

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from patience import kit, ship                            # noqa: E402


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
                panes = [np.array([lit.v[i] for i in f[0]]) for f in lit.f if f[1] == "lightwarm"]
                self.assertGreater(len(panes), 100)
                for p in panes:
                    x, y, z = p.mean(0)
                    s, q = ship.S(y), ship.Q(y, z, x < 0)       # of the frame; the armour stands off it, so look nearby
                    near, q = min((np.linalg.norm(p.mean(0)-ship.HULL.point(s, q+d, ship.LIFT)), q+d) for d in np.linspace(-.003, .003, 61))
                    self.assertTrue(fits(s, q, .5, .31/ship.HULL.perimeter(s)), (x, y, z))
                    self.assertLess(near, .2, "it lies on the armour")


class Inside(unittest.TestCase):
    def test_no_sun_through_the_hole_reaches_a_closed_room(self):
        """A face seen from behind casts no shadow in the game."""
        made = ship.build(True)
        v, t = [], []
        for m in (made.inside, *(p for p in made.parts if p.name == "walls_behind")):
            t += [(f[0][0]+len(v), f[0][k]+len(v), f[0][k+1]+len(v)) for f in m.f for k in range(1, len(f[0])-1)]
            v += [tuple(p) for p in m.v]
        v, t = np.array(v, float), np.array(t)
        a, e1, e2 = v[t[:, 0]], v[t[:, 1]]-v[t[:, 0]], v[t[:, 2]]-v[t[:, 0]]
        n = np.cross(e1, e2)
        for x in (-28, -18, -7):                                # of the fuel dock's floor
            for y in (-71, -64, -57):
                for hole in ((-44, -35, 0), (-44, -60, -8), (-44, -45, 6), (-44, -58, 4)):
                    p = np.array((x, y, -16.45))
                    d = np.array(hole)-p
                    h = np.cross(d, e2)
                    det = (e1*h).sum(1)
                    det[abs(det) < 1e-9] = np.inf
                    s = p-a
                    u = (s*h).sum(1)/det
                    q = np.cross(s, e1)
                    w, far = q@d/det, (e2*q).sum(1)/det
                    hit = (u >= 0) & (w >= 0) & (u+w <= 1) & (far > 0) & (far < 1)
                    self.assertTrue((n[hit]@d > 0).any(), (x, y, hole))

    def test_an_extinguishers_board_stands_in_front_of_the_wall_rail(self):
        edge = [p[1] for p in kit.fire_point().v if p[2] > .40]     # only the board reaches as high
        self.assertLess(min(edge), -.026)

    def test_a_box_file_has_a_back(self):
        m = kit.shelf(3.6, 2.2, .55, 4, 3, "sheets")
        back = [f for f in m.f if len({round(m.v[i][1], 4) for i in f[0]}) == 1 and abs(m.v[f[0][0]][1]-.02) < .001]
        self.assertGreater(len(back), 20)


if __name__ == "__main__":
    unittest.main()
