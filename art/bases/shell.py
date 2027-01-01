"""Pressure shells that come apart by the cell: round drums one cell wide, and vaults two cells wide.

Every piece is built for one side of one cell, looking out along +X, or for one end, looking out along -Z.
The other sides are the same pieces turned round. y=0 is the floor. Doorways always sit in the middle of
a cell's outside edge and reach right to that edge, so two modules that touch make a finished passage.
"""
import numpy as np

from art.places.kit.mesh import I3, align_y, rx, ry, rz

C = 5.0  # one cell, as in crates/tl-bases/src/ground.rs
TAN = (0.82, 0.75, 0.66)  # dust-worn paint
BAND = (0.80, 0.74, 0.66)
DOOR = (0.65, 2.15)  # half width, height
WIN = (0.36, 1.55)  # radius, height of the middle


def _drum(r, n=26):
    a = np.radians(np.linspace(-90, 90, n + 1))
    return np.column_stack([np.maximum(r * np.cos(a), 0), 1.35 + r * np.sin(a)])


def _vault(w, h, n=18):
    a = np.radians(np.linspace(0, 90, n + 1))
    x, y = w * np.cos(a) ** 0.78, 0.8 + (h - 0.8) * np.sin(a) ** 0.86
    return np.vstack([[(w, -0.3)], np.column_stack([np.maximum(x, 0), y])])


OUTER = {"drum": _drum(2.4), "vault": _vault(4.72, 4.7)}
INNER = {"drum": _drum(2.26), "vault": _vault(4.55, 4.53)}
HALF = {"drum": C / 2, "vault": C}  # from the module's middle line to the edge of its footprint


def cut(prof, y):
    """The same profile with a point added at height y."""
    i = int(np.searchsorted(prof[:, 1], y))
    if i == 0 or i >= len(prof) or abs(prof[i, 1] - y) < 1e-6:
        return prof
    a, b = prof[i - 1], prof[i]
    return np.insert(prof, i, a + (b - a) * (y - a[1]) / (b[1] - a[1]), 0)


def x_at(kind, y, inner=False):
    p = (INNER if inner else OUTER)[kind]
    return float(np.interp(y, p[:, 1], p[:, 0]))


def skin(m, mat, prof, z0, z1, holes=(), color=1.0, inside=False, lift=0.0, low=-9.0, high=9.0):
    """A curved sheet along Z with square holes (z0, z1, y0, y1) left in it."""
    for y in [low, high] + [y for h in holes for y in h[2:]]:
        prof = cut(prof, y)
    zs = np.unique(np.round([z0, z1] + [z for h in holes for z in h[:2]], 5))
    t = np.gradient(prof, axis=0)
    n = np.column_stack([t[:, 1], -t[:, 0]])
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
    p = prof + n * lift
    run = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(prof, axis=0), axis=1))])
    k = len(zs)
    P = np.array([(q[0], q[1], z) for q in p for z in zs])
    N = np.array([(q[0], q[1], 0) for q in n for _ in zs]) * (-1 if inside else 1)
    U = np.array([(z, -r) for r in run for z in zs])
    idx = []
    for i in range(len(p) - 1):
        y = (prof[i, 1] + prof[i + 1, 1]) / 2
        if not low <= y <= high:
            continue
        for j in range(k - 1):
            z = (zs[j] + zs[j + 1]) / 2
            if any(h[0] < z < h[1] and h[2] < y < h[3] for h in holes):
                continue
            a = i * k + j
            idx += [(a, a + 1, a + k + 1), (a, a + k + 1, a + k)]
    m.add(mat, P, N, U, idx, color)


def hoop(m, kind, z, r=0.075, mat="steel", color=BAND, low=-9.0):
    p = OUTER[kind]
    p = p[p[:, 1] >= low]
    m.tube(mat, np.column_stack([p, np.full(len(p), z)]), r, seg=8, color=color, caps=False)


def plate(m, mat, outline, z0, z1, holes=(), color=1.0):
    """A flat wall across the module: an (x, y) outline from z0 to z1."""
    f = lambda o: [(x, -y) for x, y in o]
    m.prism(mat, f(outline), z1 - z0, (0, 0, z0), rx(90), holes=[f(h) for h in holes], color=color)


def port(m, lit, at, rot=I3):
    """A round window looking out along the piece's own +Y before `rot`. Goes through a wall 0.2 m thick. The ring inside
    stands out far enough for a curved wall not to cut into it, and both rings are bolted down."""
    r = WIN[0]
    m.lathe("steel", [(r + 0.24, -0.05), (r + 0.24, 0.045), (r + 0.225, 0.058), (r + 0.13, 0.066), (r + 0.1, 0.09), (r + 0.01, 0.09), (r, 0.08), (r, 0.0)], at, rot, seg=40, color=BAND)
    m.lathe("rubber", [(r, 0.03), (r - 0.018, 0.022), (r - 0.018, 0.0)], at, rot, seg=40)
    m.lathe("white_panel", [(r, 0.0), (r, -0.235), (r + 0.015, -0.25), (r + 0.225, -0.25), (r + 0.24, -0.235), (r + 0.24, -0.1)], at, rot, seg=40, color=(0.62, 0.64, 0.64))
    m.lathe("rubber", [(r - 0.016, 0.0), (r - 0.016, -0.03), (r, -0.04)], at, rot, seg=40)
    m.lathe("glass", [(r + 0.02, 0.0), (0, 0.0)], at, rot, seg=40)
    lit.lathe("pane_amber", [(r + 0.02, -0.03), (0, -0.03)], at, rot, seg=40)  # seen from outside only
    at = np.asarray(at, float)
    for k in range(12):
        a = np.pi / 6 * (k + 0.5)
        d = np.array([np.cos(a), 0, np.sin(a)]) * (r + 0.18)
        m.cyl("steel_satin", 0.016, 0.013, at + rot @ (d + [0, 0.06, 0]), rot, seg=6)
        m.cyl("steel_satin", 0.012, 0.009, at + rot @ (d + [0, -0.25, 0]), rot @ rx(180), seg=6)


def lining(m, kind, z0, z1, holes, door=False):
    """The inside of one cell of wall: painted below, pale above, with flat bands over the joints, a rail, a kick strip and
    a duct with two cables high up. Doorways end below the duct."""
    w = DOOR[0]
    p, cream, lower = INNER[kind], (0.86, 0.84, 0.8), (0.50, 0.58, 0.57)
    split = 0.94
    skin(m, "white_panel", p, z0, z1, holes, lower, inside=True, low=0.0, high=split)
    skin(m, "white_panel", p, z0, z1, holes, cream, inside=True, low=split)
    runs = [(z0, -w - 0.17), (w + 0.17, z1)] if door else [(z0, z1)]
    top = DOOR[1] + 0.3
    for a, b in runs:
        skin(m, "steel_dark", p, a, b, color=1.1, inside=True, lift=-0.014, low=0.0, high=0.13)
        m.box("steel_satin", (0.022, 0.05, b - a), (x_at(kind, split, True) - 0.008, split, (a + b) / 2), bevel=0.006)
    for z, half in ((z0 + 0.045, 0.045), (0.0, 0.05), (z1 - 0.045, 0.045)):
        mid = abs(z) < 0.1
        if door and mid:
            skin(m, "white_panel", p, z - half, z + half, color=(0.66, 0.68, 0.67), inside=True, lift=-0.012, low=top)
        else:
            skin(m, "white_panel", p, z - half, z + half, color=(0.66, 0.68, 0.67), inside=True, lift=-0.012, low=0.13)
        for y in (1.9, 2.3) if not (door and mid) else ():
            x = x_at(kind, y, True) - 0.012
            m.cyl("steel_satin", 0.011, 0.008, (x, y, z), rz(90), seg=6)
    y = 2.72 if kind == "drum" else 3.12
    x = x_at(kind, y, True)
    m.box("steel_satin", (0.17, 0.11, z1 - z0), (x - 0.06, y, 0), rz(28), bevel=0.008, color=0.85)
    for k, c in ((0, "#1D1F21"), (1, "#8A5A2A")):
        m.rod("plastic", (x - 0.025 - 0.0 * k, y - 0.12 - 0.035 * k, z0), (x - 0.025, y - 0.12 - 0.035 * k, z1), 0.013, seg=8, color=c)
    for z in (-1.875, -0.625, 0.625, 1.875):
        m.box("steel_dark", (0.04, 0.12, 0.03), (x - 0.015, y - 0.14, z), rz(10), bevel=0.003)
        m.box("steel_dark", (0.19, 0.13, 0.035), (x - 0.06, y, z), rz(28), bevel=0.004)


def door(m, kind, axis, x0, x1, mid=0.0, trim=True):
    """The frame of a passage from x0 to x1 (or along -Z if axis is "z"), centred on `mid` across it."""
    w, h = DOOR

    def put(mat, size, at, **k):
        if axis == "z":
            size, at = (size[2], size[1], size[0]), (at[2] + mid, at[1], -at[0])
        else:
            at = (at[0], at[1], at[2] + mid)
        m.box(mat, size, at, **k)
    l, c = x1 - x0, (x0 + x1) / 2
    # The steel stands 1 cm proud of the wall, or the two would flicker through each other.
    for s in (-1, 1):
        put("wall_panel", (l, h + 0.3, 0.16), (c, h / 2, s * (w + 0.08)), color=TAN, bevel=0.02, solid=True)
        if trim:
            put("yellow", (0.05, h, 0.06), (x0 - 0.01, h / 2, s * (w + 0.05)), bevel=0.01)
        put("steel", (0.1, h + 0.5, 0.26), (x1 - 0.04, h / 2 + 0.02, s * (w + 0.13)), color=BAND, bevel=0.02)
    put("wall_panel", (l, 0.3, 2 * w + 0.32), (c, h + 0.15, 0), color=TAN, bevel=0.02, solid=True)
    put("steel", (0.1, 0.36, 2 * w + 0.52), (x1 - 0.04, h + 0.17, 0), color=BAND, bevel=0.02)
    put("grating", (l + 0.1, 0.05, 2 * w), (c, -0.025, 0), bevel=0)
    put("steel_dark", (l, 0.16, 2 * w + 0.3), (c, -0.14, 0), bevel=0, solid=True)


def side(m, lit, kind, what, mat="wall_panel", color=TAN, windows=2):
    """One cell of one side: "plain", "window", "door" or "glass"."""
    z0, z1 = -C / 2, C / 2
    w, h = DOOR
    r, wy = WIN
    holes = []
    if what == "door":
        holes = [(-w - 0.02, w + 0.02, -0.02, h + 0.02)]
    elif what == "window":
        zs = [0.0] if windows == 1 else [-1.25, 1.25]
        holes = [(z - r - 0.05, z + r + 0.05, wy - r - 0.05, wy + r + 0.05) for z in zs]
        for z in zs:
            y = wy
            n = align_y(np.array([1.0, 0.08 if kind == "drum" else 0.12, 0]))
            port(m, lit, (x_at(kind, y) + 0.0, y, z), n)
    skin(m, mat, OUTER[kind], z0, z1, holes, color)
    lining(m, kind, z0, z1, holes, what == "door")
    low = -0.3 if kind == "vault" else -9.0
    for z in (z0, 0.0, z1):
        if z or what != "door":
            hoop(m, kind, z, 0.075 if z else 0.05, low=low)
    if what == "door":
        for s in (-1, 1):  # the hoop splits to pass the door
            hoop(m, kind, s * (w + 0.3), 0.05, low=low)
        door(m, kind, "x", x_at(kind, 0 if kind == "drum" else h, True) - 0.12, HALF[kind])
    x = x_at(kind, 1.2)
    for a, b in ([(z0, -w - 0.1), (w + 0.1, z1)] if what == "door" else [(z0, z1)]):
        m.collide((0.35, 2.6, b - a), (x - 0.1, 1.1, (a + b) / 2))
    m.collide((HALF[kind], 0.3, C), (HALF[kind] / 2, OUTER[kind][:, 1].max() - 0.15, 0))


def glass_side(m, what):
    """One cell of greenhouse side: steel hoops with clear sheet over a low painted wall."""
    w, h = DOOR
    p = OUTER["vault"]
    holes = [(-w - 0.02, w + 0.02, -0.02, h + 0.02)] if what == "door" else []
    skin(m, "wall_panel", p, -C / 2, C / 2, holes, TAN, high=0.8)
    skin(m, "white_panel", p, -C / 2, C / 2, holes, 0.8, inside=True, lift=-0.1, low=0.0, high=0.8)
    skin(m, "film", p, -C / 2, C / 2, holes, 1.0, low=0.8)
    for z in (-C / 2, -C / 6, C / 6, C / 2):
        if what == "door" and abs(z) < w + 0.3:
            z = np.sign(z) * (w + 0.22)
        hoop(m, "vault", z, 0.06 if abs(z) > 2 else 0.035, low=-0.3)
    for y in (0.8, 2.6, 3.9):
        x = x_at("vault", y)
        gap = w + 0.2 if what == "door" and y < h else 0
        for a, b in ([(-C / 2, -gap), (gap, C / 2)] if gap else [(-C / 2, C / 2)]):
            m.rod("steel", (x, y, a), (x, y, b), 0.03, seg=6, color=BAND)
    if what == "door":
        door(m, "vault", "x", x_at("vault", h, True) - 0.12, C)
    for a, b in ([(-C / 2, -w - 0.1), (w + 0.1, C / 2)] if what == "door" else [(-C / 2, C / 2)]):
        m.collide((0.3, 2.6, b - a), (4.55, 1.1, (a + b) / 2))


def rect(x0, x1, y0, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def end_lining(m, half, what, mid, top, start=None, hand=0):
    """The inside of an end wall, which faces +Z at z=0.40: the same dado, rail and kick strip as the sides, and upright bands."""
    w, face = DOOR[0], 0.40
    x0, x1 = (-half, half) if not hand else ((0.0, half) if hand > 0 else (-half, 0.0))
    runs = [(x0, mid - w - 0.17), (mid + w + 0.17, x1)] if what == "door" else [(x0, x1)]
    for a, b in runs:
        m.slab("white_panel", a, b, 0.0, 0.92, face, face + 0.012, bevel=0, color=(0.50, 0.58, 0.57))
        m.slab("steel_dark", a, b, 0.0, 0.13, face, face + 0.022, bevel=0.003, color=1.1)
        m.slab("steel_satin", a, b, 0.915, 0.965, face, face + 0.024, bevel=0.006)
    for x in ([-1.25, 1.25] if not hand else [hand * 0.06, hand * 1.28, hand * 3.72]):
        if what == "window" and abs(x - mid) < WIN[0] + 0.3:
            continue
        m.slab("white_panel", x - 0.05, x + 0.05, 0.965, top(x) - 0.06, face, face + 0.012, bevel=0.003, color=(0.66, 0.68, 0.67))
        for y in np.arange(1.15, top(x) - 0.1, 0.45):
            m.cyl("steel_satin", 0.011, 0.008, (x, y, face + 0.012), rx(90), seg=6)


def end_ribs(m, what, hand, top):
    """The outside of half a vault's end, which faces -Z at z=0.25: pressed uprights, a sill, and what is bolted to it."""
    w, z = DOOR[0], 0.25
    mid = C / 2
    for x in (0.0, 0.62, 1.24, 1.86, 2.5, 3.14, 3.76, 4.3):
        gaps = [(-0.25, top(x) - 0.05)]
        if what == "door" and abs(x - mid) < w + 0.3:
            gaps = [(DOOR[1] + 0.42, top(x) - 0.05)]
        if what == "window" and abs(x - mid) < WIN[0] + 0.3:
            gaps = [(-0.25, WIN[1] - WIN[0] - 0.28), (WIN[1] + WIN[0] + 0.28, top(x) - 0.05)]
        for a, b in gaps:
            m.box("wall_panel", (0.13 if x else 0.16, b - a, 0.06), (hand * x, (a + b) / 2, z - 0.025), bevel=0.02, color=TAN)
    for y in (-0.22, 2.85):
        m.box("steel", (4.55 if y < 0 else 4.3, 0.1, 0.04), (hand * (2.3 if y < 0 else 2.15), y, z - 0.07), bevel=0.008, color=BAND)
        for k in range(9):
            m.cyl("steel_satin", 0.018, 0.014, (hand * (0.3 + 0.48 * k), y, z - 0.09), rx(-90), seg=6)
    if what == "plain":
        # An air grille, its duct going in through the wall, and a junction box with its conduit.
        m.box("steel_dark", (0.95, 0.62, 0.1), (hand * 2.5, 1.75, z - 0.09), bevel=0.012)
        for k in range(8):
            m.box("steel", (0.84, 0.012, 0.07), (hand * 2.5, 1.5 + 0.07 * k, z - 0.145), rx(35), bevel=0, color=BAND)
        m.box("black", (0.84, 0.52, 0.004), (hand * 2.5, 1.75, z - 0.142), bevel=0)
    if what != "door":
        m.box("blue_grey", (0.34, 0.44, 0.16), (hand * 3.45, 0.75, z - 0.12), bevel=0.015)
        m.box("steel_satin", (0.03, 0.09, 0.02), (hand * 3.33, 0.75, z - 0.205), bevel=0.004)
        m.rod("steel", (hand * 3.45, 0.95, z - 0.1), (hand * 3.45, 2.8, z - 0.1), 0.024, seg=10, color=BAND)
        m.rod("steel", (hand * 3.45, -0.3, z - 0.1), (hand * 3.45, 0.54, z - 0.1), 0.024, seg=10, color=BAND)


def drum_end(m, lit, what):
    """The flat end of a drum, set back inside its rim, at the module's front edge (z=0 here)."""
    r, y = 2.3, 1.35
    ring = [(r * np.cos(a), y + r * np.sin(a)) for a in np.linspace(0, 2 * np.pi, 40, endpoint=False)]
    w, h = DOOR
    holes = [rect(-w, w, 0, h)] if what == "door" else []
    if what == "window":
        q = WIN[0] + 0.05
        holes = [rect(-q, q, WIN[1] - q, WIN[1] + q)]
        port(m, lit, (0, WIN[1], 0.24), rx(-90))
    plate(m, "wall_panel", ring, 0.25, 0.33, holes, TAN)
    plate(m, "white_panel", ring, 0.34, 0.40, holes, (0.86, 0.84, 0.8))
    end_lining(m, 1.81, what, 0.0, lambda x: y + np.sqrt(max(2.24 ** 2 - x * x, 0)))
    m.lathe("steel", [(2.24, 0), (2.5, 0), (2.5, 0.22), (2.24, 0.22), (2.24, 0)], (0, y, 0.05), rx(90), seg=40, color=BAND)
    if what == "door":
        door(m, "drum", "z", -0.5, 0.0)
        for s in (-1, 1):
            m.collide((1.6, 2.6, 0.3), (s * (w + 0.9), 1.1, 0.3))
    else:
        m.lathe("steel", [(1.42, 0), (1.55, 0), (1.55, 0.05), (1.42, 0.05)], (0, y, 0.25), rx(-90), seg=32, color=BAND)
        m.collide((4.4, 2.6, 0.3), (0, 1.1, 0.3))
    for k in range(8):
        a = np.pi / 8 + k * np.pi / 4
        d = np.array([np.cos(a), np.sin(a), 0])
        if what != "door" or abs(d[0]) > 0.6 and d[1] > -0.2 or d[1] > 0.8:
            m.beam("steel", d * 1.55 + [0, y, 0.23], d * 2.28 + [0, y, 0.23], 0.05, color=BAND)


def vault_end(m, lit, what, hand):
    """Half the end of a vault, for the cell on the +X side (hand 1) or the -X side (hand -1). x=0 is the middle line."""
    p = OUTER["vault"]
    p = np.vstack([p * [0.985, 0.985], [(0, -0.3)]])
    w, h = DOOR
    q = WIN[0] + 0.05
    holes, solid = [], [(0, 4.6)]
    if what == "door":
        holes, solid = [rect(C / 2 - w, C / 2 + w, 0, h)], [(0, C / 2 - w), (C / 2 + w, 4.6)]
    elif what == "window":
        holes = [rect(C / 2 - q, C / 2 + q, WIN[1] - q, WIN[1] + q)]
        port(m, lit, (hand * C / 2, WIN[1], 0.24), rx(-90))
    mat, inner = ("film", None) if what in ("glass",) else ("wall_panel", "white_panel")
    flip = lambda o: [(x * hand, y) for x, y in o]
    if what == "shutter":
        holes, solid = [rect(-0.001, 3.6, 0, 3.4)], [(3.6, 4.6)]
        p = np.vstack([OUTER["vault"] * [0.985, 0.985], [(0, 3.4), (3.6, 3.4), (3.6, -0.3)]])
        holes = []
        m.box("yellow", (3.9, 0.16, 0.24), (hand * 1.9, 3.46, 0.22), bevel=0.02)
        m.box("yellow", (0.16, 3.5, 0.24), (hand * 3.66, 1.7, 0.22), bevel=0.02)
    plate(m, mat, flip(p), 0.25, 0.33, [flip(o) for o in holes], TAN if inner else 1.0)
    if inner:
        plate(m, inner, flip(p), 0.34, 0.40, [flip(o) for o in holes], (0.86, 0.84, 0.8))
        top = lambda x: float(np.interp(-abs(x), -OUTER["vault"][:, 0], OUTER["vault"][:, 1])) - 0.2
        if what != "shutter":
            end_lining(m, 4.5, what, hand * C / 2, top, 0.0 if hand > 0 else None, hand)
            end_ribs(m, what, hand, top)
    if what == "door":
        door(m, "vault", "z", -0.5, 0.0, mid=hand * C / 2)
    if what == "glass":
        for x in (0.0, 1.6, 3.2):
            m.beam("steel", (hand * x, -0.2, 0.3), (hand * x, float(np.interp(-x, -p[:-1, 0], p[:-1, 1])), 0.3), 0.07, color=BAND)
        m.box("wall_panel", (4.6, 1.1, 0.12), (hand * 2.3, 0.25, 0.3), color=TAN, bevel=0.02)
    rim = np.column_stack([OUTER["vault"] * [1.0, 1.0], np.full(len(OUTER["vault"]), 0.14)])
    m.tube("steel", rim * [hand, 1, 1], 0.13, seg=8, color=BAND)
    for a, b in solid:
        m.collide((b - a, 2.9, 0.3), (hand * (a + b) / 2, 1.25, 0.32))


def shutter(m):
    """The roller shutter of a rover bay, both halves in one: interlocking curved slats with a sill bar. Hangs from y=0."""
    n, h = 24, 3.3 / 24
    m.box("steel_dark", (7.2, 3.36, 0.012), (0, -1.7, 0.375), bevel=0)  # nothing shows between the slats
    for i in range(n):
        y = -3.3 + h * (i + 0.5)
        col = (0.74, 0.64, 0.46) if (i // 3) % 8 else (0.3, 0.3, 0.31)
        for s_, z in ((-1, 0.352), (1, 0.398)):
            m.sheet("steel", lambda u, v: (7.22 * (0.5 - u) * s_ * -1, y + h * (v - 0.5), z + s_ * 0.022 * np.sin(np.pi * v)), 1, 5, color=col, both=False)
            m.box("steel_dark", (7.22, 0.012, 0.02), (0, y - h / 2, z), bevel=0)
    m.box("steel_dark", (7.24, 0.12, 0.1), (0, -3.34, 0.375), bevel=0.012)
    m.box("rubber", (7.2, 0.03, 0.06), (0, -3.385, 0.375), bevel=0.01)
    for x in (-1.2, 1.2):
        for s_ in (-1, 1):
            m.tube("steel_clean", [(x - 0.12, -2.4, 0.375 + s_ * 0.04), (x - 0.12, -2.4, 0.375 + s_ * 0.085), (x + 0.12, -2.4, 0.375 + s_ * 0.085), (x + 0.12, -2.4, 0.375 + s_ * 0.04)], 0.012, seg=8)
    m.collide((7.3, 3.4, 0.3), (0, -1.7, 0.35))


def leaf(m):
    """A shut pressure door, for a doorway that leads outside. Stands in an end's doorway, facing -Z. It has a window to see
    through, a wheel outside and a lever inside."""
    w, h = DOOR
    r, y = 0.17, 1.6
    ring = [(r * np.cos(a), y + r * np.sin(a)) for a in np.linspace(0, 2 * np.pi, 32, endpoint=False)]
    plate(m, "orange_panel", rect(-w, w, 0, h), 0.155, 0.245, [ring], (0.95, 0.8, 0.7))
    m.collide((2 * w, h, 0.09), (0, h / 2, 0.2))
    for z, s in ((0.155, -1), (0.245, 1)):
        at = lambda x, yy, d: (x, yy, z + s * d)
        out = rx(90 * s)
        # A pressed panel with its edge, in two parts, and stiffeners.
        for y0, y1, holes in ((0.16, 0.86, []), (1.24, h - 0.16, [ring])):
            a, b = sorted((z, z + s * 0.014))
            plate(m, "steel_dark", rect(-w + 0.15, w - 0.15, y0, y1), a, b, holes, 1.45)
            for yy in (y0, y1):
                m.box("steel_satin", (2 * w - 0.28, 0.022, 0.02), at(0, yy, 0.009), bevel=0.005, color=0.8)
            for x in (-w + 0.15, w - 0.15):
                m.box("steel_satin", (0.022, y1 - y0, 0.02), at(x, (y0 + y1) / 2, 0.009), bevel=0.005, color=0.8)
        for k in range(3):
            m.box("steel_dark", (2 * w - 0.4, 0.05, 0.022), at(0, 0.32 + 0.19 * k, 0.02), bevel=0.008, color=1.3)
        m.lathe("steel", [(r, -0.01), (r, 0.03), (r + 0.015, 0.036), (r + 0.06, 0.036), (r + 0.075, 0.02), (r + 0.075, 0.0)][::-1], at(0, y, 0), out, seg=32, color=BAND)
        for k in range(8):
            a = np.pi / 4 * (k + 0.5)
            m.cyl("steel_satin", 0.011, 0.009, at((r + 0.038) * np.cos(a), y + (r + 0.038) * np.sin(a), 0.036), out, seg=6)
        for yy in (0.1, h - 0.1):  # dogs that hold the leaf in its frame
            for x in (-w + 0.09, w - 0.09):
                m.box("steel_satin", (0.09, 0.05, 0.02), at(x, yy, 0.01), bevel=0.006)
                m.cyl("steel_satin", 0.016, 0.012, at(x, yy, 0.02), out, seg=6)
    m.lathe("glass", [(r + 0.005, 0.0), (0, 0.0)], (0, y, 0.2), rx(-90), seg=32)
    c = np.array([0, 1.05, 0.155])
    m.lathe("steel_dark", [(0.11, 0), (0.11, 0.012), (0.045, 0.02), (0.035, 0.06), (0, 0.06)], c, rx(-90), seg=28)
    a = np.linspace(0, 2 * np.pi, 29)
    m.tube("red", np.column_stack([0.155 * np.cos(a), 1.05 + 0.155 * np.sin(a), 0 * a + 0.082]), 0.014, seg=8, caps=False)
    for k in range(3):
        d = rz(120 * k) @ np.array([0, 0.15, 0])
        m.rod("steel", c + [0, 0, -0.06], d + [0, 1.05, 0.082], 0.011, seg=8)
    m.sphere("steel_satin", 0.03, (0, 1.05, 0.09), seg=14, rings=6)
    m.text("plastic", "PRESSURE DOOR", 0.045, (0, 1.9, 0.14), ry(180), depth=0.0015, color="#E4DDD2")
    m.text("plastic", "TURN TO OPEN", 0.026, (0.0, 1.265, 0.14), ry(180), depth=0.0015, color="#E4B45A")
    # Inside: a lever with its plate, and the gauge that says what is on the other side.
    m.box("steel_satin", (0.11, 0.3, 0.008), (0.36, 1.05, 0.25), bevel=0.003)
    m.rod("steel", (0.36, 1.1, 0.25), (0.36, 1.1, 0.285), 0.018, seg=12, caps=True)
    m.rod("steel", (0.36, 1.1, 0.278), (0.18, 1.06, 0.278), 0.011, seg=10, caps=True)
    m.rod("red", (0.3, 1.087, 0.278), (0.18, 1.06, 0.278), 0.015, seg=12, caps=True)
    m.lathe("steel_satin", [(0.06, 0), (0.06, 0.02), (0.052, 0.022), (0.05, 0.014)], (-0.3, 1.05, 0.245), rx(90), seg=24)
    m.cyl("paint_white", 0.05, 0.012, (-0.3, 1.05, 0.245), rx(90), seg=24)
    m.box("black", (0.004, 0.04, 0.001), (-0.29, 1.065, 0.258), rz(-35), bevel=0)
    for k in range(7):
        q = rz(-120 + 40 * k)
        m.box("black", (0.003, 0.009, 0.001), q @ np.array([0, 0.042, 0]) + [-0.3, 1.05, 0.2575], q, bevel=0)
    m.text("plastic", "CHECK THE GAUGE FIRST", 0.022, (0, 1.265, 0.2595), depth=0.001, color="#E4B45A")
