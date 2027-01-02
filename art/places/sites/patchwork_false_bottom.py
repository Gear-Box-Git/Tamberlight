"""False Bottom: a dead freighter in the Grindstone that is not quite dead. Junk shop above, something else below.

Frame: origin on the deck, open cargo mouth at -Z, engines at +Z.
    outside      a landing deck of scrap plate hung in front of the cargo mouth, long enough for a Tern
    upper deck   cargo mouth, junk shop, a shelf that slides, back room with a stair
    lower deck   market, cells, and a crawl room with a ladder up to a loose plate in the pad deck
"""
import numpy as np

from ..kit.mesh import Mesh, rx, ry, rz
from ..kit.place import Place
from ..kits import patchwork as pw, patchwork_land as pl, props_burrow as pb, props_patchwork as sv
from ..kits.patchwork import DARK, DOORS, GREEN, GREY, ORANGE, PAINT, hand, leaf, paint, room, stairs_for
from ..kits.station import KIT as STATION

SITE = dict(space="grindstone", radius=120.0, type="smugglers' den")
R, RI = 11.6, 10.9
Z0, ZB, Z1 = -34.0, -6.2, 28.0     # mouth, bulkhead, tail
LOW, RUN = -4.4, 5.75
SX, ST = 5.2, 10.0                 # stair: middle, and where it meets the upper floor
HATCH = (0.0, -8.0)                # loose plate
DX, DZ = 18.0, -82.0               # landing deck: half its width, and its far edge


def build():
    p = Place("false_bottom", [pw.KIT, pw.GOODS, pl.KIT, STATION])
    for f in (hull, landing, mouth, junk, back_room, market, crawl):
        f(p)
    down = (0, -9.81, 0)
    p.volume("gravity_deck", "gravity", (0, 4.5, (Z0 + ZB) / 2), (2 * RI, 9, ZB - Z0), down)
    p.volume("gravity_landing", "gravity", (0, 4.5, (DZ + Z0) / 2), (2 * DX, 9, Z0 - DZ), down)
    p.volume("gravity_rooms", "gravity", (0, -0.2, 5.5), (17, 9.4, 30), down)
    p.volume("interior", "interior", (0, -0.2, 5.6), (16.6, 9.2, 30))
    p.view("outside", (-34, 13, -70), (2, 0, -6), 60)
    p.view("outside_back", (36, 14, 66), (0, 0, 8), 60)
    return p


def hull(p):
    m = Mesh()
    pw.hull(m, R, Z0 + 2, Z1, 404, seg=26, windows=0.0)
    pw.dome(m, R, Z1, 1, 405, seg=26, depth=0.45)
    # torn lip where the nose came off
    g = np.random.default_rng(8)
    for i in range(52):
        a = 360 / 52 * i
        q, L = rz(a), 0.6 + 2.6 * g.random() ** 2
        m.box(PAINT, (0.12, 1.3, L), q @ np.array([R - 0.05, 0, 0]) + [0, 0, Z0 + 2 - L / 2], q @ ry(g.uniform(-9, 14)), bevel=0, color=pw.pick(g, i // 9))
        if i % 4 == 0:
            m.beam("rust", q @ np.array([R - 0.4, 0, 0]) + [0, 0, Z0 + 2], q @ np.array([R - 0.6 + g.uniform(-0.8, 0.8), 0, 0]) + [0, 0, Z0 + 1 - 3.4 * g.random()], 0.22)
    m.lathe("rust", [(R - 0.8, -0.3), (R + 0.3, -0.3), (R + 0.3, 0.3), (R - 0.8, 0.3)], (0, 0, Z0 + 2), rx(90), seg=36)
    # four cold engines, one missing its bell
    for i, (x, y) in enumerate(((-4.6, 4.6), (4.6, 4.6), (-4.6, -4.6), (4.6, -4.6))):
        m.cyl("steel_dark", 2.2, 2.2, (x, y, Z1 + 1.0), rx(90), seg=40)
        if i != 1:
            m.lathe("rust", [(1.2, 0), (1.9, 1.6), (3.0, 5.2), (2.9, 5.2), (1.8, 1.6), (1.1, 0.1), (0, 0.1)], (x, y, Z1 + 2.05), rx(90), seg=40, crease=70)
    # tail fins and the stump of a bridge tower
    for a in (90, 215, 325):
        q = rz(a)
        for k in range(5):
            m.box(PAINT, (2.2, 0.5, 11 - 1.6 * k), q @ np.array([R + 0.8 + 2.05 * k, 0, 0]) + [0, 0, 18 + 0.9 * k], q, bevel=0.06, color=paint(["#6B655E", "#8A8478", "#6B655E", "#9A4A38", "#6B655E"][k]))
    m.box(PAINT, (7, 4.5, 8), (0, R + 1.6, 2), bevel=0.25, color=paint(GREY))
    m.box("black", (6.2, 1.2, 0.2), (0, R + 2.6, -2.05), bevel=0)
    # shut off under the deck, so nobody asks what is down there
    m.prism(PAINT, [(R * np.cos(t), R * np.sin(t)) for t in np.linspace(0, np.pi, 25)], 0.2, (0, -0.4, Z0 + 2.2), rx(90), color=paint("#5A544C"))
    for i in range(9):
        m.box("rust", (0.16, np.sqrt(max(R * R - (2.4 * (i - 4)) ** 2, 1)) - 0.6, 0.2), (2.4 * (i - 4), -0.4 - (np.sqrt(max(R * R - (2.4 * (i - 4)) ** 2, 1)) - 0.6) / 2, Z0 + 2.1), bevel=0)
    m.collide((2 * R, 0.8 * R, 0.3), (0, -0.4 - 0.4 * R, Z0 + 2.3))
    p.own_mesh("hull", Mesh().merge(m, tint=0.62))
    p.put("pw_mast", (2.2, R + 3.8, 3.5), solid=False)
    p.put("ex_dish", (-1.6, R + 3.8, 3.5), rot=rx(-50) @ rz(14), solid=False)
    p.put("pw_wreck_wedge", (-R - 3.4, -2, 6), 185, solid=False)
    r = np.random.default_rng(14)
    for _ in range(34):
        a, d = r.random() * 6.283, r.uniform(17, 70)
        at = np.array([d * np.cos(a), d * np.sin(a), r.uniform(-60, 60)])
        if abs(at[0]) < 30 and at[2] < 0:
            continue
        p.put("pw_debris", at, 360 * r.random(), scale=r.uniform(0.5, 1.9), tint=0.6, solid=False)
    p.volume("hull_nofly", "nofly", (0, 2, 11), (24, 34, 34))
    p.volume("approach", "keep_clear", (0, 52, (DZ + Z0) / 2), (40, 80, 60))


def landing(p):
    """Scrap plate on two old keels, outside the mouth: a ship of a Tern's size comes straight down on it."""
    g = np.random.default_rng(31)
    for i in range(9):
        for k in range(12):
            p.put(f"pw_deck_{'abcd'[g.integers(4)]}", (-16 + 4 * i, 0, Z0 - 2 - 4 * k), 90 * int(g.integers(4)), tint=0.6 + 0.3 * g.random(), solid=False)
    p.collide((2 * DX, 0.3, Z0 - DZ), (0, -0.15, (DZ + Z0) / 2))
    m = Mesh()
    for s in (-1, 1):  # keels off two longer ships, let into the freighter's belly, and the ties between them
        m.box("rust", (0.9, 1.9, Z0 - DZ + 9), (s * 8.4, -1.35, (DZ + Z0) / 2 + 4.5), bevel=0.06, color=0.7)
        m.box("rust", (1.5, 0.16, Z0 - DZ + 9), (s * 8.4, -2.34, (DZ + Z0) / 2 + 4.5), bevel=0.03, color=0.6)
        m.slab("steel_dark", *sorted((s * DX, s * (DX - 0.25))), -0.75, -0.06, DZ, Z0, bevel=0.03)
        for k in range(9):
            z = Z0 - 3 - 5.25 * k
            m.beam("steel_dark", (s * (DX - 0.2), -0.5, z), (s * 8.8, -2.1, z), 0.24)
            m.beam("steel_dark", (-8.4 * s, -2.1, z), (8.4 * s, -0.55, z - 2.6), 0.18)
    for k in range(10):
        m.box("steel_dark", (2 * DX - 0.3, 0.34, 0.3), (0, -0.53, Z0 - 0.4 - 5.22 * k), bevel=0.02)
    for z in (DZ + 0.12, Z0 - 0.12):
        m.slab("steel_dark", -DX, DX, -0.75, -0.06, z - 0.12, z + 0.12, bevel=0.03)
    m.collide((18.3, 2.1, Z0 - DZ + 9), (0, -1.35, (DZ + Z0) / 2 + 4.5))
    ring = lambda r: [(r * np.cos(t), r * np.sin(t)) for t in np.linspace(0, 2 * np.pi, 48, endpoint=False)]
    m.prism("paint_white", ring(9), 0.004, (0, 0.007, -58), holes=[ring(8.55)], bottom=False, color=0.6)
    hand(m, "WIPE YOUR FEET", 1.2, (0, 0.007, -57.6), ry(180) @ rx(-90), color=ORANGE, seed=6, depth=0.004)
    for s in (-1, 1):
        pl.rail(m, (s * (DX - 0.3), 0, Z0 - 0.3), (s * (DX - 0.3), 0, DZ + 0.3))
        pl.rail(m, (s * (DX - 0.3), 0, Z0 - 0.3), (s * (R - 0.6), 0, Z0 - 0.3), first=False)
    pl.rail(m, (-DX + 0.3, 0, DZ + 0.3), (DX - 0.3, 0, DZ + 0.3), first=False)
    p.own_mesh("landing", m)
    for s in (-1, 1):
        for k in range(7):
            p.put("pw_deck_lamp", (s * (DX - 0.7), 0, Z0 - 2.5 - 7.1 * k), solid=False)
        p.light((s * 7.2, 8.3, Z0 + 0.8), "#FFD3A0", 8, 48, spot=50, aim=(-s * 0.1, -0.5, -1), shadow=s > 0, far=260)
        m = Mesh()     # the lamp itself, on the mouth's torn lip
        m.box("steel_dark", (0.7, 0.5, 0.4), (s * 7.2, 8.35, Z0 + 1.1), rx(28), bevel=0.03)
        m.box("lamp_warm", (0.58, 0.38, 0.03), np.array([s * 7.2, 8.35, Z0 + 1.1]) + rx(28) @ np.array([0, 0, -0.21]), rx(28), bevel=0)
        m.beam("steel_dark", (s * 7.2, 8.5, Z0 + 1.2), (s * 7.5, 8.75, Z0 + 2.1), 0.12)
        p.own_mesh(f"flood_{s > 0:d}", m)
    p.volume("pad_1", "pad", (0, 13, -58), (28, 26, 45))
    p.put("pw_fuel_pump", (-16.2, 0, -39.5), 90)
    p.point("term_fuel_2", "terminal", (-14.8, 0, -39.5), 1.8, yaw=90, label="Fuel")
    p.put("pw_heap_a", (15.6, 0, -37.5), 40, scale=0.8)
    for x, z, y, c in ((-16.5, -44.5, 0, "orange"), (-16.4, -45.9, 0, "teal"), (16.4, -42.6, 0, "green")):
        p.put(f"pr_crate_{c}", (x, y, z), 6)
    p.view("landing", (-14, 1.75, -66), (3, 4, -34), 80)


def mouth(p):
    m = Mesh()
    pl.barrel(m, RI, Z0 + 2, ZB, "steel", color=0.55, rib="rust", every=4.0, solid=False)
    pl.gable(m, RI, ZB, DOORS["ostrell"][:2], mat="steel_dark", t=0.3)
    # deck, with a square left out for the loose plate
    hx, hz = HATCH
    pl.holed_floor(m, 0, -RI, RI, Z0, -5.0, hx - 0.7, hx + 0.7, hz - 0.7, hz + 0.7, t=0.4, mat="steel", color=0.7)
    pl.lining(m, RI, Z0 + 2, ZB - 0.3, 7)
    pl.gable_plates(m, RI, ZB - 0.15, DOORS["ostrell"][:2], 8)
    pl.floor_plates(m, 0, [*np.linspace(-RI, hx - 0.7, 5), *np.linspace(hx + 0.7, RI, 5)],
                    [*np.linspace(Z0 + 0.66, hz - 0.7, max(2, round((hz - 0.7 - Z0) / 2.6) + 1)), *np.linspace(hz + 0.7, -5.0, max(2, round((-5.7 - hz) / 2.6) + 1))], ((hx, hz),))
    for i in range(16):
        m.box("yellow" if i % 2 else "black", (1.32, 0.02, 0.5), (-9.9 + 1.32 * i, 0.01, Z0 + 0.4), bevel=0)
    for s in (-1, 1):
        pl.rail(m, (s * (RI - 0.3), 0, Z0 + 0.2), (s * (RI - 0.3), 0, Z0 + 2.4))
    pl.board(m, "JUNK", (0, 5.1, ZB - 0.25), 180, 1.4, back=ORANGE, seed=4, gap=0.07)
    hand(m, "HONEST PRICES", 0.42, (0, 2.95, ZB - 0.17), ry(180), seed=5)
    # the plate itself, propped open against its rail
    c, q = np.array([hx, 0.74, hz + 0.93]), rx(76)
    m.box("steel", (1.42, 0.05, 1.46), c, q, bevel=0.01, color=0.7)
    for x in (-0.45, 0, 0.45):  # ribs under it, a pull and two hinges
        m.box("steel_dark", (0.06, 0.06, 1.3), c + q @ np.array([x, -0.05, 0]), q, bevel=0.004)
    sv.grip(m, c + q @ np.array([-0.12, 0.025, -0.6]), c + q @ np.array([0.12, 0.025, -0.6]), q @ np.array([0, 0.05, 0]))
    for x in (-0.5, 0.5):
        m.box("steel_dark", (0.16, 0.012, 0.16), (hx + x, 0.006, hz + 0.78), bevel=0.002)
        m.rod("steel_satin", (hx + x - 0.07, 0.025, hz + 0.76), (hx + x + 0.07, 0.025, hz + 0.76), 0.018, seg=12, caps=True)
    for a, b, c1, d in ((-0.7, -0.64, -0.7, 0.7), (0.64, 0.7, -0.7, 0.7), (-0.64, 0.64, -0.7, -0.64), (-0.64, 0.64, 0.64, 0.7)):  # lining
        m.slab("yellow", hx + a, hx + b, -0.52, 0.006, hz + c1, hz + d, bevel=0.004)
    for a, b in (((-0.85, -0.85), (-0.85, 0.85)), ((0.85, -0.85), (0.85, 0.85)), ((-0.85, 0.85), (0.85, 0.85))):
        pl.rail(m, (hx + a[0], 0, hz + a[1]), (hx + b[0], 0, hz + b[1]), mat="steel_dark")
    p.own_mesh("mouth", m)
    p.put("pw_heap_a", (7.8, 0, -10), 30, scale=0.8)
    p.put("pw_heap_b", (-8.2, 0, -10.4), 200, scale=0.8)
    p.put("pw_fuel_pump", (-9.4, 0, -15), 90)
    p.point("term_fuel", "terminal", (-8.0, 0, -15), 1.8, label="Fuel")
    for x, z, c in ((9.2, -14.6, "teal"), (9.3, -16.0, "orange"), (9.2, -30.6, "green"), (-9.2, -30.2, "white")):
        p.put(f"pr_crate_{c}", (x, 0, z), 4)
    p.put("pr_locker", (4.2, 0, ZB - 0.43), 180)
    p.spawn("pad", (0, 0, -13), 180)
    for x in (-6, 6):
        p.light((x, 7.2, -12), "#FFB070", 8.0, 16, far=200, shadow=x > 0)
        p.light((x, 6.8, -26), "#FF7A5A", 6.4, 15, far=200)
    p.light((-2.6, 3.6, ZB - 1.9), "#FFC98A", 3.2, 8, far=100)
    p.probe((0, 5, -20), (21, 10, 27), "#6E5A4C", 0.5)
    p.view("mouth", (-7.6, 1.75, -30), (1.5, 3.0, -6), 82)


def junk(p):
    o = DOORS["ostrell"][:2]
    room(p, "harrow", -6, 6, -5, 7, doors={("z+", -4): DOORS["patch"][:2], ("z-", 0): o})
    m = Mesh()
    pl.porch(m, (0, 0, ZB), 0, 1.0, 2.0, 2.45)
    p.own_mesh("junk_porch", m)
    leaf(p, "door_junk", "ostrell", (0, 0, -5), 0, 1.6)
    # the shelf that slides: goods on the front, nothing to give it away but scratches on the floor
    k = Mesh()
    k.box("steel_dark", (2.5, 2.7, 0.06), (0, 1.36, 0.02), bevel=0)
    g = np.random.default_rng(3)
    for i, y in enumerate((0.15, 0.8, 1.45, 2.1)):
        k.box("timber", (2.45, 0.05, 0.4), (0, y, 0.24), bevel=0.004, color=0.85 + 0.05 * i)
        k.box("steel_dark", (2.45, 0.05, 0.012), (0, y, 0.445), bevel=0.002)
        sv.row(k, g, -1.18, 1.18, y + 0.025, 0.24, 0.58, sv._parts(g), budget=(1500, 3500, 3500, 2500)[i])
    for x in (-1.25, 1.25):
        k.box("rust", (0.06, 2.75, 0.46), (x, 1.375, 0.23), bevel=0.006)
    k.collide((2.5, 2.7, 0.44), (0, 1.36, 0.22))
    shelf_door(p, k)
    s = Mesh()
    for i, r_ in enumerate((0, 0.12, 0.2)):
        s.box("steel_bright", (2.6, 0.004, 0.02), (-1.9, 0.004, 6.3 + r_), ry(0.6 * i), bevel=0)
    pl.board(s, "NO REFUNDS", (2.6, 3.3, 6.71), 180, 0.42, back=GREEN, seed=9, gap=0.26)
    p.own_mesh("junk_fit", s)
    p.put("pw_stall", (2.8, 0, 3.4), 180, tint="#E8E0D0")
    p.point("term_shop", "terminal", (2.8, 0, 2.1), 1.8, label="Junk")
    for z, k in ((-3.2, ""), (-0.4, "_b"), (2.4, "_c")):
        p.put("pw_shelf" + k, (-5.6, 0, z), 90)
    p.put("pw_shelf_b", (5.6, 0, 0), -90)
    p.put("pw_heap_b", (4.6, 0, -3.4), 30, scale=0.6)
    p.put("pw_engine_stand", (-2.2, 0, -1.0), 70, scale=0.8)
    p.own_mesh("lamps_junk", sv.lamp_string(Mesh(), (-5.93, 3.1, 0.4), (5.93, 3.1, 2.0), 0.4, 0.7, 1, ((1, 0, 0), (-1, 0, 0))), far=60)
    p.light((0, 3.3, 0.5), "#FFC98A", 4.6, 11, shadow=True, far=50)
    for x, z in ((-3.4, -3.4), (3.4, 5.4)):
        p.light((x, 3.3, z), "#FFC98A", 2.6, 7, far=50)
    p.probe((0, 2, 1), (12, 4, 12), "#8E7C6A", 0.65)
    p.view("junk", (1.6, 1.7, -4.3), (-3.4, 1.4, 6), 86)


def shelf_door(p, k):
    m = Mesh().merge(k, (0, 0, 0), ry(180))
    p.moving("door_false_wall", "door", m, (-4, 0, 6.72), (2.6, 0, 0), 2.6, use_at=(-4, 0, 5.6))


def back_room(p):
    d = DOORS["patch"][:2]
    room(p, "patch", -6, 6, 8, 16, doors={("z-", -4): d}, no_floor={(4, 10), (4, 14)})
    p.put("pw_collar", (-4, 0, 7.5))
    m = Mesh()
    a, b = SX - 0.63, SX + 0.63
    pl.holed_floor(m, 0, 2, 6, 8, 16, a, b, ST, ST + 3.8)
    pl.holed_floor(m, LOW + 4.1, 4, 7.98, 8.02, 15.98, a, b, ST, ST + 3.8, t=0.1)
    m.merge(stairs_for(-LOW, RUN), (SX, LOW, ST + RUN))
    pl.rail(m, (a - 0.12, 0, ST), (a - 0.12, 0, ST + 3.9))
    pl.rail(m, (a - 0.12, 0, ST + 3.93), (b, 0, ST + 3.93))
    pl.board(m, "MIND YOUR HEAD AND YOUR MOUTH", (0, 2.6, 15.93), 180, 0.17, back=DARK, seed=11, gap=0.05)
    p.own_mesh("stairwell", m)
    p.put("pw_bunk", (-5.4, 0, 12.6), 90)
    p.point("bed_1", "bed", (-4.5, 0, 12.6), 1.5, label="Sleep")
    p.put("pw_console_watch", (-1.6, 0, 15.4), 180)
    p.point("term_watch", "terminal", (-1.6, 0, 14.4), 1.6, label="Watch the mouth")
    p.put("pr_crate_white", (0.9, 0, 15.2))
    p.light((-1, 3.3, 12), "#FF9A60", 3.52, 9, far=50)
    p.probe((0, 2, 12), (12, 4, 8), "#8A705C", 0.55)
    p.view("back_room", (-5.2, 1.7, 8.7), (3.6, 0.6, 14), 86)


def market(p):
    v = DOORS["volt"][:2]
    x0, x1, z0, z1 = -8, 8, -4, 20
    room(p, "calloway", x0, x1, z0, z1, y=LOW, doors={("z-", -2): v}, no_ceiling={(6, 10), (6, 14)})
    m = Mesh()
    hand(m, "THE BOTTOM", 0.8, (0, LOW + 2.9, z1 - 0.002), ry(180), color=ORANGE, seed=12)
    m.box("cloth", (6.5, 0.012, 13), (-1.5, LOW + 0.004, 7), bevel=0, color="#5E2E28")
    m.box("cloth", (5.7, 0.012, 12.2), (-1.5, LOW + 0.009, 7), bevel=0, color="#3A3F4E")
    for i, z in enumerate((0, 4, 8, 12, 16)):  # curtains slung between the stalls
        sv.curtain(m, (x0 + 0.05, LOW + 3.72, z), (x0 + 2.7, LOW + 3.72, z), (1.1, 0.95, 1.15, 1.0, 1.1)[i], up=0.28, seed=i, color=["#8A3B2A", "#4C5A70", "#7A6A3A", "#5E6E4E", "#8A3B2A"][i])
    p.own_mesh("market_fit", m)
    p.put("pl_bar", (-1.4, LOW, z1 - 1.46), 180)
    p.point("term_bar", "terminal", (-1.4, LOW, z1 - 3.1), 1.8, label="Drink")
    for i, (z, t, label) in enumerate(((1.8, "#D8B090", "Sell without papers"), (6.2, "#C8D0B0", "Parts with no numbers"), (10.6, "#B8C0D8", "Papers"))):
        p.put(("pw_stall", "pw_stall_b", "pw_stall_papers")[i], (x0 + 1.7, LOW, z), 90, tint=t)
        p.put(("pw_shelf", "pw_shelf_c", "pw_shelf_b")[i], (x0 + 0.35, LOW, z), 90)
        p.point(f"term_stall_{i + 1}", "terminal", (x0 + 3.1, LOW, z), 1.6, label=label)
    p.put("pw_job_board", (3.6, LOW, 2.0), -90)
    p.point("term_jobs", "terminal", (2.6, LOW, 2.0), 1.6, label="Quiet work")
    p.put("pw_table", (0.9, LOW, 5.6), 10)
    p.put("pw_table", (-1.8, LOW, 10.4), 40)
    p.put("pw_table", (1.6, LOW, 13.6), 70, scale=0.9)
    for i, (x, z) in enumerate(((1.7, 6.4), (-2.6, 11.0), (0.8, 13.0))):
        p.point(f"seat_{i + 1}", "seat", (x, LOW, z), 1.3)
    for z in (-2.0, 2.0, 6.0):  # cells
        p.put("pw_cage", (x1 - 0.75, LOW, z), -90)
    p.point("term_vault", "terminal", (x1 - 2.0, LOW, -2.0), 1.6, label="Locked goods")
    p.put("pl_stove", (-6.8, LOW, 17.6), 130, scale=0.8)
    p.put("pl_mattress", (-7.2, LOW, 14.6), 90)
    p.point("bed_2", "bed", (-6.0, LOW, 14.6), 1.5, label="Sleep")
    nook(p)
    p.put("pr_crate_orange", (3.4, LOW, 18.9))
    p.put("pr_crate_teal", (4.9, LOW, 18.9), 5)
    p.own_mesh("flue", sv.flue(Mesh(), (-6.8, 0, 17.6), LOW + 1.58, LOW + 4.0, 0.153))
    for z, k in ((2, 0.8), (9.6, -1.2), (16.6, 0.3)):
        p.own_mesh(f"lamps_{int(z)}", sv.lamp_string(Mesh(), (-7.93, LOW + 3.75, z - k), (7.93, LOW + 3.75, z + k), 0.45, 0.8, int(z), ((1, 0, 0), (-1, 0, 0))), far=60)
    p.spawn("market", (2.4, LOW, 9), 0)
    p.light((0, LOW + 3.0, 3.5), "#FFB070", 5.12, 10, shadow=True, far=50)
    p.light((0, LOW + 3.0, 12), "#FFB070", 5.12, 10, far=50)
    p.light((-1.4, LOW + 2.4, 17.4), "#FF7A5A", 3.2, 6, far=50)
    p.light((6, LOW + 2.8, 1), "#9FC0B8", 2.56, 6, far=50)
    p.probe((0, LOW + 2, 8), (16, 4, 24), "#A07A5C", 0.6)
    p.view("market", (5.3, LOW + 1.7, 17.6), (-3.2, LOW + 1.3, 3), 86)
    p.view("bar", (-4.4, LOW + 1.7, 7.6), (-0.6, LOW + 1.5, 19), 80)


def nook(p):
    """The corner somebody lives in: a curtain to draw across it, a box for a table, a lantern, and what they look at before they sleep."""
    m = Mesh()
    sv.curtain(m, (-7.9, LOW + 2.5, 13.3), (-6.2, LOW + 2.5, 13.3), 2.3, "#5C4A6A", 21, up=1.45)
    sv.crate_box(m, (-7.55, LOW, 16.0), 90, (0.5, 0.42, 0.4), seed=22)
    m.box("timber", (0.44, 0.02, 0.54), (-7.55, LOW + 0.43, 16.0), bevel=0.004)
    pb.lantern(m, (-7.5, LOW + 0.44, 16.0), 20)
    m.collide((0.44, 0.45, 0.54), (-7.55, LOW + 0.225, 16.0))
    m.box("cloth", (1.1, 0.01, 1.7), (-6.1, LOW + 0.008, 14.6), bevel=0, color="#6E4A32")
    m.box("cloth", (0.9, 0.012, 1.5), (-6.1, LOW + 0.0085, 14.6), bevel=0, color="#A88A5A")
    for i, (z, y, n) in enumerate(((14.0, 1.5, "w_pilot"), (14.36, 1.42, "w_music"), (14.74, 1.52, "w_kid"), (15.2, 1.44, "w_cut"))):
        m.printed("patchwork", n, at=(-7.996, LOW + y, z), rot=ry(90) @ rz((2, -4, 3, -1)[i]), hold=("tape", "one", "two", "tape")[i], pins=i)
    p.own_mesh("nook", m, far=50)
    p.light((-7.3, LOW + 0.9, 16.0), "#FFB468", 1.1, 4, far=40)


def crawl(p):
    """Way out under the pad deck."""
    v = DOORS["volt"][:2]
    room(p, "volt", -4, 4, -9, -5, y=LOW, doors={("z+", -2): v}, no_ceiling={(2, -7), (-2, -7)})
    p.put("pw_collar", (-2, LOW, -4.5))
    leaf(p, "door_crawl", "volt", (-2, LOW, -5), 180, 0.8)
    hx, hz = HATCH
    m = Mesh()
    pl.holed_floor(m, LOW + 4.0, -3.99, 3.99, -8.99, -5.01, hx - 0.7, hx + 0.7, hz - 0.7, hz + 0.7, t=0.1)
    m.merge(pw.ladder(Mesh(), -LOW + 1.0), (hx + 0.42, LOW, hz + 0.62), ry(180))
    p.own_mesh("crawl_fit", m)
    pl.climb(p, "ladder_out", (hx + 0.42, LOW, hz + 0.05), -LOW)
    p.points[-1]["travel"] = (0, -LOW, -1.4)
    p.put("pr_crate_green", (3.3, LOW, -8.2))
    for x, y, c in ((-0.52, 0, "white"), (-0.5, 1.25, "teal"), (-1.76, 0, "orange")):  # steps up to the hatch
        p.put(f"pr_crate_{c}", (hx + x, LOW + y, hz))
    p.put("pr_locker", (3.3, LOW, -5.26), 180, tint=ORANGE)
    for x, z, c, e in ((2.2, -8.7, "#FF8A60", 3.4), (-3.0, -8.7, "#FFC98A", 3.0)):  # work lamps on the wall, one by the crates and one across from the door
        g = Mesh()
        g.box("steel_dark", (0.3, 0.14, 0.05), (x, LOW + 2.5, -8.93), bevel=0.01)
        g.box("steel", (0.12, 0.08, 0.06), (x, LOW + 2.5, -8.975), bevel=0.004)  # its foot on the wall
        g.box("lamp_warm", (0.24, 0.09, 0.04), (x, LOW + 2.5, -8.9), bevel=0.01, color=0.8)
        p.own_mesh(f"crawl_lamp_{x > 0:d}", g, far=40)
        p.light((x, LOW + 2.45, z + 0.2), c, e, 7, far=40)
    p.probe((0, LOW + 2, -7), (8, 4, 4), "#5A4A48", 0.5)
