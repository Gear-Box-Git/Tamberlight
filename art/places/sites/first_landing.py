"""First Landing, Oru: the town of the first winter, year 1. Five vaulted wings round a hall, half under the sand for two
hundred years. Four stand open. The fifth was sealed by order, from the hall, and nobody has been in since: it is whole,
its far end is under a dune, and there is nothing to look in by. A story turns on that (data/stories/marrow.ron).

The power can be brought back: three switches on the old cable in the works, then the generator. Then the lamps burn, and two
doors that have been shut since year 9 can be opened. They stay open after the power has failed again. The rules are in
crates/tl-server/src/old_power.rs; the group `on_term_start` is what shows only while the generator runs."""
import math

import numpy as np

from ..kit import drift as blown
from ..kit.mesh import catenary, rx, ry, rz, smooth_path
from ..kit.place import Place
from ..kits.harrow import KIT, Mesh, arrive, ground
from ..kits.station import KIT as STATION

A = 6.4                         # from the middle of the hall to each of its five walls
R = 4.6                         # inside of a wing's vault
THICK = 0.34
F = 0.12                        # floor
END = A + 25.6                  # far end of a wing
T36 = math.tan(math.radians(36))
FOOT = 14.0                     # where the sand against a wing runs out, from its middle
WALL = (0.74, 0.64, 0.54)
WARM = "#FFC98A"
ENTRY, BEDS, GARDEN, WORKS, SEALED = range(5)
SCHOOL, STORE = A + 19.4, A + 21.75      # the walls that close off a room at the end of the sleeping wing and the garden
POWERED = "on_term_start"
TO_X = np.array([[0, 1, 0], [0, 0, 1], [1, 0, 0]], float)   # outline (z, height) pushed along +X


def turn(k):
    """Turns a wing drawn along +X to its place: the first runs south, to the landing ground."""
    return ry(-90 - 72 * k)


def plank(m, q, depth):
    """A solid board under four points (two along, two across), its top through them."""
    q = np.asarray(q, float)
    c = q.mean(0)
    x, z = q[2] + q[3] - q[0] - q[1], q[1] + q[3] - q[0] - q[2]
    lx, lz = np.linalg.norm(x) / 2, np.linalg.norm(z) / 2
    x = x / (2 * lx)
    z = z / (2 * lz)
    y = np.cross(z, x)
    y /= np.linalg.norm(y)
    r = np.column_stack([x, y, np.cross(x, y)])
    m.collide((lx + 0.04, depth, lz + 0.04), c - y * depth / 2, r)


def skin(m, mat, fn, nu, nv, color, seen_from):
    """A curved surface with one side: the one that looks at the point `seen_from(middle)`."""
    c, a, b = (np.array(fn(u, v), float) for u, v in ((0.5, 0.5), (0.51, 0.5), (0.5, 0.51)))
    if np.cross(a - c, b - c) @ (np.asarray(seen_from(c), float) - c) < 0:
        f, paint = fn, color
        fn = lambda u, v: f(1 - u, v)
        color = (lambda u, v: paint(1 - u, v)) if callable(paint) else paint
    m.sheet(mat, fn, nu, nv, color=color, both=False)


def worn(x, t):
    """Old plaster: darker low down and in streaks."""
    s = 0.10 * math.sin(x * 2.3 + 3 * math.sin(x * 0.7)) + 0.07 * math.sin(x * 7.1 + t * 5)
    return 0.74 + s - 0.22 * (1 - math.sin(t)) ** 2


def torn(k, x):
    """How far the roof has gone at `x` along a wing, as half an angle from the crown. 0 where it is whole."""
    if k == GARDEN:
        d = abs(x - (A + 14.5)) / 7.0
        return 0.0 if d >= 1 else 0.95 * math.sqrt(1 - d * d) * (0.85 + 0.15 * math.sin(x * 3.1))
    if k == ENTRY and x > END - 3.2:
        return 0.55 * (x - END + 3.2) / 3.2 * (0.9 + 0.1 * math.sin(x * 9))
    return 0.0


def vault(m, k):
    """The round roof of a wing: inside, outside, ribs, and the broken edge where it is torn."""
    n = 72 if k in (GARDEN, ENTRY) else 24
    for s in (-1, 1):
        def roof(r, u, v, s=s):
            x = A + 0.2 + (END - A - 0.2) * u
            t = (math.pi / 2 - torn(k, x)) * v
            return x, F + r * math.sin(t), s * r * math.cos(t)
        for r, mat in ((R, "plaster"), (R + THICK, "concrete"))[1 if k == SEALED else 0:]:
            paint = (lambda u, v: worn(A + 25.6 * u, v * 1.57)) if r == R else (lambda u, v: tuple(c * (0.9 + 0.12 * math.sin(u * 61 + v * 4)) for c in WALL))
            skin(m, mat, lambda u, v, r=r: roof(r, u, v), n, 12, paint, lambda c, r=r: (c[0], F, 0) if r == R else c * (1, 2, 2))
        if k in (GARDEN, ENTRY):    # the thickness of the broken edge
            def lip(u, w, s=s):
                x = A + 0.2 + (END - A - 0.2) * u
                t = math.pi / 2 - torn(k, x)
                r = R + THICK * w
                return x, F + r * math.sin(t), s * r * math.cos(t)
            m.sheet("concrete", lip, n, 1, color=0.55)
    for i in range(9 if k != SEALED else 0):        # nobody sees the inside of that one
        x = A + 0.9 + 3.0 * i
        t0 = torn(k, x)
        for s in (-1, 1):
            t = np.linspace(0, math.pi / 2 - t0 * (0.55 if i % 2 else 0.9), 30)
            m.tube("steel_dark", np.column_stack([0 * t + x, F + (R - 0.1) * np.sin(t), s * (R - 0.1) * np.cos(t)]), 0.09, seg=12, color=(0.62, 0.5, 0.42))
    for i in range(8):
        x0, x1 = A + 0.2 + 3.175 * i, A + 0.2 + 3.175 * (i + 1)
        gap = max(torn(k, x0), torn(k, x1), torn(k, (x0 + x1) / 2))
        for s in (-1, 1):
            q = np.linspace(0, math.pi / 2, 7)
            for a, b in zip(q, q[1:]):
                if b > math.pi / 2 - gap * 0.9:
                    continue
                r = R + THICK
                pt = lambda x, t: (x, F + r * math.sin(t), s * r * math.cos(t))
                plank(m, [pt(x0, a), pt(x0, b), pt(x1, a), pt(x1, b)] if s < 0 else [pt(x0, b), pt(x0, a), pt(x1, b), pt(x1, a)], THICK)


def half_disc(m, x, hole=None, mat="concrete", color=0.62, r=R + THICK):
    """A wall across a wing. `hole` is its outline in (z, height), from the floor round to the floor."""
    arc = [(r * math.cos(a), r * math.sin(a)) for a in np.linspace(0, math.pi, 33)]
    m.prism(mat, arc + (hole or []), 0.4, (x - 0.2, F, 0), TO_X, color=color)
    lo, hi = (min(z for z, _ in hole), max(z for z, _ in hole)) if hole else (0, 0)
    top = max(h for _, h in hole) if hole else 0
    for i in range(12):
        a, b = -r + 2 * r * i / 12, -r + 2 * r * (i + 1) / 12
        h = math.sqrt(max(r * r - max(abs(a), abs(b)) ** 2, 0.16))
        for c, d, y in ([(a, b, 0)] if not hole or b <= lo or a >= hi else [(a, min(b, lo), 0), (max(a, lo), min(b, hi), top), (max(a, hi), b, 0)]):
            if d - c > 0.02 and h > y + 0.02:
                m.collide((0.4, h - y, d - c), (x, F + (h + y) / 2, (c + d) / 2))


def height(z, top, foot=FOOT):
    """The sand against a wing: `z` from its middle."""
    z0 = math.sqrt(max((R + THICK) ** 2 - (top - F) ** 2, 0.0)) - 0.12
    return z0, top * max(1 - (z - z0) / (foot - z0), 0) ** 1.35


def sand(m, heap, k, left, right):
    """Sand lies against both sides of a wing. Next to the hall it meets the sand of the wings beside it."""
    def top(x, t):
        b = min(max((x - 13) / 9, 0), 1)
        return 2.9 + (t - 2.9) * b * b * (3 - 2 * b)
    for s, t in ((-1, left), (1, right)):
        def f(u, v):
            x = A + 0.1 + (END + 0.05 - A) * u
            z0, _ = height(0, top(x, t))
            foot = FOOT + 1.1 * math.sin(x * 0.45 + 2 * k + s) - 2.6 * min(max((x - END + 7) / 7, 0), 1) ** 2
            far = max(min(foot, x * T36), z0)
            z = z0 + (far - z0) * v
            y = height(z, top(x, t), max(foot, FOOT - 2.6) if x > 20 else FOOT)[1]
            w = turn(k) @ np.array([x, 0, s * z])
            return x, y + 0.16 * (math.sin(w[0] * 0.9) * math.sin(w[2] * 0.8 + 1)) * min(1, 3 * v) * min(1, y) - 0.1, s * z
        heap.sheet("sand", f, 36, 14, both=False)
        nu, nv = 8, 7
        for i in range(nu):
            for j in range(nv):
                q = [np.array(f((i + a) / nu, (j + b) / nv)) for a in (0, 1) for b in ((0, 1) if s > 0 else (1, 0))]
                if abs(q[0][2] - q[1][2]) > 0.05 or abs(q[2][2] - q[3][2]) > 0.05:
                    plank(m, q, 0.6)
        # a low wall holds the sand back from the end of the wing, and a fan of it has run round
        m.prism("concrete", [(R + 0.1, 0), (FOOT - 2.5, 0), (FOOT - 2.5, 0.5), (R + 0.1, t + 0.35)], 0.4, (END - 0.15, 0, 0), TO_X @ np.diag([s, 1, 1]), color=0.66)
        for i in range(4):
            a, b = R + 0.1 + (FOOT - 2.6 - R) * i / 4, R + 0.1 + (FOOT - 2.6 - R) * (i + 1) / 4
            h = 0.5 + (t - 0.15) * (1 - (i + 0.5) / 4)
            m.collide((0.4, h, b - a), (END + 0.05, h / 2, s * (a + b) / 2))
        drift(m, heap, END + 1.0, s * (R + 2.6 + 0.8 * math.sin(3 * k + s)), 2.6, 3.4, 0.9 + 0.3 * math.sin(k * 5 + s), 3 * k + s, -0.06)


def drift(m, heap, x, z, rx_, rz_, h, seed=0, y=F):
    """A heap of blown sand on a floor. It can be walked over."""
    def f(u, v):
        a = 2 * math.pi * u
        w = 1 + 0.16 * math.sin(3 * a + seed) + 0.08 * math.sin(5 * a + 2 * seed)
        return x + rx_ * v * w * math.cos(a), y - 0.03 + h * (1 - v * v) ** 1.6, z + rz_ * v * w * math.sin(a)
    heap.sheet("sand", f, 40, 7, both=False)
    for i in range(3 if h > 0.25 else 0):
        q = (i + 0.5) / 3
        s = math.sqrt(1 - q ** (1 / 1.6))
        m.collide((2 * rx_ * s * 0.8, h / 3, 2 * rz_ * s * 0.8), (x, y - 0.03 + h * (i + 0.5) / 3, z))


def dune(m, heap):
    """The sand that lies over the whole far end of the fifth wing. People can walk up it on to the roof."""
    x0, top, x1, side = END - 5.5, END + 0.4, END + 10, FOOT

    def f(u, v):
        x, z = x0 + (x1 - x0) * u, side * (2 * v - 1)
        a = (x - x0) / (top - x0) if x < top else (x1 - x) / (x1 - top)
        a = min(max(a, 0), 1)
        y = 5.9 * a * a * (3 - 2 * a) * max(1 - (z / side) ** 2, 0) ** 1.5
        return x, y + 0.14 * math.sin(x * 0.8 + 1) * math.sin(z * 0.7) * min(1, y) - 0.1, z
    heap.sheet("sand", f, 44, 52, both=False)
    nu, nv = 12, 14
    for i in range(nu):
        for j in range(nv):
            q = [np.array(f((i + a) / nu, (j + b) / nv)) for a in (0, 1) for b in (0, 1)]
            if max(c[1] for c in q) > 0.02:
                plank(m, q, 0.6)


def door_wall(m, k):
    """One of the hall's five walls, with its door, seen from both sides."""
    w, h = 2.0, 2.7
    half = A * T36
    hole = [(-w / 2, 0), (-w / 2, h), (w / 2, h), (w / 2, 0)]
    m.prism("plaster", [(half, 0), (half, 3.6), (-half, 3.6), (-half, 0)] + hole, 0.4, (A, F, 0), TO_X, color=(0.70, 0.66, 0.60))
    half_disc(m, A + 0.55, hole, color=0.6, r=R + 0.05)
    for s in (-1, 1):
        m.collide((0.8, 3.6, half - w / 2), (A + 0.35, F + 1.8, s * (half + w / 2) / 2))
        m.box("steel", (0.95, h, 0.14), (A + 0.35, F + h / 2, s * (w / 2 + 0.05)), bevel=0.02, color=(0.62, 0.52, 0.45))
    m.collide((0.8, 0.9, w), (A + 0.35, F + 3.15, 0))
    m.box("steel", (0.95, 0.16, w + 0.24), (A + 0.35, F + h + 0.06, 0), bevel=0.02, color=(0.62, 0.52, 0.45))
    m.text("paint_gone" if k == SEALED else "paint_white", str(k + 1), 0.9, (A - 0.002, F + 2.0, 1.95), ry(-90), depth=0.006)
    name = ("LANDING LOCK", "SLEEPING", "GARDEN", "WORKS", "")[k]
    if name:
        m.text("paint_white", name, 0.2, (A - 0.002, F + 1.55, 2.05), ry(-90), depth=0.005, track=0.08)
    if k == SEALED:             # plate over the door, welded all round, and the order
        m.box("plate_rust", (0.05, h + 0.24, w + 0.5), (A - 0.04, F + h / 2 + 0.05, 0), bevel=0.01, color=0.8)
        m.collide((0.3, h, w), (A + 0.2, F + h / 2, 0))
        for y in (0.5, 1.45, 2.4):
            m.box("steel_dark", (0.09, 0.16, w + 0.9), (A - 0.1, F + y, 0), bevel=0.015)
            for z in (-1.3, 1.3):
                m.rod("steel", (A - 0.16, F + y, z), (A, F + y, z), 0.035, 6, True)
        m.text("paint_white", "CLOSED BY ORDER", 0.17, (A - 0.07, F + 1.9, 0), ry(-90), depth=0.004, track=0.06)
        m.text("paint_white", "YEAR 9", 0.17, (A - 0.07, F + 1.64, 0), ry(-90), depth=0.004, track=0.06)
    else:                       # the leaf ran into the wall and has stood open ever since
        m.box("steel", (0.1, h - 0.08, 0.5), (A + 0.35, F + h / 2, -w / 2 + 0.2), bevel=0.02, color=(0.66, 0.50, 0.38))
        m.collide((0.1, h - 0.08, 0.5), (A + 0.35, F + h / 2, -w / 2 + 0.2))


def hall(p):
    """The five-sided hall with a low dome. Its top is open to the sky and sand has come in."""
    m, heap = Mesh(), Mesh()
    c = [(A / math.cos(math.radians(36)) * math.cos(math.radians(a)), A / math.cos(math.radians(36)) * math.sin(math.radians(a))) for a in range(54, 414, 72)]
    m.prism("flagstone", c, 0.3, (0, F - 0.3, 0), color=(0.72, 0.62, 0.52))
    m.collide((2 * A + 1.4, 0.3, 2 * A + 1.4), (0, F - 0.15, 0))
    for k in range(5):
        w = Mesh()
        door_wall(w, k)
        for d, mat, col in ((0.0, "plaster", 0.66), (0.35, "concrete", WALL)):
            def dome(u, v, d=d):
                t = math.radians(74) * v
                a = (A + d) * math.cos(t)
                return a, F + 3.6 + (2.9 + d) * math.sin(t), (2 * u - 1) * a * T36
            skin(w, mat, dome, 8, 12, col if mat == "concrete" else lambda u, v: 0.62 + 0.10 * math.sin(u * 9 + v * 7) - 0.15 * v,
                 lambda c, mat=mat: c * (2, 2, 2) if mat == "concrete" else (0, c[1] - 1, 0))
        w.sheet("concrete", lambda u, v: np.array(dome(u, 1, 0)) * (1 - v) + np.array(dome(u, 1, 0.35)) * v, 8, 1, color=0.5)
        for i in range(5):
            r = [dome(a, b, 0.35) for a, b in ((0, i / 5), (0, (i + 1) / 5), (1, i / 5), (1, (i + 1) / 5))]
            plank(w, [np.array(r[1]), np.array(r[3]), np.array(r[0]), np.array(r[2])], 0.3)
        e = A / math.cos(math.radians(36))                # rib up each corner
        t = np.radians(np.linspace(0, 74, 12))
        ca, sa = math.cos(math.radians(36)), math.sin(math.radians(36))
        w.tube("steel_dark", np.column_stack([(e - 0.1) * np.cos(t) * ca, F + 3.6 + 2.82 * np.sin(t), (e - 0.1) * np.cos(t) * sa]), 0.1, seg=14, color=(0.62, 0.5, 0.42))
        w.rod("steel_dark", ((e - 0.12) * ca, F, (e - 0.12) * sa), ((e - 0.12) * ca, F + 3.62, (e - 0.12) * sa), 0.1, 6, color=(0.62, 0.5, 0.42))
        m.merge(w, rot=turn(k))
    # a stone with the names of those who came, in the middle, in the light from above
    drift(m, heap, 0.5, -1.0, 3.3, 2.7, 0.55, 1)
    m.cyl("rock", 0.8, 1.15, (0, F - 0.03, 1.5), seg=5, r2=0.62, bevel=0.04, color=0.8)
    m.collide((1.3, 1.15, 1.3), (0, F + 0.57, 1.5))
    m.text("paint_white", "FIRST LANDING", 0.13, (0, F + 1.122, 1.44), rx(-90), depth=0.004, track=0.05)
    m.text("paint_white", "YEAR 1", 0.13, (0, F + 1.122, 1.66), rx(-90), depth=0.004, track=0.05)
    # the book of the first winter, on a desk in the corner between the first door and the fifth
    t = ry(-54)
    for x, h in ((5.95, 1.0), (6.35, 1.08)):
        for z in (-0.5, 0.5):
            m.box("timber_dark", (0.09, h - 0.06, 0.09), t @ np.array([x, F + (h - 0.06) / 2, z]), t, bevel=0.01, color=0.7)
    tilt = t @ rz(11)
    m.box("timber_dark", (0.66, 0.06, 1.25), t @ np.array([6.15, F + 1.02, 0]), tilt, bevel=0.015, color=0.8)
    m.box("leather", (0.42, 0.02, 0.56), t @ np.array([6.13, F + 1.06, 0]), tilt, bevel=0.004)
    m.box("paper", (0.38, 0.045, 0.52), t @ np.array([6.125, F + 1.09, 0]), tilt, bevel=0.006)
    m.collide((0.66, 1.08, 1.25), t @ np.array([6.15, F + 0.54, 0]), t)
    p.point("term_ledger", "terminal", t @ np.array([5.3, F, 0]), 1.6, label="Founders' ledger")
    p.own_mesh("hall", m.merge(painted(p, heap)))
    p.point("term_stone", "terminal", (0, F, 3.0), 1.7, label="Founders' stone")


def painted(p, heap):
    """Sand as it lies on the land here: the same colour, and its ripples running on from those outside."""
    k = blown.lie(p, blown.SAND)
    heap.parts = {k["mat"]: [(at, n, uv, np.broadcast_to(np.asarray(k["color"], float), at.shape).copy(), i) for at, n, uv, _, i in heap.parts.get("sand", [])]}
    return blown.lay(heap, k["turn"])


def wing(p, k, left, right):
    m, heap = Mesh(), Mesh()
    m.slab("concrete", A, END, F - 0.4, F, -R, R, bevel=0, color=(0.60, 0.52, 0.45), solid=True)
    vault(m, k)
    if k != ENTRY:
        half_disc(m, END - 0.2, color=WALL)
        if k != SEALED:
            m.text("paint_white", str(k + 1), 2.2, (END + 0.006, F + 1.5, 0), ry(90), depth=0.006, color=0.85)
    if k == ENTRY:
        for s in (-1, 1):       # what is left of the big doors
            m.box("plate_rust", (0.16, 3.0, 1.5), (END - 0.5, F + 1.5, s * 3.45), bevel=0.02, color=0.75, solid=True)
        m.text("paint_white", "1", 1.1, (END - 0.41, F + 1.3, 3.5), ry(90), depth=0.006)
        drift(m, heap, END - 4.8, 1.2, 3.3, 2.2, 0.35, 2)
        drift(m, heap, A + 9, -3.2, 3.5, 1.3, 0.5, 5)
        for x, z in ((A + 4, 3.3), (A + 7.6, 3.3)):         # racks where suits hung
            m.box("steel", (2.6, 0.08, 0.5), (x, F + 1.95, z + 0.25), bevel=0.01, color=(0.6, 0.48, 0.4))
            for dx in (-1.25, 1.25):
                m.box("steel", (0.08, 1.95, 0.45), (x + dx, F + 0.97, z + 0.25), bevel=0.01, color=(0.6, 0.48, 0.4), solid=True)
            m.box("timber_dark", (2.5, 0.08, 0.5), (x, F + 0.46, z + 0.25), bevel=0.01, color=0.7, solid=True)
    if k == BEDS:
        for i in range(5):
            for s in (-1, 1):
                if (i, s) in ((3, 1), (4, -1)):
                    continue
                bunk(m, A + 3.2 + 3.5 * i, s * 3.1, (i * 7 + s) % 3)
        drift(m, heap, A + 15, 3.0, 2.6, 1.6, 0.6, 3)
        shut_room(p, m, k, SCHOOL, "door_old_school", "SCHOOLROOM")
        school(m)
    if k == GARDEN:
        for s in (-1, 1):
            for i in range(3):
                x = A + 4.2 + 5.4 * i
                m.box("ceramic_bone", (4.4, 0.62, 1.1), (x, F + 0.31, s * 2.9), bevel=0.04, color=(0.66, 0.58, 0.48), solid=True)
                m.box("clay", (4.16, 0.02, 0.86), (x, F + 0.625, s * 2.9), bevel=0, color=(0.62, 0.48, 0.36))
                g = np.random.default_rng(i * 2 + (s > 0))
                for _ in range(7):                          # dry stalks
                    a = np.array([x + 3.8 * (g.random() - 0.5), F + 0.6, s * 2.9 + 0.6 * (g.random() - 0.5)])
                    m.tube("timber", [a, a + [0.05, 0.3, 0.03], a + [0.2 * g.normal(), 0.45 + 0.3 * g.random(), 0.2 * g.normal()]], 0.012, 5, color=0.8)
        drift(m, heap, A + 14.5, 0.3, 4.6, 2.0, 0.75, 6)
        g = np.random.default_rng(12)
        for _ in range(11):                                 # pieces of the roof
            s = 0.35 + 0.75 * g.random()
            x, z = A + 9.5 + 10 * g.random(), -1.9 + 3.6 * g.random()
            r = ry(360 * g.random()) @ rz(-25 + 50 * g.random())
            m.box("concrete", (1.5 * s, 0.34, 1.1 * s), (x, F + 0.2, z), r, bevel=0.05, color=WALL, solid=True)
        shut_room(p, m, k, STORE, "door_old_store", "SEED STORE")
        seeds(m)
    if k == WORKS:
        works(p, m, heap)
    if k == SEALED:
        dune(m, heap)
    s = Mesh()
    sand(s, heap, k, left, right)
    p.own_mesh(f"wing_{k + 1}", Mesh().merge(m, rot=turn(k)).merge(s, rot=turn(k)))
    p.own_mesh(f"sand_{k + 1}", painted(p, Mesh().merge(heap, rot=turn(k))))


def bunk(m, x, z, how):
    """Two beds, one over the other. `how`: 0 whole, 1 the top bed is gone, 2 a torn blanket is left."""
    c = (0.60, 0.50, 0.42)
    for dx in (-1.02, 1.02):
        for dz in (-0.42, 0.42):
            m.box("steel", (0.07, 1.85, 0.07), (x + dx, F + 0.925, z + dz), bevel=0.01, color=c)
    for y in (0.42, 1.42)[:1 if how == 1 else 2]:
        m.box("steel", (2.04, 0.07, 0.86), (x, F + y, z), bevel=0.01, color=c)
        m.box("linen", (1.9, 0.10, 0.78), (x, F + y + 0.08, z), bevel=0.03, color=(0.58, 0.48, 0.38))
    if how == 2:
        m.sheet("cloth", lambda u, v: (x - 0.5 + 1.1 * u, F + 0.57 - 0.42 * max(0, v - 0.6) / 0.4 + 0.03 * math.sin(u * 9), z + (0.4 - 0.9 * v) * (1 if z < 0 else -1) * -1), 8, 8, color=(0.42, 0.34, 0.30))
    if how == 1:
        m.collide((2.1, 0.55, 0.92), (x, F + 0.275, z))
        for dx in (-1.02, 1.02):
            m.collide((0.1, 1.85, 0.92), (x + dx, F + 0.925, z))
    else:
        m.collide((2.1, 1.85, 0.92), (x, F + 0.925, z))


def shut_room(p, m, k, x, name, words):
    """A wall across a wing with a sliding door in it, which needs the old power to move."""
    w, h = 1.5, 2.3
    half_disc(m, x, [(-w / 2, 0), (-w / 2, h), (w / 2, h), (w / 2, 0)], "plaster", 0.60, R + 0.05)
    for s in (-1, 1):
        m.box("steel", (0.5, h, 0.1), (x, F + h / 2, s * (w / 2 + 0.03)), bevel=0.015, color=(0.62, 0.52, 0.45))
    m.box("steel", (0.5, 0.12, w + 0.16), (x, F + h + 0.05, 0), bevel=0.015, color=(0.62, 0.52, 0.45))
    m.box("steel_dark", (0.1, 0.14, 2 * w + 0.5), (x - 0.3, F + h + 0.14, -w / 2), bevel=0.02)          # the rail it hangs on
    m.text("paint_white", words, 0.2, (x - 0.203, F + 1.85, w / 2 + 1.05), ry(-90), depth=0.005, track=0.06)
    m.box("steel_dark", (0.08, 0.34, 0.24), (x - 0.24, F + 1.3, w / 2 + 0.34), bevel=0.015)               # its switch
    m.box("black", (0.02, 0.12, 0.12), (x - 0.285, F + 1.36, w / 2 + 0.34), bevel=0)
    leaf = Mesh().box("plate_rust", (0.07, h + 0.02, w + 0.14), (0, h / 2 + 0.02, 0), bevel=0.015, color=(0.80, 0.72, 0.62), solid=True)
    for y in (0.5, 1.75):
        leaf.box("steel", (0.03, 0.12, w), (-0.045, y, 0), bevel=0.01, color=(0.62, 0.50, 0.42))
    leaf.box("steel", (0.05, 0.4, 0.05), (-0.075, 1.12, w / 2 - 0.14), bevel=0.012)
    for z in (-0.5, 0.5):
        leaf.box("steel_dark", (0.05, 0.24, 0.1), (0, h + 0.1, z), bevel=0.01)
    r = turn(k)
    p.moving(name, "door", leaf, r @ np.array([x - 0.285, F, 0]), r @ np.array([0, 0, -w - 0.06]), 4.0, yaw=-90 - 72 * k, radius=2.0, use_at=r @ np.array([x, F, 0]))
    lit = Mesh().box("lamp_green", (0.02, 0.05, 0.05), (x - 0.295, F + 1.36, w / 2 + 0.34), bevel=0.005)
    p.own_mesh(f"{name}_ready", Mesh().merge(lit, rot=r), group=POWERED, shadow=False, far=60)


def school(m):
    """Nobody has been in since year 9, so no sand has either. The board still has the last lesson on it."""
    x = END - 0.42
    m.box("timber_dark", (0.06, 1.5, 3.3), (x, F + 1.7, 0), bevel=0.01, color=0.7)
    m.box("black", (0.02, 1.34, 3.14), (x - 0.035, F + 1.7, 0), bevel=0, color=(0.9, 1.0, 0.94))
    m.box("timber_dark", (0.14, 0.03, 3.3), (x - 0.08, F + 0.94, 0), bevel=0.005, color=0.8)
    for z in (-0.9, -0.3, 0.7):
        m.box("paper", (0.02, 0.02, 0.09), (x - 0.09, F + 0.965, z), ry(20 * z), bevel=0.004)
    for y, size, words in ((2.17, 0.15, "YEAR 9   DAY 40"), (1.93, 0.12, "THE SAND CAME OVER THE SEA"), (1.75, 0.12, "BUT THERE IS NO SEA"),
                           (1.57, 0.12, "SO WHERE DID IT COME FROM?"), (1.28, 0.13, "7 x 8 = 56     9 x 6 = 54")):
        m.text("paint_white", words, size, (x - 0.047, F + y, 0), ry(-90), depth=0.002)
    g = np.random.default_rng(31)
    for i in range(2):
        for z in (-2.3, 0.0, 2.3):
            at, a = SCHOOL + 2.1 + 1.75 * i, 8 * (g.random() - 0.5)
            r = ry(a)
            m.box("timber", (0.5, 0.04, 1.1), (at, F + 0.62, z), r @ rz(4), bevel=0.008, color=0.72, solid=True)
            m.box("timber_dark", (0.4, 0.05, 1.0), (at - 0.62, F + 0.36, z), r, bevel=0.008, color=0.8, solid=True)
            for s in (-1, 1):
                m.box("steel", (0.46, 0.6, 0.04), np.array([at, F + 0.3, z]) + r @ np.array([0, 0, s * 0.48]), r, bevel=0.005, color=(0.55, 0.47, 0.40), solid=True)
                m.box("steel", (0.3, 0.34, 0.04), np.array([at - 0.62, F + 0.17, z]) + r @ np.array([0, 0, s * 0.42]), r, bevel=0.005, color=(0.55, 0.47, 0.40))
            m.box("black", (0.2, 0.012, 0.28), np.array([at, F + 0.655, z + 0.5 * (g.random() - 0.5)]), ry(40 * g.random()) @ rz(4), bevel=0.003, color=0.8)
    # how tall each of them was
    zz = 2.6
    m.box("timber", (0.02, 1.3, 0.14), (SCHOOL + 0.215, F + 1.05, -zz), bevel=0.003, color=0.85)
    for h, name in ((0.84, "ODD"), (0.98, "MIRA"), (1.06, "MIRA"), (1.13, "ODD"), (1.31, "SUNNI")):
        m.box("steel_dark", (0.025, 0.008, 0.14), (SCHOOL + 0.216, F + h, -zz), bevel=0)
        m.text("paint_white", name, 0.06, (SCHOOL + 0.205, F + h + 0.012, -zz + 0.24), ry(90), depth=0.003)
    for i, (y, n) in enumerate(((0.5, 9), (1.0, 7), (1.5, 8))):            # a shelf of books
        m.box("timber_dark", (0.3, 0.03, 1.7), (SCHOOL + 0.36, F + y, 2.2), bevel=0.006, color=0.75)
        z = 1.42
        for j in range(n):
            t, h = 0.03 + 0.04 * g.random(), 0.2 + 0.09 * g.random()
            m.box("leather" if g.random() < 0.6 else "cloth", (0.19, h, t), (SCHOOL + 0.36, F + y + 0.015 + h / 2, z + t / 2), bevel=0.004, color=tuple(0.35 + 0.4 * g.random(3)))
            z += t + 0.004
    for s in (-1, 1):
        m.box("timber_dark", (0.3, 1.75, 0.04), (SCHOOL + 0.36, F + 0.875, 2.2 + s * 0.86), bevel=0.006, color=0.75)
    m.collide((0.32, 1.75, 1.76), (SCHOOL + 0.36, F + 0.875, 2.2))


def seeds(m):
    """Jars of the seed they came with. Half was always kept back."""
    g = np.random.default_rng(8)
    x0, x = STORE + 0.2, END - 0.72
    for s, names in ((-1, ("BARLEY", "FLAX")), (1, ("BEANS", "KALE"))):
        z0 = s * 2.05
        for y in (0.35, 0.95, 1.55):
            m.box("timber_dark", (0.55, 0.04, 2.6), (x, F + y, z0), bevel=0.008, color=0.75)
            for j in range(8):
                if g.random() < 0.16:
                    continue
                r, h = 0.085 + 0.03 * g.random(), 0.24 + 0.14 * g.random()
                at = (x + 0.06 * (g.random() - 0.5), F + y + 0.02, z0 - 1.12 + 0.32 * j)
                m.cyl("ceramic_bone", r, h, at, seg=14, r2=r * 0.86, bevel=0.012, color=tuple(np.array((0.70, 0.60, 0.48)) * (0.8 + 0.35 * g.random())))
                m.cyl("timber_dark", r * 0.8, 0.035, (at[0], at[1] + h, at[2]), seg=14, bevel=0.006, color=0.9)
        for e in (-1, 1):
            m.box("timber_dark", (0.55, 1.95, 0.05), (x, F + 0.975, z0 + e * 1.3), bevel=0.008, color=0.7)
        m.collide((0.57, 1.95, 2.66), (x, F + 0.975, z0))
        for i, n in enumerate(names):
            m.text("paint_white", n, 0.075, (x - 0.279, F + 0.935 + 0.6 * i, z0), ry(-90), depth=0.003)
    m.text("paint_white", "KEEP HALF BACK", 0.26, (END - 0.405, F + 2.75, 0), ry(-90), depth=0.005, track=0.05)
    # the bench where they were started, under its lamp
    for z in (3.25,):
        m.box("timber", (1.7, 0.05, 0.62), (x0 + 1.05, F + 0.86, z), bevel=0.01, color=0.7)
        for dx in (-0.78, 0.78):
            m.box("timber_dark", (0.07, 0.84, 0.56), (x0 + 1.05 + dx, F + 0.42, z), bevel=0.01, color=0.75)
        m.collide((1.7, 0.9, 0.62), (x0 + 1.05, F + 0.45, z))
        for j in range(6):
            at = np.array([x0 + 0.42 + 0.25 * j, F + 0.885, z + 0.1 * (-1) ** j])
            m.cyl("clay", 0.07, 0.11, at, seg=12, r2=0.088, bevel=0.006, color=(0.66, 0.44, 0.32))
            for _ in range(3):
                m.tube("timber", [at + [0, 0.1, 0], at + [0.02 * g.normal(), 0.2, 0.02 * g.normal()], at + [0.07 * g.normal(), 0.2 + 0.12 * g.random(), 0.07 * g.normal()]], 0.005, 4, color=0.85)
        m.box("steel_dark", (1.5, 0.06, 0.2), (x0 + 1.05, F + 1.62, z), bevel=0.01)
        for dx in (-0.6, 0.6):
            m.rod("steel_dark", (x0 + 1.05 + dx, F + 1.65, z), (x0 + 1.05 + dx, F + 2.9, z), 0.012, 6)


def lamps(p):
    """Lamps along the crown of each open wing and round the hall: dead, until the generator runs."""
    m, lit = Mesh(), Mesh()

    def hang(at, reach=9, energy=1.7, k=None):
        at = np.asarray(at, float)
        m.rod("steel_dark", at + [0, 0.1, 0], at + [0, 0.55, 0], 0.014, 6)
        m.cyl("steel_dark", 0.2, 0.1, at, seg=16, r2=0.07, bevel=0.01)
        lit.cyl("lamp_warm", 0.11, 0.05, at - [0, 0.04, 0], seg=14, bevel=0.012)
        m.cyl("black", 0.112, 0.012, at - [0, 0.002, 0], seg=14)
        p.light(at - [0, 0.25, 0], WARM, energy, reach, far=70, group=POWERED)
    for k, xs in ((ENTRY, (5, 13, 20.5)), (BEDS, (4.5, 11.5)), (GARDEN, (4,)), (WORKS, (4, 12, 20))):
        for x in xs:
            hang(turn(k) @ np.array([A + x, F + R - 0.62, 0]))
    hang(turn(BEDS) @ np.array([SCHOOL + 3.0, F + R - 0.62, 0]), 7, 1.9)
    hang(turn(GARDEN) @ np.array([STORE + 1.5, F + R - 0.62, -0.6]), 6, 1.2)
    for k in range(5):                                      # one over each door of the hall, on an arm
        r = turn(k)
        a, b = r @ np.array([A - 0.02, F + 3.35, 0]), r @ np.array([A - 0.5, F + 3.45, 0])
        m.rod("steel_dark", a, b, 0.022, 6)
        m.cyl("steel_dark", 0.13, 0.09, b - [0, 0.09, 0], seg=14, r2=0.05, bevel=0.01)
        if k != SEALED:                                     # nobody ever mended that one
            lit.cyl("lamp_warm", 0.075, 0.045, b - [0, 0.125, 0], seg=12, bevel=0.01)
            p.light(b - [0, 0.3, 0], WARM, 1.1, 6, far=70, group=POWERED)
    for k, x in ((BEDS, SCHOOL), (GARDEN, STORE)):          # and one over each door that the power opens
        r = turn(k)
        a, b = r @ np.array([x - 0.2, F + 3.0, 0]), r @ np.array([x - 0.95, F + 3.15, 0])
        m.rod("steel_dark", a, b, 0.022, 6)
        m.cyl("steel_dark", 0.13, 0.09, b - [0, 0.09, 0], seg=14, r2=0.05, bevel=0.01)
        lit.cyl("lamp_warm", 0.075, 0.045, b - [0, 0.125, 0], seg=12, bevel=0.01)
        p.light(b - [0, 0.3, 0], WARM, 1.5, 6, far=70, group=POWERED)
    for i, lean in enumerate((25, -10, 40)):                # the generator's three dials: the needle rests, or glows upright on fresh glass
        at = np.array([A + 11 - 4.172, F + 1.35, 2.65 + 0.45 * i])
        r = turn(WORKS)
        for mesh, paint, tilt, out in ((m, "paint_white", 115, 0), (lit, "lamp_warm", lean, 0.014)):
            way = np.array([0, math.cos(math.radians(tilt)), math.sin(math.radians(tilt))])
            hub = at - [out, 0, 0]
            mesh.rod(paint, r @ (hub - 0.025 * way), r @ (hub + 0.1 * way), 0.004, 5)
            mesh.cyl(paint, 0.012, 0.006, r @ (hub + [0.003, 0, 0]), r @ rz(90), 10)
        lit.cyl("black", 0.144, 0.004, r @ (at - [0.005, 0, 0]), r @ rz(90), 32)
        for j in range(11):
            a = math.radians(225 - 27 * j)
            lit.box("lamp_warm", (0.002, 0.006, 0.03 if j % 5 == 0 else 0.018), r @ (at + [-0.0095, 0.118 * math.sin(a), 0.118 * math.cos(a)]), r @ rx(-math.degrees(a)), bevel=0)
    grow = turn(GARDEN) @ np.array([STORE + 1.25, F + 1.58, 3.25])
    lit.box("lamp_cool", (1.4, 0.02, 0.12), grow, turn(GARDEN), bevel=0.004)
    p.light(grow - [0, 0.15, 0], "#FFB8D8", 0.9, 2.6, far=40, group=POWERED)
    p.own_mesh("old_lamps", m)
    p.own_mesh("old_lamps_lit", lit, group=POWERED, shadow=False)


def rounded(path, r, n=6):
    """The same way with its corners bent round over `r` metres, as a pipe is, where a sharp corner would pinch it."""
    p = [np.asarray(q, float) for q in path]
    out = [p[0]]
    for a, b, c in zip(p, p[1:], p[2:]):
        u, v = a - b, c - b
        k = min(r, 0.45 * np.linalg.norm(u), 0.45 * np.linalg.norm(v))
        u, v = b + u / np.linalg.norm(u) * k, b + v / np.linalg.norm(v) * k
        out += [(1 - t) ** 2 * u + 2 * t * (1 - t) * b + t * t * v for t in np.linspace(0, 1, n)]
    return np.array(out + [p[-1]])


def dial(m, at):
    """A round gauge behind a steel rim, face to -X. Its needle is among the lamps, as it moves when the power comes on."""
    q, at = rz(90), np.asarray(at, float)
    m.lathe("steel_dark", [(0.165, 0), (0.165, 0.034), (0.155, 0.04), (0.145, 0.034), (0.145, 0.004)], at, q, 32)
    m.cyl("black", 0.147, 0.008, at, q, 32)
    for i in range(11):
        a = math.radians(225 - 27 * i)
        long = 0.03 if i % 5 == 0 else 0.018
        m.box("paint_white", (0.002, 0.006, long), at + [-0.0085, 0.118 * math.sin(a), 0.118 * math.cos(a)], rx(-math.degrees(a)), bevel=0, color=(0.8, 0.72, 0.58))


def switch(p, name, at, k, travel, label, use_at):
    """A red handle that is pulled down."""
    h = Mesh().box("red", (0.07, 0.2, 0.06), (0, 0, 0), bevel=0.01).box("steel_dark", (0.03, 0.05, 0.09), (0, 0.04, -0.03 if k is None else 0), bevel=0.006)
    p.moving(name, "terminal", h, turn(WORKS) @ np.asarray(at, float), (0, -travel, 0), 0.5, yaw=-90 - 72 * WORKS, radius=1.6, use_at=turn(WORKS) @ np.asarray(use_at, float))
    p.points[-1]["label"] = label


def works(p, m, heap):
    """The old generator, its switch, and the two intakes that stand out of the sand and choke."""
    x = A + 11
    m.box("steel", (4.2, 0.3, 2.2), (x, F + 0.15, 0), bevel=0.03, color=(0.45, 0.4, 0.36), solid=True)
    m.rod("teal", (x - 1.8, F + 1.15, 0), (x + 0.7, F + 1.15, 0), 0.8, 24, True, color=(0.62, 0.62, 0.56))
    m.rod("steel", (x + 0.7, F + 1.15, 0), (x + 1.9, F + 1.15, 0), 0.55, 20, True, color=(0.6, 0.48, 0.4))
    for dx in (-1.5, -0.55, 0.4):
        m.rod("steel_dark", (x + dx - 0.05, F + 1.15, 0), (x + dx + 0.05, F + 1.15, 0), 0.86, 24, True)
    m.collide((3.9, 1.7, 1.7), (x, F + 1.1, 0))
    m.box("hull_grey", (0.5, 1.9, 1.5), (x - 3.9, F + 0.95, 3.1), bevel=0.03, color=(0.66, 0.6, 0.52), solid=True)
    for i in range(3):
        dial(m, (x - 4.15, F + 1.35, 2.65 + 0.45 * i))
    m.box("steel_dark", (0.03, 0.5, 0.12), (x - 4.16, F + 0.82, 3.1), bevel=0.005)        # the slot of its handle
    switch(p, "term_start", (x - 4.2, F + 0.98, 3.1), 0, 0.3, "Old generator", (x - 4.9, F, 2.9))
    m.tube("rubber", rounded([(x - 3.9, F + 1.9, 3.1), (x - 3.9, F + 2.9, 2.9), (x - 2, F + 3.05, 2.6), (x, F + 2.6, 1.2), (x, F + 1.9, 0)], 0.25), 0.07, 8)
    for i, s in enumerate((-1, 1)):
        ex = A + 17 + 2 * i
        y = F + math.sqrt(R * R - 1.6 ** 2)
        m.tube("steel", rounded([(x + 1.2, F + 1.1, s * 0.3), (x + 2.6, F + 1.1, s * 0.5), (ex - 0.6, F + 2.2, s * 1.4), (ex, F + 2.9, s * 1.6), (ex, y + 2.1, s * 1.6)], 0.5), 0.24, 20, color=(0.62, 0.5, 0.42))
        m.cyl("steel_dark", 0.62, 0.7, (ex, y + 1.8, s * 1.6), seg=16)
        m.cyl("steel", 0.72, 0.1, (ex, y + 2.48, s * 1.6), seg=32, color=(0.62, 0.5, 0.42))
        for j in range(5):
            m.cyl("black", 0.63, 0.03, (ex, y + 1.86 + 0.12 * j, s * 1.6), seg=16)
        m.collide((0.5, 1.8, 0.5), (ex, y + 0.9, s * 1.6)).collide((1.2, 0.8, 1.2), (ex, y + 2.15, s * 1.6))
        m.collide((1.9, 0.5, 0.5), (x + 1.9, F + 1.1, s * 0.4))
        for u in np.linspace(0, 1, 7):
            m.collide((0.55, 0.45, 0.45), (x + 2.6 + (ex - x - 3.2) * u, F + 1.1 + 1.1 * u, s * (0.5 + 0.9 * u)))
    # one old cable along the wall, with three boxes on it and room to stand at each
    nodes = [(A + 3.0, "A"), (A + 13.5, "B"), (A + 22.5, "C")]
    m.tube("rubber", smooth_path([(A + 3.0, F + 1.5, -4.15)] + [(A + 3 + 1.95 * i, F + 1.5 - 0.12 * (i % 2), -4.2) for i in range(1, 10)] + [(A + 22.5, F + 1.5, -4.15)], 4), 0.035, 6)
    for n, (nx, letter) in enumerate(nodes):
        m.box("hull_grey", (0.7, 0.9, 0.3), (nx, F + 1.35, -4.1), bevel=0.025, color=(0.66, 0.6, 0.52), solid=True)
        m.box("steel_dark", (0.56, 0.5, 0.02), (nx, F + 1.5, -3.945), bevel=0.005)
        m.box("steel_dark", (0.1, 0.34, 0.02), (nx + 0.18, F + 1.1, -3.945), bevel=0.004)
        switch(p, f"term_power_{n + 1}", (nx + 0.18, F + 1.18, -3.92), None, 0.16, f"Old power box {letter}", (nx, F, -3.0))
        m.text("paint_white", letter, 0.16, (nx - 0.16, F + 1.02, -3.948), depth=0.003)
    fan = Mesh()                # the air fan in the end wall, stopped since year 9
    fan.lathe("steel", [(1.0, 0), (1.15, 0), (1.15, 0.3), (1.0, 0.3), (1.0, 0)], seg=28, color=(0.62, 0.5, 0.42))
    fan.cyl("steel_dark", 0.2, 0.26, (0, 0.02, 0), seg=14)
    for i in range(6):
        fan.box("steel", (0.92, 0.03, 0.34), ry(60 * i) @ np.array([0.56, 0.15, 0]), ry(60 * i) @ rx(28), bevel=0.008, color=(0.6, 0.48, 0.4))
    m.merge(fan, (END - 0.37, F + 2.2, 0), rz(90))
    m.cyl("rock", 0.95, 0.7, (A + 18.3, F - 0.02, 2.9), seg=36, bevel=0.05, color=0.72)     # the well, and its lid
    m.cyl("steel_dark", 0.88, 0.1, (A + 18.3, F + 0.66, 2.9), seg=18, bevel=0.02)
    m.box("steel", (1.9, 0.08, 0.16), (A + 18.3, F + 0.79, 2.9), ry(20), bevel=0.01, color=(0.6, 0.48, 0.4))
    m.collide((1.7, 0.85, 1.7), (A + 18.3, F + 0.42, 2.9))
    for i, name in enumerate(("TOMAS AND INES", "ODD  YEAR 2", "STILL HERE", "WINTER 3", "MIRA WAS BORN HERE")):
        y = 1.15 + 0.22 * i
        m.text("paint_white", name, 0.1, (A + 14.2 + 0.25 * (i % 3), F + y, math.sqrt((R - 0.03) ** 2 - y * y)), rx(0) @ ry(180) @ rx(math.degrees(math.asin(y / R))), depth=0.002)      # leaning in with the wall
    for i in range(4):
        m.cyl("rust", 0.34, 1.0, (A + 20.5 + 0.8 * (i % 2), F, -3.1 + 0.85 * (i // 2)), seg=16, bevel=0.02, color=0.8)
    m.collide((1.6, 1.0, 1.6), (A + 20.9, F + 0.5, -2.7))
    drift(m, heap, A + 4.5, -2.9, 2.6, 1.5, 0.45, 7)


def outside(p):
    """The marker line from the landing ground, and what the years have left lying about."""
    m = Mesh()
    line = [np.array([-5.0 - 1.2 * i, 0, 37.0 + 6.0 * i]) for i in range(5)]
    for i, a in enumerate(line):
        m.rod("steel", a, a + [0, 2.6, 0], 0.045, 8, True, color=(0.7, 0.55, 0.42))
        m.box("lamp_amber" if i % 2 == 0 else "orange", (0.14, 0.2, 0.14), a + [0, 2.66, 0], bevel=0.02)
        m.collide((0.12, 2.7, 0.12), a + [0, 1.35, 0])
        if i:
            m.tube("orange", catenary(line[i - 1] + [0, 1.1, 0], a + [0, 1.1, 0], 0.2, 8), 0.016, 5)
        if i % 2 == 0:
            p.light(a + [0, 2.7, 0], "#FFB060", 2.0, 9, far=250)
    for i, (x, z) in enumerate(((10, 40), (13, 50), (10, 60))):     # shaded lamps, seen from above only by who comes in low
        m.cyl("steel_dark", 0.2, 0.28, (x, 0, z), seg=12, bevel=0.02)
        m.cyl("lamp_amber", 0.13, 0.05, (x, 0.27, z), seg=12)
        m.box("steel_dark", (0.5, 0.02, 0.5), (x, 0.33, z), rz(6), bevel=0.005)
        p.light((x, 0.36, z), "#FFB060", 0.9, 5, far=300)
    # a board for visitors
    b = np.array([6.5, 0, 36.0])
    for s in (-1, 1):
        m.box("timber_dark", (0.12, 2.3, 0.12), b + [1.3 * s, 1.15, 0], bevel=0.01, solid=True)
    m.box("timber", (2.9, 1.2, 0.07), b + [0, 1.6, 0], bevel=0.01, color=0.75, solid=True)
    m.text("paint_white", "FIRST LANDING", 0.27, b + [0, 1.78, 0.037], depth=0.004, track=0.05)
    m.text("paint_white", "YEAR 1.  FOUR WINGS OPEN.", 0.12, b + [0, 1.5, 0.037], depth=0.004, track=0.03)
    m.text("paint_white", "PLEASE CARRY YOUR SAND OUT", 0.12, b + [0, 1.25, 0.037], depth=0.004, track=0.03)
    # a landing leg and a ring of the ship they came in
    m.beam("hull_white", (22, -0.3, 30), (25.5, 4.2, 27), 0.5, 0.35, color=(0.72, 0.64, 0.55))
    m.beam("steel", (25.4, -0.2, 31), (25.2, 3.7, 27.3), 0.2, color=(0.6, 0.48, 0.4))
    m.cyl("hull_white", 1.5, 0.25, (21.8, 0.02, 30.2), rx(8), seg=24, bevel=0.04, color=(0.66, 0.58, 0.5))
    for u in np.linspace(0.08, 0.92, 7):
        m.collide((0.66, 0.66, 0.66), (22 + 3.5 * u, -0.3 + 4.5 * u, 30 - 3 * u), ry(40))
        m.collide((0.26, 0.66, 0.5), (25.4 - 0.2 * u, -0.2 + 3.9 * u, 31 - 3.7 * u))
    m.collide((2.3, 0.24, 2.3), (21.8, 0.02, 30.2), rx(8))
    t = np.linspace(0.1, math.pi * 0.97, 30)
    m.tube("hull_white", np.column_stack([-27 + 6.5 * np.cos(t), 6.5 * np.sin(t) - 1.0, 29 + 1.5 * np.cos(t)]), 0.38, seg=24, color=(0.70, 0.62, 0.53))
    for a in t[::2]:
        m.collide((0.72, 1.45, 0.72), (-27 + 6.5 * math.cos(a), 6.5 * math.sin(a) - 1.0, 29 + 1.5 * math.cos(a)), rz(math.degrees(a)))
    p.own_mesh("outside", m)
    g = np.random.default_rng(9)
    for x, z in ((-36, 8), (44, 2), (-31, -32), (34, -26), (16, 46), (-22, 42), (2, -41), (40, -6)):
        p.put(f"hx_rock_{'ac'[g.integers(2)]}", (x, -0.1, z), 360 * g.random(), 0.5 + g.random(), tint=(1.75, 1.2, 0.85))


def build():
    p = Place("first_landing", [STATION, KIT])
    ground(p, "oru", 96, 116, (0, 14), seed=61, rough=0.8)
    arrive(p, -2.5, 39)
    p.volume("pad_1", "pad", (0, 15, 56), (34, 30, 28))      # bare hard sand, no slab: nobody flies here on business
    p.spawn("pad_1", (0, 0, 56), 0)
    hall(p)
    for k, (a, b) in enumerate(((3.2, 3.6), (2.6, 3.3), (3.5, 2.5), (2.4, 2.7), (3.9, 3.7))):
        wing(p, k, a, b)
    outside(p)
    lamps(p)
    w = lambda k, x, y, z: turn(k) @ np.array([x, y, z], float)
    lamp = Mesh().box("steel_dark", (0.22, 0.05, 0.22), (0, 0.03, 0), bevel=0.01).cyl("lamp_warm", 0.07, 0.2, (0, 0.05, 0), seg=10).box("steel_dark", (0.18, 0.03, 0.18), (0, 0.26, 0), bevel=0.01)
    for name, at in (("1", w(ENTRY, A + 8, F, 2.3)), ("2", w(BEDS, A + 7, F, 2.3)), ("4", w(WORKS, A + 6, F, 2.3)), ("hall", ry(-54) @ np.array([6.5, F, 1.0]))):
        p.own_mesh(f"lantern_{name}", Mesh().merge(lamp, at))
        p.light(at + [0, 0.5, 0], WARM, 2.2, 9, shadow=name == "hall", far=70)
    for k in range(5):
        p.volume(f"interior_wing_{k + 1}", "interior", w(k, (A + END) / 2, F + 2.2, 0), (7, 4.4, 7)) if k not in (GARDEN, SEALED) else None
    p.spawn("wing_one", w(ENTRY, A + 12, F, 0), 0)
    p.spawn("wing_two", w(BEDS, A + 12, F, 0), 72)
    p.spawn("wing_three", w(GARDEN, A + 3, F, 0), 144)
    p.spawn("wing_four", w(WORKS, A + 5, F, -0.5), 216)
    p.spawn("wing_five", w(SEALED, A - 1.4, F, 0), 288)     # in the hall, at its welded door: there is no way in
    p.spawn("hall", (-2.2, F, 2.6), 0)
    p.view("front", (17, 6, 58), (0, 2, 12), 62)
    p.view("air", (38, 34, 46), (0, 0, 0), 62)
    p.view("hall", (0.5, F + 1.65, 5.6), (-0.5, F + 2.0, -3), 88)
    p.view("sealed", (-0.5, F + 1.65, -2.2), w(SEALED, A, 1.6, 0), 80)
    for k, n in enumerate(("entry", "beds", "garden", "works")):
        p.view(n, w(k, {BEDS: SCHOOL - 1, GARDEN: STORE - 1, WORKS: A + 3}.get(k, END - 2.5), F + 1.65, 0.6), w(k, A + 6, F + 1.3, 0) if k != WORKS else w(k, A + 14, F + 1.3, 0), 84)
    p.view("school", w(BEDS, SCHOOL + 0.6, F + 1.65, -1.4), w(BEDS, END, F + 1.3, 0.8), 84)
    p.view("store", w(GARDEN, STORE + 0.5, F + 1.65, -1.2), w(GARDEN, END, F + 1.2, 1.2), 88)
    p.view("ledger", (1.2, F + 1.65, 1.4), (3.7, F + 1.0, 5.0), 74)
    p.view("buried", w(SEALED, END + 17, 2.2, -9), w(SEALED, END - 4, 2.5, 0), 66)
    p.view("back", (-34, 5, -30), (0, 2, 0), 66)
    return p
