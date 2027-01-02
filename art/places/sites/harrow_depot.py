"""Harrow depot: one long warehouse with a loading dock, crate racks, a gantry crane and two small pads."""
import numpy as np

from ..kit.mesh import rx, rz
from ..kit.place import Place
from ..kits.harrow import KIT, Mesh, OLD, YEL, arrive, caged_lamp, ground, landing, mast_light, name_board, rail, rocks, rooms, scatter, valve
from ..kits.station import KIT as STATION, truss

F, W, D, H = 1.2, 64.0, 32.0, 10.0  # dock height, hall width (x), depth (z), eaves
Z0, Z1 = -D / 2 - 6, D / 2 - 6  # north and south walls
DOCKS = (-20.0, -4.0, 12.0, 28.0)  # midway between two of the frames, which stand every 8 m
WARM = "#FFC98A"


def hall(p):
    m = Mesh()
    m.slab("concrete", -W / 2, W / 2, 0, F, Z0, Z1 + 5, bevel=0, color=0.55, solid=True)
    m.box("yellow", (W, 0.35, 0.1), (0, F - 0.18, Z1 + 5.03), bevel=0, color=YEL)
    for i in range(32):
        m.box("black", (0.5, 0.36, 0.02), (-31 + 2 * i, F - 0.18, Z1 + 5.09), rz(0), bevel=0)

    def side(x0, x1, z, holes=()):  # wall along X with door holes (centre, width, height)
        at = x0
        for c, w, h in [*holes, (x1, 0, H)]:
            a, b = at, c - w / 2
            if b > a:
                n = max(1, round((b - a) / 1.0))
                m.slab("steel_dark", a, b, F, F + H, z - 0.1, z + 0.1, bevel=0, solid=True)
                for i in range(n):
                    x = a + (b - a) * (i + 0.5) / n
                    for s in (-1, 1):
                        m.box("plate_rust" if (i * 7 + int(a)) % 11 < 2 else "wall_panel_dark", ((b - a) / n - 0.12, H, 0.08), (x, F + H / 2, z + s * 0.13), bevel=0.03, color=0.7)
            if w:
                m.slab("wall_panel_dark", c - w / 2, c + w / 2, F + h, F + H, z - 0.14, z + 0.14, bevel=0, color=0.7, solid=True)
                for s in (-1, 1):
                    m.box("yellow", (0.24, h, 0.5), (c + s * (w / 2 + 0.1), F + h / 2, z), color=YEL)
                for s in (-1, 1):  # with a slot between for the door to rise through
                    m.box("yellow", (w + 0.44, 0.24, 0.16), (c, F + h + 0.11, z + s * 0.17), color=YEL)
            at = c + w / 2
    side(-W / 2, W / 2, Z1, [(x, 5.0, 4.6) for x in DOCKS])
    side(-W / 2, W / 2, Z0)
    for x, hole in ((-W / 2, True), (W / 2, False)):
        spans = [(Z0, -8.8), (-7.2, Z1)] if hole else [(Z0, Z1)]
        for a, b in spans:
            m.slab("wall_panel_dark", x - 0.125, x + 0.125, F, F + H, a, b, bevel=0, color=0.7, solid=True)
        if hole:
            m.slab("wall_panel_dark", x - 0.125, x + 0.125, F + 2.5, F + H, -8.8, -7.2, bevel=0, color=0.7, solid=True)
        for z in np.arange(Z0 + 1, Z1, 2):
            if not (hole and -9.8 < z < -6):
                for s in (-1, 1):
                    m.box("steel_dark", (0.1, H, 0.12), (x + s * 0.18, F + H / 2, z), bevel=0)
        m.prism("wall_panel_dark", [(Z0, 0), (Z1, 0), (Z1, -0.35), ((Z0 + Z1) / 2, -3.75), (Z0, -0.35)], 0.2, (x - 0.1, F + H, 0), np.array([[0, 1, 0], [0, 0, -1], [1, 0, 0]], float), color=0.6)
    # portal frames, roof sheets, skylights
    cz, half = (Z0 + Z1) / 2, D / 2
    for i in range(9):
        x = -W / 2 + 8 * i
        for z in (Z0 + 0.4, Z1 - 0.4):
            m.box("yellow", (0.4, H, 0.5), (x, F + H / 2, z), bevel=0.02, color=YEL)
        for s in (-1, 1):
            m.beam("yellow", (x, F + H, cz + s * half), (x, F + H + 3.3, cz), 0.36, color=YEL)
            m.beam("yellow", (x, F + H - 2, cz + s * (half - 0.5)), (x, F + H + 0.7, cz + s * (half - 3)), 0.2, color=OLD)
        m.beam("yellow", (x, F + H, cz - half), (x, F + H, cz + half), 0.16, color=OLD)
        m.beam("yellow", (x, F + H, cz), (x, F + H + 3.3, cz), 0.16, color=OLD)
    for z in (Z0, Z1):  # closes the walls up to the sheets
        m.slab("wall_panel_dark", -W / 2, W / 2, F + H, F + H + 0.33, z - 0.1, z + 0.1, bevel=0, color=0.6)
    slope = np.degrees(np.arctan2(3.4, half))
    for s in (-1, 1):
        for i in range(16):
            for j in range(4):
                lit = i % 4 == 1 and j in (1, 2)
                f = (j + 0.5) / 4
                m.box("screen_lit" if lit else ("rust" if (i * 3 + j * 5) % 13 == 0 else "wall_panel_dark"), (4, 0.1, np.hypot(half, 3.4) / 4),
                      (-W / 2 + 2 + 4 * i, F + H + 0.35 + 3.4 * (1 - f), cz + s * half * f), rx(s * slope), bevel=0, color=0.25 if lit else 0.65)
        p.collide((W, 0.3, half + 0.4), (0, F + H + 2.0, cz + s * half / 2), rx(s * slope))
    m.text("yellow", "HARROW", 2.4, (2, F + 6.9, Z1 + 0.2), depth=0.08, color=YEL, track=0.5)
    for i, x in enumerate(DOCKS):
        m.text("paint_white", str(i + 1), 0.9, (x + 3.4, F + 3.2, Z1 + 0.19), depth=0.02)
        m.box("steel_dark", (6.4, 0.16, 3.2), (x, F + 5.6, Z1 + 1.6), rx(8), bevel=0)
        m.box("lamp_warm", (1.2, 0.05, 0.25), (x, F + 5.4, Z1 + 1.4), bevel=0)
        p.light((x, F + 4.9, Z1 + 2.0), WARM, 5.0, 11, far=250)
        for s in (-1, 1):
            m.box("rubber", (0.4, 0.8, 0.3), (x + s * 1.8, F - 0.5, Z1 + 5.2), bevel=0.05)
    # gantry crane on rails under the eaves
    for z in (Z0 + 1.1, Z1 - 1.1):
        m.box("steel", (W, 0.3, 0.3), (0, F + 7.6, z), bevel=0)
    g = Mesh()
    truss(g, D - 2.4, 1.4, "yellow", 0.24, 0.12, width=1.6)
    m.merge(g, (6, F + 9.0, cz), np.array([[0, 0, 1], [0, 1, 0], [-1, 0, 0]], float), tint=YEL)
    m.box("steel_dark", (2.2, 0.9, 2.0), (6, F + 9.3, cz + 3), bevel=0.05)
    m.rod("steel_bright", (6, F + 4.6, cz + 3), (6, F + 9, cz + 3), 0.04)
    m.box("yellow", (1.6, 0.5, 0.6), (6, F + 4.4, cz + 3), color=YEL)
    p.own_mesh("hall", m)
    for i, x in enumerate(DOCKS):
        d = Mesh()
        d.box("steel_dark", (4.98, 4.5, 0.03), (0, 2.3, 0), bevel=0)  # no light between the planks
        for k in range(9):
            d.box("yellow" if k % 2 else "steel_dark", (5.0, 0.5, 0.1), (0, 0.26 + 0.51 * k, 0), bevel=0.02, color=OLD if k % 2 else 0.8)
        d.collide((5.0, 4.6, 0.12), (0, 2.3, 0))
        p.moving(f"bay_dock_{i + 1}", "bay", d, (x, F, Z1), (0, 4.5, 0), 4.0, radius=3.5)


def inside(p):
    for j, z in enumerate((-18, -12.6, -7.2)):
        for x in (-20, -11.6, 4, 12.4, 20.8):
            p.put("hx_rack", (x, F, z), 180 if j % 2 else 0)
    g = np.random.default_rng(4)
    for i, x in enumerate((-26, -14, 2, 18)):  # floor stacks waiting by the docks
        for k in range(4):
            p.put(f"pr_crate_{('orange', 'white', 'green', 'teal')[g.integers(4)]}", (x + 1.35 * (k % 3 % 2), F + 1.25 * (k // 3), 1.0 + 1.35 * (k % 3 // 2)), g.random() * 5 - 2.5, tint=0.8)
    p.put("hp_scale", (-2, F, 3.5))
    p.point("term_scale", "terminal", (-2, F, 4.6), 1.8, label="Public scale")
    for x in (-26, -9, 8, 26):  # the end ones reach the gable walls
        for z in (-15.3, -9.9, 2):
            p.light((x, F + 7.4, z), "#FFE2B8", 6.0, 15, shadow=False, far=120)
    lamps = Mesh()
    for x in (-28, -16, -4, 8, 20, 30):
        for z in (-15.3, -9.9, 2):
            lamps.box("steel_dark", (0.9, 0.2, 0.9), (x, F + 8.0, z), bevel=0.04)
            lamps.box("lamp_warm", (0.7, 0.03, 0.7), (x, F + 7.88, z), bevel=0)
            lamps.rod("steel_dark", (x, F + 8, z), (x, F + 10, z), 0.02, seg=4)
    for x in (-24, 24):
        lamps.box("yellow", (0.12, 0.01, 26), (x + 4.4, F + 0.006, -6), bevel=0, color=YEL)
    p.own_mesh("hall_lamps", lamps)
    for i, x in enumerate(DOCKS):
        p.volume(f"drop_dock_{i + 1}", "job", (x, F + 1, Z1 + 2.5), (5, 2, 4))
    p.put("hp_extinguisher", (-29, F, 9.2)).put("pr_tool_cart_yellow", (31.2, F, 3.4), -90)
    p.probe((0, F + 6, -6), (W, 13, D), "#7A6A55", 0.35)
    p.volume("interior_hall", "interior", (0, F + 5.5, -6), (W, 11, D))


def office(p):
    t = rooms(p, ["BMM", "CCC", "SSC"], -44, -14, F, {(0, 1, "n"): ("hw_wall_door", "door_bunks"), (1, 1, "n"): "hw_wall_open", (2, 1, "e"): "hw_wall_open",
              (0, 1, "s"): ("hw_wall_door", "door_office"), (2, 2, "s"): ("hw_wall_door", "door_front"), (0, 0, "w"): "hw_wall_window", (1, 0, "n"): "hw_wall_window",
              (0, 2, "w"): "hw_wall_window", (1, 2, "s"): "hw_wall_window"}, {"B": "hw_floor_plate", "M": "hw_floor_plate", "C": "hw_floor_walk"}, 3.8)
    name_board(t, "DEPOT 2", 0.42, (-34, F + 3.24, -2))
    p.own_mesh("office_trim", t)
    p.put("hw_stair_1", (-34, 0, 0.0))
    p.put("hp_bunk", (-42.0, F, -13.3))
    p.point("bed_1", "bed", (-42.0, F, -12.4), 1.4, label="Bunk")
    p.put("hp_table", (-37.4, F, -12.2)).put("hp_stove", (-33.0, F, -13.0), 20)
    p.put("hp_job_board_depot", (-39.8, F, -12), 90)
    p.point("term_jobs", "terminal", (-39.0, F, -11.2), 1.6, label="Job board")
    p.put("hp_desk", (-40.4, F, -2.8), 180)
    p.point("term_manifest", "terminal", (-40.4, F, -3.9), 1.8, label="Cargo manifest")
    p.put("pr_locker", (-36.9, F, -2.48), 180)


def outside(p):
    rail(p, -32, 32, Z1 + 4.9, Z1 + 4.9, F, [(x + 32 - 3, x + 32 + 3) for x in DOCKS] + [(17.2 + 1, 18.8 + 1)])
    p.put("hw_stair_1", (-14.0 + 0, 0, Z1 + 5 + 1.8))
    rail(p, 32, 32, Z1, Z1 + 4.9, F)
    rail(p, -32, -32, Z1, Z1 + 4.9, F)
    for x, z in ((40, -14), (40, -8), (44, -11)):
        p.put("hx_silo_white", (x, 0, z))
    p.put("hp_fuel_pump", (-1, 0, 34), 0)
    p.point("term_fuel", "terminal", (-1, 0, 35.2), 2.0, label="Fuel pump")
    p.put("hx_cabin", (42, 0, 10), 90)
    scatter(p, ["pr_crate_orange", "pr_crate_white", "pr_crate_teal"], [(36, 4), (37.5, 5), (36, 6.5), (-40, 8), (-38.4, 8.4), (-46, 14), (-44, 15.5), (39, 20), (40.5, 21)], 2, tint=(0.65, 0.9))
    rocks(p, "hale", [(-52, -20), (-50, 24), (52, -26), (50, 34), (-20, -30), (12, -30)], 7, (0.5, 1.5))
    mast_light(p, -44, 20, (-24, 36))
    mast_light(p, 48, 22, (24, 36))


def build():
    p = Place("harrow_depot", [STATION, KIT])
    ground(p, "hale", 116, 98, (0, 14), seed=6)
    arrive(p, -11, 19)
    landing(p, -24, 40, 40, 32, 1)
    landing(p, 24, 40, 40, 32, 2)
    hall(p)
    inside(p)
    office(p)
    outside(p)
    p.view("front", (-46, 20, 62), (2, 5, 0), 66)
    p.view("aisle", (-28, F + 1.7, -9.9), (20, F + 2.6, -10), 74)
    p.view("dockside", (-30, F + 1.7, 5.5), (20, F + 3, 1), 78)
    return p
