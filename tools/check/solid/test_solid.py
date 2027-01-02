"""Plants faults in a small room and checks that each is found. Run: python3 -m unittest discover tools/check/solid"""
import unittest

import numpy as np

import shapes
import solid

FACES = [(0, 1, 3), (0, 3, 2), (4, 7, 5), (4, 6, 7), (0, 4, 5), (0, 5, 1), (2, 3, 7), (2, 7, 6), (0, 2, 6), (0, 6, 4), (1, 5, 7), (1, 7, 3)]


def box(at, half):
    corners = np.array([[(-1, 1)[i >> a & 1] * half[a] + at[a] for a in range(3)] for i in range(8)], float)
    return corners[np.array(FACES)]


class Room:
    """A floor and four walls, 6 m by 6 m, drawn and solid."""
    BASE = {"floor": ((0, -0.1, 0), (3, 0.1, 3)), "east": ((3.1, 1.2, 0), (0.1, 1.2, 3)), "west": ((-3.1, 1.2, 0), (0.1, 1.2, 3)),
            "south": ((0, 1.2, 3.1), (3, 1.2, 0.1)), "north": ((0, 1.2, -3.1), (3, 1.2, 0.1))}

    def __init__(self, drawn=None, hard=None, without=()):
        self.drawn = {**{k: v for k, v in self.BASE.items() if k not in without}, **(drawn or {})}
        self.hard = {**self.BASE, **(hard or {})}

    def look(self, hollow=()):
        d = shapes.Drawn()
        for name, (at, half) in self.drawn.items():
            d.add(name, box(at, half))
        b = shapes.Boxes([(at, half, np.eye(3), name) for name, (at, half) in self.hard.items()])
        found, _ = solid.look(d.done(), b, np.array([[0.0, 0, 0]]), hollow)
        return {(f["kind"], f["what"]) for f in found if not f["soft"]}


CRATE = ((1, 0.6, 1), (0.6, 0.6, 0.6))


class Tests(unittest.TestCase):
    def test_a_sound_room_has_nothing_wrong(self):
        self.assertEqual(Room().look(), set())
        self.assertEqual(Room(drawn={"crate": CRATE}, hard={"crate": CRATE}).look(), set())

    def test_a_crate_that_is_only_drawn(self):
        self.assertEqual(Room(drawn={"crate": CRATE}).look(), {("ghost", "crate")})

    def test_plants_may_be_walked_through(self):
        self.assertEqual(Room(drawn={"pot/foliage": CRATE}).look(), set())

    def test_a_wreck_is_drawn_as_she_lies(self):
        wall = box((0, 1, 0), (2, 1, 0.05))
        ship = {"turn": [0, 0.7071068, 0, 0.7071068], "at": [5, 0, 0], "bites": [[0, 1, 0, 0.8]], "lost": [{"part": "fin"}, {"part": "door", "turn": [0, 0, 0, 1], "at": [9, 0, 0]}]}
        home = {"fin": np.zeros(3), "door": np.array([0, 1, 0])}
        torn = shapes.wrecked(ship, "hull", wall, home)
        self.assertTrue(np.allclose(np.ptp(torn.reshape(-1, 3), axis=0), (0.1, 2, 4), atol=1e-5))    # turned across
        self.assertGreater(np.linalg.norm(torn.mean(1) - (5, 1, 0), axis=1).min(), 0.79)               # with a hole
        self.assertEqual(len(shapes.wrecked(ship, "fin", wall, home)), 0)
        self.assertTrue(np.allclose(shapes.wrecked(ship, "door", wall, home).reshape(-1, 3).mean(0), (9, 0, 0), atol=1e-5))

    def test_something_solid_that_nobody_sees(self):
        tall = ((1, 1, 1), (0.6, 1, 0.6))
        self.assertEqual(Room(hard={"crate": tall}).look(), {("unseen", "crate")})

    def test_a_drawn_floor_with_nothing_under_it(self):
        room = Room(drawn={"floor": ((1, -0.1, 0), (4, 0.1, 3))}, without=("east",))
        del room.hard["east"]
        self.assertIn(("hole", "floor"), room.look())

    def test_sand_that_runs_on_under_the_land_is_no_hole(self):
        for y, found in ((-0.5, False), (0.0, True)):
            room = Room(drawn={"yard/blown_sand": ((4.5, y - 0.05, 0), (1.3, 0.05, 2.9))}, without=("east",))
            del room.hard["east"]
            self.assertEqual(("hole", "yard/blown_sand") in room.look(), found, y)

    def test_a_floor_nobody_sees(self):
        self.assertEqual(Room(without=("floor",)).look(), {("air", "floor")})

    def test_nobody_drops_through_a_floor(self):
        cellar = {"cellar": ((0, -2.7, 0), (5, 0.1, 5))}          # solid, drawn nowhere, 2.6 m under the room
        self.assertEqual(Room(hard=cellar).look(), set())
        self.assertEqual(Room(hard={"beams": ((0, -0.4, 0), (5, 0.1, 5))}).look(), set())      # nor sinks into one
        room = Room(drawn={"floor": ((-1, -0.1, 0), (2, 0.1, 3))}, hard={**cellar, "floor": ((-1, -0.1, 0), (2, 0.1, 3))})
        self.assertIn(("air", "cellar"), room.look())               # but through a hole in it they do

    def test_a_door_without_a_box(self):
        self.assertEqual(Room().look(hollow=["door_flat"]), {("door", "door_flat")})

    def test_the_outline_is_the_servers(self):
        rust = (shapes.ROOT / "crates/tl-sim/src/hull.rs").read_text()
        for sum_ in ("high * 0.8", "high * 0.25", "long * 0.3", "(long - body) * (i as f64 / 3.0 - 1.0)", "[0.5, 0.75, 1.0]", "wide * reach - tip"):
            self.assertIn(sum_, rust, "hull.rs changed: change balls() here too")
        self.assertEqual(len(solid.balls((40, 8, 23))), 13)

    def test_worse_leaves_room_for_scatter_but_not_for_new_faults(self):
        self.assertEqual(solid.worse({"ghost": 10.4, "pokes_m": 8.0}, {"ghost": 10.0, "pokes_m": 8.0}), [])
        self.assertEqual(len(solid.worse({"ghost": 12.0, "hole": 1.0}, {"ghost": 10.0})), 2)

    def test_everything_reads(self):
        """The smallest place and ship, from their real files."""
        for found, numbers in (solid.look(*shapes.place("keel_up")), solid.look(*shapes.ship("stray"))):
            self.assertGreater(numbers["floor"], 1)


if __name__ == "__main__":
    unittest.main()
