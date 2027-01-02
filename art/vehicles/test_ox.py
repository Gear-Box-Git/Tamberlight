"""The Ox as exported: size limits, nodes, hubs, room to steer and spring with and without a load, room for the driver,
four crates clear of everything, boxes that match the body, triangles.

    python art/vehicles/test_ox.py            needs numpy only
"""
import itertools
import json
import math
import struct
import unittest
from pathlib import Path

import numpy as np

from test_cob import CORNERS, NODES, about, sample

DIR = Path(__file__).resolve().parents[2] / "client/assets/vehicles/ox"
INFO = json.loads((DIR / "ox.json").read_text())
COB = json.loads((DIR.parent / "cob/cob.json").read_text())
KIND = {5121: "<u1", 5123: "<u2", 5125: "<u4", 5126: "<f4"}
WIDE = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}


def load(lod):
    """name -> (corners of every triangle in game axes, UVs of its first surface, where the node is), and the header."""
    data = (DIR / f"ox_lod{lod}.glb").read_bytes()
    n = struct.unpack("<I", data[12:16])[0]
    g, blob = json.loads(data[20:20+n]), data[28+n:]

    def read(i):
        a = g["accessors"][i]
        v = g["bufferViews"][a["bufferView"]]
        assert "byteStride" not in v
        return np.frombuffer(blob, KIND[a["componentType"]], a["count"]*WIDE[a["type"]],
                             v.get("byteOffset", 0)+a.get("byteOffset", 0)).reshape(a["count"], -1)

    out = {}
    for node in g["nodes"]:
        x, y, z, w = node.get("rotation", (0, 0, 0, 1))
        m = np.array([[1-2*(y*y+z*z), 2*(x*y-z*w), 2*(x*z+y*w)], [2*(x*y+z*w), 1-2*(x*x+z*z), 2*(y*z-x*w)],
                      [2*(x*z-y*w), 2*(y*z+x*w), 1-2*(x*x+y*y)]])
        at = node.get("translation", [0, 0, 0])
        prims = g["meshes"][node["mesh"]]["primitives"]
        tris = [(read(p["attributes"]["POSITION"]).astype(float) @ m.T+at)[read(p["indices"]).ravel()].reshape(-1, 3, 3) for p in prims]
        out[node["name"]] = (np.concatenate(tris), read(prims[0]["attributes"]["TEXCOORD_0"]), at)
    return out, g


def crates():
    """Lowest and highest corner of each crate, in loading order."""
    return [(np.array(c["pos"])-(c["size"]/2, 0, c["size"]/2), np.array(c["pos"])+(c["size"]/2, c["size"], c["size"]/2)) for c in INFO["crates"]]


def skin(lo, hi, gap=.012):
    """Points all over a box."""
    lines = [np.linspace(a, b, int((b-a)/gap)+2) for a, b in zip(lo, hi)]
    out = []
    for k in range(3):
        for end in (lo[k], hi[k]):
            rest = [lines[i] if i != k else [end] for i in range(3)]
            out.append(np.stack(np.meshgrid(*rest), -1).reshape(-1, 3))
    return np.concatenate(out)


def inside(p, lo, hi, gap=0.0):
    return np.all((p > np.subtract(lo, gap)) & (p < np.add(hi, gap)), axis=1)


class Ox(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lods = [load(i) for i in range(3)]
        cls.nodes = cls.lods[0][0]
        body = np.concatenate([sample(cls.nodes[n][0]) for n in NODES if not n.startswith(("wheel_", "arm_"))])
        cls.body = body[np.unique(np.round(body/.004).astype(int), axis=0, return_index=True)[1]]

    def points(self, *names):
        return np.concatenate([self.nodes[n][0].reshape(-1, 3) for n in names])

    def moved(self, steps=5):
        """Every wheel with its arm at every height and lock: names, arm points, hub, turn back into the wheel's axes."""
        springs = INFO["suspension"]
        for a in springs["arms"]:
            wheel = next(w for w in INFO["wheels"] if w["name"] == a["wheel"])
            pivot, hub = np.array(a["pivot"]), np.array(wheel["hub"])
            arm = sample(self.nodes[a["name"]][0], .008)
            for turn in np.linspace(a["turn_down"], a["turn_up"], steps):
                m = about("z", turn)
                for lock in np.linspace(-INFO["steer_max_deg"], INFO["steer_max_deg"], 9) if wheel["steers"] else (0,):
                    yield f"{a['wheel']} turn {turn:.3f} lock {lock:.0f}", (arm-pivot) @ m.T+pivot, pivot+m @ (hub-pivot), about("y", -math.radians(lock))

    def test_size(self):
        p = self.points(*NODES)
        size = p.max(0)-p.min(0)
        self.assertLessEqual(size[0], 1.62)
        self.assertLessEqual(size[1], 1.85)
        self.assertLessEqual(size[2], 3.25)
        self.assertLessEqual(np.abs(p[:, 0]).max(), .81)
        self.assertGreaterEqual(p[:, 1].min(), -.001)
        self.assertGreaterEqual(self.points(*[n for n in NODES if not n.startswith("wheel")])[:, 1].min(), .18)
        np.testing.assert_allclose(p.min(0), INFO["bounds"]["min"], atol=.002)
        np.testing.assert_allclose(p.max(0), INFO["bounds"]["max"], atol=.002)

    def test_clears_the_crest_of_a_ramp(self):
        """Between the axles nothing is lower than 0.305 m, or it grounds going into the Tern and the Relay."""
        for lod, (nodes, _) in enumerate(self.lods):
            p = np.concatenate([sample(nodes[n][0], .02) for n in NODES if not n.startswith("wheel_")])
            low = p[(np.abs(p[:, 2]) < .95) & (p[:, 1] < .305)]
            self.assertEqual(len(low), 0, f"lod{lod}: {low[:3]}")
        for s in INFO["solids"]:
            self.assertGreaterEqual(s["pos"][1]-s["half"][1], .305)

    def test_files(self):
        """The limits of tools/check/budget."""
        for lod, ((nodes, g), most, surfaces) in enumerate(zip(self.lods, (45_000, 10_500, 1_600), (40, 30, 20))):
            self.assertEqual(set(nodes), NODES, f"lod{lod}")
            self.assertLessEqual(len(g["materials"]), 6)
            self.assertLessEqual(sum(len(m["primitives"]) for m in g["meshes"]), surfaces, f"lod{lod}")
            self.assertLessEqual(sum(len(t[0]) for t in nodes.values()), most, f"lod{lod}")

    def test_faces_look_outwards(self):
        """The game does not draw the backs of faces, so no piece may be inside out."""
        for lod, (nodes, _) in enumerate(self.lods):
            for name, (tris, _, _) in nodes.items():
                keys = np.unique(np.round(tris.reshape(-1, 3), 4), axis=0, return_inverse=True)[1].reshape(-1, 3)
                up = list(range(keys.max()+1))

                def top(i):
                    while up[i] != i:
                        up[i] = i = up[up[i]]
                    return i
                for a, b, c in keys:
                    up[top(a)] = up[top(b)] = top(c)
                piece = np.array([top(k) for k in keys[:, 0]])
                for p in np.unique(piece):
                    t = tris[piece == p]
                    q = t-t.reshape(-1, 3).mean(0)
                    edges = np.sort(np.concatenate([keys[piece == p][:, i] for i in ([0, 1], [1, 2], [2, 0])]), axis=1)
                    closed = np.all(np.unique(edges, axis=0, return_counts=True)[1] % 2 == 0)
                    if closed:
                        volume = np.einsum("ij,ij->", q[:, 0], np.cross(q[:, 1], q[:, 2]))/6
                        self.assertGreater(volume, -1e-9, f"lod{lod} {name}: inside out at {t.reshape(-1, 3).mean(0)}")

    def test_same_fields_as_the_cob(self):
        self.assertEqual(set(INFO), set(COB)-{"crate"} | {"crates"})
        self.assertEqual((INFO["name"], INFO["maker"]), ("Ox", "Harrow"))
        for k in ("wheels", "lamps", "solids", "seats"):
            self.assertEqual(set(INFO[k][0]), set(COB[k][0]))
        self.assertEqual(set(INFO["steering"]), set(COB["steering"]))
        self.assertEqual(set(INFO["suspension"]["arms"][0]), set(COB["suspension"]["arms"][0]))

    def test_wheels(self):
        self.assertEqual([w["name"] for w in INFO["wheels"]], ["wheel_"+c for c in CORNERS])
        np.testing.assert_allclose(np.mean([w["hub"] for w in INFO["wheels"]], 0)[[0, 2]], 0, atol=1e-6)
        for w, c in zip(INFO["wheels"], CORNERS):
            self.assertEqual((w["hub"][0] > 0, w["hub"][2] < 0, w["steers"]), (c[1] == "r", c[0] == "f", c[0] == "f"))
            tris, _, at = self.nodes[w["name"]]
            np.testing.assert_allclose(at, w["hub"], atol=1e-4)
            p = tris.reshape(-1, 3)-w["hub"]
            self.assertAlmostEqual(np.hypot(p[:, 1], p[:, 2]).max(), w["radius"], delta=.003)
            self.assertAlmostEqual(np.abs(p[:, 0]).max(), w["width"]/2, delta=.004)
            self.assertAlmostEqual(w["hub"][1], w["radius"], places=4)

    def test_steering_and_springs(self):
        """Nothing gets into a tyre at any lock and height: not the body, not a full load. Each arm stays in its open wheel."""
        r, half = INFO["wheels"][0]["radius"]+.008, INFO["wheels"][0]["width"]/2+.008
        load_ = np.concatenate([skin(*c) for c in crates()])
        for name, arm, at, back in self.moved():
            for what, pts in (("body", self.body), ("crates", load_)):
                p = (pts-at) @ back.T
                hit = (np.abs(p[:, 0]) < half) & (np.hypot(p[:, 1], p[:, 2]) < r)
                self.assertFalse(hit.any(), f"{what} in {name}: {pts[hit][:3]}")
            q = (arm-at) @ back.T
            out, rr = q[:, 0]*np.sign(at[0]), np.hypot(q[:, 1], q[:, 2])
            hit = (out > -half) & (out < half) & ((rr > .149) | (out > -.002))
            self.assertFalse(hit.any(), f"arm in {name}: {arm[hit][:3]}")
        for a in INFO["suspension"]["arms"]:
            hub = next(w["hub"] for w in INFO["wheels"] if w["name"] == a["wheel"])
            for turn, far in ((a["turn_up"], INFO["suspension"]["up"]), (a["turn_down"], -INFO["suspension"]["down"])):
                at = a["pivot"]+about("z", turn) @ np.subtract(hub, a["pivot"])
                self.assertAlmostEqual(at[1]-hub[1], far, delta=.002)
            np.testing.assert_allclose(self.nodes[a["name"]][2], a["pivot"], atol=1e-4)

    def test_arms_clear_the_body(self):
        """Outside their hinges the arms stay 3 mm off the body over the whole travel."""
        cell = .003
        for name, arm, _, _ in self.moved():
            arm = arm[np.abs(arm[:, 0]) > .305]
            near = self.body[inside(self.body, arm.min(0), arm.max(0), .01)]
            taken = {tuple(c) for c in np.round(near/cell).astype(int)}
            hit = [p for p in arm if tuple(np.round(p/cell).astype(int)) in taken]
            self.assertFalse(hit, f"arm of {name} touches the body: {hit[:3]}")

    def test_driver_has_room(self):
        self.assertEqual([s["name"] for s in INFO["seats"]], ["seat_driver"])
        s = INFO["seats"][0]
        hip, b = np.array(s["pos"]), self.body
        self.assertAlmostEqual(hip[1]-s["floor"], .42, delta=.005)
        self.assertAlmostEqual(s["floor"], FLOOR_AT(self, hip), delta=.01)
        round_head = (np.hypot(b[:, 0]-hip[0], b[:, 2]-hip[2]) < .22) & (b[:, 1] > hip[1]+.35)
        self.assertFalse((b[round_head, 1] < hip[1]+1.02).any(), "something where the helmet goes")
        room = {  # lowest and highest corner from the hip, game axes: -Z is forward
            "pack": ((-.19, .22, .12), (.19, .75, .32)),
            "elbows": ((-.42, .18, -.30), (.42, .70, .05)),
            "thighs and knees": ((-.26, .03, -.50), (.26, .16, -.22)),
            "shins": ((-.26, -.38, -.52), (.26, .03, -.24)),
            "feet": ((-.24, -.40, -.50), (.24, -.25, -.30)),
            "getting in from the left": ((-.80, -.05, -.20), (-.34, .95, .33)),
            "getting in from the right": ((.34, .02, -.20), (.80, .95, .25)),
            "a foot on the floor": ((-.80, -.39, -.12), (-.28, -.05, .30)),
        }
        for what, (lo, hi) in room.items():
            hit = inside(b, hip+lo, hip+hi)
            if what.startswith(("getting", "elbows")):                  # the steering wheel's rim is in front of these
                hit &= b[:, 2] > hip[2]-.24
            self.assertFalse(hit.any(), f"{what}: something at {b[hit][:3]}")

    def test_hands_reach_as_in_the_cob(self):
        def reach(i):
            return np.subtract(i["hands"], [i["seats"][0]["pos"]]*2)
        np.testing.assert_allclose(reach(INFO), reach(COB), atol=.03)

    def test_crates(self):
        c = INFO["crates"]
        self.assertEqual([x["size"] for x in c], [.8]*4)
        self.assertEqual([(x["pos"][0] > 0, x["pos"][2] > c[0]["pos"][2]+.1) for x in c], [(False, False), (True, False), (False, True), (True, True)])
        self.assertEqual(len({x["pos"][1] for x in c}), 1)
        self.assertTrue(.55 <= c[0]["pos"][1] <= .65)
        boxes = crates()
        for (a0, a1), (b0, b1) in itertools.combinations(boxes, 2):
            self.assertFalse(np.all((a0 < b1-1e-6) & (b0 < a1-1e-6)), "two crates in one place")
        everything = sample(np.concatenate([self.nodes[n][0] for n in NODES]))
        seat = np.array(INFO["seats"][0]["pos"])
        for i, (lo, hi) in enumerate(boxes):
            self.assertLessEqual(max(-lo[0], hi[0]), .81)
            self.assertLessEqual(hi[2], INFO["bounds"]["max"][2])
            hit = inside(everything, lo+(0, .003, 0), hi, .002)
            self.assertFalse(hit.any(), f"crate {i}: {everything[hit][:3]}")
            # it stands on the deck all over
            under = (np.abs(self.body[:, 1]-lo[1]) < .001) & inside(self.body, lo-(0, .01, 0), hi)
            for q in itertools.product((lo[0]+.03, (lo[0]+hi[0])/2, hi[0]-.03), (lo[2]+.03, (lo[2]+hi[2])/2, hi[2]-.03)):
                self.assertLess(np.hypot(*(self.body[under][:, [0, 2]]-q).T).min(), .02, f"no deck under crate {i}")
            self.assertGreater(lo[2]-seat[2], .5)

    def test_solids_match_the_body(self):
        """Every part of the body is in or near a box, and every box is filled by the body to its sides."""
        boxes = [(np.subtract(s["pos"], s["half"]), np.add(s["pos"], s["half"])) for s in INFO["solids"]]
        self.assertTrue(4 <= len(boxes) <= 12)
        b = self.body
        out = ~np.any([inside(b, lo, hi, .03) for lo, hi in boxes], axis=0)
        # small or flat things nobody walks into: under the floor, steering column, mirrors, the seat's hoop, lamps
        out &= b[:, 1] > .30
        self.assertLess(out.mean(), .12, f"{b[out].min(0)} {b[out].max(0)}")
        for lo, hi in boxes:
            p = self.body[inside(self.body, lo, hi, .012)]
            for k in range(3):
                self.assertLess(p[:, k].min()-lo[k], .035, f"{lo} {hi}")
                self.assertLess(hi[k]-p[:, k].max(), .035, f"{lo} {hi}")
            for c0, c1 in crates():
                self.assertFalse(np.all((lo < c1-1e-3) & (c0 < hi-1e-3)), f"box {lo} {hi} reaches into the load")

    def test_screen_and_steering_wheel(self):
        tris, uv, _ = self.nodes["screen"]
        self.assertEqual(len(tris), 2)
        np.testing.assert_allclose(uv.min(0), (0, 0), atol=1e-6)
        np.testing.assert_allclose(uv.max(0), (1, 1), atol=1e-6)
        self.assertGreater(np.cross(tris[0][1]-tris[0][0], tris[0][2]-tris[0][0])[2], 0, "the screen looks back at the driver")
        p = self.points("steering_wheel")-INFO["steering"]["pos"]
        self.assertLess((p @ INFO["steering"]["axis"]).max(), .03)
        for h in INFO["hands"]:
            self.assertAlmostEqual(np.linalg.norm(np.subtract(h, INFO["steering"]["pos"])), .16, delta=.002)
        self.assertLess(INFO["hands"][0][0], INFO["hands"][1][0])

    def test_lamps(self):
        self.assertEqual({x["kind"] for x in INFO["lamps"]}, {"head", "bar", "tail"})
        _, g = self.lods[0]
        glowing = {m["name"] for m in g["materials"] if any(m.get("emissiveFactor", [0]))}
        for name in ("lamp_head", "lamp_bar", "lamp_tail"):
            mesh = g["meshes"][next(n["mesh"] for n in g["nodes"] if n["name"] == name)]
            self.assertTrue(all(g["materials"][p["material"]]["name"] in glowing for p in mesh["primitives"]))
        for x in INFO["lamps"]:                                          # the light starts in front of its own glass
            p = self.points("lamp_"+x["kind"])
            self.assertLess(np.linalg.norm(p-x["pos"], axis=1).min(), .12)


def FLOOR_AT(test, hip):
    """Top of the floor beside the seat."""
    b = test.body
    near = (np.abs(np.abs(b[:, 0])-.5) < .1) & (np.abs(b[:, 2]-hip[2]) < .1) & (b[:, 1] < hip[1])
    return b[near, 1].max()


if __name__ == "__main__":
    unittest.main()
