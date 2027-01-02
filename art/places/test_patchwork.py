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

    def test_no_light_through_the_joints_of_the_outer_sheets(self):
        """The back of the room once showed white between them. A dark skin lies behind every joint, but not in the doorway."""
        m = Mesh()
        L.clad(m, 0, 8, 0, 8, 0, 4.4, 1, openings=[("z-", 3, 2.0, 2.4)], roof=False)
        skin = [(lo, hi) for _, lo, hi in boxes(m, ["steel_dark"]) if hi[2] - lo[2] < 0.03 and hi[2] < 0]
        for x in np.linspace(-0.3, 8.3, 60):
            for y in np.linspace(0.1, 4.3, 30):
                behind = any(lo[0] <= x <= hi[0] and lo[1] <= y <= hi[1] for lo, hi in skin)
                self.assertEqual(behind, not (abs(x - 3) < 1 and y < 2.4), (x, y))

    def test_tread_stays_within_the_tyre(self):
        """Its blocks once stuck out past the walls like shingles."""
        m = Mesh()
        L.tyre(m)
        for _, lo, hi in boxes(m):
            self.assertGreater(lo[1], -0.02)
            self.assertLess(hi[1], 0.44)


class Snow(unittest.TestCase):
    def test_a_snow_slab_takes_the_pattern_of_its_drifts(self):
        from .kit import drift
        from .kits import lantern_domes as D
        a, b = Mesh(), Mesh()
        D.disc(a, "blown_snow", 18, 24, solid=False, at=(0, 0, 5), turn=30)
        drift.lay(b.sheet("blown_snow", lambda u, v: (9 * u, 0, 5 + 9 * v), 1, 1, both=False), 30)
        fit = lambda m: [np.linalg.lstsq(np.c_[p[0][:, [0, 2]], np.ones(len(p[0]))], p[2], rcond=None)[0] for p in m.parts["blown_snow"]]
        for f in fit(a):
            np.testing.assert_allclose(f, fit(b)[0], atol=1e-6)


if __name__ == "__main__":
    unittest.main()
