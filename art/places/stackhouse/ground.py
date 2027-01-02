"""What every Stackhouse outpost on a moon shares: footing, pad, rooms made of boxes, locks, doors and stairs.

A site stands on a footing whose top is y=0. The footing goes 4 m down and has a bank of earth round it, so it sits on
uneven ground without the land being flattened. Each site gives its spot as WHERE: body id in data/world/system.ron,
latitude, longitude, heading (degrees the site's -Z is turned from north towards west), height of y=0 above datum and
radius of the circle round the origin that holds the footing. The world code levels the land to 0.2 m below y=0 there.
"""
import math

import numpy as np

from ..kit import drift
from ..kit.mesh import I3, rx, ry, rz
from ..kits import stackhouse as S
from ..kits import props_stackhouse as Q
from ..kits.lantern_domes import stone
from ..kits.props_stackhouse import Mesh
from ..kits.stackhouse import FRAME, PAINT, corr_wall, rail

ORU, SILL, HALE = 2, 3, 4
OVER = {ORU: drift.SAND, SILL: drift.ICE, HALE: drift.DUST}  # blown over the edge of the slab
SALT = ("snow", "#DAD0BF")  # the pale flats of Oru
SOIL = {ORU: ("rock", "#FFF0E0"), SILL: ("snow", "#D8DFE6"), HALE: ("concrete", "#C8C8CC")}
STONE = {ORU: "#B98A68", SILL: "#8E979F", HALE: "#8C8C90"}  # loose on the banks
AIR = {ORU: True, SILL: False, HALE: False}  # can people walk about outside without a suit?
DEEP = 4.0
SIDES = {"+z": 0, "-z": 180, "+x": 90, "-x": -90}


class Spot:
    """A point and a turn. Things are placed in its own axes: x to the right, +z towards the viewer."""

    def __init__(self, p, x, z, yaw=0, y=0.0):
        self.p, self.yaw = p, yaw
        self.o, self.r = np.array([x, y, z], float), ry(yaw)

    def at(self, x, y, z):
        return self.o + self.r @ np.array([x, y, z], float)

    def put(self, piece, x, z, yaw=0, y=0.0, **k):
        self.p.put(piece, self.at(x, y, z), self.yaw + yaw, **k)
        return self

    def add(self, m, other, x=0, y=0, z=0, yaw=0):
        m.merge(other, self.at(x, y, z), self.r @ ry(yaw))
        return self

    def light(self, x, y, z, color="#FFE0BC", energy=2.2, reach=7.0, **k):
        self.p.light(self.at(x, y, z), color, energy, reach, **{"far": 45, **k})
        return self

    def use(self, name, kind, x, z, radius=1.5, yaw=0, label=""):
        self.p.point(name, kind, self.at(x, 0, z), radius, yaw=self.yaw + yaw, label=label)
        return self

    def spawn(self, name, x, z, yaw=0):
        self.p.spawn(name, self.at(x, 0, z), self.yaw + yaw)
        return self


# ---------------------------------------------------------------- ground
def around(x0, x1, z0, z1, hole):
    """The parts of a rectangle that are left round a hole in it."""
    if not hole:
        return [(x0, x1, z0, z1)]
    a, b, c, d = hole
    return [(x0, a, z0, z1), (b, x1, z0, z1), (a, b, z0, c), (a, b, d, z1)]


def footing(p, body, x0, x1, z0, z1, seed=1, bank=8.0, hole=None, soil=None):
    """Slab with its top at y=0 and a bank that runs down 4 m all round, so anyone can walk on and off.
    `hole` is (x0, x1, z0, z1) of a shaft through it."""
    soil, tint = soil or SOIL[body]
    g = np.random.default_rng(seed)
    top = "apron_dry" if AIR[body] else "grown_floor"
    m = Mesh()
    cx, cz, w, d = (x0 + x1) / 2, (z0 + z1) / 2, x1 - x0, z1 - z0
    for a, b, c, e in around(x0, x1, z0, z1, hole):
        m.box(top, (b - a, 0.3, e - c), ((a + b) / 2, -0.15, (c + e) / 2), bevel=0, skip="-y", color=0.9 if AIR[body] else 0.62)
        p.collide((b - a, DEEP, e - c), ((a + b) / 2, -DEEP / 2, (c + e) / 2))
    drift.round_yards(m, [(x0, x1, z0, z1)], seed, lap=1.6, **drift.lie(p, drift.SALT if tint == SALT[1] else OVER[body]))
    # bank: a skirt with rounded corners and a little roughness, never higher than the slab
    n = 14
    ring = []
    for qx, qz, a0 in ((x1, z1, 0), (x0, z1, 90), (x0, z0, 180), (x1, z0, 270)):
        ring += [(qx, qz, math.radians(a0 + 90 * i / 6)) for i in range(7)]
        nx, nz = {0: (x0, z1), 90: (x0, z0), 180: (x1, z0), 270: (x1, z1)}[a0]
        ring += [(qx + (nx - qx) * i / n, qz + (nz - qz) * i / n, math.radians(a0 + 90)) for i in range(1, n)]
    ring.append(ring[0][:2] + (2 * math.pi,))
    k = len(ring) - 1
    bump = g.random((k, 7))
    bump = np.vstack([bump, bump[:1]])

    def skirt(u, v):
        i, j = round(u * k), round(v * 6)
        x, z, a = ring[i]
        r = bank * v * (1 + 0.12 * (bump[i, j] - 0.5) * (j > 0))
        y = -0.03 - DEEP * 1.05 * v - 0.35 * bump[i, j] * math.sin(math.pi * v)
        return (x + r * math.cos(a), y, z + r * math.sin(a))

    m.sheet(soil, skirt, k, 6, color=tint, both=True)
    s = math.hypot(bank, DEEP)
    q = math.degrees(math.atan2(DEEP, bank))
    for size, at, r in (((w + bank, 0.4, s), (cx, -DEEP / 2, z1 + bank / 2), rx(q)), ((w + bank, 0.4, s), (cx, -DEEP / 2, z0 - bank / 2), rx(-q)),
                        ((s, 0.4, d + bank), (x1 + bank / 2, -DEEP / 2, cz), rz(-q)), ((s, 0.4, d + bank), (x0 - bank / 2, -DEEP / 2, cz), rz(q))):
        p.collide(size, np.array(at) + r @ np.array([0, -0.2, 0]), r)
    for _ in range(26):  # loose stones along the bank
        x, z, a = ring[g.integers(k)]
        v, r = 0.25 + 0.7 * g.random(), 0.12 + 0.3 * g.random() ** 2
        stone(m, (x + bank * v * math.cos(a), -DEEP * v - 0.02, z + bank * v * math.sin(a)), r, g, "loose_rock", STONE[body])
    p.own_mesh("footing", m)
    ground = Mesh()  # flat land for judging pictures. The real land comes from the world code.
    for a, b, c, e in around(cx - 350, cx + 350, cz - 350, cz + 350, hole):
        ground.box(soil, (b - a, 0.1, e - c), ((a + b) / 2, -0.25, (c + e) / 2), skip="-y-x+x-z+z", color=tint)
    p.own_mesh("standin_land", ground, group="standin_ship", solid=False)


def pad(p, x, z, sign, yaw=0, w=30.0, d=46.0, fuel=(1, 0.2)):
    """Painted landing place for one Tern on the footing, nose to local -Z. `fuel` is (side, place along it)."""
    s = Spot(p, x, z, yaw)
    m = Mesh()
    flat = lambda mat, a, b, at, turn=0, **k: s.add(m, Mesh().box(mat, (a, 0.006, b), bevel=0, **k), at[0], 0.005, at[1], turn)
    for i in range(40):
        if i % 5 != 4:
            t = 2 * math.pi * i / 40
            flat("yellow", 1.5, 0.3, (10 * math.sin(t), 10 * math.cos(t)), math.degrees(t))
    for sx in (-1, 1):
        for sz in (-1, 1):
            flat("paint_white", 4, 0.25, (sx * (w / 2 - 2.4), sz * (d / 2 - 0.5)))
            flat("paint_white", 0.25, 4, (sx * (w / 2 - 0.5), sz * (d / 2 - 2.4)))
    for i in range(9):
        flat("paint_white", 0.2, 2, (0, -d / 2 + 5 + 4.5 * i))
    m.text("paint_white", sign, min(3.2, 13 / len(sign)), s.at(w / 2 - 4.2, 0.004, d / 2 - 3.2), s.r @ rx(-90), depth=0.004)
    p.own_mesh("pad_paint", m, solid=False)
    for i in range(5):
        for sx in (-1, 1):
            s.put("sk_pad_lamp", sx * (w / 2 - 0.2), -d / 2 + 0.3 + (d - 0.6) * i / 4, solid=False)
    for sx, sz in ((-1, -1), (1, 1)):
        a = math.degrees(math.atan2(-sx, -sz))
        s.put("sk_floodlight", sx * (w / 2 + 0.6), sz * (d / 2 - 2), a)
        aim = s.r @ ry(a) @ np.array([0, -0.62, 1.0])
        p.light(s.at(sx * (w / 2 + 0.6), 6.8, sz * (d / 2 - 2)), "#EEF1F5", 8, 34, spot=48, aim=aim / np.linalg.norm(aim), far=260)
    fx, fz = fuel[0] * (w / 2 - 0.4), fuel[1] * d
    s.put("sk_fuel_post", fx, fz, -90 * fuel[0])
    s.use("term_fuel", "terminal", fx - 1.3 * fuel[0], fz, 1.8, yaw=90 * fuel[0], label="Fuel pump")
    side = lambda a, b: (a, b) if abs(yaw) % 180 < 1 else (b, a)
    p.volume("pad_1", "pad", (x, 15, z), (side(w, d)[0], 30, side(w, d)[1]))
    p.volume("bay_pad_1", "keep_clear", (x, 4.5, z), (side(26, 42)[0], 9, side(26, 42)[1]))
    s.spawn("pad_1", 0, 0)
    return s


# ---------------------------------------------------------------- rooms
def side(m, w, h, holes, color, lining, at, rot, t=0.2, bare=False, dado=None):
    """One wall of a box: pressed sheet outside at z=0 facing +Z, flat lining inside at z=-t.
    holes: (x0, x1, y0, y1, "open" | "glass"), not overlapping in x. `dado` paints the lining up to a rail at 1 m."""
    at = np.asarray(at, float)
    P = lambda x, y, z: at + rot @ np.array([x, y, z], float)
    corr_wall(m, w, h, [q[:4] for q in holes], at, rot, color, both=False)
    x = -w / 2

    def slab(a, b, c, d):
        if b - a > 0.02 and d - c > 0.02:
            m.box(lining, (b - a, d - c, t - 0.07), P((a + b) / 2, (c + d) / 2, -t / 2 - 0.035), rot, bevel=0, color=color if bare else 1.0)
            m.collide((b - a, d - c, t), P((a + b) / 2, (c + d) / 2, -t / 2), rot)
            if dado is not None and c < 0.9 and b - a > 0.1:
                # the two sides of a corner stop at each other's lining, and all of it keeps behind the doors that slide past
                u, v = a + (0.2 if a == -w / 2 else 0.046), b - (0.2 if b == w / 2 else 0.046)
                e = min(d, 1.0) - (0.046 if d < 1.05 else 0)
                strip = lambda y0, y1, deep, mat, k: m.box(mat, (v - u, y1 - y0, deep), P((u + v) / 2, (y0 + y1) / 2, -t - deep / 2), rot, bevel=0, color=k)
                if v - u > 0.05:
                    strip(0.1, e, 0.003, "white", dado)
                    strip(0.01, 0.1, 0.012, "rubber", "#3A3B3C")
                    if d > 1.05:
                        strip(1.0, 1.035, 0.012, "steel_dark", 1.0)

    for a, b, c, d, kind in sorted(holes):
        slab(x, a, 0, h)
        slab(a, b, 0, c)
        slab(a, b, d, h)
        x = b
        trim = "yellow" if kind == "open" else "steel_dark"
        for u in (a, b):
            m.box(trim, (0.09, d - c + 0.09, t + 0.08), P(u, (c + d) / 2, -t / 2), rot, bevel=0)
        for v in ((d,) if c < 0.05 else (c, d)):
            m.box(trim, (b - a + 0.09, 0.09, t + 0.08), P((a + b) / 2, v, -t / 2), rot, bevel=0)
        if kind == "glass":
            m.box("glass", (b - a, d - c, 0.02), P((a + b) / 2, (c + d) / 2, -t / 2), rot, bevel=0)
            m.collide((b - a, d - c, t), P((a + b) / 2, (c + d) / 2, -t / 2), rot)
            for i in range(1, max(1, round((b - a) / 1.3))):
                m.box("steel_dark", (0.06, d - c, 0.1), P(a + (b - a) * i / max(1, round((b - a) / 1.3)), (c + d) / 2, -t / 2), rot, bevel=0)
    slab(x, w / 2, 0, h)


def room(p, name, x, z, w, d, color, holes=(), y=0.0, floor="timber", lining="white_panel", roof="solid", h=3.2, lamp="warm", lights=None, air=True, panels=None):
    """Boxes joined into one room, w by d metres, floor at `y`. Its middle is at (x, z).
    holes: (side, u0, u1, y0, y1, kind) with u along +x or +z from the middle. A side listed in `holes` as
    (side,) alone is left out, where two rooms join. roof: solid or glass. `panels` is how many lamps hang across and along."""
    m = Mesh()
    c = PAINT.get(color, color)
    H = h + 0.4
    o = np.array([x, y, z], float)
    gone = {q[0] for q in holes if len(q) == 1}
    for s, yaw in SIDES.items():
        if s in gone:
            continue
        flip = -1 if s in ("-z", "+x") else 1
        L = w if s[1] == "z" else d
        out = (d if s[1] == "z" else w) / 2
        hs = [(*sorted((flip * q[1], flip * q[2])), q[3], q[4], q[5]) for q in holes if len(q) > 1 and q[0] == s]
        side(m, L, H, hs, c, lining, o + ry(yaw) @ np.array([0, 0, out]), ry(yaw),
             dado=np.asarray(S._rgb(c)) * 0.75 + 0.12 if lining in ("white_panel", "wall_panel_dark") else None)
        n = max(1, round(L / 4)) if L <= 8 else max(1, round(L / 12))
        for i in range(n + 1):  # corner posts and the seams between boxes
            u = min(max(-L / 2 + L * i / n, -L / 2 + 0.09), L / 2 - 0.09)
            if not any(a - 0.05 < u < b + 0.05 for a, b, *_ in hs):
                m.box("white", (0.18, H + 0.1, 0.12), o + ry(yaw) @ np.array([u, H / 2, out + 0.02]), ry(yaw), bevel=0, color=np.asarray(S._rgb(c)) * 0.85)
                for v in (0.08, H - 0.04):
                    m.box("steel_dark", (0.24, 0.2, 0.18), o + ry(yaw) @ np.array([u, v, out + 0.02]), ry(yaw), bevel=0)
    m.box(floor, (w - 0.1, 0.05, d - 0.1), o + [0, -0.015, 0], bevel=0, skip="-y")
    m.box("steel_dark", (w, 0.2, d), o + [0, -0.14, 0], bevel=0)
    m.collide((w, 0.25, d), o + [0, -0.115, 0])
    nx, nz = panels or (max(1, round(w / 4)), max(1, round(d / 4)))
    if roof == "solid":
        m.box("white_panel", (w - 0.1, 0.06, d - 0.1), o + [0, h + 0.03, 0], bevel=0, color=0.9)
        m.box("white", (w - 0.04, 0.12, d - 0.04), o + [0, H - 0.05, 0], bevel=0, color=np.asarray(S._rgb(c)) * 0.85)
        for i in range(nx):
            for j in range(nz):
                q = o + [-w / 2 + w * (i + 0.5) / nx, h, -d / 2 + d * (j + 0.5) / nz]
                a, b = (1.4, 0.24) if w >= d else (0.24, 1.4)
                m.box("steel_dark", (a + 0.1, 0.06, b + 0.1), q + [0, -0.03, 0], bevel=0)
                m.box("lamp_warm" if lamp == "warm" else "lamp_cool", (a, 0.02, b), q + [0, -0.065, 0], bevel=0)
    else:
        m.box("glass", (w - 0.2, 0.03, d - 0.2), o + [0, H - 0.1, 0], bevel=0)
        n = max(2, round(max(w, d) / 2))
        for i in range(n + 1):
            t = min(max(i / n, 0.02), 0.98) - 0.5
            size, at = ((0.1, 0.18, d), (t * w, H - 0.1, 0)) if w >= d else ((w, 0.18, 0.1), (0, H - 0.1, t * d))
            m.box("white", size, o + at, bevel=0, color=np.asarray(S._rgb(c)) * 0.85)
        m.box("white", (w, 0.1, 0.1) if w >= d else (0.1, 0.1, d), o + [0, H - 0.05, 0], bevel=0, color=np.asarray(S._rgb(c)) * 0.85)
    m.collide((w, H - h, d), o + [0, (h + H) / 2, 0])
    p.own_mesh(name, m)
    # Kept off the walls: the client hides whatever fits inside a probe from far away, and this mesh is the outside too.
    p.probe(o + [0, h / 2, 0], (w - 0.9, h, d - 0.9), ambient="#9A948A" if lamp == "warm" else "#8F969A", energy=0.6)
    if air:
        p.volume(f"interior_{name}", "interior", o + [0, H / 2, 0], (w, H, d))
    tone = "#FFE0BC" if lamp == "warm" else "#F2EDE4"
    for i in range(lights if lights is not None else max(1, round(max(w, d) / 7))):
        k = lights if lights is not None else max(1, round(max(w, d) / 7))
        t = (i + 0.5) / k - 0.5
        p.light(o + ([t * w, h - 0.5, 0] if w >= d else [0, h - 0.5, t * d]), tone, 2.4, 7.5, far=45)
    s = Spot(p, x, z, 0, y)
    return s


def door(p, name, x, z, yaw, y=0.0, slide=1, style="lock", color=1.0, run=None):
    """Sliding leaf for a hole 1.8 x 2.4 (lock) or 1.2 x 2.15 (room), on the wall's inside. x, z is the middle of the hole on the outer face,
    and yaw turns +Z to face out. It slides to local +X, or -X if slide is -1,
    by its own width or by `run`, where a wall is in the way."""
    r = ry(yaw)
    leaf, full = (S.lock_leaf(Mesh()), 1.86) if style == "lock" else (S.room_leaf(Mesh(), color), 1.24)
    run = run or full
    at = np.array([x, y + 0.02, z]) + r @ np.array([0, 0, -0.306 if style == "lock" else -0.27])
    wide, high = (1.86, 2.44) if style == "lock" else (1.24, 2.18)
    m = Mesh()  # the track it hangs from: a hood over both places the leaf can be, a floor channel, a stop at each end
    c, L = slide * run / 2, wide + run
    P = lambda *v: np.array([x, y, z]) + r @ np.array(v, float)
    m.box("steel_dark", (L + 0.08, 0.15, 0.02), P(c, high + 0.105, -0.375), r, bevel=0.003)
    m.box("steel_dark", (L + 0.08, 0.02, 0.19), P(c, high + 0.185, -0.29), r, bevel=0.003)
    for e in (-1, 1):
        m.box("steel_dark", (0.02, 0.16, 0.18), P(c + e * (L / 2 + 0.03), high + 0.1, -0.29), r, bevel=0.003)
        m.box("rubber", (0.03, 0.12, 0.1), P(c + e * (L / 2 + 0.018), 0.1, -0.25), r, bevel=0.004)
        for v in (0.25, 0.75):
            m.cyl("steel", 0.012, 0.008, P(c + e * L * v / 2, high + 0.1, -0.385), r @ rx(-90), seg=6)
    m.box("steel_dark", (L, 0.012, 0.012), P(c, 0.012, -0.235), r, bevel=0)
    p.own_mesh(name + "_track", m, solid=False, far=60, shadow=False)
    p.moving(name, "door", S.fold(leaf, ("cloth",)), at, r @ np.array([slide * run, 0, 0]), 1.4 if style == "lock" else 0.8, yaw=yaw, radius=2.0,
             use_at=(x, y, z))


def lock(p, name, x, z, yaw, color="mustard", y=0.0):
    """Airlock box 4 x 4 m. Its outer door faces local +Z and its inner one -Z; both sit off to local -X and slide to +X."""
    turn = {0: ("+z", "-z", 1), 180: ("-z", "+z", -1), 90: ("+x", "-x", -1), -90: ("-x", "+x", 1)}[yaw]
    a, b, f = turn
    u = sorted((f * -1.75, f * 0.05))
    room(p, name, x, z, 4, 4, color, [(a, *u, 0, 2.4, "open"), (b, *u, 0, 2.4, "open")], y=y, floor="wall_panel_dark", lamp="cool")
    s = Spot(p, x, z, yaw, y)
    o, i = s.at(-0.85, 0, 2), s.at(-0.85, 0, -2)
    door(p, f"door_{name}_out", o[0], o[2], yaw, y, run=1.7)  # 1.67 m of the doorway comes free, and the leaf stops short of the side wall
    door(p, f"door_{name}_in", i[0], i[2], yaw + 180, y, slide=-1, run=1.7)
    s.put("sk_lock_panel", -1.8, 0, 90)
    fit_out(s, name)
    return s


def fit_out(s, name):
    """What an airlock needs for the minute people spend in it: a bench, pegs, spare air, grips, and the rule on the wall."""
    m = Mesh()
    for k in range(4):  # slats of a bench on three brackets
        m.box("timber_pale", (1.7, 0.03, 0.08), (0, 0.46, 0.06 + 0.095 * k), bevel=0.006, color=0.85 + 0.05 * (k % 3))
    for x in (-0.7, 0, 0.7):
        m.box("steel_dark", (0.04, 0.3, 0.012), (x, 0.32, 0.016), bevel=0)
        m.box("steel_dark", (0.04, 0.03, 0.37), (x, 0.43, 0.195), bevel=0)
        m.beam("steel_dark", (x, 0.2, 0.02), (x, 0.42, 0.33), 0.03, 0.012, bevel=0)
    m.box("timber_pale", (1.7, 0.12, 0.024), (0, 1.72, 0.012), bevel=0.005)  # pegs, with the hoses that fill a suit
    for i in range(5):
        x = -0.72 + 0.36 * i
        m.tube("steel_satin", [(x, 1.72, 0.02), (x, 1.715, 0.075), (x, 1.73, 0.095), (x, 1.76, 0.1)], 0.008, 8)
        if i in (1, 3):
            a = np.linspace(0, 2 * math.pi * 3, 64)
            r = 0.13 + 0.012 * np.sin(a / 3)
            m.tube("rubber", np.column_stack([x + r * np.sin(a), 1.735 - 0.145 + 0.155 * np.cos(a), 0.045 + 0.036 * a / a[-1]]), 0.011, 7, color=("#B5602F", "#3E5F78")[i // 2])
            m.lathe("steel_clean", [(0, 0), (0.016, 0), (0.016, 0.05), (0.01, 0.055), (0.01, 0.075), (0, 0.075)], (x + 0.02, 1.26, 0.075), seg=14)
            m.tube("rubber", [(x + 0.02, 1.33, 0.075), (x + 0.05, 1.38, 0.075), (x + 0.09, 1.47, 0.07)], 0.011, 7, color=("#B5602F", "#3E5F78")[i // 2])
    m.box("plastic", (1.05, 0.36, 0.012), (0, 2.2, 0.006), bevel=0.003, color="#E3DCCB")
    m.box("plastic", (1.05, 0.1, 0.002), (0, 2.33, 0.0125), bevel=0, color="#B5602F")
    m.text("plastic", "ONE DOOR AT A TIME", 0.06, (0, 2.302, 0.0137), depth=0, color="#F3EAD6")
    m.text("plastic", "Shut it. Wait for green. Then the other.", 0.042, (0, 2.19, 0.0125), depth=0, color=Q.INK)
    m.text("plastic", "Hear a hiss? Good. Hear none? Get out.", 0.042, (0, 2.09, 0.0125), depth=0, color=Q.INK)
    for i, c in enumerate(("#33604F", "#C9C5BA")):  # spare air, strapped up
        x = 1.13 + 0.22 * i
        m.lathe("enamel", [(0, 0.02), (0.07, 0.02), (0.085, 0.04), (0.085, 0.9), (0.07, 0.98), (0.03, 1.02), (0.022, 1.03), (0.022, 1.07), (0, 1.07)], (x, 0, 0.12), seg=26, color=c, crease=40)
        m.lathe("steel_clean", [(0.03, 1.06), (0.03, 1.1), (0, 1.1)], (x, 0, 0.12), seg=12)
        m.lathe("paper", [(0.0856, 0.5), (0.0856, 0.64)], (x, 0, 0.12), seg=26, color="#ECE6D8")
        m.text("plastic", "AIR", 0.05, (x, 0.545, 0.2062), depth=0, color=Q.INK)
    for y in (0.3, 0.8):
        m.box("steel_dark", (0.47, 0.035, 0.006), (1.24, y, 0.209), bevel=0)
        for x in (1.01, 1.47):
            m.box("steel_dark", (0.006, 0.035, 0.212), (x, y, 0.106), bevel=0)
    for z in (-0.62, 0.62):  # grips beside the panel, on the wall across
        q = ry(180)
        P = lambda a, y, b: q @ np.array([a, 0, b]) + [0, y, 3.6]
        m.tube("yellow", [P(z, 0.9, 0), P(z, 0.9, 0.05), P(z, 0.93, 0.07), P(z, 1.47, 0.07), P(z, 1.5, 0.05), P(z, 1.5, 0)], 0.016, 10)
        for y in (0.9, 1.5):
            m.cyl("steel_dark", 0.034, 0.008, P(z, y, 0.0), q @ rx(90), seg=16)
    q = s.r @ ry(-90)
    place = Mesh()
    place.merge(m, s.at(1.8, 0, 0), q)
    for size, at in (((1.7, 0.48, 0.42), (0, 0.24, 0.21)), ((0.5, 1.1, 0.24), (1.24, 0.55, 0.12))):
        place.collide(size, s.at(1.8, 0, 0) + q @ np.array(at), q)
    s.p.own_mesh(name + "_fit", place, far=45, indoors=True)


def flight(p, x, z, yaw, y=0.0):
    """One 4 m flight from its foot at (x, z), climbing 5.25 m along local -Z."""
    p.put("sk_stair_4", (x, y, z), yaw)


def entry(u, wide=1.2, high=2.15):
    """Hole for a room door centred at u."""
    return (u - wide / 2, u + wide / 2, 0, high, "open")


def legs(m, points, y, x_brace=True):
    """Steel posts from the footing up to y."""
    for x, z in points:
        m.box("white", (0.24, y, 0.24), (x, y / 2, z), bevel=0, color=FRAME)
        m.box("steel_dark", (0.5, 0.06, 0.5), (x, 0.03, z), bevel=0)
        m.collide((0.3, y, 0.3), (x, y / 2, z))


def bedroom(p, s, n, seed=0):
    """Bunk along the back wall, with a table and a lamp. `s` is a Spot whose +z faces the door."""
    s.put("sk_bunk", 0.6, -1.8)
    s.use(f"bed_{n}", "bed", 0.6, -0.6, 1.4, label="Bed")


def deck(m, x0, x1, z0, z1, y, t=0.2, mat="wall_panel_dark", edge=FRAME):
    """Walkway or platform with its top at y."""
    m.slab(mat, x0, x1, y - 0.04, y, z0, z1, bevel=0, color=0.8)
    m.slab("white", x0, x1, y - t - 0.06, y - 0.04, z0, z1, bevel=0, color=edge)
    m.collide((x1 - x0, t, z1 - z0), ((x0 + x1) / 2, y - t / 2, (z0 + z1) / 2))


def rails(m, *pts):
    """Rails along a run of (x, y, z) points."""
    for a, b in zip(pts, pts[1:]):
        rail(m, a, b)


def boxes(p, rows):
    """Closed boxes: (kind, colour, x, y, z, yaw)."""
    for kind, c, x, y, z, yaw in rows:
        p.put("sk_box_" + kind, (x, y, z), yaw, tint=PAINT[c])


def finish(p, keep=()):
    """Fold paint to save draw calls. Call last."""
    for n, m in p.own.items():
        if n not in keep:
            S.fold(m, ("cloth",))
        Q.trim(m)
    return p


__all__ = ["AIR", "HALE", "I3", "ORU", "SILL", "Spot", "around", "bedroom", "boxes", "deck", "door", "entry", "finish", "flight", "footing",
           "legs", "lock", "pad", "rails", "room", "side"]
