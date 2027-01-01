"""The things people who live and work at the Stackhouse outposts have about them.

Each one is drawn in a wall's own axes: x along the wall, y up from the floor, +z out into the room from the wall's face.
`wall(m, x, z, yaw, draw)` hangs what `draw` makes on the wall whose face is at (x, z) and which looks towards `yaw`.
Nothing here reaches more than half a metre from its wall except where its size says so, so walks stay clear.
"""
import math

import numpy as np

from ..kit.mesh import I3, _rgb, rx, ry, rz
from ..kits import props_stackhouse as Q
from ..kits.props_stackhouse import Mesh
from ..kits.stackhouse import P


def wall(m, x, z, yaw, draw, y=0.0, solid=()):
    """Draw on a wall. `solid` is (width, height, depth) of something on the floor there that cannot be walked through."""
    w = Mesh()
    draw(w)
    if solid:
        a, h, d = solid
        w.collide((a, h, d), (0, h / 2, d / 2))
    m.merge(w, (x, y, z), ry(yaw))
    return w


def shelf(w, x, y, width, things=()):
    """A timber shelf on two brackets, screwed on. `things` are functions (mesh, x, y) that stand on it."""
    w.box("timber", (width, 0.026, 0.24), (x, y, 0.12), bevel=0.004)
    for s in (-1, 1):
        u = x + s * (width / 2 - 0.09)
        w.box("steel_dark", (0.028, 0.2, 0.006), (u, y - 0.113, 0.003), bevel=0)
        w.box("steel_dark", (0.028, 0.006, 0.2), (u, y - 0.016, 0.1), bevel=0)
        w.beam("steel_dark", (u, y - 0.2, 0.008), (u, y - 0.02, 0.18), 0.016, 0.005)
        for v in (0.06, 0.19):
            w.cyl("steel_clean", 0.006, 0.004, (u, y - v, 0.006), rx(90), seg=8)
    for t in things:
        t(w, x, y + 0.013)


def books(dx, n=6, seed=1):
    def draw(w, x, y):
        g, u = np.random.default_rng(seed), x + dx
        for i in range(n):
            t, h = 0.028 + 0.02 * g.random(), 0.17 + 0.08 * g.random()
            P.book(w, (u + t / 2, y, 0.11), t, h, 0.15, ("#8E3B2C", "#4F6A74", "#33604F", "#B8923A", "#A98A62")[(i + seed) % 5], "")
            u += t + 0.003
    return draw


def mug(dx, color="#5F7F62"):
    return lambda w, x, y: P.mug(w, (x + dx, y, 0.13), 40 + 200 * dx, color)


def potted(dx, s=0.8, seed=4):
    return lambda w, x, y: P.plant(w, (x + dx, y, 0.12), 0, s=s, seed=seed, leaves=14)


def tote(dx, label, color="#2F5A5C", size=(0.36, 0.2, 0.22)):
    return lambda w, x, y: P.tote(w, (x + dx, y, 0.12), 0, size, color, label)


def carton(dx, label="", seed=0, size=(0.3, 0.2, 0.2)):
    return lambda w, x, y: P.carton(w, (x + dx, y, 0.115), 3.0, size, "#A07A4E", label, seed)


def pile(dx, color="#8C8377", n=4, seed=0, size=(0.34, 0.16, 0.22)):
    return lambda w, x, y: Q.folded(w, (x + dx, y, 0.12), 0, size, [color, "#D9D2C0", "#4F6A74"], n, seed)


def tin(dx, label, color="#4C5A66"):
    return lambda w, x, y: P.tin(w, (x + dx, y, 0.12), 0, color, label, 0.055, 0.13)


def bottles(dx, n=3, color="#4F6A74", label=""):
    def draw(w, x, y):
        for i in range(n):
            Q.bottle(w, (x + dx + 0.085 * i, y, 0.11 + 0.02 * (i % 2)), 0, color, h=0.24, r=0.034, label=label)
    return draw


def hooks(w, x, width, y=1.72, n=4):
    """A rail of coat hooks."""
    w.box("timber", (width, 0.09, 0.022), (x, y, 0.011), bevel=0.004)
    at = [x - width / 2 + width * (i + 0.5) / n for i in range(n)]
    for u in at:
        w.tube("steel_clean", [(u, y + 0.01, 0.02), (u, y - 0.012, 0.065), (u, y + 0.018, 0.085)], 0.007, 8)
        w.sphere("steel_clean", 0.012, (u, y + 0.02, 0.087), seg=8, rings=5)
    return at


def coat(w, x, color, y=1.72, long=0.72, seed=1):
    """A work jacket hung by its collar loop: shoulders, body, two sleeves, a zip and pocket flaps."""
    c = _rgb(color)
    lean = 0.012 * ((seed % 3) - 1)
    outline = [(0, -0.02), (0.07, 0.0), (0.2, -0.07), (0.235, -0.17), (0.17, -0.2), (0.205 + lean, -long), (-0.205 + lean, -long), (-0.17, -0.2), (-0.235, -0.17), (-0.2, -0.07), (-0.07, 0.0)]
    w.prism("cloth", [(x + a, -(y - 0.04 + b)) for a, b in outline], 0.065, (0, 0, 0.03), rx(90), color=color)
    for e in (-1, 1):  # sleeves, slack
        path = [(x + e * 0.2, y - 0.14, 0.065), (x + e * 0.245, y - 0.3, 0.07), (x + e * 0.255 + lean, y - 0.48, 0.078), (x + e * 0.24 + lean, y - 0.04 - long * 0.9, 0.085)]
        w.tube("cloth", path, 0.052, 10, color=c * 0.9)
        w.tube("cloth", [path[-1], (path[-1][0], path[-1][1] - 0.045, path[-1][2])], 0.046, 10, color=c * 0.65)
        w.prism("cloth", [(x + e * a, -(y - 0.04 + b)) for a, b in ((0.008, -0.02), (0.07, 0.0), (0.085, -0.075), (0.012, -0.13))], 0.014, (0, 0, 0.095), rx(90), color=c * 0.72)  # collar
        w.box("cloth", (0.1, 0.028, 0.008), (x + e * 0.095, y - 0.04 - long * 0.66, 0.098), bevel=0.002, color=c * 0.7)
    w.box("steel_satin", (0.008, long - 0.15, 0.003), (x, y - 0.04 - (long + 0.13) / 2, 0.096), bevel=0)
    w.box("cloth", (0.4, 0.04, 0.004), (x + lean, y - 0.04 - long + 0.03, 0.096), bevel=0, color=c * 0.75)
    w.tube("steel_clean", [(x - 0.018, y - 0.05, 0.06), (x, y, 0.075), (x + 0.018, y - 0.05, 0.06)], 0.004, 6)


def satchel(w, x, color="#6B5A3E", y=1.728):
    w.tube("cloth", [(x - 0.11, y - 0.36, 0.08), (x - 0.04, y - 0.12, 0.08), (x, y, 0.08), (x + 0.04, y - 0.12, 0.08), (x + 0.11, y - 0.36, 0.08)], 0.011, 6, color=color)
    w.box("cloth", (0.32, 0.26, 0.12), (x, y - 0.49, 0.08), bevel=0.04, color=color)
    w.box("cloth", (0.33, 0.13, 0.016), (x, y - 0.42, 0.146), bevel=0.006, color="#4A3F30")
    w.box("steel_clean", (0.035, 0.03, 0.006), (x, y - 0.48, 0.157), bevel=0.001)


def cap(w, x, color="#33496A", y=1.72):
    w.lathe("cloth", [(0.105, 0), (0.1, 0.05), (0.07, 0.085), (0, 0.098)], (x, y - 0.03, 0.038), rx(75), seg=20, color=color)
    w.box("cloth", (0.13, 0.012, 0.08), (x, y - 0.13, 0.068), rx(70), bevel=0.004, color=color)


def boots(w, x, color="#3A2E26", z=0.22):
    for s in (-1, 1):
        u = x + s * 0.085
        w.box("rubber", (0.13, 0.035, 0.3), (u, 0.018, z), bevel=0.012)
        w.box("cloth", (0.12, 0.09, 0.27), (u, 0.075, z + 0.005), bevel=0.035, color=color)
        w.lathe("cloth", [(0.06, 0.08), (0.062, 0.24), (0.07, 0.265), (0.056, 0.268), (0.05, 0.2)], (u, 0, z - 0.06), seg=18, color=color, crease=50)
        for i in range(3):
            w.box("cloth", (0.07, 0.006, 0.012), (u, 0.122, z + 0.02 + 0.035 * i), bevel=0.002, color="#D9D2C0")


def pinboard(w, x, y, width, height, slips):
    """Cork board in a frame with slips pinned to it. `slips` are names on the stackhouse print sheet."""
    w.box("timber", (width, height, 0.02), (x, y, 0.01), bevel=0.004)
    w.box("timber_pale", (width - 0.07, height - 0.07, 0.006), (x, y, 0.022), bevel=0)
    cols = max(1, int((width - 0.08) / 0.21))
    rows = max(1, math.ceil(len(slips) / cols))
    for i, name in enumerate(slips):
        u = x + (i % cols - (cols - 1) / 2) * (width - 0.1) / cols
        v = y + ((rows - 1) / 2 - i // cols) * (height - 0.08) / rows
        w.printed("stackhouse", "s_" + name, (u, v, 0.028), rz(3.5 * ((i * 7) % 3 - 1)), hold=("one", "two", "tape")[i % 3], curl=0.01, lean=1 - 2 * (i % 2), pins=i)


def picture(w, x, y, width=0.6, height=0.42, kind=0, frame="timber"):
    """A framed view somebody painted: the salt flat, a mesa under a pale sun, Ondra's bands."""
    w.box(frame, (width + 0.07, height + 0.07, 0.025), (x, y, 0.0125), bevel=0.005)
    sky, land, far = (("#B9C3C6", "#D9CDB4", "#A8714F"), ("#D8B088", "#8E5A44", "#6B4334"), ("#2E3440", "#C9B295", "#8A6547"))[kind % 3]
    w.box("plastic", (width, height, 0.004), (x, y, 0.027), bevel=0, color=sky)
    # flat outlines stood up on the wall
    flat = lambda pts, c, z: w.prism("plastic", [(x + a * width, -(y + b * height)) for a, b in pts], 0.002, (0, 0, z), rx(90), color=c)
    if kind % 3 == 2:
        for i, (r, c) in enumerate(((0.3, "#C9B295"), (0.22, "#8A6547"), (0.12, "#C9B295"))):
            a = np.linspace(0, math.pi, 14)
            flat([(0.12 + r * math.cos(t) * height / width * 1.3, -0.12 + r * math.sin(t) * 1.3) for t in a], c, 0.029 + 0.0021 * i)
    else:
        flat([(-0.5, -0.1), (-0.32, -0.1), (-0.25, 0.14), (-0.06, 0.15), (0.0, -0.06), (0.22, -0.08), (0.3, 0.06), (0.38, 0.05), (0.43, -0.1), (0.5, -0.1), (0.5, -0.2), (-0.5, -0.2)], far, 0.029)
        w.cyl("plastic", height * 0.09, 0.002, (x + width * 0.22, y + height * 0.24, 0.029), rx(90), seg=20, color="#F2E6C8")
    flat([(-0.5, -0.17), (-0.1, -0.2), (0.18, -0.15), (0.5, -0.21), (0.5, -0.5), (-0.5, -0.5)], land, 0.035)


def clock(w, x, y, r=0.17, hour=9.7):
    w.cyl("steel_dark", r, 0.05, (x, y, 0), rx(90), seg=28)
    w.cyl("paper", r - 0.022, 0.004, (x, y, 0.048), rx(90), seg=28, color="#ECE6D8")
    for i in range(12):
        t = math.tau * i / 12
        w.box("black", (0.007, 0.022, 0.002), (x + (r - 0.042) * math.sin(t), y + (r - 0.042) * math.cos(t), 0.053), rz(-30 * i), bevel=0)
    for turn, long, thick in ((hour * 30, r * 0.45, 0.012), ((hour % 1) * 360, r * 0.68, 0.007)):
        t = math.radians(turn)
        w.box("black", (thick, long, 0.003), (x + long / 2 * math.sin(t), y + long / 2 * math.cos(t), 0.056), rz(-turn), bevel=0)


def rug(m, x0, x1, z0, z1, color="#8E3B2C", stripe="#D9D2C0", y=0.012, across=False):
    """A woven mat, flat enough to walk over, with two stripes towards each end."""
    m.box("cloth", (x1 - x0, 0.012, z1 - z0), ((x0 + x1) / 2, y, (z0 + z1) / 2), bevel=0.003, color=color)
    for e in (0.09, 0.17, 0.83, 0.91):
        size, at = ((x1 - x0 - 0.02, 0.003, 0.035), ((x0 + x1) / 2, y + 0.007, z0 + (z1 - z0) * e)) if across else \
            ((0.035, 0.003, z1 - z0 - 0.02), (x0 + (x1 - x0) * e, y + 0.007, (z0 + z1) / 2))
        m.box("cloth", size, at, bevel=0, color=stripe)


def bag(w, x, color="#4F6A74", z=0.22, long=0.62):
    """A duffel bag on the floor."""
    rot = rz(-90)
    w.lathe("cloth", [(0, 0), (0.13, 0.01), (0.17, 0.07), (0.175, long - 0.07), (0.13, long - 0.01), (0, long)], (x - long / 2, 0.16, z), rot, seg=18, color=color, crease=55)
    for u in (-0.17, 0.17):
        w.lathe("cloth", [(0.178, -0.025), (0.178, 0.025)], (x + u, 0.16, z), rot, seg=18, color="#33302A")
    w.tube("cloth", [(x - 0.17, 0.32, z), (x - 0.08, 0.39, z + 0.02), (x + 0.08, 0.39, z + 0.02), (x + 0.17, 0.32, z)], 0.012, 6, color="#33302A")


def trunk(w, x, y=0.0, color="#7A4A34", size=(0.62, 0.3, 0.38), z=0.22):
    """A hard case with corner caps, two catches and a handle. Stack them by giving y."""
    a, h, d = size
    w.box("plastic", (a, h, d), (x, y + h / 2, z), bevel=0.018, color=color)
    w.box("steel_dark", (a + 0.004, 0.012, d + 0.004), (x, y + h * 0.68, z), bevel=0)
    for s in (-1, 1):
        for v in (0.028, h - 0.032):
            w.box("steel_dark", (0.045, 0.045, d + 0.008), (x + s * (a / 2 - 0.022), y + v, z), bevel=0.006)
        w.box("steel_clean", (0.04, 0.055, 0.008), (x + s * a * 0.26, y + h * 0.66, z + d / 2 + 0.004), bevel=0.001)
    w.tube("rubber", [(x - 0.07, y + h * 0.5, z + d / 2), (x - 0.05, y + h * 0.5, z + d / 2 + 0.035), (x + 0.05, y + h * 0.5, z + d / 2 + 0.035), (x + 0.07, y + h * 0.5, z + d / 2)], 0.01, 8)


def extinguisher(w, x, y=0.55):
    w.box("steel_dark", (0.12, 0.34, 0.012), (x, y + 0.26, 0.006), bevel=0.002)
    w.lathe("red", [(0, 0), (0.075, 0.004), (0.082, 0.02), (0.082, 0.42), (0.065, 0.47), (0.03, 0.495), (0, 0.5)], (x, y, 0.095), seg=24, crease=50)
    w.lathe("steel_dark", [(0.083, 0.3), (0.089, 0.302), (0.089, 0.33), (0.083, 0.332)], (x, y, 0.095), seg=24)
    w.box("steel_dark", (0.05, 0.08, 0.05), (x, y + 0.53, 0.095), bevel=0.008)
    w.box("steel_dark", (0.018, 0.014, 0.11), (x, y + 0.565, 0.125), bevel=0.003)
    w.tube("rubber", [(x + 0.02, y + 0.52, 0.11), (x + 0.11, y + 0.48, 0.13), (x + 0.12, y + 0.28, 0.14), (x + 0.07, y + 0.16, 0.15)], 0.012, 8)
    w.box("paper", (0.08, 0.12, 0.002), (x, y + 0.2, 0.1785), bevel=0, color="#E9E0C9")


def first_aid(w, x, y=1.45):
    w.box("plastic", (0.42, 0.34, 0.14), (x, y, 0.07), bevel=0.016, color="#E4DDD2")
    w.box("plastic", (0.38, 0.3, 0.012), (x, y, 0.143), bevel=0.004, color="#33604F")
    for a, b in ((0.16, 0.052), (0.052, 0.16)):
        w.box("plastic", (a, b, 0.004), (x, y, 0.151), bevel=0, color="#F0EFEC")
    w.box("steel_clean", (0.016, 0.07, 0.016), (x + 0.155, y, 0.155), bevel=0.002)


def jerrycans(w, x, n=3, color="#4F6A74", z=0.16):
    for i in range(n):
        u = x + 0.31 * (i - (n - 1) / 2)
        w.box("plastic", (0.27, 0.34, 0.17), (u, 0.17, z), bevel=0.045, color=color)
        for s in (-0.07, 0.07):
            w.box("plastic", (0.035, 0.055, 0.035), (u + s - 0.02, 0.36, z), bevel=0.008, color=color)
        w.box("plastic", (0.19, 0.03, 0.04), (u - 0.02, 0.39, z), bevel=0.01, color=color)
        w.cyl("plastic", 0.027, 0.045, (u + 0.095, 0.33, z), seg=14, color="#D8D2C4")
        w.box("paper", (0.13, 0.08, 0.002), (u, 0.18, z + 0.086), bevel=0, color="#E9E0C9")
        w.text("plastic", "WATER", 0.028, (u, 0.167, z + 0.088), depth=0.0006, color="#26282A")


def hose_reel(w, x, y=1.2, color="#B8923A"):
    w.box("steel_dark", (0.16, 0.3, 0.02), (x, y, 0.01), bevel=0.003)
    w.rod("steel_dark", (x, y, 0), (x, y, 0.17), 0.03, seg=14, caps=True)
    for z in (0.05, 0.16):
        w.cyl("steel_dark", 0.23, 0.012, (x, y, z), rx(90), seg=28)
    for r in (0.11, 0.14, 0.17):
        a = np.linspace(0, math.tau, 29)
        for z in (0.085, 0.13):
            w.tube("plastic", [(x + r * math.cos(t), y + r * math.sin(t), z) for t in a], 0.021, 6, color=color, caps=False)
    w.tube("plastic", [(x + 0.17, y, 0.11), (x + 0.19, y - 0.25, 0.11), (x + 0.16, y - 0.48, 0.12)], 0.021, 8, color=color)
    w.lathe("steel_clean", [(0.024, -0.1), (0.027, -0.02), (0.022, 0)], (x + 0.16, y - 0.48, 0.12), seg=12)


def toolboard(w, x, y, width=1.8, height=0.95):
    """Pegboard with spanners, hammers and drivers on pegs, each with its own place."""
    w.box("timber_pale", (width, height, 0.022), (x, y, 0.011), bevel=0.004)
    for s in (-1, 1):
        w.box("steel_dark", (0.03, height + 0.03, 0.035), (x + s * width / 2, y, 0.018), bevel=0.003)
    up = rx(90)  # tools lie flat by nature: stood up, their length runs down the board
    peg = lambda u, v: w.rod("steel_clean", (u, v, 0.022), (u, v, 0.062), 0.006, seg=8, caps=True)
    n = int((width - 0.2) / 0.16)
    for i in range(n):
        u = x - width / 2 + 0.16 + 0.16 * i
        kind = (i * 3 + 1) % 4
        v = y + 0.1 - 0.05 * (i % 2)
        q = Mesh()
        if kind == 0:
            P.hammer(q, (0, 0, 0), 90)
        elif kind == 1:
            P.screwdriver(q, (0, 0, 0), 90, ("#B5602F", "#2F5A5C", "#B8923A")[i % 3], 0.26)
        else:
            P.spanner(q, (0, 0, 0), 90, 0.2 + 0.03 * (i % 4))
        w.merge(q, (u, v, 0.045), up)
        peg(u, v + 0.06)
    for i in range(3):  # coils of lead and hose below
        u = x - width / 3 + width / 3 * i
        a = np.linspace(0, math.tau, 25)
        for k in range(3):
            w.tube("rubber" if i != 1 else "plastic", [(u + (0.1 + 0.008 * k) * math.cos(t), y - height / 2 + 0.2 + (0.1 + 0.008 * k) * math.sin(t), 0.035 + 0.012 * k) for t in a], 0.008, 6,
                   color=1.0 if i != 1 else "#B5602F", caps=False)
        peg(u, y - height / 2 + 0.3)


def gas_pair(w, x, z=0.16):
    """Two welding bottles chained to the wall, with their hoses."""
    for i, (c, band) in enumerate((("#7E3A31", "#D9D2C0"), ("#355B4E", "#D9D2C0"))):
        u = x + 0.25 * (i - 0.5) * 1.1
        Q.gas_bottle(w, (u, 0, z), 0, c, 1.25, 0.115, band)
    w.tube("steel_dark", [(x - 0.32, 0.86, 0.01), (x - 0.24, 0.86, z + 0.1), (x, 0.86, z + 0.13), (x + 0.24, 0.86, z + 0.1), (x + 0.32, 0.86, 0.01)], 0.008, 6)
    w.tube("rubber", [(x - 0.14, 1.32, z), (x - 0.3, 1.1, z + 0.1), (x - 0.34, 0.5, z + 0.12), (x - 0.2, 0.05, z + 0.2), (x + 0.28, 0.03, z + 0.22)], 0.012, 8, color=0.8)
    w.collide((0.6, 1.3, 2 * z), (x, 0.65, z))


def tyres(w, x, n=3, z=0.47):
    """Spare wheels laid flat in a stack."""
    for i in range(n):
        Q.tyre(w, (x + 0.02 * (i % 2), 0.12 + 0.245 * i, z + 0.015 * (i % 2)), 17 * i, tilt=rz(90))
    w.collide((0.86, 0.25 * n, 0.86), (x, 0.125 * n, z))


def lamp(w, x, y, number=None):
    """A lamp in a guard over a door, with the room's number on a plate beside it."""
    w.box("steel_dark", (0.24, 0.15, 0.03), (x, y, 0.015), bevel=0.004)
    w.box("lamp_warm", (0.16, 0.08, 0.045), (x, y, 0.05), bevel=0.02)
    for u in (-0.055, 0, 0.055):
        w.tube("steel_dark", [(x + u, y + 0.06, 0.025), (x + u, y + 0.045, 0.09), (x + u, y - 0.045, 0.09), (x + u, y - 0.06, 0.025)], 0.005, 6)
    w.box("steel_dark", (0.3, 0.02, 0.12), (x, y + 0.09, 0.06), bevel=0.003)
    if number is not None:
        w.box("plastic", (0.17, 0.15, 0.06), (x + 0.27, y, -0.01), bevel=0.003, color="#E4DDD2")
        w.text("plastic", str(number), 0.09, (x + 0.27, y - 0.045, 0.022), depth=0.003, color="#26282A")


__all__ = ["I3", "wall"]
