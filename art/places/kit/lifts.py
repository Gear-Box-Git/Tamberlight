"""Buttons for lifts: a panel in the car with a button for each floor, and one to call it at every landing.

    p.moving("lift_x", "lift", car, ...)
    lifts.stops(p, "lift_x", "Street", "Great chamber")      the floor it starts at, then the other
    lifts.panel(p, "lift_x", car, (1.4, 1.25, 0), -90)       on the car, in the axes `car` was built in
    lifts.call(p, "lift_x", 0, (2, 0, 3), 180)               on a post at the landing of floor 0; `wall=True` for one on a wall

Yaw 0 faces +Z. Here are only the plates and the words. client/places/lift_buttons.gd adds the buttons themselves, which light
up, and says where the lift is. The test is art/places/test_lifts.py, and crates/tl-server/tests/lifts.rs rides every one."""
import numpy as np

from .mesh import Mesh, ry, rx, text_width

WIDE, ROW, HEAD = 0.34, 0.105, 0.13  # a plate; one floor's row; the little screen over the rows
CHEST = 1.2
WORD = 0.034


def _lift(p, name):
    return next(q for q in p.points if q["name"] == name)


def stops(p, name, first, second):
    """What the two floors are called, in words short enough for the plate."""
    _lift(p, name).update(stops=[first, second], panels=[])


def _plate(rows, words):
    """A plate round its middle, facing +Z. Gives the mesh, where each button goes, and the middle of the screen."""
    m, h = Mesh(), HEAD + ROW * rows + 0.03
    m.box("steel_dark", (WIDE, h, 0.05), (0, 0, 0.0), bevel=0.008)
    m.box("steel_satin", (WIDE - 0.03, h - 0.03, 0.006), (0, 0, 0.027), bevel=0.002)
    for x in (-1, 1):
        for y in (-1, 1):
            m.cyl("steel_dark", 0.006, 0.003, (x * (WIDE / 2 - 0.026), y * (h / 2 - 0.026), 0.03), rx(90), seg=10)
    screen = np.array([0, h / 2 - 0.03 - 0.04, 0.032])
    m.box("black", (WIDE - 0.1, 0.07, 0.006), screen - [0, 0, 0.001], bevel=0.002)
    spots = []
    for i, word in enumerate(words):
        y = h / 2 - HEAD - ROW * (i + 0.5)
        at = np.array([-WIDE / 2 + 0.07, y, 0.03])
        m.cyl("steel_dark", 0.038, 0.008, at, rx(90), seg=28)
        size = min(WORD, WORD * (WIDE - 0.15) / text_width(word.upper(), WORD))
        m.text("black", word.upper(), size, (-WIDE / 2 + 0.122, y - size / 2, 0.0302), align="l", depth=0.0)
        spots.append(at + [0, 0, 0.008])
    return m, spots, screen + [0, 0, 0.003]


def _add(p, lift, mesh, at, yaw, buttons, words, rides, base, turn):
    """`base` and `turn` take the axes of `mesh` to those of the place."""
    at, r = np.asarray(at, float), ry(yaw)
    plate, spots, screen = _plate(len(buttons), words)
    mesh.merge(plate, at, r)
    out = lambda q: base + turn @ (at + r @ np.asarray(q, float))
    face = turn @ r @ np.array([0, 0, 1.0])
    lift["panels"].append({"at": out((0, 0, 0)), "yaw": float(np.degrees(np.arctan2(face[0], face[2]))), "rides": rides, "buttons": buttons,
                           "spots": [out(s) for s in spots], "screen": out(screen)})


def _top_first(lift):
    return [1, 0] if lift["travel"][1] > 0 else [0, 1]


def panel(p, name, car, at, yaw):
    """The buttons in the car. `at` is the middle of the plate's back."""
    lift = _lift(p, name)
    b = _top_first(lift)
    _add(p, lift, car, at, yaw, b, [lift["stops"][i] for i in b], True, lift["origin"], ry(lift["yaw"]))


def _stand(p, m, at, yaw):
    at, r = np.asarray(at, float), ry(yaw)
    top = CHEST + 0.05
    m.box("steel_dark", (0.24, 0.02, 0.2), at + r @ np.array([0, 0.01, -0.06]), r, bevel=0.004)
    m.box("yellow", (0.08, top, 0.06), at + r @ np.array([0, top / 2, -0.06]), r, bevel=0.008)
    p.collide((0.2, CHEST + 0.15, 0.14), at + r @ np.array([0, (CHEST + 0.15) / 2, -0.03]), r)
    return at + [0, CHEST, 0]


def call(p, name, floor, at, yaw, wall=False):
    """The button at a landing: on a post with its foot `at`, or on a wall with its middle `at`."""
    lift, m = _lift(p, name), Mesh()
    at = np.asarray(at, float) if wall else _stand(p, m, at, yaw)
    _add(p, lift, m, at, yaw, [floor], ["Call the lift"], False, np.zeros(3), np.eye(3))
    p.own_mesh(f"call_{name}_{len(lift['panels'])}", m, solid=False, far=60, shadow=False, indoors=True)


def post(p, name, at, yaw):
    """Every button on a post on the ground, for a hoist that is worked from beside it."""
    lift, m = _lift(p, name), Mesh()
    b = _top_first(lift)
    _add(p, lift, m, _stand(p, m, at, yaw), yaw, b, [lift["stops"][i] for i in b], False, np.zeros(3), np.eye(3))
    p.own_mesh(f"call_{name}_{len(lift['panels'])}", m, solid=False, far=60, shadow=False)


def screen(p, name, a, b, low, high, color=1.0):
    """Wire mesh that closes the open side of a shaft from `low` to `high`, along the line from a to b (x, z): without it a rider can
    step out half way, or somebody can walk in under the car. Keep `low` 2.3 m over a landing where people get in."""
    a, b = np.array([a[0], 0, a[1]], float), np.array([b[0], 0, b[1]], float)
    d, tall, c = b - a, high - low, (a + b) / 2
    wide, r = np.linalg.norm(d), ry(-np.degrees(np.arctan2(d[2], d[0])))
    m = Mesh()
    put = lambda x, y: c + r @ np.array([x, 0, 0]) + [0, low + y, 0]
    for s in (-1, 1):
        m.box("yellow", (0.05, tall, 0.05), put(s * (wide / 2 - 0.025), tall / 2), r, bevel=0, color=color)
    rows = max(1, round(tall / 1.5))
    for i in range(rows + 1):
        m.box("yellow", (wide, 0.05, 0.05), put(0, min(max(tall * i / rows, 0.025), tall - 0.025)), r, bevel=0, color=color)
    n = max(2, round(wide / 0.11))
    for i in range(1, n):
        m.box("steel_dark", (0.008, tall, 0.008), put(wide * (i / n - 0.5), tall / 2), r, bevel=0)
    for i in range(1, max(2, round(tall / 0.22))):
        m.box("steel_dark", (wide, 0.008, 0.008), put(0, tall * i / max(2, round(tall / 0.22))), r, bevel=0)
    p.collide((wide, tall, 0.06), put(0, tall / 2), r)
    p.own_mesh(name, m, solid=False, far=90)


def gate(p, name, at, wide, yaw, color=1.0, up=2.25, side=0.0, use=1.0):
    """A barred gate as high as a person's chest that goes up out of the way, or `side` metres along. `at` is the middle of its foot and
    `yaw` the side people wait on. Call it `door_lift_*`: it then opens only while the lift stands behind it."""
    at, r = np.asarray(at, float), ry(yaw)
    g = Mesh()
    for y in (0.12, 0.6, 1.08):
        g.box("yellow", (wide, 0.06, 0.05), (0, y, 0), bevel=0.006, color=color)
    n = max(2, round(wide / 0.3))
    for i in range(n + 1):
        g.box("yellow", (0.03, 0.98, 0.03), ((wide - 0.05) * (i / n - 0.5), 0.6, 0), bevel=0, color=color)
    g.collide((wide, 1.15, 0.08), (0, 0.6, 0))
    p.moving(name, "door", g, at, r @ np.array([side, 0, 0]) if side else (0, up, 0), 1.2, yaw=yaw, radius=1.8, use_at=at + r @ np.array([0, 0, use]))
    if not side:
        m = Mesh()
        for s in (-1, 1):  # the posts it runs in
            q = at + r @ np.array([s * (wide / 2 + 0.05), 0, 0])
            m.box("steel_dark", (0.07, up + 1.2, 0.1), q + [0, (up + 1.2) / 2, 0], r, bevel=0.005)
            p.collide((0.07, up + 1.2, 0.1), q + [0, (up + 1.2) / 2, 0], r)
        p.own_mesh(name + "_posts", m, solid=False, far=90)
