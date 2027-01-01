"""The Cellars: a mushroom farm on Hale. Not switched on.

Three long vaults under a mound of their own spoil, joined by a passage at each end. Each vault grows something
different and has its own light. Outside there are only the yard, a door in a bank, and rows of chimneys.
Origin at the foot of the bank, on the land. The yard is towards -Z, the mound towards +Z.
"""
import math

import numpy as np

from ..burrow.common import *  # noqa: F403
from ..kit import drift
from ..kit.mesh import Mesh, align_y, catenary, rx, ry, rz
from ..kit.place import Place
from ..kits import burrow as B
from ..kits.burrow import KIT as BURROW
from ..kits import props_burrow as pb
from ..kits.station import KIT as STATION


# Where it stands. Heading is the way -Z looks. World code reads data/world, not this.
SITE = {"body": "hale", "lat": 0.0, "lon": -105.75, "heading": 23.0, "elevation": 620.9, "footprint": 66.0}
LAND = np.array([0.66, 0.60, 0.53])
VAULT = B.arch(3.0, 4.5, 4)
V = 15.0        # vaults stand at x = -V, 0 and V


@pb.thrift(0.0012, 0.0035)
def build():
    p = Place("burrow_cellars", [STATION, BURROW, B.GOODS])

    def f(q):
        d = np.full(q.shape[:-1], 1e3)
        for x in (-V, 0, V):  # one long back over each vault
            v = (q - [x, -1.5, 25]) / [10.5, 9.6, 27]
            k = np.linalg.norm(v, axis=-1)
            d = np.minimum(d, (k - 1) * k / np.maximum(np.linalg.norm(v / [10.5, 9.6, 27], axis=-1), 1e-6))
        d = np.minimum(d, ell(q, (0, -4, 27), (38, 11, 34)))
        d = np.minimum(d, ell(q, (-23, -1.5, 9), (10.5, 10, 10.5)))  # over the family room
        d = d + rough(q, 2.2, 9, 45) + rough(q, 0.6, 2.5, 46)
        d = foot(d, q)
        return np.maximum(np.maximum(d, -slab(q, (-60, -9, -40), (60, 30, 0.4))), -4 - q[..., 1])
    rock = Rock(f, (-46, -5, -4), (46, 13, 66))
    p.own_mesh("mound", rock.mesh(1.2, drift.lie(p, drift.DUST)["color"], mat="hill_dust", vary=0.3, sunk=-0.7, clear=[barrel(0, 2)]), solid=False)
    rooms = [((-29, -1, -3), (29, 6, 52))]
    rock.solids(p, 3, rooms)
    ways = [((-3, -1, -2), (3, 3.6, 4)), ((-60, -2, -9), (60, 12, 0.3))]
    rock.skin(p, 3.4, lambda q: (q[:, 1] > -0.25) & (q[:, 2] > 3.5), ways)
    rock.skin(p, 1.2, lambda q: (q[:, 1] > -0.25) & (q[:, 2] > 0.6) & (q[:, 2] < 5), ways)      # closer behind the front wall
    p.spawn("home", (0, 0, 8), 0)
    underfloor(p, -28, 21, 1, 45)
    pad(p, 0, -26)
    yard(p, -46, 46, -52, 0)
    ground(p, -46, 46, -52, 64, LAND)
    g = np.random.default_rng(12)
    m = Mesh()
    wall(m, 26, 5.6, [(0, 0)], ry(180), (0, 0, 0))
    m.box("timber_dark", (26.4, 0.3, 0.7), (0, 5.7, 0.1), bevel=0.03)
    m.text("white", "THE CELLARS", 0.8, (0, 3.9, -0.01), ry(180), 0.03, B.SERIF, track=0.06)
    for s in (-1, 1):  # wing walls of stacked spoil bags
        for i in range(9):
            for j in range(5 - i // 2):
                pb.bulk_bag(m, (s * (13.5 + 1.42 * i + 0.7 * (j % 2)), 0.25 + 0.47 * j, -0.1 + 0.05 * g.normal()), 5 * g.normal(), (1.52, 0.54, 0.84),
                            np.array([0.62, 0.54, 0.44]) * (0.8 + 0.3 * g.random()), 20 * i + j)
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
        wall(m, 7.4, 5.2, [(0, 0)], ry(0), (x, 0, 12.1), rings=x != 0)
        wall(m, 7.4, 5.2, [(0, 0)], ry(180), (x, 0, 35.9), rings=x != 0)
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
        # a rail for the logs from end wall to end wall, held to the roof every few metres, and a mist pipe over it
        m.beam("steel_dark", (s * 1.55, 3.80, 12.0), (s * 1.55, 3.80, 36.0), 0.09, 0.012)
        m.beam("steel_dark", (s * 1.55, 3.76, 12.0), (s * 1.55, 3.76, 36.0), 0.012, 0.075)
        m.tube("steel_satin", [(s * 1.55, 3.93, 12.0), (s * 1.55, 3.93, 36.0)], 0.022, 14)
        for z in np.arange(13.6, 35.6, 3.0):
            m.rod("steel_dark", (s * 1.55, 3.8, z), (s * 1.55, 4.7, z), 0.012, seg=10)
            m.box("steel_dark", (0.12, 0.03, 0.07), (s * 1.55, 3.815, z), bevel=0.004)
            m.box("steel_dark", (0.07, 0.07, 0.025), (s * 1.55, 3.93, z), bevel=0.004)
        for z in np.arange(14.6, 35.6, 1.5):
            m.cyl("steel_clean", 0.011, 0.03, (s * 1.55, 3.95, z), seg=12, color="#C9A25A")
    for x, col, lamp in ((-V, "#FFC27A", "lamp_warm"), (0, "#FFD9B0", "lamp_warm"), (V, "#7FB6FF", "lamp_cool")):
        for i, z in enumerate((16, 24, 32)):
            p.put("bw_grow_light_blue" if lamp == "lamp_cool" else "bw_grow_light", (x, 4.42, z))
            p.light((x, 3.7, z), col, (3.4, 4.2, 1.9)[(-V, 0, V).index(x)], 9, shadow=i == 1 and x == 0, far=45)
        p.probe((x, 2.2, 24), (6.6, 5, 24), "#A08468" if x < V else "#5A6A88", 0.45)
    # yard: water tank, pipe and compost hoppers
    out = pb.water_tank(m, (-24, 0, -10), 2.6, 5.0, 0)
    into, _ = rock.hit((-24, 1.9, -4), (0, 0, 1))
    pb.pipe_line(m, [out, (-24, 0.75, -5.2), (-24, 2.75, -5.2), (-24, 2.75, into[2] + 1.2)], 0.11, "sign_green", ends=False)
    m.collide((0.4, 3.0, 0.5), (-24, 1.5, -5.4))
    for z in (-3.4, -1.4):
        m.box("steel_dark", (0.07, 2.62, 0.07), (-24, 1.31, z), bevel=0.006)
        m.box("steel_dark", (0.26, 0.03, 0.26), (-24, 0.015, z), bevel=0.004)
        m.box("steel_dark", (0.3, 0.03, 0.1), (-24, 2.625, z), bevel=0.004)
        m.collide((0.2, 2.6, 0.2), (-24, 1.3, z))
    for i, t in enumerate(("STRAW", "TURNED", "READY")):
        pb.compost_bay(m, (24, 0, -8 - 6.5 * i), -90, 5.2, 4.6, i + 3, t)
    # chimneys, three to a vault, with lit hoods
    for x in (-V, 0, V):
        for z in (17, 26, 35):
            at, _ = rock.hit((x + 1.5, 30, z), (0, -1, 0))
            h = 2.6 + 1.4 * g.random()
            pb.chimney(m, at, h, 0.72, "white_panel" if g.random() < 0.6 else "wall_panel")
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
    p.put("bw_table_2", (-2.75, 0, 5.3), 0).put("bw_hooks_2", (2.75, 0, 4.0), 0)
    room_lamp(p, "bw_node_4", (0, 0, 8))
    room_lamp(p, "bw_node_3", (0, 0, 40), 90)
    p.put("bw_terminal", (3.2, 0, 10.9), 215).put("bw_shelves_b", (V, 0, 43.95), 180).put("bw_pump", (-V, 0, 42.98), 180).put("bw_counter_2", (0, 0, 42.3), 180)
    p.put("bw_cart", (V + 0.1, 0, 5.9), 90).put("bw_shelves", (0, 0, 43.95), 180)
    p.light((0, 3.2, 8), WARM_LIGHT, 3.2, 9, shadow=True, far=50).light((0, 3.2, 40), WARM_LIGHT, 2.6, 8, far=50)
    p.probe((0, 2.2, 8), (30, 5, 8.4), "#A08468", 0.45).probe((0, 2.2, 40), (30, 5, 8.4), "#A08468", 0.45)
    p.put("bw_fuel_post", (14, 0, -8), -90).put("pr_workbench_c", (9, 0, -1.1), 180).put("bw_net_stack", (-14, 0, -8), 90).put("ex_bw_mast", (-30, -1, -2))
    for x, z in ((0, -3), (-15, -40), (15, -40)):
        p.light((x, 6, z), "#FFE0B5", 6, 24, far=300)
    p.put("bw_wall_lamp", (0, 5.0, 0), 180).put("bw_lamp_post", (-16.6, 0, -40), 90).put("bw_lamp_post", (16.6, 0, -40), -90)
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
    p.put("bw_lamp_big", (x + 0.1, roof_over(q, 0.1, 0.1), z + 0.1))
