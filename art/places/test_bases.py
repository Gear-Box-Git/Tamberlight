"""python -m unittest art.places.test_bases     The parts of players' bases, built in memory and set beside the committed files.
It lives here, with the tests of places, because bases borrow pieces from the places' kits and go stale when those change."""
import json
import os
import struct
import unittest

import numpy as np

from art.bases import build as bases
from .kit.mesh import Mesh

GLB = os.path.join(bases.OUT, "bases.glb")


def triangles():
    with open(GLB, "rb") as f:
        head = f.read(20)
        doc = json.loads(f.read(struct.unpack("<I", head[12:16])[0]))
    return {m["name"]: sum(doc["accessors"][p["indices"]]["count"] // 3 for p in m["primitives"]) for m in doc["meshes"]}


def crossings(mesh, a, b):
    """The materials that a straight line from a to b passes through."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    out = set()
    for mat, parts in mesh.parts.items():
        for part in parts:
            t = np.asarray(part[0])[np.asarray(part[4])]
            e, f = t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]
            h = np.cross(b - a, f)
            det = np.einsum("ij,ij->i", e, h)
            ok = np.abs(det) > 1e-12
            k = np.where(ok, 1 / np.where(ok, det, 1), 0)
            s = a - t[:, 0]
            u = np.einsum("ij,ij->i", s, h) * k
            q = np.cross(s, e)
            v, w = q @ (b - a) * k, np.einsum("ij,ij->i", f, q) * k
            if np.any(ok & (u > 0) & (v > 0) & (u + v < 1) & (w > 0) & (w < 1)):
                out.add(mat)
    return out


class Bases(unittest.TestCase):
    def test_committed_models_are_the_ones_the_scripts_make(self):
        """The greenhouse once showed crops as angular shards for weeks: the gardens' plants had been remade and the bases not."""
        made, kept = {n: sum(len(p[4]) for p in m.packed().values()) for n, m in bases.KIT.pieces.items()}, triangles()
        self.assertEqual(set(made), set(kept))
        # Exporting may drop a sliver of no area, so a few triangles may differ.
        stale = [n for n in made if abs(made[n] - kept[n]) > 0.02 * made[n] + 8]
        self.assertFalse(stale, "run: python -m art.bases.build")

    def test_close_and_far_parts_belong_to_a_piece(self):
        for name in bases.KIT.pieces:
            for end in ("_near", "_far"):
                if name.endswith(end):
                    self.assertIn(name[:-len(end)], bases.KIT.pieces)

    def test_windows_can_be_seen_through(self):
        """Doors and tents had painted windows with nothing behind them."""
        seen = crossings(bases.KIT.pieces["door_leaf"], (0.03, 1.62, -1), (0.03, 1.62, 1))
        self.assertTrue(seen and all("glass" in m for m in seen), seen)

    def test_crossings(self):
        m = Mesh().box("steel", (1, 1, 0.1), (0, 0, 0))
        self.assertEqual(crossings(m, (0.1, 0.2, -1), (0.1, 0.2, 1)), {"steel"})
        self.assertEqual(crossings(m, (0.9, 0.2, -1), (0.9, 0.2, 1)), set())


if __name__ == "__main__":
    unittest.main()
