"""Motor Pool 3: a drive-through garage on the road to Corrin Yards. Type: garage.

Put it on Hale at lat 34.275, lon 15.942, y = 0 set 1.6 m above the ground there, with -Z north and the road running along Z.
Two lanes go straight through. An office deck at y = 4 looks down on the floor.
"""
import math

import numpy as np

from ..kit import drift
from ..kit.mesh import Mesh, rx, ry
from ..kit.place import Place
from ..kit.waymarks import waymarks
from ..kits.ostrell import KIT as OSTRELL, armour, bx, mc, plate, sl
from ..kits.station import KIT as STATION, stairs
from ..stackhouse import dressing as D
from ..ostrell.common import ground, deck, pad, rail, ramp, slab

X, Z, W = 16.0, 20.0, 6.6            # half width, half length, wall height
LANES, LW, LH = (-8.0, 4.0), 4.5, 5.0  # lane middles, half width and height of each opening



def walls(p):
    """What hangs on the long walls between the buttresses: a number for each bay, tools, hoses and the crew's overalls."""
    m = Mesh()
    for s in (-1, 1):
        for i in range(5):
            z = -15.52 + 7.76 * i
            if s > 0 and i in (2, 3):
                continue        # the office deck is in front of these
            r, at = ry(-90 * s), np.array([s * (X - 0.1), 3.9, z])
            bx(m, "belly", (1.9, 1.9, 0.06), at, r, bevel=0.02)
            m.text("orange", f"{'W' if s < 0 else 'E'}{i + 1}", 1.05, at + r @ np.array([0, -0.38, 0.03]), r, depth=0.012)

    def west(w):  # x runs to the north
        D.toolboard(w, 1.5, 1.72, 4.4, 1.05)
        D.hose_reel(w, 7.0, 1.3)
        D.extinguisher(w, 6.2)
        D.gas_pair(w, 9.3)
        D.jerrycans(w, 10.4, 3, "#8A5A34")
        D.first_aid(w, -3.0, 1.55)
        D.pinboard(w, -9.9, 1.6, 1.3, 0.8, ["fuel", "lift", "haul", "crane", "night"])
        D.extinguisher(w, -12.9)
        D.hose_reel(w, -16.6, 1.3)
        D.jerrycans(w, -17.9, 3)
        D.extinguisher(w, 12.9)

    def east(w):  # x runs to the south
        u = D.hooks(w, -7.6, 2.4, y=1.8, n=6)
        for i, c in ((0, "#B5602F"), (1, "#5B6250"), (3, "#B5602F"), (5, "#5B6250")):
            D.coat(w, u[i], c, y=1.8, long=0.98, seed=61 + i)
        D.cap(w, u[2], "#B5602F", 1.8)
        for x in (-8.5, -7.1):
            D.boots(w, x)
        D.extinguisher(w, -5.7)
        D.hose_reel(w, -10.2, 1.3)
        D.toolboard(w, 17.3, 1.7, 2.6, 1.0)
        D.first_aid(w, 12.6, 1.55)
    D.wall(m, -X + 0.09, 0, 90, west)
    D.wall(m, X - 0.09, 0, -90, east)
    p.own_mesh("wall_things", m, far=70, indoors=True)
    for z, k in ((-17.4, "ob_p_shelf"), (-15.2, "ob_p_shelf_parts"), (-13.0, "ob_p_shelf_b")):
        p.put(k, (X - 0.75, 0, z), -90)


def build():
    p = Place("ostrell_motor_pool", [OSTRELL, STATION])
    g = np.random.default_rng(506)
    m = Mesh()
    p.spawn("yard", (-2, 0, -30), 180)
    slab(m, -20, 20, -21, 40, depth=4.0, mat="pad_dry", color=0.9)
    slab(m, -30, 30, -70, -21, depth=4.0, mat="pad_dry", color=0.9)
    ramp(m, -2, 40, 180, 18.0, color=0.75)
    ramp(m, 0, -70, 0, 18.0, color=0.75)
    drift.round_yards(m, [(-30, 30, -70, -21), (-20, 20, -21, 40)], 7, lap=1.2, **drift.lie(p, drift.DUST))
    deck(m, -30, 30, -70, -21, (0, 0, -47), seams=False)
    drift.tongues(m, (-30, 30, -70, -21), 9, 71, **drift.lie(p, drift.DUST))
    pad(p, m, "pad_1", 0, -47, 42, 42, "1")
    kw = dict(course=1.7, wide=(1.8, 4.6), thick=(0.05, 0.18), solid=0.5)
    # long walls
    for s in (-1, 1):
        o, n, k = s * (X + 1.3), s * (X + 0.3), s * Z
        armour(m, [(o, -2, k), (o, -2, -k), (n, W, -k), (n, W, k)], g, **kw)
        armour(m, [(s * X, 0, -k), (s * X, 0, k), (s * X, W, k), (s * X, W, -k)], g, 2.2, (2.4, 5), (0.02, 0.07), (0.7, 1.0), "sage", 0, solid=0.3)
        for i in range(6):
            z = -Z + 0.6 + 7.76 * i
            plate(m, "mid", [(0, 0), (0.8, 0), (0.5, 1.4), (0.5, 4.4), (2.6, W), (0, W)], 0.6, (s * X, 0, z + 0.3 * s), ry(180) if s > 0 else np.eye(3))
            m.collide((0.8, W, 0.6), (s * (X - 0.4), W / 2, z))
            for h in (4.9, 5.4, 5.9):  # the bracket under the roof, in steps
                w = 0.5 + 2.1 * (h - 4.4) / (W - 4.4)
                m.collide((w, 0.5, 0.6), (s * (X - w / 2), h + 0.25, z))
    # ends with two lanes each
    for e in (-1, 1):
        r = ry(180) if e < 0 else np.eye(3)
        F = lambda x0, x1, y0, y1: [r @ np.array([a, b, Z + 0.35]) for a, b in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]
        ls = sorted(e * x for x in LANES)
        edges = [-X - 0.8, ls[0] - LW, ls[0] + LW, ls[1] - LW, ls[1] + LW, X + 0.8]
        for i in (0, 2, 4):
            armour(m, F(edges[i], edges[i + 1], -2, LH), g, **kw)
        armour(m, F(edges[0], edges[5], LH, W), g, **kw)
        back = lambda x0, x1, y0, y1: [q - r @ np.array([0, 0, 0.75]) for q in (F(x0, x1, y0, y1)[i] for i in (1, 0, 3, 2))]
        for a, b, y0, y1 in ((edges[0], edges[1], 0, LH), (edges[2], edges[3], 0, LH), (edges[4], edges[5], 0, LH), (edges[0], edges[5], LH, W)):
            armour(m, back(a, b, y0, y1), g, 2.2, (2.4, 5), (0.02, 0.07), (0.7, 1.0), "sage", 0, solid=0.3)
        bx(m, "mid", (2 * X + 1.7, 0.2, 0.86), r @ np.array([0, W + 0.02, Z + 0.01]), r, bevel=0.03)  # coping over the double wall
        for s in (-1, 1):  # corner posts
            m.beam(mc("mid")[0], (s * (X + 1.05), -2, e * (Z + 0.05)), (s * (X + 0.15), W + 0.1, e * (Z + 0.05)), 0.9, 0.9, color=mc("mid")[1])
            m.collide((1.5, W + 2, 0.9), (s * (X + 0.6), W / 2 - 1, e * (Z + 0.05)))
        for x in ls:
            for s in (-1, 1):
                bx(m, "yellow", (0.35, LH, 1.25), r @ np.array([x + s * (LW + 0.1), LH / 2, Z + 0.1]), r, bevel=0.04, solid=True)
            bx(m, "yellow", (2 * LW + 0.5, 0.35, 1.0), r @ np.array([x, LH + 0.1, Z + 0.2]), r, bevel=0.04)
        bx(m, "belly", (10.2, 1.35, 0.3), r @ np.array([0, LH + 0.87, Z + 0.465]), r, bevel=0.03)
        m.text("paint_white", "MOTOR POOL 3", 0.85, r @ np.array([0, LH + 0.45, Z + 0.614]), r, depth=0.03, track=0.1)
    for e, side in ((-1, "north"), (1, "south")):
        for i, x in enumerate(LANES):
            d = Mesh()
            for j in range(10):
                bx(d, "grey" if j % 2 else "mid", (2 * LW, 0.47, 0.16), (0, 0.25 + 0.5 * j, 0), bevel=0.03)
            for j in range(9):
                bx(d, "yellow" if j % 2 else "black", (1.0, 0.24, 0.02), (-LW + 0.5 + j, 0.3, e * 0.09), bevel=0)
            bx(d, "belly", (2 * LW + 0.2, LH - 0.04, 0.06), (0, LH / 2 + 0.01, 0), bevel=0)  # the slats overlap: no daylight between them
            d.collide((2 * LW, LH, 0.2), (0, LH / 2, 0))
            p.moving(f"bay_{side}_{i + 1}", "bay", d, (x, 0, e * (Z - 0.3)), (0, LH - 0.1, 0), 4.0, radius=3.0, use_at=(x + (LW + 1.0) * (1 if i == 0 else -1), 0, e * (Z - 2.2)))
    # sawtooth roof: five steep glazed faces to the north, long armoured backs
    n, d = 5, 2 * Z / 5
    for i in range(n):
        z = -Z + d * i
        a, b, top = W, W + 3.4, 0.9
        for k in range(8):
            x = X - 4 * k
            m.box("window_warm" if (i * 3 + k) % 4 else "glass_dark", (3.82, 3.2, 0.08), (x - 2, (a + b) / 2, z + top / 2), rx(np.degrees(np.arctan2(top, b - a))), bevel=0)
            m.beam("steel_dark", (x, a, z), (x, b, z + top), 0.2 if k else 0.6)
            m.beam("steel_dark", (x - 3.9, (a + b) / 2, z + top / 2), (x - 0.1, (a + b) / 2, z + top / 2), 0.13, bevel=0)
        m.beam("steel_dark", (-X, a, z), (-X, b, z + top), 0.6)
        for y, zz in ((a, z), (b, z + top)):
            m.beam(mc("mid")[0], (-X - 0.5, y, zz), (X + 0.5, y, zz), 0.4, color=mc("mid")[1])
        armour(m, [(-X - 0.4, a, z + d), (X + 0.4, a, z + d), (X + 0.4, b, z + top), (-X - 0.4, b, z + top)], g, 1.8, (2, 5), (0.04, 0.14), paint="mid", solid=0.3)
        armour(m, [(X + 0.3, a - 0.1, z + d), (-X - 0.3, a - 0.1, z + d), (-X - 0.3, b - 0.1, z + top), (X + 0.3, b - 0.1, z + top)], g, 4, (4, 8), (0.02, 0.05), paint="mid", studs=0)
        sl(m, "roof", -X, X, a - 0.12, a - 0.02, z + top + 1.6, z + d - 0.4, bevel=0)  # maintenance deck under each back
        for s in (-1, 1):  # gable ends
            tri = [(-s * z, a), (-s * (z + d), a), (-s * (z + top), b)]
            plate(m, "grey", tri, 0.2, (s * (X + 0.2), 0, 0), ry(90 * s))
        for x in (-8, 4):
            bx(m, "steel_dark", (0.46, 0.12, 3.16), (x, a - 0.175, z + 4.2), bevel=0.015)
            m.box("lamp_cool", (0.3, 0.02, 3.0), (x, a - 0.238, z + 4.2), bevel=0)
        for x in LANES:
            p.light((x, W - 0.4, z + 4.2), "#EEF2F4", 5.0, 14, far=140)
        m.beam(mc("mid")[0], (-X, W - 0.35, z + 0.6), (X, W - 0.35, z + 0.6), 0.5, 0.4, color=mc("mid")[1])
    # floor paint
    for x in LANES:
        for s in (-1, 1):
            m.slab("yellow", x + s * LW - 0.08, x + s * LW + 0.08, 0, 0.006, -Z, Z, bevel=0)
        for i in range(7):
            m.slab("paint_white", x - 0.1, x + 0.1, 0, 0.005, -18 + 6 * i, -15 + 6 * i, bevel=0)
    # office deck over the parts store, east side
    ox, oz0, oz1, oy = 9.4, -4.0, 8.0, 4.0
    sl(m, "deck", ox, X, oy - 0.25, oy, oz0, oz1, bevel=0, solid=True)
    for z in (oz0 + 0.2, -0.7, 4.7, oz1 - 0.2):
        bx(m, "yellow", (0.3, oy - 0.25, 0.3), (ox + 0.2, (oy - 0.25) / 2, z), solid=True)
    rail(m, (ox + 0.1, oy, oz0 + 0.1), (ox + 0.1, oy, oz1 - 0.1))
    rail(m, (ox + 1.6, oy, oz0 + 0.1), (X, oy, oz0 + 0.1))
    rail(m, (ox + 0.1, oy, oz1 - 0.1), (X, oy, oz1 - 0.1))
    m.merge(stairs(Mesh(), oy, 6.0, 1.3), (ox + 0.85, 0, oz0 - 6.0), ry(180))
    p.own_mesh("garage", m)
    walls(p)
    p.put("ob_p_console_hire", (15.35, oy, 0), -90)
    p.put("ob_p_chair", (14.05, oy, 0), 90)
    p.put("ob_p_lockers_kit", (12.4, oy, 7.5), 180)
    p.put("ob_p_bunk", (14.9, oy, 5.5), -90)
    p.put("ob_p_jobs", (15.3, oy, -2.55), -90, 0.7)
    p.point("bed_1", "bed", (13.2, oy, 5.0), 1.5, label="Sleep")
    p.point("term_jobs", "terminal", (13.8, oy, -2.6), 1.6, label="Jobs")
    p.point("term_office", "terminal", (13.4, oy, 0.6), 1.5, label="Vehicle hire")
    # parts store under the deck
    p.put("ob_p_counter_parts", (10.6, 0, 2.0), -90, 0.9)
    p.point("term_shop", "terminal", (9.2, 0, 2.0), 1.6, label="Parts")
    for z, k in ((-2.35, "ob_p_shelf_parts"), (0.0, "ob_p_shelf_b"), (2.35, "ob_p_shelf_parts"), (5.4, "ob_p_shelf_parts")):
        p.put(k, (14.9, 0, z), -90)
    p.spawn("npc_parts", (11.8, 0, 2.0), 90)
    # west wall: benches, wheels, generator
    p.put("ob_p_wheels", (-15.0, 0, -13.6), 90)
    p.put("ob_p_wheels", (-15.0, 0, 13.8), 90)
    p.put("pr_workbench_c", (-14.9, 0, -3), 90)
    p.put("pr_workbench_b", (-14.9, 0, 0), 90)
    p.put("ob_p_generator", (-14.7, 0, 6.2), 90)
    p.put("ob_p_repair", (13.0, 0, 14.6), -90, 0.8)
    p.put("ob_p_terminal_repair", (10.4, 0, 12), -90)
    p.point("term_repair", "terminal", (9.4, 0, 12), 1.7, label="Repair")
    # one carrier up on the hoist, one waiting, one stripped outside
    hoist = Mesh()
    sl(hoist, "yellow", -1.5, 1.5, -0.12, 0.02, -3.4, 3.4, bevel=0.03)
    for i in range(12):
        sl(hoist, "black", -1.45, 1.45, 0.02, 0.026, -3.3 + 0.56 * i, -3.1 + 0.56 * i, bevel=0)
    for z in (-3.34, 3.34):  # stops for the wheels
        hoist.box("steel_dark", (2.7, 0.12, 0.1), (0, 0.08, z), bevel=0.02)
    well = Mesh()
    sl(well, "steel_dark", -9.56, -6.44, 0.0, 0.006, 5.54, 12.46, bevel=0)  # the plate lies in a frame let into the floor
    for x in (-1.15, 1.15):
        for z in (-2.6, 2.6):  # four rams that come straight up out of their wells
            hoist.cyl("steel_satin", 0.1, 1.9, (x, -2.0, z), seg=24)
            hoist.cyl("steel_dark", 0.17, 0.05, (x, -0.17, z), seg=24)
            well.lathe("steel", [(0.25, 0.006), (0.25, 0.03), (0.235, 0.04), (0.115, 0.04), (0.115, 0.006)], (x - 8, 0, z + 9), seg=28, color=0.6)
            for k in range(6):
                a = math.pi * k / 3
                well.cyl("steel_satin", 0.016, 0.012, (x - 8 + 0.18 * math.cos(a), 0.04, z + 9 + 0.18 * math.sin(a)), seg=6)
    p.own_mesh("hoist_well", well)
    hoist.collide((3.0, 0.14, 6.8), (0, -0.05, 0))
    p.moving("lift_hoist", "lift", hoist, (-8, 0.02, 9), (0, 1.8, 0), 5.0, radius=2.6, use_at=(-11, 0, 9))
    p.put("ob_p_carrier", (4.0, 0, 10.5), 180)
    p.put("ob_p_carrier", (-25.6, 0, -30), 20, tint="#C9A48C")
    p.put("pr_tool_cart_red", (-11.6, 0, -4.6), 70)
    p.put("pr_tool_cart_yellow", (0.0, 0, 13), 10)
    p.put("pr_drum", (-14.9, 0, 9.4))
    p.put("pr_drum", (-14.9, 0, 10.1))
    # yard
    for s in (-1, 1):
        p.put("ob_ex_flood", (s * 18, 0, -24.6), 180)
        p.light((s * 18, 6.6, -26.6), "#FFE2B4", 5, 28, spot=60, aim=(-s * 0.6, -0.8, -0.9), far=260)
    p.put("ob_p_fuel", (25, 0, -34), -90)
    p.point("term_fuel", "terminal", (23.2, 0, -34), 1.8, label="Fuel")
    for x, z, c in ((15.6, -23.6, "green"), (17.0, -23.8, "orange"), (-13.4, -23.4, "white")):
        p.put(f"pr_crate_{c}", (x, 0, z), 7 * x, tint="#C9CEC4")
    # south apron: what waits its turn at the back doors, and the marked way out over the dust
    p.put("ob_p_carrier", (14.2, 0, 31.5), 158, tint="#A9AE9C")
    for x, yaw in ((-17.6, 4), (-15.1, -6), (11.2, 3), (17.9, -5)):
        p.put("ob_p_barrier", (x, 0, 38.6), yaw)
    p.put("ob_p_wheels", (-17.9, 0, 26.0), 90)
    for x, z, c, a in ((-16.8, 31.0, "orange", 8), (-16.9, 32.6, "green", -5)):
        p.put(f"pr_crate_{c}", (x, 0, z), a, tint="#C9CEC4")
    waymarks(p, "way_south", [(8.6, 43), (11, 58), (20, 74), (27, 84)])
    waymarks(p, "way_south_2", [(-12.6, 43), (-11, 58), (-2, 74), (5, 84)])
    p.volume("garage", "interior", (0, W / 2, 0), (2 * X, W, 2 * Z))
    p.probe((0, W / 2, 0), (2 * X + 0.6, W + 0.4, 2 * Z + 0.6), "#A9ACA8", 0.8)
    ground(p, "#8E8A84", clear=84, amp=8, seed=40)
    p.view("outside", (-46, 18, -60), (0, 3, 2), 54)
    p.view("floor", (-13.2, 1.9, -17), (4, 2.0, 8), 80)
    p.view("office", (10.2, 5.7, 7.2), (13.6, 4.7, -3), 80)
    return p
