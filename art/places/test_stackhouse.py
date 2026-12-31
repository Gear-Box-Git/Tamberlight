"""python -m unittest art.places.test_stackhouse     Needs only the committed files, not a rebuild."""
import json
import re
import tempfile
import unittest
from unittest import mock

import numpy as np

from . import check
from .kit.place import OUT

NAME = "stackhouse"
_columns = check.columns


def thick(boxes):
    """The check samples every 0.25 m, so a rail or thin wall can slip between two rays. Give each at least one."""
    out = []
    for at, half, r in boxes:
        half = np.array(half, float)
        half[(np.abs(r[1]) < 0.5) & (half < 0.13)] = 0.13
        out.append((at, half, r))
    return _columns(out)


def walk(out=OUT):
    with mock.patch.object(check, "columns", thick):
        return check.walk(NAME, out, verbose=False)


class Stackhouse(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with open(f"{OUT}/{NAME}.json") as f:
            cls.d = json.load(f)

    def test_everything_reached_and_no_open_drops(self):
        bad, drops = walk()
        self.assertEqual(bad, [])
        self.assertEqual(drops, [])

    def test_shut_lock_keeps_the_pad_out(self):
        """With every door left shut, nothing inside can be reached from the pad."""
        d = json.loads(json.dumps(self.d))
        for p in d["points"]:
            if p["kind"] == "door":
                p["kind"] = "terminal"
        with tempfile.TemporaryDirectory() as tmp:
            with open(f"{tmp}/{NAME}.json", "w") as f:
                json.dump(d, f)
            bad = walk(tmp)[0]
        inside = {p["name"] for p in d["points"]} - {"term_fuel", "door_lock_out"}
        self.assertEqual(inside - {re.sub(r"point (\S+) unreachable", r"\1", b) for b in bad}, set())

    def test_has_the_basics_every_station_shares(self):
        names = {p["name"] for p in self.d["points"]}
        self.assertLessEqual({"bed_1", "term_fuel", "term_repair", "term_shop", "term_jobs"}, names)
        with open(f"{OUT}/{NAME}.ron") as f:
            pad = re.search(r'name: "pad_1", kind: "pad", at: \([^)]*\), half: \(([\d.]+), [\d.]+, ([\d.]+)\)', f.read())
        self.assertGreaterEqual(float(pad[1]), 13)  # a Tern is 26 x 42 m with room round it
        self.assertGreaterEqual(float(pad[2]), 21)

    def test_landing_ship_has_clear_space(self):
        """Nothing solid stands in the Tern's bay, or above it."""
        lo, hi = np.array([-13, 0.15, -57]), np.array([13, 60, -15])
        for c in self.d["colliders"]:
            ext = np.abs(check.rot(c["rot"])) @ c["half"]
            a, b = np.array(c["at"]) - ext, np.array(c["at"]) + ext
            self.assertFalse(((a < hi) & (b > lo)).all(), c)


if __name__ == "__main__":
    unittest.main()
