"""The Harrow refinery: pad, works house, furnace floor and a pier, on bare grey rock.

Yard is y=0, room and furnace floors are at F, the pier is at G. South (+Z) is the pad side.
The spots pier, furnace_floor and bunkhouse match data/characters/setting/places.ron.
Nothing in the game opens it yet: it is built and checked ahead of its step.
"""
import math

import numpy as np

from ..kit.mesh import Mesh, catenary, rx, ry, smooth_path
from ..kit.place import Place
from ..kits.harrow import KIT, OLD, YEL, bake
from ..kits.station import KIT as STATION

F, G = 1.2, 5.2
X0 = -36.0  # west end of the works house
PAD = (22.0, 36.0, 48.0, 44.0)  # centre x, z and size
FURNACES = (2.0, 19.0, 36.0)
FZ = -10.0
WARM = "#FFC98A"

# Works house, one letter per 4 m cell. Rows run north to south, columns west to east.
PLAN = ["BBWWWKK",
        "BBWWWKK",
        "CCCCCCC",
        "MMMSSL.",
        "MMMSS.."]
FLOOR = {"B": "hw_floor_plate", "M": "hw_floor_plate", "C": "hw_floor_walk"}
# (column, row, side) -> piece, or (piece, door name)
OPEN = {(1, 2, "n"): ("hw_wall_door", "door_bunks"), (3, 2, "n"): "hw_wall_open", (5, 2, "n"): ("hw_wall_door", "door_control"),
        (1, 2, "s"): "hw_wall_open", (3, 2, "s"): ("hw_wall_door", "door_stores"), (5, 2, "s"): ("hw_wall_door", "door_lock_in"),
        (5, 3, "s"): ("hw_wall_door", "door_lock_out"), (6, 2, "e"): ("hw_wall_door", "door_furnace"),
        (6, 0, "e"): "hw_wall_window", (6, 1, "e"): "hw_wall_window", (0, 4, "s"): "hw_wall_window", (2, 4, "s"): "hw_wall_window",
        (0, 1, "w"): "hw_wall_window", (0, 3, "w"): "hw_wall_window"}
SIDES = {"n": (0, -1), "s": (0, 1), "w": (-1, 0), "e": (1, 0)}
INWARD = {"n": 0, "s": 180, "w": 90, "e": -90}  # yaw that turns a wall's front into the cell


def cell(i, j):
    return X0 + 2 + 4 * i, -8.0 + 4 * j


def room(i, j):
    return PLAN[j][i] if 0 <= j < len(PLAN) and 0 <= i < len(PLAN[0]) and PLAN[j][i] != "." else None


def house(p):
    posts, trim = set(), Mesh()
    for j in range(len(PLAN)):
        for i in range(len(PLAN[0])):
            r = room(i, j)
            if not r:
                continue
            x, z = cell(i, j)
            p.put(FLOOR.get(r, "hw_floor_grate"), (x, F, z))
            p.put("hw_ceiling_duct" if r == "C" else "hw_ceiling", (x, G, z))
            p.put("hw_roof", (x, G + 0.45, z))
            for s, (di, dj) in SIDES.items():
                o = room(i + di, j + dj)
                if o == r or (o and r != "C" and (o == "C" or s in "ne")):
                    continue  # same room, or the neighbour builds this wall
                at = (x + 2 * di, F, z + 2 * dj)
                yaw = INWARD[s]
                spec = OPEN.get((i, j, s))
                piece, door = spec if isinstance(spec, tuple) else (spec, None)
                if not piece:
                    piece = {"n": "hw_wall_pipes", "s": "hw_wall_gear"}.get(s, "hw_wall") if r == "C" else "hw_wall_grey" if r in "BM" else "hw_wall"
                p.put(piece, at, yaw)
                if door:
                    along = (1.45, 0, 0) if dj else (0, 0, 1.45)
                    p.moving(door, "door", KIT.pieces["hw_door_leaf"], at, along, 0.9, yaw=yaw, radius=2.2)
                for q in (-2, 2):
                    posts.add((x + 2 * di + q * abs(dj), z + 2 * dj + q * abs(di)))
                if not o:
                    p.put("hw_skirt", at, yaw + 180)
                    size = (4.36, 0.62, 0.36) if dj else (0.36, 0.62, 4.36)
                    trim.box("yellow", size, (at[0], G + 0.25, at[2]), bevel=0.03, color=OLD)
    for x, z in sorted(posts):
        p.put("hw_post", (x, F, z))
    # things on the roof
    for x, z, s in ((-33, 6, (2.4, 1.3, 1.8)), (-20, -5, (3, 1.6, 2.4)), (-12, -6.5, (1.8, 1.1, 1.8)), (-26, 0.4, (1.4, 0.9, 1.4))):
        trim.box("steel_dark", s, (x, G + 0.45 + s[1] / 2, z), bevel=0.06, solid=True)
        trim.box("wall_panel_dark", (s[0] * 0.8, 0.1, s[2] * 0.8), (x, G + 0.5 + s[1], z), bevel=0.02)
    for z, r, c in ((-1.0, 0.3, "steel"), (1.2, 0.18, "rust"), (1.7, 0.14, "red")):
        trim.rod(c, (-36, G + 0.95, z), (-8.4, G + 0.95, z), r, seg=12)
        for x in range(-34, -8, 5):
            trim.box("steel_dark", (0.14, 0.6, 0.3), (x, G + 0.7, z), bevel=0)
    trim.box("black", (6.4, 1.25, 0.12), (-20, G + 1.35, 10.1), bevel=0.02)
    for x in (-22.6, -17.4):
        trim.box("steel_dark", (0.12, 1.6, 0.12), (x, G + 1.0, 10.0), bevel=0)
    trim.text("yellow", "HARROW", 0.8, (-20, G + 0.95, 10.165), depth=0.03, color=YEL, track=0.35)
    trim.text("yellow", "REFINERY", 0.4, (-14, F + 3.05, 6.2), depth=0.02, color=YEL, track=0.25)
    p.own_mesh("house_trim", trim)


def furnish(p):
    # mess, with the job board
    for x in (-33.0, -28.6):
        p.put("hp_table", (x, F, 6.6), 90)
    p.put("hp_stove", (-24.9, F, 8.9), -135)
    p.put("hp_job_board", (-30, F, 9.8), 180)
    p.point("term_jobs", "terminal", (-30, F, 8.9), 1.8, label="Job board")
    p.put("pr_locker", (-35.4, F, 8.8), 90)
    p.put("hp_bucket", (-25.0, F, 3.0))
    # stores
    p.put("hp_counter", (-19.6, F, 7.6), 180)
    p.point("term_shop", "terminal", (-19.6, F, 6.5), 1.8, label="Stores")
    p.put("pr_drum", (-23.3, F, 9.1)).put("pr_drum", (-23.2, F, 8.4))
    p.put("pr_crate_orange", (-17.0, F, 3.0), 8, scale=0.8)
    # lock
    p.put("pr_locker", (-12.45, F, 4.6), -90)
    p.put("hp_extinguisher", (-15.6, F, 5.4), 40)
    # corridor
    p.put("hp_toolbox", (-25.2, F, 0.9), 14)
    p.put("hp_bucket", (-18.4, F, 1.0), 40)
    p.put("hp_extinguisher", (-10.6, F, 1.15), -80)
    p.put("hp_extinguisher", (-33.6, F, 1.15), 100)
    # bunks
    for n, (x, z, yaw, ux, uz) in enumerate(((-34.4, -9.3, 0, -34.4, -8.4), (-30.9, -9.3, 0, -30.9, -8.4),
                                            (-35.3, -5.4, 90, -34.4, -5.4), (-28.7, -6.2, -90, -29.6, -6.2))):
        p.put("hp_bunk", (x, F, z), yaw)
        p.point(f"bed_{n + 1}", "bed", (ux, F, uz), 1.4, yaw, label="Bunk")
    p.put("pr_locker", (-33.2, F, -2.45), 180)
    # workshop
    for x in (-25.8, -18.6):
        p.put("pr_workbench", (x, F, -9.35))
    p.point("term_repair", "terminal", (-25.1, F, -8.5), 1.8, label="Repair bench")
    p.put("pr_tool_cart_red", (-23.4, F, -9.4)).put("pr_tool_cart_yellow", (-16.6, F, -6.4), -90)
    p.put("hp_ingots", (-27.0, F, -4.2), 90).put("pr_drum", (-16.7, F, -3.0)).put("pr_drum", (-17.4, F, -2.8))
    p.put("hp_toolbox", (-21.4, F, -8.9), 30)
    part = Mesh()  # a pump stripped down on a stand
    part.box("yellow", (1.7, 0.12, 1.0), (0, 0.6, 0), color=YEL)
    for x in (-0.75, 0.75):
        for z in (-0.4, 0.4):
            part.box("yellow", (0.1, 0.56, 0.1), (x, 0.28, z), color=YEL)
    part.rod("blue_grey", (-0.7, 1.05, 0), (0.25, 1.05, 0), 0.36, seg=20, caps=True)
    for x in (-0.68, -0.2, 0.25):
        part.rod("steel_dark", (x - 0.04, 1.05, 0), (x + 0.04, 1.05, 0), 0.43, seg=20, caps=True)
    part.rod("steel_bright", (0.25, 1.05, 0), (0.95, 1.05, 0), 0.07, seg=12, caps=True)
    part.collide((1.7, 1.45, 1.0), (0, 0.72, 0))
    p.own_mesh("pump_stand", Mesh().merge(part, (-21.6, F, -6.0), ry(24)))
    # control room
    p.put("hp_desk", (-12.4, F, -9.3))
    p.point("term_control", "terminal", (-12.4, F, -8.2), 1.8, label="Furnace control")
    p.put("pr_locker", (-15.4, F, -6.4), 90)


def rail(p, x0, x1, z0, z1, y, skip=()):
    """Rail along a straight edge; `skip` holds (from, to) gaps measured along it."""
    n = math.hypot(x1 - x0, z1 - z0)
    d = np.array([(x1 - x0) / n, 0, (z1 - z0) / n])
    cuts, at = [], 0.0
    for a, b in sorted(skip):
        cuts.append((at, a))
        at = b
    cuts.append((at, n))
    for a, b in cuts:
        k = max(1, round((b - a) / 4))
        for i in range(k if b - a > 0.05 else 0):
            c = a + (b - a) * (i + 0.5) / k
            p.put("hx_rail_4", np.array([x0, y, z0]) + d * c, yaw=math.degrees(math.atan2(-d[2], d[0])), scale=((b - a) / k / 4, 1, 1))


def furnace_floor(p):
    for i in range(13):
        for z in (0, 4, 8):
            p.put("hx_deck_4", (-6 + 4 * i, F, z))
    for i in range(14):
        for z in (-1.8, 4, 9.8):
            p.put("hx_leg_1", (min(max(-8 + 4 * i, -7.7), 43.8), 0, z))
    stairs = (6.0, 26.0)
    rail(p, -8, 44, 10, 10, F, [(s + 8 - 0.8, s + 8 + 0.8) for s in stairs])
    rail(p, -8, 44, -2, -2, F, [(s + 8 - 2, s + 8 + 2) for s in FURNACES])
    rail(p, -8, -8, 2.2, 10, F)
    rail(p, 44, 44, -2, 10, F)
    for s in stairs:
        p.put("hw_stair_1", (s, 0, 11.8))
    p.put("hw_stair_1", (-14, 0, 7.95))
    hearth = Mesh()
    for k, x in enumerate(FURNACES):
        p.put("hx_furnace", (x, F, FZ))
        hearth.slab("steel_dark", x - 2, x + 2, F - 0.2, F, -2.9, -2, bevel=0, solid=True)
        for s in (-1, 1):
            hearth.slab("yellow", x + s * 1.95 - 0.05, x + s * 1.95 + 0.05, F, F + 1.1, -2.9, -2, color=YEL, solid=True)
            hearth.box("yellow", (0.1, 0.012, 3.4), (x + s * 1.6, F + 0.006, 0), bevel=0, color=YEL)
        p.put("hp_ladle", (x, F, 0.2) if k != 1 else (x + 4.2, F, 1.0), 0 if k != 1 else 25)
        p.light((x, F + 1.5, -2.5), "#FF7A2A", 16.0, 14, spot=72, aim=(0, -0.25, 1), shadow=True, far=130)
        p.light((x, F + 13.6, FZ + 2.5), "#FF8A3A", 5.0, 14, far=400)
        p.light((x, 8.5, FZ + 9), "#FF8A3A", 3.0, 13, far=300)
    p.light((-6.2, 5.0, -5.5), "#FF8A3A", 4.0, 10, far=120)  # the furnace side seen from the control room
    for s in (-1, 1):  # the yellow square where ore is set down
        hearth.box("yellow", (4.2, 0.012, 0.14), (19, F + 0.006, 5.5 + s * 2.03), bevel=0, color=YEL)
        hearth.box("yellow", (0.14, 0.012, 3.92), (19 + s * 2.03, F + 0.006, 5.5), bevel=0, color=YEL)
    p.own_mesh("hearths", hearth)
    for i, x in enumerate((-4.5, -2.9, 9.4, 11.0, 28.0, 29.6)):
        p.put("hp_ingots", (x, F, 8.8 if i % 3 else 8.6), 90 if i % 2 else 0)
    p.put("hp_desk", (10.5, F, -1.2))
    p.point("term_tap", "terminal", (10.5, F, 0), 1.8, label="Tap a batch")
    p.put("hp_extinguisher", (13.2, F, -1.4)).put("hp_toolbox", (27.4, F, -1.2), 20).put("hp_bucket", (24.0, F, 9.0))
    # way up to the pier
    p.put("hw_stair_4", (42, F, 7.6))
    p.put("hx_deck_4", (42, G, 0))
    rail(p, 40, 44, -2, -2, G)
    rail(p, 40, 40, -2, 2, G)
    rail(p, 40, 44, 2, 2, G, [(1.2, 2.8)])
    for x, z in ((40.2, -1.8), (43.8, -1.8), (40.2, 1.8), (43.8, 1.8)):
        p.put("hx_leg_5", (x, 0, z), scale=(1, G / 5.1, 1))


def pier(p):
    x0, n, hoist = 44.0, 6, 50.0
    for i in range(n):
        p.put("hx_pier_12", (x0 + 6 + 12 * i, G, 0))
    for x in (57, 81, 105):
        p.put("hx_pylon", (x, G - 2.6, 0))
    end = x0 + 12 * n
    rail(p, x0, end, -2, -2, G)
    rail(p, x0, end, 2, 2, G, [(hoist - x0 - 1.5, hoist - x0 + 1.5)])
    rail(p, end, end, -2, 2, G)
    head = Mesh()  # clamps where a freighter ties up
    for s in (-1, 1):
        head.box("yellow", (1.0, 0.8, 0.8), (end + 0.7, G - 0.6, s * 1.5), color=YEL)
        head.box("rubber", (0.3, 1.4, 0.9), (end + 1.3, G - 0.6, s * 1.5), bevel=0.1)
        head.sphere("lamp_red", 0.16, (end, G + 1.3, s * 2), seg=8, rings=4)
    # hoist: guide mast, winch and wheel
    top = G + 4.2
    for x in (hoist - 1.6, hoist + 1.6):
        head.box("yellow", (0.22, top, 0.22), (x, top / 2, 5.4), bevel=0.01, color=YEL)
        head.beam("yellow", (x, top - 0.1, 5.4), (x, top - 0.1, 2.4), 0.2, color=YEL)
        head.collide((0.3, top, 0.3), (x, top / 2, 5.4))
    head.box("yellow", (3.4, 0.24, 0.24), (hoist, top, 5.4), color=YEL)
    head.box("steel_dark", (1.2, 0.7, 0.8), (hoist, top + 0.45, 5.2), bevel=0.05)
    head.rod("steel_bright", (hoist, 0.2, 5.25), (hoist, top, 5.25), 0.02)
    p.own_mesh("pier_head", head)
    lift = Mesh()
    lift.box("steel_dark", (3.0, 0.15, 3.0), (0, 0.075, 0), solid=True)
    lift.box("grating", (2.9, 0.01, 2.9), (0, 0.156, 0), bevel=0)
    for x in (-1.45, 1.45):
        lift.box("yellow", (0.08, 1.1, 3.0), (x, 0.65, 0), color=YEL)
        lift.collide((0.08, 1.1, 3.0), (x, 0.65, 0))
    lift.box("yellow", (3.0, 0.1, 0.1), (0, 1.15, 1.4), color=YEL)
    lift.collide((3.0, 1.1, 0.08), (0, 0.65, 1.45))
    p.moving("lift_hoist", "lift", lift, (hoist, 0.02, 3.65), (0, G - 0.17, 0), 7.0, radius=2.6)
    gate = Mesh()
    for y in (0.1, 0.6, 1.08):
        gate.box("yellow", (2.9, 0.07, 0.06), (0, y, 0), color=YEL)
    for x in (-1.4, 0, 1.4):
        gate.box("yellow", (0.06, 1.05, 0.06), (x, 0.55, 0), color=YEL)
    gate.box("red", (0.5, 0.3, 0.03), (0, 0.75, 0.04), bevel=0.01)
    gate.collide((2.95, 1.1, 0.08), (0, 0.55, 0))
    p.moving("door_hoist_gate", "door", gate, (hoist, G, 2.0), (0, 2.2, 0), 1.2, radius=2.2)
    g = np.random.default_rng(31)
    for i in range(24):  # crates waiting for the freighter, all on the north side
        x = 60 + 2.0 * i
        if i % 8 in (3, 4):
            continue
        c = ("orange", "white", "orange", "teal", "green")[g.integers(5)]
        p.put(f"pr_crate_{c}", (x, G, -1.1), g.random() * 8 - 4, tint=0.8)
        if g.random() < 0.55:
            p.put(f"pr_crate_{('orange', 'white')[g.integers(2)]}", (x, G + 1.25, -1.1), g.random() * 10 - 5, tint=0.7)
    p.put("hp_scale", (56, G, -0.4))
    p.point("term_scale", "terminal", (56, G, 0.8), 1.8, label="Public scale")
    p.point("bay_pier", "bay", (end - 2, G, 0.6), 2.5, label="Freighter clamp")
    for x in (52, 68, 84, 100, 114):
        lamp = np.array([x, G, 1.95])
        p.light(lamp + [0, 2.6, -0.2], WARM, 2.0, 9, far=200)
    posts = Mesh()
    for x in (52.5, 68, 84, 100, 114):
        posts.beam("steel_dark", (x, G, 2.0), (x, G + 2.9, 2.0), 0.09)
        posts.box("steel_dark", (0.3, 0.1, 0.6), (x, G + 2.9, 1.75), bevel=0.01)
        posts.box("lamp_warm", (0.22, 0.02, 0.46), (x, G + 2.84, 1.73), bevel=0)
    p.own_mesh("pier_lamps", posts)


def works(p):
    """The big shapes behind: scaffold blocks, chimneys, heat wall, tanks. Nobody walks here."""
    k = ("tank", "pipes", "cabin", "drums")
    rows = [(-18.2, [(-40, 5), (-32, 4), (-24, 3), (-16, 3)]), (-26.4, [(-40, 7), (-32, 7), (-24, 5), (-16, 6), (-8, 6), (0, 3), (8, 3), (16, 2)])]
    block = []
    for r, (z, cols) in enumerate(rows):
        for i, (x, n) in enumerate(cols):
            for y in range(n):
                c = k[(i * 3 + y * 2 + r + (i * y) % 3) % 4]
                block.append((f"hx_bay_{c}", (x, 6 * y, z), 180 if (i + y) % 2 else 0))
    p.own_mesh("scaffold", bake(block))
    p.own_mesh("chimneys", bake([(f"hx_chimney_{c}", (x, 0, z), 0) for c, x, z in (
        ("rust", -34, -34), ("white", -27, -34), ("rust", -10, -34), ("white", 6, -34), ("white", 12, -33))]))
    p.put("hx_radiator", (28, 0, -34))
    for i, c in enumerate(("white", "rust", "white")):
        p.put(f"hx_ball_{c}", (52 + 9 * i, 0, -13 - 2 * (i % 2)))
    p.own_mesh("back_pipes", bake([("hx_pipe_rack_8", (x, 0, -20.2), 0) for x in range(0, 49, 8)]))
    m = Mesh()  # flues gather into one main that feeds the heat wall
    m.rod("rust", (-4, F + 16.3, -19.4), (40, F + 16.3, -19.4), 1.15, seg=20, caps=True, color=0.85)
    for x in range(-3, 40, 4):
        m.rod("steel_dark", (x, F + 16.3, -19.4), (x + 0.2, F + 16.3, -19.4), 1.24, seg=20, caps=True)
    for x in (-3, 11, 27.5, 39):
        for z in (-20.6, -18.2):
            m.beam("yellow", (x, 0, z), (x, F + 15.2, z), 0.3, color=YEL)
        for y in range(0, 16, 4):
            m.beam("yellow", (x, y, -20.6), (x, y + 4, -18.2), 0.14, color=YEL)
        m.box("steel_dark", (0.4, 0.3, 3), (x, F + 15.1, -19.4), bevel=0)
        m.collide((0.4, 16, 2.8), (x, 8, -19.4))
    m.tube("white_panel", smooth_path([(28, F + 16.3, -19.4), (28, F + 16.3, -24), (28, F + 14.5, -28), (28, F + 14, -33)], 5), 0.9, seg=18, color=0.75)
    # cables from the scaffold to the masts
    for a, b in (((-44, 40, -22), (-52, 13, 14)), ((-12, 18, -14.3), (-7, 13, 13.4)), ((-36, 24, -14), (-52, 13, 14))):
        m.tube("rubber", catenary(a, b, 3.0, 14), 0.05, seg=5)
    p.own_mesh("flue_main", m)
    p.put("hx_conveyor", (-40, 0, 3.6))
    p.light((28, 14, -26), "#FF3A1C", 4.0, 30, far=600)
    for x, y, z in ((-30, 16, -13), (-18, 13, -13), (-40, 28, -13)):
        p.light((x, y, z), WARM, 4.0, 14, far=400)


def pad(p):
    cx, cz, w, d = PAD
    m = Mesh()
    m.slab("pad_slab", cx - w / 2, cx + w / 2, -0.4, 0.25, cz - d / 2, cz + d / 2, bevel=0, solid=True)
    for s in (-1, 1):
        m.box("steel_dark", (w + 0.4, 0.5, 0.2), (cx, 0.02, cz + s * (d / 2 + 0.1)), bevel=0)
        m.box("steel_dark", (0.2, 0.5, d), (cx + s * (w / 2 + 0.1), 0.02, cz), bevel=0)
        m.box("yellow", (w - 1.4, 0.006, 0.35), (cx, 0.256, cz + s * (d / 2 - 0.7)), bevel=0, color=YEL)
        m.box("yellow", (0.35, 0.006, d - 1.4), (cx + s * (w / 2 - 0.7), 0.256, cz), bevel=0, color=YEL)
    m.lathe("paint_white", [(15.4, 0.262), (15.0, 0.262)], (cx, 0, cz), seg=72)
    for i in range(12):
        m.lathe("yellow", [(9.0, 0.264), (8.6, 0.264)], (cx, 0, cz), ry(30 * i), seg=5, arc=20, color=YEL)
    m.text("paint_white", "1", 5.0, (cx, 0.26, cz + 2.5), rx(-90), depth=0.006)
    m.text("yellow", "HARROW", 2.0, (cx, 0.26, cz + 19.0), rx(-90), depth=0.006, color=YEL, track=0.3)
    for i in range(9):
        for s in (-1, 1):
            m.cyl("lamp_amber", 0.1, 0.05, (cx - 22 + 5.5 * i, 0.25, cz + s * (d / 2 - 0.35)), seg=8)
            m.cyl("lamp_amber", 0.1, 0.05, (cx + s * (w / 2 - 0.35), 0.25, cz - 20 + 5 * i), seg=8)
    m.tube("rubber", smooth_path([(-3.6, 0.3, 30.4), (-2.6, 0.32, 31.5), (0.5, 0.32, 30.6), (2.5, 0.32, 33), (5, 0.32, 32)]), 0.07)
    p.own_mesh("pad_1_deck", m)
    p.put("hp_fuel_pump", (-4.2, 0, 30), 90)
    p.point("term_fuel", "terminal", (-3.1, 0, 30), 2.0, label="Fuel pump")
    p.volume("pad_1", "pad", (cx, 15, cz), (w, 30, d))
    p.spawn("pad_1", (cx, 0.25, cz), 0)


def yard(p):
    m = Mesh()
    m.slab("concrete", -62, 84, -0.6, 0.0, -44, 64, bevel=0, color=0.36, skip="-y")
    p.own_mesh("yard", m, solid=False)
    p.collide((146, 1.0, 108), (11, -0.5, 10))
    g = np.random.default_rng(17)
    for i in range(7):
        p.put(f"hx_silo_{'white' if i % 3 else 'rust'}", (-32.5 + 3.4 * i, 0, 14.2 + 0.5 * (i % 2)))
    for x, z, w in ((-32, 21.0, 4), (-24, 20.6, -6), (54, 12, 88), (-9, 19.5, 84)):
        p.put("hx_cabin", (x, 0, z), w)
    for x, z, w in ((-46, 4, 90), (-46, 9, 82), (58, 20, 10), (-14, 27, 60)):
        p.put("hx_skip", (x, 0, z), w)
    p.own_mesh("masts", bake([("hx_mast", (x, 0, z), w) for x, z, w in (
        (-7, 13.4, 0), (-52, 14, 40), (50, 18, -30), (50, 54, -120), (-6, 54, 130))]))
    for x, z, ax, az in ((-7, 13.4, 6, 30), (50, 18, 30, 34), (-52, 14, -30, 6)):
        p.light((x, 13, z), "#E8EEFF", 30.0, 60, spot=50, aim=(ax - x, -13, az - z), shadow=True, far=600)
    spots = [(-18, 22), (-20, 26), (-36, 27), (-28, 30), (56, 28), (60, 34), (55, 40), (-10, 36), (-12, 42), (64, 8), (70, 6), (68, 14)]
    for i, (x, z) in enumerate(spots):
        for k in range(2 + int(g.integers(3))):
            c = ("orange", "white", "orange", "teal")[g.integers(4)]
            at = (x + 1.5 * (k % 2) + 0.2 * g.random(), 1.25 * (k // 3), z + 1.5 * (k // 2 % 2))
            p.put(f"pr_crate_{c}", at, g.random() * 14 - 7, tint=0.65 + 0.25 * g.random())
    for _ in range(46):
        x, z = -60 + 142 * g.random(), -42 + 104 * g.random()
        if (-48 < x < 80 and z < 12) or (-14 < x < 62 and z < 60) or (-38 < x < 0 and z < 34):
            continue
        s = 0.35 + 1.5 * g.random() ** 3
        p.put(f"hx_rock_{'abc'[g.integers(3)]}", (x, -0.1, z), 360 * g.random(), s)
    p.spawn("arrive_1", (20.0, 0, 13.0), 0)
    for i, x in enumerate((18.4, 21.6, 23.2)):
        p.spawn(f"arrive_{i + 2}", (x, 0, 13.0), 0)
    for n, x, y, z, w in (("stores", -19.6, F, 8.55, 0), ("control", -10.6, F, -7.4, 60), ("furnace", 13.6, F, 2.4, 40), ("mess", -31.6, F, 3.2, 180), ("pier", 74.0, G, 0.6, 90)):
        p.spawn(f"npc_{n}", (x, y, z), w)


def standin(p):
    """Rough grey ground round the yard for pictures only; the world draws the real Hale."""
    g = np.random.default_rng(2)
    w = [(g.normal(size=2) * s, g.random() * 6, a) for s, a in ((0.02, 5), (0.03, 3.5), (0.06, 1.4), (0.09, 0.9), (0.2, 0.35), (0.3, 0.25)) for _ in range(3)]

    def f(u, v):
        x, z = 11 + 520 * (u - 0.5), 10 + 520 * (v - 0.5)
        out = max(abs(x - 11) - 72, abs(z - 10) - 53, 0)
        e = min(out / 60, 1)
        return x, e * (sum(a * math.sin(k[0] * x + k[1] * z + q) for k, q, a in w) - 5) - 0.12, z
    m = Mesh()
    m.sheet("concrete", f, 90, 90, color=0.36, both=False)
    P, N, U, C, I = m.parts["concrete"][0]
    m.parts["concrete"][0] = (P, N * np.sign(np.median(N.reshape(-1, 3)[:, 1])), U, C, I)
    p.own_mesh("ground", m, group="standin_terrain", solid=False)


def lights(p):
    for j in range(len(PLAN)):
        for i in range(len(PLAN[0])):
            r = room(i, j)
            if r and (r in "CL" and i % 2 == 1 or r not in "CL" and (i + j) % 2 == 0):
                x, z = cell(i, j)
                p.light((x, G - 0.65, z), WARM, *((2.6, 7.5) if r in "CL" else (4.5, 9)), far=45)
    p.light((-14, F + 3, 6.9), WARM, 2.0, 7, far=150)
    p.probe((-22, F + 2, 0), (28.6, 4.4, 20.4), "#8A6A48", 0.35)
    lamps = Mesh()  # work lamps along the front of the furnace floor
    for x in (-4, 10.5, 27.5, 40):
        lamps.beam("steel_dark", (x, F, 9.95), (x, F + 4.2, 9.95), 0.1)
        lamps.beam("steel_dark", (x, F + 4.2, 9.95), (x, F + 4.4, 8.6), 0.08)
        lamps.box("steel_dark", (0.9, 0.12, 0.4), (x, F + 4.4, 8.5), bevel=0.02)
        lamps.box("lamp_warm", (0.8, 0.02, 0.32), (x, F + 4.33, 8.5), bevel=0)
        p.light((x, F + 4.1, 8.3), WARM, 5.0, 13, far=200)
    for x in (-22, -18):  # over the name board
        lamps.beam("steel_dark", (x, G + 2.0, 10.1), (x, G + 2.3, 11.0), 0.05)
        lamps.box("lamp_warm", (0.4, 0.06, 0.16), (x, G + 2.27, 11.0), bevel=0)
    p.light((-20, G + 2.0, 11.6), WARM, 3.0, 6, far=200)
    p.own_mesh("work_lamps", lamps)


def build():
    p = Place("harrow_refinery", [STATION, KIT])
    yard(p)
    pad(p)
    house(p)
    furnish(p)
    furnace_floor(p)
    pier(p)
    works(p)
    lights(p)
    standin(p)
    p.volume("interior_house", "interior", (-22, F + 2, 0), (28, 4, 20))
    p.volume("works_nofly", "nofly", (0, 20, -16), (96, 50, 50))
    p.volume("drop_pier", "job", (56, G + 1, -0.4), (2.6, 2, 2.6))
    p.volume("drop_furnace_floor", "job", (19, F + 1, 5.5), (4.2, 2, 4.2))
    p.volume("drop_bunkhouse", "job", (-32, F + 1, -4.8), (3, 2, 2))
    p.view("front", (-46, 34, 84), (12, 7, -14), 62)
    p.view("arrive", (24, 2.0, 40), (6, 9, -12), 78)
    p.view("floor", (-6.5, F + 1.7, 7.5), (30, F + 3, -5), 78)
    p.view("corridor", (-35.2, F + 1.65, 0.25), (-10, F + 1.3, 0), 72)
    p.view("mess", (-24.6, F + 1.7, 2.8), (-34, F + 1.0, 8.5), 80)
    p.view("stores", (-23.4, F + 1.65, 2.8), (-18.5, F + 1.3, 9), 78)
    p.view("bunks", (-28.7, F + 1.7, -2.8), (-35, F + 0.9, -9), 80)
    p.view("workshop", (-16.7, F + 1.7, -2.9), (-26, F + 0.9, -9), 80)
    p.view("control", (-15.2, F + 1.7, -3.0), (-8, F + 1.4, -8), 80)
    p.view("pier", (45, G + 1.7, 1.0), (100, G + 0.5, -0.8), 70)
    return p
