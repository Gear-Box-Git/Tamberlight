"""Stackhouse: three towers of shipping boxes around one mast, let by the room.

Origin is the middle of the front tower at the arrivals floor, +Y up. The landing pad lies to -Z.
Four levels of the front tower can be walked, round an open well: 9 arrivals and shop, 10 food and laundry,
11 rooms, 12 storage and the gap where a box has just been sold. Level numbers change whenever that happens.

A tower is a dictionary of slots, so selling a stack is a change to SOLD and nothing else.
Weight comes from powered floor plates, as in the home hangar.
"""
import math

import numpy as np

from ..kit.borrow import garment, gear
from ..kit.mesh import align_y, catenary, rx, ry, rz, smooth_path
from ..kit.place import Place
from ..kits import stackhouse as S
from ..kits import props_stackhouse as Q
from ..kits.props_stackhouse import Mesh
from ..kits.stackhouse import FRAME, FRAME_GREY, KIT, PAINT, rail
from ..kits import array, concourse
from ..kits.screens import KIT as SCREENS
from ..kits.station import KIT as STATION
from ..stackhouse import dressing as D

L = S.LEVEL
WALK = 4  # walkable levels, 0 to 3
BOTTOM, TOP = -8, 6  # the front tower's levels, counted from arrivals
# Empty slots: (tower, level, row, bay). Row 0 faces the pad (-Z), row 1 the mast; bay 0 is x < 0.
SOLD = {("a", 3, 1, 1), ("a", -3, 0, 0), ("a", -6, 1, 0), ("b", 1, 0, 1), ("b", -4, 0, 0), ("c", 2, 0, 0), ("c", -5, 0, 1)}
# Walkable boxes, 6 m each: (level, row, x centre). Everything else in the walkable levels gets a closed front.
OPEN = {(0, 0, -9), (0, 0, -3), (0, 0, 3), (0, 0, 9), (0, 1, -9), (0, 1, -3), (0, 1, 3), (0, 1, 9),
        (1, 1, -9), (1, 1, -3), (1, 0, 3), (2, 1, 3), (2, 1, 9), (2, 0, -9), (3, 0, -9), (3, 0, -3)}
LIFT = (-7.4, 0.0)  # x, z of the lift
STAIR0, STAIR1 = 9.0, 3.75  # x where each flight starts and ends
PAD = (-20, 20, -60, -8.1)
HALL = (12.2, 34.0, -7.0, 7.0)  # x, z of the ship hall built on to the arrivals floor
CEIL = 3.9
KINDS = ["plain", "plain", "plain", "slim", "rooms_a", "rooms_b", "mixed_a", "mixed_b", "open_a", "open_b"]


class Unit:
    """Local axes of a walkable box: z=0 at the atrium, +Z into the atrium, -Z back into the box."""

    def __init__(self, p, level, row, x):
        self.p, self.y, self.row = p, level * L, row
        self.yaw = 0 if row == 0 else 180
        self.o, self.r = np.array([x, self.y, -4.0 if row == 0 else 4.0]), ry(self.yaw)

    def at(self, x, y, z):
        return self.o + self.r @ np.array([x, y, z], float)

    def put(self, piece, x, z, yaw=0, y=0.0, **k):
        self.p.put(piece, self.at(x, y, z), self.yaw + yaw, **k)

    def light(self, x=0.0, y=2.7, z=-1.8, color="#FFE0BC", energy=2.2, reach=6.5, **k):
        self.p.light(self.at(x, y, z), color, energy, reach, **{"far": 45, **k})

    def add(self, m, other, x=0, y=0, z=0, yaw=0):
        m.merge(other, self.at(x, y, z), self.r @ ry(yaw))

    def spawn(self, name, x, z, yaw=0):
        self.p.spawn(name, self.at(x, 0, z), self.yaw + yaw)


# ---------------------------------------------------------------- towers
def tower(p, name, at, lo, hi, seed, frame, walk=()):
    """Boxes, frame and end walls of one tower, 24 x 16 m. Levels in `walk` leave their insides to the caller."""
    g = np.random.default_rng(seed)
    at = np.asarray(at, float)
    names = list(PAINT)
    last = {}
    for k in range(lo, hi):
        y = k * L
        for row in (0, 1):
            for bay in (0, 1):
                bx = -6 + 12 * bay
                if (name, k, row, bay) in SOLD:
                    continue
                halves = [(k, row, bx - 3) in OPEN, (k, row, bx + 3) in OPEN] if k in walk else [False, False]
                if any(halves):  # drawn by hand, or a pair with one closed half
                    continue
                kind = KINDS[g.integers(len(KINDS))]
                c = names[g.integers(len(names))]
                while c in (last.get((row, bay)), last.get((row, 1 - bay, k))):
                    c = names[g.integers(len(names))]
                last[(row, bay)] = last[(row, bay, k)] = c
                p.put("sk_box_" + kind, at + [bx, y, -6.05 if row == 0 else 6.05], 180 if row == 0 else 0, tint=PAINT[c])
        for e, yaw in ((12, 90), (-12, -90)):
            if name == "a" and k == 0 and e > 0:
                continue  # the way through to the ship hall
            glass = k in walk and e > 0
            p.put("sk_end_8_glass" if glass else "sk_end_8", at + [e * 0.985, y, 0], yaw,
                  tint=PAINT[names[g.integers(len(names))]] if not glass else FRAME)
    m = Mesh()  # the frame is one model: it stays when boxes come and go

    def bar(piece, where, yaw=0, scale=1.0, solid=True):
        m.merge(KIT.pieces[piece], where, ry(yaw), scale, col=solid, tint=frame)

    for k in range(lo, hi + 1):
        y = k * L - 0.22
        for z in (-8, -4, 4, 8):
            for bx in (-6, 6):
                if k in range(1, WALK) and name == "a" and abs(z) == 4:
                    continue
                bar("sk_beam_12", [bx, y, z * 1.01], solid=False)
        for x in (-12.1, 12.1):
            for z in (-6, 6):
                bar("sk_beam_z4", [x, y, z], solid=False)
            bar("sk_beam_z8", [x, y, 0], solid=False)
    for k in range(lo, hi):
        for x in (-12.15, 0, 12.15):
            for z in (-8.15, 8.15):
                bar("sk_post", [x, k * L, z])
        if k % 2:
            for x in (-12.25, 12.25):
                for z in (-6, 6):
                    bar("sk_brace", [x, k * L, z], 90, solid=False)
    # posts run on past the roof, ready for the next box
    for x in (-12.15, 0, 12.15):
        for z in (-8.15, -4, 4, 8.15):
            bar("sk_post", [x, hi * L - 0.3, z], scale=(1, 0.45 + 0.35 * g.random(), 1))
    m.slab("steel_dark", -12, 12, hi * L - 0.35, hi * L - 0.2, -8, 8, bevel=0)
    m.slab("steel_dark", -12, 12, lo * L - 0.45, lo * L - 0.25, -8, 8, bevel=0)
    m.collide((24, 0.3, 16), (0, hi * L - 0.3, 0)).collide((24, 0.3, 16), (0, lo * L - 0.35, 0))
    for (n, k, row, bay) in sorted(SOLD):  # a sold slot shows the dark inside of the frame
        if n == name and k not in walk:
            z = -4.2 if row == 0 else 4.2
            m.slab("steel_dark", -11.8 + 12 * bay, -0.2 + 12 * bay, k * L - 0.2, k * L + 3.5, z - 0.05, z + 0.05, bevel=0)
            for q in (-0.35, 3.4):
                m.box("yellow", (11.6, 0.1, 0.1), (-6 + 12 * bay, k * L + q + 0.3, z * 1.9), bevel=0)
    out = Mesh().merge(m, at)
    p.own_mesh(f"tower_{name}", out)
    # plant on the roof
    ry_ = hi * L - 0.2
    for i in range(5):
        p.put("sk_air_unit", at + [-10 + 5 * i + g.random(), ry_, (-1) ** i * (2 + 4 * g.random())], 90 * g.integers(4))
    for x, z in ((-11, 7), (10.5, 6.5), (11, -7)):
        p.put("sk_mast", at + [x, ry_, z], scale=0.8 + 0.6 * g.random())
    p.put("ex_dish", at + [-7, ry_, -5.5], 40 + 200 * g.random(), scale=0.45)
    # pipes down the faces
    for i in range(3):
        z = -8.25 if i % 2 == 0 else 8.25
        y = (lo + 1 + int(g.integers(max(1, hi - lo - 5)))) * L
        x = (-9.5, 8.2, 2.6)[i]
        if name == "a" and i != 1 and y > -18:
            y = -7 * L
        p.put("sk_pipes_16", at + [x, y, z], 180 if z < 0 else 0, solid=False)
    # boxes for tools and air hung on the ends
    for i in range(4):
        s = -1 if i % 2 else 1
        a = at + [s * 13.0, (lo + 2 + 3 * i) * L, -6 + 4 * (i % 3)]
        if name == "a" and s > 0 and a[1] == 0:
            continue  # the ship hall stands there
        p.put("sk_air_unit", a, 90 * s)
        for z in (-0.8, 0.8):  # on two brackets
            out.box("steel_dark", (1.9, 0.08, 0.08), a + [-s * 0.3, -0.04, z], bevel=0)
            out.beam("steel_dark", a + [-s * 1.1, -1.0, z], a + [s * 0.45, -0.06, z], 0.06)


def outside(p):
    frame_b = FRAME_GREY
    tower(p, "a", (0, 0, 0), BOTTOM, TOP, 5, FRAME, range(WALK))
    tower(p, "b", (-27, 0, 37), BOTTOM + 1, TOP + 1, 8, frame_b)
    tower(p, "c", (27, 0, 41), BOTTOM + 2, TOP + 2, 13, FRAME)
    # the mast the towers hang from
    m = Mesh()
    S_ = STATION.pieces
    for i in range(8):
        m.merge(S_["ex_spoke_12"], (0, -26 + 11.6 * i, 32), rx(90), scale=(1.15, 1.15, 0.97), col=False)
    m.collide((5, 96, 5), (0, 15, 32))
    m.cyl("steel_dark", 3.2, 1.2, (0, 60.5, 32), seg=24)
    m.sphere("white_panel", 5.6, (0, 66.4, 32), seg=32, rings=20)
    m.lathe("orange", [(5.55, -0.35), (5.75, -0.35), (5.75, 0.35), (5.55, 0.35)], (0, 66.4, 32), seg=32)
    m.lathe("steel_dark", [(2.2, 5.1), (2.4, 5.1), (2.4, 6.1), (0, 6.2)], (0, 66.4, 32), seg=20)
    m.collide((9, 9, 9), (0, 66.4, 32))
    m.merge(S_["ex_radiator"], (0, 42, 29.2), rz(90), scale=0.9)
    m.merge(S_["ex_radiator"], (0, 42, 34.8), rz(90), scale=0.9)
    # tubes from the mast to each tower, some wound with heat coils
    for a, b in (((0, -10, 8.2), (0, -10, 30)), ((0, 22, 8.2), (0, 22, 30)), ((-15, 6, 36), (-2, 6, 33)), ((-15, -18, 36), (-2, -18, 33)),
                 ((15, 14, 38), (2, 14, 33)), ((15, -14, 38), (2, -14, 33))):
        a, b = np.array(a, float), np.array(b, float)
        m.rod("white_panel", a, b, 1.2, seg=16)
        d = (b - a) / np.linalg.norm(b - a)
        yaw = math.degrees(math.atan2(d[0], d[2]))
        m.merge(S.KIT.pieces["sk_coil"], (a + b) / 2, ry(yaw), scale=(1.15, 1.15, 1.0))
        m.lathe("steel_dark", [(1.2, 0), (2.0, 0), (2.0, 0.4), (1.2, 0.6)], a, align_y(d), seg=20)
    p.own_mesh("mast", m)
    for y, t in ((27, FRAME), (-30, FRAME)):  # lattice ties behind the front tower
        for z in (14, 25):
            p.put("sk_truss_12", (0, y, z), 90, tint=t)
    # docking arms
    p.put("sk_arm_a", (12.2, 17.5, 1), -4)
    p.put("sk_arm_b", (-39.2, -14, 37), 176)
    p.put("sk_arm_b", (12.2, -25.5, -2), 14)
    p.put("sk_arm_a", (39.2, 24, 43), -10)
    # upright heat panels on the left tower
    for i in range(3):
        p.put("ex_radiator", (-35 + 6 * i, 28, 39), rot=ry(0) @ rz(90) @ rx(90), scale=0.8)
    # nameplate on the corner that ships see first
    n = Mesh().merge(S.nameplate(Mesh()), (7.6, 17.4, -9.75), ry(180))
    p.own_mesh("nameplate", n)
    for x in (2, 13):
        p.light((x, 23, -12.5), "#FFE0B8", 5, 9, far=300)
    # roof crane lifting the sold box away
    c = Mesh().merge(S.crane(Mesh()), (6, TOP * L - 0.2, 2.0))
    hx, hy, hz = 6, TOP * L + 6.1, 17.0
    for sx in (-5.6, 5.6):
        for sz in (-1.8, 1.8):
            c.rod("black", (hx, hy - 1.6, hz), (hx + sx, 16.6, hz + sz), 0.05, seg=6)
    c.rod("black", (hx, hy, hz), (hx, hy - 1.6, hz), 0.12, seg=8)
    p.own_mesh("crane", c)
    p.put("sk_box_mixed_a", (6, 13.05, 17.0), 0, tint=PAINT["mustard"])
    aim = np.array([0, -0.75, 1.0])
    p.light((6, 19.5, 9.5), "#EEF1F5", 8, 18, spot=50, aim=aim / np.linalg.norm(aim), far=200)


# ---------------------------------------------------------------- pad
def pad(p):
    x0, x1, z0, z1 = PAD
    for i in range(10):
        for j in range(13):
            p.put("sk_deck_4", (x0 + 2 + 4 * i, 0, -58 + 4 * j))
    m = Mesh()
    for x in (-18, -6, 6, 18):
        m.box("white", (0.5, 1.1, 51), (x, -1.4, -34.5), bevel=0, color=FRAME)
    for z in (-58, -46, -34, -22, -10):
        m.box("white", (40, 0.8, 0.4), (0, -2.2, z), bevel=0, color=FRAME)
    for x in (-11.5, 0, 11.5):
        for z, y in ((-50, -26), (-30, -14)):
            m.beam("white", (x, y, -8.2), (x, -2.4, z), 0.7, color=FRAME)
    m.collide((40, 2.4, 51), (0, -1.6, -34.5))
    # edge: kerb, rail and lamps
    for a, b in (((x0, z1), (x0, z0)), ((x0, z0), (x1, z0)), ((x1, z0), (x1, z1))):
        A, B = np.array([a[0], 0, a[1]], float), np.array([b[0], 0, b[1]], float)
        rail(m, A, B)
        q = ry(90) if a[0] == b[0] else np.eye(3)
        m.box("yellow", (np.linalg.norm(B - A), 0.3, 0.12), (A + B) / 2 + [0, 0, 0], q, bevel=0)
    for x in (-16.1, 16.1):  # close the corners between pad and tower
        rail(m, (x - 3.9, 0, -8.25), (x + 3.9, 0, -8.25))
    # paint: landing ring, number, centre line, walkway
    t = np.radians(np.arange(0, 360, 6))
    for a in t:
        if int(round(math.degrees(a) / 6)) % 5 != 4:
            m.box("yellow", (1.05, 0.006, 0.32), (11 * math.sin(a), 0.004, -36 + 11 * math.cos(a)), ry(math.degrees(a)), bevel=0)
    for z in np.arange(-56, -14, 3.0):
        m.box("paint_white", (0.22, 0.006, 1.8), (0, 0.004, z), bevel=0)
    m.text("paint_white", "1", 5.0, (13.5, 0.002, -52), rx(-90) @ rz(180), depth=0.004)
    for x in (-4.4, -1.6):
        m.box("yellow", (0.12, 0.006, 5.8), (x, 0.004, -11.2), bevel=0)
    for i in range(7):
        m.box("yellow", (2.6, 0.006, 0.3), (-3, 0.0045, -8.7 - 0.8 * i), bevel=0, color=0.8)
    # canopy and sign over the lock
    m.box("white", (6.4, 0.14, 2.4), (-3, 3.1, -9.3), rx(4), bevel=0.02, color=PAINT["mustard"])
    for x in (-5.8, -0.2):
        m.beam("white", (x, 3.7, -8.2), (x, 3.05, -10.3), 0.08, color=FRAME)
    m.merge(S.shop_sign(Mesh(), "ARRIVALS", 4.4, 0.7, "#2B2D2F", "lamp_warm"), (-3, 3.12, -10.47), ry(180))
    m.box("lamp_warm", (3, 0.03, 0.12), (-3, 2.98, -9.2), bevel=0)
    # fuel line from the tower
    m.tube("orange", smooth_path([(-11, 0.12, -8.3), (-12, 0.12, -11), (-16, 0.12, -13), (-17.6, 0.12, -17), (-17.6, 0.12, -21)], 6), 0.09, 8)
    p.own_mesh("pad", m)
    for z in range(-56, -10, 8):
        for x in (x0 + 0.5, x1 - 0.5):
            p.put("sk_pad_lamp", (x, 0, z), solid=False)
    for x in range(-16, 17, 8):
        p.put("sk_pad_lamp", (x, 0, z0 + 0.5), solid=False)
    for x, z, yaw in ((-19, -14, 135), (19, -14, 225), (-19, -57, 40), (19, -57, -40)):
        p.put("sk_floodlight", (x, 0, z), yaw)
        q = ry(yaw) @ np.array([0, -0.62, 1.0])
        p.light((x, 6.8, z), "#EEF1F5", 9, 34, spot=48, aim=q / np.linalg.norm(q), shadow=(x < 0 and z == -14), far=260)
    p.light((-3, 2.8, -9.6), "#FFD3A0", 3, 8, far=120)
    p.put("sk_fuel_post", (-17.6, 0, -22), 90)
    p.point("term_fuel", "terminal", (-16.4, 0, -22), 1.8, yaw=-90, label="Fuel pump")
    # repair gear and goods along the tower wall
    p.put("pr_tool_cart_red", (8.6, 0, -10.2), 170)
    p.put("pr_workbench", (12.6, 0, -9.4), 180)
    p.put("pr_scaffold", (17.4, 0, -20), 90)
    for n, x, y, z, a in (("orange", -8.4, 0, -10, 4), ("teal", -9.9, 0, -10.1, -3), ("white", -9.1, 1.25, -10, 8), ("green", 17.6, 0, -34, 5),
                          ("white", 17.6, 0, -35.6, 0), ("orange", 17.5, 1.25, -34.8, -7), ("teal", -17.5, 0, -44, 3), ("green", -17.4, 0, -45.5, -4)):
        p.put(f"pr_crate_{n}", (x, y, z), a)
    for x, z in ((-5, -13.6), (-1, -13.6), (15.6, -17.4), (15.6, -22.6)):
        p.put("pr_cone", (x, 0, z))
    for z in (-28, -29):
        p.put("pr_drum", (-18.4, 0, z))
    p.volume("pad_1", "pad", (0, 15, -36), (36, 30, 46))
    p.volume("bay_pad_1", "keep_clear", (0, 4.5, -36), (26, 9, 42))
    p.volume("approach", "keep_clear", (0, 40, -180), (60, 80, 240))
    p.volume("gravity_pad", "gravity", (0, 6, -34), (40, 12.6, 52), (0, -9.81, 0))
    p.volume("drop_stackhouse", "job", (3.6, 0.9, -11.2), (3, 1.8, 3))
    p.spawn("pad_1", (0, 0, -36), 0)


# ---------------------------------------------------------------- the well and its walkways
def atrium(p):
    lx, lz = LIFT
    m = Mesh()
    # arrivals floor
    for i in range(6):
        for j in range(2):
            p.put("st_floor_plate", (-10 + 4 * i, 0, -2 + 4 * j))
    m.collide((24, 0.4, 8), (0, -0.4, 0))
    # roof of the well with work lamps
    m.slab("white", -12, 12, WALK * L - 0.35, WALK * L - 0.25, -4, 4, bevel=0, color="#8B8A84")
    m.collide((24, 0.3, 8), (0, WALK * L - 0.2, 0))
    for x in (-9, -3, 3, 9):
        m.box("white", (0.25, 0.3, 8), (x, WALK * L - 0.5, 0), bevel=0, color=FRAME)
    for x in (-10.5, -6, 0, 6, 10.5):
        p.put("st_lamp_panel", (x, WALK * L - 0.4, 0), solid=False)
        p.light((x, WALK * L - 0.8, 0), "#F2EDE4", 3.4, 9, far=90)
    for k in range(1, WALK):
        y = k * L
        for x in range(-10, 12, 4):
            for s in (-1, 1):
                p.put("sk_walk_4", (x, y, s * 3), 180 if s > 0 else 0, tint=FRAME)
        # landings at both ends, and the bridge each stair comes up to
        for a, b in ((-12, -9), (9, 12), (STAIR1 - 2, STAIR1)):
            w = b - a
            m.box("wall_panel_dark", (w - 0.02, 0.03, 3.98), ((a + b) / 2, y - 0.015, 0), bevel=0.005, color=0.75)
            for x in np.linspace(a + 0.04, b - 0.04, 3):
                m.box("white", (0.08, 0.24, 4), (x, y - 0.14, 0), bevel=0, color=FRAME)
            m.collide((w, 0.2, 4), ((a + b) / 2, y - 0.1, 0))
        # rails, leaving the lift gate and the stair ends open
        for s in (-2, 2):
            rail(m, (-9, y, s), (STAIR1 - 2, y, s))
            rail(m, (STAIR1, y, s), (9, y, s))
        rail(m, (STAIR1 - 2, y, -2), (STAIR1 - 2, y, 2))
        for s in (-1, 1):
            rail(m, (STAIR1, y, s * 0.84), (STAIR1, y, s * 2))
            rail(m, (-9, y, s * 0.88), (-9, y, s * 2))
            if k < WALK - 1:
                rail(m, (9, y, s * 0.84), (9, y, s * 2))
        if k == WALK - 1:
            rail(m, (9, y, -2), (9, y, 2))
        else:  # the lift runs straight through from bottom to top
            rail(m, (-9, y, -0.88), (-9, y, 0.88))
        for x in (-9, -3, 0.2, 6.5):
            for s in (-1, 1):
                p.put("sk_tube_lamp", (x, y - 0.27, s * 3), solid=False)
        for x in (-8, 0, 8):
            p.light((x, y - 0.5, -2.6 if (k + x // 8) % 2 else 2.6), "#FFD3A0", 2.0, 7, far=60)
    for k in range(WALK - 1):
        p.put("sk_stair_4", (STAIR0, k * L, 0), 90)
    # lift cage: posts and mesh on three sides, a gate at each end
    w = 1.42
    for x in (lx - w, lx + w):
        for z in (lz - w, lz + w):
            m.box("yellow", (0.1, WALK * L - 0.5, 0.1), (x, (WALK * L - 0.5) / 2, z), bevel=0)
    h = WALK * L - 0.6
    for at, q, W in (((lx, 0, lz - w), 0, 2 * w), ((lx, 0, lz + w), 0, 2 * w), ((lx + w, 0, lz), 90, 2 * w)):
        for i in range(13):
            m.box("yellow", (0.03, h, 0.03), np.array(at, float) + ry(q) @ np.array([W * ((i + 1) / 14 - 0.5), h / 2, 0]), ry(q), bevel=0)
        for k in range(9):
            m.box("yellow", (W, 0.05, 0.05), np.array(at, float) + [0, 0.05 + k * 1.9, 0], ry(q), bevel=0)
        m.collide((W, h, 0.08), np.array(at, float) + [0, h / 2, 0], ry(q))
    for a, b in ((0.0, 0.0), (WALK - 1, 0.0)):  # beside the bottom gate
        y = a * L
        for s in (-1, 1):
            m.collide((0.08, 1.2, 0.56), (lx - w, y + 0.6, s * 1.14))
    m.box("yellow", (0.06, 0.06, 2 * w), (lx - w, 2.3, lz), bevel=0)
    # the platform runs on past the cage to meet the top landing
    q = Mesh()
    q.box("steel_dark", (2.6, 0.14, 2.6), (0, -0.07, 0), bevel=0)
    q.box("wall_panel_dark", (2.3, 0.01, 2.3), (0, 0.0, 0), bevel=0)
    for s in (-1, 1):
        q.box("yellow", (0.14, 0.012, 2.6), (s * 1.23, 0.0, 0), bevel=0)
    q.box("steel_dark", (0.2, 0.012, 0.2), (1.0, 0.006, 1.05), bevel=0)
    q.box("yellow", (0.09, 1.0, 0.09), (1.0, 0.5, 1.05), bevel=0.01)
    tilt = ry(-90) @ rx(-35)
    face = lambda a, b, d: np.array([0.99, 1.06, 1.05]) + tilt @ np.array([a, b, d])
    q.box("steel_dark", (0.2, 0.26, 0.06), face(0, 0, 0), tilt, bevel=0.01)
    for i, (c_, w_) in enumerate((("green", "UP"), ("black", "DOWN"), ("red", "STOP"))):
        q.cyl("steel_bright", 0.026, 0.006, face(-0.045, 0.075 - 0.075 * i, 0.03), tilt @ rx(90), seg=20)
        q.cyl(c_, 0.021, 0.016, face(-0.045, 0.075 - 0.075 * i, 0.03), tilt @ rx(90), seg=20)
        q.text("paint_white", w_, 0.022, face(0.035, 0.065 - 0.075 * i, 0.03), tilt, 0.0008)
    q.collide((2.6, 0.14, 2.6), (0, -0.07, 0))
    p.moving("lift_stack", "lift", q, (lx, 0.012, lz), (0, (WALK - 1) * L - 0.012, 0), 7.0, radius=2.6, use_at=(lx - 0.6, 0, lz))
    gate = KIT.pieces["sk_gate"]
    p.moving("door_lift_low", "door", Mesh().merge(gate), (lx - w - 0.125, 0.02, lz), (0, 0, 1.75), 0.8, yaw=90, radius=1.8,
             use_at=(lx - w - 0.7, 0, lz))
    p.moving("door_lift_high", "door", Mesh().merge(gate), (-9.13, (WALK - 1) * L + 0.02, lz), (0, 0, 1.75), 0.8, yaw=90, radius=1.8,
             use_at=(-9.8, (WALK - 1) * L, lz))
    # sill between the top landing and the platform
    m.box("steel_dark", (0.36, 0.08, 2.6), (lx - 1.45, (WALK - 1) * L - 0.05, lz), bevel=0)
    m.collide((0.36, 0.1, 2.6), (lx - 1.45, (WALK - 1) * L - 0.05, lz))
    for x in (-11.78, 11.78):  # posts that cover the seam where the end walls meet the boxes
        for z in (-4.03, 4.03):
            m.box("steel_dark", (0.2, 15.4, 0.2), (x, 7.7, z), bevel=0)
    # level numbers on the blank end wall
    for k, was in enumerate((6, 7, 12, 9)):
        m.merge(S.level_sign(Mesh(), 9 + k, was), (-11.7, k * L + 1.7, 2.9), ry(90))
        for a, b, c_, d in ((-3.95, -2.9, 0, 3.6), (-2.9, -1.5, 0, 1.2), (-2.9, -1.5, 2.4, 3.6), (-1.5, 3.95, 0, 3.6)):  # lining, with the end wall's window in it
            m.slab("white", -11.76, -11.7, k * L + c_, k * L + d, a, b, bevel=0, color="#8B8A84")
        for a, b, c_, d in ((-2.96, -2.9, 1.14, 2.46), (-1.5, -1.44, 1.14, 2.46), (-2.9, -1.5, 1.14, 1.2), (-2.9, -1.5, 2.4, 2.46), (-2.215, -2.185, 1.2, 2.4)):
            m.slab("steel_dark", -11.76, -11.67, k * L + c_, k * L + d, a, b, bevel=0)
    # the landing behind the low lift gate: where people wait, and where parcels are left
    w_ = Mesh()

    def landing(w):  # on the end wall, +x along it is north
        D.pinboard(w, 0.0, 1.62, 1.25, 0.72, ["lift", "rent", "moving", "key", "med"])
        D.lamp(w, 0.0, 2.4)
        D.extinguisher(w, -0.95)
        D.clock(w, 1.1, 2.15, hour=9.2)

    D.wall(w_, -11.7, 0.0, 90, landing)
    D.wall(w_, -11.7, -3.35, 90, lambda w: (D.trunk(w, 0, color="#9A7A40", size=(0.8, 0.4, 0.46), z=0.28), D.trunk(w, 0.04, 0.4, "#355B4E", (0.6, 0.3, 0.38), z=0.26)), solid=(0.85, 0.7, 0.55))
    D.wall(w_, -11.7, 1.75, 90, lambda w: D.jerrycans(w, 0, 3), solid=(0.95, 0.42, 0.3))
    p.own_mesh("landing_things", w_, far=60, shadow=False)
    p.put("pr_bench", (-11.42, 0, 0), 90)
    p.light((-11.0, 2.3, 0), "#FFD3A0", 1.8, 5.0, far=50)
    # washing, bulbs, cables and a drop of old pipes in the open part of the well
    p.own_mesh("atrium", m)
    c = Mesh()
    def eye(at, top):  # an eye bolt that a line is tied to
        c.rod("steel", at, (at[0], top, at[2]), 0.007, seg=8)
        c.cyl("steel", 0.022, 0.008, (at[0], top - 0.008, at[2]), seg=12)
    for i, (y, x) in enumerate(((7.6, -2.4), (11.6, -1.6), (11.6, 6.4), (15.1, -3.0))):
        p.put("sk_washing" + ("_b" if i % 2 else ""), (x, y, 0), 90, solid=False)
        for z in (-2, 2):
            eye((x, y, z), y + 0.16 if y < 15 else 15.36)
    for y, z in ((3.45, -1.2), (7.45, 1.2), (11.45, -1.2)):  # from the lift cage to the landing the stair comes up to
        p.put("sk_bulbs_8", (-1.98, y, z), solid=False)
        eye((2.02, y, z), y + 0.3)
        c.box("steel_dark", (0.03, 0.05, 0.44), (-5.965, y, z), bevel=0.004)
    for a, b, s in (((-5.8, 7.72, -2.04), (1.7, 7.72, 2.04), 0.4), ((-5.8, 11.72, 2.04), (8.8, 11.72, -2.04), 0.7), ((-9, 15.37, -2), (9, 15.37, 2), 0.5)):
        c.tube("rubber", catenary(a, b, s, 24), 0.016, 8)
        for e in (a, b):
            c.box("steel_dark", (0.07, 0.05, 0.05), e, bevel=0.005)
    for z in (-2.35, 2.35):  # water and air under the first walkway, from end wall to end wall
        for mat, r, dz in (("steel", 0.05, 0), ("red", 0.03, 0.12)):
            c.rod(mat, (-11.85, 3.66, z + dz), (11.95, 3.66, z + dz), r, seg=16)
            for x in (-11.69, 11.72):
                c.rod("steel_dark", (x - 0.012, 3.66, z + dz), (x + 0.012, 3.66, z + dz), r + 0.03, seg=20, caps=True)
        for i in range(12):
            x = -11.32 + 2 * i + (0.0 if i % 2 else 0.68 - 0.02)
            c.box("steel_dark", (0.03, 0.012, 0.25), (x, 3.602, z + 0.05), bevel=0)
            for dz in (-0.07, 0.17):
                c.rod("steel_dark", (x, 3.6, z + dz), (x, 3.97, z + dz), 0.006, seg=6)
    # hand-painted banner down the well, hung from a batten on two ropes, with a bar in its hem
    c.sheet("cloth", lambda u, v: (-5.4 + 1.5 * u, 14.6 - 6.2 * v, -1.7 + 0.012 * math.sin(5 * u + 7 * v)), 12, 30, color="#8E3B2C")
    for y in (14.6, 8.4):
        c.rod("steel_dark", (-5.46, y, -1.7), (-3.84, y, -1.7), 0.022, seg=14, caps=True)
    c.box("white", (6.0, 0.08, 0.08), (-6, 15.32, -1.7), bevel=0, color=FRAME)
    for x in (-5.3, -4.0):
        c.rod("black", (x, 14.6, -1.7), (x, 15.3, -1.7), 0.007, seg=8)
    for s in (0, 1):
        for i, w_ in enumerate(("ROOMS", "BY THE", "HOUR")):
            c.text("paint_white", w_, 0.3, (-4.65, 13.3 - 0.6 * i, -1.7 + (0.016 if s == 0 else -0.016)), ry(180 * s), depth=0.006)
    p.own_mesh("well_dressing", c, solid=False)


# ---------------------------------------------------------------- boxes you can enter
def box_room(p, level, row, x, color, w=6.0, **k):
    """One walkable box in its own model, so far ones can be skipped."""
    u = Unit(p, level, row, x)
    m = Mesh()
    u.add(m, S.shell(Mesh(), w, PAINT[color], **k))
    return u, m


def sign(u, m, text, **k):
    u.add(m, S.shop_sign(Mesh(), text, **k), 0, 3.17, 0.05)


def arrivals(p):
    """Level 9: lock, suit room, repair, front desk and shop."""
    # lock
    u, m = box_room(p, 0, 0, -3, "mustard", floor="wall_panel_dark", lining="white_panel", back="door", header=False)
    for s in (-1, 1):  # inner wall with the second door
        m.slab("white_panel", *sorted((-3 + s * 0.92, -3 + s * 2.9)), 0, 3.2, -4.16, -4.02, bevel=0)
        m.box("yellow", (0.1, 2.5, 0.2), (-3 + s * 0.96, 1.25, -4.09), bevel=0)
        p.collide((1.98, 3.2, 0.14), (-3 + s * 1.91, 1.6, -4.09))
        p.put("sk_lock_panel", (-3 + s * 2.88, 0, -6.4), -90 * s, solid=False)
    m.box("yellow", (2.0, 0.1, 0.2), (-3, 2.46, -4.09), bevel=0)
    m.slab("steel_satin", -3.9, -2.1, -0.04, 0.0, -8.0, -7.8, bevel=0)  # the threshold: pad and floor run flush under the outer door
    m.slab("white_panel", -4, -2, 2.52, 3.2, -4.16, -4.02, bevel=0)
    m.slab("white", -6, 0, 3.15, 3.75, -4.1, -3.95, bevel=0, color=PAINT["mustard"])
    p.collide((2, 0.7, 0.14), (-3, 2.86, -4.09))
    u.add(m, S.shop_sign(Mesh(), "TO THE PAD", 3.2, 0.5, "#A9823C", "black"), 0, 2.62, 0.02)
    p.own_mesh("box_lock", m)
    p.moving("door_lock_out", "door", S.lock_leaf(Mesh()), (-3, 0.02, -7.69), (1.9, 0, 0), 1.6, yaw=180, radius=2.2, use_at=(-3, 0, -7.9))
    p.moving("door_lock_in", "door", S.lock_leaf(Mesh()), (-3, 0.02, -4.31), (1.9, 0, 0), 1.6, radius=2.2, use_at=(-3, 0, -4.1))
    u.light(energy=2.5, color="#F2EDE4")

    # suit room
    u, m = box_room(p, 0, 0, -9, "green", floor="wall_panel_dark", lining="white_panel", back="window")
    sign(u, m, "SUITS & AIR")
    p.own_mesh("box_suits", m)
    q = Mesh()  # air bottles standing in a rack on the back wall, suits on a rail, helmets on the shelf over them
    for i in range(6):
        Q.gas_bottle(q, (-2.62 + 0.27 * i, 0.03, -3.58), 0, "#4C5A66" if i % 2 else "#B8923A", 1.0, 0.1, "#D8D2C4")
    q.box("steel_dark", (1.7, 0.03, 0.34), (-1.945, 0.015, -3.6), bevel=0.003)
    for y in (0.35, 0.7):
        for z in (-3.705, -3.455):
            q.box("steel_satin", (1.68, 0.03, 0.012), (-1.945, y, z), bevel=0.002)
        for i in range(7):
            q.box("steel_satin", (0.012, 0.03, 0.25), (-2.755 + 0.27 * i, y, -3.58), bevel=0)
    for x in (-2.78, -1.11):
        for z in (-3.7, -3.46):
            q.box("steel_dark", (0.03, 0.74, 0.03), (x, 0.37, z), bevel=0.002)
    q.box("timber_pale", (0.42, 0.03, 2.3), (-2.66, 1.86, -1.75), bevel=0.004)
    for z in (-2.8, -1.75, -0.7):
        q.box("steel_dark", (0.4, 0.03, 0.02), (-2.67, 1.83, z), bevel=0)
        q.beam("steel_dark", (-2.86, 1.55, z), (-2.5, 1.82, z), 0.02)
    q.rod("steel_clean", (-2.55, 1.72, -2.85), (-2.55, 1.72, -0.65), 0.013, seg=14, caps=True)
    for z in (-2.8, -1.75, -0.7):
        q.rod("steel_clean", (-2.55, 1.72, z), (-2.55, 1.83, z), 0.006, seg=8)
    for i in range(5):
        z = -2.62 + 0.42 * i
        hanger = Mesh().tube("steel_clean", smooth_path([(0, 0.0, 0), (0.012, 0.022, 0), (0, 0.04, 0), (-0.014, 0.024, 0)], 4), 0.0025, 6)
        hanger.tube("timber_pale", smooth_path([(0, -0.09, -0.19), (0, -0.045, -0.1), (0, -0.02, 0), (0, -0.045, 0.1), (0, -0.09, 0.19)], 4), 0.011, 8)
        hanger.rod("steel_clean", (0, -0.03, 0), (0, 0.0, 0), 0.0025, seg=6)
        q.merge(hanger, (-2.55, 1.695, z), rz(0) @ ry(90))
        q.merge(garment(dye=("#B5602F", "#C9C2B4", "#4F6A74", "#B5602F", "#C9C2B4")[i], detail=2), (-2.55, 1.645, z), ry(180 if i % 2 else 0))
    for i, z in enumerate((-2.45, -1.75, -1.05)):
        h = gear(("armour/ostrell_light_helmet", "armour/dray_light_helmet", "armour/ostrell_light_helmet")[i])
        lo, hi = h.bounds()
        q.merge(h, np.array([-2.66, 1.875, z]) - ry(-80) @ np.array([(lo[0] + hi[0]) / 2, lo[1], (lo[2] + hi[2]) / 2]), ry(-80))
    p.own_mesh("suit_store", Mesh().merge(q, u.at(0, 0, 0), u.r), far=25, shadow=False)
    p.collide((1.75, 1.05, 0.36), u.at(-1.945, 0.52, -3.6))
    p.collide((0.62, 2.1, 2.3), u.at(-2.56, 1.05, -1.75))
    for z in (-0.95, -2.2):
        u.put("pr_locker", 2.63, z, -90)
    u.put("pr_bench", 0.3, -1.6, 90)
    u.light()

    # repair
    for x, c in ((3, "navy"), (9, "brick")):
        u, m = box_room(p, 0, 0, x, c, floor="wall_panel_dark", lining="wall_panel", sides=(x == 3, x == 9))
        if x == 3:
            u.add(m, S.shop_sign(Mesh(), "REPAIRS WHILE YOU SLEEP", 7.0, 0.55, "#33496A"), 3, 3.17, 0.05)
        p.own_mesh(f"box_repair_{x}", m)
        u.light(color="#F2EDE4", energy=2.6)
    u = Unit(p, 0, 0, 6)
    u.put("pr_workbench", -4.3, -3.39)
    u.put("pr_workbench", -1.6, -3.39)
    u.put("pr_tool_cart_teal", 0.6, -3.3, 8)
    u.put("pr_tool_cart_yellow", 5.3, -1.6, -90)
    u.put("sk_shelf_a", 2.4, -3.8)
    u.put("sk_shelf_b", 4.5, -3.8)
    u.put("pr_drum", -5.4, -2.0)
    u.put("pr_tool_cart_red", -2.9, -1.3, 100)
    u.put("pr_crate_orange", -4.9, -0.9, 8, scale=0.8)
    u.put("sk_counter", 2.6, -1.1)
    p.point("term_repair", "terminal", u.at(2.6, 0, -0.1), 1.5, label="Ship repair")
    u.spawn("npc_repair", 2.6, -2.0, 180)

    # front desk
    for x, c in ((3, "red"), (9, "cream")):
        u, m = box_room(p, 0, 1, x, c, lining="timber_pale", back="wall" if x == 3 else "window", sides=(x == 9, x == 3))
        if x == 3:
            u.add(m, S.shop_sign(Mesh(), "FRONT DESK  ROOM, STORAGE OR LOST", 9.0, 0.55, "#8E3B30"), -3, 3.17, 0.05)
        u.light(energy=2.6)
        p.own_mesh(f"box_desk_{x}", m)
    u = Unit(p, 0, 1, 6)  # local +x runs to world -x
    u.put("sk_counter", 1.2, -1.7)
    u.put("sk_counter", 3.7, -1.7)
    b = S.shop_sign(Mesh(), "FRONT DESK", 1.7, 0.27, "#8E3B30")
    p.own_mesh("desk_board", Mesh().merge(b, u.at(1.2, 0.48, -1.36), u.r), solid=False, far=40, shadow=False)
    u.put("sk_boxmap", 2.6, -3.8, y=1.1, solid=False)
    u.put("pr_locker", 0.2, -3.55)
    u.put("sk_jobboard", 5.88, -1.6, -90, y=1.0, solid=False)
    u.put("pr_bench", -4.0, -3.2)
    u.put("pr_bench", -2.0, -3.2)
    u.put("sk_tub", -5.4, -3.2)
    u.put("sk_vending", -5.88, -1.2, 90)
    k = Mesh()  # key hooks beside the map
    g = np.random.default_rng(6)
    k.box("timber_dark", (0.9, 1.1, 0.02), (0, 0.55, 0.01), bevel=0.005)
    for i in range(7):
        for j in range(6):
            at, n = (-0.36 + 0.12 * i, 0.2 + 0.16 * j, 0.02), str(101 + 7 * j + i + 90 * (j // 2))
            k.text("paint_white", n, 0.013, (at[0], at[1] + 0.018, 0.02), depth=0.0005)
            if g.random() < 0.7:
                Q.key(k, at, ("#33604F", "#33496A", "#8E3B2C")[j // 2], n, 10 * g.random() - 5)
            else:
                k.tube("steel_clean", [at, np.array(at) + [0, -0.002, 0.016], np.array(at) + [0, 0.008, 0.022]], 0.002, 5)
    p.own_mesh("key_hooks", Mesh().merge(k, u.at(5.0, 1.2, -3.8), u.r), solid=False, far=20, shadow=False)
    p.point("term_rooms", "terminal", u.at(1.2, 0, -0.7), 1.5, yaw=180, label="Front desk")
    p.point("term_jobs", "terminal", u.at(4.9, 0, -0.55), 1.3, yaw=90, label="Job board")
    u.spawn("npc_fen", 1.4, -2.7, 180)

    # shop: two boxes knocked together
    for x, c in ((-9, "green"), (-3, "navy")):
        u, m = box_room(p, 0, 1, x, c, sides=(x == -3, x == -9))
        if x == -3:
            u.add(m, S.shop_sign(Mesh(), "CHEAPER GOODS", 6.4, 0.55, "#33604F"), 3, 3.17, 0.05)
        u.light(energy=2.6)
        p.own_mesh(f"box_shop_{x + 12}", m)
    u = Unit(p, 0, 1, -6)
    for i in range(5):
        u.put(f"sk_shelf_{'abc'[i % 3]}", -4.6 + 2.05 * i, -3.8)
    for x, n in ((-3.2, "b"), (-1.1, "c")):  # island, two shelves back to back
        u.put(f"sk_shelf_{n}", x, -1.65)
        u.put("sk_shelf_a", x, -1.655, 180)
    u.put("sk_counter", 3.6, -1.6)
    for x, z, c in ((-5.2, -0.6, "orange"), (5.3, -3.2, "green")):
        u.put(f"pr_crate_{c}", x, z, 5, scale=0.62)
    p.point("term_shop", "terminal", u.at(3.6, 0, -0.6), 1.5, yaw=180, label="Shop")
    u.spawn("npc_shop", 3.6, -2.5, 180)

    # the floor between
    for x, z, a in ((-2.6, 0.9, 0), (-2.6, -0.9, 0), (0.4, 0, 90)):
        p.put("pr_bench", (x, 0, z), a)
    for x, z in ((-4.6, 0.0), (1.6, 1.2), (1.6, -1.2)):
        p.put("sk_tub", (x, 0, z), 70 * x)
    p.put("pr_crate_white", (6.6, 0, 1.45), 0, scale=0.72)
    p.put("pr_crate_teal", (5.4, 0, 1.45), 6, scale=0.72)


def food(p):
    """Level 10: noodles, washing machines, and shut rooms."""
    for x, c in ((-9, "mustard"), (-3, "brown")):
        u, m = box_room(p, 1, 1, x, c, back="window", sides=(x == -3, x == -9))
        if x == -3:
            u.add(m, S.shop_sign(Mesh(), "HOT BOWL", 4.4, 0.55, "#8E3B30"), 3, 3.17, 0.05)
        u.light(energy=2.6, color="#FFD8AC")
        p.own_mesh(f"box_food_{x + 12}", m)
    u = Unit(p, 1, 1, -6)
    u.put("sk_noodle_bar", 2.9, -2.6)
    for i in range(4):
        u.put("sk_stool", 1.4 + 1.0 * i, -1.2)
    for x in (-1.3, -3.2, -5.0):
        u.put("sk_table", x, -2.4)
        u.put("sk_stool", x, -1.65)
        u.put("sk_stool", x, -3.15)
    p.point("term_food", "terminal", u.at(2.9, 0, -1.5), 1.6, yaw=180, label="Hot food")
    p.point("seat_noodle_1", "seat", u.at(1.4, 0, -1.2), 1.2, yaw=180)
    p.point("seat_noodle_2", "seat", u.at(4.4, 0, -1.2), 1.2, yaw=180)
    u.spawn("npc_cook", 2.6, -3.3, 180)

    u, m = box_room(p, 1, 0, 3, "cream", floor="tile_white", lining="tile_white")
    sign(u, m, "LAUNDRY", w=3.4, paint="#33496A")
    p.own_mesh("box_laundry", m)
    for i in range(6):
        u.put("sk_washer" + ("_b" if i % 2 else ""), -2.5 + 0.63 * i, -3.8)
        u.put("sk_washer" + ("" if i % 2 else "_b"), -2.5 + 0.63 * i, -3.8, y=0.9)
    q = Mesh()  # rack that carries the upper row, the water main, and a folding table
    q.box("steel_dark", (3.86, 0.03, 0.6), (-0.925, 0.88, -3.5), bevel=0.003)
    for i in range(7):
        q.box("steel_dark", (0.02, 1.8, 0.03), (-2.815 + 0.63 * i, 0.9, -3.76), bevel=0)
    for r, y in ((0.025, 1.92), (0.018, 1.99)):
        q.rod("steel_clean", (-3.0, y, -3.74), (1.02, y, -3.74), r, seg=14)
        q.tube("steel_clean", [(1.0, y, -3.74), (1.02, y, -3.74), (1.02, y, -3.82)], r, 14)
    q.box("steel_satin", (0.62, 0.03, 1.5), (2.55, 0.88, -2.9), bevel=0.004)
    for z in (-3.6, -2.2):
        for x in (2.28, 2.82):
            q.box("steel_dark", (0.03, 0.87, 0.03), (x, 0.435, z), bevel=0.002)
    q.box("steel_satin", (0.56, 0.02, 1.4), (2.55, 0.25, -2.9), bevel=0)
    for i, z in enumerate((-3.45, -3.05, -2.6)):
        Q.folded(q, (2.55, 0.895, z), 90, (0.34, 0.1 + 0.05 * i, 0.3), [S.GOODS[i], "#D9D2C0", S.GOODS[i + 3]], 4 + i, i)
    for i, z in enumerate((-3.3, -2.6)):  # baskets
        q.lathe("plastic", [(0, 0.012), (0.17, 0.012), (0.18, 0.0), (0.225, 0.3), (0.235, 0.31), (0.225, 0.32), (0.19, 0.02), (0, 0.02)], (2.55, 0.26, z), seg=28, color=S.GOODS[2 + 3 * i])
        Q.folded(q, (2.55, 0.285, z), 30, (0.26, 0.2, 0.24), [S.GOODS[4 - i], "#C9C0AF"], 5, 7 + i)
    p.own_mesh("laundry_fit", Mesh().merge(q, u.at(0, 0, 0), u.r), far=30, shadow=False)
    p.collide((0.66, 1.0, 1.54), u.at(2.55, 0.5, -2.9))
    u.put("pr_bench", -1.0, -0.9)
    u.put("sk_washing", 0.0, -2.3, y=3.185, solid=False)
    u.light(color="#F2EDE4", energy=2.4)


def rooms(p):
    """Level 11: two rooms to let and the shared store."""
    for i, (x, c, n) in enumerate(((3, "red", "417"), (9, "navy", "212"))):
        u, m = box_room(p, 2, 1, x, c, back="window", window=(-2.5, 0.4), front="door", lining="timber_pale" if i == 0 else "white_panel")
        m.merge(S.shop_sign(Mesh(), n, 0.7, 0.36, "#C9C5B8", "black"), u.at(-2.62, 1.6, 0.02), u.r)
        m.slab("cloth", *sorted((u.at(-0.9, 0, 0)[0], u.at(1.3, 0, 0)[0])), u.y + 0.002, u.y + 0.014, 5.0, 6.8, bevel=0,
               color=["#6E3B2C", "#4F6A74"][i])
        p.own_mesh(f"box_room_{i + 1}", m)
        u.put("sk_bunk", 1.7, -3.8)
        u.put("sk_kitchenette", 2.88, -1.4, -90)
        u.put("sk_table", -0.9, -3.2)
        u.put("sk_stool", -0.2, -3.0)
        u.put("pr_locker", -2.63, -2.6, 90)
        p.moving(f"door_room_{i + 1}", "door", S.room_leaf(Mesh(), [0.62, 0.4][i]), u.at(-1.6, 0.02, 0.12), u.r @ np.array([1.28, 0, 0]), 0.8,
                 yaw=180, radius=1.8, use_at=u.at(-1.6, 0, 0.2))
        p.point(f"bed_{i + 1}", "bed", u.at(1.7, 0, -2.4), 1.5, yaw=180, label="Sleep")
        u.light(energy=1.8)
        u.spawn(f"room_{i + 1}", -1.0, -2.0, 0)
        crew_room(p, u, i)
    u, m = box_room(p, 2, 0, -9, "brown", lining="wall_panel")
    sign(u, m, "LEFT BEHIND", w=3.6, paint="#74797C")
    p.own_mesh("box_lost", m)
    for i in range(2):
        u.put(f"sk_shelf_{'cb'[i]}", -1.7 + 2.05 * i, -3.8)
    u.put("pr_crate_teal", 2.2, -3.0, 12, scale=0.8)
    u.put("pr_crate_orange", 2.1, -1.8, -6, scale=0.8)
    u.put("sk_stool", -2.4, -1.2)
    u.light()


def crew_room(p, u, i):
    """The two let rooms: what each lodger has on the walls, and a lamp and mat at the door."""
    m = Mesh()

    def side(e, z, draw):  # on the end wall at local x = 2.88 e, its middle at local z
        at = u.at(2.88 * e, 0, z)
        D.wall(m, at[0], at[2], u.yaw - 90 * e, draw, y=u.y)

    def by_locker(w):  # +x along it is towards the back
        a = D.hooks(w, -0.35, 0.9, n=3)
        D.coat(w, a[0], ["#B5602F", "#5F7F62"][i], seed=41 + i)
        if i == 0:  # a rigger: harness bag, helmet cap, boots
            D.satchel(w, a[2])
            D.boots(w, -0.5)
            D.pinboard(w, 0.55, 1.5, 0.6, 0.6, ["crane", "haul", "sorry"])
            D.shelf(w, 0.15, 2.1, 1.5, [D.tote(-0.4, "ROPE", "#B8923A"), D.tin(0.15, "GREASE"), D.mug(0.5)])
        else:  # a night clerk: books, a clock, a case not yet unpacked
            D.cap(w, a[2], "#33496A")
            D.clock(w, 0.55, 1.85, hour=11.4)
            D.shelf(w, 0.4, 1.35, 0.9, [D.books(-0.4, 9, 5), D.potted(0.28, 0.55, 8)])
            D.picture(w, -0.35, 2.2, 0.7, 0.45, 2)
            D.trunk(w, 0.45, color="#33604F")

    def by_bunk(w):  # +x along it is towards the front
        D.picture(w, 0.0, 2.15, 0.8, 0.5, 0 if i == 0 else 1)
        if i == 1:
            D.shelf(w, 0.0, 1.6, 0.9, [D.carton(-0.18, "TAPES", 2, (0.26, 0.18, 0.18)), D.bottles(0.15, 2, "#6B4A5A")])

    side(-1, -1.15, by_locker)
    side(1, -3.05, by_bunk)
    door = u.at(-1.6, 0, 0.0)  # outside: a lamp over the door and a mat, so the front is not one dark sheet
    D.wall(m, door[0], door[2], u.yaw, lambda w: D.lamp(w, 0, 2.6), y=u.y)
    at = u.at(-1.6, 0.008, 0.46)
    m.box("rubber", (1.0, 0.016, 0.52), at, u.r, bevel=0.004)
    for e in (-0.16, 0, 0.16):
        m.box("cloth", (0.9, 0.003, 0.05), at + u.r @ np.array([0, 0.0095, e]), u.r, bevel=0, color="#8A6A42")
    p.own_mesh(f"crew_{i + 1}", m, far=60, shadow=False)
    p.light(u.at(-1.6, 2.45, 0.5), "#FFD3A0", 1.2, 3.8, far=45)


def storage(p):
    """Level 12: storage, and the gap the sold box left."""
    for x, c in ((-9, "grey"), (-3, "green")):
        u, m = box_room(p, 3, 0, x, c, floor="wall_panel_dark", lining="wall_panel", sides=(x == -9, x == -3))
        if x == -9:
            u.add(m, S.shop_sign(Mesh(), "STORAGE BY THE CRATE", 6.6, 0.55, "#74797C"), 3, 3.17, 0.05)
        u.light(color="#F2EDE4", energy=2.4)
        p.own_mesh(f"box_store_{x + 12}", m)
    u = Unit(p, 3, 0, -6)
    g = np.random.default_rng(15)
    for i in range(7):
        for j in range(2 if i not in (2, 5) else 1):
            u.put(f"pr_crate_{['green', 'orange', 'white', 'teal'][g.integers(4)]}", -5.0 + 1.42 * i, -3.05, 6 * g.random() - 3, y=1.25 * j)
    u.put("pr_crate_orange", 4.4, -1.6, 20)
    u.put("sk_shelf_c", 5.86, -2.75, -90)  # against the end wall of the second box
    q = Mesh()  # what the stores are worked with: a hoist on a rail, and the tally by the terminal
    y = 3 * L
    q.box("steel_dark", (14.4, 0.1, 0.09), (-6.9, y + 3.12, -6.6), bevel=0.004)
    for x in np.linspace(-13.9, 0.1, 6):
        x = min(max(x, -11.7), -0.3)
        q.box("steel_dark", (0.07, 0.07, 0.2), (x, y + 3.165, -6.6), bevel=0.004)
    for x0, drop in ((-3.9, 0.75), (-9.6, 0.5)):
        q.box("yellow", (0.3, 0.14, 0.2), (x0, y + 3.0, -6.6), bevel=0.02)
        for e in (-0.035, 0.035):
            q.rod("steel_dark", (x0 + e, y + 2.93, -6.6), (x0 + e, y + 2.93 - drop, -6.6), 0.006, seg=6)
        q.box("yellow", (0.14, 0.09, 0.07), (x0, y + 2.9 - drop, -6.6), bevel=0.02)
        q.tube("steel_dark", [(x0, y + 2.86 - drop, -6.6), (x0, y + 2.79 - drop, -6.6), (x0 + 0.04, y + 2.75 - drop, -6.6), (x0 + 0.08, y + 2.78 - drop, -6.6),
                              (x0 + 0.075, y + 2.82 - drop, -6.6)], 0.012, 8)

    def tally(w):  # +x along it is to the south, out to the atrium
        D.pinboard(w, -0.2, 1.6, 0.95, 0.66, ["stacker", "haul", "crane", "fuel"])
        D.clock(w, -0.2, 2.35, hour=3.2)
        a = D.hooks(w, 0.9, 0.7, n=2)
        D.coat(w, a[0], "#B8923A", long=0.85, seed=51)
        D.boots(w, a[1])
        D.extinguisher(w, -0.62)

    D.wall(q, -0.12, -5.0, -90, tally, y=y)
    p.own_mesh("store_fit", q, far=45, shadow=False)
    u.put("pr_terminal_storage", 3.2, -1.2, 0)
    p.point("term_storage", "terminal", u.at(3.2, 0, -0.4), 1.5, label="Storage")
    # the gap: a clear wall, tape, and a notice
    m = Mesh()
    y = 3 * L
    m.box("glass", (11.6, 3.3, 0.03), (6, y + 1.75, 4.2), bevel=0)
    m.collide((12, 3.8, 0.2), (6, y + 1.8, 4.25))
    for i in range(7):
        m.box("steel_dark", (0.12, 3.5, 0.18), (0.1 + 1.965 * i, y + 1.7, 4.2), bevel=0)
    for q in (0.05, 3.5):
        m.box("steel_dark", (11.8, 0.16, 0.2), (6, y + q, 4.2), bevel=0)
    for i in range(24):
        m.box("yellow" if i % 2 else "black", (0.5, 0.12, 0.012), (0.3 + 0.5 * i, y + 1.12, 4.104), bevel=0)
    m.merge(S.shop_sign(Mesh(), "SOLD  MIND THE GAP", 4.6, 0.6, "#8E3B30"), (6, y + 2.3, 4.105), ry(180))
    p.own_mesh("sold_gap", m)
    p.light((6, y + 3.0, 6.0), "#EEF1F5", 1.6, 9, far=80)
    for x in (4.4, 7.6):
        p.put("pr_bench", (x, y, 3.5))
        p.point(f"seat_gap_{1 if x < 6 else 2}", "seat", (x, y, 3.0), 1.2, yaw=180)
    p.put("sk_tub", (10.9, y, 3.4), 30)
    q = Mesh()
    for x, c in ((4.4, "#B5602F"), (7.6, "#4F6A74")):  # a pad on each bench, and what was left there
        q.box("cloth", (0.62, 0.05, 0.36), (x - 0.45, y + 0.495, 3.5), bevel=0.018, color=c)
        Q.bottle(q, (x + 0.55, y + 0.47, 3.55), 0, "#5F7F62", h=0.24, r=0.04)
        D.P.mug(q, (x + 0.38, y + 0.47, 3.4), 40, "#D9D2C0")
    for x in (4.03, 7.96):  # lamps on the mullions: the walk under the gap was the darkest in the house
        D.wall(q, x, 4.11, 180, lambda w: D.lamp(w, 0, 1.75), y=y)
        p.light((x, y + 1.9, 3.6), "#FFD3A0", 1.4, 4.5, far=50)
    p.own_mesh("gap_things", q, far=60, shadow=False)


def closed(p):
    """Fronts and outer boxes for the half-boxes of the walkable levels that nobody can enter."""
    names = list(PAINT)
    n = 0
    for k in range(WALK):
        for row in (0, 1):
            for bay in (0, 1):
                if ("a", k, row, bay) in SOLD:
                    continue
                bx = -6 + 12 * bay
                pair = [(k, row, bx + d) in OPEN for d in (-3, 3)]
                for d, is_open in zip((-3, 3), pair):
                    if is_open:
                        continue
                    n += 1
                    u = Unit(p, k, row, bx + d)
                    c = names[(3 * n + row + 2 * k) % len(names)]
                    u.put("sk_front_shut" if n % 4 == 2 else f"sk_front_room_{'abcd'[n % 4]}", 0, 0, tint=PAINT[c])
                    if any(pair):  # its neighbour is a room, so close this half off by itself
                        m = Mesh()
                        S.corr_wall(m, 5.9, 3.6, [(-1.4, 0.2, 1.0, 2.3)], (0, 0, -3.97), ry(180), PAINT[c], both=False)
                        S.pane(m, -1.4, 0.2, 1.0, 2.3, True, np.random.default_rng(n), (0, 0, -3.97), ry(180), bars=1)
                        m.slab("steel_dark", -2.95, 2.95, -0.24, -0.1, -3.95, -0.1, bevel=0)
                        m.slab("steel_dark", -2.95, 2.95, 3.5, 3.6, -3.95, -0.1, bevel=0)
                        for s in (-1, 1):
                            S.corr(m, 3.7, 3.6, (s * 2.98, 0, -2), ry(90 * s), PAINT[c])
                        m.collide((5.9, 3.8, 3.8), (0, 1.7, -2.02))
                        p.own_mesh(f"box_shut_{n}", Mesh().merge(m, u.o, u.r))


# ---------------------------------------------------------------- the ship hall and the way to the hangars
def box_wall(m, mid, yaw, w, color, holes=(), lining="wall_panel"):
    """A side of the ship hall: pressed sheet outside, lining inside. `mid` is the floor in the middle of the sheet, which faces
    +Z at yaw 0. `holes` are windows (x0, x1, y0, y1) along it."""
    o, r = np.array(mid, float), ry(yaw)
    S.corr_wall(m, w, CEIL + 0.1, list(holes), o, r, PAINT[color], both=False)
    cuts = sorted({-w / 2, w / 2, *(v for h in holes for v in h[:2])})
    for a, b in zip(cuts, cuts[1:]):
        spans, y = [], 0.0
        for c, d in sorted((h[2], h[3]) for h in holes if h[0] <= a + 0.01 and h[1] >= b - 0.01):
            spans.append((y, c))
            y = d
        for c, d in spans + [(y, CEIL)]:
            m.box(lining, (b - a, d - c, 0.12), o + r @ np.array([(a + b) / 2, (c + d) / 2, -0.11]), r, bevel=0)
    for a, b, c, d in holes:
        x, y = (a + b) / 2, (c + d) / 2
        m.box("glass", (b - a, d - c, 0.02), o + r @ np.array([x, y, -0.06]), r, bevel=0)
        for v in (c, d):
            m.box("steel_dark", (b - a + 0.12, 0.1, 0.24), o + r @ np.array([x, v, -0.08]), r, bevel=0.01)
        n = max(1, round((b - a) / 1.5))
        for i in range(n + 1):
            m.box("steel_dark", (0.09, d - c, 0.22), o + r @ np.array([a + (b - a) * i / n, y, -0.08]), r, bevel=0)
    m.box("steel_dark", (w, 0.12, 0.03), o + r @ np.array([0, 0.06, -0.18]), r, bevel=0)
    m.collide((w, CEIL, 0.2), o + r @ np.array([0, CEIL / 2, -0.07]), r)
    for x in (-w / 2, w / 2):  # the corner castings of the boxes it was made from
        m.box("steel_dark", (0.24, CEIL + 0.4, 0.24), o + r @ np.array([x, CEIL / 2, -0.05]), r, bevel=0.02)


def ship_hall(p):
    """A lobby of cut and welded boxes on the arrivals end of the front tower: ship desks on the pad side, lifts on the mast side."""
    x0, x1, z0, z1 = HALL
    xm, w = (x0 + x1) / 2, x1 - x0
    m = Mesh()
    # floor: plate on a steel tray
    m.slab("steel_dark", x0 - 0.4, x1, -0.3, -0.03, z0, z1, bevel=0)
    n = 11
    for i in range(n):
        for j in range(7):
            a, b = x0 - 0.35 + (w + 0.35) / n * i, z0 + 2 * j
            m.slab("wall_panel_dark", a + 0.01, a + (w + 0.35) / n - 0.01, -0.03, -0.004, b + 0.01, b + 1.99, bevel=0.004,
                   color=(0.75, 0.68, 0.8)[(i * 3 + j) % 3])
    m.collide((w + 0.4, 0.3, z1 - z0), (xm - 0.2, -0.15, 0))
    for z in (-5.2, 3.0):  # lines to the desks and the lifts
        m.slab("yellow", x0 + 1.6, x1 - 3.0, 0.0, 0.004, z - 0.06, z + 0.06, bevel=0)
    # walls: the pad to look at over the desks
    box_wall(m, (xm, 0, z0), 180, w, "mustard", [(-10.2 + 2.9 * i, -8.2 + 2.9 * i, 2.5, 3.35) for i in range(7)], "timber_pale")
    box_wall(m, (xm, 0, z1), 0, w, "navy")
    box_wall(m, (x1, 0, 0), 90, z1 - z0, "brick", [(-6.0, -2.8, 1.0, 2.9), (2.8, 6.0, 1.0, 2.9)])
    g = np.random.default_rng(31)
    for i in range(5):  # outside, on the mast side: lit like any other box of the house
        x = x0 + 2.8 + 4.0 * i
        S.pane(m, x - 0.7, x + 0.7, 1.2, 2.4, i != 2, g, (0, 0, z1 + 0.02), bars=1, D=0.05)
    m.merge(S.shop_sign(Mesh(), "SHIPS", 5.0, 0.8, "#A9823C", "black"), (xm, 2.75, z1 + 0.08))
    # the way through from the arrivals floor, between two posts of the tower
    for s in (-1, 1):
        m.slab("white", x0 - 0.4, x0 - 0.2, 0, CEIL, *sorted((s * 3.0, s * 4.0)), bevel=0.02, color=PAINT["green"])
        m.box("yellow", (0.3, 3.2, 0.16), (x0 - 0.3, 1.6, s * 3.06), bevel=0.02)
        m.collide((0.3, CEIL, 1.0), (x0 - 0.3, CEIL / 2, s * 3.5))
    m.slab("white", x0 - 0.4, x0 - 0.15, 3.2, CEIL + 0.1, -4, 4, bevel=0.02, color=PAINT["green"])
    m.slab("steel_dark", x0 - 0.35, x0, 3.6, CEIL + 0.1, z0, z1, bevel=0)
    m.collide((0.25, 0.7, 6.0), (x0 - 0.3, 3.55, 0))
    for yaw, x, text in ((-90, x0 - 0.42, "SHIPS & HANGARS"), (90, x0 - 0.13, "TO ROOMS AND SHOP")):
        m.merge(S.shop_sign(Mesh(), text, 4.6, 0.5, "#8E3B30"), (x, 3.28, 0), ry(yaw))
    # roof: sheet on welded beams, with plant and a mast on top
    m.slab("white", x0 - 0.35, x1, CEIL, CEIL + 0.16, z0, z1, bevel=0, color="#8B8A84")
    m.collide((w + 0.35, 0.2, z1 - z0), (xm - 0.17, CEIL + 0.1, 0))
    for i in range(6):
        x = x0 + 2.0 + (w - 2.5) * i / 5
        for dy in (0.02, 0.25):
            m.box("white", (0.24, 0.04, z1 - z0 - 0.4), (x, CEIL - dy, 0), bevel=0, color=FRAME)
        m.box("white", (0.05, 0.22, z1 - z0 - 0.4), (x, CEIL - 0.135, 0), bevel=0, color=FRAME)
    for z, mat, r in ((-2.9, "steel", 0.08), (-2.65, "red", 0.04), (5.6, "steel_dark", 0.11)):
        m.rod(mat, (x0 + 1.5, CEIL - 0.4, z), (x1 - 0.2, CEIL - 0.4, z), r, seg=10)
        for i in range(6):
            x = x0 + 2.0 + (w - 2.5) * i / 5
            m.rod("steel_dark", (x, CEIL - 0.4, z), (x, CEIL - 0.2, z), 0.012, seg=6)
    for x, z, a in ((16, -3, 0), (21, 3.5, 90), (29, -2, 180)):
        m.merge(S.KIT.pieces["sk_air_unit"], (x, CEIL + 0.16, z), ry(a), col=False)
    for x, z in ((33, -6), (26, 5.5)):
        m.merge(S.KIT.pieces["sk_mast"], (x, CEIL + 0.16, z), col=False)
    for z in (z0, z1):  # frame rails outside, and the booms the hall stands on, braced back to the tower
        for y in (-0.25, CEIL + 0.12):
            m.slab("white", x0, x1 + 0.1, y - 0.12, y + 0.12, z - 0.14, z + 0.14, bevel=0.02, color=FRAME)
        for i in range(1, 4):
            m.box("white", (0.2, CEIL + 0.3, 0.16), (x0 + w * i / 4, CEIL / 2 - 0.05, z * 1.022), bevel=0.02, color=FRAME)
    for z in (-5.0, 5.0):
        for x in (x0 + 5.9, x1 - 6.0):
            m.merge(S.KIT.pieces["sk_truss_12"], (x, -1.75, z), tint=FRAME)
        m.beam("white", (x0, -8.0, z), (x1 - 8, -3.1, z), 0.6, color=FRAME)
        m.rod("black", (x1 - 0.3, -0.3, z), (x0, -11.5, z), 0.07, seg=8)
    # boards on the walls
    m.merge(S.shop_sign(Mesh(), "CALL YOUR SHIP  /  PAY BY THE HOUR", 9.0, 0.5, "#33604F"), (21.0, 2.45, z0 + 0.2))
    m.merge(S.shop_sign(Mesh(), "HANGARS 2 TO 12", 5.6, 0.5, "#A9823C", "black"), (22.0, 3.06, 3.3), ry(180))
    for x in (19.6, 24.4):
        m.rod("steel_dark", (x, 3.5, 3.34), (x, CEIL, 3.34), 0.02, seg=8)
    # the door of the gallery to the hangars: shut, people go by the lifts
    for s in (-1, 1):
        m.merge(S.lock_leaf(Mesh(), 1.1), (x1 - 0.22, 0.02, s * 0.56), ry(-90), col=False)
        m.box("yellow", (0.12, 2.6, 0.14), (x1 - 0.22, 1.3, s * 1.2), bevel=0.02)
    m.box("yellow", (0.12, 0.14, 2.54), (x1 - 0.22, 2.56, 0), bevel=0.02)
    m.merge(S.shop_sign(Mesh(), "HANGAR GALLERY", 3.2, 0.45, "#36475F"), (x1 - 0.22, 2.75, 0), ry(-90))
    p.own_mesh("ship_hall", m, indoors=True)

    d = Mesh()  # what people leave about the walls

    def notices(w):
        D.pinboard(w, 0.0, 1.6, 1.3, 0.8, ["rent", "moving", "haul", "key", "lift"])
        D.clock(w, 0.0, 2.45, hour=10.4)

    D.wall(d, 13.6, z0 + 0.18, 0, notices)
    D.wall(d, 28.6, z0 + 0.18, 0, lambda w: (D.extinguisher(w, -0.6), D.first_aid(w, 0.0), D.lamp(w, 0.0, 2.3), D.hose_reel(w, 0.8)))
    D.wall(d, x1 - 0.18, -4.4, -90, lambda w: D.shelf(w, 0, 0.75, 1.4, [D.potted(-0.4, 0.8, 3), D.potted(0.35, 0.65, 9)]))
    D.wall(d, x1 - 0.18, 1.9, -90, lambda w: D.lamp(w, 0, 2.3))
    D.wall(d, x1 - 0.18, -1.9, -90, lambda w: D.lamp(w, 0, 2.3))
    D.wall(d, 13.3, z1 - 0.18, 180, lambda w: (D.pinboard(w, 0, 1.6, 1.0, 0.7, ["crane", "sorry", "med"]), D.lamp(w, 0, 2.4)))
    for a, b in (((x0, 3.1, -4.6), (x1 - 4, 3.1, -4.6)),):  # a line of bulbs down the desk side
        d.tube("rubber", catenary(a, (23.0, 3.1, -4.6), 0.18, 16), 0.012, 6)
        d.tube("rubber", catenary((23.0, 3.1, -4.6), b, 0.18, 16), 0.012, 6)
        for x in (a[0] + 0.05, 23.0, b[0]):
            d.rod("steel", (x, 3.1, -4.6), (x, CEIL, -4.6), 0.008, seg=6)
        for i in range(1, 16):
            x = a[0] + (b[0] - a[0]) * i / 16
            t = ((x - a[0]) % (23.0 - a[0])) / (23.0 - a[0])
            d.sphere("lamp_warm", 0.045, (x, 3.03 - 0.72 * t * (1 - t), -4.6), seg=8, rings=4)
    p.own_mesh("hall_things", d, far=60, shadow=False)
    p.put("sk_vending", (x0 + 0.2, 0, -5.4), 90)
    for x, z in ((31.2, 4.4), (32.6, 4.6), (31.9, 5.8)):
        p.put("pr_crate_" + ("orange" if x < 32 else "teal"), (x, 0, z), 7 * x, scale=0.75)
    p.put("sk_tub", (33.0, 0, -6.1), 40)
    p.put("sk_tub", (x0 + 0.8, 0, 5.9), 100)
    for z in (-2.2, 0.4):  # benches to wait on, facing the way to the gallery
        p.put("pr_bench", (28.4, 0, z), 90)
    p.put("pr_bench", (x1 - 0.75, 0, -4.4), 90)
    p.put("sk_tub", (27.6, 0, -0.9), 10)
    for i, x in enumerate((15.5, 20.5, 25.5, 31.0)):
        for z in (-3.8, 1.6):
            p.put("st_lamp_panel", (x, CEIL - 0.06, z), solid=False)
            p.light((x, CEIL - 0.5, z), "#FFE6C4" if z < 0 else "#F2EDE4", 2.6, 7.5, far=90)
    p.probe(((x0 + x1) / 2, CEIL / 2, 0), (w, CEIL, z1 - z0), "#A39A8E", 0.55)
    p.volume("gravity_hall", "gravity", (xm - 0.2, 1.9, 0), (w + 0.4, 4.6, z1 - z0), (0, -9.81, 0))
    p.volume("interior_hall", "interior", (xm - 0.25, 1.9, 0), (w + 0.1, 3.9, z1 - z0 - 0.2))


def gallery(m, x0, x1):
    """The way to the stack: boxes end to end on a boom, as the house builds everything."""
    n = 5
    long = (x1 - x0) / n
    for i in range(n):
        x = x0 + long * (i + 0.5)
        kind, color = ("slim", "rooms_a", "plain", "rooms_b", "mixed_a")[i], ("green", "mustard", "red", "navy", "cream")[i]
        m.merge(S.KIT.pieces["sk_box_" + kind], (x, 0.35, 0), ry(180 * (i % 2)), ((long - 0.5) / 11.8, 1, 1), tint=PAINT[color])
        m.merge(S.KIT.pieces["sk_truss_12"], (x, -1.35, 0), scale=(long / 12, 1, 1), tint=FRAME)
        if i % 2:
            m.merge(S.KIT.pieces["sk_air_unit"], (x, 3.85, 0.6), col=False)
    for i in range(n + 1):  # bellows and a frame at every joint
        x = x0 + long * i + (0.25 if i == 0 else -0.25 if i == n else 0)
        m.box("rubber", (0.5, 3.2, 3.3), (x, 2.0, 0), bevel=0.1)
        for z in (-2.15, 2.15):
            m.box("white", (0.28, 5.4, 0.24), (x, 1.2, z), bevel=0.02, color=FRAME)
        for y in (-1.4, 3.9):
            m.box("white", (0.28, 0.24, 4.5), (x, y, 0), bevel=0.02, color=FRAME)
        m.collide((0.5, 3.4, 3.5), (x, 2.0, 0))
    for z, mat, r in ((-2.4, "steel_bright", 0.22), (2.4, "orange", 0.16), (2.75, "steel_dark", 0.2)):
        m.rod(mat, (x0, -0.1, z), (x1, -0.1, z), r, seg=10)


def hangars(p):
    """The ship hall on the arrivals floor, the gallery from it, and the stack of hangars it ends on."""
    ship_hall(p)
    at = (97.0, 7.0, 16.0)  # its post at x = -16 lies on the gallery's line, its lowest deck level with it
    array.stack(p, at, -90)
    m = Mesh()
    gallery(m, HALL[1], at[0] - array.BACK)
    end = at[0] - array.BACK + 0.4
    for a, b in (((end, 39.0, 0), (56, 3.9, 0)), ((end, 39.0, 0), (72, 3.9, 0)), ((end, 2.0, -32), (62, -2.6, -1.4)),
                 ((end, 2.0, 32), (62, -2.6, 1.4)), ((end, -26.0 + 24, 0), (66, -2.6, 0))):
        m.rod("black", a, b, 0.14, seg=8)
    m.merge(S.KIT.pieces["sk_coil"], (end - 4, 2.0, 0), ry(90), scale=(1.5, 1.5, 1.0), col=False)
    p.own_mesh("gallery", m)
    array.lifts(p, (22.0, 0, 3.45), 180, n=5)
    for n in range(6):
        array.desk(p, n + 1, (16.0 + 2.2 * n, 0, HALL[2] + 0.2), 0)
    array.arrive(p, [(17.0 + 1.3 * (n % 6), 0, -2.4 + 1.4 * (n // 6), 180) for n in range(12)])


def build():
    p = Place("stackhouse", [STATION, KIT, SCREENS, array.KIT, concourse.KIT])
    p.spawn("arrivals", (-3, 0, -12), 180)
    outside(p)
    pad(p)
    atrium(p)
    closed(p)
    arrivals(p)
    food(p)
    rooms(p)
    storage(p)
    hangars(p)
    p.spawn("crate_1", (3.6, 0, -11.2), 0)
    p.spawn("front_desk", (3.6, 0, 3.2), 180)  # these two names are used in data/characters/setting/places.ron
    p.spawn("stacks", (-6, 2 * L, 3.0), 180)
    for i, (x, y, z, w) in enumerate(((-6.5, 0, 3.0, 120), (0.4, 0, -2.7, 40), (8.6, 0, 2.9, 200), (-3.0, 4, 3.0, 180), (6.0, 4, -3.1, 0),
                                      (-4.5, 8, 2.9, 90), (0.6, 12, -3.0, 270)), 1):
        p.spawn(f"npc_stack_{i}", (x, y, z), w)
    for n, m in p.own.items():
        S.fold(m, () if n == "well_dressing" else ("cloth",))
    p.volume("gravity_stack", "gravity", (0, 7.8, 0), (24.4, 16.4, 16.4), (0, -9.81, 0))
    p.volume("interior_stack", "interior", (0, 7.8, 0), (23.8, 16.2, 15.8))
    p.volume("towers_nofly", "nofly", (0, 8, 30), (106, 96, 76))
    p.probe((0, 7.8, 0), (24, 16.4, 16), "#A39A8E", 0.55)
    p.view("lifts", (14.0, 1.65, -3.4), (24, 1.3, 4.5), 80)
    p.view("stack", (-40, 95, -190), (110, 25, 10), 62)
    p.view("hero", (-58, 50, -112), (2, 2, 14), 58)
    p.view("sign", (34, 14, -58), (4, 9, 0), 60)
    p.view("pad", (-15, 1.75, -52), (1, 7, -8), 75)
    p.view("side", (74, 34, -62), (4, 4, 16), 60)
    p.view("lock", (-5.2, 1.7, -4.9), (-2.4, 1.3, -8), 85)
    p.view("atrium", (11.2, 1.7, 3.3), (-6, 4.2, -1.2), 85)
    p.view("up", (-11.2, 1.7, -3.2), (3, 8.4, 1.4), 85)
    p.view("desk", (1.6, 1.7, 2.2), (7.6, 1.3, 7.2), 78)
    p.view("shop", (-0.8, 1.7, 1.5), (-7.5, 1.2, 7), 78)
    p.view("repair", (0.8, 1.7, -2.4), (8, 1.1, -7.2), 78)
    p.view("food", (-0.5, 5.7, 2.4), (-8, 5.0, 6.8), 80)
    p.view("room", (4.9, 9.7, 4.5), (1.4, 8.8, 7.6), 85)
    p.view("well", (-10.6, 13.7, -3.0), (5, 8.5, 1.2), 85)
    p.view("gap", (1.2, 13.7, 1.0), (7.5, 13.6, 8), 82)
    return p
