"""Pieces of a firing range: foam, counters, dividers, lamps and lane screens."""
import numpy as np

from ..kit.mesh import ry, rz
from ..kit.place import Kit

KIT = Kit("gun_range")


@KIT.piece("fr_foam", 70)
def fr_foam(m):
    """A metre of wedges that swallow sound, standing on y = 0 and facing +Z."""
    m.box("rubber", (1.0, 1.0, 0.02), (0, 0.5, 0.02), bevel=0, color=1.2, skip="b")
    for i in range(5):
        y = 0.1 + i * 0.2
        m.sheet("rubber", lambda u, v, y=y: (-0.485 + 0.97 * u, y - 0.095 + 0.19 * v, 0.03 + 0.085 * (1 - abs(2 * v - 1))), 1, 2, color=2.6, both=False)


@KIT.piece("fr_slats")
def fr_slats(m):
    """Two metres of boards with gaps, over dark felt, for the far walls."""
    m.box("cloth", (2.0, 3.0, 0.02), (0, 1.5, 0.01), bevel=0, color=0.25)
    for i in range(6):
        m.box("timber", (1.98, 0.3, 0.035), (0, 0.27 + i * 0.5, 0.045), bevel=0.006, color=0.72)


@KIT.piece("fr_lamp", 130)
def fr_lamp(m):
    m.box("steel_dark", (2.3, 0.07, 0.24), (0, -0.035, 0), bevel=0.01)
    m.box("lamp_warm", (2.16, 0.012, 0.15), (0, -0.074, 0), bevel=0)
    for x in (-0.8, 0.8):
        m.rod("steel", (x, 0, 0), (x, 0.3, 0), 0.008)


@KIT.piece("fr_divider")
def fr_divider(m):
    """Between two lanes: a padded half wall with a thick window, along Z."""
    m.box("timber_dark", (0.1, 1.0, 1.9), (0, 0.5, -0.15), bevel=0.01, solid=True)
    m.box("steel_dark", (0.11, 0.06, 1.92), (0, 1.02, -0.15), bevel=0.006)
    m.box("glass", (0.03, 1.0, 1.72), (0, 1.55, -0.15), bevel=0, solid=True)
    m.box("steel_dark", (0.11, 0.08, 1.92), (0, 2.09, -0.15), bevel=0.006)
    for z in (-1.07, 0.77):
        m.box("steel_dark", (0.11, 1.1, 0.08), (0, 1.57, z), bevel=0.006)
        m.box("steel_dark", (0.07, 1.2, 0.07), (0, 2.7, z), bevel=0.006)
    for side in (-1, 1):
        for i in range(3):
            m.box("rubber", (0.025, 0.84, 0.56), (side * 0.062, 0.52, -0.77 + i * 0.62), bevel=0.01, color=0.6)


@KIT.piece("fr_counter")
def fr_counter(m):
    """What a shooter stands at: a rubber top with a lip, on a closed front. 2.28 m wide."""
    m.box("timber_dark", (2.28, 0.9, 0.06), (0, 0.45, -0.86), bevel=0.006)
    m.box("timber", (2.28, 0.045, 0.5), (0, 0.925, -0.72), bevel=0.01, solid=True)
    m.box("rubber", (2.1, 0.012, 0.4), (0, 0.953, -0.72), bevel=0.004, color=1.3)
    m.box("steel", (2.28, 0.03, 0.02), (0, 0.95, -0.96), bevel=0.004)
    m.collide((2.28, 0.9, 0.5), (0, 0.45, -0.72))
    # A tray for cases, a cloth and a tin of oil.
    m.box("steel_satin", (0.34, 0.02, 0.2), (0.82, 0.965, -0.72), bevel=0.006, color=0.8)
    m.cyl("red", 0.028, 0.11, (0.58, 1.015, -0.84), seg=12)
    m.cyl("steel", 0.009, 0.05, (0.58, 1.095, -0.84), seg=8)
    m.box("linen", (0.2, 0.014, 0.15), (-0.2, 0.966, -0.82), ry(18), bevel=0.005, color=(0.7, 0.62, 0.5))


@KIT.piece("fr_screen")
def fr_screen(m):
    """The arm and the case of a lane's screen. The picture is 0.5 m by 0.34 m, its middle at the origin, facing +Z."""
    m.box("steel_dark", (0.56, 0.4, 0.035), (0, 0, -0.022), bevel=0.012)
    m.box("glass_dark", (0.515, 0.355, 0.004), (0, 0, -0.004), bevel=0)  # dark until a shooter's own lane lights it
    for i in range(4):
        m.box("rubber", (0.03, 0.009, 0.006), (-0.2 + 0.045 * i, -0.189, -0.003), bevel=0.001, color=1.5)
    m.box("steel_dark", (0.3, 0.22, 0.03), (0, 0, -0.053), bevel=0.01)
    for i in range(6):
        m.box("black", (0.2, 0.006, 0.002), (0, 0.065 - 0.02 * i, -0.0685), bevel=0)
    # a jointed arm to a plate on the post of the divider; the screen stands 32 degrees off it
    end, q = np.array([-0.36, 0.0, -0.283]), ry(-32)
    m.cyl("steel_dark", 0.028, 0.07, (0, -0.035, -0.085), seg=16, bevel=0.004)
    m.beam("steel", (0, 0, -0.085), end, 0.03, 0.045)
    m.cyl("steel_dark", 0.026, 0.07, end + q @ [0.03, -0.035, 0], seg=16, bevel=0.004)
    m.box("steel_dark", (0.016, 0.16, 0.075), end + q @ [0.004, 0, 0], q, bevel=0.003)
    for y in (-0.06, 0.06):
        m.cyl("steel_satin", 0.009, 0.006, end + q @ [0.012, y, 0], q @ rz(-90), seg=8)


@KIT.piece("fr_ears", 30)
def fr_ears(m):
    """A pair of ear shells on a hook."""
    for s in (-1, 1):
        m.cyl("orange", 0.042, 0.035, (s * 0.075, -0.13, 0.05), rz(90), seg=14, bevel=0.006)
        m.cyl("rubber", 0.045, 0.02, (s * 0.05, -0.13, 0.05), rz(90), seg=14, color=0.5)
    m.tube("steel_dark", [(-0.08, -0.12, 0.05), (-0.07, -0.03, 0.05), (0, 0.005, 0.05), (0.07, -0.03, 0.05), (0.08, -0.12, 0.05)], 0.007, seg=6)
    m.rod("steel", (0, 0, 0), (0, 0.0, 0.07), 0.006)
