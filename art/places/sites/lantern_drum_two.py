"""Lantern Gardens, drum two: the first walkable Lantern Gardens site. Switched off until its build step.

Frame: origin on the deck in the middle of the drum, axis along Z, 6 m overhead. Pad and dock at the -Z end,
cottages at the +Z end. Drums one and three stand either side and are only seen from outside.
Along Z: pad -104..-56, airlock -56..-50, lobby -50..-42, market -42..-34, crops -32..16, lawn 18..34, cottages 35..55.
The ship hall is the market: lifts along its +X side, ship desks on the lobby wall. The stack of hangars hangs on a stem under it.
"""
import math

import numpy as np

from ..kit.mesh import SERIF, Mesh, rx, ry, rz
from ..kit.place import Place
from ..kits.lantern import AXIS, BAY, COT_D, CREAM, CROPS, DOOR, KIT, R, path_light, pt, put_bed, put_cottage, put_lawn, put_plant, put_stall, row_number
from ..kits import array, concourse
from ..kits import props_lantern as L
from ..kits.station import KIT as STATION

HALF, BAYS = 56.0, 14
APART = 48.0
ROWS, ROW0, PITCH = 18, -30.7, 8 / 3
LIFT_X, LIFT_Z = 11.9, -38.0                       # the front of the lift bank: 12 m along Z, doors towards -X
STACK, STEM = (0, -115, -42), (0, -38)             # the stack's origin (ships leave towards -Z, far under the pad) and the stem's x, z


def drum(p, x, walkable):
    far = not walkable
    for i in range(BAYS):
        z = -HALF + BAY * (i + 0.5)
        for s in (-1, 1):
            p.put("lg_sunbar", (x + 9 * s, 18.6, z))
        if far:
            p.put("lg_drum_far", (x, AXIS, z), 180 * (i % 2), solid=False)
            continue
        p.put(f"lg_shell_{'abc'[i % 3]}", (x, AXIS, z), solid=False)
        p.put("lg_deck", (x, 0, z), solid=False)
        if i:
            p.put("lg_hoop", (x, AXIS, z - BAY / 2))
    for k in range(12):     # the same solid skin as lg_shell, in one length
        p.collide((0.5, 2 * R * math.sin(math.radians(15)) + 0.2, 2 * HALF), np.array([x, AXIS, 0]) + pt(30 * k, R + 0.02), rz(30 * k))
    p.collide((32, 0.4, 2 * HALF), (x, -0.2, 0))
    p.put("lg_cap" if far else "lg_cap_door", (x, AXIS, -HALF))
    p.put("lg_cap", (x, AXIS, HALF), 180)


def two_faced(p, at, yaw, w=4.0, piece="lg_wall"):
    """Wall with a finished face on both sides. `at` is the face towards `yaw`."""
    r = ry(yaw)
    p.put(piece, at, yaw, (w / 4, 1, 1))
    p.put(piece, np.asarray(at) + r @ np.array([0, 0, -0.5]), yaw + 180, (w / 4, 1, 1))


def dock(p):
    leaf = KIT.pieces["lg_door_leaf"]
    slide = (DOOR[0] + 0.12, 0, 0)
    p.moving("door_dock_outer", "door", Mesh().merge(leaf), (0, 0, -HALF - 0.25), slide, 1.6, radius=2.6)
    p.moving("door_dock_inner", "door", Mesh().merge(leaf), (0, 0, -50.25), slide, 1.2, radius=2.2)
    p.moving("door_garden", "door", Mesh().merge(leaf), (0, 0, -42.25), slide, 1.2, radius=2.2)
    for z in (-50.0, -42.0):
        two_faced(p, (0, 0, z), 0, piece="lg_wall_door")
        for s in (-1, 1):
            two_faced(p, (3 * s, 0, z), 0, 2)
            two_faced(p, (6 * s, 0, z), 0, 4)
    for s in (-1, 1):
        two_faced(p, (4 * s, 0, -53.175), -90 * s, 5.35)
        for z in (-48.2, -44.3):
            two_faced(p, (7.75 * s, 0, z), -90 * s, 3.9)
    roof = Mesh()
    for x0, x1, z0, z1 in ((-4.5, 4.5, -55.9, -50.4), (-8.4, 8.4, -50.6, -41.9)):
        roof.slab("wall_panel", x0, x1, 4.0, 4.25, z0, z1, bevel=0, solid=True)
        roof.slab("timber", x0 - 0.1, x1 + 0.1, 3.985, 4.5, z1 - 0.1, z1 + 0.1, bevel=0.02)
        roof.slab("terrazzo", x0 + 0.4, x1 - 0.4, -0.01, 0.012, z0, z1 - 0.3, bevel=0)
    p.own_mesh("dock_roof", roof)
    for x in (-6, -2, 2, 6):
        for z in (-48.4, -44.4):
            p.put("st_ceiling", (x, 3.94, z), solid=False)
    for x in (-2, 2):
        p.put("st_ceiling", (x, 3.94, -53.1), solid=False)
        for i in range(2):   # lawn on the lobby roof
            put_lawn(p, (x * 3 - 0.0, 4.27, -48.3 + 4 * i), solid=False)
            put_lawn(p, (x, 4.27, -48.3 + 4 * i), solid=False)
    p.put("lg_gun_locker", (-7.45, 0, -46.2), 90)
    p.put("lg_shoe_rack", (7.5, 0, -47.6), -90)
    p.put("pr_locker", (7.45, 0, -45.0), -90, tint="#C8D4C4")
    p.put("pr_locker", (7.45, 0, -43.8), -90, tint="#C8D4C4")
    p.put("lg_bench", (-4.8, 0.012, -49.6), 0)
    p.put("lg_bench", (-3.55, 0.012, -53.1), 90)
    p.put("lg_bench", (4.8, 0.012, -49.6), 0)
    p.put("lg_planter", (-4.8, 0, -43.1), 180)
    p.put("pr_terminal", (4.4, 0, -43.1), 180)
    s = Mesh()
    for k in (-1, 1):  # the lock: a dado on the end plate as on the other walls, hand rails, and a bench to change shoes on
        x0, x1 = sorted((k * 1.36, k * 4.0))
        s.slab("timber_pale", x0, x1, 0.92, 1.08, -55.9, -55.83, bevel=0.01)
        s.slab("green", x0, x1, 0.0, 0.95, -55.9, -55.855, bevel=0, color="#D5E5D0")
        s.tube("steel_satin", [(k * 1.75, 1.25, -55.88), (k * 1.75, 1.25, -55.81), (k * 1.77, 1.27, -55.79), (k * 1.77, 1.93, -55.79), (k * 1.75, 1.95, -55.81), (k * 1.75, 1.95, -55.88)], 0.016, 12)
        for y in (1.25, 1.95):
            s.cyl("steel_satin", 0.034, 0.012, (k * 1.75, y, -55.88), rx(90), seg=16)
    s.box("steel", (0.5, 0.34, 0.1), (2.55, 1.62, -55.84), bevel=0.012)  # lock controls by the outer door: a gauge, two buttons, a plate
    s.cyl("white", 0.075, 0.012, (2.42, 1.65, -55.79), rx(90), seg=28)
    s.lathe("steel_dark", [(0.075, 0), (0.088, 0), (0.088, 0.02), (0.075, 0.02)], (2.42, 1.65, -55.79), rx(90), seg=28)
    s.box("red", (0.006, 0.062, 0.002), (2.435, 1.67, -55.777), rz(-28), bevel=0)
    for x, c in ((2.58, "green"), (2.68, "red")):
        s.cyl("steel_dark", 0.033, 0.008, (x, 1.65, -55.79), rx(90), seg=20)
        s.cyl(c, 0.024, 0.02, (x, 1.65, -55.79), rx(90), seg=20, bevel=0.004)
    s.text("plastic", "LOCK", 0.035, (2.55, 1.50, -55.7895), depth=0.001, track=0.1, color="#26282A")
    s.box("green", (6.4, 0.62, 0.06), (0, 3.2, -41.971), bevel=0.02, color="#D5E5D0")
    s.text("paint_white", "WALK SLOWLY. IT IS ALL ALIVE.", 0.26, (0, 3.08, -41.941), font=SERIF)
    s.box("green", (3.2, 0.5, 0.06), (0, 3.0, -49.971), bevel=0.02, color="#D5E5D0")
    s.text("paint_white", "PAD", 0.24, (0, 2.9, -49.941))
    s.box("green", (3.2, 0.5, 0.06), (0, 3.0, -42.529), bevel=0.02, color="#D5E5D0")
    s.text("paint_white", "PUBLIC WALK", 0.24, (0, 2.9, -42.559), ry(180))
    s.box("green", (9.8, 1.3, 0.1), (0, 4.6, -56.72), bevel=0.03, color="#D5E5D0")
    for x in (-4.0, -1.4, 1.4, 4.0):       # stand-offs to the end plate
        s.box("steel_dark", (0.08, 0.5, 0.22), (x, 4.6, -56.6), bevel=0.005)
    s.text("paint_white", "LANTERN GARDENS", 0.62, (0, 4.45, -56.77), ry(180), font=SERIF, track=0.04)
    s.text("paint_white", "DRUM TWO    NO GUNS PAST THE DOCK", 0.22, (0, 4.1, -56.77), ry(180))
    # The settler ship's own plate, kept on the far end (data/stories/HISTORY.md)
    s.text("steel_dark", "LANTERN", 0.92, (0, AXIS + 0.1, HALF - 0.122), ry(180), font=SERIF, depth=0.08, track=0.05)
    s.text("steel_dark", "91 YEARS. 3,100 PEOPLE.", 0.36, (0, AXIS - 0.7, HALF - 0.122), ry(180), depth=0.05, track=0.04)
    s.printed("lantern", "g_walk", at=(2.35, 1.72, -41.997), hold="tape")
    s.printed("lantern", "g_orange", at=(-2.35, 1.72, -41.997), hold="two")
    s.printed("lantern", "g_blight", at=(7.747, 1.75, -47.6), rot=ry(-90), hold="four")
    # the first thing visitors see is what grows here: pressed plants on the walls, and beds with a seat each side
    for x in (-5.0, 5.0):
        L.specimens(s, (x, 2.0, -49.998), 0, 5, 2, 20 if x < 0 else 30)
    L.specimens(s, (-5.6, 2.0, -42.502), 180, 4, 2, 40)
    for x in (-4.3, 4.3):
        s.box("rubber", (2.6, 0.012, 1.7), (0, 0.018, -48.9 if x < 0 else -43.4), bevel=0, color="#3B3F3A")
        p.put("lg_planter", (x, 0.012, -46.5), 0)
        p.put("lg_planter", (x, 0.012, -45.84), 180)
        put_plant(p, "lg_hedge", (x, 0.012, -46.17), 0, (0.36, 0.95, 0.5))
    p.own_mesh("dock_signs", s)
    p.point("term_gun_locker", "terminal", (-6.7, 0, -46.2), 1.6, label="Gun locker")
    p.point("term_jobs_lantern", "terminal", (4.4, 0, -44.0), 1.5, label="Job board")
    for x in (-4.5, 4.5):
        p.light((x, 3.3, -46.2), "#F2F5FF", 2.0, 9, shadow=False, far=60)
    p.light((0, 3.3, -53), "#F2F5FF", 2.0, 8, far=60)
    p.probe((0, 2, -46.3), (16, 4.2, 8.2), "#B9BDB4", 0.6)
    p.probe((0, 2, -53), (8, 4.2, 5.8), "#B0B4B4", 0.6)


def pad(p):
    for i in range(5):
        for j in range(6):
            p.put("lg_pad", (-16 + 8 * i, 0, -60 - 8 * j - 0.02), solid=False)
    p.collide((40, 0.4, 48.2), (0, -0.2, -80))
    m = Mesh()
    line = lambda x0, x1, z0, z1, mat="yellow": m.slab(mat, x0, x1, 0.001, 0.008, z0, z1, bevel=0, color=0.9)
    for s in (-1, 1):
        line(*sorted((13 * s, 13.25 * s)), -101.75, -60.25)
        m.slab("yellow", *sorted((19.75 * s, 20 * s)), 0, 0.12, -104, -57, bevel=0)
        for a in range(3):       # struts back to the drum
            m.beam("steel", (s * (6 + 4 * a), -0.8, -100 + 12 * a), (s * (5 + 3 * a), -7.5, -57), 0.45)
        m.beam("steel", (18 * s, -0.8, -104), (18 * s, -0.8, -57), 0.5, 0.6)
    for z in (-102, -60.25):
        line(-13.25, 13.25, z, z + 0.25)
    line(-0.12, 0.12, -98, -90)
    for i in range(4):
        line(-1.6 + 0.4 * i, 1.6 - 0.4 * i, -90 + 0.4 * i, -89.75 + 0.4 * i)
    m.slab("yellow", -19.75, 19.75, 0, 0.12, -104.1, -103.9, bevel=0)
    m.text("paint_white", "1", 4.5, (0, 0.004, -66), ry(180) @ np.array([[1, 0, 0], [0, 0, 1], [0, -1, 0]], float), depth=0.004)
    for i in range(12):
        for s in (-1, 1):
            m.box("lamp_green" if i > 8 else "lamp_cool", (0.16, 0.08, 0.16), (s * 19.5, 0.038, -103 + 4 * i), bevel=0.02, color=0.7)
    p.own_mesh("pad_marks", m)
    # Rails all round, 1.1 m high: a ship clears them, a person cannot step off
    for i in range(12):
        for s in (-1, 1):
            p.put("st_rail_2", (s * 19.75, 0, -103 + 4 * i), 90, (2, 1, 1))
    for i in range(10):
        p.put("st_rail_2", (-18 + 4 * i, 0, -103.75), 0, (2, 1, 1))
    for s in (-1, 1):        # the drum end is narrower than the pad
        p.put("st_rail_2", (18.4 * s, 0, -56.25), 0, (1.65, 1, 1))
    p.put("lg_fuel_post", (15.8, 0, -66), -90)
    p.point("term_fuel", "terminal", (14.8, 0, -66), 1.8, label="Fuel pump")
    p.put("pr_workbench", (-16.4, 0, -66), 90)
    p.put("pr_tool_cart_teal", (-16.6, 0, -63.4), 70)
    p.put("pr_scaffold", (-17.6, 0, -72), 90)
    p.point("term_repair", "terminal", (-15.3, 0, -66), 1.8, label="Repair")
    for x, z, n in ((9.5, -58.6, "green"), (10.95, -58.65, "green"), (10.3, -60.15, "white"), (12.9, -58.8, "teal")):
        p.put(f"pr_crate_{n}", (x, 0, z), 4 * math.sin(7 * x))
    p.put("pr_crate_white", (10.2, 1.25, -58.62), 6)
    for s in (-1, 1):
        p.light((14 * s, 8, -58.5), "#FFE2B8", 9.0, 34, spot=62, aim=(-0.25 * s, -0.75, -0.6), shadow=s > 0, far=400)
        p.light((3 * s, 3.4, -58.2), "#FFC98A", 1.6, 9, far=150)
    for s in (-1, 1):        # where the drum's rim comes down to the pad
        p.collide((2.6, 3.2, 1.0), (15.64 * s, 1.6, -56.47), ry(-31 * s))
    p.spawn("pad_1", (0, 0, -80), yaw=180)
    p.volume("pad_1", "pad", (0, 15, -81), (40, 30, 46))
    p.volume("bay_pad_1", "keep_clear", (0, 4.5, -81), (26, 9, 42))
    p.volume("gravity_pad", "gravity", (0, 7, -80), (41, 15, 48), (0, -9.81, 0))


def garden(p):
    g = np.random.default_rng(2)
    for i in range(25):                                  # the public walk
        p.put("lg_path", (0, 0, -40 + 4 * i))
    for s in (-1, 1):
        for i in range(24 if s < 0 else 21):
            p.put("lg_path_slim", (13 * s, 0, -40 + 4 * (i if s < 0 else i + 3)))
        if s > 0:                                      # half a length, from the end of the lifts
            p.put("lg_path_slim", (13, 0, -31), 0, (1, 1, 0.5))
        for i in range(28):
            if s < 0 or i not in (3, 4, 5):            # the lift bank closes the edge from -44 to -32
                p.put("lg_rail", (14.5 * s, 0, -54 + 4 * i), 90)
        for x in (4, 8):                                 # market square
            for z in (-40, -36):
                p.put("lg_path", (x * s, 0, z))
        for z in (-33.0, 17.0, 34.6):                    # links to the side walks
            for x in (4, 8, 11):
                if not (s > 0 and x == 11 and z < -32):
                    p.put("lg_path_slim", (x * s, 0.004 if x == 11 else 0, z), 90)
        for i in range(7):
            p.put("lg_lamp_post", (2.35 * s, 0, -34 + 13.2 * i))
    for i in range(7):
        path_light(p, (0, 0, -34 + 13.2 * i), 1.8, 7.5)
    # crops: eighteen rows, both sides. Row nine is Hana's row for friends
    numbers = Mesh()
    for n in range(ROWS):
        z = ROW0 + PITCH * n
        for s in (-1, 1):
            c = CROPS[(n * 3 + (s > 0) * 2) % len(CROPS)] if n != 8 else "tomato"
            put_bed(p, c, (6.4 * s, 0, z), 0 if g.random() < 0.5 else 180, tint=0.9 + 0.1 * g.random())
            p.put("lg_row_post", (2.75 * s, 0, z + 0.05), 180 + 40 * s)
            numbers.merge(row_number(Mesh(), n + 1, "FOR FRIENDS" if n == 8 else ""), (2.75 * s, 0, z + 0.05), ry(180 + 40 * s))
        if n % 3 == 1:
            for s in (-1, 1):
                put_plant(p, "lg_tree_orange" if (n // 3) % 2 else "lg_tree_apple", (10.75 * s, 0, z), g.random() * 360, 0.88 + 0.12 * g.random())
    for s in (-1, 1):       # the plate that holds each end of the side walks' rails to the wall
        for e in (-1, 1):
            numbers.cyl("steel_dark", 0.085, 0.014, (14.5 * s, 1.0255, e * (HALF - 0.129)), rx(90), seg=20)
            for a in range(4):
                numbers.cyl("steel_bright", 0.008, 0.02, (14.5 * s + 0.068 * math.cos(0.785 + 1.571 * a), 1.0255 + 0.068 * math.sin(0.785 + 1.571 * a), e * (HALF - 0.13)), rx(90), seg=6)
    p.own_mesh("row_numbers", numbers)
    put_stall(p, (-8.4, 0, -37.6), 90)
    p.point("term_shop_lantern", "terminal", (-7.0, 0, -37.6), 1.8, label="The Long Table")
    p.put("lg_potting_bench", (8.9, 0, -37.8), -90)
    p.point("term_good_lamp", "terminal", (7.9, 0, -37.8), 1.6, label="The good lamp")
    for x in (-8.9, 8.9):       # the ship desks have the wall; the planters and stores stand round its ends
        p.put("lg_planter", (x, 0, -42.25), 0)
    p.put("pr_crate_green", (8.8, 0, -43.6), 8)
    p.put("pr_drum", (9.9, 0, -44.0), 0, tint="#A9C0A0")
    # lawn and pond
    for s in (-1, 1):
        for x in (4, 8):
            for z in (20.5, 24.5, 28.5, 31.0):
                put_lawn(p, (x * s, 0, z), 90 * int(g.integers(4)))
        for x in (11,):
            for z in (20.5, 24.5, 28.5, 31.0):
                put_lawn(p, (x * s, -0.004, z), 90 * int(g.integers(4)))
    p.put("lg_pond", (7.4, 0, 26.2))
    for t, x, z, k in (("broad", -7.8, 22.6, 1), ("broad", -9.6, 29.6, 0.9), ("slim", 11.4, 31.2, 1), ("slim", 11.2, 20.6, 0.9),
                       ("slim", 3.4, 31.6, 0.85), ("apple", -4.2, 30.6, 1)):
        put_plant(p, f"lg_tree_{t}", (x, 0, z), 77 * x, k)
    seats = [(7.4, 21.6, 0), (7.4, 30.9, 180), (-4.4, 26.0, 90), (12.0 - 24.9, -10.0, 90), (12.9, -10.0, -90)]
    for i, (x, z, yaw) in enumerate(seats):
        if abs(x) > 12:
            x = math.copysign(11.75, x)
            yaw = 90 if x > 0 else -90                    # facing out through the glass
        p.put("lg_bench", (x, 0, z), yaw)
        f = ry(yaw) @ np.array([0, 0, 0.55])
        p.point(f"seat_garden_{i + 1}", "seat", (x + f[0], 0, z + f[2]), 1.2, yaw=yaw + 180.0)
    # cottages, three a side, doors to the walk
    leaf = KIT.pieces["lg_cottage_door"]
    k = 0
    for s in (-1, 1):
        for z in (38.6, 45.4, 52.2):
            k += 1
            yaw, at = -90.0 * s, np.array([(9.1 if k % 3 == 2 else 8.0) * s, 0, z])
            r = ry(yaw)
            put_cottage(p, at, yaw, tint=(1.0, 0.93, 0.97)[k % 3])
            p.moving(f"door_cottage_{k}", "door", Mesh().merge(leaf), at + r @ np.array([-1.2, 0, COT_D / 2 + 0.1]), r @ np.array([1.12, 0, 0]), 0.8,
                     yaw=yaw, radius=1.8)
            p.point(f"bed_cottage_{k}", "bed", at + r @ np.array([-1.3, 0.06, -0.9]), 1.3, label="Sleep")
            p.put("lg_path_slim", at + r @ np.array([-1.2, 0, 4.2]), yaw + 90, (1, 1, 0.8))
            put_plant(p, "lg_hedge", at + r @ np.array([1.3, 0, 3.55]), yaw, (0.85, 0.8, 1))
            p.put("lg_planter", at + r @ np.array([1.4, 0, 2.95]), yaw)
            q = at + r @ np.array([0.0, 2.15, 0])
            p.light(q, "#FFC98A", 1.4, 5.0, far=45)
    # light
    for i in range(7):
        for s in (-1, 1):
            z = -48 + 16 * i
            p.light((9 * s, 18.4, z), "#FFF0D2", 13.0, 32, spot=72, aim=(-0.22 * s, -1, 0), shadow=s > 0 and i in (2, 5), far=170)
    p.probe((0, 8, 0), (33, 32, 112), "#C2C4B2", 1.0)
    for n, at, yaw in (("npc_hana", (7.0, 0, -36.6), -90), ("npc_shop", (-9.4, 0, -37.6), -90), ("npc_grower_1", (4.6, 0, -13.4), 90),
                       ("npc_grower_2", (-5.0, 0, 2.6), -90), ("npc_walk_1", (0.6, 0, 22), 180), ("npc_walk_2", (13, 0, 8), 0)):
        p.spawn(n, at, yaw)


def hangars(p):
    """The stack of hangars under the drum, and in the market the lifts and ship desks for it."""
    array.stack(p, STACK, 0)
    p.own_mesh("stack_stem", stem(Mesh()))
    array.lifts(p, (LIFT_X, 0, LIFT_Z), -90, n=4)
    for n, x in enumerate((-6.4, -4.8, -3.2, 3.2, 4.8, 6.4), 1):
        array.desk(p, n, (x, 0, -41.99), 0)
    array.arrive(p, [(-5.6 + 1.3 * (n % 4), 0, -39.2 + 1.3 * (n // 4), 180) for n in range(12)])
    lift_porch(p)


def lift_porch(p):
    """Terrazzo before the lifts, a timber pergola over their doors, the name on a green board and hedges on the roof."""
    m = Mesh()
    back = LIFT_X + array.DEEP
    m.slab("terrazzo", 10.0, LIFT_X, -0.01, 0.012, -44.0, -32.0, bevel=0)
    m.slab("steel_dark", LIFT_X, back, -0.3, -0.012, -44.0, -32.0, bevel=0)
    for z in (-43.85, -32.15):       # a post at each end, outside the walk to the doors
        L.stick(m, "timber", (10.15, 0, z), (10.15, 3.2, z), 0.16, bevel=0.015, solid=True)
        m.box("steel_dark", (0.26, 0.03, 0.26), (10.15, 0.015, z), bevel=0.006)
        L.stick(m, "timber", (10.15, 2.65, z), (10.75, 3.14, z), 0.09, bevel=0.01)
    m.box("timber", (0.14, 0.22, 11.95), (10.15, 3.27, LIFT_Z), bevel=0.015)
    for i in range(13):              # rafters from the beam to the roof of the lifts
        z = -43.85 + 11.7 * i / 12
        m.box("timber_pale", (2.25, 0.12, 0.09), (11.225, 3.44, z), bevel=0.012)  # short of the board
    for z in (-43.85, -40.95, -38.0, -35.05, -32.15):
        m.box("timber", (0.1, 0.34, 0.1), (12.15, 3.22, z), bevel=0.008)
    q = ry(-90)
    m.box("green", (0.07, 0.56, 3.4), (10.06, 3.28, LIFT_Z), bevel=0.02, color="#D5E5D0")
    m.text("paint_white", "HANGARS", 0.28, (10.02, 3.17, LIFT_Z), q, font=SERIF, track=0.08)
    for z in (-40.95, -35.05):
        m.rod("steel_dark", (10.15, 3.16, z), (10.15, 2.96, z), 0.012, seg=8)
        m.box("steel_dark", (0.2, 0.04, 0.2), (10.15, 2.95, z), bevel=0.008)
        m.box("lamp_warm", (0.14, 0.18, 0.14), (10.15, 2.85, z), bevel=0.02, color=0.7)
        m.box("steel_dark", (0.17, 0.03, 0.17), (10.15, 2.75, z), bevel=0.006)
        p.light((10.5, 2.75, z), "#FFC98A", 1.7, 7.0, far=60)
    for z in (-42.0, -38.0, -34.0):   # troughs for the hedges that grow on the roof
        m.box("timber_dark", (0.72, 0.3, 3.9), (13.6, 3.2, z), bevel=0.02)
        put_plant(p, "lg_hedge", (13.6, 3.33, z), 90, (0.95, 0.65, 0.9), solid=False)
    p.own_mesh("lift_porch", m)
    for z in (-44.55, -31.45):
        p.put("lg_planter", (12.7, 0, z), 0)


def stem(m):
    """What the stack hangs by: a round way down from the drum's bottom plate to the top of the frame, made like the drum
    (white plate, cream hoops, tall windows), and four stays from the frame to the drum's hoops."""
    (x, z), top, foot = STEM, AXIS - R + 0.1, STACK[1] + array.DECKS[-1] + 0.7
    at = lambda y: (x, y, z)
    long = top - foot
    m.lathe("white_panel", [(2.9, 0), (2.9, long)], at(foot), seg=12, crease=20)
    for y, r, h in ((foot, 3.5, 0.6), (foot + 3.4, 3.15, 0.3), (foot + 7.4, 3.15, 0.3), (foot + 11.4, 3.15, 0.3), (top - 0.7, 3.9, 0.5)):
        m.lathe("white", [(2.85, 0), (r, 0), (r, h), (2.85, h)], at(y), seg=48, color=CREAM)
    m.lathe("steel_dark", [(3.9, 0), (4.3, 0.1), (4.3, 0.5), (2.85, 0.5)], at(top - 0.75), seg=48)
    m.lathe("green", [(2.93, 0), (2.93, 0.7)], at(foot + 2.4), seg=12, color="#D5E5D0", crease=20)
    for i in range(12):
        a = math.radians(30 * i + 15)
        d, q = np.array([math.sin(a), 0, math.cos(a)]), ry(30 * i + 15)
        c = np.array([x, 0, z]) + d * (2.9 * math.cos(math.radians(15)) + 0.02)
        for y in (foot + 5.55, foot + 9.55):       # the windows, lit from inside
            if i % 2 == 0:
                m.box("steel_dark", (1.1, 2.7, 0.08), c + [0, y, 0], q, bevel=0.02)
                m.box("lamp_warm", (0.9, 2.5, 0.04), c + [0, y, 0] + d * 0.045, q, bevel=0, color=0.45)
                for dy in (-0.42, 0.42):
                    m.box("white", (1.0, 0.07, 0.05), c + [0, y + dy, 0] + d * 0.07, q, bevel=0, color=CREAM)
            else:
                m.box("steel", (0.7, 2.4, 0.1), c + [0, y, 0], q, bevel=0.02)
        a = math.radians(30 * i)                   # rods up the corners
        e = np.array([math.sin(a), 0, math.cos(a)]) * 3.0 + [x, 0, z]
        m.rod("steel", e + [0, foot + 0.6, 0], e + [0, top - 0.7, 0], 0.09, seg=8)
    for s in (-1, 1):
        for hoop in (-40.0, -32.0):
            a = np.array([16.0 * s, foot, -37.0 if hoop > z else -39.0])
            b = np.array([9.7 * s, AXIS - math.sqrt((R + 0.3) ** 2 - 9.7 ** 2), hoop])
            m.rod("steel", a, b, 0.28, seg=12, caps=True)
            m.box("steel_dark", (1.1, 0.5, 1.1), a + [0, 0.1, 0], bevel=0.05)
            m.box("steel_dark", (0.9, 0.5, 0.7), b, rz(30 * s), bevel=0.05)
    m.collide((6.0, long, 6.0), (x, (top + foot) / 2, z))
    return m


def outside(p):
    for s in (-1, 1):
        drum(p, APART * s, False)
        p.put("lg_hub_frame", (APART / 2 * s, AXIS + 3, HALF + 3.4))
        p.put("ex_solar_wing", (APART * s + 2 * s, AXIS, HALF + 7), 0 if s > 0 else 180)
        p.put("ex_nav_light", (APART * s, AXIS + R + 0.3, -HALF))
        p.put("ex_nav_light", (APART * s, AXIS + R + 0.3, HALF))
    m = Mesh()          # what holds the wings and the dish
    for s in (-1, 1):
        c = np.array([APART * s, AXIS, 0])
        m.rod("steel", c + [0, 0, HALF + 1.3], c + [0, 0, HALF + 7.6], 0.45, seg=20, caps=True)
        m.rod("steel_dark", c + [0, 0, HALF + 1.3], c + [0, 0, HALF + 1.9], 0.8, seg=20, caps=True)
        m.rod("steel_dark", c + [-0.6 * s, 0, HALF + 7], c + [2.3 * s, 0, HALF + 7], 0.32, seg=16, caps=True)
    m.box("steel", (1.4, 0.4, 6.4), (0, AXIS + 3.05, HALF + 3.6), bevel=0.03)
    p.own_mesh("mounts", m, solid=False)
    p.put("ex_tanks", (0, AXIS, HALF + 11.5))
    p.put("ex_dish", (0, AXIS + 3.2, HALF + 4), rot=ry(30))
    p.put("ex_nav_light", (0, AXIS + R + 0.3, -HALF))
    p.volume("lantern_nofly", "nofly", (0, 11, 4), (150, 50, 140))     # stops above the stack and its ways out


def build():
    p = Place("lantern_drum_two", [KIT, STATION, array.KIT, concourse.KIT])
    drum(p, 0, True)
    pad(p)
    dock(p)
    garden(p)
    outside(p)
    hangars(p)
    # The air stops at the outer door; the weight carries on across the pad.
    p.volume("gravity_drum", "gravity", (0, AXIS, 0), (2 * R, 2 * R, 2 * HALF + 1), (0, -9.81, 0))
    p.volume("interior_drum", "interior", (0, AXIS, 0), (2 * R, 2 * R, 2 * HALF))
    p.volume("drum_two", "job", (0, 3, -8), (26, 8, 50))
    p.volume("public_walk", "job", (0, 3, -4), (5, 6, 78))
    p.volume("cottages", "job", (0, 3, 45), (26, 8, 20))
    p.view("walk", (0.9, 1.7, -36.5), (-0.6, 2.6, 0), 78)
    p.view("rows", (13, 1.7, -22), (2, 1.0, -8), 75)
    p.view("market", (3.2, 1.75, -33.2), (-5.5, 1.5, -39.5), 78)
    p.view("pond", (0.8, 1.8, 18.6), (8.5, 1.2, 30), 78)
    p.view("cottages", (1.4, 1.75, 34.2), (-6, 1.9, 46), 78)
    p.view("plate", (0, 1.75, 33), (0, 5, 56), 60)
    p.view("cottage_in", (-7.0, 1.72, 40.2), (-10.6, 1.0, 36.6), 88)
    p.view("lobby", (5.6, 1.75, -43.6), (-5, 1.4, -48), 85)
    p.view("pad", (-13, 6.5, -99), (3, 2, -56), 70)
    p.view("outside", (-104, 46, -120), (4, 2, -8), 58)
    p.view("side", (34, 34, -40), (3, 2, 6), 72)
    p.view("lifts", (5.5, 1.65, -33.5), (13, 1.6, -39.5), 80)
    p.view("desks", (1.6, 1.65, -36.0), (-4.5, 1.2, -42), 80)
    p.view("stack", (-120, -20, -170), (0, -60, -20), 60)
    return p
