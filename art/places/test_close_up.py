"""python -m unittest art.places.test_close_up     Faults seen from a hand's breadth, in the pieces many stations share."""
import glob
import json
import math
import re
import unittest
from collections import defaultdict
from unittest import mock

import numpy as np
from scipy.ndimage import label
from scipy.spatial.transform import Rotation

from . import faults
from .kit.mesh import Mesh, ry
from .kit.place import OUT
from .kits import burrow, hangar, ostrell, patchwork, props_patchwork, props_stackhouse, reefwright, stackhouse, station
from .ostrell import common
from .stackhouse import ground


def between(mesh, x, y, z0=-0.3, z1=0.3):
    """What a straight look through `mesh` at (x, y) meets."""
    found = set()
    for mat, parts in mesh.parts.items():
        for pos, _, _, _, idx in parts:
            t = pos[idx]
            e = np.roll(t, -1, 1) - t
            side = e[..., 0] * (y - t[..., 1]) - e[..., 1] * (x - t[..., 0])
            near = (t[..., 2].min(1) < z1) & (t[..., 2].max(1) > z0)
            if (((side > 0).all(1) | (side < 0).all(1)) & near).any():
                found.add(mat)
    return found


def sharing(mesh, least=0.02, eps=0.0006, n=12):
    """Pairs of materials that lie in one plane over more than `least` square metres: they flicker."""
    planes, out = defaultdict(list), defaultdict(float)
    for mat, parts in mesh.parts.items():
        for pos, _, _, _, idx in parts:
            for t in pos[idx]:
                c = np.cross(t[1] - t[0], t[2] - t[0])
                size = np.linalg.norm(c)
                if size > 2e-3:
                    planes[tuple(np.round(c / size, 2) + 0.0)].append((float(c @ t[0] / size), mat, t))
    for way, found in planes.items():
        found.sort(key=lambda f: f[0])
        keep = [k for k in range(3) if k != np.argmax(np.abs(way))]
        for i, (d, mat, t) in enumerate(found):
            for d2, other, u in found[i + 1:]:
                if d2 - d > eps:
                    break
                if other == mat:
                    continue
                a, b = t[:, keep], u[:, keep]
                lo, hi = np.maximum(a.min(0), b.min(0)), np.minimum(a.max(0), b.max(0))
                if (hi - lo <= 0).any():
                    continue
                at = lo + (np.stack(np.meshgrid(*[(np.arange(n) + 0.5) / n] * 2), -1).reshape(-1, 2)) * (hi - lo)
                both = np.ones(len(at), bool)
                for s in (a, b):
                    e = np.roll(s, -1, 0) - s
                    side = np.stack([e[k, 0] * (at[:, 1] - s[k, 1]) - e[k, 1] * (at[:, 0] - s[k, 0]) for k in range(3)])
                    both &= (side > 0).all(0) | (side < 0).all(0)
                out[tuple(sorted((mat, other)))] += both.mean() * np.prod(hi - lo)
    return {k: round(v, 3) for k, v in out.items() if v > least}


class CloseUp(unittest.TestCase):
    def test_door_windows_can_be_seen_through(self):
        """They were dark plates on a solid leaf. Glass is all that may stand in the opening."""
        lock, room = Mesh(), Mesh()
        stackhouse.lock_leaf(lock)
        stackhouse.room_leaf(room, "#C98B3A")
        for name, leaf, x, y in (("burrow", burrow.door_leaf(), 0, 1.88), ("station", station.KIT.pieces["st_door_leaf"], 0, 1.8),
                                 ("ostrell", ostrell.KIT.pieces["ob_door_leaf"], 0.03, 1.73), ("stackhouse lock", lock, 0, 1.76),
                                 ("stackhouse room", room, 0, 1.7)):
            self.assertEqual(between(leaf, x + 0.011, y + 0.007), {"glass"}, name)
            self.assertNotEqual(between(leaf, x + 0.011, 0.91), set(), name)

    def test_a_containers_doors_meet(self):
        """Between the two leaves one could see right through the box and out at the other side."""
        for kind in ("plain", "slim", "rooms", "mixed"):
            m = Mesh()
            stackhouse.box12(m, kind)
            turned = Mesh().merge(m, rot=ry(90))   # its length along Z
            for x in np.arange(-1.5, 1.51, 0.02):
                self.assertTrue(between(turned, x + 0.003, 1.63, -6.2, -5.4), (kind, x))
                self.assertTrue(between(turned, x + 0.003, 1.63, 5.4, 6.2), (kind, x))

    def test_bolts_are_bolts_in_every_kit(self):
        for kind in (Mesh, props_patchwork.Lean, props_stackhouse.Mesh):
            m = kind()
            m.cyl("steel", 0.02, 0.007, seg=6)
            pos = np.vstack([q[0] for q in m.parts["steel"]])
            self.assertGreater(pos[:, 1].max(), 0.012, f"{kind}: a flat hexagon")
            self.assertGreater(np.hypot(pos[:, 0], pos[:, 2]).max(), 0.027, f"{kind}: no washer")
            top = pos[pos[:, 1] > pos[:, 1].max() - 1e-4]
            self.assertLess(np.hypot(top[:, 0], top[:, 2]).max(), 0.018, f"{kind}: no sloped edge")

    def test_rivets_stay_clear_of_what_hangs_on_a_hangar_panel(self):
        for n, (x0, x1, y0, y1) in {"vent": (-0.78, 0.78, 0.14, 1.06), "service": (-1.0, -0.2, -0.65, 1.5)}.items():
            pos = np.vstack([q[0] for parts in hangar.KIT.pieces[f"hg_panel_{n}_rivets"].parts.values() for q in parts])
            self.assertFalse(((pos[:, 0] > x0) & (pos[:, 0] < x1) & (pos[:, 1] > y0) & (pos[:, 1] < y1)).any(), n)

    def test_shared_pieces_do_not_flicker(self):
        m = Mesh().box("steel", (1, 1, 1)).box("rust", (0.5, 1, 0.5))
        self.assertAlmostEqual(sharing(m)["rust", "steel"], 0.5, delta=0.1)   # top and bottom
        for name, piece in (("bulkhead", burrow.KIT.pieces["bw_bulkhead"]), ("stairs", station.KIT.pieces["st_stair_4"]),
                            ("mess table", ostrell.KIT.pieces["ob_p_table"]), ("scanner", ostrell.KIT.pieces["ob_p_scan_gate"])):
            self.assertEqual(sharing(piece), {}, name)

    def test_steel_corners_stand_proud_of_a_crates_lid(self):
        for color in ("green", "orange", "white", "teal"):
            tops = defaultdict(float)
            for p, n, _, c, i in station.KIT.pieces[f"pr_crate_{color}"].parts["plastic"]:
                up = n[i].mean(1)[:, 1] > 0.99
                t = p[i][up]
                area = np.linalg.norm(np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]), axis=1) / 2
                for y, k, a in zip(t[..., 1].mean(1), c[i][up].mean(1), area):
                    tops[(round(float(y), 3), tuple(np.round(k, 1).tolist()))] += a
            high = [(y, k) for (y, k), a in tops.items() if a > 0.01 and y > 1.2]
            self.assertEqual([1 for y, k in high for z, q in high if k < q and abs(y - z) < 0.0015], [], color)

    def test_patchwork_door_leaves_do_not_flicker(self):
        for donor in patchwork.DOORS:
            self.assertEqual(sharing(patchwork.door_leaf(donor), 0.018), {}, donor)  # smaller ones are backs of plates, hidden

    def test_no_post_stands_before_a_door_on_the_ledges(self):
        from .sites.burrow_ledges import build
        p = build()
        s = faults.scene(p)
        doors = [q for q in p.points if q["kind"] == "door" and q["name"].split("_")[1].isdigit()]
        self.assertGreater(len(doors), 5)
        for q in doors:
            at = np.array(q["at"], float)
            o = [[at[0] + x, at[1] + 1.1, at[2] + 0.6] for x in (-0.4, 0, 0.4)]
            far, _ = s.shoot(o, [[0, 0, 1]] * 3, 3.0, lambda k, r: np.ones(len(k), bool))
            self.assertGreater(far.min(), 2.3, q["name"])

    def test_every_seat_has_something_to_sit_on(self):
        """The relay desk at The Tall Story could be sat at, and had no stool."""
        from .sites.patchwork_tall_story import build
        p = build()
        seats = [np.array(q["at"], float) for q in p.points if q["kind"] == "seat"]
        s = faults.scene(p)
        self.assertTrue(seats)
        for at in seats:
            far, _ = s.shoot([at + [0, 1.0, 0]], [[0, -1, 0]], 1.5, lambda k, r: np.ones(len(k), bool))
            self.assertTrue(0.35 < 1.0 - far[0] < 0.75, at)

    def test_hand_rails_under_a_ceiling_end_in_it(self):
        from .kits.ostrell import H
        piece = ostrell.KIT.pieces["ob_ceiling_run"]
        rails = [q[0] for parts in piece.parts.values() for q in parts if np.ptp(q[0][:, 2]) > 3.5 and q[0][:, 1].min() < H - 0.4]
        self.assertEqual(len(rails), 2)
        for r in rails:
            for end in (r[:, 2].min(), r[:, 2].max()):
                self.assertGreater(r[np.abs(r[:, 2] - end) < 0.03, 1].max(), H - 0.001)

    def test_the_struts_at_needle_reach_what_they_hold(self):
        """Two of them stopped in the air, three metres short of the tower."""
        from .sites.stack_needle import build
        ends, beam = [], Mesh.beam

        def note(m, mat, a, b, *more, **kw):
            if mat == "white" and more and more[0] >= 0.18 and len(more) == 1:
                ends.append((np.array(a, float), np.array(b, float)))
            return beam(m, mat, a, b, *more, **kw)

        with mock.patch.object(Mesh, "beam", note):
            s = faults.scene(build())
        self.assertGreater(len(ends), 20)
        for a, b in ends:
            d = (b - a) / np.linalg.norm(b - a)
            if abs(d[1]) < 0.2:
                continue  # a joist, which may end at the edge of its deck
            side = np.cross(d, [0, 0, 1])
            at = b + d * 0.08
            ways = np.array([d, side, -side, np.cross(d, side), -np.cross(d, side)])
            far, _ = s.shoot([at] * 5, ways, 0.5, lambda k, r: np.ones(len(k), bool))
            self.assertLess(far.min(), 0.5, f"strut ends in the air at {b.round(2)}")


class Screens(unittest.TestCase):
    def test_a_job_board_stands_only_where_there_are_jobs(self):
        seen = 0
        for path in glob.glob(f"{OUT}/*.json"):
            with open(path) as f:
                doc = json.load(f)
            if "instances" not in doc:
                continue
            uses = [p for p in doc["points"] if p["kind"] == "terminal"]
            for at in [x[9:12] for i in doc["instances"] if i["piece"] == "pr_terminal" for x in i["xf"]] if uses else []:
                seen += 1
                use = min(uses, key=lambda p: math.dist(p["at"], at))
                self.assertIn("jobs", use["name"], f"{doc['name']}: a JOB BOARD screen stands at {use['label']!r}")
        self.assertGreater(seen, 3)


class Boards(unittest.TestCase):
    def test_a_painted_board_is_wider_than_its_words(self):
        for text in ("THE FACE", "KITCHEN", "GUESTS", "FAMILY ROOMS", "MIND YOUR HEAD", "PUMP ROOM. OUT OF USE"):
            for size in (0.1, 0.17):
                m = burrow.sign(text, size=size)
                reach = lambda mat: max(np.abs(p[0][:, 0]).max() for p in m.parts[mat])
                self.assertGreater(reach("timber_pale"), reach("black") + 0.05, text)


class Dockets(unittest.TestCase):
    def test_every_cargo_crate_standing_about_says_what_is_in_it(self):
        for color in ("green", "orange", "white", "teal"):
            self.assertIn("print_goods", station.KIT.pieces[f"pr_crate_{color}"].parts, color)


class VaultSteps(unittest.TestCase):
    def test_the_rails_run_from_the_foot_to_the_head_of_the_steps(self):
        """The Seed Vault's climb had no rail for its lowest steps. Look across the steps at hand height, from every half metre of them."""
        from .sites.lantern_seed_vault import build
        s = faults.scene(build())
        for t in np.linspace(0.06, 0.96, 24):
            at = np.array([19.4 - 12.65 * t, 0.16 + 7.24 * t, 14.0])
            for way in (-1, 1):
                # a fan of rays, so that one may miss the rail's own thickness
                far, _ = s.shoot([at + [0, 0.84 + 0.02 * k, 0] for k in range(14)], [[0, 0, way]] * 14, 1.0, lambda k, r: np.ones(len(k), bool))
                self.assertLess(far.min(), 0.95, f"no rail beside the steps at {at.round(1)}")


class Lumps(unittest.TestCase):
    def test_broken_lumps_are_closed_and_face_outwards(self):
        for seed in range(12):
            m = Mesh()
            common.chunk(m, "grey", (0.4, 0.3, 0.4), (0, 0, 0), ry(30 * seed), seed)  # too small for steel
            (parts,) = m.parts.values()
            t = np.concatenate([p[i] for p, _, _, _, i in parts])
            edges = defaultdict(int)
            for a, b, c in np.round(t, 5).tolist():
                for e in ((a, b), (b, c), (c, a)):
                    edges[tuple(map(tuple, e))] += 1
            self.assertTrue(all(edges[(b, a)] == 1 for a, b in list(edges)), f"lump {seed} has a hole")
            self.assertGreater(np.einsum("ij,ij->", t[:, 0], np.cross(t[:, 1], t[:, 2])), 0)


class Edges(unittest.TestCase):
    """Things that showed through, past or short of what they belong to."""

    def test_quilts_keep_out_of_the_sides_of_a_bunk(self):
        drape = []
        real = burrow.b.quilt

        def quilt(m, *a, **k):
            q = Mesh()
            real(q, *a, **k)
            drape.append(np.concatenate([p[i] for p, _, _, _, i in q.parts["cloth"]]))
        with mock.patch.object(burrow.b, "quilt", quilt):
            burrow.bunk(Mesh(), burrow.QUILTS[0], 0)
        self.assertEqual(len(drape), 2)
        g = np.linspace(0, 1, 9)
        w = np.array([(a, b, 1 - a - b) for a in g for b in g if a + b <= 1])
        for t, y in zip(drape, (0.36, 1.4)):
            q = np.einsum("kc,tcx->tkx", w, t).reshape(-1, 3)
            board = (abs(q[:, 2] - 0.96) < 0.016) & (abs(q[:, 1] - y) < 0.085)
            self.assertEqual(int(board.sum()), 0, f"the quilt at {y} m goes through the board")

    def test_a_rail_on_a_leaning_wall_ends_short_of_the_corner(self):
        ends = []
        with mock.patch.object(ostrell, "grab_rail", lambda m, a, b: ends.extend((a, b))):
            ostrell.ob_wall_rail(Mesh())
        self.assertLess(max(map(abs, ends)), 2 - ostrell._lean(2.05 + 0.042)[2])

    def test_a_scallop_door_hides_its_copper_edge_behind_the_wall(self):
        for w, h, n in ((2.2, 2.6, 4), (1.2, 2.2, 3), (3.6, 3.6, 2)):
            m = reefwright.leaf(Mesh(), w, h, n)
            copper = np.concatenate([p[i].mean(1) for p, _, _, _, i in m.parts["steel_satin"]])
            edge = copper[(copper[:, 1] > 0.3) & (copper[:, 1] < 0.5 * h) & (abs(copper[:, 0]) > 0.3)]
            hole = reefwright._mouth(w, h, seed=n)
            reach = np.interp(edge[:, 1], *(lambda q: (q[:, 1], abs(q[:, 0])))(hole[np.argsort(hole[:, 1])]))
            self.assertGreater((abs(edge[:, 0]) - reach).min(), 0.14)

    def test_outer_walls_have_a_back_beside_a_window(self):
        for at, sides in ((0, 2), (None, 0)):  # a window, and a doorway that nobody sees past
            m, back = Mesh(), []
            with mock.patch.object(Mesh, "sheet", lambda self, mat, fn, *a, **k: back.append(fn)), mock.patch.object(common, "armour"), mock.patch.object(common, "bxrim"):
                common.shell(m, None, -6, 6, -10, 2, holes=[("n", 0, 4.0, 1.3, 3.1) if at is not None else ("n", 0, *common.DOOR_HOLE)], sides="n")
            self.assertEqual(len(back), sides)
            for fn in back:
                n = np.cross(np.subtract(fn(1, 0), fn(0, 0)), np.subtract(fn(0, 1), fn(0, 0)))
                self.assertGreater(n[2], 0)  # the room is on the +Z side of its north wall

    def test_an_airlock_door_stops_short_of_the_side_wall(self):
        p = mock.Mock()
        with mock.patch.object(ground, "room"), mock.patch.object(ground, "fit_out"):
            ground.lock(p, "lock", 0, 0, 0)
        for c in p.moving.call_args_list:
            at, run = c.args[3], c.args[4]
            self.assertLess(abs(at[0] + run[0]) + 0.93, 1.8)


class Gaps(unittest.TestCase):
    def test_nobody_can_drop_in_behind_a_bunk(self):
        """A bunk set across the corner of a round room leaves a gap that is open at the top and closed all round."""
        seen = 0
        for path in glob.glob(f"{OUT}/lantern_*.ron"):
            with open(path) as f:
                text = f.read()
            rows = re.findall(r"\(at: \(([^)]+)\), half: \(([^)]+)\), rot: \(([^)]+)\), point: None", text)
            if not rows:
                continue
            at, half, rot = (np.array([[float(v) for v in r[k].split(",")] for r in rows]) for k in range(3))
            q = Rotation.from_quat(rot).as_matrix()
            for i in np.flatnonzero((abs(half - [1.1, 1.2, 0.49]) < 0.002).all(1)):
                seen += 1
                u, v = np.meshgrid(np.arange(-2.4, 2.41, 0.1), np.arange(-0.6, 3.01, 0.1), indexing="ij")
                near = np.full(u.shape, 9.0)
                for y in (-0.3, 0.3, 0.8):  # how far a body standing there is from anything solid
                    p = at[i] + np.stack([u, np.full(u.shape, y), -v], -1) @ q[i].T
                    away = np.maximum(abs(np.einsum("xzbi,bij->xzbj", p[:, :, None] - at, q)) - half, 0)
                    near = np.minimum(near, np.linalg.norm(away, axis=-1).min(-1))
                spots, n = label(near > 0.27)
                edge = set(spots[0]) | set(spots[-1]) | set(spots[:, 0]) | set(spots[:, -1])
                shut = [k for k in range(1, n + 1) if k not in edge]
                self.assertEqual(shut, [], f"{path}: a gap behind the bunk at {at[i]}")
        self.assertGreater(seen, 8)


if __name__ == "__main__":
    unittest.main()
