"""Tern upper deck: suit room, sick bay, washroom, galley, bunks, lobby and the steps to the cockpit."""
import math
import numpy as np
from shipkit import Mesh, borrow, pipes, prims as P, rooms, rot, soft, things
from shipkit.mats import BLACK, BRASS, DARK, GREEN, GREY, ORANGE, RED, STEEL, WHITE, YELLOW, pal
from .dims import (CAB, CAB_DOOR_S, CAB_STEPS, DOOR_H, DOOR_W, HULL, STAIR, STAIR_HOLE, UP, UP_TOP, UPPER,
                   UPPER_DOOR_X, WINDOWS, WINDOWS_PORT, Y)
from . import inside_parts as I
from .inside_parts import BLUE, CHROME, COPPER, CREAM, INK, INSET, NAVY, PANEL, PAPER, PAPER2, PORCELAIN, SAGE, WORKTOP, front, label, tone, wx

Z = UP
# lobby ceiling: flat, then up over the cockpit steps
SLOPE = [(29.35, UP_TOP), (30.65, 3.21), (CAB_DOOR_S, 3.25)]
PASS = [(-2.03, UPPER_DOOR_X-DOOR_W/2-.1)]               # piece of cross wall on the port side of the doors
INB = UPPER_DOOR_X+DOOR_W/2+.1                           # and where it starts again to starboard


# The notice board: which sheet, how far its corner is from the top left of the cork in millimetres, how crooked, how held.
BOARD = [
    ("fees", 25, 25, 1, dict(hold="four", curl=.010, pins=0)),
    ("crew_list", 285, 30, -1, dict(hold="two", curl=.014, pins=1)),
    ("film_night", 515, 25, .6, dict(hold="four", curl=.012, pins=2)),
    ("wanted", 760, 30, -1.2, dict(hold="two", curl=.016, pins=0, lean=-1)),
    ("weather", 990, 35, 2, dict(hold="one", curl=.012, pins=3)),
    ("rota", 30, 250, -2, dict(hold="tape", curl=.010)),
    ("prices", 300, 350, 1.5, dict(hold="one", curl=.015, pins=4, lean=-1)),
    ("routes", 520, 395, -.6, dict(hold="four", curl=.010, pins=1)),
    ("lost_mug", 1005, 270, 3, dict(hold="one", curl=.016, pins=0)),
    ("lee_wash", 990, 520, -1, dict(hold="two", curl=.012, pins=3)),
    ("mail", 60, 530, 2.5, dict(hold="one", curl=.008, pins=2)),
    ("found_boot", 812, 430, 1.5, dict(hold="one", curl=.014, pins=2)),
    ("tea_note", 345, 640, -3, dict(hold="one", curl=.012, pins=1)),
]


TAP = {"steel_satin": pal("#8F9190", .32, .9), "steel_clean": CHROME}       # one steel for a whole sink or tap
JARS = [("TEA", "#4A3020"), ("COFFEE", "#2C1A12"), ("SUGAR", "#D8CDB8"), ("OATS", "#C3A26C"), ("BEANS", "#8A3F24")]


def slope_z(s):
    return float(np.interp(s, [a for a, _ in SLOPE], [b for _, b in SLOPE]))


def shell(k):
    ship = k.ship
    for n, (name, text, s0, s1) in enumerate(UPPER):
        wins = [w for w in WINDOWS+WINDOWS_PORT if s0 < (w[0]+w[1])/2 < s1]
        lobby = name == "lobby"
        k.room(name, text, s0, s1, UP, UP_TOP, 1, holes=wins, floor_hole=STAIR_HOLE if lobby else None,
               flat_to=SLOPE[0][0] if lobby else None)
        for w in wins:
            k.window(w)
        # wall panels between and under the windows
        skip = [(1 if w[2] < .5 else -1, w[0]-.06, w[1]+.06, 1.24, 1.98) for w in wins]
        edges = sorted({round(e, 3) for w in wins for e in (w[0]-.06, w[1]+.06)} | {s0+.05, s1-.05})
        cuts = [edges[0]]
        for a, b in zip(edges, edges[1:]):
            m = max(1, round((b-a)/.95))
            cuts += [a+(b-a)*i/m for i in range(1, m+1)]
        for side in (1, -1):
            k.panels(side, cuts, [(.37, .78), (.78, 1.24), (1.24, 1.98), (1.98, 2.46)], skip=skip)
            k.on(side, s0+.05, s1-.05, .26, .36, INSET-.004, .022, DARK, bev=.006)
        # ceiling frames
        for s in np.linspace(s0, SLOPE[0][0] if lobby else s1, 2+int((s1-s0)/1.5)):
            k.b(-1.66, 1.66, (s-.05 if s0 < s < s1 else s0+.04 if s == s0 else s1-.10), (s+.05 if s0 < s < s1 else s0+.10 if s == s0 else s1-.04), UP_TOP-.045 if s0 < s < s1 else UP_TOP-.06, UP_TOP+.01, CREAM if s0 < s < s1 else GREY, .012)
        for x in (-1.25, 0, 1.25):
            end = SLOPE[0][0] if lobby else s1
            k.b(x-.012, x+.012, s0+.05, end-.05, UP_TOP-.012, UP_TOP+.01, GREY, 0)
        # cable duct along the port shoulder and a warm air pipe to starboard, through every room
        # In the lobby the ceiling starts to climb, so there they turn up through it
        up = lambda x, z, d: [(x, s0, z)]+([(x, 29.12+d, z), (x, 29.12+d, UP_TOP+.01)] if lobby else [(x, s1, z)])
        k.tube(up(1.60, 2.44, 0), .062, pal("#A5A29A", .5), 14, .09)
        for s in np.linspace(s0+.35, (SLOPE[0][0] if lobby else s1)-.35, 2):
            k.ins.join(P.cyl(.074, .05, DARK, 14).turned("x", 90).at(1.60, Y(s)+.025, 2.44))
        k.tube(up(-1.62, 2.45, 0), .035, RED, 10, .06)
        k.tube(up(-1.54, 2.49, .03), .022, COPPER, 8, .035)
        if lobby:
            for x, d, r in ((1.60, 0, .062), (-1.62, 0, .035), (-1.54, .03, .022)):
                k.put(pipes.collar(r).turned("x", 90), x, 29.12+d, UP_TOP)
        # hand rail down the passage
        a, b = (s0+.2, 27.6) if lobby else (s0+.2, s1-.2)
        x = -wx((a+b)/2, 1.17)+.085
        k.tube([(x-.085, a-.03, 1.17), (x, a-.03, 1.17), (x, b+.03, 1.17), (x-.085, b+.03, 1.17)], .019, GREEN, 12, .05)
        for s in np.linspace(a+.12, b-.12, max(2, round((b-a)/1.0))):
            k.b(x-.09, x, s-.02, s+.02, 1.155, 1.185, STEEL, .004)
        # nothing overhead for a jumping player to go through
        end = SLOPE[0][0] if lobby else s1
        rooms.sheet(ship, (-1.8, Y(s0)), (1.8, Y(end)), UP_TOP+.05, .1, "wall")

    names = [r[0] for r in UPPER]
    rooms.partition(ship, HULL, UPPER[0][2], UP, UP_TOP)
    for i in range(1, len(UPPER)):
        s = UPPER[i][2]
        rooms.partition(ship, HULL, s, UP, UP_TOP, [dict(name="door_"+names[i-1], x=UPPER_DOOR_X, w=DOOR_W, h=DOOR_H,
                        joins=(names[i-1], names[i]), stripe=GREEN)])
        for f in (False, True):
            y = s+(.05 if f else -.05)
            turn = 180 if f else 0
            k.put(label(.3, .075, GREEN, WHITE, text=UPPER[i-1 if f else i][1]), UPPER_DOOR_X, y+(.045 if f else -.045), UP+DOOR_H+.052, turn)
            k.put(I.panel_box(.09, .15, .025, CREAM, ("lightgreen",), 1), INB+.09, y, 1.4, turn)


def lobby_front(k):
    """Sloping ceiling, cockpit steps, door wall."""
    ship, ins = k.ship, k.ins
    m, wall = Mesh(), Mesh()
    ss = [29.35, 29.7, 30.0, 30.3, 30.65, 31.0, CAB_DOOR_S]
    for a, b in zip(ss, ss[1:]):
        za, zb = slope_z(a), slope_z(b)
        wa, wb = wx(a, za, INSET-.03), wx(b, zb, INSET-.03)
        m.add([(-wa, Y(a), za), (wa, Y(a), za), (wb, Y(b), zb), (-wb, Y(b), zb)], [(3, 2, 1, 0)], "lining")
        n = 5
        pa = [(wx(a, z), Y(a), z) for z in np.linspace(UP_TOP-.01, za+.005, n)]
        pb = [(wx(b, z), Y(b), z) for z in np.linspace(UP_TOP-.01, zb+.005, n)]
        f = [(i+1, n+i+1, n+i, i) for i in range(n-1)]
        side = Mesh().add(pa+pb, f, "lining", smooth=True)
        wall.join(side).join(side.mirrored())
    ins.join(m).join(wall)
    for s in (30.0, 30.65):                               # frames under the slope
        z, w = slope_z(s), wx(s, slope_z(s), INSET-.02)
        k.b(-w, w, s-.04, s+.04, z-.045, z+.0, CREAM, .012)
    a, b = SLOPE[0], SLOPE[1]
    ang = math.degrees(math.atan2(b[1]-a[1], b[0]-a[0]))
    ship.solid((0, Y((a[0]+b[0])/2), (a[1]+b[1])/2+.09), (3.0, 1.5, .08), rot("x", ang))

    # wall with the cockpit door: two leaves, because the hull is narrow up there
    s = CAB_DOOR_S
    rooms.partition(ship, HULL, s, UP, CAB)
    rooms.partition(ship, HULL, s, CAB, 3.25, [dict(name="door_cockpit", x=0, w=DOOR_W, h=DOOR_H, joins=("lobby", "cockpit"), leaf=False)])
    ins.join(P.box(DOOR_W+.02, .05, .03, STEEL, 0, (0, Y(s-.025), CAB-.015)))       # sill between the top step and the cockpit floor
    for side, n in ((-1, "door_cockpit"), (1, "door_cockpit_right")):
        leaf = ship.part(n, (side*DOOR_W/4, Y(s), CAB), where="inside")
        leaf.join(P.box(DOOR_W/2-.004, .05, DOOR_H-.01, "lining", .01, (0, 0, DOOR_H/2)))
        for f in (-1, 1):
            for z0, h in ((.12, .62), (.84, .28)):
                leaf.join(P.box(.33, .012, h, CREAM, .005, (0, f*.028, z0+h/2)))
            leaf.join(P.box(.44, .006, .07, GREEN, 0, (0, f*.027, .79)))
            leaf.join(P.window(.26, .5, STEEL, "glass", .02, .05, .03).turned("x", -90*f).at(0, f*.034, 1.5))
            leaf.join(P.box(.025, .045, .2, RED, .008, (-side*.18, f*.05, 1.0)))
        ship.moves(leaf, "door_cockpit", slide=side*(DOOR_W/2+.01), axis="x")
    ship.door("door_cockpit", (0, Y(s), CAB), (DOOR_W, DOOR_H), ("lobby", "cockpit"))
    ship.solid((0, Y(s), CAB+DOOR_H/2), (DOOR_W, .05, DOOR_H), door="door_cockpit")

    c = CAB_STEPS
    run, rise, n, w = c["s1"]-c["s0"], CAB-UP, c["n"], c["w"]
    for i in range(n):
        a, top = c["s0"]+run*i/n, UP+rise*(i+1)/n
        end = s-.05
        k.b(-w/2, w/2, a, a+run/n+.02 if i < n-1 else end, top-.04, top, "deck", .006)
        k.b(-w/2+.01, w/2-.01, a+.03, a+.05, top-rise/n, top-.03, GREY, 0)
        k.b(-w/2, w/2, a-.004, a+.03, top-.042, top+.002, YELLOW, .003)
        ship.solid((0, Y((a+end)/2), (UP+top)/2), (w, end-a, top-UP), kind="stair")
        k.b(-w/2+.12, w/2-.12, a+.012, a+.02, top-.1, top-.075, "lightwarm", 0)
    for side in (-1, 1):                                  # solid cheeks with a rail
        x = side*(w/2+.02)
        ol = [(Y(c["s0"])-.02, UP), (Y(s-.05), UP), (Y(s-.05), CAB+.05), (Y(c["s1"])-.25, CAB+.05), (Y(c["s0"])-.02, UP+.3)]
        ins.join(P.slab(ol, -.02, .02, CREAM).moved(np.array([[0, 0, 1, x], [1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 0, 1.0]])))
        k.tube([(x, c["s0"]+.04, UP+.2), (x, c["s0"]+.04, UP+1.0), (x, c["s1"]-.15, CAB+.92), (x, c["s1"]+.05, CAB+.92), (x, c["s1"]+.05, CAB)], .02, YELLOW, 8, .1)
        k.solid(x-.03, x+.03, c["s0"], c["s1"]+.1, UP, UP+1.15, "rail")
    # shelf either side of the door, over boxed-in lockers
    for side in (-1, 1):
        x0 = w/2+.06
        k.put(I.panel_box(.36, .3, .06, CREAM, ("lightgreen", "lightgreen", "lightamber"), 3, True), side*.86, s-.05, 2.1)
    k.put(label(.5, .1, GREEN, WHITE, text="Cockpit"), 0, s-.11, CAB+DOOR_H+.0-.0+.045)


def suits(k):
    s0, s1 = 11.1, 13.1
    k.strips((-.75, .75), (12.1,), UP_TOP)
    k.lamp("suits", 0, 12.1, 2.35, energy=.9)
    k.alarm_light(0, 12.9, UP_TOP, along="x")
    # open rack on the aft wall: two suits between white dividers
    back = s0+.05
    k.b(-.62, 1.62, back, back+.05, Z+.1, 2.36, PANEL, .01)
    k.bs(-.62, 1.62, back, back+.62, Z, Z+.12, "darkmetal", .01)
    k.b(-.62, 1.62, back, back+.5, 2.33, 2.42, CREAM, .01)
    for x in (-.62, .5, 1.62):
        k.b(x-.02, x+.02, back, back+.5, Z+.12, 2.34, CREAM, .01)
    k.solid(-.64, 1.64, back, back+.52, Z+.12, 2.4)
    for x, c in ((-.06, ORANGE), (1.06, GREEN)):
        k.put(I.suit(c), x, back+.42, Z+.12, 180)          # the pack just clears the rail behind it
        k.rod((x-.54, back+.13, 1.72), (x+.54, back+.13, 1.72), .014, STEEL)
        k.put(label(.3, .07, WHITE, text="Check seals"), x, back+.5, 2.375, 180)
        k.b(x-.35, x+.35, back+.05, back+.075, 2.27, 2.29, "lightwarm", 0)
        for dx in (-.46, .46):
            k.put(I.towel(.12, .3, "canvas", 4), x+dx, back+.08, 1.715, 180)
    k.term("suits", .5, back+.55, 1.3, "suit", (0, 1, 0))
    # starboard: air bottles strapped to the wall over a bench
    k.fit(1, 1.95, 11.95, 13.02, Z, Z+.46, CREAM)
    for a in (11.96, 12.49):
        k.front(1, 1.95, a, a+.53, Z+.06, Z+.43)
    k.b(1.90, 2.47, 11.95, 13.03, Z+.46, Z+.52, "leather", .02)
    k.on(1, 11.97, 13.0, 1.02, 1.06, INSET, .34, STEEL)
    for i in range(4):
        s = 12.08+.27*i
        k.put(I.bottle(.085, .62, (GREEN, WHITE, GREEN, ORANGE)[i]), 2.27, s, 1.05)
        for z in (1.18, 1.43):
            k.put(I.bracket(.085, wx(s, z)-2.27, YELLOW), 2.27, s, z, -90)
    k.put(I.boots(), 1.86, 11.81, Z, -88)                  # between the suit rack and the drawers
    k.put(I.helmet(pal("#D9A23A", .4)), 2.1, 12.8, Z+.52, -60)
    # port: slim gear lockers
    k.fit(-1, 2.12, 11.2, 12.1, Z, 1.02, CREAM)
    for a in (11.21, 11.65):
        k.front(-1, 2.12, a, a+.44, Z+.08, .99, handle="right")
    k.b(-2.55, -2.08, 11.18, 12.12, 1.02, 1.05, WORKTOP, .008)
    k.put(I.toolbox(ORANGE), -2.3, 11.6, 1.05, 90)
    k.put(I.helmet(WHITE), -2.28, 11.95, 1.05, 80)
    # forward wall
    k.wall_panels(13.1, False, [(INB+.2, .75), (.75, 1.7)], [(.35, 1.0), (1.0, 1.7), (1.7, 2.4)])
    k.put(P.window(.56, .9, STEEL, "glassclear", .02, .05, .03).turned("x", 90).join(P.box(.5, .006, .84, pal("#8F9698", .08, 1), 0)), .15, 13.03, 1.55)
    k.put(I.clipboard("preflight"), .95, 13.035, 1.55)
    k.put(I.card("suit_drill"), 1.25, 13.035, 1.55)
    k.put(I.stool(.46), -.1, 12.65, Z)
    k.solid(-.25, .05, 12.5, 12.8, Z, Z+.46)
    k.wall_panels(11.1, True, PASS+[(-1.6, -.66)], [(1.05, 1.7), (1.7, 2.4)])
    k.put(I.vent(.5, .24), -1.15, 11.17, 2.05, 180)
    k.put(I.strap_coil(ORANGE), -1.35, 11.165, 1.62, 180)
    k.put(I.strap_coil(YELLOW), -.95, 11.165, 1.62, 180)


PIPING = pal("#4E2A1B", .5)


def sickbay(k):
    k.strips((-.75, .75), (14.65,), UP_TOP, 1.2)
    k.lamp("sickbay", .2, 14.65, 2.3, energy=1.1)
    k.alarm_light(0, 13.3, UP_TOP)
    # bed against the starboard wall, head forward
    a, b = 13.75, 15.75
    k.b(1.3, 2.15, a, b, .70, .80, CREAM, .02)
    k.b(1.4, 2.05, a+.3, b-.3, Z+.05, .70, GREY, .02)
    k.b(1.35, 2.1, a+.2, b-.2, Z, Z+.06, DARK, .01)
    k.solid(1.3, 2.2, a, b, Z, .92)
    k.put(soft.bedding(.76, 1.88, "woolsage", .11, .012, 2, .44, puff=.11), 1.735, (a+b)/2, .80)
    for s in (14.4, 14.95):
        k.put(soft.grab(.38, .30, .012, bend=.06).join(P.box(.44, .02, .03, STEEL, .004, (0, .010, .012))), 1.283, s+.2, .765, 90)
    for s in (a+.45, b-.45):
        k.b(1.30, 1.335, s-.03, s+.03, .55, .72, ORANGE, .005)
    # ledge behind the bed
    k.fit(1, 2.2, a, b, Z, 1.18, CREAM)
    k.b(2.17, 2.52, a, b, 1.18, 1.21, WORKTOP, .008)
    for i in range(3):
        k.put(I.bottle(.03, .13, (WHITE, ORANGE, SAGE)[i]), 2.33, 14.35+.09*i, 1.21)
    k.put(I.books(5, 7), 2.33, 14.79, 1.21, -90)
    k.put(I.mug(WHITE), 2.3, 15.0, 1.21)
    # monitor on an arm over the bed head, on the forward wall
    k.tube([(1.75, 16.155, 1.9), (1.75, 15.95, 1.9), (1.535, 15.79, 1.82), (1.525, 15.77, 1.82)], .02, STEEL, 8, .03)
    k.put(P.cyl(.05, .010, STEEL, 16).turned("x", 90), 1.75, 16.15, 1.9)
    scr = P.box(.62, .05, .4, DARK, .012).join(P.box(.57, .004, .35, BLACK, 0, (0, -.027, 0)))
    for i, (c, z) in enumerate((("lightgreen", .1), ("lightamber", 0), ("light", -.1))):
        pts = [(-.24+.034*j, -.031, z+(.0 if (j+i) % 4 else .055)-(.03 if (j+i) % 4 == 1 else 0)) for j in range(11)]
        scr.join(P.tube(pts, .003, c, 5))
        scr.join(P.box(.06, .003, .03, c, 0, (.21, -.03, z)))
    k.put(scr.turned("x", -8), 1.52, 15.76, 1.82, -14)
    k.term("bed", 1.3, 14.8, .9, "bed", (-1, 0, 0))
    # drip stand and lamp
    k.put(P.lathe([(.16, 0), (.16, .02), (.02, .04)], STEEL, 16, True), 1.05, 15.85, Z)
    k.rod((1.05, 15.85, Z), (1.05, 15.85, 2.2), .012, CHROME)
    k.rod((.95, 15.85, 2.2), (1.15, 15.85, 2.2), .008, CHROME)
    k.put(P.box(.1, .03, .18, pal("#C9D3CE", .15), .012), .96, 15.85, 2.08)
    k.rod((.96, 15.85, 2.16), (.96, 15.85, 2.2), .004, CHROME)
    k.tube([(.96, 15.85, 2.0), (.98, 15.8, 1.4), (1.40, 15.5, .90)], .005, pal("#C9D3CE", .3), 5, .2)
    k.tube([(1.45, 14.3, UP_TOP), (1.45, 14.3, 2.35), (1.37, 14.80, 2.28), (1.4, 14.92, 2.16)], .018, GREY, 8, .08)
    k.put(P.lathe([(.13, 0), (.14, .03), (.06, .08), (0, .08)], CREAM, 20).join(P.cyl(.12, .006, "light", 20).at(z=-.0)), 1.4, 14.92, 2.1)
    # tall cupboards on the aft wall, worktop with drawers on the forward wall
    k.bs(-.3, 1.0, 13.15, 13.55, Z, 2.4, CREAM, .01)
    for i, x in enumerate((-.3, .133, .566)):
        k.frontx(13.55, x, x+.433, 1.42, 2.36, True, handle="bottom")
        k.frontx(13.55, x, x+.433, Z+.08, 1.38, True, handle="top", vent=i == 1)
    cross = P.box(.2, .008, .06, GREEN, 0).join(P.box(.06, .012, .2, GREEN, 0))
    k.put(P.box(.3, .006, .3, WHITE, .004).join(cross.at(0, -.006, 0)), .35, 13.578, 1.9, 180)
    k.bs(-.45, .82, 15.7, 16.15, Z, 1.12, CREAM, .01)
    k.b(-.47, .84, 15.66, 16.15, 1.12, 1.155, WORKTOP, .008)
    for i in range(3):
        for j in range(3):
            k.frontx(15.7, -.45+.423*i, -.027+.423*i, Z+.08+.262*j, Z+.342+.262*j)
    k.b(-.45, .82, 15.9, 16.15, 1.86, 2.36, CREAM, .01)
    for i in range(3):
        k.frontx(15.9, -.45+.423*i, -.027+.423*i, 1.87, 2.35, handle="bottom", mat=pal("#1E2326", .1) if i == 1 else None)
    k.b(-.4, .77, 15.93, 15.96, 1.845, 1.86, "light", 0)
    k.term("medical", .2, 15.7, 1.2, "medical", (0, -1, 0))
    k.put(P.box(.34, .22, .16, GREEN, .02, (0, 0, .08)).join(P.box(.1, .004, .03, WHITE, 0, (0, -.112, .09))).join(P.box(.03, .004, .1, WHITE, 0, (0, -.113, .09))).join(P.handle(.12, BLACK, .01, .04).at(0, 0, .16)), -.2, 15.9, 1.155)
    k.put(I.pot(.07, .06), .2, 15.92, 1.155, 30)
    for i in range(4):
        k.put(I.bottle(.028+.004*(i % 2), .14+.02*(i % 3), (ORANGE, WHITE, SAGE, PAPER2)[i]), .42+.085*i, 15.98, 1.155)
    k.put(I.stool(.5), .55, 15.2, Z)
    k.solid(.4, .7, 15.05, 15.35, Z, Z+.5)
    # port wall: folded stretcher, a chart and a slim cupboard
    k.hug(I.paper("sick_chart", hold="tape", curl=.006), -1, 14.61, 1.62)
    k.fit(-1, 2.16, 15.2, 16.1, Z, 1.0, CREAM)
    k.b(-2.55, -2.13, 15.18, 16.12, 1.0, 1.03, WORKTOP, .006)
    for i in range(2):
        k.front(-1, 2.16, 15.21+.44*i, 15.65+.44*i, Z+.08, .98, handle="left" if i else "right", mat=SAGE if i else None)
    for i in range(3):
        c = (WHITE, ORANGE, WHITE)[i]
        k.put(P.box(.12, .16, .075, c, .005, (0, 0, .0375)).join(P.box(.126, .166, .022, things.shade(c, .82), .004, (0, 0, .084))).join(P.box(.004, .05, .024, CHROME, 0, (.064, 0, .076))), -2.33, 15.45+.2*i, 1.03, 4*i)
    k.on(-1, 14.45, 14.95, .5, 1.05, INSET+.015, .09, ORANGE)
    k.put(label(.2, .1, text="First aid"), -wx(15.7, 1.6)+.02, 15.85, 1.6, 90)
    k.wall_panels(16.2, False, PASS+[(INB+.2, -.47)], [(.35, 1.0), (1.0, 1.7), (1.7, 2.4)])
    k.wall_panels(13.1, True, PASS+[(INB+.2, -.32)], [(.35, 1.0), (1.0, 1.7), (1.7, 2.4)])


def washroom(k):
    s0, s1, xw = 16.25, 18.15, -.52
    k.strips((-1.15,), (17.2,), UP_TOP)
    k.lamp("washpassage", -1.2, 17.2, 2.3, energy=.5, reach=3)
    k.strips((.9,), (17.2,), UP_TOP)
    k.lamp("washroom", .9, 17.2, 2.25, energy=.6, reach=3)
    # wall between passage and cubicle, with a door that slides forward
    d0, d1, top = 16.35, 17.2, Z+2.0
    for a, b, z0, z1 in ((s0, d0-.02, Z, UP_TOP), (d1+.02, s1, Z, UP_TOP), (d0-.02, d1+.02, top+.02, UP_TOP)):
        k.b(xw-.04, xw+.04, a, b, z0, z1, "lining", 0)
        k.solid(xw-.04, xw+.04, a, b, z0, z1, "wall")
    k.put(P.door_frame(d1-d0, 2.0, .13, GREY, .08), xw, (d0+d1)/2, Z, 90)
    leaf = k.ship.part("door_cubicle", (xw, Y((d0+d1)/2), Z), where="inside")
    leaf.join(P.door_leaf(d1-d0-.01, 1.99, stripe=GREEN, thick=.045, port=False).turned("z", 90))
    k.ship.moves(leaf, "door_cubicle", slide=d1-d0+.02, axis="y")
    k.ship.door("door_cubicle", (xw, Y((d0+d1)/2), Z), (d1-d0, 2.0), ("washroom", "washroom"))
    k.solid(xw-.03, xw+.03, d0, d1, Z, top, "wall", door="door_cubicle")
    for z0, z1 in ((.35, 1.0), (1.0, 1.7), (1.7, 2.4)):
        k.b(xw-.054, xw, d1+.1, s1-.02, z0+.01, z1-.01, CREAM, .01)
    k.put(I.towel(.4, .55, "canvas", 5), xw-.054, 17.72, 1.62, -90)
    k.put(label(.16, .08, GREEN, WHITE, text="Shower"), xw-.055, 17.4, 1.95, -90)
    # shower in the forward corner behind a curtain
    k.b(-.45, .55, 17.35, s1, Z, Z+.09, PORCELAIN, .02)
    k.solid(-.45, .55, 17.35, s1, Z, Z+.09)
    k.put(P.cyl(.05, .006, STEEL, 14), .05, 17.72, Z+.09)
    k.b(-.47, -.455, 17.3, s1+.01, Z+.1, 2.4, pal("#B9C4C0", .3), 0)
    k.b(-.47, .58, s1-.02, s1+.01, Z+.1, 2.4, pal("#B9C4C0", .3), 0)
    k.b(.55, .59, 17.36, s1, Z, 2.35, PANEL, .008)
    k.solid(.55, .59, 17.36, s1, Z, 2.35)
    k.rod((-.05, s1-.05, 1.35), (.15, s1-.05, 1.35), .016, CHROME)            # the mixer: both taps feed the riser
    k.b(.03, .07, s1-.06, s1-.01, 1.335, 1.365, CHROME, .004)
    k.tube([(.05, s1-.05, 1.35), (.05, s1-.05, 2.22), (.05, s1-.3, 2.22), (.05, s1-.3, 2.18)], .012, CHROME, 8, .03)
    k.put(P.lathe([(.07, 0), (.075, .02), (.015, .045)], CHROME, 18, True), .05, s1-.3, 2.15)
    k.put(I.valve(.035, CHROME), -.05, s1-.02, 1.35)
    k.put(I.valve(.035, RED), .15, s1-.02, 1.35)
    k.rod((-.46, 17.37, 2.28), (.56, 17.37, 2.28), .011, CHROME)
    for x, t in ((-.455, 90), (.55, -90)):
        k.put(P.cyl(.026, .008, CHROME, 16, bevel=.002).turned("x", 90), x, 17.37, 2.28, t)
    k.put(soft.curtain(.26, 2.0, 7, pal("#C96F3A", .8), .027, 9, .011), .41, 17.37, 2.28)
    # basin and mirror cupboard on the aft wall
    k.bs(.35, 1.1, s0, s0+.42, Z+.1, 1.05, CREAM, .01)
    for x in (.35, .725):
        k.frontx(s0+.42, x, x+.375, Z+.16, 1.0, True)
    k.b(.32, 1.13, s0, s0+.46, 1.05, 1.09, PORCELAIN, .012)
    k.put(P.lathe([(.055, 0), (.075, .003), (.120, .028), (.148, .066), (.153, .084), (.150, .088), (.145, .086), (.138, .068), (.108, .034), (.060, .017), (.022, .014)], PORCELAIN, 30, True)
          .join(P.lathe([(.022, .014), (.020, .0165), (.014, .0165), (.012, .012), (0, .012)], [CHROME]*3+[DARK], 16)), .7, s0+.27, 1.09)
    k.put(borrow.prop("tap", swap=TAP, scale=.72), .7, s0+.075, 1.09, 180)
    k.put(I.mug(ORANGE, False), 1.0, s0+.12, 1.09)
    for a, c in ((-14, RED), (11, BLUE)):                 # toothbrushes in it
        k.put(P.rod((0, 0, 0), (0, 0, .15), .0035, c, 6).join(P.box(.010, .012, .026, WHITE, .002, (0, -.006, .137))).turned("y", a), 1.0-.0008*a, s0+.12, 1.10)
    k.b(.35, 1.1, s0, s0+.12, 1.5, 2.15, CREAM, .01)
    for x in (.36, .73):
        k.b(x, x+.36, s0+.12, s0+.13, 1.51, 2.14, pal("#A8B0B2", .06, 1), .003)
    k.b(.37, 1.08, s0+.02, s0+.1, 2.15, 2.18, "light", 0)
    k.term("basin", .7, s0+.45, 1.1, "wash", (0, 1, 0))
    k.put(I.towel(.3, .5, I.TOWEL, 1), 1.45, s0+.0, 1.45, 180)
    # toilet by the hull wall, as far from the basin as a person is wide and a bit, or people get stuck between them
    k.fit(1, 2.12, 16.95, 17.95, Z, 1.15, CREAM)
    k.b(2.1, 2.5, 16.95, 17.95, 1.15, 1.18, WORKTOP, .006)
    wc = P.lathe([(.13, 0), (.14, .1), (.17, .28), (.2, .38), (.2, .41), (0, .41)], PORCELAIN, 24, True).moved(np.diag([1.25, 1, 1, 1.0]))
    wc.join(P.lathe([(.205, .41), (.205, .435), (.19, .445), (0, .447)], CREAM, 24).moved(np.diag([1.25, 1, 1, 1.0])))
    wc.join(P.lathe([(.206, .427), (.209, .430), (.206, .433)], DARK, 24).moved(np.diag([1.25, 1, 1, 1.0])))   # gap under the lid
    for y in (-.07, .07):
        wc.join(P.cyl(.014, .05, CHROME, 12).turned("x", 90).at(.235, y+.025, .437))
    k.put(wc, 1.88, 17.45, Z)
    k.put(P.lathe([(.0, .004), (.020, .004), (.022, 0), (.034, 0), (.036, -.006)][::-1], CHROME, 20).join(P.lathe([(0, 0), (0, 0)], CHROME, 6)).turned("x", 90), 2.118, 17.45, .92, -90)
    k.b(2.0, 2.14, 17.27, 17.63, Z, .72, PORCELAIN, .02)
    k.solid(1.63, 2.15, 17.25, 17.65, Z, .72)
    k.tube([(2.13, 17.05, 1.0), (1.85, 17.05, 1.0), (1.85, 17.05, .80), (2.13, 17.05, .80)], .013, CHROME, 8, .05)
    k.put(I.plant(.055, 8), 2.3, 17.8, 1.18)
    k.put(I.books(4, 3), 2.3, 17.15, 1.18, -90)
    for i in range(3):
        k.put(I.paper_roll().turned("y", 90), 1.45, 18.06, Z+.066+.1*i)
    k.put(P.lathe([(.075, 0), (.075, .010), (.06, .014), (.009, .015)], STEEL, 20, True).join(P.cyl(.008, .44, CHROME, 10)).join(P.lathe([(.008, .435), (.014, .441), (.015, .448), (.010, .456), (0, .458)], CHROME, 12)), 1.45, 18.06, Z)
    k.put(I.paper_roll(), 1.70, 16.32, .9045, 180)
    k.put(P.tube([(-.075, -.0, .0), (.075, -.0, 0), (.075, .072, 0)], .006, CHROME, 8, .02).join(P.cyl(.02, .005, CHROME, 12).turned("x", 90).at(.075, .072, 0)), 1.70, 16.32, .92, 180)
    # port wall of the passage: laundry and stores nets
    k.fit(-1, 2.15, 17.35, 18.1, Z, 1.0, CREAM)
    k.front(-1, 2.15, 17.36, 17.73, Z+.08, .97, handle="right")
    k.front(-1, 2.15, 17.73, 18.09, Z+.08, .97, handle="left", vent=True)
    k.b(-2.55, -2.12, 17.33, 18.12, 1.0, 1.03, WORKTOP, .006)
    k.wall_panels(16.2, True, PASS, [(.35, 1.0), (1.0, 1.7), (1.7, 2.4)])


def galley(k):
    s0, s1 = 18.25, 21.15
    k.strips((-.75, .75), (19.0, 20.4), UP_TOP, .8)
    k.lamp("galley", .15, 19.6, 2.25, energy=.8, reach=5)         # over the table
    k.alarm_light(0, 19.7, UP_TOP)
    # kitchen along the starboard wall
    X = 1.80
    w = (s1-s0)/5
    c = s0+w*3.75                                         # the sink hangs in a hole in the worktop
    for a, b, z in ((s0, c-.25, 1.12), (c-.25, c+.25, .94), (c+.25, s1, 1.12)):
        k.fit(1, X, a, b, Z+.08, z, CREAM, solid=False)
    k.b(X, X+.02, c-.25, c+.25, .93, 1.12, CREAM, 0)
    k.solid(X, max(wx(19.7, .35), wx(19.7, 1.12)), s0, s1, Z+.08, 1.12)
    k.fit(1, X+.06, s0, s1, Z, Z+.09, DARK, solid=False)
    for x0, x1, a, b in ((X-.035, 1.92, s0, s1), (2.28, 2.53, s0, s1), (1.92, 2.28, s0, c-.25), (1.92, 2.28, c+.25, s1)):
        k.b(x0, x1, a, b, 1.12, 1.155, WORKTOP, 0)
    k.b(X-.037, X-.03, s0, s1, 1.127, 1.148, STEEL, 0)
    for i in range(5):
        a = s0+w*i
        if i == 2:                                        # oven
            k.front(1, X, a, a+w, Z+.12, 1.10, mat=pal("#3B3D3F", .3, .5), handle="top", grip=STEEL)
            k.b(X-.032, X-.02, a+.08, a+w-.08, .55, .86, pal("#101315", .08), .003)
            for j in range(4):
                k.put(P.cyl(.016, .025, CREAM, 10).turned("x", 90), X-.022, a+.16+.09*j, .935, -90)
        elif i == 1:
            for j in range(3):
                k.front(1, X, a, a+w, Z+.12+.243*j, Z+.363+.243*j, grip=INK)
        else:
            k.front(1, X, a, a+w, Z+.12, 1.10, grip=INK)
    k.put(I.towel(.3, .42, I.TOWEL, 2), X-.03, s0+w*3.5, 1.0, -90)
    k.on(1, s0, s1, 1.155, 1.27, INSET, .014, pal("#C4C8C4", .3), bev=.004)
    hob = s0+w*2.5
    k.put(borrow.prop("hob", .52, .46), 2.08, hob, 1.155, -90)
    k.tube([(X-.012, hob-.30, 1.150), (X-.012, hob-.30, 1.205), (X-.012, hob+.30, 1.205), (X-.012, hob+.30, 1.150)], .006, CHROME, 8, .03)   # keeps pans on in rough air
    k.put(borrow.prop("kettle"), 2.185, hob+.155, 1.163, 215)
    k.put(I.pot(.085, .09), 1.985, hob-.155, 1.163, -65)
    k.put(borrow.prop("sink", swap=TAP), 2.10, c, 1.155, -90)
    k.put(borrow.prop("tap", swap=TAP), 2.36, c, 1.155, -90)
    k.put(I.plant(.08, 3), 2.05, s1-.2, 1.155)
    k.put(I.mug(), 1.95, s0+.95, 1.155, 60)
    k.put(I.mug(WHITE), 2.05, c-.38, 1.155, 100)
    xw = wx(s0+.34, 1.21)-.014                             # storage jars behind a rail
    for i, (text, fill) in enumerate(JARS):
        k.put(I.jar(text, fill), xw-.075, s0+.10+.118*i, 1.155, -90+(3, -5, 2, 7, -3)[i])
    k.put(things.rack_rail(.66, .062, .150), xw, s0+.336, 1.155, -90)
    k.put(P.slab(P.rounded(.34, .21, .03), 0, .02, "wood", side="wood").turned("x", 78), 2.36, hob-.47, 1.262, -90)
    # mug rail between the windows
    xr = wx(19.7, 1.72)-.05
    k.put(soft.rail(.70, .006, .05), xr, 19.7, 1.74, -90)
    for i, m in enumerate((YELLOW, GREY, WHITE, I.MUG, I.MUG)):
        q = 19.47+.115*i
        k.put(P.tube([(0, .008, .002), (0, 0, .0095), (0, -.009, 0), (0, -.004, -.018), (0, .002, -.030), (0, -.010, -.038), (0, -.018, -.028)], .002, CHROME, 5, .006), xr, q, 1.74, -90)
        k.put(I.mug(m, False).at(-.0595, 0, -.05).turned("y", -90-(6, 11, 4, 9, 13)[i]).turned("z", (8, -5, 11, 3, -9)[i]).at(0, -.010, -.037), xr, q, 1.74, -90)
    # cupboards over the windows, following the roof
    k.fit(1, 1.68, s0, s1, 2.03, 2.38, CREAM, solid=False)
    for i in range(5):
        k.front(1, 1.68, s0+w*i, s0+w*(i+1), 2.035, 2.375, handle="bottom", mat=pal("#1E2326", .1) if i in (1, 3) else None)
    k.b(1.72, 1.76, s0+.05, s1-.05, 2.018, 2.03, "light", 0)
    k.lamp("kitchen", 1.55, 19.7, 1.92, energy=.4, reach=1.8)
    k.term("kitchen", X, 19.7, 1.15, "kitchen", (-1, 0, 0))
    # table and stools
    x0, x1, a, b = 0, .72, 19.05, 20.35
    top = P.slab(P.rounded(x1-x0, b-a, .07), 0, .035, "wood", side="wood")
    k.put(top, (x0+x1)/2, (a+b)/2, .965)
    k.put(P.lathe([(.24, 0), (.24, .015), (.06, .04), (.045, .06), (.045, .66), (.16, .715)], STEEL, 24, True), .36, 19.7, Z)
    k.solid(x0, x1, a, b, .9, 1.0)
    k.solid(.28, .44, 19.62, 19.78, Z, .95)
    for i, (x, s) in enumerate(((-.28, 19.37), (-.28, 20.03), (1.0, 19.37), (1.0, 20.03))):
        k.put(I.stool(.46), x, s, Z)
        k.solid(x-.15, x+.15, s-.15, s+.15, Z, Z+.46)
        f = 1 if x < .3 else -1
        k.ship.seat(f"seat_galley_{i+1}", (x, Y(s), Z+.5), (x, Y(s), Z+1.22), "passenger", (f, 0, 0))
    k.put(I.mug(), .2, 19.35, 1.0, 40)
    k.put(I.mug(WHITE), .55, 19.95, 1.0, 200)
    k.put(borrow.prop("bowl_of_fruit", step=24), .38, 19.75, 1.0, 25)
    k.put(P.slab(P.rounded(.2, .28, .016), 0, .009, DARK).join(P.box(.176, .236, .001, BLACK, 0, (0, .006, .0092))).join(P.cyl(.005, .001, STEEL, 10).at(0, -.127, .0088)), .52, 19.35, 1.0, 14)
    k.put(I.lying("letter"), .17, 20.05, 1.0, -20)
    k.put(I.lying("docket", lean=-1), .23, 20.10, 1.002, 10)
    # port: slim pantry with a fridge, low enough for the windows
    k.fit(-1, 2.12, s0+.05, s1-.05, Z, 1.06, CREAM)
    k.b(-2.55, -2.09, s0+.03, s1-.03, 1.06, 1.09, WORKTOP, .006)
    n = 5
    for i in range(n):
        a = s0+.06+(s1-s0-.12)*i/n
        k.front(-1, 2.12, a, a+(s1-s0-.12)/n, Z+.08, 1.03, handle="right" if i % 2 else "left", mat=GREEN if i == 2 else None, vent=i == 4)
    k.put(I.books(8, 5), -2.32, 19.45, 1.09, 90)
    k.put(I.toolbox(GREEN), -2.32, 20.95, 1.09, 90)
    k.put(I.plant(.06, 6), -2.32, 18.45, 1.09)
    k.put(borrow.prop("carton", (.3, .2, .22), "#B89468", "RICE", step=24), -2.33, 19.93, 1.09, 85)
    # cross walls
    k.wall_panels(18.2, True, PASS+[(INB+.2, .6), (.6, 1.6)], [(.35, 1.0), (1.0, 1.7), (1.7, 2.4)])
    k.wall_panels(21.2, False, PASS+[(INB+.2, .6), (.6, 1.6)], [(.35, 1.0), (1.0, 1.7), (1.7, 2.4)])
    k.put(P.box(.62, .02, .42, "wood", .006).join(I.paper("painting", hold="flat", shadow=False).at(0, -.010, 0)), .1, 21.12, 1.75)
    for name, x, z, tilt, how in (("broth", .80, 1.90, 3, dict(pins=0)), ("child_ship", 1.0, 1.885, -3, dict(hold="tape")),
                                  ("postcard", .815, 1.715, -2, dict(pins=3, curl=.005)), ("shopping", 1.0, 1.69, 4, dict(pins=2, lean=-1))):
        k.put(I.paper(name, **how).turned("y", tilt), x, 21.1353, z)
    k.b(-.46, -.24, 18.25, 18.285, .47, 1.15, I.PLATE, .004)  # backing plate
    k.put(P.extinguisher(), -.35, 18.365, .55, 180)
    k.put(I.card("galley_rules"), .1, 18.27, 1.75, 180)
    k.put(I.gauge(.12), .75, 18.265, 1.85, 180)


def bunks(k):
    s0, s1 = 21.25, 24.35
    k.strips((-.55, .55), (21.95, 23.5), UP_TOP, .7)
    k.lamp("bunks", 0, 22.7, 2.2, energy=.9)
    a, b = 22.30, s1
    for side in (1, -1):
        X = 1.66 if side > 0 else 1.72
        end = wx(23.3, .6)
        mid = (a+b)/2
        # end walls, lower base with drawers, upper deck
        for s in (a, b-.03):
            k.fit(side, X, s, s+.03, Z, 2.42, CREAM, solid=False)
        k.fit(side, X, a+.03, b-.03, Z, .41, CREAM, solid=False)
        k.fit(side, X, a+.03, b-.03, 1.25, 1.32, CREAM, solid=False)
        k.solid(side*X, side*2.55, a, b, Z, .58)
        k.solid(side*X, side*2.4, a, b, 1.25, 1.48)
        n = 3
        for i in range(n):
            q = a+.03+(b-a-.06)*i/n
            k.front(side, X, q, q+(b-a-.06)/n, Z+.02, .405, grip=INK)
        for z in (.39, 1.30):                             # lee boards
            k.b(side*(X-.012), side*(X+.018), a+.03, b-.03, z, z+.14, CREAM, .008)
        for lvl, z in ((0, .39), (1, 1.30)):               # 0.73 m over the lower mattress, 1.0 over the upper
            d = min(wx(23.3, z+.02), wx(23.3, z+.13))-.035
            x0 = X+.045
            bed = soft.bedding(d-x0, b-a-.13, (("woolblue", "woolsage"), ("woolrust", "woolblue"))[side > 0][lvl], .125, .03, 3+lvl+2*side, .42)
            k.ins.join((bed if side > 0 else bed.mirrored()).at(side*(x0+d)/2, Y((a+b)/2+.010), z+.004))
            # curtain outside the lee board, on a rail held by the end walls
            zr, h = ((1.215, .775), (2.30, .94))[lvl]
            foot = (lvl+(side > 0)) % 2                    # which end it is pushed to
            wd = (.36, .46)[foot]
            k.put(soft.rail(b-a, .009, .056), side*(X-.056), (a+b)/2, zr, -90*side)
            k.put(soft.curtain(wd, h, (5, 6)[foot], "canvas", .021, 11+lvl+2*side, .009), side*(X-.056), a+.07+wd/2 if foot else b-.07-wd/2, zr, 90)
            # reading lamp at the head, books on a shelf at the foot, handle to climb in by
            zl = z+.47
            k.put(I.read_lamp(), side*(wx(23.9, zl)-.004), 23.98, zl, -90*side)
            zs, dep = ((.92, .17), (1.72, .26))[lvl]
            xs, q = min(wx(22.6, zs-.10), wx(22.6, zs+.05)), a+.30
            k.put(soft.shelf(.46, dep), side*xs, q, zs, -90*side)
            k.put(I.books(6, 20+lvl+side, rack=False), side*(min(xs, wx(22.6, zs+.24))-.075), q+side*.19, zs, -90*side)
            k.put(P.handle(.28, soft.CHROME, .012, .15), side*(X+.003), a+.90, z+.14, 90)
            k.term(f"bunk_{'starboard' if side > 0 else 'port'}_{'upper' if lvl else 'lower'}", side*X, 23.3, z+.15, "bunk", (-side, 0, 0))
        # red rungs up the end wall, on a plate bolted through it
        xr = side*(X+.115)
        k.put(P.box(.225, .006, 1.42, STEEL, .002, (0, -.003, 0)), xr, a, 1.17)
        for i in range(5):
            z = .55+.3*i
            k.put(P.handle(.165, RED, .013, .075).turned("x", 90), xr, a-.006, z)
        for z in (.50, .85, 1.45, 1.84):
            for x in (-.098, .098):
                k.put(P.cyl(.007, .004, DARK, 6).turned("x", 90), xr+x, a-.006, z)
        # desk nook under the window
        Xd = 1.92 if side > 0 else 2.08
        k.fit(side, Xd, s0, a-.004, Z, 1.02, CREAM)
        k.b(side*(Xd-.03), side*2.54, s0, a-.006, 1.02, 1.055, "wood", .008)
        for i in range(2):
            q = s0+(a-.05-s0)*i/2
            k.front(side, Xd, q, q+(a-.05-s0)/2, Z+.08, 1.0, handle="right" if i else "left")
    k.put(I.plant(.06, 12), 2.25, 21.4, 1.055)
    k.put(I.mug(), 2.1, 21.7, 1.055, 130)
    k.put(I.books(7, 9), 2.3, 21.975, 1.055, -90)
    k.put(P.lathe([(.062, 0), (.064, .006), (.058, .014), (.014, .020), (.0055, .026), (.0055, .175)], DARK, 20, True)
          .join(P.lathe([(.084, .150), (.086, .150), (.056, .250), (.030, .262), (.028, .262), (.028, .255), (.052, .243), (.083, .151)], [RED]*4+[CREAM]*3, 22)).join(P.lathe([(0, .160), (.018, .166), (.026, .186), (.018, .208), (0, .214)], "lightwarm", 12))
          .join(P.rod((-.081, 0, .157), (.081, 0, .157), .002, DARK, 5)).join(P.rod((0, -.081, .157), (0, .081, .157), .002, DARK, 5)), 2.3, 21.58, 1.055)
    k.put(I.helmet(CREAM), -2.33, 21.5, 1.055, 80)
    k.put(I.books(5, 2), -2.32, 21.85, 1.055, 90)
    k.put(I.stool(.44), 1.35, 21.75, Z)
    k.solid(1.2, 1.5, 21.6, 21.9, Z, .69)
    # wardrobe lockers on the aft wall, coats on the forward wall
    k.bs(-.4, 1.0, s0, s0+.42, Z, 2.36, CREAM, .01)
    for i in range(3):
        k.frontx(s0+.42, -.4+.467*i, .067+.467*i, Z+.08, 2.33, True, handle="right", vent=True, mat=GREEN if i == 1 else None)
        k.put(label(.14, .05, text=f"Crew {i+1}"), -.17+.467*i, s0+.445, 2.05, 180)
    k.wall_panels(24.4, False, PASS+[(INB+.2, .5), (.5, 1.6)], [(.35, 1.0), (1.0, 1.7), (1.7, 2.4)])
    k.wall_panels(21.2, True, PASS, [(.35, 1.0), (1.0, 1.7), (1.7, 2.4)])
    k.b(-.4, 1.35, 24.3, 24.35, 1.88, 1.95, "wood", .008)
    for i, (m, h) in enumerate(((GREEN, .95), (pal("#7A6A4C", .95), 1.05), (NAVY, .9), (ORANGE, .6))):
        k.put(I.coat(m, h), -.21+.45*i, 24.302, 1.895)
        k.put(I.peg(), -.21+.45*i, 24.302, 1.905)
    k.put(things.boot_tray(.66, .36), .24, 24.13, Z)        # wet boots stay under the coats
    k.put(I.boots(), .08, 24.14, Z+.012, 4)
    k.put(I.boots(pal("#5A3B28", .8), 4), .41, 24.15, Z+.012, -5)


def lobby(k):
    s0, s1 = 24.45, 31.3
    k.strips((-.75, .75), (25.4, 27.0, 28.6), UP_TOP)
    k.lamp("lobby_aft", 0, 25.8, 2.3, energy=1.1)
    k.lamp("lobby_mid", .3, 28.4, 2.3, energy=1.0)
    k.lamp("lobby_steps", 0, 30.5, 2.85, energy=.7, reach=4)
    for x in (-.62, .62):
        k.put(P.box(.18, .8, .04, GREY, .01).join(P.box(.12, .74, .01, "light", 0, (0, 0, -.022))).turned("x", 27.2), x, 30.33, slope_z(30.33)-.03)
    k.alarm_light(0, 26.2, UP_TOP, "lobby")
    # settee with table under the first window
    k.fit(1, 1.86, 25.75, 27.35, Z, .62, CREAM)
    for i in range(3):
        k.front(1, 1.86, 25.76+.53*i, 26.29+.53*i, Z+.05, .60, grip=INK)
    for i in range(3):
        s = 26.02+.53*i
        k.put(soft.cushion(.58, .515, .105, "leather", (2, 2), pipe=PIPING), 2.13, s, .621)
        lo, hi = wx(s, .75, INSET+.004), wx(s, 1.19, INSET+.004)        # the back rests lean with the wall
        up = np.array([hi-lo, 0, .44])/math.hypot(hi-lo, .44)
        turn = np.eye(4)
        turn[:3, 0], turn[:3, 1], turn[:3, 2], turn[:3, 3] = (0, -1, 0), up, np.cross((0, -1, 0), up), ((lo+hi)/2, Y(s), .975)
        k.ins.join(soft.cushion(.505, .44, .088, "leather", (2, 1), pipe=PIPING).moved(turn))
    k.put(borrow.prop("pillow", (.42, .15, .38), "cloth", "#B4602F", 7, swap={"cloth": pal("#B4602F", .95)}).at(0, 0, -.075).turned("x", 66), 2.235, 27.10, .925, -78)
    k.ins.join(P.slab(P.rounded(.55, 1.0, .06), 0, .03, "wood").at(1.35, Y(26.5), .92))
    k.put(P.lathe([(.2, 0), (.2, .015), (.05, .04), (.035, .05), (.035, .62), (.12, .67)], STEEL, 20, True), 1.35, 26.5, Z)
    k.solid(1.08, 1.62, 26.0, 27.0, Z, .95)
    k.put(I.mug(), 1.25, 26.25, .95, 70)
    k.put(I.clipboard("scores").turned("x", -90), 1.4, 26.62, .952, 25)
    k.term("bench", 1.86, 25.95, .72, "rest", (-1, 0, 0))
    # tall lockers aft of it, notice board on the cross wall
    k.fit(1, 1.62, 24.45, 25.65, Z, 2.36, CREAM)
    for i in range(3):
        k.front(1, 1.62, 24.46+.395*i, 24.855+.395*i, Z+.08, 2.33, handle="right", vent=True, mat=(None, GREEN, None)[i])
        k.put(label(.14, .05, text=("Coats", "Tools", "Spares")[i]), 1.595, 24.66+.395*i, 2.08, -90)
    k.term("lockers", 1.62, 25.05, 1.3, "locker", (-1, 0, 0))
    k.wall_panels(24.4, True, PASS+[(INB+.2, .6), (.6, 1.56)], [(.35, 1.0), (1.0, 2.4)])
    k.b(-.23, 1.03, 24.46, 24.486, 1.22, 2.08, "wood", 0)
    k.put(I.paper("cork", hold="flat", shadow=False), .4, 24.4865, 1.65, 180)
    for x0, x1, z0, z1 in ((-.25, 1.05, 2.06, 2.1), (-.25, 1.05, 1.2, 1.24), (-.25, -.21, 1.24, 2.06), (1.01, 1.05, 1.24, 2.06)):
        k.b(x0, x1, 24.46, 24.502, z0, z1, "wood", .004)
    for name, x, z, tilt, how in BOARD:
        w, h = I.paper_size("tern", name)
        k.put(I.paper(name, **how).turned("y", tilt), 1.01-x/1000-w/2, 24.4875, 2.06-z/1000-h/2, 180)
    # jump seats along the starboard wall
    for i, s in enumerate((28.74, 29.44)):
        x = wx(s, 1.2)-.02
        k.fit(1, x-.03, s-.27, s+.27, Z, 1.6, PANEL, solid=False)
        k.solid(x-.02, 2.6, s-.27, s+.27, Z, 1.7)
        k.put(I.jump_seat(), x-.03, s, Z, -90)
        k.solid(x-.50, x-.03, s-.21, s+.21, Z, Z+.47)
        k.ship.seat(f"seat_lobby_{i+1}", (x-.28, Y(s), Z+.5), (x-.26, Y(s), Z+1.2), "passenger", (-1, 0, 0))
    # equipment lockers by the cockpit steps, both sides
    k.fit(1, 1.45, 29.98, 31.28, Z, 2.0, CREAM)
    k.b(1.52, 2.2, 29.965, 29.985, .4, 1.95, tone(0), .01)
    k.b(1.61, 1.83, 29.94, 29.975, .47, 1.15, I.PLATE, .005)
    k.put(P.extinguisher(), 1.72, 29.86, .55)
    k.put(P.box(.34, .1, .3, GREEN, .015, (0, -.05, 0)).join(P.box(.05, .004, .17, WHITE, 0, (0, -.102, 0))).join(P.box(.17, .004, .05, WHITE, 0, (0, -.103, 0))), 2.0, 29.965, 1.55)
    k.put(I.card("muster"), 1.69, 29.965, 1.6)
    k.put(I.paper("poster_dray", hold="four", curl=.012, pins=-1), 1.98, 25.652, 1.5, 180)
    # low cupboard under the second window
    k.fit(1, 1.98, 27.42, 28.42, Z, 1.02, CREAM)
    k.b(1.95, 2.54, 27.4, 28.43, 1.02, 1.055, "wood", .008)
    for i in range(2):
        k.front(1, 1.98, 27.43+.49*i, 27.92+.49*i, Z+.08, 1.0, handle="right" if i else "left")
    k.put(I.plant(.075, 21), 2.27, 28.2, 1.055)
    k.put(I.books(6, 33), 2.3, 27.68, 1.055, -90)
    k.put(I.mug(WHITE), 2.12, 27.85, 1.055, 60)
    for i in range(2):
        q = 30.0+.635*i
        k.front(1, 1.45, q, q+.635, 1.12, 1.97, handle="bottom", mat=pal("#1E2326", .1) if i == 1 else None)
        for j in range(2):
            k.front(1, 1.45, q, q+.635, Z+.08+.39*j, Z+.47+.39*j)
        k.put(label(.18, .06, text=f"Store {i+1}"), 1.425, q+.317, 1.6, -90)
    k.b(1.42, 2.3, 29.96, 31.29, 2.0, 2.03, WORKTOP, .006)
    k.put(I.toolbox(ORANGE), 1.75, 30.2, 2.03, -90)
    k.put(borrow.prop("carton", (.42, .24, .36), "#A8845A", "FILTERS", 1, step=24), 1.72, 30.62, 2.03, -86)
    k.put(borrow.prop("tote", (.34, .18, .30), "#2F5A5C", "HOSES", step=24), 1.7, 31.03, 2.03, -92)
    k.fit(-1, 1.32, 30.52, 31.28, Z, 2.1, GREY)
    k.frontx(30.52, -2.2, -1.75, 1.0, 2.05, mat=PANEL, handle="right", vent=True)
    k.frontx(30.52, -1.75, -1.33, 1.0, 2.05, mat=PANEL, handle="left")
    k.put(I.panel_box(.3, .34, .03, CREAM, ("lightgreen", "lightgreen", "lightamber", "lightgreen"), 3, True), -1.32, 30.9, 1.6, 90)
    # low cupboard that fills the corner between those and the steps, or people fall into it and stay there
    k.b(-1.318, -.625, 30.62, 31.30, Z, 1.36, CREAM, .008)
    k.b(-1.318, -.615, 30.60, 31.30, 1.36, 1.39, WORKTOP, .006)
    k.solid(-1.32, -.60, 30.60, 31.32, Z, 1.39, "furniture")
    k.frontx(30.62, -1.30, -.64, Z+.08, 1.34, handle="left")
    k.put(P.extinguisher(), -1.15, 31.1, 1.39)
    k.wall_panels(31.35, False, [(-1.28, -.66), (.66, 1.4)], [(.35, 1.1), (1.15, 1.85)])
    k.b(-.62, .92, 24.95, 29.6, Z-.002, Z+.012, "rubber", .004)          # runner on the floor
    for x in (-.60, .88):
        k.b(x, x+.02, 24.97, 29.58, Z+.008, Z+.014, GREEN, 0)
    # rails round the stair
    r0, r1, xi, xo = STAIR_HOLE[0]+.06, STAIR_HOLE[1]+.06, STAIR_HOLE[3]+.05, STAIR_HOLE[2]
    for z, r in ((UP+1.0, .021), (UP+.52, .014)):
        k.tube([(xi, r0, z), (xi, r1, z), (xo-.03, r1, z)], r, YELLOW, 10, .1)
    for x, s in ((xi, r0), (xi, r0+.83), (xi, r0+1.66), (xi, r1-.08), (-1.85, r1), (xo+.03, r1)):
        k.rod((x, s, UP), (x, s, UP+1.0), .018, YELLOW)
        k.put(P.cyl(.04, .015, YELLOW, 10), x, s, UP)
    k.solid(xi-.025, xi+.025, r0-.03, r1+.03, UP, UP+1.02, "rail")
    k.solid(-2.6, xi, r1-.03, r1+.03, UP, UP+1.02, "rail")
    h0, h1, x0, x1 = STAIR_HOLE                           # edge of the hole
    for a, b, c, d in ((x1, x1+.03, h0, h1), (x0-.03, x0, h0, h1), (x0-.03, x1+.03, h1, h1+.03)):
        k.b(a, b, c, d, .085, UP+.012, YELLOW, .004)
    k.b(x0-.03, x1+.03, h0-.05, h0, .085, UP+.004, YELLOW, .003)
    # port wall aft of the stair: life jackets, map, air bottle
    k.fit(-1, 2.12, 24.5, 26.2, Z, 1.02, CREAM)
    k.b(-2.55, -2.09, 24.48, 26.22, 1.02, 1.05, WORKTOP, .006)
    for i in range(4):
        k.front(-1, 2.12, 24.51+.42*i, 24.93+.42*i, Z+.08, 1.0, handle="right" if i % 2 else "left", mat=ORANGE if i == 3 else None)
    k.put(I.books(9, 14), -2.32, 24.84, 1.05, 90)
    for q in (25.75, 25.92):
        k.put(I.bottle(.06, .34, GREEN), -2.32, q, 1.05)
        k.put(I.bracket(.06, wx(q, 1.27)-2.32), -2.32, q, 1.25, 90)
    k.put(I.toolbox(RED), -2.3, 25.44, 1.05, 90)


def add(k):
    shell(k)
    lobby_front(k)
    for f in (suits, sickbay, washroom, galley, bunks, lobby):
        f(k)
