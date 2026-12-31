"""The Seed Vault: one of everything that ever grew, kept cold under a snow bank on Sill. Also a storm shelter.

Origin in the middle of the vault, ground at y=0. The only door is at +Z. Nothing is dug: the bank is heaped up.
Along Z: door 33, porch 27..33, shelter 15..27, vault -19..15.
"""
import math

import numpy as np

from ..kit.mesh import Mesh, rx, ry, rz
from ..kit.place import Place
from ..kits import lantern_domes as ld
from ..kits.lantern import KIT as GARDEN
from ..kits.lantern_domes import CREAM
from ..kits.station import KIT as STATION

# Sill, ice plain. Ground varies 1.5 m over 50 m.
PLACEMENT = {"body": 3, "lat": 16.457, "lon": -157.074, "elevation": 134.5, "heading": 0.0}
VW, VL, VZ = 10.0, 34.0, -2.0
SW, SL, SZ = 9.0, 12.0, 21.0
TOP, TX, TZ0, TZ1 = 7.4, 6.5, -21.0, 25.0         # flat top of the bank
PAD_Z = 56.0
SNOW = "#F2F6FA"


def bank(m):
    """Snow heaped over the vault, 13 m wide at the top and about 38 m at the foot."""
    g = np.random.default_rng(40)
    ph = g.random(8) * 6.28
    foot = 12.5

    def h(x, z):
        d = math.hypot(max(abs(x) - TX, 0), max(TZ0 - z, z - TZ1, 0)) / foot
        s = 1 - min(d, 1)
        return TOP * s + 0.5 * math.sin(math.pi * min(d, 1)) * (math.sin(x * 0.5 + ph[0]) * math.sin(z * 0.37 + ph[1]) + 0.4 * math.sin(z * 0.9 + x * 0.6 + ph[2])) - 0.1

    def quad(x0, x1, z0, z1, nx, nz):
        fn = lambda u, v: (x0 + (x1 - x0) * u, h(x0 + (x1 - x0) * u, z0 + (z1 - z0) * v), z0 + (z1 - z0) * v)
        k = Mesh()
        k.sheet("paint_white", fn, nx, nz, color=SNOW, both=False)
        for ps in k.parts.values():
            for _, n, *_r in ps:
                n[n[:, 1] < 0] *= -1
        m.merge(k)

    X, Z0 = TX + foot, TZ0 - foot
    quad(-X, X, Z0, TZ1 + 1.2, 46, 66)
    # solid slopes
    ln, tilt = math.hypot(TOP, foot), math.degrees(math.atan2(TOP, foot))
    zc, zl = (TZ0 + TZ1 + 1) / 2, TZ1 + 1 - TZ0
    for s in (-1, 1):
        q = rz(-s * tilt)
        m.collide((ln, 1.0, zl), np.array([s * (TX + foot / 2), TOP / 2, zc]) - q @ np.array([0, 0.5, 0]), q)
    q = rx(-tilt)
    m.collide((2 * TX + 8, 1.0, ln), np.array([0, TOP / 2, TZ0 - foot / 2]) - q @ np.array([0, 0.5, 0]), q)
    m.collide((2 * TX, 1.0, zl), (0, TOP - 0.5, zc))
    # concrete face round the door
    out = [(-X, 0), (X, 0), (TX + 0.6, -TOP - 0.5), (-TX - 0.6, -TOP - 0.5)]
    dw = 2.6
    out = [(-dw, 0), (-X, 0), (-TX - 0.6, -TOP - 0.5), (TX + 0.6, -TOP - 0.5), (X, 0), (dw, 0), (dw, -3.7), (-dw, -3.7)]
    m.prism("concrete", out, 0.7, (0, 0, TZ1 + 1.1), rx(90), color="#D8DADC")
    for s in (-1, 1):
        m.collide((X - dw, 3.0, 0.7), (s * (X + dw) / 2, 1.5, TZ1 + 1.5))
        m.collide((TX - dw + 1, TOP, 0.7), (s * (TX + dw + 1) / 2, TOP / 2, TZ1 + 1.5))
    m.collide((2 * dw, TOP - 3.7, 0.7), (0, (TOP + 3.7) / 2, TZ1 + 1.5))


def build():
    p = Place("lantern_seed_vault", [GARDEN, ld.KIT, STATION])
    m = Mesh()
    m.box("paint_white", (40, 4, 74), (0, -2, 1), bevel=0, skip="-y", color=SNOW, solid=True)
    ld.disc(m, "paint_white", 18, 24, 0.0, 4.0, SNOW, True, (0, 0, PAD_Z))
    ld.pad(m, 17, "1", (0, 0, PAD_Z), 180, solid=False)
    bank(m)
    # the vault: concrete barrel, ribbed, very tidy
    v = ld.tunnel(Mesh(), VW, VL, 2.2, 3.4, door_a=False, door_b=True, look="solid", bay=4.25)
    v.box("tile_white", (VW, 0.03, VL), (0, 0.015, 0), bevel=0, skip="-y", color="#C4CDD2")
    v.box("timber_pale", (2.2, 0.03, VL - 0.4), (0, 0.035, 0), bevel=0, skip="-y")
    for s in (-1, 1):
        v.box("lamp_cool", (0.09, 0.05, VL - 1), (s * 1.6, 5.1, 0), bevel=0, color="#BFD8FF")
        v.tube("steel_dark", [(s * 3.9, 4.0, -VL / 2 + 0.3), (s * 3.9, 4.0, VL / 2 - 0.3)], 0.12, seg=8)
    m.merge(v, (0, 0, VZ))
    aisles = ("GRAINS", "ROOTS", "LEAVES", "FRUIT", "TREES", "FLOWERS")
    for k in range(6):
        z = 11.2 - 4.4 * k
        for s in (-1, 1):
            for f in (0, 180):
                p.put("ld_seed_shelf", (s * 3.05, 0.03, z + (0.24 if f == 0 else -0.24)), f)
            m.box("timber", (0.06, 2.7, 1.0), (s * 1.82, 1.35, z), bevel=0.01)
            ld.sign(m, aisles[k], 0.13, (s * 1.76, 1.75, z), ry(-90 * s), w=0.96)
        p.light((0, 4.3, z - 1.5), "#CFE0FF", 2.4, 8, shadow=k == 1, far=60)
    # the end wall: the first seed tray, in a glass lantern
    e = -17.0
    m.cyl("concrete", 1.5, 0.3, (0, 0.03, e), seg=28, bevel=0.03)
    m.collide((2.4, 0.33, 2.4), (0, 0.16, e))
    m.cyl("timber", 0.6, 0.85, (0, 0.3, e), seg=20, bevel=0.03)
    m.lathe("glass", [(0.55, 1.15), (0.55, 2.2), (0.3, 2.55), (0, 2.6)], (0, 0, e), seg=8)
    for i in range(8):
        d = ry(45 * i) @ np.array([0.55, 0, 0])
        m.rod("steel", d + [0, 1.15, e], d + [0, 2.2, e], 0.02, seg=5, color=ld.BRONZE)
        m.rod("steel", d + [0, 2.2, e], d * 0.1 + [0, 2.6, e], 0.02, seg=5, color=ld.BRONZE)
    g = np.random.default_rng(41)
    m.box("black", (0.5, 0.08, 0.34), (0, 1.2, e), bevel=0.01)
    for a in range(5):
        for b in range(3):
            ld.leaves(m, np.tile([-0.18 + 0.09 * a, 1.24, e - 0.1 + 0.1 * b], (7, 1)), (0, 1, 0), 0.17, g, ld.GREENS, 0.5, 0.1, 0.6)
    m.box("lamp_warm", (0.5, 0.04, 0.3), (0, 2.12, e), bevel=0, color=0.8)
    m.collide((1.2, 2.6, 1.2), (0, 1.3, e))
    p.light((0, 1.9, e + 0.75), "#FFD9A0", 2.2, 5.5, far=60)
    ld.sign(m, "ONE OF EVERYTHING", 0.3, (0, 3.9, VZ - VL / 2 + 0.3), w=4.6)
    p.point("term_first_tray", "terminal", (0, 0, e + 2.0), 1.6, label="The first tray")
    # the shelter: warm, wooden, always unlocked
    t = ld.tunnel(Mesh(), SW, SL, 2.0, 2.8, look="solid", bay=3.0)
    t.box("timber_pale", (SW, 0.03, SL), (0, 0.015, 0), bevel=0, skip="-y")
    for s in (-1, 1):
        for j in range(8):
            t.box("timber", (0.05, 0.235, SL - 0.4), (s * (SW / 2 - 0.03), 0.13 + 0.245 * j, 0), bevel=0, color=0.85 + 0.15 * ((j * 3) % 4) / 3)
    m.merge(t, (0, 0, SZ))
    for s, z in ((-1, 18.0), (-1, 20.6), (-1, 23.2), (1, 24.0)):
        p.put("ld_bunk", (s * 3.85, 0.03, z), -90 * s)
    for k, z in enumerate((18.0, 20.6, 23.2)):
        p.point(f"bed_{k + 1}", "bed", (-2.7, 0, z), 1.3, label="Sleep")
    p.put("ld_table", (1.7, 0.03, 19.6), 90)
    p.put("ld_stove", (3.7, 0.03, 17.4), -90)
    p.put("pr_locker", (3.95, 0.03, 21.6), -90, tint="#C8D4C4")
    m.box("cloth", (2.6, 0.02, 3.6), (-0.9, 0.045, 20.6), bevel=0, color="#A8634A")
    p.point("term_radio", "terminal", (3.2, 0, 22.3), 1.4, label="Radio")
    m.box("steel_dark", (0.36, 0.4, 0.7), (4.1, 2.25, 21.6), bevel=0.02)
    m.box("screen_lit", (0.02, 0.2, 0.36), (3.91, 2.28, 21.6), bevel=0, color=0.6)
    for z in (17.8, 23.0):
        p.light((0, 3.7, z), "#FFC98A", 2.6, 8, shadow=z < 20, far=60)
        m.sphere("lamp_warm", 0.1, (0, 4.0, z), seg=8, rings=5)
        m.rod("black", (0, 4.1, z), (0, 4.7, z), 0.01, seg=4)
    ld.sign(m, "THE SEEDS ARE COLD. PLEASE SHUT THE DOOR.", 0.14, (0, 3.1, 15.28), w=4.0)
    # porch
    q = ld.tunnel(Mesh(), 4.6, 6, 1.9, 1.5, look="solid")
    q.box("grating", (3, 0.03, 5.8), (0, 0.03, 0), bevel=0)
    m.merge(q, (0, 0, 30.0))
    ld.swing(p, "door_vault", (0, 0.02, 15.25), 0, 2.0)
    ld.swing(p, "door_shelter", (0, 0.02, 27.12), 0, 1.4)
    ld.swing(p, "door_storm", (0, 0.02, 33.12), 0, 1.6)
    p.light((0, 2.9, 30), "#FFE2B8", 1.6, 6, far=50)
    ld.sign(m, "SEED VAULT", 0.5, (0, 5.7, TZ1 + 1.88), w=5.2, sub="SHELTER INSIDE. NEVER LOCKED.")
    # steps up the bank to the beacon: a glass lantern anyone in a whiteout can walk towards
    ld.stair(m, TOP, 13.0, 1.6, (10.4 + 9.2, 0, 14), 90, under="concrete", mat="grating")
    for x in (-6, -2, 2, 6):
        p.put("lg_rail", (x, TOP, TZ1 + 0.6))
    b = np.array([0.0, TOP, 8.0])
    ld.ring_wall(m, 2.6, 8, 1.1, gaps=(2,), look="panel", at=b)
    for i in range(8):
        d = ry(45 * i + 22.5) @ np.array([0, 0, 2.95])
        m.rod("steel", b + d, b + d + [0, 3.0, 0], 0.07, seg=6, color=ld.BRONZE)
    ld.dome(m, 3.0, 2.2, 3.0, ribs=8, rings=2, at=b, solid=False)
    m.cyl("steel_dark", 0.3, 1.2, b, seg=12)
    m.sphere("lamp_warm", 0.6, b + [0, 1.9, 0], seg=18, rings=10)
    m.collide((0.8, 2.4, 0.8), b + [0, 1.2, 0])
    p.light(b + [0, 1.9, 0], "#FFC98A", 6.0, 24, far=600)
    p.point("term_beacon", "terminal", b + [1.3, 0, 0], 1.5, label="Beacon")
    for z in range(5):
        for s in (-1, 1):
            m.rod("orange_panel", (s * 2.6, 0, 34.3 + 1.0 * z), (s * 2.6, 1.6, 34.3 + 1.0 * z), 0.03, seg=6)
    for s in (-1, 1):
        p.put("lg_lamp_post", (s * 3.4, 0, 35.0))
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
