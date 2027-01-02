"""What every Ostrell place shares: rooms, doors, shells, lifts and stand-in ground."""
import math

import numpy as np

from ..kit.mesh import I3, Mesh, rx, ry
from ..kit.screens import page
from ..kits.ostrell import H, KIT as OSTRELL, armour, bx, mc, on_quad, portal, sl, DOOR, oct_door, plate

UP = np.array([0.0, 1.0, 0.0])
OUT = {"n": (np.array([0, 0, -1.0]), 180), "s": (np.array([0, 0, 1.0]), 0),
       "w": (np.array([-1.0, 0, 0]), -90), "e": (np.array([1.0, 0, 0]), 90)}


def ring(level):
    """Eight corners, going round so that each side reads left to right from outside."""
    y, x, z, c = level
    return [np.array(p, float) for p in ((x - c, y, -z), (c - x, y, -z), (-x, y, c - z), (-x, y, z - c),
                                         (c - x, y, z), (x - c, y, z), (x, y, z - c), (x, y, c - z))]


def side(lo, hi, i):
    a, b = ring(lo), ring(hi)
    j = (i + 1) % 8
    return a[i], a[j], b[j], b[i]


def cut(q, s0, s1, t0, t1):
    return [on_quad(q, s, t) for s, t in ((s0, t0), (s1, t0), (s1, t1), (s0, t1))]


def room(p, x0, x1, z0, z1, y=0.0, doors=(), special=None, run=False):
    """Leaning-wall room on the 4 m grid. `special` maps (side, module) to a piece, or to None for a gap."""
    special = dict(special or {})
    special.update({d: "ob_wall_door" for d in doors})
    nx, nz = round((x1 - x0) / 4), round((z1 - z0) / 4)
    for i in range(nx):
        for k in range(nz):
            at = (x0 + 2 + 4 * i, y, z0 + 2 + 4 * k)
            p.put("ob_floor" if run else "ob_floor_plain", at)
            p.put("ob_ceiling_run" if run else "ob_ceiling", at)
    for sd, n, yaw, f in (("n", nx, 0, lambda i: (x0 + 2 + 4 * i, y, z0)), ("s", nx, 180, lambda i: (x0 + 2 + 4 * i, y, z1)),
                          ("w", nz, 90, lambda i: (x0, y, z0 + 2 + 4 * i)), ("e", nz, -90, lambda i: (x1, y, z0 + 2 + 4 * i))):
        for i in range(n):
            pc = special.get((sd, i), "ob_wall")
            if pc:
                p.put(pc, f(i), yaw)
    p.collide((x1 - x0, 0.2, z1 - z0), ((x0 + x1) / 2, y + H + 0.1, (z0 + z1) / 2))
    p.probe(((x0 + x1) / 2, y + H / 2, (z0 + z1) / 2), (x1 - x0 + 0.6, H + 0.3, z1 - z0 + 0.6), "#B2B5B0", 0.85)


def door(p, name, at, yaw=0.0):
    r = ry(yaw)
    p.moving(name, "door", Mesh().merge(OSTRELL.pieces["ob_door_leaf"]), at, r @ np.array([1.5, 0, 0]), 0.7, yaw=yaw, radius=2.0)


def sign(m, s, at, yaw):
    r = ry(yaw)
    w = 0.115 * len(s) + 0.3
    bx(m, "belly", (w, 0.26, 0.05), at, r, bevel=0.008)
    for x in (-w / 2 + 0.12, w / 2 - 0.12):  # brackets back to the wall
        bx(m, "steel_dark", (0.05, 0.06, 0.24), np.asarray(at) + r @ np.array([x, -0.05, -0.13]), r, bevel=0)
        for y in (-0.09, 0.09):
            m.cyl("steel_satin", 0.009, 0.004, np.asarray(at) + r @ np.array([x - np.sign(x) * -0.07, y, 0.025]), r @ rx(90), seg=10)
    m.text("paint_white", s, 0.13, np.asarray(at) + r @ np.array([0, -0.065, 0.026]), r, depth=0.003, track=0.1)


def lift(p, z, CY, name, seconds, low, high):
    """Shaft and platform from y=0 to y=CY, open to -Z at both ends. Doors `low` and `high` stand 2.3 m before `z`."""
    m = Mesh()
    r, top = 1.8, CY + H + 0.6
    # shaft walls, open to the passage below and to command above
    sl(m, "mid", -r - 0.3, -r, -0.6, top, z - r - 0.2, z + r + 0.3, bevel=0, solid=True)
    sl(m, "mid", r, r + 0.3, -0.6, top, z - r - 0.2, z + r + 0.3, bevel=0, solid=True)
    sl(m, "mid", -r, r, -0.6, top, z + r, z + r + 0.3, bevel=0, solid=True)
    sl(m, "mid", -r, r, H, CY - 0.3, z - r - 0.3, z - r, bevel=0, solid=True)
    sl(m, "deck", -r, r, -0.6, -0.23, z - r, z + r, bevel=0, solid=True)  # close under the platform, so that whoever is in the pit can step out
    sl(m, "belly", -r - 0.3, r + 0.3, top, top + 0.3, z - r - 0.35, z + r + 0.3, bevel=0, solid=True)
    for k in range(int((CY + 0.1) // 4)):
        y = 2.9 + 4 * k
        for s in (-1, 1):
            sl(m, "belly", *sorted((s * r, s * (r - 0.06))), y, y + 0.3, z - r, z + r, bevel=0)
            m.box("steel_dark", (0.03, 0.22, 1.32), (s * (r - 0.015), y + 1.4, z), bevel=0)
            m.box("lamp_cool", (0.012, 0.12, 1.2), (s * (r - 0.036), y + 1.4, z), bevel=0, color=0.6)
    for s in (-1, 1):
        m.box("steel", (0.12, top, 0.16), (s * 0.9, top / 2 - 0.3, z + r - 0.08), bevel=0)
    for y in (0, CY):  # sills between the doorways and the platform
        sl(m, "deck", -r, r, y - 0.3, y, z - 2.305, z - 1.745, bevel=0, solid=True)
    for y, h in ((0, H + 0.02), (CY, H + 0.62)):  # the shaft side of each doorway, so that nobody looks past the door
        w, dh = DOOR
        plate(m, "mid", [(-2.1, 0), (2.1, 0), (2.1, h), (-2.1, h)], 0.127, (0, y, z - 2.12), holes=[[(a, max(b, 0.001)) for a, b in oct_door(w + 0.02, dh + 0.01)]])
        rim = oct_door(w + 0.16, dh + 0.08, 0.3)
        hole = oct_door(w + 0.03, dh + 0.015)  # a hair back from the edge of the plate behind it
        plate(m, "orange", [rim[0], hole[0], *hole[:1:-1], hole[1], *rim[1:]], 0.02, (0, y, z - 2.0))
        for s in (-1, 1):
            m.collide((1.4, h, 0.12), (s * 1.4, y + h / 2, z - 2.06))
        m.collide((1.4, h - dh, 0.12), (0, y + (h + dh) / 2, z - 2.06))
    p.own_mesh("shaft", m)
    d = Mesh()
    sl(d, "deck", -1.74, 1.74, -0.2, 0, -1.74, 1.74, bevel=0)
    d.collide((3.56, 0.2, 3.56), (0, -0.1, 0))
    for i in range(12):
        sl(d, "yellow" if i % 2 else "black", -1.74 + 0.29 * i, -1.45 + 0.29 * i, 0, 0.004, -1.72, -1.52, bevel=0)
    for a, b in ((-1.5, -0.02), (0.02, 1.66)):  # two screwed tread plates, each with rubber grip strips let in
        m2 = mc("mid"); d.slab(m2[0], -1.5, 1.5, 0, 0.005, a, b, bevel=0.003, skip="-y", color=m2[1])
        for k in range(7):
            sl(d, "rubber", -1.3, 1.3, 0.005, 0.0075, a + 0.19 + 0.18 * k - 0.025, a + 0.19 + 0.18 * k + 0.025, bevel=0, skip="-y")
        for x in (-1.43, 0, 1.43):
            for zz in (a + 0.07, b - 0.07):
                d.cyl("steel_satin", 0.016, 0.003, (x, 0.005, zz), seg=6)
    for s in (-1, 1):
        for y in (0.55, 1.05):
            d.rod("orange", (s * 1.6, y, -1.4), (s * 1.6, y, 1.6), 0.024, seg=16, caps=True)
        for zz in (-1.4, 0.1, 1.6):
            d.rod("steel_dark", (s * 1.6, 0, zz), (s * 1.6, 1.05, zz), 0.022, seg=16)
            d.cyl("steel_dark", 0.05, 0.012, (s * 1.6, 0, zz), seg=20)
        d.collide((0.08, 1.1, 3.1), (s * 1.6, 0.55, 0.1))
    bx(d, "belly", (0.5, 1.28, 0.12), (0, 0.64, 1.62), bevel=0.02)
    bx(d, "steel_dark", (0.4, 0.44, 0.02), (0, 1.0, 1.555), bevel=0.005)
    page(d, "ostrell_lift", (0.32, 0.2), (0, 1.09, 1.5435), ry(180))
    for x, c in ((0.08, "#4F7566"), (-0.08, "#9A3B2C")):  # up and stop
        d.cyl("steel_satin", 0.034, 0.008, (x, 0.88, 1.546), rx(-90), seg=22)
        d.cyl("plastic", 0.026, 0.016, (x, 0.88, 1.54), rx(-90), seg=22, bevel=0.004, color=c)
    d.collide((0.5, 1.28, 0.12), (0, 0.64, 1.62))
    p.moving(name, "lift", d, (0, 0, z), (0, CY, 0), seconds, radius=2.2)
    door(p, low, (0, 0, z - 2.3))
    door(p, high, (0, CY, z - 2.3))
    p.light((0, 3.6, z), "#EEF2F4", 1.0, 6, far=40)
    p.light((0, CY + 2.9, z), "#EEF2F4", 1.0, 6, far=40)


def bxbeam(m, a, b, w):
    mat, c = mc("mid")
    m.beam(mat, a, b, w, color=c)


def chunk(m, paint, size, at, rot=I3, seed=0, solid=False):
    """A lump broken out of a wall: uneven sides, chipped edges, and bent bars out of the larger ones. Never a tidy box."""
    g = np.random.default_rng(9000 + seed)
    mat, c = mc(paint)
    n, half = int(g.integers(6, 9)), np.asarray(size, float) / 2
    turn = (np.arange(n) + 0.55 * g.random(n)) / n * 2 * math.pi
    wide = 0.82 + 0.34 * g.random(n)
    at = np.asarray(at, float)

    def ring(y, k, dy):
        r = np.column_stack([np.cos(turn) * wide * k * half[0] * 1.12, y * half[1] + dy * half[1] * (g.random(n) - 0.5), -np.sin(turn) * wide * k * half[2] * 1.12])
        return r + [0.14 * half[0] * (g.random() - 0.5), 0, 0.14 * half[2] * (g.random() - 0.5)]

    rings = [ring(-1, 0.86, 0.1), ring(-0.35, 1.0, 0.5), ring(0.7, 0.9, 0.3), ring(1, 0.68, 0.18)]
    faces = [(rings[k][i], rings[k][(i + 1) % n], rings[k + 1][(i + 1) % n], rings[k + 1][i]) for k in range(3) for i in range(n)]
    tris = [t for a, b, e, d in faces for t in ((a, b, e), (a, e, d))]
    for r, turned in ((rings[0], True), (rings[3], False)):
        mid = r.mean(0)
        tris += [(mid, r[(i + 1) % n], r[i]) if turned else (mid, r[i], r[(i + 1) % n]) for i in range(n)]
    for t in tris:
        p = np.array(t)
        nn = np.cross(p[1] - p[0], p[2] - p[0])
        nn /= max(np.linalg.norm(nn), 1e-9)
        side = np.argsort(np.abs(nn))[:2]
        m.add(mat, at + p @ rot.T, np.tile(rot @ nn, (3, 1)), p[:, side], [(0, 1, 2)], c * (0.86 + 0.2 * g.random()))
    if min(half[0], half[2]) > 0.22:
        for s in (-1, 1):  # the steel it was poured round
            z = s * 0.35 * half[2]
            path = [(half[0] * 0.5, 0, z), (half[0] * 1.15, 0.02, z), (half[0] * 1.35 + 0.08, 0.05 + 0.05 * g.random(), z + 0.05 * s), (half[0] * 1.45 + 0.14, 0.14 + 0.06 * g.random(), z + 0.09 * s)]
            m.tube("rust", [at + rot @ np.array(q) for q in path], 0.011, 7)
    if solid:
        for w, lo, hi in ((0.46, -0.9, 0.97), (0.74, -0.9, 0.3)):  # within the lump, which is narrower at the top: nobody stands on air beside it
            m.collide((2 * half[0] * w, half[1] * (hi - lo), 2 * half[2] * w), at + rot @ np.array([0, half[1] * (hi + lo) / 2, 0]), rot)


# ---------------------------------------------------------------- outposts
def side_quad(sd, x0, x1, z0, z1, y0, y1, base, top, c0=None, c1=None, t0=0.0, t1=1.0):
    """Part of one battered side of a box. c0, c1 run left to right seen from outside; None means the edge."""
    out, _ = OUT[sd]
    u = np.cross(UP, out)
    mid = np.array([(x0 + x1) / 2, 0, (z0 + z1) / 2])
    half, dist = ((x1 - x0) / 2, (z1 - z0) / 2) if sd in "ns" else ((z1 - z0) / 2, (x1 - x0) / 2)
    pt = []
    for c, t in ((c0, t0), (c1, t0), (c1, t1), (c0, t1)):
        grow = base + (top - base) * t
        k = c if c is not None else (half + grow) * (-1 if len(pt) in (0, 3) else 1)
        pt.append(mid + u * k + out * (dist + grow) + UP * (y0 + (y1 - y0) * t))
    return pt


def along(sd, at, x0, x1, z0, z1):
    """World x (or z) of an opening to its place along the side, as `side_quad` counts it."""
    u = np.cross(UP, OUT[sd][0])
    return (at - (x0 + x1) / 2) * u[0] if sd in "ns" else (at - (z0 + z1) / 2) * u[2]


def shell(m, g, x0, x1, z0, z1, y0=0.0, y1=4.4, holes=(), base=1.2, top=0.5, sides="nsew", roof=True, solid=0.35, foot=1.5, **k):
    """Armour round a room. `holes`: (side, x or z of the middle, half width, sill, head), heights from y0.
    `foot` carries the armour on below the floor to meet uneven ground."""
    k = {"course": 1.5, "wide": (1.4, 3.6), "thick": (0.04, 0.16), "studs": 0.05, "heads": 0.02, **k}
    for sd in sides:
        q = lambda a, b, lo, hi: side_quad(sd, x0, x1, z0, z1, y0, y1, base, top, a, b, lo / (y1 - y0), hi / (y1 - y0))
        cuts = sorted((along(sd, at, x0, x1, z0, z1), hw, lo, hi) for s, at, hw, lo, hi in holes if s == sd)
        left = None

        def lined(a, b, lo, hi):
            """The plates have no backs, and through a window beside them somebody sees that: this is the back."""
            pt = q(a, b, lo, hi)
            m.sheet("steel_dark", lambda u, v: (pt[1] * (1 - u) + pt[0] * u) * (1 - v) + (pt[2] * (1 - u) + pt[3] * u) * v - OUT[sd][0] * 0.015, 1, 1, both=False, color=0.7)
        for i, (c, hw, lo, hi) in enumerate(cuts):
            armour(m, q(left, c - hw, 0, y1 - y0), g, solid=solid, **k)
            if lo > 0.05:
                lined(left, c - hw, lo, hi)
                lined(c + hw, cuts[i + 1][0] - cuts[i + 1][1] if i + 1 < len(cuts) else None, lo, hi)
            if lo > 0.05:
                armour(m, q(c - hw, c + hw, 0, lo), g, solid=solid, **k)
            armour(m, q(c - hw, c + hw, hi, y1 - y0), g, solid=solid, **k)
            left = c + hw
        armour(m, q(left, None, 0, y1 - y0), g, solid=solid, **k)
        if foot:
            f = side_quad(sd, x0, x1, z0, z1, y0 - foot, y0, base + 0.25, base + 0.2)
            armour(m, f, g, 1.5, (3, 6), (0.03, 0.08), k.get("tone", (0.5, 0.95)), "mid", 0, solid=solid)
    if roof:
        a, b, c, d = x0 - top, x1 + top, z0 - top, z1 + top
        armour(m, [(a, y1, d), (b, y1, d), (b, y1, c), (a, y1, c)], g, solid=0.4, **{**k, "studs": 0.12, "paint": "mid"})
        bxrim(m, a, b, c, d, y1)


def bxrim(m, x0, x1, z0, z1, y, w=0.3):
    for a, b in (((x0, z0), (x1, z0)), ((x1, z0), (x1, z1)), ((x1, z1), (x0, z1)), ((x0, z1), (x0, z0))):
        bxbeam(m, (a[0], y, a[1]), (b[0], y, b[1]), w)


DOOR_HOLE = (0.9, 0.0, 2.5)  # half width, sill and head for a shell hole round an outside door


def outer_door(p, m, name, sd, x, z, y=0.0, depth=1.45):
    """Armoured porch and sliding leaf for a doorway in a room wall. (x, z) is on the wall line."""
    out, yaw = OUT[sd]
    at, r = np.array([x, y, z], float), ry(yaw)
    t = Mesh()
    portal(t, 0.36, depth)
    sl(t, "deck", -0.95, 0.95, -0.3, 0, 0.0, depth + 0.3, bevel=0, solid=True)
    bx(t, "belly", (0.5, 0.1, 0.3), (0, 2.575, depth + 0.02))
    t.box("lamp_amber", (0.4, 0.03, 0.11), (0, 2.523, depth + 0.09), bevel=0)
    m.merge(t, at, r)
    door(p, name, at + out * 0.3, yaw)
    p.light(at + out * (depth + 0.7) + UP * 2.5, "#FFC98A", 1.4, 6, far=120)


def slab(m, x0, x1, z0, z1, y=0.0, depth=3.0, mat="concrete", color=0.8, edge=None):
    """Poured ground slab, deep enough to meet uneven ground."""
    m.slab(mat, x0, x1, y - depth, y - 0.01, z0, z1, bevel=0, color=color)  # room floors at y win
    m.collide((x1 - x0, depth, z1 - z0), ((x0 + x1) / 2, y - depth / 2, (z0 + z1) / 2))
    if edge:
        for a, b, c, d in ((x0, x1, z0, z0 + 0.25), (x0, x1, z1 - 0.25, z1), (x0, x0 + 0.25, z0 + 0.25, z1 - 0.25), (x1 - 0.25, x1, z0 + 0.25, z1 - 0.25)):
            m.slab(edge, a, b, y, y + 0.006, c, d, bevel=0)


def ramp(m, x, z, yaw, w=5.0, drop=4.0, run=16.0, mat="concrete", color=0.8):
    """Way down from a slab edge into the ground, heading -Z before `yaw`. It is buried where it meets real ground."""
    a = np.arctan2(drop, run)
    q = ry(yaw) @ rx(-np.degrees(a))
    size, at = (w, 0.6, np.hypot(run, drop)), np.array([x, -0.01, z]) + q @ np.array([0, -0.3, -np.hypot(run, drop) / 2])
    m.box(mat, (w + 0.08, *size[1:]), at, q, bevel=0, color=color)
    m.collide((w + 0.08, *size[1:]), at, q)


def rail(m, a, b, paint="yellow", h=1.08, solid=True):
    """Hand rail between two points at the same height."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    L = np.linalg.norm(b - a)
    for i in range(max(2, round(L / 2)) + 1):
        q = a + (b - a) * i / max(2, round(L / 2))
        m.rod(paint, q, q + UP * h, 0.024, seg=12)
        m.cyl("steel_dark", 0.055, 0.012, q, seg=16)
    for y in (0.55, h):
        m.rod(paint, a + UP * y, b + UP * y, 0.024, seg=12, caps=True)
    if solid:
        d = (b - a) / L
        m.collide((L, h, 0.12), (a + b) / 2 + UP * h / 2, np.column_stack([d, UP, np.cross(d, UP)]))


def octagon(r, y, cx=0.0, cz=0.0, sq=1.0):
    """Eight corners, each side reading left to right from outside."""
    a = np.radians(45 * np.arange(8) + 22.5)
    return np.column_stack([cx - r * np.cos(a), np.full(8, y), cz + r * np.sin(a) * sq])


def drum(m, g, cx, cz, levels, solid=0.5, top=True, **k):
    """Eight-sided tower through (radius, height) levels."""
    k = {"course": 1.8, "wide": (1.4, 3.6), "thick": (0.04, 0.2), "heads": 0.02, **k}
    rings = [octagon(r, y, cx, cz) for r, y in levels]
    for lo, hi in zip(rings[:-1], rings[1:]):
        for i in range(8):
            j = (i + 1) % 8
            armour(m, [lo[i], lo[j], hi[j], hi[i]], g, solid=solid, **k)
    if top:
        mat, c = mc("mid")
        r, y = levels[-1]
        m.prism(mat, rings[-1][:, [0, 2]], 0.3, (0, y - 0.3, 0), color=c)
        w = r * math.cos(math.radians(22.5))
        for a in (0, 45):
            m.collide((2 * w, 0.5, 0.83 * w), (cx, y - 0.25, cz), ry(a)).collide((0.83 * w, 0.5, 2 * w), (cx, y - 0.25, cz), ry(a))


def ground(p, tint, size=420, y=-0.6, amp=5.0, clear=60.0, seed=1, mat="rock"):
    """Grey-box ground for pictures only. The real ground comes from the world, and play never shows this."""
    g = np.random.default_rng(seed)
    w = [(g.random(2) * 0.09 + 0.012, g.random() * 6.3) for _ in range(7)]

    def f(u, v):
        x, z = (u - 0.5) * size, (0.5 - v) * size
        k = np.clip((math.hypot(x, z) - clear) / 60, 0, 1)
        return x, y + k * amp * sum(math.sin(a[0] * x + a[1] * z * (1 if i % 2 else -1) + b) for i, (a, b) in enumerate(w)) / 2, z
    m = Mesh()
    m.sheet(mat, f, 90, 90, color=tint, both=False)
    p.own_mesh("standin_ground", m, group="standin_ship", solid=False)


def deck(m, x0, x1, z0, z1, mid, step=5.64, seams=True):
    """What a landing deck is made of: plates with a seam between them (not if it was poured), and pots to tie a ship down to.
    None where the number is, at `mid`."""
    nx, nz = round((x1 - x0) / step), round((z1 - z0) / step)
    for i in range(1, nx if seams else 1):
        x = x0 + (x1 - x0) * i / nx
        m.slab("black", x - 0.04, x + 0.04, 0, 0.004, z0, z1, bevel=0, skip="-y")
    for j in range(1, nz if seams else 1):
        z = z0 + (z1 - z0) * j / nz
        m.slab("black", x0, x1, 0, 0.0036, z - 0.04, z + 0.04, bevel=0, skip="-y")
    for i in range(1, nx, 2):
        for j in range(1, nz, 2):
            at = np.array([x0 + (x1 - x0) * (i + 0.5) / nx, 0, z0 + (z1 - z0) * (j + 0.5) / nz])
            if np.hypot(*(at - mid)[[0, 2]]) > 6:
                m.cyl("yellow", 0.2, 0.008, at, seg=20, bevel=0, color=0.6)
                m.cyl("black", 0.13, 0.01, at, seg=20, bevel=0)
                m.rod("steel", at + [-0.14, 0.012, 0], at + [0.14, 0.012, 0], 0.012, seg=8)


def pad(p, m, name, cx, cz, w, d, number, y=0.0):
    """Landing marks and the volume the tower hands out."""
    for s in (-1, 1):
        m.slab("yellow", cx + s * w / 2 - 0.15, cx + s * w / 2 + 0.15, y, y + 0.008, cz - d / 2, cz + d / 2, bevel=0)
        m.slab("yellow", cx - w / 2 + 0.15, cx + w / 2 - 0.15, y, y + 0.008, cz + s * d / 2 - 0.15, cz + s * d / 2 + 0.15, bevel=0)
        for t in (-1, 1):
            at = (cx + s * w / 2, y, cz + t * d / 2)  # flush pad light: a bolted ring round a low lens
            m.lathe("steel_dark", [(0.0, 0), (0.24, 0), (0.23, 0.03), (0.17, 0.045), (0.15, 0.04)], at, seg=28)
            m.lathe("lamp_amber", [(0.155, 0.035), (0.13, 0.075), (0.07, 0.095), (0, 0.1)], at, seg=24, crease=70, color=0.6)
            for i in range(6):
                m.cyl("steel_satin", 0.014, 0.01, np.array(at) + ry(60 * i) @ np.array([0.2, 0.034, 0]), seg=6)
    m.text("paint_white", number, min(w, d) * 0.2, (cx, y + 0.002, cz + min(w, d) * 0.1), rx(-90), depth=0.006)
    p.volume(name, "pad", (cx, y + 0.5, cz), (w, 1, d))
    p.volume("clear_" + name, "keep_clear", (cx, y + 5, cz), (w, 9.6, d))
    p.spawn("ship_" + name, (cx, y, cz), 0)


def inside(p, name, x0, x1, z0, z1, y=0.0, color="#EEF2F0", energy=2.6):
    """Named volume and lamps for a room."""
    p.volume(name, "interior", ((x0 + x1) / 2, y + 1.6, (z0 + z1) / 2), (x1 - x0, 3.6, z1 - z0))
    nx, nz = max(1, round((x1 - x0) / 7)), max(1, round((z1 - z0) / 7))
    for i in range(nx):
        for k in range(nz):
            p.light((x0 + (x1 - x0) * (i + 0.5) / nx, y + 2.65, z0 + (z1 - z0) * (k + 0.5) / nz), color, energy, 8.5, far=45)
