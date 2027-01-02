"""A small closed bay of a hangar array, for ships up to 24 m long. See docs/HANGARS.md.

Columns stand every 6.6 m down both sides, so a side is five bays long inside and out: the high windows you see from the floor are
the ones you see from space. The ship has |x| < 10.5 to itself. Everything that stands on the floor keeps to the strips beside it.
"""
import math

import numpy as np

from ..kit.mesh import Mesh, rx, ry, rz, smooth_path
from ..kit.place import Place
from ..kit.screens import page
from ..kits import concourse
from ..kits import hullwork as hw
from ..kits import props as pp
from ..kits.hangar import KIT as HANGAR
from ..kits.station import KIT as STATION, truss
from . import bay_parts as bp

B = bp.Bay(x=14.0, z=16.5, h=10.4, door_w=10.5, door_h=8.0, leaves=3, first=9, last=24, ship=(17, 6, 24), seconds=9.0, desk=(-11.2, 2.0))
P, SP, EP = 3.2, 2 * B.z / 10, 2 * B.x / 9   # a panel's height, and its width on the sides and the ends
COLUMNS = (-16.15, -9.9, -3.3, 3.3, 9.9, 16.15)
LIT = (0, 1, 3)                              # bays of each side with windows. Outside, the number is on bay 2 and a heat panel on 4
FRAME = 0.6                                  # width of the yellow frame
TOP = B.h + 1.0                              # the roof outside
WAYS_OUT = [((-B.door_w - FRAME, -0.05, B.front + 0.2), (B.door_w + FRAME, B.door_h + FRAME, -B.z - 0.4))]  # the door's glass leaves pass one another


def column(m):
    """Wall column up to the roof, 0.52 m deep, with a striped crash guard. Back at z = 0."""
    for z in (0.03, 0.47):
        m.box("wall_panel", (0.42, B.h, 0.04), (0, B.h / 2, z), bevel=0.004)
    m.box("wall_panel", (0.04, B.h, 0.42), (0, B.h / 2, 0.25), bevel=0)
    for y in (2.4, 4.4, 7.0, 9.0):
        m.box("wall_panel", (0.4, 0.04, 0.41), (0, y, 0.25), bevel=0)
    m.box("steel_dark", (0.66, 0.04, 0.58), (0, 0.02, 0.28), bevel=0.004)
    for x in (-0.27, 0.27):
        for z in (0.08, 0.5):
            m.cyl("steel", 0.026, 0.03, (x, 0.04, z), seg=6)
    for x in (-0.225, 0.225):
        m.slab("yellow", x - 0.02, x + 0.02, 0.04, 1.2, 0.0, 0.52, bevel=0.004)
    m.slab("yellow", -0.24, 0.24, 0.04, 1.2, 0.49, 0.525, bevel=0.004)
    for i in range(4):
        y = 0.16 + 0.28 * i
        m.prism("black", [(-0.24, -y), (-0.24, -y - 0.12), (0.24, -y - 0.26), (0.24, -y - 0.14)], 0.001, (0, 0, 0.5255), rx(90), bottom=False)
    m.collide((0.46, B.h, 0.52), (0, B.h / 2, 0.26))
    return m


def short_panel(m, x, y, w, h):
    """Pressed panel over the door, as wide and high as is left there. Faces +Z at z = 0."""
    a, c = w / 2 - 0.008, h / 2 - 0.008
    m.slab("hangar_panel", x - a, x + a, y - c, y + c, -0.06, -0.022, bevel=0, color=0.9)
    for x0, x1, y0, y1 in ((-a, a, c - 0.2, c), (-a, a, -c, -c + 0.2), (-a, -a + 0.2, -c + 0.2, c - 0.2), (a - 0.2, a, -c + 0.2, c - 0.2), (-0.1, 0.1, -c + 0.2, c - 0.2)):
        m.slab("hangar_panel", x + x0, x + x1, y + y0, y + y1, -0.024, 0, bevel=0)
    for dx in (-a + 0.1, 0, a - 0.1):
        for dy in (-c + 0.1, c - 0.1):
            m.cyl("steel", 0.02, 0.007, (x + dx, y + dy, 0), rx(90), seg=6)


def room(p, g):
    m, b = Mesh(), B
    w, lift = concourse.DOOR_W / 2, concourse.DOOR_H
    m.slab("floor_polished", -b.x - 0.1, b.x + 0.1, -0.4, 0, -b.z, b.z + 0.1, bevel=0)
    m.slab("wall_panel_dark", -b.x - 0.3, b.x + 0.3, b.h, b.h + 0.1, b.front + 0.4, b.z + 0.3, bevel=0, color=0.75)

    def panel(c, yaw, wide, bay, j):
        u = g.random()
        n = "hg_panel_low" if j == 0 else "hg_panel_vent" if u < 0.2 and j == 1 and bay is None else "hg_panel"
        if j == 2 and bay is not None:
            n = "hg_window" if bay in LIT else "hg_panel_vent" if bay == 4 else n
        t = 0.66 if g.random() < 0.16 else 0.86 + 0.14 * g.random()
        p.put(n, c, yaw, (wide / P, 1, 1), None if n == "hg_window" else t, solid=False)
        if n != "hg_window":
            p.put(n + "_rivets", c, yaw, (wide / P, 1, 1), t, solid=False)
    for j in range(3):
        y = P * (j + 0.5)
        for i in range(10):
            for s in (-1, 1):
                panel((s * b.x, y, -b.z + SP * (i + 0.5)), -90 * s, SP, i // 2, j)
        for i in range(9):
            if (i, j) != (4, 0):
                panel((-b.x + EP * (i + 0.5), y, b.z), 180, EP, None, j)
        for s in (-1, 1):
            a = b.door_w + FRAME - 0.02
            panel((s * (a + b.x) / 2, y, -b.z), 0, b.x - a, None, j)
    # the panel with the lift's door in it, in two sides and a head, with the painted dado run on to the lift's frame
    for s in (-1, 1):
        for mat, hi, d in (("hangar_panel", P, -0.1), ("blue_grey", 0.98, 0.0), ("yellow", 1.025, 0.0), ("rubber", 0.66, 0.0)):
            lo = {"yellow": 0.98, "rubber": 0.5}.get(mat, 0)
            out = {"hangar_panel": 0, "blue_grey": 0.004, "yellow": 0.0045, "rubber": 0.055}[mat]
            m.slab(mat, *sorted((s * (w if mat == "hangar_panel" else w + 0.12), s * EP / 2)), lo, hi, b.z - out, b.z - d, bevel=0)
    m.slab("hangar_panel", -w, w, lift, P, b.z, b.z + 0.1, bevel=0)
    # over the door
    q = Mesh()
    for i in range(6):
        short_panel(q, (i - 2.5) * 3.7, (b.door_h + FRAME + b.h) / 2, 3.7, b.h - b.door_h - FRAME)
    m.merge(q, (0, 0, -b.z))
    # dark band under the roof, skirting, and one sheet behind the joints of every wall
    for s in (-1, 1):
        m.slab("wall_panel_dark", *sorted((s * (b.x - 0.02), s * (b.x + 0.06))), 3 * P, b.h, -b.z, b.z, bevel=0)
        m.slab("steel_dark", *sorted((s * (b.x + 0.07), s * (b.x + 0.13))), -0.1, b.h + 0.05, b.front + 0.3, b.z + 0.13, bevel=0)
        m.slab("steel_dark", *sorted((s * w, s * (b.x + 0.1))), -0.1, b.h + 0.05, b.z + 0.07, b.z + 0.13, bevel=0)
        m.slab("steel_dark", *sorted((s * (b.door_w + 0.02), s * (b.x + 0.1))), -0.1, b.h + 0.05, -b.z - 0.13, -b.z - 0.07, bevel=0)
        m.slab("wall_panel_dark", *sorted((s * (b.door_w + FRAME), s * b.x)), 3 * P, b.h, -b.z - 0.06, -b.z + 0.02, bevel=0)
        m.slab("rubber", *sorted((s * (b.x - 0.03), s * b.x)), -0.01, 0.2, -b.z, b.z, bevel=0)
        m.slab("rubber", *sorted((s * (w + 0.12), s * b.x)), -0.01, 0.2, b.z - 0.03, b.z, bevel=0)
        m.slab("rubber", *sorted((s * (b.door_w + FRAME), s * b.x)), -0.01, 0.2, -b.z, -b.z + 0.03, bevel=0)
        # where the leaves go: lined, with a lamp strip in its roof, for people can walk in
        m.slab("wall_panel_dark", *sorted((s * b.door_w, s * (b.jamb + 0.02))), -0.1, b.h, b.front + 0.3, b.front + 0.34, bevel=0)
        m.slab("wall_panel_dark", *sorted((s * (b.jamb - 0.04), s * (b.jamb + 0.02))), -0.1, b.h, b.front + 0.3, -b.z - 0.07, bevel=0)
        m.box("lamp_cool", (1.6, 0.02, 0.06), (s * (b.door_w + b.jamb) / 2, b.door_h + 0.05, (b.front + 0.3 - b.z) / 2), bevel=0)
    m.slab("steel_dark", -w, w, lift + 0.1, b.h + 0.05, b.z + 0.1, b.z + 0.13, bevel=0)
    m.slab("wall_panel_dark", -b.x, b.x, 3 * P, b.h, b.z - 0.02, b.z + 0.06, bevel=0)
    m.slab("steel_dark", -b.door_w, b.door_w, b.door_h + 0.06, b.h + 0.05, -b.z - 0.13, -b.z - 0.07, bevel=0)
    m.slab("steel_dark", -b.jamb, b.jamb, b.door_h + 0.06, b.door_h + 0.14, b.front + 0.3, -b.z - 0.07, bevel=0)
    m.slab("steel_dark", -1.3, 1.3, -0.24, -0.16, b.z + 0.1, b.z + 3.2, bevel=0)  # under the lift's car, whose floor has no underside of its own
    p.own_mesh("shell", m, indoors=True)
    c = column(Mesh())
    q = Mesh()
    for s in (-1, 1):
        for z in COLUMNS:
            q.merge(c, (s * b.x, 0, z), ry(-90 * s))
    p.own_mesh("columns", q)


def roof(p):
    """Trusses on the columns, purlins, rows of lamps, and the runs of pipe and duct along the walls."""
    r, b = Mesh(), B
    t = truss(Mesh(), 2 * b.x, 0.86, chord=0.14, web=0.07, bays=16)
    for z in COLUMNS[1:-1]:
        r.merge(t, (0, b.h - 0.06, z))
        for s in (-1, 1):  # knees from the columns
            r.beam("wall_panel", (s * (b.x - 0.5), 8.2, z), (s * (b.x - 1.7), b.h - 0.85, z), 0.12)
    for i in range(9):
        r.box("steel_dark", (0.1, 0.14, 2 * b.z), (-12 + 3 * i, b.h - 0.07, 0), bevel=0)
    for k in (0, 2, 4):  # wind bracing
        z0, z1 = COLUMNS[k], COLUMNS[k + 1]
        for s in (-1, 1):
            r.beam("steel_dark", (s * 13.5, b.h - 0.8, z0), (s * 0.2, b.h - 0.8, z1), 0.07)
    lamp = STATION.pieces["st_lamp_panel"]
    for x in (-9.6, -3.2, 3.2, 9.6):
        r.box("steel_dark", (0.12, 0.1, 2 * b.z), (x, 9.56, 0), bevel=0)
        for i in range(10):
            r.merge(lamp, (x, 9.42, -b.z + SP * (i + 0.5)), scale=(1.25, 1, 1.15))
    for x, y, rad, mat in ((-6.4, 9.72, 0.09, "red"), (-6.1, 9.7, 0.05, "steel"), (6.3, 9.74, 0.11, "steel_bright"), (6.6, 9.7, 0.05, "yellow")):
        r.rod(mat, (x, y, -b.z), (x, y, b.z), rad, seg=10)
        for s in (-1, 1):
            r.cyl("steel_dark", rad + 0.06, 0.04, (x, y, s * b.z), rx(-90 * s), seg=14)
    # duct: down the -X side on the faces of the columns, round the corner, and into the air plant on the back wall
    dx, dz, y = -b.x + 0.95, b.z - 0.58, 6.0
    turn = [(dx + 0.95 * (1 - math.cos(a)), y, dz - 0.95 + 0.95 * math.sin(a)) for a in np.linspace(0, math.pi / 2, 9)]
    r.tube("steel_bright", [(dx, y, -b.z), (dx, y, 0)] + turn + [(11.7, y, dz)], 0.36, 18, caps=False)
    r.cyl("steel_dark", 0.5, 0.05, (dx, y, -b.z), rx(90), seg=24, bevel=0.01)
    for z in np.arange(-15.2, 14.5, 1.85):
        r.rod("steel", (dx, y, z - 0.03), (dx, y, z + 0.03), 0.385, seg=18, caps=True)
    for x in np.arange(-11.6, 11.6, 1.93):
        r.rod("steel", (x - 0.03, y, dz), (x + 0.03, y, dz), 0.385, seg=18, caps=True)
        r.box("steel_dark", (0.06, 0.06, 0.24), (x, y, b.z - 0.11), bevel=0)
    for z in COLUMNS[1:-1]:  # brackets on the columns, and grilles that blow down between them
        r.box("steel_dark", (0.95, 0.06, 0.1), (-b.x + 0.96, y - 0.4, z), bevel=0)
        r.box("steel_dark", (0.06, 0.4, 0.1), (-b.x + 0.53, y - 0.25, z), bevel=0)
        r.box("steel_bright", (0.5, 0.24, 0.9), (dx, y - 0.38, z + 3.0), bevel=0.01)
        for k in range(5):
            r.box("black", (0.42, 0.004, 0.1), (dx, y - 0.501, z + 2.68 + 0.16 * k), bevel=0)
    r.box("wall_panel", (1.7, 1.5, 0.95), (12.35, y, b.z - 0.475), bevel=0.02)
    r.box("black", (1.3, 0.95, 0.01), (12.35, y + 0.1, b.z - 0.952), bevel=0)
    for k in range(9):
        r.box("steel_satin", (1.3, 0.08, 0.006), (12.35, y - 0.3 + 0.1 * k, b.z - 0.965), rx(35), bevel=0)
    r.box("yellow", (0.5, 0.1, 0.004), (12.0, y - 0.56, b.z - 0.952), bevel=0)
    for x in (11.7, 13.0):
        r.beam("steel_dark", (x, y - 0.74, b.z - 0.8), (x, y - 1.5, b.z - 0.02), 0.07)
    # pipes: down the +X side, clipped to the columns
    for dy, rad, mat in ((0, 0.07, "red"), (0.24, 0.05, "steel"), (0.42, 0.05, "steel"), (0.58, 0.035, "yellow")):
        r.rod(mat, (b.x - 0.66, 4.5 + dy, -b.z), (b.x - 0.66, 4.5 + dy, b.z), rad, seg=8)
    for z in COLUMNS:
        r.box("steel_dark", (0.05, 0.85, 0.08), (b.x - 0.55, 4.79, z), bevel=0)
    for s in (-1, 1):
        r.box("steel_dark", (0.3, 0.95, 0.05), (b.x - 0.66, 4.79, s * (b.z - 0.02)), bevel=0.01)
    # hoist: a rail over the work on the +X side, hung from the trusses, with its trolley, chain and hook
    hx = 12.1
    r.box("yellow", (0.2, 0.03, 13.6), (hx, 8.95, 0), bevel=0)
    r.box("yellow", (0.2, 0.03, 13.6), (hx, 8.69, 0), bevel=0)
    r.box("yellow", (0.03, 0.26, 13.6), (hx, 8.82, 0), bevel=0)
    for z in COLUMNS[2:4]:
        r.box("steel_dark", (0.16, 0.56, 0.1), (hx, 9.24, z), bevel=0)
    for z in (-6.78, 6.78):
        r.box("red", (0.26, 0.34, 0.05), (hx, 8.82, z), bevel=0.01)
        r.beam("steel_dark", (hx, 8.96, z * 0.985), (hx, b.h - 0.75, math.copysign(9.9, z)), 0.07)
    tz = -5.6
    for s in (-1, 1):
        r.box("steel_dark", (0.03, 0.42, 0.5), (hx + 0.12 * s, 8.66, tz), bevel=0.01)
        for d in (-0.15, 0.15):
            r.rod("steel", (hx + 0.1 * s, 8.76, tz + d), (hx + 0.02 * s, 8.76, tz + d), 0.06, seg=12)
    r.box("yellow", (0.4, 0.42, 0.62), (hx, 8.3, tz), bevel=0.04)
    r.rod("steel_dark", (hx, 8.3, tz + 0.3), (hx, 8.3, tz + 0.55), 0.15, seg=16)
    r.text("black", "SAFE LOAD 2 T", 0.07, (hx - 0.202, 8.3, tz), ry(-90), 0.001)
    for d in (-0.05, 0.05):
        r.rod("steel_dark", (hx, 8.1, tz + d), (hx, 5.3, tz + d), 0.012, seg=5)
    r.box("yellow", (0.16, 0.3, 0.2), (hx, 5.2, tz), bevel=0.03)
    a = np.linspace(-0.3, 3.7, 12)
    r.tube("steel_dark", np.column_stack([hx + 0 * a, 4.84 + 0.11 * np.sin(a), tz + 0.11 * np.cos(a)]), 0.026, 7)
    r.rod("steel_dark", (hx, 4.94, tz), (hx, 5.08, tz), 0.028)
    p.own_mesh("roof", r)


def board(m, w, h, at, rot):
    """A black sign board in a steel frame. Lettering goes 0.062 m off the wall."""
    q = Mesh()
    q.box("steel_dark", (w + 0.16, h + 0.16, 0.04), (0, 0, 0.02), bevel=0.01)
    q.box("black", (w, h, 0.02), (0, 0, 0.05), bevel=0.004)
    m.merge(q, at, rot)


def markings(p):
    m, b, flat = Mesh(), B, rx(-90)
    line = lambda x0, x1, z0, z1, mat="yellow", c=0.9: m.slab(mat, x0, x1, 0.001, 0.007, z0, z1, bevel=0, color=c)
    # the ship's box, dashed down its middle as the line to come in on, with a bar where the nose stops
    for s in (-1, 1):
        line(*sorted((s * 10.2, s * 10.35)), -14.9, 12.6 if s > 0 else 12.2)
        for z, d in ((-12.2, 1), (12.2, -1)):  # corners of the largest ship
            line(*sorted((s * 8.5, s * 7.0)), *sorted((z, z + 0.12 * d)), "paint_white", 0.8)
            line(*sorted((s * 8.5, s * 8.38)), *sorted((z + 0.12 * d, z + 1.5 * d)), "paint_white", 0.8)
    line(-5.5, -0.85, 12.6, 12.75)
    bp.freight(m, -9.0, 13.8, 3.5, 1.6, 0.12, 0.95)
    line(0.85, 10.35, 12.6, 12.75)
    for z in np.arange(-14.2, 9.5, 2.4):
        line(-0.09, 0.09, z, z + 1.4)
    line(-1.1, 1.1, -11.7, -11.5)
    m.text("yellow", "NOSE", 0.42, (1.85, 0.002, -11.4), flat, 0.005, color=0.9)
    # door sweep: a striped band and the words, to be read from the room
    for i in range(21):
        x = -10.5 + i
        m.prism("yellow" if i % 2 else "black", [(x + 0.4, -16.1), (min(x + 1.4, 10.5), -16.1), (min(x + 1.0, 10.5), -15.4), (x, -15.4)], 0.006, (0, 0.001, 0), bottom=False)
    for s in (-1, 1):
        m.text("yellow", "KEEP CLEAR OF DOOR", 0.5, (s * 5.6, 0.002, -14.5), flat, 0.005, color=0.9)
    # the way on foot from the lift to the desk, edged in white
    for x0, x1, z0, z1 in ((-5.4, -0.9, 14.15, 14.25), (-5.4, -0.9, 13.05, 13.15)):
        line(x0, x1, z0, z1, "paint_white", 0.8)
    for k in range(7):  # and striped where it crosses out from the lift
        line(-0.75 + 0.22 * k, -0.64 + 0.22 * k, 14.6, 15.9, "paint_white", 0.8)
    for z in (1.1, 2.9):  # where to stand at the desk
        line(-10.9, -9.7, z - 0.05, z + 0.05, "paint_white", 0.8)
    line(-9.8, -9.7, 1.15, 2.85, "paint_white", 0.8)
    bp.numbered(p, b, False, "yellow", "{}", 2.2, (0, 0.002, b.z - 4.3), flat, 0.005, color=0.9)
    # where the engine stand goes
    for z in (-9.1, -4.1):
        line(10.8, 13.4, z - 0.05, z + 0.05)
    line(10.75, 10.85, -9.15, -4.05)
    # frame round the door
    w, h = b.door_w, b.door_h
    for s in (-1, 1):
        m.slab("yellow", *sorted((s * w, s * (w + FRAME))), 0, h + FRAME, -b.z - 0.42, -b.z + 0.3, bevel=0.03)
        p.collide((FRAME, h, 0.72), (s * (w + FRAME / 2), h / 2, -b.z - 0.06))
        for k in range(7):
            m.box("black", (0.44, 0.15, 0.006), (s * (w + FRAME / 2), 0.6 + 0.3 * k, -b.z + 0.302), rz(38 * s), bevel=0)
        m.cyl("steel_dark", 0.14, 0.1, (s * (w + FRAME / 2), h + FRAME, -b.z + 0.1), seg=12)
        m.sphere("lamp_amber", 0.13, (s * (w + FRAME / 2), h + FRAME + 0.13, -b.z + 0.1), seg=12, rings=8)
        for y in (2.9, 5.6):
            m.box("yellow", (0.24, 0.26, 0.5), (s * (w + FRAME + 0.1), y, -b.z + 0.05), bevel=0.02)
        for i in range(7):
            m.box("black", (0.44, 0.15, 0.006), (s * (w - 0.5 - 0.66 * i), h + FRAME / 2, -b.z + 0.302), rz(38 * s), bevel=0)
    m.slab("yellow", -w, w, h, h + FRAME, -b.z - 0.42, -b.z + 0.3, bevel=0.03)
    m.text("black", "KEEP CLEAR OF DOOR SWEEP", 0.32, (0, h + 0.14, -b.z + 0.3), depth=0.006, track=0.05)
    m.slab("steel", -b.jamb, b.jamb, -0.3, 0.014, b.front + 0.02, -b.z, bevel=0)
    for i in range(b.leaves):
        z = -b.z - 0.65 - 0.5 * i
        m.slab("black", -b.jamb + 0.05, b.jamb - 0.05, 0.014, 0.018, z - 0.07, z + 0.07, bevel=0)
    # boards: the bay's name over the door, its number by the lift, and what fits in here
    face, back = -b.z, ry(180)
    board(m, 5.6, 1.15, (0, 9.45, face), np.eye(3))
    bp.numbered(p, b, False, "sign_ink", b.say, 0.72, (0, 9.1, face + 0.062), depth=0.0, track=0.06)
    for s in (-1, 1):
        bp.numbered(p, b, False, "steel_dark", "{}", 2.1, (s * 7.8, 3.3, b.z - 0.012), back, 0.02)
    # the lift stands out from right across the floor: a painted surround, and a canopy with a lamp in it
    for x0, x1, y0, y1 in ((-2.3, -1.5, 1.03, 4.3), (1.5, 2.3, 1.03, 4.3), (-1.5, 1.5, 3.25, 4.3)):
        m.slab("yellow", x0, x1, y0, y1, b.z - 0.012, b.z, bevel=0, color=0.9)
    m.text("black", "LIFT", 0.62, (0, 3.48, b.z - 0.012), back, 0.006, track=0.12)
    m.box("steel_dark", (3.0, 0.14, 1.0), (0, 3.1, b.z - 0.5), bevel=0.02)
    m.box("yellow", (3.02, 0.06, 0.03), (0, 3.1, b.z - 1.005), bevel=0.004)
    m.box("lamp_cool", (2.4, 0.02, 0.3), (0, 3.025, b.z - 0.55), bevel=0)
    for s in (-1, 1):
        m.beam("steel_dark", (s * 1.4, 3.16, b.z - 0.9), (s * 1.4, 3.95, b.z - 0.02), 0.05)
    board(m, 2.7, 1.5, (-6.2, 2.15, b.z), back)
    at = b.z - 0.062
    m.box("yellow", (2.7, 0.05, 0.004), (-6.2, 2.47, at + 0.001), bevel=0)
    m.text("sign_ink", "LARGEST SHIP", 0.2, (-6.2, 2.6, at), back, 0.0, track=0.04)
    for k, (word, size) in enumerate((("LONG", "24 M"), ("WIDE", "17 M"), ("HIGH", "6 M"))):
        m.text("sign_ink", word, 0.16, (-5.05, 2.2 - 0.3 * k, at), back, 0.0, align="l")
        m.text("sign_amber", size, 0.16, (-7.35, 2.2 - 0.3 * k, at), back, 0.0, align="r")
    p.own_mesh("markings", m, indoors=True)


def leaf(i, w, h):
    """A glazed leaf: stout frame, two lights, a striped kick plate with its rollers, a grab bar, a seal on the meeting edge."""
    m, e = Mesh(), 0.26
    for x in (-1, 1):
        m.box("steel", (e, h, 0.2), (x * (w - e) / 2, h / 2, 0), bevel=0.02)
    for y0, y1 in ((0.0, 0.7), (3.75, 4.0), (h - 0.26, h)):
        m.slab("steel", -w / 2 + e - 0.01, w / 2 - e + 0.01, y0, y1, -0.09, 0.09, bevel=0.012)
    for y0, y1 in ((0.69, 3.76), (3.99, h - 0.25)):
        m.slab("glass", -w / 2 + e - 0.01, w / 2 - e + 0.01, y0, y1, -0.02, 0.02, bevel=0)
        for s in (-1, 1):  # glazing beads
            for y in (y0 + 0.03, y1 - 0.03):
                m.box("steel_dark", (w - 2 * e, 0.05, 0.03), (0, y, 0.035 * s), bevel=0)
            for x in (-1, 1):
                m.box("steel_dark", (0.05, y1 - y0, 0.03), (x * (w / 2 - e - 0.025), (y0 + y1) / 2, 0.035 * s), bevel=0)
    n = 8
    for s in (-1, 1):
        for k in range(n):
            u = (w - 2 * e - 0.04) / n
            x = -w / 2 + e + 0.02 + u * (k + 0.5)
            m.box("yellow" if (k + i) % 2 else "black", (u, 0.2, 0.006), (x, 0.3, 0.092 * s), bevel=0)
    for x in (-w * 0.3, w * 0.3):
        m.rod("steel_dark", (x - 0.06, 0.07, 0), (x + 0.06, 0.07, 0), 0.07, seg=12)
    side = 1 if i <= B.leaves else -1  # which way the middle of the door is
    x = side * (w / 2 - e / 2)
    m.tube("yellow", [(x, 1.0, 0.09), (x, 1.0, 0.15), (x, 1.03, 0.17), (x, 1.57, 0.17), (x, 1.6, 0.15), (x, 1.6, 0.09)], 0.018, 8)
    if i % B.leaves == 1:
        m.box("rubber", (0.05, h, 0.12), (side * (w / 2 - 0.02), h / 2, 0), bevel=0.01)
    m.text("steel_dark", str(i), 0.26, (-side * (w / 2 - e / 2), 1.2, 0.1), depth=0.003)
    return m


def hull(p):
    """The outside, |x| < 15, y -1.6 to 11.4, z -18.7 to 17.1. Nothing reaches more than 0.9 m past the sides, or back past the drum's side."""
    b = B
    m, low = bp.portal(bp.frame_outside(p, b), b), Mesh()
    y0, y1, x1, zb, f = -1.6, TOP, b.side, b.z + 0.6, b.front
    fz = (-16.9, -10.1, -3.4, 3.4, 10.1, 16.6)
    plan = {-1: ("vents hatch pipes radiator cabinet", "windows windows sign windows radiator"),
            1: ("radiator pipes cabinet hatch pipes", "windows windows sign windows radiator")}
    for s in (-1, 1):
        rot, x = ry(90 * s), x1 * s
        for z in fz:
            hw.frame(m, (x, y0, z), (x, y1, z), (s, 0, 0))
        for i in range(5):
            z, w = (fz[i] + fz[i + 1]) / 2, fz[i + 1] - fz[i]
            m.box("hull_grey", (0.3, 0.34, w), (x + 0.12 * s, 5.3, z), bevel=0.04)
            m.box("hull_dark", (0.5, 2.3, w), (x + 0.17 * s, -0.4, z), bevel=0.06)
            m.box("hull_orange", (0.02, 0.22, w), (x + 0.425 * s, 0.35, z), bevel=0)
            for kind, lo, hi in ((plan[s][0].split()[i], 1.0, 5.0), (plan[s][1].split()[i], 5.7, 10.7)):
                mid = (x, (lo + hi) / 2, z)
                if kind == "cabinet":  # the kit's own row of three is deeper than there is room for
                    q = Mesh()
                    for dx, ww, hh, mat, word in ((-1.7, 1.4, 2.3, "hull_white", "PUMP"), (-0.1, 1.1, 1.7, "hull_grey", ""), (1.6, 1.7, 2.1, "hull_white", "COOLING")):
                        hw.cabinet(q, (dx, 0, 0), np.eye(3), ww, hh, 0.5, word, mat)
                    low.merge(hw.seen_to(q, 450), mid, rot, col=False)
                elif kind == "sign":
                    q = Mesh()
                    hw.plate(q, "hull_white", 5.2, 4.7, 0.05, 0.3)
                    hw.bolts(q, 5.0, 4.5, 0.6, 0.05)
                    q.box("hull_orange", (4.4, 0.12, 0.012), (0, 1.0, 0.055), bevel=0)
                    m.merge(q, mid, rot, col=False)
                    bp.numbered(p, b, True, "black", "CORRIN", 0.72, (x + 0.056 * s, 9.4, z), rot, 0.0, track=0.08)
                    bp.numbered(p, b, True, "black", "{}", 2.7, (x + 0.056 * s, 6.15, z), rot, 0.0, track=0.05)
                else:
                    hw.fit(m if kind in ("windows", "radiator") else low, kind, mid, rot, w - 1.0, hi - lo, i + (s > 0))
        # edges where the faces meet, held back from the drum
        for y in (y0, y1):
            m.slab("hull_grey", *sorted((x - 0.35 * s, x + 0.35 * s)), y - 0.35, y + 0.35, -17.3, zb, bevel=0.14)
        m.slab("hull_grey", *sorted((s * 14.3, x + 0.3 * s)), y0, y1, -17.34, -16.95, bevel=0.06)
        for y in (y0, y1):
            m.slab("hull_grey", *sorted((s * 14.25, s * 14.95)), y - 0.3, y + 0.3, f - 0.1, -17.3, bevel=0.12)
    # roof and underside
    up = rx(-90)
    for z in fz:
        hw.frame(m, (-x1, y1, z), (x1, y1, z), (0, 1, 0))
        hw.frame(m, (-x1, y0, z), (x1, y0, z), (0, -1, 0))
    for x in (-5.4, 5.4):
        m.slab("hull_grey", x - 0.9, x + 0.9, y1 + 0.2, y1 + 1.25, -15.6, 15.6, bevel=0.14)
        for z in np.arange(-15, 15.5, 3.0):
            m.box("steel_dark", (2.0, 1.15, 0.16), (x, y1 + 0.72, z), bevel=0.03)
    for i in range(5):
        z, d = (fz[i] + fz[i + 1]) / 2, fz[i + 1] - fz[i] - 1.0
        for x, kinds in ((-10.6, "radiator radiator vents radiator plate"), (10.6, "radiator plate radiator bottles radiator")):
            kind = kinds.split()[i]
            hw.fit(m if kind in ("radiator", "plate") else low, kind, (x, y1, z), up, 7.0, d, i)
        for s in (-1, 1):
            hw.fit(low, ("plate", "vents", "pipes", "vents", "plate")[i], (2.9 * s, y1, z), up, 3.0, d * 0.8, i) if i % 2 == 0 and i != 2 else None
            hw.fit(m if (i + s) % 3 == 0 else low, ("radiator", "pipes", "vents")[(i + s) % 3], (7.4 * s, y0, z), rx(90), 11.0, d, i)
    m.box("grating", (1.2, 0.03, 31), (0, y1 + 0.75, 0), bevel=0)
    for s in (-1, 1):
        m.box("steel_dark", (0.06, 0.16, 31), (0.6 * s, y1 + 0.72, 0), bevel=0)
        for y in (0.55, 1.05):
            low.rod("yellow", (0.6 * s, y1 + 0.75 + y, -15.5), (0.6 * s, y1 + 0.75 + y, 15.5), 0.025, seg=6)
        for z in np.linspace(-15.5, 15.5, 11):
            low.rod("yellow", (0.6 * s, y1, z), (0.6 * s, y1 + 1.8, z), 0.03, seg=6)
    # front: white over the frame the leaves slide into, and one deep orange band round the door
    w, h, e, back = b.door_w, b.door_h, 0.95, ry(180)
    fw = f - 0.07
    m.slab("hull_white", -14.69, 14.69, h + e - 0.02, y1 + 0.03, fw, f, bevel=0)
    m.slab("hull_white", -14.69, 14.69, y1 - 0.01, y1 + 0.03, f, f + 0.34, bevel=0)
    m.slab("orange", -w - e, w + e, h, h + e, f - 0.45, f + 0.1, bevel=0.08)
    for s in (-1, 1):
        m.slab("hull_white", *sorted((s * (w + e - 0.02), s * 14.69)), y0 - 0.03, h + e, fw, f, bevel=0)
        m.slab("hull_white", *sorted((s * 14.64, s * 14.69)), y0 - 0.03, y1 + 0.02, f, f + 0.34, bevel=0)
        m.slab("orange", *sorted((s * w, s * (w + e))), -0.2, h + e, f - 0.45, f + 0.1, bevel=0.08)
        m.slab("steel_dark", *sorted((s * (w + e), s * (w + e + 0.18))), -0.2, h + e, f - 0.25, f, bevel=0.04)
        p.collide((e, h + e, 0.45), (s * (w + e / 2), (h + e) / 2, f - 0.225))
        for k in range(7):
            m.box("black", (0.62, 0.2, 0.01), (s * (w + e / 2), 0.7 + 1.15 * k, f - 0.453), rz(40 * s), bevel=0)
        m.box("steel_dark", (0.26, 6.0, 0.12), (s * (w + 1.5), 4.6, fw - 0.05), bevel=0.03)
        m.box("lamp_cool", (0.1, 5.6, 0.02), (s * (w + 1.5), 4.6, fw - 0.115), bevel=0)
        bp.numbered(p, b, True, "black", "{}", 1.5, (s * 13.3, 5.0, fw - 0.006), back, 0.0)
        hw.vents(low, (s * 13.25, 2.4, fw), back, 1.5, 1.7)
        m.box("hull_orange", (2.3, 0.16, 0.012), (s * 13.25, 4.6, fw - 0.004), bevel=0)
        hw.windows(m, (s * 10.9, 10.2, fw), back, 3, 0.75, 0.75, (1, 0, 1) if s > 0 else (1, 1, 0))
        hw.flood(low, (s * 7.4, y1 - 0.5, fw), back)
    m.box("steel_dark", (12.4, 1.55, 0.22), (0, 10.15, fw - 0.1), bevel=0.06)
    m.box("black", (12.0, 1.2, 0.02), (0, 10.15, fw - 0.215), bevel=0)
    bp.numbered(p, b, True, "window_warm", "CORRIN RING   BAY {}", 0.72, (0, 9.8, fw - 0.226), back, 0.0, track=0.08)
    for x in np.arange(-8.4, 8.5, 4.2):  # lamps on the lintel shine down on the sill
        m.box("steel_dark", (1.3, 0.24, 0.42), (x, h + 0.42, f - 0.6), bevel=0.04)
        m.box("lamp_cool", (1.1, 0.02, 0.28), (x, h + 0.295, f - 0.6), bevel=0)
    # sill: a dark nose with a bright edge, lit red and green at the ends
    m.slab("steel_dark", -w - e, w + e, -0.75, -0.16, f - 0.42, f + 0.05, bevel=0.06)
    m.slab("orange", -w - e, w + e, -0.58, -0.34, f - 0.47, f - 0.4, bevel=0.02)
    for x in range(-9, 10, 3):
        m.box("hull_grey", (0.4, 0.9, 0.34), (x, -1.15, f - 0.15), bevel=0.06)
    for s in (-1, 1):
        m.box("steel_dark", (0.3, 0.3, 0.14), (s * (w + 0.5), -0.44, f - 0.52), bevel=0.03)
        m.sphere("lamp_green" if s > 0 else "lamp_red", 0.1, (s * (w + 0.5), -0.44, f - 0.6), seg=10, rings=6)
    m.merge(hw.seen_to(low, 450))
    bp.own_hull(p, m)
    for s in (-1, 1):
        for z in (-16.9, 16.6):
            p.put("ex_nav_light", (s * 14.9, y1 + 0.33, z), scale=1.6, solid=False, group="hull")


def worn_floor(p):
    """What years of work leave on a floor: wheel marks along the way in, oil under where ships stand, chipped paint."""
    m, g = Mesh(), np.random.default_rng(23)

    def blot(mat, x, z, r, y, n=18, rough=0.16):
        a, ph = np.arange(n) * 2 * math.pi / n, g.random(3) * 6.28
        q = r * (1 + rough * np.sin(2 * a + ph[0]) + rough * 0.7 * np.sin(3 * a + ph[1]) + rough * 0.4 * np.sin(5 * a + ph[2]))
        v = np.vstack([np.column_stack([x + q * np.cos(a) * 1.25, 0 * a + y, z + q * np.sin(a)]), [[x, y, z]]])
        m.add(mat, v, np.tile([0, 1.0, 0], (n + 1, 1)), v[:, [0, 2]], [(k, (k + 1) % n, n) for k in range(n)])

    for x, z, r in ((-1.9, 5.2, 0.6), (1.7, 6.4, 0.45), (0.3, -7.8, 0.5), (1.2, 8.6, 0.75), (-4.3, 1.1, 0.35), (5.2, -2.2, 0.4), (11.7, -3.6, 0.5), (12.0, 3.1, 0.35), (-11.9, 12.2, 0.45), (-12.4, -5.2, 0.4)):
        for k in range(4):
            blot("stain", x, z, r * (1 - 0.2 * k), 0.0012 + 0.0003 * k)
        for _ in range(5):
            a, d = 6.28 * g.random(), r * (1.3 + 0.8 * g.random())
            blot("stain", x + d * math.cos(a), z + d * math.sin(a), 0.03 + 0.05 * g.random(), 0.0012, 9)

    def wheel(path, w):
        """A rubber mark that comes and goes along a path."""
        c = np.asarray(smooth_path(path, 12), float)
        t = np.gradient(c, axis=0)
        s = np.column_stack([-t[:, 2], 0 * t[:, 0], t[:, 0]]) / np.linalg.norm(t, axis=1)[:, None]
        for lane, wide in ((0, w), (-0.07, 0.05), (0.06, 0.07)):
            on = np.sin(np.arange(len(c)) * 0.21 + 6.28 * g.random()) + 0.9 * g.random(len(c)) > -0.15
            for k in np.flatnonzero(on[:-1]):
                q = np.array([c[k] + s[k] * (lane - wide / 2), c[k] + s[k] * (lane + wide / 2), c[k + 1] + s[k + 1] * (lane + wide / 2), c[k + 1] + s[k + 1] * (lane - wide / 2)])
                q[:, 1] = 0.0026 + 0.0003 * (lane != 0) + 0.0001 * (lane > 0)
                m.add("stain", q, np.tile([0, 1.0, 0], (4, 1)), q[:, [0, 2]], [(0, 1, 2), (0, 2, 3)])

    for x in (-1.7, 1.7, -0.25, 0.25):
        wheel([(x, 0, -15.9), (x + 0.1, 0, -10), (x - 0.1, 0, -3), (x + 0.05, 0, 3), (x, 0, 8)], 0.26 if abs(x) > 1 else 0.18)
    for off in (0, 0.9):  # carts: lift to benches, along the work side, and over to the shelves
        wheel([(0.4 - off, 0, 15.2), (3, 0, 14.0 - off), (8, 0, 13.6 - off), (9.9 + off * 0.6, 0, 11), (10.9 + off * 0.6, 0, 6), (10.6 + off * 0.6, 0, 0), (10.9 + off * 0.5, 0, -10)], 0.08)
        wheel([(-0.4 - off, 0, 15.2), (-4, 0, 14.1 - off), (-9, 0, 13.8 - off), (-10.6 - off, 0, 11), (-11.0 - off, 0, 6)], 0.08)
    lines = [(s * 10.28, z) for s in (-1, 1) for z in np.arange(-14, 12, 1.3)] + [(x, 12.68) for x in np.arange(-9.5, 9.6, 1.6) if abs(x) > 1] + [(0, z) for z in np.arange(-13, 9, 1.7)] + [(x, -15.75) for x in np.arange(-10, 10, 0.9)]
    for x, z in lines:
        if g.random() < 0.7:
            blot("paint_gone", x + 0.2 * (g.random() - 0.5), z + g.random() * 0.8, 0.02 + 0.075 * g.random() ** 2, 0.0074, 7, 0.3)
    p.own_mesh("worn_floor", m, solid=False, shadow=False, indoors=True)


def shelves(g):
    """A bay of pallet racking, 4.4 m long and 4.2 high, front to +Z, with things in it you could name."""
    m = Mesh()
    goods = (("tote", "#2F5A5C", "FILTERS"), ("carton", "#A07A4E", "AIR SEALS"), ("tote", "#7A2F24", "FIRST AID"), ("tote", "#3F4A52", "HOSE ENDS"),
             ("carton", "#94703F", "LAMP GLASS"), ("tote", "#1F4A38", "TIE DOWNS"), ("tins",), ("coil",), ("carton", "#A98658", "TILES, BLACK"), ("box",))
    for x in (-2.2, 0, 2.2):
        for z in (-0.5, 0.5):
            m.box("blue_grey", (0.07, 4.2, 0.07), (x, 2.1, z), bevel=0.003)
            m.box("steel_dark", (0.14, 0.01, 0.14), (x, 0.005, z), bevel=0)
        for q in range(18):
            m.box("black", (0.014, 0.05, 0.001), (x, 0.4 + 0.2 * q, 0.5355), bevel=0)
        for y in (0.45, 1.9, 3.3):
            m.beam("blue_grey", (x, y, 0.49), (x, y + 0.75, -0.49), 0.03, 0.02)
    for y in (0.3, 1.7, 3.1):
        for z in (-0.51, 0.51):
            m.box("orange", (4.4, 0.11, 0.045), (0, y, z), bevel=0.003)
        m.box("timber_pale", (4.42, 0.03, 1.0), (0, y + 0.07, 0), bevel=0)
        for bay in (-1, 1):
            x, end = bay * 1.1 - 1.0, bay * 1.1 + 1.02
            while True:
                it = goods[g.integers(len(goods))]
                w = {"tote": 0.6, "carton": 0.42 + 0.2 * g.random(), "tins": 0.5, "coil": 0.62, "box": 0.52}[it[0]]
                if x + w > end:
                    break
                c, yaw, h = (x + w / 2, y + 0.085, 0.1 - 0.08 * g.random()), 5 * (g.random() - 0.5), 0.3 + 0.12 * g.random()
                if it[0] == "tote":
                    pp.tote(m, c, yaw, (w - 0.02, h, 0.42), it[1], it[2])
                    if g.random() < 0.5:
                        pp.tote(m, (c[0], c[1] + h + 0.021, c[2]), yaw, (w - 0.02, h, 0.42), it[1], it[2])
                elif it[0] == "carton":
                    pp.carton(m, c, yaw, (w, h, 0.4), it[1], it[2], int(x * 7))
                elif it[0] == "tins":
                    for a in range(3):
                        for k in range(2):
                            pp.tin(m, (x + 0.09 + 0.155 * a, c[1], 0.3 - 0.16 * k), 20 * (g.random() - 0.5), ("#B8923A", "#4C5A66", "#8E2F22")[a], ("GREASE", "PAINT", "PRIMER")[a], 0.07, 0.17)
                elif it[0] == "coil":
                    for a in range(4):
                        t = np.linspace(0, 2 * math.pi, 25)
                        m.tube("plastic_orange", np.column_stack([c[0] + 0.25 * np.cos(t), 0 * t + c[1] + 0.022 + 0.043 * a, c[2] + 0.25 * np.sin(t)]), 0.022, 7, caps=False)
                else:
                    pp.toolbox(m, c, yaw, "#7A2F24")
                x += w + 0.07
    m.collide((4.6, 4.2, 1.15), (0, 2.1, 0))
    return m


def supplies():
    """Power, air and water for a ship, on the wall: a cabinet and two hose points. Back at z = 0, front to +Z, 3.4 m wide."""
    m = Mesh()
    m.box("wall_panel_dark", (3.4, 1.9, 0.04), (0, 1.35, 0.045), bevel=0.01)
    for x in (-1.5, 1.5):
        for y in (0.6, 2.1):
            m.box("steel_dark", (0.12, 0.12, 0.06), (x, y, 0.03), bevel=0)
    # power: a cabinet with a screen and a lever
    m.box("blue_grey", (0.95, 1.5, 0.28), (-1.05, 1.35, 0.2), bevel=0.012)
    m.box("black", (0.85, 1.38, 0.004), (-1.05, 1.35, 0.341), bevel=0)
    m.box("blue_grey", (0.83, 1.36, 0.016), (-1.05, 1.35, 0.346), bevel=0.004)
    page(m, "power", (0.36, 0.2), (-1.05, 1.78, 0.355))
    m.lathe("steel_satin", [(0.075, 0), (0.075, 0.01), (0, 0.01)], (-1.05, 1.42, 0.353), rx(90), seg=24)
    m.box("red", (0.03, 0.13, 0.03), (-1.05, 1.42, 0.377), rz(-35), bevel=0.006)
    m.text("paint_white", "SHIP POWER", 0.07, (-1.05, 1.14, 0.354), depth=0.001)
    for x in (-1.25, -0.85):
        m.cyl("steel_dark", 0.085, 0.07, (x, 0.88, 0.35), rx(90), seg=20, bevel=0.01)
        m.cyl("yellow", 0.07, 0.025, (x, 0.88, 0.42), rx(90), seg=20, bevel=0.006)
    for x, mat, hose, word in ((0.15, "yellow", "rubber", "AIR"), (1.15, "blue_grey", "plastic_orange", "WATER")):
        m.tube(mat, smooth_path([(x, 3.0, 0.02), (x, 3.0, 0.1), (x, 2.94, 0.16), (x, 2.5, 0.16), (x, 1.9, 0.16)], 5), 0.045, 12)
        m.cyl("steel_dark", 0.09, 0.03, (x, 3.0, 0.0), rx(90), seg=18)
        m.cyl("steel_satin", 0.065, 0.12, (x, 1.86, 0.16), seg=16, bevel=0.01)
        m.rod("steel_satin", (x, 1.95, 0.2), (x, 1.95, 0.3), 0.016)
        a = np.linspace(0, 2 * math.pi, 21)
        m.tube("red", np.column_stack([x + 0.09 * np.cos(a), 1.95 + 0.09 * np.sin(a), 0 * a + 0.3]), 0.011, 7, caps=False)
        m.box("red", (0.18, 0.02, 0.012), (x, 1.95, 0.3), bevel=0)
        m.text("paint_white", word, 0.1, (x + 0.3, 2.1, 0.0655), depth=0.001)
        # the hose hangs in a coil on a saddle and ends in a brass-collared coupling
        m.box("steel_dark", (0.26, 0.05, 0.3), (x, 1.42, 0.2), bevel=0.01)
        m.box("steel_dark", (0.26, 0.14, 0.02), (x, 1.47, 0.34), bevel=0.006)
        t = np.linspace(0, 7 * math.pi, 78)  # three turns and a half, from the front to the back
        m.tube(hose, np.column_stack([x + 0.296 * np.cos(t), 1.1 + 0.37 * np.sin(t), 0.275 - 0.165 * t / t[-1]]), 0.026, 8)
        m.tube(hose, smooth_path([(x, 1.87, 0.16), (x + 0.02, 1.7, 0.17), (x + 0.2, 1.5, 0.2), (x + 0.296, 1.1, 0.275)], 5), 0.026, 8)
        m.tube(hose, smooth_path([(x - 0.296, 1.1, 0.11), (x - 0.27, 0.8, 0.2), (x - 0.24, 0.6, 0.3)], 5), 0.026, 8)
        m.cyl("bronze", 0.036, 0.1, (x - 0.24, 0.51, 0.3), seg=14, bevel=0.006)
    m.collide((3.4, 2.3, 0.42), (0, 1.15, 0.21))
    return m


def tool_board():
    """Tools on hooks over a bench, each on its painted shape. Front to +Z, back at z = 0."""
    m = Mesh()
    m.box("blue_grey", (2.2, 0.95, 0.03), (0, 0, 0.025), bevel=0.006)
    for x in (-1.0, 1.0):
        m.box("steel_dark", (0.06, 0.9, 0.02), (x, 0, 0.008), bevel=0)
    up = rx(90) @ ry(90)
    for k in range(7):
        pp.spanner(m, (-0.92 + 0.13 * k, 0.1, 0.044), 0, 0.5 - 0.04 * k, tilt=up, scale=(1.3, 1.3, 1.0))
        m.rod("steel_clean", (-0.92 + 0.13 * k, 0.37 - 0.0216 * k, 0.03), (-0.92 + 0.13 * k, 0.37 - 0.0216 * k, 0.07), 0.005, seg=6)
    for k, c in enumerate(("#B5602F", "#2F5A5C", "#B8923A", "#7A2F24", "#3F4A52")):
        pp.screwdriver(m, (0.05 + 0.09 * k, 0.12, 0.05), 0, c, 0.3, tilt=rx(90) @ ry(-90), scale=(1, 1.3, 1.3))
    m.box("steel_dark", (0.48, 0.02, 0.05), (0.23, 0.14, 0.06), bevel=0.003)
    for x in (0.68, 0.9):
        pp.hammer(m, (x, 0.15, 0.045), 0, tilt=up, scale=1.3)
    m.box("timber_pale", (2.1, 0.025, 0.16), (0, -0.34, 0.12), bevel=0.004)
    for k, (c, w) in enumerate((("#B8923A", "GREASE"), ("#4C5A66", "THREAD LOCK"), ("#8E2F22", "PRIMER"), ("#3E6B4C", "CUTTING OIL"))):
        pp.tin(m, (-0.85 + 0.14 * k, -0.327, 0.12), 6 * k - 9, c, w, 0.045, 0.12)
    pp.rag(m, (0.1, -0.327, 0.12), 20)
    pp.meter(m, (0.55, -0.327, 0.12), 0, scale=0.8)
    return m


def notices():
    """Board by the lift: two printed sheets and a clipboard's worth of forms behind glass, with a fire point beside it."""
    m = Mesh()
    m.box("timber", (2.0, 1.15, 0.03), (0, 0, 0.02), bevel=0.006)
    m.box("cloth", (1.9, 1.05, 0.006), (0, 0, 0.036), bevel=0, color="#5B6A5E")
    m.printed("tern", "poster_dray", at=(-0.6, 0.0, 0.0395), hold="flat", shadow=False)
    m.printed("corrin", "c_table", at=(0.1, 0.0, 0.0395), hold="flat", shadow=False)
    m.printed("workshop", "photo", at=(0.68, 0.22, 0.0395), hold="flat", shadow=False)
    return m


def fire_point():
    """Two extinguishers on a red board."""
    m = Mesh()
    m.box("red", (0.95, 1.35, 0.03), (0, 1.15, 0.02), bevel=0.008)
    m.text("paint_white", "FIRE", 0.17, (0, 1.58, 0.035), depth=0.002, track=0.08)
    for x in (-0.22, 0.22):
        m.lathe("red", [(0, 0), (0.085, 0), (0.09, 0.012), (0.09, 0.5), (0.07, 0.57), (0.035, 0.6), (0.035, 0.63), (0, 0.63)], (x, 0.72, 0.145), seg=24, color=0.9)
        m.lathe("paint_white", [(0.0905, 0.2), (0.0905, 0.36)], (x, 0.72, 0.145), seg=24)
        m.box("black", (0.05, 0.05, 0.12), (x, 1.365, 0.155), bevel=0.01)
        m.box("steel_satin", (0.03, 0.012, 0.15), (x, 1.41, 0.17), rx(-14), bevel=0.003)
        m.tube("rubber", smooth_path([(x + 0.02, 1.36, 0.16), (x + 0.1, 1.34, 0.16), (x + 0.125, 1.2, 0.16), (x + 0.115, 0.95, 0.16)], 5), 0.012, 8)
        m.cyl("black", 0.022, 0.1, (x + 0.115, 0.87, 0.16), seg=12, r2=0.014)
        for y in (0.9, 1.2):
            m.box("steel_dark", (0.2, 0.03, 0.1), (x, y, 0.08), bevel=0.003)
    return m


def dressing(p, g):
    b, m = B, Mesh()
    worn_floor(p)
    px, mx = b.x, -b.x
    # the work side, +X: benches under a tool board, lockers, the spare engine under the hoist
    p.put("pr_workbench_b", (px - 0.46, 0, 5.1), -90)
    p.put("pr_workbench", (px - 0.46, 0, 8.1), -90)
    m.merge(tool_board(), (px, 1.95, 5.1), ry(-90))
    p.put("pr_tool_cart_red", (12.1, 0, 2.5), 96)
    p.put("pr_tool_cart_yellow", (11.3, 0, 9.9), -80)
    p.put("hg_hose_reel", (13.0, 0, 0.6), 90)
    p.put("hg_worklight", (12.6, 0, -1.9), 160)
    p.put("hg_engine", (12.05, 0, -6.5), 90)
    for z in (11.1, 12.35):
        p.put("pr_locker", (px - 0.285, 0, z), -90)
    p.put("pr_bench", (px - 0.3, 0, 14.4), 90)
    for n, x, y, z, a in (("orange", 13.1, 0, -11.3, 3), ("green", 13.1, 0, -12.7, -2), ("white", 13.1, 1.25, -11.9, 4), ("teal", 11.75, 0, -12.9, 8)):
        p.put(f"pr_crate_{n}", (x, y, z), a)
    # the desk's side, -X: shelves, supplies for the ship, drums
    m.merge(shelves(g), (mx + 0.66, 0, 6.6), ry(90))
    m.merge(supplies(), (mx, 0, -6.6), ry(90))
    for z in (-1.6, -0.35):
        p.put("pr_locker", (mx + 0.285, 0, z), 90)
    p.put("pr_tool_cart_teal", (-12.0, 0, -3.6), 84)
    for x, z, a in ((-13.4, 11.0, 78), (-13.35, 11.75, 104), (-12.7, 11.3, 20)):
        p.put("pr_drum", (x, 0, z), a)
    for n, x, y, z, a in (("teal", -13.25, 0, 13.3, 2), ("white", -13.25, 0, 14.75, -3), ("orange", -13.25, 1.25, 14.1, 3),
                          ("green", -13.1, 0, -11.4, 0), ("teal", -13.1, 0, -12.9, 4), ("white", -11.8, 0, -12.2, 10)):
        p.put(f"pr_crate_{n}", (x, y, z), a)
    for x, z in ((-10.9, -14.3), (10.9, -14.3), (-11.0, 11.8), (11.0, 12.9), (10.75, -3.9), (10.75, -9.2)):
        p.put("pr_cone", (x, 0, z), 37 * x)
    # the back wall
    back = ry(180)
    m.merge(notices(), (-3.3, 1.75, b.z), back)
    m.merge(fire_point(), (3.3, 0, b.z), back)
    # hoses: one from the supplies to the ship's side, one off the reel
    m.tube("rubber", smooth_path([(-13.78, 0.66, -5.45), (-13.76, 0.35, -5.45), (-13.6, 0.07, -5.35), (-13.1, 0.03, -5.2), (-11.9, 0.03, -5.5), (-10.9, 0.03, -4.9), (-9.6, 0.03, -5.2), (-7.9, 0.03, -4.7)], 8), 0.028, 8)
    m.cyl("bronze", 0.04, 0.14, (-7.93, 0.035, -4.72), rz(-90), seg=14, bevel=0.006)
    m.tube("plastic_orange", smooth_path([(12.86, 0.3, 0.55), (12.5, 0.07, 0.5), (12.0, 0.03, 0.3), (11.2, 0.03, 0.9), (10.2, 0.03, 0.3), (8.6, 0.03, 0.8)], 8), 0.0185, 8)
    m.cyl("bronze", 0.03, 0.16, (8.5, 0.032, 0.83), rz(-90), seg=14, bevel=0.005)
    p.own_mesh("dressing", m, indoors=True)


def lights(p):
    b = B
    for x in (-7, 7):
        for z in (-9, 3, 13):
            p.light((x, b.h - 1.0, z), "#EEF1F5", 9.0, 17, spot=74, shadow=True, far=120)
    p.light((0, 2.9, b.z - 0.75), "#F4F1EA", 1.6, 5, spot=70, far=80)  # under the lift's canopy
    p.light((12.3, 3.4, 6.6), "#FFD9AE", 1.6, 6, far=70)     # over the benches
    for s in (-1, 1):
        p.light((s * 12.6, 7.6, -9.9), "#FFC98A", 1.4, 8, far=90)  # warm spill from the windows
    for s in (-1, 1):
        p.light((s * (b.door_w + b.jamb) / 2, b.door_h - 0.05, (b.front + 0.3 - b.z) / 2), "#E9EEF5", 3.0, 11, spot=24, far=40)  # where the leaves go
    p.light((0, b.door_h + 0.1, b.front - 1.2), "#E9EEF5", 5.0, 15, spot=62, aim=(0, -1, 0.1), far=300)
    p.probe((0, b.h / 2, 0), (2 * b.x, b.h + 2, 2 * b.z + 2), "#B2B5B8", 0.75)


def build():
    p = Place("bay_small", [STATION, HANGAR, concourse.KIT])
    b, g = B, np.random.default_rng(31)
    bp.solid(p, b)
    room(p, g)
    roof(p)
    markings(p)
    bp.door(p, b, leaf)
    bp.ring_lift(p, b)
    bp.desk(p, b)
    dressing(p, g)
    hull(p)
    bp.numbers(p, b)
    lights(p)
    bp.marks(p, b)
    p.view("hero", (-10.0, 1.8, 15.7), (2.5, 3.2, -4), 75)
    p.view("outside", (-26, 20, -52), (0, 4, -6), 60)
    return p
