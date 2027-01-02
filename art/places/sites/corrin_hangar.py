"""Home hangar on the Corrin hub mast, medium size, with the flat and freight lift.

Frame: origin on the floor in the middle, main door at the -Z end, flat and lift behind the +X wall.
The hub mast does not turn. Floor plates give normal weight up to the door line (z = -34).
The Tern parks nose to the door.
"""
import math

import numpy as np

from ..kit.borrow import boots, garment
from ..kit.mesh import Mesh, rx, ry, rz, smooth_path
from ..kit.place import Place
from ..kit.screens import page
from ..kits.hangar import KIT as HANGAR
from ..kits import concourse
from ..kits import hullwork as hw
from ..kits import props as pp
from ..kits.station import KIT as STATION
from . import corrin_print

RING_W = 1.5                                              # the door of the lift to the Ring
X, Z = 22.5, 32.5          # half width, half length
SP, EP, H = 3.25, 3.0, 3.2  # side panel width, end panel width, panel height
DOOR_W, DOOR_H = 16.5, 12.0  # a Tern is 23 wide and, gear down, 9.6 tall
FX0, FX1, FZ0, FZ1, FH = 22.95, 30.6, 13.3, 27.3, 2.95   # the flat
LX0, LX1, LZ0, LZ1 = 22.95, 28.9, 0.3, 6.2               # lift shaft
GY = 4.0                                                  # gallery height
GALLERY = 20.1, 22.5, -9.0, 6.6                            # its deck: x from and to, z from and to
WAYS_OUT = [((-DOOR_W - 0.8, -0.05, -34.9), (DOOR_W + 0.8, DOOR_H + 0.8, -32.9))]  # the main door's glass leaves pass one another: you may see out past them


NUMBERS = 8  # medium hangars there are: one model, stood up eight times


def numbered(p, mat, words, size, at, rot=np.eye(3), depth=0.0, **k):
    """Lettering with the number of the pad in it, {}, as the tower says it. All are made; the game shows the hangar's own."""
    out = abs(at[0]) > 23.5 or at[2] < -34 or at[1] > 17.5
    lots = p.__dict__.setdefault("numbers", {})
    for n in range(1, NUMBERS + 1):
        lots.setdefault((n, out), Mesh()).text(mat, words.format(n), size, at, rot, depth, **k)


def numbers(p):
    for (n, out), m in p.numbers.items():
        p.own_mesh(f"number_{n}{'_out' * out}", m, group=f"home_{n}", solid=False, shadow=False, indoors=not out, far=1000 if out else 90)


def holed(m, w, h, x0, x1, y0, y1, mat, t=0.45, trim="yellow"):
    """Wall 0..w by 0..h, face at z=0 looking to +Z, with a hole and a trim round it."""
    for a, b, c, d in ((0, x0, 0, h), (x1, w, 0, h), (x0, x1, y1, h), (x0, x1, 0, y0)):
        if b - a > 0.01 and d - c > 0.01:
            m.slab(mat, a, b, c, d, -t, 0, bevel=0.01)
            m.collide((b - a, d - c, t), ((a + b) / 2, (c + d) / 2, -t / 2))
    e, i = 0.12, 0.012  # the frame stands a little into the opening, so that it covers the cut edge of the wall
    for a, b, c, d in ((x0 - e, x0 + i, y0 - e, y1 + e), (x1 - i, x1 + e, y0 - e, y1 + e), (x0 + i, x1 - i, y1 - i, y1 + e), (x0 + i, x1 - i, y0 - e, y0 + i)):
        if d > 0.05:
            m.slab(trim, a, b, max(c, 0), d, -t - 0.03, 0.05, bevel=0.012)


def ring_lift(p):
    """The lift to the arrivals hall on the wheel, in the middle of the back wall. Its car stands inside the hub's neck."""
    m, w, h = Mesh(), concourse.DOOR_W, concourse.DOOR_H
    c = EP / 2
    holed(m, EP, H, c - w / 2, c + w / 2, 0, h, "hangar_panel", t=0.1)
    for a, b in ((0, c - w / 2 - 0.12), (c + w / 2 + 0.12, EP)):  # the painted dado runs on to the frame
        m.slab("blue_grey", a, b, 0, 0.98, 0, 0.004, bevel=0, color=0.95)
        m.slab("yellow", a, b, 0.98, 1.025, 0, 0.0045, bevel=0, color=0.9)
        m.slab("rubber", a, b, 0.5, 0.66, 0, 0.055, bevel=0.008)
    for x in (c - w / 2 - 0.01, c + w / 2 + 0.01):  # reveals, from the frame to the doors
        m.slab("steel_dark", x - 0.012, x + 0.012, 0, h + 0.02, -0.2, -0.09, bevel=0)
    m.slab("steel_dark", c - w / 2, c + w / 2, h - 0.012, h + 0.012, -0.2, -0.09, bevel=0)
    m.slab("steel_clean", c - w / 2, c + w / 2, -0.02, 0.006, -0.32, 0.03, bevel=0)
    m.box("black", (2.5, 0.52, 0.1), (c, h + 0.45, 0.05), bevel=0.012)
    m.box("yellow", (2.5, 0.05, 0.104), (c, h + 0.215, 0.05), bevel=0.004)
    m.text("sign_ink", "Lift to the Ring", 0.2, (c, h + 0.45, 0.102), depth=0.0)
    m.text("sign_amber", "Arrivals, shops, work, the Long Table", 0.085, (c, h + 0.29, 0.102), depth=0.0)
    m.box("steel_clean", (0.1, 0.2, 0.012), (c + w / 2 + 0.3, 1.2, 0.01), bevel=0.003)
    m.cyl("lamp_green", 0.022, 0.006, (c + w / 2 + 0.3, 1.22, 0.016), rx(90), seg=16, color=0.35)
    p.own_mesh("wall_ring_lift", Mesh().merge(m, (c, 0, Z), ry(180)), indoors=True)
    concourse.add_ride(p, "ring", (0, 0, Z + 1.5), ry(180), 180, "TO THE RING", "Go down to the Ring")
    p.volume("gravity_ring_lift", "gravity", (0, 1.4, Z + 2.0), (3.0, 3.4, 3.2), (0, -9.81, 0))
    p.volume("interior_ring_lift", "interior", (0, 1.4, Z + 2.0), (3.0, 3.4, 3.2))


def shell(p, g):
    m = Mesh()
    m.box("floor_polished", (2 * X, 0.4, 2 * Z + 3.1), (0, -0.2, -1.55), bevel=0)
    m.box("wall_panel_dark", (2 * X + 0.6, 0.1, 2 * Z + 1), (0, 17.5, 0), bevel=0, color=0.75)
    p.collide((60, 0.5, 70), (3.5, -0.25, -0.1))
    p.collide((60, 0.6, 70), (3.5, 17.8, 0))
    # panels: 20 along each side, 15 across each end, 5 high
    omit = {(10, 0), (11, 0), (10, 1), (11, 1), (14, 0), (16, 0), (17, 0)}
    def panel(c, yaw, i, j, high=False):
        u = g.random()
        n = "hg_panel_vent" if u < 0.16 and j == 2 else "hg_panel_service" if u < 0.2 and j == 1 else "hg_panel"
        if j == 0:
            n = "hg_panel_low"
        if n == "hg_panel_service" and not (c[0] == X and GALLERY[2] + 0.3 < c[2] - 1.05 and c[2] - 0.15 < GALLERY[3] - 0.3):
            n = "hg_panel_vent"  # a cabinet is only where someone on the gallery can open it, clear of the rails
        if j == 3 and high:
            n = "hg_window" if (i % 6) not in (0, 5) else "hg_window_dark"
        t = 0.62 if g.random() < 0.14 else 0.86 + 0.14 * g.random()
        p.put(n, c, yaw, ((SP if yaw in (90, -90) else EP) / 3.2, 1, 1), t if "window" not in n else None, solid=False)
        if "window" not in n:
            p.put(n + "_rivets", c, yaw, ((SP if yaw in (90, -90) else EP) / 3.2, 1, 1), t, solid=False)
    for i in range(20):
        z = -Z + SP * (i + 0.5)
        for j in range(5):
            y = H * (j + 0.5)
            if (i, j) not in omit:
                panel((X, y, z), -90, i, j, True)
            panel((-X, y, z), 90, i, j, i % 6 in (1, 2, 3))
    for i in range(15):
        x = -X + EP * (i + 0.5)
        for j in range(5):
            y = H * (j + 0.5)
            if abs(x) > DOOR_W or j >= 4:
                panel((x, y, -Z), 0, i, j)
            if (i, j) != (7, 0):  # the lift to the Ring
                panel((x, y, Z), 180, i, j)
    for s in (-1, 1):
        m.box("steel_dark", (0.05, 17.5, 2 * Z), (s * (X + 0.1), 8.75, 0), bevel=0) if s < 0 else None
        m.box("wall_panel_dark", (0.1, 1.5, 2 * Z), (s * (X + 0.02), 16.75, 0), bevel=0)
        m.box("wall_panel_dark", (2 * X, 1.5, 0.1), (0, 16.75, s * (Z + 0.02)), bevel=0)
        for i in range(7):
            z = -Z + 0.35 + (2 * Z - 0.7) * i / 6
            if s > 0 and (i == 3 or i == 4 or i == 5):
                z = {3: -0.3, 4: 12.7, 5: 27.8}[i]
            p.put("hg_column", (s * X, 0, z), -90 * s)
        m.box("yellow", (0.34, 0.09, 2 * Z - 0.4), (s * (X - 1.3), 12.85, 0), bevel=0)
        m.box("yellow", (0.05, 0.5, 2 * Z - 0.4), (s * (X - 1.3), 12.6, 0), bevel=0)
        m.box("steel", (0.1, 0.1, 2 * Z - 0.4), (s * (X - 1.3), 12.95, 0), bevel=0)
    for x0, x1, y in ((-X, -1.3, 0), (1.3, X, 0), (-1.3, 1.3, 3.0)):
        m.slab("steel_dark", x0, x1, y, 17.5, Z + 0.075, Z + 0.125, bevel=0)
    for s in (-1, 1):
        m.slab("steel_dark", *sorted((s * DOOR_W, s * X)), 0, 17.5, -Z - 0.13, -Z - 0.07, bevel=0)
        m.slab("steel_dark", *sorted((s * (X + 0.02), s * (X + 0.07))), 0, 17.5, -35.2, -Z + 0.3, bevel=0)  # the end of the door pocket, and the back of the corner
    # the painted dado runs on past the flat's door and under its window
    for z0, z1 in ((13.0, 13.805), (15.445, 16.25), (19.5, 26.0)):
        m.slab("blue_grey", X - 0.004, X, 0, 0.88 if z0 > 19 else 0.98, z0, z1, bevel=0, color=0.95)
        if z0 < 19:
            m.slab("yellow", X - 0.0045, X, 0.98, 1.025, z0, z1, bevel=0, color=0.9)
        m.slab("rubber", X - 0.055, X, 0.5, 0.66, z0, z1, bevel=0.008)
    # skirting closes the foot of every wall, and stops at each opening's frame
    for x0, x1, z0, z1 in ((-X, -X + 0.03, -Z, Z), (-X, -RING_W / 2 - 0.12, Z - 0.03, Z), (RING_W / 2 + 0.12, X, Z - 0.03, Z), (-X, -DOOR_W - 0.75, -Z, -Z + 0.03), (DOOR_W + 0.75, X, -Z, -Z + 0.03),
                           (X - 0.03, X, -Z, 0.48), (X - 0.03, X, 6.02, 13.805), (X - 0.03, X, 15.445, Z)):
        m.slab("rubber", x0, x1, -0.01, 0.2, z0, z1, bevel=0)  # not steel, which mirrors the daylight from the main door
    # back of the +X wall, round the openings
    for z0, z1, y0 in ((-Z, 0, 0), (0, 6.5, 6.4), (6.5, 13, 0), (13, 16.25, 3.2), (16.25, 19.5, 0), (19.5, 26, 3.2), (26, Z, 0)):
        m.slab("steel_dark", X + 0.07, X + 0.13, y0, 17.5, z0, z1, bevel=0)
        p.collide((0.45, 17.5 - y0, z1 - z0), (X + 0.225, (17.5 + y0) / 2, (z0 + z1) / 2))
    p.collide((0.5, 18, 2 * Z), (-X - 0.25, 9, 0))
    for x0, x1, y in ((-X, -1.5, 0), (1.5, X, 0), (-1.5, 1.5, 3.2)):
        p.collide((x1 - x0, 18 - y, 0.5), ((x0 + x1) / 2, (18 + y) / 2, Z + 0.25))
    for s in (-1, 1):
        p.collide((X - DOOR_W, 18, 0.4), (s * (X + DOOR_W) / 2, 9, -Z - 0.2))
        p.collide((X - DOOR_W, 18, 0.5), (s * (X + DOOR_W) / 2, 9, -35.4))
        p.collide((0.5, 18, 3.4), (s * (X + 0.25), 9, -Z - 1.6))
    p.collide((2 * DOOR_W, 5.9, 3.2), (0, DOOR_H + 3.05, -Z - 1.6))
    # openings in the +X wall. Local x runs along +Z.
    def opening(name, w, h, hole, z0, mat):
        o = Mesh()
        holed(o, w, h, *hole, mat)
        q = Mesh().merge(o, (X, 0, z0), ry(-90))
        p.own_mesh(name, q)
    opening("wall_flat_door", 3.25, 3.2, (0.925, 2.325, 0, 2.3), 13.0, "hangar_panel")
    opening("wall_flat_window", 6.5, 3.2, (0.9, 5.6, 1.0, 2.45), 19.5, "hangar_panel")
    ring_lift(p)
    o = Mesh()
    holed(o, 6.5, 3.75, 0.6, 5.9, 0, 3.45, "hangar_panel")
    up = Mesh()
    holed(up, 6.5, 2.65, 0.6, 5.9, 0, 2.3, "hangar_panel")
    o.merge(up, (0, 3.75, 0))
    p.own_mesh("wall_lift", Mesh().merge(o, (X, 0, 0), ry(-90)), indoors=True)
    m.box("glass", (0.03, 1.45, 4.7), (X + 0.2, 1.725, 22.75), bevel=0)
    p.collide((0.1, 1.45, 4.7), (X + 0.2, 1.725, 22.75))
    # roof
    r = Mesh()

    def add(name, at, yaw=0, scale=1.0):
        r.merge(p._find(name)[1], at, ry(yaw), scale, col=False)

    for i in range(11):
        add("hg_truss_45", (0, 17.42, -Z + 6.5 * i))
    for i in range(9):
        r.box("steel_dark", (0.12, 0.16, 2 * Z), (-20 + 5 * i, 16.05, 0), bevel=0)
        r.box("steel_dark", (0.1, 0.12, 2 * Z), (-20 + 5 * i, 17.36, 0), bevel=0)
    for i in range(6):  # wind bracing across the bays
        for s in (-1, 1):
            z = -Z + 13 * (i % 5)
            r.beam("steel_dark", (s * 20, 16.05, z), (s * 0.3, 16.05, z + 13), 0.09)
    run, long = [-Z + 2 * Z * (i + 0.5) / 6 for i in range(6)], (2 * Z / 6 / 9.75, 1, 1)  # pipes and ducts go from wall to wall
    for x in (-11, 8):
        for i in range(6):
            add("hg_pipes_10", (x, 15.5, run[i]), 90, long)
    for i in range(8):
        for j in range(10):
            add("st_lamp_panel", (-18.5 + 5.28 * i, 15.72, -Z + 3.25 + 6.5 * j), scale=(1.15, 1, 1.15))
    for i in range(6):
        add("hg_duct_10", (X - 0.75, 8.55, run[i]), 90, long)
        add("hg_duct_10", (-X + 0.75, 10.6, run[i]), 90, long)
        add("hg_pipes_10", (-X + 0.3, 6.6, run[i]), 90, long)
        add("hg_pipes_10", (X - 0.3, 7.2, run[i]), -90, long)
    for z, t in ((-Z, 1), (Z, -1)):  # collars where they go through
        for x, y in ((X - 0.75, 8.55), (-X + 0.75, 10.6)):
            r.cyl("steel_dark", 0.5, 0.05, (x, y, z), rx(90 * t), seg=24, bevel=0.01)
        for x, y in ((-X + 0.3, 6.6), (X - 0.3, 7.2), (-11, 15.5), (8, 15.5)):
            r.box("steel_dark", (0.3, 0.95, 0.05), (x, y + 0.29, z + 0.02 * t), bevel=0.01)
    p.own_mesh("roof", r)
    p.put("hg_crane", (0, 13.1, 3.5))
    p.own_mesh("shell", m, indoors=True)


def markings(p):
    m = Mesh()
    line = lambda x0, x1, z0, z1, mat="yellow", c=0.9: m.slab(mat, x0, x1, 0.001, 0.007, z0, z1, bevel=0, color=c)
    for s in (-1, 1):
        line(*sorted((s * 13.3, s * 13.5)), -31, 23.2)
        line(*sorted((s * 17.6, s * 17.72)), -30, 26, "paint_white", 0.8)
    line(-13.5, 13.5, 23.0, 23.2)
    for i in range(33):
        x = -16.2 + i
        m.prism("yellow" if i % 2 else "black", [(x, -31.9), (x + 1, -31.9), (x + 0.6, -31.1), (x - 0.4, -31.1)], 0.006, (0, 0.001, 0), bottom=False)
    for z in range(-28, 22, 3):
        line(-0.09, 0.09, z, z + 1.7)
    flat = rx(-90)
    m.text("yellow", "KEEP CLEAR OF DOOR SWEEP", 0.75, (0, 0.002, -29.2), ry(180) @ flat, 0.005, color=0.9)
    numbered(p, "yellow", "{}", 2.6, (0, 0.002, 25.8), flat, 0.005, color=0.9)
    m.text("paint_white", "FREIGHT", 0.6, (18.9, 0.002, 3.25), ry(-90) @ flat, 0.005, color=0.8)
    for x in (-16.4, -14.0):  # loading square by the cargo ramp
        line(x - 0.06, x + 0.06, -11.0, -5.0)
    for z in (-11.0, -5.0):
        line(-16.46, -13.94, z - 0.06, z + 0.06)
    m.text("yellow", "LOAD", 0.8, (-13.2, 0.002, -8.0), ry(90) @ flat, 0.005, color=0.9)
    # wall lettering
    numbered(p, "steel_dark", "{}", 2.3, (-X + 0.02, 7.65, -14.9), ry(90), 0.02)  # between two columns, above the pipes
    numbered(p, "steel_dark", "CORRIN HUB  PAD {}", 0.9, (0, 13.3, -Z + 0.02), depth=0.02)
    m.text("steel_dark", "FREIGHT LIFT", 0.32, (X - 0.02, 6.5, 3.25), ry(-90), 0.01)
    numbered(p, "steel_dark", "FLAT {}", 0.2, (X - 0.02, 2.62, 14.62), ry(-90), 0.01)
    # yellow door frame
    for s in (-1, 1):
        m.slab("yellow", *sorted((s * DOOR_W, s * (DOOR_W + 0.75))), 0, DOOR_H + 0.75, -Z - 0.5, -Z + 0.3, bevel=0.03)
        p.collide((0.75, DOOR_H, 0.8), (s * (DOOR_W + 0.375), DOOR_H / 2, -Z - 0.1))
        p.collide((1.2, DOOR_H + 1.35, 0.8), (s * (DOOR_W + 0.6), DOOR_H / 2 + 0.475, -35.9))  # the orange jamb outside
        for y in (3.2, 6.5):
            m.box("yellow", (0.3, 0.3, 0.7), (s * (DOOR_W + 0.95), y, -Z + 0.1), bevel=0.02)
        m.cyl("steel_dark", 0.14, 0.12, (s * (DOOR_W + 0.35), DOOR_H + 0.75, -Z), seg=12)
        m.sphere("lamp_amber", 0.13, (s * (DOOR_W + 0.35), DOOR_H + 0.9, -Z), seg=12, rings=8)
    m.slab("yellow", -DOOR_W, DOOR_W, DOOR_H, DOOR_H + 0.75, -Z - 0.5, -Z + 0.3, bevel=0.03)
    m.text("black", "KEEP CLEAR OF DOOR SWEEP", 0.36, (0, DOOR_H + 0.2, -Z + 0.3), depth=0.01, track=0.05)
    for s in (-1, 1):
        for i in range(10):
            m.box("black", (0.5, 0.18, 0.01), (s * (DOOR_W - 0.6 - 0.75 * i), DOOR_H + 0.375, -Z + 0.303), rz(45 * s), bevel=0)
    m.slab("steel", -22.4, 22.4, -0.02, 0.012, -34.75, -33.0, bevel=0)
    for z in (-33.3, -33.8, -34.3):
        m.slab("black", -22.4, 22.4, 0.012, 0.018, z - 0.06, z + 0.06, bevel=0)
    p.own_mesh("markings", m, indoors=True)


def main_door(p):
    """Five leaves on three tracks. 1 and 2 stack to the left, 3, 4 and 5 to the right."""
    LEAF = 2 * DOOR_W / 5
    track = {1: -33.3, 2: -33.8, 3: -34.3, 4: -33.8, 5: -33.3}
    for i in range(1, 6):
        x = LEAF * (i - 3)
        end = (22.4 - LEAF / 2) * (-1 if i < 3 else 1)  # clear way out 31.6 wide
        m = Mesh().merge(HANGAR.pieces["hg_leaf"], scale=(LEAF / 5.4, DOOR_H / 10, 1))
        m.text("steel_dark", str(i), 0.35, (-2.0, 0.75, 0.13), depth=0.004)
        p.moving(f"door_main_{i}", "door", m, (x, 0.02, track[i]), (end - x, 0, 0), 14.0, radius=2.0, use_at=(18.4, 0, -29.6))
    p.put("pr_terminal_door", (18.6, 0, -30.6), 0)


def hull(p, g):
    """The outside, x -24..31, y -1.6..18.4, z -35.7..34.3: skin, frames every 8.65 m, and something with a use in each bay."""
    m = Mesh()
    y0, y1, za, zb = -1.6, 18.4, -35.7, 34.3
    fz = [-35.35 + 8.63 * i for i in range(9)]
    tiers = ((1.3, 6.3), (7.1, 12.3), (13.1, 18.0))
    low = Mesh()  # small fittings, drawn only from nearby
    # skins. The +X side is open where the lift shaft and the flat stand out
    m.slab("hull_white", -24, -23.6, y0, y1, za, zb, bevel=0)
    for a, b, c, d in ((za, -0.6, y0, y1), (-0.6, 7.1, 9.3, y1), (7.1, zb, 3.6, y1), (7.1, 12.8, y0, 3.6), (27.8, zb, y0, 3.6), (12.8, 27.8, y0, -1.3)):
        m.slab("hull_white", 23.6, 24, c, d, a, b, bevel=0)
    m.slab("hull_white", -24, 24, y1 - 0.4, y1, za, zb, bevel=0)
    m.slab("hull_grey", -24, 24, y0, y0 + 0.4, za, zb, bevel=0)
    for a, b, c, d in ((-24, -1.8, y0, y1), (1.8, 24, y0, y1), (-1.8, 1.8, 3.4, y1), (-1.8, 1.8, y0, -0.6)):  # round the lift to the Ring
        m.slab("hull_white", a, b, c, d, zb - 0.4, zb, bevel=0)
    plan = {-1: ("windows radiator hatch pipes windows2 radiator pipes hatch", "bottles windows plate windows2 sign sign windows vents", "windows cabinets windows vents pipes windows plate windows"),
            1: ("hatch radiator pipes radiator . . . cabinets", "windows2 vents windows bottles . sign sign windows", "pipes windows plate windows vents windows cabinets windows")}
    for s in (-1, 1):
        rot, x = ry(90 * s), 24.0 * s
        out = (s, 0, 0)
        gaps = ((-0.6, 7.1, -2, 9.9), (12.8, 27.8, -2, 3.9)) if s > 0 else ()  # where the blocks stand
        def clear(z, y):
            return not any(a - 0.5 < z < b + 0.5 and c < y < d for a, b, c, d in gaps)
        def runs(z, y, size=8.0):
            """The stretches of a trim along the side that stay clear of the blocks: the flat and the lift are rooms behind it."""
            spans = [(z - size / 2, z + size / 2)]
            for a, b, c, d in gaps:
                if c < y < d:
                    spans = [t for lo, hi in spans for t in ((lo, min(hi, a)), (max(lo, b), hi)) if t[1] - t[0] > 0.05]
            return [((lo + hi) / 2, hi - lo) for lo, hi in spans]
        for i, z in enumerate(fz):
            hw.frame(m, (x, y0 if clear(z, 0) else 4.0 if clear(z, 5) else 10.0, z), (x, y1, z), out)
            if i % 2 == 0 and clear(z, 12):
                hw.flood(low, (x + 0.5 * s, 12.7, z), rot, down=True)
        for i in range(8):
            z, w = (fz[i] + fz[i + 1]) / 2, 8.63 - 1.0
            for y in (6.7, 12.7):  # stringers
                for c, size in runs(z, y):
                    m.box("hull_grey", (0.3, 0.34, size), (x + 0.12 * s, y, c), bevel=0.04)
            for c, size in runs(z, 0):
                m.box("hull_dark", (0.5, 2.3, size), (x + 0.17 * s, -0.4, c), bevel=0.06)
                m.box("hull_orange", (0.02, 0.22, size), (x + 0.425 * s, 0.35, c), bevel=0)
            for t, (a, b) in enumerate(tiers):
                kind = plan[s][t].split()[i]
                if kind == "sign":
                    continue
                room = max(runs(z, a + 0.2, w), key=lambda r: r[1], default=(0, 0))  # what the blocks leave of the bay
                if kind != "." and clear(z, a + 0.2) and room[1] > 3:
                    hw.fit(m if kind in ("windows", "windows2", "radiator", "plate") else low, kind, (x, (a + b) / 2, room[0]), rot, room[1], b - a, i + 3 * t)
        n = [i for i, kind in enumerate(plan[s][1].split()) if kind == "sign"][::s and -s]  # read from the left as you look at it
        for i, word, size, y in ((n[0], "CORRIN", 1.75, 8.85), (n[1], "{}", 3.1, 8.15)):  # one word to a bay, clear of the frames
            numbered(p, "black", word, size, (x + 0.02 * s, y, (fz[i] + fz[i + 1]) / 2), rot, 0.0, track=0.05)
    # top: ducts, heat panels, tanks, a walkway
    up = rx(-90)
    for z in fz:
        hw.frame(m, (-24, y1, z), (24, y1, z), (0, 1, 0))
        hw.frame(m, (-24, y0, z), (24, y0, z), (0, -1, 0))
    for x in (-14, 14):
        m.slab("hull_grey", x - 1.2, x + 1.2, y1 + 0.3, y1 + 1.7, -30, 28, bevel=0.15)
        for i in range(12):
            m.box("steel_dark", (2.6, 1.55, 0.18), (x, y1 + 1.0, -28.5 + 5.0 * i), bevel=0.03)
    for i in range(8):
        z = (fz[i] + fz[i + 1]) / 2
        for x, kinds in ((-19.6, "radiator vents radiator cabinets"), (-7.2, "radiator bottles plate radiator"), (7.2, "plate radiator cabinets bottles"), (19.6, "vents radiator pipes radiator")):
            kind = kinds.split()[(i * 3 + int(x)) % 4]
            hw.fit(m if kind in ("radiator", "plate") else low, kind, (x, y1, z), up, 7.0 if abs(x) > 10 else 9.0, 7.0, i)
        for s in (-1, 1):  # underside: pipes and heat panels
            hw.fit(low, ("pipes", "vents", "radiator")[(i + s) % 3], (12 * s, y0, z), rx(90), 14, 6.0, i)
    m.box("grating", (1.2, 0.03, 62), (0, y1 + 0.75, -1), bevel=0)
    for s in (-1, 1):
        m.box("steel_dark", (0.06, 0.16, 62), (0.6 * s, y1 + 0.72, -1), bevel=0)
        for y in (0.55, 1.05):
            low.rod("yellow", (0.6 * s, y1 + 0.75 + y, -32), (0.6 * s, y1 + 0.75 + y, 30), 0.025, seg=6)
        for z in np.arange(-32, 30.5, 3.1):
            low.rod("yellow", (0.6 * s, y1 + 0.7, z), (0.6 * s, y1 + 1.8, z), 0.03, seg=6)
    # corners where the faces meet
    for x in (-24, 24):
        for y in (y0, y1):
            m.box("hull_grey", (0.9, 0.9, zb - za + 0.4), (x, y, (za + zb) / 2), bevel=0.2)
        for z in (za, zb):
            m.box("hull_grey", (0.9, y1 - y0 + 0.9, 0.9), (x, (y0 + y1) / 2, z), bevel=0.2)
    for z in (za, zb):
        for y in (y0, y1):
            m.box("hull_grey", (48, 0.9, 0.9), (0, y, z), bevel=0.2)
    # the front: a deep door surround, wide jambs with a number, a ladder and lamps, a lit name over the door
    w, h = DOOR_W, DOOR_H + 0.2
    m.slab("steel_dark", -w, w, h + 0.01, 17.4, -35.2, -33.0, bevel=0)
    m.slab("hull_white", -23.6, 23.6, h + 0.95, y1 - 0.4, -35.85, -35.2, bevel=0)
    back = ry(180)
    for sx in (-1, 1):
        m.slab("hull_white", *sorted((sx * (w + 0.8), sx * 23.6)), y0, h + 1.0, -35.85, -35.2, bevel=0)
        m.slab("orange", *sorted((sx * w, sx * (w + 0.95))), -0.2, h + 0.95, -36.3, -35.0, bevel=0.08)
        m.slab("steel_dark", *sorted((sx * (w + 0.95), sx * (w + 1.2))), -0.2, h + 0.95, -36.1, -35.0, bevel=0.04)
        for k in range(10):  # chevrons up the jamb
            m.box("black", (0.62, 0.2, 0.01), (sx * (w + 0.47), 0.9 + 1.2 * k, -36.303), rz(40 * sx), bevel=0)
        m.box("steel_dark", (0.3, 7.4, 0.12), (sx * (w + 1.7), 6.5, -35.9), bevel=0.03)
        m.box("lamp_cool", (0.12, 7, 0.02), (sx * (w + 1.7), 6.5, -35.965), bevel=0)
        numbered(p, "black", "{}", 3.2, (sx * 21.2, 8.2, -35.855), back, 0.0, color=2.2)
        hw.ladder(low, (sx * 19.4, 6.0, -35.85), back, 13.0)
        hw.fit(low, "cabinets" if sx < 0 else "vents", (sx * 21.4, 2.9, -35.85), back, 3.6, 4.0, 1)
        hw.windows(m, (sx * 19.5, 15.6, -35.85), back, 4, lit=(1, 0, 1, 1))
        m.box("hull_grey", (0.5, 4.2, 0.4), (sx * 12.0, 15.6, -35.95), bevel=0.06)
    m.slab("orange", -w - 0.95, w + 0.95, h, h + 0.95, -36.3, -35.0, bevel=0.08)
    m.box("steel_dark", (19, 2.3, 0.3), (0, 15.6, -35.95), bevel=0.06)
    m.box("black", (18.6, 1.9, 0.02), (0, 15.6, -36.11), bevel=0)
    numbered(p, "window_warm", "CORRIN RING   PAD {}", 0.95, (0, 15.15, -36.125), back, 0.02, track=0.1)
    for x in np.arange(-14.4, 14.5, 4.8):  # lamps under the lintel shine on the sill
        m.box("steel_dark", (1.3, 0.22, 0.5), (x, h - 0.1, -35.9), bevel=0.04)
        m.box("lamp_cool", (1.1, 0.02, 0.3), (x, h - 0.22, -35.9), bevel=0)
    # sill pad
    m.box("steel_dark", (36, 0.5, 6.4), (0, -0.27, -38.4), bevel=0.04)
    m.box("concrete", (29.4, 0.04, 6.0), (0, -0.01, -38.4), bevel=0, color=0.75)  # dry: nothing stays wet out here
    m.box("orange", (36.2, 0.3, 0.12), (0, -0.27, -41.62), bevel=0.02)
    for x in range(-14, 15, 2):
        m.slab("yellow" if (x // 2) % 2 else "black", x - 1, x + 1, 0.011, 0.018, -41.4, -40.9, bevel=0)
    for x in (-12, -4, 4, 12):
        m.beam("hull_grey", (x, -0.4, -41.0), (x, -4.5, -35.6), 0.45)
        m.beam("hull_grey", (x, -4.5, -35.9), (x, -1.4, -35.9), 0.45)
        m.box("steel_dark", (1.0, 0.9, 0.3), (x, -4.4, -35.95), bevel=0.05)
    for x in (-14.7, 14.7):
        for z in (-41.2, -38.4, -36.2):
            m.cyl("steel_dark", 0.1, 0.25, (x, 0, z), seg=8)
            m.sphere("lamp_green" if x > 0 else "lamp_red", 0.12, (x, 0.32, z), seg=10, rings=6)
    p.collide((36, 0.5, 6.4), (0, -0.25, -38.4))
    # lift shaft on the +X side: skin, corner posts, a goods hatch to dock at, its number
    lx, ly0, ly1, a, b = LX1 + 0.8, -1.6, 9.9, LZ0 - 1, LZ1 + 1
    m.slab("hull_white", LX1 + 0.3, lx, ly0, ly1, a, b, bevel=0)
    m.slab("hull_grey", 23.5, lx + 0.02, 9.2, ly1 + 0.02, a - 0.02, b + 0.02, bevel=0)  # the grey bands lie on the white skin
    m.slab("hull_white", 23.5, lx, ly0, 9.4, a, a + 0.5, bevel=0)
    m.slab("hull_white", 23.5, lx, ly0, 9.4, b - 0.5, b, bevel=0)
    m.slab("hull_grey", 23.5, lx + 0.02, ly0 - 0.02, -1.0, a - 0.02, b + 0.02, bevel=0)
    for z, o in ((a, -1), (b, 1)):
        m.box("hull_grey", (0.7, ly1 - ly0 + 0.5, 0.7), (lx - 0.1, (ly0 + ly1) / 2, z), bevel=0.12)
        hw.pipes(low, (26.6, 7.4, z), ry(90 - 90 * o), 5.0, 3, 2 + o)
        hw.fit(low, "vents", (26.6, 2.4, z), ry(90 - 90 * o), 5.4, 4.0, 1)
    for y in (ly0, ly1):
        m.box("hull_grey", (0.7, 0.7, b - a + 0.7), (lx - 0.1, y, (a + b) / 2), bevel=0.12)
        for z in (a, b):
            m.box("hull_grey", (6.2, 0.7, 0.7), (26.6, y, z), bevel=0.12)
    zc, rot = (a + b) / 2, ry(90)
    q = Mesh()
    hw.plate(q, "hull_orange", 5.2, 5.2, 0.05, 0.4)
    hw.plate(q, "steel_dark", 4.6, 4.6, 0.3, 0.35, hole=(3.9, 3.9, 0.25))
    hw.bolts(q, 4.25, 4.25, 0.5, 0.3, 0.035)
    for k in range(6):  # roller door
        q.box("hull_grey", (3.9, 0.6, 0.1), (0, -1.62 + 0.65 * k, 0.08), bevel=0.03)
    for sg in (-1, 1):
        q.box("yellow", (0.5, 0.16, 0.5), (sg * 2.0, -2.35, 0.25), bevel=0.03)
        q.box("lamp_amber", (0.3, 0.12, 0.02), (sg * 1.6, 2.13, 0.31), bevel=0)
    m.merge(q, (lx, 3.6, zc), rot, col=False)
    numbered(p, "black", "FREIGHT {}", 0.75, (lx + 0.01, 7.3, zc), rot, 0.0, track=0.06, color=2.2)
    # the flat: a lighter block with its own frame, a hooded window, a heat panel and a planted look
    fx, a, b = FX1 + 0.42, FZ0 - 0.4, FZ1 + 0.4
    for c, d, e, f in ((-0.45, 0.8, a, b), (2.4, FH + 0.3, a, b), (0.8, 2.4, a, 16.8), (0.8, 2.4, 22.0, b)):
        m.slab("hull_white", fx - 0.05, fx + 0.02, c, d, e, f, bevel=0)
    m.slab("hull_white", 23.2, fx + 0.02, FH + 0.25, FH + 0.9, a - 0.1, b + 0.1, bevel=0)
    m.slab("hull_grey", 23.2, fx + 0.02, -1.4, -0.45, a - 0.1, b + 0.1, bevel=0)
    for z in (a + 0.12, b - 0.12):
        m.slab("hull_white", 23.2, fx, -0.5, FH + 0.3, z - 0.12, z + 0.12, bevel=0)
    for y in (-1.4, FH + 0.9):
        m.box("hull_grey", (0.5, 0.5, b - a + 0.7), (fx, y, (a + b) / 2), bevel=0.1)
        for z in (a, b):
            m.box("hull_grey", (7.8, 0.5, 0.5), (27.1, y, z), bevel=0.1)
    for z in (a, b):
        m.box("hull_grey", (0.5, FH + 2.7, 0.5), (fx, 1.2, z), bevel=0.1)
    m.slab("hull_orange", fx, fx + 0.5, 2.42, 2.6, 16.4, 22.4, bevel=0.03)  # hood over the window
    m.slab("hull_orange", fx, fx + 0.3, 0.6, 0.78, 16.4, 22.4, bevel=0.03)
    for z in (16.6, 22.2):
        m.slab("hull_grey", fx, fx + 0.35, 0.7, 2.5, z - 0.14, z + 0.14, bevel=0.03)
    hw.fit(low, "cabinets", (fx + 0.02, 1.0, 25.1), rot, 4.2, 3.0, 1)
    hw.vents(low, (fx + 0.02, 1.2, 14.8), rot, 1.9, 1.3)
    numbered(p, "black", "FLAT {}", 0.42, (fx + 0.03, 2.85, 24.9), rot, 0.0, track=0.06, color=2.2)
    for i in range(3):
        hw.fit(m, ("radiator", "plate", "radiator")[i], (27.0, FH + 0.9, a + 2.6 + 4.8 * i), rx(-90) @ rz(0), 6.0, 4.0, i)
    m.merge(hw.seen_to(low, 450))
    hw.own(p, "hull", m, group="hull", solid=False)
    p.put("ex_radiator", (-8, 20.2, -14), 0, solid=False, group="hull")
    p.put("ex_dish", (4.2, 18.4, 28), 0, solid=False, group="hull")
    for x in (-24, 24):
        for z in (-35, 34):
            p.put("ex_nav_light", (x, 18.8, z), scale=2, solid=False, group="hull")


def gallery(p):
    """Gallery at 4 m along the +X wall: from the lift to a stair near the middle."""
    m = Mesh()
    x0, x1, z0, z1 = GALLERY
    m.slab("steel_dark", x0, x1, GY - 0.12, GY - 0.03, z0, z1, bevel=0)
    m.slab("grating", x0, x1, GY - 0.02, GY, z0, z1, bevel=0)
    m.slab("yellow", x0 - 0.06, x0, GY - 0.3, GY + 0.1, z0, z1, bevel=0.01)
    p.collide((x1 - x0, 0.2, z1 - z0), ((x0 + x1) / 2, GY - 0.1, (z0 + z1) / 2))
    for i in range(6):
        z = z0 + 0.3 + (z1 - z0 - 0.6) * i / 5
        m.beam("steel_dark", (x0, GY - 0.2, z), (x1, GY - 0.2, z), 0.12, 0.16)
    for z in (-8.7, -5.7, -2.7, 0.2, 6.3):  # braces to the wall, clear of the lift's opening
        m.beam("steel_dark", (x0 + 0.4, GY - 0.25, z), (x1, GY - 1.5, z), 0.1)
        m.box("steel_dark", (0.03, 0.4, 0.24), (x1 - 0.015, GY - 1.45, z), bevel=0.004)
    for i in range(5):  # its underside, which you walk under to the freight lift: pale plates, and a lamp in each
        a, b = (z0 + 0.3 + (z1 - z0 - 0.6) * k / 5 + s for k, s in ((i, 0.09), (i + 1, -0.09)))
        m.slab("wall_panel", x0 + 0.14, x1 - 0.03, GY - 0.15, GY - 0.12, a, b, bevel=0.006)
        m.box("steel_dark", (0.26, 0.05, 1.3), ((x0 + x1) / 2, GY - 0.175, (a + b) / 2), bevel=0.008)
        m.box("lamp_cool", (0.18, 0.02, 1.2), ((x0 + x1) / 2, GY - 0.205, (a + b) / 2), bevel=0, color=0.45)
    m.slab("steel_dark", x0 + 0.02, x0 + 0.12, GY - 0.36, GY - 0.12, z0, z1, bevel=0)  # carries the free edge past the lift
    n = 8
    for i in range(n):
        p.put("st_rail_2", (x0, GY, z0 + (z1 - z0) * (i + 0.5) / n), 90, scale=((z1 - z0) / n / 2, 1, 1))
    p.put("st_rail_2", ((x0 + x1) / 2, GY, z1), scale=((x1 - x0) / 2, 1, 1))
    for a, b in ((x0, 20.77), (21.93, 22.47)):  # up to the stair's own posts
        p.put("st_rail_2", ((a + b) / 2, GY, z0), scale=((b - a) / 2, 1, 1))
    p.put("st_stair_4", (21.35, 0, z0 - 4.8), 180)
    p.own_mesh("gallery", m)
    p.put("pr_terminal_lift", (22.2, GY, -1.75), -90)  # clear of the wall column


def lift_lining(m, top):
    """What a rider sees go by: pressed plates over a painted foot, guide rails on the back wall, and the name of each floor."""
    back, cz = LX1, (LZ0 + LZ1) / 2
    n = 4
    for i in range(n):  # back wall, in plates 2.2 m high with a dark joint between
        a, b = LZ0 + (LZ1 - LZ0) * i / n + 0.02, LZ0 + (LZ1 - LZ0) * (i + 1) / n - 0.02
        for y0, y1 in ((1.06, 3.96), (5.06, top - 0.04)):
            m.slab("hangar_panel", back - 0.022, back, y0, y1, a, b, bevel=0.006, color=0.95)
            for y in (y0 + 0.12, y1 - 0.12):
                for z in (a + 0.1, b - 0.1):
                    m.cyl("steel_satin", 0.016, 0.006, (back - 0.025, y, z), rz(90), seg=8)
    for s, z in ((1, LZ0), (-1, LZ1)):  # side walls, clear of the yellow posts
        for a, b in ((LX0 + 0.05, 24.26), (24.54, 27.26), (27.54, back - 0.03)):
            for y0, y1 in ((1.06, 3.96), (5.06, top - 0.04)):
                m.slab("hangar_panel", a, b, y0, y1, *sorted((z, z + s * 0.022)), bevel=0.006, color=0.95)
            for y in (0.0, GY):
                m.slab("blue_grey", a, b, y + 0.002, y + 0.98, *sorted((z, z + s * 0.012)), bevel=0, color=0.95)
                m.slab("yellow", a, b, y + 0.98, y + 1.03, *sorted((z, z + s * 0.016)), bevel=0, color=0.9)
    for y, word, sub in ((0.0, "HANGAR FLOOR", "1"), (GY, "GALLERY", "2")):
        m.slab("blue_grey", back - 0.012, back, y + 0.002, y + 0.98, LZ0, LZ1, bevel=0, color=0.95)
        m.slab("yellow", back - 0.016, back, y + 0.98, y + 1.03, LZ0, LZ1, bevel=0, color=0.9)
        m.text("steel_dark", sub, 0.85, (back - 0.0225, y + 1.5, LZ0 + 1.3), ry(-90), 0.002)
        m.text("steel_dark", word, 0.16, (back - 0.0225, y + 1.5, LZ1 - 0.98), ry(-90), 0.002)
    for z in (cz - 0.95, cz + 0.95):  # rails that the platform climbs, clipped to the wall
        m.slab("steel", back - 0.05, back, 0, top, z - 0.05, z + 0.05, bevel=0.004)
        m.slab("steel_dark", back - 0.056, back - 0.05, 0, top, z - 0.012, z + 0.012, bevel=0)
        for k in range(6):
            m.slab("steel_dark", back - 0.04, back, 0.5 + 1.55 * k, 0.62 + 1.55 * k, z - 0.12, z + 0.12, bevel=0.004)
    z = LZ1 - 0.045  # cables to the lamps, in a tray on the side wall
    m.slab("steel_dark", 28.05, 28.35, 0.0, top, LZ1 - 0.03, LZ1, bevel=0)
    for k, mat in enumerate(("rubber", "red", "rubber")):
        m.rod(mat, (28.12 + 0.08 * k, 0.0, z), (28.12 + 0.08 * k, top, z), 0.018, seg=8)
    m.slab("black", 25.2, 26.6, 1.45, 2.15, LZ0 + 0.022, LZ0 + 0.04, bevel=0.004)  # the rules, on the wall across from the controls
    for k, (t, mat, size) in enumerate((("FREIGHT LIFT", "sign_amber", 0.13), ("2 000 KG", "sign_ink", 0.11), ("STAND INSIDE THE RAILS", "sign_ink", 0.065), ("HANDS OFF THE WALLS", "sign_ink", 0.065))):
        m.text(mat, t, size, (25.9, 1.95 - 0.16 * k + 0.02 * (k == 3), LZ0 + 0.0405), depth=0.0)


def lift(p):
    m = Mesh()
    cx, cz = (LX0 + LX1) / 2, (LZ0 + LZ1) / 2
    top = 8.8
    for a, b, c, d in ((LX1, LX1 + 0.3, LZ0, LZ1), (LX0, LX1 + 0.3, LZ0 - 0.3, LZ0), (LX0, LX1 + 0.3, LZ1, LZ1 + 0.3)):
        m.slab("wall_panel", a, b, -1.0, top, c, d, bevel=0)
        p.collide((b - a, top + 1, d - c), ((a + b) / 2, (top - 1) / 2, (c + d) / 2))
    m.slab("steel_dark", LX0, LX1, top, top + 0.2, LZ0, LZ1, bevel=0)
    p.collide((LX1 - LX0 + 0.6, 0.4, LZ1 - LZ0 + 0.6), (cx, top + 0.2, cz))
    for z in (LZ0 + 0.14, LZ1 - 0.14):
        for x in (24.4, 27.4):
            m.slab("yellow", x - 0.12, x + 0.12, 0, top, z - 0.1, z + 0.1, bevel=0.01)
    lift_lining(m, top)
    # floor of the shaft, seen when the platform is up: striped, with the buffers it comes down on
    m.slab("concrete", X - 0.02, LX1, -0.3, -0.002, LZ0, LZ1, bevel=0, color=0.8)
    for i in range(14):
        a = LZ0 + 0.1 + (LZ1 - LZ0 - 0.2) * i / 14
        m.slab("yellow" if i % 2 else "black", LX0 + 0.3, LX0 + 0.55, -0.002, 0.001, a, a + (LZ1 - LZ0 - 0.2) / 14, bevel=0)
    m.text("paint_white", "KEEP OUT  PLATFORM ABOVE", 0.26, (LX0 + 0.95, 0.001, cz), ry(-90) @ rx(-90), 0.001)
    # threshold plate across the opening, and the same upstairs
    for y in (0.0, GY):
        m.slab("steel", X - 0.06, LX0 + 0.02, y - 0.05, y + 0.006, 0.6, 5.9, bevel=0.003)
    # on the hangar wall: a lit sign, what each side is for, and folded gates
    m.box("steel_dark", (0.1, 0.62, 3.3), (X - 0.07, 3.98 - 0.19, cz), bevel=0.01) if False else None
    m.box("steel_dark", (0.12, 0.5, 3.4), (X - 0.1, 3.36, cz), bevel=0.012)
    m.box("screen_page", (0.004, 0.42, 3.28), (X - 0.162, 3.36, cz), bevel=0)
    m.text("screen_ink", "FREIGHT LIFT", 0.2, (X - 0.165, 3.37, cz), ry(-90), 0.001, track=0.06)
    m.text("screen_mark", "DELIVERIES IN AND OUT", 0.085, (X - 0.165, 3.2, cz), ry(-90), 0.001, track=0.06)
    for s in (-1, 1):  # lattice gates, pushed right back
        z0 = cz + s * 2.66
        for k in range(7):
            z = z0 + s * (0.16 + 0.075 * k)
            m.slab("yellow", X - 0.13, X - 0.1, 0.05, 2.25, z - 0.011, z + 0.011, bevel=0)
            if k < 6:
                for q in range(5):
                    y = 0.2 + 0.42 * q
                    m.beam("steel_satin", (X - 0.09, y, z), (X - 0.09, y + 0.38, z + s * 0.075), 0.008, 0.016)
                    m.beam("steel_satin", (X - 0.14, y + 0.38, z), (X - 0.14, y, z + s * 0.075), 0.008, 0.016)
        a, b = sorted((z0 + s * 0.13, z0 + s * 0.66))
        m.slab("steel_dark", X - 0.16, X, 2.25, 2.3, a, b, bevel=0.003)
        m.slab("steel_dark", X - 0.16, X, 0.0, 0.05, a, b, bevel=0.003)
        p.collide((0.18, 2.3, b - a), (X - 0.08, 1.15, (a + b) / 2))
    for y in (3.0, 7.6):
        m.box("lamp_warm", (0.03, 0.25, 1.4), (LX1 - 0.055, y, cz), bevel=0.008)
        m.box("steel_dark", (0.04, 0.4, 1.6), (LX1 - 0.02, y, cz), bevel=0)
    p.own_mesh("lift_shaft", m, indoors=True)
    q = Mesh()
    w, d = LX1 - LX0 - 0.16, LZ1 - LZ0 - 0.55  # inside the shaft: the wall between the floors is in the way of anything wider, and so are the lamps at the back
    cx = LX0 + 0.03 + w / 2
    q.box("steel_dark", (w, 0.16, d), (0, -0.085, 0), bevel=0)
    q.box("wall_panel_dark", (w - 0.02, 0.01, d - 0.46), (0, 0.0, 0), bevel=0)  # right up to the sill, or its edge reads as a gap
    for i in range(15):  # chequer plate: raised bars, turned about
        for j in range(12):
            x, z = -w / 2 + 0.45 + (w - 0.9) * i / 14, -d / 2 + 0.45 + (d - 0.9) * j / 11
            q.box("steel", (0.13, 0.004, 0.022), (x, 0.006, z), ry(45 if (i + j) % 2 else -45), bevel=0, color=0.7)
    q.slab("paint_white", -1.72, -1.66, 0.008, 0.0095, -1.75, 1.75, bevel=0)
    q.slab("paint_white", 1.66, 1.72, 0.008, 0.0095, -1.75, 1.75, bevel=0)
    for s in (-1, 1):
        q.slab("paint_white", -1.72, 1.72, 0.008, 0.0095, *sorted((s * 1.69, s * 1.75)), bevel=0)
    q.text("paint_white", "DROP OFF", 0.42, (0.05, 0.009, 0), ry(-90) @ rx(-90), 0.001)
    q.text("paint_white", "LEAVE CRATES INSIDE THE LINE", 0.13, (0.55, 0.009, 0), ry(-90) @ rx(-90), 0.001)
    for s in (-1, 1):
        q.slab("yellow", -w / 2, w / 2, -0.004, 0.008, *sorted((s * (d / 2 - 0.22), s * d / 2)), bevel=0)
        q.box("yellow", (0.1, 1.1, 0.06), (w / 2 - 0.16, 0.55, s * (d / 2 - 0.06)))
        for y in (0.55, 1.08):
            q.rod("yellow", (-w / 2 + 0.05, y, s * (d / 2 - 0.06)), (w / 2 - 0.16, y, s * (d / 2 - 0.06)), 0.024)
        q.rod("yellow", (-w / 2 + 0.05, 0, s * (d / 2 - 0.06)), (-w / 2 + 0.05, 1.08, s * (d / 2 - 0.06)), 0.024)
        q.box("yellow", (w - 0.3, 0.16, 0.02), (0, 0.09, s * (d / 2 - 0.06)), bevel=0.003)  # a board that keeps crates' feet in
        q.collide((w - 0.1, 1.1, 0.06), (0, 0.55, s * (d / 2 - 0.05)))
    for y in (0.55, 1.08):  # and across the back
        q.rod("yellow", (w / 2 - 0.16, y, -d / 2 + 0.06), (w / 2 - 0.16, y, d / 2 - 0.06), 0.024)
    q.box("yellow", (0.02, 0.16, d - 0.24), (w / 2 - 0.16, 0.09, 0), bevel=0.003)
    for z in (-0.85, 0.85):
        q.box("yellow", (0.06, 1.1, 0.06), (w / 2 - 0.16, 0.55, z))
    q.collide((0.06, 1.1, d - 0.1), (w / 2 - 0.16, 0.55, 0))
    q.collide((w, 0.16, d), (0, -0.08, 0))
    # control post on the platform: a box with two buttons, a stop and a small screen, turned to the rider
    cp = np.array([-w / 2 + 0.24, 0, d / 2 - 0.3])
    q.box("yellow", (0.1, 0.95, 0.1), cp + (0, 0.475, 0), bevel=0.006)
    q.box("steel_dark", (0.2, 0.02, 0.2), cp + (0, 0.012, 0), bevel=0.003)
    q.box("yellow", (0.2, 0.34, 0.14), cp + (0, 1.1, 0), bevel=0.012)
    q.box("steel_dark", (0.17, 0.3, 0.004), cp + (0, 1.1, -0.071), bevel=0)
    page(q, "lift_small", (0.13, 0.08), cp + (0, 1.2, -0.0745), ry(180))
    for y, mat in ((1.115, "lamp_green"), (1.06, "lamp_amber")):
        q.cyl("steel_clean", 0.022, 0.006, cp + (0.03, y, -0.073), rx(-90), seg=20)
        q.cyl(mat, 0.016, 0.009, cp + (0.03, y, -0.073), rx(-90), seg=20, color=0.3)
        q.text("paint_white", "UP" if y > 1.1 else "DOWN", 0.02, cp + (-0.005, y - 0.008, -0.0745), ry(180), 0.0005, align="l")
    q.cyl("red", 0.026, 0.024, cp + (0, 0.995, -0.073), rx(-90), seg=20, bevel=0.004)
    p.moving("lift_freight", "lift", q, (cx, 0.012, cz), (0, GY - 0.005, 0), 8.0, radius=3.0, use_at=(X - 0.3, 0, cz))
    p.light((cx + 1.5, 3.1, cz), "#FFD3A0", 2.5, 9)
    p.light((cx + 1.5, 7.4, cz), "#FFD3A0", 1.5, 7)


def flat(p):
    m = Mesh()
    cx, cz = (FX0 + FX1) / 2, (FZ0 + FZ1) / 2
    w, d = FX1 - FX0, FZ1 - FZ0
    n = 6
    m.slab("steel_dark", X - 0.02, FX1 + 0.35, -0.08, -0.008, FZ0 - 0.35, FZ1 + 0.35, bevel=0)  # one sheet under the plates: nothing shows through the joints
    m.slab("steel", X - 0.06, FX0 + 0.08, -0.04, 0.021, 13.8, 15.45, bevel=0.004)  # door sill
    for a, b, c, e in ((FX0 - 0.1, FX1 + 0.05, FZ0 - 0.1, FZ0 - 0.035), (FX0 - 0.1, FX1 + 0.05, FZ1 + 0.035, FZ1 + 0.1),
                       (FX0 - 0.07, FX0 - 0.01, FZ0, 13.85), (FX0 - 0.07, FX0 - 0.01, 15.4, 20.35), (FX0 - 0.07, FX0 - 0.01, 25.15, FZ1)):
        m.slab("steel_dark", a, b, -0.02, FH + 0.05, c, e, bevel=0)  # sheet behind the wall panels
    for a, b, c, e in ((13.85, 15.4, 2.35, FH), (20.35, 25.15, -0.02, 0.98), (20.35, 25.15, 2.47, FH)):
        m.slab("steel_dark", FX0 - 0.07, FX0 - 0.01, c, e + 0.05 * (e > 2), a, b, bevel=0)
    # skirting all the way round, and a trim where wall meets ceiling
    for a, b, c, e in ((FX0, FX1, FZ0 - 0.03, FZ0 + 0.045), (FX0, FX1, FZ1 - 0.045, FZ1 + 0.03), (FX1 - 0.045, FX1 + 0.05, FZ0, FZ1),
                       (FX0 - 0.02, FX0 + 0.075, FZ0, 13.85), (FX0 - 0.02, FX0 + 0.075, 15.4, FZ1)):
        m.slab("steel_dark", a, b, -0.01, 0.128, c, e, bevel=0.004)
    for a, b, c, e in ((FX0, FX1, FZ0 - 0.03, FZ0 + 0.05), (FX0, FX1, FZ1 - 0.05, FZ1 + 0.03), (FX1 - 0.05, FX1 + 0.05, FZ0, FZ1), (FX0 - 0.02, FX0 + 0.08, FZ0, FZ1)):
        m.slab("steel_dark", a, b, FH - 0.05, FH + 0.02, c, e, bevel=0)
    for i in range(3):  # floor plates
        for j in range(n):
            sx, sz = w / 3, d / n
            m.box("wall_panel_dark", (sx - 0.012, 0.03, sz - 0.012), (FX0 + sx * (i + 0.5), 0.005, FZ0 + sz * (j + 0.5)), bevel=0.004)
    # walls: rounded white panels in three rows
    def lining(a, b, y0=0.0, y1=FH, gapped=None):
        """Panels between two XZ points, facing left of a->b."""
        a, b = np.asarray(a, float), np.asarray(b, float)
        L = np.linalg.norm(b - a)
        t = (b - a) / L
        yaw = math.degrees(math.atan2(-t[1], t[0]))
        k = max(1, round(L / 1.55))
        for i in range(k):
            for r, (u, v) in enumerate(((0.12, 1.0), (1.0, 2.0), (2.0, FH))):
                u, v = max(u, y0), min(v, y1)
                if v - u < 0.1:
                    continue
                c = a + t * L * (i + 0.5) / k
                m.box("satin", (L / k - 0.012, v - u - 0.012, 0.06), (c[0], (u + v) / 2, c[1]), ry(yaw), bevel=0.006)
        # A soft strip just behind the joints. A deep black gap this thin breaks up into dashes a few steps away.
        c, u, v = (a + b) / 2, max(0.13, y0 + 0.01), min(FH, y1) - 0.01
        m.box("satin", (L - 0.014, v - u, 0.05), (c[0], (u + v) / 2, c[1]), ry(yaw), bevel=0, color=0.3)
    # facing into the room
    for args in (((FX0, FZ0), (FX1, FZ0)), ((FX0, FZ1), (FX1, FZ1))):
        lining(*args)
    lining((FX1, FZ0), (FX1, 16.8))
    lining((FX1, 22.0), (FX1, FZ1))
    lining((FX1, 16.8), (FX1, 22.0), 0, 0.85)
    lining((FX1, 16.8), (FX1, 22.0), 2.35, FH)
    xi = FX0 + 0.03
    lining((xi, FZ0), (xi, 13.85))
    lining((xi, 15.4), (xi, 20.35))
    lining((xi, 25.15), (xi, FZ1))
    lining((xi, 13.85), (xi, 15.4), 2.35, FH)
    lining((xi, 20.35), (xi, 25.15), 0, 0.98)
    lining((xi, 20.35), (xi, 25.15), 2.47, FH)
    for a, b, c, e in ((FX1, FX1 + 0.3, FZ0 - 0.3, FZ1 + 0.3), (FX0, FX1, FZ0 - 0.3, FZ0), (FX0, FX1, FZ1, FZ1 + 0.3)):
        p.collide((b - a, 3.4, e - c), ((a + b) / 2, 1.5, (c + e) / 2))
    # space window
    for y in (0.85, 2.35):
        m.slab("steel_dark", FX1 - 0.12, FX1 + 0.35, y - 0.06, y + 0.06, 16.8, 22.0, bevel=0.02)
    for z in (16.8, 18.53, 20.27, 22.0):
        m.slab("steel_dark", FX1 - 0.1, FX1 + 0.35, 0.85, 2.35, z - 0.06, z + 0.06, bevel=0.02)
    m.slab("glass", FX1 + 0.12, FX1 + 0.15, 0.85, 2.35, 16.8, 22.0, bevel=0)
    m.slab("steel_dark", FX1 + 0.04, FX1 + 0.4, -0.4, 0.8, FZ0, FZ1, bevel=0)
    m.slab("steel_dark", FX1 + 0.04, FX1 + 0.4, 2.4, 3.2, FZ0, FZ1, bevel=0)
    m.slab("steel_dark", FX1 + 0.04, FX1 + 0.4, 0.8, 2.4, FZ0, 16.8, bevel=0)
    m.slab("steel_dark", FX1 + 0.04, FX1 + 0.4, 0.8, 2.4, 22.0, FZ1, bevel=0)
    # ceiling with beams, twin strips and a pipe
    p.collide((FX1 - FX0 + 1.0, 0.4, FZ1 - FZ0 + 1.0), ((FX0 + FX1) / 2, FH + 0.2, (FZ0 + FZ1) / 2))
    m.slab("wall_panel", FX0 - 0.4, FX1, FH, FH + 0.1, FZ0, FZ1, bevel=0)
    for i in range(7):
        z = FZ0 + 0.2 + (d - 0.4) * i / 6
        m.box("wall_panel", (w, 0.16, 0.22), (cx, FH - 0.06, z), bevel=0.03)
    for x in (cx - 1.5, cx + 1.5):
        for i in range(6):
            z = FZ0 + 0.2 + (d - 0.4) * (i + 0.5) / 6
            m.box("lamp_cool", (0.16, 0.03, 1.5), (x, FH - 0.02, z), bevel=0, color=0.55)
            m.box("steel_dark", (0.24, 0.03, 1.6), (x, FH - 0.008, z), bevel=0)
    m.rod("steel", (FX0 + 0.25, 2.72, FZ0), (FX0 + 0.25, 2.72, FZ1), 0.08, seg=12)
    m.rod("red", (FX0 + 0.45, 2.78, FZ0), (FX0 + 0.45, 2.78, FZ1), 0.03, seg=8)
    for z, t in ((FZ0 + 0.028, 90), (FZ1 - 0.028, -90)):  # collars on the panels at both ends
        m.cyl("steel_dark", 0.13, 0.03, (FX0 + 0.25, 2.72, z), rx(t), seg=20, bevel=0.006)
        m.cyl("steel_dark", 0.055, 0.025, (FX0 + 0.45, 2.78, z), rx(t), seg=14, bevel=0.004)
    # half partition before the sleeping end
    pz = 23.0
    m.slab("satin", 26.7, FX1, 0, 2.45, pz - 0.06, pz + 0.06, bevel=0.008)
    p.collide((FX1 - 26.7, 2.45, 0.12), ((FX1 + 26.7) / 2, 1.22, pz))
    m.box("steel_dark", (0.1, 2.5, 0.2), (26.7, 1.25, pz), bevel=0.01)
    # pictures and a clock on the end wall; hooks with what you wear every day behind the partition
    for x, y, name, sheet, fw, fh in ((27.6, 1.55, "tern", "poster_dray", 0.58, 0.76), (26.75, 1.6, "corrin", "c_table", 0.5, 0.67)):
        m.box("steel_dark", (fw, fh, 0.022), (x, y, FZ1 - 0.041), bevel=0.004)
        m.printed(name, sheet, at=(x, y, FZ1 - 0.0525), rot=ry(180), hold="flat", shadow=False)
    m.lathe("steel_dark", [(0.16, 0), (0.16, 0.03), (0.145, 0.035), (0.142, 0.022), (0, 0.022)], (27.15, 2.3, FZ1 - 0.03), rx(-90), seg=36)
    m.cyl("enamel", 0.14, 0.001, (27.15, 2.3, FZ1 - 0.0525), rx(-90), seg=36)
    for k in range(12):
        q = rz(30 * k)
        m.box("black", (0.006, 0.026 if k % 3 == 0 else 0.014, 0.001), np.array([27.15, 2.3, FZ1 - 0.054]) + q @ np.array([0, 0.118, 0]), q, bevel=0)
    for a, l, t in ((-55, 0.07, 0.01), (75, 0.105, 0.006)):
        m.box("black", (t, l, 0.001), np.array([27.15, 2.3, FZ1 - 0.0555]) + rz(a) @ np.array([0, l / 2 - 0.01, 0]), rz(a), bevel=0)
    m.box("timber_pale", (1.1, 0.09, 0.02), (27.55, 1.8, pz + 0.07), bevel=0.004)
    for k in range(5):
        x = 27.12 + 0.215 * k
        m.tube("steel_clean", smooth_path([(x, 1.81, pz + 0.075), (x, 1.795, pz + 0.12), (x, 1.82, pz + 0.13)], 4), 0.006, 7)
    m.merge(garment("m", "#8A5A2C", "jacket"), (27.12, 1.82, pz + 0.125), ry(0), (0.8, 1, 0.9))
    m.merge(garment("f", "#3E4F60", "jacket"), (27.765, 1.82, pz + 0.125), ry(0), (0.8, 1, 0.9))
    # rug, window seat
    # a striped rug, woven across, with a fringe at both ends
    m.slab("cloth", 25.4, 28.8, 0.021, 0.030, 18.6, 21.8, bevel=0, color="#6E3B2C")
    x = 25.5
    for w_, c in ((0.16, "#8A6A4C"), (0.05, "#C9B48A"), (0.1, "#3F5A66"), (0.05, "#C9B48A"), (0.3, "#8A6A4C"), (0.08, "#B5602F"), (0.04, "#C9B48A"), (0.36, "#7C5C42"),
                  (0.04, "#C9B48A"), (0.1, "#3F5A66"), (0.1, "#B5602F"), (0.1, "#3F5A66"), (0.04, "#C9B48A"), (0.36, "#7C5C42"), (0.04, "#C9B48A"), (0.08, "#B5602F"),
                  (0.3, "#8A6A4C"), (0.05, "#C9B48A"), (0.1, "#3F5A66"), (0.05, "#C9B48A"), (0.16, "#8A6A4C")):
        w_ *= 3.2 / 2.66
        m.slab("cloth", x, x + w_, 0.028, 0.034, 18.68, 21.72, bevel=0, color=c)
        x += w_
    g = np.random.default_rng(4)
    for x in (25.4, 28.8):
        for k in range(80):
            z, s_ = 18.62 + 3.16 * k / 79, np.sign(x - 27)
            m.rod("cloth", (x, 0.026, z), (x + s_ * 0.07, 0.023, z + float(g.uniform(-0.016, 0.016))), 0.0035, seg=5, color="#C9B48A")
    m.slab("satin", 29.9, FX1 - 0.03, 0.08, 0.5, 22.02, 22.7, bevel=0.006)  # side table with the big plant: a cupboard with one door
    m.slab("black", 29.94, FX1 - 0.03, 0.02, 0.08, 22.06, 22.66, bevel=0)
    m.box("black", (0.004, 0.4, 0.664), (29.899, 0.29, 22.36), bevel=0)
    m.box("satin", (0.016, 0.39, 0.65), (29.89, 0.29, 22.36), bevel=0.004)
    m.rod("steel_clean", (29.858, 0.3, 22.1), (29.858, 0.42, 22.1), 0.006, seg=10, caps=True)
    for y in (0.315, 0.405):
        m.rod("steel_clean", (29.858, y, 22.1), (29.885, y, 22.1), 0.005)
    m.slab("timber_pale", 29.88, FX1 - 0.03, 0.5, 0.53, 22.0, 22.72, bevel=0.005)
    p.collide((0.7, 0.53, 0.7), (30.22, 0.265, 22.36))
    pp.plant(m, (30.2, 0.53, 22.36), 0, 1.9, 5, 26)
    # jobs screen on the inner wall, boots and coat by the door
    m.box("steel_dark", (0.05, 0.8, 1.3), (FX0 + 0.085, 1.5, 17.2), bevel=0.008)
    page(m, "jobs", (1.22, 0.72), (FX0 + 0.112, 1.5, 17.2), ry(90))
    m.box("timber", (0.4, 0.035, 1.6), (FX0 + 0.26, 0.8875, 17.2), bevel=0.005).box("satin", (0.36, 0.87, 1.52), (FX0 + 0.24, 0.435, 17.2), bevel=0.004)
    for s in (-1, 1):
        m.box("black", (0.003, 0.72, 0.745), (FX0 + 0.4205, 0.47, 17.2 + s * 0.378), bevel=0)
        m.box("satin", (0.014, 0.71, 0.735), (FX0 + 0.427, 0.47, 17.2 + s * 0.378), bevel=0.003)
        m.rod("steel_clean", (FX0 + 0.455, 0.62, 17.2 + s * 0.06), (FX0 + 0.455, 0.78, 17.2 + s * 0.06), 0.006, seg=10, caps=True)
        for y in (0.64, 0.76):
            m.rod("steel_clean", (FX0 + 0.43, y, 17.2 + s * 0.06), (FX0 + 0.455, y, 17.2 + s * 0.06), 0.005)
    pp.mug(m, (FX0 + 0.3, 0.905, 17.75), 30, "#4F7566")
    pp.clipboard(m, (FX0 + 0.26, 0.905, 16.72), 96, "deliveries")
    m.lathe("enamel", [(0, 0), (0.045, 0), (0.07, 0.02), (0.072, 0.024), (0.045, 0.008), (0, 0.008)], (FX0 + 0.24, 0.905, 17.35), seg=26, color="#2F5A5C", crease=60)
    m.rod("steel_clean", (FX0 + 0.21, 0.915, 17.33), (FX0 + 0.27, 0.925, 17.38), 0.003, caps=True)  # keys in a dish
    p.collide((0.42, 0.92, 1.6), (FX0 + 0.26, 0.46, 17.2))
    # the screen's cable, sockets by the skirting, a switch and a vent
    m.tube("rubber", smooth_path([(FX0 + 0.075, 1.12, 17.5), (FX0 + 0.078, 1.0, 17.52), (FX0 + 0.078, 0.9, 17.5)], 4), 0.006, 7)
    def plate(at, rot, holes=2):
        at, rot = np.asarray(at, float), np.asarray(rot, float)
        m.box("plastic", (0.075 * holes + 0.02, 0.09, 0.01), at + rot @ np.array([0, 0, 0.005]), rot, bevel=0.003, color="#D8D2C4")
        for k in range(holes):
            c = rot @ np.array([(k - (holes - 1) / 2) * 0.075, 0, 0.0])
            m.cyl("black", 0.02, 0.001, at + c + rot @ np.array([0, 0, 0.0102]), rot @ rx(90), seg=18)
    for z in (18.55, 26.05):
        plate((FX0 + 0.06, 0.32, z), ry(90))
    plate((25.75, 0.32, FZ1 - 0.03), ry(180))
    m.box("steel_dark", (0.012, 0.2, 0.42), (FX0 + 0.066, 2.55, 18.6), bevel=0.003)
    for k in range(6):
        m.box("steel_satin", (0.012, 0.016, 0.38), (FX0 + 0.074, 2.475 + 0.03 * k, 18.6), rz(-35), bevel=0)
    p.put("fl_heater", (FX0 + 0.06, 0.02, 22.75), 90)
    p.put("fl_fridge", (25.4, 0.02, FZ0 + 0.05))
    # boots on a tray by the door, a coat on a hook above them
    m.box("rubber", (0.42, 0.012, 0.42), (FX0 + 0.3, 0.026, 15.95), bevel=0.004)
    m.merge(boots(), (FX0 + 0.31, 0.031, 15.95), ry(-86))
    m.box("timber_pale", (0.02, 0.09, 0.5), (FX0 + 0.07, 1.78, 15.95), bevel=0.004)
    for z in (15.78, 15.95, 16.12):
        m.tube("steel_clean", smooth_path([(FX0 + 0.075, 1.79, z), (FX0 + 0.12, 1.775, z), (FX0 + 0.13, 1.8, z)], 4), 0.006, 7)
    m.merge(garment("m", "#5F6B4A", "jacket"), (FX0 + 0.125, 1.8, 15.95), ry(-90), (0.8, 1, 0.9))
    m.box("steel_dark", (0.02, 0.18, 0.12), (FX0 + 0.075, 1.35, 15.62), bevel=0.01)
    m.box("lamp_green", (0.01, 0.012, 0.05), (FX0 + 0.09, 1.39, 15.62), bevel=0, color=0.3)
    p.own_mesh("flat_room", m, solid=False)
    p.put("fl_kitchen", (28.0, 0, FZ0 + 0.04))
    p.put("fl_seat", (FX1 - 0.03, 0, 19.5), -90)
    p.put("fl_table", (27.2, 0.02, 16.4), 0)
    for x, z in ((26.8, 15.65), (27.6, 15.65), (26.8, 17.15), (27.6, 17.15)):
        p.put("fl_stool", (x, 0.02, z))
    p.put("fl_trophies", (28.7, 0, pz - 0.06), 180)
    p.put("fl_bed", (29.45, 0, FZ1 - 0.04), 180)
    p.light((29.7, 2.35, 24.55), "#FFF6E8", 1.6, 3.2, spot=50, aim=(0.55, -0.6, 0), far=30)
    p.light((25.1, 2.2, 26.3), "#FFE9CC", 0.7, 2.4, spot=55, aim=(0, -0.7, 0.6), far=30)
    p.put("fl_gunwall", (FX1 - 0.04, 0, 24.55), -90)
    p.put("fl_wardrobe", (24.6, 0, FZ1 - 0.04), 180)
    leaf = Mesh().merge(STATION.pieces["st_door_leaf"], (0, 0, 0.17))
    p.moving("door_flat", "door", leaf, (22.86 - 0.02, 0.02, 14.625), (0, 0, 1.45), 0.8, yaw=-90, radius=2.0, use_at=(22.7, 0, 14.625))
    p.point("bed_1", "bed", (29.2, 0, 25.6), 1.5, label="Sleep")
    p.point("term_wardrobe", "terminal", (24.6, 0, 26.1), 1.4, label="Wardrobe")
    p.point("term_guns", "terminal", (29.6, 0, 24.5), 1.3, label="Gun wall")
    p.point("term_trophies", "terminal", (28.7, 0, 22.2), 1.3, label="Trophy shelf")
    p.point("term_jobs", "terminal", (23.9, 0, 17.2), 1.4, label="Jobs")
    for i, (x, z, yaw) in enumerate(((27.6, 25.4, 90), (25.3, 25.0, 0), (26.4, 21.0, 0), (28.6, 19.3, 90)), 1):
        p.spawn(f"flat_{i}", (x, 0.04, z), yaw)
    for z in (15.6, 20.3, 25.2):
        p.light((cx, 2.4, z), "#FFF1DE", 1.7, 6.5, shadow=False, far=40)
    p.light((28.9, 1.5, 26.4), "#FFC98A", 0.5, 2.5, far=30)
    p.probe((cx, 1.5, cz), (w + 0.6, 3.2, d + 0.6), "#B5AFA6", 0.55)


def worn_floor(p):
    """What years of work leave on a floor: wheel marks along the way in, oil under where ships stand, chipped paint."""
    m, g = Mesh(), np.random.default_rng(41)

    def blot(mat, x, z, r, y, n=18, rough=0.16):
        a = np.arange(n) * 2 * math.pi / n
        ph = g.random(3) * 6.28
        q = r * (1 + rough * np.sin(2 * a + ph[0]) + rough * 0.7 * np.sin(3 * a + ph[1]) + rough * 0.4 * np.sin(5 * a + ph[2]))
        P = np.column_stack([x + q * np.cos(a) * 1.25, 0 * a + y, z + q * np.sin(a)])
        m.add(mat, np.vstack([P, [[x, y, z]]]), np.tile([0, 1.0, 0], (n + 1, 1)), np.vstack([P, [[x, y, z]]])[:, [0, 2]], [(k, (k + 1) % n, n) for k in range(n)])

    for x, z, r in ((-2.4, 9.5, 0.7), (2.1, 10.4, 0.5), (0.4, -11.2, 0.55), (1.6, 13.8, 0.9), (-1.7, 15.2, 0.6), (-16.4, 12.6, 0.8), (-15.9, 19.9, 0.35), (16.3, 9.9, 0.4), (-19.6, -12.9, 0.5),
                    (6.8, 1.9, 0.35), (-8.1, -4.4, 0.4), (10.9, 29.4, 0.45), (15.7, -13.0, 0.5)):
        for k in range(4):  # four thin coats, each smaller, so the edge is soft
            blot("stain", x, z, r * (1 - 0.2 * k), 0.0012 + 0.0003 * k)
        for _ in range(5):
            a, d = 6.28 * g.random(), r * (1.3 + 0.8 * g.random())
            blot("stain", x + d * math.cos(a), z + d * math.sin(a), 0.03 + 0.05 * g.random(), 0.0012, 9)

    def wheel(path, w=0.24):
        """A rubber mark that comes and goes along a path."""
        c = np.asarray(smooth_path(path, 14), float)
        t = np.gradient(c, axis=0)
        s = np.column_stack([-t[:, 2], 0 * t[:, 0], t[:, 0]]) / np.linalg.norm(t, axis=1)[:, None]
        for lane, wide in ((0, w), (-0.07, 0.05), (0.06, 0.07)):
            on = np.sin(np.arange(len(c)) * 0.21 + 6.28 * g.random()) + 0.9 * g.random(len(c)) > -0.15
            for k in range(len(c) - 1):
                if on[k]:
                    q = np.array([c[k] + s[k] * (lane - wide / 2), c[k] + s[k] * (lane + wide / 2), c[k + 1] + s[k + 1] * (lane + wide / 2), c[k + 1] + s[k + 1] * (lane - wide / 2)])
                    q[:, 1] = 0.0026 + 0.0003 * (lane != 0) + 0.0001 * (lane > 0)
                    m.add("stain", q, np.tile([0, 1.0, 0], (4, 1)), q[:, [0, 2]], [(0, 1, 2), (0, 2, 3)])

    for x in (-2.3, 2.3, -0.28, 0.28):
        wheel([(x, 0, -31), (x + 0.1, 0, -20), (x - 0.12, 0, -8), (x + 0.05, 0, 4), (x, 0, 12)], 0.3 if abs(x) > 1 else 0.2)
    for off in (0, 1.15):  # carts, from the lift and round to the benches
        wheel([(21.5, 0, 2.6 + off), (18.5 - off * 0.3, 0, 3.0 + off), (16.6 - off, 0, 6 + off * 0.4), (16.2 - off, 0, 16), (15.0 - off, 0, 25 - off), (11.5, 0, 29.6 - off)], 0.09)
        wheel([(21, 0, 4 - off), (17, 0, 3.4 - off), (12, 0, -14 - off), (0, 0, -17.6 - off), (-12, 0, -13 - off), (-17, 0, -6 + off * 0.2)], 0.09)
        wheel([(-20, 0, -17 + off), (-16.4 + off, 0, -12), (-16 + off, 0, 2), (-15.2 + off, 0, 9), (-15.6 + off, 0, 24)], 0.09)
    lines = [(s * 13.4, z) for s in (-1, 1) for z in np.arange(-30, 23, 1.5)] + [(s * 17.66, z) for s in (-1, 1) for z in np.arange(-29, 25, 2.2)] + [(x, 23.1) for x in np.arange(-13, 13, 1.7)]
    for x, z in lines:  # paint knocked off the lines
        if g.random() < 0.7:
            blot("paint_gone", x + 0.2 * (g.random() - 0.5), z + g.random(), 0.02 + 0.075 * g.random() ** 2, 0.0074, 7, 0.3)
    p.own_mesh("worn_floor", m, solid=False, shadow=False, indoors=True)


def dressing(p, g):
    m = Mesh()
    worn_floor(p)
    p.put("hg_engine", (-17.6, 0, 13.0), 25)
    p.put("pr_workbench_c", (-17.2, 0, 21.2), 28)
    p.put("hg_stand", (-14.75, 0, -9.5))
    p.put("hg_stand", (14.9, 0, -20.5), 180)
    p.put("hg_stand", (-6.4, 0, 23.5), 0)  # behind the tail, clear of the way out
    p.put("pr_scaffold", (5.4, 0, 23.4), 90)
    for n, x, z, a in (("teal", -14.6, -1.0, 12), ("red", -13.9, 3.2, -20), ("yellow", 15.4, 7.6, 80), ("red", 16.0, 9.2, 95), ("teal", 18.9, -20, 10)):
        p.put(f"pr_tool_cart_{n}", (x, 0, z), a)
    # things standing round a ship at work, all behind the yellow line it leaves between
    p.put("pr_scaffold", (15.6, 0, -11.6), 90)
    p.put("pr_scaffold", (-15.3, 0, -17.6), 0)
    for n, x, z, a in (("yellow", -14.7, -13.2, 100), ("red", 15.2, -4.4, 82), ("yellow", -15.0, 9.4, 14), ("teal", 14.8, 17.4, 95)):
        p.put(f"pr_tool_cart_{n}", (x, 0, z), a)
    for x, z in ((-4.2, -18.2), (4.0, -18.6), (0.4, -21.6), (-11.9, 9.6), (11.9, 9.2), (-5.6, 18.6), (5.4, 18.9)):  # cones at the nose, the wing tips and the tail
        p.put("pr_cone", (x, 0, z), 37 * x)
    for x, z in ((-13.9, 6.4), (15.0, 11.4), (13.8, -29.8), (-13.8, -29.8), (-14.2, -4.6), (13.9, 24)):
        p.put("pr_cone", (x, 0, z), 10 * x)
    for n, x, y, z, a in (("teal", -20.6, 0, 6.0, 3), ("teal", -20.6, 0, 7.4, -2), ("white", -20.5, 1.25, 6.7, 5), ("white", -19.0, 0, 6.9, 12),
                          ("green", 20.8, 0, -16.8, 0), ("orange", 20.8, 0, -18.3, 4), ("white", 20.8, 1.25, -17.5, -3),
                          ("green", -20.8, 0, -20, 2), ("orange", -20.8, 0, -21.6, 0), ("teal", -19.3, 0, -20.8, -6)):
        p.put(f"pr_crate_{n}", (x, y, z), a)
    for i, z in enumerate((-25, -23.7, 8.2, 9.5)):
        p.put("pr_locker", (X - 0.285, 0, z), -90)
    for z in (18.2, 19.4):
        p.put("pr_locker", (-X + 0.285, 0, z), 90)
    p.put("pr_bench", (X - 0.26, 0, 11.35), 90)
    for z, a in ((-12, 78), (-12.75, 104), (-13.6, 88)):
        p.put("pr_drum", (-X + 0.36, 0, z), a)
    p.put("hg_hose_reel", (17.2, 0, 13.6), 70)
    p.put("hg_worklight", (-10.5 - 3.2, 0, 7.6), 150)
    p.put("hg_worklight", (-13.8, 0, -14.6), 60)
    p.put("pr_terminal_ship", (-17.0, 0, -3.4), 90)  # by the line, clear of the work stand's stair
    p.point("term_ship", "terminal", (-16.1, 0, -3.4), 1.6, label="Ship")
    p.put("pr_workbench", (10, 0, Z - 0.44), 180)
    p.put("pr_workbench_b", (13, 0, Z - 0.44), 180)
    # hoses across the floor
    path = smooth_path([(-22.2, 0.03, 13.4), (-18, 0.03, 13.0), (-13, 0.03, 12.4), (-8.0, 0.03, 13.4), (-2, 0.03, 11.6), (5, 0.03, 12.6),
                        (11, 0.03, 11.2), (15.0, 0.03, 13.0), (16.6, 0.05, 13.4), (16.95, 0.3, 13.45)], 8)
    m.tube("plastic_orange", path, 0.035, 8)
    m.tube("rubber", smooth_path([(-22.2, 0.025, 4), (-17, 0.025, 2.2), (-12, 0.025, 1.5), (-6, 0.025, 2.6), (-3, 0.025, 0.5)], 8), 0.03, 7)
    m.tube("rubber", smooth_path([(-22.2, 0.025, 12.0), (-15, 0.025, 11.5), (-9, 0.025, 10.8), (-4, 0.025, 7)], 8), 0.025, 7)
    # shelving on the back wall: totes, cartons, tins, a coil of hose, each one something you could name
    zb = Z - 0.68
    goods = (("tote", "#2F5A5C", "FILTERS"), ("carton", "#A07A4E", "AIR SEALS"), ("tote", "#7A2F24", "FIRST AID"), ("tote", "#3F4A52", "HOSE ENDS"),
             ("carton", "#94703F", "LAMP GLASS"), ("tote", "#1F4A38", "TIE DOWNS"), ("tins",), ("coil",), ("carton", "#A98658", "TILES, BLACK"), ("box",))
    for k in range(3):
        x0 = -19 + 5.2 * k
        for x in (x0 - 2.2, x0, x0 + 2.2):
            for z in (zb - 0.56, zb + 0.56):
                m.box("blue_grey", (0.07, 4.2, 0.07), (x, 2.1, z), bevel=0.003)
                m.box("steel_dark", (0.14, 0.01, 0.14), (x, 0.005, z), bevel=0)
                for q in range(18):
                    m.box("black", (0.014, 0.05, 0.001), (x, 0.4 + 0.2 * q, z - 0.0355), bevel=0)
            for y in (0.45, 1.9, 3.3):
                m.beam("blue_grey", (x, y, zb - 0.55), (x, y + 0.75, zb + 0.55), 0.03, 0.02)
        for y in (0.3, 1.7, 3.1):
            for z in (zb - 0.57, zb + 0.57):
                m.box("orange", (4.4, 0.11, 0.045), (x0, y, z), bevel=0.003)
            m.box("timber_pale", (4.42, 0.03, 1.1), (x0, y + 0.07, zb), bevel=0)
            for bay in (-1, 1):
                x, end = x0 + bay * 1.1 - 1.0, x0 + bay * 1.1 + 1.02
                while True:
                    it = goods[g.integers(len(goods))]
                    w = {"tote": 0.6, "carton": 0.42 + 0.2 * g.random(), "tins": 0.5, "coil": 0.62, "box": 0.52}[it[0]]
                    if x + w > end:
                        break
                    c, yaw, h = (x + w / 2, y + 0.085, zb - 0.1 + 0.08 * g.random()), 180 + 5 * (g.random() - 0.5), 0.3 + 0.12 * g.random()
                    if it[0] == "tote":
                        pp.tote(m, c, yaw, (w - 0.02, h, 0.42), it[1], it[2])
                        if g.random() < 0.5:
                            pp.tote(m, (c[0], c[1] + h + 0.021, c[2]), yaw, (w - 0.02, h, 0.42), it[1], it[2])
                    elif it[0] == "carton":
                        pp.carton(m, c, yaw, (w, h, 0.4), it[1], it[2], int(x * 7))
                    elif it[0] == "tins":
                        for a in range(3):
                            for b in range(2):
                                pp.tin(m, (x + 0.09 + 0.155 * a, c[1], zb - 0.3 + 0.16 * b), 180 + 20 * (g.random() - 0.5), ("#B8923A", "#4C5A66", "#8E2F22")[a], ("GREASE", "PAINT", "PRIMER")[a], 0.07, 0.17)
                    elif it[0] == "coil":
                        for a in range(4):
                            t = np.linspace(0, 2 * math.pi, 25)
                            m.tube("rubber" if x0 < -15 else "plastic_orange", np.column_stack([c[0] + 0.25 * np.cos(t), 0 * t + c[1] + 0.022 + 0.043 * a, c[2] + 0.25 * np.sin(t)]), 0.022, 7, caps=False)
                    else:
                        pp.toolbox(m, c, yaw, "#7A2F24")
                    x += w + 0.07
        m.collide((4.6, 4.2, 1.25), (x0, 2.1, zb))
    p.own_mesh("dressing", m)
    p.spawn("crate_1", (-15.2, 0.0, -8.0), 90)  # beside the foot of the Tern's cargo ramp
    p.spawn("crate_lift", (18.4, 0.0, 3.2), 0)
    p.spawn("npc_1", (-13.6, 0, 1.6), 200)
    p.spawn("npc_2", (-17.4, 0, 3.4), 150)
    # ground crew
    p.resident((-14.8, 0, 14.4, 22, 75), (-13.0, 0, 8.6, 0, 0), (-12.9, 0, 1.6, 9, 95), body="m", dye="#D8A24A")
    p.resident((-13.6, 0, -6.4, 15, 80), (-12.6, 0, 0.2, 7, 60), body="f", dye="#C9CDD0")
    p.resident((13.8, 0, 6.6, 12, -100), (13.4, 0, -7.0, 10, 90), body="m2", dye="#5B5148")
    p.resident((9.6, 0, 30.2, 30, 180), (1.2, 0, 27.0, 9, 0), body="f2", wear="dray", dye="#8FA6B8")
    p.spawn("npc_4", (-9.2, 0, 21.0), 30)
    p.spawn("npc_3", (16.6, 0, -9.0), 90)
    p.spawn("ship_tern", (0, 0, 0), 0)


def standin(p):
    """Grey box the size of a Tern, for judging scale in pictures. Never shown in play."""
    m = Mesh()
    m.lathe("white", [(1.9, -19), (2.7, -17), (2.75, 8), (2.4, 14), (1.3, 18.5), (0, 20)], (0, 4.0, 0), rx(-90), seg=24)
    m.box("green", (3.6, 1.6, 5), (0, 6.4, -11), bevel=0.4)
    m.prism("steel_dark", [(-2, -10), (2, -10), (11, 12), (11, 17), (-11, 17), (-11, 12)], 0.5, (0, 2.0, 0))
    for s in (-1, 1):
        m.lathe("white", [(0, -5), (1.4, -4), (1.6, 0), (1.5, 6)], (s * 3.6, 3.8, 11), rx(90), seg=18)
        m.box("white", (0.3, 3, 4), (s * 3.2, 7.6, 16), rz(-12 * s), bevel=0.1)
        for z in (12, -11):
            m.rod("rubber", (s * 2 - 0.3, 0.6, z), (s * 2 + 0.3, 0.6, z), 0.6, caps=True)
            m.box("steel", (0.3, 1.8, 0.3), (s * 2, 1.4, z))
    p.own_mesh("standin_tern", m, group="standin_ship", solid=False)


def lights(p):
    for x in (-10, 10):
        p.light((x, 11.6, -37.2), "#E9EEF5", 3.5, 16, spot=42, aim=(0, -1, -0.45), far=300)  # on the apron, not on the foot of the glass
    for x in (-13, 0, 13):  # any of these may cast shadows; the game lets the nearest few
        for z in (-26, -13, 0, 13, 26):
            p.light((x, 15.2, z), "#EEF1F5", 16.5, 27, spot=74, shadow=True, far=160)
    for z in (-18, 0, 18):  # warm spill from the high windows
        p.light((21, 11.2, z), "#FFC98A", 2.2, 13, far=120)
    p.light((20.6, 2.4, 3.2), "#FFD3A0", 1.0, 6, far=80)
    p.probe((0, 8.5, 0), (2 * X, 20.0, 2 * Z + 3), "#B2B5B8", 0.75)


def build():
    p = Place("corrin_hangar", [STATION, HANGAR, concourse.KIT])
    g = np.random.default_rng(117)
    p.spawn("hangar", (-18, 0, 26), -30)
    shell(p, g)
    markings(p)
    main_door(p)
    gallery(p)
    lift(p)
    flat(p)
    dressing(p, g)
    corrin_print.hang(p)
    hull(p, g)
    numbers(p)
    standin(p)
    lights(p)
    p.volume("gravity_hangar", "gravity", (4, 8.5, -0.25), (54.5, 19, 67.5), (0, -9.81, 0))
    p.volume("interior_hangar", "interior", (4, 8.5, -0.25), (54.5, 19, 67.5))
    p.volume("bay_tern", "keep_clear", (0, 4.5, 0), (26, 9, 42))
    p.volume("sweep_door", "keep_clear", (0, 6.2, -33), (45, 12.4, 5))
    p.view("hero", (-20.4, 1.9, 27.3), (1.5, 5.6, -6), 72)
    p.view("flat", (24.2, 1.75, 14.6), (28.6, 1.2, 22), 82)
    p.view("kitchen", (29.4, 1.7, 19.8), (26.0, 1.1, 13.6), 82)
    p.view("bed", (24.6, 1.7, 22.4), (28.8, 1.1, 26.6), 82)
    p.view("lift", (12.5, 2.0, 8.5), (24, 2.6, 1.5), 75)
    p.view("door", (17.5, 2.2, 6), (0, 5, -32), 75)
    p.view("outside", (-34, 26, -78), (2, 6, -10), 60)
    return p
