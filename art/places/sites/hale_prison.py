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


def rough(m, a, b, y0, y1, face, seed, mesh_wire=True):
    """Rock wall from `a` to `b` (x, z), leaning in and out, with mesh pinned over it. `face` is the way it looks."""
    a, b, face = np.array(a, float), np.array(b, float), np.array(face, float)
    long = np.linalg.norm(b - a)
    g = np.random.default_rng(seed)
    k = [(g.uniform(0.5, 2.6), g.uniform(0.6, 2.4), g.random() * 6, g.uniform(0.04, 0.13)) for _ in range(6)]

    def bump(u, v):
        s, y = u * long, y0 + (y1 - y0) * v
        return sum(h * math.sin(p * s + t) * math.cos(q * y + t) for p, q, t, h in k) - 0.18

    def f(u, v, out=0.0):
        d = bump(u, v) + out
        x, z = a + (b - a) * u + face * min(d, 0.12)
        return x, y0 + (y1 - y0) * v, z
    n = max(4, int(long / 0.5))
    m.sheet("rock", f, n, 10, color=(ROCK, ROCK * 1.02, ROCK * 1.08))
    if mesh_wire:
        m.sheet("grating", lambda u, v: f(u, 0.12 + 0.88 * v, 0.07), n, 8, color=0.8)
    mid, t = (a + b) / 2 - face * 0.5, 1.0
    along_x = abs((b - a)[0]) > abs((b - a)[1])
    m.collide((long + 0.6, y1 - y0 + 1, t) if along_x else (t, y1 - y0 + 1, long + 0.6), (mid[0], (y0 + y1) / 2, mid[1]))


def shell(p):
    m = Mesh()
    # one floor and one roof over everything
    m.slab("concrete", X0 - 1, X1 + 1, -3.0, 0.0, -W - DEEP - 1.5, W + 7, bevel=0, color=0.42, solid=True)
    g = np.random.default_rng(4)
    q = [(g.uniform(0.3, 1.6), g.uniform(0.3, 1.6), g.random() * 6) for _ in range(5)]
    z0, z1 = -W - DEEP, W + 5.6
    m.sheet("rock", lambda u, v: (X0 + (X1 - X0) * u, H + 0.1 + 0.1 * sum(math.sin(a * (X0 + (X1 - X0) * u) + b * (z0 + (z1 - z0) * v) + t) for a, b, t in q),
                                  z0 + (z1 - z0) * v), 90, 30, color=(ROCK * 0.8, ROCK * 0.82, ROCK * 0.88))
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
    rough(m, (x, -W), (X1, -W), 0, H, (0, 1), 50)
    # south side, broken by the kitchen and the vent
    kx, kh = KITCHEN
    rough(m, (X0, W), (kx - kh, W), 0, H, (0, -1), 60)
    rough(m, (kx - kh, W), (kx - kh, W + 5.6), 0, H, (1, 0), 61, False)
    rough(m, (kx + kh, W), (kx + kh, W + 5.6), 0, H, (-1, 0), 62, False)
    rough(m, (kx - kh, W + 5.6), (kx + kh, W + 5.6), 0, H, (0, -1), 63, False)
    rough(m, (kx + kh, W), (X1, W), 0, H, (0, -1), 64)
    for x, face in ((X0, 1), (X1, -1)):
        rough(m, (x, -W), (x, W), 0, H, (face, 0), 70 + face, face > 0)
    p.own_mesh("rock", m)


def track(p):
    m = Mesh()
    for z in (-0.42, 0.42):
        m.box("steel", (56, 0.09, 0.07), (4, 0.06, z + 1.4), bevel=0, color=0.8)
    for i in range(62):
        m.box("timber_dark", (0.2, 0.06, 1.5), (-23.5 + 0.9 * i, 0.02, 1.4), bevel=0)
    pipe_x(m, "red", 3.35, -W + 0.75, 0.08, X0 + 1, X1 - 1, joints=(-20, -8, 4, 16, 28))
    pipe_x(m, "steel", 3.6, -W + 0.8, 0.05, X0 + 1, X1 - 1, joints=(-16, 0, 20))
    p.own_mesh("track", m, solid=False)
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
    p.own_mesh("cells", m)


def kitchen(p):
    x, _ = KITCHEN
    m = Mesh()
    p.put("hp_stove", (x - 2.6, 0, W + 4.6), 180).put("hp_table", (x + 1.6, 0, W + 2.4)).put("hp_counter", (x + 2.2, 0, W + 4.7), 180)
    m.text("paint_white", "EAT WHAT YOU COOK", 0.26, (x + 0.4, 2.7, W + 5.35), ry(180), depth=0.004, track=0.06)
    p.own_mesh("mess", m)
    p.light((x, 3.6, W + 3), WARM, 3.6, 9, far=45)
    p.point("cook_1", "terminal", (x - 2.6, 0, W + 3.4), 1.5, label="Cook for the block")


def works(p):
    m = Mesh()
    # weigh gate: a scale under a yellow frame, with the dial and the green Next light
    p.put("hp_scale", (5.0, 0, -1.9))
    for z in (-3.9, 3.9):
        m.box("yellow", (0.4, 3.7, 0.4), (3.0, 1.85, z), color=YEL, solid=True)
    m.box("yellow", (0.5, 0.5, 8.2), (3.0, 3.75, 0), color=YEL)
    m.box("black", (0.06, 0.8, 3.2), (3.3, 3.0, -1.9), bevel=0.01)
    m.text("lamp_green", "NEXT", 0.5, (3.34, 2.82, -1.9), ry(90), depth=0.01, track=0.2)
    m.box("lamp_green", (0.1, 0.24, 0.24), (3.32, 3.0, 0.1), bevel=0.02)
    m.box("black", (0.06, 1.3, 3.4), (2.72, 2.8, 2.0), bevel=0.01)
    for i in range(3):
        m.text("paint_white", f"BLOCK {i + 1}", 0.2, (2.68, 3.15 - 0.36 * i, 1.2), ry(-90), depth=0.004, track=0.05)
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
    p.point("mend_2", "terminal", (-9.0, 0, W - 1.4), 1.4, label="Mend the lamps")
    # ore faces: broken rock with bright seams
    g = np.random.default_rng(9)
    for n, (x, z, yaw) in enumerate(((31.6, -1.8, -90), (31.6, 1.8, -90), (27.5, -W + 0.5, 0), (18.5, -W + 0.5, 0))):
        for i in range(16):
            r = 0.25 + 0.55 * g.random()
            o = ry(yaw) @ np.array([(g.random() - 0.5) * 3, r * 0.4 + (1.6 * g.random() if i > 6 else 0), 0.5 * g.random()])
            m.box("gold_foil" if i % 5 == 0 else "rock", (r, r * 0.8, r), np.array([x, 0, z]) + o, ry(90 * g.random()), bevel=0.06, color=0.9 if i % 5 == 0 else ROCK)
        at = np.array([x, 0, z]) + ry(yaw) @ np.array([0, 0, 1.4])
        p.point(f"ore_{n + 1}", "terminal", at, 1.7, label="Ore face")
    p.light((30, 2.6, 0), "#FFE2B0", 3.4, 8, far=60)
    # a vent cover that has been unscrewed before
    m.box("black", (1.1, 0.9, 0.1), (VENT, 0.6, W - 0.35), bevel=0.01).box("grating", (1.1, 0.9, 0.05), (VENT + 0.25, 0.55, W - 0.45), bevel=0)
    m.text("paint_white", "NOT THIS WAY", 0.1, (VENT, 1.2, W - 0.42), ry(180), depth=0.003)
    p.point("vent_1", "terminal", (VENT, 0, W - 1.3), 1.2, label="Loose vent")
    p.own_mesh("works", m)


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
