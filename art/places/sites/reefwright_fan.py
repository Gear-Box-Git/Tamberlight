"""Garage on Oru: a giant half-open scallop. Vehicles drive in under the raised valve, 40 m wide at the lip."""
import math

import numpy as np

from ..kit import drift
from ..kit.mesh import Mesh, ry
from ..kit.place import Place
from ..kits import reefwright as rf
from ..kits import reefwright_ground as rg
from ..kits import reefwright_rooms as rr
from ..kits.reefwright_ground import pol
from ..kits.station import KIT as STATION

HINGE = np.array([0, 0, -17.0])
RIBS, SPAN = 11, 74.0     # ridges, half angle of the fan


def valve(U, V):
    """Raised valve: u from hinge to lip, v the fan angle."""
    w = V / SPAN
    ridge = np.cos(V / SPAN * RIBS * math.pi)
    L = 31.0 * (1 - 0.13 * w ** 2) + 0.7 * ridge
    y = 10.8 * np.sin(np.clip(U, 0, 1) * 2.05) ** 0.85 * (1 - 0.30 * w ** 2) + 0.42 * ridge * U
    return HINGE + pol(L * U, V, y)


def build():
    p = Place("reefwright_fan", [rf.KIT, rg.KIT, STATION])
    rg.slab(p, "ground", 34, 30, tone=(0.70, 0.62, 0.52), seed=21, over=drift.lie(p, drift.SALT), pad_z=52)
    rg.pad(p, (0, 0, 52), 0, over=drift.lie(p, drift.SALT))
    m = Mesh()
    bands = lambda U, V: (0.74 + 0.22 * np.cos(V / SPAN * RIBS * math.pi)) * (0.86 + 0.14 * np.sin(U * 38))
    rg.crust(m, valve, (0.06, 1), (-SPAN, SPAN), HINGE - [0, 6, -10], 0.45, out=(0.90, 0.62, 0.48), out_fn=bands, ins=(0.90, 0.85, 0.76), ins_fn=bands,
             bu=9, bv=11, mats=(rf.SHELL, rf.SHELL))
    v = np.linspace(-SPAN, SPAN, 177)
    lip = valve(np.ones(177), v) + [0, 0.2, 0]
    rf.vine(m, rf.SHELL, lip, 0.42, 14, rf.BONE)
    u = np.linspace(0.06, 1, 24)
    for s in (-1, 1):
        side = valve(u, 0 * u + s * SPAN) + [0, 0.2, 0]
        rf.vine(m, rf.SHELL, side, np.linspace(0.8, 0.42, 24), 24, rf.BONE)
        rg.solid_along(m, side[::2], np.linspace(0.8, 0.42, 24)[::2])
        # hinge ears
        ear = rf.smooth_path([[0, 0.8, 0, 1.8], [s * 4, 1.6, -0.6, 1.3], [s * 8.5, 0.9, 0.2, 0.5]], 8)
        rf.vine(m, rf.SHELL, HINGE + ear[:, :3], ear[:, 3], 32, rf.BONE, exact=True)
        rg.solid_along(m, HINGE + ear[::2, :3], ear[::2, 3])
    m.collide((16, 2.6, 1.6), HINGE + [0, 1.3, -0.35])
    for q in np.linspace(-SPAN, SPAN, RIBS + 1)[1:-1:2]:  # light along the valleys of the roof
        line = valve(np.linspace(0.3, 0.94, 40), np.full(40, q))
        rf.vine(m, rf.SHELL, line, 0.10, 12, rf.BONE_DIM)
        rf.vine(m, "screen_lit", line - [0, 0.085, 0], 0.035, 8)
    roof = valve(*np.meshgrid(np.linspace(0.6, 0.985, 60), np.linspace(-SPAN, SPAN, 240), indexing="ij")).reshape(-1, 3)
    for a, b in ((-52, 0.86), (-19, 0.93), (19, 0.93), (52, 0.86)):  # grown props that hold the lip
        top = valve(np.array(b), np.array(float(a)))
        foot = top * [1.06, 0, 1.03]
        t = np.linspace(0, 1, 12)
        path = foot * (1 - t[:, None]) + top * t[:, None] + np.outer(np.sin(t * math.pi) * 0.8, pol(1, a))
        rf.vine(m, rf.SHELL, path, thick := 0.34 + 0.75 * (2 * t - 1) ** 6 + 0.1 * (1 - t), 18, rf.BONE)
        rg.solid_along(m, path, thick)
        m.collide((1.0, top[1], 1.0), (foot + top) / 2)
        for s in (-1, 1):
            br = top + pol(2.6, a + 90 * s)
            near = roof[np.argmin(np.hypot(roof[:, 0] - br[0], roof[:, 2] - br[2]))]
            br = near + [0, 0.12, 0]        # up into the roof, wherever its folds are here
            rf.vine(m, rf.SHELL, [path[8], (path[9] + br) / 2 - [0, 0.2, 0], br], [0.3, 0.2, 0.32], 12, rf.BONE)
    p.own_mesh("valve", m)

    for i, x in enumerate((-9, 0, 9)):  # three bays
        p.put("rg_cradle", (x, 0, 1.5), 0)
        p.point(f"bay_{i + 1}", "bay", (x, 0, 1.5), 3.5, label=f"Bay {i + 1}")
    for x, z, yaw in ((-4.5, -3.8, 0), (4.5, -3.8, 0)):
        p.put("rf_arm", (x, 0, z), yaw, scale=0.72)
    for x in (-9.5, 9.5):
        p.put("rf_bench", (x, 0, -5.4), 0)
    p.point("term_repair", "terminal", (9.5, 0, -3.8), 1.7, label="Repairs")
    p.put("rf_scale_stack", (6, 0, -6.6), 0)
    p.put("rf_scale_stack", (-6, 0, -6.6), 10)
    p.put("rf_stall_parts", (18.5, 0, 3.5), -70)
    p.put("rf_niches_parts", (20.6, 0, 1.2), -70)
    p.point("term_shop", "terminal", np.array([18.5, 0, 3.5]) + pol(1.8, -70), 1.8, label="Parts and vehicles")
    p.put("rf_screen", (-14.5, 0, 9.5), 60)
    p.point("term_jobs", "terminal", np.array([-14.5, 0, 9.5]) + pol(0.9, 60), 1.6, label="Jobs")
    for i, z in enumerate((0.6, 4.2)):  # drivers sleep along the left side
        p.put("rf_bunk", (-19.2 - 0.7 * i, 0, z), 78)
        p.point(f"bed_{i + 1}", "bed", np.array([-19.2 - 0.7 * i, 0, z]) + pol(1.3, 78), 1.5, label="Sleep")
    m = Mesh()

    def stand(piece, at, yaw, *args, solid=(), **k):
        q = Mesh()
        with rr.thrift(0.003):
            piece(q, *args, **k)
        if solid:
            q.collide(solid, (0, solid[1] / 2, 0))
        m.merge(q, at, ry(yaw))
    for i, z in enumerate((0.6, 4.2)):  # each has a rug, a sea chest and a screen against the wind
        o = np.array([-19.2 - 0.7 * i, 0, z])
        stand(rr.rug, o + pol(1.25, 78), 78, 1.9, 0.9, (rr.SEA, rr.RUST)[i], rr.SAND)
        for s in (-0.92, 0.92):
            stand(rr.screen, o - pol(0.95, 78) + pol(s, 168), 78, color=(rr.SEA, rr.RUST)[i], seed=2 * i + (s > 0))
    o = np.array([-19.75, 0, 2.4])
    stand(rr.chest, o, 78, "#2F5A5C", solid=(0.9, 0.5, 0.46))
    stand(rr.floor_lamp, o - pol(0.6, 78), 78)
    p.light(o + pol(-0.3, 78) + [0, 1.5, 0], "#FFC98A", 1.6, 5, far=60)
    stand(rr.chest, np.array([-20.6, 0, 6.35]), 78, "#8E5A3C", solid=(0.9, 0.5, 0.46))
    stand(rr.rug, np.array([-15.5, 0, 4.0]), 20, 3.4, 3.1, rr.INDIGO, rr.SAND, 7)
    p.own_mesh("sleepers", m, far=70)
    p.put("rf_table_game", (-15.5, 0, 4.0), 0)
    for a in (40, 160, 280):
        p.put("rf_stool", np.array([-15.5, 0, 4.0]) + pol(1.15, a), a)
    for i, x in enumerate((24.5, 27.2, 29.5)):
        p.put("rf_gourd", (x, 0, 11 - 2.5 * i), -60, scale=1.1 - 0.12 * i)
    p.put("rf_screen_fuel", (22.5, 0, 14.5), -20)
    p.point("term_fuel", "terminal", np.array([22.5, 0, 14.5]) + pol(0.9, -20), 1.6, label="Fuel")
    for x, z, c, y in ((-24.5, 12, "teal", 0), (-25.9, 12.4, "orange", 0), (-25.2, 12.2, "teal", 1.25), (-23, 14.5, "white", 0)):
        p.put(f"pr_crate_{c}", (x, y, z), x * 9)
    for x in (-19, 19):
        p.put("rg_lamp", (x, 0, 23), 180)
        p.light((x, 4.3, 21.7), "#FFC98A", 3, 12, far=120)
    p.put("rg_beacon", (-30, 0, 10), 0)

    for x, z, sh in ((-9, 2, False), (9, 2, True), (0, -3, False), (0, 8, False)):
        p.light((x, 7.2, z), "#FFEBCF", 7, 16, shadow=sh, far=140)
    p.spawn("front", (0, 0, 20), 0)
    p.spawn("npc_mechanic", (-8, 0, -4.0), 180)
    p.volume("job_garage", "job", (0, 4, 1), (30, 8, 20))
    p.view("outside", (30, 9, 42), (-1, 4, -2), 68)
    p.view("inside", (-4, 1.7, 14), (4, 2.8, -6), 85)
    return p
