"""A small closed bay of a hangar array, for ships up to 24 m long. See docs/HANGARS.md."""
import numpy as np

from ..kit.mesh import Mesh, rx, ry
from ..kit.place import Place
from ..kits import concourse
from ..kits.hangar import KIT as HANGAR
from ..kits.station import KIT as STATION
from . import bay_parts as bp

B = bp.Bay(x=14.0, z=16.5, h=10.4, door_w=10.5, door_h=8.0, leaves=3, first=9, last=24, ship=(17, 6, 24), seconds=9.0, desk=(-11.2, 2.0))


def room(p):
    m = Mesh()
    b = B
    m.slab("floor_polished", -b.x, b.x, -0.4, 0, -b.z, b.z, bevel=0)
    m.slab("wall_panel_dark", -b.x, b.x, b.h, b.h + 0.1, -b.z, b.z, bevel=0)
    for s in (-1, 1):
        m.slab("wall_panel", *sorted((s * b.x, s * (b.x + 0.1))), 0, b.h, -b.z, b.z, bevel=0)
        m.slab("wall_panel", *sorted((s * 0.75, s * b.x)), 0, b.h, b.z, b.z + 0.1, bevel=0)
        m.slab("wall_panel", *sorted((s * b.door_w, s * b.x)), 0, b.h, -b.z - 0.1, -b.z, bevel=0)
    m.slab("wall_panel", -0.75, 0.75, concourse.DOOR_H, b.h, b.z, b.z + 0.1, bevel=0)
    m.slab("wall_panel", -b.door_w, b.door_w, b.door_h, b.h, -b.z - 0.1, -b.z, bevel=0)
    p.own_mesh("shell", m, indoors=True)


def leaf(i, w, h):
    m = Mesh()
    m.box("hull_grey", (w, h, 0.2), (0, h / 2, 0), bevel=0.03)
    return m


def build():
    p = Place("bay_small", [STATION, HANGAR, concourse.KIT])
    b = B
    bp.solid(p, b)
    room(p)
    bp.door(p, b, leaf)
    bp.ring_lift(p, b)
    bp.desk(p, b)
    bp.numbered(p, b, False, "yellow", "{}", 2.2, (0, 0.002, b.z - 3.2), rx(-90), 0.005)
    bp.numbered(p, b, False, "steel_dark", b.say, 0.7, (0, b.door_h + 0.9, -b.z + 0.01), depth=0.02)
    bp.numbered(p, b, True, "black", "{}", 1.6, (0, b.door_h + 0.9, b.front - 0.005), ry(180), 0.0)
    m = bp.frame_outside(p, b)
    bp.own_hull(p, bp.portal(m, b))
    bp.numbers(p, b)
    for x in (-7, 7):
        for z in (-9, 3, 13):
            p.light((x, b.h - 1.0, z), "#EEF1F5", 9.0, 17, spot=74, shadow=True, far=120)
    p.probe((0, b.h / 2, 0), (2 * b.x, b.h + 2, 2 * b.z + 2), "#B2B5B8", 0.75)
    bp.marks(p, b)
    p.view("hero", (-12.5, 1.8, 15.2), (1.5, 3.4, -4), 75)
    p.view("outside", (-26, 20, -52), (0, 4, -6), 60)
    return p
