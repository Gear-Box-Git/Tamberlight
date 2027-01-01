"""Shelter on Sill: one small spotted cowrie shell with bunks, heat and food. Open to anyone, never locked."""
import math

import numpy as np

from ..kit import drift
from ..kit.mesh import Mesh
from ..kit.place import Place
from ..kits import reefwright as rf
from ..kits import reefwright_ground as rg
from ..kits.reefwright_ground import pol
from ..kits.station import KIT as STATION


def build():
    p = Place("reefwright_cowrie", [rf.KIT, rg.KIT, STATION])
    rg.slab(p, "ground", 17, 14, tone=(0.72, 0.75, 0.77), seed=9, group="hull", over=drift.lie(p, drift.ICE), pad_z=33)
    rg.pad(p, (0, 0, 33), 0, over=drift.lie(p, drift.ICE))
    fn = rg.dome(5.4, 4.6, power=0.62, ratio=1.45)
    hole, near, far = rg.door_hole(fn, 0, 1.7, 2.3)
    g = np.random.default_rng(6)
    spots = [(g.random() * 0.8 + 0.05, g.random() * 360 - 180, 0.05 + 0.07 * g.random()) for _ in range(46)]

    def coat(U, V):
        k = 0 * U
        for u, v, s in spots:
            dv = ((V - v + 180) % 360 - 180) / 95 * np.cos(U * math.pi / 2)
            k = np.maximum(k, np.clip(1.6 - np.hypot(U - u, dv) / s * 1.6, 0, 1))
        back = np.clip((U - 0.35) * 2.2, 0, 1)
        return (1 - k)[..., None] * (np.array([0.92, 0.86, 0.76]) * (1 - back[..., None] * 0.45)) + k[..., None] * np.array([0.20, 0.10, 0.06])
    m = Mesh()
    c = np.array([0, 0.5, 0])
    rg.crust(m, fn, (0, 1), (-180, 180), c, 0.35, ins=(0.80, 0.72, 0.62), bu=6, bv=20, doors=[hole], arches=[(0, 1.7, 2.3, (0, 0, 0))], mats=(rf.SHELL, rf.SHELL))
    outer = m.parts[rf.SHELL][0]                       # paint the spots on the outside coat
    U = np.arcsin(np.clip(outer[0][:, 1] / 4.95, 0, 1)) / (math.pi / 2)
    V = np.degrees(np.arctan2(outer[0][:, 0] / 1.45, outer[0][:, 2]))
    m.parts[rf.SHELL][0] = (*outer[:3], coat(U, V), outer[4])
    for a in list(range(-64, -20, 6)) + list(range(26, 70, 6)):  # teeth along the lip
        u = np.linspace(0.02, 0.40, 7)
        q = fn(u, 0 * u + a)
        rf.vine(m, rf.SHELL, c + (q - c) * 1.075, np.linspace(0.30, 0.06, 7), 16, rf.BONE)
        rg.solid_along(m, c + (q - c) * 1.075, np.linspace(0.30, 0.06, 7))
    m.cyl(rf.SHELL, 0.12, 0.42, (0, 4.55, 0), seg=16, color=rf.BONE_DIM, bevel=0.03)      # plug at the crown
    rg.two_skins(p, "shell", m, fn, c, floor=("concrete", (0.68, 0.71, 0.73), 0))
    rg.porch(p, "main", 0, far - 0.6, near + 1.9, 1.7, 2.3, room=fn)

    for i, (x, z, yaw) in enumerate(((-1.6, -3.1, 0), (1.6, -3.1, 0), (-5.4, 0.2, 90))):
        p.put("rf_bunk", (x, 0, z), yaw)
        p.point(f"bed_{i + 1}", "bed", (x + (1.3 if yaw else 0), 0, z + (0 if yaw else 1.3)), 1.5, label="Sleep")
    p.put("rf_counter", (5.6, 0, 0), -90, scale=0.9)
    p.point("term_supplies", "terminal", (4.0, 0, 0), 1.6, label="Emergency supplies")
    p.put("rf_table_meal", (1.4, 0, 0.4), 0)
    for a in (30, 150, 270):
        p.put("rf_stool", np.array([1.4, 0, 0.4]) + pol(1.15, a), a)
    p.put("rf_screen_help", (-2.6, 0, 2.9), 140)
    p.point("term_help", "terminal", (-2.0, 0, 2.0), 1.6, label="Call for help")

    p.put("rg_beacon", pol(12, 78), 78)
    p.put("rg_lamp", pol(10, -18), 200)
    p.put("rf_gourd", pol(10.5, 115), -65, scale=0.6)
    p.put("pr_crate_orange", pol(10, -60), 12)
    p.put("pr_crate_white", pol(11.2, -52), 40)
    p.light((0, 3.4, 0), "#FFD9A6", 5, 9, shadow=True, far=60)
    p.light((4.6, 2.2, 0), "#FFC98A", 1.6, 5, far=50)
    p.light(pol(9, -15, 4), "#FFC98A", 3, 12, far=120)
    p.probe((0, 2.3, 0), (15, 5, 10), "#A89880", 0.4)
    p.spawn("front", pol(12, 0), 0)
    rg.indoors(p, "interior_shelter", (0, 2.4, 0.3), (14.2, 4.8, 11))
    p.view("outside", (12, 5, 19), (-0.5, 2, 0), 65)
    p.view("inside", (3.4, 1.7, 2.6), (-3.4, 1.1, -1.8), 88)
    return p
