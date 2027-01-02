"""The yard gate: the arch with the town's clock and the shift bell, the clocking-in shed, and the public weigh gate on Yard Road."""
import math

import numpy as np

from ..kit.mesh import catenary, rx, ry, rz, smooth_path
from ..kits.harrow import OLD, YEL, caged_lamp, lattice, step
from .layout import F, GATE, WARM, YARD_ROAD
from .slips import Flat, board, dial, line, room_light, slab, wall

Z = -12.0   # the arch and its fence


def arch(p):
    m = Flat()
    for s in (-1, 1):
        x = s * 8.4
        m.box("brick_dark", (2.0, 1.6, 2.0), (x, 0.8, Z), bevel=0.03, color=0.9)
        m.box("concrete", (2.2, 0.2, 2.2), (x, 1.68, Z), bevel=0.03, color=0.8)
        q = Flat()
        lattice(q, 1.3, 1.7, 7.0, "yellow", YEL, 4, 0.2, 0.1)
        m.merge(q, (x, 0, Z))
        m.collide((2.0, 7, 2.0), (x, 3.5, Z))
        m.beam("yellow", (s * 7.7, 5.2, Z), (s * 5.6, 7.1, Z), 0.24, color=YEL)
        m.beam("yellow", (s * 8.6, 9.2, Z), (s * 1.9, 11.6, Z), 0.3, color=YEL)   # up to the clock
        for k in (0.25, 0.5, 0.75):
            a = np.array([s * (8.6 - 6.7 * k), 9.2 + 2.4 * k, Z])
            m.beam("yellow", a, (a[0], 9.2, Z), 0.14, color=OLD)
        for f in (1, -1):   # the lamps over the letters
            for xx in (2.2, 6.0):
                m.tube("steel_dark", smooth_path([(s * xx, 9.2, Z + f * 0.5), (s * xx, 9.6, Z + f * 0.8), (s * xx, 9.5, Z + f * 1.25)], 3), 0.03, seg=5)
                m.lathe("green", [(0.24, -0.16), (0.2, 0.0), (0.05, 0.1), (0, 0.11)], (s * xx, 9.4, Z + f * 1.27), rx(f * 18), seg=12)
                m.cyl("lamp_warm", 0.16, 0.02, (s * xx, 9.28, Z + f * 1.24), rx(f * 18), seg=10)
    m.box("yellow", (18.6, 0.24, 1.2), (0, 9.15, Z), color=YEL), m.box("yellow", (18.6, 0.24, 1.2), (0, 7.05, Z), color=YEL)
    m.box("black", (18.2, 1.9, 0.7), (0, 8.1, Z), bevel=0)
    for x in (-9.2, 9.2):
        m.box("yellow", (0.24, 1.9, 1.1), (x, 8.1, Z), color=YEL)
    p.collide((18.6, 2.3, 1.2), (0, 8.1, Z))
    for f in (0, 180):
        q = ry(f)
        m.text("sign_ink", "CORRIN YARDS", 1.25, q @ np.array([0, 7.48, 0.35]) + [0, 0, Z], q, depth=0.06, track=0.2, color="#FFD890")
        dial(m, 1.7, q @ np.array([0, 11.4, 0.2]) + [0, 0, Z], q, clock=(5, 52))
    m.cyl("steel_dark", 1.86, 0.5, (0, 11.4, Z - 0.25), rx(90), seg=40)
    m.box("yellow", (2.6, 0.7, 0.8), (0, 9.6, Z), color=OLD)
    # the shift bell in its own little frame, with a chain down to the man at the gate
    for s in (-1, 1):
        m.beam("yellow", (s * 1.0, 12.9, Z), (s * 0.9, 15.4, Z), 0.2, color=YEL)
    m.box("yellow", (2.3, 0.22, 0.3), (0, 15.4, Z), color=YEL)
    for s in (-1, 1):
        m.box("steel_dark", (1.6, 0.08, 1.5), (s * 0.68, 15.85, Z), rz(-s * 24))
    m.lathe("gold_foil", [(0.0, -0.02), (0.78, 0.0), (0.8, 0.06), (0.62, 0.3), (0.5, 0.7), (0.46, 1.05), (0.3, 1.25), (0.1, 1.3), (0, 1.3)], (0, 13.85, Z), seg=24)
    m.rod("steel_dark", (0, 15.1, Z), (0, 15.35, Z), 0.08), m.sphere("steel_dark", 0.14, (0, 13.78, Z), seg=8, rings=6)
    m.beam("steel_dark", (0, 15.2, Z + 0.12), (-1.5, 15.2, Z + 0.12), 0.08)
    m.rod("steel_dark", (-1.5, 15.2, Z + 0.12), (-7.6, 9.2, Z + 0.7), 0.02, seg=4)
    m.rod("steel_dark", (-7.6, 9.2, Z + 0.7), (-7.6, 1.5, Z + 0.95), 0.02, seg=4), m.rod("timber", (-7.6, 1.2, Z + 0.96), (-7.6, 1.5, Z + 0.95), 0.05, seg=8)
    board(m, [("SHIFT BELL", 0.13), ("PULL AND YOU BUY THE TEA", 0.07)], 0.09, (-8.4, 1.15, Z + 1.0), edge=False)
    p.light((-4, 8.9, Z + 2.2), WARM, 5.0, 9, far=200), p.light((4, 8.9, Z + 2.2), WARM, 5.0, 9, far=200)
    p.light((0, 9.0, Z - 2.4), WARM, 4.0, 10, far=200)
    p.light((0, 6.8, Z), WARM, 6.0, 13, far=160)
    for s in (-1, 1):
        caged_lamp(m, (s * 3, 6.93, Z))
        # fence, with a turnstile in the middle of each side
        x0, x1, t = s * 9.4, s * 15.9, s * 12.6
        for a, b in ((9.4, 11.5), (13.7, 15.9)):
            n = round((b - a) / 0.24)
            for i in range(n + 1):
                m.box("steel_dark", (0.05, 2.5, 0.05), (s * (a + (b - a) * i / n), 1.35, Z), bevel=0)
            for y in (0.3, 2.3):
                m.box("yellow", (b - a, 0.1, 0.1), (s * (a + b) / 2, y, Z), bevel=0, color=OLD)
            m.collide((b - a, 2.7, 0.24), (s * (a + b) / 2, 1.35, Z))
        m.box("yellow", (0.2, 2.9, 0.2), (x1, 1.45, Z), color=YEL, solid=True)
        for xx in (11.5, 13.7):
            m.box("yellow", (0.18, 2.7, 1.9), (s * xx, 1.35, Z), color=YEL, solid=True)
        m.box("yellow", (2.4, 0.3, 1.9), (t, 2.65, Z), color=YEL)
        m.rod("steel", (t, 0, Z), (t, 2.5, Z), 0.07, seg=10)
        for k in range(3):
            q = ry(120 * k + 15)
            for i in range(8):
                a = np.array([t, 0.35 + 0.28 * i, Z])
                m.rod("steel_bright", a, a + q @ np.array([0.92, 0, 0]), 0.02, seg=5)
        m.collide((2.2, 2.7, 0.5), (t, 1.35, Z))
        board(m, "LATE? RING FOR SHAME", 0.1, (t, 2.65, Z + 0.95), edge=False) if s < 0 else board(m, "ARCH IS QUICKER", 0.13, (t, 2.65, Z + 0.95), edge=False)
    p.own_mesh("gate_arch", m)


def road(p):
    m = Flat()
    x0, x1, z0, z1 = GATE
    slab(m, x0, x1, YARD_ROAD[2], z1, "apron_dry", 0.7)
    for s in (-1, 1):
        for a, b in ((-43.6, -33), (-23.6, -14)):
            line(m, [(s * 7, a), (s * 7, b)])
    m.text("paint_white", "WORKS ROAD", 0.9, (0, 0.012, -36.5), rx(-90), depth=0, track=0.1, color=0.7)
    # the weigh plate: people and carts cross it, flush with the road
    m.slab("steel_dark", -5.2, 5.2, -0.1, 0.008, -31.4, -25.0, bevel=0)
    for i in range(5):
        for j in range(3):
            m.slab("wall_panel_dark" if (i + j) % 2 else "steel_dark", -5 + 2 * i + 0.02, -3 + 2 * i - 0.02, 0, 0.02, -31.2 + 2 * j + 0.02, -29.2 + 2 * j - 0.02, bevel=0, color=0.85)
    for i in range(18):
        for z in (-31.75, -24.65):
            m.slab("yellow" if i % 2 else "black", -5.4 + 0.6 * i, -4.8 + 0.6 * i, 0, 0.008, z - 0.2, z + 0.2, bevel=0, color=OLD if i % 2 else 1)
    p.own_mesh("gate_road", m, shadow=False)


def weigh_house(p):
    m = Flat()
    x0, x1, z0, z1, top = 10.6, 15.6, -31.0, -25.6, F + 2.9
    m.slab("concrete", x0, x1, -0.2, F - 0.03, z0, z1, bevel=0, color=0.6)
    m.slab("timber_dark", x0, x1, F - 0.03, F, z0, z1, bevel=0)
    p.collide((x1 - x0, 0.5, z1 - z0), ((x0 + x1) / 2, F - 0.25, (z0 + z1) / 2))
    wall(m, (x0, z0), (x0, z1), F, top, [(2.7, 3.2, 1.05, 2.2)], "plate_rust", "timber_pale")      # the window on the plate
    wall(m, (x0, z1), (x1, z1), F, top, [], "plate_rust", "timber_pale")
    wall(m, (x1, z1), (x1, z0), F, top, [], "plate_rust", "timber_pale")
    wall(m, (x1, z0), (x0, z0), F, top, [(2.9, 1.4, 0, 2.3)], "plate_rust", "timber_pale")
    for x in (x0, x1):
        for z in (z0, z1):
            m.box("yellow", (0.36, 3.0, 0.36), (x, F + 1.45, z), color=YEL, solid=True)
    m.slab("steel_dark", x0 - 0.5, x1 + 0.3, top, top + 0.16, z0 - 0.4, z1 + 0.4, solid=True)
    m.slab("timber_pale", x0 + 0.1, x1 - 0.1, top - 0.04, top, z0 + 0.1, z1 - 0.1, bevel=0, color=0.8)
    step(m, 1.8, 0.7, 0.15, (x1 - 2.9, 0, z0 - 0.5))
    board(m, [("HONEST SCALES", 0.52), ("Hale Works Committee", 0.24)], 0.34, ((x0 + x1) / 2, F + 1.75, z1 + 0.19), ink="sign_ink")
    # the public dial on its own post, facing the road, with the same weight for both sides to see
    X, ZD = 9.3, -23.9   # south of the house, so that the clerk sees the plate
    m.box("concrete", (0.9, 0.4, 2.2), (X, 0.2, ZD), bevel=0.03, color=0.75)
    for z in (ZD - 0.8, ZD + 0.8):
        m.box("yellow", (0.24, 2.2, 0.24), (X, 1.4, z), color=YEL)
    m.box("yellow", (0.3, 0.3, 2.0), (X, 1.75, ZD), color=YEL)
    m.collide((0.7, 4.3, 2.4), (X, 2.15, ZD))
    dial(m, 1.25, (X + 0.05, 3.1, ZD), ry(-90), needle=63)
    m.cyl("steel_dark", 1.4, 0.16, (X + 0.05, 3.1, ZD), rz(-90), seg=40)
    board(m, [("TONNES", 0.2)], 0.14, (X - 0.16, 1.36, ZD), ry(-90), edge=False)
    m.box("steel_dark", (0.5, 0.08, 1.4), (X - 0.5, 4.62, ZD), rz(-14))
    m.box("steel_dark", (0.5, 0.06, 0.06), (X - 0.25, 4.55, ZD), bevel=0)
    m.box("lamp_warm", (0.16, 0.03, 0.9), (X - 0.62, 4.54, ZD), rz(-14), bevel=0)
    p.light((X - 1.4, 4.0, ZD), WARM, 3.5, 7, far=120)
    p.point("term_scale", "terminal", (X - 1.1, 0, ZD), 2.0, yaw=-90, label="Public scale")
    # inside: a desk at the window, the test weights everybody may ask to see, and a ledger
    m.slab("timber", x0 + 0.16, x0 + 0.86, F + 0.82, F + 0.88, z0 + 1.1, z1 - 0.9, bevel=0.01)
    for z in (z0 + 1.3, z1 - 1.1):
        m.box("timber_dark", (0.6, 0.82, 0.06), (x0 + 0.5, F + 0.41, z), bevel=0)
    p.collide((0.75, 0.9, 3.5), (x0 + 0.5, F + 0.45, z0 + 2.85))
    m.box("leather", (0.34, 0.05, 0.5), (x0 + 0.5, F + 0.905, -28.0), ry(8)), m.box("paper", (0.3, 0.012, 0.46), (x0 + 0.5, F + 0.936, -28.0), ry(8), bevel=0, color="#E9E0C9")
    m.slab("timber", x1 - 0.6, x1 - 0.14, F + 0.5, F + 0.56, -29.6, -26.4, bevel=0.01)
    for z in (-29.4, -26.6):
        m.box("timber_dark", (0.4, 0.5, 0.06), (x1 - 0.38, F + 0.25, z), bevel=0)
    for i in range(6):
        r = 0.19 - 0.022 * i
        m.lathe("gold_foil", [(0, 0), (r, 0), (r, r * 1.5), (r * 0.4, r * 1.7), (r * 0.4, r * 2.0), (r * 0.6, r * 2.3), (0, r * 2.5)], (x1 - 0.37, F + 0.56, -29.2 + 0.5 * i), seg=14)
    p.collide((0.5, 1.0, 3.2), (x1 - 0.37, F + 0.5, -28))
    board(m, [("TEST WEIGHTS", 0.13), ("Ask to try them. It is your right.", 0.07)], 0.09, (x1 - 0.13, F + 1.75, -28), ry(-90), edge=False)
    room_light(p, m, 13.1, top - 0.04, -28.3, 2.8, 6, 0, 50)
    p.own_mesh("gate_weigh_house", m)
    p.put("cc_stool", (x0 + 1.2, F, -28.0))
    p.volume("interior_gate_1", "interior", (13.1, F + 1.45, -28.3), (4.7, 2.9, 5.1))


def clock_shed(p):
    """Open shed on the west side: everybody's card in the rack, a bench for waiting, and the yard's own tally."""
    m = Flat()
    x0, x1, z0, z1, H = -15.7, -11.8, -32.0, -22.0, 3.0
    wall(m, (x0, z1), (x0, z0), 0, H, [], "wall_panel_dark", "wall_panel_dark", 0.8)
    for z, a, b in ((z0, (x0, z0), (x1, z0)), (z1, (x0, z1), (x1, z1))):
        wall(m, *((b, a) if z == z0 else (a, b)), 0, H, [], "wall_panel_dark", "wall_panel_dark", 0.8)
    m.box("yellow", (0.2, 0.3, 9.8), (x1, H - 0.16, (z0 + z1) / 2), color=YEL)
    for z in (z0, z1):
        m.box("yellow", (0.22, H, 0.22), (x1, H / 2, z), color=YEL, solid=True)
    m.box("steel_dark", (5.0, 0.14, 10.8), (-13.55, H + 0.07, -27))
    p.collide((5.0, 0.2, 10.8), (-13.55, H + 0.1, -27))
    board(m, "CLOCK ON HERE", 0.3, (x1 + 0.12, H - 0.26, -27), ry(90), ink="sign_ink")
    w = x0 + 0.14
    q = ry(90)
    g = np.random.default_rng(6)
    for k, z in enumerate((-29.9, -28.2)):   # two racks of cards, IN and OUT
        m.box("timber", (1.45, 1.35, 0.06), (w + 0.03, 1.55, z), q)
        m.text("paint_white", ("OUT", "IN")[k], 0.14, (w + 0.075, 2.27, z), q, depth=0, track=0.1)
        for i in range(7):
            for j in range(6):
                if g.random() < (0.35, 0.8)[k]:
                    m.box("paper", (0.15, 0.17, 0.006), (w + 0.075, 1.02 + 0.2 * j, z + 0.6 - 0.2 * i), q @ rx(-8), bevel=0, color=("#E9E0C9", "#DCC9A0", "#D9D5C8")[g.integers(3)])
            m.box("timber_dark", (0.012, 1.3, 0.05), (w + 0.075, 1.55, z + 0.7 - 0.2 * i), q, bevel=0)
    m.box("green", (0.5, 0.75, 0.3), (w + 0.15, 1.45, -29.05), q, bevel=0.03)
    dial(m, 0.15, (w + 0.28, 1.62, -29.05), q, clock=(5, 52)), m.box("black", (0.2, 0.03, 0.02), (w + 0.305, 1.28, -29.05), q, bevel=0)
    board(m, [("DAYS SINCE ANYBODY", 0.13), ("GOT HURT", 0.13), ("41", 0.42)], 0.14, (w, 1.75, -25.3), q)
    board(m, [("NOW BUILDING", 0.11), ("HULL 212   FREIGHTER", 0.1), ("HULL 213   DRUDGE", 0.1)], 0.1, (w, 1.75, -23.4), q)
    for z in (-29.6, -24.5):
        caged_lamp(m, (-13.6, H, z))
        p.light((-13.4, H - 0.4, z), WARM, 3.0, 7, far=80)
    m.slab("timber", w + 0.1, w + 0.55, 0.42, 0.48, -26.4, -22.6, bevel=0.01)
    for z in (-26.1, -24.5, -22.9):
        m.box("steel_dark", (0.4, 0.42, 0.06), (w + 0.32, 0.21, z), bevel=0)
    p.collide((0.55, 0.5, 3.8), (w + 0.32, 0.25, -24.5))
    p.own_mesh("gate_clock_shed", m)
    p.put("hp_bucket", (-12.4, 0, -22.7)).put("hp_extinguisher", (-15.2, 0, -31.5))


def add(p):
    road(p)
    arch(p)
    weigh_house(p)
    clock_shed(p)
