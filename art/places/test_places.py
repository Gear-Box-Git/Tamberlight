"""python -m unittest art.places.test_places     Needs only the committed files, not a rebuild."""
import functools
import json
import math
import os
import unittest

from .check import walk
from .kit.place import OUT

PLACES = ["corrin_hangar", "vantry", "reefwright_shell"]


def read(file):
    with open(f"{OUT}/{file}") as f:
        return f.read()


def load(name):
    return json.loads(read(name + ".json"))


walked = functools.lru_cache(None)(lambda name: walk(name, verbose=False))


class Places(unittest.TestCase):
    def test_everything_can_be_reached_on_foot(self):
        for n in PLACES:
            with self.subTest(n):
                self.assertEqual(walked(n)[0], [])

    def test_vantry_has_no_unguarded_drops(self):
        self.assertEqual(walked("vantry")[1], [])

    def test_solid_boxes_have_a_size(self):
        for file in sorted(os.listdir(OUT)):
            if file.endswith(".json"):
                for c in json.loads(read(file)).get("colliders", []):
                    self.assertGreater(min(c["half"]), 0, f"{file}: {c}")

    def test_moving_things_are_solid(self):
        for n in PLACES:
            d = load(n)
            solid = {c["point"] for c in d["colliders"]}
            for p in d["points"]:
                if p["moves"]:
                    self.assertIn(p["name"], solid)
                    self.assertGreater(p["seconds"], 0)

    def test_four_home_hangars_do_not_overlap(self):
        """Every hangar box, turned to each of the four homes, stays clear of the other three."""
        homes = [s for s in load("corrin_hub")["spawns"] if s["name"].startswith("hangar_origin_")]
        self.assertEqual(len(homes), 4)
        from .check import rot
        import numpy as np
        rects = []
        for h in homes:
            c, s = math.cos(math.radians(h["yaw"])), math.sin(math.radians(h["yaw"]))
            r = np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])
            out = []
            for b in load("corrin_hangar")["colliders"]:
                at, e = r @ b["at"] + h["at"], np.abs(r @ rot(b["rot"])) @ b["half"]
                out.append((at - e, at + e))
            rects.append(out)
        for i in range(4):
            for j in range(i):
                a, b = (np.array(rects[k]) for k in (i, j))  # boxes x (low, high) x axis
                hit = (a[:, None, 0] < b[None, :, 1] - 0.01) & (b[None, :, 0] < a[:, None, 1] - 0.01)
                self.assertFalse(hit.all(2).any(), f"homes {i + 1} and {j + 1} touch")

    def test_three_pads_with_room_for_a_tern(self):
        import re
        ron = read("vantry.ron")
        pads = re.findall(r'name: "(pad_\d)", kind: "pad", at: \([^)]*\), half: \(([\d.]+), [\d.]+, ([\d.]+)\)', ron)
        self.assertEqual([p[0] for p in pads], ["pad_1", "pad_2", "pad_3"])
        for _, x, z in pads:
            self.assertGreaterEqual(min(float(x), float(z)), 21)


if __name__ == "__main__":
    unittest.main()
