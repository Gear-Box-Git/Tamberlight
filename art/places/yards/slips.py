"""The slips: HULL 212 under the great crane, a new keel and the plate shop to the west, the breakers to the east.
One can climb the scaffold on the big ship's east side, walk through her and come down at the stern."""
import math

import numpy as np

from ..kit.mesh import I3, Mesh, catenary, rx, ry, rz, smooth_path
from ..kits.harrow import KIT, OLD, YEL, battery, beacon, caged_lamp, lattice, rail, scrap_heap, step
from .layout import COOL, F, WARM

DUST = 0.62   # how dark the slabs are
HULL_Y, DECK = 2.4, 6.0   # keel and deck of the big ship


# ---------------------------------------------------------------- shapes shared with gate.py and works.py
class Flat(Mesh):
    """A Mesh whose small soft edges are left out: a third of the triangles, for what is seen from some way off."""

    def box(self, mat, size, at=(0, 0, 0), rot=I3, bevel=0.0, **k):
        return super().box(mat, size, at, rot, bevel if bevel >= 0.05 else 0, **k)

    def text(self, mat, s, size, *a, **k):
        """Letters with fewer points in their curves: none is further off than a hundredth of their height."""
        whole, near = super().prism, size * 0.012

        def few(r):
            r, i = [np.asarray(q, float) for q in r], 0
            while i < len(r) and len(r) > 4:
                a, b, c = r[i - 1], r[i], r[(i + 1) % len(r)]
                d = c - a
                if abs(d[0] * (b - a)[1] - d[1] * (b - a)[0]) < near * np.linalg.norm(d):
                    del r[i]
                i += 1   # never two next to each other
            return np.array(r)
        self.prism = lambda mt, o, d, at, rot, holes, c, bottom=True: whole(mt, few(o), d, at, rot, [few(h) for h in holes], c, bottom)
        super().text(mat, s, size, *a, **k)
        del self.prism
        return self


def quad(m, mat, pts, out, th=0.1, gap=0.03, color=1.0):
    """A plate with four given corners, in order round it. `out` is roughly the way it faces."""
    q = np.array(pts, float)
    c = q.mean(0)
    n = np.cross(q[2] - q[0], q[3] - q[1])
    n /= np.linalg.norm(n)
    n = n if n @ np.asarray(out, float) > 0 else -n
    q += (c - q) * (gap / np.linalg.norm(c - q, axis=1))[:, None]
    u = (q[1] - q[0]) / np.linalg.norm(q[1] - q[0])
    v = np.cross(n, u)
    uv = np.column_stack([(q - c) @ u, (q - c) @ v])
    for s in (1, -1):
        m.add(mat, q + n * th / 2 * s, [n * s] * 4, uv, [(0, 1, 2), (0, 2, 3)], color)
    for i in range(4):
        a, b = q[i], q[(i + 1) % 4]
        side = np.cross(b - a, n)
        side = side if side @ ((a + b) / 2 - c) > 0 else -side
        L = np.linalg.norm(b - a)
        m.add(mat, [a - n * th / 2, b - n * th / 2, b + n * th / 2, a + n * th / 2], [side / np.linalg.norm(side)] * 4,
              [(0, 0), (L, 0), (L, th), (0, th)], [(0, 1, 2), (0, 2, 3)], color)


def upright(m, mat, outline, depth, at, hole=None, color=1.0):
    """A flat upright plate facing +Z with an (x, y) outline, and one hole if wanted."""
    f = lambda o: np.asarray(o, float) * [1, -1]
    m.prism(mat, f(outline), depth, at, rx(90), holes=[f(hole)] if hole else (), color=color)


def wall(m, a, b, y0, y1, holes=(), skin="plate_rust", inner="wall_panel_dark", color=0.7, t=0.24, rib=1.2, band=None):
    """A sheet wall from a to b (x, z), with ribs outside. Its outside is on the right going from a to b: to +Z when b is east of a.
    `band` is the colour of a painted band at the foot of its inside. `holes` are (middle, width, bottom, top), measured from a and from y0."""
    a, b = np.array(a, float), np.array(b, float)
    L = np.linalg.norm(b - a)
    q = ry(math.degrees(math.atan2(-(b - a)[1], (b - a)[0])))
    w, h = Flat(), y1 - y0
    edge = sorted({0.0, L, *(c - d / 2 for c, d, _, _ in holes), *(c + d / 2 for c, d, _, _ in holes)})
    for x0, x1 in zip(edge, edge[1:]):
        mid = (x0 + x1) / 2
        cut = sorted((lo, hi) for c, d, lo, hi in holes if abs(c - mid) < d / 2)
        at, bits = 0.0, []
        for lo, hi in cut:
            bits.append((at, lo))
            at = hi
        bits.append((at, h))
        for lo, hi in bits:
            if hi - lo < 0.02:
                continue
            w.slab("steel_dark", x0, x1, lo, hi, -t / 2 + 0.03, t / 2 - 0.03, bevel=0, color=0.7)
            w.slab(skin, x0, x1, lo, hi, t / 2 - 0.03, t / 2, bevel=0, color=color)
            w.slab(inner, x0, x1, lo, hi, -t / 2, -t / 2 + 0.03, bevel=0, color=0.8)
            w.collide((x1 - x0, hi - lo, t), (mid, (lo + hi) / 2, 0))
            if band and lo < 1.3:
                w.slab(band, x0, x1, lo, min(hi, 1.3), -t / 2 - 0.008, -t / 2, bevel=0, color=1.3)
                if hi > 1.3:
                    w.slab("yellow", x0, x1, 1.3, 1.36, -t / 2 - 0.008, -t / 2, bevel=0, color=OLD)
            n = max(1, round((x1 - x0) / rib))
            for i in range(n):
                x = x0 + (x1 - x0) * (i + 0.5) / n
                w.slab(skin, x - 0.09, x + 0.09, lo + 0.03, hi - 0.03, t / 2, t / 2 + 0.06, bevel=0, color=color * 0.9)
    for c, d, lo, hi in holes:   # yellow frame round every opening, both sides
        for s in (-1, 1):
            z = s * (t / 2 + 0.035)
            for x in (c - d / 2 - 0.06, c + d / 2 + 0.06):
                w.slab("yellow", x - 0.06, x + 0.06, lo, hi + 0.12, z - 0.05, z + 0.05, bevel=0, color=YEL)
            w.slab("yellow", c - d / 2, c + d / 2, hi, hi + 0.12, z - 0.05, z + 0.05, bevel=0, color=YEL)
            if lo > 0.1:
                w.slab("yellow", c - d / 2 - 0.12, c + d / 2 + 0.12, lo - 0.1, lo, z - 0.05, z + 0.07, bevel=0, color=YEL)
        if lo > 0.1:
            w.box("glass", (d, hi - lo, 0.03), (c, (lo + hi) / 2, 0), bevel=0, solid=True)
            for i in range(1, max(1, round(d / 1.1))):
                w.slab("yellow", c - d / 2 + d * i / max(1, round(d / 1.1)) - 0.03, c - d / 2 + d * i / max(1, round(d / 1.1)) + 0.03, lo, hi, -0.04, 0.04, bevel=0, color=YEL)
    m.merge(w, (a[0], y0, a[1]), q)


def board(m, lines, size, at, rot=I3, ink="paint_white", back="black", w=None, edge=True):
    """A painted board with one or more lines of words: (text, height). `at` is its middle, its back at z = 0."""
    from ..kit.mesh import text_width
    lines = [(s, size) if isinstance(s, str) else s for s in ([lines] if isinstance(lines, str) else lines)]
    W = w or max(text_width(s, h, track=0.06) for s, h in lines) + size * 1.1
    H = sum(h for _, h in lines) + size * 0.55 * (len(lines) + 1)
    b = Flat().box(back, (W, H, 0.06), (0, 0, 0.03), bevel=0.01)
    if edge:
        for s in (-1, 1):
            b.box("yellow", (W + 0.1, 0.05, 0.08), (0, s * (H / 2 + 0.025), 0.04), bevel=0, color=YEL)
            b.box("yellow", (0.05, H, 0.08), (s * (W / 2 + 0.025), 0, 0.04), bevel=0, color=YEL)
    y = H / 2
    for s, h in lines:
        y -= h + size * 0.55
        b.text(ink, s, h, (0, y, 0.068), depth=0, track=0.06, color=YEL if ink == "yellow" else 1.0)
    return m.merge(b, at, rot)


def dial(m, r, at, rot=I3, clock=None, needle=40):
    """A big round public dial. `clock` is (hours, minutes); otherwise a scale with one needle."""
    d = Mesh()
    d.cyl("steel_dark", r * 1.1, 0.24, (0, 0, 0), rx(90), seg=48)
    d.lathe("yellow", [(r * 1.0, 0.24), (r * 1.12, 0.24), (r * 1.12, 0.31), (r * 1.0, 0.31)], rot=rx(90), seg=48, color=YEL)
    d.cyl("window_warm", r, 0.02, (0, 0, 0.24), rx(90), seg=48, color=0.55)
    n = 60 if clock else 40
    for i in range(n if clock else n + 1):
        a, big = (360 * i / n if clock else -130 + 260 * i / n), i % 5 == 0
        q = rz(-a)
        d.box("black", (r * (0.045 if big else 0.018), r * (0.15 if big else 0.07), 0.01), q @ np.array([0, r * (0.88 if big else 0.92), 0.265]), q, bevel=0)
        if big and (i // 5) % (1 if clock else 2) == 0:
            s = str((i // 5) or 12) if clock else str(i // 5)
            v = q @ np.array([0, r * 0.68, 0.262])
            d.text("black", s, r * 0.16, v - [0, r * 0.08, 0] + [0, 0, 0.006], depth=0)
    hands = [(-30 * (clock[0] + clock[1] / 60), 0.5, 0.075), (-6 * clock[1], 0.8, 0.045)] if clock else [(-needle, 0.82, 0.05)]
    for k, (a, L, w) in enumerate(hands):
        q = rz(a)
        d.box("black" if clock else "red", (r * w, r * L, 0.012), q @ np.array([0, r * (L / 2 - 0.12), 0.285 + 0.014 * k]), q, bevel=0)
    d.cyl("steel_dark", r * 0.07, 0.08, (0, 0, 0.26), rx(90), seg=16)
    return m.merge(d, at, rot)


def room_light(p, m, x, y, z, energy=3.5, reach=9, drop=0.0, far=60):
    """Caged bulb on a drop rod under the ceiling at y."""
    if drop:
        m.rod("steel_dark", (x, y, z), (x, y - drop, z), 0.02, seg=6)
    caged_lamp(m, (x, y - drop, z))
    p.light((x, y - drop - 0.4, z), WARM, energy, reach, far=far)


def slab(m, x0, x1, z0, z1, mat="pad_dry", color=DUST, kerb=""):
    """Paving, its top at y = 0. `kerb` lists the sides (n, s, e, w) with a yellow edge."""
    m.slab(mat, x0, x1, -0.5, 0, z0, z1, bevel=0, color=color, skip="-y")
    m.collide((x1 - x0, 0.5, z1 - z0), ((x0 + x1) / 2, -0.25, (z0 + z1) / 2))
    for k in kerb:
        a, b, c, d = {"n": (x0, x1, z0, z0 + 0.3), "s": (x0, x1, z1 - 0.3, z1), "w": (x0, x0 + 0.3, z0, z1), "e": (x1 - 0.3, x1, z0, z1)}[k]
        m.slab("concrete", a, b, -0.2, 0.012, c, d, bevel=0, color=0.85)


def line(m, pts, w=0.18, mat="yellow", color=OLD):
    """Painted line along (x, z) points."""
    for (x0, z0), (x1, z1) in zip(pts, pts[1:]):
        m.slab(mat, min(x0, x1) - w / 2, max(x0, x1) + w / 2, 0, 0.008, min(z0, z1) - w / 2, max(z0, z1) + w / 2, bevel=0, color=color, skip="-y")


# ---------------------------------------------------------------- the ground of the yard
def track(m, pts):
    """Two flush rails for ore carts along (x, z) points, with steel sleepers let into the slab."""
    q = np.array([(x, 0, z) for x, z in pts], float)
    t = np.gradient(q, axis=0)
    t /= np.linalg.norm(t, axis=1, keepdims=True)
    side = np.column_stack([-t[:, 2], 0 * t[:, 0], t[:, 0]])
    for s in (-0.5, 0.5):
        r = q + side * s
        for a, b in zip(r, r[1:]):
            d = b - a
            m.box("steel", (np.linalg.norm(d) + 0.02, 0.06, 0.08), (a + b) / 2 + [0, 0.02, 0], ry(math.degrees(math.atan2(-d[2], d[0]))), bevel=0, color=0.8)
    run = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))])
    for d in np.arange(0.6, run[-1], 1.6):
        at = np.array([np.interp(d, run, q[:, k]) for k in range(3)])
        w = np.array([np.interp(d, run, t[:, k]) for k in range(3)])
        m.box("steel_dark", (0.24, 0.03, 1.5), at + [0, 0.0, 0], ry(math.degrees(math.atan2(-w[2], w[0]))), bevel=0, color=0.8)


def bend(c, r, a0, a1, n=8):
    return [(c[0] + r * math.cos(math.radians(a)), c[1] + r * math.sin(math.radians(a))) for a in np.linspace(a0, a1, n + 1)]


def floodlight(p, x, z, look, energy=24.0, shadow=False):
    p.put("hx_mast", (x, -0.2, z), math.degrees(math.atan2(look[0] - x, look[1] - z)))
    p.light((x, 13, z), COOL, energy, 50, spot=50, aim=(look[0] - x, -13, look[1] - z), shadow=shadow, far=500)


def ground(p):
    m = Flat()
    slab(m, -112, 112, -62, -44, "apron_dry", 0.7)
    slab(m, -34, 34, -168, -62, kerb="we")
    slab(m, -108, -50, -160, -62, kerb="e")
    slab(m, 50, 112, -160, -62, kerb="w")
    g = np.random.default_rng(5)
    for z in (-98, -142):   # plates laid over the dust, from slip to slip
        for x0, x1 in ((-50, -34), (34, 50)):
            n = 5
            for i in range(n):
                x = x0 + (x1 - x0) * (i + 0.5) / n
                q = ry(3 * (g.random() - 0.5))
                m.box(("steel_dark", "rust", "wall_panel_dark")[i % 3], (3.24, 0.16, 3.0), (x, -0.08 + 0.004 * (i % 2), z + 0.3 * (g.random() - 0.5)), q, bevel=0.01, color=0.75)
            m.collide((x1 - x0, 0.3, 2.9), ((x0 + x1) / 2, -0.15, z))
    for x0, x1 in ((-112, -60), (-60, -16), (16, 60), (60, 112)):   # the walk along the head of the slips
        line(m, [(x0, -46), (x1, -46)])
        line(m, [(x0, -49.5), (x1, -49.5)])
    for s in (-1, 1):
        line(m, [(s * 30, -62), (s * 30, -166)])
        line(m, [(s * 7, -44), (s * 7, -50)])
    line(m, [(-33.6, -96.2), (-26, -96.2)]), line(m, [(26, -96.2), (33.6, -96.2)])
    line(m, [(-33.6, -99.8), (-26, -99.8)]), line(m, [(26, -99.8), (33.6, -99.8)])
    for s in (-1, 1):   # numbers on the slab, to be read from the street
        m.text("paint_white", ("SLIP 1", "SLIP 2", "SLIP 3")[1 + s], 2.2, (s * 76, 0.012, -50.5), rx(-90), depth=0, track=0.08, color=0.7)
    m.text("paint_white", "SLIP 2", 2.2, (16, 0.012, -50.5), rx(-90), depth=0, track=0.08, color=0.7)
    # oil, slag and bits of plate that have been there for ever
    for _ in range(26):
        x, z, r = 200 * (g.random() - 0.5), -50 - 105 * g.random(), 0.6 + 1.6 * g.random()
        if 34 < abs(x) + r and abs(x) - r < 50:
            continue
        m.lathe("stain", [(r, 0.021), (0, 0.021)], (x, 0, z), seg=14)
    # the ore line: furnace to breakers, along the head of the slips
    track(m, [(-86, z) for z in np.linspace(-122, -66, 15)] + bend((-79, -66), 7, 180, 90) + [(x, -59) for x in np.linspace(-68, 52, 25)] + bend((57, -66), 7, 90, 0)
          + [(64, z) for z in np.linspace(-72, -100, 8)])
    m.box("yellow", (1.8, 0.7, 0.3), (64, 0.35, -101), bevel=0.02, color=YEL, solid=True)   # buffer stop
    m.box("yellow", (1.8, 0.7, 0.3), (-86, 0.35, -122.9), bevel=0.02, color=YEL, solid=True)
    p.own_mesh("slips_ground", m, shadow=False)
    for x, z, yaw in ((-86, -116, 90), (64, -94, 90)):
        p.put("hp_ore_cart", (x, 0.05, z), yaw)
    lamps = Flat()
    floodlight(p, -46, -64, (-10, -84), shadow=True)
    floodlight(p, 46, -64, (20, -84), shadow=True)
    floodlight(p, -46, -120, (-70, -106))
    floodlight(p, 46, -122, (24, -130))
    floodlight(p, 108, -66, (88, -84))
    floodlight(p, -46, -156, (-22, -140))
    # lamps at the head of the slips, so that the town sees what it builds: her bow, and the name on the crane
    for x, aim, e, half in ((-17, (0.55, 0.42, -1), 26.0, 42), (17, (-0.55, 0.42, -1), 26.0, 42), (-9, (0.05, 0.62, -1), 90.0, 24), (9, (-0.05, 0.62, -1), 90.0, 24)):
        z = -49.0 if abs(x) > 10 else -60.5
        p.light((x, 1.3, z), COOL if abs(x) > 10 else WARM, e, 34 if abs(x) > 10 else 90, spot=half, aim=aim, far=500)
        f = Flat()
        f.box("steel_dark", (1.5, 0.5, 0.9), (0, 0.25, 0), bevel=0.05), f.box("steel_dark", (1.3, 0.7, 0.4), (0, 0.85, 0), rx(-35), bevel=0)
        f.box("lamp_cool" if abs(x) > 10 else "lamp_warm", (1.1, 0.5, 0.02), np.array([0, 0.85, 0]) + rx(-35) @ np.array([0, 0, 0.21]), rx(-35), bevel=0), f.collide((1.5, 1.1, 0.9), (0, 0.55, 0))
        lamps.merge(f, (x, 0, z), ry(180 - math.degrees(math.atan2(aim[0], 1))))
    p.own_mesh("slips_uplights", lamps)
    p.volume("harrow_yard", "job", (0, 2, -52), (90, 5, 16))


# ---------------------------------------------------------------- HULL 212
RING = [(0, 2.4), (6.6, 2.4), (9.5, 3.8), (10, 5.6), (10, 9.1), (10, 12.6), (7.8, 16.2), (0, 16.8)]   # half of her, keel to roof
BOW, STERN, CLOSED = -62.0, -158.0, -86.0   # CLOSED is the bulkhead: nobody goes before it
DOORS = (-92.0, -140.0)   # ways in from the scaffold, east side


def section(z, grow=0.0):
    """Half her outline at z: whole as far as -80, then a blunt wedge to the bow."""
    t = np.clip((z + 82) / 20, 0, 1) ** 1.5
    return [(x * (1 - 0.42 * t) + (grow if x > 0 else 0), 11 + (y - 11) * (1 - 0.42 * t) + (grow if y > 11 else -grow if y < 4 else 0)) for x, y in RING]


def hull(p):
    m, g = Flat(), np.random.default_rng(212)
    n = int((BOW - STERN) / 4)
    whole = lambda i, k: 1.5 - 1.75 * (i + 0.5) / n + (0.5 if k < 3 else -0.12 if k > 4 else 0)   # the belly goes on first
    for i in range(n + 1):
        z = BOW - 4 * i
        zs = [z] + ([z - 2] if i < n and i > n * 0.4 and not any(abs(z - 2 - d) < 1 for d in DOORS) else [])
        for zz in zs:
            r = section(zz, -0.2)
            for s in (-1, 1):
                for (xa, ya), (xb, yb) in zip(r, r[1:]):
                    m.beam("rust" if zz == z else "steel_dark", (s * xa, ya, zz), (s * xb, yb, zz), 0.16, 0.42, color=0.85 if (i * 7) % 4 else 0.6)
                if zz < CLOSED:
                    p.collide((0.5, 7.6, 0.3), (s * 9.85, 9.2, zz))
    for s in (-1, 1):   # stringers, running out past the last frame at odd lengths
        for k, (x, y) in enumerate(RING[1:7]):
            m.beam("steel_dark", (s * (x - 0.3), y - (0.3 if y > 12 else -0.3 if y < 3 else 0), -81), (s * (x - 0.3), y - (0.3 if y > 12 else -0.3 if y < 3 else 0), STERN - 1.5 * ((k * 5 + (s > 0)) % 3) / 2), 0.16)
    for i in range(n):
        z0, z1 = BOW - 4 * i, BOW - 4 * i - 4
        a, b = section(z0), section(z1)
        for s in (-1, 1):
            for k in range(len(RING) - 1):
                if s > 0 and k in (3, 4) and any(z1 < d < z0 for d in DOORS):
                    continue
                parts = 2 if k in (0, 5, 6) else 1
                for h in range(parts):
                    if g.random() > whole(i, k):
                        continue
                    f0, f1 = h / parts, (h + 1) / parts
                    P = lambda r, f: (s * (r[k][0] + (r[k + 1][0] - r[k][0]) * f), r[k][1] + (r[k + 1][1] - r[k][1]) * f)
                    (x0, y0), (x1, y1), (x2, y2), (x3, y3) = P(a, f0), P(a, f1), P(b, f1), P(b, f0)
                    new = i > n * 0.5 and g.random() < 0.45   # bare plate and red lead that nobody has painted yet
                    c, col = ("black", 1.6) if k < 3 else ("steel_dark", 1.0) if k == 6 else ("yellow", np.array(YEL) * (0.8 + 0.15 * g.random()))
                    if new:
                        c, col = (("rust", 1.0), ("wall_panel_dark", 0.75), ("steel", 0.7))[g.integers(3)]
                    elif g.random() < 0.07:
                        c, col = "rust", 0.9
                    quad(m, c, [(x0, y0, z0), (x1, y1, z0), (x2, y2, z1), (x3, y3, z1)], (s * 1, (y0 + y1) / 2 - 10, 0), 0.12, 0.03, col)
                    if new and g.random() < 0.55:   # a weld still glowing along its edge
                        e = np.array([x3, y3, z1 + 0.05]), np.array([x2, y2, z1 + 0.05])
                        o = np.array([s * 0.08, 0.02, 0])
                        m.beam("glow_hot", e[0] + (e[1] - e[0]) * 0.1 + o, e[0] + (e[1] - e[0]) * (0.5 + 0.4 * g.random()) + o, 0.05)
            if i % 2 == 0 and i < n * 0.55:   # Harrow's outside ribs
                r = section(z1 + 2, 0.16)
                for (xa, ya), (xb, yb) in zip(r[2:], r[3:7]):
                    m.beam("yellow", (s * xa, ya, z1 + 2), (s * xb, yb, z1 + 2), 0.34, 0.3, color=OLD)
        # solid: a box for the closed bow, then belly and sides
        w = 2 * max(x for x, _ in b)
        if z1 >= CLOSED:
            lo, hi = b[0][1], b[-1][1]
            p.collide((w, hi - lo - 2.4, 4), (0, (lo + hi) / 2 + 0.6, (z0 + z1) / 2))
            p.collide((w * 0.72, 2, 4), (0, lo + 1, (z0 + z1) / 2))
        else:
            p.collide((14, 3.4, 4), (0, 4.1, (z0 + z1) / 2))
            for s in (-1, 1):
                if i < n * 0.55 and not (s > 0 and any(z1 < d < z0 for d in DOORS)):
                    p.collide((0.3, 7.5, 4), (s * 10, 9.2, (z0 + z1) / 2))
            if i < n * 0.6:
                p.collide((16, 0.6, 4), (0, 16.4, (z0 + z1) / 2))
    # the blunt nose: a flat face with the big cab windows over it
    r = section(BOW, 0.06)
    face = r + [(-x, y) for x, y in r[-2:0:-1]]
    upright(m, "yellow", face, 0.14, (0, 0, BOW), color=YEL)
    lo, hi = r[0][1], r[-1][1]
    upright(m, "black", [(-4.1, lo + 0.1), (4.1, lo + 0.1), (5.3, lo + 1.5), (-5.3, lo + 1.5)], 0.08, (0, 0, BOW + 0.14), color=1.6)
    for s in (-1, 1):
        for x in (1.4, 4.0):
            m.box("steel_dark", (2.3, 1.9, 0.16), (s * x, 11.6, BOW + 0.2), bevel=0.03)
            m.box("window_warm" if s * x in (-1.4, 1.4, 4.0) else "glass_dark", (2.0, 1.6, 0.06), (s * x, 11.6, BOW + 0.27), bevel=0)
        m.cyl("steel_dark", 0.5, 0.3, (s * 4.2, 8.4, BOW + 0.14), rx(90), seg=20)
        m.cyl("lamp_cool", 0.38, 0.04, (s * 4.2, 8.4, BOW + 0.43), rx(90), seg=20)
        for y in (9.9, 13.4):
            m.beam("yellow", (0, y, BOW + 0.22), (s * 5.6, y, BOW + 0.22), 0.28, 0.24, color=OLD)
        m.text("paint_white", "HULL 212", 1.4, (s * 10.08, 7.4, -84), ry(90 * s), depth=0, track=0.1)
        m.text("paint_white", "HARROW", 1.7, (s * 10.08, 10.1, -100), ry(90 * s), depth=0, track=0.25)
    m.text("black", "212", 1.3, (0, 7.9, BOW + 0.17), depth=0, track=0.1)
    # raised cab on her roof
    for s in (-1, 1):
        quad(m, "yellow", [(s * 3.4, 15.4, -66), (s * 3.0, 19.2, -68.2), (s * 3.0, 19.2, -77), (s * 3.4, 16.0, -77)], (s, 0, 0), 0.16, 0, YEL)
        quad(m, "glass_dark", [(s * 3.34, 17.2, -67.6), (s * 3.16, 18.7, -68.5), (s * 3.16, 18.7, -74), (s * 3.34, 17.2, -74)], (s, 0.1, 0), 0.06, 0)
    quad(m, "yellow", [(-3.4, 15.2, -65.9), (3.4, 15.2, -65.9), (3.0, 19.2, -68.2), (-3.0, 19.2, -68.2)], (0, 0, 1), 0.16, 0, YEL)
    for k in range(3):
        x = -2.05 + 2.05 * k
        quad(m, "window_warm" if k != 2 else "glass_dark", [(x - 0.92, 16.9, -66.8), (x + 0.92, 16.9, -66.8), (x + 0.86, 18.8, -67.9), (x - 0.86, 18.8, -67.9)], (0, 0.5, 1), 0.08, 0)
    m.box("steel_dark", (6.5, 0.2, 9.4), (0, 19.25, -72.6), bevel=0.03)
    m.box("yellow", (6.2, 3.4, 0.16), (0, 17.5, -77), bevel=0, color=YEL)
    p.collide((6.8, 3.4, 11), (0, 17.6, -71.5))
    m.rod("steel", (1.8, 19.3, -74), (1.8, 23, -74), 0.05, seg=6), beacon(m, (-1.6, 19.8, -74), 0.22)
    # deck, bulkheads, pipes
    deck = Flat()
    L = CLOSED - STERN - 2
    deck.box("steel_dark", (18.6, 0.16, L), (0, DECK - 0.1, CLOSED - L / 2), bevel=0)
    deck.collide((18.6, 0.3, L), (0, DECK - 0.15, CLOSED - L / 2))
    for i in range(int(L / 4)):
        for x in (-6.2, 6.2):
            deck.box("wall_panel_dark" if (i * 3 + (x > 0)) % 4 else "rust", (5.9, 0.02, 3.94), (x, DECK - 0.01, CLOSED - 2 - 4 * i), bevel=0, color=0.72)
    deck.box("grating", (5.8, 0.02, L), (0, DECK - 0.012, CLOSED - L / 2), bevel=0)
    for x in (-3.0, 3.0):
        deck.box("yellow", (0.12, 0.012, L), (x, DECK + 0.002, CLOSED - L / 2), bevel=0, color=YEL)
    for d in DOORS:   # gangplates out to the scaffold
        deck.box("steel_dark", (2.0, 0.1, 2.0), (10.1, DECK - 0.045, d), bevel=0.01, color=0.9, solid=True)
        for z in (d - 1.06, d + 1.06):
            deck.box("yellow", (1.9, 1.1, 0.06), (10.1, DECK + 0.55, z), bevel=0, color=OLD, solid=True)
    half = [(x - 0.42, y - (0.4 if y > 12 else 0)) for x, y in RING if y > 5] + [(0, 16.4)]
    half = [(9.45, DECK)] + [q for q in half[1:-2]] + [(0, 16.35)]
    outline = half + [(-x, y) for x, y in half[-2::-1]]
    for z, door in ((CLOSED, False), (-110, True), (-134, True)):
        hole = [(-2, DECK + 0.001), (2, DECK + 0.001), (2, DECK + 3.4), (-2, DECK + 3.4)] if door else None
        if door:
            hole = None
            out = [(2, DECK)] + half + [(0, DECK + 3.4), (2, DECK + 3.4)]
            for s in (-1, 1):
                upright(deck, "wall_panel_dark", [(s * x, y) for x, y in out], 0.2, (0, 0, z - 0.1), color=0.75)
                deck.box("yellow", (0.24, 3.5, 0.4), (s * 2.1, DECK + 1.75, z), bevel=0.02, color=YEL)
                p.collide((7.5, 10, 0.24), (s * 5.75, DECK + 5, z))
            deck.box("yellow", (4.4, 0.24, 0.4), (0, DECK + 3.55, z), bevel=0.02, color=YEL)
            p.collide((4, 6.4, 0.24), (0, DECK + 6.7, z))
        else:
            upright(deck, "wall_panel_dark", outline, 0.2, (0, 0, z - 0.1), color=0.75)
            p.collide((19, 10, 0.3), (0, DECK + 5, z))
    for z, s in ((-110, "HOLD 1"), (-134, "HOLD 2")):
        board(deck, s, 0.45, (0, DECK + 4.3, z + 0.1)), board(deck, s, 0.45, (0, DECK + 4.3, z - 0.1), ry(180))
    board(deck, [("HULL 212", 0.5), ("HARD HATS PAST HERE", 0.26)], 0.4, (0, DECK + 3.2, CLOSED - 0.1), ry(180))
    for s, x, y, rr, c, end in ((-1, 8.9, 11.6, 0.3, "steel", -150), (-1, 9.0, 10.7, 0.14, "red", -144), (1, 8.9, 11.7, 0.24, "blue_grey", -138), (1, 9.0, 10.9, 0.12, "yellow", -152), (-1, 7.9, 14.3, 0.4, "linen", -128)):
        deck.rod(c, (s * x, y, CLOSED), (s * x, y, end), rr, seg=10)
    p.own_mesh("slips_hull", m)
    p.own_mesh("slips_hull_deck", deck)
    rail(p, -8.9, -8.9, CLOSED - 0.3, STERN + 2.2, DECK)
    cut = [(CLOSED - 0.3 - d - 1.05, CLOSED - 0.3 - d + 1.05) for d in DOORS]
    rail(p, 8.9, 8.9, CLOSED - 0.3, STERN + 2.2, DECK, cut)
    rail(p, -8.9, 8.9, STERN + 2.3, STERN + 2.3, DECK)


def cradle(p):
    """Keel blocks, bilge cradles and the props that hold her up."""
    m = Flat()
    for i in range(16):
        z = -68 - 6 * i
        y = section(z)[0][1]
        for k in range(int(round((y - 0.02) / 0.6))):
            h = y / round(y / 0.6)
            m.box("timber" if k % 2 else "concrete", (2.6 - 0.2 * k, h - 0.02, 1.5), (0, h * (k + 0.5), z), bevel=0.02, color=0.8)
        m.collide((2.4, y, 1.5), (0, y / 2, z))
        if i < 2:
            continue
        for s in (-1, 1):
            m.box("concrete", (1.8, 0.5, 1.8), (s * 7.6, 0.25, z), bevel=0.04, color=0.7)
            m.box("yellow", (0.5, 1.8, 0.9), (s * 7.6, 1.4, z), bevel=0.02, color=OLD)
            quad(m, "timber", [(s * 6.7, 2.42, z - 0.7), (s * 9.3, 3.6, z - 0.7), (s * 9.3, 3.6, z + 0.7), (s * 6.7, 2.42, z + 0.7)], (0, -1, 0), 0.22, 0)
            m.beam("yellow", (s * 7.6, 0.6, z), (s * 9.1, 3.4, z), 0.24, color=OLD)
            m.collide((1.8, 2.5, 1.5), (s * 7.6, 1.25, z))
            if s < 0 and i % 2 == 0:   # raking shores on the side that has no scaffold
                m.beam("timber", (-15.5, 0.1, z), (-10.15, 8.6, z), 0.34)
                m.box("concrete", (1.0, 0.4, 1.0), (-15.5, 0.2, z), bevel=0.04, color=0.7)
                m.collide((1.6, 2.4, 0.6), (-14.8, 1.2, z))
    p.own_mesh("slips_cradle", m)


def scaffold(p):
    m = Flat()
    X0, X1, Z0, Z1 = 10.75, 13.15, -72.4, -155.6
    up = (-112.0, -84.0)   # the stretch that has an upper walk
    for lvl, a, b in ((DECK, Z0, Z1), (10.0, up[1], up[0])):
        m.box("grating", (X1 - X0, 0.03, a - b), ((X0 + X1) / 2, lvl - 0.022, (a + b) / 2), bevel=0)
        m.collide((X1 - X0, 0.2, a - b), ((X0 + X1) / 2, lvl - 0.1, (a + b) / 2))
        for x in (X0 + 0.04, X1 - 0.04):
            m.box("yellow", (0.08, 0.22, a - b), (x, lvl - 0.14, (a + b) / 2), bevel=0, color=OLD)
    for i in range(22):
        z = Z0 - 0.1 - (Z0 - Z1 - 0.2) * i / 21
        high = 11.1 if up[0] - 0.5 < z < up[1] + 0.5 else 7.1
        for x in (X0 + 0.02, X1 - 0.02):
            m.rod("steel", (x, 0, z), (x, high, z), 0.05, seg=6)
            m.box("timber", (0.35, 0.06, 0.35), (x, 0.03, z), bevel=0)
        for y in (2.9, DECK - 0.2):
            m.rod("steel", (X0, y, z), (X1, y, z), 0.035, seg=5)
        m.collide((0.14, 6, 0.14), (X1 - 0.02, 3, z)).collide((0.14, 6, 0.14), (X0 + 0.02, 3, z))
        if i % 3 == 0 and i < 21:
            zn = Z0 - 0.1 - (Z0 - Z1 - 0.2) * (i + 1) / 21
            m.rod("steel", (X1, 0.3, z), (X1, DECK - 0.2, zn), 0.03, seg=5)
    for k, (z, s, c) in enumerate(((-86, 0, "#8C7A4E"), (-124, 1, "#5E6E72"), (-146, 0, "#8C7A4E"))):   # dust sheets tied to the outside
        m.sheet("cloth", lambda u, v, z=z, k=k: (X1 + 0.1 + 0.05 * math.sin(14 * u + k), 0.9 + 4.6 * v, z - 7 * u), 16, 3, c)
    # ways up: two flights and a landing at each end, and one flight to the upper walk
    def landing(x, y, z0, z1):
        m.box("grating", (2.1, 0.03, z1 - z0), (x, y - 0.022, (z0 + z1) / 2), bevel=0)
        m.collide((2.1, 0.2, z1 - z0), (x, y - 0.1, (z0 + z1) / 2))
        for zz in (z0 + 0.05, z1 - 0.05):
            m.box("yellow", (2.1, 0.22, 0.08), (x, y - 0.14, zz), bevel=0, color=OLD)
            for xx in (x - 0.98, x + 0.98):
                m.box("yellow", (0.12, y - 0.03, 0.12), (xx, (y - 0.03) / 2, zz), bevel=0, color=OLD)
                m.collide((0.16, y, 0.16), (xx, y / 2, zz))
        for xx in (x - 1.0, x + 1.0):
            m.box("yellow", (0.08, 0.22, z1 - z0), (xx, y - 0.14, (z0 + z1) / 2), bevel=0, color=OLD)
    SX = 14.25
    for z, d in ((-62.0, -1), (-166.0, 1)):
        yaw = 0 if d < 0 else 180
        p.put("hw_stair_3", (SX, 0, z), yaw)
        a = z + d * 4.2
        landing(SX, 3.0, *sorted((a, a + d * 2)))
        rail(p, SX + 1.0, SX + 1.0, *sorted((a, a + d * 2)), 3.0)
        rail(p, SX - 1.0, SX - 1.0, *sorted((a, a + d * 2)), 3.0)
        p.put("hw_stair_3", (SX, 3.0, a + d * 2), yaw)
        b = a + d * 6.2
        landing(SX, DECK, *sorted((b, b + d * 2.4)))
        rail(p, SX + 1.0, SX + 1.0, *sorted((b, b + d * 2.4)), DECK)
        rail(p, SX - 1.0, SX + 1.0, b + d * 2.4, b + d * 2.4, DECK)
    landing(SX, DECK, -86.2, -84.2)
    rail(p, SX + 1, SX + 1, -84.2, -86.2, DECK), rail(p, SX - 1, SX + 1, -84.2, -84.2, DECK)
    p.put("hw_stair_4", (SX, DECK, -86.2), 0)
    landing(SX, 10.0, -93.8, -91.8)
    rail(p, SX + 1, SX + 1, -91.8, -93.8, 10.0), rail(p, SX - 1, SX + 1, -93.8, -93.8, 10.0)
    p.own_mesh("slips_scaffold", m)
    gaps = lambda top, *z: [(top - a, top - b) for a, b in z]
    rail(p, X1 - 0.05, X1 - 0.05, Z0, Z1, DECK, gaps(Z0, (-72.4, -74.8), (-84.2, -86.2), (-153.2, -155.6)))
    rail(p, X0 + 0.05, X0 + 0.05, Z0, Z1, DECK, gaps(Z0, *((d + 1.05, d - 1.05) for d in DOORS)))
    rail(p, X0, X1, Z0, Z0, DECK), rail(p, X0, X1, Z1, Z1, DECK)
    rail(p, X1 - 0.05, X1 - 0.05, up[1], up[0], 10.0, gaps(up[1], (-91.8, -93.8)))
    rail(p, X0 + 0.05, X0 + 0.05, up[1], up[0], 10.0)
    rail(p, X0, X1, up[1], up[1], 10.0), rail(p, X0, X1, up[0], up[0], 10.0)


def aboard(p):
    """What the shift left on her deck."""
    m = Flat()
    path = []
    for z in np.arange(-88, -155, -6.0):   # a string of bulbs down one side, hung from the frames
        path += list(catenary((-7.6, DECK + 4.6, z), (-7.6, DECK + 4.6, z - 6), 0.5, 4))[:-1]
    m.tube("black", path, 0.02, seg=4, caps=False)
    for z in np.arange(-91, -155, -6.0):
        m.sphere("lamp_warm", 0.09, (-7.6, DECK + 3.95, z), seg=8, rings=5)
    for z in (-94, -116, -130, -148):
        p.light((-3, DECK + 4.6, z), WARM, 5.0, 15, far=160)
    # engine frame waiting for her engines, and the big pump that came too early
    for s in (-1, 1):
        m.lathe("steel_dark", [(1.3, 0), (1.9, 0), (1.9, 0.5), (1.3, 0.5), (1.3, 0)], (s * 4.2, DECK + 2.3, -151), rx(90), seg=28)
        m.box("yellow", (4.4, 0.5, 0.9), (s * 4.2, DECK + 0.25, -150.8), bevel=0.02, color=OLD, solid=True)
        m.collide((3.8, 3.8, 0.6), (s * 4.2, DECK + 2.3, -150.75))
    m.rod("blue_grey", (5.6, DECK + 1.5, -121), (5.6, DECK + 1.5, -127), 1.1, seg=20, caps=True)
    for z in (-122, -126):
        m.box("steel_dark", (2.4, 0.7, 0.4), (5.6, DECK + 0.35, z), bevel=0.02)
        m.rod("steel_dark", (5.6, DECK + 1.5, z - 0.1), (5.6, DECK + 1.5, z + 0.1), 1.16, seg=20, caps=True)
    m.rod("steel", (5.6, DECK + 2.5, -124), (5.6, DECK + 3.4, -124), 0.3, seg=12, caps=True)
    m.collide((2.4, 2.7, 6), (5.6, DECK + 1.35, -124))
    weld_cart(m, (-6.4, DECK, -99), 70), weld_cart(m, (6.4, DECK, -143.5), 200)
    for x, z, a in ((-6.4, -114, 0), (-6.0, -140, 90)):   # cable drums
        q = ry(a)
        for s in (-0.5, 0.5):
            m.cyl("timber", 0.75, 0.08, np.array([x, DECK + 0.75, z]) + q @ np.array([s - 0.04, 0, 0]), q @ rz(-90), seg=20)
        m.rod("black", np.array([x, DECK + 0.75, z]) + q @ np.array([-0.46, 0, 0]), np.array([x, DECK + 0.75, z]) + q @ np.array([0.46, 0, 0]), 0.55, seg=20)
        m.collide((1.1, 1.5, 1.5), (x, DECK + 0.75, z), q)
    for i in range(5):   # plates stood against the frames
        m.box(("rust", "steel", "wall_panel_dark")[i % 3], (0.07, 2.2, 3.0), (-8.0 + 0.12 * i, DECK + 1.1, -127 + 0.1 * i), rz(-7), bevel=0, color=0.8)
    m.collide((1.0, 2.2, 3.2), (-7.8, DECK + 1.1, -127))
    for k, (x0, z0, x1, z1) in enumerate(((-6.4, -98, -2.6, -106), (6.2, -142, 1.8, -147))):   # leads snaking away from the welding carts
        m.tube("rubber", smooth_path([(x0, DECK + 0.05, z0), ((x0 + x1) / 2 + 1, DECK + 0.03, (z0 + z1) / 2), (x1, DECK + 0.03, z1)], 6), 0.03, seg=5)
    p.own_mesh("slips_aboard", m, far=180)
    p.put("hp_toolbox", (-4.4, DECK, -104), 30)
    p.put("hp_extinguisher", (2.7, DECK, -110.5)).put("pr_bench", (-7.6, DECK, -90), 90).put("pr_crate_orange", (-7.2, DECK, -120))
    p.volume("slips_hull_deck_job", "job", (0, DECK + 2, -122), (17, 4, 60))


def crane(p):
    """The great crane: 46 m to the top of its girders, 50 m between its rails."""
    m, cz, gx = Flat(), -122.0, 25.0
    top = 39.0
    for s in (-1, 1):
        x = s * gx
        m.box("steel", (0.18, 0.14, 104), (x, 0.07, -114), bevel=0)   # its rails
        m.box("concrete", (1.6, 0.05, 104), (x, 0.0, -114), bevel=0, color=0.75)
        for e in (-62.6, -165.4):
            m.box("yellow", (1.4, 1.2, 0.6), (x, 0.6, e), bevel=0.03, color=YEL, solid=True)
        for d in (-1, 1):
            zf = cz + d * 9
            m.box("yellow", (1.9, 1.3, 5.2), (x, 1.5, zf), bevel=0.05, color=YEL, solid=True)   # bogies
            for k in (-1.7, -0.6, 0.6, 1.7):
                m.cyl("steel_dark", 0.5, 0.5, (x - 0.25, 0.64, zf + k), rz(-90), seg=20)
            m.collide((1.2, 1.1, 5), (x, 0.55, zf))
            # box legs leaning in to the top, with a stiffener every few metres
            a, b = np.array([x, 2.1, zf]), np.array([x, top, cz + d * 3.4])
            m.beam("yellow", a, b, 1.7, 1.5, color=YEL)
            u = (b - a) / np.linalg.norm(b - a)
            for f in np.arange(0.1, 1, 0.1):
                m.beam("yellow", a + (b - a) * f - u * 0.1, a + (b - a) * f + u * 0.1, 1.84, 1.64, color=OLD)
            m.collide((1.7, np.linalg.norm(b - a), 1.6), (a + b) / 2, rx(math.degrees(math.atan2(-d * 5.6, top - 2.1))))
        m.beam("yellow", (x, 9.5, cz - 7.9), (x, 9.5, cz + 7.9), 1.0, color=YEL)
        m.beam("yellow", (x, top - 1, cz - 4), (x, top - 1, cz + 4), 1.3, color=YEL)
        m.beam("yellow", (x, 9.5, cz - 7.4), (x, 23, cz + 5.6), 0.5, color=OLD)
        for y in np.arange(3, top, 0.9):   # ladder up the south leg
            zz = cz + 9 - 5.6 * (y - 2.1) / (top - 2.1) + 0.95
            m.box("steel_dark", (0.5, 0.05, 0.05), (x, y, zz), bevel=0)
        for e in (-0.25, 0.25):
            m.beam("steel_dark", (x + e, 2.4, cz + 9.9), (x + e, top, cz + 4.35), 0.05)
    for d in (-1, 1):   # twin box girders, ribbed, with her maker's name on both outsides
        z = cz + d * 2.7
        m.box("yellow", (60, 5, 1.7), (0, top + 2.5, z), bevel=0.06, color=YEL)
        m.collide((60, 5, 1.7), (0, top + 2.5, z))
        for i in range(21):
            x = -30 + 3 * i
            if abs(x) > 16:
                m.box("yellow", (0.16, 4.8, 0.16), (x, top + 2.5, z + d * 0.9), bevel=0, color=OLD)
        for y in (top + 0.15, top + 4.85):
            m.box("yellow", (60.1, 0.3, 2.0), (0, y, z), bevel=0, color=OLD)
        m.text("paint_white", "HARROW", 3.1, (0, top + 0.95, z + d * 0.851), ry(0 if d > 0 else 180), depth=0.05, track=0.42)
        rl = z + d * 0.75
        m.rod("yellow", (-30, top + 6.1, rl), (30, top + 6.1, rl), 0.05, seg=5, color=YEL)
        for i in range(16):
            m.rod("yellow", (-30 + 4 * i, top + 5, rl), (-30 + 4 * i, top + 6.1, rl), 0.04, seg=5, color=YEL)
    for s in (-1, 1):
        m.box("yellow", (1.6, 4.6, 3.7), (s * 29, top + 2.5, cz), bevel=0, color=OLD)
        beacon(m, (s * 29, top + 5.9, cz), 0.4)
    # trolley, ropes, hook and a plate on its way down
    tx = 3.0
    m.box("steel_dark", (6, 0.6, 7.2), (tx, top + 5.35, cz), bevel=0.05)
    m.box("yellow", (4.4, 1.6, 4.2), (tx, top + 6.4, cz), bevel=0.06, color=YEL)
    m.rod("steel", (tx - 1.6, top + 6.0, cz - 2.6), (tx + 1.6, top + 6.0, cz - 2.6), 0.6, seg=16, caps=True)
    hy = 27.0
    for dx in (-0.6, 0.6):
        for dz in (-0.35, 0.35):
            m.rod("steel_dark", (tx + dx, hy + 1, cz + dz), (tx + dx, top + 5.2, cz + dz), 0.04, seg=5)
    m.box("yellow", (1.9, 1.6, 1.0), (tx, hy + 0.6, cz), bevel=0.06, color=YEL)
    for dz in (-0.52, 0.52):
        m.box("black", (1.9, 0.3, 0.02), (tx, hy + 0.5, cz + dz), bevel=0)
    m.tube("steel_dark", smooth_path([(tx, hy - 0.2, cz), (tx, hy - 0.9, cz), (tx + 0.45, hy - 1.3, cz), (tx, hy - 1.75, cz), (tx - 0.45, hy - 1.35, cz)], 5), 0.13, seg=8)
    q = ry(14) @ rz(5)
    pc = np.array([tx, hy - 6.6, cz])
    m.box("rust", (9, 0.14, 5), pc, q, bevel=0.01)
    m.text("paint_white", "212 / P 88", 0.8, pc + q @ np.array([0, -0.085, -0.3]), q @ rx(90), depth=0)
    for sx in (-1, 1):
        for sz in (-1, 1):
            m.rod("steel_dark", pc + q @ np.array([sx * 3.6, 0.1, sz * 2]), (tx, hy - 1.7, cz), 0.04, seg=5)
            m.box("yellow", (0.4, 0.3, 0.3), pc + q @ np.array([sx * 3.6, 0.14, sz * 2]), q, bevel=0.02, color=YEL)
    p.collide((9, 0.3, 5), pc, q)
    # the operator's cab, hung under the south girder
    c = np.array([16.0, top - 1.7, cz + 2.7])
    m.box("yellow", (3.4, 0.9, 3.2), c - [0, 1.15, 0], bevel=0.05, color=YEL)
    m.box("window_warm", (3.1, 1.6, 2.9), c + [0, 0.05, 0], bevel=0, color=0.8)
    for sx in (-1, 1):
        for sz in (-1, 1):
            m.box("yellow", (0.16, 1.7, 0.16), c + [sx * 1.6, 0.1, sz * 1.5], bevel=0, color=YEL)
        m.box("yellow", (0.1, 1.7, 0.1), c + [sx * 0.55, 0.1, 1.48], bevel=0, color=YEL)
    m.box("steel_dark", (3.6, 0.3, 3.4), c + [0, 1.0, 0], bevel=0.03)
    m.box("steel_dark", (1.4, 0.7, 1.4), c + [0, 1.4, 0], bevel=0)
    p.own_mesh("slips_crane", m)
    p.light(c + [-2.5, -2.5, 0], WARM, 3.0, 12, far=300)
    for x in (-18, 18):   # floodlights on the girder, looking straight down at the work
        p.light((x, top - 0.3, cz), COOL, 30.0, 52, spot=36, aim=(-x * 0.35, -38, 14), far=500)
        f = Flat().box("steel_dark", (2.2, 0.4, 1.2), (x, top - 0.25, cz), bevel=0.03)
        p.own_mesh(f"slips_crane_lamp_{'w' if x < 0 else 'e'}", f.box("lamp_cool", (1.9, 0.03, 0.9), (x, top - 0.47, cz), bevel=0))


def weld_cart(m, at, yaw=0.0):
    """Two gas bottles and a welding set on a hand truck. Its handle is at -Z."""
    w = Flat()
    w.box("steel_dark", (0.9, 0.06, 0.8), (0, 0.16, 0), bevel=0.01)
    for s, c in ((-1, "red"), (1, "blue_grey")):
        w.lathe(c, [(0, 0.2), (0.13, 0.2), (0.14, 0.24), (0.14, 1.25), (0.09, 1.4), (0.05, 1.44), (0.05, 1.5), (0, 1.5)], (s * 0.17, 0, -0.2), seg=14)
        w.cyl("gold_foil", 0.04, 0.1, (s * 0.17, 1.5, -0.2), seg=8)
        w.cyl("black", 0.17, 0.08, (s * 0.5 - 0.04, 0.17, -0.25), rz(-90), seg=14)
        w.rod("yellow", (s * 0.4, 0.18, -0.42), (s * 0.4, 1.15, -0.55), 0.022, seg=6, color=YEL)
    w.rod("yellow", (-0.4, 1.15, -0.55), (0.4, 1.15, -0.55), 0.022, seg=6, color=YEL)
    w.box("orange_panel", (0.62, 0.5, 0.42), (0, 0.45, 0.16), bevel=0.02)
    for x in (-0.16, 0.16):
        w.cyl("black", 0.05, 0.03, (x, 0.5, 0.37), rx(90), seg=12)
    w.box("lamp_green", (0.05, 0.03, 0.01), (0, 0.62, 0.372), bevel=0)
    t = np.linspace(0, 4 * math.pi, 26)
    w.tube("rubber", np.column_stack([0.2 * np.cos(t), 0.74 + t * 0.006, 0.16 + 0.16 * np.sin(t)]), 0.025, seg=5)
    w.box("black", (0.26, 0.32, 0.03), (0.28, 0.9, -0.02), rx(-12), bevel=0.02)   # the welder's mask
    w.box("glass_dark", (0.16, 0.07, 0.02), (0.28, 0.95, 0.0), rx(-12), bevel=0)
    w.collide((0.95, 1.5, 0.95), (0, 0.75, -0.05))
    m.merge(w, at, ry(yaw))


# ---------------------------------------------------------------- slip 1: a keel, the plate shop and the furnace
def keel(p):
    """HULL 213, a Drudge: keel, frames and no more yet."""
    m, cx = Flat(), -68.0
    half = [(0, 1.7), (3.4, 1.9), (5.0, 3.2), (5.2, 6.6), (3.9, 8.6), (0, 9.0)]
    m.box("steel_dark", (0.7, 0.6, 40), (cx, 1.5, -108), bevel=0.02, solid=True)
    for i in range(7):
        z = -90 - 6 * i
        for k in range(2):
            m.box("timber" if k else "concrete", (1.9 - 0.2 * k, 0.58, 1.2), (cx, 0.3 + 0.6 * k, z), bevel=0.02, color=0.8)
        m.collide((1.9, 1.8, 1.2), (cx, 0.9, z))
    for i in range(19):
        z = -90 - 2 * i
        t = max(0.0, 1 - i / 5) ** 1.5
        sc = lambda x, y: (x * (1 - 0.45 * t), 5 + (y - 5) * (1 - 0.35 * t))
        full = 2 if i < 2 else 3 if i < 4 else 5   # the last frames are only half up
        for s in (-1, 1):
            r = [sc(*q) for q in half][:full + 1]
            for (xa, ya), (xb, yb) in zip(r, r[1:]):
                m.beam("rust" if i % 3 else "orange_panel", (cx + s * xa, ya, z), (cx + s * xb, yb, z), 0.14, 0.36, color=0.9)
            m.collide((0.5, 6, 0.3), (cx + s * 4.9, 4.6, z)) if i > 2 else None
            if i > 2:
                m.collide((3.2, 0.6, 0.3), (cx + s * 2.2, 2.0, z))
    for s in (-1, 1):
        for (x, y), end in zip(half[1:5], (-126, -126, -122, -112)):
            m.beam("steel_dark", (cx + s * x, y, -99.5), (cx + s * x, y, end), 0.14)
        for z in (-102, -112, -122):
            m.beam("timber", (cx + s * 8.2, 0.1, z), (cx + s * 5.3, 5.4, z), 0.26)
            m.box("concrete", (0.8, 0.3, 0.8), (cx + s * 8.2, 0.15, z), bevel=0.03, color=0.7)
            m.collide((1.0, 2.0, 0.4), (cx + s * 7.8, 1.0, z))
    for z in range(-124, -106, 4):   # first belly plates
        for s in (-1, 1):
            if (z // 4 + s) % 3:
                quad(m, "black" if z % 8 else "rust", [(cx + s * 0.3, 1.62, z), (cx + s * 3.5, 1.78, z), (cx + s * 3.5, 1.78, z + 4), (cx + s * 0.3, 1.62, z + 4)], (0, -1, 0), 0.1, 0.03, 1.4)
    board(m, [("HULL 213", 0.5), ("DRUDGE  40 M", 0.28)], 0.4, (cx, 2.2, -86.2), ink="sign_ink")
    m.collide((2.6, 1.2, 0.14), (cx, 2.2, -86.25))
    for s in (-1, 1):
        m.box("yellow", (0.12, 2.9, 0.12), (cx + s * 1.1, 1.45, -86.3), bevel=0, color=YEL, solid=True)
    p.own_mesh("slips_keel", m)
    p.put("pr_scaffold", (-60.6, 0, -106), 90).put("pr_scaffold", (-60.6, 0, -117), 90)
    p.light((cx, 6.8, -104), WARM, 5.0, 14, far=200), p.light((cx, 6.8, -118), WARM, 5.0, 14, far=200)
    b = Flat()
    b.tube("black", list(catenary((cx, 8.75, -98), (cx, 8.75, -110), 0.9, 8)) + list(catenary((cx, 8.75, -110), (cx, 8.75, -124), 0.9, 8))[1:], 0.02, seg=4)
    for z, y in ((-101, 8.05), (-104, 7.8), (-107, 8.05), (-113.5, 8.05), (-117, 7.8), (-120.5, 8.05)):
        b.sphere("lamp_warm", 0.09, (cx, y, z), seg=8, rings=5)
    p.own_mesh("slips_keel_bulbs", b, far=200, shadow=False)


def plate_shop(p):
    """An open shed: plates in racks, the bending rolls with one going through, batteries and welding carts."""
    m = Flat()
    X0, X1, Z0, Z1, H = -106.0, -90.0, -96.0, -66.0, 7.0
    for z in np.linspace(Z0, Z1, 5):
        for x in (X0, X1):
            m.box("yellow", (0.36, H, 0.36), (x, H / 2, z), bevel=0.02, color=OLD, solid=True)
            m.box("concrete", (0.9, 0.4, 0.9), (x, 0.2, z), bevel=0.03, color=0.7)
        ridge = (X0 + X1) / 2
        for x in (X0, X1):
            m.beam("yellow", (x, H, z), (ridge, H + 2.2, z), 0.26, color=OLD)
            m.beam("yellow", (x, H - 1.6, z), (x + (1.8 if x == X0 else -1.8), H + 0.4, z), 0.16, color=OLD)
        m.beam("yellow", (X0, H, z), (X1, H, z), 0.16, color=OLD)
        m.beam("yellow", (ridge, H, z), (ridge, H + 2.2, z), 0.14, color=OLD)
    for s in (-1, 1):
        for i in range(10):
            z = Z0 - 0.6 + 3.12 * (i + 0.5)
            for k in range(2):
                f = lambda t: ((X0 + X1) / 2 + s * 8.7 * t, H + 2.44 - 2.39 * t)
                (xa, ya), (xb, yb) = f(k / 2), f((k + 1) / 2)
                quad(m, "rust" if (i * 3 + k * 5 + s) % 7 == 0 else "plate_rust" if (i + k) % 2 else "wall_panel_dark", [(xa, ya, z - 1.56), (xb, yb, z - 1.56), (xb, yb, z + 1.56), (xa, ya, z + 1.56)], (0, 1, 0), 0.08, 0.01, 0.75)
        p.collide((9.2, 0.2, 31), ((X0 + X1) / 2 + s * 4.3, H + 1.3, (Z0 + Z1) / 2), rz(-s * 15.4))
    board(m, "PLATE SHOP", 0.7, ((X0 + X1) / 2, H - 0.75, Z1 + 0.1), ink="sign_ink")
    for x in (X0 + 4.5, X1 - 4.5):
        m.box("yellow", (0.06, 0.9, 0.06), (x, H - 0.45, Z1 + 0.06), bevel=0, color=OLD)
    for z in (-72, -81, -90):
        room_light(p, m, -98, H, z, 5.0, 13, 0.6, 140)
    # upright racks with plates filed in them like books
    for z0 in (-71.5, -79.0):
        for i in range(8):
            z = z0 - 0.6 * i
            m.box("blue_grey", (4.4, 0.12, 0.1), (-103, 0.25, z), bevel=0)
            for x in (-104.8, -101.2):
                m.box("blue_grey", (0.1, 2.2, 0.1), (x, 1.1, z), bevel=0)
            if i < 7 and i != 3:
                c = ("rust", "steel", "wall_panel_dark", "rust", "yellow", "steel")[i % 6]
                for k in range(1 + i % 3):
                    m.box(c, (3.9 - 0.3 * k, 2.3 + 0.3 * ((i + k) % 2), 0.06), (-103 + 0.1 * k, 1.5, z - 0.16 - 0.1 * k), bevel=0, color=0.8)
        for x in (-104.8, -101.2):
            m.box("blue_grey", (0.14, 0.14, 4.4), (x, 0.08, z0 - 2.1), bevel=0)
        m.collide((4.4, 2.7, 4.5), (-103, 1.35, z0 - 2.1))
        board(m, "10 MM" if z0 > -75 else "16 MM", 0.22, (-103, 1.9, z0 + 0.12))
    # bending rolls: three long rollers between two heads, and a plate half bent
    r = Flat()
    for s in (-1, 1):
        r.box("teal", (0.7, 1.9, 1.7), (s * 2.9, 0.95, 0), bevel=0.05)
        r.box("steel_dark", (0.9, 0.24, 2.1), (s * 2.9, 0.12, 0), bevel=0.02)
        for y, z in ((1.55, 0), (0.95, 0.42), (0.95, -0.42)):
            r.cyl("steel_dark", 0.24, 0.06, (s * 3.25 - (0.06 if s < 0 else 0), y, z), rz(-90), seg=16)
    for y, z in ((1.55, 0), (0.95, 0.42), (0.95, -0.42)):
        r.rod("steel_bright", (-2.6, y, z), (2.6, y, z), 0.26, seg=20)
    bent = lambda off: (lambda u, v: (-2.1 + 4.2 * u, 1.25 + off + (0.0 if v < 0.45 else 3.4 * (1 - math.cos(1.9 * (v - 0.45)))), 2.6 - 2.6 * v / 0.45 if v < 0.45 else -3.4 * math.sin(1.9 * (v - 0.45))))
    for off in (-0.03, 0.03):
        r.sheet("rust", bent(off), 1, 20, both=True)
    r.box("steel_dark", (0.5, 1.1, 0.4), (3.9, 0.55, 1.1), bevel=0.02), r.box("lamp_green", (0.06, 0.06, 0.02), (3.8, 0.95, 1.31), bevel=0), r.cyl("red", 0.06, 0.05, (4.0, 0.92, 1.3), rx(90), seg=12)
    for z in (2.0, ):
        for x in (-1.6, 1.6):
            r.box("yellow", (0.12, 1.15, 0.12), (x, 0.58, z), bevel=0, color=YEL)
        r.rod("steel", (-2.0, 1.14, z), (2.0, 1.14, z), 0.07, seg=8)
    r.collide((6.8, 2.0, 2.0), (0, 1, 0)).collide((4.2, 1.3, 2.0), (0, 0.65, 1.7)).collide((4.2, 3.2, 3.2), (0, 2.6, -2.2)).collide((0.5, 1.1, 0.4), (3.9, 0.55, 1.1))
    board(r, "MIND YOUR HANDS", 0.16, (0, 1.95, 0.5), edge=False)
    r.box("steel_dark", (5.3, 0.14, 0.6), (0, 2.0, 0.2), bevel=0.01)
    m.merge(r, (-97.6, 0, -87.5))
    b = Flat()
    battery(b)
    for i in range(2):
        m.merge(b, (-91.9, 0, -72 - 2.6 * i), ry(90))
    weld_cart(m, (-97.4, 0, -69.4), -30), weld_cart(m, (-95.8, 0, -69.2), 12), weld_cart(m, (-98.4, 0, -94), 160)
    p.own_mesh("slips_plate_shop", m)
    for i, (x, z, w) in enumerate(((-103, -102, 88), (-103, -107, 94), (-98.5, -104.5, 4))):
        p.put("hx_plates", (x, 0, z), w)
    p.put("hx_plates", (-103, 0.93, -102), 80, scale=0.9)


def furnace(p):
    m = Flat()
    x, z = -94.0, -138.0
    p.put("hx_furnace", (x, 0, z)).put("hx_chimney_rust", (x, 0, z - 10.0)).put("hx_silo_rust", (-104.5, 0, -131)).put("hx_silo_white", (-104.5, 0, -135))
    # a launder carries the melt to the moulds; the pour is on
    m.box("concrete", (1.1, 0.5, 3.4), (x, 0.25, z + 8.9), bevel=0.03, color=0.6, solid=True)
    m.box("glow_hot", (0.5, 0.02, 3.2), (x, 0.505, z + 8.9), bevel=0)
    for s in (-1, 1):
        m.box("concrete", (0.25, 0.24, 3.4), (x + s * 0.42, 0.6, z + 8.9), bevel=0.02, color=0.5)
    for i in range(4):
        c = (x - 2.4 + 1.6 * i, 0, z + 11.6)
        m.box("steel_dark", (1.3, 0.5, 1.8), (c[0], 0.25, c[2]), bevel=0.02)
        m.box(("glow_hot", "glow_hot", "glow_dull", "rust")[i], (1.05, 0.02, 1.55), (c[0], 0.51, c[2]), bevel=0, color=0.8)
    m.collide((6.2, 0.55, 1.8), (x, 0.28, z + 11.6))
    for s in (-1, 1):   # a screen each side keeps people out of the pour
        for zz in (z + 8.0, z + 12.4):
            m.box("yellow", (0.1, 1.2, 0.1), (x + s * 4.2, 0.6, zz), bevel=0, color=YEL)
        m.box("rust", (0.05, 0.9, 4.4), (x + s * 4.2, 0.72, z + 10.2), bevel=0, color=0.9)
        m.collide((0.12, 1.2, 4.5), (x + s * 4.2, 0.6, z + 10.2))
    board(m, "FURNACE 1", 0.6, (x, 3.3, z + 7.2), ink="sign_ink")
    for s in (-1, 1):
        m.box("steel_dark", (0.1, 0.1, 1.0), (x + s * 1.3, 3.3, z + 6.75), bevel=0)
    p.own_mesh("slips_furnace", m)
    p.light((x, 2.2, z + 9.5), "#FF8A3C", 9.0, 15, far=260)
    p.light((x, 14, z), "#FF8A3C", 5.0, 12, far=300)
    p.put("hp_ladle", (-98.5, 0, -121), 90).put("hp_ingots", (-90.5, 0, -119.5)).put("hp_ingots", (-90.4, 0.72, -119.5), 6).put("hp_ingots", (-92.2, 0, -119.4), 2)
    p.put("hx_skip", (-82, 0, -126), 90).put("hx_conveyor", (-71, 0, -138), 90, scale=(1, 1, 0.84))


def cabin(p):
    """The foreman's cabin: a stove, a desk, the drawing of the ship and a window on the yard."""
    m, a = Flat(), (-62.0, -54.0, -72.0, -66.6)
    x0, x1, z0, z1 = a
    top = F + 2.9
    m.slab("concrete", x0, x1, -0.2, F - 0.03, z0, z1, bevel=0, color=0.6)
    m.slab("timber_dark", x0, x1, F - 0.03, F, z0, z1, bevel=0)
    p.collide((x1 - x0, 0.5, z1 - z0), ((x0 + x1) / 2, F - 0.25, (z0 + z1) / 2))
    wall(m, (x0, z1), (x1, z1), F, top, [(1.6, 1.4, 0, 2.3), (5.2, 3.6, 1.0, 2.2)], "yellow", "timber_pale", np.array(YEL))
    wall(m, (x1, z1), (x1, z0), F, top, [], "yellow", "timber_pale", np.array(YEL))
    wall(m, (x1, z0), (x0, z0), F, top, [(2.6, 3.0, 1.0, 2.2)], "yellow", "timber_pale", np.array(YEL))
    wall(m, (x0, z0), (x0, z1), F, top, [], "yellow", "timber_pale", np.array(YEL))
    for x, z in ((x0, z0), (x0, z1), (x1, z0), (x1, z1)):
        m.box("yellow", (0.4, 3.0, 0.4), (x, F + 1.45, z), bevel=0.02, color=OLD, solid=True)
    m.slab("steel_dark", x0 - 0.4, x1 + 0.4, top, top + 0.16, z0 - 0.4, z1 + 0.5, bevel=0.02, solid=True)
    m.slab("timber_pale", x0 + 0.1, x1 - 0.1, top - 0.04, top, z0 + 0.1, z1 - 0.1, bevel=0, color=0.8)
    for i in range(9):
        m.slab("steel_dark", x0 - 0.4 + 0.98 * i, x0 - 0.3 + 0.98 * i, top + 0.16, top + 0.2, z0 - 0.4, z1 + 0.5, bevel=0)
    board(m, "FOREMAN", 0.34, (x0 + 5.2, top - 0.32, z1 + 0.19), ink="sign_ink")
    step(m, 1.8, 0.7, 0.15, (x0 + 1.6, 0, z1 + 0.5))
    # drawing of the ship on the back wall, and the board of who does what
    b = Flat()
    b.box("timber", (2.5, 1.2, 0.03), (0, 0, 0.015), bevel=0.005)
    b.box("paper", (2.3, 1.0, 0.004), (0, 0, 0.033), bevel=0, color="#27465F")
    ink = lambda s, c: b.box("paper", s, c, bevel=0, color="#D5E2EA")
    ink((1.7, 0.012, 0.003), (0.05, 0.12, 0.037)), ink((1.5, 0.012, 0.003), (-0.02, -0.18, 0.037)), ink((0.012, 0.3, 0.003), (-0.8, -0.03, 0.037))
    b.beam("paper", (0.9, 0.12, 0.037), (0.73, -0.18, 0.037), 0.012, 0.003, color="#D5E2EA")
    for i in range(11):
        ink((0.006, 0.29, 0.002), (-0.65 + 0.14 * i, -0.03, 0.037))
    b.text("paper", "HULL 212", 0.1, (-0.8, 0.28, 0.037), depth=0, align="l", color="#D5E2EA"), b.text("paper", "96 M   PLATE 88 OF 140", 0.055, (-0.8, -0.38, 0.037), depth=0, align="l", color="#D5E2EA")
    m.merge(b, (x1 - 0.13, F + 1.65, -69.3), ry(-90))
    room_light(p, m, -60, top - 0.04, -69.3, 2.6, 6, 0.0, 50), room_light(p, m, -56, top - 0.04, -69.3, 2.6, 6, 0.0, 50)
    p.own_mesh("slips_cabin", m)
    p.put("hp_stove", (-61.2, F, -71.2), 45, scale=(1, 0.73, 1)).put("cc_long_table", (-57.0, F, -71.2), 90, scale=(1, 1, 0.5)).put("cc_chair", (-57.0, F, -70.2), 180)
    p.put("pr_locker", (-59.7, F, -71.6)).put("pr_bench", (-56.4, F, -67.1), 180).put("hp_bucket", (-60.3, F, -71.3))
    p.volume("interior_slips_1", "interior", (-58, F + 1.45, -69.3), (7.7, 2.9, 5.1))
    p.probe((-58, F + 1.5, -69.3), (8, 3, 5.4), "#8A7458", 0.5)


# ---------------------------------------------------------------- slip 3: the breakers
R, CX, CY = 6.6, 82.0, 7.2   # the old liner LONG PROMISE: her radius, and where her middle runs


def liner(p):
    """LONG PROMISE, cut between the two words of her name. One can walk through the front half."""
    m, g = Flat(), np.random.default_rng(88)
    at = lambda a, r=R: np.array([r * math.sin(a), -r * math.cos(a), 0])   # a runs from the keel round the east side
    A = np.linspace(0, 2 * math.pi, 25)
    low = 3.0
    hw = lambda y: math.sqrt(R ** 2 - (y - CY) ** 2) - 0.25

    def half(z0, z1, name, tail=False, tilt=I3, shift=(0, 0, 0)):
        h = Flat()
        n = int((z0 - z1) / 3)
        size = lambda z: 1.0 if not tail else 1 - 0.5 * max(0, (z0 - z) / (z0 - z1) - 0.45) ** 1.3 * 1.8
        for i in range(n + 1):
            z = z0 - 3 * i
            for a, b in zip(A, A[1:]):
                h.beam("steel_dark", at(a, R - 0.2) * size(z) + [0, 0, z], at(b, R - 0.2) * size(z) + [0, 0, z], 0.14, 0.3)
        for i in range(n):
            za, zb = z0 - 3 * i, z0 - 3 * i - 3
            for k, (a, b) in enumerate(zip(A, A[1:])):
                mid = (a + b) / 2
                end = (i == 0 or (i == n - 1 and not tail))
                if g.random() < (0.42 if end else 0.05 if k not in (5, 6, 17, 18) else 0.0):
                    continue
                high = -math.cos(mid)
                c, col = ("hull_grey", 0.6) if high < -0.55 else ("sign_green", 0.8) if 0.1 < high < 0.38 else ("hull_white", 0.58 + 0.06 * g.random())
                if g.random() < 0.03:
                    c, col = "rust", 0.9
                e = 0.5 * g.random() if end else 0.0   # ragged at the cut
                zc, zd = (za - e, zb) if i == 0 else (za, zb + e)
                quad(h, c, [at(a) * size(za) + [0, 0, zc], at(b) * size(za) + [0, 0, zc], at(b) * size(zb) + [0, 0, zd], at(a) * size(zb) + [0, 0, zd]], at(mid), 0.1, 0.012, col)
                if 0.1 < high < 0.38:
                    o = at(mid, R + 0.06) * size((za + zb) / 2)
                    h.lathe("glass_dark", [(0.42, 0), (0.42, 0.03), (0, 0.03)], o + [0, 0, (za + zb) / 2], rz(math.degrees(mid) - 180), seg=12)
        for s in (-1, 1):   # the cut burns on
            for _ in range(5):
                a = (1.2 + 1.5 * g.random()) * s
                h.beam("glow_hot", at(a, R - 0.05) + [0, 0, z0 + 0.06], at(a + 0.14, R - 0.05) + [0, 0, z0 + 0.06], 0.07)
        for y, c in ((low, "steel_dark"), (6.2, "timber_dark"), (9.6, "steel_dark")):   # her decks
            w = hw(y)
            h.box(c, (2 * w, 0.18, z0 - z1 - 0.6), (0, y - CY - 0.1, (z0 + z1) / 2), bevel=0, color=0.75)
        for zz in np.arange(z0 - 4.5, z1 + 1, -6):   # cabin walls on the two upper decks
            for y in (6.2, 9.6):
                H = 3.1 if y < 9 else 2.3
                for s in (-1, 1):
                    w = (hw(y + H) if y > 9 else hw(y)) - 1.1
                    h.box("white_panel", (w, H, 0.1), (s * (1.1 + w / 2), y - CY + H / 2, zz), bevel=0, color=0.6)
        for s in (-1, 1):
            for y in (6.2, 9.6):
                h.box("white_panel", (0.1, 2.3, z0 - z1 - 2.5), (s * 1.1, y - CY + 1.15, (z0 + z1) / 2 - 0.9), bevel=0, color=0.5)
            h.box("timber", (1.9, 0.14, 0.9), (s * 3.9, 6.2 - CY + 0.5, z0 - 1.3), bevel=0.02), h.box("linen", (1.8, 0.16, 0.85), (s * 3.9, 6.2 - CY + 0.64, z0 - 1.3), bevel=0.05, color=0.6)   # bunks that somebody slept in
            h.box("red" if s > 0 else "blue_grey", (1.2, 0.05, 0.9), (s * 3.6, 6.2 - CY + 0.74, z0 - 1.3), bevel=0.02, color=0.7)
            h.box("timber_pale", (0.8, 1.9, 0.5), (s * 1.7, 6.2 - CY + 0.95, z0 - 1.5), bevel=0.02, color=0.6)
        for x, y, r, c in ((-3.4, 5.6, 0.2, "steel"), (-2.8, 5.75, 0.1, "red"), (3.3, 5.6, 0.16, "blue_grey"), (2.7, 5.75, 0.08, "gold_foil"), (0, 12.9, 0.35, "steel")):
            e = 1.5 * g.random()
            h.rod(c, (x, y - CY, z0 + 0.3 + e), (x, y - CY, z1 + 1), r, seg=9)
        for i in range(7):   # torn cables in the open end
            x = 9 * (g.random() - 0.5)
            h.tube(("red", "black", "yellow")[i % 3], smooth_path([(x, 9.3 - CY, z0 - 0.3), (x + 0.2, 8.8 - CY, z0 + 0.3), (x - 0.3 * g.random(), 7.4 + g.random() - CY, z0 + 0.35)]), 0.03, seg=5)
        mid = (z0 + z1) / 2
        for s in (-1, 1):
            # she has 24 flat strips; her name sits on the one just under her middle
            n_, up = np.array([s * math.cos(0.131), -math.sin(0.131), 0]), np.array([s * math.sin(0.131), math.cos(0.131), 0])
            h.text("black", name, 1.15, n_ * (R * math.cos(0.131) + 0.065) - up * 0.57 + [0, 0, mid + (1 if name == "LONG" else 6)],
                   np.column_stack([np.cross(up, n_), up, n_]), depth=0, track=0.16)
        m.merge(h, np.array([CX, CY, 0]) + shift, tilt)
        return n

    half(-80.0, -104.0, "LONG")
    half(-118.0, -148.0, "PROMISE", True, rz(7), (0.5, 0.1, 0))
    # solid: what people can get at in the front half, and the whole of the other
    for z in (-92.0,):
        p.collide((2 * hw(low), 0.3, 23.4), (CX, low - 0.15, z))
        p.collide((7.0, 2.1, 24.3), (CX, 1.8, z))
        for s in (-1, 1):
            p.collide((0.5, 6.5, 24), (CX + s * 6.5, 7.2, z)), p.collide((0.5, 4.0, 24), (CX + s * 5.2, 3.2, z), rz(s * -38)), p.collide((0.6, 5, 24), (CX + s * 4.8, 11.9, z), rz(s * 42))
        p.collide((12.4, 0.3, 24), (CX, 6.1, z)), p.collide((6, 0.4, 24), (CX, 13.6, z))
    p.collide((12.4, 9, 19), (CX + 0.5, 7.4, -128)), p.collide((8, 13, 19), (CX + 0.5, 7.4, -128)), p.collide((8, 8, 10), (CX + 0.5, 7.5, -142.5))
    # cradles
    for z in (-83, -92, -101, -121, -130, -139):
        for s in (-1, 1):
            m.box("concrete", (2.2, 0.6, 1.2), (CX + s * 4.2, 0.3, z), bevel=0.04, color=0.65, solid=True)
            m.beam("yellow", (CX + s * 4.6, 0.5, z), (CX + s * 4.25, 2.2, z), 0.4, color=OLD)
            m.beam("yellow", (CX + s * 3.2, 0.5, z), (CX + s * 3.6, 1.75, z), 0.3, color=OLD)
        m.box("timber", (1.4, 0.72 if z > -118 else 0.72, 1.2), (CX, 0.34, z), bevel=0.03, solid=True)
    # lower deck of the front half: an empty hold with seats unbolted and stacked
    for i in range(4):
        m.box("red" if i % 2 else "teal", (0.55, 0.12, 0.55), (CX - 3.4, low + 0.45 + 0.24 * i, -88), ry(5 * i), bevel=0.04, color=0.8)
        m.box("red" if i % 2 else "teal", (0.55, 0.5, 0.1), (CX - 3.4, low + 0.66 + 0.24 * i, -88.3), ry(5 * i), bevel=0.04, color=0.8)
    m.box("steel_dark", (0.5, 0.4, 0.5), (CX - 3.4, low + 0.2, -88), bevel=0.01), m.collide((0.8, 1.7, 0.8), (CX - 3.4, low + 0.85, -88))
    weld_cart(m, (CX + 3.3, low, -98), 200)
    for z in (-84, -92, -100):
        caged_lamp(m, (CX, 6.0, z))
        p.light((CX, 5.4, z), WARM, 3.2, 9, far=120)
    p.light((CX, 8.4, -79.0), WARM, 4.0, 10, far=200)
    p.own_mesh("slips_liner", m)
    for z, yaw in ((-76.1, 0), (-107.9, 180)):   # up at the cut, down at the other end
        p.put("hw_stair_3", (CX, 0, z), yaw)
    for z in (-80.3, -103.7):
        w = hw(low) - 0.3
        for s in (-1, 1):   # the last frame closes the corner behind the rail's end
            p.collide((1.6, 3.6, 0.3), (CX + s * (w + 0.5), low + 1.8, z))
        rail(p, CX - w, CX - 0.95, z, z, low), rail(p, CX + 0.95, CX + w, z, z, low)
    p.put("pr_crate_white", (CX + 3.4, low, -90), 10).put("pr_crate_green", (CX + 3.3, low, -91.5), -4).put("hp_toolbox", (CX - 2.8, low, -96), 60)
    p.volume("slips_liner_job", "job", (CX, low + 1.5, -92), (9, 3, 22))


def tower_crane(p):
    m, h = Flat(), 32.0
    cx, cz = 102.0, -111.0
    lattice(m, 2.4, 0.4, h, "yellow", YEL, 13, 0.24, 0.1)
    m.box("concrete", (6, 1.0, 6), (0, 0.5, 0), bevel=0.1, solid=True)
    m.box("yellow", (3.2, 1.0, 3.2), (0, h + 0.5, 0), color=YEL)
    m.box("yellow", (1.8, 2.2, 2.0), (-1.9, h + 1.6, 1.2), color=YEL)
    m.box("window_warm", (1.5, 1.1, 0.05), (-1.9, h + 1.9, 2.22), bevel=0), m.box("window_warm", (0.05, 1.1, 1.6), (-2.82, h + 1.9, 1.2), bevel=0)
    q = ry(-52)
    jib, back = Flat(), Flat()
    lattice(jib, 1.6, 0, 34, "yellow", YEL, 14, 0.18, 0.08, 1.0)
    lattice(back, 1.6, 0, 11, "yellow", YEL, 5, 0.18, 0.08)
    m.merge(jib, (0, h + 1.4, 0), q @ rx(90)), m.merge(back, (0, h + 1.4, 0), q @ rx(-90))
    m.box("concrete", (2.6, 2.4, 2.2), q @ np.array([0, h + 0.6, -9.7]), q, bevel=0.05)
    top = np.array([0, h + 7.5, 0])
    m.beam("yellow", (0, h + 1, 0), top, 0.4, color=YEL), beacon(m, top + [0, 0.55, 0], 0.26)
    for z in (28, 15, -9.5):
        m.rod("steel_dark", top, q @ np.array([0, h + 2, z]), 0.05, seg=5)
    e = q @ np.array([0, 0, 23.0])
    m.rod("steel_dark", e + [0, 15.4, 0], e + [0, h + 0.8, 0], 0.05, seg=5), m.box("yellow", (0.8, 1.2, 0.8), e + [0, 15, 0], color=YEL)
    for k in range(5):   # the grab, shut on a mouthful of scrap
        a = q @ ry(72 * k)
        m.tube("steel_dark", [e + [0, 14.4, 0]] + [e + [0, y, 0] + a @ np.array([r, 0, 0]) for r, y in ((0.9, 13.8), (1.2, 12.8), (0.7, 11.9), (0.1, 11.5))], 0.14, seg=6)
    m.sphere("rust", 0.85, e + [0, 12.8, 0], seg=8, rings=5)
    m.collide((2.6, 12, 2.6), (0, 6, 0))
    p.own_mesh("slips_tower_crane", Flat().merge(m, (cx, 0, cz)))


def breakers(p):
    m = Flat()
    for x, z, r, n, seed, name in ((102, -88, 4.6, 19, 61, "STEEL"), (101, -128, 4.4, 17, 65, "COPPER"), (59, -111, 4.2, 17, 63, "ODDS")):
        heap = Mesh()
        scrap_heap(heap, 2.9, n, seed)   # big pieces: few parts make a high heap
        m.merge(heap, (x, 0, z), scale=1.5, tint=(1.25, 0.8, 0.6) if name == "COPPER" else 1.0)
        bx, bz = x - 2, z + r + 1.5
        for s in (-1, 1):
            m.box("yellow", (0.1, 2.1, 0.1), (bx + s * 0.7, 1.05, bz - 0.06), bevel=0, color=OLD)
        board(m, name, 0.45, (bx, 1.75, bz), w=2.2, ink="sign_ink"), m.collide((2.2, 2.2, 0.16), (bx, 1.1, bz))
    # frames cut from ships, stood in a row and numbered so that somebody can buy them
    for i in range(6):
        x, c = 54.5 + 2.6 * i, ("rust", "orange_panel", "steel_dark", "yellow", "rust", "white_panel")[i]
        pts = [np.array([x, 3.2 + 2.9 * math.sin(a), -146 + 3.3 * math.cos(a)]) for a in np.linspace(-1.15, 4.29, 11)]
        for a, b in zip(pts, pts[1:]):
            m.beam(c, a, b, 0.5, 0.16, color=0.8)
        m.collide((0.5, 6, 0.6), (x, 3.0, -142.8)), m.collide((0.5, 6, 0.6), (x, 3.0, -149.2)), m.collide((0.4, 0.5, 4), (x, 0.4, -146))
        m.box("timber", (1.0, 0.36, 3.2), (x, 0.17, -146), bevel=0.02)
        board(m, str(i + 1), 0.42, (x, 1.5, -142.45), edge=False, w=0.6)
    for z in (-143.2, -148.8):
        m.box("blue_grey", (14.6, 0.14, 0.14), (61, 2.3, z), bevel=0)
        for x in (53.2, 68.8):
            m.box("blue_grey", (0.16, 2.4, 0.16), (x, 1.2, z), bevel=0, solid=True)
            m.beam("blue_grey", (x, 2.3, z), (x, 0.1, z + 1.2), 0.1)
    # a cockpit sawn off a Drudge, on trestles with its glass still in
    c = Flat()
    for s in (-1, 1):
        quad(c, "yellow", [(s * 1.7, 0, 1.4), (s * 1.7, 0, -1.6), (s * 1.7, 2.6, -1.6), (s * 1.6, 2.6, 0.5)], (s, 0, 0), 0.1, 0, YEL)
        quad(c, "glass_dark", [(s * 1.72, 1.2, 0.8), (s * 1.72, 1.2, -1.0), (s * 1.72, 2.3, -1.0), (s * 1.68, 2.3, 0.45)], (s, 0, 0), 0.08, 0)
        quad(c, "glass_dark", [(s * 0.08, 1.15, 1.72), (s * 1.5, 1.15, 1.2), (s * 1.45, 2.5, 0.62), (s * 0.08, 2.5, 1.02)], (0, 0.3, 1), 0.06, 0)
        quad(c, "yellow", [(0, 0, 1.95), (s * 1.7, 0, 1.4), (s * 1.66, 1.1, 1.24), (0, 1.1, 1.76)], (0, 0, 1), 0.1, 0, YEL)
        c.beam("yellow", (s * 1.64, 1.1, 1.24), (s * 1.58, 2.6, 0.5), 0.12, color=OLD)
        c.box("leather", (0.6, 0.16, 0.6), (s * 0.7, 0.6, -0.6), bevel=0.04), c.box("leather", (0.6, 0.9, 0.14), (s * 0.7, 1.05, -0.9), rx(-8), bevel=0.04), c.box("steel_dark", (0.4, 0.5, 0.4), (s * 0.7, 0.3, -0.6), bevel=0)
    c.beam("yellow", (0, 1.1, 1.76), (0, 2.6, 1.0), 0.12, color=OLD)
    c.box("steel_dark", (3.4, 0.12, 3.0), (0, 0, -0.1), bevel=0), c.box("yellow", (3.3, 0.12, 2.3), (0, 2.6, -0.5), bevel=0.02, color=YEL)
    c.box("steel_dark", (3.0, 0.5, 0.5), (0, 0.9, 1.0), rx(20), bevel=0.02), c.box("screen", (0.7, 0.3, 0.02), (-0.6, 1.16, 0.84), rx(-60), bevel=0)
    for i in range(6):
        x = -1.3 + 0.5 * i
        c.tube(("red", "black", "yellow")[i % 3], [(x, 0.3, -1.4), (x, 0.25, -1.75), (x + 0.1, -0.3 - 0.07 * i, -1.85)], 0.03, seg=5)
    c.box("glow_hot", (0.06, 0.8, 0.05), (1.72, 1.7, -1.6), bevel=0)
    m.merge(c, (71, 0.95, -72), ry(20))
    for s in (-1, 1):
        for d in (-1, 1):
            o = ry(20) @ np.array([s * 1.2, 0, d * 0.9])
            m.box("timber", (0.25, 0.9, 0.25), (71 + o[0], 0.45, -72 + o[2]), ry(20), bevel=0.01)
    m.collide((3.5, 3.7, 3.5), (71, 1.85, -72), ry(20))
    # four steel props for the next hull
    for i, (x, z) in enumerate(((96, -140), (102, -140), (96, -147), (102, -147))):
        for s in (-1, 1):
            m.beam("yellow", (x + s * 1.3, 0.1, z), (x + s * 0.3, 2.5, z), 0.26, color=YEL)
            m.beam("yellow", (x, 0.1, z + s * 1.1), (x, 2.3, z + s * 0.2), 0.2, color=OLD)
        m.box("steel_dark", (3.0, 0.14, 0.5), (x, 0.07, z), bevel=0.01), m.box("steel_dark", (0.5, 0.14, 2.6), (x, 0.08, z), bevel=0.01)
        m.box("yellow", (1.5, 0.3, 1.2), (x, 2.6, z), bevel=0.02, color=YEL), m.box("rubber", (1.3, 0.2, 1.0), (x, 2.85, z), bevel=0.03)
        m.collide((2.4, 2.9, 1.8), (x, 1.45, z))
        m.text("black", f"{i + 1}", 0.24, (x, 2.48, z + 0.601), depth=0.01)
    b = Flat()
    board(b, [("BREAKERS", 0.7), ("ASK BEFORE YOU TAKE", 0.26)], 0.5, (0, 3.0, 0), ink="sign_ink")
    for s in (-1, 1):
        b.box("yellow", (0.16, 3.8, 0.16), (s * 1.8, 1.9, -0.1), bevel=0, color=OLD, solid=True)
    m.merge(b, (90, 0, -63.5))
    p.own_mesh("slips_breakers", m)
    p.put("hx_skip", (68, 0, -104), 90).put("hx_skip", (94, 0, -80), 15).put("hx_skip", (68, 0, -121), 95)
    p.put("hx_plates", (58, 0, -78), 92).put("hx_plates", (58, 0, -84), 86).put("hx_plates", (58, 0.93, -84), 98, scale=0.9)
    p


def add(p):
    ground(p)
    hull(p)
    cradle(p)
    scaffold(p)
    aboard(p)
    crane(p)
    keel(p)
    plate_shop(p)
    furnace(p)
    cabin(p)
    liner(p)
    tower_crane(p)
    breakers(p)
