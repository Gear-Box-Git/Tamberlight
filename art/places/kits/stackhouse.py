"""Stackhouse kit: shipping boxes in a painted steel frame, and the cheap rooms and shops inside them.

One box is 12 m long, 4 m deep and one 4 m level high, so a tower is a grid that boxes are lifted in and out of.

Pivots
  sk_box_*    whole boxes for the outside of a tower. Long side along X, floor at y=0, best side to +Z.
  sk_front_*  6 m fronts for boxes nobody can enter. They face +Z, like walls in the station kit.
  sk_end_*    8 m walls that close the ends of an atrium. Outside face at z=0 looking to +Z.
  sk_post, sk_beam_*, sk_brace  the frame. Posts stand on y=0; beams have their top at y=0.
Boxes and frame are painted white here. Give them their colour with `tint`: see PAINT, FRAME and FRAME_GREY.
"""
import math

import numpy as np

from ..kit.materials import MATERIALS
from ..kit.mesh import I3, Mesh, _rgb, catenary, rx, ry, rz, smooth_path
from ..kit.place import Kit
from .station import crate, stairs

KIT = Kit("stackhouse_kit")
piece = KIT.piece

LEVEL, LONG, DEEP = 4.0, 12.0, 4.0
FRAME, FRAME_GREY = "#9C4A2C", "#8B8A84"
PAINT = {"red": "#7E3A31", "brown": "#7D5641", "navy": "#36475F", "green": "#355B4E", "mustard": "#9A7A40",
         "cream": "#C4C0B4", "grey": "#707578", "brick": "#935440"}
GOODS = ["#B0653A", "#C9A25A", "#5F7F62", "#D9D2C0", "#8E3B2C", "#4F6A74", "#A98A62", "#C7B7A0"]
COPPER = "#C58A62"


PAINTED = {"wall_panel", "wall_panel_dark", "white_panel", "orange_panel", "steel_dark", "yellow", "red", "teal", "green", "blue_grey",
           "black", "orange", "paint_white", "rubber"}


def fold(m, also=()):
    """Turn plain painted materials into vertex colours on "white", so a model costs a few draw calls and not twenty."""
    base = _rgb(MATERIALS["white"]["color"])
    for mat in [k for k in m.parts if k in PAINTED or k in also]:
        k = _rgb(MATERIALS[mat]["color"]) / base
        m.parts.setdefault("white", []).extend((p, n, uv, c * k, i) for p, n, uv, c, i in m.parts.pop(mat))
    return m


# ---------------------------------------------------------------- sheet and boxes
def corr(m, w, h, at=(0, 0, 0), rot=I3, color=1.0, mat="white", pitch=0.4, depth=0.06, both=False):
    """Pressed sheet w x h, centred in x and standing on y=0, facing +Z with its ridges at z=0."""
    n = max(1, round(w / pitch))
    p = w / n
    steps = ((0.0, 0), (0.35, 0), (0.5, -depth), (0.85, -depth), (1.0, 0))
    pts = [(-w / 2 + p * (i + a), z) for i in range(n) for a, z in steps[:-1]] + [(w / 2, 0)]
    P, N, U, I = [], [], [], []
    for (x0, z0), (x1, z1) in zip(pts, pts[1:]):
        nn = np.array([z0 - z1, 0, x1 - x0])
        nn = nn / np.linalg.norm(nn)
        k = len(P)
        P += [(x0, 0, z0), (x1, 0, z1), (x1, h, z1), (x0, h, z0)]
        N += [nn] * 4
        U += [(x0, 0), (x1, 0), (x1, -h), (x0, -h)]
        I += [(k, k + 1, k + 2), (k, k + 2, k + 3)]
    P, N = np.array(P, float) @ rot.T + np.asarray(at, float), np.array(N) @ rot.T
    m.add(mat, P, N, U, I, color)
    if both:
        m.add(mat, P - N * 0.004, -N, U, I, color)
    return m


def corr_wall(m, w, h, holes=(), at=(0, 0, 0), rot=I3, color=1.0, both=True, solid=0.0, mat="white"):
    """Pressed wall with holes [(x0, x1, y0, y1), ...] that do not overlap in x. `solid` is the thickness of its
    collision; holes that reach the floor can be walked through."""
    at = np.asarray(at, float)

    def part(x0, x1, y0, y1, hard=True):
        if x1 - x0 < 0.02 or y1 - y0 < 0.02:
            return
        c = ((x0 + x1) / 2, y0, 0)
        corr(m, x1 - x0, y1 - y0, at + rot @ np.array(c), rot, color, mat, both=both)
        if solid and hard:
            m.collide((x1 - x0, y1 - y0, solid), at + rot @ np.array([c[0], (y0 + y1) / 2, -solid / 2]), rot)

    x = -w / 2
    for x0, x1, y0, y1 in sorted(holes):
        part(x, x0, 0, h)
        part(x0, x1, 0, y0)
        part(x0, x1, y1, h)
        if solid and y0 > 0.01:
            m.collide((x1 - x0, y1 - y0, solid), at + rot @ np.array([(x0 + x1) / 2, (y0 + y1) / 2, -solid / 2]), rot)
        x = x1
    part(x, w / 2, 0, h)
    return m


def pane(m, x0, x1, y0, y1, lit, g=None, at=(0, 0, 0), rot=I3, bars=1, curtain=None):
    """Framed window that sits on a wall at z=0."""
    at = np.asarray(at, float)
    b = lambda mat, s, c, **k: m.box(mat, s, at + rot @ np.array(c, float), rot, **{"bevel": 0, **k})
    w, h, cx, cy = x1 - x0, y1 - y0, (x0 + x1) / 2, (y0 + y1) / 2
    b("window_warm" if lit else "glass_dark", (w, h, 0.02), (cx, cy, -0.03))
    for s in (-1, 1):
        b("steel_dark", (0.07, h + 0.14, 0.1), (cx + s * (w / 2 + 0.035), cy, 0.01))
        b("steel_dark", (w, 0.07, 0.1), (cx, cy + s * (h / 2 + 0.035), 0.01))
    for i in range(bars):
        b("steel_dark", (0.04, h, 0.05), (x0 + w * (i + 1) / (bars + 1), cy, 0.0))
    if lit and g is not None:  # someone's things on the sill, dark against the light
        x = x0 + 0.1
        while x < x1 - 0.25:
            s, t = 0.1 + 0.25 * g.random(), h * (0.1 + 0.35 * g.random())
            if g.random() < 0.6:
                b("cloth", (s, t, 0.02), (x + s / 2, y0 + t / 2, -0.012), color=np.array([0.10, 0.06, 0.04]) * (0.4 + g.random()))
            x += s + 0.06
    if curtain:
        for s in (-1, 1):
            cw = w * 0.22
            b("cloth", (cw, h * 0.98, 0.02), (cx + s * (w / 2 - cw / 2), cy, -0.008), color=curtain)


def box12(m, kind="plain", seed=1):
    """A whole 12 m box. kinds: plain, slim (lit strip), rooms (a row of windows), open (glazed, full of things)."""
    g = np.random.default_rng(seed)
    X, Z, B, T = 5.9, 1.95, -0.2, 3.5
    H = T - B
    m.slab("white", -X + 0.05, X - 0.05, T - 0.06, T, -Z + 0.05, Z - 0.05, bevel=0, color=0.8)
    m.slab("steel_dark", -X + 0.05, X - 0.05, B, B + 0.06, -Z + 0.05, Z - 0.05, bevel=0)
    for sx in (-1, 1):
        for sz in (-1, 1):
            m.box("white", (0.17, H, 0.17), (sx * (X - 0.085), (B + T) / 2, sz * (Z - 0.085)), bevel=0, color=0.86)
            for y in (B + 0.09, T - 0.09):
                m.box("steel_dark", (0.2, 0.18, 0.2), (sx * (X - 0.09), y, sz * (Z - 0.09)), bevel=0)
        for y in (B + 0.07, T - 0.07):
            m.box("white", (0.13, 0.14, 2 * Z - 0.3), (sx * (X - 0.065), y, 0), bevel=0, color=0.86)
    for sz in (-1, 1):
        for y in (B + 0.07, T - 0.07):
            m.box("white", (2 * X - 0.3, 0.14, 0.13), (0, y, sz * (Z - 0.065)), bevel=0, color=0.86)
    lo, h = B + 0.14, H - 0.28
    corr(m, 2 * X - 0.34, h, (0, lo, -Z + 0.03), ry(180))
    corr(m, 2 * Z - 0.34, h, (-X + 0.03, lo, 0), ry(-90))
    # the door end: two leaves, four bars, handles
    for s in (-1, 1):
        corr(m, Z - 0.2, h, (X - 0.05, lo, s * (Z / 2 - 0.06)), ry(90), pitch=0.8, depth=0.03, color=0.94)
        for q in (0.35, 1.25):
            m.rod("steel", (X - 0.01, lo + 0.05, s * q), (X - 0.01, lo + h - 0.05, s * q), 0.028, seg=6)
            m.box("steel", (0.05, 0.05, 0.4), (X + 0.02, lo + 1.1, s * (q - 0.12)), bevel=0)
    f = Z - 0.03
    holes = {"plain": [], "slim": [(-4.2, 1.0, 1.75, 2.45)],
             "rooms": [(x - 0.65, x + 0.65, 1.0, 2.3) for x in (-4.5, -1.6, 1.4, 4.4)],
             "mixed": [(-5.0, -2.6, 0.9, 2.5), (1.6, 2.7, 1.1, 2.3), (3.6, 4.7, 1.1, 2.3)],
             "open": [(-5.55, 5.55, 0.35, 2.95)]}[kind]
    corr_wall(m, 2 * X - 0.34, h, [(a, b, c - lo, d - lo) for a, b, c, d in holes], (0, lo, f), both=False)
    if kind != "open":
        for a, b, c, d in holes:
            pane(m, a, b, c, d, g.random() < 0.72, g, (0, 0, f), bars=max(1, round((b - a) / 0.9) - 1),
                 curtain=GOODS[g.integers(len(GOODS))] if g.random() < 0.4 else None)
    else:
        z = f - 1.3
        m.slab("timber_dark", -5.6, 5.6, 0.0, 3.1, z - 0.05, z, bevel=0)
        m.slab("steel_dark", -5.6, 5.6, 0.25, 0.35, z, f, bevel=0)
        m.slab("steel_dark", -5.6, 5.6, 2.95, 3.05, z, f, bevel=0)
        for i in range(6):
            x = -5.55 + 1.85 * i
            if i < 5 and g.random() < 0.8:
                m.box("window_warm", (1.5, 1.1 + g.random(), 0.02), (x + 0.92, 1.9, z + 0.02), bevel=0)
            for dx in (0, 0.05):
                m.box("steel_dark", (0.09, 2.6, 0.12), (min(max(x + dx, -5.5), 5.5), 1.65, f - 0.05), bevel=0)
        for y in (0.35, 1.25, 2.1):
            if y > 0.4:
                m.slab("timber_pale", -5.5, 5.5, y - 0.05, y, z, z + 0.6, bevel=0)
            x = -5.4
            while x < 5.0:
                s, t = 0.2 + 0.5 * g.random(), 0.2 + 0.45 * g.random()
                if g.random() < 0.7:
                    m.box("cloth", (s, t, 0.4), (x + s / 2, y + t / 2, z + 0.35), bevel=0, color=GOODS[g.integers(len(GOODS))])
                x += s + 0.1
        for x in (-3.6, 0.2, 3.8):
            m.box("lamp_warm", (1.1, 0.04, 0.08), (x, 2.92, f - 0.5), bevel=0)
        for y in (0.9,):
            m.rod("steel", (-5.5, y, f - 0.02), (5.5, y, f - 0.02), 0.025, seg=6)
    # a stencilled patch and a mismatched panel
    m.box("paint_white", (1.1, 0.34, 0.012), (4.7, 3.02, f + 0.005), bevel=0, color=0.8)
    m.text("black", f"SH {100 + seed * 37 % 900}", 0.2, (4.7, 2.92, f + 0.011), depth=0.004)
    m.collide((2 * X, H, 2 * Z), (0, (B + T) / 2, 0))
    return m


for _n, _k, _s in (("plain", "plain", 3), ("slim", "slim", 5), ("rooms_a", "rooms", 11), ("rooms_b", "rooms", 12), ("mixed_a", "mixed", 21),
                   ("mixed_b", "mixed", 24), ("open_a", "open", 31), ("open_b", "open", 37)):
    box12(KIT.add("sk_box_" + _n, Mesh()), _k, _s)


# ---------------------------------------------------------------- frame
@piece()
def sk_post(m):
    for z in (-0.13, 0.13):
        m.box("white", (0.3, 4, 0.04), (0, 2, z), bevel=0)
    m.box("white", (0.05, 4, 0.24), (0, 2, 0), bevel=0, color=0.8)
    m.box("white", (0.42, 0.3, 0.42), (0, 0, 0), bevel=0, color=0.9)
    m.collide((0.34, 4, 0.34), (0, 2, 0))


def ibeam(m, L, along):
    q = I3 if along == "x" else ry(90)
    for y in (-0.02, -0.28):
        m.box("white", (L, 0.04, 0.22), (0, y, 0), q, bevel=0)
    m.box("white", (L, 0.24, 0.04), (0, -0.15, 0), q, bevel=0, color=0.8)


ibeam(KIT.add("sk_beam_12", Mesh()), 12, "x")
ibeam(KIT.add("sk_beam_z4", Mesh()), 4, "z")
ibeam(KIT.add("sk_beam_z8", Mesh()), 8, "z")


@piece()
def sk_brace(m):
    """Crossed rods for one 4 x 4 m frame end, in the plane z=0, from y=0 up."""
    m.beam("white", (-1.9, 0.05, 0), (1.9, 3.75, 0.0), 0.09, 0.05)
    m.beam("white", (1.9, 0.05, 0.06), (-1.9, 3.75, 0.06), 0.09, 0.05, color=0.9)
    m.box("white", (0.4, 0.4, 0.1), (0, 1.9, 0.03), rz(45), bevel=0)


@piece()
def sk_truss_12(m):
    """Open lattice boom along X, 2.6 m square, centred."""
    c = 1.3
    for y in (-c, c):
        for z in (-c, c):
            m.box("white", (12, 0.2, 0.2), (0, y, z), bevel=0)
    for i in range(5):
        x = -6 + 3 * i
        for f in range(4):
            r = rx(90 * f)
            P = lambda a, b, d: r @ np.array([a, b, d], float)
            m.beam("white", P(x, c, -c), P(x, c, c), 0.12, color=0.9)
            if i < 4:
                m.beam("white", P(x, c, -c if i % 2 else c), P(x + 3, c, c if i % 2 else -c), 0.1, color=0.85)
    m.collide((12, 2.9, 2.9), (0, 0, 0))


# ---------------------------------------------------------------- atrium walls
@piece()
def sk_end_8(m):
    corr_wall(m, 8, 4.0, [(-2.9, -1.5, 1.2, 2.4)], (0, 0, 0), color=1.0, solid=0.2)
    pane(m, -2.9, -1.5, 1.2, 2.4, True, np.random.default_rng(4), (0, 0, 0), bars=1)
    m.box("glass_dark", (1.4, 1.2, 0.02), (-2.2, 1.8, -0.07), bevel=0)
    m.slab("white", -4, 4, 3.6, 4.0, -0.1, 0.04, bevel=0, color=0.8)
    m.slab("steel_dark", 1.0, 2.4, 0.9, 2.1, 0, 0.5, bevel=0.04)  # air unit
    m.lathe("steel", [(0.42, 0.0), (0.42, 0.06), (0.36, 0.06)], (1.7, 1.5, 0.5), rx(90), seg=16)
    for i in range(5):
        m.box("steel", (0.8, 0.03, 0.03), (1.7, 1.26 + 0.12 * i, 0.52), bevel=0)
    m.rod("steel", (2.2, 2.1, 0.2), (2.2, 4.0, 0.2), 0.07, seg=8)


@piece()
def sk_end_8_glass(m):
    """Whole wall of old window panels, with the view behind it."""
    m.slab("white", -4, 4, 0, 0.35, -0.12, 0.04, bevel=0, color=0.8)
    m.slab("white", -4, 4, 3.55, 4.0, -0.12, 0.04, bevel=0, color=0.8)
    for i in range(6):
        x = -4 + 1.6 * i
        m.box("steel_dark", (0.12, 3.2, 0.16), (min(max(x, -3.94), 3.94), 1.95, -0.05), bevel=0)
    m.box("steel_dark", (8, 0.09, 0.14), (0, 2.45, -0.05), bevel=0)
    m.box("glass", (7.9, 3.2, 0.02), (0, 1.95, -0.05), bevel=0)
    m.collide((8, 4, 0.2), (0, 2, -0.1))


def front(m, kind, seed):
    """6 m of closed front seen from the atrium: `room` with a door and a window, or `shut` with a roller door."""
    g = np.random.default_rng(seed)
    m.slab("white", -3, 3, 3.3, 3.75, -0.1, 0.05, bevel=0, color=0.8)
    for s in (-1, 1):
        m.box("white", (0.16, 3.3, 0.12), (s * 2.92, 1.65, 0), bevel=0, color=0.86)
    if kind == "shut":
        corr_wall(m, 5.7, 3.3, [(-2.3, 2.3, 0, 2.75)], both=False)
        for i in range(18):
            m.box("wall_panel", (4.6, 0.14, 0.03), (0, 0.075 + 0.153 * i, -0.05), rx(-8), bevel=0, skip="-x+x-z")
        for s in (-1, 1):
            m.box("steel_dark", (0.12, 2.85, 0.12), (s * 2.32, 1.42, 0.01), bevel=0)
        m.box("steel_dark", (4.9, 0.36, 0.3), (0, 2.92, 0.1), bevel=0.03)
        m.box("yellow", (4.6, 0.09, 0.05), (0, 0.06, -0.02), bevel=0)
        m.box("steel_bright", (0.1, 0.12, 0.06), (0, 0.16, 0), bevel=0.01)
    else:
        corr_wall(m, 5.7, 3.3, [(-2.2, -1.2, 0, 2.15), (-0.4, 1.9, 1.05, 2.25)], both=False)
        m.box("steel_dark", (1.12, 2.22, 0.06), (-1.7, 1.11, -0.06), bevel=0)
        m.box("white_panel", (0.94, 2.08, 0.05), (-1.7, 1.04, -0.02), bevel=0.015, color=[0.9, 0.62, 0.4][seed % 3])
        m.box("steel_bright", (0.04, 0.22, 0.06), (-1.34, 1.02, 0.03), bevel=0.01)
        m.box("glass_dark", (0.3, 0.3, 0.06), (-1.7, 1.65, -0.015), bevel=0)
        pane(m, -0.4, 1.9, 1.05, 2.25, seed % 4 != 3, g, bars=2, curtain=GOODS[seed % len(GOODS)])
        m.box("steel_dark", (0.24, 0.12, 0.2), (-1.7, 2.42, 0.08), bevel=0.02)
        m.box("lamp_warm", (0.18, 0.02, 0.12), (-1.7, 2.355, 0.1), bevel=0)
        for k in range(3):  # shelf of shoes, post and a gas bottle by the door
            m.box("cloth", (0.12, 0.1, 0.28), (-0.9 + 0.16 * k, 0.05, 0.16), bevel=0.03, color=GOODS[(seed + k) % 8])
        m.cyl("blue_grey", 0.13, 0.62, (2.45, 0, 0.18), seg=12, bevel=0.04)
    m.box("paint_white", (0.5, 0.3, 0.02), (-2.62, 1.75, 0.01), bevel=0)


for _i in range(4):
    front(KIT.add(f"sk_front_room_{'abcd'[_i]}", Mesh()), "room", 40 + _i)
front(KIT.add("sk_front_shut", Mesh()), "shut", 50)


def shell(m, w, color, floor="timber", lining="timber_pale", back="wall", front="open", sides=(1, 1), header=True, window=None):
    """A box that can be walked into. Atrium side at z=0 looking to +Z, 4 m deep, y=0 floor.
    back: wall, window or door (1.8 x 2.4 in the middle). `window` is its (x0, x1).
    front: open, or door (a 1.2 x 2.2 door at x=-1.6 and a window)."""
    X, C = w / 2, 3.2
    m.slab(floor, -X, X, -0.04, 0, -3.8, 0, bevel=0)
    m.slab("steel_dark", -X, X, -0.24, -0.04, -4, 0, bevel=0)
    m.collide((w, 0.24, 4.0), (0, -0.12, -2.0))
    m.slab("white_panel", -X, X, C, C + 0.08, -3.8, 0, bevel=0, color=0.9)
    m.slab("white", -X, X, C + 0.1, 3.6, -4, 0, bevel=0, color=np.asarray(_rgb(color)) * 0.8)
    for i in range(max(1, round(w / 4))):
        x = -X + w / max(1, round(w / 4)) * (i + 0.5)
        m.box("steel_dark", (1.5, 0.06, 0.3), (x, C - 0.03, -1.9), bevel=0)
        m.box("lamp_warm", (1.4, 0.02, 0.2), (x, C - 0.065, -1.9), bevel=0)
        m.box("timber_pale" if lining != "timber_pale" else "white_panel", (0.1, 0.09, 3.7), (x + w / 4 - 0.4, C - 0.05, -1.95), bevel=0)
    for s, on in zip((-1, 1), sides):
        if on:
            m.slab(lining, *sorted((s * X, s * (X - 0.12))), 0, C, -3.85, 0, bevel=0)
            m.slab("steel_dark", *sorted((s * (X - 0.12), s * (X - 0.135))), 0, 0.12, -3.8, 0, bevel=0)
            m.collide((0.12, 3.4, 4), (s * (X - 0.06), 1.6, -2))
            corr(m, 4 - 0.3, 3.6, (s * (X - 0.02), 0, -2), ry(90 * s), color)
    holes = {"wall": [], "window": [(*(window or (-X * 0.62, X * 0.62)), 1.0, 2.5)], "door": [(-0.9, 0.9, 0, 2.4)]}[back]
    corr_wall(m, w - 0.1, 3.6, holes, (0, 0, -3.97), ry(180), color, both=False)
    spans = [(-X, X, 0, C)] if not holes else [(-X, holes[0][0], 0, C), (holes[0][1], X, 0, C),
                                                (holes[0][0], holes[0][1], 0, holes[0][2]), (holes[0][0], holes[0][1], holes[0][3], C)]
    for a, b, c, d in spans:
        if d - c > 0.01:
            m.slab(lining, a, b, c, d, -3.92, -3.8, bevel=0)
            m.collide((b - a, d - c, 0.2), ((a + b) / 2, (c + d) / 2, -3.9))
    if back == "window":
        a, b, c, d = holes[0]
        m.box("glass", (b - a, d - c, 0.02), ((a + b) / 2, (c + d) / 2, -3.9), bevel=0)
        m.collide((b - a, d - c, 0.2), ((a + b) / 2, (c + d) / 2, -3.9))
        for i in range(5):
            m.box("steel_dark", (0.07, d - c, 0.24), (a + (b - a) * i / 4, (c + d) / 2, -3.9), bevel=0)
        for y in (c, d):
            m.box("steel_dark", (b - a + 0.1, 0.08, 0.26), ((a + b) / 2, y, -3.9), bevel=0)
    if back == "door":
        for s in (-1, 1):
            m.box("yellow", (0.12, 2.5, 0.36), (s * 0.96, 1.25, -3.9), bevel=0)
        m.box("yellow", (2.04, 0.12, 0.36), (0, 2.46, -3.9), bevel=0)
    if front == "door":
        corr_wall(m, w, C + 0.1, [(-2.2, -1.0, 0, 2.2), (-0.2, 2.2, 1.0, 2.3)], (0, 0, 0), color=color, solid=0.12)
        for x in (-2.24, -0.96):
            m.box("steel_dark", (0.1, 2.25, 0.18), (x, 1.12, -0.03), bevel=0)
        m.box("steel_dark", (1.38, 0.1, 0.18), (-1.6, 2.25, -0.03), bevel=0)
        m.box("glass", (2.4, 1.3, 0.02), (1.0, 1.65, -0.03), bevel=0)
        for x in (-0.2, 1.0, 2.2):
            m.box("steel_dark", (0.07, 1.4, 0.12), (x, 1.65, -0.02), bevel=0)
        for y in (1.0, 2.3):
            m.box("steel_dark", (2.5, 0.07, 0.12), (1.0, y, -0.02), bevel=0)
    else:
        for s in (-1, 1):
            m.slab("white", *sorted((s * X, s * (X - 0.2))), 0, C, -0.2, 0.03, bevel=0, color=color)
            m.collide((0.2, C, 0.23), (s * (X - 0.1), C / 2, -0.085))
    if header:
        m.slab("white", -X, X, C - 0.05, 3.75, -0.1, 0.05, bevel=0, color=np.asarray(_rgb(color)) * 0.8)
    return m


@piece()
def sk_walk_4(m):
    """Walkway 4 m long and 2 m deep: worn plate in a painted tray."""
    for x in (-1, 1):
        m.box("wall_panel_dark", (1.99, 0.03, 1.9), (x, -0.015, 0), bevel=0.005, color=0.75)
    for x in (-1.98, -0.66, 0.66, 1.98):
        m.box("steel_dark", (0.05, 0.14, 1.9), (x, -0.1, 0), bevel=0)
    for z in (-0.96, 0.96):
        m.box("white", (4, 0.26, 0.08), (0, -0.13, z), bevel=0)
    m.collide((4, 0.2, 2), (0, -0.1, 0))


@piece()
def sk_stair_4(m):
    """One level of stair, 4 m up over 5.25 m along -Z, with solid rails."""
    stairs(m, 4.0, 5.25, 1.5, mat="orange")
    for s in (-1, 1):
        m.beam("orange", (s * 0.78, 0.5, 0), (s * 0.78, 4.5, -5.25), 0.03)


@piece()
def sk_gate(m):
    """Mesh lift gate 1.7 x 1.3 m on a slide."""
    for y in (0.08, 0.7, 1.3):
        m.box("yellow", (1.7, 0.06, 0.04), (0, y, 0), bevel=0)
    for i in range(12):
        m.box("yellow", (0.025, 1.25, 0.025), (-0.83 + 0.151 * i, 0.68, 0), bevel=0)
    m.box("red", (0.5, 0.2, 0.05), (0, 0.98, 0), bevel=0.01)
    m.collide((1.7, 1.35, 0.06), (0, 0.68, 0))


def lock_leaf(m, w=1.86, h=2.44):
    """Airlock door leaf, centred in x, standing on y=0."""
    m.box("white_panel", (w, h, 0.1), (0, h / 2, 0), bevel=0.03)
    for y in (0.62, 1.82):
        m.box("orange", (w - 0.3, 0.95, 0.14), (0, y, 0), bevel=0.04)
    m.box("glass_dark", (0.42, 0.42, 0.16), (0, 1.75, 0), bevel=0.03)
    for s in (-1, 1):
        m.box("steel_bright", (0.06, 0.5, 0.2), (s * (w / 2 - 0.12), 1.2, 0), bevel=0.02)
    m.box("yellow", (w, 0.1, 0.12), (0, 0.07, 0), bevel=0)
    m.collide((w, h, 0.12), (0, h / 2, 0))
    return m


def room_leaf(m, color):
    m.box("white_panel", (1.24, 2.18, 0.05), (0, 1.09, 0), bevel=0.015, color=color)
    m.box("glass_dark", (0.34, 0.34, 0.06), (0, 1.7, 0), bevel=0.01)
    for s in (-1, 1):
        m.box("steel_bright", (0.05, 0.24, 0.05), (0.48, 1.05, s * 0.04), bevel=0.01)
    m.collide((1.24, 2.18, 0.08), (0, 1.09, 0))
    return m


def rail(m, a, b, mat="yellow"):
    """Hand rail with wires between two floor points."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    L = np.linalg.norm(b - a)
    n = max(1, round(L / 2))
    up = np.array([0, 1.0, 0])
    for i in range(n + 1):
        p = a + (b - a) * i / n
        m.rod(mat, p, p + up * 1.1, 0.026, seg=6)
    for y in (0.2, 0.42, 0.64, 0.86, 1.1):
        m.rod(mat if y > 1 else "steel_dark", a + up * y, b + up * y, 0.024 if y > 1 else 0.008, seg=6 if y > 1 else 4)
    d = (b - a) / L
    q = np.column_stack([d, up, np.cross(d, up)])
    m.box(mat, (L, 0.1, 0.012), (a + b) / 2 + up * 0.06, q, bevel=0)
    m.collide((L, 1.12, 0.08), (a + b) / 2 + up * 0.56, q)
    return m


# ---------------------------------------------------------------- outside parts
@piece()
def sk_coil(m):
    """Heat coil of copper pipe around a 6 m service tube, along Z, centred."""
    m.rod("white_panel", (0, 0, -3), (0, 0, 3), 0.95, seg=16, caps=True)
    t = np.linspace(0, 1, 200)
    a = t * 2 * math.pi * 9
    m.tube("steel_bright", np.column_stack([1.65 * np.cos(a), 1.65 * np.sin(a), -2.6 + 5.2 * t]), 0.1, 6, color=COPPER)
    for z in (-2.7, 2.7):
        m.lathe("steel_dark", [(0.95, -0.1), (1.9, -0.1), (1.9, 0.1), (0.95, 0.1)], (0, 0, z), rx(90), seg=20)
    m.collide((3.4, 3.4, 6), (0, 0, 0))


@piece()
def sk_foil_wing(m):
    """Bronze film solar wing, 16 x 5 m, held at the origin and reaching along +X."""
    m.rod("steel", (0, 0, 0), (17, 0, 0), 0.12, seg=8)
    for s in (-1, 1):
        m.box("gold_foil", (15.6, 0.03, 2.3), (9, 0, s * 1.3), bevel=0, color="#D28A4C")
        for i in range(9):
            m.box("steel_dark", (0.07, 0.07, 2.4), (1.2 + 1.95 * i, 0, s * 1.3), bevel=0)
        m.box("steel", (15.8, 0.08, 0.08), (9, 0, s * 2.5), bevel=0)
    m.collide((17, 0.3, 5), (8.5, 0, 0))


@piece()
def sk_pipes_16(m):
    """Drop pipes for a tower face, 16 m high, 0.5 m off the wall at z=0, some joints lagged."""
    for x, r, mat in ((-0.5, 0.14, "white_panel"), (0.0, 0.08, "steel"), (0.35, 0.11, "orange")):
        m.rod(mat, (x, 0, 0.3), (x, 16, 0.3), r, seg=8)
        for i in range(5):
            m.rod("steel_dark", (x, 0.2 + 3.85 * i, 0.3), (x, 0.36 + 3.85 * i, 0.3), r + 0.04, seg=8, caps=True)
    for i in range(5):
        m.box("steel_dark", (1.3, 0.08, 0.3), (0, 0.3 + 3.85 * i, 0.12), bevel=0)


@piece()
def sk_air_unit(m):
    """Roof or wall plant, 2 x 1.4 x 1.4 m, standing on y=0."""
    m.box("white_panel", (2, 1.2, 1.4), (0, 0.7, 0), bevel=0.05)
    for x in (-0.5, 0.5):
        m.lathe("steel_dark", [(0.38, 1.3), (0.42, 1.3), (0.42, 1.42), (0.36, 1.42)], (x, 0, 0), seg=16)
        for k in range(4):
            m.box("steel", (0.8, 0.02, 0.03), (x, 1.4, 0), ry(45 * k), bevel=0)
    for i in range(6):
        m.box("steel_dark", (1.7, 0.06, 0.02), (0, 0.35 + 0.13 * i, 0.705), bevel=0)
    m.collide((2, 1.4, 1.4), (0, 0.7, 0))


@piece()
def sk_mast(m):
    """Whip aerial 9 m with a red lamp."""
    m.cyl("steel_dark", 0.16, 0.5, seg=8)
    m.cyl("steel", 0.06, 9, r2=0.03, seg=6)
    for y, w in ((4, 0.9), (5.2, 0.7), (6.4, 0.5)):
        m.box("steel", (w, 0.03, 0.03), (0, y, 0), ry(30 * y), bevel=0)
    m.sphere("lamp_red", 0.16, (0, 9, 0), seg=8, rings=5)


@piece()
def sk_deck_4(m):
    """Pad deck tile 4 x 4 m, walking surface at y=0."""
    m.box("steel_dark", (4, 0.22, 4), (0, -0.14, 0), skip="-x+x-z+z", solid=False)
    for i in range(2):
        for j in range(2):
            m.box("wall_panel_dark", (1.985, 0.05, 1.985), (-1 + 2 * i, -0.025, -1 + 2 * j), bevel=0.008, color=0.62 + 0.08 * ((i + j) % 2))
    for x in (-0.12, 0.12):
        m.box("black", (0.05, 0.004, 0.3), (x, 0.001, 0), bevel=0)
    m.box("steel_dark", (0.2, 0.7, 4), (0, -0.6, 0), bevel=0)
    m.collide((4, 0.3, 4), (0, -0.15, 0))


@piece()
def sk_pad_lamp(m):
    m.cyl("steel_dark", 0.16, 0.12, seg=12)
    m.cyl("lamp_amber", 0.1, 0.06, (0, 0.12, 0), seg=12)


@piece()
def sk_floodlight(m):
    """Pole 7 m high with two lamps looking to +Z."""
    m.cyl("orange", 0.14, 7, r2=0.09, seg=10)
    m.box("steel_dark", (0.6, 0.06, 0.6), (0, 0.03, 0), bevel=0)
    m.box("steel_dark", (1.7, 0.08, 0.08), (0, 6.9, 0), bevel=0)
    for x in (-0.55, 0.55):
        m.box("steel_dark", (0.7, 0.45, 0.2), (x, 6.95, 0.12), rx(35), bevel=0.02)
        m.box("lamp_cool", (0.6, 0.36, 0.02), (x, 6.89, 0.215), rx(35), bevel=0)
    m.collide((0.3, 7, 0.3), (0, 3.5, 0))


def arm(m, seed):
    """Docking arm along +X from a tower face: lattice, lashed crates, a lock ball, then a string of modules."""
    from .station import KIT as ST
    g = np.random.default_rng(seed)
    K = ST.pieces
    red = _rgb(FRAME)
    for i in range(2):
        m.merge(KIT.pieces["sk_truss_12"], (6 + 12 * i, 0, 0), tint=red)
    for i in range(9):  # crates lashed on top and to the side
        s = 1.3 + 1.2 * g.random()
        c = Mesh()
        crate(c, 1.25, ["green", "orange", "white", "teal", "blue_grey", "red"][g.integers(6)])
        side = g.random() < 0.35
        m.merge(c, (2 + 2.4 * i, 1.4 if not side else -0.6, 0.3 * g.random() if not side else 1.45 + 0.6 * s), scale=s, col=False)
    m.rod("white_panel", (0, 0, 0), (24, 0, 0), 0.55, seg=10)
    m.sphere("steel", 2.5, (26, 0, 0), seg=24, rings=14)
    m.lathe("steel_dark", [(2.52, -0.25), (2.66, -0.25), (2.66, 0.25), (2.52, 0.25)], (26, 0, 0), rz(90), seg=24)
    m.merge(K["ex_dock_collar"], (26, 0, -4.0), ry(180), scale=1.2)
    m.rod("white_panel", (26, 0, -2), (26, 0, -3.6), 1.6, seg=16)
    m.merge(K["ex_module_small"], (32.4, 0, 0), ry(90), scale=(1, 1, 1.15))
    m.rod("steel_dark", (36, 0, 0), (41, 0, 0), 1.0, seg=12)
    m.sphere("white_panel", 2.0, (39.5, 0, 0), seg=20, rings=12)
    if seed % 2:
        m.sphere("gold_foil", 2.2, (43.5, 0, 0), seg=20, rings=12)
        m.sphere("white_panel", 1.4, (47, 0, 0), seg=16, rings=10)
    else:
        m.merge(K["ex_module_small"], (46, 0, 0), ry(90), scale=(0.7, 0.7, 0.9))
    m.collide((9, 4, 4), (43, 0, 0))
    for s in (-1, 1):
        m.merge(KIT.pieces["sk_foil_wing"], (38, s * 1.8, 0), rz(90 * s) @ rx(25))
    m.merge(K["ex_dish"], (30, 2.8, 0), rz(-20), scale=0.35)
    for x, y, c in ((26, 2.9, "lamp_red"), (50, 0, "lamp_green")):
        m.sphere(c, 0.22, (x, y, 0), seg=8, rings=5)


arm(KIT.add("sk_arm_a", Mesh()), 3)
arm(KIT.add("sk_arm_b", Mesh()), 6)


def nameplate(m, text="STACKHOUSE", w=18.0, h=4.6):
    """Big riveted sign facing +Z, bottom edge at y=0."""
    m.slab("white", -w / 2, w / 2, 0, h, -0.2, 0, bevel=0.03, color="#CFCABB")
    n = 6
    for i in range(1, n):  # sheet joints
        m.box("steel_dark", (0.03, h - 0.1, 0.006), (-w / 2 + w * i / n, h / 2, 0.002), bevel=0)
    for i in range(n * 4 + 1):
        for y in (0.14, h - 0.14):
            m.box("steel", (0.07, 0.07, 0.03), (-w / 2 + 0.15 + (w - 0.3) * i / (n * 4), y, 0.01), bevel=0)
    m.text("black", text, h * 0.44, (0, h * 0.3, 0.0), depth=0.06, track=0.07)
    m.box("red", (w * 0.86, 0.12, 0.02), (0, h * 0.17, 0.01), bevel=0)
    for i in range(5):  # picture lamps over the top edge
        x = -w / 2 + w * (i + 0.5) / 5
        m.rod("steel_dark", (x, h, -0.1), (x, h + 0.5, 1.1), 0.05, seg=6)
        m.box("steel_dark", (1.2, 0.14, 0.3), (x, h + 0.5, 1.15), rx(-30), bevel=0.02)
        m.box("lamp_warm", (1.1, 0.02, 0.2), (x, h + 0.42, 1.12), rx(-30), bevel=0)
    for x in (-w * 0.35, 0, w * 0.35):
        m.beam("white", (x, 0.4, -0.2), (x, 0.4, -1.4), 0.14, color=FRAME)
        m.beam("white", (x, h - 0.4, -0.2), (x, h - 0.4, -1.4), 0.14, color=FRAME)
    m.collide((w, h, 0.4), (0, h / 2, -0.1))
    return m


# ---------------------------------------------------------------- things inside
def goods(m, x0, x1, y, z, g, depth=0.35, hmax=0.4, fill=0.85):
    """A row of packets and tins standing on y."""
    x = x0
    while x < x1 - 0.12:
        s, t = 0.09 + 0.22 * g.random(), hmax * (0.35 + 0.65 * g.random())
        s = min(s, x1 - x)
        c = GOODS[g.integers(len(GOODS))]
        if g.random() < fill:
            if g.random() < 0.25:
                m.cyl("cloth", s * 0.45, t, (x + s / 2, y, z), seg=10, color=c)
            else:
                m.box("cloth", (s, t, depth * (0.6 + 0.4 * g.random())), (x + s / 2, y + t / 2, z), bevel=0.006, color=c)
        x += s + 0.02


def shelf(m, seed, w=2.0):
    """Stock shelf 2 m wide and 2.1 m high with its back at z=0, looking to +Z."""
    g = np.random.default_rng(seed)
    for x in (-w / 2 + 0.03, w / 2 - 0.03):
        for z in (0.04, 0.42):
            m.box("steel_dark", (0.05, 2.1, 0.04), (x, 1.05, z), bevel=0)
    for y in (0.15, 0.62, 1.08, 1.54):
        m.box("timber_pale", (w, 0.03, 0.44), (0, y, 0.23), bevel=0.004)
        goods(m, -w / 2 + 0.07, w / 2 - 0.05, y + 0.015, 0.24, g, hmax=0.4)
        m.box("paint_white", (w - 0.2, 0.05, 0.006), (0, y - 0.005, 0.453), bevel=0)
    m.collide((w, 2.1, 0.46), (0, 1.05, 0.23))


for _i in range(3):
    shelf(KIT.add(f"sk_shelf_{'abc'[_i]}", Mesh(), 25), 60 + _i)


@piece(far=25)
def sk_counter(m):
    """Counter 2.4 m, customer side to +Z, till at one end."""
    m.box("timber", (2.4, 0.98, 0.6), (0, 0.49, 0), bevel=0.01)
    for i in range(6):
        m.box("timber_dark", (0.37, 0.8, 0.02), (-1.0 + 0.4 * i, 0.5, 0.305), bevel=0.008)
    m.box("steel", (2.5, 0.04, 0.72), (0, 1.0, 0), bevel=0.012)
    m.box("steel_dark", (0.42, 0.3, 0.03), (0.8, 1.2, -0.1), rx(15), bevel=0.01)
    m.box("screen_lit", (0.37, 0.25, 0.008), (0.8, 1.2, -0.12), rx(15), bevel=0)
    m.cyl("cloth", 0.05, 0.1, (-0.9, 1.02, 0.12), seg=12, color="#8E3B2C")
    m.box("cloth", (0.3, 0.03, 0.22), (-0.35, 1.035, 0.05), ry(12), bevel=0.004, color="#D9D2C0")
    m.collide((2.5, 1.02, 0.7), (0, 0.51, 0))


@piece(far=25)
def sk_boxmap(m):
    """Fen's map of the stack: a pinboard 3.4 x 1.7 m with a card for each box. Bottom at y=0, back at z=0."""
    g = np.random.default_rng(9)
    m.box("timber_dark", (3.5, 1.8, 0.05), (0, 0.9, 0.025), bevel=0.01)
    m.box("cloth", (3.36, 1.66, 0.01), (0, 0.9, 0.052), bevel=0, color="#A98A62")
    for t in range(3):
        for i in range(2):
            for j in range(12):
                if g.random() < 0.9:
                    c = list(PAINT.values())[g.integers(8)]
                    m.box("cloth", (0.44, 0.09, 0.006), (-1.33 + 1.1 * t + 0.47 * i, 0.22 + 0.112 * j, 0.06), rz(3 * g.random() - 1.5),
                          bevel=0, color=c)
        m.text("black", "ABC"[t], 0.09, (-1.1 + 1.1 * t, 1.6, 0.058), depth=0.002)
    for _ in range(7):
        m.box("paint_white", (0.12, 0.12, 0.006), (3 * g.random() - 1.5, 0.3 + 1.2 * g.random(), 0.066), rz(20 * g.random() - 10), bevel=0)
    m.tube("red", [(-1.3, 0.5, 0.075), (-0.2, 1.1, 0.075), (1.0, 0.8, 0.075)], 0.004, 4)


@piece(far=25)
def sk_jobboard(m):
    """Job board 2.6 m: a lit screen between two panels of paper slips. Back at z=0, bottom at y=0."""
    g = np.random.default_rng(12)
    m.box("steel_dark", (2.7, 1.5, 0.08), (0, 0.75, 0.04), bevel=0.02)
    m.box("screen_lit", (1.2, 0.95, 0.01), (0, 0.68, 0.085), bevel=0)
    for j in range(5):
        m.box("black", (0.55 + 0.4 * g.random(), 0.05, 0.004), (-0.05, 1.02 - 0.17 * j, 0.092), bevel=0)
    for s in (-1, 1):
        for i in range(3):
            for j in range(4):
                if g.random() < 0.8:
                    m.box("cloth", (0.17, 0.21, 0.006), (s * 0.99 + 0.2 * (i - 1), 0.28 + 0.26 * j, 0.084), rz(8 * g.random() - 4),
                          bevel=0, color=["#D9D2C0", "#C9A25A", "#D9D2C0", "#B9C3BC"][g.integers(4)])
    m.box("red", (2.7, 0.26, 0.1), (0, 1.5, 0.05), bevel=0.015)
    m.text("paint_white", "WORK", 0.15, (0, 1.425, 0.1), depth=0.006, track=0.12)


@piece(far=25)
def sk_bunk(m):
    """Fold-down bed 2.0 x 0.95 m with its long back at z=0, drawers below and a shelf above."""
    m.box("timber", (2.05, 0.42, 0.95), (0, 0.21, 0.475), bevel=0.01)
    for i in range(3):
        m.box("timber_pale", (0.62, 0.3, 0.02), (-0.66 + 0.66 * i, 0.21, 0.955), bevel=0.008)
        m.box("steel_dark", (0.16, 0.02, 0.03), (-0.66 + 0.66 * i, 0.27, 0.975), bevel=0)
    m.box("linen", (1.98, 0.16, 0.88), (0, 0.5, 0.48), bevel=0.05)
    m.box("blanket_blue", (1.35, 0.05, 0.92), (0.3, 0.585, 0.49), bevel=0.02)
    m.box("blanket_blue", (1.35, 0.2, 0.03), (0.3, 0.5, 0.945), bevel=0.012)
    m.box("linen", (0.42, 0.13, 0.62), (-0.74, 0.62, 0.48), rz(6), bevel=0.05, color=1.0)
    m.box("timber_pale", (2.0, 0.03, 0.24), (0, 1.62, 0.12), bevel=0.005)
    goods(m, -0.95, 0.4, 1.635, 0.12, np.random.default_rng(2), 0.18, 0.26, 0.75)
    m.box("steel_dark", (0.1, 0.1, 0.12), (-0.8, 1.2, 0.06), bevel=0.01)
    m.box("lamp_warm", (0.08, 0.02, 0.09), (-0.8, 1.145, 0.07), bevel=0)
    m.collide((2.05, 0.6, 0.95), (0, 0.3, 0.475))


@piece(far=25)
def sk_kitchenette(m):
    """Sink, one ring and a fridge, 1.8 m, back at z=0."""
    m.box("white_panel", (1.8, 0.86, 0.55), (0, 0.43, 0.275), bevel=0.01, color=0.85)
    m.box("steel", (1.84, 0.04, 0.6), (0, 0.88, 0.29), bevel=0.008)
    m.box("steel_dark", (0.5, 0.012, 0.36), (-0.55, 0.901, 0.3), bevel=0)
    m.tube("steel_bright", smooth_path([(-0.55, 0.9, 0.08), (-0.55, 1.15, 0.08), (-0.55, 1.2, 0.18), (-0.55, 1.1, 0.24)], 5), 0.014, 6)
    m.cyl("black", 0.12, 0.02, (0.3, 0.9, 0.3), seg=16)
    m.lathe("steel_bright", [(0.09, 0.92), (0.12, 0.94), (0.12, 1.05), (0.03, 1.09), (0, 1.09)], (0.3, 0, 0.3), seg=16)
    for x in (-0.6, 0, 0.6):
        m.box("white_panel", (0.56, 0.7, 0.02), (x, 0.45, 0.56), bevel=0.01, color=0.7)
        m.box("steel_dark", (0.14, 0.02, 0.03), (x, 0.74, 0.58), bevel=0)
    m.box("white_panel", (1.8, 0.5, 0.32), (0, 1.85, 0.16), bevel=0.01, color=0.8)
    m.collide((1.84, 0.95, 0.6), (0, 0.47, 0.3))


@piece(far=25)
def sk_table(m):
    m.box("timber_pale", (0.8, 0.035, 0.8), (0, 0.74, 0), bevel=0.01)
    m.cyl("steel_dark", 0.04, 0.72, seg=10)
    m.cyl("steel_dark", 0.26, 0.03, seg=16)
    m.lathe("cloth", [(0.04, 0.758), (0.1, 0.8), (0.12, 0.84), (0.11, 0.84), (0, 0.79)], (0.16, 0, 0.1), seg=14, color="#D9D2C0")
    m.cyl("cloth", 0.035, 0.14, (-0.2, 0.757, -0.14), seg=10, color="#8E3B2C")
    m.collide((0.7, 0.76, 0.7), (0, 0.38, 0))


@piece(far=25)
def sk_stool(m):
    m.cyl("red", 0.17, 0.05, (0, 0.45, 0), seg=16, bevel=0.015)
    m.cyl("steel_dark", 0.03, 0.45, seg=8)
    m.cyl("steel_dark", 0.17, 0.025, seg=14)
    m.collide((0.3, 0.5, 0.3), (0, 0.25, 0))


@piece(far=25)
def sk_noodle_bar(m):
    """Cook's bar 4.4 m, customers on +Z: steam pots, bowls, a menu board and a lamp rail overhead."""
    m.box("red", (4.4, 1.0, 0.12), (0, 0.5, 0.5), bevel=0.01)
    m.box("timber", (4.5, 0.05, 0.46), (0, 1.03, 0.55), bevel=0.012)
    m.box("steel", (4.4, 0.04, 0.6), (0, 0.9, 0.1), bevel=0)
    m.box("steel_dark", (4.4, 0.85, 0.5), (0, 0.45, 0.1), bevel=0)
    for x, r in ((-1.5, 0.26), (-0.8, 0.22), (0.1, 0.26)):
        m.lathe("steel_bright", [(r, 0.92), (r, 1.25), (r + 0.02, 1.27), (r - 0.02, 1.27), (r - 0.02, 1.2), (0, 1.2)], (x, 0, 0.08), seg=20)
    for i in range(5):
        m.lathe("cloth", [(0.05, 1.055), (0.1, 1.09), (0.11, 1.12), (0.1, 1.12), (0, 1.08)], (0.9 + 0.27 * i, 0, 0.5), seg=12, color=GOODS[i])
    for k in range(4):
        m.lathe("cloth", [(0.05, 0.92 + 0.05 * k), (0.11, 0.98 + 0.05 * k), (0.1, 0.98 + 0.05 * k)], (1.7, 0, 0.05), seg=12, color="#D9D2C0")
    m.rod("steel_dark", (-2.1, 2.35, 0.5), (2.1, 2.35, 0.5), 0.02, seg=6)
    for i in range(5):
        x = -1.8 + 0.9 * i
        m.rod("black", (x, 2.35, 0.5), (x, 2.12, 0.5), 0.006, seg=4)
        m.lathe("red", [(0.17, 1.98), (0.05, 2.12), (0.0, 2.13)], (x, 0, 0.5), seg=14)
        m.sphere("lamp_warm", 0.045, (x, 2.0, 0.5), seg=8, rings=5)
    m.collide((4.5, 1.05, 0.95), (0, 0.52, 0.3))


@piece(far=25)
def sk_washer(m):
    m.box("white_panel", (0.7, 0.95, 0.68), (0, 0.475, 0.34), bevel=0.02)
    m.lathe("steel_bright", [(0.24, 0), (0.24, 0.05), (0.19, 0.06)], (0, 0.48, 0.68), rx(90), seg=20)
    m.lathe("glass_dark", [(0.19, 0.03), (0, 0.05)], (0, 0.48, 0.68), rx(90), seg=20)
    m.box("steel_dark", (0.6, 0.1, 0.01), (0, 0.85, 0.685), bevel=0)
    m.box("lamp_green", (0.03, 0.03, 0.01), (0.22, 0.85, 0.692), bevel=0)
    m.collide((0.7, 0.95, 0.7), (0, 0.475, 0.34))


@piece(far=25)
def sk_tub(m):
    """Oil drum cut down for a plant."""
    m.lathe("blue_grey", [(0.28, 0), (0.3, 0.02), (0.3, 0.45), (0.27, 0.45), (0.27, 0.4), (0, 0.4)], seg=18)
    g = np.random.default_rng(7)
    for _ in range(26):
        a, t, L = 360 * g.random(), 15 + 45 * g.random(), 0.5 + 0.6 * g.random()
        q = ry(a) @ rx(t)
        w = 0.05 + 0.05 * g.random()
        m.sheet("foliage", lambda u, v: q @ np.array([(v - 0.5) * w * 2 * math.sin(math.pi * min(u + 0.1, 1)), L * u, 0.35 * L * u * u]) + [0, 0.4, 0],
                4, 1, color=0.6 + 0.4 * g.random(), both=False)
    m.collide((0.56, 0.45, 0.56), (0, 0.22, 0))


@piece(far=25)
def sk_washing(m):
    """Line of washing along X, 4 m between hooks at y=0, hanging down."""
    g = np.random.default_rng(14)
    c = catenary((-2, 0, 0), (2, 0, 0), 0.15, 12)
    m.tube("black", c, 0.006, 4)
    x = -1.8
    while x < 1.5:
        w, h = 0.3 + 0.35 * g.random(), 0.45 + 0.5 * g.random()
        y = -0.15 * (1 - (x / 2) ** 2)
        s = 0.05 * g.random()
        m.sheet("cloth", lambda u, v, x=x, w=w, h=h, y=y, s=s: (x + w * u, y - h * v, (0.03 + s * v) * math.sin(9 * u + 2 * v)), 5, 3,
                color=GOODS[g.integers(8)], both=False)
        x += w + 0.08


@piece(far=25)
def sk_tube_lamp(m):
    """Work lamp under a walkway, 1.5 m along X, hanging from y=0."""
    m.box("steel_dark", (1.6, 0.06, 0.16), (0, -0.03, 0), bevel=0)
    m.box("lamp_warm", (1.5, 0.03, 0.09), (0, -0.075, 0), bevel=0)


@piece(far=25)
def sk_bulbs_8(m):
    """String of eight bare bulbs over 8 m along X, hung from y=0."""
    c = catenary((-4, 0, 0), (4, 0, 0), 0.5, 16)
    m.tube("black", c, 0.01, 4)
    for i in range(1, 16, 2):
        m.cyl("black", 0.03, 0.09, c[i] - [0, 0.09, 0], seg=6)
        m.sphere("lamp_warm", 0.055, c[i] - [0, 0.13, 0], seg=8, rings=5)


@piece(far=25)
def sk_vending(m):
    m.box("teal", (0.95, 1.95, 0.75), (0, 0.975, 0.375), bevel=0.03)
    m.box("window_warm", (0.6, 1.3, 0.01), (-0.12, 1.15, 0.752), bevel=0)
    g = np.random.default_rng(3)
    for j in range(5):
        goods(m, -0.4, 0.17, 0.56 + 0.25 * j, 0.77, g, 0.03, 0.18, 0.9)
        m.box("steel_dark", (0.62, 0.02, 0.05), (-0.12, 0.55 + 0.25 * j, 0.77), bevel=0)
    m.box("steel_dark", (0.16, 0.4, 0.02), (0.33, 1.25, 0.755), bevel=0.005)
    m.box("lamp_green", (0.08, 0.04, 0.01), (0.33, 1.35, 0.77), bevel=0)
    m.collide((0.95, 1.95, 0.78), (0, 0.975, 0.39))


@piece()
def sk_fuel_post(m):
    """Fuel pump for ships: two hoses on a reel, screen to +Z."""
    m.box("yellow", (1.2, 1.5, 0.7), (0, 0.85, 0), bevel=0.04)
    m.box("steel_dark", (1.4, 0.12, 0.9), (0, 0.06, 0), bevel=0.02)
    m.box("steel_dark", (0.6, 0.4, 0.04), (0, 1.3, 0.35), bevel=0.01)
    m.box("screen_lit", (0.52, 0.32, 0.01), (0, 1.3, 0.375), bevel=0)
    m.text("black", "FUEL", 0.2, (0, 0.72, 0.352), depth=0.004)
    for s in (-1, 1):
        for r in (0.42, 0.36, 0.3):
            m.lathe("rubber", [(r - 0.03, -0.05), (r + 0.03, -0.05), (r + 0.03, 0.05), (r - 0.03, 0.05), (r - 0.03, -0.05)],
                    (s * 0.68, 0.85, 0), rz(90), seg=20)
        m.tube("rubber", smooth_path([(s * 0.7, 0.45, 0.1), (s * 0.95, 0.06, 0.4), (s * 1.3, 0.05, 1.0), (s * 1.0, 0.05, 1.5)], 6), 0.045, 7)
    m.collide((1.5, 1.6, 0.9), (0, 0.8, 0))


def level_sign(m, now, was):
    """Level number on a painted plate, 1.5 x 0.9 m, bottom at y=0. The last number is crossed out."""
    m.box("yellow", (1.5, 0.9, 0.03), (0, 0.45, 0.015), bevel=0.008)
    m.text("black", "LEVEL", 0.14, (-0.36, 0.66, 0.03), depth=0.003, track=0.05)
    m.text("black", str(now), 0.5, (-0.3, 0.1, 0.03), depth=0.004)
    m.text("black", str(was), 0.24, (0.42, 0.2, 0.03), depth=0.003)
    m.box("red", (0.5, 0.05, 0.004), (0.42, 0.32, 0.034), rz(24), bevel=0)
    return m


def shop_sign(m, text, w=4.6, h=0.55, paint="#33604F", ink="paint_white"):
    """Painted board, centred, bottom at y=0, back at z=0."""
    m.box("white", (w, h, 0.05), (0, h / 2, 0.025), bevel=0.01, color=paint)
    m.box("white", (w - 0.1, h - 0.1, 0.004), (0, h / 2, 0.052), bevel=0, color=np.asarray(_rgb(paint)) * 0.75)
    m.text(ink, text, h * 0.5, (0, h * 0.25, 0.054), depth=0.008, track=0.06)
    return m


def crane(m):
    """Roof crane standing on y=0. The boom reaches 18 m along +Z at y=7; its hook hangs at (0, 5.2, 15)."""
    r = lambda *v: np.array(v, float)
    for x in (-1, 1):
        for z in (-1, 1):
            m.beam("yellow", (x, 0, z), (x * 0.8, 6.4, z * 0.8), 0.2)
            m.beam("yellow", (x, 0.2, z), (x * 0.8, 6.2, -z * 0.8), 0.09)
            m.beam("yellow", (x, 0.2, z), (-x * 0.8, 6.2, z * 0.8), 0.09)
    m.box("steel_dark", (2.6, 0.3, 2.6), (0, 6.5, 0), bevel=0.05)
    for i in range(12):
        z = -6 + 2 * i
        for x in (-0.6, 0.6):
            m.beam("yellow", r(x, 6.9, z), r(0, 8.3, z + 1), 0.08)
            m.beam("yellow", r(0, 8.3, z + 1), r(x, 6.9, z + 2), 0.08)
        m.beam("yellow", r(-0.6, 6.9, z), r(0.6, 6.9, z + 2), 0.07)
    for x in (-0.6, 0.6):
        m.beam("yellow", (x, 6.9, -6), (x, 6.9, 18), 0.18)
    m.beam("yellow", (0, 8.3, -5), (0, 8.3, 17), 0.18)
    m.box("concrete", (2.0, 1.6, 2.2), (0, 6.4, -5.2), bevel=0.06)
    m.box("yellow", (1.5, 1.7, 1.8), (1.6, 7.6, 0.4), bevel=0.06)
    m.box("window_warm", (1.2, 0.8, 0.03), (1.6, 7.9, 1.31), bevel=0)
    m.box("steel_dark", (1.6, 0.5, 1.6), (0, 6.55, 15), bevel=0.05)
    m.sphere("lamp_red", 0.2, (0, 8.6, 17), seg=8, rings=5)
    m.collide((3, 9, 3), (0, 4.5, 0)).collide((1.6, 1.8, 24), (0, 7.6, 6))
    return m


# ---------------------------------------------------------------- outposts: farm, clinic and relay parts
def grow_bed(m, kind, seed):
    """Raised bed 4 x 1.2 m, long side along X."""
    g = np.random.default_rng(seed)
    m.box("timber_pale", (4, 0.55, 1.2), (0, 0.275, 0), bevel=0.01)
    m.box("cloth", (3.9, 0.04, 1.1), (0, 0.56, 0), bevel=0, color="#3E2D22")
    m.tube("black", [(-2, 0.62, 0.42), (2, 0.62, 0.42)], 0.018, 5)
    m.collide((4, 0.6, 1.2), (0, 0.3, 0))
    leaf = {"leaf": ["#7FA85A", "#5F8F4A", "#96B86A", "#7A4A52"], "vine": ["#5E8A44", "#4F7A3C"], "root": ["#6E9A4C", "#86A85C"]}[kind]

    def blade(at, yaw, tilt, w, h, c):
        r = ry(yaw) @ rx(tilt)
        q = np.array([(0, 0, 0), (-w / 2, h * 0.55, 0.0), (0, h, 0.05 * h), (w / 2, h * 0.55, 0.0)], float) @ r.T + at
        n = r @ np.array([0, 0.5, 1.0])
        m.add("foliage", q, [n / np.linalg.norm(n)] * 4, [(0, 0), (0, 1), (1, 1), (1, 0)], [(0, 2, 1), (0, 3, 2)], np.asarray(_rgb(c)) * 5)

    nx, nz = {"leaf": (11, 3), "vine": (7, 1), "root": (15, 4)}[kind]
    for i in range(nx):
        for j in range(nz):
            x, z = -1.85 + 3.7 * (i + 0.5) / nx + 0.05 * g.normal(), (0 if nz == 1 else -0.42 + 0.84 * j / (nz - 1)) + 0.03 * g.normal()
            c = leaf[(j + i // 4) % len(leaf)]
            if kind == "vine":
                m.rod("cloth", (x, 0.56, z), (x, 2.5, z), 0.008, seg=4, color="#D9D2C0")
                for k in range(44):
                    y = 0.62 + 1.8 * k / 44
                    s = 1.15 - 0.5 * k / 44
                    blade((x, y, z), 137.5 * k + 40 * g.random(), 60 + 70 * g.random(), 0.13 * s, 0.24 * s, c)
                for k in range(4):  # trusses of fruit hang close to the stem
                    y, a = 0.8 + 0.36 * k, 6.28 * g.random()
                    for q in range(3):
                        m.sphere("skin_fruit", 0.034, (x + 0.07 * math.cos(a + 0.7 * q), y - 0.06 * q, z + 0.07 * math.sin(a + 0.7 * q)), seg=7, rings=4,
                                 color=["#B5382A", "#C9772E", "#8FA04A"][(k + q // 2 + i) % 3])
            else:
                h = 0.3 if kind == "leaf" else 0.45
                for k in range(8 if kind == "leaf" else 4):
                    blade((x, 0.58, z), 45 * k + 30 * g.random(), 50 * g.random() + 10, 0.17 if kind == "leaf" else 0.06, h * (0.7 + 0.5 * g.random()), c)
    if kind == "vine":
        m.rod("steel", (-1.95, 2.5, 0), (1.95, 2.5, 0), 0.015)
        for x in (-1.95, 1.95):
            m.rod("steel", (x, 0.5, 0), (x, 2.5, 0), 0.02)


for _k, _s in (("leaf", 3), ("vine", 4), ("root", 5)):
    grow_bed(KIT.add(f"sk_bed_{_k}", Mesh(), 40), _k, _s)


@piece(far=30)
def sk_fish_tank(m):
    """Round fish tank 2.4 m across and 1.3 m high, with a lit rim."""
    m.lathe("teal", [(0, 0), (1.2, 0), (1.2, 1.28), (1.12, 1.28), (1.12, 1.1)], seg=28)
    m.cyl("glass_dark", 1.12, 0.01, (0, 1.12, 0), seg=28, color=1.0)
    m.lathe("lamp_cool", [(1.115, 1.2), (1.1, 1.2), (1.1, 1.23), (1.115, 1.23)], seg=28)
    g = np.random.default_rng(6)
    for _ in range(9):
        a, r = 6.28 * g.random(), 0.9 * g.random()
        m.box("skin_fruit", (0.22, 0.012, 0.06), (r * math.cos(a), 1.135, r * math.sin(a)), ry(360 * g.random()), bevel=0.004, color="#C9772E")
    m.tube("steel", smooth_path([(1.3, 0, 0), (1.3, 1.5, 0), (0.9, 1.6, 0), (0.7, 1.3, 0)], 5), 0.035, 7)
    m.collide((2.3, 1.3, 1.8), (0, 0.65, 0)).collide((1.8, 1.3, 2.3), (0, 0.65, 0))


@piece(far=30)
def sk_mushrooms(m):
    """Rack 2.4 x 0.6 m of mushroom logs on four shelves, back at z=0."""
    g = np.random.default_rng(8)
    for x in (-1.18, 1.18):
        for z in (0.04, 0.56):
            m.box("steel", (0.04, 2.1, 0.04), (x, 1.05, z), bevel=0)
    for y in (0.3, 0.8, 1.3, 1.8):
        m.box("timber_pale", (2.4, 0.03, 0.58), (0, y, 0.3), bevel=0)
        m.box("timber_dark", (2.2, 0.16, 0.36), (0, y + 0.095, 0.3), bevel=0.05)
        for _ in range(20):
            x, z, r = 2.1 * g.random() - 1.05, 0.2 + 0.2 * g.random(), 0.03 + 0.035 * g.random()
            m.lathe("skin_fruit", [(0.012, 0), (0.012, r), (r, r), (r * 0.7, 1.7 * r), (0, 2 * r)], (x, y + 0.17, z), seg=8,
                    color=["#D8C3A0", "#B98A5E", "#E2D6C2"][g.integers(3)])
    m.collide((2.4, 2.1, 0.6), (0, 1.05, 0.3))


@piece(far=30)
def sk_ward_bed(m):
    """Wheeled hospital bed, head at z=0, foot at z=2.05, with a monitor and a drip."""
    m.box("steel_bright", (0.9, 0.06, 2.0), (0, 0.5, 1.02), bevel=0.01)
    m.box("linen", (0.86, 0.16, 1.4), (0, 0.62, 1.32), bevel=0.05)
    m.box("linen", (0.86, 0.16, 0.7), (0, 0.76, 0.36), rx(28), bevel=0.05)
    m.box("cloth", (0.92, 0.06, 1.1), (0, 0.71, 1.45), bevel=0.02, color="#7FA39A")
    m.box("linen", (0.56, 0.12, 0.34), (0, 0.95, 0.25), rx(28), bevel=0.05)
    for z, h in ((0.03, 1.1), (2.04, 0.85)):
        m.box("white_panel", (0.94, h - 0.35, 0.05), (0, 0.35 + (h - 0.35) / 2, z), bevel=0.02)
    for x in (-0.4, 0.4):
        for z in (0.1, 1.95):
            m.rod("steel_bright", (x, 0.12, z), (x, 0.5, z), 0.02)
            m.rod("rubber", (x - 0.02, 0.07, z), (x + 0.02, 0.07, z), 0.07, seg=10, caps=True)
    m.rod("steel_bright", (0.62, 0, 0.2), (0.62, 1.9, 0.2), 0.014)
    m.box("glass", (0.12, 0.2, 0.05), (0.62, 1.72, 0.24), bevel=0.02)
    m.box("steel_dark", (0.4, 0.3, 0.08), (-0.45, 1.6, 0.06), bevel=0.02)
    m.box("screen", (0.34, 0.24, 0.01), (-0.45, 1.6, 0.105), bevel=0)
    for i, c in enumerate(("lamp_green", "lamp_amber")):
        m.tube(c, [(-0.6 + 0.03 * k, 1.64 - 0.09 * i + (0.05 if k % 4 == 2 else 0), 0.112) for k in range(11)], 0.003, 4)
    m.collide((0.95, 0.85, 2.1), (0, 0.425, 1.03))


@piece(far=30)
def sk_curtain(m):
    """Ward curtain 2.2 m along Z on a rail, half drawn."""
    m.rod("steel_bright", (0, 2.3, 0), (0, 2.3, 2.2), 0.014)
    m.sheet("cloth", lambda u, v: (0.05 * math.sin(38 * u), 0.35 + 1.92 * v, 0.03 + 1.3 * u), 48, 1, color="#8FB0A6")


@piece()
def sk_dish_4(m):
    """Dish 4 m across on a yoke, looking up 35 degrees to +Z. Base at y=0."""
    m.cyl("white", 0.35, 0.9, seg=16, bevel=0.03)
    for s in (-1, 1):
        m.box("white", (0.14, 0.95, 0.3), (s * 0.55, 1.2, -0.1), bevel=0.02)
    m.box("steel_dark", (1.24, 0.2, 0.4), (0, 0.85, 0), bevel=0.02)
    r, o = rx(55), np.array([0, 2.0, 0])
    m.lathe("white", [(0.0, 0.0), (0.7, 0.07), (1.35, 0.27), (2.0, 0.6), (2.03, 0.62), (2.0, 0.56), (1.35, 0.2), (0.4, -0.12), (0, -0.14)], o, r, seg=36)
    for k in range(3):
        a = 2 * math.pi * k / 3
        m.rod("steel_dark", o + r @ np.array([1.5 * math.cos(a), 0.34, 1.5 * math.sin(a)]), o + r @ np.array([0, 1.7, 0]), 0.03)
    m.cyl("orange", 0.14, 0.35, o + r @ np.array([0, 1.55, 0]), r, seg=12)
    m.collide((1.4, 2.2, 1.0), (0, 1.1, 0))


for _n, _m in KIT.pieces.items():
    fold(_m, () if _n == "sk_washing" else ("cloth", "timber_pale", "timber_dark", "steel") if _n.startswith("sk_box_") else
         ("cloth", "steel", "steel_bright") if _n.startswith(("sk_front_", "sk_shelf_", "sk_washer", "sk_end_")) else ("cloth",))
