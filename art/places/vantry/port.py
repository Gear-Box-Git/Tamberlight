"""Vantry main pad: a round deck on struts off the canyon wall, with an apron to the street."""
import math

import numpy as np

from ..kit.mesh import Mesh, catenary, rx, ry, rz, smooth_path
from ..kits.canyon import KIT

R = 30.0
APRON_X, APRON_Z = 36.0, 24.0
JOIN = math.degrees(math.asin(APRON_Z / R))  # the rail stops where the apron begins


def deck(p):
    m = Mesh()
    a = np.radians(np.linspace(0, 360, 97)[:-1])
    circle = [(R * math.cos(t), R * math.sin(t)) for t in a]
    m.prism("pad_slab", circle, 1.0, (0, -1.0, 0))
    j = math.radians(JOIN)
    arc = [(R * math.cos(t), R * math.sin(t)) for t in np.linspace(j, -j, 30)]
    m.prism("pad_slab", [(APRON_X, -APRON_Z), (APRON_X, APRON_Z)] + arc, 1.0, (0, -1.0, 0))
    m.lathe("steel_dark", [(R - 0.6, -2.0), (R + 0.15, -2.0), (R + 0.15, -0.05)], seg=96)
    # painted marks, a hair above the slab
    ring = lambda mat, r0, r1, a0=0, a1=360: m.lathe(mat, [(r1, 0.012), (r0, 0.012)], rot=ry(-a0), seg=max(4, int((a1 - a0) / 4)), arc=a1 - a0)
    ring("paint_white", 23.6, 24.0)
    for i in range(12):
        ring("yellow", 12.0, 12.35, i * 30 + 3, i * 30 + 21)
    m.box("yellow", (30, 0.006, 0.3), (-2, 0.012, 0), bevel=0)
    for s in (-1, 1):
        m.box("yellow", (5, 0.006, 0.3), (-16.6, 0.012, s * 1.65), ry(-s * 42), bevel=0)
        m.box("yellow", (0.3, 0.006, 8), (13, 0.012, s * 4), bevel=0)
        m.box("yellow", (0.2, 0.006, APRON_Z * 2 - 1 if s > 0 else 1), (APRON_X - 1.6 if s > 0 else 30.6, 0.012, 0), bevel=0)
    flat = rx(-90) @ rz(-90)
    m.text("paint_white", "1", 5.0, (8.5, 0.008, 0), ry(-90) @ rx(-90), depth=0.006)
    m.text("paint_white", "VANTRY", 1.5, (20.5, 0.008, 0), ry(-90) @ rx(-90), depth=0.006)
    for z in range(-20, 21, 5):  # walkers' crossing dashes to the street
        m.box("paint_white", (0.5, 0.006, 2.2), (33.5, 0.012, z), bevel=0) if abs(z) > 3 else None
    # underside: ring beam, joists and struts back to the cliff
    for z in (-20, -10, 0, 10, 20):
        x0 = -math.sqrt((R - 1.5) ** 2 - z * z)
        m.beam("steel_dark", (x0, -1.7, z), (30, -1.7, z), 0.6, 1.4)
        for f in (0.12, 0.5):
            x = x0 * (1 - f) + 24 * f
            m.beam("rust", (x, -2.2, z), (22, -34 + 14 * f, z * 0.8), 1.1)
            m.box("concrete", (7, 4, 4), (23, -34 + 14 * f, z * 0.8), bevel=0.3)
        m.beam("rust", (x0 * 0.45, -8.5 - 3, z * 0.95), (x0 * 0.45, -2, z), 0.4)
    for x in (-18, -4, 10):
        w = math.sqrt((R - 1.5) ** 2 - x * x) * 0.95
        m.beam("steel_dark", (x, -1.9, -w), (x, -1.9, w), 0.5, 1.0)
    for z in (-20, -10, 0, 10):
        m.beam("rust", (1, -14, z * 0.88), (12, -25, (z + 10) * 0.83), 0.35)
    m.box("concrete", (12, 8, 50), (31, -5.0, 0), bevel=0)
    p.own_mesh("pad_deck", m)
    n = 12
    for i in range(n):
        p.collide((2 * R * math.cos(math.pi / 2 / n), 1.0, 2 * R * math.sin(math.pi / 2 / n) + 0.02), (0, -0.5, 0), ry(180 * i / n))
    p.collide((APRON_X - 16, 1.0, APRON_Z * 2), ((APRON_X + 16) / 2, -0.5, 0))


def rails(p):
    r = R - 0.35
    a0, a1 = JOIN + 1.0, 360 - JOIN - 1.0
    n = round(math.radians(a1 - a0) * r / 3.87)
    for i in range(n):
        a = a0 + (a1 - a0) * (i + 0.5) / n
        t = math.radians(a)
        p.put("pt_rail", (r * math.cos(t), 0, r * math.sin(t)), yaw=-90 - a)
    for s in (-1, 1):
        x0 = math.sqrt(R * R - APRON_Z ** 2) - 0.8
        k = 5
        for i in range(k):
            p.put("pt_rail", (x0 + (APRON_X - x0) * (i + 0.5) / k, 0, s * (APRON_Z - 0.2)), yaw=180 if s > 0 else 0,
                  scale=((APRON_X - x0) / k / 3.87, 1, 1))
        for i in range(6):
            p.put("pt_rail", (APRON_X - 0.2, 0, s * (3.0 + 21.0 * (i + 0.5) / 6)), yaw=-90, scale=(3.5 / 3.87, 1, 1))


def dress(p):
    for i in range(24):
        t = math.radians(15 * i + 7.5)
        p.put("pt_deck_lamp", (24.4 * math.cos(t), 0, 24.4 * math.sin(t)), solid=False)
    for i in range(7):
        p.put("pt_deck_lamp_green", (-15 + 4.5 * i, 0, 0.6), solid=False)
        p.put("pt_deck_lamp_green", (-15 + 4.5 * i, 0, -0.6), solid=False)
    # port office, facing the pad
    p.put("pt_hut", (27.0, 0, 19.5), yaw=-125)
    p.put("pt_fuel_dolly", (-2.0, 0, -26.6), yaw=-6)
    p.point("term_fuel", "terminal", (0.4, 0, -25.0), 2.0, label="Fuel pump")
    p.put("pt_power_cart", (13.5, 0, -22.3), yaw=35)
    p.put("pr_terminal", (31.5, 0, 9.0), yaw=-90)
    p.point("term_port", "terminal", (30.7, 0, 9.0), 1.6, label="Port office")
    hose = Mesh()
    hose.tube("plastic_orange", smooth_path([(12.7, 0.6, -21.6), (11.8, 0.06, -20.6), (10.5, 0.05, -18.5), (12.2, 0.05, -16.4), (10.6, 0.05, -14.2)]), 0.05)
    hose.tube("rubber", smooth_path([(0.6, 1.5, -25.8), (0.5, 0.5, -25.0), (1.6, 0.07, -24.2), (4.0, 0.07, -24.6), (6.2, 0.07, -23.2), (7.6, 0.07, -23.8)]), 0.07)
    p.own_mesh("pad_hoses", hose)
    for x, z in ((9.5, -23.5), (16.2, -20.6), (-6.4, -24.6), (3.2, -22.6), (18, 18.5)):
        p.put("pr_cone", (x, 0, z), yaw=x * 31)
    for c, x, y, z, w in (("green", -13.5, 0, -23.4, 10), ("orange", -11.6, 0, -24.6, -14), ("white", -13.4, 1.25, -23.4, 16),
                          ("teal", 21.5, 0, 21.4, 6), ("orange", 23.0, 0, 22.2, -8), ("green", 33.2, 0, -21.6, 3), ("white", 33.2, 1.25, -21.6, 9), ("orange", 31.7, 0, -22.0, -6)):
        p.put(f"pr_crate_{c}", (x, y, z), yaw=w)
    # the street mouth: board overhead, stalls either side
    p.put("pt_board", (32.6, 0, 0), yaw=90, scale=1.0)
    for i, (z, c) in enumerate(((-9.5, "#A8402E"), (-14.2, "#2F5A44"), (-18.4, "#C2723A"), (13.6, "#D8D2C6"))):
        p.put("pt_stall_a" if i % 2 else "pt_stall_b", (33.4, 0, z), yaw=-90, tint=c)
    for x, z in ((25.5, -21.5), (34.8, -7.2), (34.8, 7.4), (22.0, 23.0)):
        p.put("pt_mast", (x, 0, z), yaw=-90 if abs(z) < 10 else (0 if z < 0 else 180))
    for z in (-6.6, 6.6):
        p.light((33.0, 7.5, z), "#FFC98A", 2.0, 14, far=250)
    p.light((24.8, 3.0, 17.5), "#FFC98A", 1.2, 8, far=120)
    for z in (-5.5, 5.0):
        p.put("pr_bench", (28.5, 0, z), yaw=-90)
    for z in (17.0, -23.0):
        p.put("pr_drum", (34.6, 0, z))


def people_and_use(p):
    p.volume("pad_1", "pad", (0, 15, 0), (48, 30, 48))
    p.spawn("arrive_1", (29.0, 0, 1.5), yaw=90)
    for i, z in enumerate((-1.5, 3.0, -3.0)):
        p.spawn(f"arrive_{i + 2}", (29.0, 0, z), yaw=90)
    p.spawn("pad_1", (0, 0, 0), yaw=90)
    for i, (x, z, w) in enumerate(((31.8, -14.2, -90), (24.2, 15.0, 60), (11.0, -23.4, 40), (30.2, 11.5, 90))):
        p.spawn(f"npc_port_{i + 1}", (x, 0, z), w)


def ship_box(p):
    """Grey-box Tern for judging scale in pictures; hidden once the real ship is parked there."""
    m = Mesh()
    side = [(-20, 1.6), (-16, 1.2), (14, 1.2), (20, 3.0), (17, 5.0), (12.5, 5.7), (11.5, 7.2), (6.5, 7.2), (5, 6.7), (-13, 6.7), (-20, 5.6)]
    m.prism("white", [(-x, z) for x, z in side], 5.5, (0, 0, 2.75), np.array([[1, 0, 0], [0, 0, 1], [0, -1, 0]], float))
    m.prism("steel_dark", [(-12, -1), (14, -11.5), (19, -11.5), (19, 11.5), (14, 11.5), (-12, 1)], 0.5, (0, 1.5, 0))
    m.box("green", (30, 0.8, 5.6), (2, 4.2, 0), bevel=0)
    m.box("glass_dark", (4.6, 1.2, 5.6), (-9, 6.5, 0), bevel=0)
    for s in (-1, 1):
        m.box("white", (5, 3.4, 0.3), (17.5, 8.2, s * 2.6), rz(-18))
    p.own_mesh("tern_box", m, group="standin_ship", solid=False)


def add(p):
    if KIT not in p.kits:
        p.kits.append(KIT)
    people_and_use(p)
    deck(p)
    rails(p)
    dress(p)
    ship_box(p)
    p.view("pad", (-16, 13.5, -43), (-5, -0.5, 6), 62)
