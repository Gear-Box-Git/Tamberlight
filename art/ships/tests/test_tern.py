"""The Tern's outside in motion: nothing stands in her lift engines, and her side door and its stair clear themselves and the hull."""
import json
import os
import sys
import tempfile
import unittest

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import solids                                           # noqa: E402

TERN = os.path.join(os.path.dirname(__file__), "..", "..", "..", "client", "assets", "ships", "tern")
GROUND = -4.0


def moved(**at):
    """Her parts with these motion groups part way, each part moving only in its own stretch of the way."""
    d, pose = json.load(open(os.path.join(TERN, "tern.json"))), {}
    for i, m in enumerate(d["motions"]):
        x = at.get(m["group"], 0)
        plain = m["start"] == 0 and m["end"] == 1       # flaps and rudders go both ways
        pose[str(i)] = x if plain else min(1, max(0, (x-m["start"])/(m["end"]-m["start"])))
        m["group"] = str(i)
    with tempfile.TemporaryDirectory() as t:
        t = os.path.join(t, "tern")
        os.mkdir(t)
        json.dump(d, open(os.path.join(t, "tern.json"), "w"))
        os.symlink(os.path.abspath(os.path.join(TERN, "tern_out_lod0.glb")), os.path.join(t, "tern_out_lod0.glb"))
        return solids.posed(t, "out_lod0", pose)


def pierced(a, b):
    """Where edges of mesh a go through faces of mesh b."""
    p = np.concatenate([a[:, i] for i in range(3)])
    q = np.concatenate([a[:, (i+1) % 3] for i in range(3)])
    lo, hi, out = np.minimum(p, q), np.maximum(p, q), []
    for t in b[((b.max(1) >= lo.min(0)) & (b.min(1) <= hi.max(0))).all(1)]:
        k = ((lo <= t.max(0)) & (hi >= t.min(0))).all(1)
        n = np.cross(t[1]-t[0], t[2]-t[0])
        u, v = (p[k]-t[0]) @ n, (q[k]-t[0]) @ n
        m = u*v < 0
        x = p[k][m]+(q[k][m]-p[k][m])*(u[m]/(u[m]-v[m]))[:, None]
        out.append(x[np.all([np.cross(t[(i+1) % 3]-t[i], x-t[i]) @ n >= 0 for i in range(3)], 0)])
    return np.concatenate(out) if out else np.zeros((0, 3))


def touch(a, b):
    return np.concatenate([pierced(a, b), pierced(b, a)])


def first_above(tri, x, z, y):
    """Height of the first thing straight above a spot."""
    a, b, c = tri[:, 0], tri[:, 1]-tri[:, 0], tri[:, 2]-tri[:, 0]
    det = b[:, 0]*c[:, 2]-b[:, 2]*c[:, 0]
    ok = abs(det) > 1e-12
    det = np.where(ok, det, 1)
    dx, dz = x-a[:, 0], z-a[:, 2]
    u, v = (dx*c[:, 2]-dz*c[:, 0])/det, (b[:, 0]*dz-b[:, 2]*dx)/det
    h = (a[:, 1]+u*b[:, 1]+v*c[:, 1])[ok & (u >= 0) & (v >= 0) & (u+v <= 1)]
    return h[h > y].min()


class Outside(unittest.TestCase):
    def test_her_tanks_end_in_domes(self):
        """A ribbed dish with a hub looked like the back of a jet engine, and she has only rockets."""
        from tern.outside import pod_tail
        v = np.array(pod_tail(1.0).v)
        r = np.hypot(v[:, 0], v[:, 1])
        self.assertLess(v[r < .5][:, 2].min(), -.15)        # the middle stands out behind the rim
        self.assertLess(v[r > .9][:, 2].max(), .05)

    def test_nothing_stands_in_the_lift_engines(self):
        d = json.load(open(os.path.join(TERN, "tern.json")))
        hull = np.concatenate(list(moved(lift=1).values()))
        mouths = [e["pos"] for e in d["engines"] if e["name"].startswith("engine_lift_")]
        self.assertEqual(len(mouths), 4)
        for x, y, z in mouths:
            for k in (-.6, 0, .6):                      # three bells to each
                with self.subTest(x=x, z=z+k):
                    self.assertGreater(first_above(hull, x+.013, z+k+.017, y-1)-y, .33, "the throat is the first thing in the bell")

    def test_the_stair_unfolds_clear_of_itself_and_the_ground(self):
        for at in np.arange(.44, 1.01, .04):
            p = {n[10:]: t for n, t in moved(door_side=at).items() if n.startswith("door_side_")}
            upper, lower = ([t for n, t in p.items() if n.endswith(k) or n.endswith("stair_"+k)] for k in "12")
            self.assertEqual((len(upper), len(lower)), (3, 3))
            with self.subTest(at=round(at, 2)):
                low = min(t[..., 1].min() for t in upper+lower)
                self.assertGreater(low, GROUND-.01)
                hits = sum(len(touch(a, b)) for a in upper for b in lower)
                self.assertEqual(hits, 0)

    def test_the_nose_leg_swings_clear_of_its_doors(self):
        for at in (.35, .4, .45, .5, .6, .8, 1):
            p = moved(gear=at)
            with self.subTest(at=at):
                self.assertEqual([len(touch(p["gear_leg_nose"], p["gear_door_nose_"+k])) for k in "ab"], [0, 0])

    def test_the_docked_door_stands_clear_of_the_frame(self):
        p = moved(dock_side=1)
        self.assertEqual(len(touch(p["door_side"], p["hull"])), 0)


if __name__ == "__main__":
    unittest.main()
