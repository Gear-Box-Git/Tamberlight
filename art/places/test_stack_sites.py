"""python -m unittest art.places.test_stack_sites     The seven Stackhouse outposts. Needs only the committed files."""
import importlib
import json
import math
import re
import tempfile
import unittest

import numpy as np

from . import check
from .kit.borrow import Model
from .kit.place import OUT
from .stackhouse.ground import AIR, HALE, ORU, SILL

SITES = ["halfway", "pound", "pithead", "breakers", "clinic", "greens", "needle"]
RADIUS = {ORU: 200.0, SILL: 125.0, HALE: 90.0}  # km


def load(site):
    with open(f"{OUT}/stack_{site}.json") as f:
        return json.load(f)


def walk(site, doc=None):
    if doc is None:
        return check.walk(f"stack_{site}", verbose=False)
    with tempfile.TemporaryDirectory() as tmp:
        with open(f"{tmp}/stack_{site}.json", "w") as f:
            json.dump(doc, f)
        return check.walk(f"stack_{site}", tmp, verbose=False)


def where(site):
    return importlib.import_module(f".sites.stack_{site}", __package__).WHERE


def part(site, node):
    """Every triangle of one part of a site's model."""
    return np.vstack([s["pos"][s["idx"]] for s in Model(f"assets/places/stack_{site}.glb").surfaces((node,))])


class StackSites(unittest.TestCase):
    def test_the_clinic_medicine_store_has_its_screen_in_front_of_it(self):
        at = next(p["at"] for p in load("clinic")["points"] if p["name"] == "term_shop")
        seen = part("clinic", "store_screen").reshape(-1, 3) - (np.array(at) + [0, 1.4, 0])
        self.assertTrue(((np.abs(seen[:, 0]) < 0.6) & (seen[:, 2] < -0.6) & (seen[:, 2] > -1.5) & (np.abs(seen[:, 1]) < 0.3)).any())

    def test_the_spare_wheel_in_halfways_garage_rests_on_the_floor(self):
        v = part("halfway", "buggy").reshape(-1, 3)
        wheel = v[(np.abs(v[:, 0] - 18.35) < 0.15) & (np.abs(v[:, 2] - 8.75) < 0.15)]
        self.assertGreater(wheel[:, 1].max(), 0.8)  # stood on its tread
        self.assertLess(wheel[:, 1].min(), 0.02)

    def test_everything_reached_and_no_open_drops(self):
        for site in SITES:
            with self.subTest(site):
                bad, drops = walk(site)
                self.assertEqual(bad, [])
                # The bank ends 4 m down, below the land it stands on, so its own foot does not count.
                self.assertEqual([d for d in drops if d[1] > -2], [])

    def test_shut_locks_hold_air_where_there_is_none_outside(self):
        for site in SITES:
            if AIR[where(site)["body"]]:
                continue
            with self.subTest(site):
                d = load(site)
                for p in d["points"]:
                    if p["name"].endswith("_out"):
                        p["kind"] = "terminal"  # a point that is not a door keeps its leaf shut
                bad = set(walk(site, d)[0])
                with open(f"{OUT}/stack_{site}.ron") as f:
                    rooms = [(np.array(eval(a)), np.array(eval(h))) for a, h in
                             re.findall(r'kind: "interior", at: (\([^)]*\)), half: (\([^)]*\))', f.read())]
                inside = [p["name"] for p in d["points"] if p["kind"] != "door"
                          and any((np.abs(np.array(p["at"]) + [0, 0.5, 0] - a) < h).all() for a, h in rooms)]
                self.assertGreater(len(inside), 2)
                self.assertEqual([n for n in inside if f"point {n} unreachable" not in bad], [])

    def test_each_has_a_bed_fuel_work_and_a_clear_pad(self):
        for site in SITES:
            with self.subTest(site):
                d = load(site)
                self.assertLessEqual({"term_fuel", "term_shop", "term_jobs"}, {p["name"] for p in d["points"]})
                self.assertTrue(any(p["kind"] == "bed" for p in d["points"]))
                with open(f"{OUT}/stack_{site}.ron") as f:
                    at, half = re.search(r'name: "bay_pad_1", kind: "keep_clear", at: \(([^)]*)\), half: \(([^)]*)\)', f.read()).groups()
                at, half = (np.array([float(x) for x in s.split(",")]) for s in (at, half))
                self.assertEqual(sorted(half[[0, 2]]), [13, 21])  # a Tern
                lo, hi = at - half + [0, 0.15, 0], at + half + [0, 60, 0]
                for c in d["colliders"]:
                    ext = np.abs(check.rot(c["rot"])) @ c["half"]
                    a, b = np.array(c["at"]) - ext, np.array(c["at"]) + ext
                    self.assertFalse(((a < hi) & (b > lo)).all(), c)

    def test_footprint_circle_holds_the_footing(self):
        """The world code levels the land inside this circle."""
        for site in SITES:
            with self.subTest(site):
                far = max(np.hypot(*(np.abs(np.array(c["at"])[[0, 2]]) + np.array(c["half"])[[0, 2]])) for c in load(site)["colliders"]
                          if abs(c["at"][1] + 2) < 1e-6 and c["rot"][3] == 1 and c["half"][1] == 2)
                self.assertLessEqual(far, where(site)["radius"])

    def test_sites_on_one_moon_are_well_apart(self):
        v = {}
        for site in SITES:
            w = where(site)
            la, lo = math.radians(w["lat"]), math.radians(w["lon"])
            v.setdefault(w["body"], []).append(np.array([math.cos(la) * math.cos(lo), math.cos(la) * math.sin(lo), math.sin(la)]))
        for body, spots in v.items():
            for i, a in enumerate(spots):
                for b in spots[:i]:
                    self.assertGreater(RADIUS[body] * math.acos(min(1, a @ b)), 20)


if __name__ == "__main__":
    unittest.main()
