"""Walls, roofs, openings and plain furniture for the north side of Scale Street: bunkhouses, committee room, Harrow office.

Lighter than the kit's walls, which come in four-metre panels. Not a part of its own: homes, committee and office call it.
A wall runs along X or Z on the line `c`, is 0.3 m thick and has a face of its own on each side:
"+" is the side towards +Z (or +X), "-" the other.
"""
import math

import numpy as np

from ..kit.mesh import I3, SANS, rx, ry, rz
from ..kits import harrow as H
from ..kits.props_stackhouse import Mesh, trim
from ..vantry import goods as VG

T = 0.3
YEL, OLD = H.YEL, H.OLD
HAND = "../../print/fonts/Kalam-Bold.ttf"      # lettering painted by hand
G = VG.G                                        # takes any colour
CREAM, INK = "#D8CDB4", "#2B2622"


def keep(p, name, m, **how):
    """own_mesh() without the triangles that have no size, such as the middles of round caps."""
    p.own_mesh(name, trim(m), **how)


def turned(m, at, yaw, draw, *a, **k):
    """`draw` makes something at the origin with its front to +Z; this puts it where it belongs."""
    b = Mesh()
    draw(b, *a, **k)
    m.merge(b, at, ry(yaw))
    return m


# ---------------------------------------------------------------- walls
def _ribbed(put, u0, u1, v0, v1, mat, color, full):
    put(mat, u0, u1, v0, v1, 0, 0.13, color)
    n = max(1, round((u1 - u0) / 0.5))
    for i in range(n if u1 - u0 > 0.5 else 0):
        u = u0 + (u1 - u0) * (i + 0.5) / n
        put(mat, u - 0.07, u + 0.07, v0, v1, 0.12, 0.16, color * 1.12)


def _lined(put, u0, u1, v0, v1, mat, color, full):
    """Painted boards: dark to the waist, pale above, with a rail between. Heights are from the foot of the wall."""
    foot, waist = full[0], full[0] + 1.15
    low, high = mat
    if v0 < waist:
        put(low[0], u0, u1, v0, min(v1, waist), 0, 0.15, low[1])
    if v1 > waist:
        put(high[0], u0, u1, max(v0, waist), v1, 0, 0.145, high[1])
    if v0 <= waist - 0.02 and v1 >= waist + 0.02:
        put("timber_dark", u0, u1, waist - 0.02, waist + 0.035, 0, 0.175, 1.0)
    if v0 <= foot + 0.01:
        put("black", u0, u1, foot, foot + 0.12, 0, 0.168, 1.0)


def _plain(put, u0, u1, v0, v1, mat, color, full):
    put(mat, u0, u1, v0, v1, 0, 0.15, color)


# what a face of a wall is made of: (how, material, colour)
FACES = {
    "yard": (_ribbed, "wall_panel_dark", 0.72),
    "rust": (_ribbed, "plate_rust", 0.8),
    "ochre": (_ribbed, "yellow", 0.5),
    "brick": (_plain, "brick_dark", 1.25),
    "concrete": (_plain, "concrete", 0.62),
    "bunk": (_lined, (("teal", 0.95), ("plaster", 0.92)), 1.0),
    "mess": (_lined, (("green", 1.25), ("plaster", 0.98)), 1.0),
    "hall": (_lined, (("timber", 0.62), ("plaster", 0.86)), 1.0),
    "office": (_lined, (("timber_dark", 1.25), ("plaster_white", 0.72)), 1.0),
    "wash": (_plain, "tile_white", 0.85),
}


def wall(m, axis, a, b, c, y0, y1, plus, minus, holes=(), solid=True):
    """`holes` are (middle, width, bottom, top), bottom and top from y0."""
    def box(mat, u0, u1, v0, v1, n0, n1, color, s):
        x = (u0, u1, v0, v1, n0, n1) if axis == "x" else (n0, n1, v0, v1, u0, u1)
        hid = ("-" if s > 0 else "+") + ("z" if axis == "x" else "x")      # never seen: what lies against the rest of the wall
        m.slab(mat, *x, bevel=0, color=color, skip=hid + ("-y+y" if u1 - u0 < 0.2 else ""))
    bits, at = [], a
    for mid, w, lo, hi in sorted(holes):
        bits.append((at, mid - w / 2, y0, y1))
        if lo > 0:
            bits.append((mid - w / 2, mid + w / 2, y0, y0 + lo))
        if y0 + hi < y1:
            bits.append((mid - w / 2, mid + w / 2, y0 + hi, y1))
        at = mid + w / 2
    bits.append((at, b, y0, y1))
    for u0, u1, v0, v1 in bits:
        if u1 - u0 < 0.01:
            continue
        for s, face in ((1, plus), (-1, minus)):
            how, mat, color = FACES[face]
            put = lambda mt, p, q, r, t, n0, n1, col, s=s: box(mt, p, q, r, t, *((c + n0, c + n1) if s > 0 else (c - n1, c - n0)), col, s)
            how(put, u0, u1, v0, v1, mat, color, (y0, y1))
        if solid:
            x = (u0, u1, v0, v1, c - T / 2, c + T / 2) if axis == "x" else (c - T / 2, c + T / 2, v0, v1, u0, u1)
            m.collide((x[1] - x[0], x[3] - x[2], x[5] - x[4]), ((x[0] + x[1]) / 2, (x[2] + x[3]) / 2, (x[4] + x[5]) / 2))
    return m


def _along(axis, u, y, c):
    """Where a fitting stands, and its turn: local X along the wall, local Z towards "+"."""
    return ((u, y, c), I3) if axis == "x" else ((c, y, u), ry(90))


def doorway(m, axis, u, c, y, w=1.4, h=2.3, mat="yellow", color=YEL, sill=True):
    """Frame on both faces of an opening, and a worn plate across its floor."""
    d = Mesh()
    for s in (-1, 1):
        d.box(mat, (0.12, h + 0.12, 0.4), (s * (w / 2 + 0.05), (h + 0.12) / 2, 0), bevel=0, color=color)
    for s in (-1, 1):   # with a slot between for a sliding leaf
        d.box(mat, (w + 0.22, 0.13, 0.1), (0, h + 0.055, s * 0.16), bevel=0, color=color)
    if sill:
        d.box("steel_dark", (w, 0.03, 0.34), (0, -0.007, 0), bevel=0)
    at, r = _along(axis, u, y, c)
    m.merge(d, at, r)


def window(m, axis, u, c, y, w, lo, hi, pane="glass_clear", bars=2, mat="steel_dark", color=1.0, out=1, curtain=None, solid=True):
    """Framed window filling an opening. `pane` may be a lit material for a room nobody sees into; `curtain` is its colour, drawn half shut."""
    d, h = Mesh(), hi - lo
    d.box(pane, (w, h, 0.02), (0, lo + h / 2, 0), bevel=0, color=1.0)
    for yy in (lo, hi):
        d.box(mat, (w + 0.16, 0.1, 0.38), (0, yy, 0), bevel=0, color=color)
    for s in (-1, 1):
        d.box(mat, (0.1, h + 0.08, 0.36), (s * (w / 2 + 0.01), lo + h / 2, 0), bevel=0, color=color)
    for i in range(1, bars):
        d.box(mat, (0.05, h, 0.07), (-w / 2 + w * i / bars, lo + h / 2, 0), bevel=0, color=color)
    d.box(mat, (w, 0.05, 0.06), (0, lo + h * 0.68, 0), bevel=0, color=color)
    d.box(mat, (w + 0.3, 0.05, 0.14), (0, lo - 0.03, out * 0.22), bevel=0, color=color)
    if curtain:
        for s in (-1, 1):
            f = lambda p, q, s=s: (s * (w / 2 - 0.02 - w * 0.3 * p), lo + 0.04 + (h - 0.08) * q, out * (0.05 + 0.02 * math.sin(22 * p)))
            d.sheet("cloth", f, 10, 1, curtain)
    if solid:
        d.collide((w, h, T), (0, lo + h / 2, 0))
    at, r = _along(axis, u, y, c)
    m.merge(d, at, r)


def slab(m, x0, x1, z0, z1, y, mat, color=1.0, thick=0.3, under="concrete", edge=None):
    """Floor with its top at y and a plain underside."""
    m.slab(under, x0, x1, y - thick, y - 0.03, z0, z1, bevel=0, color=edge or 0.6)
    m.slab(mat, x0, x1, y - 0.03, y, z0, z1, bevel=0, color=color)
    m.collide((x1 - x0, thick, z1 - z0), ((x0 + x1) / 2, y - thick / 2, (z0 + z1) / 2))


def roof(m, x0, x1, low, high, mat="wall_panel_dark", color=0.62, under="timber_dark", ribs=1.0, patches=()):
    """One plane of sheet roof from its eaves `low` (z, y) up to `high`, ribbed, boarded underneath. `patches` are ribs' numbers in rust."""
    (z0, y0), (z1, y1) = low, high
    L, a = math.hypot(z1 - z0, y1 - y0), math.atan2(y1 - y0, abs(z1 - z0))
    r = rx(math.degrees(a) * (1 if z0 > z1 else -1))
    mid = np.array([(x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2])
    m.box(under, (x1 - x0 - 0.04, 0.06, L), mid + r @ np.array([0, -0.05, 0]), r, bevel=0, color=0.9)
    n = round((x1 - x0) / ribs)
    w = (x1 - x0) / n
    for i in range(n):
        x = x0 + w * (i + 0.5)
        m.box("rust" if i in patches else mat, (w, 0.05, L + 0.06), (x, mid[1], mid[2]), r, bevel=0, color=color * (0.94 + 0.12 * (i * 7 % 5) / 4))
        m.box("steel_dark", (0.07, 0.05, L + 0.06), np.array([x - w / 2 + 0.035, mid[1], mid[2]]) + r @ np.array([0, 0.045, 0]), r, bevel=0, color=0.9)
    m.collide((x1 - x0, 0.2, L), mid + r @ np.array([0, -0.06, 0]), r)


def gable(m, x0, x1, c, y, top, along="x", mat="brick_dark", color=1.25, t=T):
    """Triangle that closes a wall up to a ridge. Across X at z = c, or across Z at x = c."""
    o = [(x0, 0), (x1, 0), ((x0 + x1) / 2, -(top - y))]
    if along == "x":
        m.prism(mat, o, t, (0, y, c - t / 2), rx(90), color=color)
    else:
        m.prism(mat, o, t, (c - t / 2, y, 0), np.array([[0, 1, 0], [0, 0, -1], [1, 0, 0]], float), color=color)


def sign(m, text, size, at, yaw=0.0, wide=1.0, track=0.15, board="#22332C", ink="#E6DFC8", lamps=2, font=SANS, pad=0.4, frame="timber_dark"):
    """Painted board on a wall with lamps on arms over it. `at` is the middle of its back."""
    t = Mesh().text(G, text, size, depth=0.008 if size > 0.4 else 0, track=track, font=font, color=ink)
    pos = np.vstack([q[0] for q in t.parts[G]])
    lo, hi = pos.min(0), pos.max(0)
    w, h = (hi[0] - lo[0]) * wide, hi[1] - lo[1]
    d = Mesh()
    d.box(frame, (w + size * 2 * pad + 0.14, h + size * 2 * pad + 0.14, 0.07), (0, 0, 0.035), bevel=0)
    d.box(G, (w + size * 2 * pad, h + size * 2 * pad, 0.03), (0, 0, 0.065), bevel=0, color=board)
    d.merge(t, (-(lo[0] + hi[0]) / 2 * wide, -(lo[1] + hi[1]) / 2, 0.0805), scale=(wide, 1, 1))
    top = h / 2 + size * pad + 0.07
    for i in range(lamps):
        x = (w + size) * ((i + 0.5) / lamps - 0.5)
        d.tube("steel_dark", [(x, top - 0.1, 0.03), (x, top + 0.28, 0.06), (x, top + 0.36, 0.3), (x, top + 0.3, 0.55)], 0.018, seg=5)
        d.lathe("steel_dark", [(0.15, 0), (0.05, 0.1), (0, 0.12)], (x, top + 0.18, 0.55), rx(-18), seg=10)
        d.lathe("steel_dark", [(0, 0.1), (0.05, 0.09), (0.145, 0.0)], (x, top + 0.18, 0.55), rx(-18), seg=10)
        d.sphere("lamp_warm", 0.05, (x, top + 0.21, 0.55), 8, 5)
    m.merge(d, at, ry(yaw))
    return w, h


# ---------------------------------------------------------------- lamps and heat
def pendant(m, at, drop, color="#2F5A4A", r=0.24):
    """Enamelled shade on a rod `drop` long from the ceiling at `at`."""
    x, y, z = at
    y1 = y - drop
    m.rod("steel_dark", (x, y1 + 0.2, z), (x, y, z), 0.012, seg=5)
    m.lathe(G, [(r, 0), (r * 0.9, 0.06), (r * 0.3, 0.17), (0.04, 0.22), (0, 0.22)], (x, y1, z), seg=14, color=color, crease=60)
    m.lathe(G, [(0, 0.2), (r * 0.28, 0.16), (r * 0.88, 0.05), (r, 0)], (x, y1, z), seg=14, color="#E8E0CC", crease=60)
    m.sphere("lamp_warm", 0.055, (x, y1 + 0.05, z), 8, 5)


def heater(m, at, yaw=0.0, w=1.2):
    """Ribbed radiator under a window, back at z = 0."""
    d = Mesh()
    n = int(w / 0.12)
    for i in range(n):
        d.box(G, (0.09, 0.6, 0.11), (-w / 2 + w * (i + 0.5) / n, 0.42, 0.1), bevel=0.02, color="#A9A291")
    d.rod("steel_dark", (-w / 2 - 0.06, 0.18, 0.1), (w / 2 + 0.06, 0.18, 0.1), 0.02, seg=6)
    d.rod("steel_dark", (w / 2 + 0.06, 0.0, 0.1), (w / 2 + 0.06, 0.2, 0.1), 0.02, seg=6)
    d.collide((w, 0.75, 0.2), (0, 0.38, 0.1))
    m.merge(d, at, ry(yaw))


# ---------------------------------------------------------------- furniture, front to +Z
def quilt(m, at, l, w, colors, drop=0.2):
    """Bedspread in squares, hanging over the front edge. `at` is the middle of the mattress top."""
    x, y, z = at
    nu, nv = 10, 7
    pick = lambda a, b: colors[(min(int(a * 5), 4) + 2 * min(int(b * 4), 3)) % len(colors)]
    span = w + drop
    def f(u, v):
        q = span * v
        return (x - l / 2 + l * u, y + 0.012 * math.sin(9 * u + 5 * v) - max(0, q - w) * 0.98 - 0.012 * math.sin(17 * u) * (q > w), z - w / 2 + min(q, w) + 0.03 * (q > w))
    m.sheet("cloth", f, nu, nv, pick)


def bunk(m, colors=(("#5F7F9A", "#39516B"), ("#8A4B32", "#B98A54")), frame="#4B5A50", ladder=1):
    """Two-high bunk made in the yard from pipe and plate, 2.05 x 0.9 m, long side to +Z. Lighter than hp_bunk, for beds nobody asks for."""
    for x in (-1.0, 1.0):
        for z in (-0.42, 0.42):
            m.box(G, (0.06, 1.85, 0.06), (x, 0.925, z), bevel=0, color=frame)
        for y in (0.68, 1.8):
            m.box(G, (0.04, 0.04, 0.8), (x, y, 0), bevel=0, color=frame)
    for k, y in enumerate((0.34, 1.36)):
        m.box(G, (2.0, 0.08, 0.84), (0, y, 0), bevel=0, color=frame)
        m.box("linen", (1.94, 0.13, 0.8), (0, y + 0.105, 0), bevel=0.03, color=0.85)
        quilt(m, (0.26, y + 0.185, 0), 1.4, 0.82, colors[k])
        m.box("linen", (0.36, 0.1, 0.56), (-0.72, y + 0.22, 0), rz(6), bevel=0.045)
    for z in (0.44,):
        m.box(G, (1.1, 0.04, 0.03), (-0.3, 1.68, z), bevel=0, color=frame)
    for i in range(5):
        m.box("steel", (0.34, 0.025, 0.022), (ladder * 0.8, 0.3 + 0.28 * i, 0.47), bevel=0)
    for x in (0.64, 0.96):
        m.box(G, (0.03, 1.75, 0.03), (ladder * x, 0.9, 0.47), bevel=0, color=frame)
    m.collide((2.06, 1.85, 0.9), (0, 0.925, 0))


def boots(m, at, yaw=0.0, color="#3A3A38", s=1.0):
    """A pair of work boots, toes to +Z."""
    b = Mesh()
    for x in (-0.07, 0.07):
        b.box(G, (0.1, 0.025, 0.28), (x, 0.0125, 0.03), bevel=0, color=INK)
        b.box(G, (0.095, 0.1, 0.27), (x, 0.07, 0.03), bevel=0.03, color=color)
        b.cyl(G, 0.055, 0.17, (x, 0.1, -0.045), seg=8, r2=0.06, caps=False, color=color)
        b.cyl(G, 0.05, 0.002, (x, 0.24, -0.045), seg=8, color=INK)
    m.merge(b, at, ry(yaw), s)


def mess_table(m, seed=0):
    """Table for eight with fixed benches, 2.4 m, laid and half eaten. Lighter than hp_table."""
    table(m, 2.4, 0.85, "steel")
    for s in (-1, 1):
        for k in (-1, 1):
            m.box("timber", (2.4, 0.04, 0.16), (0, 0.455, s * 0.78 + 0.0875 * k), bevel=0, color=0.9 + 0.06 * k)
        for x in (-0.9, 0.9):
            m.box("yellow", (0.06, 0.43, 0.28), (x, 0.215, s * 0.78), bevel=0, color=YEL)
    for x in (-0.9, 0.9):
        m.box("yellow", (0.06, 0.06, 1.5), (x, 0.12, 0), bevel=0, color=YEL)
    g, y = np.random.default_rng(seed), 0.76
    for i in range(6):
        x, z = -0.85 + 0.85 * (i % 3) + 0.12 * (g.random() - 0.5), (0.24, -0.24)[i // 3]
        if g.random() < 0.85:
            m.lathe(G, [(0, y), (0.05, y), (0.095, y + 0.05), (0.085, y + 0.05), (0.06, y + 0.025), (0, y + 0.025)], (x, 0, z), seg=10, color=("#D9D2C0", "#8E3B2C", "#5F7F9A")[g.integers(3)])
            m.cyl(G, 0.07, 0.002, (x, y + 0.034, z), seg=10, color=("#7A4A22", "#B5843C")[g.integers(2)])
        mug(m, (x + 0.2, y, z * 0.7), 360 * g.random(), ("#C9C2B4", "#A8392B", "#3F6B58")[g.integers(3)])
    VG.place(m, "kettle", (0.1, y, 0.03), 35 + 90 * seed, "#3E5F78")
    VG.place(m, "loaf", (-0.4, y, 0.02), 20)
    m.collide((2.4, 0.48, 1.9), (0, 0.24, 0))


def bed_side(m):
    """For a bunk a visitor may use: a clean sheet turned down, a lamp on the post and a book left open."""
    m.box("linen", (0.2, 0.012, 0.8), (-0.4, 0.535, 0), bevel=0)
    m.box("steel_dark", (0.05, 0.05, 0.1), (-0.95, 1.0, -0.34), bevel=0)
    m.lathe(G, [(0.06, 0), (0.03, 0.07), (0, 0.09)], (-0.9, 0.93, -0.25), rz(25), 10, "#C98A2E")
    m.sphere("lamp_warm", 0.025, (-0.9, 0.94, -0.25), 8, 5)
    for sx in (-1, 1):
        m.box(G, (0.1, 0.01, 0.15), (0.3 + 0.05 * sx, 0.55, 0.1), rz(6 * sx), bevel=0, color=CREAM)


def lockers(m, n=3, colors=("#3F5F66",), names=(), seed=0):
    """Row of steel lockers 0.4 m wide, backs at z = 0. Some carry a name card, one a picture, and boots stand on top."""
    w = 0.4
    m.box("steel_dark", (w * n, 0.1, 0.42), (0, 0.05, 0.23), bevel=0)
    m.box(G, (w * n, 1.8, 0.46), (0, 1.0, 0.23), bevel=0, color="#353C3E")
    for i in range(n):
        x = -w * n / 2 + w * (i + 0.5)
        m.box(G, (w - 0.02, 1.74, 0.02), (x, 1.0, 0.47), bevel=0, color=colors[i % len(colors)])
        for k in range(3):
            m.box("black", (0.2, 0.012, 0.004), (x, 1.62 + 0.035 * k, 0.481), bevel=0)
        m.box("steel_bright", (0.025, 0.12, 0.025), (x + 0.14, 1.05, 0.49), bevel=0)
        m.box(G, (0.13, 0.05, 0.003), (x, 1.5, 0.482), bevel=0, color=CREAM)
        if i < len(names):
            m.text(G, names[i], 0.022, (x, 1.489, 0.485), depth=0, color=INK)
    m.collide((w * n, 1.95, 0.5), (0, 0.975, 0.25))


def table(m, l=1.6, w=0.8, top="timber", leg=(0.3, 0.3, 0.3), h=0.76):
    m.box(top, (l, 0.045, w), (0, h - 0.022, 0), bevel=0.01)
    m.box("steel_dark", (l - 0.16, 0.06, w - 0.16), (0, h - 0.075, 0), bevel=0)
    for sx in (-1, 1):
        for sz in (-1, 1):
            m.box("steel_dark", (0.05, h - 0.05, 0.05), (sx * (l / 2 - 0.09), (h - 0.05) / 2, sz * (w / 2 - 0.09)), bevel=0)
    m.collide((l, h, w), (0, h / 2, 0))


def chair(m, color="#7A5C43", arms=False):
    """Plain chair, somebody sitting in it faces +Z."""
    for x in (-0.19, 0.19):
        m.box("steel_dark", (0.03, 0.44, 0.03), (x, 0.22, 0.18), bevel=0)
        m.box("steel_dark", (0.03, 0.9, 0.03), (x, 0.45, -0.2), rx(-5), bevel=0)
        if arms:
            m.box("steel_dark", (0.03, 0.22, 0.03), (x * 1.25, 0.55, 0.14), bevel=0)
            m.box("timber_dark", (0.05, 0.03, 0.4), (x * 1.25, 0.67, 0.0), bevel=0)
    m.box(G, (0.43, 0.045, 0.42), (0, 0.455, 0), bevel=0, color=color)
    m.box(G, (0.43, 0.26, 0.03), (0, 0.76, -0.225), rx(-5), bevel=0, color=color)
    m.collide((0.44, 0.9, 0.46), (0, 0.45, -0.02))


def pew(m, l=5.0, color=0.9):
    """Long plank bench with a back; people on it face +Z."""
    n = max(2, round(l / 1.7) + 1)
    for i in range(n):
        x = -l / 2 + 0.12 + (l - 0.24) * i / (n - 1)
        m.box("steel_dark", (0.06, 0.42, 0.42), (x, 0.21, 0), bevel=0)
        m.box("steel_dark", (0.06, 0.5, 0.05), (x, 0.65, -0.225), rx(-8), bevel=0)
    for z in (-0.11, 0.11):
        m.box("timber", (l, 0.04, 0.205), (0, 0.44, z), bevel=0.008, color=color)
    m.box("timber", (l, 0.2, 0.03), (0, 0.76, -0.215), rx(-8), bevel=0.008, color=color)
    m.collide((l, 0.46, 0.46), (0, 0.23, 0)).collide((l, 0.45, 0.1), (0, 0.66, -0.23))


def stool(m, color="#8E2F22", h=0.72):
    m.cyl("steel_dark", 0.19, 0.03, seg=12)
    m.cyl("steel", 0.03, h - 0.08, (0, 0.03, 0), seg=8, caps=False)
    m.lathe("steel_dark", [(0.14, 0.24), (0.16, 0.24), (0.16, 0.265), (0.14, 0.265)], seg=12)
    m.lathe(G, [(0, h - 0.08), (0.17, h - 0.07), (0.185, h - 0.03), (0.16, h), (0, h)], seg=12, color=color, crease=60)
    m.collide((0.34, h, 0.34), (0, h / 2, 0))


def armchair(m, color="#6B452F"):
    """Seat out of some old ship, on a welded foot."""
    m.box("steel_dark", (0.6, 0.06, 0.6), (0, 0.03, 0), bevel=0)
    m.box("steel_dark", (0.2, 0.26, 0.2), (0, 0.18, 0), bevel=0)
    m.box("leather", (0.62, 0.17, 0.6), (0, 0.385, 0.03), bevel=0.05, color=1.1)
    m.box("leather", (0.6, 0.72, 0.16), (0, 0.78, -0.28), rx(-12), bevel=0.05, color=1.1)
    m.box("leather", (0.4, 0.2, 0.12), (0, 1.18, -0.36), rx(-12), bevel=0.04, color=0.9)
    for s in (-1, 1):
        m.box("steel_dark", (0.05, 0.3, 0.05), (s * 0.35, 0.48, -0.1), bevel=0)
        m.box("leather", (0.09, 0.06, 0.46), (s * 0.35, 0.64, 0.02), bevel=0.02, color=0.8)
    m.collide((0.78, 0.5, 0.7), (0, 0.25, 0)).collide((0.7, 1.2, 0.25), (0, 0.6, -0.3))


def cabinet(m, labels, colors=("#4E5A50",), open_=()):
    """Row of four-drawer filing cabinets 0.5 m wide, backs at z = 0, each with the name of what is in it. `open_` are (cabinet, drawer) pulled out."""
    n, w = len(labels), 0.5
    for i, name in enumerate(labels):
        x = -w * n / 2 + w * (i + 0.5)
        c = colors[i % len(colors)]
        m.box(G, (w - 0.01, 1.34, 0.56), (x, 0.67, 0.28), bevel=0, color=c)
        for k in range(4):
            y, out = 0.18 + 0.32 * k, 0.3 if (i, k) in open_ else 0.0
            m.box(G, (w - 0.05, 0.29, 0.02), (x, y, 0.57 + out), bevel=0, color=c)
            m.box("steel_bright", (0.14, 0.02, 0.025), (x, y - 0.03, 0.59 + out), bevel=0)
            m.box(G, (0.12, 0.045, 0.004), (x, y + 0.07, 0.581 + out), bevel=0, color=CREAM)
            if out:
                for s in (-1, 1):
                    m.box(G, (0.012, 0.2, out), (x + s * (w / 2 - 0.05), y - 0.03, 0.56 + out / 2), bevel=0, color=c)
                m.box(G, (w - 0.12, 0.012, out), (x, y - 0.12, 0.56 + out / 2), bevel=0, color=c)
                for j in range(7):
                    m.box(G, (w - 0.14, 0.22, 0.012), (x, y + 0.005, 0.585 + out * (j + 0.3) / 7), rx(-4), bevel=0, color=("#C9A36A", CREAM, "#B5845A")[j % 3])
        m.box(G, (0.36, 0.085, 0.004), (x, 1.245, 0.584 + (0.3 if (i, 3) in open_ else 0)), bevel=0, color=CREAM)
        m.text(G, name, 0.045, (x, 1.223, 0.587 + (0.3 if (i, 3) in open_ else 0)), depth=0, color=INK)
    m.collide((w * n, 1.34, 0.6), (0, 0.67, 0.3))


def shelf(m, w, at, goods, seed=1, rot=I3, d=0.26):
    """Board on two brackets with small things on it: names from vantry/goods.py with their colours."""
    b = Mesh()
    b.box("timber", (w, 0.03, d), (0, 0, d / 2), bevel=0.005)
    for s in (-1, 1):
        b.box("steel_dark", (0.025, 0.16, 0.02), (s * (w / 2 - 0.12), -0.09, 0.01), bevel=0)
        b.box("steel_dark", (0.02, 0.02, d * 0.9), (s * (w / 2 - 0.12), -0.03, d * 0.45), bevel=0)
    g = np.random.default_rng(seed)
    for i, (n, c) in enumerate(goods):
        VG.place(b, n, (-w / 2 + w * (i + 0.5) / len(goods), 0.015, d * 0.5 + 0.02 * g.random()), 30 * (g.random() - 0.5), c)
    m.merge(b, at, rot)


def picture(m, at, yaw=0.0, w=0.5, h=0.38, kind=0, frame="timber_dark"):
    """Framed photograph: people in a row, a ship on a slip, a face, or the gate in the snow-grey light. Back at z = 0."""
    d = Mesh()
    d.box(frame, (w + 0.07, h + 0.07, 0.03), (0, 0, 0.015), bevel=0.006)
    d.box(G, (w, h, 0.004), (0, 0, 0.032), bevel=0, color="#B9AE97")
    z = 0.0355
    d.box(G, (w, h * 0.35, 0.002), (0, -h * 0.325, z), bevel=0, color="#6E6658")
    dark = "#3A342C"
    if kind == 0:
        n = max(4, int(w / 0.085))
        for i in range(n):
            x, t = -w * 0.42 + w * 0.84 * i / (n - 1), h * (0.0 + 0.05 * ((i * 5) % 3))
            u, top, c = w * 0.42 / n, h * (0.02 + 0.03 * ((i * 7) % 3)) + t / 2, (dark, "#57503F", "#484236")[i % 3]
            foot = -h * (0.44 - 0.025 * ((i * 3) % 5))
            k = z + 0.0004 * (1 + i % 3)     # shoulder to shoulder, one a little before the next
            VG.flat(d, G, [(x - u * 0.6, foot), (x + u * 0.62, foot), (x + u * 0.66, -h * 0.2), (x + u * 1.05, -h * 0.16), (x + u, top - h * 0.1), (x + u * 0.7, top - h * 0.03),
                           (x + u * 0.2, top), (x - u * 0.2, top), (x - u * 0.7, top - h * 0.03), (x - u, top - h * 0.1), (x - u * 1.05, -h * 0.16), (x - u * 0.66, -h * 0.2)], 0.005, (0, 0, k - 0.003), color=c)
            a = min(u * 0.66, h * 0.1)
            y = top + a * 0.8
            VG.flat(d, G, [(x + a * math.cos(q) * 0.82, y + a * math.sin(q) * 1.1) for q in np.linspace(0, 2 * math.pi, 11)[:-1]], 0.0026, (0, 0, k), color="#8E8068")
            if i % 3 != 1:                   # a cap or a helmet
                VG.flat(d, G, [(x - a * 1.05, y + a * 0.35), (x + a * 1.05, y + a * 0.35), (x + a * 0.75, y + a * 1.15), (x - a * 0.75, y + a * 1.15)], 0.003, (0, 0, k), color=c if i % 2 else "#A59A80")
    elif kind == 1:
        VG.flat(d, G, [(-w * 0.42, -h * 0.16), (w * 0.3, -h * 0.16), (w * 0.43, h * 0.02), (w * 0.28, h * 0.14), (-w * 0.1, h * 0.17), (-w * 0.42, h * 0.1)], 0.003, (0, 0, z), color=dark)
        for i in range(5):
            d.box(G, (0.008, h * 0.6, 0.002), (-w * 0.4 + w * 0.2 * i, h * 0.02, z + 0.003), bevel=0, color="#57503F")
    else:
        d.cyl(G, h * 0.17, 0.002, (0, h * 0.14, z), rx(90), seg=12, color="#8E8068")
        VG.flat(d, G, [(-h * 0.36, -h * 0.5), (h * 0.36, -h * 0.5), (h * 0.25, -h * 0.1), (-h * 0.25, -h * 0.1)], 0.002, (0, 0, z + 0.001), color=dark)
        if kind == 3:
            d.box(G, (h * 0.4, h * 0.1, 0.002), (0, h * 0.27, z + 0.003), bevel=0, color="#A98B3E")
    m.merge(d, at, ry(yaw))


def papers(m, at, n=4, yaw=0.0, color=CREAM, seed=0):
    """Small stack of paper, not quite square."""
    g = np.random.default_rng(seed)
    for i in range(n):
        m.box(G, (0.21, 0.008, 0.29), np.asarray(at, float) + [0, 0.004 + 0.008 * i, 0], ry(yaw + 9 * (g.random() - 0.5)), bevel=0, color=color)


def mug(m, at, yaw=0.0, color="#C9C2B4", hung=False):
    """Tin mug; `hung` by its handle from a hook at `at`."""
    b = Mesh()
    b.cyl(G, 0.042, 0.088, seg=9, color=color)
    b.cyl(G, 0.036, 0.002, (0, 0.0875, 0), seg=9, color="#2B2622")
    b.box(G, (0.035, 0.014, 0.012), (0.058, 0.07, 0), bevel=0, color=color).box(G, (0.035, 0.014, 0.012), (0.058, 0.02, 0), bevel=0, color=color)
    b.box(G, (0.012, 0.064, 0.012), (0.075, 0.045, 0), bevel=0, color=color)
    if hung:
        m.merge(b, np.asarray(at, float) + [0.045, -0.085, 0], rz(80) @ ry(0))
    else:
        m.merge(b, at, ry(yaw))


def plant_pot(m, at, seed=0, s=1.0, color="#9A5A3C"):
    """Something green in a pot: about 300 triangles."""
    g = np.random.default_rng(seed)
    b = Mesh()
    b.lathe(G, [(0, 0), (0.07, 0), (0.095, 0.15), (0.105, 0.15), (0.105, 0.17), (0.085, 0.17), (0, 0.16)], seg=10, color=color)
    for i in range(13):
        a, l, up = 2.4 * i, 0.2 + 0.14 * g.random(), 0.16 + 0.16 * g.random()
        ca, sa = math.cos(a), math.sin(a)
        f = lambda u, v, ca=ca, sa=sa, l=l, up=up: ((l * u) * ca - (v - 0.5) * 0.05 * math.sin(math.pi * min(u + 0.12, 1)) * sa, 0.16 + up * math.sin(2.3 * u) - 0.02 * abs(v - 0.5),
                                                  (l * u) * sa + (v - 0.5) * 0.05 * math.sin(math.pi * min(u + 0.12, 1)) * ca)
        b.sheet("leaf", f, 4, 2, (0.8, 1.0, 0.7), both=False)
    m.merge(b, at, scale=s)


def banner(m, at, w, h, color, lines, yaw=0.0, ink="#EFE6D0", trim="#C9A23E", seed=0):
    """Painted cloth on a pole, hanging from `at` (the middle of the pole) with its words to +Z. `lines` are (text, size, height of the baseline below the top)."""
    d = Mesh()
    d.rod("timber", (-w / 2 - 0.15, 0, 0), (w / 2 + 0.15, 0, 0), 0.03, seg=8)
    wave = lambda x, y: 0.03 * math.sin(3.1 * x + seed) * (y / h) + 0.015 * math.sin(7 * x + 2 * y)
    d.sheet("cloth", lambda u, v: (w * (u - 0.5), -h * v, wave(w * (u - 0.5), h * v)), max(8, int(w * 4)), 6,
            lambda u, v: trim if v > 0.9 or v < 0.06 else color)
    for text, size, down in lines:
        t = Mesh().text(G, text, size, (0, -down, 0), depth=0, font=HAND, color=ink, track=0.05)
        for mat, ps in t.parts.items():   # the paint lies on the cloth's folds
            for i, (p, n, uv, c, ix) in enumerate(ps):
                p = p.copy()
                p[:, 2] = [wave(x, -y) + 0.012 for x, y in p[:, :2]]
                ps[i] = (p, n, uv, c, ix)
        d.merge(t)
    m.merge(d, at, ry(yaw))


def notices(m, at, yaw, sheets, w, h, cols, board="timber", seed=3):
    """Pinboard with printed slips, `at` the middle of its back."""
    d = Mesh()
    d.box("timber_dark", (w + 0.1, h + 0.1, 0.03), (0, 0, 0.015), bevel=0)
    d.box(G, (w, h, 0.02), (0, 0, 0.03), bevel=0, color="#8A6A48")
    g = np.random.default_rng(seed)
    rows = math.ceil(len(sheets) / cols)
    for i, (s, n) in enumerate(sheets):
        x, y = w * ((i % cols + 0.5) / cols - 0.5), h * (0.5 - (i // cols + 0.5) / rows)
        d.printed(s, n, (x + 0.02 * (g.random() - 0.5), y, 0.0405), rz(6 * (g.random() - 0.5)), hold=("one", "two", "tape")[i % 3], pins=i, lean=1 - 2 * (i % 2))
    m.merge(d, at, ry(yaw))
