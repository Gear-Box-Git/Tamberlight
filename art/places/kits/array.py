"""A stack of hangars for a station in space, and what its hall needs: lifts and ship desks. docs/HANGARS.md.

    from ..kits import array
    array.stack(p, at, yaw)                 # 11 hangars and the frame that carries them
    array.lifts(p, at, yaw, n=4)            # a bank of lift cars in their own housing
    array.desk(p, n, at, yaw)               # one ship desk
    array.arrive(p, [(x, y, z, yaw)] * 12)  # where people appear

Every place that uses it lists `array.KIT` and `concourse.KIT` in its Place. In the stack's own axes the ships leave towards -Z, and the
backs of the hangars stand on the frame at z = 0. Its origin is under the middle of the large hangar, on a level with its floor. It reaches from
x = -124 to 124, y = -8 to 90, and z = -231 to BACK. Join the station to it at z = BACK, anywhere on POSTS and at the heights DECKS.
"""
import numpy as np

from ..kit.mesh import Mesh, rx, ry
from ..kit.place import Kit
from . import concourse as cc
from . import hullwork as hw

KIT = Kit("array_parts")
BACK = 8.0
# mark: (from its floor's middle to its back, [(x, y) of each])
ROWS = {"hangar": (35.6, [(-80.0, 38.0), (80.0, 38.0), (-80.0, 4.0), (80.0, 4.0)]),
        "small": (19.6, [(x, 74.0) for x in (-80.0, -48.0, -16.0, 16.0, 48.0, 80.0)]),
        "large": (115.1, [(0.0, 0.0)])}
FIRST = {"hangar": 2, "small": 6, "large": 12}            # pad 1 is the station's own open one
POSTS = (-112.0, -80.0, -48.0, -16.0, 16.0, 48.0, 80.0, 112.0)
DECKS = (-5.0, 32.0, 68.0, 88.0)
IN = BACK - 1.0


def hangars():
    """(mark, number, its floor's middle) in the stack's own axes."""
    for mark, (deep, spots) in ROWS.items():
        for k, (x, y) in enumerate(spots):
            yield mark, FIRST[mark] + k, np.array([x, y, -deep])


def rack(m):
    """Two faces of posts and decks with lacing between, and a pad of cross beams behind each hangar for it to hang on."""
    lo, hi = DECKS[0], DECKS[-1]
    for x in POSTS:
        top = hi if abs(x) < 100 else DECKS[2]
        for z in (0.9, IN):
            m.box("hull_grey", (1.3, top - lo + 1.3, 1.3), (x, (top + lo) / 2, z), bevel=0.12)
        y = lo
        while y < top - 4:
            s = 1 if int(y - lo) // 8 % 2 else -1
            m.beam("steel", (x, y, 4 - s * 2.6), (x, y + 8, 4 + s * 2.6), 0.5)
            m.box("steel_dark", (0.9, 0.5, IN - 0.9), (x, y + 0.2, BACK / 2), bevel=0)
            y += 8
        m.collide((1.4, top - lo + 1.4, BACK - 0.4), (x, (top + lo) / 2, BACK / 2))
    for y in DECKS:
        a, b = (POSTS[0], POSTS[-1]) if y < hi else (POSTS[1], POSTS[-2])
        for z in (0.9, IN):
            m.box("hull_grey", (b - a + 1.3, 1.5, 1.1), ((a + b) / 2, y, z), bevel=0.12)
        m.box("steel_dark", (b - a, 0.16, 3.4), ((a + b) / 2, y + 0.55, BACK / 2), bevel=0)  # a walk along it, and the pipes under that
        for k, (mat, r) in enumerate((("steel_bright", 0.34), ("hull_orange", 0.2), ("steel_dark", 0.26), ("steel", 0.2))):
            m.rod(mat, (a, y - 0.2 - 0.1 * (k % 2), 2.2 + 1.2 * k), (b, y - 0.2 - 0.1 * (k % 2), 2.2 + 1.2 * k), r, seg=10)
        m.collide((b - a + 1.4, 1.6, BACK - 0.4), ((a + b) / 2, y, BACK / 2))
        for x in np.arange(a + 16, b, 32):
            m.box("lamp_warm", (1.2, 0.2, 0.14), (x, y + 1.0, BACK - 0.35), bevel=0)
    for y0, y1 in zip(DECKS, DECKS[1:]):
        for a, b in zip(POSTS, POSTS[1:]):
            if y1 == hi and abs(a + b) > 180:
                continue
            k = int((a + 112) // 32)
            for z in (1.0, IN - 0.1):
                lean = (k + (z > 4)) % 2
                m.beam("steel", (a, y0 if lean else y1, z), (b, y1 if lean else y0, z), 0.6)
    for k, (mark, n, at) in enumerate(hangars()):   # what each hangar hangs on, clear of its lift's back
        wide, tall = {"hangar": (40.0, 15.0), "small": (26.0, 9.0), "large": (70.0, 46.0)}[mark]
        for s in (-1, 1):
            m.box("hull_dark", (3.0, tall, 2.6), (at[0] + s * wide / 2, at[1] + tall / 2, -0.4), bevel=0.15)
            m.box("hull_orange", (3.04, 0.5, 2.3), (at[0] + s * wide / 2, at[1] + tall - 1.0, -0.4), bevel=0)
        for y in (at[1] + 0.6, at[1] + tall):
            m.box("hull_grey", (wide + 3, 1.0, 1.2), (at[0], y, 0.5), bevel=0.1)
        kind = ("radiator", "bottles", "cabinets", "pipes")[k % 4]
        hw.fit(m, kind, (at[0], at[1] + tall * 0.6, IN + 0.55), np.eye(3), 9.0, 6.0, k)
    for x in (POSTS[0], POSTS[-1]):
        m.sphere("lamp_red", 0.5, (x, DECKS[2] + 1.5, 4), seg=8, rings=4)
    for x in (POSTS[1], POSTS[-2]):
        m.sphere("lamp_red", 0.5, (x, hi + 1.5, 4), seg=8, rings=4)
    return m


hw.pieces(KIT, "ar_rack", rack(Mesh()), (0, 41, 4))


def stack(p, at, yaw=0.0):
    """The frame and the marks for its hangars. Draw what joins it to the station yourself: `joint` is a plain way to."""
    at, r = np.asarray(at, float), ry(yaw)
    hw.put_all(p, "ar_rack", at, yaw)
    for mark, n, q in hangars():
        p.spawn(f"{mark}_origin_{n}", at + r @ q, yaw)


def joint(m, a, b, wide=6.0, tall=6.0, mat="hull_white"):
    """A closed way with frames round it, from the station at `a` to the stack at `b`. Both are the middles of its ends."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    long = np.linalg.norm(b - a)
    f = (b - a) / long
    side = np.cross((0, 1, 0) if abs(f[1]) < 0.9 else (0, 0, 1), f)
    side = side / np.linalg.norm(side)
    r = np.column_stack([side, np.cross(f, side), f])
    mid = (a + b) / 2
    m.box(mat, (wide, tall, long), mid, r, bevel=0.3)
    n = max(2, round(long / 7))
    for i in range(n + 1):
        m.box("hull_grey", (wide + 0.9, tall + 0.9, 0.7), a + (b - a) * (0.02 + 0.96 * i / n), r, bevel=0.12)
    for i in range(n):
        z = long * ((i + 0.5) / n - 0.5)
        for s in (-1, 1):
            kind = ("windows", "pipes", "radiator")[(i + (s > 0)) % 3]
            hw.fit(m, kind, mid + r @ np.array([s * wide / 2, 0, z]), r @ ry(90 * s), min(6.0, long / n - 1), tall - 1, i)
    m.collide((wide + 0.8, tall + 0.8, long), mid, r)
    return m


# the lifts
PITCH, TALL = 3.0, 2.95                                  # from car to car, and how high the housing is
FRONT, REAR = cc.CAR_D / 2 + 0.235, cc.CAR_D / 2 + 0.72  # its faces, from the middle of a car
DEEP = FRONT + REAR + 0.1


def housing(m):
    """What stands round one car: a front with its doorway, sides, back and roof, a sign and a button. The car's middle is the origin, its door to +Z."""
    w, h, z = cc.DOOR_W, cc.DOOR_H, FRONT
    k = (PITCH - w) / 2
    for s in (-1, 1):
        m.box("wall_panel", (k, TALL, 0.1), (s * (w + k) / 2, TALL / 2, z + 0.05), bevel=0)
        m.box("wall_panel_dark", (k - 0.2, 1.0, 0.02), (s * ((w + k) / 2 + 0.02), 0.56, z + 0.11), bevel=0.004)
        m.box("steel_bright", (0.1, h + 0.06, 0.18), (s * (w / 2 + 0.03), (h + 0.06) / 2, z + 0.08), bevel=0.008)
        m.collide((k, TALL, 0.14), (s * (w + k) / 2, TALL / 2, z + 0.05))
        x = s * (PITCH / 2 - 0.05)
        m.box("wall_panel", (0.1, TALL, DEEP - 0.1), (x, TALL / 2, (FRONT - REAR) / 2), bevel=0)
        m.collide((0.1, TALL, DEEP - 0.1), (x, TALL / 2, (FRONT - REAR) / 2))
    m.box("wall_panel", (w, TALL - h, 0.1), (0, (TALL + h) / 2, z + 0.05), bevel=0)
    m.collide((w, TALL - h, 0.14), (0, (TALL + h) / 2, z + 0.05))
    m.box("steel_bright", (w + 0.16, 0.1, 0.18), (0, h + 0.05, z + 0.08), bevel=0.008)
    m.box("wall_panel", (PITCH, TALL, 0.1), (0, TALL / 2, -REAR), bevel=0)
    m.collide((PITCH, TALL, 0.12), (0, TALL / 2, -REAR))
    m.box("steel_dark", (PITCH, 0.12, DEEP + 0.1), (0, TALL + 0.06, (FRONT - REAR) / 2), bevel=0)
    m.collide((PITCH, 0.12, DEEP), (0, TALL + 0.06, (FRONT - REAR) / 2))
    m.box("black", (2.1, 0.44, 0.07), (0, 2.63, z + 0.13), bevel=0.012)
    m.text("sign_ink", "Hangars", 0.19, (0, 2.545, z + 0.1665), depth=0.0)
    m.box("steel_bright", (0.11, 0.22, 0.014), (w / 2 + 0.34, 1.25, z + 0.127), bevel=0.003)
    m.cyl("lamp_green", 0.024, 0.008, (w / 2 + 0.34, 1.27, z + 0.138), rx(90), seg=16, color=0.35)
    return m


def lifts(p, at, yaw=0.0, n=4, first=1):
    """A bank of `n` cars side by side along X, doors towards +Z at yaw 0 (which is out of the housing, into the hall). `at` is the floor
    in the middle of its front face. It is n * PITCH wide, DEEP deep and TALL high, and needs 2 m of free floor before it."""
    at, r = np.asarray(at, float), ry(yaw)
    for k in range(n):
        q = at + r @ np.array([(k - (n - 1) / 2) * PITCH, 0, -FRONT - 0.1])
        p.put("ar_lift", q, yaw)
        cc.add_ride(p, str(first + k), q, r, (yaw + 180) % 360, "TO YOUR HANGAR", "Go to your hangar",
                    lamps=cc.run_lamps(0.6, 0.5, 5), run=1.0)  # no shaft over this housing: the lamps stay inside it


# the desks
def ship_desk(m):
    """A ship desk to stand against a wall or on its own, its back at z = 0 and its screen towards +Z."""
    m.box("steel_dark", (1.3, 0.92, 0.46), (0, 0.46, 0.27), bevel=0.02)
    m.box("wall_panel", (1.2, 0.6, 0.02), (0, 0.5, 0.505), bevel=0.006)
    m.box("steel_bright", (1.36, 0.05, 0.58), (0, 0.945, 0.3), bevel=0.012)
    q, c = rx(-18), np.array([0, 1.34, 0.2])
    m.box("steel_dark", (1.16, 0.76, 0.07), c, q, bevel=0.015)
    m.box("screen_page", (1.06, 0.66, 0.003), c + q @ np.array([0, 0, 0.0365]), q, bevel=0)
    face = lambda x, y: c + q @ np.array([x, y, 0.0392])
    m.text("screen_ink", "Your ships", 0.06, face(-0.48, 0.22), q, 0.0, align="l")
    for k, (name, where) in enumerate((("Stray", "in store here"), ("Tern", "in store here"), ("Gannet", "Corrin Ring"))):
        y = 0.09 - 0.12 * k
        m.text("screen_ink", name, 0.042, face(-0.48, y), q, 0.0, align="l")
        m.text("screen_ink", where, 0.034, face(0.48, y), q, 0.0, align="r")
        m.box("screen_mark", (0.96, 0.003, 0.001), face(0, y - 0.035), q, bevel=0)
    m.box("steel_dark", (1.3, 2.3, 0.07), (0, 1.15, 0.035), bevel=0.01)
    m.box("black", (1.24, 0.3, 0.06), (0, 2.1, 0.1), bevel=0.01)
    m.text("sign_ink", "Call your ship", 0.12, (0, 2.045, 0.1315), depth=0.0)
    m.box("lamp_warm", (1.1, 0.012, 0.05), (0, 1.94, 0.1), bevel=0, color=0.5)
    m.collide((1.36, 2.3, 0.56), (0, 1.15, 0.28))
    return m


KIT.add("ar_lift", housing(Mesh()), 160)
KIT.add("ar_desk", ship_desk(Mesh()), 120)


def desk(p, n, at, yaw=0.0):
    """Ship desk `n`, its back at `at` and its screen towards +Z at yaw 0. Leave 1.2 m of free floor before it."""
    at, r = np.asarray(at, float), ry(yaw)
    p.put("ar_desk", at, yaw)
    p.point(f"term_call_{n}", "terminal", at + r @ np.array([0, 0, 1.25]), 1.3, label="Call your ship")


def arrive(p, spots):
    """Twelve places on free floor, 1 m apart, where people appear: (x, y, z, yaw)."""
    assert len(spots) == 12
    for n, (x, y, z, yaw) in enumerate(spots, 1):
        p.spawn(f"arrive_{n}", (x, y, z), yaw)


