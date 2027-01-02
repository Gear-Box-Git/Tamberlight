"""Farm on Oru: open terraces of growing pools stepping up to a cockle-shell farmhouse, under copper shade sails."""
import math

import numpy as np

from ..kit import drift
from ..kit.mesh import Mesh, ry
from ..kit.place import Place
from ..kit.waymarks import waymarks
from ..kits import reefwright as rf
from ..kits import reefwright_ground as rg
from ..kits.reefwright_ground import pol
from ..kits.station import KIT as STATION

RISE = 1.2
# radius, how far back the middle of each step sits
LEVELS = [(27.0, -4.0), (21.0, -8.5), (15.0, -12.5), (9.6, -16.0)]


def edge(k, a):
    R, z = LEVELS[k]
    t = np.radians(a)
    return R * (1 + 0.035 * np.sin(3 * t + k) + 0.02 * np.sin(7 * t + 2 * k))


def terrace(p, k):
    R, z = LEVELS[k]
    y, at = RISE * (k + 1), np.array([0, 0, z])
    m = Mesh()
    a = np.linspace(-180, 180, 97)
    f = lambda U, V: at + pol(edge(k, V) * np.minimum(U, 1) + 0.2 * np.clip(U - 1, 0, 1), V, y - (RISE + 0.1) * np.clip(U - 1, 0, 1) ** 0.8)
    u = np.array([0, .25, .5, .75, .9, 1, 1.2, 1.5, 2])
    rf.surf(m, "concrete", f, u, a, at - [0, 60, 0], flat=(0, 2), color=rg.paint((0.74, 0.64, 0.52), lambda U, V: 0.88 + 0.1 * np.sin(U * 50) - 0.3 * (U > 1)))
    rg.solid_rim(m, f(np.ones(49), a[::2]), at, 0.9 * R, RISE)
    # crescent pools either side of the steps, between this edge and the next step up
    if k < 3:
        R2, z2 = LEVELS[k + 1]
        for s in (-1, 1):
            q = np.linspace(20, 122, 30) * s
            out = at + pol(edge(k, q) - 0.45, q, y)
            nxt = np.array([0, 0, z2])
            inn = nxt + pol(edge(k + 1, q) + 0.75, q, y)
            gap = np.linalg.norm(out - inn, axis=1)
            ok = gap > 1.4
            out, inn = out[ok], inn[ok]
            inn = out + (inn - out) * 0.80                    # leaves a path beside the next wall
            w = lambda U, V: inn[V.astype(int)] * (1 - U[..., None]) + out[V.astype(int)] * U[..., None] + [0, 0.10, 0]
            rf.surf(m, "glass_dark", w, np.linspace(0, 1, 3), np.arange(len(out)), at - [0, 60, 0], color=(0.9, 1.0, 1.0))
            up = np.array([0, 0.12, 0])
            for side in (out, inn, np.linspace(out[0], inn[0], 6), np.linspace(out[-1], inn[-1], 6)):  # a length for each side: one that goes round folds into itself at the corners
                rf.vine(m, rf.SHELL, side + up, 0.17, 14, rf.BONE)
            for c in (out[0], out[-1], inn[0], inn[-1]):
                m.sphere(rf.SHELL, 0.178, c + up, seg=18, rings=12, color=rf.BONE)
            last = None
            for i in range(2, len(out) - 2):  # rafts of crops, end to end down the pool
                c = (out[i] + inn[i]) / 2
                size = min(1.25, np.linalg.norm(out[i] - inn[i]) / 2.7)
                if last is not None and np.linalg.norm(c - last[0]) < 1.62 * (size + last[1]):
                    continue
                last = (c, size)
                p.put("rg_crop", c + [0, 0.085, 0], math.degrees(math.atan2(c[0], c[2] - z)), scale=size, solid=False)
    # steps up the front
    front = z + edge(k, 0.0)
    for i in range(4):
        h = RISE * (i + 1) / 4
        m.box("concrete", (3.4, h, 0.5 if i < 3 else 2.4), (0, y - RISE + h / 2 - (0.012 if i == 3 else 0), front + 1.75 - 0.5 * i - (0.95 if i == 3 else 0)), bevel=0.06, color=(0.80, 0.70, 0.58), solid=True)
    for s in (-1, 1):
        cheek = np.array([(s * 1.9, y - RISE - 0.2, front + 2.1), (s * 1.95, y - RISE + 0.9, front + 1.2), (s * 1.9, y + 0.25, front - 0.4)])
        rf.vine(m, rf.SHELL, cheek, [0.3, 0.22, 0.12], 20, rf.BONE)
        run = rf.smooth_path(np.column_stack([cheek, [0.3, 0.22, 0.12]]), 6)
        for c in run[2:-1]:  # level blocks, so that nobody stands on a slope
            top = c[1] + c[3] - 0.14 - (y - RISE)
            m.collide((1.3 * c[3], top, 0.26), (c[0], y - RISE + top / 2, c[2]))
    p.own_mesh(f"terrace_{k + 1}", m, group="hull")


def house(p):
    y = RISE * 4
    axis = np.array([0, y, LEVELS[3][1] - 1.8])
    fn = rg.dome(5.6, 5.4, 14, 0.05, 0.75, axis)
    hole, near, far = rg.door_hole(fn, 0, 2.0, 2.4, axis)
    m = Mesh()
    ridge = lambda U, V: 0.75 + 0.25 * np.cos(np.radians(V) * 14)
    panes = [(0.24, 0.46, a - 12, a + 12) for a in (-52, 52)]
    rg.crust(m, fn, (0, 1), (-180, 180), axis - [0, 0.8, 0], 0.4, out=(0.86, 0.62, 0.50), out_fn=ridge, ins=(0.78, 0.66, 0.54), bu=7, bv=20,
             doors=[hole], arches=[(0, 2.0, 2.4, axis)], windows=panes, mats=(rf.SHELL, rf.SHELL), low=3)
    m.cyl(rf.SHELL, 0.14, 0.42, axis + [0, 5.36, 0], seg=16, color=rf.BONE_DIM, bevel=0.03)      # plug at the crown
    rg.two_skins(p, "house", m, fn, axis - [0, 0.8, 0], floor=("concrete", (0.70, 0.62, 0.52), y))
    rg.porch(p, "house", 0, far - 0.6, near + 0.8, axis=axis, inner=False, room=fn)
    at = lambda r, a: axis + pol(r, a)
    p.put("rf_bunk", at(3.7, -115), 65)
    p.put("rf_bunk", at(3.7, 180), 0)
    p.point("bed_1", "bed", at(2.4, -115), 1.5, label="Sleep")
    p.point("bed_2", "bed", at(2.4, 180), 1.5, label="Sleep")
    p.put("rf_counter", at(3.7, 100), 280, scale=0.9)
    p.put("rf_table_meal", at(0.4, 0), 0)
    for a in (100, 220, 340):
        p.put("rf_stool", at(0.4, 0) + pol(1.12, a), a)
    p.light(axis + [0, 3.6, 0], "#FFD9A6", 5, 9, shadow=True, far=60)
    p.probe(axis + [0, 2.6, 0], (11, 5.4, 11), "#A89478", 0.4)
    rg.indoors(p, "interior_house", axis + [0, 2.7, 0], (10.6, 5.4, 10.6))
    return axis


def build():
    p = Place("reefwright_terraces", [rf.KIT, rg.KIT, STATION])
    rg.slab(p, "ground", 38, 36, tone=(0.66, 0.54, 0.43), seed=15, over=drift.lie(p, drift.SAND), pad_z=56)
    rg.pad(p, (0, 0, 56), 0, over=drift.lie(p, drift.SAND))
    for k in range(4):
        terrace(p, k)
    axis = house(p)
    for k, a, yaw in ((0, 48, 48), (0, -62, -62), (1, 74, 74), (1, -38, -38), (2, 50, 50), (2, -66, -66), (0, 100, 100), (0, -104, -104)):
        R, z = LEVELS[k]
        R2, z2 = LEVELS[k + 1]
        q = np.array([0, 0, z2]) + pol(edge(k + 1, a) + 0.4, a, RISE * (k + 1))   # masts stand on the dry path
        p.put("rg_sail", q + pol(2.6, a), yaw)
    # yard at the foot: sales, seed, water and work
    p.put("rf_stall_tea", (-9, 0, 28.5), 20)
    p.point("term_shop", "terminal", np.array([-9, 0, 28.5]) + pol(1.8, 20), 1.8, label="Farm shop")
    p.put("rf_screen", (5, 0, 28), 0)
    p.point("term_jobs", "terminal", (5, 0, 29), 1.6, label="Jobs")
    for i, (x, c) in enumerate(((9.5, "green"), (10.9, "green"), (10.2, "white"))):
        p.put(f"pr_crate_{c}", (x, 1.25 if i == 2 else 0, 29), 4 * i)
    for x, s in ((-24, 1.2), (-27.5, 1.0), (-30, 0.8)):
        p.put("rf_gourd", (x, 0, 19), 40, scale=s)
    p.put("rf_table", (-3, 0, 29.5), 0)
    for a in (0, 120, 240):
        p.put("rf_stool", np.array([-3, 0, 29.5]) + pol(1.15, a), a)
    for x in (-14, 14):
        p.put("rg_lamp", (x, 0, 31), 180)
        p.light((x, 4.3, 29.7), "#FFC98A", 3, 12, far=120)
    waymarks(p, "way_south", [(6, 78), (10, 92), (4, 104)], color="#8A3B2A")
    p.put("rg_beacon", (31, 0, 8), 0)
    p.spawn("front", (0, 0, 31), 0)
    p.spawn("npc_farmer", (-3.5, RISE, 18.5), 150)
    p.view("outside", (27, 13, 42), (-2, 2.5, -4), 68)
    p.view("terrace", (2.5, RISE * 2 + 1.7, 11.5), (-9, RISE * 2 + 0.6, -3), 80)
    p.view("house", axis + pol(3.6, 25, 1.7), axis + pol(4, 200, 1.3), 88)
    return p
