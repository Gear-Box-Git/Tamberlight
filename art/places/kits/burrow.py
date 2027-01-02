"""Burrow & Daughters kit: homes and docks bored into rock.

What makes it Burrow (style guide section 3, pictures `c_st_burrow` and `bs_burrow`):
  - round shafts with a collar of mismatched white, grey, black and orange segments and small lights;
  - bored rock left bare, with ring marks from the boring head;
  - warm light, timber, quilts and name boards inside. Arches are low. Mind your head.

Pivots
  bw_tunnel_*, bw_shaft_*   run along Z, centred, so rows join end to end. Tunnel floors are at y=0.
                            Shaft pieces are centred on the shaft's own axis.
  bw_node_*, bw_room_*      centred on the floor. Every opening is the same tunnel arch, so any tunnel fits.
  bw_ring, bw_bulkhead      stand in a tunnel arch at z=0.
  bw_mouth_*                collar round a shaft. The rock face is at z=0 and the open side looks to -Z.
  the rest                  props with their front to +Z.
"""
import math

import numpy as np

from ..kit.borrow import crate as cargo_crate
from ..kit.fewer import fewer
from ..kit.mesh import I3, SERIF, Mesh, _rgb, align_y, catenary, rx, ry, rz, smooth_path, text_width
from ..kit.place import Kit
from ..kit.screens import page
from . import props as pp
from . import props_burrow as b
from .props import INK

THRIFT = b.thrift().__enter__()         # from here to the end of the file
KIT = Kit("burrow_kit")
piece = KIT.piece


def lean(name=None, far=0.0, tol=0.0014, bevel=0.0042):
    """Like `piece`, for things that stand about in numbers."""
    def deco(fn):
        with b.thrift(tol, bevel, 0.04):
            return KIT.piece(name, far)(fn)
    return deco


STONE = "concrete"                    # the shared "rock" has the layers of Oru sandstone, wrong for an asteroid
GREY = np.array([0.42, 0.39, 0.40])   # rock outside: neutral, dark
WARM = np.array([0.74, 0.55, 0.42])   # bored rock inside: browner
WASH = ("white", (0.80, 0.74, 0.64))  # whitewash over hewn rock
R_BIG, R_SMALL = 27.0, 13.0           # inside radius of the two shaft sizes
ARCH_W, ARCH_H = 1.6, 2.95            # tunnel: half width at the floor, crown height
SEGMENTS = ("white_panel", "wall_panel", "steel_dark", "white_panel", "wall_panel_dark", "orange_panel", "wall_panel", "black")


# ---------------------------------------------------------------- helpers
def noise3(p, seed=0):
    """Smooth value noise, 0..1, at points (..., 3)."""
    p = np.asarray(p, float) + 1000.0
    i = np.floor(p).astype(np.int64)
    f = p - i
    f = f * f * (3 - 2 * f)
    out = 0.0
    for c in range(8):
        o = np.array([c & 1, c >> 1 & 1, c >> 2 & 1])
        k = i + o
        h = (k[..., 0] * 73856093 ^ k[..., 1] * 19349663 ^ k[..., 2] * 83492791 ^ (seed + 1) * 2654435761) & 0xFFFFFFFF
        h = (h ^ (h >> 13)) * 1274126177 & 0xFFFFFFFF
        h = (h ^ (h >> 16)) & 0xFFFF
        out = out + h / 65535.0 * np.prod(np.where(o, f, 1 - f), axis=-1)
    return out


def fbm(p, octaves=3, seed=0):
    p = np.asarray(p, float)
    s, a, t = 0.0, 1.0, 0.0
    for o in range(octaves):
        s, t, a = s + a * noise3(p * 2.03 ** o, seed + o), t + a, a / 2
    return s / t


def smooth(t):
    return t * t * (3 - 2 * t)


def skin(m, mat, g, toward, tint=1.0, uv=None, run=False):
    """Surface through a grid of points (nu, nv, 3), seen from `toward` (a point, or one for each grid point).
    `run`: it goes on along Z in the next piece, so at both ends it faces straight across and no edge shows in the light."""
    du, dv = np.gradient(g, axis=0), np.gradient(g, axis=1)
    n = np.cross(du, dv)
    if run:
        n[:, [0, -1], 2] = 0
    n /= np.maximum(np.linalg.norm(n, axis=2, keepdims=True), 1e-9)
    n *= np.where(np.sum(n * (np.asarray(toward, float) - g), axis=2, keepdims=True) < 0, -1, 1)
    nu, nv = g.shape[:2]
    if uv is None:
        a = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(g, axis=0), axis=2).mean(1))])
        b = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(g, axis=1), axis=2).mean(0))])
        uv = np.stack(np.meshgrid(a, b, indexing="ij"), 2)
    i, j = np.meshgrid(np.arange(nu - 1), np.arange(nv - 1), indexing="ij")
    k = (i * nv + j).ravel()
    idx = np.vstack([np.column_stack([k, k + 1, k + nv + 1]), np.column_stack([k, k + nv + 1, k + nv])])
    c = np.broadcast_to(np.asarray(tint, float), (nu, nv, 3)).reshape(-1, 3)
    m.add(mat, g, n, uv, idx, np.clip(c, 0, 1))
    return m


def arch(w=ARCH_W, h=ARCH_H, n=3):
    """Tunnel outline from the right foot over the crown to the left foot."""
    r = [(w, 0), (w * 1.08, h * 0.32), (w * 1.0, h * 0.62), (w * 0.62, h * 0.9), (0, h)]
    return smooth_path(r + [(-x, y) for x, y in r[-2::-1]], n)


ARCH = arch()


def outward(pr):
    t = np.gradient(pr, axis=0)
    n = np.column_stack([t[:, 1], -t[:, 0]])
    return n / np.linalg.norm(n, axis=1, keepdims=True)


def line_boxes(m, pr, length, t=0.3, step=3, z=0.0):
    """Solid boxes just outside an outline, running along Z."""
    q = pr[::step] if (len(pr) - 1) % step == 0 else np.vstack([pr[::step], pr[-1]])
    for a, b in zip(q[:-1], q[1:]):
        d = b - a
        L = np.linalg.norm(d)
        ang = math.degrees(math.atan2(d[1], d[0]))
        o = np.array([d[1], -d[0]]) / L
        c = (a + b) / 2 + o * t / 2
        m.collide((L + 0.1, t, length), (c[0], c[1], z), rz(ang))


def wall_boxes(m, x0, x1, y0, y1, holes, z0, z1):
    """Solid boxes for an upright wall with square holes (x0, x1, y0, y1)."""
    xs = sorted({x0, x1, *(min(max(v, x0), x1) for h in holes for v in h[:2])})
    for a, b in zip(xs[:-1], xs[1:]):
        c, y = (a + b) / 2, y0
        for h in sorted((h for h in holes if h[0] < c < h[1]), key=lambda h: h[2]):
            if h[2] > y + 0.01:
                m.collide((b - a, h[2] - y, z1 - z0), (c, (h[2] + y) / 2, (z0 + z1) / 2))
            y = max(y, h[3])
        if y1 > y + 0.01:
            m.collide((b - a, y1 - y, z1 - z0), (c, (y1 + y) / 2, (z0 + z1) / 2))
    return m


ARCH_HOLE = (-ARCH_W * 1.06, ARCH_W * 1.06, 0.0, ARCH_H)


def upright(m, mat, outline, depth, at=(0, 0, 0), rot=I3, holes=(), color=1.0):
    """Extrude an upright XY outline from `at` towards +Z."""
    f = lambda r: np.column_stack([np.asarray(r, float)[:, 0], -np.asarray(r, float)[:, 1]])
    return m.prism(mat, f(outline), depth, at, rot @ rx(90), [f(h) for h in holes], color)


def rock_tint(p, base=WARM, seed=0, floor=None):
    """Mottled rock colour, dirtier near the floor."""
    k = 0.62 + 0.55 * fbm(np.asarray(p) * 0.6, 3, seed + 40)
    if floor is not None:
        k = k * (0.62 + 0.38 * np.clip((np.asarray(p)[..., 1] - floor) / 0.9, 0, 1))
    return np.clip(k[..., None] * base, 0, 1)


def ground(m, w, d, mat="concrete", tint=(0.62, 0.52, 0.42), seed=0, at=(0, 0, 0)):
    """Trodden dust floor, flat enough to walk on, with a solid slab below."""
    nx, nz = max(2, round(w / 0.8)) + 1, max(2, round(d / 0.8)) + 1
    x, z = np.meshgrid(np.linspace(-w / 2, w / 2, nx), np.linspace(-d / 2, d / 2, nz), indexing="ij")
    p = np.stack([x + at[0], np.full_like(x, at[1]), z + at[2]], 2)
    ends = noise3(p * [0.8, 0.8, 0], 9)
    k = 0.75 + 0.45 * (ends + (noise3(p * 0.8, seed + 9) - ends) * smooth(np.clip((d / 2 - np.abs(z)) / 0.9, 0, 1)))      # alike at both ends, where the next one goes on
    skin(m, mat, p, (at[0], at[1] + 9, at[2]), k[..., None] * np.array(tint), p[..., [0, 2]])
    m.collide((w + 0.6, 0.3, d + 0.1), (at[0], at[1] - 0.15, at[2]))


def planks(m, w, d, seed=0, wide=0.32):
    """Board floor along Z, with a solid slab below."""
    rng = np.random.default_rng(seed)
    n = round(w / wide)
    for i in range(n):
        cut = d * rng.uniform(0.3, 0.7)
        for z0, z1 in ((0, cut), (cut, d)):
            x, a, b, e = -w / 2 + w * (i + 0.5) / n, z0 - d / 2 + 0.006, z1 - d / 2 - 0.006, w / n / 2 - 0.006
            u, v = 9 * rng.random(), 0.15 * rng.integers(10) + 0.012  # grain runs along the board, and one board of the texture fills it
            m.add("timber", [(x - e, 0, a), (x + e, 0, a), (x + e, 0, b), (x - e, 0, b)], [(0, 1, 0)] * 4,
                  [(u + a, v), (u + a, v + 0.126), (u + b, v + 0.126), (u + b, v)], [(0, 1, 2), (0, 2, 3)], 0.6 + 0.4 * rng.random())
    m.box("black", (w, 0.02, d), (0, -0.03, 0), skip="-y-x+x-z+z")
    m.collide((w + 0.6, 0.3, d + 0.1), (0, -0.15, 0))


# ---------------------------------------------------------------- tunnels
def tunnel(m, length=4.0, seed=0, lined=False, pr=None):
    pr = ARCH if pr is None else pr
    L, n = length, outward(pr)
    if lined:  # airlock: white panels between steel hoops
        k = round(L / 1.0)
        for i in range(k):
            z = -L / 2 + L * (i + 0.5) / k
            for a, b in zip(pr[:-1:2], pr[2::2]):
                d, c = b - a, (a + b) / 2
                q = rz(math.degrees(math.atan2(d[1], d[0])))
                m.box("white_panel" if (i + int(c[0] * 7)) % 5 else "wall_panel", (np.linalg.norm(d) + 0.01, 0.05, L / k - 0.05),
                      (*(c + np.array([d[1], -d[0]]) / np.linalg.norm(d) * 0.03), z), q, bevel=0.012)
            for s in (-1, 1):
                m.box("lamp_warm", (0.02, 0.06, 0.5), (s * ARCH_W * 1.045, 1.75, z), bevel=0) if i % 2 else None
        g = np.stack([np.column_stack([pr + n * 0.07, np.full(len(pr), z)]) for z in (-L / 2, L / 2)], 1)
        skin(m, "steel_dark", g, (0, 1.2, 0))
        m.box("grating", (2 * ARCH_W, 0.03, L), (0, -0.015, 0), bevel=0)
        m.box("steel_dark", (2 * ARCH_W + 0.4, 0.2, L), (0, -0.16, 0), bevel=0)
        m.collide((2 * ARCH_W + 0.6, 0.3, L + 0.1), (0, -0.15, 0))
    else:
        zs = np.linspace(-L / 2, L / 2, round(L / 0.25) + 1)
        base = np.stack([np.column_stack([pr, np.full(len(pr), z)]) for z in zs], 1)
        fade = np.clip((L / 2 - np.abs(zs)) / 0.45, 0, 1)
        rough = 0.26 * fbm(base * 1.1 + seed * 13.7, 3, seed)
        ridge = 0.05 * (np.arange(len(zs)) % 2)
        d = (rough + ridge) * fade
        d[[0, -1]] *= 0.3
        g = base + np.concatenate([n[:, None] * d[..., None], np.zeros((*d.shape, 1))], 2)
        along = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(pr, axis=0), axis=1))])
        uv = np.stack(np.broadcast_arrays(along[:, None], zs[None] + L / 2), 2)
        own = smooth(np.clip((L / 2 - np.abs(zs)) / 0.9, 0, 1))[None, :, None]        # all pieces have the same colours at their ends
        ends = rock_tint(base * [1, 1, 0], floor=0)
        skin(m, STONE, g, np.stack([base[..., 0] * 0, np.full(d.shape, 1.2), base[..., 2]], 2), ends + (rock_tint(base + [0, 0, seed * 5], seed=seed, floor=0) - ends) * own, uv, run=True)
        ground(m, 2 * ARCH_W + 0.5, L, seed=seed, at=(0, -0.006, 0))  # a hair under any room floor it runs into
        for i in range(round(L / 0.5)):  # duckboards
            z = -L / 2 + 0.25 + 0.5 * i
            m.box("timber_dark", (1.15, 0.03, 0.42), (0, -0.003, z), ry(1.5 * math.sin(i * 5 + seed)), bevel=0, skip="-y",
                  color=0.7 + 0.3 * noise3((i, seed, 3)))
    line_boxes(m, pr, L)
    return m


for _n, _L, _s in (("bw_tunnel_4a", 4, 1), ("bw_tunnel_4b", 4, 2), ("bw_tunnel_4c", 4, 3), ("bw_tunnel_2", 2, 4)):
    tunnel(KIT.add(_n, Mesh()), _L, _s)
tunnel(KIT.add("bw_lock_4", Mesh()), 4, 0, lined=True)


def hoop(m, pr, depth=0.45, thick=0.34, proud=0.07, z=0.0, count=13, seed=0, feet=True):
    """Collar of mismatched segments round an arch: the family mark, indoors."""
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(pr, axis=0), axis=1))])
    q = np.stack([np.interp(np.linspace(0, s[-1], count + 1), s, pr[:, i]) for i in (0, 1)], 1)
    for i, (a, b) in enumerate(zip(q[:-1], q[1:])):
        d = b - a
        L = np.linalg.norm(d)
        o = np.array([d[1], -d[0]]) / L
        c = (a + b) / 2 + o * (thick / 2 - proud)
        mat = SEGMENTS[(i * 3 + seed) % len(SEGMENTS)]
        m.box(mat, (L + 0.02, thick, depth + 0.05 * (i % 2)), (*c, z), rz(math.degrees(math.atan2(d[1], d[0]))), bevel=0.025)


@piece()
def bw_ring(m):
    hoop(m, ARCH)


@piece()
def bw_bulkhead(m):
    """Fills a tunnel arch and leaves a doorway 1.3 x 2.15 m. Pair it with a `door_leaf` in the site."""
    w, h = 0.65, 2.15
    door = [(w, 0.0), (w, h - 0.4), (w - 0.12, h - 0.12), (w - 0.4, h), (0.4 - w, h), (0.12 - w, h - 0.12), (-w, h - 0.4), (-w, 0.0)]
    out = ARCH + outward(ARCH) * 0.12
    ring = np.vstack([out, door[::-1]])  # one outline: over the arch, back over the door
    for z in (-0.21, 0.13):
        upright(m, "wall_panel", ring, 0.08, (0, 0, z))
    hoop(m, ARCH, 0.62, 0.3, 0.08, seed=3)
    q = np.array(door)
    for a, b in zip(q[:-1], q[1:]):
        d, c = b - a, (a + b) / 2
        for z, deep in ((0, 0.5),) if min(a[0], b[0]) > w - 0.01 else ((-0.195, 0.12), (0.195, 0.12)):  # open in the middle where the leaf slides in
            m.box("orange_panel", (np.linalg.norm(d) + 0.05, 0.1, deep), (*(c + np.array([d[1], -d[0]]) / np.linalg.norm(d) * 0.045), z),
                  rz(math.degrees(math.atan2(d[1], d[0]))), bevel=0.02)
    m.slab("steel", -w, w, -0.02, 0.016, -0.25, 0.25, bevel=0)  # a hair over the duckboards
    for s in (-1, 1):
        c = np.array([0.98, 1.2, s * 0.2])
        q = I3 if s > 0 else ry(180)
        at = lambda x, y, z: c + q @ np.array([x, y, z])
        m.box("steel_dark", (0.15, 0.24, 0.05), at(0, 0, 0.022), bevel=0.008)
        m.box("steel_satin", (0.12, 0.2, 0.004), at(0, 0, 0.0505), bevel=0.001)
        for y, col, t in ((0.045, "#4F8A62", "OPEN"), (-0.035, "#9A2F1C", "SHUT")):
            m.lathe("steel_clean", [(0.027, 0), (0.027, 0.005), (0.021, 0.007)], at(0, y, 0.05), q @ rx(90), seg=24)
            m.cyl("plastic", 0.02, 0.013, at(0, y, 0.05), q @ rx(90), seg=24, bevel=0.003, color=col)
            m.text("plastic", t, 0.012, at(0, y - 0.046, 0.0502), q, 0.0006, color=INK)
        m.box("lamp_green", (0.012, 0.012, 0.004), at(0.042, 0.086, 0.051), bevel=0, color=0.4)
        for x in (-0.051, 0.051):
            m.cyl("steel_clean", 0.004, 0.002, at(x, -0.09, 0.05), q @ rx(90), seg=8)
        m.rod("steel_dark", at(0, 0.115, 0.012), at(0, 1.0, 0.012), 0.012, seg=12)  # its cable, in a pipe up to the collar
    wall_boxes(m, -1.9, 1.9, 0, 3.2, [(-w, w, 0, h)], -0.2, 0.2)


def door_leaf(mat="orange_panel", name=""):
    """Leaf for bw_bulkhead. Slides 1.32 m sideways between its two plates."""
    m = Mesh()
    m.holed(mat, -0.68, 0.68, 0.015, 2.18, -0.05, 0.05, (-0.2, 0.2, 1.76, 2.0))
    m.box("glass", (0.42, 0.26, 0.012), (0, 1.88, 0), bevel=0)
    for s in (-1, 1):
        for y in (0.42, 1.28):
            m.box(mat, (0.98, 0.62, 0.02), (0, y, s * 0.055), bevel=0.008, color=0.8)
        m.holed("steel_dark", -0.24, 0.24, 1.72, 2.04, *sorted((s * 0.045, s * 0.065)), (-0.198, 0.198, 1.762, 1.998))
        for x in (-0.22, 0.22):
            for y in (1.74, 1.88, 2.02):
                m.cyl("steel_satin", 0.008, 0.004, (x, y, s * 0.065), rx(90 * s), seg=10)
        m.rod("steel_clean", (0.57, 0.88, s * 0.105), (0.57, 1.32, s * 0.105), 0.014, seg=16, caps=True)
        for y in (0.93, 1.27):
            m.rod("steel_clean", (0.57, y, s * 0.045), (0.57, y, s * 0.105), 0.011, seg=12)
            m.cyl("steel_clean", 0.024, 0.006, (0.57, y, s * 0.05), rx(90 * s), seg=18)
        for x in (-0.44, 0.44):  # bolts of the panels
            for y in (0.17, 0.67, 1.03, 1.53):
                m.cyl("steel_satin", 0.009, 0.004, (x, y, s * 0.065), rx(90 * s), seg=10)
        m.box("rubber", (1.3, 0.05, 0.01), (0, 0.045, s * 0.052), bevel=0.002)
        if name:
            m.box("timber_pale", (0.8, 0.13, 0.02), (0, 1.63, s * 0.06), bevel=0.006)
            m.text("black", name, 0.08, (0, 1.59, s * 0.0695), I3 if s > 0 else ry(180), 0.002, SERIF, track=0.04)
    m.collide((1.36, 2.17, 0.1), (0, 1.09, 0))
    return m


@piece()
def bw_end(m):
    """Working face that closes a tunnel. Rock at z=0 looks to +Z, with an amber seam."""
    a = np.linspace(0, 1, 10)
    c = np.array([0, 1.1])
    out = ARCH + outward(ARCH) * 0.2
    g = np.stack([np.column_stack([c + (out - c) * r, np.zeros(len(out))]) for r in a], 1)
    g[..., 2] = -0.9 * (1 - a[None] ** 2) * (0.35 + fbm(g * 1.6, 3, 5))
    skin(m, STONE, g, (0, 1.2, 5), rock_tint(g, seed=7))
    m.slab(STONE, -1.7, 1.7, 0, 1.15, -1.2, -0.75, bevel=0, color=WARM * 0.7)
    ground(m, 2 * ARCH_W + 0.4, 1.0, seed=6, at=(0, 0, -0.5))
    rng = np.random.default_rng(4)
    pts = g.reshape(-1, 3)
    ok = np.max(np.abs(pts[:, :2] - [0, 1.3]) / [1.35, 1.2], axis=1) < 1
    pts = pts[ok]
    for i in range(24):  # amber, growing in clumps out of a slanting seam
        x = -1.2 + 2.4 * i / 23
        q = pts[np.argmin(np.hypot(pts[:, 0] - x, pts[:, 1] - (1.35 + 0.42 * x + 0.12 * rng.normal())))]
        for k in range(rng.integers(2, 5)):
            d = np.array([rng.normal() * 0.5, 0.1 + rng.normal() * 0.45, 1.0])
            f = 0.55 + 0.7 * rng.random()
            b.crystal(m, q + [0.05 * rng.normal(), 0.05 * rng.normal(), -0.04], 0, 0.042 * f, 0.27 * f, ("#C27A1E", "#D08A2A", "#A8600F")[i % 3], 7 * i + k, tilt=align_y(d))
    for x, y in ((-0.95, 0.75), (-0.5, 2.05), (0.1, 0.95), (0.75, 0.9), (1.0, 2.2), (0.35, 2.3), (-1.0, 1.7)):  # shot holes, bored but not fired
        q = pts[np.argmin(np.hypot(pts[:, 0] - x, pts[:, 1] - y))]
        m.cyl("black", 0.024, 0.012, q - [0, 0, 0.004], rx(90), seg=16)
    for i in range(16):  # what fell in the last round
        k = 0.08 + 0.22 * rng.random()
        b.stone(m, (rng.uniform(-1.3, 1.3), k * 0.25, -0.62 + 0.55 * rng.random()), 40 * i, k * (0.8 + 0.4 * rng.random(3)), i, WARM * (0.6 + 0.3 * rng.random()), STONE, 7)
    m.collide((3.8, 3.2, 0.4), (0, 1.6, -0.35))


# ---------------------------------------------------------------- rooms
def pierced(m, w, h, holes, rot, at, mat, tint, seed, amp=0.16):
    """Hewn wall w x h, face at local z=0 looking to +Z, with tunnel arches at the floor positions in `holes`."""
    edges = [-w / 2, *sorted(x for h0 in holes for x in (h0 - 2, h0 + 2)), w / 2]
    at = np.asarray(at, float)

    def put(g, toward):
        c = rock_tint(g @ rot.T + at, tint, seed, at[1])
        skin(m, mat, g @ rot.T + at, np.asarray(toward) @ rot.T + at, c, g[..., [0, 1]])

    def push(g, edge):
        g[..., 2] -= amp * edge * fbm(g @ rot.T + at + seed * 3.1, 3, seed)

    for i, (a, b) in enumerate(zip(edges[:-1], edges[1:])):
        if b - a < 0.05:
            continue
        c = (a + b) / 2
        if i % 2 == 0:
            u, v = np.linspace(a, b, max(2, round((b - a) / 0.4)) + 1), np.linspace(0, h, round(h / 0.4) + 1)
            U, V = np.meshgrid(u, v, indexing="ij")
            g = np.stack([U, V, np.zeros_like(U)], 2)
            push(g, np.clip(np.minimum(np.minimum(U - a, b - U), np.minimum(V, h - V)) / 0.4, 0, 1))
            put(g, (c, h / 2, 9))
        else:  # rays from the middle of the sill, from the arch out to the edge of a 4 m bay
            th = np.arctan2(ARCH[:, 1], ARCH[:, 0])
            far = np.minimum(2 / np.maximum(np.abs(np.cos(th)), 1e-9), h / np.maximum(np.sin(th), 1e-9))
            o = np.column_stack([np.cos(th), np.sin(th)]) * far[:, None]
            for s in (1, -1):  # keep true corners
                k = np.argmin(np.hypot(o[:, 0] - 2 * s, o[:, 1] - h))
                o[k] = (2 * s, h)
            t = np.linspace(0, 1, 6)
            g = ARCH[:, None] * (1 - t[None, :, None]) + o[:, None] * t[None, :, None]
            g = np.concatenate([g + [c, 0], np.zeros((*g.shape[:2], 1))], 2)
            push(g, np.minimum(t, 1 - t) * 2 * np.clip(g[..., 1] / 0.4, 0, 1))
            put(g, (c, h / 2, 9))
            if w > 4:  # timber posts where the cut changes
                for x in (a, b):
                    m.box("timber_dark", (0.16, h, 0.12), rot @ np.array([x, h / 2, 0.02]) + at, rot, bevel=0.015)
    q = Mesh()
    wall_boxes(q, -w / 2 - 0.3, w / 2 + 0.3, 0, h + 0.3, [(x + ARCH_HOLE[0], x + ARCH_HOLE[1], 0, ARCH_HOLE[3]) for x in holes], -0.3, 0)
    m.merge(q, at, rot)


def room(m, w=8.0, d=8.0, openings="s", h=3.7, dome=1.0, seed=0, wall=WASH, floor="timber", skip="", rings=True):
    """Room with an arch in the middle of each named side: n is -Z, s is +Z, e is +X, w is -X."""
    mat, tint = wall
    for k, yaw, across, off in (("n", 0, w, (0, 0, -d / 2)), ("s", 180, w, (0, 0, d / 2)), ("w", 90, d, (-w / 2, 0, 0)), ("e", -90, d, (w / 2, 0, 0))):
        if k in skip:
            continue
        pierced(m, across, h, [0] if k in openings else [], ry(yaw), off, mat, np.array(tint), seed + yaw)
        if k in openings and rings:
            q = Mesh()
            hoop(q, ARCH, 0.4, 0.34, 0.06, seed=seed + yaw // 90)
            m.merge(q, off, ry(yaw))
    x, z = np.meshgrid(np.linspace(-w / 2, w / 2, round(w / 0.5) + 1), np.linspace(-d / 2, d / 2, round(d / 0.5) + 1), indexing="ij")
    e = np.clip((1 - (2 * x / w) ** 2) * (1 - (2 * z / d) ** 2), 0, 1)
    g = np.stack([x, h + dome * np.sqrt(e) + 0.25 * e * fbm(np.stack([x, x * 0 + seed, z], 2) * 1.2, 3, seed), z], 2)
    skin(m, STONE, g, (0, 1.5, 0), rock_tint(g, seed=seed), g[..., [0, 2]])
    if mat == STONE:       # a machine that bores rock leaves no sharp corners
        r, y = 0.55, np.linspace(0, h + 0.1, round(h / 0.35) + 1)
        a, Y = np.meshgrid(np.linspace(0, math.pi / 2, 7), y, indexing="ij")
        for sx in (-1, 1):
            for sz in (-1, 1):
                ends = np.sin(2 * a)
                R = r + ends * 0.16 * (fbm(np.stack([a * 2 + sx * 5, Y * 1.3, a * 0 + sz * 3], 2), 3, seed) - 0.5)
                g = np.stack([sx * (w / 2 - r + R * np.cos(a) - 0.012), Y, sz * (d / 2 - r + R * np.sin(a) - 0.012)], 2)
                skin(m, STONE, g, (0, h / 2, 0), rock_tint(g, np.array(tint), seed, 0), np.stack([a * r, Y], 2))
    if floor == "timber":
        planks(m, w, d, seed)
    else:
        ground(m, w, d, floor, seed=seed)
    m.collide((w + 0.6, 0.3, d + 0.6), (0, h + 0.25, 0))
    return m


def roof(name, x=0.0, z=0.0):
    """Height of the rock over a point of a room piece, so that lamps can be fixed to it."""
    w, d, h, dome, seed = ROOFS[name]
    e = np.clip((1 - (2 * x / w) ** 2) * (1 - (2 * z / d) ** 2), 0, 1)
    return float(h + dome * np.sqrt(e) + 0.25 * e * fbm(np.array([x, seed, z]) * 1.2, 3, seed))


ROOFS = {"bw_node_3": (8, 8, 3.7, 1.0, 11), "bw_node_4": (8, 8, 3.7, 1.0, 12), "bw_node_rock_4": (8, 8, 3.7, 1.0, 13), "bw_node_rock_3": (8, 8, 3.7, 1.0, 14),
         "bw_room_6": (6, 6, 3.2, 0.7, 15), "bw_room_8": (8, 8, 3.7, 0.9, 16), "bw_room_rock_6": (6, 6, 3.2, 0.7, 17)}
ROCK = (STONE, tuple(WARM))
room(KIT.add("bw_node_3", Mesh()), openings="nse", seed=11)
room(KIT.add("bw_node_4", Mesh()), openings="nsew", seed=12)
room(KIT.add("bw_node_rock_4", Mesh()), openings="nsew", seed=13, wall=ROCK, floor="concrete")
room(KIT.add("bw_node_rock_3", Mesh()), openings="nse", seed=14, wall=ROCK, floor="concrete")
room(KIT.add("bw_room_6", Mesh()), 6, 6, "s", 3.2, 0.7, 15, rings=False)
room(KIT.add("bw_room_8", Mesh()), 8, 8, "s", 3.7, 0.9, 16, rings=False)
room(KIT.add("bw_room_rock_6", Mesh()), 6, 6, "s", 3.2, 0.7, 17, wall=ROCK, floor="concrete", rings=False)

HALL_W, HALL_H, HALL_C = 16.0, 4.2, 8.0   # width, height of the upright walls, crown


def hall_vault(n=24):
    a = np.linspace(0, math.pi, n + 1)
    return np.column_stack([HALL_W / 2 * np.cos(a), HALL_H + (HALL_C - HALL_H) * np.sin(a)])


def hall(m, openings="", seed=0, L=4.0):
    """4 m slice of a great hall, along Z. `openings`: e and w put a tunnel arch in that side."""
    for k, yaw, x in (("w", 90, -HALL_W / 2), ("e", -90, HALL_W / 2)):
        pierced(m, L, HALL_H, [0] if k in openings else [], ry(yaw), (x, 0, 0), WASH[0], np.array(WASH[1]), seed + yaw)
        if k in openings:
            q = Mesh()
            hoop(q, ARCH, 0.4, 0.34, 0.06, seed=seed + yaw // 90)
            m.merge(q, (x, 0, 0), ry(yaw))
    pr = hall_vault()
    n = -outward(pr) if outward(pr)[0, 0] < 0 else outward(pr)
    zs = np.linspace(-L / 2, L / 2, 17)
    base = np.stack([np.column_stack([pr, np.full(len(pr), z)]) for z in zs], 1)
    fade = np.clip((L / 2 - np.abs(zs)) / 0.45, 0, 1)
    d = (0.5 * fbm(base * 0.8 + seed * 9.1, 3, seed) + 0.06 * (np.arange(17) % 2)) * fade
    d[[0, -1]] = 0
    g = base + np.concatenate([n[:, None] * d[..., None], np.zeros((*d.shape, 1))], 2)
    skin(m, STONE, g, np.stack([base[..., 0] * 0, np.full(d.shape, 2.0), base[..., 2]], 2), rock_tint(base + seed, seed=seed))
    planks(m, HALL_W, L, seed)
    line_boxes(m, pr, L, step=2)
    for s in (-1, 1):  # rib at the joint, standing on a timber post
        m.box("timber_dark", (0.26, HALL_H, 0.3), (s * (HALL_W / 2 - 0.1), HALL_H / 2, L / 2), bevel=0.02)
    for a, b in zip(pr[:-1:2], pr[2::2]):
        dd, c = b - a, (a + b) / 2
        m.box("steel_dark", (np.linalg.norm(dd) + 0.03, 0.22, 0.26), (*(c * [0.985, 0.99]), L / 2), rz(math.degrees(math.atan2(dd[1], dd[0]))), bevel=0.015)


hall(KIT.add("bw_hall_a", Mesh()), "", 21)
hall(KIT.add("bw_hall_b", Mesh()), "", 22)
hall(KIT.add("bw_hall_doors", Mesh()), "ew", 23)


def hall_end(m, holes=()):
    """End wall of the hall, face at z=0 looking to +Z. `holes`: (x, floor height) of tunnel arches."""
    v = hall_vault() + [0, 0.35]
    out = np.vstack([[(HALL_W / 2 + 0.3, 0)], v * [1.03, 1], [(-HALL_W / 2 - 0.3, 0)]])
    low = [h for h in holes if h[1] == 0]
    if low:  # arches that reach the floor are part of the outline
        out = np.vstack([out, *[(ARCH + [x, 0])[::-1] for x, _ in sorted(low)]])
    upright(m, WASH[0], out, 0.4, (0, 0, -0.4), holes=[ARCH + [x, y] for x, y in holes if y > 0], color=np.array(WASH[1]) * 0.9)
    for i, (x, y) in enumerate(holes):
        q = Mesh()
        hoop(q, ARCH, 0.5, 0.34, 0.06, seed=5 + i)
        m.merge(q, (x, y, -0.05))
    wall_boxes(m, -HALL_W / 2 - 0.3, HALL_W / 2 + 0.3, 0, HALL_C + 0.6,
               [(x + ARCH_HOLE[0], x + ARCH_HOLE[1], y, y + ARCH_HOLE[3]) for x, y in holes], -0.4, 0)


hall_end(KIT.add("bw_hall_end", Mesh()))
hall_end(KIT.add("bw_hall_end_doors", Mesh()), [(0, 0), (0, 4.0)])


# ---------------------------------------------------------------- shafts
def ring_wall(m, r, length, lined, seed, n=72):
    """Inside of a shaft, axis along Z."""
    L = length
    a = np.linspace(0, 2 * math.pi, n + 1)
    a[-1] = 2 * math.pi
    pr = np.column_stack([np.cos(a), np.sin(a)])
    if lined:
        k = 4
        g = np.stack([np.column_stack([pr * (r + 0.25), np.full(n + 1, z)]) for z in (-L / 2, L / 2)], 1)
        skin(m, "steel_dark", g, (0, 0, 0), 0.75)
        rng = np.random.default_rng(seed)
        for i in range(48):
            for j in range(k):
                q = rz(360 * (i + 0.5) / 48)
                z = -L / 2 + L * (j + 0.5) / k
                u = rng.random()
                if u < 0.12:
                    continue
                m.box("steel_dark" if u < 0.55 else "wall_panel_dark" if u < 0.9 else "wall_panel" if u < 0.97 else "orange_panel",
                      (0.2, 2 * math.pi * r / 48 - 0.1, L / k - 0.1), q @ np.array([r + 0.12, 0, z]), q, bevel=0, skip="+x-z+z", color=0.7 + 0.3 * rng.random())
                if j == 1 and i % 2:
                    m.box("lamp_cool", (0.06, 1.1, 0.22), q @ np.array([r - 0.02, 0, z + 0.7]), q, bevel=0)
    else:
        zs = np.linspace(-L / 2, L / 2, round(L) + 1)
        base = np.stack([np.column_stack([pr * r, np.full(n + 1, z)]) for z in zs], 1)
        fade = np.clip((L / 2 - np.abs(zs)) / 1.0, 0, 1)
        d = (1.7 * fbm(base * 0.22 + seed * 7.3, 3, seed) + 0.25 * (np.arange(len(zs)) % 2)) * fade
        d[-1] = d[0]
        g = base + np.concatenate([pr[:, None] * d[..., None], np.zeros((*d.shape, 1))], 2)
        skin(m, STONE, g, np.stack([base[..., 0] * 0, base[..., 0] * 0, base[..., 2]], 2), rock_tint(base * 0.35 + seed, WARM * 1.25, seed))
    for a0 in range(24):  # steel hoop at the joint
        q = rz(15 * (a0 + 0.5))
        k = math.tan(math.radians(7.5))        # cut at a slant, so that no gap opens between two of them
        upright(m, "steel_dark" if a0 % 5 else "orange_panel", [(r - 0.12, -k * (r - 0.12)), (r + 0.28, -k * (r + 0.28)), (r + 0.28, k * (r + 0.28)), (r - 0.12, k * (r - 0.12))], 0.5, (0, 0, L / 2 - 0.25), q)
    for a0 in range(24):
        q = rz(15 * (a0 + 0.5))
        m.collide((0.6, 2 * math.pi * r / 24 + 0.3, L), q @ np.array([r + 0.35, 0, 0]), q)


ring_wall(KIT.add("bw_shaft_8a", Mesh()), R_BIG, 8, False, 31)
ring_wall(KIT.add("bw_shaft_8b", Mesh()), R_BIG, 8, False, 32)
ring_wall(KIT.add("bw_shaft_lined_8", Mesh()), R_BIG, 8, True, 33)


def mouth(m, r, seed, out=4.5, back=3.0):
    """Collar round a shaft mouth: a heavy ring of mismatched blocks, boxes on its back, lights on its lip."""
    rng = np.random.default_rng(seed)
    n = round(2 * math.pi * r / 4.0)
    w = 2 * math.pi * (r + 1.2) / n
    for i in range(n):
        q = rz(360 * (i + 0.5) / n)
        u = rng.integers(len(SEGMENTS))
        t = 2.0 + 0.5 * rng.random()
        z0 = -out - 0.4 * rng.random()
        m.box(SEGMENTS[u], (t, w - 0.12, back - z0), q @ np.array([r + t / 2 - 0.1, 0, (back + z0) / 2]), q, bevel=0.12, color=0.75 + 0.25 * rng.random())
        m.box("steel_dark", (t - 0.3, w + 0.1, back - z0 - 0.5), q @ np.array([r + t / 2, 0, (back + z0) / 2]), q, bevel=0)
        for k in range(2):  # raised panels and a hatch
            m.box(SEGMENTS[(u + k + 1) % 5], (0.16, w * 0.34, 1.6), q @ np.array([r + t, w * (0.22 - 0.44 * k), -out * 0.45]), q, bevel=0.04)
        if rng.random() < 0.3:
            s = 1.2 + 1.4 * rng.random(3)
            m.box(("orange_panel", "wall_panel_dark", "wall_panel")[rng.integers(3)], s, q @ np.array([r + t + s[0] / 2 - 0.1, 0, -1.2]), q, bevel=0.1)
        if i % 2 == 0:
            m.box("lamp_cool", (0.2, 0.5, 0.12), q @ np.array([r + t * 0.6, 0, z0 - 0.04]), q, bevel=0)
        if i % 6 == 3:
            m.cyl("steel_dark", 0.12, 0.7, q @ np.array([r + t * 0.5, 0, z0]), rx(-90), seg=14)
            m.sphere("lamp_red", 0.28, q @ np.array([r + t * 0.5, 0, z0 - 0.85]), seg=10, rings=6)
        m.collide((t, w + 0.2, back - z0), q @ np.array([r + t / 2 - 0.1, 0, (back + z0) / 2]), q)
    for z, k in ((-out * 0.2, 0.28), (-out * 0.75, 0.2)):  # hoses round the outside
        a = np.linspace(0, 2 * math.pi, 73)
        m.tube("orange_panel" if k > 0.25 else "steel", np.column_stack([np.cos(a) * (r + 2.75), np.sin(a) * (r + 2.75), a * 0 + z]), k, 8, caps=False)


mouth(KIT.add("bw_mouth_54", Mesh()), R_BIG, 41)
mouth(KIT.add("bw_mouth_26", Mesh()), R_SMALL, 42, 3.0, 2.0)


def gantry(length=11.0):
    """Lattice arm with a big work lamp, root at the origin, reaching along +Y."""
    m = Mesh()
    c, n = 0.7, round(length / 1.6)
    for x in (-c, c):
        for z in (-c, c):
            m.box("steel_dark", (0.16, length, 0.16), (x, length / 2, z), bevel=0)
    for i in range(n):
        y0, y1 = length * i / n, length * (i + 1) / n
        for f in range(4):
            r = ry(90 * f)
            m.beam("steel_dark", r @ np.array([-c, y0, c - 0.03]), r @ np.array([c, y1, c - 0.03]), 0.08)
            m.beam("steel_dark", r @ np.array([-c, y1, c]), r @ np.array([c, y1, c]), 0.08)
    m.box("orange_panel", (2.4, 0.5, 2.4), (0, 0.2, 0), bevel=0.06)
    m.cyl("white_panel", 1.0, 1.9, (0, length - 0.2, 0), seg=36, bevel=0.1)
    m.cyl("lamp_warm", 0.8, 0.05, (0, length + 1.69, 0), seg=32)
    m.collide((1.6, length + 1.7, 1.6), (0, length / 2 + 0.85, 0))
    return m


KIT.add("bw_gantry_11", gantry())


@piece()
def bw_shaft_small(m):
    """A whole 26 m shaft, 24 m deep behind z=0, for places seen only from outside."""
    r, n = R_SMALL, 48
    a = np.linspace(0, 2 * math.pi, n + 1)
    pr = np.column_stack([np.cos(a), np.sin(a)])
    steps = [(1.0, 0), (1.0, 6), (0.9, 6.5), (0.9, 13), (0.8, 13.5), (0.8, 21), (0.7, 23.5), (0.35, 24.6), (0.0, 25)]
    g = np.stack([np.column_stack([pr * r * k, np.full(n + 1, z)]) for k, z in steps], 1)
    skin(m, STONE, g, (0, 0, 8), rock_tint(g * 0.35, WARM * 1.25, 8))
    for i in range(24):
        q = rz(15 * i)
        m.box("steel_dark", (0.3, 2.6, 5), q @ np.array([r - 0.05, 0, 2.6]), q, bevel=0, color=0.8)
        if i % 2:
            m.box("lamp_cool", (0.06, 0.9, 0.2), q @ np.array([r - 0.24, 0, 3.2]), q, bevel=0)
    for ang in (35, 155, 260):
        q = rz(ang)
        m.merge(gantry(6.0), q @ np.array([r * 0.95, 0, 9]), q @ rz(90), 0.8, col=False)
    for i in range(7):
        g2 = np.random.default_rng(i)
        s = 1.4 + 1.6 * g2.random(3)
        m.box(("orange_panel", "green", "wall_panel", "white_panel")[i % 4], s, (7 * g2.random() - 3.5, 7 * g2.random() - 3.5, 22.5), rz(90 * g2.random()), bevel=0.05)
    for a0 in range(12):
        q = rz(30 * a0)
        m.collide((1, 7.2, 25), q @ np.array([r + 0.5, 0, 12.5]), q)
    m.collide((26, 26, 1), (0, 0, 25.4))


@piece()
def bw_deck(m):
    """Landing deck, 8 x 4 m: worn plates with a strip of grating."""
    m.box("steel_dark", (8, 0.3, 4), (0, -0.21, 0), skip="-x+x-z+z")
    for i in range(4):
        m.box("wall_panel_dark", (1.975, 0.06, 3.38), (-3 + 2 * i, -0.03, 0.3), bevel=0.01, color=np.array([0.5, 0.47, 0.43]) * (0.8 + 0.12 * (i * 2 % 3)))
    m.box("grating", (7.98, 0.03, 0.56), (0, -0.015, -1.7), bevel=0)
    for x in (-2, 0, 2):
        for z in (-1.1, 1.7):
            m.cyl("steel", 0.05, 0.006, (x + 0.12, 0, z), seg=8)
    m.collide((8, 0.36, 4), (0, -0.18, 0))


# ---------------------------------------------------------------- outside dressing
def duct(m, length=12.0, seed=0):
    """Service duct laid over the rock along Z: short mismatched boxes with orange straps."""
    rng = np.random.default_rng(seed)
    n = round(length / 2)
    for i in range(n):
        z = -length / 2 + 2 * i + 1
        m.box(SEGMENTS[rng.integers(8)], (1.5 + 0.3 * rng.random(), 1.1 + 0.4 * rng.random(), 1.8), (0.15 * rng.normal(), 0.5, z), bevel=0.08)
        m.box("orange_panel", (1.9, 1.5, 0.25), (0, 0.45, z + 1), bevel=0.04)
        if i % 3 == 1:
            m.box("lamp_cool", (0.5, 0.06, 0.2), (0, 1.22, z), bevel=0)


duct(KIT.add("ex_bw_duct_12", Mesh()), 12, 3)


@piece()
def ex_bw_dome(m):
    """White round tank, 5 m across, on a short collar."""
    m.cyl("steel_dark", 2.0, 1.4, seg=48)
    m.sphere("white_panel", 2.5, (0, 2.7, 0), seg=28, rings=14)
    m.lathe("wall_panel", [(2.5, -0.12), (2.58, -0.12), (2.58, 0.12), (2.5, 0.12)], (0, 2.7, 0), seg=28)
    m.box("steel", (0.5, 0.5, 0.4), (0, 5.2, 0), bevel=0.05)
    m.collide((4.4, 5.2, 4.4), (0, 2.6, 0))


@piece()
def ex_bw_mast(m):
    """Thin aerial, 16 m, with a red light."""
    m.cyl("steel_dark", 0.4, 1.0, seg=24)
    m.rod("steel", (0, 1, 0), (0, 16, 0), 0.09, seg=12)
    for y in (6, 9, 12):
        m.box("steel", (2.4 - y / 8, 0.07, 0.07), (0, y, 0), bevel=0)
    m.sphere("lamp_red", 0.3, (0, 16.2, 0), seg=10, rings=6)


@piece()
def ex_bw_hut(m):
    """Surface plant: a cluster of boxes, 6 m across."""
    for mat, s, at in (("orange_panel", (3, 2.2, 2.4), (-1.2, 1.1, 0)), ("wall_panel_dark", (2.3, 3.2, 2.8), (1.6, 1.6, 0.4)),
                       ("white_panel", (1.6, 1.2, 1.6), (-1.6, 2.7, 0.2)), ("steel_dark", (5.6, 0.7, 4), (0, 0.2, 0.2))):
        m.box(mat, s, at, bevel=0.08)
    m.box("window_warm", (0.8, 0.5, 0.05), (1.6, 2.3, 1.82), bevel=0)
    m.cyl("steel", 0.3, 2.4, (1.9, 3.1, 0), seg=20)
    m.collide((5.6, 3.2, 4), (0, 1.6, 0.2))


# ---------------------------------------------------------------- props
@lean(far=90)
def bw_lamp(m):
    """Caged bulb on a drop cord. The origin is the fixing; the bulb is 0.75 m below."""
    m.lathe("steel_dark", [(0, -0.035), (0.03, -0.035), (0.055, -0.02), (0.06, 0.0), (0, 0.004)], seg=20)
    m.rod("rubber", (0, 0, 0), (0, -0.52, 0), 0.006, seg=8)
    m.lathe("plastic", [(0.016, -0.56), (0.022, -0.555), (0.022, -0.51), (0.01, -0.49), (0.006, -0.49)], seg=16, color=INK)
    m.lathe("enamel", [(0.2, -0.672), (0.2, -0.666), (0.13, -0.612), (0.06, -0.562), (0.024, -0.535)], seg=32, color="#1F4A38", crease=60)
    m.lathe("enamel", [(0.024, -0.545), (0.06, -0.57), (0.13, -0.62), (0.196, -0.672), (0.2, -0.672)], seg=32, color="#E4DDD2", crease=60)
    m.lathe("steel_clean", [(0.017, -0.63), (0.017, -0.565)], seg=14, color="#C9A25A")
    m.sphere("lamp_warm", 0.045, (0, -0.70, 0), seg=16, rings=10, color=0.55)
    m.lathe("lamp_warm", [(0.036, -0.675), (0.016, -0.625)], seg=16, color=0.4)
    for i in range(6):
        q = ry(60 * i)
        m.tube("steel_dark", [q @ np.array(p) for p in ((0.095, -0.605, 0), (0.092, -0.70, 0), (0.075, -0.765, 0), (0.04, -0.795, 0), (0, -0.80, 0))], 0.0032, 6, caps=False)
    a = np.linspace(0, 2 * math.pi, 25)
    m.tube("steel_dark", np.column_stack([0.0925 * np.cos(a), 0 * a - 0.70, 0.0925 * np.sin(a)]), 0.0032, 6, caps=False)


@lean(far=90)
def bw_lamp_big(m):
    """Wide shade for a room, hung from the roof. The origin is where the roof is; the bulb is 1.45 m below."""
    m.lathe("steel_dark", [(0, -0.04), (0.05, -0.04), (0.08, -0.02), (0.085, 0.06), (0, 0.06)], seg=24)
    m.rod("rubber", (0, 0, 0), (0, -1.14, 0), 0.008, seg=8)
    m.lathe("plastic", [(0.03, -1.22), (0.036, -1.2), (0.036, -1.15), (0.018, -1.12), (0.008, -1.12)], seg=18, color=INK)
    m.lathe("enamel", [(0.34, -1.42), (0.34, -1.41), (0.29, -1.33), (0.18, -1.25), (0.034, -1.2)], seg=40, color="#1F4A38", crease=60)
    m.lathe("enamel", [(0.034, -1.21), (0.18, -1.26), (0.285, -1.34), (0.334, -1.42), (0.34, -1.42)], seg=40, color="#E4DDD2", crease=60)
    m.sphere("lamp_warm", 0.065, (0, -1.38, 0), seg=18, rings=10, color=0.5)
    m.lathe("steel_clean", [(0.026, -1.33), (0.026, -1.21)], seg=16, color="#C9A25A")


@lean(far=90)
def bw_bulk_lamp(m):
    """Round lamp for a wall, front to +Z: a cast base with three lugs, a ribbed globe and a guard."""
    q = rx(90)
    m.lathe("steel_dark", [(0, 0), (0.14, 0), (0.145, 0.008), (0.138, 0.034), (0.118, 0.05), (0.108, 0.052), (0.1, 0.046)], rot=q, seg=32, crease=45)
    for a in (90, 210, 330):
        t = rz(a)
        m.box("steel_dark", (0.05, 0.036, 0.014), t @ np.array([0.155, 0, 0.007]), t, bevel=0.004)
        m.cyl("steel_satin", 0.009, 0.008, t @ np.array([0.163, 0, 0.014]), q, seg=6)
    m.rod("steel_dark", (0, 0, 0.004), (0, 0, -0.42), 0.022, seg=12)  # conduit to the rock, which is never flat
    m.lathe("lamp_warm", [(0.1, 0.045), (0.099, 0.075), (0.085, 0.108), (0.055, 0.13), (0, 0.137)], rot=q, seg=28, color=0.45, crease=80)
    for a in (0, 90):
        t = rz(a)
        m.tube("steel_dark", [t @ np.array(p) for p in ((-0.125, 0, 0.035), (-0.12, 0, 0.08), (-0.1, 0, 0.12), (-0.055, 0, 0.148), (0, 0, 0.155), (0.055, 0, 0.148), (0.1, 0, 0.12), (0.12, 0, 0.08), (0.125, 0, 0.035))], 0.006, 8)
    a = np.linspace(0, 2 * math.pi, 33)
    m.tube("steel_dark", np.column_stack([0.119 * np.cos(a), 0.119 * np.sin(a), 0 * a + 0.085]), 0.005, 7, caps=False)


CHINA = ("#C9C0AF", "#4B6076", "#B5602F", "#4F7566", "#D8D6D0")


def table(m, L, lay, seed=8):
    """Scrubbed kitchen table L metres long along X, 1 m deep, top at 0.78. `lay` sets things out on it."""
    rng = np.random.default_rng(seed)
    for i in range(5):
        m.box("timber", (L - 0.24, 0.045, 0.194), (0, 0.7575, -0.4 + 0.2 * i), bevel=0.004, color=0.75 + 0.25 * rng.random())
    for s in (-1, 1):  # cleated ends, pegged
        m.box("timber", (0.115, 0.045, 1.0), (s * (L / 2 - 0.06), 0.7575, 0), bevel=0.005, color=0.72)
        for i in range(5):
            m.cyl("timber_dark", 0.007, 0.0012, (s * (L / 2 - 0.06), 0.78, -0.4 + 0.2 * i), seg=8)
    for z in (-0.4, 0.4):
        m.box("timber_dark", (L - 0.5, 0.092, 0.026), (0, 0.69, z), bevel=0.003)
    e = L / 2 - 0.32
    for x in (-e, e):  # trestles
        for s in (-1, 1):
            m.beam("timber_dark", (x, 0.03, s * 0.37), (x, 0.70, s * 0.31), 0.085, bevel=0.006)
        m.box("timber_dark", (0.085, 0.09, 0.74), (x, 0.691, 0), bevel=0)
        m.box("timber_dark", (0.075, 0.07, 0.68), (x, 0.24, 0), bevel=0.005)
        m.box("timber_dark", (0.11, 0.045, 0.86), (x, 0.022, 0), bevel=0.008)
    m.box("timber_dark", (2 * e + 0.16, 0.08, 0.05), (0, 0.24, 0), bevel=0.005)
    for s in (-1, 1):  # wedge that locks the stretcher
        m.box("timber_pale", (0.02, 0.13, 0.024), (s * (e + 0.055), 0.245, 0), rz(4 * s), bevel=0.003)
    lay(m, 0.78, rng)
    m.collide((L, 0.8, 1.0), (0, 0.4, 0))


def runner(m, y, l, w=0.34, c="#8A3A2C", stripe="#C9B295"):
    m.sheet("cloth", lambda u, v: ((u - 0.5) * l, y + 0.0022 + 0.0012 * math.sin(u * 60) * math.sin(v * 9), (v - 0.5) * w), 24, 10,
            color=lambda u, v: _rgb(stripe) if 0.1 < v < 0.2 or 0.8 < v < 0.9 or min(u, 1 - u) < 0.03 else _rgb(c), both=False)
    for s in (-1, 1):
        for i in range(24):
            m.box("cloth", (0.03, 0.002, 0.004), (s * (l / 2 + 0.013), y + 0.0016, (i / 23 - 0.5) * (w - 0.01)), ry(6 * math.sin(i * 5)), bevel=0, color=stripe, skip="-y+x-x+z-z")


def lay_supper(m, y, rng):
    runner(m, y, 3.1)
    n = 0
    for i in range(4):
        for s in (-1, 1):
            x = -1.42 + 0.95 * i + (0.12 if s > 0 else 0)
            if (i, s) in ((1, 1), (3, -1)):
                continue
            b.place_setting(m, (x, y, s * 0.30), 0 if s > 0 else 180, CHINA[rng.integers(5)], CHINA[rng.integers(5)], n % 3 != 2, n)
            n += 1
    b.cookpot(m, (0.12, y + 0.004, 0.0), 25, 0.17, 0.19, "#8E2F22", lid=False, food="#8A4A22")
    m.beam("steel_clean", (0.17, y + 0.12, 0.02), (0.36, y + 0.31, 0.08), 0.012, 0.004, bevel=0.001)
    b.loaf(m, (-0.72, y + 0.004, 0.02), 6)
    b.jug(m, (0.78, y + 0.004, 0.02), 30, "#C9C2B4")
    pp.jar(m, (1.02, y + 0.004, -0.05), 10, "SALT", "#E8E4DA", False, 0.09, 0.034, "#4B6076")


def lay_afternoon(m, y, rng):
    """Between meals: tea, mending and the vegetables for tonight."""
    b.basket(m, (-1.35, y, -0.05), 12, fill="onion", seed=2)
    b.cookpot(m, (-0.8, y, 0.12), 80, 0.14, 0.16, "#4B6076", lid=False, food="#C9B67A")
    m.box("timber_pale", (0.34, 0.02, 0.22), (-0.42, y + 0.01, 0.22), ry(-9), bevel=0.004)
    m.box("steel_clean", (0.13, 0.0016, 0.026), (-0.38, y + 0.022, 0.25), ry(14), bevel=0)
    m.beam("timber_dark", (-0.44, y + 0.028, 0.266), (-0.55, y + 0.028, 0.293), 0.02, 0.014, bevel=0.004)
    for i in range(5):
        m.lathe("skin_fruit", [(0, 0), (0.012, 0.004), (0.017, 0.05), (0.02, 0.11), (0.014, 0.12), (0, 0.121)], (-0.5 + 0.045 * i, y + 0.038 if i < 3 else y + 0.018, 0.12 + 0.012 * (i % 2)), rx(90) @ rz(8 * i - 12), seg=12, color="#C2701F", crease=80)
    pp.kettle(m, (0.3, y + 0.012, -0.08), 160, "#1F4A38")
    m.cyl("timber_pale", 0.12, 0.012, (0.3, y, -0.08), seg=28, bevel=0.003)
    for x, z, c in ((0.62, 0.3, "#C9C2B4"), (0.55, -0.32, "#B9502A"), (1.02, -0.3, "#2F5A5C")):
        pp.mug(m, (x, y, z), 60 * x, c)
    b.folded(m, (1.35, y, 0.12), -14, 0.36, 0.26, 2, ("#4C5A66", "#8A6A4C"))
    b.basket(m, (1.62, y, -0.25), 0, 0.3, 0.24, 0.14, "wool", 5)
    pp.plate(m, (0.86, y, 0.24), 0, "#D8D6D0")
    for i in range(4):
        m.lathe("skin_fruit", [(0, 0), (0.026, 0), (0.028, 0.005), (0.026, 0.01), (0, 0.011)], (0.86 + 0.034 * math.cos(1.9 * i), y + 0.011 + 0.004 * i, 0.24 + 0.034 * math.sin(1.9 * i)), seg=16, color="#C08A4A", crease=60)


def lay_two(m, y, rng):
    runner(m, y, 1.2, 0.32, "#4F7566")
    b.place_setting(m, (-0.42, y, 0.3), 0, "#C9C0AF", "#B5602F", True, 0)
    b.place_setting(m, (0.4, y, -0.3), 180, "#D8D6D0", "#4B6076", False, 1)
    b.cookpot(m, (0.02, y + 0.004, 0.0), 30, 0.12, 0.13, "#4F7566")
    b.jug(m, (0.36, y + 0.004, 0.06), 200, "#8E2F22", 0.17, 0.05)
    pp.jar(m, (-0.32, y + 0.004, -0.02), 20, "SALT", "#E8E4DA", False, 0.09, 0.034, "#4B6076")


with b.thrift(0.0010, 0.0042, 0.04, True):
    table(KIT.add("bw_table_4", Mesh(), 90), 4.0, lay_supper)
    table(KIT.add("bw_table_4b", Mesh(), 90), 4.0, lay_afternoon, 9)
    table(KIT.add("bw_table_2", Mesh(), 90), 2.0, lay_two, 10)


def long_bench(m, L):
    for z in (-0.078, 0.078):
        m.box("timber", (L, 0.045, 0.148), (0, 0.4375, z), bevel=0.006, color=0.85 if z > 0 else 0.76)
    n = 3 if L > 3 else 2
    e = L / 2 - 0.35
    for i in range(n):
        x = -e + 2 * e * i / (n - 1)
        m.prism("timber_dark", [(-0.15, 0), (-0.05, 0), (-0.035, 0.05), (0.035, 0.05), (0.05, 0), (0.15, 0), (0.115, 0.415), (-0.115, 0.415)], 0.05, (x - 0.025, 0, 0), b.SIDE)
        for z in (-0.078, 0.078):
            m.cyl("timber_dark", 0.009, 0.001, (x, 0.46, z), seg=10)
    m.box("timber_dark", (2 * e, 0.075, 0.03), (0, 0.33, 0), bevel=0.003)
    m.collide((L, 0.46, 0.32), (0, 0.23, 0))


long_bench(KIT.add("bw_bench_4", Mesh(), 90), 3.8)
long_bench(KIT.add("bw_bench_2", Mesh(), 90), 1.8)


@lean(far=70)
def bw_chair(m):
    """Ladder-back chair with a tied cushion."""
    for i in range(4):
        m.box("timber", (0.101, 0.028, 0.42), (-0.1545 + 0.103 * i, 0.446, 0), bevel=0.004, color=0.8 + 0.06 * (i * 3 % 4))
    for x in (-0.18, 0.18):
        m.beam("timber_dark", (x * 1.04, 0, 0.19), (x, 0.434, 0.175), 0.042, bevel=0.005)
        m.beam("timber_dark", (x * 1.04, 0, -0.215), (x, 0.46, -0.19), 0.042, 0.036, bevel=0.005)
        m.beam("timber_dark", (x, 0.45, -0.19), (x * 1.03, 0.95, -0.255), 0.04, 0.034, bevel=0.005)
        m.box("timber_dark", (0.022, 0.06, 0.34), (x, 0.40, -0.01), bevel=0.003)
        m.rod("timber_dark", (x * 1.03, 0.17, -0.2), (x * 1.03, 0.17, 0.18), 0.013, seg=10)
    for z, y in ((0.183, 0.24), (-0.203, 0.24)):
        m.rod("timber_dark", (-0.185, y, z), (0.185, y, z), 0.013, seg=10)
    for z in (0.176, -0.19):
        m.box("timber_dark", (0.34, 0.06, 0.022), (0, 0.40, z), bevel=0.003)
    for y, h in ((0.6, 0.065), (0.74, 0.065), (0.885, 0.085)):  # slats, bowed to the back
        z = -0.19 - 0.065 * (y - 0.45) / 0.5
        c = np.linspace(-1, 1, 9)
        o = [(0.18 * k, z - 0.028 * (1 - k * k) + 0.007) for k in c] + [(0.18 * k, z - 0.028 * (1 - k * k) - 0.007) for k in c[::-1]]
        m.prism("timber", o, h, (0, y - h / 2, 0))
    b.mattress(m, (0, 0.46, 0.005), 0, 0.385, 0.38, 0.045, "#6E3B2C")
    for x in (-0.17, 0.17):
        b.tubes(m, "cloth", [(x, 0.482, -0.18), (x * 1.13, 0.48, -0.215), (x * 1.0, 0.46, -0.225), (x * 1.1, 0.41, -0.222)], 0.0035, 5, 4, color="#6E3B2C")
    m.collide((0.44, 0.9, 0.46), (0, 0.45, 0))


def cooker(m, bays, flue_y, seed=0):
    """Range of 1 m ovens with hotplates under one hood. Back at z=0. The flue turns into the wall behind at `flue_y`."""
    W = bays * 1.0
    m.box("black", (W - 0.06, 0.1, 0.8), (0, 0.05, 0.42), bevel=0)
    m.box("enamel", (W, 0.78, 0.86), (0, 0.49, 0.43), bevel=0.01, color="#1B1D1E")
    m.box("steel_satin", (W + 0.05, 0.035, 0.94), (0, 0.9, 0.465), bevel=0.006)
    m.box("steel_satin", (W + 0.05, 0.075, 0.02), (0, 0.95, 0.012), bevel=0.004)
    m.rod("steel_clean", (-W / 2 + 0.04, 0.87, 0.985), (W / 2 - 0.04, 0.87, 0.985), 0.013, seg=14, caps=True)  # towel rail
    for i in range(bays + 1):
        x = -W / 2 + 0.06 + (W - 0.12) * i / bays
        m.box("steel_satin", (0.022, 0.03, 0.07), (x, 0.872, 0.95), bevel=0.004)
    for i in range(bays):
        x = -W / 2 + 0.5 + i
        lit = i % 2 == 1
        m.box("black", (0.9, 0.52, 0.006), (x, 0.42, 0.861), bevel=0)
        m.box("enamel", (0.87, 0.49, 0.04), (x, 0.42, 0.88), bevel=0.008, color="#23282A" if i % 3 else "#6E2A1E")
        m.box("steel_satin", (0.56, 0.23, 0.008), (x, 0.41, 0.901), bevel=0.003)
        m.box("pane_amber" if lit else "glass_dark", (0.5, 0.17, 0.006), (x, 0.41, 0.904), bevel=0, color=0.5 if lit else 1.0)
        if lit:  # racks and tins seen through the glass
            for y in (0.375, 0.44):
                m.box("black", (0.5, 0.004, 0.002), (x, y, 0.9075), bevel=0)
            for k in (-0.13, 0.04, 0.16):
                m.box("black", (0.11, 0.035, 0.002), (x + k, 0.3945, 0.9076), bevel=0)
        for s in (-1, 1):
            m.box("steel_satin", (0.018, 0.03, 0.05), (x + s * 0.3, 0.605, 0.92), bevel=0.003)
            m.rod("steel_satin", (x + s * 0.39 - 0.035, 0.187, 0.89), (x + s * 0.39 + 0.035, 0.187, 0.89), 0.011, seg=10, caps=True)
        m.rod("steel_clean", (x - 0.34, 0.605, 0.948), (x + 0.34, 0.605, 0.948), 0.0125, seg=14, caps=True)
        m.box("steel_satin", (0.94, 0.11, 0.014), (x, 0.765, 0.866), bevel=0.003)  # controls
        for k in range(4):
            c = np.array([x - 0.33 + 0.16 * k, 0.765, 0.873])
            m.lathe("plastic", [(0.026, 0), (0.026, 0.006), (0.021, 0.01), (0.019, 0.028), (0, 0.029)], c, rx(90), seg=20, color=INK, crease=45)
            t = rz(-40 * ((i + k) % 4))
            m.box("paper", (0.003, 0.014, 0.0012), c + t @ np.array([0, 0.01, 0]) + [0, 0, 0.0292], t, bevel=0)
            for a in (0, 3, 6):
                t = rz(135 - 45 * a)
                m.box("plastic", (0.002, 0.007, 0.0006), c + t @ np.array([0, 0.034, 0]), t, bevel=0, color=INK)
        b.gauge(m, (x + 0.36, 0.768, 0.876), 0, 0.034, 0.55 if lit else 0.08, scale=(1, 1, 0.7))
        for z in (0.27, 0.68):  # plates: a ring let into the top, and a lid you can lift
            m.lathe("enamel", [(0.172, 0.917), (0.168, 0.924), (0.16, 0.919)], (x, 0, z), seg=36, color="#3A3D3F")
            m.lathe("enamel", [(0.158, 0.917), (0.156, 0.929), (0.1, 0.929), (0.095, 0.926), (0.09, 0.929), (0, 0.929)], (x, 0, z), seg=36, color="#1B1B1C")
    y = 0.929
    kit = [lambda x: b.cookpot(m, (x, y, 0.27), 20, 0.15, 0.26, "#8E2F22"), lambda x: pp.kettle(m, (x, y, 0.66), 140, "#4B6076", scale=1.25), lambda x: b.cookpot(m, (x, y, 0.28), 70, 0.17, 0.3, 1.0, "steel_satin"),
           lambda x: b.frying_pan(m, (x, y, 0.68), 250), lambda x: b.cookpot(m, (x, y, 0.27), -30, 0.13, 0.15, "#4F7566", lid=False, food="#7A3A1E")]
    for i in range(bays):
        kit[(i + seed) % 5](-W / 2 + 0.5 + i)
    if bays > 3:
        b.cookpot(m, (-1.0, y, 0.68), 60, 0.12, 0.13, "#C9C0AF")
        b.towel(m, (-1.52, 0.87, 0.985), 0, 0.3, 0.42)
    b.towel(m, (W / 2 - 0.55, 0.87, 0.985), 0, 0.28, 0.36, "#D8D6D0", "#4B6076")
    # splashback, and a rail of tools
    m.box("tile_white", (W + 0.2, 1.25, 0.03), (0, 1.56, 0.015), bevel=0.004)
    m.rod("steel_clean", (-W / 2 + 0.15, 1.9, 0.075), (W / 2 - 0.15, 1.9, 0.075), 0.009, seg=12, caps=True)
    for i in range(bays + 1):
        x = -W / 2 + 0.2 + (W - 0.4) * i / bays
        m.cyl("steel_clean", 0.018, 0.006, (x, 1.9, 0.03), rx(90), seg=16)
        m.rod("steel_clean", (x, 1.9, 0.03), (x, 1.9, 0.075), 0.007, seg=10)
    kinds = ("ladle", "slice", "pan", "whisk", "spoon", "skimmer", "pan", "ladle", "spoon")
    n = round(W / 0.42)
    for i in range(n):
        x = -W / 2 + 0.42 + (W - 0.84) * i / (n - 1)
        m.tube("steel_clean", [(x, 1.912, 0.075), (x, 1.905, 0.088), (x, 1.88, 0.09), (x, 1.872, 0.078), (x, 1.88, 0.068)], 0.0025, 6)
        k = kinds[(i + seed) % 9]
        if k == "pan":
            b.thrift(0.0003)(b.frying_pan)(m, (x, 1.885, 0.032), 0, 0.1 + 0.015 * (i % 2), True)      # hangs at eye height
        else:
            b.utensil(m, (x, 1.878, 0.078), 0, k)
    # hood: folded sheet, hollow, with filters and two lamps inside
    X, D = W / 2 + 0.1, 1.08
    a, c = 2.2, 2.42
    t = min(3.3, flue_y - 0.35)
    for z in (0.0, D):
        o = [(-X, a), (X, a), (X, c), (0.42, t), (-0.42, t), (-X, c)]
        if z:
            m.prism("wall_panel_dark", o[::-1], 0.012, (0, 0, z - 0.012), b.FRONT)
    for s in (-1, 1):
        m.box("wall_panel_dark", (0.012, c - a, D), (s * (X - 0.006), (a + c) / 2, D / 2), bevel=0)
        e = np.array([s * (X - 0.42), c - t])
        L = np.linalg.norm(e)
        m.box("wall_panel_dark", (L, 0.012, D), (s * (X + 0.42) / 2, (c + t) / 2 - 0.004, D / 2), rz(math.degrees(math.atan2(-(t - c), X - 0.42)) * s), bevel=0)
    m.box("wall_panel_dark", (0.86, 0.014, D), (0, t, D / 2), bevel=0)
    m.box("orange_panel", (W + 0.26, 0.09, 0.025), (0, a + 0.042, D + 0.008), bevel=0.006)
    for s in (-1, 1):
        m.box("orange_panel", (0.025, 0.09, D), (s * (X + 0.006), a + 0.042, D / 2), bevel=0.006)
    m.box("steel_dark", (W + 0.16, 0.01, D - 0.03), (0, c - 0.03, D / 2), bevel=0)
    for i in range(bays):  # grease filters
        x = -W / 2 + 0.5 + i
        m.box("steel_satin", (0.8, 0.016, 0.46), (x, c - 0.045, 0.4), bevel=0.003)
        for k in range(9):
            m.box("black", (0.72, 0.003, 0.014), (x, c - 0.054, 0.22 + 0.045 * k), bevel=0)
        for s in (-1, 1):
            m.box("steel_clean", (0.06, 0.012, 0.012), (x + s * 0.2, c - 0.06, 0.6), bevel=0.003)
        if i % 2 == (0 if bays > 3 else 1):
            m.box("steel_dark", (0.5, 0.03, 0.14), (x, c - 0.05, 0.82), bevel=0.006)
            m.box("lamp_warm", (0.44, 0.006, 0.09), (x, c - 0.066, 0.82), bevel=0, color=0.35)
    r = 0.24
    z = 0.42
    m.lathe("wall_panel_dark", [(0.42, t), (r + 0.02, t + 0.12), (r, t + 0.14)], (0, 0, z), seg=36)
    c0 = flue_y - 0.36
    path = [(0, t + 0.1, z), (0, c0, z)] + [(0, c0 + 0.36 * math.sin(k), z - 0.36 + 0.36 * math.cos(k)) for k in np.linspace(0.2, math.pi / 2, 8)] + [(0, flue_y, -0.25)]
    m.tube("wall_panel_dark", path, r, 32)
    for y0 in np.arange(t + 0.55, c0 + 0.01, 0.75):
        m.lathe("orange_panel", [(r + 0.002, -0.03), (r + 0.012, -0.03), (r + 0.012, 0.03), (r + 0.002, 0.03)], (0, y0, z), seg=32)
    m.lathe("orange_panel", [(r + 0.09, -0.03), (r + 0.09, 0.03), (r + 0.01, 0.05), (r, 0.05)], (0, flue_y, 0.0), rx(90), seg=32)
    m.collide((W + 0.06, 0.95, 1.0), (0, 0.475, 0.5)).collide((W + 0.2, 1.1, 1.1), (0, 2.75, 0.55))


with b.thrift(0.0027, 0.0062, 0.05, True):
    cooker(KIT.add("bw_range", Mesh(), 90), 5, 5.35)
    cooker(KIT.add("bw_range_3", Mesh(), 90), 3, 3.6, 1)


@lean(far=90)
def bw_sink(m):
    """Washing-up: a stone-topped cupboard 2.4 m wide with a deep basin, a drainer full of plates and a towel. Back at z=0."""
    d, x0 = 0.62, -0.45
    m.box("black", (2.3, 0.1, d - 0.08), (0, 0.05, d / 2 - 0.02), bevel=0)
    m.box("sign_green", (2.36, 0.78, 0.02), (0, 0.49, 0.02), bevel=0)
    for s in (-1, 1):
        m.box("sign_green", (0.025, 0.78, d - 0.03), (s * 1.17, 0.49, d / 2), bevel=0.003, color=0.85)
    m.box("sign_green", (2.34, 0.02, d - 0.04), (0, 0.11, d / 2), bevel=0)
    m.box("black", (2.3, 0.74, 0.01), (0, 0.49, d - 0.045), bevel=0)
    for i in range(4):
        x = -0.87 + 0.58 * i
        if i == 3:  # drawers
            for y, h in ((0.24, 0.24), (0.5, 0.24), (0.745, 0.21)):
                m.box("sign_green", (0.555, h, 0.022), (x, y, d - 0.026), bevel=0.004, color=0.85)
                m.box("steel_clean", (0.13, 0.012, 0.012), (x, y + 0.03, d + 0.012), bevel=0.003, color="#C9A25A")
                for s in (-1, 1):
                    m.box("steel_clean", (0.012, 0.012, 0.03), (x + s * 0.055, y + 0.03, d - 0.002), bevel=0.002, color="#C9A25A")
            continue
        m.box("sign_green", (0.555, 0.72, 0.018), (x, 0.49, d - 0.03), bevel=0.003, color=0.75)
        for s in (-1, 1):
            m.box("sign_green", (0.07, 0.72, 0.01), (x + s * 0.2425, 0.49, d - 0.017), bevel=0.002, color=0.9)
            m.box("sign_green", (0.415, 0.07, 0.01), (x, 0.49 + s * 0.325, d - 0.017), bevel=0.002, color=0.9)
        s = 1 if i % 2 == 0 else -1
        m.lathe("steel_clean", [(0.006, 0), (0.006, 0.014), (0.015, 0.02), (0.015, 0.026), (0, 0.029)], (x + s * 0.235, 0.62, d - 0.012), rx(90), seg=16, color="#C9A25A")
        for y in (0.22, 0.76):
            m.rod("steel_clean", (x - s * 0.28, y - 0.025, d - 0.014), (x - s * 0.28, y + 0.025, d - 0.014), 0.006, seg=8, caps=True, color="#C9A25A")
    # worktop with a real hole in it
    w, dd = 0.62, 0.38
    y0, t = 0.885, 0.04
    zc = 0.33
    for a, e, f, g in ((-1.21, x0 - w / 2, 0, d + 0.02), (x0 + w / 2, 1.21, 0, d + 0.02), (x0 - w / 2, x0 + w / 2, 0, zc - dd / 2), (x0 - w / 2, x0 + w / 2, zc + dd / 2, d + 0.02)):
        m.slab("terrazzo", a, e, y0, y0 + t, f, g, bevel=0, color=0.9)
    top = y0 + t
    m.box("tile_white", (2.42, 0.45, 0.02), (0, top + 0.225, 0.01), bevel=0.003)
    pp.sink(m, (x0, top, zc), 0, w, dd, 0.24)
    pp.tap(m, (x0, top, 0.09), 0, scale=1.15)
    # drainer: rack of plates on edge, mugs upside down
    m.box("steel_satin", (0.72, 0.006, 0.4), (0.32, top + 0.003, 0.33), bevel=0.002)
    for z in (0.18, 0.48):
        for y in (0.03, 0.09):
            m.rod("steel_clean", (0.0, top + y, z), (0.64, top + y, z), 0.003, seg=6, caps=True)
        for x in (0.0, 0.64):
            m.rod("steel_clean", (x, top, z), (x, top + 0.092, z), 0.003, seg=6)
    for x in (0.0, 0.64):
        for y in (0.03, 0.09):
            m.rod("steel_clean", (x, top + y, 0.18), (x, top + y, 0.48), 0.003, seg=6)
    for i in range(6):
        q = Mesh()
        pp.plate(q, (0, 0, 0), 0, CHINA[i % 5], 0.12)
        m.merge(q, (0.08 + 0.055 * i, top + 0.13, 0.33), rz(-78))
    for x, z, c in ((0.5, 0.25, "#B5602F"), (0.52, 0.38, "#4B6076")):
        q = Mesh()
        pp.mug(q, (0, 0, 0), 40, c)
        m.merge(q, (x, top + 0.104, z), rx(180))
    b.crock_stack(m, (0.95, top, 0.3), 0, 6, "#C9C0AF")
    b.bottle(m, (-0.05, top, 0.08), 0, "#A9B8A0", 0.2, 0.034, "SOAP")
    m.lathe("timber_pale", [(0, 0), (0.026, 0), (0.03, 0.02), (0.012, 0.03), (0.01, 0.15), (0.014, 0.17), (0, 0.172)], (0.06, top, 0.09), seg=14)
    m.rod("steel_clean", (-1.13, 0.78, d + 0.03), (-0.62, 0.78, d + 0.03), 0.007, seg=10, caps=True)
    for x in (-1.1, -0.65):
        m.rod("steel_clean", (x, 0.78, d - 0.02), (x, 0.78, d + 0.03), 0.006, seg=8)
    b.towel(m, (-0.88, 0.782, d + 0.03), 0, 0.32, 0.4, "#C9C0AF", "#4F7566", 0.01)
    m.collide((2.42, 0.95, 0.66), (0, 0.475, 0.33))


def hooks(m, W, people, hats, shoes):
    """Coat rail with a hat shelf over it. `people`: (name, jacket colour or None). Back at z=0."""
    n = len(people)
    m.box("timber_dark", (W, 0.24, 0.024), (0, 1.86, 0.012), bevel=0.006)
    m.box("timber", (W, 0.024, 0.3), (0, 2.2, 0.15), bevel=0.006)
    m.box("timber_dark", (W, 0.05, 0.02), (0, 2.163, 0.012), bevel=0.003)
    for i in range(3):
        x = (W / 2 - 0.14) * (i - 1)
        m.box("timber_dark", (0.09, 0.42, 0.2), (x, 1.98, -0.1), bevel=0)  # packing, let into the uneven wall
        m.box("steel_dark", (0.03, 0.26, 0.006), (x, 2.06, 0.027), bevel=0.001)
        m.box("steel_dark", (0.03, 0.006, 0.25), (x, 2.185, 0.15), bevel=0.001)
        b.tubes(m, "steel_dark", [(x, 1.97, 0.03), (x, 2.02, 0.10), (x, 2.10, 0.19), (x, 2.183, 0.24)], 0.007, 7)
        for y in (1.955, 2.1):
            m.cyl("steel_satin", 0.006, 0.003, (x, y, 0.03), rx(90), seg=6)
    for i, (name, dye) in enumerate(people):
        x = (i - (n - 1) / 2) * W / (n + 0.12)
        q = rz(2 * math.sin(i * 3))
        m.box("timber_pale", (0.3, 0.085, 0.01), (x, 1.925, 0.028), q, bevel=0.003)
        m.text("plastic", name, min(0.042, 0.24 / len(name) / 0.5), (x, 1.908, 0.0335), q, 0.0015, color=INK)
        for s in (-1, 1):
            m.cyl("steel_clean", 0.004, 0.002, q @ np.array([s * 0.137, 0, 0]) + [x, 1.925, 0.033], rx(90), seg=8)
        m.box("steel_dark", (0.026, 0.07, 0.006), (x, 1.815, 0.026), bevel=0.002)  # double hook
        b.tubes(m, "steel_dark", [(x, 1.80, 0.028), (x, 1.768, 0.055), (x, 1.772, 0.09), (x, 1.80, 0.098)], 0.0055, 8)
        b.tubes(m, "steel_dark", [(x, 1.835, 0.028), (x, 1.838, 0.07), (x, 1.858, 0.10), (x, 1.878, 0.108)], 0.0055, 8)
        m.sphere("steel_dark", 0.009, (x, 1.803, 0.098), seg=10, rings=6)
        m.sphere("steel_dark", 0.009, (x, 1.88, 0.108), seg=10, rings=6)
        if dye:
            m.merge(b.garment("fm"[i % 2], dye, "jacket", 2), (x, 1.80, 0.125), ry(180 + 6 * math.sin(i * 2)))
            b.tubes(m, "cloth", [(x - 0.03, 1.785, 0.10), (x, 1.80, 0.088), (x + 0.03, 1.785, 0.10)], 0.004, 5, 4, color="#2A2622")
    for x, c, a in hats:
        b.hard_hat(m, (x, 2.212, 0.155), a, c)
    for x, a in shoes:
        q, lid = b.boots(2), Mesh()
        for mat, parts in q.parts.items():  # the model closes the shaft with a pale fan: make it the dark inside instead
            for k, (pos, nrm, uv, col, idx) in enumerate(parts):
                t = pos[idx]
                n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
                up = (t[..., 1].min(1) > 0.2) & (np.abs(n[:, 1]) > 0.6 * np.linalg.norm(n, axis=1))
                lid.add("rubber", pos, np.tile([0.0, 1.0, 0.0], (len(pos), 1)), uv, idx[up], np.full((len(pos), 3), 0.07))
                parts[k] = (pos, nrm, uv, col, idx[~up])
        q.merge(lid)
        m.merge(q, (x, 0.0, 0.19), ry(180 + a))


@lean(far=70)
def bw_hooks(m):
    """Coat hooks by the door, a name over each. One is always kept free."""
    hooks(m, 3.0, (("PHILIPPA", "#B5602F"), ("TILDA", "#4B6076"), ("YOU", None), ("AGNES", "#8A6A4C"), ("BEA", "#4F7566"), ("CLARA", "#B8923A"), ("ANYA", "#6E3B2C")),
          ((-1.26, "#B8923A", 6), (-0.84, "#D8D6D0", -10), (0.42, "#B5602F", 4), (0.86, "#B8923A", -4)), ((-1.2, 3), (0.35, -5), (1.1, 6)))


@lean(far=70)
def bw_hooks_2(m):
    """The short one: four hooks for the crew of a small place."""
    hooks(m, 1.72, (("MAUD", "#4F7566"), ("JOSS", "#8A6A4C"), ("GUEST", None), ("WREN", "#B5602F")), ((-0.6, "#D8D6D0", 8), (0.58, "#B8923A", -8)), ((-0.6, 4), (0.55, -3)))


QUILTS = (("#8A3A2C", "#C9B295", "#4B6076", "#B5602F"), ("#4F7566", "#C9C0AF", "#8A6A4C", "#2F5A5C"), ("#6E3B2C", "#D8D6D0", "#B8923A", "#4C5A66"))


def quilt(m, w, d, at, rot=I3, cols=QUILTS[0], cell=0.2, seed=0):
    return b.quilt(m, w, d, at, rot, cols, cell, seed)


def bunk(m, cols, seed):
    """Two beds in a timber frame, one over the other, back to the wall at z=0. Head at -X. The ladder is at the foot."""
    rng = np.random.default_rng(seed)
    for x in (-1.05, 1.05):
        for z in (0.06, 0.96):
            m.box("timber_dark", (0.085, 2.05, 0.085), (x, 1.025, z), bevel=0.008)
            m.sphere("timber_dark", 0.045, (x, 2.075, z), seg=14, rings=8)
            m.cyl("timber_dark", 0.03, 0.02, (x, 2.04, z), seg=14)
    for y in (0.36, 1.4):
        for z in (0.06, 0.96):
            m.box("timber", (2.02, 0.17, 0.032), (0, y, z), bevel=0.005)
            for x in (-0.975, 0.975):  # bed bolts
                m.cyl("steel_satin", 0.011, 0.005, (x, y, z + 0.016), rx(90), seg=10)
        for i in range(13):
            m.box("timber_pale", (0.075, 0.018, 0.84), (-0.93 + 0.155 * i, y - 0.03, 0.51), bevel=0, skip="+y+z-z")
        for z in (0.09, 0.93):
            m.box("timber", (2.0, 0.03, 0.03), (0, y - 0.054, z), bevel=0)
        for x in (-1.05, 1.05):
            for k in range(3):  # slatted ends
                m.box("timber", (0.024, 0.085, 0.82), (x, y + 0.14 + 0.12 * k, 0.51), bevel=0.004)
        b.mattress(m, (0, y - 0.021, 0.51), 0, 1.98, 0.84, 0.13)
        top = y + 0.121
        b.bed_pillow(m, (-0.72, top - 0.005, 0.5), 90, seed=seed + int(y))
        if y < 1:  # hangs well clear of the side of the bunk: a quilt is drawn in flat steps, which cut across a tight bend
            b.quilt(m, 1.5, 1.06, (0.2, top + 0.006, 0.62), cols=cols, cell=0.2, seed=seed + int(y * 10), drape=b.over_edge(0.36, 0.05, 0.12, 0.0))
        else:  # tucked in behind the guard rail
            b.quilt(m, 1.5, 0.8, (0.2, top + 0.006, 0.51), cols=cols, cell=0.2, seed=seed + int(y * 10))
        m.sheet("linen", lambda u, v: (-0.555 + 0.16 * u, top + 0.022 + 0.012 * math.sin(math.pi * u), 0.11 + 0.81 * v), 4, 1, both=False)  # sheet turned down over the quilt
        b.reading_lamp(m, (-0.72, y + 0.66, 0.055), 0)
        m.box("timber", (2.02, 0.5, 0.018), (0, y + 0.55, 0.03), bevel=0, color=0.75)
        for x in (-0.68, 0, 0.68):
            m.box("black", (0.004, 0.5, 0.002), (x, y + 0.55, 0.0395), bevel=0)
        m.box("timber", (0.5, 0.016, 0.1), (-0.05, y + 0.55, 0.088), bevel=0.003)  # a shelf for a book
        m.box("timber_dark", (0.5, 0.03, 0.008), (-0.05, y + 0.57, 0.134), bevel=0.002)
        for i in range(4):
            w = 0.022 + 0.012 * rng.random()
            h = 0.12 + 0.04 * rng.random()
            b.shelf_book(m, (-0.25 + 0.04 * i, y + 0.558, 0.086), 0, w, h, 0.08, ("#8A3A2C", "#2F5A5C", "#B8923A", "#4C5A66")[(i + seed) % 4])
    pp.mug(m, (0.12, 0.918, 0.09), 60, cols[2], scale=0.85)
    # guard rail on the top bunk, stopping short of the ladder
    for x in (-1.01, 0.52):
        m.box("timber_dark", (0.05, 0.34, 0.032), (x, 1.6, 0.985) if x > 0 else (x, 1.6, 0.96), bevel=0.004)
    m.box("timber", (1.6, 0.085, 0.024), (-0.23, 1.72, 0.975), bevel=0.004)
    # ladder: stiles hooked over the top rail, flat treads
    for x in (0.60, 0.96):
        m.beam("timber_pale", (x, 0.0, 1.13), (x, 1.78, 1.0), 0.03, 0.055, bevel=0.005)
        m.cyl("rubber", 0.02, 0.012, (x, 0, 1.13), seg=12)
        m.box("steel_dark", (0.034, 0.006, 0.06), (x, 1.49, 0.995), bevel=0)
        m.box("steel_dark", (0.034, 0.05, 0.005), (x, 1.468, 0.98), bevel=0)
    for k in range(5):
        y = 0.27 + 0.27 * k
        m.box("timber_pale", (0.35, 0.026, 0.08), (0.78, y, 1.13 - 0.13 * y / 1.78), bevel=0.005)
    m.collide((2.2, 0.62, 1.0), (0, 0.31, 0.5)).collide((2.2, 0.3, 1.0), (0, 1.45, 0.5))


for _i in range(3):
    with b.thrift(0.0021, 0.0052, 0.05, True):  # the most used big thing in the kit
        bunk(KIT.add(f"bw_bunk_{'abc'[_i]}", Mesh(), 60), QUILTS[_i], _i * 7)


@lean(far=60)
def bw_dresser(m):
    """Chest of drawers with a swing mirror and family clutter. Back at z=0."""
    m.box("timber", (1.14, 0.74, 0.44), (0, 0.47, 0.235), bevel=0.004, color=0.85)
    m.box("timber_dark", (1.22, 0.03, 0.5), (0, 0.855, 0.255), bevel=0.008)
    m.box("timber_dark", (1.18, 0.035, 0.47), (0, 0.105, 0.24), bevel=0.006)
    for x in (-0.52, 0.52):
        for z in (0.06, 0.42):
            m.lathe("timber_dark", [(0.018, 0), (0.024, 0.01), (0.036, 0.05), (0.036, 0.075), (0.028, 0.09)], (x, 0, z), seg=18)
    rows = ((0.21, 0.19, 1), (0.42, 0.19, 1), (0.63, 0.18, 1), (0.775, 0.085, 2))
    for y, h, n in rows:
        for i in range(n):
            w = 1.08 / n
            x = (i - (n - 1) / 2) * w
            m.box("black", (w - 0.006, h + 0.008, 0.004), (x, y, 0.4555), bevel=0)
            m.box("timber_pale", (w - 0.018, h, 0.02), (x, y, 0.466), bevel=0.005, color=0.9)
            for s in ((-1, 1) if n == 1 else (0,)):
                m.lathe("steel_clean", [(0.006, 0), (0.006, 0.014), (0.016, 0.02), (0.016, 0.027), (0, 0.03)], (x + s * 0.3, y, 0.475), rx(90), seg=16, color="#C9A25A")
    m.box("cloth", (0.16, 0.03, 0.006), (0.26, 0.525, 0.475), rz(3), bevel=0.002, color="#4F7566")  # a sleeve caught in a drawer
    # mirror between two posts, tipped a little back
    for s in (-1, 1):
        m.box("timber_dark", (0.05, 0.03, 0.16), (0.1 + s * 0.35, 0.885, 0.12), bevel=0.006)
        m.lathe("timber_dark", [(0.018, 0), (0.014, 0.05), (0.02, 0.09), (0.013, 0.14), (0.013, 0.5), (0.02, 0.54), (0, 0.575)], (0.1 + s * 0.35, 0.89, 0.12), seg=16, crease=70)
        m.rod("steel_clean", (0.1 + s * 0.3, 1.24, 0.12), (0.1 + s * 0.372, 1.24, 0.12), 0.008, seg=12, caps=True, color="#C9A25A")
    q = rx(-7)
    c = np.array([0.1, 1.24, 0.12])
    e = lambda x, y, z: c + q @ np.array([x, y, z])
    for s in (-1, 1):
        m.box("timber_dark", (0.05, 0.62, 0.028), e(s * 0.285, 0, 0), q, bevel=0.007)
        m.box("timber_dark", (0.52, 0.05, 0.028), e(0, s * 0.285, 0), q, bevel=0.007)
    m.box("timber_dark", (0.54, 0.54, 0.008), e(0, 0, -0.008), q, bevel=0)

    def seen(u, v):        # a dim room painted in the glass: plaster above, boards below, an arch and the glow of a lamp
        c = np.array([0.30, 0.235, 0.165]) if v > 0.36 else np.array([0.13, 0.095, 0.07]) * (0.7 + v)
        if v > 0.2 and (u - 0.27) ** 2 / 0.03 + max(v - 0.55, 0) ** 2 / 0.05 < 1:
            c = np.array([0.075, 0.06, 0.05])
        c = c + np.array([0.5, 0.36, 0.2]) * math.exp(-((u - 0.74) ** 2 + (v - 0.86) ** 2) / 0.035)
        edge = min(u, v, 1 - u, 1 - v)
        return tuple(c * (0.75 + 0.25 * min(edge / 0.06, 1)) + 0.03 * max(0, 1 - abs(u + v - 1.15) / 0.12))
    m.sheet("mirror", lambda u, v: e(0.262 * (2 * u - 1), 0.262 * (2 * v - 1), 0.003), 26, 26, color=seen, both=False)
    # on the top: a comb and brush, a trinket box, a candle, folded clothes
    y = 0.87
    pp.plant(m, (0.5, y, 0.2), 30, 0.62, 5, 14)
    m.box("timber_pale", (0.15, 0.055, 0.1), (-0.12, y + 0.0275, 0.36), ry(12), bevel=0.004)
    m.box("timber_pale", (0.156, 0.018, 0.106), (-0.12, y + 0.064, 0.36), ry(12), bevel=0.005, color=0.8)
    m.box("steel_clean", (0.014, 0.018, 0.004), (-0.109, y + 0.054, 0.411), ry(12), bevel=0.001, color="#C9A25A")
    b.folded(m, (-0.42, y, 0.27), 4, 0.27, 0.24, 3, ("#4C5A66", "#C9C0AF", "#8A6A4C"))
    m.lathe("timber_dark", [(0, 0), (0.03, 0.002), (0.034, 0.012), (0, 0.018)], (0.15, y, 0.4), ry(20) @ np.diag([2.0, 1, 1]), seg=18)
    m.beam("timber_dark", (0.2, y + 0.009, 0.38), (0.3, y + 0.009, 0.345), 0.016, 0.012, bevel=0.004)
    m.lathe("enamel", [(0, 0), (0.045, 0), (0.05, 0.012), (0.046, 0.013), (0.02, 0.005), (0.016, 0.006), (0.016, 0.022), (0.013, 0.022)], (0.32, y, 0.22), seg=22, color="#4B6076", crease=50)
    m.cyl("plastic", 0.011, 0.075, (0.32, y + 0.008, 0.22), seg=14, color="#E8DFC8", bevel=0.002)
    m.rod("plastic", (0.32, y + 0.083, 0.22), (0.321, y + 0.092, 0.22), 0.001, seg=5, color=INK)
    m.collide((1.2, 0.9, 0.5), (0, 0.45, 0.25))


@piece(far=70)
def bw_rug(m):
    """Rag rug, 2.8 x 1.8 m, lying flat: woven patches, a border and a fringe at each end."""
    cols = QUILTS[0]
    m.box("cloth", (2.8, 0.008, 1.8), (0, 0.006, 0), bevel=0.003, color=_rgb("#6E3B2C") * 0.8)
    nx, nz = 7, 4
    rng = np.random.default_rng(3)
    w, d = 2.6 / nx, 1.6 / nz
    for i in range(nx):
        for j in range(nz):
            c = [_rgb(cols[(i + 2 * j + k) % 4]) * (0.72 + 0.12 * rng.random()) for k in (0, 1, 2)]
            n = 9  # each square is woven in bands, turned a quarter from the next
            for k in range(n):
                t = c[0] if k in (0, 1, 7, 8, 4) else c[1] if k in (2, 6) else c[2]
                s = (w / n, 0.002, d - 0.004) if (i + j) % 2 else (w - 0.004, 0.002, d / n)
                o = np.array([(k + 0.5) / n - 0.5, 0]) * w if (i + j) % 2 else np.array([0, (k + 0.5) / n - 0.5]) * d
                m.box("cloth", s, (-1.3 + w * (i + 0.5) + o[0], 0.011 + 0.0006 * (k % 2), -0.8 + d * (j + 0.5) + o[1]), bevel=0, color=t, skip="-y+x-x+z-z")
    for s in (-1, 1):
        for i in range(60):
            a = 0.012 * math.sin(i * 7.3)
            m.beam("cloth", (s * 1.395, 0.005, -0.88 + 1.76 * i / 59), (s * (1.46 + 0.01 * math.sin(i * 3)), 0.0035, -0.88 + 1.76 * i / 59 + a), 0.008, 0.005, color="#C9B295", skip="+y-y")


# ---- shelves
def frame(m, w, h, boards, d=0.42):
    """Timber shelving, back at z=0: posts, lipped boards on battens, a slatted back."""
    n = max(1, round(w / 1.2))
    for i in range(n + 1):
        x = -w / 2 + 0.03 + (w - 0.06) * i / n
        for z in (0.045, d - 0.02):
            m.box("timber_dark", (0.05, h, 0.04), (x, h / 2, z), bevel=0.004)
        for j in range(boards):
            m.box("timber_dark", (0.024, 0.035, d - 0.08), (x + (0.0 if 0 < i < n else 0.025 * (1 if i == 0 else -1)), 0.08 + (h - 0.12) * j / (boards - 1) - 0.028, d / 2 + 0.01), bevel=0)
    ys = []
    for j in range(boards):
        y = 0.08 + (h - 0.12) * j / (boards - 1)
        m.box("timber", (w, 0.022, d - 0.02), (0, y, d / 2 + 0.01), bevel=0.003, color=0.85 + 0.12 * (j % 2))
        m.box("timber", (w, 0.045, 0.014), (0, y + 0.006, d + 0.007), bevel=0.003, color=0.75)
        ys.append(y + 0.011)
    k = max(3, round(h / 0.24))
    for i in range(k):
        m.box("timber_dark", (w - 0.02, h / k - 0.02, 0.012), (0, h * (i + 0.5) / k, 0.012), bevel=0)
    return ys


def fill_row(m, y, x0, x1, items, z=0.24):
    """Stand things along a board from x0 to x1. Items: (width, draw(at)). Gaps are shared out between them."""
    while sum(w for w, _ in items) > x1 - x0:  # what does not fit stays in the stores
        items = items[:-1]
    free = (x1 - x0) - sum(w for w, _ in items)
    x = x0 + free / (2 * len(items))
    for w, f in items:
        f((x + w / 2, y, z))
        x += w + free / len(items)


def _things(m):
    """Short names for the goods, each (width, draw)."""
    J = lambda t, c, glass=True, h=0.19, r=0.058, g="#A9794E": (2 * r + 0.012, lambda p: b.shelf_jar(m, p, 8 * math.sin(p[0] * 40), t, c, glass, h, r, g))
    T = lambda t, c, h=0.12, r=0.045, k=1: (2 * r + 0.012, lambda p: [b.shelf_tin(m, np.add(p, (0, h * i, 0)), 25 * math.sin(p[0] * 30 + i), c, t if i == k - 1 else "", r, h) for i in range(k)])
    C = lambda t, s, c="#A07A4E", yaw=2: (s[0] + 0.03, lambda p: pp.carton(m, p, yaw * math.sin(p[0] * 20), s, c, t, int(abs(p[0]) * 10)))
    O = lambda t, s, c="#2F5A5C": (s[0] + 0.05, lambda p: pp.tote(m, p, 0, s, c, t))
    S = lambda t, w=0.3, h=0.36, c="#B9A588": (w + 0.03, lambda p: b.sack(m, p, 5 * math.sin(p[0] * 9), w, h, 0.22, t, c, int(abs(p[0]) * 20)))
    A = lambda f, w=0.38, h=0.18: (w + 0.05, lambda p: b.basket(m, p, 0, w, 0.27, h, f, int(abs(p[0]) * 30)))
    L = lambda t, c, h=0.27: (0.09, lambda p: b.bottle(m, p, 10 * math.sin(p[0] * 50), c, h, 0.037, t))
    return J, T, C, O, S, A, L


def goods(m, theme, ys, w):
    J, T, C, O, S, A, L = _things(m)
    halves = [(-w / 2 + 0.065, -0.035), (0.035, w / 2 - 0.065)] if w > 1.6 else [(-w / 2 + 0.065, w / 2 - 0.065)]
    P = lambda r, n=5, c="#C9C0AF": (2 * r + 0.01, lambda p: b.crock_stack(m, p, 0, n, c, r))
    M = lambda c: (0.115, lambda p: pp.mug(m, p, 50 + 30 * math.sin(p[0] * 30), c))
    F = lambda cols, n=3, ww=0.4: (ww + 0.02, lambda p: b.folded(m, p, 0, ww, 0.28, n, cols))
    X = lambda ww, f: (ww, f)
    books = lambda seed, ww: X(ww, lambda p: row_of_books(m, p, ww, seed))
    if theme == "food":
        rows = [
            [S("FLOUR"), S("OATS", 0.28, 0.34, "#A8967A"), S("RICE", 0.27, 0.32, "#C2B08E")], [A("potato", 0.46), S("SALT", 0.24, 0.3, "#C9C0AF"), S("BEANS", 0.24, 0.3)],
            [O("DRY PEAS", (0.44, 0.27, 0.32), "#4F7566"), C("LAMPS", (0.3, 0.24, 0.3))], [T("BEANS", "#B5602F", k=3), T("BEANS", "#B5602F", k=2), T("PLUMS", "#6E3B4C", k=3), T("SOUP", "#9A3B2C", k=2), T("MILK", "#4B6076", 0.09, 0.04, 3), T("PEARS", "#4F7566", k=2)],
            [J("RICE", "#E2DAC4"), J("TEA", "#4A3020"), J("OATS", "#C9A36A"), J("PEAS", "#7F8A3E"), J("SUGAR", "#E8E4DA")], [J("SALT", "#fff", False, 0.2, 0.065, "#4B6076"), J("LARD", "#fff", False, 0.17, 0.06, "#A9794E"), L("OIL", "#3B4A2A"), L("SYRUP", "#5A2E18"), L("CIDER", "#6E4A1E")],
            [P(0.13, 5), P(0.12, 4, "#4B6076"), M("#C9C2B4"), M("#2F5A5C")], [X(0.44, lambda p: b.cookpot(m, p, 0, 0.17, 0.2, "#4F7566")), X(0.36, lambda p: b.cookpot(m, p, 15, 0.13, 0.17, "#B8923A")), M("#C9C0AF")],
            [A("apple", 0.38, 0.17), J("HONEY", "#B8761E", True, 0.16), J("PLUMS", "#5A2436", True, 0.16), J("BEETS", "#7A1E2E", True, 0.16)], [C("TEA", (0.32, 0.2, 0.28)), C("SOAP", (0.26, 0.16, 0.28), "#94703F"), X(0.22, lambda p: b.jug(m, p, 200, "#C9C2B4"))]]
    elif theme == "spares":
        rows = [
            [O("HOSES", (0.52, 0.29, 0.34), "#4C5A66"), X(0.4, lambda p: b.hose_coil(m, p, 30, 0.17, 7))], [O("CABLE", (0.52, 0.29, 0.34), "#B5602F"), O("SEALS", (0.38, 0.27, 0.34), "#2F5A5C")],
            [X(0.5, lambda p: pp.bins(m, p, 0, 4, 2, 3)), T("GREASE", "#B8923A"), T("SEALANT", "#2F5A5C", 0.15), T("PAINT", "#9A3B2C", 0.14, 0.055)], [X(0.5, lambda p: pp.toolbox(m, p, 0, "#9A3B2C")), X(0.42, lambda p: b.hose_coil(m, p, 80, 0.17, 5, "#8A3A2C", 0.013))],
            [C("FILTER B", (0.34, 0.24, 0.3)), C("FILTER B", (0.34, 0.24, 0.3)), X(0.3, lambda p: b.hard_hat(m, p, 10, "#D8D6D0"))], [X(0.28, lambda p: pp.armature(m, p, 0)), T("OIL", "#4C5A66", 0.18, 0.06, 1), T("OIL", "#4C5A66", 0.18, 0.06, 1), T("GLUE", "#4F7566", 0.1, 0.04, 2), X(0.2, lambda p: b.gauge(m, np.add(p, (0, 0.07, 0.0)), 0, 0.065, 0.0, tilt=rx(-20)))],
            [X(0.34, lambda p: valve(m, p)), O("PIPE JOINTS", (0.46, 0.25, 0.32), "#3F4A52"), T("PASTE", "#C9C0AF", 0.09, 0.045, 2)], [C("BULBS", (0.4, 0.26, 0.3), "#94703F"), C("FUSES", (0.3, 0.2, 0.3))],
            [X(0.32, lambda p: b.hard_hat(m, p, -20, "#B8923A")), X(0.32, lambda p: b.hard_hat(m, p, 15, "#B5602F")), X(0.3, lambda p: pp.rag(m, p, 20))], [O("GLOVES", (0.44, 0.24, 0.32), "#B8923A"), C("CLIPS", (0.3, 0.2, 0.28))]]
    elif theme == "home":
        rows = [
            [A("wool", 0.42, 0.2), F(("#4F7566", "#C9C0AF", "#8A3A2C"), 5)], [O("GAMES", (0.5, 0.27, 0.32), "#8A3A2C"), books(1, 0.42)],
            [books(2, 0.7), X(0.24, lambda p: pp.plant(m, p, 40, 0.7, 4, 14))], [X(0.36, lambda p: b.radio(m, p, 0)), books(3, 0.56)],
            [F(QUILTS[1], 4, 0.44), books(4, 0.4)], [books(5, 0.36), X(0.34, lambda p: toy_ship(m, p)), M("#B9502A")],
            [J("BUTTONS", "#B5602F", True, 0.13), J("SHELLS", "#D8CDBB", True, 0.15), books(6, 0.42)], [O("MENDING", (0.44, 0.24, 0.3), "#4C5A66"), F(("#4C5A66", "#8A6A4C"), 3)],
            [X(0.4, lambda p: pp.bowl_of_fruit(m, p, 0)), books(7, 0.45)], [books(8, 0.6), X(0.26, lambda p: pp.plant(m, p, 200, 0.7, 9, 14))]]
    elif theme == "clinic":
        W = "#E4DDD2"
        rows = [
            [O("DRESSINGS", (0.5, 0.28, 0.34), "#D8D6D0"), O("SLINGS", (0.42, 0.28, 0.34), "#4F7566")], [F(("#D8D6D0", "#C9C0AF"), 6, 0.44), F(("#7F9C94", "#D8D6D0"), 5, 0.44)],
            [C("GLOVES", (0.3, 0.13, 0.24), W), C("GLOVES", (0.3, 0.13, 0.24), W), C("MASKS", (0.26, 0.16, 0.22), "#9FB4B0")], [L("SPIRIT", "#5A2E18", 0.24), L("SPIRIT", "#5A2E18", 0.24), L("IODINE", "#3A1A10", 0.18), L("SALINE", "#9FB4B0", 0.24), L("SALINE", "#9FB4B0", 0.24), T("SALVE", W, 0.07, 0.04, 2), T("BALM", "#4F7566", 0.07, 0.04, 2)],
            [T("LINT", W, 0.14, 0.06, 1), T("LINT", W, 0.14, 0.06, 1), T("SWABS", "#4B6076", 0.13, 0.05), J("COTTON", "#EDEAE2", True, 0.17, 0.06), J("PLASTER", "#D9B884", True, 0.17, 0.06)], [X(0.4, lambda p: steel_tray(m, p)), T("PILLS A", W, 0.09, 0.03, 2), T("PILLS B", "#9A3B2C", 0.09, 0.03, 2), T("PILLS C", "#4B6076", 0.09, 0.03, 2), T("PILLS D", "#B8923A", 0.09, 0.03, 1)],
            [C("SPLINTS", (0.46, 0.14, 0.26), "#C9B295"), C("BANDAGE", (0.3, 0.2, 0.28), W)], [X(0.2, lambda p: steel_tray(m, p, 0.17)), L("WASH", "#4F7566", 0.26), L("WASH", "#4F7566", 0.26), T("SALTS", "#C9C0AF", 0.11, 0.045, 2)],
            [O("BLANKETS", (0.5, 0.26, 0.32), "#4B6076"), C("FILTERS", (0.3, 0.22, 0.28), W)], [C("SHEETS", (0.42, 0.22, 0.3), "#C9B295"), X(0.32, lambda p: pp.toolbox(m, p, 0, "#D8D6D0", scale=0.66))]]
    k = 0
    for y in ys:
        for a, e in halves:
            fill_row(m, y, a, e, rows[k % len(rows)])
            k += 1


def row_of_books(m, p, w, seed):
    g = np.random.default_rng(seed)
    titles = ("ROCK AND WATER", "THE LONG SHAFT", "KNOTS", "PUMPS", "BREAD", "SMALL SHIPS", "MAPS OF ORU", "", "SEAMS", "HALE", "STARS", "", "TIMBERING")
    x = -w / 2
    i = 0
    while True:
        t, h, d = 0.022 + 0.024 * g.random(), 0.17 + 0.08 * g.random(), 0.13 + 0.05 * g.random()
        if x + t > w / 2 - 0.02:
            break
        b.shelf_book(m, (p[0] + x + t / 2, p[1], p[2] + 0.06 - d / 2 + 0.03), 0, t, h, d, ("#8A3A2C", "#2F5A5C", "#B8923A", "#4C5A66", "#4F7566", "#6E3B2C", "#C9B295", "#26282A")[g.integers(8)], titles[(i * 5 + seed) % 13] if t > 0.0405 else "")
        x += t + 0.002
        i += 1


def toy_ship(m, p):
    """A child's wooden ship on a stand: round nose, two stub wings, three bells."""
    y = np.asarray(p, float)
    q = Mesh()
    q.lathe("timber_pale", [(0, -0.12), (0.03, -0.12), (0.034, -0.1), (0.036, 0.0), (0.03, 0.06), (0.018, 0.1), (0, 0.118)], rot=rx(-90), seg=22, crease=70)
    q.prism("enamel", [(-0.12, 0.09), (0.12, 0.09), (0.12, 0.06), (0.03, -0.03), (-0.03, -0.03), (-0.12, 0.06)], 0.008, (0, -0.008, 0), color="#8A3A2C")
    for s in (-1, 1):
        q.box("enamel", (0.006, 0.05, 0.05), (s * 0.115, 0.025, 0.075), bevel=0.002, color="#4B6076")
        q.cyl("timber_dark", 0.007, 0.03, (s * 0.016, 0, 0.118), rx(90), seg=12, r2=0.012)
    m.merge(q, y + [0, 0.09, 0], ry(125))
    m.box("timber_dark", (0.09, 0.014, 0.07), y + [0, 0.007, 0], bevel=0.003)
    m.rod("timber_dark", y + [0, 0.01, 0], y + [0, 0.06, 0], 0.006, seg=10)


def valve(m, p):
    """A globe valve waiting for a pipe."""
    p = np.asarray(p, float)
    m.lathe("steel_satin", [(0.03, -0.12), (0.045, -0.12), (0.045, -0.105), (0.024, -0.1), (0.03, -0.05), (0.05, -0.02), (0.05, 0.02), (0.03, 0.05), (0.024, 0.1), (0.045, 0.105), (0.045, 0.12), (0.03, 0.12)],
            p + [0, 0.05, 0], rz(90), seg=24, color="#C9A25A")
    m.cyl("steel_satin", 0.026, 0.07, p + [0, 0.08, 0], seg=6, color="#C9A25A")
    b.handwheel(m, p + [0, 0.215, 0], 20, 0.07)


def steel_tray(m, p, w=0.36):
    """Steel instrument tray with a cloth, forceps and scissors in it."""
    p = np.asarray(p, float)
    m.box("steel_clean", (w, 0.004, 0.22), p + [0, 0.003, 0], bevel=0.001)
    for s in (-1, 1):
        m.box("steel_clean", (w, 0.026, 0.004), p + [0, 0.014, s * 0.11], rx(s * 12), bevel=0.001)
        m.box("steel_clean", (0.004, 0.026, 0.22), p + [s * w / 2, 0.014, 0], rz(-s * 12), bevel=0.001)
    m.box("cloth", (w * 0.85, 0.003, 0.17), p + [0, 0.006, 0], bevel=0, color="#7F9C94")
    for i in range(round(w / 0.06) - 1):
        x = -w * 0.33 + 0.055 * i
        if i % 2:
            m.rod("steel_clean", p + [x, 0.011, -0.07], p + [x + 0.006, 0.011, 0.06], 0.003, seg=8, caps=True)
        else:
            for s in (-1, 1):
                m.beam("steel_clean", p + [x + s * 0.006, 0.010, 0.05], p + [x - s * 0.003, 0.010, -0.07], 0.004, 0.0025)
                a = np.linspace(0, 2 * math.pi, 11)
                m.tube("steel_clean", p + np.column_stack([x + s * 0.012 + 0.009 * np.cos(a), 0 * a + 0.010, 0.06 + 0.012 * np.sin(a)]), 0.002, 5, caps=False)


def shelves(name, theme, w=2.4, h=2.2, boards=5, turn=0):
    """Shelving with goods. `turn` starts the rows at another place, so that neighbours differ."""
    m = KIT.add(name, Mesh(), 32)
    ys = frame(m, w, h, boards)
    with b.thrift(0.0019, 0.006, 0.07, True):
        goods(m, theme, ys[turn % len(ys):] + ys[:turn % len(ys)], w)
    m.collide((w, h, 0.46), (0, h / 2, 0.23))


shelves("bw_shelves", "food")
shelves("bw_shelves_b", "spares")
shelves("bw_shelves_c", "food", turn=2)
shelves("bw_shelves_clinic", "clinic")
shelves("bw_shelves_home", "home")
shelves("bw_shelves_short", "food", 1.8)               # beside an arch, whose blocks need the room
shelves("bw_shelves_low", "home", 1.8, 1.36, 3)     # waist high, against a kitchen wall
shelves("bw_shelves_low_b", "food", 1.8, 1.36, 3, 1)


def counter(m, w):
    """Shop counter with a till and scales. The customer stands on +Z, the keeper behind it with shelves to hand."""
    n = round(w / 0.4)
    m.box("black", (w - 0.1, 0.09, 0.5), (0, 0.045, -0.02), bevel=0)
    m.box("sign_green", (w - 0.02, 0.86, 0.03), (0, 0.52, 0.27), bevel=0, color=0.7)
    for i in range(n + 1):
        x = -w / 2 + 0.03 + (w - 0.06) * i / n
        m.box("sign_green", (0.06, 0.86, 0.02), (x, 0.52, 0.295), bevel=0.004, color=0.85)
        if i < n:
            for k in range(3):  # boards inside each panel
                m.box("sign_green", ((w - 0.06) / n / 3 - 0.024, 0.66, 0.008), (x + (w - 0.06) / n * (k + 0.6) / 3.2 + 0.02, 0.52, 0.288), bevel=0.003, color=0.78 + 0.05 * ((i + k) % 3))
    for y in (0.13, 0.9):
        m.box("sign_green", (w, 0.09, 0.024), (0, y, 0.297), bevel=0.004, color=0.85)
    for s in (-1, 1):
        m.box("sign_green", (0.03, 0.86, 0.56), (s * (w / 2 - 0.015), 0.52, 0.0), bevel=0.004, color=0.8)
    m.box("timber_pale", (w + 0.1, 0.045, 0.72), (0, 0.9725, 0), bevel=0.01)
    m.box("timber", (w - 0.06, 0.022, 0.5), (0, 0.1, 0), bevel=0)
    m.box("timber", (w - 0.06, 0.022, 0.46), (0, 0.52, 0.02), bevel=0)
    J, T, C, O, S, A, L = _things(m)
    g = [C("BAGS", (0.36, 0.2, 0.3)), O("RETURNS", (0.44, 0.26, 0.32), "#B5602F"), C("STRING", (0.3, 0.2, 0.28), "#94703F"), O("LOST", (0.4, 0.25, 0.32), "#4C5A66"), C("PAPER", (0.36, 0.22, 0.3))]
    for y, k in ((0.111, 0), (0.531, 2)):  # seen from behind, so turned round
        x = -w / 2 + 0.3
        i = k
        while x + 0.25 < w / 2 - 0.05:
            q = Mesh()
            j = _things(q)
            it = (j[2]("BAGS", (0.36, 0.2, 0.3)), j[3]("RETURNS", (0.42, 0.25, 0.32), "#B5602F"), j[2]("STRING", (0.3, 0.2, 0.28), "#94703F"), j[3]("LOST", (0.4, 0.25, 0.32), "#4C5A66"))[i % 4]
            it[1]((0, 0, 0))
            m.merge(q, (x, y, 0.02), ry(180))
            x += 0.62
            i += 1
    top = 0.995
    # till: drawer, keys, a screen for the keeper and a small one for the customer
    x = -w * 0.28
    m.box("plastic", (0.42, 0.09, 0.4), (x, top + 0.048, -0.02), bevel=0.006, color="#3A3E41")
    m.box("plastic", (0.38, 0.06, 0.012), (x, top + 0.046, -0.222), bevel=0.004, color="#4A4F53")
    m.cyl("steel_clean", 0.012, 0.006, (x + 0.14, top + 0.046, -0.227), rx(-90), seg=14)
    q = ry(180) @ rx(-14)
    c = np.array([x + 0.08, top + 0.2, 0.05])
    m.box("plastic", (0.06, 0.12, 0.03), (x + 0.08, top + 0.14, 0.075), bevel=0.004, color="#2A2D2F")
    m.box("plastic", (0.28, 0.2, 0.022), c, q, bevel=0.006, color="#2A2D2F")
    page(m, "burrow_stores", (0.25, 0.17), c + q @ np.array([0, 0, 0.0125]), q)
    m.box("plastic", (0.15, 0.05, 0.016), (x + 0.08, top + 0.225, 0.093), rx(-10), bevel=0.004, color="#2A2D2F")
    m.box("screen_page", (0.13, 0.034, 0.002), (x + 0.08, top + 0.226, 0.1015), rx(-10), bevel=0)
    m.text("screen_ink", "OPEN", 0.018, (x + 0.08, top + 0.217, 0.101), rx(-10), 0.0018)
    for i in range(4):
        for k in range(4):
            m.box("plastic", (0.026, 0.01, 0.022), (x - 0.155 + 0.033 * i, top + 0.097, -0.17 + 0.03 * k), bevel=0.003, color="#B5602F" if (i, k) == (0, 0) else "#C9C0AF")
    # scales with a pan and a dial
    x = w * 0.2
    m.box("enamel", (0.3, 0.05, 0.26), (x, top + 0.03, 0.0), bevel=0.01, color="#8E2F22")
    for sx in (-0.12, 0.12):
        for sz in (-0.1, 0.1):
            m.cyl("rubber", 0.014, 0.008, (x + sx, top - 0.001, sz), seg=12)
    m.cyl("steel_clean", 0.025, 0.05, (x, top + 0.05, 0.0), seg=18)
    m.lathe("steel_clean", [(0, 0), (0.09, 0), (0.15, 0.025), (0.155, 0.027), (0.15, 0.03), (0.088, 0.005), (0, 0.005)], (x, top + 0.098, 0.0), seg=36, crease=50)
    m.box("enamel", (0.05, 0.05, 0.045), (x, top + 0.075, -0.105), bevel=0.006, color="#8E2F22")
    m.lathe("enamel", [(0, -0.02), (0.075, -0.02), (0.085, -0.01), (0.085, 0.012), (0.078, 0.014), (0.076, 0.004)], (x, top + 0.17, -0.125), rx(-90), seg=32, color="#8E2F22", crease=45)
    m.cyl("enamel", 0.077, 0.003, (x, top + 0.17, -0.128), rx(-90), seg=32, color="#E4DDD2")
    for i in range(12):
        t = rz(30 * i)
        m.box("plastic", (0.003, 0.013, 0.0008), t @ np.array([0, 0.064, 0]) + [x, top + 0.17, -0.1315], t, bevel=0, color=INK)
    m.box("plastic", (0.004, 0.058, 0.001), rz(20) @ np.array([0, 0.022, 0]) + [x, top + 0.17, -0.1325], rz(20), bevel=0, color="#9A3B2C")
    for i in range(5):
        m.sphere("skin_fruit", 0.03, (x - 0.05 + 0.045 * (i % 3), top + 0.13 + 0.03 * (i // 3), -0.02 + 0.045 * (i // 3) + 0.02 * (i % 2)), seg=12, rings=7, squash=0.8, color=("#A98558", "#94714A")[i % 2])
    pp.jar(m, (w / 2 - 0.2, top, 0.12), 15, "TOFFEE", "#B5702A", True, 0.2, 0.07)
    m.lathe("steel_clean", [(0, 0), (0.035, 0), (0.037, 0.006), (0.034, 0.008), (0.03, 0.024), (0.014, 0.036), (0, 0.038)], (0.02, top, 0.2), seg=24, color="#C9A25A", crease=50)
    m.cyl("steel_clean", 0.005, 0.014, (0.02, top + 0.036, 0.2), seg=12)
    pp.clipboard(m, (-0.12, top, -0.08), 190, "bur_tab")
    m.collide((w + 0.1, 1.0, 0.72), (0, 0.5, 0))


counter(KIT.add("bw_counter", Mesh(), 70), 3.2)
counter(KIT.add("bw_counter_2", Mesh(), 70), 2.6)


# ---- workings
RAIL = [(-0.045, 0), (0.045, 0), (0.045, 0.008), (0.008, 0.014), (0.007, 0.048), (0.024, 0.055), (0.024, 0.07), (0.018, 0.075), (-0.018, 0.075), (-0.024, 0.07), (-0.024, 0.055), (-0.007, 0.048), (-0.008, 0.014), (-0.045, 0.008)]


@piece(far=100)
def bw_rail_4(m):
    """Narrow track along Z, low enough to step over: flat-bottomed rail spiked to sleepers."""
    for x in (-0.36, 0.36):
        m.prism("rust", [(x + a, y) for a, y in RAIL], 4.0, (0, 0.042, -2.0), b.FRONT)
        m.box("steel_satin", (0.032, 0.002, 4), (x, 0.1172, 0), bevel=0)
        for s in (-1, 1):  # fishplates where two lengths meet
            m.box("rust", (0.01, 0.034, 0.3), (x + s * 0.013, 0.073, 1.85), bevel=0.002)
            for k in (-0.09, 0.0, 0.09):
                m.rod("rust", (x + s * 0.018, 0.073, 1.85 + k), (x + s * 0.03, 0.073, 1.85 + k), 0.01, seg=6, caps=True)
    for i in range(6):
        z = -1.67 + 0.667 * i
        m.box("timber_dark", (1.1, 0.05, 0.17), (0, 0.022, z), ry(1.5 * math.sin(i * 4)), bevel=0.008, color=0.6 + 0.12 * (i * 3 % 4))
        for x in (-0.36, 0.36):
            for s in (-1, 1):
                m.box("rust", (0.03, 0.012, 0.02), (x + s * 0.045, 0.055, z + s * 0.03), bevel=0.002)


@lean(far=100)
def bw_cart(m):
    """Ore cart for bw_rail_4, full of rock: a riveted tub on flanged wheels, with couplings and a hand brake."""
    out = [(-0.55, 1.15), (-0.55, 0.75), (-0.35, 0.44), (0.35, 0.44), (0.55, 0.75), (0.55, 1.15)]
    inn = [(0.532, 1.15), (0.532, 0.758), (0.342, 0.462), (-0.342, 0.462), (-0.532, 0.758), (-0.532, 1.15)]
    m.prism("yellow", out + inn, 1.58, (0, 0, -0.79), b.FRONT, color=(0.8, 0.95, 0.8))
    for z in (-0.802, 0.784):
        m.prism("yellow", out, 0.018, (0, 0, z), b.FRONT, color=(0.75, 0.9, 0.75))
    for s in (-1, 1):
        m.box("rust", (0.05, 0.07, 1.68), (s * 0.565, 1.13, 0), bevel=0.006)
        m.box("rust", (1.18, 0.07, 0.05), (0, 1.13, s * 0.815), bevel=0.006)
    for z in (-0.55, 0.0, 0.55):  # ribs round the tub
        for (x0, y0), (x1, y1) in zip(out[:-1], out[1:]):
            if y0 == y1:
                continue
            m.beam("rust", (x0 * 1.02, y0, z), (x1 * 1.02, y1, z), 0.024, 0.06, bevel=0.003)
        for s in (-1, 1):
            for y in (0.8, 0.92, 1.04):
                m.sphere("rust", 0.011, (s * 0.574, y, z), seg=8, rings=4)
    for s in (-1, 1):
        for k in range(9):
            m.sphere("rust", 0.009, (-0.48 + 0.12 * k, 0.83, s * 0.802), seg=8, rings=4)
        for x in (-0.24, 0.24):
            m.box("steel_dark", (0.07, 0.14, 1.9), (s * 0.24, 0.37, 0), bevel=0.005) if x > 0 else None
        m.box("steel_dark", (0.62, 0.15, 0.06), (0, 0.37, s * 0.93), bevel=0.006)
        m.box("timber_dark", (0.5, 0.12, 0.05), (0, 0.37, s * 0.98), bevel=0.008)
        m.rod("steel_satin", (0, 0.34, s * 0.96), (0, 0.34, s * 1.06), 0.02, seg=12, caps=True)  # coupling pin and link
        a = np.linspace(0, 2 * math.pi, 17)
        m.tube("steel_satin", np.column_stack([0.03 * np.cos(a), 0.295 + 0.055 * np.sin(a), 0 * a + s * 1.045]), 0.009, 7, caps=False)
    r = 0.155
    for z in (-0.5, 0.5):
        m.rod("steel_satin", (-0.44, 0.117 + r, z), (0.44, 0.117 + r, z), 0.026, seg=14, caps=True)
        for s in (-1, 1):  # flange on the inside of the rail
            m.lathe("steel_dark", [(0, -0.03), (0.05, -0.034), (0.055, -0.012), (r - 0.03, -0.012), (r - 0.022, -0.03), (r + 0.022, -0.03), (r + 0.022, -0.018), (r, -0.01), (r - 0.003, 0.034), (r - 0.025, 0.034), (r - 0.032, 0.012), (0.055, 0.012), (0.05, 0.04), (0, 0.04)],
                    (s * 0.355, 0.117 + r, z), rz(-90 * s), seg=32, crease=40)
            m.box("steel_dark", (0.05, 0.11, 0.14), (s * 0.265, 0.30, z), bevel=0.006)
    m.beam("steel_satin", (0.6, 0.36, 0.2), (0.62, 0.84, 0.32), 0.016, 0.03, bevel=0.003)  # brake
    m.rod("rubber", (0.619, 0.8, 0.31), (0.627, 0.93, 0.343), 0.018, seg=14, caps=True)
    m.rod("steel_satin", (0.26, 0.36, 0.2), (0.62, 0.36, 0.2), 0.013, seg=10)
    m.box("timber_dark", (0.05, 0.12, 0.05), (0.36, 0.3, 0.285), bevel=0.006)
    m.beam("steel_satin", (0.36, 0.34, 0.2), (0.36, 0.3, 0.285), 0.02, bevel=0)
    m.box("clay", (1.05, 0.02, 1.55), (0, 1.04, 0), bevel=0, color=GREY * 0.45)
    rng = np.random.default_rng(2)
    k = 0
    for i in range(6):
        for j in range(4):
            amber = k % 7 == 3
            s = 0.24 + 0.1 * rng.random(3)
            h = 0.1 * (1 - abs(j - 1.5) / 1.5) * (1 - abs(i - 2.5) / 3)
            p = (-0.36 + 0.24 * j + 0.03 * rng.normal(), 1.09 + h, -0.62 + 0.25 * i + 0.03 * rng.normal())
            b.stone(m, p, rng.uniform(0, 360), s, k, GREY * (0.8 + 0.4 * rng.random()), STONE)
            if amber:
                for c in range(3):
                    b.crystal(m, np.add(p, (0.03 * (c - 1), 0.09, 0.02)), 120 * c, 0.022, 0.09, "#C27A1E", c, tilt=rz(25 * (c - 1)))
            k += 1
    m.collide((1.2, 1.25, 1.75), (0, 0.63, 0))


@piece(far=120)
def bw_rocks(m):
    """Heap of broken rock against a wall: big lumps under, small ones round it, and a shovel stuck in."""
    rng = np.random.default_rng(6)
    for i in range(54):
        r = (i / 54) ** 0.6
        a = 2.4 * i
        s = (0.62 - 0.36 * r) * (0.8 + 0.4 * rng.random()) if i < 30 else 0.08 + 0.12 * rng.random()
        q = r if i < 30 else 0.75 + 0.4 * rng.random()
        h = 0.46 * max(1 - q, 0) + s * 0.28
        b.stone(m, (0.8 * q * math.cos(a), h, 0.5 * q * math.sin(a)), 40 * i, s * (0.8 + 0.4 * rng.random(3)), i, GREY * (0.8 + 0.35 * rng.random()), STONE, 7)
    b.shovel(m, (0.62, 0.66, 0.42), 0, tilt=rz(-62) @ rx(20))
    m.collide((1.6, 0.75, 1.0), (0, 0.37, 0))


@lean(far=90)
def bw_drill(m):
    """Rock drill on its air leg, resting at the face between shifts, with its hose, two spare steels and a lamp. Faces +Z."""
    a, c = np.array([0.1, 1.12, 0.55]), np.array([0.1, 1.3, -0.35])   # tail and nose of the machine
    d = (c - a) / np.linalg.norm(c - a)
    q = align_y(d)
    at = lambda y, x=0, z=0: a + q @ np.array([x, y, z])
    m.lathe("steel_satin", [(0, 0), (0.05, 0), (0.062, 0.02), (0.062, 0.12), (0.072, 0.125), (0.072, 0.15), (0.055, 0.155), (0.055, 0.34), (0.07, 0.345), (0.07, 0.38), (0.05, 0.4), (0.04, 0.5), (0.026, 0.51), (0, 0.51)], a, q, seg=28, color="#B8923A", crease=40)
    for k in range(6):
        m.lathe("steel_satin", [(0.055, 0), (0.066, 0.006), (0.055, 0.012)], at(0.17 + 0.027 * k), q, seg=28, color="#B8923A", crease=20)
    for i in range(4):
        t = math.pi / 2 * i + 0.78
        m.rod("steel_clean", at(0.13, 0.064 * math.cos(t), 0.064 * math.sin(t)), at(0.37, 0.064 * math.cos(t), 0.064 * math.sin(t)), 0.006, seg=8, caps=True)
    m.rod("steel_clean", at(0.5), at(0.5 + 1.05), 0.012, seg=6, caps=True)  # drill steel, its bit in the hole
    m.lathe("steel_satin", [(0.012, 0), (0.024, 0.02), (0.024, 0.06), (0, 0.062)], at(1.5), q, seg=12, crease=30)
    b.tubes(m, "steel_satin", [at(0.03, -0.05), at(-0.04, -0.13), at(-0.05, -0.2)], 0.013, 9)
    b.tubes(m, "steel_satin", [at(0.03, 0.05), at(-0.04, 0.13), at(-0.05, 0.2)], 0.013, 9)
    for s in (-1, 1):
        m.rod("rubber", at(-0.047, s * 0.15), at(-0.052, s * 0.25), 0.019, seg=14, caps=True)
    m.box("steel_clean", (0.012, 0.09, 0.02), at(-0.02, 0.19), q @ rz(-25), bevel=0.003)
    foot = np.array([0.1, 0.03, 0.95])  # air leg
    knee = at(0.24, 0, 0.0) - [0, 0.07, 0]
    e = (knee - foot) / np.linalg.norm(knee - foot)
    m.rod("steel_clean", foot, foot + e * 0.75, 0.016, seg=16)
    m.rod("steel_satin", foot + e * 0.5, knee, 0.03, seg=20, caps=True, color="#8A8F92")
    m.lathe("steel_satin", [(0.032, 0), (0.038, 0.004), (0.038, 0.03), (0.032, 0.034)], foot + e * 0.5, align_y(e), seg=20)
    m.box("steel_dark", (0.07, 0.07, 0.07), knee, q, bevel=0.01)
    for s in (-1, 1):
        m.beam("steel_dark", foot, foot + [s * 0.1, -0.02, 0.05], 0.022, bevel=0.003)
    hose = [at(0.1, 0, -0.06), at(0.06, 0.03, -0.14), (0.35, 0.8, 0.75), (0.5, 0.2, 0.85), (0.62, 0.03, 0.5), (0.85, 0.028, 0.1), (0.8, 0.028, -0.4), (1.1, 0.03, -0.45), (1.24, 0.028, -0.3)]
    b.tubes(m, "rubber", hose, 0.02, 10, 7)
    for s in (0, 1):
        b.tubes(m, "steel_satin", [at(0.15 + 0.03 * s, 0.05, -0.03), at(0.12, 0.11, -0.03), knee + [0.05, 0.02 * s, 0.05]], 0.007, 6)
    for i in range(2):  # spare steels leaning on the rock
        m.rod("steel_clean", (-0.85 - 0.1 * i, 0.0, 0.35), (-1.02 - 0.08 * i, 1.55, -0.18), 0.012, seg=6, caps=True)
        m.lathe("steel_satin", [(0.012, 0), (0.024, 0.02), (0.024, 0.06), (0, 0.062)], (-1.02 - 0.08 * i, 1.55, -0.18), align_y((-0.15, 1.5, -0.5)), seg=12, crease=30)
    # lamp on a tripod
    t = np.array([-0.65, 1.15, 0.8])
    for k in range(3):
        f = ry(120 * k + 20) @ np.array([0.3, 0, 0])
        m.rod("steel_dark", t, (t[0] + f[0], 0, t[2] + f[2]), 0.012, seg=10, caps=True)
    m.cyl("steel_dark", 0.03, 0.07, t - [0, 0.03, 0], seg=16)
    r = rx(-78)
    m.lathe("enamel", [(0, -0.06), (0.05, -0.055), (0.1, 0.03), (0.105, 0.05), (0.098, 0.05), (0.09, 0.035)], t + [0, 0.13, 0], r, seg=28, color="#B8923A", crease=50)
    m.cyl("lamp_warm", 0.091, 0.003, t + [0, 0.13, 0] + r @ np.array([0, 0.036, 0]), r, seg=28, color=0.6)
    for k in (-0.04, 0.0, 0.04):
        h = math.sqrt(0.1 ** 2 - k * k)
        m.rod("steel_dark", t + [0, 0.13, 0] + r @ np.array([k, 0.05, -h]), t + [0, 0.13, 0] + r @ np.array([k, 0.05, h]), 0.003, seg=6)
    m.collide((0.4, 1.3, 1.4), (0.1, 0.65, 0.3)).collide((0.4, 1.3, 0.4), (-0.65, 0.65, 0.8))


@lean(far=100)
def bw_pump(m):
    """Old steam-age water pump, long out of use: a ribbed cylinder, a crank and flywheel, valves and a gauge.
    2.4 m long along X. Its delivery pipe runs into the wall behind, 1 m from the middle."""
    m.box("concrete", (2.5, 0.16, 1.1), (0, 0.08, 0), bevel=0.02)
    for s in (-1, 1):  # cast bed plate, bolted down
        m.box("rust", (2.2, 0.09, 0.09), (0.02, 0.205, s * 0.27), bevel=0.008)
        for x in (-0.95, -0.3, 0.35, 0.98):
            m.box("rust", (0.11, 0.025, 0.1), (x, 0.172, s * 0.36), bevel=0.004)
            m.cyl("rust", 0.02, 0.022, (x, 0.184, s * 0.365), seg=6)
            m.cyl("rust", 0.01, 0.045, (x, 0.184, s * 0.365), seg=10)
    for x in (-0.9, -0.2, 0.45, 1.0):
        m.box("rust", (0.08, 0.07, 0.5), (x, 0.205, 0), bevel=0.006)
    g, y = "sign_green", 0.72
    q = rz(-90)
    # cylinder with lagging bands, end covers and studs
    m.lathe(g, [(0.0, 0.0), (0.26, 0.0), (0.3, 0.02), (0.3, 0.07), (0.255, 0.075), (0.255, 0.70), (0.3, 0.705), (0.3, 0.76), (0.27, 0.775), (0.1, 0.785), (0.09, 0.86), (0.045, 0.865), (0, 0.865)], (-1.0, y, 0), q, seg=48, crease=40)
    for x in (-0.80, -0.62, -0.44):
        m.lathe("steel_satin", [(0.256, -0.014), (0.262, -0.014), (0.262, 0.014), (0.256, 0.014)], (x, y, 0), q, seg=48, color="#C9A25A")
    for x, s in ((-1.0, -1), (-0.24, 1)):
        for i in range(12):
            t = math.pi / 6 * i
            p = np.array([x, y + 0.278 * math.cos(t), 0.278 * math.sin(t)])
            m.rod("steel_satin", p + [0.004 * s, 0, 0] if s > 0 else p, p + [s * 0.034, 0, 0], 0.013 , seg=6, caps=True)
    for x in (-0.86, -0.36):  # saddles
        o = [(-0.24, 0.0), (0.24, 0.0), (0.2, 0.24)] + [(0.2 * math.cos(t), 0.47 - 0.24 * math.sin(t)) for t in np.linspace(0.3, math.pi - 0.3, 9)] + [(-0.2, 0.24)]
        m.prism(g, o, 0.07, (x - 0.035, 0.25, 0), b.SIDE, color=0.85)
    m.box(g, (0.5, 0.17, 0.2), (-0.62, y + 0.32, 0), bevel=0.02)  # valve chest
    m.box(g, (0.54, 0.035, 0.24), (-0.62, y + 0.415, 0), bevel=0.006)
    for i in range(4):
        for s in (-1, 1):
            m.cyl("steel_satin", 0.013, 0.014, (-0.84 + 0.147 * i, y + 0.432, s * 0.1), seg=6)
    m.box("steel_satin", (0.2, 0.09, 0.003), (-0.62, y + 0.32, 0.1015), bevel=0.001, color="#C9A25A")
    m.text("plastic", "NO. 4", 0.034, (-0.62, y + 0.322, 0.103), depth=0.001, color=INK)
    m.text("plastic", "PUMP", 0.02, (-0.62, y + 0.292, 0.103), depth=0.001, color=INK)
    # crosshead, rod, crank and flywheel
    m.rod("steel_clean", (-0.16, y, 0), (0.28, y, 0), 0.026, seg=20)
    for s in (-1, 1):
        m.box("steel_satin", (0.44, 0.03, 0.05), (0.15, y + s * 0.085, 0), bevel=0.004)
        m.box("rust", (0.06, 0.4 if s < 0 else 0.13, 0.08), (0.36, y + (-0.27 if s < 0 else 0.03), 0), bevel=0.006) if s < 0 else None
    m.box("rust", (0.05, 0.24, 0.09), (0.375, y, 0), bevel=0.006)
    m.box("rust", (0.05, 0.24, 0.09), (-0.085, y, 0), bevel=0.006)
    m.box("steel_dark", (0.12, 0.135, 0.08), (0.2, y, 0.0), bevel=0.008)
    hub = np.array([0.85, 0.85, 0.0])
    pin = hub + [-0.12, 0.08, 0.13]
    m.beam("steel_satin", (0.2, y, 0.075), pin, 0.05, 0.028, bevel=0.005)
    m.rod("steel_clean", (0.2, y, 0.03), (0.2, y, 0.1), 0.02, seg=16, caps=True)
    m.rod("steel_clean", pin - [0, 0, 0.05], pin + [0, 0, 0.03], 0.026, seg=16, caps=True)
    m.beam("rust", hub + [0.02, -0.013, 0.095], pin + [-0.02, 0.013, -0.035], 0.09, 0.035, bevel=0.01)
    m.rod("steel_satin", hub - [0, 0, 0.38], hub + [0, 0, 0.115], 0.036, seg=24, caps=True)
    for z in (0.045, -0.34):  # bearings on stands
        m.prism("rust", [(-0.13, 0), (0.13, 0), (0.07, 0.52), (-0.07, 0.52)], 0.06, (hub[0], 0.25, z - 0.03), b.FRONT)
        m.box("rust", (0.36, 0.03, 0.16), (hub[0], 0.262, z), bevel=0.005)  # foot, on a sole plate across the bed
    m.box("rust", (0.4, 0.03, 0.62), (hub[0], 0.24, -0.12), bevel=0.005)
    for x in (-0.13, 0.13):
        m.box("rust", (0.09, 0.075, 0.1), (hub[0] + x, 0.195, -0.36), bevel=0.005)
    for z in (0.045, -0.34):
        m.lathe("rust", [(0.075, -0.04), (0.075, 0.04)], (hub[0], hub[1], z), rx(90), seg=28)
        for s in (-1, 1):
            m.lathe("rust", [(0.036, 0), (0.075, 0)][::s], (hub[0], hub[1], z + 0.04 * s), rx(90), seg=28)
        m.lathe("steel_satin", [(0.012, 0), (0.014, 0.03), (0.02, 0.032), (0.02, 0.06), (0, 0.066)], (hub[0], hub[1] + 0.072, z), seg=16, color="#C9A25A")
    c = hub - [0, 0, 0.18]
    R = 0.58
    m.lathe("rust", [(R - 0.07, -0.05), (R - 0.02, -0.06), (R, -0.05), (R, 0.05), (R - 0.02, 0.06), (R - 0.07, 0.05), (R - 0.07, -0.05)], c, rx(90), seg=64, crease=40)
    m.lathe("rust", [(0.036, -0.075), (0.09, -0.07), (0.1, -0.05), (0.1, 0.05), (0.09, 0.07), (0.036, 0.075)], c, rx(90), seg=32, crease=40)
    for i in range(6):  # curved spokes
        t = rz(60 * i + 10)
        m.tube("rust", [c + t @ np.array(p) for p in ((0.09, 0, 0), (0.2, 0.03, 0), (0.33, 0.035, 0), (0.45, 0.015, 0), (R - 0.06, 0, 0))], 0.026, 10, caps=False)
    # suction from the floor, delivery into the wall behind
    x = -0.5
    m.tube(g, [(-1.17, 0.0, 0.0), (-1.17, 0.4, 0.0)] + [(-1.17 + 0.17 * (1 - math.cos(t)), 0.55 + 0.17 * math.sin(t), 0.0) for t in np.linspace(0, math.pi / 2, 8)], 0.075, 24)
    b.flange(m, (-1.17, 0.3, 0), 0, 0.075, 6, g, 0.02, 0.04)
    m.lathe(g, [(0.13, 0), (0.13, 0.02), (0.08, 0.03)], (-1.17, 0.0, 0.0), seg=28)
    top = 1.98
    m.tube(g, [(x, y + 0.4, 0), (x, top - 0.25, 0)] + [(x, top - 0.25 + 0.25 * math.sin(t), -0.25 + 0.25 * math.cos(t)) for t in np.linspace(0.15, math.pi / 2, 9)] + [(x, top, -0.6), (x, top, -1.22)], 0.09, 28)
    b.flange(m, (x, y + 0.53, 0), 0, 0.09, 8, g, 0.022, 0.05)
    b.flange(m, (x, top, -0.5), 0, 0.09, 8, g, 0.022, 0.05, tilt=rx(90))
    m.lathe("rust", [(0.2, 0.03), (0.2, 0.06), (0.1, 0.09)][::-1], (x, top, -0.99), rx(-90), seg=32)
    m.lathe("rust", [(0.2, -0.06), (0.2, 0.05), (0.1, 0.07)], (x, top, -1.0), rx(90), seg=32)
    # stop valve in the riser: body, bonnet and wheel
    m.sphere(g, 0.135, (x, 1.48, 0), seg=28, rings=14)
    m.lathe(g, [(0.08, 0.08), (0.08, 0.15), (0.1, 0.155), (0.1, 0.18), (0.05, 0.19), (0.04, 0.25), (0, 0.25)], (x, 1.48, 0), rx(90), seg=28, crease=40)
    b.handwheel(m, (x, 1.48, 0.36), 0, 0.14, tilt=rx(90))
    m.rod("steel_clean", (x, 1.48, 0.2), (x, 1.48, 0.36), 0.012, seg=12)
    # gauge on a syphon
    b.tubes(m, "steel_clean", [(-0.78, y + 0.42, 0.04), (-0.78, y + 0.5, 0.04), (-0.8, y + 0.545, 0.07), (-0.78, y + 0.57, 0.04), (-0.78, y + 0.62, 0.04)], 0.008, 8, color="#C9A25A")
    b.gauge(m, (-0.78, y + 0.76, 0.045), 0, 0.075, 0.0)
    m.collide((2.5, 1.2, 1.1), (0, 0.6, 0)).collide((0.3, 0.9, 0.3), (x, 1.65, 0))


@lean(far=140)
def bw_fuel_post(m):
    """Fuel post for ships: a screen, a hose on a reel, and the coupling hung in its cradle by the pilot's hand."""
    m.box("steel_dark", (1.5, 0.12, 1.1), (0, 0.06, 0), bevel=0.02)
    for x in (-0.66, 0.66):
        for z in (-0.46, 0.46):
            m.cyl("steel_satin", 0.024, 0.018, (x, 0.12, z), seg=6)
    m.box("orange_panel", (1.0, 1.62, 0.62), (-0.1, 0.93, -0.08), bevel=0.03)
    m.box("white_panel", (1.06, 0.24, 0.68), (-0.1, 1.85, -0.08), bevel=0.025)
    m.box("steel_dark", (1.02, 0.03, 0.64), (-0.1, 1.733, -0.08), bevel=0)
    m.text("black", "FUEL", 0.14, (-0.1, 1.78, 0.2615), depth=0.004)
    f = 0.232
    for y0, y1 in ((0.2, 0.92),):  # service door with hinges and a latch
        m.box("black", (0.62, y1 - y0 + 0.02, 0.008), (-0.24, (y0 + y1) / 2, f - 0.001), bevel=0)
        m.box("orange_panel", (0.6, y1 - y0, 0.018), (-0.24, (y0 + y1) / 2, f + 0.006), bevel=0.005, color=0.9)
        for y in (0.32, 0.8):
            m.rod("steel_satin", (-0.545, y - 0.04, f + 0.012), (-0.545, y + 0.04, f + 0.012), 0.009, seg=10, caps=True)
        m.box("steel_satin", (0.05, 0.1, 0.012), (0.02, 0.58, f + 0.018), bevel=0.003)
        m.cyl("steel_clean", 0.012, 0.01, (0.02, 0.56, f + 0.022), rx(90), seg=14)
        for k in range(6):
            m.box("black", (0.3, 0.008, 0.002), (-0.24, 0.28 + 0.022 * k, f + 0.0155), bevel=0)
    q = rx(-8)  # screen under a hood
    c = np.array([-0.24, 1.35, f + 0.02])
    m.box("steel_dark", (0.6, 0.42, 0.06), c, q, bevel=0.01)
    page(m, "burrow_fuel", (0.5, 0.32), c + q @ np.array([0, 0.0, 0.0315]), q)
    for s in (-1, 1):
        m.box("steel_dark", (0.03, 0.42, 0.05), c + q @ np.array([s * 0.285, 0, 0.045]), q, bevel=0.004)
    m.box("steel_dark", (0.6, 0.02, 0.09), c + q @ np.array([0, 0.205, 0.06]), q, bevel=0.004)
    for i in range(4):
        m.box("plastic", (0.05, 0.026, 0.012), (-0.38 + 0.075 * i, 1.09, f + 0.004), bevel=0.003, color="#C9C0AF" if i else "#5F8A5A")
    m.lathe("plastic", [(0.034, 0), (0.034, 0.012), (0.026, 0.016), (0.03, 0.034), (0.022, 0.04), (0, 0.04)], (0.27, 1.09, f), rx(90), seg=24, color="#9A2F1C", crease=40)  # stop button
    m.lathe("plastic", [(0.05, 0), (0.05, 0.004), (0.03, 0.005)], (0.27, 1.09, f), rx(90), seg=28, color="#D9B52F")
    b.gauge(m, (0.27, 1.42, f + 0.02), 0, 0.075, 0.62)
    b.tubes(m, "steel_clean", [(0.27, 1.28, f + 0.016), (0.27, 1.23, f + 0.016), (0.27, 1.2, f - 0.02)], 0.008, 8, color="#C9A25A")
    # reel on the side, in two cheeks on a bracket
    rq = rz(-90)
    X = 0.40
    for x in (X + 0.045, X + 0.29):
        m.lathe("yellow", [(0.09, -0.008), (0.40, -0.008), (0.412, -0.012), (0.42, 0), (0.412, 0.012), (0.40, 0.008), (0.09, 0.008)], (x, 0.82, -0.08), rq, seg=48, crease=40)
        for i in range(6):
            t = rx(60 * i)
            m.box("yellow", (0.022, 0.24, 0.05), t @ np.array([0, 0.25, 0]) + [x, 0.82, -0.08], t, bevel=0.006, color=0.85)
    m.rod("steel_satin", (X, 0.82, -0.08), (X + 0.335, 0.82, -0.08), 0.05, seg=24, caps=True)
    m.lathe("steel_dark", [(0.2, 0.05), (0.2, 0.28)], (X, 0.82, -0.08), rq, seg=36)
    a = np.linspace(0, 2 * math.pi * 6, 170)
    m.tube("rubber", np.column_stack([X + 0.075 + 0.19 * a / a[-1], 0.82 + 0.235 * np.cos(a), -0.08 + 0.235 * np.sin(a)]), 0.032, 9)
    a = np.linspace(0, 2 * math.pi * 3, 90)
    m.tube("rubber", np.column_stack([X + 0.1 + 0.06 * a / a[-1], 0.82 + 0.295 * np.cos(a), -0.08 + 0.295 * np.sin(a)]), 0.032, 9)
    # the loose end: off the drum, along the floor plate and up to the cradle
    cr = np.array([0.27, 0.70, f + 0.12])
    b.tubes(m, "rubber", [(X + 0.16, 0.82 - 0.05, 0.215), (X + 0.17, 0.45, 0.31), (0.56, 0.2, 0.42), (0.42, 0.155, 0.48), (0.30, 0.2, 0.46), (0.27, 0.36, 0.40), (0.27, 0.52, 0.365)], 0.032, 12, 7)
    m.lathe("steel_clean", [(0.034, -0.19), (0.04, -0.185), (0.04, -0.1), (0.052, -0.09), (0.056, -0.03), (0.056, 0.05), (0.068, 0.055), (0.068, 0.1), (0.058, 0.105), (0.05, 0.1), (0.046, 0.06), (0, 0.06)], cr, seg=32, crease=40)
    for s in (-1, 1):  # locking levers
        m.beam("steel_satin", cr + [s * 0.062, 0.06, 0], cr + [s * 0.105, -0.08, 0], 0.014, 0.024, bevel=0.003)
        m.rod("steel_clean", cr + [s * 0.058, 0.05, -0.02], cr + [s * 0.058, 0.05, 0.02], 0.008, seg=10, caps=True)
        m.box("steel_dark", (0.012, 0.05, 0.14), cr + [s * 0.074, -0.02, -0.055], bevel=0.003)
    m.box("steel_dark", (0.2, 0.08, 0.012), cr + [0, -0.02, -0.118], bevel=0.003)
    # earth clip on a coiled lead, and hooped guards
    m.tube("plastic", [(-0.52 + 0.012 * math.cos(t), 1.12 - 0.012 * t, f + 0.03 + 0.012 * math.sin(t)) for t in np.linspace(0, 44, 160)], 0.0035, 5, color="#3E6B4C")
    m.box("steel_clean", (0.02, 0.05, 0.02), (-0.52, 1.14, f + 0.024), bevel=0.003)
    b.tubes(m, "steel_satin", [(-0.508, 0.595, f + 0.03), (-0.50, 0.56, f + 0.035), (-0.505, 0.5, f + 0.03)], 0.007, 7)
    for z in (0.5,):
        for s in (-1, 1):
            b.tubes(m, "yellow", [(s * 0.68 - 0.09 * s, 0.12, z), (s * 0.68 - 0.09 * s, 0.4, z), (s * 0.68 - 0.045 * s, 0.46, z), (s * 0.68 + 0.0 * s, 0.4, z), (s * 0.68, 0.12, z)], 0.02, 12, 6) if s < 0 else None
    # behind: supply pipe from below, vents
    m.tube("steel_satin", [(-0.35, 0.1, -0.44), (-0.35, 0.5, -0.44)] + [(-0.35, 0.5 + 0.1 * math.sin(t), -0.44 + 0.1 * (1 - math.cos(t))) for t in np.linspace(0.2, 1.57, 6)], 0.045, 18)
    b.flange(m, (-0.35, 0.3, -0.44), 0, 0.045, 6, "steel_satin", 0.014, 0.03)
    for k in range(8):
        m.box("black", (0.44, 0.01, 0.003), (0.1, 1.2 + 0.03 * k, -0.391), bevel=0)
    m.collide((1.5, 2.0, 1.1), (0, 1.0, 0))


@piece(far=140)
def bw_net_stack(m):
    """Cargo crates two deep under a net, 3.6 m wide, lashed to rings in the deck."""
    rng = np.random.default_rng(31)
    k = 1.15 / 0.6
    for j, n in ((0, 3), (1, 3), (2, 2)):
        for i in range(n):
            for z in range(2):
                c = ("green", "orange", "white")[(i + 2 * j + z + rng.integers(2)) % 3]
                m.merge(cargo_crate(c, 1, i + 3 * j + 2 * z), (-1.19 * (n - 1) / 2 + 1.19 * i, 1.152 * j, -0.595 + 1.19 * z), ry(90 * rng.integers(4) + 2.5 * rng.normal()), k)
    f = [(1.92, 0.03), (1.83, 1.2), (1.8, 2.28), (1.55, 2.62), (1.24, 3.49), (-1.24, 3.49), (-1.55, 2.62), (-1.8, 2.28), (-1.83, 1.2), (-1.92, 0.03)]
    F = np.array(f)
    run = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(F, axis=0), axis=1))])
    at = lambda s, z: np.array([np.interp(s, run, F[:, 0]), np.interp(s, run, F[:, 1]), z])
    zs = np.linspace(-1.22, 1.22, 9)
    for z in zs:  # cords over the top, and along
        s = np.linspace(0, run[-1], 34)
        m.tube("cloth", np.array([at(v, z + 0.012 * math.sin(v * 9 + z * 7)) for v in s]), 0.013 if abs(z) < 1.2 else 0.02, 5, color="#B8923A", caps=False)
    for v in np.linspace(0.12, run[-1] - 0.12, 30):
        m.tube("cloth", np.array([at(v, z) for z in zs]), 0.013, 5, color="#B8923A", caps=False)
    for z in (-1.235, 1.235):  # webbing across the open ends, with ratchets
        s = 1 if z > 0 else -1
        for x in (-0.75, 0.75):
            m.box("cloth", (0.05, 3.42, 0.004), (x, 1.76, z), bevel=0, color="#8A3A2C")
            m.box("steel_satin", (0.075, 0.13, 0.03), (x, 1.05, z + s * 0.014), bevel=0.004)
            m.box("steel_dark", (0.05, 0.16, 0.014), (x, 1.09, z + s * 0.036), rx(s * 6), bevel=0.003)
        m.box("cloth", (3.5, 0.05, 0.004), (0, 1.6, z + s * 0.004), bevel=0, color="#8A3A2C")
        m.box("cloth", (2.4, 0.004, 0.05), (0, 3.485, z * 0.98), bevel=0, color="#8A3A2C") if s else None
    for s in (-1, 1):
        for z in (-1.22, -0.4, 0.4, 1.22):  # deck rings and hooks
            m.box("steel_satin", (0.1, 0.012, 0.08), (s * 1.95, 0.006, z), bevel=0.003)
            a = np.linspace(0, math.pi, 9)
            m.tube("steel_satin", np.column_stack([0 * a + s * 1.94, 0.012 + 0.04 * np.sin(a), z + 0.032 * np.cos(a)]), 0.007, 7)
    m.collide((3.8, 2.3, 2.44), (0, 1.15, 0)).collide((2.5, 1.2, 2.44), (0, 2.9, 0))


def _mushrooms(m, seed, caps, y0, w, d, n):
    """Clumps of mushrooms, big ones in the middle."""
    rng = np.random.default_rng(seed)
    left = n
    while left > 0:
        k = min(left, int(rng.integers(2, 6)))
        cx, cz = rng.uniform(-w / 2 + 0.14, w / 2 - 0.14), rng.uniform(-d / 2 + 0.12, d / 2 - 0.12)
        for i in range(k):
            r = (0.075 if i == 0 else 0.03 + 0.03 * rng.random())
            a = 2 * math.pi * i / k + rng.random()
            e = 0 if i == 0 else 0.07 + 0.03 * rng.random()
            b.mushroom(m, (cx + e * math.cos(a), y0, cz + e * math.sin(a)), rng.uniform(0, 360), r, r * (1.5 + 0.7 * rng.random()), caps[rng.integers(len(caps))], 10 * rng.random(), 6)
        left -= k


def _rack(m, seed, caps):
    """Growing rack 3.6 m wide and 0.9 m deep with four trays, a mist pipe over each."""
    for x in (-1.75, 0, 1.75):
        for z in (-0.41, 0.41):
            m.box("timber_dark", (0.07, 2.3, 0.07), (x, 1.15, z), bevel=0.006)
    for j in range(4):
        y = 0.33 + 0.56 * j
        for x in (-1.75, 0, 1.75):
            m.box("timber_dark", (0.05, 0.06, 0.75), (x, y - 0.05, 0), bevel=0)
        m.box("timber", (3.56, 0.03, 0.8), (0, y, 0), bevel=0, color=0.75)
        for z in (-0.46, 0.46):
            m.box("timber", (3.62, 0.15, 0.024), (0, y + 0.06, z), bevel=0.004, color=0.85)
            for x in (-1.75, 0, 1.75):
                m.lathe("steel_satin", [(0.008, 0.001), (0, 0.003)], (x, y + 0.06, z + (0.012 if z > 0 else -0.012)), rx(90 if z > 0 else -90), seg=6)
        for x in (-1.8, 1.8):
            m.box("timber", (0.024, 0.15, 0.9), (x, y + 0.06, 0), bevel=0.004, color=0.85)
        rng = np.random.default_rng(seed + j)
        nx, nz = 18, 5  # the bed: lumpy compost
        x, z = np.meshgrid(np.linspace(-1.79, 1.79, nx), np.linspace(-0.448, 0.448, nz), indexing="ij")
        g = np.stack([x, y + 0.095 + 0.03 * fbm(np.stack([x * 5, x * 0 + seed + j, z * 5], 2), 2, seed), z], 2)
        skin(m, "clay", g, (0, y + 9, 0), (0.7 + 0.6 * noise3(g * 9, seed))[..., None] * np.array((0.26, 0.19, 0.14)), g[..., [0, 2]])
        _mushrooms(m, seed + j, caps, y + 0.108, 3.45, 0.78, 22)
        if j < 3:
            m.rod("steel_satin", (-1.75, y + 0.46, 0.0), (1.75, y + 0.46, 0.0), 0.01, seg=8)
            for k in range(4):
                m.cyl("plastic", 0.009, 0.022, (-1.3 + 0.87 * k, y + 0.435, 0.0), seg=6, color="#C9A25A")
    m.rod("steel_satin", (1.75, 0.6, 0.05), (1.75, 2.25, 0.05), 0.012, seg=8)
    for j in range(3):
        m.rod("steel_satin", (1.75, 0.79 + 0.56 * j, 0.0), (1.75, 0.79 + 0.56 * j, 0.06), 0.01, seg=8, caps=True)
    m.collide((3.6, 2.3, 0.9), (0, 1.15, 0))


@lean(far=60)
def bw_rack_a(m):
    _rack(m, 50, ("#C9A27A", "#B5835A", "#D8C2A0"))


@lean(far=60)
def bw_rack_b(m):
    _rack(m, 60, ("#E4DDD2", "#D8CDBB", "#C9C0AF"))


@piece(far=70)
def bw_grow_log(m):
    """Hanging grow bag, 2.2 m long, with shelves of orange fungus breaking through the cloth. Its hook is at the origin."""
    a = np.linspace(-0.6, math.pi + 0.5, 12)
    m.tube("steel_satin", np.column_stack([0.035 * np.cos(a) - 0.0, -0.0 + 0.035 * np.sin(a), 0 * a]) , 0.008, 8)
    m.rod("steel_satin", (0.028, -0.02, 0), (0, -0.1, 0), 0.008, seg=8)
    m.tube("cloth", [(0, -0.1, 0), (0, -0.5, 0)], 0.012, 8, color="#8A7A5A")
    rng = np.random.default_rng(70)
    q = rng.random(3) * 6

    def bag(u, v):
        t = 6.28319 * u
        y = -2.8 + 2.35 * v
        k = 0.24 * min(1, (max(v, 0) / 0.05) ** 0.5) if v < 0.05 else 0.24 if v < 0.9 else 0.24 * (1 - ((v - 0.9) / 0.1) ** 1.5 * 0.88)
        k *= 1 + 0.05 * math.sin(3 * t + q[0] + 9 * v) + 0.035 * math.sin(26 * v + q[1]) + (0.09 * math.sin(12 * t) if v > 0.93 else 0)
        return (k * math.cos(t), y, k * math.sin(t))
    m.sheet("cloth", bag, 14, 12, color=(0.42, 0.35, 0.26), both=False)
    m.lathe("cloth", [(0.04, -0.47), (0.055, -0.46), (0.05, -0.44), (0.04, -0.43)], seg=14, color="#5A4632", crease=80)
    for y in (-2.1, -1.4):
        m.lathe("cloth", [(0.243, y - 0.015), (0.262, y), (0.243, y + 0.015)], seg=28, color="#8A7A5A", crease=80)
    for i in range(16):  # brackets in stepped clusters of two or three
        a0, y0 = 137.5 * i, -2.62 + 0.125 * i
        for k in range(1 + i % 3):
            r = (0.13 - 0.028 * k) * (0.85 + 0.3 * rng.random())
            a1 = a0 + 16 * (k - 0.5)
            c = _rgb(("#D9793A", "#C9602B", "#E39A55")[(i + k) % 3])

            def shelf(u, v, r=r, i=i):  # half a disc, thick at the root, its rim waved and turned down
                t = math.pi * (u - 0.5)
                e = r * v * (1 + 0.07 * math.sin(9 * t + i))
                return (0.215 + e * math.cos(t), 0.03 * (1 - v) + 0.012 * math.sin(7 * t + i) * v - 0.02 * v ** 6, e * 1.15 * math.sin(t))
            s = Mesh()
            s.sheet("skin_fruit", shelf, 6, 3, color=lambda u, v, c=c: c * (1.25 if v > 0.85 else 0.7 + 0.4 * v), both=False)
            s.sheet("skin_fruit", lambda u, v, f=shelf: np.array(f(u, v)) - [0, 0.028 * (1 - v ** 3), 0], 6, 1, color="#E9D2A8", both=False)
            for mat, ps in s.parts.items():
                s.parts[mat] = [(p, np.where((n[:, 1:2] < 0) == (h == 0), -n, n), uv, col, idx) for h, (p, n, uv, col, idx) in enumerate(ps)]
            m.merge(s, (0, y0 + 0.075 * k, 0), ry(a1))
    m.collide((0.55, 2.2, 0.55), (0, -1.7, 0))


def wheel(m, at, rot=rz(-90)):
    """Hauler's wheel 1.1 m across; its axle lies along X."""
    b.tyre(m, at, 0, 0.55, 0.4, 1 if at[0] < 0 else -1, 18, tilt=rot)


@lean(far=140, tol=0.0043, bevel=0.0062)
def bw_crawler(m):
    """Six-wheeled ground hauler, 5.6 m long, in for repairs. Front at -Z, wheels on y=0."""
    for s in (-1, 1):  # ladder chassis, axles and springs
        m.box("steel_dark", (0.12, 0.24, 5.2), (s * 0.46, 0.84, 0), bevel=0.012)
    for z in (-2.5, -1.8, -0.9, 0, 0.9, 1.8, 2.5):
        m.box("steel_dark", (0.92, 0.14, 0.12), (0, 0.84, z), bevel=0.008)
    m.box("steel_dark", (1.8, 0.05, 5.2), (0, 0.985, 0), bevel=0.006)
    for z in (-1.8, 0, 1.8):
        m.rod("steel_dark", (-1.1, 0.55, z), (1.1, 0.55, z), 0.065, seg=20)
        m.sphere("steel_dark", 0.17, (0, 0.55, z), seg=14, rings=8)
        for s in (-1, 1):
            wheel(m, (s * 1.21, 0.55, z))
            a = np.linspace(-1, 1, 5)
            for k in range(3):  # leaf springs
                m.tube("steel_satin", np.column_stack([0 * a + s * 0.62, 0.68 + 0.03 * k + 0.07 * a * a, z + (0.5 - 0.1 * (2 - k)) * a]), 0.014, 4)
            for e in (-0.5, 0.5):
                m.box("steel_dark", (0.12, 0.1, 0.05), (s * 0.55, 0.77, z + e), bevel=0.006)
            m.box("steel_dark", (0.09, 0.12, 0.12), (s * 0.62, 0.62, z), bevel=0.008)
            # mudguard over each wheel
            t = np.linspace(math.radians(28), math.radians(152), 9)
            m.sheet("black", lambda u, v, s=s, z=z: (s * (0.98 + 0.46 * v), 0.55 + 0.66 * math.sin(math.radians(28 + 124 * u)), z + 0.7 * math.cos(math.radians(28 + 124 * u))), 12, 1)
            m.beam("steel_dark", (s * 0.85, 1.0, z), (s * 1.2, 1.2, z), 0.03)
    m.tube("steel_satin", [(0, 0.62, -1.6), (0, 0.72, -0.9), (0, 0.62, -0.2)], 0.045, 16)
    m.tube("steel_satin", [(0, 0.62, 0.2), (0, 0.72, 0.9), (0, 0.62, 1.6)], 0.045, 16)
    # engine house at the back
    m.box("orange_panel", (1.9, 0.86, 1.7), (0, 1.45, 1.6), bevel=0.05)
    for s in (-1, 1):
        for i in range(2):
            z = 1.2 + 0.8 * i
            m.box("black", (0.006, 0.7, 0.76), (s * 0.952, 1.45, z), bevel=0)
            m.box("orange_panel", (0.02, 0.68, 0.74), (s * 0.957, 1.45, z), bevel=0.006, color=0.92)
            for k in range(7):
                m.box("black", (0.003, 0.014, 0.5), (s * 0.968, 1.5 + 0.036 * k, z), bevel=0)
                m.box("orange_panel", (0.008, 0.016, 0.52), (s * 0.971, 1.514 + 0.036 * k, z), rz(s * 25), bevel=0, color=0.85)
            m.box("steel_satin", (0.014, 0.05, 0.12), (s * 0.974, 1.3, z + 0.2), bevel=0.004)
            for y in (1.2, 1.7):
                m.rod("steel_satin", (s * 0.968, y - 0.04, z - 0.38), (s * 0.968, y + 0.04, z - 0.38), 0.01, seg=8, caps=True)
        m.rod("steel_dark", (s * 0.7, 1.85, 2.25), (s * 0.7, 2.28, 2.25), 0.055, seg=20)  # stacks for the coolers
        m.lathe("steel_dark", [(0.055, 0), (0.09, 0.03), (0.09, 0.1), (0.075, 0.1), (0.07, 0.04), (0, 0.03)], (s * 0.7, 2.26, 2.25), seg=24, crease=40)
        m.box("lamp_red", (0.12, 0.07, 0.012), (s * 0.78, 1.18, 2.457), bevel=0, color=0.25)
        m.box("steel_dark", (0.16, 0.11, 0.02), (s * 0.78, 1.18, 2.449), bevel=0.004)
    m.box("black", (1.1, 0.4, 0.006), (0, 1.52, 2.451), bevel=0)
    for k in range(9):
        m.box("steel_dark", (1.1, 0.018, 0.03), (0, 1.35 + 0.043 * k, 2.455), rx(30), bevel=0)
    # load bed with a rack behind the cab
    m.box("wall_panel", (2.0, 0.06, 1.46), (0, 1.04, 0.0), bevel=0.008)
    for i in range(9):
        m.box("steel_dark", (1.7, 0.008, 0.03), (0, 1.073, -0.62 + 0.155 * i), bevel=0)
    for s in (-1, 1):
        m.box("wall_panel", (0.05, 0.28, 1.46), (s * 0.99, 1.17, 0.0), bevel=0.008)
        for z in (-0.5, 0, 0.5):
            m.box("steel_dark", (0.016, 0.24, 0.06), (s * 1.02, 1.17, z), bevel=0.003)
        m.rod("yellow", (s * 0.95, 1.05, 0.68), (s * 0.95, 2.45, 0.68), 0.032, seg=16)
    for y in (1.95, 2.2, 2.45):
        m.rod("yellow", (-0.95, y, 0.68), (0.95, y, 0.68), 0.028, seg=16, caps=True)
    q = Mesh()
    pp.toolbox(q, (0.45, 1.07, 0.25), 12, "#9A3B2C")
    b.hose_coil(q, (-0.4, 1.07, 0.1), 20, 0.24, 7)
    m.merge(q)
    # cab: lower shell, posts, glass and roof; seats and a wheel inside
    m.box("white_panel", (1.96, 0.82, 1.66), (0, 1.42, -1.72), bevel=0.05)
    m.box("glass_dark", (1.84, 0.72, 1.5), (0, 2.16, -1.68), bevel=0.02)
    m.box("white_panel", (2.0, 0.1, 1.72), (0, 2.56, -1.66), bevel=0.035)
    m.box("steel_dark", (1.88, 0.03, 1.56), (0, 1.845, -1.69), bevel=0)
    for s in (-1, 1):
        for z in (-2.46, -1.62, -0.9):
            m.beam("white_panel", (s * 0.95, 1.8, z), (s * 0.945, 2.54, z + (0.02 if z < -2 else 0)), 0.075, bevel=0.01)
        m.box("black", (0.004, 0.72, 0.76), (s * 0.981, 1.42, -2.03), bevel=0)  # door
        m.box("white_panel", (0.02, 0.70, 0.74), (s * 0.988, 1.42, -2.03), bevel=0.008, color=0.95)
        m.box("steel_satin", (0.03, 0.03, 0.14), (s * 1.012, 1.62, -1.78), bevel=0.006)
        for z in (-1.84, -1.72):
            m.box("steel_satin", (0.02, 0.02, 0.016), (s * 1.0, 1.62, z), bevel=0)
        for y in (1.2, 1.64):
            m.rod("steel_satin", (s * 1.0, y - 0.045, -2.41), (s * 1.0, y + 0.045, -2.41), 0.012, seg=8, caps=True)
        m.rod("yellow", (s * 1.03, 1.35, -1.56), (s * 1.03, 2.2, -1.56), 0.016, seg=12, caps=True)  # grab rail
        for y in (1.36, 2.19):
            m.rod("yellow", (s * 0.95, y, -1.56), (s * 1.03, y, -1.56), 0.014, seg=10)
        b.tubes(m, "steel_dark", [(s * 0.98, 2.3, -2.42), (s * 1.12, 2.32, -2.55), (s * 1.24, 2.26, -2.58)], 0.012, 8)
        m.box("steel_dark", (0.16, 0.26, 0.05), (s * 1.28, 2.16, -2.58), ry(-8 * s), bevel=0.015)
        m.box("steel_clean", (0.13, 0.22, 0.004), (s * 1.28 - 0.003 * s, 2.16, -2.553), ry(-8 * s), bevel=0)
        # lights
        m.lathe("steel_dark", [(0, 0), (0.12, 0), (0.125, 0.02), (0.11, 0.035), (0.1, 0.02)], (s * 0.66, 1.42, -2.55), rx(-90), seg=28, crease=40)
        m.cyl("lamp_warm", 0.1, 0.004, (s * 0.66, 1.42, -2.57), rx(-90), seg=28, color=0.3)
        m.box("lamp_amber", (0.06, 0.1, 0.012), (s * 0.87, 1.42, -2.555), bevel=0, color=0.2)
        for y in (0.42, 0.68, 0.92):  # step up to the door, between the wheels
            m.box("steel_dark", (0.3, 0.03, 0.12) if y > 0.5 else (0.3, 0.03, 0.12), (s * 1.0, y, -0.9), bevel=0.004)
        for z in (-0.965, -0.835):
            m.box("steel_dark", (0.02, 0.62, 0.012), (s * 1.0, 0.68, z), bevel=0)
    for k in range(5):  # nose grille and bumper
        m.box("steel_dark", (0.7, 0.02, 0.014), (0, 1.3 + 0.05 * k, -2.552), bevel=0)
    m.box("steel_dark", (2.2, 0.2, 0.14), (0, 0.9, -2.66), bevel=0.02)
    for s in (-1, 1):
        a = np.linspace(-0.3, math.pi + 0.3, 13)
        m.tube("orange_panel", np.column_stack([s * 0.6 + 0 * a, 0.88 + 0.05 * np.cos(a), -2.73 - 0.06 * np.sin(a)]), 0.016, 10)
        m.box("yellow", (0.14, 0.19, 0.004), (s * 0.95, 0.9, -2.7315), bevel=0)
        m.rod("black", (s * 0.4, 1.9, -2.455), (s * 0.12, 2.25, -2.45), 0.008, seg=8)  # wipers
    for x in (-0.45, 0.0, 0.45):  # roof lamps
        m.box("steel_dark", (0.2, 0.1, 0.09), (x, 2.67, -2.4), bevel=0.012)
        m.box("lamp_warm", (0.17, 0.07, 0.006), (x, 2.67, -2.448), bevel=0, color=0.3)
    m.collide((2.7, 2.6, 5.4), (0, 1.3, 0))


@piece(far=120)
def bw_tyres(m):
    """Three bare tyres in a stack and a wheel leaning on them."""
    for i in range(3):
        b.tyre(m, (0.03 * (i % 2), 0.205 + 0.408 * i, 0), 9 * i, 0.55, 0.4, 0, 18)
    b.tyre(m, (0.86, 0.555, 0), 0, 0.55, 0.4, 2, 18, tilt=rz(-76))
    m.collide((1.7, 1.2, 1.1), (0.3, 0.6, 0))


# ---- clinic
@lean(far=80)
def bw_sickbed(m):
    """Clinic bed on castors with a quilt, a drip and a monitor. Head at z=0, foot towards +Z."""
    for x in (-0.42, 0.42):
        m.box("steel_satin", (0.04, 0.05, 1.9), (x, 0.36, 1.05), bevel=0.006)
        for z in (0.18, 1.92):
            m.rod("steel_satin", (x, 0.12, z), (x, 0.40, z), 0.02, seg=16)
            m.cyl("steel_dark", 0.026, 0.05, (x, 0.12, z), seg=16)
            m.rod("rubber", (x - 0.014, 0.05, z + 0.02), (x + 0.014, 0.05, z + 0.02), 0.05, seg=24, caps=True)
            m.rod("steel_clean", (x - 0.02, 0.05, z + 0.02), (x + 0.02, 0.05, z + 0.02), 0.016, seg=14, caps=True)
            for s in (-1, 1):
                m.box("steel_dark", (0.004, 0.09, 0.03), (x + s * 0.019, 0.09, z + 0.012), bevel=0)
    for z in (0.18, 0.75, 1.35, 1.92):
        m.box("steel_satin", (0.84, 0.035, 0.04), (0, 0.36, z), bevel=0.004)
    m.box("white_panel", (0.94, 0.05, 1.98), (0, 0.42, 1.05), bevel=0.01)
    for z, h in ((0.045, 1.02), (2.065, 0.82)):  # curved head and foot boards
        o = [(-0.48, 0.3), (0.48, 0.3), (0.48, h - 0.12), (0.45, h - 0.04), (0.36, h), (-0.36, h), (-0.45, h - 0.04), (-0.48, h - 0.12)]
        m.prism("satin", o, 0.03, (0, 0, z - 0.015), b.FRONT)
        m.prism("timber_pale", [(x * 0.86, 0.36 + (y - 0.3) * 0.86) for x, y in o], 0.034, (0, 0, z - 0.017), b.FRONT)
        m.prism("satin", [(-0.13, h - 0.13), (0.13, h - 0.13), (0.13, h - 0.09), (-0.13, h - 0.09)], 0.036, (0, 0, z - 0.018), b.FRONT, color=0.35)
    b.mattress(m, (0, 0.443, 1.055), 90, 1.96, 0.9, 0.13, "#D8D6D0")
    b.bed_pillow(m, (0, 0.572, 0.34), 0, seed=3, dent=0.3)
    def lie(x, z):  # flat on the bed, down both sides
        e = 0.46
        if abs(x) <= e:
            return np.array([x, 0.585, z])
        s, k = (1 if x > 0 else -1), abs(x) - e
        a = min(k / 0.03, math.pi / 2)
        r = max(k - 0.03 * math.pi / 2, 0)
        return np.array([s * (e + 0.03 * math.sin(a) + 0.006 * math.sin(z * 17) * min(r * 8, 1)), 0.585 - 0.03 * (1 - math.cos(a)) - r, z])
    b.quilt(m, 1.32, 1.3, (0, 0, 1.38), cols=("#4B6076", "#C9C0AF", "#7F9C94", "#D8D6D0"), cell=0.2, seed=4, drape=lie)
    m.sheet("linen", lambda u, v: np.array([0, 0, 0.75 - 0.16 * v]) + lie(-0.6 + 1.2 * u, 0) + [0, 0.03 + 0.008 * math.sin(3 * v), 0] if abs(-0.6 + 1.2 * u) <= 0.46 else np.array([0, 0, 0.75 - 0.16 * v]) + lie(-0.6 + 1.2 * u, 0) + [0.026 * (1 if u > 0.5 else -1), 0.012, 0], 24, 3)
    for s in (-1, 1):  # folding side rails
        for y in (0.68, 0.78):
            m.rod("steel_clean", (s * 0.53, y, 0.5), (s * 0.53, y, 1.02), 0.01, seg=12, caps=True)
        for z in (0.52, 0.76, 1.0):
            m.rod("steel_clean", (s * 0.53, 0.44, z), (s * 0.53, 0.78, z), 0.009, seg=10)
            m.rod("steel_clean", (s * 0.42, 0.44, z), (s * 0.53, 0.44, z), 0.009, seg=10, caps=True)
    # drip stand on a five-legged foot
    c = np.array([0.76, 0, 0.27])
    for i in range(5):
        d = ry(72 * i) @ np.array([0.24, 0, 0])
        m.beam("steel_satin", c + [0, 0.085, 0], c + d + [0, 0.06, 0], 0.022, bevel=0.003)
        m.rod("rubber", c + d + [-0.009, 0.026, 0], c + d + [0.009, 0.026, 0], 0.026, seg=16, caps=True)
        m.rod("steel_satin", c + d + [0, 0.04, 0], c + d + [0, 0.07, 0], 0.007, seg=8)
    m.cyl("steel_satin", 0.03, 0.05, c + [0, 0.065, 0], seg=18)
    m.rod("steel_clean", c + [0, 0.1, 0], c + [0, 1.95, 0], 0.011, seg=14)
    m.lathe("plastic", [(0.013, 0), (0.024, 0.005), (0.024, 0.045), (0.013, 0.05)], c + [0, 1.0, 0], seg=16, color=INK)
    for s in (-1, 1):
        b.tubes(m, "steel_clean", [c + [0, 1.93, 0], c + [s * 0.06, 1.95, 0], c + [s * 0.11, 1.93, 0], c + [s * 0.125, 1.96, 0]], 0.005, 8)
    h = c + [-0.11, 0, 0]
    m.prism("linen", [(-0.06, 0), (0.06, 0), (0.068, 0.03), (0.068, 0.19), (0.05, 0.215), (-0.05, 0.215), (-0.068, 0.19), (-0.068, 0.03)], 0.03, h + [0, 1.71, -0.015], b.FRONT, color=(1.0, 0.86, 0.62))
    m.box("paper", (0.09, 0.09, 0.001), h + [0, 1.82, 0.0155], bevel=0, color="#ECE6D8")
    m.text("plastic", "SALINE", 0.018, h + [0, 1.825, 0.016], depth=0.0005, color="#2C5A7A")
    m.lathe("plastic", [(0.004, 0), (0.012, 0.006), (0.012, 0.06), (0.004, 0.07)], h + [0, 1.6, 0], seg=14, color="#DCE8E5")
    b.tubes(m, "plastic", [h + [0, 1.71, 0], h + [0, 1.6, 0], h + [-0.01, 1.3, 0.01], (0.56, 0.9, 0.5), (0.5, 0.68, 0.72), (0.33, 0.645, 0.82), (0.24, 0.64, 0.86)], 0.0035, 6, 8, color="#DCE8E5")
    # monitor on a post fixed to the wall side
    c = np.array([-0.74, 0, 0.16])
    m.box("steel_dark", (0.34, 0.03, 0.26), c + [0, 0.015, 0], bevel=0.006)
    m.rod("steel_satin", c + [0, 0.03, 0], c + [0, 1.2, 0], 0.018, seg=16)
    r = ry(18) @ rx(-6)
    e = c + [0, 1.36, 0.02]
    m.box("satin", (0.4, 0.3, 0.09), e, r, bevel=0.016)
    m.box("plastic", (0.37, 0.27, 0.004), e + r @ np.array([0, 0, 0.0455]), r, bevel=0, color="#15171A")
    page(m, "burrow_vitals", (0.2, 0.22), e + r @ np.array([0.07, 0.01, 0.0485]), r)
    m.box("screen_page", (0.13, 0.22, 0.002), e + r @ np.array([-0.105, 0.01, 0.048]), r, bevel=0)
    beat = [(0, 0), (0.25, 0), (0.32, 0.25), (0.38, 0), (0.44, -0.2), (0.5, 1.0), (0.56, -0.4), (0.62, 0), (0.75, 0.3), (0.85, 0), (1, 0)]
    for y0, k in ((0.055, 0.045), (-0.03, 0.028)):
        m.tube("screen_ink", [e + r @ np.array([-0.165 + 0.12 * x, y0 + k * y, 0.05]) for x, y in beat], 0.0012, 4)
    for i in range(3):
        m.box("plastic", (0.026, 0.01, 0.004), e + r @ np.array([-0.15 + 0.045 * i, -0.118, 0.049]), r, bevel=0.001, color=("#5F8A5A", "#C9C0AF", "#B8923A")[i])
    m.box("steel_dark", (0.08, 0.06, 0.05), c + [0, 1.2, 0.0], bevel=0.008)
    b.tubes(m, "plastic", [e + [0.13, -0.15, 0.02], (-0.6, 1.0, 0.24), (-0.55, 0.8, 0.5), (-0.4, 0.655, 0.75), (-0.28, 0.65, 0.82)], 0.004, 6, 8, color="#4C5A66")
    m.collide((1.08, 0.9, 2.1), (0, 0.45, 1.05)).collide((0.3, 1.5, 0.3), (0.76, 0.75, 0.27)).collide((0.4, 1.5, 0.3), (-0.74, 0.75, 0.16))


@piece(far=80)
def bw_curtain(m):
    """Clinic curtain on a frame, 2.4 m long along X, on two weighted feet."""
    m.rod("steel_clean", (-1.2, 2.2, 0), (1.2, 2.2, 0), 0.014, seg=14)
    for x in (-1.2, 1.2):
        m.rod("steel_clean", (x, 0.02, 0), (x, 2.2, 0), 0.016, seg=14)
        m.sphere("steel_clean", 0.022, (x, 2.2, 0), seg=14, rings=8)
        m.box("steel_dark", (0.06, 0.03, 0.5), (x, 0.015, 0), bevel=0.008)
    n = 15

    def cloth(u, v):
        y = 0.22 + 1.90 * v
        w = 0.055 * (1.15 - 0.55 * v)
        return np.array([-1.13 + 2.26 * u + 0.012 * math.sin(u * 188.5 + 1), y + 0.012 * abs(math.sin(u * n * math.pi)) * (v > 0.97), w * math.sin(u * n * 2 * math.pi) + 0.01 * math.sin(u * 23 + 4 * v)])
    m.sheet("cloth", cloth, 90, 4, color=lambda u, v: _rgb("#7F9C94") * (0.75 if v < 0.03 or v > 0.965 else 1.0), both=False)
    for i in range(n * 2):
        x = -1.13 + 2.26 * (i + 0.5) / (2 * n)
        a = np.linspace(0, 2 * math.pi, 13)
        m.tube("steel_clean", np.column_stack([0 * a + x, 2.176 + 0.04 * np.cos(a), 0.024 * np.sin(a)]), 0.0025, 5, caps=False) if i % 2 == 0 else None
        m.rod("steel_clean", (x, 2.10, 0.033 + 0.01 * math.sin(23 * (i + 0.5) / (2 * n) + 4)), (x, 2.138, 0.0), 0.0025, seg=6) if i % 2 == 0 else None
    m.collide((2.4, 2.2, 0.2), (0, 1.1, 0))


@lean(far=80)
def bw_theatre(m):
    """Operating table with a jointed lamp that hangs from the roof, 4.7 m up, and an instrument table beside it."""
    m.box("steel_dark", (0.56, 0.05, 1.1), (0, 0.025, 0), bevel=0.015)
    m.box("satin", (0.34, 0.5, 0.42), (0, 0.29, 0.1), bevel=0.03)
    m.box("steel_clean", (0.26, 0.22, 0.32), (0, 0.63, 0.1), bevel=0.006)
    m.box("satin", (0.42, 0.06, 0.8), (0, 0.76, 0.05), bevel=0.01)
    for i in range(3):
        m.box("rubber", (0.06, 0.03, 0.1), (-0.21 + 0.03, 0.065, 0.42 - 0.14 * i), bevel=0.008) if i < 2 else None
    for x in (-0.36, 0.36):  # clamp rails
        m.box("steel_clean", (0.012, 0.03, 1.8), (x, 0.8, 0), bevel=0.003)
        for z in (-0.7, 0, 0.7):
            m.box("steel_clean", (0.03, 0.02, 0.03), (x * 0.95, 0.8, z), bevel=0)
    m.box("steel_satin", (0.66, 0.025, 1.92), (0, 0.80, 0), bevel=0.004)
    for z, l in ((-0.76, 0.4), (-0.14, 0.78), (0.6, 0.64)):  # three jointed pads
        pp.cushion(m, (0, 0.812, z), 0, (0.62, 0.06, l), "leather", "#4F7566", 0.006, 0.0, False, 1)
    pp.pillow(m, (0, 0.868, -0.78), 0, (0.4, 0.08, 0.26), "linen", 1.0, 4, 0.3)
    m.box("leather", (0.66, 0.005, 0.05), (0, 0.8795, 0.35), bevel=0.001, color="#3A2A1C")  # strap
    # lamp: roof plate, drop tube, elbow, arm, yoke, head
    m.lathe("satin", [(0, -0.42), (0.05, -0.42), (0.12, -0.12), (0.16, 0.0), (0.16, 0.35), (0, 0.35)], (0.9, 4.72, 0), seg=28, crease=40)
    m.rod("satin", (0.9, 4.4, 0), (0.9, 2.95, 0), 0.034, seg=20)
    m.cyl("satin", 0.055, 0.14, (0.9, 2.86, 0), seg=24, bevel=0.01)
    m.rod("satin", (0.9, 2.93, 0), (0.14, 2.62, 0.09), 0.028, seg=20)
    m.sphere("satin", 0.05, (0.14, 2.62, 0.09), seg=20, rings=10)
    m.rod("satin", (0.14, 2.62, 0.09), (0.0, 2.36, 0.1), 0.022, seg=18)
    m.lathe("satin", [(0.48, -0.03), (0.5, -0.02), (0.5, 0.03), (0.44, 0.08), (0.14, 0.13), (0.06, 0.16), (0, 0.16)], (0, 2.21, 0.1), seg=44, crease=50)
    m.cyl("satin", 0.47, 0.004, (0, 2.194, 0.1), seg=44, color=0.55)
    for i in range(7):  # seven lamps, each in a ring
        a = math.pi / 3 * i
        x, z = (0, 0.1) if i == 6 else (0.31 * math.cos(a), 0.1 + 0.31 * math.sin(a))
        m.lathe("steel_clean", [(0.1, 2.178), (0.112, 2.178), (0.112, 2.196)], (x, 0, z), seg=28)
        m.cyl("lamp_cool", 0.1, 0.002, (x, 2.182, z), seg=28, color=0.35)
    b.tubes(m, "steel_clean", [(-0.08, 2.19, 0.62), (-0.09, 2.1, 0.66), (0.09, 2.1, 0.66), (0.08, 2.19, 0.62)], 0.011, 10)
    # instrument table
    m.box("steel_clean", (0.5, 0.02, 0.9), (1.2, 0.89, 0.2), bevel=0.004)
    m.box("steel_satin", (0.46, 0.012, 0.86), (1.2, 0.36, 0.2), bevel=0.002)
    for x in (0.98, 1.42):
        for z in (-0.22, 0.62):
            m.rod("steel_clean", (x, 0.07, z), (x, 0.885, z), 0.012, seg=14)
            m.rod("rubber", (x - 0.01, 0.035, z), (x + 0.01, 0.035, z), 0.035, seg=18, caps=True)
            m.box("steel_satin", (0.03, 0.03, 0.02), (x, 0.068, z), bevel=0)
    steel_tray(m, (1.2, 0.9, -0.02), 0.4)
    steel_tray(m, (1.2, 0.9, 0.24), 0.4)
    m.lathe("steel_clean", [(0, 0), (0.05, 0), (0.06, 0.01), (0.09, 0.05), (0.094, 0.05), (0.064, 0.008), (0, 0.004)], (1.16, 0.9, 0.5), seg=28, crease=60)
    b.folded(m, (1.2, 0.366, 0.05), 90, 0.34, 0.3, 4, ("#7F9C94", "#D8D6D0"))
    pp.tote(m, (1.2, 0.366, 0.44), 90, (0.3, 0.2, 0.32), "#D8D6D0", "SWABS")
    m.collide((0.8, 0.95, 2.0), (0, 0.475, 0)).collide((0.5, 0.9, 0.9), (1.2, 0.45, 0.2))


def screen_post(m, show):
    """Standing screen in the family's own dress: a turned timber post on a cast foot, and a boxed screen with a shelf."""
    m.lathe("steel_dark", [(0, 0), (0.22, 0), (0.225, 0.012), (0.19, 0.03), (0.08, 0.05), (0.06, 0.09), (0, 0.09)], (0, 0, -0.05), seg=36, crease=45)
    m.lathe("timber_dark", [(0, 0.08), (0.05, 0.08), (0.05, 0.12), (0.036, 0.15), (0.04, 0.5), (0.046, 0.9), (0.052, 0.93), (0.04, 0.96), (0.04, 1.16)], (0, 0, -0.05), seg=24, crease=60)
    r = rx(-20)
    c = np.array([0, 1.26, 0.0])
    at = lambda x, y, z: c + r @ np.array([x, y, z])
    m.box("steel_dark", (0.16, 0.12, 0.05), (0, 1.16, -0.05), bevel=0.006)
    m.box("sign_green", (0.72, 0.50, 0.07), at(0, 0, -0.02), r, bevel=0.01)
    for s in (-1, 1):
        m.box("timber", (0.045, 0.54, 0.1), at(s * 0.36, 0, 0), r, bevel=0.006)
        m.box("timber", (0.68, 0.045, 0.1), at(0, s * 0.2475, 0), r, bevel=0.006)
    page(m, show, (0.66, 0.37), at(0, 0.035, 0.0165), r)
    m.box("steel_satin", (0.66, 0.062, 0.006), at(0, -0.186, 0.018), r, bevel=0.002)
    for i in range(6):
        m.box("plastic", (0.05, 0.03, 0.012), at(-0.25 + 0.066 * i, -0.186, 0.026), r, bevel=0.003, color="#C9C0AF" if i else "#B5602F")
    m.lathe("plastic", [(0.018, 0), (0.018, 0.016), (0, 0.018)], at(0.25, -0.186, 0.02), r @ rx(90), seg=20, color=INK, crease=40)
    b.tubes(m, "rubber", [(0.03, 0.045, -0.12), (0.045, 0.1, -0.105), (0.05, 0.5, -0.1), (0.05, 0.95, -0.105), (0.04, 1.1, -0.1), (0.03, 1.2, -0.06)], 0.009, 8)
    for k in range(6):
        m.box("black", (0.3, 0.008, 0.002), at(0, 0.02 + 0.022 * k, -0.0555), r, bevel=0)
    m.collide((0.74, 1.5, 0.3), (0, 0.75, -0.05))


for _n in ("jobs", "pad", "clinic"):
    screen_post(KIT.add("bw_terminal" + ("" if _n == "jobs" else "_" + _n), Mesh(), 90), "burrow_" + _n)


def sign(text, w=None, size=0.17, mat="timber_pale", ink="black"):
    """Painted board, centred on the origin, facing +Z."""
    m = Mesh()
    w = max(w or 0, text_width(text, size, SERIF, 0.05) + 0.2)
    m.box(mat, (w, size * 2.1, 0.035), (0, 0, 0.018), bevel=0.01)
    for x in (-w / 2 + 0.06, w / 2 - 0.06):
        m.cyl("steel_clean", 0.014, 0.006, (x, 0, 0.034), rx(90), seg=16, bevel=0.002)
        m.box("timber_dark", (0.06, size * 1.5, 0.3), (x, 0, -0.149), bevel=0)  # battens that reach the rock behind
    m.text(ink, text, size, (0, -size / 2, 0.0345), depth=0.003, font=SERIF, track=0.05)
    return b.grain(m)



# ---------------------------------------------------------------- lights that belong to somewhere
@piece(far=400)
def bw_lamp_post(m):
    """Yard lamp, 6 m: origin at the foot, the arm and its lamp reach 1.2 m towards +Z."""
    m.box("concrete", (0.6, 0.5, 0.6), (0, -0.2, 0), bevel=0.03)
    m.cyl("steel_dark", 0.17, 0.03, (0, 0.05, 0), seg=28, bevel=0.005)
    for x in (-0.11, 0.11):
        for z in (-0.11, 0.11):
            m.cyl("steel_satin", 0.018, 0.03, (x, 0.08, z), seg=6)
    m.lathe("orange_panel", [(0.095, 0.08), (0.095, 1.5), (0.07, 1.56), (0.07, 5.7)], seg=28, crease=30)
    m.box("steel_dark", (0.09, 0.32, 0.03), (0, 0.72, 0.093), bevel=0.006)
    b.tubes(m, "orange_panel", [(0, 5.66, 0), (0, 6.02, 0.06), (0, 6.18, 0.35), (0, 6.2, 0.95)], 0.045, 16, 8)
    m.lathe("orange_panel", [(0.075, 5.64), (0.08, 5.7), (0.05, 5.76)], seg=24)
    q = rx(8)
    m.lathe("enamel", [(0.3, -0.16), (0.3, -0.152), (0.22, -0.05), (0.1, 0.02), (0.06, 0.1), (0, 0.1)], (0, 6.16, 1.0), q, seg=36, color="#1F4A38", crease=50)
    m.lathe("enamel", [(0.05, 0.0), (0.09, 0.005), (0.21, -0.06), (0.292, -0.158), (0.3, -0.16)], (0, 6.16, 1.0), q, seg=36, color="#E4DDD2", crease=50)
    m.lathe("lamp_warm", [(0, -0.13), (0.06, -0.11), (0.085, -0.05), (0.05, 0.0)], (0, 6.16, 1.0), q, seg=20, color=0.7)
    m.collide((0.4, 6.0, 0.4), (0, 3.0, 0))


@lean(far=400)
def bw_wall_lamp(m):
    """Yard lamp on a bracket. The wall is the plane z=0 behind it and the lamp hangs 0.9 m out."""
    m.box("steel_dark", (0.16, 0.42, 0.6), (0, 0, -0.27), bevel=0.012)
    b.tubes(m, "orange_panel", [(0, 0.1, 0.0), (0, 0.3, 0.25), (0, 0.32, 0.6), (0, 0.22, 0.88), (0, 0.1, 0.9)], 0.032, 14, 8)
    m.rod("orange_panel", (0, -0.14, 0.02), (0, 0.29, 0.42), 0.016, seg=12)
    m.lathe("enamel", [(0.27, -0.16), (0.27, -0.152), (0.2, -0.05), (0.09, 0.02), (0.05, 0.1), (0, 0.1)], (0, 0.04, 0.9), seg=36, color="#1F4A38", crease=50)
    m.lathe("enamel", [(0.045, 0.0), (0.08, 0.005), (0.19, -0.06), (0.262, -0.158), (0.27, -0.16)], (0, 0.04, 0.9), seg=36, color="#E4DDD2", crease=50)
    m.lathe("lamp_warm", [(0, -0.13), (0.055, -0.11), (0.078, -0.05), (0.045, 0.0)], (0, 0.04, 0.9), seg=20, color=0.7)


def grow_light(m, mat, frame):
    """Batten light 4.8 m long along Z, hung on four chains 0.24 m long from fixings at the origin's height."""
    m.box("steel_dark", (0.24, 0.03, 4.84), (0, -0.25, 0), bevel=0.008)
    for s in (-1, 1):
        m.prism(frame, [(0, 0), (0.09 * s, -0.075), (0.098 * s, -0.07), (0.004 * s, 0.01)][:: s], 4.8, (s * 0.1, -0.262, -2.4), b.FRONT)
    for x in (-0.055, 0.055):
        for k in range(3):
            z = -1.6 + 1.6 * k
            m.rod(mat, (x, -0.297, z - 0.72), (x, -0.297, z + 0.72), 0.017, seg=14, color=0.5)
            for e in (-1, 1):
                m.rod("steel_clean", (x, -0.297, z + e * 0.72), (x, -0.297, z + e * 0.745), 0.0185, seg=14, caps=True)
                m.box("plastic", (0.03, 0.05, 0.02), (x, -0.287, z + e * 0.757), bevel=0.003)
    for z in (-1.9, 1.9):
        m.box("steel_dark", (0.3, 0.02, 0.07), (0, 0.004, z), bevel=0.004)
        for x in (-0.09, 0.09):
            for k in range(6):
                m.tube("steel_satin", [np.array([x, -0.02 - 0.04 * k, z]) + ry(90 * (k % 2)) @ np.array([0.009 * math.cos(t), 0.026 * math.sin(t), 0]) for t in np.linspace(0, 2 * math.pi, 9)], 0.003, 5, caps=False)
    m.tube("rubber", catenary((0.0, -0.235, 2.0), (0.0, 0.02, 2.5), 0.05, 8), 0.007, 7)


grow_light(KIT.add("bw_grow_light", Mesh(), 120), "lamp_warm", "white_panel")
grow_light(KIT.add("bw_grow_light_blue", Mesh(), 120), "lamp_cool", "white_panel")


for _m in KIT.pieces.values():
    b.grain(_m)
THRIFT.__exit__()


# Furniture and goods go in a file of their own, so that a tunnel does not bring a kitchen with it.
fewer(KIT, 510)
GOODS = Kit("burrow_goods")
_all = list(KIT.pieces)
for _n in _all[_all.index("bw_table_4"):]:
    GOODS.pieces[_n], GOODS.far[_n], GOODS.how[_n] = KIT.pieces.pop(_n), KIT.far.pop(_n), KIT.how.pop(_n, {})
