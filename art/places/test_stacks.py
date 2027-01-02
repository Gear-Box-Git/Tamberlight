"""python -m unittest art.places.test_stacks     The stations with a stack of hangars (kits/array.py), as they are built."""
import glob
import os
import unittest

import numpy as np

from .check import rot
from .kit.mesh import ry
from .kit.place import OUT
from .kits.array import TALL
from .sites import bay_large, bay_small
from .test_places import corners, load

FILES = {"hangar": ("corrin_hangar", 20.0, 12.0, 36.7), "small": ("bay_small", 8.5, 6.0, 1 - bay_small.B.front), "large": ("bay_large", 29.0, 43.0, 1 - bay_large.B.front)}


def boxes(place):
    c = load(place)["colliders"]
    return np.array([b["at"] for b in c]), np.array([rot(b["rot"]) for b in c]), np.array([b["half"] for b in c])


def meets(at, turn, half, lo, hi, r, home):
    """Which boxes reach into the box lo..hi of a hangar's own axes. Errs on the side of yes for boxes that lean."""
    c = (at - home) @ r
    h = np.einsum("nij,nj->ni", np.abs(np.einsum("ji,njk->nik", r, turn)), half)
    return ((c + h > lo) & (c - h < hi)).all(1)


class Stacks(unittest.TestCase):
    def stations(self):
        names = [os.path.basename(f)[:-4] for f in glob.glob(OUT + "/*.ron") if "large_origin_12" in open(f).read()]
        self.assertTrue(names)
        return sorted(names)

    def test_hangars_stand_clear_and_ships_can_leave(self):
        for name in self.stations():
            at, turn, half = boxes(name)
            for s in load(name)["spawns"]:
                kind, mark, n = s["name"].partition("_origin_")
                if not mark:
                    continue
                file, wide, high, front = FILES[kind]
                home, r = np.array(s["at"]), ry(s["yaw"])
                a, t, h = boxes(file)
                e = np.einsum("nij,nj->ni", np.abs(t), h)
                hit = meets(at, turn, half, (a - e).min(0) + 0.05, (a + e).max(0) - 0.05, r, home)
                self.assertFalse(hit.any(), f"{name}: something solid stands in hangar {n}, at {at[hit][:3].round(1).tolist()}")
                hit = meets(at, turn, half, np.array([-wide - 15, -15, -front - 400]), np.array([wide + 15, high + 15, -front]), r, home)
                self.assertFalse(hit.any(), f"{name}: something is in the way out of hangar {n}, at {at[hit][:3].round(1).tolist()}")

    def test_everything_used_in_the_hall_has_free_floor_before_it(self):
        for name in self.stations():
            at, turn, half = boxes(name)
            p = load(name)
            spots = [(q["name"], q["at"]) for q in p["points"] if q["name"].startswith("term_call_")] + [(s["name"], s["at"]) for s in p["spawns"] if s["name"].startswith("arrive_")]
            for what, q in spots:
                q = np.array(q)
                hit = meets(at, turn, half, np.array([-0.35, 0.3, -0.35]), np.array([0.35, 1.8, 0.35]), np.eye(3), q)
                self.assertFalse(hit.any(), f"{name}: {what} is not on free floor: {at[hit][:3].round(1).tolist()}")

    def test_lamps_of_a_lift_stay_in_its_housing(self):
        """They once stood out over it in rows, ten metres up the wall of the hall."""
        from .kit.borrow import Model
        for name in self.stations():
            model = Model(f"assets/places/{name}.glb")
            for p in load(name)["points"]:
                if p["name"].startswith("ride_"):
                    top = corners(model, p["name"])[..., 1].max()
                    self.assertLess(top, TALL, f"{name}: {p['name']} shows over its housing")


if __name__ == "__main__":
    unittest.main()
