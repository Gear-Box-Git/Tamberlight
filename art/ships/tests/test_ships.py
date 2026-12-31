"""Every finished ship must pass the checker. Run it on all of them, whoever built them, after changing the checker."""
import glob
import json
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import check                                            # noqa: E402
import doors                                            # noqa: E402
import solids                                           # noqa: E402

SHIPS = os.path.join(HERE, "..", "..", "..", "client", "assets", "ships")


# Doors with a fault that is still to be mended. Take a ship off when it is.
FAULTY_DOORS = {"commons", "conger", "stoat", "stoat_crew", "wren"}


class EveryShip(unittest.TestCase):
    def each(self, look):
        folders = sorted(os.path.dirname(p) for p in glob.glob(os.path.join(SHIPS, "*", "*_out_lod0.glb")))
        self.assertGreater(len(folders), 10)
        for f in folders:
            with self.subTest(ship=os.path.basename(f)):
                look(f, os.path.basename(f))

    def test_passes_the_checker(self):
        self.each(lambda f, _: self.assertEqual(check.check(f)[0], []))

    def test_nobody_passes_through_what_they_can_see(self):
        def look(f, name):
            with open(os.path.join(f, name+".json")) as j:
                if name != "tern" and not any(s["kind"] == "hull" for s in json.load(j)["solids"]):
                    return                              # not given its solid shapes yet
            self.assertEqual(solids.bare(f), [], "run python art/ships/solids.py for this ship")
            self.assertEqual(solids.leaks(f), [], "someone can climb out of these rooms with every door shut")
        self.each(look)

    def test_outer_doors_shut_flush_and_open_to_level_steps(self):
        def look(f, name):
            bad = doors.faults(f)
            self.assertEqual(bool(bad), name in FAULTY_DOORS, bad)
        self.each(look)


if __name__ == "__main__":
    unittest.main()
