"""Harrow station kit: yellow steel frames, open pipe runs, grating floors, furnaces, scaffold and a pier.

Pivots (metres, 4 m grid, wall height 4 m)
  hw_*  rooms. Walls are centred on the grid line and finished on both sides; pipes and gear are on +Z.
        Floors have their walking surface at y=0 and hide 0.45 m of pipes under the grating.
  hx_*  outside. Everything stands on y=0 unless its note says otherwise.
  hp_*  props. They stand on y=0, centred, with the front to +Z.
"""
import math

import numpy as np

from ..vantry import goods as VG
from ..vantry.cutting import tub
from ..kit import mesh as kit_mesh
from ..kit.mesh import I3, align_y, rx, ry, rz, smooth_path
from ..kit.place import Kit
from ..kit.screens import page
from ..kit.stone import boulder, ground_stone
from .station import stairs

KIT = Kit("harrow")


class Mesh(kit_mesh.Mesh):
    """Harrow is all tanks, pipes and drums. Whatever is round gets enough sides that none of it bulges more than FLAT
    metres from flat, however few were asked for: at arm's length a large pipe with ten sides looks like a pencil."""
    FLAT = 0.004

    def sides(self, r, seg, arc=360.0):
        if r <= self.FLAT:
            return seg
        if seg >= 8 and r >= 0.025:
            seg = max(seg, 14)      # knobs, lamps and handles
        return max(seg, min(72, math.ceil(math.pi / math.acos(1 - self.FLAT / r) * arc / 360)))

    def lathe(self, mat, profile, at=(0, 0, 0), rot=I3, seg=24, color=1.0, arc=360.0, crease=35.0):
        r, y = [[float(p[k]) for p in profile] for k in (0, 1)]
        nut = seg == 6 and max(y) - min(y) < 1.5 * max(r)
        return super().lathe(mat, profile, at, rot, seg if nut else self.sides(max(r), seg, arc), color, arc, crease)

    def sphere(self, mat, r, at=(0, 0, 0), seg=16, rings=8, squash=1.0, color=1.0, half=False):
        return super().sphere(mat, r, at, seg, max(rings, self.sides(r, seg) // (4 if half else 2)), squash, color, half)

    def tube(self, mat, path, r, seg=8, color=1.0, caps=True):
        return super().tube(mat, path, r, self.sides(r, seg), color, caps)


def piece(name=None, far=0.0):
    """Decorator: the function fills a fresh Mesh."""
    def deco(fn):
        m = Mesh()
        fn(m)
        KIT.add(name or fn.__name__, m, far)
        return fn
    return deco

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
    soot = lambda y: np.interp(y, [0, 0.5, 1.6, 3.0, top], [floor, 0.72, 1, 0.95, 0.7])
    m.shade(lambda p: soot(p[:, 1]))
    for mat, i, y0, y1 in getattr(m, "runs", ()):  # a sheet has corners only, so what runs over it goes by those
        p, n, uv, c, t = m.parts[mat][i]
        y = p[:, 1]
        m.parts[mat][i] = (p, n, uv, c * (np.interp(y, [y0, y1], [soot(y0), soot(y1)]) / soot(y))[:, None], t)
    return m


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
    at, round_ = np.asarray(at, float), 18 if r < 0.15 else 48  # a big one is looked at from near
    m.cyl("steel_dark", r, 0.05, at, rx(90), seg=round_)
    m.cyl("gold_foil", r * 1.04, 0.012, at + [0, 0, 0.045], rx(90), seg=round_)
    m.cyl("paint_white", r * 0.88, 0.004, at + [0, 0, 0.056], rx(90), seg=round_)
    m.box("black", (0.008, r * 0.8, 0.003), at + rz(turn) @ np.array([0, r * 0.3, 0.063]), rz(turn), bevel=0)
    for k in range(7):
        q = rz(-120 + 40 * k)
        m.box("black", (0.006, r * 0.16, 0.002), at + q @ np.array([0, r * 0.72, 0.062]), q, bevel=0)


def caged_lamp(m, at, down=True, bulb="lamp_warm"):
    """Warm bulb in a wire cage, hanging from `at`."""
    at, s = np.asarray(at, float), -1 if down else 1
    m.cyl("steel_dark", 0.075, 0.07, at + [0, -0.07 if down else 0, 0], seg=12)
    m.sphere(bulb, 0.055, at + [0, s * 0.15, 0], seg=10, rings=6, squash=1.4)
    for a in range(6):
        q = ry(60 * a)
        m.tube("steel_dark", [at + q @ np.array(v, float) for v in ((0.07, s * 0.06, 0), (0.095, s * 0.16, 0), (0.06, s * 0.25, 0), (0, s * 0.265, 0))],
               0.006, seg=4, caps=False)
    m.lathe("steel_dark", [(0.09, -0.006), (0.1, -0.006), (0.1, 0.006), (0.09, 0.006)], at + [0, s * 0.16, 0], seg=12)


def beacon(m, at, r, mat="lamp_red"):
    """Warning lamp: a smooth lens `r` across its half width on a collar and a foot, under a dark cap. `at` is the middle of the lens."""
    at = np.asarray(at, float)
    m.lathe("steel_dark", [(0, -1.9), (1.25, -1.9), (1.25, -1.6), (0.8, -1.45), (0.8, -1.0), (1.15, -0.9), (1.15, -0.65), (0, -0.65)] * np.array([r, r]), at, seg=16)
    m.lathe(mat, [(0.95, -0.66), (1.0, -0.2), (1.0, 0.3), (0.86, 0.68), (0.6, 0.9)] * np.array([r, r]), at, seg=16, crease=80)
    m.lathe("steel_dark", [(0.5, 0.86), (0.74, 0.86), (0.66, 1.0), (0.3, 1.12), (0, 1.14)] * np.array([r, r]), at, seg=16)


def name_board(m, text, size, at, rot=I3, track=0.2):
    """Yellow name on a dark board that stands clear of a wall's ribs. `at` is the middle of the board, on the wall's own line."""
    at = np.asarray(at, float)
    a = Mesh().text("yellow", text, size, depth=0.02, color=YEL, track=track)
    pos = np.vstack([q[0] for q in a.parts["yellow"]])
    lo, hi = pos.min(0), pos.max(0)
    m.box("black", (hi[0] - lo[0] + size * 0.7, hi[1] - lo[1] + size * 0.6, 0.15), at + rot @ np.array([0, 0, 0.215]), rot, bevel=0.01)
    m.text("yellow", text, size, at + rot @ np.array([-(lo[0] + hi[0]) / 2, -(lo[1] + hi[1]) / 2, 0.29]), rot, depth=0.02, color=YEL, track=track)


def bake(items):
    """Joins (piece, at, yaw) into one model. For big scenery, which is cheaper to draw whole."""
    m = Mesh()
    for name, at, yaw in items:
        m.merge(KIT.pieces[name], at, ry(yaw))
    return m


def lattice(m, w, y0, y1, mat="steel", color=1.0, n=8, chord=0.14, web=0.07, w1=None, way=False):
    """Square lattice mast tapering from w to w1. `way` leaves the lowest bay of the +Z side open to walk through, with a brace in each top corner."""
    w1 = w if w1 is None else w1
    p = lambda i, k: np.array([[-1, -1], [1, -1], [1, 1], [-1, 1]][k % 4]) * (w + (w1 - w) * i / n) / 2
    v = lambda i, k: np.array([p(i, k)[0], y0 + (y1 - y0) * i / n, p(i, k)[1]])
    for k in range(4):
        m.beam(mat, v(0, k), v(n, k), chord, color=color)
        for i in range(n):
            if way and i == 0 and k == 2:
                for a, b in ((v(0, 2), v(1, 2)), (v(0, 3), v(1, 3))):
                    m.beam(mat, a + (b - a) * 0.7, v(1, 2) + (v(1, 3) - v(1, 2)) * (0.14 if a[0] > 0 else 0.86), web, color=color)
            else:
                m.beam(mat, v(i, k), v(i + 1, k + 1), web, color=color)
            m.beam(mat, v(i + 1, k), v(i + 1, k + 1), web, color=color)


# ---------------------------------------------------------------- rooms
STAIN = np.array((0.62, 0.42, 0.30))  # what rust leaves on the sheet it runs over


def run(m, mat, x, top, z, side, w, h, color, deep, sheet):
    """A rust run on a sheet: narrower and fainter all the way down, and at its sides the sheet's own colour, so it has no edges. `sheet` is the foot and top of that sheet."""
    def tint(u, v):
        k = deep * v ** 1.3 * (1 - abs(2 * u - 1))
        return color * (1 - k * (1 - STAIN))
    m.sheet(mat, lambda u, v: (x + side * (u - 0.5) * w * (0.35 + 0.65 * v), top - h * (1 - v), z), 2, 4, tint, both=False)
    m.runs = getattr(m, "runs", []) + [(mat, len(m.parts[mat]) - 1, *sheet)]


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
    bay = (x1 - x0) / max(n, 1)
    for i in range(max(n, 1)):  # rust running down from the top edge, between the ribs
        for _ in range(g.integers(0, 3)):
            x = x0 + bay * (i + 0.5) + (bay / 2 - 0.1) * (2 * g.random() - 1)
            run(m, mat, x, y1 - 0.02, z + side * 0.0225, side, 0.03 + 0.06 * g.random(), (y1 - y0) * (0.15 + 0.5 * g.random() ** 2), color, 0.4 + 0.6 * g.random(), (y0, y1))
    bolts(m, [(x, y, z + side * 0.02) for x in np.linspace(x0 + 0.06, x1 - 0.06, max(2, n + 1)) for y in (y0 + 0.05, y1 - 0.05)], 2)


def frame(m, xs=(-1.33, 1.33), h=4.0, gap=0.0):
    """Yellow channel uprights and rails, both sides. The kick rail at the foot leaves `gap` m free in the middle for a way through."""
    for s in (-1, 1):
        z = s * (T / 2 + 0.035)
        for x in xs:
            for y0, y1 in ((0, 0.5), (0.5, 1.6), (1.6, h)):
                m.box("yellow", (0.12, y1 - y0, 0.09), (x, (y0 + y1) / 2, z), bevel=0.012 if h < 1 else 0, color=YEL)
            bolts(m, [(x, y, z + s * 0.045) for y in (0.25, 1.4, 2.6, h - 0.25)])
        m.box("yellow", (4, 0.14, 0.07), (0, h - 0.07, z), bevel=0.012, color=YEL)
        for a, b in ((-2, -gap / 2 - 0.02), (gap / 2 + 0.02, 2)) if gap else ((-2, 2),):
            m.box("steel_dark", (b - a, 0.2, 0.06), ((a + b) / 2, 0.1, z), bevel=0.01)


def wall(m, mat=SHELL, color=0.62, back="wall_panel_dark", hole=None):
    """One 4 m wall, both sides. `hole` is (width, bottom, top)."""
    bits = [(-2, 2, 0, 4)]
    if hole:
        a, lo, hi = hole
        bits = [(-2, -a / 2, 0, 4), (a / 2, 2, 0, 4), (-a / 2, a / 2, hi, 4)] + ([(-a / 2, a / 2, 0, lo)] if lo else [])
    for x0, x1, y0, y1 in bits:
        m.slab("steel_dark", x0, x1, y0, y1, -T / 2 + 0.05, T / 2 - 0.05, bevel=0)  # as far as the backs of the sheets
        plate(m, x0, x1, y0, y1, 1, mat, color)
        plate(m, x0, x1, y0, y1, -1, back, 0.8)
        m.collide((x1 - x0, y1 - y0, T), ((x0 + x1) / 2, (y0 + y1) / 2, 0))
    frame(m, (-1.33, 1.33) if not hole else (-hole[0] / 2 - 0.1, hole[0] / 2 + 0.1), gap=hole[0] if hole and not hole[1] else 0)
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


def sill(m, w):
    """Worn plate across the way through, where the floors of the two sides stop short of each other."""
    m.box("steel_dark", (w, 0.06, T + 0.04), (0, -0.025, 0), bevel=0)  # 12 mm above the grating: more would trip people


@piece()
def hw_wall_door(m):
    """Pressure bulkhead with a rounded opening 1.4 x 2.3 m."""
    wall(m, "concrete", 0.8, "concrete", hole=(1.4, 0, 2.3))
    sill(m, 1.4)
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
    sill(m, 3.0)


@piece()
def hw_post(m):
    """Covers the corner where walls meet."""
    m.box("yellow", (0.44, 4, 0.44), (0, 2, 0), bevel=0.03, color=YEL)
    for y in (0.3, 2.0, 3.7):
        m.box("steel_dark", (0.47, 0.12, 0.47), (0, y, 0), bevel=0.01)
    m.collide((0.44, 4, 0.44), (0, 2, 0))


def step(m, w, d, h, at, solid=True):
    """Steel step up to a door: tread plate on a closed box, with a yellow edge all round."""
    x, y, z = at
    m.box("steel_dark", (w - 0.04, h - 0.04, d - 0.04), (x, y + h / 2 - 0.02, z), bevel=0, color=0.8)
    m.box("yellow", (w, 0.05, d), (x, y + h - 0.035, z), bevel=0.01, color=OLD)
    m.box("steel_dark", (w - 0.1, 0.02, d - 0.1), (x, y + h - 0.005, z), bevel=0)
    if solid:
        m.collide((w, h, d), (x, y + h / 2, z))
    return m


@piece()
def hw_door_leaf(m):
    """Sliding hatch for hw_wall_door: Place.moving(kind='door', travel 1.45 m sideways)."""
    m.holed("yellow", -0.73, 0.73, 0, 2.34, -0.035, 0.035, (-0.17, 0.17, 1.43, 1.81), color=OLD)
    m.box("glass", (0.36, 0.4, 0.016), (0, 1.62, 0), bevel=0)
    for s in (-1, 1):
        for x in (-0.19, 0.19):  # the window's frame, with a stud in each corner
            m.box("steel_dark", (0.05, 0.47, 0.03), (x, 1.62, s * 0.042), bevel=0.006)
        for y in (1.41, 1.83):
            m.box("steel_dark", (0.33, 0.05, 0.03), (0, y, s * 0.042), bevel=0.006)
        for y in (0.42, 1.2, 1.98):
            m.box("yellow", (1.3, 0.1, 0.03), (0, y, s * 0.045), bevel=0.01, color=YEL)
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
        c = ("steel", "rust", "steel_dark", "steel", "steel_dark", "rust")[i]  # dull: bright ones turn a whole floor into stripes
        r = 0.05 + 0.04 * g.random()
        m.rod(c, (-2, -0.3, -1.7 + 0.62 * i), (2, -0.3, -1.7 + 0.62 * i), r, seg=8, color=0.45)


@piece(far=30)
def hw_floor_grate(m):
    under(m, 1)
    m.box("grating", (3.99, 0.03, 3.94), (0, -0.022, 0), bevel=0)  # a little below its frame
    for z in (-1.98, 1.98):
        m.box("steel_dark", (4, 0.05, 0.04), (0, -0.025, z), bevel=0)
    m.collide((4, 0.46, 4), (0, -0.23, 0))


@piece(far=30)
def hw_floor_walk(m):
    """Corridor floor along X: grating down the middle, plate and a yellow line each side."""
    under(m, 2)
    m.box("grating", (4, 0.03, 1.9), (0, -0.022, 0), bevel=0)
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
    if lamp:
        caged_lamp(m, (0, -0.12, 0))
    m.collide((4, 0.3, 4), (0, 0.15, 0))


@piece(far=30)
def hw_ceiling(m):
    ceiling(m)


@piece(far=30)
def hw_ceiling_braces(m):
    """Three knee braces from a wall on the -Z side up to the ceiling's beams. y=0 is the top of the wall. Only where there is a wall."""
    for x in (-1.33, 0, 1.33):
        m.beam("yellow", (x, -0.6, 0.12), (x, -0.08, 0.65), 0.08, color=YEL)
        m.box("yellow", (0.16, 0.26, 0.03), (x, -0.58, 0.175), bevel=0.006, color=YEL)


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
    m.box("black", (4, 1.18, 0.1), (0, -0.61, 0), bevel=0)  # its top stays below any floor that ends on it
    for x in (-1.9, -0.65, 0.65, 1.9):
        m.box("steel_dark", (0.18, 1.186, 0.24), (x, -0.607, 0), bevel=0.01)
        m.box("concrete", (0.5, 0.3, 0.5), (x, -1.1, 0), bevel=0.03)
    m.rod("rust", (-2, -0.37, 0.2), (2, -0.37, 0.2), 0.09, seg=10)
    m.rod("steel", (-2, -0.17, 0.17), (2, -0.17, 0.17), 0.05, seg=8)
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
    m.box("grating", (4, 0.03, 4), (0, -0.022, 0), bevel=0)  # a little below its frame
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
    stairs(m, rise, run, width=1.5, nose=0.009)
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
            m.lathe(c, [(0, -3.35), (0.6, -3.3), (1.05, -3.14), (1.35, -2.8), (1.35, 2.6), (1.05, 2.94), (0.6, 3.1), (0, 3.15)], (0, 2.1, z), rz(-90), seg=32, color=0.8, crease=50)
            for x in (-2.4, 0, 2.4):
                m.rod("steel_dark", (x - 0.06, 2.1, z), (x + 0.06, 2.1, z), 1.42, seg=32)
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
        beacon(m, ry(a) @ np.array([r * 1.1, h - 2.6, 0]), 0.22)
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
    m.box("grating", (12, 0.03, 4), (0, -0.022, 0), bevel=0)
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
    beacon(m, (0, 14.0, 0), 0.14)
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
    a = np.linspace(0, math.pi / 2, 8)  # dished heads, as on any pressure tank
    head = np.column_stack([r * np.sin(a), 0.6 * np.cos(a)])
    head[0, 0] = 0
    m.lathe(mat, [*(head * [1, -1] + [0, 1.5]), *(head[::-1] + [0, h - 0.6])], seg=20, color=0.85, crease=60)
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
    """Yellow site cabin with lit windows, 6 x 2.6 x 2.4 m: pressed walls between steel corners, a door at the +X end of its +Z side."""
    m.box("yellow", (5.9, 2.36, 2.3), (0, 1.5, 0), bevel=0.02, color=YEL, solid=True)
    m.box("steel_dark", (6.1, 0.12, 2.5), (0, 2.75, 0), bevel=0.02)
    m.box("steel_dark", (6.0, 0.12, 2.4), (0, 0.34, 0), bevel=0.01)
    for x in (-2.6, 2.6):
        m.box("steel_dark", (0.4, 0.3, 2.3), (x, 0.15, 0), bevel=0)
    for sx in (-1, 1):
        for s in (-1, 1):
            m.box("yellow", (0.14, 2.36, 0.14), (sx * 2.95, 1.5, s * 1.15), bevel=0.012, color=OLD)
            m.box("steel_dark", (0.17, 0.16, 0.17), (sx * 2.95, 0.4, s * 1.15), bevel=0.01).box("steel_dark", (0.17, 0.16, 0.17), (sx * 2.95, 2.62, s * 1.15), bevel=0.01)
        for z in np.arange(-0.96, 0.97, 0.24):       # the ends are pressed from top to bottom
            m.box("yellow", (0.03, 2.1, 0.12), (sx * 2.96, 1.5, z), bevel=0.01, color=YEL)
    for s in (-1, 1):
        q = ry(0 if s > 0 else 180)
        for i in range(4):
            x = -2.1 + 1.4 * i
            at = lambda dx, y, z: q @ np.array([x + dx, y, z])
            if s > 0 and i == 3:
                m.box("steel_dark", (0.96, 2.06, 0.05), at(0, 1.45, 1.15), q, bevel=0.008).box("yellow", (0.84, 1.96, 0.05), at(0, 1.44, 1.172), q, bevel=0.008, color=OLD)
                m.box("steel_dark", (0.42, 0.5, 0.02), at(0, 1.95, 1.195), q, bevel=0.006).box("window_warm", (0.34, 0.42, 0.012), at(0, 1.95, 1.2), q, bevel=0)
                m.rod("steel_dark", at(0.32, 1.2, 1.25), at(0.32, 1.5, 1.25), 0.014, 8, True)
                for y in (1.22, 1.48):
                    m.rod("steel_dark", at(0.32, y, 1.19), at(0.32, y, 1.25), 0.01, 6)
                m.box("steel_dark", (0.9, 0.04, 0.4), at(0, 0.24, 1.37), q, bevel=0.006)
                for k in (-0.4, 0.4):
                    m.box("steel_dark", (0.05, 0.22, 0.34), at(k, 0.11, 1.36), q, bevel=0)
                continue
            # the pane sits back in its frame, with a bar across it, a sill and a blind pulled partly down
            for dx, dy, w, h in ((0, 0.4, 1.04, 0.07), (0, -0.4, 1.04, 0.07), (-0.485, 0, 0.07, 0.8), (0.485, 0, 0.07, 0.8), (0.1, 0, 0.035, 0.76)):
                m.box("steel_dark", (w, h, 0.09), at(dx, 1.8 + dy, 1.175), q, bevel=0.006)
            m.box("window_warm", (0.92, 0.74, 0.01), at(0, 1.8, 1.156), q, bevel=0)
            drop = (0.18, 0.44, 0.1)[(i + (s > 0)) % 3]
            for k in range(int(drop / 0.04)):
                m.box("steel_dark", (0.5, 0.03, 0.008), at(-0.19, 2.15 - 0.04 * k, 1.168), q @ rx(25), bevel=0)
            m.box("steel_dark", (1.1, 0.03, 0.13), at(0, 1.37, 1.2), q, bevel=0.005)
        for x in np.arange(-2.76, 2.8, 0.24):        # pressed below the windows
            if not (s > 0 and 1.5 < x < 2.7):
                m.box("yellow", (0.12, 0.84, 0.03), q @ np.array([x, 0.86, 1.155]), q, bevel=0.01, color=YEL)
    # what warms it, on the end, and the cable that feeds it
    m.box("steel_dark", (0.34, 0.5, 0.8), (-3.13, 1.9, 0.2), bevel=0.02, color=1.0)
    for k in range(7):
        m.box("steel_dark", (0.012, 0.02, 0.66), (-3.305, 1.74 + 0.055 * k, 0.2), bevel=0)
    m.tube("steel_dark", [(-3.0, 2.3, 0.75), (-3.06, 2.3, 0.75), (-3.06, 0.05, 0.75), (-3.5, 0.03, 0.8)], 0.018)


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


for _i, _s in enumerate(((1.25, 0.8, 1.0), (1.1, 0.95, 0.9), (1.35, 0.6, 1.05))):
    boulder(KIT.add(f"hx_rock_{'abc'[_i]}", Mesh()), 70 + _i, _s)  # white: see rocks()


# ---------------------------------------------------------------- props
@piece(far=90)
def hp_bunk(m):
    """Two-high bunk 2.1 x 0.95 m, long side to +Z, ladder at its right end. Sleep in the lower one."""
    for x in (-1.05, 1.05):
        for z in (-0.44, 0.44):
            m.box("yellow", (0.07, 1.95, 0.07), (x, 0.975, z), bevel=0.01, color=YEL)
            m.box("black", (0.08, 0.05, 0.08), (x, 0.025, z), bevel=0.008)
        for y in (0.72, 1.86):
            m.rod("yellow", (x, y, -0.44), (x, y, 0.44), 0.018, color=YEL)
    for k, (y, c) in enumerate(((0.42, "#5F7F9A"), (1.45, "#8A4B32"))):
        for z in (-0.44, 0.44):
            m.box("steel_dark", (2.04, 0.09, 0.03), (0, y - 0.08, z), bevel=0.004)
        m.box("steel_dark", (2.04, 0.02, 0.86), (0, y - 0.09, 0), bevel=0)
        m.box("linen", (2.0, 0.15, 0.84), (0, y + 0.0, 0), bevel=0.05, color=0.85)
        top, g = y + 0.094, np.random.default_rng(k)
        a = g.random() * 6
        def quilt(u, v, top=top, a=a, lift=0.0, x0=-0.42, x1=0.99):   # tucked at the foot, hanging over the side that you get in from
            q = 1.16 * v
            x = x0 + (x1 - x0) * u
            z = -0.44 + min(q, 0.89) + 0.02 * max(0, q - 0.89)
            on = min(1, max(0, (0.89 - q) / 0.12), q / 0.1)
            fold = 0.007 * math.sin(7.3 * x + 3.1 * q + a) + 0.005 * math.sin(13 * x - 8 * q + 2 * a) + 0.003 * math.sin(29 * q + 5 * x)
            body = 0.03 * on * (1 - ((x - 0.25) / 1.0) ** 2)      # it is filled, and nobody has smoothed it
            hang = max(0, q - 0.89)
            return (x, top + lift + 0.006 + body + (fold + 0.004) * on - hang * (1 + 0.06 * math.sin(11 * x + a)) - 0.05 * max(0, 0.06 - q) / 0.06,
                    z + (min(0.022, 0.5 * hang) + 0.012 * math.sin(17 * x + a) * hang / 0.27 if hang else 0))      # clear of the bed's rail
        m.sheet("cloth", lambda u, v: quilt(u, 1 - v), 28, 16, c)
        # the sheet turned down over its edge: round at the fold, and it hangs with the blanket
        def turned(u, v):
            r = 0.013 * math.sin(math.pi * min(1, u / 0.16)) if u < 0.16 else 0.0
            x = -0.44 + 0.2 * u
            return tuple(np.array(quilt((x + 0.42) / 1.41, v)) + [0, 0.005 + r + 0.003 * math.sin(40 * u) * u, 0.006 * (v > 0.76)])
        m.sheet("linen", lambda u, v: turned(u, 1 - v), 8, 16)
        pil = Mesh()
        for sg in (1, -1):
            pil.sheet("linen", lambda u, v, sg=sg: (0.4 * (u - 0.5) * (1 if sg > 0 else -1), (0.085 if sg > 0 else -0.012) * (math.sin(math.pi * u) * math.sin(math.pi * v)) ** (0.42 if sg > 0 else 0.3), 0.62 * (0.5 - v)), 12, 12, both=False)
        m.merge(pil, (-0.74, top - 0.008, 0.02), rz(2) @ ry(4 - 9 * k))
    m.rod("yellow", (-0.6, 1.75, 0.44), (0.5, 1.75, 0.44), 0.018, color=YEL)
    m.rod("yellow", (-0.6, 1.75, 0.44), (-0.6, 1.42, 0.44), 0.016, color=YEL)
    for x in (0.62, 0.98):
        m.rod("yellow", (x, 0.02, 0.51), (x, 1.92, 0.51), 0.017, color=YEL, caps=True)
    for i in range(6):
        m.rod("steel", (0.62, 0.3 + 0.28 * i, 0.51), (0.98, 0.3 + 0.28 * i, 0.51), 0.013)
    # a reading lamp, a book left open and boots under the bed
    m.box("steel_dark", (0.05, 0.05, 0.1), (-1.0, 1.05, -0.36), bevel=0.006)
    m.lathe(VG.G, [(0.05, 0), (0.026, 0.06), (0.018, 0.08), (0, 0.082)], (-0.95, 1.0, -0.28), rz(25), 14, "#C98A2E")
    m.sphere("lamp_warm", 0.022, (-0.95, 1.0, -0.28), 8, 5)
    VG.place(m, "boots", (0.1, 0, 0.3), 12)
    for sx in (-1, 1):
        m.box(VG.G, (0.1, 0.008, 0.15), (0.35 + 0.05 * sx, 0.53, 0.12), rz(6 * sx), bevel=0, color="#EFE6D0")
        VG.label(m, "page_l" if sx < 0 else "page_r", 0.146, (0.35 + 0.05 * sx, 0.5352, 0.12), rz(6 * sx) @ rx(-90))
    m.collide((2.15, 1.9, 0.95), (0, 0.95, 0))


@piece(far=90)
def hp_table(m):
    """Mess table with fixed benches, 2.4 m, in the middle of a meal."""
    m.box("steel", (2.4, 0.05, 0.85), (0, 0.76, 0), bevel=0.012)
    m.box("steel_dark", (2.3, 0.05, 0.06), (0, 0.715, -0.3), bevel=0).box("steel_dark", (2.3, 0.05, 0.06), (0, 0.715, 0.3), bevel=0)
    for x in (-0.85, 0.85):
        m.box("yellow", (0.09, 0.74, 0.09), (x, 0.37, 0), color=YEL)
        m.box("yellow", (0.09, 0.07, 1.7), (x, 0.2, 0), color=YEL)
        m.box("steel_dark", (0.16, 0.012, 0.3), (x, 0.006, 0), bevel=0).box("yellow", (0.09, 0.19, 0.09), (x, 0.09, 0), color=YEL, bevel=0)
        for z in (-0.78, 0.78):
            m.box("yellow", (0.07, 0.24, 0.07), (x, 0.31, z), color=YEL)
    for s in (-1, 1):
        for k in (-1, 1):
            VG.plank(m, "timber", (2.4, 0.045, 0.165), (0, 0.455, s * 0.78 + 0.0875 * k), seed=k + s + 2)
    Y = 0.785
    VG.noodle_bowl(m, (-0.72, Y, 0.22), 1)
    VG.noodle_bowl(m, (0.42, Y, -0.24), 2)
    for x, z, c, r in ((-0.45, 0.24, "#A8392B", 30), (0.14, -0.2, "#EDE4D2", 200), (0.82, 0.2, "#3F6B58", 80)):
        VG.place(m, "cup", (x, Y, z), r, c, 1.15)
    VG.place(m, "kettle", (-0.02, Y, 0.05), 35, "#3E5F78")
    VG.place(m, "bottle", (0.2, Y, 0.08), 0, "#A8392B", 0.8)
    m.lathe("steel", [(0.07, Y), (0.13, Y + 0.012), (0.135, Y + 0.018), (0.126, Y + 0.016), (0, Y + 0.008)], (0.85, 0, -0.16), seg=18)
    VG.place(m, "bun", (0.83, Y + 0.012, -0.17), 40)
    VG.place(m, "bun", (0.93, Y + 0.012, -0.11), 100, VG.ITEMS["bun"][1][1], 0.85)
    m.collide((2.4, 0.8, 0.9), (0, 0.4, 0)).collide((2.4, 0.48, 1.9), (0, 0.24, 0))


@piece(far=90)
def hp_counter(m):
    """Shop counter with a cage and shelves behind, 3.6 m. Stand at +Z to buy."""
    m.box("steel_dark", (3.6, 0.92, 0.6), (0, 0.54, -0.02), bevel=0.02)
    m.box("black", (3.5, 0.1, 0.5), (0, 0.05, -0.03), bevel=0)
    for i in range(6):
        m.box("wall_panel_dark", (0.57, 0.78, 0.03), (-1.5 + 0.6 * i, 0.55, 0.29), bevel=0.012)
        bolts(m, [(-1.5 + 0.6 * i + sx * 0.25, 0.55 + sy * 0.35, 0.305) for sx in (-1, 1) for sy in (-1, 1)], 2, 0.012)
    for i in range(4):
        VG.plank(m, "timber_dark", (3.7, 0.06, 0.195), (0, 1.03, -0.3 + 0.2 * i), seed=i + 1)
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
    # shelves of spares behind, each run a thing you could ask for by name
    g = np.random.default_rng(12)
    shelf = [["toolbox", "battery"], ["paint_tin", "drill", "reel"], ["carton", "tin", "lantern"], ["boots", "gloves", "carton"]]
    for x in (-0.91, 0.91):
        VG.shelves(m, 1.74, (x, 0, -1.72), g, shelf, 4, 2.35)
    Y = 1.06
    VG.place(m, "dial_scale", (1.2, Y, -0.18), -10)
    # till: keys, a paper roll and a tray for money
    m.box(VG.G, (0.36, 0.1, 0.32), (-1.25, Y + 0.05, -0.12), bevel=0.012, color="#3F4A48")
    m.box(VG.G, (0.34, 0.12, 0.08), (-1.25, Y + 0.17, -0.23), rx(-14), bevel=0.01, color="#3F4A48")
    m.box("screen_lit", (0.2, 0.05, 0.004), (-1.29, Y + 0.185, -0.188), rx(-14), bevel=0, color=(0.4, 0.8, 0.5))
    for i in range(4):
        for j in range(3):
            m.box(VG.G, (0.032, 0.016, 0.028), (-1.36 + 0.045 * i, Y + 0.107, -0.14 + 0.042 * j), bevel=0.003, color="#EFE6D0" if i < 3 else "#A8392B")
    m.cyl(VG.G, 0.03, 0.06, (-1.15, Y + 0.13, -0.08), rz(90), 12, color="#EFE6D0")
    VG.card(m, 0.056, 0.07, (-1.18, Y + 0.17, -0.055), rx(-20))
    m.box("steel", (0.24, 0.02, 0.16), (-0.8, Y + 0.01, 0.06), bevel=0.006)
    m.lathe("gold_foil", [(0, 0), (0.05, 0), (0.05, 0.008), (0.042, 0.03), (0.02, 0.045), (0.006, 0.05), (0.006, 0.062), (0, 0.063)], (0.55, Y, 0.1), seg=16)
    VG.label(m, "form_stores", 0.28, (0.1, Y + 0.003, 0.0), ry(-12) @ rx(-90))
    m.rod(VG.G, (0.23, Y + 0.006, -0.08), (0.27, Y + 0.006, 0.06), 0.005, 6, True, "#2A4A5A")
    m.collide((3.7, 2.95, 0.8), (0, 1.475, 0)).collide((3.7, 2.6, 0.5), (0, 1.3, -1.75))


YARD_SLIPS = ("h_welder", "h_oreboat", "h_boots", "h_meet", "h_rock", "h_cook", "h_sell", "h_safety", "h_lorry", "h_breaker")  # may hang in any yard
OWN_SLIPS = {  # and these only in their own place
    "ice_rig": ("h_ice_melt", "h_ice_cold", "h_ice_fish"), "depot": ("h_dep_fork", "h_dep_count", "h_dep_door"),
    "garage": ("h_gar_tyre", "h_gar_tea", "h_gar_rover"), "pithead": ("h_pit_cage", "h_pit_lamp", "h_pit_bird"),
    "breakers": ("h_brk_cut", "h_brk_found", "h_brk_plate"), "refinery": ("h_ref_hot", "h_ref_pour", "h_ref_pier")}


def job_board(m, k, own):
    """Steel board with nine paper slips and one lit screen. Hang it with its back on a wall at z=0."""
    m.box("yellow", (2.2, 1.3, 0.05), (0, 1.75, 0.03), bevel=0.015, color=YEL)
    m.box("steel_dark", (2.08, 1.18, 0.02), (0, 1.75, 0.055), bevel=0)
    m.text("paint_white", "WORK", 0.13, (-0.96, 2.14, 0.066), depth=0.003, align="l", track=0.2)
    m.box("black", (0.8, 0.86, 0.05), (0.58, 1.68, 0.075), bevel=0.012)
    page(m, "harrow", (0.7, 0.74), (0.58, 1.7, 0.102))
    g = np.random.default_rng(3 + k)
    yard = [YARD_SLIPS[(3 * k + i) % 10] for i in range(6)]
    slips = [own[0], yard[0], yard[1], yard[2], own[1], yard[3], yard[4], yard[5], own[2]]
    for i, sheet in enumerate(slips):
        m.printed("harrow", sheet, (-0.83 + 0.315 * (i % 3), 1.965 - 0.27 * (i // 3), 0.065), rz(5 * (g.random() - 0.5)),
                  hold=("one", "two", "tape")[(i + k) % 3], curl=0.012, lean=1 - 2 * (i % 2), pins=i + k)
    m.collide((2.2, 1.3, 0.1), (0, 1.75, 0.05))


for _k, (_place, _own) in enumerate(OWN_SLIPS.items()):
    piece(f"hp_job_board_{_place}", far=90)(lambda m, k=_k, own=_own: job_board(m, k, own))


@piece(far=120)
def hp_desk(m):
    """Furnace control desk: gauges, levers and a sloped top. Stand at +Z."""
    m.box("steel_dark", (2.4, 0.77, 0.6), (0, 0.465, -0.1), bevel=0.03)
    m.box("black", (2.3, 0.1, 0.5), (0, 0.05, -0.12), bevel=0)
    for i in range(4):
        m.box("wall_panel_dark", (0.56, 0.62, 0.02), (-0.885 + 0.59 * i, 0.46, 0.203), bevel=0.008)
        bolts(m, [(-0.885 + 0.59 * i + sx * 0.25, 0.46 + sy * 0.28, 0.213) for sx in (-1, 1) for sy in (-1, 1)], 2, 0.01)
    m.box("wall_panel_dark", (2.4, 0.06, 0.7), (0, 0.95, -0.05), rx(18), bevel=0.02)
    for x in (-0.6, 0.6):  # the back is seen too: two access panels, one with a vent, and a cable
        m.box("wall_panel_dark", (1.1, 0.62, 0.02), (x, 0.46, -0.405), bevel=0.008)
        bolts(m, [(x + sx * 0.5, 0.46 + sy * 0.27, -0.415) for sx in (-1, 1) for sy in (-1, 1)], 2, 0.012)
    for i in range(6):
        m.box("black", (0.7, 0.018, 0.006), (0.6, 0.34 + 0.05 * i, -0.417), bevel=0)
    m.tube("rubber", [(-1.0, 1.15, -0.45), (-1.0, 1.0, -0.5), (-1.0, 0.1, -0.5), (-1.0, 0.03, -0.6)], 0.025, seg=7)
    m.box("wall_panel_dark", (2.4, 0.75, 0.14), (0, 1.4, -0.38), rx(-8), bevel=0.02)
    U = rx(-8)
    P = lambda x, y, z=0.0: np.array([0, 1.4, -0.38]) + U @ np.array([x, y, 0.07 + z])   # on the upright panel
    D = rx(18 - 90)
    Q = lambda x, z, y=0.0: np.array([0, 0.95, -0.05]) + rx(18) @ np.array([x, 0.03 + y, z])   # on the sloped top
    for i, n in enumerate(("IRON 1", "IRON 2", "IRON 3", "DRAUGHT", "OIL")):
        d = Mesh()
        d.cyl("steel_dark", 0.118, 0.03, (0, 0, 0), rx(90), seg=20)
        VG.dial(d, 0.105, (0, 0, 0.03), needle=70 - 31 * i)
        m.merge(d, P(-1.02 + 0.27 * i, 0.12), U)
        VG.card(m, 0.17, 0.045, P(-1.02 + 0.27 * i, -0.06, 0.002), U)
        m.text(VG.G, n, 0.028, P(-1.02 + 0.27 * i, -0.07, 0.003), U, 0, color=VG.INK)
        for k in range(2):   # tell-tale lamps under every dial
            m.cyl("steel_dark", 0.016, 0.012, P(-1.06 + 0.08 * k + 0.27 * i, -0.17, 0.004), U @ rx(90), 10)
            m.cyl("lamp_green" if (i + k) % 3 else "lamp_amber", 0.011, 0.008, P(-1.06 + 0.08 * k + 0.27 * i, -0.17, 0.014), U @ rx(90), 10)
    VG.screen(m, P(0.76, 0.03, 0.016), U, 0.72, 0.56, "FURNACES", ["1  1540 C", "2  1495 C", "3  TAPPING", "FEED  12 T/H"], "#F2B25A")
    for i in range(5):   # levers in slotted quadrants
        x, a = -0.95 + 0.2 * i, 14 - 13 * (i % 3)
        m.box("steel_dark", (0.07, 0.012, 0.24), Q(x, 0.06, 0.004), rx(18), bevel=0.003)
        m.box("black", (0.018, 0.004, 0.2), Q(x, 0.06, 0.012), rx(18), bevel=0)
        tip = Q(x, 0.06, 0) + rx(18 + a) @ np.array([0, 0.17, 0])
        m.rod("steel_bright", Q(x, 0.06, 0), tip, 0.009)
        m.sphere("red" if i % 2 else "black", 0.026, tip, seg=10, rings=6)
        VG.card(m, 0.07, 0.025, Q(x, 0.22, 0.002), D)
        m.text(VG.G, ("AIR", "FEED", "HEAT", "SLAG", "TAP")[i], 0.018, Q(x, 0.2265, 0.003), D, 0, color=VG.INK)
    for i in range(8):   # push buttons
        x, z = 0.3 + 0.1 * (i % 4), 0.02 + 0.12 * (i // 4)
        m.cyl("steel_dark", 0.03, 0.01, Q(x, z), rx(18), 12)
        m.cyl(VG.G, 0.022, 0.018, Q(x, z), rx(18), 12, color=("#3F8F5A", "#EFE6D0", "#C98A2E", "#A8392B")[i % 4])
    m.box(VG.G, (0.17, 0.05, 0.17), Q(0.95, 0.08, 0.02), rx(18), bevel=0.01, color="#D9B23A")
    m.lathe(VG.G, [(0.025, 0), (0.025, 0.03), (0.06, 0.036), (0.06, 0.055), (0.04, 0.068), (0, 0.07)], Q(0.95, 0.08, 0.045), rx(18), 16, "#B0281C")
    valve(m, (0.0, 0.5, 0.36), 0.17)
    m.collide((2.4, 1.75, 0.85), (0, 0.875, -0.1))


@piece(far=90)
def hp_stove(m):
    """Pot stove with a flue to the ceiling: the warmest spot in the mess. A kettle keeps hot on its top."""
    m.box("steel", (1.0, 0.02, 1.0), (0, 0.01, 0.05), bevel=0.004, color=0.6)   # hearth plate
    m.lathe("rust", [(0, 0.2), (0.34, 0.2), (0.4, 0.26), (0.4, 0.98)], seg=26, crease=20)
    m.lathe("steel_dark", [(0.4, 0.96), (0.46, 0.97), (0.46, 1.01), (0.4, 1.03), (0, 1.035)], seg=26, crease=20)
    for y in (0.3, 0.88):
        m.lathe("steel_dark", [(0.398, y - 0.02), (0.412, y - 0.02), (0.412, y + 0.02), (0.398, y + 0.02)], seg=26)
    m.lathe("steel_dark", [(0.17, 1.03), (0.17, 1.06), (0.13, 1.09), (0.12, 1.1), (0.12, 3.93)], (0, 0, -0.18), seg=16)
    for y in (1.9, 2.8):
        m.lathe("steel_dark", [(0.12, y), (0.135, y + 0.004), (0.135, y + 0.036), (0.12, y + 0.04)], (0, 0, -0.18), seg=16)
    m.rod("steel", (-0.19, 1.55, -0.18), (0.19, 1.55, -0.18), 0.008).sphere("steel", 0.022, (0.19, 1.55, -0.18), 8, 5)   # damper
    # firebox door, ajar behind its bars, and the ash drawer
    m.box("steel_dark", (0.36, 0.34, 0.1), (0, 0.66, 0.37), bevel=0.015)
    m.box(HOT, (0.25, 0.22, 0.02), (0, 0.67, 0.415), bevel=0)
    for i in range(6):
        m.box("black", (0.018, 0.24, 0.02), (-0.105 + 0.042 * i, 0.67, 0.428), bevel=0.003)
    for y in (0.54, 0.8):
        m.box("black", (0.29, 0.024, 0.024), (0, y, 0.43), bevel=0.004)
        m.cyl("steel", 0.014, 0.06, (-0.185, y - 0.03, 0.42), seg=8)
    m.tube("steel_bright", [(0.16, 0.64, 0.42), (0.175, 0.64, 0.47), (0.175, 0.72, 0.47)], 0.009, 7)
    m.box("steel_dark", (0.32, 0.1, 0.12), (0, 0.4, 0.36), bevel=0.01)
    m.tube("steel_bright", [(-0.05, 0.4, 0.42), (-0.05, 0.4, 0.445), (0.05, 0.4, 0.445), (0.05, 0.4, 0.42)], 0.007, 6)
    for a in range(3):
        q = ry(120 * a + 30)
        m.tube("black", [q @ np.array(v, float) for v in ((0.3, 0.24, 0), (0.37, 0.14, 0), (0.36, 0.02, 0), (0.41, 0.02, 0))], 0.024, 8)
    VG.place(m, "kettle", (0.14, 1.035, 0.16), 150, "#3F6B58", 1.2)
    m.collide((0.85, 1.9, 0.85), (0, 0.95, 0))


@piece(far=70)
def hp_extinguisher(m):
    m.lathe("red", [(0, 0), (0.085, 0), (0.09, 0.03), (0.09, 0.44), (0.05, 0.52), (0.025, 0.55), (0, 0.55)], seg=20)
    m.lathe("steel_dark", [(0.0905, 0.06), (0.094, 0.06), (0.094, 0.085), (0.0905, 0.085)], seg=20)
    VG.label_round(m, "fire", 0.0912, 0.16, 0.22, 10)
    m.cyl("gold_foil", 0.022, 0.05, (0, 0.545, 0), seg=10)
    m.cyl(VG.G, 0.018, 0.012, (0, 0.572, 0.024), rx(90), 10, color="#EFE6D0")
    m.beam("black", (0, 0.6, -0.02), (0, 0.615, 0.12), 0.022, 0.016)
    m.beam("black", (0, 0.625, -0.02), (0, 0.665, 0.11), 0.022, 0.012)
    VG.torus(m, "steel_bright", 0.014, 0.0025, (0.022, 0.61, 0.0), rz(90), 10, 4)
    m.tube("rubber", smooth_path([(-0.02, 0.575, 0), (-0.1, 0.56, 0.02), (-0.125, 0.42, 0.03), (-0.115, 0.24, 0.03)]), 0.011, seg=8)
    m.lathe("black", [(0.012, 0), (0.026, 0.1), (0.022, 0.1), (0, 0.06)], (-0.113, 0.25, 0.03), rx(180), 10)
    m.collide((0.2, 0.6, 0.2), (0, 0.3, 0))


@piece(far=60)
def hp_toolbox(m):
    VG.place(m, "toolbox", (0, 0, 0), 0, "#A8392B", 1.2)
    VG.place(m, "wrench", (0.05, 0.012, 0.22), rot=ry(75) @ rx(-90))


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
        m.box("yellow", (2.6, 0.012, 0.12), (0, 0.097, s * 1.22), bevel=0, color=YEL)
        m.box("yellow", (0.12, 0.012, 2.3), (s * 1.22, 0.097, 0), bevel=0, color=YEL)
    m.box("yellow", (0.3, 2.0, 0.2), (0, 1.0, -1.4), bevel=0.02, color=YEL)
    gauge(m, (0, 2.1, -1.34), 0.46, 65)
    m.collide((2.6, 0.09, 2.6), (0, 0.045, 0)).collide((0.4, 2.8, 0.24), (0, 1.4, -1.4))


@piece(far=200)
def hp_ladle(m):
    """Crucible of melt slung in a wheeled frame, with a pouring lip and a hand wheel to tip it."""
    m.lathe("rust", [(0, 0.45), (0.5, 0.45), (0.72, 0.65), (0.85, 1.6), (0.92, 1.6), (0.92, 1.72), (0.76, 1.72), (0.74, 1.5)], seg=28)
    m.prism("rust", [(-0.24, 0.7), (0.24, 0.7), (0.1, 1.12), (-0.1, 1.12)], 0.12, (0, 1.6, 0))
    for y, r in ((0.95, 0.775), (1.35, 0.825)):
        m.lathe("steel_dark", [(r - 0.01, y - 0.05), (r + 0.03, y - 0.05), (r + 0.035, y + 0.05), (r - 0.01, y + 0.05)], seg=28)
        bolts(m, [(0, y, r + 0.03)], 2)
    m.cyl(HOT, 0.75, 0.02, (0, 1.52, 0), seg=24)
    g = np.random.default_rng(4)
    for _ in range(9):   # crust floating on the melt
        a, q = 6.28 * g.random(), 0.62 * g.random() ** 0.5
        m.box("rock", (0.2, 0.02, 0.13), (q * math.cos(a), 1.542, q * math.sin(a)), ry(360 * g.random()), bevel=0.006, color=0.25)
    for s in (-1, 1):
        m.box("yellow", (0.14, 0.14, 2.3), (s * 1.1, 0.45, 0), color=YEL)
        m.beam("yellow", (s * 1.1, 0.45, 0.4), (s * 1.1, 1.35, 0), 0.12, color=YEL).beam("yellow", (s * 1.1, 0.45, -0.4), (s * 1.1, 1.35, 0), 0.12, color=YEL)
        m.rod("steel_dark", (s * 0.78, 1.3, 0), (s * 1.22, 1.3, 0), 0.07, 14, True)
        for z in (-0.95, 0.95):
            m.lathe("steel_dark", [(0, -0.05), (0.2, -0.05), (0.2, 0.05), (0.15, 0.05), (0.14, 0.02), (0.06, 0.02), (0.05, 0.07), (0, 0.07)], (s * 1.1, 0.2, z), rz(-90 * s), 20)
            m.box("yellow", (0.2, 0.2, 0.05), (s * 1.1, 0.33, z), color=YEL, bevel=0.01)
    w = Mesh()
    valve(w, (0, 0, 0.2), 0.26)
    m.merge(w, (1.22, 1.3, 0), ry(90))
    for z in (-1.1, 1.1):
        m.box("yellow", (2.34, 0.14, 0.14), (0, 0.45, z), color=YEL)
    m.collide((2.4, 1.75, 2.3), (0, 0.875, 0))


@piece(far=200)
def hp_fuel_pump(m):
    """Fuel post for the pad: running total, dials, hose and nozzle. Stand at +Z."""
    m.box("concrete", (1.6, 0.16, 1.1), (0, 0.08, 0), bevel=0.03)
    m.box("yellow", (1.0, 1.9, 0.6), (0, 1.1, 0), bevel=0.04, color=YEL)
    m.box("steel_dark", (1.06, 0.1, 0.66), (0, 2.06, 0), bevel=0.02)
    for s in (0, 180):
        f = Mesh()
        f.box("steel_dark", (0.84, 0.56, 0.04), (0, 1.62, 0.3), bevel=0.01)
        f.box("glass_dark", (0.7, 0.17, 0.01), (0, 1.77, 0.322), bevel=0)
        f.text("screen_lit", "0318.40", 0.11, (-0.08, 1.725, 0.329), depth=0, color="#F2C46A").text("screen_lit", "KG", 0.06, (0.28, 1.725, 0.329), depth=0, color="#F2C46A")
        for x, t, n in ((-0.22, 35, "FLOW"), (0.18, -50, "PRESS")):
            f.cyl("steel", 0.118, 0.02, (x, 1.52, 0.318), rx(90), 20)
            VG.dial(f, 0.1, (x, 1.52, 0.338), needle=t)
        f.text("black", "FUEL", 0.2, (-0.1, 1.08, 0.301), depth=0.004, track=0.2)
        VG.flat(f, "red", [(0, 0), (0.09, 0.09), (0, 0.18), (-0.09, 0.09)], 0.004, (0.36, 1.08, 0.3))
        VG.flat(f, VG.G, [(0, 0.045), (0.028, 0.06), (0.026, 0.09), (0.008, 0.13), (0, 0.1), (-0.018, 0.112), (-0.028, 0.075)], 0.001, (0.36, 1.08, 0.3045), color="#EFE6D0")
        m.merge(f, (0, 0, 0), ry(s))
    for i in range(6):   # louvres
        m.box("black", (0.44, 0.016, 0.006), (0.16, 0.38 + 0.05 * i, 0.301), bevel=0)
    valve(m, (-0.27, 0.62, 0.5), 0.15)
    # hose from the side to a nozzle hung on the front corner
    m.cyl("steel_dark", 0.07, 0.06, (0.5, 1.4, 0), rz(-90), 12)
    m.box("steel_dark", (0.05, 0.26, 0.18), (0.525, 1.0, 0.16), bevel=0.01)
    m.tube("steel_bright", [(0.585, 0.98, 0.16), (0.585, 1.15, 0.16), (0.59, 1.24, 0.14)], 0.026, 9)
    m.box("red", (0.07, 0.17, 0.055), (0.59, 1.31, 0.13), rx(-10), bevel=0.012)
    m.tube("steel_dark", [(0.59, 1.39, 0.17), (0.59, 1.31, 0.21), (0.59, 1.24, 0.17)], 0.009, 6)
    m.tube("rubber", smooth_path([(0.56, 1.4, 0), (0.75, 1.3, -0.06), (0.8, 0.6, -0.1), (0.76, 0.24, 0.1), (0.72, 0.4, 0.3), (0.62, 1.2, 0.26), (0.59, 1.44, 0.17), (0.59, 1.39, 0.13)]), 0.03, seg=9)
    m.collide((1.6, 2.05, 1.1), (0, 1.02, 0))


@piece(far=200)
def hp_ore_cart(m):
    """Mine cart on rail wheels, 1.95 m along X, heaped with ore."""
    b = Mesh()
    tub(b, (0, 0, 0), "ore")
    m.merge(b, (0, 0.045, 0), scale=1.3, col=False)
    m.collide((2.0, 1.4, 1.15), (0, 0.7, 0))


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


def _hull_piece(g):
    """Curved skin cut from a hull: strips burned off at different lengths, on ribs and a stringer."""
    m, n, R, w = Mesh(), 3 + g.integers(4), 2.5 + 2 * g.random(), 0.42
    mat, c = ("rust", "wall_panel_dark", "yellow", "orange_panel", "white_panel", "rust")[g.integers(6)], 0.5 + 0.3 * g.random()
    L = 1.4 + 1.4 * g.random()
    at = lambda i, r: (np.array([0, r * math.cos((i - (n - 1) / 2) * w / R) - R, r * math.sin((i - (n - 1) / 2) * w / R)]), rx(math.degrees((i - (n - 1) / 2) * w / R)))
    for i in range(n):
        q, rot = at(i, R)
        a, b = L * (0.72 + 0.28 * g.random()), L * (0.72 + 0.28 * g.random())
        m.box(mat, (a + b, 0.035, w - 0.012), q + [(a - b) / 2, 0, 0], rot, bevel=0.006, color=c)
        for e in (-0.6, 0.6):
            k, rot = at(i, R - 0.09)
            m.box("steel_dark", (0.05, 0.15, w + 0.02), k + [e * L, 0, 0], rot, bevel=0)
            m.box("steel_dark", (0.16, 0.02, w + 0.02), at(i, R - 0.165)[0] + [e * L, 0, 0], rot, bevel=0)
    q, rot = at(n // 2, R - 0.06)
    m.box("steel_dark", (L * 1.5, 0.09, 0.05), q, rot, bevel=0)
    return m


def _girder(g):
    m, L, h = Mesh(), 1.6 + 2.2 * g.random(), 0.18 + 0.12 * g.random()
    c = "rust" if g.random() < 0.6 else "yellow"
    for s in (-1, 1):
        m.box(c, (L, 0.025, h * 0.8), (0, s * h / 2, 0), bevel=0.004, color=0.7)
    m.box(c, (L * 0.99, h, 0.02), (0, 0, 0), bevel=0, color=0.7)
    for x in np.arange(-L / 2 + 0.3, L / 2 - 0.1, 0.6):
        m.box(c, (0.02, h, h * 0.7), (x, 0, 0), bevel=0, color=0.6)
    return m


def _pipe(g):
    m, L, r = Mesh(), 1.2 + 2.0 * g.random(), 0.07 + 0.13 * g.random()
    c = ("rust", "steel", "blue_grey", "red")[g.integers(4)]
    m.lathe(c, [(r * 0.86, L / 2), (r * 0.86, -L / 2), (r, -L / 2), (r, L / 2), (r * 0.86, L / 2)], (0, 0, 0), rz(90), seg=16, color=0.8)
    for x in (-L / 2 + 0.03, L * (g.random() - 0.3) / 2):
        m.lathe("steel_dark", [(r, -0.025), (r * 1.45, -0.025), (r * 1.45, 0.025), (r, 0.025)], (x, 0, 0), rz(90), seg=16)
    return m


def _rib(g):
    """Part of a ring frame, with the lightening holes' rims."""
    m, R, n = Mesh(), 1.6 + 1.2 * g.random(), 5 + g.integers(4)
    p = lambda i: np.array([R * math.cos(0.22 * i), 0, R * math.sin(0.22 * i)]) - [R * math.cos(0.11 * n), 0, R * math.sin(0.11 * n)]
    for i in range(n):
        m.beam("rust", p(i), p(i + 1), 0.05, 0.26, color=0.7)
        mid = (p(i) + p(i + 1)) / 2
        m.cyl("black", 0.07, 0.07, mid - [0, 0.035, 0], seg=12).cyl("steel_dark", 0.085, 0.06, mid - [0, 0.03, 0], seg=12)
    return m


def _case(g):
    """Machine casing with a grille, feet and a torn-off lead."""
    m, s = Mesh(), np.array([0.6 + 0.5 * g.random(), 0.45 + 0.3 * g.random(), 0.45 + 0.3 * g.random()])
    m.box(("orange_panel", "blue_grey", "wall_panel_dark", "yellow")[g.integers(4)], s, bevel=0.03, color=0.75)
    m.box("steel_dark", s * [1.03, 0.08, 1.03], (0, s[1] * 0.3, 0), bevel=0.01)
    for i in range(5):
        m.box("black", (s[0] * 0.6, 0.02, 0.01), (0, -s[1] * 0.3 + 0.05 * i, s[2] / 2 + 0.002), bevel=0)
    for x in (-1, 1):
        m.box("steel_dark", (0.08, 0.06, s[2] * 1.1), (x * s[0] * 0.36, -s[1] / 2 - 0.02, 0), bevel=0)
    m.tube("rubber", smooth_path([(0, s[1] * 0.1, -s[2] / 2 + 0.03), (0.05, s[1] * 0.1, -s[2] / 2 - 0.2), (0.2, -s[1] * 0.3, -s[2] / 2 - 0.35), (0.5, -s[1] * 0.45, -s[2] / 2 - 0.3)]), 0.02, seg=6)
    return m


def scrap_heap(m, r, n, seed):
    """Parts of broken ships dropped one on another: each comes down until it rests on what lies below it."""
    g, step_ = np.random.default_rng(seed), 0.12
    k = int((r + 3) / step_)
    H = np.zeros((2 * k + 1, 2 * k + 1))
    for i in range(n):
        make = (_hull_piece, _girder, _pipe, _rib, _case)[g.choice(5, p=(0.42, 0.2, 0.16, 0.12, 0.1))]
        part = make(g)
        tri = np.vstack([q[0].reshape(-1, 3)[np.asarray(q[4]).reshape(-1, 3)] for v in part.parts.values() for q in v])
        w = g.dirichlet((1, 1, 1), 24)
        pts = np.vstack([tri.reshape(-1, 3), np.einsum("kj,tjc->tkc", w, tri).reshape(-1, 3)])
        rot = ry(360 * g.random()) @ rx(26 * (g.random() - 0.5)) @ rz(26 * (g.random() - 0.5)) @ (rx(180) if make is _hull_piece and g.random() < 0.3 else I3)
        pts, best = pts @ rot.T, None
        for _ in range(7):  # the lowest of a few places, nearer the middle for later ones
            q, a = (r - 0.9) * (1 - 0.35 * i / n) * g.random() ** 0.5, 6.283 * g.random()
            x, z = q * math.cos(a), q * math.sin(a)
            ix, iz = np.rint((pts[:, 0] + x) / step_).astype(int) + k, np.rint((pts[:, 2] + z) / step_).astype(int) + k
            gap = np.sort(H[ix, iz] - pts[:, 1])
            y = max(gap[-max(1, len(gap) // 7)], -pts[:, 1].min() - 0.12)  # bends, and bites into what it lies on and into the ground
            if best is None or y < best[0]:
                best = (y, x, z, ix, iz)
        y, x, z, ix, iz = best
        m.merge(part, (x, y, z), rot, col=False)
        np.maximum.at(H, (ix, iz), pts[:, 1] + y)
    c = int(1.2 / step_)
    for a in range(0, 2 * k, c):  # solid where it is seen to be
        for b in range(0, 2 * k, c):
            h = np.percentile(H[a:a + c, b:b + c], 60)
            if h > 0.35:
                m.collide((1.2, h, 1.2), ((a + c / 2 - k) * step_, h / 2, (b + c / 2 - k) * step_))


def battery(m):
    """Battery box for the yard, 1.8 m along X and 1.5 m tall, finished on every side."""
    for x in (-0.65, 0.65):
        m.box("steel_dark", (0.16, 0.12, 1.06), (x, 0.06, 0), bevel=0.01)
    m.box("yellow", (1.76, 1.24, 0.94), (0, 0.74, 0), bevel=0.03, color=YEL)
    m.box("steel_dark", (1.86, 0.1, 1.06), (0, 1.41, 0), bevel=0.03)
    for a in (0, 180):
        f = Mesh()
        for x in (-0.44, 0.44):  # a pair of doors with hinges and a latch
            f.box("yellow", (0.84, 1.08, 0.03), (x, 0.74, 0.48), bevel=0.01, color=YEL)
            for y in (0.36, 1.12):
                f.cyl("steel_dark", 0.018, 0.12, (x * 1.93, y - 0.06, 0.5), seg=8)
            for i in range(5):
                f.box("black", (0.5, 0.02, 0.008), (x, 0.34 + 0.05 * i, 0.497), bevel=0)
            bolts(f, [(x + sx * 0.38, 0.74 + sy * 0.49, 0.495) for sx in (-1, 1) for sy in (-1, 1)], 2, 0.012)
        f.box("steel_dark", (0.05, 0.2, 0.03), (0.07, 0.8, 0.505), bevel=0.006)
        f.text("black", "48 V", 0.13, (-0.44, 0.9, 0.496), depth=0.002)
        m.merge(f, (0, 0, 0), ry(a))
    for s in (-1, 1):
        m.tube("steel_bright", [(s * 0.88, 1.05, -0.15), (s * 0.94, 1.05, -0.15), (s * 0.94, 1.05, 0.15), (s * 0.88, 1.05, 0.15)], 0.014, seg=8)
        m.cyl("rubber", 0.05, 0.05, (s * 0.88, 0.3, 0), rz(-90 * s), 12)
    m.collide((1.8, 1.46, 1.0), (0, 0.73, 0))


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
                f, t = (I3, ry(180))[z < 0], y + 0.1
                m.box("steel_dark", (1.12, 0.05, 0.02), (x, t + h * 0.3, z), bevel=0)
                for e in (-0.32, 0.32):   # lid edge and two catches
                    m.box("steel", (0.09, 0.13, 0.03), (x + e, t + h - 0.12, z), bevel=0.006)
                m.box("black", (1.11, 0.012, 0.006), (x, t + h - 0.12, z * 0.985), bevel=0)
                p = np.array([x + 0.2, t + h * 0.55, z * 1.012])
                VG.label(m, f"crate_{(i + 3 * int(y)) % 6}", 0.2, p, f)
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
    beacon(m, (0, 23.18, -1), 0.14)
    m.collide((1.3, 22, 1.3), (0, 11, 0)).collide((3.2, 0.5, 3.2), (0, 0.25, 0))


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
                    if dj:  # the ceilings' beams run north and south, so only these walls carry them
                        for turn in (yaw, yaw + 180)[:2 if o else 1]:
                            p.put("hw_ceiling_braces", (at[0], top, at[2]), turn)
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


def rocks(p, moon, spots, seed=1, scale=(0.5, 1.6)):
    """Boulders lying about at (x, z), of the same rock as the loose stones of that moon. The open
    ground lies 0.2 m under the yards."""
    g = np.random.default_rng(seed)
    for x, z in spots:
        p.put(f"hx_rock_{'abc'[g.integers(3)]}", (x, -0.2, z), 360 * g.random(), g.uniform(*scale), tint=ground_stone(moon, g.uniform(0.85, 1.1)))


def mast_light(p, x, z, look, base=0.0, energy=26.0):
    """Floodlight mast with its real light, turned to `look` (x, z)."""
    p.put("hx_mast", (x, base, z), math.degrees(math.atan2(look[0] - x, look[1] - z)))
    p.light((x, base + 13, z), "#E8EEFF", energy, 50, spot=48, aim=(look[0] - x, -13, look[1] - z), shadow=True, far=500)
