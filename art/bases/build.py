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
from art.places.kit.materials import linear, spec
from art.places.kit.screens import page

MATERIALS["film"] = _m("#D9E3DA", 0.2, 0.0, alpha=0.2, double=True)  # greenhouse sheet
MATERIALS["tent_cloth"] = _m("#B8653A", 0.9, 0.0)

from art.places.kits.harrow import KIT as HARROW, lattice  # noqa: E402
from art.places.kits.lantern import KIT as LANTERN  # noqa: E402
from . import machines as mc  # noqa: E402
from . import rooms, shell  # noqa: E402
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


PANEL = {"door_panel": (-1.05, 1.35, 0.40), "door_panel_shutter": (-4.02, 1.35, 0.40), "door_panel_tent": (-1.0, 1.25, 1.1)}


def panel(m, lit, at, post=False):
    """The base's own screen, beside a door that leads outside: laid where the leaf is laid, on the wall behind `at`, facing in."""
    x, y, z = at
    p = lambda *v: np.add(at, v)
    m.box("blue_grey", (0.36, 0.46, 0.07), p(0, 0, 0.035), bevel=0.012, color=1.15)
    m.box("plastic", (0.31, 0.25, 0.012), p(0, 0.07, 0.073), bevel=0.004, color="#1B1D1F")
    m.box("glass_dark", (0.28, 0.21, 0.002), p(0, 0.07, 0.0795), bevel=0)
    page(lit, "base", (0.28, 0.21), p(0, 0.07, 0.0825))
    for k, c in enumerate(("#3E7A52", "#C9C2B4", "#C9C2B4", "#A33A26")):  # keys, big enough for a gloved hand
        m.box("plastic", (0.056, 0.04, 0.012), p(-0.108 + 0.072 * k, -0.115, 0.074), bevel=0.005, color=c)
    m.text("plastic", "BASE CONTROL", 0.022, p(0, -0.182, 0.0702), depth=0.0006, color=mc.CREAM)
    for u in (-0.16, 0.16):
        for v in (-0.21, 0.21):
            m.cyl("steel_satin", 0.008, 0.005, p(u, v, 0.07), rx(90), seg=6)
    if post:
        m.box("steel_dark", (0.07, y - 0.02, 0.05), (x, (y - 0.02) / 2, z - 0.02), bevel=0.006)
        m.box("steel_dark", (0.26, 0.02, 0.2), (x, 0.01, z), bevel=0.004)
        m.tube("rubber", smooth_path([(x + 0.05, y - 0.22, z + 0.01), (x + 0.055, 0.6, z), (x + 0.05, 0.02, z)], 4), 0.011, seg=7)
    else:
        m.tube("steel", [(x, y + 0.22, z + 0.022), (x, y + 0.9, z + 0.022)], 0.013, seg=10, color=BAND)


for name, at in PANEL.items():
    pair(name, lambda m, lit: panel(m, lit, at, name.endswith("tent")))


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
    """Air plant that sits on a crown at y=0: a cased unit with two fans, a coil behind fins, and pipes down into the roof."""
    m.box("wall_panel", (1.5, 0.6, 2.2), (0, 0.33, 0), bevel=0.02, color=TAN)
    m.box("wall_panel", (1.54, 0.05, 2.24), (0, 0.61, 0), bevel=0.012, color=BAND)
    for s in (-1, 1):
        m.box("steel_dark", (0.1, 0.3, 2.3), (s * 0.62, -0.08, 0), bevel=0.01)
    for z in (-0.55, 0.55):
        mc.fan(m, 0.4, (0, 0.635, z))
    for s in (-1, 1):  # the coil: dark, with bright fins and a frame
        m.box("black", (0.01, 0.4, 1.96), (s * 0.752, 0.35, 0), bevel=0)
        for i in range(28):
            m.box("steel_satin", (0.022, 0.4, 0.006), (s * 0.755, 0.35, -0.945 + 0.07 * i), bevel=0)
        for y in (0.14, 0.56):
            m.box("wall_panel", (0.035, 0.04, 2.04), (s * 0.76, y, 0), bevel=0.006, color=BAND)
        for z in (-1.0, 0.0, 1.0):
            m.box("wall_panel", (0.035, 0.44, 0.04), (s * 0.76, 0.35, z), bevel=0.006, color=BAND)
    m.box("wall_panel", (0.62, 0.4, 0.02), (0.3, 0.34, 1.105), bevel=0.006, color=TAN)
    m.box("steel_satin", (0.03, 0.1, 0.02), (0.07, 0.34, 1.12), bevel=0.004)
    for x, r in ((-0.5, 0.05), (-0.32, 0.03)):
        m.tube("steel_dark" if r > 0.04 else "steel", smooth_path([(x, 0.3, 1.08), (x, 0.3, 1.26), (x, 0.18, 1.34), (x, -0.25, 1.34)], 5), r, seg=12)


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
    """A roof vent: a flanged pipe under a rain cap on three stays, with mesh between."""
    m.lathe("steel", [(0.42, -0.06), (0.42, 0.0), (0.3, 0.02), (0.27, 0.05), (0.27, 0.42)], seg=28, color=BAND, crease=40)
    m.lathe("black", [(0.25, 0.4), (0.25, 0.62)], seg=24)
    for k in range(18):
        d = ry(20 * k) @ np.array([0.262, 0, 0])
        m.rod("steel_satin", d + [0, 0.42, 0], d + [0, 0.63, 0], 0.005, seg=4)
    m.lathe("steel_dark", [(0.4, 0.6), (0.42, 0.585), (0.43, 0.6), (0.36, 0.72), (0.2, 0.8), (0, 0.83)], seg=28, crease=50)
    m.lathe("steel_dark", [(0.0, 0.66), (0.4, 0.6)][::-1], seg=28)
    for k in range(8):
        m.cyl("steel_satin", 0.016, 0.014, ry(45 * k) @ np.array([0.36, 0.01, 0]), seg=6)


# ---------------------------------------------------------------- inside
def reuse(name, kit, old, turn=0.0, scale=1.0, at=(0, 0, 0)):
    KIT.add(name, Mesh().merge(kit.pieces[old], at, ry(turn), scale), 60)


reuse("in_bunk", HARROW, "hp_bunk", -90)  # along Z, open to +X
reuse("in_stove", HARROW, "hp_stove", 90)
reuse("in_toolbox", HARROW, "hp_toolbox", 90)
for c in ("lettuce", "tomato", "wheat", "berry", "chard", "bean"):
    for part, far, near in (("", 9, 0), ("_near", 3, 0), ("_far", 150, 8.4)):  # as the gardens of Lantern show them
        KIT.add(f"crop_{c}{part}", Mesh().merge(LANTERN.pieces[f"lg_bed_{c}{part.replace('near', 'fine')}"], (0, 0, 0), ry(90), (0.68, 1, 1), col=not part), far, near=near)


rooms.register(KIT)


@piece(far=90)
def in_hoist(m):
    """Travelling hoist on two roof rails, 14.4 m along Z: I-beams hung from the crown, a bridge on wheels, a chain and a hook."""
    for x in (-2.2, 2.2):
        m.box("yellow", (0.02, 0.2, 14.4), (x, 3.85, 0), bevel=0, color=YEL)
        for y in (3.74, 3.96):
            m.box("yellow", (0.14, 0.02, 14.4), (x, y, 0), bevel=0.004, color=YEL)
        for z in (-7.1, 7.1):
            m.box("red", (0.16, 0.16, 0.05), (x, 3.84, z), bevel=0.01)
        for z in (-6, -2, 2, 6):
            m.box("steel_dark", (0.12, 0.2, 0.12), (x, 4.05, z), bevel=0.006)
        m.box("steel_dark", (0.3, 0.14, 0.62), (x, 3.66, 1.2), bevel=0.012)
        for z in (0.98, 1.42):
            for e in (-1, 1):
                m.cyl("steel_satin", 0.055, 0.03, (x + e * 0.045 - 0.015, 3.8, z), rz(-90), seg=18)
    m.box("yellow", (4.6, 0.2, 0.03), (0, 3.55, 1.2), bevel=0, color=YEL)
    for y in (3.44, 3.66):
        m.box("yellow", (4.6, 0.025, 0.16), (0, y, 1.2), bevel=0.005, color=YEL)
    m.text("plastic", "1000 KG", 0.12, (-1.1, 3.5, 1.2155), depth=0.001, color="#26282A")
    at = np.array([0.4, 3.24, 1.2])
    m.box("blue_grey", (0.34, 0.26, 0.26), at, bevel=0.03, color=1.2)
    m.lathe("steel_dark", [(0.11, 0), (0.12, 0.02), (0.12, 0.2), (0.09, 0.24), (0, 0.24)], at + [0.17, 0, 0], rz(-90), seg=22)
    m.lathe("steel_dark", [(0.11, 0), (0.12, 0.02), (0.12, 0.12), (0, 0.15)], at - [0.17, 0, 0], rz(90), seg=22)
    for e in (-1, 1):
        m.box("steel_dark", (0.22, 0.24, 0.02), at + [0, 0.2, e * 0.1], bevel=0.004)
    t = np.arange(3.1, 2.42, -0.045)
    for i, y in enumerate(t):  # links, each a quarter turn from the last
        q = ry(90 * (i % 2))
        a = np.linspace(0, 2 * math.pi, 9)
        m.tube("steel_satin", (np.array([0.4, y, 1.2]) + np.column_stack([0.013 * np.cos(a), 0.03 * np.sin(a), 0 * a]) @ q.T), 0.006, seg=5, caps=False)
    m.lathe("yellow", [(0.03, 0), (0.06, 0.03), (0.06, 0.1), (0.03, 0.14), (0, 0.14)], (0.4, 2.31, 1.2), seg=18, color=YEL)
    hook = smooth_path([(0.4, 2.32, 1.2), (0.4, 2.24, 1.2), (0.46, 2.17, 1.2), (0.46, 2.1, 1.2), (0.4, 2.05, 1.2), (0.34, 2.09, 1.2), (0.325, 2.15, 1.2)], 5)
    m.tube("steel_satin", hook, 0.019, seg=10)
    m.rod("steel_satin", (0.325, 2.15, 1.2), (0.405, 2.235, 1.2), 0.005, seg=5)
    m.tube("rubber", smooth_path([(0.24, 3.14, 1.3), (0.2, 2.4, 1.34), (0.2, 1.5, 1.34)], 4), 0.011, seg=7)
    m.box("yellow", (0.07, 0.2, 0.055), (0.2, 1.42, 1.34), bevel=0.014, color=YEL)
    for k, c in enumerate(("red", "black", "black")):
        m.cyl(c, 0.014, 0.01, (0.2, 1.48 - 0.05 * k, 1.367), rx(90), seg=14)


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


def tent_skin(m, deg, low, high, off=(0, 0, 0), turn=(-22.5, 22.5)):
    """An eighth of the dome round `deg`, or the part of it between the angles `turn`, both sides of it. Closer steps near
    the crown, where it curves. The cloth is a little slack between its ribs."""
    t0, t1 = turn
    for inner, mat, color in ((False, "tent_cloth", 1.0), (True, "cloth", (0.75, 0.55, 0.42))):
        top = high * (0.96 if inner and high > FLAP else 1.0)
        h = lambda v: low + (top - low) * (1 - (1 - v) ** (2 if high > FLAP else 1))
        def cloth(u, v):
            a = t0 + (t1 - t0) * (1 - u if inner else u)
            p = tent_at(deg + a, h(v), inner)
            slack = 0.03 * (1 - (a / 22.5) ** 2) * math.sin(math.pi * min(h(v) / 2.75, 1)) + 0.004 * math.sin(a * 1.1 + 5 * h(v))
            return p * [1 + slack / 2, 1, 1 + slack / 2] + off
        m.sheet(mat, cloth, max(2, round((t1 - t0) / 4)), 12 if high > FLAP else 8, color=color, both=False)


def tent_hem(m, deg, off=(0, 0, 0)):
    edge = ((2.25, -0.05), (2.25, 0.18), (2.05, 0.26))
    for (r0, y0), (r1, y1) in zip(edge, edge[1:]):
        m.sheet("cloth", lambda u, v: ry(deg + 45 * (u - 0.5)) @ np.array([0, y0 + (y1 - y0) * v, r0 + (r1 - r0) * v]) + off, 4, 1, color=(0.5, 0.3, 0.2))


def tent(m, lit, near):
    """Air-filled shelter over a hoop frame, one cell. The eighth on each side is only there above FLAP: a flap or
    a doorway fills the rest."""
    for k in range(8):
        tent_skin(m, 45 * k, FLAP if k % 2 == 0 else 0.0, 2.75)
        d = ry(45 * k + 22.5)
        m.tube("cloth", np.column_stack([TENT, 0 * TENT_A]) @ d.T, 0.09, seg=6, color=(0.62, 0.36, 0.24), caps=False)
        m.tube("cloth", np.column_stack([TENT[:-1] * [0.945, 0.95], 0 * TENT_A[:-1]]) @ d.T, 0.05, seg=8, color=(0.5, 0.34, 0.26), caps=False)  # its twin inside
        for y in (0.45, 1.1, 1.75):  # the rib is laced to the cloth
            p = tent_at(45 * k + 22.5, y)
            m.tube("cloth", [p + d @ np.array(v) for v in ((0.0, -0.05, -0.12), (0.1, 0, -0.07), (0.1, 0, 0.07), (0.0, 0.05, 0.12))], 0.008, seg=5, color=(0.3, 0.24, 0.2), caps=False)
        if k % 2:
            tent_hem(m, 45 * k)
            m.collide((1.62, 2.2, 0.12), ry(45 * k) @ np.array([0, 1.1, 1.92]), ry(45 * k))
    m.lathe("steel_dark", [(0, -0.1), (2.3, -0.1), (2.3, 0.0), (0, 0.0)], seg=48)
    for x in np.linspace(-1.8, 1.8, 7):  # bearers under the floor
        l = 2 * math.sqrt(2.25 ** 2 - x * x)
        m.box("steel_dark", (0.08, 0.1, l), (x, -0.14, 0), bevel=0, color=0.8)
    m.lathe("cloth", [(1.86, 0.002), (0, 0.002)], seg=48, color=(0.33, 0.35, 0.3))  # groundsheet
    for k in range(1, 8, 2):  # a roll of cloth along the foot of each wall
        m.tube("cloth", [tent_at(45 * k + a, 0.03, True) * [0.985, 1, 0.985] for a in np.linspace(-22.5, 22.5, 7)], 0.045, seg=7, color=(0.3, 0.3, 0.26), caps=False)
    m.lathe("cloth", [(0.0, 2.755), (0.2, 2.75), (0.3, 2.72)][::-1], seg=24, color=(0.5, 0.3, 0.2))  # patch over the crown, and a vent in it
    m.lathe("steel_satin", [(0.1, 2.75), (0.1, 2.8), (0.06, 2.83), (0, 2.83)], seg=20)
    # A lamp on a cord.
    m.rod("plastic", (0, 2.36, 0), (0, 2.64, 0), 0.005, seg=6, color="#26282A")
    m.lathe("enamel", [(0.13, 2.27), (0.1, 2.33), (0.03, 2.37), (0, 2.375)], seg=24, color="#4F6A5C", crease=60)
    m.lathe("enamel", [(0, 2.36), (0.03, 2.355), (0.095, 2.32), (0.126, 2.27)], seg=24, color="#D8D2C4", crease=60)
    lit.sphere("lamp_warm", 0.05, (0, 2.3, 0), seg=14, rings=8)
    # The bunk stands across a corner, clear of all four doorways.
    q = ry(45)
    at = lambda x, y, z=0.0: q @ np.array([x, y, z])
    rooms.tent_things(m, near)
    m.collide((4.2, 0.2, 4.2), (0, -0.1, 0)).collide((0.7, 0.45, 1.8), at(-1.3, 0.23), q)
    m.collide((0.66, 0.38, 0.48), (1.2, 0.19, 0.9), ry(-55)).collide((0.48, 0.32, 0.4), (0.98, 0.16, -1.16), ry(222))


_near = Mesh()
pair("tent", lambda m, lit: tent(m, lit, _near))
KIT.add("tent_near", _near, rooms.NEAR)


def tent_shut(m, deg, off=(0, 0, 0), hole=None):
    """The cloth in place of a doorway, with a hole (degrees to each side, bottom, top) if it has a window."""
    if hole:
        a, y0, y1 = hole
        tent_skin(m, deg, 0.0, y0, off)
        tent_skin(m, deg, y1, FLAP, off)
        for turn in ((-22.5, -a), (a, 22.5)):
            tent_skin(m, deg, y0, y1, off, turn)
    else:
        tent_skin(m, deg, 0.0, FLAP, off)
    for inner in (False, True):  # the zip down one side of the flap
        k = 0.975 if inner else 1.012
        for a in (-19.0, 19.0):
            m.tube("cloth", [tent_at(deg + a, y, inner) * [k, 1, k] + off for y in np.linspace(0.06, FLAP - 0.02, 9)], 0.011, seg=5, color=(0.2, 0.17, 0.15), caps=False)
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
        b = q @ np.array([frame[i][0], frame[i][1], 1.9])
        return a + (b - a) * v + off
    m.sheet("cloth", f, n, 1, color=(0.62, 0.42, 0.32))
    m.sheet("cloth", lambda u, v: tent_at(deg + edge[round(u * n)][0], edge[round(u * n)][1], True) * (1 - v) + tent_at(deg + edge[round(u * n)][0], edge[round(u * n)][1]) * v + off,
            n, 1, color=(0.62, 0.42, 0.32))


def tent_side_door(m, lit):
    shell.door(m, "drum", "x", 1.87, C / 2, trim=False)
    tent_throat(m, 90)


def tent_end_door(m, lit):
    shell.door(m, "drum", "z", -C / 2 + 1.87, 0.0, trim=False)
    tent_throat(m, 180, (0, 0, C / 2))


pair("tent_side_door", tent_side_door)
pair("tent_end_door", tent_end_door)


def tent_window(m, lit):
    """A clear pane sewn into the cloth, with its flap rolled up above it."""
    tent_shut(m, 90, hole=(9.4, 1.05, 1.55))
    q, c = rz(10), np.array([1.99, 1.3, 0])
    at = lambda x, y, z: c + q @ np.array([x, y, z])
    for s in (-1, 1):
        m.box("cloth", (0.2, 0.07, 0.8), at(-0.05, s * 0.27, 0), q, bevel=0.03, color=(0.5, 0.3, 0.2))
        m.box("cloth", (0.2, 0.6, 0.07), at(-0.05, 0, s * 0.37), q, bevel=0.03, color=(0.5, 0.3, 0.2))
        m.box("cloth", (0.03, 0.2, 0.04), at(0.09, 0.33, s * 0.24), q, bevel=0, color=(0.5, 0.3, 0.2))
    m.box("glass", (0.02, 0.5, 0.7), at(0.012, 0, 0), q, bevel=0)
    m.cyl("cloth", 0.06, 0.8, at(0.06, 0.36, -0.4), rx(90), seg=10, color=(0.62, 0.36, 0.24))
    lit.sheet("pane_amber", lambda u, v: at(0.0, 0.48 * (v - 0.5), 0.68 * (0.5 - u)), 1, 1, both=False)  # the glow is seen from outside only


pair("tent_side_plain", tent_window)
tent_shut(KIT.add("tent_end_plain", Mesh()), 180, (0, 0, C / 2))


def wind_tower(m, lit):
    """Tubular tower with its hub at 15 m. The turning part is wind_rotor, whose axis is +Z."""
    m.lathe("wall_panel", [(0.42, 0), (0.36, 7.4)], seg=36, color=TAN)
    m.lathe("wall_panel", [(0.36, 7.4), (0.25, 14.6)], seg=36, color=TAN)
    for y, r, n in ((0.0, 0.56, 12), (7.34, 0.43, 12)):
        m.lathe("steel", [(r, 0), (r, 0.05), (r - 0.12, 0.06), (r - 0.12, 0.14)], (0, y, 0), seg=36, color=BAND)
        for k in range(n):
            m.cyl("steel_satin", 0.022, 0.025, ry(360 / n * k) @ np.array([r - 0.05, y + 0.05, 0]), seg=6)
    for y in (2.6, 5.0, 9.8, 12.2):
        r = 0.42 - 0.06 * y / 7.4 if y < 7.4 else 0.36 - 0.11 * (y - 7.4) / 7.2
        m.lathe("steel", [(r + 0.0005, -0.014), (r + 0.006, 0), (r + 0.0005, 0.014)], (0, y, 0), seg=36, color=BAND)
    # Nacelle: a rounded hood with a seam, louvres at the back, a wind vane and the lamp on a stalk.
    m.box("wall_panel", (0.72, 0.8, 1.9), (0, 15.0, -0.15), bevel=0.16, color=TAN)
    m.box("wall_panel", (0.735, 0.03, 1.6), (0, 14.9, -0.15), bevel=0, color=BAND)
    m.lathe("steel_dark", [(0.36, 0), (0.36, 0.06), (0.27, 0.1), (0.27, 0.14)], (0, 14.49, 0), seg=30)
    for i in range(5):
        m.box("steel_dark", (0.4, 0.03, 0.05), (0, 14.84 + 0.075 * i, -1.1), rx(-30), bevel=0)
    m.rod("steel_satin", (0.18, 15.38, -0.8), (0.18, 15.85, -0.8), 0.014, seg=8, caps=True)
    m.box("steel_satin", (0.008, 0.11, 0.22), (0.18, 15.78, -0.92), bevel=0)
    # The door in the foot of the tower, in an oval frame, three steps up nothing: its sill is at the deck.
    m.box("steel", (0.6, 1.72, 0.1), (0, 0.92, 0.37), bevel=0.03, color=BAND)
    m.box("wall_panel", (0.5, 1.6, 0.03), (0, 0.92, 0.425), bevel=0.012, color=TAN)
    for y in (0.45, 1.4):
        m.rod("steel_satin", (-0.245, y - 0.05, 0.44), (-0.245, y + 0.05, 0.44), 0.012, seg=8, caps=True)
    m.box("steel_dark", (0.03, 0.12, 0.03), (0.19, 0.95, 0.455), bevel=0.006)
    m.box("yellow", (0.16, 0.14, 0.004), (0, 1.4, 0.4415), bevel=0, color=YEL)
    m.text("plastic", "!", 0.11, (0, 1.36, 0.4445), depth=0.0008, color="#26282A")
    mc.cabinet(m, (0.8, 1.3, 1.2), (1.6, 0, 0), ry(-90), label="INVERTER", doors=2)
    m.tube("rubber", smooth_path([(1.2, 0.3, -0.2), (0.85, 0.28, -0.2), (0.75, 0.06, -0.15), (0.36, 0.05, 0)], 5), 0.04, seg=10)
    m.cyl("steel_dark", 0.06, 0.05, (1.17, 0.3, -0.2), rz(-90), seg=14)
    m.rod("steel_dark", (0, 15.38, -0.8), (0, 15.47, -0.8), 0.03, seg=10)
    lit.sphere("lamp_red", 0.08, (0, 15.53, -0.8), seg=14, rings=8)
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
    """Battery cabinet, 1.2 m, its doors to +X."""
    mc.cabinet(m, (0.8, 1.2, 1.2), label="48 V STORE", doors=2)
    m.box("yellow", (0.824, 0.05, 1.206), (0, 1.0, 0), bevel=0.004, color=YEL)
    m.collide((0.8, 1.2, 1.2), (0, 0.6, 0))


@piece()
def sun_row(m):
    """Tilted row of panels, 9 m along X, facing +Z: cells behind glass in metal frames, on rails, with boxes and cables behind."""
    q = rx(32)
    p = lambda x, y, z: np.array([0, 1.3, 0]) + q @ np.array([x, y, z])
    for i in range(6):
        x = -3.75 + 1.5 * i
        m.box("plastic", (1.44, 0.012, 2.78), p(x, 0.012, 0), q, bevel=0, color=0.95)
        for s in (-1, 1):
            m.box("steel_satin", (0.03, 0.05, 2.84), p(x + s * 0.725, 0, 0), q, bevel=0.003)
            m.box("steel_satin", (1.42, 0.05, 0.03), p(x, 0, s * 1.405), q, bevel=0.003)
        m.box("steel_satin", (1.42, 0.04, 0.025), p(x, 0.004, 0), q, bevel=0)
        for a in range(4):
            for b in range(8):
                m.box("solar", (0.335, 0.004, 0.33), p(x + (a - 1.5) * 0.347, 0.02, (b - 3.5) * 0.343 + (0.02 if b > 3 else -0.02)), q, bevel=0, color=1.6)
        m.box("plastic", (0.16, 0.035, 0.12), p(x, -0.01, -1.05), q, bevel=0.006, color=0.25)
        if i < 5:
            m.tube("rubber", smooth_path([p(x + 0.07, -0.02, -1.05), p(x + 0.45, -0.09, -1.0), p(x + 1.05, -0.09, -1.0), p(x + 1.43, -0.02, -1.05)], 4), 0.009, seg=6)
    for z in (-0.8, 0.8):
        m.box("steel", (9.0, 0.07, 0.05), p(0, -0.06, z), q, bevel=0.003, color=BAND)
        for i in range(7):
            m.box("steel_satin", (0.05, 0.012, 0.07), p(-4.47 + 1.49 * i, 0.03, z), q, bevel=0.002)
    for x in (-4, 0, 4):
        m.box("steel_dark", (0.08, 0.1, 2.1), p(x, -0.145, 0), q, bevel=0.005)
        b = p(x, -0.19, -0.1)
        m.box("steel_dark", (0.3, 0.02, 0.3), (x, 0.01, b[2]), bevel=0.003)
        m.beam("steel_dark", (x, 0, b[2]), b, 0.1)
        h = p(x, -0.19, 0.8)
        m.beam("steel_dark", (x, 0.35, b[2]), h, 0.05)
        for u in (-0.11, 0.11):
            for v in (-0.11, 0.11):
                m.cyl("steel_satin", 0.014, 0.014, (x + u, 0.02, b[2] + v), seg=6)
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
    mc.vessel(m, 0.62, 3.4, (-1.4, 0.95, 0.2), TAN, BAND)
    for z in (-0.8, 1.2):
        mc.saddle(m, 0.62, (-1.4, 0.95, z), 0.16)
        mc.strap(m, 0.62, (-1.4, 0.95, z), BAND)
    m.tube("steel", smooth_path([(-1.4, 1.5, 0.2), (-1.4, 1.85, 0.2), (-0.8, 1.9, 0.2), (-0.2, 1.6, 0.2)], 6), 0.05, seg=14)
    m.cyl("steel_dark", 0.1, 0.035, (-0.23, 1.62, 0.2), rz(70), seg=20)
    m.cyl("steel_dark", 0.1, 0.03, (-1.4, 1.565, 0.2), seg=20)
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
    """A rack of five tall bottles, along X, chained in, their valves joined to one pipe."""
    for i in range(5):
        x = (i - 2) * 0.36
        mc.ps.gas_bottle(m, (x, 0.06, 0), 180, "#6F7C80" if i % 2 else "#4F6A5C", 1.5, 0.155, band="#C9C2B4")
        m.tube("steel_satin", smooth_path([(x, 1.5, 0.02), (x, 1.62, 0.1), (x, 1.62, 0.2)], 4), 0.008, seg=6)
    m.box("grating", (1.9, 0.03, 0.44), (0, 0.045, 0), bevel=0)
    for s in (-1, 1):
        m.box("steel_dark", (1.94, 0.08, 0.03), (0, 0.04, s * 0.22), bevel=0.004)
        m.box("yellow", (0.05, 1.66, 0.05), (s * 0.95, 0.83, 0.2), bevel=0.006, color=YEL)
        m.beam("yellow", (s * 0.95, 1.1, 0.2), (s * 0.95, 0.06, -0.2), 0.035, color=YEL)
    for y in (0.5, 1.1):
        m.box("yellow", (1.9, 0.07, 0.03), (0, y, 0.2), bevel=0.006, color=YEL)
        t = np.linspace(-0.95, 0.95, 21)
        m.tube("steel_satin", np.column_stack([t, 0 * t + y - 0.02, -0.17 - 0.02 * np.abs(np.cos((t / 0.36) * np.pi))]), 0.009, seg=5)
        for x in (-0.95, 0.95):
            m.rod("steel_satin", (x, y - 0.02, -0.19), (x, y, 0.2), 0.009, seg=5)
    m.rod("steel_satin", (-0.95, 1.62, 0.2), (0.95, 1.62, 0.2), 0.016, seg=10, caps=True)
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
    """Lying pressure tank, 4 m along Z on two cradles, with a dome on top, a level glass and a drain."""
    at = (0, 1.25, 0)
    mc.vessel(m, 0.95, 4.0, at, TAN, BAND)
    for z in (-1.0, 1.0):
        mc.saddle(m, 0.95, (0, 1.25, z), 0.24)
        mc.strap(m, 0.95, (0, 1.25, z), BAND)
    m.lathe("steel", [(0.3, -0.06), (0.3, 0.1), (0.38, 0.1), (0.38, 0.15), (0.3, 0.16), (0.22, 0.2), (0, 0.22)], (0, 2.18, 0), seg=28, color=BAND)
    for k in range(10):
        m.cyl("steel_satin", 0.018, 0.016, ry(36 * k) @ np.array([0.34, 2.33, 0]), seg=6)
    mc.pw.valve(m, (0, 2.38, 0), 0, 1.1)
    # A safety valve, and a level glass with its two taps on the +X side.
    m.lathe("gold_foil", [(0.04, 0), (0.04, 0.12), (0.07, 0.14), (0.07, 0.2), (0.03, 0.24), (0.03, 0.32), (0, 0.32)], (0, 2.19, -0.8), seg=16)
    x = 0.95
    m.rod("glass", (x + 0.1, 0.9, 0.0), (x + 0.1, 1.6, 0.0), 0.02, seg=12)
    m.rod("teal", (x + 0.1, 0.9, 0.0), (x + 0.1, 1.36, 0.0), 0.012, seg=8)
    for y in (0.9, 1.6):
        m.rod("steel_satin", (x - 0.07, y, 0), (x + 0.12, y, 0), 0.016, seg=8, caps=True)
        m.cyl("red", 0.03, 0.012, (x + 0.12, y, 0), rz(-90), seg=14)
    m.tube("steel", smooth_path([(0, 0.32, 0.3), (0, 0.2, 0.3), (0.1, 0.16, 0.3), (0.6, 0.16, 0.3)], 4), 0.045, seg=12, color=BAND)
    m.cyl("steel_dark", 0.07, 0.04, (0.6, 0.16, 0.3), rz(-90), seg=16)
    m.collide((1.9, 2.2, 4.0), (0, 1.1, 0))


@piece()
def well_head(m):
    """Bore head with a small derrick, 6 m: a crown sheave, the string through a flanged head, and a pump joined to it."""
    lattice(m, 1.6, 0, 5.6, "steel_dark", 1.2, 5, 0.09, 0.045, 0.5)
    for s in (-1, 1):
        m.box("yellow", (0.7, 0.22, 0.08), (0, 5.68, s * 0.24), bevel=0.012, color=YEL)
        m.box("yellow", (0.08, 0.22, 0.56), (s * 0.31, 5.68, 0), bevel=0.012, color=YEL)
        m.prism("steel_dark", [(-0.14, 0), (0.14, 0), (0.05, -0.34), (-0.05, -0.34)], 0.02, (0, 5.79, s * 0.1 - 0.01), rx(90))
    m.lathe("steel_satin", [(0.23, -0.05), (0.19, -0.015), (0.19, 0.015), (0.23, 0.05), (0, 0.05)], (0, 6.06, 0), rx(90), seg=28, crease=30)
    m.cyl("steel_satin", 0.22, 0.1, (0, 6.06, -0.05), rx(90), seg=28)
    m.rod("steel_dark", (0, 6.06, -0.13), (0, 6.06, 0.13), 0.035, seg=14, caps=True)
    m.box("steel_dark", (0.62, 0.05, 0.26), (0, 5.79, 0), bevel=0.006)
    m.cyl("steel_bright", 0.08, 5.0, (0, 0.6, 0), seg=16)
    for y in (2.1, 3.9):
        m.lathe("steel_satin", [(0.08, 0), (0.105, 0.02), (0.105, 0.2), (0.08, 0.22)], (0, y, 0), seg=18)
    m.rod("steel_satin", (0.19, 5.95, 0), (0.1, 5.5, 0), 0.01, seg=6)
    m.lathe("steel", [(0.34, 0), (0.34, 0.06), (0.22, 0.07), (0.22, 0.34), (0.34, 0.35), (0.34, 0.45), (0.2, 0.46), (0.17, 0.62), (0.24, 0.63), (0.24, 0.72), (0.085, 0.73)], seg=28, color=BAND, crease=30)
    for k in range(10):
        m.cyl("steel_satin", 0.02, 0.026, ry(36 * k) @ np.array([0.29, 0.445, 0]), seg=6)
    mc.cabinet(m, (0.62, 0.9, 1.2), (1.5, 0, 0), ry(0), label="PUMP")
    m.tube("steel", smooth_path([(0.2, 0.22, 0), (0.6, 0.22, 0), (1.22, 0.22, 0)], 3), 0.075, seg=14, color=BAND)
    for x in (0.46, 1.16):
        m.lathe("steel", [(0.13, -0.02), (0.13, 0.02)], (x, 0.22, 0), rz(-90), seg=20, color=BAND)
        m.cyl("steel", 0.13, 0.04, (x - 0.02, 0.22, 0), rz(-90), seg=20, color=BAND)
    m.tube("steel", smooth_path([(1.35, 0.85, 0.4), (1.35, 1.12, 0.45), (1.35, 1.2, 0.8), (1.35, 1.2, 1.7), (1.35, 1.05, 1.9), (1.35, 0.0, 1.9)], 4), 0.06, seg=12, color=BAND)
    m.cyl("steel_dark", 0.12, 0.03, (1.35, 0, 1.9), seg=18)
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
    """The drive that rides up and down the drill string: a gearbox between two motors, on guide rollers, with its hoses.
    The game moves it between 3 m and 11 m."""
    m.box("yellow", (0.9, 0.7, 0.8), (0, 0.05, 0), bevel=0.03, color=YEL)
    m.box("yellow", (0.7, 0.3, 0.62), (0, 0.5, 0), bevel=0.05, color=YEL)
    for s in (-1, 1):
        m.lathe("blue_grey", [(0.16, -0.5), (0.2, -0.47), (0.2, 0.3), (0.16, 0.36), (0, 0.36)], (s * 0.6, 0.1, 0), seg=24, color=1.2, crease=50)
        for k in range(9):
            m.lathe("blue_grey", [(0.2, 0), (0.235, 0.006), (0.235, 0.018), (0.2, 0.024)], (s * 0.6, -0.3 + 0.06 * k, 0), seg=24, color=1.1)
        m.box("steel_dark", (0.14, 0.18, 0.2), (s * 0.6, 0.28, 0.24), bevel=0.01)
        m.box("steel_dark", (0.1, 0.12, 1.1), (s * 0.3, 0.3, 0), bevel=0.01)
        for z in (-0.58, 0.58):
            m.rod("steel_satin", (s * 0.3 - 0.06, 0.3, z), (s * 0.3 + 0.06, 0.3, z), 0.08, seg=18, caps=True)
        m.tube("rubber", smooth_path([(s * 0.6, 0.45, 0), (s * 0.62, 0.72, 0.02), (s * 0.4, 0.86, 0.05), (s * 0.2, 0.66, 0.05)], 5), 0.028, seg=8)
    m.lathe("steel_satin", [(0.15, 0.63), (0.15, 0.78), (0.24, 0.8), (0.24, 0.86), (0.13, 0.88)], seg=22, crease=30)
    m.lathe("steel", [(0.13, -0.95), (0.24, -0.94), (0.24, -0.7), (0.17, -0.66), (0.17, -0.5), (0.3, -0.48), (0.3, -0.3)], seg=24, crease=30)
    for k in range(8):
        m.cyl("steel_satin", 0.02, 0.018, ry(45 * k) @ np.array([0.27, -0.478, 0]), rx(180), seg=6)
    mc.label(m, "KEEP CLEAR", 0.07, (0, 0.1, 0.399), color="#26282A")


@piece()
def hopper(m):
    """Ore bin and its short belt: a ribbed bin with a rim and a slide gate, broken rock in it, and a belt on rollers."""
    o = ry(45)
    m.lathe("yellow", [(0.25, 0.9), (1.15, 2.0), (1.15, 2.9), (1.09, 2.9), (1.09, 2.0), (0.2, 0.95)], rot=o, seg=4, color=YEL, crease=10)
    h = 1.15 / math.sqrt(2)
    for k in range(4):
        q = ry(90 * k)
        m.box("yellow", (2 * h + 0.1, 0.07, 0.08), q @ np.array([0, 2.88, h + 0.02]), q, bevel=0.01, color=YEL)
        m.box("yellow", (2 * h + 0.06, 0.05, 0.05), q @ np.array([0, 2.02, h + 0.015]), q, bevel=0.008, color=YEL)
        for x in (-0.4, 0.0, 0.4):
            m.box("yellow", (0.05, 0.84, 0.05), q @ np.array([x, 2.44, h + 0.015]), q, bevel=0.006, color=YEL)
    for s in (-1, 1):
        for t in (-1, 1):
            m.beam("steel_dark", (s * 0.75, 0, t * 0.75), (s * 0.75, 2.1, t * 0.75), 0.11)
            m.box("steel_dark", (0.26, 0.02, 0.26), (s * 0.75, 0.01, t * 0.75), bevel=0.003)
        m.beam("steel_dark", (-0.75, 0.25, s * 0.75), (0.75, 1.2, s * 0.75), 0.05)
    m.box("steel_dark", (0.5, 0.1, 0.5), (0, 0.9, 0), bevel=0.01)
    m.box("steel_satin", (0.5, 0.02, 0.34), (0.16, 0.9, 0), bevel=0.003)
    m.rod("red", (0.4, 0.9, -0.12), (0.4, 0.9, 0.12), 0.018, seg=8, caps=True)
    rng = np.random.default_rng(5)  # a heap of broken rock rather than a ball
    for i in range(46):
        a, r = rng.uniform(0, 6.28), 0.74 * math.sqrt(rng.uniform(0, 1))
        k = rng.uniform(0.1, 0.2) * (1.15 - 0.4 * r)
        e = rng.uniform(0, 360, 3)
        x, z = np.clip([r * math.cos(a), r * math.sin(a)], -0.66, 0.66)
        f = rng.uniform(0.6, 0.9)
        m.lathe("rock", [(0, -k * f), (k * 0.8, -k * f * 0.5), (k, 0), (k * 0.7, k * f * 0.7), (0, k * f)], (x, 2.5 + 0.24 * (0.8 - r), z), rx(e[0]) @ ry(e[1]), seg=6, color=rng.uniform(0.6, 0.95), crease=10)
    m.box("rock", (1.5, 0.05, 1.5), (0, 2.46, 0), bevel=0, color=0.5)
    # The belt: a frame of two channels with cross ties, a drum at each end, rollers, and the belt round them.
    a, b = np.array([0.9, 3.12, 0]), np.array([3.2, 1.0, 0])
    d = (b - a) / np.linalg.norm(b - a)
    n = np.array([-d[1], d[0], 0])
    L = np.linalg.norm(b - a)
    rot = np.column_stack([d, n, [0, 0, 1]])
    at = lambda u, v, w=0.0: a + d * u + n * v + np.array([0, 0, w])
    for s in (-1, 1):
        m.box("steel_dark", (L, 0.12, 0.03), at(L / 2, 0, s * 0.27), rot, bevel=0.004)
    for i in range(9):
        m.rod("steel_satin", at(0.12 + i * (L - 0.24) / 8, 0.045, -0.26), at(0.12 + i * (L - 0.24) / 8, 0.045, 0.26), 0.035, seg=10)
    belt = [at(0, 0.09), at(L, 0.09), at(L + 0.085, 0), at(L, -0.085), at(0, -0.085), at(-0.085, 0), at(0, 0.09)]
    for i in range(6):
        u, v = belt[i], belt[i + 1]
        m.beam("rubber", u, v, 0.012, 0.44)
    for u in (0, L):
        m.rod("steel_dark", at(u, 0, -0.3), at(u, 0, 0.3), 0.075, seg=18, caps=True)
    for i in range(12):
        m.box("rubber", (0.02, 0.025, 0.4), at(0.15 + i * (L - 0.3) / 11, 0.105), rot, bevel=0.004)
    m.box("blue_grey", (0.3, 0.2, 0.2), at(0.1, 0, 0.385), rot, bevel=0.02, color=1.2)
    for s in (-1, 1):
        m.beam("steel_dark", at(L * 0.72, -0.05, s * 0.27), (at(L * 0.72, 0)[0] + 0.15, 0, s * 0.42), 0.06)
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
    """Refuelling point beside a pad: a pump with a readable face, a hose on its reel and a nozzle in its holster."""
    m.box("steel_dark", (0.9, 0.08, 0.7), (0, 0.04, 0), bevel=0.01)
    m.box("yellow", (0.8, 1.52, 0.6), (0, 0.84, 0), bevel=0.03, color=YEL)
    m.box("steel_dark", (0.86, 0.06, 0.66), (0, 1.62, 0), bevel=0.015)
    q = ry(180)
    m.box("black", (0.62, 0.42, 0.012), (0, 1.28, -0.303), bevel=0.004)
    page(m, "notes", (0.4, 0.28), (0.07, 1.3, -0.311), q)
    for k, c in enumerate(("green", "red")):
        m.cyl(c, 0.028, 0.02, (-0.23, 1.38 - 0.11 * k, -0.308), rx(-90), seg=18, bevel=0.004)
    m.box("yellow", (0.66, 0.72, 0.014), (0, 0.55, -0.304), bevel=0.006, color=YEL)
    mc.label(m, "SHIP FUEL", 0.07, (0, 0.76, -0.3095), q)
    m.box("steel_satin", (0.02, 0.12, 0.02), (-0.28, 0.5, -0.318), bevel=0.004)
    # The reel on the side: flanges, a drum and the hose wound on it, three layers deep.
    c = np.array([0.43, 0.95, 0.0])
    o = rz(-90)
    m.cyl("steel_dark", 0.05, 0.3, c - [0.02, 0, 0], o, seg=14)
    for x in (0.03, 0.235):
        m.lathe("steel_dark", [(0.05, 0), (0.33, 0), (0.33, 0.014), (0.05, 0.014)], c + [x, 0, 0], o, seg=32)
    t = np.linspace(0, 2 * math.pi * 5, 90)
    m.tube("rubber", np.column_stack([c[0] + 0.064 + 0.0055 * t, c[1] + 0.25 * np.cos(t), c[2] + 0.25 * np.sin(t)]), 0.02, seg=7)
    m.cyl("steel_dark", 0.235, 0.19, c + [0.04, 0, 0], o, seg=28)
    m.tube("rubber", smooth_path([(0.6, 0.95, -0.25), (0.6, 0.5, -0.27), (0.56, 0.1, -0.4), (0.3, 0.03, -0.55), (-0.1, 0.03, -0.55), (-0.5, 0.05, -0.42), (-0.52, 0.5, -0.2), (-0.5, 0.86, -0.12)], 6), 0.02, seg=8)
    m.box("steel_dark", (0.1, 0.2, 0.14), (-0.44, 0.95, -0.1), bevel=0.01)
    m.rod("steel_satin", (-0.5, 0.84, -0.12), (-0.49, 1.14, -0.1), 0.032, seg=14, caps=True)
    m.tube("steel_dark", [(-0.52, 0.9, -0.12), (-0.58, 0.94, -0.12), (-0.58, 1.06, -0.11), (-0.52, 1.1, -0.11)], 0.01, seg=7)
    m.collide((0.9, 1.6, 0.7), (0, 0.8, 0))


def eye(m, at, q):
    """A weatherproof camera looking along +Z of `q`, 0.14 above the arm it stands on: body, sun hood, lens and bracket."""
    at = np.asarray(at, float)
    p = lambda *v: at + q @ np.array(v, float)
    m.box("white_panel", (0.18, 0.17, 0.4), at, q, bevel=0.03)
    m.box("white_panel", (0.22, 0.016, 0.5), p(0, 0.09, 0.04), q, bevel=0.006)
    m.lathe("steel_dark", [(0.07, 0), (0.07, 0.03), (0.055, 0.03), (0.05, 0.005)], p(0, 0, 0.198), q @ rx(90), seg=20)
    m.cyl("glass_dark", 0.053, 0.012, p(0, 0, 0.198), q @ rx(90), seg=20)
    m.cyl("steel_dark", 0.03, 0.08, p(0, -0.15, 0), seg=12)
    m.box("steel_dark", (0.1, 0.02, 0.14), p(0, -0.085, 0), q, bevel=0.004)


def watch_mast(m, lit):
    """Guyed lattice mast, 12 m. Its dish is radar_dish, which turns."""
    lattice(m, 1.0, 0, 11.4, "steel_dark", 1.3, 12, 0.07, 0.035, 0.7)
    m.box("grating", (0.95, 0.04, 0.95), (0, 11.45, 0), bevel=0)
    for s in (-1, 1):
        m.box("steel_dark", (0.99, 0.1, 0.05), (0, 11.43, s * 0.47), bevel=0.006)
        m.box("steel_dark", (0.05, 0.1, 0.99), (s * 0.47, 11.43, 0), bevel=0.006)
    m.cyl("steel_dark", 0.2, 0.06, (0, 11.44, 0), seg=24)
    for s in (-1, 1):  # bearers from the legs to the floor at the top
        m.box("steel_dark", (0.96, 0.08, 0.07), (0, 11.4, s * 0.34), bevel=0.005)
    for k in range(4):  # guys, each with a turnbuckle and a plate on the deck
        d = ry(45 + 90 * k)
        a, b = d @ np.array([0.36, 9, 0]), d @ np.array([3.0, 0.07, 0])
        m.rod("steel", a, b, 0.012, seg=6)
        u = (a - b) / np.linalg.norm(a - b)
        m.rod("steel_satin", b + u * 0.25, b + u * 0.55, 0.026, seg=8, caps=True)
        m.box("steel_dark", (0.24, 0.02, 0.24), d @ np.array([3.0, 0.01, 0]), d, bevel=0.003)
        m.box("steel_dark", (0.1, 0.1, 0.02), d @ np.array([3.0, 0.06, 0]), d, bevel=0.003)
    mc.cabinet(m, (0.5, 1.1, 0.7), (0.95, 0, 0), ry(0), label="RADAR")
    m.rod("steel_dark", (0, 9.52, -0.75), (0, 9.52, 0.75), 0.03, seg=12, caps=True)
    for z, q in ((-0.6, ry(180)), (0.6, ry(0))):
        eye(m, (0, 9.66, z), q)
    m.rod("steel_dark", (0.38, 11.47, 0.38), (0.38, 11.6, 0.38), 0.025, seg=10)
    lit.sphere("lamp_red", 0.07, (0.38, 11.65, 0.38), seg=14, rings=8)
    m.collide((1.1, 11.5, 1.1), (0, 5.75, 0))


pair("watch_mast", watch_mast)


@piece()
def mast_eyes(m):
    """Four more cameras on arms, lower down a watch mast."""
    for k in range(4):
        q = ry(90 * k)
        at = lambda *p: q @ np.array(p)
        m.rod("steel_dark", at(0, 6.2, 0), at(0, 6.2, 1.25), 0.03, seg=12, caps=True)
        m.rod("steel_dark", at(0, 5.5, 0.3), at(0, 6.2, 1.05), 0.02, seg=10)
        eye(m, at(0, 6.34, 1.15), q)
        m.tube("rubber", smooth_path([at(0.03, 6.3, 1.0), at(0.06, 6.15, 0.9), at(0.04, 6.16, 0.5), at(0.04, 6.16, 0.1)], 4), 0.01, seg=6)


@piece()
def shield_ring(m):
    """A wide wound coil on three insulated posts round the foot of a shield mast."""
    a = np.linspace(0, 2 * np.pi, 65)
    for j in range(7):
        t = 2 * math.pi * j / 7
        r = 1.5 + 0.082 * math.cos(t)
        m.tube("gold_foil", np.column_stack([r * np.cos(a), 0 * a + 2.3 + 0.082 * math.sin(t), r * np.sin(a)]), 0.039, seg=6, caps=False)
    for k in range(3):
        d = ry(120 * k)
        at = lambda y: d @ np.array([1.5, y, 0])
        m.box("steel_dark", (0.3, 0.025, 0.3), at(0.0125), d, bevel=0.004)
        for u in (-0.11, 0.11):
            for v in (-0.11, 0.11):
                m.cyl("steel_satin", 0.016, 0.016, d @ np.array([1.5 + u, 0.025, v]), seg=6)
        m.rod("steel_dark", at(0), at(1.72), 0.07, seg=20)
        m.lathe("steel_dark", [(0.07, 1.68), (0.11, 1.7), (0.11, 1.75), (0.06, 1.76)], at(0), seg=20, crease=30)
        prof = [(0.06, 1.75)]
        for i in range(4):
            y = 1.77 + 0.1 * i
            prof += [(0.15, y + 0.01), (0.155, y + 0.03), (0.08, y + 0.05), (0.08, y + 0.1)]
        m.lathe("white_panel", prof + [(0.06, 2.18)], at(0), seg=24, crease=45)
        m.box("steel_satin", (0.3, 0.03, 0.1), at(2.17), d, bevel=0.005)
        m.lathe("steel_satin", [(0.128, -0.04), (0.128, 0.04)], at(2.3), d @ rx(90), seg=24)
        for e in (-1, 1):
            m.lathe("steel_satin", [(0.128, 0), (0.07, 0.004)], at(2.3) + d @ np.array([0, 0, e * 0.04]), d @ rx(90 * e), seg=24)


@piece()
def radar_dish(m):
    """Turns about +Y; stands at the top of a watch mast. A curved reflector with a rim and ribs behind, and its horn on two arms."""
    m.lathe("steel_dark", [(0.17, 0), (0.17, 0.08), (0.12, 0.1), (0.12, 0.34)], seg=24, crease=30)
    m.box("steel_dark", (0.34, 0.2, 0.3), (0, 0.38, 0.12), bevel=0.03)
    f = lambda u, v: np.array([(u - 0.5) * 2.4, 0.3 + v * 0.8, 0.25 - 0.55 * (2 * u - 1) ** 2 - 0.15 * (2 * v - 1) ** 2])
    m.sheet("wall_panel", lambda u, v: f(u, v), 24, 8, color=TAN)
    m.sheet("wall_panel", lambda u, v: f(1 - u, v) + [0, 0, 0.02], 24, 8, color=BAND)
    t = np.linspace(0, 1, 17)
    for v in (0, 1):
        m.tube("steel_dark", [f(a, v) + [0, 0, 0.01] for a in t], 0.018, seg=7)
    for u in (0, 1):
        m.tube("steel_dark", [f(u, a) + [0, 0, 0.01] for a in t[::4]], 0.018, seg=7)
    for u in (0.2, 0.4, 0.6, 0.8):
        m.tube("steel_dark", [f(u, a) + [0, 0, 0.035] for a in t[::2]], 0.016, seg=6)
    m.tube("steel_dark", [f(a, 0.5) + [0, 0, 0.05] for a in t[3:14]], 0.022, seg=7)
    for s in (-1, 1):
        m.rod("steel_satin", (s * 0.12, 0.36, 0.0), (s * 0.08, 0.6, -0.75), 0.016, seg=8)
    m.box("steel_dark", (0.28, 0.14, 0.14), (0, 0.66, -0.79), bevel=0.012)
    m.box("black", (0.22, 0.09, 0.01), (0, 0.66, -0.717), bevel=0)


def gun_post(m, lit):
    """Armoured plinth. The part that aims is gun_head_1 to _3, at 2.9 m."""
    m.lathe("steel_dark", [(1.7, 0), (1.55, 0.5), (0.95, 1.1), (0.8, 2.6), (0.95, 2.9), (0, 2.9)], seg=8, color=1.35, crease=20)
    m.lathe("steel_dark", [(1.76, 0), (1.76, 0.05), (1.6, 0.06)], seg=8, color=1.1, crease=20)
    c = math.cos(math.pi / 8)
    for k in range(8):
        d = ry(45 * k + 22.5)
        # Hung armour on the skirt, bolted, with a gap all round it; then plates on the neck.
        t = math.degrees(math.atan2(0.15 * c, 0.5))
        m.box("blue_grey", (0.05, 0.42, 1.1), d @ np.array([1.625 * c + 0.024, 0.27, 0]), d @ rz(t), bevel=0.012, color=1.15)
        for z in (-0.45, 0.45):
            for y in (0.13, 0.41):
                m.cyl("steel_satin", 0.022, 0.02, d @ np.array([(1.7 - 0.3 * y) * c + 0.05, y, z]), d @ rz(t - 90), seg=6)
        t = math.degrees(math.atan2(0.15 * c, 1.5))
        if k != 1:  # where the hatch is
            m.box("blue_grey", (0.04, 1.2, 0.56), d @ np.array([(0.95 - 0.1 * 0.8) * c + 0.025, 1.88, 0]), d @ rz(t), bevel=0.012, color=1.05)
        m.cyl("steel_satin", 0.03, 0.03, ry(45 * k) @ np.array([1.66, 0.05, 0]), seg=6)
    m.lathe("steel_satin", [(0.97, 0), (0.97, 0.06), (0.86, 0.08)], (0, 2.84, 0), seg=40)
    # The hatch to the ammunition lift on one face of the neck, with hinges, a handle, a lamp over it and a cable down the skirt.
    d = ry(67.5)
    q = d @ rz(5.3) @ ry(90)
    o = d @ np.array([0.84 * c, 1.82, 0])
    at = lambda x, y, z: o + q @ np.array([x, y, z])
    m.box("steel", (0.6, 1.16, 0.06), at(0, 0, 0.02), q, bevel=0.012, color=BAND)
    m.box("steel_dark", (0.5, 1.04, 0.03), at(0, 0, 0.055), q, bevel=0.01, color=1.2)
    for y in (-0.38, 0.38):
        m.rod("steel_satin", at(-0.26, y - 0.06, 0.07), at(-0.26, y + 0.06, 0.07), 0.018, seg=10, caps=True)
    m.tube("steel_satin", [at(0.17, -0.13, 0.065), at(0.17, -0.11, 0.12), at(0.17, 0.11, 0.12), at(0.17, 0.13, 0.065)], 0.013, seg=8)
    m.text("plastic", "AMMO", 0.1, at(0, 0.28, 0.071), q, depth=0.001, color="#D8C79A")
    m.box("steel_dark", (0.2, 0.09, 0.07), at(0, 0.67, 0.03), q, bevel=0.01)
    lit.box("lamp_amber", (0.14, 0.05, 0.02), at(0, 0.67, 0.068), q, bevel=0.005)
    m.tube("rubber", smooth_path([d @ np.array(v) for v in ((0.78, 2.5, 0.36), (0.85, 2.4, 0.37), (0.93, 1.25, 0.37), (1.12, 0.99, 0.37), (1.52, 0.56, 0.37), (1.66, 0.4, 0.37), (1.72, 0.03, 0.37))], 5), 0.028, seg=10)
    for y in (1.45, 2.2):  # clips that hold the cable
        m.box("steel_satin", (0.14, 0.03, 0.09), d @ np.array([0.85 + 0.08 * (2.4 - y) / 1.15 - 0.03, y, 0.37]), d, bevel=0.004)
    m.collide((3.0, 1.1, 3.0), (0, 0.55, 0)).collide((1.7, 2.9, 1.7), (0, 1.45, 0))


pair("gun_post", gun_post)


SIDE = np.array([[0, 1, 0], [0, 0, 1], [1, 0, 0]], float)  # turns a prism whose outline is (z, y) to run along +X
UP = np.array([[0, 0, 1], [1, 0, 0], [0, 1, 0]], float)    # and one whose outline is (y, x) to run along +Z


def gun_head(name, barrels, l, r):
    """The part that turns and aims: an armoured house with the barrels in a cradle, ammunition bins, a sight and cooling slots."""
    m = KIT.add(name, Mesh())
    m.lathe("steel_dark", [(0.84, 0), (0.84, 0.1), (0.76, 0.18), (0, 0.18)], seg=40, crease=30)
    # The house: sloped front and back, seen from the side.
    side = [(-0.62, 0.17), (0.86, 0.17), (0.9, 0.55), (0.7, 1.0), (-0.1, 1.02), (-0.62, 0.72)]
    m.prism("blue_grey", side, 1.24, (-0.62, 0, 0), SIDE, color=1.1)
    for s in (-1, 1):
        m.prism("blue_grey", [(z * 0.84 + 0.02, 0.6 + (y - 0.6) * 0.78) for z, y in side], 0.04, (s * 0.64 - 0.02, 0, 0), SIDE, color=1.0)
        for z, y in ((-0.42, 0.36), (0.6, 0.36), (0.55, 0.86), (-0.1, 0.87)):
            m.cyl("steel_satin", 0.024, 0.02, (s * 0.66, y, z), rz(-90 * s), seg=6)
        # Ammunition bins, each with a lid, two catches and a flexible feed into the house.
        m.box("steel_dark", (0.3, 0.5, 0.74), (s * 0.84, 0.44, 0.3), bevel=0.025, color=1.15)
        m.box("steel_dark", (0.33, 0.05, 0.77), (s * 0.84, 0.7, 0.3), bevel=0.012)
        for z in (0.08, 0.52):
            m.box("steel_satin", (0.014, 0.1, 0.05), (s * 0.995, 0.65, z), bevel=0.004)
        m.box("yellow", (0.004, 0.06, 0.5), (s * 0.991, 0.45, 0.3), bevel=0, color=YEL)
        for i in range(9):
            a = math.radians(20 + 15 * i)
            m.box("steel_satin", (0.018, 0.09, 0.16), (s * (0.72 + 0.17 * math.cos(a)), 0.7 + 0.15 * math.sin(a), 0.02), rz(s * math.degrees(a)), bevel=0.003)
    for i in range(5):
        m.box("black", (0.62, 0.022, 0.006), (0, 0.62 + 0.07 * i, 0.9 - 0.0311 * (i + 1)), rx(-24), bevel=0)
    m.box("yellow", (1.0, 0.012, 0.1), (0, 1.018, 0.3), rx(1.5), bevel=0, color=YEL)
    w = 0.42 * (barrels - 1) + 0.34
    m.box("steel_dark", (w, 0.34, 0.34), (0, 0.55, -0.62), bevel=0.03)
    for i in range(barrels):
        x = (i - (barrels - 1) / 2) * 0.42
        o = rx(-90)
        m.lathe("steel_dark", [(r * 2.3, 0.2), (r * 2.3, 0.3), (r * 1.9, 0.33), (r * 1.9, 0.5), (r, 0.54), (r * 0.9, 0.5 + l), (r * 1.5, 0.51 + l)], (x, 0.58, -0.4), o, seg=24, crease=30)
        for k in range(6):  # a shroud with slots round the root of the barrel
            a = 60 * k
            m.box("steel", (r * 0.7, 0.3, r * 0.3), np.array([x, 0.58, -0.4]) + o @ (ry(a) @ np.array([0, 0.66, r * 1.6])), o @ ry(a), bevel=0.004, color=0.6)
        m.lathe("steel", [(r * 1.75, 0.79), (r * 1.95, 0.8), (r * 1.95, 0.85), (r, 0.87)], (x, 0.58, -0.4), o, seg=24, color=0.6)
        # A muzzle brake with a bore in it.
        e = 0.5 + l
        m.lathe("steel_dark", [(r * 1.5, e), (r * 1.6, e + 0.02), (r * 1.6, e + 0.21), (r * 1.4, e + 0.23), (r * 0.75, e + 0.23), (r * 0.7, e + 0.05), (0, e + 0.05)], (x, 0.58, -0.4), o, seg=24, crease=30)
        for y in (0.07, 0.14):
            for s in (-1, 1):
                m.box("black", (0.006, 0.035, r * 1.3), (x + s * r * 1.6, 0.58, -0.4 - e - y), o, bevel=0)
    # The sight on top: a hooded box with a lens and a smaller one beside it.
    m.cyl("steel_dark", 0.1, 0.1, (0.36, 0.98, 0.1), seg=18)
    m.box("steel_dark", (0.36, 0.26, 0.42), (0.36, 1.19, 0.1), bevel=0.035)
    m.box("steel_dark", (0.4, 0.02, 0.5), (0.36, 1.33, 0.06), bevel=0.006)
    for x, q in ((0.3, 0.085), (0.46, 0.04)):
        m.lathe("steel_satin", [(q + 0.015, 0), (q + 0.015, 0.02), (q, 0.02), (q, 0.004)], (x, 1.2, -0.109), rx(-90), seg=22)
        m.cyl("glass_dark", q, 0.008, (x, 1.2, -0.109), rx(-90), seg=22)


for lvl, a in enumerate(((1, 1.5, 0.055), (2, 1.8, 0.06), (3, 2.2, 0.07)), 1):
    gun_head(f"gun_head_{lvl}", *a)


def shield(m, lit):
    """Shield mast, 7 m: a stack of wound coils on insulators round a dark core."""
    m.lathe("steel_dark", [(1.66, 0), (1.66, 0.05), (1.5, 0.07), (1.44, 0.5), (0.7, 1.0), (0.45, 1.4), (0.35, 6.0), (0, 6.0)], seg=40, color=1.2, crease=25)
    for k in range(12):
        d = ry(30 * k)
        m.cyl("steel_satin", 0.03, 0.03, d @ np.array([1.58, 0.06, 0]), seg=6)
        m.prism("steel_dark", [(0.95, 0.5), (0.5, 1.4), (0.56, 1.4), (1.3, 0.56)], 0.03, d @ np.array([0, 0, -0.015]), d @ UP, color=1.1)
    for i in range(6):
        r, y = 0.95 - 0.08 * i, 1.8 + 0.7 * i
        a = np.linspace(0, 2 * np.pi, 49)
        ring = lambda q, h: np.column_stack([q * np.cos(a), 0 * a + h, q * np.sin(a)])
        for j in range(6):  # six turns of bright winding round each former
            t = 2 * math.pi * j / 6
            m.tube("gold_foil", ring(r + 0.062 * math.cos(t), y + 0.062 * math.sin(t)), 0.034, seg=6, caps=False)
        m.lathe("steel_dark", [(0.5 - 0.02 * i, -0.06), (0.5 - 0.02 * i, 0.06), (0.36, 0.08)], (0, y, 0), seg=32)
        m.lathe("steel_dark", [(0.36, -0.08), (0.5 - 0.02 * i, -0.06)], (0, y, 0), seg=32)
        for k in range(3):
            d = ry(120 * k + 20 * i)
            o = d @ rz(-90)
            b = d @ np.array([0.46 - 0.02 * i, 0, 0]) + [0, y, 0]
            n = r - 0.1 - (0.46 - 0.02 * i)
            prof = [(0.03, 0)]
            for z in range(4):
                prof += [(0.065, n * (z + 0.3) / 4), (0.065, n * (z + 0.5) / 4), (0.03, n * (z + 0.9) / 4)]
            m.lathe("white_panel", prof, b, o, seg=14, crease=30)
            c = d @ np.array([r, 0, 0]) + [0, y, 0]
            m.lathe("steel_satin", [(0.108, -0.035), (0.108, 0.035)], c, d @ rx(90), seg=20)
            for e in (-1, 1):
                m.lathe("steel_satin", [(0.108, 0), (0.06, 0.004)], c + d @ np.array([0, 0, e * 0.035]), d @ rx(90 * e), seg=20)
    m.lathe("white_panel", [(0.33, 5.97), (0.5, 6.06), (0.5, 6.14), (0.4, 6.2), (0.5, 6.26), (0.5, 6.44), (0.4, 6.5), (0.48, 6.58), (0.3, 6.84), (0, 6.94)], seg=36, crease=50)
    m.cyl("steel_satin", 0.03, 0.3, (0, 6.9, 0), seg=10)
    lit.lathe("lamp_cool", [(0.506, 6.3), (0.515, 6.31), (0.515, 6.39), (0.506, 6.4)], seg=36, color=(0.35, 0.75, 0.8))
    for k in range(3):
        d = ry(120 * k + 60)
        mc.cabinet(m, (0.62, 0.9, 0.9), d @ np.array([1.75, 0, 0]), d, label="COIL")
        for z in (-0.16, 0.0, 0.16):
            m.tube("rubber", smooth_path([d @ np.array(p) for p in ((1.5, 0.8, z), (1.3, 0.94, z * 0.9), (1.0, 1.02, z * 0.7), (0.5, 1.22, z * 0.6))], 5), 0.035, seg=10)
            m.cyl("steel_satin", 0.05, 0.03, d @ np.array([1.445, 0.8, z]), d @ rz(-90), seg=12)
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
    "workshop": {"slots": slots("vault", 2, 3, lambda i, s: ("vault_side_window" if i == 2 else "vault_side_plain", "vault_side_door"), lambda s, i: ("vault_end_window", "vault_end_door")),
                 "fixed": level(1, *vaults(3), ("in_bench", (-3.75, 0, -2.5), 0), ("in_press", (0, 0, 0.3), 0), ("rack_bare", (3.9, 0, 2.5), 0), ("in_toolbox", (-3.6, 0, 1.6), 0),
                                ("roof_unit", (0, VTOP, 4.2), 0), ("vent", (-1.2, VTOP - 0.04, -3), 0))
                 + level(2, ("in_bench", (3.75, 0, -2.5), 180), ("in_hoist", (0, 0, 0), 0), ("roof_pipe", (0.5, VTOP, -2.5), 0))
                 + level(3, ("in_lathe", (0, 0, 4.6), 0), ("aerial", (1.4, VTOP - 0.08, 6), 0), *[("vault_belt", (0, 0, z), 0) for z in (-5, 0, 5)]),
                 "legs": grid(10, 15, 0.7), "lean": 0.0, "top": -0.3},
    "rover_bay": {"slots": slots("vault", 2, 3, lambda i, s: ("vault_side_plain", "vault_side_door"),
                                 lambda s, i: ("vault_end_shutter" if s < 0 else "vault_end_window", "vault_end_door"), front="ramp"),
                  "fixed": level(1, *vaults(3), ("in_hoist", (0, 0, 0), 0), ("rack_mixed", (-3.95, 0, 2.5), 0), ("in_toolbox", (3.8, 0, 0.3), 180), ("vent", (0, VTOP, 3), 0))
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


# Every material in a piece is a draw of its own, and one more for each shadow. Paints differ only in colour, which the corners
# of a shape can carry, so a piece needs one of each family. Bolts and labels too small to matter join the paint.
FAMILY = {"white_panel": "wall_panel wall_panel_dark yellow red blue_grey black orange_panel orange teal green steel_dark ceramic_bone tile_white rust",
          "plastic": "rubber paper paint_white enamel skin_fruit satin",
          "steel_satin": "steel steel_clean steel_bright",
          "timber_pale": "timber", "cloth": "linen"}
INTO = {old: new for new, olds in FAMILY.items() for old in olds.split()}
SMALL = 0.04  # of a piece's surface


def _paint(name):
    return np.array(linear(spec(name)["color"]))


def _area(parts):
    return sum(np.linalg.norm(np.cross(p[i[:, 1]] - p[i[:, 0]], p[i[:, 2]] - p[i[:, 0]]), axis=1).sum() for p, _, _, _, i in parts)


def fewer(m):
    """The same piece with fewer materials. Call once, when nothing more will be added to it."""
    total = _area([p for ps in m.parts.values() for p in ps])
    size = {}
    for old, ps in m.parts.items():
        size[INTO.get(old, old)] = size.get(INTO.get(old, old), 0) + _area(ps)
    parts = {}
    for old, ps in m.parts.items():
        new = INTO.get(old, old)
        if new in ("steel_satin", "plastic") and "white_panel" in size and size[new] < SMALL * total:
            new = "white_panel"
        scale = _paint(old) / _paint(new) if new != old else 1.0
        parts.setdefault(new, []).extend((p, n, uv, np.clip(np.clip(c, 0, 1) * scale, 0, 1), i) for p, n, uv, c, i in ps)
    m.parts = parts


for _piece in KIT.pieces.values():
    fewer(_piece)


def main():
    KIT.save(OUT)
    solid = {n: [{"at": _r(c), "half": _r(h), "rot": _r(quat(r), 6)} for c, h, r in m.col] for n, m in KIT.pieces.items() if m.col}
    with open(os.path.join(OUT, "bases.json"), "w") as f:
        json.dump({"cell": C, "modules": layout(), "far": {k: v for k, v in KIT.far.items() if v}, "near": {k: h["near"] for k, h in KIT.how.items() if h.get("near")}, "solid": solid}, f, separators=(",", ":"))
    print(len(KIT.pieces), "pieces,", sum(m.tris() for m in KIT.pieces.values()), "triangles")


if __name__ == "__main__":
    main()
