"""The lampstone cutting: a small open mine on the empty shelf between pad 2's walkway and the canyon wall.

A railed path leads to a flat yard with rock on three sides. `seam_1` to `seam_10` are points on the rock,
1 m up, whose yaw is the way out of the rock (0 is -Z, 90 is -X). The game draws the seams themselves.
"""
import math

import numpy as np

from ..kit.mesh import I3, Mesh, rx, ry, rz
from ..kit.stone import heap
from . import goods as VG
from .canyon import noise
from .port import WALK, way_in

X0, X1, Z0, Z1 = 44.0, 68.0, 43.0, 65.0   # the yard's floor
TURN = 3.0                                 # radius of its two inner corners
TOE = 0.1                                  # the solid boxes stand this far in front of the mean rock face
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
    # beds lie level on every face, and each facet is measured along itself: where the rows fan out round a corner, one
    # length for all of them drew the grit out into lines like the grain of wood
    flat = np.stack([-nrm[:, 2], nrm[:, 0]], 1)
    flat /= np.maximum(np.linalg.norm(flat, axis=1, keepdims=True), 1e-6)
    uv = np.stack([(q[:, :, [0, 2]] * flat[:, None]).sum(2), -q[:, :, 1]], 2)
    lies = nrm[:, 1] > 0.72  # tops and gentle slopes carry dust, seen from above
    for mat, on, st in (("strata_near", ~lies, uv), ("dust", lies, q[..., [0, 2]])):
        k = 4 * np.arange(on.sum())
        m.add(mat, q[on].reshape(-1, 3), np.repeat(nrm[on], 4, 0), st[on].reshape(-1, 2),
              np.vstack([np.column_stack([k, k + 1, k + 2]), np.column_stack([k, k + 2, k + 3])]), np.stack([u, u * 0.97, u * 0.93], 2)[on].reshape(-1, 3))


def boulders(m):
    """Broken rock where no seam is: in the inner corners and by the rails."""
    g = np.random.default_rng(5)
    for cx, cz, k, r in ((X1 - 1.9, Z0 + 1.9, 9, 1.3), (X1 - 1.9, Z1 - 1.9, 8, 1.3), (X0 + 1.6, Z0 + 4.6, 5, 0.8)):
        for _ in range(k):
            s = 0.25 + 0.6 * g.random() ** 2
            at = (cx + r * (g.random() * 2 - 1), s * 0.3, cz + r * (g.random() * 2 - 1))
            m.box("rock", (s * 1.5, s, s * 1.2), at, ry(360 * g.random()) @ rx(30 * g.random() - 15) @ rz(30 * g.random() - 15), bevel=s * 0.2, color=0.6 + 0.3 * g.random())
        m.collide((2 * r, 0.9, 2 * r), (cx, 0.45, cz))


RED = (1.0, 0.72, 0.55)  # Vantry's rock, over the grey of the broken stone


def stones(m, at, w, d, n, seed, lit=0.15, s=0.16, gem="pane_amber"):
    """A load of broken rock, w x d, with a few pieces of raw lampstone in it, or of ore."""
    at, ore = np.asarray(at, float), gem == "ore"
    tint = (1.0, 1.0, 1.0) if ore else RED
    m.box("stone", (w, 0.04, d), at, bevel=0, color=np.array(tint) * 0.45)
    heap(m, at + [0, 0.01, 0], w * 0.46, d * 0.46, n, s * 1.35, seed, ore=0.55 if ore else lit, ore_mat=gem, tint=tint, inside=(w / 2, d / 2), solid=False)


def pick(m, at, rot):
    """Miner's pick, 0.95 m, standing on the end of its handle."""
    b, t = Mesh(), Mesh()
    t.tube("timber_pale", [(0, 0, 0), (0, 0.5, 0.004), (0, 0.93, 0)], 0.017, 8)
    b.box("steel_dark", (0.07, 0.06, 0.05), (0, 0.9, 0), bevel=0.01)
    for s in (-1, 1):
        a = [np.array([s * x, y, 0]) for x, y in ((0.02, 0.905), (0.14, 0.9), (0.25, 0.865), (0.33, 0.81))]
        for i, r in enumerate((0.02, 0.016, 0.011)):
            b.beam("steel_dark", a[i], a[i + 1], 2 * r)
    b.merge(VG.grain(t))
    m.merge(b, at, rot)


def shovel(m, at, rot):
    """Round-mouthed shovel standing on its blade, 1.2 m."""
    b, t = Mesh(), Mesh()
    t.tube("timber_pale", [(0, 0.27, 0), (0, 0.7, 0.012), (0, 1.12, 0)], 0.016, 8)
    t.tube("timber_dark", [(-0.06, 1.18, 0), (0.06, 1.18, 0)], 0.014, 8)
    for s in (-1, 1):
        b.rod("steel_dark", (0, 1.1, 0), (s * 0.055, 1.18, 0), 0.008, 6)
    b.rod("steel", (0, 0.24, 0), (0, 0.42, 0.004), 0.02, 8, True)
    f = lambda u, v: ((0.115 if v > 0.45 else 0.115 * math.sqrt(max(0, 1 - ((0.45 - v) / 0.45) ** 2))) * (2 * u - 1), 0.28 * v, 0.03 * (2 * u - 1) ** 2 - 0.02)
    b.sheet("steel", f, 8, 9)
    b.merge(VG.grain(t))
    m.merge(b, at, rot)


def tools(m, at, rot):
    """A trestle with picks and shovels leaning on both sides, helmets on its top rail."""
    b, t = Mesh(), Mesh()
    for s in (-1, 1):
        for e in (-1, 1):
            t.beam("timber_dark", (s * 0.95, 0, e * 0.36), (s * 0.95, 1.02, e * 0.03), 0.08)
        t.beam("timber_dark", (s * 0.95, 0.3, -0.27), (s * 0.95, 0.3, 0.27), 0.06)
    b.box("timber_dark", (2.2, 0.09, 0.12), (0, 1.02, 0), bevel=0.01)
    for i, x in enumerate((-0.72, -0.36, 0.0, 0.36, 0.72)):
        (pick if i % 2 == 0 else shovel)(b, (x, 0.02, 0.4), rx(-20) @ ry(8 * (i % 3 - 1)))
    for i, x in enumerate((-0.5, 0.05, 0.6)):
        (shovel if i % 2 == 0 else pick)(b, (x, 0.02, -0.4), ry(180) @ rx(-20))
    for x, c in ((-0.7, "#D9A32E"), (0.5, "#D9A32E"), (0.86, "#C9C2B2")):
        h = Mesh()
        h.lathe(VG.G, [(0.15, 0), (0.152, 0.008), (0.125, 0.014), (0.122, 0.06), (0.1, 0.11), (0.055, 0.14), (0, 0.147)], seg=18, color=c, crease=50)
        h.box("black", (0.07, 0.05, 0.03), (0, 0.075, 0.122), rx(-12), bevel=0.008)
        h.lathe("lamp_warm", [(0.02, 0), (0, 0.002)], (0, 0.078, 0.139), rx(78), 10)
        b.merge(h, (x, 1.065, 0), ry(25 * x))
    b.collide((2.2, 1.1, 0.9), (0, 0.55, 0))
    b.merge(VG.grain(t))
    m.merge(b, at, rot)


def barrow(m, at, rot):
    """Wheelbarrow of broken rock."""
    b = Mesh()
    lo, hi = [(-0.2, 0.36, -0.3), (0.2, 0.36, -0.3), (0.2, 0.36, 0.28), (-0.2, 0.36, 0.28)], [(-0.33, 0.68, -0.42), (0.33, 0.68, -0.42), (0.33, 0.62, 0.52), (-0.33, 0.62, 0.52)]
    L, H = np.array(lo), np.array(hi)
    b.sheet("steel_dark", lambda u, v: tuple(L[0] * (1 - u) * (1 - v) + L[1] * u * (1 - v) + L[2] * u * v + L[3] * (1 - u) * v), 1, 1)
    for i in range(4):
        j = (i + 1) % 4
        b.sheet("green", lambda u, v: tuple((L[i] * (1 - u) + L[j] * u) * (1 - v) + (H[i] * (1 - u) + H[j] * u) * v), 2, 2)
        b.rod("steel", H[i], H[j], 0.012, 6)
    for s in (-1, 1):
        b.tube("steel_dark", [(s * 0.05, 0.2, 0.72), (s * 0.16, 0.33, 0.35), (s * 0.24, 0.36, -0.3), (s * 0.28, 0.6, -0.95)], 0.017, 7)
        b.tube("rubber", [(s * 0.271, 0.55, -0.82), (s * 0.282, 0.61, -0.97)], 0.023, 8)
        b.tube("steel_dark", [(s * 0.22, 0.36, -0.1), (s * 0.24, 0.02, -0.28), (s * 0.24, 0.02, -0.4), (s * 0.24, 0.36, -0.42)], 0.013, 6)
    VG.torus(b, "rubber", 0.155, 0.045, (0, 0.2, 0.72), rz(90), 20, 8)
    b.cyl("steel", 0.12, 0.03, (0, 0.2, 0.72), rz(90), seg=16)
    b.rod("steel", (-0.07, 0.2, 0.72), (0.07, 0.2, 0.72), 0.012, 6)
    stones(b, (0, 0.5, 0.02), 0.52, 0.72, 34, 4, 0.12, 0.13)
    b.collide((0.7, 0.75, 1.3), (0, 0.375, 0))
    m.merge(b, at, rot)


def track(m, x0, x1, z):
    """A short tramway to the east face with a loaded ore tub on it."""
    t = Mesh()
    g = np.random.default_rng(9)
    for x in np.arange(x0, x1, 0.62):
        m.box("timber_dark", (0.17, 0.07, 1.05), (x, 0.015, z + 0.03 * g.random()), ry(5 * g.random() - 2.5), bevel=0.012, color=0.7 + 0.3 * g.random())
    for s in (-1, 1):
        m.box("rust", (x1 - x0, 0.012, 0.07), ((x0 + x1) / 2, 0.056, z + s * 0.31), bevel=0)
        m.box("steel", (x1 - x0, 0.05, 0.03), ((x0 + x1) / 2, 0.08, z + s * 0.31), bevel=0.004)
    for x, d in ((x0, 1), (x1, -1)):                      # a timber stop at each end
        for s in (-1, 1):
            t.beam("timber", (x, 0, z + s * 0.36), (x, 0.62, z + s * 0.36), 0.13)
            t.beam("timber", (x - d * 0.5, 0, z + s * 0.36), (x, 0.5, z + s * 0.36), 0.09)
        m.box("timber", (0.14, 0.2, 1.0), (x + d * 0.08, 0.5, z), bevel=0.012)
        m.collide((0.4, 0.65, 1.0), (x - d * 0.1, 0.325, z))
    m.merge(VG.grain(t))
    tub(m, ((x0 + x1) / 2 - 2.5, 0.105, z))


def tub(m, at, gem="pane_amber"):
    """Steel ore tub, 1.5 m long, riveted, on four flanged wheels."""
    b = Mesh()
    out = [(-0.66, 0.42), (-0.42, 0.32), (0.42, 0.32), (0.66, 0.42), (0.75, 1.02), (-0.75, 1.02)]
    for s in (-1, 1):
        VG.flat(b, "rust", out if s > 0 else out, 0.025, (0, 0, s * 0.42 - (0.025 if s < 0 else 0)))
        for x, y in [(-0.6 + 0.2 * i, 0.94) for i in range(7)] + [(-0.36 + 0.18 * i, 0.38) for i in range(5)]:
            b.sphere("steel_dark", 0.014, (x, y, s * 0.447), 6, 4)
        b.box("steel_dark", (0.06, 0.62, 0.03), (0, 0.67, s * 0.455), bevel=0.004)
    for i in range(6):
        if i == 4:
            continue                                     # open top
        p, q = np.array(out[i]), np.array(out[(i + 1) % 6])
        c, l = (p + q) / 2, np.linalg.norm(q - p)
        b.box("rust", (l, 0.025, 0.86), (c[0], c[1], 0), rz(math.degrees(math.atan2(q[1] - p[1], q[0] - p[0]))), bevel=0, color=0.85)
    for a, c in (((-0.77, -0.45), (0.77, -0.45)), ((0.77, -0.45), (0.77, 0.45)), ((0.77, 0.45), (-0.77, 0.45)), ((-0.77, 0.45), (-0.77, -0.45))):
        b.beam("steel_dark", (a[0], 1.02, a[1]), (c[0], 1.02, c[1]), 0.05)
    for s in (-1, 1):
        b.box("steel_dark", (1.3, 0.1, 0.06), (0, 0.265, s * 0.22), bevel=0.006)
        b.box("steel_dark", (0.06, 0.08, 0.5), (s * 0.62, 0.265, 0), bevel=0.006)  # cross piece with the coupling ring
        b.beam("steel_dark", (s * 0.62, 0.25, 0), (s * 0.69, 0.25, 0), 0.03)
        VG.torus(b, "steel", 0.05, 0.013, (s * 0.72, 0.25, 0), rx(90), 14, 6)
        for x in (-0.38, 0.38):
            b.lathe("steel", [(0, -0.03), (0.17, -0.03), (0.17, -0.012), (0.14, -0.008), (0.135, 0.035), (0.11, 0.04), (0.1, 0.018), (0.04, 0.02), (0.035, 0.05), (0, 0.052)],
                    (x, 0.135, s * 0.31), rx(90 * s), 20)
    for x in (-0.38, 0.38):
        b.rod("steel_dark", (x, 0.135, -0.3), (x, 0.135, 0.3), 0.022, 8)
    stones(b, (0, 0.86, 0), 1.36, 0.8, 80, 6, 0.1, 0.2, gem)
    b.collide((1.55, 1.05, 0.95), (0, 0.55, 0))
    m.merge(b, at)


def shelter(m, at):
    """Canvas roof on four poles over the sorting table: sieve, scale, tray of cut lampstone, sacks, lantern."""
    t = Mesh()
    b, g = Mesh(), np.random.default_rng(21)
    W, D = 2.9, 3.8
    for sx in (-1, 1):
        for sz in (-1, 1):
            h = 2.75 if sx < 0 else 2.3
            t.rod("timber_dark", (sx * W / 2, 0, sz * D / 2), (sx * W / 2, h, sz * D / 2), 0.05, 9)
            b.collide((0.14, 2.3, 0.14), (sx * W / 2, 1.15, sz * D / 2))
            b.rod("cloth", (sx * W / 2, h - 0.03, sz * D / 2), (sx * (W / 2 + 0.75), 0.02, sz * (D / 2 + 0.55)), 0.007, 5)
            b.rod("steel_dark", (sx * (W / 2 + 0.74), 0.12, sz * (D / 2 + 0.54)), (sx * (W / 2 + 0.78), -0.05, sz * (D / 2 + 0.57)), 0.014, 6, True)
    for sx, h in ((-1, 2.71), (1, 2.26)):
        t.rod("timber_dark", (sx * W / 2, h, -D / 2 - 0.1), (sx * W / 2, h, D / 2 + 0.1), 0.04, 8, True)
    roof = lambda u, v: ((W + 0.4) * (v - 0.5), 2.545 - 0.45 * (v - 0.5) * (W + 0.4) / W - 0.13 * math.sin(math.pi * v) * (0.5 + 0.5 * math.sin(math.pi * u)) + 0.02 * math.sin(13 * u + 5 * v), (D + 0.4) * (u - 0.5))
    b.sheet("cloth", roof, 18, 10, "#A9885A")
    for v, s in ((0.0, -1), (1.0, 1)):                      # loose edges
        b.sheet("cloth", lambda u, w: tuple(np.add(roof(u, v), (s * 0.03 * w, -(0.17 + 0.03 * math.sin(28 * u)) * w, 0))), 36, 2, "#94744A")
    # table along Z
    T, y = 2.7, 0.9
    for i in range(4):
        VG.plank(b, "timber", (T, 0.045, 0.21), (-0.33 + 0.22 * i, y - 0.0225, 0), ry(90), seed=i)
    for sx in (-1, 1):
        for sz in (-1, 1):
            b.box("timber_dark", (0.09, y - 0.045, 0.09), (sx * 0.34, (y - 0.045) / 2, sz * (T / 2 - 0.15)), bevel=0.008)
        b.box("timber_dark", (0.04, 0.1, T - 0.3), (sx * 0.34, y - 0.1, 0), bevel=0.006)
    b.collide((0.95, 0.92, T + 0.05), (0, 0.46, 0))
    # sieve with rock in it
    for r0, r1, y0, y1 in ((0.27, 0.27, 0.0, 0.11),):
        b.lathe("timber_pale", [(r0, y0), (r1, y1), (r1 - 0.018, y1), (r0 - 0.018, y0)], (0.02, y, -0.85), seg=28)
    b.cyl("grating", 0.255, 0.006, (0.02, y + 0.03, -0.85), seg=28)
    stones(b, (0.02, y + 0.03, -0.85), 0.36, 0.36, 26, 2, 0.35, 0.06)
    # tray of cut lampstone, sorted by size
    for z, w in ((-0.36, 0.02), (0.0, 0.014), (0.36, 0.02)):
        b.box("timber_dark", (0.36, 0.06, w), (-0.1, y + 0.03, z), bevel=0.003)
    for x in (-0.28, 0.08):
        b.box("timber_dark", (0.02, 0.06, 0.74), (x, y + 0.03, 0), bevel=0.003)
    for z0, n, s in ((-0.31, 5, 0.05), (0.05, 6, 0.034)):
        for i in range(n):
            for j in range(n - 1):
                b.box("pane_amber", (s, s * 0.8, s * 0.7), (-0.235 + 0.27 * j / (n - 2), y + s * 0.42, z0 + 0.26 * i / (n - 1)), ry(90 * g.random()), bevel=s * 0.22, color=0.7 + 0.3 * g.random())
    VG.place(b, "dial_scale", (-0.02, y, 0.68), 90)
    VG.place(b, "gloves", (0.2, y, 1.1), 60)
    VG.place(b, "hammer", (0.27, y, 0.2), 80)
    b.box("timber", (0.24, 0.012, 0.33), (0.24, y + 0.006, -0.32), ry(100), bevel=0.003)
    q = Mesh()
    VG.label(q, "form_mine", 0.29, (0, 0, 0))
    b.merge(q, (0.24, y + 0.0135, -0.32), ry(100) @ rx(-90))
    VG.place(b, "lantern_lit", (0, 2.02, 0.0), 20)
    b.rod("steel_dark", (0, 2.3, 0), (0, 2.42, 0), 0.004, 4)
    for x, z, r in ((-0.98, 1.35, 10), (-0.9, 0.9, 70), (-1.02, -1.3, 40)):
        VG.place(b, "sack", (x, 0, z), r, "#8A6A4A")
    b.collide((0.5, 0.6, 0.95), (-0.95, 0.3, 1.12)).collide((0.45, 0.6, 0.45), (-1.02, 0.3, -1.3))
    b.merge(VG.grain(t))
    m.merge(b, at)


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
    f.box("dust", (X1 - X0 + 2, 5.0, Z1 - Z0 + 2), ((X0 + X1) / 2 + 1, -2.5, (Z0 + Z1) / 2), bevel=0, color=0.72)
    f.box("concrete", (0.5, 5.2, Z1 - Z0 + 2), (X0 + 0.1, -2.595, (Z0 + Z1) / 2), bevel=0, color=0.8)
    f.box("yellow", (0.12, 0.006, w), (X0 + 0.5, 0.004, zc), bevel=0)
    p.collide((X1 - X0 + 2, 1.0, Z1 - Z0 + 2), ((X0 + X1) / 2 + 1, -0.5, (Z0 + Z1) / 2))
    # the way in
    for z in (a - 0.1, b + 0.1):
        f.merge(VG.grain(Mesh().beam("timber_dark", (X0 + 0.2, 0, z), (X0 + 0.2, 3.5, z), 0.2)))
        p.collide((0.2, 3.5, 0.2), (X0 + 0.2, 1.75, z))
    f.box("timber_dark", (0.12, 0.75, w + 0.9), (X0 + 0.2, 3.35, zc), bevel=0.01)
    f.text("paint_white", "LAMPSTONE CUTTING", 0.3, (X0 + 0.14, 3.2, zc), ry(-90))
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
    p.put("pr_bench", (X0 + 1.3, 0, b + 3.4), yaw=90)
    k = Mesh()
    shelter(k, (X0 + 5.6, 0, 59.0))
    tools(k, (X0 + 3.6, 0, 48.6), ry(35))
    barrow(k, (X0 + 7.4, 0, 48.4), ry(-150))
    track(k, X0 + 6.5, X1 - 6.0, 54.6)
    p.own_mesh("cutting_kit", k, far=120)
    p.light((X0 + 5.6, 2.2, 59.0), "#FFC98A", 1.6, 5.5, far=60)
    p.view("cutting", (46.0, 1.7, zc), (66, 2.0, zc + 1.5), 75)
