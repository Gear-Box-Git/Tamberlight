"""Windfall: weather post among Sill's geyser cones. One round room on stilts, out of the drifts and the steam.

Frame: origin on the ice under the room, ladder at +Z, cargo basket at -Z.
"""
import numpy as np

from ..kit.drift import ICE, lay, lie
from ..kit.mesh import Mesh, rx, ry, rz
from ..kit.place import Place
from ..kits import patchwork as pw, patchwork_land as pl, props_patchwork as sv
from ..kits.patchwork import DOORS, ORANGE, PAINT, hand, leaf, paint, room
from ..kits.station import KIT as STATION

SITE = dict(body=3, lat=-11.228, lon=-58.888, heading=180.0, radius=47.0, type="weather post")
Y, A = 9.0, 9.0


def build():
    p = Place("windfall", [pw.KIT, pw.GOODS, pl.KIT, STATION])
    snow = {k: lie(p, ICE)[k] for k in ("mat", "color")}
    g = Mesh()
    pl.footing(g, [(-9, 9, -13, 13), (9, 33, -12, 12)], over={**lie(p, ICE), "wide": (4.0, 11.0)}, lap=0, **snow)
    pl.ramp(g, -9, 0, -90, 4, **snow)
    pl.ramp(g, 33, 0, 90, 6, **snow)
    lay(g, lie(p, ICE)["turn"])       # the yard is snow too, and its rows run on into the drifts
    pl.pad(p, g, "pad_1", 21, 0, 9.5, (24, 24, 24))
    p.own_mesh("ground", g)
    m = Mesh()
    for a in range(4):  # raked legs, each off a different lander
        q = ry(90 * a + 45)
        foot, top = q @ np.array([8.6, 0, 0]), q @ np.array([5.0, Y - 0.27, 0])
        for o in (-0.28, 0.28):
            m.beam(["yellow", "steel", "rust", "white"][a], foot + q @ np.array([0, 0, o]), top + q @ np.array([0, 0, o]), 0.24)
        for k in range(6):
            f0, f1 = foot + (top - foot) * k / 6, foot + (top - foot) * (k + 1) / 6
            m.beam("steel_dark", f0 + q @ np.array([0, 0, -0.28 if k % 2 else 0.28]), f1 + q @ np.array([0, 0, 0.28 if k % 2 else -0.28]), 0.09)
        m.box("steel_dark", (0.9, 0.14, 1.1), q @ np.array([5.05, Y - 0.31, 0]), q, bevel=0.01)
        m.beam("steel", q @ np.array([0, Y - 0.35, 0]), q @ np.array([8.2, Y - 0.35, 0]), 0.2)
        m.cyl("rust", 0.9, 0.25, foot, seg=36, bevel=0.05)
        m.collide((0.8, 2.6, 0.8), foot * 0.94 + [0, 1.3, 0])
        n = ry(90) @ q
        m.rod("steel_dark", q @ np.array([7.34, 3, 0]), n @ np.array([5.92, 6.4, 0]), 0.05, seg=10)
        m.rod("steel_dark", n @ np.array([7.34, 3, 0]), q @ np.array([5.92, 6.4, 0]), 0.05, seg=10)
    pl.octagon(m, A, Y)
    side = 2 * A * np.tan(np.pi / 8)
    for k in range(8):
        q = ry(45 * k)
        a, b = q @ np.array([-side / 2, Y, A - 0.25]), q @ np.array([side / 2, Y, A - 0.25])
        gap = {0: 1.0, 4: 2.2}.get(k)
        if gap:
            d = (b - a) / side
            pl.rail(m, a, a + d * (side - gap) / 2)
            pl.rail(m, b - d * (side - gap) / 2, b)
        else:
            pl.rail(m, a, b)
    # the round room: a tank off a skimmer
    pl.drum(m, 6.3, Y - 0.1, Y + 4.7, 88, cuts=[((3.5, Y - 0.3, -1.4), (8, Y + 2.9, 1.4))], windows=0.3, facets=20)
    t = Mesh()
    pw.dome(t, 6.3, 0, 1, 89, seg=20, depth=0.32)
    m.merge(t, (0, Y + 4.7, 0), rx(-90))
    pl.porch(m, (4.0, Y, 0), 90, 2.6, 2.0, 2.5)
    for a, b, c, d in ((-1.9, -1.02, -0.3, 3.6), (1.02, 1.9, -0.3, 3.6), (-1.02, 1.02, 2.52, 3.6)):  # plate where the porch comes through
        m.slab("rust", 5.7, 6.3, Y + c, Y + d, a, b, bevel=0.03, solid=True)
    pl.board(m, "WINDFALL", (0, Y + 3.7, -6.5), 180, 0.8, back=ORANGE, seed=3, gap=0.25)
    m.merge(pw.ladder(Mesh(), Y + 1.0, (Y - 0.25, Y)), (0, 0, A + 0.14))
    for x, z, s in ((-3.2, 2, 1.0), (2.4, -3.4, 1.0)):
        m.rod("steel_dark", (x, Y + 5.4, z), (x, Y + 7.4 * s, z), 0.05, seg=16)
    m.lathe("steel_dark", [(0.05, -0.02), (0.09, 0), (0.09, 0.06), (0.06, 0.08), (0, 0.08)], (2.4, Y + 7.4, -3.4), seg=20)
    m.sphere("lamp_red", 0.07, (2.4, Y + 7.52, -3.4), seg=18, rings=10)
    sv.chimney(m, (2.9, 0, 2.9), Y + 6.15, Y + 7.3, 0.118, 18)
    sv.flue(m, (2.9, 0, 2.9), Y + 1.22, Y + 4.0, 0.118)
    p.own_mesh("tower", m)
    pl.climb(p, "ladder_up", (0, 0, A + 0.6), Y)
    p.points[-1]["travel"] = (0, Y, -1.6)
    p.put("pw_mast", (3.6, Y + 5.6, 2.6), solid=False)
    p.put("pl_vane", (-3.2, Y + 7.2, 2), solid=False)
    p.put("ex_dish", (0.4, Y + 6.2, -0.6), rot=rx(-35), scale=0.8, solid=False)
    p.put("pl_balloon", (-6.6, 0, -11.2))
    p.put("pl_turbine", (-7.2, 0, 10.8))
    p.put("pl_turbine", (7.2, 0, 10.8))
    pl.hoist(p, "lift_basket", (0, 0, -A - 1.1), Y)
    # inside: a Dray cabin, one bed, too many instruments
    _room(p)
    p.light((0, 4.5, 0), "#FFC98A", 2.5, 12, far=120)
    p.light((0, Y + 3.3, 0), "#FFF1DE", 2.6, 8, shadow=True, far=60)
    p.light((2.8, Y + 1.6, -2.8), "#FFC98A", 0.8, 4, far=40)
    p.light((7.4, Y + 3.0, 0), "#FFC98A", 1.4, 7, far=120)
    p.probe((0, Y + 2, 0), (8, 4, 8), "#B5AFA6", 0.7)
    p.volume("interior", "interior", (0, Y + 2, 0), (8.6, 4, 8.6))
    p.spawn("pad", (15, 0, 0), 90)
    p.spawn("cabin", (0, Y, 1), 180)
    p.view("outside", (-22, 4.5, -25), (1.5, 8.5, 0), 64)
    p.view("balcony", (5.6, Y + 1.7, 5.6), (8.2, Y + 1.2, -6), 84)
    p.view("cabin", (3.5, Y + 1.7, 1.2), (-2.2, Y + 1.1, -2.6), 86)
    return p


def _room(p):
    w = Mesh()
    d = DOORS["ostrell"][:2]
    # one door in the middle of the +X wall, so that wall is made to measure
    s = Mesh()
    pw.donor_wall(s, "dray", w=8.0, door=d)
    w.merge(s, (4, Y, 0), ry(-90))
    p.own_mesh("cabin_door_wall", w)
    room(p, "dray", -4, 4, -4, 4, y=Y, skip={("x+", 0)})
    leaf(p, "door_cabin", "ostrell", (4, Y, 0), -90, 1.6)
    p.put("pw_console_weather", (0.6, Y, -3.5))
    p.point("term_weather", "terminal", (0.6, Y, -2.5), 1.6, label="Weather and storm tracks")
    p.put("pl_radio_rack", (-2.6, Y, -3.64))
    p.put("pw_bunk", (-3.5, Y, 1.4), 90, tint="#E8DCC8")
    p.point("bed_1", "bed", (-2.6, Y, 1.4), 1.5, label="Sleep")
    p.put("pw_galley", (0.6, Y, 3.655), 180, scale=(0.75, 1, 1))
    p.put("pl_stove", (2.9, Y, 2.9), 200, scale=0.62)
    p.put("pr_locker", (3.0, Y, -3.7), 0, scale=(0.8, 1, 1))
    m = Mesh()
    m.printed("windfall", "geysers", (-3.998, Y + 2.62, -1.6), ry(90), hold="four")
    m.cyl("cloth", 1.4, 0.012, (0.4, Y + 0.004, 0.3), seg=48, color="#5E2E28")
    p.put("pw_table", (0.5, Y, 0.4), 30, scale=0.8)
    p.own_mesh("lamps", sv.lamp_string(Mesh(), (-3.93, Y + 3.8, -1.2), (3.93, Y + 3.8, -2.2), 0.35, 0.6, 5, ((1, 0, 0), (-1, 0, 0))), far=60)
    p.put("pr_crate_teal", (-3.3, Y, 3.3), 0)
    p.own_mesh("cabin_fit", m)
