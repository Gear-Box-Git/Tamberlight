"""Weather post on Oru: a tall turret shell you climb by a ramp inside its wall, to a glazed lookout 18 m up."""
import math

import numpy as np

from ..kit import drift
from ..kit.mesh import Mesh, ry
from ..kit.place import Place
from ..kits import reefwright as rf
from ..kits import reefwright_ground as rg
from ..kits.reefwright_ground import pol
from ..kits.station import KIT as STATION

H, BASE, PITCH, TOP = 36.0, 8.5, 4.5, 18.0   # shell height, foot radius, rise per turn, lookout floor
A0 = 60.0                                    # the ramp leaves the ground here
WELL = (A0 - 180, A0)                        # open part of the lookout floor, over the last half turn


def radius(y):
    return BASE * np.clip(1 - y / H, 0, 1) ** 0.8 + 0.35


def wall(U, V):
    y = U * H
    whorl = np.abs(np.sin(math.pi * (y / PITCH - V / 360)))
    return pol(radius(y) * (1 + 0.10 * np.clip(y / 3, 0, 1) * (whorl - 0.35)), V, y)


def build():
    p = Place("reefwright_spire", [rf.KIT, rg.KIT, STATION])
    rg.slab(p, "ground", 25, 22, tone=(0.66, 0.58, 0.48), seed=3, group="hull", over=drift.lie(p, drift.SAND), pad_z=42)
    rg.pad(p, (0, 0, 42), 0, over=drift.lie(p, drift.SAND))
    hole, near, far = rg.door_hole(wall, 0, 2.0, 2.4)
    panes = [((TOP + 0.9) / H, (TOP + 2.7) / H, a - 15, a + 15) for a in range(-140, 200, 40)]
    m = Mesh()
    streak = lambda U, V: 0.78 + 0.22 * np.abs(np.sin(math.pi * (U * H / PITCH - V / 360))) + 0.10 * rf._wave(U * 60 + V / 30, 3)
    rg.crust(m, wall, (0, 0.985), (-180, 180), (0, 14, 0), 0.4, out_fn=streak, ins_fn=streak, bu=26, bv=18, doors=[hole], arches=[(0, 2.0, 2.4, (0, 0, 0))], windows=panes)
    m.cyl(rf.SHELL, 0.85, 0.12, (0, H * 0.985 - 0.15, 0), seg=20, color=rf.BONE_DIM)      # stops the tip, inside and out
    m.sphere(rf.SHELL, 0.85, (0, H * 0.985 - 0.1, 0), 20, 8, color=rf.BONE)
    y = np.linspace(1.5, H * 0.97, 230)  # the seam that winds up the outside
    seam = pol(radius(y) + 0.42, y / PITCH * 360 % 360, y)
    rf.vine(m, rf.SHELL, seam, 0.30 * np.clip(1 - y / H, 0.12, 1), 14, rf.BONE)
    rg.two_skins(p, "shell", m, wall, (0, 14, 0), (0, 0.985), ("concrete", (0.62, 0.55, 0.45), 0))
    rg.porch(p, "main", 0, far - 0.7, near + 1.2, room=wall)

    inner = lambda y: radius(y) * 1.02      # the ramp keeps pace with the whorls, so its edge meets the wall
    r = Mesh()
    rg.ramp(r, inner, 2.25, 0, TOP, A0, A0 + 360 * TOP / PITCH, rail=(True, False))
    deck_r = float(inner(TOP))
    hub = float(inner(TOP)) - 2.25
    rg.deck(r, deck_r, TOP, [(WELL[1], WELL[0] + 360)], hub)
    for a in np.arange(WELL[0] + 6, WELL[1] - 14, 12.0):  # rail round the stairwell
        r.collide((2 * hub * math.tan(math.radians(6)) + 0.1, 1.1, 0.25), pol(hub - 0.13, a, TOP + 0.55), ry(a))
    a = np.linspace(WELL[0], WELL[1] - 14, 15)
    rf.vine(r, rf.SHELL, pol(hub, a, TOP + 1.05), 0.05, 6, rf.BONE)
    for q in a[::2]:
        rf.vine(r, rf.SHELL, pol(hub, q, np.array([TOP, TOP + 1.05])), 0.05, 5, rf.BONE)
    r.collide((0.25, 1.1, deck_r - hub), pol((deck_r + hub) / 2, WELL[0], TOP + 0.55), ry(WELL[0]))
    rf.vine(r, rf.SHELL, pol(np.linspace(hub, deck_r, 4), WELL[0], TOP + 1.05), 0.05, 6, rf.BONE)
    # wind column down the middle, wide ribs of light
    q = np.linspace(0, 1, 90)
    rf.vine(r, "teal", np.column_stack([0 * q, q * (TOP - 0.3), 0 * q]), 0.42 + 0.2 * (2 * q - 1) ** 6, 32, 0.8)
    for s in range(3):
        rf.vine(r, "screen_lit", pol(0.418 + 0.2 * (2 * (0.8 + q * (TOP - 2)) / (TOP - 0.3) - 1) ** 6, 120 * s + q * 500, 0.8 + q * (TOP - 2)), 0.02, 5)
    r.collide((0.9, TOP, 0.9), (0, TOP / 2, 0))
    p.own_mesh("ramp", r)

    p.put("rf_console_weather", pol(1.7, 150, TOP), 150 + 180)
    p.point("term_weather", "terminal", pol(0.5, 150, TOP), 1.6, label="Storm watch")
    p.put("rf_stool", pol(2.6, 95, TOP), 95)
    p.put("rf_bunk", pol(5.7, -75), -75 + 180)
    p.point("bed_1", "bed", pol(4.4, -75), 1.6, label="Sleep")
    p.put("rf_counter", pol(5.4, -128), -128 + 180)
    p.put("rf_screen", pol(3.4, 28), 28 + 180)
    p.point("term_jobs", "terminal", pol(2.4, 28), 1.5, label="Jobs")
    p.put("rf_niches", pol(6.6, -35), -35 + 180)

    for a, r_ in ((55, 17), (100, 15), (-70, 16), (-125, 17)):  # wind vanes and masts
        p.put("rf_whisker", pol(r_, a, -0.6 * rf.DEEP), a, scale=0.6)
    p.put("ex_dish", pol(14, 150), 150, scale=0.8)
    p.collide((0.45, 3.2, 0.45), pol(14, 150, 1.6))
    p.put("rf_gourd", pol(14.5, -30), -30, scale=0.8)
    p.put("rg_beacon", pol(20, 75), 0)
    p.put("rg_lamp", pol(12, 14), 194)
    p.put("pr_crate_white", pol(12.5, -14), 20)

    for y_, e, c in ((3.5, 12, "#FFE2BC"), (9, 11, "#DDEBF2"), (14.5, 9, "#DDEBF2"), (TOP + 3.2, 4, "#FFE2BC")):
        p.light((0.9, y_, 0.9), c, e, 11, shadow=y_ < 4, far=60)
    p.light((-4.6, 3.9, -3.7), "#FFE2BC", 2.4, 7, far=40)  # over the foot of the ramp, which the lamps in the middle leave dark
    p.light(pol(10.6, 14, 4.2), "#FFC98A", 3, 12, far=120)
    p.probe((0, 10, 0), (14, 21, 14), "#A2A69C", 0.8)
    p.spawn("front", pol(14, 0), 0)
    p.spawn("npc_keeper", pol(1.2, 60, TOP), 60)
    p.volume("interior_post", "interior", (0, 11, 0), (15, 22, 15))
    p.view("outside", (34, 7, 46), (-2, 14, 4), 68)
    p.view("inside", pol(5.0, 20, 1.7), (-1, 5.5, -3), 85)
    p.view("lookout", pol(3.1, 200, TOP + 1.7), pol(4, 40, TOP + 1.5), 85)
    return p
