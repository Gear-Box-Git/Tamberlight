"""The still hub of Corrin Ring: World's Body 5. Origin at the hub centre, +Y along the wheel's axis.

The home hangar (its own place, corrin_hangar) hangs off the mast at HANGAR with the same axes.
"""
import numpy as np

from ..kit.mesh import Mesh, align_y, rx, ry, rz
from ..kit.place import Kit, Place
from ..kits.station import KIT as STATION, drum_dark, module

HANGAR = (0.0, 60.0, -63.0)  # any closer and the corners of the four homes touch
KIT = Kit("corrin_hub_parts")
UP = rx(-90)  # turns a module's length onto Y


def mast(m):
    def sec(r, y0, y1, seed, windows=0.6, dark=False, seg=24):
        t = Mesh()
        if dark:
            drum_dark(t, r, y1 - y0, seg=seg, bars=32, rings=4)
        else:
            module(t, r=r, length=y1 - y0, seg=seg, seed=seed, windows=windows, ribs=4)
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
        m.lathe("steel_dark", [(r - 4, -0.9), (r, -0.9), (r, 0.9), (r - 4, 0.9)], (0, y, 0), seg=32)
    # round control sphere on top, tapering to the mast head
    m.lathe("steel_dark", [(8, 131), (8, 134)], seg=24)
    m.sphere("white_panel", 12.5, (0, 144, 0), seg=32, rings=20)
    for k, y in enumerate((138, 142.5, 147, 151)):
        r = np.sqrt(12.5 ** 2 - (y - 144) ** 2)
        m.lathe("steel", [(r + 0.02, y - 0.3), (r + 0.25, y - 0.3), (r + 0.25, y + 0.3), (r + 0.02, y + 0.3)], seg=32)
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
    # service pods bolted on
    g = np.random.default_rng(4)
    for _ in range(26):
        y = [-60, -40, -20, 18, 40, 95, 108][g.integers(7)] + 5 * g.random()
        r = {-60: 9.5, -40: 12.5, -20: 14, 18: 15, 40: 12.5, 95: 12, 108: 12}[min((-60, -40, -20, 18, 40, 95, 108), key=lambda v: abs(v + 2.5 - y))]
        q = ry(360 * g.random())
        s = 1.5 + 3 * g.random(3)
        m.box(["white_panel", "wall_panel", "wall_panel_dark"][g.integers(3)], s, q @ np.array([r + s[0] / 2 - 0.2, y, 0]), q, bevel=0.15)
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
    m.slab("wall_panel_dark", -13, 13, 57.5, 79, -29.0, -11, bevel=0.3)
    for i in range(6):
        for s in (-1, 1):
            m.slab("white_panel", s * 13 - 0.35, s * 13 + 0.35, 58 + 3.5 * i, 61.2 + 3.5 * i, -28.4, -12, bevel=0.1)
    for i in range(6):
        for y, t in ((79.1, 0.5), (57.4, 0.5)):
            m.slab("white_panel" if i != 2 else "orange_panel", -12.9 + 4.3 * i, -8.9 + 4.3 * i, y - t / 2, y + t / 2, -28.4, -12, bevel=0.1)
    for s in (-1, 1):  # raking struts and pipes
        for y in (62, 76):
            m.rod("steel", (s * 24, y, -28.9), (s * 9, y, -10), 0.7, seg=10)
        m.rod("orange_panel", (s * 14.4, 80, -29), (s * 9, 86, -8), 0.5, seg=10)
    m.collide((26, 21.5, 18), (0, 68.25, -20))
    return m


def hangar_block(m):
    """A neighbour's shut hangar. Floor centre at the origin, door to -Z, neck to +Z."""
    x, y0, y1, z0, z1 = 22, -2, 20, -31, 31
    m.slab("wall_panel_dark", -x, x, y0, y1, z0, z1, bevel=0.4)
    g = np.random.default_rng(6)
    for i in range(8):
        z = z0 + 7.75 * (i + 0.5)
        for j in range(4):
            for s in (-1, 1):
                mat = "orange_panel" if g.random() < 0.06 else "wall_panel" if g.random() < 0.35 else "wall_panel_dark" if g.random() < 0.15 else "white_panel"
                y = y0 + 5.5 * (j + 0.5)
                m.box(mat, (0.5, 5.2, 7.4), (s * x, y, z), bevel=0.08)
                if j == 2 and g.random() < 0.7:
                    m.box("window_warm", (0.12, 1.0, 5.0), (s * (x + 0.26), y + 1, z), bevel=0)
        for j in range(5):
            mat = "wall_panel" if g.random() < 0.4 else "wall_panel_dark" if g.random() < 0.15 else "white_panel"
            for y in (y1, y0):
                m.box(mat, (8.5, 0.5, 7.4), (-17.6 + 8.8 * j, y, z), bevel=0.08)
        m.box("steel", (2 * x + 1.6, 0.8, 0.7), (0, y1 + 0.4, z0 + 7.75 * i), bevel=0)
    # roof plant and side ribs, so it never reads as a bare box
    for i in range(9):
        q = 2 + 4 * g.random(3) * (1, 0.6, 1)
        m.box(["wall_panel", "white_panel", "steel_dark"][g.integers(3)], q, (-16 + 32 * g.random(), y1 + q[1] / 2, -22 + 48 * g.random()), bevel=0.15)
    m.rod("white_panel", (-12, y1 + 1.8, -20), (-12, y1 + 1.8, 24), 1.3, seg=12, caps=True)
    m.rod("orange_panel", (15, y1 + 1.2, -12), (15, y1 + 1.2, 28), 0.6, seg=10, caps=True)
    for i in range(5):
        for s in (-1, 1):
            m.box("steel", (1.0, y1 - y0 + 1, 0.8), (s * (x + 0.4), (y0 + y1) / 2, z0 + 0.4 + 15.3 * i), bevel=0)
    # door: yellow frame, five glazed bays
    w, h = 34, 14
    for s in (-1, 1):
        m.slab("yellow", s * w / 2 - 0.6, s * w / 2 + 0.6, 0, h + 1.2, z0 - 0.7, z0 + 0.1, bevel=0.1)
        m.slab("white_panel", *sorted((s * (w / 2 + 0.7), s * x)), y0, y1, z0 - 0.35, z0, bevel=0.1)
    m.slab("yellow", -w / 2, w / 2, h, h + 1.2, z0 - 0.7, z0 + 0.1, bevel=0.1)
    m.slab("white_panel", -w / 2, w / 2, h + 1.3, y1, z0 - 0.35, z0, bevel=0.1)
    m.slab("steel_dark", -w / 2, w / 2, y0, 0, z0 - 0.5, z0, bevel=0.1)
    for i in range(5):
        bx = -w / 2 + w / 5 * (i + 0.5)
        m.box("steel", (0.5, h, 0.5), (bx - w / 10, h / 2, z0 - 0.3), bevel=0)
        for k, y in enumerate((3.2, 9.4)):
            m.box("window_warm", (w / 5 - 0.9, 5.6, 0.1), (bx, y + 0.4, z0 - 0.1), bevel=0, color=0.55 + 0.35 * ((i * 3 + k) % 4 == 1))
    m.box("steel", (w, 0.5, 0.4), (0, 6.8, z0 - 0.3), bevel=0)
    for s in (-1, 1):
        m.sphere("lamp_amber", 0.5, (s * (x - 1.5), y1 + 0.7, z0 + 1), seg=8, rings=4)
    m.slab("wall_panel_dark", -11, 11, 0, 17, z1, z1 + 24, bevel=0.4)
    for i in range(3):
        m.slab("white_panel", -11.4, 11.4, -0.4, 17.4, z1 + 1 + 7.5 * i, z1 + 6.5 + 7.5 * i, bevel=0.2)
    m.collide((2 * x + 1, y1 - y0 + 1, z1 - z0), (0, (y0 + y1) / 2, 0)).collide((23, 18, 24), (0, 8.5, z1 + 12))
    return m


def dock_arm(m, seed):
    """Lattice boom along +X from the mast head, with modules and docking collars."""
    g = np.random.default_rng(seed)
    K = STATION.pieces
    L = 8 if seed % 2 else 10
    x1 = 8 + 12 * L
    m.rod("wall_panel", (6, 0, 0), (x1, 0, 0), 1.1, seg=10)
    for y in (-1.9, 1.9):
        for z in (-1.9, 1.9):
            m.beam("steel", (8, y, z), (x1, y, z), 0.5)
    for i in range(3 * L):
        x, s = 8 + 4 * i, 1 if i % 2 else -1
        for z in (-1.9, 1.9):
            m.beam("steel", (x, -1.9 * s, z), (x + 4, 1.9 * s, z), 0.3)
            m.beam("steel", (x, z, -1.9 * s), (x + 4, z, 1.9 * s), 0.3)
    for i in range(L):
        m.rod("white_panel", (9 + 12 * i, 0, 0), (12 + 12 * i, 0, 0), 1.5, seg=12, caps=True)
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


hangar_block(KIT.add("hub_hangar_block", Mesh()))
dock_arm(KIT.add("hub_dock_arm_a", Mesh()), 1)
dock_arm(KIT.add("hub_dock_arm_b", Mesh()), 2)


neck(KIT.add("hub_hangar_neck", Mesh()))
HOMES = (0, 90, 180, 270)  # one home hangar per player, turned about +Y


def add(p):
    for n, f in (("hub_mast", mast), ("hub_tail", tail)):
        p.own_mesh(n, f(Mesh()))
    for a in HOMES:
        p.put("hub_hangar_neck", yaw=a)
    # Shut hangars above, turned half way between.
    for a, r, y in ((135, 64, 90), (225, 64, 90)):
        at = ry(a) @ np.array([0, y, -r])
        p.put("hub_hangar_block", at, yaw=a)
    # Arms point away from -Z, where ships come and go.
    for a, y, k in ((-20, 127, "a"), (35, 138, "b"), (95, 129, "a"), (155, 140, "b"), (205, 126, "a")):
        p.put(f"hub_dock_arm_{k}", (0, y, 0), yaw=-a)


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
