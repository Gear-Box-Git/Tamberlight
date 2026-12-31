"""The Cellars: a mushroom farm on Hale. Not switched on.

Three long vaults under a mound of their own spoil, joined by a passage at each end. Each vault grows something
different and has its own light. Outside there are only the yard, a door in a bank, and rows of chimneys.
Origin at the foot of the bank, on the land. The yard is towards -Z, the mound towards +Z.
"""
import math

import numpy as np

from ..burrow.common import *  # noqa: F403
from ..kit.mesh import Mesh, align_y, catenary, rx, ry, rz
from ..kit.place import Place
from ..kits import burrow as B
from ..kits.burrow import KIT as BURROW
from ..kits.hangar import pot
from ..kits.station import KIT as STATION


# Where it stands. Heading is the way -Z looks. World code reads data/world, not this.
SITE = {"body": "hale", "lat": 0.0, "lon": -105.75, "heading": 23.0, "elevation": 620.9, "footprint": 66.0}
LAND = np.array([0.66, 0.60, 0.53])
VAULT = B.arch(3.0, 4.5, 4)
V = 15.0        # vaults stand at x = -V, 0 and V


def build():
    p = Place("burrow_cellars", [STATION, BURROW])

    def f(q):
        d = np.full(q.shape[:-1], 1e3)
        for x in (-V, 0, V):  # one long back over each vault
            v = (q - [x, -1.5, 25]) / [10.5, 9.6, 27]
            k = np.linalg.norm(v, axis=-1)
            d = np.minimum(d, (k - 1) * k / np.maximum(np.linalg.norm(v / [10.5, 9.6, 27], axis=-1), 1e-6))
        d = np.minimum(d, ell(q, (0, -4, 27), (38, 11, 34)))
        d = d + rough(q, 2.2, 9, 45) + rough(q, 0.6, 2.5, 46)
        return np.maximum(np.maximum(d, -slab(q, (-60, -9, -40), (60, 30, 0.4))), -4 - q[..., 1])
    rock = Rock(f, (-46, -5, -4), (46, 12, 66))
    p.own_mesh("mound", rock.mesh(1.2, LAND * 0.95, tile=4.0), solid=False)
    rock.solids(p, 4, [((-29, -1, -3), (29, 6, 52))])
    p.spawn("home", (0, 0, 8), 0)
    pad(p, 0, -26)
    yard(p, -46, 46, -52, 0)
    g = np.random.default_rng(12)
    m = Mesh()
    wall(m, 26, 5.6, [(0, 0)], ry(180), (0, 0, 0))
    m.box("timber_dark", (26.4, 0.3, 0.7), (0, 5.7, 0.1), bevel=0.03)
    m.text("white", "THE CELLARS", 0.8, (0, 3.9, -0.01), ry(180), 0.03, B.SERIF, track=0.06)
    for s in (-1, 1):  # wing walls of stacked spoil bags
        for i in range(9):
            for j in range(5 - i // 2):
                m.box("cloth", (1.5, 0.52, 0.8), (s * (13.5 + 1.42 * i + 0.7 * (j % 2)), 0.24 + 0.5 * j, -0.1 + 0.05 * g.normal()), ry(5 * g.normal()), bevel=0.16,
                      color=np.array([0.62, 0.54, 0.44]) * (0.8 + 0.3 * g.random()))
        m.collide((13, 2.2, 0.9), (s * 19.2, 1.1, 0))
    # vaults
    for k, x in enumerate((-V, 0, V)):
        for j in range(3):
            q = Mesh()
            B.tunnel(q, 8.0, 60 + 3 * k + j, False, VAULT)
            m.merge(q, (x, 0, 16 + 8 * j))
            m.box("concrete", (6.4, 0.02, 8), (x, 0.01, 16 + 8 * j), bevel=0, color=(0.5, 0.42, 0.34))
            m.collide((6.6, 0.3, 8.2), (x, -0.15, 16 + 8 * j))
        for z in (12, 20, 28, 36):
            B.hoop(q := Mesh(), VAULT, 0.4, 0.3, 0.05, count=15, seed=k + z)
            m.merge(q, (x, 0, z + (0.2 if z == 12 else -0.2 if z == 36 else 0)))
        wall(m, 7.4, 5.2, [(0, 0)], ry(0), (x, 0, 12.1))
        wall(m, 7.4, 5.2, [(0, 0)], ry(180), (x, 0, 35.9))
    # brown caps on racks, white caps in the dark, and bags hung in rows
    for z in (14.8, 18.8, 22.8, 26.8, 30.8):
        for s in (-1, 1):
            p.put("bw_rack_a", (-V + s * 2.0, 0, z), 90 * s)
            p.put("bw_rack_b", (V + s * 2.0, 0, z), 90 * s)
    for i in range(9):
        for s in (-1, 1):
            z = 14.4 + 2.35 * i
            p.put("bw_grow_log", (s * 1.55, 3.75, z), 70 * i + 30 * s)
    for s in (-1, 1):
        m.beam("steel_dark", (s * 1.55, 3.78, 12.4), (s * 1.55, 3.78, 35.6), 0.08)
        m.tube("steel_bright", [(s * 1.55, 3.9, 12.4), (s * 1.55, 3.9, 35.6)], 0.03, 6)
    for x, col, lamp in ((-V, "#FFC27A", "lamp_warm"), (0, "#FFD9B0", "lamp_warm"), (V, "#7FB6FF", "lamp_cool")):
        for i, z in enumerate((16, 24, 32)):
            m.box(lamp, (0.14, 0.05, 5.0), (x, 4.28, z), bevel=0, color=0.4)
            p.light((x, 3.7, z), col, (3.4, 4.2, 1.9)[(-V, 0, V).index(x)], 9, shadow=i == 1 and x == 0, far=45)
        p.probe((x, 2.2, 24), (6.6, 5, 24), "#A08468" if x < V else "#5A6A88", 0.45)
    # yard: water tank, pipe and compost hoppers
    m.cyl("white_panel", 2.6, 5.0, (-24, 0, -10), seg=28, bevel=0.3)
    for y in (0.6, 2.5, 4.4):
        m.cyl("orange_panel", 2.66, 0.3, (-24, y, -10), seg=28)
    m.collide((4.6, 5, 4.6), (-24, 2.5, -10))
    m.tube("sign_green", B.smooth_path([(-24, 4.6, -7.5), (-24, 5.2, -6), (-23, 5.4, 1), (-20, 5.6, 8)], 8), 0.22, 12)
    for i in range(3):
        c = np.array([24, 0, -8 - 6.5 * i])
        m.box("timber_dark", (4.6, 1.8, 5.2), c + [0, 0.9, 0], bevel=0.05)
        m.lathe("clay", [(2.6, 1.6), (1.6, 2.3), (0, 2.6)], c, seg=14, color=(0.32, 0.24, 0.18))
        m.collide((4.6, 2.2, 5.2), c + [0, 1.1, 0])
    # chimneys, three to a vault, with lit hoods
    for x in (-V, 0, V):
        for z in (17, 26, 35):
            at, _ = rock.hit((x + 1.5, 30, z), (0, -1, 0))
            h = 2.6 + 1.4 * g.random()
            m.cyl("white_panel" if g.random() < 0.6 else "wall_panel", 0.75, h + 1, at - [0, 1, 0], seg=18)
            m.cyl("orange_panel", 0.82, 0.35, at + [0, h * 0.55, 0], seg=18)
            m.cyl("lamp_warm", 0.62, 0.3, at + [0, h, 0], seg=14, color=0.4)
            m.lathe("steel_dark", [(1.15, h + 0.3), (1.2, h + 0.38), (0, h + 0.95)], at, seg=18)
            m.collide((1.4, h + 1, 1.4), at + [0, h / 2 - 0.5, 0])
    p.own_mesh("works", m)
    # passages
    lock(p, "lock", (0, 0, 2))
    p.put("bw_node_4", (0, 0, 8)).put("bw_node_3", (0, 0, 40), 90)
    for s in (-1, 1):
        x = s * V
        tunnel_run(p, (4, 8), (12, 8)) if s > 0 else tunnel_run(p, (-12, 8), (-4, 8))
        tunnel_run(p, (4, 40), (12, 40)) if s > 0 else tunnel_run(p, (-12, 40), (-4, 40))
        p.put("bw_ring", (s * 11.6, 0, 8), 90).put("bw_ring", (s * 11.6, 0, 40), 90)
        p.light((x, 2.9, 8), WARM_LIGHT, 2.4, 7, far=45).light((x, 2.9, 40), WARM_LIGHT, 2.4, 7, far=45)
    corner(p, V, 8, "w", "s")
    corner(p, -V, 8, "e", "s", west=True)
    corner(p, V, 40, "w", "n")
    corner(p, -V, 40, "e", "n")
    p.put("bw_tunnel_2", (-V - 4, 0, 8), 90)
    family_room(p, (-V - 8, 0, 8), 90, 0, ("bed_1", "bed_2"))
    # packing table in the first hall, sheds in the far corners
    p.put("bw_table_4", (-2.6, 0, 5.6), 0, scale=(0.5, 1, 0.8)).put("bw_hooks", (2.4, 0, 4.05), 0, scale=(0.6, 1, 1)).put("bw_lamp", (0, 4.4, 8), scale=1.6)
    p.put("pr_terminal", (3.2, 0, 10.9), 215).put("bw_shelves", (V, 0, 42.9), 180).put("bw_pump", (-V, 0, 42.3), 180).put("bw_counter", (0, 0, 42.4), 180, scale=(0.8, 1, 1))
    p.put("bw_cart", (V + 0.1, 0, 5.9), 90).put("bw_shelves", (0.2, 0, 43.9), 180)
    p.light((0, 3.2, 8), WARM_LIGHT, 3.2, 9, shadow=True, far=50).light((0, 3.2, 40), WARM_LIGHT, 2.6, 8, far=50)
    p.probe((0, 2.2, 8), (30, 5, 8.4), "#A08468", 0.45).probe((0, 2.2, 40), (30, 5, 8.4), "#A08468", 0.45)
    p.put("bw_fuel_post", (14, 0, -8), -90).put("pr_workbench", (9, 0, -1.1), 180).put("bw_net_stack", (-14, 0, -8), 90).put("ex_bw_mast", (-30, -1, -2))
    for x, z in ((0, -3), (-15, -40), (15, -40)):
        p.light((x, 6, z), "#FFE0B5", 6, 24, far=300)
    p.point("term_fuel", "terminal", (13.0, 0, -8), 1.6, label="Fuel").point("term_repair", "terminal", (9, 0, -2.1), 1.6, label="Repair")
    p.point("term_jobs", "terminal", (2.6, 0, 10.2), 1.5, label="Jobs").point("term_shop", "terminal", (0, 0, 41.0), 1.8, label="Farm shop")
    p.volume("interior_home", "interior", (0, 2.4, 24), (56, 5.2, 40))
    p.view("outside", (-52, 24, -58), (0, 0, 10), 52).view("yard", (-7, 1.75, -20), (2, 3.6, 0), 78).view("racks", (-V, 1.7, 12.9), (-V, 1.3, 34), 78)
    p.view("logs", (0, 1.7, 12.9), (0, 1.7, 34), 78).view("dark", (V, 1.7, 35.2), (V, 1.3, 14), 78).view("hall", (3.4, 1.75, 4.9), (-6, 1.4, 9), 85)
    return p


def corner(p, x, z, a, b, west=False):
    """Room 6 x 8 m where a passage meets a vault, with arches on the named sides."""
    m, q = Mesh(), Mesh()
    B.room(q, 6, 8, a + b + ("w" if west else ""), 3.7, 0.8, int(abs(x) + z), wall=B.ROCK, floor="concrete", rings=False)
    p.own_mesh(f"corner_{'w' if x < 0 else 'e'}{z}", m.merge(q, (x, 0, z)) or m)
