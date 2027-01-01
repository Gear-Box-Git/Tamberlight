"""Smuggler camp on Hale: a long dead tusk shell lying in the spoil, cracked open, with a camp in its old chambers."""
import math

import numpy as np

from ..kit import drift
from ..kit.mesh import Mesh, ry
from ..kit.place import Place
from ..kits import reefwright as rf
from ..kits import reefwright_ground as rg
from ..kits.reefwright_ground import pol
from ..kits.station import KIT as STATION

Z0, Z1 = 24.0, -44.0     # broken mouth, buried tip
R0, R1 = 8.6, 2.2


def line(u):
    """Middle of the shell on the ground, u from mouth to tip."""
    return np.stack([5.5 * np.sin(u * 2.7), 0 * u, Z0 + (Z1 - Z0) * u], -1)


def rad(u):
    return R0 + (R1 - R0) * u


def heading(u):
    d = line(np.array(u + 0.01)) - line(np.array(u - 0.01))
    return math.degrees(math.atan2(-d[0], -d[2]))       # yaw whose +Z looks back to the mouth


def tube(U, V, k=1.0):
    """v runs over the top from the ground on +X (0) to the ground on -X (180)."""
    t, r = np.radians(V), rad(U) * k * (1 + 0.02 * np.sin(U * 130))
    return line(U) + np.stack([r * np.cos(t), r * (0.98 * np.sin(t) + 0.04), 0 * t], -1)


def left(U, V):
    """How far inside what is left of the shell a point is: below zero it has broken away."""
    q = 0.55 * np.sin(U * 21 + 1.0) + 0.45 * np.sin(V / 17 + U * 9) + 0.35 * np.sin(V / 6.1 - U * 33)
    roof = np.exp(-((V - 105) / 34) ** 2)
    front = (U - (0.035 + 0.03 * np.sin(V / 11) + 0.02 * np.sin(V / 4))) * 12
    side = (np.abs((U - 0.655) / 0.031) ** 2.6 + np.clip((183 - V) / 34, 0, 9) ** 2.6) ** (1 / 2.6) - 1      # the back way out, an arch broken in the wall
    side = 0.4 * (side + 0.07 * np.sin(V / 3.1 + U * 260) + 0.05 * np.sin(V / 1.7 - U * 90))
    return np.minimum(np.minimum(front, 0.52 - q * roof), side)


def bite(U, V):
    return left(U, V) > 0


def broken_shell(m, inside, outside, paint_in, paint_out):
    """Both faces of the shell, cut cleanly along the break, and the broken edge between them."""
    nu, nv = 260, 113
    U, V = np.meshgrid(np.linspace(0, 1, nu), np.linspace(-5, 185, nv), indexing="ij")
    p = np.column_stack([U.ravel(), V.ravel()])
    f = left(p[:, 0], p[:, 1])
    k = (np.arange(nu - 1)[:, None] * nv + np.arange(nv - 1)).ravel()
    T = np.vstack([np.column_stack([k, k + 1, k + nv + 1]), np.column_stack([k, k + nv + 1, k + nv])])
    n_in = (f[T] > 0).sum(1)
    tri, pts, cut = [T[n_in == 3]], list(map(tuple, p)), []
    for t in T[(n_in > 0) & (n_in < 3)]:
        poly, edge = [], []
        for a, b in zip(t, np.roll(t, -1)):
            if f[a] > 0:
                poly.append(a)
            if (f[a] > 0) != (f[b] > 0):
                w = f[a] / (f[a] - f[b])
                pts.append(tuple(p[a] + (p[b] - p[a]) * w))
                poly.append(len(pts) - 1)
                edge.append(len(pts) - 1)
        tri.append(np.array([[poly[0], poly[i], poly[i + 1]] for i in range(1, len(poly) - 1)]))
        cut.append(edge)
    P, idx, cut = np.array(pts), np.vstack(tri), np.array(cut)
    A, B = P[:, 0], P[:, 1]
    faces = {}
    for name, fn, mat, col, s in (("in", inside, "blue_grey", paint_in, -1), ("out", outside, rf.SHELL, paint_out, 1)):
        g = fn(A, B)
        n = np.cross(fn(A, B + 0.05) - g, fn(np.minimum(A + 1e-4, 1.0), B) - fn(np.minimum(A + 1e-4, 1.0) - 1e-4, B))
        n *= (np.sign((n * (g - line(A) * [1, 1, 1])).sum(1)) * s / np.maximum(np.linalg.norm(n, axis=1), 1e-12))[:, None]
        m.add(mat, g, n, np.column_stack([A * 68, np.radians(B) * rad(A)]), idx, np.asarray(col(A, B)).reshape(-1, 3))
        faces[name] = g
    a, b = cut[:, 0], cut[:, 1]
    q = np.stack([faces["in"][a], faces["in"][b], faces["out"][b], faces["out"][a]], 1)
    n = np.cross(q[:, 1] - q[:, 0], q[:, 3] - q[:, 0])
    mid = q.mean(1)
    e = 2e-3                                     # the broken edge looks towards what is missing
    M = (P[a] + P[b]) / 2
    gu, gv = (left(M[:, 0] + e, M[:, 1]) - left(M[:, 0] - e, M[:, 1])) / (2 * e), (left(M[:, 0], M[:, 1] + 0.2) - left(M[:, 0], M[:, 1] - 0.2)) / 0.4
    away = inside(M[:, 0] - gu * 1e-4, M[:, 1] - gv * 4) - inside(M[:, 0], M[:, 1])
    n *= (np.where((n * away).sum(1) < 0, -1, 1) / np.maximum(np.linalg.norm(n, axis=1), 1e-12))[:, None]
    o = np.arange(len(q))[:, None] * 4
    m.add(rf.SHELL, q.reshape(-1, 3), np.repeat(n, 4, 0), np.tile([[0, 0], [0.1, 0], [0.1, 0.4], [0, 0.4]], (len(q), 1)), np.vstack([o + [0, 1, 2], o + [0, 2, 3]]), (0.66, 0.60, 0.50))


def ribs(m):
    v = np.linspace(-3, 183, 34)
    for i, u in enumerate(np.linspace(0.05, 0.95, 16)):
        end = 34 if i % 5 != 3 else 21                      # some ribs have snapped
        q = tube(np.full(34, u), v, 0.985)[:end]
        w = 0.045 * rad(u) * (0.8 + 0.7 * np.abs(np.cos(np.radians(v))) ** 4)[:end]
        if end < 34:
            w = w * np.linspace(1, 0.55, end)
        rf.vine(m, rf.SHELL, q, w, 24, (0.74, 0.70, 0.62), exact=True)
        rg.solid_along(m, q[1::2], w[1::2] * 1.05)
    g = np.random.default_rng(8)
    for _ in range(16):  # fallen scales
        u, s = 0.1 + 0.75 * g.random(), g.choice([-1, 1])
        c = line(np.array(u)) + [s * rad(u) * (1.2 + 0.7 * g.random()), 0, 0]
        yaw, L = ry(g.random() * 360), 0.8 + 1.4 * g.random()
        f = lambda U, V: c + np.stack([L * U * np.cos(V), 0.32 * L * (1 - U ** 2) - 0.05 + 0.25 * U * np.cos(V + 1), 0.7 * L * U * np.sin(V)], -1) @ yaw.T
        a = np.linspace(0, 2 * math.pi, 33)
        rf.surf(m, rf.SHELL, f, np.linspace(0, 1, 9), a, c - [0, 9, 0], color=(0.50, 0.48, 0.43))
        rf.surf(m, rf.SHELL, lambda U, V: f(U, V) - [0, 0.06, 0], np.linspace(0, 1, 5), a, c + [0, 9, 0], color=(0.34, 0.33, 0.30))
        rf.vine(m, rf.SHELL, f(0 * a + 1, a) - [0, 0.03, 0], 0.036, 8, (0.50, 0.48, 0.43), exact=True)
        if L > 1.2:
            m.collide((L * 1.1, 0.32 * L, L * 0.8), c + [0, 0.13 * L, 0], yaw)


def wall(p, name, u, w, h, seed):
    """Old chamber wall with a ragged hole, no door."""
    r = rad(u) / (1 + rf.LIFT) * 1.06
    p.own_mesh(name, Mesh().merge(rf.septum(Mesh(), r, w, h, 0.4, seed), line(np.array(u)), ry(heading(u))))


def build():
    p = Place("reefwright_husk", [rf.KIT, rg.KIT, STATION])
    rg.slab(p, "ground", 24, 46, (0, 0, -8), tone=(0.40, 0.38, 0.36), seed=31, over=drift.lie(p, drift.DUST), pad_z=60)
    rg.pad(p, (0, 0, 60), 0, over=drift.lie(p, drift.DUST))
    m = Mesh()
    grime = lambda U, V: 0.62 + 0.25 * rf._wave(V / 9 + U * 14, 5) + 0.12 * np.sin(U * 260) + 0.15 * np.sin(np.radians(V))
    # the shell is long, so its solid boxes are made in short lengths around their own centres
    cuts = np.linspace(0, 1, 49)
    broken_shell(m, tube, lambda A, B: tube(A, B, 1.045), rg.paint((0.44, 0.44, 0.42), grime), rg.paint((0.58, 0.55, 0.49), grime))
    for a, b in zip(cuts, cuts[1:]):
        high = (0, 15, 30, 50, 70, 90, 110, 130, 150, 165, 180)
        for v0, v1 in zip(high, high[1:]):
            if bite(np.array((a + b) / 2), np.array((v0 + v1) / 2)):
                rg._quad_box(m, np.array([[tube(np.array(x), np.array(y)) for y in (v0, v1)] for x in (a, b)]), line(np.array((a + b) / 2)), 0.4)
    ribs(m)
    p.own_mesh("husk", m)
    wall(p, "wall_1", 0.33, 3.4, 3.2, 3)
    wall(p, "wall_2", 0.56, 2.2, 2.5, 5)
    wall(p, "wall_3", 0.80, 1.6, 2.1, 7)

    def at(u, x, y=0.0):
        return line(np.array(u)) + ry(heading(u)) @ np.array([x, y, 0.0])

    def put(piece, u, x, turn=0.0, y=0.0, **k):
        p.put(piece, at(u, x, y), heading(u) + turn, **k)

    # front chamber: cargo and the fire
    for u, x, c, y in ((0.12, 5.2, "teal", 0), (0.14, 5.0, "white", 0), (0.13, 5.1, "teal", 1.25), (0.19, -5.0, "orange", 0), (0.22, -4.8, "teal", 0),
                       (0.27, 4.4, "white", 0)):
        put(f"pr_crate_{c}", u, x, 13 * x, y)
    put("rf_table_game", 0.215, 0.6)
    for a in (10, 130, 250):
        p.put("rf_stool", at(0.215, 0.6) + pol(1.3, a), a)
    put("pr_drum", 0.25, -4.2)
    put("pr_drum", 0.262, -4.3)
    # middle chamber: the dealer
    put("rf_stall_trade", 0.46, 2.2, -90)
    p.point("term_fence", "terminal", at(0.46, 0.4), 1.7, label="Buys without asking")
    put("rf_niches_parts", 0.40, -3.9, 90)
    put("rf_screen", 0.52, -3.0, 60)
    p.point("term_jobs", "terminal", at(0.52, -2.1), 1.6, label="Quiet jobs")
    # third chamber: beds, and the gap in the side that leads out behind
    for i, (u, x, t) in enumerate(((0.605, 2.9, 90), (0.66, 2.7, 80), (0.735, 1.9, 95))):
        put("rg_bedroll", u, x, t)
        p.point(f"bed_{i + 1}", "bed", at(u, x - 1.1), 1.6, label="Sleep")
    # last chamber: the hidden goods
    put("pr_crate_white", 0.88, 0.9, 20, scale=0.8)
    put("pr_crate_white", 0.915, 0.3, 50, scale=0.7)
    p.point("term_stash", "terminal", at(0.855, 0.2), 1.6, label="Hidden stash")

    put("rf_gourd", 0.18, 13.5, -90, scale=0.8)
    put("rf_gourd", 0.23, 14.5, -60, scale=0.65)
    p.point("term_fuel", "terminal", at(0.18, 11.6), 1.8, label="Fuel, cash only")
    put("rg_sail", 0.02, -8.5, 20)
    put("rg_sail", 0.30, 14.0, -70)
    put("rg_lamp", 0.10, 11.0, -110, scale=0.8)
    put("rf_scale_stack", 0.42, 12.5, -80)

    for u, x, y, e, sh in ((0.2, 0, 4.2, 12, True), (0.46, 0, 3.4, 9, False), (0.67, 0, 2.7, 6, False), (0.87, 0, 1.9, 3, False)):
        p.light(at(u, x, y), "#FFB870", e, 10, shadow=sh, far=80)
    for u in (0.17, 0.47, 0.65, 0.89):  # hung from the crown of a rib that is still whole
        q = tube(np.array(u), np.array(90.0), 0.985)
        p.put("rf_lantern_low", q - [0, 0.045 * rad(u) * 0.8 + 0.06, 0], u * 400, scale=min(1.0, (q[1] - 2.2) / 1.5), solid=False)
    p.light(at(0.10, 10, 3.6), "#FFC98A", 3, 11, far=120)
    p.spawn("front", (2, 0, 30), 0)
    p.spawn("npc_dealer", at(0.46, 3.6), heading(0.46) + 90)
    p.view("outside", (27, 12, 40), (2, 2, 0), 68)
    p.view("inside", at(0.075, -1.5, 1.7), at(0.33, 0.5, 2.4), 85)
    p.view("dealer", at(0.35, -0.8, 1.7), at(0.56, 0.8, 1.6), 85)
    return p
