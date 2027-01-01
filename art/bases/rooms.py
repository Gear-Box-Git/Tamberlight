"""What stands inside the rooms of a base: bunks, a galley, a table, lockers, racks, a bench and machines.

Each function builds its piece with the front to +Z and its length along X, then stands it with the front to +X and the
length along Z, which is how `build.py` lays rooms out. Small loose things go in the piece's `_near` half, which is
only drawn to people in the same room.
"""
import math

import numpy as np

from art.places.kit.mesh import Mesh, rx, ry, rz, smooth_path
from art.places.kit.screens import page
from art.places.kits import props as pp
from art.places.kits import props_burrow as pb
from art.places.kits import props_lantern as pl
from art.places.kits import props_patchwork as pw
from art.places.kits import props_stackhouse as ps

INK = "#26282A"
CREAM = "#D8D2C4"
TEAL, OCHRE, GREY, RED, SLATE = "#2F5A5C", "#B8923A", "#5C6266", "#9A3B2C", "#3F4A52"
NEAR = 9.0  # metres at which the small things appear
FAR = 45.0


def drum_wall(y, r=2.26):
    """How far out the lining of a drum is at height y."""
    return math.sqrt(max(r * r - (y - 1.35) ** 2, 0))


def along_z(fn):
    """Turn what `fn(m, near)` builds so that its front faces +X."""
    a, b = Mesh(), Mesh()
    fn(a, b)
    return Mesh().merge(a, rot=ry(90)), Mesh().merge(b, rot=ry(90))


def galley(m, n):
    """Cupboards 2.4 m long with a worktop that runs back to the curved wall of a drum. The counter's middle is at z=0,
    1.35 m from the middle of the room."""
    w, h, z1 = 2.4, 0.9, 0.3
    back = lambda y: -(drum_wall(y) - 1.35) - 0.004
    q = Mesh()
    pl.cupboards(q, (0, 0, 0), 0, w, 0.6, h, 4, color="#C9CFC4", drawers=(2,), top="timber_pale")
    q.parts.pop("timber_pale")
    m.merge(q)
    # The worktop, in strips round the holes for the sink, and an end board that follows the wall.
    sx, sw, sd = -0.72, 0.5, 0.36
    zb = back(h - 0.02)
    for a, b, c, d in ((-w / 2 - 0.02, sx - sw / 2, zb, z1 + 0.03), (sx + sw / 2, w / 2 + 0.02, zb, z1 + 0.03), (sx - sw / 2, sx + sw / 2, zb, -sd / 2 + 0.02), (sx - sw / 2, sx + sw / 2, sd / 2 + 0.02, z1 + 0.03)):
        m.slab("timber_pale", a, b, h - 0.04, h, c, d, bevel=0.0 if b - a < 0.6 else 0.004)
    side = [(y, back(y)) for y in np.linspace(0.0, h - 0.04, 7)] + [(h - 0.04, z1 - 0.012), (0.09, z1 - 0.012), (0.09, z1 - 0.07), (0.0, z1 - 0.07)]
    for x in (-w / 2 - 0.018, w / 2 - 0.002):
        m.prism("satin", [(-z, y) for y, z in side], 0.02, (x, 0, 0), np.array([[0, 1, 0], [0, 0, 1], [-1, 0, 0]], float), color="#C9CFC4")
    m.slab("tile_white", -w / 2, w / 2, h, h + 0.1, back(h + 0.1) - 0.012, back(h + 0.1) + 0.004, bevel=0.002)
    pp.sink(m, (sx, h, 0.02), 0, sw, sd)
    pp.tap(m, (sx, h, -0.24))
    pp.hob(m, (0.55, h, 0.02))
    # A rail over the worktop with what hangs on it.
    ry_ = h + 0.34
    zr = back(ry_) + 0.07
    m.rod("steel_clean", (-1.1, ry_, zr), (1.1, ry_, zr), 0.008, seg=10, caps=True)
    for x in (-1.05, 0.0, 1.05):
        m.rod("steel_satin", (x, ry_, zr), (x, ry_ + 0.01, back(ry_) - 0.02), 0.007, seg=8)
    pp.kettle(m, (0.71, h + 0.008, -0.08), 20)
    pb.cookpot(n, (0.39, h + 0.008, 0.11), 30, 0.085, 0.11, "#4B6076")
    for i, (s, c) in enumerate((("RICE", "#D9D0BC"), ("BEANS", "#8A4A2C"), ("TEA", "#3A2A1C"), ("SALT", "#E2DED4"))):
        pp.jar(n, (-0.32 + 0.13 * i, h, -0.48), 0, s, c)
    pp.mug(n, (-0.28, h, -0.2), 30, "#2F5A5C")
    pp.mug(n, (-0.17, h, -0.27), -60, "#C9C2B4")
    pp.plate(n, (-1.04, h, -0.34), 0)
    pp.plate(n, (-1.04, h + 0.014, -0.34), 0, "#8FA6A0", 0.1)
    pb.towel(n, (0.14, ry_, zr), 0, 0.3, 0.24)
    for x in (-0.55, -0.45, -0.35):  # ladle, spoon and turner on hooks
        n.tube("steel_clean", [(x, ry_ + 0.012, zr), (x, ry_, zr + 0.011), (x, ry_ - 0.02, zr + 0.004), (x, ry_ - 0.2, zr + 0.004)], 0.0035, 6)
    n.sphere("steel_clean", 0.03, (-0.55, ry_ - 0.215, zr + 0.01), seg=14, rings=6, squash=0.6)
    n.lathe("steel_clean", [(0, 0), (0.022, 0.003), (0.026, 0.008)], (-0.45, ry_ - 0.215, zr + 0.004), rx(90), seg=14)
    n.box("steel_clean", (0.06, 0.08, 0.003), (-0.35, ry_ - 0.23, zr + 0.004), bevel=0.001)
    pp.carton(n, (1.03, h, -0.42), -12, (0.16, 0.22, 0.1), "#B8C4B0", "OATS", code=False)


def table(m, n):
    """Table for two that hangs from the wall of a drum at one end, on a post at the other, with a stool on each side."""
    back = -(drum_wall(0.76) - 1.2) + 0.01
    m.slab("timber_pale", -0.5, 0.5, 0.735, 0.775, back, 0.42, bevel=0.01)
    m.slab("timber", -0.46, 0.46, 0.7, 0.735, back + 0.02, 0.38, bevel=0.004)
    m.box("steel_dark", (0.9, 0.16, 0.03), (0, 0.68, back + 0.05), rx(-16), bevel=0.004)
    for x in (-0.36, 0.36):
        m.beam("steel_dark", (x, 0.69, back + 0.5), (x, 0.42, -(drum_wall(0.42) - 1.2) + 0.01), 0.035, 0.022, bevel=0.003)
        m.box("steel_dark", (0.09, 0.14, 0.02), (x, 0.42, -(drum_wall(0.42) - 1.2) + 0.012), rx(-24), bevel=0.004)
    m.cyl("steel_dark", 0.032, 0.69, (0, 0.012, 0.16), seg=18)
    m.lathe("steel_dark", [(0.17, 0), (0.17, 0.008), (0.05, 0.022), (0.034, 0.05)], (0, 0, 0.16), seg=26, crease=50)
    m.lathe("steel_dark", [(0.034, 0.0), (0.09, 0.03), (0.09, 0.04), (0, 0.04)], (0, 0.66, 0.16), seg=20, crease=40)
    for x in (-0.85, 0.85):
        pw.stool(m, (x, 0, -0.12), 20 * x, "#7A4A34")
    pp.mug(n, (-0.2, 0.775, 0.16), 40, "#9A3B2C")
    pp.mug(n, (0.27, 0.775, -0.08), 200, "#C9C2B4")
    pp.plate(n, (-0.18, 0.775, -0.2), 0)
    pp.clipboard(n, (0.18, 0.775, 0.2), 12, "gear_check")
    pl.hand_radio(n, (-0.1, 0.775, -0.72), 8)
    n.rod("plastic", (0.02, 0.781, 0.17), (0.1, 0.781, 0.3), 0.004, seg=6, caps=True, color="#2F5A5C")


def lockers(m, n):
    """Three steel lockers, 1.8 m, doors with pressed edges, louvres, a handle, hinges and a name card."""
    for i, c in enumerate((TEAL, SLATE, OCHRE)):
        x = -0.6 + 0.6 * i
        m.box("enamel", (0.592, 1.83, 0.47), (x, 0.995, -0.015), bevel=0.006, color=pp._rgb(c) * 0.72)
        m.box("plastic", (0.55, 0.08, 0.4), (x, 0.04, -0.02), bevel=0, color=INK)
        m.box("black", (0.556, 1.77, 0.004), (x, 0.995, 0.2215), bevel=0)
        m.box("enamel", (0.545, 1.76, 0.02), (x, 0.995, 0.234), bevel=0.005, color=c)
        for y, h in ((0.62, 0.8), (1.28, 0.36)):  # pressed panels
            m.box("enamel", (0.43, h, 0.006), (x, y, 0.2455), bevel=0.0028, color=c)
        m.box("black", (0.3, 0.165, 0.003), (x, 1.7, 0.2435), bevel=0)  # one dark opening behind the slats
        for k in range(5):
            m.box("enamel", (0.31, 0.013, 0.014), (x, 1.642 + 0.034 * k, 0.248), rx(35), bevel=0.003, color=c)
        for y in (0.3, 1.0, 1.7):
            m.rod("steel_satin", (x - 0.279, y - 0.04, 0.244), (x - 0.279, y + 0.04, 0.244), 0.007, seg=8, caps=True)
        m.box("steel_satin", (0.05, 0.17, 0.006), (x + 0.235, 1.03, 0.247), bevel=0.002)
        ps.handle(m, (x + 0.235, 1.05, 0.25), 0.1, rz(90), "steel_clean", 0.032, 0.006)
        m.cyl("steel_clean", 0.011, 0.006, (x + 0.235, 0.965, 0.25), rx(90), seg=14)
        m.box("black", (0.002, 0.008, 0.001), (x + 0.235, 0.965, 0.2562), bevel=0)
        n.box("paper", (0.11, 0.045, 0.001), (x, 1.535, 0.2448), bevel=0, color="#E9E0C9")
        n.text("plastic", ("SUITS", "TOOLS", "STORES")[i], 0.018, (x, 1.526, 0.2455), depth=0.0004, color=INK)
    pp.toolbox(n, (-0.55, 1.91, -0.03), 6, TEAL)
    pb.folded(n, (0.05, 1.91, -0.04), -5, 0.42, 0.32)
    pb.hard_hat(n, (0.6, 1.91, -0.02), 25, "#B8923A", False)


def tent_things(m, n):
    """What one person keeps in a tent: a low bed across a corner, a rug, a box for a table, a stove, a lamp on a hook."""
    q = ry(45)
    at = lambda x, y, z=0.0: q @ np.array([x, y, z])
    for z in (-0.72, 0.72):  # a folding frame, its feet on the groundsheet
        for s in (-1, 1):
            m.rod("steel_satin", at(-1.3 + s * 0.28, 0.0, z), at(-1.3 - s * 0.28, 0.3, z), 0.013, seg=8)
            m.cyl("rubber", 0.02, 0.014, at(-1.3 + s * 0.28, 0.0, z), seg=10)
    for s in (-1, 1):
        m.rod("steel_satin", at(-1.3 + s * 0.31, 0.3, -0.88), at(-1.3 + s * 0.31, 0.3, 0.88), 0.016, seg=10, caps=True)
    m.box("cloth", (0.64, 0.012, 1.72), at(-1.3, 0.303), q, bevel=0, color="#5B5F4E")
    b = Mesh()
    pb.mattress(b, (0, 0, 0), 0, 0.64, 1.72, 0.1, "#A89A80")
    pl.duvet(b, (0, 0.1, 0.1), 0, 0.64, 1.4, 0.08, color="#4B6076", thick=0.045)
    pb.bed_pillow(b, (0, 0.105, -0.66), 0, 0.5, 0.12, 0.3)
    m.merge(b, at(-1.3, 0.312), q)
    pl.rug(m, (0.22, 0.004, 0.0), 90, 1.5, 0.95, "#8A4A36", fringe=False)
    pp.tote(m, (1.2, 0, 0.9), -55, (0.62, 0.36, 0.44), "#8A6A2C", "STORES")
    pp.tote(m, (0.98, 0, -1.16), 222, (0.44, 0.3, 0.36), "#3F4A52", "TOOLS")
    # A sheet of pockets laced to the wall in the free corner.
    w = ry(225)
    wall = lambda x, y, z: w @ np.array([x, y, z])
    tip = w @ rx(-9)
    m.box("cloth", (0.84, 0.62, 0.012), wall(0, 1.32, 1.80), tip, bevel=0, color="#5B5F4E")
    for i in range(6):
        x, y = (-0.27, 0.0, 0.27)[i % 3], (1.16, 1.42)[i // 3]
        z = 1.80 - (y - 1.32) * math.tan(math.radians(9)) - 0.022
        m.box("cloth", (0.24, 0.17, 0.035), wall(x, y, z), tip, bevel=0.012, color="#6E725E")
        m.box("cloth", (0.25, 0.05, 0.042), wall(x, y + 0.075, z), tip, bevel=0.01, color="#4E5243")
        m.cyl("steel_clean", 0.007, 0.005, wall(x, y + 0.062, z - 0.021), w @ rx(-90), seg=8)
    for x in (-0.38, 0.38):
        for y in (1.04, 1.6):
            m.tube("cloth", [wall(x, y, 1.79 - (y - 1.32) * 0.16), wall(x * 1.02, y + 0.02, 1.9 - (y - 1.32) * 0.1)], 0.005, 5, color="#2A2420")
    pl.hand_radio(n, (1.24, 0.384, 0.86), -48, scale=0.7)
    pp.mug(n, (1.02, 0.384, 1.08), 20, "#9A3B2C")
    pl.boot_pair(n, (-0.42, 0.004, 1.22), 200, 1, 0.16)
    pb.bottle(n, (0.86, 0.318, -1.16), 0)


GOODS = (("tote", TEAL, "FILTERS"), ("carton", "#A07A4E", "SEALS"), ("tote", "#8A6A2C", "RATIONS"), ("reel", RED, ""), ("carton", "#94703F", "LAMPS"), ("tote", SLATE, "PUMP"),
         ("drum", "#4C5A66", "OIL"), ("tote", "#7A3A2C", "MEDICAL"), ("carton", "#B09468", "SOCKS"), ("bottles", "#4F7566", ""), ("sack", "#C9B88F", ""))


def rack(goods, seed):
    """Racking 3 m long, 0.9 deep and 2.5 tall, open to both sides: punched posts, clipped beams, mesh decks."""
    def build(m, n):
        L, W = 3.0, 0.9
        for x in (-L / 2, 0, L / 2):
            for z in (-W / 2 + 0.03, W / 2 - 0.03):
                m.box("yellow", (0.075, 2.5, 0.06), (x, 1.25, z), bevel=0.006)
                m.box("steel_dark", (0.14, 0.012, 0.12), (x, 0.006, z), bevel=0.002)
                s = 1 if z > 0 else -1
                for k in range(22):  # the slots the beams hook into
                    n.box("black", (0.012, 0.045, 0.002), (x, 0.16 + 0.107 * k, z + s * 0.03), bevel=0)
            for a, b in ((0.2, 0.9), (0.9, 1.6), (1.6, 2.3)):  # ties across the frame
                m.beam("yellow", (x, a, -W / 2 + 0.05), (x, b, W / 2 - 0.05), 0.02, 0.03)
        decks = (0.12, 0.95, 1.75)
        for y in decks:
            for z in (-W / 2 + 0.02, W / 2 - 0.02):
                m.box("orange", (L, 0.1, 0.045), (0, y - 0.03, z), bevel=0.006)
            m.box("grating", (L - 0.06, 0.016, W - 0.1), (0, y + 0.012, 0), bevel=0)
        if not goods:
            pp.tote(m, (-1.05, 0.14, 0), 0, (0.6, 0.3, 0.6), SLATE, "SWARF", lid=False)
            for k, (l, r, c) in enumerate(((2.7, 0.03, "steel"), (2.5, 0.024, "steel_bright"), (2.8, 0.03, "steel"), (2.3, 0.02, "steel_dark"), (2.6, 0.03, "steel"))):
                m.rod(c, (-l / 2, 0.972 + r, -0.3 + 0.09 * k), (l / 2, 0.972 + r, -0.3 + 0.09 * k), r, seg=12, caps=True)
            for k in range(6):
                m.box("steel", (1.3, 0.004, 0.62), (-0.72 + 0.006 * (k % 3), 1.775 + 0.0045 * k, 0.008 * (k % 2)), bevel=0)
            pp.tin(n, (0.5, 1.773, 0.2), 10, OCHRE, "PRIMER", 0.07, 0.16)
            pp.tin(n, (0.68, 1.773, 0.14), -14, TEAL, "GREEN", 0.07, 0.16)
            pw.cable_reel(m, (1.05, 1.773, 0), 90)
            return
        g = np.random.default_rng(seed)
        k = int(g.integers(len(GOODS)))
        for y in decks:
            y += 0.022
            for x0, x1 in ((-L / 2 + 0.06, -0.06), (0.06, L / 2 - 0.06)):
                x = x0
                while x < x1 - 0.3:
                    kind, c, label = GOODS[k % len(GOODS)]
                    k += 1 + int(g.integers(3))
                    w = min(float(g.uniform(0.4, 0.68)), x1 - x)
                    turn, mid = float(g.uniform(-3, 3)), x + w / 2
                    if kind in ("tote", "carton"):
                        h = float(g.uniform(0.26, 0.5))
                        if x1 - x - w < 0.3:
                            w, mid = x1 - x, (x + x1) / 2
                        for s in (1, -1):  # one behind the other, each with its label out
                            size = (w - 0.03, h if s > 0 else h * 0.9, 0.38)
                            if kind == "tote":
                                pp.tote(m, (mid, y, s * 0.2), (0 if s > 0 else 180) + turn * 0.5, size, c, label)
                            else:
                                pp.carton(m, (mid, y, s * 0.2), (0 if s > 0 else 180) + turn, size, c, label, seed=k)
                    elif kind == "reel":
                        w = 0.42
                        pw.cable_reel(m, (x + 0.2, y, 0.16), 90)
                        pw.cable_reel(m, (x + 0.2, y, -0.22), 84, color=TEAL)
                    elif kind == "drum":
                        w = 0.44
                        for s in (1, -1):
                            pp.tin(m, (x + 0.2, y, s * 0.2), 0 if s > 0 else 180, c, label, 0.16, 0.46)
                    elif kind == "bottles":
                        w = 0.5
                        for i in range(3):
                            for s in (1, -1):
                                pw.gas_bottle(m, (x + 0.09 + 0.155 * i, y, s * 0.18), 30 * i, 0.5, 0.07, c if i % 2 else OCHRE)
                    else:
                        w = 0.62
                        pb.sack(m, (x + 0.3, y, 0.1), 4)
                    x += w + 0.05
        for x in (-0.75, 0.75):
            for s in (1, -1):
                n.box("paper", (0.16, 0.055, 0.001), (x, 0.92, s * (W / 2 + 0.003)), bevel=0, color="#E9E0C9")
                n.text("plastic", f"BAY {'AB'[int(x > 0)]}{seed}", 0.026, (x, 0.907, s * (W / 2 + 0.0038)), ry(0 if s > 0 else 180), depth=0.0004, color=INK)
    return build


def bench(m, n):
    """Workbench 3 m long: a thick top on drawer stacks, a board of tools behind it, a vice, a lamp and work in hand."""
    b = 0.94
    m.box("timber", (3.0, 0.07, 0.82), (0, b - 0.035, 0.0), bevel=0.01)
    m.box("steel_dark", (3.02, 0.05, 0.02), (0, b - 0.03, 0.415), bevel=0.003)
    for x in (-1.15, 1.15):  # a stack of four drawers at each end
        m.box("enamel", (0.6, 0.79, 0.68), (x, 0.475, 0.02), bevel=0.006, color=pp._rgb(TEAL) * 0.75)
        m.box("plastic", (0.56, 0.08, 0.6), (x, 0.04, 0.02), bevel=0, color=INK)
        m.box("black", (0.565, 0.75, 0.004), (x, 0.48, 0.361), bevel=0)
        for y, h in ((0.215, 0.215), (0.42, 0.18), (0.6, 0.16), (0.765, 0.14)):
            m.box("enamel", (0.555, h, 0.022), (x, y, 0.372), bevel=0.005, color=TEAL)
            m.box("steel_clean", (0.3, 0.014, 0.012), (x, y + h * 0.2, 0.408), bevel=0.004)
            for e in (-0.13, 0.13):
                m.box("steel_clean", (0.012, 0.012, 0.03), (x + e, y + h * 0.2, 0.394), bevel=0.002)
    m.box("steel_dark", (1.7, 0.03, 0.6), (0, 0.24, 0), bevel=0.004)  # the shelf between them
    m.box("steel_dark", (0.06, 0.24, 0.5), (0, 0.12, 0), bevel=0.004)
    m.box("steel_dark", (1.7, 0.1, 0.03), (0, 0.84, -0.33), bevel=0.004)
    # The board: pegs, tools with their outlines, and a shelf along the top.
    zb = -0.41
    m.box("timber_pale", (2.96, 0.86, 0.022), (0, b + 0.45, zb), bevel=0.003)
    for x in (-1.44, 0, 1.44):
        m.box("steel_dark", (0.045, 0.95, 0.03), (x, b + 0.44, zb - 0.02), bevel=0.003)
    m.box("timber_pale", (2.96, 0.022, 0.16), (0, b + 0.89, zb + 0.07), bevel=0.003)
    up = rx(90) @ ry(90)  # things that lie along X stand against the board
    f = zb + 0.013
    for i in range(7):
        l = 0.3 - 0.026 * i
        pp.spanner(m, (-1.3 + 0.085 * i, b + 0.72 - l / 2, f), 0, l, tilt=up)
        n.rod("steel_clean", (-1.3 + 0.085 * i, b + 0.7, f), (-1.3 + 0.085 * i, b + 0.7, f + 0.03), 0.003, seg=6, caps=True)
    for i, c in enumerate((RED, TEAL, OCHRE, "#B5602F", TEAL)):
        pp.screwdriver(m, (-0.58 + 0.07 * i, b + 0.56, f), 0, c, 0.28 - 0.025 * i, tilt=rx(90) @ ry(-90))
    for i in range(2):
        pp.hammer(m, (-0.12 + 0.17 * i, b + 0.54, f), 0, tilt=rx(90) @ ry(90))
    m.merge(Mesh().box("steel_bright", (0.5, 0.1, 0.0025), bevel=0), (0.5, b + 0.68, f + 0.012), rz(-4))  # a saw
    m.box("timber", (0.11, 0.12, 0.022), (0.79, b + 0.665, f + 0.012), bevel=0.006)
    pb.hose_coil(m, (1.13, b + 0.56, f), 0, 0.15, 3, tilt=rx(90))
    n.printed("workshop", "pump", at=(0.55, b + 0.34, f), hold="four")
    pp.bins(m, (1.12, b, -0.28), 0, 4, 2, 3)
    pp.bins(n, (-1.05, b + 0.9, zb + 0.09), 0, 4, 1, 5)
    pp.vice(m, (0.95, b, 0.2), 0)
    pp.bench_lamp(m, (-0.35, b, -0.26), 15)
    pp.armature(m, (-0.05, b, 0.02), 14)
    m.box("rubber", (1.1, 0.006, 0.6), (-0.1, b + 0.003, 0.06), bevel=0.002)
    pp.toolbox(m, (-1.08, b, -0.16), 7)
    pp.meter(n, (-0.48, b + 0.006, 0.18), 16)
    pp.rag(n, (0.5, b + 0.006, 0.2), 40)
    pp.tin(n, (0.42, b, -0.28), 10, OCHRE, "GREASE")
    pp.mug(n, (-0.72, b, -0.26), 60, "#2F5A5C")
    pp.clipboard(n, (-1.15, b, 0.2), 8)
    pp.screwdriver(n, (0.1, b + 0.006, 0.26), 24)
    for i, x in enumerate((-0.35, 0.05, 0.5)):
        pp.tin(n, (x, b + 0.902, zb + 0.08), 8 * i, (OCHRE, TEAL, RED)[i], ("FLUX", "SEALANT", "DYE")[i], 0.045, 0.13)
    pp.tote(m, (-0.5, 0.255, 0.02), 0, (0.56, 0.3, 0.42), SLATE, "OFFCUTS")
    pp.carton(m, (0.2, 0.255, 0.0), 4, (0.44, 0.28, 0.4), label="FUSES", seed=1)
    pw.cable_reel(m, (0.66, 0.255, 0.02), 80)


def press(m, n):
    """Forming press for plate, 2.5 m tall: a C of thick plate with a ram, a die, guards and a two-handed control."""
    c = OCHRE
    m.box("yellow", (1.3, 0.62, 1.02), (0, 0.35, 0), bevel=0.02)
    m.box("plastic", (1.34, 0.05, 1.06), (0, 0.025, 0), bevel=0.004, color=INK)
    for x in (-0.55, 0.55):
        m.prism("yellow", [(-0.46, 0), (0.46, 0), (0.46, 0.18), (0.06, 0.42), (0.06, 1.2), (0.42, 1.42), (0.42, 1.84), (-0.46, 1.84)], 0.13,
                (x - 0.065, 0.62, 0), np.array([[0, 1, 0], [0, 0, 1], [1, 0, 0]], float))
        for y, z in ((0.78, 0.3), (0.78, -0.35), (2.34, 0.28), (2.34, -0.35), (1.5, -0.35)):
            s = 1 if x > 0 else -1
            m.cyl("steel_satin", 0.032, 0.022, (x + s * 0.065, y, z), rz(-90 * s), seg=6)
    m.box("yellow", (1.0, 0.44, 0.78), (0, 2.22, 0.0), bevel=0.015)
    m.box("steel_dark", (1.0, 1.3, 0.05), (0, 1.35, -0.42), bevel=0.004)
    m.lathe("steel_dark", [(0.2, 0), (0.2, 0.12), (0.17, 0.14), (0.17, 0.3)], (0, 1.86, 0.14), seg=28, crease=40)
    m.cyl("steel_bright", 0.105, 0.5, (0, 1.42, 0.14), seg=28)
    m.box("steel", (0.84, 0.11, 0.44), (0, 1.38, 0.14), bevel=0.008)
    m.prism("steel_satin", [(-0.05, 0), (0.05, 0), (0.05, -0.05), (0.012, -0.11), (-0.012, -0.11), (-0.05, -0.05)][::-1], 0.8, (-0.4, 1.325, 0.14), np.array([[0, 1, 0], [0, 0, 1], [1, 0, 0]], float))
    for x in (-0.34, 0.34):
        m.cyl("steel_bright", 0.03, 1.16, (x, 0.72, -0.16), seg=14)
        m.lathe("steel_dark", [(0.032, 0), (0.055, 0), (0.055, 0.13), (0.032, 0.13)], (x, 1.3, -0.16), seg=16)
        m.beam("steel_dark", (x, 1.37, -0.16), (x, 1.37, 0.0), 0.07, 0.05, bevel=0.004)
    m.box("steel_dark", (0.94, 0.08, 0.66), (0, 0.7, 0.1), bevel=0.006)
    for z in (0.0, 0.1, 0.2, 0.3):  # slots in the bed, and the lower die
        m.box("black", (0.93, 0.012, 0.018), (0, 0.7365, z), bevel=0)
    for s in (-1, 1):
        m.prism("steel_satin", [(s * 0.02, 0), (s * 0.1, 0), (s * 0.1, 0.1), (s * 0.055, 0.1)], 0.8, (-0.4, 0.742, 0.14), np.array([[0, 1, 0], [0, 0, 1], [1, 0, 0]], float))
    m.box("steel", (0.74, 0.004, 0.4), (0, 0.845, 0.14), bevel=0)
    for x in (-0.53, 0.53):  # hoses from the pump on the back to the ram
        m.tube("rubber", smooth_path([(x * 0.5, 2.44, -0.2), (x * 0.5, 2.5, -0.1), (x * 0.5, 2.5, 0.1), (x * 0.36, 2.44, 0.14)], 5), 0.02, 8)
    m.box("enamel", (0.34, 0.5, 0.16), (0.79, 1.3, 0.12), bevel=0.01, color="#6A7278")
    m.rod("steel_dark", (0.6, 1.3, 0.1), (0.7, 1.3, 0.1), 0.03, seg=12)
    pw.dial(m, (0.79, 1.45, 0.202), r=0.05)
    for x, k in ((0.71, "green"), (0.87, "red")):
        m.cyl("steel_satin", 0.032, 0.012, (x, 1.25, 0.2), rx(90), seg=20)
        m.cyl("enamel", 0.025, 0.026, (x, 1.25, 0.2), rx(90), seg=20, bevel=0.005, color="#3E7A52" if k == "green" else "#A33A26")
    n.text("plastic", "DOWN", 0.016, (0.71, 1.19, 0.2015), depth=0.0005, color=CREAM)
    n.text("plastic", "STOP", 0.016, (0.87, 1.19, 0.2015), depth=0.0005, color=CREAM)
    m.box("plastic", (0.84, 0.13, 0.002), (0, 2.28, 0.3915), bevel=0, color=INK)
    m.text("plastic", "HANDS CLEAR", 0.06, (0, 2.25, 0.3925), depth=0.001, color=c)
    for i in range(9):  # hazard edge along the bed
        m.prism("plastic", [(-0.02, 0), (0.03, 0), (0.0, 0.06), (-0.05, 0.06)], 0.001, (-0.44 + 0.11 * i, 0.58, 0.511), rx(90), color=INK)
    m.box("grating", (1.1, 0.03, 0.02), (0, 0.13, 0.52), bevel=0)
    m.box("steel_dark", (0.24, 0.06, 0.12), (0, 0.03, 0.6), rx(8), bevel=0.01)  # foot pedal
    m.tube("rubber", [(0.1, 0.03, 0.56), (0.2, 0.02, 0.54), (0.3, 0.03, 0.5)], 0.01, 6)


def lathe(m, lit, n):
    """Cutting machine behind a window, 2.3 m long, for ship parts: a chuck with a part in it, a tool post, a screen."""
    body, trim = "#9AA3A6", "#3C464C"
    m.box("enamel", (2.3, 0.66, 1.04), (0, 0.41, -0.02), bevel=0.02, color=body)
    m.box("plastic", (2.2, 0.08, 0.96), (0, 0.04, -0.02), bevel=0, color=INK)
    m.box("enamel", (2.3, 0.12, 1.08), (0, 0.79, 0.0), bevel=0.02, color=trim)
    m.box("enamel", (0.72, 1.02, 1.06), (-0.79, 1.36, -0.01), bevel=0.03, color=body)
    m.box("enamel", (1.6, 1.02, 0.12), (0.35, 1.36, -0.48), bevel=0.01, color=body)
    m.box("enamel", (1.6, 0.1, 1.06), (0.35, 1.84, -0.01), bevel=0.02, color=trim)
    m.box("enamel", (0.1, 0.94, 1.02), (1.1, 1.32, -0.01), bevel=0.01, color=body)
    # The front slides; its pane is clear. Inside is pale, with a lamp.
    for x0, x1, y0, y1 in ((-0.42, 1.05, 0.85, 0.95), (-0.42, 1.05, 1.68, 1.79), (-0.42, -0.34, 0.95, 1.68), (0.97, 1.05, 0.95, 1.68)):
        m.slab("enamel", x0, x1, y0, y1, 0.46, 0.5, bevel=0.006, color=trim)
    m.box("glass", (1.32, 0.74, 0.012), (0.315, 1.315, 0.478), bevel=0)
    ps.handle(m, (-0.38, 1.3, 0.5), 0.3, rz(90), "steel_clean", 0.045, 0.009)
    m.box("enamel", (1.46, 0.02, 0.9), (0.32, 0.862, 0.0), bevel=0, color="#C9CCCA")
    m.cyl("steel_satin", 0.17, 0.12, (-0.43, 1.3, 0.02), rz(-90), seg=32, bevel=0.006)
    for a in range(3):
        d = rx(120 * a) @ np.array([0, 0.1, 0])
        m.box("steel_dark", (0.07, 0.085, 0.05), d + [-0.28, 1.3, 0.02], rx(120 * a), bevel=0.005)
    m.lathe("steel_bright", [(0.062, 0), (0.062, 0.34), (0.045, 0.34), (0.045, 0.52), (0.056, 0.52), (0.056, 0.58), (0.03, 0.58), (0.03, 0.68), (0, 0.68)], (-0.28, 1.3, 0.02), rz(-90), seg=28)
    m.lathe("steel_dark", [(0, 0), (0.008, 0), (0.05, 0.09), (0.05, 0.16), (0.085, 0.16), (0.085, 0.4)], (0.4, 1.3, 0.02), rz(-90), seg=22)
    m.box("steel_dark", (0.26, 0.38, 0.3), (0.84, 1.1, 0.02), bevel=0.015)
    for z in (-0.12, 0.16):
        m.rod("steel_bright", (-0.42, 0.92, z), (1.04, 0.92, z), 0.022, seg=12)
    m.box("steel_dark", (0.3, 0.09, 0.42), (0.12, 0.97, 0.06), bevel=0.008)
    m.box("steel_satin", (0.14, 0.16, 0.14), (0.12, 1.09, 0.22), bevel=0.008)
    m.box("steel_bright", (0.03, 0.03, 0.16), (0.12, 1.14, 0.13), bevel=0.002)
    g = np.random.default_rng(3)
    for i in range(26):  # swarf
        x, z, a = g.uniform(-0.3, 0.9), g.uniform(-0.3, 0.4), g.uniform(0, 6)
        t = np.linspace(0, 7, 9)
        n.tube("steel_bright", np.column_stack([x + 0.006 * t * math.cos(a), 0.882 + 0.006 * np.cos(t), z + 0.006 * t * math.sin(a) + 0.006 * np.sin(t)]), 0.0012, 4, caps=False)
    lit.box("lamp_cool", (1.1, 0.012, 0.04), (0.32, 1.782, -0.2), bevel=0, color=0.5)
    # Controls on the headstock: a screen, a wheel, keys and a stop button.
    m.box("plastic", (0.46, 0.34, 0.02), (-0.8, 1.55, 0.528), bevel=0.005, color=INK)
    page(lit, "notes", (0.4, 0.27), (-0.8, 1.555, 0.54))
    for r in range(3):
        for k in range(6):
            n.box("plastic", (0.034, 0.024, 0.008), (-0.955 + 0.046 * k, 1.325 - 0.034 * r, 0.525), bevel=0.003, color=CREAM if k < 4 else "#4A4E52")
    pb.handwheel(m, (-0.72, 1.1, 0.57), 0, 0.075, INK, tilt=rx(90))
    m.cyl("steel_dark", 0.02, 0.06, (-0.72, 1.1, 0.515), rx(90), seg=12)
    m.cyl("enamel", 0.045, 0.006, (-0.95, 1.1, 0.52), rx(90), seg=24, color=OCHRE)
    m.cyl("enamel", 0.028, 0.03, (-0.95, 1.1, 0.525), rx(90), seg=20, bevel=0.006, color="#A33A26")
    for x in (-0.55, 0.3):  # doors to the works
        m.box("enamel", (0.76, 0.5, 0.012), (x, 0.43, 0.505), bevel=0.004, color=body)
        m.box("black", (0.3, 0.175, 0.003), (x, 0.38, 0.5115), bevel=0)
        for k in range(6):
            m.box("enamel", (0.31, 0.013, 0.014), (x, 0.309 + 0.03 * k, 0.516), rx(35), bevel=0.003, color=body)
        m.cyl("steel_satin", 0.014, 0.006, (x + 0.33, 0.5, 0.51), rx(90), seg=14)
    m.cyl("steel_dark", 0.012, 0.22, (-1.0, 1.87, -0.3), seg=10)  # the lamp that says it is running
    for k, c in enumerate(("lamp_green", "lamp_amber", "lamp_red")):
        (lit if k == 0 else m).cyl(c if k == 0 else "plastic", 0.03, 0.05, (-1.0, 2.09 + 0.055 * k, -0.3), seg=16, color=1.0 if k == 0 else (0, "#8A5A1C", "#6E1F16")[k])
    m.cyl("plastic", 0.032, 0.012, (-1.0, 2.252, -0.3), seg=16, color=INK)


def register(KIT):
    def put(name, fn, col, lit=None):
        a, b = along_z(fn)
        KIT.add(name, a, FAR)
        if b.parts:
            KIT.add(name + "_near", b, NEAR)
        for size, at in col:
            a.collide(size, at)
        return a

    # Solid sizes are in the piece's final axes: x out from the wall, z along it. The galley and the table reach the
    # wall, so nobody can drop down behind them.
    put("in_galley", galley, [((1.15, 0.95, 2.4), (-0.22, 0.47, 0))])
    put("in_table", table, [((1.4, 0.8, 1.0), (-0.28, 0.4, 0))])
    put("in_lockers", lockers, [((0.55, 1.95, 1.8), (0, 0.98, 0))])
    put("rack_full", rack(True, 4), [((0.9, 2.5, 3.0), (0, 1.25, 0))])
    put("rack_mixed", rack(True, 9), [((0.9, 2.5, 3.0), (0, 1.25, 0))])
    put("rack_bare", rack(False, 0), [((0.9, 2.5, 3.0), (0, 1.25, 0))])
    put("in_bench", bench, [((0.9, 1.0, 3.0), (0, 0.5, 0))])
    put("in_press", press, [((1.1, 2.5, 1.4), (0, 1.25, 0)), ((0.35, 1.6, 0.4), (0.1, 0.8, -0.8))])
    lit = Mesh()
    put("in_lathe", lambda m, n: lathe(m, lit, n), [((1.1, 1.9, 2.3), (0, 0.95, 0))])
    KIT.add("in_lathe_lit", Mesh().merge(lit, rot=ry(90)), FAR)
