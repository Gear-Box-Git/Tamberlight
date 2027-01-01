"""Shelter on Sill: one small spotted cowrie shell with bunks, heat and food. Open to anyone, never locked."""
import math

import numpy as np

from ..kit import drift
from ..kit.mesh import Mesh, ry
from ..kit.place import Place
from ..kits import reefwright as rf
from ..kits import reefwright_ground as rg
from ..kits import reefwright_rooms as rr
from ..kits import props
from ..kits.reefwright_ground import pol
from ..kits.station import KIT as STATION


def live(p, fn):
    """What stranded people need and what those before them have left, for the next ones."""
    c, thing, m = rr.cell, rr.thing, Mesh()

    def wall(a, piece, *args, x=0.0, **k):
        q = Mesh()
        with rr.thrift(0.003):
            piece(q, x, *args, **k)
        rr.Dome(fn, 4.6, a).fix(m, q)

    def floor(piece, x, z, yaw, *args, **k):
        q = Mesh()
        with rr.thrift(0.003):
            piece(q, *args, **k)
        m.merge(q, (x, 0, z), ry(yaw))
    floor(rr.rug, 1.4, 0.4, 0, 3.2, 2.8, rr.RUST, rr.SAND, 7)
    for x in (-1.6, 1.6):
        floor(rr.rug, x, -2.0, 0, 1.9, 0.8, rr.SEA, rr.SAND)
    floor(rr.rug, -4.25, 0.2, 90, 1.9, 0.8, rr.INDIGO, rr.SAND)
    # behind the counter and round to the door: food, then clothes to lend
    wall(90, rr.shelf, 1.55, 2.0, [c("food", 0), c("food", 5), c("food", 1), c("food", 2), c("food", 3)])
    wall(90, rr.shelf, 2.05, 1.8, [c("food", 2), c("food", 4), c("food", 0), c("food", 5)])
    wall(66, rr.pegs, 1.9, [("coat", "#B08A4A"), ("coat", "#46606E"), ("scarf", "#A5452E"), ("coat", "#8E5A3C")], 0.42)
    wall(49, rr.hanging, 2.65, 1.3, 1.5, "#5A3A2C", (rr.SAND, rr.RUST, rr.SEA), "scales", 2)
    wall(114, rr.tools, 1.95, ["pan", "ladle", "pan", "spanner", "hose"])
    wall(128, rr.trellis, 1.5, 1.7, 2)
    floor(rr.basket, 5.9, 2.55, 0, 0.27, 0.38, "cloth", 2)
    floor(rr.chest, 5.05, 3.0, 205, "#7E2E22", 0.8, 0.42, 0.42, top=(c("clinic", 1),))
    # over the beds
    wall(162, rr.hanging, 3.15, 1.5, 1.15, rr.INDIGO, (rr.SEA, rr.SAND, rr.RUST), "waves", 3)
    wall(-162, rr.hanging, 3.15, 1.5, 1.15, "#3A4A3E", (rr.WEED, rr.SAND, rr.SEA), "moon", 4)
    wall(180, rr.shelf, 2.15, 1.0, [rr.shells(2), rr.figure()])
    floor(rr.side_table, 0.0, -3.35, 0, things=(thing(props.plant, 0, 0.7, 3),))
    floor(rr.chest, -3.35, -2.85, 20, "#2F5A5C", 0.8, 0.44, 0.42, top=(thing(rr.fold, 0, 5, 0.3, 0.24),))
    floor(rr.basket, 3.3, -3.1, 0, 0.25, 0.34, "weed", 3)
    wall(-90, rr.shelf, 2.1, 1.5, [rr.books(7, 8), rr.shells(5), rr.books(5, 9)])
    wall(-116, rr.net, 2.5, 1.6, 1.2, 4, 2)
    floor(rr.side_table, -5.45, -1.5, 0, things=(thing(props.mug, 10, "#A9794E"),))
    floor(rr.floor_lamp, -5.5, 1.85, 100)
    # by the help screen: what to know, and who has been
    wall(-58, rr.notices, 1.65, [("forms", "reef_storm"), ("forms", "reef_goods"), ("forms", "reef_storm")], 1.25, 0.64)
    wall(-58, rr.lamp, 2.2)
    wall(-71, rr.pegs, 1.9, [("coat", "#5F7A6A"), ("bag", "#7A6A4E"), None], 0.42)
    p.own_mesh("live", m, far=60)
    p.light((-4.2, 2.2, 1.6), "#FFC98A", 1.8, 4.5, far=50)
    p.light((-0.2, 2.5, -2.6), "#FFC98A", 1.6, 4.5, far=50)
    m = Mesh()       # at the door outside: a mat, and a sledge somebody left
    with rr.thrift(0.003):
        rr.mat(m, 1.5, 0.7, (0, 0, 8.9))
        q = Mesh()
        rr.bundle(q, 1.5, 0.9, 0.7, 5)
        m.merge(q, (-2.5, 0, 8.3), ry(75))
    p.own_mesh("entry", m, far=90)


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
    for i in (0, 2):                                   # paint the spots on the outside coat and on its collar round the door
        outer = m.parts[rf.SHELL][i]
        U = np.arcsin(np.clip(outer[0][:, 1] / 4.95, 0, 1)) / (math.pi / 2)
        V = np.degrees(np.arctan2(outer[0][:, 0] / 1.45, outer[0][:, 2]))
        m.parts[rf.SHELL][i] = (*outer[:3], coat(U, V), outer[4])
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

    live(p, fn)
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
