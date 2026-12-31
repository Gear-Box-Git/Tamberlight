"""Ostrell Bastion kit: low faceted fortress outside, tight sloped rooms inside. No curves in the armour.

Pivots follow the station kit. Rooms are on the 4 m grid but only 3.2 m high, and the walls lean in from
1.25 m up, so anything taller than that must stand TALL (0.42 m) clear of the wall line.
  ob_*     rooms and doors       ob_ex_*  outside parts      ob_p_*  furniture, front to +Z
`armour()` plates any flat four-sided face, so a new fort only needs its corner points.
"""
import math

import numpy as np

from ..kit.materials import MATERIALS
from ..kit.mesh import I3, Mesh, _rgb, rx, ry, smooth_path
from ..kit.place import Kit

KIT = Kit("ostrell")
piece = KIT.piece
H, KNEE, LEAN, TALL = 3.2, 1.25, 0.85, 0.42  # room height, where the wall starts to lean, how far, stand-off
SLOPE = math.degrees(math.atan2(LEAN, H - KNEE))
ROOM = 60  # room parts are never seen from outside, so they stop drawing here
STAND = rx(90)  # turns a flat (x, -y) outline upright, facing +Z


def _paint(base, target):
    """Shared material plus the vertex colour that brings it to a style guide colour."""
    return base, np.minimum(_rgb(target) / _rgb(MATERIALS[base]["color"]), 1.0)


PAINT = {
    "grey": _paint("wall_panel", "#8C8E90"), "mid": _paint("wall_panel_dark", "#6F7274"),
    "belly": _paint("steel_dark", "#2F3133"), "sage": _paint("wall_panel", "#838D82"),
    "sage_dark": _paint("wall_panel_dark", "#5E685F"), "deck": _paint("steel_dark", "#36393B"), "roof": _paint("wall_panel_dark", "#4C5053"),
    "cream": _paint("hangar_panel", "#A2967F"), "seat": _paint("cloth", "#3A3C3D"), "blanket": _paint("cloth", "#5B6250"),
    "webbing": _paint("cloth", "#B7AD92"), "khaki": _paint("cloth", "#7D7053"),
}


def mc(paint):
    return PAINT[paint] if paint in PAINT else (paint, 1.0)


def bx(m, paint, size, at, rot=I3, bevel=0.012, **k):
    mat, c = mc(paint)
    return m.box(mat, size, at, rot, bevel=bevel, color=c, **k)


def sl(m, paint, x0, x1, y0, y1, z0, z1, bevel=0.012, **k):
    mat, c = mc(paint)
    return m.slab(mat, x0, x1, y0, y1, z0, z1, bevel=bevel, color=c, **k)


def plate(m, paint, outline, depth, at=(0, 0, 0), rot=I3, holes=()):
    """Upright plate from an (x, y) outline, front to +Z before `rot`."""
    mat, c = mc(paint)
    f = lambda r: np.asarray(r, float) * [1, -1]
    return m.prism(mat, f(outline), depth, at, rot @ STAND, [f(h) for h in holes], c)


def oct_door(w, h, c=0.28):
    """Doorway outline with cut corners, standing on y=0."""
    return [(-w / 2, 0), (w / 2, 0), (w / 2, h - c), (w / 2 - c, h), (-w / 2 + c, h), (-w / 2, h - c)]


# ---------------------------------------------------------------- armour
def quad_frame(q):
    """Rotation whose X runs along the bottom edge, Y up the face and Z out of it."""
    a, b, _, d = (np.asarray(p, float) for p in q)
    u = (b - a) / np.linalg.norm(b - a)
    n = np.cross(b - a, d - a)
    n /= np.linalg.norm(n)
    return np.column_stack([u, np.cross(n, u), n])


def on_quad(q, s, t):
    a, b, c, d = (np.asarray(p, float) for p in q)
    return (a * (1 - s) + b * s) * (1 - t) + (d * (1 - s) + c * s) * t


def armour(m, q, g, course=2.6, wide=(2.6, 7.0), thick=(0.1, 0.42), tone=(0.5, 0.95), paint="grey", studs=0.05, solid=0.0, back="belly", miss=0.0):
    """Cover a flat face with courses of uneven plates. `q` is bottom left, bottom right, top right, top left
    seen from outside. `solid` adds colliders that thick, behind the face. `miss` is the share of plates gone."""
    q = [np.asarray(p, float) for p in q]
    R = quad_frame(q)
    n = R[:, 2]
    mat, c = mc(back)
    m.add(mat, q, np.tile(n, (4, 1)), [(0, 0), (1, 0), (1, 1), (0, 1)], [(0, 1, 2), (0, 2, 3)], c)
    height = np.linalg.norm((q[3] + q[2] - q[0] - q[1]) / 2)
    width = (np.linalg.norm(q[1] - q[0]) + np.linalg.norm(q[2] - q[3])) / 2
    rows = max(1, round(height / course))
    edge = np.arange(rows + 1) / rows
    edge[1:-1] += (g.random(rows - 1) - 0.5) * 0.45 / rows
    P, N, U, C, I = [], [], [], [], []
    mat, base = mc(paint)
    base = np.ones(3) * base
    for r in range(rows):
        t0, t1 = edge[r], edge[r + 1]
        cuts = [0.0]
        while cuts[-1] < width:
            cuts.append(cuts[-1] + wide[0] + (wide[1] - wide[0]) * g.random() ** 1.6)
        cuts = np.array(cuts) / cuts[-1]
        for s0, s1 in zip(cuts[:-1], cuts[1:]):
            split = [(t0, t1)] if g.random() > 0.22 else [(t0, (t0 + t1) / 2), ((t0 + t1) / 2, t1)]
            for v0, v1 in split:
                if miss and g.random() < miss:
                    continue
                p = np.array([on_quad(q, s, t) for s, t in ((s0, v0), (s1, v0), (s1, v1), (s0, v1))])
                mid = p.mean(0)
                d = p - mid
                ln = np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-6)
                h = thick[0] + (thick[1] - thick[0]) * g.random() ** 1.5
                low = mid + d * (1 - 0.05 / ln)
                top = mid + d * (1 - (0.05 + min(0.07, h * 0.5)) / ln) + n * h
                col = base * (tone[0] + (tone[1] - tone[0]) * g.random()) * (0.6 if g.random() < 0.08 else 1)
                k = len(P)
                P += list(top)
                N += [n] * 4
                for i in range(4):
                    j = (i + 1) % 4
                    sd = np.cross(low[j] - low[i], top[i] - low[i])
                    P += [low[i], low[j], top[j], top[i]]
                    N += [sd / max(np.linalg.norm(sd), 1e-9)] * 4
                for a in range(5):
                    o = k + 4 * a
                    I += [(o, o + 1, o + 2), (o, o + 2, o + 3)]
                U += [((x - q[0]) @ R[:, 0], -(x - q[0]) @ R[:, 1]) for x in P[k:]]
                C += [col] * 20
                if g.random() < studs:
                    bx(m, "belly" if g.random() < 0.5 else "mid", (0.5 + 1.4 * g.random(), 0.35 + 0.3 * g.random(), 0.7),
                       mid + n * h, R, bevel=0, skip="-z")
    if P:
        m.add(mat, P, N, U, I, np.array(C))
    if solid:
        for i in range(3):
            w = np.linalg.norm(on_quad(q, 1, (i + 0.5) / 3) - on_quad(q, 0, (i + 0.5) / 3))
            m.collide((w, height / 3, solid), on_quad(q, 0.5, (i + 0.5) / 3) - n * solid / 2, R)
    return m


def slits(m, q, t, s0, s1, g, lit=0.8):
    """A row of narrow lit windows across a face, at height `t` of it."""
    R, a, b = quad_frame(q), on_quad(q, s0, t), on_quad(q, s1, t)
    L = np.linalg.norm(b - a)
    bx(m, "belly", (L + 0.8, 1.3, 0.5), (a + b) / 2 + R[:, 2] * 0.25, R, bevel=0, skip="-z")
    bx(m, "grey", (L + 1.2, 0.24, 0.8), (a + b) / 2 + R @ [0, 0.75, 0.4], R, bevel=0, skip="-z")
    k = max(1, int(L / 2.1))
    for i in range(k):
        m.box("window_warm" if g.random() < lit else "glass_dark", (L / k - 0.4, 0.72, 0.1),
              a + (b - a) * (i + 0.5) / k + R @ [0, -0.05, 0.52], R, bevel=0, skip="-z")
    return m


def mouth(m, w, h, depth, open_back=False):
    """Letterbox hangar: frame, floor, side walls and roof. Floor edge at the origin, looking out along +Z."""
    for s in (-1, 1):
        sl(m, "grey", *sorted((s * w / 2, s * (w / 2 + 0.9))), -0.9, h + 0.9, -0.6, 0.75, bevel=0.12)
        sl(m, "cream", *sorted((s * w / 2, s * (w / 2 + 0.3))), 0, h, -depth, -0.6, bevel=0, solid=not open_back)
        for y in (-0.1, h + 0.1):
            m.box("lamp_red" if s > 0 else "lamp_cool", (0.4, 0.4, 0.3), (s * (w / 2 + 0.45), y, 0.85), bevel=0)
    sl(m, "grey", -w / 2, w / 2, h, h + 0.9, -0.6, 0.75, bevel=0.12)
    sl(m, "grey", -w / 2, w / 2, -0.9, -0.02, -0.6, 0.75, bevel=0.12)
    n = max(4, round(w / 1.6))
    for i in range(n):
        sl(m, "yellow" if i % 2 else "belly", -w / 2 + w * i / n, -w / 2 + w * (i + 1) / n, -0.55, -0.15, 0.75, 0.78, bevel=0)
    sl(m, "cream", -w / 2, w / 2, -0.3, 0, -depth, -0.6, bevel=0, solid=not open_back)
    sl(m, "mid", -w / 2, w / 2, h, h + 0.3, -depth, -0.6, bevel=0)
    if not open_back:
        sl(m, "cream", -w / 2, w / 2, 0, h, -depth - 0.3, -depth, bevel=0, solid=True)
        for i in range(max(2, round(w / 9))):  # shut doors and lamps at the back
            x = -w / 2 + w * (i + 0.5) / max(2, round(w / 9))
            sl(m, "sage_dark", x - 2.6, x + 2.6, 0, h * 0.62, -depth, -depth + 0.25, bevel=0.05)
            m.box("lamp_cool", (3.6, 0.1, 0.5), (x, h - 0.06, -depth * 0.35), bevel=0)
            m.box("lamp_cool", (3.6, 0.1, 0.5), (x, h - 0.06, -depth * 0.8), bevel=0)
            sl(m, "yellow", x - 3.4, x - 3.2, 0, 0.012, -depth + 1, -1.5, bevel=0)
    return m


# ---------------------------------------------------------------- rooms
def _lean(y, off=0.0):
    """Point on the leaning part of a wall at height y, `off` out from its face."""
    k = math.radians(SLOPE)
    return np.array([0, y - off * math.sin(k), (y - KNEE) * LEAN / (H - KNEE) + off * math.cos(k)])


def ribs(m, xs):
    length = math.hypot(H - KNEE, LEAN)
    for x in xs:
        sl(m, "mid", x - 0.09, x + 0.09, 0.02, KNEE + 0.04, 0, 0.13, bevel=0.02)
        bx(m, "mid", (0.18, length, 0.13), [x, *_lean((H + KNEE) / 2, 0.065)[1:]], rx(SLOPE), bevel=0.02)
        for y in (0.3, 0.7, 1.05):
            m.box("black", (0.09, 0.13, 0.004), (x, y, 0.132), bevel=0)
        for y in (1.7, 2.2, 2.7):
            m.box("black", (0.09, 0.13, 0.004), [x, *_lean(y, 0.132)[1:]], rx(SLOPE), bevel=0)


def lean_wall(m, x0, x1, low="mid", high="sage"):
    """Part of a leaning wall, with colliders."""
    w, cx, length = x1 - x0, (x0 + x1) / 2, math.hypot(H - KNEE, LEAN)
    n = max(1, round(w / 2))
    sl(m, "belly", x0, x1, 0, KNEE, -0.14, -0.04, bevel=0)
    bx(m, "belly", (w, length + 0.1, 0.06), [cx, *_lean((H + KNEE) / 2, -0.07)[1:]], rx(SLOPE), bevel=0)
    for i in range(n):
        x = x0 + w * (i + 0.5) / n
        bx(m, low, (w / n - 0.02, KNEE - 0.2, 0.05), (x, KNEE / 2 + 0.08, -0.025))
        bx(m, high, (w / n - 0.02, length - 0.05, 0.05), [x, *_lean((H + KNEE) / 2, -0.025)[1:]], rx(SLOPE))
        for sx in (-1, 1):
            for y in (0.32, 1.1):
                m.cyl("steel_dark", 0.018, 0.008, (x + sx * (w / n / 2 - 0.16), y, 0), rx(90), seg=6)
    sl(m, "belly", x0, x1, 0, 0.14, -0.02, 0.05, bevel=0.01)
    m.collide((w, KNEE, 0.3), (cx, KNEE / 2, -0.15))
    m.collide((w, length, 0.2), [cx, *_lean((H + KNEE) / 2, -0.1)[1:]], rx(SLOPE))


def grab_rail(m, x0, x1, paint="orange", y=2.05):
    a, b = [x0, *_lean(y, 0.2)[1:]], [x1, *_lean(y, 0.2)[1:]]
    m.rod(paint, a, b, 0.022, seg=8, caps=True)
    for x in np.linspace(x0 + 0.15, x1 - 0.15, 3):
        m.rod("steel_dark", [x, *_lean(y, 0)[1:]], [x, *_lean(y, 0.2)[1:]], 0.014, seg=6)


@piece(far=ROOM)
def ob_wall(m):
    """Leaning wall, 4 m. Place it like st_wall."""
    lean_wall(m, -2, 2)
    ribs(m, (-1, 1))


@piece(far=ROOM)
def ob_wall_rail(m):
    lean_wall(m, -2, 2)
    ribs(m, (-1, 1))
    grab_rail(m, -2, 2)


@piece(far=ROOM)
def ob_wall_service(m):
    """Leaning wall with a fuse box, pipes and a red alert lamp."""
    lean_wall(m, -2, 2)
    ribs(m, (-1, 1))
    for k, (y, r, c) in enumerate(((0.32, 0.05, "steel"), (0.47, 0.035, "orange"), (0.58, 0.025, "steel_dark"))):
        m.rod(c, (-2, y, 0.2), (2, y, 0.2), r, seg=10)
    bx(m, "belly", (1.0, 0.62, 0.16), (0, 0.98, 0.1), bevel=0.02)
    for i in range(6):
        x = -0.38 + 0.152 * i
        m.rod("window_warm" if i != 4 else "glass_dark", (x, 0.84, 0.21), (x, 1.12, 0.21), 0.022, seg=8)
        for y in (0.82, 1.14):
            m.rod("gold_foil", (x, y - 0.025, 0.21), (x, y + 0.025, 0.21), 0.03, seg=8, caps=True)
    bx(m, "steel_dark", (0.26, 0.12, 0.1), [0, *_lean(2.3, 0.05)[1:]], rx(SLOPE))
    m.box("lamp_red", (0.2, 0.07, 0.05), [0, *_lean(2.3, 0.12)[1:]], rx(SLOPE), bevel=0.015)


DOOR = (1.4, 2.25)


def portal(m, z0, z1):
    """Door surround with cut corners and a sawtooth hazard edge."""
    w, h = DOOR
    big, hole = oct_door(w + 0.5, h + 0.28, 0.34), oct_door(w, h)
    outer = [(big[0][0], 0), (-w / 2, 0), (-w / 2, h - 0.28), (-w / 2 + 0.28, h), (w / 2 - 0.28, h), (w / 2, h - 0.28), (w / 2, 0)] + big[1:]
    plate(m, "mid", outer, z1 - z0, (0, 0, z0))
    rim = [(-w / 2 - 0.07, 0), *hole[:1], hole[5], hole[4], hole[3], hole[2], hole[1], (w / 2 + 0.07, 0),
           (w / 2 + 0.07, h - 0.25), (w / 2 - 0.25, h + 0.07), (-w / 2 + 0.25, h + 0.07), (-w / 2 - 0.07, h - 0.25)]
    plate(m, "orange", rim, 0.02, (0, 0, z1))
    for i in range(7):
        sl(m, "yellow" if i % 2 else "black", -w / 2 + 0.2 * i, -w / 2 + 0.2 * (i + 1), 0.0, 0.012, z1 - 0.12, z1 + 0.03, bevel=0)
    for s in (-1, 1):
        m.collide((0.25, h + 0.28, z1 - z0), (s * (w / 2 + 0.125), (h + 0.28) / 2, (z0 + z1) / 2))
    m.collide((w + 0.5, 0.3, z1 - z0), (0, h + 0.15, (z0 + z1) / 2))
    sl(m, "deck", -w / 2, w / 2, -0.2, 0.0, z0 - 0.02, 0.02, bevel=0)
    m.collide((w, 0.3, 0.5), (0, -0.15, -0.2))


@piece(far=ROOM)
def ob_wall_window(m):
    """Leaning wall with real glass above the knee. The shell outside needs a matching gap."""
    length = math.hypot(H - KNEE, LEAN)
    sl(m, "mid", -2, 2, 0.02, KNEE, -0.14, 0, bevel=0.02)
    sl(m, "orange", -2, 2, KNEE, KNEE + 0.05, -0.16, 0.05)
    bx(m, "glass", (4, length, 0.03), [0, *_lean((H + KNEE) / 2, -0.06)[1:]], rx(SLOPE), bevel=0)
    for x in (-1.95, 0, 1.95):
        bx(m, "mid", (0.1, length, 0.16), [x, *_lean((H + KNEE) / 2, -0.04)[1:]], rx(SLOPE))
    m.collide((4, KNEE, 0.3), (0, KNEE / 2, -0.15))
    m.collide((4, length, 0.12), [0, *_lean((H + KNEE) / 2, -0.06)[1:]], rx(SLOPE))


@piece(far=ROOM)
def ob_wall_door(m):
    """Leaning wall with a doorway. Two back to back, 0.6 m apart, share one ob_door_leaf."""
    for a, b in ((-2, -0.95), (0.95, 2)):
        lean_wall(m, a, b)
    portal(m, -0.24, 0.62)
    length = (H - DOOR[1] - 0.28) + 0.1  # filler above the lintel
    bx(m, "sage", (1.9, length + 0.12, 0.06), [0, *_lean(H - length / 2, -0.03)[1:]], rx(SLOPE))
    bx(m, "steel_dark", (0.3, 0.1, 0.06), (0, 2.4, 0.66))
    m.box("lamp_green", (0.22, 0.05, 0.03), (0, 2.4, 0.7), bevel=0)
    bx(m, "belly", (0.16, 0.24, 0.05), (0.86, 1.25, 0.64))
    m.box("screen_lit", (0.11, 0.12, 0.01), (0.86, 1.28, 0.67), bevel=0, color=0.5)


@piece(far=ROOM)
def ob_bulkhead_door(m):
    """Upright end wall with the same doorway."""
    w, h = DOOR
    o = [(-2, 0), (-w / 2, 0), (-w / 2, h - 0.28), (-w / 2 + 0.28, h), (w / 2 - 0.28, h), (w / 2, h - 0.28), (w / 2, 0), (2, 0), (2, H), (-2, H)]
    plate(m, "grey", o, 0.06, (0, 0, -0.06))
    portal(m, -0.24, 0.12)
    for s in (-1, 1):
        m.box("steel_dark", (0.3, 0.42, 0.06), (s * 1.28, 1.6, 0.03), bevel=0.015)
        m.box("lamp_green", (0.22, 0.2, 0.01), (s * 1.28, 1.67, 0.062), bevel=0)
        m.rod("yellow", (s * 1.08, 0.9, 0.09), (s * 1.08, 1.8, 0.09), 0.018, seg=8, caps=True)
        m.collide((2 - w / 2, H, 0.3), (s * (2 + w / 2) / 2, H / 2, -0.15))
    m.collide((4, H - h, 0.3), (0, (H + h) / 2, -0.15))


@piece(far=ROOM)
def ob_bulkhead(m):
    """Upright end wall, plain."""
    for x in (-1, 1):
        for y0, y1 in ((0.0, 1.6), (1.62, H)):
            sl(m, "grey", x - 0.99, x + 0.99, y0, y1, -0.06, 0)
    sl(m, "belly", -2, 2, 0, H, -0.2, -0.06, bevel=0)
    m.collide((4, H, 0.3), (0, H / 2, -0.15))


def teeth(x0, x1, y, n, d):
    """Sawtooth edge points from x0 to x1 about height y."""
    return [(x0 + (x1 - x0) * i / (2 * n), y + (d if i % 2 else -d)) for i in range(2 * n + 1)]


@piece()
def ob_door_leaf(m):
    """Sliding leaf: two plates meeting in a sawtooth. Stands on its own origin, centred in depth."""
    w, h = DOOR
    m.box("steel_dark", (w + 0.1, h + 0.06, 0.06), (0, h / 2 + 0.03, 0), bevel=0.01)
    lo, hi = teeth(-w / 2 + 0.03, w / 2 - 0.03, 1.1, 4, 0.09), teeth(w / 2 - 0.03, -w / 2 + 0.03, 1.14, 4, 0.09)
    for z, r in ((0.03, I3), (-0.03, ry(180))):
        plate(m, "mid", [(-w / 2 + 0.03, 0.03), (w / 2 - 0.03, 0.03), *lo[::-1]], 0.025, (0, 0, z), r)
        plate(m, "grey", [(w / 2 - 0.03, h - 0.02), (-w / 2 + 0.03, h - 0.02), *hi[::-1]], 0.025, (0, 0, z), r)
        s = 1 if z > 0 else -1
        m.box("glass_dark", (0.44, 0.16, 0.02), (0, 1.72, z + s * 0.025), bevel=0)
        m.box("orange", (0.3, 0.05, 0.05), (0, 0.8, z + s * 0.05), bevel=0.01)
    m.collide((w + 0.1, h, 0.1), (0, h / 2, 0))


@piece(far=ROOM)
def ob_floor(m):
    """Dark plates with a slatted walkway down the middle along Z, and white dashes beside it."""
    m.collide((4, 0.3, 4), (0, -0.15, 0))
    sl(m, "belly", -2, 2, -0.3, -0.06, -2, 2, bevel=0, skip="-y-x+x-z+z")
    for x0, x1 in ((-2, -1.22), (-1.22, -0.42), (0.42, 1.22), (1.22, 2)):
        for z in (-1, 1):
            sl(m, "deck", x0 + 0.008, x1 - 0.008, -0.05, 0, z - 0.992, z + 0.992, bevel=0.008)
    for i in range(40):
        sl(m, "mid", -0.36, 0.36, -0.03, 0, -2 + 0.1 * i + 0.02, -2 + 0.1 * i + 0.075, bevel=0)
    for s in (-1, 1):
        sl(m, "mid", s * 0.39 - 0.03, s * 0.39 + 0.03, -0.04, 0.002, -2, 2, bevel=0)
        for i in range(5):
            sl(m, "paint_white", s * 0.5 - 0.02, s * 0.5 + 0.02, 0, 0.003, -1.8 + 0.8 * i, -1.45 + 0.8 * i, bevel=0)


@piece(far=ROOM)
def ob_floor_plain(m):
    m.collide((4, 0.3, 4), (0, -0.15, 0))
    sl(m, "belly", -2, 2, -0.3, -0.05, -2, 2, bevel=0, skip="-y-x+x-z+z")
    for x in (-1.5, -0.5, 0.5, 1.5):
        for z in (-1, 1):
            sl(m, "deck", x - 0.492, x + 0.492, -0.045, 0, z - 0.992, z + 0.992, bevel=0.008)


def square_lamp(m, x, z, y=H, s=0.42):
    bx(m, "steel_dark", (s + 0.12, 0.1, s + 0.12), (x, y - 0.03, z))
    m.box("lamp_cool", (s, 0.02, s), (x, y - 0.088, z), bevel=0)


@piece(far=ROOM)
def ob_ceiling_run(m):
    """Passage ceiling along Z: square lamps between pipe and cable runs."""
    sl(m, "roof", -2, 2, H, H + 0.1, -2, 2, bevel=0)
    for x, r, c in ((-0.95, 0.075, "steel_dark"), (-0.78, 0.05, "steel"), (-0.6, 0.035, "red"), (-0.45, 0.02, "black"), (-0.39, 0.02, "black"),
                    (0.95, 0.075, "steel_dark"), (0.77, 0.045, "red"), (0.62, 0.05, "steel"), (0.46, 0.025, "black")):
        m.rod(c, (x, H - 0.13, -2), (x, H - 0.13, 2), r, seg=8)
    for z in (-1, 1):
        bx(m, "mid", (2.3, 0.05, 0.12), (0, H - 0.03, z))
        for s in (-1, 1):
            m.rod("yellow", (s * 1.12, H - 0.42, z - 1), (s * 1.12, H - 0.42, z + 1), 0.022, seg=8)
            m.rod("steel_dark", (s * 1.12, H, z), (s * 1.12, H - 0.42, z), 0.012, seg=6)
    square_lamp(m, 0, 0)


@piece(far=ROOM)
def ob_ceiling(m):
    """Room ceiling, 4 m, one square lamp and a beam each way."""
    sl(m, "roof", -2, 2, H, H + 0.1, -2, 2, bevel=0)
    for z in (-1.9, 1.9):
        bx(m, "mid", (4, 0.1, 0.2), (0, H - 0.04, z), bevel=0.02)
    m.rod("steel_dark", (-1.2, H - 0.1, -2), (-1.2, H - 0.1, 2), 0.05, seg=8)
    m.rod("orange", (-1.05, H - 0.07, -2), (-1.05, H - 0.07, 2), 0.02, seg=6)
    square_lamp(m, 0, 0, s=0.6)


# ---------------------------------------------------------------- outside
def turret(m, r=5.0, barrel=17.0, twin=True):
    """Faceted gun house on an eight-sided skirt, guns to +Z, sitting on y=0."""
    def ring(rad, y, sq=1.0):
        a = np.radians(45 * np.arange(8) + 22.5)
        return np.column_stack([rad * np.cos(a), np.full(8, y), rad * np.sin(a) * sq])

    def facets(lo, hi, paint):
        mat, c = mc(paint)
        for i in range(8):
            q = np.array([lo[i], lo[(i + 1) % 8], hi[(i + 1) % 8], hi[i]])
            n = np.cross(q[1] - q[0], q[3] - q[0])
            n *= np.sign(n @ (q.mean(0) - [0, q[:, 1].mean(), 0])) / np.linalg.norm(n)
            m.add(mat, q, np.tile(n, (4, 1)), [(0, 0), (3, 0), (3, 2), (0, 2)], [(0, 1, 2), (0, 2, 3)], c * (0.8 + 0.05 * (i % 4)))

    def cap(p, paint):
        mat, c = mc(paint)
        m.add(mat, p, np.tile([0, 1, 0], (8, 1)), p[:, [0, 2]], [(0, i, i + 1) for i in range(1, 7)], c)

    k = r / 5
    a, b = ring(r * 1.15, 0), ring(r, 0.9 * k)
    facets(a, b, "mid")
    cap(b, "mid")
    lo, md, hi = ring(r * 0.84, 0.9 * k), ring(r * 0.8, 2.1 * k), ring(r * 0.46, 4.0 * k, 0.8)
    facets(lo, md, "belly")
    facets(md, hi, "grey")
    cap(hi, "grey")
    for x in ((-0.85, 0.85) if twin else (0,)):
        x *= k
        bx(m, "belly", (1.0 * k, 1.1 * k, 2.2 * k), (x, 2.7 * k, r * 0.62), rx(-4), bevel=0.06)
        d = np.array([0, math.sin(math.radians(7)), math.cos(math.radians(7))])
        o = np.array([x, 2.75 * k, r * 0.75])
        m.rod("steel_dark", o, o + d * barrel * 0.45, 0.3 * k, seg=8)
        m.rod("steel_dark", o + d * barrel * 0.4, o + d * barrel, 0.17 * k, seg=8, caps=True)
        for t in (0.45, 0.6, 0.75, 0.96):
            m.rod("steel", o + d * barrel * t, o + d * (barrel * t + 0.5 * k), 0.26 * k, seg=8, caps=True)
    bx(m, "mid", (1.3 * k, 0.7 * k, 1.3 * k), (r * 0.12, 4.3 * k, -r * 0.1), bevel=0.05)
    m.box("glass_dark", (0.8 * k, 0.3 * k, 0.05), (r * 0.12, 4.4 * k, -r * 0.1 + 0.67 * k), bevel=0)
    m.collide((r * 1.9, 1.0 * k, r * 1.9), (0, 0.45 * k, 0)).collide((r * 1.4, 3.2 * k, r * 1.4), (0, 2.4 * k, 0))
    m.collide((2.6 * k, 0.7 * k, barrel), (0, 2.75 * k + barrel * 0.06, r * 0.75 + barrel / 2), rx(-7))


turret(KIT.add("ob_ex_turret", Mesh()))
turret(KIT.add("ob_ex_turret_small", Mesh()), r=3.2, barrel=9.0, twin=False)


@piece()
def ob_ex_armour_12(m):
    """Flat run of armour, 12 x 8 m, face at z=0 to +Z, standing on y=0. For outposts."""
    armour(m, ((-6, 0, 0), (6, 0, 0), (6, 8, 0), (-6, 8, 0)), np.random.default_rng(12), solid=1.0)


@piece()
def ob_ex_armour_slope(m):
    """The same, leaning back at 40 degrees from upright: 12 m along, 8 m up."""
    armour(m, ((-6, 0, 0), (6, 0, 0), (6, 8, -6.7), (-6, 8, -6.7)), np.random.default_rng(13), solid=1.0)


@piece()
def ob_ex_mast(m):
    """Lattice mast, 30 m, with cross arms and a red light."""
    n, c = 15, 0.8
    for i in range(n):
        y, w, w2 = 2 * i, c * (1 - 0.5 * i / n), c * (1 - 0.5 * (i + 1) / n)
        for f in range(4):
            r = ry(90 * f)
            m.beam("steel_dark", r @ np.array([w, y, w]), r @ np.array([w2, y + 2, w2]), 0.16)
            m.beam("steel_dark", r @ np.array([w, y, w]), r @ np.array([w2, y + 2, -w2]), 0.08)
        if i % 4 == 3:
            for a in (0, 90):
                bx(m, "steel", (3.6, 0.12, 0.5), (0, y, 0), ry(a), bevel=0)
            for s in (-1, 1):
                bx(m, "steel", (0.12, 0.8, 0.5), (s * 1.8, y + 0.4, 0), bevel=0)
    m.rod("steel_dark", (0, 30, 0), (0, 33, 0), 0.07, seg=6)
    m.sphere("lamp_red", 0.35, (0, 33.2, 0), seg=8, rings=4)
    m.collide((1.8, 33, 1.8), (0, 16.5, 0))


@piece()
def ob_ex_array(m):
    """Square scanner face, 9 x 7 m, on a turning post."""
    bx(m, "mid", (1.6, 3, 1.6), (0, 1.5, 0), bevel=0.1)
    r = rx(-12)
    bx(m, "belly", (9.2, 7.2, 0.5), (0, 6, 0), r, bevel=0.05)
    for i in range(6):
        for j in range(5):
            bx(m, "white_panel", (1.4, 1.3, 0.08), np.array([0, 6, 0]) + r @ np.array([-3.75 + 1.5 * i, -2.8 + 1.4 * j, 0.28]), r, bevel=0)
    m.collide((9.2, 9.6, 2), (0, 4.8, 0))


@piece()
def ob_ex_radiator(m):
    """Heat panel, 14 x 20 m, hanging down from the origin and facing +Z."""
    bx(m, "belly", (14.4, 4, 1.4), (0, -2, 0), bevel=0.1)
    for i in range(5):
        bx(m, "white_panel", (14, 3.1, 0.3), (0, -5.7 - 3.2 * i, 0), bevel=0.04)
    for s in (-1, 1):
        m.rod("steel_dark", (s * 6.6, -3, -0.3), (s * 6.6, -20, -0.3), 0.18, seg=6)
    m.collide((14.4, 20, 1.4), (0, -10, 0))


# ---------------------------------------------------------------- furniture
def drawer(m, x, y, w, h, z, label=None):
    """Clamped locker door with a handle, its face at z."""
    bx(m, "sage", (w - 0.03, h - 0.03, 0.04), (x, y, z), bevel=0.02)
    m.rod("black", (x - 0.11, y + 0.02, z + 0.05), (x + 0.11, y + 0.02, z + 0.05), 0.012, seg=6, caps=True)
    for s in (-1, 1):
        m.box("steel_dark", (0.05, 0.09, 0.05), (x + s * w * 0.32, y + h / 2 - 0.04, z + 0.02), bevel=0.008)
        m.box("steel_dark", (0.02, 0.02, 0.05), (x + s * 0.11, y + 0.02, z + 0.03), bevel=0)
    m.box(label or "paint_white", (0.15, 0.08, 0.004), (x - w * 0.12, y - h * 0.24, z + 0.022), bevel=0)


@piece(far=70)
def ob_p_lockers(m):
    """Low bank of nine clamped lockers, 1.8 x 1.2 m. Fits under the lean."""
    bx(m, "sage_dark", (1.8, 1.2, 0.5), (0, 0.6, 0), bevel=0.015, solid=True)
    for i in range(3):
        for j in range(3):
            drawer(m, -0.6 + 0.6 * i, 0.21 + 0.39 * j, 0.6, 0.39, 0.26, "yellow" if (i, j) in ((0, 1), (2, 0)) else None)
    bx(m, "webbing", (1.84, 0.05, 0.54), (0, 1.21, 0))


@piece(far=70)
def ob_p_gunrack(m):
    """Six service rifles upright in a rack, 2 m wide, 1.24 m tall."""
    bx(m, "belly", (2, 0.3, 0.5), (0, 0.15, 0))
    bx(m, "belly", (2, 1.2, 0.06), (0, 0.62, -0.2))
    bx(m, "sage", (2, 0.09, 0.3), (0, 0.98, 0.0))
    for i in range(6):
        x = -0.8 + 0.32 * i
        tone = ("khaki", "sage", "mid")[i % 3]
        plate(m, tone, [(-0.05, 0.3), (0.09, 0.3), (0.06, 0.55), (-0.03, 0.55)], 0.04, (x, 0, 0.08))  # stock
        bx(m, "black", (0.08, 0.3, 0.05), (x, 0.68, 0.1), bevel=0.008)
        bx(m, tone, (0.07, 0.3, 0.055), (x, 0.96, 0.1), bevel=0.01)
        for k in range(4):
            m.box("black", (0.075, 0.018, 0.02), (x, 0.87 + 0.055 * k, 0.122), bevel=0)
        m.box("black", (0.05, 0.05, 0.16), (x + 0.05, 0.7, 0.16), bevel=0.006)
        m.rod("steel", (x, 1.08, 0.1), (x, 1.2, 0.1), 0.012, seg=8)
        m.rod("black", (x, 1.18, 0.1), (x, 1.25, 0.1), 0.02, seg=8, caps=True)
        bx(m, "red" if i == 5 else "steel_dark", (0.14, 0.05, 0.06), (x, 1.0, 0.16))
    m.text("paint_white", "ARMS 06", 0.07, (0, 0.1, 0.251), depth=0.003)
    m.collide((2, 1.25, 0.5), (0, 0.62, 0))


def seat(m, y=0.46):
    bx(m, "belly", (0.52, 0.09, 0.5), (0, y - 0.04, 0.08))
    bx(m, "seat", (0.46, 0.09, 0.44), (0, y + 0.04, 0.09), bevel=0.03)
    r = rx(-8)
    bx(m, "belly", (0.54, 0.86, 0.06), (0, y + 0.44, -0.22), r)
    bx(m, "seat", (0.42, 0.56, 0.08), (0, y + 0.34, -0.15), r, bevel=0.03)
    bx(m, "seat", (0.3, 0.2, 0.1), (0, y + 0.76, -0.2), r, bevel=0.03)
    for s in (-1, 1):
        m.beam(mc("webbing")[0], (s * 0.12, y + 0.62, -0.13), (s * 0.05, y + 0.1, 0.14), 0.035, 0.008, color=mc("webbing")[1])
        bx(m, "belly", (0.05, 0.04, 0.4), (s * 0.27, y + 0.24, 0.04))
        bx(m, "yellow", (0.055, 0.045, 0.08), (s * 0.27, y + 0.24, 0.22))
    bx(m, "red", (0.06, 0.05, 0.03), (0, y + 0.12, 0.16))


@piece(far=60)
def ob_p_jumpseat(m):
    seat(m)
    bx(m, "mid", (0.3, 0.42, 0.3), (0, 0.21, -0.05), bevel=0.03)
    m.collide((0.55, 0.5, 0.55), (0, 0.25, 0.05))


@piece(far=60)
def ob_p_chair(m):
    """Swivel station seat."""
    seat(m)
    m.cyl("steel_dark", 0.05, 0.38, (0, 0.03, 0.05), seg=8)
    m.cyl("steel_dark", 0.24, 0.04, (0, 0, 0.05), seg=8)
    m.collide((0.5, 0.5, 0.5), (0, 0.25, 0.05))


@piece(far=70)
def ob_p_bunk(m):
    """Two bunks, 2 m along X, with a locker under and a ladder at the end."""
    for y in (0.5, 1.5):
        bx(m, "sage_dark", (2.0, 0.08, 0.86), (0, y - 0.08, 0), bevel=0.02)
        bx(m, "webbing", (1.94, 0.12, 0.78), (0, y + 0.01, 0), bevel=0.04)
        bx(m, "blanket", (1.35, 0.05, 0.8), (0.28, y + 0.07, 0.0), bevel=0.02)
        bx(m, "webbing", (1.36, 0.052, 0.12), (0.28, y + 0.071, 0.2), bevel=0.02)
        bx(m, "linen", (0.36, 0.1, 0.5), (-0.74, y + 0.11, 0), bevel=0.04)
        m.box("lamp_warm", (0.16, 0.05, 0.03), (-0.9, y + 0.42, -0.38), bevel=0)
    for x in (-1, 1):
        for z in (-0.4, 0.4):
            bx(m, "mid", (0.06, 1.9, 0.06), (x, 0.95, z))
    for i in range(3):
        drawer(m, -0.65 + 0.65 * i, 0.21, 0.64, 0.36, 0.4)
    bx(m, "sage_dark", (1.94, 0.38, 0.74), (0, 0.21, 0))
    m.rod("orange", (0.2, 1.78, 0.42), (0.98, 1.78, 0.42), 0.016, seg=8, caps=True)
    for y in (0.35, 0.65, 0.95, 1.25):
        m.rod("orange", (0.68, y, 0.46), (0.97, y, 0.46), 0.014, seg=6)
    m.collide((2.06, 0.6, 0.9), (0, 0.3, 0)).collide((2.06, 0.25, 0.9), (0, 1.48, 0))


@piece(far=80)
def ob_p_console(m):
    """Command desk, 1.9 m wide: sloped switches, two screens, a lamp. Sit on the +Z side."""
    plate(m, "mid", [(-0.35, 0), (0.1, 0), (0.42, 0.62), (0.42, 0.76), (-0.05, 0.98), (-0.35, 0.98)], 1.9, (0.95, 0, 0), ry(-90))
    r = rx(26)
    top = np.array([0, 0.875, 0.19])
    bx(m, "belly", (1.8, 0.02, 0.42), top, r)
    for i in range(14):
        for j in range(3):
            c = ("steel_dark", "red", "steel", "lamp_green", "lamp_amber", "steel_dark", "white")[(i * 5 + j * 3) % 7]
            m.box(c, (0.045, 0.03, 0.035), top + r @ np.array([-0.8 + 0.123 * i, 0.02, -0.12 + 0.1 * j]), r, bevel=0)
    for x, w in ((-0.48, 0.86), (0.45, 0.8)):
        q = rx(-10)
        bx(m, "belly", (w, 0.52, 0.06), (x, 1.24, -0.2), q, bevel=0.02)
        m.box("screen", (w - 0.08, 0.44, 0.01), np.array([x, 1.24, -0.2]) + q @ np.array([0, 0, 0.034]), q, bevel=0)
        o = np.array([x, 1.24, -0.2])
        if x < 0:
            for rad in (0.08, 0.14, 0.2):
                m.lathe("lamp_green", [(rad + 0.004, 0), (rad, 0)], o + q @ np.array([-0.14, 0, 0.042]), q @ rx(90), seg=28)
            m.beam("lamp_green", o + q @ np.array([-0.14, 0, 0.042]), o + q @ np.array([-0.02, 0.15, 0.042]), 0.005)
            for i in range(5):
                m.box("screen_lit", (0.2 - 0.03 * (i % 3), 0.014, 0.002), o + q @ np.array([0.24, 0.14 - 0.06 * i, 0.041]), q, bevel=0)
        else:
            for i in range(6):
                m.box("screen_lit", (0.22, 0.014, 0.002), o + q @ np.array([-0.2, 0.15 - 0.055 * i, 0.041]), q, bevel=0)
                m.box("lamp_amber" if i == 3 else "lamp_green", (0.22 - 0.03 * ((i * 4) % 5), 0.02, 0.002), o + q @ np.array([0.14, 0.15 - 0.055 * i, 0.041]), q, bevel=0)
    m.collide((1.9, 1.0, 0.78), (0, 0.5, 0.03))
    m.collide((1.8, 0.55, 0.12), (0, 1.24, -0.2))


@piece(far=80)
def ob_p_plot(m):
    """Plotting table, eight-sided, 2.6 m: the ringed planet and moons drawn in light."""
    a = [(1.3 * math.cos(math.radians(45 * i + 22.5)), 1.3 * math.sin(math.radians(45 * i + 22.5))) for i in range(8)]
    mat, c = mc("mid")
    m.prism(mat, np.array(a) * 0.72, 0.78, color=c)
    m.prism(mat, a, 0.14, (0, 0.78, 0), color=c)
    m.prism("screen", np.array(a) * 0.9, 0.004, (0, 0.92, 0))
    up = 0.927
    m.lathe("lamp_amber", [(0.13, up), (0, up)], seg=20)
    for r in (0.2, 0.235, 0.27):
        m.lathe("screen_lit", [(r + 0.008, up), (r, up)], seg=36)
    for r, t in ((0.5, 40), (0.72, 170), (0.95, 285)):
        m.lathe("lamp_green", [(r + 0.004, up), (r, up)], seg=48)
        m.lathe("screen_lit", [(0.035, up + 0.002), (0, up + 0.002)], ry(t) @ np.array([r, 0, 0]), seg=12)
    for k in range(9):
        p = ry(37 * k) @ np.array([0.4 + 0.07 * k, up, 0])
        m.box("lamp_red" if k == 4 else "lamp_green", (0.022, 0.03, 0.022), p, ry(45), bevel=0)
    m.collide((2.2, 0.92, 2.2), (0, 0.46, 0))


@piece(far=80)
def ob_p_counter(m):
    """Stores counter, 4 m, with a hatch frame above, the book and a kettle. Serve from behind (-Z)."""
    bx(m, "sage_dark", (4, 0.95, 0.6), (0, 0.475, 0), bevel=0.02)
    bx(m, "timber_dark", (4.1, 0.06, 0.74), (0, 0.98, 0), bevel=0.015)
    for i in range(6):
        bx(m, "sage", (0.62, 0.72, 0.03), (-1.66 + 0.664 * i, 0.5, 0.31), bevel=0.02)
    for x in (-2.0, 2.0):
        bx(m, "mid", (0.12, 2.6, 0.12), (x, 1.3, -0.1))
    bx(m, "mid", (4.12, 0.3, 0.16), (0, 2.5, -0.1), bevel=0.02)
    m.text("paint_white", "STORES", 0.17, (0, 2.42, -0.018), depth=0.004, track=0.12)
    for i in range(14):  # rolled shutter
        bx(m, "steel", (3.86, 0.03, 0.03), (0, 2.34 - 0.034 * i, -0.1), bevel=0)
    bx(m, "webbing", (0.5, 0.03, 0.34), (0.9, 1.025, 0.05), ry(8), bevel=0.006)
    m.box("paint_white", (0.23, 0.006, 0.3), np.array([0.9, 1.043, 0.05]) + ry(8) @ np.array([0.12, 0, 0]), ry(8), bevel=0)
    m.box("paint_white", (0.23, 0.006, 0.3), np.array([0.9, 1.043, 0.05]) + ry(8) @ np.array([-0.12, 0, 0]), ry(8), bevel=0)
    m.lathe("steel_bright", [(0, 1.01), (0.1, 1.01), (0.105, 1.05), (0.075, 1.17), (0.03, 1.2), (0, 1.22)], (-1.3, 0, -0.1), seg=16)
    m.tube("black", smooth_path([(-1.39, 1.12, -0.1), (-1.42, 1.25, -0.1), (-1.3, 1.3, -0.1), (-1.18, 1.25, -0.1), (-1.21, 1.12, -0.1)], 4), 0.01, 6)
    m.rod("steel_bright", (-1.2, 1.08, -0.1), (-1.1, 1.15, -0.1), 0.014, seg=8)
    for x, c in ((-0.95, "green"), (-0.83, "white")):
        m.lathe(c, [(0, 1.01), (0.038, 1.01), (0.04, 1.1), (0.034, 1.1), (0.032, 1.03), (0, 1.03)], (x, 0, 0.02), seg=12)
    m.collide((4.1, 1.01, 0.74), (0, 0.5, 0))


@piece(far=70)
def ob_p_shelf(m):
    """Stores rack, 2 m wide, 2 m tall: fuses, blankets, tins, bolts."""
    g = np.random.default_rng(66)
    for x in (-1, 1):
        for z in (-0.22, 0.22):
            bx(m, "mid", (0.05, 2.0, 0.05), (x, 1.0, z), bevel=0)
    for j, y in enumerate((0.1, 0.6, 1.1, 1.6)):
        bx(m, "sage_dark", (2.0, 0.04, 0.5), (0, y, 0))
        x = -0.92
        while x < 0.8:
            w = 0.16 + 0.2 * g.random()
            c = x + w / 2
            if j == 1:
                for k in range(3):
                    bx(m, ("blanket", "khaki", "webbing")[int(g.integers(3))], (w - 0.02, 0.1, 0.38), (c, y + 0.075 + 0.102 * k, 0), bevel=0.03)
            elif j == 2:
                for k in range(2):
                    m.rod("gold_foil", (x + 0.05 + 0.09 * k, y + 0.03, 0.12), (x + 0.05 + 0.09 * k, y + 0.26, 0.12), 0.03, seg=8, caps=True)
                bx(m, "orange", (w - 0.02, 0.12, 0.42), (c, y + 0.08, 0), bevel=0.01)
            else:
                h = 0.16 + 0.2 * g.random()
                bx(m, ("sage", "mid", "khaki", "red", "white")[int(g.integers(5))], (w - 0.03, h, 0.4), (c, y + 0.02 + h / 2, 0), bevel=0.012)
                m.box("paint_white", (w * 0.4, 0.05, 0.004), (c, y + 0.02 + h / 2, 0.202), bevel=0)
            x += w + 0.02
    m.collide((2.06, 2.0, 0.52), (0, 1.0, 0))


@piece(far=70)
def ob_p_table(m):
    """Mess table, 2.4 m, with a fixed bench on each side."""
    bx(m, "sage", (2.4, 0.05, 0.76), (0, 0.75, 0), bevel=0.015)
    bx(m, "steel_dark", (2.42, 0.03, 0.78), (0, 0.73, 0))
    for x in (-0.8, 0.8):
        bx(m, "mid", (0.1, 0.72, 0.3), (x, 0.36, 0))
        bx(m, "mid", (0.08, 0.06, 1.7), (x, 0.2, 0))
        for s in (-1, 1):
            bx(m, "mid", (0.08, 0.3, 0.08), (x, 0.3, s * 0.78))
    for s in (-1, 1):
        bx(m, "belly", (2.3, 0.05, 0.3), (0, 0.45, s * 0.78), bevel=0.015)
        m.collide((2.3, 0.48, 0.3), (0, 0.24, s * 0.78))
    for x, z, a in ((-0.7, 0.15, 5), (0.3, -0.17, -8)):
        bx(m, "steel", (0.36, 0.02, 0.26), (x, 0.785, z), ry(a))
        bx(m, "khaki", (0.14, 0.03, 0.1), (x + 0.05, 0.8, z), ry(a))
        m.lathe("white", [(0, 0.775), (0.036, 0.775), (0.038, 0.86), (0.03, 0.86), (0, 0.79)], (x + 0.28, 0, z + 0.05), seg=10)
    m.collide((2.4, 0.78, 0.76), (0, 0.39, 0))


@piece(far=70)
def ob_p_medbed(m):
    """Medical bed, head to -Z, with a scanner arch and a drip."""
    bx(m, "mid", (0.8, 0.5, 1.7), (0, 0.27, 0), bevel=0.05)
    bx(m, "white", (0.92, 0.08, 2.05), (0, 0.6, 0), bevel=0.03)
    bx(m, "linen", (0.8, 0.1, 1.9), (0, 0.68, 0), bevel=0.04)
    bx(m, "linen", (0.5, 0.1, 0.34), (0, 0.77, -0.74), bevel=0.04)
    bx(m, "teal", (0.82, 0.04, 0.9), (0, 0.74, 0.44), bevel=0.02)
    arch = [(-0.62, 0.3), (-0.5, 0.3), (-0.5, 1.3), (-0.3, 1.5), (0.3, 1.5), (0.5, 1.3), (0.5, 0.3), (0.62, 0.3), (0.62, 1.36), (0.36, 1.62), (-0.36, 1.62), (-0.62, 1.36)]
    plate(m, "white", arch, 0.22, (0, 0, -0.35))
    m.box("lamp_green", (0.5, 0.012, 0.08), (0, 1.492, -0.24), bevel=0)
    for s in (-1, 1):
        m.rod("steel_bright", (s * 0.47, 0.85, 0.1), (s * 0.47, 0.85, 0.85), 0.014, seg=8, caps=True)
        for z in (0.1, 0.85):
            m.rod("steel_bright", (s * 0.47, 0.6, z), (s * 0.47, 0.85, z), 0.012, seg=6)
    m.rod("steel_bright", (0.62, 0, -0.75), (0.62, 1.95, -0.75), 0.014, seg=8)
    bx(m, "white", (0.14, 0.24, 0.05), (0.62, 1.78, -0.7), bevel=0.02)
    m.collide((0.95, 0.75, 2.05), (0, 0.37, 0)).collide((1.24, 1.35, 0.22), (0, 0.95, -0.24))


@piece(far=90)
def ob_p_scan_gate(m):
    """Walk-through scanner filling a passage: 1.5 m wide opening."""
    o = [(-1.7, 0), (-0.75, 0), (-0.75, 2.05), (-0.5, 2.3), (0.5, 2.3), (0.75, 2.05), (0.75, 0), (1.7, 0), (1.7, 1.5), (0.95, 2.95), (-0.95, 2.95), (-1.7, 1.5)]
    plate(m, "mid", o, 0.7, (0, 0, -0.35))
    for z in (-0.352, 0.352):
        s = 1 if z > 0 else -1
        for x in (-0.86, 0.86):
            m.box("lamp_green", (0.05, 1.5, 0.02), (x, 1.05, z), bevel=0)
        bx(m, "belly", (0.9, 0.24, 0.05), (0, 2.62, z), bevel=0.02)
        m.text("lamp_amber", "SCAN  WALK THROUGH", 0.08, (0, 2.58, z + s * 0.026), I3 if s > 0 else ry(180), depth=0.003)
        for x in (-1.25, 1.25):
            bx(m, "sage", (0.6, 0.9, 0.04), (x, 0.7, z), bevel=0.02)
    for x in (-0.76, 0.76):
        for y in (0.4, 0.9, 1.4, 1.9):
            m.box("lamp_red", (0.02, 0.03, 0.5), (x, y, 0), bevel=0)
    for s in (-1, 1):
        m.collide((0.95, 2.4, 0.7), (s * 1.225, 1.2, 0))
    m.collide((3.4, 0.6, 0.7), (0, 2.65, 0))


@piece(far=90)
def ob_p_jobs(m):
    """Bounty and job board, 2.4 m wide, screen tipped back under the lean. Stand it at TALL."""
    r = rx(-4)
    for x in (-1.0, 1.0):
        bx(m, "mid", (0.1, 1.9, 0.1), (x, 0.95, -0.1))
    bx(m, "belly", (2.4, 1.3, 0.1), (0, 1.35, 0), r, bevel=0.03)
    m.box("screen", (2.24, 1.14, 0.01), np.array([0, 1.35, 0]) + r @ np.array([0, 0, 0.052]), r, bevel=0)
    f = lambda x, y, z=0.06: np.array([0, 1.35, 0]) + r @ np.array([x, y, z])
    m.text("screen_lit", "BOUNTIES", 0.09, f(-1.05, 0.42), r, depth=0.002, align="l")
    m.text("lamp_amber", "WATCH", 0.09, f(1.05, 0.42), r, depth=0.002, align="r")
    for i in range(6):
        y = 0.27 - 0.13 * i
        m.box("screen_lit", (0.5 - 0.06 * (i % 3), 0.028, 0.002), f(-0.8 - 0.03 * (i % 3), y), r, bevel=0)
        m.box("screen_lit", (0.34, 0.016, 0.002), f(-0.2, y), r, bevel=0)
        m.box("lamp_green" if i % 3 else "lamp_red", (0.05, 0.05, 0.002), f(0.35, y), r, bevel=0)
        m.box("screen_lit", (0.2 + 0.05 * (i % 2), 0.028, 0.002), f(0.9, y), r, bevel=0)
    bx(m, "orange", (2.4, 0.04, 0.16), (0, 0.68, 0.1))
    m.collide((2.4, 2.0, 0.24), (0, 1.0, -0.03))


@piece(far=140)
def ob_p_fuel(m):
    """Bay fuel point: two hose drums in an armoured box, a gauge and a red shut-off."""
    bx(m, "yellow", (2.6, 0.12, 1.3), (0, 0.06, 0), bevel=0.02)
    plate(m, "sage", [(-0.55, 0), (0.55, 0), (0.35, 1.8), (-0.55, 1.8)], 2.4, (1.2, 0.12, 0), ry(-90))
    for x in (-0.6, 0.6):
        for q, c in ((0.4, "steel_dark"), (0.34, "rubber")):
            m.cyl(c, q, 0.1 if q == 0.4 else 0.2, (x, 0.85, 0.42), rx(90), seg=20)
        m.cyl("steel", 0.08, 0.24, (x, 0.85, 0.42), rx(90), seg=10)
    m.tube("rubber", smooth_path([(-0.3, 0.7, 0.55), (-0.1, 0.2, 0.75), (0.25, 0.16, 0.8), (0.6, 0.16, 0.72)], 6), 0.045, 8)
    bx(m, "belly", (0.5, 0.3, 0.06), (0, 1.55, 0.45), rx(-6))
    m.box("lamp_amber", (0.4, 0.1, 0.02), (0, 1.58, 0.485), rx(-6), bevel=0)
    m.lathe("red", [(0.13, -0.02), (0.16, -0.02), (0.16, 0.02), (0.13, 0.02)], (0, 1.2, 0.56), rx(90), seg=16)
    m.text("black", "FUEL", 0.12, (0.72, 1.45, 0.47), rx(-6), depth=0.004)
    m.collide((2.6, 1.95, 1.3), (0, 0.97, 0))


@piece(far=160)
def ob_p_repair(m):
    """Repair stand: a folding arm on a turntable with a plate rack beside it, 5 m tall."""
    m.prism(*[mc("mid")[0], [(1.0 * math.cos(math.radians(45 * i + 22.5)), 1.0 * math.sin(math.radians(45 * i + 22.5))) for i in range(8)], 0.5], color=mc("mid")[1])
    a, b, c = np.array([0, 0.5, 0]), np.array([0, 3.4, -0.7]), np.array([0, 4.6, 1.7])
    bx(m, "yellow", (0.9, 0.7, 0.9), (0, 0.8, 0), bevel=0.05)
    for s in (-1, 1):
        m.beam("yellow", a + [s * 0.28, 0.2, 0], b + [s * 0.28, 0, 0], 0.16, 0.34)
    m.beam("yellow", b, c, 0.3, 0.34)
    for p in (b, c):
        m.rod("steel_dark", p - [0.42, 0, 0], p + [0.42, 0, 0], 0.22, seg=10, caps=True)
    m.beam("steel", c, c + [0, -0.9, 0.5], 0.16)
    m.rod("steel_dark", c + [0, -0.9, 0.5], c + [0, -1.3, 0.6], 0.08, seg=8, caps=True)
    m.rod("steel_bright", (0, 1.1, 0.4), (0, 2.7, -0.3), 0.07, seg=8)
    for i in range(4):
        bx(m, ("grey", "mid", "grey", "sage")[i], (1.5, 1.7, 0.05), (1.9, 1.0, -0.45 + 0.24 * i), rx(-7))
    bx(m, "belly", (1.7, 0.18, 1.2), (1.9, 0.09, -0.1))
    m.collide((2, 1.2, 2), (0, 0.6, 0)).collide((0.8, 3.4, 1.2), (0, 2.6, -0.2)).collide((1.7, 1.9, 1.2), (1.9, 0.95, -0.1))


@piece(far=120)
def ob_p_barrier(m):
    """Waist-high guard post shield, 2 m wide, with a firing notch."""
    o = [(-1, 0), (1, 0), (1, 0.95), (0.8, 1.15), (0.35, 1.15), (0.25, 0.95), (-0.25, 0.95), (-0.35, 1.15), (-0.8, 1.15), (-1, 0.95)]
    plate(m, "mid", o, 0.1, (0, 0, -0.05), rx(-8))
    n = 6
    for i in range(n):
        bx(m, "yellow" if i % 2 else "black", (2 / n, 0.14, 0.02), (-1 + (i + 0.5) * 2 / n, 0.35, 0.04), rx(-8), bevel=0)
    for s in (-1, 1):
        m.beam("steel_dark", (s * 0.7, 0.8, -0.1), (s * 0.7, 0.02, -0.65), 0.07)
        bx(m, "steel_dark", (0.12, 0.04, 0.8), (s * 0.7, 0.02, -0.35))
    m.collide((2, 1.15, 0.3), (0, 0.57, -0.05))


@piece(far=60)
def ob_p_memorial(m):
    """The Patience: thirty-five names cut in dark plate. Stand it at TALL."""
    bx(m, "belly", (2.3, 1.75, 0.08), (0, 1.15, 0), bevel=0.03)
    bx(m, "steel_bright", (2.1, 0.015, 0.01), (0, 1.68, 0.045), bevel=0)
    m.text("steel_bright", "PATIENCE", 0.16, (0, 1.76, 0.04), depth=0.008, track=0.25)
    for i in range(35):
        w = 0.26 + 0.1 * ((i * 7) % 5) / 4
        m.box("steel_bright", (w, 0.022, 0.006), (-0.82 + 0.41 * (i % 5), 1.55 - 0.13 * (i // 5), 0.043), bevel=0)
    bx(m, "mid", (2.3, 0.05, 0.22), (0, 0.4, 0.08))
    m.lathe("steel_bright", [(0, 0.425), (0.045, 0.425), (0.05, 0.5), (0.044, 0.5), (0.04, 0.44), (0, 0.44)], (0.7, 0, 0.1), seg=12)
    m.box("lamp_warm", (0.018, 0.04, 0.018), (0.7, 0.47, 0.1), bevel=0)
    m.collide((2.3, 2.0, 0.2), (0, 1.0, 0))


@piece(far=50)
def ob_p_bottle(m):
    """Red fire bottle on a wall bracket. Hang it at the wall line, y = 0.3."""
    m.lathe("red", [(0, 0), (0.08, 0), (0.09, 0.03), (0.09, 0.46), (0.05, 0.54), (0.02, 0.56), (0.02, 0.62), (0, 0.62)], (0, 0, 0.13), seg=14)
    for y in (0.12, 0.38):
        m.lathe("steel_dark", [(0.094, -0.015), (0.1, -0.015), (0.1, 0.015), (0.094, 0.015)], (0, y, 0.13), seg=14)
    m.tube("black", smooth_path([(0, 0.6, 0.13), (0.1, 0.56, 0.16), (0.12, 0.3, 0.17)], 5), 0.012, 6)


# ---------------------------------------------------------------- outpost furniture
@piece(far=160)
def ob_p_carrier(m):
    """Six-wheeled armoured carrier, 7.4 m long, nose to +Z. Laid up: it does not drive."""
    prof = [(-3.6, 0.7), (2.9, 0.7), (3.7, 1.3), (3.0, 2.0), (1.5, 2.6), (-3.3, 2.6), (-3.7, 2.0)]
    plate(m, "sage", prof, 2.5, (1.25, 0, 0), ry(-90))
    for s in (-1, 1):
        for z in (-2.5, -0.2, 2.1):
            m.rod("rubber", (s * 1.1, 0.62, z), (s * 1.55, 0.62, z), 0.62, seg=16, caps=True)
            m.rod("steel_dark", (s * 1.5, 0.62, z), (s * 1.6, 0.62, z), 0.3, seg=6, caps=True)
        bx(m, "sage_dark", (0.16, 0.5, 6.4), (s * 1.38, 1.65, -0.3), bevel=0.03)
        for z in (-2.6, -1.4, -0.2):
            bx(m, "mid", (0.1, 0.6, 1.0), (s * 1.3, 2.2, z), bevel=0.03)
        m.box("lamp_warm", (0.3, 0.14, 0.05), (s * 0.85, 1.42, 3.62), bevel=0)
    bx(m, "glass_dark", (1.9, 0.26, 0.06), (0, 2.3, 2.27), rx(-68), bevel=0)
    bx(m, "belly", (1.3, 0.3, 1.5), (0, 2.72, -0.9), bevel=0.08)
    m.text("paint_white", "11", 0.45, (1.262, 1.9, -3.0), ry(90), depth=0.004)
    m.collide((3.2, 2.6, 7.3), (0, 1.3, 0))


@piece(far=80)
def ob_p_wheels(m):
    """Rack of six spare wheels, 3.4 m wide."""
    for y in (0.12, 1.42):
        bx(m, "mid", (3.4, 0.08, 1.0), (0, y - 0.06, 0))
        for x in (-1.1, 0, 1.1):
            for a, b, r, c in ((-0.22, 0.22, 0.5, "rubber"), (-0.24, 0.24, 0.24, "steel")):
                m.rod(c, (x, y + 0.5, a), (x, y + 0.5, b), r, seg=14, caps=True)
    for x in (-1.7, 1.7):
        bx(m, "yellow", (0.1, 2.7, 1.0), (x, 1.35, 0))
    m.collide((3.5, 2.7, 1.0), (0, 1.35, 0))


@piece(far=80)
def ob_p_generator(m):
    """Power unit, 2.4 m wide, fins on top and a gauge panel to +Z."""
    plate(m, "sage", [(-0.7, 0.15), (0.7, 0.15), (0.7, 1.2), (0.4, 1.6), (-0.7, 1.6)], 2.4, (1.2, 0, 0), ry(-90))
    bx(m, "belly", (2.6, 0.15, 1.5), (0, 0.075, 0))
    for i in range(9):
        bx(m, "steel_dark", (0.05, 0.3, 1.0), (-0.95 + 0.24 * i, 1.72, -0.15), bevel=0)
    bx(m, "belly", (0.9, 0.6, 0.05), (-0.5, 0.8, 0.72))
    for i in range(3):
        m.cyl("white", 0.09, 0.02, (-0.78 + 0.28 * i, 0.9, 0.74), rx(90), seg=14)
        m.box("lamp_green" if i else "lamp_amber", (0.06, 0.04, 0.02), (-0.78 + 0.28 * i, 0.64, 0.75), bevel=0)
    m.box("orange", (0.6, 0.7, 0.03), (0.6, 0.75, 0.71), bevel=0.02)
    m.collide((2.6, 1.8, 1.5), (0, 0.9, 0))


@piece(far=80)
def ob_p_cell(m):
    """Barred front for a holding cell, 4 m wide, with an open gateway in the middle."""
    for i in range(27):
        x = -1.95 + 0.15 * i
        if abs(x) > 0.55:
            m.rod("steel_dark", (x, 0, 0), (x, H - 0.1, 0), 0.018, seg=6)
    for s in (-1, 1):
        for y in (0.06, 1.1, H - 0.15):
            bx(m, "mid", (1.45, 0.1, 0.06), (s * 1.28, y, 0))
        bx(m, "yellow", (0.09, H - 0.1, 0.09), (s * 0.58, H / 2, 0))
        m.collide((1.45, H - 0.1, 0.1), (s * 1.28, H / 2, 0))
    bx(m, "mid", (1.2, 0.5, 0.08), (0, H - 0.4, 0))


@piece(far=60)
def ob_p_heater(m):
    """Floor heater, 0.9 m wide, glowing bars to +Z."""
    bx(m, "belly", (0.9, 0.7, 0.4), (0, 0.4, 0), bevel=0.04)
    for i in range(4):
        m.rod("glow_hot", (-0.36, 0.22 + 0.12 * i, 0.21), (0.36, 0.22 + 0.12 * i, 0.21), 0.016, seg=6)
    for i in range(7):
        m.rod("steel", (-0.36 + 0.12 * i, 0.12, 0.25), (-0.36 + 0.12 * i, 0.68, 0.25), 0.008, seg=5)
    m.collide((0.9, 0.75, 0.5), (0, 0.37, 0))


@piece(far=300)
def ob_ex_flood(m):
    """Lamp post, 7 m, two lamps to +Z."""
    bx(m, "mid", (0.7, 0.3, 0.7), (0, 0.15, 0))
    m.beam("steel_dark", (0, 0, 0), (0, 7, 0), 0.18)
    for s in (-1, 1):
        bx(m, "belly", (0.8, 0.4, 0.3), (s * 0.5, 7, 0.1), rx(25))
        m.box("lamp_cool", (0.68, 0.3, 0.03), np.array([s * 0.5, 7, 0.1]) + rx(25) @ np.array([0, 0, 0.16]), rx(25), bevel=0)
    m.collide((0.5, 7, 0.5), (0, 3.5, 0))
