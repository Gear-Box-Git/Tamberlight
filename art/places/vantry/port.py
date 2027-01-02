"""Vantry main pad: a round deck on struts off the canyon wall, with an apron to the street."""
import math

import numpy as np

from ..kit.mesh import Mesh, catenary, rx, ry, rz, smooth_path
from ..kits.canyon import KIT
from ..kits.station import stairs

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
    m.box("yellow", (30, 0.006, 0.3), (-2, 0.017, 0), bevel=0)
    for s in (-1, 1):
        m.box("yellow", (5, 0.006, 0.3), (-16.6, 0.012, s * 1.65), ry(-s * 42), bevel=0)
        m.box("yellow", (0.3, 0.006, 8), (13, 0.012, s * 4), bevel=0)
        m.box("yellow", (0.2, 0.006, APRON_Z * 2 - 1 if s > 0 else 1), (APRON_X - 1.6 if s > 0 else 30.6, 0.012, 0), bevel=0)
    flat = rx(-90) @ rz(-90)
    m.text("paint_white", "1", 5.0, (8.5, 0.02, 0), ry(-90) @ rx(-90), depth=0.006)
    m.text("paint_white", "VANTRY", 1.5, (20.5, 0.02, 0), ry(-90) @ rx(-90), depth=0.006)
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
            if i == 1:  # way through to the side pads
                continue
            p.put("pt_rail", (x0 + (APRON_X - x0) * (i + 0.5) / k, 0, s * (APRON_Z - 0.2)), yaw=180 if s > 0 else 0,
                  scale=((APRON_X - x0) / k / 3.87, 1, 1))
        for i in range(6):
            p.put("pt_rail", (APRON_X - 0.2, 0, s * (3.0 + 21.0 * (i + 0.5) / 6)), yaw=-90, scale=(3.5 / 3.87, 1, 1))


def flood(p, at, to):
    """Light thrown across a pad from the head of a mast."""
    at, to = np.array(at, float), np.array(to, float)
    aim = to - at
    p.light(at, "#FFDCAE", 18.0, 48, spot=62, aim=aim / np.linalg.norm(aim), far=400)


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
    p.put("pr_terminal_port", (31.5, 0, 9.0), yaw=-90)
    p.point("term_port", "terminal", (30.7, 0, 9.0), 1.6, label="Port office")
    hose = Mesh()
    hose.tube("plastic_orange", smooth_path([(13.62, 0.05, -21.49), (12.9, 0.05, -21.1), (11.8, 0.05, -20.4), (10.5, 0.05, -18.5), (12.2, 0.05, -16.4), (10.6, 0.05, -14.2)]), 0.05)
    hose.tube("rubber", smooth_path([(0.6, 1.5, -25.8), (0.5, 0.5, -25.0), (1.6, 0.07, -24.2), (4.0, 0.07, -24.6), (6.2, 0.07, -23.2), (7.6, 0.07, -23.8)]), 0.07)
    # ground gear for the ship on pad 1, on its boarding side. Solid things stay 18 m from the middle line
    # or more: a Tern reaches 11.5 m to each side, so a rough landing still misses them.
    p.put("pt_fuel_dolly", (15.0, 0, -19.6), yaw=172)
    p.put("pt_power_cart", (0.5, 0, -18.8), yaw=-12)
    for c, x, y, w in (("green", 5.6, 0, 8), ("orange", 7.2, 0, -14), ("white", 6.0, 1.25, 20)):
        p.put(f"pr_crate_{c}", (x, y, -18.9), yaw=w)
    hose.tube("plastic_orange", smooth_path([(-0.01, 0.05, -18.16), (-1.0, 0.05, -17.7), (-2.6, 0.05, -17.3), (-4.4, 0.05, -16.2), (-5.0, 0.05, -13.6), (-3.2, 0.05, -11.2),
                                             (-3.6, 0.05, -7.4), (-4.4, 0.05, -4.6)]), 0.05)
    hose.tube("rubber", smooth_path([(12.0, 1.2, -19.0), (10.8, 0.3, -18.2), (10.0, 0.07, -16.8), (11.4, 0.07, -13.6), (9.6, 0.07, -10.4), (10.2, 0.07, -5.0)]), 0.07)
    for x, z in ((-1.8, -15.6), (-8.5, -15.8), (2.6, -17.0), (11.8, -16.2)):
        p.put("pr_cone", (x, 0, z), yaw=x * 47, solid=False)
    for x, z in ((9.5, -23.5), (16.2, -20.6), (-6.4, -24.6), (3.2, -22.6), (18, 18.5)):
        p.put("pr_cone", (x, 0, z), yaw=x * 31)
    for x, z, dx, dz in ((13.62, -21.49, -0.14, 0.08), (-0.01, -18.16, -0.14, 0.07), (10.6, -14.2, -0.1, 0.12), (-4.4, -4.6, -0.05, 0.15)):  # joined to the cable that each power cart carries, and the plug for the ship
        hose.rod("rubber", (x - dx, 0.065, z - dz), (x + dx, 0.065, z + dz), 0.064, 12, True)
    p.own_mesh("pad_hoses", hose)
    for c, x, y, z, w in (("green", -13.5, 0, -23.4, 10), ("orange", -11.6, 0, -24.6, -14), ("white", -13.4, 1.25, -23.4, 16),
                          ("teal", 31.5, 0, 21.4, 6), ("orange", 33.2, 0, 22.2, -8), ("green", 33.2, 0, -21.6, 3), ("white", 33.2, 1.25, -21.6, 9), ("orange", 31.7, 0, -22.0, -6)):
        p.put(f"pr_crate_{c}", (x, y, z), yaw=w)
    # the street mouth: board overhead, stalls either side
    p.put("pt_board", (32.6, 0, 0), yaw=90, scale=1.0)
    for z, k in ((-9.5, "fruit"), (-14.2, "veg"), (-18.4, "bread"), (13.6, "wares")):
        p.put(f"pt_stall_{k}", (33.4, 0, z), yaw=-90)
    for x, z in ((25.5, -21.5), (34.8, -7.2), (34.8, 7.4), (28.0, 23.2)):
        p.put("pt_mast", (x, 0, z), yaw=-90 if abs(z) < 10 else (0 if z < 0 else 180))
        if abs(z) > 10:
            flood(p, (x, 7.7, z), (0, 0, 0))
    for z in (-6.6, 6.6):
        p.light((33.0, 7.5, z), "#FFC98A", 2.0, 14, far=250)
    p.light((24.8, 3.0, 17.5), "#FFC98A", 1.2, 8, far=120)
    p.light((27.0, 2.2, 19.5), "#FFC98A", 1.6, 4.0, far=70)  # inside the port office
    for z in (-5.5, 5.0):
        p.put("pr_bench", (28.5, 0, z), yaw=-90)
    for z in (17.0, -23.0):
        p.put("pr_drum", (34.6, 0, z))


SIDE_R, SIDE_X, SIDE_Z = 26.0, 2.0, 78.0
FAR_Z = SIDE_Z + 64.0
WALK_X0 = math.sqrt(R * R - APRON_Z ** 2) - 0.8
WALK = (WALK_X0 + (APRON_X - WALK_X0) / 5, WALK_X0 + (APRON_X - WALK_X0) * 2 / 5)  # x range of the walkways


def way_in():
    """The stretch of pad 2's walkway, as (z, z), whose outer rail is left out for the path to the cutting."""
    e, q = SIDE_Z - (math.sqrt((SIDE_R - 0.35) ** 2 - (WALK[1] - SIDE_X) ** 2) - 0.6), 11
    return tuple(APRON_Z + (e - APRON_Z) * i / q for i in (7, 8))


def hall_way():
    """The same stretch of pad 3's walkway, as (z, z) from south to north: the way to the ship hall (sites/vantry_hall.py)."""
    return (-(APRON_Z + (_walk_end() - APRON_Z) * 9 / 11), -(APRON_Z + (_walk_end() - APRON_Z) * 7 / 11))


def _walk_end():
    return SIDE_Z - (math.sqrt((SIDE_R - 0.35) ** 2 - (WALK[1] - SIDE_X) ** 2) - 0.6)


STEPS = 2  # which stretch of the walkways to pads 2 and 3 has steps to the ground


def service_steps(p, z, wide):
    """Steps from a walkway to the ground behind the port, 2.8 m down, for whoever climbs over a rail. `wide` is the
    stretch of rail they replace; short rails close the rest of it."""
    x, rise, run, w = WALK[1], 2.78, 3.9, 1.3
    m = Mesh()
    m.merge(stairs(Mesh(), rise, run, w, nose=0.009), (x + run, -rise, z), ry(90))
    m.box("concrete", (2.0, 1.0, 2.2), (x + run + 0.95, -rise - 0.5, z), solid=True)
    m.box("steel_dark", (0.12, 0.06, w + 0.1), (x, -0.03, z), bevel=0)
    for s in (-1, 1):
        m.beam("rust", (x + 1.6, -1.35, z + s * w / 2), (x + 0.2, -3.6, z + s * w / 2), 0.14)
    m.box("yellow", (0.03, 0.26, 1.0), (x - 0.2, 1.5, z - w / 2 - 0.62), bevel=0.005)
    m.text("black", "SERVICE STEPS", 0.09, (x - 0.217, 1.47, z - w / 2 - 0.62), ry(-90))
    p.own_mesh(f"service_steps_{'n' if z > 0 else 's'}", m, far=250)
    side = (wide - w) / 2 - 0.06
    for s in (-1, 1):
        p.put("pt_rail", (WALK[1] - 0.15, 0, z + s * (wide - side) / 2), yaw=-90, scale=(side / 3.87, 1, 1))


def side_pads(p):
    """Pads 2 (north), 3 (south) and 4 (past pad 2), smaller than the main one and reached by railed walkways.
    Four, because one server holds four players and all of them must be able to land at once."""
    wx, ww = sum(WALK) / 2, WALK[1] - WALK[0]
    for num, s, cz in ((2, 1, SIDE_Z), (3, -1, SIDE_Z), (4, 1, FAR_Z)):
        c = np.array([SIDE_X, 0, s * cz])
        m = Mesh()
        a = np.radians(np.linspace(0, 360, 81)[:-1])
        m.prism("pad_slab", [(SIDE_R * math.cos(t), SIDE_R * math.sin(t)) for t in a], 1.0, c - (0, 1, 0))
        m.lathe("steel_dark", [(SIDE_R - 0.6, -1.9), (SIDE_R + 0.15, -1.9), (SIDE_R + 0.15, -0.05)], c, seg=80)
        m.lathe("paint_white", [(22.4, 0.012), (22.0, 0.012)], c, seg=80)
        m.box("yellow", (28, 0.006, 0.3), c + (-2, 0.017, 0), bevel=0)
        for q in (-1, 1):
            m.box("yellow", (5, 0.006, 0.3), c + (-14.6, 0.012, q * 1.65), ry(-q * 42), bevel=0)
        m.text("paint_white", str(num), 5.0, c + (8.5, 0.008, 0), ry(-90) @ rx(-90), depth=0.006)
        for z in (-16, -5, 5, 16):
            x0 = -math.sqrt((SIDE_R - 1.5) ** 2 - z * z)
            m.beam("steel_dark", c + (x0, -1.6, z), c + (22, -1.6, z), 0.55, 1.2)
            for f in (0.15, 0.55):
                m.beam("rust", c + (x0 * (1 - f) + 20 * f, -2, z), c + (21, -30 + 14 * f, z * 0.8), 1.0)
        # walkway deck, from the apron edge (or pad 2's far side) to where the round deck covers its full width
        reach = math.sqrt(SIDE_R ** 2 - (WALK[1] - SIDE_X) ** 2) - 0.4
        z0, z1 = APRON_Z if num < 4 else SIDE_Z + reach, cz - reach
        zm, L = s * (z0 + z1) / 2, z1 - z0
        # the grating stops at the round edge of each deck, so the two never lie in the same place
        rim = [(x, math.sqrt(SIDE_R ** 2 - (x - SIDE_X) ** 2)) for x in np.linspace(*WALK, 13)]
        near = [(x, s * (z0 if num < 4 else SIDE_Z + h)) for x, h in rim]
        m.prism("grating", near + [(x, s * (cz - h)) for x, h in rim[::-1]], 0.04, (0, -0.04, 0))
        for x in WALK:
            m.box("steel_dark", (0.25, 0.6, L), (x, -0.32, zm), bevel=0)
        for i in range(round(L / 4) + 1):
            z = s * (z0 + L * i / round(L / 4))
            m.box("steel_dark", (ww, 0.25, 0.2), (wx, -0.2, z), bevel=0)
            if i % 3 == 1:
                m.beam("rust", (wx, -0.6, z), (28.5, -11, z), 0.5)
        p.own_mesh(f"side_pad_{num}", m)
        p.collide((ww, 0.5, L + 0.2), (wx, -0.25, zm))
        n = 12
        for i in range(n):
            p.collide((2 * SIDE_R * math.cos(math.pi / 2 / n), 1.0, 2 * SIDE_R * math.sin(math.pi / 2 / n) + 0.02), c - (0, 0.5, 0), ry(180 * i / n))
        r = SIDE_R - 0.35
        k = round(2 * math.pi * r / 3.87)
        # line one rail joint up with each side of the walkway by leaving out every rail that crosses it
        for i in range(k):
            t = 2 * math.pi * (i + 0.5) / k
            x, z = c[0] + r * math.cos(t), c[2] + r * math.sin(t)
            if abs(x - wx) < ww / 2 + 1.0 and (s * z < cz or num == 2):
                continue
            p.put("pt_rail", (x, 0, z), yaw=-90 - math.degrees(t))
        for x in WALK:  # walkway rails run on over the deck to close the corners
            edge = math.sqrt(max(r * r - (x - SIDE_X) ** 2, 0)) - (1.6 if x == WALK[0] else 0.6)
            e, b = cz - edge, z0 if num < 4 else SIDE_Z + edge
            q = round((e - b) / 3.87)
            for i in range(q):
                if num == 2 and x == WALK[1] and i == 7:  # way_in()
                    assert q == 11
                    continue
                if num == 3 and x == WALK[1] and i in (7, 8):  # hall_way()
                    assert q == 11
                    continue
                if num < 4 and x == WALK[1] and i == STEPS:
                    service_steps(p, s * (b + (e - b) * (i + 0.5) / q), (e - b) / q)
                    continue
                p.put("pt_rail", (x + (0.15 if x == WALK[0] else -0.15), 0, s * (b + (e - b) * (i + 0.5) / q)), yaw=90 if x == WALK[0] else -90,
                      scale=((e - b) / q / 3.87, 1, 1))
        for i in range(20):
            t = math.radians(18 * i + 9)
            p.put("pt_deck_lamp", c + (22.8 * math.cos(t), 0, 22.8 * math.sin(t)), solid=False)
        for q in (-1, 1):  # two masts on the wall's side, out of the way of ships
            if q < 0 and abs(c[2] - 78) < 1:  # the tram turns back there
                continue
            x, z = 24.3 * math.cos(math.radians(24)), 24.3 * math.sin(math.radians(24)) * q
            p.put("pt_mast", c + (x, 0, z), yaw=-90)
            flood(p, c + (x - 0.9, 7.7, z), c)
        p.put("pt_fuel_dolly", c + (6, 0, s * 22.4), yaw=4 if s > 0 else 184)
        p.point(f"term_fuel_{num}", "terminal", c + (3.0, 0, s * 20.8), 2.0, label="Fuel pump")
        p.put("pr_cone", c + (11, 0, s * 19.5), yaw=20)
        p.volume(f"pad_{num}", "pad", c + (0, 15, 0), (44, 30, 44))
        p.spawn(f"pad_{num}", c, yaw=90)


def people_and_use(p):
    p.volume("pad_1", "pad", (0, 15, 0), (48, 30, 48))
    p.spawn("arrive_1", (29.0, 0, 1.5), yaw=90)
    for i, z in enumerate((-1.5, 3.0, -3.0)):
        p.spawn(f"arrive_{i + 2}", (29.0, 0, z), yaw=90)
    p.spawn("pad_1", (0, 0, 0), yaw=90)
    for i, (x, z, w) in enumerate(((31.8, -14.2, -90), (24.2, 15.0, 60), (11.0, -23.4, 40), (30.2, 11.5, 90), (0.0, -16.9, 0), (-6.6, -17.2, 20))):
        p.spawn(f"npc_port_{i + 1}", (x, 0, z), w)


def residents(p):
    """People on the pads and at the street mouth. Nobody goes nearer than 15 m to the middle line of pad 1."""
    p.resident((0.2, 0, -16.8, 14, 180), (-5.2, 0, -17.0, 9, 170), body="m", wear="dray", dye="#D8A24A")
    p.resident((11.6, 0, -17.4, 20, 190), (4.4, 0, -16.9, 8, 0), body="f", dye="#C9CDD0")
    p.resident((31.6, 0, -11.6, 16, 180), (30.4, 0, -8, 0, 0), (30.4, 0, 6, 0, 0), (29.6, 0, 11.4, 12, 200), body="f2", dye="#5E6B72")
    p.resident((30.0, 0, -17.2, 22, -90), (26.4, 0, -10.5, 9, 90), body="m2", dye="#A9B7A4")
    p.resident((29.2, 0, 1.2, 25, 60), body="f", wear="dray", dye="#8FA6B8")
    p.resident((28.2, 0, 0.6, 25, -120), body="m", dye="#6B5442")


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
    residents(p)
    deck(p)
    rails(p)
    side_pads(p)
    dress(p)
    ship_box(p)
    p.view("pads", (-75, 55, -150), (10, 0, 10), 66)
    p.view("far_pad", (-45, 24, 190), (8, -2, 118), 66)
    p.view("pad", (-16, 13.5, -43), (-5, -0.5, 6), 62)
