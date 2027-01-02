"""Harrow rover garage on Oru: four bays, a fuel canopy, a water tower and a cafe that never shuts."""
import numpy as np

from ..kit.mesh import rx, ry, rz, smooth_path
from ..kit.place import Place
from ..kits.harrow import KIT, Mesh, OLD, YEL, arrive, ground, landing, lattice, mast_light, name_board, rocks, rooms, scatter, step
from ..kits.station import KIT as STATION
from ..vantry import goods as VG

F = 0.5
X0, Z0 = -28.0, -18.0
WARM = "#FFC98A"


def garage(p):
    open_ = {(i, 2, "s"): "none" for i in range(4)}
    open_ |= {(4, 2, "w"): ("hw_wall_door", "door_bays"), (4, 2, "n"): ("hw_wall_door", "door_stores"), (6, 1, "s"): "hw_wall_open", (5, 2, "s"): ("hw_wall_door", "door_front"),
              (6, 2, "e"): "hw_wall_window", (6, 0, "e"): "hw_wall_window", (0, 1, "w"): "hw_wall_window", (6, 2, "s"): "hw_wall_window", (6, 0, "n"): "hw_wall_window",
              (6, 1, "e"): ("hw_wall_door", "door_side"), (6, 2, "n"): "hw_wall_open", (4, 2, "s"): "hw_wall"}  # the job board hangs on the last
    t = rooms(p, ["GGGGSMM", "GGGGSMM", "GGGGCCC"], X0, Z0, F, open_, {"M": "hw_floor_plate", "C": "hw_floor_walk"}, 4.0)
    z = Z0 + 12
    t.slab("concrete", X0, X0 + 16, -0.2, 0.012, z, z + 3, bevel=0, color=0.6)
    q = rx(np.degrees(np.arctan2(0.5, 3.0)))
    t.box("concrete", (16.2, 0.3, 3.1), (X0 + 8, 0.25 - 0.15, z + 1.5), q, bevel=0, color=0.6, solid=True)
    for i in range(17):
        t.box("yellow", (0.14, 0.01, 2.9), (X0 + i, 0.256, z + 1.5), q, bevel=0, color=OLD) if i % 4 == 0 else None
    step(step(t, 1.8, 0.9, 0.25, (X0 + 22, 0, z + 0.6)), 0.9, 1.8, 0.25, (X0 + 28.6, 0, Z0 + 6))
    for s_ in (-1, 1):  # the housing that the four doors rise into, above the roof
        t.slab("wall_panel_dark", X0 - 0.1, X0 + 16.1, F + 4.5, F + 7.7, *sorted((z + s_ * 0.1, z + s_ * 0.18)), bevel=0, solid=True, color=0.7)
        t.slab("wall_panel_dark", X0 + 8 + s_ * 8.05 - 0.05, X0 + 8 + s_ * 8.05 + 0.05, F + 4.5, F + 7.7, z - 0.1, z + 0.1, bevel=0, color=0.7)
        for i in range(5):
            t.box("yellow", (0.14, 3.2, 0.08), (X0 + 4 * i, F + 6.1, z + s_ * 0.21), bevel=0.01, color=OLD)
        t.slab("steel_dark", X0, X0 + 16, F + 3.79, F + 3.96, *sorted((z + s_ * 0.06, z + s_ * 0.16)), bevel=0)  # the seal over the doors: no slit of daylight
    t.box("yellow", (16.5, 0.14, 0.56), (X0 + 8, F + 7.75, z), bevel=0.02, color=OLD)
    t.box("black", (9.0, 1.5, 0.14), (X0 + 8, F + 5.6, z + 0.24), bevel=0.02)
    t.text("yellow", "HARROW GARAGE", 0.75, (X0 + 8, F + 5.25, z + 0.312), depth=0.03, color=YEL, track=0.12)
    name_board(t, "CAFE", 0.45, (X0 + 26, F + 3.24, z))
    p.own_mesh("garage_trim", t)
    for i in range(4):
        d = Mesh()
        d.box("steel_dark", (3.58, 3.84, 0.03), (0, 1.93, 0), bevel=0)  # no light between the planks
        for k in range(8):
            d.box("steel_dark" if k % 2 else "yellow", (3.6, 0.47, 0.08), (0, 0.25 + 0.48 * k, 0), bevel=0.02, color=OLD if k % 2 == 0 else 0.7)
        d.collide((3.6, 3.85, 0.1), (0, 1.93, 0))
        p.moving(f"bay_{i + 1}", "bay", d, (X0 + 2 + 4 * i, F, z), (0, 3.7, 0), 3.0, radius=3.0)
    p.light((X0 + 8, F + 4.8, z + 3), WARM, 5.0, 11, far=250)


def rover(m, at):
    """Four-wheeled rover 3.9 m long, front to +Z, standing on axle stands while it is mended."""
    b = Mesh()
    for s in (-1, 1):
        b.box("steel_dark", (0.14, 0.2, 3.9), (s * 0.55, 0.88, 0), bevel=0.01)
        for z in (-1.25, 1.3):
            # axle stand: three splayed legs and a saddle
            for k in range(3):
                q = ry(120 * k + 30)
                b.beam("red", (s * 0.55, 0.72, z), np.array([s * 0.55, 0, z]) + q @ np.array([0.24, 0.02, 0]), 0.04)
            b.rod("steel", (s * 0.55, 0.5, z), (s * 0.55, 0.79, z), 0.03, 10, True)
            # bare hub: drum, five studs, spring and damper
            b.rod("steel_dark", (s * 0.55, 0.8, z), (s * 0.92, 0.72, z), 0.045, 10)
            b.rod("rust", (s * 0.9, 0.72, z), (s * 1.02, 0.72, z), 0.2, 22, True)
            b.rod("steel", (s * 1.02, 0.72, z), (s * 1.07, 0.72, z), 0.07, 14, True)
            for k in range(5):
                a = 2 * np.pi * k / 5
                b.rod("steel_bright", (s * 1.02, 0.72 + 0.12 * np.cos(a), z + 0.12 * np.sin(a)), (s * 1.07, 0.72 + 0.12 * np.cos(a), z + 0.12 * np.sin(a)), 0.011, 6, True)
            t = np.linspace(0, 1, 50)
            b.tube("yellow", np.column_stack([s * 0.8 + 0.055 * np.cos(38 * t), 0.78 + 0.34 * t, z + 0.055 * np.sin(38 * t)]), 0.011, 5, YEL)
            b.rod("steel_bright", (s * 0.8, 0.76, z), (s * 0.8, 1.14, z), 0.018, 8)
            # mudguard
            arch = lambda a, x, k=0.0, z=z: np.array([x, 0.72 + (0.6 + k) * np.sin(a), z + (0.62 + k) * np.cos(a)])
            b.sheet("orange", lambda u, v: arch(np.pi * u, s * 0.86 + 0.36 * (v - 0.5)), 20, 1)
            for x in (-0.18, 0.18):  # its rolled edges
                b.tube("orange", [arch(a, s * 0.86 + x) for a in np.linspace(0, np.pi, 21)], 0.014, 6)
    for z in (-1.8, -0.6, 0.6, 1.85):
        b.box("steel_dark", (1.1, 0.12, 0.12), (0, 0.88, z), bevel=0)
    # cab, open at the sides: floor, sills, pillars, roof, screens
    b.box("steel_dark", (1.5, 0.04, 2.5), (0, 0.98, -0.64), bevel=0)
    for s in (-1, 1):
        for z0, z1 in ((-1.9, -0.72), (0.18, 0.62)):
            b.box("orange", (0.05, 0.46, z1 - z0), (s * 0.77, 1.2, (z0 + z1) / 2), bevel=0.012)
        b.box("orange", (0.05, 0.12, 0.9), (s * 0.77, 1.03, -0.27), bevel=0.01)
        b.beam("orange", (s * 0.75, 1.42, 0.6), (s * 0.68, 2.16, 0.22), 0.07)
        b.beam("orange", (s * 0.75, 1.42, -0.74), (s * 0.68, 2.16, -0.74), 0.07)
        b.tube("steel_dark", [(s * 0.8, 1.5, 0.5), (s * 0.98, 1.52, 0.5)], 0.012, 6).box("black", (0.16, 0.24, 0.03), (s * 1.03, 1.55, 0.5), bevel=0.012)
    b.box("orange", (1.5, 0.07, 1.12), (0, 2.18, -0.27), bevel=0.03)
    b.box("glass", (1.36, 0.8, 0.012), (0, 1.79, 0.41), rx(-27), bevel=0)
    b.box("orange", (1.5, 0.42, 0.05), (0, 1.62, -0.76), bevel=0.01).box("glass", (1.3, 0.3, 0.012), (0, 1.98, -0.76), bevel=0)
    for x in (-0.36, 0.36):   # seats, dash and wheel
        b.box("leather", (0.5, 0.14, 0.48), (x, 1.16, -0.3), bevel=0.05).box("leather", (0.5, 0.62, 0.13), (x, 1.48, -0.58), rx(-10), bevel=0.05)
    b.box("black", (1.46, 0.2, 0.2), (0, 1.38, 0.42), bevel=0.03)
    for k in range(3):
        VG.dial(b, 0.045, (-0.48 + 0.12 * k, 1.42, 0.318), ry(180), needle=30 * k)
    VG.torus(b, "black", 0.17, 0.014, (-0.36, 1.47, 0.14), rx(-62), 22, 7)
    b.rod("black", (-0.36, 1.47, 0.14), (-0.36, 1.38, 0.34), 0.018, 8)
    for a in (0, 120, 240):
        b.rod("black", (-0.36, 1.47, 0.14), np.array([-0.36, 1.47, 0.14]) + rx(-62) @ ry(a) @ np.array([0.17, 0, 0]), 0.01, 6)
    # open load bed behind
    for s in (-1, 1):
        b.box("orange", (0.05, 0.3, 1.1), (s * 0.77, 1.57, -1.35), bevel=0.01)
    b.box("orange", (1.5, 0.74, 0.05), (0, 1.35, -1.9), bevel=0.012)
    b.text("paint_white", "ORU 7", 0.22, (0, 1.32, -1.927), ry(180), 0.002)
    for s in (-1, 1):
        b.box("lamp_red", (0.12, 0.07, 0.02), (s * 0.62, 1.12, -1.93), bevel=0.004)
        # nose: wings, headlamps
        b.box("orange", (0.05, 0.4, 1.3), (s * 0.62, 1.2, 1.26), bevel=0.012)
        b.lathe("steel_bright", [(0.13, 0), (0.13, 0.04), (0.11, 0.045)], (s * 0.42, 1.22, 1.93), rx(90), 18)
        b.lathe("steel_bright", [(0.115, 0.034), (0.09, 0.016), (0.05, 0.008), (0, 0.006)], (s * 0.42, 1.22, 1.93), rx(90), 24)  # the mirror
        b.lathe("paint_white", [(0.018, 0), (0.018, 0.018), (0.01, 0.026), (0, 0.028)], (s * 0.42, 1.22, 1.936), rx(90), 10)
        b.cyl("glass", 0.118, 0.006, (s * 0.42, 1.22, 1.97), rx(90), 24)
    b.box("orange", (1.29, 0.4, 0.05), (0, 1.2, 1.91), bevel=0.012)
    for k in range(6):
        b.box("black", (0.5, 0.022, 0.01), (0, 1.08 + 0.05 * k, 1.937), bevel=0)
    b.box("steel_dark", (1.5, 0.14, 0.1), (0, 0.92, 2.02), bevel=0.02)
    # bonnet propped open over the motor
    b.box("orange", (1.26, 0.03, 1.28), (0, 1.9, 0.98), rx(-52), bevel=0.01)
    b.rod("steel", (0.5, 1.38, 1.5), (0.5, 1.92, 1.02), 0.008, 6)
    b.box("steel", (0.62, 0.34, 0.74), (0, 1.17, 1.2), bevel=0.03, color=0.7)
    for k in range(4):
        b.cyl("steel_bright", 0.04, 0.05, (-0.2, 1.33, 0.94 + 0.17 * k), seg=10)
        b.tube("red", smooth_path([(-0.2, 1.37, 0.94 + 0.17 * k), (-0.08, 1.46, 0.98 + 0.15 * k), (0.16, 1.4, 1.1 + 0.05 * k)]), 0.011, 6)
        b.box("steel_dark", (0.03, 0.26, 0.05), (0.33, 1.16, 0.94 + 0.17 * k), bevel=0)
    b.cyl("black", 0.15, 0.09, (0.12, 1.34, 1.3), seg=18)
    b.box("black", (0.28, 0.2, 0.18), (0.42, 1.14, 1.72), bevel=0.012)
    for x, c in ((0.34, "red"), (0.5, "black")):
        b.cyl("steel_bright", 0.013, 0.03, (x, 1.24, 1.72), seg=8).cyl(c, 0.02, 0.012, (x, 1.24, 1.72), seg=8)
    b.box("black", (0.54, 0.34, 0.06), (0, 1.17, 1.8), bevel=0.01)
    m.merge(b, at)


def cafe(m, x, z):
    """Counter with an urn, cups and a glass dome of buns; stove, shelf and menu behind it; four stools."""
    at = lambda u, y, w=0.0: np.array([x + 21.6 + w, F + y, z + 3.2 - u])   # u runs along the counter, w towards the room
    q = ry(90)
    b = Mesh()   # drawn along X facing +Z, then turned to face +X
    b.box("timber_dark", (4.4, 0.95, 0.56), (0, 0.565, -0.04), bevel=0.01)
    b.box("black", (4.3, 0.1, 0.46), (0, 0.05, -0.06), bevel=0)
    for i in range(16):
        VG.plank(b, "timber", (0.268, 0.86, 0.025), (-2.06 + 0.275 * i, 0.55, 0.25), seed=i)
    b.box("steel", (4.6, 0.05, 0.85), (0, 1.075, 0), bevel=0.012)
    b.rod("gold_foil", (-2.15, 0.2, 0.36), (2.15, 0.2, 0.36), 0.022, 10, True)
    for i in range(5):
        b.rod("gold_foil", (-2.0 + i, 0.2, 0.26), (-2.0 + i, 0.2, 0.36), 0.014, 8)
    Y = 1.1
    # tea urn
    b.lathe("steel", [(0, 0), (0.17, 0), (0.17, 0.04), (0.15, 0.05), (0.16, 0.1), (0.16, 0.42), (0.14, 0.46), (0.05, 0.5), (0.03, 0.53), (0, 0.535)], (-1.7, Y, -0.08), seg=24)
    b.cyl("black", 0.02, 0.05, (-1.7, Y + 0.53, -0.08), seg=10)
    b.rod("gold_foil", (-1.7, Y + 0.13, 0.07), (-1.7, Y + 0.13, 0.17), 0.014, 8, True).rod("gold_foil", (-1.7, Y + 0.13, 0.155), (-1.7, Y + 0.07, 0.155), 0.012, 8, True)
    b.box("black", (0.05, 0.014, 0.014), (-1.7, Y + 0.165, 0.12), bevel=0.003)
    for s in (-1, 1):
        b.tube("black", [(-1.7 + s * 0.155, Y + 0.36, -0.08), (-1.7 + s * 0.21, Y + 0.36, -0.08), (-1.7 + s * 0.21, Y + 0.28, -0.08), (-1.7 + s * 0.155, Y + 0.28, -0.08)], 0.012, 7)
    for i in range(6):
        VG.place(b, "cup", (-1.35 + 0.12 * (i % 3), Y, -0.2 + 0.13 * (i // 3)), 30 + 50 * i, VG.ITEMS["cup"][1][i % 4], 1.1)
    # buns under glass
    b.lathe("paint_white", [(0, 0), (0.07, 0), (0.06, 0.04), (0.2, 0.05), (0.2, 0.06), (0, 0.06)], (-0.5, Y, 0.0), seg=24)
    for i in range(6):
        a = i * np.pi / 3
        VG.place(b, "bun", (-0.5 + 0.105 * np.cos(a), Y + 0.06, 0.105 * np.sin(a)), 60 * i, VG.ITEMS["bun"][1][i % 3])
    VG.place(b, "bun", (-0.5, Y + 0.105, 0), 20)
    b.lathe("glass", [(0.185, 0.06), (0.185, 0.17), (0.15, 0.24), (0.06, 0.28), (0, 0.285)], (-0.5, Y, 0.0), seg=24)
    b.sphere("black", 0.02, (-0.5, Y + 0.3, 0), 10, 6)
    VG.noodle_bowl(b, (0.45, Y, 0.18), 5)
    VG.place(b, "bottle", (0.8, Y, 0.0), 0, "#A8392B", 0.8)
    VG.place(b, "cup", (1.45, Y, 0.2), 100, "#EDE4D2", 1.15)
    b.box("steel", (0.3, 0.02, 0.2), (1.9, Y + 0.01, 0), bevel=0.006)
    # behind: back counter with hob and stew pot, shelf of plates and tins
    b.box("steel_dark", (4.0, 0.88, 0.26), (0, 0.44, -1.25), bevel=0.012).box("steel", (4.05, 0.04, 0.32), (0, 0.9, -1.23), bevel=0.008)
    for i in range(5):
        # sliding doors: there is no room behind the counter for one that swings
        b.box("wall_panel_dark", (0.82, 0.72, 0.014), (-1.58 + 0.79 * i, 0.47, -1.112 + 0.016 * (i % 2)), bevel=0.004)
        b.cyl("steel_dark", 0.035, 0.004, (-1.28 + 0.79 * i if i % 2 == 0 else -1.88 + 0.79 * i, 0.55, -1.105 + 0.016 * (i % 2)), rx(90), seg=18)
    for y in (0.095, 0.845):
        b.box("steel_bright", (3.98, 0.022, 0.05), (0, y, -1.1), bevel=0)
    for i, k in ((0, 1.25), (1, 1.1)):
        VG.torus(b, "black", 0.13, 0.012, (0.5 + 0.45 * i, 0.93, -1.23), np.eye(3), 18, 6)
        VG.place(b, "pot", (0.5 + 0.45 * i, 0.94, -1.23), 20, scale=k)
    VG.place(b, "kettle", (-0.2, 0.92, -1.23), 200, "#A8392B")
    g = np.random.default_rng(6)
    for y, names in ((1.42, ["plates", "bowls", "cup"]), (1.78, ["caddy", "tin", "jar"])):
        b.box("steel", (2.0, 0.025, 0.28), (-0.95, y - 0.0125, -1.24), bevel=0)
        for e in (-1.7, -0.2):
            b.beam("steel_dark", (e, y - 0.2, -1.38), (e, y - 0.03, -1.12), 0.022)
        VG.row(b, -1.9, 0.0, y, -1.24, g, names)
    # the menu
    b.box("timber_dark", (2.3, 1.0, 0.04), (0.1, 2.55, -1.37), bevel=0.01).box("black", (2.16, 0.86, 0.02), (0.1, 2.55, -1.345), bevel=0)
    for i, (w, n) in enumerate((("TEA", "3"), ("STEW", "11"), ("BUN", "4"), ("WASH", "6"))):
        b.text("paint_white", w, 0.13, (-0.86, 2.79 - 0.2 * i, -1.334), depth=0, align="l")
        b.text("paint_white", n, 0.13, (1.06, 2.79 - 0.2 * i, -1.334), depth=0, align="r")
        for k in range(12):
            b.box("paint_white", (0.012, 0.012, 0.002), (-0.1 + 0.075 * k, 2.8 - 0.2 * i, -1.334), bevel=0, color=0.6)
    for i in range(4):   # stools
        s = np.array([-1.6 + 1.05 * i, 0, 0.98])
        b.lathe("red", [(0.15, 0.66), (0.185, 0.68), (0.185, 0.73), (0.15, 0.755), (0, 0.76)], s, seg=20, crease=60)
        b.lathe("steel_bright", [(0.188, 0.675), (0.193, 0.675), (0.193, 0.69), (0.188, 0.69)], s, seg=20)
        b.lathe("steel_bright", [(0.2, 0), (0.2, 0.015), (0.04, 0.04), (0.028, 0.06), (0.028, 0.67)], s, seg=18)
        VG.torus(b, "steel_bright", 0.14, 0.009, s + [0, 0.27, 0], np.eye(3), 18, 6)
        for a in (0, 90, 180, 270):
            b.rod("steel_bright", s + [0, 0.27, 0], s + [0, 0.27, 0] + ry(a) @ np.array([0.14, 0, 0]), 0.007, 5)
    b.collide((4.6, 1.1, 0.74), (0, 0.55, 0.055)).collide((4.05, 0.92, 0.3), (0, 0.46, -1.24))
    m.merge(b, at(0, 0), q)


def inside(p):
    x, z = X0, Z0
    p.put("pr_workbench", (x + 2.6, F, z + 0.7)).put("pr_workbench", (x + 9.4, F, z + 0.7))
    p.point("term_repair", "terminal", (x + 3.2, F, z + 1.6), 1.8, label="Repair bench")
    p.put("pr_tool_cart_red", (x + 5.6, F, z + 0.6)).put("pr_tool_cart_teal", (x + 12.2, F, z + 0.6)).put("pr_locker", (x + 14.6, F, z + 0.45))
    p.put("pr_drum", (x + 0.7, F, z + 3)).put("pr_drum", (x + 0.7, F, z + 3.7)).put("hp_bucket", (x + 7.4, F, z + 4.4)).put("hp_toolbox", (x + 9.7, F, z + 8.0), 30)
    m = Mesh()  # a rover up on stands with its wheels off and its bonnet open, and a wall of tyres
    cx, cz = x + 6, z + 6.0
    rover(m, (cx, F, cz))
    m.collide((1.7, 1.9, 4.1), (cx, F + 0.95, cz))

    def tyre(at, r, lay=False):
        q = np.eye(3) if lay else rx(90)
        k = r - 0.022  # the foot of the tread
        m.lathe("rubber", [(r * 0.55, 0.02), (r * 0.6, 0), (r * 0.8, -0.006), (r * 0.93, 0.015), (k, 0.07), (k, 0.29), (r * 0.93, 0.345), (r * 0.8, 0.366), (r * 0.6, 0.36), (r * 0.55, 0.34), (r * 0.55, 0.02)], at, q, seg=36)
        for i in range(26):  # lugs, those of one side between those of the other
            for side in (0, 1):
                turn = ry(360 * (i + side / 2) / 26)
                m.box("rubber", (0.05, 0.15, 0.075), np.asarray(at) + q @ turn @ np.array([r - 0.025, 0.105 + 0.15 * side, 0]), q @ turn @ rx(18 - 36 * side), bevel=0, color=1.25, skip="-x")
        if not lay:  # its wheel: a dished disc with five nuts and a hub cap
            m.lathe("steel", [(r * 0.56, 0.33), (r * 0.5, 0.345), (r * 0.47, 0.3), (r * 0.3, 0.26), (r * 0.26, 0.29), (r * 0.12, 0.29)], at, q, seg=32)
            m.lathe("steel_dark", [(r * 0.13, 0.285), (r * 0.12, 0.33), (0, 0.34)], at, q, seg=20)
            for i in range(5):
                m.cyl("steel_bright", 0.014, 0.02, np.asarray(at) + q @ ry(72 * i) @ np.array([r * 0.2, 0.3, 0]), q, seg=6)
    for i in range(4):
        tyre((x + 13.8, F + 0.36 * i, z + 9.6), 0.6, True)
        if i < 3:
            tyre((x + 14.9, F + 0.36 * i, z + 8.6), 0.6, True)
    m.collide((2.3, 1.45, 2.2), (x + 14.4, F + 0.72, z + 9.1))
    for i in range(3):
        tyre((x + 12.1 + 1.25 * i, F + 2.5, z + 0.25), 0.55)
    cafe(m, x, z)
    p.own_mesh("garage_gear", m)
    p.put("hp_table", (x + 25.8, F, z + 1.9)).put("hp_stove", (x + 27.1, F, z + 4.2 - 0.1), -90)
    p.point("term_cafe", "terminal", (x + 23.4, F, z + 5.2), 2.0, label="Cafe counter")
    p.put("hp_counter", (x + 18.0, F, z + 2.9), 0)
    p.point("term_shop", "terminal", (x + 18.0, F, z + 4.2), 1.8, label="Parts counter")
    p.put("hp_job_board_garage", (x + 18.2, F, z + 11.6), 180)
    p.point("term_jobs", "terminal", (x + 18.2, F, z + 10.5), 1.6, label="Job board")
    p.spawn("npc_cafe", (x + 20.95, F, z + 1.8), -90)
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
    rocks(p, "oru", [(-50, 20), (-44, 36), (46, 6), (48, 30), (40, 46), (-24, -34), (30, -34), (-52, -24)], 3, (0.6, 2.0))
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
