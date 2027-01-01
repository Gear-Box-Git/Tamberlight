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

from ..kit.borrow import boots as work_boots
from ..kit.materials import MATERIALS
from ..kit.mesh import I3, _rgb, catenary, rx, ry, rz, smooth_path
from ..kit.place import Kit
from ..kit.screens import page
from . import props_stackhouse as Q
from .props_stackhouse import Mesh, T as P
from .station import crate, stairs

KIT = Kit("stackhouse_kit")
AGAINST = ("sk_shelf_", "sk_kitchenette", "sk_bunk", "sk_jobboard", "sk_boxmap", "sk_vending", "sk_washer", "sk_mushrooms", "sk_ward_bed", "sk_lock_panel")  # stand with their backs to a wall


def piece(name=None, far=0.0):
    """Decorator: the function fills a fresh, light Mesh."""
    def deco(fn):
        KIT.add(name or fn.__name__, m := Mesh(), far)
        fn(m)
        return fn
    return deco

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


def pane(m, x0, x1, y0, y1, lit, g=None, at=(0, 0, 0), rot=I3, bars=1, curtain=None, near=False, D=0.35):
    """Framed window on a wall at z=0. A lit one is a real recess 0.35 m deep: glass, a sill with someone's things on it, and a
    softly lit blind behind. `near` adds the things that only show from a few steps away."""
    q = Mesh()
    b = lambda mat, s, c, **k: q.box(mat, s, c, **{"bevel": 0, **k})
    w, h, cx, cy = x1 - x0, y1 - y0, (x0 + x1) / 2, (y0 + y1) / 2
    for s in (-1, 1):
        b("steel_dark", (0.07, h + 0.14, 0.13), (cx + s * (w / 2 + 0.035), cy, -0.005))
        b("steel_dark", (w, 0.07, 0.13), (cx, cy + s * (h / 2 + 0.035), -0.005))
    b("steel_dark", (w + 0.2, 0.025, 0.12), (cx, y0 - 0.0825, 0.05))  # drip sill
    for i in range(bars):
        b("steel_dark", (0.04, h, 0.05), (x0 + w * (i + 1) / (bars + 1), cy, 0.0))
    if near:
        for sx in (-1, 1):
            for sy in (-1, 0, 1):
                q.cyl("steel_satin", 0.011, 0.007, (cx + sx * (w / 2 + 0.035), cy + sy * h * 0.42, 0.06), rx(90), seg=6)
    if not lit:
        b("glass_dark", (w, h, 0.02), (cx, cy, -0.03))
        if curtain:
            for s in (-1, 1):
                cw = w * 0.22
                q.sheet("cloth", lambda u, v, s=s: (cx + s * (w / 2 - cw * u), y0 + h * v, -0.012 + 0.006 * math.sin(30 * u)), 12, 1, color=_rgb(curtain) * 0.35, both=False)
        m.merge(q, at, rot)
        return
    b("window_warm", (w, h, 0.01), (cx, cy, -D), skip="-x+x-y+y-z", color=0.42)
    if D < 0.2:  # a wall with a room right behind it: only the light and a curtain show
        for s in (-1, 1):
            b("cloth", (w * 0.2, h, 0.006), (cx + s * w * 0.4, cy, -D + 0.012), color=curtain or "#C9A25A")
        m.merge(q, at, rot)
        return
    for s in (-1, 1):
        b("timber_pale", (0.01, h, D - 0.068), (cx + s * (w / 2 + 0.005), cy, -D / 2 - 0.034), color=0.8)
        b("timber_pale", (w, 0.012, D - 0.068), (cx, cy + s * (h / 2 + 0.006), -D / 2 - 0.034), color=0.85)
    n = max(4, int(h / 0.07))
    for i in range(n if near else 0):  # slats of a blind in front of the light
        b("paint_white", (w - 0.02, 0.045, 0.003), (cx, y0 + h * (i + 0.5) / n, -D + 0.05), rot=rx(38), color=0.75)
    if near:
        b("glass_clear", (w, h, 0.004), (cx, cy, -0.02), skip="-x+x-y+y-z")
    if curtain:
        q.rod("steel", (x0, y1 - 0.05, -0.06), (x1, y1 - 0.05, -0.06), 0.008, seg=8)
        for s in (-1, 1):
            cw = w * 0.2
            q.sheet("cloth", lambda u, v, s=s: (cx + s * (w / 2 - cw * u * (1 - 0.35 * math.sin(math.pi * min(v * 1.4, 1)))), y1 - 0.045 - (h - 0.06) * v, -0.06 + 0.016 * math.sin(36 * u)),
                    24 if near else 10, 5 if near else 2, color=curtain)
    if g is not None:
        x, k = x0 + (0.24 * w if curtain else 0.12), int(g.integers(6))
        while x < x1 - (0.24 * w if curtain else 0.2):
            k += 1 + int(g.integers(2))
            o, c = (x + 0.08, y0, -0.17), GOODS[int(g.integers(8))]
            if not near:
                q.lathe("plastic", [(0, 0), (0.05, 0), (0.07, 0.1), (0.05, 0.16), (0, 0.16)], o, seg=8, color=_rgb(c) * 0.5)
            elif k % 6 == 0:
                P.plant(q, o, 0, s=0.8, seed=k, leaves=14)
            elif k % 6 == 1:
                P.mug(q, o, 200 * g.random(), c)
            elif k % 6 == 2:
                for i in range(4):
                    P.book(q, (o[0] - 0.06 + 0.036 * i, y0, -0.16), 0.032, 0.19 + 0.02 * (i % 3), 0.14, GOODS[(k + 3 * i) % 8])
            elif k % 6 == 3:
                Q.bottle(q, o, 0, c, h=0.22)
                Q.bottle(q, (o[0] + 0.08, y0, -0.2), 0, "#5F7F62", h=0.17)
            elif k % 6 == 4:
                P.kettle(q, (o[0] + 0.04, y0, o[2]), -20, c)
            else:
                P.jar(q, o, 0, "TEA", glass=False, glaze=c)
            x += 0.3 + 0.16 * g.random()
    m.merge(q, at, rot)


def box12(m, kind="plain", seed=1):
    """A whole 12 m box. kinds: plain, slim (lit strip), rooms (a row of windows), open (glazed, full of things)."""
    g = np.random.default_rng(seed)
    X, Z, B, T = 5.9, 1.95, -0.2, 3.5
    H = T - B
    m.slab("white", -X + 0.05, X - 0.05, T - 0.06, T - 0.01, -Z + 0.05, Z - 0.05, bevel=0, color=0.8)
    m.slab("steel_dark", -X + 0.05, X - 0.05, B + 0.01, B + 0.06, -Z + 0.05, Z - 0.05, bevel=0)
    for sx in (-1, 1):
        for sz in (-1, 1):
            m.box("white", (0.17, H, 0.17), (sx * (X - 0.085), (B + T) / 2, sz * (Z - 0.085)), bevel=0, color=0.86)
            for y in (B + 0.09, T - 0.09):
                m.box("steel_dark", (0.2, 0.19, 0.2), (sx * (X - 0.09), y, sz * (Z - 0.09)), bevel=0)
        for y in (B + 0.07, T - 0.07):
            m.box("white", (0.13, 0.14, 2 * Z - 0.3), (sx * (X - 0.065), y, 0), bevel=0, color=0.86)
    for sz in (-1, 1):
        for y in (B + 0.07, T - 0.07):
            m.box("white", (2 * X - 0.3, 0.14, 0.13), (0, y, sz * (Z - 0.065)), bevel=0, color=0.86)
    lo, h = B + 0.14, H - 0.28
    corr(m, 2 * X - 0.34, h, (0, lo, -Z + 0.03), ry(180))
    corr(m, 2 * Z - 0.34, h, (-X + 0.03, lo, 0), ry(-90))
    # the door end: two leaves, four bars, handles
    m.box("rubber", (0.05, h, 0.14), (X - 0.055, lo + h / 2, 0), bevel=0)  # the seal where the leaves meet
    for s in (-1, 1):
        corr(m, Z - 0.2, h, (X - 0.05, lo, s * (Z / 2 - 0.06)), ry(90), pitch=0.8, depth=0.03, color=0.94)
        for q in (0.35, 1.25):
            m.rod("steel", (X + 0.0, lo + 0.03, s * q), (X + 0.0, lo + h - 0.03, s * q), 0.022, seg=12)
            for y in (0.12, 0.8, 1.6, h - 0.12):  # guides
                m.box("steel_dark", (0.07, 0.05, 0.1), (X - 0.005, lo + y, s * q), bevel=0)
            for y in (0.02, h - 0.02):  # cams and keepers
                m.box("steel", (0.09, 0.05, 0.13), (X, lo + y, s * q), bevel=0)
            m.box("steel", (0.018, 0.035, 0.42), (X + 0.034, lo + 1.1, s * (q - 0.17)), bevel=0.004)
            m.box("steel_dark", (0.09, 0.09, 0.05), (X - 0.01, lo + 1.09, s * (q - 0.34)), bevel=0)
        for y in (0.3, 1.1, 2.0, h - 0.3):  # hinges
            m.rod("steel", (X + 0.01, lo + y - 0.07, s * (Z - 0.13)), (X + 0.01, lo + y + 0.07, s * (Z - 0.13)), 0.02, seg=5)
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
    number = {3: 223, 5: 305, 11: 562, 12: 604, 21: 839, 24: 286, 31: 453, 37: 698}.get(seed, 902)
    m.text("black", f"SH {number}", 0.2, (4.7, 2.92, f + 0.011), depth=0.004)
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
    pane(m, -2.9, -1.5, 1.2, 2.4, True, None, (0, 0, 0), bars=1, D=0.05)
    m.box("glass_dark", (1.4, 1.2, 0.02), (-2.2, 1.8, -0.07), bevel=0)
    m.slab("white", -4, 4, 3.6, 3.99, -0.1, 0.04, bevel=0, color=0.8)
    m.slab("steel_dark", 1.0, 2.4, 0.9, 2.1, 0, 0.5, bevel=0.04)  # air unit
    m.lathe("steel", [(0.42, 0.0), (0.42, 0.06), (0.36, 0.06)], (1.7, 1.5, 0.5), rx(90), seg=16)
    for i in range(5):
        m.box("steel", (0.8, 0.03, 0.03), (1.7, 1.26 + 0.12 * i, 0.52), bevel=0)
    m.rod("steel", (2.2, 2.1, 0.2), (2.2, 4.0, 0.2), 0.07, seg=8)


@piece()
def sk_end_8_glass(m):
    """Whole wall of old window panels, with the view behind it."""
    m.slab("white", -4, 4, 0, 0.35, -0.12, 0.04, bevel=0, color=0.8)
    m.slab("white", -4, 4, 3.55, 3.99, -0.12, 0.04, bevel=0, color=0.8)
    for i in range(6):
        x = -4 + 1.6 * i
        m.box("steel_dark", (0.12, 3.2, 0.16), (min(max(x, -3.94), 3.94), 1.95, -0.05), bevel=0)
    m.box("steel_dark", (8, 0.09, 0.14), (0, 2.45, -0.05), bevel=0)
    m.box("glass", (7.9, 3.2, 0.02), (0, 1.95, -0.05), bevel=0)
    m.collide((8, 4, 0.2), (0, 2, -0.1))


def front(m, kind, seed):
    """6 m of closed front seen from the atrium: `room` with a door and a window, or `shut` with a roller door."""
    g = np.random.default_rng(seed)
    i = seed % 4
    m.slab("white", -3, 3, 3.3, 3.75, -0.1, 0.05, bevel=0, color=0.8)
    for s in (-1, 1):
        m.box("white", (0.16, 3.3, 0.12), (s * 2.92, 1.65, 0), bevel=0, color=0.86)
    if kind == "shut":
        corr_wall(m, 5.7, 3.3, [(-2.3, 2.3, 0, 2.75)], both=False)
        m.slab("steel_dark", -2.3, 2.3, 0, 2.75, -0.1, -0.09, bevel=0)
        n = 24  # curved slats that hook into each other
        for k in range(n):
            y = 0.1 + 2.62 * k / n
            m.sheet("wall_panel", lambda u, v, y=y: (4.6 * (u - 0.5), y + 0.109 * v, -0.055 + 0.022 * math.sin(math.pi * v)), 1, 5, both=False)
            m.slab("steel_dark", -2.3, 2.3, y - 0.004, y + 0.004, -0.075, -0.052, bevel=0)
        for s in (-1, 1):
            m.box("steel_dark", (0.12, 2.85, 0.12), (s * 2.34, 1.42, 0.01), bevel=0.005)
            m.box("steel", (0.09, 0.035, 0.035), (s * 2.22, 0.16, -0.01), bevel=0.004)
            for y in (0.2, 1.0, 1.8, 2.6):
                m.cyl("steel", 0.013, 0.008, (s * 2.34, y, 0.07), rx(90), seg=6)
        m.box("steel_dark", (4.9, 0.36, 0.3), (0, 2.92, 0.1), bevel=0.03)
        for k in range(12):  # hazard bar along the bottom, with its rubber
            m.box("yellow" if k % 2 else "black", (4.6 / 12, 0.09, 0.05), (-2.3 + 4.6 * (k + 0.5) / 12, 0.065, -0.03), bevel=0)
        m.box("rubber", (4.6, 0.02, 0.04), (0, 0.01, -0.03), bevel=0)
        Q.handle(m, (0, 0.21, -0.035), 0.2, r=0.008, out=0.04)
        m.box("steel_bright", (0.05, 0.05, 0.02), (0.3, 0.2, -0.025), bevel=0.004)  # hasp and padlock
        m.tube("steel_bright", smooth_path([(0.285, 0.19, 0.0), (0.285, 0.215, 0.006), (0.315, 0.215, 0.006), (0.315, 0.19, 0.0)], 4), 0.004, 6)
        m.box("yellow", (0.05, 0.045, 0.02), (0.3, 0.17, 0.0), bevel=0.004)
        m.box("steel_dark", (0.14, 0.24, 0.06), (2.62, 1.3, 0.03), bevel=0.008)  # up, down, stop
        for k, c in enumerate(("green", "black", "red")):
            m.cyl(c, 0.022, 0.014, (2.62, 1.37 - 0.07 * k, 0.06), rx(90), seg=18)
        m.rod("steel", (2.62, 1.42, 0.03), (2.62, 3.32, 0.03), 0.012, seg=10)
        m.box("steel_bright", (0.36, 0.24, 0.02), (-2.66, 1.77, 0.004), bevel=0)
        m.text("black", "B 07", 0.16, (-2.66, 1.69, 0.0145), depth=0.0015)
        m.collide((6, 3.6, 0.2), (0, 1.8, -0.1))
        return
    corr_wall(m, 5.7, 3.3, [(-2.2, -1.2, 0, 2.15), (-0.4, 1.9, 1.05, 2.25)], both=False)
    c = [(0.62, 0.36, 0.26), (0.30, 0.42, 0.36), (0.34, 0.39, 0.47), (0.72, 0.62, 0.40)][i]
    for x in (-2.22, -1.18):  # frame, leaf, plates, hinges, lever, number, letter flap
        m.box("steel_dark", (0.08, 2.2, 0.13), (x, 1.1, -0.01), bevel=0.004)
    m.box("steel_dark", (1.12, 0.08, 0.13), (-1.7, 2.16, -0.01), bevel=0.004)
    m.box("black", (0.97, 2.13, 0.02), (-1.7, 1.065, -0.05), bevel=0)
    m.box("white_panel", (0.944, 2.1, 0.04), (-1.7, 1.066, -0.022), bevel=0.006, color=c)
    for y0, y1 in ((0.32, 0.98), (1.42, 1.96)):
        for a, b_, e, f in ((-2.02, -1.38, y0, y0 + 0.012), (-2.02, -1.38, y1 - 0.012, y1), (-2.02, -2.008, y0, y1), (-1.392, -1.38, y0, y1)):
            m.slab("white_panel", a, b_, e, f, -0.002, 0.004, bevel=0, color=np.array(c) * 0.7)
    m.box("steel_bright", (0.86, 0.2, 0.003), (-1.7, 0.14, -0.0005), bevel=0, color=0.8)
    for y in (0.3, 1.1, 1.9):
        m.rod("steel_bright", (-2.175, y - 0.05, 0.004), (-2.175, y + 0.05, 0.004), 0.009, seg=10, caps=True)
    Q.lever(m, (-1.3, 1.02, -0.002), I3, -1)
    m.box("steel_bright", (0.26, 0.055, 0.006), (-1.7, 1.16, 0.0), bevel=0.002)
    m.box("black", (0.2, 0.006, 0.002), (-1.7, 1.175, 0.0035), bevel=0)
    m.lathe("steel_bright", [(0.016, 0), (0.014, 0.006), (0.007, 0.007)], (-1.7, 1.56, -0.002), rx(90), seg=16)
    m.cyl("black", 0.007, 0.001, (-1.7, 1.56, 0.0035), rx(90), seg=12)
    m.text("steel_bright", ("104", "117", "122", "131")[i], 0.084, (-1.7, 1.68, -0.002), depth=0.006)
    m.box("rubber", (0.96, 0.012, 0.1), (-1.7, 0.006, 0.0), bevel=0.003)
    m.box("steel_dark", (0.24, 0.12, 0.2), (-1.7, 2.42, 0.08), bevel=0.02)
    m.box("lamp_warm", (0.18, 0.012, 0.12), (-1.7, 2.357, 0.1), bevel=0, color=0.6)
    m.rod("steel", (-1.7, 2.47, 0.03), (-1.7, 3.32, 0.03), 0.011, seg=10)
    pane(m, -0.4, 1.9, 1.05, 2.25, i != 3, g, bars=2, curtain=GOODS[seed % len(GOODS)], near=True)
    # what lives by the door: a mat, boots, and a gas bottle strapped to the wall with its hose going in
    m.box("cloth", (0.8, 0.014, 0.42), (-1.7, 0.007, 0.3), bevel=0.004, color=("#5A4636", "#33604F", "#33496A", "#8E3B2C")[i])
    if i != 1:
        m.merge(work_boots(2), (-0.95 + 0.1 * i, 0, 0.2), ry(178))
    if i in (1, 2):
        P.tote(m, (-0.72, 0, 0.22), 4, (0.44, 0.26, 0.32), GOODS[seed % 7], "EMPTIES")
    Q.gas_bottle(m, (2.45, 0, 0.16), 0, "#4C5A66" if i % 2 else "#8E221A", 0.8, 0.115)
    m.box("steel_dark", (0.3, 0.03, 0.02), (2.45, 0.5, 0.012), bevel=0)
    a = np.linspace(0, math.pi, 9)
    m.tube("steel_dark", [(2.57, 0.5, 0.01)] + [(2.45 + 0.119 * math.cos(t), 0.5, 0.16 + 0.119 * math.sin(t)) for t in a] + [(2.33, 0.5, 0.01)], 0.006, 6)
    m.tube("rubber", smooth_path([(2.45, 0.715, 0.21), (2.45, 0.71, 0.27), (2.36, 0.62, 0.3), (2.24, 0.7, 0.2), (2.18, 0.85, 0.05), (2.18, 0.86, -0.05)], 5), 0.009, 8)
    m.cyl("steel", 0.03, 0.012, (2.18, 0.86, 0.0), rx(90), seg=18)
    m.collide((6, 3.6, 0.2), (0, 1.8, -0.1))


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
    for x in (-1.98, 0, 1.98):  # one under the joint, so nobody sees down through it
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
    """Lift gate 1.7 x 1.3 m that slides along its own length, with a plate to read and a grip on each side."""
    for y in (0.08, 0.7, 1.3):
        m.box("yellow", (1.7, 0.06, 0.04), (0, y, 0), bevel=0.004)
    for i in range(12):
        m.box("yellow", (0.025, 1.22, 0.025), (-0.83 + 0.151 * i, 0.69, 0), bevel=0)
    m.box("red", (0.56, 0.22, 0.05), (0, 0.98, 0), bevel=0.006)
    for s in (0, 180):
        m.text("paint_white", "SHUT THE GATE", 0.055, ry(s) @ np.array([0, 0.99, 0.025]), ry(s), depth=0.0015, track=0.02)
        m.text("paint_white", "LIFT", 0.045, ry(s) @ np.array([0, 0.905, 0.025]), ry(s), depth=0.0015, track=0.1)
        Q.handle(m, ry(s) @ np.array([0.62 if s == 0 else -0.62, 1.0, 0.012]), 0.22, ry(s) @ rz(90), r=0.009, out=0.045)
    for x in (-0.65, 0.65):
        m.rod("rubber", (x, 0.03, -0.012), (x, 0.03, 0.012), 0.03, seg=20, caps=True)
        m.box("steel_dark", (0.05, 0.06, 0.034), (x, 0.055, 0), bevel=0)
    m.collide((1.7, 1.35, 0.06), (0, 0.68, 0))


def lock_leaf(m, w=1.86, h=2.44):
    """Airlock door leaf, centred in x, standing on y=0: ribbed frame, port, seal. The room side (-z) has grab bars and a hand wheel;
    the other (+z) slides close along the wall, so everything on it is flush, no more than 65 mm from the middle."""
    port = (0, 1.76, 0.18)  # cut right through, with one thick pane in the middle
    m.holed("white_panel", -w / 2, w / 2, 0, h, -0.045, 0.045, port)
    m.cyl("glass", 0.185, 0.02, (0, 1.76, -0.01), rx(90), seg=40)
    for x in (-w / 2 + 0.009, w / 2 - 0.009):
        m.box("rubber", (0.026, h - 0.02, 0.104), (x, h / 2, 0), bevel=0.006)
    m.box("rubber", (w - 0.02, 0.024, 0.104), (0, h - 0.014, 0), bevel=0.006)
    for yaw in (0, 180):
        q = Mesh()
        for y0, y1 in ((0.2, 1.06), (1.16, 2.34)):  # raised panels between the ribs
            for e, z0, z1, k in ((0.12, 0.04, 0.056, 1.0), (0.2, 0.05, 0.062, 0.86)):
                box = (-w / 2 + e, w / 2 - e, y0 + e - 0.12, y1 - e + 0.12, z0, z1)
                if y0 > 1:
                    q.holed("orange", *box, port, color=k)
                else:
                    q.slab("orange", *box, bevel=0.007, color=k)
            for x in (-w / 2 + 0.155, w / 2 - 0.155):
                for y in (y0 + 0.04, (y0 + y1) / 2, y1 - 0.04):
                    q.cyl("steel", 0.013, 0.007, (x, y, 0.056), rx(90), seg=6)
        f = np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]], float)
        if not yaw:
            q.lathe("steel_dark", [(0.18, 0.062), (0.18, 0.0645), (0.256, 0.0645), (0.258, 0.062)][::-1], (0, 1.76, 0), f, seg=40, crease=50)
            for s in (-1, 1):  # sunk pulls
                q.box("steel_bright", (0.09, 0.42, 0.002), (s * (w / 2 - 0.27), 1.2, 0.063), bevel=0)
                q.box("black", (0.06, 0.38, 0.001), (s * (w / 2 - 0.27), 1.2, 0.0643), bevel=0)
            q.cyl("steel_bright", 0.05, 0.002, (-0.45, 1.3, 0.063), rx(90), seg=20)
            q.cyl("black", 0.016, 0.001, (-0.45, 1.3, 0.0643), rx(90), seg=6)
        else:
            q.lathe("steel_dark", [(0.18, 0.056), (0.18, 0.092), (0.25, 0.092), (0.258, 0.084), (0.258, 0.056)][::-1], (0, 1.76, 0), f, seg=40, crease=50)
            for k in range(8):
                a = math.pi * (k + 0.5) / 4
                q.cyl("steel", 0.011, 0.007, (0.216 * math.cos(a), 1.76 + 0.216 * math.sin(a), 0.092), rx(90), seg=6)
            a = np.linspace(0, 2 * math.pi, 29)  # wheel that opens it by hand
            q.tube("red", np.column_stack([-0.45 + 0.11 * np.cos(a), 1.3 + 0.11 * np.sin(a), 0 * a + 0.088]), 0.009, 8, caps=False)
            q.cyl("steel_dark", 0.026, 0.04, (-0.45, 1.3, 0.058), rx(90), seg=18)
            for k in range(3):
                t = 2.094 * k + 0.5
                q.rod("red", (-0.45, 1.3, 0.09), (-0.45 + 0.108 * math.cos(t), 1.3 + 0.108 * math.sin(t), 0.09), 0.007, seg=8)
            for s in (-1, 1):
                Q.handle(q, (s * (w / 2 - 0.27), 1.2, 0.05), 0.42, rz(90), "steel_bright", 0.04, 0.01)
        for k in range(10):
            q.box("yellow" if k % 2 else "black", ((w - 0.1) / 10, 0.1, 0.004), (-w / 2 + 0.05 + (w - 0.1) * (k + 0.5) / 10, 0.09, 0.0462), bevel=0)
        q.text("paint_white", "AIRLOCK", 0.084, (0, 0.6, 0.062), depth=0.0015, track=0.08)
        q.text("paint_white", "TURN WHEEL IF POWER FAILS" if yaw else "CRANK HERE IF POWER FAILS", 0.026, (0, 0.5, 0.062), depth=0.0012, track=0.03)
        m.merge(q, rot=ry(yaw))
    m.collide((w, h, 0.12), (0, h / 2, 0))
    return m


def room_leaf(m, color):
    """Sliding room door, 1.24 x 2.18 m, the same on both sides: a round-cornered light, a flush pull, a kick plate."""
    m.holed("white_panel", -0.62, 0.62, 0, 2.18, -0.025, 0.025, (-0.17, 0.17, 1.53, 1.87), color=color)
    m.box("glass", (0.36, 0.36, 0.01), (0, 1.7, 0), bevel=0)
    for yaw, s in ((0, 1), (180, -1)):
        q = Mesh()
        for a, b, c, d in ((-0.52, 0.52, 0.36, 0.372), (-0.52, 0.52, 2.05, 2.062), (-0.52, -0.508, 0.36, 2.062), (0.508, 0.52, 0.36, 2.062)):
            q.slab("white_panel", a, b, c, d, 0.024, 0.029, bevel=0, color=np.asarray(_rgb(color)) * 0.7)
        q.holed("steel_dark", -0.21, 0.21, 1.49, 1.91, 0.022, 0.034, (-0.168, 0.168, 1.532, 1.868))
        for x in (-0.19, 0.19):
            for y in (1.51, 1.89):
                q.cyl("steel", 0.007, 0.003, (x, y, 0.034), rx(90), seg=12)
        q.box("steel_bright", (0.08, 0.26, 0.005), (s * 0.465, 1.05, 0.0275), bevel=0.0015)
        q.box("black", (0.05, 0.19, 0.002), (s * 0.465, 1.06, 0.0302), bevel=0)
        q.box("steel_bright", (0.05, 0.012, 0.004), (s * 0.465, 0.97, 0.0312), bevel=0)
        q.box("steel_bright", (1.1, 0.24, 0.003), (0, 0.15, 0.0262), bevel=0, color=0.75)
        m.merge(q, rot=ry(yaw))
    m.collide((1.24, 2.18, 0.08), (0, 1.09, 0))
    return m


@piece(far=30)
def sk_lock_panel(m):
    """Airlock controls on a wall at z=0, 0.5 m wide, standing on the floor's level: gauge, lamps, buttons, a hand pump, a pipe up to 3.2 m."""
    m.box("steel_dark", (0.46, 0.7, 0.03), (0, 1.35, 0.015), bevel=0.004)
    m.box("plastic", (0.42, 0.66, 0.09), (0, 1.35, 0.07), bevel=0.012, color="#C9C5BA")
    q = rx(90)
    m.lathe("steel_clean", [(0, 0), (0.085, 0), (0.085, 0.02), (0.078, 0.026), (0.074, 0.018)], (0, 1.53, 0.115), q, seg=36, crease=50)
    m.cyl("paper", 0.076, 0.001, (0, 1.53, 0.128), q, seg=32, color="#ECE6D8")
    for k in range(9):
        a = math.radians(225 - 33.75 * k)
        m.box("plastic", (0.003, 0.014, 0.0006), (0.062 * math.cos(a), 1.53 + 0.062 * math.sin(a), 0.1295), rz(math.degrees(a) - 90), bevel=0, color="#8E221A" if k < 3 else Q.INK)
    m.box("plastic", (0.004, 0.062, 0.001), (0.018, 1.548, 0.1305), rz(-45), bevel=0, color="#8E221A")
    m.cyl("plastic", 0.008, 0.005, (0, 1.53, 0.129), q, seg=14, color=Q.INK)
    m.text("plastic", "PRESSURE", 0.014, (0, 1.495, 0.1292), depth=0.0005, color=Q.INK)
    for x, lamp, word in ((-0.12, "lamp_green", "AIR"), (0.12, "lamp_red", "VACUUM")):
        m.lathe("steel_clean", [(0.024, 0), (0.024, 0.008), (0.018, 0.01)], (x, 1.36, 0.115), q, seg=22)
        m.sphere(lamp, 0.018, (x, 1.36, 0.122), seg=16, rings=8, color=0.5 if lamp == "lamp_green" else 0.06)
        m.text("plastic", word, 0.02, (x, 1.31, 0.115), depth=0.0006, color=Q.INK)
    for x, c, word in ((-0.12, "#33604F", "FILL"), (0.12, "#8E221A", "EMPTY")):
        m.lathe("steel_clean", [(0, 0), (0.034, 0), (0.034, 0.01), (0.028, 0.012)], (x, 1.22, 0.115), q, seg=24)
        m.lathe("plastic", [(0.027, 0.008), (0.027, 0.022), (0.022, 0.026), (0, 0.027)], (x, 1.22, 0.115), q, seg=24, color=c)
        m.text("plastic", word, 0.02, (x, 1.155, 0.115), depth=0.0006, color=Q.INK)
    for x in (-0.18, 0.18):
        for y in (1.05, 1.65):
            m.cyl("steel_clean", 0.008, 0.004, (x, y, 0.114), q, seg=12)
    m.tube("plastic", [(-0.13, 1.67, 0.07), (-0.13, 3.2, 0.07)], 0.03, 16, color="#B5602F")
    m.tube("plastic", [(0.0, 1.67, 0.06), (0.0, 3.2, 0.06)], 0.014, 12, color="#4C5A66")
    for y in (2.0, 2.7):
        m.box("steel_satin", (0.24, 0.03, 0.045), (-0.07, y, 0.0225), bevel=0.003)
    m.tube("plastic", smooth_path([(0.1, 1.03, 0.07), (0.1, 0.8, 0.07), (0.1, 0.62, 0.05), (0.1, 0.55, 0.0)], 5), 0.03, 14, color="#B5602F")
    m.cyl("steel_satin", 0.05, 0.015, (0.1, 0.55, 0.0), q, seg=22)
    m.rod("steel_satin", (0.1, 0.85, 0.07), (0.1, 0.85, 0.13), 0.014, seg=14)  # stop cock
    m.box("plastic", (0.15, 0.024, 0.014), (0.14, 0.85, 0.135), bevel=0.005, color="#8E221A")


def rail(m, a, b, mat="yellow"):
    """Hand rail with wires between two floor points: posts on bolted feet, a kick board, a rail with closed ends."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    L = np.linalg.norm(b - a)
    n = max(1, round(L / 2))
    up = np.array([0, 1.0, 0])
    d = (b - a) / L
    q = np.column_stack([d, up, np.cross(d, up)])
    for i in range(n + 1):
        p = a + (b - a) * i / n
        m.rod(mat, p, p + up * 1.1, 0.024, seg=10)
        m.box(mat, (0.1, 0.012, 0.1), p + up * 0.006 + d * (0.03 if i == 0 else -0.03 if i == n else 0), q, bevel=0)
    for y in (0.2, 0.42, 0.64, 0.86):
        m.rod("steel_dark", a + up * y, b + up * y, 0.006, seg=5)
    m.rod(mat, a + up * 1.1, b + up * 1.1, 0.026, seg=12)
    for e in (a, b):
        m.sphere(mat, 0.026, e + up * 1.1, seg=10, rings=4)
    m.box(mat, (L, 0.1, 0.008), (a + b) / 2 + up * 0.07, q, bevel=0)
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
    """Drop pipes for a tower face, 16 m high, 0.3 m off the wall at z=0. Each turns into the wall at both ends through a collar."""
    for x, r, mat in ((-0.5, 0.14, "white_panel"), (0.0, 0.08, "steel"), (0.35, 0.11, "orange")):
        e = 0.14 if r < 0.1 else 0.22
        a = np.linspace(0, math.pi / 2, 6)
        low = [(x, e - e * math.sin(t), 0.3 - e + e * math.cos(t)) for t in a]
        path = [(x, 0, -0.4)] + low[::-1] + [(x, 16 - p[1], p[2]) for p in low] + [(x, 16, -0.4)]
        m.tube(mat, path, r, 14)
        for y in (0, 16):
            m.lathe("steel_dark", [(r, 0.03), (r + 0.07, 0.03), (r + 0.07, -0.3)][::-1], (x, y, 0), rx(90), seg=20)
        for i in range(5):
            m.rod("steel_dark", (x, 0.5 + 3.7 * i, 0.3), (x, 0.64 + 3.7 * i, 0.3), r + 0.03, seg=16, caps=True)
    for i in range(5):
        m.box("steel_dark", (1.3, 0.08, 0.6), (0, 0.57 + 3.7 * i, 0.0), bevel=0)


@piece()
def sk_air_unit(m):
    """Roof or wall plant, 2 x 1.4 x 1.4 m, standing on y=0: two fans under guards, louvres, a hatch, and feet that also bolt to a wall."""
    c = "white_panel"
    for x in (-0.8, 0.8):
        m.box("steel_dark", (0.1, 0.1, 1.4), (x, 0.05, 0), bevel=0)
    m.box(c, (2, 1.2, 1.4), (0, 0.7, 0), bevel=0.02)
    for x in (-0.988, 0, 0.988):
        m.box(c, (0.03, 1.204, 1.41), (x, 0.7, 0), bevel=0, color=0.86)
    for x in (-0.5, 0.5):
        m.lathe("steel_dark", [(0.4, 1.3), (0.43, 1.3), (0.43, 1.42), (0.38, 1.42), (0.37, 1.302), (0, 1.302)], (x, 0, 0), seg=30)
        m.cyl("steel_dark", 0.08, 0.07, (x, 1.3, 0), seg=16)
        for k in range(5):
            m.box("steel", (0.29, 0.006, 0.12), np.array([x, 1.345, 0]) + ry(72 * k) @ np.array([0.21, 0, 0]), ry(72 * k) @ rx(22), bevel=0)
        for r in (0.14, 0.26):
            m.lathe("steel", [(r, 1.412), (r + 0.006, 1.418), (r, 1.424), (r - 0.006, 1.418), (r, 1.412)], (x, 0, 0), seg=24, crease=80)
        for k in range(3):
            m.box("steel", (0.8, 0.008, 0.01), (x, 1.418, 0), ry(60 * k), bevel=0)
    m.box("black", (1.12, 0.92, 0.004), (-0.36, 0.72, 0.701), bevel=0)
    for i in range(11):
        m.box("steel_dark", (1.12, 0.075, 0.008), (-0.36, 0.3 + 0.084 * i, 0.718), rx(-35), bevel=0)
    m.box("black", (0.62, 0.92, 0.002), (0.63, 0.72, 0.701), bevel=0)
    m.box(c, (0.6, 0.9, 0.016), (0.63, 0.72, 0.707), bevel=0.004)
    for y in (0.4, 1.04):
        m.cyl("steel", 0.02, 0.012, (0.86, y, 0.715), rx(90), seg=16)
        m.box("black", (0.028, 0.005, 0.001), (0.86, y, 0.7275), bevel=0)
    m.box("yellow", (0.16, 0.14, 0.002), (0.63, 0.95, 0.716), bevel=0)
    m.prism("black", [(-0.012, 0.05), (0.022, 0.05), (0.004, 0.008), (0.024, 0.008), (-0.014, -0.05), (0.0, -0.005), (-0.022, -0.005)], 0.001, (0.63, 0.95, 0.7172), rx(90))
    m.tube(c, smooth_path([(-0.7, 0.3, -0.69), (-0.7, 0.3, -0.78), (-0.7, 0.2, -0.82), (-0.7, -0.1, -0.82)], 5), 0.05, 12)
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
    """Pad deck tile 4 x 4 m, walking surface at y=0, with a tie-down ring in a cup at its middle."""
    m.box("steel_dark", (4, 0.22, 4), (0, -0.14, 0), skip="-x+x-z+z", solid=False)
    for i in range(2):
        for j in range(2):
            m.box("wall_panel_dark", (1.985, 0.05, 1.985), (-1 + 2 * i, -0.025, -1 + 2 * j), bevel=0.008, color=0.62 + 0.08 * ((i + j) % 2))
    m.lathe("steel_dark", [(0.15, 0.0), (0.146, 0.004), (0.12, 0.004), (0.11, 0.0015), (0, 0.0015)][::1], seg=24, color=0.7)
    m.cyl("black", 0.11, 0.001, (0, 0.0012, 0), seg=20)
    a = np.linspace(0, 2 * math.pi, 17)
    m.tube("steel", np.column_stack([0.07 * np.cos(a), 0 * a + 0.006, 0.07 * np.sin(a)]), 0.009, 6, caps=False)
    m.box("steel", (0.05, 0.014, 0.05), (0, 0.007, 0.07), bevel=0.004)
    m.box("steel_dark", (0.2, 0.7, 4), (0, -0.6, 0), bevel=0)
    m.collide((4, 0.3, 4), (0, -0.15, 0))


@piece()
def sk_pad_lamp(m):
    """Low edge lamp: cast body bolted down, a ribbed amber lens under a wire guard."""
    m.lathe("steel_dark", [(0, 0), (0.18, 0), (0.18, 0.014), (0.15, 0.02), (0.14, 0.1), (0.125, 0.115), (0.1, 0.12)], seg=28, crease=50)
    for k in range(6):
        a = 1.047 * k
        m.cyl("steel", 0.01, 0.008, (0.165 * math.cos(a), 0.014, 0.165 * math.sin(a)), seg=6)
    m.lathe("lamp_amber", [(0, 0.115), (0.098, 0.115), (0.1, 0.13), (0.094, 0.14), (0.096, 0.15), (0.086, 0.165), (0.06, 0.185), (0, 0.195)], seg=28, color=0.55, crease=70)
    for k in range(2):
        m.tube("steel_dark", [ry(90 * k) @ np.array([0.125 * math.cos(t), 0.115 + 0.105 * math.sin(t), 0]) for t in np.linspace(0, math.pi, 13)], 0.005, 6)


@piece()
def sk_floodlight(m):
    """Pole 7 m high with two lamps looking to +Z, a bolted foot, a fuse door and climbing pegs above reach."""
    m.box("steel_dark", (0.6, 0.03, 0.6), (0, 0.015, 0), bevel=0.004)
    Q.bolts(m, [(x, 0.03, z) for x in (-0.22, 0.22) for z in (-0.22, 0.22)], 0.028, 0.03)
    m.cyl("orange", 0.14, 7, r2=0.085, seg=24)
    for k in range(4):
        m.prism("orange", [(0.13, 0), (0.27, 0), (0.13, 0.28)], 0.012, (0, 0.03, 0), ry(90 * k + 45) @ Q.UPX)
    m.box("steel_dark", (0.12, 0.3, 0.02), (0, 0.9, 0.134), bevel=0.004)
    m.box("orange", (0.105, 0.285, 0.01), (0, 0.9, 0.146), bevel=0.003)
    m.cyl("steel", 0.012, 0.006, (0.03, 0.9, 0.151), rx(90), seg=12)
    for i in range(13):
        y, s = 2.6 + 0.3 * i, 1 if i % 2 else -1
        m.rod("steel", (s * 0.09, y, 0), (s * 0.25, y, 0), 0.011, seg=8, caps=True)
    m.box("steel_dark", (1.7, 0.09, 0.09), (0, 6.9, 0), bevel=0.004)
    q = rx(35)
    for x in (-0.55, 0.55):
        o = np.array([x, 6.95, 0.16])
        m.box("steel_dark", (0.66, 0.43, 0.13), o + q @ np.array([0, 0, 0.02]), q, bevel=0.015)
        for k in range(7):  # cooling fins
            m.box("steel_dark", (0.012, 0.36, 0.06), o + q @ np.array([-0.27 + 0.09 * k, 0, -0.07]), q, bevel=0)
        m.box("lamp_cool", (0.56, 0.33, 0.01), o + q @ np.array([0, 0, 0.083]), q, bevel=0, color=0.8)
        for a, b, e, f in ((-0.33, 0.33, 0.17, 0.215), (-0.33, 0.33, -0.215, -0.17), (-0.33, -0.285, -0.17, 0.17), (0.285, 0.33, -0.17, 0.17)):
            m.box("steel_dark", (b - a, f - e, 0.03), o + q @ np.array([(a + b) / 2, (e + f) / 2, 0.095]), q, bevel=0.004)
        for s in (-1, 1):
            m.beam("steel", (x + s * 0.345, 6.9, 0.0), (x + s * 0.345, 6.95, 0.18), 0.04, 0.012)
        m.box("steel", (0.7, 0.012, 0.05), (x, 6.945, 0.0), bevel=0)
    m.collide((0.3, 7, 0.3), (0, 3.5, 0))


def far_crate(s, mat):
    """A crate for places nobody can reach: a box, its corner posts and a strap."""
    m = Mesh().box(mat, (s, s, s), (0, s / 2, 0), bevel=0)
    for x in (-1, 1):
        for z in (-1, 1):
            m.box("steel_dark", (0.08 * s, s * 1.02, 0.08 * s), (x * s * 0.475, s / 2, z * s * 0.475), bevel=0)
    return m.box("steel", (s * 1.02, s * 1.02, 0.07 * s), (0, s / 2, 0), bevel=0)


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
        c = far_crate(1.25, ["green", "orange", "white", "teal", "blue_grey", "red"][g.integers(6)])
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
    m.rod("steel_dark", (26, 2.4, 0), (26, 2.9, 0), 0.06, seg=8)
    m.rod("steel_dark", (44, 0, 0), (50, 0, 0), 0.08, seg=8)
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
        m.beam("white", (x, 0.4, -0.2), (x, 0.4, -1.75), 0.14, color=FRAME)
        m.beam("white", (x, h - 0.4, -0.2), (x, h - 0.4, -1.75), 0.14, color=FRAME)
    m.collide((w, h, 0.4), (0, h / 2, -0.1))
    return m


# ---------------------------------------------------------------- things inside
def slats(m, mat, x0, x1, y0, y1, z, n, t=0.018, gap=0.006, **k):
    """Upright boards side by side with real gaps, their faces at z looking to +Z."""
    w = (x1 - x0) / n
    m.slab("black", x0 + 0.002, x1 - 0.002, y0 + 0.002, y1 - 0.002, z - t - 0.004, z - t + 0.002, bevel=0)
    for i in range(n):
        m.box(mat, (w - gap, y1 - y0, t), (x0 + w * (i + 0.5), (y0 + y1) / 2, z - t / 2), bevel=0.003, **k)


def drawer(m, x0, x1, y0, y1, z, mat="timber_pale", grip="steel_clean", **k):
    """A drawer or door front standing 18 mm proud of a dark gap, with a bar handle."""
    m.slab("black", x0 - 0.004, x1 + 0.004, y0 - 0.004, y1 + 0.004, z, z + 0.002, bevel=0)
    m.slab(mat, x0, x1, y0, y1, z + 0.002, z + 0.02, bevel=0.003, **k)
    if grip:
        Q.handle(m, ((x0 + x1) / 2, y1 - min(0.05, (y1 - y0) * 0.35), z + 0.02), min(0.16, (x1 - x0) * 0.4), mat=grip, out=0.026)


SHELF_Y = (0.15, 0.62, 1.08, 1.54)


def shelf(m, seed, w=2.0):
    """Stock shelf 2 m wide and 2.1 m high with its back at z=0, looking to +Z. a: groceries, b: hardware, c: house things."""
    look = "abc"[seed % 3]
    for x in (-w / 2 + 0.02, w / 2 - 0.02):
        for z in (0.02, 0.44):
            m.box("steel_dark", (0.036, 2.08, 0.036), (x, 1.06, z), bevel=0.002)
            m.box("steel_dark", (0.07, 0.008, 0.07), (x + (0.01 if x < 0 else -0.01), 0.004, z + (0.02 if z < 0.1 else -0.02)), bevel=0)
            for i in range(8):  # slots to move the shelves up and down
                m.box("black", (0.008, 0.022, 0.001), (x, 0.32 + 0.23 * i, z + 0.0184), bevel=0)
        for y in (0.4, 1.3):
            m.beam("steel_dark", (x, y, 0.03), (x, y + 0.45, 0.43), 0.02, 0.006)
        m.box("steel_dark", (0.03, 0.03, 0.4), (x, 2.08, 0.23), bevel=0)
    m.box("steel_dark", (w - 0.06, 0.03, 0.02), (0, 2.08, 0.02), bevel=0)
    m.beam("steel_dark", (-w / 2 + 0.03, 0.2, 0.006), (w / 2 - 0.03, 1.9, 0.006), 0.022, 0.005)
    m.beam("steel_dark", (w / 2 - 0.03, 0.2, 0.012), (-w / 2 + 0.03, 1.9, 0.012), 0.022, 0.005)
    for y in SHELF_Y:
        m.box("timber_pale", (w - 0.004, 0.024, 0.42), (0, y, 0.23), bevel=0.003)
        m.box("steel_dark", (w - 0.078, 0.034, 0.012), (0, y - 0.004, 0.45), bevel=0.002)
        for i in range(3):  # price cards in the edge strip
            x = -0.66 + 0.64 * i + 0.02 * ((i * 7 + int(y * 10)) % 3)
            m.box("paper", (0.075, 0.026, 0.001), (x, y - 0.004, 0.4565), bevel=0, color="#E9E0C9")
            m.text("plastic", f"{(3 * i + int(y * 13) + seed) % 9 + 1}.{'05' if i % 2 else '50'}", 0.016, (x, y - 0.012, 0.457), depth=0.0005, color=Q.INK)
    a, b = -w / 2 + 0.05, w / 2 - 0.05
    if look == "a":
        for k, y in enumerate(SHELF_Y[1:]):
            Q.stock(m, a, b, y + 0.012, 0.25, seed + 5 * k, hmax=0.36, kinds=("tin", "jar", "packet", "bottle"), gap=0.09)
        for i, (c, n) in enumerate((("#5F7F62", "ONIONS"), ("#8E3B2C", "FLOUR"), ("#4F6A74", "POTATO"))):
            P.tote(m, (-0.63 + 0.63 * i, 0.162, 0.24), 0, (0.52, 0.32, 0.36), c, n)
    elif look == "b":
        P.bins(m, (-0.55, 1.092, 0.27), 0, 5, 2, seed)
        P.tin(m, (0.0, 1.092, 0.3), 0, "#4C5A66", "GREASE", 0.055, 0.13)
        P.tin(m, (0.14, 1.092, 0.3), 0, "#8E3B2C", "PAINT", 0.055, 0.13)
        P.tote(m, (0.67, 1.092, 0.25), 0, (0.5, 0.24, 0.34), "#33496A", "TAPS")
        Q.stock(m, a, 0.1, 0.632, 0.25, seed, kinds=("carton",), gap=0.03)
        for i in range(3):  # coils of hose and cable
            c = ("#B0653A", "#26282A", "#2F5A5C")[i]
            t = np.linspace(0, 1, 60)
            m.tube("plastic", np.column_stack([0.3 + 0.25 * i + 0.1 * np.cos(25 * t), 0.6425 + 0.1 * t, 0.25 + 0.1 * np.sin(25 * t)]), 0.011, 6, color=c)
        for i, (c, n) in enumerate((("#4C5A66", "SEALS"), ("#B8923A", "CABLE"), ("#4C5A66", "VALVES"))):
            P.tote(m, (-0.63 + 0.63 * i, 0.162, 0.24), 0, (0.5, 0.26, 0.36), c, n)
        Q.stock(m, a, b, 1.552, 0.25, seed + 4, kinds=("carton", "tin"), gap=0.05)
    else:
        Q.stock(m, a, b, 1.092, 0.25, seed + 3, kinds=("bottle", "carton", "tin"), gap=0.05)
        for i in range(5):
            Q.folded(m, (-0.76 + 0.38 * i, 0.632, 0.25), 0, (0.33, 0.12 + 0.05 * (i % 3), 0.3), [GOODS[(i + 2) % 8], "#D9D2C0"], 4 + i % 3, i)
        for i, c in enumerate(("#4F7566", "#8E3B2C", "#4C5A66")):  # buckets
            m.lathe("plastic", [(0, 0), (0.105, 0), (0.11, 0.006), (0.145, 0.27), (0.152, 0.272), (0.152, 0.282), (0.14, 0.28), (0.105, 0.01), (0, 0.01)], (-0.7 + 0.36 * i, 0.162, 0.24), seg=24, color=c)
            m.tube("steel_clean", smooth_path([(-0.7 + 0.36 * i - 0.148, 0.42, 0.24), (-0.7 + 0.36 * i - 0.1, 0.37, 0.37), (-0.7 + 0.36 * i + 0.1, 0.37, 0.37), (-0.7 + 0.36 * i + 0.148, 0.42, 0.24)], 4), 0.003, 5)
        P.tote(m, (0.62, 0.162, 0.24), 0, (0.56, 0.3, 0.36), "#A98A62", "LAMPS")
        P.jar(m, (-0.85, 1.552, 0.3), 0, "PEGS", glass=False)
        P.kettle(m, (-0.55, 1.552, 0.25), -30, "#4F7566")
        for i in range(3):
            P.mug(m, (-0.22 + 0.12 * i, 1.552, 0.3 - 0.06 * (i % 2)), 40 * i, GOODS[i + 3])
        Q.stock(m, 0.2, b, 1.552, 0.25, seed + 9, kinds=("carton", "folded"), gap=0.04)
    m.collide((w, 2.1, 0.46), (0, 1.05, 0.23))


for _i in range(3):
    shelf(KIT.add(f"sk_shelf_{'abc'[_i]}", Mesh(), 25), 60 + _i)


@piece(far=25)
def sk_counter(m):
    """Counter 2.4 m: boarded front to +Z for customers; shelves, drawers and a till on the other side."""
    m.slab("black", -1.16, 1.16, 0, 0.1, -0.24, 0.25, bevel=0)
    slats(m, "timber_dark", -1.2, 1.2, 0.09, 0.96, 0.3, 14)
    for s in (-1, 1):
        m.slab("timber", *sorted((s * 1.2, s * 1.17)), 0.09, 0.98, -0.3, 0.278, bevel=0.003)
    for x in (-0.4, 0.4):
        m.slab("timber", x - 0.012, x + 0.012, 0.115, 0.98, -0.3, 0.278, bevel=0)
    m.slab("timber", -1.17, 1.17, 0.09, 0.115, -0.3, 0.278, bevel=0)
    m.slab("timber", -1.17, 0.388, 0.5, 0.522, -0.28, 0.278, bevel=0)
    m.box("steel_satin", (2.5, 0.036, 0.72), (0, 1.002, 0), bevel=0.008)
    m.box("steel_satin", (2.44, 0.03, 0.02), (0, 0.97, 0.345), bevel=0.003)
    r = ry(180)  # drawers under the till, on the clerk's side
    for i, (y0, y1) in enumerate(((0.72, 0.95), (0.44, 0.7), (0.125, 0.42))):
        q = Mesh()
        drawer(q, -1.16, -0.42, y0, y1, 0.28, "timber")
        m.merge(q, rot=r)
    P.tote(m, (-0.78, 0.115, -0.03), 180, (0.6, 0.3, 0.4), "#4C5A66", "RETURNS")
    P.carton(m, (0.0, 0.115, 0.0), 180, (0.4, 0.25, 0.34), "#A07A4E", "BAGS")
    Q.folded(m, (-0.95, 0.522, -0.05), 180, (0.34, 0.12, 0.28), ["#8C8377", "#33604F"], 5)
    P.tin(m, (-0.6, 0.522, -0.1), 180, "#4F6A74", "PENS")
    Q.gas_bottle(m, (0.2, 0.522, -0.02), 180, "#8E221A", 0.42, 0.055)
    Q.till(m, (0.8, 1.02, -0.12), 180)
    Q.card_reader(m, (0.42, 1.02, 0.16), 8)
    Q.bell(m, (-0.05, 1.02, 0.2))
    P.clipboard(m, (-0.5, 1.02, -0.05), 172, "stack_noodles")
    P.mug(m, (-0.95, 1.02, -0.18), 60, "#8E3B2C")
    m.lathe("enamel", [(0, 0), (0.034, 0), (0.036, 0.004), (0.036, 0.09), (0.033, 0.09), (0.032, 0.01), (0, 0.01)], (-0.76, 1.02, -0.2), seg=20, color="#33604F")
    for i in range(4):
        a = 1.6 * i
        m.rod("plastic", (-0.76 + 0.014 * math.cos(a), 1.035, -0.2 + 0.014 * math.sin(a)), (-0.76 + 0.03 * math.cos(a), 1.18, -0.2 + 0.03 * math.sin(a)), 0.0036, seg=7, caps=True, color=("#8E221A", "#26282A", "#33496A", "#B8923A")[i])
    m.collide((2.5, 1.02, 0.7), (0, 0.51, 0))


@piece(far=25)
def sk_boxmap(m):
    """Fen's map of the stack: a pinboard 3.5 x 1.8 m with a card for every box, in its tower and on its floor. Bottom at y=0, back at z=0."""
    g = np.random.default_rng(9)
    m.box("steel_dark", (3.46, 1.76, 0.03), (0, 0.9, 0.015), bevel=0)
    m.box("cloth", (3.4, 1.7, 0.01), (0, 0.9, 0.034), bevel=0, color="#A98A62")
    for s in (-1, 1):
        m.box("timber_dark", (3.5, 0.05, 0.055), (0, 0.9 + s * 0.875, 0.0275), bevel=0.006)
        m.box("timber_dark", (0.05, 1.7, 0.055), (s * 1.725, 0.9, 0.0275), bevel=0.006)
    for t in range(3):
        x0 = -1.1 + 1.1 * t
        m.text("plastic", "TOWER " + "ABC"[t], 0.07, (x0, 1.63, 0.039), depth=0.004, color=Q.INK, track=0.06)
        m.box("cloth", (1.03, 1.44, 0.004), (x0, 0.85, 0.04), bevel=0, color="#5E5A50", skip="-z")  # the tower, cut from felt
        for j in range(7):  # its floors, in red tape
            m.box("plastic", (1.03, 0.007, 0.002), (x0, 0.13 + 0.24 * j, 0.043), bevel=0, color=FRAME, skip="-z")
        m.box("plastic", (0.007, 1.44, 0.002), (x0, 0.85, 0.043), bevel=0, color=FRAME, skip="-z")
        for k in range(12):
            m.printed("stackhouse", f"box_{'abc'[t]}{k + 1}", (x0 - 0.255 + 0.51 * (k % 2), 0.245 + 0.24 * (k // 2), 0.0425), rz(3 * g.random() - 1.5), hold="two", curl=0.004, pins=k + t, scale=1.08)
    m.collide((3.5, 1.8, 0.05), (0, 0.9, 0.025))


@piece(far=25)
def sk_jobboard(m):
    """Job board 2.7 m: a screen between two pinboards of slips. Take the slip, take the job. Back at z=0, bottom at y=0."""
    g = np.random.default_rng(12)
    m.box("steel_dark", (2.7, 1.38, 0.05), (0, 0.69, 0.025), bevel=0.012)
    m.box("black", (1.3, 0.98, 0.03), (0, 0.7, 0.06), bevel=0.01)
    page(m, "stack_jobs", (1.2, 0.88), (0, 0.7, 0.0765))
    for i in range(4):
        m.cyl("steel_clean", 0.014, 0.012, (-0.18 + 0.12 * i, 0.12, 0.05), rx(90), seg=18)
    slips = ["stacker", "paint", "lift", "haul", "key", "night", "plumb", "teach", "rent", "moving", "fuel", "cook", "window", "med", "sorry", "crane", "poker", "per"]
    free = {(-1, 4), (-1, 11), (-1, 6), (1, 1), (1, 8), (1, 9)}  # taken: only the pin is left
    for s in (-1, 1):
        x0 = s * 0.99
        m.box("timber_pale", (0.62, 1.08, 0.014), (x0, 0.7, 0.056), bevel=0.003)
        for dx in (-0.295, 0.295):
            for dy in (-0.525, 0.525):
                m.cyl("steel_clean", 0.008, 0.004, (x0 + dx, 0.7 + dy, 0.063), rx(90), seg=12)
        for i in range(12):
            x, y = x0 + 0.193 * (i % 3 - 1), 1.09 - 0.258 * (i // 3)
            if (s, i) in free:
                m.cyl("plastic", 0.005, 0.009, (x + 0.02 * g.normal(), y + 0.09, 0.063), rx(90), seg=8, color=("#8E221A", "#33496A", "#B8923A")[i % 3])
            else:
                m.printed("stackhouse", "s_" + slips.pop(0), (x, y, 0.063), rz(5 * g.random() - 2.5), hold=("one", "two", "tape")[i % 3], curl=0.008 + 0.006 * g.random(), lean=1 - 2 * (i % 2), pins=i)
    m.box("plastic", (2.7, 0.24, 0.07), (0, 1.5, 0.035), bevel=0.012, color="#9A3B2C")
    m.text("plastic", "WORK", 0.14, (0, 1.43, 0.07), depth=0.006, track=0.12, color="#E4DDD2")
    m.collide((2.7, 1.6, 0.08), (0, 0.8, 0.04))


@piece(far=25)
def sk_bunk(m):
    """Built-in bed 2.05 x 0.95 m with its long back at z=0: drawers below, a boarded back with a shelf and a reading lamp."""
    X, D = 1.025, 0.95
    m.slab("black", -X + 0.03, X - 0.03, 0, 0.06, 0.02, D - 0.06, bevel=0)
    m.slab("timber", -X, X, 0.06, 0.4, 0, D - 0.022, bevel=0.004)
    for i in range(3):
        drawer(m, -1.005 + 0.673 * i, -1.005 + 0.673 * i + 0.663, 0.075, 0.33, D - 0.022, "timber_pale")
    m.slab("timber", -X, X, 0.335, 0.47, D - 0.022, D, bevel=0.005)  # board that keeps the mattress in
    for s in (-1, 1):
        m.slab("timber", *sorted((s * X, s * (X - 0.022))), 0.4, 0.62 if s > 0 else 0.86, 0, D - 0.022, bevel=0.004)
    m.box("cloth", (1.99, 0.16, 0.9), (0, 0.48, 0.468), bevel=0.03, color="#C9C0AF")
    P.pillow(m, (-0.76, 0.553, 0.47), 90, (0.62, 0.13, 0.4), color="#D9D2C0", dent=0.25)
    # blanket: over the mattress, down the front and tucked behind the board, with a turned-back top
    g = np.random.default_rng(3).random(6) * 6.28

    def spread(u, v):
        z = 0.03 + 1.0 * v
        x = -0.5 + 1.49 * u
        rip = 0.006 * math.sin(9 * x + g[0] + 2 * math.sin(4 * z)) + 0.005 * math.sin(14 * z + 5 * x + g[1]) + 0.008 * math.exp(-((x - 0.5 + 0.4 * z) / 0.08) ** 2)
        y = 0.572 + 0.012 * math.sin(math.pi * min(z / 0.9, 1)) + rip
        if z > 0.86:  # over the edge
            t = min((z - 0.86) / 0.17, 1)
            return (x, y - 0.115 * t ** 1.6, 0.86 + 0.06 * math.sin(t * 1.57) + 0.004 * math.sin(22 * x))
        return (x, y, z)
    m.sheet("cloth", spread, 34, 22, color="#4B6076", both=False)
    m.sheet("cloth", lambda u, v: np.array(spread(0.15 * (1 - u), v)) + [0, 0.011 + 0.006 * math.sin(math.pi * u), 0], 8, 22, color="#D9D2C0", both=False)
    m.sheet("cloth", lambda u, v: np.array(spread(0.0, v)) + [-0.006 * math.sin(math.pi * u), 0.011 * u, 0], 3, 22, color="#D9D2C0", both=False)
    # back boards up to the shelf
    m.slab("timber", -X, X, 0.4, 1.66, 0, 0.012, bevel=0)
    slats(m, "timber_pale", -X, X, 0.62, 1.6, 0.046, 9, t=0.014, gap=0.004)
    m.slab("timber", -X, X, 1.6, 1.625, 0, 0.25, bevel=0.004)
    for x in (-0.95, 0.0, 0.95):
        m.prism("timber", [(0.03, 0), (0.2, 0), (0.03, -0.16)], 0.02, (x - 0.01, 1.6, 0), Q.UPX)
    for i, (w, h, c, t) in enumerate(((0.035, 0.21, "#8E3B2C", "TIDES"), (0.028, 0.19, "#4F6A74", "KNOTS"), (0.045, 0.22, "#33604F", "ATLAS"), (0.03, 0.18, "#B8923A", ""))):
        P.book(m, (-0.93 + 0.042 * i, 1.625, 0.1), w, h, 0.15, c, t)
    P.mug(m, (-0.62, 1.625, 0.13), 40, "#5F7F62")
    Q.folded(m, (0.1, 1.625, 0.125), 0, (0.36, 0.13, 0.22), ["#8C8377", "#4F6A74", "#D9D2C0"], 5)
    P.plant(m, (0.72, 1.625, 0.13), 0, s=0.6, seed=4, leaves=9)
    # reading lamp on a short arm
    m.box("steel_satin", (0.07, 0.09, 0.012), (-0.72, 1.18, 0.038), bevel=0.003)
    m.tube("steel_clean", smooth_path([(-0.72, 1.18, 0.04), (-0.72, 1.2, 0.09), (-0.72, 1.24, 0.13)], 5), 0.006, 8)
    q = rx(20)
    m.lathe("plastic", [(0.05, -0.075), (0.044, -0.03), (0.02, 0.0), (0.012, 0.012), (0, 0.012)], (-0.72, 1.25, 0.14), q, seg=24, color="#9A3B2C", crease=60)
    m.sphere("lamp_warm", 0.02, np.array([-0.72, 1.25, 0.14]) + q @ np.array([0, -0.045, 0]), seg=12, rings=6, color=0.35)
    m.collide((2.05, 0.6, 0.95), (0, 0.3, 0.475)).collide((2.05, 1.7, 0.05), (0, 0.85, 0.025))


@piece(far=25)
def sk_kitchenette(m):
    """Sink, hob and a small fridge, 1.84 m wide, back at z=0, with a tiled back and a wall cupboard."""
    c, top = "#C9C5BA", 0.9
    m.slab("black", -0.88, 0.88, 0, 0.09, 0.02, 0.5, bevel=0)
    for x in (-0.909, -0.3, 0.32, 0.909):
        m.slab("enamel", x - 0.009, x + 0.009, 0.09, 0.865, 0, 0.55, bevel=0, color=c)
    m.slab("enamel", -0.9, 0.9, 0.09, 0.108, 0, 0.55, bevel=0, color=c)
    m.slab("enamel", -0.9, 0.9, 0.09, 0.865, 0, 0.012, bevel=0, color=c)
    m.slab("enamel", -0.9, 0.9, 0.845, 0.865, 0.5, 0.55, bevel=0, color=c)
    sx, sz, w, d = -0.6, 0.31, 0.44, 0.34  # the sink sits in a hole in the worktop
    for a, b, e, f in ((-0.92, sx - w / 2, 0, 0.6), (sx + w / 2, 0.92, 0, 0.6), (sx - w / 2, sx + w / 2, 0, sz - d / 2), (sx - w / 2, sx + w / 2, sz + d / 2, 0.6)):
        m.slab("timber", a, b, 0.865, top, e, f, bevel=0)
    P.sink(m, (sx, top, sz), 0, w, d, 0.17)
    P.tap(m, (sx, top, 0.07))
    P.hob(m, (0.03, top, 0.3), 0, 0.56, 0.44)
    P.kettle(m, (0.185, top + 0.0075, 0.395), 150, "#9A3B2C")
    for a, b in ((-0.896, -0.604), (-0.596, -0.304)):
        drawer(m, a, b, 0.115, 0.858, 0.55, "enamel", None, color="#8FA39A")
        x = b - 0.035 if a < -0.8 else a + 0.035
        Q.handle(m, (x, 0.66, 0.57), 0.13, rz(90))
    for y0, y1 in ((0.115, 0.355), (0.363, 0.603), (0.611, 0.858)):
        drawer(m, -0.294, 0.314, y0, y1, 0.55, "enamel", color="#8FA39A")
    # fridge under the right-hand end
    m.slab("black", 0.33, 0.9, 0.115, 0.858, 0.55, 0.557, bevel=0)
    m.slab("enamel", 0.326, 0.904, 0.115, 0.858, 0.557, 0.6, bevel=0.012, color="#DAD6CC")
    Q.handle(m, (0.375, 0.62, 0.6), 0.24, rz(90), out=0.035, r=0.007)
    m.box("steel_satin", (0.07, 0.018, 0.002), (0.84, 0.82, 0.6005), bevel=0)
    for i in range(6):
        m.box("steel_satin", (0.5, 0.004, 0.004), (0.615, 0.03 + 0.01 * i, 0.501), bevel=0)
    # tiled back, rail, cupboard
    m.slab("tile_white", -0.92, 0.92, top, 1.5, 0, 0.012, bevel=0)
    m.rod("steel_clean", (-0.2, 1.38, 0.05), (0.85, 1.38, 0.05), 0.006, seg=10, caps=True)
    for x in (-0.15, 0.8):
        m.rod("steel_clean", (x, 1.38, 0.01), (x, 1.38, 0.05), 0.006, seg=8)
    for i, x in enumerate((-0.05, 0.08, 0.2)):  # pan, sieve and ladle on hooks
        m.tube("steel_clean", smooth_path([(x, 1.387, 0.05), (x, 1.383, 0.062), (x, 1.36, 0.062), (x, 1.352, 0.055)], 3), 0.0025, 5)
        if i == 0:
            m.rod("plastic", (x, 1.35, 0.05), (x, 1.2, 0.05), 0.008, seg=10, caps=True, color="#26282A")
            m.lathe("steel_satin", [(0, 0), (0.075, 0), (0.092, 0.035), (0.09, 0.035), (0.073, 0.003), (0, 0.003)], (x, 1.11, 0.02), rx(90), seg=28)
        elif i == 1:
            m.rod("steel_clean", (x, 1.35, 0.055), (x, 1.24, 0.055), 0.004, seg=8)
            m.lathe("steel_clean", [(0, 0), (0.03, 0.006), (0.045, 0.03), (0.047, 0.03), (0.032, 0.004), (0, -0.002)], (x, 1.195, 0.03), rx(90), seg=20)
        else:
            m.rod("steel_clean", (x, 1.35, 0.055), (x, 1.16, 0.055), 0.004, seg=8)
            m.sphere("steel_clean", 0.034, (x, 1.14, 0.06), seg=16, rings=8)
    P.rag(m, (0.55, top, 0.14), 20, "#C9A25A")
    P.jar(m, (0.42, top, 0.1), 0, "TEA", glass=False, glaze="#4F7566")
    P.jar(m, (0.54, top, 0.1), 0, "SALT", glass=False, glaze="#4F7566", h=0.13)
    P.mug(m, (0.72, top, 0.16), 30, "#D9D2C0")
    P.mug(m, (0.82, top, 0.24), 120, "#8E3B2C")
    P.plate(m, (0.7, top, 0.42))
    P.plate(m, (0.7, top + 0.012, 0.42))
    Q.bottle(m, (-0.86, top, 0.09), 0, "#5F7F62", h=0.2, r=0.028, label="SOAP")
    m.slab("enamel", -0.92, 0.92, 1.5, 2.1, 0, 0.3, bevel=0.004, color=c)
    for i in range(3):
        a = -0.915 + 0.612 * i
        drawer(m, a, a + 0.606, 1.505, 2.095, 0.3, "enamel", None, color="#8FA39A")
        Q.handle(m, (a + (0.56 if i < 2 else 0.05), 1.62, 0.32), 0.13, rz(90))
    m.box("lamp_warm", (1.2, 0.008, 0.03), (0, 1.496, 0.22), bevel=0, color=0.3)
    m.collide((1.84, 0.95, 0.6), (0, 0.47, 0.3)).collide((1.84, 0.62, 0.32), (0, 1.8, 0.16))


@piece(far=25)
def sk_table(m):
    """Cafe table 0.8 m square on a cast foot, set with sauces, chopsticks and a bowl of noodles."""
    m.box("timber_pale", (0.8, 0.028, 0.8), (0, 0.744, 0), bevel=0.006)
    for s in (-1, 1):
        m.box("steel_satin", (0.806, 0.02, 0.004), (0, 0.744, s * 0.401), bevel=0)
        m.box("steel_satin", (0.004, 0.02, 0.806), (s * 0.401, 0.744, 0), bevel=0)
    for a in (45, 135):
        m.box("steel_dark", (0.62, 0.022, 0.04), (0, 0.72, 0), ry(a), bevel=0.003)
    m.cyl("steel_dark", 0.034, 0.7, (0, 0.02, 0), seg=24)
    m.lathe("steel_dark", [(0, 0), (0.25, 0), (0.255, 0.008), (0.25, 0.016), (0.1, 0.034), (0.05, 0.05), (0.034, 0.075)], seg=32, crease=60)
    Q.stick_jar(m, (-0.12, 0.758, -0.2), 0, "#33604F", 7)
    Q.bottle(m, (0.0, 0.758, -0.22), 0, "#3A1A12", "#8E221A", 0.17, 0.027, "SOY")
    Q.bottle(m, (0.07, 0.758, -0.19), 0, "#A8461E", "#33604F", 0.15, 0.025)
    Q.bowl(m, (0.14, 0.758, 0.12), 20, food="#7A4A22")
    Q.chopsticks(m, (0.13, 0.758, 0.25), 4)
    P.mug(m, (-0.18, 0.758, 0.14), 200, "#5F7F62")
    m.collide((0.7, 0.76, 0.7), (0, 0.38, 0))


@piece(far=25)
def sk_stool(m):
    """Fixed-height stool: a stitched pad on a dished pan, a column, a foot ring and a weighted base."""
    m.lathe("leather", [(0.166, 0.452), (0.176, 0.462), (0.178, 0.482), (0.168, 0.497), (0.13, 0.506), (0.06, 0.503), (0, 0.5)], seg=32, color="#C96A52", crease=80)
    m.lathe("steel_clean", [(0.05, 0.432), (0.15, 0.44), (0.172, 0.448), (0.176, 0.456), (0.17, 0.46)], seg=32, crease=60)
    m.lathe("leather", [(0.02, 0.5), (0.016, 0.5045), (0, 0.505)], seg=14, color="#8C4636", crease=80)
    m.lathe("steel_dark", [(0, 0), (0.17, 0), (0.176, 0.006), (0.172, 0.014), (0.07, 0.03), (0.034, 0.045), (0.03, 0.07), (0.03, 0.4), (0.05, 0.42), (0.05, 0.435)], seg=28, crease=60)
    a = np.linspace(0, 2 * math.pi, 29)
    m.tube("steel_clean", np.column_stack([0.13 * np.cos(a), 0 * a + 0.17, 0.13 * np.sin(a)]), 0.008, 8, caps=False)
    for k in range(3):
        d = np.array([math.cos(2.094 * k), 0, math.sin(2.094 * k)])
        m.rod("steel_clean", d * 0.028 + [0, 0.17, 0], d * 0.126 + [0, 0.17, 0], 0.006, seg=8)
    m.collide((0.3, 0.5, 0.3), (0, 0.25, 0))


@piece(far=25)
def sk_noodle_bar(m):
    """Cook's bar 4.5 m, customers on +Z: gas rings and pots, a board, stacks of bowls, and lamps on a rail hung from a 3.2 m ceiling."""
    # customers' side: boards, a foot rail and a thick bar top
    m.slab("black", -2.18, 2.18, 0, 0.1, 0.36, 0.47, bevel=0)
    slats(m, "plastic", -2.2, 2.2, 0.1, 1.005, 0.56, 24, color="#8E3B2C")
    m.slab("steel_dark", -2.2, 2.2, 0.1, 1.005, 0.44, 0.538, bevel=0)
    m.box("timber", (4.5, 0.045, 0.46), (0, 1.0275, 0.55), bevel=0.012)
    m.rod("steel_clean", (-2.15, 0.2, 0.68), (2.15, 0.2, 0.68), 0.019, seg=16, caps=True)
    for i in range(5):
        m.tube("steel_clean", smooth_path([(-2.0 + i, 0.2, 0.68), (-2.0 + i, 0.17, 0.62), (-2.0 + i, 0.16, 0.555)], 1), 0.012, 7)
    # cook's side: a steel bench with open shelves
    m.box("steel_satin", (4.4, 0.036, 0.6), (0, 0.9, 0.14), bevel=0.004)
    m.slab("steel_satin", -2.2, 2.2, 0.918, 1.005, 0.425, 0.44, bevel=0)
    for x in (-2.18, -1.1, 0, 1.1, 2.18):
        m.slab("steel_satin", x - 0.018, x + 0.018, 0.0, 0.884, -0.13, 0.42, bevel=0.003)
    for y in (0.12, 0.5):
        m.slab("steel_satin", -2.16, 2.16, y - 0.012, y, -0.12, 0.42, bevel=0)
    m.slab("steel_satin", -2.16, 2.16, 0.8, 0.884, -0.135, -0.12, bevel=0)
    pots = ((-1.72, 0.2, 0.32, False, "#7A4A22"), (-1.15, 0.17, 0.28, True, None), (-0.62, 0.2, 0.3, False, "#A8622A"))
    for x, r, h, lid, soup in pots:
        Q.burner(m, (x, 0.918, 0.13), 0, r * 0.75)
        Q.stockpot(m, (x, 0.958, 0.13), 25, r, h, lid, soup)
        m.cyl("plastic", 0.019, 0.022, (x, 0.842, -0.135), rx(-90), seg=18, color=Q.INK)
        m.box("paper", (0.003, 0.014, 0.001), (x, 0.85, -0.1575), bevel=0)
    # chopping board, knife, greens
    m.box("timber_pale", (0.46, 0.03, 0.3), (0.05, 0.933, 0.12), bevel=0.006)
    m.prism("steel_clean", [(-0.1, -0.02), (0.1, -0.024), (0.1, 0.012), (0.07, 0.024), (-0.1, 0.024)], 0.002, (0.12, 0.949, 0.05), ry(12))
    m.box("plastic", (0.11, 0.016, 0.024), np.array([0.12, 0.956, 0.05]) + ry(12) @ np.array([-0.155, 0, 0]), ry(12), bevel=0.005, color=Q.INK)
    g = np.random.default_rng(5)
    for i in range(6):
        z = 0.12 + 0.014 * i
        m.cyl("plastic", 0.006, 0.24, (-0.12, 0.956, z), rz(-90) @ rx(8 * g.random() - 4), seg=6, r2=0.004, color="#DDE3C8" if i % 2 else "#7FA35A")
    for i in range(9):
        m.lathe("plastic", [(0.006, 0), (0.006, 0.005), (0.003, 0.005), (0.003, 0)], (0.16 + 0.07 * g.random(), 0.948, 0.12 + 0.1 * g.random()), rx(40 * g.random()), seg=6, color="#9CBF72")
    # tubs of toppings let into the bench end, bowls stacked to serve
    for i, c in enumerate(("#B5382A", "#5E8A44", "#D9C48A")):
        x = 0.52 + 0.2 * i
        for y, h, w in ((0.918, 0.1, 0.17),):
            m.box("steel_clean", (w, h, 0.24), (x, y + h / 2, 0.13), bevel=0.008)
            m.sheet("clay", lambda u, v, x=x: (x + (w - 0.02) * (u - 0.5), 1.019 + 0.02 * math.sin(math.pi * u) * math.sin(math.pi * v) + 0.004 * math.sin(40 * u + 31 * v), 0.13 + 0.22 * (0.5 - v)), 6, 7, color=c, both=False)
    for k in range(3):
        for j in range(5 - k):
            m.lathe("enamel", [(0.044, 0.01), (0.07, 0.034), (0.083, 0.068), *([(0.0815, 0.069), (0.068, 0.037), (0, 0.016)] if j == 4 - k else [(0.076, 0.055)])], (1.3 + 0.2 * k, 0.918 + 0.024 * j, 0.1), seg=12, color="#D9D2C0", crease=60)
    P.tin(m, (1.88, 0.918, 0.2), 180, "#8E3B2C", "CHILLI", 0.055, 0.14)
    Q.bottle(m, (2.0, 0.918, 0.12), 180, "#3A1A12", "#8E221A", 0.26, 0.04, "SOY")
    # stores below, seen from the cook's side
    for x, y, c, n in ((-1.65, 0.12, "#A98A62", "FLOUR"), (-0.55, 0.12, "#4F6A74", "NOODLES"), (0.55, 0.12, "#8E3B2C", "ONIONS"), (1.65, 0.12, "#5F7F62", "GREENS")):
        P.tote(m, (x, y, 0.13), 180, (0.7, 0.28, 0.42), c, n)
    r = ry(180)
    q = Mesh()
    Q.stock(q, -2.1, 0.0, 0.5, -0.1, 4, depth=0.34, hmax=0.28, kinds=("carton", "tin"), gap=0.12)
    m.merge(q, rot=r)
    for k in range(4):
        m.lathe("enamel", [(0, 0), (0.07, 0), (0.12, 0.018), (0.12, 0.021), (0.07, 0.008), (0, 0.008)], (-0.5, 0.5 + 0.012 * k, 0.1), seg=14, color="#CFC8BA")
    for i in range(2):
        Q.gas_bottle(m, (-1.5 + 0.5 * i, 0.5, 0.15), 180, "#8E221A", 0.3, 0.09)
    # on the bar top
    for i, x in enumerate((-1.75, -0.45, 1.05)):
        Q.stick_jar(m, (x, 1.05, 0.42), 0, ("#33604F", "#8E3B2C", "#33496A")[i], 6)
        Q.bottle(m, (x + 0.09, 1.05, 0.42), 0, "#3A1A12", "#8E221A", 0.17, 0.027)
    for x, c in ((-1.3, "#7A4A22"), (0.45, "#A8622A"), (1.55, "#7A4A22")):
        Q.bowl(m, (x, 1.05, 0.58), 50 * x, food=c)
        Q.chopsticks(m, (x + 0.02, 1.05, 0.7), 5)
    # lamps
    m.rod("steel_dark", (-2.1, 2.35, 0.5), (2.1, 2.35, 0.5), 0.016, seg=12, caps=True)
    for x in (-1.6, 1.6):
        m.rod("steel_dark", (x, 2.35, 0.5), (x, 3.2, 0.5), 0.009, seg=8)
        m.cyl("steel_dark", 0.05, 0.02, (x, 3.18, 0.5), seg=12)
    m.tube("black", smooth_path([(-1.6, 3.19, 0.52), (-1.61, 2.8, 0.52), (-1.64, 2.4, 0.515), (-1.8, 2.37, 0.505)], 5), 0.004, 5)
    for i in range(5):
        x = -1.8 + 0.9 * i
        m.rod("black", (x, 2.35, 0.5), (x, 2.12, 0.5), 0.004, seg=6)
        m.lathe("enamel", [(0.17, 1.985), (0.165, 1.995), (0.12, 2.04), (0.05, 2.1), (0.024, 2.115), (0.02, 2.14), (0, 2.14)], (x, 0, 0.5), seg=16, color="#8E3B2C", crease=60)
        m.lathe("enamel", [(0.17, 1.985), (0.118, 2.035), (0.045, 2.092), (0, 2.095)][::-1], (x, 0, 0.5), seg=16, color="#E4DDD2", crease=60)
        m.sphere("lamp_warm", 0.032, (x, 2.03, 0.5), seg=10, rings=5, color=0.6)
        m.cyl("black", 0.018, 0.04, (x, 2.055, 0.5), seg=12)
    m.collide((4.5, 1.05, 0.95), (0, 0.52, 0.3))


for _i, _c in enumerate(("#4F6A74", "#8E3B2C")):
    Q.washer(KIT.add("sk_washer" + ("" if _i == 0 else "_b"), Mesh(), 25), n=str(_i * 3 + 2), load=_c)
    KIT.pieces["sk_washer" + ("" if _i == 0 else "_b")].collide((0.62, 0.86, 0.62), (0, 0.43, 0.31))
for _i, (_n, _l, _w) in enumerate((("sk_tub", 0.75, 0.042), ("sk_tub_b", 0.5, 0.075))):
    Q.drum_planter(KIT.add(_n, Mesh(), 40), (0, 0, 0), 0, 7 + _i, 18 - 2 * _i, _l, _w, ("#4C5A66", "#9A7A40")[_i])
    KIT.pieces[_n].collide((0.56, 0.45, 0.56), (0, 0.22, 0))


def washing(m, seed, things):
    """Line of washing along X, 4 m between hooks at y=0, hanging down."""
    g = np.random.default_rng(seed)
    c = catenary((-2, 0, 0), (2, 0, 0), 0.12, 24)
    m.tube("black", c, 0.004, 6)
    for s in (-1, 1):  # a ring and a toggle where the line is tied off
        a = np.linspace(0, 2 * math.pi, 13)
        m.tube("steel_clean", np.column_stack([s * 2 + 0.02 * np.cos(a), 0.0 + 0.02 * np.sin(a), 0 * a]), 0.004, 6, caps=False)
    x = -1.75
    for kind, w, h, k in things:
        y = -0.12 * (1 - ((x + w / 2) / 2) ** 2) - 0.004
        Q.hung(m, kind, x, y, w, h, GOODS[k], g)
        x += w + 0.1


washing(KIT.add("sk_washing", Mesh(), 40), 14, (("towel", 0.5, 0.62, 3), ("shirt", 0.46, 0.6, 5), ("trousers", 0.38, 0.95, 6), ("sock", 0.24, 0, 0), ("shirt", 0.46, 0.62, 4), ("towel", 0.6, 0.7, 1), ("sock", 0.24, 0, 2)))
washing(KIT.add("sk_washing_b", Mesh(), 40), 21, (("trousers", 0.4, 0.98, 5), ("towel", 0.7, 0.85, 7), ("shirt", 0.5, 0.66, 1), ("shirt", 0.42, 0.56, 3), ("sock", 0.24, 0, 4), ("towel", 0.45, 0.55, 2)))


@piece(far=40)
def sk_tube_lamp(m):
    """Work lamp under a walkway or deck, 1.6 m along X, its top at y=0, on two studs that run 0.24 m up into the deck."""
    m.box("steel_dark", (1.56, 0.045, 0.13), (0, -0.0225, 0), bevel=0.006)
    for s in (-1, 1):
        m.box("plastic", (0.05, 0.085, 0.14), (s * 0.79, -0.042, 0), bevel=0.01, color="#33373A")
        m.rod("steel_satin", (s * 0.55, -0.01, 0), (s * 0.55, 0.235, 0), 0.006, seg=8)
        m.cyl("steel_satin", 0.014, 0.01, (s * 0.55, 0, 0), seg=6)
        m.box("steel_clean", (0.02, 0.06, 0.144), (s * 0.45, -0.045, 0), bevel=0.002)
    a = np.linspace(math.radians(10), math.radians(170), 9)
    m.sheet("lamp_warm", lambda u, v: (1.53 * (u - 0.5), -0.042 - 0.036 * math.sin(a[int(round(v * 8))]), 0.052 * math.cos(a[int(round(v * 8))])), 1, 8, color=0.55, both=False)
    m.tube("rubber", smooth_path([(-0.81, -0.03, 0), (-0.86, -0.02, 0), (-0.88, 0.05, 0), (-0.88, 0.235, 0)], 5), 0.007, 7)


@piece(far=40)
def sk_bulbs_8(m):
    """String of eight bare bulbs over 8 m along X, hung from y=0."""
    c = catenary((-4, 0, 0), (4, 0, 0), 0.5, 32)
    m.tube("rubber", c, 0.007, 6)
    for i in range(2, 32, 4):
        q = c[i]
        m.lathe("plastic", [(0, -0.075), (0.019, -0.075), (0.021, -0.07), (0.02, -0.02), (0.012, 0.0), (0.01, 0.012), (0, 0.012)], q, seg=16, color=Q.INK)
        m.lathe("lamp_warm", [(0, -0.165), (0.018, -0.160), (0.031, -0.14), (0.033, -0.125), (0.026, -0.1), (0.015, -0.075)], q, seg=16, color=0.6, crease=80)
    for s in (-1, 1):
        a = np.linspace(0, 2 * math.pi, 13)
        m.tube("steel_clean", np.column_stack([s * 4 + 0.022 * np.cos(a), 0.022 * np.sin(a), 0 * a]), 0.004, 6, caps=False)


@piece(far=25)
def sk_vending(m):
    Q.vending(m)
    m.collide((0.95, 1.95, 0.78), (0, 0.975, 0.39))


@piece()
def sk_fuel_post(m):
    """Fuel pump for ships: a cabinet with a screen to +Z, a hose wound on a reel each side, its nozzle hung in a holster."""
    Y = "#B8923A"
    m.box("steel_dark", (1.4, 0.1, 0.9), (0, 0.05, 0), bevel=0.012)
    Q.bolts(m, [(x, 0.1, z) for x in (-0.64, 0.64) for z in (-0.39, 0.39)], 0.022, 0.016)
    m.box("plastic", (0.96, 1.42, 0.66), (0, 0.81, 0), bevel=0.02, color=Y)
    m.box("plastic", (1.04, 0.05, 0.74), (0, 1.545, 0), bevel=0.012, color="#3C3F42")
    m.box("black", (0.86, 0.64, 0.004), (0, 0.46, 0.331), bevel=0)
    m.box("plastic", (0.846, 0.626, 0.014), (0, 0.46, 0.337), bevel=0.004, color=Y)
    Q.lever(m, (0.35, 0.5, 0.344), I3, -1)
    for k in range(14):  # air slots
        m.box("black", (0.012, 0.13, 0.007), (-0.31 + 0.03 * k, 0.285, 0.342), bevel=0, skip="-z")
    m.text("plastic", "FUEL", 0.15, (-0.05, 0.56, 0.344), depth=0.002, color=Q.INK, track=0.04)
    m.box("plastic", (0.66, 0.5, 0.05), (0, 1.17, 0.34), bevel=0.014, color="#33373A")
    page(m, "stack_fuel", (0.5, 0.33), (0, 1.22, 0.3665))
    for i in range(4):
        m.cyl("plastic", 0.022, 0.012, (-0.18 + 0.12 * i, 0.99, 0.363), rx(90), seg=22, color=("#33604F", "#C9C2B4", "#C9C2B4", "#8E221A")[i])
    for i in range(12):  # hazard edge
        m.box("plastic", (0.079, 0.045, 0.001), (-0.434 + 0.079 * i, 0.115 + 0.02, 0.3305), bevel=0, color=Q.INK if i % 2 else Y)
    for s in (-1, 1):
        o = np.array([s * 0.5, 0.86, 0])
        q = rz(-90 * s)  # reel axis, +Y runs outwards
        at = lambda x, y, z, s=s: np.array([s * (0.48 + x), y, z])
        m.lathe("steel_dark", [(0, 0), (0.42, 0), (0.43, 0.006), (0.42, 0.012), (0.12, 0.012)], at(0.02, 0.86, 0), q, seg=40)
        m.lathe("steel_dark", [(0.12, 0.0), (0.42, 0.0), (0.43, 0.006), (0.42, 0.012), (0.12, 0.012), (0.12, 0.03), (0.05, 0.034), (0.05, 0.05), (0, 0.05)], at(0.155, 0.86, 0), q, seg=40)
        m.cyl("steel_satin", 0.03, 0.2, at(0, 0.86, 0), q, seg=18)
        for k in range(6):
            a = 1.047 * k
            m.cyl("steel_satin", 0.012, 0.01, at(0.167, 0.86 + 0.085 * math.sin(a), 0.085 * math.cos(a)), q, seg=6)
        t = np.linspace(0, 1, 84)
        lay = np.array([(0.06 + 0.075 * abs((3 * u) % 2 - 1), 0.36 - 0.05 * u, u) for u in t])
        ang = 2 * math.pi * 5.25 * t
        wind = [at(l[0], 0.86 + l[1] * math.cos(a), l[1] * math.sin(a)) for l, a in zip(lay, ang)]
        # the free end leaves the reel at the front and loops up to the nozzle in its holster
        end = [at(0.12, 0.60, 0.31), at(0.12, 0.42, 0.42), at(0.10, 0.36, 0.5), at(0.03, 0.5, 0.53), at(-0.03, 0.72, 0.47)]
        m.tube("rubber", wind, 0.026, 8)
        m.tube("rubber", smooth_path(end, 7), 0.026, 12)
        n0, n1 = at(-0.03, 0.70, 0.475), at(-0.03, 0.93, 0.40)
        m.rod("steel_clean", n0, n0 + (n1 - n0) * 0.35, 0.034, seg=20, caps=True)
        m.rod("plastic", n0 + (n1 - n0) * 0.35, n1, 0.03, seg=18, caps=True, color="#8E221A")
        m.rod("steel_clean", n1, n1 + (n1 - n0) * 0.45, 0.02, seg=16, caps=True)
        m.tube("steel_satin", smooth_path([n0 + (n1 - n0) * 0.4 + [0, 0, 0.03], n0 + (n1 - n0) * 0.6 + [0, 0, 0.075], n0 + (n1 - n0) * 0.95 + [0, 0, 0.06], n1 + [0, 0, 0.02]], 4), 0.006, 7)
        m.box("steel_dark", (0.09, 0.05, 0.09), at(-0.03, 0.985, 0.37), bevel=0.008)
        m.box("steel_dark", (0.06, 0.12, 0.02), at(-0.03, 0.93, 0.34), bevel=0.003)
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
    for x in (-w * 0.38, w * 0.38):  # battens behind, to the ribs of the wall
        m.box("steel_dark", (0.05, h - 0.06, 0.09), (x, h / 2, -0.04), bevel=0)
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
    """Raised bed 4 x 1.2 m, long side along X: boards on corner posts, dark soil, a drip line, rows of plants."""
    g = np.random.default_rng(seed)
    for s in (-1, 1):
        for k in range(3):  # three boards a side, with a gap between
            y = 0.1 + 0.182 * k
            m.box("timber_pale", (3.96, 0.174, 0.035), (0, y, s * 0.582), bevel=0.004, color=0.94 + 0.06 * (k % 2))
            m.box("timber_pale", (0.035, 0.174, 1.13), (s * 1.982, y, 0), bevel=0.004, color=0.94 + 0.06 * (k % 2))
        for x in (-1.93, -0.65, 0.65, 1.93):
            m.box("timber_pale", (0.07, 0.56, 0.025), (x, 0.28, s * 0.611), bevel=0.004, color=0.8)
    m.slab("black", -1.95, 1.95, 0.01, 0.5, -0.555, 0.555, bevel=0)
    m.sheet("clay", lambda u, v: (3.93 * (u - 0.5), 0.545 + 0.013 * math.sin(61 * u) * math.sin(17 * v) + 0.012 * math.sin(23 * u + 9 * v), 1.13 * (0.5 - v)), 24, 6, color="#3E2D22", both=False)
    for z in (-0.28, 0.28) if kind != "vine" else (0.2,):
        m.tube("rubber", [(-2.0, 0.585, z), (1.9, 0.585, z)], 0.011, 8)
        m.cyl("plastic", 0.018, 0.04, (-1.99, 0.585, z), rz(-90), seg=12, color="#2F5A5C")
        m.cyl("plastic", 0.016, 0.03, (1.88, 0.585, z), rz(-90), seg=10, color="#2F5A5C")
    m.tube("plastic", smooth_path([(-2.012, 0.0, 0.3), (-2.012, 0.5, 0.3), (-2.01, 0.585, 0.24), (-2.005, 0.585, 0.1), (-2.005, 0.585, -0.3)], 5), 0.014, 9, color="#2F5A5C")
    m.collide((4, 0.6, 1.2), (0, 0.3, 0))
    if kind == "leaf":
        for i in range(9):
            for j in range(3):
                at = (-1.75 + 0.437 * i + 0.03 * g.normal(), 0.545, -0.4 + 0.4 * j + 0.02 * g.normal())
                c = [(0.95, 1.3, 0.75), (0.7, 1.0, 0.6), (1.1, 0.55, 0.65)][(j + i // 3) % 3]
                Q.leaves(m, at, 8, 0.24, 0.075, int(g.integers(999)), c, up=(0.5, 1.9), droop=0.9, seg=3, r0=0.012, twist=0.3)
    elif kind == "root":
        for i in range(12):
            for j in range(4):
                at = (-1.8 + 0.327 * i + 0.02 * g.normal(), 0.545, -0.42 + 0.28 * j + 0.02 * g.normal())
                m.lathe("enamel", [(0.022, -0.01), (0.026, 0.008), (0.018, 0.022), (0.006, 0.028)], at, seg=9, color=["#C9612E", "#D8C79A", "#7A2F3F"][(i // 4 + j) % 3], crease=80)
                Q.leaves(m, np.array(at) + [0, 0.02, 0], 5, 0.42, 0.022, int(g.integers(999)), (0.85, 1.25, 0.6), up=(1.0, 2.0), droop=0.85, seg=3, r0=0.004, twist=0.5)
    else:
        for i in range(7):
            x = -1.65 + 0.55 * i + 0.02 * g.normal()
            t = np.linspace(0, 1, 19)
            stem = np.column_stack([x + 0.022 * np.sin(24 * t), 0.54 + 1.95 * t, 0.022 * np.cos(24 * t)])
            m.rod("plastic", (x, 0.55, 0), (x, 2.52, 0), 0.003, seg=5, color="#D9D2C0")
            m.tube("leaf", stem, 0.008, 5, caps=False, color=(0.8, 0.9, 0.5))
            for k in range(15):  # leaves in threes on short stalks
                p, a, w = stem[1 + int(k * 1.18)], 2.4 * k + 0.6 * g.random(), 1.2 - 0.55 * k / 15
                d = np.array([math.cos(a), 0, math.sin(a)])
                s_ = np.array([-d[2], 0, d[0]])
                for q, (f, l) in enumerate(((0.0, 0.19), (0.9, 0.13), (-0.9, 0.13))):
                    e = d * math.cos(f) + s_ * math.sin(f)
                    r = np.array([-e[2], 0, e[0]])
                    o = p + d * 0.06 * w
                    tone = np.array((0.85, 1.2, 0.6)) * (0.75 + 0.4 * g.random())
                    m.sheet("leaf", lambda u, v, o=o, e=e, r=r, l=l * w: o + e * l * u + [0, l * (0.3 * u - 0.75 * u * u) + 0.012 * abs(2 * v - 1), 0]
                            + r * (2 * v - 1) * l * 0.3 * math.sin(math.pi * min(0.1 + 0.9 * u ** 0.75, 0.999)), 2, 2, color=tone, both=False)
            for k in range(4):  # trusses of fruit close to the stem, greener towards the top
                y, a = 0.82 + 0.38 * k, 6.28 * g.random()
                o = np.array([x + 0.05 * math.cos(a), y, 0.05 * math.sin(a)])
                m.tube("leaf", [o + [0, 0.03, 0], o + [0.02 * math.cos(a), -0.05, 0.02 * math.sin(a)], o + [0.02 * math.cos(a), -0.14, 0.02 * math.sin(a)]], 0.004, 4, color=(0.8, 1, 0.5), caps=False)
                for q in range(3):
                    b = a + 2.1 * q
                    c = o + [0.036 * math.cos(b), -0.03 - 0.045 * q, 0.036 * math.sin(b)]
                    m.lathe("enamel", [(0, -0.028), (0.032, -0.008), (0.024, 0.02), (0, 0.02)], c, seg=6, color=["#B5382A", "#C9772E", "#8FA04A"][min(2, (k + q // 2) // 2 + (g.random() < 0.2))], crease=80)
        m.rod("steel", (-1.95, 2.52, 0), (1.95, 2.52, 0), 0.015, seg=12, caps=True)
        for x in (-1.95, 1.95):
            m.rod("steel", (x, 0.1, 0), (x, 2.53, 0), 0.018, seg=12, caps=True)
            m.beam("steel", (x, 2.2, 0), (x * 0.86, 2.51, 0), 0.02)


for _k, _s in (("leaf", 3), ("vine", 4), ("root", 5)):
    grow_bed(KIT.add(f"sk_bed_{_k}", Mesh(), 40), _k, _s)


@piece(far=30)
def sk_fish_tank(m):
    """Round fish tank 2.4 m across and 1.3 m high: ribbed wall, a rolled rim, carp under clear dark water, a feed pipe and an air line."""
    wall = [(0, 0), (1.2, 0)]
    for y in (0.3, 0.7, 1.05):
        wall += [(1.2, y - 0.03), (1.225, y - 0.015), (1.225, y + 0.015), (1.2, y + 0.03)]
    m.lathe("plastic", wall + [(1.2, 1.24), (1.23, 1.25), (1.235, 1.28), (1.2, 1.3), (1.15, 1.29), (1.14, 1.26), (1.14, 0.62), (0, 0.6)], seg=56, color="#2F5A5C", crease=50)
    m.lathe("lamp_cool", [(1.112, 1.225), (1.125, 1.225), (1.125, 1.24), (1.112, 1.24), (1.112, 1.225)], seg=56, color=0.35)
    m.lathe("glass", [(1.14, 1.1), (0, 1.1)], seg=48)
    g = np.random.default_rng(6)
    for k in range(9):
        a, r = 6.28 * g.random(), 0.25 + 0.65 * g.random()
        Q.fish(m, (r * math.cos(a), 0.86 + 0.17 * g.random(), r * math.sin(a)), -math.degrees(a) + 90 + 50 * (g.random() - 0.5), 0.2 + 0.1 * g.random(), ("#C9772E", "#D9C9B0", "#8A4A2C")[k % 3])
    m.tube("steel", smooth_path([(1.33, 0, 0), (1.33, 1.2, 0), (1.3, 1.45, 0), (1.12, 1.55, 0), (0.92, 1.5, 0), (0.85, 1.3, 0), (0.85, 1.16, 0)], 5), 0.032, 14)
    m.lathe("steel_dark", [(0.09, 0), (0.09, 0.015), (0.034, 0.02)], (1.33, 0, 0), seg=20)
    m.box("steel_dark", (0.12, 0.03, 0.09), (1.27, 0.85, 0), bevel=0.003)
    m.cyl("steel_satin", 0.045, 0.07, (1.33, 0.56, 0), seg=16)  # valve
    m.rod("steel_satin", (1.33, 0.595, 0.04), (1.33, 0.595, 0.075), 0.01, seg=10)
    m.box("red", (0.14, 0.02, 0.012), (1.37, 0.595, 0.08), bevel=0.004)
    m.tube("rubber", smooth_path([(-0.2, 0.22, 1.34), (-0.2, 0.4, 1.31), (-0.2, 1.0, 1.26), (-0.18, 1.31, 1.2), (-0.12, 1.3, 1.1), (-0.1, 1.0, 1.06), (-0.1, 0.7, 1.0)], 5), 0.01, 8)
    m.cyl("rubber", 0.03, 0.08, (-0.1, 0.62, 1.0), seg=14)
    m.box("steel_dark", (0.3, 0.03, 0.2), (-0.2, 0.015, 1.4), bevel=0.004)  # the pump that the air line comes from
    m.box("enamel", (0.26, 0.17, 0.16), (-0.2, 0.115, 1.4), bevel=0.012, color="#B5602F")
    for k in range(5):
        m.box("black", (0.012, 0.09, 0.002), (-0.26 + 0.03 * k, 0.115, 1.4805), bevel=0)
    m.cyl("steel_satin", 0.018, 0.04, (-0.2, 0.215, 1.34), seg=14)
    for k in range(10):
        m.sphere("glass_clear", 0.006 + 0.006 * g.random(), (-0.1 + 0.05 * g.normal(), 0.75 + 0.034 * k, 1.0 + 0.04 * g.normal()), seg=6, rings=3)
    m.collide((2.3, 1.3, 1.8), (0, 0.65, 0)).collide((1.8, 1.3, 2.3), (0, 0.65, 0))


@piece(far=30)
def sk_mushrooms(m):
    """Rack 2.4 x 0.6 m of mushroom logs on four shelves, back at z=0."""
    g = np.random.default_rng(8)
    for x in (-1.18, 1.18):
        for z in (0.04, 0.56):
            m.box("steel", (0.04, 2.1, 0.04), (x, 1.05, z), bevel=0.003)
            m.box("steel_dark", (0.08, 0.01, 0.08), (x, 0.005, z), bevel=0)
        m.beam("steel", (x, 0.35, 0.05), (x, 1.75, 0.55), 0.03, 0.006)
    for y in (0.3, 0.8, 1.3, 1.8):
        for z in (0.03, 0.57):
            m.box("steel", (2.36, 0.04, 0.02), (0, y - 0.03, z), bevel=0)
        for i in range(8):
            m.box("timber_pale", (0.2, 0.02, 0.54), (-1.03 + 0.294 * i, y, 0.3), bevel=0)
        for n, z in enumerate((0.19, 0.42)):
            r0, q = 0.085, 6.28 * g.random()
            log = lambda u, v, z=z, q=q: (1.1 - 2.2 * v + 0.01 * math.sin(q + 9 * u), y + 0.01 + r0 + r0 * (1 + 0.05 * math.sin(17 * v + q) + 0.05 * math.sin(6 * 6.283 * u)) * math.sin(6.283 * u),
                                          z + r0 * (1 + 0.05 * math.sin(17 * v + q) + 0.05 * math.sin(6 * 6.283 * u)) * math.cos(6.283 * u))
            m.sheet("clay", log, 18, 7, color="#5A4232", both=False)
            for s in (-1, 1):
                m.cyl("timber_pale", r0 * 0.95, 0.008, (s * 1.091, y + 0.01 + r0, z), rz(-90 * s), seg=12)
            for _ in range(7):  # they grow in clumps, up and out of the bark
                x, a = 2.0 * g.random() - 1.0, 0.35 + 2.4 * g.random()
                for _k in range(2):
                    r = 0.022 + 0.026 * g.random()
                    o = np.array([x + 0.05 * _k, y + 0.01 + r0 + r0 * 0.98 * math.sin(a), z + r0 * 0.98 * math.cos(a)])
                    m.lathe("enamel", [(0.009, 0.0), (0.008, 1.0 * r), (r, 1.0 * r), (r * 0.7, 1.6 * r), (0, 1.75 * r)], o, rx(math.degrees(math.pi / 2 - a) * 0.5), seg=6,
                            color=["#D8C3A0", "#B98A5E", "#E2D6C2"][g.integers(3)], crease=80)
    m.collide((2.4, 2.1, 0.6), (0, 1.05, 0.3))


@piece(far=30)
def sk_ward_bed(m):
    """Wheeled hospital bed, head at z=0, foot at z=2.05: jointed mattress, side rails, a screen on a wall arm and a drip stand."""
    W = "steel_clean"
    for x in (-0.4, 0.4):
        m.box(W, (0.04, 0.06, 1.95), (x, 0.44, 1.03), bevel=0.006)
        for z in (0.12, 1.93):
            m.rod(W, (x, 0.13, z), (x, 0.44, z), 0.019, seg=14)
            Q.castor(m, (x, 0, z - 0.025), 0, 0.05)
    for z in (0.3, 1.0, 1.75):
        m.box(W, (0.8, 0.04, 0.05), (0, 0.44, z), bevel=0.004)
    m.beam(W, (-0.36, 0.2, 0.6), (0.36, 0.2, 0.6), 0.03)
    m.beam("steel_satin", (0, 0.2, 0.6), (0, 0.47, 1.0), 0.05)
    m.box("steel_satin", (0.84, 0.02, 1.32), (0, 0.48, 1.36), bevel=0)
    q = rx(28)
    hinge = np.array([0, 0.48, 0.70])
    m.box("steel_satin", (0.84, 0.02, 0.68), hinge + q @ np.array([0, 0, -0.34]), q, bevel=0)
    m.rod("steel_satin", (0, 0.45, 0.95), hinge + q @ np.array([0, -0.01, -0.45]), 0.018, seg=12)
    m.box("cloth", (0.86, 0.135, 1.3), (0, 0.5575, 1.37), bevel=0.025, color="#DAD6CC")
    P.cushion(m, tuple(hinge + q @ np.array([0, 0.012, -0.36])), 0, (0.86, 0.13, 0.7), color="#DAD6CC", crown=0.012, sag=0, tilt=q)
    P.pillow(m, tuple(hinge + q @ np.array([0, 0.145, -0.5])), 0, (0.6, 0.12, 0.38), color="#E4E0D4", dent=0.2, tilt=q)

    def cover(u, v):
        x, z = 1.16 * (u - 0.5), 0.95 + 1.08 * v
        y = 0.645 + 0.006 * math.sin(8 * z + 5 * x) + 0.007 * math.exp(-((x - 0.25 * z + 0.2) / 0.05) ** 2)
        e = max(0, abs(x) - 0.42)
        return (math.copysign(min(abs(x), 0.42) + 0.022 * math.sin(min(e / 0.05, 1) * 1.57), x), y - max(0, e - 0.01) * 1.15, z + 0.006 * math.sin(30 * z) * (e > 0))
    m.sheet("cloth", cover, 30, 22, color="#7FA39A", both=True)
    m.sheet("cloth", lambda u, v: np.array(cover(u, 0.13 * v)) * [1.012, 1, 1] + [0, 0.008, 0], 30, 3, color="#E4E0D4", both=False)
    for z, h in ((0.03, 1.02), (2.04, 0.82)):
        m.box("plastic", (0.92, h - 0.45, 0.035), (0, 0.45 + (h - 0.45) / 2, z), bevel=0.012, color="#DAD6CC")
        m.box("plastic", (0.62, (h - 0.45) * 0.45, 0.04), (0, 0.45 + (h - 0.45) * 0.45, z), bevel=0.008, color="#7FA39A")
        m.tube(W, smooth_path([(-0.44, 0.42, z), (-0.44, h - 0.02, z), (-0.38, h + 0.03, z), (0.38, h + 0.03, z), (0.44, h - 0.02, z), (0.44, 0.42, z)], 4), 0.014, 10)
    for s in (-1, 1):  # side rails
        for y in (0.66, 0.78, 0.9):
            m.rod(W, (s * 0.47, y, 0.62), (s * 0.47, y, 1.28), 0.009, seg=10)
        for z in (0.62, 1.28):
            m.tube(W, [(s * 0.42, 0.45, z), (s * 0.47, 0.5, z), (s * 0.47, 0.91, z)], 0.011, 10)
    # drip: five feet, a pole, a bag, a line to the arm of the bed
    o = np.array([0.66, 0, 0.32])
    for k in range(5):
        d = np.array([math.cos(1.2566 * k), 0, math.sin(1.2566 * k)])
        m.beam("steel_satin", o + [0, 0.075, 0], o + d * 0.2 + [0, 0.05, 0], 0.025, 0.018)
        m.rod("rubber", o + d * 0.2 + [-0.01, 0.025, 0], o + d * 0.2 + [0.01, 0.025, 0], 0.025, seg=14, caps=True)
    m.rod(W, o + [0, 0.07, 0], o + [0, 1.95, 0], 0.011, seg=12, caps=True)
    m.cyl("plastic", 0.018, 0.05, o + [0, 1.1, 0], seg=14, color="#33373A")
    m.tube(W, smooth_path([o + [-0.1, 1.97, 0], o + [-0.08, 1.93, 0], o + [0, 1.95, 0], o + [0.08, 1.93, 0], o + [0.1, 1.97, 0]], 4), 0.005, 7)
    bag = o + [-0.08, 1.68, 0]
    for s in (-1, 1):
        m.sheet("glass_clear", lambda u, v, s=s: bag + [0.12 * (u - 0.5), 0.23 * v, s * 0.02 * (max(0, 4 * u * (1 - u)) * max(0, 4 * v * (1 - v))) ** 0.5], 6, 6, both=False)
    m.box("paper", (0.07, 0.07, 0.001), bag + [0, 0.13, 0.021], bevel=0, color="#ECE6D8")
    m.text("plastic", "SALINE", 0.013, bag + [0, 0.135, 0.0216], depth=0.0005, color=Q.INK)
    m.cyl("glass_clear", 0.01, 0.06, bag + [0, -0.075, 0], seg=12)
    m.tube("plastic", smooth_path([bag + [0, -0.07, 0], bag + [0.01, -0.45, 0.03], (0.6, 0.86, 0.5), (0.5, 0.62, 0.7), (0.4, 0.72, 0.85), (0.3, 0.69, 0.95)], 6), 0.0028, 6, color="#D9E4E2")
    # screen on an arm from the wall
    m.box("steel_satin", (0.09, 0.2, 0.02), (-0.45, 1.5, 0.01), bevel=0.003)
    m.tube("steel_satin", smooth_path([(-0.45, 1.5, 0.015), (-0.45, 1.5, 0.1), (-0.45, 1.56, 0.16)], 5), 0.016, 12)
    r = rx(8)
    c = np.array([-0.45, 1.6, 0.2])
    m.box("plastic", (0.42, 0.3, 0.05), c, r, bevel=0.012, color="#33373A")
    page(m, "stack_ward", (0.36, 0.2), c + r @ np.array([0, 0.025, 0.0265]), r)
    for k in range(5):
        m.box("plastic", (0.036, 0.018, 0.006), c + r @ np.array([-0.12 + 0.06 * k, -0.115, 0.027]), r, bevel=0.002, color="#5C6266" if k else "#8E221A")
    m.tube("rubber", smooth_path([(-0.6, 1.47, 0.18), (-0.64, 1.3, 0.12), (-0.6, 1.1, 0.03), (-0.6, 0.95, 0.0)], 5), 0.005, 6)
    m.box("plastic", (0.12, 0.08, 0.012), (-0.6, 0.93, 0.006), bevel=0.003, color="#C9C5BA")
    m.collide((0.95, 0.85, 2.1), (0, 0.425, 1.03))


@piece(far=30)
def sk_curtain(m):
    """Ward curtain 2.2 m along Z, half drawn, on a rail from the wall at z=0 with a dropper to a 3.2 m ceiling."""
    m.rod("steel_clean", (0, 2.3, 0), (0, 2.3, 2.2), 0.012, seg=12, caps=True)
    m.cyl("steel_clean", 0.035, 0.012, (0, 2.3, 0), rx(90), seg=20)
    for z in (1.1, 2.16):
        m.rod("steel_clean", (0, 2.3, z), (0, 3.2, z), 0.008, seg=10)
        m.cyl("steel_clean", 0.03, 0.01, (0, 3.19, z), seg=18)
    f = lambda u, v: ((0.05 + 0.012 * v) * math.sin(38 * u) + 0.012 * math.sin(3 * v + 11 * u), 2.262 - 1.95 * v, 0.03 + 1.3 * u + 0.012 * math.sin(76 * u))
    m.sheet("cloth", f, 132, 6, color="#8FB0A6")
    for k in range(13):  # hooks at the tops of the folds
        u = (k + 0.5) * math.pi / 38
        if u < 1:
            x, y, z = f(u, 0)
            m.tube("steel_clean", [(x, y, z), (x * 0.4, 2.29, z), (0, 2.314, z), (-0.014, 2.3, z)], 0.0025, 5)


@piece()
def sk_dish_4(m):
    """Dish 4 m across on a yoke, looking up 35 degrees to +Z. Base at y=0."""
    m.cyl("white", 0.5, 0.05, seg=32, bevel=0.01)
    for k in range(8):
        a = math.pi * k / 4
        m.cyl("steel_dark", 0.03, 0.03, (0.43 * math.cos(a), 0.05, 0.43 * math.sin(a)), seg=6)
    m.cyl("white", 0.32, 0.75, seg=32)
    m.lathe("steel_dark", [(0.32, 0.68), (0.37, 0.7), (0.37, 0.78), (0.32, 0.8)], seg=32)
    m.box("white", (1.3, 0.2, 0.5), (0, 0.9, -0.05), bevel=0.02)
    r, o = rx(55), np.array([0, 2.0, 0])
    piv = np.array([0, 1.72, -0.2])
    for s in (-1, 1):
        m.prism("white", [(-0.3, 0.8), (0.2, 0.8), (-0.05, 1.85), (-0.35, 1.85)], 0.08, (s * 0.58 - 0.04, 0, 0), Q.UPX)
        m.rod("steel_dark", (s * 0.5, piv[1], piv[2]), (s * 0.68, piv[1], piv[2]), 0.09, seg=24, caps=True)
    m.rod("steel_dark", (-0.55, piv[1], piv[2]), (0.55, piv[1], piv[2]), 0.06, seg=18)
    m.cyl("white", 0.42, 0.34, o + r @ np.array([0, -0.38, 0]), r, seg=32, r2=0.6)
    m.lathe("white", [(0.0, -0.16), (0.4, -0.13), (1.35, 0.2), (2.0, 0.56), (2.04, 0.6), (2.0, 0.6), (1.35, 0.26), (0.7, 0.065), (0, 0)], o, r, seg=64, crease=60)
    for k in range(12):  # ribs behind
        q = r @ ry(30 * k)
        m.prism("white", [(0.4, -0.3), (0.5, -0.3), (1.9, 0.44), (1.85, 0.47), (1.35, 0.2), (0.42, -0.125)], 0.02, o + q @ np.array([-0.01, 0, 0]), q @ Q.UPX, color=0.85)
    m.rod("steel_dark", (0, 0.98, 0.2), o + r @ np.array([0, -0.1, 0.75]), 0.05, seg=16)
    m.rod("steel_clean", (0, 1.2, 0.35), o + r @ np.array([0, 0.02, 0.8]), 0.028, seg=14)
    for k in range(3):
        a = 2 * math.pi * k / 3
        m.rod("steel_dark", o + r @ np.array([1.5 * math.cos(a), 0.31, 1.5 * math.sin(a)]), o + r @ np.array([0, 1.7, 0]), 0.025, seg=12)
    m.cyl("orange", 0.14, 0.32, o + r @ np.array([0, 1.55, 0]), r, seg=28, bevel=0.02)
    m.lathe("steel_dark", [(0.09, 1.42), (0.05, 1.55), (0, 1.55)], o, r, seg=24)
    m.tube("rubber", smooth_path([o + r @ np.array([0, -0.38, -0.2]), (0.12, 1.3, -0.5), (0.2, 0.9, -0.42), (0.25, 0.4, -0.38), (0.3, 0.06, -0.4)], 6), 0.018, 8)
    m.collide((1.4, 2.2, 1.0), (0, 1.1, 0)).collide((3.4, 0.3, 3.4), o + r @ np.array([0, 0.35, 0]), r)


for _n, _m in KIT.pieces.items():
    Q.trim(_m, None if _n.startswith(("sk_box_", "sk_walk", "sk_deck", "sk_stair", "sk_beam", "sk_front", "sk_end", "sk_air", "sk_arm")) else 0.0, 0.0 if _n.startswith(AGAINST) else None)
    fold(_m, ("cloth", "timber_pale", "timber_dark", "steel") if _n.startswith("sk_box_") else ("cloth", "steel", "steel_bright") if _n.startswith(("sk_front_", "sk_end_")) else ())
