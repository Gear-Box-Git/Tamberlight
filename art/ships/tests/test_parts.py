"""Shared fittings: faults players found up close must not come back."""
import os
import sys
import unittest
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from shipkit import Hull, Mesh, parts as K, prims as P
from shipkit.mesh import set_lod


def seen_from(m, start, way):
    """Whether a look from `start` along `way` meets the front of a face before any face's back."""
    start, way, best = np.array(start, float), np.array(way, float), (np.inf, 0)
    v = np.asarray(m.v)
    for ids, *_ in m.f:
        for i in range(1, len(ids)-1):
            a, b, c = v[ids[0]], v[ids[i]], v[ids[i+1]]
            n = np.cross(b-a, c-a)
            d = n@way
            if abs(d) < 1e-12:
                continue
            t = n@(a-start)/d
            p = start+way*t
            if t > 0 and all(np.cross(q-o, p-o)@n >= -1e-12 for o, q in ((a, b), (b, c), (c, a))) and t < best[0]:
                best = (t, d)
    return best[1] < 0


def area(m, want=None):
    v, total = np.asarray(m.v), 0
    for ids, mat, *_ in m.f:
        if want is None or mat == want:
            total += sum(np.linalg.norm(np.cross(v[ids[i]]-v[ids[0]], v[ids[i+1]]-v[ids[0]]))/2 for i in range(1, len(ids)-1))
    return total


class Parts(unittest.TestCase):
    def setUp(self):
        set_lod(0)

    def test_hub_closes_the_tyre(self):
        """The hub's faces once pointed inwards, so from outside the wheel looked hollow."""
        for name, make in (("prims", P.wheel), ("parts", K.wheel), ("far away", P.wheel)):
            set_lod(2 if name == "far away" else 0)
            m = make(.45, .32)
            for side in (-1, 1):
                for r in (.03, .12, .19, .25):
                    for a in (.2, 1.5, 3.3, 5.1):
                        with self.subTest(name, side=side, r=r, a=a):
                            self.assertTrue(seen_from(m, (side*2, r*np.cos(a), r*np.sin(a)), (-side, 0, 0)))

    def test_colour_areas_cover_exactly_the_skin(self):
        hull = Hull([(0, 1, -1, 1, 0, 2, 2), (5, 2, -2, 2, 0, 3, 3), (10, 1, -1, 1, 0, 2, 2)], 5)
        uv = lambda s, q: (s/10, q)
        lines = hull.lines(.7), hull.qlines(24)
        plain = hull.skin(*lines, "paint", uv)
        hull.colour_area("tile", lambda s, z: -.6-z)
        hull.colour_area("paint:#1F4A38", lambda s, z: z-.2, lambda s, z: .5-z, side=1)
        cut = hull.skin(*lines, "paint", uv)
        self.assertAlmostEqual(area(plain), area(cut), 3)
        v = np.asarray(cut.v)
        for ids, mat, *_ in cut.f:
            z, x = v[list(ids)].mean(0)[2], v[list(ids)].mean(0)[0]
            want = "tile" if z < -.6 else "paint:#1F4A38" if .2 < z < .5 and x > 0 else "paint"
            self.assertEqual(mat, want)

    def test_hulls_with_their_own_start_up_still_make_a_skin(self):
        """Several makers' hulls never call Hull.__init__. Colour areas once stopped them from building."""
        class Own(Hull):
            def __init__(self):
                self.o = 0

            def point(self, s, q, out=0.0):
                return (q, s, 0)
        self.assertEqual(len(Own().skin([0, 1], [0, 1], "paint").f), 1)

    def test_cut_keeps_area_and_texture(self):
        m = Mesh().add([(0, 0, 0), (2, 0, 0), (2, 1, 0), (0, 1, 0)], [(0, 1, 2, 3)], "paint", [(0, 0), (1, 0), (1, 1), (0, 1)])
        K.cut(m, "paint:#1F4A38", ((1, 0, 0), .5), ((-1, 0, 0), -.75))
        self.assertAlmostEqual(area(m), 2)
        self.assertAlmostEqual(area(m, "paint:#1F4A38"), .25)
        for ids, _, _, uv in m.f:
            for k, u in zip(ids, uv):
                self.assertAlmostEqual(m.v[k][0]/2, u[0])


if __name__ == "__main__":
    unittest.main()
