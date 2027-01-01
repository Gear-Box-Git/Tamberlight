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

    def test_nothing_on_a_bell_ends_in_the_air(self):
        """The Tern's steering rods and coolant pipes once had open ends. The rods must run from the collar to the wall."""
        from tern import outside as O
        rod = O.engine_mount(0, 0)
        v = np.asarray(rod.v)
        s = v[:, 1]-O.Y(0)
        self.assertGreater(s.max(), O.WALL_S)
        self.assertLess(s.max(), O.WALL_S+.1)
        self.assertGreater(np.hypot(v[:, 0], v[:, 2]).min(), .57)          # nothing pokes into the bell
        bell = K.bell(.92, 1.62)
        b = np.asarray(bell.v)
        wall = lambda z: .92*(.32+.68*(1-z/1.62)**.62)
        pipes = b[sorted({k for ids, mat, *_ in bell.f if mat == K.CAST for k in ids})]
        pipes = pipes[(pipes[:, 2] < .1)]                                  # their low ends
        self.assertLess(min(np.hypot(x, y)-wall(z) for x, y, z in pipes), .0)

    def test_the_terns_nose_has_a_cap_instead_of_wedges(self):
        from tern import outside as O, paint
        O.HULL.cuts = []
        paint.colour_hull(O.HULL)
        m = O.HULL.skin(O.HULL.lines(.18, (), 38.8, 40), O.HULL.qlines(56), "paint", lambda s, q: (s, q))
        v = np.asarray(m.v)
        for ids, mat, *_ in m.f:
            if v[list(ids), 1].min() > O.Y(paint.CAP_S)+1e-4:
                self.assertNotIn("tile", mat)
        self.assertGreater(area(m, "tilegrey"), 1)                         # the tiles behind it stay

    def test_a_pod_is_closed_behind(self):
        from tern import outside as O
        for x, y in ((.5, .2), (-.6, .3), (.1, -.7)):
            self.assertTrue(seen_from(O.pod_tail(1.0), (x, y, -2), (0, 0, 1)))

    def test_cut_keeps_area_and_texture(self):
        m = Mesh().add([(0, 0, 0), (2, 0, 0), (2, 1, 0), (0, 1, 0)], [(0, 1, 2, 3)], "paint", [(0, 0), (1, 0), (1, 1), (0, 1)])
        K.cut(m, "paint:#1F4A38", ((1, 0, 0), .5), ((-1, 0, 0), -.75))
        self.assertAlmostEqual(area(m), 2)
        self.assertAlmostEqual(area(m, "paint:#1F4A38"), .25)
        for ids, _, _, uv in m.f:
            for k, u in zip(ids, uv):
                self.assertAlmostEqual(m.v[k][0]/2, u[0])


class LeaningWalls(unittest.TestCase):
    def test_panels_lie_on_a_wall_that_copies_the_hull(self):
        """The Meridian's bridge: panels set in from the side only sank into the wall where it leans over them."""
        from arc_44 import fitout as R
        from meridian.ship import HULL
        for z in (.1, .9):
            for x, y, h in R.on_wall(P.box(1.0, .9, .01, "x", 0, (0, 0, .005)), HULL, 65.5, z, False, .15, .004, True).v:
                wall = [HULL.point(y+HULL.o, q, -.14) for q in np.linspace(0, 1, 721)]
                wide = np.interp(h, *zip(*sorted((p[2], p[0]) for p in wall if p[0] > 1)))
                self.assertLess(x, wide-.002, f"at {h:.2f} m")


class Mirrors(unittest.TestCase):
    def test_a_mirror_is_all_metal(self):
        """With a quarter of metal it was grey paint, and showed nothing of the room."""
        from arc_44 import fitout
        from linnet import furnish
        from shipkit.mats import MIRROR
        from stoat import furniture
        for mat in (MIRROR, furnish.MIRROR):
            rough, metal = mat.split(":")[2:]
            self.assertEqual(float(metal), 1)
            self.assertLess(float(rough), .1)
        for made in (fitout.mirror(), furniture.mirror()):
            self.assertIn(MIRROR, str(vars(made)))

    def test_a_mirror_stands_up_straight_on_a_leaning_wall(self):
        """Laid flat on the hull it showed the floor."""
        import math
        import numpy as np
        from shipkit import chain, prims as P, rot
        from arc_44 import fitout
        for lean in (0, 11, 33):
            wall = chain(fitout.panel_frame((-5.5, 2, 1), (1, 0, 0)), rot("x", lean))
            self.assertLessEqual(wall[2, 2], 1e-9)                   # it leans in
            m = P.upright(P.box(.4, .5, .01, "glass", 0, (0, 0, .005)), wall, .43, .53, .30, "wood")
            on = lambda mat: np.array([m.v[q] for f in m.f if f[1] == mat for q in f[0]])
            self.assertLess(np.ptp(on("glass")[:, 0]), .011)
            self.assertAlmostEqual(np.ptp(on("glass")[:, 2]), .5)
            out = (on("wood")-wall[:3, 3]) @ wall[:3, 2]                # how far each corner stands out of the wall
            self.assertLess(out.min(), .001)                            # the wedge reaches it
            self.assertGreater(((on("glass")-wall[:3, 3]) @ wall[:3, 2]).min(), -.001)


if __name__ == "__main__":
    unittest.main()
