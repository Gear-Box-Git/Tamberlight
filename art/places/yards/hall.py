"""The ship hall on the square: where people arrive, call one of their ships and take a lift to the hangar it stands in.

A plate shed with the big door to the square in the north and a smaller one to the pads in the south. Lifts along the west side, ship desks along
the east. What the code looks for is listed in docs/HANGARS.md. The yard built it out of a ship's plates, and left the marks on them.
"""
import math

import numpy as np

from ..kit.mesh import Mesh, rx, ry
from ..kits import array, concourse as cc
from ..kits.harrow import OLD, YEL
from .layout import F, SODIUM
from .slips import board, dial, room_light, slab, wall
from .market import mug, sack, stool
from .south import bench, counter, notice, till
from .street_walls import banner, gable, plant_pot, roof

X0, X1, Z0, Z1 = -22.0, 22.0, 11.0, 39.0       # the middles of the outer walls
ZC, EAVES, RIDGE = (Z0 + Z1) / 2, F + 7.0, F + 11.5
BIG, SOUTH = (0.0, 8.0, 5.0), (12.0, 3.2, 3.0)  # doorways: middle x, width, height
DESKS = [14.6 + 2.9 * i for i in range(8)]


def shell(p):
    m = Mesh()
    m.slab("concrete", X0, X1, -0.6, F - 0.02, Z0 - 1.4, Z1 + 1.4, bevel=0, color=0.7)
    lx = X0 + 0.25 + array.DEEP          # the cars of the lifts bring their own floor
    for x0, x1, z0, z1 in ((lx, X1 - 0.1, Z0 - 0.1, Z1 + 0.1), (X0 + 0.1, lx, Z0 - 0.1, 15.9), (X0 + 0.1, lx, 34.1, Z1 + 0.1)):
        m.slab("terrazzo", x0, x1, F - 0.02, F, z0, z1, bevel=0, color=0.75, skip="-y")
    for (x, w, top), z in ((BIG, Z0), (SOUTH, Z1)):     # one sill over each doorway, where the wall's two sides meet
        m.box("steel_dark", (w, 0.03, 0.44), (x, F + top - 0.012, z), bevel=0)
    for z in (Z0 - 1.37, Z1 + 1.37):
        m.slab("yellow", X0, X1, F - 0.12, F - 0.012, z - 0.04, z + 0.04, bevel=0, color=OLD)
    m.collide((X1 - X0, 0.9, Z1 - Z0 + 2.8), ((X0 + X1) / 2, F - 0.45, ZC))
    for x in np.arange(X0 + 5.5, X1, 5.5):
        m.box("steel_dark", (0.05, 0.004, Z1 - Z0 - 0.3), (x, F + 0.002, ZC), bevel=0)
    for z in (16.6, 33.0):   # the ways across: yellow lines worn by boots
        m.box("yellow", (X1 - X0 - 9, 0.004, 0.12), (1.5, F + 0.004, z), bevel=0, color=OLD)
    p.own_mesh("hall_floor", m, indoors=True)

    m = Mesh()
    h = EAVES - F
    glaze = lambda skip: [(x, 2.6, 3.4, 5.2) for x in np.arange(3.3, 44, 5.34) if all(abs(x - c) > w / 2 + 1.5 for c, w in skip)]
    wall(m, (X1, Z0), (X0, Z0), F, EAVES, [(22.0 - BIG[0], BIG[1], 0, BIG[2]), *glaze([(22.0, 8.0)])], band="green")
    wall(m, (X0, Z1), (X1, Z1), F, EAVES, [(22.0 + SOUTH[0], SOUTH[1], 0, SOUTH[2]), *glaze([(22.0 + SOUTH[0], SOUTH[1])])], band="green")
    wall(m, (X1, Z1), (X1, Z0), F, EAVES, band="green")
    wall(m, (X0, Z0), (X0, Z1), F, EAVES, band="green")
    for x in (X0, X1):
        gable(m, Z0, Z1, x, EAVES, RIDGE, "z", "plate_rust", 0.7, 0.24)
        for z in (Z0, Z1):
            m.box("yellow", (0.5, h + 0.1, 0.5), (x, F + h / 2, z), bevel=0.02, color=YEL)
    for a, b, low in ((-22.5, 22.5, Z0 - 0.9), (-22.5, 22.5, Z1 + 0.9)):
        drop = (RIDGE - EAVES) / (ZC - Z0) * 0.9
        roof(m, a, b, (low, EAVES - drop + 0.16), (ZC, RIDGE + 0.16), patches=(3, 11, 12, 29, 38))
    m.box("steel_dark", (45.1, 0.14, 0.7), (0, RIDGE + 0.27, ZC), bevel=0.02)
    for x in (-13.0, 0.0, 13.0):   # vents on the ridge
        m.box("wall_panel_dark", (3.2, 1.0, 1.5), (x, RIDGE + 0.6, ZC), bevel=0.04, color=0.7)
        m.box("steel_dark", (3.6, 0.12, 2.0), (x, RIDGE + 1.16, ZC), bevel=0.02)
        for s in (-1, 1):
            for k in range(4):
                m.box("black", (2.8, 0.07, 0.03), (x, RIDGE + 0.45 + 0.15 * k, ZC + s * 0.76), bevel=0)
    # the frames that carry the roof
    for i in range(7):
        x = X0 + 3.67 + 6.11 * i
        for s, z in ((1, Z0 + 0.35), (-1, Z1 - 0.35)):
            if abs(x - BIG[0]) > 4.3 or s < 0:
                if abs(x - SOUTH[0]) > 2.0 or s > 0:
                    m.box("yellow", (0.34, h - 0.3, 0.42), (x, F + (h - 0.3) / 2, z), bevel=0.015, color=YEL)
                    m.box("steel_dark", (0.5, 0.3, 0.56), (x, F + 0.15, z), bevel=0.01)
                    m.collide((0.36, h, 0.46), (x, F + h / 2, z))
            m.beam("yellow", (x, EAVES - 0.25, z), (x, RIDGE - 0.3, ZC), 0.3, color=YEL)
            m.beam("yellow", (x, EAVES - 1.9, z), (x, EAVES + 0.75, z + s * 3.2), 0.16, color=OLD)
        m.beam("yellow", (x, EAVES - 0.2, Z0 + 0.3), (x, EAVES - 0.2, Z1 - 0.3), 0.16, color=OLD)
        m.beam("yellow", (x, EAVES - 0.2, ZC), (x, RIDGE - 0.4, ZC), 0.14, color=OLD)
        for s in (-1, 1):
            m.beam("yellow", (x, EAVES - 0.2, ZC + s * 6.5), (x, RIDGE - 2.5, ZC + s * 6.5), 0.1, color=OLD)
            m.beam("yellow", (x, EAVES - 0.2, ZC), (x, RIDGE - 2.5, ZC + s * 6.5), 0.1, color=OLD)
    for s in (-1, 1):   # purlins
        for k in (0.33, 0.66):
            z = ZC + s * 14 * (1 - k)
            m.box("steel_dark", (X1 - X0 - 0.3, 0.14, 0.1), (0, EAVES + (RIDGE - EAVES) * k - 0.14, z), bevel=0)
    p.own_mesh("hall_shell", m, indoors=True)


def front(p):
    """What the square sees: the name over the door, a canopy, lamps and the clock inside."""
    m = Mesh()
    board(m, [("SHIP HALL", 0.95)], 0.5, (0, F + 6.15, Z0 - 0.2), ry(180), ink="yellow")
    m.box("steel_dark", (11.0, 0.14, 1.5), (0, F + 5.28, Z0 - 0.85), rx(-5), bevel=0.01, solid=True)
    for s in (-1, 1):
        m.beam("yellow", (s * 5.1, F + 4.3, Z0 - 0.14), (s * 5.1, F + 5.2, Z0 - 1.35), 0.1, color=YEL)
        m.box("lamp_warm", (2.4, 0.04, 0.14), (s * 2.3, F + 5.17, Z0 - 0.9), bevel=0)
        p.light((s * 2.3, F + 4.7, Z0 - 1.1), SODIUM, 5.0, 11, far=220)
        bench(m, (s * 8.6, F, Z0 - 0.65), 180, 2.4, mended=s > 0)
    board(m, [("TO THE PADS", 0.3)], 0.22, (SOUTH[0], F + 3.6, Z1 - 0.2), ry(180))
    board(m, [("SHIP HALL", 0.6)], 0.34, (SOUTH[0], F + 3.95, Z1 + 0.2), ink="yellow")
    m.box("lamp_warm", (1.6, 0.06, 0.16), (SOUTH[0], F + 3.3, Z1 + 0.28), bevel=0)
    p.light((SOUTH[0], F + 3.0, Z1 + 1.4), SODIUM, 4.5, 10, far=220)
    p.own_mesh("hall_front", m)


def fill(p):
    array.lifts(p, (X0 + 0.25 + array.DEEP, F, 25.0), 90, n=6)
    for n, z in enumerate(DESKS, 1):
        array.desk(p, n, (X1 - 0.14, F, z), -90)
    m = Mesh()
    lx = X0 + 0.25 + array.DEEP
    for z in (15.9, 34.1):   # closes the ends of the lifts' house up to the walls, and its top
        m.slab("plate_rust", X0 + 0.12, lx, F, F + array.TALL + 0.3, z - 0.1, z + 0.1, bevel=0, color=0.7, solid=True)
    board(m, [("LIFTS TO THE HANGARS", 0.44)], 0.34, (lx - 0.16, F + 3.62, 25.0), ry(90), ink="yellow")
    for z in (22.0, 28.0):
        m.box("steel_dark", (0.1, 0.5, 0.1), (lx - 0.2, F + 3.2, z), bevel=0)
    board(m, [("CALL YOUR SHIP", 0.44)], 0.34, (X1 - 0.13, F + 3.5, 24.8), ry(-90), ink="yellow")
    # where everything is, on the wall beside the big door
    board(m, [("WHERE YOU LAND", 0.26), ("Pads 1 to 3   any ship up to 55 m", 0.15), ("Long berth 4   the big freighters", 0.15),
              ("Hangars 5 to 8   medium ships", 0.15), ("Hangars 9 to 14   small ships", 0.15), ("Any lift goes to your own hangar.", 0.13)],
          0.2, (8.6, F + 2.25, Z0 + 0.16), w=5.0)
    board(m, [("ON THE STREET", 0.26), ("West   bunks, committee room, clinic", 0.15), ("East   Harrow office, repairs, market", 0.15),
              ("Across the square   the yard", 0.15)], 0.2, (-15.2, F + 2.25, Z0 + 0.16), w=4.8)
    p.put("hp_job_board_depot", (-9.0, F, Z0 + 0.14))
    p.point("term_jobs_3", "terminal", (-9.0, F, Z0 + 1.15), 1.6, label="Job board")
    # the floor: benches back to back, things in pots that somebody waters, the big clock
    for x in (-7.0, 2.0, 11.0):
        for s in (-1, 1):
            bench(m, (x, F, 28.6 + s * 0.36), 0 if s > 0 else 180, 3.2, mended=x == 2.0 and s > 0)
    for x in (-2.5, 6.5):
        m.cyl("rust", 0.42, 0.62, (x, F, 28.6), seg=20, bevel=0.03, color=0.9)   # cut from a fuel drum
        m.cyl("black", 0.38, 0.02, (x, F + 0.61, 28.6), seg=20)
        plant_pot(m, (x, F + 0.56, 28.6), int(x) + 7, 1.9)
        m.collide((0.8, 1.3, 0.8), (x, F + 0.65, 28.6))
    dial(m, 1.1, (0.0, F + 5.15 + 1.15, Z1 - 0.2), ry(180), clock=(5, 52))
    notice(m, ["Hats on past the gate.", "Scales are open to all.", "If it is hot, it is not yours."], (17.6, F + 1.75, Z1 - 0.13), ry(180), size=0.1)
    for a, b, text in ((-6.5, 4.5, "FREIGHT"),):   # where dock hands put down what they take out of a ship
        for z in (33.6, 38.0):
            m.box("yellow", (b - a, 0.005, 0.12), ((a + b) / 2, F + 0.004, z), bevel=0, color=YEL)
        for x in (a, b):
            m.box("yellow", (0.12, 0.005, 4.4), (x, F + 0.0045, 35.8), bevel=0, color=YEL)
        m.text("yellow", text, 0.55, ((a + b) / 2, F + 0.006, 37.7), rx(-90), depth=0, color=YEL, track=0.1)
    p.own_mesh("hall_things", m, far=160)
    p.put("pr_hand_truck" if "pr_hand_truck" in p.kits[0].pieces else "pr_tool_cart_yellow", (6.3, F, 38.3), 180)
    p.put("hp_extinguisher", (9.3, F, Z1 - 0.4), 180).put("hp_extinguisher", (-5.2, F, Z0 + 0.4))
    p.put("cc_bin", (14.2, F, 28.6), 90)
    array.arrive(p, [(-5.5 + x, F, 20.0 + 1.5 * (x % 2), 0.0) for x in range(12)])
    m = Mesh()
    for x in (-14.0, -4.5, 4.5, 14.0):
        for z in (18.5, 31.5):
            room_light(p, m, x, EAVES + 0.9, z, 5.5, 12.5, 1.4, 120)
    p.own_mesh("hall_lamps", m, far=160, shadow=False)
    p.probe((0, F + 5, ZC), (43, 11.5, 27.5), "#8A7A62", 0.55)
    p.volume("interior_hall", "interior", (0, F + 5.5, ZC), (X1 - X0, 11, Z1 - Z0))
    p.volume("ship_hall", "job", (1.5, F + 1.5, ZC), (33, 3, 26))


BUILT = (("HULL 187", "Steady Anna", "#7A2E26"), ("HULL 192", "Plain Speaking", "#2F5A4A"), ("HULL 196", "Second Helping", "#8C6A2C"),
         ("HULL 201", "Mrs Till", "#39516B"), ("HULL 206", "Not My Fault", "#7A2E26"), ("HULL 211", "Early Shift", "#2F5A4A"))


def life(p):
    """What makes it the yard's own hall: a flag for every ship it finished, the first engine bell it cast, a tea stall, and freight that waits."""
    m = Mesh()
    for i, (hull, name, color) in enumerate(BUILT):
        x, z = (-12.22, 0.0, 12.22)[i % 3], (19.0, 31.0)[i // 3]
        for s in (-1, 1):   # one to each side, so it reads from both ends of the hall
            banner(m, (x + 0.05 * s, EAVES - 0.42, z), 1.9, 2.3, color, [(hull, 0.32, 0.75), (name, 0.2, 1.3)], yaw=90 * s, seed=i)
        for k in (-0.7, 0.7):
            m.rod("steel_dark", (x, EAVES - 0.44, z + k), (x, EAVES - 0.2, z + k), 0.012, seg=5, caps=False)
    # the bell, on its rim on a block of slag
    bx, bz = -12.2, 31.5
    m.lathe("concrete", [(1.55, 0), (1.55, 0.42), (1.48, 0.5), (0, 0.5)], (bx, F, bz), seg=28, crease=30, color=0.8)
    bell = [(1.28, 0.0), (1.24, 0.3), (1.1, 0.8), (0.9, 1.3), (0.64, 1.75), (0.4, 2.02), (0.3, 2.14), (0.36, 2.28), (0.5, 2.5), (0.52, 2.62), (0, 2.64)]
    m.lathe("rust", bell, (bx, F + 0.5, bz), seg=32, crease=40, color=0.95)
    for h, r in ((0.06, 1.31), (0.55, 1.2), (1.05, 1.03), (1.5, 0.83)):
        m.lathe("steel_dark", [(r - 0.05, -0.04), (r, -0.03), (r, 0.03), (r - 0.05, 0.04)], (bx, F + 0.5 + h, bz), seg=32, crease=30)
    for k in range(8):
        a = math.radians(45 * k + 22.5)
        m.tube("steel_dark", [(bx + r * math.cos(a), F + 0.5 + h, bz + r * math.sin(a)) for r, h in ((1.27, 0.1), (1.15, 0.8), (0.95, 1.32), (0.68, 1.78), (0.44, 2.08))], 0.022, 5)
    m.collide((2.6, 2.9, 2.6), (bx, F + 1.45, bz))
    board(m, [("THE FIRST BELL THIS YARD CAST", 0.11), ("It never burned straight. We kept it.", 0.075)], 0.07, (bx + 1.58, F + 0.27, bz), ry(90), w=2.3)
    p.light((bx + 3.0, EAVES - 1.0, bz + 1.0), SODIUM, 6.0, 9, spot=32, aim=(-3.0, -4.8, -1.0), far=90)
    # the tea stall, beside the big door
    x0, x1, z = 13.0, 16.6, 13.5
    counter(m, x0, x1, z, 1.05, 0.66, ("green", 1.1), ("timber", 0.95), n=5)
    m.slab("timber", x0, x1 + 0.4, F + 0.86, F + 0.9, Z0 + 0.14, Z0 + 0.64, bevel=0, color=0.8, solid=True)
    for x in (x0 + 0.05, (x0 + x1) / 2, x1 + 0.35):
        m.slab("timber", x - 0.03, x + 0.03, F, F + 0.86, Z0 + 0.16, Z0 + 0.6, bevel=0, color=0.7)
    for i, x in enumerate((13.45, 14.05)):   # the urns
        m.cyl("steel", 0.2, 0.62, (x, F + 0.9, Z0 + 0.4), seg=18, bevel=0.02)
        m.lathe("steel", [(0.2, 0), (0.12, 0.08), (0.03, 0.1), (0.03, 0.15), (0, 0.15)], (x, F + 1.52, Z0 + 0.4), seg=18, crease=40)
        m.box("black", (0.03, 0.06, 0.1), (x, F + 1.02, Z0 + 0.64), bevel=0.005)
    for i, c in enumerate(("#B5602F", "#39516B", "#C9C2B4", "#2F5A4A", "#C9C2B4", "#8E2F22", "#C9A23E")):
        mug(m, (14.6 + 0.16 * i, F + 0.9, Z0 + 0.36 + 0.07 * (i % 2)), c)
    for i, c in enumerate(("#C9C2B4", "#B5602F", "#39516B")):
        mug(m, (13.5 + 0.95 * i, F + 1.05, z + 0.12), c)
    sack(m, (16.4, F, Z0 + 1.1), 20, "#9A855F")
    till(m, (16.2, F + 1.05, z - 0.05))
    for s in (x0 + 0.08, x1 - 0.08):
        m.box("timber", (0.1, 1.5, 0.1), (s, F + 1.8, z), bevel=0.008, color=0.75)
    board(m, [("SHIFT TEA", 0.3), ("black, sweet, or both", 0.12)], 0.2, ((x0 + x1) / 2, F + 2.75, z + 0.1), ink="yellow", w=3.6)
    m.box("lamp_warm", (2.6, 0.04, 0.1), ((x0 + x1) / 2, F + 2.36, z - 0.05), bevel=0)
    p.light(((x0 + x1) / 2, F + 2.2, z - 0.3), "#FFC98A", 2.6, 5, far=60)
    for x in (13.7, 14.8, 15.9):
        stool(m, x, z + 0.85)
    p.own_mesh("hall_life", m, far=160)
    # freight that came down and has not gone out, against the south wall
    p.put("hx_rack", (-14.6, F, 37.9))
    for i, (x, z, y, yaw) in enumerate(((-9.6, 37.9, 0, 3), (-8.2, 37.95, 0, -4), (-9.0, 37.9, 1.25, 8), (-9.3, 36.4, 0, 14))):
        p.put(f"pr_crate_{('orange', 'green', 'white', 'teal')[i]}", (x, F + y, z), yaw, tint=0.75)
    for x in (19.0, 20.2):
        p.put("sk_vending", (x, F, Z1 - 0.16), 180)


def add(p):
    shell(p)
    front(p)
    fill(p)
    life(p)
    p.view("hall", (16, F + 1.7, 13.5), (-10, F + 2.2, 32), 78)
    p.view("square", (-16, 1.7, -6), (4, 4.5, 12), 75)
