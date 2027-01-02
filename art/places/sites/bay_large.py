"""The large closed bay of a hangar array, for ships up to 210 m long. See docs/HANGARS.md.

It is big because of what is small in it: doors, rails, lamps and people stand beside ribs 52 m high. So the big things are
made of their own large pieces, and nothing person-sized is ever scaled up. Ribs stand every 14 m; `bay i` is the stretch
of side wall between two of them, i = 0 at the ship door.
"""
import math

import numpy as np

from ..kit.mesh import Mesh, rx, ry, rz, smooth_path
from ..kit.place import Kit, Place
from ..kits import concourse
from ..kits import hullwork as hw
from ..kits import props as pp
from ..kits.hangar import KIT as HANGAR
from ..kits.station import KIT as STATION, truss
from . import bay_parts as bp

B = bp.Bay(x=36.0, z=112.0, h=52.0, door_w=31.0, door_h=46.0, leaves=3, first=25, last=26, ship=(58, 43, 210), seconds=22.0, desk=(-32.5, 30.0), wall=1.0, also=(12,))  # 12 at the outposts
X, Z, H = B.x, B.z, B.h
STEP, BAYS = 14.0, 16                 # from rib to rib, and how many stretches of wall that makes
RIB_W, RIB_D = 1.2, 1.6               # a rib's width, and how far it stands out from the wall
WALKS = (7.5, 19.0)                   # the two catwalks: height of their decks. There is no way up to either
WALK_D = 3.4                          # how far a catwalk reaches out from the wall
STRIP = 3.5                           # height of the wall behind a catwalk that holds doors and windows
RAIL_Y = 46.5                         # top of the crane's rails, above anything that flies in
ROOM_W = (-2.6, 2.6, 1.05, 2.65)      # the window of a work room in the wall of a bay: from, to, sill, head
KIT = Kit("bay_large_parts")
WALLS = Kit("bay_large_walls")          # never saved: what stands along the side walls is put together into four models, which draw faster than many copies
piece, part = KIT.piece, WALLS.piece
mid = lambda i: -Z + STEP * (i + 0.5)


# ---- walls -------------------------------------------------------------------
def sheet(m, w, h, x=0.0, y=0.0, mat="hangar_panel", color=1.0, ribs=2):
    """A wall plate with its middle at x, y: a flanged sheet, a raised field and stiffeners. The dark wall behind shows as its seam."""
    m.box(mat, (w - 0.12, h - 0.12, 0.08), (x, y, 0.04), bevel=0, skip="-z", color=0.9 * color)
    hw.plate(m, mat, w - 0.9, h - 0.9, 0.12, 0.28, (x, y, 0), color=color)
    for k in range(ribs):
        m.box(mat, (0.16, h - 1.5, 0.07), (x + (w - 0.9) * ((k + 1) / (ribs + 1) - 0.5), y, 0.15), bevel=0, skip="-z", color=0.94 * color)


@piece()
def bl_plate(m):
    sheet(m, 6.4, 4.2)


@piece()
def bl_plate_vent(m):
    sheet(m, 6.4, 4.2, ribs=0)
    m.box("black", (4.4, 2.2, 0.02), (0, 0, 0.125), bevel=0, skip="-z")
    for k in range(9):
        m.box("wall_panel", (4.4, 0.2, 0.015), (0, -0.98 + 0.245 * k, 0.2), rx(-40), bevel=0)
    for s in (-1, 1):
        m.box("wall_panel", (4.8, 0.2, 0.2), (0, s * 1.2, 0.2), bevel=0.03)
        m.box("wall_panel", (0.2, 2.6, 0.2), (s * 2.3, 0, 0.2), bevel=0.03)


@piece()
def bl_plate_band(m):
    """The short plate that closes a wall under the roof or over a door."""
    sheet(m, 6.4, 2.7, ribs=3)


def great_rib(m, foot=0.0):
    """Two flanges on a web from `foot` to the roof, stiffened every 3.2 m."""
    w, d = RIB_W, RIB_D
    m.slab("wall_panel", -w / 2, w / 2, foot, H, 0.0, 0.14, bevel=0)
    m.slab("wall_panel", -w / 2, w / 2, foot, H, d - 0.12, d, bevel=0.025)
    m.slab("wall_panel_dark", -0.16, 0.16, foot, H, 0.14, d - 0.12, bevel=0)
    m.slab("steel_dark", -0.2, 0.2, max(foot, 1.6), H, d, d + 0.02, bevel=0)
    for k in range(1, 16):
        if H * k / 16 > foot + 1:
            m.slab("wall_panel", -w / 2 + 0.04, w / 2 - 0.04, H * k / 16 - 0.05, H * k / 16 + 0.05, 0.14, d - 0.12, bevel=0)
    for y in (13.2, 26.2, 36.2):  # splices, where one length is bolted to the next
        m.slab("steel", -w / 2 - 0.02, w / 2 + 0.02, y - 0.55, y + 0.55, d - 0.14, d + 0.05, bevel=0.015)
        for k in (-1, 1):
            m.box("steel_dark", (0.9, 0.12, 0.03), (0, y + 0.3 * k, d + 0.06), bevel=0, skip="-z")


def guard(m, d):
    """Crash guard: folded plate round a rib's foot, 1.5 m high, striped."""
    for sx in (-1, 1):
        m.slab("yellow", *sorted((sx * 0.6, sx * 0.66)), 0.1, 1.5, 0.02, d + 0.06, bevel=0.01)
    m.slab("yellow", -0.66, 0.66, 0.1, 1.5, d, d + 0.06, bevel=0.01)
    for k in range(3):
        y = 0.16 + 0.42 * k
        m.prism("black", [(-0.655, -y), (-0.655, -y - 0.21), (0.655, -y - 0.5), (0.655, -y - 0.29)], 0.001, (0, 0, d + 0.0605), rx(90), bottom=False)


SIDEWAYS = np.array([[0, -1.0, 0], [0, 0, -1.0], [1.0, 0, 0]])  # stands a prism on edge: drawn in (out from the wall, down), thick along the wall


@piece()
def bl_rib(m):
    """Great rib of a side wall, floor to roof, with the bracket the crane's rail lies on."""
    d = RIB_D
    great_rib(m)
    m.slab("steel_dark", -0.85, 0.85, 0, 0.1, 0, d + 0.25, bevel=0.02)
    guard(m, d)
    for sx in (-1, 1):
        for z in (0.4, 1.0, d + 0.1):
            m.box("steel", (0.09, 0.07, 0.09), (sx * 0.75, 0.135, z), bevel=0, skip="-y")
    y = RAIL_Y - 1.3  # crane bracket
    m.slab("wall_panel", -0.5, 0.5, y - 0.16, y, d, 3.1, bevel=0.02)
    m.prism("wall_panel", [(d, -(y - 2.2)), (d, -(y - 0.16)), (3.0, -(y - 0.16)), (3.0, -(y - 0.5))], 0.12, (0.06, 0, 0), SIDEWAYS)
    m.collide((RIB_W + 0.12, H, d + 0.06), (0, H / 2, (d + 0.06) / 2))


@piece()
def bl_rib_hung(m):
    """Great rib of the back wall. It rests on a corbel over people's heads and is flat against the wall below, so that the floor stays clear."""
    w, d, y = RIB_W, RIB_D, 4.6
    great_rib(m, y)
    m.slab("wall_panel", -w / 2 - 0.06, w / 2 + 0.06, y - 0.2, y + 0.04, 0, d + 0.06, bevel=0.03)
    for x in (-0.5, -0.07, 0.36):
        m.prism("wall_panel", [(0.16, -(y - 1.6)), (0.16, -(y - 0.2)), (d, -(y - 0.2)), (d, -(y - 0.45))], 0.14, (x + 0.14, 0, 0), SIDEWAYS)
    m.slab("wall_panel", -w / 2, w / 2, 0, y - 0.2, 0, 0.16, bevel=0)
    guard(m, 0.14)
    m.slab("steel_dark", -0.7, 0.7, 0, 0.1, 0, 0.24, bevel=0)


def warm(m, x0, x1, y0, y1, z, n, seed, mat="window_warm"):
    """A lit window `n` panes wide: what is in the room shows dark against its light."""
    g = np.random.default_rng(seed)
    m.slab("steel_dark", x0 - 0.22, x1 + 0.22, y0 - 0.2, y1 + 0.2, z, z + 0.07, bevel=0)
    m.slab(mat, x0, x1, y0, y1, z + 0.06, z + 0.08, bevel=0, color=0.8)
    for a, b, c, d in ((x0 - 0.16, x0, y0 - 0.16, y1 + 0.16), (x1, x1 + 0.16, y0 - 0.16, y1 + 0.16), (x0, x1, y0 - 0.16, y0), (x0, x1, y1, y1 + 0.16)):
        m.slab("wall_panel_dark", a, b, c, d, z + 0.05, z + 0.24, bevel=0)
    pane = (x1 - x0) / n
    for k in range(1, n):
        m.slab("wall_panel_dark", x0 + pane * k - 0.035, x0 + pane * k + 0.035, y0, y1, z + 0.07, z + 0.2, bevel=0)
    for k in range(n):
        a, u = x0 + pane * (k + 0.5), g.random()
        if u < 0.35:  # shelves
            for j in range(3):
                m.slab("steel_dark", a - pane * 0.42, a + pane * 0.42, y0 + 0.2 + 0.4 * j, y0 + 0.235 + 0.4 * j, z + 0.08, z + 0.1, bevel=0)
                for q in range(3):
                    w, h = 0.08 + 0.1 * g.random(), 0.1 + 0.18 * g.random()
                    c = a + pane * (0.27 * (q - 1))
                    m.slab("steel_dark", c - w, c + w, y0 + 0.235 + 0.4 * j, y0 + 0.235 + 0.4 * j + h, z + 0.08, z + 0.1, bevel=0)
        elif u < 0.6:  # a blind part way down
            m.slab("linen", a - pane / 2 + 0.05, a + pane / 2 - 0.05, y1 - (y1 - y0) * (0.25 + 0.4 * g.random()), y1, z + 0.085, z + 0.1, bevel=0)
        elif u < 0.8:  # a desk and a lamp
            m.slab("steel_dark", a - pane * 0.45, a + pane * 0.45, y0, y0 + 0.12, z + 0.08, z + 0.1, bevel=0)
            m.slab("steel_dark", a - 0.2, a + 0.2, y0 + 0.12, y0 + 0.42, z + 0.08, z + 0.1, bevel=0)


def crew_door(m, x, z=0.0, mat="blue_grey", lamp="lamp_green"):
    """A door for people, 1.1 by 2.15, shut: frame, leaf with a round-cornered light, handle, kick plate and a lamp over it."""
    for a, b, c, d in ((x - 0.7, x - 0.55, 0, 2.3), (x + 0.55, x + 0.7, 0, 2.3), (x - 0.55, x + 0.55, 2.15, 2.3)):
        m.slab("yellow", a, b, c, d, z, z + 0.2, bevel=0)
    m.slab(mat, x - 0.55, x + 0.55, 0.0, 2.15, z, z + 0.09, bevel=0)
    hw.plate(m, mat, 0.98, 1.98, 0.02, 0.06, (x, 1.07, z + 0.09), color=1.1)
    hw.plate(m, "steel_dark", 0.5, 0.62, 0.015, 0.1, (x, 1.55, z + 0.11))
    hw.plate(m, "window_warm", 0.4, 0.52, 0.02, 0.08, (x, 1.55, z + 0.11), color=0.7)
    m.slab("steel_clean", x - 0.44, x + 0.44, 0.1, 0.36, z + 0.11, z + 0.116, bevel=0)
    m.rod("steel_clean", (x + 0.36, 0.9, z + 0.17), (x + 0.36, 1.2, z + 0.17), 0.016, seg=6)
    for y in (0.93, 1.17):
        m.rod("steel_clean", (x + 0.36, y, z + 0.1), (x + 0.36, y, z + 0.17), 0.012, seg=5, caps=False)
    m.box("steel_dark", (0.5, 0.14, 0.2), (x, 2.5, z + 0.1), bevel=0)
    m.box("lamp_cool", (0.4, 0.02, 0.12), (x, 2.425, z + 0.12), bevel=0)
    m.box("steel_clean", (0.12, 0.18, 0.03), (x + 0.92, 1.25, z + 0.015), bevel=0)
    m.box(lamp, (0.04, 0.04, 0.01), (x + 0.92, 1.29, z + 0.034), bevel=0, color=0.5)


def bulkhead_lamp(m, x, y, z=0.0):
    m.box("steel_dark", (0.3, 0.22, 0.1), (x, y, z + 0.05), bevel=0)
    m.box("lamp_warm", (0.22, 0.14, 0.04), (x, y, z + 0.11), bevel=0, color=0.7)


def skin(m, h, holes=()):
    """Plain facing of a wall foot or strip between two ribs: panels 1.6 m wide with seams, which give the eye a person's measure."""
    w = (STEP - RIB_W) / 8
    for k in range(8):
        a, b = -4 * w + w * k, -3 * w + w * k
        cut = [q for q in holes if q[0] < b - 0.01 and q[1] > a + 0.01]
        if not cut:
            m.slab("hangar_panel", a + 0.012, b - 0.012, 0, h, 0, 0.03, bevel=0, skip="-z", color=(0.97, 1.0, 0.93)[k % 3])
            continue
        x0, x1, y0, y1 = cut[0]
        for c, d, e, f in ((a, min(b, x0), 0, h), (max(a, x1), b, 0, h), (max(a, x0), min(b, x1), 0, y0), (max(a, x0), min(b, x1), y1, h)):
            if d - c > 0.03 and f - e > 0.03:
                m.slab("hangar_panel", c, d, e, f, 0, 0.03, bevel=0, skip="-z")


def dado(m, holes=()):
    """Painted foot of the wall, a line, a bumper rail and a skirting, all stopping at each of `holes` (from, to)."""
    w = (STEP - RIB_W) / 2
    a = -w
    for lo, hi in [*sorted(holes), (w, w)]:
        if lo - a > 0.05:
            m.slab("blue_grey", a, lo, 0, 1.0, 0.03, 0.036, bevel=0, skip="-z", color=0.95)
            m.slab("yellow", a, lo, 1.0, 1.06, 0.03, 0.037, bevel=0, skip="-z", color=0.9)
            m.slab("rubber", a, lo, 0.45, 0.62, 0.03, 0.055, bevel=0.006)
            m.slab("rubber", a, lo, -0.01, 0.16, 0.03, 0.045, bevel=0)
        a = hi


FOOT = WALKS[0] - 2.72  # plates close the wall from here up to the lower catwalk


def over(m):
    for s in (-1, 1):
        sheet(m, 6.4, 2.6, s * 3.2, FOOT + 1.3, ribs=3)
    m.slab("wall_panel_dark", -6.4, 6.4, FOOT - 0.1, FOOT + 0.08, 0, 0.2, bevel=0.02)


@part()
def bl_foot_plain(m):
    skin(m, FOOT)
    dado(m)
    over(m)
    for s in (-1, 1):
        bulkhead_lamp(m, 4.6 * s, 3.1, 0.03)


@part()
def bl_foot_doors(m):
    """Two doors with a lit window between them."""
    skin(m, FOOT)
    dado(m, ((-4.7, -3.3), (3.3, 4.7)))
    over(m)
    for x in (-4, 4):
        crew_door(m, x, 0.03, "teal" if x < 0 else "blue_grey")
        m.slab("steel_dark", x - 0.7, x + 0.7, 0, 0.02, 0.0, 0.3, bevel=0)
    warm(m, -1.9, 1.9, 1.35, 2.45, 0.02, 4, 11)
    m.box("red", (0.7, 0.9, 0.22), (5.5, 1.75, 0.14), bevel=0.02)  # fire hose
    m.box("glass_dark", (0.5, 0.4, 0.01), (5.5, 1.85, 0.252), bevel=0)
    bulkhead_lamp(m, 0, 3.2, 0.03)


@part()
def bl_foot_room(m):
    """The window of a work room, which goes 0.85 m back into the wall. The wall behind has a hole for it."""
    x0, x1, y0, y1 = ROOM_W
    skin(m, FOOT, (ROOM_W,))
    dado(m, ((4.0, 5.4),))
    over(m)
    crew_door(m, 4.7, 0.03, "teal")
    m.slab("steel_dark", 4.0, 5.4, 0, 0.02, 0.0, 0.3, bevel=0)
    d = 0.85
    for a, b, c, e, f, g in ((x0 - 0.06, x1 + 0.06, y0 - 0.06, y1 + 0.06, -d - 0.05, -d), (x0 - 0.06, x0, y0, y1, -d, 0), (x1, x1 + 0.06, y0, y1, -d, 0),
                             (x0 - 0.06, x1 + 0.06, y0 - 0.06, y0, -d, 0), (x0 - 0.06, x1 + 0.06, y1, y1 + 0.06, -d, 0)):
        m.slab("satin", a, b, c, e, f, g, bevel=0)
    m.slab("window_warm", x0, x1, y0, y1, -d, -d + 0.01, bevel=0, color=0.3)
    for k in range(3):
        m.slab("lamp_warm", x0 + 0.4 + 1.6 * k, x0 + 1.5 + 1.6 * k, y1 - 0.03, y1, -0.5, -0.38, bevel=0, color=0.5)
    m.slab("timber_pale", x0, x1, y0, y0 + 0.05, -d, -0.2, bevel=0)  # bench under the window, and shelves behind
    for y in (y0 + 0.75, y0 + 1.15):
        m.slab("steel_dark", x0, x1, y, y + 0.03, -d, -d + 0.34, bevel=0)
    g = np.random.default_rng(6)
    for y in (y0 + 0.78, y0 + 1.18):
        x = x0 + 0.1
        while x < x1 - 0.5:
            w, h = 0.16 + 0.3 * g.random(), 0.12 + 0.18 * g.random()
            m.slab("plastic", x, x + w, y, y + h, -d + 0.04, -d + 0.3, bevel=0.01, color=("#2F5A5C", "#A07A4E", "#7A2F24", "#C9C2B4", "#4C5A66")[g.integers(5)])
            x += w + 0.04 + 0.12 * g.random()
    for x, t in ((-1.5, -12), (-0.7, 9)):  # two screens, turned to whoever sits there
        m.box("steel_dark", (0.6, 0.38, 0.03), (x, y0 + 0.33, -0.55), ry(t), bevel=0.006)
        m.box("screen_page", (0.56, 0.34, 0.004), (x + 0.017 * math.sin(math.radians(t)), y0 + 0.33, -0.55 + 0.0172), ry(t), bevel=0)
        for q in range(4):
            m.box("screen_ink", (0.3 - 0.05 * q, 0.02, 0.002), np.array([x, y0 + 0.44 - 0.06 * q, -0.55]) + ry(t) @ np.array([-0.05, 0, 0.0195]), ry(t), bevel=0)
        m.box("steel_dark", (0.05, 0.16, 0.05), (x, y0 + 0.12, -0.58), bevel=0)
    m.box("plastic", (0.5, 0.24, 0.22), (0.6, y0 + 0.17, -0.5), ry(8), bevel=0.02, color="#7A2F24")
    m.box("steel_dark", (0.22, 0.04, 0.03), (0.6, y0 + 0.31, -0.5), ry(8), bevel=0.01)
    m.cyl("enamel", 0.04, 0.1, (-0.1, y0 + 0.05, -0.45), seg=12, color="#4F7566")
    m.slab("glass", x0, x1, y0, y1, -0.03, -0.015, bevel=0)
    for a, b, c, e in ((x0 - 0.14, x0 + 0.01, y0 - 0.14, y1 + 0.14), (x1 - 0.01, x1 + 0.14, y0 - 0.14, y1 + 0.14), (x0, x1, y0 - 0.14, y0 + 0.01), (x0, x1, y1 - 0.01, y1 + 0.14)):
        m.slab("yellow", a, b, c, e, -0.1, 0.12, bevel=0.015)
    for k in (1, 2, 3):
        x = x0 + (x1 - x0) * k / 4
        m.slab("steel_dark", x - 0.03, x + 0.03, y0, y1, -0.05, 0.05, bevel=0)
    bulkhead_lamp(m, -4.6, 2.6, 0.03)
    m.box("steel_dark", (1.3, 1.5, 0.06), (-4.6, 1.6 - 0.05, 0.05), bevel=0.01)  # notice board
    for k, (x, y, w, h) in enumerate(((-5.0, 1.9, 0.3, 0.42), (-4.6, 1.85, 0.3, 0.42), (-4.2, 1.95, 0.3, 0.3), (-4.9, 1.3, 0.42, 0.3), (-4.3, 1.35, 0.3, 0.42))):
        m.box("paper", (w, h, 0.004), (x, y, 0.082), rz((-2, 1, 0, 2, -1)[k]), bevel=0, color=("#E6E0D0", "#DCD6C6", "#D9C28C", "#E6E0D0", "#CFD8D6")[k])


@part()
def bl_foot_roller(m):
    """A store's roller door, wide enough for a container, and a door for people beside it."""
    skin(m, FOOT)
    dado(m, ((-4.9, 2.3), (3.5, 4.9)))
    over(m)
    for a, b, c, e in ((-4.9, -4.5, 0, 4.3), (1.9, 2.3, 0, 4.3), (-4.5, 1.9, 3.9, 4.3)):
        m.slab("yellow", a, b, c, e, 0.03, 0.34, bevel=0.03)
    for k in range(13):
        m.slab("wall_panel_dark", -4.5, 1.9, 0.02 + 0.3 * k, 0.29 + 0.3 * k, 0.03, 0.16, bevel=0.035)
    m.slab("steel_dark", -4.5, 1.9, 0, 3.92, 0.03, 0.07, bevel=0)
    for k in range(9):
        m.box("black", (0.36, 0.16, 0.01), (-4.1 + 0.7 * k, 4.1, 0.343), rz(40), bevel=0)
    for x in (-4.7, 2.1):
        m.box("lamp_amber", (0.2, 0.12, 0.12), (x, 4.4, 0.2), bevel=0.02)
    crew_door(m, 4.2, 0.03)
    for a, b in ((-4.9, 2.3), (3.5, 4.9)):
        m.slab("steel_dark", a, b, 0, 0.02, 0.0, 0.36, bevel=0)


@part()
def bl_foot_pipes(m):
    """Where ships are fed from: risers out of the floor, a wheel on each, couplings with caps, gauges and a cabinet."""
    skin(m, FOOT)
    dado(m)
    over(m)
    for k, (mat, r) in enumerate((("red", 0.16), ("steel", 0.2), ("blue_grey", 0.2), ("yellow", 0.12), ("steel", 0.14))):
        x = -4.9 + 1.15 * k
        m.rod(mat, (x, 0, 0.34), (x, WALKS[0] - 0.05, 0.34), r, seg=10, caps=False)
        m.cyl("steel_dark", r + 0.09, 0.06, (x, 0, 0.34), seg=10)
        for y in (0.9, 2.3, 4.1, 6.4):
            m.box("steel_dark", (2 * r + 0.14, 0.08, 0.34), (x, y, 0.2), bevel=0)
        m.cyl("steel_dark", r + 0.07, 0.3, (x, 1.3, 0.34), seg=10)
        m.rod("steel", (x, 1.45, 0.34), (x, 1.45, 0.34 + r + 0.3), 0.03, seg=8)
        a = np.linspace(0, 2 * math.pi, 11)
        m.tube("red", np.column_stack([x + 0.2 * np.cos(a), 1.45 + 0.2 * np.sin(a), 0 * a + 0.34 + r + 0.28]), 0.02, 5, caps=False)
        m.box("red", (0.38, 0.035, 0.02), (x, 1.45, 0.34 + r + 0.28), bevel=0)
        m.rod(mat, (x, 0.68, 0.34), (x, 0.68, 0.34 + r + 0.2), r * 0.7, seg=10)
        m.cyl("steel_bright", r * 0.7 + 0.04, 0.12, (x, 0.68, 0.34 + r + 0.18), rx(90), seg=10)
        m.cyl("enamel", 0.11, 0.04, (x, 2.0, 0.34 + r - 0.01), rx(90), seg=12)
        m.box("black", (0.012, 0.08, 0.002), (x + 0.02, 2.03, 0.34 + r + 0.032), rz(-30 + 20 * k), bevel=0)
    m.box("wall_panel_dark", (1.5, 1.9, 0.4), (2.4, 1.35, 0.23), bevel=0.02)
    for s in (-1, 1):
        m.box("wall_panel", (0.71, 1.8, 0.02), (2.4 + s * 0.365, 1.35, 0.435), bevel=0.006)
        m.box("steel_clean", (0.03, 0.2, 0.03), (2.4 + s * 0.08, 1.3, 0.455), bevel=0.005)
    for k in range(3):
        m.rod("steel", (2.0 + 0.4 * k, 2.28, 0.2), (2.0 + 0.4 * k, FOOT - 0.1, 0.2), 0.045, seg=8)
    bulkhead_lamp(m, 4.9, 2.8, 0.03)
    m.collide((5.4, 2.6, 0.62), (-2.6, 1.3, 0.31)).collide((1.5, 2.3, 0.45), (2.4, 1.15, 0.225))


@part()
def bl_walk(m):
    """One stretch of catwalk, its deck's top at y = 0: joists, a deck, a toe board, rails all along the free edge and lamps under it."""
    w, d = STEP / 2, WALK_D
    m.slab("steel_dark", -w, w, -0.1, -0.02, 0, d, bevel=0)
    m.slab("grating", -w, w, -0.015, 0, 0, d, bevel=0)
    m.slab("yellow", -w, w, -0.42, 0.14, d, d + 0.1, bevel=0)
    m.slab("steel_dark", -w, w, -0.4, -0.1, 1.9, 2.04, bevel=0)
    for k in range(6):
        x = -w + STEP * (k + 0.5) / 6
        m.slab("steel_dark", x - 0.05, x + 0.05, -0.3, -0.1, 0, d, bevel=0)
    for y in (0.6, 1.15):
        m.rod("yellow", (-w, y, d - 0.02), (w, y, d - 0.02), 0.03, seg=6, caps=False)
    for k in range(8):
        x = -w + STEP * (k + 0.5) / 8
        m.slab("yellow", x - 0.03, x + 0.03, -0.1, 1.15, d - 0.05, d, bevel=0)
    for x in (-6.1, 6.1):
        m.beam("wall_panel", (x, -2.4, 0.05), (x, -0.25, d - 0.3), 0.2)
        m.box("steel_dark", (0.5, 0.7, 0.12), (x, -2.35, 0.1), bevel=0.01)
    for x in (-3.5, 3.5):
        m.box("steel_dark", (2.6, 0.12, 0.3), (x, -0.36, 2.6), bevel=0.02)
        m.box("lamp_cool", (2.4, 0.02, 0.2), (x, -0.425, 2.6), bevel=0)


@part()
def bl_strip_doors(m):
    """Wall behind a catwalk: a door, lit windows, a box of switches."""
    skin(m, STRIP)
    crew_door(m, -4.6, 0.03, "teal")
    warm(m, -2.6, 1.8, 1.0, 2.4, 0.03, 5, 21)
    m.box("wall_panel_dark", (0.9, 1.3, 0.3), (3.2, 1.35, 0.18), bevel=0)
    m.box("wall_panel", (0.8, 1.2, 0.02), (3.2, 1.35, 0.335), bevel=0)
    m.rod("steel", (3.2, 2.0, 0.15), (3.2, STRIP, 0.15), 0.04, seg=8)
    bulkhead_lamp(m, 4.9, 2.5, 0.03)
    m.slab("wall_panel_dark", -6.4, 6.4, STRIP - 0.1, STRIP + 0.1, 0, 0.2, bevel=0)


@part()
def bl_strip_windows(m):
    """Offices that look down on the ship: one long lit window."""
    skin(m, STRIP)
    warm(m, -5.5, 5.5, 0.95, 2.55, 0.03, 10, 34)
    for s in (-1, 1):
        bulkhead_lamp(m, 5.95 * s, 2.9, 0.03)
    m.slab("wall_panel_dark", -6.4, 6.4, STRIP - 0.1, STRIP + 0.1, 0, 0.2, bevel=0)


@part()
def bl_strip_kit(m):
    """Pipes along the wall, a hose box, gas bottles and a door."""
    skin(m, STRIP)
    crew_door(m, 4.4, 0.03, "blue_grey")
    for y, r, mat in ((2.95, 0.12, "steel"), (3.2, 0.08, "red")):
        m.rod(mat, (-7, y, 0.2), (7, y, 0.2), r, seg=8)
    for x in (-5.4, -2, 1.4, 5.6):
        m.box("steel_dark", (0.07, 0.6, 0.2), (x, 3.05, 0.12), bevel=0)
    m.box("red", (0.8, 0.9, 0.24), (1.7, 1.3, 0.15), bevel=0)
    for k in range(4):
        x = -5.15 + 0.4 * k
        m.lathe("white" if k % 2 else "green", [(0, 0), (0.14, 0), (0.14, 1.2), (0.05, 1.36), (0.05, 1.48), (0, 1.48)], (x, 0.0, 0.2), seg=8)
    for y in (0.4, 1.0):
        m.box("steel_dark", (1.8, 0.06, 0.05), (-4.52, y, 0.35), bevel=0)
    m.box("timber_pale", (1.8, 0.06, 0.4), (-1.5, 0.46, 0.3), bevel=0.01)
    for x in (-2.2, -0.8):
        m.box("steel_dark", (0.06, 0.44, 0.36), (x, 0.22, 0.3), bevel=0)
    bulkhead_lamp(m, -0.2, 2.2, 0.03)
    m.slab("wall_panel_dark", -6.4, 6.4, STRIP - 0.1, STRIP + 0.1, 0, 0.2, bevel=0)


@part()
def bl_rung(m):
    """Ladder from the lower catwalk to the upper, in a cage. Nobody can get to its foot."""
    h = WALKS[1] - WALKS[0]
    for s in (-1, 1):
        m.rod("yellow", (s * 0.25, 0, 0.3), (s * 0.25, h - 0.45, 0.3), 0.03, seg=6)
        for y in np.arange(0.6, h - 0.5, 2.4):
            m.rod("steel_dark", (s * 0.25, y, 0), (s * 0.25, y, 0.3), 0.025, seg=5)
    for y in np.arange(0.3, h - 0.5, 0.3):
        m.rod("steel", (-0.25, y, 0.3), (0.25, y, 0.3), 0.016, seg=5, caps=False)
    a = np.linspace(0, math.pi, 7)
    for y in np.arange(2.3, h - 0.5, 1.1):
        m.tube("yellow", np.column_stack([0.38 * np.cos(a), 0 * a + y, 0.3 + 0.7 * np.sin(a)]), 0.02, 5)
    for t in (0.25, 0.5, 0.75):
        x, z = 0.38 * math.cos(math.pi * t), 0.3 + 0.7 * math.sin(math.pi * t)
        m.rod("yellow", (x, 2.3, z), (x, h - 0.9, z), 0.016, seg=5)


@piece()
def bl_lamp(m):
    """Roof lamp 3.6 m long on two hangers."""
    m.box("steel_dark", (0.9, 0.22, 3.6), (0, 0.11, 0), bevel=0)
    m.box("lamp_cool", (0.7, 0.02, 3.36), (0, -0.008, 0), bevel=0)
    for z in (-1.2, 1.2):
        m.box("steel_dark", (0.06, 0.6, 0.06), (0, 0.5, z), bevel=0)


truss(KIT.add("bl_truss", Mesh()), 2 * X, 2.1, chord=0.26, web=0.13, bays=16, width=1.1)


# ---- things on the floor -----------------------------------------------------
@piece(far=300)
def pr_container(m):
    """Freight container 6.06 x 2.44 x 2.6, ribbed, its doors at +X. White, to be tinted."""
    L, W, T = 6.06, 2.44, 2.6
    m.slab("white_panel", -L / 2 + 0.08, L / 2 - 0.1, 0.14, T - 0.1, -W / 2 + 0.06, W / 2 - 0.06, bevel=0, color=0.9)
    for s in (-1, 1):
        for k in range(17):
            x = -L / 2 + 0.36 + (L - 0.72) * k / 16
            m.box("white_panel", (0.17, T - 0.36, 0.05), (x, T / 2, s * (W / 2 - 0.045)), bevel=0, skip="-y+y" + ("-z" if s > 0 else "+z"))
        for y in (0.09, T - 0.07):
            m.box("white_panel", (L - 0.3, 0.14, 0.1), (0, y, s * (W / 2 - 0.05)), bevel=0, color=0.8)
        for e in (-1, 1):
            m.box("white_panel", (0.16, T - 0.3, 0.16), (e * (L / 2 - 0.08), T / 2, s * (W / 2 - 0.08)), bevel=0, color=0.8)
            for y in (0.06, T - 0.06):
                wide = 0.0 if y < 1 else 0.03  # the upper ones a little wider, to take the corners of the next box
                m.box("steel", (0.2 + wide, 0.12, 0.18 + wide), (e * (L / 2 - 0.1), y, s * (W / 2 - 0.09)), bevel=0)
    for e in (-1, 1):
        for y in (0.09, T - 0.07):
            m.box("white_panel", (0.1, 0.14, W - 0.3), (e * (L / 2 - 0.05), y, 0), bevel=0, color=0.8)
    for s in (-1, 1):
        m.box("white_panel", (0.05, T - 0.34, W / 2 - 0.2), (L / 2 - 0.08, T / 2, s * (W / 4 - 0.07)), bevel=0)
        for z in (0.3, 0.75):
            m.rod("steel", (L / 2 - 0.03, 0.14, s * z), (L / 2 - 0.03, T - 0.12, s * z), 0.022, seg=6)
            m.box("steel", (0.03, 0.04, 0.34), (L / 2 - 0.02, 1.15, s * z), bevel=0)
        for k in range(9):
            m.box("white_panel", (0.05, T - 0.36, 0.13), (-L / 2 + 0.06, T / 2, -W / 2 + 0.3 + (W - 0.6) * k / 8), bevel=0) if s > 0 else None
        m.box("paint_white", (1.5, 0.5, 0.01), (-1.6, T - 0.75, s * (W / 2 - 0.016)), bevel=0)
        m.text("black", "CF 200", 0.3, (-1.6, T - 0.9, s * (W / 2 - 0.0105)), ry(90 - 90 * s), 0.0)
    m.collide((L, T, W), (0, T / 2, 0))


@piece(far=160)
def pr_pallet_load(m):
    """A wooden pallet of cartons, strapped."""
    for x in (-0.55, 0, 0.55):
        m.box("timber_pale", (0.1, 0.1, 1.0), (x, 0.05, 0), bevel=0)
    for k in range(6):
        m.box("timber_pale", (1.2, 0.025, 0.13), (0, 0.1125, -0.43 + 0.172 * k), bevel=0)
    for j in range(3):
        for a in range(2):
            for b in range(2):
                if (j, a, b) != (2, 1, 0):
                    x, y, z = -0.29 + 0.58 * a, 0.315 + 0.38 * j, -0.24 + 0.48 * b
                    m.box("plastic", (0.56, 0.38, 0.46), (x, y, z), bevel=0.012, color=("#A07A4E", "#94703F", "#A98658")[(a + j + b) % 3])
                    m.box("paper", (0.18, 0.12, 0.002), (x + 0.1, y + 0.04, z + (0.232 if b else -0.232)), bevel=0, color="#E6E0D0")
                    way = np.eye(3) if b else ry(180)
                    for t, up, size in (("RING STORES", 0.02, 0.018), (f"LOT {20 + 4 * j + a}", -0.012, 0.022), ("THIS WAY UP", -0.04, 0.013)):
                        m.text("black", t, size, (x + 0.1, y + 0.04 + up, z + (0.2335 if b else -0.2335)), way, 0.0)
                    m.box("plastic", (0.57, 0.002, 0.06), (x, y + 0.187, z), bevel=0, color="#C9B48A")
    for z in (-0.24, 0.24):
        m.box("plastic", (1.155, 0.77, 0.02), (0, 0.51, z), bevel=0, color="#2B2D2F")
    m.collide((1.2, 1.2, 1.0), (0, 0.6, 0))


def wheel(m, x, y, z, r, w, axis=rz(90), rim="wall_panel"):
    """A tyre on a rim. `axis` turns +Y to the axle."""
    at, t = np.array([x, y, z]), axis @ np.array([0, w / 2, 0])
    m.lathe("rubber", [(r * 0.55, 0), (r * 0.9, 0), (r, w * 0.18), (r, w * 0.82), (r * 0.9, w), (r * 0.55, w)], at - t, axis, seg=22)
    m.lathe(rim, [(0, w * 0.3), (r * 0.45, w * 0.3), (r * 0.57, -w * 0.01), (r * 0.57, w * 1.01), (r * 0.45, w * 0.7), (0, w * 0.7)], at - t, axis, seg=18)


@piece(far=250)
def pr_tug(m):
    """Low tractor for pulling trailers, 3.1 m long, nose to -Z."""
    m.box("yellow", (1.5, 0.5, 2.9), (0, 0.55, 0), bevel=0.08)
    m.box("yellow", (1.36, 0.36, 1.2), (0, 0.95, -0.8), bevel=0.09)
    m.box("steel_dark", (1.56, 0.16, 3.1), (0, 0.34, 0), bevel=0.03)
    for k in range(5):
        m.box("black", (0.9, 0.03, 0.012), (0, 0.84 + 0.045 * k, -1.402), bevel=0)
    for s in (-1, 1):
        m.box("lamp_cool", (0.2, 0.12, 0.02), (s * 0.58, 0.95, -1.4), bevel=0, color=0.3)
        m.box("lamp_red", (0.16, 0.08, 0.02), (s * 0.6, 0.66, 1.455), bevel=0, color=0.3)
        for z in (-0.95, 0.95):
            wheel(m, s * 0.68, 0.36, z, 0.36, 0.26)
        for z in (0.05, 1.3):
            m.rod("steel_dark", (s * 0.66, 0.78, z), (s * 0.6, 2.0, z), 0.03, seg=8)
        m.box("leather", (0.5, 0.12, 0.5), (s * 0.32, 0.86, 0.72), bevel=0.04)
        m.box("leather", (0.5, 0.5, 0.1), (s * 0.32, 1.12, 0.95), rx(-8), bevel=0.04)
    m.box("yellow", (1.36, 0.06, 1.5), (0, 2.02, 0.67), bevel=0.025)
    m.box("yellow", (1.3, 0.3, 0.16), (0, 0.9, -0.22), bevel=0.02)
    m.box("steel_dark", (1.2, 0.3, 0.1), (0, 1.14, -0.18), rx(-20), bevel=0.02)
    m.rod("steel_dark", (-0.32, 1.05, -0.2), (-0.32, 1.3, 0.16), 0.02, seg=6)
    a = np.linspace(0, 2 * math.pi, 15)
    m.tube("rubber", np.column_stack([-0.32 + 0.17 * np.cos(a), 1.3 + 0.14 * np.sin(a), 0.16 + 0.09 * np.sin(a)]), 0.016, 6, caps=False)
    m.box("steel_dark", (0.32, 0.02, 0.05), (-0.32, 1.3, 0.16), bevel=0)
    m.cyl("steel_dark", 0.08, 0.05, (0, 2.05, 0.67), seg=12)
    m.cyl("lamp_amber", 0.07, 0.12, (0, 2.1, 0.67), seg=12, color=0.5)
    m.box("steel", (0.12, 0.08, 0.3), (0, 0.42, 1.6), bevel=0.01)
    m.text("black", "TUG 3", 0.16, (0.752, 0.5, 0.3), ry(90), 0.001)
    m.collide((1.6, 1.15, 3.1), (0, 0.575, 0)).collide((1.4, 1.0, 1.5), (0, 1.6, 0.67))


@piece(far=250)
def pr_trailer(m):
    """Flat trailer 4.2 x 1.7 m, its deck at 0.7 m and its drawbar to -Z."""
    m.box("wall_panel_dark", (1.7, 0.14, 4.2), (0, 0.63, 0), bevel=0.02)
    m.box("timber", (1.6, 0.02, 4.1), (0, 0.7, 0), bevel=0)
    for s in (-1, 1):
        m.box("steel_dark", (0.12, 0.16, 4.0), (s * 0.5, 0.49, 0), bevel=0)
        for z in (-1.35, 1.35):
            wheel(m, s * 0.7, 0.28, z, 0.28, 0.2)
        m.box("yellow", (0.02, 0.1, 4.2), (s * 0.856, 0.63, 0), bevel=0)
    for z in (-1.35, 1.35):
        m.box("steel_dark", (1.3, 0.1, 0.1), (0, 0.32, z), bevel=0)
        m.box("steel_dark", (0.3, 0.2, 0.3), (0, 0.44, z), bevel=0)
        m.box("steel_dark", (1.0, 0.1, 0.1), (0, 0.5, z), bevel=0)
    m.beam("steel_dark", (0, 0.42, -2.0), (0, 0.3, -3.1), 0.09)
    m.box("steel_dark", (1.0, 0.1, 0.12), (0, 0.45, -1.95), bevel=0)
    m.box("rubber", (0.12, 0.28, 0.12), (0, 0.14, -2.95), bevel=0.01)
    m.collide((1.72, 0.71, 4.2), (0, 0.355, 0)).collide((0.2, 0.5, 1.1), (0, 0.25, -2.6))


@piece(far=160)
def pr_long_bench(m):
    """A steel work table 3 m long with drawers, a vice, boxes of parts and a job half done. Its back is at -Z."""
    m.box("timber", (3.0, 0.07, 0.9), (0, 0.9, 0), bevel=0.008)
    m.box("steel_dark", (2.96, 0.08, 0.86), (0, 0.83, 0), bevel=0)
    for x in (-1.4, 0.3, 1.4):
        for z in (-0.38, 0.38):
            m.box("blue_grey", (0.08, 0.82, 0.08), (x, 0.41, z), bevel=0)
    m.box("steel_dark", (2.8, 0.03, 0.8), (0, 0.22, 0), bevel=0)
    m.box("blue_grey", (1.0, 0.56, 0.76), (0.85, 0.515, 0), bevel=0.01)
    for k in range(3):
        m.box("blue_grey", (0.94, 0.165, 0.02), (0.85, 0.335 + 0.18 * k, 0.388), bevel=0.005, color=1.25)
        m.box("steel_clean", (0.3, 0.02, 0.03), (0.85, 0.37 + 0.18 * k, 0.41), bevel=0)
    for k, c in enumerate(("#7A2F24", "#2F5A5C", "#B8923A")):
        m.box("plastic", (0.38, 0.26, 0.5), (-1.1 + 0.45 * k, 0.365, 0), bevel=0.02, color=c)
        m.box("plastic", (0.24, 0.16, 0.26), (-1.25 + 0.27 * k, 1.015, -0.26), bevel=0.01, color=c)
    m.box("steel_dark", (0.16, 0.12, 0.3), (1.1, 0.995, 0.26), bevel=0.015)
    for z in (0.2, 0.36):
        m.box("steel", (0.22, 0.1, 0.05), (1.1, 1.09, z), bevel=0.008)
    m.rod("steel_clean", (1.1, 1.03, 0.4), (1.1, 1.03, 0.56), 0.016, seg=6)
    m.rod("steel_clean", (0.98, 1.03, 0.54), (1.22, 1.03, 0.54), 0.01, seg=6)
    m.lathe("steel", [(0, 0), (0.2, 0), (0.2, 0.05), (0.13, 0.06), (0.12, 0.24), (0.16, 0.26), (0.16, 0.3), (0, 0.3)], (0.25, 0.935, 0.02), seg=14)
    m.rod("steel_bright", (-0.6, 0.96, 0.24), (-0.1, 0.96, 0.3), 0.025, seg=8)
    m.box("paper", (0.3, 0.003, 0.42), (-0.9, 0.9365, 0.14), ry(8), bevel=0, color="#DCD6C6")
    m.collide((3.0, 0.94, 0.9), (0, 0.47, 0))


@piece(far=200)
def pr_bottle_rack(m):
    """Ten tall gas bottles chained into a frame, 2.2 m wide."""
    for k in range(5):
        for j in range(2):
            m.lathe(("white", "green", "orange")[(k + j) % 3], [(0, 0.06), (0.17, 0.06), (0.17, 1.5), (0.11, 1.66), (0.05, 1.7), (0.05, 1.84), (0, 1.84)], (-0.84 + 0.42 * k, 0, -0.2 + 0.4 * j), seg=12)
    m.box("steel_dark", (2.2, 0.08, 0.9), (0, 0.04, 0), bevel=0.01)
    for x in (-1.07, 1.07):
        for z in (-0.42, 0.42):
            m.box("yellow", (0.06, 1.4, 0.06), (x, 0.7, z), bevel=0)
        for y in (0.6, 1.3):
            m.box("yellow", (0.05, 0.05, 0.9), (x, y, 0), bevel=0)
    for y in (0.6, 1.3):
        for z in (-0.42, 0.42):
            m.box("yellow", (2.2, 0.05, 0.05), (0, y, z), bevel=0)
    m.collide((2.2, 1.8, 0.92), (0, 0.9, 0))


@piece(far=200)
def pr_gear_tyre(m):
    """A spare wheel of a big ship's landing gear, 2.1 m across, standing in a cradle."""
    wheel(m, 0, 1.2, 0, 1.05, 0.7, rz(90), "white_panel")
    for k in range(8):
        a = math.radians(45 * k)
        for s in (-1, 1):
            m.box("steel", (0.06, 0.1, 0.1), (s * 0.16, 1.2 + 0.24 * math.sin(a), 0.24 * math.cos(a)), bevel=0)
    for s in (-1, 1):
        m.box("yellow", (1.1, 0.34, 0.2), (0, 0.24, s * 0.55), rx(-38 * s), bevel=0.02)
        m.box("yellow", (0.12, 0.16, 1.7), (s * 0.46, 0.08, 0), bevel=0.01)
    m.collide((0.9, 2.2, 1.7), (0, 1.1, 0))


@piece(far=250)
def pr_tower_lamp(m):
    """Lamp tower on wheels, 7.5 m: six floodlights that look down at +Z."""
    m.box("yellow", (1.3, 0.7, 1.3), (0, 0.65, 0), bevel=0.05)
    m.box("steel_dark", (1.0, 0.4, 0.01), (0, 0.65, 0.652), bevel=0)
    for sx in (-1, 1):
        for sz in (-1, 1):
            m.beam("steel_dark", (sx * 0.5, 0.35, sz * 0.5), (sx * 0.8, 0.12, sz * 0.8), 0.08)
            m.cyl("rubber", 0.14, 0.14, (sx * 0.8, 0, sz * 0.8), seg=12)
    for y, h, w in ((1.0, 2.6, 0.2), (3.4, 2.4, 0.15), (5.6, 1.6, 0.1)):
        m.box("steel", (w, h, w), (0, y + h / 2, 0), bevel=0.01)
        m.box("steel_dark", (w + 0.05, 0.1, w + 0.05), (0, y + h - 0.05, 0), bevel=0)
    for y in (6.7, 7.25):
        m.box("steel_dark", (1.9, 0.07, 0.07), (0, y, 0), bevel=0)
        for x in (-0.7, 0, 0.7):
            m.box("steel_dark", (0.56, 0.36, 0.16), (x, y, 0.1), rx(28), bevel=0.02)
            m.box("lamp_cool", (0.48, 0.28, 0.01), np.array([x, y, 0.1]) + rx(28) @ np.array([0, 0, 0.084]), rx(28), bevel=0)
    m.collide((1.7, 1.0, 1.7), (0, 0.5, 0)).collide((0.24, 6.4, 0.24), (0, 4.2, 0))


@piece(far=140)
def pr_hose_coil(m):
    """A thick fuel hose laid in a coil on the floor, its coupling on top."""
    a = np.linspace(0, 2 * math.pi + 0.3, 22)  # the ends of a turn lie in one another
    for k, r in enumerate((0.72, 0.7, 0.73)):
        m.tube("rubber", np.column_stack([r * np.cos(a), 0 * a + 0.09 + 0.165 * k, r * np.sin(a)]), 0.09, 8, caps=False)
    m.tube("rubber", smooth_path([(0.72, 0.43, 0), (0.62, 0.52, 0.4), (0.2, 0.55, 0.66), (-0.2, 0.56, 0.68)], 4), 0.09, 8)
    m.rod("steel_bright", (-0.14, 0.56, 0.68), (-0.5, 0.56, 0.62), 0.13, seg=12)
    m.collide((1.5, 0.55, 1.5), (0, 0.275, 0))


# ---- the room ----------------------------------------------------------------
# What stands at the foot of each side wall, bay by bay from the ship door. Each word is a piece of wall, bl_foot_<word>
FEET = {-1: "pipes roller plain room plain doors plain pipes room doors room roller plain plain doors room".split(),
        1: "pipes doors plain plain room pipes roller plain doors plain room pipes plain roller plain room".split()}
NAMES = {(-1, 5): ("PAINT STORE", "FIRST AID"), (-1, 9): ("PUMP ROOM", "TOOL ROOM"), (-1, 14): ("WASH ROOM", "CREW ROOM"),
         (1, 1): ("DOOR CONTROL", "FIRE STORE"), (1, 8): ("FIRST AID", "TOOL ROOM")}
STRIPS = ("doors", "windows", "kit", "doors", "windows", "windows", "kit")


def on_wall(s, z, y=0.0, d=0.0):
    """A point `d` out from side wall `s`."""
    return s * (X - d), y, z


def room(p, g):
    m, b = Mesh(), B
    m.slab("floor_polished", -X, X, -0.4, 0, -Z, Z, bevel=0)
    m.slab("steel_dark", -X, X, H, H + 0.1, -Z, Z, bevel=0)
    for s in (-1, 1):
        m.slab("steel_dark", *sorted((s * X, s * (X + 0.1))), FOOT, H, -Z, Z, bevel=0)
        for i, kind in enumerate(FEET[s]):  # the wall behind has holes where work rooms go back into it
            z0, z1 = mid(i) - STEP / 2, mid(i) + STEP / 2
            if kind != "room":
                m.slab("steel_dark", *sorted((s * X, s * (X + 0.1))), 0, FOOT, z0, z1, bevel=0)
                continue
            a, c = mid(i) + ROOM_W[0], mid(i) + ROOM_W[1]
            for u, v, y0, y1 in ((z0, a, 0, FOOT), (c, z1, 0, FOOT), (a, c, 0, ROOM_W[2]), (a, c, ROOM_W[3], FOOT)):
                m.slab("steel_dark", *sorted((s * X, s * (X + 0.1))), y0, y1, u, v, bevel=0)
        m.slab("steel_dark", *sorted((s * 0.75, s * X)), 0, H, Z, Z + 0.1, bevel=0)
        m.slab("steel_dark", *sorted((s * b.door_w, s * X)), 0, H, -Z - 0.1, -Z, bevel=0)
    m.slab("steel_dark", -0.75, 0.75, concourse.DOOR_H, H, Z, Z + 0.1, bevel=0)
    m.slab("steel_dark", -b.door_w, b.door_w, b.door_h, H, -Z - 0.1, -Z, bevel=0)
    p.own_mesh("shell", m, indoors=True)
    for s in (-1, 1):  # behind the pocket that the leaves slide into, past the end of the side wall
        p.collide((b.jamb + 0.5 - X - b.wall, H, 0.3), (s * (b.jamb + 0.5 + X + b.wall) / 2, H / 2, -Z - 0.15))
    def tone(y=10.0, band=False):
        """Plates differ a little, and grow darker with height, as they would above the lamps. `band` is the blue stripe along the room."""
        t = (0.76 if g.random() < 0.1 else 0.9 + 0.1 * g.random()) * (1 - 0.35 * max(0.0, y - 20) / 32)
        return (0.34 * t, 0.43 * t, 0.53 * t) if band else t
    W, sides = WALLS.pieces, {(s, k): Mesh() for s in (-1, 1) for k in (0, 1)}
    for s in (-1, 1):
        a = -90 * s
        for i in range(BAYS + 1):
            p.put("bl_rib", on_wall(s, np.clip(-Z + STEP * i, -Z + RIB_W / 2 + 0.07, Z - RIB_W / 2 - 0.07)), a)
        for i in range(BAYS):
            z = mid(i)
            q = sides[s, i // 8]
            q.merge(W[f"bl_foot_{FEET[s][i]}"], on_wall(s, z), ry(a))
            for k, y in enumerate(WALKS):
                q.merge(W["bl_walk"], on_wall(s, z, y), ry(a))
                q.merge(W[f"bl_strip_{STRIPS[(i * 3 + 2 * k + (s > 0)) % len(STRIPS)]}"], on_wall(s, z, y), ry(a))
            if i in (3, 12):
                q.merge(W["bl_rung"], on_wall(s, z - s * 6.0, WALKS[0]), ry(a))
            for y0, y1 in ((WALKS[0] + STRIP + 0.1, WALKS[1]), (WALKS[1] + STRIP + 0.1, H - 1.0)):
                n = round((y1 - y0) / 4.2)
                h = (y1 - y0) / n
                for j in range(n):
                    for u in (-3.2, 3.2):
                        vent = g.random() < 0.06
                        p.put("bl_plate_vent" if vent else "bl_plate", on_wall(s, z + u, y0 + h * (j + 0.5)), a, (1, h / 4.2, 1), tone(y0 + h * j, y0 < 15 and j == n - 1))
        for y in WALKS:
            p.collide((WALK_D, 0.3, 2 * Z), on_wall(s, 0, y - 0.15, WALK_D / 2))
            p.collide((0.14, 1.2, 2 * Z), on_wall(s, 0, y + 0.6, WALK_D))
    for (s, k), q in sides.items():
        p.own_mesh(f"side_{'left' if s < 0 else 'right'}_{'front' if k == 0 else 'back'}", q, indoors=True)
    ends(p, tone)


BACK = (-29.5, -18.0, -6.5, 6.5, 18.0, 29.5)  # ribs of the back wall


def ends(p, tone):
    """The back wall round the lift, and the front wall round the ship door with its great yellow frame."""
    b, m = B, Mesh()
    for x in BACK:
        p.put("bl_rib_hung", (x, 0, Z), 180)
    edges = [-X + RIB_D, *BACK, X - RIB_D]
    for k, (x0, x1) in enumerate(zip(edges, edges[1:])):
        lo, hi = x0 + (RIB_W / 2 if k else 0), x1 - (RIB_W / 2 if k < 6 else 0)
        n = 1 if hi - lo < 7 else 2
        w = (hi - lo) / n
        for c in range(n):
            x = lo + w * (c + 0.5)
            for j in range(11):
                y = 4.4 + 4.3 * (j + 0.5)
                if k == 3 and j in (1, 2):
                    continue
                p.put("bl_plate", (x, y, Z), 180, (w / 6.4, 4.3 / 4.2, 1), tone(y, j == 2))
        # foot, from the floor to 4.4 m: panels a person can measure against
        spans = [(lo, hi)] if k != 3 else [(lo, -1.5), (1.5, hi)]
        for a, c in spans:
            q = round((c - a) / 1.6)
            for i in range(q):
                m.slab("hangar_panel", a + (c - a) * i / q + 0.012, a + (c - a) * (i + 1) / q - 0.012, 0, 4.3, Z - 0.03, Z, bevel=0, color=(0.97, 1.0, 0.93)[i % 3])
            m.slab("blue_grey", a, c, 0, 1.0, Z - 0.036, Z, bevel=0, color=0.95)
            m.slab("yellow", a, c, 1.0, 1.06, Z - 0.037, Z, bevel=0, color=0.9)
            m.slab("rubber", a, c, 0.45, 0.62, Z - 0.055, Z, bevel=0.006)
            m.slab("rubber", a, c, -0.01, 0.16, Z - 0.045, Z, bevel=0)
            m.slab("wall_panel_dark", a, c, 4.28, 4.5, Z - 0.2, Z, bevel=0.02)
    # the lift: a deep porch round its frame, with lamps
    m.slab("hangar_panel", -1.5, -0.87, 0, 4.3, Z - 0.012, Z, bevel=0)
    m.slab("hangar_panel", 0.87, 1.5, 0, 4.3, Z - 0.012, Z, bevel=0)
    m.slab("hangar_panel", -0.87, 0.87, 2.3, 4.3, Z - 0.012, Z, bevel=0)
    for s in (-1, 1):
        m.slab("yellow", *sorted((s * 1.5, s * 1.9)), 0, 3.5, Z - 0.26, Z, bevel=0.03)
        m.slab("lamp_cool", *sorted((s * 1.49, s * 1.5)), 0.5, 3.1, Z - 0.2, Z - 0.1, bevel=0, color=0.5)
    m.slab("yellow", -1.9, 1.9, 3.5, 3.9, Z - 0.7, Z, bevel=0.03)
    for x in (-0.8, 0, 0.8):
        m.slab("lamp_cool", x - 0.3, x + 0.3, 3.485, 3.5, Z - 0.5, Z - 0.3, bevel=0)
    for k in range(9):
        m.box("black", (0.22, 0.14, 0.01), (-1.6 + 0.4 * k, 3.7, Z - 0.703), rz(40), bevel=0)
    # the dock office over the lift: a glazed box standing out from the wall
    o = Mesh()
    warm(o, -5.2, 5.2, 9.6, 12.0, 0.55, 8, 77)
    o.slab("wall_panel", -5.9, 5.9, 8.75, 9.45, 0, 0.9, bevel=0.06)
    o.slab("wall_panel", -5.9, 5.9, 12.2, 12.9, 0, 0.9, bevel=0.06)
    o.slab("wall_panel", -5.9, -5.35, 9.45, 12.2, 0, 0.8, bevel=0.03)
    o.slab("wall_panel", 5.35, 5.9, 9.45, 12.2, 0, 0.8, bevel=0.03)
    o.slab("steel_dark", -5.35, 5.35, 9.4, 12.25, 0, 0.56, bevel=0)
    for x in (-4, 0, 4):
        o.beam("wall_panel_dark", (x, 7.7, 0.1), (x, 8.8, 0.75), 0.16)
    o.text("black", "DOCK OFFICE", 0.42, (0, 8.9, 0.9), depth=0.006, track=0.1)
    o.text("steel_dark", "HANGAR", 2.2, (0, 14.1, 0.125), depth=0.02, track=0.06)
    sheet(o, 11.8, 4.4, 0, 15.2, ribs=0)
    m.merge(o, (0, 0, Z), ry(180))
    for s in (-1, 1):  # a door and a window each side, clear of the ribs
        q = Mesh()
        crew_door(q, 0, 0.03, "teal")
        warm(q, -4.9, -1.9, 1.35, 2.45, 0.02, 3, 50 + s)
        q.text("steel_dark", "WAITING ROOM" if s < 0 else "WASH ROOM", 0.16, (0, 2.68, 0.03), depth=0.006)
        m.merge(q, (10.0 if s > 0 else -14.5, 0, Z), ry(180))
    bp.numbered(p, b, False, "steel_dark", "{}", 9.0, (0, 20.5, Z - 0.19), ry(180), 0.02)
    # front wall: plates above the door and beside it, then the frame over them
    f, w, h = -Z, b.door_w, b.door_h
    for s in (-1, 1):
        for j in range(12):
            y = 4.2 * (j + 0.5) + 0.3
            if y + 2.1 < H:
                p.put("bl_plate", (s * (w + 1.5 + 1.0), y, f), 0, (2.0 / 6.4, 1, 1), tone(y))
        m.slab("yellow", *sorted((s * w, s * (w + 1.5))), 0, h + 2.3, f - 0.45, f + 0.7, bevel=0.05)
        m.slab("steel_dark", *sorted((s * (w + 1.5), s * (w + 1.68))), 0, h + 2.3, f, f + 0.45, bevel=0.02)
        p.collide((1.5, h + 2.3, 1.15), (s * (w + 0.75), (h + 2.3) / 2, f + 0.125))
        for k in range(22):  # warning stripes all the way up
            y = 0.5 + 2.05 * k
            m.prism("black", [(-0.74, -y), (-0.74, -y - 0.55), (0.74, -y - 1.25), (0.74, -y - 0.7)], 0.002, (s * (w + 0.75), 0, f + 0.701), rx(90), bottom=False)
        for y in (3.0, 11.0, 23.0, 35.0, 44.0):  # turning lamps
            m.box("steel_dark", (0.34, 0.14, 0.34), (s * (w + 1.59), y, f + 0.62), bevel=0.02)
            m.cyl("lamp_amber", 0.13, 0.26, (s * (w + 1.59), y + 0.07, f + 0.62), seg=12)
        m.slab("steel_dark", *sorted((s * (w + 0.35), s * (w + 1.15))), 2.3, 3.7, f + 0.7, f + 0.76, bevel=0.02)
        for k, t in enumerate(("DOOR", "MOVES", "KEEP BACK")):
            m.text("sign_amber", t, (0.24, 0.24, 0.15)[k], (s * (w + 0.75), 3.3 - 0.36 * k, f + 0.761), depth=0.0)
    m.slab("yellow", -w, w, h, h + 2.3, f - 0.45, f + 0.7, bevel=0.05)
    m.slab("black", -7.5, 7.5, h + 0.25, h + 2.05, f + 0.7, f + 0.78, bevel=0.02)
    bp.numbered(p, b, False, "sign_amber", b.say, 1.25, (0, h + 0.52, f + 0.782), depth=0.0, track=0.08)
    for s in (-1, 1):
        m.text("black", "KEEP CLEAR OF DOOR SWEEP", 0.8, (s * 15.4, h + 0.75, f + 0.703), depth=0.0, track=0.06)
        for k in range(6):
            m.box("black", (0.5, 2.0, 0.006), (s * (24.4 + 1.1 * k), h + 1.15, f + 0.702), rz(35 * s), bevel=0)
    for k in range(10):
        p.put("bl_plate_band", (-32.4 + 7.2 * k, H - 1.5, f), 0, (7.2 / 6.4, 1, 1), tone())
    # the rails the leaves run on
    for i in range(b.leaves):
        z = f - 0.65 - 0.5 * i
        m.slab("steel_dark", -b.jamb, b.jamb, 0.0135, 0.0175, z - 0.14, z + 0.14, bevel=0)
    m.slab("steel", -b.jamb, b.jamb, -0.05, 0.0135, b.front, f, bevel=0)
    top_y, j = H + 0.55, b.jamb - 0.01  # inside of the pocket, so that the room is shut without the hull round it
    for s in (-1, 1):
        m.slab("steel_dark", *sorted((s * (w + 0.02), s * b.jamb)), 0, top_y, f - 0.3, f - 0.1, bevel=0)
        m.slab("steel_dark", *sorted((s * (j - 0.02), s * j)), 0, top_y, b.front + 0.3, f - 0.1, bevel=0)
        m.slab("steel_dark", *sorted((s * (w + 0.01), s * j)), 0, top_y, b.front + 0.31, b.front + 0.33, bevel=0)
    m.slab("steel_dark", -w - 0.05, w + 0.05, h + 0.01, top_y, b.front + 0.31, b.front + 0.33, bevel=0)
    m.slab("steel_dark", -j, j, top_y - 0.02, top_y, b.front + 0.3, f - 0.05, bevel=0)
    m.slab("steel_dark", -w - 0.05, w + 0.05, H, top_y, f - 0.15, f - 0.1, bevel=0)
    p.own_mesh("ends", m, indoors=True)


def roof(p):
    """Girders on every pair of ribs, purlins between them, rows of lamps, the crane on its rails, ducts and pipes."""
    r = Mesh()
    for i in range(BAYS + 1):
        p.put("bl_truss", (0, H - 0.12, np.clip(-Z + STEP * i, -Z + 0.75, Z - 0.75)))
    for k in range(13):
        x = -X + 3 + 5.5 * k
        r.slab("steel_dark", x - 0.1, x + 0.1, H - 0.5, H, -Z, Z, bevel=0)
        for i in range(BAYS):  # roof sheets between
            if k < 12:
                r.slab("wall_panel_dark", x + 0.2, x + 5.3, H - 0.1, H, mid(i) - 6.9, mid(i) + 6.9, bevel=0, skip="+y", color=0.72 if (i * 5 + k * 3) % 7 else 0.6)
    for s in (-1, 1):
        for i in range(0, BAYS, 2):  # wind bracing
            r.beam("steel_dark", (s * 35, H - 2.1, mid(i) - 7), (s * 18, H - 2.1, mid(i) + 7), 0.14)
            r.beam("steel_dark", (s * 18, H - 2.1, mid(i) - 7), (s * 35, H - 2.1, mid(i) + 7), 0.14)
    for x in (-27.5, -16.5, -5.5, 5.5, 16.5, 27.5):
        for i in range(2 * BAYS):
            p.put("bl_lamp", (x, H - 1.25, -Z + 3.5 + 7 * i))
    # crane: rails on the ribs' brackets, two box girders, a trolley with its hook wound up, a cab to drive it from
    for s in (-1, 1):
        x = s * (X - 2.4)
        r.slab("yellow", x - 0.3, x + 0.3, RAIL_Y - 1.3, RAIL_Y - 1.16, -Z, Z, bevel=0)
        r.slab("yellow", x - 0.05, x + 0.05, RAIL_Y - 1.16, RAIL_Y - 0.2, -Z, Z, bevel=0)
        r.slab("yellow", x - 0.25, x + 0.25, RAIL_Y - 0.22, RAIL_Y - 0.1, -Z, Z, bevel=0)
        r.slab("steel", x - 0.06, x + 0.06, RAIL_Y - 0.1, RAIL_Y, -Z, Z, bevel=0)
        for z in np.arange(-Z + STEP / 4, Z, STEP / 2):
            r.slab("yellow", x - 0.22, x + 0.22, RAIL_Y - 1.16, RAIL_Y - 0.2, z - 0.03, z + 0.03, bevel=0)
    c, zc = Mesh(), 49.0
    for s in (-1, 1):
        for e in (-1.6, 1.6):
            c.rod("steel_dark", (s * (X - 2.5), 0.35, 2.2 * e), (s * (X - 2.3), 0.35, 2.2 * e), 0.35, seg=18, caps=True)
        c.box("yellow", (0.8, 0.8, 8.6), (s * (X - 2.4), 0.75, 0), bevel=0.05)
        c.box("steel_dark", (0.5, 0.5, 0.3), (s * (X - 2.4), 0.75, 4.4), bevel=0.04)
        c.box("steel_dark", (0.5, 0.5, 0.3), (s * (X - 2.4), 0.75, -4.4), bevel=0.04)
    for z in (-1.9, 1.9):
        c.box("yellow", (2 * X - 4.6, 1.9, 0.9), (0, 1.3, z), bevel=0)
        for y in (0.33, 2.27):
            c.box("yellow", (2 * X - 4.6, 0.1, 1.2), (0, y, z), bevel=0.02)
        for k in range(33):
            for t in (-1, 1):
                c.box("yellow", (0.07, 1.84, 0.1), (-32 + 2 * k, 1.3, z + t * 0.49), bevel=0)
        t = np.sign(z)
        c.box("grating", (2 * X - 6, 0.03, 0.9), (0, 0.55, z + t * 1.05), bevel=0)  # a walk along each girder
        for k in range(23):
            c.rod("steel_dark", (-33 + 3 * k, 0.5, z + t * 1.5), (-33 + 3 * k, 1.65, z + t * 1.5), 0.025, seg=5)
        for y in (1.1, 1.62):
            c.rod("steel_dark", (-33, y, z + t * 1.5), (33, y, z + t * 1.5), 0.025, seg=5)
        for x in (-20, 0.0, 20):
            c.text("black", "SAFE LOAD 200 T", 1.0, (x, 0.8, z + t * 0.453), ry(90 - 90 * t), 0.0, track=0.05)
    for k in range(-2, 3):
        c.box("yellow", (0.4, 0.5, 3.0), (16 * k, 0.6, 0), bevel=0)
    c.box("yellow", (3.4, 0.5, 5.4), (9, 2.55, 0), bevel=0.05)  # trolley
    c.box("wall_panel_dark", (1.4, 0.5, 1.5), (9.8, 2.9, -1.2), bevel=0.05)
    c.rod("steel_dark", (7.8, 2.0, 0), (10.2, 2.0, 0), 0.5, seg=20, caps=True)
    for dx in (-0.5, -0.2, 0.2, 0.5):
        c.rod("steel_dark", (9 + dx, 2.0, 0), (9 + dx, -0.7, 0), 0.03, seg=5)
    c.box("yellow", (1.4, 0.9, 0.6), (9, -0.75, 0), bevel=0.08)
    c.text("black", "200 T", 0.3, (9, -0.9, 0.3), depth=0.002)
    c.rod("steel_dark", (9, -1.5, 0), (9, -1.1, 0), 0.12, seg=10)
    a = np.linspace(-0.6, 3.7, 14)
    c.tube("steel_dark", np.column_stack([9 + 0.34 * np.cos(a), -1.75 + 0.34 * np.sin(a), 0 * a]), 0.09, seg=8)
    c.box("yellow", (1.9, 0.14, 2.4), (-31.9, 0.0, 0), bevel=0.02)  # cab, hung from the girders beside the wall
    c.box("yellow", (1.9, 0.9, 2.4), (-31.9, -1.9, 0), bevel=0.04)
    for sx in (-1, 1):
        for z in (-1.13, 1.13):
            c.box("yellow", (0.12, 1.5, 0.12), (-31.9 + sx * 0.88, -0.75, z), bevel=0)
    c.box("window_warm", (1.7, 1.4, 2.2), (-31.9, -0.75, 0), bevel=0, color=0.5)
    for z in (-1.0, 1.0):
        c.box("yellow", (0.2, 0.5, 0.2), (-31.9, 0.22, z * 1.0), bevel=0)
        c.beam("yellow", (-31.9, 0.1, z), (-31.9, 0.5, z * 1.9), 0.2)
    r.merge(c, (0, RAIL_Y, zc))
    # ducts and pipes along both walls, held by the ribs, from end wall to end wall
    for s in (-1, 1):
        for y, rr, mat in ((39.5, 0.85, "steel_bright"), (30.6, 0.3, "red"), (31.4, 0.24, "steel"), (32.05, 0.24, "blue_grey")):
            d = RIB_D + rr + 0.15
            r.rod(mat, on_wall(s, -Z, y, d), on_wall(s, Z, y, d), rr, seg=24 if rr > 0.5 else 12, caps=False)
            for i in range(BAYS + 1):
                z = np.clip(-Z + STEP * i, -Z + 0.6, Z - 0.6)
                r.box("steel_dark", (rr + 0.3, 0.14, 0.3), on_wall(s, z, y - rr - 0.04, RIB_D + (rr + 0.3) / 2), bevel=0)
                r.box("steel_dark", (rr + 0.2, rr * 0.9, 0.1), on_wall(s, z, y - rr * 0.5, RIB_D + (rr + 0.2) / 2), bevel=0)
            for z in (-Z, Z):
                r.rod("steel_dark", on_wall(s, z - 0.2, y, d), on_wall(s, z + 0.2, y, d), rr + 0.12, seg=24 if rr > 0.5 else 12)
        for i in range(BAYS):
            for u in (-3.5, 3.5):
                r.rod("steel", on_wall(s, mid(i) + u - 0.05, 39.5, RIB_D + 1.0), on_wall(s, mid(i) + u + 0.05, 39.5, RIB_D + 1.0), 0.9, seg=16)
            q = Mesh()  # air comes out here
            q.box("steel_bright", (1.1, 0.7, 0.9), (0, -0.95, 0), bevel=0.03)
            q.box("steel_dark", (1.24, 0.1, 1.04), (0, -1.3, 0), bevel=0.02)
            for k in range(4):
                q.box("black", (1.0, 0.02, 0.12), (0, -1.356, -0.33 + 0.22 * k), bevel=0)
            r.merge(q, on_wall(s, mid(i), 39.5, RIB_D + 1.0), ry(90))
    p.own_mesh("roof", r)


def markings(p):
    b, m, w = B, Mesh(), Mesh()
    flat = rx(-90)
    line = lambda x0, x1, z0, z1, mat="yellow", c=0.9, y=0.001: m.slab(mat, x0, x1, y, y + 0.005, z0, z1, bevel=0, color=c)
    for k in (1, 2, 4, 5):  # joints in the floor
        line(-X + 12 * k - 0.03, -X + 12 * k + 0.03, -Z, Z, "rubber", 1.0, -0.002)
    for i in range(1, BAYS):
        line(-X, X, -Z + STEP * i - 0.03, -Z + STEP * i + 0.03, "rubber", 1.0, -0.002)
    line(-0.3, 0.3, -109, 98)  # lead-in line, edged in black, and how far each mark is from the door
    for s in (-1, 1):
        line(*sorted((s * 0.3, s * 0.42)), -109, 98, "black", 1.0)
        line(*sorted((s * 29.0, s * 29.2)), -105, 105)
        line(*sorted((s * 30.55, s * 30.67)), -108, 109, "paint_white", 0.8)
        for z in np.arange(-98, 100, 28.0):
            m.text("paint_white", "WALKWAY", 0.5, (s * 29.88, 0.0068, z), ry(90 * s) @ flat, 0.0, color=0.8)
    line(-29.2, 29.2, 105, 105.2)
    line(-29.2, 29.2, -105.2, -105)
    for k in range(1, 21):
        z = -Z + 10 * k
        big = k % 2 == 0
        line(-3.2 if big else -1.8, 3.2 if big else 1.8, z - 0.1, z + 0.1)
        if big:
            for s in (-1, 1):
                m.text("yellow", f"{10 * k} M", 1.5, (s * 6.2, 0.0068, z + 0.75), flat, 0.0, color=0.9)
                line(*sorted((s * 24, s * 29)), z - 0.1, z + 0.1)
    for i in range(36):
        x = -35 + 2 * i
        m.prism("yellow" if i % 2 else "black", [(x - 1, -Z + 0.9), (x + 1, -Z + 0.9), (x + 0.2, -Z + 2.5), (x - 1.8, -Z + 2.5)] if 0 < i < 35 else [(x - 1, -Z + 0.9), (x + 1 - 0.0, -Z + 0.9), (x + 0.2 if i else x + 0.2, -Z + 2.5), (x - 1, -Z + 2.5)], 0.006, (0, 0.001, 0), bottom=False)
    for x in (-17, 17):
        m.text("yellow", "KEEP CLEAR OF DOOR SWEEP", 1.5, (x, 0.0068, -Z + 4.9), ry(180) @ flat, 0.0, color=0.9)
    # a green way for feet from the lift to the ship desk
    for x0, x1, z0, z1 in ((-0.35, 0.35, 106.3, 108.0), (-30.2, 0.35, 106.0, 106.3), (-30.2, -29.9, 30.15, 106.0), (-31.2, -29.9, 29.85, 30.15)):
        line(x0, x1, z0, z1, "sign_green", 1.1, 0.0035)
    for x, z, a in ((-5, 107.0, 180), (-20, 105.87, 180)):
        m.text("paint_white", "SHIP DESK THIS WAY", 0.55, (x, 0.0068, z), ry(0) @ flat, 0.0, color=0.8)
    for x0, x1, z0, z1 in ((-34.0, -30.9, 27.9, 28.02), (-34.0, -30.9, 31.98, 32.1), (-34.12, -34.0, 27.9, 32.1)):
        line(x0, x1, z0, z1)
    m.text("yellow", "SHIP DESK", 0.5, (-31.4, 0.0068, 33.0), ry(90) @ flat, 0.0, color=0.9)
    bp.freight(m, -20.0, 108.5, 10.0, 2.2, 0.2, 1.8)
    # covers over the services under the floor, level with it, and rings to tie ships down to
    for s in (-1, 1):
        for k, z in enumerate(np.arange(-84, 85, 28.0)):
            x = s * 20
            m.slab("steel", x - 1.3, x + 1.3, 0.0, 0.006, z - 0.9, z + 0.9, bevel=0)
            m.slab("steel_dark", x - 0.02, x + 0.02, 0.006, 0.007, z - 0.9, z + 0.9, bevel=0)
            m.text("yellow", ("POWER", "AIR", "FUEL", "WATER")[(k + (s > 0)) % 4], 0.36, (x, 0.0068, z + 1.5), flat, 0.0, color=0.9)
            for u in (-10.5, 10.5):
                m.cyl("steel_dark", 0.3, 0.007, (s * 12, 0, z + u), seg=16)
                m.box("steel_bright", (0.34, 0.006, 0.05), (s * 12, 0.009, z + u), bevel=0)
        m.slab("steel_dark", *sorted((s * 27.4, s * 27.9)), 0, 0.005, -106, 106, bevel=0)  # drain
        for z in np.arange(-105, 106, 2.0):
            m.slab("black", *sorted((s * 27.48, s * 27.82)), 0.005, 0.006, z, z + 1.7, bevel=0)
    bp.numbered(p, b, False, "yellow", "{}", 2.4, (0, 0.0068, b.z - 2.8), flat, 0.005)
    # lettering on the walls and a letter on every rib
    for (s, i), names in NAMES.items():
        for x, t in zip((-4, 4), names):
            w.text("steel_dark", t, 0.2, on_wall(s, mid(i) + x * s, 2.72, 0.034), ry(-90 * s), 0.0)
    for s in (-1, 1):
        for i in range(1, BAYS):
            x, z = on_wall(s, -Z + STEP * i, 0, RIB_D + 0.02)[::2]
            w.box("black", (0.04, 1.3, 1.0), (x, 4.1, z), bevel=0.01)
            w.text("sign_ink", "ABCDEFGHJKLMNPR"[i - 1], 0.85, (x - s * 0.021, 3.68, z), ry(-90 * s), 0.0)
        for i, kind in enumerate(FEET[s]):
            if kind == "roller":
                w.text("paint_white", "STORE", 0.9, on_wall(s, mid(i) + s * (-1.3), 2.0, 0.1605), ry(-90 * s), 0.0)
            if kind == "room":
                w.text("steel_dark", "WORK ROOM" if (s, i) != (-1, 10) else "DOCK OFFICE", 0.24, on_wall(s, mid(i), 2.95, 0.034), ry(-90 * s), 0.0)
    p.own_mesh("markings", m, indoors=True, shadow=False)
    p.own_mesh("words", w, shadow=False)


def worn(p):
    """What work leaves on a floor: oil under where ships stand, wheel marks along the sides, paint knocked off the lines."""
    m, g = Mesh(), np.random.default_rng(25)

    def blot(mat, x, z, r, y, n=16, rough=0.16):
        a = np.arange(n) * 2 * math.pi / n
        ph = g.random(3) * 6.28
        q = r * (1 + rough * np.sin(2 * a + ph[0]) + rough * 0.7 * np.sin(3 * a + ph[1]) + rough * 0.4 * np.sin(5 * a + ph[2]))
        P = np.vstack([np.column_stack([x + q * np.cos(a) * 1.25, 0 * a + y, z + q * np.sin(a)]), [[x, y, z]]])
        m.add(mat, P, np.tile([0, 1.0, 0], (n + 1, 1)), P[:, [0, 2]], [(k, (k + 1) % n, n) for k in range(n)])

    for _ in range(46):
        x, z, r = g.uniform(-25, 25), g.uniform(-98, 98), 0.4 + 1.6 * g.random() ** 2
        for k in range(3):
            blot("stain", x, z, r * (1 - 0.24 * k), 0.0072 + 0.0003 * k)
        for _ in range(3):
            a, d = 6.28 * g.random(), r * (1.3 + 0.8 * g.random())
            blot("stain", x + d * math.cos(a), z + d * math.sin(a), 0.04 + 0.08 * g.random(), 0.0072, 8)

    def track(path, w):
        c = np.asarray(smooth_path(path, 12), float)
        t = np.gradient(c, axis=0)
        s = np.column_stack([-t[:, 2], 0 * t[:, 0], t[:, 0]]) / np.linalg.norm(t, axis=1)[:, None]
        on = np.sin(np.arange(len(c)) * 0.3 + 6.28 * g.random()) + 0.9 * g.random(len(c)) > -0.1
        for k in np.flatnonzero(on[:-1]):
            q = np.array([c[k] - s[k] * w / 2, c[k] + s[k] * w / 2, c[k + 1] + s[k + 1] * w / 2, c[k + 1] - s[k + 1] * w / 2])
            q[:, 1] = 0.0082
            m.add("stain", q, np.tile([0, 1.0, 0], (4, 1)), q[:, [0, 2]], [(0, 1, 2), (0, 2, 3)])
    for x in (-9, -8, 8, 9, -0.9, 0.9):  # a great ship's wheels, and the tugs that pull carts
        track([(x, 0, -108), (x + 0.3, 0, -60), (x - 0.2, 0, -10), (x + 0.1, 0, 40), (x, 0, 88)], 0.7 if abs(x) > 1 else 0.45)
    for s in (-1, 1):
        for o in (0, 1.25):
            track([(s * (29.4 - o), 0, -100), (s * (28.2 - o), 0, -50), (s * (29.3 - o), 0, 0), (s * (28.4 - o), 0, 60), (s * (26 - o), 0, 100), (s * 10, 0, 104.5 - o), (0, 0, 103.5 - o)], 0.2)
    for s in (-1, 1):
        for z in np.arange(-104, 104, 2.4):
            if g.random() < 0.7:
                blot("paint_gone", s * (29.1 + 0.16 * (g.random() - 0.5)), z + g.random(), 0.03 + 0.1 * g.random() ** 2, 0.0066, 7, 0.3)
    for z in np.arange(-106, 96, 1.5):
        if g.random() < 0.7:
            blot("paint_gone", 0.5 * (g.random() - 0.5), z + g.random(), 0.05 + 0.13 * g.random() ** 2, 0.0066, 7, 0.3)
    p.own_mesh("worn_floor", m, solid=False, shadow=False, indoors=True)


BOX_PAINT = ("#C2622B", "#2F6A6C", "#4C6A86", "#D8D2C4", "#B8923A", "#8E3A2C")


def work(p):
    """Work areas along both sides, all between the walkway and the wall. `u` runs along the wall from a bay's middle, `d` out from it."""
    def put(name, s, i, u, d, yaw=0.0, y=0.0, tint=None):
        """Yaw 0 has its back to the wall."""
        p.put(name, (s * (X - d), y, mid(i) + u), yaw - 90 * s, tint=tint)

    def boxes(s, i, *stacks, d=1.55):
        """Containers along the wall: each stack is (u, how high, first colour)."""
        for u, high, c in stacks:
            for k in range(high):
                put("pr_container", s, i, u, d, 180 * ((c + k) % 2), 2.603 * k, BOX_PAINT[(c + 2 * k) % len(BOX_PAINT)])

    def crates(s, i, u, d, names, yaw=0):
        for k, n in enumerate(names.split()):
            put(f"pr_crate_{n}", s, i, u + 1.32 * (k // 2), d, yaw + 3 * (k % 3) - 2, 1.25 * (k % 2))

    # left side, where the ship desk is
    put("pr_bottle_rack", -1, 0, 4.2, 1.0)
    put("hg_hose_reel", -1, 0, 1.2, 2.9, 15)
    put("pr_hose_coil", -1, 0, -2.4, 3.2)
    put("pr_tug", -1, 1, 1.3, 3.9, 90)
    boxes(-1, 2, (-3.15, 2, 0), (3.15, 1, 3))
    crates(-1, 2, 1.9, 3.8, "green white orange")
    for u in (-5.6, -4.3):
        put("pr_locker", -1, 3, u, 0.29)
    put("pr_long_bench", -1, 3, 0.2, 3.4)
    put("pr_tool_cart_red", -1, 3, 3.2, 3.2, 20)
    put("hg_stand", -1, 4, -3.0, 3.3, 90)
    put("pr_gear_tyre", -1, 4, 3.3, 2.4, 90)
    put("pr_gear_tyre", -1, 4, 5.5, 2.4, 90)
    put("pr_tool_cart_teal", -1, 4, 2.0, 4.3, 95)
    put("pr_bench", -1, 5, 0, 0.5)
    put("pr_pallet_load", -1, 5, -0.9, 3.9, 4)
    put("pr_pallet_load", -1, 5, 0.9, 3.9, -3)
    boxes(-1, 6, (-3.15, 1, 4), (3.15, 2, 1))
    put("pr_tower_lamp", -1, 6, -1.0, 4.2)
    put("hg_engine", -1, 7, 2.3, 2.9, 90)
    put("pr_hose_coil", -1, 7, -4.3, 3.4)
    for u in (-5.6, -4.3):
        put("pr_locker", -1, 8, u, 0.29)
    put("pr_workbench_c", -1, 8, -0.4, 3.4, 180)
    put("pr_tool_cart_yellow", -1, 8, 2.6, 3.6, -15)
    crates(-1, 9, -1.3, 3.6, "teal white green")
    p.put("pr_trailer", (-31.9, 0, mid(11) + 3.4), 0)
    p.put("pr_crate_orange", (-31.9, 0.713, mid(11) + 2.6), 2)
    p.put("pr_crate_white", (-31.9, 0.713, mid(11) + 4.2), -3)
    boxes(-1, 12, (-3.15, 2, 2), (3.15, 2, 5))
    put("hg_stand", -1, 13, -2.6, 3.3, 90)
    put("pr_pallet_load", -1, 13, 3.0, 1.2, 2)
    put("pr_pallet_load", -1, 13, 4.5, 1.2, 0)
    for k, (u, d) in enumerate(((-0.4, 3.2), (0.3, 3.2), (0.0, 3.8))):
        put("pr_drum", -1, 14, u, d, 40 * k)
    put("pr_bench", -1, 15, -5.0, 0.5)
    # right side
    put("pr_bottle_rack", 1, 0, -4.0, 1.9)
    put("pr_hose_coil", 1, 0, -0.5, 3.4)
    put("pr_bench", 1, 1, 0, 0.5)
    boxes(1, 2, (-3.15, 2, 5), (3.15, 2, 4))
    put("hg_stand", 1, 3, -3.2, 3.3, 90)
    put("pr_gear_tyre", 1, 3, 3.4, 2.4, 90)
    crates(1, 3, 4.6, 4.4, "orange teal")
    put("pr_long_bench", 1, 4, -0.2, 3.4)
    put("pr_tool_cart_teal", 1, 4, 2.6, 3.4, 10)
    put("pr_hose_coil", 1, 5, -1.2, 3.2)
    put("pr_tower_lamp", 1, 5, 2.6, 3.6)
    p.put("pr_tug", (32.1, 0, mid(6) - 2.2 + 5.6), 0)
    boxes(1, 7, (-3.15, 1, 1), (3.15, 2, 0))
    crates(1, 7, -4.2, 3.9, "white green teal white")
    put("pr_pallet_load", 1, 8, -0.8, 3.7, 3)
    put("hg_stand", 1, 9, -2.6, 3.3, 90)
    put("pr_pallet_load", 1, 9, 3.4, 1.2)
    put("pr_pallet_load", 1, 9, 5.0, 1.2, 3)
    put("pr_long_bench", 1, 10, 0.2, 3.4)
    put("hg_worklight", 1, 10, -2.4, 3.9, 60)
    put("pr_bottle_rack", 1, 11, -2.6, 2.4)
    put("pr_hose_coil", 1, 11, 0.9, 3.4)
    boxes(1, 12, (-3.15, 2, 3), (3.15, 1, 2))
    put("pr_tower_lamp", 1, 12, 1.2, 4.3)
    p.put("pr_trailer", (31.9, 0, mid(13) + 3.9), 180)
    for k in (-1, 0, 1):
        p.put("pr_pallet_load", (31.9, 0.713, mid(13) + 3.9 + 1.25 * k), 90 + 2 * k)
    p.put("pr_container", (33.9, 0, mid(14) - 1.0), 90, tint=BOX_PAINT[4])
    put("pr_gear_tyre", 1, 14, 4.2, 2.4, 90)
    put("pr_bench", 1, 15, -5.0, 0.5)
    for s, i, u in ((-1, 0, -5.6), (-1, 4, 6.0), (-1, 7, 5.6), (-1, 13, 5.8), (1, 0, 4.5), (1, 5, 5.4), (1, 9, 5.9), (1, 3, 1.7), (1, 11, 4.2)):
        put("pr_cone", s, i, u, 4.8, 37 * u)
    # hoses, from the walls out to where a ship's belly is
    m = Mesh()
    for s, i in ((-1, 0), (-1, 7), (1, 5), (1, 11)):
        for k, (mat, r) in enumerate((("rubber", 0.07), ("plastic_orange", 0.05))):
            u = s * (-2.6 - 1.15 * k)  # the coupling of the second or third riser
            z = mid(i) + u
            m.tube(mat, smooth_path([on_wall(s, z, 0.68, 0.78), on_wall(s, z, 0.6, 1.1), on_wall(s, z + 0.1, 0.16, 1.5), on_wall(s, z + 0.2, r, 2.0), on_wall(s, z - 0.5, r, 5.0),
                                     (s * 27, r, z + 1.2 + k), (s * 21, r, z - 1 + 0.6 * k), (s * 14, r, z + 0.5 + k)], 6), r, 8)
            m.rod("steel_bright", (s * 14.1, r + 0.03, z + 0.5 + k), (s * 13.6, r + 0.03, z + 0.5 + k), r + 0.04, seg=12)
    p.own_mesh("hoses", m, solid=False)
    # crew. Someone is on each catwalk too: nothing says how big a wall is like a person on it
    dyes = ("#D8A24A", "#C9CDD0", "#5B5148", "#8FA6B8", "#B5602F", "#D8A24A", "#C9CDD0")
    for k, (stops, body) in enumerate((
            (((-31.3, 0, mid(3) + 1.6, 14, 90), (-29.9, 0, mid(3) + 4.0, 0, 0), (-29.9, 0, mid(5), 9, 90)), "m"),
            (((-31.2, 0, mid(7) + 5.4, 18, 90), (-29.8, 0, mid(8), 8, -90)), "f"),
            (((30.0, 0, mid(4), 12, -90), (29.9, 0, mid(8), 10, 90)), "m2"),
            (((30.0, 0, mid(11), 15, -90), (30.0, 0, mid(13), 12, 90)), "f2"),
            (((-33.4, WALKS[0], mid(6), 20, -90), (-33.4, WALKS[0], mid(9), 15, -90)), "m"),
            (((33.5, WALKS[1], mid(9), 25, 90), (33.5, WALKS[1], mid(6), 12, 90)), "f"),
            (((-12, 0, 107.8, 12, 0), (-4, 0, 107.8, 20, 0)), "f"))):
        p.resident(*stops, body=body, dye=dyes[k])


# ---- the ship door -----------------------------------------------------------
LIPS = 0.14  # how far each leaf reaches past the next one in, so that nothing shows between them


def leaf(k, w, h):
    """One of six, 10.3 x 46 m: two posts, a rail every 4.6 m, glass in some of the fields and ribbed plate in the rest. 1 to 3 are left."""
    m = Mesh()
    s, i = (-1, k - 1) if k < 4 else (1, k - 4)      # which side, and which from the middle
    half = B.leaf / 2
    inner = half - 0.03 if i == 0 else half + LIPS   # towards the middle
    lo, hi = (-half - 0.02, inner) if s < 0 else (-inner, half + 0.02)
    rows, post = 10, 0.5
    step = (h - 0.02) / rows
    for a, b in ((lo, lo + post), (hi - post, hi)):
        m.slab("steel", a, b, 0.03, h, -0.12, 0.12, bevel=0.02)
        m.slab("steel_dark", a + 0.17, b - 0.17, 0.1, h - 0.1, -0.135, 0.135, bevel=0)
    for r in range(rows + 1):
        t = 0.5 if r in (0, rows) else 0.34
        y = np.clip(step * r, 0.03 + t / 2, h - t / 2)
        m.slab("steel", lo + post, hi - post, y - t / 2, y + t / 2, -0.11, 0.11, bevel=0.015)
    a, b = lo + post, hi - post
    for r in range(rows):
        y0, y1 = step * r, step * (r + 1)
        if r in (1, 3, 4, 6, 7, 9):
            m.slab("glass", a, b, y0, y1, -0.025, 0.025, bevel=0)
            for q in (1, 2, 3):
                x = a + (b - a) * q / 4
                m.slab("steel_dark", x - 0.05, x + 0.05, y0, y1, -0.07, 0.07, bevel=0)
            m.slab("steel_dark", a, b, (y0 + y1) / 2 - 0.04, (y0 + y1) / 2 + 0.04, -0.06, 0.06, bevel=0)
        else:
            m.slab("wall_panel" if r else "yellow", a, b, y0, y1, -0.05, 0.05, bevel=0)
            for q in range(8):
                x = a + (b - a) * (q + 0.5) / 8
                m.slab("wall_panel_dark" if r else "yellow", x - 0.09, x + 0.09, y0 + 0.3, y1 - 0.3, -0.1, 0.1, bevel=0.01)
    for q in range(12):  # striped foot
        x = a + (b - a) * (q + 0.5) / 12
        if q % 2:
            for z in (-1, 1):
                m.box("black", ((b - a) / 12, 0.42, 0.006), (x, 0.29, z * 0.112), bevel=0)
    m.slab("rubber", lo, hi, -0.002, 0.05, -0.06, 0.06, bevel=0)  # seal on the sill
    edge = hi if s < 0 else lo  # the edge towards the middle
    if i == 0:
        m.slab("rubber", *sorted((edge, -s * half)), 0.02, h, -0.05, 0.05, bevel=0)
    t = s  # away from the middle
    if i > 0:  # a lip at the near edge reaches to the leaf on the next track in, and that leaf has one behind it
        m.slab("steel_dark", *sorted((edge, edge + t * 0.06)), 0.03, h, 0.1, 0.372, bevel=0)
    if i < B.leaves - 1:
        out = s * (half + 0.02)
        m.slab("steel_dark", *sorted((out, out - t * 0.06)), 0.03, h, -0.372, -0.1, bevel=0)
    m.box("black", (1.5, 1.5, 0.02), ((a + b) / 2, step * 2.5, 0.11), bevel=0.005)
    m.text("sign_ink", "ABC"[i] + ("L" if s < 0 else "R"), 0.75, ((a + b) / 2, step * 2.5 - 0.37, 0.121), depth=0.0)
    return m


# ---- the outside -------------------------------------------------------------
def frame(m, a, b, out, w=1.2, d=0.8):
    """A great frame on the hull, from a to b: like hullwork's, with its gussets further apart."""
    a, b, out = (np.asarray(v, float) for v in (a, b, out))
    L = np.linalg.norm(b - a)
    y, q = (b - a) / L, Mesh()
    q.box("hull_grey", (w * 0.4, L, d), (0, 0, d / 2), bevel=0, skip="-z+z")
    q.box("hull_grey", (w, L, 0.12), (0, 0, d), bevel=0)
    q.box("hull_dark", (w * 0.3, L, 0.02), (0, 0, d + 0.07), bevel=0, skip="-z")
    q.box("steel_dark", (w * 1.3, L, 0.06), (0, 0, 0.03), bevel=0, skip="-z")
    n = round(L / 4.5)
    for k in range(n):
        q.box("hull_grey", (w * 0.95, 0.08, d - 0.06), (0, L * ((k + 0.5) / n - 0.5), d / 2), bevel=0, skip="-z+z")
    m.merge(q, (a + b) / 2, np.column_stack([np.cross(y, out), y, out]), col=False)


def heat(m, at, rot, w, h):
    """A large heat panel: fins a hand thick between two header pipes."""
    q, n = Mesh(), int(w / 0.85)
    q.box("hull_dark", (w, h, 0.06), (0, 0, 0.03), bevel=0, skip="-z")
    for k in range(n):
        q.box("white", (0.1, h - 1.0, 0.42), (-w / 2 + 0.3 + (w - 0.6) * k / (n - 1), 0, 0.27), bevel=0, skip="-z-y+y")
    for s in (-1, 1):
        q.rod("steel", (-w / 2 - 0.12, s * (h / 2 - 0.36), 0.3), (w / 2 + 0.12, s * (h / 2 - 0.36), 0.3), 0.2, seg=8)
        for x in (-w * 0.36, w * 0.36):
            q.box("steel_dark", (0.24, 0.5, 0.3), (x, s * (h / 2 - 0.36), 0.15), bevel=0, skip="-z")
    m.merge(q, at, rot, col=False)


def pipes(m, at, rot, w, n=4, seed=0):
    """Pipes side by side from one box on the hull to another, on clamps."""
    q, g = Mesh(), np.random.default_rng(seed)
    H2 = 0.75 * n
    for k in range(n):
        r = 0.14 + 0.13 * g.random()
        q.rod(("steel", "hull_white", "blue_grey", "hull_orange")[(k + seed) % 4], (-w / 2, 0.75 * (k - (n - 1) / 2), 0.16 + r), (w / 2, 0.75 * (k - (n - 1) / 2), 0.16 + r), r, seg=8, caps=False)
    for s in (-1, 1):
        q.box("hull_grey", (0.6, H2 + 0.1, 0.8), (s * w / 2, 0, 0.38), bevel=0, skip="-z")
    for k in range(4):
        q.box("steel_dark", (0.16, H2, 0.3), (w * ((k + 0.5) / 4 - 0.5), 0, 0.15), bevel=0, skip="-z")
    m.merge(q, at, rot, col=False)


def vents(m, at, rot, w, h):
    """A louvred opening with a deep frame."""
    q, n = Mesh(), round(h / 0.42)
    q.box("black", (w, h, 0.02), (0, 0, 0.02), bevel=0, skip="-z-x+x-y+y")
    for s in (-1, 1):
        q.box("hull_white", (w + 0.6, 0.3, 0.32), (0, s * (h / 2 + 0.15), 0.16), bevel=0, skip="-z")
        q.box("hull_white", (0.3, h, 0.32), (s * (w / 2 + 0.15), 0, 0.16), bevel=0, skip="-z-y+y")
    for k in range(n):
        q.box("steel_dark", (w, 0.03, 0.34), (0, h * ((k + 0.5) / n - 0.5), 0.17), rx(38), bevel=0, skip="-x+x-z")
    m.merge(q, at, rot, col=False)


def cabinet(m, at, rot, w, h, d, label="", mat="hull_white"):
    """An equipment box on the hull, big enough to walk into."""
    q = Mesh()
    q.box(mat, (w, h, d), (0, 0, d / 2 + 0.05), bevel=0.06)
    q.box("hull_grey", (w * 0.8, h * 0.76, 0.03), (0, -h * 0.03, d + 0.065), bevel=0, skip="-z")
    q.box("steel", (0.08, 0.3, 0.06), (w * 0.32, 0, d + 0.1), bevel=0, skip="-z")
    q.box("steel_dark", (w * 0.5, 0.3, 0.3), (0, h / 2 + 0.1, 0.15), bevel=0)
    if label:
        q.box("hull_orange", (w * 0.5, 0.22, 0.02), (0, h * 0.24, d + 0.085), bevel=0, skip="-z")
    m.merge(q, at, rot, col=False)


def lit_row(m, at, rot, n, w=0.9, h=1.0, gap=0.4, seed=0):
    """A row of windows in one frame, cheaper than hullwork's: this hull has hundreds."""
    q, g = Mesh(), np.random.default_rng(seed)
    W = n * w + (n + 1) * gap
    q.box("hull_dark", (W + 0.4, h + 1.0, 0.06), (0, 0, 0.03), bevel=0, skip="-z")
    for s in (-1, 1):
        q.box("hull_white", (W, 0.3, 0.14), (0, s * (h / 2 + 0.15), 0.13), bevel=0, skip="-z")
    for k in range(n + 1):
        q.box("hull_white", (gap, h, 0.14), (-W / 2 + gap / 2 + (w + gap) * k, 0, 0.13), bevel=0, skip="-z+y-y")
    for k in range(n):
        x = -W / 2 + gap + w / 2 + (w + gap) * k
        q.box("window_warm" if g.random() < 0.68 else "glass_dark", (w, h, 0.01), (x, 0, 0.066), bevel=0, skip="-x+x-y+y-z")
    q.box("hull_dark", (W + 0.1, 0.06, 0.4), (0, h / 2 + 0.34, 0.22), rx(12), bevel=0, skip="-z")
    m.merge(q, at, rot, col=False)


def tank(m, at, rot, length, r=1.0, mat="hull_white"):
    """A round-ended tank lying along X in two cradles."""
    q, z = Mesh(), r + 0.25
    q.lathe(mat, [(0, 0), (r * 0.72, 0.2 * r), (r, r), (r, length - r), (r * 0.72, length - 0.2 * r), (0, length)], (-length / 2, 0, z), rz(-90), seg=12, crease=70)
    for x in (-length * 0.28, length * 0.28):
        q.box("steel_dark", (0.3, 1.7 * r, r), (x, 0, r / 2), bevel=0)
        q.rod("hull_orange", (x - 0.15, 0, z), (x + 0.15, 0, z), r + 0.03, seg=12)
    q.rod("steel", (length / 2 - 0.1, 0, z), (length / 2 + 0.6, 0, z), 0.12, seg=7)
    q.rod("steel", (length / 2 + 0.5, 0, 0), (length / 2 + 0.5, 0, z + 0.1), 0.12, seg=7)
    m.merge(q, at, rot, col=False)


def fan(m, at, rot, w=5.0):
    """A cooling unit: a low box with two round fans behind guards."""
    q = Mesh()
    q.box("hull_grey", (2 * w, w, 1.3), (0, 0, 0.75), bevel=0.12)
    q.box("hull_dark", (2 * w + 0.3, w + 0.3, 0.2), (0, 0, 0.1), bevel=0)
    for s in (-1, 1):
        c, r = np.array([s * w / 2, 0, 1.38]), w * 0.4
        q.lathe("hull_white", [(r, 0), (r + 0.2, 0), (r + 0.2, 0.5), (r, 0.5), (r, 0)], c, rx(90), seg=16)
        q.cyl("black", r, 0.03, c, rx(90), seg=16)
        for k in range(5):
            q.box("steel", (r * 0.86, r * 0.34, 0.03), c + (0, 0, 0.16) + rz(72 * k) @ np.array([r * 0.5, 0, 0]), rz(72 * k) @ rx(20), bevel=0)
        q.cyl("steel_dark", r * 0.18, 0.3, c, rx(90), seg=12)
        for k in range(3):
            q.box("steel_dark", (2 * r, 0.06, 0.05), c + (0, 0, 0.44), rz(72 * k), bevel=0)
    for x in np.arange(-w + 0.6, w, 1.0):
        q.box("hull_dark", (0.3, 0.04, 0.8), (x, -w / 2 - 0.01, 0.75), bevel=0)
    m.merge(q, at, rot, col=False)


TIERS = ((0.9, 8.6), (9.4, 17.6), (18.4, 26.6), (27.4, 35.6), (36.4, 44.4), (45.2, 52.2))
SIGN = {7: (1, 2, 3, 4), 8: (1, 2, 3, 4)}  # bays of a side kept clear for the number and the name


def outside(p):
    b = B
    m, low = bp.frame_outside(p, b), Mesh()
    y0, y1, za, zb, x1 = -1.6, H + 1.0, -Z - 0.5, Z + 0.6, b.side
    bp.portal(m, b)
    fz = [np.clip(-Z + STEP * i, za + 0.6, zb - 0.7) for i in range(BAYS + 1)]
    for s in (-1, 1):
        rot, out, x = ry(90 * s), (s, 0, 0), s * x1
        for i, z in enumerate(fz):
            frame(m, (x, y0, z), (x, y1, z), out)
            if i % 4 == 2:
                hw.flood(low, (x + 0.8 * s, 27.0, z), rot, down=True)
        for i in range(BAYS):
            z, w = mid(i), STEP - 1.6
            m.box("hull_dark", (0.6, 2.2, w + 0.3), (x + 0.2 * s, -0.4, z), bevel=0.08)
            m.box("hull_orange", (0.03, 0.3, w + 0.3), (x + 0.51 * s, 0.1, z), bevel=0)
            for t in range(5):
                if not (i in SIGN and t in SIGN[i] and t + 1 in SIGN[i]):
                    m.box("hull_grey", (0.4, 0.5, w + 0.3), (x + 0.18 * s, TIERS[t][1] + 0.4, z), bevel=0.05)
            for t, (a, c) in enumerate(TIERS):
                if t in SIGN.get(i, ()):
                    continue
                n = (i * 5 + t * 7 + (s > 0) * 3) % 16
                at, h = lambda u=0.0, v=0.0: (x, (a + c) / 2 + v, z + u), c - a
                if n in (0, 3, 6, 9, 12) or (t in (1, 3) and n % 2 == 0):
                    for v in ((-1.8, 1.8) if h > 7.5 else (0,)):
                        lit_row(m, at(0, v), rot, 8, seed=100 * i + 10 * t + int(v > 0) + (s > 0))
                elif n in (1, 8, 14):
                    heat(m, at(), rot, w - 1.2, h - 1.2)
                elif n in (2, 11):
                    for u in (-3.05, 3.05):
                        q = Mesh()
                        q.box("hull_grey" if (i + t) % 3 == 0 else "hull_white", (5.7, h - 1.0, 0.09), (0, 0, 0.045), bevel=0, skip="-z")
                        hw.plate(q, "hull_white", 4.3, h - 2.4, 0.15, 0.3)
                        m.merge(q, at(u), rot, col=False)
                elif n in (4, 13):
                    for v in (-2.0, 1.6):
                        pipes(low, at(0, v), rot, w - 0.8, 4, i + t)
                elif n == 5:
                    for v in (-1.75, 1.15):
                        tank(m, at(0, v), rot, 9.5, 0.95)
                elif n == 10 and t == 0:
                    hw.hatch(low, at(-3.2, -0.8), rot, f"ACCESS {i % 9 + 1}")
                    cabinet(low, at(1.0, -0.4), rot, 1.8, 2.6, 0.7, "POWER")
                    cabinet(low, at(3.8, -0.4), rot, 2.4, 2.2, 0.6, "COOLING", "hull_grey")
                    lit_row(m, at(0, 2.6), rot, 6, seed=i)
                else:
                    for u in (-3.1, 3.1):
                        vents(low, at(u), rot, 4.2, h * 0.55)
        # a clean field for the number, two bays wide
        bp.numbered(p, b, True, "black", "{}", 9.8, (x + 0.02 * s, 21.0, mid(7 if s > 0 else 8)), rot, 0.0, track=0.04)
        m.text("black", "HANGAR", 2.95, (x + 0.02 * s, 25.0, mid(8 if s > 0 else 7)), rot, 0.0, track=0.04)
        m.box("hull_orange", (0.06, 0.5, STEP - 2.2), (x + 0.03 * s, 22.9, mid(8 if s > 0 else 7)), bevel=0)
        m.text("black", "LARGE SHIPS", 1.5, (x + 0.02 * s, 20.4, mid(8 if s > 0 else 7)), rot, 0.0, track=0.06)
        for i in (7, 8):
            for y in (12.4, 40.6):
                lit_row(m, (x, y, mid(i)), rot, 8, seed=i + int(y))
            for y in (18.0, 36.0):
                m.box("hull_grey", (0.4, 0.5, STEP - 1.3), (x + 0.18 * s, y, mid(i)), bevel=0.05)
    top(p, m, low, fz)
    # underside: frames, pipes and heat panels
    for i, z in enumerate(fz):
        frame(m, (-x1, y0, z), (x1, y0, z), (0, -1, 0))
    for i in range(BAYS):
        for k, x in enumerate((-27, -9, 9, 27)):
            n = (i * 3 + k * 2) % 5
            if n in (0, 3):
                heat(m, (x, y0, mid(i)), rx(90), 15, 10)
            elif n == 1:
                pipes(low, (x, y0, mid(i)), rx(90), 17, 5, i)
            elif n == 2:
                hw.plate(q := Mesh(), "hull_white", 15, 10.5, 0.1, 0.6)
                m.merge(q, (x, y0, mid(i)), rx(90), col=False)
    # edges
    for x in (-x1, x1):
        for y in (y0, y1):
            m.box("hull_grey", (1.5, 1.5, zb - za - 0.2), (x, y, (za + zb) / 2), bevel=0.3)
        m.box("hull_grey", (1.5, y1 - y0 + 1.5, 1.5), (x, (y0 + y1) / 2, zb - 0.5), bevel=0.3)
    for y in (y0, y1):
        m.box("hull_grey", (2 * x1, 1.5, 1.5), (0, y, zb - 0.5), bevel=0.3)
    for k, x in enumerate((-30.5, -19.5, 19.5, 30.5)):  # the back meets the mast: flat plates and no more
        for j in range(4):
            q = Mesh()
            hw.plate(q, "hull_grey" if (k + j) % 3 == 0 else "hull_white", 10, 11.6, 0.1, 0.6)
            m.merge(q, (x, 6.2 + 12.6 * j, zb), col=False)
    front(p, m, low)
    m.merge(hw.seen_to(low, 450))
    for end, q, how in hw.views(m, ((80, 0.98), (600, 5.2))):  # as hullwork's own, in steps to suit a hull three times as long
        p.own_mesh("hull" + end, q, **{**how, "group": "hull", "solid": False})
    for x in (-x1, x1):
        for z in (za + 1, zb - 1):
            p.put("ex_nav_light", (x, y1 + 0.7, z), scale=2.8, solid=False, group="hull")
    p.put("ex_dish", (23.0, y1, 84.0), 40, 0.5, solid=False, group="hull")


def top(p, m, low, fz):
    """The roof, which most of the station looks down on: frames, two ducts, two railed walks, and something of use in every field."""
    b, up, y1 = B, rx(-90), H + 1.0
    for z in fz:
        frame(m, (-b.side, y1, z), (b.side, y1, z), (0, 1, 0))
    for s in (-1, 1):
        m.slab("hull_grey", *sorted((s * 11.6, s * 14.6)), y1 + 0.9, y1 + 2.5, -104, 104, bevel=0.25)
        for z in np.arange(-101.5, 102, 7.0):
            m.box("steel_dark", (3.3, 1.9, 0.3), (s * 13.1, y1 + 1.7, z), bevel=0)
            m.box("steel_dark", (2.2, 1.0, 0.4), (s * 13.1, y1 + 0.5, z), bevel=0)
        for z in np.arange(-91, 92, 28.0):  # branches
            m.box("hull_grey", (4.0, 1.1, 1.8), (s * 16.3, y1 + 1.7, z), bevel=0.15)
            m.box("hull_white", (2.2, 2.3, 2.4), (s * 18.8, y1 + 1.15, z), bevel=0.15)
        # a walk with rails from end to end, and steps of lamps along it
        x = s * 1.0
        for z in np.arange(-104, 104.5, 4.0):
            low.rod("yellow", (x, y1 + 0.85, z), (x, y1 + 2.05, z), 0.035, seg=5)
        for y in (1.5, 2.05):
            low.rod("yellow", (x, y1 + y, -104), (x, y1 + y, 104), 0.03, seg=5)
        m.box("steel_dark", (0.1, 0.3, 208), (x, y1 + 0.85, 0), bevel=0)
    m.box("grating", (2.0, 0.04, 208), (0, y1 + 0.98, 0), bevel=0)
    for z in np.arange(-98, 99, 14.0):
        m.box("steel_dark", (2.2, 0.9, 0.3), (0, y1 + 0.45, z + 7), bevel=0) if abs(z) < 97 else None
        for s in (-1, 1):
            m.box("lamp_warm", (0.1, 0.12, 0.4), (s * 1.08, y1 + 0.86, z), bevel=0)
    kinds = ("heat", "plates", "tanks", "heat", "fans", "pipes", "sky", "heat", "boxes")
    for i in range(BAYS):
        z = mid(i)
        for k, x in enumerate((-27.6, -6.3, 6.3, 27.6)):
            big = abs(x) > 20
            w, h = (14.5 if big else 8.2), 11.0
            kind = kinds[(i * 4 + k * 5) % 9]
            if big and i in (6, 7) and k == 0 or big and i in (7, 8) and k == 3:
                continue  # painted numbers
            if kind == "heat":
                for v in ((-2.8, 2.8) if big else (0,)):
                    heat(m, (x, y1, z + v), up, w, 5.0 if big else 10.0)
            elif kind == "plates":
                for u in (-1, 1):
                    q = Mesh()
                    q.box("hull_white" if i % 2 else "hull_grey", (w / 2 - 0.3, h - 0.5, 0.12), (0, 0, 0.06), bevel=0, skip="-z")
                    hw.plate(q, "hull_white", w / 2 - 1.5, h - 1.8, 0.2, 0.4)
                    m.merge(q, (x + u * w / 4, y1, z), up, col=False)
            elif kind == "tanks":
                for v in (-3.3, 0, 3.3) if big else (-2.6, 2.6):
                    tank(m, (x, y1, z + v), up, w - 2.4, 1.15, "hull_white" if v else "hull_grey")
            elif kind == "fans":
                fan(m, (x, y1, z), up, 6.4 if big else 4.0)
            elif kind == "pipes":
                for v in (-3.4, 0, 3.4):
                    pipes(low, (x, y1, z + v), up, w, 5, i + int(v) + 4)
            elif kind == "sky":  # roof lights over the work rooms
                for v in (-3.6, 0, 3.6):
                    lit_row(m, (x, y1, z + v), up, 9 if big else 5, 1.1, 1.6, seed=i + k)
            else:
                for u in (-0.36, -0.1, 0.2) if big else (-0.25, 0.25):
                    cabinet(m, (x + u * w, y1, z + 2.4), up, 2.6, 3.4, 1.2 + 0.5 * abs(u), ("PUMP", "", "COOLING")[int(u * 10) % 3], "hull_white" if u < 0 else "hull_grey")
                vents(low, (x - w * 0.22, y1, z - 2.6), up, 4.0, 3.4)
                if big:
                    cabinet(low, (x + w * 0.3, y1, z - 2.4), up, 2.2, 2.2, 1.0, "ROOF HATCH", "hull_orange")
                    vents(low, (x + w * 0.08, y1, z - 2.6), up, 2.4, 3.4)
    for s, i in ((-1, 6), (1, 7)):  # read from the station, which looks down over the back
        for j in (0, 1):
            q = Mesh()
            hw.plate(q, "hull_white", 15.4, 12.2, 0.08, 0.5)
            m.merge(q, (s * 27.6, y1, mid(i + j)), up, col=False)
        bp.numbered(p, b, True, "black", "{}", 9.0, (s * 27.6, y1 + 0.1, mid(i) + 4.5), up, 0.0, track=0.04)
        m.text("black", "HANGAR", 3.2, (s * 27.6, y1 + 0.1, mid(i + 1) + 1.6), up, 0.0, track=0.06)


def front(p, m, low):
    """White jambs over the orange surround, the number and name over the door, lamps, ladders, and a lip to cross."""
    b, back, f = B, ry(180), B.front
    w, h, top_y, j = b.door_w, b.door_h, H + 1.0, b.jamb + 0.5
    for s in (-1, 1):
        m.slab("hull_white", *sorted((s * (w + 2.4), s * j)), -1.6, top_y, f - 0.2, f + 0.02, bevel=0.04)
        m.slab("steel_dark", *sorted((s * (w + 2.2), s * (w + 2.45))), -1.6, h + 2.2, f - 0.3, f + 0.02, bevel=0.03)
        for y in (13.0, 26.0, 39.0):
            m.slab("hull_grey", *sorted((s * (w + 2.4), s * (j + 0.05))), y - 0.3, y + 0.3, f - 0.45, f, bevel=0.06)
        m.slab("hull_grey", *sorted((s * (j - 0.7), s * (j + 0.3))), -2.2, top_y + 0.5, f - 0.5, f + 0.8, bevel=0.15)
        for k in range(23):  # chevrons up the surround
            m.box("black", (1.7, 0.5, 0.02), (s * (w + 1.1), 1.0 + 2.0 * k, f - 0.008), rz(40 * s), bevel=0)
        m.box("steel_dark", (0.5, 32, 0.16), (s * (w + 3.3), 23.0, f - 0.27), bevel=0.03)
        for k in range(8):  # a ladder of light to steer by
            m.box("lamp_cool", (0.24, 3.4, 0.03), (s * (w + 3.3), 9.0 + 4.0 * k, f - 0.36), bevel=0)
        bp.numbered(p, b, True, "black", "{}", 6.2, (s * 38.0, 29.3, f - 0.205), back, 0.0)
        for y, k in ((9.6, 1), (17.0, 2), (21.5, 3), (43.0, 4)):
            lit_row(m, (s * 38.1, y, f - 0.2), back, 4, seed=70 + k + s)
        hw.hatch(low, (s * 38.1, 3.2, f - 0.2), back, "CREW")
        hw.ladder(low, (s * 40.4, 9.0, f - 0.2), back, 15.0)
        vents(low, (s * 38.0, 48.6, f - 0.2), back, 4.4, 3.0)
        m.box("lamp_red" if s < 0 else "lamp_green", (0.5, 0.5, 0.2), (s * (w + 1.1), h + 1.1, f - 0.1), bevel=0.05)
    m.slab("steel_dark", -w - 2.2, w + 2.2, h + 2.0, h + 2.25, f - 0.3, f + 0.02, bevel=0.03)
    m.slab("hull_white", -w - 2.4, w + 2.4, h + 2.25, top_y, f - 0.2, f + 0.02, bevel=0.04)
    m.slab("hull_grey", -j - 0.3, j + 0.3, top_y - 0.3, top_y + 0.5, f - 0.5, f + 0.8, bevel=0.15)
    m.slab("hull_grey", -j - 0.3, j + 0.3, -2.2, -1.5, f - 0.5, f + 0.8, bevel=0.15)
    m.box("steel_dark", (34, 4.2, 0.4), (0, h + 4.4, f - 0.35), bevel=0.08)
    m.box("black", (33.4, 3.6, 0.02), (0, h + 4.4, f - 0.555), bevel=0)
    bp.numbered(p, b, True, "window_warm", "HANGAR {}", 1.9, (0, h + 3.45, f - 0.57), back, 0.02, track=0.1)
    for s in (-1, 1):
        lit_row(m, (s * 23.5, h + 4.4, f - 0.2), back, 7, 0.9, 1.4, seed=91 + s)
        for x in (10, 2):
            m.rod("steel_dark", (s * x * 1.5, top_y + 0.2, f - 0.4), (s * x * 1.5, top_y + 0.2, f - 1.0), 0.06, seg=8)
            m.box("steel_dark", (1.4, 0.24, 0.4), (s * x * 1.5, top_y + 0.1, f - 0.95), rx(-25), bevel=0.04)
            m.box("lamp_cool", (1.2, 0.02, 0.3), (s * x * 1.5, top_y - 0.03, f - 0.93), rx(-25), bevel=0)
    for x in np.arange(-28, 29, 8.0):  # lamps under the lintel shine down the door
        m.box("steel_dark", (2.4, 0.3, 0.6), (x, h + 0.12, f - 0.28), bevel=0.05)
        m.box("lamp_cool", (2.1, 0.02, 0.4), (x, h - 0.045, f - 0.3), bevel=0)
    m.box("steel_dark", (2 * w, 0.5, 1.0), (0, -0.26, f - 0.5), bevel=0.04)  # lip
    m.box("orange", (2 * w, 0.5, 0.06), (0, -0.28, f - 1.0), bevel=0.01)
    for k in range(31):
        m.slab("yellow" if k % 2 else "black", -31 + 2 * k, -29 + 2 * k, -0.01, 0.001, f - 0.8, f - 0.3, bevel=0)
        if k % 3 == 0:
            m.cyl("lamp_green", 0.08, 0.05, (-30 + 2 * k, -0.012, f - 0.15), seg=10)
    p.collide((2 * w, 0.5, 1.0), (0, -0.25, f - 0.5))


def lights(p):
    for z in range(-96, 97, 32):  # any of a few may cast shadows; the game lets the nearest do so
        for x in (-17, 17):
            p.light((x, H - 3.4, z), "#EEF1F5", 62.0, 78, spot=74, shadow=(x, z) in ((-17, -64), (17, 0), (-17, 64)), far=500)
    for s in (-1, 1):
        p.light((s * 31.5, WALKS[0] + 2.4, 70 * s), "#FFC98A", 3.5, 17, far=260)
        p.light((s * 31.5, WALKS[0] + 2.4, -30 * s), "#FFC98A", 3.5, 17, far=260)
    p.light((0, 3.2, Z - 2.2), "#FFF1DE", 2.0, 9, far=150)
    for s in (-1, 1):
        p.light((s * 15, B.door_h - 0.6, B.front - 2.2), "#E9EEF5", 3.5, 60, spot=62, aim=(0, -1, -0.02), far=540)
    p.probe((0, H / 2, 0), (2 * X, H + 2, 2 * Z + 2), "#B2B5B8", 0.75)


def build():
    KIT.save()
    p = Place("bay_large", [STATION, HANGAR, concourse.KIT, KIT])
    b, g = B, np.random.default_rng(2526)
    bp.solid(p, b)
    room(p, g)
    roof(p)
    bp.door(p, b, leaf)
    bp.ring_lift(p, b)
    bp.desk(p, b)
    markings(p)
    worn(p)
    work(p)
    outside(p)
    bp.numbers(p, b)
    lights(p)
    bp.marks(p, b)
    p.view("hero", (-34, 1.8, 109), (4, 16, 0), 75)
    p.view("outside", (-110, 90, -260), (0, 20, -40), 60)
    return p
