"""The Seed Vault: one of everything that ever grew, kept cold under a snow bank on Sill. Also a storm shelter.

Origin in the middle of the vault, ground at y=0. The only door is at +Z. Nothing is dug: the bank is heaped up.
Along Z: door 33, porch 27..33, shelter 15..27, vault -19..15.
"""
import math

import numpy as np

from ..kit import drift
from ..kit.mesh import Mesh, rx, ry, rz
from ..kit.place import Place
from ..kits import lantern_domes as ld
from ..kits import props
from ..kits import props_lantern as L
from ..kits.lantern import KIT as GARDEN, path_light
from ..kits.lantern_domes import CREAM
from ..kits.station import KIT as STATION

# Sill, ice plain. Ground varies 1.5 m over 50 m.
PLACEMENT = {"body": 3, "lat": 16.457, "lon": -157.074, "elevation": 134.5, "heading": 0.0}
VW, VL, VZ = 10.0, 34.0, -2.0
SW, SL, SZ = 9.0, 12.0, 21.0
TOP, TX, TZ0, TZ1 = 7.4, 6.5, -21.0, 25.0         # flat top of the bank
PAD_Z = 56.0


def bank(m, turn, snow):
    """Snow heaped over the vault, 13 m wide at the top and about 38 m at the foot."""
    g = np.random.default_rng(40)
    ph = g.random(8) * 6.28
    foot = 12.5

    def h(x, z):
        d = math.hypot(max(abs(x) - TX, 0), max(TZ0 - z, z - TZ1 - 1.2, 0)) / foot
        s = 1 - min(d, 1)
        return TOP * s + 0.26 * math.sin(math.pi * min(d, 1)) * (math.sin(x * 0.5 + ph[0]) * math.sin(z * 0.37 + ph[1]) + 0.4 * math.sin(z * 0.9 + x * 0.6 + ph[2])) - 0.1 + 0.085 * s

    def quad(x0, x1, z0, z1, nx, nz):
        fn = lambda u, v: (x0 + (x1 - x0) * u, h(x0 + (x1 - x0) * u, z0 + (z1 - z0) * v), z0 + (z1 - z0) * v)
        k = Mesh()
        k.sheet("blown_snow", fn, nx, nz, color=snow, both=False)
        m.merge(drift.lay(k, turn))

    X, Z0 = TX + foot, TZ0 - foot
    quad(-X, X, Z0, TZ1 + 1.2, 46, 66)
    # solid slopes
    ln, tilt = math.hypot(TOP, foot), math.degrees(math.atan2(TOP, foot))
    zc, zl = (TZ0 + TZ1 + 1) / 2, TZ1 + 1 - TZ0
    for s in (-1, 1):
        q = rz(-s * tilt)
        m.collide((ln, 1.0, zl), np.array([s * (TX + foot / 2), TOP / 2, zc]) - q @ np.array([0, 0.5, 0]), q)
    q = rx(-tilt)
    m.collide((2 * TX + 1, 1.0, ln), np.array([0, TOP / 2, TZ0 - foot / 2]) - q @ np.array([0, 0.5, 0]), q)
    m.collide((2 * TX, 1.0, zl), (0, TOP - 0.5, zc))
    # concrete face round the door
    out = [(-X, 0), (X, 0), (TX + 0.6, -TOP - 0.5), (-TX - 0.6, -TOP - 0.5)]
    dw = 2.6
    dw = SW / 2 + 0.06           # the hole follows the shelter's own arch, so no concrete shows inside
    arc = [(dw * math.cos(math.pi * k / 24), -2.0 - 2.86 * math.sin(math.pi * k / 24)) for k in range(25)]
    out = [(-dw, 0), (-X, 0), (-TX - 0.6, -TOP - 0.5), (TX + 0.6, -TOP - 0.5), (X, 0), (dw, 0)] + arc
    m.prism("concrete", out, 0.7, (0, 0, TZ1 + 1.1), rx(90), color="#D8DADC")
    for s in (-1, 1):
        m.collide((TX + 0.6 - dw, TOP + 0.5, 0.7), (s * (TX + 0.6 + dw) / 2, TOP / 2 + 0.25, TZ1 + 1.45))
        w = (X - TX - 0.6) / 8
        for k in range(8):
            y = (TOP + 0.5) * (1 - (k + 0.5) / 8)
            m.collide((w, y, 0.7), (s * (TX + 0.6 + w * (k + 0.5)), y / 2, TZ1 + 1.45))
        for k in range(4):       # the bank's two back corners
            a = 180 - s * (11.25 + 22.5 * k)
            r = ry(a) @ rx(tilt)
            for r0, r1 in ((0.1, 3), (3, 6.5), (6.5, foot)):       # in rings, as wide as the wedge is there
                c = (r0 + r1) / 2
                m.collide((2 * r1 * math.tan(math.radians(11.25)) + 0.05, 1.0, ln * (r1 - r0) / foot + 0.1),
                          np.array([s * TX, TOP * (1 - c / foot), TZ0]) + ry(a) @ np.array([0, 0, c]) - r @ np.array([0, 0.5, 0]), r)
    m.collide((2 * dw, TOP + 0.5 - 4.9, 0.7), (0, (TOP + 0.5 + 4.9) / 2, TZ1 + 1.45))


def build():
    p = Place("lantern_seed_vault", [GARDEN, ld.KIT, STATION])
    m, snow, turn = Mesh(), drift.lie(p, drift.ICE)["color"], drift.lie(p, drift.ICE)["turn"]
    m.merge(drift.lay(Mesh().box("blown_snow", (40, 4, 74), (0, -2, 1), bevel=0, skip="-y", color=snow, solid=True), turn))
    drift.blown(m, [(-20, -36), (20, -36), (20, 38), (-20, 38)], 31, **drift.lie(p, drift.ICE))
    ld.drift(m, [(18, PAD_Z)], 32, 0, **drift.lie(p, drift.ICE))
    ld.disc(m, "blown_snow", 18, 24, -0.012, 4.0, snow, True, (0, 0, PAD_Z), turn)
    ld.pad(m, 17, "1", (0, 0, PAD_Z), 180, solid=False)
    bank(m, drift.heading(p), snow)
    # the vault: concrete barrel, ribbed, very tidy
    v = ld.tunnel(Mesh(), VW, VL, 2.2, 3.4, door_a=False, door_b=True, look="solid", bay=4.25)
    v.box("tile_white", (VW, 0.03, VL), (0, 0.015, 0), bevel=0, skip="-y", color="#C4CDD2")
    v.box("timber_pale", (2.2, 0.03, VL - 0.4), (0, 0.035, 0), bevel=0, skip="-y")
    for s in (-1, 1):
        for k in range(5):
            L.batten(v, (s * 1.6, 5.08, -13.2 + 6.6 * k), 90, 6.2, 0.36, 0.2, 1, "#BFD8FF", 5.8)
        v.tube("steel_dark", [(s * 3.9, 4.0, -VL / 2), (s * 3.9, 4.0, VL / 2)], 0.12, seg=20)       # cold air, from wall to wall
        for z in (-VL / 2 + 0.18, VL / 2 - 0.18):
            v.lathe("steel", [(0.12, -0.02), (0.18, -0.02), (0.18, 0.02), (0.12, 0.02)], (s * 3.9, 4.0, z), rx(90), seg=24)
        for k in range(9):
            z = -16 + 4 * k
            v.lathe("steel", [(0.12, -0.02), (0.13, -0.018), (0.13, 0.018), (0.12, 0.02)], (s * 3.9, 4.0, z), rx(90), seg=20)
            v.rod("steel", (s * 3.9, 4.12, z), (s * 3.9, 4.34, z), 0.01, seg=6)
            v.box("black", (0.05, 0.02, 0.5), (s * 3.808, 3.915, z + 2) if k < 8 else (s * 3.808, 3.915, 14.6), rz(-s * 45), bevel=0)
    m.merge(v, (0, 0, VZ))
    aisles = ("GRAINS", "ROOTS", "LEAVES", "FRUIT", "TREES", "FLOWERS")
    for k in range(6):
        z = 11.2 - 4.4 * k
        for s in (-1, 1):
            for f in (0, 180):
                ld.seed_shelf(p, aisles[k].lower(), (s * 3.05, 0.03, z + (0.24 if f == 0 else -0.24)), f)
            m.box("timber", (0.06, 2.7, 1.0), (s * 1.82, 1.35, z), bevel=0.01)
            ld.sign(m, aisles[k], 0.13, (s * 1.76, 1.75, z), ry(-90 * s), w=0.96)
        p.light((0, 4.3, z - 1.5), "#CFE0FF", 2.4, 8, shadow=k == 1, far=60)
    # the end wall: the first seed tray, in a glass lantern
    e = -17.0
    m.cyl("concrete", 1.5, 0.3, (0, 0.03, e), seg=28, bevel=0.03)
    m.collide((2.4, 0.33, 2.4), (0, 0.16, e))
    m.lathe("timber", [(0.62, 0.3), (0.62, 0.38), (0.56, 0.42), (0.54, 0.95), (0.6, 1.03), (0.64, 1.06), (0.64, 1.12), (0.61, 1.15), (0, 1.15)], (0, 0, e), seg=40, crease=30)
    m.box("steel", (0.42, 0.13, 0.01), (0, 0.72, e + 0.552), rx(1), bevel=0.003, color=ld.BRONZE)
    m.text("black", "TRAY ONE", 0.05, (0, 0.697, e + 0.5585), depth=0.001)
    m.lathe("glass", [(0.55, 1.15), (0.55, 2.2), (0.3, 2.55), (0, 2.6)], (0, 0, e), seg=8)
    for i in range(8):
        d = ry(45 * i) @ np.array([0.55, 0, 0])
        m.rod("steel", d + [0, 1.15, e], d + [0, 2.2, e], 0.02, seg=5, color=ld.BRONZE)
        m.rod("steel", d + [0, 2.2, e], d * 0.1 + [0, 2.6, e], 0.02, seg=5, color=ld.BRONZE)
    g = np.random.default_rng(41)
    L.seedlings(m, 0.56, 0.36, (0, 1.15, e), g, 6, 4, ("#7FA04A", "#8FB04E", "#5E8A3A"), 0.06)
    L.rosette(m, [(-0.19, 1.19, e - 0.06), (0.0, 1.19, e + 0.06), (0.18, 1.19, e - 0.05)], 9, 0.16, g, ld.GREENS, "long", 0.42, 0.5, 1.35)
    m.lathe("steel", [(0.17, 2.1), (0.15, 2.16), (0.05, 2.22), (0, 2.225)], (0, 0, e), seg=28, color=ld.BRONZE, crease=60)
    m.lathe("lamp_warm", [(0, 2.115), (0.1655, 2.115)], (0, 0, e), seg=24, color=0.7)
    m.rod("steel", (0, 2.2, e), (0, 2.6, e), 0.01, seg=8, color=ld.BRONZE)
    m.collide((1.2, 2.6, 1.2), (0, 1.3, e))
    p.light((0, 1.9, e + 0.75), "#FFD9A0", 2.2, 5.5, far=60)
    ld.sign(m, "ONE OF EVERYTHING", 0.3, (0, 3.9, VZ - VL / 2 + 0.209), w=4.6)
    for s in (-1, 1):  # what came up: pressed plants on the wall, and a seat to look at the tray from
        L.specimens(m, (s * 2.9, 2.0, VZ - VL / 2 + 0.201), 0, 4, 2, 0 if s < 0 else 8)
        p.put("lg_bench", (s * 4.1, 0.03, e + 0.9), -90 * s)
    p.point("term_first_tray", "terminal", (0, 0, e + 2.0), 1.6, label="The first tray")
    # the shelter: warm, wooden, always unlocked
    t = ld.tunnel(Mesh(), SW, SL, 2.0, 2.8, look="solid", bay=3.0)
    t.box("timber_pale", (SW, 0.03, SL), (0, 0.015, 0), bevel=0, skip="-y")
    for s in (-1, 1):
        for j in range(8):
            t.box("timber", (0.05, 0.2445, SL - 0.4), (s * (SW / 2 - 0.03), 0.13 + 0.245 * j, 0), bevel=0, color=0.85 + 0.15 * ((j * 3) % 4) / 3)
    m.merge(t, (0, 0, SZ))
    for s, z in ((-1, 18.0), (-1, 20.6), (-1, 23.2), (1, 24.0)):
        p.put("ld_bunk", (s * 3.85, 0.03, z), -90 * s)
    for k, z in enumerate((18.0, 20.6, 23.2)):
        p.point(f"bed_{k + 1}", "bed", (-2.7, 0, z), 1.3, label="Sleep")
    p.put("ld_table", (1.7, 0.03, 19.6), 90)
    ld.stove(p, m, (3.45, 0.03, 17.4), -90, 3.72, False)
    p.put("pr_locker", (4.19, 0.03, 21.6), -90, tint="#C8D4C4")
    L.rug(m, (-0.75, 0.03, 20.6), 90, 3.6, 2.2)
    p.point("term_radio", "terminal", (3.2, 0, 22.3), 1.4, label="Radio")
    for x, w in ((0.0, 0.8),):          # radio table between the locker and the bunk
        m.box("timber_pale", (0.46, 0.035, w), (4.18, 0.76, 22.5), bevel=0.006)
        for a in (-0.35, 0.35):
            for b in (-0.17, 0.17):
                L.stick(m, "timber", (4.18 + b, 0.03, 22.5 + a), (4.18 + b, 0.745, 22.5 + a), 0.05, bevel=0.005)
        m.box("timber", (0.02, 0.08, w - 0.08), (4.0, 0.7, 22.5), bevel=0.003)
        m.collide((0.46, 0.78, w), (4.18, 0.4, 22.5))
    L.hand_radio(m, (4.22, 0.7775, 22.42), -90)
    props.mug(m, (4.05, 0.7775, 22.8), 0, "#B5734C")
    for z in (17.8, 23.0):
        p.light((0, 3.7, z), "#FFC98A", 2.6, 8, shadow=z < 20, far=60)
        m.lathe("steel_dark", [(0.24, 0), (0.21, 0.06), (0.06, 0.17), (0.03, 0.22), (0, 0.225)], (0, 3.92, z), seg=28, crease=60)
        m.lathe("white", [(0, 0.2), (0.05, 0.16), (0.2, 0.055), (0.235, 0.0)], (0, 3.92, z), seg=28, crease=60)
        m.sphere("lamp_warm", 0.06, (0, 3.98, z), seg=16, rings=8, color=0.7)
        m.cyl("black", 0.026, 0.12, (0, 4.025, z), seg=14)
        m.rod("black", (0, 4.13, z), (0, 4.8, z), 0.006, seg=6)
        m.cyl("steel_dark", 0.06, 0.03, (0, 4.76, z), seg=16)
    ld.sign(m, "THE SEEDS ARE COLD. PLEASE SHUT THE DOOR.", 0.14, (0, 3.1, 15.209), w=4.0)
    # porch
    q = ld.tunnel(Mesh(), 4.6, 6, 1.9, 1.5, look="solid")
    q.box("grating", (3, 0.03, 5.8), (0, 0.03, 0), bevel=0)
    m.merge(q, (0, 0, 30.0))
    ld.swing(p, "door_vault", (0, 0.02, 15.288), 0, 2.0)
    ld.swing(p, "door_shelter", (0, 0.02, 27.088), 0, 1.4)
    ld.swing(p, "door_storm", (0, 0.02, 33.15), 0, 1.6)
    p.light((0, 2.9, 30), "#FFE2B8", 1.6, 6, far=50)
    ld.sign(m, "SEED VAULT", 0.5, (0, 5.7, TZ1 + 1.829), w=5.2, sub="SHELTER INSIDE. NEVER LOCKED.")
    # steps up the bank to the beacon: a glass lantern anyone in a whiteout can walk towards
    ld.stair(m, TOP, 13.0, 1.6, (10.4 + 9.2, 0, 14), 90, under="concrete", mat="grating")
    for s in (-1, 1):  # a rail up both sides, for a climb in a whiteout
        z, a, b = 14 + s * 0.74, (19.4, 0.16), (6.75, TOP)
        n = 9
        for i in range(n):
            t = i / (n - 1)
            x, y = a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t
            m.rod("steel_dark", (x, y - 0.1, z), (x, y + 0.97, z), 0.02, seg=10)
        m.beam("timber", (a[0] + 0.12, a[1] + 0.93, z), (b[0] - 0.1, b[1] + 1.055, z), 0.09, 0.055, bevel=0.012)
        m.beam("steel_bright", (a[0], a[1] + 0.5, z), (b[0], b[1] + 0.5, z), 0.012, 0.012, bevel=0)
        up = math.degrees(math.atan2(b[1] - a[1], a[0] - b[0]))
        m.collide((math.hypot(a[0] - b[0], b[1] - a[1]), 0.95, 0.06), ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2 + 0.52, z), rz(-up))
    for x in (-4, 0, 4):
        p.put("lg_rail", (x, TOP - 0.018, TZ1 + 0.6))
    b = np.array([0.0, TOP, 8.0])
    ld.ring_wall(m, 2.6, 8, 1.1, gaps=(2,), look="panel", at=b)
    for i in range(8):
        d = ry(45 * i + 22.5) @ np.array([0, 0, 2.95])
        m.rod("steel", b + d, b + d + [0, 3.0, 0], 0.07, seg=14, color=ld.BRONZE)
    ld.disc(m, "timber", 3.15, 8, 0.0, 0.5, at=b)
    m.lathe("steel", [(2.88, 2.96), (3.08, 2.96), (3.08, 3.06), (2.88, 3.06), (2.88, 2.96)], b, seg=48, color=ld.BRONZE)
    ld.dome(m, 3.0, 2.2, 3.0, ribs=8, rings=2, at=b, solid=False)
    m.lathe("steel_dark", [(0.46, 0), (0.46, 0.05), (0.33, 0.07), (0.3, 0.12), (0.3, 1.12), (0.36, 1.18), (0.44, 1.3), (0.52, 1.44), (0.5, 1.45), (0.3, 1.34), (0, 1.34)], b, seg=32, crease=30)
    for i in range(6):
        m.cyl("steel_satin", 0.016, 0.02, b + ry(60 * i) @ np.array([0.4, 0.055, 0]), seg=6)
    m.box("steel", (0.012, 0.62, 0.34), b + [0.3, 0.62, 0], bevel=0.004, color=ld.BRONZE)          # hatch for the lamp's works
    m.box("steel_dark", (0.02, 0.09, 0.03), b + [0.312, 0.62, 0.12], bevel=0.004)
    for y in (0.42, 0.82):
        m.rod("steel_satin", b + [0.303, y - 0.04, -0.172], b + [0.303, y + 0.04, -0.172], 0.009, seg=8, caps=True)
    for k in range(3):           # brass cage round the glass
        r, y = 0.62 * math.cos(math.radians(35 * (k - 1))), 1.9 + 0.62 * math.sin(math.radians(35 * (k - 1)))
        m.lathe("steel", [(r + 0.018 * math.cos(t), y + 0.018 * math.sin(t)) for t in np.linspace(0, 2 * math.pi, 7)], b, seg=40, color=ld.BRONZE, crease=80)
    for i in range(6):
        t = np.linspace(-0.85, 1.571, 12)
        m.tube("steel", [b + ry(60 * i) @ np.array([0.625 * math.cos(a), 1.9 + 0.625 * math.sin(a), 0]) for a in t], 0.012, 8, color=ld.BRONZE)
    m.sphere("lamp_warm", 0.6, b + [0, 1.9, 0], seg=36, rings=18)
    m.collide((0.8, 2.4, 0.8), b + [0, 1.2, 0])
    p.light(b + [0, 1.9, 0], "#FFC98A", 12.0, 28, far=600)
    for x, y in ((20.4, 0.0), (6.1, TOP - 0.03)):       # the foot and the head of the steps
        p.put("lg_lamp_post", (x, y, 12.6))
        p.light((x - 0.3, y + 2.75, 13.4), "#FFC98A", 3.2, 10, far=90)
    m.box("concrete", (0.7, 1.6, 0.7), (20.4, -0.78, 12.6), bevel=0.03, solid=True)  # the ground falls away here
    p.point("term_beacon", "terminal", b + [1.3, 0, 0], 1.5, label="Beacon")
    for z in range(5):
        for s in (-1, 1):
            m.rod("orange_panel", (s * 2.6, -0.1, 34.3 + 1.0 * z), (s * 2.6, 1.6, 34.3 + 1.0 * z), 0.03, seg=12, caps=True)
            m.collide((0.06, 1.6, 0.06), (s * 2.6, 0.8, 34.3 + 1.0 * z))
    for s in (-1, 1):
        p.put("lg_lamp_post", (s * 3.4, 0, 35.0))
    path_light(p, (0, 0, 35.6), 3.4, 10)
    p.put("ld_mast", (-15, 0, 34), 10)
    p.put("lg_fuel_post", (15.8, 0, PAD_Z), -90)
    p.point("term_fuel", "terminal", (14.7, 0, PAD_Z), 1.8, label="Fuel pump")
    p.own_mesh("building", m)
    ld.stand_in(p, "#E4ECF4", 31, mat="paint_white")
    p.probe((0, 2.7, VZ), (VW + 0.6, 6, VL), "#93A5B8", 0.6)
    p.probe((0, 2.3, SZ), (SW + 0.6, 5.2, SL), "#B89A74", 0.6)
    p.volume("interior_vault", "interior", (0, 2.8, VZ), (VW, 5.8, VL))
    p.volume("interior_shelter", "interior", (0, 2.4, SZ), (SW, 5.0, SL))
    p.volume("interior_porch", "interior", (0, 1.7, 30), (4.6, 3.6, 6))
    p.volume("pad_1", "pad", (0, 15, PAD_Z), (36, 30, 36))
    p.spawn("arrive_1", (0, 0.05, 36.5), 0)
    p.spawn("pad_1", (0, 0.05, PAD_Z), 0)
    p.spawn("npc_keeper", (0.2, 0.05, 13.2), 180)
    p.view("approach", (24, 7, 58), (-1, 3.2, 14), 62)
    p.view("vault", (0.3, 1.75, 13.8), (0, 2.0, -10), 78)
    p.view("shelter", (2.6, 1.85, 26.2), (-2.2, 1.3, 17), 85)
    p.view("tray", (0.9, 1.7, -12.4), (0, 1.8, -18), 70)
    return p
