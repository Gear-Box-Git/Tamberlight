"""What ties the town together: Scale Street and the lanes, the pads, the ground round the hangars, the long berth, and their lamps."""
import numpy as np

from ..kit.mesh import Mesh, rx, ry
from ..kits.harrow import OLD, YEL, landing, scatter
from ..vantry.bays import HULL
from .layout import BAYS, PADS, SODIUM
from .slips import board, floodlight, line, slab

W, D = (55.0, 78.0), (33.0, 47.0)    # the concrete round a medium and a small hangar


def streets(p):
    m = Mesh()
    slab(m, -116, 116, -8, 8, "apron_dry", 0.62)
    for s in (-1, 1):   # a gutter each side, and the line that carts keep to
        m.box("steel_dark", (232, 0.008, 0.34), (0, 0.004, s * 6.1), bevel=0)
        for x in range(-114, 116, 4):
            m.box("black", (1.9, 0.004, 0.2), (x, 0.0095, s * 6.1), bevel=0)
    for x in range(-108, 110, 9):
        if abs(x) > 20:
            m.box("yellow", (3.0, 0.004, 0.14), (x, 0.003, 0), bevel=0, color=OLD)
    # the square: old hull plates laid like flagstones
    g = np.random.default_rng(3)
    for i in range(10):
        for k in range(3):
            m.box(("steel_dark", "wall_panel_dark", "rust")[g.integers(3)], (3.9, 0.03, 3.9), (-18 + 4 * i, 0.0, -4 + 4 * k), bevel=0.01, color=0.7 + 0.2 * g.random())
    for x0, x1 in ((-30, -24), (24, 30)):   # the lanes each side of the hall
        slab(m, x0, x1, 8, 42, "apron_dry", 0.6)
    slab(m, -24, 24, 40.4, 42, "apron_dry", 0.62), slab(m, -24, 24, 8, 9.6, "apron_dry", 0.62)
    slab(m, -116, 116, 42, 50, "apron_dry", 0.62)
    line(m, [(-114, 46), (114, 46)], 0.14)
    for x in (-90, 90):   # down to the hangars
        slab(m, x - 3, x + 3, 50, 106, "apron_dry", 0.58)
    slab(m, -137, -116, -8, 8, "apron_dry", 0.6)   # to the long berth
    p.own_mesh("port_streets", m)


def pads(p):
    for n, (x, z, w, d) in PADS.items():
        landing(p, x, z, w, d, n, slab="pad_dry")
    m = Mesh()
    for n in (1, 2, 3):   # a walk from the road to each
        x = PADS[n][0]
        m.slab("concrete", x - 2, x + 2, -0.4, 0.13, 50, 51, bevel=0, color=0.8, solid=True)
    g = np.random.default_rng(8)
    for n, (x, z, w, d) in PADS.items():   # seams between the slabs, scorch marks, and eyes to tie a ship down
        for k in range(1, round(w / 8)):
            m.box("black", (0.05, 0.003, d - 1.6), (x - w / 2 + w * k / round(w / 8), 0.2525, z), bevel=0)
        for k in range(1, round(d / 8)):
            m.box("black", (w - 1.6, 0.003, 0.05), (x, 0.2535, z - d / 2 + d * k / round(d / 8)), bevel=0)
        for a in (-0.33, 0.33):
            for k in range(2, round(d / 8), 2):
                q = (x + a * w, 0.25, z - d / 2 + d * k / round(d / 8) + 2)
                m.cyl("steel_dark", 0.24, 0.012, q, seg=12)
                m.tube("steel_bright", [(q[0] - 0.1, 0.262, q[2]), (q[0] - 0.08, 0.3, q[2]), (q[0] + 0.08, 0.3, q[2]), (q[0] + 0.1, 0.262, q[2])], 0.014, 5)
    # the long berth: a loading edge towards the town, with its name
    m.slab("concrete", -137, -134, -0.4, 0.12, -14, 14, bevel=0, color=0.8, solid=True)
    for s in (-1, 1):
        for y in (0, 1):
            m.beam("yellow", (-132, -0.25, s * 12 + y * 0.9), (-132, 7.5, s * 12 + y * 0.9), 0.2, color=YEL)
        m.collide((0.4, 7.75, 1.3), (-132, 3.625, s * 12 + 0.45))
    p.own_mesh("port_pad_marks", m)
    b = Mesh()
    for s in (-1, 1):
        b.beam("yellow", (-120, -0.2, s * 15), (-120, 6.4, s * 15), 0.24, color=YEL)
        b.collide((0.3, 6.65, 0.3), (-120, 3.075, s * 15))
        board(b, [("LONG BERTH", 0.8), ("Slow Lorry and the big freighters", 0.26)], 0.4, (-119.9, 5.2, s * 15), ry(90), w=7.5)
        board(b, [("LONG BERTH", 0.8)], 0.4, (-120.1, 5.2, s * 15), ry(-90), w=7.5)
    p.own_mesh("port_berth_name", b)
    for i, (x, z, k) in enumerate(((-134.8, 20, 0), (-134.8, 24, 0), (-131.4, 21, 90), (-130.6, -20, 0), (-134.4, -22, 90), (-127, 23, 0))):
        p.put("hx_rack" if i in (0, 4) else "hx_skip", (x + 6, -0.2, z), 90 if i in (0, 4) else 15 * i)
    g = np.random.default_rng(21)
    for i in range(20):   # what waits to go aboard, in the order nobody agreed on
        x, z = -128 + 3.0 * (i % 4) * 0.52, (27 if i < 10 else -32) + 1.5 * (i // 4 % 3)
        p.put(f"pr_crate_{('orange', 'white', 'green', 'teal')[g.integers(4)]}", (x, -0.2, z), g.random() * 6 - 3, tint=0.75)
    p.volume("slow_lorry", "job", (-127, 2.5, 0), (20, 6, 28))
    p.volume("freight", "job", (0, 1.5, 46), (14, 3.4, 7))
    for n, (x, z, yaw) in enumerate(((-32, 48.9, 180), (32, 48.9, 180), (-118.5, 10.5, 180), (88, 48.9, 180)), 1):
        p.put("hp_fuel_pump", (x, 0, z) if n != 3 else (x, -0.2, z), yaw)
        p.point(f"term_fuel_{n}", "terminal", (x, 0, z - 1.2), 2.0, label="Fuel pump")


def hangars(p):
    """The marks where the game stands each hangar up, the concrete round it, and its number on a lit sign."""
    m = Mesh()
    for n, (kind, x, z) in BAYS.items():
        small = kind == "pitsmall"
        w, long = D if small else W
        hw, hl = (HULL[kind][0] / 2, HULL[kind][1] / 2)
        p.spawn(f"{kind}_origin_{n}", (x, 0.1, z), 0)
        for x0, x1, z0, z1 in ((x - w / 2, x + w / 2, z - long / 2, z - hl + 1), (x - w / 2, x + w / 2, z + hl - 1, z + long / 2), (x - w / 2, x - hw + 1, z - hl + 1, z + hl - 1), (x + hw - 1, x + w / 2, z - hl + 1, z + hl - 1)):
            slab(m, x0, x1, z0, z1, "pad_dry", 0.62)
        # two posts in front of its north-west corner; the sign stays below the roof, out of a ship's way
        sx, sz, top = x - hw + 3.4, z - hl - 0.55, 5.6 if small else 8.6
        for q in (-1.5, 1.5):
            m.box("yellow", (0.22, top, 0.22), (sx + q, top / 2, sz), bevel=0.01, color=YEL)
            m.collide((0.26, top, 0.26), (sx + q, top / 2, sz))
        m.box("black", (3.6, 3.0, 0.2), (sx, top - 1.6, sz - 0.2), bevel=0.02)
        m.text("sign_ink", str(n), 2.0, (sx, top - 2.55, sz - 0.305), ry(180), 0.0)
        for s in (-1, 1):
            m.box("sign_amber", (3.4, 0.1, 0.02), (sx, top - 1.6 + s * 1.38, sz - 0.305), bevel=0)
        for q in (-0.3, 0.3):
            p.light((x + q * w, 4.0, z - hl - 1.2), SODIUM, 5.0, 12, far=300)
            m.box("steel_dark", (0.5, 0.2, 0.9), (x + q * w, 4.4, z - hl - 0.35), bevel=0.02)
            m.box("lamp_warm", (0.4, 0.03, 0.6), (x + q * w, 4.29, z - hl - 0.45), bevel=0)
    slab(m, -116, 116, 102, 107, "apron_dry", 0.6)
    p.own_mesh("port_hangar_ground", m)


def street_lamp(p, m, x, z, s):
    """A lamp on a bent pipe over the street, `s` the way it leans."""
    m.box("concrete", (0.6, 0.3, 0.6), (x, 0.1, z), bevel=0.04, color=0.8)
    m.tube("yellow", [(x, 0.2, z), (x, 5.2, z), (x, 5.9, z + s * 0.35), (x, 6.1, z + s * 1.3)], 0.07, seg=8, color=OLD)
    m.cyl("steel_dark", 0.34, 0.16, (x, 6.0, z + s * 1.35), seg=16, bevel=0.03)
    m.cyl("lamp_warm", 0.26, 0.03, (x, 5.975, z + s * 1.35), seg=16)
    m.collide((0.34, 6, 0.34), (x, 3, z))
    p.light((x, 5.6, z + s * 1.4), SODIUM, 8.0, 15, far=320)


def dress(p):
    m = Mesh()
    for x in (-104, -76, -48, -20, 20, 48, 76, 104):
        street_lamp(p, m, x, 5.2 if x % 8 else -5.2, -1 if x % 8 else 1)
    for x in (-100, -60, -18, 46, 78):
        street_lamp(p, m, x, 42.6, 1)
    for x, z in ((-27, 24), (27, 24)):
        street_lamp(p, m, x - 2.4 * np.sign(x), z, 1)
    # air and water from the works to every house: two lagged pipes on trestles along the back of the south side
    for k, (mat, r) in enumerate((("steel", 0.22), ("rust", 0.16))):
        m.rod(mat, (-114, 3.2, 39.2 + 0.6 * k), (-30.6, 3.2, 39.2 + 0.6 * k), r, seg=10, caps=True)
        m.rod(mat, (30.6, 3.2, 39.2 + 0.6 * k), (114, 3.2, 39.2 + 0.6 * k), r, seg=10, caps=True)
    for x in [*range(-112, -30, 9), *range(32, 116, 9)]:
        for s in (-0.5, 0.5):
            m.beam("yellow", (x, -0.3, 39.5 + 2.2 * s), (x, 3.0, 39.5 + s), 0.14, color=OLD)
        m.box("yellow", (0.16, 0.14, 1.5), (x, 2.93, 39.5), bevel=0, color=OLD)
        m.collide((0.3, 3, 1.6), (x, 1.4, 39.5))
    for s in (-1, 1):   # the ends, which go down into the ground
        for k, (mat, r) in enumerate((("steel", 0.22), ("rust", 0.16))):
            m.tube(mat, [(s * 30.7, 3.2, 39.2 + 0.6 * k), (s * 30.4, 3.1, 39.2 + 0.6 * k), (s * 30.3, 2.8, 39.2 + 0.6 * k), (s * 30.3, -0.4, 39.2 + 0.6 * k)], r, 10)
            m.tube(mat, [(s * 113.9, 3.2, 39.2 + 0.6 * k), (s * 114.3, 3.1, 39.2 + 0.6 * k), (s * 114.4, 2.8, 39.2 + 0.6 * k), (s * 114.4, -0.4, 39.2 + 0.6 * k)], r, 10)
    # benches and the strike stone in the square
    m.box("concrete", (1.5, 0.5, 1.5), (-13, 0.25, 1.0), bevel=0.05, color=0.9, solid=True)
    m.box("steel_dark", (0.9, 2.3, 0.5), (-13, 1.6, 1.0), bevel=0.02, solid=True)
    for s in (0, 180):
        q = ry(s)
        for t, y, h in (("HONEST", 2.35, 0.17), ("SCALES", 2.1, 0.17), ("97", 1.55, 0.34), ("19 weeks", 1.25, 0.11)):
            m.text("gold_foil", t, h, np.array([-13, y, 1.0]) + q @ np.array([0, 0, 0.251]), q, depth=0.004)
    p.own_mesh("port_dress", m)
    for x, z, look in ((-31, 98, (-60, 73)), (31, 98, (60, 73)), (0, 99, (0, 73)), (-134, 60, (-172, 50)), (-134, -60, (-172, -50)), (-58, 190, (-87, 212)), (58, 190, (87, 212))):
        floodlight(p, x, z, look, 26.0, shadow=z == 99)
    scatter(p, ["pr_crate_orange", "pr_crate_white", "pr_crate_teal", "pr_drum"], [(-36, 47.8), (-37.6, 48.6), (37.5, 48.6), (39, 48), (84, 48.6), (-84.5, 48.6), (-98, 43.4), (100, 44)], 2, tint=(0.65, 0.9))
    scatter(p, ["hp_ore_cart"], [(50, 44.2)], 1)


def add(p):
    streets(p)
    pads(p)
    hangars(p)
    dress(p)
    p.view("town", (70, 60, 110), (-10, 0, -20), 70)
    p.view("street_west", (16, 1.7, 2), (-60, 4, -3), 75)
    p.view("street_east", (-16, 1.7, 1), (60, 4, -2), 75)
    p.view("port", (-100, 30, 40), (20, 2, 130), 72)
    p.view("yard", (0, 1.7, 4), (0, 18, -90), 80)
