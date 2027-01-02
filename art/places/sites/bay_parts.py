"""What every closed bay of a hangar array has, whatever its size: room, ship door, lift, desk, painted number, outside.

Axes as in corrin_hangar: floor at y = 0, the ship's nose and the door to -Z, the lift in the back wall. Sizes are in docs/HANGARS.md.
"""
from dataclasses import dataclass

import numpy as np

from ..kit.mesh import Mesh, rx, ry
from ..kits import concourse, hullwork as hw


@dataclass
class Bay:
    x: float            # half width of the room
    z: float            # half length
    h: float            # height
    door_w: float       # half width of the way out
    door_h: float
    leaves: int         # leaves each side, each on its own track
    first: int          # the numbers it may carry
    last: int
    ship: tuple         # largest ship: wide, high, long
    seconds: float      # the door takes to open
    desk: tuple         # where the ship desk stands, x and z
    wall: float = 0.5
    say: str = "BAY {}"
    also: tuple = ()    # more numbers it may carry

    @property
    def carries(self):
        return (*self.also, *range(self.first, self.last + 1))

    @property
    def leaf(self):
        return self.door_w / self.leaves

    @property
    def jamb(self):
        """Half width of the frame the leaves slide into."""
        return self.door_w + self.leaf + 0.15

    @property
    def front(self):
        """z of the outermost face of the door's frame."""
        return -self.z - 0.7 - 0.5 * self.leaves

    @property
    def side(self):
        """Half width of the outside."""
        return self.x + self.wall + 0.5


def numbered(p, b, out, mat, words, size, at, rot=np.eye(3), depth=0.0, **k):
    """Lettering with the bay's number, {}, in it. All are made; the game shows the bay's own."""
    lots = p.__dict__.setdefault("numbers", {})
    for n in b.carries:
        lots.setdefault((n, out), Mesh()).text(mat, words.format(n), size, at, rot, depth, **k)


def numbers(p, b):
    for (n, out), m in p.numbers.items():
        p.own_mesh(f"number_{n}{'_out' * out}", m, group=f"home_{n}", solid=False, shadow=False, indoors=not out,
                   far=450 + 20 * b.h if out else 60 + 5 * b.h)


def solid(p, b):
    """The boxes that keep people and ships in: floor, roof, three walls with the lift's doorway, and the front round the door."""
    t, w = b.wall, concourse.DOOR_W / 2
    deep = -b.front - b.z
    mid = -b.z - deep / 2
    p.collide((2 * b.jamb + 1, 0.5, 2 * b.z + deep), (0, -0.25, -deep / 2))
    p.collide((2 * b.x + 2 * t, 0.5, 2 * b.z), (0, b.h + 0.25, 0))
    for s in (-1, 1):
        p.collide((t, b.h, 2 * b.z), (s * (b.x + t / 2), b.h / 2, 0))
        # thin beside the lift, whose car stands close behind the wall
        a, c, e, top = w, b.x, concourse.CAR_W / 2 + 0.15, concourse.CAR_H + 0.2
        p.collide((c - e, b.h, t), (s * (e + c) / 2, b.h / 2, b.z + t / 2))
        p.collide((e - a, top, 0.34), (s * (a + e) / 2, top / 2, b.z + 0.17))
        p.collide((e - a, b.h - top, t), (s * (a + e) / 2, (b.h + top) / 2, b.z + t / 2))
        if b.x - b.door_w > 0.05:
            p.collide((b.x - b.door_w, b.h, 0.4), (s * (b.x + b.door_w) / 2, b.h / 2, -b.z - 0.2))
        p.collide((b.jamb - b.door_w, b.h, 0.3), (s * (b.jamb + b.door_w) / 2, b.h / 2, b.front + 0.15))
        p.collide((0.5, b.h, deep), (s * (b.jamb + 0.25), b.h / 2, mid))
    p.collide((2 * w, b.h - concourse.DOOR_H, t), (0, (b.h + concourse.DOOR_H) / 2, b.z + t / 2))
    p.collide((2 * b.door_w, b.h - b.door_h, deep), (0, (b.h + b.door_h) / 2, mid))


def door(p, b, leaf):
    """`leaf(i, wide, high)` draws one, its origin at the middle of its foot. They part in the middle and stack at the sides."""
    k = 0
    for s in (-1, 1):
        for i in range(b.leaves):  # i counts from the middle; the innermost runs on the track nearest the room
            k += 1
            x = s * b.leaf * (i + 0.5)
            end = s * (b.door_w + b.leaf / 2 + 0.05)
            m = leaf(k, b.leaf + 0.04, b.door_h)
            m.collide((b.leaf, b.door_h, 0.24), (0, b.door_h / 2, 0))
            p.moving(f"door_main_{k}", "door", m, (x, 0.02, -b.z - 0.65 - 0.5 * i), (end - x, 0, 0), b.seconds, radius=2.0,
                     use_at=(b.desk[0], 0, b.desk[1]))


def ring_lift(p, b, words="Lift to the Ring", under="Arrivals, shops, ships, the Long Table"):
    """The lift to the hall, in the middle of the back wall: its frame, its sign and the same car as everywhere."""
    m, w, h = Mesh(), concourse.DOOR_W / 2, concourse.DOOR_H
    for s in (-1, 1):
        m.slab("steel_clean", *sorted((s * w, s * (w + 0.12))), 0, h + 0.12, -0.02, 0.06, bevel=0.008)
        m.slab("steel_dark", *sorted((s * w, s * (w + 0.024))), 0, h + 0.02, -0.34, -0.02, bevel=0)
    m.slab("steel_clean", -w - 0.12, w + 0.12, h, h + 0.12, -0.02, 0.06, bevel=0.008)
    m.slab("steel_dark", -w, w, h - 0.012, h + 0.012, -0.34, -0.02, bevel=0)
    m.slab("steel_clean", -w, w, -0.02, 0.006, -0.34, 0.03, bevel=0)
    m.box("black", (2.5, 0.52, 0.1), (0, h + 0.45, 0.05), bevel=0.012)
    m.box("yellow", (2.5, 0.05, 0.104), (0, h + 0.215, 0.05), bevel=0.004)
    m.text("sign_ink", words, 0.2, (0, h + 0.45, 0.102), depth=0.0)
    m.text("sign_amber", under, 0.085, (0, h + 0.29, 0.102), depth=0.0)
    m.box("steel_clean", (0.1, 0.2, 0.012), (w + 0.3, 1.2, 0.01), bevel=0.003)
    m.cyl("lamp_green", 0.022, 0.006, (w + 0.3, 1.22, 0.016), rx(90), seg=16, color=0.35)
    p.own_mesh("wall_ring_lift", Mesh().merge(m, (0, 0, b.z), ry(180)), indoors=True)
    concourse.add_ride(p, "ring", (0, 0, b.z + 1.5), ry(180), 180, "TO THE RING", "Go down to the Ring")
    p.volume("gravity_ring_lift", "gravity", (0, 1.4, b.z + 2.0), (3.0, 3.4, 3.2), (0, -9.81, 0))
    p.volume("interior_ring_lift", "interior", (0, 1.4, b.z + 2.0), (3.0, 3.4, 3.2))


def freight(m, x, z, hx, hz, wide, size):
    """Where freight is handed in: an outline on the floor, `hx` by `hz` from its middle to its outer edge, and the word, read from the lift."""
    for s in (-1, 1):
        m.slab("yellow", x - hx, x + hx, 0.001, 0.007, *sorted((z + s * hz, z + s * (hz - wide))), bevel=0, color=0.9)
        m.slab("yellow", *sorted((x + s * hx, x + s * (hx - wide))), 0.001, 0.007, z - hz + wide, z + hz - wide, bevel=0, color=0.9)
    m.text("paint_white", "FREIGHT", size, (x, 0.002, z + size / 2), rx(-90), 0.005, color=0.85)


def desk(p, b):
    """The desk beside the ship. It faces the middle of the floor, with free floor before it."""
    s = 1 if b.desk[0] > 0 else -1
    p.put("pr_terminal_ship", (b.desk[0], 0, b.desk[1]), -90 * s)
    p.point("term_ship", "terminal", (b.desk[0] - 0.9 * s, 0, b.desk[1]), 1.6, label="Ship")


def marks(p, b):
    """Names and rooms the game looks for."""
    deep = -b.front - b.z
    p.spawn("pad_1", (0, 0, 0))
    p.spawn("hangar", (0, 0, b.z - 1.6), 0)
    at, size = (0, b.h / 2 - 0.2, -deep / 2), (2 * b.x, b.h + 1.0, 2 * b.z + deep)
    p.volume("gravity_bay", "gravity", at, size, (0, -9.81, 0))
    p.volume("interior_bay", "interior", at, size)
    w, h, l = b.ship
    p.volume("pad_1", "pad", (0, h / 2, 0), (w, h, l))
    p.volume("sweep_door", "keep_clear", (0, b.door_h / 2, -b.z - deep / 2), (2 * b.jamb, b.door_h, deep))


def frame_outside(p, b):
    """Plain shell of the outside. Each bay's own file adds to the same mesh before it is stored."""
    m = Mesh()
    y0, y1, za, zb, x = -1.6, b.h + 1.0, -b.z - 0.5, b.z + 0.6, b.side
    for s in (-1, 1):
        m.slab("hull_white", *sorted((s * x, s * (x - 0.4))), y0, y1, za, zb, bevel=0)
        m.slab("hull_white", *sorted((s * 1.8, s * x)), y0, y1, zb - 0.4, zb, bevel=0)
    m.slab("hull_white", -x, x, y1 - 0.4, y1, za, zb, bevel=0)
    m.slab("hull_grey", -x, x, y0, y0 + 0.4, za, zb, bevel=0)
    m.slab("hull_white", -1.8, 1.8, 3.4, y1, zb - 0.4, zb, bevel=0)
    m.slab("hull_white", -1.8, 1.8, y0, -0.6, zb - 0.4, zb, bevel=0)
    return m


def portal(m, b):
    """The deep frame the leaves slide into, standing proud of the front."""
    f, j, zb = b.front, b.jamb, -b.z - 0.3
    top = b.h + 1.0
    for s in (-1, 1):
        m.slab("orange", *sorted((s * b.door_w, s * (j + 0.5))), -1.6, top, f, f + 0.3, bevel=0.04)
        m.slab("hull_grey", *sorted((s * j, s * (j + 0.5))), -1.6, top, f + 0.3, zb, bevel=0)
        if j > b.x + 0.1:  # the pocket stands out past the room: close its back
            m.slab("hull_grey", *sorted((s * b.x, s * (j + 0.5))), -1.6, top, zb, zb + 0.3, bevel=0)
    m.slab("orange", -b.door_w, b.door_w, b.door_h, top, f, f + 0.3, bevel=0.04)
    m.slab("hull_grey", -j - 0.5, j + 0.5, top - 0.4, top, f + 0.3, zb, bevel=0)
    m.slab("hull_dark", -j, j, -1.6, -0.04, f, zb, bevel=0)
    m.slab("steel", -j, j, -0.04, 0.012, f, -b.z, bevel=0)
    return m


def own_hull(p, m):
    hw.own(p, "hull", m, group="hull", solid=False)
