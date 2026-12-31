"""python -m unittest discover -s art/ships/tests   (needs art/ships/requirements.txt)"""
import copy
import json
import os
import sys
import tempfile
import unittest
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
os.environ["SHIPKIT_QUICK"] = "1"
import check
from PIL import Image
from shipkit import Hull, mats, prims as P
from shipkit.ship import _facing
from shipkit.mesh import set_lod


def outward(mesh, center=(0, 0, 0)):
    """Share of faces whose winding points away from the centre."""
    v, good = np.asarray(mesh.v), 0
    for idx, *_ in mesh.f:
        p = v[list(idx)]
        n = np.cross(p[1]-p[0], p[2]-p[0])
        good += np.dot(n, p.mean(0)-center) > 0
    return good/len(mesh.f)


class Rooms(unittest.TestCase):
    def test_rooms_come_apart_and_holes_are_found(self):
        from shipkit import Ship
        set_lod(0)
        ship = Ship("two", "Test", 10, 0)
        ship.room("aft", "Aft", (-1, -3, 0), (1, 0, 2.2), 0)
        ship.room("fore", "Fore", (-1, 0, 0), (1, 3, 2.2), 0)
        ship.door("door_mid", (-.4, 0, 0), (.8, 2.0), ("aft", "fore"))
        m = ship.inside
        m.join(P.box(2, 6, .1, "lining", 0, (0, 0, -.05))).join(P.box(2, 6, .1, "lining", 0, (0, 0, 2.25)))
        for x in (-1.05, 1.05):
            m.join(P.box(.1, 6, 2.2, "lining", 0, (x, 0, 1.1)))
        # a wall across the middle with the doorway cut out and a hatch beside it
        m.join(P.box(.2, .1, 2.2, "lining", 0, (-.9, 0, 1.1))).join(P.box(.8, .1, .2, "lining", 0, (-.4, 0, 2.1)))
        m.join(P.box(.4, .1, 2.2, "lining", 0, (.2, 0, 1.1))).join(P.box(.6, .1, .8, "lining", 0, (.7, 0, .4)))
        m.join(P.box(.6, .1, .6, "lining", 0, (.7, 0, 1.9))).join(P.box(.5, .5, .5, "wood", 0, (0, -2, .3)))
        faces = len(m.f)
        parts = {p.name: p for p in ship._split(ship.parts)}
        self.assertEqual(set(parts), {"hull", "rooms", "room_aft", "room_fore"})
        self.assertEqual(sum(len(parts[k].f) for k in ("rooms", "room_aft", "room_fore")), faces)
        self.assertTrue(any(f[1] == "wood" for f in parts["room_aft"].f))
        self.assertLessEqual(np.asarray(parts["room_aft"].v)[:, 1].max(), 0)
        self.assertGreaterEqual(np.asarray(parts["room_fore"].v)[:, 1].min(), 0)
        hole, = ship.data["openings"]                      # the hatch, not the doorway
        self.assertEqual(hole["joins"], ["aft", "fore"])
        for got, want in zip(hole["min"]+hole["max"], (.4, .8, 0, 1.0, 1.6, 0)):
            self.assertAlmostEqual(got, want, delta=.06)


class Shapes(unittest.TestCase):
    def test_solid_parts_face_outwards(self):
        for lod in (0, 1, 2):
            set_lod(lod)
            for m in (P.box(1, 2, 3, "lining", .05), P.cyl(1, 1, "lining").at(z=-.5), P.rod((0, 0, -1), (0, 0, 1), .1, "bare"),
                      P.tube([(0, 0, -1), (0, 0, 1)], .1, "bare"), P.box(1, 1, 1, "lining", .05).mirrored(),
                      P.slab([(-1, -1), (1, -1), (1, 1), (-1, 1)], -.1, .1, "bare")):
                self.assertEqual(outward(m), 1.0)
        set_lod(0)

    def test_hull_and_doors_face_outwards_and_fit(self):
        h = Hull([(0, 1, -1, 1, 0, 2.5, 4), (10, 1, -1, 1, 0, 2.5, 4)], 5)
        hole = (4, 5, .2, .3)
        s, q = h.lines(.5, hole[:2]), h.qlines(24, hole[2:])
        whole, cut = h.skin(s, q, "paint"), h.skin(s, q, "paint", holes=[hole])
        self.assertEqual(outward(cut), 1.0)
        self.assertLess(len(cut.f), len(whole.f))
        door = h.patch(*hole, "paint")
        self.assertEqual(outward(door, np.mean(door.bounds(), 0)), 1.0)
        jamb = h.jamb(*hole, .1, "lining")
        self.assertEqual(outward(jamb, np.mean(jamb.bounds(), 0)), 0.0)
        lo, hi = h.patch(*hole, "paint").bounds()
        a, b = np.asarray(h.point(4, .2)), np.asarray(h.point(5, .3))
        self.assertTrue(np.all(lo[1:] >= np.minimum(a, b)[1:]-1e-6) and np.all(hi[1:] <= np.maximum(a, b)[1:]+1e-6))

    def test_q_and_height_agree(self):
        h = Hull([(0, 2, -1, 2, 0, 2.2, 5), (10, 1, -1, 1, 0, 2.5, 4)], 5)
        for z in (-.8, 0, .7):
            for port in (False, True):
                p = h.point(4, h.q_at(4, z, port))
                self.assertAlmostEqual(p[2], z, 2)
                self.assertEqual(p[0] < 0, port)


class Surfaces(unittest.TestCase):
    def test_grown_surfaces_repeat_without_a_seam(self):
        import numpy as np
        from PIL import Image
        from shipkit.mats import TILE, make_tile
        with tempfile.TemporaryDirectory() as d:
            for name in (n for n, t in TILE.items() if t[4] in ("cells", "veins")):
                a = np.asarray(Image.open(make_tile(name, d, 256)["col"]).convert("L"), float)
                for wrap, inner in ((a[0]-a[-1], np.diff(a, axis=0)), (a[:, 0]-a[:, -1], np.diff(a, axis=1))):
                    self.assertLess(np.abs(wrap).mean(), 2.5*np.abs(inner).mean()+1, name)

    def test_plate_bolts_are_round(self):
        with tempfile.TemporaryDirectory() as d:
            a = np.asarray(Image.open(mats.make_tile("plate", d)["nrm"]).convert("RGB"), float)[..., :2]
        bolt = np.abs(a[8:36, 8:26]-128).max(2) > 25                    # the first bolt, clear of the plate's edges
        rows, cols = np.flatnonzero(bolt.any(1)), np.flatnonzero(bolt.any(0))
        self.assertGreater(len(rows), 2)
        self.assertLessEqual(abs(np.ptp(rows)-np.ptp(cols)), 2)


class Facing(unittest.TestCase):
    def test_four_legs_give_a_pair_in_line(self):
        legs = {"leg_fl": (-3, 5, 0), "leg_fr": (3, 5.1, 0), "leg_al": (-3, -5.1, 0), "leg_ar": (3, -5, 0)}
        got, = _facing(legs)
        self.assertEqual(got["front"][-1], got["back"][-1])
        self.assertEqual((got["front"][4], got["back"][4]), ("f", "a"))
        self.assertIn("none", _facing({"door": (0, 0, 0), "lid": (2, .5, 0)}))


class SampleShip(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from sample.ship import build
        cls.dir = tempfile.TemporaryDirectory()
        cls.folder = os.path.join(cls.dir.name, "sample")
        for lod in (0, 1, 2):
            set_lod(lod)
            build().export(cls.folder)
        set_lod(0)
        with open(cls.folder+"/sample.json") as f:
            cls.good = json.load(f)

    @classmethod
    def tearDownClass(cls):
        cls.dir.cleanup()

    def save(self, d):
        with open(self.folder+"/sample.json", "w") as f:
            json.dump(d, f)

    def faults(self, change):
        d = copy.deepcopy(self.good)
        change(d)
        self.save(d)
        bad = check.check(self.folder)[0]
        self.save(self.good)
        return "\n".join(bad)

    def test_sample_passes(self):
        self.assertEqual(self.faults(lambda d: None), "")

    def test_checker_catches_faults(self):
        def block(d):
            d["solids"].append({"pos": [0, 0, -1.6], "half": [3, 2, .1], "quat": [0, 0, 0, 1], "kind": "wall", "door": None, "when": None})
        def lift(d):
            next(e for e in d["engines"] if e["kind"] == "lift")["thrust"] = 3
        def ramp(d):
            d["solids"] = [s for s in d["solids"] if s["kind"] != "ramp"]
        def narrow(d):                      # a thin rail that leaves 0.56 m beside the store door's wall
            w = [s for s in d["solids"] if s["kind"] == "rail"]
            self.assertFalse(w)
            d["solids"].append({"pos": [.4, 0, 1.5-.05-.56-.02], "half": [2, 1.2, .02], "quat": [0, 0, 0, 1], "kind": "rail", "door": None, "when": None})
        for change, says in ((narrow, "cannot walk"), (block, "cannot walk"), (ramp, "cannot walk"), (lift, "off balance"),
                             (lambda d: d.update(length=14), "length"),
                             (lambda d: d["engines"][0].update(fires=[0, 0, -1]), "backwards"),
                             (lambda d: d["seats"][0].update(faces=[0, 0, 1]), "pilot must face"),
                             (lambda d: d["motions"][0].update(part="nope"), "missing part")):
            self.assertIn(says, self.faults(change))

    def test_pilot_must_see_the_ground(self):
        def low(d):
            d["seats"][0]["eye"][1] -= .6
        def low_with_camera(d):
            low(d)
            d["marks"]["cam_belly"] = [0, -1, 0]
        self.assertIn("degrees down", self.faults(low))
        self.assertNotIn("degrees down", self.faults(low_with_camera))

    def test_down_view_angle(self):
        def wall(top, bottom, z):
            return np.array([[[-9, top, z], [9, top, z], [9, bottom, z]], [[-9, top, z], [9, bottom, z], [-9, bottom, z]]], float)
        dash = wall(-np.tan(np.radians(15.2)), -9, -1)                  # top edge 15.2 degrees down
        frame = wall(-np.tan(np.radians(5.2)), -np.tan(np.radians(6.2)), -1)
        self.assertEqual(check.down_view(dash, (0, 0, 0)), 15)
        self.assertEqual(check.down_view(np.concatenate([dash, frame]), (0, 0, 0)), 15)
        self.assertEqual(check.down_view(wall(1, -9, -1), (0, 0, 0)), -1)
        self.assertEqual(check.down_view(wall(1, -9, 1), (0, 0, 0)), 44.5)   # behind the pilot


if __name__ == "__main__":
    unittest.main()
