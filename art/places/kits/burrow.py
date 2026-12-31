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

from ..kit.mesh import I3, SERIF, Mesh, align_y, rx, ry, rz, smooth_path
from ..kit.place import Kit

KIT = Kit("burrow_kit")
piece = KIT.piece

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


def skin(m, mat, g, toward, tint=1.0, uv=None):
    """Surface through a grid of points (nu, nv, 3), seen from `toward` (a point, or one for each grid point)."""
    du, dv = np.gradient(g, axis=0), np.gradient(g, axis=1)
    n = np.cross(du, dv)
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
    k = 0.75 + 0.45 * noise3(p * 0.8, seed + 9)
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
            u, v = 9 * rng.random(), 9 * rng.random()  # grain runs along the board, and one board of the texture fills it
            m.add("timber", [(x - e, 0, a), (x + e, 0, a), (x + e, 0, b), (x - e, 0, b)], [(0, 1, 0)] * 4,
                  [(u + a, v), (u + a, v + 0.09), (u + b, v + 0.09), (u + b, v)], [(0, 1, 2), (0, 2, 3)], 0.6 + 0.4 * rng.random())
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
        skin(m, STONE, g, np.stack([base[..., 0] * 0, np.full(d.shape, 1.2), base[..., 2]], 2), rock_tint(base + seed * 5, seed=seed, floor=0))
        ground(m, 2 * ARCH_W + 0.5, L, seed=seed)
        for i in range(round(L / 0.5)):  # duckboards
            z = -L / 2 + 0.25 + 0.5 * i
            m.box("timber_dark", (1.15, 0.03, 0.42), (0, 0.012, z), ry(1.5 * math.sin(i * 5 + seed)), bevel=0, skip="-y",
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
    for z in (-0.2, 0.12):
        upright(m, "wall_panel", ring, 0.08, (0, 0, z))
    hoop(m, ARCH, 0.62, 0.3, 0.06, seed=3)
    q = np.array(door)
    for a, b in zip(q[:-1], q[1:]):
        d, c = b - a, (a + b) / 2
        m.box("orange_panel", (np.linalg.norm(d) + 0.05, 0.1, 0.5), (*(c + np.array([d[1], -d[0]]) / np.linalg.norm(d) * 0.05), 0),
              rz(math.degrees(math.atan2(d[1], d[0]))), bevel=0.02)
    m.slab("steel", -w, w, -0.02, 0.012, -0.25, 0.25, bevel=0)
    for s in (-1, 1):
        m.box("steel_dark", (0.14, 0.2, 0.05), (0.98, 1.2, s * 0.22), bevel=0.015)
        m.box("lamp_green", (0.05, 0.05, 0.02), (0.98, 1.24, s * 0.25), bevel=0)
    wall_boxes(m, -1.9, 1.9, 0, 3.2, [(-w, w, 0, h)], -0.2, 0.2)


def door_leaf(mat="orange_panel", name=""):
    """Leaf for bw_bulkhead. Slides 1.32 m sideways between its two plates."""
    m = Mesh()
    m.slab(mat, -0.68, 0.68, 0.015, 2.18, -0.05, 0.05, bevel=0.03)
    for s in (-1, 1):
        for y in (0.42, 1.28):
            m.box(mat, (1.0, 0.62, 0.02), (0, y, s * 0.055), bevel=0.008, color=0.8)
        m.box("glass_dark", (0.42, 0.26, 0.02), (0, 1.86, s * 0.055), bevel=0.008)
        m.rod("steel_bright", (0.52, 0.9, s * 0.09), (0.52, 1.3, s * 0.09), 0.014)
        if name:
            m.box("timber_pale", (0.8, 0.17, 0.02), (0, 1.62, s * 0.06), bevel=0.006)
            m.text("black", name, 0.09, (0, 1.578, s * 0.071), I3 if s > 0 else ry(180), 0.002, SERIF, track=0.04)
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
    r = np.random.default_rng(4)
    pts = g.reshape(-1, 3)
    for i in range(46):  # amber crystals, rooted in the rock along a slanting seam
        x = -1.3 + 2.6 * i / 45
        q = pts[np.argmin(np.hypot(pts[:, 0] - x, pts[:, 1] - (1.35 + 0.42 * x + 0.16 * r.normal())))]
        d = np.array([r.normal() * 0.55, 0.15 + r.normal() * 0.5, 1.0])
        k = 0.6 + 0.8 * r.random()
        m.cyl("skin_fruit", 0.085 * k, 0.42 * k, q - [0, 0, 0.1], align_y(d), seg=6, r2=0.03 * k, color=("#C27A1E", "#D08A2A", "#A8600F")[i % 3])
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
    if floor == "timber":
        planks(m, w, d, seed)
    else:
        ground(m, w, d, floor, seed=seed)
    m.collide((w + 0.6, 0.3, d + 0.6), (0, h + 0.25, 0))
    return m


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
        m.box("steel_dark" if a0 % 5 else "orange_panel", (0.4, 2 * math.pi * r / 24, 0.5), q @ np.array([r + 0.08, 0, L / 2]), q, bevel=0.04)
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
            m.cyl("steel_dark", 0.12, 0.7, q @ np.array([r + t * 0.5, 0, z0]), rx(-90), seg=8)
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
            m.beam("steel_dark", r @ np.array([-c, y0, c]), r @ np.array([c, y1, c]), 0.08)
            m.beam("steel_dark", r @ np.array([-c, y1, c]), r @ np.array([c, y1, c]), 0.08)
    m.box("orange_panel", (2.4, 0.5, 2.4), (0, 0.2, 0), bevel=0.06)
    m.cyl("white_panel", 1.0, 1.9, (0, length - 0.2, 0), seg=20, bevel=0.1)
    m.cyl("lamp_warm", 0.8, 0.05, (0, length + 1.69, 0), seg=20)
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
    m.cyl("steel_dark", 2.0, 1.4, seg=20)
    m.sphere("white_panel", 2.5, (0, 2.7, 0), seg=28, rings=14)
    m.lathe("wall_panel", [(2.5, -0.12), (2.58, -0.12), (2.58, 0.12), (2.5, 0.12)], (0, 2.7, 0), seg=28)
    m.box("steel", (0.5, 0.5, 0.4), (0, 5.2, 0), bevel=0.05)
    m.collide((4.4, 5.2, 4.4), (0, 2.6, 0))


@piece()
def ex_bw_mast(m):
    """Thin aerial, 16 m, with a red light."""
    m.cyl("steel_dark", 0.4, 1.0, seg=10)
    m.rod("steel", (0, 1, 0), (0, 16, 0), 0.09, seg=6)
    for y in (6, 9, 12):
        m.box("steel", (2.4 - y / 8, 0.07, 0.07), (0, y, 0), bevel=0)
    m.sphere("lamp_red", 0.3, (0, 16.2, 0), seg=10, rings=6)


@piece()
def ex_bw_hut(m):
    """Surface plant: a cluster of boxes, 6 m across."""
    for mat, s, at in (("orange_panel", (3, 2.2, 2.4), (-1.2, 1.1, 0)), ("wall_panel_dark", (2.4, 3.2, 2.8), (1.6, 1.6, 0.4)),
                       ("white_panel", (1.6, 1.2, 1.6), (-1.6, 2.7, 0.2)), ("steel_dark", (5.6, 0.7, 4), (0, 0.2, 0.2))):
        m.box(mat, s, at, bevel=0.08)
    m.box("window_warm", (0.8, 0.5, 0.05), (1.6, 2.3, 1.82), bevel=0)
    m.cyl("steel", 0.3, 2.4, (1.9, 3.1, 0), seg=12)
    m.collide((5.6, 3.2, 4), (0, 1.6, 0.2))


# ---------------------------------------------------------------- props
@piece(far=90)
def bw_lamp(m):
    """Caged bulb on a drop cord. The origin is the ceiling fixing; the bulb is 0.75 m below."""
    m.cyl("steel_dark", 0.06, 0.05, (0, -0.05, 0), seg=10)
    m.rod("rubber", (0, 0, 0), (0, -0.55, 0), 0.008, seg=5)
    m.lathe("green", [(0.2, -0.66), (0.06, -0.55), (0.03, -0.5)], seg=16)
    m.lathe("white", [(0.05, -0.56), (0.19, -0.665)][::-1], seg=16)
    m.sphere("lamp_warm", 0.055, (0, -0.72, 0), seg=10, rings=6)
    for i in range(6):
        q = ry(60 * i)
        m.tube("steel_dark", [q @ np.array(p) for p in ((0.1, -0.62, 0), (0.1, -0.76, 0), (0.05, -0.83, 0), (0, -0.84, 0))], 0.005, 4, caps=False)


@piece(far=90)
def bw_bulk_lamp(m):
    """Round lamp for a wall, front to +Z."""
    m.cyl("steel_dark", 0.14, 0.05, rot=rx(90), seg=16)
    m.sphere("lamp_warm", 0.1, (0, 0, 0.05), seg=12, rings=8)
    for a in (0, 90):
        q = rz(a)
        m.tube("steel_dark", [q @ np.array(p) for p in ((-0.13, 0, 0.04), (-0.1, 0, 0.13), (0, 0, 0.17), (0.1, 0, 0.13), (0.13, 0, 0.04))], 0.008, 5)


@piece(far=140)
def bw_table_4(m):
    """Kitchen table, 4 m, laid for whoever turns up."""
    rng = np.random.default_rng(8)
    for i in range(5):
        m.box("timber", (4.0, 0.06, 0.19), (0, 0.75, -0.4 + 0.2 * i), bevel=0.008, color=0.75 + 0.25 * rng.random())
    for x in (-1.7, 1.7):
        for z in (-0.36, 0.36):
            m.beam("timber_dark", (x, 0, z * 1.1), (x, 0.72, z), 0.1)
        m.box("timber_dark", (0.08, 0.1, 0.8), (x, 0.67, 0))
    m.box("timber_dark", (3.4, 0.09, 0.06), (0, 0.25, 0))
    m.slab("cloth", -1.5, 1.5, 0.781, 0.786, -0.16, 0.16, bevel=0, color="#8A3A2C")
    cols = ("#C9C0AF", "#4B6076", "#B5602F", "#4F7566", "#D8D6D0")
    for i in range(6):
        for s in (-1, 1):
            if rng.random() < 0.25:
                continue
            x, z = -1.65 + 0.66 * i, s * 0.33
            c = cols[rng.integers(5)]
            m.lathe("plaster", [(0.04, 0), (0.1, 0.03), (0.115, 0.06)], (x, 0.782, z), seg=14, color=c)
            m.lathe("plaster", [(0.108, 0.058), (0.05, 0.025), (0, 0.02)], (x, 0.782, z), seg=14, color=0.8)
            m.cyl("plaster", 0.038, 0.09, (x + 0.2, 0.782, z * 0.75), seg=10, color=cols[rng.integers(5)])
    m.cyl("steel", 0.17, 0.2, (0.3, 0.786, 0), seg=18, bevel=0.02)
    m.cyl("steel", 0.18, 0.02, (0.3, 0.986, 0), seg=18)
    m.box("timber_pale", (0.45, 0.03, 0.22), (-0.6, 0.8, 0), ry(8))
    m.box("plaster_ochre", (0.3, 0.1, 0.12), (-0.62, 0.86, 0), ry(12), bevel=0.04)
    m.collide((4.0, 0.8, 1.0), (0, 0.4, 0))


@piece(far=110)
def bw_bench_4(m):
    for z in (-0.08, 0.08):
        m.box("timber", (3.8, 0.05, 0.15), (0, 0.44, z), bevel=0.008, color=0.85)
    for x in (-1.5, 0, 1.5):
        m.box("timber_dark", (0.07, 0.42, 0.28), (x, 0.21, 0))
    m.collide((3.8, 0.46, 0.32), (0, 0.23, 0))


@piece(far=90)
def bw_chair(m):
    m.box("timber", (0.42, 0.04, 0.42), (0, 0.45, 0))
    for x in (-0.18, 0.18):
        m.beam("timber_dark", (x, 0, 0.18), (x, 0.44, 0.17), 0.045)
        m.beam("timber_dark", (x, 0, -0.2), (x, 0.92, -0.24), 0.045)
    for y in (0.65, 0.84):
        m.box("timber", (0.4, 0.09, 0.025), (0, y, -0.225), rx(-5))
    m.box("cloth", (0.38, 0.05, 0.38), (0, 0.49, 0), bevel=0.02, color="#6E3B2C")
    m.collide((0.44, 0.9, 0.46), (0, 0.45, 0))


@piece(far=160)
def bw_range(m):
    """The big range: 5 m of ovens and hotplates under one hood. Back at z=0."""
    m.box("black", (5, 0.9, 0.9), (0, 0.45, 0.45), bevel=0.03)
    m.box("steel", (5.06, 0.05, 0.96), (0, 0.92, 0.46), bevel=0.01)
    for i in range(5):
        x = -2 + i
        m.box("steel_dark", (0.86, 0.56, 0.04), (x, 0.42, 0.91), bevel=0.015)
        m.rod("steel_bright", (x - 0.32, 0.64, 0.96), (x + 0.32, 0.64, 0.96), 0.014)
        if i in (1, 3):
            m.box("lamp_amber", (0.5, 0.13, 0.01), (x, 0.42, 0.932), bevel=0, color=0.35)
        for z in (0.28, 0.66):
            m.cyl("black", 0.16, 0.02, (x, 0.945, z), seg=16)
    for x, z, r, h, mat in ((-2, 0.28, 0.2, 0.34, "steel"), (-1, 0.66, 0.15, 0.2, "red"), (0, 0.3, 0.24, 0.42, "steel_bright"),
                            (1, 0.62, 0.15, 0.16, "blue_grey"), (2, 0.3, 0.18, 0.26, "steel")):
        m.cyl(mat, r, h, (x, 0.965, z), seg=20, bevel=0.015)
        for s in (-1, 1):
            m.box("steel_dark", (0.08, 0.02, 0.05), (x + s * (r + 0.03), 0.965 + h * 0.75, z))
    m.box("tile_white", (5.2, 1.25, 0.04), (0, 1.56, 0.02), bevel=0)
    q = [(-2.6, 2.2), (2.6, 2.2), (2.6, 2.42), (0.5, 3.3), (-0.5, 3.3), (-2.6, 2.42)]
    upright(m, "wall_panel_dark", q, 1.1, (0, 0, 0))
    m.box("orange_panel", (5.24, 0.1, 0.05), (0, 2.27, 1.1), bevel=0.01)
    m.box("lamp_warm", (4.4, 0.02, 0.12), (0, 2.19, 0.5), bevel=0, color=0.7)
    m.cyl("wall_panel_dark", 0.32, 2.6, (0, 3.2, 0.5), seg=18)
    m.rod("steel", (-2.4, 1.95, 0.1), (2.4, 1.95, 0.1), 0.012)
    for i in range(9):
        x = -2.2 + 0.55 * i
        m.rod("steel_bright", (x, 1.94, 0.12), (x, 1.62, 0.1), 0.008, seg=5)
        m.sphere("steel_bright", 0.05, (x, 1.6, 0.1), seg=8, rings=5) if i % 2 else m.box("steel_dark", (0.09, 0.14, 0.01), (x, 1.56, 0.1))
    m.collide((5.1, 0.95, 0.95), (0, 0.475, 0.475)).collide((5.2, 1.1, 1.1), (0, 2.75, 0.55))


@piece(far=100)
def bw_hooks(m):
    """Coat hooks by the door, a name over each. One is always kept free."""
    m.box("timber_dark", (3.0, 0.24, 0.04), (0, 1.86, 0.02), bevel=0.01)
    m.box("timber_dark", (3.0, 0.06, 0.3), (0, 2.2, 0.15), bevel=0.01)
    coats = ("#B5602F", "#4B6076", None, "#8A6A4C", "#4F7566", "#B8923A", "#6E3B2C")
    names = ("PHILIPPA", "TILDA", "YOU", "AGNES", "BEA", "CLARA", "ANYA")
    for i, (c, n) in enumerate(zip(coats, names)):
        x = -1.26 + 0.42 * i
        m.box("paint_white", (0.32, 0.09, 0.012), (x, 1.92, 0.045), rz(2 * math.sin(i * 3)), bevel=0.002)
        m.text("black", n, 0.045, (x, 1.899, 0.052), rz(2 * math.sin(i * 3)), 0.002)
        m.tube("steel_bright", [(x, 1.82, 0.04), (x, 1.78, 0.1), (x, 1.8, 0.14), (x, 1.84, 0.15)], 0.009, 5)
        if c:
            f = lambda u, v, x=x, i=i: (x + math.cos(u * 2 * math.pi) * (0.05 + 0.13 * v ** 0.6 + 0.02 * math.sin(u * 25 + i) * v), 1.8 - 0.95 * v,
                                        0.13 + math.sin(u * 2 * math.pi) * (0.03 + 0.07 * v ** 0.5))
            m.sheet("cloth", f, 24, 5, c, both=False)
        if i in (0, 1, 4, 5):
            m.sphere(("yellow", "white", "", "", "orange", "yellow")[i], 0.13, (x, 2.23, 0.15), seg=16, rings=8, half=True)
            m.box("steel_dark", (0.07, 0.06, 0.05), (x, 2.29, 0.28), bevel=0.01)
            m.box("lamp_warm", (0.05, 0.04, 0.01), (x, 2.29, 0.306), bevel=0)


QUILTS = (("#8A3A2C", "#C9B295", "#4B6076", "#B5602F"), ("#4F7566", "#C9C0AF", "#8A6A4C", "#2F5A5C"), ("#6E3B2C", "#D8D6D0", "#B8923A", "#4C5A66"))


def quilt(m, w, d, at, rot=I3, cols=QUILTS[0], cell=0.2, seed=0):
    rng = np.random.default_rng(seed)
    nx, nz = round(w / cell), round(d / cell)
    for i in range(nx):
        for j in range(nz):
            p = np.array([(i + 0.5) * w / nx - w / 2, 0.012 * rng.random(), (j + 0.5) * d / nz - d / 2])
            m.box("cloth", (w / nx, 0.05, d / nz), rot @ p + at, rot, bevel=0.012, color=cols[(i + 2 * j + rng.integers(2)) % 4])


def bunk(m, cols, seed):
    """Two beds in a timber box, one over the other, back to the wall at z=0. Head at -X."""
    for x in (-1.05, 1.05):
        for z in (0.06, 0.96):
            m.box("timber_dark", (0.09, 2.3, 0.09), (x, 1.15, z))
    m.box("timber", (2.1, 2.3, 0.03), (0, 1.15, 0.02), bevel=0, color=0.75)
    for y in (0.4, 1.5):
        m.box("timber", (2.1, 0.18, 0.05), (0, y, 0.97), bevel=0.01)
        m.box("timber_dark", (2.05, 0.06, 0.9), (0, y - 0.04, 0.5), bevel=0)
        m.box("linen", (1.98, 0.14, 0.84), (0, y + 0.06, 0.5), bevel=0.04)
        m.box("linen", (0.38, 0.12, 0.6), (-0.76, y + 0.18, 0.5), bevel=0.05)
        quilt(m, 1.4, 0.88, np.array([0.28, y + 0.145, 0.5]), cols=cols, seed=seed + int(y * 10))
        m.box("window_warm", (0.16, 0.06, 0.03), (-0.8, y + 0.62, 0.05), bevel=0.008)
    for k in range(4):
        m.rod("timber_pale", (0.62, 0.3 + 0.35 * k, 1.04), (0.98, 0.3 + 0.35 * k, 1.04), 0.018, seg=6)
    for x in (0.62, 0.98):
        m.rod("timber_pale", (x, 0, 1.06), (x, 1.85, 1.02), 0.02, seg=6)
    m.collide((2.2, 0.6, 1.0), (0, 0.3, 0.5)).collide((2.2, 0.3, 1.0), (0, 1.5, 0.5))


for _i in range(3):
    bunk(KIT.add(f"bw_bunk_{'abc'[_i]}", Mesh(), 80), QUILTS[_i], _i * 7)


@piece(far=80)
def bw_dresser(m):
    """Chest of drawers with a mirror and family clutter. Back at z=0."""
    m.box("timber", (1.2, 0.85, 0.48), (0, 0.45, 0.25), bevel=0.015)
    for i in range(3):
        m.box("timber_pale", (1.08, 0.23, 0.02), (0, 0.2 + 0.26 * i, 0.5), bevel=0.008)
        for x in (-0.3, 0.3):
            m.sphere("steel_bright", 0.02, (x, 0.2 + 0.26 * i, 0.52), seg=8, rings=5)
    m.box("timber_dark", (0.6, 0.8, 0.03), (0.1, 1.4, 0.03), bevel=0.01)
    m.box("glass_dark", (0.5, 0.7, 0.01), (0.1, 1.4, 0.05), bevel=0)
    m.box("timber_pale", (0.2, 0.16, 0.015), (-0.42, 0.97, 0.2), rx(-12))
    m.box("cloth", (0.16, 0.12, 0.01), (-0.42, 0.97, 0.211), rx(-12), bevel=0, color="#B7A48E")
    m.cyl("clay", 0.06, 0.12, (0.45, 0.88, 0.25), seg=12, r2=0.075)
    for i in range(7):
        q = ry(51 * i) @ rx(35)
        m.box("foliage", (0.03, 0.22, 0.006), np.array([0.45, 1.05, 0.25]) + q @ np.array([0, 0.05, 0]), q, bevel=0)
    m.collide((1.2, 0.9, 0.5), (0, 0.45, 0.25))


@piece(far=90)
def bw_rug(m):
    q = Mesh()
    quilt(q, 2.8, 1.8, np.zeros(3), cols=QUILTS[0], cell=0.35, seed=3)
    m.merge(q, (0, 0.012, 0), scale=(1, 0.25, 1))


@piece(far=100)
def bw_shelves(m):
    """Store shelving 2.4 m wide with jars, tins and boxes. Back at z=0."""
    rng = np.random.default_rng(12)
    for x in (-1.17, 0, 1.17):
        m.box("timber_dark", (0.06, 2.2, 0.42), (x, 1.1, 0.22), bevel=0)
    m.box("timber_dark", (2.4, 2.2, 0.02), (0, 1.1, 0.01), bevel=0)
    for j in range(5):
        y = 0.12 + 0.46 * j
        m.box("timber", (2.4, 0.04, 0.44), (0, y, 0.22), bevel=0)
        x = -1.1
        while x < 1.05 and j < 5:
            w, h = 0.12 + 0.16 * rng.random(), 0.14 + 0.2 * rng.random()
            c = ("#B5602F", "#4F7566", "#C9B295", "#4B6076", "#9A3B2C", "#B8923A", "#D8D6D0")[rng.integers(7)]
            if abs(x + w / 2) > 0.05 and rng.random() < 0.88:
                if rng.random() < 0.5:
                    m.cyl("skin_fruit", w * 0.42, h, (x + w / 2, y + 0.02, 0.26), seg=10, color=c)
                    m.cyl("steel", w * 0.43, 0.02, (x + w / 2, y + 0.02 + h, 0.26), seg=10)
                else:
                    m.box("skin_fruit", (w * 0.9, h, 0.28), (x + w / 2, y + 0.02 + h / 2, 0.25), ry(8 * rng.random() - 4), color=c)
            x += w + 0.02
    m.collide((2.4, 2.2, 0.46), (0, 1.1, 0.23))


@piece(far=100)
def bw_counter(m):
    """Shop counter, 3.2 m, with a till and scales. The customer stands on +Z."""
    m.box("sign_green", (3.2, 0.95, 0.6), (0, 0.475, 0), bevel=0.01, color=0.8)
    for i in range(8):
        m.box("sign_green", (0.38, 0.8, 0.02), (-1.4 + 0.4 * i, 0.47, 0.31), bevel=0.008, color=0.8 + 0.05 * (i % 4))
    m.box("timber_pale", (3.3, 0.05, 0.72), (0, 0.975, 0), bevel=0.012)
    m.box("steel_dark", (0.42, 0.3, 0.04), (-0.9, 1.2, -0.05), rx(-15), bevel=0.01)
    m.box("screen_lit", (0.37, 0.25, 0.01), (-0.9, 1.203, -0.026), rx(-15), bevel=0, color=0.5)
    m.box("steel", (0.32, 0.08, 0.26), (0.7, 1.04, 0), bevel=0.02)
    m.cyl("steel_bright", 0.16, 0.02, (0.7, 1.11, 0), seg=18)
    m.collide((3.3, 1.0, 0.72), (0, 0.5, 0))


@piece(far=140)
def bw_rail_4(m):
    """Narrow track along Z, low enough to step over."""
    for x in (-0.36, 0.36):
        m.box("rust", (0.05, 0.07, 4), (x, 0.075, 0), bevel=0)
        m.box("steel", (0.05, 0.008, 4), (x, 0.114, 0), bevel=0)
    for i in range(6):
        m.box("timber_dark", (1.05, 0.05, 0.16), (0, 0.03, -1.67 + 0.667 * i), bevel=0, color=0.7)


@piece(far=140)
def bw_cart(m):
    """Ore cart for bw_rail_4, full of rock."""
    pr = [(-0.55, 1.15), (-0.55, 0.75), (-0.35, 0.42), (0.35, 0.42), (0.55, 0.75), (0.55, 1.15)]
    upright(m, "yellow", pr[::-1], 1.6, (0, 0, -0.8), color=(0.8, 0.95, 0.8))
    m.box("rust", (1.2, 0.09, 1.7), (0, 1.15, 0), bevel=0.01)
    m.box("rust", (0.7, 0.14, 1.9), (0, 0.36, 0), bevel=0.01)
    for z in (-0.5, 0.5):
        for x in (-0.36, 0.36):
            m.rod("steel_dark", (x - 0.04, 0.29, z), (x + 0.04, 0.29, z), 0.17, seg=16, caps=True)
        m.rod("steel", (-0.36, 0.29, z), (0.36, 0.29, z), 0.03)
    rng = np.random.default_rng(2)
    for _ in range(26):
        p = (rng.uniform(-0.38, 0.38), 1.17 + 0.16 * rng.random(), rng.uniform(-0.62, 0.62))
        q = rz(rng.uniform(0, 90)) @ rx(rng.uniform(0, 90))
        amber = rng.random() < 0.15
        m.box("skin_fruit" if amber else STONE, 0.16 + 0.16 * rng.random(3), p, q, bevel=0.03, color="#C27A1E" if amber else GREY)
    m.collide((1.2, 1.35, 1.7), (0, 0.68, 0))


@piece(far=120)
def bw_rocks(m):
    """Heap of broken rock against a wall."""
    rng = np.random.default_rng(6)
    for _ in range(34):
        r = rng.random() ** 0.5
        a = rng.uniform(0, 2 * math.pi)
        s = (0.16 + 0.4 * rng.random()) * (1.2 - 0.6 * r)
        m.box(STONE, s * (0.7 + 0.6 * rng.random(3)), (0.95 * r * math.cos(a), 0.5 * (1 - r) + s * 0.2, 0.6 * r * math.sin(a)),
              rz(rng.uniform(0, 90)) @ rx(rng.uniform(0, 90)), bevel=0.05 * s, color=GREY * (0.8 + 0.3 * rng.random()))
    m.collide((1.6, 0.75, 1.0), (0, 0.37, 0))


@piece(far=120)
def bw_pump(m):
    """Old water pump, long out of use: a cast drum, flywheel and pipes. 2.4 m long."""
    m.box("concrete", (2.5, 0.2, 1.2), (0, 0.1, 0), bevel=0.03)
    m.cyl("sign_green", 0.45, 1.3, (-0.95, 0.75, 0), rz(-90), seg=24, bevel=0.06)
    for x in (-0.9, 0.3):
        m.cyl("rust", 0.5, 0.08, (x, 0.75, 0), rz(-90), seg=24)
    m.box("rust", (1.3, 0.3, 0.6), (-0.3, 0.32, 0), bevel=0.02)
    m.lathe("rust", [(0.52, -0.05), (0.62, -0.05), (0.62, 0.05), (0.52, 0.05), (0.52, -0.05)], (0.85, 0.85, 0), rz(-90), seg=32)
    for i in range(3):
        d = rx(60 * i) @ np.array([0, 0.55, 0])
        m.rod("rust", (0.85, 0.85 - d[1], -d[2]), (0.85, 0.85 + d[1], d[2]), 0.03)
    m.rod("steel", (0.3, 0.85, 0), (0.95, 0.85, 0), 0.05)
    m.tube("sign_green", smooth_path([(-0.5, 1.15, 0), (-0.5, 1.6, 0), (-0.5, 1.95, -0.2), (-0.5, 2.0, -0.9)], 5), 0.11, 12)
    m.cyl("steel_bright", 0.1, 0.05, (-0.1, 1.2, 0.18), rx(70), seg=16)
    m.collide((2.5, 1.4, 1.2), (0, 0.7, 0))


@piece(far=200)
def bw_fuel_post(m):
    """Fuel post for ships: hoses, a reel and a screen."""
    m.box("steel_dark", (1.5, 0.12, 1.1), (0, 0.06, 0), bevel=0.02)
    m.box("orange_panel", (1.2, 1.9, 0.7), (0, 1.05, 0), bevel=0.05)
    m.box("white_panel", (1.24, 0.3, 0.74), (0, 1.85, 0), bevel=0.03)
    m.text("black", "FUEL", 0.17, (0, 1.77, 0.371), depth=0.004)
    m.box("steel_dark", (0.6, 0.42, 0.05), (-0.2, 1.36, 0.35), rx(-8), bevel=0.01)
    m.box("screen_lit", (0.54, 0.36, 0.01), (-0.2, 1.363, 0.377), rx(-8), bevel=0, color=0.5)
    m.lathe("yellow", [(0.38, 0), (0.42, 0), (0.42, 0.05), (0.15, 0.05), (0.15, 0.2), (0.42, 0.2), (0.42, 0.25), (0.38, 0.25)], (0.62, 0.75, 0), rz(-90), seg=24)
    for k in range(4):
        m.lathe("rubber", [(0.33, -0.028), (0.36, 0), (0.33, 0.028)], (0.7 + 0.045 * k, 0.75, 0), rz(-90), seg=24)
    m.tube("rubber", smooth_path([(0.75, 0.42, 0.1), (0.9, 0.06, 0.7), (0.3, 0.05, 1.3), (-0.6, 0.05, 1.1), (-1.2, 0.05, 1.6)], 6), 0.04, 8)
    m.collide((1.5, 2.0, 1.1), (0, 1.0, 0))


@piece(far=200)
def bw_net_stack(m):
    """Crates under a cargo net, 3.6 m wide, lashed to the deck."""
    rng = np.random.default_rng(31)
    mats = ("green", "orange", "white", "teal", "timber_pale", "wall_panel")
    for j, n in ((0, 3), (1, 3), (2, 2)):
        for i in range(n):
            for k in range(2):
                m.box(mats[rng.integers(6)], (1.14, 1.1, 1.14), (-1.2 * (n - 1) / 2 + 1.2 * i, 0.58 + 1.14 * j, -0.6 + 1.2 * k),
                      ry(4 * rng.random() - 2), bevel=0.025, color=0.85 + 0.15 * rng.random())
    f = [(1.9, 0.02), (1.86, 2.3), (1.24, 3.48), (-1.24, 3.48), (-1.86, 2.3), (-1.9, 0.02)]
    for i in range(9):
        z = -1.2 + 0.3 * i
        for a, b in zip(f[:-1], f[1:]):
            m.beam("yellow", (*a, z), (*b, z), 0.03)
    for a, b in zip(f[:-1], f[1:]):
        for t in np.linspace(0, 1, 6)[:-1]:
            p = np.array(a) * (1 - t) + np.array(b) * t
            m.beam("yellow", (*p, -1.2), (*p, 1.2), 0.03)
    m.collide((3.8, 2.3, 2.44), (0, 1.15, 0)).collide((2.5, 1.2, 2.44), (0, 2.9, 0))


def _mushrooms(m, seed, caps, y0, w, d, n):
    rng = np.random.default_rng(seed)
    for _ in range(n):
        x, z, r = rng.uniform(-w / 2 + 0.08, w / 2 - 0.08), rng.uniform(-d / 2 + 0.06, d / 2 - 0.06), 0.05 + 0.06 * rng.random()
        h = r * (1.0 + 0.8 * rng.random())
        m.rod("linen", (x, y0, z), (x, y0 + h, z), r * 0.32, seg=5)
        m.lathe("skin_fruit", [(r, h - 0.01), (r * 0.8, h + r * 0.42), (0, h + r * 0.62)], (x, y0, z), seg=8, color=caps[rng.integers(len(caps))])


def _rack(m, seed, caps):
    """Growing rack 3.6 m wide and 0.9 m deep with four trays."""
    for x in (-1.75, 0, 1.75):
        for z in (-0.4, 0.4):
            m.box("timber_dark", (0.08, 2.3, 0.08), (x, 1.15, z), bevel=0)
    for j in range(4):
        y = 0.35 + 0.58 * j
        m.box("timber", (3.6, 0.05, 0.9), (0, y, 0), bevel=0)
        for z in (-0.44, 0.44):
            m.box("timber", (3.6, 0.16, 0.03), (0, y + 0.08, z), bevel=0)
        m.box("clay", (3.5, 0.1, 0.84), (0, y + 0.07, 0), bevel=0, color=(0.3, 0.22, 0.17))
        _mushrooms(m, seed + j, caps, y + 0.12, 3.4, 0.8, 46)
    m.collide((3.6, 2.3, 0.9), (0, 1.15, 0))


@piece(far=100)
def bw_rack_a(m):
    _rack(m, 50, ("#C9A27A", "#B5835A", "#D8C2A0"))


@piece(far=100)
def bw_rack_b(m):
    _rack(m, 60, ("#E4DDD2", "#D8CDBB", "#C9C0AF"))


@piece(far=100)
def bw_grow_log(m):
    """Hanging grow bag, 2.2 m long, with orange shelves of fungus. Its hook is at the origin."""
    m.rod("rubber", (0, 0, 0), (0, -0.6, 0), 0.02)
    m.cyl("cloth", 0.24, 2.2, (0, -2.8, 0), seg=14, bevel=0.06, color=(0.5, 0.42, 0.32))
    rng = np.random.default_rng(70)
    for i in range(34):
        a, y, r = rng.uniform(0, 360), rng.uniform(-2.7, -0.75), 0.08 + 0.12 * rng.random()
        m.lathe("skin_fruit", [(0, -0.03), (r, 0.0), (r * 0.7, 0.05), (0, 0.06)], ry(a) @ np.array([0.25, 0, 0]) + [0, y, 0], ry(a) @ rz(10), seg=9,
                color=("#D9793A", "#C9602B", "#E39A55")[i % 3])
    m.collide((0.55, 2.2, 0.55), (0, -1.7, 0))


def wheel(m, at, rot=rz(-90)):
    """Ribbed tyre 1.1 m across on its axle, which lies along X."""
    m.lathe("rubber", [(0.3, -0.19), (0.5, -0.2), (0.55, -0.12), (0.55, 0.12), (0.5, 0.2), (0.3, 0.19)], at, rot, seg=22)
    m.lathe("steel", [(0, -0.12), (0.12, -0.12), (0.14, -0.05), (0.3, -0.1), (0.3, 0.1), (0.14, 0.05), (0.12, 0.12), (0, 0.12)], at, rot, seg=18)
    for i in range(11):
        r = rot @ ry(360 / 11 * i)
        m.box("rubber", (0.06, 0.38, 0.16), np.asarray(at) + r @ np.array([0.55, 0, 0]), r, bevel=0)


@piece(far=200)
def bw_crawler(m):
    """Six-wheeled ground hauler, 5.6 m long, in for repairs. Front at -Z, wheels on y=0."""
    m.box("steel_dark", (1.7, 0.35, 5.2), (0, 0.85, 0), bevel=0.04)
    m.box("orange_panel", (2.1, 0.9, 1.9), (0, 1.45, 1.55), bevel=0.08)
    m.box("wall_panel", (2.1, 0.25, 1.5), (0, 1.15, -0.1), bevel=0.04)
    m.box("white_panel", (2.0, 1.0, 1.7), (0, 1.5, -1.75), bevel=0.1)
    m.box("glass_dark", (1.8, 0.7, 1.5), (0, 2.2, -1.65), bevel=0.08)
    m.box("white_panel", (2.0, 0.12, 1.75), (0, 2.6, -1.65), bevel=0.05)
    for x in (-0.92, 0.92):
        for z in (-2.42, -0.88):
            m.beam("white_panel", (x, 1.9, z), (x, 2.6, z * 0.98 - 0.03), 0.1)
        m.box("lamp_warm", (0.34, 0.16, 0.04), (x * 0.72, 1.5, -2.61), bevel=0.01, color=0.5)
        for z in (-1.8, 0, 1.8):
            wheel(m, (x * 1.32, 0.55, z))
    for i in range(3):
        m.rod("yellow", (-1, 1.95 + 0.3 * i, 0.55), (1, 1.95 + 0.3 * i, 0.55), 0.035)
    for x in (-1, 1):
        m.rod("yellow", (x, 1.3, 0.55), (x, 2.55, 0.55), 0.04)
    m.collide((2.7, 2.6, 5.4), (0, 1.3, 0))


@piece(far=150)
def bw_tyres(m):
    """Three tyres in a stack and one leaning on it."""
    for i in range(3):
        wheel(m, (0.03 * i, 0.2 + 0.4 * i, 0), ry(20 * i))
    wheel(m, (0.95, 0.52, 0), rz(-76))
    m.collide((1.7, 1.2, 1.1), (0.3, 0.6, 0))


@piece(far=150)
def bw_sickbed(m):
    """Clinic bed with a quilt, a drip and a monitor. Head at z=0, foot towards +Z."""
    m.box("white_panel", (1.0, 0.1, 2.05), (0, 0.5, 1.05), bevel=0.03)
    m.box("linen", (0.94, 0.14, 1.98), (0, 0.62, 1.05), bevel=0.05)
    m.box("linen", (0.62, 0.12, 0.36), (0, 0.74, 0.32), rx(14), bevel=0.05)
    m.box("blanket_blue", (1.02, 0.1, 1.2), (0, 0.67, 1.45), bevel=0.04)
    for x in (-0.44, 0.44):
        for z in (0.12, 1.98):
            m.rod("steel_bright", (x, 0, z), (x, 0.95 if z < 1 else 0.72, z), 0.022)
        m.rod("steel_bright", (x * 1.12, 0.86, 0.5), (x * 1.12, 0.86, 1.3), 0.018)
    m.rod("steel_bright", (-0.44, 0.95, 0.12), (0.44, 0.95, 0.12), 0.022)
    m.rod("steel_bright", (0.72, 0, 0.15), (0.72, 1.9, 0.15), 0.018)
    m.box("linen", (0.16, 0.26, 0.05), (0.72, 1.72, 0.2), bevel=0.02, color=(0.9, 0.7, 0.5))
    m.tube("rubber", smooth_path([(0.72, 1.58, 0.2), (0.68, 1.1, 0.3), (0.4, 0.78, 0.9)], 5), 0.006, 4)
    m.box("steel_dark", (0.42, 0.32, 0.06), (-0.75, 1.35, 0.1), ry(18), bevel=0.012)
    m.box("glass_dark", (0.37, 0.27, 0.01), (-0.74, 1.35, 0.135), ry(18), bevel=0)
    m.tube("lamp_green", [(-0.9 + 0.032 * i, 1.35 + (0.08 if i == 5 else -0.05 if i == 6 else 0), 0.195 - 0.0104 * i) for i in range(11)], 0.004, 3)
    m.rod("steel_bright", (-0.75, 0, 0.06), (-0.75, 1.3, 0.06), 0.02)
    m.collide((1.05, 0.9, 2.1), (0, 0.45, 1.05))


@piece(far=100)
def bw_curtain(m):
    """Clinic curtain on a rail, 2.4 m long along X."""
    m.rod("steel_bright", (-1.2, 2.2, 0), (1.2, 2.2, 0), 0.02)
    for x in (-1.2, 1.2):
        m.rod("steel_bright", (x, 0, 0), (x, 2.2, 0), 0.02)
    m.sheet("cloth", lambda u, v: np.array([-1.15 + 2.3 * u, 0.25 + 1.92 * v, 0.06 * math.sin(u * 50) * (1.2 - 0.6 * v)]), 60, 3, "#7F9C94")
    m.collide((2.4, 2.2, 0.2), (0, 1.1, 0))


@piece(far=100)
def bw_theatre(m):
    """Operating table under a jointed lamp that hangs from 3.6 m."""
    m.box("steel_dark", (0.5, 0.75, 0.9), (0, 0.4, 0), bevel=0.06)
    m.box("steel_bright", (0.75, 0.08, 2.0), (0, 0.84, 0), bevel=0.03)
    m.box("sign_green", (0.68, 0.08, 1.92), (0, 0.91, 0), bevel=0.03)
    m.rod("white_panel", (0.9, 3.7, 0), (0.9, 2.9, 0), 0.05)
    m.rod("white_panel", (0.9, 2.9, 0), (0.0, 2.35, 0.1), 0.04)
    m.lathe("white_panel", [(0.1, 0.16), (0.46, 0.06), (0.5, 0), (0.44, 0)], (0, 2.2, 0.1), seg=28)
    m.cyl("lamp_cool", 0.43, 0.01, (0, 2.2, 0.1), seg=28, color=0.6)
    m.box("steel_bright", (0.5, 0.04, 0.9), (1.2, 0.9, 0.2), bevel=0.01)
    for x in (1.0, 1.4):
        for z in (-0.2, 0.6):
            m.rod("steel_bright", (x, 0, z), (x, 0.9, z), 0.015)
    m.collide((0.8, 0.95, 2.0), (0, 0.475, 0)).collide((0.5, 0.9, 0.9), (1.2, 0.45, 0.2))


def sign(text, w=None, size=0.17, mat="timber_pale", ink="black"):
    """Painted board, centred on the origin, facing +Z."""
    m = Mesh()
    w = w or 0.62 * size * len(text) + 0.35
    m.box(mat, (w, size * 2.1, 0.035), (0, 0, 0.018), bevel=0.01)
    for x in (-w / 2 + 0.06, w / 2 - 0.06):
        m.cyl("steel_bright", 0.014, 0.012, (x, 0, 0.034), rx(90), seg=8)
    m.text(ink, text, size, (0, -size / 2, 0.036), depth=0.003, font=SERIF, track=0.05)
    return m

