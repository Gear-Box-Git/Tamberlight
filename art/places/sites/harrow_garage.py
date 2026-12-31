"""Harrow rover garage on Oru: four bays, a fuel canopy, a water tower and a cafe that never shuts."""
import numpy as np

from ..kit.mesh import Mesh, rx, ry, smooth_path
from ..kit.place import Place
from ..kits.harrow import KIT, OLD, YEL, arrive, ground, landing, lattice, mast_light, rooms, scatter
from ..kits.station import KIT as STATION

F = 0.5
X0, Z0 = -28.0, -18.0
WARM = "#FFC98A"


def garage(p):
    open_ = {(i, 2, "s"): "none" for i in range(4)}
    open_ |= {(4, 2, "w"): ("hw_wall_door", "door_bays"), (4, 2, "n"): ("hw_wall_door", "door_stores"), (6, 1, "s"): "hw_wall_open", (5, 2, "s"): ("hw_wall_door", "door_front"),
              (6, 2, "e"): "hw_wall_window", (6, 0, "e"): "hw_wall_window", (0, 1, "w"): "hw_wall_window", (6, 2, "s"): "hw_wall_window", (6, 0, "n"): "hw_wall_window",
              (6, 1, "e"): ("hw_wall_door", "door_side"), (6, 2, "n"): "hw_wall_open"}
    t = rooms(p, ["GGGGSMM", "GGGGSMM", "GGGGCCC"], X0, Z0, F, open_, {"M": "hw_floor_plate", "C": "hw_floor_walk"}, 4.0)
    z = Z0 + 12
    t.slab("concrete", X0, X0 + 16, -0.2, 0.0, z, z + 3, bevel=0, color=0.6)
    q = rx(np.degrees(np.arctan2(0.5, 3.0)))
    t.box("concrete", (16.2, 0.3, 3.1), (X0 + 8, 0.25 - 0.15, z + 1.5), q, bevel=0, color=0.6, solid=True)
    for i in range(17):
        t.box("yellow", (0.14, 0.01, 2.9), (X0 + i, 0.256, z + 1.5), q, bevel=0, color=OLD) if i % 4 == 0 else None
    t.box("grating", (1.8, 0.25, 0.9), (X0 + 22, 0.125, z + 0.6), bevel=0.01, solid=True).box("grating", (0.9, 0.25, 1.8), (X0 + 28.6, 0.125, Z0 + 6), bevel=0.01, solid=True)
    t.box("black", (9.0, 1.5, 0.14), (X0 + 8, F + 5.6, z + 0.2), bevel=0.02)
    t.text("yellow", "HARROW GARAGE", 0.75, (X0 + 8, F + 5.25, z + 0.28), depth=0.03, color=YEL, track=0.12)
    t.text("yellow", "CAFE", 0.45, (X0 + 26, F + 3.1, z + 0.2), depth=0.02, color=YEL, track=0.2)
    p.own_mesh("garage_trim", t)
    for i in range(4):
        d = Mesh()
        for k in range(8):
            d.box("steel_dark" if k % 2 else "yellow", (3.6, 0.47, 0.08), (0, 0.25 + 0.48 * k, 0), bevel=0.02, color=OLD if k % 2 == 0 else 0.7)
        d.collide((3.6, 3.85, 0.1), (0, 1.93, 0))
        p.moving(f"bay_{i + 1}", "bay", d, (X0 + 2 + 4 * i, F, z), (0, 3.7, 0), 3.0, radius=3.0)
    p.light((X0 + 8, F + 4.8, z + 3), WARM, 5.0, 11, far=250)


def inside(p):
    x, z = X0, Z0
    p.put("pr_workbench", (x + 2.6, F, z + 0.7)).put("pr_workbench", (x + 9.4, F, z + 0.7))
    p.point("term_repair", "terminal", (x + 3.2, F, z + 1.6), 1.8, label="Repair bench")
    p.put("pr_tool_cart_red", (x + 5.6, F, z + 0.6)).put("pr_tool_cart_teal", (x + 12.2, F, z + 0.6)).put("pr_locker", (x + 14.6, F, z + 0.6))
    p.put("pr_drum", (x + 0.7, F, z + 3)).put("pr_drum", (x + 0.7, F, z + 3.7)).put("hp_bucket", (x + 7.4, F, z + 4.4)).put("hp_toolbox", (x + 9.7, F, z + 8.0), 30)
    m = Mesh()  # a rover frame up on stands, wheels off, and a wall of tyres
    cx, cz = x + 6, z + 6.0
    for s in (-1, 1):
        m.box("steel_dark", (0.14, 0.2, 4.0), (cx + s * 0.6, 1.4, cz), bevel=0.01)
        for e in (-1, 1):
            m.beam("yellow", (cx + s * 0.6, F, cz + e * 1.3), (cx + s * 0.6, 1.3, cz + e * 1.3), 0.18, color=YEL)
            m.rod("steel_dark", (cx + s * 0.6, 1.35, cz + e * 1.6), (cx + s * 1.0, 1.3, cz + e * 1.6), 0.1, seg=10, caps=True)
    for e in (-1.7, -0.5, 0.7, 1.8):
        m.box("steel_dark", (1.2, 0.12, 0.14), (cx, 1.4, cz + e), bevel=0)
    m.box("blue_grey", (0.9, 0.6, 1.0), (cx, 1.75, cz + 1.2), bevel=0.05)
    m.box("orange", (1.5, 0.9, 1.5), (cx, 1.95, cz - 0.9), bevel=0.15)
    m.box("glass_dark", (1.3, 0.5, 0.06), (cx, 2.15, cz - 0.14), rx(-12), bevel=0)
    m.collide((1.7, 1.9, 4.1), (cx, F + 0.95, cz))

    def tyre(at, r, lay=False):
        m.lathe("rubber", [(r * 0.55, 0), (r * 0.94, 0), (r, 0.08), (r, 0.28), (r * 0.94, 0.36), (r * 0.55, 0.36), (r * 0.55, 0)], at, np.eye(3) if lay else rx(90), seg=20)
        if not lay:
            m.cyl("steel", r * 0.55, 0.3, np.asarray(at) + [0, 0, 0.02], rx(90), seg=14)
    for i in range(4):
        tyre((x + 13.8, F + 0.36 * i, z + 9.6), 0.6, True)
        if i < 3:
            tyre((x + 14.9, F + 0.36 * i, z + 8.6), 0.6, True)
    m.collide((2.3, 1.45, 2.2), (x + 14.4, F + 0.72, z + 9.1))
    for i in range(3):
        tyre((x + 12.1 + 1.25 * i, F + 2.5, z + 0.25), 0.55)
    # cafe counter
    m.box("timber_dark", (0.7, 1.05, 4.4), (x + 21.6, F + 0.52, z + 3.2), bevel=0.02, solid=True)
    m.box("steel", (0.85, 0.05, 4.6), (x + 21.6, F + 1.07, z + 3.2), bevel=0.01)
    for i in range(4):
        m.cyl("red", 0.18, 0.07, (x + 22.6, F + 0.68, z + 1.6 + 1.05 * i), seg=14).cyl("steel_bright", 0.03, 0.68, (x + 22.6, F, z + 1.6 + 1.05 * i), seg=8)
    m.box("steel", (0.5, 0.6, 0.6), (x + 21.6, F + 1.4, z + 4.7), bevel=0.05)
    m.box("black", (0.05, 0.9, 2.2), (x + 20.25, F + 2.3, z + 3.2), bevel=0.01)
    for i, (w, n) in enumerate((("TEA", "3"), ("STEW", "11"), ("BUN", "4"))):
        m.text("paint_white", w, 0.16, (x + 20.28, F + 2.45 - 0.26 * i, z + 4.1), ry(90), align="l")
        m.text("paint_white", n, 0.16, (x + 20.28, F + 2.45 - 0.26 * i, z + 2.4), ry(90), align="r")
    p.own_mesh("garage_gear", m)
    p.put("hp_table", (x + 25.8, F, z + 1.9)).put("hp_stove", (x + 27.1, F, z + 4.2 - 0.1), -90)
    p.point("term_cafe", "terminal", (x + 23.4, F, z + 5.2), 2.0, label="Cafe counter")
    p.put("hp_counter", (x + 18.0, F, z + 2.9), 0)
    p.point("term_shop", "terminal", (x + 18.0, F, z + 4.2), 1.8, label="Parts counter")
    p.put("hp_job_board", (x + 18.2, F, z + 11.6), 180)
    p.point("term_jobs", "terminal", (x + 18.2, F, z + 10.5), 1.6, label="Job board")
    p.spawn("npc_cafe", (x + 20.8, F, z + 1.8), -90)
    p.volume("interior_garage", "interior", (x + 14, F + 2, z + 6), (28, 4, 12))


def forecourt(p):
    m = Mesh()
    cx, cz = 14.0, 2.0
    for dx in (-6, 6):
        for dz in (-3.2, 3.2):
            m.box("yellow", (0.4, 5.6, 0.4), (cx + dx, 2.8, cz + dz), color=YEL, solid=True)
            m.box("concrete", (1.1, 0.5, 1.1), (cx + dx, 0.25, cz + dz), bevel=0.05, solid=True)
    m.box("wall_panel_dark", (17, 0.3, 11), (cx, 5.75, cz), bevel=0.02, solid=True, color=0.7)
    for s in (-1, 1):
        m.box("yellow", (17.3, 0.8, 0.14), (cx, 5.8, cz + s * 5.55), color=YEL).box("yellow", (0.14, 0.8, 11.2), (cx + s * 8.6, 5.8, cz), color=YEL)
        m.text("black", "FUEL", 0.55, (cx, 5.53, cz + 5.63), depth=0.02, track=0.4) if s > 0 else None
        for dx in (-4, 4):
            m.box("lamp_cool", (1.6, 0.04, 0.4), (cx + dx, 5.58, cz + s * 2), bevel=0)
    # price pylon by the road
    m.box("steel_dark", (0.5, 9, 0.5), (30, 4.5, 14), solid=True).box("yellow", (0.5, 2.6, 3.6), (30, 8.6, 14), color=YEL)
    for s in (-1, 1):
        m.text("black", "FUEL", 0.9, (30 + s * 0.26, 8.9, 14), ry(90 * s), depth=0.02)
        m.text("black", "TYRES  TEA", 0.42, (30 + s * 0.26, 7.9, 14), ry(90 * s), depth=0.02)
    # water tower
    tx, tz = -38, -16
    t = Mesh()
    lattice(t, 5.0, 0, 11, "yellow", YEL, 4, 0.3, 0.12, 3.6)
    t.lathe("plate_rust", [(0, 10.8), (2.4, 11.0), (3.3, 12.0), (3.3, 15.6), (0, 17.2)], seg=24, color=0.9, crease=25)
    for y in (12.0, 13.8, 15.5):
        t.lathe("steel_dark", [(3.3, -0.08), (3.4, -0.08), (3.4, 0.08), (3.3, 0.08)], (0, y, 0), seg=24)
    t.rod("steel", (0, 0, 0), (0, 11, 0), 0.25, seg=10)
    for s in (-1, 1):
        for k in (-1, 1):
            t.collide((0.5, 6, 0.5), (s * 2.4, 3, k * 2.4))
    t.collide((5, 7, 5), (0, 14, 0))
    m.merge(t, (tx, 0, tz))
    m.tube("rust", smooth_path([(tx, 0.6, tz), (tx + 4, 0.3, tz + 1), (X0 - 0.2, 0.3, Z0 + 5)]), 0.14, seg=8)
    p.own_mesh("forecourt", m)
    for x in (cx - 2.6, cx + 2.6):
        p.put("hp_fuel_pump", (x, 0, cz), 0)
    p.point("term_fuel_1", "terminal", (cx - 2.6, 0, cz + 1.2), 2.0, label="Fuel pump").point("term_fuel_2", "terminal", (cx + 2.6, 0, cz + 1.2), 2.0, label="Fuel pump")
    p.light((cx - 4, 5.2, cz), "#E8EEFF", 5.0, 11, far=250).light((cx + 4, 5.2, cz), "#E8EEFF", 5.0, 11, far=250)
    p.put("hx_turbine", (-46, 0, 4), 25).put("hx_turbine", (44, 0, -20), 25)
    for x, z in ((8, -16), (11.6, -16.4)):
        p.put("hx_silo_white", (x, 0, z))
    p.put("hx_ball_rust", (22, 0, -17)).put("hx_skip", (-34, 0, 2), 80)
    scatter(p, ["pr_crate_orange", "pr_crate_white", "pr_crate_green"], [(-33, -4), (-33.2, -2.4), (4, -13), (32, -6), (33.4, -6.2)], 8, tint=(0.7, 0.9))
    scatter(p, ["hx_rock_a", "hx_rock_b", "hx_rock_c"], [(-50, 20), (-44, 36), (46, 6), (48, 30), (40, 46), (-24, -34), (30, -34), (-52, -24)], 3, (0.6, 2.0), (1, 1))
    mast_light(p, -34, 14, (-14, 0))


def build():
    p = Place("harrow_garage", [STATION, KIT])
    ground(p, "oru", 116, 100, (0, 12), seed=21, rough=0.8)
    arrive(p, -4, 12)
    landing(p, 0, 38)
    garage(p)
    inside(p)
    forecourt(p)
    p.view("front", (30, 8, 34), (-8, 4, -8), 66)
    p.view("bays", (X0 + 1.2, F + 1.7, Z0 + 10.8), (X0 + 11, F + 1.3, Z0 + 1), 82)
    p.view("cafe", (X0 + 27.2, F + 1.7, Z0 + 7.4), (X0 + 21, F + 1.2, Z0 + 1.6), 80)
    return p
