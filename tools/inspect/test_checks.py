"""python3 -m unittest discover -s tools/inspect        A good and a bad made-up shape for each check."""
import unittest

import numpy as np

import checks
from space import Space


def box(size, at):
    x, y, z = np.array(size) / 2
    v = np.array([(a, b, c) for a in (-x, x) for b in (-y, y) for c in (-z, z)]) + np.array(at, float)
    q = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    return np.array([[v[a], v[b], v[c]] for f in q for a, b, c in ((f[0], f[1], f[2]), (f[0], f[2], f[3]))])


def rod(a, b, r, n=12):
    """A straight pipe with flat ends."""
    a, b = np.array(a, float), np.array(b, float)
    d = (b - a) / np.linalg.norm(b - a)
    u = np.cross(d, [0, 1, 0] if abs(d[1]) < .9 else [1, 0, 0]); u /= np.linalg.norm(u)
    w = np.cross(d, u)
    t = np.arange(n) * 2 * np.pi / n
    ring = (u * np.cos(t)[:, None] + w * np.sin(t)[:, None]) * r
    out = []
    for i in range(n):
        j = (i + 1) % n
        out += [(a + ring[i], a + ring[j], b + ring[j]), (a + ring[i], b + ring[j], b + ring[i]), (a, a + ring[j], a + ring[i]), (b, b + ring[i], b + ring[j])]
    return np.array(out)


def space(*things, data=None):
    """things: (triangles, material). A floor and a back wall come with it: wall face at z = 0, room towards +z."""
    things = [(box((6, .1, 6), (0, -.05, 3)), "floor"), (box((6, 3, .1), (0, 1.5, -.05)), "wall"), *things]
    return Space(np.concatenate([t for t, _ in things]), np.array(["rooms"] * sum(len(t) for t, _ in things)), np.concatenate([[m] * len(t) for t, m in things]), data or {}, "ship")


def books(y):
    return [(box((.028, .2 + .01 * (i % 2), .13), (.03 * i, y + .1 + .005 * (i % 2), .066)), "book") for i in range(5)]


class Loose(unittest.TestCase):
    def test_books(self):
        shelf = (box((.5, .02, .2), (.05, 1.19, .1)), "wood")
        self.assertEqual([x["what"] for x in checks.loose(space(*books(1.2)))], ["row with nothing under it"])
        self.assertEqual(checks.loose(space(shelf, *books(1.2))), [])

    def test_floating(self):
        bad, good = box((.2, .3, .05), (1, 1.5, .1)), box((.2, .3, .05), (1, 1.5, .0251))
        self.assertEqual([x["what"] for x in checks.loose(space((bad, "tin")))], ["touches nothing"])
        self.assertEqual(checks.loose(space((good, "tin"))), [])


class Ends(unittest.TestCase):
    def test_pipe(self):
        bad = checks.ends(space((rod((0, 2, -.02), (0, 2, 4), .05), "steel")))
        self.assertEqual([(x["what"], x["at"]) for x in bad], [("pipe ends in the air", [0, 2, 4])])
        far = (box((6, 3, .1), (0, 1.5, 4.05)), "wall")
        self.assertEqual(checks.ends(space(far, (rod((0, 2, -.02), (0, 2, 4), .05), "steel"))), [])

    def test_collar(self):
        collar = (rod((0, 2, 3.95), (0, 2, 4.05), .08), "steel")
        self.assertEqual(checks.ends(space(collar, (rod((0, 2, -.02), (0, 2, 4), .05), "steel"))), [])


class Signs(unittest.TestCase):
    def sheet(self):
        x, y = .4, .15
        a, b, c, d = [np.array([i, 1.6 + j, .01]) for i, j in ((-x, -y), (x, -y), (x, y), (-x, y))]
        return np.array([(a, b, c), (a, c, d)]), "print_test"

    def test_covered(self):
        self.assertEqual(checks.covered(space(self.sheet())), [])
        pipe = (rod((-2, 1.6, .15), (2, 1.6, .15), .05), "steel")
        bad = checks.covered(space(self.sheet(), pipe))
        self.assertEqual(len(bad), 1)
        self.assertEqual(bad[0]["by"], "rooms/steel")


class Room(unittest.TestCase):
    def chest(self):
        return [(box((1, .8, .5), (0, .4, .25)), "wood"), (box((.8, .25, .02), (0, .55, .51)), "wood"), (box((.2, .02, .03), (0, .55, .534)), "steel")]

    def test_drawer(self):
        self.assertEqual(checks.room(space(*self.chest())), [])
        machine = lambda z: (box((3, 1.5, .5), (0, .75, z + .25)), "steel")
        self.assertEqual([x["what"] for x in checks.room(space(*self.chest(), machine(.7)))], ["drawer: cannot open"])
        self.assertEqual([x["what"] for x in checks.room(space(*self.chest(), machine(.95)))], ["drawer: no space to stand once it is open"])

    def test_seat(self):
        d = {"rooms": [dict(name="a", min=[-3, 0, 0], max=[3, 3, 6])], "seats": [dict(name="seat_1", pos=[0, .5, 2], eye=[0, 1.2, 2], faces=[0, 0, 1])]}
        self.assertEqual(checks.room(space(data=d)), [])
        self.assertIn("head", checks.room(space((box((1, .1, 1), (0, 1.3, 2)), "steel"), data=d))[0]["what"])
        self.assertIn("knees", checks.room(space((box((1, .1, 1), (0, .66, 2.8)), "steel"), data=d))[0]["what"])

    def test_control(self):
        d = {"rooms": [dict(name="a", min=[-3, 0, 0], max=[3, 3, 6])], "terms": [dict(name="valve", pos=[0, 1.2, .1], use="valve", faces=[0, 0, 1], reach=1.2)]}
        self.assertEqual(checks.room(space(data=d)), [])
        self.assertEqual(len(checks.room(space((box((4, 2, 3), (0, 1, 1.8)), "steel"), data=d))), 1)


class List(unittest.TestCase):
    def test_needs_a_picture(self):
        import tempfile
        from pathlib import Path

        import assets
        keep, assets.LIST = assets.LIST, Path(tempfile.mkdtemp())
        try:
            row = dict.fromkeys(assets.MACHINE + assets.PEOPLE, "") | dict(asset="mug", by_eye="no")
            assets.write("test", [row])
            assets.look("test", "mug", open_=["handle floats"])
            self.assertEqual((assets.read("test")["mug"]["by_eye"], assets.bad()), ("no", []))
            assets.look("test", "mug", picture=__file__, fixed=["handle floats"])
            r = assets.read("test")["mug"]
            self.assertEqual((r["by_eye"], r["open"], r["fixed"], assets.bad()), ("yes", "", "handle floats", []))
            assets.write("test", [row | dict(by_eye="yes")])
            self.assertEqual(assets.bad(), ["test: mug"])
        finally:
            assets.LIST = keep


if __name__ == "__main__":
    unittest.main()
