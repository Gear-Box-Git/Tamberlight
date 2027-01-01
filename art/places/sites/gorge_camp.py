"""Where the robbers of Vantry camp: scrap, crates and two old boxes in the dry gorge north of the street.

Stands at (84, -0.5, 124) of Vantry's own axes, on the gorge floor, which is level along Z and rises to +X.
Travellers come from -Z. Everything low hides someone who crouches, and there is a next piece every few steps.
"""
from ..kit.mesh import Mesh, ry
from ..kit.place import Place
from ..kits import patchwork as pw, patchwork_land as pl
from ..kits.station import KIT as STATION

RISE = 0.05  # of the ground, for every metre to +X

# piece, x, z, yaw. The way in first, then the edge of the camp, then the camp.
THINGS = [
    ("pl_rover", 2.6, -30.5, 72), ("pr_crate_orange", -5.2, -29.0, 12), ("pr_drum", -4.0, -28.7, 0),
    ("pl_cube_a", -7.4, -23.0, 8), ("pl_cube_b", 5.4, -22.4, -14), ("pr_crate_green", 3.9, -22.0, 20),
    ("pw_heap_a", -1.6, -18.0, 30), ("pr_crate_white", -8.0, -13.8, -8), ("pr_crate_orange", -6.7, -13.6, 5),
    ("pl_cube_c", 4.2, -13.0, 25), ("pr_drum", 5.6, -12.6, 0), ("pr_drum", 6.2, -12.9, 0),
    ("pr_crate_teal", -1.2, -9.4, 15),
    ("pl_cube_b", -6.0, -5.0, 4), ("pr_crate_green", -4.5, -4.8, -6), ("pr_crate_green", 1.4, -4.6, 9), ("pr_crate_orange", 2.7, -4.5, -4),
    ("pl_cube_a", 7.0, -3.2, -20),
    ("pw_box_home", -6.4, 4.6, 90), ("pl_stove", 0.4, 3.4, 180), ("pw_table", 3.8, 2.2, 10), ("pr_crate_white", -2.4, 7.8, 24),
    ("pw_heap_b", 7.0, 6.6, 0), ("pl_cube_c", 1.6, 9.2, -8), ("pw_box_home", 4.4, 14.6, 8), ("pr_crate_teal", -3.4, 13.0, -12), ("pr_drum", -2.4, 13.3, 0),
]
# Where each of them stands, and which way they look when nothing is wrong.
PEOPLE = [(-1.2, 1.6, 10), (2.6, 5.0, -30), (-3.4, -1.6, 0), (5.2, 9.8, 0)]


def build():
    p = Place("gorge_camp", [STATION, pw.KIT, pw.GOODS, pl.KIT])
    for piece, x, z, yaw in THINGS:
        p.put(piece, (x, x * RISE - 0.03, z), yaw)
    m = Mesh()
    # A tarpaulin over the table, on four poles.
    for sx in (-1, 1):
        for sz in (-1, 1):
            x, z = 3.8 + sx * 1.6, 2.2 + sz * 1.5
            m.beam("steel", (x, x * RISE - 0.1, z), (x, 2.35 + 0.12 * sx * sz, z), 0.05, 0.05)
    m.sheet("cloth", lambda u, v: (3.8 + (u - 0.5) * 3.6, 2.5 + 0.12 * (2 * u - 1) * (2 * v - 1) * 1.2 - 0.28 * (1 - (2 * u - 1) ** 2) * (1 - (2 * v - 1) ** 2), 2.2 + (v - 0.5) * 3.4), 12, 12, color=(0.52, 0.36, 0.24))
    p.own_mesh("camp", m, solid=False)
    p.light((0.4, 1.3, 2.4), "#FFB066", 1.6, 9.0)
    p.light((3.8, 2.1, 2.2), "#FFD9A0", 0.8, 6.0)
    p.spawn("arrive_1", (-1.0, -0.05, -36.0), 180)
    for i, (x, z, yaw) in enumerate(PEOPLE):
        p.spawn(f"npc_camp_{i + 1}", (x, x * RISE, z), yaw)
    p.view("way_in", (-3.0, 1.7, -37.0), (0.0, 1.0, 0.0))
    p.view("camp", (-8.5, 3.5, -9.0), (1.0, 0.8, 5.0))
    return p
