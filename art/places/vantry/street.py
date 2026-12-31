"""Vantry street and clinic: from the pad edge at x=36 up to steps against the canyon wall at x=94.

The lane follows +X, about 4.6 m wide, walking level 0.3. South houses (z<0) face +Z, north ones face -Z.
Everything is merged into a few one-off models per block, so the whole street costs few draw calls.
"""
import math

import numpy as np

from ..kit.mesh import I3, SANS, SERIF, Mesh, catenary, rx, ry, rz, smooth_path
from ..kits import vantry as V

Y = 0.3       # walking level
GH = 3.4      # ground floor height
FACE = 2.35   # half width of the lane
S, N = I3, ry(180)
RED, GREEN, OCHRE = ("#A8392B", "#DDD2BE"), ("#3F6B58", "#DDD2BE"), ("#B5762F", "#D8C7A4")

# side, x0, bays, floors above ground, wall, colour, face offset (+ is back from the lane), seed
HOUSES = [
    ("s", 36.0, 3, 3, "plaster", (1.0, 0.98, 0.92), 0.0, 11), ("s", 45.0, 2, 5, "plaster_ochre", (1.05, 1.0, 0.95), 0.25, 12),
    ("s", 51.0, 3, 4, "brick", (1.0, 1.0, 1.0), -0.1, 13), ("s", 60.0, 3, 6, "plaster_red", (1.0, 1.0, 1.0), 0.15, 14),
    ("s", 69.0, 3, 3, "plaster", (0.86, 0.94, 0.95), 0.0, 15), ("s", 78.0, 3, 7, "plaster_ochre", (0.95, 0.95, 0.95), 0.2, 16),
    ("s", 87.0, 3, 5, "brick_dark", (1.1, 1.1, 1.1), 0.1, 17),
    ("n", 36.0, 3, 2, "plaster_red", (1.05, 0.95, 0.9), 0.0, 21), ("n", 45.0, 3, 5, "plaster", (0.97, 0.93, 0.84), 0.2, 22),
    ("n", 54.0, 3, 7, "brick_dark", (1.1, 1.1, 1.1), -0.05, 23), ("n", 63.0, 4, 3, "plaster", (1.0, 1.0, 0.98), 0.3, 24),
    ("n", 75.0, 3, 6, "plaster_ochre", (1.0, 1.0, 1.0), 0.05, 25), ("n", 84.0, 4, 4, "brick", (1.0, 1.0, 1.0), 0.15, 26),
]


def side(s, x, off=0.0, y=Y):
    """Point on a house face, and the turn that makes +Z look into the lane."""
    return (np.array([x, y, -(FACE + off)]), S) if s == "s" else (np.array([x, y, FACE + off]), N)


def grime(p):
    """The lane is deep and narrow: walls darken towards the ground, more so up the street."""
    t = np.clip((p[:, 1] - 2.0) / 13, 0, 1)
    f = 0.62 + 0.38 * t * t * (3 - 2 * t)
    return np.column_stack([f, f * (0.96 + 0.04 * t), f * (0.92 + 0.08 * t)])


def ground(p):
    m = Mesh()
    m.slab("flagstone_wet", 35.0, 38.0, -4.0, 0.0, -2.9, 2.9, bevel=0)
    m.slab("flagstone_wet", 38.0, 38.45, -4.0, 0.15, -2.9, 2.9, bevel=0.02)
    m.slab("flagstone_wet", 38.45, 88.05, -4.0, Y, -2.95, 2.95, bevel=0.02)
    m.collide((3.2, 4, 6), (36.5, -2, 0)).collide((0.6, 4, 6), (38.2, -1.85, 0)).collide((49.7, 4, 6), (63.2, Y - 2, 0))
    g = np.random.default_rng(2)
    # loose lifted stones and a shallow gutter each side break the flat floor
    for z in (-2.12, 2.12):
        x = 38.6
        while x < 87.5:
            w = 0.5 + 0.5 * g.random()
            m.box("flagstone_wet", (w - 0.03, 0.12, 0.36), (x + w / 2, Y + 0.012 * g.random(), z), rz(0.8 * (g.random() - 0.5)), bevel=0.015,
                  color=0.7 + 0.5 * g.random())
            x += w
    for _ in range(120):
        x, z = 39 + 48 * g.random(), 3.4 * (g.random() - 0.5)
        m.box("flagstone_wet", (0.55 + 0.4 * g.random(), 0.06, 0.4 + 0.25 * g.random()), (x, Y - 0.016, z), rx(1.2 * (g.random() - 0.5)) @ rz(1.4 * (g.random() - 0.5)),
              bevel=0.012, color=0.6 + 0.6 * g.random())
    # steps up to the landing at the cliff
    n = 15
    for i in range(n):
        y = Y + (3.0 - Y) * (i + 1) / n
        x = 88.0 + 6.0 * i / n
        m.slab("flagstone_wet", x, 94.05 if i == n - 1 else x + 0.43, y - 0.6, y, -2.95, 2.95, bevel=0.015, color=0.85 + 0.25 * g.random())
        m.collide((0.42, 0.6, 5.9), (x + 0.2, y - 0.3, 0))
    m.slab("flagstone_wet", 94.0, 95.6, -1.0, 3.0, -2.95, 2.95, bevel=0)
    m.collide((1.8, 3, 5.9), (94.8, 1.5, 0))
    m.collide((0.4, 8, 6.4), (94.65, 7.0, 0))  # front of the house that closes the lane, with its door
    m.box("timber_dark", (0.16, 2.5, 1.5), (94.4, 4.25, 0), bevel=0.02)
    m.box("teal", (0.2, 2.2, 1.2), (94.38, 4.1, 0), bevel=0.02)
    m.box("window_warm", (0.22, 0.3, 1.2), (94.38, 5.42, 0), bevel=0)
    for z in (-0.02,):
        m.rod("black", (88.2, Y + 1.0, z), (94.2, 4.0, z), 0.025)
        for t in (0, 0.33, 0.66, 1):
            m.rod("black", (88.2 + 6 * t, Y + 2.7 * t, z), (88.2 + 6 * t, Y + 1.0 + 2.7 * t, z), 0.02)
    p.own_mesh("street_ground", m)


def houses(p):
    """Upper floors and the plain sides; ground floors are added by shops()."""
    blocks = {}
    for s, x0, nb, fl, mat, col, off, seed in HOUSES:
        w = nb * 3.0
        at, r = side(s, x0 + w / 2, off)
        m = Mesh()
        V.house(m, nb, 3, fl, mat, seed, col, detail=2, y0=GH, found=0, sides="flr", paint=["green", "red", "teal", "timber_dark"][seed % 4],
                lit=0.12, at=at, rot=r)
        g = np.random.default_rng(seed)
        # outer ends of the ground floor, seen from the pad
        if x0 == 36.0:
            q = Mesh()
            f = -1 if s == "s" else 1
            for i in range(3):
                V.bay(q, mat, ["shutter", "blank", "window"][i], (f * w / 2, 0, -1.5 - 3 * i), ry(f * 90), col, h=GH)
            q.box("concrete", (0.12, 4.0, 9.0), (f * (w / 2 - 0.06), -2.0, -4.5), color=0.7)
            q.collide((w, GH + 4, 6.0), (0, (GH - 4) / 2, -6.0))
            m.merge(q, at, r)
        m.shade(grime)
        blocks.setdefault((s, int(x0 >= 60)), Mesh()).merge(m)
        # string of downpipes between houses
        px = x0 + 0.12
        z = (-(FACE + off) + 0.1) if s == "s" else (FACE + off - 0.1)
        top = Y + GH + fl * 3
        pipes = Mesh()
        V.pipe(pipes, [(px, top, z), (px, 0.5, z)], 0.06, ["steel", "rust"][seed % 2], 3.0)
        blocks[(s, int(x0 >= 60))].merge(pipes)
    for (s, k), m in blocks.items():
        p.own_mesh(f"street_houses_{s}{k}", m)


def back_rows(p):
    """Houses behind the front rows and stacked up the cliff, so the lane has a skyline."""
    g = np.random.default_rng(77)
    a, b = Mesh(), Mesh()
    for s in (-1, 1):
        for row, (z0, lo) in enumerate(((13.5, 5), (25.0, 4))):
            x = 37.0 + 2 * row
            while x < 92:
                nb = 2 + int(g.integers(2))
                V.house(a if x < 64 else b, nb, 3, lo + int(g.integers(4)), V.WALLS[g.integers(5)], int(g.integers(1e6)), 0.85 + 0.25 * g.random(),
                        detail=1, found=5, at=(x + nb * 1.5, 0, s * z0), rot=S if s < 0 else N)
                x += nb * 3 + (0 if g.random() < 0.6 else 1.5)
    # up the cliff: the real ground rises from (94, -3) to (109, 62), so each row stands just in front of it
    c = Mesh()
    for lvl, (x, y) in enumerate(((94.45, 3.0), (97.0, 14.0), (100.0, 27.0), (103.0, 40.0), (105.7, 52.0))):
        z = -40.0 + 2 * g.random()
        while z < 38:
            nb = 2 + int(g.integers(2))
            mid = z + nb * 1.5
            fl = 3 + int(g.integers(3)) if lvl else 3 + int(g.integers(2))
            mat, c0 = V.WALLS[g.integers(5)], 0.9 + 0.25 * g.random()
            if abs(mid) < 9:  # what you see at the end of the lane
                mat, c0, fl = "plaster", 1.45, 3
            V.house(c, nb, 3, fl, mat, int(g.integers(1e6)), c0, detail=1 if abs(mid) < 9 and lvl < 3 else int(not lvl), lit=0.45 if abs(mid) < 9 else 0.14, found=9 if lvl else 3,
                    at=(x - 1.2 * g.random() * (lvl > 0), y, mid), rot=ry(-90))
            z += nb * 3 + (0 if g.random() < 0.7 else 1.0)
    p.own_mesh("street_back_a", a)
    p.own_mesh("street_back_b", b)
    p.own_mesh("street_cliff", c)
    # terrace walls that carry the cliff rows, and side walls closing the landing
    w = Mesh()
    for x, y in ((97.2, 14.0), (100.2, 27.0), (103.2, 40.0), (105.9, 52.0)):
        w.box("plaster", (1.0, 5.0, 82.0), (x, y - 2.4, 0), color=1.1)
        w.box("concrete", (1.6, 0.25, 82.0), (x - 0.1, y + 0.05, 0), color=0.8)
    p.own_mesh("street_terraces", w)



def shops(p):
    front = {0: Mesh(), 1: Mesh()}
    lamps = []

    def shop(s, x0, w, name, seed, **k):
        off = next(h[6] for h in HOUSES if h[0] == s and h[1] <= x0 + 0.1 and x0 < h[1] + h[2] * 3 - 0.1)
        at, r = side(s, x0 + w / 2, off)
        L = V.shopfront(front[int(x0 >= 60)], w, name, seed, at, r, GH, **k)
        lamps.append((x0, np.mean(L, 0), w))

    def shut(s, x0, w, seed, **k):
        h = next(h for h in HOUSES if h[0] == s and h[1] <= x0 + 0.1 and x0 < h[1] + h[2] * 3 - 0.1)
        at, r = side(s, x0 + w / 2, h[6])
        q = V.shut_front(Mesh(), w, seed, (0, 0, 0), I3, GH, h[4], h[5], **k)
        q.merge(Mesh(), (0, 0, 0))
        m = Mesh().merge(q, at, r)
        m.shade(grime)
        front[int(x0 >= 60)].merge(m)

    shop("s", 40.0, 5.0, "ODA'S NOODLES", 1, counter="red", board="red", stripes=RED)
    shut("s", 36.0, 4.0, 31, paint="green")
    shut("s", 45.0, 6.0, 33, paint="green")
    shop("s", 51.0, 4.5, "", 3, counter="sign_green", stripes=RED)
    shut("s", 55.5, 4.5, 34, paint="red")
    shop("s", 60.0, 4.5, "SPICE & SALT", 5, counter="timber", board="sign_green", stripes=OCHRE)
    shut("s", 64.5, 4.5, 35, paint="teal")
    shop("s", 69.0, 5.0, "HARL BREAD", 7, counter="timber", board="red", stripes=GREEN)
    shut("s", 74.0, 4.0, 36, paint="timber_dark")
    shut("s", 78.0, 4.5, 37, paint="green")
    shop("s", 82.5, 4.5, "", 9, counter="blue_grey", stripes=RED, stock="tools")
    shut("s", 87.0, 9.0, 38, paint="red")
    shut("n", 36.0, 3.8, 41, paint="teal")
    shop("n", 39.8, 5.2, "LAMP & WIRE", 2, counter="timber", board="timber_dark", cloth=False, stock="food")
    shop("n", 45.0, 4.5, "", 4, counter="timber", stripes=RED, stock="tools")
    shut("n", 49.5, 4.5, 42, paint="green")
    shop("n", 54.0, 5.0, "SCALES", 6, counter="red", board="blue_grey", stripes=OCHRE, stock="tools")
    shut("n", 59.0, 4.0, 43, paint="red")
    shop("n", 75.0, 4.5, "MENDING", 8, counter="sign_green", board="timber_dark", stripes=GREEN, stock="cloth")
    shut("n", 79.5, 4.5, 44, paint="teal")
    shut("n", 84.0, 12.0, 45, paint="green")
    for k, v in front.items():
        p.own_mesh(f"street_shops_{k}", v, far=220, shadow=False)
    for x0, q, w in lamps:
        p.light(q + [0, 0.1, 0], "#FFC07A", 2.2, 4.6, far=45, shadow=False)


def signs(p):
    m = Mesh()

    def hang(s, x, y, text, w, h, mat, ink="#E4D9C2", **k):
        off = next(q[6] for q in HOUSES if q[0] == s and q[1] <= x < q[1] + q[2] * 3)
        at, r = side(s, x, off, y)
        V.hang_sign(m, text, w, h, at, r, mat, ink, **k)

    hang("s", 45.8, 4.95, "ROOMS", 1.15, 1.35, "blue_grey", "#C9BC9F")
    hang("s", 50.6, 4.7, "TEA", 0.85, 0.75, "sign_green")
    hang("n", 47.6, 5.0, "TOOLS", 1.3, 0.8, "timber", "#2A221C")
    hang("n", 52.6, 5.15, "REPAIR", 0.95, 0.6, "red", font=SANS)
    hang("n", 57.6, 4.6, "SCALES", 0.9, 0.5, "blue_grey", font=SANS)
    hang("s", 59.4, 6.6, "BATHS", 1.0, 0.7, "red")
    hang("s", 68.2, 5.2, "CLOTH", 0.9, 0.55, "timber_dark")
    hang("s", 73.4, 4.5, "BREAD", 0.8, 0.5, "white", "#5A2B1E")
    hang("n", 74.6, 6.4, "ROPE", 0.8, 0.6, "sign_green")
    hang("n", 82.0, 4.8, "KEYS CUT", 1.0, 0.45, "red", font=SANS)
    hang("s", 81.5, 5.6, "OLD STAIR HOTEL", 1.3, 0.7, "blue_grey")
    hang("n", 64.3, 4.6, "CLINIC", 1.15, 0.6, "sign_green", "#F2EFE6", font=SANS)
    p.own_mesh("street_signs", m, far=300, shadow=False)


def overhead(p):
    g = np.random.default_rng(9)
    m = Mesh()
    # twin pipes and a footbridge, as in the picture
    V.pipe(m, [(56.5, 6.4, -2.6), (56.5, 6.4, 2.6)], 0.17, "rust", 1.6)
    V.pipe(m, [(57.1, 5.95, -2.6), (57.1, 5.95, 2.6)], 0.2, "steel", 1.7)
    V.pipe(m, [(45.6, 13.5, -2.55), (45.6, 5.6, -2.55), (45.6, 5.6, -2.55)][:2], 0.17, "steel", 1.7)
    V.pipe(m, [(54.4, 17, 2.25), (54.4, 6.2, 2.25)], 0.12, "rust", 1.7)
    V.pipe(m, [(69.2, 9, 2.6), (69.2, 7.6, 2.6)], 0.1, "steel", 1.7)
    for x in (56.5, 57.1):
        m.rod("black", (x, 6.2, 0.8), (56.8, 8.5, 2.3), 0.012, seg=4)
    for x, y, w, mat, c in ((66.0, 10.2, 2.4, "plaster_ochre", 0.9), (80.5, 13.4, 2.6, "plaster", 0.9)):
        b = Mesh()
        b.box("concrete", (w + 0.2, 0.3, 5.6), (0, 0, 0), color=0.7)
        for f in (90, -90):
            for z in (-1.2, 1.2):
                V.bay(b, mat, ["window", "lit"][int(z > 0)], ry(f) @ np.array([z, 0.15, w / 2]), ry(f), c, w=2.4, h=2.6)
        b.box("rust", (w + 0.7, 0.1, 5.6), (0, 2.85, 0))
        for z in (-1.9, 1.9):
            b.beam("timber_dark", (0, -0.15, z), (0, -1.1, z + math.copysign(0.6, z)), 0.18)
        b.collide((w, 3.0, 5.4), (0, 1.35, 0))
        m.merge(b, (x, y, 0))
    # wires
    for i in range(26):
        x = 38 + 50 * g.random()
        y0, y1 = 5.5 + 7 * g.random(), 5.5 + 7 * g.random()
        dx = 14 * (g.random() - 0.5)
        m.tube("black", catenary((x, y0, -2.35), (min(x + dx, 89), y1, 2.35), 0.25 + 0.5 * g.random(), 10), 0.009 + 0.007 * g.random(), 4, caps=False)
    for i in range(5):  # bundles along the walls
        s = -1 if i % 2 else 1
        m.tube("black", catenary((37 + 9 * i, 4.4 + 0.3 * i, s * 2.3), (47 + 9 * i, 4.7, s * 2.3), 0.3, 10), 0.016, 4, caps=False)
    # washing and flags
    V.cloth_line(m, (43.0, 8.9, -2.3), (43.6, 8.7, 2.3), g, 0.25, big=True)
    V.cloth_line(m, (49.5, 11.6, -2.2), (50.6, 12.2, 2.3), g, 0.3, big=True)
    V.cloth_line(m, (61.0, 6.6, -2.3), (61.8, 6.8, 2.3), g, 0.25)
    V.cloth_line(m, (63.0, 13.5, -2.3), (62.0, 14.2, 2.3), g, 0.3, big=True)
    V.cloth_line(m, (73.5, 8.0, -2.3), (73.0, 8.6, 2.3), g, 0.3, big=True)
    V.cloth_line(m, (92.0, 9.6, -2.3), (92.6, 9.9, 2.3), g, 0.35, big=True)
    V.cloth_line(m, (84.0, 7.4, -2.3), (85.0, 7.4, 2.3), g, 0.3)
    p.own_mesh("street_overhead", m, far=600)
    lm = Mesh()
    for s, x, y in (("n", 53.2, 4.35), ("s", 56.0, 4.6), ("n", 72.8, 4.5), ("s", 77.0, 4.4), ("n", 86.0, 4.6)):
        off = next(q[6] for q in HOUSES if q[0] == s and q[1] <= x < q[1] + q[2] * 3)
        at, r = side(s, x, off, y)
        V.wall_lamp(lm, at, r)
        p.light(at + r @ np.array([0, -0.25, 0.9]), "#FFC688", 3.0, 7.5, far=70)
    p.own_mesh("street_lamps", lm, far=300, shadow=False)


def props(p):
    g = np.random.default_rng(5)
    m = Mesh()
    F = V.FRUIT
    zs = -(FACE - 0.55)
    # foreground left, under Oda's counter
    V.crate_fruit(m, (40.7, Y, zs + 0.12), ry(8), g, ["#E2C48F", "#D9B36C", "#E8CF9B"], 0.9, 0.62, 0.36, 0.07)
    V.crate_fruit(m, (41.75, Y, zs - 0.02), ry(-12), g, ["#D9A85C", "#C76B3A"], 0.62, 0.5, 0.26, 0.055)
    V.jar(m, (45.4, Y, zs - 0.1), 1.05)
    V.jar(m, (46.0, Y, zs - 0.2), 0.85, 0.85)
    V.jar(m, (41.1, Y, 1.85), 1.0, 0.95)
    V.jar(m, (41.8, Y, 1.9), 0.85)
    # cart in the lane, right of centre
    V.fruit_cart(m, (46.9, Y, 1.25), ry(4))
    station = p.kits[0].pieces
    m.merge(station["pr_drum"], (45.2, Y, 1.95))
    m.merge(station["pr_drum"], (49.0, Y, -1.9))
    m.merge(station["pr_drum"], (59.3, Y, 1.95))
    V.crate_fruit(m, (54.0, Y, -1.95), ry(3), g, F[:3], 0.9, 0.5, 0.36)
    V.crate_fruit(m, (54.0, Y + 0.38, -1.95), ry(-4), g, F[2:], 0.9, 0.5, 0.26)
    V.crate_fruit(m, (56.4, Y, 1.95), ry(2), g, F[1:4], 0.9, 0.5, 0.36)
    for x, z, s in ((60.9, 1.95, 0.8), (68.2, -1.9, 0.9), (68.8, -1.95, 0.7), (78.4, 1.95, 0.9), (82.0, -1.95, 1.0)):
        V.jar(m, (x, Y, z), s, 0.8 + 0.3 * g.random())
    for x, z in ((64.6, 1.72), (73.4, 1.72), (65.9, -1.98), (77.0, -1.98), (86.9, 2.0), (86.9, -2.0)):
        V.plant(m, (x, Y, z), 2.2, g)
        m.collide((0.4, 0.6, 0.4), (x, Y + 0.3, z))
    for (x, z, w, d) in ((41.2, zs, 2.0, 0.7), (45.7, zs - 0.15, 1.3, 0.7), (41.45, 1.92, 1.4, 0.6), (54.0, -1.95, 0.9, 0.5), (56.4, 1.95, 0.9, 0.5),
                         (68.5, -1.92, 1.3, 0.6)):
        m.collide((w, 0.8, d), (x, Y + 0.4, z))
    # benches
    bench = p.kits[-1].pieces["va_bench"]
    for i, (x, z, r) in enumerate(((62.0, 1.98, N), (76.0, -1.98, S), (81.0, 1.98, N))):
        m.merge(bench, (x, Y, z), r)
        p.point(f"seat_bench_{i + 1}", "seat", (x, Y, z - math.copysign(0.45, z)), 1.2, yaw=0.0 if z > 0 else 180.0)
    # job board
    b = Mesh()
    b.box("timber_dark", (1.9, 1.25, 0.07), (0, 1.55, 0), bevel=0.01)
    b.box("timber_pale", (1.76, 1.1, 0.02), (0, 1.55, 0.04), bevel=0)
    for i in range(15):
        c = ["#E8E0CC", "#D9CDAE", "#D6DAD4", "#C9B98F"][g.integers(4)]
        b.box("paint_white", (0.2 + 0.08 * g.random(), 0.24 + 0.08 * g.random(), 0.004), (-0.7 + 0.35 * (i % 5) * 1.0, 1.9 - 0.34 * (i // 5), 0.055),
              rz(7 * (g.random() - 0.5)), bevel=0, color=c)
    b.box("red", (1.9, 0.26, 0.08), (0, 2.32, 0), bevel=0.01)
    b.text("paint_white", "WORK", 0.14, (0, 2.25, 0.04), depth=0.012, font=SERIF, color="#E9DFCB", track=0.1)
    b.box("rust", (2.1, 0.03, 0.4), (0, 2.5, 0.12), rx(12), bevel=0)
    for s in (-0.9, 0.9):
        b.box("timber_dark", (0.09, 2.5, 0.09), (s, 1.25, -0.02))
    b.collide((2.0, 2.4, 0.2), (0, 1.2, 0))
    m.merge(b, (52.0, Y, 2.12), N)
    p.point("term_jobs_vantry", "terminal", (52.0, Y, 1.2), 1.5, yaw=180.0, label="Job board")
    m.box("lamp_warm", (1.2, 0.03, 0.05), (52.0, Y + 2.42, 1.95), bevel=0)
    p.own_mesh("street_props", m, far=220)


def clinic(p):
    """Ground floor of the fourth north house: x 63 to 75, inside 8.4 x 6 m."""
    m = Mesh()
    zf = FACE + 0.3                       # street face
    x0, x1, z0, z1 = 64.6, 73.0, zf + 0.3, zf + 6.3
    top = Y + 3.0
    dx = 69.0                             # doorway 1.6 m wide
    tile = lambda *a, **k: m.slab("tile_white", *a, bevel=0, **k)
    # front wall, with doorway and a long window east of it
    for a, b, lo, hi in ((63.0, 65.2, 0, 3.4), (65.2, 67.2, 0, 1.0), (65.2, 67.2, 2.4, 3.4), (67.2, dx - 0.8, 0, 3.4), (dx - 0.8, dx + 0.8, 2.35, 3.4),
                         (dx + 0.8, 71.0, 0, 3.4), (71.0, 73.0, 0, 1.0), (71.0, 73.0, 2.4, 3.4), (73.0, 75.0, 0, 3.4)):
        tile(a, b, Y + lo, Y + hi, zf, zf + 0.3)
        m.collide((b - a, hi - lo, 0.3), ((a + b) / 2, Y + (lo + hi) / 2, zf + 0.15))
    for a, b in ((65.2, 67.2), (71.0, 73.0)):
        m.box("glass", (b - a, 1.4, 0.02), ((a + b) / 2, Y + 1.7, zf + 0.18), bevel=0)
        m.collide((b - a, 1.4, 0.1), ((a + b) / 2, Y + 1.7, zf + 0.15))
        for q in (a + 0.03, (a + b) / 2, b - 0.03):
            m.box("paint_white", (0.06, 1.4, 0.1), (q, Y + 1.7, zf + 0.15), bevel=0)
        for y in (1.03, 2.37):
            m.box("paint_white", (b - a, 0.06, 0.12), ((a + b) / 2, Y + y, zf + 0.14), bevel=0)
        m.box("concrete", (b - a + 0.2, 0.08, 0.2), ((a + b) / 2, Y + 0.97, zf - 0.06))
        m.box("paint_white", (b - a - 0.1, 0.5, 0.008), ((a + b) / 2, Y + 1.32, zf + 0.165), bevel=0)  # frosted lower pane
    m.slab("sign_green", 63.0, 75.0, Y + 0.0, Y + 0.32, zf - 0.03, zf, bevel=0)
    # sign board with lamps over the door
    b = Mesh()
    b.box("sign_green", (4.2, 0.72, 0.1), bevel=0.02)
    t = Mesh().text("paint_white", "CLINIC", 0.4, (0, -0.2, 0.05), depth=0.03, track=0.12)
    b.merge(t)
    for x in (-1.3, 1.3):
        b.tube("black", [(x, 0.36, 0), (x, 0.62, 0.15), (x, 0.66, 0.42), (x, 0.56, 0.55)], 0.014, 5)
        b.box("steel_dark", (0.5, 0.07, 0.12), (x, 0.53, 0.55), rx(25))
        b.box("lamp_cool", (0.44, 0.015, 0.08), (x, 0.49, 0.54), rx(25), bevel=0)
    m.merge(b, (dx, Y + 2.85, zf - 0.08), N)
    p.light((dx, Y + 3.0, zf - 1.0), "#EAF4FF", 3.5, 6.5, far=70)
    # room
    m.slab("tile_white", x0, x1, Y - 0.3, Y, zf, z1, bevel=0, color=(0.72, 0.76, 0.74))
    m.collide((x1 - x0, 0.6, z1 - zf), ((x0 + x1) / 2, Y - 0.3, (zf + z1) / 2))
    tile(x0 - 0.2, x0, Y, top, z0, z1)
    tile(x1, x1 + 0.2, Y, top, z0, z1)
    tile(x0 - 0.2, x1 + 0.2, Y, top, z1, z1 + 0.2)
    m.slab("paint_white", x0, x1, top, top + 0.15, z0, z1, bevel=0)
    for c, sz in (((x0 - 0.8, 1.7, (zf + z1) / 2), (1.6, 3.4, 6.6)), ((x1 + 1.0, 1.7, (zf + z1) / 2), (2.0, 3.4, 6.6)),
                  (((x0 + x1) / 2, 1.7, z1 + 1.2), (12, 3.4, 2.4)), (((x0 + x1) / 2, 3.2, (z0 + z1) / 2), (8.8, 0.4, 6.4))):
        m.collide(sz, (c[0], Y + c[1], c[2]))
    for q in (x0 + 0.02, x1 - 0.02):
        m.box("sign_green", (0.03, 0.12, z1 - z0), (q, Y + 1.15, (z0 + z1) / 2), bevel=0)
    m.box("sign_green", (x1 - x0, 0.12, 0.03), ((x0 + x1) / 2, Y + 1.15, z1 - 0.02), bevel=0)
    for x in (66.7, 70.9):
        for z in (z0 + 1.6, z0 + 4.4):
            m.box("steel_dark", (0.36, 0.06, 1.3), (x, top - 0.03, z), bevel=0.01)
            m.box("lamp_cool", (0.28, 0.02, 1.2), (x, top - 0.065, z), bevel=0)
    p.light((67.2, top - 0.5, z0 + 3.0), "#EEF4FF", 2.4, 6.5, shadow=True, far=40)
    p.light((71.0, top - 0.5, z0 + 3.0), "#EEF4FF", 2.4, 6.5, far=40)
    p.probe(((x0 + x1) / 2, Y + 1.5, (z0 + z1) / 2), (x1 - x0, 3.0, z1 - z0), "#B9C2C0", 0.55)
    # delivery counter across the east part, clerk behind it
    cx, cz = 70.4, z0 + 4.3
    m.box("timber_pale", (4.6, 0.06, 0.8), (cx, Y + 1.0, cz), bevel=0.015)
    m.box("paint_white", (4.5, 0.97, 0.6), (cx, Y + 0.485, cz + 0.05), bevel=0.01)
    for i in range(5):
        m.box("paint_white", (0.84, 0.8, 0.02), (cx - 1.8 + 0.9 * i, Y + 0.5, cz - 0.26), bevel=0.01, color=0.9)
    m.box("sign_green", (4.5, 0.1, 0.02), (cx, Y + 0.05, cz - 0.27), bevel=0)
    m.collide((4.6, 1.03, 0.8), (cx, Y + 0.515, cz))
    m.box("steel_dark", (0.5, 0.36, 0.03), (cx + 0.2, Y + 1.3, cz + 0.02), rx(12) @ ry(0), bevel=0.01)
    m.box("screen_lit", (0.46, 0.32, 0.008), (cx + 0.2, Y + 1.3, cz + 0.002), rx(12), bevel=0, color=0.6)
    m.box("steel_dark", (0.14, 0.14, 0.12), (cx + 0.2, Y + 1.08, cz + 0.05))
    m.box("timber", (0.3, 0.02, 0.4), (cx - 0.8, Y + 1.04, cz - 0.1), ry(12), bevel=0)
    m.box("paint_white", (0.24, 0.006, 0.33), (cx - 0.8, Y + 1.054, cz - 0.1), ry(12), bevel=0)
    m.lathe("steel_bright", [(0, 0), (0.05, 0), (0.05, 0.02), (0.035, 0.05), (0, 0.06)], (cx - 1.5, Y + 1.03, cz - 0.15), seg=14)
    p.point("term_clinic", "terminal", (cx + 0.2, Y, cz - 0.95), 1.6, yaw=180.0, label="Deliveries")
    # where the crate goes: a painted square and a low steel plate
    dz = z0 + 2.0
    m.box("steel", (1.5, 0.03, 1.5), (71.6, Y + 0.015, dz), bevel=0.01)
    for a in (-1, 1):
        m.box("yellow", (1.7, 0.012, 0.08), (71.6, Y + 0.008, dz + a * 0.81), bevel=0)
        m.box("yellow", (0.08, 0.012, 1.7), (71.6 + a * 0.81, Y + 0.008, dz), bevel=0)
    m.text("sign_green", "DELIVERIES", 0.2, (71.6, Y + 1.75, z0 + 5.98), N, 0.02, track=0.05)
    p.volume("drop_clinic", "job", (71.6, Y + 0.9, dz), (1.8, 1.8, 1.8))
    p.spawn("npc_clinic", (cx, Y, cz + 1.0), 0.0)
    # cabinets behind the counter
    for i in range(4):
        x = 68.7 + 1.05 * i
        m.box("paint_white", (1.0, 0.7, 0.35), (x, Y + 2.35, z1 - 0.18), bevel=0.015)
        m.box("glass_dark" if i % 2 else "paint_white", (0.9, 0.6, 0.02), (x, Y + 2.35, z1 - 0.365), bevel=0.005)
        m.box("red", (0.12, 0.025, 0.03), (x + 0.3, Y + 2.1, z1 - 0.385), bevel=0)
        m.box("paint_white", (1.0, 0.85, 0.45), (x, Y + 0.43, z1 - 0.23), bevel=0.015)
        m.box("steel", (1.02, 0.03, 0.47), (x, Y + 0.87, z1 - 0.23), bevel=0)
    m.collide((4.3, 0.9, 0.47), (70.3, Y + 0.45, z1 - 0.23))
    g = np.random.default_rng(8)
    t = Mesh()
    V.goods(t, -2.0, 2.0, 0, 0, g, 0.25)
    m.merge(t, (70.3, Y + 0.885, z1 - 0.22), N)
    # beds along the west end, heads to the wall
    for i, z in enumerate((z0 + 1.5, z0 + 4.4)):
        bx = x0 + 1.15
        m.box("steel_dark", (1.9, 0.06, 0.06), (bx, Y + 0.45, z - 0.4), bevel=0)
        m.box("steel_dark", (1.9, 0.06, 0.06), (bx, Y + 0.45, z + 0.4), bevel=0)
        for a in (-0.92, 0.92):
            for c in (-0.4, 0.4):
                m.rod("steel_bright", (bx + a, Y, z + c), (bx + a, Y + (1.05 if a < 0 else 0.8), z + c), 0.02)
            m.rod("steel_bright", (bx + a, Y + (1.05 if a < 0 else 0.8), z - 0.4), (bx + a, Y + (1.05 if a < 0 else 0.8), z + 0.4), 0.02)
        m.box("cloth", (1.86, 0.16, 0.82), (bx, Y + 0.56, z), bevel=0.05, color="#D8D8D0")
        m.box("cloth", (0.42, 0.12, 0.6), (bx - 0.68, Y + 0.68, z), rz(6), bevel=0.05, color="#E8E6DE")
        fold = lambda u, v, z=z, bx=bx: (bx - 0.25 + 1.2 * u, Y + 0.655 + 0.012 * math.sin(17 * u + 5 * v) - max(0, abs(v - 0.5) - 0.42) * 2.6,
                                         z + (v - 0.5) * 0.98)
        m.sheet("cloth", fold, 14, 14, "#5E7C74" if i else "#6A7F92", both=False)
        m.collide((1.95, 0.7, 0.9), (bx, Y + 0.35, z))
        p.point(f"bed_clinic_{i + 1}", "bed", (bx + 0.3, Y, z + (0.85 if i == 0 else -0.85)), 1.5)
        # curtain on a rail beside each bed
        rz_ = z + (1.0 if i == 0 else -1.0)
        m.rod("steel_bright", (x0, Y + 2.2, rz_), (x0 + 2.5, Y + 2.2, rz_), 0.012, seg=6)
        cur = lambda u, v, r=rz_: (x0 + 0.08 + 0.9 * u, Y + 2.18 - 1.85 * v, r + 0.05 * math.sin(u * 32) * (0.6 + 0.4 * v))
        m.sheet("cloth", cur, 40, 3, "#C9D6CC", both=False)
        # monitor
        m.box("steel_dark", (0.05, 0.35, 0.45), (x0 + 0.08, Y + 1.6, z), bevel=0.01)
        m.box("screen_lit", (0.008, 0.29, 0.39), (x0 + 0.11, Y + 1.6, z), bevel=0, color=0.35)
    p.own_mesh("clinic", m)
    # sliding door, runs behind the wall to the east side of the opening
    d = Mesh()
    d.box("paint_white", (1.7, 2.38, 0.05), (0, 1.19, 0), bevel=0.012)
    d.box("glass_dark", (1.1, 0.9, 0.06), (0, 1.55, 0), bevel=0.01)
    d.box("sign_green", (1.7, 0.18, 0.055), (0, 0.75, 0), bevel=0)
    for s in (-1, 1):
        d.box("steel_bright", (0.04, 0.5, 0.05), (0.68, 1.1, s * 0.05), bevel=0.01)
    d.collide((1.7, 2.38, 0.08), (0, 1.19, 0))
    p.moving("door_clinic", "door", d, (dx, Y, zf + 0.36), (-1.65, 0, 0), 0.9, radius=2.0, use_at=(dx, Y, zf - 0.6))


def residents(p):
    p.resident((39.8, Y, -0.4, 4, -90), (62.0, Y, -0.6, 7, 0), (86.5, Y, -0.2, 9, 180), body="m", dye="#C9843F")
    p.resident((43.9, Y, -0.1, 3, -90), (72.0, Y, 0.3, 6, 180), body="m2", dye="#55624F")
    p.resident((80.0, Y, 0.5, 8, 0), (52.0, Y, 1.0, 15, 180), body="f", dye="#9AAE9C")
    p.resident((42.6, Y, -1.15, 25, 0), (48.6, Y, -0.6, 0, 0), (49.0, Y, 0.9, 10, 90), body="f2", dye="#B9A58C")
    p.resident((57.6, Y, -0.9, 60, -90), body="f", dye="#4B5560")
    p.resident((58.7, Y, -0.8, 60, 90), body="m", wear="dray", dye="#7F92A3")
    p.resident((76.6, Y, 0.9, 18, 180), (66.4, Y, 0.4, 0, 0), (54.6, Y, -0.8, 12, 0), body="m2", dye="#A9594A")
    p.resident((84.6, Y, -0.9, 20, 0), (69.0, Y, 0.9, 12, 180), body="f2", dye="#74604A")
    p.resident((70.2, Y, FACE + 5.75, 60, 0), body="f", dye="#DCE6E2")  # the clinic's clerk


def add(p):
    if V.KIT not in p.kits:
        p.kits.append(V.KIT)
    for f in (ground, houses, back_rows, shops, signs, overhead, props, clinic, residents):
        f(p)
    p.probe((62.0, 3.0, 0), (54.0, 7.0, 5.0), "#8C6F58", 0.42, interior=False)
    p.probe((47.0, 2.2, 0), (22.0, 6.0, 5.4), "#8C6F58", 0.42, interior=False)
    # sunlight thrown back down from the bright upper walls
    for x, y, e, reach in ((94.0, 9.0, 5.0, 17.0), (72.0, 15.0, 4.0, 15.0), (50.0, 14.0, 4.0, 15.0)):
        p.light((x, y, 0), "#FFD8AE", e, reach, far=160)
    p.view("oda", (41.0, 2.0, 1.5), (43.0, 2.3, -2.4), 80)
    for i, (x, z, yaw) in enumerate(((42.0, 0.9, -90), (46.5, -0.6, -80), (55.0, 0.3, 90), (63.5, -0.8, 100), (74.5, 0.6, -90), (85.0, 0.4, 90))):
        p.spawn(f"npc_street_{i + 1}", (x, Y, z), yaw)
    p.view("street", (37.3, 1.95, 0.1), (60, 2.9, 0.0), 70)
    p.view("clinic", (63.4, 1.9, -1.5), (70, 2.0, 2.6), 72)
    p.view("clinic_in", (69.3, 1.95, FACE + 0.95), (68.7, 1.2, FACE + 7), 85)
    p.view("street_back", (89.5, 2.9, 0.4), (60, 3.0, 0), 70)
    p.view("street_up", (52, 1.9, 0), (66, 12, 0), 75)
