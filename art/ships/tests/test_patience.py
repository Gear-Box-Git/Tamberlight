"""The Patience's side armour: a saw joint needs both its plates, or the notch between them shows the frame."""
import json
import os
import sys
import unittest

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import solids                                             # noqa: E402
from patience import kit, ship                            # noqa: E402

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..")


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


class Stern(unittest.TestCase):
    def test_only_the_bells_glow_when_the_engines_burn(self):
        """"throat" is the inside of a nozzle: the game lights it. The bulkhead behind the bells was made of it too."""
        m = ship.build(False).outside
        for f in m.f:
            if f[1] == "throat":
                p = np.array([m.v[i] for i in f[0]])
                self.assertLess(np.ptp(p[:, 0]), 9, p.mean(0))


class Adrift(unittest.TestCase):
    def test_a_torn_plate_has_no_holes_and_keeps_its_size(self):
        for seed in range(8):
            m = ship.torn_plate(4.0, 5.0, "armour", seed)
            v = np.array(m.v)
            self.assertLessEqual(np.ptp(v[:, 0]), 4.01)
            self.assertLessEqual(np.ptp(v[:, 1]), 5.01)
            edges = {}
            for f in m.f:
                q = [tuple(np.round(v[i], 4)) for i in f[0]]
                for a, b in zip(q, q[1:]+q[:1]):
                    edges[a, b] = edges.get((a, b), 0)+1
            self.assertFalse([e for e in edges if e[::-1] not in edges], seed)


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
        ways = [((x, y, -16.45), hole) for x in (-28, -18, -7) for y in (-71, -64, -57)    # of the fuel dock's floor
                for hole in ((-44, -35, 0), (-44, -60, -8), (-44, -45, 6), (-44, -58, 4))]
        ways += [((-28, y, -13.21), (-44, y, -12.99)) for y in (-69, -64, -59)]    # between the top of the wall and the ceiling
        for p, hole in ways:
            d = np.subtract(hole, p)
            h = np.cross(d, e2)
            det = (e1*h).sum(1)
            det[abs(det) < 1e-9] = np.inf
            a_ = np.array(p)-a
            u = (a_*h).sum(1)/det
            q = np.cross(a_, e1)
            w, far = q@d/det, (e2*q).sum(1)/det
            hit = (u >= 0) & (w >= 0) & (u+w <= 1) & (far > 0) & (far < 1)
            self.assertTrue((n[hit]@d > 0).any(), (p, hole))

    def test_no_wall_frame_cuts_through_a_sign_or_a_picture(self):
        """A frame stands .07 off the wall, so it goes through anything flatter that hangs across it."""
        made = ship.build(False)
        self.assertGreater(len(made.hung), 100)
        bad = []
        for (x, y, z), axis, lo, hi, low, high, out in made.hung:
            if hi-lo < .6 or out < -.10:
                continue
            for a, b, w in made.frames:
                line, along = (0, 1) if axis == "x" else (1, 0)
                if abs(a[line]-(x, y)[line]) > .15 or not a[2] < z < b[2]:
                    continue
                e = abs(a[along]-(x, y)[along])
                if e < min(-lo, hi)+w/2-.02:
                    bad.append((round(x, 2), round(y, 2), round(z, 2), round(hi-lo, 2)))
        self.assertEqual(bad, [])

    def test_a_cushion_can_be_seen_from_behind(self):
        m = kit.soft(.3, .2, .1, "leather")
        v, edges = np.array(m.v), set()
        for f in m.f:
            edges ^= {tuple(sorted((f[0][k], f[0][k-1]))) for k in range(len(f[0]))}
        self.assertEqual(edges, set())

    def test_an_extinguishers_board_stands_in_front_of_the_wall_rail(self):
        edge = [p[1] for p in kit.fire_point().v if p[2] > .40]     # only the board reaches as high
        self.assertLess(min(edge), -.026)

    def test_a_box_file_has_a_back(self):
        m = kit.shelf(3.6, 2.2, .55, 4, 3, "sheets")
        back = [f for f in m.f if len({round(m.v[i][1], 4) for i in f[0]}) == 1 and abs(m.v[f[0][0]][1]-.02) < .001]
        self.assertGreater(len(back), 20)


class Solid(unittest.TestCase):
    def test_a_ribbed_wall_stops_you_at_the_wall(self):
        """One box round a wall and its ribs stopped people half a metre short of it."""
        def box(lo, hi):
            v = np.array([[(lo, hi)[i >> a & 1][a] for a in range(3)] for i in range(8)], float)
            return v[np.array([(0, 1, 3), (0, 3, 2), (4, 7, 5), (4, 6, 7), (0, 4, 5), (0, 5, 1), (2, 3, 7), (2, 7, 6), (0, 2, 6), (0, 6, 4), (1, 5, 7), (1, 7, 3)])]
        ribs = [box((.3, 0, z), (.9, 3, z+.2)) for z in (0, 3, 6, 9)]
        wall = np.concatenate([box((.85, 0, 0), (.95, 3, 9.2)), *ribs])
        room = [box((-5, -.1, -1), (1, 0, 10)), box((-5, 3, -1), (1, 3.1, 10))]
        d = {"solids": [], "rooms": [{"min": [-5, 0, -1], "max": [1, 3, 10]}], "doors": [], "motions": []}
        slab = {"pos": [.6, 1.5, 4.6], "half": [.3, 1.5, 4.6], "quat": [0, 0, 0, 1], "kind": "fitting", "door": None, "when": None}
        out, n = solids.trim(d, [slab], [wall, *room])
        self.assertEqual(n, 1)
        there = solids.Cover(out)
        self.assertGreater(there.far(np.array([[.45, 1.5, 1.6]]), 1)[0], .2)       # free between the ribs
        self.assertLess(there.far(np.array([[.45, 1.5, 3.1], [.9, 1.5, 1.6]]), 1).max(), .08)     # the ribs and the wall are not

    def test_the_way_up_the_tower_is_clear_at_the_wreck(self):
        """An unseen piece of roof lay across the shaft of the lift and the ladder, in the wreck you can land at."""
        with open(os.path.join(ROOT, "client/assets/places/the_patience.json")) as f:
            boxes = solids.Cover([{"pos": c["at"], "half": c["half"], "quat": c["rot"]} for c in json.load(f)["colliders"]])
        y = np.arange(-2, 23, .1)
        for x in (2.4, 3.2, 4.0):
            p = np.stack([np.full(len(y), x), y, np.full(len(y), 63.0)], 1)
            self.assertGreater(boxes.far(p, 1).min(), .05, x)


class Outside(unittest.TestCase):
    def test_nothing_on_her_back_is_an_intake_or_a_fan(self):
        """A dark mouth behind slats is an air intake, and she has only rockets."""
        from patience import outfit
        from shipkit import mats
        for make in (outfit.blowout, outfit.cooler):
            self.assertNotIn(mats.BLACK, {f[1] for f in make().f}, make.__name__)

    def setUp(self):
        self.ships = {wreck: ship.build(wreck) for wreck in (False, True)}

    def hull(self, made):
        """What does not fold or swing, to be measured."""
        from mathutils.bvhtree import BVHTree
        v, f, mats = [], [], []
        for p in made.parts:
            if p.where == "outside" and not p.name.startswith("panel_"):
                f += [[len(v)+i for i in g[0]] for g in p.f]
                mats += [g[1] for g in p.f]
                v += [tuple(np.add(q, p.pivot)) for q in p.v]
        return BVHTree.FromPolygons(v, f), mats

    def test_a_look_up_a_lift_engine_ends_in_her_throat(self):
        for wreck, made in self.ships.items():
            tree, mats = self.hull(made)
            lifts = [e for e in made.data["engines"] if "lift" in e["name"]]
            self.assertEqual(len(lifts), 8)
            for e in lifts:
                x, y, z = e["pos"][0], -e["pos"][2], e["pos"][1]
                for a, b in ((0, 0), (.9, 0), (-.9, 0), (0, .9), (0, -.9), (2, 0), (0, -2)):
                    i = tree.ray_cast((x+a, y+b, z), (0, 0, 1))[2]
                    self.assertFalse(i is None or mats[i].startswith("armour"), (wreck, e["name"], a, b))

    def test_every_panel_hangs_on_a_hinge(self):
        for wreck, made in self.ships.items():
            tree, _ = self.hull(made)
            panels = [p for p in made.parts if p.name.startswith("panel_")]
            self.assertEqual(len(panels), 20)
            for p in panels:
                self.assertLess(tree.find_nearest(p.pivot)[3], .1, (wreck, p.name))

    def test_every_gun_has_a_deck_under_it(self):
        for x, y in [t[1:] for t in ship.TURRETS]+ship.GUARDS:
            z = ship.HULL.point(ship.S(y), .5)[2]
            for c in ship.GONE:
                box = np.array([ship.HULL.point(a, b) for a in c[:2] for b in c[2:4]])
                self.assertFalse(np.all(box.min(0) < (x, y, z+.1)) and np.all(box.max(0) > (x, y, z-.1)), (x, y))


if __name__ == "__main__":
    unittest.main()
