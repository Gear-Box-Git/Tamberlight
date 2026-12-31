"""Pieces for the Corrin hub hangar. Same pivots as the station kit."""
import math

import numpy as np

from ..kit.mesh import Mesh, catenary, rx, ry, rz, smooth_path
from ..kit.place import Kit
from .station import stairs, truss

KIT = Kit("hangar")
piece = KIT.piece
P = 3.2  # wall panel size


@piece()
def hg_panel(m):
    """Wall panel, 3.2 m square, face at z=0 looking to +Z, centred."""
    m.box("hangar_panel", (P - 0.03, P - 0.03, 0.06), (0, 0, -0.03), bevel=0.015)
    for x in (-1, 1):
        for y in (-1, 0, 1):
            m.cyl("steel", 0.022, 0.008, (x * 1.5, y * 1.5, 0), rx(90), seg=6)


@piece()
def hg_panel_vent(m):
    m.box("hangar_panel", (P - 0.03, P - 0.03, 0.06), (0, 0, -0.03), bevel=0.015)
    m.box("steel_dark", (1.5, 0.8, 0.05), (0, 0.6, 0.0), bevel=0.01)
    for i in range(7):
        m.box("wall_panel", (1.4, 0.07, 0.05), (0, 0.29 + 0.105 * i, 0.03), rx(35), bevel=0)


@piece()
def hg_panel_service(m):
    m.box("hangar_panel", (P - 0.03, P - 0.03, 0.06), (0, 0, -0.03), bevel=0.015)
    m.box("wall_panel_dark", (0.8, 1.1, 0.22), (-0.6, -0.1, 0.11), bevel=0.02)
    m.box("black", (0.5, 0.18, 0.01), (-0.6, 0.28, 0.225), bevel=0)
    m.box("red", (0.12, 0.12, 0.04), (-0.6, -0.25, 0.235))
    m.rod("steel", (-0.6, 0.45, 0.1), (-0.6, 1.58, 0.1), 0.035)
    m.rod("steel", (-0.4, 0.45, 0.1), (-0.4, 1.58, 0.1), 0.025)


@piece()
def hg_window(m):
    """High window, one panel wide: warm outside light behind bars."""
    m.box("steel_dark", (P, P, 0.05), (0, 0, -0.04), bevel=0)
    m.box("window_warm", (P - 0.7, P - 1.2, 0.02), (0, 0, 0.0), bevel=0)
    for y in (-1, 1):
        m.box("hangar_panel", (P - 0.03, 0.56, 0.1), (0, y * 1.31, 0.0), bevel=0.015)
    for x in (-1.42, -0.42, 0.42, 1.42):
        m.box("wall_panel_dark", (0.34 if abs(x) > 1 else 0.07, P - 1.05, 0.14), (x, 0, 0.02), bevel=0.01)
    m.box("wall_panel_dark", (P - 0.6, 0.05, 0.1), (0, 0.3, 0.02), bevel=0)


@piece()
def hg_window_dark(m):
    """The same window with the blind half down."""
    m.box("steel_dark", (P, P, 0.05), (0, 0, -0.04), bevel=0)
    m.box("glass_dark", (P - 0.7, P - 1.2, 0.02), (0, 0, 0.0), bevel=0)
    for i in range(9):
        m.box("wall_panel", (P - 0.75, 0.09, 0.02), (0, 0.95 - 0.12 * i, 0.03), rx(30), bevel=0)
    for y in (-1, 1):
        m.box("hangar_panel", (P - 0.03, 0.56, 0.1), (0, y * 1.31, 0.0), bevel=0.015)
    for x in (-1.42, -0.42, 0.42, 1.42):
        m.box("wall_panel_dark", (0.34 if abs(x) > 1 else 0.07, P - 1.05, 0.14), (x, 0, 0.02), bevel=0.01)


@piece()
def hg_column(m):
    """Wall column, 17.4 m, standing out 0.5 m from the wall, with a crane bracket."""
    for z in (0.03, 0.47):
        m.box("wall_panel", (0.42, 17.4, 0.04), (0, 8.7, z), bevel=0.004)
    m.box("wall_panel", (0.04, 17.4, 0.42), (0, 8.7, 0.25), bevel=0)
    m.box("steel_dark", (0.7, 0.05, 0.6), (0, 0.03, 0.27))
    m.box("yellow", (0.46, 1.2, 0.5), (0, 0.6, 0.27), bevel=0.01)
    m.box("wall_panel", (0.4, 0.1, 1.1), (0, 12.75, 0.75), bevel=0.01)
    m.beam("wall_panel", (0, 11.8, 0.45), (0, 12.7, 1.2), 0.12)
    m.beam("wall_panel", (0, 14.2, 0.45), (0, 16.0, 2.6), 0.16)
    m.collide((0.46, 17.4, 0.52), (0, 8.7, 0.26))


truss(KIT.add("hg_truss_45", Mesh()), 45, 1.4, chord=0.2, web=0.09, bays=22)


@piece()
def hg_crane(m):
    """Travelling crane across 42.4 m. Origin on the middle of the span, at rail height."""
    for z in (-0.95, 0.95):
        for y in (0.2, 1.5):
            m.box("yellow", (42.6, 0.07, 0.5), (0, y, z), bevel=0)
        m.box("yellow", (42.6, 1.3, 0.05), (0, 0.85, z), bevel=0)
        for i in range(22):
            x = -21 + 2 * i
            m.box("yellow", (0.05, 1.25, 0.22), (x, 0.85, z + math.copysign(0.12, z)), bevel=0)
    for s in (-1, 1):
        m.box("yellow", (0.5, 0.6, 4.4), (s * 21.1, 0.05, 0), bevel=0.03)
        for z in (-1.8, 1.8):
            m.rod("steel_dark", (s * 21.1 - 0.12, -0.18, z), (s * 21.1 + 0.12, -0.18, z), 0.24, seg=16, caps=True)
    m.box("yellow", (2.2, 0.7, 2.3), (7, 1.75, 0), bevel=0.05)
    m.rod("steel_dark", (6.4, 1.2, 0), (7.6, 1.2, 0), 0.32, seg=18, caps=True)
    for dx in (-0.12, 0.12):
        m.rod("steel_dark", (7 + dx, 1.2, 0), (7 + dx, -2.6, 0), 0.018, seg=5)
    m.box("yellow", (0.5, 0.6, 0.3), (7, -2.8, 0), bevel=0.05)
    a = np.linspace(-0.4, 3.6, 12)
    m.tube("steel_dark", np.column_stack([7 + 0.2 * np.cos(a), -3.4 + 0.2 * np.sin(a), 0 * a]), 0.045, seg=6)
    m.rod("steel_dark", (7, -3.2, 0), (7, -3.05, 0), 0.05)
    for k in (-1, 1):
        m.text("black", "SAFE LOAD 20 T", 0.5, (k * 9, 0.62, 0.98), depth=0.004)


@piece()
def hg_duct_10(m):
    """Round silver duct along X, 9.75 m."""
    m.rod("steel_bright", (-4.875, 0, 0), (4.875, 0, 0), 0.36, seg=18)
    for i in range(6):
        x = -4.7 + 1.88 * i
        m.rod("steel", (x - 0.03, 0, 0), (x + 0.03, 0, 0), 0.385, seg=18, caps=True)
    m.box("steel_dark", (0.06, 0.06, 0.5), (0, 0, -0.45), bevel=0)


@piece(far=90)
def hg_pipes_10(m):
    for y, r, mt in ((0, 0.07, "red"), (0.24, 0.05, "steel"), (0.42, 0.05, "steel"), (0.6, 0.035, "yellow")):
        m.rod(mt, (-4.875, y, 0), (4.875, y, 0), r, seg=8)
    for x in (-3.5, 0, 3.5):
        m.box("steel_dark", (0.06, 0.85, 0.05), (x, 0.3, -0.1), bevel=0)


@piece()
def hg_leaf(m):
    """One bay of the main door, 5.5 x 10.1 m. Origin bottom centre."""
    w, h = 5.5, 10.1
    for x in (-1, 1):
        m.box("steel", (0.36, h, 0.24), (x * (w / 2 - 0.18), h / 2, 0), bevel=0.02)
    for y, t in ((0.3, 0.6), (4.9, 0.3), (h - 0.15, 0.3)):
        m.box("steel", (w - 0.7, t, 0.22), (0, y, 0), bevel=0.02)
    m.box("glass", (w - 0.7, 4.2, 0.05), (0, 2.68, 0), bevel=0)
    m.box("glass", (w - 0.7, 4.8, 0.05), (0, 7.42, 0), bevel=0)
    for i in range(8):
        m.box("yellow" if i % 2 else "black", (0.6, 0.22, 0.01), (-2.05 + 0.585 * i, 0.32, 0.113), rz(0), bevel=0)
    m.box("yellow", (0.05, 0.6, 0.1), (w / 2 - 0.3, 1.3, 0.16), bevel=0.01)
    for x in (-1.8, 1.8):
        m.rod("steel_dark", (x - 0.06, 0.02, 0), (x + 0.06, 0.02, 0), 0.12, seg=12, caps=True)
    m.collide((w, h, 0.24), (0, h / 2, 0))


@piece()
def hg_hull(m):
    """Outside plating, 4 m square, face at z=0 looking to +Z."""
    g = np.random.default_rng(4)
    m.box("steel_dark", (4, 4, 0.1), (0, 0, -0.2), bevel=0, skip="-z-x+x-y+y")
    for i in range(2):
        for j in range(2):
            t = 0.06 + 0.1 * g.random()
            m.box("white_panel", (1.95, 1.95, t), (-1 + 2 * i, -1 + 2 * j, -0.15 + t / 2), bevel=0.02)


@piece()
def hg_hull_b(m):
    g = np.random.default_rng(6)
    m.box("steel_dark", (4, 4, 0.1), (0, 0, -0.2), bevel=0, skip="-z-x+x-y+y")
    for x, y, w, h, c in ((-0.7, 1.35, 2.6, 1.3, "white_panel"), (1.3, 1.35, 1.35, 1.3, "wall_panel"), (0, 0.15, 3.95, 1.05, "white_panel"),
                          (-1.3, -1.2, 1.35, 1.55, "white_panel"), (0.7, -1.2, 2.55, 1.55, "white_panel")):
        t = 0.06 + 0.12 * g.random()
        m.box(c, (w, h, t), (x, y, -0.15 + t / 2), bevel=0.02)
    m.box("wall_panel_dark", (0.6, 0.4, 0.2), (0.9, 0.2, 0.02), bevel=0.02)
    for x in (-1.6, -1.1):
        m.rod("steel", (x, -1.9, 0.05), (x, 0.6, 0.05), 0.05)


@piece()
def hg_hull_win(m):
    m.box("white_panel", (3.95, 3.95, 0.16), (0, 0, -0.08), bevel=0.03)
    m.box("steel_dark", (3.4, 0.9, 0.06), (0, 0.3, 0.02), bevel=0.02)
    for i, c in enumerate((1, 0.25, 1, 0.8)):
        m.box("window_warm" if c > 0.5 else "glass_dark", (0.66, 0.6, 0.02), (-1.2 + 0.8 * i, 0.3, 0.055), bevel=0)


@piece()
def hg_hull_accent(m):
    m.box("orange_panel", (3.95, 3.95, 0.2), (0, 0, -0.1), bevel=0.04)
    m.box("steel_dark", (2.4, 0.3, 0.06), (0, -1, 0.02), bevel=0.02)


@piece()
def hg_hull_tech(m):
    g = np.random.default_rng(9)
    m.box("steel_dark", (4, 4, 0.1), (0, 0, -0.18), bevel=0)
    for _ in range(9):
        s = 0.3 + g.random(2) * 1.1
        m.box(["wall_panel", "steel", "white_panel"][g.integers(3)], (*s, 0.25 + 0.3 * g.random()),
              (*(g.random(2) - 0.5) * 2.8, 0), bevel=0.03)
    m.rod("steel", (-2, 1.6, 0.1), (2, 1.6, 0.1), 0.1)


@piece(far=250)
def hg_engine(m):
    """Spare rocket on a yellow stand. The bell opens to -X, 4.6 m long."""
    r = rz(90)  # +Y becomes -X
    c = (0.55, 1.75, 0)
    bell = [(0.34, 0.0), (0.30, 0.18), (0.42, 0.42), (0.66, 0.85), (0.86, 1.35), (1.0, 1.9), (1.09, 2.45), (1.12, 2.6)]
    m.lathe("steel_dark", bell, c, r, seg=40, crease=60)
    m.lathe("black", [(x - 0.03, y) for x, y in reversed(bell)], c, r, seg=40, crease=60)
    m.lathe("steel", [(1.09, 2.6), (1.15, 2.6), (1.15, 2.52)], c, r, seg=40)
    for y, q in ((0.55, 0.5), (0.95, 0.72), (1.35, 0.88), (1.75, 0.985), (2.12, 1.05)):
        m.lathe("steel_bright", [(q - 0.02, y - 0.045), (q + 0.05, y - 0.03), (q + 0.05, y + 0.03), (q, y + 0.045)], c, r, seg=40)
    for i in range(18):  # cooling channels
        a = 2 * math.pi * i / 18
        q = np.array([[c[0] - y, c[1] + (x + 0.012) * math.cos(a), (x + 0.012) * math.sin(a)] for x, y in bell[2:]])
        m.tube("steel", q, 0.012, seg=5, caps=False)
    m.lathe("steel", [(0, -0.75), (0.3, -0.72), (0.4, -0.6), (0.4, -0.1), (0.34, 0.0)], c, r, seg=28)
    m.lathe("steel_bright", [(0.4, -0.42), (0.47, -0.42), (0.47, -0.28), (0.4, -0.28)], c, r, seg=28)
    for s in (-1, 1):  # turbopumps
        m.cyl("steel", 0.17, 0.5, (0.9, 1.85, s * 0.58), rz(90) @ ry(0), seg=18, bevel=0.04)
        m.cyl("steel_dark", 0.11, 0.26, (1.12, 1.85, s * 0.58), rz(90), seg=14)
        m.tube("steel", smooth_path([(0.65, 1.85, s * 0.58), (0.4, 1.9, s * 0.66), (0.1, 1.85, s * 0.62), (0.0, 1.75, s * 0.52)]), 0.06, 8)
        m.tube("steel_dark", smooth_path([(1.0, 2.0, s * 0.55), (1.15, 2.25, s * 0.4), (1.3, 2.15, s * 0.15), (1.35, 1.95, 0)]), 0.05, 8)
        m.tube("rust", smooth_path([(0.85, 1.7, s * 0.62), (0.7, 1.35, s * 0.6), (0.95, 1.2, s * 0.35)]), 0.035, 7)
    m.box("yellow", (0.2, 1.5, 1.2), (1.45, 1.75, 0), bevel=0.03)
    for z in (-0.62, 0.62):
        m.beam("yellow", (1.45, 1.1, z), (1.45, 0.25, z), 0.12)
        m.beam("yellow", (1.45, 1.2, z), (0.1, 0.3, z), 0.09)
        m.beam("yellow", (-1.6, 0.25, z), (1.75, 0.25, z), 0.14)
        m.beam("yellow", (-1.2, 0.25, z), (-1.2, 0.62, z), 0.1)
        for x in (-1.45, 1.6):
            m.rod("rubber", (x, 0.1, z - 0.05), (x, 0.1, z + 0.05), 0.1, seg=12, caps=True)
    for x in (-1.5, 0.1, 1.6):
        m.beam("yellow", (x, 0.25, -0.62), (x, 0.25, 0.62), 0.1)
    m.box("rubber", (0.12, 0.1, 1.3), (-1.2, 0.64, 0), bevel=0.02)
    m.collide((3.7, 2.9, 2.3), (-0.2, 1.45, 0))


@piece(far=250)
def hg_stand(m):
    """Work stand: deck 3 x 2.4 m at 3 m, stair from +Z, open rail towards +X (the ship)."""
    y0 = 3.0
    for x in (-1.5, 1.5):
        for z in (-1.2, 1.2):
            m.beam("yellow", (x, 0.12, z), (x, y0 + 1.1, z), 0.09)
            m.rod("rubber", (x - 0.04, 0.11, z), (x + 0.04, 0.11, z), 0.11, seg=12, caps=True)
    m.box("grating", (3.1, 0.03, 2.5), (0, y0 - 0.015, 0), bevel=0)
    m.box("steel_dark", (3.1, 0.02, 2.5), (0, y0 - 0.05, 0), bevel=0)
    for z in (-1.2, 1.2):
        for y in (0.45, y0 - 0.1):
            m.beam("yellow", (-1.5, y, z), (1.5, y, z), 0.07, 0.12)
        m.beam("yellow", (-1.5, 0.45, z), (1.5, y0 - 0.1, z), 0.05)
    for x in (-1.5, 1.5):
        for y in (0.45, y0 - 0.1):
            m.beam("yellow", (x, y, -1.2), (x, y, 1.2), 0.07, 0.12)
    for y in (0.55, 1.08):
        m.rod("yellow", (-1.5, y0 + y, -1.2), (-1.5, y0 + y, 1.2), 0.026)
        m.rod("yellow", (1.5, y0 + y, -1.2), (1.5, y0 + y, 1.2), 0.026)
        m.rod("yellow", (-1.5, y0 + y, -1.2), (1.5, y0 + y, -1.2), 0.026)
        m.rod("yellow", (0.1, y0 + y, 1.2), (1.5, y0 + y, 1.2), 0.026)
    s = Mesh()
    stairs(s, y0, 3.6, 1.1)
    m.merge(s, (-0.6, 0, 1.2 + 3.6))
    m.box("yellow", (0.9, 0.6, 0.05), (0.75, 3.5, 1.25), bevel=0.02)
    for x in (-1.36, 0.02):
        m.collide((0.26 if x < 0 else 0.12, 1.1, 0.26), (x, y0 + 0.55, 1.3))
    m.collide((3.1, 0.1, 2.5), (0, y0 - 0.05, 0))
    m.collide((0.26, 1.1, 2.6), (-1.6, y0 + 0.55, 0)).collide((0.26, 1.1, 2.6), (1.6, y0 + 0.55, 0))
    m.collide((3.2, 1.1, 0.26), (0, y0 + 0.55, -1.3)).collide((1.4, 1.1, 0.26), (0.8, y0 + 0.55, 1.3))
    for x in (-1.5, 1.5):
        for z in (-1.2, 1.2):
            m.collide((0.12, 2.9, 0.12), (x, 1.45, z))


@piece(far=120)
def hg_worklight(m):
    for a in range(3):
        d = ry(120 * a) @ np.array([0.55, 0, 0])
        m.rod("steel_dark", d, (0, 0.95, 0), 0.016, seg=6)
    m.rod("steel_dark", (0, 0.4, 0), (0, 2.1, 0), 0.018, seg=6)
    m.box("yellow", (0.5, 0.34, 0.14), (0, 2.2, 0), bevel=0.02)
    m.box("lamp_cool", (0.44, 0.28, 0.01), (0, 2.2, 0.075), bevel=0)


@piece(far=120)
def hg_hose_reel(m):
    m.rod("orange", (-0.2, 0.55, 0), (0.2, 0.55, 0), 0.42, seg=24, caps=True)
    for x in (-0.24, 0.24):
        m.rod("steel_dark", (x - 0.02, 0.55, 0), (x + 0.02, 0.55, 0), 0.5, seg=24, caps=True)
        m.beam("steel_dark", (x * 1.2, 0, -0.35), (x * 1.2, 0.55, 0), 0.06)
        m.beam("steel_dark", (x * 1.2, 0, 0.35), (x * 1.2, 0.55, 0), 0.06)
    m.collide((0.7, 1.05, 1.0), (0, 0.52, 0))


# ---------------------------------------------------------------- the flat
def mug(m, mat, at):
    at = np.asarray(at, float)
    m.lathe(mat, [(0, 0), (0.038, 0), (0.042, 0.01), (0.042, 0.095), (0.036, 0.095), (0.036, 0.012), (0, 0.012)], at, seg=14)
    a = np.linspace(-1.4, 1.4, 7)
    m.tube(mat, np.column_stack([0.04 + 0.03 * np.cos(a), 0.05 + 0.03 * np.sin(a), 0 * a]) + at, 0.006, 5)


def pot(m, at, s=1.0):
    at = np.asarray(at, float)
    g = np.random.default_rng(3)
    m.lathe("clay", [(0, 0), (0.07 * s, 0), (0.1 * s, 0.13 * s), (0.085 * s, 0.13 * s), (0, 0.11 * s)], at, seg=14)
    for i in range(16):
        a, l, up = 6.283 * i / 16 + g.random(), (0.2 + 0.12 * g.random()) * s, 0.9 + 0.8 * g.random()
        d, side = np.array([math.cos(a), 0, math.sin(a)]), np.array([-math.sin(a), 0, math.cos(a)])
        m.sheet("foliage", lambda u, v: at + (0, 0.11 * s, 0) + d * l * u + np.array([0, 1, 0]) * l * (up * u - 1.5 * u * u)
                + side * (v - 0.5) * 0.05 * s * math.sin(math.pi * (0.1 + 0.9 * u)), 5, 2, color=0.7 + 0.3 * g.random(), both=False)


@piece(far=40)
def fl_stool(m):
    m.cyl("steel_dark", 0.19, 0.03, seg=20)
    m.cyl("steel", 0.035, 0.43, (0, 0.02, 0), seg=10)
    m.cyl("blue_grey", 0.18, 0.07, (0, 0.44, 0), seg=20, bevel=0.03)
    m.collide((0.32, 0.5, 0.32), (0, 0.25, 0))


@piece(far=40)
def fl_table(m):
    m.cyl("steel_dark", 0.32, 0.03, seg=24)
    m.cyl("steel", 0.05, 0.7, (0, 0.02, 0), seg=12)
    m.box("timber_pale", (1.4, 0.05, 0.85), (0, 0.745, 0), bevel=0.015)
    for x, z, c in ((-0.4, 0.15, "red"), (0.3, -0.2, "white"), (0.45, 0.22, "teal")):
        mug(m, c, (x, 0.77, z))
    m.lathe("white", [(0, 0.775), (0.1, 0.775), (0.17, 0.82), (0.16, 0.82), (0.09, 0.79), (0, 0.79)], seg=18)
    for x, z, c in ((0, 0, "#C98A2A"), (0.07, 0.03, "#A23A22"), (-0.05, 0.05, "#B9A23A")):
        m.sphere("skin_fruit", 0.04, (x, 0.83, z), seg=10, rings=6, color=c)
    m.collide((1.4, 0.77, 0.85), (0, 0.385, 0))


@piece(far=40)
def fl_kitchen(m):
    """Counter 4.4 m along X with cupboards, sink, hob. Back at z=0, front to +Z."""
    n = 5
    w = 4.4 / n
    for i in range(n):
        x = -2.2 + w * (i + 0.5)
        mat = "steel_dark" if i == 1 else "white"
        m.box("white", (w, 0.78, 0.55), (x, 0.49, 0.28), bevel=0)
        m.box(mat, (w - 0.02, 0.74, 0.02), (x, 0.49, 0.57), bevel=0.006)
        m.box("black", (0.22, 0.03, 0.03), (x, 0.8, 0.59), bevel=0.006)
        if i != 3:
            m.box("white", (w - 0.02, 0.62, 0.36), (x, 2.05, 0.18), bevel=0.01)
            m.box("red", (0.12, 0.03, 0.03), (x + 0.2, 1.78, 0.37), bevel=0.006)
        else:
            m.box("glass_dark", (w - 0.02, 0.62, 0.36), (x, 2.05, 0.18), bevel=0.01)
    m.box("steel_dark", (4.4, 0.1, 0.5), (0, 0.05, 0.26), bevel=0)
    m.box("steel", (4.44, 0.04, 0.64), (0, 0.9, 0.31), bevel=0.008)
    m.box("tile_white", (4.4, 0.8, 0.02), (0, 1.33, 0.01), bevel=0)
    m.box("lamp_cool", (4.2, 0.015, 0.03), (0, 1.73, 0.3), bevel=0, color=0.5)
    m.box("steel_dark", (0.62, 0.012, 0.42), (1.3, 0.915, 0.32), bevel=0.004)
    m.box("black", (0.55, 0.014, 0.36), (1.3, 0.918, 0.32), bevel=0)
    a = np.linspace(0, math.pi, 9)
    m.rod("steel_bright", (1.3, 0.92, 0.07), (1.3, 1.16, 0.07), 0.013)
    m.tube("steel_bright", np.column_stack([0 * a + 1.3, 1.16 + 0.09 * np.sin(a), 0.16 - 0.09 * np.cos(a)]), 0.013, 6)
    m.box("glass_dark", (0.62, 0.012, 0.46), (-0.45, 0.924, 0.32), bevel=0.004)
    m.lathe("red", [(0, 0), (0.1, 0), (0.105, 0.03), (0.085, 0.12), (0.03, 0.15), (0, 0.155)], (-0.3, 0.93, 0.25), seg=18)
    m.tube("red", smooth_path([(-0.39, 1.03, 0.25), (-0.36, 1.14, 0.25), (-0.24, 1.14, 0.25), (-0.21, 1.03, 0.25)]), 0.009, 6)
    m.rod("steel_bright", (-1.9, 1.5, 0.06), (0.2, 1.5, 0.06), 0.009)
    for i, c in enumerate(("yellow", "steel", "white", "red")):
        mug(m, c, (-1.7 + 0.17 * i, 1.38, 0.08))
    for i in range(4):
        m.cyl(("clay", "white", "steel", "clay")[i], 0.045, 0.13 + 0.02 * (i % 2), (-1.15 + 0.11 * i, 0.92, 0.12), seg=12)
    m.sheet("cloth", lambda u, v: (0.75 + 0.3 * u, 0.78 - 0.42 * v, 0.615 + 0.012 * math.sin(u * 16) * (0.3 + v)), 14, 6, color="#B5602F")
    pot(m, (2.0, 0.92, 0.3))
    m.collide((4.44, 0.92, 0.64), (0, 0.46, 0.32)).collide((4.4, 0.7, 0.38), (0, 2.05, 0.19))


@piece(far=40)
def fl_bed(m):
    """Bed 2.1 m along X, head at -X, back against z=0, front to +Z, with drawers and a curtain rail."""
    m.box("white", (2.2, 0.42, 1.05), (0, 0.21, 0.54), bevel=0.02)
    for i in range(3):
        m.box("white", (0.7, 0.3, 0.02), (-0.72 + 0.72 * i, 0.22, 1.075), bevel=0.008)
        m.box("black", (0.16, 0.025, 0.025), (-0.72 + 0.72 * i, 0.31, 1.09), bevel=0.005)
    m.box("linen", (2.1, 0.18, 0.96), (0, 0.51, 0.53), bevel=0.06)
    fold = lambda u, v: 0.025 * math.sin(9 * u + 3 * v) * math.sin(5 * v + 1) + 0.018 * math.sin(17 * u - 6 * v)
    def cover(u, v):
        z = 0.04 + 1.1 * v
        y = 0.67 + fold(u, v)
        if z > 0.98:
            y -= (z - 0.98) * 1.5
            z = 1.055 + 0.03 * math.sin(20 * u)
        return (-0.42 + 1.46 * u, y, z)
    m.sheet("blanket_blue", cover, 36, 24)
    hx, hz = 0.26, 0.36
    m.sheet("linen", lambda u, v: (-0.78 + hx * (2 * u - 1), 0.61 + 0.13 * ((1 - (2 * u - 1) ** 4) * (1 - (2 * v - 1) ** 4)) ** 0.5
                                   + 0.006 * math.sin(14 * u + 9 * v), 0.52 + hz * (2 * v - 1)), 16, 16, color=1.0)
    m.rod("steel_bright", (-1.1, 2.3, 1.08), (1.1, 2.3, 1.08), 0.014)
    m.sheet("linen", lambda u, v: (0.72 + 0.38 * u, 2.29 - 1.62 * v, 1.09 + 0.04 * math.sin(u * 30) * (0.6 + 0.4 * v)), 40, 6, color=0.85)
    m.box("timber_pale", (0.9, 0.03, 0.2), (-0.5, 1.5, 0.1))
    g = np.random.default_rng(8)
    x = -0.9
    for c in ("red", "blue_grey", "yellow", "teal", "white", "red", "green"):
        w, h = 0.03 + 0.03 * g.random(), 0.2 + 0.06 * g.random()
        m.box(c, (w, h, 0.15), (x + w / 2, 1.515 + h / 2, 0.1), bevel=0.003)
        x += w + 0.004
    m.box("lamp_warm", (0.3, 0.04, 0.05), (-0.75, 1.25, 0.03), bevel=0.01, color=0.4)
    m.collide((2.2, 0.62, 1.08), (0, 0.31, 0.54))


@piece(far=40)
def fl_wardrobe(m):
    """Open-fronted suit wardrobe 2 m wide. Back at z=0."""
    for x in (-1, 0.1, 1):
        m.box("wall_panel_dark", (0.04, 2.3, 0.6), (x, 1.15, 0.3), bevel=0.004)
    m.box("timber", (2.04, 0.04, 0.6), (0, 2.3, 0.3)).box("timber", (2.04, 0.08, 0.6), (0, 0.04, 0.3))
    m.box("timber_dark", (2, 2.2, 0.02), (0, 1.15, 0.01), bevel=0)
    m.box("white", (1.08, 2.18, 0.03), (-0.45, 1.18, 0.6), bevel=0.006)
    m.box("glass_dark", (0.7, 1.8, 0.01), (-0.45, 1.25, 0.62), bevel=0)
    m.rod("steel_bright", (0.12, 2.0, 0.3), (0.98, 2.0, 0.3), 0.014)
    for i, c in enumerate(("#6F7A52", "#4C5A66", "#B5602F", "#8C7A60")):
        x = 0.24 + 0.2 * i
        def coat(u, v, x=x):
            a = 2 * math.pi * u
            w = 0.05 + 0.16 * min(1, v * 4) ** 0.5
            return (x + 0.055 * math.cos(a) * (0.7 + 0.4 * v), 1.93 - (0.95 + 0.12 * (i % 2)) * v, 0.3 + w * math.sin(a) + 0.01 * math.sin(9 * a))
        m.sheet("cloth", coat, 24, 8, color=c)
    for x in (0.35, 0.7):
        for d in (-0.06, 0.06):
            m.box("black", (0.09, 0.09, 0.27), (x + d, 0.125, 0.34), bevel=0.03)
            m.cyl("black", 0.05, 0.26, (x + d, 0.12, 0.26), seg=12)
    m.collide((2.05, 2.32, 0.62), (0, 1.16, 0.31))


@piece(far=40)
def fl_gunwall(m):
    """Rack 2.2 m wide with the starter multi-tool and empty pegs. Back at z=0."""
    m.box("timber_dark", (2.2, 1.5, 0.04), (0, 1.4, 0.02), bevel=0.01)
    m.box("steel_dark", (2.24, 0.06, 0.1), (0, 2.17, 0.05)).box("lamp_warm", (2.0, 0.02, 0.03), (0, 2.13, 0.08), bevel=0, color=0.4)
    for r in range(4):
        for x in (-0.7, -0.1, 0.5):
            m.rod("steel_bright", (x, 0.95 + 0.3 * r, 0.04), (x, 0.97 + 0.3 * r, 0.14), 0.012, caps=True)
    # Dray & Sons multi-tool: pressed box body, hooded front, olive grip.
    y = 1.62
    m.box("steel", (0.42, 0.13, 0.07), (-0.38, y, 0.12), bevel=0.012)
    m.rod("steel_dark", (-0.17, y + 0.02, 0.12), (0.12, y + 0.02, 0.12), 0.028, seg=12, caps=True)
    m.box("sign_green", (0.05, 0.15, 0.05), (-0.45, y - 0.13, 0.12), rz(-14), bevel=0.012)
    m.box("sign_green", (0.2, 0.07, 0.05), (-0.06, y - 0.03, 0.12), bevel=0.012)
    m.box("orange", (0.06, 0.05, 0.08), (-0.25, y + 0.06, 0.12), bevel=0.008)
    m.box("steel_dark", (0.5, 0.35, 0.25), (0.75, 0.83, 0.15), bevel=0.02)
    m.box("timber", (2.2, 0.05, 0.36), (0, 0.63, 0.18))
    m.box("blue_grey", (2.1, 0.6, 0.34), (0, 0.3, 0.17), bevel=0.01)
    m.collide((2.2, 0.66, 0.36), (0, 0.33, 0.18))


@piece(far=40)
def fl_trophies(m):
    """Trophy shelf 2 m wide, nearly empty: this is a new pilot. Back at z=0."""
    for y in (1.05, 1.5, 1.95):
        m.box("timber", (2.0, 0.035, 0.26), (0, y, 0.14), bevel=0.005)
        m.box("lamp_warm", (1.9, 0.008, 0.02), (0, y - 0.022, 0.24), bevel=0, color=0.25)
    for x in (-0.99, 0.99):
        m.box("steel_dark", (0.03, 1.1, 0.26), (x, 1.5, 0.14))
    m.lathe("steel_bright", [(0, 0), (0.07, 0), (0.06, 0.02), (0.015, 0.05), (0.015, 0.1), (0.07, 0.17), (0.075, 0.26), (0.065, 0.26), (0, 0.13)],
            (-0.6, 1.518, 0.14), seg=18)
    m.sphere("rock", 0.09, (0.1, 1.14, 0.14), seg=9, rings=6, squash=0.8)
    # model Tern
    m.lathe("white", [(0.035, 0), (0.045, 0.1), (0.045, 0.3), (0.025, 0.42), (0, 0.45)], (0.3, 1.63, 0.14), rz(-90), seg=12)
    m.box("white", (0.2, 0.008, 0.22), (0.42, 1.62, 0.14), bevel=0)
    m.rod("steel_dark", (0.5, 1.518, 0.14), (0.5, 1.6, 0.14), 0.006)
    m.box("timber_dark", (0.3, 0.22, 0.015), (0.65, 1.18, 0.08), rx(-8)).box("linen", (0.25, 0.17, 0.005), (0.65, 1.18, 0.091), rx(-8), bevel=0)
