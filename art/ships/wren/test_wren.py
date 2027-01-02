"""The Wren's folding tips and its far model: python art/ships/wren/test_wren.py   (needs only numpy)"""
import os
import sys
import unittest

import numpy as np

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..")
sys.path.insert(0, os.path.join(ROOT, "art", "ships"))
from arc_44.test_volt import built, first
from solids import posed


class Wren(unittest.TestCase):
    def test_the_tips_hang_on_their_hinges(self):
        """Folded or not, each tip and the wing both reach the hinge line along the whole joint."""
        from wren.ship import WING, y
        le, te = WING[3][0][1], WING[3][1][1]
        i, j = np.meshgrid(np.linspace(0, 1, 25), np.linspace(0, 1, 25))
        weights = np.stack((i, j, 1-i-j), -1)[i+j <= 1]
        folder = os.path.join(ROOT, "client", "assets", "ships", "wren")
        for side, name in ((1, "right"), (-1, "left")):
            for pose in (0, .5, 1):
                parts = posed(folder, "out_lod0", {"wingtips": pose})
                tip = parts.pop("wingtip_"+name)
                for what, tris in (("tip", tip), ("wing", np.concatenate(list(parts.values())))):
                    tris = tris[..., [0, 2, 1]]*(1, -1, 1)
                    tris = tris[(np.abs(tris[..., 0]-side*3.75).min(1) < .3) & (tris[..., 1].max(1) > y(.5)) & (tris[..., 1].min(1) < y(3.5))]
                    points = np.einsum("wk,nkx->nwx", weights, tris).reshape(-1, 3)
                    for c in (.08, .3, .5, .7, .92):
                        here = np.array((side*3.75, le+(te-le)*c, -.845))
                        with self.subTest(tip=name, pose=pose, chord=c, of=what):
                            self.assertLess(np.linalg.norm(points-here, axis=1).min(), .045)

    def test_far_off_the_cab_is_not_seen_through(self):
        """The far glass is clear enough to look through: under it there must be something."""
        from wren.ship import y
        tris = built("wren", "out_lod2", {}, (-1.6, y(8), -1.5), (1.6, y(11), 1.8))
        for x in np.linspace(-.5, .5, 5):
            for s in np.linspace(8.7, 10.0, 6):
                with self.subTest(x=x, s=s):
                    self.assertLess(first(tris, np.array((x, y(s), 1.2)), np.array((0, 0, -1.0))), np.inf)


if __name__ == "__main__":
    unittest.main()
