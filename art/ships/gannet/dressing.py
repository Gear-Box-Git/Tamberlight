"""Furniture and signs that fill the Gannet's big rooms. Called once, at full detail, after the decks are built.
The middle 1.8 m of every room stays clear for a bed on wheels."""
import math
from shipkit import prims as P
from shipkit.mats import BLACK, DARK, GREEN, GREY, ORANGE, RED, STEEL, WHITE, YELLOW, pal
from wren import dray as D
from .build import CLOTH, MED, TEAL, stretcher

F1, F2, F3, F4, F5 = -10.9, -7.6, -4.3, -1.0, 2.3
TEAL_LIT = pal("#1F5A57", .3)


def furnish(ship, k):
    signs(k)
    halls(k)
    triage(k)
    suits(k)
    docks(k)
    operations(ship, k)


# ---------------------------------------------------------------- things
def chairs(n=4):
    """Row of waiting chairs along X on one beam, backs at y = 0."""
    w = n*.56
    m = P.box(w, .06, .06, STEEL, .01, (0, .3, .36))
    for e in (-1, 1):
        m.join(P.box(.06, .5, .05, STEEL, .01, (e*(w/2-.2), .3, .025))).join(P.box(.05, .05, .36, STEEL, 0, (e*(w/2-.2), .3, .18)))
    for j in range(n):
        x = -w/2+.56*(j+.5)
        m.join(P.box(.5, .46, .06, D.BLUE, .025, (x, .31, .43))).join(P.box(.5, .05, .42, D.BLUE, .022).turned("x", 8).at(x, .06, .7))
    return m


def drip():
    """Drip stand on five feet with two bags."""
    m = P.cyl(.012, 1.9, STEEL, 6).at(z=.08)
    for j in range(5):
        a = j*2*math.pi/5
        m.join(P.rod((0, 0, .1), (.26*math.cos(a), .26*math.sin(a), .05), .012, STEEL, 5))
    m.join(P.rod((-.14, 0, 1.96), (.14, 0, 1.96), .009, STEEL, 5))
    for x, c in ((-.13, pal("#D9E4E4", .3)), (.13, pal("#C9A24A", .3))):
        m.join(P.box(.1, .035, .2, c, .015, (x, 0, 1.83)))
    return m.join(P.box(.12, .1, .2, WHITE, .015, (0, .05, 1.2)))


def trolley(color=WHITE, seed=0):
    """Drawer trolley on castors, front +Y."""
    m = P.box(.62, .46, .72, color, .02, (0, 0, .48)).join(P.box(.68, .52, .03, STEEL, .008, (0, 0, .86)))
    for z in (.24, .42, .58, .72):
        m.join(P.box(.55, .02, .11, D.CABINET, .006, (0, .235, z))).join(P.box(.2, .03, .02, RED, 0, (0, .25, z+.02)))
    for x in (-.26, .26):
        for y in (-.18, .18):
            m.join(P.cyl(.05, .03, BLACK, 8).turned("y", 90).at(x-.015, y, .05))
    m.join(P.cyl(.05, .13, (MED, TEAL, ORANGE)[seed % 3], 8).at(-.18, 0, .875)).join(P.box(.2, .26, .07, WHITE, .01, (.12, 0, .91)))
    return m.join(P.handle(.4, STEEL).turned("z", 90).turned("y", 90).at(.31, 0, .8))


def wheelchair():
    m = P.box(.44, .44, .06, D.BLUE, .02, (0, .02, .48)).join(P.box(.44, .05, .46, D.BLUE, .02, (0, -.2, .76)))
    for e in (-1, 1):
        m.join(P.lathe([(.25, -.015), (.29, -.015), (.29, .015), (.25, .015), (.25, -.015)], BLACK, 20).turned("y", 90).at(e*.28, -.06, .29))
        for a in range(3):
            t = math.radians(60*a)
            m.join(P.rod((e*.28, -.06-.26*math.cos(t), .29-.26*math.sin(t)), (e*.28, -.06+.26*math.cos(t), .29+.26*math.sin(t)), .006, STEEL, 4))
        m.join(P.box(.05, .34, .04, BLACK, .012, (e*.24, .02, .7))).join(P.rod((e*.22, -.24, .95), (e*.22, -.36, .95), .014, BLACK, 6))
        m.join(P.box(.12, .18, .02, STEEL, .005, (e*.12, .42, .12))).join(P.rod((e*.18, .22, .46), (e*.14, .4, .13), .012, STEEL, 5))
    return m


def drying_rack():
    """Boots on pegs over warm pipes, wall at y = 0."""
    m = P.box(2.2, .06, 1.3, D.CABINET, .01, (0, .03, .85))
    for r, z in enumerate((.45, .95)):
        m.join(P.tube([(-1.05, .1, z), (1.05, .1, z)], .025, ORANGE, 8))
        for j in range(5):
            x = -.88+j*.44
            for e in (-.08, .08):
                m.join(P.box(.1, .13, .26, DARK, .03, (x+e, .17, z+.28))).join(P.box(.1, .24, .1, DARK, .03, (x+e, .21, z+.17)))
    return m


def helmet_bench():
    """Double-sided bench where suits are checked: helmets on stands, gloves, a hose and a tool tray."""
    m = P.box(2.6, 1.0, .06, "wood", .012, (0, 0, .9)).join(P.box(2.4, .8, .8, D.CABINET, .012, (0, 0, .46)))
    for j, x in enumerate((-.95, -.35, .25)):
        m.join(P.cyl(.09, .08, DARK, 12).at(x, 0, .93))
        m.join(P.lathe([(0, -.17), (.13, -.13), (.175, 0), (.13, .13), (0, .17)], WHITE, 16).at(x, 0, 1.16))
        m.join(P.box(.24, .1, .16, pal("#6A4A20", .15, .6), .05, (x, .13, 1.16))).join(P.box(.05, .36, .02, pal("#B8452A"), .005, (x, 0, 1.325)))
    m.join(P.box(.5, .36, .05, RED, .01, (.9, .2, .955))).join(P.box(.4, .04, .03, STEEL, 0, (.9, .15, .99))).join(P.box(.3, .03, .03, STEEL, 0, (.88, .25, .99)))
    for e in (-1, 1):
        m.join(P.box(.12, .22, .06, pal("#8C8D8A", .8), .025, (.9+e*.12, -.25, .96)))
        for x in (-.8, 0, .8):
            m.join(P.box(.7, .02, .3, D.CABINET, .006, (x, e*.405, .68))).join(P.box(.2, .03, .025, RED, 0, (x, e*.42, .76)))
    return m


def sled():
    """Rescue sled: an orange shell with straps, for bringing somebody across open space."""
    m = P.box(.74, 2.1, .2, ORANGE, .08, (0, 0, .62)).join(P.box(.56, 1.9, .06, CLOTH, .025, (0, 0, .73)))
    for y in (-.55, 0, .55):
        m.join(P.box(.76, .07, .02, BLACK, 0, (0, y, .765))).join(P.box(.1, .09, .03, STEEL, .006, (.12, y, .775)))
    for y in (-.7, .7):
        m.join(P.box(.7, .08, .06, STEEL, .01, (0, y, .49)))
        for e in (-1, 1):
            m.join(P.rod((e*.3, y, .48), (e*.3, y, .1), .02, STEEL, 6)).join(P.cyl(.07, .04, BLACK, 10).turned("y", 90).at(e*.3-.02, y, .07))
    return m.join(P.cyl(.08, .5, WHITE, 12).turned("x", 90).at(.46, .3, .62))


def bottles(n=4):
    """Rack of breathing-air bottles, wall at y = 0."""
    m = P.box(n*.32+.1, .4, .08, DARK, .01, (0, .2, .04))
    for z in (.5, 1.1):
        m.join(P.box(n*.32+.1, .04, .06, YELLOW, .006, (0, .37, z)))
    for j in range(n):
        x = -n*.16+.32*(j+.5)
        m.join(P.lathe([(.11, .08), (.12, .12), (.12, 1.2), (.05, 1.34), (.03, 1.42)], (MED, WHITE)[j % 2], 14, True, True).at(x, .2, 0))
        m.join(P.box(.09, .04, .04, STEEL, .008, (x, .2, 1.44)))
    return m


def reel(color=ORANGE):
    """Hose reel on the wall, y = 0."""
    prof = [(.3, .06), (.3, .08), (.24, .09), (.27, .13), (.24, .19), (.3, .2), (.3, .22)]
    m = P.lathe(prof, [RED, RED, color, color, RED, RED], 24, True, True).turned("x", -90)
    return m.join(P.box(.2, .08, .5, DARK, .01, (0, .03, 0)))


def plot_table():
    """Lit chart table: raised rim, moons and routes on a dark sheet."""
    m = P.box(2.2, 3.0, .1, D.CABINET, .02, (0, 0, .84)).join(P.box(1.3, 2.0, .8, pal("#6A6A66", .6), .03, (0, 0, .4)))
    m.join(P.box(2.0, 2.8, .012, pal("#132426", .25), 0, (0, 0, .896)))
    for x, y, r, c in ((-.35, -.5, .34, "#B98F5E"), (.55, .35, .1, "#A5764A"), (-.6, .8, .075, "#CAD6DA"), (.62, -.9, .06, "#8E8A82")):
        m.join(P.lathe([(r, 0), (r*.87, r*.25), (r*.5, r*.43), (0, r*.5)], pal(c, .7), 18).at(x, y, .902))
        ring = [(x+(r+.12)*math.cos(t*math.pi/12), y+(r+.12)*math.sin(t*math.pi/12), .905) for t in range(25)]
        m.join(P.tube(ring, .004, TEAL_LIT, 5))
    for a, b in (((-.35, -.02), (.5, .32)), ((.5, .4), (-.52, .8)), ((.6, -.8), (-.02, -.6))):
        m.join(P.rod((*a, .906), (*b, .906), .005, "lightamber", 5))
    for y in (-1.2, 1.2):
        m.join(P.box(.22, .3, .01, pal("#E4DDD2", .9), 0, (.8, y, .905)))
    return m.join(P.cyl(.04, .09, RED, 10).at(-.85, 1.2, .9)).join(P.cyl(.04, .09, WHITE, 10).at(.8, .85, .9))


def status_wall():
    """Big ward board: one row per patient, coloured tabs, wall at y = 0."""
    m = P.box(3.2, .05, 1.2, BLACK, .015, (0, .025, 0)).join(P.box(3.08, .01, 1.08, TEAL_LIT, 0, (0, .052, 0)))
    for r in range(7):
        z = .42-r*.14
        m.join(P.box(.5+.1*(r*3 % 4), .008, .05, WHITE, 0, (1.05, .058, z)))
        for c in range(5):
            m.join(P.box(.22, .008, .06, (GREEN, GREEN, YELLOW, MED, RED)[(r*2+c*3) % 5], 0, (.4-c*.36, .058, z)))
    return m


def bin_(color):
    return P.box(.4, .4, .62, color, .04, (0, 0, .33)).join(P.box(.42, .42, .05, DARK, .015, (0, 0, .66)))


def boot_mat(w, d):
    return P.box(w, d, .02, "rubber", .006, (0, 0, .01))


# ---------------------------------------------------------------- rooms
def signs(k):
    """Room names beside the doors, and the deck number in each stair hall."""
    def cross(s, z, x, text, forward, **kw):               # forward: on the wall's nose side
        k.put(D.sign(text, .11, **kw), x if forward else -x, s+(.07 if forward else -.07), z+1.78, 0 if forward else 180, solid=False)
    # wall, deck floor, name read while walking towards the nose, name read walking aft
    for s, z, ahead, behind in ((40, F1, "TRIAGE", "ENGINEERING"), (70, F1, "STAIRS AND LIFT", "TRIAGE"), (82, F1, "SUIT ROOM", "STAIRS AND LIFT"),
                                (42, F2, "THEATRES", "RECOVERY"), (82, F2, "BURNS WARD", "STAIRS AND LIFT"),
                                (44, F3, "LONG WARD", "LABORATORY"), (60, F3, "RESCUE DOCKS", "LONG WARD"), (70, F3, "STAIRS AND LIFT", "RESCUE DOCKS"),
                                (82, F3, "DAY ROOM", "STAIRS AND LIFT"), (58, F4, "MESS", "CREW BUNKS"), (70, F4, "STAIRS AND LIFT", "MESS"),
                                (82, F4, "OPERATIONS", "STAIRS AND LIFT")):
        cross(s, z, -2.2, ahead, False)
        cross(s, z, -2.2, behind, True)
    for x, s, text in ((-1, 46.5, "THEATRE 1"), (-1, 55.5, "THEATRE 2"), (-1, 65, "IMAGING"), (1, 51, "INTENSIVE CARE"), (1, 65, "PHARMACY")):
        k.put(D.sign(text, .11, MED), x*1.375, s+1.85, F2+1.78, 90*x, solid=False)
    for n, z in enumerate((F1, F2, F3, F4), 1):             # on the washroom wall, seen from stairs and lift
        k.put(D.letters(str(n), .8, GREEN), -4.53, 79.6, z+1.75, -90, solid=False)
        k.put(D.sign("WASHROOM", .08), -4.53, 73.6, z+1.78, -90, solid=False)
        k.put(D.sign("BEDS FIRST", .08, YELLOW, BLACK), 4.53, 77.4, z+1.78, 90, solid=False)


def halls(k):
    for z in (F1, F2, F3, F4):
        k.put(chairs(4), 4.45, 79.9, z, 90)
        k.put(bin_(WHITE), 4.2, 78.3, z)


def triage(k):
    z = F1
    for sd in (-1, 1):                                     # waiting chairs, backs to the ramp rail
        k.put(chairs(4), sd*2.62, 62.0, z, -90*sd)
    k.put(status_wall(), -5.4, 69.9, z+1.55, 180, solid=False)
    k.put(trolley(WHITE, 0), -4.6, 47.0, z, -90)
    k.put(trolley(ORANGE, 1), 4.6, 50.6, z, 90)
    k.put(trolley(WHITE, 2), 5.0, 56.6, z, 90)
    for x, s in ((-5.2, 44.0), (5.0, 46.6), (-5.2, 51.6), (3.2, 53.0)):
        k.put(drip(), x, s, z)
    k.put(wheelchair(), -5.6, 55.6, z, -90)
    k.put(wheelchair(), -5.6, 56.6, z, -90)
    k.put(bin_(YELLOW), 6.6, 55.2, z)
    k.put(bin_(WHITE), 6.6, 54.7, z)
    k.put(reel(), -7.2, 60.6, z+1.3, -90, solid=False)
    k.put(D.letters("AMBULANCE RAMP", .34, pal("#D8D4CA", .7)).turned("x", 90).turned("z", 180), 0, 55.0, z+.008, 0, solid=False)


def suits(k):
    z = F1
    k.put(helmet_bench(), -2.6, 87.4, z, 90)
    k.put(helmet_bench(), 2.6, 87.4, z, -90)
    k.put(drying_rack(), 3.4, 82.08, z)
    k.put(bottles(5), -3.6, 82.08, z)
    k.put(boot_mat(2.0, 9.0), 0, 87.0, z, solid=False)
    k.put(trolley(ORANGE, 0), 3.2, 91.8, z, 90)
    k.put(bin_(ORANGE), -4.6, 92.6, z)
    for s in (84.2, 90.6):
        k.ins.join(P.box(7.6, .2, .1, "lining", .02, (0, k.y(s), z+2.75)))


def docks(k):
    z = F3
    for sd in (-1, 1):
        k.put(sled(), sd*2.7, 62.6, z)
        k.wall_put(bottles(4), 67.3, z, sd)
        k.put(reel(YELLOW), sd*8.3, 60.9, z+1.3, 90*sd, solid=False)
        k.put(D.rack(2.0, .45, 1.9, 4, True, 80+sd), sd*3.9, 69.9, z, 180)
        for a, b in ((-1.0, .9), (1.0, .9)):                # stand-clear stripes on the floor before each dock
            for j in range(5):
                k.put(P.box(.12, .5, .01, YELLOW, 0), sd*(5.6+j*.45), 65+a*b, z+.006, 35*sd, solid=False)
        k.ins.join(P.box(5.0, .14, .12, YELLOW, .015, (sd*5.2, k.y(65), z+2.62)))
        k.ins.join(P.box(.3, .24, .2, GREY, .02, (sd*4.4, k.y(65), z+2.5))).join(P.rod((sd*4.4, k.y(65), z+2.4), (sd*4.4, k.y(65), z+2.05), .01, STEEL, 5))
    k.put(trolley(ORANGE, 2), -2.4, 68.4, z)
    k.put(bin_(YELLOW), 2.4, 68.6, z)


def operations(ship, k):
    z = F4
    k.put(plot_table(), 1.4, 87.2, z, low=1.0)
    for s in (86.2, 88.2):
        k.put(D.stool(), 2.85, s, z)
    k.put(status_wall(), 5.0, 82.07, z+1.55, 0, solid=False)
    k.wall_put(D.cupboard(3.0, .5, .95, .02, 5), 85.4, z, -1)      # port side, behind the bridge stair
    k.wall_put(D.rack(2.2, .4, 1.7, 4, True, 91), 88.4, z, -1)
    k.put(D.galley(1.9, .5, upper=False), -3.9, 92.9, z, 180)
    k.put(chairs(3), -5.3, 82.1, z)
    k.put(P.box(.5, .5, .5, WHITE, .05, (0, 0, .25)), 6.0, 92.4, z)
    k.put(D.plant().moved(_scale(2.4)), 6.0, 92.4, z+.5, solid=False)
    ship.term("term_plot", (1.4, k.y(89.0), z+1.0), "map", (0, 1, 0))


def _scale(f):
    import numpy as np
    return np.diag([f, f, f, 1.0])
