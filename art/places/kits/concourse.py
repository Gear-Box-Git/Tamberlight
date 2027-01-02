"""Corrin Ring's concourse kit: a hall on the turning wheel, in bays of 6 m along the floor.

The floor curves up ahead and behind, because it is the inside of a wheel: its radius is R. Pieces are drawn flat, with x across
the hall, y up and z along it, then `curve` rolls them round the wheel. Every bay is alike, so one piece serves them all.
`stand(s)` says where a spot s metres along the floor is, and which way up things stand there.

Across the hall: windows at x = WL, pillars at PX, shop fronts at SX, the back wall at WR, a gallery at GY over the shops.
"""
import math

import numpy as np

from ..kit.borrow import Model, ship
from ..kit.mesh import I3, SERIF, Mesh, rx, ry, rz, smooth_path, text_width
from ..kit.place import Kit
from . import props as pp
from ..kit.mesh import _rgb

KIT = Kit("concourse")
piece = KIT.piece

R, BAY = 224.0, 6.0
WL, WR, PX, SX = -10.0, 15.0, 7.5, 8.2    # window wall, back wall, middle of the pillars, shop fronts
GX, GY = 6.2, 4.2                         # the gallery's edge and floor
SPRING, RISE = 4.6, 4.9                   # where the vault starts, and how much higher its middle is
XC, HALF = (WL + WR) / 2, (WR - WL) / 2
SIGN, INK = "#17181A", "#F1EEE6"


def stand(s, x=0.0, y=0.0):
    """The spot s metres along the floor, x across and y above it, and the turn that stands things upright there."""
    a = s / R
    return np.array([x, R - (R - y) * math.cos(a), (R - y) * math.sin(a)]), rx(-math.degrees(a))


def curve(m):
    """Rolls a mesh drawn flat round the wheel."""
    for ps in m.parts.values():
        for i, (p, n, uv, c, ix) in enumerate(ps):
            a = p[:, 2] / R
            ca, sa, r = np.cos(a), np.sin(a), R - p[:, 1]
            ps[i] = (np.column_stack([p[:, 0], R - r * ca, r * sa]), np.column_stack([n[:, 0], n[:, 1] * ca + n[:, 2] * sa, n[:, 2] * ca - n[:, 1] * sa]), uv, c, ix)
    m.col = [(np.array(stand(c[2], c[0], c[1])[0]), h, stand(c[2])[1] @ q) for c, h, q in m.col]
    for k, (w, size, x0, x1, deep, at, q) in enumerate(m.words):  # each line turns about its own middle
        mid = q[:, 0] * (x0 + x1) / 2
        x, y, z = at + mid
        ca, sa, r = np.cos(z / R), np.sin(z / R), R - y
        turn = np.array([[1, 0, 0], [0, ca, sa], [0, -sa, ca]])
        m.words[k] = (w, size, x0, x1, deep, np.array([x, R - r * ca, r * sa]) - turn @ mid, turn @ q)
    return m


def along(m, mat, size, at, **k):
    """A box that runs along the wheel, cut into lengths of at most 2 m, so that it follows the floor and not a chord of it."""
    n = max(1, math.ceil(size[2] / 2.01))
    for i in range(n):
        m.box(mat, (size[0], size[1], size[2] / n), (at[0], at[1], at[2] - size[2] / 2 + size[2] * (i + 0.5) / n), bevel=0, **k)
    return m


def bent(name, far=0.0, kit=None, **how):
    """Decorator: a kit piece drawn flat and rolled round the wheel."""
    def deco(fn):
        m = Mesh()
        fn(m)
        (kit or KIT).add(name, curve(m), far, **how)
        return fn
    return deco


def vault(t, grow=0.0):
    """A point (x, y) of the ceiling's curve: t from 0 at the windows to 1 at the back wall. `grow` moves it outwards."""
    c, s = math.cos(math.pi * (1 - t)), math.sin(math.pi * t)
    k = 2 / 2.6
    return XC + (HALF + grow) * math.copysign(abs(c) ** k, c), SPRING + (RISE + grow) * abs(s) ** k


def across(path, z0, z1, n=3, inward=True):
    """Sheet function for a strip that follows `path`, a list of (x, y), from z0 to z1."""
    p = np.asarray(path, float)
    run = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))])

    def at(u, v):
        d = u * run[-1]
        return np.array([np.interp(d, run, p[:, 0]), np.interp(d, run, p[:, 1]), z0 + (z1 - z0) * v])
    return at


def strip(m, mat, path, z0, z1, nv=3, color=1.0):
    """One-sided skin along `path`, seen from the side its points run anticlockwise round."""
    p = np.asarray(path, float)
    d = np.gradient(p, axis=0)
    n = np.column_stack([-d[:, 1], d[:, 0]])
    n /= np.linalg.norm(n, axis=1, keepdims=True)
    run = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))])
    zs = np.linspace(z0, z1, nv + 1)
    k = len(p)
    P = np.vstack([np.column_stack([p, np.full(k, z)]) for z in zs])
    N = np.tile(np.column_stack([n, np.zeros(k)]), (nv + 1, 1))
    U = np.vstack([np.column_stack([run, np.full(k, z)]) for z in zs])
    idx = [t for j in range(nv) for i in range(k - 1) for a in [j * k + i] for t in ((a, a + 1, a + k + 1), (a, a + k + 1, a + k))]
    return m.add(mat, P, N, U, idx, color)


def rib(m, mat, path, z, wide, deep, color=1.0):
    """A square rib standing `deep` proud of `path` on its inner side."""
    p = np.asarray(path, float)
    d = np.gradient(p, axis=0)
    n = np.column_stack([d[:, 1], -d[:, 0]])
    n /= np.linalg.norm(n, axis=1, keepdims=True)
    q = p + n * deep
    strip(m, mat, q[::-1], z - wide / 2, z + wide / 2, 1, color)
    k = len(p)
    idx = [t for i in range(k - 1) for t in ((i, i + 1, i + 1 + k), (i, i + 1 + k, i + k))]
    for s in (-1, 1):
        P = np.vstack([np.column_stack([p, np.full(k, z + s * wide / 2)]), np.column_stack([q, np.full(k, z + s * wide / 2)])])
        m.add(mat, P, np.tile([0, 0, s], (2 * k, 1)), P[:, :2], idx, color)


# ---------------------------------------------------------------- the hall itself, one bay
JOINTS = (-6.2, -5.2, -0.5, 5.2, 6.2)     # brass strips along the floor; the bands between the outer pairs are dark


@bent("cc_floor")
def floor(m, boards=False):
    """The floor of one bay. boards: timber instead of stone behind the pillars, for the Long Table."""
    edges = [WL, *JOINTS, WR]
    m.sheet("terrazzo_hall", lambda u, v: (WL - 0.1 + (WR - WL + 0.2) * u, -0.012, 3.01 - 6.02 * v), 1, 6, both=False, color=0.3)  # shuts the hairlines
    for i, (a, b) in enumerate(zip(edges, edges[1:])):
        a, b = a + (0.006 if i else 0), b - (0.006 if i < len(JOINTS) else 0)
        dark = i in (1, 4)
        if boards and i == len(edges) - 2:
            b = SX
            m.sheet("timber_dark", lambda u, v: (SX + (WR - SX) * v, -0.004, -3 + 6 * u), 4, 1, both=False, color=0.3)  # seen between the boards
            for k in range(34):
                x = SX + (WR - SX) * k / 34
                cut = ((k * 7) % 5 - 2) * 1.1
                for z0, z1 in ((-3, cut), (cut, 3)):
                    m.sheet("timber_pale", lambda u, v: (x + 0.001 + 0.198 * v, 0.0, z0 + (z1 - z0) * u), 2, 1, both=False, color=0.5 + 0.18 * ((k * 5 + (z0 < -2)) % 7) / 6)
        for z0, z1 in ((-2.994, -0.006), (0.006, 2.994)):
            m.sheet("terrazzo_hall", lambda u, v: (a + (b - a) * u, 0.0, z1 + (z0 - z1) * v), 1, 2, both=False, color=0.42 if dark else 1.0)
    for x in JOINTS:
        m.sheet("gold_foil", lambda u, v: (x - 0.006 + 0.012 * u, 0.0, 3 - 6 * v), 1, 3, both=False)
    for z in (-2.997, 0.0, 2.997):
        w = 0.003 if z else 0.006
        m.sheet("gold_foil", lambda u, v: (WL + (WR - WL) * u, 0.0, z + w - 2 * w * v), 1, 1, both=False)
    for z in (-2, 0, 2):
        m.collide((WR - WL + 1.6, 0.6, 2.02), (XC, -0.3, z))


floor(_boards := Mesh(), True)
KIT.add("cc_floor_boards", curve(_boards))


@bent("cc_vault")
def ceiling(m):
    """White vault with a run of timber slats down the middle and three strips of light."""
    T0, T1 = 0.27, 0.73
    strip(m, "plaster_white", [vault(t) for t in np.linspace(T0, 0, 13)], -3.01, 3.01)
    strip(m, "plaster_white", [vault(t) for t in np.linspace(1, T1, 13)], -3.01, 3.01)
    strip(m, "black", [vault(T1), *(vault(t, 0.1) for t in np.linspace(T1, T0, 17)), vault(T0)], -3.01, 3.01)
    ts = np.linspace(T0, T1, 400)
    p = np.array([vault(t) for t in ts])
    run = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))])
    lights = [run[-1] * f for f in (0.25, 0.5, 0.75)]
    n = int(run[-1] / 0.165)
    for i in range(n + 1):
        d = run[-1] * i / n
        if min(abs(d - q) for q in lights) < 0.27:
            continue
        x, y = np.interp(d, run, p[:, 0]), np.interp(d, run, p[:, 1])
        t = np.interp(d, run, ts)
        a, b = np.array(vault(t - 0.004)), np.array(vault(t + 0.004))
        q = rz(math.degrees(math.atan2(b[1] - a[1], b[0] - a[0])))
        for z in (-1.5, 1.5):  # two lengths, so that they follow the wheel
            m.box("timber", (0.06, 0.11, 2.996), (x, y, z), q, bevel=0, skip="+y-z+z", color=0.86 + 0.14 * ((i * 7) % 5) / 4)
    for d in lights:
        x, y = np.interp(d, run, p[:, 0]), np.interp(d, run, p[:, 1])
        t = np.interp(d, run, ts)
        a, b = np.array(vault(t - 0.004)), np.array(vault(t + 0.004))
        q = rz(math.degrees(math.atan2(b[1] - a[1], b[0] - a[0])))
        for z in (-1.5, 1.5):
            m.box("lamp_cool", (0.3, 0.02, 3.0), np.array([x, y, z]) + q @ np.array([0, 0.03, 0]), q, bevel=0, skip="+y-x+x-z+z", color=0.55)
            for s in (-1, 1):
                m.box("white_panel", (0.03, 0.13, 3.0), np.array([x, y, z]) + q @ np.array([s * 0.165, 0.02, 0]), q, bevel=0, skip="+y-z+z")
    for t0, t1 in ((0.0, 0.1), (0.1, 0.25), (0.25, 0.5), (0.5, 0.75), (0.75, 0.9), (0.9, 1.0)):
        a, b = np.array(vault(t0)), np.array(vault(t1))
        d = b - a
        L = np.linalg.norm(d)
        out = np.array([-d[1], d[0]]) / L
        for z in (-1.5, 1.5):
            m.collide((L, 0.3, 3.0), (*((a + b) / 2 + out * 0.35), z), rz(math.degrees(math.atan2(d[1], d[0]))))


@bent("cc_rib")
def arch(m):
    """The white rib between two bays: from the floor by the windows, over, and down to the gallery."""
    path = [(WL + 0.02, y) for y in np.linspace(0, SPRING, 4)[:-1]] + [vault(t) for t in np.linspace(0, 1, 49)] + [(WR, GY)]
    rib(m, "plaster_white", path[::-1], 0, 0.42, 0.34)
    m.box("steel_dark", (0.42, 0.1, 0.48), (WL + 0.2, 0.05, 0), bevel=0.01)
    m.collide((0.4, SPRING, 0.46), (WL + 0.2, SPRING / 2, 0))
    m.collide((0.4, 2.4, 0.46), (WR - 0.18, GY + 1.2, 0))


@bent("cc_window")
def glazing(m):
    """Floor to spring glazing with a warm timber ledge to sit on."""
    along(m, "steel_dark", (0.1, 0.75, 6.02), (WL - 0.02, 0.14, 0))  # behind the ledge, from under the floor to the glass
    along(m, "white_panel", (0.34, 0.4, 5.56), (WL + 0.13, 0.2, 0))
    along(m, "timber", (0.44, 0.05, 5.56), (WL + 0.18, 0.425, 0))
    for z in (-1, 1):
        m.box("steel_dark", (0.16, 4.15, 0.07), (WL, 2.525, z), bevel=0.008)
    for z in (-2.96, 2.96):
        m.box("steel_dark", (0.16, 4.15, 0.08), (WL, 2.525, z), bevel=0)
    for y in (0.5, 2.7, 4.55):
        for z in (-2, 0, 2):
            m.box("steel_dark", (0.14, 0.09, 1.93), (WL, y, z), bevel=0, skip="-z+z")
    for y0, y1 in ((0.545, 2.655), (2.745, 4.505)):
        for z in (-2, 0, 2):
            m.box("glass_hall", (0.02, y1 - y0 + 0.04, 1.98), (WL, (y0 + y1) / 2, z), bevel=0, skip="-y+y-z+z")
    m.collide((0.3, SPRING, 6.0), (WL - 0.05, SPRING / 2, 0)).collide((0.44, 0.45, 5.56), (WL + 0.18, 0.225, 0))


@bent("cc_gallery")
def gallery(m, hole=None):
    """The floor over the shops, its glass rail, and a line of light along its edge."""
    x0 = GX
    parts = [(x0 + 0.35, WR, -3, 3)] if hole is None else hole
    for a, b, c, d in parts:
        nv = max(1, round((d - c) / 2))
        m.sheet("terrazzo_hall", lambda u, v: (a + (b - a) * u, GY, d + (c - d) * v), 1, nv, both=False)
        m.sheet("plaster_white", lambda u, v: (a + (b - a) * u, GY - 0.4, c + (d - c) * v), 1, nv, both=False)
        m.collide((b - a + (0.35 if a < x0 + 0.4 else 0), 0.38, d - c), ((a + b) / 2 - (0.17 if a < x0 + 0.4 else 0), GY - 0.2, (c + d) / 2))
    nose = [(x0 + 0.35, GY), (x0 + 0.12, GY), (x0 + 0.03, GY - 0.05), (x0, GY - 0.14), (x0, GY - 0.42), (x0 + 0.03, GY - 0.52), (x0 + 0.12, GY - 0.56), (x0 + 0.22, GY - 0.56)]
    strip(m, "white_panel", nose[::-1], -3, 3)
    strip(m, "lamp_cool", [(x0 + 0.34, GY - 0.55), (x0 + 0.22, GY - 0.55)], -3, 3, color=0.5)
    strip(m, "white_panel", [(x0 + 0.34, GY - 0.4), (x0 + 0.34, GY - 0.56)], -3, 3)
    for z in (-2, 0, 2):
        m.box("glass_hall", (0.016, 0.98, 1.94), (x0 + 0.16, GY + 0.51, z), bevel=0, skip="-y")
        for y in (GY + 0.09,):
            for s in (-0.6, 0.6):
                m.box("steel_clean", (0.05, 0.12, 0.05), (x0 + 0.16, y - 0.03, z + s), bevel=0.006)
        m.box("timber_pale", (0.07, 0.05, 2.0), (x0 + 0.16, GY + 1.03, z), bevel=0.012)
        m.collide((0.12, 1.08, 2.0), (x0 + 0.16, GY + 0.54, z))


@bent("cc_pillar")
def pillar(m):
    """White pillar between two shop fronts, holding up the gallery."""
    m.box("plaster_white", (1.36, GY - 0.4, 1.0), (PX, (GY - 0.4) / 2, 0), bevel=0.02)
    for s in (-1, 1):
        m.box("steel_clean", (1.38, 0.12, 0.012), (PX, 0.06, s * 0.505), bevel=0)
        m.box("steel_clean", (0.012, 0.12, 1.03), (PX + s * 0.685, 0.06, 0), bevel=0)
    m.collide((1.38, GY - 0.4, 1.03), (PX, (GY - 0.4) / 2, 0))


@bent("cc_back")
def back(m):
    """Back wall of the shops and of the gallery."""
    along(m, "plaster_white", (0.12, SPRING + 0.1, 6.02), (WR + 0.02, SPRING / 2, 0), skip="+x-y-z+z")
    along(m, "steel_clean", (0.012, 0.12, 6), (WR - 0.046, 0.06, 0), skip="-z+z")
    m.collide((0.3, SPRING + 2, 6), (WR + 0.11, (SPRING + 2) / 2, 0))


@bent("cc_party")
def party(m):
    """Wall between two shops, from the pillar to the back wall."""
    x0, x1 = PX + 0.68, WR - 0.05
    m.box("plaster_white", (x1 - x0, GY - 0.4, 0.2), ((x0 + x1) / 2, (GY - 0.4) / 2, 0), bevel=0, skip="-x+x-y+y")
    for s in (-1, 1):
        m.box("steel_clean", (x1 - x0, 0.12, 0.012), ((x0 + x1) / 2, 0.06, s * 0.106), bevel=0, skip="-x+x")
    m.collide((x1 - x0, GY - 0.4, 0.22), ((x0 + x1) / 2, (GY - 0.4) / 2, 0))


def shop_front(name, board, ink, base, door=1.5):
    """Glass front between two pillars, 5 m wide, with a doorway at the +z end and the shop's name over it. Faces -X."""
    m = Mesh()
    z0, z1, x = -2.5, 2.5, SX
    zd = z1 - 0.12 - door
    m.box(board, (0.2, 0.86, 5.0), (x - 0.02, GY - 0.4 - 0.43, 0), bevel=0.012)
    m.text(ink, name, 0.3, (x - 0.122, GY - 0.4 - 0.55, 0), ry(-90), 0.012, track=0.03)
    m.box("lamp_warm", (0.05, 0.02, 4.4), (x - 0.16, GY - 1.29, 0), bevel=0, color=0.5)
    m.box("steel_dark", (0.09, 0.05, 4.5), (x - 0.16, GY - 1.265, 0), bevel=0.004)
    top = GY - 1.26
    for z in (z0 + 0.04, zd - 0.03, z1 - 0.04):
        m.box("steel_dark", (0.1, top, 0.08), (x, top / 2, z), bevel=0.006)
    m.box("steel_dark", (0.1, 0.07, zd - z0), (x, top - 0.035, (z0 + zd) / 2), bevel=0)
    m.box(base, (0.16, 0.43, zd - z0 - 0.06), (x, 0.185, (z0 + zd) / 2), bevel=0.01)
    mid = (z0 + 0.08 + zd - 0.07) / 2
    m.box("steel_dark", (0.06, top - 0.47, 0.04), (x, 0.4 + (top - 0.47) / 2, mid), bevel=0)
    for a, b in ((z0 + 0.08, mid - 0.02), (mid + 0.02, zd - 0.07)):
        m.box("glass_hall", (0.016, top - 0.47, b - a), (x, 0.4 + (top - 0.47) / 2, (a + b) / 2), bevel=0, skip="-y+y-z+z")
    m.collide((0.2, top, zd - z0), (x, top / 2, (z0 + zd) / 2)).collide((0.2, 0.9, 5.0), (x, GY - 0.85, 0))
    m.collide((0.12, top, 0.1), (x, top / 2, z1 - 0.04))
    return m


# ---------------------------------------------------------------- things standing in it
def pad(w=0.54, d=0.5, h=0.075, color="#2A2B2E"):
    """Upholstered seat pad lying on y = 0: rounded edges, a soft crown, one seam across."""
    m = Mesh()
    def top(u, v):
        x, z = 2 * u - 1, 1 - 2 * v
        e = (1 - abs(x) ** 8) * (1 - abs(z) ** 8)
        return (w / 2 * x * (1 - 0.03 * z * z), h * max(e, 0) ** 0.5 * (0.93 + 0.07 * math.cos(3 * x) * math.cos(3 * z)), d / 2 * z * (1 - 0.03 * x * x))
    m.sheet("leather", top, 12, 12, both=False, color=color)
    m.tube("leather", [(-w * 0.485, h * 0.98, 0.03), (0, h * 1.0, 0.03), (w * 0.485, h * 0.98, 0.03)], 0.003, 5, color="#17181A")
    return m


@piece(far=120)
def cc_seats(m):
    """Row of four black seats on a beam, 2.6 m, facing +Z, with arms between them."""
    m.box("steel_dark", (2.5, 0.06, 0.08), (0, 0.33, -0.04), bevel=0.008)
    for x in (-0.95, 0.95):
        m.box("steel_dark", (0.06, 0.3, 0.06), (x, 0.17, -0.04), bevel=0.006)
        m.box("steel_dark", (0.07, 0.03, 0.62), (x, 0.015, -0.02), bevel=0.008)
    r = rx(-14)
    for i in range(4):
        x = -0.93 + 0.62 * i
        m.merge(pad(), (x, 0.37, 0.06), rx(-4), col=False)
        m.merge(pad(), (x, 0.69, -0.262), r @ rx(90), (1, 1, 0.82), col=False)
        m.box("steel_dark", (0.5, 0.4, 0.02), np.array([x, 0.68, -0.29]), r, bevel=0.006)
        m.box("steel_dark", (0.06, 0.3, 0.02), (x, 0.42, -0.23), r, bevel=0)
    for i in range(5):
        x = -1.24 + 0.62 * i
        m.box("steel_dark", (0.03, 0.3, 0.03), (x, 0.48, -0.1), bevel=0)
        m.box("timber", (0.05, 0.03, 0.36), (x, 0.64, 0.04), bevel=0.01)
        m.box("steel_dark", (0.03, 0.02, 0.3), (x, 0.617, 0.02), bevel=0)
        m.box("steel_dark", (0.03, 0.03, 0.13), (x, 0.345, -0.07), bevel=0)
    m.collide((2.56, 0.46, 0.6), (0, 0.23, 0.03)).collide((2.56, 0.9, 0.16), (0, 0.45, -0.27))


def limb(m, path, r0, r1, seg=8, steps=4):
    """A trunk or branch that gets thinner along its way."""
    p = np.array(smooth_path(path, steps))
    t = np.gradient(p, axis=0)
    t /= np.linalg.norm(t, axis=1, keepdims=True)
    k = len(p) - 1
    side = np.cross(t, [0.31, 0.05, 0.95])
    side /= np.linalg.norm(side, axis=1, keepdims=True)
    back = np.cross(t, side)
    def f(u, v):
        x = min(u * k, k - 1e-6)
        i, w, a = int(x), x - int(x), 2 * math.pi * v
        at = lambda q: q[i] * (1 - w) + q[i + 1] * w
        r = r0 + (r1 - r0) * u ** 0.7
        return at(p) + r * (math.cos(a) * at(side) + math.sin(a) * at(back))
    m.sheet("bark", f, k, seg, both=False)


def small_tree(m, h, spread, seed, colors):
    """Indoor tree: a slim trunk that flares at its foot and parts into boughs, each with a cloud of small leaves."""
    from .lantern import ball, leaves
    g = np.random.default_rng(seed)
    fork, r = h * 0.44, 0.017 * h
    a, b = g.normal(0, 0.05, 2), g.normal(0, 0.12, 2)
    top = np.array([b[0], fork, b[1]])
    limb(m, [(0, -0.04, 0), (0, 0.08, 0), (a[0], fork * 0.5, a[1]), top], r * 1.9, r, 10)
    m.cyl("bark", r * 1.9, 0.002, (0, -0.042, 0), seg=10)
    m.sphere("bark", r * 1.02, top, 10, 6)
    for i in range(9):
        t, u = 2.4 * i + g.random(), (i + 0.5) / 9
        rr = spread * (0.25 + 0.6 * math.sin(math.pi * (0.25 + 0.6 * u)))
        c = np.array([math.cos(t) * rr, fork + (h - fork) * (0.18 + 0.68 * u), math.sin(t) * rr])
        limb(m, [top - [0, r, 0], top * 0.55 + c * 0.45 + [0, 0.12, 0], c], r * 0.62, r * 0.2, 6, 3)
        s = spread * g.uniform(0.42, 0.58)
        p, d = ball(g, 210, s, c, 0.75)
        leaves(m, p, d, 0.046 * h, g, colors, 0.5, mat="leaf")


def fronds(m, at, size, n, g, color):
    """A low plant: broad leaves that rise from one crown, arch and come to a point."""
    at, base = np.asarray(at, float), np.asarray(_rgb(color))
    for i in range(n):
        a, L = 2.4 * i + 0.5 * g.random(), size * g.uniform(0.75, 1.15)
        up, wide = g.uniform(0.75, 1.3) - 0.35 * i / n, L * g.uniform(0.13, 0.19)
        d, s = np.array([math.cos(a), 0, math.sin(a)]), np.array([-math.sin(a), 0, math.cos(a)])
        tone = base * g.uniform(0.75, 1.2)
        def f(u, v):
            c = 2 * v - 1
            w = wide * math.sin(math.pi * min(0.06 + 0.94 * u ** 0.8, 1)) + 0.004 * (1 - u)
            return at + d * (0.02 + L * u * (1 - 0.15 * u)) + np.array([0, L * (up * u - 0.95 * up * u * u) + 0.45 * w * abs(c), 0]) + s * c * w
        m.sheet("leaf", f, 6, 2, color=lambda u, v: tone * (1.25 if abs(v - 0.5) < 0.1 else 0.8 + 0.3 * u), both=False)


def planter(m, seed, h):
    """White planter 3 m long with a tree and low plants."""
    g = np.random.default_rng(seed)
    out, inn = [(-0.65, -1.5), (0.65, -1.5), (0.65, 1.5), (-0.65, 1.5)], [(-0.55, -1.4), (0.55, -1.4), (0.55, 1.4), (-0.55, 1.4)]
    m.prism("white_panel", out, 0.6, holes=[inn], bottom=False)
    m.box("steel_dark", (1.24, 0.04, 2.94), (0, 0.0, 0), bevel=0, skip="-y+y")
    m.sheet("clay", lambda u, v: (1.1 * u - 0.55, 0.53 + 0.02 * math.sin(9 * u + 14 * v), 1.4 - 2.8 * v), 5, 12, both=False, color="#5A4636")
    t = Mesh()
    small_tree(t, h, h * 0.24, seed, ("#7E9C66", "#93AC76", "#6B8A57", "#A3B886"))
    m.merge(t, (0, 0.5, 0.35 * (1 if seed % 2 else -1)))
    for i in range(24):
        o = (0.4 * (-1, 0, 1)[i % 3] + g.uniform(-0.08, 0.08), 0.52, -1.25 + 2.5 * (i + 0.5) / 24)
        fronds(m, o, g.uniform(0.24, 0.42), 9, g, ("#8FB077", "#B4C48A", "#6F9470", "#A9B65E")[(i * 5 + i // 4) % 4])
    m.collide((1.3, 0.62, 3.0), (0, 0.31, 0)).collide((0.3, 2.0, 0.3), (0, 1.6, 0.35 * (1 if seed % 2 else -1)))


for _i, _h in enumerate((3.9, 4.3, 3.6)):
    planter(KIT.add(f"cc_planter_{'abc'[_i]}", Mesh(), 160), 21 + _i, _h)


@piece(far=60)
def cc_bin(m):
    """Litter bin with two mouths: waste and cans."""
    m.box("steel_dark", (0.8, 0.98, 0.42), (0, 0.51, 0), bevel=0.03)
    m.box("black", (0.76, 0.03, 0.38), (0, 0.015, 0), bevel=0)
    for x, c, w in ((-0.2, "#4C5A66", "WASTE"), (0.2, "#B8923A", "CANS")):
        for s in (-1, 1):
            q = ry(0 if s > 0 else 180)
            m.box("plastic", (0.34, 0.2, 0.012), q @ np.array([x * s, 0.84, 0.212]), q, bevel=0.004, color=c)
            m.box("black", (0.24, 0.085, 0.004), q @ np.array([x * s, 0.86, 0.2195]), q, bevel=0)
            m.text("paint_white", w, 0.035, q @ np.array([x * s, 0.765, 0.2185]), q, 0.001)
    m.box("steel_clean", (0.012, 0.8, 0.43), (0, 0.45, 0), bevel=0)
    m.collide((0.82, 1.0, 0.44), (0, 0.5, 0))


def suitcase(m, w, h, d, color):
    """Ribbed hard case on four wheels with its handle up."""
    m.box("plastic", (w, h, d), (0, 0.06 + h / 2, 0), bevel=0.035, color=color)
    for i in range(6):
        x = -w / 2 + w * (i + 0.8) / 6.6
        for s in (-1, 1):
            m.box("plastic", (0.018, h - 0.12, 0.008), (x, 0.06 + h / 2, s * (d / 2 + 0.002)), bevel=0.003, color=color)
    m.box("black", (w + 0.004, h - 0.06, 0.012), (0, 0.06 + h / 2, 0), bevel=0)
    for x in (-w / 2 + 0.06, w / 2 - 0.06):
        for z in (-d / 2 + 0.05, d / 2 - 0.05):
            m.box("black", (0.03, 0.03, 0.03), (x, 0.055, z), bevel=0)
            m.rod("rubber", (x - 0.012, 0.025, z), (x + 0.012, 0.025, z), 0.025, seg=10, caps=True)
    for x in (-0.09, 0.09):
        m.rod("steel_clean", (x, 0.05 + h, -d / 2 + 0.05), (x, h + 0.42, -d / 2 + 0.05), 0.008, seg=6)
    m.box("black", (0.22, 0.03, 0.035), (0, h + 0.43, -d / 2 + 0.05), bevel=0.01)
    m.box("black", (0.13, 0.02, 0.03), (0, 0.07 + h, 0.02), bevel=0.006)
    m.collide((w, h + 0.1, d), (0, (h + 0.1) / 2, 0))


for _n, _s in (("red", (0.42, 0.6, 0.25, "#A5452E")), ("blue", (0.38, 0.52, 0.23, "#33475C")), ("grey", (0.45, 0.66, 0.27, "#7E8488"))):
    suitcase(KIT.add(f"cc_case_{_n}", Mesh(), 50), *_s)


@piece(far=40)
def cc_stool(m):
    """Round timber stool on a steel foot, for the Long Table."""
    m.lathe("timber_pale", [(0, 0.425), (0.15, 0.425), (0.17, 0.435), (0.17, 0.452), (0.15, 0.465), (0, 0.46)], seg=20)
    m.lathe("steel_dark", [(0.18, 0), (0.18, 0.012), (0.04, 0.03), (0.026, 0.06), (0.026, 0.4), (0.09, 0.425)], seg=16)
    m.collide((0.24, 0.46, 0.24), (0, 0.23, 0))


@bent("cc_long_table")
def long_table(m):
    """Six metres of the Long Table: boards of six kinds of wood, worn by elbows. Three of these make one table."""
    g = np.random.default_rng(60)
    for i in range(5):
        x = -0.44 + 0.22 * i
        cuts = [-3, *sorted(g.uniform(-2.2, 2.2, 1)), 3]
        for a, b in zip(cuts, cuts[1:]):
            n = max(1, round((b - a) / 2))
            for k in range(n):
                z0, z1 = a + (b - a) * k / n, a + (b - a) * (k + 1) / n
                m.box(("timber", "timber_pale", "timber_dark")[int(g.integers(3))] if k == 0 else "timber", (0.216, 0.055, z1 - z0 - (0.004 if k == n - 1 else 0)), (x, 0.733, (z0 + z1) / 2), bevel=0.003, color=0.75 + 0.25 * g.random())
    for x in (-0.47, 0.47):
        for z in (-2, 0, 2):
            m.box("timber_dark", (0.05, 0.09, 1.996), (x, 0.66, z), bevel=0, skip="-z+z")
    for z in (-2.2, 0, 2.2):
        m.box("steel_dark", (0.9, 0.05, 0.1), (0, 0.68, z), bevel=0.006)
        for s in (-1, 1):
            m.beam("steel_dark", (s * 0.3, 0.66, z), (s * 0.42, 0.02, z), 0.06, 0.09, bevel=0.006)
            m.box("steel_dark", (0.16, 0.02, 0.14), (s * 0.42, 0.01, z), bevel=0.004)
        m.beam("steel_dark", (-0.36, 0.24, z), (0.36, 0.24, z), 0.04)
    for z in (-2, 0, 2):
        m.collide((1.1, 0.78, 2.0), (0, 0.39, z))


def place_setting(m, z, side, g):
    """What one person left in front of them."""
    x = side * 0.33
    k = g.random()
    if k < 0.35:
        pp.mug(m, (x - side * 0.02, 0.761, z + 0.12), g.uniform(0, 360), color=("#C9C2B4", "#8E2F22", "#4C5A66", "#5F7E45")[g.integers(4)])
    elif k < 0.6:
        pp.plate(m, (x, 0.761, z), 0)
        m.box("steel_clean", (0.17, 0.003, 0.016), (x - side * 0.02, 0.7635, z + 0.16), bevel=0)
    elif k < 0.75:
        pp.plate(m, (x, 0.761, z), 0)
        pp.mug(m, (x - side * 0.17, 0.761, z + 0.14), g.uniform(0, 360))


@piece(far=70)
def cc_pendant(m):
    """Enamel shade on a cord, hung from y = 0, its lamp 1.7 m down."""
    m.rod("rubber", (0, 0, 0), (0, -1.5, 0), 0.006, seg=6)
    m.cyl("steel_dark", 0.05, 0.02, (0, -0.02, 0), seg=12)
    shade = [(0.03, -1.44), (0.05, -1.5), (0.07, -1.55), (0.2, -1.66), (0.23, -1.72)]
    m.lathe("enamel", shade[::-1], seg=24, color="#8E2F22")
    m.lathe("enamel", [(r - 0.004, y) for r, y in shade], seg=24, color="#EDE6D8")
    m.sphere("lamp_warm", 0.045, (0, -1.64, 0), seg=12, rings=8, color=0.5)


@piece(far=90)
def cc_queue(m):
    """Queue post with a belt out to the next, 2 m along +X."""
    m.lathe("steel_clean", [(0.17, 0), (0.17, 0.015), (0.03, 0.035), (0.028, 0.95), (0.036, 0.96), (0.036, 1.0), (0, 1.005)], seg=18)
    pts = [(0.03 + 1.94 * u, 0.93 - 0.05 * math.sin(math.pi * u), 0) for u in np.linspace(0, 1, 9)]
    for (x0, y0, _), (x1, y1, _) in zip(pts, pts[1:]):
        m.beam("cloth", (x0, y0, 0), (x1, y1, 0), 0.05, 0.004, color="#2B3A4A")
    m.collide((0.2, 1.0, 0.2), (0, 0.5, 0)).collide((2.0, 0.1, 0.06), (1.0, 0.92, 0))


@piece(far=80)
def cc_rail_seat(m):
    """Low round upholstered seat for the gallery, 1.1 m across."""
    m.lathe("steel_dark", [(0.44, 0), (0.44, 0.06), (0.46, 0.06)], seg=32)
    m.lathe("cloth", [(0.5, 0.06), (0.54, 0.09), (0.55, 0.36), (0.51, 0.42), (0.4, 0.445), (0, 0.45)], seg=32, color="#5E6B5A")
    for y in (0.095, 0.395):
        m.lathe("cloth", [(0.545, y - 0.006), (0.556, y), (0.545, y + 0.006)], seg=32, color="#46503F")
    m.collide((0.76, 0.45, 0.76), (0, 0.225, 0)).collide((0.76, 0.45, 0.76), (0, 0.225, 0), ry(45))


@piece(far=40)
def cc_table(m):
    """Small round cafe table."""
    m.lathe("timber_pale", [(0, 0.705), (0.36, 0.705), (0.38, 0.715), (0.38, 0.735), (0.36, 0.742), (0, 0.742)], seg=32)
    m.lathe("steel_dark", [(0.24, 0), (0.24, 0.012), (0.05, 0.035), (0.03, 0.08), (0.03, 0.68), (0.14, 0.705)], seg=20)
    m.collide((0.52, 0.75, 0.52), (0, 0.375, 0)).collide((0.52, 0.75, 0.52), (0, 0.375, 0), ry(45))


@piece(far=40)
def cc_chair(m):
    """Bent timber chair on steel legs, facing +Z."""
    m.sheet("timber_pale", lambda u, v: (0.42 * (u - 0.5), 0.45 - 0.02 * math.sin(math.pi * v), 0.4 * (0.5 - v)), 4, 6)
    m.sheet("timber_pale", lambda u, v: (0.42 * (u - 0.5), 0.6 + 0.26 * v, -0.2 - 0.05 * v - 0.05 * math.sin(math.pi * u)), 8, 4)
    for x in (-0.18, 0.18):
        m.rod("steel_dark", (x, 0.44, 0.16), (x * 1.1, 0, 0.2), 0.011, seg=7)
        m.rod("steel_dark", (x, 0.44, -0.16), (x * 1.1, 0, -0.21), 0.011, seg=7)
        m.tube("steel_dark", [(x, 0.44, -0.16), (x, 0.55, -0.225), (x, 0.84, -0.265)], 0.011, 7)
        m.rod("steel_dark", (x, 0.432, -0.17), (x, 0.432, 0.17), 0.011, seg=7)
    m.collide((0.42, 0.47, 0.42), (0, 0.235, 0)).collide((0.42, 0.88, 0.08), (0, 0.44, -0.24))


def plaque(m, lines, at, rot=I3, plate="#2A211A", ink="#C7A560", font=SERIF):
    """A dark enamelled plate with raised gilt letters, as wide and as high as its `lines` (words, height of a capital) need, with the same margin all
    round, a rim and four bolts. `at` is the middle of its back, on the wall. Returns its width and height."""
    gap = 0.8 * max(size for _, size in lines)
    margin = 0.055
    wide = max(text_width(t, size, font) for t, size in lines) + 2 * margin
    high = sum(size for _, size in lines) + 0.72 * gap * (len(lines) - 1) + 2 * margin
    at = np.asarray(at, float)
    on = lambda x, y, z: at + rot @ np.array([x, y, z])
    m.box("plastic", (wide + 0.07, high + 0.07, 0.014), on(0, 0, 0.007), rot, bevel=0.003, color=plate)
    for x, y, w, h in ((0, high / 2 + 0.028, wide + 0.064, 0.008), (0, -high / 2 - 0.028, wide + 0.064, 0.008), (wide / 2 + 0.028, 0, 0.008, high + 0.048), (-wide / 2 - 0.028, 0, 0.008, high + 0.048)):
        m.box("bronze", (w, h, 0.006), on(x, y, 0.016), rot, bevel=0.0025, color="#A8875A")
    for x in (-1, 1):
        for y in (-1, 1):
            m.lathe("bronze", [(0.013, 0), (0.0125, 0.003), (0.0085, 0.0062), (0, 0.0075)], on(x * (wide / 2 + 0.006), y * (high / 2 + 0.006), 0.014), rot @ rx(90), seg=18, color="#A8875A", crease=50)
    y = high / 2 - margin
    for t, size in lines:
        y -= size
        m.text("plastic", t, size, on(0, y, 0.014), rot, 0.003, font=font, color=ink)
        y -= 0.72 * gap
    return wide + 0.07, high + 0.07


def figure(color="#5E4630"):
    """A man standing with his arms at his sides, cast in bronze, 1.8 m, facing -Z: for statues."""
    m = Mesh()
    parts = [s for s in Model("assets/character/body_m2_lod1.glb").surfaces() if s["node"] in ("skin_head", "skin_hands", "hair", "brows", "eyes")]
    clothes = list(Model("assets/character/work_body_m2_lod1.glb").surfaces())
    joint = {n: t for n, _, t in Model("assets/character/work_body_m2_lod1.glb").nodes()}["upperarm_r"][:3, 3]
    for s in parts + clothes:
        p, n, side = s["pos"].astype(float).copy(), s["nrm"].copy(), np.where(s["pos"][:, 0] < 0, -1.0, 1.0)
        arm = s["arm"] if s["node"] != "skin_hands" else np.ones(len(p))
        a = np.radians(27) * arm * side
        d = p - joint * np.stack([side, side * 0 + 1, side * 0 + 1], 1)
        x, y = d[:, 0] * np.cos(a) + d[:, 1] * np.sin(a), -d[:, 0] * np.sin(a) + d[:, 1] * np.cos(a)
        p[:, 0] += x - d[:, 0]
        p[:, 1] += y - d[:, 1]
        n[:, :2] = np.stack([n[:, 0] * np.cos(a) + n[:, 1] * np.sin(a), -n[:, 0] * np.sin(a) + n[:, 1] * np.cos(a)], 1)
        m.add("bronze", p, n, s["uv"], s["idx"], color)
    return m


def mannequin():
    """A shop's dummy, 1.75 m, facing -Z with its arms held out, as the armour's parts are drawn. Dark, with no face."""
    m = Mesh()
    for s in Model("assets/character/body_m_lod1.glb").surfaces():
        if s["node"] in ("suit_skin", "skin_hands", "skin_head"):
            m.add("plastic", s["pos"], s["nrm"], s["uv"], s["idx"], "#2B2D30")
    return m


def arrow(m, mat, size, at, rot, turn):
    """Straight arrow in a square of `size`, pointing up before `turn` degrees anticlockwise."""
    k = size / 2
    out = [(-0.16 * k, k), (0.16 * k, k), (0.16 * k, -0.45 * k), (0.62 * k, 0.02 * k), (0.84 * k, -0.2 * k), (0, -k), (-0.84 * k, -0.2 * k), (-0.62 * k, 0.02 * k), (-0.16 * k, -0.45 * k)]
    return m.prism(mat, out, 0, at, rot @ rz(turn) @ rx(90))


def hanging(m, w, h, faces, cord):
    """Black sign h high and at least w wide, hung by two rods `cord` long from y = 0. faces: what each side says, +Z first,
    as a list of (kind, value), with None between things that do not belong together. Each is as wide as its words need."""
    y = -cord - h / 2
    wide = {"arrow": lambda v: h * 0.52, "badge": lambda v: h * 0.72}
    rows = []
    for face in faces:
        x, row = 0.0, []
        for k, one in enumerate(face):
            if one is None:
                x += h * 0.55
                continue
            size = wide.get(one[0], lambda v: text_width(v, h * 0.36))(one[1])
            row.append((x + (size / 2 if one[0] in wide else 0), *one))
            x += size + (h * 0.22 if k + 1 < len(face) else 0)
        rows.append([(at - x / 2, *one) for at, *one in row])
        w = max(w, x + h * 0.8)
    m.box("black", (w, h, 0.14), (0, y, 0), bevel=0.012)
    for s in (-1, 1):
        m.rod("steel_dark", (s * w * 0.42, 0, 0), (s * w * 0.42, -cord, 0), 0.01, seg=6)
    for q, face in zip((I3, ry(180)), rows):
        for x, kind, v in face:
            at = np.array([0, y, 0]) + q @ np.array([x, 0, 0.0725])
            if kind == "arrow":
                arrow(m, "sign_ink", h * 0.52, at, q, v)
            elif kind == "badge":
                m.box("sign_amber", (h * 0.72, h * 0.72, 0.004), at, q, bevel=0)
                m.text("black", v, h * 0.44, at + [0, -h * 0.22, 0] + q @ np.array([0, 0, 0.0028]), q, 0.0)
            else:
                m.text("sign_amber" if kind == "amber" else "sign_ink", v, h * 0.36, at - [0, h * 0.18, 0], q, 0.0, align="l")
    return m


ARRIVALS = [("14:10", "Vantry, Oru", "B4", "Landed"), ("14:25", "Sill Station", "A2", "Docking"), ("14:40", "Corrin Yards", "D1", "On time"), ("14:55", "Lantern Gardens", "C3", "On time"),
            ("15:05", "Ostrell Bastion", "B6", "Held"), ("15:20", "Vantry, Oru", "B2", "On time"), ("15:45", "Grindstone Post", "F1", "Late 20")]


@piece(far=70)
def cc_arrivals(m):
    """The arrivals board, 2.6 by 1.5 m, hung from y = 0 on two rods. It is read from +Z; two hang back to back."""
    w, h, y = 2.6, 1.5, -2.55
    m.box("black", (w, h, 0.16), (0, y, 0), bevel=0.015)
    for s in (-1, 1):
        m.rod("steel_dark", (s * 1.05, 0, 0), (s * 1.05, y + h / 2, 0), 0.01, seg=6)
    for q in (I3,):
        put = lambda x, dy: np.array([0, y + dy, 0]) + q @ np.array([x, 0, 0.0825])
        m.box("screen_page", (w - 0.1, h - 0.1, 0.002), put(0, 0), q, bevel=0)
        up = q @ np.array([0, 0, 0.0014])
        m.text("sign_ink", "Arrivals", 0.12, put(-1.18, 0.54) + up, q, 0.0, align="l")
        m.text("sign_amber", "14:22", 0.12, put(1.18, 0.54) + up, q, 0.0, align="r")
        for i, (t, frm, dock, state) in enumerate(ARRIVALS):
            dy = 0.34 - 0.155 * i
            mat = "sign_green" if state in ("Landed", "On time", "Docking") else "sign_amber"
            m.text("sign_ink", t, 0.078, put(-1.18, dy) + up, q, 0.0, align="l")
            m.text("sign_ink", frm, 0.078, put(-0.78, dy) + up, q, 0.0, align="l")
            m.text("sign_ink", dock, 0.078, put(0.44, dy) + up, q, 0.0, align="l")
            m.text(mat if mat != "sign_green" else "sign_go", state, 0.078, put(0.72, dy) + up, q, 0.0, align="l")


# ---------------------------------------------------------------- the ship seller
# What stands on the shelves, row by row from below: name, its model, its real length in metres and the model's
# The ships that are for sale: six on the shelves, and the Relay on the plinth. (name, model, metres long, length of the model)
FLEET = [[("Stray", "stray", 10, 0.55), ("Conger", "conger", 30, 1.0), ("Wren", "wren", 14, 0.65)],
         [("Linnet", "linnet", 15, 0.7), ("Arc 44", "arc_44", 19, 0.8), ("Fry", "fry", 17, 0.75)]]


def cc_fleet(m):
    """Models of ships for the seller's shelves, 1.6 m apart along x, seen from +Z."""
    for y, names in zip((1.35, 2.15), FLEET):
        for k, (_, key, _, length) in enumerate(names):
            at = np.array([-1.6 + 1.6 * k, y + 0.0175, 0.0])
            m.cyl("steel_dark", 0.05, 0.008, at, seg=20)
            m.cyl("steel_clean", 0.006, 0.1, at, seg=8)
            m.merge(ship(key, length), at + (0, 0.09, 0), ry(90))
    return m


KIT.add("cc_fleet", cc_fleet(Mesh()), far=30, shadow=False)


@piece(far=45)
def cc_ship_plinth(m):
    """A Relay, 1.5 m long, under a glass case on a plinth."""
    m.box("white_panel", (1.9, 0.72, 1.15), (0, 0.4, 0), bevel=0.012)
    m.box("steel_dark", (1.8, 0.05, 1.05), (0, 0.025, 0), bevel=0)
    m.box("timber_pale", (1.94, 0.04, 1.19), (0, 0.78, 0), bevel=0.008)
    m.cyl("steel_clean", 0.012, 0.16, (0, 0.8, 0), seg=10)
    m.merge(ship("relay", 1.5), (0, 0.94, 0), ry(90))
    m.box("glass_hall", (1.8, 0.62, 1.05), (0, 1.11, 0), bevel=0, skip="-y")
    m.text("black", "Relay", 0.12, (-0.86, 0.56, 0.5765), depth=0.0, align="l")
    m.text("steel_dark", "Thirty metres. Built to get there first.", 0.045, (-0.86, 0.47, 0.5765), depth=0.0, align="l")
    m.collide((1.94, 1.42, 1.19), (0, 0.71, 0))


# ---------------------------------------------------------------- the lifts to the hangars
CAR_W, CAR_D, CAR_H = 2.3, 2.3, 2.5       # inside a car
DOOR_W, DOOR_H = 1.5, 2.2


@piece(far=90)
def cc_car(m):
    """Inside of a lift car, the same at both ends. Origin in the middle of its floor, door to +Z. The slot in its back wall shows
    the lamps of the shaft going by; `run_lamps` makes those."""
    w, d, h, t = CAR_W, CAR_D, CAR_H, 0.06
    m.box("rubber", (w, 0.036, d), (0, -0.012, 0), bevel=0, skip="-y")  # 6 mm over the floor of a building that runs on under it
    for i in range(9):
        m.box("steel_dark", (w - 0.3, 0.006, 0.012), (0, 0.009, -0.9 + 0.225 * i), bevel=0)
    m.box("white_panel", (w, 0.06, d), (0, h + 0.03, 0), bevel=0)
    m.box("lamp_cool", (1.3, 0.012, 1.3), (0, h - 0.004, 0), bevel=0, color=0.45)
    for s in (-1, 1):
        m.box("steel_dark", (0.03, 0.03, 1.36), (s * 0.665, h - 0.012, 0), bevel=0)
        m.box("steel_dark", (1.36, 0.03, 0.03), (0, h - 0.012, s * 0.665), bevel=0)
        # side walls: timber below, white above, a rail between
        x = s * (w / 2 + t / 2)
        m.box("timber", (t, 1.0, d), (x, 0.5, 0), bevel=0)
        m.box("white_panel", (t, h - 1.0, d), (x, 1.0 + (h - 1.0) / 2, 0), bevel=0)
        m.box("steel_clean", (0.012, 0.1, d), (s * (w / 2 - 0.006), 0.05, 0), bevel=0)
        m.rod("steel_clean", (s * (w / 2 - 0.07), 0.98, -d / 2 + 0.15), (s * (w / 2 - 0.07), 0.98, d / 2 - 0.15), 0.018, seg=10, caps=True)
        for z in (-0.75, 0.75):
            m.rod("steel_clean", (s * (w / 2 - 0.07), 0.98, z), (s * (w / 2), 0.98, z), 0.012, seg=8)
        m.collide((0.14, h, d), (s * (w / 2 + 0.07), h / 2, 0))
        face = ry(-90 * s)  # a framed notice on each side, and a seam either side of it
        for z in (-0.62, 0.62):
            m.box("steel_satin", (0.006, h - 1.03, 0.014), (s * (w / 2 - 0.003), 1.02 + (h - 1.03) / 2, z), bevel=0)
        m.box("steel_dark", (0.016, 0.74, 0.58), (s * (w / 2 - 0.008), 1.6, 0), bevel=0.004)
        m.printed("corrin", "c_table" if s < 0 else "c_hire", at=(s * (w / 2 - 0.017), 1.6, 0), rot=face, hold="flat", shadow=False)
    # back wall with the slot
    z, a, b = -d / 2 - t / 2, 0.3, 0.62  # the slot, x from a to b
    for x0, x1, y0, y1 in ((-w / 2, a, 1.0, h), (b, w / 2, 1.0, h), (a, b, 2.2, h)):
        m.box("white_panel", (x1 - x0, y1 - y0, t), ((x0 + x1) / 2, (y0 + y1) / 2, z), bevel=0)
    m.box("timber", (w, 1.0, t), (0, 0.5, z), bevel=0)
    m.box("steel_clean", (w, 0.1, 0.012), (0, 0.05, -d / 2 + 0.006), bevel=0)
    m.box("steel_dark", (0.04, 1.16, 0.03), (a, 1.6, -d / 2), bevel=0)
    m.box("steel_dark", (0.04, 1.16, 0.03), (b, 1.6, -d / 2), bevel=0)
    m.box("steel_dark", (b - a + 0.04, 0.04, 0.03), ((a + b) / 2, 2.2, -d / 2), bevel=0)
    m.box("steel_dark", (b - a + 0.04, 0.04, 0.03), ((a + b) / 2, 1.0, -d / 2), bevel=0)
    m.box("glass_hall", (b - a, 1.2, 0.008), ((a + b) / 2, 1.6, -d / 2 - 0.02), bevel=0, skip="-x+x-y+y")
    m.box("steel_satin", (b - a + 0.3, 2.6, 0.02), ((a + b) / 2, 1.5, -d / 2 - 0.34), bevel=0, color=0.7)  # plain, or it would stand still while the lamps go by
    for s, x in ((-1, a - 0.15), (1, b + 0.15)):
        m.box("steel_satin", (0.02, 2.6, 0.28), (x, 1.5, -d / 2 - 0.2), bevel=0)
        m.box("steel_dark", (0.03, 2.6, 0.03), (x - 0.02 * s, 1.5, -d / 2 - 0.27), bevel=0)  # the rail the car runs on
    m.collide((w + 0.28, h, 0.14), (0, h / 2, -d / 2 - 0.07))
    # the front, either side of the door and over it
    for s in (-1, 1):
        k = (w - DOOR_W) / 2
        m.box("steel_clean", (k, h, t), (s * (DOOR_W / 2 + k / 2), h / 2, d / 2 + t / 2), bevel=0)
        m.collide((k, h, 0.1), (s * (DOOR_W / 2 + k / 2), h / 2, d / 2 + 0.05))
    m.box("steel_clean", (DOOR_W, h - DOOR_H, t), (0, (h + DOOR_H) / 2, d / 2 + t / 2), bevel=0)
    m.collide((DOOR_W, h - DOOR_H, 0.1), (0, (h + DOOR_H) / 2, d / 2 + 0.05)).collide((w, 0.1, d), (0, h + 0.09, 0)).collide((w + 0.2, 0.2, d + 0.5), (0, -0.1, 0.15))
    # controls beside the slot: one button, because there is one other place to go
    m.box("steel_clean", (0.26, 0.5, 0.012), (-0.35, 1.3, -d / 2 + 0.006), bevel=0.004)
    m.box("screen_page", (0.2, 0.12, 0.004), (-0.35, 1.45, -d / 2 + 0.013), bevel=0)
    m.cyl("steel_dark", 0.05, 0.012, (-0.35, 1.25, -d / 2 + 0.012), rx(90), seg=24)
    m.cyl("lamp_green", 0.036, 0.008, (-0.35, 1.25, -d / 2 + 0.024), rx(90), seg=24, color=0.3)
    m.text("black", "GO", 0.03, (-0.35, 1.135, -d / 2 + 0.0125), depth=0.0)
    m.text("black", "12 PEOPLE  1 000 KG", 0.03, (-0.72, 2.1, -d / 2 + 0.0005), depth=0.0)
    return m


def run_lamps(low=-0.75, step=1.5, many=10):
    """Lamps on the shaft's wall, 1.5 m apart for 13.5 m, which slide past the slot of a car. Built round the slot's middle."""
    m = Mesh()
    for i in range(many):
        y = low + step * i
        m.box("lamp_cool", (0.3, 0.07, 0.02), (0, y, 0), bevel=0, color=0.35)
        m.box("steel_dark", (0.4, 0.05, 0.03), (0, y - 0.35, 0), bevel=0)
    return m


def car_leaf(side, lettered=""):
    """One leaf of a lift door, `side` -1 or 1, in the frame of the car. Origin at the middle of the leaf's foot."""
    m = Mesh()
    w = DOOR_W / 2 + 0.03
    m.box("steel_satin", (w, DOOR_H + 0.02, 0.05), (0, DOOR_H / 2 + 0.01, 0), bevel=0.006)
    for s in (-1, 1):
        m.box("white_panel", (w - 0.16, 1.0, 0.006), (0, 1.55, s * 0.0275), bevel=0.002)
        m.box("teal", (w - 0.16, 0.7, 0.006), (0, 0.58, s * 0.0275), bevel=0.002)
        m.box("rubber", (w - 0.16, 0.14, 0.008), (0, 0.13, s * 0.0275), bevel=0.002)  # where boots land
    m.box("rubber", (0.014, DOOR_H, 0.054), (side * (w / 2 - 0.006), DOOR_H / 2, 0), bevel=0)
    m.box("rubber", (0.012, DOOR_H, 0.04), (-side * (w / 2 + 0.002), DOOR_H / 2, 0), bevel=0)
    m.collide((w, DOOR_H, 0.08), (0, DOOR_H / 2, 0))
    return m


def add_ride(p, name, at, rot, yaw, title, label, lamps=None, run=10.5):
    """A lift car standing in place `p` with its floor's middle `at` and its door the way `yaw` points +Z. Names: see tl_sim::ride."""
    at = np.asarray(at, float)
    p.put("cc_car", at, rot=rot)
    words = Mesh()
    words.text("screen_ink", title, 0.028 if len(title) < 12 else 0.021, at + rot @ np.array([-0.35, 1.435, -CAR_D / 2 + 0.0156]), rot, 0.0)
    p.own_mesh(f"car_{name}", words, far=20, shadow=False)
    z = CAR_D / 2 + 0.115
    use = at + rot @ np.array([0, 0, z])
    for side, n in ((-1, "a"), (1, "b")):
        leaf = Mesh().merge(car_leaf(side), (0, 0, 0), rot)
        x = side * (DOOR_W / 4 + 0.015)
        p.moving(f"door_ride_{name}_{n}", "door", leaf, at + rot @ np.array([x, 0, z]), rot @ np.array([side * 0.74, 0, 0]), 1.6, radius=1.9, use_at=use)
        p.points[-1]["label"] = "Lift door"
    lamps = Mesh().merge(lamps or run_lamps(), (0, 0, 0), rot)
    p.moving(f"ride_{name}", "lift", lamps, at + rot @ np.array([0.46, 0.0, -CAR_D / 2 - 0.3]), rot @ np.array([0, -run, 0]), 9.0, radius=1.6, use_at=at + rot @ np.array([-0.3, 0, -0.5]))
    p.points[-1]["label"] = label
    p.spawn(f"car_{name}", at, yaw)
    size = np.abs(rot) @ np.array([CAR_W, CAR_H, CAR_D])
    p.volume(f"car_{name}", "car", at + rot @ np.array([0, CAR_H / 2, 0]), size)
    p.light(at + rot @ np.array([0, CAR_H - 0.25, 0]), "#F2F5FF", 0.9, 3.4, far=30)
