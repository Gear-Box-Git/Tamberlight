"""Harrow station kit: yellow steel frames, open pipe runs, grating floors, furnaces, scaffold and a pier.

Pivots (metres, 4 m grid, wall height 4 m)
  hw_*  rooms. Walls are centred on the grid line and finished on both sides; pipes and gear are on +Z.
        Floors have their walking surface at y=0 and hide 0.45 m of pipes under the grating.
  hx_*  outside. Everything stands on y=0 unless its note says otherwise.
  hp_*  props. They stand on y=0, centred, with the front to +Z.
"""
import math

import numpy as np

from ..kit.mesh import I3, Mesh, align_y, rx, ry, rz, smooth_path
from ..kit.place import Kit
from .station import stairs

KIT = Kit("harrow")
piece = KIT.piece

SHELL, HOT, DULL = "plate_rust", "glow_hot", "glow_dull"
YEL = (0.80, 0.72, 0.46)  # brings the shared yellow to Harrow's #C08F2E
OLD = (0.52, 0.42, 0.27)  # the same paint after years of soot
T = 0.3  # wall thickness


def bolts(m, pts, axis=2, r=0.022, mat="steel_dark"):
    """Bolt heads: little six-sided studs whose tops face along `axis`."""
    d = [rz(-90), I3, rx(90)][axis]
    for p in pts:
        m.cyl(mat, r, 0.022, p, d, seg=6)


def grime(m, top=4.0, floor=0.45):
    """Soot low down and a little overhead, so rooms do not look freshly painted."""
    return m.shade(lambda p: np.interp(p[:, 1], [0, 0.5, 1.6, 3.0, top], [floor, 0.72, 1, 0.95, 0.7]))


def flange(m, at, r, axis, mat="steel_dark"):
    d = np.zeros(3)
    d[axis] = 1
    m.cyl(mat, r * 1.55, 0.05, np.asarray(at, float) - d * 0.025, align_y(d), seg=14)


def pipe_x(m, mat, y, z, r, x0=-2.0, x1=2.0, color=1.0, joints=(-1.0, 1.0), seg=12):
    m.rod(mat, (x0, y, z), (x1, y, z), r, seg=seg, color=color)
    for x in (*joints, x0 + 0.03, x1 - 0.03):
        flange(m, (x, y, z), r, 0)


def valve(m, at, r=0.2, mat="red", spokes=5):
    """Hand wheel facing +Z on a short stem."""
    at = np.asarray(at, float)
    t = np.linspace(0, 2 * math.pi, 21)
    m.tube(mat, np.column_stack([r * np.cos(t), r * np.sin(t), 0 * t]) + at, 0.016, seg=6, caps=False)
    for i in range(spokes):
        a = 2 * math.pi * i / spokes
        m.rod(mat, at, at + [r * math.cos(a), r * math.sin(a), 0], 0.01, seg=5)
    m.rod("steel_dark", at - [0, 0, 0.2], at + [0, 0, 0.03], 0.02, seg=8, caps=True)


def gauge(m, at, r=0.09, turn=40):
    at = np.asarray(at, float)
    m.cyl("steel_dark", r, 0.05, at, rx(90), seg=18)
    m.cyl("gold_foil", r * 1.04, 0.012, at + [0, 0, 0.045], rx(90), seg=18)
    m.cyl("paint_white", r * 0.88, 0.004, at + [0, 0, 0.056], rx(90), seg=18)
    m.box("black", (0.008, r * 0.8, 0.003), at + rz(turn) @ np.array([0, r * 0.3, 0.063]), rz(turn), bevel=0)
    for k in range(7):
        q = rz(-120 + 40 * k)
        m.box("black", (0.006, r * 0.16, 0.002), at + q @ np.array([0, r * 0.72, 0.062]), q, bevel=0)


def caged_lamp(m, at, down=True):
    """Warm bulb in a wire cage, hanging from `at`."""
    at, s = np.asarray(at, float), -1 if down else 1
    m.cyl("steel_dark", 0.075, 0.07, at + [0, -0.07 if down else 0, 0], seg=12)
    m.sphere("lamp_warm", 0.055, at + [0, s * 0.15, 0], seg=10, rings=6, squash=1.4)
    for a in range(6):
        q = ry(60 * a)
        m.tube("steel_dark", [at + q @ np.array(v, float) for v in ((0.07, s * 0.06, 0), (0.095, s * 0.16, 0), (0.06, s * 0.25, 0), (0, s * 0.265, 0))],
               0.006, seg=4, caps=False)
    m.lathe("steel_dark", [(0.09, -0.006), (0.1, -0.006), (0.1, 0.006), (0.09, 0.006)], at + [0, s * 0.16, 0], seg=12)


def bake(items):
    """Joins (piece, at, yaw) into one model. For big scenery, which is cheaper to draw whole."""
    m = Mesh()
    for name, at, yaw in items:
        m.merge(KIT.pieces[name], at, ry(yaw))
    return m


def lattice(m, w, y0, y1, mat="steel", color=1.0, n=8, chord=0.14, web=0.07, w1=None):
    """Square lattice mast tapering from w to w1."""
    w1 = w if w1 is None else w1
    p = lambda i, k: np.array([[-1, -1], [1, -1], [1, 1], [-1, 1]][k % 4]) * (w + (w1 - w) * i / n) / 2
    v = lambda i, k: np.array([p(i, k)[0], y0 + (y1 - y0) * i / n, p(i, k)[1]])
    for k in range(4):
        m.beam(mat, v(0, k), v(n, k), chord, color=color)
        for i in range(n):
            m.beam(mat, v(i, k), v(i + 1, k + 1), web, color=color)
            m.beam(mat, v(i + 1, k), v(i + 1, k + 1), web, color=color)


# ---------------------------------------------------------------- rooms
def plate(m, x0, x1, y0, y1, side, mat=SHELL, color=0.62, ribs=True):
    """Bolted steel sheet on one side of a wall, with pressed upright ribs."""
    z = side * (T / 2 - 0.03)
    m.box(mat, (x1 - x0, y1 - y0, 0.04), ((x0 + x1) / 2, (y0 + y1) / 2, z), bevel=0.008, color=color)
    n = int((x1 - x0) / 0.5)
    if ribs:
        for i in range(1, n):
            x = x0 + (x1 - x0) * i / n
            m.box(mat, (0.07, y1 - y0 - 0.16, 0.035), (x, (y0 + y1) / 2, z + side * 0.03), bevel=0.012, color=color * 0.95)
    g = np.random.default_rng(int(1000 * (x1 - x0) + 100 * y0 + 7 * side + 50))
    for x in x0 + (x1 - x0) * g.random(int(2.2 * (x1 - x0))):  # rust running down from the top bolts
        h = (y1 - y0) * (0.15 + 0.5 * g.random() ** 2)
        m.box("rust", (0.02 + 0.05 * g.random(), h, 0.004), (x, y1 - 0.06 - h / 2, z + side * 0.0215), bevel=0,
              skip="-z+y" if side > 0 else "+z+y", color=0.35 + 0.3 * g.random())
    bolts(m, [(x, y, z + side * 0.02) for x in np.linspace(x0 + 0.06, x1 - 0.06, max(2, n + 1)) for y in (y0 + 0.05, y1 - 0.05)], 2)


def frame(m, xs=(-1.33, 1.33), h=4.0):
    """Yellow channel uprights and rails, both sides."""
    for s in (-1, 1):
        z = s * (T / 2 + 0.035)
        for x in xs:
            for y0, y1 in ((0, 0.5), (0.5, 1.6), (1.6, h)):
                m.box("yellow", (0.12, y1 - y0, 0.09), (x, (y0 + y1) / 2, z), bevel=0.012 if h < 1 else 0, color=YEL)
            bolts(m, [(x, y, z + s * 0.045) for y in (0.25, 1.4, 2.6, h - 0.25)])
        m.box("yellow", (4, 0.14, 0.07), (0, h - 0.07, z), bevel=0.012, color=YEL)
        m.box("steel_dark", (4, 0.2, 0.06), (0, 0.1, z), bevel=0.01)


def wall(m, mat=SHELL, color=0.62, back="wall_panel_dark", hole=None):
    """One 4 m wall, both sides. `hole` is (width, bottom, top)."""
    bits = [(-2, 2, 0, 4)]
    if hole:
        a, lo, hi = hole
        bits = [(-2, -a / 2, 0, 4), (a / 2, 2, 0, 4), (-a / 2, a / 2, hi, 4)] + ([(-a / 2, a / 2, 0, lo)] if lo else [])
    for x0, x1, y0, y1 in bits:
        m.slab("steel_dark", x0, x1, y0, y1, -T / 2 + 0.03, T / 2 - 0.03, bevel=0)
        plate(m, x0, x1, y0, y1, 1, mat, color)
        plate(m, x0, x1, y0, y1, -1, back, 0.8)
        m.collide((x1 - x0, y1 - y0, T), ((x0 + x1) / 2, (y0 + y1) / 2, 0))
    frame(m, (-1.33, 1.33) if not hole else (-hole[0] / 2 - 0.1, hole[0] / 2 + 0.1))
    return m


wall(KIT.add("hw_wall", Mesh()))
wall(KIT.add("hw_wall_grey", Mesh()), "wall_panel_dark", 0.85)
grime(KIT.pieces["hw_wall"]), grime(KIT.pieces["hw_wall_grey"])


@piece(far=30)
def hw_wall_pipes(m):
    """Left side of the corridor: six runs at different heights, valve wheels, a gauge board."""
    wall(m)
    z = T / 2
    for x in (-1.33, 1.33):
        m.box("steel_dark", (0.06, 2.4, 0.08), (x, 1.5, z + 0.12), bevel=0)
    pipe_x(m, "steel", 2.72, z + 0.17, 0.05)
    pipe_x(m, "steel", 2.52, z + 0.17, 0.05)
    pipe_x(m, "red", 2.26, z + 0.2, 0.085, joints=(-0.9, 0.6))
    pipe_x(m, "linen", 1.9, z + 0.24, 0.14, joints=(), color=0.9)
    for x in np.arange(-1.8, 2, 0.6):
        m.rod("steel_dark", (x - 0.02, 1.9, z + 0.24), (x + 0.02, 1.9, z + 0.24), 0.146, seg=14)
    pipe_x(m, "blue_grey", 0.95, z + 0.24, 0.12, joints=(-1.2, -0.9, 0.9))
    pipe_x(m, "steel", 0.68, z + 0.22, 0.07)
    pipe_x(m, "yellow", 0.47, z + 0.24, 0.06, color=YEL)
    pipe_x(m, "white", 0.28, z + 0.22, 0.08, color=0.7)
    valve(m, (-1.05, 0.98, z + 0.48), 0.21)
    valve(m, (0.95, 0.5, z + 0.42), 0.14, "yellow")
    valve(m, (0.6, 2.28, z + 0.4), 0.13, "blue_grey", 6)
    m.box("white_panel", (0.86, 0.42, 0.03), (-0.1, 1.42, z + 0.3), bevel=0.01, color=0.75)
    for i, t in enumerate((50, -15, 80)):
        gauge(m, (-0.36 + 0.26 * i, 1.46, z + 0.315), 0.105, t)
    m.collide((4, 2.8, 0.42), (0, 1.4, z + 0.2))
    grime(m)


@piece(far=30)
def hw_wall_gear(m):
    """Right side of the corridor: cable tray, copper lines, a pump, a switch box and a hung hose."""
    wall(m)
    z = T / 2
    m.box("steel", (4, 0.03, 0.42), (0, 3.02, z + 0.24), bevel=0)
    for s in (0.03, 0.45):
        m.box("steel", (4, 0.12, 0.02), (0, 3.07, z + s), bevel=0)
    for i, (c, w) in enumerate((("black", 1), ("red", 0.7), ("black", 1), ("yellow", YEL), ("black", 1))):
        m.rod(c, (-2, 3.07, z + 0.09 + 0.075 * i), (2, 3.07, z + 0.09 + 0.075 * i), 0.028, seg=6, color=w)
    for x in (-1.33, 1.33):
        m.beam("yellow", (x, 2.55, z + 0.05), (x, 3.0, z + 0.42), 0.05, color=YEL)
    for i in range(4):
        y = 2.1 - 0.07 * i
        m.tube("gold_foil", [(-2, y, z + 0.12), (0.2 + 0.08 * i, y, z + 0.12), (0.26 + 0.08 * i, y - 0.05, z + 0.12), (0.26 + 0.08 * i, 1.55, z + 0.12)],
               0.014, seg=6, caps=False)
    m.box("steel_dark", (0.6, 0.5, 0.24), (0.36, 1.3, z + 0.13), bevel=0.02)
    for i in range(4):
        m.rod("steel", (0.14 + 0.15 * i, 1.38, z + 0.25), (0.14 + 0.15 * i, 1.38, z + 0.36), 0.035, seg=8, caps=True)
        m.box(("lamp_green", "lamp_green", "lamp_amber", "lamp_red")[i], (0.03, 0.03, 0.01), (0.14 + 0.15 * i, 1.18, z + 0.255), bevel=0)
    m.rod("blue_grey", (-1.0, 0.75, z + 0.24), (-0.3, 0.75, z + 0.24), 0.17, seg=16, caps=True)
    m.box("steel_dark", (0.9, 0.12, 0.36), (-0.65, 0.5, z + 0.2), bevel=0.01)
    pipe_x(m, "yellow", 0.75, z + 0.24, 0.07, -0.3, 2, YEL, (-0.2, 1.4))
    pipe_x(m, "steel", 0.4, z + 0.18, 0.06, joints=(0.2,))
    t = np.linspace(0, 6 * math.pi, 60)
    m.rod("steel_dark", (1.7, 2.0, z), (1.7, 2.0, z + 0.3), 0.035, seg=8, caps=True)
    m.tube("rubber", np.column_stack([1.7 + (0.25 + 0.012 * np.sin(t / 3)) * np.sin(t), 1.68 + 0.34 * np.cos(t), z + 0.06 + t / t[-1] * 0.2]), 0.028, seg=6)
    m.collide((4, 2.2, 0.38), (0, 1.1, z + 0.19)).collide((4, 0.15, 0.46), (0, 3.05, z + 0.23))
    grime(m)


@piece()
def hw_wall_door(m):
    """Pressure bulkhead with a rounded opening 1.4 x 2.3 m."""
    wall(m, "concrete", 0.8, "concrete", hole=(1.4, 0, 2.3))
    for s in (-1, 1):
        z = s * (T / 2 + 0.02)
        for sx in (-1, 1):
            m.box("yellow", (0.12, 2.42, 0.1), (sx * 0.76, 1.21, z), bevel=0.02, color=YEL)
            m.prism("yellow", [(sx * 0.7, 0), (sx * 0.7, -0.22), (sx * 0.62, -0.06), (sx * 0.48, 0)], 0.08, (0, 2.3, z + 0.04), rx(-90), color=YEL)
        m.box("yellow", (1.64, 0.12, 0.1), (0, 2.36, z), bevel=0.02, color=YEL)
        m.box("steel_dark", (0.16, 0.24, 0.06), (1.05, 1.25, z + s * 0.02), bevel=0.01)
        m.box("lamp_green", (0.05, 0.05, 0.01), (1.05, 1.3, z + s * 0.055), bevel=0)
        caged_lamp(m, (0, 2.86, z + s * 0.12))
        m.box("steel_dark", (0.1, 0.06, 0.2), (0, 2.88, z + s * 0.05), bevel=0)


@piece()
def hw_wall_window(m):
    """Long thick window with a yellow frame, to look over the furnace floor."""
    wall(m, hole=(3.2, 1.0, 2.5))
    m.box("glass", (3.2, 1.5, 0.04), (0, 1.75, 0), bevel=0)
    for s in (-1, 1):
        z = s * (T / 2 + 0.02)
        for y in (0.96, 2.54):
            m.box("yellow", (3.36, 0.1, 0.1), (0, y, z), bevel=0.015, color=YEL)
        for x in (-1.6, -0.53, 0.53, 1.6):
            m.box("yellow", (0.08, 1.6, 0.08), (x, 1.75, z), bevel=0.012, color=YEL)
    m.collide((3.2, 1.5, 0.1), (0, 1.75, 0))


@piece()
def hw_wall_open(m):
    """Wide opening 3 x 2.8 m between two rooms."""
    wall(m, hole=(3.0, 0, 2.8))


@piece()
def hw_post(m):
    """Covers the corner where walls meet."""
    m.box("yellow", (0.44, 4, 0.44), (0, 2, 0), bevel=0.03, color=YEL)
    for y in (0.3, 2.0, 3.7):
        m.box("steel_dark", (0.47, 0.12, 0.47), (0, y, 0), bevel=0.01)
    m.collide((0.44, 4, 0.44), (0, 2, 0))


@piece()
def hw_door_leaf(m):
    """Sliding hatch for hw_wall_door: Place.moving(kind='door', travel 1.45 m sideways)."""
    m.box("yellow", (1.46, 2.34, 0.07), (0, 1.17, 0), bevel=0.03, color=OLD)
    for s in (-1, 1):
        for y in (0.42, 1.2, 1.98):
            m.box("yellow", (1.3, 0.1, 0.03), (0, y, s * 0.045), bevel=0.01, color=YEL)
        m.box("glass_dark", (0.34, 0.34, 0.09), (0, 1.62, 0), bevel=0.02)
        m.rod("steel_bright", (0.5, 0.95, s * 0.09), (0.5, 1.35, s * 0.09), 0.018, seg=8)
        for x in (-0.55, 0.55):
            m.box("steel_dark", (0.12, 0.2, 0.03), (x, 0.8, s * 0.05), bevel=0.01)
    m.collide((1.46, 2.34, 0.09), (0, 1.17, 0))


def under(m, seed):
    """Pipes and joists seen through the grating."""
    g = np.random.default_rng(seed)
    m.box("black", (4, 0.02, 4), (0, -0.46, 0), skip="-y-x+x-z+z")
    for z in (-1.5, -0.5, 0.5, 1.5):
        m.box("steel_dark", (4, 0.12, 0.06), (0, -0.09, z), bevel=0)
    for i in range(6):
        c = ("steel", "red", "yellow", "steel", "steel", "red")[i]
        r = 0.05 + 0.04 * g.random()
        m.rod(c, (-2, -0.3, -1.7 + 0.62 * i), (2, -0.3, -1.7 + 0.62 * i), r, seg=8)


@piece(far=30)
def hw_floor_grate(m):
    under(m, 1)
    m.box("grating", (4, 0.03, 4), (0, -0.015, 0), bevel=0)
    for z in (-1.98, 1.98):
        m.box("steel_dark", (4, 0.05, 0.04), (0, -0.025, z), bevel=0)
    m.collide((4, 0.46, 4), (0, -0.23, 0))


@piece(far=30)
def hw_floor_walk(m):
    """Corridor floor along X: grating down the middle, plate and a yellow line each side."""
    under(m, 2)
    m.box("grating", (4, 0.03, 1.9), (0, -0.015, 0), bevel=0)
    for s in (-1, 1):
        m.box("steel_dark", (3.99, 0.05, 1.03), (0, -0.025, s * 1.48), bevel=0.004)
        m.box("yellow", (4, 0.012, 0.07), (0, 0.0, s * 0.98), bevel=0, color=YEL)
    m.collide((4, 0.46, 4), (0, -0.23, 0))


@piece(far=30)
def hw_floor_plate(m):
    """Bolted deck plate for rooms where people sleep and eat."""
    m.box("black", (4, 0.4, 4), (0, -0.26, 0), skip="+y")
    for i in range(2):
        for j in range(4):
            c = 0.8 + 0.12 * ((i * 3 + j * 5) % 4) / 3
            m.box("wall_panel_dark", (1.99, 0.05, 0.99), (-1 + 2 * i, -0.025, -1.5 + j), bevel=0.005, color=c * 0.8)
            bolts(m, [(-1 + 2 * i + a * 0.93, -0.006, -1.5 + j + b * 0.43) for a in (-1, 1) for b in (-1, 1)], 1, 0.018)
    m.collide((4, 0.46, 4), (0, -0.23, 0))


def ceiling(m, lamp=True):
    m.box("steel_dark", (4, 0.08, 4), (0, 0.16, 0), bevel=0)
    m.box("green", (3.9, 0.02, 3.9), (0, 0.11, 0), bevel=0, color=0.8)
    for x in (-1.33, 0, 1.33):
        m.box("yellow", (0.05, 0.2, 4), (x, 0.0, 0), bevel=0.008, color=YEL)
        m.box("yellow", (0.16, 0.03, 4), (x, -0.1, 0), bevel=0.008, color=YEL)
        for s in (-1, 1):
            m.beam("yellow", (x, -0.55, s * 1.84), (x, -0.08, s * 1.35), 0.08, color=YEL)
    if lamp:
        caged_lamp(m, (0, -0.12, 0))
    m.collide((4, 0.3, 4), (0, 0.15, 0))


@piece(far=30)
def hw_ceiling(m):
    ceiling(m)


@piece(far=30)
def hw_ceiling_duct(m):
    """Corridor ceiling with a wide lagged air duct along X on the -Z side."""
    ceiling(m)
    m.rod("steel", (-2, -0.5, -0.95), (2, -0.5, -0.95), 0.31, seg=20)
    for x in (-1.96, -0.66, 0.66):
        m.rod("steel_dark", (x, -0.5, -0.95), (x + 0.05, -0.5, -0.95), 0.325, seg=20)
        m.box("steel_dark", (0.04, 0.2, 0.04), (x, -0.14, -0.95), bevel=0)


@piece()
def hw_roof(m):
    """Outside roof over one cell: ribbed plate you can walk on, surface at y=0."""
    m.box("steel_dark", (4, 0.2, 4), (0, -0.12, 0), skip="-y", color=0.8)
    for i in range(8):
        m.box("rust" if i in (2, 5) else "wall_panel_dark", (0.42, 0.035, 3.98), (-1.75 + 0.5 * i, 0.0, 0), bevel=0.012, color=0.75)
    m.collide((4, 0.22, 4), (0, -0.1, 0))


@piece()
def hw_skirt(m):
    """Outside base below a wall, 1.2 m tall, hanging down from y=0. Rests the block on the rock."""
    m.box("black", (4, 1.2, 0.1), (0, -0.6, 0), bevel=0)
    for x in (-1.9, -0.65, 0.65, 1.9):
        m.box("steel_dark", (0.18, 1.2, 0.24), (x, -0.6, 0), bevel=0.01)
        m.box("concrete", (0.5, 0.3, 0.5), (x, -1.1, 0), bevel=0.03)
    m.rod("rust", (-2, -0.75, 0.2), (2, -0.75, 0.2), 0.09, seg=10)
    m.rod("steel", (-2, -0.5, 0.17), (2, -0.5, 0.17), 0.05, seg=8)
    m.collide((4, 1.2, 0.3), (0, -0.6, 0.05))


# ---------------------------------------------------------------- outside
@piece(far=300)
def hx_rail_4(m):
    """Heavy yellow walkway rail, 4 m along X."""
    for x in (-1.98, 0, 1.98):
        m.box("yellow", (0.06, 1.1, 0.06), (x, 0.55, 0), bevel=0, color=YEL)
    for y in (0.55, 1.1):
        m.rod("yellow", (-2, y, 0), (2, y, 0), 0.028, seg=6, color=YEL)
    m.box("yellow", (4, 0.13, 0.015), (0, 0.075, 0), bevel=0, color=OLD)
    m.collide((4, 1.1, 0.26), (0, 0.55, 0))


@piece()
def hx_deck_4(m):
    """Open walkway cell, surface at y=0, framed underneath."""
    m.box("grating", (4, 0.03, 4), (0, -0.015, 0), bevel=0)
    for s in (-1, 1):
        m.box("yellow", (4, 0.24, 0.1), (0, -0.15, s * 1.95), bevel=0.01, color=OLD)
        m.box("yellow", (0.1, 0.24, 3.8), (s * 1.95, -0.15, 0), bevel=0.01, color=OLD)
    for z in (-0.65, 0.65):
        m.box("steel_dark", (3.8, 0.14, 0.07), (0, -0.1, z), bevel=0)
    m.collide((4, 0.2, 4), (0, -0.1, 0))


def leg(m, h):
    m.box("yellow", (0.24, h, 0.24), (0, h / 2, 0), bevel=0.01, color=OLD)
    m.box("concrete", (0.9, 0.3, 0.9), (0, 0.15, 0), bevel=0.04)
    m.collide((0.4, h, 0.4), (0, h / 2, 0))


leg(KIT.add("hx_leg_1", Mesh()), 0.95)
leg(KIT.add("hx_leg_5", Mesh()), 4.95)


def stair(m, rise, run):
    """Stair to -Z with closed sides, so nobody can step off it half way."""
    stairs(m, rise, run, width=1.5)
    d = np.array([0, rise, -run], float)
    q = rx(math.degrees(math.atan2(rise, run)))
    for s in (-1, 1):
        m.collide((0.26, 1.0, np.linalg.norm(d)), (s * 0.91, rise / 2 + 0.55, -run / 2), q)
        for y, z in ((0.6, -0.05), (rise + 0.6, 0.1 - run)):  # square ends, so nobody walks up onto the rail
            m.collide((0.26, 1.2, 0.8), (s * 0.91, y, z))


stair(KIT.add("hw_stair_1", Mesh()), 1.2, 1.8)
stair(KIT.add("hw_stair_4", Mesh()), 4.0, 5.6)


FRAME = (8.0, 6.0, 8.0)  # one scaffold bay: width, height, depth


def bay(m, seed, load):
    """Scaffold bay with whatever Harrow bolted into it. Stands on y=0; bays stack and join side by side."""
    g = np.random.default_rng(seed)
    w, h, d = FRAME
    pick = lambda *a: a[g.integers(len(a))]
    for x in (-w / 2, w / 2):
        for z in (-d / 2, d / 2):
            m.box("steel_dark", (0.3, h, 0.3), (x, h / 2, z), bevel=0)
    for z in (-d / 2, d / 2):
        for y in (0.15, h / 2, h - 0.15):
            m.box("yellow", (w, 0.2, 0.16), (0, y, z), bevel=0, color=YEL if y != h / 2 else OLD)
        for x in (-w / 6, w / 6):
            m.box("yellow", (0.12, h, 0.12), (x, h / 2, z), bevel=0, color=OLD)
        s = pick(-1, 1)
        m.beam("yellow", (s * w / 2, 0.2, z), (s * w / 6, h - 0.2, z), 0.1, color=YEL)
    for x in (-w / 2, w / 2):
        for y in (0.15, h - 0.15):
            m.box("yellow", (0.16, 0.2, d), (x, y, 0), bevel=0, color=OLD)
        m.beam("yellow", (x, 0.2, -d / 2), (x, h - 0.2, d / 2), 0.1, color=OLD)
    m.box("grating", (w, 0.04, d), (0, 0.27, 0), bevel=0, color=0.8)
    for z in (-d / 2, d / 2):  # rail
        m.rod("yellow", (-w / 2, 1.4, z), (w / 2, 1.4, z), 0.035, seg=5, color=YEL)
    if load == "tank":
        c = pick("white_panel", "rust", "steel")
        for z in (-2, 2):
            m.rod(c, (-3.2, 2.1, z), (3.0, 2.1, z), 1.35, seg=18, caps=True, color=0.8)
            for x in (-2.4, 0, 2.4):
                m.rod("steel_dark", (x - 0.06, 2.1, z), (x + 0.06, 2.1, z), 1.42, seg=18)
                m.box("steel_dark", (0.3, 0.7, 2), (x, 0.6, z), bevel=0)
    elif load == "pipes":
        for i in range(9):
            y = 0.8 + 0.5 * i
            m.rod(pick("rust", "steel", "red", "white_panel", "rust"), (-w / 2, y, 3.2 - 0.3 * (i % 3)), (w / 2, y, 3.2 - 0.3 * (i % 3)), 0.1 + 0.12 * g.random(), seg=8, color=0.8)
        for i in range(4):
            m.rod(pick("rust", "steel"), (-3 + 2 * i, 0.3, -1), (-3 + 2 * i, h, -1), 0.3 + 0.2 * g.random(), seg=12, color=0.8)
    elif load == "cabin":
        m.box("wall_panel_dark", (6.4, 3.2, 5.6), (0, 1.9, 0), bevel=0.05, color=0.8)
        for s in (-1, 1):
            for i in range(4):
                m.box("window_warm" if g.random() < 0.75 else "glass_dark", (0.9, 0.7, 0.04), (-2.2 + 1.45 * i, 2.4, s * 2.82), bevel=0)
            m.box("yellow", (6.5, 0.25, 0.06), (0, 0.9, s * 2.81), bevel=0, color=YEL)
        m.box("steel", (1.6, 0.9, 1.6), (1.4, 4.0, 0), bevel=0.05)
    elif load == "drums":
        for i in range(3):
            c = pick("rust", "white_panel", "steel_dark", "rust")
            m.cyl(c, 1.1, 4.4, (-2.6 + 2.6 * i, 0.3, 0.4), seg=18, bevel=0.2, color=0.85)
            for y in (1.2, 2.6, 4.0):
                m.lathe("steel_dark", [(1.1, -0.06), (1.16, -0.06), (1.16, 0.06), (1.1, 0.06)], (-2.6 + 2.6 * i, y, 0.4), seg=18)
        m.rod("steel", (-w / 2, 5.0, 0.4), (w / 2, 5.0, 0.4), 0.22, seg=10)
    for x, z in ((-w / 2 + 0.3, d / 2), (w / 6, d / 2), (w / 2 - 0.3, -d / 2)):
        m.box("lamp_warm" if g.random() < 0.7 else "lamp_cool", (0.3, 0.1, 0.12), (x, h - 0.32, z + 0.1), bevel=0)
    if load:
        m.collide((w, h, d), (0, h / 2, 0))
    else:
        for x in (-w / 2, w / 2):
            for z in (-d / 2, d / 2):
                m.collide((0.4, h, 0.4), (x, h / 2, z))


for _i, _l in enumerate(("tank", "pipes", "cabin", "drums")):
    bay(KIT.add(f"hx_bay_{_l}", Mesh()), 40 + _i, _l)


def ring_deck(m, r0, r1, y, legs=12, base=0.0, seg=48, gap=()):
    """Round grating walkway with a white edge, a rail on the outside and legs to the ground."""
    pr = [(r1, 0), (r0, 0)]
    m.lathe("grating", pr, (0, y, 0), seg=seg)
    m.lathe("white_panel", [(r1, -0.35), (r1 + 0.12, -0.35), (r1 + 0.12, 0.12), (r1, 0.12)], (0, y, 0), seg=seg, color=0.8)
    for yy in (0.55, 1.1):
        t = np.linspace(0, 2 * math.pi, seg + 1)
        m.tube("yellow", np.column_stack([r1 * np.cos(t), 0 * t + y + yy, r1 * np.sin(t)]), 0.03, seg=5, caps=False, color=YEL)
    for i in range(legs):
        q = ry(360 * (i + 0.5) / legs)
        m.beam("yellow", q @ np.array([r1, base, 0]), q @ np.array([r1, y + 1.1, 0]), 0.1, color=YEL)
        m.beam("steel_dark", q @ np.array([r1, y - 0.12, 0]), q @ np.array([r0, y - 0.12, 0]), 0.14)


FURNACE_R = 6.5


@piece()
def hx_furnace(m):
    """Smelting furnace 13 m across and 15 m tall. The tap mouth faces +Z at walking height (y=0 is the floor)."""
    r = FURNACE_R
    pr = [(r, -1.2), (r, 3.2), (r * 0.95, 3.8), (r * 0.8, 6.2), (r * 0.68, 8.2), (r * 0.5, 10.2), (r * 0.44, 11.4), (r * 0.44, 12.6)]
    m.lathe(SHELL, pr, seg=40, color=0.9, crease=20)
    m.lathe("black", [(r * 0.42, 12.4), (0, 12.4)], seg=24)
    for y, q in ((0.35, r), (3.2, r), (5.0, r * 0.868), (6.6, r * 0.776), (8.2, r * 0.68), (9.6, r * 0.555), (11.4, r * 0.44), (12.6, r * 0.44)):
        m.lathe("steel_dark" if y != 12.6 else "white_panel", [(q - 0.1, -0.17), (q + 0.16, -0.17), (q + 0.16, 0.17), (q - 0.1, 0.17)], (0, y, 0), seg=40)
    for i in range(20):  # upright straps
        a = ry(18 * i + 9)
        m.box("steel_dark", (0.1, 3.0, 0.24), a @ np.array([r + 0.04, 1.75, 0]), a, bevel=0)
        m.beam("steel_dark", a @ np.array([r * 0.955, 3.8, 0]), a @ np.array([r * 0.685, 8.2, 0]), 0.16)
    ring_deck(m, r * 0.93, r + 1.1, 5.0, 10, 3.4)
    # tap mouth and its hood
    m.box("steel_dark", (3.0, 2.5, 1.2), (0, 1.25, r - 0.1), bevel=0.1)
    m.box(HOT, (1.7, 1.2, 0.1), (0, 1.2, r + 0.5), bevel=0)
    for x in (-0.95, 0.95):
        m.box("rust", (0.26, 1.7, 0.4), (x, 1.2, r + 0.6), bevel=0.03)
    m.box("rust", (2.3, 0.3, 0.6), (0, 2.0, r + 0.65), bevel=0.04)
    for x in (-0.5, 0, 0.5):
        m.box("steel_dark", (0.09, 1.25, 0.09), (x, 1.2, r + 0.62), bevel=0)
    # flue: a hot elbow over the top to the back
    path = smooth_path([(0, 12.4, 0), (0, 14.6, 0), (0, 16.0, -1.2), (0, 16.3, -3.2), (0, 16.3, -8.5)], 5)
    m.tube("white_panel", path, 0.85, seg=18, color=0.75)
    for k in (4, 8, 12, 16):
        d = path[min(k + 1, len(path) - 1)] - path[k]
        m.cyl("steel_dark", 0.95, 0.16, path[k], align_y(d), seg=18)
    m.cyl(HOT, 0.9, 0.35, (0, 12.75, 0), seg=18)
    for i in range(6):
        a = ry(60 * i)
        m.box(HOT, (0.06, 0.5, 0.35), a @ np.array([r * 0.8 + 0.03, 6.1, 0]), a @ rz(26), bevel=0)
    for k in range(4):
        m.collide((2 * r * math.cos(math.pi / 8), 9, 2 * r * math.sin(math.pi / 8) + 0.05), (0, 3.3, 0), ry(45 * k))
    m.collide((r * 1.1, 7, r * 1.1), (0, 10, 0)).collide((3.2, 2.5, 1.6), (0, 1.25, r + 0.1))


def chimney(m, h, r, mat):
    m.cyl("concrete", r * 1.7, 1.2, seg=12, bevel=0.1)
    m.lathe(mat, [(r * 1.15, 1.2), (r, h * 0.4), (r * 0.9, h)], seg=20, color=0.8)
    for i in range(int(h / 4)):
        y = 3 + 4 * i
        q = r * (1.15 - 0.3 * y / h) + 0.03
        m.lathe("steel_dark", [(q - 0.1, -0.1), (q + 0.07, -0.1), (q + 0.07, 0.1), (q - 0.1, 0.1)], (0, y, 0), seg=20)
    m.lathe("black", [(r * 0.9, h - 2.2), (r * 1.02, h - 2.2), (r * 1.02, h + 0.2), (r * 0.7, h + 0.2), (r * 0.7, h - 1)], seg=20)
    for s in (-0.25, 0.25):
        m.rod("yellow", (s, 1, r * 1.3), (s, h - 1, r * 1.3), 0.035, seg=5, color=YEL)
    for i in range(int(h / 1.2)):
        m.rod("yellow", (-0.25, 1.5 + 1.2 * i, r * 1.3), (0.25, 1.5 + 1.2 * i, r * 1.3), 0.025, seg=4, color=YEL)
    for a in (0, 180):
        m.sphere("lamp_red", 0.22, ry(a) @ np.array([r * 1.1, h - 2.6, 0]), seg=8, rings=4)
    m.collide((r * 2.4, h, r * 2.4), (0, h / 2, 0))


chimney(KIT.add("hx_chimney_rust", Mesh()), 40, 1.5, "rust")
chimney(KIT.add("hx_chimney_white", Mesh()), 34, 1.1, "white_panel")


@piece()
def hx_radiator(m):
    """Glowing heat wall 24 x 28 m in a black frame, face to +Z, standing on y=0."""
    w, y0, h, nx, ny = 24.0, 3.0, 25.0, 12, 10
    dx, dy = w / nx, h / ny
    g = np.random.default_rng(9)
    m.box("black", (w, h, 0.2), (0, y0 + h / 2, -0.3), bevel=0)
    for i in range(nx):
        for j in range(ny):
            c = 0.55 + 0.45 * g.random()
            x, y = -w / 2 + dx * (i + 0.5), y0 + dy * (j + 0.5)
            m.box(DULL if g.random() < 0.93 else "rust", (dx - 0.22, dy - 0.2, 0.12), (x, y, 0), rx(4), bevel=0, color=c)
            for k in range(4):
                m.box("black", (dx - 0.22, 0.3, 0.05), (x, y + dy * 0.22 * (k - 1.5), 0.08), rx(4), bevel=0)
    for i in range(nx // 2 + 1):
        m.box("steel_dark", (0.2, h + 0.4, 0.4), (-w / 2 + 2 * dx * i, y0 + h / 2, 0.05), bevel=0)
    for j in range(ny // 2 + 1):
        m.box("steel_dark", (w + 0.3, 0.18, 0.36), (0, y0 + 2 * dy * j, 0.05), bevel=0)
    for x in (-w / 2, -w / 6, w / 6, w / 2):
        m.box("steel_dark", (0.5, y0 + h, 0.5), (x, (y0 + h) / 2, -0.6), bevel=0)
        m.beam("steel_dark", (x, 0, -8), (x, y0 + h * 0.6, -0.8), 0.3)
    m.rod("rust", (-w / 2, 2.2, 0.2), (w / 2, 2.2, 0.2), 0.45, seg=14)
    m.collide((w, y0 + h, 1.2), (0, (y0 + h) / 2, -0.3))


@piece()
def hx_pier_12(m):
    """Pier span, 12 m along X and 4 m wide, walking surface at y=0, lattice sides below it."""
    w, d = 2.0, 2.6
    for z in (-w, w):
        for y in (-0.12, -d):
            m.box("yellow", (12, 0.24, 0.24), (0, y, z), bevel=0, color=YEL)
        for i in range(4):
            x = -6 + 3 * i
            m.beam("yellow", (x, -d, z), (x + 1.5, -0.12, z), 0.13, color=YEL)
            m.beam("yellow", (x + 1.5, -0.12, z), (x + 3, -d, z), 0.13, color=YEL)
            m.beam("yellow", (x, -d, z), (x, -0.12, z), 0.1, color=OLD)
    for i in range(5):
        x = -6 + 3 * i
        for y in (-0.2, -d):
            m.beam("steel_dark", (x, y, -w), (x, y, w), 0.16)
    m.box("grating", (12, 0.03, 4), (0, -0.015, 0), bevel=0)
    for z in (-1.75, 1.75):  # cargo rail
        m.box("steel", (12, 0.1, 0.12), (0, 0.05, z), bevel=0)
    m.collide((12, 0.24, 4.2), (0, -0.12, 0)).collide((12, 0.3, 4.2), (0, -d, 0))


@piece()
def hx_pylon(m):
    """Lattice leg 1.6 m square, 12 m tall, hanging down from y=0. Sink the spare length into the ground."""
    lattice(m, 1.6, -12, 0, "yellow", OLD, 8)
    m.collide((1.8, 12, 1.8), (0, -6, 0))


@piece()
def hx_mast(m):
    """Floodlight mast, 14 m."""
    lattice(m, 1.1, 0, 13, "steel", 0.8, 10, 0.09, 0.045, 0.6)
    m.box("concrete", (2, 0.4, 2), (0, 0.2, 0), bevel=0.05)
    m.box("steel_dark", (2.6, 0.16, 0.16), (0, 13.1, 0.1), bevel=0)
    for x in (-1.0, 0, 1.0):
        m.box("steel_dark", (0.75, 0.55, 0.3), (x, 13.4, 0.25), rx(35))
        m.box("lamp_cool", (0.62, 0.42, 0.02), np.array([x, 13.4, 0.25]) + rx(35) @ np.array([0, 0, 0.16]), rx(35), bevel=0)
    m.sphere("lamp_red", 0.14, (0, 14.0, 0), seg=8, rings=4)
    m.collide((1.2, 13, 1.2), (0, 6.5, 0))


@piece()
def hx_conveyor(m):
    """Belt gallery 20 m long, from the origin up to (0, 9, -17.9). Turn it to aim it."""
    q = align_y((0, 9, -17.86))
    b = Mesh()
    L = 20.0
    for x in (-0.9, 0.9):
        for z in (-0.6, 0.6):
            b.box("yellow", (0.14, L, 0.14), (x, L / 2, z), bevel=0, color=YEL)
        for i in range(10):
            b.beam("yellow", (x, 2 * i, -0.6), (x, 2 * i + 1, 0.6), 0.08, color=OLD)
            b.beam("yellow", (x, 2 * i + 1, 0.6), (x, 2 * i + 2, -0.6), 0.08, color=OLD)
    b.box("rubber", (1.3, L + 1, 0.08), (0, L / 2, -0.1), bevel=0)
    g = np.random.default_rng(4)
    for i in range(60):
        s = 0.18 + 0.3 * g.random()
        b.box("concrete", (s, s, s), ((g.random() - 0.5) * 0.9, L * g.random(), 0.05), ry(90 * g.random()) @ rz(90 * g.random()), color=0.45, bevel=0.04)
    for i in range(5):
        if i % 2:
            b.box("white_panel", (2.2, 3.7, 0.08), (0, 2 + 4 * i, 0.95), bevel=0.01, color=0.7)
    b.collide((2, L, 1.3), (0, L / 2, 0))
    lo = q @ np.array([0, 0, 1.0])
    m.merge(b, rot=q if lo[1] > 0 else q @ ry(180))
    for f, h in ((0.45, 4.05), (0.9, 8.1)):
        for x in (-1.1, 1.1):
            m.beam("steel_dark", (x * 1.6, 0, -17.86 * f), (x, h, -17.86 * f), 0.18)


def silo(m, mat, r=1.3, h=6.5):
    m.lathe(mat, [(0, 0.9), (r * 0.6, 0.95), (r, 1.5), (r, h - 0.6), (r * 0.6, h - 0.05), (0, h)], seg=20, color=0.85, crease=60)
    for y in (1.7, 3.2, 4.7, h - 0.7):
        m.lathe("steel_dark", [(r, -0.05), (r + 0.06, -0.05), (r + 0.06, 0.05), (r, 0.05)], (0, y, 0), seg=20)
    for i in range(4):
        q = ry(90 * i + 45)
        m.beam("steel_dark", q @ np.array([r, 0, 0]), q @ np.array([r, 1.8, 0]), 0.16)
    m.rod("steel", (0, h, 0), (0, h + 0.7, 0), 0.12, seg=8, caps=True)
    m.collide((r * 1.8, h, r * 1.8), (0, h / 2, 0))


silo(KIT.add("hx_silo_white", Mesh()), "white_panel")
silo(KIT.add("hx_silo_rust", Mesh()), "rust")


def ball(m, mat):
    m.sphere(mat, 3.4, (0, 4.6, 0), seg=28, rings=14, color=0.85)
    m.lathe("steel_dark", [(3.38, -0.12), (3.52, -0.12), (3.52, 0.12), (3.38, 0.12)], (0, 4.6, 0), seg=28)
    for i in range(8):
        q = ry(45 * i)
        m.rod("steel_dark", q @ np.array([3.45, 0, 0]), q @ np.array([3.35, 4.6, 0]), 0.13, seg=8)
        m.rod("steel_dark", q @ np.array([3.45, 0.3, 0]), ry(45) @ q @ np.array([3.4, 3.6, 0]), 0.05, seg=5)
    m.cyl("steel", 0.5, 0.5, (0, 7.9, 0), seg=12)
    m.collide((6.4, 8, 6.4), (0, 4, 0))


ball(KIT.add("hx_ball_white", Mesh()), "white_panel")
ball(KIT.add("hx_ball_rust", Mesh()), "rust")


@piece()
def hx_pipe_rack_8(m):
    """Low rack of fat pipes, 8 m along X."""
    for x in (-3.9, 0):
        m.box("steel_dark", (0.2, 1.9, 0.2), (x, 0.95, -0.9), bevel=0)
        m.box("steel_dark", (0.2, 1.9, 0.2), (x, 0.95, 0.9), bevel=0)
        for y in (0.5, 1.3):
            m.box("steel_dark", (0.16, 0.14, 1.9), (x, y, 0), bevel=0)
    for y, row in ((0.77, ("rust", "red", "steel")), (1.57, ("white_panel", "rust", "red"))):
        for i, c in enumerate(row):
            z = -0.6 + 0.6 * i
            m.rod(c, (-4, y, z), (4, y, z), 0.2, seg=12, color=0.85)
            flange(m, (1.5 - i, y, z), 0.19, 0)
    m.collide((8, 1.9, 2), (0, 0.95, 0))


@piece()
def hx_cabin(m):
    """Yellow site cabin with lit windows, 6 x 2.6 x 2.4 m."""
    m.box("yellow", (6, 2.4, 2.4), (0, 1.5, 0), bevel=0.06, color=YEL, solid=True)
    m.box("steel_dark", (6.1, 0.12, 2.5), (0, 2.75, 0), bevel=0.02)
    for x in (-2.6, 2.6):
        m.box("steel_dark", (0.4, 0.3, 2.3), (x, 0.15, 0), bevel=0)
    for s in (-1, 1):
        for i in range(4):
            m.box("steel_dark", (1.0, 0.8, 0.04), (-2.1 + 1.4 * i, 1.8, s * 1.2), bevel=0.01)
            m.box("window_warm", (0.88, 0.68, 0.05), (-2.1 + 1.4 * i, 1.8, s * 1.205), bevel=0)
        for i in range(12):
            m.box("yellow", (0.06, 0.7, 0.03), (-2.75 + 0.5 * i, 0.85, s * 1.21), bevel=0, color=OLD)


@piece()
def hx_skip(m):
    """Ore skip full of broken rock."""
    m.prism("rust", [(-1.7, 0), (1.7, 0), (2.1, 1.5), (-2.1, 1.5)], 1.9, (0, 0.25, 0.95), rx(-90), color=0.9)
    m.box("yellow", (4.3, 0.14, 2.05), (0, 1.75, 0), color=YEL)
    g = np.random.default_rng(6)
    for _ in range(26):
        s = 0.3 + 0.5 * g.random()
        m.box("concrete", (s, s * 0.8, s), ((g.random() - 0.5) * 3.5, 1.78 + 0.2 * g.random(), (g.random() - 0.5) * 1.5),
              rx(90 * g.random()) @ rz(90 * g.random()), bevel=0.08, color=0.42)
    m.collide((4.2, 1.9, 2.0), (0, 0.95, 0))


def boulder(m, seed):
    g = np.random.default_rng(seed)
    k = g.normal(size=(5, 3))
    ph = g.random(5) * 6

    def f(u, v):
        a, b = 2 * math.pi * u, math.pi * (v - 0.5)
        d = np.array([math.cos(a) * math.cos(b), math.sin(b), math.sin(a) * math.cos(b)])
        r = 1 + 0.16 * sum(math.sin(1.6 * (k[i] @ d) + ph[i]) for i in range(5)) / 1.6
        return d * r * [1.2, 0.75, 1.0] + [0, 0.35, 0]
    m.sheet("concrete", f, 14, 9, color=0.42, both=False)
    P, N, U, C, I = m.parts["concrete"][0]
    if (N * (P - [0, 0.35, 0])).sum() < 0:
        m.parts["concrete"][0] = (P, -N, U, C, I)
    m.collide((1.8, 1.0, 1.5), (0, 0.45, 0))


for _i in range(3):
    boulder(KIT.add(f"hx_rock_{'abc'[_i]}", Mesh()), 70 + _i)


# ---------------------------------------------------------------- props
@piece(far=90)
def hp_bunk(m):
    """Two-high bunk 2.1 x 0.95 m, long side to +Z. Sleep in the lower one."""
    for x in (-1.05, 1.05):
        for z in (-0.44, 0.44):
            m.box("yellow", (0.07, 1.95, 0.07), (x, 0.975, z), bevel=0.01, color=YEL)
    for y, c in ((0.42, "blanket_blue"), (1.45, "leather")):
        m.box("steel_dark", (2.1, 0.08, 0.9), (0, y - 0.08, 0), bevel=0.01)
        m.box("linen", (2.0, 0.14, 0.84), (0, y + 0.03, 0), bevel=0.05, color=0.8)
        m.box(c, (1.35, 0.06, 0.88), (0.3, y + 0.11, 0), bevel=0.028)
        m.box("linen", (0.42, 0.12, 0.6), (-0.74, y + 0.15, 0), rz(6), bevel=0.055)
    m.rod("yellow", (-0.6, 1.75, 0.44), (1.05, 1.75, 0.44), 0.018, color=YEL)
    for i in range(4):
        m.rod("yellow", (0.75, 0.35 + 0.3 * i, 0.47), (1.05, 0.35 + 0.3 * i, 0.47), 0.016, color=YEL)
    m.collide((2.15, 1.9, 0.95), (0, 0.95, 0))


@piece(far=90)
def hp_table(m):
    """Mess table with fixed benches, 2.4 m."""
    m.box("steel", (2.4, 0.05, 0.85), (0, 0.76, 0), bevel=0.012)
    for x in (-0.85, 0.85):
        m.box("yellow", (0.09, 0.74, 0.09), (x, 0.37, 0), color=YEL)
        m.box("yellow", (0.09, 0.07, 1.7), (x, 0.2, 0), color=YEL)
        for z in (-0.78, 0.78):
            m.box("yellow", (0.07, 0.24, 0.07), (x, 0.31, z), color=YEL)
    for z in (-0.78, 0.78):
        m.box("timber", (2.4, 0.05, 0.34), (0, 0.455, z), bevel=0.012)
    for x, z, c in ((-0.7, 0.2, "red"), (0.1, -0.22, "white"), (0.8, 0.15, "teal")):
        m.cyl(c, 0.042, 0.1, (x, 0.785, z), seg=12)
    m.lathe("steel", [(0.1, 0), (0.16, 0.05), (0.15, 0.05), (0.09, 0.01), (0, 0.01)], (0.35, 0.785, 0.15), seg=16)
    m.collide((2.4, 0.8, 0.9), (0, 0.4, 0)).collide((2.4, 0.48, 1.9), (0, 0.24, 0))


@piece(far=90)
def hp_counter(m):
    """Shop counter with a cage and shelves behind, 3.6 m. Stand at +Z to buy."""
    m.box("steel_dark", (3.6, 1.0, 0.7), (0, 0.5, 0), bevel=0.02)
    m.box("timber_dark", (3.7, 0.06, 0.8), (0, 1.03, 0), bevel=0.015)
    for x in (-1.8, 1.8):
        m.box("yellow", (0.09, 2.9, 0.09), (x, 1.45, 0.3), color=YEL)
    m.box("yellow", (3.7, 0.4, 0.09), (0, 2.75, 0.3), bevel=0.01, color=YEL)
    m.text("black", "STORES", 0.22, (0, 2.64, 0.346), depth=0.006, track=0.25)
    for i in range(13):
        if not 4 <= i <= 8:
            m.rod("steel", (-1.8 + 0.3 * i, 1.06, 0.3), (-1.8 + 0.3 * i, 2.55, 0.3), 0.009, seg=5)
    for i in range(5):
        for s in (-1, 1):
            m.rod("steel", (s * 1.8, 1.25 + 0.28 * i, 0.3), (s * 0.75, 1.25 + 0.28 * i, 0.3), 0.009, seg=5)
    g = np.random.default_rng(12)
    for y in (0.5, 1.1, 1.7, 2.3):
        m.box("steel", (3.6, 0.03, 0.45), (0, y, -1.75), bevel=0)
        x = -1.7
        while x < 1.5:
            w, h = 0.18 + 0.3 * g.random(), 0.15 + 0.3 * g.random()
            c = ("red", "yellow", "steel_dark", "white", "teal", "orange", "rust")[g.integers(7)]
            if g.random() < 0.3:
                m.cyl(c, w / 2.6, h, (x + w / 2, y + 0.015, -1.75), seg=12)
            else:
                m.box(c, (w, h, 0.3), (x + w / 2, y + 0.015 + h / 2, -1.75), bevel=0.015)
            x += w + 0.05
    for x in (-1.8, 0, 1.8):
        m.box("steel_dark", (0.05, 2.4, 0.45), (x, 1.2, -1.75), bevel=0)
    m.collide((3.7, 2.95, 0.8), (0, 1.475, 0)).collide((3.7, 2.6, 0.5), (0, 1.3, -1.75))


@piece(far=90)
def hp_job_board(m):
    """Steel board with paper slips and one lit screen. Hang it with its back on a wall at z=0."""
    m.box("yellow", (2.2, 1.3, 0.05), (0, 1.75, 0.03), bevel=0.015, color=YEL)
    m.box("steel_dark", (2.08, 1.18, 0.02), (0, 1.75, 0.055), bevel=0)
    m.text("paint_white", "WORK", 0.13, (-0.96, 2.14, 0.066), depth=0.003, align="l", track=0.2)
    m.box("black", (0.8, 0.86, 0.05), (0.58, 1.68, 0.075), bevel=0.012)
    m.box("screen_lit", (0.7, 0.74, 0.01), (0.58, 1.7, 0.1), bevel=0, color=0.6)
    for i in range(5):
        m.box("black", (0.3 + 0.07 * (i % 3), 0.022, 0.003), (0.42 + 0.035 * (i % 3), 1.95 - 0.11 * i, 0.107), bevel=0)
    g = np.random.default_rng(3)
    for i in range(3):
        for j in range(3):
            m.box("paint_white", (0.27, 0.2, 0.003), (-0.8 + 0.34 * i, 1.92 - 0.26 * j, 0.068), rz(8 * (g.random() - 0.5)), bevel=0,
                  color=("#E8DFC8", "#D9C48A", "#D8D6D0")[g.integers(3)])
            m.sphere("red", 0.012, (-0.8 + 0.34 * i, 2.0 - 0.26 * j, 0.072), seg=6, rings=3)
    m.collide((2.2, 1.3, 0.1), (0, 1.75, 0.05))


@piece(far=120)
def hp_desk(m):
    """Furnace control desk: gauges, levers and a sloped top. Stand at +Z."""
    m.box("steel_dark", (2.4, 0.85, 0.6), (0, 0.425, -0.1), bevel=0.03)
    m.box("wall_panel_dark", (2.4, 0.06, 0.7), (0, 0.95, -0.05), rx(18), bevel=0.02)
    m.box("wall_panel_dark", (2.4, 0.75, 0.14), (0, 1.4, -0.38), rx(-8), bevel=0.02)
    for i in range(6):
        gauge(m, (-0.98 + 0.27 * i, 1.45, -0.31), 0.11, 70 - 31 * i)
    m.box("screen_lit", (0.5, 0.4, 0.01), (0.85, 1.42, -0.3), rx(-8), bevel=0, color=0.6)
    for i in range(5):
        x = -0.9 + 0.22 * i
        m.rod("steel_bright", (x, 0.97, 0), (x, 1.14, -0.05 + 0.03 * (i % 3)), 0.011)
        m.sphere("red" if i % 2 else "yellow", 0.03, (x, 1.15, -0.05 + 0.03 * (i % 3)), seg=8, rings=5)
    for i in range(8):
        m.cyl(("lamp_green", "lamp_amber", "lamp_green", "lamp_red")[i % 4], 0.014, 0.012, (0.35 + 0.1 * i, 0.985, -0.05), seg=8)
    valve(m, (0.0, 0.5, 0.36), 0.17)
    m.collide((2.4, 1.75, 0.85), (0, 0.875, -0.1))


@piece(far=90)
def hp_stove(m):
    """Pot stove with a flue to the ceiling: the warmest spot in the mess."""
    m.lathe("rust", [(0.34, 0.2), (0.42, 0.3), (0.42, 1.0), (0.3, 1.15), (0.12, 1.2)], seg=20)
    m.cyl("steel_dark", 0.12, 2.75, (0, 1.18, 0), seg=12)
    m.box(HOT, (0.26, 0.16, 0.02), (0, 0.62, 0.42), bevel=0)
    for x in (-0.08, 0, 0.08):
        m.box("black", (0.025, 0.18, 0.03), (x, 0.62, 0.425), bevel=0)
    for a in range(3):
        m.rod("black", ry(120 * a) @ np.array([0.3, 0, 0]), ry(120 * a) @ np.array([0.3, 0.3, 0]), 0.03)
    m.cyl("steel", 0.13, 0.2, (0.14, 1.13, 0.12), seg=14)
    m.collide((0.8, 1.9, 0.8), (0, 0.95, 0))


@piece(far=70)
def hp_extinguisher(m):
    m.lathe("red", [(0, 0), (0.085, 0), (0.09, 0.03), (0.09, 0.44), (0.05, 0.52), (0.025, 0.55), (0, 0.55)], seg=16)
    m.lathe("steel_dark", [(0.091, 0.1), (0.094, 0.1), (0.094, 0.14), (0.091, 0.14)], seg=16)
    m.box("black", (0.03, 0.05, 0.16), (0, 0.58, 0.03))
    m.tube("rubber", smooth_path([(0, 0.55, 0.06), (0.09, 0.5, 0.09), (0.11, 0.3, 0.05), (0.1, 0.12, 0.03)]), 0.012, seg=6)
    m.collide((0.2, 0.6, 0.2), (0, 0.3, 0))


@piece(far=60)
def hp_toolbox(m):
    m.box("red", (0.5, 0.22, 0.26), (0, 0.11, 0), bevel=0.015)
    m.box("red", (0.51, 0.06, 0.27), (0, 0.23, 0), bevel=0.015, color=0.8)
    m.tube("steel_bright", [(-0.12, 0.25, 0), (-0.12, 0.32, 0), (0.12, 0.32, 0), (0.12, 0.25, 0)], 0.01, seg=6)


@piece(far=60)
def hp_bucket(m):
    m.lathe("steel_dark", [(0, 0.0), (0.12, 0.0), (0.16, 0.3), (0.17, 0.3), (0.17, 0.31), (0.15, 0.31), (0.11, 0.02), (0, 0.02)], seg=20)
    m.tube("steel", [(0.16, 0.29, 0), (0.12, 0.2, 0.12), (0, 0.16, 0.19), (-0.12, 0.2, 0.12), (-0.16, 0.29, 0)], 0.006, seg=5)


@piece(far=160)
def hp_ingots(m):
    """Pallet of stacked metal bars."""
    for x in (-0.5, 0, 0.5):
        m.box("timber", (0.1, 0.12, 1.1), (x, 0.06, 0), bevel=0.01)
    for k in range(4):
        for i in range(5):
            at = (-0.48 + 0.24 * i, 0.19 + 0.14 * k, 0) if k % 2 == 0 else (0, 0.19 + 0.14 * k, -0.42 + 0.21 * i)
            m.box("steel_bright" if (i + k) % 4 else "gold_foil", (0.19, 0.13, 1.05) if k % 2 == 0 else (1.15, 0.13, 0.17), at, bevel=0.03, color=0.75)
    m.collide((1.25, 0.72, 1.1), (0, 0.36, 0))


@piece(far=160)
def hp_scale(m):
    """Weigh plate 2.6 m square with a big public dial at the back. Set crates on it; read the dial from +Z."""
    m.box("steel_dark", (2.6, 0.08, 2.6), (0, 0.04, 0), bevel=0.02)
    m.box("steel", (2.4, 0.02, 2.4), (0, 0.085, 0), bevel=0.005, color=0.7)
    for s in (-1, 1):
        m.box("yellow", (2.6, 0.012, 0.12), (0, 0.092, s * 1.22), bevel=0, color=YEL)
        m.box("yellow", (0.12, 0.012, 2.3), (s * 1.22, 0.092, 0), bevel=0, color=YEL)
    m.box("yellow", (0.3, 2.0, 0.2), (0, 1.0, -1.4), bevel=0.02, color=YEL)
    gauge(m, (0, 2.3, -1.36), 0.5, 65)
    m.collide((2.6, 0.09, 2.6), (0, 0.045, 0)).collide((0.4, 2.8, 0.24), (0, 1.4, -1.4))


@piece(far=200)
def hp_ladle(m):
    """Crucible of melt on a wheeled frame."""
    m.lathe("rust", [(0, 0.45), (0.5, 0.45), (0.72, 0.65), (0.85, 1.6), (0.92, 1.6), (0.92, 1.72), (0.76, 1.72), (0.74, 1.5)], seg=24)
    m.cyl(HOT, 0.75, 0.02, (0, 1.52, 0), seg=24)
    for s in (-1, 1):
        m.box("yellow", (0.14, 0.14, 2.3), (s * 1.0, 0.45, 0), color=YEL)
        m.beam("yellow", (s * 1.0, 0.45, 0), (s * 1.0, 1.35, 0), 0.16, color=YEL)
        for z in (-0.95, 0.95):
            m.rod("steel_dark", (s * 1.0 - 0.06, 0.2, z), (s * 1.0 + 0.06, 0.2, z), 0.2, seg=14, caps=True)
    for z in (-1.1, 1.1):
        m.box("yellow", (2.1, 0.14, 0.14), (0, 0.45, z), color=YEL)
    m.collide((2.2, 1.75, 2.3), (0, 0.875, 0))


@piece(far=200)
def hp_fuel_pump(m):
    """Fuel post for the pad: gauge, hose and a big valve. Stand at +Z."""
    m.box("concrete", (1.6, 0.16, 1.1), (0, 0.08, 0), bevel=0.03)
    m.box("yellow", (1.0, 1.9, 0.6), (0, 1.1, 0), bevel=0.04, color=YEL)
    m.box("steel_dark", (0.84, 0.5, 0.04), (0, 1.65, 0.3), bevel=0.01)
    gauge(m, (-0.22, 1.65, 0.32), 0.15, 35)
    gauge(m, (0.18, 1.65, 0.32), 0.15, -50)
    m.text("black", "FUEL", 0.2, (0, 1.14, 0.301), depth=0.005, track=0.2)
    valve(m, (-0.2, 0.75, 0.5), 0.16)
    m.tube("rubber", smooth_path([(0.5, 1.4, 0), (0.8, 1.3, 0.1), (0.85, 0.6, 0.2), (0.7, 0.24, 0.4), (0.3, 0.2, 0.5)]), 0.06, seg=8)
    m.collide((1.6, 2.05, 1.1), (0, 1.02, 0))


@piece(far=200)
def hp_ore_cart(m):
    """Mine cart on rail wheels, 1.9 m along X, heaped with ore."""
    m.prism("rust", [(-0.75, 0), (0.75, 0), (0.95, 0.8), (-0.95, 0.8)], 1.0, (0, 0.38, 0.5), rx(-90), color=0.8)
    m.box("yellow", (2.0, 0.08, 1.1), (0, 1.17, 0), color=YEL)
    m.box("steel_dark", (1.7, 0.12, 0.7), (0, 0.32, 0), bevel=0)
    for x in (-0.55, 0.55):
        for z in (-0.42, 0.42):
            m.rod("steel_dark", (x, 0.18, z - 0.04), (x, 0.18, z + 0.04), 0.18, seg=12, caps=True)
    g = np.random.default_rng(8)
    for i in range(14):
        r = 0.18 + 0.25 * g.random()
        m.box("glow_hot" if i == 3 else "concrete", (r, r, r), ((g.random() - 0.5) * 1.5, 1.17 + 0.12 * g.random(), (g.random() - 0.5) * 0.7),
              rx(90 * g.random()) @ rz(90 * g.random()), bevel=0.05, color=0.4)
    m.collide((2.0, 1.3, 1.1), (0, 0.65, 0))


@piece(far=250)
def hx_plates(m):
    """Stack of hull plates cut from a ship, 3.4 x 2.2 m."""
    g = np.random.default_rng(14)
    for x in (-1.2, 1.2):
        m.box("timber", (0.2, 0.16, 2.2), (x, 0.08, 0), bevel=0.01)
    for i in range(9):
        c = ("white_panel", "rust", "wall_panel_dark", "yellow", "orange_panel", "steel_dark")[g.integers(6)]
        m.box(c, (2.8 + 0.7 * g.random(), 0.07, 1.8 + 0.5 * g.random()), (0.2 * g.random(), 0.2 + 0.085 * i, 0.15 * g.random()), ry(8 * (g.random() - 0.5)),
              bevel=0, color=0.75)
    m.collide((3.4, 0.95, 2.2), (0, 0.475, 0))


@piece()
def hx_rack(m):
    """Warehouse rack 8 m long, 1.5 m deep and 6 m high, loaded with crates and bars."""
    g = np.random.default_rng(23)
    for x in (-4, -1.33, 1.33, 4):
        for z in (-0.7, 0.7):
            m.box("blue_grey", (0.1, 6, 0.1), (x, 3, z), bevel=0)
        for y in (0.6, 2.4, 4.2):
            m.beam("blue_grey", (x, y, -0.7), (x, y + 1.4, 0.7), 0.05)
    for y in (0.15, 2.1, 4.05):
        for z in (-0.7, 0.7):
            m.box("yellow", (8, 0.14, 0.06), (0, y, z), bevel=0, color=YEL)
        m.box("grating", (8, 0.02, 1.4), (0, y + 0.08, 0), bevel=0)
        for i in range(6):
            if g.random() < 0.18:
                continue
            c = ("orange", "white", "green", "teal", "rust", "timber")[g.integers(6)]
            h = 0.7 + 0.8 * g.random()
            x = -3.35 + 1.34 * i
            m.box(c, (1.1, h, 1.2), (x, y + 0.1 + h / 2, 0), bevel=0.03, color=0.75)
            for z in (-0.61, 0.61):
                m.box("paint_white", (0.3, 0.2, 0.01), (x + 0.2, y + 0.1 + h * 0.6, z), bevel=0)
                m.box("steel_dark", (1.12, 0.06, 0.02), (x, y + 0.1 + h * 0.3, z), bevel=0)
    m.collide((8.1, 6, 1.5), (0, 3, 0))


@piece()
def hx_tunnel_set(m):
    """Yellow steel support for a mine tunnel 5 m wide and 4 m high, running along X."""
    for z in (-2.35, 2.35):
        m.box("yellow", (0.2, 3.6, 0.2), (0, 1.8, z), bevel=0.01, color=OLD)
        m.beam("yellow", (0, 2.7, z), (0, 3.5, z * 0.62), 0.14, color=OLD)
        m.box("steel_dark", (0.5, 0.06, 0.4), (0, 0.03, z), bevel=0)
    m.box("yellow", (0.22, 0.24, 5.0), (0, 3.6, 0), bevel=0.01, color=OLD)
    caged_lamp(m, (0, 3.48, 0))


stair(KIT.add("hw_stair_3", Mesh()), 3.0, 4.2)

ROOF_R = 4.6


@piece()
def hx_turbine(m):
    """Three-blade wind turbine, 22 m to the hub, facing +Z. For Oru, where the wind never stops."""
    m.lathe("wall_panel", [(0.75, 0), (0.42, 22)], seg=14, color=0.85)
    m.cyl("concrete", 1.8, 0.5, seg=14)
    m.box("wall_panel", (1.0, 1.1, 2.6), (0, 22.4, -0.2), bevel=0.15, color=0.85)
    m.sphere("steel_dark", 0.5, (0, 22.4, 1.4), seg=12, rings=8)
    for i in range(3):
        q = rz(120 * i + 17)
        for a, b, w in ((0.4, 3.5, 0.9), (3.4, 7, 0.75), (6.9, 10.5, 0.45)):
            m.box("wall_panel", (w, b - a, 0.1), q @ np.array([0, (a + b) / 2, 0]) + [0, 22.4, 1.45], q @ ry(14), bevel=0.03, color=0.8)
        m.box("yellow", (0.4, 0.6, 0.12), q @ np.array([0, 10.2, 0]) + [0, 22.4, 1.45], q @ ry(14), bevel=0, color=YEL)
    m.sphere("lamp_red", 0.14, (0, 23.1, -1), seg=8, rings=4)
    m.collide((1.3, 22, 1.3), (0, 11, 0))


@piece()
def hw_vault_4(m):
    """Storm vault, 4 m along X: a round steel roof 9 m across on the floor line, ribbed inside and out."""
    turn = rz(-90)  # spin axis onto +X
    t = np.radians(np.linspace(0, 180, 25))
    arc = lambda r: np.column_stack([0 * t, r * np.sin(t), r * np.cos(t)])
    for r, mat, side in ((ROOF_R - 0.1, "wall_panel_dark", -1), (ROOF_R, "plate_rust", 1)):
        m.sheet(mat, lambda u, v, r=r: ((u - 0.5) * 4, r * math.sin(math.pi * v), r * math.cos(math.pi * v)), 1, 24, color=0.75)
    for x in (-1.9, 0, 1.9):
        m.tube("yellow", arc(ROOF_R - 0.16) + [x, 0, 0], 0.09, seg=6, caps=False, color=YEL)
        m.tube("steel_dark", arc(ROOF_R + 0.04) + [x, 0, 0], 0.08, seg=5, caps=False)
    for s in (-1, 1):
        m.collide((4, 3.0, 0.5), (0, 1.5, s * 4.45))
        m.collide((4, 0.3, 2.9), (0, 3.65, s * 2.6), rx(s * 38))
    m.collide((4, 0.3, 3.0), (0, 4.6, 0))


# ---------------------------------------------------------------- putting rooms and yards together
SIDES = {"n": (0, -1), "s": (0, 1), "w": (-1, 0), "e": (1, 0)}
INWARD = {"n": 0, "s": 180, "w": 90, "e": -90}  # yaw that turns a wall's front into the cell


def rooms(p, plan, x0, z0, y, openings, floors, lamps=None):
    """Builds rooms from a plan: one letter per 4 m cell, "." for outside, "C" for corridors.

    Rows run north to south from (x0, z0), the north-west corner. `openings` maps (column, row, side) to a piece, or
    to (piece, door name); the piece "none" leaves the side open. `floors` maps a letter to a floor piece. `lamps` is a light energy for every other cell.
    Returns the trim, for the caller to add signs and roof gear to before own_mesh().
    """
    room = lambda i, j: plan[j][i] if 0 <= j < len(plan) and 0 <= i < len(plan[0]) and plan[j][i] != "." else None
    posts, trim, top = set(), Mesh(), y + 4
    for j in range(len(plan)):
        for i in range(len(plan[0])):
            r = room(i, j)
            if not r:
                continue
            x, z = x0 + 2 + 4 * i, z0 + 2 + 4 * j
            p.put(floors.get(r, "hw_floor_grate"), (x, y, z))
            p.put("hw_ceiling_duct" if r == "C" else "hw_ceiling", (x, top, z))
            p.put("hw_roof", (x, top + 0.45, z))
            if lamps and (i + j) % 2 == 0:
                p.light((x, top - 0.65, z), "#FFC98A", lamps, 8.5, far=45)
            for s, (di, dj) in SIDES.items():
                o = room(i + di, j + dj)
                if o == r or (o and r != "C" and (o == "C" or s in "ne")):
                    continue  # same room, or the neighbour builds this wall
                at = (x + 2 * di, y, z + 2 * dj)
                yaw = INWARD[s]
                spec = openings.get((i, j, s))
                name, door = spec if isinstance(spec, tuple) else (spec, None)
                if not name:
                    name = {"n": "hw_wall_pipes", "s": "hw_wall_gear"}.get(s, "hw_wall") if r == "C" else "hw_wall_grey" if r in "BM" else "hw_wall"
                if name != "none":
                    p.put(name, at, yaw)
                if door:
                    along = (1.45, 0, 0) if dj else (0, 0, 1.45)
                    p.moving(door, "door", KIT.pieces["hw_door_leaf"], at, along, 0.9, yaw=yaw, radius=2.2)
                for q in (-2, 2):
                    posts.add((x + 2 * di + q * abs(dj), z + 2 * dj + q * abs(di)))
                if not o:
                    p.put("hw_skirt", at, yaw + 180)
                    size = (4.36, 0.62, 0.36) if dj else (0.36, 0.62, 4.36)
                    trim.box("yellow", size, (at[0], top + 0.25, at[2]), bevel=0.03, color=OLD)
    for x, z in sorted(posts):
        p.put("hw_post", (x, y, z))
    return trim


def rail(p, x0, x1, z0, z1, y, skip=()):
    """Rail along a straight edge; `skip` holds (from, to) gaps measured along it."""
    n = math.hypot(x1 - x0, z1 - z0)
    d = np.array([(x1 - x0) / n, 0, (z1 - z0) / n])
    cuts, at = [], 0.0
    for a, b in sorted(skip):
        cuts.append((at, a))
        at = b
    cuts.append((at, n))
    for a, b in cuts:
        k = max(1, round((b - a) / 4))
        for i in range(k if b - a > 0.05 else 0):
            c = a + (b - a) * (i + 0.5) / k
            p.put("hx_rail_4", np.array([x0, y, z0]) + d * c, yaw=math.degrees(math.atan2(-d[2], d[0])), scale=((b - a) / k / 4, 1, 1))


# What bare ground looks like on each moon: material and tint
GROUND = {"hale": ("concrete", 0.36), "oru": ("cliff", (0.8, 0.72, 0.62)), "sill": ("paint_white", (0.55, 0.66, 0.78))}


def ground(p, moon, w, d, at=(0, 0), hole=None, seed=2, rough=1.0):
    """Flat yard w x d m centred on `at`, top at y=0, and rough ground round it for pictures only.
    `hole` is (x0, x1, z0, z1) left open for a shaft."""
    mat, tint = GROUND[moon]
    cx, cz = at
    x0, x1, z0, z1 = cx - w / 2, cx + w / 2, cz - d / 2, cz + d / 2
    parts = [(x0, x1, z0, z1)]
    if hole:
        a, b, c, e = hole
        parts = [(x0, a, z0, z1), (b, x1, z0, z1), (a, b, z0, c), (a, b, e, z1)]
    m = Mesh()
    for a, b, c, e in parts:
        m.slab(mat, a, b, -0.6, 0.0, c, e, bevel=0, color=tint, skip="-y")
        p.collide((b - a, 1.0, e - c), ((a + b) / 2, -0.5, (c + e) / 2))
    p.own_mesh("yard", m, group="standin_terrain", solid=False)
    g = np.random.default_rng(seed)
    k = [(g.normal(size=2) * s, g.random() * 6, a * rough) for s, a in ((0.02, 5), (0.03, 3.5), (0.06, 1.4), (0.09, 0.9), (0.2, 0.35)) for _ in range(3)]

    def f(u, v):
        x, z = cx + 480 * (u - 0.5), cz + 480 * (v - 0.5)
        out = max(abs(x - cx) - w / 2 + 6, abs(z - cz) - d / 2 + 6, 0)
        return x, min(out / 60, 1) * (sum(a * math.sin(q[0] * x + q[1] * z + t) for q, t, a in k) - 4 * rough) - 0.12, z
    s = Mesh()
    s.sheet(mat, f, 80, 80, color=tint, both=False)
    P, N, U, C, I = s.parts[mat][0]
    if hole:  # drop the triangles over the shaft
        q = P.reshape(-1, 3)[I].mean(1)
        I = I[~((np.abs(q[:, 0] - (hole[0] + hole[1]) / 2) < 9) & (np.abs(q[:, 2] - (hole[2] + hole[3]) / 2) < 9))]
    s.parts[mat][0] = (P, N * np.sign(np.median(N.reshape(-1, 3)[:, 1])), U, C, I)
    p.own_mesh("ground", s, group="standin_terrain", solid=False)


def landing(p, cx, cz, w=44.0, d=40.0, n=1, y=0.25, spawns=True):
    """Landing pad with edge lamps and a number. People arrive on the north edge."""
    m = Mesh()
    m.slab("pad_slab", cx - w / 2, cx + w / 2, y - 0.6, y, cz - d / 2, cz + d / 2, bevel=0, solid=True)
    for s in (-1, 1):
        m.box("yellow", (w - 1.4, 0.006, 0.3), (cx, y + 0.006, cz + s * (d / 2 - 0.7)), bevel=0, color=YEL)
        m.box("yellow", (0.3, 0.006, d - 1.4), (cx + s * (w / 2 - 0.7), y + 0.006, cz), bevel=0, color=YEL)
        for i in range(7):
            m.cyl("lamp_amber", 0.1, 0.05, (cx + (i / 6 - 0.5) * (w - 0.7), y, cz + s * (d / 2 - 0.35)), seg=8)
            m.cyl("lamp_amber", 0.1, 0.05, (cx + s * (w / 2 - 0.35), y, cz + (i / 6 - 0.5) * (d - 0.7)), seg=8)
    r = min(w, d) * 0.36
    m.lathe("paint_white", [(r + 0.35, y + 0.012), (r, y + 0.012)], (cx, 0, cz), seg=64)
    m.text("paint_white", str(n), r * 0.35, (cx, y + 0.01, cz + r * 0.18), rx(-90), depth=0.006)
    p.own_mesh(f"pad_{n}_deck", m)
    p.volume(f"pad_{n}", "pad", (cx, 15, cz), (w, 30, d))
    p.spawn(f"pad_{n}", (cx, y, cz), 0)


def arrive(p, x, z, yaw=0.0, n=4):
    """Where people appear: four spots in a row along X. Call it before landing() so the first spawn is on foot."""
    for i in range(n):
        p.spawn(f"arrive_{i + 1}", (x + 1.5 * i, 0, z), yaw)


def scatter(p, names, spots, seed=1, scale=(1, 1), tint=(1, 1)):
    """Props at (x, z) spots, each turned and picked at random."""
    g = np.random.default_rng(seed)
    for x, z in spots:
        p.put(names[g.integers(len(names))], (x, 0, z), 360 * g.random(), scale[0] + (scale[1] - scale[0]) * g.random(), tint=tint[0] + (tint[1] - tint[0]) * g.random())


def mast_light(p, x, z, look, base=0.0, energy=26.0):
    """Floodlight mast with its real light, turned to `look` (x, z)."""
    p.put("hx_mast", (x, base, z), math.degrees(math.atan2(look[0] - x, look[1] - z)))
    p.light((x, base + 13, z), "#E8EEFF", energy, 50, spot=48, aim=(look[0] - x, -13, look[1] - z), shadow=True, far=500)
