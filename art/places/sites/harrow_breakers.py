"""Harrow breakers' yard: a freighter cut open on the slip, a tower crane over it, plate stacks and a shed.

The hull is walkable from the torn bow, along her deck and down a stair at the stern.
"""
import math

import numpy as np

from ..kit.mesh import Mesh, catenary, ry, rx, smooth_path
from ..kit.place import Place
from ..kits.harrow import KIT, OLD, YEL, arrive, ground, landing, lattice, mast_light, rail, rooms, scatter
from ..kits.station import KIT as STATION

Y = 3.0  # deck of the hull
X0, X1 = -32.0, 24.0  # stern and torn bow
WARM = "#FFC98A"
# half cross-section of the ship, from keel to roof: (z, y)
SHAPE = [(2.6, 1.2), (5.4, 2.2), (6.2, 4.4), (6.2, 8.0), (4.6, 10.4), (0.0, 11.0)]


def hull(p):
    m = Mesh()
    g = np.random.default_rng(19)
    ring = SHAPE + [(-z, y) for z, y in SHAPE[-2::-1]]
    n = int((X1 - X0) / 4)
    for i in range(n + 1):  # ribs
        x = X0 + 4 * i
        for (za, ya), (zb, yb) in zip(ring, ring[1:] + ring[:1]):
            m.beam("steel_dark" if i % 3 else "rust", (x, ya, za), (x, yb, zb), 0.34, 0.22)
        m.box("concrete", (1.2, 1.2, 3.0), (x, 0.6, 0), bevel=0.05, color=0.7) if i % 2 == 0 else None
        for s in (-1, 1):
            if i % 3 == 0:
                m.beam("timber", (x, 0, s * 8.6), (x, 5.2, s * 6.3), 0.36)
                p.collide((0.6, 2.4, 1.4), (x, 1.2, s * 8.1))
    for z, y in ring:  # stringers
        m.beam("steel_dark", (X0, y, z), (X1 - 3 * abs(math.sin(z * 3 + y)), y, z), 0.2)
    for i in range(n):  # skin: whole at the stern, stripped toward the bow
        x = X0 + 4 * i + 2
        for k, ((za, ya), (zb, yb)) in enumerate(zip(ring, ring[1:] + ring[:1])):
            keep = 1.12 - 1.25 * i / n + (0.35 if k in (0, 9, 10) else 0)
            for h in range(2):
                if g.random() > keep:
                    continue
                f0, f1 = h / 2, (h + 1) / 2
                a, b = np.array([ya + (yb - ya) * f0, za + (zb - za) * f0]), np.array([ya + (yb - ya) * f1, za + (zb - za) * f1])
                mid, d = (a + b) / 2, b - a
                L = np.linalg.norm(d)
                out = np.array([-d[1], d[0]]) / L
                if out @ (mid - [6, 0]) < 0:
                    out = -out
                c = ("yellow", "yellow", "wall_panel_dark", "rust", "orange_panel")[g.integers(5)]
                R = np.column_stack([[1, 0, 0], [0, out[0], out[1]], np.cross([1, 0, 0], [0, out[0], out[1]])])
                m.box(c, (3.9, 0.1, L - 0.06), (x, mid[0] + out[0] * 0.2, mid[1] + out[1] * 0.2), R, bevel=0, color=0.55 + 0.25 * g.random())
        if i > n * 0.45 and g.random() < 0.7:  # glowing cut lines on the last plates
            s = 1 if g.random() < 0.5 else -1
            m.box("glow_hot", (2.0 + 1.5 * g.random(), 0.05, 0.06), (x, 5.0 + 2 * g.random(), s * 6.42), bevel=0)
    # deck, bulkheads and what is left of her insides
    for s in (-1, 1):
        for i in range(n):
            x = X0 + 4 * i + 2
            p.collide((4, 5.0, 0.4), (x, Y + 2.5, s * 6.2)) if i < n - 4 else None
    m.box("steel_dark", (X1 - X0, 0.2, 9.8), ((X0 + X1) / 2, Y - 0.12, 0), bevel=0, solid=True)
    m.box("grating", (X1 - X0, 0.02, 3), ((X0 + X1) / 2, Y - 0.005, 0), bevel=0)
    for x in (X0 + 0.2, -20, -4):
        for s in (-1, 1):
            m.box("wall_panel_dark", (0.24, 5.4, 5.0), (x, Y + 2.7, s * 3.5), bevel=0, color=0.75, solid=True)
            m.box("yellow", (0.4, 2.6, 0.2), (x, Y + 1.3, s * 0.95), color=YEL)
        m.box("wall_panel_dark", (0.24, 2.8, 2.0), (x, Y + 4.0, 0), bevel=0, color=0.75, solid=True)
        m.box("yellow", (0.4, 0.2, 2.1), (x, Y + 2.65, 0), color=YEL)
    for z, y, r, c in ((-4.3, 8.4, 0.3, "steel"), (-3.6, 8.7, 0.16, "red"), (4.0, 8.5, 0.22, "blue_grey"), (3.4, 8.8, 0.12, "yellow")):
        end = X1 - 18 * g.random()
        m.rod(c, (X0, y, z), (end, y, z), r, seg=10, caps=True)
    for i in range(9):  # torn cables
        x, z = -2 + 24 * g.random(), 5 * (g.random() - 0.5) * 2
        m.tube(("red", "black", "yellow")[i % 3], smooth_path([(x, 10.2, z), (x + 0.3, 9, z), (x - 0.3 * g.random(), 7.6 - g.random(), z + 0.4)]), 0.03, seg=5)
    m.rod("rust", (-30, Y + 1.7, 3.0), (-23, Y + 1.7, 3.0), 1.3, seg=20, caps=True)
    p.collide((7, 3, 2.8), (-26.5, Y + 1.5, 3.0))
    m.box("steel_dark", (3, 1.6, 2), (-14, Y + 0.8, -3.6), bevel=0.05, solid=True)
    # her engine bells still on the stern
    for z in (-3.2, 3.2):
        m.lathe("steel_dark", [(1.0, 0), (1.3, 0.6), (2.0, 2.4), (2.2, 3.2), (2.05, 3.2), (1.0, 0.4)], (X0 - 0.2, 6.4, z), np.array([[0, -1, 0], [1, 0, 0], [0, 0, 1]], float), seg=24)
        p.collide((3.2, 4, 4), (X0 - 1.8, 6.4, z))
    m.text("paint_white", "SL-09", 1.6, (-22, 5.4, 6.46), depth=0.02, track=0.1)
    p.own_mesh("hull", m)
    for x in (-26, -12, 2, 15):
        p.light((x, Y + 5.2, 0), WARM if x < 8 else "#FFB070", 4.0, 11, far=140)
    # ways aboard
    p.put("hw_stair_3", (X1 + 4.2, 0, 0), 90)
    p.put("hx_deck_4", (X0 - 2.0, Y, -0.0))
    for z in (-1.9, 1.9):
        p.put("hx_leg_5", (X0 - 3.8, 0, z), scale=(1, 2.75 / 4.95, 1))
    p.put("hw_stair_3", (X0 - 2.0, 0, 6.2), 0)
    rail(p, X0 - 4, X0 - 4, -2, 2, Y)
    rail(p, X0 - 4, X0, -2, -2, Y)
    rail(p, X0 - 4, X0, 2, 2, Y, [(1.2, 2.8)])
    for s in (-1, 1):
        rail(p, X1 - 16, X1, s * 4.8, s * 4.8, Y)
    rail(p, X1, X1, -4.8, 4.8, Y, [(4.0, 5.6)])
    p.put("hp_toolbox", (6, Y, -2.2), 30).put("hp_extinguisher", (9.4, Y, 3.9)).put("pr_drum", (-8, Y, 4.2)).put("pr_tool_cart_red", (-16.5, Y, 4.2), 180)
    p.volume("cut_deck", "job", (14, Y + 1.5, 0), (10, 3, 8))


def crane(p):
    m = Mesh()
    cx, cz, h = -6.0, -17.0, 34.0
    lattice(m, 2.4, 0.4, h, "yellow", YEL, 14, 0.24, 0.1)
    m.box("concrete", (6, 1.2, 6), (0, 0.4, 0), bevel=0.1)
    m.box("yellow", (3.2, 1.0, 3.2), (0, h + 0.5, 0), color=YEL)
    m.box("yellow", (1.8, 2.2, 2.0), (1.8, h + 1.6, 1.6), color=YEL)
    m.box("window_warm", (1.5, 1.1, 0.05), (1.8, h + 1.9, 2.62), bevel=0)
    b = Mesh()
    lattice(b, 1.6, 0, 38, "yellow", YEL, 16, 0.18, 0.08, 1.0)
    q = ry(-28)
    lay = q @ rx(90)
    m.merge(b, (0, h + 1.4, 0), lay)
    c = Mesh()
    lattice(c, 1.6, 0, 13, "yellow", YEL, 6, 0.18, 0.08)
    m.merge(c, (0, h + 1.4, 0), q @ rx(-90))
    m.box("concrete", (3, 2.6, 2.4), q @ np.array([0, h + 0.6, -11.5]), q, bevel=0.05)
    top = np.array([0, h + 8, 0])
    m.beam("yellow", (0, h + 1, 0), top, 0.4, color=YEL)
    for z in (30, 16, -11):
        m.rod("steel_dark", top, q @ np.array([0, h + 2, z]), 0.05, seg=5)
    e = q @ np.array([0, 0, 22.0])
    m.rod("steel_bright", e + [0, 14.6, 0], e + [0, h + 0.8, 0], 0.05, seg=5)
    m.box("yellow", (0.8, 1.2, 0.8), e + [0, 14, 0], color=YEL)
    for s in (-1, 1):
        m.rod("steel_dark", e + [0, 13.6, 0], e + [s * 1.5, 11.2, 0], 0.04, seg=5)
    m.box("wall_panel_dark", (3.8, 0.12, 2.6), e + [0, 11.0, 0], ry(20) @ rx(8), bevel=0, color=0.8)
    m.sphere("lamp_red", 0.25, top + [0, 0.3, 0], seg=8, rings=4)
    m.collide((2.8, 14, 2.8), (0, 7, 0))
    p.own_mesh("crane", Mesh().merge(m, (cx, 0, cz)))


def yard(p):
    F = 0.5
    t = rooms(p, ["WWW", "WWW", "CCB"], -48, -34, F, {(1, 2, "n"): "hw_wall_open", (1, 2, "e"): ("hw_wall_door", "door_bunk"), (0, 2, "s"): ("hw_wall_door", "door_shed"),
              (2, 0, "e"): "hw_wall_window", (2, 1, "e"): "hw_wall_window", (2, 2, "e"): "hw_wall_window", (0, 0, "w"): "hw_wall_window"},
              {"B": "hw_floor_plate", "C": "hw_floor_walk"}, 4.2)
    t.text("yellow", "BREAKERS", 0.42, (-42.2, F + 3.2, -21.8), depth=0.02, color=YEL, track=0.2)
    t.box("grating", (1.8, 0.25, 0.9), (-46, 0.125, -21.4), bevel=0.01, solid=True)
    p.own_mesh("shed_trim", t)
    p.put("pr_workbench", (-45.2, F, -33.3)).put("pr_workbench", (-40.0, F, -33.3))
    p.point("term_repair", "terminal", (-44.6, F, -32.4), 1.8, label="Repair bench")
    p.put("hp_ingots", (-46.8, F, -28), 90).put("pr_tool_cart_yellow", (-37.0, F, -32.9)).put("hp_ingots", (-41, F, -29.4), 12).put("pr_drum", (-37.2, F, -27.2))
    p.put("hp_bunk", (-38.4, F, -22.8), 180)
    p.point("bed_1", "bed", (-38.4, F, -23.7), 1.4, label="Bunk")
    p.put("hp_job_board_breakers", (-47.75, F, -23.6), 90)
    p.point("term_jobs", "terminal", (-46.8, F, -23.9), 1.6, label="Job board")
    for i, (x, z, w) in enumerate(((36, -6, 10), (36, -10, -8), (41, -8, 84), (12, -16, 4), (17, -16.5, -6), (6, -20, 90), (32, 12, 40), (-22, -14, 0))):
        p.put("hx_plates", (x, 0, z), w)
        if i % 3 == 0:
            p.put("hx_plates", (x, 0.95, z), w + 14, scale=0.9)
    m = Mesh()  # a cut hull ring lying on its side, and scrap piles sorted by nobody
    g = np.random.default_rng(37)
    m.lathe("wall_panel_dark", [(5.2, 0), (5.6, 0), (5.6, 2.8), (5.2, 2.8)], (40, 0, -26), seg=28, arc=290, color=0.7)
    for i in range(12):
        a = ry(290 / 12 * -i)
        m.box("steel_dark", (0.3, 2.9, 0.3), a @ np.array([5.1, 1.45, 0]) + [40, 0, -26], a, bevel=0)
    for k in range(8):
        a = ry(-36 * k - 18)
        m.collide((0.5, 2.8, 3.6), a @ np.array([5.4, 1.4, 0]) + [40, 0, -26], a)
    for cx, cz, r in ((20, -28, 5), (-14, -33, 4.5), (52, 6, 4)):
        for _ in range(110):
            q = r * g.random() ** 0.6
            a = 6.283 * g.random()
            s = np.array([0.3 + 2.0 * g.random() ** 2, 0.08 + 0.3 * g.random() ** 2, 0.3 + 1.0 * g.random()])
            m.box(("rust", "steel_dark", "wall_panel_dark", "yellow", "rust", "orange_panel")[g.integers(6)], s, (cx + q * math.cos(a), (r - q) * 0.55 * g.random() + 0.15, cz + q * math.sin(a)),
                  ry(360 * g.random()) @ rx(70 * (g.random() - 0.5)), bevel=0, color=0.5 + 0.3 * g.random())
        m.collide((r * 1.3, r * 0.45, r * 1.3), (cx, r * 0.2, cz))
    for a, b in (((-6, 33, -17), (-44, 5, -30)), ((-6, 33, -17), (36, 13, 14))):
        m.tube("rubber", catenary(a, b, 3, 12), 0.05, seg=5)
    p.own_mesh("scrap", m)
    p.put("hx_skip", (30, 0, -18), 20).put("hx_skip", (-26, 0, -26), 80).put("hx_cabin", (-20, 0, 14), 0)
    p.put("hp_fuel_pump", (-10, 0, 16.5), 180 - 180)
    p.point("term_fuel", "terminal", (-10, 0, 17.7), 2.0, label="Fuel pump")
    p.put("hx_silo_rust", (-50, 0, -10)).put("hx_silo_white", (-50, 0, -5.5))
    scatter(p, ["hx_rock_a", "hx_rock_b", "hx_rock_c"], [(-54, 20), (-50, 38), (54, -30), (56, 30), (-30, 44)], 3, (0.5, 1.6))
    p.light((-3, 24, -11), "#E8EEFF", 12.0, 26, far=500)
    mast_light(p, 36, 14, (14, 0))
    mast_light(p, -36, 14, (-14, 4))


def build():
    p = Place("harrow_breakers", [STATION, KIT])
    ground(p, "hale", 120, 98, (0, 10), seed=9)
    arrive(p, 14, 12.4)
    landing(p, 8, 37)
    hull(p)
    crane(p)
    yard(p)
    p.volume("interior_shed", "interior", (-42, 2.5, -28), (12, 4, 12))
    p.view("front", (50, 19, 44), (-6, 9, -6), 68)
    p.view("aboard", (21, Y + 1.7, 1.4), (-20, Y + 2.2, -0.6), 80)
    p.view("shed", (-37, 2.2, -26.6), (-47, 1.5, -33), 80)
    return p

