"""Slow Puncture: rover garage on the Oru plain. Drive in one end, drive out of the other, or don't.

Frame: origin on the garage floor. Fuel is out in front at -Z, the pad behind at +Z, shop and bed at +X.
"""
import numpy as np

from ..kit.drift import SAND, lie, tongues
from ..kit.mesh import Mesh, rx, ry, rz
from ..kit.place import Place
from ..kits import patchwork as pw, patchwork_land as pl, props_patchwork as sv
from ..kits.patchwork import BLUE, CREAM, DOORS, GREEN, GREY, ORANGE, PAINT, hand, leaf, paint, room, sign
from ..kits.station import KIT as STATION

SITE = dict(body=2, lat=18.187, lon=18.841, heading=180.0, radius=42.0, type="garage")
DIRT = dict(mat="apron_dry", color="#C49A7C")
BW, BH = 9.0, 5.4       # drive-through openings
UP = 1.75               # how high the lift holds the rover
LIFT = UP + 0.62 - 0.17  # middle of the lift's arms, under its frame


def build():
    p = Place("slow_puncture", [pw.KIT, pw.GOODS, pl.KIT, STATION])
    d, c = DOORS["dray"][:2], DOORS["calloway"][:2]
    g = Mesh()
    pl.footing(g, [(-14, 20, -28, 13), (-13, 13, 13, 38)], holes=[(-6, 6, -8, 8), (7, 15, -8, 0), (7, 15, 1, 9)], over=lie(p, SAND), **DIRT)
    pl.ramp(g, 0, -28, 180, 9, **DIRT)
    pl.ramp(g, -14, -18, -90, 7, **DIRT)
    pl.ramp(g, 20, -18, 90, 7, **DIRT)
    pl.pad(p, g, "pad_1", 0, 25, 10)
    tongues(g, (-13, 13, 14, 37), 5, 81, **lie(p, SAND))
    p.own_mesh("ground", g)

    room(p, "harrow", -6, 6, -8, 8, rows=2, upper="patch", skip={("z-", 0), ("z-", 1), ("z+", 0), ("z+", 1)}, doors={("x+", -2): d})
    room(p, "dray", 7, 15, -8, 0, doors={("x-", -2): d, ("z+", 13): c, ("z-", 13): DOORS["patch"][:2]})
    room(p, "calloway", 7, 15, 1, 9, doors={("z-", 13): c})
    m = Mesh()
    pl.clad(m, -6, 6, -8, 8, 0, 8.5, 31, zone=2, openings=[("z-", 0, BW, BH), ("z+", 0, BW, BH), ("x+", -2, 2.7, 3.1)])
    pl.clad(m, 7, 15, -8, 9, 0, 4.4, 32, zone=5, openings=[("z-", 13, 2.2, 2.6)], skip=("x-",))
    for z in (-8, 8):
        for s in (-1, 1):
            m.slab("rust", *sorted((s * BW / 2, s * 6)), 0, 8, z - 0.15, z + 0.15, bevel=0, solid=True)
            pl.wall_plates(m, *sorted((s * BW / 2, s * 5.98)), 0, 8, z - np.sign(z) * 0.15, -np.sign(z), 11 + s + round(z))
        pl.wall_plates(m, -BW / 2, BW / 2, BH, 8, z - np.sign(z) * 0.15, -np.sign(z), 21 + round(z))
        m.slab("rust", -BW / 2, BW / 2, BH, 8, z - 0.15, z + 0.15, bevel=0, solid=True)
        for i in range(12):  # hazard stripes round the mouth
            m.box("yellow" if i % 2 else "black", (BW / 12, 0.4, 0.06), (-BW / 2 + BW / 12 * (i + 0.5), BH + 0.32, z + np.sign(z) * 0.57), bevel=0)
        m.cyl(PAINT, 0.45, BW + 0.6, (-BW / 2 - 0.3, BH + 0.95, z + np.sign(z) * 0.95), rz(-90), seg=36, color=paint(GREY))
        for s in (-1, 1):  # brackets and slats of the rolled shutter
            m.box("steel_dark", (0.08, 1.05, 1.0), (s * (BW / 2 + 0.34), BH + 0.95, z + np.sign(z) * 0.92), bevel=0.01)
        for a in range(12):
            t = np.radians(30 * a)
            m.box("steel_dark", (BW + 0.58, 0.02, 0.02), (0, BH + 0.95 + 0.446 * np.sin(t), z + np.sign(z) * 0.95 + 0.446 * np.cos(t)), bevel=0)
    pl.board(m, "SLOW PUNCTURE", (0, 7.55, -8.72), 180, 1.05, back=BLUE, seed=4, gap=0.2)
    pl.board(m, "SHOP", (11, 3.5, -8.65), 180, 0.55, back=ORANGE, seed=5, gap=0.13)
    sign(m, (13, 2.87, -8.66), ry(180), (2.3, 0.28), "NO CREDIT  NO CRYING", 0.17, "#4C5A70", back=0.16, seed=6)
    p.own_mesh("shell", m)
    p.put("pw_collar", (6.5, 0, -2), 90)
    p.put("pw_collar", (13, 0, 0.5))
    leaf(p, "door_shop_in", "dray", (7, 0, -2), 90, 1.0)
    leaf(p, "door_shop", "patch", (13, 0, -8), 0, 1.8)
    leaf(p, "door_room", "calloway", (13, 0, 1), 0, 1.1)

    # the lift, with the rover nobody has paid for
    f = Mesh()
    for s in (-1, 1):
        f.box("yellow", (0.4, 5.3, 0.5), (s * 2.0, 2.65, 0), bevel=0.03, solid=True)
        f.box("steel_dark", (0.7, 0.12, 1.4), (s * 2.0, 0.06, 0), bevel=0.02)
        for x in (-0.27, 0.27):
            for z in (-0.6, 0.6):
                sv.bolt(f, (s * 2.0 + x, 0.12, z), r=0.024)
        f.box("steel_dark", (0.06, 4.9, 0.12), (s * 1.78, 2.7, 0), bevel=0)  # track
        f.box("steel", (0.12, 0.7, 0.62), (s * 1.72, LIFT + 0.2, 0), bevel=0.02)  # carriage
        f.box("steel", (0.16, 0.2, 1.75), (s * 1.62, LIFT, 0), bevel=0.02)
        for z in (-0.75, 0.75):  # arms between the wheels, a pad under the frame at each end
            f.box("steel", (1.15, 0.12, 0.13), (s * 1.0, LIFT, z), bevel=0.01)
            f.cyl("rubber", 0.075, 0.05, (s * 0.47, LIFT + 0.06, z), seg=20)
        f.box("steel_dark", (0.24, 0.42, 0.2), (s * 2.0, 1.35, -0.33), bevel=0.02)
        if s > 0:
            for y, c in ((1.45, "#2F6A3C"), (1.35, "#B03A22")):
                f.cyl("plastic", 0.03, 0.02, (2.0, y, -0.43), rx(-90), seg=18, color=c)
    f.box("yellow", (4.4, 0.36, 0.4), (0, 5.2, 0), bevel=0.03)
    hand(f, "UNPAID", 0.26, (0, 5.08, -0.2), ry(180), color=CREAM, seed=7)
    for z in (-6.4, 6.4):
        f.box("steel_dark", (12, 0.3, 0.3), (0, 7.2, z), bevel=0)
    # a hull panel with every tyre they could not save
    for i, (y, z) in enumerate(((4.7, -5), (4.7, -1), (4.7, 3), (6.4, -3), (6.4, 1), (6.4, 5))):
        pl.tyre(f, (-5.97, y, z), rz(-90), 0.65, 0.42, 30, 16)
        f.box("steel_dark", (0.014, 0.18, 0.3), (-5.98, y + 0.27, z), bevel=0.003)
        for d in (-0.1, 0.1):  # the two pegs it hangs on
            f.rod("steel_satin", (-5.99, y + 0.295, z + d), (-5.5, y + 0.295, z + d), 0.02, seg=12, caps=True)
            f.cyl("steel_satin", 0.032, 0.012, (-5.51, y + 0.295, z + d), rz(-90), seg=14)
    p.own_mesh("garage_fit", f)
    p.put("pl_rover_up", (0, UP, 0), 0, solid=False)
    p.collide((2.4, 1.9, 4.4), (0, UP + 1.3, 0))
    p.put("pr_workbench", (-5.4, 0, -4.6), 90)
    p.put("pr_workbench", (-5.4, 0, -1.8), 90, tint="#D8C8B0")
    p.point("term_repair", "terminal", (-4.4, 0, -3), 1.8, label="Rover repairs")
    p.put("pw_shelf", (-5.6, 0, 1.6), 90)
    p.put("pw_shelf_c", (-5.6, 0, 4.4), 90)
    p.put("pr_tool_cart_red", (-3.0, 0, 1.4), 70)
    p.put("pr_tool_cart_teal", (3.4, 0, -1.8), 100)
    p.put("pr_drum", (5.5, 0, 7.2), tint=ORANGE)
    p.put("pr_drum", (5.5, 0, 6.5))
    for n in range(3):
        p.put("pl_tyre", (5.0, 0.42 * n, 3.4), 33 * n)
        p.put("pl_tyre", (4.9, 0.42 * n, 4.9), 50 * n)
    for z in (-3.4, 3.6):
        p.own_mesh(f"lamps_{int(z)}", sv.lamp_string(Mesh(), (-5.93, 7.35, z - 0.6), (5.93, 7.35, z + 0.6), 0.7, 0.8, int(z) + 5, ((1, 0, 0), (-1, 0, 0))), far=60)

    # shop and bed
    p.put("pw_stall", (9.6, 0, -5.4), 0, tint="#E8E0D0")
    p.point("term_shop", "terminal", (9.6, 0, -4.1), 1.8, label="Tyres, tubes, tea")
    p.put("pw_shelf_b", (8.4, 0, -7.6))
    p.put("pw_shelf_food", (14.6, 0, -3.8), -90)
    p.put("pw_galley", (9.4, 0, -0.345), 180, scale=(0.75, 1, 1))
    p.put("pw_bunk", (7.55, 0, 6.8), 90)
    p.point("bed_1", "bed", (8.5, 0, 6.8), 1.5, label="Sleep")
    p.put("pw_table", (11.4, 0, 6.2), 0, scale=0.85)
    p.put("pl_stove", (14.0, 0, 7.9), 200, scale=0.62)
    p.put("pr_locker", (9.2, 0, 1.3))
    p.put("pl_radio_rack", (7.325, 0, 3.4), 90, scale=0.9)
    r = Mesh()
    r.box("cloth", (3.6, 0.01, 2.8), (11.2, 0.006, 6.0), bevel=0, color="#5A3B2A")
    p.own_mesh("rug", r)
    p.own_mesh("flue", sv.chimney(sv.flue(Mesh(), (14.0, 0, 7.9), 1.22, 4.0, 0.118), (14.0, 0, 7.9), 4.5, 6.0, 0.118))

    # fuel, under a wing that used to be on something fast
    w = Mesh()
    w.prism(PAINT, [(-9, -16.6), (-7.5, -14.2), (7.0, -15.0), (10.5, -17.6), (10.5, -20.4), (-9, -21.8)], 0.42, (0, 5.0, 0), rz(2.0), color=paint(CREAM))
    w.prism(PAINT, [(-9.05, -20.6), (10.55, -19.4), (10.55, -20.5), (-9.05, -21.9)], 0.46, (0, 4.98, 0), rz(2.0), color=paint(ORANGE))
    for x in (-5.5, 5.5):
        w.beam("yellow", (x, 0, -18), (x * 0.94, 5.2, -18), 0.3)
        w.beam("yellow", (x, 3.2, -18), (x * 0.94 - np.sign(x) * 1.4, 5.0, -18), 0.18)
        w.box("concrete", (3.0, 0.16, 1.7), (x, 0.08, -18), bevel=0.04, solid=True)
        w.collide((0.36, 5, 0.36), (x, 2.5, -18))
        w.box("lamp_cool", (1.6, 0.05, 0.3), (x * 0.6, 4.96 + x * 0.02, -18), rz(2), bevel=0)
    w.collide((19, 0.5, 6), (0.5, 5.25, -18))
    # pole sign
    w.cyl("rust", 0.18, 9.4, (-11.6, 0, -24.5), seg=28)
    w.lathe("steel_dark", [(0.18, 0), (0.45, 0), (0.45, 0.04), (0.2, 0.06), (0.19, 0.3), (0.18, 0.3)], (-11.6, 0, -24.5), seg=30)
    for a in range(6):
        sv.bolt(w, (-11.6 + 0.36 * np.cos(a * 1.047), 0.04, -24.5 + 0.36 * np.sin(a * 1.047)), r=0.025)
    for y in (7.98, 8.62):
        w.box("steel_dark", (0.9, 0.1, 0.44), (-11.6, y, -24.5), bevel=0.01)
    w.collide((0.4, 9.4, 0.4), (-11.6, 4.7, -24.5))
    pl.tyre(w, (-11.6, 10.98, -24.98), rx(90), 1.72, 0.95, 48, 26)
    w.box("steel_dark", (0.5, 0.14, 0.7), (-11.6, 9.4, -24.5), bevel=0.02)
    for z in (-24.82, -24.18):  # cheeks bolted through its walls
        w.box("steel_dark", (0.3, 0.75, 0.03), (-11.6, 9.7, z + (0.0 if z < -24.5 else 0)), bevel=0.004)
    for s, yaw in ((-1, 180), (1, 0)):
        w.box(PAINT, (4.8, 1.0, 0.05), (-11.6, 8.3, -24.5 + s * 0.24), bevel=0.02, color=paint(GREEN))
        hand(w, "AIR + FUEL", 0.6, (-11.6, 8.0, -24.5 + s * 0.27), ry(yaw), seed=8)
    p.own_mesh("forecourt", w)
    for x in (-5.5, 5.5):
        p.put("pw_fuel_pump", (x + 0.05, 0.16, -18.3 + (0.6 if x > 0 else 0)), 180, scale=0.85)
    p.point("term_fuel", "terminal", (-5.5, 0, -20.6), 1.8, label="Fuel")
    # tyre tower
    for k in range(6):
        for i in range(3):
            a = np.radians(120 * i + 30 * k)
            p.put("pl_tyre", (-10.6 + 0.78 * np.cos(a), 0.42 * k, -11.4 + 0.78 * np.sin(a)), 60 * k + 40 * i)
    p.put("pl_rover", (16.4, 0, -15.0), 205, tint="#D9CDB8")
    p.put("pw_box_home", (-10.4, 0, 4), 90, tint="#6F7F5C")
    p.put("pl_turbine", (17.9, 0, 11))
    p.put("pw_heap_b", (17.6, 0, 3.0), 60, scale=0.8)
    p.put("pw_mast", (9, 4.6, 6), solid=False)
    for x, z, c_ in ((-9.8, -3.4, "teal"), (-9.7, -5.0, "white")):
        p.put(f"pr_crate_{c_}", (x, 0, z), 6)

    p.spawn("pad", (0, 0, 17), 0)
    p.spawn("garage", (3.2, 0, -5.5), 180)
    p.light((0, 6.4, -4), "#FFE2BC", 5, 12, shadow=True, far=100)
    p.light((0, 6.4, 4), "#FFE2BC", 4, 12, far=100)
    p.light((11, 3.3, -4), "#FFF1DE", 2.2, 8, far=60)
    p.light((11, 3.2, 5), "#FFBE7A", 2.0, 8, far=60)
    p.light((0, 4.6, -18), "#DCE8FF", 3, 12, far=160)
    p.probe((0, 4, 0), (12, 8, 16), "#A89880", 0.9)
    p.probe((11, 2, -4), (8, 4, 8), "#B5AFA6", 0.7)
    p.probe((11, 2, 5), (8, 4, 8), "#A88C70", 0.6)
    p.volume("interior_garage", "interior", (0, 4, 0), (12.6, 8, 15.8))
    p.volume("interior_shop", "interior", (11, 2, 0.5), (8.6, 4.4, 17.4))
    p.view("outside", (-19, 4.2, -39), (2, 4, -6), 66)
    p.view("garage", (4.6, 1.75, -7.4), (-2.6, 2.6, 3.5), 86)
    p.view("shop", (14.3, 1.7, -0.9), (8.5, 1.3, -6), 86)
    p.view("bedroom", (13.4, 1.7, 1.8), (9, 1.1, 7.6), 86)
    p.view("fuel", (6.5, 1.75, -26), (-3, 3.6, -14), 80)
    return p
