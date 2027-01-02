"""python -m unittest art.places.test_pad_numbers     Builds the places with pads, but writes nothing.

One number for each pad: what the tower says, what the panels write and what is painted. The game counts pads from 0
in the order of the places' `pad_1`, `pad_2` or of Corrin's hangars, and adds one when it speaks or writes
(client/places/tests/run.gd holds it to that), so the paint must say the number in the pad's own name."""
import importlib
import os
import re
import unittest
from unittest import mock

import numpy as np

from .kit.mesh import Mesh
from .sites import corrin_hall_fill as fill
from .test_places import read

SITES = os.path.dirname(__file__) + "/sites/"


def painted(site):
    """A place and every word on it, as (words, capital height, where, which way it faces, mesh)."""
    words, text = [], Mesh.text

    def note(m, mat, s, size, at=(0, 0, 0), rot=np.eye(3), *a, **k):
        words.append((str(s), size, np.asarray(at, float), np.asarray(rot, float)[:, 2], m))
        return text(m, mat, s, size, at, rot, *a, **k)

    with mock.patch.object(Mesh, "text", note), mock.patch.dict(os.environ, VANTRY_PARTS="port"):
        return importlib.import_module(f"art.places.sites.{site}").build(), words


class PadNumbers(unittest.TestCase):
    # Every place with a pad is built for this, so it is in four parts that run side by side.
    def test_pads_are_painted_with_their_own_number_1(self):
        self.pads(0)

    def test_pads_are_painted_with_their_own_number_2(self):
        self.pads(1)

    def test_pads_are_painted_with_their_own_number_3(self):
        self.pads(2)

    def test_pads_are_painted_with_their_own_number_4(self):
        self.pads(3)

    def pads(self, part):
        seen = 0
        for site in sorted(f[:-3] for f in os.listdir(SITES) if f.endswith(".py"))[part::4]:
            if not os.path.exists(SITES + site + ".py") or not os.path.exists(f"{SITES}/../../../client/assets/places/{site}.ron"):
                continue
            if 'kind: "pad"' not in read(site + ".ron") or site in ("bay_small", "bay_large"):
                continue  # one bay of many, held to its own number below
            p, words = painted(site)
            pads = [v for v in p.volumes if v[1] == "pad"]
            numbers = [int(v[0][4:]) for v in pads if re.fullmatch(r"pad_\d+", v[0])]
            self.assertEqual(numbers, [*range(1, len(numbers) + 1)], f"{site}: the game counts pads in this order")
            for s, size, at, up, _ in words:
                if not s.isdigit() or size < 1 or up[1] < 0.9:
                    continue
                name = min(pads, key=lambda v: np.hypot(*(v[2] - at)[[0, 2]]))[0]
                self.assertEqual(int(s), int(name[4:]) if name[4:].isdigit() else 1, f"{site}: painted on {name}")
                seen += 1
        self.assertGreater(seen, 3)

    def test_each_corrin_bay_has_its_own_number(self):
        for site, carries, least in (("corrin_hangar", range(1, 9), 8), ("bay_small", range(6, 25), 3), ("bay_large", (12, 25, 26), 3)):
            p, words = painted(site)
            homes = {id(m): n for (n, _), m in p.numbers.items()}
            self.assertEqual(sorted(set(homes.values())), [*carries], site)
            for s, _, _, _, m in words:
                for n in re.findall(r"(?:PAD|BAY|HANGAR|FLAT|FREIGHT) *(\d+)", s) + re.findall(r"^\d+$", s) * (id(m) in homes):
                    self.assertEqual(int(n), homes.get(id(m)), f"{site}: {s!r} is on a bay that is not number {n}")
            said = [sorted(re.sub(r"\d+", "#", w[0]) for w in words if homes.get(id(w[4])) == n) for n in carries]
            self.assertGreaterEqual(len(said[0]), least, site)
            self.assertEqual(said, said[:1] * len(said), site)
            for name, m in p.own.items():  # and the game can show one bay's alone
                if id(m) in homes:
                    self.assertEqual(p.parent[name], f"home_{homes[id(m)]}")

    def test_lift_doors_in_the_hall_promise_no_number(self):
        """Any lift takes each rider to their own bay, so a number over a door would be wrong for most of them."""
        p, words = painted("corrin_hall")
        cars = sorted(v[0] for v in p.volumes if re.fullmatch(r"car_\d", v[0]))
        self.assertGreaterEqual(len(cars), 4)
        said, text = [], Mesh.text
        with mock.patch.object(Mesh, "text", lambda m, mat, s, *a, **k: (said.append(str(s)), text(m, mat, s, *a, **k))[1]):
            fill.lift_wall()
        walls = sum(len(v) for (_, piece, *_), v in p.inst.items() if piece == "ch_lift_wall")
        self.assertEqual(sum(s == "Hangars" for s in said) * walls, len(cars))
        said += [w[0] for w in words]
        self.assertEqual([s for s in said if re.fullmatch(r"(?i)(?:to )?hangar \d+", s)], [])


if __name__ == "__main__":
    unittest.main()
