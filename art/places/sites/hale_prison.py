"""The Hale mine, where sentences are served: what stands in it. The rock itself is the cave "Hale Mine" in data/world/caves.ron,
in the same axes, so the tunnels are one piece with the moon. X is east, Z south; the top level is at y = 0, the old workings at -15.

Top level: a street from the gate to the lift. Each block's cells are on its north side and that block's digging area straight
across. The hall in the middle has the weigh gate; canteen north of it, pump room south. Below: the great chamber, then the old
workings, where nobody should be. Three crawls lead on from there, and one of the three vents at their ends is loose.
"""
import math
import re

import numpy as np

from ..kit.mesh import SANS, Mesh, _font, _layout, rx, ry, rz
from ..kit.place import OUT, Place
from ..kit.stone import heap
from ..kits.harrow import KIT, OLD, YEL, caged_lamp, flange, gauge, valve
from ..kits.station import KIT as STATION
from ..vantry.cutting import barrow, tools

COLD, WARM, WORK = "#DDE6F2", "#FFDCB4", "#FFECD4"
LOW = -15.0
ROOF = 4.6
BLOCKS = {"A": -44.0, "B": -20.0, "C": 30.0}
DUST = (0.62, 0.61, 0.59)


def _nodes():
    """name -> (x, floor, z, half width, height), from the cave's own data."""
    text = open(f"{OUT}/../../../data/world/caves.ron").read()
    text = text[text.index('name: "Hale Mine"'):]
    num = r"(-?[\d.]+)"
    return {m[0]: tuple(map(float, m[1:])) for m in re.findall(rf'\("(\w+)", \({num}, {num}, {num}\), {num}, {num}\)', text)}


N = _nodes()


# ---------------------------------------------------------------- parts
def prop(p, m, at, yaw, half, h, old=False, far_side=True):
    """A steel set across a tunnel that runs along local X: two posts let into the walls, a beam, knees, and blocks up to the rock."""
    at, q = np.asarray(at, float), ry(yaw)
    b = Mesh()
    mat, col = ("rust", 0.8) if old else ("yellow", OLD)
    z = half - 0.42
    top = 0.68 * h
    for s in (-1, 1):
        b.box(mat, (0.2, top, 0.2), (0, top / 2, s * z), bevel=0.012, color=col)
        b.box("steel_dark", (0.42, 0.05, 0.42), (0, 0.025, s * z), bevel=0.008)
        b.beam(mat, (0, top - 0.75, s * (z - 0.05)), (0, top - 0.05, s * (z - 0.75)), 0.11, color=col)
        b.collide((0.24, top, 0.24), (0, top / 2, s * z))
    b.box(mat, (0.2, 0.24, 2 * z + 1.0), (0, top + 0.12, 0), bevel=0.012, color=col)
    for s in (-0.72, 0, 0.72):  # blocked up tight to the roof
        b.box("timber_dark", (0.16, h - top, 0.2), (0, top + 0.24 + (h - top) / 2, s * z), bevel=0)
    m.merge(b, at, q)
    p.colliders += [(at + q @ np.asarray(c), half_, q @ r, None) for c, half_, r in b.col]
    m.col = []


def lamp(p, m, at, color=COLD, energy=3.0, reach=9.0, cord=0.0, warm=True, light=True):
    """A caged lamp on a cord from the roof, and its light."""
    at = np.asarray(at, float)
    if cord:
        p.hung.append(at + [0, cord, 0])
        m.rod("rubber", at, at + [0, cord, 0], 0.012, seg=5, caps=True)
    caged_lamp(m, at)
    if light:
        p.light(at - [0, 0.45, 0], color, energy, reach, far=46)


def board(p, m, at, yaw, lines, w, size=0.24, rods=1.2, legs=False, tone="black", back=True):
    """A sign that says the same on both sides, on its front alone, or `back`, in letters small enough for the board. It hangs from the roof on rods, or stands on two legs. Gives its height."""
    at, q = np.asarray(at, float), ry(yaw)
    size *= min(1, (w - 0.24) / max(_layout(t, SANS, 0.05)[1] * size / _font(SANS)[2] for t, _ in lines))
    b, gap = Mesh(), size * 1.45
    h = gap * len(lines) + 0.18
    b.box(tone, (w, h, 0.05), bevel=0.01)
    for x, y, a, c in ((0, h / 2, w, 0.04), (0, -h / 2, w, 0.04)):
        b.box("steel_dark", (a + 0.04, c, 0.08), (x, y, 0), bevel=0.006)
    for s in (-1, 1):
        b.box("steel_dark", (0.04, h, 0.08), (s * w / 2, 0, 0), bevel=0.006)
        if legs:
            b.box("steel_dark", (0.07, at[1] + h / 2 - legs + 0.05, 0.07), (s * (w / 2 - 0.035), (legs - at[1] + h / 2) / 2 - 0.02, -0.06 if s else 0), bevel=0.006)
        elif rods:
            b.rod("steel_dark", (s * (w / 2 - 0.2), h / 2, 0), (s * (w / 2 - 0.2), h / 2 + rods, 0), 0.016, seg=6, caps=True)
            p.hung.append(at + q @ np.array([s * (w / 2 - 0.2), h / 2 + rods, 0]))
    sides = (0, 180) if back else (0,)
    p.signs += [(at, q @ ry(turn), w - 0.24, h - 0.18) for turn in sides]
    for turn in sides:
        for i, (text, mat) in enumerate(back if turn and back is not True else lines):
            b.text(mat, text, size, ry(turn) @ np.array([0, h / 2 - 0.09 - gap * (i + 0.5) - size * 0.36, 0.027]), ry(turn), depth=0.004, track=0.05)
    m.merge(b, at, q)
    return h


def bar(m, mat, a, b, w, h, **k):
    """A level bar from a to b that keeps its top up."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    d = b - a
    q = ry(-math.degrees(math.atan2(d[2], d[0]))) @ rz(math.degrees(math.atan2(d[1], math.hypot(d[0], d[2]))))
    m.box(mat, (np.linalg.norm(d) + 0.004, h, w), (a + b) / 2, q, bevel=0, **k)


def rails(p, m, path, y, stop=(True, True)):
    """A tramway along (x, z) points: ballast, sleepers bedded in it, two rails, and a buffer at each end."""
    path = np.asarray(path, float)
    seg = np.linalg.norm(np.diff(path, axis=0), axis=1)
    run = np.r_[0, np.cumsum(seg)]
    long = run[-1]
    at = lambda s: np.array([np.interp(s, run, path[:, 0]), np.interp(s, run, path[:, 1])])
    way = lambda s: (lambda d: d / np.linalg.norm(d))(at(min(s + 0.4, long)) - at(max(s - 0.4, 0)))
    g = np.random.default_rng(int(abs(path[0, 0]) * 7 + long))
    edge = [0.92 + 0.12 * g.random() for _ in range(400)]

    def bed(u, v):
        s, w = u * long, 1 - 2 * v
        c, d = at(s), way(s)
        side = np.array([-d[1], d[0]]) * w * edge[int(s / 0.8) % 400]
        return c[0] + side[0], y + 0.045 - 0.11 * abs(w) ** 4 + 0.008 * math.sin(9 * s + 5 * w), c[1] + side[1]
    m.sheet("stone", bed, max(4, int(long / 0.8)), 8, color=(0.66, 0.65, 0.62), both=False)
    for i in range(int(long / 0.75) + 1):
        c, d = at(i * 0.75), way(i * 0.75)
        m.box("timber_dark", (0.22, 0.14, 1.36), (c[0], y - 0.005 + 0.006 * g.random(), c[1]), ry(-math.degrees(math.atan2(d[1], d[0])) + 3 * (g.random() - 0.5)), bevel=0.012, color=0.75 + 0.3 * g.random())
    n = max(1, int(round(long / 2.0)))
    for w in (-0.42, 0.42):
        pts = []
        for i in range(n + 1):
            s = long * i / n
            c, d = at(s), way(s)
            pts.append(np.array([c[0] - d[1] * w, y + 0.078, c[1] + d[0] * w]))
        for a, b in zip(pts, pts[1:]):
            bar(m, "steel", a, b, 0.056, 0.03, color=0.85)
            bar(m, "rust", a - [0, 0.035, 0], b - [0, 0.035, 0], 0.022, 0.05)
            bar(m, "rust", a - [0, 0.058, 0], b - [0, 0.058, 0], 0.11, 0.014)
    for on, s, k in ((stop[0], 0.0, 1), (stop[1], long, -1)):
        if on:
            c, d = at(s), way(s) * k
            q = ry(-math.degrees(math.atan2(d[1], d[0])))
            b = Mesh()
            for z in (-0.42, 0.42):
                b.box("timber", (0.2, 0.85, 0.2), (-0.1, 0.42, z), bevel=0.015)
                b.beam("timber", (0.55, 0.06, z), (-0.05, 0.68, z), 0.12)
            b.box("timber", (0.2, 0.24, 1.3), (0.08, 0.62, 0), bevel=0.015).box("rubber", (0.05, 0.16, 0.9), (0.2, 0.62, 0), bevel=0.015)
            m.merge(b, (c[0], y, c[1]), q)
            p.collide((0.5, 0.85, 1.3), (c[0], y + 0.42, c[1]), q)


def face(p, m, n, at, yaw, stones=70):
    """A place to dig. `at` is where the digger stands, looking along -Z before `yaw`; the wall is a step and a half ahead.
    Broken ore lies under it on both sides, and the way up to the face is clear."""
    at, q = np.asarray(at, float), ry(yaw)
    p.point(f"ore_{n}", "terminal", at, 1.7, yaw, label="Ore face")
    p.light(at + q @ np.array([0, 2.3, 0.2]), WORK, 2.6, 5.5, far=46)
    for s, k in ((-1, 1.0), (1, 0.7)):
        c = at + q @ np.array([s * 1.7, 0, -0.95])
        b = Mesh()
        heap(b, (0, 0, 0), 0.95 * k + 0.2, 0.95 * k, int(stones * k), 0.44, 100 * n + s, ore=0.5, wall=True)
        m.merge(b, c, q)
        p.colliders += [(c + q @ np.asarray(o), h, q @ r, None) for o, h, r in b.col]
        m.col = []
    g = np.random.default_rng(n)
    for _ in range(5):  # what rolled away, off to the sides
        s = 1 if g.random() < 0.5 else -1
        heap(m, at + q @ np.array([s * g.uniform(1.0, 2.6), 0, g.uniform(-0.2, 0.7)]), 0.05, 0.05, 1, 0.22, int(g.integers(1e6)), ore=0.5, solid=False)


def stand(p, m, make, at, yaw):
    """One of the cutting's tools, stood here."""
    b = Mesh()
    make(b, (0, 0, 0), np.eye(3))
    q = ry(yaw)
    m.merge(b, at, q)
    p.colliders += [(np.asarray(at, float) + q @ np.asarray(c), h, q @ r, None) for c, h, r in b.col]
    m.col = []


def crates(p, m, at, yaw, seed=1):
    """Two or three timber boxes, enough to crouch behind."""
    g, q = np.random.default_rng(seed), ry(yaw)
    for x, y, s in ((-0.5, 0, 0.9), (0.55, 0, 0.8), (-0.25, 0.9, 0.62))[:2 + int(g.random() < 0.6)]:
        c = np.asarray(at, float) + q @ np.array([x, y + s / 2, 0.1 * g.random()])
        t = q @ ry(8 * (g.random() - 0.5))
        b = Mesh().box("timber", (s, s, s), bevel=0.01, color=0.75 + 0.2 * g.random())
        for a in (-1, 1):
            for k in (-1, 1):
                b.box("timber_dark", (0.07, s + 0.02, 0.03), (a * (s / 2 - 0.05), 0, k * (s / 2 + 0.01)), bevel=0.004)
                b.box("timber_dark", (0.03, s + 0.02, 0.07), (a * (s / 2 + 0.01), 0, k * (s / 2 - 0.05)), bevel=0.004)
                b.box("timber_dark", (s + 0.02, 0.07, 0.03), (0, a * (s / 2 - 0.05), k * (s / 2 + 0.01)), bevel=0.004)
        m.merge(b, c, t)
        p.collide((s, s, s), c, t)


def drums(p, m, at, seed):
    g = np.random.default_rng(seed)
    for x, z in ((0, 0), (0.62, 0.1), (0.25, 0.58)):
        c = np.asarray(at, float) + [x, 0, z]
        col = ("blue_grey", "red", "rust")[g.integers(3)]
        m.cyl(col, 0.28, 0.86, c, seg=18, color=0.8)
        for y in (0.0, 0.28, 0.56, 0.83):
            m.cyl("steel_dark" if y in (0.0, 0.83) else col, 0.292, 0.035, c + [0, y, 0], seg=18, color=0.75)
        p.collide((0.5, 0.88, 0.5), c + [0, 0.44, 0])


def pump(p, at, yaw):
    """A mine pump that is whole from every side: motor, coupling, casing, suction from the sump and a riser to the roof."""
    m = Mesh()
    # bed
    m.box("concrete", (3.0, 0.16, 1.2), (0, 0.08, 0), bevel=0.02, color=0.7)
    for z in (-0.32, 0.32):
        m.box("steel_dark", (2.7, 0.12, 0.12), (0, 0.22, z), bevel=0.01)
    # motor, lying along X, with cooling fins, end caps, feet and a cable box
    y = 0.68
    m.rod("blue_grey", (-1.2, y, 0), (-0.15, y, 0), 0.33, seg=24, caps=True)
    for i in range(12):
        a = math.radians(30 * i)
        m.box("blue_grey", (0.9, 0.05, 0.03), (-0.68, y + 0.345 * math.sin(a), 0.345 * math.cos(a)), rx(-30 * i + 90), bevel=0, color=0.85)
    for x in (-1.24, -0.13):
        m.rod("steel_dark", (x - 0.04, y, 0), (x + 0.04, y, 0), 0.365, seg=24, caps=True)
    m.rod("steel_dark", (-1.42, y, 0), (-1.28, y, 0), 0.27, seg=20, caps=True)
    for x in (-1.05, -0.3):
        m.box("steel_dark", (0.14, 0.24, 0.62), (x, 0.38, 0), bevel=0.01)
    m.box("steel_dark", (0.34, 0.2, 0.24), (-0.7, y + 0.42, 0), bevel=0.015)
    m.tube("rubber", [(-0.7, y + 0.5, -0.1), (-0.7, y + 0.7, -0.3), (-0.75, y + 0.3, -0.55), (-0.8, 0.1, -0.62), (-1.6, 0.03, -0.62)], 0.022, seg=6)
    # shaft and guard
    m.rod("steel_bright", (-0.1, y, 0), (0.32, y, 0), 0.05, seg=10, caps=True)
    m.rod("yellow", (0.02, y, 0), (0.2, y, 0), 0.15, seg=16, caps=True, color=YEL)
    # casing: a flat drum with a throat going up
    m.rod("red", (0.34, y, 0), (0.7, y, 0), 0.44, seg=28, caps=True, color=0.9)
    for x in (0.33, 0.71):
        m.rod("steel_dark", (x - 0.02, y, 0), (x + 0.02, y, 0), 0.47, seg=28, caps=True)
    for i in range(10):
        a = math.radians(36 * i)
        m.rod("steel", (0.28, y + 0.41 * math.sin(a), 0.41 * math.cos(a)), (0.76, y + 0.41 * math.sin(a), 0.41 * math.cos(a)), 0.018, seg=6, caps=True)
    m.box("steel_dark", (0.3, 0.2, 0.7), (0.52, 0.32, 0), bevel=0.01)
    # suction: straight out of the middle, a bend, and down through the floor
    m.tube("steel", [(0.7, y, 0), (1.05, y, 0), (1.22, y - 0.04, 0), (1.3, y - 0.2, 0), (1.3, 0.3, 0), (1.3, -0.1, 0)], 0.13, seg=16)
    flange(m, (0.8, y, 0), 0.13, 0)
    flange(m, (1.3, 0.2, 0), 0.13, 1)
    # riser: up from the casing, a valve, and into the roof
    m.tube("steel", [(0.52, y + 0.3, -0.2), (0.52, y + 0.9, -0.2), (0.52, 6.0, -0.2)], 0.11, seg=16)
    for h in (1.25, 1.75, 3.2):
        flange(m, (0.52, h, -0.2), 0.11, 1)
    m.sphere("steel_dark", 0.19, (0.52, 1.5, -0.2), 14, 8)
    valve(m, (0.52, 1.5, 0.2), 0.2)
    m.rod("steel_dark", (0.52, 1.5, -0.1), (0.52, 1.5, 0.05), 0.05, seg=10, caps=True)
    m.rod("steel_dark", (0.52, 2.05, -0.2), (0.52, 2.05, 0.02), 0.02, seg=8, caps=True)
    gauge(m, (0.52, 2.05, 0.0), 0.11, -60)
    m.collide((3.0, 1.1, 1.0), (0, 0.55, 0)).collide((0.4, 3, 0.4), (0.52, 1.5, -0.2))
    p.hung.append(np.asarray(at, float) + ry(yaw) @ np.array([0.52, 6.0, -0.2]))
    return Mesh().merge(m, at, ry(yaw))


def pipe_run(p, m, x0, x1, y, z, r, mat):
    """A pipe along the street, hung from the roof, that turns up into the rock at both ends."""
    m.tube(mat, [(x0, y + 2.4, z), (x0, y + 0.3, z), (x0 + 0.08, y + 0.08, z), (x0 + 0.3, y, z), (x1 - 0.3, y, z), (x1 - 0.08, y + 0.08, z), (x1, y + 0.3, z), (x1, y + 2.4, z)], r, seg=12)
    p.hung += [np.array([x0, y + 2.4, z]), np.array([x1, y + 2.4, z])]
    n = max(1, int((x1 - x0) / 3.6))
    for i in range(1, n):
        x = x0 + (x1 - x0) * i / n
        flange(m, (x, y, z), r, 0, "steel_dark")
        m.rod("steel_dark", (x + 0.3, y + r, z), (x + 0.3, y + 2.2, z), 0.012, seg=6, caps=True)
        p.hung.append(np.array([x + 0.3, y + 2.2, z]))
        m.rod("steel_dark", (x + 0.27, y, z), (x + 0.33, y, z), r + 0.015, seg=12, caps=True)


# ---------------------------------------------------------------- the top level
def street(p):
    m = Mesh()
    for x in (-56, -50, -38, -32, -26, -13, 14, 20, 24, 36, 42, 47):
        prop(p, m, (x, 0, 0), 0, 3.2, ROOF)
        lamp(p, m, (x, 0.68 * ROOF - 0.02, 0.35 if x % 4 else -0.35), COLD, 2.8, 9)
    rails(p, m, [(-55, 1.1), (47, 1.1)], 0.0)
    for x, a in ((-51, 0), (-11, 0), (16.5, 0), (45.2, 0)):
        p.put("hp_ore_cart", (x, 0.05, 1.1), a)
    for a, b in ((-57, -8.6), (16.8, 47)):
        pipe_run(p, m, a, b, 2.72, -2.05, 0.08, "red")
        pipe_run(p, m, a + 0.4, b - 0.4, 2.98, -2.2, 0.05, "steel")
    # the gate, shut: a concrete bulkhead with a steel leaf
    m.box("concrete", (1.2, 7, 10), (-61.2, 3, 0), bevel=0.03, color=0.75)
    m.box("yellow", (0.16, 3.7, 4.4), (-60.56, 1.8, 0), bevel=0.02, color=OLD)
    for s in (-1, 1):
        m.box("steel_dark", (0.2, 3.4, 1.95), (-60.5, 1.7, s * 1.0), bevel=0.02)
        for y in (0.5, 1.7, 2.9):
            m.box("steel", (0.08, 0.16, 1.85), (-60.38, y, s * 1.0), bevel=0.01, color=0.7)
        m.rod("steel_bright", (-60.28, 1.0, s * 0.22), (-60.28, 1.6, s * 0.22), 0.025, seg=8, caps=True)
    m.box("lamp_red", (0.06, 0.12, 0.5), (-60.44, 3.85, 0), bevel=0.01)
    p.light((-59.8, 3.4, 0), "#FF6A50", 0.9, 4, far=40)
    p.collide((1.6, 7, 10), (-61.1, 3, 0))
    m.text("paint_white", "OPENS WHEN YOUR TIME IS UP", 0.19, (-60.4, 2.2, 0), ry(90), depth=0.004, track=0.05)  # lower than the steels in front of it
    for name, x in BLOCKS.items():
        board(p, m, (x, 3.35, -2.35), 0, [(f"BLOCK {name}  CELLS", "yellow")], 2.7, 0.27, rods=1.3)
        board(p, m, (x, 3.35, 2.35), 0, [(f"BLOCK {name}  DIG HERE", "lamp_amber")], 3.0, 0.27, rods=1.3)
    p.own_mesh("street", m, indoors=True, solid=False)


def cells(p):
    m = Mesh()
    for i, (name, x) in enumerate(BLOCKS.items()):
        # bars across the way in, with the gate standing open against them
        for s in (-1, 1):
            for b in range(7):
                a = s * (0.85 + 0.2 * b)
                m.rod("steel_dark", (x + a, 0, -7), (x + a, 3.3, -7), 0.022, seg=6)
            for y in (0.12, 1.2, 2.6):
                m.box("steel_dark", (1.4, 0.07, 0.05), (x + s * 1.5, y, -7), bevel=0.006)
            p.collide((1.4, 3.2, 0.12), (x + s * 1.5, 1.6, -7))
        for b in range(7):
            m.rod("steel_dark", (x + 0.86, 0.1, -7.15 - 0.22 * b), (x + 0.86, 2.4, -7.15 - 0.22 * b), 0.02, seg=6, caps=True)
        for y in (0.12, 1.2, 2.4):
            m.box("steel_dark", (0.05, 0.07, 1.45), (x + 0.86, y, -7.8), bevel=0.006)
        p.collide((0.08, 2.4, 1.5), (x + 0.86, 1.2, -7.85))
        for s in (-1, 1):
            for z in (-12.0, -15.0, -18.0, -21.0, -24.0):
                p.put("hp_bunk", (x + s * 4.35, 0, z), -90 * s)      # their ladders and open sides to the room
        for z in (-14.5, -21.5):
            p.put("hp_table", (x, 0, z), 90)
            lamp(p, m, (x, 3.0, z), WARM, 3.4, 9, cord=2.2)
        lamp(p, m, (x, 2.9, -10), WARM, 2.0, 6.5, cord=2.2)
        # what they get through the days with
        g = np.random.default_rng(30 + i)
        for k in range(6):
            p.put("hp_bucket", (x + g.choice((-1, 1)) * g.uniform(2.9, 3.2), 0, -10.5 - 2.9 * k), 360 * g.random())
        tally(m, (x + (2.0 if i % 2 else -2.0), 1.6, -7.09), 0, 23 + 9 * i, i)
        p.spawn(f"cell_{i + 1}", (x, 0.05, -10.5), 180)
        p.resident((x - 2.6, 0, -13.4, 25, 90), (x - 2.4, 0, -19, 14, 60), body=("m", "f", "m2")[i], dye="#C2622B")
        p.resident((x + 1.7, 0, -22.4, 40, -90), body=("f2", "m", "f")[i], dye="#C2622B")
    p.own_mesh("cells", m, indoors=True, solid=False)


def tally(m, at, yaw, n, seed, size=0.13):
    """Days scratched on something: fives, struck through."""
    g, q, at = np.random.default_rng(seed), ry(yaw), np.asarray(at, float)
    m.box("steel_dark", (1.1, 0.62, 0.02), at + q @ np.array([0, 0, -0.012]), q, bevel=0.004)
    for k in range(n):
        five, one = divmod(k, 5)
        c = at + q @ np.array([-0.42 + 0.2 * (five % 5) + (0.03 * one if one < 4 else 0.045), 0.18 - 0.18 * (five // 5), 0.0])
        m.box("paint_white", (0.009, size * g.uniform(0.85, 1.1), 0.008), c, q @ rz(-62 if one == 4 else 5 * g.normal()), bevel=0, color=0.75)


def digs(p):
    m = Mesh()
    spots = {"A": ((-43.00, 31.40, 180), (-53.6, 31.2, 90), (-35.10, 33.73, 215), (-47.80, 17.50, 90)),
             "B": ((-19.60, 31.40, 180), (-27.05, 35.79, 150), (-10.4, 32.8, -110), (-16.4, 17.0, -90)),
             "C": ((31.00, 31.40, 180), (20.94, 33.55, 130), (39.67, 34.97, 215), (26.4, 17.0, 90))}
    n = 0
    for name, x in BLOCKS.items():
        for sx, sz, yaw in spots[name]:
            n += 1
            face(p, m, n, (sx, 0, sz), yaw)
        a, b, c = (N[f"{name.lower()}f{k}"] for k in ("", "1", "2"))
        prop(p, m, (a[0], 0, a[2] - 1.0), 90, 2.4, 3.8)
        prop(p, m, ((a[0] + b[0]) / 2, 0, 13.2), 90, 3.1, 4.2)
        lamp(p, m, (a[0], 2.55, a[2] - 1.0), WORK, 2.6, 7)
        lamp(p, m, (b[0], 3.0, b[2] + 1), WORK, 3.6, 10, cord=2.6)
        lamp(p, m, (c[0], 3.2, c[2] - 1.5), WORK, 4.2, 11, cord=3.0)
        for k in ("3", "4"):
            d = N[f"{name.lower()}f{k}"]
            lamp(p, m, (d[0], 2.5, d[2] - 0.6), WORK, 2.6, 7, cord=2.2)
        stand(p, m, tools, (b[0] + (2.7 if name != "B" else -2.7), 0, b[2] - 0.5), 90)
        stand(p, m, barrow, (c[0] + 1.6, 0, c[2] - 2.6), 25 + 60 * n)
        p.put("hp_ore_cart", (c[0] - 2.6, 0.0, c[2] - 2.0), 70)
        p.resident((c[0] - 0.6, 0, c[2] + 0.8, 30, 180), (b[0] + 0.4, 0, b[2] + 1.6, 6, 0), body="m2" if name == "B" else "m", dye="#C2622B")
    p.own_mesh("digs", m, indoors=True, solid=False)


def hall(p):
    m = Mesh()
    x = 4.0
    # weigh gate: a scale under a yellow frame, dial, and the score of the blocks over it
    p.put("hp_scale", (x, 0, -2.6), 180)
    p.point("weigh_1", "terminal", (x, 0.09, -2.9), 1.9, label="Weigh gate")
    for s in (-1, 1):
        m.box("yellow", (0.3, 4.2, 0.3), (x + s * 2.3, 2.1, -2.6), bevel=0.015, color=YEL)
        m.box("steel_dark", (0.6, 0.06, 0.6), (x + s * 2.3, 0.03, -2.6), bevel=0.01)
        p.collide((0.32, 4.2, 0.32), (x + s * 2.3, 2.1, -2.6))
        # a green lamp in its housing, fed from above
        m.box("steel_dark", (0.2, 0.26, 0.05), (x + s * 2.3, 1.5, -2.43), bevel=0.012)
        m.box("lamp_green", (0.12, 0.12, 0.012), (x + s * 2.3, 1.52, -2.402), bevel=0.004)
        for dx, dy, w, h in ((0, 0.07, 0.15, 0.018), (0, -0.07, 0.15, 0.018), (-0.068, 0, 0.016, 0.14), (0.068, 0, 0.016, 0.14)):
            m.box("steel_dark", (w, h, 0.03), (x + s * 2.3 + dx, 1.52 + dy, -2.395), bevel=0.003)
        m.rod("steel_dark", (x + s * 2.3, 1.62, -2.435), (x + s * 2.3, 4.05, -2.435), 0.012, seg=8)
    m.box("yellow", (5.2, 0.34, 0.34), (x, 4.2, -2.6), bevel=0.015, color=YEL)
    board(p, m, (x, 3.45, -2.6), 0, [("WEIGH YOUR ORE HERE", "lamp_green"), ("10 KG IS 6 SECONDS OFF YOUR TIME", "paint_white"), ("AND 1 SECOND FOR EVERYONE IN YOUR BLOCK", "paint_white")], 3.9, 0.19, rods=0.2)
    del p.hung[-2:]  # from the frame, not the rock
    p.light((x, 3.4, -4.0), "#C9F5D4", 2.0, 6, far=45)
    # the plan of the shift, on legs, with its own lamp
    for sx, yaw in ((x - 5.0, 60), (x + 5.0, -60)):
        h = board(p, m, (sx, 1.75, 2.9), yaw, [("YOUR SHIFT", "yellow"), ("1  DIG AT YOUR BLOCK'S FACE", "paint_white"), ("2  BRING IT TO THE WEIGH GATE", "paint_white"), ("3  MEND OR COOK FOR A BREAK", "paint_white"), ("YOU GO HOME WHEN YOUR TIME IS UP", "paint_white")], 2.8, 0.16, legs=0.02)
        p.collide((2.8, h, 0.14), (sx, 1.75, 2.9), ry(yaw))
        for k in (-1.365, 1.365):
            p.collide((0.1, 1.3, 0.14), np.array([sx, 0.65, 2.9]) + ry(yaw) @ np.array([k, 0, -0.06]), ry(yaw))
        p.light((sx, 3.0, 2.3), WORK, 1.4, 4.5, far=40)
    for a in range(0, 360, 90):
        c = (x + 3.8 * math.cos(math.radians(a + 45)), 4.4, 3.8 * math.sin(math.radians(a + 45)))
        lamp(p, m, c, COLD, 3.2, 11, cord=2.6)
    board(p, m, (x, 3.1, -9.0), 0, [("CANTEEN", "yellow")], 1.9, 0.26, rods=1.9, back=False)
    board(p, m, (x, 3.1, -12.2), 180, [("WEIGH GATE", "yellow")], 2.1, 0.26, rods=1.3, back=False)
    board(p, m, (x, 3.1, 8.8), 180, [("PUMP ROOM", "yellow")], 2.1, 0.26, rods=2.2, back=False)
    board(p, m, (x, 3.1, 11.8), 0, [("WEIGH GATE", "yellow")], 2.1, 0.26, rods=1.3, back=False)
    board(p, m, (x - 9.5, 3.3, 0), 90, [("A  B   CELLS AND DIGGING", "paint_white")], 3.6, 0.22, rods=2.5, back=[("WEIGH GATE   CANTEEN", "paint_white")])
    board(p, m, (x + 9.3, 3.3, 0), -90, [("C   LIFT", "paint_white")], 2.2, 0.24, rods=2.6, back=False)
    board(p, m, (x + 11.2, 3.3, 0), 90, [("WEIGH GATE", "paint_white")], 2.2, 0.24, rods=1.7, back=False)
    # the lamp rack, to be mended
    b = Mesh()
    b.box("steel_dark", (2.0, 1.7, 0.1), (0, 1.15, 0), bevel=0.01)
    for s in (-1, 1):
        b.box("steel_dark", (0.09, 2.0, 0.5), (s * 1.0, 1.0, 0.1), bevel=0.01)
    for k in range(3):
        b.box("steel", (1.95, 0.04, 0.34), (0, 0.55 + 0.5 * k, 0.2), bevel=0.004)
        for j in range(5):
            if (k, j) != (1, 3):
                b.cyl("yellow", 0.06, 0.16, (-0.76 + 0.38 * j, 0.57 + 0.5 * k, 0.2), seg=12, color=YEL)
                b.cyl("lamp_warm" if (3 * k + j) % 4 else "glass_dark", 0.045, 0.05, (-0.76 + 0.38 * j, 0.73 + 0.5 * k, 0.2), seg=12)
    b.box("lamp_amber", (0.1, 0.06, 0.03), (0.8, 1.9, 0.07), bevel=0)
    m.merge(b, (x + 5.4, 0, -4.0), ry(-55))
    p.collide((2.1, 2.0, 0.5), (x + 5.4, 1.0, -4.0), ry(-55))
    p.point("mend_2", "terminal", (x + 4.6, 0, -3.3), 1.5, label="Mend the lamps")
    heap(m, (x - 5.6, 0, -3.4), 1.4, 1.1, 130, 0.42, 5, ore=0.6)
    p.colliders += [(c, h, r, None) for c, h, r in m.col]
    m.col = []
    crates(p, m, (x + 0.2, 0, 6.6), 90, 3)
    p.resident((x - 2.2, 0, -4.6, 18, -90), (x - 3.0, 0, 1.0, 9, 0), (x + 3.0, 0, 2.0, 12, 60), body="m", dye="#4C5A66")
    p.own_mesh("hall", m, indoors=True, solid=False)


def canteen(p):
    m = Mesh()
    x = 4.0
    prop(p, m, (x, 0, -10.6), 90, 2.4, 3.6)
    p.hung.append(np.array([x - 4.2, 3.93, -26.5]) + ry(40) @ np.array([0, 0, -0.18]))  # the stove's flue
    p.put("hp_stove", (x - 4.2, 0, -26.5), 40).put("hp_counter", (x + 0.6, 0, -29.6), 0)
    p.point("cook_1", "terminal", (x - 3.3, 0, -25.5), 1.6, label="Cook for the block")
    for a, z in ((-2.6, -17.0), (2.6, -17.0), (-2.2, -21.4), (2.6, -21.6)):
        p.put("hp_table", (x + a, 0, z), 90)
    board(p, m, (x, 2.9, -24.0), 0, [("EAT WHAT YOU COOK", "paint_white")], 3.2, 0.24, rods=1.4)
    for a, z in ((-2.5, -17), (2.5, -19), (0, -25.5)):
        lamp(p, m, (x + a, 2.9, z), WARM, 3.6, 9.5, cord=2.0)
    p.resident((x + 0.6, 0, -27.6, 30, 0), body="f2", dye="#E4DDD2")
    p.resident((x + 0.9, 0, -17.2, 30, -90), body="m2", dye="#C2622B")
    p.own_mesh("canteen", m, indoors=True, solid=False)


def works(p):
    m = Mesh()
    x = 4.0
    prop(p, m, (x, 0, 10.2), 90, 2.4, 3.6)
    b = pump(p, (x - 0.4, 0, 20.2), 0)
    p.colliders += [(c, h, r, None) for c, h, r in b.col]
    b.col = []
    m.merge(b)
    p.point("mend_1", "terminal", (x + 0.1, 0, 18.7), 1.6, label="Mend the pump")
    b = pump(p, (x + 3.2, 0, 17.0), 90)
    p.colliders += [(c, h, r, None) for c, h, r in b.col]
    b.col = []
    m.merge(b)
    lamp(p, m, (x, 2.8, 16.4), WORK, 3.6, 9.5, cord=2.4)
    p.put("hp_toolbox", (x - 1.9, 0, 18.4), 30)
    drums(p, m, (x - 3.9, 0, 17.4), 2)
    p.own_mesh("works", m, indoors=True, solid=False)


# ---------------------------------------------------------------- the lift
def lift(p):
    m = Mesh()
    x, z, w = 55.0, -3.3, 1.55
    # deck over the mouth of the shaft, with a square hole for the platform
    for a, b, c, d in ((-3.6, -w, -3.6, 3.0), (w, 3.6, -3.6, 3.0), (-w, w, -3.6, -w), (-w, w, w, 3.0)):
        m.box("steel_dark", (b - a, 0.1, d - c), (x + (a + b) / 2, 0.0, z + (c + d) / 2), bevel=0)
        p.collide((b - a, 0.3, d - c), (x + (a + b) / 2, -0.1, z + (c + d) / 2))
    for s in (-1, 1):  # guide posts the whole way
        for k in (-1, 1):
            m.box("yellow", (0.14, 22.0, 0.14), (x + s * (w + 0.12), LOW + 11.0, z + k * (w + 0.12)), bevel=0, color=OLD)
        for y0, side in ((0.05, 1), (LOW, 1)):
            for y in (0.55, 1.1):
                m.box("yellow", (0.06, 0.06, 2 * w + 0.3), (x + s * (w + 0.12), y0 + y, z), bevel=0.006, color=YEL)
            p.collide((0.1, 1.15, 2 * w + 0.3), (x + s * (w + 0.12), y0 + 0.58, z))
    for y in (0.55, 1.1):
        m.box("yellow", (2 * w + 0.3, 0.06, 0.06), (x, 0.05 + y, z - w - 0.12), bevel=0.006, color=YEL)
    p.collide((2 * w + 0.3, 1.15, 0.1), (x, 0.6, z - w - 0.12))
    m.box("steel_dark", (2 * w + 0.7, 0.3, 0.3), (x, 5.3, z), bevel=0.01)
    m.rod("steel", (x, 5.75, z - 0.35), (x, 5.75, z + 0.35), 0.42, seg=24, caps=True)
    k = Mesh()
    k.box("steel_dark", (2 * w, 0.12, 2 * w), (0, -0.05, 0), bevel=0.01).box("grating", (2 * w - 0.2, 0.02, 2 * w - 0.2), (0, 0.02, 0), bevel=0)
    for s in (-1, 1):
        for y in (0.55, 1.1):
            k.box("yellow", (0.05, 0.05, 2 * w), (s * (w - 0.04), y, 0), bevel=0.006, color=YEL)
        k.beam("yellow", (s * (w - 0.04), 0, 0), (s * (w - 0.04), 2.7, 0), 0.08, color=YEL)
        k.collide((0.08, 1.15, 2 * w), (s * (w - 0.04), 0.58, 0))
    k.box("yellow", (2 * w, 0.1, 0.12), (0, 2.7, 0), bevel=0.01, color=YEL)
    k.collide((2 * w, 0.12, 2 * w), (0, -0.05, 0))
    p.moving("lift_mine", "lift", k, (x, LOW + 0.07, z), (0, -LOW - 0.02, 0), 9.0, radius=1.7)
    gate = Mesh()
    for y in (0.15, 0.6, 1.1):
        gate.box("yellow", (2 * w, 0.06, 0.05), (0, y, 0), bevel=0.006, color=YEL)
    for a in np.linspace(-w + 0.1, w - 0.1, 7):
        gate.box("yellow", (0.03, 1.0, 0.03), (a, 0.6, 0), bevel=0, color=YEL)
    gate.collide((2 * w, 1.15, 0.08), (0, 0.6, 0))
    for name, y in (("door_lift_low", LOW), ("door_lift_top", 0.05)):
        p.moving(name, "door", Mesh().merge(gate), (x, y, z + w + 0.12), (2 * w + 0.15, 0, 0), 1.2, radius=1.8, use_at=(x, y, z + w + 0.9))
    board(p, m, (x, 3.4, z + 2.4), 0, [("LIFT", "yellow"), ("GREAT CHAMBER, 15 METRES DOWN", "paint_white")], 3.4, 0.2, rods=3.6, back=False)  # the lift's own posts stand behind it
    board(p, m, (61.5, 2.9, 4.6), 220, [("ROAD DOWN", "yellow")], 2.0, 0.24, rods=2.4, back=False)
    lamp(p, m, (x - 3.4, 4.0, 2.2), COLD, 3.4, 10, cord=2.6)
    lamp(p, m, (x + 3.2, 4.0, 1.6), COLD, 3.4, 10, cord=2.6)
    lamp(p, m, (x - 2.6, LOW + 4.0, 2.4), COLD, 3.4, 10, cord=2.6)
    p.own_mesh("lift", m, indoors=True, solid=False)


# ---------------------------------------------------------------- below
def below(p):
    m = Mesh()
    y = LOW
    # the road
    road = [np.array(N[k][:3]) for k in ("shaft", "i1", "i2", "i3", "i4", "i5", "i6", "great")]
    for k in range(1, 7):
        a, d = road[k], road[k + 1] - road[k - 1]
        yaw = -math.degrees(math.atan2(d[2], d[0]))
        prop(p, m, a, yaw, 3.0, 4.2)
        lamp(p, m, a + [0, 2.84, 0], COLD, 2.8, 9)
    # from the lift to the great chamber
    line = [(52.5, 3.4), (49.5, 6.5), (45.6, 14), (42.6, 24), (38.0, 35), (31, 43), (22, 47.5), (9, 49)]
    pts = np.array(line)
    fine = np.vstack([[pts[max(i - 1, 0)], pts[i], pts[i + 1], pts[min(i + 2, len(pts) - 1)]] for i in range(len(pts) - 1)]).reshape(-1, 4, 2)
    path = [tuple(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3)) for a, b, c, d in fine for t in np.linspace(0, 1, 6, endpoint=False)] + [line[-1]]
    rails(p, m, path, y)
    for k in ("n1", "n2"):
        a = np.array(N[k][:3])
        prop(p, m, a, 68, 3.2, 4.6)
        lamp(p, m, a + [0, 3.1, 0], COLD, 2.8, 9)
    lamp(p, m, (36, y + 3.4, 39), COLD, 3.0, 10, cord=2.0)
    for x, z, a in ((27.4, 45.1, 25), (13.0, 48.55, 7)):
        p.put("hp_ore_cart", (x, y + 0.05, z), a)
    # the great chamber
    for x, z, rx_, rz_, n, s in ((18, 58, 3.2, 2.4, 170, 0.62), (4, 42.5, 2.4, 1.9, 110, 0.55), (22.5, 41.6, 1.8, 1.3, 70, 0.5)):
        heap(m, (x, y, z), rx_, rz_, n, s, int(x * 3 + z), ore=0.35)
    p.colliders += [(c, h, r, None) for c, h, r in m.col]
    m.col = []
    p.put("hx_cabin", (5.5, y, 60.5), 160)
    crates(p, m, (14.6, y, 62), 20, 7)
    crates(p, m, (24, y, 53.5), 75, 9)
    drums(p, m, (0.5, y, 57), 5)
    for x, z, tx, tz in ((12, 57, 6, 48), (3, 45.8, 14, 56), (21, 49, 12, 60)):  # masts with work lights
        b = Mesh()
        for a in range(3):
            b.beam("steel_dark", (0.8 * math.cos(2.1 * a), 0, 0.8 * math.sin(2.1 * a)), (0, 1.2, 0), 0.05)
        b.rod("steel_dark", (0, 0.9, 0), (0, 4.4, 0), 0.05, seg=8, caps=True)
        aim = -math.degrees(math.atan2(tz - z, tx - x))
        b.box("yellow", (0.2, 0.4, 0.9), (0.1, 4.5, 0), ry(0) @ rz(-20), bevel=0.02, color=YEL)
        b.box("lamp_cool", (0.02, 0.3, 0.8), (0.215, 4.46, 0), rz(-20), bevel=0)
        m.merge(b, (x, y, z), ry(aim))
        p.collide((0.6, 2.4, 0.6), (x, y + 1.2, z))
        p.light((x, y + 5.0, z), "#EEF3FF", 5.5, 17, far=80)
    board(p, m, (0.0, y + 3.2, 48.8), 82, [("OLD WORKINGS", "lamp_red"), ("NO PRISONERS PAST HERE", "paint_white")], 3.6, 0.24, rods=4.8)
    board(p, m, (11.2, y + 3.0, 61.0), 25, [("DIGGING FOR ALL BLOCKS", "lamp_amber")], 3.2, 0.2, legs=y + 0.02)
    for n, (x, z, yaw) in enumerate(((-7.30, 78.03, 150), (-8.35, 74.53, 95), (39.18, 74.06, 210), (39.90, 70.26, -85)), 13):
        face(p, m, n, (x, y, z), yaw)
    for k in ("nb1", "nb2", "nb3", "nb4"):
        a = np.array(N[k][:3])
        lamp(p, m, a + [0, 3.0, 0], WORK, 3.4, 10, cord=2.0)
    stand(p, m, tools, (-3.2, y, 73.0), 40)
    stand(p, m, barrow, (36.0, y, 69.5), 130)
    p.resident((-5.4, y, 76.4, 24, 90), (0, y, 72.5, 8, -90), body="m", dye="#C2622B")
    p.resident((37.6, y, 73.0, 30, 215), body="f", dye="#C2622B")
    p.own_mesh("below", m, indoors=True, solid=False)


def old_workings(p):
    """Room and pillar, long given up. Dark between a few lamps, with things to crouch behind."""
    m = Mesh()
    y = LOW
    # the old pumps, which still have one good one
    b = pump(p, (-20.5, y, 53.4), 0)
    p.colliders += [(c, h, r, None) for c, h, r in b.col]
    b.col = []
    m.merge(b)
    p.point("mend_3", "terminal", (-20.0, y, 51.9), 1.6, label="Mend the old pump")
    lamp(p, m, (-19, y + 3.2, 49), COLD, 2.6, 9, cord=2.2)
    crates(p, m, (-25.2, y, 47.4), 30, 21)
    for k in ("q12", "q21", "q23", "q32", "q22"):
        a = np.array(N[k][:3])
        prop(p, m, a + [3.6 if k != "q23" else 4.6, 0, 0], 0, 2.6, 3.8, old=True)
    # A lamp at each crossing, most of them dead. Which ones burn changes, so the lit glass and the light are a group of their own.
    for i in range(9):
        x, _, z = N[f"q{i // 3 + 1}{i % 3 + 1}"][:3]
        c, glass = np.array([x, y + 2.6, z]), Mesh()
        p.hung.append(c + [0, 1.6, 0])
        m.rod("rubber", c, c + [0, 1.6, 0], 0.012, seg=5, caps=True)
        caged_lamp(m, c, bulb="glass_dark")
        glass.sphere("lamp_warm", 0.058, c - [0, 0.15, 0], seg=10, rings=6, squash=1.4)
        p.own_mesh(f"glass_{i + 1}", glass, group=f"lamp_{i + 1}", indoors=True, solid=False)
        p.light(c - [0, 0.45, 0], "#FFD9A0", 1.9, 8.0, far=46, group=f"lamp_{i + 1}")
        p.spawn(f"lamp_{i + 1}", (x, y + 0.05, z), 0)
    g = np.random.default_rng(77)
    for x, z in ((-54, 24.9), (-68, 37.0), (-54, 52.9), (-46.1, 31), (-61.9, 45), (-74.0, 45.5), (-75.9, 31), (-60.2, 30.6)):  # cover, on one side of each run
        k = g.integers(3)
        if k == 0:
            heap(m, (x, y, z), 1.0, 0.8, 34, 0.5, int(-x * 9 + z), ore=0.1)
        elif k == 1:
            crates(p, m, (x, y, z), 90 * g.random(), int(-x + z))
        else:
            drums(p, m, (x, y, z), int(-x))
    p.colliders += [(c, h, r, None) for c, h, r in m.col]
    m.col = []
    p.put("hp_ore_cart", (-68.0, y, 51.3), 12).put("hp_ore_cart", (-46.4, y, 45.0), 84)
    heap(m, (-14, y, 18.7), 0.7, 0.5, 16, 0.34, 8, ore=0.0, solid=False)
    heap(m, (-54.2, y, 3.2), 2.4, 1.6, 90, 0.7, 12, ore=0.05)  # where the roof came down
    p.colliders += [(c, h, r, None) for c, h, r in m.col]
    m.col = []
    # three ways on, each behind something different. Nothing says so but the marks beside them and the draught.
    ways = {1: ((-77.6, y, 21.6), (-82, 19)), 2: ((-77.5, y, 55.0), (-81, 58)), 3: ((-60.2, y, 55.2), (-59, 60))}
    for n, (at, to) in ways.items():
        d = np.array([to[0] - at[0], to[1] - at[2]])
        yaw = math.degrees(math.atan2(-d[0], -d[1]))  # -Z looks down the crawl
        b = Mesh()
        W, H = 2.7, 2.15
        if n == 1:    # boards nailed on battens
            for i in range(10):
                b.box("timber_dark", (0.25, H - 0.05 + 0.1 * g.random(), 0.035), (-W / 2 + 0.135 + 0.27 * i, H / 2, 0), rz(1.5 * g.normal()), bevel=0.004, color=0.7 + 0.4 * g.random())
            for h in (0.35, 1.1, 1.8):
                b.box("timber", (W - 0.05, 0.12, 0.04), (0, h, 0.04), bevel=0.004, color=0.8)
        elif n == 2:  # a rusted sheet
            b.box("rust", (W, H, 0.03), (0, H / 2, 0), bevel=0.004, color=0.8)
            for i in range(-6, 7):
                b.box("rust", (0.06, H - 0.05, 0.03), (0.205 * i, H / 2, 0.025), bevel=0.008, color=0.7)
        else:         # netting with sacking behind it
            b.box("cloth", (W - 0.05, H - 0.05, 0.03), (0, H / 2, -0.03), bevel=0.01, color=(0.3, 0.27, 0.22))
            b.box("grating", (W, H, 0.01), (0, H / 2, 0.01), bevel=0)
            for s in (-1, 1):
                b.rod("rust", (s * W / 2, 0, 0.01), (s * W / 2, H, 0.01), 0.018, seg=6, caps=True)
            b.rod("rust", (-W / 2, H, 0.01), (W / 2, H, 0.01), 0.018, seg=6, caps=True)
        b.collide((W, H, 0.08), (0, H / 2, 0))
        p.moving(f"door_hatch_{n}", "door", b, at, ry(yaw) @ np.array([2.5, 0, 0]), 1.6, yaw=yaw, radius=1.5, use_at=np.asarray(at) + ry(yaw) @ np.array([0, 0, 0.7]))
    p.own_mesh("old", m, indoors=True, solid=False)


def ways_out(p):
    m = Mesh()
    # two small rooms and a ledge to catch your breath in, each with something left behind
    fan = Mesh()
    for i in range(8):
        a = math.radians(45 * i)
        fan.box("rust", (0.95, 0.28, 0.02), (0.55 * math.cos(a), 0.55 * math.sin(a), 0), rz(45 * i) @ rx(28), bevel=0, color=0.8)
    fan.rod("steel_dark", (0, 0, -0.15), (0, 0, 0.15), 0.14, seg=12, caps=True)
    t = np.linspace(0, 2 * math.pi, 33)
    fan.tube("rust", np.column_stack([1.15 * np.cos(t), 1.15 * np.sin(t), 0 * t]), 0.06, seg=8, caps=False)
    for s in (-1, 1):
        fan.beam("rust", (s * 0.8, -0.85, 0), (s * 1.0, -1.35, 0), 0.1)
    m.merge(fan, (-98.4, -13.4 + 1.35, 13.4), ry(62))
    p.collide((0.3, 2.4, 2.2), (-98.4, -12.2, 13.4), ry(62 - 90))
    lamp(p, m, (-95.4, -13.4 + 2.6, 12.4), "#FFB070", 1.1, 6, cord=1.6)
    heap(m, (-97.0, -13.8, 67.4), 1.0, 0.7, 30, 0.4, 41, ore=0.3)
    p.put("hp_bucket", (-94.0, -13.8, 64.4), 10)
    lamp(p, m, (-95.6, -13.8 + 2.5, 65.6), "#FFB070", 1.1, 6, cord=1.6)
    crates(p, m, (-48.2, -13.8, 69.6), 20, 55)
    lamp(p, m, (-46.6, -13.8 + 2.4, 71.2), "#FFB070", 1.1, 6, cord=1.6)
    p.colliders += [(c, h, r, None) for c, h, r in m.col]
    m.col = []
    # at the end of each climb, a ventilation cowl let into the rock. One of the three is loose, and which one changes.
    for n, (at, back) in enumerate((((-64.77, 4.9, -37.67), (-76, -29)), ((-69.47, -3.5, 89.57), (-82, 84)), ((-26.75, -3.65, 93.62), (-29, 81))), 1):
        d = np.array([back[0] - at[0], back[1] - at[2]])
        yaw = math.degrees(math.atan2(d[0], d[1]))  # +Z looks back down the climb
        q, c = ry(yaw), np.asarray(at, float)
        b = Mesh()
        b.box("steel_dark", (1.5, 1.7, 0.9), (0, 0.95, -0.75), bevel=0.02)
        for s in (-1, 1):
            b.box("rust", (0.12, 1.5, 0.1), (s * 0.66, 0.95, -0.28), bevel=0.01).box("rust", (1.4, 0.12, 0.1), (0, 0.95 + s * 0.7, -0.28), bevel=0.01)
        for i in range(7):
            b.box("steel", (1.24, 0.03, 0.14), (0, 0.42 + 0.18 * i, -0.3), rx(35), bevel=0, color=0.6)
        for a in (-1, 1):
            for h in (-1, 1):
                b.rod("steel", (a * 0.66, 0.95 + h * 0.7, -0.24), (a * 0.66, 0.95 + h * 0.7, -0.2), 0.035, seg=6, caps=True)
        m.merge(b, c, q)
        p.collide((1.5, 1.8, 0.9), c + q @ np.array([0, 0.9, -0.75]), q)
        p.point(f"vent_{n}", "terminal", c + q @ np.array([0, 0, 0.55]), 1.5, yaw, label="Old air shaft")
        p.light(c + q @ np.array([0, 1.6, 0.5]), "#AFC6E0", 0.8, 4.5, far=35)
    # someone gave up here
    m.text("paint_white", "not this way", 0.09, (-104.6, -12.3, 42.0), ry(90), depth=0.002)
    p.own_mesh("ways", m, indoors=True, solid=False)


def build():
    p = Place("hale_prison", [STATION, KIT])
    p.spawn("arrive_1", (-57, 0.05, -0.9), -90)
    street(p)
    cells(p)
    digs(p)
    hall(p)
    canteen(p)
    works(p)
    lift(p)
    below(p)
    old_workings(p)
    ways_out(p)
    # The warders' rounds: every crossing of the old workings and the way to them.
    for k in ("q11", "q12", "q13", "q21", "q22", "q23", "q31", "q32", "q33", "g2", "g1"):
        x, y, z = N[k][:3]
        p.spawn(f"watch_{k}", (x, y + 0.05, z), 0)
    p.spawn("watch_pumps", (-19.0, LOW + 0.05, 48.0), 0)
    p.spawn("post_hall_1", (0.5, 0.05, -5.2), 200)
    p.spawn("post_lift_1", (50.5, 0.05, -1.6), 90)
    p.spawn("below", (52.6, -14.95, 1.6), 90)
    # Others who serve their time.
    for name, at, yaw in (("dig_1", (-51.6, 0.05, 30.6), 90), ("dig_2", (-12.6, 0.05, 31.4), -110), ("dig_3", (28.6, 0.05, 17.6), 90), ("canteen", (3.4, 0.05, -21.5), 0), ("cell", (-41.5, 0.05, -13.0), 0), ("below", (37.6, -14.95, 71.0), -85)):
        p.spawn("npc_" + name, at, yaw)
    p.volume("interior_mine", "interior", (-17, 0, 28), (190, 44, 146))
    p.probe((-8, 2.3, 2), (130, 5, 75), ambient="#5A6068", energy=0.35)
    p.probe((-20, LOW + 3, 45), (180, 12, 110), ambient="#50565E", energy=0.22)
    p.view("street", (-30, 1.7, -0.6), (-10, 1.6, 0.2), 74)
    p.view("cells", (-44, 1.7, -9.5), (-43, 1.2, -20), 78)
    p.view("dig", (-43.4, 1.7, 19), (-43, 1.0, 32), 76)
    p.view("hall", (-5, 1.8, 1.2), (6, 1.9, -2.2), 76)
    p.view("lift", (50, 1.7, 2.6), (55.5, 1.5, -3), 76)
    p.view("great", (30, LOW + 2.2, 47), (8, LOW + 2.0, 52), 76)
    p.view("old", (-34, LOW + 1.7, 43), (-60, LOW + 1.2, 38), 74)
    p.view("way", (-61, LOW + 1.7, 48), (-60, LOW + 0.8, 57), 74)
    return p
