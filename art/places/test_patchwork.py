"""python -m unittest art.places.test_patchwork: what the scrap walls and the armour plates are made of."""
import unittest

import numpy as np

from .kit.mesh import Mesh
from .kits import ostrell as O, patchwork as P, patchwork_land as L


def boxes(mesh, mats=None):
    """Extents of every run of vertices that was added as one part: (material, low, high)."""
    for mat, parts in mesh.parts.items():
        if mats and mat not in mats:
            continue
        for p in parts:
            v = np.asarray(p[0]).reshape(-1, 3)
            if len(v):
                yield mat, v.min(0), v.max(0)


class Walls(unittest.TestCase):
    def test_no_wall_repeats_along_a_room(self):
        for donor, takes in P.TAKES.items():
            self.assertGreaterEqual(len(takes), 2, donor)
            got = {tuple(np.round(np.concatenate([np.r_[lo, hi] for _, lo, hi in boxes(P.KIT.pieces[f"pw_{donor}_wall{t}"])]), 3)) for t in takes}
            self.assertEqual(len(got), len(takes), donor)

    def test_nothing_floats_off_a_wall(self):
        """Studs once hung in front of the racing maker's wall: whatever stands out must begin at the skin or behind it."""
        for donor, takes in P.TAKES.items():
            for t in takes:
                for mat, lo, hi in boxes(P.KIT.pieces[f"pw_{donor}_wall{t}"]):
                    if (hi - lo).max() < 0.05:
                        self.assertLess(lo[2], 0.125, f"{donor}{t} {mat} {lo}")

    def test_walls_are_fastened(self):
        for donor in ("harrow", "volt", "patch", "ostrell"):
            small = [1 for _, lo, hi in boxes(P.KIT.pieces[f"pw_{donor}_wall"]) if (hi - lo).max() < 0.05]
            self.assertGreater(len(small), 8, donor)

    def test_armour_plates_carry_screws(self):
        q = [(0, 0, 0), (8, 0, 0), (8, 4, 0), (0, 4, 0)]
        kw = dict(course=2, wide=(2, 4), studs=0)
        bare, held = Mesh(), Mesh()
        O.armour(bare, q, np.random.default_rng(1), heads=0, **kw)
        O.armour(held, q, np.random.default_rng(1), **kw)
        count = lambda m: sum(len(np.asarray(p[0]).reshape(-1, 3)) for ps in m.parts.values() for p in ps)
        self.assertGreater(count(held), count(bare))

    def test_the_grain_follows_the_long_side(self):
        """Posts once had it running across them, which looked like stacked bricks."""
        for size in ((0.1, 2, 0.1), (2, 0.1, 0.1), (0.1, 0.1, 2), (1.2, 2.4, 0.06)):
            m = Mesh()
            m.box("timber", size, bevel=0)
            (p, _, uv, _, idx), = m.parts["timber"]
            long = int(np.argmax(size))
            for k in range(0, len(p), 4):
                e = p[k:k + 4].max(0) - p[k:k + 4].min(0)
                if e[long] > 0.5:
                    d = np.ptp(uv[k:k + 4], axis=0)
                    self.assertGreater(d[0], d[1], f"{size} face {k // 4}")

    def test_painted_letters_do_not_cross(self):
        for seed in range(30):
            m = Mesh()
            P.hand(m, "MMHWMEVNT", 0.4, seed=seed)
            got = sorted({(round(float(lo[0]), 3), round(float(hi[0]), 3)) for _, lo, hi in boxes(m) if hi[1] - lo[1] > 0.2})
            for (_, a), (b, _) in zip(got, got[1:]):
                self.assertLess(a, b, seed)

    def test_the_light_on_a_reef_wall_is_clear_of_its_ribs(self):
        """It once lay so close to them that they cut it into a wave."""
        for t in P.TAKES["reef"]:
            m = P.KIT.pieces[f"pw_reef_wall{t}"]
            lamp = max(hi[2] for _, _, hi in boxes(m, ["lamp_warm"]))
            ribs = max(hi[2] for _, lo, hi in boxes(m, [P.PAINT]) if lo[1] < 2.9 and hi[1] > 3.1)
            self.assertGreater(lamp, ribs + 0.02)

    def test_sheets_on_a_gable_leave_its_door_free(self):
        for way in (-1, 1):
            m = Mesh()
            L.gable_plates(m, 3.08, 0, (2.0, 2.4), 1, way, edge=0.15)
            for _, lo, hi in boxes(m):
                self.assertFalse(lo[0] < 1.1 and hi[0] > -1.1 and lo[1] < 2.45, (lo, hi))
                self.assertLessEqual(np.hypot(max(-lo[0], hi[0]), hi[1]), 3.08)


if __name__ == "__main__":
    unittest.main()
