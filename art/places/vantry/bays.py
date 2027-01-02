"""Where Vantry's 18 closed hangars stand: on the same shelf as the port, across the canyon and further along it both ways.

Only the ground, the ledge round each and its number on a tall lit sign are made here. The hangars are their own files, pit_medium and pit_small, stood up by the game at the marks
`pitmedium_origin_5`..`_10` and `pitsmall_origin_11`..`_22` (docs/HANGARS.md). Ships leave straight up through the roof, so
nothing may hang over a bay: the bridges, the tram and the flying traffic all pass beside them. test_places.py measures that.
"""
from ..kit.mesh import Mesh, ry

MEDIUM, SMALL = (56.0, 76.0, 20.0), (34.0, 46.0, 14.0)   # the room for each: wide, long, high
HULL = {"pitmedium": (51.3, 75.9), "pitsmall": (30.2, 44.8)}   # wide and long outside, as the files are built
FLOOR = 0.4                                              # above the highest of the rough ground
# number: (kind, side of the canyon, z, distance from its middle line)
BAYS = {5 + i: ("pitmedium", -1, z, 298.0) for i, z in enumerate((60.0, -20.0, -100.0, -180.0))}
BAYS |= {9: ("pitmedium", 1, -190.0, 298.0), 10: ("pitmedium", 1, -270.0, 298.0)}
BAYS |= {11 + i: ("pitsmall", 1, z, d) for i, (z, d) in enumerate((z, d) for z in (376.0, 424.0, 472.0, 520.0, -338.0, -418.0) for d in (276.5, 312.5))}


def size(kind):
    return MEDIUM if kind == "pitmedium" else SMALL


def taken(side, z, half):
    """Whether something on the shelf, or on the rock behind it, that reaches `half` metres each way along the canyon would stand where a hangar does."""
    return any(s == side and abs(z - q) < size(k)[1] / 2 + half + 3 for k, s, q, _ in BAYS.values())


def sign(m, at, rot, n, room, behind):
    """The bay's lit number on a mast beside it, for the middle of the canyon to read. It stays below the roof, out of a ship's way,
    unless the bay is `behind` another."""
    w, long, high = room
    b, tall = Mesh(), high + (5.5 if behind else -1.0)
    z = long / 2 - 1.6
    x = -w / 2 - 0.2
    for q in (-0.9, 0.9):
        b.beam("steel_dark", (x, -0.1, z + q), (x, tall, z + q), 0.22)
    for y in range(3, int(tall) - 5, 4):
        b.beam("steel_dark", (x, y, z - 0.9), (x, y + 2.6, z + 0.9), 0.1)
    b.box("black", (0.4, 4.6, 5.0), (x, tall - 2.4, z), bevel=0)
    for s in (-1, 1):
        b.text("sign_ink", str(n), 2.9, (x + s * 0.21, tall - 3.85, z), ry(90 * s), depth=0.0)
        for q in (-1, 1):
            b.box("sign_amber", (0.02, 0.12, 4.7), (x + s * 0.205, tall - 2.4 + q * 2.1, z), bevel=0)
    b.collide((0.45, tall, 2.1), (x, tall / 2, z)).collide((0.45, 4.7, 5.0), (x, tall - 2.4, z))
    m.merge(b, at, rot)


def stand(kind, side, z, d):
    """The middle of a bay's floor, and its yaw: nose along the canyon."""
    from .canyon import centre, facing
    return (float(centre(z)) + side * d, FLOOR, z), (facing(side, z) + 90) % 360


def signs(p):
    """All the numbers. They go into vantry_hall, which has room for them in its model and the same origin."""
    m = Mesh()
    for n, (kind, side, z, d) in BAYS.items():
        at, yaw = stand(kind, side, z, d)
        sign(m, at, ry(yaw), n, size(kind), d > 300)
    p.own_mesh("bay_signs", m, shadow=False)


def add(p):
    for n, (kind, side, z, d) in BAYS.items():
        at, yaw = stand(kind, side, z, d)
        p.spawn(f"{kind}_origin_{n}", at, yaw)
        small = "" if kind == "pitmedium" else "_small"
        p.put("cy_bay_ground" + small, at, yaw).put("cy_bay_yard" + small, at, yaw)
        r = ry(yaw)
        if d < 300:  # light along the wall that the canyon sees
            w, long, high = size(kind)
            for q in (-0.25, 0.25):
                p.light(r @ (-w / 2 - 0.4, 4.6, q * long) + at, "#FFCF94", 6.0, high + 4, far=800)
    assert sorted(BAYS) == list(range(5, 23))
