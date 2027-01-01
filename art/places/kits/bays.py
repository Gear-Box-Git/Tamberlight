"""Bays with a sliding roof, for ground ports. One model per size, stood up as often as a port needs. See docs/HANGARS.md.

Frame: origin on the floor in the middle, the ship's nose towards -Z, the lift car in the +Z end wall.
The roof is `door_main_1`... from -Z to +Z. Half of the leaves slide beyond each end and lie there in a stack, one over
another, so that nothing is left over the pad. The leaf next to an end is the lowest; the two in the middle are the highest.
Each leaf runs on its own rail on top of the side walls, which is why each one is wider than the one under it.
"""
from dataclasses import dataclass

import numpy as np

from ..kit.mesh import Mesh, rx, ry, rz
from ..kit.place import Place
from . import concourse
from .hangar import KIT as HANGAR
from .station import KIT as STATION

NUMBERS = range(5, 23)   # the bays a port may stand these up as; the game shows the right one
GIRDER = 0.6             # depth of the girder along the top of each side wall
LEAF_T, STEP_UP, FIRST = 0.28, 0.45, 0.3    # a leaf's thickness, one leaf to the next one up, the lowest one over the wall
HALF_0, HALF_STEP = 0.45, 0.4               # how far past the inner face the lowest leaf reaches, and each next one further


@dataclass
class Size:
    name: str
    x: float            # half inner width, wall face to wall face
    z: float            # half inner length
    h: float            # top of the walls; the closed roof is above this
    per_end: int        # roof leaves to each end
    seconds: float      # to open the roof

    @property
    def leaf(self):
        return self.z / self.per_end

    @property
    def edge(self):     # outer edge of the girders
        return self.x + HALF_0 + HALF_STEP * (self.per_end - 1) + 0.25

    @property
    def end(self):      # where the girders stop, beyond the stacks
        return self.z + self.leaf + 0.35

    def under(self, k):
        return self.h + FIRST + STEP_UP * k


def numbered(p, mat, words, size, at, rot=np.eye(3), out=False, **k):
    """Lettering with the bay's number in it, {}. All of them are made; the game shows the bay's own."""
    lots = p.__dict__.setdefault("numbers", {})
    for n in NUMBERS:
        lots.setdefault((n, out), Mesh()).text(mat, words.format(n), size, at, rot, 0.0, **k)


def numbers(p):
    for (n, out), m in p.numbers.items():
        p.own_mesh(f"number_{n}{'_out' * out}", m, group=f"home_{n}", solid=False, shadow=False, far=450 if out else 120)


def solid(m, mat, x0, x1, y0, y1, z0, z1, bevel=0.03, **k):
    """A slab that can't be walked through."""
    m.slab(mat, x0, x1, y0, y1, z0, z1, bevel=bevel, **k)
    m.collide((x1 - x0, y1 - y0, z1 - z0), ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2))


def shell(p, s):
    """Floor, walls, girders and the lift house: what is seen from inside and out, and always drawn."""
    m = Mesh()
    X, Z, H, E, end = s.x, s.z, s.h, s.edge, s.end
    solid(m, "concrete", -X - 0.7, X + 0.7, -0.5, 0.0, -Z - 0.8, Z + 0.3, bevel=0)
    m.collide((2 * X + 1.4, 0.5, 0.5), (0, -0.25, Z + 0.55))
    for a, b in ((-X - 0.7, -1.6), (1.6, X + 0.7)):
        m.slab("concrete", a, b, -0.5, 0.0, Z + 0.3, Z + 0.8, bevel=0)
    for sx in (-1, 1):
        solid(m, "concrete", *sorted((sx * X, sx * (X + 0.7))), 0, H - GIRDER, -Z - 0.8, Z + 0.8, bevel=0.02)
        solid(m, "steel_dark", *sorted((sx * X, sx * E)), H - GIRDER, H, -end, end, bevel=0.05)
    # end walls. The -Z one is whole
    solid(m, "concrete", -X, X, 0, H, -Z - 0.8, -Z, bevel=0.02)
    # the +Z one: a thin lining with the door in it, a pocket for the car's leaves behind, then the wall proper round the car
    w, h = concourse.DOOR_W, concourse.DOOR_H
    for a, b, c, d in ((-X, -w / 2, 0, H), (w / 2, X, 0, H), (-w / 2, w / 2, h, H)):
        solid(m, "concrete", a, b, c, d, Z, Z + 0.1, bevel=0)
    for a, b, c, d in ((-X, -1.6, 0, H), (1.6, X, 0, H), (-1.6, 1.6, 2.65, H)):
        solid(m, "concrete", a, b, c, d, Z + 0.1, Z + 0.3, bevel=0)
    for a, b, c, d in ((-X, -1.3, 0, H), (1.3, X, 0, H), (-1.3, 1.3, 2.65, H)):
        solid(m, "concrete", a, b, c, d, Z + 0.3, Z + 0.8, bevel=0)
    # lift house
    for sx in (-1, 1):
        solid(m, "concrete", *sorted((sx * 1.6, sx * 2.2)), -0.5, 3.2, Z + 0.8, Z + 3.5)
    solid(m, "concrete", -1.6, 1.6, -0.5, 3.2, Z + 3.1, Z + 3.5)
    solid(m, "steel_dark", -2.4, 2.4, 3.2, 3.5, Z + 0.8, Z + 3.7)
    m.slab("steel_dark", -1.6, 1.6, -0.5, -0.06, Z + 0.8, Z + 3.1, bevel=0)
    p.own_mesh("shell", m)


def lift(p, s):
    m = Mesh()
    Z = s.z
    w, h = concourse.DOOR_W, concourse.DOOR_H
    for sx in (-1, 1):
        m.slab("yellow", *sorted((sx * w / 2, sx * (w / 2 + 0.12))), 0, h + 0.12, Z - 0.05, Z + 0.012, bevel=0.012)
        m.slab("steel_dark", *sorted((sx * (w / 2 - 0.012), sx * (w / 2 + 0.012))), 0, h + 0.02, Z + 0.09, Z + 0.2, bevel=0)
    m.slab("yellow", -w / 2, w / 2, h, h + 0.12, Z - 0.05, Z + 0.012, bevel=0.012)
    m.slab("steel_dark", -w / 2, w / 2, h - 0.012, h + 0.012, Z + 0.09, Z + 0.2, bevel=0)
    m.slab("steel_clean", -w / 2, w / 2, -0.02, 0.006, Z - 0.03, Z + 0.34, bevel=0)
    m.box("black", (2.5, 0.52, 0.1), (0, h + 0.5, Z - 0.05), bevel=0.012)
    m.box("yellow", (2.5, 0.05, 0.104), (0, h + 0.265, Z - 0.05), bevel=0.004)
    back = ry(180)
    m.text("sign_ink", "Lift to the hall", 0.2, (0, h + 0.5, Z - 0.102), back, 0.0)
    m.text("sign_amber", "Ship desks, shops, work", 0.085, (0, h + 0.34, Z - 0.102), back, 0.0)
    m.box("steel_clean", (0.1, 0.2, 0.012), (-w / 2 - 0.3, 1.2, Z - 0.006), bevel=0.003)
    m.cyl("lamp_green", 0.022, 0.012, (-w / 2 - 0.3, 1.22, Z - 0.012), rx(-90), seg=12, color=0.35)
    p.own_mesh("wall_lift", m)
    concourse.add_ride(p, "ring", (0, 0, Z + 1.5), ry(180), 180, "TO THE HALL", "Go to the hall")
    p.volume("gravity_ring_lift", "gravity", (0, 1.4, Z + 2.0), (3.0, 3.4, 3.2), (0, -9.81, 0))
    p.volume("interior_ring_lift", "interior", (0, 1.4, Z + 2.0), (3.0, 3.4, 3.2))


def leaf(s, k, sign):
    """Roof leaf `k` counted from the end on side `sign` (-1 is the nose end). Built round the middle of its own span, whose
    length runs along Z; y = 0 is its underside."""
    m = Mesh()
    L = s.leaf
    a = s.z - (k + 1) * L - 0.1                      # along Z, away from the middle of the bay
    b = s.z - k * L + (0.25 if k == 0 else 0.1)
    if k == s.per_end - 1:
        a = 0.005                                     # the two in the middle meet
    mid, ln = (a + b) / 2, b - a
    z = lambda v: sign * (v - mid)                    # from distance out of the middle of the bay
    hw = s.x + HALF_0 + HALF_STEP * k
    m.box("hull_grey", (2 * hw, 0.08, ln), (0, LEAF_T - 0.04, 0), bevel=0.01)
    for v in (a + 0.1, mid, b - 0.1):                 # cross girders under the skin, full width
        m.box("steel_dark", (2 * hw - 0.1, 0.2, 0.18), (0, 0.1, z(v)), bevel=0)
    n = max(4, int(2 * hw / 4.5))
    for i in range(n + 1):                            # and stringers along it
        x = -hw + 0.12 + (2 * hw - 0.24) * i / n
        m.box("steel_dark", (0.14, 0.2, ln - 0.06), (x, 0.1, 0), bevel=0)
    for i in range(n):                                # ridges on top, so that it reads from the air
        x = -hw + 0.12 + (2 * hw - 0.24) * (i + 0.5) / n
        m.box("wall_panel_dark", (0.3, 0.07, ln - 0.5), (x, LEAF_T + 0.035, 0), bevel=0.02)
    for v in (a + 0.14, b - 0.14):
        m.box("steel", (2 * hw - 0.3, 0.09, 0.2), (0, LEAF_T + 0.045, z(v)), bevel=0.02)
    drop = s.under(k) - s.h - 0.12                    # side skirts to just over the girder, with the rollers behind them
    for sx in (-1, 1):
        x = sx * (hw - 0.03)
        m.box("steel_dark", (0.06, drop + 0.1, ln - 0.04), (x, (0.1 - drop) / 2, 0), bevel=0)
        m.box("yellow", (0.012, 0.1, ln - 0.04), (x + sx * 0.036, 0.16, 0), bevel=0)
        for v in (a + 0.6, b - 0.6):
            m.rod("steel", (x - sx * 0.14, -drop + 0.08, z(v)), (x - sx * 0.02, -drop + 0.08, z(v)), 0.1, seg=8, caps=True)
    if k:                                             # a lip over the leaf below, which it slides clear of
        m.box("rubber", (2 * hw - 2 * HALF_STEP - 0.3, 0.13, 0.05), (0, -0.065, z(b - 0.05)), bevel=0)
    else:
        m.box("rubber", (2 * hw - 0.3, 0.2, 0.06), (0, -0.1, z(b - 0.04)), bevel=0)
    if k == s.per_end - 1:                            # warning stripes where the middle pair meet
        count = int(2 * hw / 1.2)
        for i in range(count):
            x0, w = -hw + 2 * hw * i / count, 2 * hw / count
            m.box("yellow" if i % 2 else "black", (w, 0.012, 0.7), (x0 + w / 2, LEAF_T + 0.006, z(0.4)), bevel=0)
    m.collide((2 * hw, LEAF_T, ln), (0, LEAF_T / 2, 0))
    return m, sign * mid, sign * (s.z + 0.05 + ln / 2)


def roof(p, s):
    """The leaves, their rails and the desk that moves them."""
    X, Z, H = s.x, s.z, s.h
    desk = (X - 0.7, 0, -Z + 3.4)
    n = s.per_end
    for i in range(2 * n):
        sign, k = (-1, i) if i < n else (1, 2 * n - 1 - i)
        m, shut, stowed = leaf(s, k, sign)
        p.moving(f"door_main_{i + 1}", "door", m, (0, s.under(k), shut), (0, 0, stowed - shut), s.seconds, radius=2.0, use_at=(desk[0] - 0.8, 0, desk[2]))
    p.put("pr_terminal_door", desk, -90)
    rails = Mesh()
    for k in range(n):
        x = X + HALF_0 + HALF_STEP * k - 0.12
        for sx in (-1, 1):
            rails.box("steel", (0.08, 0.06, 2 * s.end - 0.2), (sx * x, H + 0.03, 0), bevel=0.012)
    for sx in (-1, 1):
        for e in (-1, 1):                             # buffers at the ends of the rails
            solid(rails, "yellow", *sorted((sx * (X + 0.15), sx * (s.edge - 0.05))), H, H + 0.1, *sorted((e * (s.end - 0.08), e * s.end)), bevel=0.02)
    p.own_mesh("rails", rails)


def markings(p, s):
    m = Mesh()
    X, Z = s.x, s.z
    bx, bz = X - 3.0, Z - 3.0
    line = lambda x0, x1, z0, z1, mat="yellow", c=0.9: m.slab(mat, x0, x1, 0.001, 0.007, z0, z1, bevel=0, color=c)
    for sx in (-1, 1):
        line(*sorted((sx * bx, sx * (bx - 0.2))), -bz, bz)
        line(-bx, bx, *sorted((sx * bz, sx * (bz - 0.2))))
    for z in np.arange(-bz + 1.5, bz - 6.5, 3.0):
        line(-0.09, 0.09, z, z + 1.7, "paint_white", 0.8)
    r = 2.6 if s.x < 20 else 4.2
    numbered(p, "yellow", "{}", r, (0, 0.009, bz - 1.3), rx(-90), color=0.9)
    back = ry(180)
    for sx in (-1, 1):
        numbered(p, "paint_white", "{}", r * 0.8, (sx * 5.2, 1.4, Z - 0.004), back, color=0.9)
    p.own_mesh("markings", m, solid=False, shadow=False)


def volumes(p, s):
    X, Z, H = s.x, s.z, s.h
    p.volume("gravity_bay", "gravity", (0, H / 2, 0), (2 * X, H + 0.5, 2 * Z), (0, -9.81, 0))
    p.volume("interior_bay", "interior", (0, H / 2, 0), (2 * X, H + 0.5, 2 * Z))
    p.volume("bay_pit", "keep_clear", (0, (H - 3) / 2, 0), (2 * X - 5.0, H - 3, 2 * Z - 5.0))
    p.volume("sweep_door", "keep_clear", (0, (H + s.under(s.per_end)) / 2, 0), (2 * s.edge, s.under(s.per_end) - H, 2 * s.end))
    p.probe((0, H / 2, 0), (2 * X, H, 2 * Z), "#A39687", 0.75)


def views(p, s):
    X, Z, H, end = s.x, s.z, s.h, s.end
    eye = 1.7
    p.view("in_to_lift", (-X * 0.5, eye, -Z * 0.65), (X * 0.2, 2.6, Z), 80)
    p.view("in_to_nose", (X * 0.55, eye, Z * 0.7), (-X * 0.3, H * 0.35, -Z), 80)
    p.view("in_left", (X * 0.7, eye + 2, 0), (-X, H * 0.35, -3), 85)
    p.view("in_right", (-X * 0.7, eye + 2, 0), (X, H * 0.35, 3), 85)
    p.view("in_lift", (0.6, eye, Z - 5), (-0.2, 1.4, Z), 70)
    p.view("in_desk", (-X + 4.5, eye, 1.5), (-X, 1.1, -2.5), 60)
    p.view("in_up", (X * 0.4, eye, Z * 0.5), (-X * 0.2, H + 2, -Z * 0.3), 95)
    p.view("in_corner", (-X + 2, H - 2, Z - 2), (X * 0.4, 0, -Z * 0.5), 90)
    far = max(X, Z) * 2.3
    for name, dx, dz in (("front", 0, -1), ("back", 0, 1), ("left", -1, 0), ("right", 1, 0), ("q1", 0.7, -0.75), ("q3", -0.7, 0.75)):
        p.view(f"out_{name}", (dx * far, eye, dz * far), (0, H * 0.55, 0), 60)
    p.view("air_high", (far * 0.5, far * 1.1, far * 0.7), (0, 0, 0), 55)
    p.view("air_low", (-far * 0.75, H * 2.4, -far * 0.75), (0, H * 0.5, 0), 55)
    p.view("edge", (X + 5.5, H + 4.0, end + 5), (X - 1, H, 0), 70)
    p.view("over", (0.01, far * 1.5, 0.02), (0, 0, 0), 55)


def build(s):
    p = Place(s.name, [STATION, HANGAR, concourse.KIT])
    shell(p, s)
    lift(p, s)
    roof(p, s)
    markings(p, s)
    p.put("pr_terminal_ship", (-s.x + 0.75, 0, -2.0), 90)
    p.point("term_ship", "terminal", (-s.x + 1.6, 0, -2.0), 1.6, label="Ship")
    p.spawn("pad_1", (0, 0, 0), 0)
    volumes(p, s)
    numbers(p)
    views(p, s)
    return p
