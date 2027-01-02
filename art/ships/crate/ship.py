"""Cargo crate in three colours, with the straps that hold it down. Built with the ship kit, but it is not a ship:

    python art/ships/crate/make.py

Everything stays inside a cube of S metres, the size the server uses (crate_edge_m in data/goods/goods.ron).
"""
from shipkit import Ship, detail, fine, prims as P
from shipkit.mats import DARK, GREY, YELLOW, pal

S = .60
COLOURS = dict(green="#24493A", orange="#A5522A", white="#C9C7BF")
STEEL = pal("#8F9698", .4, .7)
LABEL = (.25, .15)                                        # width, height of the paper label, on the front and the back
LABEL_Z, GRIP_Z = .34, .40                                # heights above the floor
GRIP_X = S/2-.020                                         # middle of the handle's bar


def crate(color):
    c, dark = pal(color, .55), pal(color, .8)
    a, t = S/2-.012, S-.012                               # corner posts reach the full size, less the straps
    b = a-.030                                            # the walls stand back, so handles and catches stay inside
    m = P.box(2*b, 2*b, t-.06, c, .010, (0, 0, .03+(t-.06)/2))
    for z, h in ((.030, .06), (t-.03, .06)):              # frames round the foot and the lid
        m.join(P.box(2*a-.012, 2*a-.012, h, c, .010, (0, 0, z)))
    if detail() < 2:
        for x in (-1, 1):
            for y in (-1, 1):
                m.join(P.box(.05, .05, t-.08, dark, .008, (x*(a-.028), y*(a-.028), t/2)))
                for z in (.035, t-.0335):                 # steel corners, the upper ones proud of the lid or the two flicker
                    m.join(P.box(.066, .066, .070, STEEL, .009, (x*(a-.033), y*(a-.033), z)))
    for y in (-1, 1):
        m.join(P.box(LABEL[0], .008, LABEL[1], pal("#D9D4C6", .8), .001, (0, y*(b+.003), LABEL_Z)))
    if fine():
        for turn in (0, 180):                             # front and back
            face = P.box(.44, .010, .13, c, .005, (0, -b-.002, .145))
            for x in (-.13, .13):                         # lid catches
                face.join(P.box(.045, .024, .070, STEEL, .004, (x, -b-.014, t-.075)))
            m.join(face.turned("z", turn))
        for turn in (90, 270):                            # sides: a dark dish and a bar to lift by
            side = P.box(.26, .006, .12, dark, .002, (0, -b-.001, GRIP_Z)).join(P.box(.44, .010, .13, c, .005, (0, -b-.002, .145)))
            side.join(P.rod((-.075, -GRIP_X, GRIP_Z), (.075, -GRIP_X, GRIP_Z), .010, GREY, 12))
            for x in (-.075, .075):
                side.join(P.rod((x, -b+.004, GRIP_Z), (x, -GRIP_X-.006, GRIP_Z), .009, GREY, 8))
            m.join(side.turned("z", turn))
        for x in (-.17, 0, .17):                          # pressed lid
            m.join(P.box(.13, .40, .008, dark, .003, (x, 0, t-.001)))
    return m


def straps():
    """Two yellow straps over the lid and down the front and back to rings in the floor."""
    a, w = S/2-.004, .032
    m = P.box(w, 2*a, .004, YELLOW, 0, (-.19, 0, S-.003)).join(P.box(w, 2*a, .004, YELLOW, 0, (.19, 0, S-.003)))
    for x in (-.19, .19):
        for y in (-1, 1):
            m.join(P.box(w, .004, S-.004, YELLOW, 0, (x, y*a, S/2-.002)))
            m.join(P.box(.055, .016, .035, STEEL, .004, (x, y*(a-.006), .018)))
        if fine():                                        # ratchet, sunk between the posts
            m.join(P.box(.050, .024, .085, STEEL, .005, (x, -a+.009, .24)))
            m.join(P.box(.042, .010, .020, DARK, .003, (x, -a+.003, .27)))
    return m


def build():
    ship = Ship("crate", "Kit", S, 0)
    for name, color in COLOURS.items():
        ship.part("crate_"+name).join(crate(color))
    ship.part("straps").join(straps())
    return ship


def record():
    """What the game reads: where hands go and where the label is. Metres, game axes: front is -Z."""
    b = S/2-.042
    return {"edge": S,
            "hands": {"left": {"pos": [-GRIP_X, GRIP_Z, 0], "bar": [0, 0, 1]}, "right": {"pos": [GRIP_X, GRIP_Z, 0], "bar": [0, 0, 1]}},
            "labels": [{"pos": [0, LABEL_Z, round(z*(b+.008), 4)], "faces": [0, 0, z], "size": list(LABEL)} for z in (-1, 1)]}
