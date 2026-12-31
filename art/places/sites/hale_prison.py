"""The Hale mine, where sentences are served: a mesh-lined rock tunnel with three open cell blocks, a kitchen, a weigh gate and the ore faces."""
import math

import numpy as np

from ..kit.mesh import Mesh, ry
from ..kit.place import Place
from ..kits.harrow import KIT, YEL, caged_lamp, gauge, pipe_x, valve
from ..kits.station import KIT as STATION

ROCK = 0.42
H = 4.4       # roof
W = 4.2       # half width of the main tunnel
X0, X1 = -31.0, 33.0
COLD = "#DDE6F2"
WARM = "#FFC98A"
BLOCKS = (-24.0, -14.0, -4.0)  # middles of the cell blocks, on the north side
DEEP = 7.0    # how far a block goes back
HALF = 3.4    # half width of a block
KITCHEN = (-23.0, 5.0)
VENT = 22.0
PAST = 0.9     # how far the rock goes on above the roof's line
WIDE = 1.3     # and the roof past the walls


def rough(m, a, b, y0, y1, face, seed, mesh_wire=True):
    """Rock wall from `a` to `b` (x, z), leaning in and out, with mesh pinned over it. `face` is the way it looks.

    It comes back to the line at both ends and goes on up past the roof, so that no sky shows where two walls or
    a wall and the roof meet. Returns the surface: (along 0..1, height 0..1 of the tunnel, how far out) to a point.
    """
    a, b, face = np.array(a, float), np.array(b, float), np.array(face, float)
    long = np.linalg.norm(b - a)
    g = np.random.default_rng(seed)
    k = [(g.uniform(0.5, 2.6), g.uniform(0.6, 2.4), g.random() * 6, g.uniform(0.04, 0.13)) for _ in range(6)]

    def bump(u, v):
        s, y = u * long, y0 + (y1 - y0) * v
        end = min(1.0, min(u, 1 - u) * long / 0.9)
        return min(sum(h * math.sin(p * s + t) * math.cos(q * y + t) for p, q, t, h in k) - 0.18, 0.12) * end * end * (3 - 2 * end)

    def f(u, v, out=0.0):
        x, z = a + (b - a) * u + face * (bump(u, v) + out)
        return x, y0 + (y1 - y0) * v, z
    n = max(4, int(long / 0.5))
    m.sheet("rock", lambda u, v: f(u, v * (1 + PAST / (y1 - y0))), n, 12, color=(ROCK, ROCK * 1.02, ROCK * 1.08))
    if mesh_wire:
        m.sheet("grating", lambda u, v: f(u, 0.12 + 0.88 * v, 0.07), n, 8, color=0.8)
    mid, t = (a + b) / 2 - face * 0.5, 1.0
    along_x = abs((b - a)[0]) > abs((b - a)[1])
    m.collide((long + 0.6, y1 - y0 + 1, t) if along_x else (t, y1 - y0 + 1, long + 0.6), (mid[0], (y0 + y1) / 2, mid[1]))
    return f


def rubble(m, x, z, yaw, seed):
    """Broken rock heaped against a wall, each piece resting on the floor or on those below it, with ore in some."""
    g = np.random.default_rng(seed)
    turn = ry(yaw)

    def rock(at, size, mat="rock", color=ROCK):
        k, t = g.normal(size=(7, 3)) * 1.7, g.random(7) * 6
        cut = [d / np.linalg.norm(d) for d in g.normal(size=(9, 3))]
        spin = ry(360 * g.random())

        def f(u, v):
            a, b = 2 * math.pi * u, math.pi * (v - 0.5)
            d = np.array([math.cos(a) * math.cos(b), math.sin(b), math.sin(a) * math.cos(b)])
            # flat faces where it broke, and a little roughness
            r = min([1.0] + [0.74 / max(d @ c, 0.1) for c in cut]) * (1 + 0.035 * sum(math.sin(k[i] @ d * 2 + t[i]) for i in range(7)))
            return at + turn @ (spin @ (d * r * size))
        # wound so that the outside is lit
        m.sheet(mat, lambda u, v: f(1 - u, v), 12, 8, color=(color, color * 1.02, color * 1.08) if mat == "rock" else color, both=False)
        return f

    def heap(row, y, back):
        tops = []
        for x0, r in row:
            size = np.array([r * g.uniform(0.95, 1.25), r * g.uniform(0.7, 0.9), r * g.uniform(0.85, 1.1)])
            at = np.array([x, 0, z]) + turn @ np.array([x0, y(x0) + size[1] * 0.5, back + 0.12 * g.random()])
            f = rock(at, size)
            tops.append((x0, at[1] + size[1] * 0.45))
            if g.random() < 0.55:
                for _ in range(3):  # ore showing where it broke
                    rock(f(g.random(), g.uniform(0.55, 0.85)), np.array([1, 0.7, 1]) * g.uniform(0.04, 0.09), "gold_foil", 0.9)
        return tops

    low = heap([(-1.45 + 0.58 * i + 0.1 * g.random(), g.uniform(0.32, 0.46)) for i in range(6)], lambda _: 0.0, 0.3)
    on = lambda tops: lambda x0: min(t for _, t in sorted(tops, key=lambda t: abs(t[0] - x0))[:2])
    mid = heap([(-0.95 + 0.6 * i + 0.1 * g.random(), g.uniform(0.26, 0.36)) for i in range(4)], on(low), 0.16)
    heap([(-0.3 + 0.55 * i, g.uniform(0.18, 0.26)) for i in range(2)], on(mid), 0.08)
    for _ in range(7):  # what rolled away
        r = g.uniform(0.07, 0.17)
        rock(np.array([x, 0, z]) + turn @ np.array([g.uniform(-1.7, 1.7), r * 0.4, g.uniform(0.75, 1.25)]), np.array([1.1, 0.75, 1.0]) * r)


def vein(m, face, u0, u1, seed):
    """Ore in the rock: a crooked seam on a wall made by `rough`, thick in places and gone in others."""
    g = np.random.default_rng(seed)
    t = g.random(4) * 6

    def f(u, v):
        s = u0 + (u1 - u0) * u
        middle = 0.42 + 0.10 * math.sin(5 * u + t[0]) + 0.035 * math.sin(17 * u + t[1])
        wide = 0.022 * max(0.0, 0.55 + math.sin(9 * u + t[2]) + 0.4 * math.sin(31 * u + t[3])) * min(1, 8 * u, 8 * (1 - u))
        return face(s, middle + wide * (2 * v - 1), 0.05 * (1 - (2 * v - 1) ** 2) * min(1, wide / 0.01) - 0.02)
    m.sheet("gold_foil", f, 60, 4, color=0.9)


def shell(p):
    m = Mesh()
    # one floor and one roof over everything
    m.slab("concrete", X0 - 1, X1 + 1, -3.0, 0.0, -W - DEEP - 1.5, W + 7, bevel=0, color=0.42, solid=True)
    g = np.random.default_rng(4)
    q = [(g.uniform(0.3, 1.6), g.uniform(0.3, 1.6), g.random() * 6) for _ in range(5)]
    z0, z1 = -W - DEEP, W + 5.6

    def roof(u, v):
        x, z = X0 - WIDE + (X1 - X0 + 2 * WIDE) * u, z0 - WIDE + (z1 - z0 + 2 * WIDE) * v
        return x, H + 0.1 + 0.1 * sum(math.sin(a * x + b * z + t) for a, b, t in q), z
    m.sheet("rock", roof, 94, 34, color=(ROCK * 0.8, ROCK * 0.82, ROCK * 0.88))
    m.sheet("grating", lambda u, v: (X0 + (X1 - X0) * u, H - 0.5 + 0.05 * math.sin(X0 + 64 * u), -W + 2 * W * v), 90, 8, color=0.7)
    p.collide((X1 - X0 + 2, 1.0, z1 - z0 + 2), ((X0 + X1) / 2, H + 0.7, (z0 + z1) / 2))
    # north side, broken by the blocks
    x = X0
    for i, c in enumerate(BLOCKS):
        rough(m, (x, -W), (c - HALF, -W), 0, H, (0, 1), 10 + i)
        rough(m, (c - HALF, -W), (c - HALF, -W - DEEP), 0, H, (1, 0), 20 + i, False)
        rough(m, (c + HALF, -W), (c + HALF, -W - DEEP), 0, H, (-1, 0), 30 + i, False)
        rough(m, (c - HALF, -W - DEEP), (c + HALF, -W - DEEP), 0, H, (0, 1), 40 + i)
        x = c + HALF
    north = rough(m, (x, -W), (X1, -W), 0, H, (0, 1), 50)
    # south side, broken by the kitchen and the vent
    kx, kh = KITCHEN
    rough(m, (X0, W), (kx - kh, W), 0, H, (0, -1), 60)
    rough(m, (kx - kh, W), (kx - kh, W + 5.6), 0, H, (1, 0), 61, False)
    rough(m, (kx + kh, W), (kx + kh, W + 5.6), 0, H, (-1, 0), 62, False)
    rough(m, (kx - kh, W + 5.6), (kx + kh, W + 5.6), 0, H, (0, -1), 63, False)
    rough(m, (kx + kh, W), (X1, W), 0, H, (0, -1), 64)
    for x, face in ((X0, 1), (X1, -1)):
        end = rough(m, (x, -W), (x, W), 0, H, (face, 0), 70 + face, face > 0)
    vein(m, end, 0.08, 0.92, 5)
    vein(m, north, 0.55, 0.96, 6)
    p.own_mesh("rock", m, indoors=True)
    # Sheets of rock let sunlight through where they are seen from behind. A plain closed box outside them keeps it off.
    box, low, high, out = Mesh(), -0.4, H + 1.6, WIDE + 0.5
    wide, tall, deep = X1 - X0 + 2 * out, high - low, z1 - z0 + 2 * out
    x, y, z = (X0 + X1) / 2, (low + high) / 2, (z0 + z1) / 2
    for s in (-1, 1):
        box.box("black", (wide, tall, 0.3), (x, y, z + s * deep / 2), bevel=0)
        box.box("black", (0.3, tall, deep), (x + s * wide / 2, y, z), bevel=0)
        box.box("black", (wide, 0.3, deep), (x, y + s * tall / 2, z), bevel=0)
    p.own_mesh("dark", box, solid=False, shadow="only")


def track(p):
    m = Mesh()
    for z in (-0.42, 0.42):
        m.box("steel", (56, 0.09, 0.07), (4, 0.06, z + 1.4), bevel=0, color=0.8)
    for i in range(62):
        m.box("timber_dark", (0.2, 0.06, 1.5), (-23.5 + 0.9 * i, 0.02, 1.4), bevel=0)
    pipe_x(m, "red", 3.35, -W + 0.75, 0.08, X0 + 1, X1 - 1, joints=(-20, -8, 4, 16, 28))
    pipe_x(m, "steel", 3.6, -W + 0.8, 0.05, X0 + 1, X1 - 1, joints=(-16, 0, 20))
    p.own_mesh("track", m, solid=False, indoors=True)
    for x in range(-29, 33, 6):
        p.put("hx_tunnel_set", (x, 0, 0), 0, (1.4, 1.12, 1.6))
        p.light((x, 3.4, 0), COLD, 3.0, 8.5, far=60)
    for x, y in ((-10, 0), (13.5, 0), (24.5, 4)):
        p.put("hp_ore_cart", (x, 0.05, 1.4), y)


def cells(p):
    m = Mesh()
    for i, c in enumerate(BLOCKS):
        z = -W - DEEP
        for s in (-1, 1):
            for k, dz in enumerate((1.4, 4.0)):
                p.put("hp_bunk", (c + s * 2.2, 0, z + dz), 90)
        p.spawn(f"cell_{i + 1}", (c, 0.03, z + 3.6), 180)
        # the bars stand open: the only way out is time
        for s in (-1, 1):
            for b in range(8):
                m.rod("steel_dark", (c + s * (1.5 + 0.24 * b), 0, -W - 0.3), (c + s * (1.5 + 0.24 * b), 3.4, -W - 0.3), 0.025, seg=6)
            p.collide((1.9, 3.4, 0.12), (c + s * 2.4, 1.7, -W - 0.3))
        m.box("yellow", (2 * HALF - 0.4, 0.22, 0.14), (c, 3.5, -W - 0.3), bevel=0.01, color=YEL)
        m.box("black", (2.6, 0.7, 0.06), (c, 3.05, -W + 0.18), bevel=0.01)
        m.text("yellow", f"BLOCK {i + 1}", 0.42, (c, 2.92, -W + 0.215), depth=0.01, color=YEL, track=0.12)
        caged_lamp(m, (c, H - 0.3, z + 3))
        p.light((c, 3.6, z + 3), WARM, 2.6, 7, far=45)
        p.light((c, 2.4, z + 0.9), WARM, 1.3, 4.5, far=35)
    p.own_mesh("cells", m, indoors=True)


def kitchen(p):
    x, _ = KITCHEN
    m = Mesh()
    p.put("hp_stove", (x - 2.6, 0, W + 4.6), 180).put("hp_table", (x + 1.6, 0, W + 2.4)).put("hp_counter", (x + 2.2, 0, W + 4.7), 180)
    m.box("black", (4.4, 0.6, 0.06), (x + 2.5, 3.1, W - 0.1), bevel=0.01).text("paint_white", "EAT WHAT YOU COOK", 0.26, (x + 2.5, 3.0, W - 0.135), ry(180), depth=0.004, track=0.06)
    for s in (0.6, 4.4):
        m.rod("steel_dark", (x + s, 3.3, W - 0.1), (x + s, H + 0.5, W - 0.1), 0.03, seg=6)
    p.own_mesh("mess", m, indoors=True)
    p.light((x, 3.6, W + 3), WARM, 3.6, 9, far=45)
    p.light((x + 2.4, 2.9, W + 4.2), WARM, 1.6, 5, far=40)
    p.point("cook_1", "terminal", (x - 2.6, 0, W + 3.4), 1.5, label="Cook for the block")


def works(p):
    m = Mesh()
    # weigh gate: a scale under a yellow frame, with the dial and the green Next light
    p.put("hp_scale", (5.0, 0, -1.9))
    for z in (-3.9, 3.9):
        m.box("yellow", (0.4, 3.7, 0.4), (3.0, 1.85, z), color=YEL, solid=True)
    m.box("yellow", (0.5, 0.5, 8.2), (3.0, 3.75, 0), color=YEL)
    m.box("black", (0.06, 1.0, 3.9), (3.27, 3.1, -1.6), bevel=0.01)
    m.text("lamp_green", "NEXT", 0.5, (3.31, 2.82, -1.9), ry(90), depth=0.01, track=0.2)
    m.box("lamp_green", (0.1, 0.24, 0.24), (3.32, 3.0, 0.1), bevel=0.02)
    m.box("black", (0.06, 1.5, 3.4), (2.73, 2.85, 2.0), bevel=0.01)
    for i in range(3):
        m.text("paint_white", f"BLOCK {i + 1}", 0.2, (2.695, 3.15 - 0.36 * i, 1.2), ry(-90), depth=0.004, track=0.05)
    p.light((5, 3.2, -1.9), "#9BF0B4", 1.6, 5, far=40)
    p.point("weigh_1", "terminal", (5.0, 0.09, -1.6), 1.8, label="Weigh gate")
    # pump
    m.cyl("blue_grey", 0.5, 1.5, (12, 0, W - 1.0), seg=18).cyl("steel_dark", 0.6, 0.12, (12, 1.5, W - 1.0), seg=18)
    m.rod("steel", (12, 1.0, W - 1.0), (13.6, 1.0, W - 1.0), 0.14, seg=10).box("steel_dark", (0.8, 0.9, 0.7), (13.9, 0.5, W - 1.0), bevel=0.03)
    valve(m, (12, 1.0, W - 1.6), 0.2)
    gauge(m, (13.9, 0.75, W - 1.4), 0.14, -60)
    m.collide((2.6, 1.6, 1.2), (12.9, 0.8, W - 1.0))
    p.point("mend_1", "terminal", (12.6, 0, W - 2.2), 1.5, label="Mend the pump")
    # lamp board
    m.box("steel_dark", (1.2, 1.5, 0.3), (-9.0, 1.4, W - 0.45), bevel=0.02, solid=True).box("lamp_amber", (0.12, 0.12, 0.04), (-9.3, 1.9, W - 0.62), bevel=0)
    for x in (-9.5, -8.5):  # stands on legs, since the rock behind it is uneven
        m.box("steel_dark", (0.08, 2.2, 0.08), (x, 1.1, W - 0.26), bevel=0.01).box("steel_dark", (0.08, 0.08, 1.2), (x, 2.0, W + 0.3), bevel=0)
    p.point("mend_2", "terminal", (-9.0, 0, W - 1.4), 1.4, label="Mend the lamps")
    # ore faces: broken rock heaped under bright seams
    for n, (x, z, yaw) in enumerate(((32.3, -1.8, -90), (32.3, 1.8, -90), (27.5, -W + 0.3, 0), (18.5, -W + 0.3, 0))):
        rubble(m, x, z, yaw, 90 + n)
        at = np.array([x, 0, z]) + ry(yaw) @ np.array([0, 0, 1.6])
        p.point(f"ore_{n + 1}", "terminal", at, 1.7, label="Ore face")
    p.light((30, 2.6, 0), "#FFE2B0", 3.4, 8, far=60)
    # a vent cover that has been unscrewed before
    m.box("black", (1.1, 0.9, 0.1), (VENT, 0.6, W - 0.35), bevel=0.01).box("grating", (1.1, 0.9, 0.05), (VENT + 0.25, 0.55, W - 0.45), bevel=0)
    m.text("paint_white", "NOT THIS WAY", 0.1, (VENT, 1.2, W - 0.42), ry(180), depth=0.003)
    p.point("vent_1", "terminal", (VENT, 0, W - 1.3), 1.2, label="Loose vent")
    p.own_mesh("works", m, indoors=True)


def build():
    p = Place("hale_prison", [STATION, KIT])
    p.spawn("arrive_1", (-28, 0.03, 0), -90)
    shell(p)
    track(p)
    cells(p)
    kitchen(p)
    works(p)
    p.volume("interior_mine", "interior", ((X0 + X1) / 2, H / 2, -1), (X1 - X0, H + 1, 2 * W + DEEP + 7))
    p.probe((1, 2.2, 0), (X1 - X0, H + 1, 2 * W), ambient="#5A6068", energy=0.5)
    p.view("gate", (-3, 1.8, 1.6), (12, 1.8, -1.6), 72)
    p.view("cells", (-9, 1.7, 1.4), (-25, 1.4, -6), 74)
    p.view("face", (22, 1.8, 0.4), (32, 1.4, -0.6), 72)
    return p
