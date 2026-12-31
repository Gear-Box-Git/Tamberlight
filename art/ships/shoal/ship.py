"""Reefwright Shoal: 140 m survey ship. The biggest thing in the system that flies on wings.

Three decks of grown chambers hang off the Whorl, a tall hall with a spiral ramp like the inside of a shell.
Numbers follow data/ships/shoal.ron: lift engines at (9.36, +-25.2 and +-50.4), feet at 43.4 ahead, 0 and 30.8 behind.
Doors, windows, rails and steps are the same size as on the small ships.
"""
import functools
import numpy as np
from shipkit import guns, Hull, Ship, T, chain, detail, prims as P, rot
from fry import reef as R

LENGTH, ORIGIN, GROUND = 140.0, 64.0, -8.98
D0, D1, D2 = -4.5, .2, 3.9

# s, half width, belly, roof, widest point, roof sharpness, belly sharpness
HULL = Hull([(5, 11.0, -4.0, 4.6, .6, 2.3, 4), (14, 13.6, -5.4, 6.2, .4, 2.3, 5.2), (35, 15.6, -5.6, 7.3, .2, 2.3, 5),
             (64, 16.4, -5.6, 7.7, 0, 2.3, 5), (90, 15.0, -5.6, 7.5, 0, 2.3, 5), (107, 13.3, -5.6, 6.7, 0, 2.2, 5.4),
             (118, 11.6, -5.4, 5.2, -.1, 2.2, 5), (130, 7.2, -4.0, 2.5, -.5, 2.1, 2.8), (140, 4.2, -2.9, -.4, -1.5, 2, 2.2)],
            ORIGIN, round_nose=8)
y = lambda s: s-ORIGIN

# t, x, leading edge, trailing edge, height, half thickness
WING = R.Wing([(0, 13.6, y(103), y(11), .4, 4.2), (.08, 18, y(98), y(12.5), .5, 2.7), (.22, 26, y(91), y(15), .8, 1.55),
               (.45, 38, y(79), y(17.5), 1.8, 1.0), (.68, 49.5, y(63), y(16.5), 3.4, .65), (.86, 58, y(44), y(11.5), 5.0, .38),
               (.95, 61.4, y(30), y(6.5), 6.1, .2), (1, 62.5, y(15), y(1.5), 6.9, .09)],
              [0]+[.09+.072*k for k in range(12)]+[.955, 1], 2.4)
FIN_M = chain(T(8.2, y(14), 3.35), rot("y", -52))
FIN = R.Wing([(0, 0, 9, -5, 0, .5), (.5, 4.9, 4.2, -7, 0, .34), (1, 10.1, -2.4, -10, 0, .1)], [k/9 for k in range(10)], .8, FIN_M)

BROW = (121.5, 134.2, .375, .625)
RAMP = (45.0, 54.5, 4.0)                                       # s from, s to, width


# Where the bridge's wall stands: metres from the middle of the ship, and out from the keel.
BRIDGE_RING = [(48.0, 8.73), (58.21, 8.73), (59.0, 8.42), (59.79, 8.04), (60.57, 7.65), (61.36, 7.24), (62.14, 6.83), (62.93, 6.41), (63.71, 5.98), (64.5, 5.53), (65.29, 5.08), (66.07, 4.57), (66.86, 3.99), (67.64, 3.25), (68.43, 2.14)]


def scales():
    return (R.rows(136, 7, .19, .81, 24, 15, 31), R.rows(.03, .46, .06, .97, 6, 26, 32))


@functools.cache
def paint():
    body, wing = scales()
    at = R.picture(HULL, body, wing, name="SHOAL", lettering=[(98, .335, 74), (98, .665, 74)], dark_from=136, seed=41, per_m=28,
                   wing_cells=(16, 44))
    return at


def build():
    ship = Ship("shoal", "Reefwright", LENGTH, GROUND, flies=("wings", "vtol"))
    ship.atlas, reg, top, under = paint()
    body, wing = scales()
    b = R.Body(ship, HULL, reg)
    q = lambda s, x: next(v for v in np.linspace(0, .25, 1500) if HULL.point(s, v)[0] >= x)

    # five main engines in a shallow arc, eight lift engines along the belly
    for i, x in enumerate((-6.9, -3.5, 0, 3.5, 6.9)):
        R.rocket(ship, f"engine_main_{i+1}", (x, y(0), .5+.9*(1-(x/7)**2)), 1.5 if abs(x) < 6 else 1.25, 4.6, .2)
    for i, (sx, yy) in enumerate((sx, yy) for yy in (-25.2, 25.2, -50.4, 50.4) for sx in (1, -1)):
        s = yy+ORIGIN
        c, dq = q(s, 9.36), 2.1/HULL.perimeter(s)
        c = c if sx > 0 else 1-c
        b.well(f"lift_cover_{i+1}", "lift", (s-2.2, s+2.2, c-dq, c+dq), "u0", 105, 1.5, sharp=2.4)
        R.rocket(ship, f"engine_lift_{i+1}", (sx*9.36, yy, R.tuck(HULL, s, 9.36, 1.55, .15)), 1.55, .9, .125, "lift", "lift")
    R.belly_eye(ship, HULL.point, 112, 0.4)
    b.tail(2.4)

    b.well("gear_door_nose", "gear", (99.2, 109.2, -.0175, .0175), "v1", 95, 2.3, 0, .3)
    R.leg(ship, "nose", 0, 43.4, -4.4, GROUND, 90, .95, .6, .3, start=.3)
    for sx, w in ((1, "right"), (-1, "left")):
        for s, n in ((33.2, "aft"), (64.0, "mid")):
            a, c = q(s-3, 9.7), q(s-3, 12.1)
            cell = (s-9, s+1.5, a, c) if sx > 0 else (s-9, s+1.5, 1-c, 1-a)
            b.well(f"gear_door_{w}_{n}", "gear", cell, "v1" if sx > 0 else "v0", 100, 2.4, 0, .3)
            R.leg(ship, f"{w}_{n}", sx*10.9, s-ORIGIN, -4.3, GROUND, 90, 1.05, .62, .34, start=.3)
    # probe hatches under the probe bay
    for k, s in enumerate((82, 87, 92)):
        dq = 1.3/HULL.perimeter(s)
        b.well(f"probe_door_{k+1}", "bay_probe", (s-1.6, s+1.6, -dq, dq), "u0", 100, .7, k*.2, k*.2+.6, sharp=3)

    ins = rooms(ship)
    R.belly_ramp(ship, b, ins, "bay_ramp", "hold", *RAMP, GROUND)
    b.window(BROW, 5, bars=6, inner=ins.c["bridge"]["cave"].point, frame=.13, depth=.4)
    ins.finish()
    R.fits(ship, ins, HULL, [WING], .25)
    if not detail():
        furnish(ship, ins)

    b.finish(1.9, 72, body, .22, [(94.5, 101.5, .32, .35), (94.5, 101.5, .65, .68)])
    R.spine(ship, HULL, 12, 117, .3, 2.6)
    R.build_wing(ship, WING, top, under, name="wing", t_flaps=[(.10, .37), (.45, .73)], scales=wing, scale_h=.2, rib_r=.32, gill_turn=-34)
    R.build_wing(ship, FIN, top, top, name="fin", t_flaps=[(.12, .88)], flap="rudder", gills=False, copper=False, c_gill=(.44, .6), c_hinge=.68,
                 rib_r=.16, flap_turn=20)
    outside(ship)
    for k, (at, side) in enumerate(((23.3, "up"), (0, "down"), (-23.3, "up"))):
        guns.turret(ship, f"turret_{k+1}", (0, at), "Quill", 6, "Reefwright", side, scale=1.2)
    for k, (side, *at) in enumerate(((50, 24.5, -4), (310, -24.5, -4))):      # on the slopes above the wings
        guns.turret(ship, f"guard_{k+1}", at, "Lash", 4, "Reefwright", side, scale=1.3)
    # Its walls lean out, and people sit well past the narrowest part.
    bridge = next(r for r in ship.data["rooms"] if r["name"] == "bridge")
    bridge["min"][0], bridge["max"][0] = -8.6, 8.6
    # Its deck ends at the round of the nose, not in the corners outside the glass. Its lengths overlap a little.
    deck = next(d for d in ship.data["solids"] if d["kind"] == "floor" and d["pos"][2] == -59 and d["half"][0] > 8)
    at = ship.data["solids"].index(deck)
    wide = [deck["half"][0]]+[w+.1 for _, w in BRIDGE_RING[:-1]]
    ends = [a for a, _ in BRIDGE_RING]+[69.4]
    ship.data["solids"][at:at+1] = [{**deck, "pos": [0.0, deck["pos"][1], round(-(a+b)/2, 4)], "half": [w, deck["half"][1], round((b-a)/2+.01, 4)]}
                                    for a, b, w in zip(ends, ends[1:], wide)]
    return ship


def outside(ship):
    for sd, w in R.SIDES:
        m = lambda v: v if sd > 0 else 1-v
        for n, s in (("nose", 116.5), ("fore", 106), ("tail", 9)):
            R.jets(ship, f"jet_{n}_{w}", HULL.point, s, m(.315), .9, (sd, 0, .2), .3, 4)
        for n, s in (("brow", 112), ("back", 12)):
            R.jets(ship, f"jet_{n}_{w}", HULL.point, s, m(.44), .9, (0, 0, 1), .3, 4)
            R.jets(ship, f"jet_{n}_under_{w}", HULL.point, s, m(.09), .9, (0, 0, -1), .3, 4)
        R.lens(ship, HULL.point, 114.5, m(.385), .95)
        R.lens(ship, HULL.point, 117.6, m(.355), .55)
        for k, v in enumerate((.15, .185, .22)):
            R.barbel(ship, HULL, 131-2*k, m(v), 13-2.2*k, .22, 1.2)
        if detail() < 2:                                       # small round windows give the size away
            for z, a, e in ((D1+1.6, 104.6, 115), (D2+1.5, 62, 108)):
                for s in np.arange(a, e, 1.6 if detail() == 0 else 3.2):
                    if hash_(s, z) > .3:
                        R.pane(ship, HULL.point, float(s), HULL.q_at(float(s), z, sd < 0), .26, "lightwarm" if hash_(z, s) > .4 else "glass")
        tip = WING.point(.35, .985, 0, 1, sd)
        ship.outside.join(P.nav_light("lightgreen" if sd > 0 else "lightred", .3).at(*tip))
        ship.lamp(f"nav_{w}", tip, "#54F08A" if sd > 0 else "#FF3A26", 1, 20, "nav")
        ship.lamp(f"landing_{w}", (sd*3, y(126), -4.6), "#FFF4E0", 8, 220, "landing", (0, .8, -.6))
        ship.lamp(f"ramp_{w}", (sd*2.4, y(50), -5.7), "#FFF4E0", 2, 14, "landing", (0, -.2, -1))
        ship.shape("wing_"+w, [WING.point(c, t, 0, u, sd) for t in (.05, .3, .6) for c in (.02, .3, .98) for u in (1, -1)])
        ship.shape("wingtip_"+w, [WING.point(c, t, 0, u, sd) for t in (.6, .86, 1) for c in (.02, .3, .98) for u in (1, -1)])
    qs = (0, .1, .2, .3, .4, .5, .6, .7, .8, .9)
    for n, a in (("tail", (5, 35)), ("middle", (35, 64, 90)), ("nose", (90, 118, 138))):
        ship.shape(n, [HULL.point(s, v) for s in a for v in qs])


def hash_(a, b):
    return abs(np.sin(a*12.9898+b*78.233)*43758.5453) % 1


def rooms(ship):
    ins = R.Inside(ship, ORIGIN, HULL)
    big, mid, small = (.8, .38), (.55, .26), (.36, .16)
    A = ins.add
    # the hall that joins the decks
    A("whorl", "The Whorl", 62, 78, 6.6, D0, 11.4, 0, ribs=4, rib=(.9, .42), sharp=4, decks=(D0, D1, D2), lit=.8)
    # lower deck
    A("hold", "Hold", 40, 62, 7.4, D0, 4.4, 0, ribs=4.4, rib=big, floor_hole=(RAMP[0], RAMP[1], -RAMP[2]/2, RAMP[2]/2), sharp=3.2)
    A("probes", "Probe bay", 78, 97, 5.8, D0, 4.2, 0, ribs=4.4, rib=big, sharp=3)
    # main deck
    A("fore", "Forward passage", 78, 104, 1.7, D1, 3.1, 1, ribs=2.6, rib=(.42, .2))
    A("aft", "After passage", 36, 62, 1.7, D1, 3.1, 1, ribs=2.6, rib=(.42, .2))
    for n, label, s0, s1, side in (("canteen", "Canteen", 79, 90, -1), ("cabin_a", "Cabin A", 91, 96.6, -1), ("cabin_b", "Cabin B", 97.4, 103, -1),
                                   ("sickbay", "Sick bay", 79, 87.5, 1), ("wetlab", "Wet lab", 88.5, 96, 1), ("drylab", "Dry lab", 97, 103, 1),
                                   ("maproom", "Map room", 50, 61, -1), ("workshop", "Probe workshop", 37, 49, -1),
                                   ("samples", "Sample store", 50, 61, 1), ("suits", "Suit room", 37, 49, 1)):
        A(n, label, s0, s1, 2.9, D1, 3.0, 1, cx=side*5.0, ribs=2.7, rib=small)
    A("muster", "Muster hall", 104, 112, 5.2, D1, 3.5, 1, ribs=2.6, rib=mid)
    A("bridge", "Bridge", 112, 134, 7, D1+.35, 3.4, 1, cave=R.Inset(HULL, .55, 112, 134, D1+.35), ribs=0, skip=[BROW], lit=1.2)
    A("engines", "Engine hall", 15, 36, 6.4, D1, 5.0, 1, ribs=4.2, rib=big, sharp=3)
    # upper deck
    A("garden", "Garden", 78, 95, 4.6, D2, 3.0, 2, ribs=3.4, rib=mid, lit=1.6, tint="#FFF1D6")
    A("officers", "Officers' cabins", 47, 62, 3.9, D2, 2.8, 2, ribs=3, rib=mid)
    L = ins.link
    L("door_hold", "hold", "whorl", 2.4, 2.6, airtight=True)
    L("door_probes", "whorl", "probes", 2.0, 2.4)
    L("door_fore", "whorl", "fore", 1.5, 2.2)
    L("door_aft", "aft", "whorl", 1.5, 2.2)
    L("door_garden", "whorl", "garden", 1.4, 2.1)
    L("door_officers", "officers", "whorl", 1.2, 2.05)
    L("door_muster", "fore", "muster", 1.5, 2.2)
    L("door_bridge", "muster", "bridge", 1.5, 2.1)
    L("door_engines", "engines", "aft", 1.5, 2.2, airtight=True)
    for n, hall, at in (("canteen", "fore", 84.5), ("cabin_a", "fore", 93.8), ("cabin_b", "fore", 100.2), ("sickbay", "fore", 83.2), ("wetlab", "fore", 92.2),
                        ("drylab", "fore", 100), ("maproom", "aft", 55.5), ("workshop", "aft", 43), ("samples", "aft", 55.5), ("suits", "aft", 43)):
        L("door_"+n, hall, n, 1.2, 2.05, at=at)
    return ins


def crate(ship, x, s, z, color="#6E675A", size=1.2, slot=True):
    ship.inside.join(P.crate(color, size, size*.96).at(x, y(s), z))
    ship.solid((x, y(s), z+size*.48), (size, size, size*.96), kind="furniture")
    if slot:
        ship.crate_slot((x, y(s), z), size)


def probe(ship, x, s, z):
    """A survey probe in its cradle: a sealed seed with folded copper vanes."""
    m = P.lathe([(0, 0), (.34, .25), (.46, .9), (.40, 1.7), (.18, 2.3), (0, 2.42)], "bone", 24)
    for k in range(6):
        t = np.radians(60*k)
        m.join(R.limb([(r*np.cos(t), r*np.sin(t), h) for r, h in ((.2, .1), (.48, .8), (.44, 1.6), (.16, 2.3))], .035, "copperskin", 6))
    m.join(P.lathe([(.47, .86), (.485, .9), (.485, .98), (.465, 1.02)], "darkmetal", 24))
    ship.inside.join(m.turned("x", -90).at(x, y(s)-1.2, z+.85))
    ship.inside.join(P.slab(P.rounded(.9, 1.7, .2), 0, .45, "darkmetal").at(x, y(s), z))
    ship.solid((x, y(s), z+.65), (1.0, 2.4, 1.3), kind="furniture")


def furnish(ship, ins):
    I = ship.inside
    R.whorl(ship, ins, "whorl", y(70), (D0, D1, D2), 1.25, 3.7)
    for s in (63.6, 76.4):
        for sx in (1, -1):
            R.stool(ship, sx*4.4, y(s), D0)
            R.stool(ship, sx*4.4, y(s), D1)
    # hold
    for sx in (1, -1):
        for s in np.arange(41.6, 60.5, 1.5):
            for x in (3.3, 4.7):
                if hash_(s*sx, x) > .22:
                    crate(ship, sx*x, float(s), D0, ("#6E675A", "#7D5A44", "#56605E")[int(hash_(x, s*sx)*3)])
    ship.term("term_cargo", (2.6, y(61.8), D0+1.2), "cargo", (0, -1, 0), 1.3)
    ship.term("term_ramp", (-2.6, y(61.8), D0+1.2), "bay_ramp", (0, -1, 0), 1.3)
    # probe bay
    for sx in (1, -1):
        for s in (80.5, 84, 87.5, 91, 94.5):
            probe(ship, sx*3.2, s, D0)
    R.screen(ship, "screen_probes", (0, y(96.6), D0+1.5), 1.2, .75)
    ship.term("term_probes", (0, y(96.4), D0+1.1), "bay_probe", (0, -1, 0), 1.3)
    # canteen, cabins
    for s in (80.8, 87, 88.9):
        R.table(ship, -5.4, y(s), D1, .7)
        for a in (0, 1.57, 3.14, 4.71):
            R.stool(ship, -5.4+1.15*np.cos(a), y(s)+1.05*np.sin(a), D1, .26) if 80 < s+1.05*np.sin(a) < 89.6 else None
    R.counter(ship, -7.0, y(84), D1, .7, 3.2)
    ship.term("term_galley", (-6.6, y(84), D1+1), "food", (1, 0, 0), 1.3)
    for n, s0, s1 in (("a", 91, 96.6), ("b", 97.4, 103)):
        for s in (s0+1.25, s1-1.25):
            R.bunk(ship, -6.75, y(s), D1, 1.95, .85, -1, 2)
        R.bunk(ship, -3.6, y(s1-1.25), D1, 1.95, .8, 1, 2)
        R.stool(ship, -6.6, y((s0+s1)/2), D1, .28)
        ship.term("term_bunk_"+n, (-6.3, y(s0+1.25), D1+.9), "sleep", (1, 0, 0), 1.3)
    # sick bay, labs
    for k, s in enumerate((80.6, 83.2, 85.8)):
        R.bunk(ship, 6.65, y(s), D1, 1.95, .85, 1)
        ship.term(f"term_medbed_{k+1}", (6.2, y(s), D1+.8), "medical", (-1, 0, 0), 1.3)
    R.counter(ship, 3.6, y(86.3), D1, .7, 1.6)
    for n, s in (("wetlab", 90.4), ("drylab", 101.6)):
        R.counter(ship, 6.6, y(s), D1, .8, 2.4)
        R.screen(ship, "screen_"+n, (6.95, y(s), D1+1.45), .9, .58, -90, 6)
        ship.term("term_"+n, (6.2, y(s), D1+1), "samples", (-1, 0, 0), 1.3)
    R.counter(ship, 5.0, y(94.6), D1, 1.8, .9)
    R.organ(ship, "scanner", 5.6, y(98.6), D1, 1.25, -90, (-1, 0, 0))
    # map room: a round table to stand over
    R.table(ship, -5.0, y(55.5), D1, 1.5, .85)
    for a in np.radians((20, 90, 160, 200, 270, 340)):
        R.stool(ship, -5.0+2.05*np.cos(a), y(55.5)+2.6*np.sin(a), D1, .28)
    ship.term("term_map", (-3.6, y(55.5), D1+1), "map", (1, 0, 0), 1.3)
    R.screen(ship, "screen_map", (-7.2, y(55.5), D1+1.6), 1.5, .9, 90, 6)
    # workshop, samples, suits
    R.counter(ship, -6.7, y(39.8), D1, .8, 3.4)
    probe(ship, -4.6, 46.6, D1)
    ship.term("term_workshop", (-6.3, y(39.8), D1+1), "craft", (1, 0, 0), 1.3)
    for s in (51.2, 52.6, 58.4, 59.8):
        crate(ship, 6.5, s, D1, "#5F7075", 1.0, False)
        crate(ship, 3.6, s, D1, "#5F7075", 1.0, False)
    ship.term("term_samples", (6.9, y(55.5), D1+1.1), "samples", (-1, 0, 0), 1.6)
    for k in range(5):
        s = 38.2+2.4*k
        I.join(R.limb([(6.95, y(s), D1+.1), (7.15, y(s), D1+1), (6.9, y(s), D1+2.1)], [.34, .3, .2], "bone", 12))
        I.join(P.lathe([(.24, 0), (.27, .16), (.2, .32), (0, .38)], R.pal("#1A2224", .1), 18).at(6.6, y(s), D1+1.5))
    ship.term("term_suits", (6.6, y(43), D1+1.1), "locker", (-1, 0, 0), 1.4)
    for s in (39.4, 46.6):
        R.stool(ship, 4.8, y(s), D1)
    # muster hall and bridge
    # Her nose is round and glass from the knee up: a wall as high as the room, to the edge of the deck.
    was = 8.93
    for (a, w), (b, _) in zip(BRIDGE_RING, BRIDGE_RING[1:]+[(69.2, 0)]):
        for sx in (1, -1):
            ship.solid((sx*(w+was+.1)/2, (a+b)/2, D1+3.35), (was+.1-w, b-a, 6.0))
        was = w
    ship.solid((0, 69.3, D1+3.35), (4.6, .2, 6.0))
    for sx in (1, -1):
        for s in (105.5, 108, 110.5):
            R.stool(ship, sx*3.7, y(s), D1)
    H = D1+.35
    R.seat(ship, "seat_pilot", (0, y(127.2), H), "pilot", eye=.98)
    R.console(ship, 0, y(128.7), H, 3.0, [("screen_left", -.95, .62, .36), ("screen_main", 0, .8, .42), ("screen_right", .95, .62, .36)], h=.64)
    ship.term("term_pilot", (.7, y(128.0), H+.8), "controls", (0, -1, 0), 1.8)
    for k, (role, x, s, turn) in enumerate((("scanner", 3.6, 120.5, -90), ("engineer", -3.6, 120.5, 90), ("scanner", 4.6, 116.5, -90),
                                            ("crew", -4.6, 116.5, 90), ("crew", 1.9, 124.6, 0), ("crew", -1.9, 124.6, 0))):
        R.seat(ship, f"seat_{role}_{k+1}", (x, y(s), H), role, turn)
        if turn:
            R.screen(ship, f"screen_{role}_{k+1}", (x-np.sign(turn)*.85, y(s), H+1.2), .9, .56, turn, 8, .3)
    R.table(ship, 0, y(117.3), H, 1.2, .85)
    ship.term("term_chart", (0, y(116.1), H+1), "map", (0, -1, 0), 1.4)
    # engine hall: the parts again, grown to size
    for kind, x, s in (("reactor", 0, 26), ("cooler", 3.7, 32), ("cooler", -3.7, 32), ("shield", 3.9, 27), ("shield", -3.9, 27), ("drive", 0, 20.2),
                       ("tanks", 3.9, 22), ("tanks", -3.9, 22), ("air", 3.6, 17.6), ("engines", -3.6, 17.6)):
        k = {"reactor": 2.6, "drive": 2.2}.get(kind, 1.7)
        f = (0, 1, 0) if x == 0 else (-np.sign(x), 0, 0)
        n = f"term_{kind}"+("" if x <= 0 or kind in ("air",) else "_2")
        R.organ(ship, kind, x, y(s), D1, k, 0 if x == 0 else 90*np.sign(x), f, n)
    ship.term("term_power", (1.6, y(35.8), D1+1.2), "power", (0, -1, 0), 1.3)
    R.screen(ship, "screen_power", (1.75, y(35.75), D1+1.5), .9, .58)
    R.seat(ship, "seat_engineer", (1.75, y(34.6), D1), "engineer")
    # garden: beds of grown pots round a walk
    for sx in (1, -1):
        for s in np.arange(80, 94.5, 2.4):
            I.join(P.lathe([(.55, 0), (.8, .25), (.85, .5), (.74, .5), (.7, .42), (0, .42)], "bone", 24).at(sx*2.9, y(s), D2))
            for k in range(9):
                a, r = k*2.4, .16+.05*k
                h = .5+.8*hash_(s, k*sx)
                c = np.array([sx*2.9+r*np.cos(a), y(s)+r*np.sin(a), D2+.42])
                I.join(R.limb([c, c+(.05*np.cos(a), .05*np.sin(a), h*.6), c+(.3*np.cos(a), .3*np.sin(a), h)], [.02, .035, .006],
                              R.pal(("#4C6340", "#5E7347", "#6B6A3C")[k % 3], .7), 5))
            ship.solid((sx*2.9, y(s), D2+.3), (1.5, 1.5, .6), kind="furniture")
    R.stool(ship, 0, y(93.6), D2)
    ship.term("term_garden", (0, y(94.6), D2+1), "rest", (0, -1, 0), 1.4)
    # officers
    for sx in (1, -1):
        for s in (48.6, 52, 55.4, 58.8):
            R.bunk(ship, sx*2.55, y(s), D2, 1.95, .85, sx)
    R.table(ship, 0, y(48.8), D2, .6)
    ship.term("term_bunk_c", (2.1, y(52), D2+.8), "sleep", (-1, 0, 0), 1.3)
