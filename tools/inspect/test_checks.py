"""python3 -m unittest discover -s tools/inspect        A good and a bad made-up shape for each check."""
import unittest

import numpy as np

import checks
import ground
import holes
import mirrored
import slits
import swing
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


def space(*things, data=None, kind="ship"):
    """things: (triangles, material). A floor and a back wall come with it: wall face at z = 0, room towards +z."""
    things = [(box((6, .1, 6), (0, -.05, 3)), "floor"), (box((6, 3, .1), (0, 1.5, -.05)), "wall"), *things]
    return Space(np.concatenate([t for t, _ in things]), np.array(["rooms"] * sum(len(t) for t, _ in things)), np.concatenate([[m] * len(t) for t, m in things]), data or {}, kind)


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


    def test_kept_and_left_out(self):
        """Pipe ends the Tern really had, and the tips of handles and chair legs that are meant."""
        what = lambda *t: [x["what"] for x in checks.ends(space(*t))]
        self.assertEqual(what((rod((0, 1, -.02), (0, 1, .5), .012), "steel")), [])
        self.assertEqual(what((rod((0, 1, -.02), (0, 1, .7), .03), "steel")), ["rail or rod has a bare cut end"])
        sign = (box((1, .3, .01), (0, 2, .055)), "paint")
        words = [(rod((-.3 + .1 * i, 2, .06), (-.3 + .1 * i, 2, .065), .03 + .002 * (i % 3), 10 + 2 * (i % 3)), "white") for i in range(7)]
        self.assertEqual(what(sign, *words, (rod((0, 2, .07), (0, 2, 4.1), .05), "steel"), (box((6, 3, .1), (0, 1.5, 4.05)), "wall")), ["pipe runs into a sign"])

    def test_duct(self):
        duct = lambda z: (box((.4, .3, z), (0, 2.4, z / 2)), "tin")
        far = (box((6, 3, .1), (0, 1.5, 3.05)), "wall")
        self.assertEqual([x["what"] for x in checks.ends(space(duct(2.8), far))], ["duct or boxed beam ends in the air"])
        self.assertEqual(checks.ends(space(duct(3.02), far)), [])


class Moves(unittest.TestCase):
    def door(self, things, pose, slides=None, hinges=()):
        s = space((box((1, 2, .05), (0, 1, 1)), "door"), *things)
        i = np.flatnonzero(s.mat == "door")
        return [x["part"] for x in checks.moves(s, [swing.Body("leaf", "leaf", i, pose, (), slides, hinges)])]

    def test_slides(self):
        go = lambda v: (np.eye(3), np.array([1.0, 0, 0]) * v)
        x = np.array([1.0, 0, 0])
        self.assertEqual(self.door([(box((.4, .8, .4), (1.2, .4, 1)), "chest")], go, x), ["rooms/chest"])
        self.assertEqual(self.door([(box((.4, .8, .4), (1.2, .4, 1.3)), "chest")], go, x), [])
        self.assertEqual(self.door([(box((3, 2.5, .1), (2.05, 1.25, 1)), "lining")], go, x), [])        # into its own wall

    def test_swings(self):
        o = np.array([-.5, 0, 1])

        def go(v):
            R = swing.turn((0, 1, 0), -1.5 * v)
            return R, o - R @ o
        hinge = [(o, np.array([0, 1.0, 0]))]
        self.assertEqual(self.door([(rod((0, 0, 1.6), (0, 2, 1.6), .04), "post")], go, None, hinge), ["rooms/post"])
        self.assertEqual(self.door([(rod((1, 0, 1.6), (1, 2, 1.6), .04), "post")], go, None, hinge), [])


class Parts(unittest.TestCase):
    """A lid of 1 m in a closed hull, 2 m wide, with a well under it."""

    def ship(self, lid, pose, back=False):
        hull = [(box((.5, .5, 2), (x, .25, 0)), "paint") for x in (-.75, .75)] + [(box((1, .5, .5), (0, .25, z)), "paint") for z in (-.75, .75)]
        hull.append((box((1, .1, 1), (0, .05, 0)), "paint"))
        things = [(box((lid, .05, lid), (0, .475, 0)), "lid"), *hull]
        s = Space(np.concatenate([t for t, _ in things]), np.array(["out:lid"] * 12 + ["out:hull"] * 12 * len(hull)), np.concatenate([[m] * len(t) for t, m in things]), {}, "ship")
        b = [swing.Body("out:lid", "lid", np.flatnonzero(s.mat == "lid"), pose)]
        return [x["what"] for x in checks.parts(s, b)]

    def test_hinged(self):
        o = np.array([-.5, .475, 0])

        def go(v):
            R = swing.turn((0, 0, 1), 1.6 * v)
            return R, o - R @ o
        self.assertEqual(self.ship(.99, go), [])
        self.assertEqual(self.ship(.92, go), ["slit round shut lid"])

    def test_loose(self):
        self.assertEqual(self.ship(.99, lambda v: (np.eye(3), np.array([0, .5, 0]) * v)), ["lid comes loose"])

    def thruster(self, deep, wall):
        """A cup 0.2 m wide and 0.1 m tall on a flat hull, `deep` m down into it, with a wall `wall` m in front."""
        a = np.linspace(0, 2 * np.pi, 13)
        ring = np.c_[np.cos(a), np.sin(a)] * .1
        low, high = np.c_[ring, np.zeros(13)], np.c_[ring, np.full(13, .1)]
        cup = np.array([t for i in range(12) for t in ((low[i], low[i + 1], high[i + 1]), (low[i], high[i + 1], high[i]), (low[i], low[i + 1], (0, 0, 0)))]) - (0, 0, deep)
        hull = np.concatenate([box((2, 2, .5), (0, 0, -.2501 if deep == 0 else -.25)), box((1, 1, .1), (0, 0, wall + .05))])
        s = Space(np.concatenate([cup, hull]), np.array(["out:hull"] * (len(cup) + len(hull))), np.array(["darkmetal"] * len(cup) + ["paint"] * len(hull)),
                  {"engines": [{"name": "jet", "kind": "small", "pos": [0, 0, .02], "fires": [0, 0, 1], "radius": .05}]}, "ship")
        return [x["what"] for x in checks.parts(s, [])]

    def test_thrusters(self):
        self.assertEqual(self.thruster(0, 3), [])
        self.assertEqual(self.thruster(.06, 3), ["jet is sunk in the hull"])
        self.assertEqual(self.thruster(0, .5), ["flame of jet strikes the ship"])

    def test_buried_engine(self):
        for plug, found in ((-.05, ["lift is filled by something near its mouth"]), (-3, [])):
            s = Space(np.concatenate([box((1, 1, .1), (0, 0, -.9)), box((2, 2, .1), (0, 0, plug))]), np.repeat("out:hull", 24), np.repeat(["throat", "paint"], 12),
                      {"engines": [{"name": "lift", "kind": "lift", "pos": [0, 0, 0], "fires": [0, 0, 1], "radius": .5}]}, "ship")
            self.assertEqual([x["what"] for x in checks.parts(s, [])], found)

    def test_wheel_through_door(self):
        round_it = [box((.1, 2, 1), (x, -1.5, 0)) for x in (-.3, .3)] + [box((1, 2, .1), (0, -1.5, z)) for z in (-.3, .3)]      # a door that reaches round its wheel, as the Wren's
        for high, more, found in ((-.4, [], ["wheel sticks out through its shut door"]), (.02, [], []), (-.4, round_it, [])):
            s = Space(np.concatenate([box((1, .02, 1), (0, -.5, 0)), *more, box((.4, .4, .4), (0, high, 0)), box((3, .1, 3), (0, 1, 0))]),
                      np.repeat(["out:door", "out:wheel", "out:hull"], [12 + 12 * len(more), 12, 12]), np.repeat(["paint"], 36 + 12 * len(more)), {}, "ship")
            still = lambda v: (np.eye(3), np.zeros(3))
            b = [swing.Body("out:door", "gear", np.flatnonzero(s.names == "out:door"), still), swing.Body("out:wheel", "gear", np.flatnonzero(s.names == "out:wheel"), still)]
            self.assertEqual([x["what"] for x in checks.parts(s, b) if "sticks out" in x["what"]], found)


class Place(unittest.TestCase):
    def test_measure(self):
        """measure.py --place: one box in the air, one pushed into another."""
        import measure
        import space as spaces
        names = ["floor#0", "a#0", "b#0", "c#0"]
        parts = [box((6, .1, 6), (0, -.05, 3)), box((.5, .5, .5), (0, .25, 1)), box((.5, .5, .5), (.3, .25, 1.1)), box((.3, .3, .3), (2, 1, 2))]
        s = Space(np.concatenate(parts), np.repeat(names, 12), np.repeat("tin", 48), {}, "place")
        was, spaces.place = spaces.place, lambda _: s
        try:
            self.assertEqual([(r["kind"], r["part"]) for r in measure.place("x")], [("floating", "c#0"), ("overlap", "a#0")])
        finally:
            spaces.place = was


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

    def test_a_place_to_sit_has_a_chair(self):
        desk = (box((1.4, .76, .5), (0, .38, .3)), "wood")
        chair = (box((.45, .08, .45), (0, .46, 1)), "cloth")
        d = {"points": [dict(name="seat_desk", kind="seat", at=[0, 0, 1.2], radius=1.3)], "probes": []}
        find = lambda *more: [x["what"] for x in checks.room(space(desk, *more, data=d, kind="place"))]
        self.assertEqual(find(chair), [])
        self.assertEqual(find(), ["seat seat_desk: nothing to sit on"])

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


class Mirrored(unittest.TestCase):
    def test_only_the_turned_over_triangle(self):
        right = np.array([[(0, 1), (1, 1), (0, 0)]], float)      # as every painted sheet in the ships: counted from the top, seen turned
        self.assertEqual(mirrored.flipped([("NO STEP", (.2, .6))], right), [])
        self.assertEqual(mirrored.flipped([("NO STEP", (.2, .6))], right[:, [0, 2, 1]]), [("NO STEP", 0)])
        self.assertEqual(mirrored.flipped([("NO STEP", (.9, .1))], right[:, [0, 2, 1]]), [])


class Slits(unittest.TestCase):
    def test_finds_the_corner_left_open(self):
        def closed(gap):
            walls = [box((4, 3, .1), (0, 1.5, -2)), box((4, 3, .1), (0, 1.5, 2)), box((.1, 3, 4.1), (-2, 1.5, 0)), box((.1, 3, 3.95 - gap), (2, 1.5, gap / 2)),
                     box((4.2, .1, 4.2), (0, 0, 0)), box((4.2, .1, 4.2), (0, 3, 0))]
            T = np.concatenate(walls)
            data = {"probes": [{"at": [0, 1.5, 0], "size": [4, 3, 4], "interior": True}]}
            return slits.slits(Space(T, np.repeat([f"w{i}" for i in range(len(walls))], 12), np.full(len(T), "x"), data, "place"))
        self.assertEqual(closed(0), [])
        found = closed(.1)
        self.assertEqual(len(found), 1)
        self.assertLess(np.hypot(found[0]["at"][0] - 2, found[0]["at"][2] + 2), .3)


class Underfoot(unittest.TestCase):
    """A room ten metres long with something across its floor."""
    def find(self, *more, mats=None):
        walls = [box((4, 3, .1), (0, 1.5, -5)), box((4, 3, .1), (0, 1.5, 5)), box((.1, 3, 10), (-2, 1.5, 0)), box((.1, 3, 10), (2, 1.5, 0))]
        parts = walls + list(more)
        T = np.concatenate(parts)
        data = {"spawns": [{"name": "arrive", "at": [0, 0, -3], "yaw": 0}], "points": [], "residents": [], "probes": []}
        s = Space(T, np.repeat([f"p{i}" for i in range(len(parts))], 12), np.repeat(mats or [f"m{i}" for i in range(len(parts))], 12), data, "place")
        feet = ground.walk(s, ground.skips(s))
        return ground.trips(s, feet, ground.skips(s), checks.row), ground.flicker(s, feet, checks.row), feet

    def test_a_flat_floor_has_none(self):
        trips, flick, feet = self.find(box((4, .1, 10), (0, -.05, 0)))
        self.assertEqual((trips, flick), ([], []))
        self.assertGreater(feet[0][:, 1].max() * .1, 4)                    # the walk reached the far end

    def test_tape_just_proud_of_a_box_is_fine(self):
        floor, tape = box((4, .1, 10), (0, -.05, 0)), lambda up: box((1, .01, 1), (0, up - .005, 0))
        self.assertFalse(self.find(floor, tape(.0004))[1])
        self.assertTrue(self.find(floor, tape(0))[1])

    def test_a_lip_and_a_sill(self):
        floor = box((4, .1, 10), (0, -.05, 0))
        for more in (box((4, .1, 5), (0, 0, 2.5)), box((4, .1, .3), (0, 0, 0))):
            trips = self.find(floor, more)[0]
            self.assertTrue(trips)
            self.assertAlmostEqual(trips[0]["high"], .05, 2)

    def test_steps_and_the_foot_of_a_locker_are_not_trips(self):
        floor = box((4, .1, 10), (0, -.05, 0))
        self.assertEqual(self.find(floor, box((4, .2, 5), (0, .1, 2.5)))[0], [])
        self.assertEqual(self.find(floor, box((1, .1, .5), (1.4, .05, 0)), box((1, 2, .05), (1.4, 1, .25)), box((.04, 2, .5), (.9, 1, 0)), box((.04, 2, .5), (1.9, 1, 0)))[0], [])

    def test_a_slot(self):
        trips = self.find(box((4, .1, 4.9), (0, -.05, -2.55)), box((4, .1, 4.9), (0, -.05, 2.55)), box((4, .1, 10), (0, -1, 0)))[0]
        self.assertTrue(any(t["what"] == "slot in the floor" for t in trips), trips)

    def test_two_floors_in_one_plane(self):
        flick = self.find(box((4, .1, 10), (0, -.05, 0)), box((2, .2, 2), (0, -.1, 0)))[1]
        self.assertEqual(len(flick), 1)


if __name__ == "__main__":
    unittest.main()
