"""The Cob as exported: size limits, nodes, hubs, room to steer and spring, room for a helmet, triangles.

    python art/vehicles/test_cob.py            needs numpy only
"""
import json
import math
import struct
import unittest
from pathlib import Path

import numpy as np

DIR = Path(__file__).resolve().parents[2] / "client/assets/vehicles/cob"
INFO = json.loads((DIR / "cob.json").read_text())
CORNERS = ("fl", "fr", "bl", "br")
NODES = {"body", "steering_wheel", "lamp_head", "lamp_bar", "lamp_tail", "screen",
         *("wheel_"+c for c in CORNERS), *("arm_"+c for c in CORNERS)}


def load(lod):
    """name -> (corners of every triangle in game axes, UVs of its first surface), and the file's header."""
    data = (DIR / f"cob_lod{lod}.glb").read_bytes()
    n = struct.unpack("<I", data[12:16])[0]
    g = json.loads(data[20:20+n])
    blob = data[28+n:]

    def read(i):
        a = g["accessors"][i]
        v = g["bufferViews"][a["bufferView"]]
        kind = {5121: "<u1", 5123: "<u2", 5125: "<u4", 5126: "<f4"}[a["componentType"]]
        wide = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}[a["type"]]
        start = v.get("byteOffset", 0)+a.get("byteOffset", 0)
        size = np.dtype(kind).itemsize*wide
        step = v.get("byteStride", size)
        raw = b"".join(blob[start+k*step:start+k*step+size] for k in range(a["count"])) if step != size else blob[start:start+size*a["count"]]
        return np.frombuffer(raw, kind).reshape(a["count"], wide)

    out = {}
    for node in g["nodes"]:
        tris, uvs = [], None
        for p in g["meshes"][node["mesh"]]["primitives"]:
            v = read(p["attributes"]["POSITION"]).astype(float)
            if "rotation" in node:
                x, y, z, w = node["rotation"]
                m = np.array([[1-2*(y*y+z*z), 2*(x*y-z*w), 2*(x*z+y*w)],
                              [2*(x*y+z*w), 1-2*(x*x+z*z), 2*(y*z-x*w)],
                              [2*(x*z-y*w), 2*(y*z+x*w), 1-2*(x*x+y*y)]])
                v = v @ m.T
            v = v+node.get("translation", (0, 0, 0))
            tris.append(v[read(p["indices"]).ravel()].reshape(-1, 3, 3))
            if uvs is None:
                uvs = read(p["attributes"]["TEXCOORD_0"])
        out[node["name"]] = (np.concatenate(tris), uvs, node.get("translation", [0, 0, 0]))
    return out, g


def sample(tris, gap=.012):
    """Points over triangles, no further than about `gap` apart."""
    out = [tris.reshape(-1, 3)]
    size = np.maximum(np.linalg.norm(tris[:, 1]-tris[:, 0], axis=1), np.linalg.norm(tris[:, 2]-tris[:, 0], axis=1))
    for t, s in zip(tris, size):
        k = int(s/gap)+1
        if k < 2:
            continue
        u, v = (a.ravel()/k for a in np.meshgrid(np.arange(k+1), np.arange(k+1)))
        keep = u+v <= 1
        out.append(t[0]+u[keep, None]*(t[1]-t[0])+v[keep, None]*(t[2]-t[0]))
    return np.concatenate(out)


def about(axis, angle):
    c, s = math.cos(angle), math.sin(angle)
    return np.array({"y": [[c, 0, s], [0, 1, 0], [-s, 0, c]], "z": [[c, -s, 0], [s, c, 0], [0, 0, 1]]}[axis])


class Cob(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lods = [load(i) for i in range(3)]
        cls.nodes = cls.lods[0][0]

    def points(self, *names):
        return np.concatenate([self.nodes[n][0].reshape(-1, 3) for n in names])

    def test_size(self):
        p = self.points(*NODES)
        size = p.max(0)-p.min(0)
        self.assertLessEqual(size[2], 3.20)
        self.assertLessEqual(size[0], 1.62)
        self.assertLessEqual(p[:, 1].max(), 1.85)
        self.assertGreaterEqual(p[:, 1].min(), -.001)
        self.assertGreaterEqual(self.points(*[n for n in NODES if not n.startswith("wheel")])[:, 1].min(), .34)
        np.testing.assert_allclose(p.min(0), INFO["bounds"]["min"], atol=.01)
        np.testing.assert_allclose(p.max(0), INFO["bounds"]["max"], atol=.01)

    def test_files(self):
        for lod, ((nodes, g), most) in enumerate(zip(self.lods, (45_000, 10_500, 1_600))):
            self.assertEqual(set(nodes), NODES, f"lod{lod}")
            self.assertLessEqual(len(g["materials"]), 6)
            self.assertLessEqual(sum(len(t[0]) for t in nodes.values()), most, f"lod{lod}")

    def test_wheels(self):
        self.assertEqual([w["name"] for w in INFO["wheels"]], ["wheel_"+c for c in CORNERS])
        for w, c in zip(INFO["wheels"], CORNERS):
            hub = [.67 if c[1] == "r" else -.67, .40, -1.05 if c[0] == "f" else 1.05]
            np.testing.assert_allclose(w["hub"], hub, atol=1e-4)
            tris, _, at = self.nodes[w["name"]]
            np.testing.assert_allclose(at, hub, atol=1e-4)
            p = tris.reshape(-1, 3)-hub
            self.assertAlmostEqual(np.hypot(p[:, 1], p[:, 2]).max(), .40, delta=.004)
            self.assertLessEqual(np.abs(p[:, 0]).max(), .132)
            self.assertEqual(w["steers"], c[0] == "f")

    def test_steering_and_springs(self):
        """Nothing gets into a tyre at any lock and any height, and each arm stays inside its open wheel."""
        body = sample(self.nodes["body"][0])
        lamps = self.points("lamp_head", "lamp_bar", "lamp_tail", "screen", "steering_wheel")
        body = np.concatenate([body, lamps])
        for a in INFO["suspension"]["arms"]:
            wheel = next(w for w in INFO["wheels"] if w["name"] == a["wheel"])
            pivot, hub = np.array(a["pivot"]), np.array(wheel["hub"])
            np.testing.assert_allclose(self.nodes[a["name"]][2], pivot, atol=1e-4)
            arm = sample(self.nodes[a["name"]][0])
            locks = (-32, -20, -10, 0, 10, 20, 32) if wheel["steers"] else (0,)
            for turn, height in ((a["turn_down"], -.12), (a["turn_down"]/2, -.06), (0, 0), (a["turn_up"]/2, .07), (a["turn_up"], .14)):
                m = about("z", turn)
                at = pivot+m @ (hub-pivot)
                self.assertAlmostEqual(at[1]-hub[1], height, delta=.006)
                moved = (arm-pivot) @ m.T+pivot
                for lock in locks:
                    back = about("y", -math.radians(lock))
                    p = (body-at) @ back.T
                    inside = (np.abs(p[:, 0]) < .14) & (np.hypot(p[:, 1], p[:, 2]) < .41)
                    self.assertFalse(inside.any(), f"{a['wheel']} lock {lock} height {height}: {body[inside][:3]}")
                    q = (moved-at) @ back.T
                    out = q[:, 0]*np.sign(hub[0])                       # along the axle, outwards
                    r = np.hypot(q[:, 1], q[:, 2])
                    hit = ((r > .228) & (np.abs(out) < .130)) | ((r > .09) & (out > .025) & (out < .130))
                    self.assertFalse(hit.any(), f"{a['name']} in its wheel, lock {lock} height {height}: {moved[hit][:3]}")

    def test_people(self):
        self.assertEqual([s["name"] for s in INFO["seats"]], ["seat_driver", "seat_passenger"])
        self.assertLess(INFO["seats"][0]["pos"][0], 0)
        body = sample(self.nodes["body"][0])
        for s in INFO["seats"]:
            hip = np.array(s["pos"])
            above = (np.hypot(body[:, 0]-hip[0], body[:, 2]-hip[2]) < .22) & (body[:, 1] > hip[1]+.35)
            self.assertFalse((body[above, 1] < hip[1]+1.02).any(), "something where the helmet goes")
            self.assertTrue(.40 <= hip[1]-s["floor"] <= .52)

    def test_solids(self):
        self.assertTrue(4 <= len(INFO["solids"]) <= 8)
        for s in INFO["solids"]:
            self.assertGreaterEqual(s["pos"][1]-s["half"][1], .339)

    def test_screen_and_steering_wheel(self):
        tris, uv, _ = self.nodes["screen"]
        self.assertEqual(len(tris), 2)
        np.testing.assert_allclose(uv.min(0), (0, 0), atol=1e-6)
        np.testing.assert_allclose(uv.max(0), (1, 1), atol=1e-6)
        face = np.cross(tris[0][1]-tris[0][0], tris[0][2]-tris[0][0])
        self.assertGreater(face[2], 0, "the screen looks back at the driver")
        p = self.points("steering_wheel")-INFO["steering"]["pos"]
        along = p @ INFO["steering"]["axis"]
        self.assertLess(along.max(), .03)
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


if __name__ == "__main__":
    unittest.main()
