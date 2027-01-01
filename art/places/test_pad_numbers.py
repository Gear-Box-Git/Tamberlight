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
    def test_pads_are_painted_with_their_own_number(self):
        seen = 0
        for site in sorted(f[:-3] for f in os.listdir(SITES)):
            if not os.path.exists(SITES + site + ".py") or not os.path.exists(f"{SITES}/../../../client/assets/places/{site}.ron"):
                continue
            if 'kind: "pad"' not in read(site + ".ron"):
                continue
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
        self.assertGreater(seen, 30)

    def test_each_corrin_hangar_has_its_own_number(self):
        p, words = painted("corrin_hangar")
        homes = {id(m): n for (n, _), m in p.numbers.items()}
        for s, _, _, _, m in words:
            for n in re.findall(r"(?:PAD|BAY|HANGAR|FLAT|FREIGHT) *(\d+)", s) + re.findall(r"^\d+$", s) * (id(m) in homes):
                self.assertEqual(int(n), homes.get(id(m)), f"{s!r} is on a hangar that is not number {n}")
        said = [sorted(re.sub(r"\d+", "#", w[0]) for w in words if homes.get(id(w[4])) == n) for n in range(1, 5)]
        self.assertGreater(len(said[0]), 8)
        self.assertEqual(said, said[:1] * 4)
        for name, m in p.own.items():  # and the game can show one hangar's alone
            if id(m) in homes:
                self.assertEqual(p.parent[name], f"home_{homes[id(m)]}")

    def test_lift_doors_in_the_hall_say_where_they_go(self):
        walls, bay = {}, fill.bay

        def note(p, name, m, i, *a, **k):
            walls[id(m)] = i  # drawn round the middle of this bay
            return bay(p, name, m, i, *a, **k)

        with mock.patch.object(fill, "bay", note):
            p, words = painted("corrin_hall")
        cars = {int(v[0][4:]): v[2] for v in p.volumes if re.fullmatch(r"car_\d", v[0])}
        self.assertEqual(sorted(cars), [1, 2, 3, 4])
        signs = [(int(s[-1]), fill.stand(fill.mid(walls[id(m)]) + at[2], at[0])[0]) for s, _, at, _, m in words if re.fullmatch(r"(?i)hangar \d", s)]
        self.assertEqual(len(signs), 4)
        for n, at in signs:
            self.assertEqual(min(cars, key=lambda c: np.linalg.norm(cars[c] - at)), n)


if __name__ == "__main__":
    unittest.main()
