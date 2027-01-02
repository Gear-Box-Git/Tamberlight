"""Ostrell Bastion kit: low faceted fortress outside, tight sloped rooms inside. No curves in the armour.

Pivots follow the station kit. Rooms are on the 4 m grid but only 3.2 m high, and the walls lean in from
1.25 m up, so anything taller than that must stand TALL (0.42 m) clear of the wall line.
  ob_*     rooms and doors       ob_ex_*  outside parts      ob_p_*  furniture, front to +Z
`armour()` plates any flat four-sided face, so a new fort only needs its corner points.
"""
import math

import numpy as np

from ..kit import screens
from ..kit.borrow import boots, garment, gear
from ..kit.materials import MATERIALS
from ..kit.mesh import I3, Mesh, _rgb, rx, ry, rz, smooth_path
from ..kit.place import Kit
from ..kit.screens import page
from . import props as P, props_ostrell as O
from .props import INK
from .station import terminal

KIT = Kit("ostrell")
piece = KIT.piece
H, KNEE, LEAN, TALL = 3.2, 1.25, 0.85, 0.42  # room height, where the wall starts to lean, how far, stand-off
SLOPE = math.degrees(math.atan2(LEAN, H - KNEE))
ROOM = 60  # room parts are never seen from outside, so they stop drawing here
screens.PAGES.update({
    "ostrell_law": ("THREAT  LOW", [("SHIPS IN LANE", "14"), ("SCANNED TODAY", "61"), ("HELD", "2"), ("!WARRANTS", "6"), ("PATROL", "STOAT 2")]),
    "ostrell_relay": ("RELAY", [("CORRIN", 0.92), ("VANTRY", 0.74), ("!SILL", 0.31), ("MAIL WAITING", "118"), ("NEXT PASS", "14:20")]),
    "ostrell_guns": ("BATTERIES", [("FRONT", "READY"), ("LEFT", "READY"), ("!RIGHT", "SERVICE"), ("SHELLS", 0.83), ("KEYS", "HELD")]),
    "ostrell_power": ("POWER", [("PLANT", 0.64), ("PLATES", "ON"), ("AIR", 0.97), ("HEAT", 0.58), ("!FUSE 40", "CHANGE")]),
    "ostrell_vitals": ("BED", [("PULSE", "72"), ("AIR", "98")]),
    "ostrell_ward": ("CLINIC", [("BEDS FREE", "2"), ("BLOOD", 0.55), ("SALINE", 0.8), ("!BURN GEL", "3 LEFT"), ("DOCTOR", "IN")]),
    "ostrell_hire": ("HIRE", [("CARRIER 11", "IN"), ("CARRIER 12", "HOIST"), ("!CARRIER 14", "STRIPPED"), ("KEYS", "HERE")]),
    "ostrell_parts": ("STOCK", [("FUSE 40 A", "31"), ("SEAL 90", "12"), ("!FILTER B", "2"), ("HOSE 24", "60 M")]),
    "ostrell_customs": ("CUSTOMS", [("LANE", "OPEN"), ("WAITING", "3"), ("!FINES DUE", "1"), ("SCAN", "READY")]),
    "ostrell_hold": ("HOLDING", [("CELL 1", "FREE"), ("CELL 2", "FREE"), ("!HAND OVER", "HERE"), ("BOUNTY DESK", "HALL")]),
    "ostrell_repair": ("REPAIR", [("ARM", "READY"), ("PLATE", 0.7), ("SEALER", 0.45), ("!QUEUE", "1 SHIP")]),
    "ostrell_rescue": ("RESCUE", [("RADIO", "ON"), ("BATTERY", 0.8), ("!HOLD RED", "3 S")]),
    "ostrell_lift": ("LIFT", [("LOAD", "2 T"), ("STATE", "READY")]),
    "ostrell_lock": ("LOCK", ["READY"]),
})
STAND = rx(90)  # turns a flat (x, -y) outline upright, facing +Z


def _paint(base, target):
    """Shared material plus the vertex colour that brings it to a style guide colour."""
    return base, np.minimum(_rgb(target) / _rgb(MATERIALS[base]["color"]), 1.0)


PAINT = {
    "grey": _paint("wall_panel", "#8C8E90"), "mid": _paint("wall_panel_dark", "#6F7274"),
    "belly": _paint("steel_dark", "#2F3133"), "sage": _paint("wall_panel", "#838D82"),
    "sage_dark": _paint("wall_panel_dark", "#5E685F"), "deck": _paint("wall_panel_dark", "#676B6C"), "roof": _paint("wall_panel", "#7B7F80"), "grate": _paint("wall_panel_dark", "#474B4E"),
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


def armour(m, q, g, course=2.6, wide=(2.6, 7.0), thick=(0.1, 0.42), tone=(0.5, 0.95), paint="grey", studs=0.05, solid=0.0, back="belly", miss=0.0, heads=None):
    """Cover a flat face with courses of uneven plates. `q` is bottom left, bottom right, top right, top left
    seen from outside. `solid` adds colliders that thick, behind the face. `miss` is the share of plates gone.
    `heads` is the radius of the screw heads round each plate. Plates of the size people stand beside get them unasked."""
    heads = (0.022 if course <= 2.4 else 0) if heads is None else heads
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
                C += [col] * 20
                if heads:
                    spots = []
                    for i in range(4):
                        a, b = top[i], top[(i + 1) % 4]
                        k2 = max(1, round(np.linalg.norm(b - a) / 0.85))
                        spots += [a + (b - a) * j / k2 for j in range(k2)]
                    c0 = top.mean(0)
                    for e in spots:  # ten triangles each, rounded by the light alone
                        e = e + (c0 - e) * min(0.09 * 1.42 / max(np.linalg.norm(c0 - e), 1e-6), 0.5)
                        o, w = len(P), [math.radians(60 * j) for j in range(6)]
                        rim = [R @ np.array([math.cos(t), math.sin(t), 0.0]) for t in w]
                        P += [e + r * heads for r in rim] + [e + n * heads * 0.5]
                        N += [r * 0.85 + n * 0.53 for r in rim] + [n]
                        C += [col * 0.72] * 7
                        I += [(o + j, o + (j + 1) % 6, o + 6) for j in range(6)]
                        I += [(o, o + j + 2, o + j + 1) for j in range(4)]  # shut behind: the plates are hollow
                U += [((x - q[0]) @ R[:, 0], -(x - q[0]) @ R[:, 1]) for x in P[k:]]
                if g.random() < studs:
                    bx(m, "belly" if g.random() < 0.5 else "mid", (0.5 + 1.4 * g.random(), 0.35 + 0.3 * g.random(), 0.7),
                       mid + n * h, R, bevel=0, skip="-z", solid=solid > 0)
    if P:
        m.add(mat, P, N, U, I, np.array(C))
    if solid:
        e = min(0.5 * (thick[0] + thick[1]), 0.2)  # as far out as most plates stand
        for i in range(3):
            w = np.linalg.norm(on_quad(q, 1, (i + 0.5) / 3) - on_quad(q, 0, (i + 0.5) / 3))
            m.collide((w, height / 3, solid + e), on_quad(q, 0.5, (i + 0.5) / 3) + n * (e - solid) / 2, R)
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
    sl(m, "grey", -w / 2, w / 2, -0.9, -0.004, -0.6, 0.75, bevel=0.02)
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


def _hole(x, y, w=0.075, h=0.13, c=0.022):
    w, h = w / 2, h / 2
    return [(x - w, y - h + c), (x - w + c, y - h), (x + w - c, y - h), (x + w, y - h + c), (x + w, y + h - c), (x + w - c, y + h), (x - w + c, y + h), (x - w, y + h - c)]


def ribs(m, xs):
    """Folded frames, lightened with cut holes you can see into, bolted to the wall."""
    length = math.hypot(H - KNEE, LEAN) - 0.03
    r = rx(SLOPE)
    for x in xs:
        for s in (-1, 1):
            sl(m, "mid", x + s * 0.083 - 0.007, x + s * 0.083 + 0.007, 0.02, KNEE + 0.04, 0, 0.12, bevel=0)
            bx(m, "mid", (0.014, length, 0.12), [x + s * 0.083, *_lean((H + KNEE) / 2, 0.06)[1:]], r, bevel=0)
        plate(m, "mid", [(x - 0.09, 0.02), (x + 0.09, 0.02), (x + 0.09, KNEE + 0.045), (x - 0.09, KNEE + 0.045)], 0.012, (0, 0, 0.118), holes=[_hole(x, y) for y in (0.32, 0.66, 1.0)])
        c = [0, *_lean((H + KNEE) / 2, 0.118)[1:]]
        plate(m, "mid", [(x - 0.09, -length / 2), (x + 0.09, -length / 2), (x + 0.09, length / 2), (x - 0.09, length / 2)], 0.012, c, r, holes=[_hole(x, y) for y in (-0.55, 0.0, 0.55)])
        for y in (0.49, 0.83):
            m.cyl("steel_satin", 0.011, 0.007, (x, y, 0.13), rx(90), seg=6)


def lean_wall(m, x0, x1, low="mid", high="sage"):
    """Part of a leaning wall, with colliders."""
    w, cx, length = x1 - x0, (x0 + x1) / 2, math.hypot(H - KNEE, LEAN)
    n = max(1, round(w / 2))
    sl(m, "belly", x0 - 0.12, x1 + 0.12, 0, KNEE + 0.03, -0.14, -0.042, bevel=0)  # runs on a little, to shut the corners of a room
    bx(m, "belly", (w + 0.2, length + 0.1, 0.06), [cx, *_lean((H + KNEE) / 2, -0.076)[1:]], rx(SLOPE), bevel=0)
    for i in range(n):
        x = x0 + w * (i + 0.5) / n
        bx(m, low, (w / n - 0.02, KNEE - 0.2, 0.05), (x, KNEE / 2 + 0.08, -0.025))
        bx(m, high, (w / n - 0.02, length - 0.05, 0.05), [x, *_lean((H + KNEE) / 2, -0.025)[1:]], rx(SLOPE))
        for sx in (-1, 1):
            for y in (0.32, 1.1):
                m.cyl("steel_satin", 0.014, 0.004, (x + sx * (w / n / 2 - 0.16), y, 0), rx(90), seg=6)
            for y in (KNEE + 0.14, H - 0.12):
                m.cyl("steel_satin", 0.014, 0.004, [x + sx * (w / n / 2 - 0.16), *_lean(y, 0)[1:]], rx(SLOPE + 90), seg=6)
    sl(m, "belly", x0, x1, -0.3, 0.14, -0.14, 0.05, bevel=0.01)  # skirting, down past the edge of the floor
    m.collide((w, KNEE, 0.3), (cx, KNEE / 2, -0.15))
    m.collide((w, length, 0.2), [cx, *_lean((H + KNEE) / 2, -0.1)[1:]], rx(SLOPE))


def grab_rail(m, x0, x1, paint="orange", y=2.05):
    """Round rail whose ends turn back into the wall."""
    f = lambda x, off: np.array([x, *_lean(y, off)[1:]])
    a, b = x0 + 0.1, x1 - 0.1
    m.tube(paint, [f(a, 0), f(a, 0.12), f(a + 0.012, 0.15), f(a + 0.05, 0.165), f(b - 0.05, 0.165), f(b - 0.012, 0.15), f(b, 0.12), f(b, 0)], 0.021, 14)
    for x in (a, b):
        m.cyl("steel_dark", 0.042, 0.01, f(x, 0), rx(SLOPE + 90), seg=20, bevel=0.003)
    for x in np.linspace(a, b, 4)[1:-1]:
        m.rod("steel_dark", f(x, 0), f(x, 0.165), 0.011, seg=10)
        m.cyl("steel_dark", 0.034, 0.008, f(x, 0), rx(SLOPE + 90), seg=16)


@piece(far=ROOM)
def ob_wall(m):
    """Leaning wall, 4 m. Place it like st_wall."""
    lean_wall(m, -2, 2)
    ribs(m, (-1, 1))


@piece(far=ROOM)
def ob_wall_rail(m):
    lean_wall(m, -2, 2)
    ribs(m, (-1, 1))
    grab_rail(m, -1.3, 1.3)  # short of a corner, where the next wall leans in over it


@piece(far=ROOM)
def ob_wall_service(m):
    """Leaning wall with a fuse box, pipes and a red alert lamp."""
    lean_wall(m, -2, 2)
    ribs(m, (-1, 1))
    for y, r, c, e in ((0.3, 0.05, "steel_satin", 1.86), (0.45, 0.035, "orange", 1.78), (0.56, 0.024, "steel_dark", 1.7)):  # pipes that come out of the wall and go back in
        z = 0.2
        q = [(e, -0.02), (e, z - 0.07), (e - 0.02, z - 0.02), (e - 0.07, z)]
        m.tube(c, [(-x, y, d) for x, d in q] + [(x, y, d) for x, d in q[::-1]], r, 9 if r > 0.04 else 7)
        for sx in (-1, 1):
            m.cyl("steel_dark", r + 0.028, 0.012, (sx * e, y, 0), rx(90), seg=10)
            m.lathe("steel_satin", [(r, -0.03), (r + 0.009, -0.028), (r + 0.009, 0.028), (r, 0.03)], (sx * 1.35, y, z), rz(90), seg=9)
    for x in (-0.55, 0.62):  # brackets
        bx(m, "steel_dark", (0.05, 0.42, 0.014), (x, 0.42, 0.007), bevel=0.003)
        bx(m, "steel_dark", (0.03, 0.03, 0.13), (x, 0.375, 0.075), bevel=0)
        bx(m, "steel_dark", (0.03, 0.4, 0.014), (x, 0.43, 0.145), bevel=0.002)
    O.handwheel(m, (0.3, 0.3, 0.245), 0, 0.085, stem=0.09)
    m.cyl("steel_satin", 0.062, 0.1, (0.25, 0.3, 0.2), rz(-90), seg=12, bevel=0.008)
    bx(m, "belly", (1.0, 0.56, 0.14), (0, 0.98, 0.07), bevel=0.012)  # fuse box
    for x0, x1, y0, y1 in ((-0.5, 0.5, 1.2, 1.26), (-0.5, 0.5, 0.7, 0.76), (-0.5, -0.45, 0.76, 1.2), (0.45, 0.5, 0.76, 1.2)):
        sl(m, "belly", x0, x1, y0, y1, 0.14, 0.2, bevel=0.005)
    for i in range(6):
        O.fuse(m, (-0.35 + 0.118 * i, 0.835, 0.17), 0, 0.024, 0.22, i != 4)
        for y in (0.82, 1.09):
            bx(m, "ceramic_bone", (0.05, 0.03, 0.04), (-0.35 + 0.118 * i, y, 0.155), bevel=0)
    bx(m, "red", (0.04, 0.12, 0.04), (0.385, 0.99, 0.158), bevel=0.005)  # main switch
    m.rod("steel_satin", (0.385, 1.0, 0.17), (0.385, 1.06, 0.225), 0.008, seg=10, caps=True)
    m.text("paint_white", "FUSES", 0.032, (-0.4, 1.214, 0.2005), depth=0.001, align="l")
    f = lambda x, y, off: np.array([x, *_lean(y, off)[1:]])
    m.tube("steel_dark", [(0.2, 1.2, 0.03), (0.2, KNEE + 0.02, 0.03), f(0.2, KNEE + 0.1, 0.02), f(0.2, 2.24, 0.02), f(0.1, 2.3, 0.03)], 0.012, 10)  # conduit to the alert lamp
    bx(m, "steel_dark", (0.28, 0.14, 0.06), f(0, 2.3, 0.03), rx(SLOPE), bevel=0.01)
    m.box("lamp_red", (0.2, 0.07, 0.04), f(0, 2.3, 0.07), rx(SLOPE), bevel=0.015, color=0.7)
    for x in (-0.07, 0, 0.07):
        m.tube("steel_satin", [f(x, 2.24, 0.05), f(x, 2.245, 0.1), f(x, 2.355, 0.1), f(x, 2.36, 0.05)], 0.004, 5, caps=False)
    m.collide((3.8, 0.66, 0.26), (0, 0.33, 0.13)).collide((1.0, 0.6, 0.2), (0, 0.98, 0.1))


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
    sl(m, "deck", -w / 2, w / 2, -0.2, 0.003, -0.255, 0.0, bevel=0)  # a hair above the room floors
    sl(m, "steel_satin", -w / 2, w / 2, -0.2, -0.012, -0.3, -0.255, bevel=0)  # half of the track the leaf runs in
    m.collide((w, 0.3, 0.5), (0, -0.15, -0.2))


@piece(far=ROOM)
def ob_wall_window(m):
    """Leaning wall with real glass above the knee. The shell outside needs a matching gap."""
    length = math.hypot(H - KNEE, LEAN)
    r = rx(SLOPE)
    sl(m, "belly", -2.12, 2.12, -0.3, KNEE - 0.012, -0.14, -0.042, bevel=0)
    sl(m, "belly", -2, 2, -0.3, 0.14, -0.04, 0.05, bevel=0.01)
    for x in (-1, 1):
        bx(m, "mid", (1.98, KNEE - 0.2, 0.05), (x, KNEE / 2 + 0.08, -0.025), bevel=0.01)
        for sx in (-1, 1):
            for y in (0.32, 1.06):
                m.cyl("steel_satin", 0.014, 0.004, (x + sx * 0.84, y, 0), rx(90), seg=6)
    sl(m, "orange", -2, 2, KNEE - 0.012, KNEE + 0.045, -0.16, 0.05, bevel=0.012)
    f = lambda x, y, off: [x, *_lean(y, off)[1:]]
    for x in (-0.98, 0.98):
        bx(m, "glass", (1.9, length - 0.12, 0.03), f(x, (H + KNEE) / 2, -0.05), r, bevel=0)
        for y, h in ((KNEE + 0.055, 0.11), (H - 0.1, 0.05)):  # gasket and clamp strips
            bx(m, "rubber", (1.9, h, 0.062), f(x, y, -0.05), r, bevel=0.004)
    bx(m, "mid", (3.996, 0.14, 0.14), f(0, H - 0.05, -0.05), r, bevel=0.01)
    for x, w in ((-1.95, 0.1), (0, 0.12), (1.95, 0.1)):
        bx(m, "mid", (w, length, 0.16), f(x, (H + KNEE) / 2, -0.04), r, bevel=0)
        if x:
            bx(m, "mid", (0.16, length + 0.1, 0.05), f(x * 1.03, (H + KNEE) / 2, -0.1), r, bevel=0)  # shuts the corner of two window walls
        for y in (KNEE + 0.25, 2.2, H - 0.3):
            m.cyl("steel_satin", 0.013, 0.006, f(x, y, 0.04), rx(SLOPE + 90), seg=6)
    m.collide((4, KNEE, 0.3), (0, KNEE / 2, -0.15))
    m.collide((4, length, 0.12), [0, *_lean((H + KNEE) / 2, -0.06)[1:]], rx(SLOPE))


def door_pad(m, at):
    """Door control on a wall to +Z: a small lit page, a green and a red key, a cable into the frame."""
    x, y, z = at
    bx(m, "belly", (0.15, 0.25, 0.04), (x, y, z + 0.02), bevel=0.008)
    page(m, "ostrell_lock", (0.116, 0.078), (x, y + 0.06, z + 0.0432))
    for i, c in enumerate(("#4F7566", "#9A3B2C")):
        m.cyl("steel_satin", 0.022, 0.006, (x - 0.032 + 0.064 * i, y - 0.045, z + 0.04), rx(90), seg=18)
        m.cyl("plastic", 0.017, 0.008, (x - 0.032 + 0.064 * i, y - 0.045, z + 0.044), rx(90), seg=18, bevel=0.002, color=c)
    m.box("paint_white", (0.05, 0.004, 0.001), (x, y - 0.095, z + 0.0405), bevel=0)


@piece(far=ROOM)
def ob_wall_door(m):
    """Leaning wall with a doorway. Two back to back, 0.6 m apart, share one ob_door_leaf."""
    for a, b in ((-2, -0.95), (0.95, 2)):
        lean_wall(m, a, b)
    portal(m, -0.24, 0.62)
    length = (H - DOOR[1] - 0.28) + 0.1  # filler above the lintel
    bx(m, "sage", (1.9, length + 0.12, 0.06), [0, *_lean(H - length / 2, -0.03)[1:]], rx(SLOPE))
    for s in (-1, 1):  # behind the cut corners of the frame
        bx(m, "sage", (0.22, 0.56, 0.06), [s * 0.83, *_lean(2.3, -0.036)[1:]], rx(SLOPE), bevel=0)
    bx(m, "steel_dark", (0.3, 0.1, 0.08), (0, 2.4, 0.655))
    m.box("lamp_green", (0.22, 0.05, 0.03), (0, 2.4, 0.69), bevel=0.006, color=0.5)
    door_pad(m, (0.86, 1.25, 0.62))


@piece(far=ROOM)
def ob_bulkhead_door(m):
    """Upright end wall with the same doorway."""
    w, h = DOOR
    o = [(-2, 0), (-w / 2, 0), (-w / 2, h - 0.28), (-w / 2 + 0.28, h), (w / 2 - 0.28, h), (w / 2, h - 0.28), (w / 2, 0), (2, 0), (2, H), (-2, H)]
    e = 0.03  # the opening a little wider than the frame in front of it
    o = [o[0], *[(x + math.copysign(e, x), y + e if y else 0) for x, y in o[1:7]], *o[7:]]
    plate(m, "grey", o, 0.06, (0, 0, -0.06))
    sl(m, "belly", -2, -w / 2 - 0.24, -0.3, 0.12, -0.1, 0.012, bevel=0.004)
    sl(m, "belly", w / 2 + 0.24, 2, -0.3, 0.12, -0.1, 0.012, bevel=0.004)
    portal(m, -0.24, 0.12)
    for s in (-1, 1):
        door_pad(m, (s * 1.36, 1.45, 0))
        m.tube("yellow", [(s * 1.1, 0.95, 0), (s * 1.1, 0.95, 0.06), (s * 1.1, 0.98, 0.085), (s * 1.1, 1.77, 0.085), (s * 1.1, 1.8, 0.06), (s * 1.1, 1.8, 0)], 0.017, 12)
        for y in (0.95, 1.8):
            m.cyl("steel_dark", 0.034, 0.008, (s * 1.1, y, 0), rx(90), seg=16)
        for y in (0.35, 2.9):
            for x in (1.0, 1.9):
                m.cyl("steel_satin", 0.014, 0.004, (s * x, y, 0), rx(90), seg=6)
        m.collide((2 - w / 2, H, 0.3), (s * (2 + w / 2) / 2, H / 2, -0.15))
    m.collide((4, H - h, 0.3), (0, (H + h) / 2, -0.15))


@piece(far=ROOM)
def ob_bulkhead(m):
    """Upright end wall, plain."""
    for x in (-1, 1):
        for y0, y1 in ((0.0, 1.6), (1.62, H)):
            sl(m, "grey", x - 0.99, x + 0.99, y0, y1, -0.06, 0)
        for sx in (-1, 1):
            for y in (0.35, 1.5, 1.74, 2.9):
                m.cyl("steel_satin", 0.014, 0.004, (x + sx * 0.88, y, 0), rx(90), seg=6)
    sl(m, "belly", -2, 2, 0, H, -0.2, -0.06, bevel=0)
    sl(m, "belly", -2, 2, -0.3, 0.12, -0.1, 0.012, bevel=0.004)
    m.collide((4, H, 0.3), (0, H / 2, -0.15))


def teeth(x0, x1, y, n, d):
    """Sawtooth edge points from x0 to x1 about height y."""
    return [(x0 + (x1 - x0) * i / (2 * n), y + (d if i % 2 else -d)) for i in range(2 * n + 1)]


@piece()
def ob_door_leaf(m):
    """Sliding leaf: two plates meeting in a sawtooth, a framed slit window, a let-in grip. Stands on its own origin, centred in depth."""
    w, h = DOOR
    slit = [(-0.24, 1.64), (0.24, 1.64), (0.24, 1.82), (-0.24, 1.82)]
    grip = [(-0.17, 0.74), (0.17, 0.74), (0.17, 0.88), (-0.17, 0.88)]
    plate(m, "steel_dark", [(-w / 2 - 0.05, -0.01), (w / 2 + 0.05, -0.01), (w / 2 + 0.05, h + 0.06), (-w / 2 - 0.05, h + 0.06)], 0.05, (0, 0, -0.025), holes=[slit])
    lo, hi = teeth(-w / 2 + 0.03, w / 2 - 0.03, 1.1, 4, 0.09), teeth(w / 2 - 0.03, -w / 2 + 0.03, 1.14, 4, 0.09)
    m.box("glass", (0.5, 0.2, 0.012), (0, 1.73, 0), bevel=0)
    for z, r in ((0.025, I3), (-0.025, ry(180))):
        q = Mesh()
        plate(q, "mid", [(-w / 2 + 0.03, 0.03), (w / 2 - 0.03, 0.03), *lo[::-1]], 0.028, holes=[grip])
        plate(q, "grey", [(w / 2 - 0.03, h - 0.02), (-w / 2 + 0.03, h - 0.02), *hi[::-1]], 0.028, holes=[slit])
        for x0, x1, y0, y1 in ((-0.27, 0.27, 1.812, 1.85), (-0.27, 0.27, 1.61, 1.648), (-0.27, -0.232, 1.648, 1.812), (0.232, 0.27, 1.648, 1.812)):
            sl(q, "steel_dark", x0, x1, y0, y1, 0.0, 0.036, bevel=0.004)
        bx(q, "black", (0.346, 0.146, 0.006), (0, 0.81, 0.001), bevel=0)
        q.rod("orange", (-0.17, 0.81, 0.022), (0.17, 0.81, 0.022), 0.012, seg=14)
        for x in (-0.6, 0.6):
            for y in (0.12, 0.95, 1.32, 2.12):
                q.cyl("steel_satin", 0.013, 0.005, (x, y, 0.028), rx(90), seg=12)
        sl(q, "yellow", -0.6, 0.6, 0.3, 0.33, 0.02, 0.031, bevel=0)
        m.merge(q, (0, 0, z), r)
    m.collide((w + 0.1, h, 0.1), (0, h / 2, 0))


@piece(far=ROOM)
def ob_floor(m):
    """Grey plates with a slatted walkway down the middle along Z, and white dashes beside it."""
    m.collide((4, 0.3, 4), (0, -0.15, 0))
    sl(m, "belly", -2, 2, -0.3, -0.06, -2, 2, bevel=0, skip="-y")
    for x0, x1 in ((-2, -1.22), (-1.22, -0.42), (0.42, 1.22), (1.22, 2)):
        for z in (-1, 1):
            sl(m, "deck", x0 + 0.01, x1 - 0.01, -0.05, 0, z - 0.99, z + 0.99, bevel=0.008)
    for i in range(40):
        sl(m, "grate", -0.36, 0.36, -0.03, 0, -2 + 0.1 * i + 0.02, -2 + 0.1 * i + 0.075, bevel=0)
    for s in (-1, 1):
        sl(m, "mid", s * 0.39 - 0.03, s * 0.39 + 0.03, -0.04, 0.002, -2, 2, bevel=0)
        for i in range(5):
            sl(m, "paint_white", s * 0.5 - 0.02, s * 0.5 + 0.02, 0, 0.003, -1.8 + 0.8 * i, -1.45 + 0.8 * i, bevel=0)


@piece(far=ROOM)
def ob_floor_plain(m):
    m.collide((4, 0.3, 4), (0, -0.15, 0))
    sl(m, "belly", -2, 2, -0.3, -0.05, -2, 2, bevel=0, skip="-y")
    for x in (-1.5, -0.5, 0.5, 1.5):
        for z in (-1, 1):
            sl(m, "deck", x - 0.49, x + 0.49, -0.045, 0, z - 0.99, z + 0.99, bevel=0.008)
            for s in (-1, 1):
                m.cyl("steel_dark", 0.02, 0.0012, (x + s * 0.4, 0, z + s * 0.9), seg=8)  # screws, two to a plate


def square_lamp(m, x, z, y=H, s=0.42):
    """Square lamp let into a frame, with a cross bar guard and four screws."""
    e = s / 2 + 0.03
    bx(m, "steel_dark", (s + 0.02, 0.05, s + 0.02), (x, y - 0.022, z), bevel=0)
    for k in (-1, 1):
        bx(m, "steel_dark", (s + 0.12, 0.09, 0.06), (x, y - 0.04, z + k * e), bevel=0.008)
        bx(m, "steel_dark", (0.06, 0.09, s), (x + k * e, y - 0.04, z), bevel=0.008)
        for j in (-1, 1):
            m.cyl("steel_satin", 0.01, 0.004, (x + k * e, y - 0.085, z + j * e), rx(180), seg=6)
        m.rod("steel_satin", (x - s / 2, y - 0.072, z + k * s / 6), (x + s / 2, y - 0.072, z + k * s / 6), 0.005, seg=8)
        m.rod("steel_satin", (x + k * s / 6, y - 0.076, z - s / 2), (x + k * s / 6, y - 0.076, z + s / 2), 0.005, seg=8)
    m.box("lamp_cool", (s, 0.01, s), (x, y - 0.052, z), bevel=0)


@piece(far=ROOM)
def ob_ceiling_run(m):
    """Passage ceiling along Z: square lamps between pipe and cable runs."""
    sl(m, "roof", -2, 2, H, H + 0.12, -2, 2, bevel=0)
    for x, r, c in ((-0.95, 0.075, "steel_dark"), (-0.78, 0.05, "steel"), (-0.6, 0.035, "red"), (-0.45, 0.02, "black"), (-0.39, 0.02, "black"),
                    (0.95, 0.075, "steel_dark"), (0.77, 0.045, "red"), (0.62, 0.05, "steel"), (0.46, 0.025, "black")):
        m.rod(c, (x, H - 0.13, -2), (x, H - 0.13, 2), r, seg=16 if r > 0.03 else 10)
    for z in (-1, 1):
        bx(m, "mid", (2.3, 0.05, 0.12), (0, H - 0.028, z))
        for s in (-1, 1):  # clamp bar under the pipes, on two studs
            bx(m, "steel_dark", (0.72, 0.012, 0.05), (s * 0.68, H - 0.212, z), bevel=0.002)
            for x in (0.335, 1.03):
                m.rod("steel_satin", (s * x, H - 0.05, z), (s * x, H - 0.225, z), 0.007, seg=8, caps=True)
        for s in (-1, 1):
            m.rod("steel_dark", (s * 1.12, H, z), (s * 1.12, H - 0.42, z), 0.012, seg=10)
    for z in (-1.985, 1.985):  # the plates they go through, into the wall or the next length
        for s in (-1, 1):
            bx(m, "mid", (0.78, 0.2, 0.026), (s * 0.69, H - 0.135, z), bevel=0.004)
    for s in (-1, 1):  # hand rails, turned up into the ceiling at both ends
        x = s * 1.12
        bend = [(H - 0.32 - 0.1 * math.sin(a), 1.95 - 0.1 * (1 - math.cos(a))) for a in np.linspace(0, math.pi / 2, 6)]
        half = [(x, y, z) for y, z in [(H, 1.95), *bend]]
        m.tube("yellow", [(x, y, -z) for x, y, z in half] + half[::-1], 0.022, 12)
    square_lamp(m, 0, 0)


@piece(far=ROOM)
def ob_ceiling(m):
    """Room ceiling, 4 m, one square lamp and a beam each way."""
    sl(m, "roof", -2, 2, H, H + 0.12, -2, 2, bevel=0)
    for z in (-1.9, 1.9):
        bx(m, "mid", (3.998, 0.1, 0.19), (0, H - 0.045, z), bevel=0.02)
    m.rod("steel_dark", (-1.2, H - 0.1, -2), (-1.2, H - 0.1, 2), 0.05, seg=16)
    m.rod("orange", (-1.05, H - 0.07, -2), (-1.05, H - 0.07, 2), 0.02, seg=10)
    for z in (-1.9, 1.9):  # both go through a clamp on the beam, which is also where they end
        bx(m, "steel_dark", (0.26, 0.2, 0.215), (-1.13, H - 0.09, z), bevel=0.01)
    for z in (-0.9, 0.9):
        m.lathe("steel_satin", [(0.05, -0.02), (0.056, -0.018), (0.056, 0.018), (0.05, 0.02)], (-1.2, H - 0.1, z), rx(90), seg=16)
        bx(m, "steel_dark", (0.26, 0.05, 0.05), (-1.13, H - 0.022, z), bevel=0.003)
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

    def heads(lo, hi, paint, rad, pitch=0.55, inset=0.14):
        """Screws round every facet, and a dark joint down each corner."""
        mat, c = mc(paint)
        for i in range(8):
            q = np.array([lo[i], lo[(i + 1) % 8], hi[(i + 1) % 8], hi[i]])
            n = np.cross(q[1] - q[0], q[3] - q[0])
            n *= np.sign(n @ (q.mean(0) - [0, q[:, 1].mean(), 0])) / np.linalg.norm(n)
            mid = q.mean(0)
            d = mid - q
            e = q + d / np.linalg.norm(d, axis=1, keepdims=True) * inset * 1.5
            for j in range(4):
                a, b = e[j], e[(j + 1) % 4]
                k = max(1, round(np.linalg.norm(b - a) / pitch))
                for t in range(k):
                    m.cyl("steel", rad, rad * 0.45, a + (b - a) * t / k, O.align_y(n), seg=6, color=0.75)
            m.rod("black", q[0], q[3], 0.012, seg=5)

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
    heads(md, hi, "grey", 0.03)
    heads(lo, md, "belly", 0.022)
    m.lathe("rubber", [(r * 0.86, 0.0), (r * 0.9, 0.0), (r * 0.88, 0.1), (r * 0.84, 0.1)], (0, 0.9 * k, 0), ry(0), seg=32)  # seal the house turns on
    for s in (-1, 1):  # lifting eyes, and a grab rail up to the sight
        O.torus(m, "steel_satin", 0.11 * k, 0.025 * k, (s * r * 0.3, 4.06 * k, r * 0.18), ry(90), 20, 8)
    # crew hatch on the roof, with hinges, a grip and a lock
    m.cyl("steel_dark", 0.44 * k, 0.07 * k, (-r * 0.16, 3.98 * k, -r * 0.12), seg=28, bevel=0.015)
    for x in (-0.18, 0.18):
        bx(m, "belly", (0.09 * k, 0.1 * k, 0.2 * k), (-r * 0.16 + x * k, 4.03 * k, -r * 0.12 - 0.42 * k), bevel=0.008)
    m.tube("steel_satin", [(-r * 0.16 - 0.14 * k, 4.04 * k, -r * 0.1), (-r * 0.16 - 0.14 * k, 4.13 * k, -r * 0.1), (-r * 0.16 + 0.14 * k, 4.13 * k, -r * 0.1), (-r * 0.16 + 0.14 * k, 4.04 * k, -r * 0.1)], 0.013, 8)
    for x in ((-0.85, 0.85) if twin else (0,)):
        x *= k
        bx(m, "belly", (1.0 * k, 1.1 * k, 2.2 * k), (x, 2.7 * k, r * 0.62), rx(-4), bevel=0.06)
        d = np.array([0, math.sin(math.radians(7)), math.cos(math.radians(7))])
        o = np.array([x, 2.75 * k, r * 0.75])
        m.rod("steel_dark", o, o + d * barrel * 0.45, 0.3 * k, seg=24, caps=True)
        m.rod("steel_dark", o + d * barrel * 0.4, o + d * barrel, 0.17 * k, seg=24, caps=True)
        for t in (0.45, 0.6, 0.75, 0.96):
            m.rod("steel", o + d * barrel * t, o + d * (barrel * t + 0.5 * k), 0.26 * k, seg=24, caps=True)
        m.cyl("black", 0.11 * k, 0.004, o + d * barrel, O.align_y(d), seg=20)  # bore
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
            for f in range(4):  # the ring that carries the arms
                m.beam("steel_dark", ry(90 * f) @ np.array([w, y, w]), ry(90 * f) @ np.array([w, y, -w]), 0.1)
            for a in (0, 90):
                bx(m, "steel", (3.6, 0.12, 0.5 - a / 1000), (0, y + a / 900, 0), ry(a), bevel=0)
            for s in (-1, 1):
                m.rod("steel", (s * 1.7, y, 0), (s * 1.7, y + 1.0, 0), 0.06, seg=14, caps=True)
                m.rod("white_panel", (s * 1.7, y + 0.35, 0), (s * 1.7, y + 1.0, 0), 0.1, seg=16, caps=True)
    bx(m, "steel_dark", (0.95, 0.12, 0.95), (0, 30, 0), bevel=0.02)
    m.rod("steel_dark", (0, 30, 0), (0, 33, 0), 0.07, seg=14)
    m.sphere("lamp_red", 0.3, (0, 33.2, 0), seg=18, rings=9)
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
    b = lambda x, y, z: np.array([0, 6, 0]) + r @ np.array([x, y, z])
    for x in (-3.6, -1.2, 1.2, 3.6):  # frame, feed boxes and cables on its back
        bx(m, "mid", (0.22, 7.0, 0.3), b(x, 0, -0.38), r, bevel=0)
    for y in (-2.2, 2.2):
        bx(m, "grey", (8.6, 0.26, 0.2), b(0, y, -0.6), r, bevel=0)
    for x in (-2.4, 0, 2.4):
        bx(m, "sage", (1.3, 1.6, 0.45), b(x, 0.6, -0.45), r, bevel=0.04)
        m.tube("black", [b(x, -0.2, -0.5), b(x, -0.9, -0.6), b(x * 0.5, -1.6, -0.6), b(x * 0.2, -2.6, -0.6)], 0.05, 6)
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
def drawer(m, x, y, w, h, z, tag=1, paint="sage", prints="ostrell"):
    """Clamped locker drawer: a pressed front with a raised edge, a bar handle, two clips and a printed stores tag. Its face is at z."""
    bx(m, paint, (w - 0.024, h - 0.024, 0.03), (x, y, z - 0.012), bevel=0.006, skip="")
    t = 0.014
    for sx in (-1, 1):
        bx(m, paint, (t, h - 0.06, 0.008), (x + sx * (w / 2 - 0.035), y, z + 0.005), bevel=0, skip="-z")
    for sy in (-1, 1):
        bx(m, paint, (w - 0.084, t, 0.008), (x, y + sy * (h / 2 - 0.035), z + 0.005), bevel=0, skip="-z")
    O.pull(m, (x, y + h * 0.09, z + 0.003), min(0.2, w * 0.4))
    for s in (-1, 1):
        O.latch(m, (x + s * w * 0.36, y + h / 2 - 0.045, z + 0.002))
    O.tag(m, tag, (x, y - h * 0.2, z + 0.003), scale=min(1.0, h * 0.4 / 0.082) if prints == "ostrell" else 1.5, prints=prints)


def cabinet(m, w, h, d, cols, rows, tags, paint="sage", dark="sage_dark", top="steel_dark", prints="ostrell"):
    """Bank of drawers on a recessed plinth, front to +Z. `tags` from the top left."""
    bx(m, "black", (w - 0.06, 0.08, d - 0.08), (0, 0.04, -0.01), bevel=0)
    bx(m, dark, (w, h - 0.115, d), (0, 0.08 + (h - 0.115) / 2, 0), bevel=0.008)
    bx(m, top, (w + 0.03, 0.035, d + 0.05), (0, h - 0.0175, 0.01), bevel=0.008)
    cw, ch = w / cols, (h - 0.135) / rows
    for i in range(cols):
        for j in range(rows):
            drawer(m, -w / 2 + cw * (i + 0.5), 0.09 + ch * (j + 0.5), cw, ch, d / 2 + 0.014, tags[(rows - 1 - j) * cols + i], paint, prints)
    m.collide((w, h, d), (0, h / 2, 0))


@piece(far=70)
def ob_p_lockers(m):
    """Low bank of nine clamped drawers, 1.8 x 1.2 m. Fits under the lean."""
    cabinet(m, 1.8, 1.2, 0.5, 3, 3, (1, 2, 10, 5, 13, 21, 7, 22, 24))


@piece(far=70)
def ob_p_lockers_kit(m):
    """The same with service kit set down on it: a helmet, folded blankets, a clipboard and a mug."""
    cabinet(m, 1.8, 1.2, 0.5, 3, 3, (8, 9, 23, 6, 14, 4, 11, 12, 18))
    h = gear("armour/ostrell_medium_helmet")
    m.merge(h, np.array([-0.55, 1.2, 0]) - ry(200) @ np.array([0, 1.475, 0]), ry(200))
    O.folded(m, (0.62, 1.2, -0.02), 0, 0.36, 0.3, (O.DRAB, O.KHAKI))
    P.clipboard(m, (0.08, 1.2, 0.03), 12, "ost_kit")
    O.cup(m, (0.32, 1.2, 0.12), 60, "#5B6250")


@piece(far=70)
def ob_p_lockers_med(m):
    """Clinic drawers, white, with dressings, a steel dish and jars on top."""
    cabinet(m, 1.8, 1.2, 0.5, 3, 3, [f"drawer_{i}" for i in (0, 1, 2, 3, 4, 5, 6, 7, 0)], "white", "grey", "steel_satin", "goods")
    O.carton_stack(m, (-0.66, 1.2, -0.05), 6)
    O.carton_stack(m, (-0.38, 1.2, -0.08), -9, 4, ("gloves", "med_2"))
    O.bins(m, (0.6, 1.2, -0.08), 0, 3, 2, 5, True, scale=0.95)
    m.lathe("steel_clean", [(0, 1.2), (0.1, 1.2), (0.125, 1.245), (0.13, 1.247), (0.121, 1.243), (0.097, 1.207), (0, 1.206)], (0.05, 0, 0.06), seg=28, crease=60)
    for i in range(3):
        m.rod("steel_clean", (-0.04 + 0.03 * i, 1.211, 0.02), (0.10 + 0.02 * i, 1.241, 0.1), 0.003, seg=6)


@piece(far=70)
def ob_p_gunrack(m):
    """Five service carbines standing in a locked rack, one place empty, 2 m wide, 1.24 m tall."""
    bx(m, "belly", (2, 0.1, 0.46), (0, 0.07, 0), bevel=0.008)
    for x in (-0.9, 0.9):
        bx(m, "black", (0.12, 0.02, 0.4), (x, 0.01, 0), bevel=0)
    bx(m, "mid", (1.94, 1.06, 0.03), (0, 0.65, -0.195), bevel=0.004)
    for s in (-1, 1):
        plate(m, "belly", [(-0.23, 0.12), (0.2, 0.12), (0.16, 0.5), (0.11, 1.0), (0.04, 1.2), (-0.23, 1.2)], 0.03, (s * 0.985 - 0.015, 0, 0), ry(90) @ np.diag([-1.0, 1, -1]))
    bx(m, "sage", (1.94, 0.05, 0.05), (0, 0.86, -0.155), bevel=0.006)  # back bar, and the locking bar in front
    m.rod("orange", (-0.97, 0.86, 0.075), (0.97, 0.86, 0.075), 0.012, seg=12)
    bx(m, "steel_dark", (0.09, 0.11, 0.05), (0.92, 0.86, 0.09), bevel=0.006)
    m.cyl("steel_clean", 0.014, 0.004, (0.92, 0.87, 0.115), rx(90), seg=16)
    bx(m, "black", (0.004, 0.014, 0.002), (0.92, 0.87, 0.1195), bevel=0)
    bx(m, "sage", (1.94, 0.03, 0.02), (0, 0.15, 0.2), bevel=0.004)
    for i in range(6):
        x = -0.8 + 0.31 * i
        for s in (-1, 1):  # rubber forks and butt cups
            bx(m, "rubber", (0.018, 0.028, 0.13), (x + s * 0.047, 0.86, -0.07), bevel=0.005)
            bx(m, "rubber", (0.012, 0.05, 0.12), (x + 0.042 + s * 0.086, 0.145, -0.03), bevel=0)
        O.card(m, f"{i + 1}", (x, 1.06, -0.18), w=0.05, h=0.04)
        if i != 3:
            O.rifle(m, (x, 0.12, -0.03), 0, (O.KHAKI, O.SAGE, O.GREY)[i % 3])
    m.text("paint_white", "ARMS 06", 0.045, (-0.72, 0.047, 0.2305), depth=0.002)
    m.collide((2, 1.25, 0.46), (0, 0.62, 0))


def seat(m, y=0.46):
    """Station seat: a pressed shell with a rolled edge, three pads, a harness lying in it and hinged arm rests."""
    bx(m, "belly", (0.5, 0.045, 0.46), (0, y - 0.02, 0.08), bevel=0.015)
    O.pad(m, (0.45, 0.07, 0.43), (0, y, 0.09), color=mc("seat")[1], crown=0.018)
    r = rx(-8)
    at = lambda x, h, z: np.array([0, y, -0.165]) + r @ np.array([x, h, z])
    shell = [(-0.25, 0.0), (0.25, 0.0), (0.25, 0.62), (0.17, 0.86), (-0.17, 0.86), (-0.25, 0.62)]
    plate(m, "belly", shell, 0.03, at(0, 0, -0.045), r)
    for s in (-1, 1):  # side wings and ribs pressed in the back
        bx(m, "belly", (0.03, 0.54, 0.07), at(s * 0.236, 0.34, 0.0), r, bevel=0.01)
        bx(m, "mid", (0.035, 0.66, 0.02), at(s * 0.12, 0.38, -0.055), r, bevel=0.005)
    bx(m, "mid", (0.34, 0.03, 0.02), at(0, 0.7, -0.055), r, bevel=0.005)
    stand = r @ rx(90)
    O.pad(m, (0.4, 0.05, 0.52), at(0, 0.31, -0.02), stand, mc("seat")[1], 0.018)
    O.pad(m, (0.29, 0.06, 0.17), at(0, 0.73, -0.022), stand, mc("seat")[1], 0.012)
    web = mc("webbing")[1]
    for s in (-1, 1):
        q = [at(s * 0.09, 0.62, -0.016), at(s * 0.09, 0.6, 0.012), at(s * 0.1, 0.57, 0.062), at(s * 0.1, 0.4, 0.07), at(s * 0.075, 0.2, 0.07), at(s * 0.05, 0.12, 0.085), (s * 0.03, y + 0.095, 0.09)]
        O.strap(m, q, 0.04, web)
        O.strap(m, [(s * 0.22, y + 0.02, 0.0), (s * 0.215, y + 0.088, 0.02), (s * 0.12, y + 0.095, 0.08), (s * 0.02, y + 0.095, 0.1)], 0.04, web, up=(0, 0, 1))
        bx(m, "steel_satin", (0.05, 0.022, 0.012), at(s * 0.1, 0.44, 0.075), r, bevel=0.002)
        bx(m, "belly", (0.034, 0.2, 0.05), (s * 0.262, y + 0.1, -0.12), rx(-8), bevel=0.004)  # arm rest and its hinge
        m.cyl("steel_satin", 0.02, 0.05, (s * 0.262 - 0.025, y + 0.2, -0.13), rz(-90), seg=16)
        bx(m, "belly", (0.05, 0.03, 0.32), (s * 0.275, y + 0.205, 0.02), bevel=0.01)
        bx(m, "rubber", (0.046, 0.012, 0.22), (s * 0.275, y + 0.224, 0.03), bevel=0.005)
        bx(m, "yellow", (0.052, 0.034, 0.05), (s * 0.275, y + 0.205, 0.17), bevel=0.01)
    m.cyl("steel_satin", 0.036, 0.018, (0, y + 0.094, 0.095), seg=20, bevel=0.004)  # quick-release buckle
    m.box("red", (0.034, 0.008, 0.012), (0, y + 0.115, 0.095), ry(20), bevel=0.002)


@piece(far=60)
def ob_p_jumpseat(m):
    """Folding seat for a passage or an airlock, on a bolted bracket, with a kit locker under it."""
    seat(m)
    bx(m, "mid", (0.34, 0.415, 0.3), (0, 0.214, -0.04), bevel=0.01)
    bx(m, "sage", (0.29, 0.28, 0.014), (0, 0.23, 0.113), bevel=0.005)
    O.pull(m, (0, 0.27, 0.12), 0.12)
    O.card(m, "AIR", (0, 0.16, 0.12), w=0.09, h=0.04)
    bx(m, "steel_dark", (0.44, 0.012, 0.38), (0, 0.006, -0.04), bevel=0.003)
    for sx in (-1, 1):
        for z in (-0.19, 0.11):
            m.cyl("steel_satin", 0.014, 0.01, (sx * 0.195, 0.012, z), seg=6)
        m.beam("steel_dark", (sx * 0.19, 0.02, -0.17), (sx * 0.19, 0.44, 0.24), 0.02, 0.03, bevel=0.003)
    m.collide((0.55, 0.5, 0.55), (0, 0.25, 0.05)).collide((0.52, 0.86, 0.12), (0, 0.9, -0.24))


@piece(far=60)
def ob_p_chair(m):
    """Swivel station seat on a round pedestal with a height lever."""
    seat(m)
    m.lathe("steel_dark", [(0, 0), (0.25, 0), (0.255, 0.006), (0.25, 0.018), (0.09, 0.034), (0.062, 0.05), (0.055, 0.09), (0.055, 0.24), (0.05, 0.245), (0, 0.245)], (0, 0, 0.05), seg=28, crease=45)
    m.cyl("steel_clean", 0.034, 0.16, (0, 0.24, 0.05), seg=20)
    m.cyl("steel_dark", 0.1, 0.03, (0, 0.392, 0.05), seg=24, bevel=0.006)
    for i in range(6):
        m.cyl("steel_satin", 0.013, 0.008, np.array([0, 0.022, 0.05]) + ry(60 * i) @ np.array([0, 0, 0.2]), seg=6)
    m.rod("steel_satin", (0.06, 0.4, 0.06), (0.25, 0.4, 0.16), 0.006, seg=8)
    m.sphere("rubber", 0.014, (0.25, 0.4, 0.16), seg=12, rings=6)
    m.collide((0.5, 0.5, 0.5), (0, 0.25, 0.05)).collide((0.5, 0.86, 0.12), (0, 0.9, -0.24))


def bunk(m, seeds=(0, 1), made=(True, True), cols=("#5B6250", "#5B6250")):
    """Two bunks, 2 m along X, head at -X: a frame of square tube, drawers under, a ladder, guard rail and reading lamps."""
    for k, y in enumerate((0.5, 1.5)):
        for z in (-0.41, 0.41):
            bx(m, "mid", (1.94, 0.09, 0.03), (0, y - 0.075, z), bevel=0.004)
        for x in (-0.955, 0.955):
            bx(m, "mid", (0.03, 0.09, 0.8), (x, y - 0.075, 0), bevel=0.004)
        bx(m, "sage_dark", (1.9, 0.016, 0.8), (0, y - 0.05, 0), bevel=0)
        for x in (-0.6, 0, 0.6):  # bearers under the board
            bx(m, "mid", (0.04, 0.035, 0.8), (x, y - 0.078, 0), bevel=0)
        O.bed(m, (0, y - 0.042, 0), 0, 1.88, 0.76, 0.1, cols[k], True, seeds[k], made[k])
        # reading lamp on a bracket at the head
        bx(m, "steel_dark", (0.1, 0.09, 0.03), (-0.935, y + 0.36, -0.39), bevel=0.004)
        m.rod("steel_dark", (-0.92, y + 0.36, -0.375), (-0.86, y + 0.38, -0.32), 0.008, seg=8)
        m.lathe("steel_dark", [(0, 0), (0.012, 0), (0.03, 0.012), (0.038, 0.06), (0.034, 0.06), (0, 0.045)], (-0.86, y + 0.395, -0.315), rx(150) @ rz(-20), seg=14, crease=60)
        m.lathe("lamp_warm", [(0.034, 0.05), (0, 0.05)], (-0.86, y + 0.395, -0.315), rx(150) @ rz(-20), seg=16, color=0.6)
    for x in (-0.985, 0.985):
        for z in (-0.41, 0.41):
            bx(m, "mid", (0.05, 1.9, 0.05), (x, 0.95, z), bevel=0.006)
            bx(m, "rubber", (0.062, 0.03, 0.062), (x, 0.015, z), bevel=0)
            bx(m, "rubber", (0.052, 0.012, 0.052), (x, 1.905, z), bevel=0)
    bx(m, "sage_dark", (1.9, 0.3, 0.74), (0, 0.235, -0.01), bevel=0.004)
    for i in range(3):
        drawer(m, -0.63 + 0.63 * i, 0.235, 0.63, 0.3, 0.375, (7, 17, 8)[i])
    # guard rail with both ends turned down, and a ladder hooked on it
    m.tube("orange", [(-0.45, 1.44, 0.425), (-0.45, 1.72, 0.425), (-0.42, 1.76, 0.425), (0.42, 1.76, 0.425), (0.45, 1.72, 0.425), (0.45, 1.44, 0.425)], 0.014, 8)
    for x in (0.56, 0.9):
        m.tube("orange", [(x, 0.015, 0.47), (x, 1.72, 0.47), (x, 1.76, 0.455), (x, 1.76, 0.425), (x, 1.7, 0.415), (x, 1.44, 0.425)], 0.014, 8)
        m.cyl("rubber", 0.019, 0.03, (x, 0, 0.47), seg=12)
    for y in (0.3, 0.58, 0.86, 1.14, 1.42):
        m.rod("steel_satin", (0.56, y, 0.47), (0.9, y, 0.47), 0.012, seg=8)
    m.collide((2.06, 0.6, 0.9), (0, 0.3, 0)).collide((2.06, 0.25, 0.9), (0, 1.5, 0))


@piece(far=70)
def ob_p_bunk(m):
    bunk(m)


@piece(far=70)
def ob_p_bunk_b(m):
    """A bunk somebody got out of in a hurry, with a jacket on the post and boots underneath."""
    bunk(m, (7, 3), (False, True), ("#7D7053", "#5B6250"))
    m.merge(garment("m", "#5B6250", "jacket"), (-1.09, 1.86, 0.1), ry(90), (0.86, 1, 0.86))
    m.rod("steel_satin", (-1.0, 1.84, 0.1), (-1.1, 1.85, 0.1), 0.008, seg=8, caps=True)
    m.rod("steel_satin", (-0.985, 1.84, -0.4), (-0.985, 1.84, 0.4), 0.012, seg=10)
    m.merge(boots(), (-0.75, 0, 0.62), ry(170))


def readout(m, name, size, at, rot):
    """Screen set in a housing with a rim, keys under it and vents behind. `at` is the middle of the glass."""
    w, h = size
    put = lambda x, y, z: np.asarray(at, float) + rot @ np.array([x, y, z])
    bx(m, "belly", (w + 0.07, h + 0.09, 0.05), put(0, -0.01, -0.03), rot, bevel=0.01)
    for s in (-1, 1):
        bx(m, "belly", (0.03, h + 0.09, 0.02), put(s * (w / 2 + 0.02), -0.01, 0.003), rot, bevel=0.004)
    bx(m, "belly", (w + 0.01, 0.022, 0.02), put(0, h / 2 + 0.024, 0.003), rot, bevel=0.004)
    bx(m, "belly", (w + 0.01, 0.045, 0.02), put(0, -h / 2 - 0.032, 0.003), rot, bevel=0.004)
    for i in range(5):
        m.box("plastic", (0.032, 0.016, 0.006), put(-0.12 + 0.05 * i, -h / 2 - 0.032, 0.015), rot, bevel=0.002, color="#5C6266" if i else "#C2622B")
    O.louvres(m, put(0, 0.01, -0.055), rot @ ry(180), w * 0.6, 5, 0.025)
    if name == "ostrell_scope":
        scope(m, size, at, rot)
    else:
        page(m, name, size, at, rot)


def scope(m, size, at, rot):
    """Radar page: range rings, bearing marks, a sweep and named contacts beside a list."""
    w, h = size
    put = lambda x, y, z=0.001: np.asarray(at, float) + rot @ np.array([x, y, z])
    m.box("screen_page", (w, h, 0.002), put(0, 0, -0.0005), rot, bevel=0)
    cx, R = -w / 2 + h * 0.5, h * 0.44
    for k in (0.33, 0.66, 1.0):
        m.lathe("screen_ink", [(R * k + 0.0012, 0), (R * k - 0.0012, 0)][::-1], put(cx, 0), rot @ rx(90), seg=40, color=0.7 if k < 1 else 1.0)
    for a in range(0, 360, 30):
        d = np.array([math.sin(math.radians(a)), math.cos(math.radians(a))])
        m.beam("screen_ink", put(cx + d[0] * R * 0.93, d[1] * R * 0.93), put(cx + d[0] * R, d[1] * R), 0.0025, 0.0004, bevel=0)
    m.beam("screen_ink", put(cx, 0), put(cx + R * 0.72, R * 0.69), 0.003, 0.0004, bevel=0)
    x0 = cx + R + 0.03
    for i, (r, a, s, amber) in enumerate(((0.45, 70, "TERN 117", 0), (0.8, 205, "HAULER 6", 0), (0.6, 300, "UNKNOWN", 1), (0.3, 160, "STOAT 2", 0))):
        mat = "screen_mark" if amber else "screen_ink"
        p = (cx + R * r * math.sin(math.radians(a)), R * r * math.cos(math.radians(a)))
        m.box(mat, (0.009, 0.009, 0.0004), put(*p), rot @ rz(45), bevel=0)
        m.text(mat, str(i + 1), 0.012, put(p[0] + 0.009, p[1] + 0.004), rot, 0.0004, align="l")
        m.text(mat, f"{i + 1}  {s}", h * 0.055, put(x0, h * 0.28 - h * 0.13 * i), rot, 0.0004, align="l")
    m.text("screen_ink", "WATCH", h * 0.075, put(x0, h * 0.40), rot, 0.0004, align="l")
    m.text("screen_ink", "RANGE 40 KM", h * 0.05, put(x0, -h * 0.42), rot, 0.0004, align="l")


def console(m, left, right):
    """Watch desk, 1.9 m wide: a kick space for the feet, sloped switch deck, two screens on arms, cabinet doors behind. Sit on the +Z side."""
    top = [(-0.35, 0.62), (0.40, 0.62), (0.42, 0.66), (0.42, 0.74), (-0.03, 0.96), (-0.35, 0.96)]
    plate(m, "mid", top, 1.9, (0.95, 0, 0), ry(-90))
    for s in (-1, 1):  # end cheeks and the pedestal between them
        plate(m, "belly", [(-0.35, 0), (0.12, 0), (0.4, 0.62), (0.44, 0.65), (0.44, 0.76), (-0.03, 0.99), (-0.37, 0.99), (-0.37, 0)], 0.035, (s * 0.955 + 0.0175, 0, 0), ry(-90))
    sl(m, "mid", -0.94, 0.94, 0.08, 0.62, -0.35, -0.02, bevel=0)
    sl(m, "black", -0.94, 0.94, 0, 0.08, -0.32, -0.05, bevel=0)
    for x in (-0.62, 0, 0.62):  # covers in the knee space and behind
        bx(m, "sage_dark", (0.58, 0.46, 0.012), (x, 0.36, -0.014), bevel=0.004)
        bx(m, "sage", (0.58, 0.8, 0.012), (x, 0.52, -0.356), bevel=0.004)
        O.louvres(m, (x, 0.76, -0.362), ry(180), 0.3, 6, 0.024)
        for sx in (-1, 1):  # a bolted cover: the desk stands against a wall
            for y in (0.17, 0.87):
                m.cyl("steel_satin", 0.011, 0.004, (x + sx * 0.25, y, -0.362), rx(-90), seg=6)
    m.rod("steel_satin", (-0.945, 0.14, 0.13), (0.945, 0.14, 0.13), 0.016, seg=14)  # foot rail
    r = rx(26.05)
    f = lambda x, y, z: np.array([0, 0.85, 0.195]) + r @ np.array([x, y, z])  # on the sloped deck: y stands out of it
    bx(m, "belly", (1.78, 0.008, 0.42), f(0, 0.002, 0), r, bevel=0.002)
    up = r @ rx(-90)
    # left: keyed blocks; middle: toggles under guards; right: dials and a trackball
    for b, (x0, cols, tone) in enumerate(((-0.84, 8, "#5C6266"), (-0.40, 6, "#8A8D8E"))):
        bx(m, "steel_dark", (0.05 * cols + 0.02, 0.006, 0.23), f(x0 + 0.025 * cols, 0.008, 0.05), r, bevel=0.002)
        for i in range(cols):
            for j in range(4):
                k = (i * 5 + j * 3 + b) % 17
                m.box("plastic", (0.038, 0.012, 0.04), f(x0 + 0.025 + 0.05 * i, 0.016, -0.03 + 0.052 * j), r, bevel=0.003,
                      color="#C2622B" if k == 0 else "#B8923A" if k == 7 else tone)
    for i in range(6):
        x = 0.0 + 0.055 * i
        m.cyl("steel_satin", 0.012, 0.006, f(x, 0.006, 0.02), r, seg=6)
        m.beam("steel_clean", f(x, 0.01, 0.02), f(x, 0.036, 0.02 + (0.012 if i % 3 else -0.012)), 0.006, 0.006, bevel=0.001)
        m.box("lamp_green" if i % 3 else "lamp_amber", (0.01, 0.004, 0.01), f(x, 0.007, -0.03), r, bevel=0, color=0.25)
    m.text("paint_white", "LINES", 0.016, f(0.13, 0.0065, 0.075), up, depth=0.0004)
    for i in range(3):
        m.lathe("plastic", [(0.024, 0), (0.024, 0.004), (0.019, 0.006), (0.017, 0.024), (0.014, 0.027), (0, 0.027)], f(0.42 + 0.09 * i, 0.006, -0.02), r, seg=20, color=INK)
        m.box("paint_white", (0.002, 0.001, 0.014), f(0.42 + 0.09 * i, 0.0335, -0.028), r, bevel=0)
    m.lathe("steel_dark", [(0.05, 0), (0.048, 0.012), (0.036, 0.014)], f(0.72, 0.006, 0.05), r, seg=24)
    m.sphere("plastic", 0.036, f(0.72, 0.008, 0.05), seg=20, rings=10, color="#8E221A")
    m.lathe("red", [(0.026, 0), (0.026, 0.012), (0.03, 0.016), (0.03, 0.026), (0.024, 0.031), (0, 0.032)], f(0.82, 0.006, -0.11), r, seg=22)  # stop button
    m.lathe("yellow", [(0.044, 0), (0.044, 0.004), (0.026, 0.004)], f(0.82, 0.006, -0.11), r, seg=24)
    bx(m, "rubber", (1.8, 0.03, 0.05), (0, 0.745, 0.425), bevel=0.012)  # wrist rail
    q = rx(-10)
    for x, w, name in ((-0.46, 0.76, left), (0.44, 0.72, right)):
        at = np.array([x, 1.275, -0.17])
        readout(m, name, (w, 0.42), at, q)
        for s in (-1, 1):
            m.beam("steel_dark", (x + s * 0.18, 0.95, -0.24), at + q @ np.array([s * 0.18, -0.1, -0.06]), 0.04, 0.02, bevel=0.003)
        m.tube("rubber", smooth_path([(x + 0.05, 1.2, -0.24), (x + 0.05, 1.06, -0.3), (x + 0.06, 0.95, -0.29)], 4), 0.009, 7)
        m.lathe("rubber", [(0.022, 0), (0.022, 0.006), (0.009, 0.014)], (x + 0.06, 0.96, -0.29), seg=12)  # where it goes into the desk
    m.collide((1.95, 0.99, 0.82), (0, 0.495, 0.03))
    m.collide((1.8, 0.55, 0.12), (0, 1.24, -0.2))


for _n, _l, _r in (("ob_p_console", "ostrell_scope", "ostrell_law"), ("ob_p_console_b", "ostrell_relay", "ostrell_scope"), ("ob_p_console_c", "ostrell_guns", "ostrell_power"),
                   ("ob_p_console_med", "ostrell_vitals", "ostrell_ward"), ("ob_p_console_hire", "ostrell_hire", "ostrell_parts")):
    console(KIT.add(_n, Mesh(), 80), _l, _r)


@piece(far=80)
def ob_p_plot(m):
    """Plotting table, eight-sided, 2.6 m: Ondra, its rings and moons drawn in light under a rim with key pads."""
    a = np.array([(math.cos(math.radians(45 * i + 22.5)), math.sin(math.radians(45 * i + 22.5))) for i in range(8)])
    mat, c = mc("mid")
    m.prism("black", a * 0.86, 0.08, color=1.0)
    m.prism(mat, a * 0.93, 0.68, (0, 0.08, 0), color=c)
    m.prism(mat, a * 1.3, 0.13, (0, 0.78, 0), color=c, holes=[a * 1.13])
    m.prism(mat, a * 1.3, 0.02, (0, 0.76, 0), color=c * 0.7)
    for i in range(8):
        r = ry(45 * i)
        w = 0.93 * math.cos(math.radians(22.5))
        bx(m, "sage", (0.56, 0.48, 0.014), r @ np.array([0, 0.42, w + 0.004]), r, bevel=0.004)
        for s in (-1, 1):
            m.cyl("steel_satin", 0.012, 0.006, r @ np.array([s * 0.24, 0.6, w + 0.011]), r @ rx(90), seg=6)
        if i % 2:
            O.louvres(m, r @ np.array([0, 0.375, w + 0.011]), r, 0.3, 6, 0.028)
        else:
            O.pull(m, r @ np.array([0, 0.44, w + 0.011]), 0.14, r)
        m.beam("steel_dark", r @ np.array([0, 0.7, w - 0.02]), r @ np.array([0, 0.775, 1.12]), 0.05, 0.03, bevel=0.003)
        for k in range(5):  # keys on the rim
            m.box("plastic", (0.032, 0.012, 0.032), r @ np.array([-0.1 + 0.05 * k, 0.913, 1.125]), r, bevel=0.003, color="#5C6266" if k else "#C2622B")
    m.prism("screen_page", a * 1.135, 0.004, (0, 0.886, 0))
    up, flat = 0.892, rx(-90)
    m.lathe("screen_mark", [(0.13, up), (0, up)], seg=32)
    for r in (0.19, 0.215, 0.24):
        m.lathe("screen_ink", [(r + 0.004, up), (r - 0.004, up)], seg=44)
    for r, t, s in ((0.45, 40, "ORU"), (0.66, 170, "HALE"), (0.9, 285, "SILL")):
        m.lathe("screen_ink", [(r + 0.0018, up), (r - 0.0018, up)], seg=64, color=0.7)
        p = ry(t) @ np.array([r, 0, 0])
        m.lathe("screen_ink", [(0.032, up + 0.001), (0, up + 0.001)], p, seg=20)
        m.text("screen_ink", s, 0.032, p + [0.045, up, 0.016], flat, 0.0004, align="l")
    m.text("screen_mark", "ONDRA", 0.036, (0, up, 0.33), flat, 0.0004)
    for k, (r, t, s) in enumerate(((0.55, 15, "BASTION"), (0.78, 110, "PICKET 9"), (0.55, 230, "CONVOY"), (0.8, 330, "UNKNOWN"))):
        p, mat = ry(t) @ np.array([r, up, 0]), "screen_mark" if k == 3 else "screen_ink"
        m.box(mat, (0.02, 0.0006, 0.02), p, ry(45), bevel=0)
        m.text(mat, s, 0.02, p + [0.022, 0, 0.01], flat, 0.0004, align="l")
    O.cup(m, (0.35, 0.91, 1.12), 200, "#5B6250", scale=0.92)
    m.collide((2.3, 0.92, 2.3), (0, 0.46, 0)).collide((2.0, 0.92, 2.0), (0, 0.46, 0), ry(45))


def counter(m, title, things):
    """Serving counter, 4 m, under a header with a roller shutter. Shelves on the keeper's side (-Z); `things` dresses the top."""
    sl(m, "black", -1.96, 1.96, 0, 0.09, -0.24, 0.24, bevel=0)
    sl(m, "sage_dark", -2.0, 2.0, 0.09, 0.95, 0.2, 0.3, bevel=0.004)  # front, ends, floor and shelves
    for x in (-1.985, -0.66, 0.66, 1.985):
        sl(m, "sage_dark", x - 0.015, x + 0.015, 0.09, 0.95, -0.3, 0.2, bevel=0)
    for y in (0.1, 0.5):
        sl(m, "mid", -1.97, 1.97, y - 0.01, y + 0.012, -0.28, 0.2, bevel=0)
    bx(m, "timber_dark", (4.1, 0.05, 0.76), (0, 0.985, 0), bevel=0.012)
    bx(m, "steel_satin", (4.1, 0.014, 0.012), (0, 0.985, 0.383), bevel=0.003)
    for i in range(6):
        x = -1.66 + 0.664 * i
        bx(m, "sage", (0.63, 0.76, 0.016), (x, 0.53, 0.306), bevel=0.005)
        for sx in (-1, 1):
            for y in (0.2, 0.86):
                m.cyl("steel_satin", 0.011, 0.005, (x + sx * 0.28, y, 0.314), rx(90), seg=6)
    m.rod("steel_satin", (-1.9, 0.16, 0.38), (1.9, 0.16, 0.38), 0.018, seg=12, caps=True)  # foot rail
    for s in (-1, 1):
        m.rod("rubber", (s * 1.885, 0.16, 0.38), (s * 1.915, 0.16, 0.38), 0.023, seg=12, caps=True)
    for x in (-1.6, 0, 1.6):
        m.rod("steel_dark", (x, 0.16, 0.31), (x, 0.16, 0.38), 0.011, seg=8)
    for i, x in enumerate((-1.3, 0.0, 1.35)):  # stock under the top
        O.crate(m, (x - 0.25, 0.512, -0.04), 180, (0.46, 0.27, 0.34), ("#5E685F", "#7D7053", "#4C5A66")[i], ("tag_13", "tag_05", "tag_22")[i])
        O.box(m, (x + 0.3, 0.112, -0.05), 176, (0.4, 0.26, 0.32), "#A07A4E", ("tag_06", "tag_21", "tag_18")[i], i)
    for x in (-2.11, 2.11):  # posts stand outside the top
        bx(m, "mid", (0.1, 2.36, 0.12), (x, 1.18, -0.1), bevel=0.006)
        bx(m, "steel_dark", (0.16, 0.014, 0.2), (x, 0.007, -0.1), bevel=0.003)
        bx(m, "steel_dark", (0.03, 1.36, 0.05), (x - np.sign(x) * 0.065, 1.69, -0.1), bevel=0)  # shutter guide
    bx(m, "mid", (4.34, 0.32, 0.26), (0, 2.5, -0.1), bevel=0.01)
    if title:
        m.text("paint_white", title, 0.15, (0, 2.425, 0.032), depth=0.004, track=0.12)
    n = 9
    for i in range(n):  # rolled shutter: curved slats and a lift bar
        m.rod("steel", (-2.03, 2.33 - 0.04 * i, -0.1), (2.03, 2.33 - 0.04 * i, -0.1), 0.0215, seg=8)
    bx(m, "steel_dark", (4.06, 0.04, 0.035), (0, 2.33 - 0.04 * n, -0.1), bevel=0.006)
    O.pull(m, (0, 2.33 - 0.04 * n, -0.083), 0.2)
    things(m)
    m.collide((4.1, 1.01, 0.74), (0, 0.5, 0)).collide((4.34, 0.5, 0.2), (0, 2.42, -0.1))
    for x in (-2.11, 2.11):
        m.collide((0.1, 2.36, 0.12), (x, 1.18, -0.1))


Y = 1.01


def _till(m, x, screen="ostrell_parts", yaw=0):
    """Small counter screen on a foot, facing the customer, with a card reader beside it."""
    q = Mesh()
    bx(q, "belly", (0.2, 0.016, 0.16), (0, 0.008, 0), bevel=0.005)
    q.beam("steel_satin", (0, 0.012, -0.045), np.array([0, 0.27, 0]) + rx(-22) @ np.array([0, -0.06, -0.04]), 0.05, 0.02, bevel=0)
    t = rx(-22)
    readout(q, screen, (0.34, 0.24), np.array([0, 0.27, 0.0]), t)
    bx(q, "belly", (0.09, 0.03, 0.13), (0.27, 0.016, 0.08), rx(8), bevel=0.008)
    for i in range(9):
        q.box("plastic", (0.016, 0.004, 0.014), np.array([0.27, 0.016, 0.08]) + rx(8) @ np.array([-0.022 + 0.022 * (i % 3), 0.017, 0.0 + 0.02 * (i // 3)]), rx(8), bevel=0.001, color="#8A8D8E")
    m.merge(q, (x, Y, 0.05), ry(yaw))


def _tea(m, x):
    O.flask(m, (x, Y, -0.16), 25, "#4C5A66")
    O.cup(m, (x + 0.2, Y, -0.1), 40, "#5B6250")
    O.cup(m, (x + 0.3, Y, -0.17), 130, "#C9C2B4")


def _stores(m):
    _till(m, 0.9)
    _tea(m, -1.55)
    P.clipboard(m, (0.1, Y, 0.06), 8, "ost_issued")
    O.fuse(m, (-0.55, Y, 0.0), 0)
    O.fuse(m, (-0.45, Y, 0.04), 0)
    m.lathe("steel_clean", [(0.045, 0), (0.05, 0.006), (0.042, 0.03), (0.02, 0.045), (0.008, 0.047), (0.007, 0.056), (0, 0.057)], (1.55, Y, 0.2), seg=26, crease=50)  # bell


def _drugs(m):
    _till(m, 0.95, "ostrell_ward")
    for i, s in enumerate(("flask_0", "flask_1", "med_2")):
        O.can(m, (-1.6 + 0.16 * i, Y, -0.16), 6 * i, ("#6E4B33", "#D5D2C8", "#8FA39A")[i], s, 0.05, 0.15, "goods", "ceramic_bone")
    O.carton_stack(m, (-0.85, Y, -0.12), -5, 2)
    P.clipboard(m, (0.1, Y, 0.06), -8, "ost_triage")
    m.lathe("steel_clean", [(0, 0), (0.1, 0), (0.125, 0.045), (0.13, 0.047), (0.121, 0.043), (0.097, 0.007), (0, 0.006)], (-0.35, Y, 0.05), seg=28, crease=60)


def _papers(m):
    _till(m, 0.95, "ostrell_customs")
    P.clipboard(m, (0.25, Y, 0.08), 8, "ost_manifest")
    P.clipboard(m, (-0.05, Y, 0.02), -14, "ost_fines")
    P.bench_lamp(m, (-0.6, Y, -0.2), 15)
    m.lathe("timber", [(0, 0), (0.018, 0), (0.02, 0.02), (0.01, 0.03), (0.012, 0.06), (0.017, 0.075), (0.01, 0.088), (0, 0.09)], (-0.35, Y, 0.1), seg=18, crease=60)  # stamp and pad
    bx(m, "red", (0.09, 0.012, 0.06), (-0.35, Y + 0.006, 0.2), bevel=0.003)
    _tea(m, -1.6)


def _fence(m):
    _tea(m, -1.6)
    P.bench_lamp(m, (0.5, Y, -0.2), -10)
    P.meter(m, (0.2, Y, 0.05), 20)
    P.toolbox(m, (-0.55, Y, -0.08), 8, "#5E685F")
    O.fuse(m, (0.85, Y + 0.03, 0.12), 0, tilt=rz(90))
    O.cloth(m, (0.95, Y, -0.1), 0)
    m.merge(gear("blades/ostrell_knife"), (1.35, Y + 0.022, 0.05), ry(70) @ rz(90))


def _parts(m):
    _till(m, 0.95)
    O.bins(m, (-1.55, Y, -0.12), 180, 3, 2, 3)
    P.spanner(m, (0.2, Y, 0.12), 20)
    O.can(m, (-0.95, Y, -0.1), 10, "#B8923A", "tag_12", 0.05, 0.12)
    O.can(m, (-0.82, Y, -0.13), -20, "#5E685F", "tag_24", 0.05, 0.12)
    m.lathe("steel_satin", [(0.05, 0), (0.09, 0), (0.09, 0.03), (0.075, 0.035), (0.075, 0.05), (0.05, 0.05), (0.05, 0)], (-0.2, Y, 0.05), seg=32, crease=40)  # bearing
    O.cloth(m, (-0.5, Y, 0.05), 30)


for _n, _t, _f in (("ob_p_counter", "STORES", _stores), ("ob_p_counter_med", "DISPENSARY", _drugs), ("ob_p_counter_papers", "PAPERS", _papers),
                   ("ob_p_counter_fence", "", _fence), ("ob_p_counter_parts", "PARTS", _parts)):
    counter(KIT.add(_n, Mesh(), 80), _t, _f)


def rack(m, rows, seed, w=2.0, h=2.0):
    """Open steel shelving, 2 m wide and tall: slotted posts, lipped trays, cross ties behind. `rows` fill the shelves from the floor up."""
    for x in (-1, 1):
        for z in (-0.23, 0.23):
            bx(m, "mid", (0.045, h, 0.04), (x * (w / 2 - 0.022), h / 2, z), bevel=0.003)
            bx(m, "steel_dark", (0.07, 0.008, 0.07), (x * (w / 2 - 0.022), 0.004, z), bevel=0)
            for k in range(9):
                m.box("black", (0.012, 0.03, 0.001), (x * (w / 2 - 0.022), 0.22 + 0.2 * k, z + 0.0205 * np.sign(z)), bevel=0)
    for s in (-1, 1):
        m.beam("steel_dark", (-s * (w / 2 - 0.03), 0.15, -0.245), (s * (w / 2 - 0.03), h - 0.1, -0.245 - 0.006 * s), 0.025, 0.005, bevel=0)
    g = np.random.default_rng(seed)
    for y, fill in zip((0.12, 0.58, 1.06, 1.54), rows):
        bx(m, "sage_dark", (w - 0.02, 0.014, 0.46), (0, y - 0.007, 0), bevel=0)
        for z in (-0.235, 0.235):
            bx(m, "sage_dark", (w - 0.02, 0.05, 0.012), (0, y - 0.025, z), bevel=0.002)
        fill(m, y, g)
    m.collide((w + 0.04, h, 0.5), (0, h / 2, 0))


def _row(widths, make):
    """Things side by side along a shelf, with small uneven gaps."""
    def fill(m, y, g):
        gap = (1.86 - sum(widths)) / len(widths)
        x = -0.93
        for i, w in enumerate(widths):
            make(m, (x + (w + gap) / 2, y, 0.02 * (g.random() - 0.5)), 5 * (g.random() - 0.5), i, w)
            x += w + gap
    return fill


def blankets(m, at, yaw, i, w):
    O.folded(m, at, yaw, w, 0.36, ((O.DRAB, O.KHAKI, O.LINEN), (O.KHAKI, O.DRAB), (O.LINEN, O.LINEN, O.LINEN), (O.DRAB, O.DRAB))[i % 4], 0.048)


def fuses(m, at, yaw, i, w):
    """Slotted wooden tray with six fuses standing in it."""
    q = Mesh()
    bx(q, "orange", (w, 0.02, 0.36), (0, 0.01, 0))
    for s in (-1, 1):
        bx(q, "orange", (w, 0.12, 0.014), (0, 0.06, s * 0.173), bevel=0.003)
        bx(q, "orange", (0.014, 0.12, 0.336), (s * (w / 2 - 0.007), 0.06, 0), bevel=0.003)
    for k in range(6):
        if (i, k) in ((1, 4), (2, 2), (2, 5)):
            continue
        O.fuse(q, ((k % 3 - 1) * w * 0.29, 0.02, 0.08 - 0.16 * (k // 3)), 0)
    O.tag(q, 4, (0, 0.06, 0.18), scale=0.95, holder=False)
    m.merge(q, at, ry(yaw))


CRATE = ("#5E685F", "#7D7053", "#4C5A66", "#8E3A2C", "#6F7274")


def totes(tags, h=0.27):
    return lambda m, at, yaw, i, w: O.crate(m, at, yaw, (w, h - 0.02 * (i % 2), 0.38), CRATE[(i * 2 + tags[0]) % 5], f"tag_{tags[i % len(tags)]:02d}")


def cartons(tags, h=0.26, color="#A07A4E"):
    """Cardboard boxes. `tags` are numbers of stores tags, or names of sheets in the goods set."""
    def make(m, at, yaw, i, w):
        t = tags[i % len(tags)]
        O.box(m, at, yaw, (w, h - 0.05 * ((i * 2) % 3), 0.36), color, t if isinstance(t, str) else f"tag_{t:02d}", i, "goods" if isinstance(t, str) else "ostrell")
    return make


def tins(tags, colors, r=0.06):
    def make(m, at, yaw, i, w):
        for k, z in enumerate((0.1, -0.06)):
            O.can(m, np.array(at) + [0.012 * k, 0, z], yaw * 4, colors[i % len(colors)], f"tag_{tags[i % len(tags)]:02d}", r, 0.17)
    return make


def helmets(m, at, yaw, i, w):
    m.merge(gear("armour/ostrell_light_helmet" if i % 2 else "armour/ostrell_medium_helmet"), np.array(at) - ry(180 + 3 * yaw) @ np.array([0, 1.475, 0]), ry(180 + 3 * yaw))


@piece(far=70)
def ob_p_shelf(m):
    """Stores rack: crates, folded blankets, fuses in trays, boxes."""
    rack(m, (_row((0.5, 0.42, 0.5), totes((19, 13, 2), 0.3)), _row((0.36, 0.36, 0.36, 0.36), blankets), _row((0.36, 0.36, 0.36), fuses),
             _row((0.4, 0.3, 0.44, 0.32), cartons((1, 17, 1, 6)))), 66)


@piece(far=70)
def ob_p_shelf_b(m):
    """Stores rack: helmets, tins, crates of kit."""
    rack(m, (_row((0.56, 0.44, 0.56), totes((20, 22, 10), 0.3)), _row((0.44, 0.34, 0.44, 0.3), cartons((8, 23, 9, 14))),
             _row((0.13,) * 4, tins((12, 11, 24, 18), ("#5E685F", "#B8923A", "#6F7274", "#8E3A2C"))), _row((0.34, 0.3, 0.44, 0.36), lambda m, at, yaw, i, w: (helmets if i == 1 else totes((3, 1, 16, 6), 0.26))(m, at, yaw, i, w))), 12)


@piece(far=70)
def ob_p_shelf_parts(m):
    """Garage rack: bins of small parts, drive belts, tins, brake drums."""
    def bins(m, at, yaw, i, w):
        O.bins(m, np.array(at) + [0, 0, 0.08], 0, 4, 2, 11 + i)

    def drums(m, at, yaw, i, w):
        for k in range(2):
            m.lathe("steel_satin", [(0.05, 0), (0.17, 0), (0.17, 0.02), (0.15, 0.025), (0.15, 0.09), (0.17, 0.095), (0.17, 0.11), (0.05, 0.11), (0.05, 0)], np.array(at) + [0, 0.112 * k, 0], seg=24, color=0.7 + 0.1 * k, crease=40)

    def belts(m, at, yaw, i, w):
        for k in range(3):
            O.torus(m, "rubber", 0.15 - 0.01 * k, 0.014, np.array(at) + [0.01 * k, 0.014 + 0.028 * k, 0], seg=28, n=6)
    rack(m, (_row((0.36, 0.36, 0.36, 0.36), drums), _row((0.34, 0.34, 0.44, 0.36), lambda m, at, yaw, i, w: (belts if i < 2 else cartons((15, 15, 15, 5), 0.24))(m, at, yaw, i, w)),
             _row((0.13,) * 4, tins((12, 24, 12, 11), ("#5E685F", "#B8923A", "#6F7274", "#8E3A2C"))), _row((0.42, 0.5, 0.5), lambda m, at, yaw, i, w: (bins if i == 1 else totes((15, 1, 21), 0.24))(m, at, yaw, i, w))), 31)


@piece(far=70)
def ob_p_shelf_med(m):
    """Clinic rack: linen, dressings, jars."""
    def jars(m, at, yaw, i, w):
        for z in (0.09, -0.06):
            O.can(m, np.array(at) + [0, 0, z], yaw * 3, ("#D5D2C8", "#6E4B33", "#8FA39A", "#D5D2C8")[i % 4], ("flask_1", "flask_0", "med_2", "med_1")[i % 4], 0.055, 0.17, "goods", "ceramic_bone")
    rack(m, (_row((0.5, 0.42, 0.5), totes((3, 17, 23), 0.3)), _row((0.36, 0.36, 0.36, 0.36), lambda m, at, yaw, i, w: O.folded(m, at, yaw, w, 0.36, (O.LINEN, "#8FA39A", O.LINEN)[: 2 + i % 2], 0.048)),
             _row((0.13, 0.13, 0.13, 0.13, 0.13), jars), _row((0.34, 0.3, 0.34, 0.3), cartons(("med_0", "gloves", "med_3", "med_1"), color="#D8D2C4"))), 5)


def table(m):
    """Mess table, 2.4 m, one folded top with a bench fixed on each side."""
    bx(m, "sage", (2.4, 0.03, 0.76), (0, 0.765, 0), bevel=0.01)
    for z in (-0.365, 0.365):
        bx(m, "steel_satin", (2.4, 0.034, 0.014), (0, 0.764, z * 1.045), bevel=0.004)
    bx(m, "steel_dark", (2.1, 0.05, 0.05), (0, 0.725, 0), bevel=0.004)
    for x in (-0.8, 0.8):
        bx(m, "steel_dark", (0.06, 0.04, 0.66), (x, 0.73, 0), bevel=0.004)
        bx(m, "mid", (0.07, 0.5, 0.12), (x, 0.47, 0), bevel=0.008)
        bx(m, "mid", (0.07, 0.07, 1.7), (x, 0.2, 0), bevel=0.008)
        for s in (-1, 1):
            m.beam(mc("mid")[0], (x, 0.24, s * 0.06), (x, 0.7, s * 0.3), 0.04, 0.03, bevel=0.003, color=mc("mid")[1])
            bx(m, "mid", (0.06, 0.24, 0.06), (x, 0.32, s * 0.8), bevel=0.006)
            bx(m, "mid", (0.06, 0.17, 0.06), (x, 0.085, s * 0.62), bevel=0.006)
            m.cyl("rubber", 0.045, 0.014, (x, 0, s * 0.62), seg=18)
            bx(m, "steel_dark", (0.05, 0.03, 0.26), (x, 0.435, s * 0.8), bevel=0.003)
    for s in (-1, 1):
        bx(m, "belly", (2.3, 0.03, 0.3), (0, 0.463, s * 0.8), bevel=0.01)
        for z in (-0.1, 0, 0.1):
            bx(m, "rubber", (2.2, 0.006, 0.05), (0, 0.479, s * 0.8 + z), bevel=0)
        m.collide((2.3, 0.48, 0.3), (0, 0.24, s * 0.8))
    m.collide((2.4, 0.78, 0.76), (0, 0.39, 0))


@piece(far=70)
def ob_p_table(m):
    """Mess table laid with two trays and mugs."""
    table(m)
    O.mess_tray(m, (-0.65, 0.78, 0.18), 4)
    O.mess_tray(m, (0.25, 0.78, -0.19), 176, seed=5)
    O.cup(m, (-0.36, 0.78, 0.2), 30, "#5B6250")
    O.cup(m, (0.0, 0.78, -0.22), 220, "#5B6250")
    for i, c in enumerate(("#8E3A2C", "#B8923A")):
        m.lathe("plastic", [(0, 0), (0.026, 0), (0.028, 0.01), (0.026, 0.1), (0.014, 0.115), (0.012, 0.13), (0, 0.135)], (0.72 + 0.07 * i, 0.78, 0.02), seg=20, color=c, crease=60)


@piece(far=70)
def ob_p_table_b(m):
    """The same table cleared for work: a clipboard, a hand of cards, a lamp, a carbine being cleaned on a cloth."""
    table(m)
    P.clipboard(m, (-0.85, 0.78, 0.14), 14, "ost_watch")
    m.sheet("cloth", lambda u, v: (-0.32 + 1.12 * u, 0.783 + 0.002 * math.sin(9 * u + 5 * v), -0.2 + 0.4 * v), 10, 4, color="#7D7053")
    O.rifle(m, (-0.22, 0.808, 0.06), 0, O.SAGE, False, tilt=rz(-90) @ ry(-90))
    O.cloth(m, (0.92, 0.78, 0.1), 10, "#8A8D7A")
    O.can(m, (0.92, 0.78, -0.2), 0, "#5E685F", "tag_12", 0.035, 0.1)
    O.cup(m, (-0.6, 0.78, -0.2), 110, "#C9C2B4")


def _over(s, e, y, z):
    """A sheet lying across a bed and hanging down its sides: the point `s` along it from the middle."""
    d = abs(s) - e
    if d <= 0:
        return s, y, z
    t = min(d / 0.03, 1.0)
    return math.copysign(e + 0.022 * math.sin(t * math.pi / 2), s), y - 0.014 * t * t - max(d - 0.03, 0), z


@piece(far=70)
def ob_p_medbed(m):
    """Medical bed, head to -Z: a lifting column on a braked base, a pad with rails that fold, a scan arch on tracks and a drip."""
    bx(m, "steel_dark", (0.62, 0.05, 1.5), (0, 0.105, 0), bevel=0.012)
    for sx in (-1, 1):
        for z in (-0.68, 0.68):
            m.cyl("rubber", 0.05, 0.03, (sx * 0.27 - 0.015, 0.05, z), rz(-90), seg=22)
            m.cyl("steel_satin", 0.028, 0.034, (sx * 0.27 - 0.017, 0.05, z), rz(-90), seg=16)
            bx(m, "steel_dark", (0.05, 0.05, 0.07), (sx * 0.27, 0.1, z), bevel=0.006)
        bx(m, "red", (0.03, 0.012, 0.1), (sx * 0.27, 0.075, 0.76), rx(-12), bevel=0.003)
    bx(m, "white", (0.4, 0.28, 0.62), (0, 0.27, 0), bevel=0.02)
    bx(m, "mid", (0.33, 0.14, 0.54), (0, 0.465, 0), bevel=0)
    for k in range(4):  # bellows
        bx(m, "rubber", (0.35, 0.014, 0.56), (0, 0.42 + 0.026 * k, 0), bevel=0.004)
    bx(m, "steel_satin", (0.78, 0.05, 1.96), (0, 0.55, 0), bevel=0.008)
    bx(m, "white", (0.86, 0.045, 2.04), (0, 0.595, 0), bevel=0.02)
    O.pad(m, (0.76, 0.095, 1.9), (0, 0.607, 0), color="#8FA39A", crown=0.012, r=0.06)
    e = 0.385
    m.sheet("cloth", lambda u, v: _over((v - 0.5) * 2 * (e + 0.12), e, 0.722 + 0.004 * math.sin(9 * u + 4 * v), -0.05 + 1.0 * u + 0.012 * math.sin(6 * v)), 16, 16, color="#4F7A78")
    m.sheet("cloth", lambda u, v: _over((v - 0.5) * 2 * (e + 0.11), e + 0.004, 0.731, -0.09 + 0.2 * u), 4, 16, color="#D8D6CE")
    O.sleeping_pillow(m, (0, 0.712, -0.73), 0, 0.5)
    for s in (-1, 1):  # folding side rails
        x = s * 0.455
        m.tube("steel_clean", [(x, 0.6, 0.02), (x, 0.88, 0.02), (x, 0.91, 0.05), (x, 0.91, 0.75), (x, 0.88, 0.78), (x, 0.6, 0.78)], 0.012, 10)
        m.rod("steel_clean", (x, 0.76, 0.02), (x, 0.76, 0.78), 0.008, seg=8)
        for z in (0.02, 0.78):
            bx(m, "steel_dark", (0.03, 0.06, 0.05), (x - s * 0.01, 0.6, z), bevel=0.004)
        bx(m, "steel_satin", (0.07, 0.03, 1.7), (s * 0.42, 0.545, 0), bevel=0.003)  # track for the arch
        bx(m, "mid", (0.075, 0.1, 0.16), (s * 0.467, 0.545, -0.24), bevel=0.006)  # its carriage
    arch = [(-0.62, 0.36), (-0.485, 0.36), (-0.485, 1.3), (-0.3, 1.47), (0.3, 1.47), (0.485, 1.3), (0.485, 0.36), (0.62, 0.36), (0.62, 1.36), (0.36, 1.62), (-0.36, 1.62), (-0.62, 1.36)]
    plate(m, "white", arch, 0.2, (0, 0, -0.34))
    for z in (-0.342, -0.138):  # edge bands
        s = 1 if z > -0.2 else -1
        for x in (-0.553, 0.553):
            bx(m, "mid", (0.09, 0.9, 0.006), (x, 0.84, z), bevel=0.002)
        for x in (-0.553, 0.553):
            for y in (0.42, 1.26):
                m.cyl("steel_satin", 0.012, 0.005, (x, y, z + s * 0.003), rx(90 * s), seg=6)
    m.box("lamp_green", (0.5, 0.006, 0.04), (0, 1.468, -0.24), bevel=0, color=0.4)
    page(m, "ostrell_vitals", (0.3, 0.13), (0, 1.545, -0.1345))
    bx(m, "black", (0.33, 0.145, 0.006), (0, 1.545, -0.141), bevel=0.001)
    O.drip_stand(m, (0.76, 0, -0.72), 200, 1.9, 1, scale=(0.8, 1, 0.8))
    m.tube("plastic", smooth_path([(0.756, 1.13, -0.713), (0.735, 1.05, -0.68), (0.66, 0.86, -0.6), (0.5, 0.8, -0.56), (0.3, 0.745, -0.5), (0.2, 0.74, -0.45)], 6), 0.0028, 5, color="#C9D6D4")
    m.collide((0.95, 0.75, 2.05), (0, 0.37, 0)).collide((1.24, 1.35, 0.22), (0, 0.95, -0.24)).collide((0.2, 1.9, 0.2), (0.76, 0.95, -0.72))


@piece(far=90)
def ob_p_scan_gate(m):
    """Walk-through scanner filling a passage: 1.5 m wide opening."""
    o = [(-1.7, 0), (-0.75, 0), (-0.75, 2.05), (-0.5, 2.3), (0.5, 2.3), (0.75, 2.05), (0.75, 0), (1.7, 0), (1.7, 1.5), (0.95, 2.95), (-0.95, 2.95), (-1.7, 1.5)]
    plate(m, "mid", o, 0.62, (0, 0, -0.31))
    rim = [(-0.98, 0), (-0.75, 0), (-0.75, 2.05), (-0.5, 2.3), (0.5, 2.3), (0.75, 2.05), (0.75, 0), (0.98, 0), (0.98, 2.14), (0.6, 2.52), (-0.6, 2.52), (-0.98, 2.14)]
    for z in (-0.35, 0.31):
        s = 1 if z > 0 else -1
        plate(m, "belly", rim, 0.04, (0, 0, z))
        f = z + (0.04 if s > 0 else 0)
        q = np.eye(3) if s > 0 else ry(180)
        for x in (-0.865, 0.865):
            bx(m, "black", (0.07, 1.54, 0.006), (x, 1.05, f + s * 0.001), bevel=0)
            m.box("lamp_green", (0.03, 1.5, 0.004), (x, 1.05, f + s * 0.005), bevel=0, color=0.5)
        bx(m, "belly", (1.0, 0.24, 0.07), (0, 2.68, s * 0.335), bevel=0.01)
        m.text("lamp_amber", "WALK THROUGH", 0.085, (0, 2.635, s * 0.3705), q, depth=0.002, color=0.6)
        for x in (-1.32, 1.32):  # service doors
            bx(m, "sage", (0.56, 0.96, 0.02), (x, 0.66, s * 0.318), bevel=0.006)
            O.pull(m, (x, 0.75, s * 0.328), 0.16, q)
            O.louvres(m, (x, 0.38, s * 0.328), q, 0.32, 6, 0.032)
            for sx in (-1, 1):
                O.latch(m, (x + sx * 0.2, 1.08, s * 0.326), q)
            O.gauge(m, (x * 0.96, 1.42, s * 0.31), 0 if s > 0 else 180, 0.06, 0.4 + 0.1 * np.sign(x), "KV")
        bx(m, "yellow", (0.23, 0.12, 0.01), (-0.865, 0.1, f + s * 0.002), bevel=0)
        bx(m, "yellow", (0.23, 0.12, 0.01), (0.865, 0.1, f + s * 0.002), bevel=0)
    for x in (-1, 1):
        for y in (0.4, 0.9, 1.4, 1.9):  # scan bars let into the jambs
            bx(m, "black", (0.012, 0.09, 0.5), (x * 0.746, y, 0), bevel=0)
            m.box("lamp_red", (0.008, 0.02, 0.46), (x * 0.74, y, 0), bevel=0, color=0.6)
    sl(m, "steel_satin", -0.75, 0.75, -0.01, 0.01, -0.33, 0.33, bevel=0.003)
    for i in range(9):
        bx(m, "rubber", (1.4, 0.006, 0.03), (0, 0.0105, -0.26 + 0.065 * i), bevel=0)
    for s in (-1, 1):
        m.tube("rubber", [(s * 1.1, 2.6, 0.1), (s * 1.1, 2.85, 0.1), (s * 1.02, 3.1, 0.1), (s * 0.95, H, 0.1)], 0.03, 12)  # cables up to the ceiling run
        m.collide((0.95, 2.4, 0.7), (s * 1.225, 1.2, 0))
    m.collide((3.4, 0.6, 0.7), (0, 2.65, 0))


BOUNTIES = (("CARGO THEFT, ORU", "R. TALLIS", "OPEN", "4 200"), ("PIRACY, SILL LANE", "TWO SHIPS", "ARMED", "9 500"), ("RUNNING NO LAMPS", "HAULER 31", "OPEN", "800"),
            ("ESCORT TO HALE", "3 HULLS", "OPEN", "2 600"), ("UNPAID FINES", "D. MARSH", "OPEN", "350"), ("ARMED ROBBERY", "UNKNOWN", "ARMED", "6 000"))


@piece(far=90)
def ob_p_jobs(m):
    """Bounty and job board, 2.4 m wide, screen tipped back under the lean. Stand it at TALL."""
    r = rx(-4)
    f = lambda x, y, z=0.0: np.array([0, 1.35, 0]) + r @ np.array([x, y, z])
    for x in (-1.0, 1.0):
        bx(m, "mid", (0.09, 1.86, 0.07), (x, 0.93, -0.12), bevel=0.006)
        bx(m, "steel_dark", (0.14, 0.014, 0.36), (x, 0.007, -0.05), bevel=0.004)
        for z in (-0.19, 0.09):
            m.cyl("steel_satin", 0.014, 0.01, (x, 0.014, z), seg=6)
        for y in (-0.35, 0.35):
            bx(m, "steel_dark", (0.16, 0.08, 0.05), f(x, y, -0.07), r, bevel=0.004)
    bx(m, "belly", (2.4, 1.3, 0.08), f(0, 0, -0.01), r, bevel=0.012)
    for s in (-1, 1):
        bx(m, "belly", (0.05, 1.3, 0.02), f(s * 1.175, 0, 0.038), r, bevel=0.005)
        bx(m, "belly", (2.3, 0.05, 0.02), f(0, s * 0.625, 0.038), r, bevel=0.005)
    for x in (-0.5, 0.5):
        O.louvres(m, f(x, 0.24, -0.05), r @ ry(180), 0.7, 8, 0.035)
    m.tube("rubber", smooth_path([f(0.7, -0.45, -0.05), f(0.75, -0.6, -0.1), (0.86, 0.5, -0.14), (0.95, 0.1, -0.15), (0.95, 0.02, -0.2)], 5), 0.012, 8)
    m.box("screen_page", (2.3, 1.2, 0.008), f(0, 0, 0.031), r, bevel=0)
    z = 0.0365
    m.text("screen_ink", "BOUNTIES", 0.085, f(-1.08, 0.44, z), r, depth=0.0005, align="l")
    m.text("screen_mark", "PAID ON DELIVERY", 0.05, f(1.08, 0.45, z), r, depth=0.0005, align="r")
    m.box("screen_ink", (2.16, 0.004, 0.0006), f(0, 0.385, z), r, bevel=0)
    for i, (what, who, state, pay) in enumerate(BOUNTIES):
        y = 0.27 - 0.145 * i
        c = "screen_mark" if state == "ARMED" else "screen_ink"
        m.text(c, what, 0.05, f(-1.08, y, z), r, depth=0.0005, align="l")
        m.text("screen_ink", who, 0.043, f(-0.12, y, z), r, depth=0.0005, align="l", color=0.75)
        m.text(c, state, 0.043, f(0.52, y, z), r, depth=0.0005, align="l")
        m.text("screen_ink", pay, 0.05, f(1.08, y, z), r, depth=0.0005, align="r")
        m.box("screen_ink", (2.16, 0.0015, 0.0006), f(0, y - 0.045, z), r, bevel=0, color=0.35)
    bx(m, "orange", (2.3, 0.03, 0.17), (0, 0.69, 0.12), bevel=0.008)  # leaning shelf on brackets
    for x in (-0.9, 0, 0.9):
        m.beam("steel_dark", (x, 0.71, 0.04), (x, 0.68, 0.17), 0.03, 0.012, bevel=0)
    m.collide((2.4, 2.0, 0.24), (0, 1.0, -0.03))


@piece(far=140)
def ob_p_fuel(m):
    """Bay fuel point: two hose reels on an armoured pump box, gauges, a red shut-off, a nozzle in its holster and pipes into the floor."""
    bx(m, "yellow", (2.6, 0.1, 1.3), (0, 0.05, 0), bevel=0.015)
    for x in (-1.2, 1.2):
        for z in (-0.55, 0.55):
            m.cyl("steel_satin", 0.03, 0.02, (x, 0.1, z), seg=6)
    lean = 6.34
    plate(m, "sage", [(-0.55, 0), (0.55, 0), (0.35, 1.8), (-0.55, 1.8)], 2.4, (1.2, 0.1, 0), ry(-90))
    r = rx(-lean)
    f = lambda x, y, z=0.0: np.array([x, 0.1 + y * math.cos(math.radians(lean)), 0.55 - y * math.sin(math.radians(lean))]) + r @ np.array([0, 0, z])
    bx(m, "sage_dark", (2.44, 0.05, 0.95), (0, 1.92, -0.1), bevel=0.015)
    for x in (-0.82, 0.82):
        bx(m, "belly", (0.74, 0.86, 0.02), f(x, 0.7, 0.008), r, bevel=0.006)
        q = Mesh()
        O.hose_reel(q, r=0.27, w=0.16)
        m.merge(q, f(x, 0.7, 0.018), r)
    bx(m, "belly", (0.74, 1.5, 0.02), f(0, 0.9, 0.008), r, bevel=0.006)  # middle panel
    for i, (x, v, s) in enumerate(((-0.22, 0.72, "BAR"), (0.0, 0.35, "FLOW"), (0.22, 0.55, "TANK"))):
        q = Mesh()
        O.gauge(q, r=0.085, value=v, name=s)
        m.merge(q, f(x, 1.42, 0.018), r)
    m.text("paint_white", "FUEL", 0.085, f(0, 1.535, 0.0185), r, depth=0.002)
    q = Mesh()
    O.handwheel(q, r=0.13, stem=0.1)
    m.merge(q, f(-0.17, 1.12, 0.018), r)
    m.text("paint_white", "SHUT OFF", 0.03, f(-0.17, 0.93, 0.0185), r, depth=0.001)
    # nozzle in a holster, its hose back to the left reel
    bx(m, "steel_dark", (0.13, 0.2, 0.09), f(0.18, 1.06, 0.06), r, bevel=0.01)
    a = f(0.18, 0.9, 0.09)
    m.cyl("steel_clean", 0.022, 0.3, a, r, seg=18)
    m.lathe("plastic", [(0.0, 0), (0.034, 0), (0.038, 0.02), (0.038, 0.14), (0.026, 0.17), (0, 0.17)], f(0.18, 1.16, 0.09), r, seg=20, color="#8E221A", crease=50)
    m.tube("steel_dark", [f(0.18, 1.2, 0.12), f(0.18, 1.2, 0.19), f(0.18, 1.3, 0.19), f(0.18, 1.32, 0.12)], 0.009, 8)
    m.tube("rubber", smooth_path([f(0.18, 1.32, 0.09), f(0.17, 1.37, 0.14), f(0.05, 1.05, 0.28), f(-0.05, 0.55, 0.3), f(-0.3, 0.2, 0.25), f(-0.7, 0.24, 0.16), f(-0.82, 0.42, 0.1)], 7), 0.024, 10)
    m.tube("rubber", smooth_path([f(0.82, 0.42, 0.1), f(0.6, 0.12, 0.16), (0.3, 0.13, 0.62), (0.05, 0.125, 0.6), (0.05, 0.06, 0.6)], 6), 0.024, 10)
    m.cyl("steel_satin", 0.04, 0.03, (0.05, 0.1, 0.6), seg=20, bevel=0.005)
    for x, c in ((-0.6, "steel_satin"), (0.0, "orange"), (0.6, "steel_satin")):  # supply pipes behind, down to flanges in the plinth
        m.tube(c, smooth_path([(x, 1.35, -0.53), (x, 1.35, -0.6), (x, 1.2, -0.62), (x, 0.6, -0.62), (x, 0.06, -0.62)], 4), 0.04, 14)
        m.cyl("steel_satin", 0.075, 0.025, (x, 0.1, -0.6), seg=20, bevel=0.004)
        m.cyl("steel_satin", 0.07, 0.02, (x, 1.35, -0.55), rx(-90), seg=20)
    for s in (-1, 1):  # lifting eyes, side vents
        O.torus(m, "steel_satin", 0.045, 0.012, (s * 1.05, 1.98, -0.1), rx(90), 20, 7)
        O.louvres(m, (s * 1.2, 1.2, -0.1), ry(s * 90), 0.5, 8, 0.05)
    m.collide((2.6, 1.95, 1.3), (0, 0.97, 0))


@piece(far=160)
def ob_p_repair(m):
    """Repair stand, 5 m tall: a jointed arm with a welding head on a turntable, and a rack of hull plates beside it."""
    mat, c = mc("mid")
    m.prism(mat, [(1.0 * math.cos(math.radians(45 * i + 22.5)), 1.0 * math.sin(math.radians(45 * i + 22.5))) for i in range(8)], 0.3, color=c)
    for i in range(8):
        m.cyl("steel_satin", 0.035, 0.03, ry(45 * i) @ np.array([0.8, 0.3, 0]), seg=6)
    m.cyl("steel_dark", 0.62, 0.1, (0, 0.3, 0), seg=40, bevel=0.015)
    m.cyl("yellow", 0.56, 0.12, (0, 0.4, 0), seg=40, bevel=0.02)
    a, b, e = np.array([0, 0.98, -0.05]), np.array([0, 3.4, -0.7]), np.array([0, 4.6, 1.7])
    for s in (-1, 1):  # cheeks of the turret
        plate(m, "yellow", [(-0.42, 0.5), (0.42, 0.5), (0.42, 0.75), (0.2, 1.2), (-0.25, 1.2), (-0.42, 0.95)], 0.1, (s * 0.36 + 0.05, 0, 0), ry(-90))
        m.beam("yellow", a + [s * 0.24, 0, 0], b + [s * 0.24, 0, 0], 0.1, 0.32, bevel=0.02)
        m.beam("steel_dark", a + [s * 0.295, 0.35, -0.05], b + [s * 0.295, -0.35, 0.03], 0.012, 0.16, bevel=0)
    m.beam("yellow", b, e, 0.3, 0.34, bevel=0.03)
    m.beam("yellow", b + (e - b) * 0.12, b + (e - b) * 0.45, 0.34, 0.4, bevel=0.03)
    for p, k, w in ((a, 0.2, 0.5), (b, 0.24, 0.42), (e, 0.2, 0.3)):  # pins: a round boss each side with a bolted cap
        m.rod("steel_dark", p - [w, 0, 0], p + [w, 0, 0], k, seg=32, caps=True)
        for s in (-1, 1):
            m.cyl("steel_satin", k * 0.62, 0.02, p + [s * w, 0, 0], rz(-90 * s), seg=28, bevel=0.004)
            for i in range(6):
                q = rx(60 * i) @ np.array([0, k * 0.8, 0])
                m.cyl("steel_satin", 0.018, 0.014, p + [s * w, q[1], q[2]], rz(-90 * s), seg=6)
    for x, p, q in ((0.0, (0, 0.75, 0.38), b + [0, -0.45, 0.2]), (0.0, b + [0, 0.05, 0.42], e - (e - b) * 0.22 + [0, -0.12, 0.0])):  # rams
        p, q = np.asarray(p, float), np.asarray(q, float)
        mid = p + (q - p) * 0.55
        m.rod("steel_dark", p, mid, 0.075, seg=22, caps=True)
        m.rod("steel_clean", mid, q, 0.045, seg=20, caps=True)
        m.beam("yellow", p - [0, 0, 0.42], p, 0.1, 0.22, bevel=0.01)  # lugs that hold its ends
        m.beam("yellow", q, q + [0, 0.14, 0], 0.1, 0.16, bevel=0.01)
        for v in (p, q):
            m.rod("steel_dark", v - [0.12, 0, 0], v + [0.12, 0, 0], 0.05, seg=18, caps=True)
    w = e + [0, -0.9, 0.5]  # wrist, tool head, nozzle
    m.beam("steel_satin", e, w, 0.14, bevel=0.015)
    m.rod("steel_dark", w - [0.13, 0, 0], w + [0.13, 0, 0], 0.1, seg=26, caps=True)
    t = w + [0, -0.16, 0.04]
    bx(m, "yellow", (0.24, 0.26, 0.24), t, rx(-14), bevel=0.02)
    d = np.array([0, -math.cos(math.radians(14)), math.sin(math.radians(14))])
    m.rod("steel_satin", t + d * 0.12, t + d * 0.26, 0.05, seg=20, caps=True)
    m.cyl("gold_foil", 0.03, 0.12, t + d * 0.24, O.align_y(d), seg=18, r2=0.012)
    m.tube("rubber", smooth_path([(0.3, 0.55, -0.4), (0.42, 1.4, -0.75), (0.42, 3.0, -1.05), (0.3, 3.85, -0.85), (0.24, 4.35, 0.4), (0.24, 4.95, 1.6), (0.2, 4.2, 2.15), (0.06, 3.7, 2.2)], 8), 0.03, 10)
    m.tube("orange", smooth_path([(-0.3, 0.55, -0.4), (-0.42, 1.4, -0.72), (-0.42, 3.0, -1.0), (-0.3, 3.8, -0.8), (-0.24, 4.3, 0.4), (-0.24, 4.9, 1.6), (-0.2, 4.2, 2.12), (-0.06, 3.7, 2.2)], 8), 0.02, 9)
    # rack: a tray with upright pins, four plates leaning in it, each with a cut hole and lifting lugs
    bx(m, "belly", (1.8, 0.12, 1.2), (1.95, 0.06, -0.1), bevel=0.012)
    for i in range(5):
        for x in (1.2, 2.7):
            m.rod("yellow", (x, 0.1, -0.56 + 0.24 * i), (x, 1.05, -0.60 + 0.24 * i), 0.022, seg=12, caps=True)
    for i in range(4):
        h, k = (1.7, 1.55, 1.7, 1.3)[i], (1.4, 1.3, 1.2, 1.35)[i]
        o = [(-k / 2, 0), (k / 2, 0), (k / 2, h - 0.2), (k / 2 - 0.2, h), (-k / 2, h)]
        plate(m, ("grey", "mid", "grey", "sage")[i], o, 0.035, (1.95, 0.117, -0.46 + 0.24 * i), rx(-6), holes=[[(k / 2 - 0.45, h - 0.4), (k / 2 - 0.25, h - 0.4), (k / 2 - 0.25, h - 0.3), (k / 2 - 0.45, h - 0.3)]] if i % 2 else ())
    m.text("paint_white", "HULL PLATE", 0.062, (1.95, 0.03, 0.5005), depth=0.002)
    m.collide((1.9, 0.5, 1.9), (0, 0.25, 0)).collide((1.2, 1.2, 1.2), (0, 0.6, 0)).collide((0.8, 3.4, 1.2), (0, 2.6, -0.2)).collide((1.8, 1.9, 1.2), (1.95, 0.95, -0.1))


@piece(far=120)
def ob_p_barrier(m):
    """Waist-high guard post shield, 2 m wide, with a firing notch, folding legs and carrying handles."""
    o = [(-1, 0.03), (1, 0.03), (1, 0.95), (0.8, 1.15), (0.35, 1.15), (0.25, 0.95), (-0.25, 0.95), (-0.35, 1.15), (-0.8, 1.15), (-1, 0.95)]
    r = rx(-8)
    f = lambda x, y, z: r @ np.array([x, y, z])
    plate(m, "mid", o, 0.05, f(0, 0, -0.05), r)
    face = [(-0.93, 0.1), (0.93, 0.1), (0.93, 0.92), (0.77, 1.08), (0.4, 1.08), (0.3, 0.88), (-0.3, 0.88), (-0.4, 1.08), (-0.77, 1.08), (-0.93, 0.92)]
    plate(m, "grey", face, 0.022, f(0, 0, 0.0), r)
    n = 8
    for i in range(n):
        bx(m, "yellow" if i % 2 else "black", (1.84 / n, 0.12, 0.008), f(-0.92 + (i + 0.5) * 1.84 / n, 0.3, 0.0245), r, bevel=0)
    for x, y in ((-0.86, 0.17), (0.86, 0.17), (-0.86, 0.86), (0.86, 0.86), (-0.45, 1.02), (0.45, 1.02), (0, 0.17)):
        m.cyl("steel_satin", 0.018, 0.012, f(x, y, 0.022), r @ rx(90), seg=6)
    sl(m, "rubber", -1.0, 1.0, 0, 0.035, -0.075, 0.015, bevel=0.006)
    for s in (-1, 1):
        bx(m, "steel_dark", (0.14, 0.1, 0.03), f(s * 0.7, 0.8, -0.062), r, bevel=0.004)
        m.rod("steel_satin", f(s * 0.7 - 0.09, 0.8, -0.085), f(s * 0.7 + 0.09, 0.8, -0.085), 0.018, seg=14, caps=True)
        m.beam("steel_dark", f(s * 0.7, 0.8, -0.09), (s * 0.7, 0.03, -0.66), 0.05, 0.04, bevel=0.005)
        bx(m, "steel_dark", (0.12, 0.02, 0.66), (s * 0.7, 0.012, -0.4), bevel=0.004)
        m.rod("steel_satin", (s * 0.7 - 0.05, 0.04, -0.66), (s * 0.7 + 0.05, 0.04, -0.66), 0.016, seg=12, caps=True)
        O.pull(m, f(s * 0.38, 0.6, -0.05), 0.2, r @ ry(180))
    m.collide((2, 1.15, 0.3), (0, 0.57, -0.05)).collide((1.55, 0.5, 0.5), (0, 0.25, -0.4))


@piece(far=60)
def ob_p_memorial(m):
    """The Patience: a dark plate engraved with the thirty-five names, in a steel frame on a board of its own. Stand it at TALL.
    The names are the sheet `patience_names` in art/print."""
    bx(m, "belly", (2.34, 1.5, 0.06), (0, 1.29, 0.01), bevel=0.012)
    for s in (-1, 1):
        bx(m, "mid", (0.05, 1.55, 0.09), (s * 1.195, 1.29, 0.01), bevel=0.008)
        bx(m, "mid", (0.07, 1.9, 0.05), (s * 0.95, 0.95, -0.045), bevel=0.006)  # posts to the floor
        bx(m, "mid", (0.12, 0.02, 0.34), (s * 0.95, 0.01, 0.02), bevel=0.004)
        for z in (-0.12, 0.16):
            m.cyl("steel_satin", 0.013, 0.009, (s * 0.95, 0.02, z), seg=6)
    m.text("steel_clean", "PATIENCE", 0.135, (0, 1.8, 0.04), depth=0.008, track=0.25)
    y, w, h = 1.235, 2.06, 0.94
    bx(m, "belly", (w + 0.05, h + 0.05, 0.012), (0, y, 0.046), bevel=0)
    m.printed("ostrell", "patience_names", at=(0, y, 0.052), hold="flat", shadow=False)
    for s in (-1, 1):  # frame round the plate, screwed at the corners and middles
        bx(m, "steel_clean", (0.022, h + 0.044, 0.02), (s * (w / 2 + 0.011), y, 0.05), bevel=0.004)
        bx(m, "steel_clean", (w, 0.022, 0.02), (0, y + s * (h / 2 + 0.011), 0.05), bevel=0.004)
        for x in (-1, 0, 1):
            m.cyl("steel_satin", 0.007, 0.002, (x * (w / 2 + 0.011), y + s * (h / 2 + 0.011), 0.06), rx(90), seg=12)
    bx(m, "mid", (2.34, 0.03, 0.2), (0, 0.615, 0.1), bevel=0.008)  # ledge with two small lamps and a folded flag
    for x in (-0.9, 0, 0.9):
        m.beam("steel_dark", (x, 0.555, 0.035), (x, 0.6, 0.17), 0.03, 0.012, bevel=0)
    for x in (-0.95, 0.75):
        m.lathe("steel_clean", [(0, 0.63), (0.032, 0.63), (0.04, 0.64), (0.042, 0.685), (0.044, 0.688), (0.041, 0.69), (0.038, 0.685), (0.036, 0.643), (0, 0.643)], (x, 0, 0.13), seg=24, crease=50)
        m.lathe("paper", [(0.036, 0.669), (0.03, 0.671), (0, 0.667)], (x, 0, 0.13), seg=16, color="#E4DDC8")
        m.rod("black", (x, 0.667, 0.13), (x, 0.679, 0.13), 0.0015, seg=6)
        m.lathe("lamp_warm", [(0, 0.675), (0.005, 0.681), (0.0065, 0.689), (0.004, 0.703), (0, 0.715)], (x, 0, 0.13), seg=10, color=0.7, crease=80)
    O.folded(m, (0.0, 0.63, 0.115), 0, 0.26, 0.16, (O.DRAB,), 0.026)
    m.collide((2.44, 2.05, 0.24), (0, 1.02, 0.05))


@piece(far=50)
def ob_p_bottle(m):
    """Red fire bottle clipped to a bracket. Hang it at the wall line, y = 0.3."""
    O.extinguisher(m)


# ---------------------------------------------------------------- outpost furniture
@piece(far=160)
def ob_p_carrier(m):
    """Six-wheeled armoured carrier, 7.4 m long, nose to +Z: wheel arches, crew door and ladder, headlamps under guards, a ramp at the back."""
    prof = [(-3.6, 0.75), (2.9, 0.75), (3.7, 1.3), (3.0, 2.0), (1.5, 2.6), (-3.3, 2.6), (-3.7, 2.0)]
    plate(m, "sage", prof, 1.9, (0.95, 0, 0), ry(-90))
    upper = [(-3.6, 1.42), (3.55, 1.42), (3.0, 2.0), (1.5, 2.6), (-3.3, 2.6), (-3.7, 2.0)]
    for s in (-1, 1):
        plate(m, "sage", upper, 0.3, (s * 1.1 + 0.15, 0, 0), ry(-90))
        bx(m, "sage_dark", (0.4, 0.05, 7.0), (s * 1.38, 1.43, -0.05), bevel=0.015)  # mudguard
        for z in (-3.45, 3.3):
            bx(m, "rubber", (0.4, 0.36, 0.02), (s * 1.38, 1.24, z), rx(-6 * np.sign(z)), bevel=0.003)
        for z in (-2.5, -0.2, 2.1):
            q = Mesh()
            O.tyre(q, r=0.62, w=0.42, lugs=16)
            m.merge(q, (s * 1.12, 0.62, z), rz(-90 * s))
            m.rod("steel_dark", (s * 0.6, 0.66, z), (s * 1.2, 0.62, z), 0.07, seg=14)  # half shaft, spring leg, wishbone
            m.rod("steel_satin", (s * 0.86, 1.3, z + 0.18), (s * 1.1, 0.7, z + 0.1), 0.05, seg=16)
            m.beam("steel_dark", (s * 0.7, 0.8, z - 0.3), (s * 1.12, 0.55, z), 0.07, 0.04, bevel=0.004)
        for k, z in enumerate((-2.75, -1.75)):  # stowage boxes
            bx(m, "mid", (0.16, 0.5, 0.92), (s * 1.32, 2.02, z), bevel=0.012)
            for dz in (-0.3, 0.3):
                O.latch(m, (s * 1.4, 2.14, z + dz), ry(90 * s))
        # crew door: frame, leaf, hinges, handle, window; steps under it
        zc = -0.45
        bx(m, "belly", (0.02, 1.02, 0.86), (s * 1.255, 2.02, zc), bevel=0.004)
        bx(m, "sage", (0.05, 0.94, 0.78), (s * 1.27, 2.02, zc), bevel=0.012)
        bx(m, "glass_dark", (0.012, 0.16, 0.34), (s * 1.297, 2.28, zc), bevel=0.003)
        for y in (1.72, 2.32):
            m.rod("steel_satin", (s * 1.295, y - 0.06, zc - 0.41), (s * 1.295, y + 0.06, zc - 0.41), 0.02, seg=14, caps=True)
        O.pull(m, (s * 1.295, 1.95, zc + 0.27), 0.16, ry(90 * s) @ rz(90))
        m.tube("yellow", [(s * 1.2, 1.7, zc + 0.52), (s * 1.34, 1.7, zc + 0.52), (s * 1.34, 2.4, zc + 0.52), (s * 1.2, 2.4, zc + 0.52)], 0.015, 10)
        # nose: lamp pods with guards, tow eyes, mirrors
        z = 3.44
        m.lathe("steel_dark", [(0, -0.08), (0.07, -0.08), (0.12, -0.03), (0.125, 0.08), (0.115, 0.085), (0.11, 0.06), (0, 0.06)], (s * 0.88, 1.62, z), rx(90), seg=28, crease=50)
        m.lathe("lamp_warm", [(0.11, 0.055), (0.07, 0.068), (0, 0.073)], (s * 0.88, 1.62, z), rx(90), seg=24, color=0.5)
        for dx in (-0.06, 0, 0.06):
            m.rod("steel_satin", (s * 0.88 + dx, 1.5, z + 0.1), (s * 0.88 + dx, 1.74, z + 0.1), 0.006, seg=6)
        for y in (1.5, 1.74):
            m.rod("steel_satin", (s * 0.88 - 0.1, y, z + 0.1), (s * 0.88 + 0.1, y, z + 0.1), 0.007, seg=8, caps=True)
            m.rod("steel_satin", (s * 0.88, y, z + 0.1), (s * 0.88, y, z - 0.1), 0.007, seg=8)
        O.torus(m, "steel_satin", 0.075, 0.022, (s * 0.55, 0.98, 3.32), rz(90), 24, 8)
        m.tube("steel_dark", [(s * 1.2, 2.3, 2.15), (s * 1.5, 2.34, 2.3), (s * 1.5, 2.2, 2.3)], 0.012, 8)
        bx(m, "belly", (0.16, 0.26, 0.05), (s * 1.5, 2.12, 2.3), bevel=0.012)
        m.box("steel_clean", (0.13, 0.22, 0.002), (s * 1.5, 2.12, 2.274), bevel=0)
        # tail lamps and ramp hinges
        m.cyl("steel_dark", 0.06, 0.04, (s * 1.08, 1.7, -3.61), rx(-90), seg=20)
        m.cyl("lamp_red", 0.048, 0.01, (s * 1.08, 1.7, -3.65), rx(-90), seg=20, color=0.35)
        m.rod("steel_satin", (s * 0.5, 0.86, -3.66), (s * 0.75, 0.86, -3.66), 0.045, seg=18, caps=True)
    # windscreen in the sloped front, with a frame, a post and wipers
    k = math.degrees(math.atan2(0.6, 1.5))  # slope of the plate from (1.5, 2.6) to (3.0, 2.0)
    t = rx(k)
    g = lambda x, u, h: np.array([x, 2.6 - u * math.sin(math.radians(k)), 1.5 + u * math.cos(math.radians(k))]) + t @ np.array([0, h, 0])
    bx(m, "belly", (2.1, 0.05, 0.66), g(0, 0.62, 0.012), t, bevel=0.012)
    for s in (-1, 1):
        bx(m, "glass_dark", (0.94, 0.012, 0.5), g(s * 0.5, 0.62, 0.04), t, bevel=0.003)
        m.rod("black", g(s * 0.2, 0.92, 0.055), g(s * 0.62, 0.5, 0.055), 0.007, seg=6)
    for i in range(6):  # radiator slats in the lower nose
        y = 1.0 + 0.045 * i
        bx(m, "black", (0.8, 0.014, 0.03), (0, y, 2.9 + (y - 0.75) / 0.55 * 0.8 + 0.005), bevel=0)
    bx(m, "belly", (2.3, 0.16, 0.12), (0, 0.86, 3.12), bevel=0.02)
    m.rod("steel_dark", (-0.35, 0.86, 3.24), (0.35, 0.86, 3.24), 0.07, seg=20, caps=True)  # winch
    m.tube("steel_satin", [(0.05, 0.93, 3.24), (0.05, 0.94, 3.3), (0.05, 0.86, 3.33)], 0.01, 8)
    # back ramp
    q = rx(-math.degrees(math.atan2(0.1, 1.25)))
    bx(m, "sage_dark", (1.7, 1.15, 0.05), (0, 1.45, -3.655), q, bevel=0.01)
    bx(m, "steel_dark", (1.3, 0.05, 0.04), (0, 1.35, -3.69), q, bevel=0.008)
    bx(m, "steel_dark", (1.3, 0.05, 0.04), (0, 1.65, -3.71), q, bevel=0.008)
    O.pull(m, (0, 1.5, -3.69), 0.24, ry(180))
    # roof: hatch ring and lid, vents, an aerial, a tied tarpaulin roll; exhaust
    m.cyl("steel_dark", 0.44, 0.06, (0, 2.6, -0.6), seg=36, bevel=0.012)
    m.cyl(mc("sage")[0], 0.4, 0.06, (0, 2.65, -0.6), seg=36, bevel=0.015, color=mc("sage")[1])
    O.pull(m, (0, 2.71, -0.4), 0.2, rx(-90))
    bx(m, "belly", (0.3, 0.05, 0.14), (0, 2.66, -1.04), bevel=0.01)
    for i in range(7):
        bx(m, "steel_dark", (0.9, 0.05, 0.03), (0, 2.625, -1.7 - 0.09 * i), rx(25), bevel=0)
    m.rod("cloth", (-0.9, 2.74, -2.85), (0.9, 2.74, -2.85), 0.14, seg=22, caps=True, color="#7D7053")
    for x in (-0.6, 0.6):
        m.rod("cloth", (x - 0.025, 2.74, -2.85), (x + 0.025, 2.74, -2.85), 0.146, seg=22, color=O.DARK)
    m.rod("black", (0.95, 2.6, -3.0), (0.95, 4.0, -3.1), 0.008, seg=6)
    m.cyl("rubber", 0.03, 0.08, (0.95, 2.6, -3.0), seg=14)
    m.tube("rust", smooth_path([(1.18, 1.85, 0.75), (1.36, 1.85, 0.75), (1.38, 1.95, 0.75), (1.38, 2.7, 0.75), (1.4, 2.82, 0.68)], 5), 0.055, 16)
    for s in (-1, 1):
        m.text("paint_white", "11", 0.36, (s * 1.2515, 1.62, 1.75), ry(90 * s), depth=0.002)
    m.rod("steel_dark", (0, 0.62, -3.0), (0, 0.62, 2.6), 0.06, seg=14)  # propeller shaft and drive cases
    for z in (-2.5, -0.2, 2.1):
        m.sphere("steel_dark", 0.2, (0, 0.66, z), seg=20, rings=10)
    m.collide((3.2, 2.6, 7.3), (0, 1.3, 0))


@piece(far=80)
def ob_p_wheels(m):
    """Rack of six spare wheels, 3.4 m wide: each stands between two rails with a chain across."""
    for x in (-1.66, 1.66):
        for z in (-0.42, 0.42):
            bx(m, "yellow", (0.08, 2.7, 0.08), (x, 1.35, z), bevel=0.008)
            bx(m, "steel_dark", (0.16, 0.014, 0.16), (x, 0.007, z), bevel=0.003)
        for y in (0.2, 1.42, 2.62):
            bx(m, "yellow", (0.06, 0.06, 0.8), (x, y, 0), bevel=0.006)
        m.beam("yellow", (x, 0.25, -0.4), (x, 1.38, 0.4), 0.03, 0.04, bevel=0.003)
    for j, y in enumerate((0.2, 1.42)):
        for z in (-0.19, 0.19):
            m.rod("steel_dark", (-1.66, y, z), (1.66, y, z), 0.032, seg=16)
        for i, x in enumerate((-1.08, 0, 1.08)):
            if (i, j) == (2, 1):
                continue
            q = Mesh()
            O.tyre(q, r=0.5, w=0.42, lugs=18)
            m.merge(q, (x, y + 0.462 + 0.032, -0.21), rx(90) @ ry(37 * i + 11 * j))
        m.rod("steel_satin", (-1.62, y + 0.55, 0.44), (1.62, y + 0.55, 0.44), 0.012, seg=10)
    bx(m, "steel_dark", (0.9, 0.012, 0.6), (1.1, 1.458, 0), bevel=0)
    for k in range(3):
        m.lathe("steel_satin", [(0.12, 0), (0.29, 0), (0.29, 0.015), (0.25, 0.03), (0.25, 0.13), (0.29, 0.145), (0.29, 0.16), (0.12, 0.16), (0.12, 0)], (1.1, 1.464 + 0.162 * k, 0), seg=34, crease=40, color=0.75)
    m.collide((3.5, 2.7, 1.0), (0, 1.35, 0))


@piece(far=80)
def ob_p_generator(m):
    """Power unit, 2.4 m wide: louvred cover, gauges and breakers to +Z, a service door, cooling fins, a silencer and a cable into the floor."""
    bx(m, "belly", (2.6, 0.12, 1.4), (0, 0.06, 0), bevel=0.015)
    for x in (-1.05, 1.05):
        for z in (-0.5, 0.5):
            m.cyl("rubber", 0.07, 0.06, (x, 0.12, z), seg=20)
    plate(m, "sage", [(-0.62, 0.18), (0.66, 0.18), (0.66, 1.2), (0.38, 1.55), (-0.62, 1.55)], 2.3, (1.15, 0, 0), ry(-90))
    for s in (-1, 1):
        plate(m, "sage_dark", [(-0.65, 0.17), (0.69, 0.17), (0.69, 1.21), (0.4, 1.58), (-0.65, 1.58)], 0.04, (s * 1.16 + 0.02, 0, 0), ry(-90))
        O.louvres(m, (s * 1.18, 0.7, 0), ry(90 * s), 0.8, 8, 0.06, "wall_panel_dark", mc("sage_dark")[1])
        O.torus(m, "steel_satin", 0.05, 0.013, (s * 0.95, 1.6, -0.12), rx(90), 22, 7)
    for i in range(15):  # fins on the cooler
        bx(m, "steel_dark", (0.012, 0.2, 0.7), (-0.75 + 0.1 * i * 0.9, 1.65, -0.2), bevel=0)
    for z in (-0.53, 0.13):
        bx(m, "steel_dark", (1.32, 0.22, 0.02), (-0.12, 1.66, z), bevel=0.003)
    m.cyl("steel_dark", 0.12, 0.42, (0.86, 1.55, -0.38), seg=28, bevel=0.02)  # silencer
    m.tube("rust", smooth_path([(0.86, 1.95, -0.38), (0.86, 2.06, -0.38), (0.86, 2.13, -0.44), (0.86, 2.15, -0.56)], 5), 0.045, 16)
    m.cyl("black", 0.037, 0.002, (0.86, 2.15, -0.56), rx(-85), seg=16)
    bx(m, "belly", (1.0, 0.72, 0.03), (-0.52, 0.78, 0.67), bevel=0.006)
    for i, (v, s) in enumerate(((0.62, "KW"), (0.45, "TEMP"), (0.7, "OIL"))):
        O.gauge(m, (-0.84 + 0.3 * i, 0.96, 0.685), 0, 0.095, v, s)
    for i in range(5):  # breakers with a bar over them
        x = -0.92 + 0.13 * i
        bx(m, "steel_satin", (0.09, 0.12, 0.012), (x, 0.66, 0.69), bevel=0.002)
        bx(m, "black", (0.024, 0.06, 0.007), (x, 0.66, 0.698), bevel=0)
        bx(m, "red" if i == 3 else "black", (0.022, 0.03, 0.03), (x, 0.672 if i != 3 else 0.648, 0.71), bevel=0.003)
        m.box("lamp_amber" if i == 3 else "lamp_green", (0.016, 0.01, 0.004), (x, 0.745, 0.688), bevel=0, color=0.35)
    m.lathe("red", [(0.045, 0), (0.045, 0.02), (0.055, 0.026), (0.055, 0.045), (0.045, 0.052), (0, 0.053)], (-0.17, 0.64, 0.685), rx(90), seg=26)
    m.lathe("yellow", [(0.08, 0), (0.08, 0.006), (0.045, 0.006)], (-0.17, 0.64, 0.685), rx(90), seg=28)
    bx(m, "orange", (0.78, 0.84, 0.03), (0.6, 0.7, 0.672), bevel=0.01)  # service door
    for y in (0.45, 0.95):
        m.rod("steel_satin", (0.985, y - 0.05, 0.69), (0.985, y + 0.05, 0.69), 0.015, seg=12, caps=True)
        O.latch(m, (0.27, y, 0.687), rz(90))
    O.pull(m, (0.33, 0.7, 0.687), 0.18, rz(90))
    m.text("paint_white", "HIGH VOLTAGE", 0.055, (0.62, 0.98, 0.6875), depth=0.001)
    m.tube("rubber", smooth_path([(-1.05, 0.34, 0.66), (-1.05, 0.33, 0.78), (-1.06, 0.2, 0.84), (-1.08, 0.06, 0.86), (-1.08, -0.02, 0.86)], 5), 0.03, 12)
    m.cyl("steel_satin", 0.045, 0.05, (-1.05, 0.34, 0.65), rx(90), seg=20, bevel=0.005)
    m.cyl("steel_satin", 0.05, 0.02, (-1.08, 0, 0.86), seg=20, bevel=0.004)
    m.collide((2.6, 1.8, 1.4), (0, 0.9, 0))


def _bars(m, x0, x1, lean0=False, lean1=False, z=0.0):
    """Barred screen from x0 to x1, floor to ceiling. An end marked as leaning follows a sloped wall."""
    top = lambda x: min(H - 0.03, *( [KNEE + (x - x0) * (H - KNEE) / LEAN] if lean0 else [9]), *( [KNEE + (x1 - x) * (H - KNEE) / LEAN] if lean1 else [9]))
    n = round((x1 - x0) / 0.12)
    for i in range(n + 1):
        x = x0 + 0.03 + (x1 - x0 - 0.06) * i / n
        m.rod("steel_dark", (x, 0.02, z), (x, max(top(x), KNEE), z), 0.0125, seg=10)
    for y in (0.035, 1.1, 2.1, H - 0.06):
        a = x0 + (max(0, (y - KNEE) * LEAN / (H - KNEE)) if lean0 else 0)
        b = x1 - (max(0, (y - KNEE) * LEAN / (H - KNEE)) if lean1 else 0)
        bx(m, "mid", (b - a, 0.07, 0.03), ((a + b) / 2, y, z), bevel=0.004)
    for lean, x, s in ((lean0, x0, 1), (lean1, x1, -1)):  # flat bar up the slope of the wall
        if lean:
            m.beam(mc("mid")[0], (x + s * 0.02, KNEE - 0.02, z), (x + s * (LEAN - 0.02), H - 0.04, z), 0.03, 0.05, bevel=0.003, color=mc("mid")[1])
            sl(m, "mid", *sorted((x, x + s * 0.03)), 0, KNEE, z - 0.02, z + 0.02, bevel=0.003)
    m.collide((x1 - x0, H - 0.1, 0.08), ((x0 + x1) / 2, H / 2, z))


@piece(far=80)
def ob_p_cell(m):
    """Barred front for a holding cell, 4 m wide, its -X end against a leaning wall. The gate in the middle hangs from a track and stands open."""
    _bars(m, -2, -0.6, lean0=True)
    _bars(m, 0.6, 2)
    for s in (-1, 1):
        bx(m, "yellow", (0.08, H, 0.09), (s * 0.6, H / 2, 0), bevel=0.006)
        bx(m, "steel_dark", (0.16, 0.012, 0.18), (s * 0.6, 0.006, 0), bevel=0.003)
        m.collide((0.1, H, 0.12), (s * 0.6, H / 2, 0))
    for i in range(9):  # fixed bars over the gateway
        m.rod("steel_dark", (-0.48 + 0.12 * i, 2.2, 0), (-0.48 + 0.12 * i, H - 0.03, 0), 0.0125, seg=10)
    bx(m, "mid", (1.12, 0.07, 0.03), (0, H - 0.06, 0), bevel=0.004)
    bx(m, "mid", (2.7, 0.09, 0.05), (0.72, 2.2, 0.07), bevel=0.006)  # track
    # the gate, slid open to +X
    q = Mesh()
    for x in (-0.6, 0.6):
        bx(q, "yellow", (0.05, 2.06, 0.03), (x, 1.07, 0), bevel=0.005)
    for y in (0.065, 1.07, 2.08):
        bx(q, "yellow", (1.2, 0.05, 0.03), (0, y, 0), bevel=0.005)
    for i in range(9):
        q.rod("steel_dark", (-0.48 + 0.12 * i, 0.08, 0), (-0.48 + 0.12 * i, 2.08, 0), 0.011, seg=10)
    bx(q, "steel_dark", (0.16, 0.24, 0.07), (-0.5, 1.07, 0), bevel=0.008)
    q.lathe("black", [(0.012, 0), (0, 0)], (-0.5, 1.04, 0.0355), rx(90), seg=14)
    O.pull(q, (-0.36, 1.07, 0.013), 0.2, rz(90))
    for x in (-0.4, 0.4):
        bx(q, "steel_dark", (0.05, 0.2, 0.012), (x, 2.17, 0.02), bevel=0.002)
        q.cyl("steel_satin", 0.045, 0.02, (x, 2.265, -0.012), rx(90), seg=22)
    m.merge(q, (1.28, 0, 0.07))
    m.collide((1.25, 2.1, 0.06), (1.28, 1.07, 0.08))


@piece(far=80)
def ob_p_cell_side(m):
    """Barred side of a holding cell, 3.8 m: its -X end meets the cell front, its +X end a leaning wall."""
    _bars(m, -1.86, 1.9, lean1=True)
    m.box("yellow", (0.06, H, 0.06), (-1.86, H / 2, 0), bevel=0.005)


@piece(far=60)
def ob_p_heater(m):
    """Floor heater, 0.9 m wide: four glowing rods in front of a bright reflector, a guard, a carrying handle and a dial."""
    plate(m, "belly", [(-0.2, 0.06), (0.17, 0.06), (0.19, 0.1), (0.19, 0.66), (0.12, 0.74), (-0.2, 0.74)], 0.05, (-0.4, 0, 0), ry(-90))
    plate(m, "belly", [(-0.2, 0.06), (0.17, 0.06), (0.19, 0.1), (0.19, 0.66), (0.12, 0.74), (-0.2, 0.74)], 0.05, (0.45, 0, 0), ry(-90))
    sl(m, "belly", -0.42, 0.42, 0.06, 0.74, -0.2, -0.17, bevel=0)
    sl(m, "belly", -0.42, 0.42, 0.70, 0.74, -0.2, 0.12, bevel=0)
    sl(m, "belly", -0.42, 0.42, 0.06, 0.1, -0.2, 0.17, bevel=0)
    m.sheet("steel_clean", lambda u, v: (-0.4 + 0.8 * u, 0.1 + 0.6 * v, -0.14 + 0.2 * (2 * v - 1) ** 2), 1, 12, both=False)
    for i in range(4):
        y = 0.19 + 0.14 * i
        m.rod("glow_hot", (-0.36, y, 0.02), (0.36, y, 0.02), 0.013, seg=14)
        for s in (-1, 1):
            m.rod("ceramic_bone", (s * 0.4, y, 0.02), (s * 0.35, y, 0.02), 0.021, seg=14, caps=True)
    for i in range(13):
        m.rod("steel_satin", (-0.38 + 0.0633 * i, 0.085, 0.18), (-0.38 + 0.0633 * i, 0.68, 0.18), 0.004, seg=6)
    for y in (0.12, 0.4, 0.67):
        m.rod("steel_satin", (-0.41, y, 0.185), (0.41, y, 0.185), 0.006, seg=8)
    for s in (-1, 1):
        bx(m, "rubber", (0.05, 0.065, 0.34), (s * 0.36, 0.033, 0), bevel=0.012)
    O.pull(m, (0, 0.74, -0.04), 0.26, rx(-90))
    m.lathe("plastic", [(0.026, 0), (0.024, 0.02), (0, 0.021)], (0.3, 0.74, -0.03), seg=20, color=INK)
    O.louvres(m, (0, 0.55, -0.2), ry(180), 0.6, 5, 0.035)
    m.tube("rubber", smooth_path([(-0.3, 0.12, -0.2), (-0.34, 0.03, -0.27), (-0.2, 0.012, -0.32), (0.05, 0.012, -0.3), (0.12, 0.012, -0.36), (0.12, -0.02, -0.38)], 5), 0.008, 8)
    m.cyl("steel_satin", 0.03, 0.008, (0.12, 0, -0.38), seg=18, bevel=0.002)
    m.collide((0.9, 0.75, 0.44), (0, 0.37, 0))


@piece(far=300)
def ob_ex_flood(m):
    """Lamp post, 7 m: a bolted foot, a door for the cable, a cross arm and two lamps to +Z."""
    bx(m, "mid", (0.7, 0.24, 0.7), (0, 0.12, 0), bevel=0.02)
    bx(m, "steel_dark", (0.42, 0.024, 0.42), (0, 0.252, 0), bevel=0.004)
    for sx in (-1, 1):
        for sz in (-1, 1):
            m.cyl("steel_satin", 0.022, 0.03, (sx * 0.16, 0.262, sz * 0.16), seg=6)
            m.beam("steel_dark", (sx * 0.16, 0.26, 0), (sx * 0.07, 0.6, 0), 0.02, 0.05, bevel=0) if sz > 0 else None
    m.box("steel_dark", (0.16, 6.76, 0.16), (0, 3.64, 0), bevel=0.02)
    bx(m, "mid", (0.11, 0.3, 0.012), (0, 1.0, 0.084), bevel=0.003)
    m.cyl("steel_satin", 0.012, 0.008, (0.03, 1.0, 0.09), rx(90), seg=6)
    bx(m, "steel_dark", (1.3, 0.1, 0.1), (0, 6.95, 0), bevel=0.01)
    t = rx(25)
    for s in (-1, 1):
        c = np.array([s * 0.5, 6.95, 0.2])
        bx(m, "belly", (0.74, 0.4, 0.2), c, t, bevel=0.015)
        for k in range(6):
            bx(m, "belly", (0.012, 0.34, 0.06), c + t @ np.array([-0.3 + 0.12 * k, 0, -0.125]), t, bevel=0)
        m.box("lamp_cool", (0.64, 0.3, 0.01), c + t @ np.array([0, 0, 0.1]), t, bevel=0)
        for y in (-0.18, 0.18):
            bx(m, "belly", (0.74, 0.03, 0.06), c + t @ np.array([0, y, 0.125]), t, bevel=0)
        for x in (-0.36, 0.36):
            bx(m, "belly", (0.02, 0.4, 0.06), c + t @ np.array([x, 0, 0.125]), t, bevel=0)
            bx(m, "steel_dark", (0.016, 0.09, 0.26), (s * 0.5 + x * 1.06, 6.95, 0.1), bevel=0)
    m.collide((0.5, 7, 0.5), (0, 3.5, 0))


# ---------------------------------------------------------------- set where a point needs something to use
for _n, _s in (("ob_p_terminal_hold", "ostrell_hold"), ("ob_p_terminal_repair", "ostrell_repair")):
    terminal(KIT.add(_n, Mesh(), 120), _s)


@piece(far=60)
def ob_p_radio(m):
    """Emergency radio on a post, front to +Z: a page, a handset on a hook, a crank for when the power is gone."""
    bx(m, "steel_dark", (0.34, 0.016, 0.3), (0, 0.008, 0), bevel=0.004)
    for x in (-0.13, 0.13):
        for z in (-0.11, 0.11):
            m.cyl("steel_satin", 0.012, 0.01, (x, 0.016, z), seg=6)
    bx(m, "mid", (0.1, 1.1, 0.08), (0, 0.56, -0.04), bevel=0.008)
    bx(m, "orange", (0.46, 0.4, 0.2), (0, 1.24, 0), bevel=0.02)
    for s in (-1, 1):
        bx(m, "belly", (0.03, 0.42, 0.22), (s * 0.225, 1.24, 0), bevel=0.008)
    readout(m, "ostrell_rescue", (0.26, 0.17), np.array([-0.06, 1.3, 0.125]), I3)
    m.text("paint_white", "CALL FOR HELP", 0.028, (0, 1.085, 0.1005), depth=0.001)
    m.lathe("red", [(0.032, 0), (0.032, 0.012), (0.038, 0.018), (0.038, 0.032), (0.03, 0.038), (0, 0.039)], (0.15, 1.33, 0.1), rx(90), seg=24)
    m.lathe("plastic", [(0.02, 0), (0.019, 0.016), (0, 0.017)], (0.15, 1.23, 0.1), rx(90), seg=18, color=INK)
    m.rod("steel_satin", (0.24, 1.2, 0), (0.285, 1.2, 0), 0.014, seg=14, caps=True)  # crank
    m.beam("steel_satin", (0.28, 1.2, 0), (0.28, 1.09, 0.05), 0.014, 0.02, bevel=0.002)
    m.rod("plastic", (0.28, 1.09, 0.05), (0.35, 1.09, 0.05), 0.014, seg=14, caps=True, color=INK)
    x = -0.275  # handset on its hook, curly cord
    for y in (1.15, 1.35):
        m.cyl("plastic", 0.032, 0.04, (x, y, 0.02), rx(90), seg=20, bevel=0.006, color=INK)
    m.beam("plastic", (x, 1.14, 0.015), (x, 1.36, 0.015), 0.034, 0.022, bevel=0.006, color=INK)
    m.tube("steel_satin", [(-0.24, 1.39, 0.01), (x, 1.395, 0.01), (x - 0.02, 1.395, 0.03), (x - 0.02, 1.41, 0.05)], 0.006, 8)
    t = np.linspace(0, 1, 90)
    m.tube("rubber", np.column_stack([x + 0.06 * np.sin(t * 3.14) * 0.4 + 0.012 * np.cos(t * 100), 1.13 - 0.34 * np.sin(t * 3.14) + 0.02 * t, 0.02 + 0.012 * np.sin(t * 100)]), 0.0035, 5)
    m.rod("black", (0.18, 1.44, -0.05), (0.18, 1.95, -0.05), 0.005, seg=8)
    m.collide((0.5, 1.45, 0.24), (0, 0.72, 0))


@piece(far=60)
def ob_p_blower(m):
    """Air column for a dust lock, 1.75 m, back against a wall at z=0: four round jets behind bars, a filter door, a hose into the wall."""
    bx(m, "steel_dark", (0.56, 0.03, 0.24), (0, 0.015, 0.12), bevel=0.004)
    bx(m, "teal", (0.5, 1.7, 0.18), (0, 0.88, 0.1), bevel=0.02)
    for y in (0.62, 0.94, 1.26, 1.58):
        m.lathe("steel_satin", [(0.11, 0), (0.118, 0.006), (0.114, 0.016), (0.1, 0.018), (0.07, -0.02)], (0, y, 0.19), rx(90), seg=28, crease=60)
        m.cyl("black", 0.098, 0.004, (0, y, 0.1895), rx(90), seg=24)
        for k in range(3):
            O.torus(m, "steel_satin", 0.03 + 0.028 * k, 0.003, (0, y, 0.204), rx(90), 24, 5)
        for a in (0, 90):
            m.rod("steel_satin", np.array([0, y, 0.203]) + rz(a) @ np.array([-0.104, 0, 0]), np.array([0, y, 0.203]) + rz(a) @ np.array([0.104, 0, 0]), 0.004, seg=6)
    bx(m, "grey", (0.42, 0.34, 0.014), (0, 0.27, 0.194), bevel=0.005)
    O.louvres(m, (0, 0.23, 0.2), I3, 0.3, 6, 0.028)
    for s in (-1, 1):
        O.latch(m, (s * 0.15, 0.4, 0.2))
        m.box("lamp_green", (0.012, 1.2, 0.004), (s * 0.19, 1.1, 0.191), bevel=0, color=0.4)
    m.collide((0.5, 1.75, 0.22), (0, 0.87, 0.11))


@piece(far=60)
def ob_p_hand_pump(m):
    """Rotary pump that screws into the lid of a drum: put it at the lid. A crank, a riser and a hose with a nozzle hung on it."""
    m.cyl("steel_satin", 0.036, 0.05, (0, 0, 0), seg=20, bevel=0.004)
    m.cyl("steel_satin", 0.019, 0.3, (0, 0.04, 0), seg=16)
    m.cyl("red", 0.085, 0.09, (0, 0.38, -0.045), rx(90), seg=28, bevel=0.008)
    m.beam("steel_dark", (0, 0.38, 0.055), (0.13, 0.46, 0.055), 0.02, 0.012, bevel=0.002)
    m.rod("plastic", (0.13, 0.46, 0.055), (0.13, 0.46, 0.13), 0.014, seg=14, caps=True, color=INK)
    m.cyl("steel_satin", 0.02, 0.07, (-0.07, 0.38, 0), rz(90), seg=16)
    m.tube("rubber", smooth_path([(-0.13, 0.38, 0), (-0.2, 0.34, 0.02), (-0.24, 0.1, 0.05), (-0.36, -0.42, 0.08), (-0.46, -0.3, 0.1), (-0.36, 0.0, 0.1), (-0.3, 0.05, 0.05)], 7), 0.014, 10)
    m.rod("steel_satin", (-0.3, 0.05, 0.05), (-0.2, 0.02, 0.0), 0.012, seg=12, caps=True)


# ---------------------------------------------------------------- fewer surfaces
SAME = {"white_panel": ("wall_panel", "wall_panel_dark", "steel_dark", "black", "yellow", "orange", "red", "teal", "white"),
        "paper": ("rubber", "paint_white"), "plastic": ("enamel", "ceramic_bone"), "steel_satin": ("steel", "steel_clean")}


def gather(m):
    """Every material on a piece is a draw. Paints that differ only in colour go on one of them, and the colour on its corners."""
    for new, olds in SAME.items():
        to = _rgb(MATERIALS[new]["color"])
        for old in olds:
            k = _rgb(MATERIALS[old]["color"]) / to
            for p, n, uv, c, i in m.parts.pop(old, ()):
                m.parts.setdefault(new, []).append((p, n, uv, np.minimum(c * k, 1.0), i))


for _m in KIT.pieces.values():
    gather(_m)
