"""Reefwright Shoal: 140 m survey ship. The biggest thing in the system that flies on wings.

Three decks of grown chambers hang off the Whorl, a tall hall with a spiral ramp like the inside of a shell.
Numbers follow data/ships/shoal.ron: lift engines at (9.36, +-25.2 and +-50.4), feet at 43.4 ahead, 0 and 30.8 behind.
Doors, windows, rails and steps are the same size as on the small ships.
"""
import functools
import numpy as np
from shipkit import guns, Hull, Ship, T, chain, detail, prims as P, rot, set_round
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
FIN = R.Wing([(0, 0, 9, -5, 0, .5), (.5, 4.9, 4.2, -7, 0, .34), (1, 10.1, -2.4, -10, 0, .1)], [k/9 for k in range(10)], .8, FIN_M).root(HULL, 0.7)

NOSE, NAME = 136, ("SHOAL", 98, .335, 2.6)
BROW = (121.5, 134.2, .375, .625)
RAMP = (45.0, 54.5, 4.0)                                       # s from, s to, width


# Where the bridge's wall stands: metres from the middle of the ship, and out from the keel.
BRIDGE_RING = [(48.0, 8.73), (58.21, 8.73), (59.0, 8.42), (59.79, 8.04), (60.57, 7.65), (61.36, 7.24), (62.14, 6.83), (62.93, 6.41), (63.71, 5.98), (64.5, 5.53), (65.29, 5.08), (66.07, 4.57), (66.86, 3.99), (67.64, 3.25), (68.43, 2.14)]


def scales():
    return (R.rows(136, 7, .19, .81, 24, 15, 31), R.rows(.03, .388, .06, .97, 6, 26, 32))


@functools.cache
def paint():
    body, wing = scales()
    at = R.picture(HULL, body, wing, dark_from=NOSE, seed=41, per_m=28, wing_cells=(16, 44))
    return at


def build():
    set_round(.5)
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
        b.well(f"lift_cover_{i+1}", "lift", (s-2.2, s+2.2, c-dq, c+dq), "u1" if yy > 26 else "u0", 90 if yy > 26 else 105, 1.5, sharp=2.4)
        R.rocket(ship, f"engine_lift_{i+1}", (sx*9.36, yy, R.tuck(HULL, s, 9.36, 1.55, .15)), 1.55, .9, .125, "lift", "lift")
    R.belly_eye(ship, HULL.point, 112, 0.4)
    b.tail(2.4)

    b.well("gear_door_nose", "gear", (99.2, 109.2, -.0175, .0175), "v1", 95, 2.3, 0, .3)
    R.leg(ship, "nose", 0, 43.4, -4.4, GROUND, 90, .95, .6, .3, start=.3, bay=1.0)
    for sx, w in ((1, "right"), (-1, "left")):
        for s, n in ((33.2, "aft"), (64.0, "mid")):
            a, c = q(s-3, 9.7), q(s-3, 12.1)
            cell = (s-9, s+1.5, a, c) if sx > 0 else (s-9, s+1.5, 1-c, 1-a)
            b.well(f"gear_door_{w}_{n}", "gear", cell, "v1" if sx > 0 else "v0", 100, 2.7, 0, .3)
            R.leg(ship, f"{w}_{n}", sx*10.9, s-ORIGIN, -4.3, GROUND, 95, 1.05, .62, .34, start=.3, bay=1.2)
    # probe hatches under the probe bay
    for k, s in enumerate((82, 87, 92)):
        dq = 1.3/HULL.perimeter(s)
        b.well(f"probe_door_{k+1}", "bay_probe", (s-1.6, s+1.6, -dq, dq), "u0", 100, .7, k*.2, k*.2+.6, sharp=3)

    ins = rooms(ship)
    R.belly_ramp(ship, b, ins, "bay_ramp", "hold", *RAMP, GROUND)
    b.window(BROW, 5, bars=6, inner=ins.c["bridge"]["cave"].point, frame=.13, depth=.4)
    ins.finish()
    wide = next(q for q in ship.data["rooms"] if q["name"] == "bridge")                  # its walls lean out, and people sit well past the narrowest part
    wide["min"][0], wide["max"][0] = -8.6, 8.6
    R.fits(ship, ins, HULL, [WING], .25)
    if not detail():
        set_round(.35)
        furnish(ship, ins)
        R.slim(ship.inside, 319400-sum(p.tris() for p in ship.parts if p.where == "inside")+ship.inside.tris())
        set_round(.5)

    b.finish(1.9, 72, body, .22, R.name_cells(HULL, *NAME), NOSE)
    R.name_on(ship, HULL, *NAME)
    R.door_button(ship, "bay_ramp", (3.1, y(47.2), -7.45), (.3, -1, 0), (3.1, y(47.6), -5.58))
    R.spine(ship, HULL, 12, 117, .3, 2.6, [(ORIGIN+a-3.2, ORIGIN+a+2.2) for a in (23.3, -23.3)])
    R.build_wing(ship, WING, top, under, name="wing", t_flaps=[(.10, .37), (.458, .73)], scales=wing, scale_h=.2, rib_r=.32, gill_turn=-34, hull=HULL, straight=True)
    R.build_wing(ship, FIN, top, top, name="fin", t_flaps=[(.242, .87)], flap="rudder", gills=False, copper=False, c_gill=(.44, .6), c_hinge=.68,
                 rib_r=.16, flap_turn=20, straight=True, slot=.016)
    outside(ship)
    rest = sum(p.tris() for p in ship.parts if p.where == "outside")-ship.outside.tris()
    if detail() < 2:
        R.slim(ship.outside, (254000, 56700)[detail()]-rest)
    for at, side in ((23.3, 1), (0, -1), (-23.3, 1)):
        R.pad(ship, HULL, at, .9, .22 if side > 0 else .02, side)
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
            R.jets(ship, f"jet_{n}_{w}", HULL.point, s, m(.315), .9, (sd, 0, .2), .3, 3)
        for n, s in (("brow", 112), ("back", 12)):
            R.jets(ship, f"jet_{n}_{w}", HULL.point, s, m(.44), .9, (0, 0, 1), .3, 3)
            R.jets(ship, f"jet_{n}_under_{w}", HULL.point, s, m(.09), .9, (0, 0, -1), .3, 3)
        R.lens(ship, HULL.point, 114.5, m(.385), .95, .2)
        R.lens(ship, HULL.point, 117.6, m(.355), .55, .2)
        for k, v in enumerate((.15, .185, .22)):
            R.barbel(ship, HULL, 131-2*k, m(v), 11-2*k, .22, 1.1)
        names = R.name_cells(HULL, *NAME)
        if detail() < 2:                                       # small round windows give the size away
            for z, a, e in ((D1+1.6, 104.6, 115), (D2+1.5, 62, 108)):
                for s in np.arange(a, e, 1.6 if detail() == 0 else 3.2):
                    v = HULL.q_at(float(s), z, sd < 0)
                    if hash_(s, z) > .3 and not any(a-.4 < s < b+.4 and c-.01 < v < d+.01 for a, b, c, d in names):
                        R.pane(ship, HULL.point, float(s), v, .26, "lightwarm" if hash_(z, s) > .4 else "glass")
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
        A(n, label, s0, s1, 2.9, D1, 3.0, 1, cx=side*5.0, ribs=2.7, rib=small, **(dict(lit=1.4, tint="#FFF1D6", glow=2.2) if n == "canteen" else {}))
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


def crate(ship, x, s, z, color="#6E675A", size=1.2):
    h, c = size*.96, R.pal(color, .6)
    m = P.box(size, size, h, c, .03, (0, 0, h/2)).join(P.box(size*.95, size*.95, .03, "darkmetal", 0, (0, 0, h+.005)))
    for a in (-1, 1):
        for b in (-1, 1):
            m.join(P.box(.08, .08, h+.02, "darkmetal", 0, (a*(size/2-.025), b*(size/2-.025), h/2)))
    f = R.frame((-np.sign(x if abs(x) < 3 or z < 0 else x-5)*(size/2+.001), 0, h*.62), (-np.sign(x if abs(x) < 3 or z < 0 else x-5), 0, 0))
    m.join(R.pull(.26, "darkmetal", .013, .05), f @ T(-.2, 0, 0)).join(R.held(P.box(.22, .16, .04, R.pal("#D9D4C6", .8), 0, (0, 0, -.016))), f @ T(.24, 0, 0))
    ship.inside.join(m.at(x, y(s), z))
    ship.solid((x, y(s), z+size*.48), (size, size, size*.96), kind="furniture")


def probe(ship, x, s, z):
    """A survey probe in its cradle: a sealed seed with folded copper vanes, a sensor eye at its nose and a small bell behind."""
    m = R.lathe([(.10, .10), (.20, .16), (.33, .36), (.43, .75), (.46, 1.10), (.44, 1.45), (.36, 1.85), (.24, 2.14), (.17, 2.22)], "bone", 32)
    m.join(R.lathe([(.18, 2.19), (.205, 2.22), (.20, 2.27), (.15, 2.30), (.13, 2.27)], R.COPPER, 28)).join(R.lathe([(.14, 2.25), (.10, 2.32), (0, 2.35)], R.pal("#12191B", .05), 28))
    m.join(R.lathe([(.05, .06), (.12, -.02), (.15, -.105), (.16, -.10), (.14, -.02), (.09, .06), (.125, .085), (.12, .28)], "darkmetal", 24))
    for v, r in ((.62, .405), (1.62, .418)):
        m.join(R.held(R.lathe([(r-.02, v-.04), (r+.016, v-.03), (r+.016, v+.03), (r-.02, v+.04)], "darkmetal", 32)))
    for k in range(5):                                         # vanes folded flat against the body
        t = np.radians(72*k+54)
        at = lambda u, v, o, t=t: ((float(np.interp(v, (.6, .75, 1.1, 1.45, 1.6), (.40, .43, .46, .44, .42)))+.012+o)*np.cos(t+u/.45), (float(np.interp(v, (.6, .75, 1.1, 1.45, 1.6), (.40, .43, .46, .44, .42)))+.012+o)*np.sin(t+u/.45), v)
        m.join(R.patch(at, .30, .86, "copperskin", .12, .014, .005, v=1.12))
    m = m.turned("x", -90).at(0, -1.2, .86)
    for v in (-.62, .50):                                      # two saddles on a sledge
        r = .43
        m.join(R.limb([(-.42, v, .10), (-.52, v, .42), (-r-.03, v, .86)], [.07, .045, .035], "bone")).join(R.limb([(.42, v, .10), (.52, v, .42), (r+.03, v, .86)], [.07, .045, .035], "bone"))
        m.join(R.limb([((r+.02)*np.cos(a), v, .86+(r+.02)*np.sin(a)) for a in np.radians(np.linspace(180, 360, 9))], .032, "bone"))
    m.join(R.plate(1.06, 1.85, .11, "bone", 3.6, .04, .02))
    m.join(R.pebble(.17, .13, .06, R.IVORY, 2.8, 2.6, n=18, rows=5).join(R.led("lightgreen", .010).at(-.03, .02, .029)).join(R.led("lightamber", .010).at(.03, .02, .029)), chain(T(-.36, -.86, .30), R.frame((0, 0, 0), (0, -.8, .6)))).join(R.limb([(-.36, -.84, .09), (-.36, -.83, .29)], .025, R.IVORY))
    m.join(R.vein([(-.36, -.80, .24), (-.40, -.55, .13), (-.30, -.30, .28), (-.16, -.20, .46)], .014, R.HOSE))
    ship.inside.join(m.at(x, y(s), z))
    ship.solid((x, y(s), z+.65), (1.0, 2.4, 1.3), kind="furniture")


def furnish(ship, ins):
    pipes = lambda *names: [R.dress(ship, n, .82, False) for n in names]
    R.whorl(ship, ins, "whorl", y(70), (D0, D1, D2), 1.25, 3.7)
    for s in (66, 74):                                        # between the ribs
        for sx in (1, -1):
            R.stool(ship, sx*4.4, y(s), D0)
            R.stool(ship, sx*4.4, y(s), D1)
    # hold
    for sx in (1, -1):
        for s in np.arange(41.6, 60.5, 1.5):
            for x, at in ((3.3, 2.74), (4.7, 3.97)):             # clear of the walls, which come in at both ends
                if hash_(s*sx, x) > .22:
                    ship.crate_slot((sx*at, y(float(s)), D0))
                    ship.inside.join(P.crate_place().at(sx*at, y(float(s)), D0))
    R.term_pod(ship, "term_cargo", (2.6, y(61.8), D0+1.2), "cargo", (0, -1, 0), 1.3, "power")
    R.term_pod(ship, "term_ramp", (-2.6, y(61.8), D0+1.2), "bay_ramp", (0, -1, 0), 1.3)
    R.extinguisher(ship, 3.2, y(61.8), D0, (0, -1, 0))
    # probe bay
    for sx in (1, -1):
        for s in (80.5, 84, 87.5, 91, 94.5):
            probe(ship, sx*3.2, s, D0)
    R.screen(ship, "screen_probes", (0, y(96.6), D0+1.5), 1.2, .75)
    ship.term("term_probes", (0, y(96.4), D0+1.1), "bay_probe", (0, -1, 0), 1.3)
    R.wall_fit(ship, R.pod(), (1.0, y(96.4), D0+1.25), (0, 1, 0))
    # canteen
    for s, seats, d in ((81.1, (36, 108, 180, 324), 1), (87.9, (36, 180, 252, 324), -1)):
        R.table(ship, -5.3, y(s), D1, .85, things=3)
        R.settle(ship, -5.2, y(79.07 if d > 0 else 89.93), D1, 3.6, d)
        R.pendant(ship, -5.3, y(s), D1+2.02, D1+2.96)
        for a in np.radians(seats):
            R.stool(ship, -5.3+1.27*np.cos(a), y(s)+1.27*np.sin(a), D1, .24)
    R.counter(ship, -7.0, y(84.4), D1, .7, 3.2, kind="galley")
    R.shelf(ship, -7.35, y(84.4), D1+1.72, 2.6, -1, 7)
    R.planter(ship, -2.95, y(89.35), D1, 3, .36)
    ship.term("term_galley", (-6.6, y(84), D1+1), "food", (1, 0, 0), 1.3)
    R.extinguisher(ship, -3.4, y(79.4), D1, (0, 1, 0))
    # cabins
    for n, s0, s1 in (("a", 91, 96.6), ("b", 97.4, 103)):
        for s in (s0+1.25, s1-1.25):
            R.bunk(ship, -6.75, y(s), D1, 1.95, .85, -1, 2)
        R.bunk(ship, -3.55, y(s1-1.25), D1, 1.95, .8, 1, 2, colour=R.pal("#5F7075", .9))
        for x in (-4.0, -4.75):
            R.locker(ship, x, y(s0+.34), D1, (0, 1, 0), .70, .46, 1.86)
        R.stool(ship, -6.6, y((s0+s1)/2), D1, .28)
        ship.term("term_bunk_"+n, (-6.3, y(s0+1.25), D1+.9), "sleep", (1, 0, 0), 1.3)
    # sick bay, labs
    for k, s in enumerate((80.6, 83.2, 85.8)):
        R.bunk(ship, 6.65, y(s), D1, 1.95, .85, 1, colour=R.pal("#7E9490", .9))
        ship.term(f"term_medbed_{k+1}", (6.2, y(s), D1+.8), "medical", (-1, 0, 0), 1.3)
    R.counter(ship, 4.6, y(87.07), D1, 1.9, .6, kind="med", front=(0, -1))
    R.locker(ship, 4.6, y(79.34), D1, (0, 1, 0), .8, .46, 1.86)
    for n, s in (("wetlab", 90.4), ("drylab", 101.6)):
        R.counter(ship, 6.75, y(s), D1, .7, 2.4, kind="galley" if n == "wetlab" else "lab")
        R.screen(ship, "screen_"+n, (7.1, y(s+(.0 if n == "drylab" else -.75)), D1+1.55), .9, .58, -90, 6)
        ship.term("term_"+n, (6.2, y(s), D1+1), "samples", (-1, 0, 0), 1.3)
    R.counter(ship, 5.0, y(95.55), D1, 2.2, .66, kind="lab", front=(0, -1))
    R.stool(ship, 5.5, y(92.6), D1, .26)
    R.organ(ship, "scanner", 5.9, y(98.6), D1, 1.25, -90, (-1, 0, 0))
    R.stool(ship, 5.5, y(101.6), D1, .26)
    R.locker(ship, 4.0, y(102.66), D1, (0, -1, 0), .8, .46, 1.86)
    # map room: a round table to stand over, its middle a lit chart
    R.table(ship, -5.0, y(55.5), D1, 1.5, .85, things=0)
    for r in (1.18, .74, .32):
        ship.inside.join(R.lathe([(r, .8485), (r-.006, .853), (r-.022, .853), (r-.028, .8485)], "lightcool" if r > 1 else R.COPPER, 40).at(-5.0, y(55.5), D1))
    for k in range(9):                                         # islands on it
        a, r = k*2.4, .16+.10*k
        ship.inside.join(R.pebble(.16+.05*(k % 3), .12+.04*(k % 2), .05+.02*(k % 4), R.IVORY if k % 3 else R.TEAL, 2.2, n=16, rows=7).turned("z", 50*k).at(-5.0+r*np.cos(a), y(55.5)+r*np.sin(a), D1+.852))
    for a in np.radians((20, 90, 160, 200, 270, 340)):
        R.stool(ship, -5.0+2.05*np.cos(a), y(55.5)+2.6*np.sin(a), D1, .28)
    ship.term("term_map", (-3.6, y(55.5), D1+1), "map", (1, 0, 0), 1.3)
    R.screen(ship, "screen_map", (-7.2, y(55.5), D1+1.6), 1.5, .9, 90, 6)
    R.counter(ship, -5.0, y(50.42), D1, 2.3, .6, front=(0, 1))
    # workshop, samples, suits
    R.counter(ship, -6.85, y(39.8), D1, .75, 3.4, kind="bench")
    for s in (39.2, 40.4):
        R.wall_fit(ship, R.tools(), (-6.5, y(s), D1+1.62), (-1, 0, 0))
    probe(ship, -4.6, 46.6, D1)
    ship.term("term_workshop", (-6.3, y(39.8), D1+1), "craft", (1, 0, 0), 1.3)
    R.stool(ship, -5.9, y(41.0), D1, .24)
    for x in (-4.1, -4.9):
        R.locker(ship, x, y(37.34), D1, (0, 1, 0), .76, .46, 1.86)
    R.extinguisher(ship, -3.4, y(48.7), D1, (0, -1, 0))
    for s in (51.2, 52.6, 58.4, 59.8):
        crate(ship, 6.5, s, D1, "#5F7075", 1.0)
        crate(ship, 3.6, s, D1, "#5F7075", 1.0)
    R.term_pod(ship, "term_samples", (6.9, y(55.5), D1+1.1), "samples", (-1, 0, 0), 1.6, "power")
    R.counter(ship, 7.0, y(55.5), D1, .62, 1.9, kind="lab")
    for k in range(5):
        R.suit(ship, 6.95, y(38.2+2.4*k), D1, (-1, 0, 0), ("#8B8578", "#6E7F80", "#9A6B4C")[k % 3])
    ship.term("term_suits", (6.6, y(43), D1+1.1), "locker", (-1, 0, 0), 1.4)
    for x in (4.6, 5.4):
        R.locker(ship, x, y(37.34), D1, (0, 1, 0), .76, .46, 1.86)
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
        for s in (106.6, 109.4):
            R.stool(ship, sx*3.7, y(s), D1)
        R.locker(ship, sx*2.1, y(104.34), D1, (0, 1, 0), .76, .46, 1.86)
    R.extinguisher(ship, 1.6, y(111.7), D1, (0, -1, 0))
    H = D1+.35
    R.seat(ship, "seat_pilot", (0, y(127.2), H), "pilot", eye=.98)
    R.console(ship, 0, y(128.35), H, 3.0, [("screen_left", -.95, .62, .36), ("screen_main", 0, .8, .42), ("screen_right", .95, .62, .36)], h=.64)
    ship.term("term_pilot", (.7, y(127.9), H+.8), "controls", (0, -1, 0), 1.8)
    for k, (role, x, s, turn) in enumerate((("scanner", 3.6, 120.5, -90), ("engineer", -3.6, 120.5, 90), ("scanner", 4.6, 116.5, -90),
                                            ("crew", -4.6, 116.5, 90), ("crew", 1.9, 124.6, 0), ("crew", -1.9, 124.6, 0))):
        R.seat(ship, f"seat_{role}_{k+1}", (x, y(s), H), role, turn)
        if turn:
            R.desk(ship, x-np.sign(turn)*.85, y(s), H, turn, f"screen_{role}_{k+1}", .84, .54, 1.24)
        else:
            R.desk(ship, x, y(s+.85), H)
    R.table(ship, 0, y(117.3), H, 1.2, .85, things=0)
    for r in (.95, .55):
        ship.inside.join(R.lathe([(r, .8485), (r-.006, .853), (r-.022, .853), (r-.028, .8485)], "lightcool" if r > .6 else R.COPPER, 40).at(0, y(117.3), H))
    ship.inside.join(R.lathe([(.24, 0), (.22, .10), (.12, .17), (0, .19)], R.TEAL, 28).at(0, y(117.3), H+.848))
    ship.term("term_chart", (0, y(116.1), H+1), "map", (0, -1, 0), 1.4)
    # engine hall: the parts again, grown to size
    for kind, x, s in (("reactor", 0, 26), ("cooler", 3.7, 32), ("cooler", -3.7, 32), ("shield", 3.9, 27), ("shield", -3.9, 27), ("drive", 0, 20.2),
                       ("tanks", 3.9, 22), ("tanks", -3.9, 22), ("air", 3.6, 17.6), ("engines", -3.6, 17.6)):
        k = {"reactor": 2.6, "drive": 2.2}.get(kind, 1.7)
        f = (0, 1, 0) if x == 0 else (-np.sign(x), 0, 0)
        n = f"term_{kind}"+("" if x <= 0 or kind in ("air",) else "_2")
        R.organ(ship, kind, x, y(s), D1, k, 0 if x == 0 else 90*np.sign(x), f, n)
    R.term_pod(ship, "term_power", (1.35, y(35.8), D1+1.2), "power", (0, -1, 0), 1.3, "power")
    R.screen(ship, "screen_power", (2.1, y(35.75), D1+1.5), .9, .58)
    R.seat(ship, "seat_engineer", (2.1, y(34.6), D1), "engineer")
    R.extinguisher(ship, -1.6, y(35.7), D1, (0, -1, 0))
    # garden: beds of grown pots round a walk
    for sx in (1, -1):
        for k, s in enumerate(np.arange(80, 94.5, 2.4)):
            R.planter(ship, sx*2.9, y(s), D2, k*2+(sx > 0), .80)
    R.stool(ship, 0, y(93.6), D2)
    ship.term("term_garden", (0, y(94.6), D2+1), "rest", (0, -1, 0), 1.4)
    # officers
    for sx in (1, -1):
        for s in (48.6, 52, 55.4, 58.8):
            R.bunk(ship, sx*2.55, y(s), D2, 1.95, .85, sx, colour=R.pal("#5F7075" if sx > 0 else "#7A5B48", .9))
    R.table(ship, 0, y(48.8), D2, .6)
    for x in (.95, -.95):
        R.stool(ship, x, y(48.8), D2, .24)
    ship.term("term_bunk_c", (2.1, y(52), D2+.8), "sleep", (-1, 0, 0), 1.3)
    pipes("hold", "fore", "aft", "engines", "workshop")
