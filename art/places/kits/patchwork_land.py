"""Patchwork Union on the ground: what the Union builds when there is weather, dirt and a horizon.

Shares paint, walls and doors with patchwork.py. Ground sites stand on a footing whose top is y=0 and whose sides go
down FOOT metres, so the land under it only has to be flat to within that. Ramps carry people and rovers off its edge.
"""
import math

import numpy as np

from ..kit.drift import ICE, field, lay, round_yards
from ..kit.mesh import I3, Mesh, _rgb, align_y, rx, ry, rz
from . import props_patchwork as sv
from .props_patchwork import pp
from ..kit.mesh import SANS, _layout
from .patchwork import BLUE, CREAM, DARK, GREEN, GREY, OCHRE, ORANGE, PAINT, RED, hand, heap, lattice, paint, pick
from .props_patchwork import INK

KIT = sv.LeanKit("patchwork_land")
piece = KIT.piece
FOOT = 3.0


# ---------------------------------------------------------------- ground works
def footing(m, rects, mat="apron", color=1.0, holes=(), over=None, lap=1.6):
    """Made ground: (x0, x1, z0, z1) slabs that may touch but not overlap. `holes` are left out for rooms with floors.
    `over` is what the wind has laid over its edges, see kit/drift.py."""
    if over:
        round_yards(m, rects, 5, lap=lap, **over)
    for hx0, hx1, hz0, hz1 in holes:
        out = []
        for x0, x1, z0, z1 in rects:
            a, b, c, d = max(x0, hx0), min(x1, hx1), max(z0, hz0), min(z1, hz1)
            if a >= b or c >= d:
                out.append((x0, x1, z0, z1))
            else:
                out += [r for r in ((x0, x1, z0, c), (x0, x1, d, z1), (x0, a, c, d), (b, x1, c, d)) if r[1] - r[0] > 1e-6 and r[3] - r[2] > 1e-6]
        rects = out
    for x0, x1, z0, z1 in rects:
        soft = mat.startswith("blown")
        m.slab(mat, x0, x1, -FOOT, 0, z0, z1, skip="-y+y" if soft else "-y", color=color)
        if soft:
            field(m, x0, x1, z0, z1, mat, color)
        m.collide((x1 - x0, FOOT, z1 - z0), ((x0 + x1) / 2, -FOOT / 2, (z0 + z1) / 2))
    return m


def ramp(m, x, z, yaw, width=5.0, mat="apron", color=1.0, run=12.0, drop=2.4):
    """Slope leaving the footing at (x, z), downhill along +Z turned by `yaw`."""
    r, a, t = ry(yaw), math.degrees(math.atan2(drop, run)), 0.5
    q = r @ rx(a)
    size = (width, t, math.hypot(run, drop))
    at = np.array([x, 0, z]) + r @ np.array([0, -drop / 2, run / 2]) - q[:, 1] * t / 2
    m.box(mat, size, at, q, skip="-y", color=color)
    m.collide(size, at, q)
    return m


def octagon(m, a, y, mat="grating", trim="yellow", t=0.25):
    """Eight-sided deck, `a` from the middle to each flat side, top at y."""
    c = a / math.cos(math.pi / 8)
    ring = [(c * math.cos(t0), c * math.sin(t0)) for t0 in np.radians(22.5 + 45 * np.arange(8))]
    m.prism("steel_dark", ring, t - 0.03, (0, y - t, 0), color=0.7)
    m.prism(mat, ring, 0.0, (0, y - 0.01, 0), bottom=False)
    side = 2 * a * math.tan(math.pi / 8)
    for k in range(8):
        q = ry(45 * k)
        m.box(trim, (side + 0.1, t + 0.05, 0.1), q @ np.array([0, y - t / 2, a]), q, bevel=0.02)
        if k < 4:
            m.collide((side, t, 2 * a), (0, y - t / 2, 0), q)
    return m


def rail(m, a, b, mat="yellow", solid=True, first=True):
    """Hand rail between two points at floor height. first=False: it starts on another rail's end post."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    up, L = np.array([0, 1.0, 0]), float(np.linalg.norm(b - a))
    for h in (0.55, 1.05):
        m.rod(mat, a + up * h, b + up * h, 0.024 if h > 1 else 0.02, seg=12, caps=True)
    n = max(1, round(L / 1.6))
    for i in range(0 if first else 1, n + 1):
        p = a + (b - a) * i / n
        m.rod(mat, p, p + up * 1.05, 0.027, seg=12)
        m.cyl(mat, 0.05, 0.012, p, seg=14)
    if solid:
        d = (b - a) / L
        q = np.column_stack([d, up, np.cross(d, up)])
        m.collide((L + 0.1, 1.1, 0.26), (a + b) / 2 + up * 0.55, q)
    return m


def clad(m, x0, x1, z0, z1, y0, y1, seed, zone=0, openings=(), roof=True, cell=1.3, t=0.42, skip=()):
    """Outside of a rectangular room: mismatched sheet, `t` clear of the room's own walls.
    `openings` are (side, centre, width, height) with side "x-", "x+", "z-" or "z+", measured from y0."""
    g = np.random.default_rng(seed)
    x0, x1, z0, z1 = x0 - t, x1 + t, z0 - t, z1 + t
    for side, q, w, at in (("z-", ry(180), x1 - x0, (0, z0)), ("z+", I3, x1 - x0, (0, z1)), ("x-", ry(-90), z1 - z0, (x0, 0)), ("x+", ry(90), z1 - z0, (x1, 0))):
        if side in skip:
            continue
        mid = np.array([(x0 + x1) / 2, y0, z1 if side == "z+" else z0]) if side[0] == "z" else np.array([x1 if side == "x+" else x0, y0, (z0 + z1) / 2])
        along = q[:, 0]
        c0 = float(along @ mid)
        cols = [(c * (1 if along.sum() > 0 else -1) - c0, ww, h) for s, c, ww, h in openings if s == side]
        n, k = max(1, round(w / cell)), max(1, round((y1 - y0) / cell))
        dx, dy = w / n, (y1 - y0) / k
        for i in range(n):
            for j in range(k):
                a, b = -w / 2 + dx * i, dy * j
                if any(a < c + ww / 2 + 0.02 and a + dx > c - ww / 2 - 0.02 and b < h - 0.02 for c, ww, h in cols):
                    # cut the sheet round the opening
                    c, ww, h = next(o for o in cols if a < o[0] + o[1] / 2 + 0.02 and a + dx > o[0] - o[1] / 2 - 0.02)
                    bits = [(a, min(a + dx, c - ww / 2), b, b + dy), (max(a, c + ww / 2), a + dx, b, b + dy),
                            (max(a, c - ww / 2), min(a + dx, c + ww / 2), max(b, h), b + dy)]
                else:
                    bits = [(a, a + dx, b, b + dy)]
                col, d = pick(g, zone + i // 4), 0.07 + 0.06 * g.random()
                for u0, u1, v0, v1 in bits:
                    if u1 - u0 > 0.05 and v1 - v0 > 0.05:
                        m.box(PAINT, (u1 - u0 - 0.02, v1 - v0 - 0.02, d), mid + q @ np.array([(u0 + u1) / 2, (v0 + v1) / 2, d / 2]), q, bevel=0.01, color=col)
                        if v0 < 3.0 and u1 - u0 > 0.25:  # held by a bolt near each corner
                            for u in (u0 + 0.09, u1 - 0.09):
                                for v in (v0 + 0.09, v1 - 0.09) if v1 - v0 > 0.3 else ((v0 + v1) / 2,):
                                    m.cyl("steel_satin", 0.015, 0.009, mid + q @ np.array([u, v, d]), q @ rx(90), seg=6, color=0.75)
        at0 = -w / 2  # a dark skin behind the joints, or the back of the room shows through them
        for c, ww, h in sorted(cols) + [(w / 2, 0, 0)]:
            for a, b, v0 in ((at0, c - ww / 2, 0.0), (c - ww / 2, c + ww / 2, h)):
                if b - a > 0.05 and y1 - y0 - v0 > 0.05:
                    m.box("steel_dark", (b - a, y1 - y0 - v0, 0.02), mid + q @ np.array([(a + b) / 2, (y1 - y0 + v0) / 2, -0.012]), q, bevel=0, color=0.5)
            at0 = c + ww / 2
        at0 = -w / 2  # solid all round but for the openings
        for c, ww, h in sorted(cols) + [(w / 2, 0, 0)]:
            u1 = c - ww / 2
            if u1 - at0 > 0.05:
                m.collide((u1 - at0, min(y1 - y0, 3.0), 0.2), mid + q @ np.array([(at0 + u1) / 2, min(y1 - y0, 3.0) / 2, 0.0]), q)
            at0 = c + ww / 2
        for c, ww, h in cols:
            for s in (-1, 1):
                m.box("rust", (0.12, h, t - 0.08), mid + q @ np.array([c + s * (ww / 2 + 0.05), h / 2, 0.24 - t / 2]), q, bevel=0.01)
            m.box("rust", (ww + 0.2, 0.12, t - 0.08), mid + q @ np.array([c, h + 0.05, 0.24 - t / 2]), q, bevel=0.01)
    for x in (x0, x1):
        for z in (z0, z1):
            m.box("steel_dark", (0.22, y1 - y0, 0.22), (x, (y0 + y1) / 2, z))
    if roof:
        n = max(1, round((x1 - x0) / 1.2))
        d = (x1 - x0 + 0.5) / n
        for i in range(n):
            m.box(PAINT, (d + 0.03, 0.05, z1 - z0 + 0.5), (x0 - 0.25 + d * (i + 0.5), y1 + 0.08 + 0.03 * (i % 2), (z0 + z1) / 2), rz(1.5 if i % 2 else -1.5), bevel=0,
                  color=pick(g, zone + 1 + i // 5))
        m.collide((x1 - x0, 0.3, z1 - z0), ((x0 + x1) / 2, y1, (z0 + z1) / 2))
    return m


def barrel(m, r, z0, z1, mat, color=1.0, rib="yellow", every=2.0, seg=32, solid=True, both=True):
    """Half-round vault along Z on the ground: the lining, its ribs and what stops you walking through it."""
    m.sheet(mat, lambda u, v: (r * math.cos(math.pi * u), r * math.sin(math.pi * u), z0 + (z1 - z0) * v), seg, max(1, round((z1 - z0) / 2)), color=color, both=both)
    n = round((z1 - z0) / every)
    for i in range(n + 1):
        z = z0 + (z1 - z0) * i / n
        m.tube(rib, [((r - 0.04) * math.cos(t), (r - 0.04) * math.sin(t), z) for t in np.linspace(0, math.pi, max(seg, 24) + 1)], 0.07, seg=10)
    if solid:
        for k in range(8):
            q = rz(22.5 * k + 11.25)
            m.collide((0.3, 2 * r * math.tan(math.pi / 16), z1 - z0), q @ np.array([r + 0.13, 0, 0]) + [0, 0, (z0 + z1) / 2], q)
    return m


def gable(m, r, z, door=None, mat=PAINT, color=1.0, t=0.2, cy=0.0):
    """Flat end for a barrel (or a drum with its middle `cy` up), with a (width, height) doorway in the middle."""
    low = math.asin(cy / r)
    arc = [(r * math.cos(a), -cy - r * math.sin(a)) for a in np.linspace(-low, math.pi + low, 37)]
    if door:
        w, h = door
        arc += [(-w / 2, 0), (-w / 2, -h), (w / 2, -h), (w / 2, 0)]
        for s in (-1, 1):
            m.collide(((r - w / 2), r * 0.8, t), (s * (r + w / 2) / 2, r * 0.4, z))
        m.collide((w, r + cy - h, t), (0, (r + cy + h) / 2, z))
    else:
        m.collide((2 * r, r * 0.9, t), (0, r * 0.45, z))
    m.prism(mat, arc, t, (0, 0, z - t / 2), rx(90), color=color)
    return m


def lining(m, r, z0, z1, seed, every=4.0, courses=9, color=0.5, high=3.4):
    """Riveted sheets on the inside of a barrel, one bay of its ribs at a time, with the barrel dark in the joints. Heads only where
    somebody stands, up to `high`."""
    g = np.random.default_rng(seed)
    n = round((z1 - z0) / every)
    for i in range(n):
        a, b = z0 + (z1 - z0) * i / n + 0.075, z0 + (z1 - z0) * (i + 1) / n - 0.075
        for k in range(courses):
            t0, t1 = math.pi * k / courses + 0.006 / r, math.pi * (k + 1) / courses - 0.006 / r
            half = [(a, b)] if g.random() < 0.35 else [(a, (a + b) / 2 - 0.006), ((a + b) / 2 + 0.006, b)]
            for lo, hi in half:
                c = color * (0.8 + 0.45 * g.random())
                mat = PAINT if g.random() < 0.12 else "steel"
                tone = paint("#6B655E") * 0.7 if mat == PAINT else c
                m.sheet(mat, lambda u, v: ((r - 0.022) * math.cos(t0 + (t1 - t0) * u), (r - 0.022) * math.sin(t0 + (t1 - t0) * u), lo + (hi - lo) * v), 4, 1, color=tone, both=True)
                for t in (t0 + 0.07 / r, t1 - 0.07 / r):
                    if r * math.sin(t) < high:
                        q = rz(math.degrees(t) + 90)
                        for z in np.linspace(lo + 0.08, hi - 0.08, max(2, round((hi - lo) / 0.4))):
                            m.cyl("steel_satin", 0.016, 0.008, ((r - 0.022) * math.cos(t), (r - 0.022) * math.sin(t), z), q, seg=6, color=0.7)
    return m


def gable_plates(m, r, z, door, seed, way=-1, high=3.4, color=0.5, mat="steel", edge=0.34, t=0.018, cy=0.0):
    """Riveted plates on a gable's face, which looks along Z by `way`, cut `edge` clear of its door. `cy` as in gable()."""
    g = np.random.default_rng(seed)
    rows = [0.0, 1.25, door[1] + edge]
    while rows[-1] + 1.5 < cy + r - 0.3:
        rows.append(rows[-1] + 1.5)
    q = ry(0 if way > 0 else 180)
    for y0, y1 in zip(rows, rows[1:]):
        x = math.sqrt(max(r * r - max(abs(y0 - cy), abs(y1 - cy)) ** 2, 0)) - 0.12
        spans = [(-x, -door[0] / 2 - edge), (door[0] / 2 + edge, x)] if y0 < door[1] else [(-x, x)]
        for a, b in spans:
            n = max(1, round((b - a) / 2.3))
            for i in range(n):
                x0, x1 = a + (b - a) * i / n + 0.006, a + (b - a) * (i + 1) / n - 0.006
                m.box(mat, (x1 - x0, y1 - y0 - 0.012, t), ((x0 + x1) / 2, (y0 + y1) / 2, z + t / 2 * way), bevel=min(0.003, t / 4), color=color * (0.75 + 0.5 * g.random()))
                if y0 < high:
                    for u in np.linspace(x0 + 0.08, x1 - 0.08, max(2, round((x1 - x0) / 0.45))):
                        for v in (y0 + 0.08, y1 - 0.08):
                            m.cyl("steel_satin", 0.016, 0.008, (u, v, z + t * way), q @ rx(90), seg=6, color=0.7)
    return m


def wall_plates(m, x0, x1, y0, y1, z, way, seed, mat="rust", color=1.0, size=(1.2, 1.3), t=0.01, high=3.4):
    """Bolted sheets on a flat wall at `z` that looks along Z by `way`."""
    g, q = np.random.default_rng(seed), ry(0 if way > 0 else 180)
    nx, ny = max(1, round((x1 - x0) / size[0])), max(1, round((y1 - y0) / size[1]))
    dx, dy = (x1 - x0) / nx, (y1 - y0) / ny
    for i in range(nx):
        for j in range(ny):
            a, b = x0 + dx * i + 0.006, y0 + dy * j + 0.006
            m.box(mat, (dx - 0.012, dy - 0.012, t), (a + dx / 2 - 0.006, b + dy / 2 - 0.006, z + way * t / 2), bevel=min(0.003, t / 4), color=color * (0.75 + 0.5 * g.random()))
            for u in np.linspace(0.08, dx - 0.092, 3) if b < high else ():
                for v in (0.08, dy - 0.092):
                    m.cyl("steel_satin", 0.015, 0.008, (a + u, b + v, z + way * t), q @ rx(90), seg=6, color=0.7)
    return m


def door_trim(m, z, door, way, mat="rust", w=0.13, color=1.0, t=0.035):
    """Bolted frame round a doorway on the face of a wall that looks along Z by `way`."""
    a, h = door
    q = ry(0 if way > 0 else 180)
    for s in (-1, 1):
        m.box(mat, (w, h + w, t), (s * (a + w) / 2, (h + w) / 2, z + way * t / 2), bevel=0.005, color=color)
        for y in np.linspace(0.15, h - 0.05, 5):
            m.cyl("steel_satin", 0.012, 0.005, (s * (a + w) / 2, y, z + way * t), q @ rx(90), seg=6)
    m.box(mat, (a, w, t), (0, h + w / 2, z + way * t / 2), bevel=0.005, color=color)
    for x in np.linspace(-a / 2 + 0.1, a / 2 - 0.1, 3):
        m.cyl("steel_satin", 0.012, 0.005, (x, h + w / 2, z + way * t), q @ rx(90), seg=6)
    return m


def floor_plates(m, y, xs, zs, skip=(), seed=1, color=0.6):
    """Deck plates with their joints and countersunk heads on a slab whose top is at y. `skip` holds (x, z) places left open."""
    g = np.random.default_rng(seed)
    for x0, x1 in zip(xs, xs[1:]):
        for z0, z1 in zip(zs, zs[1:]):
            if any(x0 < a < x1 and z0 < b < z1 for a, b in skip):
                continue
            m.slab("steel", x0 + 0.005, x1 - 0.005, y, y + 0.006, z0 + 0.005, z1 - 0.005, bevel=0.002, color=color * (0.8 + 0.4 * g.random()))
            for a in (x0 + 0.09, x1 - 0.09):
                for b in (z0 + 0.09, z1 - 0.09):
                    m.cyl("steel_dark", 0.018, 0.001, (a, y + 0.006, b), seg=8)
    return m


def pad(p, m, name, x, z, r=9.0, size=(26, 24, 26), y=0.0):
    """Painted landing circle, its lamps and the volume ships use."""
    ring = lambda q: [(q * math.cos(t), q * math.sin(t)) for t in np.linspace(0, 2 * math.pi, 120, endpoint=False)]
    m.prism("paint_white", ring(r), 0.004, (x, y + 0.006, z), holes=[ring(r - 0.4)], bottom=False, color=0.75)
    for a in range(4):
        m.box("yellow", (0.35, 0.004, 2.2), np.array([x, y + 0.008, z]) + ry(90 * a) @ np.array([0, 0, r - 1.8]), ry(90 * a), bevel=0)
    for a in range(8):
        p.put("pw_deck_lamp", np.array([x, y, z]) + ry(45 * a + 22.5) @ np.array([0, 0, r + 0.8]), solid=False)
    p.volume(name, "pad", (x, y + size[1] / 2, z), size)


# ---------------------------------------------------------------- yard
def cube(m, seed):
    """Crushed scrap, 1.6 m: folded sheet pressed flat, with edges and pipe ends showing, held by two steel bands."""
    g = np.random.default_rng(seed)
    m.box("black", (1.4, 1.4, 1.4), (0, 0.78, 0), bevel=0)
    n = 9
    for f in range(6):
        q = ry(90 * f) if f < 4 else rx(90 if f == 4 else -90)
        w = g.random(4) * 6.28
        h = lambda x, y: 0.03 * math.sin(9 * x + w[0] + 3 * math.sin(5 * y + w[1])) + 0.02 * math.sin(14 * y + w[2] + 4 * x) - 0.07 * max(0, max(abs(x), abs(y)) - 0.62) / 0.16
        own = np.zeros((n, n), int)  # which folded sheet each patch belongs to
        for k in range(1, 15):
            a, b = g.integers(-1, n, 2)
            own[max(a, 0):a + int(g.integers(2, 6)), max(b, 0):b + int(g.integers(2, 5))] = k
        col = [pick(g, int(g.integers(6))) * g.uniform(0.4, 0.95) if g.random() < 0.82 else paint("#6E4630") * g.uniform(0.5, 1) for _ in range(16)]
        lift = g.uniform(-0.012, 0.03, 16)
        slope = g.uniform(-0.035, 0.035, (16, 2))
        P, N, U, C, I = [], [], [], [], []
        for i in range(n):
            for j in range(n):
                k = own[i, j]
                x0, x1, y0, y1 = [-0.77 + 1.54 * t / n for t in (i, i + 1, j, j + 1)]
                pts = np.array([[x, y, 0.735 + h(x, y) + lift[k] + slope[k] @ (x, y)] for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))])
                nn = np.cross(pts[1] - pts[0], pts[3] - pts[0])
                nn /= np.linalg.norm(nn)
                o = len(P)
                P += list(pts); N += [nn] * 4; U += [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
                C += [col[k] * 0.85] * 4
                I += [(o, o + 1, o + 2), (o, o + 2, o + 3)]
        m.add(PAINT, np.array(P) @ q.T + [0, 0.78, 0], np.array(N) @ q.T, U, I, np.array(C))
        for _ in range(5):  # what sticks out: pipe ends, folded edges, a flange
            x, y = g.uniform(-0.6, 0.6, 2)
            c = q @ np.array([x, y, 0.75]) + [0, 0.78, 0]
            u = g.random()
            if u < 0.4:
                m.lathe("steel_dark", [(0.03, -0.06), (0.045, -0.06), (0.045, 0.05), (0.034, 0.05), (0.034, -0.04)], c, q @ rx(90 + g.uniform(-25, 25)), seg=10)
            else:
                m.box(["rust", "steel_dark"][int(g.integers(2))], (g.uniform(0.2, 0.5), 0.012, 0.09), c, q @ rz(g.uniform(-40, 40)) @ rx(g.uniform(-25, 25)), bevel=0)
    for x in (-0.36, 0.38):
        for f in range(4):
            q = rx(90 * f)
            m.box("steel", (0.045, 1.57, 0.006), q @ np.array([x, 0, 0.787]) + [0, 0.787, 0], q, bevel=0, color=0.75)
        m.box("steel", (0.075, 0.06, 0.012), (x, 1.2, 0.794), bevel=0)
    return m


for _i in range(3):
    cube(KIT.add(f"pl_cube_{'abc'[_i]}", sv.Lean(), 260), _i).collide((1.56, 1.56, 1.56), (0, 0.78, 0))


@piece(far=300)
def pl_fence_4(m):
    """Yard fence, 4 m along X: hull panels stood on end. Seen from both sides."""
    g = np.random.default_rng(3)
    x = -2.0
    while x < 1.95:
        w = min(0.5 + 0.7 * g.random(), 2 - x)
        h = 2.3 + 0.9 * g.random()
        m.box(PAINT, (w - 0.02, h, 0.07), (x + w / 2, h / 2 - 0.1, 0.03 * g.normal()), bevel=0.01, color=pick(g, int(x + 3)))
        if w > 0.6:  # stiffeners pressed into the plate
            for k in range(2):
                m.box(PAINT, (w * 0.7, 0.05, 0.094), (x + w / 2, 0.9 + 0.55 * k, 0), bevel=0, color=0.35)
        x += w
    for y in (0.5, 1.9):
        m.box("rust", (4, 0.09, 0.05), (0, y, 0.115), bevel=0)
        for i in range(8):
            sv.bolt(m, (-1.8 + 0.51 * i, y, 0.14), rx(90), 0.016)
    for x in (-1.0, 1.0):  # posts in footings, with a stay
        m.box("steel_dark", (0.1, 2.35, 0.1), (x, 1.17, 0.19), bevel=0.006)
        m.beam("steel_dark", (x, 0.02, 0.95), (x, 1.6, 0.2), 0.06)
        m.collide((0.12, 1.1, 0.7), (x, 0.55, 0.52))
        for z in (0.2, 0.95):
            m.cyl("concrete", 0.2, 0.08, (x, 0, z), seg=16)
    m.collide((4.02, 2.7, 0.26), (0, 1.35, 0))


def tyre(m, at=(0, 0, 0), rot=I3, r=0.65, w=0.42, seg=26, blocks=18, inside=True):
    """Tyre lying flat, open in the middle: rounded walls, a rim bead, blocks round the tread."""
    k = r / 0.65
    prof = [(0.36, 0.06), (0.34, 0.03), (0.37, 0.012), (0.46, 0.0), (0.56, 0.012), (0.615, 0.05), (0.63, 0.12), (0.63, 0.30), (0.615, 0.37), (0.56, 0.408), (0.46, 0.42), (0.37, 0.408), (0.34, 0.39), (0.36, 0.36), (0.44, 0.33), (0.58, 0.28), (0.58, 0.14), (0.44, 0.09), (0.36, 0.06)]
    if not inside:  # on a wheel
        prof = prof[1:13]
    m.lathe("rubber", [(a * k, b * w / 0.42) for a, b in prof], at, rot, seg=seg, crease=50)
    at = np.asarray(at, float)
    for i in range(blocks):
        for s in (-1, 1):
            q = rot @ ry(360 / blocks * (i + (0.5 if s > 0 else 0)))
            m.box("rubber", (0.06 * k, 0.165 * w / 0.42, 0.115 * k), at + q @ np.array([0.627 * k, (0.21 + s * 0.097) * w / 0.42, 0]), q @ rx(14 * s), bevel=0.014 * k, color=0.85)
            m.box("rubber", (0.035 * k, 0.07 * w / 0.42, 0.09 * k), at + q @ np.array([0.598 * k, (0.21 + s * 0.172) * w / 0.42, 0]), q @ rz(s * 42), bevel=0, color=0.85, skip="-x")  # and its shoulder
    for y in (0.02, 0.40):  # raised ring on the wall
        m.lathe("rubber", [(0.475 * k, (y - 0.02 if y < 0.2 else y + 0.016) * w / 0.42), (0.49 * k, (y - 0.026 if y < 0.2 else y + 0.026) * w / 0.42), (0.505 * k, (y - 0.02 if y < 0.2 else y + 0.016) * w / 0.42)], at, rot, seg=seg)
    return m


tyre(KIT.add("pl_tyre", sv.Lean(), 120)).collide((1.1, 0.42, 1.1), (0, 0.21, 0))


def rover(m, jack=True):
    """Six-wheel rover with one wheel off and its lid up, 4.6 m long, nose to +Z. `jack` stands under the bare hub;
    leave it out for a rover on a lift."""
    body, cab = paint(ORANGE), paint(CREAM)
    for s in (-1, 1):  # ladder frame
        m.box("steel_dark", (0.12, 0.2, 4.2), (s * 0.5, 0.66, 0), bevel=0.008)
    for z in (-2.0, -0.75, 0.75, 2.0):
        m.box("steel_dark", (1.0, 0.12, 0.12), (0, 0.66, z), bevel=0)
    # tub: floor, sides, nose with an open bay
    m.box(PAINT, (1.66, 0.1, 4.1), (0, 0.8, 0), bevel=0.02, color=body * 0.8)
    for s in (-1, 1):
        m.box(PAINT, (0.1, 0.42, 4.1), (s * 0.8, 1.02, 0), bevel=0.03, color=body)
        m.box(PAINT, (0.3, 0.05, 3.9), (s * 0.98, 1.2, 0), bevel=0.015, color=body * 0.9)  # mudguard
        for z in (-1.98, 1.98):
            m.box("rubber", (0.3, 0.24, 0.015), (s * 0.98, 1.09, z), bevel=0)
        for z in (-0.75, 0.75):
            m.box(PAINT, (0.24, 0.2, 0.06), (s * 0.95, 1.09, z), bevel=0.01, color=body * 0.7)
        m.box("steel_dark", (0.34, 0.04, 0.5), (s * 0.95, 0.56, -0.75 + 0.0), bevel=0.006)  # step
        for z in (-0.95, -0.55):
            m.beam("steel_dark", (s * 0.95, 0.56, z), (s * 0.8, 0.86, z), 0.03)
    m.box(PAINT, (1.6, 0.42, 0.1), (0, 1.02, 2.0), bevel=0.03, color=body)
    m.box(PAINT, (1.6, 0.42, 0.1), (0, 1.02, -2.0), bevel=0.03, color=body)
    for s in (-1, 1):
        m.lathe("steel_dark", [(0, 0), (0.12, 0), (0.135, 0.02), (0.135, 0.06), (0.115, 0.06)], (s * 0.55, 1.08, 2.04), rx(90), seg=24)
        m.lathe("steel_clean", [(0.115, 0.058), (0.07, 0.03), (0, 0.022)][::-1], (s * 0.55, 1.08, 2.04), rx(90), seg=24, crease=80)
        m.sphere("lamp_warm", 0.02, (s * 0.55, 1.08, 2.075), seg=12, rings=8, color=0.05)
        m.box("steel_dark", (0.16, 0.1, 0.02), (s * 0.62, 1.1, -2.055), bevel=0.004)
        m.box("red", (0.14, 0.08, 0.012), (s * 0.62, 1.1, -2.068), bevel=0.003)
    m.tube("steel_dark", sv.smooth_path([(-0.7, 0.72, 2.0), (-0.72, 0.72, 2.24), (-0.5, 0.74, 2.32), (0.5, 0.74, 2.32), (0.72, 0.72, 2.24), (0.7, 0.72, 2.0)], 4), 0.045, 12)
    for i in range(6):
        m.box("black", (0.5, 0.012, 0.008), (0, 0.92 + 0.045 * i, 2.052), bevel=0)
    # cab
    Z0, Z1 = -1.4, 0.36
    m.box(PAINT, (1.62, 0.34, Z1 - Z0), (0, 1.36, (Z0 + Z1) / 2), bevel=0.03, color=cab)
    m.box("glass_dark", (1.42, 0.52, Z1 - Z0 - 0.14), (0, 1.74, (Z0 + Z1) / 2 - 0.02), bevel=0)
    m.box(PAINT, (1.6, 0.09, Z1 - Z0 + 0.02), (0, 2.03, (Z0 + Z1) / 2 - 0.03), bevel=0.035, color=cab)
    for s in (-1, 1):
        for a, b in (((s * 0.76, 1.5, Z1 - 0.03), (s * 0.74, 2.02, Z1 - 0.12)), ((s * 0.76, 1.5, Z0 + 0.05), (s * 0.74, 2.02, Z0 + 0.07)), ((s * 0.755, 1.5, -0.6), (s * 0.735, 2.02, -0.6))):
            m.beam(PAINT, a, b, 0.09, 0.09, color=cab)
        # door: seam, handle, hinges, window rail
        for z in (-0.6, 0.2):
            m.box("black", (0.004, 0.32, 0.008), (s * 0.811, 1.36, z), bevel=0)
        m.box("black", (0.004, 0.008, 0.8), (s * 0.811, 1.21, -0.2), bevel=0)
        sv.grip(m, (s * 0.812, 1.44, -0.5), (s * 0.812, 1.44, -0.34), (s * 0.035, 0, 0), r=0.008)
        for y in (1.28, 1.45):
            m.rod("steel_satin", (s * 0.817, y - 0.03, 0.215), (s * 0.817, y + 0.03, 0.215), 0.011, seg=10, caps=True)
        m.tube("steel_dark", [(s * 0.78, 1.56, 0.3), (s * 0.95, 1.64, 0.36), (s * 0.98, 1.72, 0.36)], 0.012, 8)  # mirror
        m.box("plastic", (0.05, 0.24, 0.16), (s * 1.0, 1.8, 0.36), ry(80 * s), bevel=0.012, color=INK)
        m.rod("steel_dark", (s * 0.62, 2.12, Z0 + 0.1), (s * 0.62, 2.12, Z1 - 0.2), 0.018, seg=10, caps=True)
        for z in (Z0 + 0.2, Z1 - 0.35):
            m.rod("steel_dark", (s * 0.62, 2.06, z), (s * 0.62, 2.12, z), 0.014, seg=8)
    for z in (Z0 + 0.2, (Z0 + Z1) / 2, Z1 - 0.3):
        m.rod("steel_dark", (-0.62, 2.12, z), (0.62, 2.12, z), 0.014, seg=8)
    m.box("grating", (1.24, 0.01, 1.3), (0, 2.129, (Z0 + Z1) / 2 - 0.05), bevel=0)
    pp.toolbox(m, (-0.25, 2.134, -0.75), 90, "#4C5A70")
    sv.jerrycan(m, (0.3, 2.134, -0.9), 0, GREEN)
    sv.hose_coil(m, (0.25, 2.134, -0.35), 0, 0.17, 3)
    m.rod("steel_dark", (0.7, 2.06, Z0 + 0.05), (0.72, 3.0, Z0 - 0.05), 0.006, seg=6)
    # bed behind: spare parts and a tailgate
    m.box("steel_dark", (1.5, 0.02, 0.56), (0, 0.86, -1.68), bevel=0)
    pp.tote(m, (-0.38, 0.87, -1.68), 0, (0.52, 0.28, 0.36), "#2F5A5C", "SEALS")
    pp.carton(m, (0.36, 0.87, -1.7), 5, (0.4, 0.3, 0.34), label="TUBES")
    # engine bay: power cells, a pump and leads, seen under the raised lid
    m.box("black", (1.48, 0.02, 1.5), (0, 0.86, 1.2), bevel=0)
    for i in range(3):
        m.box("plastic", (0.36, 0.24, 0.5), (-0.46 + 0.42 * i, 0.99, 0.82), bevel=0.012, color=(DARK, BLUE, DARK)[i])
        for x in (-0.09, 0.09):
            m.cyl("steel_clean", 0.018, 0.03, (-0.46 + 0.42 * i + x, 1.11, 0.95), seg=12)
        m.box("paper", (0.18, 0.08, 0.001), (-0.46 + 0.42 * i, 1.111, 0.78), rx(-90), bevel=0, color="#C99A2E")
    for i in range(2):
        m.tube("plastic", sv.smooth_path([(-0.37 + 0.42 * i, 1.13, 0.95), (-0.28 + 0.42 * i, 1.2, 0.98), (-0.13 + 0.42 * i, 1.13, 0.95)], 4), 0.011, 7, color=RED)
    pp.armature(m, (0.25, 0.87, 1.5), 90, scale=1.7)
    m.lathe("steel_satin", [(0, 0), (0.16, 0), (0.17, 0.02), (0.17, 0.2), (0.12, 0.25), (0, 0.25)], (-0.36, 0.87, 1.5), seg=26)
    m.tube("rubber", sv.smooth_path([(-0.36, 1.12, 1.5), (-0.34, 1.2, 1.56), (-0.1, 1.16, 1.66), (0.2, 1.1, 1.62), (0.25, 1.05, 1.55)], 4), 0.028, 10)
    # lid on a stay
    q = rx(-58)
    hinge = np.array([0, 1.26, 0.46])
    m.box(PAINT, (1.52, 0.035, 1.5), hinge + q @ np.array([0, 0.0, 0.76]), q, bevel=0.012, color=body)
    for x in (-0.5, 0, 0.5):
        m.box("steel_dark", (0.05, 0.03, 1.36), hinge + q @ np.array([x, -0.03, 0.76]), q, bevel=0)
    for x in (-0.6, 0.6):
        m.rod("steel_satin", hinge + [x - 0.05, 0, 0], hinge + [x + 0.05, 0, 0], 0.02, seg=12, caps=True)
        m.box("steel_dark", (0.07, 0.03, 0.16), hinge + [x, 0, -0.06], bevel=0.004)
    m.rod("steel_satin", (0.7, 1.22, 1.6), hinge + q @ np.array([0.7, -0.02, 1.15]), 0.012, seg=10)
    # legs, hubs, wheels
    for s in (-1, 1):
        for k, z in enumerate((-1.5, 0, 1.5)):
            m.beam("steel", (s * 0.5, 0.62, z - 0.24), (s * 0.84, 0.55, z), 0.07)
            m.beam("steel", (s * 0.5, 0.62, z + 0.24), (s * 0.84, 0.55, z), 0.07)
            m.rod("steel_dark", (s * 0.56, 0.95, z), (s * 0.78, 0.58, z), 0.035, seg=10)
            for t in range(4):
                f = 0.2 + 0.15 * t
                c = np.array([s * 0.56, 0.95, z]) * (1 - f) + np.array([s * 0.78, 0.58, z]) * f
                m.lathe("yellow", [(0.034, -0.012), (0.06, 0), (0.034, 0.012)], c, align_y((s * 0.22, -0.37, 0)), seg=10)
            hub = rz(-90 * s)
            m.cyl("steel_dark", 0.13, 0.1, (s * 0.8, 0.55, z), hub, seg=14)
            m.cyl("steel_satin", 0.05, 0.05 if (s, k) != (1, 2) else 0.12, (s * 0.9, 0.55, z), hub, seg=18)
            if (s, k) == (1, 2):
                for a in range(6):  # bare studs
                    d = hub @ ry(60 * a) @ np.array([0.09, 0, 0])
                    m.rod("steel_clean", d + (s * 0.9, 0.55, z), d + (s * 0.96, 0.55, z), 0.009, seg=8, caps=True)
                continue
            tyre(m, (s * 0.84, 0.55, z), hub, 0.55, 0.36, 22, 12, inside=False)
            c = np.array([s * 0.84, 0.55, z])
            m.lathe("steel", [(0.05, 0.30), (0.1, 0.3), (0.13, 0.22), (0.24, 0.2), (0.29, 0.27), (0.31, 0.33), (0.31, 0.03), (0.28, 0.1), (0.05, 0.12)], c, hub, seg=20)
            m.lathe("steel_dark", [(0, 0.28), (0.07, 0.28), (0.07, 0.315), (0.06, 0.325), (0, 0.325)], c, hub, seg=14)
            for a in range(6):
                sv.bolt(m, c + hub @ (ry(60 * a) @ np.array([0.15, 0.215, 0])), hub, 0.014)
    if jack:  # bottle jack on a plank under the bare corner
        m.box("timber", (0.42, 0.05, 0.3), (0.62, 0.025, 1.5), bevel=0.004)
        m.cyl("yellow", 0.09, 0.03, (0.62, 0.05, 1.5), seg=20)
        m.cyl("yellow", 0.055, 0.24, (0.62, 0.08, 1.5), seg=20, bevel=0.006)
        m.cyl("steel_clean", 0.03, 0.2, (0.62, 0.32, 1.5), seg=14)
        m.cyl("steel_dark", 0.05, 0.03, (0.62, 0.5, 1.5), seg=14)
        m.rod("steel_satin", (0.64, 0.107, 1.51), (1.15, 0.3, 1.75), 0.012, seg=10, caps=True)
    m.text("paint_white", "17", 0.22, (0, 1.42 - 0.06, -1.402), ry(180), 0.003)
    m.collide((1.7, 0.75, 4.2), (0, 0.88, 0)).collide((1.62, 0.84, 1.76), (0, 1.66, -0.52)).collide((1.2, 0.3, 1.2), (0, 2.22, -0.6))
    m.collide((1.52, 0.1, 1.5), hinge + q @ np.array([0, 0, 0.76]), q)
    for s in (-1, 1):
        for k, z in enumerate((-1.5, 0, 1.5)):
            if (s, k) != (1, 2):
                m.collide((0.4, 1.06, 0.78), (s * 1.0, 0.55, z)).collide((0.4, 0.6, 1.06), (s * 1.0, 0.55, z))
        m.collide((0.34, 0.12, 3.9), (s * 0.98, 1.2, 0))
    if jack:
        m.collide((0.42, 0.6, 0.3), (0.62, 0.3, 1.5))


rover(KIT.add("pl_rover", sv.Lean(), 250))
rover(KIT.add("pl_rover_up", sv.Lean(), 250), False)


@piece(far=400)
def pl_rib(m):
    """Half a ship's frame stood up as an arch, 12 m wide, 7 m high."""
    pts = [(6.0 * math.cos(t), 7.0 * math.sin(t)) for t in np.linspace(0, math.pi, 15)]
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        m.beam("rust", (x0, y0, 0), (x1, y1, 0), 0.34, 0.22)
        m.beam("steel_dark", (x0 * 0.92, y0 * 0.92, 0), (x1 * 0.92, y1 * 0.92, 0), 0.08)
        m.beam("steel_dark", (x0 * 0.92, y0 * 0.92, 0), (x1, y1, 0), 0.06)
    for s in (-1, 1):
        m.box("steel_dark", (1.1, 0.05, 0.9), (s * 5.85, 0.025, 0), bevel=0.006)
        for x in (-0.42, 0.42):
            for z in (-0.35, 0.35):
                sv.bolt(m, (s * 5.85 + x, 0.05, z), r=0.03)
        m.beam("steel_dark", (s * 5.8, 0.05, -0.4), (s * 5.92, 0.9, -0.1), 0.09)
        m.beam("steel_dark", (s * 5.8, 0.05, 0.4), (s * 5.92, 0.9, 0.1), 0.09)
        m.collide((0.6, 3.0, 0.5), (s * 5.85, 1.5, 0))


@piece()
def pl_tower_crane(m):
    """Yard crane: 24 m mast, jib along +X, a claw hanging at 14 m out. The ladder up its -Z side is the site's to add."""
    t = Mesh()
    lattice(t, 0.8, 24, mat="yellow", chord=0.16, web=0.08, bays=12, seed=4, solid=False)
    m.merge(t, (0, 12, 0), rx(-90))
    m.box("steel_dark", (3.4, 0.8, 3.4), (0, 0.4, 0), bevel=0.05, solid=True)
    m.box(PAINT, (1.7, 1.9, 1.7), (1.9, 22.6, 0.3), bevel=0.08, color=paint(GREEN))
    m.box("glass_dark", (0.05, 1.0, 1.4), (2.76, 22.9, 0.3), bevel=0)
    for y in (21.85, 23.3):  # brackets the cab hangs from
        for z in (-0.45, 0.75):
            m.box("steel_dark", (0.5, 0.14, 0.14), (0.95, y, z), bevel=0.01)
    for y, z in ((24.2, -0.6), (24.2, 0.6), (25.4, 0)):
        m.box("yellow", (30, 0.16, 0.16), (9, y, z), bevel=0)
    for i in range(20):
        x = -6 + 1.5 * i
        for z in (-0.6, 0.6):
            m.beam("yellow", (x, 24.2, z), (x + 0.75, 25.4, 0), 0.07)
            m.beam("yellow", (x + 0.75, 25.4, 0), (x + 1.5, 24.2, z), 0.07)
    m.box("concrete", (2.4, 1.6, 1.6), (-4.6, 23.33, 0), bevel=0.05)
    for x in (-5.4, -3.8):
        for z in (-0.6, 0.6):
            m.box("steel_dark", (0.14, 0.4, 0.14), (x, 24.1, z), bevel=0)
    m.box("steel_dark", (0.9, 0.35, 1.5), (14, 24.05, 0), bevel=0.02)  # trolley
    m.box("yellow", (1.9, 1.4, 1.9), (0, 24.45, 0), bevel=0.05)  # slewing head
    m.rod("steel", (0, 24, 0), (0, 28, 0), 0.1)
    for x in (-5.5, 16):
        m.rod("steel_dark", (0, 28, 0), (x, 25.4, 0), 0.04, seg=5)
    for z in (-0.1, 0.1):
        m.rod("black", (14, 24.2, z), (14, 9.6, z), 0.025, seg=8)
    m.cyl("red", 0.35, 0.6, (14, 9.0, 0), seg=28, bevel=0.04)
    for i in range(5):
        q = ry(72 * i)
        for (r0, y0), (r1, y1) in zip(((0.25, 9.0), (0.95, 8.5), (0.9, 7.6)), ((0.95, 8.5), (0.9, 7.6), (0.2, 7.1))):
            m.beam("rust", q @ np.array([r0, y0, 0]) + [14, 0, 0], q @ np.array([r1, y1, 0]) + [14, 0, 0], 0.26, 0.15)
    m.collide((1.7, 23.2, 1.7), (0, 12.4, 0)).collide((30, 1.4, 1.4), (9, 24.8, 0))


@piece(far=300)
def pl_press(m):
    """Scrap press, 5 x 3.4 m, 5 m high, a cube half out of its mouth (+Z). Worked from the pedestal at +X."""
    for x in (-2.2, 2.2):
        for z in (-1.4, 1.4):
            m.box("yellow", (0.5, 3.7, 0.5), (x, 2.44, z), bevel=0.04)
            m.box("steel_dark", (0.7, 0.06, 0.7), (x, 0.62, z), bevel=0.01)
            for a in (-0.28, 0.28):
                for b in (-0.28, 0.28):
                    sv.bolt(m, (x + a, 0.65, z + b), r=0.03)
    m.box("steel_dark", (5, 0.6, 3.4), (0, 0.3, 0), bevel=0.05)
    for i in range(16):  # hazard edge of the bed
        m.box("yellow" if i % 2 else "black", (0.225, 0.16, 0.02), (-1.69 + 0.225 * i, 0.46, 1.7), bevel=0)
    m.box(PAINT, (5, 0.9, 3.4), (0, 4.7, 0), bevel=0.06, color=paint(ORANGE))
    for s in (-1, 1):
        m.box(PAINT, (4.6, 0.08, 0.06), (0, 4.36, s * 1.71), bevel=0.01, color=paint(ORANGE, 0.7))
    m.box("steel", (3.6, 0.42, 2.6), (0, 2.92, 0), bevel=0.04)
    m.box("steel_dark", (3.4, 0.12, 2.4), (0, 2.66, 0), bevel=0.02)
    for i in range(5):  # ribs over the platen
        m.box("steel_dark", (0.06, 0.18, 2.2), (-1.5 + 0.75 * i, 3.2, 0), bevel=0)
    for x in (-1.1, 1.1):
        m.cyl("steel_bright", 0.22, 1.1, (x, 3.1, 0), seg=32)
        m.lathe("steel_dark", [(0.225, 3.12), (0.36, 3.12), (0.36, 3.2), (0.28, 3.26), (0.225, 3.26)], (x, 0, 0), seg=32)
        m.lathe("steel_dark", [(0.225, 3.95), (0.34, 3.95), (0.38, 4.0), (0.38, 4.28), (0.225, 4.28)], (x, 0, 0), seg=32)
        m.tube("rubber", sv.smooth_path([(x, 4.1, 0.36), (x, 4.08, 0.6), (x * 1.3, 3.9, 0.9), (x * 1.7, 4.1, 1.1), (x * 1.75, 4.3, 1.1)], 5), 0.04, 10)
    for s in (-1, 1):
        m.box("rust", (0.15, 2.3, 2.6), (s * 1.95, 1.75, 0), bevel=0.01)
        for z in (-0.8, 0, 0.8):
            m.box("rust", (0.1, 2.2, 0.12), (s * 2.07, 1.75, z), bevel=0)
    t = cube(Mesh(), 9)
    m.merge(t, (0, 0.6, 0.35))
    hand(m, "HANDS OUT", 0.5, (0, 4.5, 1.7), seed=4)
    # power pack behind and the control pedestal
    m.box(PAINT, (1.6, 1.2, 0.7), (0, 1.2, -1.5), bevel=0.03, color=paint(GREEN))
    m.cyl("steel_satin", 0.24, 0.9, (-0.45, 2.03, -1.5), rz(-90), seg=26)
    for x in (-0.3, 0.3):
        m.box("steel_dark", (0.08, 0.12, 0.4), (x, 1.84, -1.5), bevel=0.004)
    for x in (-0.5, 0.5):
        m.tube("steel_satin", sv.smooth_path([(x, 1.7, -1.7), (x, 2.0, -1.76), (x, 4.2, -1.76), (x, 4.4, -1.68)], 4), 0.035, 10)
    P = np.array([3.05, 0, 0.95])
    m.box("steel_dark", (0.5, 0.03, 0.44), P + [0, 0.015, 0], bevel=0.004)
    m.box("yellow", (0.36, 0.98, 0.26), P + [0, 0.52, 0], bevel=0.02)
    r = rx(35)
    m.box("yellow", (0.52, 0.05, 0.36), P + [0, 1.05, 0.02], r, bevel=0.012)
    for i, c in enumerate((GREEN, OCHRE, RED)):
        at = P + [0, 1.05, 0.02] + r @ np.array([-0.15 + 0.15 * i, 0.025, 0.07])
        m.cyl("steel_satin", 0.045, 0.01, at, r, seg=22)
        m.cyl("plastic", 0.034, 0.035, at, r, seg=20, bevel=0.006, color=c)
        m.text("plastic", ("DOWN", "UP", "STOP")[i], 0.022, P + [0, 1.05, 0.02] + r @ np.array([-0.15 + 0.15 * i, 0.0255, 0.155]), r @ rx(-90), 0.0006, color=INK)
    sv.screen(m, "patch_press", (0.34, 0.2), P + [0, 1.3, -0.08], rx(-12), color=DARK)
    m.box("steel_dark", (0.08, 0.3, 0.04), P + [0, 1.18, -0.15], bevel=0.004)
    m.tube("rubber", sv.smooth_path([P + [-0.18, 0.2, 0], P + [-0.35, 0.1, 0], P + [-0.6, 0.2, 0]], 4), 0.03, 10)
    m.collide((0.5, 1.4, 0.4), P + [0, 0.7, 0])
    for s in (-1, 1):
        m.collide((0.55, 5.1, 3.4), (s * 2.22, 2.55, 0))
    m.collide((5, 2.6, 3.4), (0, 3.85, 0)).collide((4, 0.6, 3.4), (0, 0.3, 0)).collide((1.6, 1.6, 1.6), (0, 1.4, 0.35)).collide((4, 2.2, 0.8), (0, 1.6, -1.4))


# ---------------------------------------------------------------- farm
@piece()
def pl_glass_4(m):
    """4 m of greenhouse, 3 m radius, along Z: cockpit canopies riveted edge to edge."""
    barrel(m, 3.0, -2, 2, "glass", rib="white", every=2.0, seg=24)
    for s in (-1, 1):
        m.box(PAINT, (0.12, 0.7, 4), (s * 3.0, 0.3, 0), bevel=0.01, color=paint(GREEN))
        m.box("steel", (0.2, 0.03, 4), (s * 3.0, 0.665, 0), bevel=0.004)
        for z in (-1.5, -0.5, 0.5, 1.5):
            m.box("steel_dark", (0.03, 0.6, 0.08), (s * 2.93, 0.33, z), bevel=0)
            sv.bolt(m, (s * 2.912, 0.5, z), rz(90 * s), 0.014)
        for deg in (30, 60):
            a = math.radians(deg)
            m.box("steel", (0.05, 0.05, 4), (s * 2.97 * math.cos(a), 2.97 * math.sin(a), 0), rz(s * (deg if s > 0 else deg)), bevel=0)
    m.box("steel", (0.08, 0.08, 4), (0, 2.95, 0), bevel=0)
    for z in (-1.95, 0, 1.95):  # shoes the ribs stand in
        for s in (-1, 1):
            m.box("steel_dark", (0.23, 0.16, 0.18), (s * 2.97, 0.08, z), bevel=0.006)


def bed(m, seed, kind):
    """Raised planting bed 1.3 x 3.8 m along Z, in a split fuel tank. kind: greens, toms, corn, squash or peppers."""
    g = np.random.default_rng(seed)
    col = pick(g, seed)
    # the tank: half a drum lying along Z, on three cradles
    t = np.radians(np.linspace(180, 360, 13))
    prof = [(0.64 * math.cos(a), 0.52 + 0.42 * math.sin(a)) for a in t]
    m.sheet(PAINT, lambda u, v: (*prof[int(round(u * 12))], -1.9 + 3.8 * v), 12, 1, color=col, both=False)
    for z in (-1.9, 1.9):
        m.prism(PAINT, [(x, -y) for x, y in prof], 0.012, (0, 0, z - 0.006), rx(90), color=col * 0.9)
    for s in (-1, 1):
        m.rod("steel_satin", (s * 0.645, 0.52, -1.92), (s * 0.645, 0.52, 1.92), 0.022, seg=8, caps=True)
        m.rod("steel_satin", (-0.645, 0.52, s * 1.905), (0.645, 0.52, s * 1.905), 0.022, seg=8, caps=True)
    for z in (-1.4, 0, 1.4):
        for s in (-1, 1):
            m.beam("steel_dark", (s * 0.58, 0.0, z), (s * 0.44, 0.24, z), 0.06)
        m.box("steel_dark", (1.24, 0.05, 0.06), (0, 0.075, z), bevel=0)
    m.sheet("clay", lambda u, v: (0.62 - 1.24 * u, 0.475 + 0.012 * math.sin(23 * u + 9 * v) + 0.012 * math.sin(41 * v), -1.89 + 3.78 * v), 6, 16, color=0.3, both=False)
    m.rod("plastic", (0, 0.5, -1.88), (0, 0.5, 1.88), 0.012, seg=6, caps=True, color=INK)  # drip line
    soil = 0.48

    def leaf(at, yaw, L, w, up, droop, c, fold=0.25):
        d, side = np.array([math.cos(yaw), 0, math.sin(yaw)]), np.array([-math.sin(yaw), 0, math.cos(yaw)])
        f = lambda u, v: np.asarray(at) + d * L * u + [0, L * (up * u - droop * u * u) + fold * w * abs(2 * v - 1) * math.sin(math.pi * min(u * 1.1, 1)), 0] + side * (2 * v - 1) * w * (math.sin(math.pi * (0.06 + 0.92 * u) ** 0.8) + 0.02)
        m.sheet("leaf", f, 3, 2, color=lambda u, v: _rgb(1.0) * c * (1.25 if abs(v - 0.5) < 0.1 else 1.0), both=False)

    green = lambda: np.array([0.85, 1.0, 0.7]) * g.uniform(0.7, 1.15)
    if kind == "greens":  # leafy heads in three rows
        for i in range(3):
            for j in range(9):
                x, z = -0.4 + 0.4 * i + g.normal(0, 0.015), -1.66 + 0.415 * j + g.normal(0, 0.015)
                c, k = green() * ([1, 1, 1] if i != 1 else [1.5, 1.2, 1.0]), g.uniform(0.85, 1.15)
                for n in range(9):
                    inner = n > 5
                    leaf((x, soil - 0.015, z), n * 2.4 + g.random(), (0.12 if inner else 0.2) * k, (0.055 if inner else 0.075) * k, 1.5 if inner else 0.75, 0.6, c * (1.2 if inner else 0.95), 0.5)
    elif kind in ("toms", "peppers"):
        for i in range(2):
            for j in range(6):
                x, z = -0.28 + 0.56 * i, -1.6 + 0.64 * j
                h = g.uniform(0.85, 1.05) if kind == "toms" else g.uniform(0.5, 0.62)
                m.rod("timber_pale", (x + 0.03, soil - 0.03, z), (x + 0.03, soil + h + 0.1, z), 0.008, seg=6)
                m.rod("leaf", (x, soil - 0.02, z), (x + 0.02, soil + h, z), 0.009, seg=6, color=0.8)
                for n in range(10):
                    y = soil + h * (0.15 + 0.085 * n)
                    leaf((x, y, z), n * 2.4 + i, g.uniform(0.16, 0.24) * (1.1 - 0.05 * n), 0.05, 0.5, 0.75, green())
                for n in range(4):
                    a, y = g.random() * 6.28, soil + h * g.uniform(0.25, 0.8)
                    at = np.array([x + 0.07 * math.cos(a), y, z + 0.07 * math.sin(a)])
                    if kind == "toms":
                        m.sphere("skin_fruit", 0.035, at, seg=10, rings=6, squash=0.88, color=["#B03A22", "#B03A22", "#C98A2E", "#7E8E3A"][n])
                    else:
                        m.lathe("skin_fruit", [(0, -0.11), (0.012, -0.095), (0.026, -0.04), (0.029, -0.008), (0.018, 0.004), (0, 0)], at, seg=10, color=["#B03A22", "#C98A2E", "#5E7A2E", "#B03A22"][n], crease=80)
                    m.rod("leaf", at + [0, 0.0, 0], (x, y + 0.06, z), 0.003, seg=4, color=0.8)
    elif kind == "corn":
        for i in range(2):
            for j in range(8):
                x, z = -0.28 + 0.56 * i, -1.68 + 0.48 * j
                h = g.uniform(1.15, 1.4)
                m.cyl("leaf", 0.014, h, (x, soil - 0.02, z), seg=7, r2=0.007, color=0.95)
                for n in range(7):
                    leaf((x, soil + h * (0.12 + 0.12 * n), z), n * math.pi + 0.5 * g.random(), 0.42, 0.028, 1.0, 1.25, green() * [1.1, 1.05, 0.8])
                for n in range(2):
                    a = n * math.pi + 1.4
                    q = align_y((math.cos(a) * 0.35, 1, math.sin(a) * 0.35))
                    m.lathe("leaf", [(0, 0), (0.02, 0.02), (0.026, 0.08), (0.016, 0.16), (0, 0.18)], (x + 0.015 * math.cos(a), soil + h * (0.42 + 0.13 * n), z + 0.015 * math.sin(a)), q, seg=8, color=1.35, crease=80)
                    m.lathe("skin_fruit", [(0.012, 0.15), (0.013, 0.18), (0, 0.2)], (x + 0.015 * math.cos(a), soil + h * (0.42 + 0.13 * n), z + 0.015 * math.sin(a)), q, seg=8, color="#D9A033")
                for n in range(5):
                    a = n * 1.2566
                    m.rod("leaf", (x, soil + h - 0.03, z), (x + 0.06 * math.cos(a), soil + h + 0.12, z + 0.06 * math.sin(a)), 0.003, seg=4, color=(1.8, 1.5, 0.9))
    else:  # squash: broad leaves on stalks over sprawling fruit
        for i in range(2):
            for j in range(5):
                x, z = -0.28 + 0.56 * i + g.normal(0, 0.03), -1.5 + 0.75 * j + g.normal(0, 0.05)
                for n in range(7):
                    a = n * 2.4 + g.random()
                    e = np.array([x + 0.17 * math.cos(a), soil + g.uniform(0.22, 0.4), z + 0.17 * math.sin(a)])
                    m.rod("leaf", (x, soil - 0.03, z), e, 0.007, seg=5, color=1.2)
                    leaf(e - [0.07 * math.cos(a), 0, 0.07 * math.sin(a)], a, 0.25, 0.115, 0.15, 0.35, green(), 0.3)
                for n in range(2):
                    a = 1.2 + n * 2.9 + i
                    r = g.uniform(0.07, 0.1)
                    at = (x + 0.22 * math.cos(a), soil + r * 0.62, z + 0.22 * math.sin(a))
                    m.lathe("skin_fruit", [(0, -r * 0.72), (r * 0.7, -r * 0.6), (r, 0), (r * 0.7, r * 0.55), (r * 0.2, r * 0.62), (0, r * 0.5)], at, seg=14, color=("#D9A033", "#C27A2A")[n], crease=80)
                    m.rod("leaf", np.array(at) + [0, r * 0.5, 0], np.array(at) + [0.02, r * 0.95, 0], 0.01, seg=6, color=0.7)
    m.collide((1.3, 0.9, 3.8), (0, 0.45, 0))


for _i, (_n, _k) in enumerate((("greens", "greens"), ("red", "toms"), ("gold", "squash"), ("corn", "corn"), ("peppers", "peppers"))):
    bed(KIT.add(f"pl_bed_{_n}", sv.Lean(), 90), _i + 1, _k)


@piece()
def pl_wind_pump(m):
    """Many-bladed wind pump on a 9 m lattice, blades to +Z, its rod working a pump at the foot."""
    for a in range(4):
        q = ry(90 * a + 45)
        m.beam("steel", q @ np.array([1.5, 0, 0]), q @ np.array([0.25, 9, 0]), 0.1)
        m.box("concrete", (0.5, 0.16, 0.5), q @ np.array([1.5, 0.06, 0]), q, bevel=0.02)
        for k in range(4):
            r0, r1 = 1.5 - 1.25 * k / 4, 1.5 - 1.25 * (k + 1) / 4
            n = ry(90) @ q
            m.beam("steel", q @ np.array([r0 - 0.02, 2.25 * k + 0.05, 0]), n @ np.array([r1 - 0.02, 2.25 * (k + 1), 0]), 0.05)
            m.beam("steel", n @ np.array([r0 + 0.03, 2.25 * k + 0.05, 0]), q @ np.array([r1 + 0.03, 2.25 * (k + 1), 0]), 0.05)
            if k:
                m.beam("steel", q @ np.array([r0, 2.25 * k, 0]), n @ np.array([r0, 2.25 * k, 0]), 0.05)
    m.box("steel_dark", (0.5, 0.06, 0.5), (0, 9.0, 0), ry(0), bevel=0.01)
    m.cyl("steel_dark", 0.12, 0.2, (0, 9.0, 0), seg=20)
    m.box(PAINT, (0.36, 0.34, 0.9), (0, 9.3, 0.05), bevel=0.05, color=paint(ORANGE))
    m.cyl("steel_dark", 0.07, 0.5, (0, 9.3, 0.45), rx(90), seg=18)
    m.lathe("steel_dark", [(0, 0), (0.24, 0), (0.24, 0.05), (0.12, 0.09), (0.1, 0.2), (0, 0.22)], (0, 9.3, 0.72), rx(90), seg=24)
    for i in range(18):
        q = rz(20 * i)
        c = np.array([0, 9.3, 0.8])
        m.sheet(PAINT, lambda u, v: c + q @ np.array([(u - 0.5) * (0.24 + 0.24 * v), 0.62 + 1.38 * v, (u - 0.5) * 0.2 + 0.06 * (4 * (u - 0.5) ** 2)]), 4, 1, color=paint([CREAM, ORANGE, GREY][i % 3]))
        m.rod("steel", c + q @ np.array([0, 0.1, -0.02]), c + q @ np.array([0, 1.96, -0.015]), 0.014, seg=6)
    for rr in (0.75, 1.75):
        m.lathe("steel", [(rr, -0.03), (rr + 0.035, -0.03), (rr + 0.035, 0.03), (rr, 0.03), (rr, -0.03)], (0, 9.3, 0.77), rx(90), seg=36)
    m.beam("steel", (0, 9.3, -0.38), (0, 9.36, -2.0), 0.06)
    m.prism(PAINT, [(-1.5, -8.95), (-2.7, -8.7), (-2.7, -10.0), (-1.5, -9.7)], 0.02, (-0.01, 0, 0), np.column_stack([(0, 0, 1), (1, 0, 0), (0, -1, 0)]).astype(float), color=paint(GREEN))
    m.rod("steel_satin", (0, 1.15, 0), (0, 9.1, 0), 0.02, seg=8)
    m.cyl(PAINT, 0.13, 0.9, (0, 0.1, 0), seg=22, color=paint(RED), bevel=0.02)
    m.cyl("steel_dark", 0.2, 0.1, seg=22)
    m.cyl("steel_dark", 0.05, 0.2, (0, 1.0, 0), seg=16)
    m.tube("steel_dark", sv.smooth_path([(0, 0.8, 0.1), (0, 0.8, 0.3), (0, 0.6, 0.42), (0, 0.05, 0.42), (0, -0.1, 0.42)], 4), 0.045, 12)
    m.lathe("steel_dark", [(0.046, 0), (0.1, 0), (0.1, 0.02), (0.046, 0.03)], (0, 0, 0.42), seg=18)
    m.collide((2.0, 9, 2.0), (0, 4.5, 0))


@piece()
def pl_water_tower(m):
    """Round tank off a gas skimmer on four legs, 12 m, with a ladder and a tap at the foot (+Z)."""
    for a in range(4):
        q = ry(90 * a + 45)
        m.beam("yellow", q @ np.array([3.1, 0, 0]), q @ np.array([2.2, 7.35, 0]), 0.26, bevel=0.02)
        m.box("steel_dark", (0.6, 0.05, 0.6), q @ np.array([3.1, 0.025, 0]), q, bevel=0.008)
        for x in (-0.23, 0.23):
            for z in (-0.23, 0.23):
                sv.bolt(m, q @ np.array([3.1 + x, 0.05, z]), r=0.026)
        n = ry(90) @ q
        m.beam("rust", q @ np.array([3.05, 0.6, 0]), n @ np.array([2.35, 6.6, 0]), 0.09)
        m.beam("rust", n @ np.array([2.92, 0.6, 0]), q @ np.array([2.22, 6.6, 0]), 0.09)
        m.beam("yellow", q @ np.array([2.24, 6.9, 0]), n @ np.array([2.24, 6.9, 0]), 0.14)
        m.box("yellow", (0.6, 0.5, 0.36), q @ np.array([2.2, 7.3, 0]), q @ rz(-38), bevel=0.02)  # shoe welded to the tank
        m.collide((0.5, 7.2, 0.5), q @ np.array([2.65, 3.6, 0]))
    m.sphere(PAINT, 3.0, (0, 9.2, 0), seg=48, rings=28, squash=0.92, color=paint(CREAM))
    m.lathe("rust", [(3.0, -0.12), (3.09, -0.12), (3.09, 0.12), (3.0, 0.12)], (0, 9.2, 0), seg=48)
    for a in range(24):
        t = math.radians(15 * a + 7)
        sv.bolt(m, (3.09 * math.cos(t), 9.2, 3.09 * math.sin(t)), ry(-15 * a - 7) @ rz(-90), 0.028)
    m.cyl("rust", 0.42, 0.16, (0, 11.9, 0), seg=26, bevel=0.02)
    m.cyl("steel_dark", 0.05, 0.4, (0.6, 11.75, 0), seg=14)
    m.cyl("steel", 0.16, 6.75, seg=26)
    for y in (0.02, 2.4, 4.8):
        m.lathe("steel_dark", [(0.16, 0), (0.24, 0), (0.24, 0.05), (0.16, 0.05)], (0, y, 0), seg=24)
    # tap stand
    m.box("red", (0.5, 0.86, 0.26), (0, 0.45, 0.34), bevel=0.03)
    sv.dial(m, (0, 0.72, 0.47), r=0.07, needle=20)
    m.tube("steel_satin", sv.smooth_path([(0, 0.5, 0.46), (0, 0.5, 0.6), (0, 0.46, 0.68), (0, 0.38, 0.69)], 4), 0.025, 12)
    m.rod("steel_satin", (0, 0.5, 0.56), (0, 0.597, 0.56), 0.012, seg=10)
    sv.handwheel(m, (0, 0.6, 0.56), r=0.05, color=BLUE)
    m.lathe("steel_satin", [(0, 0.012), (0.13, 0.012), (0.15, 0), (0.165, 0.25), (0.17, 0.25), (0.155, 0.02), (0, 0.02)], (0, 0, 0.7), seg=26)  # bucket
    # ladder up one leg
    q = ry(-45)
    f = lambda x, y, z: q @ np.array([3.1 - 0.9 * y / 7.35 + x, y, z])
    for z in (-0.2, 0.2):
        m.rod("steel_dark", f(0.28, 0.1, z), f(0.28, 7.3, z), 0.02, seg=10, caps=True)
        for y in (0.6, 3.6, 6.6):
            m.beam("steel_dark", f(0.1, y, z * 0.6), f(0.28, y, z), 0.03)
    for i in range(24):
        m.rod("steel_dark", f(0.28, 0.3 + 0.29 * i, -0.2), f(0.28, 0.3 + 0.29 * i, 0.2), 0.013, seg=8)
    m.collide((5.2, 5.4, 5.2), (0, 9.2, 0)).collide((0.6, 3, 0.8), (0, 1.5, 0.15))


# ---------------------------------------------------------------- cold places
@piece(far=80)
def pl_stove(m):
    """Stove made from a small rocket bell, 2 m, with a hot grate to +Z. Add sv.flue() from y = 2 to the ceiling."""
    bell = [(0.92, 0.1), (0.86, 0.22), (0.72, 0.5), (0.55, 0.85), (0.4, 1.13), (0.28, 1.36), (0.2, 1.52), (0.19, 1.62)]
    m.lathe("rust", bell, seg=44, crease=80)
    for y in (0.36, 0.72, 1.1):
        k = np.interp(y, [b for _, b in bell], [a for a, _ in bell])
        m.lathe("rust", [(k, y - 0.02), (k + 0.016, y), (k - 0.004, y + 0.02)], seg=44, color=0.8)
    m.lathe("steel", [(0.9, 0.05), (0.97, 0.05), (0.98, 0.08), (0.97, 0.115), (0.9, 0.12)], seg=44)
    m.lathe("steel_dark", [(0, 0.012), (0.98, 0.012), (1.0, 0.0), (1.02, 0.008), (1.02, 0.03), (0.98, 0.03), (0.9, 0.05)], seg=44)  # hearth plate
    m.cyl("rust", 0.19, 0.4, (0, 1.6, 0), seg=28, caps=False)
    m.lathe("steel_dark", [(0.19, 1.6), (0.25, 1.6), (0.25, 1.64), (0.19, 1.66)], seg=30)
    for a in range(8):
        sv.bolt(m, (0.222 * math.cos(a * 0.785), 1.645, 0.222 * math.sin(a * 0.785)), r=0.01)
    # damper
    m.rod("steel_satin", (0.15, 1.82, 0), (0.29, 1.82, 0), 0.008, seg=8)
    m.sphere("steel_satin", 0.022, (0.3, 1.82, 0), seg=12, rings=6)
    # fire door, hinged on the left, a slotted front with the fire behind it
    r = rx(-27)
    p = lambda x, y, z: np.array([0, 0.46, 0.72]) + r @ np.array([x, y, z])
    m.box("black", (0.62, 0.46, 0.2), p(0, 0, -0.03), r, bevel=0.01)
    m.box("glow_hot", (0.44, 0.26, 0.004), p(0, 0.02, 0.073), r, bevel=0, color=0.75)
    for a, b, c, d in ((-0.29, -0.2, -0.2, 0.2), (0.2, 0.29, -0.2, 0.2), (-0.2, 0.2, 0.13, 0.2), (-0.2, 0.2, -0.2, -0.09)):
        m.box("black", (b - a, d - c, 0.03), p((a + b) / 2, (c + d) / 2, 0.088), r, bevel=0.004)
    for i in range(6):
        m.box("black", (0.022, 0.24, 0.02), p(-0.165 + 0.066 * i, 0.02, 0.086), r, bevel=0.003)
    for y in (-0.13, 0.13):
        m.rod("steel_satin", p(-0.3, y - 0.035, 0.1), p(-0.3, y + 0.035, 0.1), 0.012, seg=12, caps=True)
    m.tube("steel_satin", [p(0.25, 0.0, 0.1), p(0.25, 0.0, 0.14), p(0.25, -0.02, 0.15), p(0.25, -0.12, 0.15)], 0.009, 8)
    m.box("steel_dark", (0.5, 0.03, 0.2), (0, 0.13, 0.96), bevel=0.004)  # ash shelf
    # hob ring with a kettle on it
    m.lathe("steel_dark", [(0.44, 1.02), (0.62, 1.02), (0.63, 1.03), (0.62, 1.045), (0.42, 1.045)], seg=40)
    for a in range(3):
        d = ry(120 * a + 20)
        m.beam("steel_dark", d @ np.array([0.6, 1.03, 0]), d @ np.array([0.54, 0.84, 0]), 0.03)
    pp.kettle(m, (0.53, 1.045, 0.1), -30, "#2F5A5C")
    sv.solid_round(m, ((0.98, 0, 0.12), (0.84, 0.12, 0.45), (0.66, 0.45, 0.8), (0.5, 0.8, 1.15), (0.3, 1.15, 2.0)))


@piece(far=200)
def pl_drift(m):
    """Wind-packed snow or dust, about 7 x 4 m and 1.1 m high. Tint it to suit the moon."""
    g = np.random.default_rng(2)
    a = g.uniform(0, 6.28, 6)

    def f(u, v):
        t, d = 2 * math.pi * u, v
        r = 1 + 0.12 * math.sin(2 * t + a[0]) + 0.08 * math.sin(3 * t + a[1])
        x, z = 3.5 * r * d * math.cos(t), 2.0 * r * d * math.sin(t)
        lump = 0.10 * math.sin(1.9 * x + a[2]) * math.sin(2.3 * z + a[3]) + 0.05 * math.sin(4.1 * x - 2.2 * z + a[4])
        return x + 0.9 * (1 - d * d), 1.0 * (1 - d * d) ** 2 + lump * (1 - d * d) - 0.12, z      # a soft crest and a long foot, steeper on the lee side

    q = Mesh().sheet(ICE["mat"], lambda u, v: f(-u, v), 44, 14, color=ICE["color"], both=False)
    m.merge(lay(q))
    for d in (0.2, 0.35, 0.47, 0.58, 0.68, 0.79):       # steps that follow the crest, which lies to one side
        top = (1 - d * d) ** 2 - 0.12
        m.collide((6.4 * d, 0.3 + top, 3.7 * d), (0.9 * (1 - d * d), (top - 0.3) / 2, 0))


@piece()
def pl_balloon(m):
    """Weather balloon on 16 m of line."""
    m.lathe(PAINT, [(0, 14.2), (0.35, 14.3), (1.2, 15.2), (1.75, 16.4), (1.8, 17.2), (1.4, 18.3), (0.7, 18.9), (0, 19.0)], seg=36, crease=60, color=paint(ORANGE, 0.95))
    for i in range(8):
        q = ry(45 * i)
        m.tube(PAINT, [q @ np.array([r, y, 0]) for r, y in ((0.36, 14.3), (1.22, 15.2), (1.78, 16.4), (1.83, 17.2), (1.42, 18.3), (0.7, 18.92))], 0.03, seg=8, color=paint(CREAM))
    m.rod("black", (0, 0.55, 0), (0, 14.25, 0), 0.012, seg=6)
    m.box("plastic", (0.44, 0.34, 0.44), (0, 12.8, 0), bevel=0.02, color=CREAM)
    m.box("glass_dark", (0.2, 0.14, 0.01), (0, 12.82, 0.2225), bevel=0)
    m.sphere("lamp_red", 0.06, (0, 12.58, 0.1), seg=14, rings=8)
    # winch: a skid, two cheeks, a drum of line with a crank, a block to lead the line up
    m.box("steel_dark", (0.9, 0.05, 0.7), (0, 0.025, 0), bevel=0.006)
    for x in (-0.36, 0.36):
        for z in (-0.28, 0.28):
            sv.bolt(m, (x * 1.12, 0.05, z), r=0.014)
        m.prism("yellow", [(-0.2, 0), (0.2, 0), (0.12, 0.5), (-0.12, 0.5)], 0.02, (x - 0.01, 0.05, 0), sv.SIDE)
    m.rod("steel_satin", (-0.4, 0.36, 0), (0.46, 0.36, 0), 0.02, seg=14, caps=True)
    m.lathe("steel_dark", [(0.03, 0.02), (0.18, 0.02), (0.18, 0.035), (0.1, 0.04), (0.1, 0.5), (0.18, 0.505), (0.18, 0.52), (0.03, 0.52)], (-0.27, 0.36, 0), rz(-90), seg=30)
    for i in range(9):
        m.lathe("plastic", [(0.13, -0.022), (0.145, 0), (0.13, 0.022)], (-0.208 + 0.052 * i, 0.36, 0), rz(-90), seg=22, color=INK)
    m.beam("steel_satin", (0.45, 0.36, 0), (0.45, 0.12, 0.08), 0.03, 0.012)
    m.rod("plastic", (0.45, 0.12, 0.08), (0.57, 0.12, 0.08), 0.017, seg=12, caps=True, color=INK)
    m.collide((0.9, 0.58, 0.7), (0, 0.29, 0))


@piece()
def pl_vane(m):
    """Cup wind gauge and vane, 2.4 m."""
    m.cyl("steel_dark", 0.12, 0.02, seg=22)
    m.rod("steel", (0, 0, 0), (0, 2.16, 0), 0.03, seg=14)
    m.lathe("steel_dark", [(0.03, 1.62), (0.05, 1.63), (0.05, 1.77), (0.03, 1.78)], seg=18)
    m.lathe("steel_dark", [(0.03, 2.1), (0.055, 2.12), (0.055, 2.2), (0.03, 2.24), (0, 2.245)], seg=18)
    a = np.linspace(0, math.pi / 2, 7)
    cup = [(0.11 * math.sin(t), -0.11 * math.cos(t)) for t in a]
    for i in range(3):
        q = ry(120 * i)
        d = q @ np.array([0.5, 0, 0]) + [0, 2.17, 0]
        m.rod("steel", (0, 2.17, 0), d, 0.012, seg=8, caps=True)
        f = q @ rx(90)  # cups open the same way round
        m.lathe("enamel", cup, d, f, seg=20, color=RED, crease=80)
        m.lathe("enamel", [(r * 0.96, y * 0.96) for r, y in cup][::-1], d, f, seg=20, color=_rgb(RED) * 0.5, crease=80)
    m.prism("enamel", [(-0.35, -1.86), (-0.85, -1.92), (-0.72, -1.7), (-0.85, -1.48), (-0.35, -1.54)], 0.012, (-0.006, 0, 0), np.column_stack([(0, 0, 1), (1, 0, 0), (0, -1, 0)]).astype(float), color=ORANGE)
    m.rod("steel", (0, 1.7, -0.5), (0, 1.7, 0.55), 0.014, seg=10)
    m.lathe("steel_satin", [(0.035, 0), (0.0, 0.16)], (0, 1.7, 0.55), rx(90), seg=14)


@piece()
def pl_turbine(m):
    """Upright wind turbine for bad weather, 5 m."""
    m.box("steel_dark", (0.9, 0.06, 0.9), (0, 0.03, 0), bevel=0.01)
    for a in range(4):
        q = ry(90 * a)
        sv.bolt(m, ry(90 * a + 45) @ np.array([0.54, 0.06, 0]), r=0.028)
        m.prism("steel_dark", [(0.17, 0), (0.4, 0), (0.17, 0.5)], 0.02, q @ np.array([0, 0.06, 0.01]), q @ np.column_stack([(1, 0, 0), (0, 0, -1), (0, 1, 0)]).astype(float))
    m.cyl(PAINT, 0.18, 0.95, (0, 0.06, 0), seg=28, bevel=0.02, color=paint(GREY))
    m.box("steel_dark", (0.16, 0.24, 0.05), (0, 0.6, 0.19), bevel=0.006)
    m.cyl("steel", 0.075, 3.9, (0, 1.0, 0), seg=20)
    m.lathe("steel_dark", [(0.075, 4.86), (0.13, 4.88), (0.13, 4.96), (0.06, 5.0), (0, 5.02)], seg=22)
    for y in (1.35, 4.75):
        m.lathe("steel_dark", [(0.076, -0.06), (0.14, -0.06), (0.14, 0.06), (0.076, 0.06)], (0, y, 0), seg=24)
    for i in range(3):
        q = ry(120 * i)
        n = 26

        def skin(u, v, q=q):  # a bent aerofoil: u along it, v round its section
            t, a = u, 2 * math.pi * v
            r = 1.12 * math.sin(math.pi * (0.04 + 0.92 * t))
            dr = math.cos(math.pi * (0.04 + 0.92 * t)) * 1.12 * math.pi * 0.92 / 3.4
            nn = np.array([1, -dr, 0]) / math.hypot(1, dr)
            return q @ (np.array([r, 1.36 + 3.38 * t, 0]) + nn * 0.028 * math.sin(a) + np.array([0, 0, 0.16 * math.cos(a)]))
        m.sheet(PAINT, skin, n, 10, color=paint([CREAM, ORANGE, GREEN][i]), both=False)
        for y in (2.2, 3.9):
            r = 1.12 * math.sin(math.pi * (0.04 + 0.92 * (y - 1.36) / 3.38))
            m.beam("steel", q @ np.array([0.05, y, 0]), q @ np.array([r - 0.02, y, 0]), 0.03, 0.05)
    for y in (2.2, 3.9):
        m.lathe("steel_dark", [(0.076, -0.05), (0.11, -0.05), (0.11, 0.05), (0.076, 0.05)], (0, y, 0), seg=22)
    m.tube("rubber", sv.smooth_path([(0, 0.55, 0.215), (0, 0.5, 0.3), (0, 0.2, 0.33), (0, 0.075, 0.4), (0, 0.02, 0.55), (0, -0.05, 0.7)], 4), 0.018, 8)
    m.collide((0.5, 5, 0.5), (0, 2.5, 0))


# ---------------------------------------------------------------- shared by land and den
@piece(far=100)
def pl_radio_rack(m):
    """Two bays of radio gear from five makers, 1.6 m wide, 2.2 m high, a loop of cable into a plate 0.35 m behind."""
    g = np.random.default_rng(14)
    m.box("steel_dark", (1.6, 0.08, 0.55), (0, 0.04, 0), bevel=0.006)
    m.box("steel_dark", (1.6, 0.05, 0.55), (0, 2.175, 0), bevel=0.006)
    for x in (-0.78, 0, 0.78):
        for z in (-0.255, 0.255):
            m.box("steel_dark", (0.04, 2.1, 0.04), (x, 1.1, z), bevel=0.003)
    m.box("steel_dark", (1.56, 2.05, 0.008), (0, 1.1, -0.262), bevel=0)
    for x in (-0.796, 0.796):
        m.box("steel_dark", (0.008, 2.05, 0.46), (x, 1.1, 0), bevel=0)
    for b in (-1, 1):
        for k in range(6):
            m.box("black", (0.5, 0.012, 0.008), (b * 0.39, 1.6 + 0.04 * k, -0.267), bevel=0)
    m.collide((1.6, 2.2, 0.55), (0, 1.1, 0))
    n = 0
    for s in (-0.39, 0.39):
        y, face = 0.1, 0.275
        kinds = [3, 1, 2, 0, 1, 3, 2, 0, 1, 2] if s < 0 else [0, 2, 1, 3, 0, 1, 2, 1, 0, 3]
        for k in kinds:
            h = (0.3, 0.14, 0.2, 0.2)[k]
            if y + h > 2.14:
                break
            c = pick(g, int(g.integers(6)))
            cy = y + h / 2
            m.box(PAINT, (0.752, h - 0.008, 0.02), (s, cy, face), bevel=0.004, color=c)
            for x in (-1, 1):
                for v in (-1, 1):
                    m.lathe("steel_clean", [(0.006, 0), (0.0045, 0.003), (0, 0.003)], (s + x * 0.36, cy + v * (h / 2 - 0.025), face + 0.01), rx(90), seg=6)
                sv.grip(m, (s + x * 0.3, cy - h * 0.24, face + 0.01), (s + x * 0.3, cy + h * 0.24, face + 0.01), (0, 0, 0.03), r=0.005)
            z = face + 0.01
            if k == 0:  # receiver: readable screen, tuning knob, keys
                sv.screens.page(m, ("patch_radio", "patch_dish", "patch_wind")[n % 3], (0.24, 0.17), (s - 0.13, cy + 0.02, z + 0.002))
                m.box("black", (0.26, 0.19, 0.002), (s - 0.13, cy + 0.02, z), bevel=0)
                m.lathe("plastic", [(0.045, 0), (0.042, 0.026), (0.036, 0.03), (0, 0.03)], (s + 0.14, cy + 0.05, z), rx(90), seg=26, color=INK)
                m.cyl("plastic", 0.007, 0.004, (s + 0.16, cy + 0.065, z + 0.03), rx(90), seg=10, color=CREAM)
                for i in range(5):
                    m.box("plastic", (0.03, 0.018, 0.008), (s + 0.055 + 0.043 * i, cy - 0.07, z + 0.004), bevel=0.002, color="#4A4E52")
                n += 1
            elif k == 1:  # patch panel with a few cords
                for i in range(12):
                    m.lathe("steel_clean", [(0.0095, 0), (0.0085, 0.004), (0.004, 0.001)], (s - 0.24 + 0.0436 * i, cy, z), rx(90), seg=8)
                for i, j in ((1, 4), (6, 10)):
                    a, b = s - 0.24 + 0.0436 * i, s - 0.24 + 0.0436 * j
                    m.tube("plastic", sv.smooth_path([(a, cy, z), (a, cy - 0.004, z + 0.035), ((a + b) / 2, cy - 0.07, z + 0.05), (b, cy - 0.004, z + 0.035), (b, cy, z)], 3), 0.004, 4, color=(RED, OCHRE)[i > 3])
            elif k == 2:  # meters and lamps
                for i in range(2):
                    sv.dial(m, (s - 0.18 + 0.13 * i, cy, z), r=0.045, needle=float(g.uniform(-60, 80)))
                for i in range(4):
                    m.lathe("steel_satin", [(0.009, 0), (0.008, 0.004), (0.004, 0.004)], (s + 0.06 + 0.045 * i, cy + 0.03, z), rx(90), seg=8)
                    m.sphere(["lamp_green", "lamp_amber", "lamp_green", "lamp_red"][i], 0.006, (s + 0.06 + 0.045 * i, cy + 0.03, z + 0.004), seg=7, rings=4, color=0.35)
                    m.cyl("steel_clean", 0.0035, 0.02, (s + 0.06 + 0.045 * i, cy - 0.035, z), rx(90 - 18 * (-1) ** i), seg=6)
            else:  # loudspeaker and gain knobs
                m.cyl("black", 0.07, 0.002, (s - 0.16, cy, z), rx(90), seg=28)
                for i in range(7):
                    w = 0.066 * math.sqrt(max(0.05, 1 - ((i - 3) / 3.3) ** 2))
                    m.box("steel_satin", (2 * w, 0.005, 0.0066), (s - 0.16, cy - 0.054 + 0.018 * i, z + 0.003), bevel=0, color=0.5)
                for i in range(4):
                    m.lathe("plastic", [(0.017, 0), (0.015, 0.018), (0, 0.018)], (s + 0.0 + 0.065 * i, cy + 0.01, z), rx(90), seg=16, color=INK)
                    m.box("paper", (0.002, 0.012, 0.0006), (s + 0.0 + 0.065 * i, cy + 0.018, z + 0.0183), bevel=0)
            y += h
    # leads out of the top, combed together and through the wall
    for i, x in enumerate((-0.5, -0.2, 0.1, 0.45)):
        m.cyl("rubber", 0.032, 0.03, (x, 2.2, -0.05), seg=10)
        m.tube("rubber", sv.smooth_path([(x, 2.2, -0.05), (x, 2.3, -0.06), (x * 0.5, 2.4, -0.14), (-0.06 + 0.04 * i, 2.42, -0.26), (-0.06 + 0.04 * i, 2.42, -0.35)], 3), 0.017, 7)
    m.box("steel_dark", (0.3, 0.16, 0.03), (0, 2.42, -0.34), bevel=0.005)
    for x in (-0.12, 0.12):
        sv.bolt(m, (x, 2.42, -0.325), rx(90), 0.011)


@piece(far=100)
def pl_bar(m):
    """Bar counter 3.6 m, built on a torpedo case, bottles behind. Faces +Z. The shelves need a wall at z = -1.45."""
    m.lathe(PAINT, [(0, -1.8), (0.2, -1.78), (0.3, -1.66), (0.33, -1.45), (0.33, 1.45), (0.3, 1.66), (0.2, 1.78), (0, 1.8)], (0, 0.5, 0), rz(-90), seg=40, color=paint("#6F7274"), crease=50)
    for i in range(5):
        x = -1.4 + 0.7 * i
        m.lathe("yellow", [(0.328, -0.05), (0.342, -0.05), (0.342, 0.05), (0.328, 0.05)], (x, 0.5, 0), rz(-90), seg=30)
    for x in (-1.2, 0, 1.2):  # cradles down to the floor and up to the top
        m.box("steel_dark", (0.08, 0.2, 0.62), (x, 0.1, 0), bevel=0.006)
        m.box("steel_dark", (0.14, 0.02, 0.7), (x, 0.01, 0), bevel=0.004)
        m.box("steel_dark", (0.08, 0.16, 0.5), (x, 0.89, 0), bevel=0.006)
    hand(m, "NO SMOKING NEAR THIS", 0.1, (0, 0.47, 0.343), seed=12)
    for i in range(3):
        m.box("timber_dark", (3.8, 0.055, 0.245), (0, 0.9975, -0.2 + 0.25 * i), bevel=0.006, color=(1, 0.88, 0.96)[i])
    m.box("gold_foil", (3.82, 0.02, 0.012), (0, 0.9975, 0.43), bevel=0.003)
    m.rod("gold_foil", (-1.75, 0.2, 0.5), (1.75, 0.2, 0.5), 0.022, seg=16, caps=True)  # foot rail
    for x in (-1.75, 1.75):
        m.sphere("gold_foil", 0.03, (x, 0.2, 0.5), seg=14, rings=8)
    for x in (-1.2, 0, 1.2):
        m.beam("steel_dark", (x, 0.12, 0.3), (x, 0.2, 0.5), 0.03)
    b = 1.025
    for i in range(3):  # taps
        x = -0.2 + 0.2 * i
        m.lathe("steel_clean", [(0.045, 0), (0.045, 0.01), (0.022, 0.03), (0.022, 0.26), (0.03, 0.28), (0.03, 0.32), (0, 0.33)], (x, b, -0.12), seg=22, crease=50)
        m.tube("steel_clean", sv.smooth_path([(x, b + 0.24, -0.12), (x, b + 0.25, 0.0), (x, b + 0.2, 0.04), (x, b + 0.16, 0.042)], 4), 0.01, 10)
        m.lathe("plastic", [(0.008, 0), (0.016, 0.03), (0.02, 0.1), (0.014, 0.13), (0, 0.135)], (x, b + 0.33, -0.12), rx(-8), seg=16, color=(RED, GREEN, OCHRE)[i], crease=70)
    m.box("steel_satin", (0.64, 0.012, 0.16), (0, b + 0.006, 0.05), bevel=0.003)
    for x, z in ((0.55, 0.15), (0.72, 0.08), (-0.75, 0.18), (1.3, 0.12)):
        m.lathe("glass_clear", [(0, 0.006), (0.028, 0.004), (0.031, 0), (0.037, 0.12), (0.035, 0.12), (0.029, 0.012), (0, 0.012)], (x, b, z), seg=20, crease=50)
        if x != 0.72:
            m.lathe("plastic", [(0, 0.013), (0.0285, 0.013), (0.0325, 0.08), (0, 0.08)], (x, b, z), seg=18, color="#8A5A1E")
    pp.rag(m, (-1.2, b, -0.05), 15, "#9A8A6A")
    # back counter and shelves
    m.box("timber_dark", (3.4, 0.82, 0.42), (0, 0.45, -1.22), bevel=0.008)
    m.box("black", (3.3, 0.06, 0.36), (0, 0.03, -1.23), bevel=0)
    m.box("timber", (3.46, 0.04, 0.48), (0, 0.88, -1.2), bevel=0.006)
    for i in range(4):
        x = -1.26 + 0.84 * i
        m.box("black", (0.8, 0.7, 0.003), (x, 0.46, -1.0095), bevel=0)
        m.box("timber", (0.785, 0.685, 0.02), (x, 0.46, -1.0), bevel=0.005)
        m.lathe("gold_foil", [(0.008, 0), (0.008, 0.015), (0.017, 0.02), (0.017, 0.03), (0, 0.033)], (x + (0.32 if i % 2 == 0 else -0.32), 0.6, -0.99), rx(90), seg=16)
    for i in range(8):
        m.box("timber", (0.42, 1.36, 0.03), (-1.4875 + 0.425 * i, 1.58, -1.43), bevel=0.003, color=0.8 + 0.06 * (i % 3))
    for x in (-1.68, 0, 1.68):
        m.box("timber_dark", (0.04, 1.36, 0.24), (x, 1.58, -1.3), bevel=0.004)
    words, cols = ("GIN", "RUM", "OLD 9", "BITTER", "ICE", "PLUM", "FUEL"), ("#2F5A3C", "#4A2A18", "#6B3A12", "#7E8E90", "#23384A", "#5A1E22", "#8A6A2A")
    for j, y in enumerate((0.9, 1.34, 1.78)):
        if j:
            m.box("timber_dark", (3.36, 0.03, 0.24), (0, y - 0.015, -1.3), bevel=0.003)
            m.rod("gold_foil", (-1.66, y + 0.07, -1.185), (1.66, y + 0.07, -1.185), 0.005, seg=8)
        for i in range(16):
            x = -1.55 + 0.205 * i
            if abs(x) < 0.07 or (i * 5 + j * 3) % 9 == 0:
                continue
            k = (i * 3 + j * 5) % 7
            sv.bottle(m, (x, y, -1.3 + 0.03 * ((i * 7 + j) % 3 - 1)), (i * 37) % 30 - 15, cols[k], 0.24 + 0.03 * (k % 3), 0.036, words[k], INK, k)
    for x in (-1.2, -0.4, 0.4, 1.2):
        sv.stool(m, (x, 0, 0.92), x * 40, ORANGE, 0.7)
        m.collide((0.34, 0.7, 0.34), (x, 0.35, 0.92))
    m.collide((3.8, 1.05, 0.8), (0, 0.52, 0.05)).collide((3.46, 2.26, 0.5), (0, 1.13, -1.2))


@piece(far=80)
def pl_mattress(m):
    """Bed roll on a pallet, 2 x 0.9 m along X."""
    for z in (-0.38, 0, 0.38):
        m.box("timber", (2.0, 0.05, 0.09), (0, 0.055, z), bevel=0.003, color=0.85)
        for x in (-0.93, 0, 0.93):
            m.box("timber", (0.12, 0.03, 0.1), (x, 0.015, z), bevel=0.003, color=0.75)
    for i in range(12):
        m.box("timber", (0.14, 0.022, 0.9), (-0.93 + 0.1691 * i, 0.091, 0), bevel=0.003, color=0.85 + 0.05 * (i % 4))
    sv.bedding(m, (0, 0.101, 0), 0, 1.9, 0.82, GREEN, seed=7, slept=True)
    m.collide((2.0, 0.25, 0.9), (0, 0.125, 0))


heap(KIT.add("pl_heap_big", sv.Lean(), 400), 7, 5.0, 4.2, 230, core=0.8)


# ---------------------------------------------------------------- building helpers
def holed_floor(m, y, x0, x1, z0, z1, hx0, hx1, hz0, hz1, t=0.3, mat=PAINT, color=None):
    """Slab with its top at y and a stairwell left out of it."""
    color = paint("#7A776F") if color is None else color
    for a, b, c, d in ((x0, hx0, z0, z1), (hx1, x1, z0, z1), (hx0, hx1, z0, hz0), (hx0, hx1, hz1, z1)):
        if b - a > 0.02 and d - c > 0.02:
            m.slab(mat, a, b, y - t, y, c, d, bevel=0, color=color, solid=True)
    return m


def shaft(m, x0, x1, z0, z1, y0, y1, t=0.1, mat="steel_dark"):
    """Four walls round a stairwell or ladder hole, outside the given opening."""
    for a, b, c, d in ((x0 - t, x0, z0 - t, z1 + t), (x1, x1 + t, z0 - t, z1 + t), (x0, x1, z0 - t, z0), (x0, x1, z1, z1 + t)):
        m.slab(mat, a, b, y0, y1, c, d, bevel=0, solid=True)
    return m


def shaft_plates(m, x0, x1, z0, z1, y0, y1, seed=1, color=0.85, stripe=True):
    """Bolted plates 12 mm thick inside a shaft whose opening is given, with a warning band round its top edge."""
    g = np.random.default_rng(seed)
    cx, cz = (x0 + x1) / 2, (z0 + z1) / 2
    for k in range(4):
        q = ry(90 * k)
        half, off = ((x1 - x0) / 2, (z1 - z0) / 2) if k % 2 == 0 else ((z1 - z0) / 2, (x1 - x0) / 2)
        f = lambda u, v, w: np.array([cx, 0, cz]) + q @ np.array([u, v, -off + w])
        top = y1 - 0.26 if stripe else y1
        rows, cols = max(1, round((top - y0) / 0.95)), max(1, round(2 * half / 1.35))
        for i in range(rows):
            for j in range(cols):
                h, w = (top - y0) / rows, 2 * half / cols
                u, v = -half + w * (j + 0.5), y0 + h * (i + 0.5)
                m.box("steel", (w - 0.01, h - 0.01, 0.012), f(u, v, 0.006), q, bevel=0.002, skip="-z", color=color * 0.55 * (0.75 + 0.5 * g.random()))
                for a in (-1, 1):
                    for b in (-1, 1):
                        m.cyl("steel_satin", 0.014, 0.006, f(u + a * (w / 2 - 0.07), v + b * (h / 2 - 0.07), 0.012), q @ rx(90), seg=6, color=0.7)
        if stripe:
            n = max(2, round(2 * half / 0.3))
            for j in range(n):
                w = 2 * half / n
                m.box("yellow" if j % 2 else "black", (w, 0.24, 0.012), f(-half + w * (j + 0.5), y1 - 0.13, 0.006), q, bevel=0, skip="-z-x+x")
    return m


def porch(m, at, yaw, length, w=2.2, h=2.6, floor=False):
    """Lined passage from a room's door to the outer skin, running along +Z from `at`."""
    t, q = Mesh(), ry(yaw)
    for s in (-1, 1):
        t.slab("rust", *sorted((s * w / 2, s * (w / 2 + 0.12))), 0, h, 0, length, bevel=0.01, solid=True)
    t.slab("rust", -w / 2 - 0.12, w / 2 + 0.12, h, h + 0.12, 0, length, bevel=0.01, solid=True)
    t.slab("lamp_warm", -0.4, 0.4, h - 0.03, h, length / 2 - 0.05, length / 2 + 0.05, bevel=0)
    if floor:
        t.slab("steel", -w / 2, w / 2, -0.3, 0, 0, length, bevel=0, solid=True)
    m.merge(t, at, q)
    return m


def drum(m, r, y0, y1, seed, cuts=(), windows=0.2, seg=20, facets=12):
    """A hull stood on end. `cuts` are (low, high) boxes in the site's own axes."""
    local = [((a[0], -b[2], a[1]), (b[0], -a[2], b[1])) for a, b in cuts]
    from .patchwork import hull
    t = hull(Mesh(), r, y0, y1, seed, seg=seg, cuts=local, windows=windows, facets=facets)
    m.merge(t, (0, 0, 0), rx(-90))
    return m


def hoist(p, name, at, top, yaw=0.0, seconds=9.0, gates=("foot", "gate")):
    """Cargo basket that runs up two toothed posts beside a deck at height `top`. `at` is under the basket's middle and the
    deck's edge is 1.1 m from there on the +Z side (before `yaw`), which is the side people get in and out by. A gate at
    each end opens only when the basket is there, and calls it: `door_<name>_<gate>`."""
    r, at = ry(yaw), np.asarray(at, float)
    m = Mesh()
    for s in (-1, 1):  # posts, tied back to the deck
        x = s * 1.17
        m.box("yellow", (0.14, top + 1.5, 0.14), (x, (top + 1.5) / 2 - 0.1, 0), bevel=0.01)
        m.box("concrete", (0.6, 0.3, 0.6), (x, 0.06, 0), bevel=0.03, solid=True)
        for k in range(int((top + 0.3) / 0.14)):
            m.box("steel_dark", (0.03, 0.07, 0.06), (x - s * 0.08, 0.35 + 0.14 * k, 0), bevel=0, skip="+x" if s > 0 else "-x")
        m.beam("steel_dark", (x + s * 0.128, top - 0.18, -0.07), (x + s * 0.128, top - 0.18, 1.3), 0.12)
        m.beam("steel_dark", (x + s * 0.108, top - 1.3, 0), (x + s * 0.108, top - 0.3, 1.25), 0.08)
        m.collide((0.16, 2.4, 0.16), (x, 1.2, 0)).collide((0.16, 1.5, 0.16), (x, top + 0.7, 0))
        for h in (0.6, 1.05):  # collars that carry the upper gate
            m.box("steel_dark", (0.09, 0.1, 0.24), (s * 1.1, top + h, 1.275), bevel=0.01)
    # the lower gate runs along a rail of its own
    rail(m, (1.17, 0, 1.36), (3.45, 0, 1.36))
    m.rod("yellow", (-1.17, 0, 1.36), (-1.17, 1.05, 1.36), 0.027, seg=10)
    m.collide((0.1, 1.1, 0.1), (-1.17, 0.55, 1.36))
    for h in (0.6, 1.05):
        for x in (-1.1, 1.24):
            m.box("steel_dark", (0.09, 0.1, 0.22), (x, h, 1.28), bevel=0.01)
    p.own_mesh(name + "_posts", Mesh().merge(m, at, r))
    q = Mesh()
    q.box("steel_dark", (2.0, 0.08, 2.0), (0, -0.02, 0), solid=True)
    q.box("grating", (1.9, 0.01, 1.9), (0, 0.026, 0), bevel=0)
    for y, t in ((1.05, 0.03), (0.55, 0.022)):
        for a, b in (((-1, -1), (-1, 1)), ((1, -1), (1, 1)), ((-1, -1), (1, -1))):
            q.rod("orange", (a[0], y, a[1]), (b[0], y, b[1]), t, seg=12)
    q.box("orange", (2.0, 0.14, 0.02), (0, 0.09, -1), bevel=0)
    q.collide((2.0, 1.1, 0.06), (0, 0.55, -1))
    for x in (-1, 1):
        for z in (-1, 1):
            q.rod("orange", (x, 0, z), (x, 1.05, z), 0.03, seg=12)
        q.box("orange", (0.02, 0.14, 2.0), (x, 0.09, 0), bevel=0)
        q.box("orange", (0.05, 1.04, 0.1), (x, 0.53, 0), bevel=0.005)
        for y in (0.2, 0.9):  # shoes that run on the posts
            q.box("steel_dark", (0.05, 0.16, 0.34), (x * 1.035, y, 0), bevel=0.006)
            for z in (-0.12, 0.12):
                q.box("steel_dark", (0.2, 0.1, 0.05), (x * 1.13, y, z), bevel=0.006)
        q.collide((0.06, 1.1, 2.0), (x, 0.55, 0))
    q.box("yellow", (0.2, 0.34, 0.4), (0.885, 0.55, 0), bevel=0.02)  # motor and its two buttons
    for y, c in ((0.63, "#2F6A3C"), (0.5, "#B03A22")):
        q.cyl("plastic", 0.024, 0.016, (0.785, y, 0), rz(90), seg=12, color=c)
    put = lambda x, y, z: at + r @ np.array([x, y, z])
    p.moving(name, "lift", q, put(0, 0.02, 0), (0, top - 0.02, 0), seconds, yaw=yaw, radius=3.0, use_at=put(1.8, top, 2.5))
    for tag, y, z in ((gates[0], 0, 1.21), (gates[1], top, 1.2)):
        k = Mesh()
        for h in (0.15, 0.6, 1.05):
            k.rod("orange", (-1.1, h, 0), (1.1, h, 0), 0.03, seg=12)
        for x in (-1.08, 0, 1.08):
            k.rod("orange", (x, 0.13, 0), (x, 1.07, 0), 0.026, seg=12)
        k.collide((2.2, 1.1, 0.1), (0, 0.55, 0))
        p.moving(f"door_{name}_{tag}", "door", k, put(0, y, z), r @ np.array([2.3, 0, 0]), 1.2, yaw=yaw, use_at=put(0, y, 2.5))


def climb(p, name, at, height, label="Climb"):
    """The point people use to go up or down a ladder standing at `at`."""
    p.point(name, "ladder", at, 1.6, label=label)
    p.points[-1].update(origin=np.asarray(at, float), travel=(0, height, 0))


def board(m, words, at, yaw=0.0, size=0.5, back=GREEN, ink=CREAM, tilt=0.0, seed=1, gap=0.0):
    """Painted name board, facing +Z before `yaw`. `gap`: how far its back is from the wall it is bolted to."""
    q = ry(yaw) @ rz(tilt)
    adv = [_layout(c, SANS, 0)[1] / 700 * size if c != " " else size * 0.35 for c in words]
    w = sum(adv) + 0.11 * size * (len(words) - 1) + 0.9 * size
    m.box(PAINT, (w, size * 1.6, 0.06), np.asarray(at, float), q, bevel=0.01, color=paint(back))
    hand(m, words, size, np.asarray(at, float) + q @ np.array([0, -size / 2, 0.03]), q, color=ink, seed=seed)
    if gap > 0.1:
        m.collide((w, size * 1.6, gap + 0.06), np.asarray(at, float) - q @ np.array([0, 0, gap / 2]), q)
    k = 0.045 + size * 0.05
    for x in (-w / 2 + k, w / 2 - k):
        for y in (-size * 0.8 + k, size * 0.8 - k):
            c = np.asarray(at, float) + q @ np.array([x, y, 0])
            sv.bolt(m, c + q @ np.array([0, 0, 0.03]), q @ rx(90), 0.012 + size * 0.008)
            if gap:
                m.rod("steel_dark", c, c - q @ np.array([0, 0, 0.03 + gap + 0.01]), 0.016 + size * 0.01, seg=10)
    return m
