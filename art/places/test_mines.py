"""python -m unittest art.places.test_mines     Faults seen up close in Harrow's works, Burrow's tunnels and the prison on Hale."""
import math
import re
import unittest

import numpy as np

from .burrow.common import Walls
from .kit.mesh import Mesh, ry
from .kit.place import Place
from .kits import burrow, harrow
from .kits.station import KIT as STATION
from .sites import first_landing, hale_prison, harrow_depot, harrow_garage, harrow_pithead
from .test_close_up import between


def points(mesh, *mats):
    return np.vstack([p for mat, parts in mesh.parts.items() if not mats or mat in mats for p, *_ in parts])


class Mines(unittest.TestCase):
    def test_harrow_door_windows_can_be_seen_through(self):
        """They were black squares."""
        self.assertEqual(between(harrow.KIT.pieces["hw_door_leaf"], 0.011, 1.627), {"glass"})

    def test_rust_runs_fade_into_their_sheet(self):
        """They were flat brown strips, and then, where soot had been laid on, paler than the wall."""
        for name in ("hw_wall", "hw_wall_grey", "hw_wall_door"):
            m = harrow.KIT.pieces[name]
            self.assertTrue(m.runs, name)
            runs = {(mat, i) for mat, i, _, _ in m.runs}
            for mat, i, y0, y1 in m.runs:
                sheets = [s for k, s in enumerate(m.parts[mat]) if (mat, k) not in runs]
                q, k = np.vstack([s[0] for s in sheets]), np.vstack([s[3] for s in sheets])
                p, _, _, c, _ = m.parts[mat][i]
                here = q[:, 2] * p[0, 2] > 0     # the two sides of a wall differ
                q, k = q[here], k[here]
                foot, top = (k[np.abs(q[:, 1] - y) < 0.02].max(0) for y in (y0, y1))
                t = ((p[:, 1] - y0) / (y1 - y0))[:, None]
                wall = foot * (1 - t) + top * t
                self.assertLess((c - wall).max(), 0.01, name)
                middle = np.abs(p[:, 0] - p[:, 0].mean()) < 1e-3
                self.assertTrue(np.allclose(c[~middle], wall[~middle], atol=0.02), name)

    def test_no_daylight_over_the_garage_doors(self):
        p = Place("t", [STATION, harrow.KIT])
        harrow_garage.garage(p)
        trim = p.own["garage_trim"]
        x, z = harrow_garage.X0 + 2.013, harrow_garage.Z0 + 12
        for y in (3.85, 3.9, 3.93):
            self.assertTrue(between(trim, x, harrow_garage.F + y, z - 0.3, z + 0.3), y)

    def test_ground_lies_over_the_workings_of_the_pithead(self):
        """The land is left out over them, so the yard had an open pit 90 m long, with the hut and the pad over its edge."""
        with open("data/world/sites.ron") as f:
            cut = re.search(r'scene: "harrow_pithead".*?cuts: \[\(x: \(([-\d.]+), ([-\d.]+)\), z: \(([-\d.]+), ([-\d.]+)\)', f.read(), re.S)
        x0, x1, z0, z1 = map(float, cut.groups())
        p = Place("harrow_pithead", [STATION, harrow.KIT])
        harrow_pithead.over_the_workings(p)
        m = p.own["over_workings"]
        self.assertEqual(p.parent["over_workings"], "")     # what belongs to a group called stand-in is hidden in the game
        t = np.vstack([q[i] for parts in m.parts.values() for q, *_, i in parts])
        a, b = t[:, :, [0, 2]], np.roll(t[:, :, [0, 2]], -1, 1)
        g, cell = np.random.default_rng(1), 3.3        # the land stops at most this far outside the cut
        h = harrow_pithead.HOLE
        for _ in range(300):
            x, z = g.uniform(x0 - cell, x1 + cell), g.uniform(z0 - cell, z1 + cell)
            if h[0] <= x <= h[1] and h[2] <= z <= h[3]:
                continue
            side = (b - a)[..., 0] * (z - a[..., 1]) - (b - a)[..., 1] * (x - a[..., 0])
            self.assertTrue(((side >= 0).all(1) | (side <= 0).all(1)).any(), (x, z))

    def test_writing_on_a_round_wall_lies_on_it(self):
        """The names in the old works leaned out as the wall leaned in, and half of every letter was in the plaster."""
        m = Mesh()
        first_landing.works(Place("t", [STATION, harrow.KIT]), m, Mesh())
        r = first_landing.R
        names = 0
        for p, *_ in m.parts["paint_white"]:
            far = np.hypot(p[:, 2], p[:, 1] - first_landing.F)
            if p[:, 2].min() > 3.9:      # the dials are nearer
                names += 1
                self.assertGreater(far.min(), r - 0.06)
                self.assertLess(far.max(), r - 0.015)
        self.assertGreaterEqual(names, 50)     # letters

    def test_no_column_stands_in_a_dock_door_of_the_depot(self):
        p = Place("t", [STATION, harrow.KIT])
        harrow_depot.hall(p)
        for x in harrow_depot.DOCKS:
            for dx in (-2.41, -1.2, 0.01, 1.2, 2.41):
                self.assertFalse(between(p.own["hall"], x + dx, harrow_depot.F + 2.013, harrow_depot.Z1 - 1, harrow_depot.Z1 + 1), (x, dx))

    def test_bunks_in_the_cells_face_the_room(self):
        """They stood with the ladder and the open side to the rock."""
        p = Place("t", [STATION, harrow.KIT])
        put = []
        p.put = lambda name, at=(0, 0, 0), yaw=0.0, *a, **k: put.append((name, at, yaw)) or p
        try:
            hale_prison.cells(p)
        except KeyError:
            pass    # other kits, which do not matter here
        bunks, tables = [[q for q in put if q[0] == n] for n in ("hp_bunk", "hp_table")]
        self.assertGreaterEqual(len(bunks), 10)
        for _, at, yaw in bunks:
            x = min((t[1][0] for t in tables), key=lambda x: abs(x - at[0]))
            self.assertGreater((ry(yaw) @ np.array([0, 0, 1]))[0] * (x - at[0]), 0, at)

    def test_blankets_hang_outside_the_rail_of_a_harrow_bunk(self):
        """The rail came through the cloth in black patches."""
        m = harrow.KIT.pieces["hp_bunk"]
        for mat in ("cloth", "linen"):
            p = points(m, mat)
            for y in (0.42, 1.45):
                by = p[(np.abs(p[:, 1] - (y - 0.08)) < 0.05) & (p[:, 2] > 0.43)]
                self.assertGreater(len(by), 0)
                self.assertGreater(by[:, 2].min(), 0.456)

    def test_harrow_pipes_and_tanks_are_round(self):
        """Pipes had eight sides and tanks twelve. A nut keeps its six."""
        for r, seg in ((0.03, 10), (0.25, 10), (1.3, 20), (2.5, 12)):
            m = harrow.Mesh()
            m.rod("steel", (0, 0, 0), (0, 3, 0), r, seg=seg)
            p = points(m)
            n = len(np.unique(np.round(np.degrees(np.arctan2(p[:, 2], p[:, 0])), 3)[np.hypot(p[:, 0], p[:, 2]) > r / 2] % 360))
            self.assertLess(r * (1 - math.cos(math.pi / n)), 0.0045, r)
        nut = harrow.Mesh()
        nut.cyl("steel", 0.05, 0.03, seg=6)
        self.assertEqual(len(np.unique(np.round(points(nut)[:, [0, 2]], 5), axis=0)), 7)

    def test_boards_meet_in_the_corners(self):
        """A bright slit of the wall behind showed in every corner of Burrow's rooms."""
        m = Mesh()
        Walls(None, m, (0, 0, 0), 3.0).boards("wes", "#556677", arches="n")
        p = points(m)
        for sx in (-1, 1):
            self.assertLess(np.abs(p - [sx * 3.0, 0, 3.0])[:, [0, 2]].sum(1).min(), 0.012)

    def test_shaft_hoops_have_no_gaps(self):
        m = Mesh()
        burrow.ring_wall(m, 5.0, 4.0, False, 1)
        for k in range(96):     # all round, over the whole depth of the hoop
            for r in (4.95, 5.1, 5.25):
                a = 2 * math.pi * (k + 0.37) / 96
                self.assertTrue(between(m, r * math.cos(a), r * math.sin(a), 1.7, 2.3) & {"steel_dark", "orange_panel"}, (k, r))

    def test_tunnels_go_on_from_one_piece_to_the_next(self):
        """The rock changed colour and caught the light at every joint."""
        ends = []
        for seed in (1, 2):
            m = Mesh()
            burrow.tunnel(m, 4.0, seed)
            p, n, _, c, _ = max((s for s in m.parts[burrow.STONE]), key=lambda s: len(s[0]))
            for z in (-2, 2):
                on = np.abs(p[:, 2] - z) < 1e-6
                self.assertGreater(on.sum(), 8)
                self.assertLess(np.abs(n[on, 2]).max(), 1e-6)
                ends.append(c[on])
        for c in ends[1:]:
            self.assertTrue(np.allclose(c, ends[0], atol=0.02))


if __name__ == "__main__":
    unittest.main()
