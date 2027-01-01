"""The Lost Drum: a garden drum cast off in the blight year, adrift in the Grindstone. Smugglers live in it now.

Origin on the deck in the middle, axis along Z, 6 m overhead. The -Z end is torn away, and ships land inside.
The drum has no air. A patched dome at the +Z end holds the only breathable room.
Along Z: open mouth -44, landing deck -42..-2, barricade 2, dead crops 4..18, camp dome 26.
"""
import math

import numpy as np

from ..kit.mesh import SERIF, Mesh, rx, ry, rz
from ..kit.place import Place
from ..kits import lantern_domes as ld
from ..kits import props_lantern as L
from ..kits.lantern import AXIS, BAY, CREAM, EDGE, GLASS, KIT as GARDEN, PW, R, SOLID, pt, put_bed
from ..kits.station import KIT as STATION

# System frame, metres. The spot in the belt is the world track's to settle.
PLACEMENT = {"body": 0, "at": None, "near": "Grindstone"}
Z0, Z1 = -44.0, 44.0
BAYS = 11
CZ, CR, CN = 29.0, 9.0, 12


def torn(m, z, keep, g):
    """Shell bay with plates and panes missing. `keep` is the share still there."""
    for a in SOLID:
        q = rz(a)
        if g.random() < keep + 0.15:
            m.box("steel_dark", (0.12, PW, BAY), pt(a, R - 0.06) + [0, 0, z], q, bevel=0, skip="-z+z", color=0.8)
        for k in range(2):
            for s in (-1, 1):
                if g.random() < keep:
                    lift = rz(g.normal(0, 5)) if g.random() < 0.2 else np.eye(3)
                    m.box("plate_rust" if g.random() < 0.12 else "wall_panel" if g.random() < 0.4 else "white_panel", (0.12, PW / 2 - 0.05, BAY / 2 - 0.06),
                          pt(a, R + 0.06) + q @ np.array([0, s * PW / 4, 0]) + [0, 0, z - 2 + 4 * k], q @ lift, bevel=0, color=g.uniform(0.45, 0.85))
    for a in GLASS:
        q = rz(a)
        for w in (-2, 0, 2):
            if g.random() < keep + 0.2:
                m.box("white", (0.12, PW, 0.07), pt(a, R - 0.02) + [0, 0, z + w], q @ rx(g.normal(0, 3) if g.random() < 0.3 else 0), bevel=0, color="#A89F88")
        m.box("white", (0.16, 0.1, BAY), pt(a + 6, R - 0.02) + [0, 0, z], rz(a + 6), bevel=0, skip="-z+z", color="#A89F88")
        for w in range(4):
            if g.random() < keep * 0.55:
                m.box("glass", (0.05, PW, 1.95), pt(a, R - 0.04) + [0, 0, z - 3 + 2 * w], q, bevel=0, skip="-z+z-y+y")
    for c in range(0, 360, 60):
        m.box("steel", (0.4, 0.3, BAY), pt(c, R) + [0, 0, z], rz(c), bevel=0, color=0.7)


def build():
    p = Place("lantern_lost_drum", [GARDEN, ld.KIT, STATION])
    g = np.random.default_rng(205)
    m = Mesh()
    for i in range(BAYS):
        z = Z0 + BAY * (i + 0.5)
        torn(m, z, min(0.95, 0.12 + 0.13 * i), g)
        if i:
            p.put("lg_hoop", (0, AXIS, 0) + np.array([0, 0, z - BAY / 2]), tint="#A89F88")
    shell = Mesh().merge(m, (0, AXIS, 0))
    p.own_mesh("shell", shell, solid=False)
    for k in range(12):      # solid skin from the third bay on; the mouth only has its ribs
        p.collide((0.5, 2 * R * math.sin(math.radians(15)) + 0.2, Z1 - Z0 - 16), np.array([0, AXIS, 8]) + pt(30 * k, R + 0.02), rz(30 * k))
    p.put("lg_cap", (0, AXIS, Z1), 180, tint="#B5AEA0")
    d = Mesh()
    w = 2 * EDGE - 0.1
    d.box("steel_dark", (w, 0.3, Z1 - Z0 - 2), (0, -0.15, 1), bevel=0, skip="-z+z")
    for i in range(10):      # bare plates where ships land
        for j in range(4):
            x, z = -14 + 4 * i * 0.775, -37 + 10 * j
            d.box("wall_panel_dark", (3.0, 0.04, 9.9), (x, 0.0, z), bevel=0.006, color=g.uniform(0.4, 0.75))
    d.box("clay", (w - 0.04, 0.05, 39.98), (0, 0.0, 23.5), bevel=0, skip="-y", color="#4F4A42")
    d.box("flagstone", (3.4, 0.03, 16), (0, 0.03, 11), bevel=0, skip="-y", color=0.8)
    for z in range(-42, 44, 6):
        d.box("steel", (w - 1.2, 0.6, 0.2), (0, -0.6, z), bevel=0, color=0.6)
    for i in range(26):      # ragged lip of the deck
        x = -15 + 30 * i / 25
        ln = g.uniform(0.4, 3.4)
        d.box("steel_dark", (g.uniform(0.5, 1.5), 0.08, ln), (x, -0.1 - 0.1 * ln, Z0 + 2.12 - ln / 2), rx(g.uniform(4, 20)) @ rz(g.uniform(-8, 8)), bevel=0)
    p.collide((2 * EDGE + 0.4, 0.4, Z1 - Z0 - 2), (0, -0.2, 1))
    line = lambda x0, x1, a, b: d.slab("yellow", x0, x1, 0.02, 0.026, a, b, bevel=0, color=0.7)
    for s in (-1, 1):
        line(*sorted((13 * s, 13.25 * s)), -41, -2)
        for i in range(10):
            d.box("lamp_amber" if (i * 7 + s) % 5 else "lamp_red", (0.14, 0.1, 0.14), (14.2 * s, 0.07, -40 + 4.2 * i), bevel=0.02, color=0.6)
            p.put("lg_rail", (15.0 * s, 0, -40 + 4 * i), 90, tint="#8E867A")
        for i in range(10):
            p.put("lg_rail", (15.0 * s, 0, 0 + 4 * i), 90, tint="#8E867A")
    p.put("lg_rail", (-13, 0, Z0 + 2.5), 0)
    p.put("lg_rail", (13, 0, Z0 + 2.5), 0)
    for s in (-1, 1):
        p.collide((4.4, 1.1, 0.3), (13.2 * s, 0.55, Z0 + 2.5))
        p.collide((0.3, 1.1, 85.8), (15.0 * s, 0.55, 1.4))
    for i in range(6):       # kerb across the mouth: high enough to stop feet, low enough for hulls
        d.box("plate_rust", (3.8, 0.5, 0.3), (-9.2 + 3.7 * i, 0.25, Z0 + 2.5), ry(g.normal(0, 2)), bevel=0.03, solid=True)
    # barricade of crates and donor plate, with a gate
    for x, y, c in ((-13.4, 0, "orange"), (-12.1, 0, "white"), (-10.7, 0, "green"), (-9.4, 0, "teal"), (-8.0, 0, "orange"), (-12.8, 1.25, "teal"), (-10.0, 1.25, "orange"),
                    (-6.7, 0, "white"), (6.6, 0, "green"), (7.9, 0, "orange"), (9.3, 0, "orange"), (10.6, 0, "white"), (12.0, 0, "teal"), (13.3, 0, "green"),
                    (7.3, 1.25, "white"), (12.6, 1.25, "orange"), (9.9, 1.25, "green")):
        p.put(f"pr_crate_{c}", (x, y, 2.0 + 0.3 * math.sin(x * 3)), 9 * math.sin(x * 5), tint="#B5AEA4")
    for s in (-1, 1):
        d.box("plate_rust", (3.6, 2.8, 0.06), (s * 4.2, 1.4, 2.2), rz(2.5 * s), bevel=0.01).collide((3.6, 2.8, 0.3), (s * 4.2, 1.4, 2.26), rz(2.5 * s))
        for e in (-1.6, -0.55, 0.55, 1.6):       # hull plate: ribs with rivets behind, two props to the deck
            c = np.array([s * 4.2, 1.4, 2.2]) + rz(2.5 * s) @ np.array([e, 0, 0.07])
            d.box("steel_dark", (0.09, 2.7, 0.09), c, rz(2.5 * s), bevel=0.008)
            for y in range(7):
                d.sphere("steel_dark", 0.018, np.array([s * 4.2, 1.4, 2.168]) + rz(2.5 * s) @ np.array([e, -1.26 + 0.42 * y, 0]), seg=8, rings=4, squash=0.6)
        for e in (-1.6, 0.55):
            c = np.array([s * 4.2, 1.4, 2.2]) + rz(2.5 * s) @ np.array([e, 0.7, 0.1])
            d.beam("steel_dark", c, c * [1, 0, 1] + [0, 0.03, 1.1], 0.07)
            d.box("steel_dark", (0.24, 0.03, 0.3), c * [1, 0, 1] + [0, 0.035, 1.1], bevel=0.004)
            p.collide((0.1, 1.5, 0.9), c * [1, 0, 1] + [0, 0.75, 0.55])
        d.box("steel_dark", (0.2, 4.4, 0.2), (s * 2.3, 2.2, 2.2), bevel=0.02, solid=True)
    d.box("steel_dark", (5.0, 0.24, 0.24), (0, 4.4, 2.2), bevel=0.02)
    d.box("plate_rust", (3.8, 0.9, 0.08), (0, 3.85, 2.05), rz(-1.5), bevel=0.02)
    d.text("paint_white", "NOT DEAD, RESTING", 0.3, (0, 3.72, 2.0085), ry(180) @ rz(1.5), track=0.05)
    d.box("yellow", (3.4, 1.5, 0.05), (9.6, 4.4, 2.6), ry(180) @ rz(7), bevel=0.02, color=0.8)
    d.text("black", "BLIGHT", 0.55, (9.6, 4.4, 2.573), ry(180) @ rz(7), depth=0.006)
    d.text("black", "DO NOT OPEN. YEAR 205", 0.2, (9.65, 4.0, 2.573), ry(180) @ rz(7), depth=0.006)
    for x in (8.4, 10.8):
        d.rod("steel", (x, 0.005, 2.665), (x, 5.05, 2.665), 0.045, seg=14, caps=True)
        d.box("steel_dark", (0.2, 0.05, 0.2), (x, 0.03, 2.665), bevel=0.003)
        p.collide((0.09, 5, 0.09), (x, 2.5, 2.665))
    # the dead garden
    for k, z in enumerate((5.6, 8.6, 11.6, 14.6)):
        for s in (-1, 1):
            if (k, s) == (2, 1):
                continue
            p.put("ld_dead_bed", (6.2 * s, 0, z), 180 * (k % 2) + 4 * math.sin(k * 3 + s))
    for x, z, y in ((-11.6, 7, 0), (11.8, 10, 80), (-11.2, 15.5, 200), (6.4, 11.8, 130)):
        p.put("ld_dead_tree", (x, 0, z), y, 1.2)
    # one living thing: a tomato plant somebody waters, by the camp door
    put_bed(p, "tomato", (6.0, 0, 18.3), 0, (0.5, 0.8, 0.9))
    p.light((6.0, 2.8, 18.3), "#FFF0D2", 3.0, 6, far=80)
    L.batten(d, (6.0, 2.56, 18.3), 0, 1.7, 0.16)
    d.rod("steel", (4.1, 2.72, 18.3), (7.9, 2.72, 18.3), 0.025, seg=10, caps=True)
    for x in (4.15, 7.85):
        d.rod("steel", (x, 0, 18.3), (x, 2.74, 18.3), 0.03, seg=12, caps=True)
        d.box("steel_dark", (0.2, 0.02, 0.2), (x, 0.03, 18.3), bevel=0.003)
        p.collide((0.1, 2.7, 0.1), (x, 1.35, 18.3))
    for x, z in ((-3.2, 9.9), (3.2, 13.0)):     # work lamps along the path
        d.rod("steel", (x, 0, z), (x, 3.01, z), 0.04, seg=14, caps=True)
        d.box("steel_dark", (0.36, 0.03, 0.24), (x, 3.02, z), bevel=0.005)
        d.box("steel_dark", (0.26, 0.02, 0.26), (x, 0.035, z), bevel=0.003)
        for e in (-1, 1):
            L.floodlight(d, (x + e * 0.02, 3.2, z + e * 0.1), 0 if e > 0 else 180, 0.44, 0.24, tilt=rx(24))
        p.collide((0.3, 3, 0.3), (x, 1.5, z))
        p.light((x, 3.3, z), "#FFC98A", 5.0, 12, far=120)
    # camp dome: walls of plate, half its panes replaced
    ld.ring_wall(d, CR, CN, 3.0, doors=(6,), look="panel", at=(0, 0, CZ))
    ld.dome(d, CR + 0.1, 5.5, 3.2, top=False, at=(0, 0, CZ))
    f = lambda u: ((CR + 0.12) * math.cos(u * math.pi / 2), 3.2 + 5.5 * math.sin(u * math.pi / 2))
    for i in range(12):
        for j in range(4):
            if g.random() < 0.5:
                a0, b0, a1, b1 = *f(j / 5), *f((j + 1) / 5)
                q = ry(30 * i + 15)
                tilt = math.degrees(math.atan2(a0 - a1, b1 - b0))
                d.box(("plate_rust", "wall_panel_dark", "orange_panel", "green")[g.integers(4)], ((a0 + a1) * math.tan(math.radians(14)), math.hypot(a1 - a0, b1 - b0), 0.05),
                      np.array([0, (b0 + b1) / 2, CZ]) + q @ np.array([0, 0, (a0 + a1) / 2]), q @ rx(-tilt), bevel=0, color=0.8)
    ld.disc(d, "timber", CR, CN, 0.05, 0.05, 0.75, False, (0, 0, CZ))
    k = ld.tunnel(Mesh(), 3.6, 4.0, 1.76, 1.4, look="solid")
    k.box("grating", (3.4, 0.02, 3.8), (0, 0.046, 0), bevel=0)
    zl = CZ - CR - 0.24
    d.merge(k, (0, 0, zl - 2.0))
    ld.swing(p, "door_camp_outer", (0, 0.055, zl - 4.13), 180, 1.6)
    ld.ring_door(p, "door_camp_inner", CR, CN, 6, 0.055, at=(0, 0, CZ), inside=True)
    at = lambda a, r, y=0.0: np.array([0, y, CZ]) + ry(a) @ np.array([0, 0, r])
    for j, a in enumerate((45, 75, 105)):
        ld.round_bunk(p, d, at(a, CR - 1.0, 0.05), a + 180, tint="#B0A490")
        p.point(f"bed_{j + 1}", "bed", at(a, CR - 2.1), 1.3, label="Sleep")
    p.put("ld_table", at(0, 0.6, 0.05), 20, tint="#C0B4A0")
    p.put("ld_still", at(-60, CR - 1.6, 0.05), 100)
    ld.stove(p, d, at(-105, CR - 1.3, 0.05), 80, 6.0)
    p.put("pr_workbench", at(-20, CR - 1.0, 0.05), 160)
    p.point("term_fence", "terminal", at(-20, CR - 2.2), 1.6, label="Buys anything")
    p.put("pr_terminal", at(14, CR - 0.9, 0.05), 194)
    p.point("term_quiet_jobs", "terminal", at(14, CR - 1.9), 1.4, label="Quiet work")
    for a, c in ((150, "orange"), (138, "teal"), (-140, "white")):
        p.put(f"pr_crate_{c}", at(a, CR - 1.4, 0.05), a, 0.8)
    cat = [at(30 + 60 * i, CR - 0.05, 2.94) for i in range(7)]
    for q in cat[:-1]:
        d.box("steel_dark", (0.05, 0.05, 0.12), q, bevel=0.004)
    from ..kit.mesh import catenary
    for a, b in zip(cat, cat[1:]):
        c = catenary(a, b, 0.3, 14)
        d.tube("black", c, 0.008, seg=6, caps=False)
        for q in c[1:-1:2]:
            d.cyl("black", 0.016, 0.035, q - [0, 0.04, 0], seg=10)
            d.sphere("lamp_warm", 0.032, q - [0, 0.065, 0], seg=12, rings=8, color=0.6)
    p.light((0, 3.6, CZ + 1), "#FFB870", 4.5, 12, shadow=True, far=90)
    # deck lamps and a fuel bladder
    for x, z in ((-12.8, -4), (12.8, -20), (-12.8, -34)):
        d.rod("steel", (x, 0, z), (x, 5.33, z), 0.06, seg=16, caps=True)
        d.box("steel_dark", (0.36, 0.05, 0.5), (x, 5.345, z), bevel=0.006)
        d.box("steel_dark", (0.4, 0.03, 0.4), (x, 0.035, z), bevel=0.004)
        for e in range(4):
            d.cyl("steel_satin", 0.018, 0.02, np.array([x, 0.05, z]) + ry(90 * e + 45) @ np.array([0.21, 0, 0]), seg=6)
        L.floodlight(d, (x, 5.56, z), -90 * np.sign(x), 0.7, 0.34, tilt=rx(30))
        p.collide((0.3, 5.5, 0.3), (x, 2.75, z))
        p.light((x * 0.96, 5.4, z), "#FFC98A", 16.0, 26, spot=65, aim=(-np.sign(x), -0.8, 0), shadow=z == -20, far=300)
    p.put("ld_tank", (-13.0, 0, -12), 90, tint="#A89C8A")
    p.point("term_fuel", "terminal", (-11.2, 0, -12), 1.7, label="Fuel, not water")
    for i in range(3):
        p.put("pr_drum", (13.2, 0, -8 - 0.7 * i), 30 * i)
    p.own_mesh("camp", d)
    p.probe((0, 4, CZ), (18.4, 8.4, 18.4), "#A58A66", 0.6)
    p.probe((0, AXIS, 1), (33, 33, 86), "#77766E", 0.45)
    p.volume("gravity_drum", "gravity", (0, AXIS, 0), (2 * R, 2 * R, Z1 - Z0), (0, -9.81, 0))
    p.volume("interior_camp", "interior", (0, 4, CZ), (2 * CR, 8.6, 2 * CR))
    p.volume("interior_airlock", "interior", (0, 1.6, zl - 2), (3.6, 3.2, 4))
    p.volume("pad_1", "pad", (0, 10, -22), (28, 20, 40))
    p.spawn("arrive_1", (0, 0.05, -0.5), 180)
    p.spawn("pad_1", (0, 0.05, -22), 0)
    p.spawn("npc_fence", at(-20, CR - 2.0, 0.05), 160)
    p.view("outside", (-46, 24, -84), (0, 4, -6), 58)
    p.view("deck", (9.5, 2.2, -34), (-1.5, 4.5, 2), 78)
    p.view("dead", (1.0, 1.75, 3.6), (-3.5, 1.6, 16), 80)
    p.view("camp", (-1.4, 1.8, CZ - 7.4), (1.5, 1.4, CZ + 3), 90)
    return p
