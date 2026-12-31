"""The lampstone cutting: a small open mine on the empty shelf between pad 2's walkway and the canyon wall.

A railed path leads to a flat yard with rock on three sides. `seam_1` to `seam_10` are points on the rock,
1 m up, whose yaw is the way out of the rock (0 is -Z, 90 is -X). The game draws the seams themselves.
"""
import math

import numpy as np

from ..kit.mesh import Mesh, rx, ry, rz
from .canyon import noise
from .port import WALK, way_in

X0, X1, Z0, Z1 = 44.0, 68.0, 43.0, 65.0   # the yard's floor
TURN = 3.0                                 # radius of its two inner corners
TOE = 0.35                                 # the solid boxes stand this far in front of the mean rock face
SEAMS = [("s", 50.0), ("s", 55.5), ("s", 61.0), ("e", 47.25), ("e", 51.75), ("e", 56.25), ("e", 60.75), ("n", 61.0), ("n", 55.5), ("n", 50.0)]


def line():
    """The foot of the rock, from the south-west end round to the north-west: points, ways out of the rock."""
    P, N = [], []
    for x in np.arange(36.0, X1 - TURN, 0.8):
        P.append((x, Z0)), N.append((0, 1))
    for a in np.linspace(0, 90, 7):
        c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
        P.append((X1 - TURN + TURN * s, Z0 + TURN - TURN * c)), N.append((-s, c))
    for z in np.arange(Z0 + TURN + 0.8, Z1 - TURN, 0.8):
        P.append((X1, z)), N.append((-1, 0))
    for a in np.linspace(0, 90, 7):
        c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
        P.append((X1 - TURN + TURN * c, Z1 - TURN + TURN * s)), N.append((-c, -s))
    for x in np.arange(X1 - TURN - 0.8, 36.0, -0.8):
        P.append((x, Z1)), N.append((0, -1))
    return np.array(P, float), np.array(N, float)


def _beds():
    """Layers from the floor (0) to the top (1): (low, high, how far it stands out). Hard ones stand out."""
    g, out, y = np.random.default_rng(12), [], 0.0
    while y < 1:
        h = (0.05 + 0.13 * g.random()) if len(out) % 2 == 0 else (0.02 + 0.035 * g.random())
        out.append((y, min(1.0, y + h), (0.25 + 0.75 * g.random()) if len(out) % 2 == 0 else -0.5 - 0.5 * g.random()))
        y += h
    return out


BEDS = _beds()


def top(x, z):
    rise = np.clip((x - 36) / 26, 0, 1)
    return 0.4 + 12.5 * rise ** 0.8 + 1.6 * noise(x / 7, x * 0 + 2.2, z / 7) * rise


def face(x, z, y, bed):
    """How far the rock stands out from its foot line at a height. Gentle where people reach it."""
    lumps = noise(x / 5.5, y / 6, z / 5.5 + 11)
    blocks = noise(np.floor(x / 2.3) * 1.7 + bed * 5, bed * 3.0, np.floor(z / 2.3) * 1.7)    # jointed into blocks
    high = np.clip((y - 1.8) / 2, 0, 1)
    low = np.clip(0.13 * bed + 0.1 * lumps + 0.08 * blocks, -0.3, 0.3)
    return low + high * (0.4 * bed + 1.1 * lumps + 0.45 * blocks) - 0.3 * np.maximum(y - 1.8, 0)


def rows(x, z):
    """The face from the floor up: heights and how far out, each (rows, points)."""
    t = [(q, o) for lo, hi, o in BEDS for q in (lo + 0.004, hi - 0.004)]
    y = np.array([q for q, _ in t])[:, None] * top(x, z)
    return y, np.array([face(x, z, h, o) for h, (_, o) in zip(y, t)])


def rock(m):
    P, N = line()
    x, z = P.T
    rise, tall = np.clip((x - 36) / 26, 0, 1), top(x, z)
    east = np.clip(-N[:, 0], 0, 1)                              # 1 where the wall behind is the canyon's
    wide = np.where(N[:, 1] > 0, 9.0, 15.0) * (1 - east) + 27.0 * east
    Y, F = rows(x, z)
    R = [(P[:, 0] + N[:, 0] * F[0], x * 0 - 5.0, P[:, 1] + N[:, 1] * F[0])]
    R += [(P[:, 0] + N[:, 0] * f, y, P[:, 1] + N[:, 1] * f) for y, f in zip(Y, F)]
    lean = -F[-1]
    for t in (0.06, 0.14, 0.3, 0.45, 0.6, 0.75, 0.88, 1.0):
        out = lean + (wide - lean) * t
        hill = tall * (1 + 0.55 * east * min(1, t * 1.6)) + 1.6 * noise(x / 6, x * 0 + 9 * t, z / 6) * rise
        fall = (np.clip((t - 0.3) / 0.7, 0, 1) ** 1.4) * (1 - east)
        ledge = 0.6 * (np.round(fall * 5) / 5 - fall)           # steps down the back
        y = hill * (1 - fall - ledge) - 5.0 * fall
        R.append((P[:, 0] - N[:, 0] * out, y, P[:, 1] - N[:, 1] * out))
    G = np.array(R).transpose(2, 0, 1)                          # along, up, xyz
    c, n = G.shape[1], len(P)
    band = 0.80 + 0.16 * noise(G[..., 0] / 4, G[..., 1] / 3, G[..., 2] / 4)
    hard = np.array([0.0] + [o for *_, o in BEDS for _ in (0, 1)] + [0.2] * 8)
    band = np.clip((band + 0.16 * hard) * np.clip(0.66 + G[..., 1] / 6, 0.6, 1), 0.3, 1.1)   # dustier at the foot
    # each facet has its own flat normal, as broken rock does
    i, j = np.meshgrid(np.arange(n - 1), np.arange(c - 1), indexing="ij")
    q = np.stack([G[i, j], G[i, j + 1], G[i + 1, j + 1], G[i + 1, j]], 2).reshape(-1, 4, 3)
    u = np.stack([band[i, j], band[i, j + 1], band[i + 1, j + 1], band[i + 1, j]], 2).reshape(-1, 4)
    nrm = np.cross(q[:, 2] - q[:, 0], q[:, 1] - q[:, 3])
    nrm /= np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1e-9)
    mid = np.repeat(N[:-1], c - 1, 0)
    if (nrm[:, 0] * mid[:, 0] + nrm[:, 2] * mid[:, 1] + nrm[:, 1]).sum() < 0:
        nrm = -nrm
    along = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))])
    up = np.concatenate([np.zeros((n, 1)), np.cumsum(np.linalg.norm(np.diff(G, axis=1), axis=2), 1)], 1)
    A = np.repeat(along[:, None], c, 1)
    uv = np.stack([np.stack([A[a, b], -up[a, b]], -1) for a, b in ((i, j), (i, j + 1), (i + 1, j + 1), (i + 1, j))], 2).reshape(-1, 2)
    k = 4 * np.arange(len(q))
    m.add("rock", q.reshape(-1, 3), np.repeat(nrm, 4, 0), uv, np.vstack([np.column_stack([k, k + 1, k + 2]), np.column_stack([k, k + 2, k + 3])]),
          np.stack([u, u * 0.97, u * 0.93], 2).reshape(-1, 3))


def boulders(m):
    """Broken rock where no seam is: in the inner corners and by the rails."""
    g = np.random.default_rng(5)
    for cx, cz, k, r in ((X1 - 1.9, Z0 + 1.9, 9, 1.3), (X1 - 1.9, Z1 - 1.9, 8, 1.3), (X0 + 1.6, Z0 + 4.6, 5, 0.8)):
        for _ in range(k):
            s = 0.25 + 0.6 * g.random() ** 2
            at = (cx + r * (g.random() * 2 - 1), s * 0.3, cz + r * (g.random() * 2 - 1))
            m.box("rock", (s * 1.5, s, s * 1.2), at, ry(360 * g.random()) @ rx(30 * g.random() - 15) @ rz(30 * g.random() - 15), bevel=s * 0.2, color=0.6 + 0.3 * g.random())
        m.collide((2 * r, 0.9, 2 * r), (cx, 0.45, cz))


def add(p):
    m = Mesh()
    rock(m)
    boulders(m)
    p.own_mesh("cutting_rock", m)
    a, b = way_in()
    zc, w = (a + b) / 2, b - a
    f = Mesh()
    # the path stands on legs, as the shelf falls away towards the drop
    f.box("grating", (X0 - WALK[1] - 0.1, 0.04, w), ((WALK[1] + 0.1 + X0) / 2, -0.02, zc), bevel=0)
    for z in (a, b):
        f.box("steel_dark", (X0 - WALK[1], 0.4, 0.2), ((WALK[1] + X0) / 2, -0.24, z), bevel=0)
    for x in np.arange(WALK[1] + 3.5, X0, 4.0):
        f.box("steel_dark", (0.16, 0.2, w), (x, -0.16, zc), bevel=0)
        for z in (a, b):
            f.beam("rust", (x, -0.3, z), (x, -4.5, z), 0.2)
    p.collide((X0 - WALK[1] + 0.2, 0.5, w), ((X0 + WALK[1]) / 2, -0.25, zc))
    # the yard: dusty trodden rock behind a concrete kerb
    f.box("rock", (X1 - X0 + 2, 5.0, Z1 - Z0 + 2), ((X0 + X1) / 2 + 1, -2.5, (Z0 + Z1) / 2), bevel=0, color=0.72)
    f.box("concrete", (0.5, 5.2, Z1 - Z0 + 2), (X0 + 0.1, -2.595, (Z0 + Z1) / 2), bevel=0, color=0.8)
    f.box("yellow", (0.12, 0.006, w), (X0 + 0.5, 0.004, zc), bevel=0)
    p.collide((X1 - X0 + 2, 1.0, Z1 - Z0 + 2), ((X0 + X1) / 2 + 1, -0.5, (Z0 + Z1) / 2))
    # the way in
    for z in (a - 0.1, b + 0.1):
        f.beam("timber_dark", (X0 + 0.2, 0, z), (X0 + 0.2, 3.5, z), 0.2)
        p.collide((0.2, 3.5, 0.2), (X0 + 0.2, 1.75, z))
    f.box("timber_dark", (0.12, 0.75, w + 0.9), (X0 + 0.2, 3.35, zc), bevel=0.01)
    f.text("paint_white", "LAMPSTONE CUTTING", 0.3, (X0 + 0.13, 3.2, zc), ry(-90))
    p.own_mesh("cutting_yard", f)
    k = max(1, round((X0 - WALK[1]) / 3.87))
    for i in range(k):
        for z, yaw in ((a, 0), (b, 180)):
            p.put("pt_rail", (WALK[1] + (X0 - WALK[1]) * (i + 0.5) / k, 0, z), yaw=yaw, scale=((X0 - WALK[1]) / k / 3.87, 1, 1))
    for z0, z1 in ((Z0, a), (b, Z1)):
        k = max(1, round((z1 - z0) / 3.87))
        for i in range(k):
            p.put("pt_rail", (X0 + 0.2, 0, z0 + (z1 - z0) * (i + 0.5) / k), yaw=90, scale=((z1 - z0) / k / 3.87, 1, 1))
    # solid rock: straight sides, and a slanted box across each inner corner
    H, T = 6.0, 2.0
    for z, s in ((Z0, 1), (Z1, -1)):
        p.collide((X1 - X0 + 2, H, T), ((X0 + X1) / 2 + 1, H / 2, z + s * (TOE - T / 2)))
        d = TURN * (1 - math.sqrt(0.5))
        p.collide((TURN * 1.6, H, T), (X1 - d - s * 0 + (T / 2 - TOE) * math.sqrt(0.5), H / 2, z + s * (d - (T / 2 - TOE) * math.sqrt(0.5))), ry(45 * s))
    p.collide((T, H, Z1 - Z0 + 2), (X1 - TOE + T / 2, H / 2, (Z0 + Z1) / 2))
    for i, (side, u) in enumerate(SEAMS):
        x, z, nx, nz, yaw = {"s": (u, Z0, 0, 1, 180), "n": (u, Z1, 0, -1, 0), "e": (X1, u, -1, 0, 90)}[side]
        h, f_out = rows(np.array([x]), np.array([z]))
        out = float(np.interp(1.0, h[:, 0], f_out[:, 0]))
        p.point(f"seam_{i + 1}", "seam", (x + nx * out, 1.0, z + nz * out), 2.0, yaw)
    # what the diggers left about, clear of the 3 m in front of every seam
    for z, yaw in ((a - 1.2, 0), (b + 1.2, 180)):
        p.put("pt_mast", (X0 + 1.2, 0, z), yaw=90)
        p.light((X0 + 2.5, 7.4, z), "#FFC98A", 2.4, 20, far=250)
    p.put("pr_crate_orange", (X0 + 1.4, 0, Z0 + 2.2), yaw=8)
    p.put("pr_crate_green", (X0 + 1.4, 0, Z1 - 2.4), yaw=-6)
    p.put("pr_drum", (X0 + 1.1, 0, Z1 - 4.0))
    p.put("pr_bench", (X0 + 1.3, 0, b + 4.4), yaw=90)
    p.view("cutting", (46.0, 1.7, zc), (66, 2.0, zc + 1.5), 75)
