"""The three Volt ships against data/ships: python art/ships/arc_44/test_volt.py   (needs only numpy)"""
import json
import os
import re
import sys
import unittest

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..")
sys.path.insert(0, os.path.join(ROOT, "art", "ships"))
import check

PARTS = {"reactor", "cooler", "shield", "drive", "air", "scanner", "engines", "tanks", "fuses"}


def triples(text):
    return sorted(tuple(map(float, t)) for t in re.findall(r"\((-?[\d.]+), (-?[\d.]+), (-?[\d.]+)\)", text))


class Volt(unittest.TestCase):
    def test_models_match_flight_data(self):
        for ship in ("arc_44", "relay", "meridian"):
            with self.subTest(ship):
                folder = os.path.join(ROOT, "client", "assets", "ships", ship)
                self.assertEqual(check.check(folder)[0], [])
                with open(os.path.join(folder, ship+".json")) as f:
                    d = json.load(f)
                with open(os.path.join(ROOT, "data", "ships", ship+".ron")) as f:
                    ron = f.read()
                length, height, span = triples(re.search(r"size: (\(.*?\))", ron)[1])[0]
                parts = check.nodes(check.load(os.path.join(folder, ship+"_out_lod0.glb")))
                body = [v for k, v in parts.items() if v[1] and not k.startswith(("gear_", "door_", "lift_"))]
                size = [max(v[4][k] for v in body)-min(v[3][k] for v in body) for k in range(3)]
                for got, want in zip(size, (span, height, length)):
                    self.assertAlmostEqual(got/want, 1, delta=.03)
                feet = triples(re.search(r"feet: \[(.*?)\]", ron)[1])
                lift = triples(re.search(r"nozzles: \[(.*?)\]", ron)[1])
                for want, got in ((feet, [g["pos"] for g in d["gear"]]), (lift, [e["pos"] for e in d["engines"] if e["kind"] == "lift"])):
                    self.assertEqual(len(want), len(got))
                    for a, b in zip(want, sorted(map(tuple, got))):
                        for p, q in zip(a, b):
                            self.assertAlmostEqual(p, q, delta=.02)
                self.assertEqual(sum(e["kind"] == "main" for e in d["engines"]), 1)
                self.assertLessEqual(PARTS, {t["use"] for t in d["terms"]})


if __name__ == "__main__":
    unittest.main()
