"""Notices pinned up in the Corrin hangar and Flat 07. The sheets are in art/print, set "corrin"."""
from ..kit.mesh import Mesh, ry, rz

SEAT, KITCHEN, DOOR, SIDE = ry(-90), ry(0), ry(180), ry(90)   # which way each wall faces: -X, +Z, -Z, +X
W, P = 22.5, .022             # the hangar's walls, and how far back a wall panel lies

HANGAR = (  # sheet, (x, y, z) on the wall, wall, how it hangs, degrees out of true. Ribs cross the panels at 1.50 and 2.05 m
    ("c_table", (W, 1.62, 13.42), SEAT, "four", 0),           # by the flat's front door
    ("c_bay", (W, 1.62, 15.85), SEAT, "four", 0),
    ("c_stone", (W, 1.62, 19.88), SEAT, "four", 0),           # beside its window
    ("c_dock", (W + P, 1.775, 10.52), SEAT, "four", 0),       # over the bench, where people wait
    ("c_insure", (W + P, 1.79, 10.92), SEAT, "tape", 1),
    ("c_marshal", (W + P, 1.78, 11.75), SEAT, "two", -1),
    ("c_hire", (W + P, 1.77, 12.10), SEAT, "one", 2),
    ("c_lift", (W + P, 1.76, 7.17), SEAT, "tape", -2),        # beside the freight lift
    ("c_torque", (11.30, 1.78, 32.5 + P), DOOR, "two", 0),    # over the workbenches
    ("c_tools", (11.60, 1.76, 32.5 + P), DOOR, "one", -3),
    ("c_tower", (18.70, 1.77, -32.5 - P), KITCHEN, "tape", 0),  # behind the main door's terminal
    ("c_spill", (-W - P, 1.355, -12.25), SIDE, "tape", 1),    # over the drums
)
FLAT = (
    ("f_shop", (25.42, 1.52, 14.007), KITCHEN, "tape", 2),     # on the fridge
    ("f_bread", (28.22, 1.49, 13.36), KITCHEN, "tape", -1),   # above the worktop
    ("f_benno", (28.44, 1.53, 13.36), KITCHEN, "one", 3),
    ("f_bins", (25.55, 1.34, 14.007), KITCHEN, "tape", -3),
    ("f_hello", (23.01, 1.55, 18.10), SIDE, "two", 0),        # past the jobs screen
    ("f_rent", (23.01, 1.55, 18.30), SIDE, "two", 0),
    ("f_wall", (23.01, 1.57, 18.50), SIDE, "one", -4),
    ("f_plant", (29.45, 1.18, 22.94), DOOR, "tape", 2),       # by the big plant
)


def hang(p):
    for name, sheets in (("notices", HANGAR), ("flat_notes", FLAT)):
        m = Mesh()
        for sheet, at, wall, hold, lean in sheets:
            m.printed("corrin", sheet, at=at, rot=wall @ rz(lean), hold=hold)
        p.own_mesh(name, m, solid=False, shadow=False, indoors=True)
