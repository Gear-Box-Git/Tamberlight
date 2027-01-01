"""Every finished ship must pass the checker. Run it on all of them, whoever built them, after changing the checker."""
import glob
import json
import os
import sys
import unittest
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import check                                            # noqa: E402
import doors                                            # noqa: E402
import solids                                           # noqa: E402

SHIPS = os.path.join(HERE, "..", "..", "..", "client", "assets", "ships")


# Doors with a fault that is still to be mended. Take a ship off when it is.
FAULTY_DOORS = set()
# Their ships are lined in black, walnut or dark grey.
DARK_MAKERS = {"Halloran Volt", "Calloway & Finch", "Ostrell Heavy"}
# Crates are still drawn where real cargo goes. Take a ship off when they are gone.
FULL_HOLDS = set()
# Rooms that are torn open on purpose.
TORN = {"patience_wreck": {"hangar"}}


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
            self.assertEqual({r for r, _ in solids.leaks(f)}, TORN.get(name, set()), "someone can climb out of these rooms with every door shut")
        self.each(look)

    def test_outer_doors_shut_flush_and_open_to_level_steps(self):
        def look(f, name):
            bad = doors.faults(f)
            self.assertEqual(bool(bad), name in FAULTY_DOORS, bad)
        self.each(look)

    def test_dark_cockpits_have_a_lamp_at_the_controls(self):
        """Black or walnut linings swallow the light of a lamp behind the seat, and then the helm is black in space."""
        def look(f, name):
            with open(os.path.join(f, name+".json")) as j:
                d = json.load(j)
            pilot = next((s for s in d["seats"] if s["role"] == "pilot"), None)
            if pilot is None or d["maker"] not in DARK_MAKERS:
                return
            at = np.array(pilot["eye"])-(0, .3, .7)
            light = 0
            for x in d["lamps"]:
                away = max(.1, float(np.linalg.norm(np.array(x["pos"])-at)))
                if x["group"] in ("cabin", "cockpit") and x["pos"][2] < pilot["eye"][2]+.9:
                    light += x["energy"]*max(0, 1-away/x["range"])/away
            self.assertGreater(light, 1.1)
        self.each(look)

    def test_no_step_is_so_near_a_low_door_that_a_head_catches(self):
        """On the edge of the Relay's cockpit step people stood with their head against the door frame, and stuck there."""
        def look(f, name):
            with open(os.path.join(f, name+".json")) as j:
                d = json.load(j)
            floors = [s for s in d["solids"] if s["kind"] in ("floor", "ramp") and abs(s["quat"][3]) > .9999]
            for o in d["doors"]:
                leaf = next((s for s in d["solids"] if s["door"] == o["group"] and s["when"] == "shut"), None)
                if leaf is None:
                    continue
                across = 0 if leaf["half"][0] < leaf["half"][2] else 2
                for way in (-1, 1):
                    for off in np.arange(.05, .46, .05):
                        p = list(o["pos"])
                        p[across] += way*off
                        tops = [s["pos"][1]+s["half"][1] for s in floors if all(abs(p[a]-s["pos"][a]) <= s["half"][a] for a in (0, 2))]
                        up = max([t-p[1] for t in tops if abs(t-p[1]) < .9] or [0])
                        self.assertFalse(up > .12 and up+1.82 > o["size"][1], f"{o['name']}: a step {off:.2f} m from it")
        self.each(look)

    def test_nothing_hangs_over_a_stair(self):
        self.each(lambda f, name: self.assertEqual(solids.over_stairs(f), []))

    def test_cargo_places_are_empty(self):
        def look(f, name):
            with open(os.path.join(f, name+".json")) as j:
                full = check.filled_places(json.load(j))
            self.assertEqual(bool(full), name in FULL_HOLDS, full)
        self.each(look)


class Solids(unittest.TestCase):
    def test_a_thin_sheet_across_a_doorway_is_found(self):
        door = {"door": "ramp", "when": "shut", "kind": "wall", "pos": [0, -9.4, -66.1], "half": [3.5, 2.8, .1], "quat": [0, 0, 0, 1]}
        ways = solids.doorways({"solids": [door]})
        for z in np.arange(-66.6, -65.6, .01):
            self.assertTrue(solids.Box(np.eye(3), np.array([-2, -11, z]), np.array([2, -8, z])).bars(ways), z)

    def test_a_beam_over_a_ramp_is_found(self):
        ramp = {"door": "ramp", "when": "open", "kind": "ramp", "pos": [0, -5, 4], "half": [1.3, .05, 4], "quat": [0, 0, 0, 1]}
        ways = solids.doorways({"solids": [ramp]})
        for y, there in ((-5, False), (-4, True), (-3.3, True), (-2.5, False)):
            self.assertEqual(solids.Box(np.eye(3), np.array([-2, y, 3]), np.array([2, y+.1, 3.3])).bars(ways), there, y)


if __name__ == "__main__":
    unittest.main()
