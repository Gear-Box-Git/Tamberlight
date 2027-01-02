"""The bunkhouses, where the yard's workers live: two storeys with a gallery and stairs over the street.

Ground floor, from west to east: two bunk rooms, the common room with its kitchen, then the washroom and one more bunk room.
Upstairs six rooms open on to the gallery. Numbers 6 and 9 can be entered; behind the other doors people are asleep.
"""
import math

import numpy as np

from ..kit.mesh import rx, ry, rz
from ..kits import harrow as H, props_stackhouse as S
from ..kits.props_stackhouse import Mesh
from ..vantry import goods as VG
from . import street_walls as W
from .layout import F, HOMES, WARM

X0, X1, Z0, Z1 = -105.0, -67.0, -25.0, -11.0     # outer walls, on their middle lines
UP = F + 4.0                                     # floor of the gallery and the rooms on it
TOP = UP + 3.3                                   # foot of the roof
EDGE = -8.55                                     # street edge of the gallery
WEST, EAST = -96.0, -79.0                        # walls of the common room
UNIT = (X1 - X0) / 6
OPEN = (1, 4)                                    # upstairs rooms that can be entered, counted from the west
DOORS = ("#7A3B2A", "#2F5A5C", "#8A7432", "#4B5A66", "#6B2F3A", "#3F6B48")
BLUE, RUST, MOSS, PLUM = ("#5F7F9A", "#39516B"), ("#8A4B32", "#B98A54"), ("#5E6F4A", "#A59A6A"), ("#6E4A5C", "#B7A08A")


def unit(i):
    """West edge of an upstairs room."""
    return X0 + UNIT * i


def leaf(color, number):
    """Painted house door, 1.46 m wide, sliding into the wall."""
    d = Mesh()
    d.box(W.G, (1.46, 2.34, 0.07), (0, 1.17, 0), bevel=0.02, color=color)
    for s in (-1, 1):
        d.box(W.G, (1.2, 0.62, 0.02), (0, 0.5, s * 0.04), bevel=0.01, color=color)
        d.box("window_warm", (0.5, 0.62, 0.012), (0, 1.62, s * 0.034), bevel=0, color=0.8)
        d.box("steel_dark", (0.03, 0.62, 0.02), (0, 1.62, s * 0.038), bevel=0)
        d.rod("steel_bright", (s * 0.56, 0.95, s * 0.08), (s * 0.56, 1.3, s * 0.08), 0.015, seg=6)
        d.text(W.G, number, 0.17, (0, 1.05, s * 0.036), ry(0 if s > 0 else 180), 0.004, color=W.CREAM) if number else None
    d.collide((1.46, 2.34, 0.1), (0, 1.17, 0))
    return d


def shell(p):
    m = Mesh()
    # the ground it stands on, and the covered way in front with one step up from the street
    W.slab(m, X0 - 0.15, X1 + 0.15, Z0 - 0.15, Z1, F, "wall_panel_dark", 0.62, 0.95)
    W.slab(m, HOMES[0], HOMES[1], Z1, -8.0, F, "concrete", 0.55, 0.95)
    m.box("yellow", (HOMES[1] - HOMES[0], 0.1, 0.05), ((X0 + X1) / 2, F - 0.06, -7.99), bevel=0, color=W.OLD)
    for x in np.arange(HOMES[0] + 1, HOMES[1], 2.0):
        m.box("black", (0.02, 0.01, 2.9), (x, F - 0.002, -9.5), bevel=0)
    W.slab(m, -84.4, -81.6, -27.0, Z0 - 0.15, F, "concrete", 0.5, 0.95)
    W.slab(m, -84.4, -81.6, -28.0, -27.0, 0.05, "concrete", 0.45, 0.7)

    # outer walls. Downstairs grey, upstairs rust
    low = [(-88.0, 1.4, 0, 2.3)] + [(x, 2.2, 1.05, 2.55) for x in (-102.6, -99.2, -92.6, -84.2, -76.0, -71.2)]
    W.wall(m, "x", X0 - 0.15, X1 + 0.15, Z1, F, UP - 0.3, "yard", "mess", low)
    up = []
    for i in range(6):
        up += [(unit(i) + 1.4, 1.4, 0, 2.3), (unit(i) + 4.3, 2.0, 0.95, 2.35)]
    W.wall(m, "x", X0 - 0.15, X1 + 0.15, Z1, UP - 0.3, TOP, "rust", "bunk", [(u, w, a + 0.3 if a else 0.3, b + 0.3) for u, w, a, b in up])
    back = [(-83.0, 1.4, 0, 2.3)] + [(x, 2.0, 1.4, 2.5) for x in (-101.6, -98.6, -91.2)] + [(x, 3.0, 2.0, 2.7) for x in (-76.0, -70.6)]
    W.wall(m, "x", X0 - 0.15, X1 + 0.15, Z0, F, UP - 0.3, "mess", "yard", back)
    W.wall(m, "x", X0 - 0.15, X1 + 0.15, Z0, UP - 0.3, TOP, "bunk", "rust", [(unit(i) + 3.2, 1.8, 1.3, 2.6) for i in range(6)])
    for x, a, b in ((X0, "bunk", "yard"), (X1, "yard", "bunk")):
        W.wall(m, "z", Z0 + 0.15, Z1 - 0.15, x, F, UP - 0.3, a, b, [(-14.6, 2.0, 1.05, 2.55)])
        W.wall(m, "z", Z0 + 0.15, Z1 - 0.15, x, UP - 0.3, TOP, *(("bunk", "rust") if x == X0 else ("rust", "bunk")))
        m.box("yellow", (0.4, TOP - F, 0.4), (x, (TOP + F) / 2, Z1), bevel=0, color=W.OLD)
        m.box("yellow", (0.4, TOP - F, 0.4), (x, (TOP + F) / 2, Z0), bevel=0, color=W.OLD)
    m.box("yellow", (X1 - X0 + 0.3, 0.3, 0.06), ((X0 + X1) / 2, UP - 0.15, Z0 - 0.17), bevel=0, color=W.OLD)

    # windows
    for i, (u, w, a, b) in enumerate(low[1:]):
        W.window(m, "x", u, Z1, F, w, a, b, curtain=("#8A4B32", "#5E6F4A", None, None, "#5F7F9A", "#5F7F9A")[i], color=W.OLD, mat="yellow", out=-1)
    for i, (u, w, a, b) in enumerate(back[1:]):
        W.window(m, "x", u, Z0, F, w, a, b, pane="window_warm" if i < 3 and i != 2 else "glass_clear", curtain="#4B5A66" if i < 2 else None, out=1)
    for i in range(6):
        u, lit = unit(i), i in (0, 2, 5)
        pane = "glass_clear" if i in OPEN else ("window_warm" if lit else "glass_dark")
        W.window(m, "x", u + 4.3, Z1, UP, 2.0, 0.95, 2.35, pane, color=W.OLD, mat="yellow", curtain=("#B98A54", "#8A4B32", "#A9503C", "#5A6470", "#5F7F9A", "#A59A6A")[i], out=-1 if i in OPEN else 1)
        W.window(m, "x", u + 3.2, Z0, UP, 1.8, 1.0, 2.3, "window_warm" if i in (1, 2, 4) else "glass_dark", curtain=("#5A6470", "#B98A54")[i % 2], out=-1)
        W.doorway(m, "x", u + 1.4, Z1, UP)
        if i not in OPEN:
            d = leaf(DOORS[i], str(5 + i))
            m.merge(d, (u + 1.4, UP, Z1 + 0.04))
    for x in (X0, X1):
        W.window(m, "z", -14.6, x, F, 2.0, 1.05, 2.55, curtain="#8A4B32", color=W.OLD, mat="yellow", out=1 if x == X0 else -1)
    W.doorway(m, "x", -88.0, Z1, F)
    W.doorway(m, "x", -83.0, Z0, F)

    # inner walls downstairs
    ceil = UP - 0.3
    W.wall(m, "z", Z0 + 0.15, Z1 - 0.15, WEST, F, ceil, "mess", "bunk", [(-14.0, 1.4, 0, 2.3), (-21.4, 1.4, 0, 2.3)])
    W.wall(m, "z", Z0 + 0.15, -17.65, EAST, F, ceil, "wash", "mess", [(-20.8, 1.4, 0, 2.3)])
    W.wall(m, "z", -17.65, Z1 - 0.15, EAST, F, ceil, "bunk", "mess", [(-14.0, 1.4, 0, 2.3)])
    W.wall(m, "x", X0 + 0.15, WEST - 0.15, -18.0, F, ceil, "bunk", "bunk")
    W.wall(m, "x", EAST + 0.15, X1 - 0.15, -17.5, F, ceil, "bunk", "wash")
    for x, z in ((WEST, -14.0), (WEST, -21.4), (EAST, -20.8), (EAST, -14.0)):
        W.doorway(m, "z", z, x, F, mat="timber_dark", color=1.0)

    # the floor upstairs, and the gallery: plate on brackets, with a post under every second room
    W.slab(m, X0 - 0.1, X1 + 0.1, Z0 - 0.1, Z1 - 0.1, UP, "timber", 0.6, 0.3, "plaster", 0.8)
    for x in np.arange(X0 + 1.9, X1, 3.8):
        m.box("yellow", (0.14, 0.14, Z1 - Z0 - 0.4), (x, ceil - 0.06, (Z0 + Z1) / 2), bevel=0, color=W.OLD)
    gx0, gx1 = X0 - 0.2, X1 + 0.2
    m.slab("grating", gx0, gx1, UP - 0.03, UP, Z1 + 0.16, EDGE, bevel=0)
    m.collide((gx1 - gx0, 0.2, EDGE - Z1 - 0.1), ((gx0 + gx1) / 2, UP - 0.1, (EDGE + Z1) / 2 + 0.05))
    m.slab("yellow", gx0, gx1, UP - 0.3, UP - 0.005, EDGE, EDGE + 0.1, bevel=0, color=W.YEL)
    for i in range(13):
        x = X0 + (X1 - X0) * i / 12
        m.slab("steel_dark", x - 0.05, x + 0.05, UP - 0.22, UP - 0.035, Z1 + 0.15, EDGE, bevel=0)
    for i in range(7):
        x = X0 + UNIT * i
        m.box("yellow", (0.16, TOP - F + 0.1, 0.16), (x, (TOP + F + 0.1) / 2, EDGE + 0.02), bevel=0, color=W.YEL)
        m.box("steel_dark", (0.34, 0.03, 0.34), (x, F + 0.015, EDGE + 0.02), bevel=0)
        m.collide((0.2, TOP - F, 0.2), (x, (TOP + F) / 2, EDGE + 0.02))
        for s in (-1, 1):
            if X0 < x + s < X1:
                m.beam("yellow", (x + s * 0.06, TOP - 0.75, EDGE + 0.02), (x + s * 0.7, TOP - 0.06, EDGE + 0.02), 0.07, color=W.YEL)
    m.box("yellow", (X1 - X0 + 0.5, 0.18, 0.14), ((X0 + X1) / 2, TOP + 0.02, EDGE + 0.02), bevel=0, color=W.YEL)

    # walls between the rooms upstairs. The closed ones need none
    for i in OPEN:
        for x in (unit(i), unit(i + 1)):
            W.wall(m, "z", -18.0, Z1 - 0.15, x, UP, TOP, "bunk", "bunk")
        W.wall(m, "x", unit(i), unit(i + 1), -18.0, UP, TOP, "bunk", "bunk")
        m.slab("plaster", unit(i), unit(i + 1), TOP - 0.02, TOP + 0.1, -18.0, Z1, bevel=0, color=0.8)
        for k in range(3):
            m.box("timber_dark", (UNIT - 0.3, 0.12, 0.1), (unit(i + 0.5), TOP - 0.07, -16.5 + 2 * k), bevel=0)

    # roof: one ridge along the street, hanging out over the gallery
    ridge, peak = (Z0 + EDGE) / 2, TOP + 2.7
    W.roof(m, X0 - 0.6, X1 + 0.6, (EDGE + 0.45, TOP + 0.02), (ridge, peak), color=0.6, patches=(4, 5, 17, 29))
    W.roof(m, X0 - 0.6, X1 + 0.6, (Z0 - 0.55, TOP + 0.02), (ridge, peak), color=0.6, patches=(9, 22, 23, 33))
    m.rod("steel_dark", (X0 - 0.65, peak + 0.03, ridge), (X1 + 0.65, peak + 0.03, ridge), 0.13, seg=8)
    for x in (X0, X1):
        W.gable(m, Z0 - 0.1, EDGE + 0.1, x, TOP, peak - 0.1, "z", "plate_rust", 0.75, 0.26)
        m.box("black", (0.34, 0.6, 1.4), (x, TOP + 1.1, ridge), bevel=0)
        for k in range(5):
            m.box("steel_dark", (0.4, 0.05, 1.4), (x, TOP + 0.88 + 0.11 * k, ridge), rz(25 if x == X1 else -25), bevel=0)
    for z, s in ((EDGE + 0.5, 1), (Z0 - 0.6, -1)):    # gutters, each with a pipe to the ground
        m.rod("steel_dark", (X0 - 0.6, TOP - 0.05, z), (X1 + 0.6, TOP - 0.05, z), 0.08, seg=8)
    for x in (X0 - 0.35, X1 + 0.35):
        m.rod("steel_dark", (x, -0.3, Z0 - 0.3), (x, TOP - 0.05, Z0 - 0.3), 0.06, seg=7)
        m.rod("steel_dark", (x, TOP - 0.05, Z0 - 0.3), (x, TOP - 0.05, Z0 - 0.6), 0.06, seg=7)

    # flues, a water tank on its frame and an aerial somebody made from a bed
    for x, z, h, r in ((-83.2, -17.18, 2.7, 0.15), (-93.0, -23.9, 3.6, 0.2), (-74.2, -22.5, 3.2, 0.11), (-101.0, -19.8, 2.4, 0.11)):
        m.rod("steel_dark", (x, TOP + 0.2, z), (x, TOP + 0.6 + h, z), r, seg=12)
        m.lathe("steel_dark", [(r * 2.0, 0), (r * 0.4, r * 1.3), (0, r * 1.4)], (x, TOP + 0.75 + h, z), seg=12)
        m.lathe("steel_dark", [(0, 0.05), (r * 2.0, 0)], (x, TOP + 0.75 + h, z), seg=12)
        for a in range(3):
            m.rod("steel_dark", (x + r * 0.9 * math.cos(2.1 * a), TOP + 0.5 + h, z + r * 0.9 * math.sin(2.1 * a)), (x + r * 0.9 * math.cos(2.1 * a), TOP + 0.8 + h, z + r * 0.9 * math.sin(2.1 * a)), 0.012, seg=4)
    tx, tz, ty = -71.5, -20.6, TOP + 2.3
    for sx in (-1, 1):
        for sz in (-1, 1):
            m.box("steel_dark", (0.12, 2.6, 0.12), (tx + sx, ty - 0.9, tz + sz), bevel=0)
    m.box("steel_dark", (2.4, 0.12, 2.4), (tx, ty + 0.4, tz), bevel=0)
    m.lathe("plate_rust", [(0, 0), (1.15, 0), (1.15, 1.7), (1.05, 1.8), (0, 2.05)], (tx, ty + 0.46, tz), seg=20, color=1.1)
    for k in (0.3, 0.9, 1.5):
        m.lathe("steel_dark", [(1.15, k - 0.03), (1.18, k - 0.03), (1.18, k + 0.03), (1.15, k + 0.03)], (tx, ty + 0.46, tz), seg=20)
    m.text("paint_white", "HOT", 0.5, (tx, ty + 1.1, tz + 1.19), depth=0.004)
    m.collide((2.3, 2.6, 2.3), (tx, ty + 1.2, tz))
    m.rod("steel", (-98.0, peak - 0.8, ridge), (-98.0, peak + 2.6, ridge), 0.03, seg=6)
    for k in range(5):
        m.rod("steel", (-98.6 + 0.06 * k, peak + 1.2 + 0.3 * k, ridge), (-97.4 - 0.06 * k, peak + 1.2 + 0.3 * k, ridge), 0.012, seg=4)
    W.keep(p, "homes_shell", m)

    for n, x, z, y, c, num in (("door_homes_1", -88.0, Z1, F, "#5A3524", ""), ("door_homes_2", unit(1) + 1.4, Z1, UP, DOORS[1], "6"), ("door_homes_3", unit(4) + 1.4, Z1, UP, DOORS[4], "9"),
                               ("door_homes_4", -83.0, Z0, F, "#4B5A66", "")):
        p.moving(n, "door", leaf(c, num), (x, y, z), (-1.45 if n != "door_homes_2" else 1.45, 0, 0), 0.9, radius=2.0)


def porch(p):
    """What is seen from the street."""
    m = Mesh()
    p.put("hw_stair_4", (X0 - 0.2 - 5.6, F, -9.72), -90).put("hw_stair_4", (X1 + 0.2 + 5.6, F, -9.72), 90)
    H.rail(p, X0 - 0.2, X1 + 0.2, EDGE - 0.09, EDGE - 0.09, UP)
    for x in (HOMES[0] + 0.06, HOMES[1] - 0.06):
        H.rail(p, x, x, Z1 + 0.1, -8.1, F)
    W.sign(m, "BUNKHOUSES", 0.62, (-86.0, UP + 0.25, EDGE + 0.1), track=0.25, lamps=4)
    for x in (-98.7, -79.7, -69.0, -93.0):
        H.caged_lamp(m, (x, UP - 0.22, -9.8))
    for i in range(6):
        H.caged_lamp(m, (unit(i) + 2.5, TOP + 0.02, -10.2))
        m.rod("steel_dark", (unit(i) + 2.5, TOP, -10.2), (unit(i) + 2.5, TOP + 0.75, -10.2), 0.015, seg=5)
    for x in (-103.0, -94.0, -80.0, -69.0):
        W.turned(m, (x, F, Z1 + 0.42), 0, W.pew, 2.4, 0.8)
    # beside the door: what to read and where boots are left
    W.notices(m, (-90.25, F + 1.62, Z1 + 0.16), 0, [("harrow", "h_boots"), ("commons", "stove_rota"), ("harrow", "h_cook"), ("drudge", "committee")], 0.66, 0.9, 2)
    m.box("timber_dark", (1.3, 0.03, 0.36), (-86.4, F + 0.3, Z1 + 0.36), bevel=0).box("timber_dark", (1.3, 0.03, 0.36), (-86.4, F + 0.06, Z1 + 0.36), bevel=0)
    for s in (-0.63, 0.63):
        m.box("timber_dark", (0.03, 0.4, 0.36), (-86.4 + s, F + 0.2, Z1 + 0.36), bevel=0)
    for i, c in enumerate(("#5A4634", "#3A3A38", "#6B452F", "#4A4438")):
        W.boots(m, (-86.85 + 0.3 * i, F + (0.315 if i != 2 else 0.075), Z1 + 0.34), 4 * i - 5, c)
    m.collide((1.3, 0.6, 0.4), (-86.4, F + 0.3, Z1 + 0.36))
    for i, x in enumerate((-101.0, -73.6)):    # bedding plants that never see the sun: under a lamp, behind glass
        m.box("timber_dark", (1.6, 0.24, 0.3), (x, UP + 0.12, EDGE - 0.35), bevel=0)
        for k in range(4):
            W.plant_pot(m, (x - 0.6 + 0.4 * k, UP + 0.1, EDGE - 0.35), 3 * k + i, 0.9)
        m.collide((1.6, 0.4, 0.3), (x, UP + 0.2, EDGE - 0.35))
    W.turned(m, (-95.2, UP, Z1 + 0.5), 0, W.chair, "#A8392B")
    W.turned(m, (-76.6, UP, Z1 + 0.55), 20, W.chair, "#3F6B58")
    VG.place(m, "cup", (-95.2, UP + 0.48, Z1 + 0.5), 20, "#EDE4D2")
    # under the west stair: gas, a sledge for shopping, and a crate of empties
    for i in range(3):
        S.gas_bottle(m, (-106.3 + 0.3 * i, F, Z1 + 0.35), 30 * i, color=("#4C5A66", "#A8392B", "#4C5A66")[i], h=1.25, r=0.13)
    m.collide((1.0, 1.3, 0.35), (-106.0, F + 0.65, Z1 + 0.35))
    p.put("pr_crate_green", (-65.9, F, Z1 + 0.75), 8, 0.8, tint=0.7).put("hp_bucket", (-64.9, F, Z1 + 0.5)).put("hp_extinguisher", (-85.3, F, Z1 + 0.28))
    # behind: bins, air plant and pipes up the wall
    for x in (-94.0, -78.0):
        m.rod("rust", (x, F - 0.5, Z0 - 0.3), (x, UP + 1.1, Z0 - 0.3), 0.09, seg=8)
        H.flange(m, (x, F + 1.5, Z0 - 0.3), 0.09, 1)
        m.rod("rust", (x, UP + 1.1, Z0 - 0.3), (x, UP + 1.1, Z0 - 0.1), 0.09, seg=8)
    H.caged_lamp(m, (-83.0, F + 2.95, Z0 - 0.4))
    m.beam("steel_dark", (-83.0, F + 2.97, Z0 - 0.1), (-83.0, F + 2.97, Z0 - 0.45), 0.04)
    W.keep(p, "homes_porch", m, far=160)
    p.put("sk_air_unit", (-89.0, 0.0, -26.2), 180)
    back = Mesh()
    back.slab("concrete", -90.3, -87.7, -0.5, 0.0, -27.4, Z0 - 0.15, bevel=0, color=0.5, solid=True)
    W.keep(p, "homes_back", back)
    for x in (-98.7, -86.0, -73.3):
        p.light((x, UP - 0.9, -9.4), WARM, 3.2, 9, far=110)
        p.light((x - 3, TOP - 0.5, -9.7), WARM, 3.0, 9, far=130)
    p.light((-86.0, UP + 1.4, -7.4), WARM, 3.0, 8, far=160)
    p.light((-83.0, F + 3.0, -26.2), WARM, 2.5, 8, far=80)


def scarf(m, at, yaw=0.0, l=1.1, words="UP THE LORRY", colors=("#A8392B", "#E6DFC8")):
    """Football scarf pinned along a wall, `at` its middle."""
    d = Mesh()
    n = 11
    f = lambda a, b: (l * (a - 0.5), 0.1 * (0.5 - b) - 0.05 * (1 - (2 * a - 1) ** 2), 0.012 + 0.006 * math.sin(20 * a))
    for i in range(n):
        d.sheet("cloth", lambda u, v, i=i: f((i + u) / n, v), 1, 1, colors[i % 2], both=False)
    for s in (-1, 1):
        for k in range(5):
            d.box("cloth", (0.004, 0.09, 0.004), (s * l * 0.5, 0.04 - 0.02 * k, 0.014), rz(s * 80), bevel=0, color=colors[0])
    m.merge(d, at, ry(yaw))
    b = Mesh()
    b.box(W.G, (0.5, 0.075, 0.004), (0, -0.045, 0.024), bevel=0, color=colors[1])
    b.text(W.G, words, 0.045, (0, -0.066, 0.027), depth=0, color=colors[0])
    m.merge(b, at, ry(yaw))


def flag(m, at, yaw, w=0.9, h=0.6):
    """A team's flag over a bed."""
    d = Mesh()
    d.box("cloth", (w, h, 0.01), (0, 0, 0.012), bevel=0, color="#2F4A66")
    VG.flat(d, W.G, [(-w / 2, -h / 2), (-w / 2 + 0.25, -h / 2), (w / 2, h / 2), (w / 2 - 0.25, h / 2)], 0.003, (0, 0, 0.018), color="#D9B23A")
    d.cyl(W.G, 0.13, 0.004, (0, 0, 0.02), rx(90), seg=14, color="#E6DFC8")
    d.text(W.G, "9", 0.15, (0, -0.075, 0.0245), depth=0, color="#2F4A66")
    m.merge(d, at, ry(yaw))


def grow_lamp(m, at, yaw=0.0):
    """Two shelves of green things under a bright strip, back at z = 0."""
    d = Mesh()
    for x in (-0.5, 0.5):
        d.box("timber", (0.05, 1.7, 0.3), (x, 0.85, 0.16), bevel=0)
    for y in (0.35, 1.0):
        d.box("timber", (1.0, 0.04, 0.32), (0, y, 0.16), bevel=0)
    for i in range(3):
        W.plant_pot(d, (-0.3 + 0.3 * i, 1.02, 0.16), 5 + i, 0.95, ("#9A5A3C", "#4C5A66", "#B98A54")[i])
        W.plant_pot(d, (-0.3 + 0.3 * i, 0.37, 0.16), 15 + i, 0.8, ("#4C5A66", "#9A5A3C", "#9A5A3C")[i])
    d.box("steel_dark", (0.96, 0.05, 0.14), (0, 1.66, 0.16), bevel=0)
    d.box("lamp_cool", (0.86, 0.02, 0.06), (0, 1.63, 0.16), bevel=0, color=0.5)
    d.collide((1.05, 1.7, 0.34), (0, 0.85, 0.17))
    m.merge(d, at, ry(yaw))


def football(m, at):
    """Table football welded up from hull plate: two teams of bolts on rods."""
    d = Mesh()
    for x in (-0.6, 0.6):
        for z in (-0.3, 0.3):
            d.box("steel_dark", (0.07, 0.72, 0.07), (x, 0.36, z), bevel=0)
    d.box("green", (1.4, 0.05, 0.74), (0, 0.74, 0), bevel=0, color=1.5)
    for s in (-1, 1):
        d.box("timber_dark", (1.46, 0.24, 0.04), (0, 0.82, s * 0.38), bevel=0)
        d.box("timber_dark", (0.04, 0.24, 0.76), (s * 0.72, 0.82, 0), bevel=0)
        d.box("black", (0.045, 0.1, 0.24), (s * 0.719, 0.82, 0), bevel=0)
    d.box("paint_white", (0.012, 0.002, 0.7), (0, 0.766, 0), bevel=0)
    for i in range(6):
        x, c = -0.55 + 0.22 * i, ("#A8392B", "#E6DFC8")[i % 2]
        side = 1 - 2 * (i % 2)
        d.rod("steel_bright", (x, 0.89, -0.56), (x, 0.89, 0.56), 0.008, seg=5)
        d.rod(W.G, (x, 0.89, side * 0.5), (x, 0.89, side * 0.62), 0.018, seg=7, color=c)
        for k in range((3, 4, 2)[i % 3]):
            z = 0.2 * (k - ((3, 4, 2)[i % 3] - 1) / 2)
            d.box(W.G, (0.03, 0.12, 0.045), (x, 0.84, z), bevel=0, color=c)
    d.collide((1.5, 0.95, 0.8), (0, 0.47, 0))
    m.merge(d, at)


def suit(m, at, color, yaw=0.0, helmet=True):
    """Work suit hung to dry by its neck ring, helmet on the hook above and boots below. `at` is the hook."""
    d = Mesh()
    d.rod("steel_dark", (0, 0, 0), (0, -0.14, 0.02), 0.01, seg=5)
    d.lathe("steel_bright", [(0.12, -0.17), (0.145, -0.17), (0.145, -0.13), (0.12, -0.13)], (0, 0, 0.02), seg=12)
    def body(u, v):
        a = 2 * math.pi * u
        r = np.interp(v, [0, 0.1, 0.3, 0.55, 1], [0.13, 0.27, 0.25, 0.22, 0.24])
        return (r * math.cos(a), -0.16 - 0.72 * v, 0.02 + r * 0.55 * math.sin(a) * (1 + 0.08 * math.sin(3 * a + 7 * v)))
    d.sheet("cloth", body, 12, 5, color, both=False)
    for s in (-1, 1):
        leg = lambda u, v, s=s: (s * (0.11 + 0.02 * v) + 0.1 * math.cos(2 * math.pi * u), -0.86 - 0.68 * v, 0.02 + 0.1 * math.sin(2 * math.pi * u) + 0.02 * math.sin(6 * v))
        arm = lambda u, v, s=s: (s * (0.25 + 0.09 * v) + 0.065 * math.cos(2 * math.pi * u), -0.24 - 0.62 * v, 0.03 + 0.065 * math.sin(2 * math.pi * u))
        d.sheet("cloth", leg, 8, 3, color, both=False)
        d.sheet("cloth", arm, 7, 3, color, both=False)
        d.cyl(W.G, 0.06, 0.12, (s * 0.345, -0.98, 0.03), seg=7, color="#2B2622")
        d.box("yellow", (0.06, 0.05, 0.19), (s * 0.12, -1.15, 0.03), bevel=0)
    d.box("yellow", (0.3, 0.06, 0.02), (0, -0.5, 0.155), bevel=0)
    d.box(W.G, (0.18, 0.14, 0.05), (0, -0.36, 0.165), bevel=0.01, color="#3A3E41")
    if helmet:
        d.sphere("yellow", 0.16, (0, 0.14, 0.05), 12, 7, color=1.1)
        d.box("glass_dark", (0.2, 0.12, 0.06), (0, 0.13, 0.19), bevel=0.02)
    m.merge(d, at, ry(yaw))


def common(p):
    """Common room: kitchen along the back, mess tables, and the stove with everything that has to dry."""
    m = Mesh()
    # kitchen. Worktop on the north wall, serving counter in front, way in at its east end
    z = Z0 + 0.15
    x0, x1 = -95.7, -86.6
    m.box("steel_dark", (x1 - x0, 0.1, 0.5), ((x0 + x1) / 2, F + 0.05, z + 0.28), bevel=0)
    m.box(W.G, (x1 - x0, 0.76, 0.56), ((x0 + x1) / 2, F + 0.48, z + 0.3), bevel=0, color="#54665A")
    m.box("steel", (x1 - x0 + 0.02, 0.05, 0.64), ((x0 + x1) / 2, F + 0.885, z + 0.32), bevel=0)
    m.collide((x1 - x0, 0.92, 0.64), ((x0 + x1) / 2, F + 0.46, z + 0.32))
    for i in range(13):
        x = x0 + 0.35 + 0.7 * i
        m.box(W.G, (0.64, 0.68, 0.015), (x, F + 0.49, z + 0.59), bevel=0, color=("#5E7364", "#5E7364", "#66796A")[i % 3])
        m.box("steel_bright", (0.16, 0.018, 0.02), (x, F + 0.76, z + 0.607), bevel=0)
    top = F + 0.91
    # range with pots for forty, a hood over it
    m.box("black", (1.9, 0.03, 0.6), (-93.0, top + 0.005, z + 0.32), bevel=0)
    for i, (r, h) in enumerate(((0.2, 0.3), (0.16, 0.24), (0.22, 0.34))):
        S.stockpot(m, (-93.6 + 0.6 * i, top + 0.02, z + 0.32), 25 * i, r=r, h=h, lid=i != 1)
    VG.place(m, "kettle", (-92.0, top, z + 0.3), 40, "#8E2F22", 1.4)
    m.prism("steel", [(-1.15, 0), (1.15, 0), (0.35, -0.7), (-0.35, -0.7)], 0.7, (-93.0, F + 2.15, z + 0.02), rx(90))
    m.rod("steel", (-93.0, F + 2.7, z + 0.32), (-93.0, UP - 0.3, z + 0.32), 0.2, seg=12)
    m.box("steel_dark", (1.1, 0.012, 0.42), (-90.0, top + 0.003, z + 0.33), bevel=0, color=0.6)
    S.T.tap(m, (-90.0, top, z + 0.1), 0)
    VG.place(m, "plates", (-89.0, top, z + 0.3), 0, "#D9D2C0", 1.2)
    VG.place(m, "bowls", (-88.6, top, z + 0.3), 0, "#8E3B2C", 1.2)
    VG.place(m, "loaf", (-87.6, top + 0.02, z + 0.35), 20)
    VG.place(m, "loaf", (-87.25, top + 0.02, z + 0.3), 70)
    m.box("timber_pale", (0.8, 0.02, 0.4), (-87.45, top + 0.012, z + 0.33), bevel=0)
    W.shelf(m, 1.9, (-88.0, F + 1.75, z), [("tin", "#A8392B"), ("jar", "#C9A36A"), ("tin", "#3F6B58"), ("caddy", "#8A7432"), ("jar", "#7A4A22"), ("tin", "#A8392B"), ("packet", "#5F7F9A"), ("jar", "#C9A36A")], 2)
    for i in range(6):
        W.mug(m, (-90.55 + 0.17 * i, F + 1.72, z + 0.06), color=("#A8392B", "#EDE4D2", "#3F6B58", "#5F7F9A", "#C9A23E", "#EDE4D2")[i], hung=True)
    m.box("timber_dark", (1.1, 0.06, 0.03), (-90.1, F + 1.75, z + 0.015), bevel=0)
    for i, x in enumerate((-95.0, -94.7)):
        VG.place(m, "sack", (x, top, z + 0.3), 30 * i, None, 1.0)
    # serving counter
    cz = -22.1
    m.box("timber_dark", (6.6, 0.95, 0.5), (-92.4, F + 0.475, cz), bevel=0)
    for i in range(11):
        m.box("timber", (0.56, 0.8, 0.03), (-95.4 + 0.6 * i, F + 0.5, cz + 0.255), bevel=0, color=(0.9, 1.0, 0.82)[i % 3])
    m.box("steel", (6.7, 0.05, 0.7), (-92.4, F + 0.975, cz), bevel=0)
    m.collide((6.6, 1.0, 0.66), (-92.4, F + 0.5, cz))
    for i in range(3):
        m.box("steel_bright", (0.5, 0.09, 0.36), (-95.0 + 0.56 * i, F + 1.04, cz), bevel=0)
        m.box(W.G, (0.44, 0.01, 0.3), (-95.0 + 0.56 * i, F + 1.087, cz), bevel=0, color=("#7A4A22", "#B5843C", "#5E7343")[i])
    for i in range(8):
        W.mug(m, (-91.9 + 0.13 * (i % 4), F + 1.0, cz - 0.1 + 0.15 * (i // 4)), 30 * i, ("#C9C2B4", "#A8392B", "#3F6B58")[i % 3])
    VG.place(m, "pot", (-91.0, F + 1.0, cz), 10)
    VG.place(m, "bun", (-90.2, F + 1.0, cz), 10)
    VG.place(m, "bun", (-90.05, F + 1.0, cz + 0.1), 60)
    m.box("timber_dark", (1.7, 0.6, 0.04), (-92.6, F + 2.9, cz), bevel=0)
    m.text(W.G, "TODAY", 0.13, (-92.6, F + 3.0, cz + 0.022), depth=0, font=W.HAND, color="#E6DFC8").text(W.G, "stew. also stew.", 0.12, (-92.6, F + 2.75, cz + 0.022), depth=0, font=W.HAND, color="#E6DFC8")
    for s in (-0.7, 0.7):
        m.rod("steel_dark", (-92.6 + s, F + 3.2, cz), (-92.6 + s, UP - 0.3, cz), 0.01, seg=4)
    W.keep(p, "homes_kitchen", m, far=60)

    m = Mesh()
    W.turned(m, (-92.6, F, -18.4), 0, W.mess_table, 1)
    W.turned(m, (-92.6, F, -14.6), 0, W.mess_table, 2)
    W.turned(m, (-87.6, F, -18.9), 90, W.table, 2.2, 0.85)
    for s in (-1, 1):
        m.box("timber", (0.3, 0.04, 2.2), (-87.6 + s * 0.72, F + 0.44, -18.9), bevel=0)
        for zz in (-0.85, 0.85):
            m.box("steel_dark", (0.26, 0.42, 0.05), (-87.6 + s * 0.72, F + 0.21, -18.9 + zz), bevel=0)
        m.collide((0.32, 0.46, 2.2), (-87.6 + s * 0.72, F + 0.23, -18.9))
    for i in range(14):    # a hand of cards left lying
        m.box(W.G, (0.06, 0.002, 0.09), (-87.6 + 0.26 * math.sin(2.4 * i), F + 0.762, -18.9 + 0.5 * math.cos(1.7 * i)), ry(50 * i), bevel=0, color="#EFE6D0" if i % 3 else "#A8392B")
    W.mug(m, (-87.35, F + 0.76, -18.3), 20, "#3F6B58")
    W.mug(m, (-87.9, F + 0.76, -19.6), 80, "#A8392B")
    m.cyl("gold_foil", 0.03, 0.02, (-87.6, F + 0.76, -18.9), seg=8)
    football(m, (-87.4, F, -14.3))
    for x, zz in ((-88.0, Z1 - 0.9), (-83.0, Z0 + 0.9)):
        m.box("rubber", (1.6, 0.014, 1.0), (x, F + 0.007, zz), bevel=0, color=1.6)
    for i, c in enumerate(("#4C5A66", "#8A7432", "#5A3524", "#5E6F4A")):      # tool bags dropped by whoever is next on shift
        at = np.array([-80.0 + 0.1 * (i % 2), F + 0.17, -12.0 - 0.42 * i]) if i < 3 else np.array([-80.05, F + 0.48, -12.35])
        m.box(W.G, (0.34, 0.3, 0.62), at, ry(8 * i - 10), bevel=0.06, color=c)
        m.box("leather", (0.04, 0.03, 0.4), at + [0, 0.17, 0], ry(8 * i - 10), bevel=0)
    m.collide((0.5, 0.6, 1.5), (-79.95, F + 0.3, -12.4))
    # round the stove
    W.turned(m, (-84.4, F, -15.4), 150, W.armchair)
    W.turned(m, (-82.2, F, -15.2), 195, W.armchair)
    W.turned(m, (-85.2, F, -17.3), 80, W.armchair)
    m.box("cloth", (3.6, 0.012, 2.6), (-83.3, F + 0.006, -16.5), bevel=0, color="#6B3A30")
    m.box("cloth", (3.3, 0.006, 2.3), (-83.3, F + 0.014, -16.5), bevel=0, color="#8A6A48")
    for i in range(3):     # a stack of split pallets and a scuttle
        m.box("timber", (0.5, 0.1, 0.12), (-82.1, F + 0.05 + 0.1 * i, -17.9), ry(8 * i), bevel=0)
    # drying rail along the east wall
    rx_ = EAST - 0.62
    for zz in (-19.4, -17.6, -15.6):
        m.box("steel_dark", (0.05, 0.05, 0.5), (EAST - 0.4, F + 2.25, zz), ry(90), bevel=0)
    m.rod("steel", (rx_, F + 2.25, -19.5), (rx_, F + 2.25, -15.5), 0.025, seg=7)
    for i, c in enumerate(("#8C8377", "#7A6A4E", "#9A5A32", "#8C8377", "#5E6A70")):
        suit(m, (rx_, F + 2.1, -19.1 + 0.8 * i), c, -90, i != 2)
        W.boots(m, (rx_ - 0.02, F + 0.05, -19.1 + 0.8 * i), -90 + 6 * i, ("#3A3A38", "#5A4634")[i % 2], 1.15)
    m.box("steel", (0.55, 0.04, 4.1), (rx_, F + 0.02, -17.5), bevel=0, color=0.6)
    m.collide((0.55, 2.2, 4.1), (rx_, F + 1.1, -17.5))
    # by the door: coats, the rota, pay slips pinned for anybody who will lend one
    wz = Z1 - 0.15
    m.box("timber", (2.4, 0.1, 0.03), (-81.4, F + 1.8, wz - 0.015), bevel=0)
    for i, c in enumerate(("#B5602F", "#4C5A66", "#8A7432", "#5E6F4A")):
        VG.place(m, "jacket", (-82.3 + 0.6 * i, F + 1.74, wz - 0.03), 180, c)
    W.notices(m, (-90.3, F + 1.75, wz), 180, [("drudge", "shift_rota"), ("drudge", "drudge_card"), ("harrow", "h_welder"), ("drudge", "scales"), ("commons", "barber"), ("harrow", "h_sell")], 1.0, 0.95, 3)
    for i, zz in enumerate((-16.2, -17.2, -18.2, -19.2)):
        W.picture(m, (WEST + 0.15, F + 1.9 + 0.1 * (i % 2), zz), 90, 0.55, 0.4, i % 4)
    flag(m, (WEST + 0.15, F + 3.0, -17.7), 90, 1.5, 0.9)
    scarf(m, (-95.84, F + 2.6, -12.4), 90, 1.3)
    m.printed("commons", "p_union", (EAST - 0.155, F + 2.2, -12.3), ry(-90), hold="four")
    VG.place(m, "clock", (-83.0, F + 2.75, Z0 + 0.16), 0, "#A8392B", 2.0)
    W.heater(m, (-92.6, F, wz), 180, 1.8)
    W.heater(m, (-84.2, F, wz), 180, 1.8)
    for x, zz in ((-92.6, -18.4), (-92.6, -14.6), (-87.6, -18.9), (-83.3, -14.0), (-91.0, -23.4)):
        W.pendant(m, (x, UP - 0.28, zz), 1.0, ("#2F5A4A", "#8E2F22")[x == -87.6])
        p.light((x, UP - 1.55, zz), WARM, 3.4, 8, far=60)
    W.keep(p, "homes_common", m, far=70)
    p.put("hp_stove", (-83.2, F, -17.0), 0)
    p.put("sk_washing", (-84.6, UP - 0.55, -21.2), 0, solid=False)
    l = Mesh()
    l.rod("steel", (-87.0, UP - 0.55, -21.2), (EAST - 0.16, UP - 0.55, -21.2), 0.006, seg=4)
    l.rod("steel_dark", (-87.0, UP - 0.56, -21.2), (-87.0, UP - 0.3, -21.2), 0.012, seg=5)
    W.keep(p, "homes_line", l, far=40, solid=False)
    p.light((-83.2, F + 0.9, -16.2), "#FF9A4A", 1.6, 4, far=40)
    p.probe(((WEST + EAST) / 2, F + 1.8, (Z0 + Z1) / 2), (EAST - WEST, 4, Z1 - Z0), "#7A6A55", 0.5)
    p.volume("bunkhouses", "job", ((WEST + EAST) / 2, F + 1.8, (Z0 + Z1) / 2), (EAST - WEST - 0.4, 3.6, Z1 - Z0 - 0.4))
    p.volume("interior_homes_1", "interior", ((X0 + X1) / 2, F + 1.85, (Z0 + Z1) / 2), (X1 - X0, 3.7, Z1 - Z0))


def bed(p, m, n, x, z, yaw, y=F, colors=(BLUE, RUST)):
    """A bunk a visitor may use, and where they stand to get in."""
    W.turned(m, (x, y, z), yaw, W.bunk, colors)
    W.turned(m, (x, y, z), yaw, W.bed_side)
    s = ry(yaw) @ np.array([-0.2, 0, 1.0])
    p.point(f"bed_{n}", "bed", (x + s[0], y, z + s[2]), 1.4, label="Bunk")


def bunk_rooms(p):
    m = Mesh()
    west, east = X0 + 0.15, X1 - 0.15
    # room 1, by the street: bunks along the west and north walls
    bed(p, m, 1, west + 0.52, -16.6, 90)
    bed(p, m, 2, -101.2, -17.33, 0)
    W.turned(m, (-98.5, F, -17.38), 0, W.bunk, (MOSS, PLUM))
    W.turned(m, (WEST - 0.15, F, -16.3), -90, W.lockers, 3, ("#3F5F66", "#3F5F66", "#8A4B32"), ("HILD", "ROE", "MARSH"))
    W.turned(m, (-101.0, F, -12.1), 180, W.table, 1.5, 0.7)
    W.turned(m, (-100.7, F, -12.85), 20, W.chair, "#8A7432")
    VG.place(m, "desk_lamp", (-101.5, F + 0.76, -12.0), 150, "#8E2F22")
    W.papers(m, (-100.9, F + 0.76, -12.15), 3, 170)
    W.heater(m, (-102.6, F, Z1 - 0.15), 180, 1.6)
    scarf(m, (-101.2, F + 2.5, -17.85), 0, 1.2)
    W.picture(m, (-98.9, F + 2.35, -17.85), 0, 0.42, 0.32, 2)
    W.picture(m, (-98.2, F + 2.45, -17.85), 0, 0.5, 0.36, 1)
    for i, (y, zz) in enumerate(((1.25, -16.9), (1.22, -16.72), (1.27, -16.5))):   # photos by a pillow
        m.printed("workshop", "photo", (west + 0.004, F + y, zz), ry(90) @ rz(5 - 6 * i), hold="tape", curl=0.006)
    grow_lamp(m, (west, F, -12.2), 90)
    m.box("cloth", (2.6, 0.012, 1.6), (-100.6, F + 0.006, -14.9), bevel=0, color="#4B5A48")
    # room 2, at the back: the night shift sleeps here by day
    for i, (x, z, yaw) in enumerate(((west + 0.48, -19.6, 90), (west + 0.48, -23.2, 90), (-101.4, Z0 + 0.63, 0), (-98.2, Z0 + 0.63, 0))):
        W.turned(m, (x, F, z), yaw, W.bunk, ((BLUE, RUST), (PLUM, MOSS), (RUST, BLUE), (MOSS, MOSS))[i])
    W.turned(m, (-99.6, F, -18.15), 180, W.lockers, 4, ("#6A5A3A", "#3F5F66"), ("BO", "ANSEL", "INES", "PER"))
    m.box("timber", (1.6, 0.05, 0.35), (-102.4, F + 0.45, -18.4), bevel=0)
    for s in (-0.7, 0.7):
        m.box("steel_dark", (0.05, 0.44, 0.3), (-102.4 + s, F + 0.22, -18.4), bevel=0)
    m.collide((1.6, 0.48, 0.35), (-102.4, F + 0.24, -18.4))
    for i in range(4):
        W.boots(m, (-103.0 + 0.4 * i, F, -18.75), 185 - 5 * i, ("#3A3A38", "#5A4634", "#6B452F")[i % 3])
    flag(m, (-99.8, F + 2.75, Z0 + 0.15), 0)
    m.text(W.G, "NIGHT SHIFT ASLEEP. SHUT UP.", 0.085, (WEST + 0.156, F + 2.55, -21.4), ry(90), 0, font=W.HAND, color="#8E2F22")
    # room 3, in the east, for people passing through
    bed(p, m, 3, east - 0.52, -16.1, -90)
    bed(p, m, 4, -71.6, -16.83, 0)
    W.turned(m, (-75.0, F, -16.88), 0, W.bunk, (RUST, BLUE))
    W.turned(m, (-77.3, F, -17.35), 0, W.lockers, 3, ("#5E6F4A",), ("VISITOR", "VISITOR", "ABEL"))
    W.turned(m, (-73.4, F, -12.0), 180, W.table, 1.4, 0.7)
    W.turned(m, (-73.4, F, -12.75), 0, W.chair, "#3F6B58")
    W.turned(m, (-75.0, F, -12.2), -60, W.chair, "#8E2F22")
    VG.place(m, "lantern_lit", (-73.7, F + 0.76, -11.95), 20, "#3E5F78")
    VG.place(m, "teapot", (-73.1, F + 0.76, -12.0), 200, "#8A4B32")
    W.heater(m, (-71.2, F, Z1 - 0.15), 180, 1.6)
    W.picture(m, (-75.3, F + 2.4, -17.35), 0, 0.5, 0.36, 1)
    m.printed("commons", "p_lamp", (-71.6, F + 2.55, -17.345), hold="four")
    m.text(W.G, "VISITORS: CLEAN BOOTS, CLEAN BED", 0.085, (EAST - 0.156, F + 2.55, -14.0), ry(-90), 0, font=W.HAND, color="#2F5A4A")
    m.box("cloth", (2.4, 0.012, 1.5), (-73.0, F + 0.006, -14.6), bevel=0, color="#5A4A62")
    for x, z in ((-100.5, -14.4), (-100.2, -21.5), (-73.0, -14.3)):
        W.pendant(m, (x, UP - 0.28, z), 0.8, "#4B5A48")
        p.light((x, UP - 1.4, z), WARM, 2.6 if z > -20 else 1.3, 7.5, far=50)
    W.keep(p, "homes_bunks", m, far=60)
    p.probe(((X0 + WEST) / 2, F + 1.8, -18), (WEST - X0, 4, 14), "#7A6A55", 0.45)
    p.probe(((X1 + EAST) / 2, F + 1.8, -18), (X1 - EAST, 4, 14), "#7E7668", 0.45)


def washroom(p):
    m = Mesh()
    x0, x1, z0, z1 = EAST + 0.15, X1 - 0.15, Z0 + 0.15, -17.65
    m.slab("tile_white", x0, x1, F, F + 0.012, z0, z1, bevel=0, color=0.62)
    # long trough under the windows, taps and mirrors over it
    m.box("steel", (5.4, 0.28, 0.5), (-74.9, F + 0.78, z0 + 0.27), bevel=0.03)
    m.box("steel_dark", (5.2, 0.01, 0.34), (-74.9, F + 0.922, z0 + 0.29), bevel=0, color=0.7)
    for x in (-77.2, -72.6):
        m.box("steel_dark", (0.08, 0.66, 0.4), (x, F + 0.33, z0 + 0.24), bevel=0)
    m.collide((5.4, 0.95, 0.52), (-74.9, F + 0.47, z0 + 0.27))
    m.rod("steel_bright", (-77.5, F + 1.14, z0 + 0.06), (-72.3, F + 1.14, z0 + 0.06), 0.02, seg=6)
    for i in range(5):
        x = -77.0 + 1.05 * i
        m.tube("steel_bright", [(x, F + 1.14, z0 + 0.06), (x, F + 1.2, z0 + 0.16), (x, F + 1.1, z0 + 0.24)], 0.016, seg=6)
        m.box("timber", (0.5, 0.56, 0.02), (x, F + 1.62, z0 + 0.012), bevel=0, color=0.9)
        m.box("steel_bright", (0.42, 0.48, 0.008), (x, F + 1.62, z0 + 0.026), bevel=0, color=0.9)
        VG.place(m, "cup", (x + 0.34, F + 1.16, z0 + 0.06), 0, ("#A8392B", "#5F7F9A", "#3F6B58")[i % 3]) if i < 4 else None
    # three showers against the east wall
    for i in range(3):
        z = z0 + 0.55 + 1.15 * i
        m.box("tile_white", (1.1, 2.1, 0.06), (x1 - 0.55, F + 1.05, z + 0.57), bevel=0, color=0.75, solid=True)
        m.rod("steel_bright", (x1 - 0.06, F + 1.0, z), (x1 - 0.06, F + 2.2, z), 0.014, seg=6)
        m.lathe("steel_bright", [(0.1, 0), (0.02, 0.06), (0, 0.06)], (x1 - 0.2, F + 2.14, z), seg=10)
        m.cyl("steel_bright", 0.095, 0.005, (x1 - 0.2, F + 2.136, z), seg=10)
        H.valve(m, (x1 - 0.09, F + 1.15, z), 0.06, "red", 4)
        m.rod("steel_dark", (x1 - 1.08, F + 2.05, z - 0.55), (x1 - 1.08, F + 2.05, z + 0.55), 0.012, seg=5)
        f = lambda u, v, z=z, i=i: (x1 - 1.08 + 0.03 * math.sin(40 * u), F + 0.25 + 1.78 * v, z - 0.5 + (0.45 + 0.5 * (i == 1)) * u)
        m.sheet("cloth", f, 18, 1, ("#C9C2B4", "#7F9A8A", "#C9C2B4")[i])
    # cubicles in the south-east corner
    for i in range(3):
        x = x1 - 0.55 - 1.0 * i
        m.box(W.G, (0.05, 1.95, 1.4), (x - 0.5, F + 1.1, z1 - 0.7), bevel=0, color="#54665A", solid=True)
        m.box(W.G, (0.86, 1.75, 0.04), (x, F + 1.05, z1 - 1.38), bevel=0, color=("#7A8E7E", "#7A8E7E", "#8A7432")[i], solid=True)
        m.box("steel_bright", (0.03, 0.1, 0.03), (x - 0.34, F + 1.1, z1 - 1.41), bevel=0)
        m.box(W.G, (0.1, 0.03, 0.004), (x - 0.25, F + 1.22, z1 - 1.402), bevel=0, color="#A8392B" if i == 1 else "#3F8F5A")
    m.box(W.G, (3.0, 0.08, 0.05), (x1 - 1.55, F + 2.04, z1 - 1.38), bevel=0, color="#54665A")
    # machines, a basket and a bench by the door
    p.put("sk_washer", (-76.2, F, z1), 180).put("sk_washer_b", (-75.5, F, z1), 180)
    W.shelf(m, 2.0, (-75.5, F + 1.5, z1), [("carton", "#5F7F9A"), ("bottle", "#3F6B58"), ("packet", "#EDE4D2"), ("carton", "#A8392B"), ("folded", "#8C8377")], 4, ry(180))
    VG.basket(m, (-73.9, F + 0.02, z1 - 0.4), 0.5, 0.4, 0.3)
    m.text(W.G, "WIPE YOUR DUST OFF BEFORE, NOT AFTER", 0.085, (-74.9, F + 2.05, z1 - 0.004), ry(180), 0, font=W.HAND, color="#2F5A5C")
    m.box("steel_dark", (0.3, 0.012, 0.3), (-73.5, F + 0.014, -21.3), bevel=0)
    for x, z in ((-76.0, -21.4), (-70.4, -21.2)):
        m.box("steel_dark", (1.3, 0.06, 0.16), (x, UP - 0.45, z), bevel=0)
        m.box("lamp_cool", (1.2, 0.03, 0.1), (x, UP - 0.49, z), bevel=0, color=(0.8, 0.9, 0.85))
        p.light((x, UP - 0.9, z), "#F0EBDC", 2.6, 7.5, far=45)
    W.keep(p, "homes_wash", m, far=50)
    p.put("sk_washing_b", (-75.6, UP - 0.6, -19.6), 0, solid=False)
    l = Mesh()
    l.rod("steel", (x0, UP - 0.6, -19.6), (x1, UP - 0.6, -19.6), 0.006, seg=4)
    W.keep(p, "homes_wash_line", l, far=40, solid=False)


def upstairs(p):
    m = Mesh()
    for k, i in enumerate(OPEN):
        a, b = unit(i) + 0.15, unit(i + 1) - 0.15
        zb = -18.0 + 0.15
        if k == 0:
            bed(p, m, 5, a + 0.52, -15.9, 90, UP)
            W.turned(m, (b - 0.48, UP, -15.9), -90, W.bunk, (PLUM, BLUE))
        else:
            bed(p, m, 6, b - 0.52, -15.9, -90, UP)
            W.turned(m, (a + 0.48, UP, -16.3), 90, W.bunk, (MOSS, RUST))
        W.turned(m, (unit(i + 0.5), UP, zb), 0, W.lockers, 4, (("#3F5F66", "#8A4B32"), ("#5E6F4A", "#4B5A66"))[k], (("TOVE", "DAG", "IDA", ""), ("SUNE", "", "MAREN", "KIT"))[k])
        W.turned(m, (b - 1.5, UP, Z1 - 0.55), 180, W.table, 1.5, 0.65)
        W.turned(m, (b - 1.6, UP, Z1 - 1.3), 10 - 30 * k, W.chair, ("#3F6B58", "#A8392B")[k])
        W.plant_pot(m, (b - 1.0, UP + 0.76, Z1 - 0.45), 8 + k, 1.1)
        VG.place(m, "desk_lamp", (b - 2.0, UP + 0.76, Z1 - 0.45), 160, ("#8A7432", "#3E5F78")[k])
        W.mug(m, (b - 1.5, UP + 0.76, Z1 - 0.6), 40, "#C9C2B4")
        m.box("cloth", (2.2, 0.012, 2.8), (unit(i + 0.5), UP + 0.006, -14.8), bevel=0, color=("#6B3A30", "#39516B")[k])
        VG.place(m, "jacket", (a + 0.35, UP + 1.75, Z1 - 0.18), 180, ("#B5602F", "#5E6F4A")[k])
        W.pendant(m, (unit(i + 0.5), TOP + 0.02, -14.4), 0.75, ("#8E2F22", "#2F5A4A")[k])
        p.light((unit(i + 0.5), TOP - 1.05, -14.4), WARM, 2.6, 6.5, far=60)
        W.picture(m, (unit(i + 0.5) + 1.3, UP + 1.6, zb), 0, 0.5, 0.36, k)
        p.probe((unit(i + 0.5), UP + 1.6, -14.5), (UNIT, 3.4, 7), "#7A6A55", 0.45)
        p.volume(f"interior_homes_{2 + k}", "interior", (unit(i + 0.5), UP + 1.65, -14.5), (UNIT, 3.3, 7))
    a = unit(1) + 0.15
    for j, (y, z) in enumerate(((1.24, -15.2), (1.2, -15.02), (1.26, -14.86))):
        m.printed("workshop", "photo", (a + 0.004, UP + y, z), ry(90) @ rz(6 * j - 5), hold="tape", curl=0.006)
    scarf(m, (a, UP + 2.25, -15.9), 90, 1.3)
    m.printed("commons", "p_garden", (unit(2) - 0.155, UP + 2.25, -13.0), ry(-90), hold="two")
    flag(m, (unit(4) + 0.15, UP + 2.3, -16.3), 90, 1.1, 0.7)
    # a fiddle on the wall in number 9
    f = Mesh()
    f.cyl("timber", 0.13, 0.05, (0, -0.1, 0.01), rx(90), seg=14, color=1.3).cyl("timber", 0.1, 0.05, (0, 0.1, 0.01), rx(90), seg=14, color=1.3)
    f.box("timber_dark", (0.035, 0.36, 0.03), (0, 0.32, 0.05), bevel=0).box("black", (0.03, 0.2, 0.01), (0, 0.05, 0.065), bevel=0)
    f.cyl("black", 0.035, 0.002, (0, 0.0, 0.061), rx(90), seg=12)
    m.merge(f, (unit(5) - 0.15, UP + 1.9, -13.2), ry(-90) @ rz(12))
    W.keep(p, "homes_upstairs", m, far=60)


def add(p):
    shell(p)
    porch(p)
    common(p)
    bunk_rooms(p)
    washroom(p)
    upstairs(p)
