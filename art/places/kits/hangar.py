"""Pieces for the Corrin hub hangar. Same pivots as the station kit."""
import math

import numpy as np

from ..kit.borrow import boots, garment, gear, ship
from ..kit.mesh import Mesh, _rgb, rx, ry, rz, smooth_path
from ..kit.place import Kit
from ..kit.screens import page
from . import props as pp
from .station import stairs, truss

KIT = Kit("hangar")
piece = KIT.piece
P = 3.2  # wall panel size


def pressed(m, low=False):
    """Pressed steel cladding, 3.2 m square, face at z=0 looking to +Z: a flanged sheet with two sunk fields, a joint strip and
    bolts. `low` is the bottom row: painted dado, a line, and a bumper rail that trolleys can't get past."""
    H = P / 2 - 0.008
    skip = "-z"
    out = lambda a, b, c, d, z0, z1, mat="hangar_panel", c1=1.0: m.slab(mat, a, b, c, d, z0, z1, skip=skip, color=c1)
    fields = [(-1.38, -0.1), (0.1, 1.38)]
    out(-H, H, -H, H, -0.06, -0.022, c1=0.93)
    mid = (-H, -0.48 if low else -1.38, 1.38, H)
    for a, b in ((-H, -1.38), (-0.1, 0.1), (1.38, H)):
        out(a, b, -H, H, -0.024, 0.0)
    for x0, x1 in fields:
        for c, d in ((mid[0], mid[1]), (mid[2], mid[3])):
            out(x0, x1, c, d, -0.024, 0.0)
        x, y, w, h = (x0 + x1) / 2, (mid[1] + mid[2]) / 2, x1 - x0, mid[2] - mid[1]
        for q in range(3):  # stiffening ribs in the field
            out(x - w * 0.36, x + w * 0.36, y - h * 0.3 + q * h * 0.3 - 0.02, y - h * 0.3 + q * h * 0.3 + 0.02, -0.024, -0.008)
        # sloped lip round the field, darker below where dirt sits
        for (ax, ay), (bx, by), c in (((x0, mid[1]), (x1, mid[1]), 0.82), ((x1, mid[1]), (x1, mid[2]), 0.95), ((x1, mid[2]), (x0, mid[2]), 1.0), ((x0, mid[2]), (x0, mid[1]), 0.95)):
            d = np.array([bx - ax, by - ay, 0.0]); d /= np.linalg.norm(d)
            nrm = np.array([-d[1], d[0], 0.0])  # inwards
            A, B = np.array([ax, ay, 0.0]), np.array([bx, by, 0.0])
            q = [A, B, B - d * 0.03 + nrm * 0.03 - (0, 0, 0.0225), A + d * 0.03 + nrm * 0.03 - (0, 0, 0.0225)]
            f = (nrm * 0.6 + (0, 0, 0.8))
            m.add("hangar_panel", q, [f] * 4, [(0, 0), (1.2, 0), (1.2, 0.04), (0, 0.04)], [(0, 1, 2), (0, 2, 3)], c)
    for x in (-1.49, 0, 1.49):
        for y in (-1.49, 0, 1.49):
            m.bolt("blue_grey" if low and y < -0.6 else "hangar_panel", 0.02, (x, y, 0), rx(90), color=0.8)  # painted over with the panel
    if low:
        out(-H, H, -H, -0.62, 0.0, 0.004, "blue_grey", 0.95)
        out(-H, H, -0.62, -0.575, 0.0, 0.0045, "yellow", 0.9)
        m.box("rubber", (2 * H, 0.16, 0.05), (0, -1.02, 0.029), bevel=0.008)


@piece()
def hg_panel(m):
    pressed(m)


@piece()
def hg_panel_low(m):
    pressed(m, True)


@piece()
def hg_panel_vent(m):
    pressed(m)
    for a, b, c, d in ((-0.78, 0.78, 0.14, 0.2), (-0.78, 0.78, 1.0, 1.06), (-0.78, -0.72, 0.2, 1.0), (0.72, 0.78, 0.2, 1.0)):
        m.slab("wall_panel", a, b, c, d, -0.02, 0.05, bevel=0.004)
    m.box("black", (1.45, 0.8, 0.02), (0, 0.6, -0.005), bevel=0)
    for i in range(9):
        m.box("wall_panel", (1.44, 0.08, 0.004), (0, 0.24 + 0.09 * i, 0.022), rx(-38), bevel=0)


@piece()
def hg_panel_service(m):
    pressed(m)
    m.box("wall_panel_dark", (0.8, 1.1, 0.2), (-0.6, -0.1, 0.1), bevel=0.008)
    m.box("black", (0.75, 1.05, 0.004), (-0.6, -0.1, 0.2), bevel=0)
    m.box("wall_panel_dark", (0.735, 1.035, 0.012), (-0.6, -0.1, 0.206), bevel=0.003)
    for y in (-0.45, 0.25):
        m.rod("steel_satin", (-0.97, y - 0.05, 0.212), (-0.97, y + 0.05, 0.212), 0.012, caps=True)
    m.box("steel_clean", (0.03, 0.12, 0.02), (-0.28, -0.1, 0.22), bevel=0.004)
    page(m, "power", (0.36, 0.2), (-0.62, 0.24, 0.213))
    m.lathe("steel_satin", [(0.075, 0), (0.075, 0.01), (0, 0.01)], (-0.62, -0.05, 0.212), rx(90), seg=24)
    m.box("red", (0.03, 0.13, 0.03), (-0.62, -0.05, 0.236), rz(-35), bevel=0.006)
    m.prism("yellow", [(-0.09, 0.0), (0.09, 0.0), (0, -0.155)], 0.001, (-0.62, -0.42, 0.212), rx(90), bottom=False)
    m.prism("black", [(0.012, -0.12), (-0.03, -0.06), (-0.002, -0.06), (-0.014, -0.018), (0.032, -0.078), (0.004, -0.078)], 0.0014, (-0.62, -0.42, 0.212), rx(90), bottom=False)
    for x, r in ((-0.8, 0.035), (-0.62, 0.025), (-0.44, 0.025)):
        m.tube("steel_satin", smooth_path([(x, 0.45, 0.1), (x, 0.9, 0.1), (x, 1.36, 0.1), (x, 1.43, 0.07), (x, 1.45, 0.0), (x, 1.45, -0.05)], 4), r, 10)  # turns into the wall
        m.cyl("steel_dark", r + 0.03, 0.02, (x, 1.45, 0.02), rx(90), seg=14)
        m.cyl("steel_satin", r + 0.012, 0.03, (x, 0.45, 0.1), seg=12)
        m.box("steel_dark", (r * 2 + 0.06, 0.03, 0.13), (x, 1.1, 0.06), bevel=0.003)


def rivets(m, low=False, clear=None):
    """Domed rivets along the three strips and the two ends of a `pressed` panel, between its bolts. Seen only from close by, so they are
    a piece of their own. None stand in `clear` (x0, x1, y0, y1), where something else is fixed to the panel."""
    step = 1.49 / 8
    spots = [(x, i * step) for x in (-1.49, 0, 1.49) for i in range(-7, 8) if i] + [(i * step, y) for y in (-1.49, 1.49) for i in range(-7, 8) if i]
    for x, y in spots:
        if clear and clear[0] < x < clear[1] and clear[2] < y < clear[3] or low and (-1.11 < y < -0.93 or -0.64 < y < -0.56):
            continue
        below = low and y < -0.6
        m.lathe("blue_grey" if below else "hangar_panel", [(0.0095, 0), (0.0068, 0.0042), (0, 0.006)], (x, y, 0.004 if below else 0), rx(90), seg=8, crease=60)


NEAR = 14.0  # metres from which rivets can be told apart
rivets(KIT.add("hg_panel_rivets", Mesh(), NEAR, shadow=False))
rivets(KIT.add("hg_panel_low_rivets", Mesh(), NEAR, shadow=False), True)
rivets(KIT.add("hg_panel_vent_rivets", Mesh(), NEAR, shadow=False), clear=(-0.8, 0.8, 0.12, 1.08))
rivets(KIT.add("hg_panel_service_rivets", Mesh(), NEAR, shadow=False), clear=(-1.05, -0.15, -0.7, 1.55))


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
    m.box("steel_dark", (0.66, 0.04, 0.58), (0, 0.02, 0.28), bevel=0.004)
    for x in (-0.27, 0.27):
        for z in (0.08, 0.5):
            m.cyl("steel", 0.026, 0.03, (x, 0.04, z), seg=6)
    for x in (-0.225, 0.225):  # crash guards: folded plate on the corners, striped
        m.slab("yellow", x - 0.02, x + 0.02, 0.04, 1.2, 0.0, 0.52, bevel=0.004)
    m.slab("yellow", -0.24, 0.24, 0.04, 1.2, 0.49, 0.525, bevel=0.004)
    for i in range(4):
        y = 0.16 + 0.28 * i
        m.prism("black", [(-0.24, -y), (-0.24, -y - 0.12), (0.24, -y - 0.26), (0.24, -y - 0.14)], 0.001, (0, 0, 0.5255), rx(90), bottom=False)
    m.box("steel_clean", (0.2, 0.12, 0.003), (0, 1.5, 0.492), bevel=0)
    m.text("plastic", "SWL 20 T", 0.03, (0, 1.485, 0.494), depth=0.001, color="#26282A")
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
        m.rod("steel_dark", (7 + dx, 1.2, 0), (7 + dx, -0.6, 0), 0.018, seg=5)
    m.box("yellow", (0.5, 0.6, 0.3), (7, -0.8, 0), bevel=0.05)  # wound right up, clear of ships
    a = np.linspace(-0.4, 3.6, 12)
    m.tube("steel_dark", np.column_stack([7 + 0.2 * np.cos(a), -1.4 + 0.2 * np.sin(a), 0 * a]), 0.045, seg=6)
    m.rod("steel_dark", (7, -1.2, 0), (7, -1.05, 0), 0.05)
    m.collide((42.6, 1.7, 2.2), (0, 0.85, 0)).collide((0.5, 1.7, 0.4), (7, -0.75, 0))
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
        m.box("yellow" if i % 2 else "black", (0.585, 0.22, 0.01), (-2.05 + 0.585 * i, 0.32, 0.113), rz(0), bevel=0)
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
        m.tube("steel", q, 0.012, seg=5)
    m.lathe("steel", [(0, -0.75), (0.3, -0.72), (0.4, -0.6), (0.4, -0.1), (0.34, 0.0)], c, r, seg=28)
    m.lathe("steel_bright", [(0.4, -0.42), (0.47, -0.42), (0.47, -0.28), (0.4, -0.28)], c, r, seg=28)
    for s in (-1, 1):  # turbopumps
        m.cyl("steel", 0.17, 0.5, (0.9, 1.85, s * 0.58), rz(90) @ ry(0), seg=18, bevel=0.04)
        m.cyl("steel_dark", 0.11, 0.26, (1.12, 1.85, s * 0.58), rz(90), seg=14)
        m.tube("steel", smooth_path([(0.65, 1.85, s * 0.58), (0.4, 1.9, s * 0.66), (0.1, 1.85, s * 0.62), (0.0, 1.75, s * 0.52)]), 0.06, 8)
        m.tube("steel_dark", smooth_path([(1.0, 2.0, s * 0.55), (1.15, 2.25, s * 0.4), (1.25, 2.15, s * 0.15), (1.2, 1.98, 0)]), 0.05, 8)
        m.tube("rust", smooth_path([(0.85, 1.7, s * 0.62), (0.7, 1.35, s * 0.6), (0.95, 1.2, s * 0.35)]), 0.035, 7)
    for a, b in (((1.3, 1.1, -0.62), (1.3, 1.1, 0.62)), ((1.45, 2.42, -0.62), (1.45, 2.42, 0.62)), ((1.45, 1.1, -0.62), (1.45, 2.42, -0.62)), ((1.45, 1.1, 0.62), (1.45, 2.42, 0.62))):
        m.beam("yellow", (1.45, *a[1:]), (1.45, *b[1:]), 0.12, bevel=0.01)
    for s in (-1, 1):
        for y in (1.13, 2.39):
            m.beam("yellow", (1.45, y, s * 0.6), (1.45, 1.75, 0), 0.07, bevel=0.005)
    m.lathe("steel_satin", [(0, 0), (0.24, 0), (0.24, 0.05), (0.13, 0.06), (0.13, 0.2), (0, 0.2)], (1.5, 1.75, 0), rz(90), seg=28)
    for k in range(8):
        a = k * math.pi / 4
        m.rod("steel_clean", (1.5, 1.75 + 0.19 * math.sin(a), 0.19 * math.cos(a)), (1.53, 1.75 + 0.19 * math.sin(a), 0.19 * math.cos(a)), 0.02, seg=6, caps=True)
    m.box("yellow", (0.012, 0.22, 0.6), (1.516, 2.42, 0), bevel=0.002)
    m.text("black", "ENGINE 3", 0.09, (1.523, 2.42, 0), ry(90), 0.001)
    m.text("black", "DUE RING CHECK", 0.045, (1.523, 2.35, 0), ry(90), 0.001)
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
    for x0, x1, high, wide in ((-2.05, -1.05, 2.9, 2.26), (-1.05, 0.0, 2.7, 1.8), (0.0, 1.76, 2.5, 1.5)):  # narrower towards the frame, as it is drawn
        m.collide((x1 - x0, high, wide), ((x0 + x1) / 2, high / 2, 0))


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
        for a, b in ((-1.5, -1.18), (-0.02, 1.5)):  # up to the stair's own posts
            m.rod("yellow", (a, y0 + y, 1.2), (b, y0 + y, 1.2), 0.026)
    s = Mesh()
    stairs(s, y0, 3.6, 1.1)
    m.merge(s, (-0.6, 0, 1.2 + 3.6))
    m.box("yellow", (0.9, 0.6, 0.05), (0.75, 3.5, 1.25), bevel=0.02)
    for x in (-1.36, 0.02):
        m.collide((0.26 if x < 0 else 0.12, 1.1, 0.26), (x, y0 + 0.55, 1.3))
    m.collide((3.1, 0.1, 2.5), (0, y0 - 0.05, 0))
    for z in (-1.2, 1.2):  # the braced sides and the low rails stop you as they look
        m.collide((3.0, 2.8, 0.06), (0, 1.5, z))
    for x in (-1.5, 1.5):
        m.collide((0.09, 0.51, 2.4), (x, 0.255, 0))
    m.collide((0.26, 1.1, 2.6), (-1.6, y0 + 0.55, 0)).collide((0.26, 1.1, 2.6), (1.6, y0 + 0.55, 0))
    m.collide((3.2, 1.1, 0.26), (0, y0 + 0.55, -1.3)).collide((1.4, 1.1, 0.26), (0.8, y0 + 0.55, 1.3))
    for x in (-1.5, 1.5):
        for z in (-1.2, 1.2):
            m.collide((0.12, 2.9, 0.12), (x, 1.45, z))


@piece(far=120)
def hg_worklight(m):
    """Twin work lamps on a tripod: caged lamp heads on a yoke, with a cable down to a battery box."""
    for a in range(3):
        d = ry(120 * a) @ np.array([0.58, 0, 0])
        m.rod("steel_satin", d + (0, 0.02, 0), (0, 1.0, 0), 0.013, seg=8)
        m.rod("steel_satin", d * 0.52 + (0, 0.49, 0), (0, 0.42, 0), 0.007, seg=6)
        m.sphere("rubber", 0.024, d + (0, 0.02, 0), seg=10, rings=6)
    m.rod("steel_satin", (0, 0.36, 0), (0, 1.35, 0), 0.02, seg=12, caps=True)
    m.rod("steel_clean", (0, 1.3, 0), (0, 2.02, 0), 0.014, seg=12)
    for y in (0.42, 1.0, 1.34):
        m.cyl("plastic", 0.032, 0.05, (0, y - 0.025, 0), seg=14, bevel=0.004, color="#B8923A")
    m.rod("steel_satin", (-0.42, 2.02, 0), (0.42, 2.02, 0), 0.014, seg=10, caps=True)
    for x in (-0.24, 0.24):
        r = rx(-8)
        c = np.array([x, 2.16, 0.02])
        at = lambda a, b, d: c + r @ np.array([a, b, d])
        m.rod("steel_satin", (x - 0.18, 2.16, 0.0), (x + 0.18, 2.16, 0.0), 0.01, caps=True)  # the pivot it tilts on
        for k in (-1, 1):
            m.box("steel_satin", (0.006, 0.2, 0.03), (x + k * 0.176, 2.1, 0), bevel=0.001)
        m.box("steel_satin", (0.358, 0.006, 0.03), (x, 2.034, 0), bevel=0.001)
        m.box("plastic", (0.33, 0.23, 0.07), at(0, 0, -0.01), r, bevel=0.01, color="#B8923A")
        for k in range(7):
            m.box("steel_dark", (0.012, 0.19, 0.03), at(-0.13 + 0.043 * k, 0, -0.056), r, bevel=0)
        m.box("steel_clean", (0.29, 0.19, 0.004), at(0, 0, 0.026), r, bevel=0)
        for k in range(6):  # rows of small lamps behind glass, not one white sheet
            for q in range(4):
                m.lathe("lamp_cool", [(0.013, 0.0), (0.009, 0.004), (0, 0.005)], at(-0.115 + 0.046 * k, -0.066 + 0.044 * q, 0.028), r @ rx(90), seg=10, color=0.35)
        for k in range(4):
            m.rod("steel_satin", at(-0.15, -0.075 + 0.05 * k, 0.045), at(0.15, -0.075 + 0.05 * k, 0.045), 0.0025, seg=5)
        for k in (-1, 1):
            m.rod("steel_satin", at(k * 0.15, -0.1, 0.045), at(k * 0.15, 0.1, 0.045), 0.0035, seg=5)
            for q in (-1, 1):
                m.rod("steel_satin", at(k * 0.15, q * 0.09, 0.02), at(k * 0.15, q * 0.09, 0.046), 0.0035, seg=5)
    m.tube("rubber", smooth_path([(0.0, 2.0, -0.02), (0.03, 1.7, -0.04), (0.02, 1.2, -0.04), (0.05, 0.6, -0.05), (0.12, 0.2, -0.12), (0.2, 0.17, -0.2)], 6), 0.006, 6)
    m.box("plastic", (0.3, 0.2, 0.2), (0.3, 0.1, -0.24), bevel=0.012, color="#26282A")
    m.box("plastic", (0.31, 0.02, 0.21), (0.3, 0.15, -0.24), bevel=0.004, color="#B8923A")
    m.tube("steel_satin", smooth_path([(0.22, 0.195, -0.24), (0.24, 0.24, -0.24), (0.36, 0.24, -0.24), (0.38, 0.195, -0.24)], 4), 0.007, 6)
    m.collide((0.5, 1.0, 0.5), (0, 0.5, 0)).collide((0.12, 1.3, 0.12), (0, 1.6, 0))


@piece(far=120)
def hg_hose_reel(m):
    """Hose reel, axle along X: spoked wheels, a drum with the hose wound on it in rows, a crank, a brass nozzle."""
    y0 = 0.55
    turn = lambda r, x, a: np.array([x, y0 + r * np.sin(a), r * np.cos(a)])
    for x in (-0.24, 0.24):
        a = np.linspace(0, 2 * math.pi, 41)
        m.tube("red", [turn(0.48, x, t) for t in a], 0.014, 8, caps=False)
        for k in range(6):
            m.beam("red", turn(0.05, x, k * math.pi / 3), turn(0.475, x, k * math.pi / 3), 0.03, 0.014, bevel=0.002)
        m.rod("steel_satin", (x - 0.02, y0, 0), (x + 0.02, y0, 0), 0.055, seg=16, caps=True)
        for s in (-1, 1):
            m.beam("steel_dark", (x * 1.22, 0.02, s * 0.36), (x * 1.22, y0 + 0.02, 0), 0.05, 0.03, bevel=0.003)
            m.box("steel_dark", (0.1, 0.02, 0.1), (x * 1.22, 0.01, s * 0.37), bevel=0.003)
        m.box("steel_dark", (0.03, 0.03, 0.74), (x * 1.22, 0.05, 0), bevel=0.002)
    for z in (-0.36, 0.36):
        m.box("steel_dark", (0.58, 0.03, 0.03), (0, 0.05, z), bevel=0.002)
    m.rod("steel_satin", (-0.34, y0, 0), (0.4, y0, 0), 0.02, seg=12, caps=True)
    m.rod("steel_dark", (-0.23, y0, 0), (0.23, y0, 0), 0.273, seg=28)  # the inner rows of hose are under what you see
    rows, n = 4, 11  # wound hose: one long coil for each row
    for k in range(rows):
        t = np.linspace(0, 1, n * 22 + 1)
        a = t * n * 2 * math.pi
        x = (-0.203 + 0.406 * t) * (1 if k % 2 else -1)
        if k == rows - 1:
            t = t[:int(len(t) * 0.62)]
            a, x = a[:len(t)], x[:len(t)]
        if k < rows - 2:
            continue  # hidden under the outer rows
        r = 0.22 + 0.034 * k
        m.tube("plastic_orange", np.column_stack([x, y0 + r * np.sin(a), r * np.cos(a)]), 0.0185, 6)
    m.beam("steel_satin", (0.39, y0, 0), (0.39, y0 + 0.2, 0.08), 0.03, 0.012, bevel=0.002)
    m.rod("steel_satin", (0.39, y0 + 0.19, 0.076), (0.45, y0 + 0.19, 0.076), 0.008)
    m.rod("rubber", (0.4, y0 + 0.19, 0.076), (0.5, y0 + 0.19, 0.076), 0.018, seg=12, caps=True)
    m.collide((0.72, 1.05, 0.95), (0.02, 0.52, 0))


# ---------------------------------------------------------------- the flat
@piece(far=40)
def fl_stool(m):
    m.lathe("steel_satin", [(0, 0), (0.185, 0), (0.19, 0.006), (0.17, 0.016), (0.05, 0.03), (0.034, 0.05), (0.03, 0.4), (0.06, 0.425), (0.06, 0.435), (0, 0.435)], seg=32, crease=50)
    a = np.linspace(0, 2 * math.pi, 33)
    m.tube("steel_satin", np.column_stack([0.14 * np.cos(a), 0 * a + 0.2, 0.14 * np.sin(a)]), 0.008, 7, caps=False)
    for k in range(3):
        d = ry(120 * k) @ np.array([1.0, 0, 0])
        m.rod("steel_satin", d * 0.025 + (0, 0.2, 0), d * 0.14 + (0, 0.2, 0), 0.006)
    m.lathe("leather", [(0, 0.43), (0.165, 0.43), (0.178, 0.44), (0.182, 0.462), (0.176, 0.485), (0.15, 0.5), (0.08, 0.503), (0, 0.498)], seg=36, crease=80, color="#8FA0AE")
    m.lathe("plastic", [(0.181, 0.455), (0.186, 0.4595), (0.181, 0.464)], seg=36, color="#26282A", crease=80)
    m.collide((0.34, 0.5, 0.34), (0, 0.25, 0))


@piece(far=40)
def fl_table(m):
    m.lathe("steel_satin", [(0, 0), (0.33, 0), (0.335, 0.008), (0.31, 0.02), (0.09, 0.045), (0.052, 0.09), (0.045, 0.66), (0.09, 0.70), (0.09, 0.715), (0, 0.715)], seg=40, crease=50)
    m.box("steel_dark", (0.5, 0.012, 0.4), (0, 0.72, 0), bevel=0.002)
    m.box("timber_pale", (1.4, 0.036, 0.85), (0, 0.744, 0), bevel=0.01)
    y = 0.762
    pp.mug(m, (-0.42, y, 0.17), 30, "#9A3B2C")
    pp.mug(m, (0.47, y, 0.2), 200, "#2F5A5C")
    pp.plate(m, (0.42, y, -0.2), 0)
    pp.bowl_of_fruit(m, (0.0, y, 0.0), 20)
    m.box("plastic", (0.17, 0.008, 0.235), (-0.45, y + 0.004, -0.17), ry(-14), bevel=0.003, color="#26282A")  # a slate to read on
    m.box("screen_page", (0.15, 0.001, 0.205), (-0.45, y + 0.0083, -0.17), ry(-14), bevel=0)
    f = ry(-14) @ rx(-90)
    at = lambda x, z: np.array([-0.45, y + 0.009, -0.17]) + ry(-14) @ np.array([x, 0, z])
    m.text("screen_ink", "HUB NEWS", 0.014, at(-0.066, -0.08), f, 0.0003, align="l")
    for i in range(9):
        w = 0.13 - 0.03 * (i % 4 == 3)
        m.box("screen_ink", (w, 0.0003, 0.004), at(-0.066 + w / 2, -0.055 + 0.016 * i), ry(-14), bevel=0, color=0.5)
    m.collide((1.4, 0.77, 0.85), (0, 0.385, 0))


def pot(m, at, s=1.0):
    """A potted plant, for any place."""
    pp.plant(m, at, 0, s)


@piece(far=40)
def fl_kitchen(m):
    """Counter 4.4 m along X: cupboards, oven, hob, a sink with a real basin, jars, kettle, hanging mugs. Back at z=0, front to +Z."""
    n = 5
    w = 4.4 / n
    SX, SZ, SW, SD = 1.32, 0.34, 0.5, 0.36  # sink hole
    for x0, x1 in ((-2.2, SX - 0.29), (SX + 0.29, 2.2)):
        m.slab("satin", x0, x1, 0.1, 0.88, 0.0, 0.555, bevel=0)
    m.slab("satin", SX - 0.29, SX + 0.29, 0.1, 0.62, 0.0, 0.555, bevel=0)
    m.slab("satin", SX - 0.29, SX + 0.29, 0.62, 0.88, 0.54, 0.555, bevel=0)
    m.slab("steel_dark", -2.2, 2.2, 0, 0.1, 0.0, 0.5, bevel=0)

    def door(x, y, ww, h, z, mat="satin", handle=None):
        m.box("black", (ww + 0.02, h + 0.02, 0.004), (x, y, z - 0.012), bevel=0)
        m.box(mat, (ww, h, 0.02), (x, y, z), bevel=0.004)
        if handle:
            hy, hw = handle
            m.rod("steel_clean", (x - hw / 2, hy, z + 0.034), (x + hw / 2, hy, z + 0.034), 0.006, seg=10, caps=True)
            for s in (-1, 1):
                m.rod("steel_clean", (x + s * hw * 0.4, hy, z + 0.008), (x + s * hw * 0.4, hy, z + 0.034), 0.005)
    for i in range(n):
        x = -2.2 + w * (i + 0.5)
        if i == 1:  # oven: glass door with racks and a loaf tin behind, knobs and a clock
            m.box("steel_satin", (w - 0.014, 0.77, 0.03), (x, 0.49, 0.567), bevel=0.004)
            m.box("enamel", (w - 0.08, 0.5, 0.014), (x, 0.41, 0.587), bevel=0.004, color="#101214")
            m.box("glass_dark", (w - 0.24, 0.3, 0.004), (x, 0.4, 0.595), bevel=0.001)
            for k in range(3):
                m.box("steel_satin", (w - 0.26, 0.004, 0.001), (x, 0.31 + 0.08 * k, 0.5975), bevel=0, color=0.5)
            m.rod("steel_clean", (x - 0.34, 0.69, 0.632), (x + 0.34, 0.69, 0.632), 0.009, seg=12, caps=True)
            for s in (-1, 1):
                m.rod("steel_clean", (x + s * 0.31, 0.69, 0.58), (x + s * 0.31, 0.69, 0.632), 0.007)
                for q in (0.2, 0.32):
                    m.lathe("steel_clean", [(0.024, 0), (0.022, 0.018), (0.019, 0.021), (0, 0.021)], (x + s * q, 0.80, 0.582), rx(90), seg=24)
                    m.box("plastic", (0.003, 0.016, 0.001), (x + s * q, 0.808, 0.6035), rz(25 * s + 90 * q), bevel=0, color="#26282A")
            m.box("screen_page", (0.13, 0.04, 0.003), (x, 0.80, 0.583), bevel=0)
            m.text("screen_ink", "07:12", 0.024, (x, 0.788, 0.5846), depth=0.0004)
        elif i == 2:  # three drawers
            for y, h in ((0.75, 0.24), (0.49, 0.25), (0.23, 0.24)):
                door(x, y, w - 0.016, h, 0.567, handle=(y + 0.06, 0.3))
        else:
            for s in (-1, 1):
                door(x + s * w / 4, 0.49, w / 2 - 0.014, 0.765, 0.567, handle=(0.82, 0.16))
        if i != 3:
            m.box("satin", (w, 0.64, 0.33), (x, 2.05, 0.165), bevel=0)
            for s in (-1, 1):
                door(x + s * w / 4, 2.05, w / 2 - 0.012, 0.63, 0.342, handle=(1.79, 0.13))
        else:  # open shelves with plates and bowls
            for y in (1.74, 2.05, 2.36):
                m.box("timber_pale", (w, 0.022, 0.33), (x, y, 0.165), bevel=0.003)
            m.box("timber_pale", (w, 0.63, 0.01), (x, 2.05, 0.006), bevel=0)
            for k in range(6):
                pp.plate(m, (x - 0.24, 1.752 + 0.011 * k, 0.17), 0, "#CFC8BA", 0.115)
            for k in range(3):
                m.lathe("enamel", [(0, 0), (0.032, 0), (0.04, 0.008), (0.07, 0.05), (0.066, 0.05), (0.036, 0.012), (0, 0.01)], (x + 0.06, 1.752 + 0.012 * k, 0.17), seg=28, color=("#2F5A5C", "#C9C2B4", "#9A3B2C")[k], crease=60)
            pp.mug(m, (x + 0.25, 1.752, 0.16), 60, "#4C5A66")
            pp.jar(m, (x - 0.28, 2.061, 0.17), 10, "HONEY", "#B87A22", True, 0.12, 0.045)
            pp.jar(m, (x - 0.16, 2.061, 0.15), -8, "SALT", "#E2DFD8", True, 0.12, 0.045)
            pp.tin(m, (x + 0.02, 2.061, 0.17), 12, "#8E2F22", "TOMATO", 0.042, 0.11)
            pp.tin(m, (x + 0.12, 2.061, 0.15), -10, "#3E6B4C", "BEANS", 0.042, 0.11)
            pp.tin(m, (x + 0.27, 2.061, 0.17), 5, "#B8923A", "SOUP", 0.042, 0.11)
    # worktop with the sink cut out of it
    out = [(-2.22, 0.0), (2.22, 0.0), (2.22, 0.63), (-2.22, 0.63)]
    hole = pp._ring(SW / 2, SD / 2, 0.055, 40) + (SX, SZ)
    m.prism("steel_satin", out, 0.036, (0, 0.88, 0), holes=[hole[::-1]], color=0.75)
    pp.sink(m, (SX, 0.916, SZ), 0, SW, SD)
    pp.tap(m, (SX, 0.916, 0.075), 0)
    for k in range(6):  # draining grooves
        m.box("steel_clean", (0.24, 0.002, 0.006), (SX - 0.45, 0.9165, 0.2 + 0.045 * k), bevel=0)
    pp.plate(m, (SX - 0.45, 0.918, 0.3), 0, "#CFC8BA", 0.11)
    pp.mug(m, (SX - 0.36, 0.918, 0.17), 120, "#C9C2B4")
    m.lathe("glass_clear", [(0, 0), (0.026, 0), (0.028, 0.004), (0.028, 0.1), (0.018, 0.115), (0.012, 0.12)], (SX + 0.31, 0.916, 0.09), seg=20)  # washing-up liquid
    m.lathe("plastic", [(0, 0.003), (0.0265, 0.003), (0.0265, 0.075), (0, 0.075)], (SX + 0.31, 0.916, 0.09), seg=20, color="#5E8F4A")
    m.lathe("plastic", [(0.013, 0.12), (0.013, 0.135), (0.006, 0.137), (0.006, 0.15), (0, 0.15)], (SX + 0.31, 0.916, 0.09), seg=14, color="#D8D2C4")
    m.box("plastic", (0.09, 0.028, 0.055), (SX + 0.31, 0.93, 0.19), ry(12), bevel=0.006, color="#C9B13E")  # sponge
    m.box("plastic", (0.09, 0.008, 0.055), (SX + 0.31, 0.948, 0.19), ry(12), bevel=0.002, color="#3E6B4C")
    m.box("tile_white", (4.4, 0.81, 0.02), (0, 1.32, 0.01), bevel=0)
    m.box("steel_satin", (4.2, 0.012, 0.045), (0, 1.724, 0.3), bevel=0.002)
    m.box("lamp_warm", (4.1, 0.004, 0.02), (0, 1.717, 0.3), bevel=0, color=0.3)
    pp.hob(m, (-0.45, 0.916, 0.33), 0)
    pp.kettle(m, (-0.45 + 0.155, 0.9235, 0.225), 0)
    # a rail with hooks: mugs, a ladle, a spatula
    m.rod("steel_clean", (-2.05, 1.52, 0.07), (-0.95, 1.52, 0.07), 0.007, seg=10, caps=True)
    for x in (-2.0, -1.5, -1.0):
        m.rod("steel_clean", (x, 1.52, 0.018), (x, 1.52, 0.07), 0.006)
        m.cyl("steel_clean", 0.016, 0.004, (x, 1.52, 0.02), rx(90), seg=14)
    for i, c in enumerate(("#B8923A", "#4C5A66", "#C9C2B4", "#9A3B2C")):
        x = -1.92 + 0.12 * i
        a = np.linspace(-0.4, 3.9, 12)
        m.tube("steel_clean", np.column_stack([0 * a + x, 1.512 + 0.012 * np.sin(a), 0.07 + 0.012 * np.cos(a)]), 0.0025, 5)
        pp.mug(m, (x, 1.44, 0.072), 0, c, tilt=rz(90) @ ry(0))
    for x, kind in ((-1.33, 0), (-1.2, 1), (-1.08, 2)):
        m.box("steel_clean", (0.014, 0.22, 0.003), (x, 1.415, 0.079), bevel=0.001)
        m.tube("steel_clean", [(x, 1.52, 0.079), (x, 1.531, 0.074), (x, 1.529, 0.066)], 0.003, 5)
        if kind == 0:
            m.lathe("steel_clean", [(0, -0.03), (0.025, -0.022), (0.036, 0), (0.034, 0), (0.023, -0.02), (0, -0.027)], (x, 1.295, 0.105), rx(20), seg=20, crease=80)
        elif kind == 1:
            m.box("steel_clean", (0.07, 0.09, 0.003), (x, 1.27, 0.079), bevel=0.001)
            for k in (-0.018, 0, 0.018):
                m.box("black", (0.006, 0.055, 0.0004), (x + k, 1.265, 0.0807), bevel=0)
        else:
            for k in range(3):
                a = np.linspace(0, 2 * math.pi, 17)
                m.tube("steel_clean", np.column_stack([0.026 * np.sin(a) * math.cos(k * 1.05), 1.262 - 0.05 * np.cos(a), 0.026 * np.sin(a) * math.sin(k * 1.05)]) + (x, 0, 0.09), 0.0016, 4, caps=False)
    for i, (lab, fill, glass, h) in enumerate((("FLOUR", "#E6E0D2", False, 0.21), ("SUGAR", "#EDE9E0", True, 0.185), ("COFFEE", "#3B2416", True, 0.165), ("TEA", "#5B4A2C", False, 0.145))):
        pp.jar(m, (-1.98 + 0.135 * i, 0.916, 0.14), -6 + 5 * i, lab, fill, glass, h, 0.058 - 0.003 * i, ("#A9794E", "", "", "#3F6A62")[i])
    m.box("timber", (0.3, 0.022, 0.2), (-1.32, 0.927, 0.36), ry(8), bevel=0.005)  # board, loaf and knife
    loaf = [(0.0, -0.105), (0.03, -0.1), (0.046, -0.07), (0.05, 0.0), (0.046, 0.05), (0.03, 0.078), (0, 0.083)]
    m.lathe("plastic", loaf, (-1.34, 0.972, 0.35), ry(8) @ rz(90), seg=20, color="#9C6431", crease=80)
    m.lathe("plastic", [(0, 0), (0.0455, 0), (0.0455, 0.018), (0, 0.018)], (-1.236, 0.970, 0.335), ry(8) @ rz(78), seg=20, color="#D9BE92")
    m.prism("steel_clean", [(0, -0.013), (0.16, 0.002), (0.17, 0.01), (0, 0.012)], 0.002, (-1.4, 0.938, 0.435), ry(6))
    m.box("plastic", (0.1, 0.014, 0.02), (-1.45, 0.939, 0.44), ry(6), bevel=0.004, color="#26282A")
    # towel over the drawer rail, with a stripe and a real fold
    tx = -2.2 + w * 2.5
    stripe = lambda u, v: _rgb("#D8CDB8") if 0.72 < v < 0.8 or 0.86 < v < 0.9 else _rgb("#B5602F")
    def towel(u, v):  # up the back, over the rail and down the front
        s = v * 0.64
        if s < 0.26:
            y, z = 0.558 + s, -0.0085
        elif s < 0.286:
            t = (s - 0.26) / 0.026 * math.pi
            y, z = 0.818 + 0.0085 * math.sin(t), -0.0085 * math.cos(t)
        else:
            y, z = 0.818 - (s - 0.286), 0.0085
        low = max(0, 0.80 - y)
        return (tx - 0.1 + 0.2 * u * (1 - 0.1 * low), y, 0.601 + z + (0.012 * low + 0.03 * low * math.sin(u * 13 + s)) * (1 if z > 0 else 0))
    m.sheet("cloth", towel, 18, 48, color=lambda u, v: _rgb("#D8CDB8") if 0.84 < v < 0.88 or 0.91 < v < 0.93 else _rgb("#B5602F"))
    pp.plant(m, (2.02, 0.916, 0.3), 0, 0.95)
    m.collide((4.44, 0.92, 0.64), (0, 0.46, 0.32)).collide((4.4, 0.7, 0.37), (0, 2.05, 0.185))


@piece(far=40)
def fl_seat(m):
    """Window seat 4.6 m along X: a boxed base with drawers, three seat cushions, three back cushions, pillows, a throw.
    Back at z=0, front to +Z."""
    m.box("satin", (4.6, 0.26, 0.66), (0, 0.17, 0.33), bevel=0.004)
    m.box("black", (4.5, 0.05, 0.6), (0, 0.025, 0.31), bevel=0)
    m.box("timber_pale", (4.64, 0.03, 0.72), (0, 0.315, 0.36), bevel=0.006)
    for i in range(4):
        x = -1.725 + 1.15 * i
        m.box("black", (1.12, 0.222, 0.004), (x, 0.172, 0.6605), bevel=0)
        m.box("satin", (1.108, 0.21, 0.016), (x, 0.172, 0.669), bevel=0.004)
        m.box("steel_clean", (0.2, 0.012, 0.012), (x, 0.23, 0.692), bevel=0.003)
        for s in (-0.085, 0.085):
            m.box("steel_clean", (0.01, 0.01, 0.022), (x + s, 0.23, 0.683), bevel=0)
    col = "#7A5A46"
    for i in range(3):
        x = -1.52 + 1.52 * i
        pp.cushion(m, (x, 0.33, 0.37), 0, (1.505, 0.15, 0.68), "cloth", col, 0.03, 0.022, True, i)
        pp.cushion(m, (x, 0.475, 0.135), 0, (1.49, 0.13, 0.36), "cloth", "#86654F", 0.02, 0.012, True, 7 + i, tilt=rx(102))
    for x, z, yaw, c, k, s in ((-1.95, 0.33, 14, "#B5602F", 1, 1.0), (-1.55, 0.36, -10, "#C9B48A", 2, 0.86), (1.93, 0.33, -13, "#4F7566", 3, 1.0)):
        pp.pillow(m, (x, 0.525, z), yaw, (0.46, 0.17, 0.46), "cloth", c, k, 0.12, tilt=rx(72) @ np.eye(3), scale=s)
    fold = lambda u, v: 0.007 * math.sin(16 * u + 3 * v) + 0.004 * math.sin(31 * u - 5 * v)
    band = lambda u, v: _rgb("#D8CDB8") if int(v * 24) % 6 == 0 else _rgb("#3F5A66")
    def throw(u, v):  # over the edge of the seat and down its front
        x = 0.62 + 0.5 * u + 0.03 * v
        s = 0.92 * v
        if s < 0.42:
            return (x, 0.506 + 0.003 * math.sin(6 * u) + abs(fold(u, v)), 0.30 + s)
        t = min((s - 0.42) / 0.06, 1) * math.pi / 2
        return (x, 0.506 - 0.04 * (1 - math.cos(t)) - max(0, s - 0.48) + abs(fold(u, v)) * math.cos(t), 0.72 + 0.008 * math.sin(t) + fold(u, v) * (0.4 + v) + 0.006)
    m.sheet("cloth", throw, 30, 36, color=band)
    for i in range(26):  # its fringe
        u = (i + 0.5) / 26
        p = np.array(throw(u, 1.0))
        m.rod("cloth", p, p + (0.002, -0.03, 0.001), 0.0025, seg=4, color="#D8CDB8")
    m.collide((4.6, 0.5, 0.72), (0, 0.25, 0.36)).collide((4.5, 0.36, 0.16), (0, 0.66, 0.1))


@piece(far=40)
def fl_bed(m):
    """Bed 2.1 m along X, head at -X, back against z=0, front to +Z, with drawers and a curtain rail."""
    m.box("black", (2.12, 0.05, 0.98), (0, 0.025, 0.5), bevel=0)
    m.box("satin", (2.2, 0.35, 1.04), (0, 0.22, 0.54), bevel=0.008)
    m.box("satin", (0.05, 0.98, 1.05), (-1.09, 0.49, 0.545), bevel=0.012)
    m.box("satin", (0.05, 0.56, 1.05), (1.09, 0.28, 0.545), bevel=0.012)
    m.box("timber_pale", (2.13, 0.09, 0.03), (0, 0.42, 1.06), bevel=0.008)
    for i in range(3):
        x = -0.7 + 0.7 * i
        m.box("black", (0.7, 0.262, 0.004), (x, 0.215, 1.061), bevel=0)
        m.box("satin", (0.674, 0.25, 0.016), (x, 0.215, 1.069), bevel=0.004)
        if i == 0:
            continue  # the head end is a fixed panel: the gun wall's bench stands before it
        m.box("steel_clean", (0.18, 0.012, 0.012), (x, 0.28, 1.094), bevel=0.003)
        for s in (-0.075, 0.075):
            m.box("steel_clean", (0.01, 0.01, 0.022), (x + s, 0.28, 1.084), bevel=0)
    pp.cushion(m, (0, 0.395, 0.53), 0, (2.1, 0.17, 0.98), "linen", 0.95, 0.018, 0.006, True, 4)
    q = np.random.default_rng(12).random(8) * 6.28
    def soft(x, z):  # what the cover lies over: someone slept here
        big = 0.045 * math.sin(2.2 * x + q[0]) * math.sin(3.4 * z + q[1]) + 0.030 * math.sin(4.7 * x - 3.1 * z + q[2])
        wr = 0.010 * math.sin(13 * x + 5 * z + 1.6 * math.sin(5 * z + q[3])) + 0.006 * math.sin(23 * z - 8 * x + 2 * math.sin(6 * x + q[4]))
        return 0.055 + abs(big) + wr
    def cover(u, v):
        x, s = -0.40 + 1.455 * u, 1.36 * v
        z = 0.05 + s
        edge = 1.015
        turn = 0.045 * math.exp(-((u - 0.02) * 14) ** 2)  # the folded top edge
        if z < edge:
            f = min(1, (edge - z) * 9) ** 0.5
            return (x + 0.01 * math.sin(9 * z), 0.578 + (soft(x, z) + turn) * (0.35 + 0.65 * f) - 0.075 * math.exp(-(s / 0.035) ** 2), z)  # tucked in at the wall
        t = min((z - edge) / 0.07, 1.0)
        a = t * math.pi / 2
        d = max(0, z - edge - 0.07)
        out = 0.012 * math.sin(17 * x + q[5]) + 0.007 * math.sin(33 * x + q[6])
        return (x, 0.578 + (soft(x, edge) + turn) * 0.35 - 0.04 * (1 - math.cos(a)) - d, edge + 0.105 * math.sin(a) + out * min(1, d * 6) + 0.006)
    quilt = lambda u, v: _rgb("#8E9FAE") if u < 0.07 else _rgb("#4B6076") * (0.94 + 0.12 * (int(v * 22) % 2))
    m.sheet("cloth", cover, 76, 60, color=quilt)
    pp.pillow(m, (-0.78, 0.565, 0.33), 86, (0.62, 0.17, 0.42), "linen", 1.0, 5, 0.3)
    pp.pillow(m, (-0.74, 0.565, 0.76), 97, (0.6, 0.16, 0.40), "linen", 0.92, 6, 0.15)
    m.rod("steel_clean", (-1.1, 2.3, 1.21), (1.1, 2.3, 1.21), 0.012, seg=12, caps=True)
    for x in (-1.06, 1.06):  # brackets from the wall
        m.rod("steel_clean", (x, 2.3, 0), (x, 2.3, 1.21), 0.008)
        m.cyl("steel_clean", 0.022, 0.006, (x, 2.3, 0), rx(90), seg=14)
    fold = lambda u, v: math.sin(6.5 * 2 * math.pi * u + 0.5 * math.sin(3 * v + 5 * u))  # drawn back into deep folds that open towards the hem
    def hang(u, v):
        f, deep = fold(u, v), (0.022 + 0.04 * min(1, v * 5)) * (0.8 + 0.2 * math.sin(9 * u + 2 * v))
        return (0.80 + (0.27 + 0.05 * v) * u + 0.012 * math.cos(13 * math.pi * u) * min(1, v * 5), 2.272 - 2.0 * v, 1.21 + deep * math.copysign(abs(f) ** 0.7, f))
    m.sheet("linen", hang, 170, 14, color=lambda u, v: np.full(3, 0.62 + 0.14 * (1 + fold(u, v))))  # darker down in the folds
    a = np.linspace(0, 2 * math.pi, 13)
    for i in range(9):
        x = 0.79 + 0.034 * i
        m.tube("steel_satin", np.column_stack([0 * a + x, 2.29 + 0.02 * np.sin(a), 1.21 + 0.02 * np.cos(a)]), 0.0022, 5, caps=False)
    # shelf of books, a reading lamp, a photograph
    m.box("timber_pale", (1.0, 0.028, 0.21), (-0.5, 1.5, 0.105), bevel=0.004)
    for x in (-0.9, -0.1):
        m.prism("steel_satin", [(0, -0.12), (0, 0), (0.17, 0)], 0.006, (x, 1.486, 0), np.array([[0, 1, 0], [0, 0, 1], [1, 0, 0]], float) @ np.diag([1, 1, 1.0]))
    g = np.random.default_rng(8)
    x, shelf = -0.95, []
    for c, t in (("#7A2C22", "TIDES"), ("#3B4854", "ENGINE CARE"), ("#8C6B2A", "FAR ROADS"), ("#24474A", "VANTRY"), ("#C1B69F", "LETTERS"), ("#5A2A22", "KNOTS"), ("#2C4A36", "PLANTS"), ("#33363B", "LAW OF SPACE")):
        w, h = 0.024 + 0.02 * g.random(), 0.19 + 0.05 * g.random()
        shelf.append((w, h, c, t))
    pp.book_rack(m, (x, 1.514, 0.105), shelf, 0.15)
    m.box("timber", (0.13, 0.16, 0.012), (-0.22, 1.596, 0.09), rx(-10), bevel=0.003)
    m.printed("workshop", "photo", at=(-0.22, 1.597, 0.0965), rot=rx(-10), hold="flat", shadow=False)
    m.cyl("steel_clean", 0.035, 0.012, (-0.86, 1.22, 0), rx(90), seg=20)
    m.tube("steel_clean", smooth_path([(-0.86, 1.22, 0.01), (-0.86, 1.24, 0.09), (-0.84, 1.3, 0.16), (-0.82, 1.29, 0.21)], 6), 0.006, 8)
    m.lathe("enamel", [(0.055, -0.07), (0.045, -0.02), (0.018, 0.012), (0, 0.014)], (-0.815, 1.275, 0.225), rx(-25), seg=26, color="#B8923A", crease=60)
    m.lathe("lamp_warm", [(0.0, -0.045), (0.051, -0.045)], (-0.815, 1.275, 0.225), rx(-25), seg=20, color=0.35)
    m.collide((2.2, 0.62, 1.08), (0, 0.31, 0.54)).collide((0.05, 0.98, 1.05), (-1.09, 0.49, 0.545))


def hanger(m, x, y, z=0.3, w=0.4):
    """Wooden clothes hanger on a rail along X at height y: hook over the rail, arms along Z."""
    a = np.linspace(-0.6, 3.6, 14)
    r = 0.019
    m.tube("steel_clean", np.vstack([np.column_stack([0 * a + x, y + r * np.sin(a), z + r * np.cos(a)]), [(x, y - 0.03, z - 0.004), (x, y - 0.075, z)]]), 0.0024, 6)
    for s in (-1, 1):
        q = smooth_path([(x, y - 0.075, z), (x, y - 0.088, z + s * w * 0.2), (x, y - 0.118, z + s * w * 0.42), (x, y - 0.14, z + s * w * 0.5)], 4)
        m.tube("timber_pale", q, 0.008, 7)


@piece(far=40)
def fl_fridge(m):
    """Fridge 0.68 x 1.86 x 0.66 m with the freezer below. Back at z=0, front to +Z."""
    for x in (-0.28, 0.28):
        for z in (0.08, 0.54):
            m.cyl("rubber", 0.022, 0.03, (x, 0, z), seg=10)
    m.box("wall_panel_dark", (0.66, 1.82, 0.57), (0, 0.94, 0.295), bevel=0.012)
    m.box("black", (0.6, 0.07, 0.01), (0, 0.075, 0.582), bevel=0)
    for k in range(9):  # grille over the motor
        m.box("steel_dark", (0.012, 0.05, 0.008), (-0.24 + 0.06 * k, 0.075, 0.59), bevel=0)
    for y, h in ((0.41, 0.56), (1.275, 1.15)):
        m.box("rubber", (0.64, h - 0.02, 0.014), (0, y, 0.587), bevel=0)
        m.box("enamel", (0.68, h, 0.062), (0, y, 0.624), bevel=0.014, color="#C9C2B0")
    for y0, y1 in ((0.42, 0.64), (0.78, 1.2)):
        m.rod("steel_clean", (-0.27, y0, 0.7), (-0.27, y1, 0.7), 0.009, seg=10, caps=True)
        for y in (y0 + 0.03, y1 - 0.03):
            m.rod("steel_clean", (-0.27, y, 0.65), (-0.27, y, 0.7), 0.007, seg=8)
    m.box("steel_clean", (0.11, 0.022, 0.003), (0.22, 1.79, 0.6565), bevel=0.001)
    m.text("black", "KEEPWELL", 0.011, (0.22, 1.7845, 0.6585), depth=0.001)
    m.collide((0.68, 1.86, 0.68), (0, 0.93, 0.34))


@piece(far=40)
def fl_heater(m):
    """Low room heater 1.8 m wide, two pipes down into the floor. Back at z=0."""
    m.box("satin", (1.8, 0.5, 0.018), (0, 0.45, 0.06), bevel=0.006)
    m.box("satin", (1.8, 0.03, 0.09), (0, 0.7, 0.045), bevel=0.006)
    for k in range(36):
        m.box("satin", (0.018, 0.42, 0.014), (-0.8575 + 0.049 * k, 0.45, 0.074), bevel=0.004)
    for x in (-0.86, 0.86):
        m.rod("steel_satin", (x, -0.005, 0.04), (x, 0.22, 0.04), 0.012, seg=12)
        m.cyl("steel_satin", 0.028, 0.012, (x, 0.018, 0.04), seg=16)
    m.cyl("steel_clean", 0.02, 0.05, (0.86, 0.17, 0.04), rx(90), seg=16)
    m.collide((1.8, 0.72, 0.1), (0, 0.36, 0.05))


@piece(far=40)
def fl_wardrobe(m):
    """Suit wardrobe 2 m wide: a mirror door shut on the left, the right side open with work clothes on hangers and boots below. Back at z=0."""
    for x in (-1, 0.1, 1):
        m.box("wall_panel_dark", (0.036, 2.3, 0.6), (x, 1.15, 0.3), bevel=0.004)
    m.box("timber", (2.036, 0.04, 0.6), (0, 2.3, 0.3), bevel=0.004)
    m.box("timber", (2.0, 0.03, 0.58), (0, 0.095, 0.29), bevel=0)
    m.box("black", (2.0, 0.08, 0.54), (0, 0.04, 0.27), bevel=0)
    m.box("timber", (2, 2.2, 0.02), (0, 1.15, 0.01), bevel=0)
    m.box("satin", (1.076, 2.17, 0.024), (-0.45, 1.19, 0.588), bevel=0.004)
    m.box("steel_satin", (0.72, 1.82, 0.006), (-0.45, 1.25, 0.603), bevel=0.002)
    m.box("steel_clean", (0.69, 1.79, 0.002), (-0.45, 1.25, 0.6065), bevel=0)
    m.rod("steel_clean", (0.03, 1.0, 0.635), (0.03, 1.3, 0.635), 0.008, seg=10, caps=True)
    for y in (1.03, 1.27):
        m.rod("steel_clean", (0.03, y, 0.598), (0.03, y, 0.635), 0.006)
    y = 2.0
    m.rod("steel_clean", (0.118, y, 0.3), (0.982, y, 0.3), 0.014, seg=14)
    for x in (0.119, 0.978):
        m.cyl("steel_satin", 0.03, 0.006, (x, y, 0.3), rz(-90), seg=18)
    m.box("steel_satin", (0.8, 0.014, 0.03), (0.55, 2.272, 0.5), bevel=0.002)
    m.box("lamp_warm", (0.76, 0.004, 0.02), (0.55, 2.264, 0.5), bevel=0, color=0.35)
    for x, body, dye, part, yaw in ((0.235, "m", "#6F7A52", "coverall", 86), (0.40, "f", "#4C5A66", "jacket", 93), (0.565, "m2", "#B5602F", "coverall", 88), (0.73, "m", "#8C7A60", "jacket", 95), (0.875, "f2", "#39424A", "coverall", 90)):
        hanger(m, x, y)
        m.merge(garment(body, dye, part), (x, y - 0.045, 0.3), ry(yaw), (0.86, 1, 0.86))
    m.merge(boots(), (0.34, 0.11, 0.33), ry(176))
    m.merge(boots(), (0.74, 0.11, 0.34), ry(188), tint=(1.6, 1.15, 0.8))
    m.collide((2.04, 2.32, 0.62), (0, 1.16, 0.31))


@piece(far=40)
def fl_gunwall(m):
    """Lit rack 2.2 m wide: the hand tool on hooks, empty places for what comes next, a bench drawer below. Back at z=0."""
    m.box("timber_pale", (2.2, 1.46, 0.03), (0, 1.4, 0.015), bevel=0.004, color=0.8)
    for x in (-1.09, 1.09):
        m.box("steel_dark", (0.03, 1.5, 0.06), (x, 1.4, 0.03), bevel=0.003)
    m.box("steel_dark", (2.24, 0.03, 0.16), (0, 2.15, 0.08), bevel=0.004)
    m.box("steel_dark", (2.24, 0.07, 0.012), (0, 2.13, 0.165), bevel=0.003)
    m.box("lamp_cool", (2.0, 0.006, 0.05), (0, 2.132, 0.1), bevel=0, color=0.5)

    def hook(x, y, reach=0.075):
        m.box("steel_satin", (0.03, 0.07, 0.006), (x, y + 0.012, 0.033), bevel=0.002)
        m.cyl("steel_clean", 0.005, 0.003, (x, y + 0.036, 0.036), rx(90), seg=8)
        path = [(x, y, 0.034), (x, y, 0.034 + reach * 0.85), (x, y + 0.006, 0.034 + reach * 0.97), (x, y + 0.024, 0.034 + reach)]
        m.tube("rubber", path, 0.0065, 8)

    def card(x, y, s, w=0.26):
        m.box("steel_satin", (w, 0.04, 0.003), (x, y, 0.0315), bevel=0.001)
        m.text("plastic", s, 0.018, (x, y - 0.009, 0.033), depth=0.0006, color="#17181A")
    # the real tool, side on, muzzle to the right as you look at it
    tx, ty = -0.55, 1.62
    m.merge(gear("tool/dray_hand_tool"), (tx, ty, 0.098), ry(-90), 1.0)
    hook(tx + 0.085, ty - 0.011, 0.11)
    hook(tx + 0.15, ty - 0.011, 0.11)
    m.box("steel_satin", (0.07, 0.05, 0.034), (tx - 0.01, ty + 0.062, 0.047), bevel=0.003)  # magnet pad behind the body
    card(tx, ty - 0.29, "HAND TOOL  DRAY NO. 3", 0.34)
    for x, y, w, s in ((0.45, 1.85, 0.6, "LONG ARM"), (0.45, 1.5, 0.5, "CARBINE"), (0.45, 1.16, 0.26, "SIDEARM"), (-0.55, 1.05, 0.26, "BLADE")):
        for k in (-1, 1):
            hook(x + k * w / 2, y)
        card(x, y - 0.1, s)
    m.box("timber", (2.2, 0.04, 0.36), (0, 0.635, 0.18), bevel=0.005)
    m.box("blue_grey", (2.14, 0.54, 0.33), (0, 0.345, 0.17), bevel=0.004)
    m.box("black", (2.1, 0.08, 0.3), (0, 0.04, 0.155), bevel=0)
    for i in range(4):
        for k, (y, h) in enumerate(((0.52, 0.16), (0.29, 0.27))):
            x = -0.795 + 0.53 * i
            m.box("black", (0.516, h + 0.012, 0.003), (x, y, 0.3355), bevel=0)
            m.box("blue_grey", (0.506, h, 0.014), (x, y, 0.342), bevel=0.003)
            m.box("steel_clean", (0.16, 0.012, 0.012), (x, y + h * 0.2, 0.366), bevel=0.003)
            for s in (-0.065, 0.065):
                m.box("steel_clean", (0.01, 0.01, 0.022), (x + s, y + h * 0.2, 0.356), bevel=0)
    pp.carton(m, (0.75, 0.655, 0.17), 4, (0.26, 0.12, 0.18), "#5B6250", "CELLS", 1)
    pp.rag(m, (0.2, 0.655, 0.18), 0, "#8C7A60", 9)
    pp.tin(m, (-0.2, 0.655, 0.16), 5, "#2F5A5C", "OIL", 0.03, 0.09)
    m.collide((2.2, 0.66, 0.37), (0, 0.33, 0.185)).collide((2.2, 1.5, 0.1), (0, 1.4, 0.05))


@piece(far=40)
def fl_trophies(m):
    """Trophy shelf 2 m wide, nearly empty: this is a new pilot. Back at z=0."""
    for y in (1.05, 1.5, 1.95):
        m.box("timber", (1.95, 0.03, 0.26), (0, y, 0.13), bevel=0.004)
        m.box("steel_satin", (1.9, 0.008, 0.024), (0, y - 0.018, 0.235), bevel=0)
        m.box("lamp_warm", (1.86, 0.003, 0.012), (0, y - 0.0235, 0.235), bevel=0, color=0.25)
    for x in (-0.985, 0.985):
        m.box("steel_dark", (0.024, 1.1, 0.26), (x, 1.5, 0.13), bevel=0.003)
    # a school cup with a plinth and a plate
    m.box("timber_dark", (0.12, 0.05, 0.12), (-0.62, 1.54, 0.13), bevel=0.004)
    m.box("steel_clean", (0.07, 0.022, 0.001), (-0.62, 1.54, 0.1905), bevel=0, color="#C8A860")
    m.text("plastic", "BEST LANDING", 0.0085, (-0.62, 1.5365, 0.191), depth=0.0004, color="#26282A")
    cup = [(0, 0), (0.042, 0), (0.042, 0.006), (0.018, 0.018), (0.009, 0.034), (0.013, 0.046), (0.009, 0.058), (0.02, 0.074), (0.05, 0.10), (0.06, 0.15), (0.064, 0.19), (0.061, 0.19), (0.056, 0.15), (0.045, 0.104), (0, 0.09)]
    m.lathe("steel_clean", cup, (-0.62, 1.565, 0.13), seg=36, color="#D8B45A", crease=60)
    for s in (-1, 1):
        m.tube("steel_clean", smooth_path([(-0.62 + s * 0.061, 1.735, 0.13), (-0.62 + s * 0.096, 1.74, 0.13), (-0.62 + s * 0.098, 1.70, 0.13), (-0.62 + s * 0.05, 1.665, 0.13)], 6), 0.0042, 7, color="#D8B45A")
    # a lump of lampstone from Vantry on a stand: facets that catch the light
    g = np.random.default_rng(21)
    m.box("timber_dark", (0.17, 0.02, 0.12), (0.12, 1.075, 0.13), bevel=0.003)
    for k in range(5):
        h, r = 0.07 + 0.07 * g.random(), 0.018 + 0.012 * g.random()
        q = rz(34 * (g.random() - 0.5)) @ rx(34 * (g.random() - 0.5))
        at = (0.12 + 0.09 * (g.random() - 0.5), 1.08, 0.13 + 0.05 * (g.random() - 0.5))
        m.lathe("enamel", [(r * 0.8, 0), (r, h * 0.65), (0, h)], at, q, seg=6, color="#D89A4A", crease=5)
    m.sphere("rock", 0.05, (0.12, 1.085, 0.13), seg=9, rings=5, squash=0.45, color=0.7)
    card = lambda x, y, s: (m.box("paper", (0.12, 0.026, 0.001), (x, y, 0.2606), bevel=0, color="#E9E0C9"), m.text("plastic", s, 0.012, (x, y - 0.006, 0.2612), depth=0.0004, color="#26282A"))
    card(0.12, 1.05, "LAMPSTONE")
    # the Tern as a desk model, from the ship's own shape
    m.lathe("timber_dark", [(0, 0), (0.07, 0), (0.07, 0.012), (0.06, 0.018), (0, 0.018)], (0.42, 1.515, 0.13), seg=30)
    m.rod("steel_clean", (0.42, 1.53, 0.13), (0.42, 1.65, 0.13), 0.004)
    m.merge(ship("tern", 0.46), (0.42, 1.605, 0.13), ry(90) @ rx(6))
    card(0.42, 1.5, "TERN")
    # licence in a frame, and a pilot's cap badge
    m.box("timber_dark", (0.3, 0.234, 0.014), (0.68, 1.178, 0.075), rx(-10), bevel=0.004)
    m.printed("workshop", "licence", at=(0.68, 1.179, 0.0832), rot=rx(-10), hold="flat", shadow=False)
    m.collide((2.0, 1.1, 0.27), (0, 1.5, 0.135))
