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


def first_hit(at, ways, tri):
    """How far each line from a point goes before it meets one of the triangles, or infinity."""
    a, b, c = tri[:, 0], tri[:, 1]-tri[:, 0], tri[:, 2]-tri[:, 0]
    out, s = [], at-a
    q = np.cross(s, b)
    for w in ways:
        p = np.cross(w, c)
        with np.errstate(divide="ignore", invalid="ignore"):
            f = 1/np.einsum("ij,ij->i", b, p)
            u, v, t = f*np.einsum("ij,ij->i", s, p), f*(q@w), f*np.einsum("ij,ij->i", c, q)
            on = (u >= 0) & (v >= 0) & (u+v <= 1) & (t > 1e-4)
        out.append(t[on].min() if on.any() else np.inf)
    return np.array(out)


def in_the_bell(at, fires, r, tri):
    """True if something comes through the wall of a rocket bell: looking in from its mouth, the wall is a smooth curve all
    the way round, and a pipe or a plate is a jump in it. Smaller things than a twentieth of the way to the wall pass."""
    tri = tri[(np.linalg.norm(tri.mean(1)-at, axis=1)-np.linalg.norm(tri-tri.mean(1)[:, None], axis=2).max(1)) < 4*r]
    w = np.array(fires)/np.linalg.norm(fires)
    u = np.cross(w, (.3, .9, .2))
    u /= np.linalg.norm(u)
    v, round_ = np.cross(w, u), np.linspace(0, 2*np.pi, 72, endpoint=False)
    bent = abs(w).max() < .999                          # Calloway's jets leave their bells at a slant
    smooth = np.stack([np.ones(72)]+[f(k*round_) for k in (1, 2, 3) for f in (np.cos, np.sin) if bent], 1)
    for a in np.radians((20, 30, 40, 50)):
        d = first_hit(at, [-w*np.cos(a)+(u*np.cos(t)+v*np.sin(t))*np.sin(a) for t in round_], tri)
        good = np.isfinite(d)
        for _ in range(6):                              # the curve of the wall, leaving out what stands off it
            if good.sum() < 40:
                return True
            off = d-smooth @ np.linalg.lstsq(smooth[good], d[good], rcond=None)[0]
            good = np.isfinite(d) & (abs(off) < max(.05*np.median(d), 1.5*np.median(abs(off[good]))))
        if (abs(off) > .05*np.median(d)).any():
            return True
    return False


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

    def test_nothing_comes_through_the_wall_of_a_rocket(self):
        def look(f, name):
            with open(os.path.join(f, name+".json")) as j:
                d = json.load(j)
            tri = check.triangles(os.path.join(f, name+"_out_lod0.glb"), {m["part"] for m in d["motions"]})
            self.assertEqual([e["name"] for e in d["engines"] if e["kind"] != "small"
                              and in_the_bell(np.array(e["pos"]), e["fires"], e["radius"], tri)], [])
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


class Bells(unittest.TestCase):
    def test_a_pipe_through_a_bell_is_found(self):
        t = np.linspace(0, 2*np.pi, 41)
        ring = lambda r, y: np.stack([r*np.cos(t), np.full(41, y), r*np.sin(t)], 1)
        a, b = ring(1, 0), ring(.4, 1.5)
        wall = np.concatenate([np.stack([a[:-1], a[1:], b[1:]], 1), np.stack([a[:-1], b[1:], b[:-1]], 1), np.stack([b[:-1], b[1:], np.tile((0, 1.5, 0), (40, 1))], 1)])
        pipe = np.array([[(.5, .6, -.05), (1.2, .6, -.05), (1.2, .6, .05)], [(.5, .6, -.05), (1.2, .6, .05), (.5, .6, .05)]])
        look = lambda tri: in_the_bell(np.zeros(3), (0, -1, 0), 1, tri)
        self.assertFalse(look(wall))
        self.assertTrue(look(np.concatenate([wall, pipe])))


if __name__ == "__main__":
    unittest.main()
