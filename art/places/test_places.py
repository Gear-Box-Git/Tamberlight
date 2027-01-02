"""python -m unittest art.places.test_places     Needs only the committed files, not a rebuild."""
import functools
import importlib
import json
import math
import os
import unittest
from unittest import mock

import numpy as np

from . import faults
from .check import CELL, rot, tern, walk, no_room, way_out
from .kit.mesh import Mesh
from .kit.place import OUT, Kit, Place
from .vantry import bays

PLACES = ["corrin_hangar", "bay_small", "bay_large", "corrin_hall", "vantry", "vantry_hall", "pit_small", "pit_medium"] + ["reefwright_" + n for n in (
    "shell", "spire", "terraces", "fan", "limpet", "cowrie", "urchin", "husk")]

LOOKED_OVER = ["corrin_hangar", "bay_small", "bay_large", "corrin_hall", "reefwright_husk", "burrow_cellars", "burrow_ledges", "burrow_through", "pit_small", "pit_medium"] + ["ostrell_" + n for n in (
    "canyon_fort", "cold_battery", "dust_clinic", "high_watch", "ice_shelter", "motor_pool", "picket")]  # places gone over up close; add yours when faults.py finds nothing in it


def read(file):
    with open(f"{OUT}/{file}") as f:
        return f.read()


def load(name):
    return json.loads(read(name + ".json"))


def nodes(file):
    from .kit.borrow import Model
    return {name for name, node, _ in Model(f"assets/places/{file}.glb").nodes() if "mesh" in node}


def corners(model, name):
    """Every triangle of one part of a model."""
    return np.vstack([s["pos"][s["idx"]] for s in model.surfaces((name,))])


walked = functools.lru_cache(None)(lambda name: walk(name, verbose=False))


class Places(unittest.TestCase):
    def test_everything_can_be_reached_on_foot(self):
        for n in PLACES:
            with self.subTest(n):
                self.assertEqual(walked(n)[0], [])

    def test_vantry_has_no_unguarded_drops(self):
        self.assertEqual(walked("vantry")[1], [])

    def test_a_crate_can_be_carried_between_the_tern_and_where_it_goes(self):
        """Hold floor to loading square in the hangar, and hold to the clinic drop from every pad."""
        def on_ship(at, yaw, x, z):
            c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
            return [at[0] + x * c + z * s, at[1] + 1.9, at[2] - x * s + z * c]
        for n, ships in (("corrin_hangar", ["ship_tern"]), ("vantry", ["pad_1", "pad_2", "pad_3", "pad_4"])):
            spots = {s["name"]: s for s in load(n)["spawns"]}
            boxes, goals, doors = [], [], []
            for k in ships:
                at, yaw = spots[k]["at"], spots[k]["yaw"]
                boxes += tern(at, yaw)
                goals += [(k + " hold", on_ship(at, yaw, 0.0, -8.5), 0.5)]
                doors.append((k + " side door", on_ship(at, yaw, 1.0, -15.2), 0.75))
            goals.append(("crate", spots["crate_1"]["at"], 1.5) if n == "corrin_hangar" else
                         ("clinic drop", [next(p for p in load(n)["points"] if p["name"] == "term_clinic")["at"][i] for i in range(3)], 2.0))
            with self.subTest(n):
                for body, want in ((2, goals), (1, doors)):  # a crate is wider than a person
                    bad = walk(n, verbose=False, extra=boxes, goals=want, body=body)[0]
                    self.assertEqual([b for b in bad if any(b.startswith(g[0]) for g in want)], [])

    def careful(self, n):
        """No holes in floors or walls, nothing loose, floating, passing through something else or hollow. See faults.py."""
        for kind, lines in faults.look(n).items():
            with self.subTest(n, kind=kind):
                self.assertEqual(lines, [])

    def test_what_opens_has_room_for_a_person(self):
        """Every door, drawer and screen can be walked up to, with room to open it. See OPENS in check.py."""
        for n in LOOKED_OVER:
            stood = set()
            walk(n, verbose=False, stood=stood)
            with self.subTest(n):
                self.assertEqual(no_room(importlib.import_module(f"art.places.sites.{n}").build(), stood), [])

    def test_nobody_climbs_out_of_the_hangar(self):
        self.assertIsNone(way_out("corrin_hangar", (0, 2, 0), (-27, -3, -38), (34, 21, 37)))

    def test_every_work_stand_can_be_climbed(self):
        stood = set()
        walk("corrin_hangar", verbose=False, stood=stood)
        stands = [at for (_, piece, _), items in importlib.import_module("art.places.sites.corrin_hangar").build().inst.items()
                  if piece == "hg_stand" for _, at, _ in items]
        self.assertGreater(len(stands), 1)
        for at in stands:
            with self.subTest(at=list(at)):
                self.assertTrue(any(abs(y - 3) < 0.1 and abs(x * CELL - at[0]) < 1 and abs(z * CELL - at[2]) < 1 for (x, z), y in stood))

    def test_no_rail_crosses_a_power_cabinet(self):
        """The one at the head of the gallery's stair had the handrail's end across its door."""
        from .sites import corrin_hangar as h
        doors = [at[2] + np.array([-1.0, -0.2]) for (_, piece, _), items in h.build().inst.items() if piece == "hg_panel_service" for _, at, _ in items]
        self.assertGreater(len(doors), 0)
        for a, b in doors:
            self.assertTrue(h.GALLERY[2] + 0.2 < a and b < h.GALLERY[3] - 0.2, (a, b))

    def test_hanging_signs_keep_their_words_apart(self):
        """Corrin's hall had one that read "CustomsLifts"."""
        from .kits import concourse
        row, text = [], Mesh.text

        def note(m, mat, s, size, at=(0, 0, 0), *a, **k):
            before = {n: len(q) for n, q in m.parts.items()}
            text(m, mat, s, size, at, *a, **k)
            x = np.concatenate([one[0][:, 0] for n, q in m.parts.items() for one in q[before.get(n, 0):]])
            row.append((x.min(), x.max()))
        m = Mesh()
        with mock.patch.object(Mesh, "text", note):
            concourse.hanging(m, 1.0, 0.62, ([("words", "Customs"), None, ("words", "Lifts"), ("badge", "L"), ("words", "The Long Table")], []), 1.0)
        for (_, end), (start, _) in zip(row, row[1:]):
            self.assertGreater(start - end, 0.1)
        half = max(np.abs(one[0][:, 0]).max() for one in m.parts["black"])
        self.assertLess(max(abs(row[0][0]), row[-1][1]), half - 0.1)

    def test_no_post_stands_before_a_sign_in_the_mine(self):
        """Five of them hung behind the timber of a gate, the lift's posts or a mast."""
        from .sites import hale_prison as h
        p = h.build()
        self.assertGreater(len(p.signs), 20)
        self.assertEqual(faults.unread(p, faults.scene(p), (0.0, h.LOW)), [])
        p.own_mesh("post", Mesh().box("yellow", (0.6, 5, 0.1), np.array([4.0, 2.5, -8.0])))
        self.assertTrue([x for x in faults.unread(p, faults.scene(p), (0.0, h.LOW)) if "(4.00, 3.10, -9.00)" in x])

    def test_a_big_clock_is_round(self):
        """The mine's weigh scale had a face with 18 sides, a metre across and at eye height."""
        from .kits import harrow
        m = Mesh()
        harrow.gauge(m, (0, 0, 0), 0.46)
        rim = np.concatenate([q[0] for q in m.parts["paint_white"]])[:, :2]
        ways = np.unique(np.round(np.arctan2(rim[:, 1], rim[:, 0]), 2)[np.hypot(*rim.T) > 0.3])
        self.assertGreater(len(ways), 40)

    def test_the_fault_finder_finds_faults(self):
        """A floating shelf, a prop off the wall, one through another and a loose part must all be reported."""
        kit = Kit("t")
        kit.piece("pr_locker")(lambda m: m.box("steel", (1, 2, 0.5), (0, 1, 0), solid=True))
        kit.piece("pr_loose")(lambda m: m.box("steel", (1, 1, 1), (0, 0.5, 0)).box("steel", (0.1, 0.1, 0.1), (0, 1.08, 0)))
        p = Place("corrin_hangar", [kit])
        p.own_mesh("room", Mesh().box("concrete", (20, 0.2, 20), (0, -0.1, 0)).box("concrete", (20, 3, 0.2), (0, 1.5, -5.1)))
        p.put("pr_locker", (0, 0, -4.74)).put("pr_locker", (3, 0, -4.5)).put("pr_locker", (6, 0.1, -4.74)).put("pr_loose", (3, 0, -4.2))
        off = faults.floating(p)
        self.assertEqual(len(off), 2, off)
        self.assertEqual(len(faults.through(p)), 1)
        self.assertEqual(len(faults.loose(kit.pieces["pr_loose"])), 1)
        self.assertEqual(faults.loose(kit.pieces["pr_locker"]), [])
        self.assertEqual(len(faults.hollow(p)), 1)

    def test_small_craft_fly_through_nothing(self):
        p, s = importlib.import_module("art.places.sites.vantry").build(), faults.Shapes()
        for name, mesh in p.own.items():
            if not name.startswith(("craft_", "tram_car_")):
                s.add(mesh)
        for (_, piece, _), items in p.inst.items():
            for m, at, _ in items:
                s.add(p._find(piece)[1], m, at)
        s.done()
        with open(os.path.join(OUT, "vantry_traffic.json")) as f:
            paths = [np.array(q) for q in json.load(f)["paths"]]
        for k, path in enumerate(paths):
            step = np.diff(path, axis=0)
            far = np.linalg.norm(step, axis=1)
            side = np.cross(step / far[:, None], (0, 1, 0))
            for a, b in ((0, 1.5), (6, 1.5), (-6, 1.5), (0, 6), (0, -2)):  # its middle, wing tips, top and skids
                _, hit = s.shoot(path[:-1] + side * a + (0, b, 0), step / far[:, None], far, lambda i, r: np.ones(len(i), bool))
                self.assertFalse((hit >= 0).any(), f"lane {k} meets something near {path[:-1][hit >= 0][:3]}")

    def test_solid_boxes_have_a_size(self):
        for file in sorted(os.listdir(OUT)):
            if file.endswith(".json"):
                for c in json.loads(read(file)).get("colliders", []):
                    self.assertGreater(min(c["half"]), 0, f"{file}: {c}")

    def test_moving_things_are_solid(self):
        for n in PLACES:
            d = load(n)
            solid = {c["point"] for c in d["colliders"]}
            for p in d["points"]:
                if p["moves"]:
                    if not p["name"].startswith("ride_"):  # lamps that slide past behind the glass of a lift
                        self.assertIn(p["name"], solid)
                    self.assertGreater(p["seconds"], 0)

    def bays(self):
        """Every bay of Corrin: (name, number, turn, where its floor's middle stands, half width of what may leave, its height, where the lane starts)."""
        from .kit.mesh import ry
        from .sites import bay_large, bay_small
        sizes = {"hangar": ("corrin_hangar", 20.0, 12.0, 36.7), "small": ("bay_small", 8.5, 6.0, -bay_small.B.front + 1), "large": ("bay_large", 29.0, 43.0, -bay_large.B.front + 1)}
        out = []
        for s in load("corrin_hub")["spawns"]:
            kind, _, n = s["name"].partition("_origin_")
            if n:
                out.append((int(n), ry(s["yaw"]), np.array(s["at"]), *sizes[kind]))
        return sorted(out, key=lambda b: b[0])

    def test_bays_are_numbered_without_gaps_and_do_not_overlap(self):
        """Every solid box of every bay, where it stands, is clear of all the other bays."""
        from .check import rot
        bays = self.bays()
        self.assertEqual([b[0] for b in bays], list(range(1, 27)))
        rects = []
        for n, r, home, name, *_ in bays:
            solid = load(name)["colliders"]
            at = np.array([b["at"] for b in solid])
            half = np.array([rot(b["rot"]).__abs__() @ b["half"] for b in solid])
            lo, hi = (at - half).min(0), (at + half).max(0)
            rects.append((r, home + r @ ((lo + hi) / 2), (hi - lo) / 2))
        for i, (ra, a, ha) in enumerate(rects):
            for j, (rb, b, hb) in enumerate(rects[:i]):
                apart = any(abs((b - a) @ ax) > np.abs(ra.T @ ax) @ ha + np.abs(rb.T @ ax) @ hb for ax in (*ra.T, *rb.T))
                self.assertTrue(apart, f"bays {bays[i][0]} and {bays[j][0]} touch")

    def test_every_way_out_is_clear_for_400_metres(self):
        """A ship of the largest size a bay takes flies straight out with 15 m to spare from the station, the wheel at any turn, and every other bay and its way out."""
        from .kit.borrow import Model
        bays = self.bays()
        pieces = {n: corners(Model(f"assets/places/{f}.glb"), n) for f in ("corrin_hub", "corrin_hub_parts") for n in nodes(f)}
        hub = load("corrin_hub")
        shapes = [(n, c) for n, c in pieces.items() if n in nodes("corrin_hub")]
        for i in hub["instances"]:
            shapes += [(i["piece"], pieces[i["piece"]] @ np.reshape(x[:9], (3, 3)) + np.array(x[9:])) for x in i["xf"] if i["piece"] in pieces]
        outside = {f: np.concatenate([corners(Model(f"assets/places/{f}.glb"), n) for n in nodes(f) if n == "hull"]) for f in ("corrin_hangar", "bay_small", "bay_large")}
        rim = np.concatenate([corners(Model("assets/places/corrin_rim.glb"), n) for n in nodes("corrin_rim")] + [np.array([s["at"]] * 3)[None] for s in load("corrin_rim")["colliders"]])
        wheel = rim[..., 1].min(), rim[..., 1].max()  # all of its spokes and tube, whichever way it is turned
        lanes = []
        for n, r, home, name, wide, high, front in bays:
            lo, hi = np.array([-wide - 15, -15, -front - 400]), np.array([wide + 15, high + 15, -front])
            for what, c in shapes + [(f"bay {b[0]}", outside[b[3]] @ b[1].T + b[2]) for b in bays if b[0] != n]:
                t = (c - home) @ r
                if (t.reshape(-1, 3).max(0) > lo).all() and (t.reshape(-1, 3).min(0) < hi).all():
                    self.assertFalse(faults.crosses(t, lo, hi).any(), f"{what} is in the way out of bay {n}")
            self.assertTrue(home[1] + hi[1] < wheel[0] or home[1] + lo[1] > wheel[1], f"the wheel is in the way out of bay {n}")
            lanes.append((r, home + r @ np.array([0, high / 2, -front - 200]), np.array([wide, high / 2, 200])))
        for i, (ra, a, ha) in enumerate(lanes):
            for j, (rb, b, hb) in enumerate(lanes[:i]):
                apart = any(abs((b - a) @ ax) > np.abs(ra.T @ ax) @ ha + np.abs(rb.T @ ax) @ hb for ax in (*ra.T, *rb.T))
                self.assertTrue(apart, f"the ways out of bays {bays[i][0]} and {bays[j][0]} cross")

    def test_no_outside_plating_comes_into_a_room(self):
        """The station's hull is drawn round the rooms. A frame of it once lay across the flat's floor by the door."""
        from .kit.borrow import Model
        from .sites import corrin_hangar as h
        rooms = {"the flat": ((h.FX0 + 0.15, 0.06, h.FZ0 + 0.1), (h.FX1 - 0.1, h.FH - 0.1, h.FZ1 - 0.1)),
                 "the hangar": ((-h.X + 0.6, 0.06, -32.5), (h.X - 0.6, 16.0, h.Z - 0.2)),
                 "the lift to the Ring": ((-1.1, 0.06, h.Z + 0.4), (1.1, 2.4, h.Z + 2.6))}
        pieces = {n: corners(Model(f"assets/places/{f}.glb"), n) for f in ("corrin_hangar", "corrin_hub", "corrin_hub_parts") for n in nodes(f)}
        shapes = [("hangar " + n, c) for n, c in pieces.items() if n.startswith("hull")]
        home = np.array([0.0, 60.0, -63.0])
        for i in load("corrin_hub")["instances"]:
            shapes += [(i["piece"], pieces[i["piece"]] @ np.reshape(x[:9], (3, 3)) + np.array(x[9:]) - home) for x in i["xf"] if i["piece"] in pieces]
        shapes += [(n, c - home) for n, c in pieces.items() if n in nodes("corrin_hub")]
        for room, (lo, hi) in rooms.items():
            for name, t in shapes:
                self.assertFalse(faults.crosses(t, np.array(lo), np.array(hi)).any(), f"{name} comes into {room}")

    def test_residents_walk_on_floors_and_through_nothing(self):
        """Feet on something solid, and a 0.44 m wide person clear of every solid box, all along each round."""
        for n in PLACES:
            d = load(n)
            if "residents" not in d:
                continue
            box = [c for c in d["colliders"]]
            at, half = (np.array([c[k] for c in box]) for k in ("at", "half"))
            x, y, z, w = np.array([c["rot"] for c in box]).T
            turn = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y)],
                             [2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x)],
                             [2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)]]).transpose(2, 0, 1)

            def inside(p, grow):
                return (np.abs(np.einsum("nji,nj->ni", turn, p - at)) < half + grow).all(1)
            for r in d["residents"]:
                stops = np.array(r["stops"], float)
                path = [stops[0, :3]]
                for a, b in zip(stops[:-1, :3], stops[1:, :3]):
                    path += list(a + (b - a) * np.linspace(0, 1, 2 + int(np.linalg.norm(b - a) / 0.2))[1:, None])
                for p in path:
                    self.assertTrue(inside(p - (0, 0.05, 0), 0).any(), f"{n}: no floor under {p}")
                    self.assertFalse(inside(p + (0, 0.08, 0), 0).any(), f"{n}: feet sunk in the floor at {p}")
                    for h in (0.5, 1.0, 1.6):
                        hit = np.flatnonzero(inside(p + (0, h, 0), np.array([0.22, 0, 0.22])))
                        self.assertEqual([box[i]["at"] for i in hit], [], f"{n}: something solid at {p}")

    def test_only_what_hides_people_is_opaque(self):
        from .kit import opaque
        from .kit.mesh import Mesh
        from .kit.place import Place
        m = Mesh()
        m.box("concrete", (2.5, 3, 0.3), (-1.75, 0, 0))
        m.box("concrete", (2.5, 3, 0.3), (1.75, 0, 0))
        m.box("glass", (1, 1.5, 0.1), (0, 0.75, 0))
        m.box("grating", (1, 1.5, 0.1), (0, -0.75, 0))
        m.collide((6, 3, 0.3), (0, 0, 0))
        found = opaque.find(Place("t").own_mesh("wall", m))
        self.assertEqual(sorted(int(np.sign(at[0])) for at, *_ in found), [-1, 1])
        for at, half, r, _ in found:
            self.assertGreater(abs(at[0]) - (np.abs(r) @ half)[0], 0.49, "the window counts as wall")

    def test_people_in_the_open_can_see_each_other(self):
        import re
        for name in ("vantry", "corrin_hangar"):
            num = r"\(([^)]*)\)"
            part = read(name + ".ron").split("opaque: [")[1]
            sheets = [[np.array([float(x) for x in g.split(",")]) for g in m] for m in
                      re.findall(f"at: {num}, half: {num}, rot: {num}", part)]
            self.assertGreater(len(sheets), 30)
            for who in json.loads(read(name + ".json"))["residents"]:
                for a, b in zip(who["stops"], who["stops"][1:]):
                    a, b = np.array(a[:3]) + (0, 1.6, 0), np.array(b[:3]) + (0, 1.6, 0)
                    for at, half, q in sheets:
                        o, e = (a - at) @ rot(q), (b - at) @ rot(q)
                        if o[2] * e[2] < 0 and min(abs(o[2]), abs(e[2])) > half[2]:
                            m = o + (e - o) * o[2] / (o[2] - e[2])
                            self.assertFalse((np.abs(m[:2]) < half[:2]).all(), f"{name}: {at} hides {b} from {a}")

    def test_seams_have_room_to_work(self):
        d = load("vantry")
        seams = [p for p in d["points"] if p["kind"] == "seam"]
        self.assertEqual([p["name"] for p in seams], [f"seam_{i}" for i in range(1, 11)])
        boxes = [(np.array(c["at"]), np.array(c["half"]), rot(np.array(c["rot"]))) for c in d["colliders"]]
        for i, p in enumerate(seams):
            at, a = np.array(p["at"]), math.radians(p["yaw"])
            out, side = np.array([-math.sin(a), 0, -math.cos(a)]), np.array([math.cos(a), 0, -math.sin(a)])
            for q in seams[:i]:
                self.assertGreaterEqual(math.dist(p["at"], q["at"]), 2.5)
            for far in np.arange(0.75, 3.8, 0.25):
                for w in (-1, -0.5, 0, 0.5, 1):
                    foot = at + out * far + side * w - (0, 1, 0)
                    for y, solid in ((-0.1, True), (0.3, False), (1.5, False)):
                        hit = any((np.abs((foot + (0, y, 0) - c) @ r) <= h).all() for c, h, r in boxes)
                        self.assertEqual(hit, solid, f"{p['name']} {far} m out, {w} m across, {y} m up")

    def test_nothing_lies_across_a_way_in(self):
        """A bar at ankle height through a doorway: the clinic at Vantry and every Harrow door once had one."""
        from . import overlaps
        for kit in ("harrow", "station", "ostrell"):
            for name, parts in overlaps._load(kit).items():
                if not name.endswith(("wall_door", "wall_open", "wall_wide", "bulkhead_door")):
                    continue
                for mat, p, tri, _ in parts:
                    c = p[tri]
                    inside = (c.max(1) > (-0.55, 0.05, -0.6)).all(1) & (c.min(1) < (0.55, 0.6, 0.6)).all(1)
                    self.assertFalse(inside.any(), f"{mat} of {name} lies across the way through")

    def test_nobody_trips_on_the_way_into_the_clinic(self):
        """From the lane through the door to the square where the crate goes: no edge higher than 15 mm above the paving."""
        from . import overlaps
        floor = 0.3
        for name, parts in overlaps._load("vantry").items():
            if name.startswith(("street_", "clinic")) and not name.endswith("_shade"):
                for mat, p, tri, _ in parts:
                    c = p[tri]
                    for lo, hi in (((68.3, 1.0), (69.7, 4.2)), ((69.7, 4.2), (72.2, 5.6))):
                        inside = (c.max(1) > (lo[0], floor + 0.015, lo[1])).all(1) & (c.min(1) < (hi[0], floor + 0.5, hi[1])).all(1)
                        self.assertFalse(inside.any(), f"{mat} of {name} sticks up near {c[inside][:1].mean((0, 1)) if inside.any() else ''}")

    def test_room_to_stand_at_the_range_door(self):
        """People who leave the firing range are put down at way_range: 0.8 m across and 2 m high must be free of everything solid."""
        d = load("vantry")
        at = np.array(next(q["at"] for q in d["points"] if q["name"] == "way_range"))
        for c in d["colliders"]:
            r = rot(c["rot"])
            for y in np.arange(0.1, 2.05, 0.15):
                for a in np.linspace(0, 2 * np.pi, 12, endpoint=False):
                    for w in (0.0, 0.2, 0.4):
                        q = (at + (w * np.cos(a), y, w * np.sin(a)) - c["at"]) @ r
                        self.assertFalse((np.abs(q) < c["half"]).all(), f"{c} is in the way")

    def test_nothing_is_in_the_way_of_the_tram(self):
        """Its cars once went through the tops of four blocks of houses: what is drawn counts, not only what is solid."""
        from .vantry import clearance
        self.assertEqual(clearance.in_the_way(), [])

    def test_nothing_is_in_the_way_of_the_taxis(self):
        """Nor in the ways of the cabs, which go between the cables of the tram and over the bridges."""
        from .vantry import clearance
        self.assertEqual(clearance.in_the_way_of_taxis(), [])

    def test_floors_do_not_lie_in_the_same_place(self):
        """Two floors at one height flicker, or one shows through the other."""
        from . import overlaps
        for place in ("vantry", "harrow_breakers", "harrow_depot", "harrow_garage", "harrow_ice_rig", "harrow_pithead", "harrow_refinery",
                      "harrow_relay_nineteen", "harrow_storm_shelter", "corrin_hall", "stackhouse", "lantern_drum_two"):
            for area, at, a, b in overlaps.find(place):
                self.assertFalse(area > 0.5 and -30 < at[1] < 3, f"{place}: {area:.1f} m2 of {a} and {b} near {at.round(1).tolist()}")
        for place in ("ostrell_bastion", "reefwright_shell", "odd_lot", "burrow"):  # the floor of a lift car over the floor of its hall
            for area, at, a, b in overlaps.find(place):
                self.assertFalse(area > 0.5 and "cc_car" in (a[1], b[1]), f"{place}: {area:.1f} m2 of {a} and {b} near {at.round(1).tolist()}")

    def test_vantrys_hangars_have_open_sky_and_stand_clear(self):
        """Ships go straight up out of them for 300 m: no bridge, house, wire or flying traffic over any, and nothing in its walls."""
        d = load("vantry")
        marks = {s["name"]: s for s in d["spawns"] if s["name"].startswith("pit")}
        self.assertEqual(sorted(int(n.rsplit("_", 1)[1]) for n in marks), list(range(5, 23)))
        wires = [np.array(g["path"]) for g in load("vantry_tram")["legs"]] + [np.array(q) for q in load("vantry_traffic")["paths"]]
        air = np.vstack([w[:-1] + (w[1:] - w[:-1]) * t for w in wires for t in np.linspace(0, 1, 40)])
        for name, s in marks.items():
            wide, long = bays.HULL[name.split("_")[0]]
            half = np.array([wide, 0, long]) / 2
            at, a = np.array(s["at"]), np.radians(s["yaw"])
            turn = np.array([[np.cos(a), 0, np.sin(a)], [0, 1, 0], [-np.sin(a), 0, np.cos(a)]])
            q = (air - at) @ turn
            over = (np.abs(q[:, 0]) < half[0] + 15) & (np.abs(q[:, 2]) < half[2] + 15) & (q[:, 1] > 0)
            self.assertFalse(over.any(), f"something flies over {name}")
            for c in d["colliders"] + load("vantry_hall")["colliders"]:
                r = rot(c["rot"])
                e = np.abs(turn.T @ r) @ np.array(c["half"])
                m = (np.array(c["at"]) - at) @ turn
                if abs(m[0]) < half[0] + e[0] - 0.05 and abs(m[2]) < half[2] + e[2] - 0.05:
                    self.assertLess(m[1] + e[1], 0.01, f"{name} has something solid in it or over it: {c}")
    def test_harrow_doorways_trip_nobody(self):
        """The plate across a doorway is at most 15 mm above the floors beside it."""
        from .kits.harrow import KIT
        top = lambda piece, mat, x: max(p[np.abs(p[:, 0]) < x][:, 1].max() for p, *_ in KIT.pieces[piece].parts[mat] if p[:, 1].max() < 0.1 and (np.abs(p[:, 0]) < x).any())
        floor = top("hw_floor_grate", "grating", 9)
        for piece, half in (("hw_wall_door", 0.71), ("hw_wall_open", 1.51)):
            self.assertLessEqual(top(piece, "steel_dark", half) - floor, 0.015, piece)

    def test_harrow_warning_lamps_are_round_and_stand_on_something(self):
        """They were eight-sided balls hanging in the air above their posts."""
        from .kits.harrow import beacon
        m = Mesh()
        beacon(m, (0, 0, 0), 1.0)
        lens = m.parts["lamp_red"][0][0]
        rim = lens[np.abs(np.hypot(lens[:, 0], lens[:, 2]) - 1) < 0.01]
        self.assertGreaterEqual(len(np.unique(np.degrees(np.arctan2(rim[:, 2], rim[:, 0])).round() % 360)), 16)
        foot = np.vstack([q[0] for q in m.parts["steel_dark"]])
        self.assertLess(foot[:, 1].min(), lens[:, 1].min() - 1)
        for site in ("breakers", "ice_rig", "pithead", "refinery", "relay_nineteen"):
            with open(os.path.join(os.path.dirname(__file__), "sites", f"harrow_{site}.py")) as f:
                self.assertNotIn('sphere("lamp_red"', f.read(), site)

    def test_every_wall_of_harrows_warehouse_has_a_lamp_near(self):
        lights = np.array([q["at"] for q in load("harrow_depot")["lights"] if q["range"] >= 14 and -22 < q["at"][2] < 10])
        for x in (-31.5, 31.5):
            for z in (-20.5, -6, 8):
                self.assertLess(np.linalg.norm(lights - [x, 2.7, z], axis=1).min(), 11, (x, z))

    def test_harrow_names_stand_clear_of_the_walls_ribs(self):
        """Names on a ribbed wall lay behind its ribs, which cut letters in two."""
        from .kits.harrow import KIT, name_board
        m = Mesh()
        name_board(m, "DEPOT 2", 0.4, (0, 0, 0))
        front = max(q[0][:, 2].max() for piece in ("hw_wall", "hw_wall_door", "hw_wall_window") for q in KIT.pieces[piece].parts["yellow"])
        self.assertGreater(min(q[0][:, 2].min() for q in m.parts["yellow"]), front)

    def test_harrow_ceiling_braces_spring_from_walls(self):
        """They hung in mid-air wherever a room was wider than one cell, and in front of the garage's doors."""
        for site in ("breakers", "depot", "garage", "ice_rig", "pithead", "refinery", "relay_nineteen"):
            near = {"hw_wall": set(), "hw_ceiling_braces": set()}
            for i in load("harrow_" + site)["instances"]:
                for k in near:
                    if i["piece"].startswith(k):
                        near[k] |= {(round(x[9], 1), round(x[10] - 4 * (k != "hw_wall"), 1), round(x[11], 1)) for x in i["xf"]}
            self.assertTrue(near["hw_ceiling_braces"], site)
            self.assertLessEqual(near["hw_ceiling_braces"], near["hw_wall"], site)

    def test_the_way_into_the_mine_cage_is_clear(self):
        """A brace of the headframe crossed it from the floor to above head height."""
        from .kit.borrow import Model
        tri = corners(Model("assets/places/harrow_pithead.glb"), "headframe").reshape(-1, 3, 3)
        w = np.random.default_rng(1).dirichlet((1, 1, 1), 60)
        q = np.einsum("kj,tjc->tkc", w, tri[(tri[:, :, 2].max(1) > 2.2) & (tri[:, :, 2].min(1) < 6)]).reshape(-1, 3)
        inside = (np.abs(q[:, 0]) < 1.6) & (q[:, 1] > 0.1) & (q[:, 1] < 2.3) & (q[:, 2] > 2.2) & (q[:, 2] < 6)
        self.assertFalse(inside.any(), q[inside][:3])

    def test_scrap_heaps_lie_on_the_ground_and_stop_people(self):
        """They were a hundred plain boxes, some in the air. A heap is low enough to have been tipped, and solid where it is high."""
        from .kits.harrow import scrap_heap
        m = Mesh()
        scrap_heap(m, 4.5, 52, 42)
        q = np.vstack([v[0] for vs in m.parts.values() for v in vs])
        self.assertLess(abs(q[:, 1].min()), 0.2)
        self.assertLess(q[:, 1].max(), 4)
        self.assertGreater(len(m.col), 8)
        self.assertGreater(len(m.parts), 5)

    def test_spoil_heaps_run_out_into_the_ground_all_round(self):
        """They had 28 big facets and a saw-tooth edge that lay on the ground."""
        from .kit.borrow import Model
        from .kit.stone import spoil
        m = Mesh()
        spoil(m, (0, 0, 0), 13, 7, 3, "blown_dust", 0.3, (0.3, 0.3, 0.3), stones=0)
        q, tri = np.vstack([v[0] for v in m.parts["blown_dust"]]), m.parts["blown_dust"][0][4]
        far = np.hypot(q[:, 0], q[:, 2])
        self.assertLess(q[far > 13 * 1.34][:, 1].max(), -0.25)      # the land lies 0.2 m under a yard
        self.assertLess(max(np.ptp(q[t], axis=0).max() for t in tri), 2.0)
        self.assertIn("spoil", {n for n, node, _ in Model("assets/places/harrow_pithead.glb").nodes() if "mesh" in node})

    def test_boulders_are_broken_rock_in_the_colour_of_their_moon(self):
        """They were smooth as eggs, and grey on red sand."""
        for site, red in (("harrow_storm_shelter", True), ("harrow_garage", True), ("harrow_depot", False), ("harrow_breakers", False), ("harrow_pithead", False)):
            tints = [t for i in load(site)["instances"] if i["piece"].startswith("hx_rock") for t in i["tint"]]
            self.assertGreater(len(tints), 3, site)
            self.assertEqual(all(t[0] > 1.5 * t[2] for t in tints), red, site)
        from .kits.harrow import KIT
        for n in "abc":
            (p, nrm, _, _, tri), = KIT.pieces[f"hx_rock_{n}"].parts["boulder"]
            bend = np.degrees(np.arccos(np.clip((nrm[tri[:, 0]] * nrm[tri[:, 1]]).sum(1), -1, 1)))
            self.assertGreater(np.percentile(bend, 95), 2.5 * np.median(bend), n)      # flats with edges between them; on an egg all bend alike

    def test_garage_doors_rise_into_their_housing(self):
        d = load("harrow_garage")
        boxes = [c for c in d["colliders"] if not c["point"] and c["at"][1] - c["half"][1] > 4.9 and c["half"][0] > 7]
        housing = max(c["at"][1] + c["half"][1] for c in boxes)
        for q in (q for q in d["points"] if q["kind"] == "bay"):
            leaf = next(c for c in d["colliders"] if c["point"] == q["name"])
            self.assertLess(leaf["at"][1] + leaf["half"][1] + q["travel"][1], housing + 0.05, q["name"])

    def test_windows_people_can_walk_up_to_are_not_flat_black(self):
        """Dark windows were a nearly black square of plaster. Only the blocks seen from hundreds of metres off may have those."""
        from .kits.canyon import house
        m = Mesh()
        house(m, np.random.default_rng(4), (0, 0, 0), 9, 9, 5)
        self.assertIn("window_dark", m.parts)
        black = [v for v in m.parts["plaster"] if len(v[0]) == 4 and np.ptp(v[0][:, 1]) > 1.2 and v[0][:, 1].max() < 15 and np.max(v[3]) < 0.04]
        self.assertEqual(len(black), 0)

    def test_towers_are_as_solid_as_they_look(self):
        """One box stood for a whole row of houses: ships flew through the towers above it, and the gaps were shut."""
        from .kits import canyon
        tall = 3.2      # a hut for the stairs may stand on a roof
        for name in ("a", "b", "c", "d", "e", "low_a", "low_b", "short", "b_near", "c_near", "short_near"):
            m = canyon.KIT.pieces[f"cy_block_{name}"]
            q = np.vstack([v[0] for k in ("plaster", "brick") for v in m.parts[k]])
            q = q[(q[:, 1] > 9) & (q[:, 2] < -2)]
            inside = np.zeros(len(q), bool)
            for at, half, _ in m.col:  # balconies and frames stick out of a wall
                inside |= (np.abs(q - at) < np.add(half, [0.5, tall, 1.6])).all(1)
            self.assertGreater(inside.mean(), 0.94, name)
            at, half = np.array([c[0] for c in m.col]), np.array([c[1] for c in m.col])
            self.assertLess(q[:, 1].max() - (at + half)[:, 1].max(), tall, name)

    def test_cooling_boxes_hang_clear_of_the_next_house(self):
        from .kits import vantry as V
        from .vantry import street
        hung = []
        real = V.ac_box
        with mock.patch.object(V, "ac_box", lambda m, at, r: (hung.append(1), real(m, at, r))[1]):
            street.houses(mock.MagicMock())
        self.assertGreater(len(hung), 10)  # some are left
        walls = street._walls()
        self.assertFalse(street._free(walls, np.array([51.0, 4.45, -5.0]), np.array([1.0, 0, 0])))  # in the next house
        self.assertTrue(street._free(walls, np.array([47.5, 4.45, -2.6]), np.array([0, 0, 1.0])))  # over the street

    def test_four_pads_with_room_for_a_tern(self):
        import re
        ron = read("vantry.ron")
        pads = re.findall(r'name: "(pad_\d)", kind: "pad", at: \([^)]*\), half: \(([\d.]+), [\d.]+, ([\d.]+)\)', ron)
        self.assertEqual([p[0] for p in pads], ["pad_1", "pad_2", "pad_3", "pad_4"])
        for _, x, z in pads:
            self.assertGreaterEqual(min(float(x), float(z)), 21)


# One for each place, because each takes long and tools/build/art_tests.py runs several tests at a time.
for _n in LOOKED_OVER:
    setattr(Places, f"test_a_careful_player_finds_no_faults_in_{_n}", lambda self, n=_n: self.careful(n))


if __name__ == "__main__":
    unittest.main()
