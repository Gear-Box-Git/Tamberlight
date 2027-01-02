"""python -m unittest art.places.test_ostrell     Needs only the committed files, not a rebuild."""
import functools
import json
import re
import unittest

import numpy as np

from .check import rot, walk
from .kit.place import OUT

GROUND = ["ostrell_canyon_fort", "ostrell_high_watch", "ostrell_dust_clinic", "ostrell_ice_shelter", "ostrell_cold_battery", "ostrell_motor_pool"]
SITES = ["ostrell_bastion", *GROUND, "ostrell_picket"]
NUM = r"\(([-\d.e]+), ([-\d.e]+), ([-\d.e]+)\)"


@functools.lru_cache(None)
def load(name):
    with open(f"{OUT}/{name}.json") as f:
        return json.load(f)


def volumes(name, kind):
    with open(f"{OUT}/{name}.ron") as f:
        found = re.findall(rf'name: "(\w+)", kind: "{kind}", at: {NUM}, half: {NUM}', f.read())
    return {v[0]: (np.array(v[1:4], float), np.array(v[4:7], float)) for v in found}


def inside(name, at, half, open_doors=False):
    """Collision boxes whose bounds reach into a box."""
    d = load(name)
    pts = {p["name"]: p for p in d["points"]}
    out = []
    for c in d["colliders"]:
        p = pts.get(c["point"])
        mid = np.array(c["at"]) + (np.array(p["travel"]) if p and open_doors else 0)
        e = np.abs(rot(c["rot"])) @ np.array(c["half"])
        if (np.abs(mid - at) < e + half - 0.05).all():
            out.append((c["point"], mid.round(1).tolist()))
    return out


class Ostrell(unittest.TestCase):
    def test_everything_can_be_reached_on_foot(self):
        for n in SITES:
            with self.subTest(n):
                self.assertEqual(walk(n, verbose=False)[0], [])

    def test_moving_things_are_solid(self):
        for n in SITES:
            solid = {c["point"] for c in load(n)["colliders"]}
            for p in load(n)["points"]:
                if p["moves"] and not p["name"].startswith("ride_"):  # lamps that slide past behind the glass of a lift
                    self.assertIn(p["name"], solid, n)

    def test_pads_take_a_tern_and_nothing_stands_on_them(self):
        for n in GROUND:
            with self.subTest(n):
                pads, clear = volumes(n, "pad"), volumes(n, "keep_clear")
                self.assertTrue(pads)
                self.assertEqual(len(pads), len(clear))
                for _, half in pads.values():
                    self.assertGreaterEqual(min(half[0], half[2]), 21)
                for at, half in clear.values():
                    self.assertEqual(inside(n, at, half), [])

    def test_ships_fit_through_the_picket_frame(self):
        (at, half), = volumes("ostrell_picket", "job").values()
        self.assertGreaterEqual(half[0], 20)
        self.assertGreaterEqual(half[1], 14)
        self.assertEqual(inside("ostrell_picket", at, np.array([half[0], half[1], 40]) - 0.5), [])

    def test_every_site_offers_somewhere_to_sleep_and_something_to_do(self):
        for n in GROUND + ["ostrell_picket"]:
            kinds = [p["kind"] for p in load(n)["points"]]
            self.assertIn("bed", kinds, n)
            self.assertIn("terminal", kinds, n)


if __name__ == "__main__":
    unittest.main()
