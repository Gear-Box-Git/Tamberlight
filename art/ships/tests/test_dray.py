"""The Wren and Gannet as built must agree with their flight data, and stay out of players' hands until their step."""
import json
import os
import re
import sys
import unittest
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..", "..", "..")
sys.path.insert(0, os.path.join(HERE, ".."))
import check

NUM = r"(-?[\d.]+)"
TRIPLE = rf"\({NUM}, {NUM}, {NUM}\)"


def triples(text, key):
    return np.array(re.findall(TRIPLE, re.search(rf"{key}: \[(.*?)\]", text, re.S).group(1)), float)


def same_places(a, b, tol):
    a, b = np.array(a, float), np.array(b, float)
    return len(a) == len(b) and all(np.linalg.norm(b-p, axis=1).min() < tol for p in a) and all(np.linalg.norm(a-p, axis=1).min() < tol for p in b)


class Dray(unittest.TestCase):
    def each(self):
        for name in ("wren", "gannet"):
            folder = os.path.join(ROOT, "client", "assets", "ships", name)
            with open(os.path.join(ROOT, "data", "ships", name+".ron")) as f, open(os.path.join(folder, name+".json")) as g:
                yield name, folder, f.read(), json.load(g)

    def test_passes_the_ship_checker(self):
        for name, folder, _, _ in self.each():
            with self.subTest(name):
                self.assertEqual(check.check(folder)[0], [])

    def test_engines_wheels_and_size_match_flight_data(self):
        for name, folder, ron, d in self.each():
            with self.subTest(name):
                self.assertTrue(same_places([e["pos"] for e in d["engines"] if e["kind"] == "lift"], triples(ron, "nozzles"), .01))
                self.assertTrue(same_places([g["pos"] for g in d["gear"]], triples(ron, "feet"), .01))
                size = [float(q) for q in re.search(rf"size: {TRIPLE}", ron).groups()]
                parts = check.nodes(check.load(os.path.join(folder, name+"_out_lod0.glb")))
                fixed = [v for k, v in parts.items() if v[1] and not k.startswith(("gear_", "door_"))]
                lo, hi = np.min([v[3] for v in fixed], 0), np.max([v[4] for v in fixed], 0)
                for got, want in zip((hi-lo)[[2, 1, 0]], size):
                    self.assertLess(abs(got-want)/want, .06, f"{name}: {got:.2f} m, flight data says {want} m")

    def test_wren_stair_reaches_from_the_sill_to_the_ground(self):
        """It once tipped about its outer end, which left it hanging in the air."""
        _, folder, _, d = next(self.each())
        part = check.nodes(check.load(os.path.join(folder, "wren_out_lod0.glb")))["door_entry_stair"]
        slide, turn = (next(m for m in d["motions"] if m["part"] == "door_entry_stair" and m["kind"] == k) for k in ("slide", "turn"))
        c, s = np.cos(turn["amount"]), np.sin(turn["amount"])       # about the game's -Z, as the axis below confirms
        self.assertEqual(turn["axis"], [0, 0, -1])
        pivot = part[0]+np.array(slide["axis"])*slide["amount"]
        far = pivot+np.array([c, -s, 0])*(part[4]-part[0])[0]
        sill = next(q for q in d["doors"] if q["name"] == "door_entry")
        self.assertLess(abs(pivot[0]-sill["pos"][0]), .15)
        self.assertLess(abs(pivot[1]-sill["pos"][1]), .15)
        self.assertLess(abs(far[1]-d["ground"]), .15)

    def test_pilot_sees_over_the_nose(self):
        """A straight look 8 degrees down from the pilot's eye must clear the hull and the dash."""
        for name, _, _, d in self.each():
            with self.subTest(name):
                eye = np.array(next(s["eye"] for s in d["seats"] if s["role"] == "pilot"))
                pts = np.array([p for q in d["shape"] if q["name"].startswith(("hull", "bow")) for p in q["points"]])
                ahead = pts[(pts[:, 2] < eye[2]-1.5)]
                slope = (eye[1]-ahead[:, 1])/(eye[2]-ahead[:, 2])
                self.assertGreater(np.degrees(np.arctan(slope.min())), 8)


if __name__ == "__main__":
    unittest.main()
