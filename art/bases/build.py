"""Writes the models of every base module, and the list of how they go together.

    pip install -r art/places/requirements.txt
    python -m art.bases.build        # a few seconds, from the repo root

Outputs client/assets/bases/bases.glb (the pieces) and bases.json (which pieces make up each module).
"""
import json
import math
import os
import re

import numpy as np

from art.places.kit.materials import MATERIALS, _m
from art.places.kit.mesh import I3, Mesh, rx, ry, rz, smooth_path
from art.places.kit.place import Kit, _r, quat

MATERIALS["film"] = _m("#D9E3DA", 0.2, 0.0, alpha=0.2, double=True)  # greenhouse sheet
MATERIALS["tent_cloth"] = _m("#B8653A", 0.9, 0.0)

from art.places.kits.harrow import KIT as HARROW, lattice  # noqa: E402
from art.places.kits.lantern import KIT as LANTERN  # noqa: E402
from . import shell  # noqa: E402
from .shell import BAND, C, TAN, hoop, plate, skin  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "../../client/assets/bases")
KIT = Kit("bases")
piece = KIT.piece
YEL = (0.80, 0.72, 0.46)


def pair(name, fn, far=0.0):
    """A piece and its lit part, which the game hides when the module has no power."""
    m, lit = Mesh(), Mesh()
    fn(m, lit)
    KIT.add(name, m, far)
    if lit.parts:
        KIT.add(name + "_lit", lit, far)


# ---------------------------------------------------------------- shells
for kind in ("drum", "vault"):
    for what in ("plain", "window", "door"):
        pair(f"{kind}_side_{what}", lambda m, lit: shell.side(m, lit, kind, what))
for what in ("plain", "window", "door"):
    pair(f"drum_end_{what}", lambda m, lit: shell.drum_end(m, lit, what))
for hand, h in ((1, "r"), (-1, "l")):
    for what in ("plain", "window", "door", "glass", "shutter"):
        pair(f"vault_end_{what}_{h}", lambda m, lit: shell.vault_end(m, lit, what, hand))
for what in ("plain", "door"):
    pair(f"glass_side_{what}", lambda m, lit: shell.glass_side(m, what))
shell.leaf(KIT.add("door_leaf", Mesh()))
shell.shutter(KIT.add("shutter_leaf", Mesh()))


def strip(lit, m, x, y, l=3.2, mat="lamp_cool"):
    m.box("steel_dark", (0.24, 0.07, l + 0.1), (x, y + 0.05, 0), bevel=0.01)
    lit.box(mat, (0.13, 0.04, l), (x, y, 0), bevel=0.01, color=0.55)


@piece()
def drum_floor(m):
    m.box("steel_dark", (3.66, 0.06, C), (0, -0.03, 0), bevel=0, color=1.3)
    m.box("grating", (1.0, 0.02, C), (0, 0.005, 0), bevel=0)
    m.collide((3.7, 0.2, C), (0, -0.1, 0))


def vault_floor(m, lit):
    m.box("steel_dark", (9.3, 0.08, C), (0, -0.04, 0), bevel=0, color=1.25)
    for x in (-2.5, 2.5):
        m.box("grating", (1.2, 0.02, C), (x, 0.005, 0), bevel=0)
    m.box("steel_dark", (9.3, 0.08, C), (0, -0.28, 0), bevel=0)
    m.collide((9.4, 0.3, C), (0, -0.15, 0))


pair("vault_floor", vault_floor)
pair("drum_lamp", lambda m, lit: strip(lit, m, 0, 3.42, mat="lamp_warm"))
pair("vault_lamp", lambda m, lit: [strip(lit, m, x, 4.05) for x in (-1.9, 1.9)] and None)


@piece()
def saddle(m):
    """Cradle under a drum, where its legs meet it."""
    a = np.radians(np.linspace(205, 335, 12))
    m.tube("steel_dark", np.column_stack([2.47 * np.cos(a), 1.35 + 2.47 * np.sin(a), 0 * a]), 0.1, seg=6)
    for s in (-1, 1):
        m.beam("steel_dark", (s * 1.75, -0.35, 0), (s * 1.35, -1.25, 0), 0.16)
    m.beam("steel_dark", (-1.5, -1.12, 0), (1.5, -1.12, 0), 0.12)


@piece()
def leg(m):
    """One metre of leg, hanging from y=0. The game stretches it down to the ground."""
    m.box("steel_dark", (0.17, 1.0, 0.17), (0, -0.5, 0), bevel=0, color=1.15)
    m.box("steel", (0.1, 1.0, 0.24), (0, -0.5, 0), bevel=0, color=(0.6, 0.52, 0.45))


@piece()
def foot(m):
    m.box("steel_dark", (0.5, 0.09, 0.5), (0, 0.0, 0), bevel=0.02)
    m.cyl("steel", 0.13, 0.25, (0, 0, 0), seg=8, color=(0.7, 0.6, 0.5))


@piece()
def brace(m):
    """Crossed ties one metre high and one metre wide, hanging from y=0. The game stretches them."""
    for a, b in (((-0.5, 0, 0), (0.5, -1, 0)), ((-0.5, -1, 0), (0.5, 0, 0))):
        d = np.subtract(b, a)
        m.sheet("steel_dark", lambda u, v: np.add(a, d * u) + [0.012 * (v - 0.5), 0.012 * (v - 0.5), 0], 1, 1, color=1.2)


@piece()
def pole(m):
    """One metre of round tower base, hanging from y=0."""
    m.cyl("wall_panel", 0.42, 1.0, (0, -1, 0), seg=16, color=TAN)


@piece()
def site(m):
    """What lies on the floor while something is being built: strapped panels on bearers, and two trestles."""
    for z in (-0.7, 0.7):
        m.box("steel_dark", (1.3, 0.1, 0.1), (0, 0.05, z), bevel=0)
    for i in range(5):
        m.box("wall_panel", (1.2, 0.07, 1.9), (0.02 * (i % 2), 0.14 + 0.08 * i, 0.03 * (i % 3)), color=TAN, bevel=0.01)
    for z in (-0.55, 0.55):
        m.box("yellow", (1.26, 0.43, 0.05), (0.01, 0.31, z), bevel=0)
    m.collide((1.3, 0.52, 1.96), (0.01, 0.26, 0.03))
    for s in (-1, 1):
        for z in (-0.6, 0.6):
            for x in (-0.22, 0.22):
                m.rod("yellow", (s * 1.5 + x, 0, z), (s * 1.5, 0.9, z), 0.02, seg=6)
        m.box("steel", (0.09, 0.09, 1.7), (s * 1.5, 0.93, 0), bevel=0.01)
        m.collide((0.5, 0.95, 1.7), (s * 1.5, 0.48, 0))


@piece()
def step(m):
    """One tread, 0.2 m up and 0.28 m along +Z from the one below."""
    m.box("grating", (1.2, 0.03, 0.3), (0, -0.015, 0), bevel=0)
    m.box("steel_dark", (1.24, 0.05, 0.04), (0, -0.025, -0.15), bevel=0)
    q = rx(-math.degrees(math.atan2(0.2, 0.28)))
    for s in (-1, 1):
        m.box("yellow", (0.05, 0.2, 0.35), (s * 0.64, -0.05, 0), q, bevel=0, color=0.8)
        m.box("yellow", (0.045, 0.045, 0.35), (s * 0.64, 0.95, 0), q, bevel=0, color=0.8)
    m.collide((1.3, 0.2, 0.3), (0, -0.1, 0))


@piece()
def step_post(m):
    for s in (-1, 1):
        m.rod("yellow", (s * 0.64, -0.05, 0), (s * 0.64, 0.95, 0), 0.02, seg=6, color=0.8)


@piece()
def porch(m):
    """The landing outside a front door, 1.4 m deep, its back edge at z=0."""
    m.box("grating", (1.7, 0.03, 1.4), (0, -0.015, -0.7), bevel=0)
    for s in (-1, 1):
        m.box("yellow", (0.06, 0.18, 1.4), (s * 0.85, -0.09, -0.7), bevel=0, color=0.8)
        m.rod("yellow", (s * 0.85, 0.95, 0), (s * 0.85, 0.95, -1.38), 0.022, seg=6, color=0.8)
        for z in (-0.7, -1.38):
            m.rod("yellow", (s * 0.85, 0, z), (s * 0.85, 0.95, z), 0.02, seg=6, color=0.8)
        m.collide((0.06, 1.0, 1.4), (s * 0.85, 0.5, -0.7))
    m.collide((1.7, 0.2, 1.4), (0, -0.1, -0.7))


@piece()
def ladder(m):
    """Half a metre of ladder, for a door with no room for stairs."""
    for s in (-1, 1):
        m.rod("yellow", (s * 0.24, -0.5, -0.12), (s * 0.24, 0, -0.12), 0.022, seg=6, color=0.8)
    for y in (-0.42, -0.17):
        m.rod("steel", (-0.24, y, -0.12), (0.24, y, -0.12), 0.016, seg=6)


# The plate under it reaches the door frame, for a tent has no wall above that.
pair("door_lamp", lambda m, lit: (m.box("steel_dark", (0.5, 0.12, 0.18), (0, 2.75, 0.02), bevel=0.02), m.box("steel_dark", (0.42, 0.22, 0.05), (0, 2.66, 0.06), bevel=0),
                                  lit.box("lamp_warm", (0.4, 0.04, 0.1), (0, 2.68, 0.0), bevel=0.01), None)[-1])


def yard_lamp(m, lit):
    """Lamp on a pole, 5 m."""
    m.cyl("steel_dark", 0.05, 5.0, r2=0.035, seg=8)
    m.box("steel_dark", (0.65, 0.07, 0.2), (0, 5.02, -0.1), bevel=0.01)
    lit.box("lamp_cool", (0.58, 0.03, 0.14), (0, 4.975, -0.1), bevel=0)


pair("yard_lamp", yard_lamp)


# ---------------------------------------------------------------- things added on top at higher levels
@piece()
def drum_belt(m):
    """Ceramic plating over one bay of a drum."""
    for z0, z1 in ((-2.35, -0.15), (0.15, 2.35)):
        for s in (1, -1):
            p = shell.OUTER["drum"] * [s, 1]
            skin(m, "ceramic_bone", p[::s], z0, z1, color=(0.86, 0.8, 0.72), lift=0.05, low=2.35)


@piece()
def vault_belt(m):
    for z0, z1 in ((-2.35, -0.15), (0.15, 2.35)):
        for s in (1, -1):
            p = shell.OUTER["vault"] * [s, 1]
            skin(m, "ceramic_bone", p[::s], z0, z1, color=(0.86, 0.8, 0.72), lift=0.05, low=2.6)


@piece()
def roof_unit(m):
    """Air plant that sits on a crown at y=0."""
    m.box("wall_panel", (1.5, 0.75, 2.2), (0, 0.25, 0), bevel=0.05, color=TAN)
    for z in (-0.55, 0.55):
        m.lathe("steel_dark", [(0.38, 0), (0.44, 0), (0.44, 0.08), (0.38, 0.08)], (0, 0.62, z), seg=20)
        m.cyl("black", 0.38, 0.03, (0, 0.62, z), seg=20)
        for k in range(4):
            m.box("steel", (0.36, 0.015, 0.1), ry(90 * k) @ np.array([0.19, 0, 0]) + [0, 0.67, z], ry(90 * k) @ rx(20), bevel=0)
    for i in range(6):
        m.box("steel_dark", (0.03, 0.05, 1.9), (0.76, 0.05 + 0.09 * i, 0), bevel=0)


@piece()
def roof_pipe(m):
    """Pipe that runs along a roof and back in."""
    m.tube("steel", smooth_path([(0, -0.1, -3), (0, 0.55, -3), (0, 0.6, -2.7), (0, 0.6, 2.7), (0, 0.55, 3), (0, -0.1, 3)], 5), 0.09, seg=10, color=BAND)
    for z in (-1.4, 1.4):
        m.box("steel_dark", (0.3, 0.6, 0.06), (0, 0.25, z), bevel=0)


def aerial(m, lit):
    m.cyl("steel_dark", 0.045, 2.6, seg=6, r2=0.02)
    for y, w in ((1.5, 0.7), (1.9, 0.5), (2.2, 0.35)):
        m.rod("steel", (-w / 2, y, 0), (w / 2, y, 0), 0.012, seg=5)
    m.lathe("wall_panel", [(0, 0), (0.25, 0.04), (0.5, 0.17), (0.5, 0.19), (0.25, 0.07), (0, 0.03)], (0.25, 0.8, 0), rz(-50), seg=20, color=TAN)
    m.rod("steel", (0.25, 0.8, 0), (0.62, 1.1, 0), 0.015, seg=5)
    lit.sphere("lamp_red", 0.05, (0, 2.62, 0), seg=8, rings=4)


pair("aerial", aerial)


@piece()
def vent(m):
    m.cyl("steel", 0.28, 0.62, (0, -0.12, 0), seg=14, color=BAND)
    m.lathe("steel_dark", [(0.42, 0), (0.42, 0.1), (0, 0.28)], (0, 0.55, 0), seg=14)


# ---------------------------------------------------------------- inside
def reuse(name, kit, old, turn=0.0, scale=1.0, at=(0, 0, 0)):
    KIT.add(name, Mesh().merge(kit.pieces[old], at, ry(turn), scale), 60)


reuse("in_bunk", HARROW, "hp_bunk", -90)  # along Z, open to +X
reuse("in_stove", HARROW, "hp_stove", 90)
reuse("in_toolbox", HARROW, "hp_toolbox", 90)
for c in ("lettuce", "tomato", "wheat", "berry", "chard", "bean"):
    KIT.add("crop_" + c, Mesh().merge(LANTERN.pieces["lg_bed_" + c], (0, 0, 0), ry(90), (0.68, 1, 1)), 150)


@piece(far=60)
def in_galley(m):
    """Sink, hob and cupboards, 2.4 m along Z, back to -X."""
    m.box("white_panel", (0.6, 0.86, 2.4), (0, 0.43, 0), bevel=0.02, color=(0.9, 0.86, 0.8))
    m.box("timber_pale", (0.66, 0.05, 2.46), (0.02, 0.89, 0), bevel=0.012)
    m.box("steel_bright", (0.4, 0.02, 0.5), (0, 0.92, -0.7), bevel=0.005)
    m.box("black", (0.34, 0.03, 0.42), (0, 0.915, -0.7), bevel=0.0)
    m.tube("steel_bright", smooth_path([(-0.24, 0.9, -0.7), (-0.24, 1.2, -0.7), (-0.05, 1.25, -0.7), (-0.05, 1.15, -0.7)], 4), 0.014, seg=6)
    m.box("black", (0.46, 0.02, 0.6), (0, 0.925, 0.65), bevel=0.004)
    for z in (0.5, 0.8):
        m.lathe("steel", [(0.07, 0), (0.1, 0), (0.1, 0.012), (0.07, 0.012)], (0, 0.935, z), seg=14)
    m.lathe("red", [(0, 0), (0.1, 0), (0.12, 0.1), (0.1, 0.16), (0.03, 0.18)], (0, 0.95, 0.8), seg=16)
    for i in range(4):
        m.box("steel_dark", (0.02, 0.6, 0.02), (0.31, 0.46, -0.88 + 0.6 * i), bevel=0)
    for i, c in enumerate(("teal", "white", "orange", "white")):
        m.cyl(c, 0.04, 0.1, (-0.12, 0.915, -0.2 + 0.13 * i), seg=10)
    m.collide((0.7, 0.95, 2.4), (0, 0.47, 0))


@piece(far=60)
def in_table(m):
    """Fold-down table for two, with stools. Against a wall at -X."""
    m.box("timber_pale", (0.8, 0.045, 1.1), (0.05, 0.76, 0), bevel=0.012)
    m.box("steel_dark", (0.06, 0.74, 0.06), (0.35, 0.37, 0), bevel=0)
    for z in (-0.85, 0.85):
        m.cyl("leather", 0.19, 0.07, (0.05, 0.44, z), seg=16, bevel=0.02)
        m.cyl("steel_dark", 0.03, 0.44, (0.05, 0, z), seg=8)
        m.cyl("steel_dark", 0.17, 0.02, (0.05, 0, z), seg=14)
    m.box("linen", (0.28, 0.012, 0.36), (0.1, 0.79, 0.25), ry(12), bevel=0)
    m.cyl("teal", 0.042, 0.1, (0.2, 0.78, -0.25), seg=12)
    m.collide((0.9, 0.8, 1.1), (0.05, 0.4, 0))


@piece(far=60)
def in_lockers(m):
    for i, c in enumerate(("teal", "blue_grey", "yellow")):
        m.box(c, (0.5, 1.9, 0.58), (0, 0.98, -0.6 + 0.6 * i), bevel=0.02, color=0.9)
        m.box("black", (0.01, 0.02, 0.3), (0.252, 1.6, -0.6 + 0.6 * i), bevel=0)
        m.rod("steel_bright", (0.27, 0.9, -0.4 + 0.6 * i), (0.27, 1.1, -0.4 + 0.6 * i), 0.012, seg=5)
    m.collide((0.55, 1.95, 1.8), (0, 0.98, 0))


def rack(name, goods, seed):
    m = KIT.add(name, Mesh(), 90)
    g = np.random.default_rng(seed)
    L, W = 3.0, 0.9
    for x in (-W / 2, W / 2):
        for z in (-L / 2, 0, L / 2):
            m.box("yellow", (0.07, 2.5, 0.07), (x, 1.25, z), bevel=0, color=YEL)
    for y in (0.12, 0.95, 1.75):
        m.box("steel_dark", (W, 0.05, L), (0, y, 0), bevel=0)
        z = -L / 2 + 0.12
        while z < L / 2 - 0.5 and goods:
            w, h = 0.35 + 0.4 * g.random(), 0.3 + 0.35 * g.random()
            if z + w > L / 2:
                break
            c = ("wall_panel", "steel_dark", "orange_panel", "teal", "blue_grey", "yellow")[g.integers(6)]
            if g.random() < 0.8:
                m.box(c, (0.66, h, w), (0, y + 0.025 + h / 2, z + w / 2), bevel=0.03, color=0.9)
                m.box("black", (0.68, 0.04, w * 0.5), (0, y + h * 0.7, z + w / 2), bevel=0)
            z += w + 0.08
    m.collide((W, 2.5, L), (0, 1.25, 0))


rack("rack_full", True, 4)
rack("rack_mixed", True, 9)
rack("rack_bare", False, 0)


@piece(far=90)
def in_bench(m):
    """Workbench 3 m along Z, its back to -X: vice, tool board and a lamp."""
    m.box("timber", (0.85, 0.08, 3.0), (0, 0.9, 0), bevel=0.015)
    for z in (-1.35, 0, 1.35):
        m.box("steel_dark", (0.75, 0.86, 0.08), (0, 0.43, z), bevel=0)
    m.box("steel_dark", (0.7, 0.04, 2.9), (0, 0.3, 0), bevel=0)
    m.box("wall_panel_dark", (0.04, 0.9, 2.9), (-0.42, 1.5, 0), bevel=0.01)
    g = np.random.default_rng(5)
    for i in range(13):
        z, l = -1.3 + 0.21 * i, 0.18 + 0.3 * g.random()
        m.box(("steel", "steel_dark", "red", "yellow")[g.integers(4)], (0.03, l, 0.05), (-0.38, 1.8 - l / 2, z), bevel=0.008)
    m.box("blue_grey", (0.2, 0.18, 0.3), (0.25, 1.03, -1.0), bevel=0.03)
    m.box("steel", (0.14, 0.1, 0.05), (0.25, 1.14, -1.12), bevel=0.01)
    m.box("steel", (0.14, 0.1, 0.05), (0.25, 1.14, -1.0), bevel=0.01)
    m.rod("steel_bright", (0.12, 1.02, -1.2), (0.4, 1.02, -1.2), 0.012, seg=5)
    m.box("rubber", (0.6, 0.01, 1.2), (0.02, 0.945, 0.1), bevel=0)
    m.rod("steel", (-0.3, 0.99, 0.35), (0.1, 0.99, -0.3), 0.022, seg=8)
    m.box("steel_dark", (0.12, 0.08, 0.3), (0.05, 0.98, -0.2), ry(30), bevel=0.01)
    m.box("teal", (0.35, 0.3, 0.5), (-0.1, 1.09, 1.1), bevel=0.02)
    m.collide((0.9, 1.0, 3.0), (0, 0.5, 0))


@piece(far=90)
def in_press(m):
    """Forming press for plate, 2.4 m tall."""
    m.box("yellow", (1.1, 0.7, 1.3), (0, 0.35, 0), bevel=0.04, color=YEL)
    for z in (-0.55, 0.55):
        m.box("yellow", (0.5, 1.9, 0.2), (0, 1.5, z), bevel=0.03, color=YEL)
    m.box("yellow", (0.8, 0.55, 1.35), (0, 2.25, 0), bevel=0.04, color=YEL)
    m.cyl("steel_bright", 0.16, 0.7, (0, 1.3, 0), seg=16)
    m.box("steel", (0.6, 0.14, 0.7), (0, 1.28, 0), bevel=0.01)
    m.box("steel_dark", (0.8, 0.12, 0.8), (0, 0.76, 0), bevel=0.01)
    m.box("steel_dark", (0.2, 0.4, 0.3), (0.5, 1.3, 0.75), bevel=0.02)
    m.collide((1.1, 2.5, 1.4), (0, 1.25, 0))


def in_lathe(m, lit):
    """Cutting machine behind glass, for ship parts."""
    m.box("wall_panel", (1.1, 0.9, 2.3), (0, 0.45, 0), bevel=0.03, color=(0.8, 0.82, 0.82))
    m.box("wall_panel", (1.1, 1.0, 0.7), (0, 1.35, -0.8), bevel=0.03, color=(0.8, 0.82, 0.82))
    m.box("glass", (0.9, 0.9, 1.5), (0, 1.32, 0.35), bevel=0)
    m.box("wall_panel", (1.1, 0.08, 1.6), (0, 1.82, 0.35), bevel=0.01, color=(0.8, 0.82, 0.82))
    m.rod("steel_bright", (0, 1.2, -0.45), (0, 1.2, 0.7), 0.12, seg=14)
    m.box("steel_dark", (0.3, 0.3, 0.2), (0.2, 1.3, 0.3), bevel=0.02)
    lit.box("screen_lit", (0.02, 0.32, 0.42), (0.56, 1.45, -0.8), bevel=0)
    m.collide((1.1, 1.9, 2.3), (0, 0.95, 0))


pair("in_lathe", in_lathe, 90)


@piece(far=90)
def in_hoist(m):
    """Travelling hoist on two roof rails, 10 m along Z."""
    for x in (-2.2, 2.2):
        m.box("yellow", (0.14, 0.24, 14.4), (x, 3.85, 0), bevel=0, color=YEL)
    m.box("yellow", (4.6, 0.26, 0.22), (0, 3.62, 1.2), bevel=0.01, color=YEL)
    m.box("steel_dark", (0.5, 0.36, 0.44), (0.4, 3.36, 1.2), bevel=0.03)
    m.rod("steel", (0.4, 2.4, 1.2), (0.4, 3.2, 1.2), 0.018, seg=6)
    m.tube("steel", smooth_path([(0.4, 2.45, 1.2), (0.4, 2.3, 1.2), (0.5, 2.2, 1.2), (0.42, 2.1, 1.2), (0.33, 2.2, 1.2)], 4), 0.025, seg=6)


@piece()
def ramp(m):
    """A metre of drive-up ramp 7.2 m wide, falling away along -Z from y=0. The game tilts and repeats it."""
    m.box("grating", (7.0, 0.04, 1.0), (0, -0.02, -0.5), bevel=0)
    for x in (-3.5, -1.75, 0, 1.75, 3.5):
        m.box("steel_dark", (0.12, 0.2, 1.0), (x, -0.13, -0.5), bevel=0)
    for s in (-1, 1):
        m.box("yellow", (0.14, 0.16, 1.0), (s * 3.5, 0.06, -0.5), bevel=0, color=YEL)
    m.collide((7.2, 0.2, 1.0), (0, -0.1, -0.5))


# ---------------------------------------------------------------- open modules
def deck(m, w, d, mat="grating"):
    m.box(mat, (w, 0.04, d), (0, -0.02, 0), bevel=0)
    for s in (-1, 1):
        m.box("steel_dark", (w, 0.22, 0.12), (0, -0.13, s * (d / 2 - 0.06)), bevel=0)
        m.box("steel_dark", (0.12, 0.22, d), (s * (w / 2 - 0.06), -0.13, 0), bevel=0)
    m.box("steel_dark", (w, 0.18, 0.1), (0, -0.13, 0), bevel=0)
    m.collide((w, 0.24, d), (0, -0.12, 0))


TENT_A = np.radians(np.linspace(0, 90, 13))
TENT = np.column_stack([2.05 * np.cos(TENT_A) ** 0.7, 2.75 * np.sin(TENT_A) ** 0.8])
TENT[-1] = (0, 2.75)
FLAP = 2.2  # how high the eighths that can hold a doorway are cut out


def tent_at(deg, y, inner=False):
    """On the dome, `deg` round from +Z towards +X."""
    k = 0.96 if inner else 1.0
    r, t = np.interp(y / k, TENT[:, 1], TENT[:, 0]) * k, math.radians(deg)
    return np.array([r * math.sin(t), y, r * math.cos(t)])


def tent_skin(m, deg, low, high, off=(0, 0, 0)):
    """An eighth of the dome round `deg`, both sides of it. Closer steps near the crown, where it curves."""
    for inner, mat, color in ((False, "tent_cloth", 1.0), (True, "cloth", (0.75, 0.55, 0.42))):
        top = high * (0.96 if inner and high > FLAP else 1.0)
        h = lambda v: low + (top - low) * (1 - (1 - v) ** (2 if high > FLAP else 1))
        m.sheet(mat, lambda u, v: tent_at(deg + 45 * ((1 - u if inner else u) - 0.5), h(v), inner) + off, 4, 8, color=color, both=False)


def tent_hem(m, deg, off=(0, 0, 0)):
    edge = ((2.25, -0.05), (2.25, 0.18), (2.05, 0.26))
    for (r0, y0), (r1, y1) in zip(edge, edge[1:]):
        m.sheet("cloth", lambda u, v: ry(deg + 45 * (u - 0.5)) @ np.array([0, y0 + (y1 - y0) * v, r0 + (r1 - r0) * v]) + off, 4, 1, color=(0.5, 0.3, 0.2))


def tent(m, lit):
    """Air-filled shelter over a hoop frame, one cell. The eighth on each side is only there above FLAP: a flap or
    a doorway fills the rest."""
    for k in range(8):
        tent_skin(m, 45 * k, FLAP if k % 2 == 0 else 0.0, 2.75)
        d = ry(45 * k + 22.5)
        m.tube("cloth", np.column_stack([TENT, 0 * TENT_A]) @ d.T, 0.09, seg=6, color=(0.62, 0.36, 0.24), caps=False)
        if k % 2:
            tent_hem(m, 45 * k)
            m.collide((1.62, 2.2, 0.12), ry(45 * k) @ np.array([0, 1.1, 1.92]), ry(45 * k))
    m.cyl("steel_dark", 2.3, 0.1, (0, -0.1, 0), seg=32)
    lit.sphere("lamp_warm", 0.1, (0, 2.3, 0), seg=10, rings=6)
    # The bunk stands across a corner, clear of all four doorways.
    q = ry(45)
    at = lambda x, y, z=0.0: q @ np.array([x, y, z])
    m.box("steel_dark", (0.68, 0.3, 1.74), at(-1.3, 0.15), q, bevel=0.02)
    m.box("linen", (0.63, 0.12, 1.7), at(-1.3, 0.36), q, bevel=0.05)
    m.box("blanket_blue", (0.67, 0.06, 1.1), at(-1.3, 0.44, 0.28), q, bevel=0.028)
    m.box("yellow", (0.5, 0.4, 0.6), (1.2, 0.2, 0.9), bevel=0.03, color=YEL)
    m.collide((4.2, 0.2, 4.2), (0, -0.1, 0)).collide((0.7, 0.45, 1.74), at(-1.3, 0.23), q)


pair("tent", tent)


def tent_shut(m, deg, off=(0, 0, 0)):
    tent_skin(m, deg, 0.0, FLAP, off)
    tent_hem(m, deg, off)
    m.tube("cloth", [tent_at(deg + a, FLAP) * [1.01, 1, 1.01] + off for a in np.linspace(-22.5, 22.5, 7)], 0.035, seg=6, color=(0.62, 0.36, 0.24), caps=False)
    m.collide((1.62, 2.2, 0.12), ry(deg) @ np.array([0, 1.1, 1.92]) + off, ry(deg))


def tent_throat(m, deg, off=(0, 0, 0)):
    """Cloth from the edge of the hole in the dome to the frame of the doorway."""
    edge = [(-22.5, y) for y in np.linspace(0, FLAP, 7)] + [(a, FLAP) for a in np.linspace(-22.5, 22.5, 7)[1:-1]] + [(22.5, y) for y in np.linspace(FLAP, 0, 7)]
    frame = [(-0.73, y) for y in np.linspace(0, 2.3, 7)] + [(x, 2.3) for x in np.linspace(-0.73, 0.73, 7)[1:-1]] + [(0.73, y) for y in np.linspace(2.3, 0, 7)]
    n = len(edge) - 1
    q = ry(deg)

    def f(u, v):
        i = round(u * n)
        a = tent_at(deg + edge[i][0], edge[i][1])
        b = q @ np.array([frame[i][0], frame[i][1], 1.85])
        return a + (b - a) * v + off
    m.sheet("cloth", f, n, 1, color=(0.62, 0.42, 0.32))


def tent_side_door(m, lit):
    shell.door(m, "drum", "x", 1.72, C / 2)
    tent_throat(m, 90)


def tent_end_door(m, lit):
    shell.door(m, "drum", "z", -C / 2 + 1.72, 0.0)
    tent_throat(m, 180, (0, 0, C / 2))


pair("tent_side_door", tent_side_door)
pair("tent_end_door", tent_end_door)


def tent_window(m, lit):
    """A clear pane sewn into the cloth, with its flap rolled up above it."""
    tent_shut(m, 90)
    q, c = rz(10), np.array([1.99, 1.3, 0])
    at = lambda x, y, z: c + q @ np.array([x, y, z])
    for s in (-1, 1):
        m.box("cloth", (0.08, 0.07, 0.8), at(0, s * 0.27, 0), q, bevel=0.03, color=(0.5, 0.3, 0.2))
        m.box("cloth", (0.08, 0.6, 0.07), at(0, 0, s * 0.37), q, bevel=0.03, color=(0.5, 0.3, 0.2))
        m.box("cloth", (0.03, 0.2, 0.04), at(0.09, 0.33, s * 0.24), q, bevel=0, color=(0.5, 0.3, 0.2))
    m.box("glass", (0.02, 0.5, 0.7), at(0.012, 0, 0), q, bevel=0)
    m.cyl("cloth", 0.06, 0.8, at(0.06, 0.36, -0.4), rx(90), seg=10, color=(0.62, 0.36, 0.24))
    lit.box("pane_amber", (0.01, 0.48, 0.68), at(-0.01, 0, 0), q, bevel=0)


pair("tent_side_plain", tent_window)
tent_shut(KIT.add("tent_end_plain", Mesh()), 180, (0, 0, C / 2))


def wind_tower(m, lit):
    """Tubular tower with its hub at 15 m. The turning part is wind_rotor, whose axis is +Z."""
    m.lathe("wall_panel", [(0.42, 0), (0.36, 7.4)], seg=18, color=TAN)
    m.lathe("wall_panel", [(0.36, 7.4), (0.25, 14.6)], seg=18, color=TAN)
    for y, r in ((0.05, 0.5), (7.4, 0.41)):
        m.cyl("steel", r, 0.12, (0, y - 0.06, 0), seg=18, color=BAND)
    m.box("wall_panel", (0.72, 0.8, 1.9), (0, 15.0, -0.15), bevel=0.14, color=TAN)
    m.box("steel_dark", (0.7, 1.7, 0.06), (0, 0.95, 0.4), bevel=0.01)
    m.box("wall_panel", (1.2, 1.3, 0.8), (1.6, 0.65, 0), bevel=0.04, color=TAN)
    m.tube("rubber", smooth_path([(1.0, 0.3, 0), (0.7, 0.05, 0.1), (0.4, 0.1, 0)], 4), 0.05, seg=6)
    lit.sphere("lamp_red", 0.09, (0, 15.5, -0.8), seg=8, rings=4)
    m.collide((0.9, 15, 0.9), (0, 7.5, 0)).collide((1.2, 1.3, 0.8), (1.6, 0.65, 0))


pair("wind_tower", wind_tower)


def rotor(name, R, chord):
    m = KIT.add(name, Mesh())
    m.lathe("wall_panel", [(0.42, 0), (0.4, 0.3), (0.22, 0.6), (0, 0.7)], (0, 0, 0.8), rx(90), seg=18, color=TAN)
    u = np.linspace(0, 1, 9)
    for k in range(3):
        q = rz(120 * k)

        def f(a, b, side):
            y = 0.35 + (R - 0.35) * a
            c = chord * (0.45 + 0.75 * min(a / 0.18, 1)) * (1 - 0.78 * max(a - 0.18, 0) / 0.82)
            tw = math.radians(24 * (1 - a) ** 1.5 + 4)
            x = (b - 0.35) * c
            z = side * 0.12 * c * math.sin(math.pi * b ** 0.6) * (1 - 0.5 * a) + 0.02 * side * (1 - b)
            return q @ np.array([x * math.cos(tw) - z * math.sin(tw), y, x * math.sin(tw) + z * math.cos(tw) + 1.05])
        for s in (-1, 1):
            m.sheet("wall_panel", lambda a, b: f(a, b, s), len(u) + 5, 6, color=TAN)
        m.sheet("red", lambda a, b: f(0.93 + 0.05 * a, b, 1.35), 1, 4, color=0.9)
        m.sheet("red", lambda a, b: f(0.93 + 0.05 * a, b, -1.35), 1, 4, color=0.9)


for lvl, (R, c) in enumerate(((4.0, 0.62), (4.5, 0.72), (4.9, 0.86)), 1):
    rotor(f"wind_rotor_{lvl}", R, c)


@piece()
def battery(m):
    """Battery cabinet, 1.2 m."""
    m.box("blue_grey", (0.8, 1.2, 1.2), (0, 0.6, 0), bevel=0.04, color=1.2)
    m.box("yellow", (0.82, 0.08, 1.22), (0, 1.02, 0), bevel=0.01, color=YEL)
    for i in range(5):
        m.box("black", (0.02, 0.03, 0.9), (0.4, 0.3 + 0.1 * i, 0), bevel=0)
    m.collide((0.8, 1.2, 1.2), (0, 0.6, 0))


@piece()
def sun_row(m):
    """Tilted row of panels, 9 m along X, facing +Z."""
    q = rx(32)
    for i in range(6):
        x = -3.75 + 1.5 * i
        at = np.array([x, 1.3, 0])
        m.box("steel", (1.46, 0.05, 2.8), at, q, bevel=0, color=BAND)
        for a in range(3):
            for b in range(5):
                m.box("solar", (0.45, 0.02, 0.52), at + q @ np.array([(a - 1) * 0.475, 0.035, (b - 2) * 0.545]), q, bevel=0, color=1.6)
    m.beam("steel_dark", (-4.4, 1.22, 0), (4.4, 1.22, 0), 0.14)
    for x in (-4, 0, 4):
        m.beam("steel_dark", (x, 0, 0), (x, 1.25, 0), 0.14)
        m.beam("steel_dark", (x, 0, 0.8), (x, 0.8, 0.6), 0.07)
    m.collide((9, 1.2, 2.4), (0, 1.3, 0), q)


KIT.add("deck_10", Mesh())
KIT.pieces["deck_10"] = Mesh()
deck(KIT.pieces["deck_10"], 9.8, 9.8)
KIT.add("deck_5", Mesh())
deck(KIT.pieces["deck_5"], 4.8, 4.8)


@piece()
def sun_frame(m):
    """Open frame under a sun field, lighter than a deck."""
    for z in (-2.6, 2.4):
        m.box("steel_dark", (9.6, 0.2, 0.16), (0, -0.1, z), bevel=0)
    for x in (-4, 0, 4):
        m.box("steel_dark", (0.16, 0.2, 9.6), (x, -0.1, 0), bevel=0)


def generator(m, lit):
    """Turbine in a louvred box, with its stack and a fuel tank."""
    m.box("yellow", (2.2, 2.0, 3.4), (0.9, 1.05, 0.2), bevel=0.06, color=YEL)
    for i in range(9):
        m.box("steel_dark", (0.04, 0.1, 1.5), (2.01, 0.6 + 0.14 * i, 0.9), rz(25), bevel=0)
    m.box("steel_dark", (0.03, 1.5, 0.8), (2.01, 1.0, -0.8), bevel=0.01)
    fan = np.array([0.9, 2.05, 0.9])
    m.lathe("steel_dark", [(0.68, 0), (0.68, 0.24), (0.58, 0.24), (0.55, 0.02)], fan, seg=24)
    m.cyl("steel_dark", 0.56, 0.03, fan, seg=24, color=0.3)
    m.cyl("steel_dark", 0.13, 0.17, fan, seg=12, bevel=0.03)
    for k in range(7):
        q = ry(360 / 7 * k)
        m.box("steel", (0.42, 0.012, 0.2), fan + q @ np.array([0.33, 0.1, 0]), q @ rx(28), bevel=0)
    for r in (0.24, 0.42):  # the guard over the blades
        m.tube("steel_dark", [fan + (r * math.sin(t), 0.23, r * math.cos(t)) for t in np.linspace(0, 2 * math.pi, 17)], 0.012, seg=4, caps=False)
    for a in (0, 60, 120):
        m.rod("steel_dark", fan + ry(a) @ np.array([-0.62, 0.23, 0]), fan + ry(a) @ np.array([0.62, 0.23, 0]), 0.012, seg=4)
    # An open stack: a skirt where it leaves the roof, a burnt lip, and black inside.
    top = np.array([0.9, 2.05, -0.9])
    m.lathe("steel_dark", [(0.42, 0), (0.42, 0.06), (0.3, 0.16), (0.24, 0.16)], top, seg=16)
    m.lathe("steel", [(0.24, 0), (0.24, 1.3)], top, seg=16, color=(0.6, 0.45, 0.36))
    m.lathe("steel", [(0.24, 1.3), (0.27, 1.3), (0.27, 1.48), (0.21, 1.48)], top, seg=16, color=(0.42, 0.24, 0.16))
    m.lathe("steel_dark", [(0.21, 1.48), (0.21, 0.9), (0, 0.9)], top, seg=16, color=0.3)
    # Lifting eyes, seams down the sides and a control panel on the end.
    for x in (0.05, 1.75):
        for z in (-1.3, 1.7):
            m.tube("steel", [(x, 2.03, z - 0.08), (x, 2.16, z - 0.05), (x, 2.16, z + 0.05), (x, 2.03, z + 0.08)], 0.018, seg=5)
    for y in (0.22, 1.86):
        m.box("steel_dark", (2.23, 0.05, 3.43), (0.9, y, 0.2), bevel=0)
    for z in (-1.515, 1.915):
        m.box("steel_dark", (0.9, 0.9, 0.03), (0.6, 1.05, z), bevel=0)
        for i in range(6):
            m.box("steel", (0.8, 0.04, 0.05), (0.6, 0.72 + 0.13 * i, z), bevel=0)
        m.box("steel", (0.5, 0.7, 0.08), (1.55, 1.2, z), bevel=0.02, color=(0.5, 0.58, 0.66))
        m.box("steel_dark", (0.3, 0.16, 0.1), (1.55, 1.38, z), bevel=0, color=0.3)
    m.lathe("wall_panel", [(0, -1.7), (0.45, -1.6), (0.62, -1.4), (0.62, 1.4), (0.45, 1.6), (0, 1.7)], (-1.4, 0.95, 0.2), rx(90), seg=24, color=TAN)
    for z in (-0.8, 1.2):
        m.box("steel_dark", (1.1, 0.5, 0.14), (-1.4, 0.25, z), bevel=0.01)
        m.lathe("steel", [(0.64, -0.05), (0.66, -0.05), (0.66, 0.05), (0.64, 0.05)], (-1.4, 0.95, z), rx(90), seg=24, color=BAND)
    m.tube("steel", smooth_path([(-1.4, 1.5, 0.2), (-1.4, 1.85, 0.2), (-0.8, 1.9, 0.2), (-0.2, 1.6, 0.2)], 4), 0.05, seg=8)
    lit.box("lamp_green", (0.03, 0.06, 0.06), (2.03, 1.6, -0.6), bevel=0)
    m.collide((2.2, 2.0, 3.4), (0.9, 1.05, 0.2)).collide((1.3, 1.6, 3.4), (-1.4, 0.8, 0.2))


pair("generator", generator)


@piece()
def gen_stack(m):
    """One more stack for a generator's roof, with its base at y=0."""
    m.lathe("steel_dark", [(0.34, 0), (0.34, 0.12), (0.26, 0.12)], seg=16)
    m.lathe("steel", [(0.22, 0), (0.22, 1.05)], seg=16, color=(0.6, 0.45, 0.36))
    m.lathe("steel", [(0.22, 1.05), (0.25, 1.05), (0.25, 1.21), (0.19, 1.21)], seg=16, color=(0.42, 0.24, 0.16))
    m.lathe("steel_dark", [(0.19, 1.21), (0.19, 0.7), (0, 0.7)], seg=16, color=0.3)


@piece()
def gas_bottles(m):
    """A rack of five tall bottles, along X."""
    for i in range(5):
        x = (i - 2) * 0.36
        m.lathe("wall_panel", [(0.15, 0.06), (0.16, 0.1), (0.16, 1.3), (0.07, 1.45), (0.05, 1.55), (0, 1.55)], (x, 0, 0), seg=12, color=BAND)
    m.box("steel_dark", (1.9, 0.06, 0.44), (0, 0.03, 0), bevel=0)
    for y in (0.45, 1.05):
        m.box("yellow", (1.9, 0.07, 0.03), (0, y, -0.19), bevel=0, color=YEL)
        m.box("yellow", (1.9, 0.07, 0.03), (0, y, 0.19), bevel=0, color=YEL)
    m.collide((1.9, 1.55, 0.44), (0, 0.78, 0))


@piece()
def tray(m):
    """What a cabinet stands on where there is only a frame."""
    m.box("grating", (1.5, 0.04, 1.7), (0, 0.0, 0), bevel=0)
    for s in (-1, 1):
        m.box("steel_dark", (1.5, 0.12, 0.06), (0, -0.05, s * 0.85), bevel=0)
        m.box("steel_dark", (0.06, 0.12, 1.7), (s * 0.75, -0.05, 0), bevel=0)
    m.collide((1.5, 0.12, 1.7), (0, -0.04, 0))


@piece()
def tank(m):
    """Lying pressure tank, 4 m along Z on two cradles."""
    m.lathe("wall_panel", [(0, -2.0), (0.5, -1.93), (0.85, -1.7), (0.95, -1.4), (0.95, 1.4), (0.85, 1.7), (0.5, 1.93), (0, 2.0)], (0, 1.25, 0), rx(90), seg=28, color=TAN)
    for z in (-1.4, 0, 1.4):
        m.lathe("steel", [(0.96, -0.05), (1.0, -0.05), (1.0, 0.05), (0.96, 0.05)], (0, 1.25, z), rx(90), seg=28, color=BAND)
    for z in (-1.0, 1.0):
        m.box("steel_dark", (1.5, 0.6, 0.2), (0, 0.3, z), bevel=0.01)
    m.cyl("steel", 0.25, 0.3, (0, 2.15, 0), seg=14, color=BAND)
    m.collide((1.9, 2.2, 4.0), (0, 1.1, 0))


@piece()
def well_head(m):
    """Bore head with a small derrick, 6 m."""
    lattice(m, 1.6, 0, 5.6, "steel_dark", 1.2, 5, 0.09, 0.045, 0.5)
    m.box("yellow", (0.7, 0.4, 0.7), (0, 5.75, 0), bevel=0.03, color=YEL)
    m.cyl("steel_bright", 0.09, 5.5, seg=10)
    m.cyl("steel", 0.35, 0.7, seg=16, color=BAND)
    m.box("blue_grey", (0.9, 0.9, 1.2), (1.4, 0.45, 0), bevel=0.04)
    m.tube("steel", smooth_path([(0.3, 0.5, 0), (0.8, 0.5, 0), (1.0, 0.5, 0)], 3), 0.09, seg=10)
    m.tube("steel", smooth_path([(1.4, 0.8, 0.5), (1.4, 1.2, 0.8), (1.4, 1.4, 1.6), (1.0, 1.4, 1.9)], 4), 0.07, seg=8)
    m.collide((1.7, 5.6, 1.7), (0, 2.8, 0)).collide((0.9, 0.9, 1.2), (1.4, 0.45, 0))


def drill(m, lit):
    """Lattice drill tower, 18 m, with a working floor."""
    lattice(m, 5.2, 0, 16.6, "steel_dark", (1.5, 1.3, 1.12), 9, 0.17, 0.075, 2.0)
    m.box("steel_dark", (2.7, 0.14, 2.7), (0, 16.65, 0), bevel=0)
    for s in (-1, 1):
        m.box("yellow", (2.7, 0.06, 0.05), (0, 17.6, s * 1.32), bevel=0, color=YEL)
        m.box("yellow", (0.05, 0.06, 2.7), (s * 1.32, 17.6, 0), bevel=0, color=YEL)
        for t in (-1.3, 0, 1.3):
            m.rod("yellow", (t, 16.7, s * 1.32), (t, 17.6, s * 1.32), 0.025, seg=5, color=YEL)
            m.rod("yellow", (s * 1.32, 16.7, t), (s * 1.32, 17.6, t), 0.025, seg=5, color=YEL)
    m.box("wall_panel", (1.4, 0.7, 1.1), (0, 17.1, 0), bevel=0.05, color=TAN)
    m.cyl("steel_bright", 0.12, 15.2, (0, -1.5, 0), seg=12, color=0.8)
    for y in range(0, 14, 3):
        m.cyl("steel", 0.17, 0.25, (0, y, 0), seg=12)
    for x, z in ((0.15, 0.15), (-0.15, -0.15)):
        m.rod("black", (x, 10, z), (x, 16.6, z), 0.016, seg=4)
    m.cyl("steel_dark", 0.55, 0.5, (0, 0, 0), seg=18)
    lit.sphere("lamp_red", 0.1, (-1.2, 17.75, -1.2), seg=8, rings=4)
    for x, y, z in ((1.55, 11.5, -1.65), (-2.0, 6, -2.1), (2.35, 2.8, -2.45)):
        m.box("steel_dark", (0.6, 0.1, 0.16), (x, y + 0.08, z), bevel=0.01)
        lit.box("lamp_cool", (0.52, 0.05, 0.14), (x, y, z), bevel=0)
    for x in (-2.6, 2.6):
        for z in (-2.6, 2.6):
            m.collide((0.4, 3, 0.4), (x, 1.5, z))
    m.collide((1.2, 16, 1.2), (0, 8, 0))


pair("drill", drill)


@piece()
def drill_head(m):
    """The drive that rides up and down the drill string. The game moves it between 3 m and 11 m."""
    m.box("yellow", (1.0, 1.3, 0.9), (0, 0, 0), bevel=0.06, color=YEL)
    m.box("steel_dark", (1.6, 0.25, 0.3), (0, 0.4, 0), bevel=0.02)
    m.cyl("steel", 0.24, 0.35, (0, -0.95, 0), seg=14)


@piece()
def hopper(m):
    """Ore bin and its short belt."""
    m.lathe("yellow", [(0.25, 0.9), (1.15, 2.0), (1.15, 2.9), (1.05, 2.9), (1.05, 2.0)], rot=ry(45), seg=4, color=YEL)
    for s in (-1, 1):
        for t in (-1, 1):
            m.beam("steel_dark", (s * 0.75, 0, t * 0.75), (s * 0.75, 2.1, t * 0.75), 0.11)
    m.sphere("rock", 0.85, (0, 2.55, 0), seg=10, rings=4, squash=0.5, color=0.8, half=True)
    m.beam("steel_dark", (0.9, 3.1, 0), (3.2, 1.0, 0), 0.5, 0.16)
    m.beam("rubber", (0.9, 3.21, 0), (3.2, 1.11, 0), 0.08, 0.42)
    m.collide((2.0, 2.9, 2.0), (0, 1.45, 0))


def pad(m, lit):
    """Steel landing pad, 50 m square."""
    W = 49.6
    m.box("wall_panel_dark", (W, 0.3, W), (0, -0.15, 0), bevel=0, color=(0.75, 0.7, 0.64))
    for i in range(-4, 5):
        m.box("steel_dark", (0.05, 0.012, W), (i * 5, 0.003, 0), bevel=0)
        m.box("steel_dark", (W, 0.012, 0.05), (0, 0.003, i * 5), bevel=0)
        m.box("steel_dark", (0.3, 0.4, W - 1), (i * 5, -0.5, 0), bevel=0)
    for s in (-1, 1):
        m.box("yellow", (W - 1.6, 0.012, 0.35), (0, 0.008, s * (W / 2 - 0.8)), bevel=0, color=YEL)
        m.box("yellow", (0.35, 0.012, W - 1.6), (s * (W / 2 - 0.8), 0.008, 0), bevel=0, color=YEL)
        for i in range(9):
            for at in ((-W / 2 + 0.4 + i * (W - 0.8) / 8, 0, s * (W / 2 - 0.35)), (s * (W / 2 - 0.35), 0, -W / 2 + 0.4 + i * (W - 0.8) / 8)):
                m.cyl("steel_dark", 0.15, 0.06, at, seg=8)
                lit.cyl("lamp_amber", 0.1, 0.05, np.add(at, (0, 0.05, 0)), seg=8)
    m.lathe("paint_white", [(17.0, 0.014), (16.5, 0.014)], seg=64)
    for x, w, d in ((-3.5, 1.2, 10.0), (3.5, 1.2, 10.0), (0, 5.8, 1.2)):
        m.box("paint_white", (w, 0.012, d), (x, 0.008, 0), bevel=0)
    m.collide((W, 0.5, W), (0, -0.25, 0))


pair("landing_pad", pad)


@piece()
def fuel_post(m):
    """Refuelling point beside a pad."""
    m.box("yellow", (0.8, 1.6, 0.6), (0, 0.8, 0), bevel=0.05, color=YEL)
    m.box("black", (0.5, 0.3, 0.02), (0, 1.25, -0.31), bevel=0.01)
    m.lathe("steel_dark", [(0.12, 0), (0.42, 0), (0.42, 0.25), (0.12, 0.25)], (0.42, 0.7, 0), rz(-90), seg=20)
    m.tube("rubber", smooth_path([(0.6, 0.3, 0), (0.8, 0.04, -0.4), (0.4, 0.04, -1.0), (0.2, 0.5, -0.5), (0.2, 0.9, -0.35)], 5), 0.05, seg=8)
    m.collide((0.9, 1.6, 0.7), (0, 0.8, 0))


def watch_mast(m, lit):
    """Guyed lattice mast, 12 m. Its dish is radar_dish, which turns."""
    lattice(m, 1.0, 0, 11.4, "steel_dark", 1.3, 12, 0.07, 0.035, 0.7)
    m.box("steel_dark", (0.95, 0.1, 0.95), (0, 11.45, 0), bevel=0)
    for k in range(4):
        d = ry(45 + 90 * k) @ np.array([3.0, 0, 0])
        m.rod("steel", (d[0] * 0.12, 9, d[2] * 0.12), (d[0], 0.05, d[2]), 0.012, seg=4)
    m.box("blue_grey", (0.7, 1.1, 0.5), (0.9, 0.55, 0), bevel=0.03)
    for z in (-0.5, 0.5):
        m.box("white_panel", (0.22, 0.2, 0.36), (0, 9.7, z * 1.3), bevel=0.03)
        m.cyl("glass_dark", 0.07, 0.03, (0, 9.7, z * 1.67), rx(90 if z > 0 else -90), seg=12)
    m.rod("steel_dark", (0, 9.66, -0.7), (0, 9.66, 0.7), 0.03, seg=6)
    lit.sphere("lamp_red", 0.08, (0.35, 11.62, 0.35), seg=8, rings=4)
    m.collide((1.1, 11.5, 1.1), (0, 5.75, 0))


pair("watch_mast", watch_mast)


@piece()
def mast_eyes(m):
    """Four more cameras on arms, lower down a watch mast."""
    for k in range(4):
        q = ry(90 * k)
        at = lambda *p: q @ np.array(p)
        m.rod("steel_dark", at(0, 6.2, 0), at(0, 6.2, 1.25), 0.03, seg=6)
        m.rod("steel_dark", at(0, 5.5, 0.3), at(0, 6.2, 1.05), 0.02, seg=5)
        m.box("white_panel", (0.26, 0.24, 0.42), at(0, 6.34, 1.15), q, bevel=0.03)
        m.cyl("glass_dark", 0.08, 0.03, at(0, 6.34, 1.36), q @ rx(90), seg=12)


@piece()
def shield_ring(m):
    """A wide coil on three posts round the foot of a shield mast."""
    a = np.linspace(0, 2 * np.pi, 33)
    m.tube("gold_foil", np.column_stack([1.5 * np.cos(a), 0 * a + 2.3, 1.5 * np.sin(a)]), 0.13, seg=8, caps=False)
    for k in range(3):
        d = ry(120 * k)
        m.rod("steel_dark", d @ np.array([1.5, 0, 0]), d @ np.array([1.5, 2.3, 0]), 0.07, seg=8)
        m.lathe("ceramic_bone", [(0.09, 0), (0.16, 0.05), (0.16, 0.2), (0.09, 0.25)], d @ np.array([1.5, 1.9, 0]), seg=12)


@piece()
def radar_dish(m):
    """Turns about +Y; stands at the top of a watch mast."""
    m.cyl("steel_dark", 0.12, 0.4, seg=12)
    m.sheet("wall_panel", lambda u, v: ((u - 0.5) * 2.4, 0.3 + v * 0.8, 0.25 - 0.55 * (2 * u - 1) ** 2 - 0.15 * (2 * v - 1) ** 2), 12, 5, color=TAN)
    m.rod("steel", (0, 0.35, 0.1), (0, 0.6, -0.75), 0.025, seg=6)
    m.box("steel_dark", (0.3, 0.12, 0.12), (0, 0.65, -0.78), bevel=0.01)


def gun_post(m, lit):
    """Armoured plinth. The part that aims is gun_head_1 to _3, at 2.9 m."""
    m.lathe("steel_dark", [(1.7, 0), (1.55, 0.5), (0.95, 1.1), (0.8, 2.6), (0.95, 2.9), (0, 2.9)], seg=8, color=1.35, crease=20)
    for k in range(8):
        d = ry(45 * k)
        m.box("orange_panel", (0.06, 0.5, 0.7), d @ np.array([1.62, 0.32, 0]), d @ rz(16), bevel=0.01, color=0.8)
    m.box("steel", (0.6, 1.3, 0.08), (0, 1.75, -0.86), bevel=0.02, color=BAND)
    lit.box("lamp_amber", (0.12, 0.05, 0.03), (0, 2.55, -0.9), bevel=0)
    m.collide((3.0, 1.1, 3.0), (0, 0.55, 0)).collide((1.7, 2.9, 1.7), (0, 1.45, 0))


pair("gun_post", gun_post)


def gun_head(name, barrels, l, r):
    m = KIT.add(name, Mesh())
    m.cyl("steel_dark", 0.8, 0.18, seg=20)
    m.box("blue_grey", (1.3, 0.8, 1.5), (0, 0.6, 0.15), bevel=0.12, color=1.1)
    m.box("orange_panel", (1.32, 0.12, 0.5), (0, 0.8, 0.5), bevel=0.02, color=0.85)
    for i in range(barrels):
        x = (i - (barrels - 1) / 2) * 0.42
        m.rod("steel_dark", (x, 0.62, -0.5), (x, 0.62, -0.5 - l), r, seg=12, caps=True)
        m.rod("steel", (x, 0.62, -0.55), (x, 0.62, -0.95), r * 1.9, seg=12, caps=True, color=0.6)
        m.rod("black", (x, 0.62, -0.4 - l), (x, 0.62, -0.62 - l), r * 1.6, seg=12, caps=True)
    m.box("steel_dark", (0.4, 0.3, 0.4), (0.75, 1.05, 0.1), bevel=0.04)
    m.cyl("glass_dark", 0.11, 0.03, (0.75, 1.05, -0.1), rx(-90), seg=12)
    for s in (-1, 1):
        m.box("steel_dark", (0.35, 0.55, 0.9), (s * 0.82, 0.5, 0.25), bevel=0.04)


for lvl, a in enumerate(((1, 1.5, 0.055), (2, 1.8, 0.06), (3, 2.2, 0.07)), 1):
    gun_head(f"gun_head_{lvl}", *a)


def shield(m, lit):
    """Shield mast, 7 m: a stack of coils round a dark core."""
    m.lathe("steel_dark", [(1.6, 0), (1.5, 0.5), (0.7, 1.0), (0.45, 1.4), (0.35, 6.0), (0, 6.0)], seg=20, color=1.2)
    for i in range(6):
        r = 0.95 - 0.08 * i
        a = np.linspace(0, 2 * np.pi, 29)
        m.tube("gold_foil", np.column_stack([r * np.cos(a), 0 * a + 1.8 + 0.7 * i, r * np.sin(a)]), 0.11, seg=8, caps=False)
        for k in range(3):
            d = ry(120 * k + 20 * i) @ np.array([r, 0, 0])
            m.rod("steel", (0, 1.8 + 0.7 * i, 0), d + [0, 1.8 + 0.7 * i, 0], 0.04, seg=6)
    m.lathe("ceramic_bone", [(0.36, 6.0), (0.5, 6.2), (0.5, 6.5), (0.25, 6.9), (0, 7.0)], seg=20)
    lit.lathe("lamp_cool", [(0.515, 6.28), (0.515, 6.42)], seg=20, color=(0.35, 0.75, 0.8))
    for k in range(3):
        d = ry(120 * k + 60)
        m.box("blue_grey", (0.7, 0.9, 0.9), d @ np.array([1.75, 0.45, 0]), d, bevel=0.04)
        m.tube("rubber", smooth_path([d @ np.array(p) for p in ((1.5, 0.8, 0), (1.1, 1.3, 0), (0.7, 1.1, 0))], 4), 0.06, seg=6)
    m.collide((3.2, 1.0, 3.2), (0, 0.5, 0)).collide((2.0, 7, 2.0), (0, 3.5, 0))


pair("shield", shield)


# ---------------------------------------------------------------- how they go together
def grid(w, d, inset=0.8, every=5.0):
    """Leg positions for a frame w x d metres."""
    f = lambda s: np.linspace(-s / 2 + inset, s / 2 - inset, max(2, round(s / every) + (s > 12)))
    return [[x, z] for x in f(w) for z in f(d)]


def slots(kind, w, d, sides, ends, front="door"):
    """Every outside edge of a cell that can take a doorway, with the pieces for shut and open."""
    out = []
    for i in range(d):
        z = (i - (d - 1) / 2) * C
        for yaw, s in ((0, 1), (180, -1)):
            a, b = sides(i, s)
            out.append({"at": [s * w * C / 2, z], "along": "x", "turn": yaw, "place": [0, z], "plain": a, "door": b, "front": False})
    for i in range(w):
        x = (i - (w - 1) / 2) * C
        for yaw, s in ((0, -1), (180, 1)):
            hand = "" if w == 1 else ("_r" if x * -s > 0 else "_l")
            a, b = ends(s, i)
            # The way in is at the front (-Z), in the last cell across.
            out.append({"at": [x, s * d * C / 2], "along": "z", "turn": yaw, "place": [0, s * d * C / 2], "plain": a + hand if a else a,
                        "door": b + hand, "front": front == "door" and s < 0 and i == w - 1})
    return out


def level(n, *items):
    """Pieces that belong to a module from level n up."""
    return [{"piece": p, "at": _r(at), "turn": t, "from": n, "to": 9} for p, at, t in items]


def bones(*items):
    """Pieces that are only there while it is being built."""
    return [{**i, "from": 0, "to": 0} for i in level(1, *items)]


def drums(d):
    zs = [(i - (d - 1) / 2) * C for i in range(d)]
    return [(p, (0, 0, z), 0) for z in zs for p in ("drum_floor", "drum_lamp")] + [("saddle", (0, 0, z + s * 1.6), 0) for z in zs for s in (-1, 1)]


def vaults(d, lamps=True):
    zs = [(i - (d - 1) / 2) * C for i in range(d)]
    return [(p, (0, 0, z), 0) for z in zs for p in ("vault_floor", "vault_lamp")[: 2 if lamps else 1]]


TOP = 3.77
VTOP = 4.7
MODULES = {
    "tent": {"slots": slots("tent", 1, 1, lambda i, s: ("tent_side_plain", "tent_side_door"), lambda s, i: ("tent_end_plain", "tent_end_door")),
             "fixed": level(1, ("tent", (0, 0, 0), 0)), "legs": grid(5, 5, 1.0), "lean": 0.0, "top": -0.1},
    "living": {"slots": slots("drum", 1, 3, lambda i, s: ("drum_side_window", "drum_side_door"), lambda s, i: ("drum_end_window", "drum_end_door")),
               "fixed": level(1, *drums(3), ("in_bunk", (-1.25, 0, 2.5), 0), ("in_galley", (1.35, 0, -2.5), 180), ("in_table", (-1.2, 0, -2.5), 0),
                              ("in_lockers", (1.45, 0, 2.5), 180), ("roof_unit", (0, TOP, 3.5), 0))
               + level(2, ("roof_pipe", (0, TOP, -2.4), 0), ("aerial", (0.7, TOP - 0.13, 5.6), 0), ("in_bunk", (-1.25, 0, 6.25), 0))
               + level(3, *[("drum_belt", (0, 0, z), 0) for z in (-5, 0, 5)]),
               "legs": [[s * 1.35, z] for z in (-6.6, -3.4, -1.6, 1.6, 3.4, 6.6) for s in (-1, 1)], "lean": 0.45, "top": -1.2},
    "greenhouse": {"slots": slots("vault", 2, 4, lambda i, s: ("glass_side_plain", "glass_side_door"), lambda s, i: ("vault_end_glass", "vault_end_door")),
                   "fixed": level(1, *vaults(4), *[(f"crop_{c}", (x, 0, z), 0) for (x, z), c in zip(
                       [(x, z) for z in (-5.2, 0, 5.2) for x in (-3.6, -1.15, 1.15, 3.6)],
                       ["lettuce", "tomato", "wheat", "chard", "berry", "bean", "tomato", "lettuce", "wheat", "chard", "bean", "berry"]) if abs(x) < 2])
                   + level(2, *[(f"crop_{c}", (x, 0, z), 0) for x, z, c in ((-3.55, -2.5, "lettuce"), (3.55, -2.5, "chard"), (-3.55, 2.5, "berry"), (3.55, 2.5, "lettuce"))],
                           ("roof_pipe", (0, VTOP, 0), 0))
                   + level(3, ("vent", (0, VTOP, -6), 0), ("vent", (0, VTOP, 6), 0)),
                   "legs": grid(10, 20, 0.7), "lean": 0.0, "top": -0.3},
    "store": {"slots": slots("vault", 2, 3, lambda i, s: ("vault_side_plain", "vault_side_door"), lambda s, i: ("vault_end_plain", "vault_end_door")),
              "fixed": level(1, *vaults(3), ("rack_full", (-0.55, 0, -4.6), 0), ("rack_mixed", (0.55, 0, -4.6), 0), ("rack_full", (-0.55, 0, 0), 0), ("rack_mixed", (0.55, 0, 0), 180),
                             ("vent", (0, VTOP, 0), 0))
              + level(2, ("rack_mixed", (-3.9, 0, -2.5), 0), ("rack_full", (3.9, 0, -2.5), 180), ("rack_full", (-0.55, 0, 4.6), 180), ("rack_mixed", (0.55, 0, 4.6), 0), ("roof_unit", (0, VTOP, 4.5), 0))
              + level(3, ("rack_full", (-3.9, 0, 2.5), 180), ("rack_mixed", (3.9, 0, 2.5), 0), *[("vault_belt", (0, 0, z), 0) for z in (-5, 0, 5)]),
              "legs": grid(10, 15, 0.7), "lean": 0.0, "top": -0.3},
    "workshop": {"slots": slots("vault", 2, 3, lambda i, s: ("vault_side_window", "vault_side_door"), lambda s, i: ("vault_end_window", "vault_end_door")),
                 "fixed": level(1, *vaults(3), ("in_bench", (-3.75, 0, -2.5), 0), ("in_press", (0, 0, 0.3), 0), ("rack_bare", (3.9, 0, 2.5), 0), ("in_toolbox", (-3.6, 0, 1.6), 0),
                                ("roof_unit", (0, VTOP, 4.2), 0), ("vent", (-1.2, VTOP - 0.04, -3), 0))
                 + level(2, ("in_bench", (3.75, 0, -2.5), 180), ("in_hoist", (0, 0, 0), 0), ("roof_pipe", (0.5, VTOP, -2.5), 0))
                 + level(3, ("in_lathe", (0, 0, 4.6), 0), ("aerial", (1.4, VTOP - 0.08, 6), 0), *[("vault_belt", (0, 0, z), 0) for z in (-5, 0, 5)]),
                 "legs": grid(10, 15, 0.7), "lean": 0.0, "top": -0.3},
    "rover_bay": {"slots": slots("vault", 2, 3, lambda i, s: ("vault_side_plain", "vault_side_door"),
                                 lambda s, i: ("vault_end_shutter" if s < 0 else "vault_end_window", "vault_end_door"), front="ramp"),
                  "fixed": level(1, *vaults(3), ("in_hoist", (0, 0, 0), 0), ("rack_mixed", (-3.95, 0, 2.5), 0), ("in_toolbox", (3.8, 0, 2.5), 180), ("vent", (0, VTOP, 3), 0))
                  + level(2, ("in_bench", (3.8, 0, 2.5), 180), ("battery", (-3.9, 0, -2.5), 0), ("roof_unit", (0, VTOP, 0), 0)),
                  "legs": grid(10, 15, 0.7), "lean": 0.0, "top": -0.3, "ramp": [0, -7.5]},
    "wind_tower": {"fixed": level(1, ("wind_tower", (0, 0, 0), 0)) + level(2, ("battery", (-1.7, 0, 0), 0)) + level(3, ("battery", (-1.7, 0, 1.4), 0)),
                   "moving": [{"piece": f"wind_rotor_{n}", "at": [0, 15, 0], "from": n, "to": n, "how": "wind"} for n in (1, 2, 3)],
                   "deck": "deck_5", "legs": grid(5, 5, 0.5), "lean": 0.3, "top": -0.2},
    "sun_field": {"fixed": level(1, ("sun_frame", (0, 0, 0), 0), ("sun_row", (0, 0, 2.4), 0), ("sun_row", (0, 0, -2.6), 0)) + level(2, ("tray", (4, 0, 0), 0), ("battery", (4, 0.02, 0), 0))
                  + level(3, ("tray", (-4, 0, 0), 0), ("battery", (-4, 0.02, 0), 180)),
                  "legs": [[x, z] for x in (-4, 0, 4) for z in (-2.6, 2.4)], "lean": 0.0, "top": -0.2},
    "generator": {"fixed": level(1, ("generator", (0, 0, 0), 0)) + level(2, ("gen_stack", (0.3, 2.04, -0.9), 0), ("gas_bottles", (0.9, 0, -2.0), 0))
                  + level(3, ("gen_stack", (1.5, 2.04, -0.9), 0), ("gas_bottles", (0.9, 0, 2.2), 180)), "deck": "deck_5", "legs": grid(5, 5, 0.5), "lean": 0.0, "top": -0.2},
    "water_works": {"fixed": level(1, ("well_head", (-2.6, 0, 0), 0), ("tank", (1.4, 0, 0), 0)) + level(2, ("tank", (3.6, 0, 0), 0)) + level(3, ("aerial", (1.4, 2.3, 0), 0)),
                    "deck": "", "legs": grid(10, 5, 0.5), "lean": 0.0, "top": -0.2},
    "drill": {"fixed": level(1, ("drill", (0, 0, 0), 0), ("hopper", (-3.6, 0, 0), 0)) + level(2, ("tank", (3.8, 0, 2.6), 0)) + level(3, ("battery", (3.9, 0, -2.4), 180), ("battery", (3.9, 0, -3.8), 180)),
              "moving": [{"piece": "drill_head", "at": [0, 7, 0], "from": 1, "to": 9, "how": "bore"}],
              "deck": "deck_10", "legs": grid(10, 10, 0.5), "lean": 0.0, "top": -0.2},
    "landing_pad": {"fixed": level(1, ("landing_pad", (0, 0, 0), 0)) + level(2, ("fuel_post", (22, 0, -20), 0)) + level(1, *[("yard_lamp", (x, 0, z), 0) for x in (-24, 24) for z in (-24, 24)]),
                    "legs": [[x, z] for x in (-22.5, -11.2, 0, 11.2, 22.5) for z in (-22.5, -11.2, 0, 11.2, 22.5)], "lean": 0.0, "top": -0.6},
    "watch_mast": {"fixed": level(1, ("watch_mast", (0, 0, 0), 0)) + level(2, ("mast_eyes", (0, 0, 0), 0)) + level(3, ("battery", (-1.0, 0, 1.2), 0)),
                   "moving": [{"piece": "radar_dish", "at": [0, 11.5, 0], "from": 1, "to": 9, "how": "turn"}], "deck": "deck_5", "legs": grid(5, 5, 0.5), "lean": 0.0, "top": -0.2},
    "gun_post": {"fixed": level(1, ("gun_post", (0, 0, 0), 0)), "moving": [{"piece": f"gun_head_{n}", "at": [0, 2.9, 0], "from": n, "to": n, "how": "aim"} for n in (1, 2, 3)],
                 "deck": "deck_5", "legs": grid(5, 5, 0.5), "lean": 0.0, "top": -0.2},
    "shield": {"fixed": level(1, ("shield", (0, 0, 0), 0)) + level(2, ("shield_ring", (0, 0, 0), 0)) + level(3, ("battery", (-1.9, 0, 1.9), 45)), "deck": "deck_5", "legs": grid(5, 5, 0.5), "lean": 0.0, "top": -0.2},
}
MODULES["sun_field"]["fixed"] += bones(("deck_5", (0, 0, 0), 0))
MODULES["tent"]["fixed"] += bones(("deck_5", (0, 0, 0), 0))
MODULES["landing_pad"]["fixed"] += bones(*[("deck_10", (x, 0, z), 0) for x in (-18, 0, 18) for z in (-18, 0, 18)], ("site", (18, 0, 18), 20), ("site", (-18, 0, -18), 70))
MODULES["water_works"]["fixed"] += level(1, ("deck_5", (-2.5, 0, 0), 0), ("deck_5", (2.5, 0, 0), 0))


def sizes():
    """Footprints and levels from the rules, so the models can never disagree with them."""
    text = open(os.path.join(HERE, "../../data/bases/modules.ron")).read()
    out = {}
    for part in re.split(r"\n    \(key: ", text)[1:]:
        key = re.match(r'"(\w+)"', part)[1]
        w, d = map(int, re.search(r"size: \((\d+), (\d+)\)", part).groups())
        out[key] = {"size": [w, d], "height": float(re.search(r"height: ([\d.]+)", part)[1]), "sealed": "sealed: true" in part,
                    "levels": len(re.findall(r"\(cost: ", part)), "name": re.search(r'name: "([^"]+)"', part)[1]}
    return out


def layout():
    rules = sizes()
    assert set(rules) == set(MODULES), set(rules) ^ set(MODULES)
    out = {}
    for key, m in MODULES.items():
        fixed = list(m["fixed"]) + bones(("site", (0, 0, 0), 0)) + (level(1, (m["deck"], (0, 0, 0), 0)) if m.get("deck") else [])
        out[key] = {**rules[key], "fixed": fixed, "slots": m.get("slots", []), "moving": m.get("moving", []),
                    "legs": m["legs"], "lean": m["lean"], "top": m["top"], "ramp": m.get("ramp")}
    return out


def main():
    KIT.save(OUT)
    solid = {n: [{"at": _r(c), "half": _r(h), "rot": _r(quat(r), 6)} for c, h, r in m.col] for n, m in KIT.pieces.items() if m.col}
    with open(os.path.join(OUT, "bases.json"), "w") as f:
        json.dump({"cell": C, "modules": layout(), "far": {k: v for k, v in KIT.far.items() if v}, "solid": solid}, f, separators=(",", ":"))
    print(len(KIT.pieces), "pieces,", sum(m.tris() for m in KIT.pieces.values()), "triangles")


if __name__ == "__main__":
    main()
