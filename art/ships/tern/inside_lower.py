"""Tern lower deck: engineer's bay, cargo hold, docking lobby with the stair, airlock."""
import math
import numpy as np
from shipkit import Mesh, borrow, pipes, prims as P, rooms, rot, things
from shipkit.mats import BLACK, BRASS, DARK, GREEN, GREY, ORANGE, RED, STEEL, WHITE, YELLOW, pal
from .dims import CARGO_DOOR, DOOR_H, DOOR_W, HULL, LOW, LOW_TOP, LOWER, SIDE_DOOR, STAIR, STAIR_HOLE, UP, Y
from . import inside_parts as I
from .inside_parts import CHROME, COPPER, CREAM, INK, INSET, PANEL, PAPER, PAPER2, WORKTOP, label, wx

Z, TOP = LOW, LOW_TOP
DOOR_X = .6
# Two 1.15 m crates need 2.3 m and the deck gives 2.15 m, so the crate bays are sunk 0.2 m into the floor
CEILING = pal("#A8A59C", .6)
WELL = dict(s0=15.3, s1=23.1, x=1.10, z=LOW-.2)
# the services: one bank along the ceiling from the engineer's bay to the airlock wall, clear of the doors and their signs. x, z, radius
PIPES = [(-.74, TOP-.09, .035, COPPER), (-.635, TOP-.09, .025, STEEL), (-.53, TOP-.09, .035, COPPER), (-.425, TOP-.09, .025, STEEL), (-.33, TOP-.09, .018, RED)]
CRATE_X, CRATE_H = 1.74, 1.15
DOCK_Z = -.98                            # middle of the docking hatch


def add(k):
    ship = k.ship
    R = {n: (a, b) for n, _, a, b in LOWER}
    k.room("engineer", LOWER[0][1], *R["engineer"], LOW, LOW_TOP, 0, wall="lining", floor="grate")
    hold_shell(k, *R["hold"])
    k.room("dockside", LOWER[2][1], *R["dockside"], LOW, LOW_TOP, 0, ceil_hole=STAIR_HOLE)
    k.room("airlock", LOWER[3][1], *R["airlock"], LOW, LOW_TOP, 0, holes=[SIDE_DOOR], gaps=[(1, *SIDE_DOOR[:2])])
    rooms.partition(ship, HULL, 11.1, LOW, LOW_TOP)
    rooms.partition(ship, HULL, 14.7, LOW, LOW_TOP, [dict(name="door_engineer", x=DOOR_X, w=DOOR_W, h=DOOR_H, joins=("engineer", "hold"), stripe=YELLOW, slide=-1)],
                    mats=("lining", "ribbed"))
    rooms.partition(ship, HULL, 27.5, LOW, LOW_TOP, [dict(name="door_hold", x=DOOR_X, w=DOOR_W, h=DOOR_H, joins=("hold", "dockside"), stripe=GREEN)],
                    mats=("ribbed", "lining"))
    rooms.partition(ship, HULL, 31.0, LOW, LOW_TOP, [dict(name="door_airlock", x=DOOR_X, w=DOOR_W, h=DOOR_H, joins=("dockside", "airlock"), airtight=True, stripe=ORANGE, frame=YELLOW, slide=-1)])
    dock_wall(k)
    for s, side in ((14.7, -1), (14.7, 1), (27.5, -1), (27.5, 1), (31.0, -1), (31.0, 1)):
        k.put(I.panel_box(.1, .16, .025, CREAM, ("lightgreen",), 1), DOOR_X+.64, s+side*.05, -.85, 180 if side > 0 else 0)
    engineer(k)
    hold(k)
    dockside(k)
    airlock(k)


# ---------------------------------------------------------------- engineer's bay
def engineer(k):
    ship = k.ship
    s0, s1 = 11.15, 14.65
    k.strips((.55,), (12.2, 13.7), TOP, .8)
    k.lamp("engineer", .5, 13.0, -.15, energy=1.0, reach=5, color="#FFE9CC")
    k.alarm_light(.55, 12.95, TOP, "engineer")
    # reactor: a banded drum lying along the port side
    cx, cz, r, a, b = -1.42, -1.12, .72, 11.55, 13.75
    pr = [(.0, -.10), (.30, -.10), (.34, -.06), (.52, -.03), (r-.05, 0), (r, .05), (r, b-a-.05), (r-.05, b-a), (.52, b-a+.03), (.34, b-a+.06), (.30, b-a+.10), (0, b-a+.10)]
    mats = [CREAM, CREAM, "bare", CREAM, "darkmetal", "darkmetal", "darkmetal", CREAM, "bare", CREAM, CREAM]
    m = P.lathe(pr, mats, 40)
    for i in range(9):
        z = .12+(b-a-.24)*i/8
        w = .07 if i % 4 else .10
        m.join(P.lathe([(r, z-w/2), (r+.035, z-w/2+.012), (r+.035, z+w/2-.012), (r, z+w/2)], "bare" if i % 4 else COPPER, 40))
    for e in (-.062, b-a+.045):
        for i in range(10):
            t = 2*math.pi*i/10
            m.join(P.cyl(.024, .03, DARK, 6).at(.45*math.cos(t), .45*math.sin(t), e))
    k.ins.join(m.turned("x", -90).at(cx, Y(a), cz))
    for s in (12.05, 13.25):                              # cradles
        k.b(cx-.55, cx+.55, s-.07, s+.07, Z, cz-.52, "darkmetal", .01)
        k.b(cx+.45, cx+.62, s-.05, s+.05, Z, cz-.2, YELLOW, .01)
        k.b(cx-.62, cx-.45, s-.05, s+.05, Z, cz-.2, YELLOW, .01)
    k.solid(-2.5, cx+r+.04, a-.1, b+.1, Z, cz+r, "furniture")
    k.b(cx+r+.10, cx+r+.14, s0, s1, Z, Z+.05, YELLOW, .004)
    # clamp with a lever, gauges and state lights on the drum
    k.b(cx+r-.06, cx+r+.10, 12.62, 12.78, -1.35, -.85, YELLOW, .015)
    k.b(cx+r+.08, cx+r+.12, 12.66, 12.74, -1.28, -.92, DARK, .008)
    k.b(cx+r+.10, cx+r+.17, 12.68, 12.72, -.98, -.94, RED, .006)
    k.put(I.panel_box(.42, .26, .06, GREY, ("lightgreen", "lightgreen", "lightamber"), 3, True), cx+r+.03, 13.25, -.98, 90)
    k.put(I.card("reactor"), cx+r+.045, 12.25, -1.05, 90)
    k.term("reactor", cx+r+.1, 12.7, -1.05, "reactor", (1, 0, 0))
    # hoses and pipes over it
    rib = pal("#2C2B2A", .75)
    k.tube([(cx, 11.75, cz+r-.03), (cx, 11.75, -.17), (-.60, 11.72, -.14), (-.52, 11.45, -.28), (-.52, 11.1, -.28)], .085, rib, 14, .25)
    for i in range(14):
        k.ins.join(P.lathe([(.09, -.012), (.097, 0), (.09, .012)], DARK, 14).moved(P.between((cx+.12+.06*i, Y(11.735-.008*i), -.166+.003*i), (cx+.2+.06*i, Y(11.73-.008*i), -.163+.003*i))))
    k.put(P.cyl(.14, .03, GREY, 20, bevel=.006).turned("x", 90), -.52, 11.15, -.28, 180)
    k.tube([(-2.05, s0, -.08), (-2.05, s1, -.08)], .075, COPPER, 14)
    k.tube([(-1.82, s0, -.02), (-1.82, s1, -.02)], .05, RED, 12)
    k.tube([(-1.12, 13.3, cz+r-.05), (-1.12, 13.3, -.05), (-1.12, 14.0, -.02), (-1.12, s1, -.02)], .06, "bare", 14, .12)
    k.tube([(-.92, s0, .02), (-.92, s1, .02)], .035, COPPER, 10)
    k.tube([(-.80, s0, .03), (-.80, s1, .03)], .02, YELLOW, 8)
    k.tube([(-.73, s0, .03), (-.73, s1, .03)], .02, RED, 8)
    k.tube([(1.62, s0, -.0), (1.62, s1, -.0)], .06, pal("#A5A29A", .5), 14)
    k.tube([(1.78, s0, .03), (1.78, s1, .03)], .03, COPPER, 10)
    for s in (11.6, 12.5, 13.4, 14.3):
        k.b(-2.2, -.68, s-.02, s+.02, -.0+.055, TOP, STEEL, .004)
        k.b(1.5, 1.86, s-.02, s+.02, .055, TOP, STEEL, .004)
        k.b(1.55, 1.69, s-.022, s+.022, -.067, .06, DARK, .004)
        k.b(-2.13, -1.97, s-.022, s+.022, -.16, .06, DARK, .004)
    # aft wall: drive pumps feeding the main engines
    for x, mat in ((-.02, "bare"), (.62, "bare")):
        k.put(P.lathe([(.0, 0), (.2, 0), (.24, .03), (.24, .20), (.2, .24), (.12, .27), (.12, .32), (.09, .34), (0, .345)], ["darkmetal"]*3+[mat]*2+[COPPER]*3, 28).turned("x", 90), x+.0, 11.42, -.95, 180)
        k.put(P.cyl(.29, .05, GREY, 28, bevel=.01).turned("x", 90), x, 11.17, -.95, 180)
        for i in range(8):
            t = math.pi*i/4
            k.put(P.cyl(.018, .02, DARK, 6).turned("x", 90), x+.265*math.cos(t), 11.218, -.95+.265*math.sin(t), 180)
        k.tube([(x, 11.30, -.72), (x, 11.30, -.35), (x+.02, 11.25, TOP)], .055, COPPER, 12, .1)
        k.tube([(x, 11.30, -1.17), (x, 11.30, -1.6), (x+.25, 11.30, -1.75), (x+.25, 11.3, Z)], .045, STEEL, 12, .1)
        k.put(I.valve(.1, RED), x+.0, 11.34, -.42, 180)
    k.put(I.panel_box(.42, .56, .1, GREY, ("lightgreen",)*4, 3, True), 1.25, 11.16, -.72, 180)
    k.put(I.gauge(.055), 1.14, 11.16, -.32, 180)
    k.put(I.gauge(.055), 1.30, 11.16, -.32, 180)
    # the Wick's rod behind thick glass: grey and dark until the game lights it (docs/WICK_DRIVE.md)
    wx, w, z0, z1 = 1.25, .15, -1.82, -1.08
    k.b(wx-w, wx+w, 11.15, 11.17, z0, z1, INK, 0)
    for a0, a1, b0, b1 in ((wx-w, wx-w+.045, z0, z1), (wx+w-.045, wx+w, z0, z1), (wx-w, wx+w, z0, z0+.07), (wx-w, wx+w, z1-.07, z1)):
        k.b(a0, a1, 11.15, 11.36, b0, b1, GREY, .012)
    k.b(wx-w+.04, wx+w-.04, 11.325, 11.345, z0+.06, z1-.06, "glassclear", 0)
    for z in (z0+.035, z1-.035):
        for x in (wx-w+.03, wx+w-.03):
            k.put(P.cyl(.011, .012, DARK, 6).turned("x", 90), x, 11.358, z, 180)
    for z in (z0+.07, z1-.12):
        k.put(P.cyl(.042, .05, BRASS, 16, bevel=.006), wx, 11.255, z, 0)
    rod = ship.part("wick_rod", (wx, Y(11.255), (z0+z1)/2), where="inside")
    rod.join(P.cyl(.026, z1-z0-.22, pal("#A8A69E", .15), 16).at(z=-(z1-z0-.22)/2))
    k.solid(-.32, 1.48, 11.15, 11.5, Z, -.1)
    k.term("drive", .95, 11.45, -.9, "drive", (0, 1, 0))
    # frame of the unit rack along the starboard wall
    X, a, b, c = 1.58, 11.75, 13.0, 14.25
    for s in (a, b, c):
        k.b(X, X+.05, s-.025, s+.025, Z, .02, GREY, .008)
        k.fit(1, X+.04, s-.012, s+.012, Z+.02, .02, PANEL, solid=False)
    for z in (Z+.06, .0):
        k.b(X, X+.05, a, c, z-.03, z+.03, GREY, .008)
    k.on(1, a, c, Z+.05, .0, INSET, .02, INK)
    k.solid(X, 2.6, a-.03, c+.03, Z, .02)
    units = [("cooler", "Cooler", -1.72, .5, ("lightgreen",), True), ("shield", "Shield", -1.14, .5, ("lightgreen", "lightamber"), False), ("air", "Air plant", -.55, .54, ("lightgreen", "lightgreen"), True)]
    for n, _, z, h, li, fins in units:
        k.b(X+.02, 2.42, a+.03, a+.06, z-h/2-.03, z-h/2, STEEL, 0)
        k.b(X+.02, 2.42, b-.06, b-.03, z-h/2-.03, z-h/2, STEEL, 0)
        k.b(X+.02, X+.05, a, b, z-h/2-.045, z-h/2-.012, GREY, .005)
        sm = (a+b)/2
        part = ship.part("unit_"+n, (X-.01, Y(sm), z), where="inside")
        part.join(I.rack_unit(1.10, h, .78, (I.BLUE, GREEN, ORANGE)[units.index((n, _, z, h, li, fins))], li, fins).turned("z", -90))
        ship.moves(part, "bay_"+n, slide=-.5, axis="x")
        k.term(n, X, sm, z, n, (-1, 0, 0))
    # fuses: shelf with eight glass tubes, in front of a dark board
    fz = -.86
    k.b(X+.30, X+.34, b+.03, c-.03, fz-.14, -.04, pal("#26282A", .6), .005)
    k.b(X+.03, X+.36, b+.02, c-.02, fz-.18, fz-.14, STEEL, .005)
    for i in range(8):
        s = b+.16+.133*i
        q = ship.part(f"fuse_{i+1}", (X+.20, Y(s), fz), where="inside")
        q.join(P.cyl(.031, .03, BRASS, 12, bevel=.004).at(z=0)).join(P.cyl(.031, .03, BRASS, 12, bevel=.004).at(z=.31))
        q.join(P.cyl(.012, .28, "lightwarm", 8).at(z=.03))
        q.join(P.lathe([(.028, .03), (.028, .31)], "glassclear", 12))
        for z in (0, .31):
            k.b(X+.225, X+.30, s-.02, s+.02, fz+z+.002, fz+z+.028, COPPER, .004)
        k.b(X+.17, X+.23, s-.034, s+.034, fz-.142, fz-.002, DARK, .006)
        k.b(X+.288, X+.300, s-.016, s+.016, fz+.44, fz+.46, "lightgreen", 0)
        k.put(label(.06, .03, PAPER, text=f"F{i+1}"), X+.300, s, fz+.395, -90)
    k.term("fuses", X, 13.62, -.7, "fuses", (-1, 0, 0))
    # breakers and cables under the fuses
    for i in range(5):
        s = b+.15+.235*i
        k.b(X+.06, X+.42, s-.10, s+.10, -1.50, -1.08, DARK, .012)
        k.b(X+.05, X+.062, s-.05, s+.05, -1.18, -1.14, ("lightgreen", "lightgreen", "lightamber", "lightgreen", "lightgreen")[i], 0)
        for j in range(4):
            k.b(X+.052, X+.062, s-.06, s+.06, -1.28-.03*j, -1.27-.03*j, INK, 0)
        for j, col in enumerate((RED, YELLOW, BLACK)):
            q = s-.05+.05*j
            k.tube([(X+.12, q, -1.49), (X+.09-.02*j, q+.02, -1.72), (X+.2, q+.08*(1-j), -1.9), (X+.36, q+.1, -1.86)], .012, col, 6, .1)
    k.b(X+.04, X+.5, b+.02, c-.02, -1.53, -1.50, STEEL, .004)
    # two cabinet doors over the fuses; they fold back clear of the way to the hold
    w = (c-b-.05)/2
    for name, s, d in (("hatch_fuses", c-.015, -1), ("hatch_fuses_left", b+.015, 1)):
        door = ship.part(name, (X-.012, Y(s), 0), where="inside")
        door.join(P.box(.03, w-.004, 1.06, PANEL, .008, (0, d*w/2, -.57)))
        door.join(P.box(.012, w*.84, .92, CREAM, .005, (-.02, d*w/2, -.57)))
        door.join(P.box(.05, .03, .16, RED, .008, (-.04, d*(w-.05), -.6)))
        for z in (-.2, -.95):
            door.join(P.box(.05, .05, .1, YELLOW, .006, (-.005, d*.01, z)))
        door.join(P.box(.008, w*.8, .9, GREY, .003, (.018, d*w/2, -.57)))
        door.join(I.card("fuse_list").turned("z", 90).at(.022, d*w*.5, -.4))
        if d < 0:
            door.join(I.card("fuse_how").turned("z", -90).at(-.027, d*w*.5, -.42))
        else:
            door.join(I.vent(.3, .3).turned("z", -90).at(-.027, d*w*.5, -.8))
        ship.moves(door, "hatch_fuses", turn=120*d, axis="z")
    # extinguisher by the door, warning labels
    k.b(-.24, 0, 14.60, 14.65, -1.80, -1.08, STEEL, .006)
    k.put(P.extinguisher(), -.12, 14.522, -1.72)
    k.term("extinguisher", -.12, 14.5, -1.4, "extinguisher", (0, -1, 0))
    k.put(I.card("fire"), -.12, 14.645, -.6)
    k.wall_panels(14.7, False, [(-2.3, -1.2), (-1.2, -.4)], [(Z+.15, -1.2), (-1.2, -.2)])
    k.put(I.toolbox(RED), -.66, 14.42, Z, 0)
    k.solid(-.88, -.44, 14.3, 14.55, Z, Z+.2)
    k.b(-2.2, -.95, 14.05, 14.6, Z, -1.15, PANEL, .01)    # bench with a vice, over drawers
    k.solid(-2.4, -.95, 14.05, 14.65, Z, -1.12)
    for i in range(3):
        k.put(I.front(.40, .26, grip=INK), -1.99+.415*i, 14.05, -1.32)
        k.put(I.front(.40, .5, grip=INK), -1.99+.415*i, 14.05, -1.72)
    k.b(-2.3, -.92, 14.02, 14.65, -1.15, -1.10, "wood", .01)
    k.put(borrow.prop("vice", scale=.85, step=24), -1.12, 14.23, -1.10)
    k.put(borrow.prop("meter", step=24), -1.42, 14.24, -1.10, 14)
    k.put(borrow.prop("tin", "#B8923A", "GREASE", step=24), -2.02, 14.46, -1.10, 10)
    k.put(borrow.prop("tin", "#5F7A6A", "FLUX", .036, .085, step=24), -1.89, 14.50, -1.10, -14)
    k.put(borrow.prop("spanner", .19), -1.72, 14.17, -1.10, 24)
    k.put(borrow.prop("rag", "#A5452E", step=36), -1.86, 14.24, -1.10, 10)
    k.b(-2.2, -1.0, 14.62, 14.645, -.85, -.3, GREEN, .004)
    for x in (-2.17, -1.03):
        for z in (-.82, -.33):
            k.put(P.cyl(.007, .004, STEEL, 6).turned("x", 90), x, 14.62, z)
    def hang(name, x, z, *a, turn=90, top=.0, **kw):         # tools on pegs, held flat against the board
        k.put(borrow.prop(name, *a, step=24, **kw).turned("x", 90).turned("y", turn), x, 14.612, z)
        for dx in (-.013, .013):
            k.put(P.rod((dx, .010, 0), (dx, -.026, .004), .0026, STEEL, 6), x, 14.612, z+top)
    for i, l in enumerate((.26, .23, .20, .17, .145)):
        hang("spanner", -2.10+.075*i, -.42-l/2, l, turn=-90, top=l*.44)
    for i, c in enumerate(("#B5602F", "#2C5A7A", "#B8923A")):
        hang("screwdriver", -1.68+.075*i, -.56, c, (.24, .21, .18)[i], turn=90, top=(.24, .21, .18)[i]/2-.108)
    hang("hammer", -1.36, -.57, turn=-90, top=.098)
    k.put(P.lathe([(.060, -.006), (.066, 0), (.060, .006), (.048, .006), (.048, -.006), (.060, -.006)], INK, 22).turned("x", 90), -1.17, 14.608, -.52)   # roll of tape
    k.put(P.rod((0, 0, 0), (0, -.030, .004), .004, STEEL, 6), -1.17, 14.62, -.476)


# ---------------------------------------------------------------- hold
def hold_shell(k, s0, s1):
    ship, ins, w = k.ship, k.ins, WELL
    half = HULL.half_width(20, LOW, 0)
    for a, b in ((s0, w["s0"]), (w["s1"], s1)):
        ins.join(rooms.floor(HULL, a, b, LOW, INSET-.03, "deck"))
        rooms.sheet(ship, (-half, Y(a)), (half, Y(b)), LOW-.06, .12)
    a, b, x = w["s0"], w["s1"], w["x"]
    ins.join(rooms.floor(HULL, a, b, LOW, INSET-.03, "deck", xs=(-x, x)))
    rooms.sheet(ship, (-x, Y(a)), (x, Y(b)), LOW-.06, .12)
    for sd in (1, -1):
        ins.join(rooms.floor(HULL, a, b, w["z"], .03, "deck", xs=(x, 3) if sd > 0 else (-3, -x)))
        lo, hi = sorted((sd*x, sd*half))
        rooms.sheet(ship, (lo, Y(a)), (hi, Y(b)), w["z"]-.06, .12)
        k.b(sd*(x-.0), sd*(x+.012), a, b, w["z"], LOW, "darkmetal", 0)
        for s, f in ((a, 1), (b, -1)):
            xw = wx(s, LOW)
            k.b(sd*x, sd*xw, s-.006, s+.006, w["z"]-.0, LOW, "darkmetal", 0)
        ins.join((lambda m: m if sd > 0 else m.mirrored())(rooms.lining(HULL, a, b, w["z"]-.12, LOW, INSET, "darkmetal", sides=(1,), rows=2)))
    ins.join(rooms.floor(HULL, s0, s1, LOW_TOP, INSET-.03, CEILING, False))
    ins.join(rooms.lining(HULL, s0, s1, LOW, LOW_TOP+.1, INSET, "ribbed", holes=[CARGO_DOOR], rows=8))
    for a, b in ((s0, w["s0"]), (w["s1"], s1)):           # tuck the wall below the floor sheet
        ins.join(rooms.lining(HULL, a, b, LOW-.1, LOW, INSET, "darkmetal", rows=1))
    ww = min(wx(s, LOW+.3) for s in (s0, s1))
    ship.room("hold", LOWER[1][1], (-ww, Y(s0), LOW), (ww, Y(s1), LOW_TOP), 0)
    k.side_solids(s0, s1, LOW, LOW_TOP, [(-1, *CARGO_DOOR[:2])])


def hold(k):
    ship, w = k.ship, WELL
    s0, s1 = 14.75, 27.45
    c0, c1 = CARGO_DOOR[:2]
    bays = [w["s0"]+1.3*i for i in range(7)]
    ribs = [14.80]+bays+[24.35, 25.55, 26.35, 27.36]
    lights = [15.95, 18.55, 21.15, 24.4, 26.4]
    for s in ribs:
        for side in (1, -1):
            if side < 0 and c0-.15 < s < c1+.15:
                continue
            k.on(side, s-.055, s+.055, (w["z"] if w["s0"] <= s <= w["s1"] else LOW)+.01, TOP-.005, INSET-.01, .10, pal("#D3CFC6", .5), rows=9, bev=.03)
        k.b(-2.45, 2.45, s-.05, s+.05, TOP-.042, TOP+.01, pal("#D3CFC6", .5), .015)
    for side in (1, -1):                                  # door posts, then rails and bolts between ribs
        spans = [(a+.06, b-.06) for a, b in zip(ribs, ribs[1:])]
        if side < 0:
            spans = [(a, b) for a, b in spans if b < c0]+[(24.41, c0-.10)]
        spans = [(a, b) for a, b in spans if b-a > .15]
        for z in (LOW+.95, LOW+1.52):
            for a, b in spans:
                k.on(side, a, b, z-.05, z+.05, INSET-.005, .05, GREEN, bev=.012, step=.6)
                for q in ((a+.2, b-.2) if b-a > .8 else ((a+b)/2,)):
                    x = side*(wx(q, z)-.05)
                    k.put(P.cyl(.035, .035, DARK, 10, bevel=.006).turned("x", 90), x, q, z, -90*side)
                    k.put(P.cyl(.02, .05, STEEL, 8).turned("x", 90), x, q, z, -90*side)
        for a, b in spans:                                # bolts down the edges of each wall sheet
            for q in (a+.05, b-.05):
                for z in np.arange(LOW+.2, TOP-.1, .36):
                    if min(abs(z-LOW-.95), abs(z-LOW-1.52)) > .08:
                        k.put(P.cyl(.011, .010, STEEL, 6).turned("x", 90), side*(wx(q, z)+.004), q, z, -90*side)
    # frame round the cargo opening
    for s in (c0-.09, c1+.09):
        k.on(-1, s-.075, s+.075, LOW+.01, TOP-.005, INSET-.01, .06, GREEN, rows=8, bev=.012)
        for i in range(6):
            z = LOW+.2+.32*i
            k.on(-1, s-.075, s+.075, z, z+.12, INSET+.048, .006, YELLOW, bev=.001)
    k.b(-2.60, -2.42, c0-.16, c1+.16, TOP-.075, TOP-.005, GREEN, .01)
    k.b(-2.46, -2.34, c0, c1, LOW, LOW+.006, YELLOW, 0)
    k.put(I.panel_box(.2, .34, .08, YELLOW, ("lightgreen", "lightred"), 2), -wx(24.5, -.9)+.05, 24.60, -.86, 90)
    k.term("cargo_door", -2.45, 24.60, -.86, "cargo_door", (1, 0, 0))
    # floor: slotted cargo rails and yellow lines beside the aisle, black tie-down strips in the bays
    for side in (1, -1):
        x = side*w["x"]
        k.b(x-side*.13, x, s0, w["s1"]+.05, LOW-.01, LOW+.008, STEEL, .003)
        k.b(x-side*.19, x-side*.14, s0, s1, LOW-.01, LOW+.004, YELLOW, 0)
        k.b(x-side*.13, x, w["s1"]+.05, s1, LOW-.01, LOW+.008, STEEL, .003)
        for s in np.arange(s0+.15, s1-.1, .2):
            k.b(x-side*.09, x-side*.04, s-.045, s+.045, LOW, LOW+.0095, INK, 0)
        for i, s in enumerate(bays[:-1]):
            for dx in (.35, .95):
                k.b(side*(w["x"]+dx-.035), side*(w["x"]+dx+.035), s+.06, s+1.24, w["z"]-.01, w["z"]+.008, DARK, 0)
            k.b(side*(w["x"]-.002), side*(w["x"]-.014), s+.5, s+.8, LOW-.09, LOW-.03, YELLOW, 0)
            for lvl in (0, 1):
                ship.crate_slot((side*CRATE_X, Y(s+.65), w["z"]+CRATE_H*lvl))
            k.put(label(.2, .1, YELLOW, text=f"{'S' if side > 0 else 'P'}{i+1}"), side*(wx(s+.65, TOP-.14)-.0), s+.65, TOP-.14, -90*side)
        for s in (w["s0"], w["s1"]):
            k.b(side*w["x"], side*(wx(s, LOW)-.01), s-.05, s+.05, LOW-.01, LOW+.006, YELLOW, 0)
    # ceiling: lights, pipes, cable tray, hoist rail
    k.strips((-1.0, 1.0), lights, TOP-.045, .7)
    for i, s in enumerate((16.0, 19.0, 22.0, 25.6)):
        k.lamp(f"hold_{i+1}", (1.0, -1.0)[i % 2], s, -.25, energy=1.15, reach=6.5)   # by turns under each row, clear of the yellow rail
    k.alarm_light(0, 17.25, TOP-.055, "hold", "y")
    k.alarm_light(0, 26.95, TOP-.055, None, "y")
    pipes.run(k.put, PIPES, 14.75, 27.45, TOP-.042, ribs[1:-1], joints=((1, 17.35), (0, 20.0), (3, 22.6)))
    for z, wd in ((TOP-.06, .13), (TOP-.15, .13)):
        k.b(-wd/2, wd/2, 15.0, 26.6, z-.008, z+.008, YELLOW, 0)
    k.b(-.012, .012, 15.0, 26.6, TOP-.15, TOP-.06, YELLOW, 0)
    for s in (15.0, 26.6):
        k.b(-.08, .08, s-.03, s+.03, TOP-.18, TOP-.05, DARK, .008)
    h = 24.05
    # group "crane": the trolley runs aft along the rail, then the hook comes down on a two-part rope
    top = TOP-.17
    car = ship.part("hoist_car", (0, Y(h), top), where="inside")
    car.join(P.box(.34, .32, .13, YELLOW, .02, (0, 0, -.065))).join(P.box(.20, .13, .10, DARK, .015, (0, .205, -.06)))
    for x in (-.1, .1):
        car.join(P.cyl(.035, .03, STEEL, 12).turned("y", 90).at(x-.015, 0, .03))
    car.join(label(.2, .07, text="250 kg").at(0, -.16, -.065))
    ship.moves(car, "crane", slide=-7.0, axis="y", end=.6)
    drop, rope = .42, None
    for i, r in enumerate((.009, .006)):                      # each half waits inside the rail and the floor above
        low = -.21+.01*i
        rope = ship.part(("hoist_rope", "hoist_hook")[i], (0, Y(h), top), rope.name if rope else car.name, where="inside")
        rope.join(P.rod((0, 0, low), (0, 0, low+drop+.03), r, STEEL, 8))
        ship.moves(rope, "crane", slide=-drop, axis="z", start=.6)
    rope.join(P.cyl(.05, .05, RED, 12, bevel=.01).at(0, 0, -.25))
    rope.join(P.tube([(0, 0, -.25), (0, .045, -.30), (0, .02, -.36), (0, -.04, -.33)], .013, STEEL, 8, .03))
    # hoist box on a post by the bays
    x = wx(23.75, -.95)-.04
    k.put(I.panel_box(.22, .32, .08, YELLOW, ("lightgreen",), 2), x, 23.75, -.86, -90)
    k.put(label(.22, .08, text="Hoist"), x+.03, 23.75, -.62, -90)
    k.term("hoist", 2.4, 23.75, -.86, "hoist", (-1, 0, 0))
    # loose straps, trolley, extinguisher, net locker in the open end
    for s, c in ((24.75, YELLOW), (25.0, YELLOW), (25.25, ORANGE)):
        k.put(I.strap_coil(c), wx(s, -.6)-.06, s, LOW+1.42, -90)
    k.put(I.trolley(), 2.02, 26.0, LOW, 0)
    k.solid(1.65, 2.4, 25.35, 26.55, LOW, LOW+.95)
    k.put(P.crate("#B9A884", .6, .42), 2.02, 26.2, LOW+.245)
    k.bs(1.75, 2.45, 26.75, 27.32, LOW, LOW+.9, GREEN, .02)
    k.b(1.72, 2.47, 26.73, 27.34, LOW+.9, LOW+.94, DARK, .008)
    k.put(I.front(.52, .8, GREEN, "left", YELLOW), 1.75, 27.035, LOW+.45, -90)
    k.put(I.toolbox(RED), 2.1, 27.0, LOW+.94, 80)
    k.b(1.34, 1.56, 14.75, 14.79, LOW+.47, LOW+1.17, I.PLATE, .005)
    k.put(P.extinguisher(), 1.45, 14.868, LOW+.55, 180)
    k.put(I.clipboard("stores_count"), -.35, 27.44, -.85)
    k.put(I.card("load_plan"), -1.0, 27.44, -.75)
    k.put(P.box(.64, .062, .124, DARK, .006).join(label(.62, .108, GREEN, WHITE, text="Engineer's bay").at(0, -.031, 0)), DOOR_X, 14.82, .018, 180)
    for sgn, s, turn in ((1, 14.755, 180), (-1, 27.445, 0)):
        for z in (LOW+.95, LOW+1.52):
            for xa, xb in ((-2.4, -.5), (1.6, 2.4)):
                k.b(xa, xb, s-.02, s+.02, z-.05, z+.05, GREEN, .01)
    k.put(I.strap_coil(YELLOW), -1.6, 14.78, LOW+1.45, 180)
    k.put(I.strap_coil(YELLOW), -1.25, 14.78, LOW+1.45, 180)
    k.put(I.strap_coil(YELLOW), -1.7, 27.42, LOW+1.45)


# ---------------------------------------------------------------- docking lobby
def dockside(k):
    ship = k.ship
    s0, s1 = 27.55, 30.95
    k.strips((.25, 1.4), (29.2,), TOP, .9)
    k.lamp("dockside", .6, 29.2, -.2, energy=1.0)
    k.alarm_light(.6, 30.4, TOP)
    st = STAIR
    x, run, rise = (st["x0"]+st["x1"])/2, st["s_foot"]-st["s_top"], UP-LOW
    k.put(P.steps(rise, run, .92, 10, "grate", YELLOW), x, st["s_foot"], LOW, 180)
    for i in range(10):
        k.b(x-.457, x+.457, st["s_foot"]-run*(i)/10-.03, st["s_foot"]-run*i/10+.004, LOW+rise*(i+1)/10-.045, LOW+rise*(i+1)/10+.002, YELLOW, .003)
    # sloped solid through the tread middles, and one for the rail
    a, b = st["s_foot"]+.15, st["s_top"]+.05
    L, ang = math.hypot(a-b, rise), -math.degrees(math.atan2(rise, a-b))
    n = np.array([0, math.sin(math.radians(-ang)), math.cos(math.radians(ang))])
    c = np.array([x, Y((a+b)/2), (LOW+UP)/2])
    ship.solid(tuple(c-n*.06), (1.0, L, .12), rot("x", ang), "ramp")
    cut = .48
    for xr in (st["x1"]+.0, st["x0"]-.04):
        # ends level with the rail you see, so there is room to turn between it and the bulkhead
        ship.solid((xr+.02, c[1]-cut/2*(a-b)/L, c[2]+.50+cut/2*rise/L), (.04, L-.25-cut, .62), rot("x", ang), "rail")
    # cupboards under the stair
    xi = -st["x1"]+.03
    k.fit(-1, xi, 27.56, 28.95, LOW, LOW+.98, CREAM)
    for i in range(3):
        k.front(-1, xi, 27.57+.46*i, 28.03+.46*i, LOW+.08, LOW+.96, handle="right", mat=GREEN if i == 1 else None)
    k.fit(-1, xi+.05, 28.95, 29.5, LOW, LOW+.42, CREAM)
    k.front(-1, xi+.05, 28.96, 29.49, LOW+.06, LOW+.40)
    k.b(-2.55, -xi, 27.56, 28.97, LOW+.98, LOW+1.01, WORKTOP, .005)
    k.put(P.crate("#C2622D", .4, .3), -1.6, 27.82, LOW+1.01, 6)
    # green lockers to starboard, with a bench between them and suit pegs
    X = 2.0
    k.fit(1, X, 27.95, 29.55, LOW, .02, CREAM)
    for i in range(4):
        k.front(1, X, 27.96+.395*i, 28.355+.395*i, LOW+.1, -.02, mat=pal("#2F6B52", .5), handle="right", grip=STEEL, vent=True)
        k.put(label(.14, .06, text=f"Suit {i+1}"), X-.024, 28.157+.395*i, -.25, -90)
    k.term("lockers_dockside", X, 28.7, -.8, "locker", (-1, 0, 0))
    k.fit(1, 2.05, 29.6, 30.9, LOW, LOW+.42, CREAM)
    k.b(2.02, 2.5, 29.6, 30.92, LOW+.42, LOW+.48, "leather", .02)
    k.front(1, 2.05, 29.61, 30.25, LOW+.05, LOW+.40)
    k.front(1, 2.05, 30.25, 30.89, LOW+.05, LOW+.40)
    k.on(1, 29.65, 30.88, -.62, -.50, INSET, .025, "wood")
    for i, (m, h) in enumerate(((ORANGE, .75), (I.NAVY, .8), (GREEN, .6))):
        k.put(I.coat(m, h), wx(30, -.6)-.027, 29.87+.415*i, -.545, -90)
        k.put(I.peg(), wx(30, -.56)-.024, 29.87+.415*i, -.535, -90)
    k.put(I.boots(), 1.85, 30.5, LOW, -80)
    k.put(I.helmet(WHITE), 2.25, 29.85, LOW+.48, -70)
    for side in (1, -1):
        k.on(side, s0, s1, LOW+.02, LOW+.12, INSET-.004, .02, DARK, bev=.006)
    k.panels(-1, [27.6, 28.5, 29.4, 30.2, 30.9], [(LOW+.15, -1.15), (-1.15, -.3)], rows=2)
    k.panels(1, [29.6, 30.25, 30.9], [(-1.5, -.7), (-.48, 0)], rows=2)
    # forward wall: control panel, warnings
    k.wall_panels(31.0, False, [(-2.3, -1.3), (-1.3, -.45)], [(LOW+.15, -1.15), (-1.15, -.1)])
    k.put(I.panel_box(.36, .5, .09, GREY, ("lightgreen", "lightgreen", "lightred"), 3, True), -.42, 30.93, -.8)
    k.term("dock_panel", -.42, 30.9, -.8, "dock_panel", (0, -1, 0))
    k.put(label(.36, .1, YELLOW, text="Docking"), -.42, 30.93, -.42)
    k.put(I.card("airlock_steps"), -1.6, 30.92, -.65)
    k.b(1.44, 1.66, 30.91, 30.95, LOW+.52, LOW+1.22, I.PLATE, .005)
    k.put(P.extinguisher(), 1.55, 30.832, LOW+.6)
    k.wall_panels(27.5, True, [(-.4, .02)], [(LOW+.15, -1.15), (-1.15, -.1)])
    k.put(I.gauge(.09), -.2, 27.57, -.65, 180)
    k.put(I.card("lift_plan"), 1.62, 27.56, -.7, 180)
    k.put(P.box(.34, .12, .42, RED, .012, (0, -.06, 0)).join(P.box(.346, .004, .426, DARK, 0, (0, -.075, 0))).join(P.box(.030, .012, .050, CHROME, .003, (.150, -.122, 0))).join(P.handle(.12, DARK, .008, .035).at(0, -.06, .21)).join(label(.2, .1, text="First aid").at(0, -.12, .08)), 1.62, 27.56, -1.2, 180)
    pipes.run(k.put, PIPES, s0, s1, TOP, (27.95, 29.25, 30.55), joints=((0, 28.6), (3, 29.9)))
    pipes.run(k.put, [(1.92, TOP-.085, .05, pal("#A5A29A", .5))], s0, s1, TOP, (27.80, 30.70))
    k.b(DOOR_X-.45, DOOR_X+.45, 30.62, 30.92, LOW, LOW+.004, YELLOW, 0)
    for i in range(6):
        k.ins.join(P.slab([(0, 0), (.07, 0), (.17, .3), (.10, .3)], .004, .006, INK).at(DOOR_X-.43+.15*i-.0, Y(30.62), LOW))


# ---------------------------------------------------------------- airlock
def dock_wall(k):
    """The wall ahead of the airlock, with a round hole for the hatch and the crawl tube to the docking port."""
    W, top, r, ins = .66, DOCK_Z+.66, .5, k.ins
    hole = [(0, 2*W, top-LOW)]
    ins.join(rooms.wall(HULL, 33.35, LOW, LOW_TOP, INSET-.03, "lining", hole, False))
    ins.join(rooms.wall(HULL, 33.45, LOW, LOW_TOP, INSET-.03, "lining", hole, True))
    k.solid(-2.7, 2.7, 33.35, 33.45, LOW, LOW_TOP, "wall")
    n = 40
    ang = [2*math.pi*(i+.5)/n+math.pi/4-math.pi/n for i in range(n)]          # so the corners fall on points
    box = [(W*math.cos(t)/max(abs(math.cos(t)), abs(math.sin(t))), W*math.sin(t)/max(abs(math.cos(t)), abs(math.sin(t)))) for t in ang]
    v = [(x, Y(33.35), DOCK_Z+z) for x, z in box]+[(r*math.cos(t), Y(33.35), DOCK_Z+r*math.sin(t)) for t in ang]
    ins.join(Mesh().add(v, [(i, (i+1) % n, n+(i+1) % n, n+i) for i in range(n)], CREAM))
    k.b(-W, W, 33.35, 33.45, LOW, DOCK_Z-W, CREAM, 0)
    # tube: steps up over the nose wheel's well, then widens to the port in the nose
    def at(f, d=0):
        s = 33.35+(36.80-33.35)*f
        return (0, s, float(np.interp(s, (33.35, 33.88, 36.8), (DOCK_Z, -.70, -.45)))), float(np.interp(s, (33.88, 36.8), (r, .70)))-d
    def hoop(f, d=0):
        (_, s, z), q = at(f, d)
        return [(q*math.cos(t), Y(s), z+q*math.sin(t)) for t in ang]
    def band(a, b, mat):
        ins.join(Mesh().add(a+b, [(i, (i+1) % n, n+(i+1) % n, n+i) for i in range(n)], mat, smooth=True))
    fs = [0, .1536, .36, .57, .79, 1]
    for a, b in zip(fs, fs[1:]):
        band(hoop(a), hoop(b), CREAM)
        band(hoop(b-.02), hoop(b-.018, .03), STEEL), band(hoop(b-.018, .03), hoop(b-.004, .03), STEEL)
    ins.join(Mesh().add(hoop(1), [tuple(range(n))], STEEL))                    # inside of the outer hatch
    k.put(P.lathe([(.42, 0), (.42, .03), (.30, .07), (0, .08)], GREY, 32).turned("x", 90), 0, 36.80, -.45)
    k.put(I.valve(.16, YELLOW), 0, 36.71, -.45)
    for f in (.25, .46, .68, .89):                                             # pull yourself along
        (_, s, z), q = at(f)
        k.put(P.handle(.3, YELLOW, .014, .06).turned("z", 90), 0, s, z-q)
    (_, s, z), q = at(.5)
    k.put(P.box(.10, .5, .02, "light", .004), 0, s, z+q-.02)
    k.lamp("dock_tube", 0, s, z+.2, energy=.35, reach=2.6)


def airlock(k):
    s0, s1 = 31.05, 33.35
    k.strips((0,), (32.2,), TOP, 1.1)
    k.lamp("airlock", 0, 32.2, -.2, energy=.9, reach=5)
    k.alarm_light(-.8, 32.2, TOP, None, "y")
    ring, leaf = I.hatch(.5)
    k.put(ring, 0, 33.34, DOCK_Z)
    hinge = (-.56, Y(33.34)-.05, DOCK_Z)
    door = k.ship.part("hatch_dock", hinge, where="inside")
    door.join(leaf.at(.56, .05, 0))
    door.join(P.box(.07, .07, .22, YELLOW, .01))
    k.ship.moves(door, "hatch_dock", turn=-105, axis="z")
    k.solid(-.7, .7, 33.2, 33.36, LOW, 0)
    k.b(-.75, .75, 33.0, 33.3, LOW, LOW+.005, YELLOW, 0)
    k.term("dock_hatch", 0, 33.2, -1.0, "dock_hatch", (0, -1, 0))
    d0, d1 = SIDE_DOOR[:2]
    for s in (d0-.07, d1+.07):                            # frame round the outer door
        k.on(1, s-.055, s+.055, LOW+.01, TOP-.01, INSET-.01, .05, YELLOW, rows=8, bev=.012)
    k.on(1, d0-.12, d1+.12, -.045, TOP-.012, INSET-.01, .05, YELLOW, bev=.01)
    k.b(2.0, 2.44, d0, d1, LOW, LOW+.005, YELLOW, 0)
    for i in range(6):
        k.b(2.0, 2.44, d0+.04+.165*i, d0+.12+.165*i, LOW+.005, LOW+.007, INK, 0)
    k.put(I.panel_box(.24, .42, .09, GREY, ("lightgreen", "lightred"), 2, True), wx(33.05, -.85)-.02, 33.05, -.85, -90)
    k.term("airlock", 2.3, 33.0, -.85, "airlock", (-1, 0, 0))
    k.put(I.lift_handle(.5), wx(31.38, -.95)-.0, 31.38, -.95, -90)
    # port wall: suit hooks over a bench, bottles
    k.fit(-1, 2.0, 31.3, 32.75, LOW, LOW+.42, CREAM)
    for i in range(3):
        k.front(-1, 2.0, 31.31+.477*i, 31.787+.477*i, LOW+.05, LOW+.40, grip=INK)
    k.b(-2.48, -1.97, 31.28, 32.77, LOW+.42, LOW+.47, "leather", .018)
    k.panels(-1, [31.1, 31.7, 32.3, 32.9, 33.3], [(LOW+.52, -.85), (-.68, .05)], rows=2)
    k.on(-1, 31.1, 33.3, -.83, -.70, INSET, .03, GREEN)
    for i in range(5):
        s = 31.4+.3*i
        x = -(wx(s, -.76)-.03)
        k.put(I.peg(), x, s, -.765, 90)
    k.put(I.coat(pal("#D9D3C4", .9), .72), -(wx(31.7, -.76)-.032), 31.70, -.775, 90)
    k.put(I.strap_coil(ORANGE), -(wx(32.6, -.76)-.03), 32.75, -.80, 90)
    k.put(I.helmet(ORANGE), -2.2, 31.55, LOW+.47, 75)
    k.put(I.boots(), -1.78, 32.45, LOW, 85)
    for i in range(2):
        s = 32.95+.21*i
        k.put(I.bottle(.085, .95, (GREEN, WHITE)[i]), -2.22, s, LOW+.02)
        for z in (LOW+.30, LOW+.70):
            k.put(I.bracket(.085, wx(s, z)-2.22, YELLOW), -2.22, s, z, 90)
    k.solid(-2.5, -2.1, 32.82, 33.3, LOW, LOW+1.0)
    k.tube([(-2.22, 32.91, LOW+1.0), (-2.22, 32.86, LOW+1.0), (-2.22, 32.86, -.3), (-1.2, 33.27, -.2), (-.78, 33.27, -.17), (-.78, 33.36, -.17)], .016, COPPER, 8, .05)
    k.put(pipes.collar(.016), -.78, 33.35, -.17)
    k.wall_panels(31.0, True, [(-2.2, -1.2), (-1.2, -.45)], [(LOW+.15, -1.15), (-1.15, -.1)])
    k.wall_panels(33.4, False, [(-2.0, -.75), (.75, 2.0)], [(LOW+.15, -1.15), (-1.15, -.1)])
    k.put(I.card("hatch_checks"), 1.35, 33.33, -.65)
    k.put(I.gauge(.09), 1.2, 33.33, -1.0)
    k.put(I.gauge(.06), 1.42, 33.33, -1.0)
    k.on(-1, s0, s1, LOW+.02, LOW+.12, INSET-.004, .02, DARK, bev=.006)
