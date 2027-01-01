"""The still hub of Corrin Ring: World's Body 5. Origin at the hub centre, +Y along the wheel's axis.

The home hangar (its own place, corrin_hangar) hangs off the mast at HANGAR with the same axes.
"""
import numpy as np

from ..kit.mesh import Mesh, align_y, rx, ry, rz
from ..kit.place import Kit, Place
from ..kits import hullwork as hw
from ..kits.station import KIT as STATION, drum_dark, module

HANGAR = (0.0, 60.0, -63.0)  # any closer and the corners of the four homes touch
KIT = Kit("corrin_hub_parts")
UP = rx(-90)  # turns a module's length onto Y


def mast(m):
    def sec(r, y0, y1, seed, windows=0.6, dark=False, seg=48):
        t = Mesh()
        if dark:
            drum_dark(t, r, y1 - y0, seg=seg, bars=32, rings=4)
        else:
            module(t, r=r, length=y1 - y0, seg=seg, seed=seed, windows=windows, ribs=4, near="~450")
        m.merge(t, (0, (y0 + y1) / 2, 0), UP, col=False)
        m.collide((r * 1.75, y1 - y0, r * 1.75), (0, (y0 + y1) / 2, 0))
        m.collide((r * 1.3, y1 - y0, r * 2), (0, (y0 + y1) / 2, 0)).collide((r * 2, y1 - y0, r * 1.3), (0, (y0 + y1) / 2, 0))

    sec(9.5, -72, -52, 1, 0.5)
    sec(12.5, -51, -30, 2, 0.8)
    sec(14, -29, -10.5, 3, 0.7)
    m.cyl("steel_dark", 11.5, 22, (0, -11, 0), seg=32)  # bearing inside the turning collar
    sec(15, 10.5, 27, 4, 0.8)
    sec(12.5, 28, 50, 5, 0.6)
    sec(14, 51, 84, 6, 0.4, dark=False)
    sec(12, 85, 118, 7, 0.75)
    sec(9.5, 119, 131, 8, dark=True)
    # collars between the steps
    for y, r in ((-51.5, 13.4), (-29.5, 15), (27.5, 16), (50.5, 15.2), (84.5, 15.2), (118.5, 13)):
        m.lathe("hull_dark", [(r - 4, -0.9), (r - 0.2, -0.9), (r, -0.7), (r, 0.7), (r - 0.2, 0.9), (r - 4, 0.9)], (0, y, 0), seg=64)
    # round control sphere on top, tapering to the mast head
    m.lathe("steel_dark", [(8, 131), (8, 134)], seg=24)
    m.sphere("hull_white", 12.5, (0, 144, 0), seg=64, rings=32)
    for k, y in enumerate((138, 142.5, 147, 151)):
        r = np.sqrt(12.5 ** 2 - (y - 144) ** 2)
        m.lathe("steel", [(r + 0.02, y - 0.3), (r + 0.25, y - 0.3), (r + 0.25, y + 0.3), (r + 0.02, y + 0.3)], seg=64)
        for i in range(24):
            if (i * 7 + k * 5) % 9 > 3 and k != 3:
                q = ry(15 * i)
                yy = y + 2.0
                rr = np.sqrt(12.5 ** 2 - (yy - 144) ** 2)
                m.box("window_warm", (0.3, 0.9, 1.9), q @ np.array([rr, yy, 0]), q, bevel=0)
    m.collide((21, 22, 21), (0, 144, 0))
    m.lathe("steel", [(4.5, 155), (5, 156), (5, 162), (4.2, 163), (3.2, 163), (3.2, 160), (0, 160)], seg=24)
    for i, (x, z, h) in enumerate(((1.8, 0, 11), (-1.5, 1.2, 7), (0, -2, 9))):
        m.rod("steel", (x, 160, z), (x, 160 + h, z), 0.14, seg=6)
        m.sphere("lamp_red", 0.4, (x, 160 + h, z), seg=8, rings=4)
    # equipment bolted on between the frames
    g = np.random.default_rng(4)
    for k in range(30):
        y, r = [(-62, 9.5), (-40, 12.5), (-20, 14), (19, 15), (39, 12.5), (100, 12), (110, 12), (68, 14)][k % 8]
        q = ry(360 * g.random())
        at = q @ np.array([r - 0.05, y + 4 * g.random() - 2, 0])
        kind = ("cabinets", "bottles", "vents", "radiator")[k % 4]
        hw.fit(m, kind, at, q @ ry(90), 5.0, 4.0, k)
    return m


def tail(m):
    """Lattice below the hub: solar wings, heat panels and the big dish."""
    c = 3.0
    p = lambda f, y: ry(90 * f) @ np.array([c, y, c])
    for k in range(9):
        y, y2 = -72 - 5 * k, -77 - 5 * k
        for f in range(4):
            m.beam("steel", p(f, y), p(f, y2), 0.45)
            m.beam("steel", p(f, y2), p(f + 1, y2), 0.3)
            m.beam("steel", p(f, y), p(f + 1, y2), 0.24)
    m.collide((7, 48, 7), (0, -96, 0))
    m.cyl("wall_panel", 4.6, 5, (0, -120, 0), seg=20, bevel=0.5)
    m.lathe("white_panel", [(0.6, -120), (4, -121.4), (7, -124), (9, -127.5)], seg=32)
    m.lathe("wall_panel", [(9, -127.7), (7, -124.3), (4, -121.8), (0, -120.6)], seg=32)
    for f in range(3):
        m.rod("steel", ry(120 * f) @ np.array([7, -124.2, 0]), (0, -132, 0), 0.14, seg=6)
    m.cyl("steel_dark", 0.8, 1.6, (0, -133, 0), seg=10)
    for y, w in ((-84, 1.0), (-106, 0.85)):
        for f in (0, 1):
            q = ry(180 * f + 25)
            m.beam("steel", q @ np.array([2, y, 0]), q @ np.array([2 + 62 * w, y, 0]), 0.8)
            for i in range(7):
                for s in (-1, 1):
                    at = q @ np.array([7.5 + 8.6 * w * i, y, s * 6.6])
                    m.box("solar", (8.0 * w, 0.16, 12), at, q @ rx(18), bevel=0)
                    m.box("steel_bright", (8.3 * w, 0.1, 12.3), at + q @ np.array([0, -0.12, 0]), q @ rx(18), bevel=0)
                    for n in (-1, 0, 1):
                        m.box("steel", (8.0 * w, 0.04, 0.12), at + q @ rx(18) @ np.array([0, 0.1, 3 * n]), q @ rx(18), bevel=0)
            m.collide((62 * w, 6, 25), q @ np.array([2 + 31 * w, y, 0]), q)
    return m


def neck(m):
    """Joins the home hangar's back wall (z = -29, y 58..82) to the mast."""
    y0, y1, z0, z1 = 57.5, 79.0, -29.0, -11.0
    zc = z0 + 2.6  # behind the car of the lift to the Ring, which stands in here
    m.slab("hull_white", -13, 13, y0, y1, zc, z1, bevel=0)
    for a, b, c, d in ((-13, -12, y0, y1), (12, 13, y0, y1), (-12, 12, y1 - 1, y1), (-12, 12, y0, y0 + 1)):
        m.slab("hull_white", a, b, c, d, z0, zc, bevel=0)
    for z in (-27.6, -20, -12.4):
        for s in (-1, 1):
            hw.frame(m, (s * 13, y0, z), (s * 13, y1, z), (s, 0, 0))
        hw.frame(m, (-13, y1, z), (13, y1, z), (0, 1, 0))
        hw.frame(m, (-13, y0, z), (13, y0, z), (0, -1, 0))
    for s in (-1, 1):
        for y in (y0, y1):
            m.box("hull_grey", (0.9, 0.9, z1 - z0), (s * 13, y, (z0 + z1) / 2), bevel=0.2)
        for i, z in enumerate((-23.8, -16.2)):
            for j, y in enumerate((61.0, 66.0, 71.0, 76.0)):
                kind = (("windows", "pipes", "windows", "radiator"), ("vents", "windows", "bottles", "windows"))[i][j]
                hw.fit(m, kind, (s * 13, y, z), ry(90 * s), 6.6, 4.4, i + j)
            hw.fit(m, ("radiator", "cabinets")[i], (6.5 * s, y1, z), rx(-90), 9.0, 6.4, i)
            hw.fit(m, "pipes", (6.5 * s, y0, z), rx(90), 11.0, 6.4, i)
    for s in (-1, 1):  # raking struts and pipes
        for y in (62, 76):
            m.rod("steel", (s * 24, y, -28.9), (s * 9, y, -10), 0.7, seg=14)
            m.rod("steel_dark", (s * 24, y, -29.0), (s * 23.4, y, -28.2), 1.1, seg=14, caps=True)
        m.rod("hull_orange", (s * 14.4, 80, -29), (s * 9, 86, -8), 0.5, seg=14)
    m.collide((26, 21.5, z1 - zc), (0, 68.25, (z1 + zc) / 2))
    for a, b, c, d in ((-13, -2, y0, y1), (2, 13, y0, y1), (-2, 2, 63.4, y1), (-2, 2, y0, 59.6)):
        m.collide((b - a, d - c, zc - z0), ((a + b) / 2, (c + d) / 2, (z0 + zc) / 2))
    return m


def hangar_block(m):
    """A neighbour's shut hangar. Floor centre at the origin, door to -Z, neck to +Z."""
    x, y0, y1, z0, z1 = 22, -2, 20, -31, 31
    m.slab("hull_white", -x, x, y0, y1, z0, z1, bevel=0)
    fz = [z0 + 0.4 + 8.743 * i for i in range(8)]
    plan = {-1: ("radiator hatch pipes windows2 radiator pipes cabinets", "bottles windows sign sign plate vents windows", "windows vents windows pipes windows cabinets windows"),
            1: ("pipes radiator windows2 hatch radiator bottles pipes", "windows plate vents windows sign sign windows", "windows cabinets windows windows vents plate windows")}
    for s in (-1, 1):
        rot = ry(90 * s)
        for z in fz:
            hw.frame(m, (s * x, y0, z), (s * x, y1, z), (s, 0, 0))
        for i in range(7):
            z = (fz[i] + fz[i + 1]) / 2
            for y in (6.2, 13.2):
                m.box("hull_grey", (0.3, 0.34, 8.1), (s * (x + 0.12), y, z), bevel=0.04)
            m.box("hull_dark", (0.5, 2.3, 8.1), (s * (x + 0.2), y0 + 1.3, z), bevel=0.06)
            for t, (a, b) in enumerate(((0.9, 5.8), (6.8, 12.8), (13.8, 19.6))):
                kind = plan[s][t].split()[i]
                if kind != "sign":
                    hw.fit(m, kind, (s * x, (a + b) / 2, z), rot, 7.6, b - a, i + 2 * t)
        n = [i for i, kind in enumerate(plan[s][1].split()) if kind == "sign"][::-s]
        for i, word, size, y in ((n[0], "CORRIN", 1.75, 8.9), (n[1], "HUB", 2.4, 8.6)):
            m.text("black", word, size, (s * (x + 0.02), y, (fz[i] + fz[i + 1]) / 2), rot, 0.0, track=0.05)
        for y in (y0, y1):
            m.box("hull_grey", (0.9, 0.9, z1 - z0 + 0.4), (s * x, y, 0), bevel=0.2)
        for z in (z0, z1):
            m.box("hull_grey", (0.9, y1 - y0 + 0.9, 0.9), (s * x, (y0 + y1) / 2, z), bevel=0.2)
    for z in fz:
        hw.frame(m, (-x, y1, z), (x, y1, z), (0, 1, 0))
        hw.frame(m, (-x, y0, z), (x, y0, z), (0, -1, 0))
    for i in range(7):
        z = (fz[i] + fz[i + 1]) / 2
        for k, cx in enumerate((-15, 0, 15)):
            hw.fit(m, ("radiator", "bottles", "vents", "plate", "radiator", "cabinets")[(i * 2 + k) % 6], (cx, y1, z), rx(-90), 11.0, 7.0, i)
        hw.fit(m, ("pipes", "radiator")[i % 2], (0, y0, z), rx(90), 22, 6.4, i)
    m.rod("hull_white", (-7.6, y1 + 1.8, -20), (-7.6, y1 + 1.8, 24), 1.1, seg=20, caps=True)
    m.rod("hull_orange", (7.6, y1 + 1.2, -12), (7.6, y1 + 1.2, 28), 0.6, seg=16, caps=True)
    # door: a deep frame, five shut leaves with lit panes, lamps and a sill
    w, h = 34, 14
    back = ry(180)
    for s in (-1, 1):
        m.slab("yellow", s * w / 2 - 0.6, s * w / 2 + 0.6, 0, h + 1.2, z0 - 0.9, z0 + 0.1, bevel=0.1)
        for k in range(10):
            m.box("black", (0.8, 0.24, 0.01), (s * w / 2, 1.0 + 1.35 * k, z0 - 0.903), rz(40 * s), bevel=0)
        hw.ladder(m, (s * 19.6, 8, z0), back, 17)
    m.slab("yellow", -w / 2, w / 2, h, h + 1.2, z0 - 0.9, z0 + 0.1, bevel=0.1)
    m.slab("hull_dark", -w / 2, w / 2, y0, 0, z0 - 0.7, z0, bevel=0.1)
    hw.windows(m, (0, 17.6, z0), back, 5)
    for sx in (-10, 10):
        hw.windows(m, (sx, 17.6, z0), back, 4, lit=(1, 0, 1, 1))
    for i in range(5):
        bx = -w / 2 + w / 5 * (i + 0.5)
        ww = w / 5 - 0.12
        m.box("hull_grey", (ww, h, 0.3), (bx, h / 2, z0 - 0.12 - 0.12 * (i % 2)), bevel=0.05)
        for k, y in enumerate((3.4, 10.2)):
            zf = z0 - 0.27 - 0.12 * (i % 2)
            hw.plate(q := Mesh(), "steel_dark", ww - 0.7, 5.6, 0.1, 0.2, hole=(ww - 1.2, 5.0, 0.12))
            m.merge(q, (bx, y, zf), back, col=False)
            m.box("window_warm", (ww - 1.2, 5.0, 0.02), (bx, y, zf - 0.01), bevel=0, color=0.2 + 0.25 * ((i * 3 + k) % 4 == 1))
            for j in (-1, 0, 1):
                m.box("steel_dark", (0.09, 5.0, 0.06), (bx + j * (ww - 1.2) / 4, y, zf - 0.03), bevel=0)
    for s in (-1, 1):
        m.sphere("lamp_amber", 0.5, (s * (x - 1.5), y1 + 0.7, z0 + 1), seg=14, rings=8)
    m.slab("hull_white", -11, 11, 0, 17, z1, z1 + 24, bevel=0)
    for z in (z1 + 1, z1 + 8.5, z1 + 16, z1 + 23.4):
        for s in (-1, 1):
            hw.frame(m, (s * 11, 0, z), (s * 11, 17, z), (s, 0, 0))
        hw.frame(m, (-11, 17, z), (11, 17, z), (0, 1, 0))
        hw.frame(m, (-11, 0, z), (11, 0, z), (0, -1, 0))
    for i in range(3):
        for s in (-1, 1):
            for j, y in enumerate((3.2, 8.5, 13.8)):
                hw.fit(m, ("windows", "pipes", "radiator", "vents", "windows")[(i * 2 + j) % 5], (s * 11, y, z1 + 4.75 + 7.5 * i), ry(90 * s), 6.4, 4.6, i + j)
    m.collide((2 * x + 1, y1 - y0 + 1, z1 - z0), (0, (y0 + y1) / 2, 0)).collide((23, 18, 24), (0, 8.5, z1 + 12))
    return m


def dock_arm(m, seed):
    """Lattice boom along +X from the mast head, with modules and docking collars."""
    g = np.random.default_rng(seed)
    K = STATION.pieces
    L = 8 if seed % 2 else 10
    x1 = 8 + 12 * L
    m.rod("hull_grey", (6, 0, 0), (x1, 0, 0), 1.1, seg=18)
    for y in (-1.9, 1.9):
        for z in (-1.9, 1.9):
            m.beam("steel", (8, y, z), (x1, y, z), 0.5)
    for i in range(3 * L):
        x, s = 8 + 4 * i, 1 if i % 2 else -1
        for z in (-1.9, 1.9):
            m.beam("steel", (x, -1.9 * s, z), (x + 4, 1.9 * s, z), 0.3)
            m.beam("steel", (x, z, -1.9 * s), (x + 4, z, 1.9 * s), 0.3)
    for i in range(L):
        m.rod("hull_white", (9 + 12 * i, 0, 0), (12 + 12 * i, 0, 0), 1.5, seg=20, caps=True)
    m.collide((12 * L, 3.4, 3.4), (8 + 6 * L, 0, 0))
    for i in range(L):
        x, u = 14 + 12 * i, g.random()
        s = 1 if i % 2 else -1
        if u < 0.45:
            m.merge(K["ex_module_small"], (x, s * 5, 0), ry(90), scale=(1, 1, 1.25))
        elif u < 0.6:
            m.merge(K["ex_tanks"], (x, 3.6, 0), ry(90), scale=0.85)
        elif u < 0.85:
            m.merge(K["ex_dock_collar"], (x, 0, 4.0), scale=1.5)
            m.rod("white_panel", (x, 0, 1), (x, 0, 1.6), 2.4, seg=16, caps=True)
            m.merge(K["ex_module_small"], (x, 0, -6))
    x = 14 + 12 * L
    m.merge(K["ex_module_small"], (x - 2, 0, 0), ry(90), scale=1.25)
    m.merge(K["ex_dock_collar"], (x + 5.5, 0, 0), ry(90), scale=1.5)
    for s in (-1, 1):
        m.merge(K["ex_solar_wing"], (x - 14, 1.6, s * 1.5), ry(-90 * s) @ rx(70), scale=(0.62, 1, 0.8), col=False)
    m.sphere("lamp_red", 0.5, (x + 1, 4.6, 0), seg=8, rings=4)
    m.sphere("lamp_green", 0.4, (x + 7, 2.8, 0), seg=8, rings=4)
    return m


hw.pieces(KIT, "hub_hangar_block", hangar_block(Mesh()), (0, 9, 12))
hw.pieces(KIT, "hub_dock_arm_a", dock_arm(Mesh(), 1), (60, 0, 0))
hw.pieces(KIT, "hub_dock_arm_b", dock_arm(Mesh(), 2), (70, 0, 0))


hw.pieces(KIT, "hub_hangar_neck", neck(Mesh()), (0, 68, -20))
HOMES = (0, 90, 180, 270)  # one home hangar per player, turned about +Y


def add(p):
    for n, f in (("hub_mast", mast), ("hub_tail", tail)):
        hw.own(p, n, f(Mesh()))
    for a in HOMES:
        hw.put_all(p, "hub_hangar_neck", yaw=a)
    # Shut hangars above, turned half way between.
    for a, r, y in ((135, 64, 90), (225, 64, 90)):
        at = ry(a) @ np.array([0, y, -r])
        hw.put_all(p, "hub_hangar_block", at, yaw=a)
    # Arms point away from -Z, where ships come and go.
    for a, y, k in ((-20, 127, "a"), (35, 138, "b"), (95, 129, "a"), (155, 140, "b"), (205, 126, "a")):
        hw.put_all(p, f"hub_dock_arm_{k}", (0, y, 0), yaw=-a)


def build():
    KIT.save()
    p = Place("corrin_hub", [KIT])
    add(p)
    hx, hy, hz = HANGAR
    p.spawn("hangar_origin", HANGAR)
    for i, a in enumerate(HOMES):
        p.spawn(f"hangar_origin_{i + 1}", ry(a) @ np.array(HANGAR), yaw=a)
    for i, x in enumerate((-90, 0, 90)):
        p.spawn(f"queue_{i + 1}", (x, hy + 20, hz - 635), yaw=180)
    for i, a in enumerate(HOMES):
        size = (505, 40, 60) if a % 180 else (60, 40, 505)
        p.volume(f"hangar_approach_{i + 1}", "keep_clear", ry(a) @ np.array([0, hy + 14, -350.5]), size)
    p.volume("hub_nofly", "nofly", (0, 20, 30), (240, 320, 240))
    p.view("mast", (170, 130, -260), (0, 55, 0), 60)
    return p
