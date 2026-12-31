"""Burrow, the home rock of Burrow & Daughters. Not switched on: nothing in the game loads this place yet.

Ships fly into Shaft One through its ringed mouth and land on a deck inside. Behind the deck, two airlocks
lead to the kitchen, family rooms, stores, the old pump room and a working mine face.

Frame: origin on the deck of Shaft One. The mouth is at -Z, the rock and the rooms are at +Z.
The shaft's axis is at y=14. Floor plates give normal weight on the deck and indoors, as in the Corrin hangar.
Plan of the rooms (one node to the next is 16 m):

              Shaft One deck
      freight lock      main lock, tower above
      W1 --------------- kitchen ------------- E1 -- family rooms
   stores |                 |                  |
      W2 --------------- kitchen ------------- E2 -- family rooms
   pump room |
           mine face
"""
import math

import numpy as np

from ..kit.mesh import Mesh, align_y, catenary, rx, ry, rz
from ..kit.place import Place
from ..kits import burrow as B
from ..kits.burrow import KIT as BURROW
from ..kits.hangar import pot
from ..kits.station import KIT as STATION

AXIS = 14.0
FRONT, BACK = -38.0, 32.0            # shaft one: collar and back wall
DECK_Z = -32.0                       # front edge of the deck
C, S = np.array([6.0, 8.0, 42.0]), np.array([138.0, 80.0, 90.0])  # the rock: middle and half size
WARM_LIGHT = "#FFC98A"


# ---------------------------------------------------------------- the rock
def lump(p):
    """Rough distance to the rock's surface before anything is cut out of it. Negative is inside."""
    q = (p - C) / S
    r = np.linalg.norm(q, axis=-1)
    d = (r - 1) * r / np.maximum(np.linalg.norm(q / S, axis=-1), 1e-6)
    return (d + 40 * (B.fbm(p / 40.0, 3, 71) - 0.5) + 26 * np.abs(B.fbm(p / 16.0, 3, 72) - 0.5)
            + 7 * (B.fbm(p / 6.5, 2, 73) - 0.5) - 5)


def facing(d):
    """Rotation that turns +Z to direction d."""
    return align_y(d) @ rx(-90)


def surface(at, d):
    """First point of the bare rock from `at` going along `d`, and the way it faces."""
    at, d = np.asarray(at, float), np.asarray(d, float) / np.linalg.norm(d)
    p = at + d * np.arange(0, 320, 0.5)[:, None]
    v = lump(p)
    k = np.nonzero(v < 0)[0]
    assert len(k), "missed the rock"
    p = p[k[0]]
    e = np.eye(3) * 3.0
    n = np.array([lump(p + e[i]) - lump(p - e[i]) for i in range(3)])
    return p, n / np.linalg.norm(n)


# The three other shafts, seen only from outside: (x, y) as seen from the front, where +X is on the left,
# and which way they run in.
SHAFTS = [("two", (52, 60), (-0.12, -0.62, 0.78)), ("three", (92, 14), (-0.55, -0.06, 0.83)), ("four", (-92, 4), (0.72, 0.04, 0.69))]


def small_shafts():
    out = []
    for name, (x, y), d in SHAFTS:
        d = np.array(d) * [-1, 1, 1] / np.linalg.norm(d)
        p, _ = surface((-x, y, -120), (0, 0, 1))
        out.append((name, p + d * 5.0, d))
    return out


def rock(p, shafts):
    """The rock with its shafts cut out."""
    d = lump(p)
    r = np.hypot(p[..., 0], p[..., 1] - AXIS)
    z = p[..., 2]
    d = np.maximum(d, -np.maximum(r - (B.R_BIG + 1.6), z - (BACK + 3)))
    d = np.maximum(d, -np.maximum(r - (B.R_BIG + 9 + 0.7 * (FRONT + 3 - z)), z - (FRONT + 3)))
    for _, at, ax in shafts:
        q = p - at
        t = q @ ax
        r = np.linalg.norm(q - t[..., None] * ax, axis=-1)
        d = np.maximum(d, -np.maximum(r - (B.R_SMALL + 1.4), t - 27))
        d = np.maximum(d, -np.maximum(r - (B.R_SMALL + 5 + 0.7 * (1.5 - t)), t - 1.5))
    return d


def surface_nets(f, lo, hi, h):
    """Mesh of f = 0 on a grid of size h: (points, triangles)."""
    n = np.ceil((np.asarray(hi) - lo) / h).astype(int) + 1
    ax = [lo[i] + h * np.arange(n[i]) for i in range(3)]
    v = np.stack([f(np.stack(np.meshgrid([x], ax[1], ax[2], indexing="ij"), 3))[0] for x in ax[0]])
    neg = v < 0
    tot, cnt = np.zeros((*(n - 1), 3)), np.zeros(n - 1)
    cr = [(a >> 0 & 1, a >> 1 & 1, a >> 2 & 1) for a in range(8)]
    cut = lambda o: tuple(slice(o[i], n[i] - 1 + o[i]) for i in range(3))
    for a in cr:
        for k in range(3):
            if a[k]:
                continue
            b = tuple(a[i] + (i == k) for i in range(3))
            va, vb = v[cut(a)], v[cut(b)]
            hit = neg[cut(a)] != neg[cut(b)]
            t = np.where(hit, va / np.where(hit, va - vb, 1), 0)
            for i in range(3):
                tot[..., i] += np.where(hit, a[i] + (t if i == k else 0), 0)
            cnt += hit
    has = cnt > 0
    ids = np.full(n - 1, -1)
    ids[has] = np.arange(has.sum())
    P = (np.argwhere(has) + tot[has] / cnt[has][:, None]) * h + lo
    T = []
    for k in range(3):
        u, w = (k + 1) % 3, (k + 2) % 3
        s0, s1 = [slice(1, n[i] - 1) for i in range(3)], [slice(1, n[i] - 1) for i in range(3)]
        s0[k], s1[k] = slice(0, n[k] - 1), slice(1, n[k])
        e = np.argwhere(neg[tuple(s0)] != neg[tuple(s1)])
        o = np.ones(3, int)
        o[k] = 0
        e = e + o
        q = []
        for du, dw in ((1, 1), (0, 1), (0, 0), (1, 0)):
            c = e.copy()
            c[:, u] -= du
            c[:, w] -= dw
            q.append(ids[tuple(c.T)])
        q = np.stack(q, 1)
        T += [q[:, [0, 1, 2]], q[:, [0, 2, 3]]]
    return P, np.vstack(T)


def rock_mesh(shafts):
    f = lambda p: rock(p, shafts)
    lo, hi = C - S - 14, C + S + 14
    P, T = surface_nets(f, lo, hi, 2.2)
    e = np.eye(3) * 1.6
    N = np.stack([f(P + e[i]) - f(P - e[i]) for i in range(3)], 1)
    N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-9)
    k = 0.55 + 0.7 * B.fbm(P / 9.0, 3, 80)
    col = np.clip(k[:, None] * B.GREY * 1.05, 0, 1)
    m = Mesh()
    side = np.argmax(np.abs(N[T].sum(1)), 1)  # texture from the nearest of three sides
    for s, uv in ((0, [2, 1]), (1, [0, 2]), (2, [0, 1])):
        t = T[side == s]
        use, inv = np.unique(t, return_inverse=True)
        m.add(B.STONE, P[use], N[use], P[use][:, uv] / 5, inv.reshape(-1, 3), col[use])
    return m


def rock_solids(p, shafts, h=8.0):
    """Coarse solid boxes for ships to hit. Rooms and shafts are left open; they have their own walls."""
    lo = C - S - 8
    n = np.ceil(2 * (S + 8) / h).astype(int)
    c = np.stack(np.meshgrid(*[lo[i] + h * (np.arange(n[i]) + 0.5) for i in range(3)], indexing="ij"), 3)
    on = rock(c, shafts) < -2.5
    a, b = np.array([-40, -5, 26]), np.array([40, 14, 90])  # the rooms
    on &= ~np.all((c + h / 2 > a) & (c - h / 2 < b), axis=3)
    r = np.hypot(c[..., 0], c[..., 1] - AXIS)  # nothing may poke into shaft one
    on &= ~((r < B.R_BIG + h * 0.75) & (c[..., 2] < BACK + h / 2))
    for i, j, k in np.argwhere(on):
        if not on[i, j, k]:
            continue
        i1, j1, k1 = i + 1, j + 1, k + 1
        while i1 < n[0] and on[i1, j, k]:
            i1 += 1
        while k1 < n[2] and on[i:i1, j, k1].all():
            k1 += 1
        while j1 < n[1] and on[i:i1, j1, k:k1].all():
            j1 += 1
        on[i:i1, j:j1, k:k1] = False
        q0, q1 = lo + h * np.array([i, j, k]), lo + h * np.array([i1, j1, k1])
        p.collide(q1 - q0, (q0 + q1) / 2)


def outside(p):
    shafts = small_shafts()
    p.own_mesh("rock", rock_mesh(shafts), solid=False)
    rock_solids(p, shafts)
    p.put("bw_mouth_54", (0, AXIS, FRONT))
    for name, at, d in shafts:
        r = facing(d)
        p.put("bw_mouth_26", at, rot=r)
        p.put("bw_shaft_small", at, rot=r)
        p.light(at + d * 11 + [0, 3, 0], WARM_LIGHT, 14, 26, far=600)
    rng = np.random.default_rng(7)

    def stand(piece, x, y, scale=1.0, tilt=0.0, sink=0.8):
        at, n = surface((-x, y, -140), (0, 0, 1))
        n = n + np.array([0, 0.35, -0.2]) if tilt else n
        n = n / np.linalg.norm(n)
        p.put(piece, at - n * sink, scale=scale, rot=align_y(n) @ ry(rng.uniform(0, 360)))
    # tank farm and listening dishes on the upper left shoulder, as in the pictures
    for x, y, s in ((-62, 52, 1.0), (-50, 58, 0.8), (-44, 50, 1.2), (-56, 40, 0.8), (-72, 44, 0.9)):
        stand("ex_bw_dome", x, y, s)
    for x, y, s in ((-66, 60, 1.2), (-84, 48, 0.9), (-76, 34, 0.8), (-54, 30, 1.3), (-96, 36, 0.8), (78, 50, 1.0), (108, 40, 0.8), (-60, -36, 0.9), (40, -46, 1.1), (76, -34, 0.8)):
        stand("ex_dish", x, y, s, 1)
    for x, y in ((-80, 56), (-98, 26), (-70, 24), (-40, 66), (20, 70), (100, 48), (-48, -44), (-34, -50), (26, -52), (48, -52), (60, -42)):
        stand("ex_bw_mast", x, y, 1.0, 1)
    for x, y in ((-90, 40), (-84, 30), (-60, -28), (70, 34), (96, 34), (66, -22), (90, -20), (-104, -14), (54, 40)):
        stand("ex_bw_hut", x, y, 1.0 + 0.5 * rng.random(), 0)
    # service ducts between the shafts
    for (x0, y0), (x1, y1) in (((36, 26), (72, 16)), ((38, 0), (74, 8)), ((-38, 8), (-72, 4)), ((26, 42), (42, 50))):
        k = max(1, round(math.hypot(x1 - x0, y1 - y0) / 9))
        pts = [surface((-x0 - (x1 - x0) * t, y0 + (y1 - y0) * t, -140), (0, 0, 1)) for t in np.linspace(0, 1, k + 1)]
        for (a, na), (b, nb) in zip(pts[:-1], pts[1:]):
            t = b - a
            L = np.linalg.norm(t)
            t, up = t / L, na + nb
            up = up - t * (up @ t)
            up /= np.linalg.norm(up)
            p.put("ex_bw_duct_12", (a + b) / 2 + up * 0.4, scale=(1, 1, L / 12), rot=np.column_stack([np.cross(up, t), up, t]), solid=False)


# ---------------------------------------------------------------- shaft one
def shaft(p):
    for i in range(9):
        z = FRONT + 4 + 8 * i
        p.put("bw_shaft_lined_8" if i < 2 else "bw_shaft_8a" if i % 2 else "bw_shaft_8b", (0, AXIS, z), solid=False)
    L, r = BACK - FRONT + 4, B.R_BIG
    for i in range(24):  # one long box each, in place of nine
        q = rz(15 * (i + 0.5))
        p.collide((0.6, 2 * math.pi * r / 24 + 0.3, L), q @ np.array([r + 0.35, 0, 0]) + [0, AXIS, (FRONT + BACK) / 2], q)
    for i in range(16):
        for j in range(6):
            p.put("bw_deck", (-20 + 8 * j, 0, BACK - 2 - 4 * i))
    m = Mesh()
    # front of the deck: a girder, stripes and struts down to the rock
    m.box("wall_panel_dark", (47, 1.5, 0.6), (0, -0.78, DECK_Z - 0.3), bevel=0.05)
    p.collide((47, 1.5, 0.6), (0, -0.78, DECK_Z - 0.3))
    for i in range(47):
        m.slab("yellow" if i % 2 else "black", -23.5 + i, -22.5 + i, -0.36, -0.02, DECK_Z - 0.64, DECK_Z - 0.6, bevel=0)
    for x in range(-20, 21, 5):
        y = AXIS - math.sqrt((r + 0.5) ** 2 - x * x)
        m.beam("steel_dark", (x, -1.4, DECK_Z - 0.2), (x, y, DECK_Z + 2.5), 0.45)
        m.beam("steel_dark", (x, -1.4, DECK_Z + 6), (x, y, DECK_Z + 2.5), 0.35)
        m.box("lamp_amber" if x % 2 else "lamp_cool", (0.5, 0.14, 0.05), (x, -1.1, DECK_Z - 0.62), bevel=0)
    # back wall with the two locks and the tower window
    a = np.linspace(0, 2 * math.pi, 73)[:-1]
    ring = np.column_stack([np.cos(a) * (r + 1), np.sin(a) * (r + 1) + AXIS])
    win = [(-3.4, 4.9), (3.4, 4.9), (3.4, 6.7), (3.0, 7.1), (-3.0, 7.1), (-3.4, 6.7)]
    B.upright(m, B.STONE, ring, 0.6, (0, 0, BACK), holes=[B.ARCH, B.ARCH + [-20, 0], win], color=B.WARM * 0.95)
    q = Mesh()
    B.wall_boxes(q, -r - 1, r + 1, -1, AXIS + r + 1, [(-1.7, 1.7, 0, 2.95), (-21.7, -18.3, 0, 2.95), (-3.4, 3.4, 4.9, 7.1)], BACK, BACK + 0.6)
    q.collide((6.8, 2.2, 0.2), (0, 6, BACK + 0.4))
    m.merge(q)
    m.box("glass", (6.8, 2.2, 0.04), (0, 6, BACK + 0.35), bevel=0)
    w = np.array(win + win[:1])
    for i, (a0, b0) in enumerate(zip(w[:-1], w[1:])):
        d, c = b0 - a0, (a0 + b0) / 2
        m.box(B.SEGMENTS[(i * 3) % 8], (np.linalg.norm(d) + 0.3, 0.35, 0.8), (*c, BACK + 0.32), rz(math.degrees(math.atan2(d[1], d[0]))), bevel=0.04)
    for x in (-1.13, 1.13):
        m.box("steel_dark", (0.1, 2.2, 0.3), (x, 6, BACK + 0.35), bevel=0.02)
    for x in (0, -20):  # ringed lock mouths, a big echo of the shaft's own collar
        for z, k in ((BACK - 0.35, 0.5), (BACK - 0.1, 0.0)):
            g = Mesh()
            B.hoop(g, B.arch(1.6 + k, 2.95 + k), 0.6, 0.55, 0.0, count=15, seed=int(abs(x)) + int(k * 4))
            m.merge(g, (x, 0, z))
        m.box("lamp_warm", (0.9, 0.1, 0.12), (x, 3.98, BACK - 0.75), bevel=0.02)
    # hoops of orange pipe and lattice ribs over the back wall
    for rr, k in ((25.6, 0.3), (17.5, 0.42)):
        t = np.linspace(math.radians(-28), math.radians(208), 60) if rr > 20 else np.linspace(math.radians(-12), math.radians(192), 50)
        m.tube("orange_panel", np.column_stack([np.cos(t) * rr, np.sin(t) * rr + AXIS, 0 * t + BACK - 0.8]), k, 10)
    for i in range(12):
        t = math.radians(-20 + 220 * i / 11)
        d = np.array([math.cos(t), math.sin(t)])
        for z in (0.25, 1.25):
            m.beam("steel_dark", (*(d * 17.5 + [0, AXIS]), BACK - z), (*(d * 26 + [0, AXIS]), BACK - z), 0.2)
        for k in range(5):
            u, v = 17.5 + 1.7 * k, 17.5 + 1.7 * (k + 1)
            m.beam("steel_dark", (*(d * u + [0, AXIS]), BACK - 0.25), (*(d * v + [0, AXIS]), BACK - 1.25), 0.12)
    # stores netted to the wall, high up where the plates do not reach
    g = np.random.default_rng(3)
    mats = ("orange_panel", "green", "wall_panel", "white_panel", "timber_pale", "wall_panel_dark")
    for i in range(46):
        t, d = g.uniform(0, 2 * math.pi), 14 * math.sqrt(g.random())
        x, y = d * math.cos(t), AXIS + 6 + 0.75 * d * math.sin(t)
        if y < 9.5:
            continue
        s = 1.3 + 1.7 * g.random(3)
        m.box(mats[g.integers(6)], s, (x, y, BACK - s[2] / 2), rz(g.uniform(-14, 14)), bevel=0.05, color=0.7 + 0.3 * g.random())
    for i in range(15):
        x = -14 + 2 * i
        h = 11 * math.sqrt(max(0.05, 1 - (x / 15) ** 2))
        m.beam("yellow", (x, max(9.4, AXIS + 6 - h), BACK - 3.1), (x, AXIS + 6 + h, BACK - 3.1), 0.05)
        y = 9.4 + 1.5 * i
        w0 = 14 * math.sqrt(max(0.05, 1 - ((y - AXIS - 6) / 12) ** 2))
        m.beam("yellow", (-w0, y, BACK - 3.1), (w0, y, BACK - 3.1), 0.05)
    # lettering
    m.text("white", "SHAFT ONE", 1.0, (11.5, 6.0, BACK - 0.01), ry(180), 0.03, B.SERIF, track=0.08)
    m.text("white", "FREIGHT", 0.42, (-20, 4.6, BACK - 0.01), ry(180), 0.02, B.SERIF, track=0.08)
    m.text("white", "MIND YOUR HEAD", 0.3, (0, 4.35, BACK - 0.72), ry(180), 0.02, B.SERIF, track=0.05)
    # pad marks
    flat = rx(-90)
    for i in range(72):
        if i % 6 == 5:
            continue
        t = math.radians(5 * i)
        m.box("yellow", (0.35, 0.008, 1.28), (3 + 15 * math.cos(t), 0.004, -8 + 15 * math.sin(t)), ry(-5 * i), bevel=0)
    m.text("paint_white", "1", 5.0, (3, 0.002, -5.5), flat, 0.006, color=0.85)
    for x0, z0, x1, z1 in ((-20, 14, -20, 31), (0, 14, 0, 31), (-20, 14, 0, 14)):
        for s in (-1.2, 1.2):
            if x0 == x1:
                m.slab("paint_white", x0 + s - 0.06, x0 + s + 0.06, 0.001, 0.006, z0, z1, bevel=0, color=0.75)
            else:
                m.slab("paint_white", x0, x1, 0.001, 0.006, z0 + s - 0.06, z0 + s + 0.06, bevel=0, color=0.75)
    p.own_mesh("shaft_one", m)
    # work lamps on lattice arms, all pointing at the pad
    for ang, z in ((90, -20), (90, 6), (38, -10), (142, -10), (30, 14), (150, 14), (62, -30), (118, -30)):
        q = rz(ang)
        p.put("bw_gantry_11", q @ np.array([r + 0.2, 0, 0]) + [0, AXIS, z], rot=q @ rz(90) @ ry(45))
    for i, (ang, z) in enumerate(((90, -20), (90, 6), (38, -10), (142, -10))):
        d = rz(ang) @ np.array([1, 0, 0])
        at = d * 14 + [0, AXIS, z]
        aim = np.array([0, 0, -8]) - at if i > 1 else np.array([0, -1, -0.1])
        p.light(at, "#FFE0B5", 26, 42, spot=68, aim=aim, shadow=i < 2, far=900)
    for x, y, z in ((0, 20, 20), (-12, 9, 24), (13, 9, 24), (0, 22, -6), (0, -5, -26)):
        p.light((x, y, z), WARM_LIGHT, 7, 28, far=900)


def deck_dressing(p):
    for n, x, z, yaw in (("bw_net_stack", 18.5, 27, 0), ("bw_net_stack", 13.4, 28.4, 0), ("bw_net_stack", 19.4, 20, 90), ("bw_net_stack", -12.5, 28.6, 4),
                         ("bw_fuel_post", -14.8, 2, 90), ("bw_rocks", -22.0, 21, 80), ("bw_cart", -20, 24.6, 0), ("bw_cart", -20, 22.4, 0),
                         ("pr_workbench", 21, 6, -90), ("pr_workbench", 21, 9, -90), ("pr_tool_cart_yellow", 19.4, 3.4, -70), ("pr_tool_cart_teal", 20.4, 12, -95),
                         ("pr_locker", -7.2, 31.6, 180), ("pr_locker", -8.5, 31.6, 180), ("pr_bench", -5.2, 31.4, 180), ("pr_terminal", 20.8, 1.0, -90),
                         ("pr_drum", -22, 8, 0), ("pr_drum", -21.9, 9, 30), ("pr_drum", -21.2, 8.5, 70), ("pr_scaffold", 20.3, -14, 90)):
        p.put(n, (x, 0, z), yaw)
    for x, z in ((-11.5, -16), (17.4, -17), (-11.5, 0), (17.6, 1), (-3, 9.5), (9.4, 9.4)):
        p.put("pr_cone", (x, 0, z), 13 * x)
    for i in range(3):
        p.put("bw_rail_4", (-20, 0, 30 - 4 * i))
    for z in (-24, -20, -16, -12, -8, -4):
        for s in (-1, 1):
            p.put("st_rail_2", (s * 22.5, 0, z), 90, scale=(2, 1, 1))
    for i in range(12):  # along the front edge
        p.put("st_rail_2", (-21.8 + 43.6 * i / 11, 0, DECK_Z + 0.25), scale=(43.6 / 11 / 2, 1, 1))
    p.point("term_fuel", "terminal", (-13.9, 0, 2), 1.6, label="Fuel")
    p.point("term_repair", "terminal", (20.0, 0, 1.0), 1.6, label="Repair")
    p.spawn("ship_pad_1", (3, 0, -8), 0)
    p.volume("pad_1", "pad", (3, 5, -8), (30, 10, 42))
    p.volume("lane_shaft_one", "keep_clear", (0, AXIS, -52), (44, 40, 40))


# ---------------------------------------------------------------- rooms
def doorway(p, name, at, yaw=0, mat="orange_panel", label=""):
    """Bulkhead with a sliding leaf in a tunnel."""
    p.put("bw_bulkhead", at, yaw)
    p.moving(name, "door", B.door_leaf(mat, label), at, ry(yaw) @ np.array([-1.32, 0, 0]), 0.9, yaw=yaw, radius=1.8)


def tunnels(p):
    for z in (34, 38):
        p.put("bw_lock_4", (0, 0, z)).put("bw_lock_4", (-20, 0, z))
    v = "abc"
    run = [((0, 4, 38), 0), ((-20, 0, 42), 0), ((-20, 0, 56), 0), ((-20, 0, 60), 0), ((-20, 0, 72), 0), ((-20, 0, 76), 0), ((-20, 0, 80), 0),
           ((20, 0, 56), 0), ((20, 0, 60), 0), ((-26, 0, 66), 90)]
    run += [((s * x, 0, z), 90) for s in (-1, 1) for x in (10, 14) for z in (50, 66)]
    for i, (at, yaw) in enumerate(run):
        p.put(f"bw_tunnel_4{v[i % 3]}", at, yaw)
        if at[1] == 0:  # lamp in the crown, and a pipe on the haunch
            q = ry(yaw)
            p.put("bw_bulk_lamp", np.array(at) + [0, 2.93, 0], rot=q @ rx(90))
            p.light(np.array(at) + [0, 2.45, 0], WARM_LIGHT, 1.5, 6.5, far=45)
    for at, yaw in (((-20, 0, 45), 0), ((20, 0, 45), 0), ((25, 0, 50), 90), ((25, 0, 66), 90), ((20, 0, 71), 0), ((-25, 0, 50), 90)):
        p.put("bw_tunnel_2", at, yaw)
    p.put("bw_node_4", (-20, 0, 50)).put("bw_node_rock_4", (-20, 0, 66)).put("bw_node_4", (20, 0, 50)).put("bw_node_4", (20, 0, 66))
    p.put("bw_end", (-20, 0, 82), 180)
    for x, z in ((-20, 50), (-20, 66), (20, 50), (20, 66)):
        p.put("bw_lamp", (x, 4.4, z), scale=(1.6, 1.6, 1.6))
        p.light((x, 3.1, z), WARM_LIGHT, 3.2, 9, far=60)
    doorway(p, "door_lock_out", (0, 0, BACK + 0.45), 0, "white_panel")
    doorway(p, "door_lock_in", (0, 0, 39.3), 0, "orange_panel")
    doorway(p, "door_freight_out", (-20, 0, BACK + 0.45), 0, "white_panel")
    doorway(p, "door_freight_in", (-20, 0, 39.5), 0, "yellow")
    for x in (0, -20):
        p.light((x, 2.3, 36), "#FFE3C0", 1.8, 6, far=40)
    for z in range(34, 82, 4):
        p.put("bw_rail_4", (-20, 0, z))
    p.put("bw_cart", (-20, 0, 79.4)).put("bw_cart", (-20.0, 0, 68.2))
    p.put("bw_rocks", (-22.9, 0, 69.2), 60).put("bw_rocks", (-17.2, 0, 63.1), -40)
    p.put("pr_drum", (-17, 0, 69)).put("pr_drum", (-17.1, 0, 68.2), 40)
    m = Mesh()

    def board(text, at, yaw, size=0.17, mat="timber_pale", ink="black"):
        m.merge(B.sign(text, size=size, mat=mat, ink=ink), at, ry(yaw))
    board("KITCHEN", (-16.0, 3.35, 50), -90)
    board("STORES", (-23.9, 3.35, 50), 90)
    board("SHAFT ONE", (-20, 3.35, 46.1), 0)
    board("THE FACE", (-20, 3.35, 69.9), 180)
    board("KITCHEN", (16.1, 3.35, 50), 90)
    board("GUESTS", (20, 3.35, 46.1), 0)
    board("KITCHEN", (16.1, 3.35, 66), 90)
    board("FAMILY ROOMS", (7.93, 3.4, 50), -90)
    board("FAMILY ROOMS", (7.93, 3.4, 66), -90)
    board("STORES", (-7.93, 3.4, 50), 90)
    board("THE FACE", (-7.93, 3.4, 66), 90)
    board("SHAFT ONE", (0, 3.42, 40.35), 0)
    board("TOWER", (0, 7.35, 40.35), 0)
    board("PUMP ROOM. OUT OF USE", (-23.9, 3.35, 66), 90, 0.12, "red", "paint_white")
    board("MIND YOUR HEAD", (-20, 2.62, 54.35), 180, 0.1, "yellow")
    board("MIND YOUR HEAD", (-20, 2.62, 70.35), 180, 0.1, "yellow")
    # pipes and cable along the freight side, above head height at the edge of the arch
    for x, y, mat, r in ((-21.45, 2.05, "orange_panel", 0.07), (-21.5, 1.85, "steel", 0.045)):
        for z0, z1 in ((40, 46), (54, 62), (70, 81)):
            m.rod(mat, (x, y, z0), (x, y, z1), r, seg=10)
            for z in np.arange(z0 + 0.6, z1, 2.0):
                m.box("steel_dark", (0.2, 0.05, 0.06), (x - 0.06, y - r - 0.02, z), bevel=0)
    p.own_mesh("signs", m, solid=False)


def kitchen(p):
    for i in range(7):
        p.put("bw_hall_doors" if i in (2, 6) else "bw_hall_a" if i % 2 else "bw_hall_b", (0, 0, 42 + 4 * i))
    p.put("bw_hall_end_doors", (0, 0, 40)).put("bw_hall_end", (0, 0, 68), 180)
    m = Mesh()
    # gallery to the tower
    m.box("timber", (15.9, 0.08, 2.6), (0, 3.96, 41.3), bevel=0)
    for i in range(20):
        m.box("timber", (0.77, 0.02, 2.6), (-7.6 + 0.8 * i, 4.0 - 0.009, 41.3), bevel=0, color=0.7 + 0.3 * B.noise3((i, 1.5, 2)))
    m.box("orange_panel", (15.9, 0.32, 0.12), (0, 3.86, 42.6), bevel=0.02)
    for x in (-7.6, -4.2, 4.2, 7.6):
        m.beam("timber_dark", (x, 0, 42.45), (x, 3.8, 42.45), 0.2)
        m.beam("timber_dark", (x, 3.7, 40.1), (x, 3.7, 42.5), 0.16)
        m.collide((0.2, 3.8, 0.2), (x, 1.9, 42.45))
    m.collide((16, 0.2, 2.6), (0, 3.9, 41.3))
    for i in range(7):
        p.put("st_rail_2", (-5.75 + 1.95 * (i + 0.5), 4.0, 42.5), scale=(0.975, 1, 1))
    p.put("st_rail_2", (-7.5, 4.0, 42.5), scale=(0.45, 1, 1))
    p.put("st_stair_4", (-6.4, 0, 47.7), scale=(1, 1, 1.0625))  # a little gentler, so each step is a full tread
    a = math.degrees(math.atan2(4.0, 5.1))
    for x in (-7.0, -5.75):  # the stair's handrails are solid
        p.collide((0.06, 0.5, 6.4), (x, 2.75, 45.15), rx(a))
    # bulbs on wires across the hall
    for i, z in enumerate((45.5, 50, 53.6, 57.7, 62)):
        c = catenary((-7.9, 5.2, z), (7.9, 5.2, z), 0.7, 16)
        m.tube("rubber", c, 0.012, 5)
        for k in (3, 6, 10, 13):
            p.put("bw_lamp", c[k], 40 * k)
        for s in (-3, 3):
            p.light((s, 3.7, z), WARM_LIGHT, 3.4, 10, far=70)
        if i > 1:  # one shadow for each pair of tables; a spot costs a sixth of what a bulb does
            p.light((0, 6.6, z), WARM_LIGHT, 3.0, 11, spot=60, shadow=True, far=40)
    # pennants the children made
    cols = ("#B5602F", "#4F7566", "#C9B295", "#4B6076", "#9A3B2C", "#B8923A")
    for z0, z1, y in ((44, 60, 6.0), (60, 46, 6.2)):
        c = catenary((-6.6, y, z0), (6.6, y, z1), 0.8, 26)
        m.tube("linen", c, 0.008, 4)
        for i, (a, b) in enumerate(zip(c[1:-1], c[2:])):
            d = (b - a) * 0.8
            q = np.array([a, a + d, a + d / 2 - [0, 0.36, 0]])
            n = np.cross(d, [0, 1, 0])
            m.add("cloth", q, np.tile(n / np.linalg.norm(n), (3, 1)), q[:, :2], [(0, 1, 2)], cols[i % 6])
    # hangings on the walls
    for i, (x, z) in enumerate(((-7.93, 58), (7.93, 58), (7.93, 45.6))):
        q = Mesh()
        B.quilt(q, 2.6, 1.9, np.zeros(3), rx(90), B.QUILTS[i], 0.3, i)
        m.merge(q, (x, 2.55, z), ry(90 if x < 0 else -90))
        m.rod("timber_dark", (x * 0.995, 3.52, z - 1.45), (x * 0.995, 3.52, z + 1.45), 0.025)
    # notice board by the door
    m.box("timber_dark", (2.3, 1.3, 0.05), (-3.4, 1.75, 40.03), bevel=0.01)
    m.box("timber_pale", (2.16, 1.16, 0.02), (-3.4, 1.75, 40.06), bevel=0)
    g = np.random.default_rng(5)
    for i in range(13):
        x, y = -4.25 + 0.42 * (i % 5) + 0.05 * g.normal(), 2.1 - 0.36 * (i // 5) + 0.03 * g.normal()
        m.box("paint_white", (0.24, 0.3, 0.004), (x, y, 40.075 + 0.001 * i), rz(8 * g.normal()), bevel=0, color=(1, 0.93, 0.8) if i % 3 else (0.95, 0.8, 0.5))
    m.text("black", "WORK", 0.12, (-3.4, 2.46, 40.03), depth=0.03, font=B.SERIF, track=0.1)
    for at, s in (((7.2, 0, 53.3), 3.0), ((-7.2, 0, 62.6), 3.4), ((7.2, 0, 62.4), 2.6), ((5.9, 4.0, 40.7), 2.0)):
        m.cyl("clay", 0.1 * s, 0.13 * s, at, seg=18, r2=0.13 * s)
        pot(m, np.array(at) + [0, 0.1 * s, 0], s)
    p.own_mesh("kitchen_dressing", m)
    p.put("bw_range", (0, 0, 67.9), 180)
    for x in (-5.2, 5.2):
        p.put("bw_shelves", (x, 0, 67.9), 180)
    for x in (-3.1, 3.1):
        for z in (53.6, 57.7, 61.8):
            p.put("bw_table_4", (x, 0, z), 90)
            for s in (-0.78, 0.78):
                p.put("bw_bench_4", (x + s, 0, z), 90)
    for x, z, a in ((5.6, 46.6, -60), (4.2, 45.4, 40), (6.6, 48.0, -130)):
        p.put("bw_chair", (x, 0, z), a)
    p.put("bw_rug", (5.2, 0, 46.6), 20)
    p.put("bw_hooks", (3.4, 0, 40.0))
    p.put("pr_bench", (3.4, 0, 40.5))
    p.put("pr_terminal", (-5.4, 0, 40.7))
    for z in (55.6, 60.4):
        for s in (-1, 1):
            p.put("bw_shelves", (s * 7.9, 0, z + (0.0 if s < 0 else 0.6)), -90 * s, scale=(0.75, 0.62, 0.8))
    p.light((0, 2.6, 65.6), "#FFB870", 2.6, 7, far=60)
    p.light((0, 6.0, 41.6), WARM_LIGHT, 2.0, 8, far=60)
    for x in (-4.5, 4.5):
        p.put("bw_bulk_lamp", (x * 0.62, 3.1, 40.02))
        p.light((x * 0.8, 2.7, 41.2), WARM_LIGHT, 1.4, 5, far=50)
    p.probe((0, 4, 54), (16.6, 8.6, 28.6), "#A08468", 0.5)
    p.point("term_jobs", "terminal", (-4.6, 0, 41.4), 1.8, label="Jobs")


def tower(p):
    m = Mesh()
    B.room(m, 8, 4, "s", 3.4, 0.4, 61, skip="n")
    p.own_mesh("tower_room", Mesh().merge(m, (0, 4, 34.6)))
    d = Mesh()
    d.box("timber", (6.4, 0.06, 0.7), (0, 4.8, 33.1), bevel=0.01)
    d.box("steel_dark", (6.2, 0.75, 0.5), (0, 4.4, 33.05), bevel=0.01)
    d.collide((6.4, 0.85, 0.7), (0, 4.42, 33.1))
    for i, x in enumerate((-2.2, -1.1, 0, 1.1, 2.2)):
        d.box("steel_dark", (0.8, 0.42, 0.05), (x, 5.1, 32.95), ry(180) @ rx(-24), bevel=0.012)
        d.box("screen_lit", (0.72, 0.35, 0.01), (x, 5.105, 32.98), rx(24), bevel=0, color=(0.5, 0.35, 0.6, 0.35, 0.5)[i])
    d.tube("steel", [(0.55, 4.83, 33.3), (0.55, 5.0, 33.3), (0.55, 5.12, 33.38)], 0.012, 6)
    d.sphere("black", 0.035, (0.55, 5.14, 33.4), seg=10, rings=6)
    d.cyl("red", 0.045, 0.1, (-0.5, 4.83, 33.3), seg=12)
    p.own_mesh("tower_desk", d)
    for x in (-1.4, 1.5):
        p.put("bw_chair", (x, 4, 33.9), 180 + 12 * x)
    p.put("bw_shelves", (-3.95, 4, 34.9), 90, scale=(0.7, 0.8, 0.8))
    p.light((0, 6.9, 34.8), WARM_LIGHT, 1.2, 6, far=80)
    p.light((0, 6.4, 38), WARM_LIGHT, 1.0, 5, far=40)
    p.probe((0, 5.8, 34.6), (8.4, 4, 4.4), "#A08468", 0.45)
    p.point("term_tower", "terminal", (0, 4, 34.0), 1.6, label="Tower")


def family_room(p, at, yaw, i, beds):
    """Two bunk beds, a dresser and a rug in a 6 m room whose arch faces +Z before `yaw`."""
    q, at = ry(yaw), np.array(at, float)
    put = lambda n, x, z, a=0, y=0.0, **k: p.put(n, q @ np.array([x, y, z]) + at, yaw + a, **k)
    p.put("bw_room_6", at, yaw)
    put("bw_bunk_" + "abc"[i % 3], -1.5, -2.9)
    put("bw_bunk_" + "abc"[(i + 1) % 3], 1.3, -2.9)
    put("bw_dresser", 2.92, 0.6, -90)
    put("bw_rug", -0.2, 0.2, 90 if i % 2 else 0)
    put("bw_chair", -2.2, 1.7, 130)
    put("bw_lamp", 0, 0, y=3.7)
    p.light(q @ np.array([0, 2.7, 0.2]) + at, "#FFC080", 2.2, 7, far=40)
    p.probe(at + [0, 1.9, 0], (6.6, 4, 6.6), "#A08468", 0.45)
    for n, x in zip(beds, (-1.5, 1.3)):
        p.point(n, "bed", q @ np.array([x, 0, -1.5]) + at, 1.3, label="Sleep")


def homes(p):
    family_room(p, (20, 0, 41), 0, 0, ("bed_1", "bed_2"))
    family_room(p, (29, 0, 50), -90, 1, ("bed_3", "bed_4"))
    family_room(p, (29, 0, 66), -90, 2, ("bed_5", "bed_6"))
    family_room(p, (20, 0, 75), 180, 3, ("bed_7", "bed_8"))
    doorway(p, "door_guests", (20, 0, 45), 0, "sign_green", "GUESTS")
    doorway(p, "door_family_1", (25, 0, 50), 90, "orange_panel", "TILDA")
    doorway(p, "door_family_2", (25, 0, 66), 90, "blue_grey", "PHILIPPA")
    doorway(p, "door_family_3", (20, 0, 71), 0, "yellow", "AGNES")
    for x, z, a in ((22.9, 53.4, -135), (17.0, 62.7, 45)):
        p.put("bw_chair", (x, 0, z), a)
    p.put("bw_dresser", (17.6, 0, 53.92), 180).put("bw_shelves", (22.6, 0, 69.92), 180, scale=(0.9, 0.8, 0.9))
    p.put("bw_rug", (20, 0, 50), 45).put("bw_rug", (20, 0, 66), 0)
    for i, (x, z, yaw) in enumerate(((19.2, 42.2, 180), (20.8, 42.2, 180), (19.2, 41.0, 180), (20.8, 41.0, 180)), 1):
        p.spawn(f"guest_{i}", (x, 0.02, z), yaw)


def stores_and_pump(p):
    p.put("bw_room_8", (-30, 0, 50), 90)
    p.put("bw_counter", (-31.2, 0, 50), 90)
    for z in (47.6, 50, 52.4):
        p.put("bw_shelves", (-33.9, 0, z), 90)
    p.put("bw_shelves", (-29.4, 0, 46.1), 0).put("bw_shelves", (-29.4, 0, 53.9), 180)
    for n, x, z, a in (("pr_crate_green", -27.0, 47.0, 4), ("pr_crate_orange", -27.0, 53.0, -5), ("pr_drum", -26.9, 48.3, 0)):
        p.put(n, (x, 0, z), a)
    p.put("pr_crate_white", (-27.0, 1.25, 53.0), 8, scale=0.6)
    for z in (48.4, 51.6):
        p.put("bw_lamp", (-30.4, 4.0, z))
    p.light((-29.6, 3.1, 50), WARM_LIGHT, 3.0, 9, far=50)
    p.probe((-30, 2.2, 50), (8.6, 4.8, 8.6), "#A08468", 0.5)
    p.point("term_shop", "terminal", (-30.3, 0, 50), 1.6, label="Stores")
    # the pump room, where somebody has been living quietly
    p.put("bw_room_rock_6", (-31, 0, 66), 90)
    doorway(p, "door_pump", (-25, 0, 66), 90, "rust")
    p.put("bw_pump", (-31.4, 0, 64.0), 0)
    p.put("pr_crate_teal", (-29.0, 0, 68.2), 12, scale=0.7)
    m = Mesh()
    m.box("steel_dark", (0.9, 0.06, 2.0), (-33.3, 0.4, 67.2), bevel=0.01)
    for x in (-33.7, -32.9):
        for z in (66.3, 68.1):
            m.rod("steel", (x, 0, z), (x, 0.4, z), 0.02)
    m.box("linen", (0.84, 0.12, 1.94), (-33.3, 0.49, 67.2), bevel=0.04)
    B.quilt(m, 0.88, 1.3, np.array([-33.3, 0.57, 67.5]), cols=B.QUILTS[1], seed=4)
    m.box("linen", (0.5, 0.1, 0.32), (-33.3, 0.6, 66.45), bevel=0.04)
    m.collide((0.9, 0.6, 2.0), (-33.3, 0.3, 67.2))
    m.lathe("plaster", [(0.04, 0), (0.09, 0.03), (0.1, 0.07)], (-29.0, 0.88, 68.2), seg=16, color="#B5602F")  # a soup bowl
    m.cyl("lamp_warm", 0.04, 0.14, (-28.7, 0.88, 68.35), seg=10)
    m.box("paint_white", (0.5, 0.004, 0.36), (-29.2, 0.88, 68.0), ry(20), bevel=0, color=(1, 0.93, 0.8))  # a chart
    p.own_mesh("pump_dressing", m)
    p.light((-29.4, 1.7, 67.4), "#FFB468", 3.2, 7.5, far=40)
    p.probe((-31, 1.9, 66), (6.6, 4, 6.6), "#6E5E50", 0.35)
    p.point("bed_pump", "bed", (-32.3, 0, 67.2), 1.2, label="Rest")


def build():
    p = Place("burrow", [STATION, BURROW])
    homes(p)       # first, so that the first spawn is a guest bed
    outside(p)
    shaft(p)
    deck_dressing(p)
    tunnels(p)
    kitchen(p)
    tower(p)
    stores_and_pump(p)
    p.spawn("deck", (0, 0, 27), 0).spawn("npc_philippa", (0, 0, 64.6), 180).spawn("npc_miner", (-20.9, 0, 78), 180).spawn("npc_tower", (-1.4, 4, 34.6), 0)
    p.spawn("crate_1", (6.6, 0, 27.5), 0)
    p.volume("gravity_deck", "gravity", (0, 6.5, 0), (48, 14, 64), (0, -9.81, 0))
    p.volume("gravity_home", "gravity", (-1, 4, 58), (72, 9.4, 52), (0, -9.81, 0))
    p.volume("interior_lock_main", "interior", (0, 1.6, 36), (4, 3.4, 7.2))
    p.volume("interior_lock_freight", "interior", (-20, 1.6, 36), (4, 3.4, 7.2))
    p.volume("interior_home", "interior", (-1, 4, 61.7), (72, 9.4, 45))
    p.volume("interior_tower", "interior", (0, 6, 36), (8.6, 4.6, 7.4))
    p.view("outside", (34, 42, -225), (2, 8, 0), 56)
    p.view("mouth", (30, 26, -84), (2, 10, 0), 62)
    p.view("deck", (-16, 1.8, -24), (3, 7, 24), 78)
    p.view("deck_out", (6, 1.8, 28), (-3, 9, -30), 78)
    p.view("kitchen", (4.6, 1.75, 43.6), (-1.4, 1.9, 60), 80)
    p.view("kitchen_back", (-5.6, 5.6, 41.6), (1.5, 1.2, 60), 80)
    p.view("lock", (0.6, 1.7, 38.6), (-0.1, 1.5, 32), 75)
    p.view("tunnel", (-20.7, 1.7, 47), (-19.9, 1.4, 62), 75)
    p.view("face", (-20.7, 1.7, 73.4), (-19.8, 1.2, 82), 72)
    p.view("family", (20.9, 1.7, 43.4), (19.6, 1.1, 38), 85)
    p.view("landing", (17.2, 1.7, 53), (22.4, 1.5, 46.6), 82)
    p.view("stores", (-26.6, 1.7, 51.4), (-33, 1.3, 49), 82)
    p.view("pump", (-28.6, 1.7, 65.4), (-33, 0.9, 66.6), 85)
    p.view("tower", (2.6, 5.8, 35.9), (-1, 4.4, 20), 80)
    return p
