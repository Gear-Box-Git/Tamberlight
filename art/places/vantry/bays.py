"""Where Vantry's 18 closed hangars stand: on the same shelf as the port, across the canyon and further along it both ways.

Only the ground is made ready here. The hangars are their own files, pit_medium and pit_small, stood up by the game at the marks
`pitmedium_origin_5`..`_10` and `pitsmall_origin_11`..`_22` (docs/HANGARS.md). Ships leave straight up through the roof, so
nothing may hang over a bay: the bridges, the tram and the flying traffic all pass beside them. test_places.py measures that.
"""
MEDIUM, SMALL = (56.0, 76.0, 20.0), (34.0, 46.0, 14.0)   # outside: wide, long, high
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


def add(p):
    from .canyon import centre, facing
    for n, (kind, side, z, d) in BAYS.items():
        at = (float(centre(z)) + side * d, FLOOR, z)
        yaw = (facing(side, z) + 90) % 360
        p.spawn(f"{kind}_origin_{n}", at, yaw)
        p.put("cy_bay_ground" if kind == "pitmedium" else "cy_bay_ground_small", at, yaw)
    assert sorted(BAYS) == list(range(5, 23))
