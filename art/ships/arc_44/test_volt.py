"""The three Volt ships against data/ships: python art/ships/arc_44/test_volt.py   (needs only numpy)"""
import json
import os
import re
import sys
import unittest

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..")
sys.path.insert(0, os.path.join(ROOT, "art", "ships"))
import importlib

import numpy as np

import check
from solids import posed

PARTS = {"reactor", "cooler", "shield", "drive", "air", "scanner", "engines", "tanks", "fuses"}


def triples(text):
    return sorted(tuple(map(float, t)) for t in re.findall(r"\((-?[\d.]+), (-?[\d.]+), (-?[\d.]+)\)", text))


VOLT = ("arc_44", "relay", "meridian")


def built(ship, stem, pose, lo, hi):
    """The triangles of a model near a box given in build axes, as the ship is made: x right, y ahead, z up."""
    box = [(np.array((lo[0], lo[2], -hi[1])), np.array((hi[0], hi[2], -lo[1])))]
    parts = posed(os.path.join(ROOT, "client", "assets", "ships", ship), stem, pose, box)
    return np.concatenate(list(parts.values()))[..., [0, 2, 1]]*(1, -1, 1)


def first(tris, o, d):
    """How far along a ray the first face is that looks at it (the game draws no backs), or inf."""
    a, u, v = tris[:, 0], tris[:, 1]-tris[:, 0], tris[:, 2]-tris[:, 0]
    front = np.cross(u, v) @ d < 0
    a, u, v = a[front], u[front], v[front]
    h = np.cross(d, v)
    det = (u*h).sum(1)
    ok = np.abs(det) > 1e-12
    a, u, v, h, det = a[ok], u[ok], v[ok], h[ok], det[ok]
    s = o-a
    q = np.cross(s, u)
    i, j, t = (s*h).sum(1)/det, q @ d/det, (v*q).sum(1)/det
    hit = (i >= -1e-6) & (j >= -1e-6) & (i+j <= 1+1e-6) & (t > 0)
    return t[hit].min() if hit.any() else np.inf


class Volt(unittest.TestCase):
    def test_no_sky_along_a_hinge(self):
        """Straight through each wing and fin, across the hinge line, at both ends of the travel and in between."""
        for ship in VOLT:
            m = importlib.import_module(ship+".ship")
            if ship == "relay":
                edges = [(m.INNER, .55, 2.4, .8), (m.OUTER, .4, 3.4, .78), (m.FIN, .45, m.FIN.span, .70)]
            elif ship == "arc_44":
                edges = [(m.WING, .9, 2.3, .8), (m.WING, 2.3, 4.2, .8), (m.FIN, .22, 1.28, .72)]
            else:
                edges = [(m.WING, 1.8, 9.0, .84), (m.WING, 9.0, 19.6, .84), (m.FIN, .8, 7.45, .74)]
            for blade, u0, u1, c0 in edges:
                ends = [np.array(blade.at(u, c0)) for u in (u0, u1)]
                normal = np.array((-np.sin(blade.cant), 0, np.cos(blade.cant)))
                for pose in (-1, 0, 1):
                    tris = built(ship, "out_lod0", {"flap_right": pose, "rudder_right": pose}, np.minimum(*ends)-2, np.maximum(*ends)+2)
                    for f in (.2, .5, .8):
                        mid = ends[0]+(ends[1]-ends[0])*f
                        with self.subTest(ship=ship, span=u0, pose=pose, at=f):
                            for a in np.arange(-.3, .15, .01):
                                o = mid+(0, a, 0)
                                self.assertLess(first(tris, o-3*normal, normal), np.inf, f"sky at {a:.2f} m from the hinge")

    def test_lift_bells_are_clear_and_their_bays_closed(self):
        """From below: nothing of a room reaches into a bell, and no look past it leads inside."""
        for ship in VOLT:
            with open(os.path.join(ROOT, "client", "assets", "ships", ship, ship+".json")) as f:
                engines = json.load(f)["engines"]
            for e in (e for e in engines if e["kind"] == "lift"):
                at = np.array((e["pos"][0], -e["pos"][2], e["pos"][1]))
                r = e["r"] if "r" in e else e["radius"]
                lo, hi = at-(3*r+.5, 3*r+.5, 2), at+(3*r+.5, 3*r+.5, 3)
                out, inside = (built(ship, stem, {"lift": 1}, lo, hi) for stem in ("out_lod0", "in"))
                d = np.array((0.0, 0, 1))
                for x in np.linspace(-1.05*r, 1.05*r, 7):
                    for y in np.linspace(-1.05*r, 1.05*r, 7):
                        o = at+(x, y, -1.5)
                        with self.subTest(ship=ship, engine=e["name"], x=round(x, 2), y=round(y, 2)):
                            skin, room = first(out, o, d), first(inside, o, d)
                            self.assertLess(skin, np.inf)
                            self.assertGreater(room, skin-.02)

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
