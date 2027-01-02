"""The Wisp as exported: size, nodes, skis at every lock and height, the belt under its tunnel, room for two people's legs, triangles.

    python art/vehicles/test_wisp.py [folder]          needs numpy only
"""
import json
import math
import struct
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_cob import about, load as load_cob  # noqa: E402

DIR = Path(sys.argv.pop(1)) if len(sys.argv) > 1 and Path(sys.argv[1]).is_dir() else Path(__file__).resolve().parents[2] / "client/assets/vehicles/wisp"
INFO = json.loads((DIR / "wisp.json").read_text())
CORNERS = ("fl", "fr", "bl", "br")
NODES = {"body", "belt", "steering_wheel", "lamp_head", "lamp_bar", "lamp_tail", "screen",
         *("wheel_"+c for c in CORNERS), *("arm_"+c for c in CORNERS)}
HUBS = dict(fl=(-.47, .17, -.88), fr=(.47, .17, -.88), bl=(-.13, .17, .88), br=(.13, .17, .88))
UP, DOWN, LOCK = .10, .08, 28
HEIGHTS = (-DOWN, -DOWN/2, 0, UP/2, UP)
LOCKS = (-28, -19, -9, 0, 9, 19, 28)


def load(lod):
    """name -> (triangles in game axes, UVs of their corners, the node's place), and the file's header."""
    data = (DIR / f"wisp_lod{lod}.glb").read_bytes()
    n = struct.unpack("<I", data[12:16])[0]
    g, blob = json.loads(data[20:20+n]), data[28+n:]

    def read(i):
        a = g["accessors"][i]
        v = g["bufferViews"][a["bufferView"]]
        wide = {"SCALAR": 1, "VEC2": 2, "VEC3": 3}[a["type"]]
        return np.frombuffer(blob, {5121: "<u1", 5123: "<u2", 5125: "<u4", 5126: "<f4"}[a["componentType"]],
                             a["count"]*wide, v.get("byteOffset", 0)+a.get("byteOffset", 0)).reshape(-1, wide)
    out = {}
    for node in g["nodes"]:
        tris, uvs = [], []
        for p in g["meshes"][node["mesh"]]["primitives"]:
            v, at = read(p["attributes"]["POSITION"]).astype(float), read(p["indices"]).ravel()
            if "rotation" in node:
                q, w = np.array(node["rotation"][:3]), node["rotation"][3]
                v = v+2*np.cross(q, np.cross(q, v)+w*v)
            tris.append((v+node.get("translation", (0, 0, 0)))[at].reshape(-1, 3, 3))
            uvs.append(read(p["attributes"]["TEXCOORD_0"])[at].reshape(-1, 3, 2))
        out[node["name"]] = (np.concatenate(tris), np.concatenate(uvs), np.array(node.get("translation", [0, 0, 0]), float))
    return out, g


def turned(points, axis, angle):
    """Points about an axis through the origin."""
    k = np.asarray(axis, float)/np.linalg.norm(axis)
    c, s = math.cos(angle), math.sin(angle)
    return points*c+np.cross(k, points)*s+np.outer(points @ k, k)*(1-c)


def sample(tris, gap=.007):
    """Points over triangles, no further than `gap` apart, and no more than that takes for long thin ones."""
    out = [tris.reshape(-1, 3)]
    for t in tris:
        e = np.linalg.norm(t-np.roll(t, -1, 0), axis=1)
        k = int(e.argmax())
        if e[k] < gap:
            continue
        a, b, c = t[k], t[(k+1) % 3], t[(k+2) % 3]
        high = np.linalg.norm(np.cross(b-a, c-a))/e[k]
        for v in np.linspace(0, 1, int(high/gap)+2)[:-1]:
            u = np.linspace(0, 1, int(e[k]*(1-v)/gap)+2)[:, None]
            out.append((a+(b-a)*u)*(1-v)+c*v)
    p = np.concatenate(out)
    return p[np.unique(np.round(p/gap*2).astype(np.int64), axis=0, return_index=True)[1]]


def keys(p, gap):
    return (np.floor(p/gap).astype(np.int64)+2048) @ np.array([1, 4096, 4096*4096])


def about_here(b, gap=.008):
    """The cells of space within about `gap` of points of b, for `close`."""
    return np.unique(np.concatenate([keys(b+np.array([i, j, k])*gap, gap) for i in (-.5, .5) for j in (-.5, .5) for k in (-.5, .5)])), gap


def close(a, cells):
    """Which points of a are there."""
    near, gap = cells
    k = keys(a, gap)
    return a[near[np.minimum(np.searchsorted(near, k), len(near)-1)] == k]


def knee(hip, ankle, thigh, shin, out):
    """Where the knee of a leg goes: forward, leaning `out` sideways."""
    d = ankle-hip
    far = np.linalg.norm(d)
    along = (thigh**2-shin**2+far**2)/2/far
    way = np.array([out, .25, -1.0])
    way -= d*(way @ d)/far**2
    return hip+d/far*along+way/np.linalg.norm(way)*math.sqrt(thigh**2-along**2)


def off(points, a, b):
    """Distance of points from the line between a and b."""
    t = np.clip((points-a) @ (b-a)/((b-a) @ (b-a)), 0, 1)
    return np.linalg.norm(points-a-t[:, None]*(b-a), axis=1)


class Wisp(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lods = [load(i) for i in range(3)]
        cls.nodes = cls.lods[0][0]
        cls.cloud = {k: sample(v[0]) for k, v in cls.nodes.items()}
        cls.fixed = np.concatenate([cls.cloud[k] for k in ("body", "lamp_head", "lamp_bar", "lamp_tail", "screen")])
        cls.near = {k: about_here(cls.cloud[k]) for k in ("belt", "wheel_bl", "wheel_br")}
        cls.near["fixed"] = about_here(cls.fixed)

    def arm(self, corner, height):
        """The arm with its wheel lifted by height: its points, and where the hub is then."""
        a = next(x for x in INFO["suspension"]["arms"] if x["name"] == "arm_"+corner)
        turn = a["turn_up"]*height/UP if height > 0 else a["turn_down"]*-height/DOWN
        pivot, m = np.array(a["pivot"]), about("z", turn)
        return (self.cloud["arm_"+corner]-pivot) @ m.T+pivot, pivot+m @ (np.array(HUBS[corner])-pivot)

    def test_size(self):
        p = np.concatenate([v[0].reshape(-1, 3) for v in self.nodes.values()])
        size = p.max(0)-p.min(0)
        self.assertLessEqual(size[0], 1.15)
        self.assertLessEqual(size[2], 2.90)
        self.assertLessEqual(p[:, 1].max(), 1.45)
        self.assertGreaterEqual(p[:, 1].min(), -.001)
        np.testing.assert_allclose(p.min(0), INFO["bounds"]["min"], atol=.005)
        np.testing.assert_allclose(p.max(0), INFO["bounds"]["max"], atol=.005)
        self.assertGreater(self.nodes["body"][0][..., 1].min(), .10+.04, "what hangs on springs clears the ground at full travel")

    def test_files(self):
        for lod, (nodes, g) in enumerate(self.lods):
            self.assertEqual(set(nodes), NODES, f"lod{lod}")
            self.assertLessEqual(len(g["materials"]), 9)
            count = lambda n: sum(len(t[0]) for t in n.values())
            self.assertLessEqual(count(nodes), count(load_cob(lod)[0]), f"lod{lod} has more triangles than the Cob's")

    def test_wheels(self):
        for w, c in zip(INFO["wheels"], CORNERS, strict=True):
            self.assertEqual(w["name"], "wheel_"+c)
            np.testing.assert_allclose(w["hub"], HUBS[c], atol=1e-4)
            np.testing.assert_allclose(self.nodes[w["name"]][2], HUBS[c], atol=1e-4)
            self.assertEqual(w["hub"][1], w["radius"])
            self.assertEqual((w["steers"], w["rolls"]), (c[0] == "f", c[0] == "b"))
            p = self.nodes[w["name"]][0].reshape(-1, 3)
            if c[0] == "f":
                self.assertAlmostEqual(p[:, 1].min(), 0, delta=.001)
                self.assertAlmostEqual(np.ptp(p[:, 0]), w["width"], delta=.003)
            else:
                q = p-HUBS[c]
                self.assertAlmostEqual(np.hypot(q[:, 1], q[:, 2]).max(), .17-.031, delta=.002)     # just inside the belt
        self.assertAlmostEqual(self.nodes["belt"][0][..., 1].min(), 0, delta=.001)

    def test_skis(self):
        """At any lock and any height nothing of a ski or its arm gets into the body or the belt, or into the other."""
        for c in ("fl", "fr"):
            pivot = np.array(self.nodes["arm_"+c][2])
            for height in HEIGHTS:
                arm, at = self.arm(c, height)
                self.assertAlmostEqual(at[1]-.17, height, delta=.004)
                free = arm[np.abs(arm[:, 0]-pivot[0]) > .062]                        # past its brackets
                hit = close(free, self.near["fixed"])
                self.assertEqual(len(hit), 0, f"arm_{c} at {height}: {hit[:3]}")
                for lock in LOCKS:
                    ski = (self.cloud["wheel_"+c]-HUBS[c]) @ about("y", math.radians(lock)).T+at
                    hit = np.concatenate([close(ski, self.near["fixed"]), close(ski, self.near["belt"])])
                    self.assertEqual(len(hit), 0, f"wheel_{c} lock {lock} height {height}: {hit[:3]}")
                    q = (arm-at) @ about("y", -math.radians(lock)).T
                    inside = (np.abs(q[:, 0]) < .046) & (np.abs(np.abs(q[:, 2])-.062) < .005) & (q[:, 1] < .022) | (q[:, 1] < -.137) & (np.abs(q[:, 0]) < .085)
                    self.assertFalse(inside.any(), f"arm_{c} in its ski's foot, lock {lock} height {height}: {q[inside][:3]}")

    def test_belt(self):
        """The belt and its rear wheels rise together, clear of the tunnel and the arms."""
        roof = self.fixed[(np.abs(self.fixed[:, 0]) < .19) & (self.fixed[:, 2] > -.25) & (self.fixed[:, 2] < 1.1)][:, 1].min()
        self.assertGreater(roof-(self.nodes["belt"][0][..., 1].max()+UP), .008)
        for height in HEIGHTS:
            lift = np.array([0, height, 0])
            belt = self.cloud["belt"]+lift
            for what, p in (("belt", belt), ("wheel_bl", self.cloud["wheel_bl"]+lift), ("wheel_br", self.cloud["wheel_br"]+lift)):
                hit = close(p, self.near["fixed"])
                self.assertEqual(len(hit), 0, f"{what} at {height}: {hit[:3]}")
            both = {}
            for c, other in (("bl", "br"), ("br", "bl")):
                arm, at = self.arm(c, height)
                self.assertAlmostEqual(at[1]-.17, height, delta=.004)
                self.assertLess(abs(at[0]-HUBS[c][0]), .02)
                hit = close(arm-lift, self.near["belt"])
                self.assertEqual(len(hit), 0, f"arm_{c} in the belt at {height}: {hit[:3]}")
                free = arm[np.hypot(arm[:, 1]-at[1], arm[:, 2]-at[2]) > .040]
                both[c] = free
                for w in ("bl", "br"):
                    hit = close(free-lift, self.near["wheel_"+w])
                    self.assertEqual(len(hit), 0, f"arm_{c} in wheel_{w} at {height}: {hit[:3]}")
            self.assertEqual(len(close(both["bl"], about_here(both["br"], .005))), 0, f"the two arms at {height}")

    def test_belt_picture(self):
        """One material, v along the belt without a jump, and `v_per_metre` moves the tread the way the ground goes."""
        for nodes, g in self.lods:
            mesh = g["meshes"][next(n["mesh"] for n in g["nodes"] if n["name"] == "belt")]
            self.assertEqual(len(mesh["primitives"]), 1)
            self.assertIn("normalTexture", g["materials"][mesh["primitives"][0]["material"]])
            tris, uv, _ = nodes["belt"]
            tread = np.ptp(uv[..., 0], axis=1) > .6
            t, w = tris[tread], uv[tread]
            self.assertEqual(round(np.ptp(w[..., 1]), 3), round(np.ptp(w[..., 1])), "a whole number of pictures goes round")
            low = np.ptp(t[..., 1], axis=1)+t[..., 1].max(1) < .001
            self.assertTrue(low.any())
            for p, q in zip(t[low], w[low]):
                i, j = p[:, 2].argmin(), p[:, 2].argmax()
                per = (q[j, 1]-q[i, 1])/(p[j, 2]-p[i, 2])                          # v for each metre towards the tail
                # added to v, the offset moves the picture by -offset/per: one metre back for each metre ahead
                self.assertAlmostEqual(-INFO["belt"]["v_per_metre"]/per, 1, delta=.01)
            face = np.cross(t[low][:, 1]-t[low][:, 0], t[low][:, 2]-t[low][:, 0])
            self.assertTrue((face[:, 1] < 0).all(), "the tread faces the ground")

    def test_people(self):
        """Legs of a tall and a short person, in thick trousers, go between the saddle, the boards and the bars."""
        front, back = INFO["seats"]
        self.assertEqual((front["name"], back["name"]), ("seat_driver", "seat_passenger"))
        self.assertGreaterEqual(back["pos"][2]-front["pos"][2], .55)
        body = self.fixed
        bars = self.cloud["steering_wheel"]-INFO["steering"]["pos"]
        bars = np.concatenate([turned(bars, INFO["steering"]["axis"], math.radians(a))+INFO["steering"]["pos"] for a in LOCKS[::2]+(28,)])
        for s in INFO["seats"]:
            self.assertTrue(s["astride"])
            hip = np.array(s["pos"])
            self.assertTrue(.40 <= hip[1]-s["floor"] <= .55)
            under = body[(np.hypot(body[:, 0], body[:, 2]-hip[2]) < .05) & (body[:, 1] > .7)]
            self.assertAlmostEqual(under[:, 1].max(), hip[1], delta=.008)
            wide = np.abs(body[(body[:, 1] > hip[1]-.12) & (body[:, 1] < hip[1]+.03) & (body[:, 2] < hip[2]) & (body[:, 2] > hip[2]-.36)][:, 0]).max()
            self.assertAlmostEqual(wide, s["knees"], delta=.006)
            self.assertFalse(((np.hypot(body[:, 0], body[:, 2]-hip[2]) < .20) & (body[:, 1] > hip[1]+.10)).any(), "something where the trunk goes")
            for thigh, shin in ((.40, .39), (.45, .44)):
                for side in (-1, 1):
                    joint = hip+(side*.10, .08, 0)
                    ankle = np.array([side*.335, s["floor"]+.10, hip[2]-.13])
                    bend = knee(joint, ankle, thigh, shin, side*.35)
                    self.assertGreater(abs(bend[0])-.065, s["knees"], "knees clear the saddle")
                    on_seat = joint+(bend-joint)*.40                                 # up to here the thigh rests on the cushion
                    for a, b, r in ((on_seat, bend, .070), (bend, ankle, .058), (ankle+(0, -.045, .06), ankle+(0, -.045, -.17), .050)):
                        for what, p in (("body", body), ("bars", bars)):
                            if a is on_seat:
                                p = p[(p-a) @ (b-a) > 0]
                            d = off(p, a, b)
                            give = .010 if a is on_seat else 0                       # of the cushion
                            self.assertFalse((d < r-give).any(), f"{s['name']} {side} {thigh}: {what} {r-d.min():.3f} m into the leg at {p[d.argmin()]}")
                    sole = body[(np.abs(body[:, 0]-ankle[0]) < .05) & (np.abs(body[:, 2]-ankle[2]+.05) < .11) & (body[:, 1] < .5)]
                    self.assertAlmostEqual(sole[:, 1].max(), s["floor"], delta=.002)

    def test_solids(self):
        self.assertTrue(4 <= len(INFO["solids"]) <= 8)
        body, left = self.cloud["body"], None
        for s in INFO["solids"]:
            self.assertGreaterEqual(s["pos"][1]-s["half"][1], .31)
            inside = (np.abs(body-s["pos"]) <= np.array(s["half"])+.03).all(1)
            self.assertTrue(inside.any() or s["pos"][1] > 1)
            left = ~inside if left is None else left & ~inside
        self.assertLess(left.mean(), .12, "nearly all of the body is in a box")

    def test_screen_and_bars(self):
        tris, uv, _ = self.nodes["screen"]
        self.assertEqual(len(tris), 2)
        np.testing.assert_allclose((uv.min((0, 1)), uv.max((0, 1))), ((0, 0), (1, 1)), atol=1e-6)
        face = np.cross(tris[0][1]-tris[0][0], tris[0][2]-tris[0][0])
        self.assertGreater(face[2], 0, "the screen looks back at the driver")
        s = INFO["steering"]
        self.assertEqual((s["kind"], s["node"]), ("bars", "steering_wheel"))
        bars = self.cloud["steering_wheel"]-s["pos"]
        others = self.fixed[np.linalg.norm(self.fixed-s["pos"], axis=1) > .075]
        near = about_here(others)
        for a in LOCKS:
            hit = close(turned(bars, s["axis"], math.radians(a))+s["pos"], near)
            self.assertEqual(len(hit), 0, f"bars at {a}: {hit[:3]}")
        left, right = np.array(INFO["hands"])
        self.assertLess(left[0], right[0])
        for h in (left, right):
            d = np.linalg.norm(self.cloud["steering_wheel"]-h, axis=1)
            self.assertTrue(.010 < d.min() < .012, "the middle of the bar, under the grip")

    def test_lamps(self):
        self.assertEqual({x["kind"] for x in INFO["lamps"]}, {"head", "bar", "tail"})
        self.assertEqual(INFO["crates"], [])
        _, g = self.lods[0]
        glowing = {m["name"] for m in g["materials"] if any(m.get("emissiveFactor", [0]))}
        for name in ("lamp_head", "lamp_bar", "lamp_tail"):
            mesh = g["meshes"][next(n["mesh"] for n in g["nodes"] if n["name"] == name)]
            self.assertTrue(all(g["materials"][p["material"]]["name"] in glowing for p in mesh["primitives"]))
        for lamp in INFO["lamps"]:                                                   # each just in front of its glass
            d = np.linalg.norm(self.cloud["lamp_"+lamp["kind"]]-lamp["pos"], axis=1)
            self.assertLess(d.min(), .02)


if __name__ == "__main__":
    unittest.main()
