"""The Cob, Dray & Sons' two-seat open rover.   python art/vehicles/build.py [--out folder]

Built with the ship kit (art/ships/shipkit): +X right, +Y nose, +Z up. Ground at z = 0, origin half way between the axles."""
import json
import math
import os
import shutil
import struct
import sys
import tempfile
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "art/ships"))

import bpy  # noqa: E402
from shipkit import prims as P, parts as K  # noqa: E402
from shipkit.fittings import pad as soft  # noqa: E402
from shipkit.mats import pal  # noqa: E402
from shipkit.mesh import Mesh, T, set_lod, set_round, fine, detail  # noqa: E402
from shipkit.ship import Ship  # noqa: E402

# ---------------------------------------------------------------- sizes
TRACK, BASE, R, W = 1.34, 2.10, .40, .26
HX, HY = TRACK/2, BASE/2
TRAVEL_UP, TRAVEL_DOWN, STEER = .14, .12, 32
ARM_X = .25                                    # inner pivot of the wishbones, level with the hub
FLOOR = .356                                   # top of the footwell floor; its underside is the belly, .342
SEAT_X, SEAT_Y, HIP = .33, -.10, .78           # hip point: the seat cushion's top under the sitter
WHEEL_C, WHEEL_R, TILT = (-SEAT_X, .30, 1.09), .16, 55      # steering wheel: centre, radius, degrees from level
CAGE_TOP, TUBE = 1.848, .022
BED, BED_Y, CRATE = .62, -1.15, .8
CORNERS = dict(fl=(-1, 1), fr=(1, 1), bl=(-1, -1), br=(1, -1))

# ---------------------------------------------------------------- colours (the Tern's)
WHITE, GREEN, TILEG = pal("#E4DDD2", .55), pal("#1F4A38", .5), pal("#6B655E", .75)
PATCH = pal("#CBC5B8", .6)
GREY, STEEL = pal("#8F8E88", .55), pal("#A3A19C", .35, .9)
DARK, BLACK = pal("#3B3A38", .6, .2), pal("#1B1A19", .65)
CAST, RUBBER = pal("#77766F", .5, .6), pal("#222120", .88)
WIRE, RIM = pal("#8C8A85", .45, .85), pal("#D8D4CA", .45, .2)
YELLOW, RED, ORANGE = pal("#B8923A", .5), pal("#9A2F22", .5), pal("#C2622D", .55)
CLOTH, DECK = "cloth", "deck"


def pad(sx, sy, sz, mat, r, crown=0.0, sag=0.0):
    """The kit's soft cushion with fewer rows, or a box far off."""
    return soft(sx, sy, sz, mat, r, crown, sag, 1, 3) if detail() == 0 else P.box(sx, sy, sz, mat)


def g(p):
    """Build axes to game axes."""
    return [round(float(p[0]), 4)+0.0, round(float(p[2]), 4)+0.0, round(float(-p[1]), 4)+0.0]


def box(sx, sy, sz, mat, at, bevel=.01):
    return P.box(sx, sy, sz, mat, bevel if fine() and min(sx, sy, sz) > .025 else 0, at)


def span(x0, x1, y0, y1, z0, z1, mat, bevel=.01):
    return box(x1-x0, y1-y0, z1-z0, mat, ((x0+x1)/2, (y0+y1)/2, (z0+z1)/2), bevel)


def tube(pts, r, mat, n=8, corner=0.0):
    return P.tube(pts, r, mat, n if detail() == 0 else 6, corner if detail() == 0 else 0)


def rod(a, b, r, mat, n=8):
    return P.rod(a, b, r, mat, n if detail() < 2 else 4)


def xcyl(x0, x1, y, z, r, mat, n=16, bevel=.006):
    return P.cyl(r, abs(x1-x0), mat, n, bevel=bevel).turned("y", 90).at(min(x0, x1), y, z)


def ycyl(y0, y1, x, z, r, mat, n=16, bevel=.004):
    return P.cyl(r, abs(y1-y0), mat, n, bevel=bevel).turned("x", -90).at(x, min(y0, y1), z)


def eye(at, turn="x", r=.028, mat=YELLOW):
    """Lashing ring or tow eye."""
    m = P.lathe([(r+.009*math.cos(t), .009*math.sin(t)) for t in np.linspace(0, 2*math.pi, 5)], mat, 8)
    return (m if turn == "z" else m.turned(turn, 90)).at(*at)


def prism(side, x0, x1, mat):
    """A solid from its side outline [(y, z), ...], going round anticlockwise seen from +X, between x0 and x1."""
    m = P.slab(side, x0, x1, mat)
    return m.moved(np.array([[0, 0, 1, 0], [1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 0, 1.0]]))


def text(s, high, mat, at, face):
    """Lettering as real shapes, standing on a surface that looks along face: +x, -x, +y or -y."""
    m = K.letters(s, high, mat).turned("x", 90)                  # now reads from -Y
    return m.turned("z", {"-y": 0, "+x": 90, "+y": 180, "-x": -90}[face]).at(*at)


# ---------------------------------------------------------------- wheels
def wheel():
    """Airless wheel for the right side: woven steel wire over a spoked rim, chevron cleats. Axle along X, hub at 0, outside +X."""
    d = detail()
    m = Mesh()
    if d == 2:
        m.join(P.lathe([(.27, -.13), (.40, -.08), (.40, .08), (.27, .13)], RUBBER, 40))
        m.join(P.lathe([(0, .04), (.27, .05)], RIM, 40).flipped())
        m.join(P.lathe([(0, .02), (.27, .03)], DARK, 40))
        return m.turned("y", 90)
    n_rim = 32 if d == 0 else 20
    rim = [(.235, -.115), (.278, -.128), (.278, -.105), (.255, -.095), (.255, .095), (.278, .105), (.278, .128), (.235, .115)]
    m.join(P.lathe(rim, RIM, n_rim))
    m.join(P.lathe(rim[::-1] and [(.235, .115), (.228, 0), (.235, -.115)], CAST, n_rim))
    # the weave: wires that cross, from one bead of the rim over the crown to the other
    count, steps, sides = (21, 6, 3) if d == 0 else (9, 3, 3)
    wr = .0055 if d == 0 else .012
    for way in (-1, 1):
        for i in range(count):
            a0 = 2*math.pi*(i+(.25 if way > 0 else 0))/count
            line = []
            for t in np.linspace(0, 1, steps+1):
                a = -.1235*math.cos(math.pi*t) if d == 0 else -.117*math.cos(math.pi*t)
                q = .272+(.112+(.002 if way > 0 else -.002))*abs(math.sin(math.pi*t))**.3
                w = a0+way*math.radians(34)*(t-.5)
                line.append(np.array((q*math.cos(w), q*math.sin(w), a)))
            wire(m, line, wr, WIRE, sides)
    # cleats
    n = 22 if d == 0 else 9
    for i in range(n):
        a = 2*math.pi*i/n
        for s in (-1, 1):
            turn = math.radians(9)
            line = [(a, 0, R), (a-turn*.55, s*.064, R-.005), (a-turn, s*.110, R-.022)]
            cleat(m, line if d == 0 else line[::2], .020 if d == 0 else .03)
    # spokes and hub, set towards the outside; the inside stays open for the suspension
    for i in range(8 if d == 0 else 6):
        a = 2*math.pi*i/(8 if d == 0 else 6)
        c, s = math.cos(a), math.sin(a)
        if d == 0:
            m.join(tube([(.07*c, .07*s, .055), (.15*c, .15*s, .085), (.245*c, .245*s, .04)], .017, RIM, 6, .05))
        else:
            m.join(rod((.06*c, .06*s, .06), (.245*c, .245*s, .04), .02, RIM, 4))
    m.join(P.lathe([(0, -.02), (.07, -.02), (.085, -.005), (.085, .075), (.06, .095), (.05, .11), (0, .112)], RIM, 20 if d == 0 else 8))
    if d == 0:
        for k in range(6):
            a = math.radians(60*k+30)
            m.join(P.cyl(.009, .012, STEEL, 6).at(.063*math.cos(a), .063*math.sin(a), .093))
        m.join(P.cyl(.028, .012, GREEN, 16, bevel=.003).at(z=.108))
    return m.turned("y", 90)


def wire(m, line, r, mat, sides):
    """A thin open-ended wire through points, in wheel axes (axle along Z)."""
    rings = []
    for i, c in enumerate(line):
        d = line[min(i+1, len(line)-1)]-line[max(i-1, 0)]
        d /= np.linalg.norm(d)
        u = np.cross(d, c/np.linalg.norm(c) if np.linalg.norm(c) else (0, 0, 1))
        u /= np.linalg.norm(u)
        v = np.cross(d, u)
        rings.append([c+r*(math.cos(t)*u+math.sin(t)*v) for t in np.linspace(0, 2*math.pi, sides, endpoint=False)])
    f = [(i*sides+k, i*sides+(k+1) % sides, (i+1)*sides+(k+1) % sides, (i+1)*sides+k)
         for i in range(len(line)-1) for k in range(sides)]
    m.add([q for ring in rings for q in ring], f, mat, smooth=True)


def cleat(m, points, wide):
    """One arm of a chevron: a bar over the crown through (angle, across, outer radius). Its outer face is at that radius."""
    v = []
    for a, z, r in points:
        for rr in (r-.017, r):
            h = wide/2/r
            v += [(rr*math.cos(a-h), rr*math.sin(a-h), z), (rr*math.cos(a+h), rr*math.sin(a+h), z)]
    f = []
    for i in range(len(points)-1):
        p, q = 4*i, 4*i+4
        f += [(p+2, q+2, q+3, p+3), (p, p+1, q+1, q), (p, q, q+2, p+2), (p+1, p+3, q+3, q+1)]
    e = 4*(len(points)-1)
    f += [(0, 2, 3, 1), (e, e+1, e+3, e+2)]
    if points[-1][1] > points[0][1]:
        f = [q[::-1] for q in f]
    m.add(v, f, RUBBER)


# ---------------------------------------------------------------- suspension
def arm(sx, sy):
    """One corner's wishbones, upright and half shaft, all in one: it turns about the lower pivot line. World axes."""
    y = sy*HY
    front = sy > 0
    def X(x): return sx*x
    m = Mesh()
    if detail() == 2:
        m.join(rod((X(ARM_X), y, .38), (X(.61), y, .38), .025, DARK))
        m.join(rod((X(ARM_X+.02), y, .52), (X(.61), y, .50), .022, DARK))
        return m
    for xi, zi, zo, half, r in ((ARM_X, .385, .375, .115, .020), (ARM_X+.02, .505, .475, .085, .015)):
        for s in (-1, 1):
            m.join(rod((X(xi), y+s*half, zi), (X(.595), y+s*.018, zo), r, GREY, 10))
        m.join(ycyl(y-half-.035, y+half+.035, X(xi), zi, r*1.05, DARK, 10))                  # the hinge tube
        m.join(P.cyl(.032, .045, DARK, 12, bevel=.006).at(X(.60), y, zo-.022))               # ball joint
        x = xi+(.595-xi)*.55
        k = half*.45+.012
        m.join(rod((X(x), y-k, zi+(zo-zi)*.55), (X(x), y+k, zi+(zo-zi)*.55), r*.7, GREY, 8))
    # upright: inside the open wheel, with the stub for the hub
    m.join(span(*sorted((X(.575), X(.628))), y-.032, y+.032, .34+.018, .49, CAST, .014))
    m.join(xcyl(X(.61), X(HX-.01), y, .40, .052, CAST, 16))
    m.join(rod((X(.17), y, .40), (X(.59), y, .40), .019, STEEL, 10))                         # half shaft
    for x in (.30, .54):
        m.join(P.lathe([(.022, 0), (.044, .012), (.026, .024), (.040, .036), (.022, .05)], BLACK, 12).turned("y", 90).at(X(x)-.025, y, .40))
    # steering link in front, a fixed toe link behind
    t = y-.095 if front else y+.095
    m.join(rod((X(ARM_X-.02), t, .445), (X(.59), y+(-.045 if front else .045), .445), .011, STEEL, 8))
    m.join(P.cyl(.018, .03, DARK, 10).at(X(.59), y+(-.045 if front else .045), .43))
    if fine():
        m.join(tube([(X(.24), y+.045, .455), (X(.38), y+.055, .465), (X(.50), y+.035, .46), (X(.59), y+.02, .46)], .008, BLACK, 6, .05))
        for z, xi, h in ((.385, ARM_X, .15), (.505, ARM_X+.02, .12)):
            for s in (-1, 1):
                m.join(ycyl(y+s*h-.005, y+s*h+.005, X(xi), z, .012, STEEL, 6))
    return m


# ---------------------------------------------------------------- the body
def chassis():
    m = Mesh()
    d = detail()
    # belly pan, footwell floor and sills
    m.join(span(-.72, .72, -.60, .60, .342, FLOOR, DECK, 0))
    if d == 2:
        for y in (-HY, HY):
            m.join(span(-.22, .22, y-.20, y+.20, .36, .55, CAST))
        m.join(span(-.21, .21, -1.52, 1.50, .345, .42, DARK))
        return m
    if d == 0:
        for x in (-.55, -.33, .33, .55):
            m.join(span(x-.02, x+.02, -.57, .57, .340, .343, DARK, 0))
    for s in (-1, 1):
        m.join(rod((s*.735, -.60, .375), (s*.735, .58, .375), .030, DARK, 12))
        m.join(span(*sorted((s*.10, s*.21)), -1.52, 1.50, .345, .42, DARK, .012))            # main rails
    for y in (-1.50, -.60, .60, 1.48):
        m.join(span(-.21, .21, y-.03, y+.03, .345, .41, DARK))
    # motors across each axle, and the boxes that carry the arms' inner hinges
    for y in (-HY, HY):
        m.join(xcyl(-.17, .17, y, .455, .095, CAST, 20, .012))
        if d < 2:
            for x in (-.11, 0, .11):
                m.join(xcyl(x-.012, x+.012, y, .455, .104, CAST, 20, .003))
        for s in (-1, 1):
            m.join(xcyl(s*.17, s*.215, y, .455, .07, STEEL, 16))
            for yy in (y-.19, y+.19):
                m.join(span(*sorted((s*.19, s*.30)), yy-.016, yy+.016, .355, .565, DARK, .008))
            if fine():                                          # torsion bar and its rotary damper at the hinge
                m.join(ycyl(y+.19, y+.30, s*.25, .40, .048, STEEL, 16))
                m.join(ycyl(y-.34, y-.19, s*.25, .40, .017, BLACK, 10))
                m.join(span(*sorted((s*.22, s*.28)), y-.37, y-.33, .36, .44, DARK))
    return m


def battery():
    m = Mesh()
    d = detail()
    m.join(span(-.66, .66, -.46, -.03, FLOOR-.002, .70, TILEG, .03))
    m.join(span(-.45, .45, -.565, -.45, FLOOR, .68, TILEG, .02))                             # the part behind the seats
    if d == 2:
        return m
    for s in (-1, 1):
        m.join(span(*sorted((s*.658, s*.668)), -.43, -.06, .39, .66, WHITE, .004))           # side cover
        m.join(span(*sorted((s*.667, s*.670)), -.43, -.06, .615, .645, GREEN, 0))
        if fine():
            m.join(text("COB", .075, GREEN, (s*.672, -.16, .51), "+x" if s > 0 else "-x"))
            m.join(text("DRAY & SONS", .027, BLACK, (s*.672, -.16, .43), "+x" if s > 0 else "-x"))
    for x in np.arange(-.40, .41, .08):
        m.join(span(x-.012, x+.012, -.58, -.563, .40, .65, DARK, .003))                      # cooling fins at the back
    # charge port and flap, left side
    m.join(span(-.682, -.666, -.405, -.285, .43, .57, WHITE, .006))
    m.join(ycyl(-.405, -.285, -.682, .575, .008, STEEL, 8))
    m.join(span(-.690, -.682, -.365, -.325, .44, .465, DARK, .002))
    if fine():
        m.join(text("CHARGE", .024, BLACK, (-.684, -.345, .525), "-x"))
    if fine():
        for s in (-1, 1):
            for y in (-.42, -.07):
                for z in (.40, .65):
                    m.join(P.cyl(.009, .008, STEEL, 6).turned("y", 90*s).at(s*.668, y, z))
        # high voltage cables to both motors
        m.join(tube([(.10, -.55, .50), (.10, -.66, .47), (.10, -.86, .50), (.08, -1.00, .54)], .018, ORANGE, 8, .06))
        m.join(tube([(-.10, -.55, .50), (-.10, -.66, .44), (-.10, -.86, .44), (-.09, -1.00, .52)], .018, ORANGE, 8, .06))
        m.join(tube([(.06, -.04, .42), (.06, .20, .372), (.06, .56, .372), (.06, .68, .44), (.06, .95, .53)], .012, ORANGE, 6, .05))
    return m


def tunnel():
    m = Mesh()
    if detail() < 2:
        m.join(span(.025, .095, -.03, .575, FLOOR, .40, DARK, .01))
    return m


def nose():
    m = Mesh()
    d = detail()
    if d < 2:
        m.join(span(-.235, .235, .615, 1.44, .50, .63, DARK, .02))                           # between the arms
    top = [(.615, .62), (1.52, .62), (1.52, .76), (1.40, .86), (.615, .96)]
    m.join(prism(top, -.295, .295, WHITE))
    if d == 2:
        return m
    m.join(prism([(.70, .952), (1.36, .866), (1.36, .884), (.70, .970)], -.20, .20, GREEN))   # lid
    for x in (-.14, .14) if d < 2 else ():
        m.join(ycyl(1.50, 1.545, x*1.35, .72, .072, DARK, 20))
        if fine():
            m.join(P.lathe([(.060, 0), (.074, 0), (.074, .012), (.060, .012), (.060, 0)], STEEL, 20).turned("x", -90).at(x*1.35, 1.545, .72))
    m.join(span(-.09, .09, 1.515, 1.528, .66, .76, BLACK, .004))
    for z in (.68, .70, .72, .74):
        m.join(span(-.08, .08, 1.526, 1.533, z-.004, z+.004, GREY, 0))
    # bumper and tow eyes
    m.join(tube([(-.36, 1.42, .46), (-.30, 1.545, .46), (.30, 1.545, .46), (.36, 1.42, .46), (.20, 1.38, .42)], .022, GREY, 10, .06))
    m.join(rod((-.36, 1.44, .46), (-.20, 1.38, .42), .022, GREY, 10))
    for s in (-1, 1):
        m.join(rod((s*.19, 1.44, .42), (s*.19, 1.54, .46), .018, DARK, 8))
        m.join(eye((s*.12, 1.566, .46), "z", .022, RED))
        m.join(span(s*.12-.016, s*.12+.016, 1.541, 1.551, .45, .47, RED, 0))
    if fine():
        for x in (-.17, .17):
            for y in (.76, 1.30):
                m.join(P.cyl(.012, .008, STEEL, 6).turned("x", -7).at(x, y, .962-(y-.70)*.130+.018))
    return m


def dash():
    m = Mesh()
    d = detail()
    m.join(span(-.70, .70, .575, .615, .345, .80, WHITE, .012))                              # front wall of the footwell
    m.join(span(-.725, .725, .560, .615, .80, 1.00, WHITE, .018))                            # dash
    m.join(span(-.74, .74, .52, .63, .995, 1.03, TILEG, .014))                               # padded top
    # the screen's housing, behind the steering wheel
    c, up, n = screen_frame()
    m.join(box(.27, .05, .165, DARK, (0, 0, 0)).moved(np.array(
        [[1, 0, 0, c[0]-n[0]*.027], [0, -n[1], up[1], c[1]-n[1]*.027], [0, -n[2], up[2], c[2]-n[2]*.027], [0, 0, 0, 1]])))
    if d == 2:
        return m
    m.join(rod((-SEAT_X, .555, 1.02), (-SEAT_X, c[1]+.04, c[2]-.06), .03, DARK, 10))
    # toe boards and pedals
    for s in (-1, 1):
        m.join(prism([(.46, FLOOR-.004), (.578, FLOOR-.004), (.578, .52)], *sorted((s*.13, s*.56)), TILEG))
        m.join(span(*sorted((s*.14, s*.55)), .15, .44, FLOOR, FLOOR+.006, RUBBER, 0))
    for x, w, mat in ((-.42, .11, BLACK), (-.25, .07, BLACK)):
        m.join(box(w, .018, .13, mat, (0, 0, 0)).turned("x", -35).at(x, .495, .47))
        m.join(rod((x, .50, .465), (x, .578, .52), .012, STEEL, 8))
        if fine():
            for k in (-.04, -.013, .014, .041):
                m.join(box(w*.9, .006, .008, GREY, (0, -.012, k), 0).turned("x", -35).at(x, .495, .47))
    m.join(rod((.20, .48, .47), (.48, .48, .47), .016, STEEL, 10))                           # passenger's foot rail
    for x in (.20, .48):
        m.join(rod((x, .48, .47), (x, .578, .47), .012, STEEL, 8))
    # steering column
    nw = wheel_normal()
    a = np.array(WHEEL_C)
    m.join(rod(a-nw*.035, a-nw*.34, .022, DARK, 10))
    m.join(rod(a-nw*.20, a-nw*.34, .040, BLACK, 12))
    m.join(box(.14, .06, .09, DARK, (-SEAT_X, .555, .90)))
    # centre switch panel, stop button, maker's plate
    m.join(span(-.13, .13, .548, .562, .82, .975, DARK, .004))
    for i, x in enumerate((-.08, -.03, .02)):
        m.join(rod((x, .548, .93), (x, .522, .945 if i != 1 else .915), .007, STEEL, 6))
    m.join(ycyl(.535, .548, .08, .93, .030, YELLOW, 16))
    m.join(ycyl(.515, .536, .08, .93, .022, RED, 16))
    m.join(ycyl(.540, .548, -.07, .865, .022, BLACK, 16))
    m.join(ycyl(.525, .541, -.07, .865, .010, STEEL, 8))
    m.join(span(.36, .58, .555, .561, .86, .95, STEEL, .002))
    if fine():
        m.join(text("DRAY & SONS", .022, BLACK, (.47, .5545, .922), "-y"))
        m.join(text("COB 2 seats 1 crate", .014, BLACK, (.47, .5545, .882), "-y"))
    # the passenger's grab handle
    m.join(tube([(.20, .562, .975), (.20, .42, 1.09), (.48, .42, 1.09), (.48, .562, .975)], .018, YELLOW, 10, .05))
    if fine():
        m.join(rod((.27, .42, 1.09), (.41, .42, 1.09), .0225, BLACK, 12))
        for x in (.20, .48):
            m.join(ycyl(.552, .562, x, .975, .036, DARK, 12))
        for x in (-.66, -.05, .05, .66):
            m.join(ycyl(.552, .562, x, .83, .010, STEEL, 6))
    return m


def seats():
    m = Mesh()
    d = detail()
    for s in (-1, 1):
        x = s*SEAT_X
        if d == 2:
            m.join(box(.44, .36, .09, CLOTH, (x, -.07, HIP-.045)))
            m.join(box(.42, .09, .17, CLOTH, (x, -.35, .88)))
            continue
        m.join(span(x-.19, x+.19, -.24, .02, .70, .715, DARK))                                # seat pan
        m.join(pad(.40, .36, .075, CLOTH, .03, .0, .006).at(x, -.07, HIP-.036))
        for k in (-1, 1):
            m.join(pad(.07, .34, .085, CLOTH, .03).turned("y", -14*k).at(x+k*.215, -.08, HIP-.018))
        # a low back to lean on: above it an open hoop, so that a suit's pack has its room
        back = T(x, -.305, .79) @ np.array([[1, 0, 0, 0], [0, math.cos(.12), -math.sin(.12), 0], [0, math.sin(.12), math.cos(.12), 0], [0, 0, 0, 1]])
        m.join(box(.42, .035, .17, WHITE, (0, -.05, .085), .012), back)
        m.join(pad(.34, .075, .17, CLOTH, .03).at(0, 0, .09), back)
        for k in (-1, 1):
            m.join(pad(.07, .10, .17, CLOTH, .03).turned("z", 16*k).at(k*.19, .012, .09), back)
        m.join(tube([(x-.20, -.34, .71), (x-.22, -.43, .90), (x-.22, -.47, 1.24), (x+.22, -.47, 1.24), (x+.22, -.43, .90), (x+.20, -.34, .71)],
                    .017, STEEL, 8, .07))
        m.join(rod((x-.215, -.44, .96), (x+.215, -.44, .96), .014, STEEL, 8))
        m.join(box(.30, .02, .07, CLOTH, (x, -.475, 1.20), .006))
        # lap belt
        m.join(box(.20, .045, .012, YELLOW, (x+.16*-s, -.14, HIP+.003), 0))
        m.join(box(.06, .055, .022, STEEL, (x+.07*-s, -.14, HIP+.006), .004))
        m.join(box(.06, .02, .12, RED, (x+s*.235, -.18, .75), .004))
    # centre console between the seats
    m.join(span(-.075, .075, -.40, -.02, .70, .84, DARK, .025))
    if d == 0:
        m.join(span(-.055, .055, -.30, -.08, .838, .85, RUBBER, .004))
        m.join(ycyl(-.34, -.32, .03, .855, .016, RED, 10))
    return m


FRONT_TOP, REAR_TOP = .40, -.57


def post(s, front):
    z = CAGE_TOP-TUBE
    return [(s*.742, .58 if front else -.60, .36), (s*.742, .575 if front else -.60, 1.00), (s*.72, FRONT_TOP if front else REAR_TOP, z)]


def cage():
    m = Mesh()
    z = CAGE_TOP-TUBE
    d = detail()
    if d == 2:
        for s in (-1, 1):
            for front in (True, False):
                p = post(s, front)
                m.join(rod(p[0], p[2], TUBE, WHITE))
            m.join(rod((s*.72, FRONT_TOP, z), (s*.72, REAR_TOP, z), TUBE, WHITE))
            m.join(rod((s*.72, REAR_TOP, z), (s*.47, -1.52, .74), TUBE, WHITE))
        for y in (FRONT_TOP, REAR_TOP):
            m.join(rod((-.72, y, z), (.72, y, z), TUBE, WHITE))
        return m
    n = 8 if d == 0 else 6
    for s in (-1, 1):
        a, b = post(s, True), post(s, False)
        m.join(tube(a+b[::-1], TUBE, WHITE, n, .10))                                          # one bent tube each side
        for p in (a[0], b[0]):
            if d == 0:
                m.join(P.cyl(.04, .02, DARK, 12).at(p[0], p[1], .37))
        m.join(tube([(s*.72, REAR_TOP-.02, z-.02), (s*.66, -.80, 1.55), (s*.47, -1.52, .74)], TUBE*.9, WHITE, n, .12))
        m.join(rod((s*.742, .578, 1.0), (s*.735, .56, 1.0), TUBE, WHITE, n))
        # padded grip where a person takes hold to climb in
        m.join(rod((s*.74, .545, 1.14), (s*.733, .48, 1.40), TUBE+.006, RUBBER, n))
        m.join(span(*sorted((s*.70, s*.742)), .565, .60, .97, 1.01, WHITE))
        # low side bar behind the sitter
        m.join(rod((s*.742, -.60, .80), (s*.66, -.33, .72), .016, WHITE, 8))
    for y in (FRONT_TOP, REAR_TOP):
        m.join(rod((-.72, y, z), (.72, y, z), TUBE, WHITE, n))
    m.join(rod((-.74, -.60, .80), (.74, -.60, .80), TUBE*.8, WHITE, n))
    # the work lamp bar's housing, under the front cross bar
    m.join(span(-.40, .40, FRONT_TOP-.035, FRONT_TOP+.035, 1.745, 1.800, DARK, .012))
    for x in (-.30, .30):
        m.join(span(x-.02, x+.02, FRONT_TOP-.015, FRONT_TOP+.015, 1.795, z, DARK, .004))
    if fine():
        for x in np.linspace(-.40, .40, 5):
            m.join(span(x-.008, x+.008, FRONT_TOP+.030, FRONT_TOP+.046, 1.745, 1.800, DARK, .003))
        m.join(tube([(-.38, FRONT_TOP-.03, 1.775), (-.68, FRONT_TOP-.01, 1.795), (-.705, .45, 1.60), (-.72, .56, 1.05), (-.70, .58, .99)], .008, BLACK, 6, .06))
    # mirror
    m.join(tube([(-.737, .53, 1.20), (-.775, .55, 1.23)], .008, DARK, 6))
    m.join(span(-.80, -.755, .54, .56, 1.19, 1.31, DARK, .008))
    m.join(span(-.797, -.758, .536, .542, 1.20, 1.30, pal("#AEB6B8", .06, 1), 0))
    return m


def guards():
    m = Mesh()
    d = detail()
    prof = [(-.445, .865), (-.365, .955), (-.22, .993), (.22, .993), (.365, .955), (.445, .865)]
    for sx in (-1, 1):
        for sy in (-1, 1):
            y = sy*HY
            x0, x1 = sorted((sx*.50, sx*.805))
            some = prof if d < 2 else [prof[0], prof[2], prof[3], prof[5]]
            for (a, za), (b, zb) in zip(some, some[1:]):
                side = [(y+a, za), (y+b, zb), (y+b, zb+.014), (y+a, za+.014)]
                m.join(prism(side, x0, x1, WHITE))
                if d < 2:
                    e0, e1 = sorted((sx*.790, sx*.808))
                    m.join(prism([(y+a, za-.012), (y+b, zb-.012), (y+b, zb+.018), (y+a, za+.018)], e0, e1, RUBBER))
            if d == 2:
                continue
            if abs(y) > 0:
                m.join(span(*sorted((sx*.60, sx*.70)), y-.22, y+.22, 1.006, 1.010, GREEN, 0))
            for yy in (y-.17, y+.17):
                if sy > 0:
                    m.join(tube([(sx*.27, yy, .84), (sx*.30, yy, 1.03), (sx*.44, yy, 1.025), (sx*.70, yy, 1.012)], .012, DARK, 8, .05))
                else:
                    m.join(tube([(sx*.47, yy, .74), (sx*.474, yy, 1.02), (sx*.70, yy, 1.012)], .012, DARK, 8, .05))
            if fine():
                for yy in (y-.17, y+.17):
                    for x in (.56, .68):
                        m.join(P.cyl(.008, .006, STEEL, 6).at(sx*x, yy, 1.007))
    return m


def bed():
    m = Mesh()
    d = detail()
    m.join(span(-.455, .455, -1.56, -.72, BED-.022, BED, DECK, .004))
    z = .74
    ring = [(-.47, -.72, z), (.47, -.72, z), (.47, -1.565, z), (-.47, -1.565, z), (-.47, -.72, z)]
    for a, b in zip(ring, ring[1:]):
        m.join(rod(a, b, .018, GREY, 10))
    for x in (-.47, .47) if d < 2 else ():
        for y in (-.72, -1.14, -1.565):
            m.join(rod((x, y, BED-.03), (x, y, z), .016, GREY, 8))
    for s in (-1, 1):
        m.join(span(*sorted((s*.452, s*.478)), -1.565, -.72, BED-.07, BED+.004, WHITE, .006))
    m.join(span(-.47, .47, -1.575, -1.55, BED-.09, BED+.004, WHITE, .006))
    if d == 2:
        m.join(rod((.47, -1.565, z), (.47, -1.575, 1.835), .008, BLACK))
        return m
    # frame down to the chassis
    for s in (-1, 1):
        for y in (-.74, -1.50):
            m.join(rod((s*.17, y, .41), (s*.40, y, BED-.02), .022, DARK, 8))
        m.join(rod((s*.40, -1.54, BED-.04), (s*.40, -.70, BED-.04), .022, DARK, 8))
    for y in (-.74, -1.50):
        m.join(rod((-.44, y, BED-.04), (.44, y, BED-.04), .02, DARK, 8))
    # rear bumper, tow eyes
    m.join(tube([(-.40, -1.50, .47), (-.33, -1.545, .47), (.33, -1.545, .47), (.40, -1.50, .47)], .022, GREY, 10, .05))
    for s in (-1, 1):
        m.join(rod((s*.20, -1.48, .40), (s*.20, -1.54, .47), .018, DARK, 8))
        m.join(rod((s*.40, -1.50, .47), (s*.40, -1.52, BED-.06), .016, DARK, 8))
        m.join(eye((s*.12, -1.566, .47), "z", .022, RED))
        m.join(span(s*.12-.016, s*.12+.016, -1.551, -1.538, .46, .48, RED, 0))
        m.join(span(s*.34-.075, s*.34+.075, -1.588, -1.560, BED-.085, BED-.005, DARK, .008))  # tail lamp body
    if d == 2:
        return m
    # lashing points: rings on the rail and in the bed's corners
    for x in (-.47, .47):
        for y in (-.86, -1.42):
            m.join(eye((x, y, z+.026), "y"))                                      # edge on, clear of the tyres
    for x in (-.24, .24):
        m.join(eye((x, -.72, z+.026), "x"))
        m.join(eye((x, -1.565, z+.026), "x"))
    for x in (-.425, .425):
        for y in (-.74, -1.545):
            m.join(P.cyl(.03, .006, DARK, 10).at(x, y, BED))
    for x in (-.41, .41):                                                                     # where the crate goes
        m.join(span(x-.006, x+.006, BED_Y-.41, BED_Y+.41, BED, BED+.002, YELLOW, 0))
    if fine():
        m.join(text("1 CRATE 0.8 M", .035, GREEN, (0, -1.5765, BED-.045), "-y"))
    # whip aerial
    m.join(P.cyl(.028, .07, DARK, 12, bevel=.006).at(.47, -1.565, z+.01))
    if fine():
        m.join(P.lathe([(.016, 0), (.022, .012), (.012, .024), (.020, .036), (.010, .05)], BLACK, 10).at(.47, -1.565, z+.08))
    m.join(rod((.47, -1.565, z+.08), (.47, -1.575, 1.835), .0055, BLACK, 6))
    m.join(P.lathe([(0, -.012), (.011, 0), (0, .012)], RED, 8).at(.47, -1.575, 1.836))
    return m


# ---------------------------------------------------------------- separate parts
def wheel_normal():
    a = math.radians(TILT)
    return np.array((0, -math.sin(a), math.cos(a)))


def steering_wheel():
    """In its own axes: the ring in XY, turning about Z. The node is tipped towards the driver after export."""
    m = Mesh()
    d = detail()
    n = (40, 16, 8)[d]
    t = .017
    m.join(P.lathe([(WHEEL_R+t*math.cos(a), t*math.sin(a)) for a in np.linspace(0, 2*math.pi, (9, 6, 4)[d])], BLACK, n))
    for a in (0, 180, 270):
        c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
        m.join(rod((0, 0, -.022), (WHEEL_R*c, WHEEL_R*s, 0), .012, STEEL, 8))
    m.join(P.cyl(.042, .035, DARK, (24, 10, 6)[d], bevel=.008).at(z=-.038))
    if d == 0:
        m.join(P.cyl(.024, .006, GREEN, 16).at(z=-.003))
        for a in (28, 152):
            c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
            m.join(P.cyl(.022, .02, RUBBER, 10, bevel=.006).at(WHEEL_R*c, WHEEL_R*s, -.01))
    return m


def screen_frame():
    """Centre, up and normal of the live display."""
    c = np.array((-SEAT_X, .505, 1.135))
    a = math.radians(18)
    n = np.array((0, -math.cos(a), math.sin(a)))
    up = np.array((0, math.sin(a), math.cos(a)))
    return c, up, n


def screen():
    c, up, _ = screen_frame()
    right = np.array((1.0, 0, 0))
    w, h = .22, .12
    v = [c+right*a*w/2+up*b*h/2 for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    return Mesh().add(v, [(0, 1, 2, 3)], "screen")


def lamp_head():
    m = Mesh()
    for s in (-1, 1):
        m.join(P.cyl(.058, .008, "light", (20, 12, 6)[detail()]).turned("x", -90).at(s*.189, 1.5455, .72))
    return m


def lamp_bar():
    m = Mesh()
    for x in (-.30, -.10, .10, .30):
        m.join(span(x-.085, x+.085, FRONT_TOP+.035, FRONT_TOP+.043, 1.752, 1.793, "light", 0))
    return m


def lamp_tail():
    m = Mesh()
    for s in (-1, 1):
        m.join(span(s*.34-.060, s*.34+.060, -1.595, -1.587, BED-.07, BED-.02, "lightred", .002))
    return m


# ---------------------------------------------------------------- assembly and export
def parts():
    """name, pivot in build axes, mesh relative to the pivot."""
    body = Mesh()
    for f in (chassis, battery, tunnel, nose, dash, seats, cage, guards, bed):
        body.join(f())
    out = [("body", (0, 0, 0), body)]
    w = wheel()
    for name, (sx, sy) in CORNERS.items():
        out.append(("wheel_"+name, (sx*HX, sy*HY, R), w if sx > 0 else w.mirrored()))
    for name, (sx, sy) in CORNERS.items():
        p = (sx*ARM_X, sy*HY, R)
        out.append(("arm_"+name, p, arm(sx, sy).at(*np.negative(p))))
    out.append(("steering_wheel", WHEEL_C, steering_wheel()))
    for name, f in (("lamp_head", lamp_head), ("lamp_bar", lamp_bar), ("lamp_tail", lamp_tail), ("screen", screen)):
        mesh = f()
        at = mesh.bounds()
        c = tuple(np.round((at[0]+at[1])/2, 4))
        out.append((name, c, mesh.at(*np.negative(c))))
    return out


def patch(path, rotations):
    """Gives nodes a rotation in an exported .glb."""
    data = Path(path).read_bytes()
    n = struct.unpack("<I", data[12:16])[0]
    j = json.loads(data[20:20+n])
    for node in j["nodes"]:
        if node.get("name") in rotations:
            node["rotation"] = rotations[node["name"]]
    text_ = json.dumps(j, separators=(",", ":")).encode()
    text_ += b" "*(-len(text_) % 4)
    rest = data[20+n:]
    head = struct.pack("<4sII", b"glTF", 2, 20+len(text_)+len(rest))
    Path(path).write_bytes(head+struct.pack("<I4s", len(text_), b"JSON")+text_+rest)


def info():
    nw = wheel_normal()
    c = np.array(WHEEL_C)
    right = np.array((1.0, 0, 0))
    up = np.cross(nw, right)
    # hands at ten and two
    hands = [g(c+WHEEL_R*(right*math.sin(math.radians(a))+up*math.cos(math.radians(a)))) for a in (-70, 70)]
    wheels = [{"name": "wheel_"+k, "hub": g((sx*HX, sy*HY, R)), "radius": R, "width": W, "steers": sy > 0} for k, (sx, sy) in CORNERS.items()]
    seats_ = [{"name": n, "pos": g((s*SEAT_X, SEAT_Y, HIP)), "faces": [0, 0, -1], "floor": round(FLOOR, 3)}
              for n, s in (("seat_driver", -1), ("seat_passenger", 1))]
    head = [{"name": "head_"+k, "pos": g((s*.189, 1.556, .72)), "dir": [0, 0, -1], "kind": "head"} for k, s in (("l", -1), ("r", 1))]
    bar = [{"name": "bar", "pos": g((0, FRONT_TOP+.046, 1.772)), "dir": g(np.array((0, 1, -.12))/math.hypot(1, .12)), "kind": "bar"}]
    tail = [{"name": "tail_"+k, "pos": g((s*.34, -1.597, BED-.045)), "dir": [0, 0, 1], "kind": "tail"} for k, s in (("l", -1), ("r", 1))]
    def solid(x0, x1, y0, y1, z0, z1):
        return {"pos": g(((x0+x1)/2, (y0+y1)/2, (z0+z1)/2)), "half": [round((x1-x0)/2, 3), round((z1-z0)/2, 3), round((y1-y0)/2, 3)]}
    solids = [
        solid(-.77, .77, -.62, .52, .34, .80),                    # floor, sills and battery
        solid(-.34, .34, .62, 1.59, .34, .98),                    # nose
        solid(-.76, .76, .52, .62, .34, 1.04),                    # dash
        solid(-.57, .57, -.50, -.30, .78, 1.26),                  # seat backs
        solid(-.77, -.70, .38, .62, .34, 1.85),                   # front cage posts
        solid(.70, .77, .38, .62, .34, 1.85),
        solid(-.77, .77, -.64, -.54, .78, 1.85),                  # rear hoop
        solid(-.50, .50, -1.60, -.64, .34, .76),                  # bed
    ]
    angle = lambda t: round(math.asin(t/(HX-ARM_X)), 4)
    return {
        "name": "Cob", "maker": "Dray & Sons",
        "seats": seats_, "wheels": wheels,
        "steering": {"pos": g(c), "axis": g(nw), "node": "steering_wheel", "local_axis": [0, 1, 0]},
        "hands": hands,
        "lamps": head+bar+tail,
        "crates": [{"pos": g((0, BED_Y, BED)), "size": CRATE}],
        "solids": solids,
        "steer_max_deg": STEER,
        "suspension": {"up": TRAVEL_UP, "down": TRAVEL_DOWN,
                       "arms": [{"name": "arm_"+k, "pivot": g((sx*ARM_X, sy*HY, R)), "wheel": "wheel_"+k,
                                 "turn_up": sx*angle(TRAVEL_UP), "turn_down": -sx*angle(TRAVEL_DOWN)}   # radians about +Z
                                for k, (sx, sy) in CORNERS.items()]},
    }


def export(out):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    half = math.radians(TILT)/2
    counts = {}
    lo, hi = np.full(3, 1e9), np.full(3, -1e9)
    for lod in (0, 1, 2):
        set_lod(lod)
        set_round(.65)
        ship = Ship("cob", "Dray & Sons", length=3.2, ground=0)
        made = []
        for name, pivot, mesh in parts():
            p = ship.part(name, pivot)
            p.join(mesh)
            made.append(p)
            if lod == 0:
                q = mesh
                if name == "steering_wheel":
                    q = mesh.turned("x", TILT)
                a, b = q.bounds()
                lo, hi = np.minimum(lo, a+pivot), np.maximum(hi, b+pivot)
        bpy.ops.wm.read_factory_settings(use_empty=True)
        tmp = tempfile.mkdtemp()
        path = out / f"cob_lod{lod}.glb"
        ship._write(bpy, made, str(path), tmp, False, lod)
        patch(path, {"steering_wheel": [round(math.sin(half), 6), 0, 0, round(math.cos(half), 6)]})
        shutil.rmtree(tmp, ignore_errors=True)
        counts[lod] = sum(p.tris() for p in made)
        print(f"lod{lod}: {counts[lod]} triangles, {path.stat().st_size//1024} kB", {p.name: p.tris() for p in made} if lod == 0 else "")
    set_lod(0)
    data = info()
    a, b = g(lo), g(hi)
    data["bounds"] = {"min": [min(x, y) for x, y in zip(a, b)], "max": [max(x, y) for x, y in zip(a, b)]}
    rows = []
    for k, v in data.items():
        if isinstance(v, list) and v and isinstance(v[0], dict):
            rows.append(f' {json.dumps(k)}: [\n  '+",\n  ".join(json.dumps(i) for i in v)+"\n ]")
        else:
            rows.append(f" {json.dumps(k)}: {json.dumps(v)}")
    (out / "cob.json").write_text("{\n"+",\n".join(rows)+"\n}\n")
    print("bounds", data["bounds"])


if __name__ == "__main__":
    i = sys.argv.index("--out")+1 if "--out" in sys.argv else 0
    export(sys.argv[i] if i else ROOT / "client/assets/vehicles/cob")
