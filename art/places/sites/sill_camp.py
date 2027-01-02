"""Sill Camp: 130 people who cut ice, in heated boxes pushed together round one bar, beside a strip of swept ice.

South to north (+z to -z): the strip, four landing mats, the front yard with the locks, then the rooms. All the rooms join, so
nobody needs a suit to get from a bunk to the clinic or the stove. The cutting yard is to the east.
"""
import math

import numpy as np

from ..kit import drift
from ..kit.mesh import rx, ry, rz, smooth_path, text_width
from ..kit.place import Place
from ..kit.screens import PAGES, page
from ..kits import props_burrow as B
from ..kits import props_stackhouse as Q
from ..kits.harrow import KIT as HARROW
from ..kits.harrow import mast_light
from ..kits.ostrell import KIT as OSTRELL
from ..kits.props_stackhouse import Mesh
from ..kits.stackhouse import FRAME, KIT, PAINT, P
from ..kits.station import KIT as STATION
from ..stackhouse import dressing as D
from ..stackhouse.ground import Spot, boxes, door, entry, finish, lock, room

STRIP = (-110, 110, 64, 94)
PADS = (-102, 102, 0, 64)
YARD = (-48, 76, -64, 0)
MATS = [(-75, 31), (-25, 31), (25, 31), (75, 31)]
MAT = (44.0, 58.0)
TOP = 0.05          # how high a landing mat lies over the ice
SNOW = tuple(drift._land("snow", 0.15))
BARE = tuple(drift._land("bare ice"))
TRODDEN = tuple(0.55 * np.asarray(SNOW) + 0.45 * np.asarray(BARE))
WARM, COLD = "#FFD9AE", "#E8EEFF"
MINT = "#5E8C7F"

PAGES.update({
    "camp_forecast": ("SILL, NEXT 6 HOURS", [("WIND, TOP OF MAST", 0.34), ("ICE FALL", 0.62), ("GAP TO FLY", "40 MIN"), ("THEN", "12 MIN"), ("!BERTIL", "TURNING N")]),
    "camp_gauge": ("GAUGE BOOK", [("LAST NIGHT", "41 MM"), ("THIS WEEK", "188 MM"), ("MOST EVER", "97 MM"), ("!BY HAND ONLY", "E.R.")]),
    "camp_wind": ("MASTS", [("1  STRIP", "STILL"), ("2  CUT", "LIGHT"), ("3  RIDGE", 0.45), ("!4  NO SIGNAL", "ICED")]),
    "camp_strip": ("STRIP", [("SURFACE", "ICE"), ("SWEPT", "06:10"), ("LIGHTS", "ON"), ("!TOUCH DOWN EARLY", "ROLL")]),
    "camp_saw": ("SAW 1", [("BLADE", 0.7), ("MELT PUMP", "ON"), ("BLOCKS TODAY", "212"), ("!HANDS", "CLEAR")]),
    "camp_heat": ("PLANT", [("HEAT 1", 0.82), ("HEAT 2", 0.77), ("WATER", "4 C"), ("!STOVE", "ASK HALVARD")]),
    "camp_beds": ("BEDS", [("IN USE", "3 OF 8"), ("BLOOD, O", "6"), ("WARM BLANKETS", "22"), ("!SHUT THE DOOR", "PLEASE")]),
})


# ---------------------------------------------------------------- ice and snow
def shaded(color, seed, deep=0.06):
    g = np.random.default_rng(seed)
    waves = [(*(g.normal(0, 1, 2) / s), g.random() * 6.28) for s in (7.0, 4.0, 2.5)]
    return lambda x, z: np.asarray(color) * (1 + deep * sum(math.sin(a * x + b * z + c) for a, b, c in waves))


def heap(m, x0, x1, z0, z1, h, seed=1, color=SNOW, walls="", solid=True):
    """Snow in a rectangle, `h` at its highest. Against the sides named in `walls` ("-x", "+z" and so on) it stays high: it was
    blown there. Away from them it runs out to nothing."""
    g = np.random.default_rng(seed)
    w, d = x1 - x0, z1 - z0
    nx, nz = (min(40, max(6, round(s / 0.8))) for s in (w, d))
    ph = g.random(6) * 6.28
    tone = shaded(color, seed + 50, 0.04)

    def rise(t, low, high):
        a = 1.0 if low else math.sin(min(t / 0.45, 1) * math.pi / 2) ** 1.4
        b = 1.0 if high else math.sin(min((1 - t) / 0.45, 1) * math.pi / 2) ** 1.4
        if low and not high:
            return (1 - t) ** 1.6
        if high and not low:
            return t ** 1.6
        return a * b

    def f(u, v):
        x, z = x0 + w * u, z1 - d * v
        wave = 0.78 + 0.12 * math.sin(x * 0.9 + ph[0]) + 0.1 * math.sin(z * 1.1 + ph[1]) + 0.06 * math.sin(2.3 * (x + z) + ph[2])
        y = h * wave * rise(u, "-x" in walls, "+x" in walls) * rise(1 - v, "-z" in walls, "+z" in walls)
        edge = min(u, 1 - u, v, 1 - v) == 0
        wob = 0.0 if edge and walls else 0.12 * math.sin(3 * x + 2 * z + ph[3])
        return x + wob, y + (0.004 if not edge else -0.01), z + 0.7 * wob
    q = Mesh().sheet("blown_snow", f, nx, nz, color=lambda u, v: tone(x0 + w * u, z1 - d * v), both=False)
    m.merge(drift.lay(q))
    if solid:  # steps low enough to walk over, each inside what is drawn
        k = max(1, math.ceil(h / 0.2))
        for i in range(k):
            q = 0.95 * (i + 0.5) / k
            y = h * 0.74 * q
            for share in (0.5,) if walls else (0.25, 0.5, 0.75):     # a round heap is three boxes at each height
                ends = []
                for a0, a1, near, far, e in ((x0, x1, "-x", "+x", share), (z0, z1, "-z", "+z", 1 - share)):
                    lo, hi, root = near in walls, far in walls, q ** e
                    slope, hump = 1 - root ** (1 / 1.6), 0.45 * 2 / math.pi * math.asin(root ** (1 / 1.4))
                    u, v = (0, slope) if lo and not hi else (1 - slope, 1) if hi and not lo else (hump, 1 - hump)
                    ends.append((a0 + (a1 - a0) * u, a0 + (a1 - a0) * v))
                (a, b), (c, e) = ends
                m.collide((b - a, y, e - c), ((a + b) / 2, y / 2, (c + e) / 2))
    return m


def roof_snow(m, x, z, w, d, y, seed=1, h=0.16):
    """What lies on a roof. It hangs over the edges a little and never comes inside."""
    g = np.random.default_rng(seed)
    ph = g.random(5) * 6.28
    nx, nz = max(4, round(w / 1.0)), max(4, round(d / 1.0))
    tone = shaded(SNOW, seed, 0.03)

    def f(u, v):
        e = min(u * w, (1 - u) * w, v * d, (1 - v) * d)
        x_, z_ = x - w / 2 + w * u, z + d / 2 - d * v
        lump = 0.8 + 0.25 * math.sin(0.8 * x_ + ph[0]) * math.sin(0.9 * z_ + ph[1]) + 0.1 * math.sin(2.1 * x_ + 1.7 * z_ + ph[2])
        out = 0.07 if e == 0 else 0
        return x_ + out * np.sign(x_ - x) * (abs(x_ - x) > w / 2 - 0.01), y + (h * lump * min(1, 0.55 + e) if e else -0.07 - 0.05 * math.sin(2 * (x_ + z_) + ph[3]) ** 2), z_ + out * np.sign(z_ - z) * (abs(z_ - z) > d / 2 - 0.01)
    m.merge(drift.lay(Mesh().sheet("blown_snow", f, nx, nz, color=lambda u, v: tone(x + w * u, z - d * v), both=False)))


def block(m, x, y, z, yaw=0.0, size=(1.5, 1.0, 1.0), seed=0, solid=True):
    """A sawn block a few metres off: clean edges, a little bluer or whiter than the next."""
    g = np.random.default_rng(1000 + seed)
    c = np.array([0.52, 0.72, 0.84]) * (0.86 + 0.26 * g.random())
    r = ry(yaw + 2.5 * g.normal())
    m.box("enamel", size, (x, y + size[1] / 2, z), r, bevel=0.05, color=c, solid=solid)
    for s in (-1, 1):
        for k in range(3):
            m.box("paint_white", (size[0] * 0.9, 0.014, 0.008), np.array([x, y + size[1] * (0.22 + 0.27 * k + 0.05 * g.random()), z]) + r @ np.array([0, 0, s * size[2] / 2]), r, bevel=0, color=np.minimum(c * 1.25, 1.0))


def ground(p):
    m = Mesh()
    lie = drift.lie(p, drift.ICE)
    rects = [STRIP, PADS, YARD]
    drift.field(m, *STRIP, "blown_snow", BARE, cell=3.0, seed=4)
    drift.field(m, *PADS, "blown_snow", TRODDEN, cell=2.5, seed=5)
    drift.field(m, *YARD, "blown_snow", TRODDEN, cell=2.0, seed=6)
    drift.round_yards(m, rects, 11, **lie)
    for a, b, c, e in rects:
        p.collide((b - a, 3.0, e - c), ((a + b) / 2, -1.5, (c + e) / 2))
    drift.tongues(m, (-106, 106, 67, 91), 16, 3, clear=[(-91, 79, 7), (91, 79, 7)], mat="blown_snow", color=TRODDEN)
    drift.tongues(m, (-44, 74, -62, -1), 9, 5, clear=[(0, -24, 34), (-22, -28, 24), (24, -24, 24), (58, -34, 15)], mat="blown_snow", color=SNOW)
    # ploughed off the strip: a long bank on the far side and at both ends of the near one
    for i in range(11):
        x = -108 + 19.7 * i
        heap(m, x, x + 18.5, 91.8, 95.6, 0.75 + 0.25 * ((i * 7) % 3), 20 + i)
    for i, (a, b) in enumerate(((-108, -99), (-54, -46), (46, 54), (99, 108))):
        heap(m, a, b, 60.6, 63.8, 0.8, 40 + i)
    p.own_mesh("ice", m)
    land = Mesh()       # flat land for judging pictures. The real land comes from the world code.
    land.box("blown_snow", (900, 0.1, 900), (0, -0.25, 0), skip="-y-x+x-z+z", color=BARE)
    p.own_mesh("standin_land", land, group="standin_ship", solid=False)


def strip(p):
    """220 m of swept ice. The lights stand in two rows, green where you come in and red where it ends."""
    m = Mesh()
    x0, x1, z0, z1 = STRIP
    mid = (z0 + z1) / 2
    flat = lambda mat, a, b, x, z, **k: m.box(mat, (a, 0.006, b), (x, 0.006, z), bevel=0, skip="-y", **k)
    DYE = "#B5502A"
    for i in range(15):
        flat("paint_white", 6, 0.35, -77 + 11 * i, mid, color=DYE)
    for s, sign, turn in ((-1, "09", 90), (1, "27", -90)):
        for k in range(8):
            flat("paint_white", 9, 1.1, s * 102, mid - 10.5 + 3 * k, color=DYE)
        r = ry(-turn) @ rx(-90)
        m.text("paint_white", sign, 4.2, (s * 91 + (2.1 if s > 0 else -2.1), 0.006, mid), r, depth=0.004, color=DYE)
    for z in (z0 + 2.2, z1 - 3.4):
        flat("paint_white", 200, 0.18, 0, z, color=DYE)
        for i in range(21):
            x = -100 + 10 * i
            m.cyl("steel_dark", 0.14, 0.05, (x, 0, z), seg=10)
            m.cyl("rubber", 0.03, 0.22, (x, 0.04, z), seg=6)
            lamp = "lamp_green" if x == -100 else "lamp_red" if x == 100 else "lamp_warm"
            m.lathe(lamp, [(0.075, 0.24), (0.085, 0.29), (0.07, 0.37), (0, 0.4)], (x, 0, z), seg=10)
            m.lathe("steel_dark", [(0.1, 0.22), (0.1, 0.25), (0, 0.25)], (x, 0, z), seg=10)
    for s in (-1, 1):
        for k in range(9):      # a bar of lamps across each end
            z = mid - 11.2 + 2.8 * k
            m.cyl("steel_dark", 0.12, 0.05, (s * 108, 0, z), seg=8)
            m.lathe("lamp_green" if s < 0 else "lamp_red", [(0.1, 0.05), (0.1, 0.12), (0, 0.16)], (s * 108, 0, z), seg=8)
    for x in (-80, -40, 0, 40, 80):
        for z in (z0 + 2.2, z1 - 3.4):
            p.light((x, 1.2, z), WARM, 2.4, 9, far=420)
    # a striped pole with a wand of lamps at each end, to line up on
    for s in (-1, 1):
        x = s * 106
        for k in range(6):
            m.cyl("paint_white" if k % 2 else "orange", 0.07, 1.0, (x, k * 1.0, z1 - 1.6), seg=12)
        m.lathe("lamp_amber", [(0.14, 6.0), (0.14, 6.25), (0, 6.35)], (x, 0, z1 - 1.6), seg=14)
        m.collide((0.2, 6, 0.2), (x, 3, z1 - 1.6))
    p.own_mesh("strip", m)


def mats(p):
    """Four stands of steel planking, pinned to the ice, with fuel at each. Noses point at the camp."""
    w, d = MAT
    for n, (x, z) in enumerate(MATS, 1):
        m = Mesh()
        for i in range(4):
            for j in range(4):
                a, b = w / 4, d / 4
                m.box("pad_dry", (a - 0.05, TOP + 0.02, b - 0.05), (x - w / 2 + a * (i + 0.5), TOP / 2 - 0.01, z - d / 2 + b * (j + 0.5)), bevel=0.008, skip="-y", color=np.array([0.62, 0.68, 0.76]) * (0.92, 1.0, 1.07)[(i * 3 + j) % 3])
        m.box("steel_dark", (w, 0.02, d), (x, 0.012, z), bevel=0, skip="-y")
        m.collide((w, TOP + 0.3, d), (x, TOP - (TOP + 0.3) / 2, z))
        flat = lambda mat, a, b, u, v, yaw=0, **k: m.box(mat, (a, 0.006, b), (x + u, TOP + 0.004, z + v), ry(yaw), bevel=0, skip="-y", **k)
        for s in (-1, 1):
            flat("yellow", w - 1.6, 0.3, 0, s * (d / 2 - 0.9))
            flat("yellow", 0.3, d - 1.6, s * (w / 2 - 0.9), 0)
            for i in range(6):
                o = (x + s * (w / 2 - 0.35), TOP, z - d / 2 + 0.6 + (d - 1.2) * i / 5)
                m.lathe("steel_dark", [(0.14, 0), (0.14, 0.04), (0.08, 0.07), (0, 0.07)], o, seg=12)
                m.lathe("lamp_amber", [(0.07, 0.07), (0.075, 0.12), (0.05, 0.17), (0, 0.18)], o, seg=12)
        for i in range(44):
            if i % 4 != 3:
                t = 2 * math.pi * i / 44
                flat("paint_white", 1.7, 0.3, 13 * math.sin(t), 13 * math.cos(t), math.degrees(t))
        for i in range(9):
            flat("paint_white", 0.22, 2.4, 0, -d / 2 + 5 + 4.6 * i)
        m.text("paint_white", str(n), 5.0, (x + w / 2 - 5.2, TOP + 0.003, z + d / 2 - 3.0), rx(-90), depth=0.004)
        m.text("paint_white", "SILL CAMP", 1.1, (x - w / 2 + 7.0, TOP + 0.003, z + d / 2 - 3.0), rx(-90), depth=0.004, track=0.08)
        for u in (-w / 2 - 0.2, w / 2 + 0.2):       # pins with a red rag each, so nobody trips
            for j in range(5):
                v = z - d / 2 + d * (j + 0.5) / 5
                m.cyl("steel_dark", 0.02, 0.5, (x + u, -0.05, v), seg=6)
                m.box("cloth", (0.16, 0.09, 0.004), (x + u + 0.08, 0.40, v), ry(20 * j), bevel=0, color="#9A3B2C")
        p.own_mesh(f"mat_{n}", m)
        s = Spot(p, x, z, 0, TOP)
        side = 1 if x < 0 else -1       # the pumps stand on the sides where people walk past
        s.put("sk_fuel_post", side * (w / 2 - 0.8), -d / 2 + 9, -90 * side)
        s.use("term_fuel" + ("" if n == 1 else f"_{n}"), "terminal", side * (w / 2 - 2.1), -d / 2 + 9, 1.8, yaw=90 * side, label="Fuel pump")
        p.volume(f"pad_{n}", "pad", (x, 15, z), (w, 30, d))
        p.volume(f"bay_pad_{n}", "keep_clear", (x, 4.5, z), (w - 6, 9, d - 6))
        s.spawn(f"pad_{n}", 0, 0)
    for x, z, look in ((-50, 5, (-62, 34)), (-50, 57, (-38, 30)), (50, 5, (62, 34)), (50, 57, (38, 30)), (-99.5, 5, (-80, 30)), (99.5, 5, (80, 30))):
        mast_light(p, x, z, look, energy=22.0)


def rope(p):
    """The rope from the lock to the strip, with a lamp on every other post. Hold it until you see your ship."""
    m = Mesh()
    x, zs = -1.4, [-5.0 + 4.3 * i for i in range(16)]
    for i, z in enumerate(zs):
        m.cyl("steel_dark", 0.13, 0.04, (x, 0, z), seg=10)
        m.cyl("yellow" if i % 2 else "orange", 0.032, 1.35, (x, 0, z), seg=10)
        m.collide((0.12, 1.35, 0.12), (x, 0.67, z))
        m.tube("steel_satin", [(x + 0.06 * math.cos(a), 1.0, z + 0.06 * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 11)], 0.008, 6)
        if i % 2 == 0:
            m.lathe("lamp_warm", [(0.0, 1.36), (0.06, 1.37), (0.07, 1.44), (0.06, 1.53), (0, 1.54)], (x, 0, z), seg=12, color=0.8)
            for a in range(4):
                c = ry(90 * a) @ np.array([0.075, 0, 0])
                m.rod("steel_dark", (x + c[0], 1.35, z + c[2]), (x + c[0], 1.56, z + c[2]), 0.006, seg=5)
            m.lathe("steel_dark", [(0.095, 1.55), (0.05, 1.61), (0, 1.62)], (x, 0, z), seg=12)
        if i % 4 == 0:
            p.light((x, 1.7, z), WARM, 1.6, 6, far=160)
    for a, b in zip(zs, zs[1:]):
        m.tube("cloth", [(x + 0.05, 1.0 - 0.16 * math.sin(math.pi * t), a + (b - a) * t) for t in np.linspace(0, 1, 9)], 0.016, 7, color="#B8923A")
    m.box("timber_pale", (1.7, 0.6, 0.04), (x - 1.3, 1.5, zs[-1]), bevel=0.01)
    for s in (-0.7, 0.7):
        m.box("timber", (0.08, 1.8, 0.08), (x - 1.3 + s, 0.9, zs[-1] - 0.06), bevel=0.006)
    m.collide((1.7, 1.8, 0.16), (x - 1.3, 0.9, zs[-1] - 0.04))
    m.text("black", "HOLD THE ROPE", 0.13, (x - 1.3, 1.58, zs[-1] + 0.021), depth=0.003, track=0.05)
    m.text("black", "until you see your ship", 0.085, (x - 1.3, 1.36, zs[-1] + 0.021), depth=0.003)
    p.own_mesh("rope", m)


# ---------------------------------------------------------------- rooms
def hall(p):
    """Way in: two locks, the ship desks, the job board and the trading desk. The Thaw is straight ahead."""
    s = room(p, "hall", 0, -16, 20, 12, "mustard", [("+z", *entry(-5.85, 1.8, 2.4)), ("+z", *entry(4.15, 1.8, 2.4)), ("+z", -1.9, 1.6, 1.0, 2.5, "glass"),
                                                   ("-z", *entry(0, 1.8, 2.4)), ("-x", *entry(0, 1.8, 2.4)), ("+x", *entry(0, 1.8, 2.4))], floor="wall_panel_dark", lights=4, panels=(3, 2))
    lock(p, "lock", -5, -8, 0, "mustard")
    lock(p, "lock_b", 5, -8, 0, "mustard")
    # desks along the west and north walls, each with room for a few people
    for i, x in enumerate((-8.2, -5.9), 1):
        s.put("pr_terminal_ship", x, -5.45, 0).use(f"term_call_{i}", "terminal", x, -4.4, 1.5, label="Ship desk")
    s.put("sk_counter", 6.1, -4.3, 0).use("term_port_1", "terminal", 6.1, -3.2, 1.6, label="Trading desk")
    s.put("sk_shelf_c", 5.1, -5.8).put("sk_shelf_a", 7.3, -5.8)
    s.put("sk_jobboard", 7.9, 5.8, 180, 0.95).use("term_jobs", "terminal", 7.9, 4.7, 1.5, label="Job board")
    s.put("sk_vending", 9.3, 3.9, -90).put("pr_bench", -9.5, 3.6, 90).put("pr_bench", -9.5, -2.9, 90)
    m = Mesh()
    D.rug(m, -1.5, 1.5, -20.6, -11.0, "#4F6A74", y=0.018)

    for k in (-4.6, 4.6):       # posts under a beam, with what people tack to posts
        m.box("timber_dark", (0.3, 3.2, 0.3), (k, 1.6, -16), bevel=0.012, solid=True)
        m.box("timber_dark", (0.9, 0.14, 0.34), (k, 2.86, -16), bevel=0.01)
        m.box("paper", (0.2, 0.28, 0.003), (k - 0.02, 1.6, -15.847), rz(3), bevel=0, color="#ECE6D8")
        m.text("black", ("LOST: GLOVE", "ICE, 9 A BLOCK")[k > 0], 0.016, (k - 0.02, 1.66, -15.845), rz(3), depth=0.0005)
        m.box("paper", (0.16, 0.2, 0.003), (k + 0.153, 1.5, -16.02), ry(90) @ rz(-4), bevel=0, color="#D9C48A")
    m.box("timber_dark", (19.6, 0.28, 0.24), (0, 3.06, -16), bevel=0.012)

    def bags(w):        # waiting for a ship, under the window
        D.trunk(w, -1.05, 0.0, "#7A4A34", (0.7, 0.34, 0.42))
        D.trunk(w, -1.0, 0.34, "#33604F", (0.62, 0.28, 0.38))
        D.bag(w, -0.2, "#4F6A74")
        D.bag(w, 0.6, "#9A7A40", long=0.7)
        D.trunk(w, 1.25, 0.0, "#4C5A66", (0.5, 0.4, 0.4))
    D.wall(m, 0, -10.2, 180, bags, solid=(3.0, 0.5, 0.45))

    def coats(w):
        w.box("timber_pale", (2.9, 0.04, 0.34), (0, 0.44, 0.19), bevel=0.006)
        for u in (-1.3, 0, 1.3):
            w.box("steel_dark", (0.04, 0.42, 0.3), (u, 0.21, 0.19), bevel=0.004)
        D.hooks(w, 0, 2.8, n=8)
        for k, c in enumerate(("#B5602F", "#3E5F78", "#9A7A40", "#7E3A31", "#33604F")):
            D.coat(w, -1.23 + 0.5 * k + 0.17 * (k % 2), c, seed=k)
        for k in range(4):
            D.boots(w, -1.0 + 0.62 * k, ("#3A2E26", "#4A3F30")[k % 2], z=0.2)
    D.wall(m, -3.55, -21.8, 0, lambda w: (D.clock(w, 0.6, 2.35, 0.2, 6.4), D.extinguisher(w, 1.55)))
    D.wall(m, 9.8, -19.5, -90, coats, solid=(2.9, 0.46, 0.36))
    D.wall(m, -9.8, -19.9, 90, lambda w: (D.pinboard(w, 0, 1.55, 1.2, 0.8, ["haul", "fuel", "crane", "moving"]), D.first_aid(w, 1.1)))
    m.text("sign_amber", "THE THAW", 0.34, (0, 2.68, -21.79), depth=0.02, track=0.12)
    m.text("black", "CLINIC", 0.24, (-9.79, 2.72, -16), ry(90), depth=0.006, track=0.08)
    m.text("black", "WORKSHOP", 0.24, (9.79, 2.72, -16), ry(-90), depth=0.006, track=0.08)
    m.text("black", "SHIPS", 0.2, (-7.05, 2.3, -21.79), depth=0.006, track=0.1)
    m.text("black", "OUT TO THE STRIP", 0.16, (0, 2.72, -10.21), ry(180), depth=0.006, track=0.06)
    p.own_mesh("hall_things", m, far=70)
    for i in range(12):
        p.spawn(f"arrive_{i + 1}", (-4.2 + 1.3 * (i % 6) + (0.9 if i % 6 > 2 else 0), 0, -17.6 + 1.7 * (i // 6)), 0)


def thaw(p):
    """Halvard's bar: the warmest room on Sill, with the stove in the middle of it."""
    x, z = 0, -30
    s = room(p, "thaw", x, z, 24, 16, "brick", [("+z", *entry(0, 1.8, 2.4)), ("-x", *entry(0, 1.8, 2.4)), ("+x", *entry(1.1)), ("-z", -10.2, 3.6, 0.9, 3.0, "glass")],
             floor="timber", lining="timber_pale", h=4.0, lights=3, panels=(3, 2))
    door(p, "door_thaw", 0, -22, 0)
    m = Mesh()
    for k in range(5):      # beams
        u = -9.6 + 4.8 * k
        m.box("timber_dark", (0.24, 0.34, 15.5), (x + u, 3.82, z), bevel=0.01)
    # the stove on its plate, with a rail to dry gloves on
    m.cyl("steel_dark", 1.5, 0.015, (x - 3.2, 0.01, z + 0.4), seg=40)
    for a in range(5):
        t = math.radians(200 + 40 * a)
        m.rod("steel_dark", (x - 3.2 + 1.15 * math.cos(t), 0.02, z + 0.4 + 1.15 * math.sin(t)), (x - 3.2 + 1.15 * math.cos(t), 0.95, z + 0.4 + 1.15 * math.sin(t)), 0.018, seg=8)
    arc = [(x - 3.2 + 1.15 * math.cos(math.radians(200 + 8 * a)), 0.95, z + 0.4 + 1.15 * math.sin(math.radians(200 + 8 * a))) for a in range(21)]
    m.tube("steel_satin", arc, 0.02, 8)
    for a, c in ((3, "#B5602F"), (7, "#3E5F78"), (12, "#8C8377"), (17, "#9A3B2C")):
        q = np.array(arc[a])
        t = 200 + 8 * a
        m.box("cloth", (0.03, 0.3, 0.16), q - [0, 0.12, 0], ry(-t), bevel=0.012, color=c)
    for a in range(5):
        t = math.radians(200 + 40 * a)
        m.collide((0.1, 0.95, 0.5), (x - 3.2 + 1.15 * math.cos(t), 0.47, z + 0.4 + 1.15 * math.sin(t)), ry(-200 - 40 * a))
    # the bar: boards, a steel rail, a top worn pale, and shelves of bottles behind it
    bx, b0, b1 = x + 7.0, z - 6.4, z + 2.4
    L, c = b1 - b0, (b0 + b1) / 2
    m.box("timber_dark", (0.6, 1.0, L), (bx, 0.5, c), bevel=0.008)
    for k in range(22):
        m.box("timber", (0.022, 0.84, L / 22 - 0.02), (bx - 0.31, 0.52, b0 + L * (k + 0.5) / 22), bevel=0.004, color=0.85 + 0.1 * (k % 3))
    m.box("timber", (0.86, 0.06, L + 0.2), (bx - 0.05, 1.05, c), bevel=0.016, color=1.25)
    m.rod("steel_clean", (bx - 0.44, 0.2, b0 + 0.1), (bx - 0.44, 0.2, b1 - 0.1), 0.02, seg=12, caps=True)
    for k in range(6):
        m.box("steel_dark", (0.14, 0.03, 0.03), (bx - 0.37, 0.2, b0 + 0.3 + (L - 0.6) * k / 5), bevel=0)
    m.collide((0.9, 1.08, L + 0.2), (bx - 0.05, 0.54, c))
    Q.till(m, (bx + 0.05, 1.08, c + 2.6), 90)
    Q.card_reader(m, (bx - 0.2, 1.08, c + 2.1), -90)
    Q.bell(m, (bx - 0.1, 1.08, c - 3.6))
    for k in range(5):
        P.mug(m, (bx - 0.25 + 0.13 * (k % 2), 1.08, c - 2.6 + 0.9 * k), 70 * k, ("#8E3B2C", "#5F7F62", "#C9C2B4", "#33496A")[k % 4])
    for k in range(3):      # taps
        m.cyl("steel_clean", 0.03, 0.34, (bx + 0.1, 1.08, c - 0.5 + 0.22 * k), seg=12)
        m.box("timber", (0.16, 0.05, 0.04), (bx + 0.05, 1.44, c - 0.5 + 0.22 * k), bevel=0.01, color=(0.9, 1.2, 0.6)[k])
        m.rod("steel_clean", (bx + 0.1, 1.36, c - 0.5 + 0.22 * k), (bx - 0.05, 1.3, c - 0.5 + 0.22 * k), 0.012, seg=8, caps=True)

    def back(w):
        w.box("timber_dark", (5.2, 0.9, 0.5), (0, 0.45, 0.25), bevel=0.008)
        w.box("timber", (5.3, 0.05, 0.56), (0, 0.925, 0.27), bevel=0.01)
        for k in range(6):
            w.box("timber", (0.8, 0.74, 0.012), (-2.15 + 0.86 * k, 0.46, 0.506), bevel=0.004)
            w.rod("steel_clean", (-2.3 + 0.86 * k, 0.7, 0.53), (-2.0 + 0.86 * k, 0.7, 0.53), 0.008, seg=6, caps=True)
        w.box("timber_dark", (5.2, 2.0, 0.03), (0, 1.95, 0.015), bevel=0)
        g = np.random.default_rng(8)
        for j, y in enumerate((1.4, 1.95, 2.5)):
            w.box("timber", (5.1, 0.03, 0.26), (0, y, 0.15), bevel=0.004)
            w.box("lamp_warm", (4.9, 0.008, 0.02), (0, y - 0.02, 0.05), bevel=0, color=0.35)
            u = -2.4
            while u < 2.35:
                if g.random() < 0.8:
                    Q.bottle(w, (u, y + 0.015, 0.14 + 0.03 * g.random()), 360 * g.random(), ("#3B4A2A", "#7E2418", "#A8622A", "#CFC8BA", "#26384A", "#5E3A1E")[g.integers(6)], h=0.22 + 0.1 * g.random(), r=0.036)
                    u += 0.1 + 0.05 * g.random()
                else:
                    P.jar(w, (u + 0.05, y + 0.015, 0.15), 0, ("PLUMS", "SALT", "TEA", "PEEL")[g.integers(4)])
                    u += 0.2
        P.kettle(w, (-1.9, 0.95, 0.28), 20)
        P.tin(w, (1.6, 0.95, 0.26), 0, "#8E3B2C", "TIPS")
    D.wall(m, x + 11.8, z - 3.1, -90, back, solid=(5.3, 2.9, 0.56))
    D.wall(m, x + 11.8, z + 4.9, -90, lambda w: (D.picture(w, -1.4, 1.9, 0.8, 0.56, 0), D.picture(w, 0.0, 1.95, 0.7, 0.5, 2), D.clock(w, 1.3, 2.3, 0.19, 6.4)))
    D.wall(m, x + 7.0, z + 7.8, 180, lambda w: (D.pinboard(w, 0, 1.6, 1.5, 0.95, ["cook", "night", "rent", "haul", "key"]), D.hooks(w, 2.0, 1.6, n=5), D.coat(w, 1.5, "#B5602F", seed=3), D.coat(w, 2.2, "#4C5A66", seed=4), D.extinguisher(w, -1.5)))
    D.wall(m, x - 6.4, z + 7.8, 180, lambda w: (D.picture(w, -2.0, 1.9, 1.1, 0.7, 2), D.picture(w, 0.4, 1.9, 0.7, 0.5, 1), D.shelf(w, 2.6, 1.5, 1.3, [D.books(-0.5, 7, 3), D.potted(0.35)])))
    D.wall(m, x - 11.8, z + 5.0, 90, lambda w: (D.shelf(w, 0, 1.6, 1.5, [D.books(-0.6, 9, 6), D.mug(0.5)]), D.cap(w, 1.3, "#7E3A31")))
    D.rug(m, x - 9.6, x - 5.4, z + 2.6, z + 6.6, "#7E3A31", y=0.018)
    m.text("sign_amber", "THE THAW", 0.5, (x + 11.79, 3.15, z - 3.1), ry(-90), depth=0.03, track=0.1)
    for k in range(4):      # lamps low over the bar
        lz = b0 + L * (k + 0.5) / 4
        m.rod("black", (bx - 0.1, 2.3, lz), (bx - 0.1, 3.98, lz), 0.006, seg=6)
        m.lathe("enamel", [(0.2, 2.12), (0.19, 2.14), (0.1, 2.24), (0.03, 2.3), (0, 2.31)], (bx - 0.1, 0, lz), seg=18, color="#33604F", crease=60)
        m.lathe("enamel", [(0, 2.25), (0.09, 2.22), (0.2, 2.118)], (bx - 0.1, 0, lz), seg=18, color="#E4DDD2", crease=60)
        m.sphere("lamp_warm", 0.045, (bx - 0.1, 2.17, lz), seg=10, rings=6, color=0.6)
    p.own_mesh("thaw_things", m, far=80)
    for lz in (c - 2.2, c + 2.2):
        p.light((bx - 0.3, 2.0, lz), "#FFC58A", 2.4, 5, far=60)
    s.put("hp_stove", -3.2, 0.4, 0)
    p.light((x - 3.2, 0.9, z + 1.3), "#FF8A3C", 3.2, 6.5, far=70)
    for k in range(6):
        s.put("sk_stool", 6.1, -5.6 + 1.45 * k, 15 * k)
    for tx, tz in ((-9.2, -4.9), (-5.2, -5.4), (-1.0, -5.2), (3.0, -5.0), (2.6, 4.6), (-7.5, 4.6), (-8.6, -0.6)):
        s.put("sk_table", tx, tz, 20 * tx)
        for k in range(3):
            a = math.radians(40 * tx + 120 * k)
            s.put("sk_stool", tx + 0.85 * math.cos(a), tz + 0.85 * math.sin(a))
    for k, a in enumerate((20, 62, 118, 160)):      # round the front of the stove
        s.put("sk_stool", -3.2 + 2.1 * math.cos(math.radians(a)), 0.4 + 2.1 * math.sin(math.radians(a)))


def clinic(p):
    """Noor's eight beds. Its own lock, so that nobody is carried through the hall."""
    x, z = -21, -16
    s = room(p, "clinic", x, z, 22, 12, "cream", [("+x", *entry(0, 1.8, 2.4)), ("+z", *entry(1.15, 1.8, 2.4)), ("-x", -2.6, 2.6, 1.0, 2.5, "glass")],
             floor="tile_white", lamp="cool", lights=5, panels=(4, 2))
    door(p, "door_clinic", -10, z, 90)
    lock(p, "lock_clinic", x + 2, -8, 0, "cream")
    beds = [(-9.4, -1), (-6.0, -1), (-2.6, -1), (0.8, -1), (-9.4, 1), (-6.0, 1), (-2.9, 1), (4.0, 1)]
    for n, (u, k) in enumerate(beds, 1):
        s.put("sk_ward_bed", u, 5.8 * k, 0 if k < 0 else 180)
        s.use(f"bed_{n}", "bed", u + (1.05 if k < 0 else -1.15), 4.1 * k, 1.2, label="Ward bed")
        if u not in (-2.9,):
            s.put("sk_curtain", u + (1.8 if k < 0 else 1.65), 5.8 * k, 0 if k < 0 else 180)
    m = Mesh()

    def desk(w):
        w.box("white_panel", (3.4, 0.86, 0.6), (0, 0.43, 0.3), bevel=0.01, color=MINT)
        w.box("steel_satin", (3.5, 0.04, 0.68), (0, 0.88, 0.32), bevel=0.008)
        for k in range(5):
            w.box("white_panel", (0.62, 0.7, 0.012), (-1.34 + 0.67 * k, 0.46, 0.606), bevel=0.004)
            w.rod("steel_clean", (-1.44 + 0.67 * k, 0.72, 0.63), (-1.24 + 0.67 * k, 0.72, 0.63), 0.007, seg=6, caps=True)
        w.box("white_panel", (3.4, 0.7, 0.32), (0, 1.95, 0.16), bevel=0.01, color=0.95)
        for k in range(5):
            w.box("white_panel", (0.62, 0.62, 0.012), (-1.34 + 0.67 * k, 1.95, 0.326), bevel=0.004)
        w.box("lamp_cool", (3.2, 0.012, 0.04), (0, 1.594, 0.2), bevel=0, color=0.5)
        Q.desk_screen(w, (-0.9, 0.9, 0.24), 0, "camp_beds", 0.56)
        Q.keyboard(w, (-0.9, 0.9, 0.52), 0)
        P.kettle(w, (1.35, 0.9, 0.3), -30, "#4F7566")
        P.mug(w, (1.05, 0.9, 0.36), 40, "#C9C2B4")
        P.mug(w, (0.92, 0.9, 0.28), 200, "#8E3B2C")
        P.clipboard(w, (0.1, 0.9, 0.36), 8)
        P.bins(w, (0.45, 0.9, 0.16), 0, 4, 2, 3)
    D.wall(m, x + 6.6, z - 5.8, 0, desk, solid=(3.5, 2.3, 0.66))
    D.wall(m, x + 10.8, z - 4.0, -90, lambda w: (D.first_aid(w, 0.8), D.hooks(w, -0.4, 1.0, n=3), D.coat(w, -0.55, "#3F7F86", seed=2)))
    D.wall(m, x + 8.3, z + 5.8, 180, lambda w: (D.clock(w, 1.3, 2.3, 0.17, 6.4), D.pinboard(w, 0, 1.55, 1.3, 0.8, ["med", "night", "rent"]), D.extinguisher(w, -1.2)))
    m.text("black", "DOOR!  SHUT IT", 0.14, (x + 10.79, 2.82, z), ry(-90), depth=0.006, track=0.06)
    p.own_mesh("clinic_things", m, far=70)
    s.use("term_clinic", "terminal", 5.8, -4.2, 1.5, label="Treatment desk")
    s.put("pr_locker", 9.4, -5.6).put("pr_tool_cart_teal", 2.6, -2.6, 20).put("sk_stool", 7.4, -4.6)
    s.put("sk_shelf_b", 10.75, 3.9, -90)
    s.put("pr_bench", -4.7, 0, 0)


def bunks(p):
    """Two rows of double bunks with a long table between them. The four nearest the door are for visitors."""
    x, z = -23, -30
    s = room(p, "bunks", x, z, 22, 12, "navy", [("+x", *entry(0, 1.8, 2.4)), ("-x", -2.2, 2.2, 1.0, 2.4, "glass")], floor="timber", lining="timber_pale", lights=3, panels=(4, 1))
    door(p, "door_bunks", -12, z, 90)
    m = Mesh()
    n = 0
    for i in range(8):
        u = 9.0 - 2.55 * i
        for k in (-1, 1):
            s.put("hp_bunk", u, k * 4.65, 90)
            if i < 2:
                n += 1
                s.use(f"bed_{8 + n}", "bed", u - 1.0, k * 4.2, 1.1, label="Visitor's bunk")
            if i < 7:
                v = u - 1.28
                D.wall(m, x + v, z + k * 5.8, 0 if k < 0 else 180, lambda w, i=i, k=k: (
                    D.hooks(w, 0, 0.8, n=3), D.coat(w, -0.2 + 0.1 * (i % 3), ("#B5602F", "#3E5F78", "#9A7A40", "#7E3A31", "#33604F", "#4C5A66", "#6A4B3A")[(i + 3 * (k > 0)) % 7], seed=i),
                    D.trunk(w, 0, 0, ("#7A4A34", "#4C5A66", "#33604F")[(i + k) % 3], (0.6, 0.34, 0.4)), D.boots(w, 0.33 if i % 2 else -0.33, z=0.58)), solid=(0.66, 0.36, 0.44))
    D.rug(m, x - 8.6, x + 7.6, z - 0.9, z + 0.9, "#33496A", y=0.018)
    D.wall(m, x + 10.8, z + 3.4, -90, lambda w: (D.pinboard(w, 0, 1.5, 1.2, 0.7, ["night", "key", "rent", "moving"]), D.lamp(w, 0, 2.3)))
    m.text("black", "QUIET.  A SHIFT IS ASLEEP.", 0.13, (x + 10.79, 2.82, z), ry(-90), depth=0.006, track=0.05)
    p.own_mesh("bunk_things", m, far=60)
    s.put("hp_table", -3.6, 0, 0).put("hp_table", 2.2, 0, 0)
    s.put("ob_p_heater", -10.1, -4.6, 90)


def kitchen(p):
    x, z = 18, -33
    s = room(p, "kitchen", x, z, 12, 10, "green", [("-x", *entry(4.1)), ("+x", *entry(2.0)), ("-z", 1.4, 4.4, 1.1, 2.3, "glass")], floor="tile_white", lights=2)
    door(p, "door_kitchen", 12, z + 4.1, -90, slide=-1, style="room", color=PAINT["green"])
    s.put("sk_kitchenette", -4.6, -4.8).put("sk_kitchenette", -2.6, -4.8).put("sk_shelf_a", -0.4, -4.8)
    s.put("sk_washer", 4.0, 4.8, 180).put("sk_washer_b", 3.3, 4.8, 180).put("sk_washer", 2.6, 4.8, 180).put("sk_shelf_b", 0.8, 4.8, 180)
    s.put("sk_washing", 2.9, 3.0, 0, 3.15)
    m = Mesh()
    m.box("steel_satin", (3.2, 0.05, 1.1), (x - 2.6, 0.9, z + 0.6), bevel=0.008)
    for a in (-1.45, 1.45):
        for b in (-0.45, 0.45):
            m.box("steel_satin", (0.06, 0.88, 0.06), (x - 2.6 + a, 0.44, z + 0.6 + b), bevel=0.004)
    m.box("steel_satin", (3.0, 0.03, 1.0), (x - 2.6, 0.3, z + 0.6), bevel=0.004)
    m.collide((3.2, 0.93, 1.1), (x - 2.6, 0.46, z + 0.6))
    for k, (r, h) in enumerate(((0.24, 0.34), (0.2, 0.28), (0.24, 0.3))):
        Q.stockpot(m, (x - 3.7 + 0.6 * k, 0.925 if k else 0.315, z + 0.6), 30 * k, r, h)
    B.sack(m, (x - 1.6, 0.315, z + 0.6), 10)
    B.sack(m, (x - 2.2, 0.315, z + 0.7), 60, label="OATS", seed=2)
    B.loaf(m, (x - 2.0, 0.925, z + 0.5), 20)
    B.loaf(m, (x - 1.6, 0.925, z + 0.7), 70)

    def showers(w):     # two cubicles with curtains, along the east wall
        for k in (-1, 0, 1):
            w.box("tile_white", (0.08, 2.2, 1.3), (1.1 * k, 1.1, 0.65), bevel=0)
            w.collide((0.1, 2.2, 1.3), (1.1 * k, 1.1, 0.65))
        for k in (-0.55, 0.55):
            w.cyl("steel_clean", 0.09, 0.03, (k, 2.05, 0.3), seg=16)
            w.rod("steel_clean", (k, 2.08, 0.3), (k, 2.14, 0.0), 0.012, seg=8)
            w.box("steel_dark", (0.98, 0.01, 1.1), (k, 0.02, 0.62), bevel=0)
            for j in range(7):
                w.box("cloth", (0.06, 1.75, 0.03), (k - 0.46 + 0.055 * j, 1.1, 1.24 + 0.02 * (j % 2)), ry(25 * (-1) ** j), bevel=0.006, color=("#3E5F78", "#9A7A40")[k > 0])
        w.rod("steel_clean", (-1.1, 2.02, 1.24), (1.1, 2.02, 1.24), 0.012, seg=8)
    D.wall(m, x + 5.8, z - 2.3, -90, showers)
    D.wall(m, x - 5.8, z - 1.6, 90, lambda w: (D.extinguisher(w, -0.9), D.shelf(w, 0.3, 1.5, 1.4, [D.carton(-0.45, "TEA", 1), D.tin(0.0, "SALT"), D.tin(0.16, "DRIPPING", "#8E3B2C"), D.mug(0.45)])))
    p.own_mesh("kitchen_things", m, far=50)
    q = room(p, "plant", x + 11, z, 10, 10, "grey", [("-x", *entry(2.0))], floor="wall_panel_dark", lining="wall_panel_dark", lamp="cool", lights=2)
    door(p, "door_plant", 24, z + 2, -90, style="room", color=PAINT["grey"])
    q.put("ob_p_generator", -2.2, -3.9, 0).put("ob_p_generator", 1.4, -3.9, 0).put("pr_workbench_c", 3.3, 4.35, 180).put("pr_locker", -0.6, 4.55, 180)
    m = Mesh()
    for k in range(2):      # two hot-water tanks, and the mains that warm every floor
        c = (x + 11 + 3.4, 0, z - 0.9 + 2.3 * k)
        m.lathe("white", [(0, 0.1), (0.8, 0.1), (0.85, 0.16), (0.85, 2.2), (0.6, 2.5), (0, 2.58)], c, seg=32, color=("#7E3A31", "#36475F")[k])
        for y in (0.6, 1.8):
            m.lathe("steel_dark", [(0.855, y), (0.875, y), (0.875, y + 0.07), (0.855, y + 0.07)], c, seg=32)
        m.collide((1.5, 2.5, 1.5), (c[0], 1.25, c[2]))
        m.tube("steel_satin", smooth_path([(c[0], 2.5, c[2]), (c[0], 2.95, c[2]), (c[0] - 1.0, 2.98, c[2]), (x + 6.3, 2.98, c[2])], 5), 0.06, 12)
    m.box("plastic", (0.08, 0.64, 0.86), (x + 6.24, 1.55, z - 1.6), bevel=0.01, color="#33373A")
    page(m, "camp_heat", (0.76, 0.54), (x + 6.283, 1.55, z - 1.6), ry(90))
    p.own_mesh("plant_things", m, far=50)


def workshop(p):
    """Saws, drills and sledges, and a lock of its own for the cutters. Edda's weather post is through the far door."""
    x, z = 18, -16
    s = room(p, "workshop", x, z, 16, 12, "red", [("-x", *entry(0, 1.8, 2.4)), ("+z", *entry(0.15, 1.8, 2.4)), ("+x", *entry(0))], floor="wall_panel_dark", lamp="cool", lights=4)
    door(p, "door_workshop", 10, z, -90)
    lock(p, "lock_cut", x + 1, -8, 0, "red")
    s.put("pr_workbench", -5.9, -5.3, 0).put("pr_workbench_b", -3.3, -5.3, 0).use("term_repair", "terminal", -5.9, -4.0, 1.5, label="Workbench")
    s.put("sk_counter", 4.9, -3.6, 0).put("sk_shelf_b", 3.7, -5.8).put("sk_shelf_c", 5.9, -5.8).use("term_shop_1", "terminal", 4.9, -2.5, 1.6, label="Camp stores")
    s.put("pr_tool_cart_red", -2.2, -2.9, 35).put("pr_drum", -7.2, 5.2).put("pr_drum", -6.5, 5.35, 40).put("pr_locker", 6.9, 5.55, 180).put("pr_locker", 5.6, 5.55, 180)
    m = Mesh()
    D.wall(m, x - 0.2, z - 5.8, 0, lambda w: (D.toolboard(w, 0, 1.65, 2.0), D.gas_pair(w, 2.0)), solid=())
    D.wall(m, x - 4.5, z + 5.8, 180, lambda w: (D.tyres(w, 1.2, 3), D.hose_reel(w, -0.2, 1.35), D.jerrycans(w, -1.5, 3), D.extinguisher(w, 2.3)), solid=())
    m.collide((0.9, 0.75, 0.9), (x - 5.7, 0.37, z + 5.3)).collide((1.0, 0.4, 0.3), (x - 3.0, 0.2, z + 5.65)).collide((0.6, 1.3, 0.35), (x + 1.8, 0.65, z - 5.62))
    # an ice saw in for mending: a round blade on a sledge
    a = np.array([x - 4.0, 0, z + 1.9])
    saw(m, a, 15)
    m.collide((2.4, 1.1, 1.2), a + [0, 0.55, 0], ry(15))
    Q.rock_drill(m, (x + 4.6, 0, z + 2.9), 180)
    m.collide((2.5, 1.5, 1.6), (x + 4.6, 0.75, z + 2.9)).collide((1.6, 1.5, 0.5), (x + 2.6, 0.75, z + 2.9))
    m.text("black", "WEATHER", 0.18, (x + 7.79, 2.4, z), ry(-90), depth=0.006, track=0.08)
    p.own_mesh("workshop_things", m, far=60)


def saw(m, at, yaw):
    q = Mesh()
    for s in (-1, 1):
        q.tube("steel_satin", smooth_path([(-1.2, 0.3, s * 0.42), (-1.1, 0.08, s * 0.42), (-0.7, 0.03, s * 0.42), (1.1, 0.03, s * 0.42)], 5), 0.03, 8)
        for u in (-0.6, 0.1, 0.8):
            q.box("steel_dark", (0.05, 0.3, 0.05), (u, 0.17, s * 0.42), bevel=0.004)
    q.box("orange", (1.7, 0.08, 0.95), (0.1, 0.35, 0), bevel=0.01)
    q.box("orange", (0.7, 0.45, 0.6), (0.45, 0.6, 0.05), bevel=0.03)
    q.box("steel_dark", (0.5, 0.06, 0.4), (0.45, 0.85, 0.05), bevel=0.01)
    q.cyl("steel_clean", 0.5, 0.012, (-0.55, 0.62, -0.25), rx(90), seg=48)
    for k in range(40):
        t = 2 * math.pi * k / 40
        q.box("steel_clean", (0.05, 0.03, 0.014), (-0.55 + 0.505 * math.cos(t), 0.62 + 0.505 * math.sin(t), -0.244), rz(math.degrees(t) + 25), bevel=0)
    q.cyl("steel_dark", 0.11, 0.05, (-0.55, 0.62, -0.27), rx(90), seg=20)
    q.box("steel_dark", (0.9, 0.08, 0.1), (-0.1, 0.62, -0.2), bevel=0.01)
    q.tube("steel_dark", smooth_path([(0.9, 0.38, -0.35), (1.15, 0.9, -0.35), (1.2, 1.02, -0.3), (1.2, 1.02, 0.3), (1.15, 0.9, 0.35), (0.9, 0.38, 0.35)], 5), 0.018, 8)
    m.merge(q, at, ry(yaw))


def weather(p):
    """Edda's post: windows on two sides, her desk under them, and the forecast on the door."""
    x, z = 31, -16
    s = room(p, "weather", x, z, 10, 8, "navy", [("-x", *entry(0)), ("+z", -3.6, 3.8, 1.0, 2.5, "glass"), ("+x", -2.8, 2.8, 1.0, 2.5, "glass")], lining="timber_pale", lights=2)
    door(p, "door_weather", 26, z, -90, style="room", color=PAINT["navy"])
    m = Mesh()
    D.rug(m, x - 1.2, x + 3.0, z - 2.6, z + 1.0, "#33496A", y=0.018)
    for (w_, d_), (u, v) in (((7.4, 0.8), (0.3, 3.35)),):     # her desk
        m.box("timber_pale", (w_, 0.045, d_), (x + u, 0.76, z + v), bevel=0.008)
        for k in range(4):
            m.box("steel_dark", (0.05, 0.74, d_ - 0.1), (x + u - w_ / 2 + 0.2 + (w_ - 0.4) * k / 3, 0.37, z + v), bevel=0.004)
        m.collide((w_, 0.78, d_), (x + u, 0.39, z + v))
    for k, (u, name) in enumerate(((-2.2, "camp_forecast"), (-0.9, "camp_wind"), (2.2, "camp_strip"))):
        Q.desk_screen(m, (x + u, 0.783, z + 3.52), 180 + (8, -6, 0)[k], name, 0.6)
        Q.keyboard(m, (x + u, 0.783, z + 3.14), 180)
    P.bench_lamp(m, (x + 3.6, 0.783, z + 3.4), 200)
    P.mug(m, (x + 0.1, 0.783, z + 3.2), 30, "#5F7F62")
    P.clipboard(m, (x + 0.7, 0.785, z + 3.2), 175)
    for k in range(3):
        k_ = Mesh()
        Q.radio_set(k_, seed=3 + k, w=1.1, h=0.36)
        m.merge(k_, (x + 4.55 - 3.9, 0.95 + 0.38 * k, z - 3.55), ry(0))
    m.box("steel_dark", (1.24, 0.95, 0.5), (x + 0.65, 0.47, z - 3.53), bevel=0.01)
    m.collide((1.3, 2.1, 0.55), (x + 0.65, 1.05, z - 3.5))
    D.wall(m, x - 2.6, z - 3.8, 0, lambda w: (D.pinboard(w, 0, 1.6, 1.9, 1.1, ["night", "haul", "fuel", "moving", "window", "key"]), D.shelf(w, 0, 0.9, 1.9, [D.books(-0.85, 12, 4), D.books(0.1, 9, 9)])))
    D.wall(m, x + 3.3, z - 3.8, 0, lambda w: (D.picture(w, 0, 1.9, 1.0, 0.7, 2), D.hooks(w, 0, 0.9, y=1.3, n=3), D.coat(w, -0.1, "#4B5468", y=1.3, seed=5)))
    # the forecast, pinned beside the door where nobody can miss it on the way out
    D.wall(m, x - 4.8, z - 1.9, 90, lambda w: (w.box("timber", (0.7, 0.9, 0.02), (0, 1.55, 0.01), bevel=0.004), w.box("paper", (0.6, 0.8, 0.004), (0, 1.55, 0.022), bevel=0, color="#ECE6D8"),
                                            w.text("black", "FORECAST", 0.06, (0, 1.84, 0.025), depth=0.001), w.text("black", "Bad.", 0.12, (0, 1.62, 0.025), depth=0.001),
                                            w.text("black", "40 minutes, then worse.", 0.032, (0, 1.5, 0.025), depth=0.001), w.text("black", "E. Runciman", 0.03, (0.1, 1.24, 0.025), depth=0.001)))
    p.own_mesh("weather_things", m, far=50)
    s.put("sk_stool", -1.5, 2.3).put("sk_stool", 2.2, 2.4).put("ob_p_plot", 0.9, -0.9)
    s.use("term_weather", "terminal", -1.5, 2.3, 1.5, label="Weather desk")


# ---------------------------------------------------------------- outside
def upper(p):
    """More bunks on the roofs, with lamps in the windows, and snow on everything flat."""
    rows = [("rooms_a", "cream", -25, 3.85, -18.3, 180), ("mixed_a", "green", -25, 3.85, -13.6, 0), ("rooms_b", "navy", -26, 3.85, -32.5, 180), ("slim", "red", -26, 3.85, -28.2, 0),
            ("mixed_b", "mustard", 3.2, 3.85, -18.4, 180), ("rooms_a", "red", 18, 3.85, -18.6, 180), ("plain", "grey", 18, 3.85, -33, 0), ("rooms_b", "cream", -27, 7.75, -30.4, 0)]
    boxes(p, rows)
    m = Mesh()
    for i, (kind, c, x, y, z, yaw) in enumerate(rows):
        if not any(r[3] > y and abs(r[2] - x) < 6 and abs(r[4] - z) < 3.5 for r in rows):
            roof_snow(m, x, z, 11.9, 3.95, y + 3.56, 60 + i, 0.2)
    for i, (x, z, w, d, y) in enumerate(((0, -16, 20, 12, 3.6), (0, -30, 24, 16, 4.4), (-21, -16, 22, 12, 3.6), (-23, -30, 22, 12, 3.6), (18, -33, 12, 10, 3.6),
                                         (29, -33, 10, 10, 3.6), (18, -16, 16, 12, 3.6), (31, -16, 10, 8, 3.6), (-5, -8, 4, 4, 3.6), (5, -8, 4, 4, 3.6), (-19, -8, 4, 4, 3.6), (19, -8, 4, 4, 3.6))):
        roof_snow(m, x, z, w, d, y, 80 + i, 0.24 if w > 4 else 0.16)
    # blown against the walls, away from every door
    for i, (x0, x1, z0, z1, h, side) in enumerate(((-32, -22.6, -10, -7.4, 0.9, "-z"), (-16.6, -7.4, -10, -7.8, 0.7, "-z"), (7.4, 16.6, -10, -7.6, 0.8, "-z"), (21.4, 25.8, -10, -7.8, 0.6, "-z"),
                                                 (-36.6, -34, -35, -25, 1.2, "+x"), (-34.6, -32, -21.5, -10.5, 1.0, "+x"), (-33, -13, -38.8, -36, 1.3, "+z"), (-11.5, 11.5, -40.0, -38, 0.7, "+z"),
                                                 (13, 33.5, -40.4, -38, 1.1, "+z"), (34, 36.6, -37.5, -28.5, 1.1, "-x"), (36, 38, -19.5, -12.5, 0.6, "-x"))):
        heap(m, x0, x1, z0, z1, h, 100 + i, walls=side)
    heap(m, 26.3, 35.5, -12, -9.6, 0.55, 120, walls="-z")
    for i, (x, z, w, d, h) in enumerate(((-42, -8, 7, 9, 0.9), (43, -6, 9, 6, 0.8), (-40, -58, 11, 7, 1.1), (4, -56, 16, 9, 1.0), (71, -8, 7, 8, 0.8), (40, -58, 9, 8, 1.0))):
        heap(m, x - w / 2, x + w / 2, z - d / 2, z + d / 2, h, 130 + i)
    p.own_mesh("drifts", m)


def outside(p):
    m = Mesh()
    flat = np.array([[1, 0, 0], [0, 0, 1], [0, -1, 0]], float)
    # the name over the front door, on posts, for people coming in from the strip
    for u in (-7.5, 0, 7.5):
        m.box("white", (0.2, 2.9, 0.2), (u, 5.05, -10.5), bevel=0, color=FRAME)
        m.beam("white", (u, 6.3, -10.5), (u, 3.9, -12.4), 0.14, color=FRAME)
    m.box("timber_dark", (17.4, 2.0, 0.18), (0, 6.1, -10.35), bevel=0.02)
    m.text("lamp_warm", "SILL CAMP", 1.25, (0, 5.48, -10.25), depth=0.05, track=0.12)
    m.box("timber", (17.8, 0.16, 0.3), (0, 7.14, -10.35), bevel=0.02)
    # the clinic's mark, over its lock and flat on the roof
    for mat, at, r, k in (("lamp_green", (-19, 5.0, -5.85), np.eye(3), 1.5),):
        m.box("white", (2.2, 2.2, 0.12), (-19, 5.0, -5.95), bevel=0.03, color=MINT)
        m.box(mat, (k, k * 0.32, 0.05), at, r, bevel=0)
        m.box(mat, (k * 0.32, k, 0.05), at, r, bevel=0)
        for s in (-0.8, 0.8):
            m.box("white", (0.14, 1.4, 0.14), (-19 + s, 4.2, -6.1), bevel=0, color=FRAME)
    for x, text in ((-5, "IN"), (5, "OUT"), (-19, "CLINIC"), (19, "CUTTERS")):
        wide = text_width(text, 0.3, track=0.1) + 0.3
        mid = x + 0.8 + wide / 2
        m.box("steel_dark", (wide, 0.52, 0.1), (mid, 2.9, -5.95), bevel=0.01)
        m.text("paint_white", text, 0.3, (mid, 2.75, -5.9), depth=0.01, track=0.1)
        m.box("steel_dark", (0.5, 0.14, 0.38), (x - 0.85, 2.95, -5.88), bevel=0.01)
        m.box("lamp_warm", (0.4, 0.03, 0.2), (x - 0.85, 2.87, -5.84), bevel=0)
        p.light((x - 0.85, 2.7, -5.2), WARM, 2.6, 7, far=180)
    # where loads for the strip are stood, within reach of two mats
    for s in (-1, 1):
        m.box("yellow", (7.0, 0.012, 0.16), (30.5, 0.006, -4.9 + 2.6 * s), bevel=0, skip="-y")
        m.box("yellow", (0.16, 0.012, 5.36), (30.5 + 3.42 * s, 0.006, -4.9), bevel=0, skip="-y")
    m.text("yellow", "FREIGHT", 0.6, (30.5, 0.008, -2.75), rx(-90), depth=0.004, track=0.1)
    # steel mats to stamp your boots on
    for x in (-5.85, 4.15, -19.85, 18.15):
        m.box("grating", (1.9, 0.03, 1.6), (x, 0.015, -5.1), bevel=0)
    # the stove's chimney, with the heat plant's two beside it
    for x, z, y0, h, r in ((-3.2, -29.6, 4.4, 4.2, 0.22), (26.8, -37.0, 3.6, 5.5, 0.32), (30.4, -37.0, 3.6, 5.5, 0.32)):
        m.lathe("steel_dark", [(r + 0.15, y0), (r + 0.15, y0 + 0.2), (r, y0 + 0.3), (r, y0 + h), (r + 0.06, y0 + h), (r + 0.06, y0 + h + 0.1), (r - 0.06, y0 + h + 0.1), (r - 0.06, y0 + h - 0.3), (0, y0 + h - 0.3)], (x, 0, z), seg=20)
        m.lathe("steel_dark", [(r + 0.2, y0 + h + 0.35), (0, y0 + h + 0.6), (0, y0 + h + 0.33), (r + 0.2, y0 + h + 0.33)], (x, 0, z), seg=20)
        for a in range(3):
            c = ry(120 * a) @ np.array([r + 0.02, 0, 0])
            m.rod("steel_dark", (x + c[0], y0 + h, z + c[2]), (x + c[0], y0 + h + 0.38, z + c[2]), 0.015, seg=5)
    # instruments: a fenced patch with the snow gauge, a screen of louvres and a cup wheel
    gx, gz = 41, -16
    for k in range(5):
        for s in (-1, 1):
            m.box("timber_pale", (0.07, 1.0, 0.07), (gx - 2.4 + 1.2 * k, 0.5, gz + s * 2.4), bevel=0.006)
        if k not in (2,):
            m.box("timber_pale", (0.07, 1.0, 0.07), (gx + 2.4, 0.5, gz - 2.4 + 1.2 * k), bevel=0.006)
    for s in (-1, 1):
        for y in (0.5, 0.92):
            m.box("timber_pale", (4.9, 0.07, 0.025), (gx, y, gz + s * 2.4), bevel=0.004)
        m.collide((4.9, 1.0, 0.1), (gx, 0.5, gz + s * 2.4))
    for y in (0.5, 0.92):
        m.box("timber_pale", (0.025, 0.07, 4.9), (gx + 2.4, y, gz), bevel=0.004)
    m.collide((0.1, 1.0, 4.9), (gx + 2.4, 0.5, gz))
    m.lathe("steel_clean", [(0.12, 0.0), (0.12, 0.9), (0.17, 1.0), (0.18, 1.0), (0.13, 0.88), (0.1, 0.88), (0.1, 0.3), (0, 0.3)], (gx, 0, gz), seg=24)
    for k in range(9):
        m.box("red" if k % 2 else "paint_white", (0.05, 0.1, 0.012), (gx, 0.05 + 0.1 * k, gz - 0.125), bevel=0)
    m.collide((0.34, 1.0, 0.34), (gx, 0.5, gz))
    for dx, dz in ((1.5, 1.4),):
        m.box("timber_pale", (0.62, 0.05, 0.62), (gx + dx, 1.95, gz + dz), bevel=0.01, color=1.2)
        for k in range(6):
            for r in (0, 90):
                for s in (-1, 1):
                    m.box("timber_pale", (0.56, 0.07, 0.012), np.array([gx + dx, 1.35 + 0.1 * k, gz + dz]) + ry(r) @ np.array([0, 0, s * 0.27]), ry(r) @ rx(-35 * s), bevel=0, color=1.2)
        for a in (-0.25, 0.25):
            for b in (-0.25, 0.25):
                m.box("timber_pale", (0.05, 1.92, 0.05), (gx + dx + a, 0.96, gz + dz + b), bevel=0.004)
        m.collide((0.6, 1.95, 0.6), (gx + dx, 0.97, gz + dz))
    m.cyl("steel_satin", 0.035, 3.4, (gx + 1.5, 0, gz - 1.5), seg=10)
    m.collide((0.12, 3.4, 0.12), (gx + 1.5, 1.7, gz - 1.5))
    for k in range(3):
        c = ry(120 * k) @ np.array([0.28, 0, 0])
        m.rod("steel_satin", (gx + 1.5, 3.38, gz - 1.5), (gx + 1.5 + c[0], 3.38, gz - 1.5 + c[2]), 0.008, seg=6)
        m.sphere("plastic", 0.07, (gx + 1.5 + c[0], 3.38, gz - 1.5 + c[2]), seg=10, rings=6, color="#9A3B2C")
    # meltwater tank in the yard behind the bar, lagged and strapped
    B.water_tank(m, (40.5, 0, -33), 2.4, 4.6, 90)
    m.collide((4.2, 5, 4.2), (40.5, 2.5, -33))
    p.own_mesh("outside", m)
    p.put("sk_mast", (33.5, 3.6, -18.5)).put("sk_dish_4", (29.2, 3.6, -17.4), 200).put("sk_air_unit", (-12.9, 3.6, -14), 90).put("sk_air_unit", (12.5, 3.6, -13), 0).put("sk_air_unit", (8.5, 4.4, -35), 0)
    p.put("hx_ball_white", (-41, 0, -46), 20).put("hx_ball_white", (-41, 0, -37.6), 20)
    for i, (x, z) in enumerate(((-12.4, -6.9), (-13.8, -6.6), (11.4, -6.8), (13.0, -7.0), (12.2, -5.4))):
        p.put("pr_crate_" + ("white", "teal", "orange", "green")[i % 4], (x, 0, z), 7 * i)
    for x, z, a in ((-35.5, -3.5, 150), (38.5, -3.5, -150), (38, -44, 200), (-36, -48, 30)):
        p.put("sk_floodlight", (x, 0, z), a)
        aim = ry(a) @ np.array([0, -0.62, 1.0])
        p.light((x, 6.8, z), COLD, 9, 34, spot=50, aim=aim / np.linalg.norm(aim), far=300)


def cutting(p):
    """Where the ice is sawn: a stepped face, a travelling crane, stacks waiting for a ship, and a wall of spoiled blocks for the wind."""
    m = Mesh()
    n = 0
    # the face, in steps a block high
    for j in range(5):
        z = -62.5 + 1.9 * j
        for i in range(13):
            if j == 4 and i % 5 in (1, 2) or j == 3 and i in (6, 7):
                continue        # already taken
            n += 1
            h = 1.15 * (5 - j) - (0.0 if (i * 3 + j) % 4 else 0.25)
            block(m, 47 + 1.95 * i, -0.1, z, 0, (1.9, h + 0.1, 1.84), n)
    for i in range(7):
        heap(m, 45.5 + 3.8 * i, 49.8 + 3.8 * i, -53.9, -51.8, 0.3, 200 + i, color=tuple(np.asarray(SNOW) * 1.05))
    # stacks in the yard, two and three high
    for k, (x, z, nx, ny, nz) in enumerate(((49, -24, 3, 3, 2), (49, -31, 3, 2, 2), (49, -38, 3, 3, 2), (67.5, -24, 2, 2, 2), (67.5, -45, 3, 2, 2))):
        for a in range(nx):
            for c in range(nz):
                for b in range(ny - ((a + c + k) % 4 == 3)):
                    n += 1
                    block(m, x + 1.62 * a, 1.03 * b + 0.12, z + 1.14 * c, 0, (1.5, 1.0, 1.0), n)
        for c in range(nz):
            m.box("timber", (1.62 * nx, 0.12, 0.14), (x + 0.81 * (nx - 1), 0.06, z + 1.14 * c), bevel=0.006)
    # crane on rails along z
    cx, cz, W, H = 59, -36, 9.0, 6.6
    for s in (-1, 1):
        x = cx + s * W / 2
        m.box("steel_dark", (0.12, 0.14, 32), (x, 0.09, -35), bevel=0.01)
        m.box("timber_dark", (0.4, 0.05, 32), (x, 0.02, -35), bevel=0)
        for t in (-1, 1):
            m.beam("yellow", (x, 0.5, cz + 1.9 * t), (x - s * 0.25, H, cz + 0.45 * t), 0.24)
            m.cyl("steel_dark", 0.24, 0.16, (x - 0.08, 0.36, cz + 1.9 * t), rz(-90), seg=20)
        m.box("yellow", (0.3, 0.3, 4.6), (x, 0.62, cz), bevel=0.02)
        m.beam("yellow", (x - s * 0.1, 3.0, cz - 1.3), (x - s * 0.1, 3.0, cz + 1.3), 0.16)
        m.collide((0.6, 3.2, 4.8), (x, 1.6, cz))
        m.collide((0.3, 0.16, 32), (x, 0.08, -35))
    for t in (-0.45, 0.45):
        m.box("yellow", (W + 1.6, 0.5, 0.2), (cx, H + 0.25, cz + t), bevel=0.02)
    m.box("steel_dark", (1.1, 0.4, 1.3), (cx - 1.2, H + 0.72, cz), bevel=0.03)
    m.cyl("steel_satin", 0.18, 0.8, (cx - 1.2, H + 0.72, cz - 0.4), rx(90), seg=18)
    for t in (-0.05, 0.05):
        m.rod("steel_dark", (cx - 1.2 + t, 3.1, cz), (cx - 1.2 + t, H + 0.6, cz), 0.012, seg=6)
    m.box("orange", (0.34, 0.4, 0.24), (cx - 1.2, 3.0, cz), bevel=0.03)
    for s in (-1, 1):       # tongs round a block
        m.tube("steel_dark", smooth_path([(cx - 1.2, 2.82, cz), (cx - 1.2 + s * 0.5, 2.6, cz), (cx - 1.2 + s * 0.84, 2.3, cz), (cx - 1.2 + s * 0.76, 1.95, cz)], 5), 0.035, 8)
    n += 1
    block(m, cx - 1.2, 1.5, cz, 4, (1.5, 1.0, 1.0), n)
    m.text("black", "4 T", 0.34, (cx + 2.6, H + 0.1, cz + 0.56), depth=0.006)
    # a saw at the face with its panel, and the buggy that drags the sledges
    saw(m, (57.5, 0, -50.4), -80)
    m.collide((1.2, 1.1, 2.4), (57.5, 0.55, -50.4))
    Q.buggy(m, (66.5, 0, -33.5), 10)
    m.collide((1.9, 1.5, 3.4), (66.5, 0.75, -33.5), ry(10))
    sl = np.array([66.0, 0, -38.6])
    for s in (-0.6, 0.6):
        m.tube("steel_satin", smooth_path([sl + [s, 0.05, 1.6], sl + [s, 0.05, -1.3], sl + [s, 0.15, -1.6], sl + [s, 0.35, -1.75]][::-1], 5), 0.04, 8)
    m.box("timber", (1.6, 0.08, 3.0), sl + [0, 0.3, 0.1], bevel=0.008)
    for s in (-1, 1):
        for t in (-0.9, 0.9):
            m.box("steel_dark", (0.06, 0.24, 0.06), sl + [0.6 * s, 0.17, t], bevel=0)
    m.collide((1.6, 0.36, 3.2), sl + [0, 0.18, 0])
    for t in (-0.55, 0.65):
        n += 1
        block(m, sl[0], 0.34, sl[2] + t, 0, (1.4, 0.9, 1.0), n)
    # the wall for the wind, down the west side
    for i in range(24):
        for b in range(3 if i % 7 else 2):
            n += 1
            block(m, -46.2, 0.98 * b, -60 + 1.56 * i + 0.4 * (b % 2), 90, (1.5, 1.0, 1.0), n, solid=False)
    m.collide((1.1, 2.9, 37.8), (-46.2, 1.45, -42.0))
    p.own_mesh("cutting", m)
    mast_light(p, 72.5, -52, (58, -40), energy=24.0)
    mast_light(p, 45, -42, (58, -48), energy=20.0)



def build():
    p = Place("sill_camp", [KIT, STATION, HARROW, OSTRELL])
    hall(p)
    ground(p)
    strip(p)
    mats(p)
    rope(p)
    thaw(p)
    clinic(p)
    bunks(p)
    kitchen(p)
    workshop(p)
    weather(p)
    upper(p)
    outside(p)
    cutting(p)
    p.view("hero", (-62, 30, 78), (2, 0, -12), 58)
    p.view("front", (9, 1.7, 9), (-3, 3.4, -14), 75)
    p.view("strip", (-104, 3.5, 79), (0, 1, 60), 70)
    p.view("hall", (8.6, 1.7, -11.2), (-6, 1.3, -20), 85)
    p.view("thaw", (-10.6, 1.7, -23.4), (5, 1.3, -33), 85)
    p.view("bar", (3.2, 1.7, -27.4), (11, 1.3, -33.5), 75)
    p.view("clinic", (-11.2, 1.7, -14.4), (-28, 0.9, -17), 82)
    p.view("bunks", (-13, 1.7, -29.2), (-30, 1.0, -30.6), 80)
    p.view("kitchen", (22.6, 1.7, -31.4), (13, 1.0, -35), 88)
    p.view("workshop", (25.2, 1.7, -17.5), (11, 1.0, -14), 88)
    p.view("weather", (27, 1.7, -19), (34, 1.0, -12), 85)
    p.view("cutting", (44, 6, -16), (60, 2, -48), 70)
    p.view("north", (-50, 22, -74), (0, 2, -20), 60)
    return finish(p)
