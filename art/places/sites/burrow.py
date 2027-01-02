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

Behind the kitchen (+Z), through an arch in its end wall, the ship hall is dug: lifts, ship desks and where people arrive. The stack of
hangars stands off the back of the rock, joined to it by two covered ways.
"""
import math

import numpy as np

from ..kit.mesh import Mesh, align_y, catenary, rx, ry, rz, smooth_path
from ..kit.place import Place
from ..kit.screens import page
from ..burrow.common import WARM_LIGHT, Rock, doorway, facing, family_room, right_way, room_lamp, surface_nets, underfloor
from ..kits import array, concourse
from ..kits import burrow as B
from ..kits.burrow import KIT as BURROW
from ..kits import props as pp
from ..kits import props_burrow as pb
from ..kits.station import KIT as STATION

AXIS = 14.0
FRONT, BACK = -38.0, 32.0            # shaft one: collar and back wall
DECK_Z = -32.0                       # front edge of the deck
C, S = np.array([6.0, 8.0, 42.0]), np.array([138.0, 80.0, 90.0])  # the rock: middle and half size


# ---------------------------------------------------------------- the rock
def lump(p):
    """Rough distance to the rock's surface before anything is cut out of it. Negative is inside."""
    q = (p - C) / S
    r = np.linalg.norm(q, axis=-1)
    d = (r - 1) * r / np.maximum(np.linalg.norm(q / S, axis=-1), 1e-6)
    return (d + 40 * (B.fbm(p / 40.0, 3, 71) - 0.5) + 26 * np.abs(B.fbm(p / 16.0, 3, 72) - 0.5)
            + 7 * (B.fbm(p / 6.5, 2, 73) - 0.5) - 5)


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


def rock_mesh(shafts):
    f = lambda p: rock(p, shafts)
    lo, hi = C - S - 14, C + S + [14, 34, 14]  # the crown stands higher than the rest
    P, T = surface_nets(f, lo, hi, 2.2)
    # the cut behind the shaft's back wall ends across the two airlocks: leave their barrels open
    a, b = P[T].min(1), P[T].max(1)
    in_lock = (b[:, 2] > BACK) & (a[:, 2] < BACK + 8) & (b[:, 1] > -0.6) & (a[:, 1] < 3.6)
    T = T[~(in_lock & (((b[:, 0] > -2.3) & (a[:, 0] < 2.3)) | ((b[:, 0] > -22.3) & (a[:, 0] < -17.7))))]
    a, b = P[T].min(1), P[T].max(1)  # and the tower room over them
    T = T[~((b[:, 2] > BACK) & (a[:, 2] < BACK + 8) & (b[:, 1] > 3.7) & (a[:, 1] < 8.2) & (b[:, 0] > -4.1) & (a[:, 0] < 4.1))]
    c = P[T].mean(1)  # and what the lining of shaft one hides
    T = T[~((np.hypot(c[:, 0], c[:, 1] - AXIS) < B.R_BIG + 2.6) & (c[:, 2] > FRONT + 4) & (c[:, 2] < BACK))]
    e = np.eye(3) * 1.6
    N = np.stack([f(P + e[i]) - f(P - e[i]) for i in range(3)], 1)
    N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-9)
    P, N, T = right_way(P, N, T)
    k = 0.55 + 0.7 * B.fbm(P / 9.0, 3, 80)
    col = np.clip(k[:, None] * B.GREY * 1.05, 0, 1)
    use, inv = np.unique(T, return_inverse=True)
    return Mesh().add("hill_stone", P[use], N[use], np.zeros((len(use), 2)), inv.reshape(-1, 3), col[use])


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
    n = np.array([0, AXIS, FRONT])  # round the mouth, where people and small ships come close, the slopes are solid to the touch
    Rock(lambda q: rock(q, shafts), C - S - 14, C + S + [14, 34, 14]).skin(p, 7.0, lambda q: (np.linalg.norm(q - n, axis=1) < 78) & (np.hypot(q[:, 0], q[:, 1] - AXIS) > B.R_BIG + 8) & (q[:, 2] < 10), sink=0.4)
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
    r = B.R_BIG
    for i in range(48):  # long boxes in place of nine rings: two for the lined mouth, the rest for the bare rock behind it
        q = rz(7.5 * (i + 0.5))
        for z0, z1, d in ((FRONT - 2, -22, 0.2), (-22, BACK + 2, 0.5)):
            p.collide((0.6, 2 * math.pi * r / 48 + 0.2, z1 - z0), q @ np.array([r + d + 0.3, 0, 0]) + [0, AXIS, (z0 + z1) / 2], q)
    for i in range(12, 24):  # the steel hoops stand proud of the rock: solid in the lower half, where someone may land
        q = rz(15 * (i + 0.5))
        for k in range(2, 9):
            p.collide((0.4, 2 * math.pi * r / 24, 0.5), q @ np.array([r + 0.08, 0, 0]) + [0, AXIS, FRONT + 8 * k], q)
    for i in range(16):
        for j in range(6):
            p.put("bw_deck", (-20 + 8 * j, 0, BACK - 2 - 4 * i))
    m = Mesh()
    # front of the deck: a girder, stripes and struts down to the rock
    m.box("wall_panel_dark", (47, 1.5, 0.6), (0, -0.78, DECK_Z - 0.3), bevel=0.05)
    p.collide((47, 1.5, 0.6), (0, -0.78, DECK_Z - 0.3))
    p.collide((9.4, 1.6, 1.8), (0, -15.2, 32.4))  # the last of the shaft's floor
    for x in (0, -20):  # stones that stand out round the two locks
        for s in (-1, 1):
            p.collide((1.0, 2.4, 0.4), (x + 2.3 * s, 1.2, 31.5))
    for i in range(47):
        m.slab("yellow" if i % 2 else "black", -23.5 + i, -22.5 + i, -0.36, -0.02, DECK_Z - 0.64, DECK_Z - 0.6, bevel=0)
    for x in range(-20, 21, 5):
        y = AXIS - math.sqrt((r + 0.5) ** 2 - x * x)
        m.beam("steel_dark", (x, -1.4, DECK_Z - 0.2), (x, y, DECK_Z + 2.5), 0.45)
        m.beam("steel_dark", (x, -1.4, DECK_Z + 6), (x, y, DECK_Z + 2.5), 0.35)
        for z, k in ((DECK_Z - 0.2, 0.45), (DECK_Z + 6, 0.35)):
            a, e = np.array([x, -1.4, z]), np.array([x, y, DECK_Z + 2.5])
            m.collide((k, np.linalg.norm(e - a), k), (a + e) / 2, align_y(e - a))
        m.box("lamp_amber" if x % 2 else "lamp_cool", (0.5, 0.14, 0.05), (x, -1.1, DECK_Z - 0.62), bevel=0)
    # back wall with the two locks and the tower window
    a = np.linspace(0, 2 * math.pi, 73)[:-1]
    ring = np.column_stack([np.cos(a) * (r + 1), np.sin(a) * (r + 1) + AXIS])
    win = [(-3.4, 4.9), (3.4, 4.9), (3.4, 6.7), (3.0, 7.1), (-3.0, 7.1), (-3.4, 6.7)]
    B.upright(m, B.STONE, ring, 0.6, (0, 0, BACK), holes=[B.ARCH - [0, 0.02], B.ARCH + [-20, -0.02], win], color=B.WARM * 0.95)
    q = Mesh()
    B.wall_boxes(q, -r - 1, r + 1, AXIS - r - 1, AXIS + r + 1, [(-1.7, 1.7, 0, 2.95), (-21.7, -18.3, 0, 2.95), (-3.4, 3.4, 4.9, 7.1)], BACK, BACK + 0.6)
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
    for rr, k, low in ((25.6, 0.3, 20), (17.5, 0.42, 12)):
        t = np.radians(np.linspace(-low, 180 + low, 60))
        ring = np.column_stack([np.cos(t) * rr, np.sin(t) * rr + AXIS, 0 * t + BACK - 0.8])
        ends = []
        for s in (-1, 1):       # both ends turn into the rock, through a plate
            i, way = (0, -1) if s < 0 else (-1, 1)
            d = np.array([-math.sin(t[i]), math.cos(t[i]), 0]) * way
            ends.append([ring[i] + 0.75 * (d * math.sin(a) + np.array([0, 0, 1 - math.cos(a)])) for a in np.linspace(0.2, math.pi / 2, 7)] + [ring[i] + 0.75 * d + [0, 0, 1.0]])
            m.cyl("steel_dark", k + 0.16, 0.06, ring[i] + 0.75 * d + [0, 0, 0.78], rx(90), seg=24)
        m.tube("orange_panel", np.vstack([ends[0][::-1], ring, ends[1]]), k, 10)
    for i in range(12):
        t = math.radians(-20 + 220 * i / 11)
        d = np.array([math.cos(t), math.sin(t)])
        for z in (0.25, 1.25):
            m.beam("steel_dark", (*(d * 17.5 + [0, AXIS]), BACK - z), (*(d * 26 + [0, AXIS]), BACK - z), 0.2)
        for k in range(5):
            u, v = 17.5 + 1.7 * k, 17.5 + 1.7 * (k + 1)
            m.beam("steel_dark", (*(d * u + [0, AXIS]), BACK - 0.25), (*(d * v + [0, AXIS]), BACK - 1.25), 0.12)
    # stores on ledges high up the wall, where the plates do not reach, with a net across them that is pinned to the rock all round
    g = np.random.default_rng(3)
    wide = lambda y: 14 * math.sqrt(max(0.0, 1 - ((y - AXIS - 6) / 12) ** 2))
    for j in range(7):
        y = 9.6 + 2.75 * j
        w = min(wide(y), wide(y + 2)) - 0.5
        m.box("steel_dark", (2 * w, 0.1, 2.3), (0, y - 0.05, BACK - 1.15), bevel=0)
        m.box("yellow", (2 * w, 0.16, 0.06), (0, y - 0.03, BACK - 2.32), bevel=0)
        for x in np.linspace(-w + 0.4, w - 0.4, max(3, round(w / 1.6))):         # a strut under it every few metres
            m.beam("steel_dark", (x, y - 0.1, BACK - 2.1), (x, y - 1.3, BACK + 0.05), 0.12)
        x = -w + 0.3 + g.random()
        while x < w - 1.7:
            k = (1.15, 1.45, 1.6)[g.integers(3)]
            for up in range(2 if k < 1.2 and g.random() < 0.55 else 1):
                m.merge(B.cargo_crate(("green", "orange", "white")[g.integers(3)], 1, int(g.integers(6))), (x + k / 2, y + 1.002 * k * up, BACK - 0.25 - k / 2 - 0.3 * g.random()), ry(90 * g.integers(4) + 2.5 * g.normal()), k / 0.6)
            x += k + (0.06 if g.random() < 0.65 else 1.0 + 1.6 * g.random())
    N = BACK - 2.75
    for x in np.arange(-13, 13.1, 1.0):
        h = 12 * math.sqrt(1 - (x / 14) ** 2)
        y0, y1 = max(8.9, AXIS + 6 - h), AXIS + 6 + h
        m.beam("yellow", (x, y0, N), (x, y1, N), 0.045, bevel=0)
        for y, e in ((y0, -0.5), (y1, 0.5)):
            m.beam("yellow", (x, y, N), (x, y + e, BACK + 0.05), 0.045, bevel=0)
            m.box("steel_satin", (0.22, 0.22, 0.04), (x, y + e, BACK - 0.02), bevel=0)
    for y in np.arange(9.4, 31.5, 1.0):
        w = wide(y)
        m.beam("yellow", (-w, y, N - 0.03), (w, y, N - 0.03), 0.045, bevel=0)
        for e in (-1, 1):
            m.beam("yellow", (e * w, y, N), (e * (w + 0.5), y, BACK + 0.05), 0.045, bevel=0)
            m.box("steel_satin", (0.22, 0.22, 0.04), (e * (w + 0.5), y, BACK - 0.02), bevel=0)
    # lettering
    m.text("white", "SHAFT ONE", 1.0, (11.5, 6.0, BACK - 0.01), ry(180), 0.03, B.SERIF, track=0.08)
    m.text("white", "FREIGHT", 0.42, (-20, 4.85, BACK - 0.01), ry(180), 0.02, B.SERIF, track=0.08)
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
                         ("pr_workbench_b", 21, 6, -90), ("pr_workbench_c", 21, 9, -90), ("pr_tool_cart_yellow", 19.4, 3.4, -70), ("pr_tool_cart_teal", 20.4, 12, -95),
                         ("pr_locker", -7.2, 31.74, 180), ("pr_locker", -8.5, 31.74, 180), ("pr_bench", -5.2, 31.4, 180), ("bw_terminal_pad", 20.8, 1.0, -90),
                         ("pr_drum", -22, 8, 0), ("pr_drum", -21.9, 9, 30), ("pr_drum", -21.2, 8.5, 70), ("pr_scaffold", 20.3, -14, 90)):
        p.put(n, (x, 0, z), yaw)
    for x, z in ((-11.5, -16), (17.4, -17), (-11.5, 0), (17.6, 1), (-3, 9.5), (9.4, 9.4)):
        p.put("pr_cone", (x, 0, z), 13 * x)
    for i in range(13):  # the track runs the length of the deck, to a stop near its front edge
        p.put("bw_rail_4", (-20, 0, 30 - 4.033 * i), scale=(1, 1, 1.008))
    for z in (-24, -20, -16, -12, -8, -4):
        for s in (-1, 1):
            p.put("st_rail_2", (s * 22.5, 0, z), 90, scale=(2, 1, 1))
    for i in range(12):  # along the front edge
        p.put("st_rail_2", (-21.8 + 43.6 * i / 11, 0, DECK_Z + 0.25), scale=(43.6 / 11 / 2, 1, 1))
    # work going on: carts by the pad, stores waiting in marked bays, a hauler in for its cargo
    for n, x, z, yaw in (("bw_cart", -20, -14.2, 0), ("bw_cart", -20, -16.6, 0), ("bw_cart", -20, 5.0, 0),
                         ("bw_crawler", 9.8, 19.6, 82), ("bw_tyres", -21.9, 14.0, 90),
                         ("pr_crate_green", 9.5, 25.2, 4), ("pr_crate_teal", 10.8, 25.1, -3), ("pr_crate_white", 9.4, 26.7, 92), ("pr_crate_orange", -6.4, 20.0, 2), ("pr_crate_green", -7.7, 20.1, -4),
                         ("pr_crate_white", -6.5, 21.6, 88), ("pr_crate_orange", 20.9, -5.2, 3), ("pr_crate_teal", 20.9, -6.6, -2), ("pr_crate_white", -14.9, 20.2, 3), ("pr_crate_teal", -14.9, 21.6, -5), ("pr_crate_orange", -13.6, 20.3, 90),
                         ("pr_drum", 21.8, -8.6, 0), ("pr_drum", 21.7, -9.3, 50), ("pr_cone", 6.2, 17.6, 0), ("pr_cone", 13.4, 17.4, 40)):
        p.put(n, (x, 0, z), yaw)
    p.put("pr_crate_orange", (10.1, 1.25, 25.2), 12, scale=0.8).put("pr_crate_white", (-7.0, 1.25, 20.1), -9, scale=0.8).put("pr_crate_green", (-14.9, 1.25, 20.9), 6, scale=0.7)
    m = Mesh()
    flat = rx(-90)
    line = lambda x0, x1, z0, z1, mat="yellow", c=0.85: m.slab(mat, x0, x1, 0.001, 0.007, z0, z1, bevel=0, color=c, skip="-y")

    def bay(x0, x1, z0, z1, name):
        """Painted box with open sides at its corners, and its name along the edge nearest the pad."""
        for a, b_ in ((x0, x0 + 0.1), (x1 - 0.1, x1)):
            line(a, b_, z0, z1, "paint_white", 0.75)
        for a, b_ in ((z0, z0 + 0.1), (z1 - 0.1, z1)):
            line(x0, x1, a, b_, "paint_white", 0.75)
        m.text("paint_white", name, 0.55, (x0 + 0.3, 0.004, z0 - 0.2), flat, 0.0015, align="l", color=0.75)
    bay(8.4, 12.0, 24.1, 27.7, "IN")
    bay(-8.8, -5.4, 18.9, 22.7, "OUT")
    bay(-16.2, -12.6, 19.0, 22.7, "ORE")
    bay(19.9, 22.2, -10.0, -4.0, "HULL")
    # the edge of the pad: yellow and black, broken where the walkways cross it
    for x in (-12.6, 18.6):
        for i in range(42):
            if x < 0 and 12 < i < 16:
                continue
            line(x - 0.2, x + 0.2, -29 + i, -28.5 + i)
            line(x - 0.2, x + 0.2, -28.5 + i, -28 + i, "black", 1.0)
    for i in range(31):
        if not 11 <= i <= 14:
            line(-12.4 + i, -11.9 + i, 12.8, 13.2)
            line(-11.9 + i, -11.4 + i, 12.8, 13.2, "black", 1.0)
    m.text("yellow", "KEEP CLEAR", 0.9, (10.6, 0.004, 14.6), flat, 0.0015, color=0.85, track=0.1)
    m.text("yellow", "KEEP CLEAR", 0.9, (-13.4, 0.004, -8), flat @ rz(90), 0.0015, color=0.85, track=0.1)
    for x, z, a in ((0, 22, 0), (0, 28, 0), (-10, 14, 90), (-20.0, 14, 0)):  # arrows to the locks
        if x != -20:
            m.prism("paint_white", [(-0.12, 0.9), (0.12, 0.9), (0.12, 0), (0.42, 0), (0, -0.8), (-0.42, 0), (-0.12, 0)], 0.004, (x, 0.003, z), ry(180 + a), color=0.75, bottom=False)
    for x in (-8, 0, 8, 16):  # rings to lash a ship to, let into the deck in dished plates
        for z in (-26, -18, -10, -2, 6):
            if abs(x) > 1 or z not in (-10, -2):
                m.lathe("steel_dark", [(0.24, 0.001), (0.22, 0.012), (0.17, 0.012), (0.15, 0.003), (0, 0.003)], (x, 0, z), seg=20, crease=40)
                m.tube("steel_satin", [(x + 0.09 * math.cos(t), 0.014, z + 0.09 * math.sin(t)) for t in np.linspace(0, 6.283, 15)], 0.011, 6, caps=False)
                m.box("steel_satin", (0.05, 0.03, 0.05), (x, 0.012, z - 0.09), bevel=0.004)
    m.box("timber_dark", (1.3, 0.3, 0.3), (-20, 0.45, -20.9), bevel=0.02)  # buffer stop
    for s in (-1, 1):
        m.beam("steel_dark", (-20 + s * 0.45, 0.02, -20.6), (-20 + s * 0.45, 0.62, -20.75), 0.12)
        m.beam("steel_dark", (-20 + s * 0.45, 0.02, -21.9), (-20 + s * 0.45, 0.52, -20.9), 0.1)
    m.collide((1.3, 0.65, 1.0), (-20, 0.33, -21.1))
    p.own_mesh("deck_marks", m, shadow=False)
    p.point("term_fuel", "terminal", (-13.9, 0, 2), 1.6, label="Fuel")
    p.point("term_repair", "terminal", (20.0, 0, 1.0), 1.6, label="Repair")
    p.spawn("ship_pad_1", (3, 0, -8), 0)
    p.volume("pad_1", "pad", (3, 5, -8), (30, 10, 42))
    p.volume("lane_shaft_one", "keep_clear", (0, AXIS, -52), (44, 40, 40))


# ---------------------------------------------------------------- rooms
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
    p.put("bw_drill", (-19.7, 0, 80.75), 180)
    for x, z in ((-20, 50), (-20, 66), (20, 50), (20, 66)):
        room_lamp(p, "bw_node_rock_4" if (x, z) == (-20, 66) else "bw_node_4", (x, 0, z))
        p.light((x, 3.1, z), WARM_LIGHT, 3.2, 9, far=60)
    doorway(p, "door_lock_out", (0, 0, BACK + 0.45), 0, "white_panel")
    doorway(p, "door_lock_in", (0, 0, 39.3), 0, "orange_panel")
    doorway(p, "door_freight_out", (-20, 0, BACK + 0.45), 0, "white_panel")
    doorway(p, "door_freight_in", (-20, 0, 39.5), 0, "yellow")
    for x in (0, -20):
        p.light((x, 2.3, 36), "#FFE3C0", 1.8, 6, far=40)
    # the track stops short of both airlock doors: loose lengths are dropped in when a cart comes through
    for z in (34.4, 37.5):
        p.put("bw_rail_4", (-20, 0, z), scale=(1, 1, 0.775))
    for i in range(10):
        p.put("bw_rail_4", (-20, 0, 41.95 + 4.0 * i))
    p.put("bw_cart", (-20, 0, 77.6)).put("bw_cart", (-20.0, 0, 68.2))
    p.put("bw_rocks", (-22.9, 0, 69.2), 60).put("bw_rocks", (-17.2, 0, 63.1), -40)
    p.put("pr_drum", (-17, 0, 69)).put("pr_drum", (-17.1, 0, 68.2), 40)
    m = Mesh()

    def board(text, at, yaw, size=0.17, mat="timber_pale", ink="black"):
        m.merge(B.sign(text, size=size, mat=mat, ink=ink), at, ry(yaw))
    board("KITCHEN", (-16.1, 3.5, 50), -90)
    board("STORES", (-23.9, 3.5, 50), 90)
    board("SHAFT ONE", (-20, 3.5, 46.1), 0)
    board("THE FACE", (-20, 3.5, 69.9), 180)
    board("KITCHEN", (16.1, 3.5, 50), 90)
    board("GUESTS", (20, 3.5, 46.1), 0)
    board("KITCHEN", (16.1, 3.5, 66), 90)
    board("FAMILY ROOMS", (7.78, 3.55, 50), -90)
    board("FAMILY ROOMS", (7.78, 3.55, 66), -90)
    board("STORES", (-7.78, 3.55, 50), 90)
    board("THE FACE", (-7.78, 3.55, 66), 90)
    board("SHAFT ONE", (0, 3.42, 40.35), 0)
    board("TOWER", (0, 7.35, 40.35), 0)
    board("PUMP ROOM. OUT OF USE", (-23.9, 3.5, 66), 90, 0.12, "red", "paint_white")
    board("MIND YOUR HEAD", (-20, 2.62, 54.35), 180, 0.1, "yellow")
    board("MIND YOUR HEAD", (-20, 2.62, 70.35), 180, 0.1, "yellow")
    # an air main and a water pipe along the freight side, high on the wall. Each end turns into the rock through a collar
    for x, y, mat, r in ((-21.42, 2.12, "orange_panel", 0.06), (-21.47, 1.92, "steel_satin", 0.038)):
        for z0, z1 in ((40.6, 45.2), (54.8, 61.2), (70.8, 80.6)):
            e = 0.16
            bend = lambda z, k: [(x - 0.75, y, z), (x - e, y, z)] + [(x - e + e * math.sin(a), y, z + k * e * (1 - math.cos(a))) for a in np.linspace(0.2, math.pi / 2, 7)]
            m.tube(mat, bend(z0, 1) + bend(z1, -1)[::-1], r, 18)
            for z in (z0, z1):  # a collar of mortar where it goes into the rock
                m.rod("concrete", (x - e - 0.4, y, z), (x - e + 0.01, y, z), r + 0.028, seg=22, caps=True)
            for z in np.arange(z0 + 0.7, z1 - 0.3, 1.8):  # saddle clamps on brackets
                m.rod("steel_dark", (x, y, z - 0.02), (x, y, z + 0.02), r + 0.008, seg=20, caps=True)
                m.box("steel_dark", (0.8, 0.03, 0.036), (x - 0.4 - r, y, z), bevel=0.003)
            for z in np.arange(z0 + 1.6, z1 - 0.5, 3.6):  # joints
                if r > 0.05:
                    pb.flange(m, (x, y, z), 0, r, 6, mat, 0.012, 0.03, tilt=rx(90))
                else:
                    m.rod(mat, (x, y, z - 0.03), (x, y, z + 0.03), r + 0.01, seg=6, caps=True)
    # a tap off the air main for the drill's hose, at the face
    m.rod("steel_satin", (-21.42, 2.12, 79.3), (-21.2, 2.0, 79.3), 0.025, seg=14)
    m.box("steel_satin", (0.07, 0.07, 0.08), (-21.2, 1.99, 79.3), rz(28), bevel=0.01, color="#C9A25A")
    m.box("enamel", (0.02, 0.02, 0.13), (-21.17, 2.045, 79.33), rz(28), bevel=0.004, color="#9A3B2C")
    pb.tubes(m, "rubber", [(-21.18, 1.97, 79.3), (-21.12, 1.7, 79.32), (-21.2, 0.9, 79.6), (-21.2, 0.2, 80.0), (-21.18, 0.032, 80.4), (-21.1, 0.03, 80.86), (-20.94, 0.028, 81.05)], 0.02, 12, 7)
    m.rod("steel_clean", (-21.0, 0.028, 80.99), (-20.89, 0.028, 81.1), 0.027, seg=18, caps=True, color="#C9A25A")
    pb.grain(m)
    p.own_mesh("signs", m, solid=False)


def kitchen(p):
    for i in range(7):
        p.put("bw_hall_doors" if i in (2, 6) else "bw_hall_a" if i % 2 else "bw_hall_b", (0, 0, 42 + 4 * i))
    p.put("bw_hall_end_doors", (0, 0, 40))       # the far end has the way to the ship hall: `hangars`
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
        m.tube("rubber", c, 0.012, 8)
        for s in (-1, 1):  # eye plates in the wall
            m.box("steel_dark", (0.3, 0.1, 0.1), (s * 8.03, 5.2, z), bevel=0.004)
            m.sphere("steel_satin", 0.03, (s * 7.88, 5.2, z), seg=14, rings=8)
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
    # hangings on the walls: quilts on poles, the poles on pegs let into the rock
    for i, (x, z) in enumerate(((-7.93, 58), (7.93, 58), (7.93, 45.95))):
        k = 1 if x > 0 else -1
        q = Mesh()
        B.quilt(q, 2.6, 1.9, np.zeros(3), rx(90), B.QUILTS[i], 0.3, i)
        m.merge(q, (x, 2.55, z), ry(-90 * k))
        m.rod("timber_dark", (x - 0.012 * k, 3.53, z - 1.42), (x - 0.012 * k, 3.53, z + 1.42), 0.022, seg=14, caps=True)
        for e in (-1, 1):
            m.sphere("timber_dark", 0.036, (x - 0.012 * k, 3.53, z + e * 1.44), seg=14, rings=8)
            m.box("timber_dark", (0.4, 0.05, 0.04), (x + 0.16 * k, 3.5, z + e * 1.36), bevel=0.004)
        for e in range(9):  # tape loops
            m.box("cloth", (0.05, 0.06, 0.05), (x - 0.012 * k, 3.527, z - 1.2 + 0.3 * e), bevel=0.004, color="#C9B295")
    # the house's own notices, by the way in
    pb.notice_board(m, (-3.3, 1.78, 40.0), 0, ("b_miner", "b_soup", "b_map", "b_wed", "b_lamp", "b_birth", "b_ore", "b_school", "b_find", "b_cards", "b_quilt", "b_year", "b_listen"))
    # growing things, where the lamps reach them
    for i, (at, r, h, reach) in enumerate((((7.3, 0, 56.95), 0.27, 0.42, 0.75), ((-7.3, 0, 59.0), 0.3, 0.46, 0.85), ((-7.35, 0, 56.95), 0.2, 0.32, 0.5), ((5.9, 4.0, 40.7), 0.2, 0.3, 0.55))):
        pb.planter(m, at, 40 * i, r, h, reach, i + 1, 26, ("#A65E3C", "#4B6076", "#B8923A", "#A65E3C")[i])
        m.collide((2 * r, h + 0.3, 2 * r), np.add(at, (0, h / 2 + 0.15, 0)))
    # the corner by the stove-side door where people sit about: a low table with a game left half played
    c = np.array([5.3, 0, 46.75])
    pb.stool_table(m, c + [0, 0.015, 0], 0, 0.36, 0.5)
    m.collide((0.6, 0.5, 0.6), c + [0, 0.25, 0])
    t = c + [0, 0.515, 0]
    m.box("timber_dark", (0.3, 0.014, 0.3), t + [-0.02, 0.007, 0], ry(12), bevel=0.003)
    for i in range(6):
        for k in range(6):
            o = ry(12) @ np.array([(i - 2.5) * 0.045, 0.0145, (k - 2.5) * 0.045]) + t + [-0.02, 0, 0]
            m.box("timber_pale" if (i + k) % 2 else "timber", (0.044, 0.001, 0.044), o, ry(12), bevel=0)
            if (i * 7 + k * 5) % 6 == 0 and (k < 2 or k > 3):
                m.lathe("enamel", [(0, 0), (0.016, 0), (0.016, 0.008), (0.013, 0.01), (0, 0.01)], o + [0, 0.0005, 0], seg=18, color="#8A3A2C" if k < 2 else "#E4DDD2", crease=40)
    pp.mug(m, t + [0.23, 0, 0.12], 30, "#2F5A5C")
    pp.mug(m, t + [-0.2, 0, -0.2], 200, "#B9502A")
    pb.grain(m)
    p.own_mesh("kitchen_dressing", m)
    p.put("bw_range", (0, 0, 67.9), 180)
    p.put("bw_sink", (-4.15, 0, 67.95), 180).put("bw_shelves_short", (-6.55, 0, 67.9), 180)
    for x in (-3.1, 3.1):
        for z in (53.6, 57.7, 61.8):
            p.put("bw_table_4b" if (x > 0) == (z == 57.7) else "bw_table_4", (x, 0, z), 90 if x < 0 else -90)
            for s in (-0.78, 0.78):
                p.put("bw_bench_4", (x + s, 0, z), 90)
    for x, z, a in ((6.15, 46.4, -70), (4.5, 46.25, 60), (5.7, 47.65, -155)):
        p.put("bw_chair", (x, 0, z), a)
    p.put("bw_rug", (5.2, 0, 46.6), 20)
    p.put("bw_hooks", (3.4, 0, 40.0))
    p.put("pr_bench", (3.4, 0, 40.5))
    p.put("bw_terminal", (-5.4, 0, 40.7))
    for z, n in ((54.0, "bw_shelves_low"), (62.0, "bw_shelves_low_b")):  # between the posts, under nothing
        for s in (-1, 1):
            p.put(n if s < 0 else {"bw_shelves_low": "bw_shelves_low_b"}.get(n, "bw_shelves_low"), (s * 7.95, 0, z), -90 * s)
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
    d = Mesh()  # the desk: a timber top on three pedestals, five screens on a rail, and what the watch needs to hand
    d.box("timber", (6.4, 0.045, 0.74), (0, 4.7825, 33.12), bevel=0.008)
    d.box("timber_dark", (6.4, 0.07, 0.03), (0, 4.73, 33.475), bevel=0.004)
    for x in (-2.9, 0, 2.9):
        d.box("sign_green", (0.5, 0.68, 0.62), (x, 4.42, 33.1), bevel=0.006)
        d.box("black", (0.46, 0.08, 0.56), (x, 4.04, 33.1), bevel=0)
        for k in range(3):
            d.box("sign_green", (0.46, 0.2, 0.02), (x, 4.2 + 0.215 * k, 33.415), bevel=0.004, color=0.85)
            d.box("steel_clean", (0.12, 0.012, 0.012), (x, 4.23 + 0.215 * k, 33.45), bevel=0.003, color="#C9A25A")
            for e in (-0.05, 0.05):
                d.box("steel_clean", (0.012, 0.012, 0.025), (x + e, 4.23 + 0.215 * k, 33.435), bevel=0, color="#C9A25A")
        d.collide((0.5, 0.78, 0.62), (x, 4.4, 33.1))
    d.box("steel_dark", (6.2, 0.5, 0.02), (0, 4.5, 32.83), bevel=0)  # modesty panel, with the cables behind it
    d.collide((6.4, 0.1, 0.74), (0, 4.76, 33.12))
    d.rod("steel_satin", (-2.75, 4.89, 32.86), (2.75, 4.89, 32.86), 0.018, seg=16, caps=True)
    for i, (x, show) in enumerate(((-2.2, "burrow_air"), (-1.1, "burrow_power"), (0, "burrow_tower"), (1.1, "burrow_lane"), (2.2, "burrow_beds"))):
        q = ry(-9 * (i - 2)) @ rx(-16)
        c = np.array([x, 5.05, 32.93])
        d.rod("steel_satin", (x, 4.8, 32.86), (x, 4.93, 32.86), 0.016, seg=14)
        d.cyl("steel_dark", 0.05, 0.012, (x, 4.805, 32.86), seg=24, bevel=0.002)
        d.box("steel_dark", (0.12, 0.1, 0.05), (x, 4.95, 32.875), bevel=0.006)
        d.box("steel_dark", (0.8, 0.44, 0.045), c, q, bevel=0.01)
        for e in (-1, 1):
            d.box("steel_dark", (0.03, 0.44, 0.02), c + q @ np.array([e * 0.385, 0, 0.028]), q, bevel=0.004)
            d.box("steel_dark", (0.74, 0.03, 0.02), c + q @ np.array([0, e * 0.205, 0.028]), q, bevel=0.004)
        page(d, show, (0.74, 0.38), c + q @ np.array([0, 0, 0.0235]), q)
    # keys, a speaking tube with its switch, the bell for the deck, the log, tea
    for x in (-1.0, 1.05):
        d.box("plastic", (0.44, 0.02, 0.16), (x, 4.8155, 33.27), bevel=0.005, color="#3A3E41")
        for i in range(13):
            for k in range(4):
                d.box("plastic", (0.026, 0.008, 0.026), (x - 0.186 + 0.031 * i, 4.829, 33.22 + 0.033 * k), bevel=0.002, color="#B5602F" if (i, k) == (12, 3) else "#C9C0AF")
    d.cyl("steel_dark", 0.06, 0.02, (0.45, 4.805, 33.2), seg=28, bevel=0.005)
    d.tube("steel_clean", smooth_path([(0.45, 4.82, 33.2), (0.45, 4.95, 33.19), (0.45, 5.03, 33.24), (0.45, 5.05, 33.31)], 6), 0.007, 10)
    d.lathe("black", [(0, 0), (0.016, 0), (0.026, 0.02), (0.028, 0.055), (0.018, 0.075), (0, 0.08)], (0.45, 5.05, 33.30), rx(80), seg=22, crease=60)
    d.cyl("plastic", 0.013, 0.01, (0.45, 4.825, 33.235), seg=16, color="#9A3B2C")
    d.lathe("steel_clean", [(0, 0), (0.055, 0), (0.058, 0.008), (0.052, 0.012), (0.046, 0.034), (0.022, 0.052), (0, 0.056)], (-0.45, 4.805, 33.25), seg=28, color="#C9A25A", crease=50)
    d.cyl("steel_clean", 0.007, 0.018, (-0.45, 4.86, 33.25), seg=14)
    pp.clipboard(d, (0.05, 4.805, 33.27), 8, "bur_arrivals")
    pp.mug(d, (-1.6, 4.805, 33.25), 40, "#B9502A")
    pb.reading_lamp(d, (2.95, 4.95, 32.86), 0)
    d.box("steel_dark", (0.06, 0.2, 0.02), (2.95, 4.9, 32.85), bevel=0.004)
    pb.lantern(d, (-2.95, 4.805, 33.1), 30)
    pb.grain(d)
    p.own_mesh("tower_desk", d)
    for x in (-1.4, 1.5):
        p.put("bw_chair", (x, 4, 34.0), 180 + 12 * x)
    p.put("bw_shelves_low", (-3.95, 4, 34.75), 90)
    p.light((0, 6.9, 34.8), WARM_LIGHT, 1.2, 6, far=80)
    p.light((0, 6.4, 38), WARM_LIGHT, 1.0, 5, far=40)
    p.probe((0, 5.8, 34.6), (8.4, 4, 4.4), "#A08468", 0.45)
    p.point("term_tower", "terminal", (0, 4, 34.0), 1.6, label="Tower")


def homes(p):
    underfloor(p, -36, 34, 33, 83)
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
    p.put("bw_dresser", (17.6, 0, 53.92), 180).put("bw_shelves_home", (22.7, 0, 69.95), 180)
    p.put("bw_rug", (20, 0, 50), 45).put("bw_rug", (20, 0, 66), 0)
    for i, (x, z, yaw) in enumerate(((19.2, 42.2, 180), (20.8, 42.2, 180), (19.2, 41.0, 180), (20.8, 41.0, 180)), 1):
        p.spawn(f"guest_{i}", (x, 0.02, z), yaw)


def stores_and_pump(p):
    p.put("bw_room_8", (-30, 0, 50), 90)
    p.put("bw_counter", (-31.2, 0, 50), 90)
    for z, n in ((47.55, "bw_shelves_b"), (50, "bw_shelves"), (52.45, "bw_shelves_c")):
        p.put(n, (-33.95, 0, z), 90)
    p.put("bw_shelves_clinic", (-29.4, 0, 46.05), 0).put("bw_shelves_b", (-29.4, 0, 53.95), 180)
    for n, x, z, a in (("pr_crate_green", -27.0, 47.0, 4), ("pr_crate_orange", -27.0, 53.0, -5), ("pr_drum", -26.9, 48.3, 0)):
        p.put(n, (x, 0, z), a)
    p.put("pr_crate_white", (-27.0, 1.25, 53.0), 8, scale=0.6)
    for z in (48.4, 51.6):
        room_lamp(p, "bw_room_8", (-30, 0, 50), 90, 50 - z, -0.4)
    p.light((-29.6, 3.1, 50), WARM_LIGHT, 3.0, 9, far=50)
    p.probe((-30, 2.2, 50), (8.6, 4.8, 8.6), "#A08468", 0.5)
    p.point("term_shop", "terminal", (-30.3, 0, 50), 1.6, label="Stores")
    # the pump room, where somebody has been living quietly
    p.put("bw_room_rock_6", (-31, 0, 66), 90)
    doorway(p, "door_pump", (-25, 0, 66), 90, "rust")
    p.put("bw_pump", (-31.4, 0, 64.0), 0)
    p.put("pr_crate_teal", (-29.0, 0, 68.2), 12, scale=0.7)
    m = Mesh()
    pb.cot(m, (-33.35, 0, 67.2), -90)
    m.collide((0.9, 0.6, 2.0), (-33.35, 0.3, 67.2))
    c = np.array([-29.0, 0.877, 68.2])  # a crate for a table: soup, a lantern, and a plan of the tunnels
    m.lathe("enamel", [(0, 0), (0.04, 0), (0.044, 0.008), (0.08, 0.034), (0.09, 0.056), (0.087, 0.057), (0.076, 0.036), (0, 0.03)], c + [0.24, 0, 0.12], seg=28, color="#B5602F", crease=60)
    m.lathe("skin_fruit", [(0.078, 0.04), (0, 0.042)], c + [0.24, 0, 0.12], seg=22, color="#8A4A22", crease=80)
    m.beam("steel_clean", c + [0.26, 0.044, 0.12], c + [0.35, 0.075, 0.06], 0.009, 0.0025)
    pb.lantern(m, c + [0.12, 0, 0.29], 40)
    pb.island_plan(m, c + [-0.12, 0, -0.08], 20)
    pb.loaf(m, c + [-0.12, 0, 0.27], 8, 0.2, scale=0.8)
    m.merge(pb.boots(), (-32.55, 0, 66.2), ry(75))
    pb.folded(m, (-33.5, 0, 65.55), 95, 0.34, 0.28, 3, ("#4C5A66", "#8A6A4C", "#6E3B2C"))
    pb.sack(m, (-33.4, 0, 64.9), 70, 0.4, 0.5, 0.26, "", "#5B5F4E", 3)
    m.collide((0.36, 0.5, 0.42), (-33.4, 0.25, 64.9))
    pb.grain(m)
    p.own_mesh("pump_dressing", m)
    p.light((-29.4, 1.7, 67.4), "#FFB468", 3.2, 7.5, far=40)
    p.probe((-31, 1.9, 66), (6.6, 4, 6.6), "#6E5E50", 0.35)
    p.point("bed_pump", "bed", (-32.3, 0, 67.2), 1.2, label="Rest")


# ---------------------------------------------------------------- the ship hall and the hangars
LOBBY_W, LOBBY_D, LOBBY_Z = 20.0, 16.0, 76.4   # the ship hall, dug behind the kitchen: width, depth, middle
DOOR_X = 5.0                                   # the way into it, beside the range
STACK = (0.0, 44.0, 170.0)                     # origin of the stack of hangars. At this height ships find their way in from the far side
WAYS = (-16.0, 16.0)                           # the two covered ways run from the rock to posts of its frame
WAY_R = 2.9                                    # their half width


def end_wall(m):
    """The kitchen's far wall, with a wide arch through to the ship hall. In the place's own axes."""
    arch = B.arch(1.7, 3.3)
    out = np.vstack([[(10.4, 0), (10.4, 8.8), (-10.4, 8.8), (-10.4, 0)], (arch + [DOOR_X, 0])[::-1]])
    B.upright(m, B.WASH[0], out, 0.4, (0, 0, 68.0), color=np.array(B.WASH[1]) * 0.9)
    B.wall_boxes(m, -10.4, 10.4, 0, 8.8, [(DOOR_X - 1.72, DOOR_X + 1.72, 0, 3.3)], 68.0, 68.4)
    for z, k in ((67.95, 0), (68.45, 1)):
        g = Mesh()
        B.hoop(g, arch, 0.4, 0.34, 0.06, seed=9 + k)
        m.merge(g, (DOOR_X, 0, z))
    m.slab("timber_dark", DOOR_X - 1.75, DOOR_X + 1.75, -0.04, 0.004, 67.9, 68.5, bevel=0)  # the sill
    m.collide((3.6, 0.3, 0.8), (DOOR_X, -0.15, 68.2))
    m.merge(B.sign("SHIPS AND LIFTS", size=0.2), (DOOR_X, 3.95, 67.9), ry(180))
    m.merge(B.sign("KITCHEN", size=0.2), (DOOR_X, 3.95, 68.5))


def way(m, a, b, seed):
    """A length of covered way from `a` to `b`: mismatched plates on orange hoops, and the air main and the water along it."""
    rng = np.random.default_rng(seed)
    a, b = np.asarray(a, float), np.asarray(b, float)
    L = np.linalg.norm(b - a)
    n, r = round(L / 3.0), WAY_R
    step, side = L / n, 2 * r * math.tan(math.pi / 8)
    g = Mesh()
    for i in range(n):
        z = step * (i + 0.5) - L / 2
        for k in range(8):
            q = rz(45 * k)
            mat = B.SEGMENTS[rng.integers(len(B.SEGMENTS))]
            g.box(mat, (0.3, side + 0.06, step - 0.12), q @ np.array([r, 0, 0]) + [0, 0, z], q, bevel=0.06, color=0.75 + 0.25 * rng.random())
        if i % 3 == 1:
            for s in (-1, 1):
                g.box("lamp_warm", (0.06, 0.5, 1.2), (s * (r + 0.17), 0.2, z), bevel=0)
    for i in range(n + 1):
        z = step * i - L / 2
        for k in range(8):
            q = rz(45 * k)
            g.box("orange_panel" if i % 2 == 0 else "steel_dark", (0.5, side + 0.35, 0.4), q @ np.array([r + 0.1, 0, 0]) + [0, 0, z], q, bevel=0.05)
    for s, mat, k in ((-1, "orange_panel", 0.32), (1, "steel", 0.22)):
        g.rod(mat, (s * 1.6, r + 0.55, -L / 2), (s * 1.6, r + 0.55, L / 2), k, seg=12)
        for i in range(1, n, 2):
            g.box("steel_dark", (0.25, 0.7, 0.3), (s * 1.6, r + 0.15, step * i - L / 2), bevel=0.02)
    g.collide((2 * r + 0.5, 2 * r + 0.5, L), (0, 0, 0))
    m.merge(g, (a + b) / 2, facing((b - a) / L))


def covered_way(m, x):
    """One way out of the back of the rock to the stack's frame, with the family collar where it leaves the stone."""
    y, z1 = STACK[1] - 5.0, STACK[2] - array.BACK + 0.3
    out = surface((x, y, 220.0), (0, 0, -1))[0][2]
    way(m, (x, y, out - 14.0), (x, y, z1), int(x) + 100)
    g = Mesh()
    B.mouth(g, WAY_R + 0.5, 50 + int(x), 2.0, 6.5)
    m.merge(g, (x, y, out + 0.3), ry(180))
    for s in (-1, 1):       # struts from the rock up to it
        m.beam("steel_dark", (x + s * 2.0, y - WAY_R - 9.0, out - 7.0), (x + s * 2.0, y - WAY_R, z1 - 6.0), 0.7)


def ship_hall(p):
    """Lifts, ship desks and where people arrive: a hall hewn behind the kitchen, whitewashed, with timber ties under its vault."""
    x1, z0, z1 = LOBBY_W / 2, LOBBY_Z - LOBBY_D / 2, LOBBY_Z + LOBBY_D / 2
    shell = Mesh()
    B.room(shell, LOBBY_W, LOBBY_D, "", 4.2, 1.6, 31, skip="n")
    m = Mesh()
    m.merge(shell, (0, 0, LOBBY_Z))
    end_wall(m)
    ties = (72.4, 76.4, 80.4)
    for z in ties:  # a post up each wall and a tie beam over, with strapped ends
        m.box("timber_dark", (2 * x1, 0.24, 0.22), (0, 4.06, z), bevel=0.02)
        for s in (-1, 1):
            m.box("timber_dark", (0.24, 3.95, 0.24), (s * (x1 - 0.12), 1.975, z), bevel=0.02)
            m.beam("timber_dark", (s * (x1 - 0.2), 3.1, z), (s * (x1 - 1.1), 3.96, z), 0.14)
            m.box("steel_dark", (0.34, 0.3, 0.26), (s * (x1 - 0.14), 4.06, z), bevel=0.01)
            m.collide((0.26, 4.2, 0.26), (s * (x1 - 0.12), 2.1, z))
        for x in (-5.5, 0.0, 5.5):
            m.tube("rubber", [(x, 3.96, z), (x, 3.5, z)], 0.012, 6)
    # the ways the air and water go, high over the lifts
    for y, r, mat in ((3.72, 0.16, "orange_panel"), (3.4, 0.08, "steel_satin")):
        m.rod(mat, (-x1, y, z1 - 0.35), (x1, y, z1 - 0.35), r, seg=14)
        for x in np.arange(-8.4, 8.5, 2.4):
            m.box("steel_dark", (0.07, 2 * r + 0.08, 0.4), (x, y, z1 - 0.2), bevel=0.004)
    # the front wall: the family's notices, quilts, and a bench to wait on
    pb.notice_board(m, (-1.6, 1.75, z0), 0, ("b_map", "b_soup", "b_miner", "b_find", "b_cards", "b_year", "b_lamp", "b_wed"))
    for i, x in ((0, -6.4), (1, 1.4)):
        q = Mesh()
        B.quilt(q, 1.9, 1.5, np.zeros(3), rx(90), B.QUILTS[i + 1], 0.3, i)
        m.merge(q, (x, 2.25, z0 + 0.06))
        m.rod("timber_dark", (x - 1.05, 3.03, z0 + 0.07), (x + 1.05, 3.03, z0 + 0.07), 0.022, seg=12, caps=True)
        for s in (-1, 1):
            m.box("timber_dark", (0.05, 0.05, 0.12), (x + s * 1.0, 3.03, z0 + 0.04), bevel=0.004)
    m.merge(B.sign("SHIP DESKS", size=0.15), (-x1 + 0.06, 2.75, 72.4 + 2.0), ry(90))
    m.merge(B.sign("SHIP DESKS", size=0.15), (x1 - 0.06, 2.75, 72.4 + 2.0), ry(-90))
    for i, (x, z, r, h) in enumerate(((-9.35, 69.05, 0.34, 0.5), (9.4, 69.0, 0.3, 0.46), (-9.4, 83.6, 0.3, 0.44), (9.4, 83.6, 0.34, 0.5))):
        pb.planter(m, (x, 0, z), 40 * i, r, h, 0.7, i + 11, 26, ("#A65E3C", "#4B6076", "#B8923A", "#A65E3C")[i])
        m.collide((2 * r, h + 0.3, 2 * r), (x, h / 2 + 0.15, z))
    pb.grain(m)
    p.own_mesh("ship_hall", m)
    for x in (-6.4, -2.6, 1.0):
        p.put("pr_bench", (x, 0, z0 + 0.4))
    for n, x, z, a in (("pr_crate_green", -9.35, 81.9, 4), ("pr_crate_orange", -8.35, 83.7, -6), ("pr_crate_teal", 9.35, 81.9, -3), ("pr_drum", 8.4, 83.8, 0)):
        p.put(n, (x, 0, z), a)
    p.put("bw_rug", (0, 0, 77.4), 0).put("bw_rug", (DOOR_X, 0, 70.6), 90)
    for i, z in enumerate(ties):
        for x in (-5.5, 0.0, 5.5):
            p.put("bw_lamp", (x, 3.5, z), 40 * i)
        for x in (-5.5, 5.5):
            p.light((x, 3.2, z), WARM_LIGHT, 3.2, 10, far=60, shadow=i == 1)
        p.light((0, 4.9, z), WARM_LIGHT, 1.8, 8, far=60)
    p.light((0, 2.9, 79.6), "#FFE3C0", 2.0, 7, far=50)
    p.probe((0, 2.9, LOBBY_Z), (LOBBY_W + 0.6, 6.2, LOBBY_D + 0.6), "#A08468", 0.5)
    underfloor_y = Mesh().box("black", (LOBBY_W + 2, 0.05, LOBBY_D + 1), (0, -0.46, LOBBY_Z), bevel=0, skip="-x+x-z+z")
    p.own_mesh("underfloor_hall", underfloor_y, solid=False, shadow=False)
    p.volume("gravity_ship_hall", "gravity", (0, 3.2, LOBBY_Z + 0.1), (LOBBY_W, 7.0, LOBBY_D + 1.2), (0, -9.81, 0))
    p.volume("interior_ship_hall", "interior", (0, 3.2, LOBBY_Z + 0.1), (LOBBY_W, 7.0, LOBBY_D + 1.2))


def hangars(p):
    """The ship hall, its lifts and desks, and the stack of hangars off the back of the rock."""
    ship_hall(p)
    array.stack(p, STACK, 180)
    m = Mesh()
    for x in WAYS:
        covered_way(m, x)
    y = STACK[1] - 5.0
    for z in (148.0, 158.0):  # the two braced to each other
        m.beam("steel_dark", (WAYS[0] + 3, y, z), (WAYS[1] - 3, y, z), 0.6)
    m.beam("steel", (WAYS[0] + 3, y, 148.0), (WAYS[1] - 3, y, 158.0), 0.3)
    p.own_mesh("covered_ways", m)
    z = LOBBY_Z + LOBBY_D / 2 - array.DEEP - 0.05
    array.lifts(p, (0, 0, z), 180, n=5)
    for n, (s, dz) in enumerate([(s, dz) for s in (-1, 1) for dz in (70.4, 74.4, 78.4)], 1):
        array.desk(p, n, (s * (LOBBY_W / 2 - 0.08), 0, dz), -90 * s)
    array.arrive(p, [(-3.0 + 1.2 * (n % 6), 0.02, 73.0 + 1.4 * (n // 6), 180) for n in range(12)])


@pb.thrift(0.0012, 0.0035)
def build():
    p = Place("burrow", [STATION, BURROW, B.GOODS, array.KIT, concourse.KIT])
    homes(p)       # first, so that the first spawn is a guest bed
    outside(p)
    shaft(p)
    deck_dressing(p)
    tunnels(p)
    kitchen(p)
    tower(p)
    stores_and_pump(p)
    hangars(p)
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
    p.view("lifts", (3.5, 1.65, 70.6), (-1.5, 1.4, 82), 82)
    p.view("stack", (-300, 140, 300), (0, 40, 130), 60)
    return p
