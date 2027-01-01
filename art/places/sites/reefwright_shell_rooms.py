"""What the people of the Reefwright shell have put in their rooms. Part of reefwright_shell, which gives each room its plan.

Everything is drawn into one model for each room. Doors roll aside on the mouth side of each wall between rooms, towards +X,
so nothing stands or hangs there; the other walls are free.
"""
import math

import numpy as np

from ..kit.mesh import Mesh, ry, rx, rz
from ..kits import props
from ..kits import reefwright as rf
from ..kits import reefwright_rooms as rr
from ..kits.reefwright import FLOOR_W, STEP, radius, spot
from ..kits.reefwright_rooms import RUST, SAND, SEA, WEED, INDIGO, cell, lay_rows, thing

half = lambda deg: FLOOR_W * radius(deg)[1]
mid = lambda i: STEP * (i + 0.5)
THRIFT = 0.003      # metres a rounded thing may lie off its true curve: nothing here is held in the hand


class Room:
    """Collects the furnishings of one room."""

    def __init__(self, p, name, doors):
        self.p, self.name, self.doors, self.m = p, name, doors, Mesh()

    def floor(self, fn, deg, x, yaw, *a, lx=0.0, lz=0.0, turn=0.0, **k):
        """fn(mesh, ...) stood at spot(deg, x), moved lx, lz in the frame that faces `yaw`: degrees, or 'in' for the middle of the tube."""
        yaw = {"in": deg - 90 if x > 0 else deg + 90, "mouth": deg, "back": deg + 180}.get(yaw, yaw)
        q = Mesh()
        with rr.thrift(THRIFT):
            fn(q, *a, **k)
        self.m.merge(q, spot(deg, x) + ry(yaw) @ np.array([lx, 0, lz]), ry(yaw + turn))

    def wall(self, where, fn, *a, **k):
        """fn(flat, ...) laid on a wall: (step, side) for the tube, (door name, side) for the wall a door is in."""
        q = Mesh()
        with rr.thrift(THRIFT):
            fn(q, *a, **k)
        n, side = where
        if isinstance(n, str):
            w = rr.Across(*self.doors[n], side)
        else:
            w = rr.Tube(mid(n), side, "harbour" if self.name == "harbour" else "hall")
        (w.fix if fn in (rr.shelf, rr.notices, rr.washstand) else w.lay)(self.m, q)

    def done(self, far=70):
        self.p.own_mesh(f"live_{self.name}", self.m, far=far)


def quay(p):
    with rr.thrift(0.004):
        _quay(p)


def _quay(p):
    """The edge of the harbour floor: a hand rail on the kerb to either side of the way out, fenders, and a light at each corner."""
    m = Mesh()
    w = np.linspace(-1, 1, 65)
    a = -(0.09 + 0.06 * (1 - w ** 2))
    R = rf.R0 * np.exp(-rf.B * a) + w * 1.03 * FLOOR_W * rf.K * rf.R0 * np.exp(-rf.B * a)
    edge = np.column_stack([R * np.cos(a), 0 * a + 0.45, -R * np.sin(a)])
    d = np.gradient(edge, axis=0)
    d /= np.linalg.norm(d, axis=1, keepdims=True)
    out = np.column_stack([-d[:, 2], 0 * a, d[:, 0]])      # away from the floor
    out *= np.sign(out[:, 2:3])
    for s in (-1, 1):
        k = np.flatnonzero((w * s > 0.42) & (w * s < 0.96))
        k = k if s > 0 else k[::-1]
        top = edge[k] + [0, 0.98, 0]
        rf.vine(m, "steel_satin", np.vstack([top]), 0.030, 10, rf.COPPER, exact=True)
        rf.vine(m, "steel_satin", edge[k] + [0, 0.72, 0], 0.016, 8, rf.COPPER, exact=True)
        for j in list(k[0:-2:3]) + [k[-1]]:
            rf.vine(m, rf.SHELL, [edge[j] + [0, 0.42, 0], edge[j] + [0, 0.60, 0], edge[j] + [0, 0.97, 0]], [0.13, 0.06, 0.045], 10, rf.BONE)
        for e in (edge[k[0]] + [0, 0.98, 0], top[-1]):
            m.sphere(rf.SHELL, 0.07, e, 10, 7, color=rf.BONE)
        for A, B in zip(k[:-1:3], k[3::3]):
            c, v = (edge[A] + edge[B]) / 2, edge[B] - edge[A]
            m.collide((np.linalg.norm(v) + 0.1, 0.55, 0.14), c + [0, 0.78, 0], ry(-math.degrees(math.atan2(v[2], v[0]))))
        # corner: a mooring horn that closes the end of the kerb, with its light
        e = edge[-1 if s > 0 else 0] * [1, 0, 1] - out[-1 if s > 0 else 0] * 0.25 - [s * 0.15, 0, 0]
        rf.vine(m, rf.SHELL, [e + [0, -0.1, 0], e + [0, 0.55, 0], e + [-0.05 * s, 1.5, 0.05], e + [-0.28 * s, 2.35, 0.12]], [0.95, 0.72, 0.42, 0.20], 20, rf.BONE)
        t = e + [-0.30 * s, 2.42, 0.13]
        m.lathe("steel_satin", [(0.20, -0.06), (0.235, 0.0), (0.20, 0.06)], t, seg=20, color=rf.COPPER)
        m.lathe("lamp_amber", [(0.17, 0.04), (0.18, 0.16), (0.12, 0.27), (0, 0.30)], t, seg=18, crease=80)
        m.collide((1.3, 2.3, 1.1), e + [0, 1.1, 0])
        p.light(t + [0, 0.5, -0.3], "#FFB468", 5.0, 9, far=150)
    for j in range(4, 61, 6):  # fenders outside, where a hull may touch
        q = edge[j] + out[j] * 0.56
        for y in (0.28, -0.35):
            rf.vine(m, "rubber", [q + [0, y + 0.02, 0] - d[j] * 0.52, q + [0, y, 0] - d[j] * 0.44, q + [0, y, 0] + d[j] * 0.44, q + [0, y + 0.02, 0] + d[j] * 0.52], [0.09, 0.15, 0.15, 0.09], 10)
        for s in (-1, 1):
            b = q + d[j] * 0.36 * s
            rf.vine(m, "leather", [b + [0, -0.35, 0.16] * np.array([0, 1, 1]), b + [0, 0.30, 0] + out[j] * 0.16, edge[j] + d[j] * 0.36 * s + [0, 0.50, 0] + out[j] * 0.30, edge[j] + d[j] * 0.36 * s + [0, 0.51, 0]], 0.016, 6)
    for j in range(2, 64, 5):  # lights let into the kerb, seen on the way in and by anyone who walks up to it
        for v, y in ((out[j] * 0.47, 0.17), (-out[j] * 0.47, 0.17)):
            n = v / np.linalg.norm(v) * 0.94 + [0, 0.34, 0]
            q = edge[j] + n * 0.49
            m.lathe("steel_satin", [(0.085, -0.03), (0.085, 0.012), (0.06, 0.018)], q, rf.align_y(n), 14, rf.COPPER)
            m.lathe("lamp_amber", [(0.062, 0.010), (0.03, 0.022), (0, 0.025)], q, rf.align_y(n), 12, crease=80)
    for w_, n in ((-0.72, 0), (-0.55, 1), (0.60, 2), (0.80, 3)):  # cleats with a turn of rope on the floor behind it
        j = int(np.argmin(abs(w - w_)))
        c = edge[j] * [1, 0, 1] - out[j] * 1.1
        for s in (-1, 1):
            rf.vine(m, rf.SHELL, [c + d[j] * 0.12 * s + [0, -0.02, 0], c + d[j] * 0.13 * s + [0, 0.18, 0], c + d[j] * 0.36 * s + [0, 0.27, 0]], [0.11, 0.07, 0.035], 11, rf.BONE)
        rf.vine(m, rf.SHELL, [c + d[j] * 0.16 + [0, 0.20, 0], c - d[j] * 0.16 + [0, 0.20, 0]], 0.065, 11, rf.BONE)
        t = np.linspace(0, 2 * math.pi * 4, 90)
        o = c - out[j] * 0.75 + d[j] * 0.2
        r = 0.16 + 0.058 * t / (2 * math.pi)
        rf.vine(m, "cloth", np.column_stack([o[0] + r * np.cos(t), 0 * t + 0.028, o[2] + r * np.sin(t)]), 0.027, 6, "#B59A6E", exact=True)
        rf.vine(m, "cloth", [o + [r[-1], 0.028, 0], (o + c) / 2 + [0.25, 0.03, 0.1], c + [0.1, 0.05, 0], c + d[j] * 0.1 + out[j] * 0.08 + [0, 0.15, 0], c - d[j] * 0.1 - out[j] * 0.10 + [0, 0.15, 0], c + [0, 0.21, 0] - out[j] * 0.07, c + [0, 0.19, 0]], 0.027, 7, "#B59A6E")
        m.collide((0.6, 0.3, 0.3), c + [0, 0.14, 0], ry(-math.degrees(math.atan2(d[j][2], d[j][0]))))
    p.own_mesh("quay", m, far=400)


def harbour(p, doors):
    r = Room(p, "harbour", doors)
    lay_rows(r.m, 57, 89, 1.9)
    rr.growth_lines(r.m, 1.5, 89, STEP / 3, way=(57, 1.95))
    for k, (d, x, q) in enumerate(((20, 2, 3.0), (29, -1, 4.0), (40, 1, 3.0), (52, 9, 1.8), (61, 8.5, 1.6), (67, 8.0, 1.6), (73, 7.6, 1.6), (72, -3, 1.8), (60, -5, 1.8), (84, 3.5, 1.5), (17, -11, 1.8), (10, 11.5, 1.8))):
        rr.stains(r.m, spot(d, x), q, k)
    for d in np.arange(58, 89, 4.2):  # lights let into the floor along the way in
        for s in (-1, 1):
            c = spot(d, 2.15 * s)
            r.m.lathe("steel_satin", [(0.13, -0.03), (0.12, 0.010), (0.085, 0.014)], c, seg=18, color=rf.COPPER)
            r.m.lathe("lamp_warm", [(0.087, 0.006), (0.05, 0.012), (0, 0.014)], c, seg=16, crease=80)
    # goods waiting for a berth, in two groups clear of the way in
    for k, (d, x, turn, size) in enumerate(((66.0, 5.2, 12, (1.9, 1.15, 1.25)), (69.5, 6.4, -8, (1.5, 1.1, 0.95)), (78.5, 6.4, 70, (1.7, 1.1, 1.3)), (83.5, 7.9, 20, (1.5, 1.1, 1.0)),
                                            (77.5, -8.2, 30, (1.6, 1.1, 1.2)), (83.5, -8.4, -15, (1.9, 1.15, 1.2)))):
        r.floor(rr.bundle, d, x, "mouth", *size, k, turn=turn)
    for d, x, f, s in ((67.5, 4.0, "weed", 1), (80.6, 6.0, "cloth", 2), (81.2, 6.7, "weed", 3), (80.4, -7.6, "cloth", 4), (80.0, -8.3, "bread", 5)):
        r.floor(rr.basket, d, x, 20 * s, 0.30, 0.42, f, s)
    r.floor(rr.reel, 59.5, half(59.5) - 2.3, "in", lx=-0.9)
    r.floor(rr.reel, 79, half(79) - 3.0, "in")
    for d in (57.5, 60.2, 67.3, 69.5):          # seats for who waits for a ship, by the ship screen
        p.put("rf_stool", spot(d, -half(d) + (2.3 if d < 66 else 2.6)), d)
    r.floor(rr.chest, 66.9, -half(66.9) + 1.9, "in", "#8E5A3C", top=(cell("food", 1),), lx=-1.4)
    # fuel line from the gourds out to the tending arms
    for i in (0, 1, 2):
        r.wall((i, 1), rr.pipes, -6.4, 6.4, 1.5, ((0.0, 0.085, rf.COPPER), (0.28, 0.05, "#6C7478")), None if i == 1 else -2.0)
    for i, x, s in ((1, 0.0, 3), (3, 2.0, 5)):
        r.wall((i, -1), rr.seam, [(x - 2.5, 0.6), (x - 1.2, 2.1), (x + 0.2, 2.9), (x + 1.3, 4.6)], s, 0.022)
    r.wall((2, -1), rr.net, 0.0, 4.2, 4.2, 2.6, 7, 2)
    r.wall((3, 1), rr.net, -3.2, 4.3, 3.6, 2.4, 6, 4)
    r.wall((1, -1), rr.pegs, 2.6, 2.0, [("coat", "#B08A4A"), ("coat", "#8E5A3C"), ("flask", "#2F5A5C"), None, ("coat", "#B08A4A")], 0.6)
    # the market's front
    r.wall(("market", 1), rr.hanging, -10.4, 6.0, 2.4, 3.4, INDIGO, (SEA, SAND, RUST), "scales", 1)
    r.wall(("market", 1), rr.hanging, 10.0, 6.0, 2.4, 3.4, "#5A3A2C", (SAND, SEA, WEED), "waves", 2)
    r.wall(("market", 1), rr.notices, -3.9, 1.75, [("forms", "reef_goods"), ("forms", "reef_storm"), ("forms", "reef_goods")], 1.25, 0.66)
    r.wall(("market", 1), rr.lamp, -3.1, 2.75)
    r.wall(("market", 1), rr.lamp, -4.7, 2.75)
    r.wall(("market", 1), rr.pegs, -6.3, 1.95, [("coat", "#B08A4A"), ("coat", "#46606E"), None, ("bag", "#7A6A4E"), ("coat", "#B08A4A"), ("hat", "#C9B58E")], 0.52)
    r.wall(("market", 1), rr.seam, [(5.2, 9.5), (6.6, 7.9), (7.2, 6.0), (8.3, 4.7)], 7, 0.02)
    p.light(spot(88.5, -4.2, 2.6), "#FFC98A", 3.0, 6, far=70)
    r.done(160)


def market(p, doors):
    r = Room(p, "market", doors)
    for s, kind in ((-1, "waves"), (1, "moon")):
        r.wall(("market", -1), rr.hanging, 5.4 * s, 5.4, 2.0, 3.0, (INDIGO, "#4A3A34")[s > 0], (SEA, SAND, RUST), kind, 3 + s)
        r.wall(("market", -1), rr.lamp, 3.3 * s, 2.6)
    r.wall(("market", -1), rr.trellis, -8.4, 3.0, 2.6, 1)
    r.wall(("market", -1), rr.pegs, 8.2, 1.95, [("bag", "#8E5A3C"), ("coat", "#5F7A6A"), ("hat", "#C9B58E"), ("coat", "#46606E"), None], 0.5)
    r.wall(("market", -1), rr.shelf, 8.2, 2.55, 2.4, [thing(props.carton, 4, (0.34, 0.22, 0.2), label="LAMPS"), cell("home", 8), thing(props.tote, 0, (0.4, 0.24, 0.22), "#7E5A3A", "TWINE"), cell("parts", 1)], 0.3)
    r.wall((4, 1), rr.hanging, 0.0, 6.4, 3.0, 3.0, "#3A4A3E", (SAND, WEED, SEA), "scales", 5)
    r.wall((5, 1), rr.net, 0.0, 6.2, 4.6, 2.6, 7, 6, (-1.4, -0.5, 0.6, 1.5))
    r.wall((6, 1), rr.line, -2.6, 2.6, 4.9, ["#8E5A3C", "#C9C0AF", "#46606E", "#B08A4A", "#5F7A6A", "#A5452E"])
    r.wall((4, -1), rr.line, -2.3, 2.3, 4.6, [0, 1, 2, 3, 4, 5, 6])
    r.wall((6, -1), rr.hanging, 0.0, 5.8, 2.6, 2.4, "#4A2E28", (RUST, SAND, INDIGO), "waves", 8)
    for s in (-1, 1):
        r.wall((5, -1), rr.hanging, 2.15 * s, 4.1, 0.9, 2.2, INDIGO, (SAND, SEA, RUST), "scales", 9 + s)
    r.wall(("mending", 1), rr.hanging, -5.6, 5.2, 2.2, 3.0, "#3E4A58", (SEA, SAND, SEA), "waves", 12)
    r.wall(("mending", 1), rr.notices, -3.5, 1.7, [("forms", "reef_goods"), ("forms", "reef_intake"), ("forms", "reef_storm")], 1.2, 0.64)
    r.wall(("mending", 1), rr.lamp, -3.5, 2.5)
    r.wall(("mending", 1), rr.trellis, -8.0, 2.6, 2.2, 3)
    r.wall(("mending", 1), rr.trellis, 9.0, 2.0, 2.0, 4)
    for d, x, f, s in ((105.8, 7.2, "bread", 1), (106.4, 7.8, "weed", 2), (96.9, -8.0, "weed", 3), (141.6, 7.2, "cloth", 4), (141.2, 7.9, "cloth", 9), (128.2, 8.0, "cloth", 6)):
        r.floor(rr.basket, d, x, 30 * s, 0.27, 0.38, f, s)
    r.floor(rr.bundle, 151.5, 8.4, "mouth", 1.5, 1.0, 1.0, 9, turn=35)
    r.floor(rr.bundle, 128.5, -8.8, "mouth", 1.5, 1.0, 1.1, 4, turn=80)
    r.done(90)


def mending(p, doors):
    r = Room(p, "mending", doors)
    # work under each tending arm: the nozzle stands over it
    r.floor(rr.workpiece, 172, -7.6, "in", 0, lz=2.35, turn=8)
    r.floor(rr.workpiece, 197, -6.2, "in", 3, lz=2.10, turn=-10)
    r.wall((7, 1), rr.plates, -1.6, 3.9, 4, 0, 0.7, 0.9)
    r.wall((7, 1), rr.tools, 1.6, 2.7, ["spanner", "brush", "hose", "spanner", "brush"])
    r.wall((8, 1), rr.plates, 1.2, 3.9, 3, 1, 0.7, 0.9)
    r.wall((8, 1), rr.pipes, -2.6, 2.6, 2.55, valve_at=-1.0)
    r.wall((7, -1), rr.pipes, -1.9, 1.9, 2.7, valve_at=0.5)
    r.wall((7, -1), rr.plates, 0.0, 4.4, 3, 2, 0.6, 0.8)
    r.wall((8, -1), rr.hanging, 0.0, 4.6, 2.0, 2.0, "#4A3A34", (SAND, RUST, SEA), "waves", 4)
    r.wall(("mending", -1), rr.tools, -4.3, 2.15, ["spanner", "hose", "brush", "spanner", "hose", "brush", "spanner"])
    r.wall(("mending", -1), rr.shelf, -4.3, 2.75, 2.2, [cell("parts", 0), cell("parts", 2), cell("parts", 3), cell("parts", 1), cell("parts", 5)])
    r.wall(("mending", -1), rr.pegs, 4.3, 1.95, [("coat", "#8C8377"), ("coat", "#8C8377"), None, ("bag", "#5A4A38"), ("coat", "#46606E")], 0.5)
    r.wall(("mending", -1), rr.lamp, 2.5, 2.3)
    r.wall(("mending", -1), rr.plates, 7.0, 3.6, 3, 3, 0.6, 0.8)
    r.wall(("garden", 1), rr.notices, -2.8, 1.7, [("forms", "reef_goods"), ("workshop", "gear_check")], 0.9, 0.62)
    r.wall(("garden", 1), rr.lamp, -2.8, 2.4)
    r.wall(("garden", 1), rr.seam, [(-4.2, 0.5), (-4.9, 1.9), (-5.9, 2.7), (-6.3, 4.6)], 4, 0.016)
    r.wall(("garden", 1), rr.hanging, 6.6, 4.4, 1.7, 2.4, INDIGO, (RUST, SAND, SEA), "scales", 6)
    r.floor(rr.basket, 166, 6.3, 0, 0.26, 0.36, "cloth", 3)
    r.floor(rr.reel, 180.5, half(180.5) - 2.0, "in")
    r.done()


def garden(p, doors):
    r = Room(p, "garden", doors)
    for i, side, w, h, s in ((9, 1, 3.4, 3.0, 1), (10, 1, 3.6, 2.7, 2), (11, 1, 3.2, 2.9, 3), (10, -1, 1.5, 2.6, 4)):
        r.wall((i, side), rr.trellis, 0.0, w, h, s)
    r.wall((9, -1), rr.line, -1.6, 1.6, 3.0, [0, 1, 2, 3, 4])
    r.wall((11, -1), rr.hanging, 0.0, 3.7, 1.5, 1.9, "#3A4A3E", (WEED, SAND, SEA), "scales", 7)
    r.wall(("garden", -1), rr.tools, -3.0, 2.0, ["rake", "trowel", "trowel", "hose", "rake", "trowel"])
    r.wall(("garden", -1), rr.shelf, -3.0, 2.55, 1.7, [thing(rr.pot, 0, 0.07, 0.12), thing(rr.pot, 30, 0.06, 0.10, "#5E7F80"), cell("parts", 1), thing(props.plant, 0, 0.55, 4)])
    r.wall(("garden", -1), rr.pegs, 3.0, 1.95, [("hat", "#C9B58E"), ("coat", "#66754A"), ("hat", "#B59A6E"), ("bag", "#7A6A4E")], 0.46)
    r.wall(("garden", -1), rr.trellis, 6.6, 2.6, 2.4, 6)
    r.wall(("clinic", 1), rr.trellis, -4.6, 2.6, 2.4, 7)
    r.wall(("clinic", 1), rr.hanging, 6.0, 4.0, 1.5, 2.2, INDIGO, (SEA, WEED, SAND), "waves", 8)
    for d, x, f, s in ((206.5, 3.6, "weed", 1), (207.0, 4.3, "weed", 2), (244.5, 5.3, "weed", 3), (266.5, -2.6, "weed", 5)):
        r.floor(rr.basket, d, x, 40 * s, 0.25, 0.34, f, s)
    r.done()


def clinic(p, doors):
    r = Room(p, "clinic", doors)
    for d in (281.8, 292.5, 303.3):      # screens between the beds
        r.floor(rr.screen, d, half(d) - 2.6, d, 1.9, 1.85, "#7E9A94", "#DDD6C6", int(d))
    r.wall(("clinic", -1), rr.washstand, -2.6)
    r.wall(("clinic", -1), rr.shelf, -4.4, 1.55, 1.4, [cell("clinic", 0), cell("clinic", 1), cell("clinic", 3)])
    r.wall(("clinic", -1), rr.shelf, -4.4, 1.05, 1.4, [cell("clinic", 2), cell("clinic", 5), cell("clinic", 4)])
    r.wall(("clinic", -1), rr.hanging, 3.6, 3.3, 1.5, 2.0, "#54706E", (SAND, "#A9BDB8", SEA), "waves", 3)
    r.wall(("clinic", -1), rr.lamp, 2.2, 2.2)
    r.wall(("bunks", 1), rr.notices, -2.6, 1.65, [("forms", "reef_intake"), ("forms", "sick_chart")], 0.9, 0.62)
    r.wall(("bunks", 1), rr.lamp, -2.6, 2.35)
    r.wall(("bunks", 1), rr.pegs, -4.6, 1.9, [("coat", "#DDD6C6"), ("coat", "#DDD6C6"), ("bag", "#7E2E22"), None], 0.48)
    r.wall(("bunks", 1), rr.trellis, 5.9, 1.4, 1.9, 4)
    for i in (12, 13):
        r.wall((i, 1), rr.hanging, 0.0, 4.0, 1.9, 1.5, ("#54706E", "#4A5A70")[i % 2], (SAND, "#A9BDB8", SEA), ("moon", "waves")[i % 2], i)
        r.wall((i, -1), rr.pipes, -1.5, 1.5, 2.7, valve_at=-0.4)
        r.wall((i, -1), rr.line, -1.4, 1.4, 3.5, ["#DDD6C6", "#C9D6D2", "#7E9A94", "#DDD6C6"])
    r.floor(rr.side_table, 276.5, half(276.5) - 2.9, "in", lx=-1.55, lz=0.25, things=(thing(props.mug, 20, "#7E9A94"),))
    r.floor(rr.side_table, 298, half(298) - 2.9, "in", lx=-1.5, lz=0.25, things=(thing(rr.bottle, 0, "#6E4A2C"),))
    r.floor(rr.basket, 289.9, -half(289.9) + 1.9, 0, 0.27, 0.42, "cloth", 2)
    for d in (273.6, 275.2):
        p.put("rf_stool", spot(d, -half(d) + 1.6), d)
    r.done()


def cells(p, doors, beds):
    """The sleeping hall: six people, and what each of them cares about. `beds` are (angle, x) in the order of their points."""
    r = Room(p, "bunks", doors)
    for i in (15, 16):
        d = STEP * i
        for s in (-1, 1):
            c = ((INDIGO, SAND), (RUST, SAND), (WEED, SAND), (SEA, SAND))[(i % 2) * 2 + (s > 0)]
            r.floor(rr.screen, d, s * (half(d) - 2.75), d, 1.9, 1.95, *c, seed=i * 3 + s)

    def at(n, fn, lx, lz, turn, *a, **k):
        d, x = beds[n - 1]
        r.floor(fn, d, x, "in", *a, lx=lx, lz=lz, turn=turn, **k)

    def on(n, fn, *a, **k):
        r.wall((14 + (n - 1) // 2, 1 if n % 2 else -1), fn, *a, **k)
    lean = lambda fn, tilt: (lambda m, *a: (lambda q: (fn(q, *a), m.merge(q, (0, 0, 0), rx(-tilt))))(Mesh()))
    # 1: a glazer, who brings work home
    at(1, rr.rug, 0.1, 1.25, 0, 2.1, 1.0, RUST, SAND)
    at(1, rr.chest, 1.85, 0.15, -6, "#8E5A3C", top=(thing(rr.scale_piece, 20, 0.28, 0.30), cell("parts", 2)))
    at(1, rr.side_table, -1.62, 0.05, 0, things=(lambda m, a: (rr.pot(m, a + [-0.10, 0, 0.05], 0, 0.045, 0.1, "#5E7F80", True), rr.pot(m, a + [0.06, 0, -0.08], 40, 0.045, 0.1, "#B0713F"), props.mug(m, a + [0.10, 0, 0.10], 30, "#C9C2B4")),))
    on(1, rr.hanging, 0.0, 4.2, 3.2, 2.1, "#5A3A2C", (SAND, RUST, SEA), "scales", 1)
    on(1, rr.pegs, 2.5, 2.05, [("coat", "#8C8377"), None, ("bag", "#7A6A4E")])
    on(1, rr.plates, -2.5, 2.9, 2, 1, 0.5, 0.62)
    # 2: a diver
    at(2, rr.rug, 0.0, 1.25, 0, 1.9, 0.95, SEA, INDIGO)
    at(2, rr.chest, 1.80, 0.10, 6, "#2F5A5C", top=(lambda m, a: rr.helmet(m, a, 25),))
    at(2, rr.boots, 1.55, 0.75, 20)
    at(2, rr.basket, -1.65, 0.20, 0, 0.24, 0.36, "weed", 4)
    on(2, rr.net, 0.0, 3.9, 2.4, 1.7, 5, 3)
    # 3: a gardener, whose cell is half leaves
    at(3, rr.rug, -0.1, 1.25, 0, 1.9, 1.05, WEED, SAND)
    at(3, rr.side_table, -1.62, 0.05, 0, 0.27, 0.5, things=(thing(props.plant, 0, 0.9, 3),))
    at(3, rr.side_table, 1.66, 0.10, 0, 0.30, 0.36, things=(thing(props.plant, 90, 1.1, 8),))
    at(3, rr.basket, 2.25, 0.35, 0, 0.22, 0.30, "weed", 7)
    on(3, rr.trellis, 0.0, 3.0, 3.1, 9)
    on(3, rr.shelf, 2.3, 2.0, 1.1, [thing(rr.pot, 0, 0.07, 0.12), thing(props.plant, 0, 0.6, 5), thing(rr.pot, 0, 0.06, 0.10, "#5E7F80")])
    on(3, rr.pegs, -2.45, 2.0, [("hat", "#C9B58E"), ("coat", "#66754A")])
    # 4: someone who reads
    at(4, rr.rug, 0.0, 1.25, 0, 2.0, 0.95, INDIGO, RUST)
    at(4, rr.floor_lamp, -1.55, 0.05, 40)
    at(4, rr.chest, 1.80, 0.10, 4, "#3E4A58", top=(rr.books(5, 2, False), rr.books(6, 3)))
    at(4, rr.boots, -1.45, 0.72, -15)
    on(4, rr.shelf, 0.0, 2.15, 1.9, [rr.books(8, 5), rr.shells(2), rr.books(7, 6)])
    on(4, rr.hanging, 0.0, 4.5, 2.1, 1.7, INDIGO, (SEA, SAND, RUST), "moon", 4)
    # 5: a parent and a small child
    at(5, rr.rug, 0.2, 1.30, 0, 2.4, 1.15, "#8A6A8A", SAND)
    at(5, rr.toys, 0.55, 1.35, 12)
    at(5, rr.chest, 1.85, 0.15, -4, "#A5452E", 0.8, 0.44, 0.40, top=(thing(rr.fold, 4, 4, 0.30, 0.24),))
    at(5, rr.basket, -1.66, 0.15, 0, 0.27, 0.36, "cloth", 1)
    on(5, rr.hanging, -1.0, 3.9, 1.5, 1.8, "#3E5A70", (SAND, SAND, SEA), "moon", 9)
    on(5, rr.hanging, 1.0, 3.9, 1.5, 1.8, "#6A3A34", (SAND, SEA, SAND), "waves", 3)
    on(5, rr.pegs, 2.45, 2.0, [("coat", "#A5452E"), ("scarf", "#C9B58E")])
    on(5, rr.pegs, 2.45, 1.25, [("coat", "#5F7A6A", 0.55, 0.17), None])
    on(5, rr.shelf, -2.4, 1.95, 1.0, [rr.shells(6), rr.figure("#3F6A70")])
    # 6: a player, off watch
    at(6, rr.rug, 0.0, 1.20, 0, 1.8, 0.9, SAND, RUST)
    at(6, lean(rr.lute, 12), 1.52, -0.05, 0)
    at(6, rr.side_table, -1.60, 0.10, 0, things=(lambda m, a: (rr.bottle(m, a + [0.05, 0, -0.06], 0, "#6E4A2C"), props.mug(m, a + [-0.09, 0, 0.05], 10, "#A9794E")),))
    at(6, rr.boots, 0.85, 0.72, 12)
    on(6, rr.hanging, 0.0, 4.2, 2.2, 2.0, "#4A2E28", (RUST, SAND, INDIGO), "waves", 6)
    # shared: lamps and washing by the way in, pegs by the way out
    r.wall(("bunks", -1), rr.washstand, 2.7)
    r.wall(("bunks", -1), rr.washstand, 3.9, 0.86, "#B08A4A")
    r.wall(("bunks", -1), rr.lamp, 3.3, 2.15)
    r.wall(("bunks", -1), rr.pegs, -3.1, 1.95, [("coat", "#46606E"), ("hat", "#C9B58E"), ("coat", "#B08A4A"), ("scarf", "#A5452E"), None], 0.48)
    r.wall(("bunks", -1), rr.hanging, 0.0, 5.0, 2.0, 1.5, INDIGO, (SEA, SAND, RUST), "moon", 2)
    r.wall(("galley", 1), rr.pegs, -2.9, 1.95, [("coat", "#8E5A3C"), None, ("bag", "#5F7A6A"), ("coat", "#3E4A58")], 0.48)
    r.wall(("galley", 1), rr.lamp, -1.95, 2.25)
    r.wall(("galley", 1), rr.hanging, 5.1, 3.1, 1.0, 1.6, "#3A4A3E", (WEED, SAND, SEA), "scales", 5)
    for n in (1, 3, 5):
        d, x = beds[n - 1]
        p.light(spot(d, x + 0.1, 2.3), "#FFC98A", 1.6, 4.2, far=40)
    for n in (2, 4, 6):
        d, x = beds[n - 1]
        p.light(spot(d, x + 0.1, 2.3), "#FFC98A", 1.4, 4.0, far=40)
    r.done()


def galley(p, doors):
    r = Room(p, "galley", doors)
    r.wall(("galley", -1), rr.tools, 3.1, 2.05, ["pan", "ladle", "pan", "ladle", "pan"])
    r.wall(("galley", -1), rr.shelf, 3.1, 2.6, 1.6, [cell("food", 0), cell("food", 2), cell("food", 1), cell("food", 4)])
    r.wall(("galley", -1), rr.line, -4.3, -1.8, 2.7, [1, 4, 7, 2])
    r.wall(("galley", -1), rr.pegs, -3.0, 1.75, [("coat", "#DDD6C6", 0.8), None, ("coat", "#DDD6C6", 0.8)], 0.5)
    r.wall(("galley", -1), rr.hanging, 0.0, 4.6, 1.6, 1.3, "#5A3A2C", (SAND, WEED, RUST), "waves", 9)
    r.wall(("passage", 1), rr.hanging, -3.6, 2.15, 1.1, 1.3, INDIGO, (RUST, SAND, SEA), "scales", 11)
    r.wall(("passage", 1), rr.lamp, -1.9, 2.2)
    for i, kind in ((18, "scales"), (19, "moon")):
        r.wall((i, 1), rr.hanging, 0.0, 3.0, 1.7, 1.5, ("#4A3A34", "#3E4A58")[i % 2], (SAND, SEA, RUST), kind, i)
    r.wall((19, 1), rr.shelf, 0.0, 1.25, 1.5, [rr.shells(3), thing(props.plant, 0, 0.5, 6), rr.figure()])
    r.wall((18, -1), rr.shelf, 0.0, 1.65, 1.0, [cell("food", 3), cell("food", 5)])
    r.wall((19, -1), rr.trellis, 0.0, 1.0, 1.9, 5)
    for d, x, f, s in ((386.6, half(386.6) - 1.9, "bread", 1), (386.4, half(386.4) - 2.5, "weed", 2)):
        r.floor(rr.basket, d, x, 0, 0.25, 0.36, f, s)
    r.done()


def passage(p, doors):
    r = Room(p, "passage", doors)
    # outer wall: bays 20, 22, 23 (the short cut comes in at 21); inner wall: all four
    r.wall((20, 1), rr.hanging, 0.0, 2.75, 1.9, 1.45, INDIGO, (SEA, SAND, RUST), "waves", 1)
    r.wall((22, 1), rr.shelf, 0.0, 1.55, 1.7, [rr.shells(1), rr.figure("#66754A"), rr.books(5, 9), thing(props.plant, 20, 0.45, 2)])
    r.wall((22, 1), rr.lamp, 0.0, 2.3)
    r.wall((23, 1), rr.hanging, 0.0, 2.6, 1.5, 1.3, "#4A3A34", (SAND, SEA, RUST), "scales", 2)
    r.wall((20, -1), rr.trellis, 0.0, 1.15, 1.9, 2)
    r.wall((21, -1), rr.hanging, 0.0, 2.7, 0.95, 1.5, "#3A4A3E", (SAND, WEED, SEA), "scales", 3)
    r.wall((22, -1), rr.trellis, 0.0, 0.95, 1.7, 4)
    r.wall((23, -1), rr.shelf, 0.0, 1.6, 0.8, [rr.shells(4), rr.figure()])
    r.wall((23, -1), rr.seam, [(-0.5, 1.9), (-0.2, 2.4), (0.25, 2.8), (0.35, 3.4)], 3)
    for i in (20, 21, 22, 23):
        if i != 21:
            r.wall((i, 1), rr.pipes, -1.5, 1.5, 3.15 if i != 22 else 2.9, valve_at=0.6 if i == 22 else None)
    r.wall(("passage", -1), rr.pegs, -2.7, 1.9, [("coat", "#46606E"), ("bag", "#8E5A3C"), None, ("coat", "#5F7A6A")], 0.44)
    r.wall(("passage", -1), rr.notices, 2.5, 1.7, [("forms", "reef_storm"), ("forms", "reef_goods")], 0.85, 0.6)
    r.wall(("passage", -1), rr.lamp, 2.5, 2.35)
    r.wall(("keeper", 1), rr.hanging, -2.9, 2.1, 0.95, 1.2, INDIGO, (SAND, SEA, RUST), "moon", 5)
    r.wall(("keeper", 1), rr.lamp, -1.6, 2.15)
    p.light(spot(450 + 3, -2.5, 2.3), "#FFC98A", 1.5, 4.0, far=40)
    p.light(spot(540 - 4, -1.9, 2.1), "#FFC98A", 1.5, 3.6, far=40)
    r.done(60)


def keeper(p, doors):
    r = Room(p, "keeper", doors)
    r.wall(("keeper", -1), rr.pegs, -2.55, 1.85, [("coat", "#3E4A58"), ("scarf", "#A5452E"), ("hat", "#7A6A4E")], 0.42)
    r.wall(("keeper", -1), rr.shelf, 2.45, 1.75, 1.2, [rr.books(7, 11), rr.shells(8), cell("food", 1)])
    r.wall(("keeper", -1), rr.notices, 2.4, 1.28, [("forms", "reef_storm"), ("forms", "reef_goods")], 0.85, 0.56)
    r.wall(("keeper", -1), rr.hanging, 0.0, 4.2, 1.5, 1.0, INDIGO, (SEA, SAND, RUST), "waves", 3)
    r.wall((24, 1), rr.hanging, 0.0, 2.75, 1.2, 1.0, "#4A2E28", (SAND, RUST, SEA), "scales", 6)
    r.wall((25, 1), rr.shelf, 0.0, 1.4, 1.2, [rr.books(9, 14), rr.figure("#B08A4A"), rr.books(6, 15)])
    r.wall((25, 1), rr.lamp, 0.0, 2.1)
    r.wall((26, -1), rr.pipes, -0.35, 0.35, 2.2, valve_at=0.0, gauge=False)
    r.floor(rr.rug, 556, half(556) - 2.25, "in", 1.9, 0.9, RUST, SAND)
    r.floor(rr.chest, 553, -half(553) + 1.5, "in", "#3E4A58", 0.8, 0.42, 0.42)
    # the sealed wall: the crack that closed the old chambers, poured with copper, and what people leave there
    for k, pts in enumerate(([(-1.3, 0.3), (-1.75, 1.3), (-1.5, 2.3), (-2.0, 3.3)], [(1.25, 0.5), (1.7, 1.5), (1.4, 2.5), (1.9, 3.5)], [(-0.7, 2.6), (-0.1, 3.1), (0.5, 3.2), (0.9, 4.0)])):
        r.wall(("sealed", 1), rr.seam, pts, k + 2, 0.014)
    r.wall(("sealed", 1), rr.shelf, -2.2, 1.05, 0.9, [rr.shells(12), rr.figure("#8E5A3C")])
    r.wall(("sealed", 1), rr.lamp, -2.2, 1.75)
    r.wall(("sealed", 1), rr.hanging, 2.35, 2.2, 0.8, 1.3, "#3E4A58", (SAND, SAND, SEA), "moon", 7)
    X, Z = ry(STEP * 27)[:, 0], ry(STEP * 27)[:, 2]
    o = spot(STEP * 27) + Z * 0.43
    for a, b in (((-0.82, 1.75), (0.82, 0.55)), ((-0.82, 0.55), (0.82, 1.75))):   # cord across the door, tied in the middle
        rr.cord(r.m, o + X * a[0] + [0, a[1], 0], o + X * b[0] + [0, b[1], 0], 0.03, 0.013, "cloth", "#A5452E")
    for a in ((-0.82, 1.75), (-0.82, 0.55), (0.82, 1.75), (0.82, 0.55)):
        q = o + X * a[0] + [0, a[1], 0]
        rf.vine(r.m, "steel_satin", [q - Z * 0.14, q - Z * 0.02, q + Z * 0.02 + [0, 0.03, 0]], [0.035, 0.018, 0.014], 8, rf.COPPER)
    rf.vine(r.m, "cloth", [o + [0, 1.19, 0] + Z * 0.01, o + X * 0.03 + [0, 1.10, 0] + Z * 0.02, o + X * 0.05 + [0, 0.86, 0] + Z * 0.01], [0.032, 0.014, 0.012], 7, "#A5452E")
    p.light(spot(STEP * 27 - 7, -1.7, 1.9), "#FFB468", 1.6, 4.0, far=40)
    r.done(60)


def furnish_all(p, doors, beds):
    quay(p)
    harbour(p, doors)
    market(p, doors)
    mending(p, doors)
    garden(p, doors)
    clinic(p, doors)
    cells(p, doors, beds)
    galley(p, doors)
    passage(p, doors)
    keeper(p, doors)
