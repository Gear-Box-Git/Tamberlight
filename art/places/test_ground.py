"""python -m unittest art.places.test_ground     How yards, hills and loose stones meet the open ground."""
import glob
import json
import re
import unittest
from types import SimpleNamespace

import numpy as np
from PIL import Image

from .burrow.common import Rock, beds, ell, foot
from .kit import drift
from .kit.materials import MATERIALS
from .kit.mesh import Mesh
from .kit.waymarks import poles, waymarks
from .kits import lantern_domes as ld
from .kits import patchwork_land, props_burrow, reefwright, reefwright_ground  # noqa: F401  they must import without a place

LAND = 0.2      # how far the open ground lies under a yard, metres


def triangles(m, mat):
    return np.vstack([p[i] for p, _, _, _, i in m.parts[mat]])


class Ground(unittest.TestCase):
    def test_a_drift_runs_out_level_where_it_meets_the_land(self):
        """Drifts used to dive into the ground at an angle, which drew a hard line round every yard."""
        m = drift.blown(Mesh(), [(-20, -20), (20, -20), (20, 20), (-20, 20)], 3, land=LAND, lap=0.5, **drift.SAND)
        t = triangles(m, "blown_sand")
        n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
        n /= np.linalg.norm(n, axis=1)[:, None]
        y = t[..., 1]
        meets = (y.max(1) > -LAND + 0.001) & (y.min(1) < -LAND - 0.001)
        self.assertGreater(meets.sum(), 50)
        self.assertGreater(np.median(np.abs(n[meets, 1])), np.cos(np.radians(8)))
        self.assertGreater(np.abs(n[meets, 1]).min(), np.cos(np.radians(22)))
        self.assertLess(y.max(), 0.12)

    def test_a_drift_does_not_fold_over_itself_at_a_corner(self):
        """Far over the slab, two sides of a yard crossed at its corner and left a sharp sliver standing out of the ground."""
        for seed in range(8):
            for x, z in ((26, 42), (20, 39), (9, 13)):
                t = triangles(drift.blown(Mesh(), [(-x, -z), (x, -z), (x, z), (-x, z)], seed, land=LAND, lap=1.6, **drift.SAND), "blown_sand")[:, :, [0, 2]]
                a, b = t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]
                area = a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]
                area *= np.sign(np.median(area))
                self.assertGreater(area.min(), -1e-4, f"yard {x} by {z}, seed {seed}")

    def test_a_drift_leaves_no_gap_beside_the_slab(self):
        edge = np.linspace(-19, 19, 80)
        t = triangles(drift.blown(Mesh(), [(-20, -20), (20, -20), (20, 20), (-20, 20)], 3, land=LAND, lap=0.5, **drift.SAND), "blown_sand")
        for x in edge:      # straight down just outside the slab there is sand, above the open ground
            p = np.array([x, -20.1])
            a, b, c = t[:, 0][:, [0, 2]], t[:, 1][:, [0, 2]], t[:, 2][:, [0, 2]]
            cross = lambda u, v: u[:, 0] * v[:, 1] - u[:, 1] * v[:, 0]
            s = np.stack([cross(b - a, p - a), cross(c - b, p - b), cross(a - c, p - c)])
            on = (s >= 0).all(0) | (s <= 0).all(0)
            self.assertTrue(on.any() and t[on][..., 1].max() > -LAND, f"bare at {x:.1f}")

    def test_a_drift_is_solid_where_it_is_drawn(self):
        """Boxes of one mean width stood 15 cm over the sand at the corners of a yard and let feet sink in where it ran wide."""
        m = drift.blown(Mesh(), [(-20, -20), (20, -20), (20, 20), (-20, 20)], 3, land=LAND, lap=0.5, **drift.SAND)
        t = triangles(m, "blown_sand")
        n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
        w = np.random.default_rng(1).dirichlet((1, 1, 1), len(t))
        p = (t * w[..., None]).sum(1)[np.abs(n[:, 1]) > 0]
        p = p[(p[:, 1] > -LAND + 0.03) & (np.abs(p[:, [0, 2]]).max(1) > 20.1)]
        top = np.full(len(p), -9.0)
        for y in np.arange(-0.4, 0.15, 0.01):
            for c, h, r in m.col:
                on = (np.abs((np.column_stack([p[:, 0], np.full(len(p), y), p[:, 2]]) - c) @ r) <= h).all(1)
                top[on] = np.maximum(top[on], y)
        off = top - p[:, 1]
        self.assertGreater(len(p), 500)
        self.assertLess(np.quantile(np.abs(off), 0.95), 0.07)
        self.assertLess(off.max(), 0.1)

    def test_every_outpost_knows_its_ground(self):
        """`site_ground` must be run again when an outpost is added or moved, or its sand is the wrong red."""
        with open("data/world/sites.ron") as f:
            sites = set(re.findall(r'scene: "(\w+)"[^\n]*\n\s*place: Ground\(', f.read()))
        with open("art/places/kit/land.json") as f:
            land = json.load(f)
        self.assertEqual(sites - set(land), set())
        for name, k in land.items():
            self.assertTrue(0 <= k["tone"] <= 1 and 0 <= k["salt"] <= 1, name)

    def test_loose_stones_rest_on_the_ground(self):
        """At the Quiet Lawn they hung 20 cm over the sand, as it lies lower than the yard."""
        g = ld.gravel(Mesh(), 30, 40, 5)
        for p, *_ in g.parts["loose_rock"]:
            self.assertLess(p[:, 1].min(), -LAND + 0.005)
            self.assertGreater(p[:, 1].max(), -LAND)

    def test_a_hill_heaps_out_at_its_foot(self):
        def f(q):
            return foot(ell(q, (0, -3, 0), (12, 11, 12)), q)
        m = Rock(f, (-22, -5, -22), (22, 10, 22)).mesh(1.0, mat="hill_dust", sunk=-0.7)
        t = triangles(m, "hill_dust")
        n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
        n /= np.linalg.norm(n, axis=1)[:, None]
        y = t[..., 1]
        meets = (y.max(1) > -LAND) & (y.min(1) < -LAND)
        self.assertGreater(np.median(n[meets, 1]), np.cos(np.radians(25)))      # the bare hill stands at about 70 degrees here
        self.assertGreater(y.max(1).min(), -0.7)
        far = np.hypot(t[..., 0], t[..., 2]).min(1) > 18
        self.assertLess(y[far].max(initial=-1), -LAND)      # and it does not lie over the open ground

    def test_drifts_are_as_bright_as_the_land(self):
        """Windfall's yard was a third brighter than the snow round it, and Last Light's drifts lay white on dark blue ice."""
        for soil in ("sand", "snow", "dust"):
            a = np.asarray(Image.open(f"client/assets/places/tex/blown_{soil}_a.jpg").convert("RGB")) / 255.0
            self.assertAlmostEqual(np.where(a < 0.04045, a / 12.92, ((a + 0.055) / 1.055) ** 2.4).mean(), drift.MEAN[soil], delta=0.035, msg=soil)
        at = lambda name: np.array(drift.lie(SimpleNamespace(name=name), drift.ICE)["color"])
        ice, snow = at("ostrell_ice_shelter"), at("lantern_seed_vault")
        self.assertLess(ice.max(), 0.75 * snow.max())
        self.assertGreater(ice[2], 1.4 * ice[0])      # blue

    def test_sites_take_their_snow_from_the_land(self):
        """One colour for the snow everywhere left the Seed Vault's bank in a hard line on the ground."""
        for path in glob.glob("art/places/sites/*.py"):
            with open(path) as f:
                self.assertNotRegex(f.read(), r"color=(ld\.SNOW|(drift\.)?(ICE|SAND|DUST|SALT)\[)", path)

    def test_what_blows_over_a_yard_stays_on_it(self):
        """Cold Battery's deck was one empty black sheet. Sand and snow lie on such decks now, low enough to walk and land on."""
        m = drift.tongues(Mesh(), (-20, 20, -50, -10), 8, 3, clear=[(0, -30, 5)], **drift.ICE)
        parts = [q[0] for q in m.parts["blown_snow"]]
        self.assertEqual(len(parts), 8)
        p = np.vstack(parts)
        self.assertTrue((np.abs(p[:, 0]) < 20).all() and (p[:, 2] > -50).all() and (p[:, 2] < -10).all())
        self.assertLess(p[:, 1].max(), 0.06)
        self.assertGreater(np.hypot(p[:, 0], p[:, 2] + 30).min(), 4.5)

    def test_a_hill_of_oru_has_beds_and_sand_at_its_foot(self):
        """The back of The Ledges was one blurred brown, like cloth."""
        paint = beds(SimpleNamespace(name="burrow_ledges"))
        x = np.linspace(-20, 20, 60)
        side, up = np.tile([0.0, 0, 1], (60, 1)), np.tile([0.0, 1, 0], (60, 1))
        wall = paint(np.column_stack([0 * x, np.linspace(6, 20, 60), 0 * x]), side)
        self.assertGreater(wall[:, 0].max(), 1.5 * wall[:, 0].min())
        top, low = paint(np.column_stack([x, 0 * x + 9, x]), up), paint(np.column_stack([x, 0 * x - 2, x]), side)
        self.assertLess(np.abs(top - low).max(), 1e-6)      # sand on both

    def test_hills_wrap_their_texture(self):
        """Each face took the nearest of three sides, and where the side changed the pattern was torn."""
        for name, k in MATERIALS.items():
            self.assertEqual(name.startswith(("hill_", "boulder")), k.get("wrap", False), name)


class Waymarks(unittest.TestCase):
    """Yards used to end in bare land, with nothing to judge distance by."""

    def test_poles_stand_evenly_and_reach_into_ground_that_falls_away(self):
        found = poles([(0, 40), (0, 76), (9, 76)], 9)
        self.assertEqual(len(found), 6)
        at = np.array([f[:2] for f in found])
        self.assertTrue(np.allclose(np.linalg.norm(np.diff(at, axis=0), axis=1), 9))
        made = {}
        waymarks(SimpleNamespace(own_mesh=lambda n, m: made.update({n: m})), "way", [(0, 40), (0, 76)])
        y = triangles(made["way"], "steel_dark")[..., 1]
        self.assertLess(y.min(), -2)
        self.assertEqual(len(made["way"].col), 5)

    def test_every_bare_yard_has_its_marked_way(self):
        for n in ("ostrell_motor_pool", "ostrell_cold_battery", "stack_breakers", "reefwright_urchin", "reefwright_terraces"):
            with open(f"art/places/sites/{n}.py") as f:
                self.assertIn("waymarks(p, ", f.read(), n)


class Doors(unittest.TestCase):
    def test_a_reefwright_door_shows_a_porthole_to_eyes_close_to_it_on_both_sides(self):
        """Close up, all one saw was plain glaze, like the wall beside it."""
        for w, h in ((2.0, 2.4), (2.4, 2.7)):
            t = triangles(reefwright.leaf(Mesh(), w, h), "glass_dark").mean(1)
            for s in (-1, 1):
                side = t[t[:, 2] * s > 0.09]
                self.assertGreater(len(side), 20)
                self.assertAlmostEqual(side[:, 1].mean(), reefwright.PORT, 1)

if __name__ == "__main__":
    unittest.main()


class BurrowWalls(unittest.TestCase):
    def test_no_long_wall_at_the_ledges_is_bare_at_eye_height(self):
        """Half of each room's walls were empty plaster from the boards to the roof."""
        from .sites import burrow_ledges as site
        for room in ("WARD", "QUIET WARD", "COME IN", "SURGERY", "MEDICINES", "STAFF", "GUESTS", "TEA ROOM"):
            half, m, stood = 3.0 if room in ("STAFF", "GUESTS") else 4.0, Mesh(), []
            site.furnish(SimpleNamespace(put=lambda n, at, *a, **k: stood.append((n, at)), collide=lambda *a: None), m, (0, 0, 0), room)
            q = np.vstack([t[i].reshape(-1, 3) for part in m.parts.values() for t, _, _, _, i in part])
            for s in (-1, 1):
                near = q[(q[:, 0] * s > half - 0.3) & (q[:, 1] > 1.2) & (q[:, 1] < 2.3)][:, 2]
                tall = [at[2] + d for n, at in stood if at[0] * s > half - 0.6 and ("hooks" in n or "shel" in n or "dresser" in n or "sink" in n or "locker" in n) for d in (-0.8, 0, 0.8)]
                taken = np.sort(np.concatenate([near, tall, [-half, half - (2.2 if half == 3 or "WARD" in room else 0)]]))
                self.assertLess(np.diff(taken).max(), 2.6, f"{room}, {'east' if s > 0 else 'west'} wall")

    def test_a_sampler_keeps_its_stitches_inside_its_frame(self):
        for k in range(len(props_burrow.SAYINGS)):
            m = props_burrow.sampler(Mesh(), seed=k)
            t = triangles(m, "cloth")
            self.assertLess(np.abs(t[..., 0]).max(), 0.3551, props_burrow.SAYINGS[k])
            self.assertLess(np.abs(t[..., 1]).max(), 0.27)


class SmallOutpostRooms(unittest.TestCase):
    """Rooms and corners of the small outposts that had nothing in them."""

    def test_no_walk_in_the_needles_tower_is_bare_at_eye_height(self):
        """Each landing was 12 m of empty plaster with a number on it."""
        from .sites import stack_needle as site
        out = []
        site.landings(SimpleNamespace(own_mesh=lambda n, m, **k: out.append(m)))
        q = np.vstack([t[i].reshape(-1, 3) for part in out[0].parts.values() for t, _, _, _, i in part])
        for y, door in ((4, [-4.6, -3.4]), (8, [3.4, 4.6]), (12, [])):
            on = q[(q[:, 2] > site.CZ + 1.5) & (q[:, 1] > y + 1.2) & (q[:, 1] < y + 2.3)][:, 0]
            self.assertLess(np.diff(np.sort(np.concatenate([on, door, [-5.8, 1.8, 5.8]]))).max(), 2.6, f"{y} m up")
            deep = q[(abs(q[:, 0]) < 5.2) & (q[:, 2] > site.CZ + 0.8) & (q[:, 1] > y) & (q[:, 1] < y + 2.3)][:, 2].min()
            self.assertGreater(deep, site.CZ + 1.2, "the walk past it is 1.2 m wide")
            for a, b in [door] if door else []:
                self.assertFalse(((on > a) & (on < b)).any(), "something hangs across a door")

    def test_the_listeners_hall_has_something_in_every_corner(self):
        from .kit.borrow import Model
        from .test_places import corners
        q = corners(Model("assets/places/burrow_listener.glb"), "hall_walls").reshape(-1, 3) - [0, 0, 8]
        q = q[(q[:, 1] > 1.2) & (q[:, 1] < 2.3)]
        for side in (0, 2):
            for s in (-1, 1):
                for e in (-1, 1):
                    if (side, s, e) != (2, -1, 1):  # the coats hang there, which are a piece of their own
                        self.assertTrue(((q[:, side] * s > 3.7) & (q[:, 2 - side] * e > 2.4)).any(), (side, s, e))

    def test_sleepers_at_the_fan_have_a_screen_behind_them(self):
        """Two bunks stood in the open on bare ground."""
        from .kit.borrow import Model
        from .test_places import corners
        q = corners(Model("assets/places/reefwright_fan.glb"), "sleepers").reshape(-1, 3)
        with open("client/assets/places/reefwright_fan.json") as f:
            beds = [p["at"] for p in json.load(f)["points"] if p["kind"] == "bed"]
        self.assertEqual(len(beds), 2)
        for b in beds:
            d = q - b
            self.assertTrue(((d[:, 0] < -1.9) & (d[:, 0] > -2.9) & (abs(d[:, 2]) < 1) & (d[:, 1] > 1.5)).any(), "no screen")
            self.assertTrue(((np.hypot(d[:, 0], d[:, 2]) < 1) & (d[:, 1] < 0.03)).any(), "no rug")

    def test_people_who_sleep_at_an_ostrell_post_have_their_own_things_there(self):
        """The bunks at Cold Battery and High Watch stood on bare plate floor with nothing near them."""
        from .kit.borrow import Model
        from .test_places import corners
        for name in ("ostrell_cold_battery", "ostrell_high_watch"):
            q = corners(Model(f"assets/places/{name}.glb"), "belongings").reshape(-1, 3)
            with open(f"client/assets/places/{name}.json") as f:
                beds = [p["at"] for p in json.load(f)["points"] if p["kind"] == "bed"]
            for b in beds:
                d = q - b
                near = (np.hypot(d[:, 0], d[:, 2]) < 3.2) & (d[:, 1] > -0.01)
                self.assertTrue((near & (d[:, 1] > 0.3)).any(), f"{name}: no trunk or bag")
                self.assertTrue((near & (d[:, 1] < 0.03)).any(), f"{name}: no rug")

    def test_long_walls_at_the_motor_pool_and_the_pound_are_not_bare(self):
        """Forty metres of plain plate, and a guards' corridor with nothing in it."""
        from .kit.borrow import Model
        from .test_places import corners
        for name, part, wall, along, ends, racks, most in (      # racks stand on the floor there, in front of the wall
                ("ostrell_motor_pool", "wall_things", lambda q: q[:, 0] < -15, 2, (-19, 19), (-13.6, 13.8), 6.5),
                ("ostrell_motor_pool", "wall_things", lambda q: q[:, 0] > 15, 2, (-19, -4), (-17.4, -15.2, -13.0), 6.5),
                ("stack_pound", "cell_things", lambda q: q[:, 2] < 38.6, 0, (-0.9, 7.8), (), 2.6)):
            q = corners(Model(f"assets/places/{name}.glb"), part).reshape(-1, 3)
            q = q[wall(q) & (q[:, 1] > 1.1) & (q[:, 1] < 2.5)][:, along]
            q = np.sort(np.concatenate([q[(q > ends[0]) & (q < ends[1])], ends, racks]))
            self.assertLess(np.diff(q).max(), most, name)
