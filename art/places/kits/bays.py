"""Bays with a sliding roof, for ground ports. One model per size, stood up as often as a port needs. See docs/HANGARS.md.

Frame: origin on the floor in the middle, the ship's nose towards -Z, the lift car in the +Z end wall.
The roof is `door_main_1`... from -Z to +Z. Half of the leaves slide beyond each end and lie there in a stack, one over
another, so that nothing is left over the pad. The leaf next to an end is the lowest; the two in the middle are the highest.
Each leaf runs on its own rail on top of the side walls, which is why each one is wider than the one under it.
"""
from dataclasses import dataclass

import numpy as np

from ..kit.mesh import Mesh, rx, ry, rz, smooth_path, text_width
from ..kit.place import Place
from . import concourse
from . import hullwork as hw
from .hangar import KIT as HANGAR
from .station import KIT as STATION

NUMBERS = range(5, 23)   # the bays a port may stand these up as; the game shows the right one
LAMPS_TOP = 9.95         # of the lift's headframe, under the lowest leaf of the smallest roof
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


def unmarked(m):
    """Drops hullwork's marks for how far a fitting is seen from: here each model is drawn or not as a whole."""
    for mat in [x for x in m.parts if "~" in x]:
        m.parts.setdefault(mat.partition("~")[0], []).extend(m.parts.pop(mat))
    return m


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
    # The lamps that go by the car's slot are as on the Ring, but fewer: this shaft stands in the open and must end under the roof.
    lamps = p.own["ride_ring"]
    for mat, parts in lamps.parts.items():
        lamps.parts[mat] = [q for q in parts if q[0][:, 1].max() < LAMPS_TOP]
    next(q for q in p.points if q["name"] == "ride_ring")["travel"] = np.array([0, -7.5, 0])
    t = Mesh()
    for sx in (-1, 1):                                # the headframe over the lift house, which holds the lamps
        solid(t, "steel_dark", *sorted((sx * 0.75, sx * 1.0)), 3.5, LAMPS_TOP, Z + 2.7, Z + 3.4)
    solid(t, "wall_panel_dark", -0.75, 0.75, 3.5, LAMPS_TOP, Z + 3.25, Z + 3.4, bevel=0)
    solid(t, "wall_panel_dark", -0.75, 0.75, 3.5, LAMPS_TOP, Z + 2.62, Z + 2.74, bevel=0)
    solid(t, "steel_dark", -1.1, 1.1, LAMPS_TOP - 0.1, LAMPS_TOP, Z + 2.55, Z + 3.5)
    p.own_mesh("headframe", t, group="hull")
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
        a = 0.0                                       # the two in the middle meet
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
    drop = s.under(k) - s.h - 0.01                    # side skirts right down to the girder, shutting the sky out, rollers behind
    for sx in (-1, 1):
        x = sx * (hw - 0.03)
        m.box("steel_dark", (0.06, drop + 0.1, ln), (x, (0.1 - drop) / 2, 0), bevel=0)
        m.box("yellow", (0.012, 0.1, ln - 0.04), (x + sx * 0.036, 0.16, 0), bevel=0)
        for v in (a + 0.6, b - 0.6):
            m.rod("steel", (x - sx * 0.14, -drop + 0.08, z(v)), (x - sx * 0.02, -drop + 0.08, z(v)), 0.1, seg=8, caps=True)
    if k:                                             # a lip over the leaf below, which it slides clear of
        m.box("rubber", (2 * hw - 2 * HALF_STEP - 0.04, 0.13, 0.05), (0, -0.065, z(b - 0.05)), bevel=0)
        for sx in (-1, 1):                            # and where it reaches past that one, its end is shut down to the rail
            m.box("steel_dark", (HALF_STEP, drop - 0.06, 0.05), (sx * (hw - HALF_STEP / 2), -(drop - 0.06) / 2, z(b - 0.05)), bevel=0)
    else:                                             # the end over the end wall
        m.box("rubber", (2 * hw - 0.3, 0.31, 0.06), (0, -0.155, z(b - 0.04)), bevel=0)
        for sx in (-1, 1):
            m.box("steel_dark", (0.16, drop - 0.06, 0.06), (sx * (hw - 0.08), -(drop - 0.06) / 2, z(b - 0.04)), bevel=0)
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


def bays_along(s):
    """The side walls are divided by columns into bays about 5.5 m long: the columns' z, then each bay's middle."""
    n = round(2 * s.z / 5.5)
    z = [-s.z + 0.25 + (2 * s.z - 0.5) * i / n for i in range(n + 1)]
    return z, [(a + b) / 2 for a, b in zip(z, z[1:])]


def column(m, x, z, h, turn):
    """Steel column against a wall, standing 0.25 m out towards the yaw `turn`."""
    r = ry(turn)
    q = Mesh()
    for d in (0.02, 0.23):
        q.box("steel_dark", (0.5, h, 0.04), (0, h / 2, d), bevel=0.006)
    q.box("steel_dark", (0.06, h, 0.2), (0, h / 2, 0.125), bevel=0)
    q.box("steel_dark", (0.66, 0.05, 0.3), (0, 0.025, 0.15), bevel=0.01)
    for i in range(5):                                # crash stripes
        q.box("yellow" if i % 2 == 0 else "black", (0.52, 0.24, 0.012), (0, 0.17 + 0.24 * i, 0.252), bevel=0)
    m.merge(q, (x, 0, z), r)
    m.collide((0.52, h, 0.26), np.array([x, h / 2, z]) + r @ np.array([0, 0, 0.13]), r)


def cladding(m, a, b, y0, y1, out, step=0.55, mat="wall_panel_dark"):
    """Ribbed steel sheet on a wall from the floor point `a` to `b`, facing `out`."""
    a, b, out = (np.asarray(v, float) for v in (a, b, out))
    L = np.linalg.norm(b - a)
    t = (b - a) / L
    r = np.column_stack([t, (0, 1, 0), out])
    mid = (a + b) / 2
    up = np.array([0, 1.0, 0])
    m.box(mat, (L, y1 - y0, 0.02), mid + up * (y0 + y1) / 2 + out * 0.01, r, skip="-z")
    n = int(L / step)
    for i in range(n):
        c = a + t * L * (i + 0.5) / n
        m.box(mat, (step * 0.42, y1 - y0, 0.05), c + up * (y0 + y1) / 2 + out * 0.045, r, skip="-z-y+y", color=1.12)
    for y in (y0, y1, (y0 + y1) / 2):
        m.box("steel_dark", (L, 0.14, 0.09), mid + up * y + out * 0.045, r, skip="-z")


def coil(m, at, out, mat="plastic_orange", r=0.34):
    """A hose hung up in loops on a bracket on the wall."""
    at, out = np.asarray(at, float), np.asarray(out, float)
    side = np.cross((0, 1, 0), out)
    m.box("steel_dark", (0.12, 0.12, 0.22), at + out * 0.11 + (0, r, 0), ry(np.degrees(np.arctan2(out[0], out[2]))), bevel=0.02)
    for k in range(4):
        q = r - 0.012 * k
        a = np.linspace(0, 2 * np.pi, 21)
        pts = at + out * (0.08 + 0.035 * k) + np.outer(q * np.cos(a), side) + np.outer(r - q + q * np.sin(a), (0, 1, 0))
        m.tube(mat, pts, 0.022, 6, caps=False)
    end = at + out * 0.2 - (0, r, 0)
    m.tube(mat, [end, end - (0, 0.35, 0) + side * 0.06], 0.022, 6)
    m.cyl("steel_satin", 0.035, 0.1, end - (0, 0.45, 0) + side * 0.06, seg=8)


def vent(m, at, face, w, h):
    """Louvred grille, shut at the back."""
    at = np.asarray(at, float)
    q = Mesh()
    q.box("black", (w + 0.2, h + 0.2, 0.02), (0, 0, 0.01), bevel=0)
    for x in (-w / 2 - 0.06, w / 2 + 0.06):
        q.box("steel", (0.14, h + 0.26, 0.16), (x, 0, 0.08), bevel=0.02)
    for y in (-h / 2 - 0.06, h / 2 + 0.06):
        q.box("steel", (w - 0.02, 0.14, 0.16), (0, y, 0.08), bevel=0.02)
    for i in range(int(h / 0.16)):
        q.box("steel_dark", (w, 0.012, 0.13), (0, -h / 2 + 0.08 + 0.16 * i, 0.08), rx(38), bevel=0)
    m.merge(q, at, face)


def flood_lamp(p, m, at, out, energy, reach, shadow):
    """A floodlight on a column or wall, throwing its light into the bay."""
    at, out = np.asarray(at, float), np.asarray(out, float)
    yaw = np.degrees(np.arctan2(out[0], out[2]))
    r = ry(yaw) @ rx(35)
    m.box("steel_dark", (0.14, 0.14, 0.4), at + out * 0.2, ry(yaw), bevel=0.02)
    head = at + out * 0.46
    m.box("steel_dark", (0.9, 0.36, 0.22), head, r, bevel=0.04)
    m.box("lamp_cool", (0.76, 0.24, 0.02), head + r @ np.array([0, 0, 0.115]), r, bevel=0, color=0.7)
    p.light(head + r @ np.array([0, 0, 0.3]), "#FFE8C8", energy, reach, spot=68, aim=r @ np.array([0, 0, 1.0]), shadow=shadow, far=90)


def inside(p, s):
    """Columns, cladding, pipes, lamps and what stands and hangs round the walls."""
    X, Z, H = s.x, s.z, s.h
    top = H - GIRDER
    m = Mesh()
    cols, mids = bays_along(s)
    for sx in (-1, 1):
        for z in cols:
            column(m, sx * X, z, top, -90 * sx)
        cladding(m, (sx * X, 0, -Z), (sx * X, 0, Z), 4.3, top - 0.25, (-sx, 0, 0))
    ex = [x for x in (-X * 0.62, X * 0.62)] + ([-X * 0.3, X * 0.3] if X > 20 else [])
    for x in ex:
        column(m, x, -Z, H, 0)
        column(m, x, Z, H, 180)
    cladding(m, (-X, 0, -Z), (X, 0, -Z), 4.3, H - 0.25, (0, 0, 1))
    cladding(m, (-X, 0, Z), (X, 0, Z), 4.3, H - 0.25, (0, 0, -1))
    # lines where one pour of concrete met the next
    for y in (1.45, 2.9):
        for sx in (-1, 1):
            m.slab("steel_dark", *sorted((sx * X, sx * (X - 0.006))), y, y + 0.025, -Z, Z, bevel=0)
        m.slab("steel_dark", -X, X, y, y + 0.025, -Z, -Z + 0.006, bevel=0)
        for a, b in ((-X, -1.4), (1.4, X)):
            m.slab("steel_dark", a, b, y, y + 0.025, Z - 0.006, Z, bevel=0)
    # pipes along the side walls and the nose end, clamped to the wall
    for y, r, mat in ((3.45, 0.09, "red"), (3.72, 0.06, "steel"), (3.93, 0.04, "yellow")):
        for sx in (-1, 1):
            m.rod(mat, (sx * (X - 0.34), y, -Z + 0.34), (sx * (X - 0.34), y, Z - 0.34), r, seg=8, caps=True)
        m.rod(mat, (-X + 0.34, y, -Z + 0.34), (X - 0.34, y, -Z + 0.34), r, seg=8, caps=True)
    for sx in (-1, 1):
        for z in mids:
            m.box("steel_dark", (0.36, 0.7, 0.07), (sx * (X - 0.18), 3.68, z), bevel=0.01)
    for x in np.linspace(-X + 2, X - 2, max(3, int(X / 2.7))):
        m.box("steel_dark", (0.07, 0.7, 0.36), (x, 3.68, -Z + 0.18), bevel=0.01)
    # lamps: high on columns, and one over the lift
    inner = cols[1:-1]
    per = 2 if X < 20 else 3
    for sx in (-1, 1):
        for i in range(per):
            z = inner[round((len(inner) - 1) * (i + 0.5) / per)]
            flood_lamp(p, m, (sx * (X - 0.25), min(H - 2.2, 12.0), z), (-sx, 0, 0), 6.0 if X < 20 else 15.0, 24 if X < 20 else 40, True)
    m.box("steel_dark", (1.5, 0.16, 0.4), (0, 3.7, Z - 0.2), bevel=0.04)
    m.box("lamp_warm", (1.3, 0.02, 0.28), (0, 3.615, Z - 0.22), bevel=0)
    p.light((0, 3.4, Z - 0.7), "#FFC98A", 1.6, 9, far=45)
    for sx in (-1, 1):
        p.light((sx * (X - 3.0), 4.0, -Z + 5.0), "#FFD9A8", 1.0, 12, far=45)
    # what stands and hangs in each bay of the side walls
    left = ("lockers", "crates", "cabinet", "reel", "drums", "coil", "bench", "vent", "cart", "crates", "coil", "cabinet")
    right = ("empty", "bench", "coil", "crates", "cart", "cabinet", "drums", "lockers", "vent", "coil", "reel", "crates")
    for sx, plan in ((-1, left), (1, right)):
        out = np.array([-sx, 0, 0.0])
        face, yaw = ry(-90 * sx), -90 * sx
        for j, z in enumerate(mids):
            kind = plan[j % len(plan)]
            if sx < 0 and abs(z + 2.0) < 3.2:         # the ship desk
                kind = "coil_far"
            if sx > 0 and j == 0:                     # the roof desk
                continue
            wall = lambda d, y, dz=0.0: (sx * (X - d), y, z + dz)
            if kind == "lockers":
                for dz in (-0.65, 0.65):
                    p.put("pr_locker", wall(0.27, 0, dz), yaw)
            elif kind == "crates":
                for n, d, y, dz, a in (("orange", 0.68, 0, -0.75, 3), ("green", 0.68, 0, 0.6, -4), ("white", 0.7, 1.25, -0.6, 7)):
                    p.put(f"pr_crate_{n}", wall(d, y, dz), a)
            elif kind == "drums":
                for d, dz, a in ((0.34, -0.9, 20), (0.34, -0.25, 140), (0.36, 0.45, 75), (0.95, -0.5, 300)):
                    p.put("pr_drum", wall(d, 0, dz), a)
            elif kind == "bench":
                p.put("pr_bench", wall(0.26, 0), yaw)
                coil(m, wall(0, 2.2, 1.4), out, "rubber", 0.28)
            elif kind == "cart":
                p.put(f"pr_tool_cart_{('teal', 'red', 'yellow')[j % 3]}", wall(0.34, 0, -0.4), yaw)
                p.put("pr_cone", wall(0.4, 0, 1.2), 20)
            elif kind == "reel":
                p.put("hg_hose_reel", wall(0.62, 0), 90)
            elif kind == "cabinet":
                hw.cabinet(m, wall(0, 1.7, -0.8), face, 1.2, 1.7, 0.4, "POWER", "blue_grey")
                hw.cabinet(m, wall(0, 1.4, 0.8), face, 0.9, 1.0, 0.3, "AIR", "yellow")
                m.collide((0.48, 2.6, 1.25), wall(0.24, 1.3, -0.8)).collide((0.4, 1.9, 0.95), wall(0.2, 0.95, 0.8))
            elif kind == "vent":
                vent(m, wall(0, 2.0), face, 2.2, 1.3)
            elif kind.startswith("coil"):
                coil(m, wall(0, 2.1, 1.8 if kind == "coil_far" else -0.6), out)
                if kind == "coil":
                    coil(m, wall(0, 2.1, 0.7), out, "rubber")
    # the two ends
    for x, z, n, y in ((-X + 1.0, -Z + 1.0, "green", 0), (-X + 2.4, -Z + 0.9, "white", 0), (-X + 1.1, -Z + 1.0, "orange", 1.25),
                       (X - 5.0, -Z + 0.95, "teal", 0), (X - 3.6, -Z + 1.0, "orange", 0)):
        p.put(f"pr_crate_{n}", (x, y, z), 4 if y else -3)
    for i, x in enumerate((1.5, 2.2, 2.9)):
        p.put("pr_drum", (x, 0, -Z + 0.36), 40 * i)
    p.put("pr_workbench_b", (-X + 2.8, 0, Z - 0.44), 180)             # clear of the painted numbers by the lift
    p.put("pr_locker", (X - 2.0, 0, Z - 0.27), 180)
    p.put("pr_locker", (X - 3.3, 0, Z - 0.27), 180)
    p.put("pr_workbench", (-X * 0.62 + 2.2, 0, -Z + 0.42), 0) if X > 20 else None
    p.put("hg_worklight", (-X + 2.0, 0, Z - 3.0), 140)
    for x, z in ((-1.9, Z - 0.5), (X - 4.5, -Z + 3.0)):
        p.put("pr_cone", (x, 0, z), 31)
    # hoses across the floor, from the wall to where a ship stands
    for pts, mat, r in ((((-X + 0.1, 0.03, 6.5), (-X + 2.2, 0.03, 6.0), (-X + 3.4, 0.03, 3.2), (-X + 5.0, 0.03, 3.8), (-X + 5.4, 0.03, 1.6)), "plastic_orange", 0.035),
                        (((X - 0.1, 0.03, -5.0), (X - 2.6, 0.03, -4.4), (X - 3.4, 0.03, -1.0), (X - 5.2, 0.03, 0.2), (X - 5.0, 0.03, 2.4)), "rubber", 0.03)):
        m.tube(mat, smooth_path(list(pts), 8), r, 6)
    p.own_mesh("walls_inside", unmarked(m), far=250)


def floor_wear(p, s):
    """Drain channels, oil, and the dust that blows in and lies along the walls."""
    X, Z = s.x, s.z
    g = np.random.default_rng(int(X * 10))
    m = Mesh()
    for sx in (-1, 1):                                # drains down both sides, under gratings
        x = sx * (X - 2.4)
        m.slab("black", x - 0.17, x + 0.17, 0.001, 0.004, -Z + 0.6, Z - 0.6, bevel=0)
        for e in (-1, 1):
            m.slab("steel", x + e * 0.17 - 0.025, x + e * 0.17 + 0.025, 0.001, 0.012, -Z + 0.6, Z - 0.6, bevel=0)
        for z in np.arange(-Z + 0.75, Z - 0.6, 0.35):
            m.box("steel", (0.34, 0.008, 0.07), (x, 0.007, z), skip="-y")

    def blot(mat, x, z, r, y, n=14, rough=0.2, sx=1.3, shade=1.0):
        a = np.arange(n) * 2 * np.pi / n
        ph = g.random(2) * 6.28
        q = r * (1 + rough * np.sin(2 * a + ph[0]) + rough * np.sin(3 * a + ph[1]))
        P = np.column_stack([x + q * np.cos(a) * sx, 0 * a + y, z + q * np.sin(a)])
        V = np.vstack([P, [[x, y, z]]])
        m.add(mat, V, np.tile([0, 1.0, 0], (n + 1, 1)), V[:, [0, 2]], [(k, (k + 1) % n, n) for k in range(n)], shade)

    for x, z, r in ((-1.8, 3.5, 0.7), (1.4, 5.0, 0.45), (0.3, -5.5, 0.6), (-X * 0.4, -Z * 0.2, 0.4), (X * 0.35, Z * 0.4, 0.5), (-X + 3.5, 4.0, 0.4)):
        for k in range(3):
            blot("stain", x, z, r * (1 - 0.24 * k), 0.0085 + 0.0004 * k)
    for sx in (-1, 1):                                # wheel and skid marks under where the ship stands
        for k in range(3):
            m.slab("stain", sx * 2.4 + 0.1 * k - 0.16, sx * 2.4 + 0.1 * k - 0.08, 0.0088 + 0.0002 * k, 0.0089 + 0.0002 * k, -3.0 + 1.3 * k, 6.0 + 0.7 * k, bevel=0)
    for sx in (-1, 1):
        for i in range(int(2 * Z / 2.2)):             # dust drifted against the walls, thickest in the corners
            z = -Z + 1.1 + 2.2 * i + g.random() * 0.6
            deep = 0.25 + 0.35 * g.random() + 0.7 * max(0, abs(z) / Z - 0.8) * 5
            blot("dust", sx * (X - 0.05 - deep * 0.25), z, deep, 0.0095 + 0.00006 * (i % 7), 10, 0.25, 0.45, 0.7)
    for i in range(int(2 * X / 2.6)):
        x = -X + 1.3 + 2.6 * i + g.random()
        blot("dust", x, -Z + 0.35, 0.3 + 0.3 * g.random(), 0.0101 + 0.00006 * (i % 5), 10, 0.2, 2.2, 0.7)
    for x, z in ((-X, -Z), (X, -Z), (-X, Z), (X, Z)):
        m.sphere("dust", 0.9, (x - np.sign(x) * 0.25, -0.02, z - np.sign(z) * 0.25), seg=10, rings=3, squash=0.16, half=True, color=0.7)
    p.own_mesh("floor_wear", m, solid=False, shadow=False, far=150)


def stripes(m, a, b, h, out, w=0.8):
    """A band of yellow and black from `a` to `b` (its middle line), `h` high, on a face looking `out`."""
    a, b, out = (np.asarray(v, float) for v in (a, b, out))
    L = np.linalg.norm(b - a)
    t = (b - a) / L
    r = np.column_stack([t, (0, 1, 0), out])
    n = max(2, int(L / w))
    for i in range(n):
        m.box("yellow" if i % 2 else "black", (L / n, h, 0.02), a + t * L * (i + 0.5) / n + out * 0.01, r, skip="-z")


def outside(p, s):
    """What is seen from the street and from the air: ribs, plinth, the piers under the ends of the rails, parapets, pipes,
    stripes, lamps and the bay's number."""
    X, Z, H, E, end = s.x, s.z, s.h, s.edge, s.end
    top = H - GIRDER
    W = X + 0.7                                       # the walls' outer face
    m, low = Mesh(), Mesh()
    cols, mids = bays_along(s)
    deep = E - W
    for sx in (-1, 1):
        for z in cols:                                # buttresses under the girder
            m.prism("concrete", [(0, 0), (deep - 0.05, 0), (deep - 0.05, 1.4), (deep * 0.55, top), (0, top)], 0.6,   # out, and up
                    (sx * W, 0, z - 0.3), np.array([[sx, 0, 0], [0, 0, 1], [0, 1, 0]], float))
            m.collide((deep * 0.7, top, 0.6), (sx * (W + deep * 0.35), top / 2, z))
            low.box("steel_dark", (0.1, 0.5, 0.66), (sx * (E + 0.02), H - 0.3, z), bevel=0.02)
        solid(m, "concrete", *sorted((sx * W, sx * (W + 0.14))), 0, 1.1, -Z - 0.8, Z + 0.8, bevel=0.05)
        stripes(m, (sx * E, H - 0.3, -end), (sx * E, H - 0.3, end), 0.42, (sx, 0, 0), 1.1)
        m.slab("steel_dark", *sorted((sx * (E - 0.12), sx * E)), H, H + 0.55, -end, end, bevel=0.03)   # parapet
        m.collide((0.12, 0.55, 2 * end), (sx * (E - 0.06), H + 0.275, 0))
        m.box("yellow", (0.18, 0.08, 2 * end), (sx * (E - 0.06), H + 0.59, 0), bevel=0.02)
        for e in (-1, 1):                             # piers under the ends of the girders
            z = e * (end - 0.45)
            solid(m, "concrete", *sorted((sx * W, sx * (E - 0.1))), 0, top, z - 0.4, z + 0.4, bevel=0.08)
            m.beam("steel_dark", (sx * (W + deep * 0.6), 1.0, z - e * 0.3), (sx * (W + deep * 0.6), top - 0.1, e * (Z + 0.75)), 0.18)
            m.beam("steel_dark", (sx * (W + deep * 0.6), top * 0.5, z - e * 0.3), (sx * (W + deep * 0.6), top * 0.5, e * (Z + 0.75)), 0.14)
            # masts with a beacon at the four corners
            x = sx * (E - 0.3)
            m.rod("steel_dark", (x, H, e * (end - 0.25)), (x, H + 2.4, e * (end - 0.25)), 0.09, seg=8)
            m.box("steel_dark", (0.4, 0.14, 0.4), (x, H + 2.45, e * (end - 0.25)), bevel=0.03)
            m.sphere("lamp_red", 0.17, (x, H + 2.68, e * (end - 0.25)), seg=10, rings=6)
            m.box("steel_dark", (0.5, 0.3, 0.4), (x, H + 1.5, e * (end - 0.25)), bevel=0.05)
            m.box("lamp_amber", (0.4, 0.2, 0.02), (x, H + 1.5, e * (end - 0.04)), bevel=0)
        # steel sheet on the upper wall, and pipes, cabinets and vents between the ribs
        for j, z in enumerate(mids):
            span = cols[j + 1] - cols[j] - 0.62
            cladding(m, (sx * W, 0, z - span / 2), (sx * W, 0, z + span / 2), 4.4, top - 0.15, (sx, 0, 0), 0.8, "plate_rust" if j % 3 == 1 else "wall_panel_dark")
            face = ry(90 * sx)
            if j % 4 == 1:
                hw.vents(low, (sx * W, 2.6, z), face, 2.2, 1.4)
            if j % 4 == 3:
                hw.cabinet(low, (sx * W, 2.1, z - 0.8), face, 1.3, 1.6, 0.4, "POWER", "hull_grey")
                hw.cabinet(low, (sx * W, 1.9, z + 0.9), face, 0.9, 1.1, 0.3, "", "blue_grey")
        for y, r, mat in ((3.5, 0.16, "rust"), (3.95, 0.09, "steel")):
            x = sx * (W + 0.3)
            m.rod(mat, (x, y, -Z - 0.5), (x, y, Z + 0.5), r, seg=10, caps=True)
        x = sx * (W + 0.3)
        m.rod("rust", (x, 0, cols[1] + 0.8), (x, 3.5, cols[1] + 0.8), 0.14, seg=10)
    # a ladder for suits up one side
    hw.ladder(low, (W, (H + 0.2) / 2, mids[-2]), ry(90), H + 0.2)
    # the ends: ribs, plinth, sheet, stripes and floodlights
    for e in (-1, 1):
        zf = e * (Z + 0.8)
        xs = np.linspace(-W + 0.3, W - 0.3, max(5, int(2 * W / 5.5)))
        for x in xs:
            if e > 0 and abs(x) < 3.0:
                continue
            solid(m, "concrete", x - 0.3, x + 0.3, 0, H - 0.5, *sorted((zf, zf + e * 0.4)), bevel=0.06)
        for a, b in (((-W, -2.2), (2.2, W)) if e > 0 else ((-W, W),)):
            solid(m, "concrete", a, b, 0, 1.1, *sorted((zf, zf + e * 0.14)), bevel=0.05)
        cladding(m, (-W, 0, zf), (W, 0, zf), 4.4, H - 1.2, (0, 0, e), 0.8)
        stripes(m, (-W, H - 0.6, zf + e * 0.42), (W, H - 0.6, zf + e * 0.42), 0.4, (0, 0, e))
        m.slab("steel_dark", -W, W, H - 0.85, H - 0.35, *sorted((zf, zf + e * 0.42)), bevel=0.02)
        for x in (-W * 0.5, W * 0.5):
            hw.flood(low, (x, H - 1.6, zf + e * 0.45), ry(0 if e > 0 else 180), down=True)
        p.light((0, H - 2.0, zf + e * 2.5), "#FFC98A", 2.0, 16, far=250)
    # the lift house
    m.box("yellow", (4.9, 0.12, 0.14), (0, 3.44, Z + 3.7), bevel=0.02)
    for sx in (-1, 1):
        m.box("steel_dark", (0.5, 0.18, 0.24), (sx * 1.6, 2.85, Z + 3.58), bevel=0.04)
        m.box("lamp_warm", (0.4, 0.02, 0.16), (sx * 1.6, 2.755, Z + 3.6), bevel=0)
    hw.vents(low, (0, 1.8, Z + 3.5), ry(0), 1.6, 1.0)
    # the numbers
    size = 3.0 if X < 20 else 4.5
    wide = text_width("BAY 22", size * 0.75) / 2 + 0.3 * size
    for x, e in ((0, -1), (W * 0.5, 1)):  # boards across the ribs, or the letters hang in the air between them
        zf = e * (Z + 0.8)
        m.slab("steel_dark", x - wide, x + wide, H * 0.55 - 0.3 * size, H * 0.55 + 1.05 * size, *sorted((zf + e * 0.34, zf + e * 0.435)), bevel=0.02)
    numbered(p, "paint_white", "BAY {}", size * 0.75, (0, H * 0.55, -Z - 1.24), ry(180), out=True, color=0.95)
    numbered(p, "paint_white", "BAY {}", size * 0.75, (W * 0.5, H * 0.55, Z + 1.24), out=True, color=0.95)   # beside the headframe
    for sx in (-1, 1):
        j = len(mids) // 2
        numbered(p, "paint_white", "{}", size * 0.8, (sx * (W + 0.095), H * 0.52, mids[j]), ry(90 * sx), out=True, color=0.95)
    for (x, z) in ((-W, -Z), (W, -Z), (-W, Z), (W, Z)):     # drifts of dust outside the corners
        m.sphere("dust", 1.1, (x, -0.05, z), seg=10, rings=3, squash=0.2, half=True, color=0.65)
    m.merge(low, col=False)
    p.own_mesh("outside", unmarked(m), group="hull", far=1200)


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
    inside(p, s)
    floor_wear(p, s)
    outside(p, s)
    p.put("pr_terminal_ship", (-s.x + 0.75, 0, -2.0), 90)
    p.point("term_ship", "terminal", (-s.x + 1.6, 0, -2.0), 1.6, label="Ship")
    p.spawn("pad_1", (0, 0, 0), 0)
    volumes(p, s)
    numbers(p)
    views(p, s)
    return p
