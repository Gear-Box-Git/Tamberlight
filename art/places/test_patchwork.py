"""python -m unittest art.places.test_patchwork: what the scrap walls and the armour plates are made of."""
import unittest

import numpy as np

from .kit.mesh import Mesh
from .kits import ostrell as O, patchwork as P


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
        O.armour(bare, q, np.random.default_rng(1), **kw)
        O.armour(held, q, np.random.default_rng(1), heads=0.02, **kw)
        count = lambda m: sum(len(np.asarray(p[0]).reshape(-1, 3)) for ps in m.parts.values() for p in ps)
        self.assertGreater(count(held), count(bare))


if __name__ == "__main__":
    unittest.main()
