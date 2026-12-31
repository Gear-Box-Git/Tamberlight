"""Vantry kit: bays, whole houses, shopfronts, signs, awnings and street props.

Pivots: bays and houses stand on y=0 with the street face at z=0 looking to +Z and go back to -Z.
Bays are 3 m wide and 3 m high. `va_house_*` are complete cheap houses for the middle distance.
Every builder is also a plain function drawing into a Mesh, so a street can merge many into one model.
"""
import math

import numpy as np

from ..kit.mesh import I3, SANS, SERIF, Mesh, catenary, rx, ry, rz
from ..kit.place import Kit

KIT = Kit("vantry_kit")
piece = KIT.piece
W, H = 3.0, 3.0
WALLS = ["plaster", "plaster_ochre", "plaster_red", "brick", "brick_dark"]
KINDS = ["blank", "window", "lit", "shutter", "closed", "balcony", "pair", "tall", "vent", "grille"]
FRUIT = ["#D9822B", "#E0A03A", "#B5442B", "#7E8F3A", "#D8B64A", "#A33A2A"]
GOODS = ["#B0653A", "#C9A25A", "#5F7F62", "#D9D2C0", "#8E3B2C", "#4F6A74", "#A98A62", "#6D7C4A"]


def quad(m, mat, a, b, c, d, n, color=1.0, uv0=(0, 0)):
    """Flat four-cornered face, a-b along the bottom. Texture runs in metres."""
    p = np.array([a, b, c, d], float)
    u = p[1] - p[0]
    lu = np.linalg.norm(u)
    u = u / max(lu, 1e-9)
    v = np.cross(n, u)
    uv = np.column_stack([(p - p[0]) @ u + uv0[0], -(p - p[0]) @ v - uv0[1]])
    return m.add(mat, p, np.tile(np.asarray(n, float), (4, 1)), uv, [(0, 1, 2), (0, 2, 3)], color)


def shutter(m, x, y, w, h, mat="green", color=1.0, z=0.03, turn=0.0):
    r = ry(turn)
    at = np.array([x, y, z])
    m.box(mat, (w, h, 0.03), at, r, bevel=0, color=np.asarray(color) * 0.55)
    for s in (-1, 1):
        m.box(mat, (0.06, h, 0.05), at + r @ np.array([s * (w / 2 - 0.03), 0, 0.01]), r, bevel=0, color=color)
        m.box(mat, (w, 0.06, 0.05), at + r @ np.array([0, s * (h / 2 - 0.03), 0.01]), r, bevel=0, color=color)
    for i in range(int(h / 0.15)):
        m.box(mat, (w - 0.1, 0.105, 0.012), at + r @ np.array([0, -h / 2 + 0.1 + i * 0.15, 0.022]), r @ rx(-32), color=color,
              skip="-x+x-y+y-z")


def bay(m, mat="plaster", kind="window", at=(0, 0, 0), rot=I3, color=1.0, trim="timber", paint="green", w=W, h=H, uv0=(0, 0), detail=2):
    """One bay of wall. detail 0 is a flat card for far away, 2 is for the street."""
    b = Mesh()
    F = (0, 0, 1)
    f = lambda x0, x1, y0, y1: x1 > x0 and y1 > y0 and quad(b, mat, (x0, y0, 0), (x1, y0, 0), (x1, y1, 0), (x0, y1, 0), F, color,
                                                           (uv0[0] + x0, uv0[1] + y0))
    holes = {"window": [(0, 1.0, 0.95, 1.4)], "lit": [(0, 1.0, 0.95, 1.4)], "shutter": [(0, 0.95, 0.85, 1.6)],
             "closed": [(0, 0.95, 0.85, 1.6)], "balcony": [(0, 1.1, 0.12, 2.2)], "pair": [(-0.65, 0.7, 1.0, 1.3), (0.65, 0.7, 1.0, 1.3)],
             "tall": [(0, 0.7, 0.6, 2.0)], "vent": [(0.5, 0.5, 1.9, 0.5)], "grille": [(0, 1.3, 1.0, 1.2)], "blank": []}[kind]
    x = -w / 2
    for cx, ww, y, hh in holes:
        x0, x1 = cx - ww / 2, cx + ww / 2
        f(x, x0, 0, h), f(x0, x1, 0, y), f(x0, x1, y + hh, h)
        x = x1
        d = 0.05 if detail == 0 else 0.2
        dk = np.asarray(color) * 0.7
        if detail:
            quad(b, mat, (x0, y, 0), (x0, y, -d), (x0, y + hh, -d), (x0, y + hh, 0), (1, 0, 0), dk)
            quad(b, mat, (x1, y, -d), (x1, y, 0), (x1, y + hh, 0), (x1, y + hh, -d), (-1, 0, 0), dk)
            quad(b, mat, (x0, y + hh, -d), (x1, y + hh, -d), (x1, y + hh, 0), (x0, y + hh, 0), (0, -1, 0), dk * 0.7)
            quad(b, mat, (x0, y, 0), (x1, y, 0), (x1, y, -d), (x0, y, -d), (0, 1, 0), dk)
        glass = "window_warm" if kind == "lit" else "glass_dark"
        quad(b, glass, (x0, y, -d), (x1, y, -d), (x1, y + hh, -d), (x0, y + hh, -d), F)
        if detail < 2:
            continue
        for s in (-1, 1):
            b.box(trim, (0.07, hh, 0.07), (cx + s * (ww / 2 - 0.035), y + hh / 2, -d + 0.03), bevel=0)
        for yy in (y + 0.035, y + hh - 0.035, y + hh * 0.62):
            b.box(trim, (ww, 0.06, 0.06), (cx, yy, -d + 0.03), bevel=0)
        b.box(trim, (0.05, hh, 0.05), (cx, y + hh / 2, -d + 0.03), bevel=0)
        if kind != "balcony" and kind != "vent":
            b.box(trim, (ww + 0.3, 0.08, 0.24), (cx, y - 0.04, 0.05), bevel=0.012)
            b.box(trim, (ww + 0.26, 0.12, 0.08), (cx, y + hh + 0.06, 0.02), bevel=0.01)
        if kind == "shutter":
            shutter(b, x0 - 0.27, y + hh / 2, 0.5, hh, paint)
            shutter(b, x1 + 0.27, y + hh / 2, 0.5, hh, paint)
        if kind == "closed":
            for s in (-1, 1):
                shutter(b, cx + s * ww / 4, y + hh / 2, ww / 2 - 0.02, hh, paint, z=-0.06)
        if kind == "balcony":
            b.box("concrete", (1.9, 0.12, 0.8), (0, 0.0, 0.4), bevel=0.01, color=0.8)
            for i in range(13):
                b.rod("black", (-0.9 + 0.15 * i, 0.05, 0.75), (-0.9 + 0.15 * i, 1.0, 0.75), 0.011, seg=4)
            b.box("black", (1.86, 0.04, 0.04), (0, 1.0, 0.75), bevel=0)
            for s in (-0.91, 0.91):
                b.box("black", (0.04, 0.04, 0.75), (s, 1.0, 0.38), bevel=0)
                b.box("black", (0.03, 1.0, 0.03), (s, 0.5, 0.75), bevel=0)
        if kind == "grille":
            for i in range(9):
                b.rod("black", (cx - 0.6 + 0.15 * i, y, 0.04), (cx - 0.6 + 0.15 * i, y + hh, 0.04), 0.012, seg=4)
            for yy in (y + 0.1, y + hh - 0.1):
                b.box("black", (ww + 0.1, 0.03, 0.03), (cx, yy, 0.04), bevel=0)
    f(x, w / 2, 0, h)
    if w == W and h == H:
        m.merge(b, at, rot)
    else:
        m.merge(b, at, rot)
    return m


def ac_box(m, at=(0, 0, 0), rot=I3):
    """Cooling box on the wall, back at z=0."""
    b = Mesh()
    b.box("white", (0.8, 0.55, 0.32), (0, 0, 0.2), bevel=0.03, color=0.72)
    b.cyl("black", 0.2, 0.02, (-0.12, 0, 0.36), rx(90), seg=14)
    for i in range(5):
        b.box("wall_panel_dark", (0.42, 0.012, 0.01), (-0.12, -0.16 + 0.08 * i, 0.385), bevel=0)
    for s in (-0.3, 0.3):
        b.beam("black", (s, -0.3, 0), (s, -0.3, 0.34), 0.03)
    b.tube("black", [(0.3, -0.2, 0.05), (0.34, -0.5, 0.04), (0.34, -1.2, 0.04)], 0.018, 5)
    return m.merge(b, at, rot)


def pots(m, at, rot, rng, n=3):
    """Row of plant pots on a sill or step."""
    b = Mesh()
    for i in range(n):
        x, s = (i - (n - 1) / 2) * 0.32, 0.8 + 0.4 * rng.random()
        plant(b, (x, 0, 0), s, rng)
    return m.merge(b, at, rot)


def plant(m, at, s, rng, pot="clay"):
    at = np.asarray(at, float)
    m.lathe(pot, [(0, 0), (0.08 * s, 0), (0.12 * s, 0.2 * s), (0.135 * s, 0.2 * s), (0.135 * s, 0.24 * s), (0.1 * s, 0.24 * s), (0, 0.21 * s)],
            at, seg=10, color="#C07A55")
    P, N, U, I = [], [], [], []
    for i in range(22):
        a, e, L = rng.random() * 6.28, 0.3 + rng.random() * 1.1, (0.18 + 0.2 * rng.random()) * s
        d = np.array([math.cos(a) * math.cos(e), math.sin(e), math.sin(a) * math.cos(e)])
        sd = np.array([-math.sin(a), 0, math.cos(a)]) * 0.045 * s
        o = at + [0, 0.22 * s, 0]
        k = len(P)
        P += [o, o + d * L * 0.6 + sd, o + d * L + [0, -0.03, 0], o + d * L * 0.6 - sd]
        nn = np.cross(d, sd)
        nn /= np.linalg.norm(nn)
        nn = nn if nn[1] > 0 else -nn
        N += [nn] * 4
        U += [(0, 0), (1, 0), (1, 1), (0, 1)]
        I += [(k, k + 1, k + 2), (k, k + 2, k + 3)]
    m.add("foliage", P, N, U, I, 0.6 + 0.5 * rng.random())


def house(m, nx=3, nz=2, floors=4, mat="plaster", seed=0, color=1.0, detail=1, y0=0.0, found=4.0, sides="fblr", lit=0.14,
          paint="green", roof=True, kinds=None, at=(0, 0, 0), rot=I3):
    """Whole house: front at z=0, nx bays wide, nz bays deep. detail 0 or 1 for far, 2 for the street."""
    g = np.random.default_rng(seed)
    b = Mesh()
    w, d, h = nx * W, nz * W, floors * H
    kinds = kinds or ["window", "shutter", "closed", "pair", "tall", "blank", "balcony"]
    c = np.asarray(color, float)
    for s in sides:
        n = nx if s in "fb" else nz
        r = {"f": 0, "b": 180, "r": 90, "l": -90}[s]
        base = {"f": (0, 0, 0), "b": (0, 0, -d), "r": (w / 2, 0, -d / 2), "l": (-w / 2, 0, -d / 2)}[s]
        col = [kinds[g.integers(len(kinds))] for _ in range(n)]
        for i in range(n):
            for j in range(floors):
                k = col[i] if g.random() < 0.6 else kinds[g.integers(len(kinds))]
                if s in "lr" and g.random() < 0.35:
                    k = "blank"
                if g.random() < lit and k not in ("blank", "closed"):
                    k = "lit"
                p = np.asarray(base) + ry(r) @ np.array([-n * W / 2 + W * (i + 0.5), 0, 0]) + [0, y0 + j * H, 0]
                bay(b, mat, k, p, ry(r), c * (0.95 + 0.08 * g.random()), paint=paint, uv0=(i * W + r, j * H), detail=detail)
                if detail == 2 and g.random() < 0.16:
                    ac_box(b, p + ry(r) @ np.array([1.05, 0.75, 0]), ry(r))
                if detail == 2 and k in ("window", "lit") and g.random() < 0.3:
                    pots(b, p + ry(r) @ np.array([0, 0.95, 0.09]), ry(r), g, 2)
        if detail == 2:
            for j in range(1, floors):
                if g.random() < 0.5:
                    b.box("concrete", (n * W + 0.08, 0.12, 0.1), np.asarray(base) + ry(r) @ np.array([0, 0, 0.03]) + [0, y0 + j * H, 0], ry(r),
                          bevel=0.015, color=0.72 * c)
    if found:
        b.box(mat, (w, found, d), (0, y0 - found / 2, -d / 2), color=c * 0.6, skip="+y-y")
    if roof:
        t = y0 + h
        b.box("concrete", (w, 0.1, d), (0, t + 0.05, -d / 2), color=0.8, skip="-y")
        for sx, sz, x, z in ((w + 0.3, 0.3, 0, 0), (w + 0.3, 0.3, 0, -d), (0.3, d, -w / 2, -d / 2), (0.3, d, w / 2, -d / 2)):
            b.box(mat, (sx, 0.8, sz), (x, t + 0.35, z), bevel=0.02 if detail == 2 else 0, color=c * 0.9)
            if detail:
                b.box("concrete", (sx + 0.1, 0.1, sz + 0.1), (x, t + 0.8, z), bevel=0, color=0.75)
        if g.random() < 0.6:
            b.box(mat, (2.6, 2.3, 2.6), (w * (g.random() - 0.5) * 0.4, t + 1.15, -d * 0.6), color=c * 0.95, skip="-y")
        if g.random() < 0.7:
            x = w * (g.random() - 0.5) * 0.6
            b.cyl("clay" if g.random() < 0.5 else "blue_grey", 0.75, 1.5, (x, t + 0.7, -d * 0.35), seg=12)
            for q in range(3):
                a = q * 2.1
                b.beam("rust", (x + 0.5 * math.cos(a), t, -d * 0.35 + 0.5 * math.sin(a)), (x + 0.5 * math.cos(a), t + 0.7, -d * 0.35 + 0.5 * math.sin(a)), 0.08)
        if detail and g.random() < 0.6:
            x = w * (g.random() - 0.5) * 0.7
            b.rod("steel_dark", (x, t, -1), (x, t + 3.2, -1), 0.03, seg=5)
            for y in (2.3, 2.7, 3.1):
                b.rod("steel_dark", (x - 0.5, t + y, -1), (x + 0.5, t + y, -1), 0.015, seg=4)
    b.collide((w, h + found + 0.8, d), (0, y0 + (h + 0.8 - found) / 2, -d / 2))
    return m.merge(b, at, rot)


for _m in WALLS:
    for _k in KINDS:
        bay(KIT.add(f"va_bay_{_m}_{_k}", Mesh(), 400), _m, _k, detail=1)
_g = np.random.default_rng(7)
for _i in range(10):
    house(KIT.add(f"va_house_{'abcdefghij'[_i]}", Mesh()), nx=2 + _i % 3, nz=2 + (_i // 2) % 2, floors=3 + (_i * 2) % 6, mat=WALLS[_i % 5],
          seed=100 + _i, detail=0 if _i > 4 else 1, lit=0.12)


# ---------------------------------------------------------------- shops
def bulb(m, at, drop=0.8, shade=True):
    """Bare bulb under a tin shade; `at` is the ceiling point."""
    x, y, z = at
    m.rod("black", (x, y - drop, z), (x, y, z), 0.008, seg=4)
    y -= drop
    if shade:
        m.lathe("steel_dark", [(0.17, -0.06), (0.12, 0.03), (0.04, 0.08), (0.03, 0.12)], at=(x, y, z), seg=14)
        m.lathe("white", [(0.02, 0.07), (0.11, 0.02), (0.165, -0.06)][::-1], at=(x, y, z), seg=14)
    m.sphere("lamp_warm", 0.05, (x, y - 0.05, z), seg=8, rings=6)


def goods(m, x0, x1, y, z, rng, deep=0.26):
    """Fill a shelf from x0 to x1 with boxes, jars and tins."""
    x = x0
    while x < x1 - 0.12:
        w = 0.12 + 0.2 * rng.random()
        c = GOODS[rng.integers(len(GOODS))]
        if x + w > x1:
            break
        u = rng.random()
        if u < 0.55:
            hh = 0.12 + 0.2 * rng.random()
            m.box("white", (w, hh, deep * (0.6 + 0.4 * rng.random())), (x + w / 2, y + hh / 2, z), ry(8 * (rng.random() - 0.5)), bevel=0.008, color=c)
        elif u < 0.88:
            r = min(w / 2, 0.09)
            m.lathe("clay" if u < 0.7 else "tile_white", [(0, 0), (r * 0.7, 0), (r, r), (r * 0.9, r * 2), (r * 0.45, r * 2.5), (r * 0.5, r * 2.9), (0, r * 2.9)],
                    (x + w / 2, y, z), seg=8, color=c)
        x += w + 0.015 + 0.05 * rng.random()


def shelves(m, w, at, rng, n=4, h=2.3, rot=I3):
    b = Mesh()
    for s in (-1, 1):
        for z in (-0.16, 0.16):
            b.box("timber_dark", (0.05, h, 0.05), (s * w / 2, h / 2, z), bevel=0)
    for i in range(n):
        y = 0.25 + i * (h - 0.35) / (n - 0.4)
        b.box("timber", (w, 0.035, 0.38), (0, y, 0), bevel=0)
        goods(b, -w / 2 + 0.05, w / 2 - 0.05, y + 0.018, 0, rng)
    return m.merge(b, at, rot)


def heap(m, at, r, n, rng, colors, size=0.045, deep=2):
    """Pile of round fruit inside radius r (a number, or half sizes x, z)."""
    rr = np.broadcast_to(np.asarray(r, float), 2)
    for k in range(deep):
        for _ in range(int(n * (1 - k / (deep + 0.5)))):
            q = (rng.random(2) * 2 - 1) * (1 - 0.35 * k)
            if np.isscalar(r) and q @ q > 1:
                q /= np.linalg.norm(q)
            s = size * (0.85 + 0.3 * rng.random())
            m.sphere("skin_fruit", s, (at[0] + q[0] * rr[0], at[1] + s * 0.8 + k * size * 1.3, at[2] + q[1] * rr[1]), seg=7, rings=4,
                     squash=0.93, color=colors[rng.integers(len(colors))])


def bowl(m, at, r, rng, colors):
    m.lathe("timber_dark", [(0, 0), (r * 0.6, 0), (r, 0.09), (r * 0.94, 0.09), (r * 0.55, 0.03), (0, 0.03)], at, seg=14)
    heap(m, (at[0], at[1] + 0.04, at[2]), r * 0.72, 9, rng, colors, 0.045, 2)


def crate_fruit(m, at, rot, rng, colors, w=0.8, d=0.5, h=0.26, size=0.05):
    b = Mesh()
    for y in (0.06, 0.16, 0.26):
        if y > h:
            break
        for s in (-1, 1):
            b.box("timber_pale", (w, 0.08, 0.015), (0, y - 0.01, s * d / 2), bevel=0, color=0.85 + 0.2 * rng.random())
            b.box("timber_pale", (0.015, 0.08, d), (s * w / 2, y - 0.01, 0), bevel=0, color=0.85 + 0.2 * rng.random())
    b.box("timber_pale", (w, 0.015, d), (0, 0.01, 0), bevel=0)
    heap(b, (0, h - 0.1, 0), (w / 2 - 0.06, d / 2 - 0.06), int(w * d * 50), rng, colors, size, 2)
    return m.merge(b, at, rot)


def jar(m, at, s=1.0, color=1.0):
    m.lathe("clay", [(0, 0), (0.2 * s, 0), (0.36 * s, 0.22 * s), (0.38 * s, 0.42 * s), (0.26 * s, 0.66 * s), (0.16 * s, 0.72 * s), (0.2 * s, 0.8 * s),
                     (0.15 * s, 0.8 * s), (0.12 * s, 0.7 * s), (0, 0.69 * s)], at, seg=18, color=color, crease=60)


def awning(m, w, depth, at, rot=I3, c1="#A8392B", c2="#DDD2BE", drop=0.55, n=None, rng=None):
    """Striped cloth roof hung from the wall, sagging, with a wavy front edge and iron poles."""
    b = Mesh()
    n = n or max(4, round(w / 0.32))
    s = w / n
    ph = 0.0 if rng is None else rng.random() * 6
    for i in range(n):
        x0 = -w / 2 + i * s

        def top(u, v, x0=x0):
            x = x0 + u * s
            sag = 0.05 * math.sin(math.pi * v) + 0.03 * v * math.sin(x * 4 + ph)
            return (x, -drop * v - sag, depth * v)

        def lip(u, v, x0=x0):
            x = x0 + u * s
            y = -drop - 0.03 * math.sin(x * 4 + ph)
            return (x, y - v * (0.17 + 0.05 * math.sin(math.pi * u)), depth + 0.02 * v + 0.02 * math.sin(x * 9 + ph) * v)

        c = c1 if i % 2 else c2
        b.sheet("cloth", top, 2, 4, c, both=False)
        b.sheet("cloth", lip, 3, 1, c, both=False)
    b.rod("black", (-w / 2, -drop - 0.03, depth), (w / 2, -drop - 0.03, depth), 0.015, seg=6)
    for q in (-1, 1):
        b.rod("black", (q * w / 2, -drop - 0.55, 0), (q * w / 2, -drop - 0.03, depth), 0.013, seg=5)
    return m.merge(b, at, rot)


def fascia(m, text, w, at, rot=I3, mat="red", ink="#E9DFCB", h=0.75, font=SERIF, tilt=0.0):
    """Shop name board over an opening; `at` is its middle on the wall."""
    b = Mesh()
    b.box(mat, (w, h, 0.09), (0, 0, 0.05), bevel=0.015)
    for y in (-1, 1):
        b.box("timber_dark", (w + 0.06, 0.06, 0.14), (0, y * h / 2, 0.06), bevel=0.01)
    size = h * 0.44
    t = Mesh().text("paint_white", text, size, font=font, depth=0.025, track=0.06)
    lo, hi = t.bounds()
    k = min(1.0, (w - 0.3) / (hi[0] - lo[0]))
    t = Mesh().text("paint_white", text, size * k, (0, -size * k / 2, 0.095), font=font, depth=0.025, track=0.06, color=ink)
    b.merge(t)
    return m.merge(b, at, rot @ rx(tilt))


def hang_sign(m, text, w, h, at, rot=I3, mat="blue_grey", ink="#E4D9C2", font=SERIF, size=None):
    """Board hung out from a wall on an iron bracket. `at` is the wall point, the board reaches to +Z and reads from both ends."""
    b = Mesh()
    z = 0.22 + w / 2
    b.box(mat, (0.05, h, w), (0, -h / 2 - 0.12, z), bevel=0.01)
    b.box("black", (0.03, 0.03, w + 0.4), (0, 0, (w + 0.4) / 2), bevel=0)
    b.beam("black", (0, 0.35, 0), (0, 0, w * 0.7), 0.018)
    for q in (z - w * 0.35, z + w * 0.35):
        b.rod("black", (0, -0.13, q), (0, 0, q), 0.008, seg=4)
    s = size or h * 0.3
    t = Mesh().text("paint_white", text, s, font=font, depth=0.02, track=0.05)
    lo, hi = t.bounds()
    s *= min(1.0, (w - 0.14) / (hi[0] - lo[0]))
    for f in (90, -90):
        r = ry(f)
        b.text("paint_white", text, s, np.array([0, -h / 2 - 0.12 - s / 2, z]) + r @ np.array([0, 0, 0.025]), r, 0.014, font, color=ink, track=0.05)
    return m.merge(b, at, rot)


def shopfront(m, w, name, seed, at=(0, 0, 0), rot=I3, h=3.4, depth=2.6, counter="red", board="red", stripes=("#A8392B", "#DDD2BE"), wall="plaster",
              wcolor=1.0, stock="food", cloth=True):
    """Open shop: counter at the front, stocked shelves behind, bulbs, awning and name board. Returns world-less lamp points."""
    g = np.random.default_rng(seed)
    b = Mesh()
    oh = 2.65
    c = np.asarray(wcolor, float)
    # shell
    quad(b, wall, (-w / 2, 0, -depth), (w / 2, 0, -depth), (w / 2, oh, -depth), (-w / 2, oh, -depth), (0, 0, 1), c * 0.9)
    quad(b, wall, (-w / 2, 0, 0), (-w / 2, 0, -depth), (-w / 2, oh, -depth), (-w / 2, oh, 0), (1, 0, 0), c * 0.85)
    quad(b, wall, (w / 2, 0, -depth), (w / 2, 0, 0), (w / 2, oh, 0), (w / 2, oh, -depth), (-1, 0, 0), c * 0.85)
    quad(b, "timber", (-w / 2, oh, -depth), (w / 2, oh, -depth), (w / 2, oh, 0), (-w / 2, oh, 0), (0, -1, 0), 0.8)
    quad(b, "timber_dark", (-w / 2, 0.01, 0), (w / 2, 0.01, 0), (w / 2, 0.01, -depth), (-w / 2, 0.01, -depth), (0, 1, 0))
    b.box(wall, (w, h - oh, 0.12), (0, (h + oh) / 2, -0.06), color=c, skip="-x+x")
    for s in (-1, 1):
        b.box("timber_dark", (0.16, oh, 0.2), (s * (w / 2 - 0.08), oh / 2, -0.02), bevel=0.015)
    b.box("timber_dark", (w, 0.14, 0.2), (0, oh - 0.07, -0.02), bevel=0.015)
    # counter with boarded front
    cw = w - 0.34
    b.box("timber_pale", (cw + 0.06, 0.06, 0.78), (0, 0.98, -0.2), bevel=0.012)
    n = max(4, round(cw / 0.3))
    for i in range(n):
        b.box(counter, (cw / n - 0.012, 0.94, 0.04), (-cw / 2 + cw / n * (i + 0.5), 0.47, 0.1), bevel=0.006, color=0.85 + 0.2 * g.random())
    b.box("timber_dark", (cw, 0.94, 0.5), (0, 0.47, -0.2), skip="-y+y+z")
    # stock
    sn = max(1, round(cw / 2.2))
    for i in range(sn):
        sw = cw / sn - 0.12
        shelves(b, sw, (-cw / 2 + cw / sn * (i + 0.5), 0, -depth + 0.24), g)
    for s in (-1, 1):
        shelves(b, depth - 0.85, (s * (w / 2 - 0.24), 0, -depth / 2 - 0.36), g, rot=ry(-90 * s))
    if stock == "food":
        x = -cw / 2 + 0.28
        while x < cw / 2 - 0.25:
            bowl(b, (x, 1.01, -0.12 + 0.1 * (g.random() - 0.5)), 0.17 + 0.05 * g.random(), g, [FRUIT[g.integers(6)], FRUIT[g.integers(6)]])
            x += 0.45 + 0.35 * g.random()
        for i in range(max(2, int(w / 1.5))):  # strings of peppers or onions
            x = -cw / 2 + cw * (i + 0.3 + 0.4 * g.random()) / max(2, int(w / 1.5))
            b.rod("black", (x, 1.95, -0.45), (x, oh, -0.45), 0.005, seg=3)
            for k in range(9):
                a = k * 2.4
                b.sphere("skin_fruit", 0.036, (x + 0.03 * math.cos(a), 2.2 - k * 0.045, -0.45 + 0.03 * math.sin(a)), seg=6, rings=4, squash=1.3, color="#8E2F1E")
    elif stock == "tools":
        for i in range(int(cw / 0.35)):
            x = -cw / 2 + 0.2 + 0.35 * i
            goods(b, x, x + 0.3, 1.01, -0.2, g, 0.3)
            L = 0.35 + 0.3 * g.random()
            b.rod("steel", (x, 2.5 - L, -0.4), (x, 2.5, -0.4), 0.012, seg=5)
            b.box("steel_dark", (0.11, 0.05, 0.03), (x, 2.5 - L, -0.4), bevel=0.006)
    else:
        goods(b, -cw / 2 + 0.1, cw / 2 - 0.1, 1.01, -0.2, g, 0.36)
    lamps = []
    for i in range(max(2, round(w / 1.6))):
        x = -cw / 2 + cw * (i + 0.5) / max(2, round(w / 1.6))
        bulb(b, (x, oh, -0.75 + 0.3 * (g.random() - 0.5)), 0.42 + 0.25 * g.random())
        lamps.append((x, oh - 0.75, -0.7))
    if name:
        fascia(b, name, w - 0.1, (0, h - 0.36, 0.02), mat=board)
    if cloth:
        awning(b, w - 0.15, 1.15, (0, h - 0.78, 0.12), c1=stripes[0], c2=stripes[1], rng=g, drop=0.35)
    b.collide((w, h, depth + 0.16), (0, h / 2, -depth / 2 + 0.08))
    m.merge(b, at, rot)
    return [rot @ np.array(q) + np.asarray(at, float) for q in lamps]


def shut_front(m, w, seed, at=(0, 0, 0), rot=I3, h=3.4, mat="plaster", color=1.0, paint="green"):
    """Closed ground floor: panelled door, barred window, meter box, step."""
    g = np.random.default_rng(seed)
    b = Mesh()
    c = np.asarray(color, float)
    dx = -w / 2 + 0.95
    quad(b, mat, (-w / 2, 0, 0), (dx - 0.55, 0, 0), (dx - 0.55, h, 0), (-w / 2, h, 0), (0, 0, 1), c)
    quad(b, mat, (dx - 0.55, 2.3, 0), (dx + 0.55, 2.3, 0), (dx + 0.55, h, 0), (dx - 0.55, h, 0), (0, 0, 1), c, (0.6, 2.3))
    rest = w - 1.5
    bay(b, mat, "grille", (dx + 0.55 + rest / 2, 0, 0), color=c, w=rest, h=h, uv0=(1.5, 0))
    b.box(paint, (1.0, 2.25, 0.05), (dx, 1.13, -0.12), bevel=0.01, color=0.7)
    for y, hh in ((0.45, 0.6), (1.2, 0.6), (1.9, 0.5)):
        for s in (-0.23, 0.23):
            b.box(paint, (0.36, hh, 0.04), (dx + s, y, -0.09), bevel=0.015, color=0.85)
    for s in (-0.55, 0.55):
        b.box("timber_dark", (0.12, 2.3, 0.2), (dx + s, 1.15, -0.02), bevel=0.012)
    b.box("timber_dark", (1.22, 0.14, 0.2), (dx, 2.33, -0.02), bevel=0.012)
    b.sphere("steel_bright", 0.03, (dx + 0.4, 1.05, -0.06), seg=8, rings=6)
    b.box("flagstone", (1.4, 0.16, 0.4), (dx, 0.08, 0.2), bevel=0.02)
    b.box("sign_green", (0.32, 0.45, 0.16), (dx + 0.95, 1.45, 0.08), bevel=0.015)
    b.rod("steel_dark", (dx + 0.95, 1.65, 0.05), (dx + 0.95, h, 0.05), 0.02, seg=6)
    b.collide((w, h, 0.4), (0, h / 2, -0.2))
    return m.merge(b, at, rot)


def fruit_cart(m, at=(0, 0, 0), rot=I3, seed=3):
    """Barrow with spoked wheels, striped arched roof and a tray of fruit. 2 x 1.1 m."""
    g = np.random.default_rng(seed)
    b = Mesh()
    b.box("red", (2.0, 0.07, 1.05), (0, 0.8, 0), bevel=0.01)
    for s in (-1, 1):
        b.box("red", (2.0, 0.24, 0.05), (0, 0.92, s * 0.53), bevel=0.01)
        b.box("red", (0.05, 0.24, 1.05), (s * 1.0, 0.92, 0), bevel=0.01)
    heap(b, (0, 0.86, 0), (0.9, 0.45), 75, g, FRUIT, 0.052, 3)
    for s in (-1, 1):
        for x in (-0.62,):
            c = np.array([x, 0.42, s * 0.6])
            b.lathe("black", [(0.385, -0.025), (0.42, -0.02), (0.42, 0.02), (0.385, 0.025), (0.385, -0.025)], c, rx(90), 24)
            b.cyl("steel_dark", 0.05, 0.1, c - [0, 0, 0.05], rx(90), 10)
            for k in range(12):
                a = k * math.pi / 6
                b.rod("steel_dark", c, c + [0.39 * math.cos(a), 0.39 * math.sin(a), 0], 0.007, seg=4)
        b.box("timber_dark", (0.07, 0.78, 0.07), (0.8, 0.39, s * 0.42), bevel=0)
        b.beam("timber", (0.9, 0.84, s * 0.4), (1.75, 0.86, s * 0.4), 0.05)
        for x in (-0.95, 0.95):
            b.rod("black", (x, 0.8, s * 0.5), (x, 2.0, s * 0.5), 0.014, seg=5)
    n = 9
    for i in range(n):
        f = lambda u, v, i=i: (-1.15 + 2.3 * (i + u) / n, 1.95 + 0.42 * math.sin(math.pi * v) + 0.015 * math.sin(9 * (i + u)), -0.72 + 1.44 * v)
        b.sheet("cloth", f, 1, 8, "#A8392B" if i % 2 else "#DDD2BE", both=False)
        for s in (0, 1):
            q = lambda u, v, i=i, s=s: (-1.15 + 2.3 * (i + u) / n, 1.95 - v * (0.13 + 0.05 * math.sin(math.pi * u)), -0.72 + 1.44 * s)
            b.sheet("cloth", q, 3, 1, "#A8392B" if i % 2 else "#DDD2BE", both=False)
    bulb(b, (0.4, 2.3, 0), 0.3)
    b.collide((2.2, 1.1, 1.2), (0, 0.55, 0))
    return m.merge(b, at, rot)


def cloth_line(m, a, c, rng, sag=0.35, colors=None, big=False):
    """Washing or bunting on a line from a to c."""
    path = catenary(a, c, sag, 16)
    m.tube("black", path, 0.007, 3, caps=False)
    colors = colors or ["#A33A2C", "#D9CFBC", "#B98A3C", "#3F6B58", "#8C5A4A", "#7A8790", "#C9B79A"]
    L = np.linalg.norm(path[-1] - path[0])
    d = (path[-1] - path[0]) / L
    x = 0.35
    while x < L - 0.6:
        w, h = (0.55 + 0.35 * rng.random(), 0.8 + 0.6 * rng.random()) if big else (0.3 + 0.35 * rng.random(), 0.45 + 0.5 * rng.random())
        t0, t1 = x / L, (x + w) / L
        if x + w > L - 0.3:
            break
        P = lambda t: np.array([np.interp(t, np.linspace(0, 1, 17), path[:, k]) for k in range(3)])
        side = np.cross(d, [0, 1, 0])
        ph, am = rng.random() * 6, 0.03 + 0.05 * rng.random()
        f = lambda u, v: P(t0 + (t1 - t0) * u) + np.array([0, -v * h, 0]) + side * am * v * math.sin(5 * u + ph + 2 * v)
        m.sheet("cloth", f, 5, 4, colors[rng.integers(len(colors))], both=False)
        x += w + 0.06 + 0.12 * rng.random()


def wall_lamp(m, at, rot=I3):
    """Tin lamp on a curved arm. The light hangs at (0, -0.12, 0.9)."""
    b = Mesh()
    t = np.linspace(0, 1, 9)
    b.tube("black", np.column_stack([0 * t, 0.35 * np.sin(math.pi * t * 0.8) - 0.2 * t, 0.9 * t]), 0.016, 5)
    b.lathe("sign_green", [(0.24, -0.1), (0.2, -0.04), (0.06, 0.03), (0.05, 0.1)], at=(0, 0, 0.9), seg=18)
    b.lathe("white", [(0.23, -0.1), (0.18, -0.045), (0.02, 0.0)], at=(0, 0, 0.9), seg=18)
    b.sphere("lamp_warm", 0.07, (0, -0.07, 0.9), seg=10, rings=6)
    b.box("black", (0.12, 0.2, 0.04), (0, 0, 0.02), bevel=0.005)
    return m.merge(b, at, rot)


def pipe(m, path, r=0.11, mat="steel", collars=2.2):
    p = np.asarray(path, float)
    m.tube(mat, p, r, 10)
    for a, c in zip(p[:-1], p[1:]):
        L = np.linalg.norm(c - a)
        for k in range(1, int(L / collars) + 1):
            q = a + (c - a) * k * collars / L
            e = (c - a) / L * 0.05
            m.rod("steel_dark" if mat != "rust" else "rust", q - e, q + e, r * 1.3, seg=10, caps=True)


# kit pieces of the props, for anyone else dressing Vantry
fruit_cart(KIT.add("va_fruit_cart", Mesh(), 120))
jar(KIT.add("va_jar", Mesh(), 80), (0, 0, 0))
ac_box(KIT.add("va_ac", Mesh(), 90))
plant(KIT.add("va_plant", Mesh(), 60), (0, 0, 0), 1.4, np.random.default_rng(4))
crate_fruit(KIT.add("va_fruit_crate", Mesh(), 80), (0, 0, 0), I3, np.random.default_rng(5), FRUIT[:3])
wall_lamp(KIT.add("va_wall_lamp", Mesh(), 160), (0, 0, 0))
for _i, (_a, _b) in enumerate((("#A8392B", "#DDD2BE"), ("#3F6B58", "#DDD2BE"), ("#B5762F", "#D8C7A4"))):
    awning(KIT.add(f"va_awning_{'abc'[_i]}", Mesh(), 200), 3.0, 1.3, (0, 0, 0), c1=_a, c2=_b)
for _i in range(3):
    shopfront(KIT.add(f"va_shop_{'abc'[_i]}", Mesh(), 250), 3.0 + _i, "", 40 + _i, stripes=[("#A8392B", "#DDD2BE"), ("#3F6B58", "#DDD2BE"), ("#B5762F", "#D8C7A4")][_i])


@piece(far=60)
def va_bench(m):
    m.box("timber", (1.6, 0.06, 0.38), (0, 0.44, 0), bevel=0.012)
    for x in (-0.62, 0.62):
        m.box("flagstone", (0.18, 0.41, 0.34), (x, 0.205, 0), bevel=0.02)
    m.collide((1.6, 0.47, 0.38), (0, 0.235, 0))
