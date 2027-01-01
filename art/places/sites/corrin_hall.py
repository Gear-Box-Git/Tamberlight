"""The arrivals hall of Corrin Ring, on the inside of the turning wheel.

Frame: origin on the floor in the middle of the hall. +Y points in, to the hub, which is up. Z runs along the wheel and the floor
rises both ways. +X points along the axle: windows at -X, shops, lifts and the gallery at +X. The wheel's turning gives the
weight, so there is no gravity volume here. Where the hall stands on the wheel is in `crates/tl-sim/src/scene.rs`.

Bays are 6 m, 0 to 15 from the -Z end. Shops from the -Z end: the stair to the gallery (0, 1), the outfitter (2), the gunsmith
(3), the market (4), the freight desk (5), jobs (6), the lifts to the hangars (7, 8), customs (9), the Long Table (10 to 13)
and the stair at the other end (14, 15). Upstairs over the Long Table are the lodgings, where players wake.
"""
import math

import numpy as np

from ..kit.borrow import garment, gear
from ..kit.mesh import I3, SERIF, Mesh, rx, ry, rz
from ..kit.place import Place
from ..kits import concourse as cc
from ..kits import props as pp
from ..kits.concourse import BAY, GX, GY, KIT, PX, R, SPRING, SX, WL, WR, XC, bent, curve, stand
from ..kits.hangar import KIT as HANGAR
from ..kits.station import KIT as STATION
from ..kits.station import stairs

SUNLESS = True  # the wheel would turn the Sun through its windows every 30 s, so the client keeps sunlight out of these rooms
BAYS = 16
END = BAY * BAYS / 2
mid = lambda i: (i + 0.5) * BAY - END
CAFE = (mid(10) - 3, mid(13) + 3)
STAIRS = ((-46.6, 1), (46.6, -1))   # foot of each stair, and which way it climbs


def put(p, piece, s, x=0.0, y=0.0, yaw=0.0, **k):
    at, rot = stand(s, x, y)
    p.put(piece, at, rot=rot @ ry(yaw), **k)


def add(m, part, s, x=0.0, y=0.0, yaw=0.0, col=True):
    at, rot = stand(s, x, y)
    m.merge(part, at, rot @ ry(yaw), col=col)


def spot(s, x, y=0.0):
    return stand(s, x, y)[0]


def shell(p):
    for i in range(BAYS):
        s = mid(i)
        for name in ("cc_vault", "cc_window", "cc_back"):
            put(p, name, s)
        if not 10 <= i <= 13:
            put(p, "cc_floor", s)
        if i not in (0, 1, 14, 15):
            put(p, "cc_gallery", s)
    for i in range(1, BAYS):
        put(p, "cc_rib", mid(i) - 3)
        put(p, "cc_pillar", mid(i) - 3)
    # the gallery over the two stairs, with a well in each
    x0, x1 = 9.0, 10.7
    for i, name in ((0, "a"), (1, "b"), (14, "c"), (15, "d")):
        way = 1 if i < 8 else -1
        # the well, in this bay's own metres: both stairs are drawn from the end of the hall inwards
        if i in (1, 14):
            z = way * -0.64
            lo, hi = (-3, z) if way > 0 else (z, 3)
            full = (z, 3) if way > 0 else (-3, z)
        else:
            lo, hi, full = -3, 3, None
        hole = [(GX + 0.35, x0, -3, 3), (x1, WR, -3, 3)] + ([(x0, x1, *full)] if full else [])
        m = Mesh()
        cc.gallery(m, hole)
        q = Mesh()
        for x in (x0, x1):
            for a, b in ((lo, (lo + hi) / 2), ((lo + hi) / 2, hi)):
                q.box("plaster_white", (0.02, 0.4, b - a), (x, GY - 0.2, (a + b) / 2), bevel=0, skip="-y+y-z+z")
                q.box("glass_hall", (0.016, 0.98, b - a - 0.04), (x + (0.06 if x > x0 else -0.06), GY + 0.51, (a + b) / 2), bevel=0, skip="-y")
                q.box("timber_pale", (0.07, 0.05, b - a), (x + (0.06 if x > x0 else -0.06), GY + 1.03, (a + b) / 2), bevel=0.01)
                q.collide((0.1, 1.08, b - a), (x + (0.06 if x > x0 else -0.06), GY + 0.54, (a + b) / 2))
        if i in (0, 15):  # the far end of the well
            e = lo if way > 0 else hi
        m.merge(q)
        at, rot = stand(mid(i))
        p.own_mesh(f"gallery_{name}", Mesh().merge(curve(m), at, rot))


def stair(p):
    """A straight stair at each end of the hall, up to the gallery."""
    n, run, w = 24, 0.29, 1.5
    x = 9.85
    for k, (foot, way) in enumerate(STAIRS):
        m = Mesh()
        rise = GY / n
        length = run * n
        pts = []
        for j in range(n):
            s = foot + way * run * (j + 0.5)
            at, rot = stand(s, x, rise * (j + 1))
            m.box("terrazzo_hall", (w, 0.045, run + 0.07), at - rot @ np.array([0, 0.0225, 0]), rot, bevel=0.006)
            m.box("black", (w - 0.1, 0.002, 0.04), at + rot @ np.array([0, 0.001, -way * (run / 2 - 0.03)]), rot, bevel=0)
            m.box("white_panel", (w - 0.04, rise - 0.02, 0.02), at + rot @ np.array([0, -0.045 - (rise - 0.045) / 2, way * (run / 2 - 0.01)]), rot, bevel=0)
            m.collide((w, rise, run + 0.02), at - rot @ np.array([0, rise / 2, 0]), rot)
            pts.append(at)
        for sx in (-1, 1):  # strings, glass and rails
            line = [stand(foot + way * length * u, x + sx * (w / 2 + 0.03), GY * u) for u in np.linspace(0, 1, 7)]
            for (a, q), (b, _) in zip(line, line[1:]):
                up = q @ np.array([0, 1.0, 0])
                m.beam("white_panel", a - up * 0.02, b - up * 0.02, 0.05, 0.34)
                m.beam("timber_pale", a + up * 1.02, b + up * 1.02, 0.06, 0.05)
                # glass between string and rail
                c, d = b - a, up
                L = np.linalg.norm(c)
                e = np.cross(c, d)
                nrm = e / np.linalg.norm(e)
                P = np.array([a + up * 0.14, b + up * 0.14, b + up * 0.98, a + up * 0.98])
                for sg in (-1, 1):
                    m.add("glass_hall", P + nrm * sg * 0.006, np.tile(nrm * sg, (4, 1)), [(0, 0), (L, 0), (L, 1), (0, 1)], [(0, 1, 2), (0, 2, 3)])
                h = (a + b) / 2 + up * 0.5
                c = c / L
                t = np.cross(np.array([1.0, 0, 0]), c)
                m.collide((0.08, 1.05, L), h, np.column_stack([[1, 0, 0], np.cross(c, [1, 0, 0]), c]))
        # a landing nosing, and the closed underside
        for (a, q), (b, _) in zip([stand(foot + way * length * u, x, GY * u - 0.2) for u in np.linspace(0, 1, 7)][:-1], [stand(foot + way * length * u, x, GY * u - 0.2) for u in np.linspace(0, 1, 7)][1:]):
            m.beam("plaster_white", a, b, w, 0.03)
        p.own_mesh(f"stair_{'ab'[k]}", m)


def ends(p):
    """The bulkheads at both ends: a white wall with a wide pair of doors that lead on round the wheel."""
    outline = [(WL - 0.12, -0.04), (WL - 0.12, SPRING)] + [cc.vault(t, 0.12) for t in np.linspace(0, 1, 49)] + [(WR + 0.12, SPRING), (WR + 0.12, -0.04)]
    for k, (s, way, name, sub) in enumerate(((-END, 1, "Docks A to F", "Crew and passengers with a pass"), (END, -1, "Ring road", "To the clinic and the yard"))):
        m = Mesh()
        w, h, x0 = 2.4, 3.0, 0.0
        # the wall round the opening
        pts = np.array(outline)
        hole = [(x0 - w, 0.001), (x0 - w, h), (x0 + w, h), (x0 + w, 0.001)]
        q = Mesh()
        q.prism("plaster_white", np.column_stack([pts[:, 0], -pts[:, 1]]), 0.0, rot=rx(90), holes=[[(a, -b) for a, b in hole]])
        m.merge(q, (0, 0, 0), I3)
        for x in (x0 - w, x0 + w):
            m.box("steel_dark", (0.16, h + 0.08, 0.24), (x, h / 2, 0.02), bevel=0.01)
        m.box("steel_dark", (2 * w + 0.16, 0.16, 0.24), (x0, h, 0.02), bevel=0.01)
        for side in (-1, 1):  # two shut leaves with tall windows, dark behind
            c = x0 + side * w / 2
            m.box("white_panel", (w - 0.1, h - 0.09, 0.08), (c, h / 2 - 0.03, -0.06), bevel=0.01)
            m.box("glass_dark", (0.5, 1.7, 0.02), (c - side * 0.6, 1.5, -0.012), bevel=0.004)
            for y in (0.65, 2.35):
                m.box("steel_clean", (0.56, 0.03, 0.03), (c - side * 0.6, y, -0.01), bevel=0.004)
            m.box("steel_clean", (w - 0.12, 0.28, 0.01), (c, 0.17, -0.016), bevel=0)
        m.box("black", (2 * w + 0.3, h + 0.3, 0.02), (x0, h / 2 - 0.05, -0.14), bevel=0)  # nothing shows round the leaves
        m.box("rubber", (0.03, h - 0.1, 0.09), (x0, h / 2 - 0.04, -0.055), bevel=0)
        m.box("black", (2 * w + 1.4, 0.62, 0.1), (x0, h + 0.62, 0.05), bevel=0.012)
        m.text("sign_ink", name, 0.24, (x0, h + 0.56, 0.1025), depth=0.0)
        m.text("sign_amber", sub, 0.1, (x0, h + 0.39, 0.1025), depth=0.0)
        m.box("steel_dark", (0.2, 0.3, 0.05), (x0 + w + 0.5, 1.25, 0.025), bevel=0.01)  # the reader that lets the crew through
        m.box("screen_page", (0.14, 0.1, 0.004), (x0 + w + 0.5, 1.31, 0.052), bevel=0)
        m.box("lamp_red", (0.05, 0.012, 0.004), (x0 + w + 0.5, 1.2, 0.052), bevel=0, color=0.6)
        m.box("steel_clean", (WR - WL, 0.12, 0.012), (XC, 0.06, 0.006), bevel=0) if False else None
        for a, b in ((WL, x0 - w - 0.1), (x0 + w + 0.1, WR)):
            m.box("steel_clean", (b - a, 0.12, 0.014), ((a + b) / 2, 0.06, 0.007), bevel=0)
        m.collide((WR - WL + 1, 11, 0.4), (XC, 5.0, -0.2))
        # where the gallery meets the wall
        at, rot = stand(s)
        p.own_mesh(f"end_{'ab'[k]}", Mesh().merge(m, at, rot @ ry(0 if way > 0 else 180)) if way > 0 else mirrored(m, at, rot))


def mirrored(m, at, rot):
    """The other end's wall: turned to face -Z with its shape, which is not the same from left to right, kept in place."""
    out = Mesh()
    t = Mesh()
    for mat, ps in m.parts.items():
        for p, n, uv, c, i in ps:
            wall = mat == "plaster_white" or (mat == "steel_clean" and np.ptp(p[:, 0]) > 5)
            q = np.array([1.0, 1, -1]) if wall else np.array([-1.0, 1, -1])
            t.parts.setdefault(mat, []).append((p * q, n * q, uv, c, i))
    for c, h, r in m.col:
        t.col.append((c * [1, 1, -1], h, r))
    return out.merge(t, at, rot)


def build():
    from . import corrin_hall_fill as fill
    from . import corrin_lodgings
    p = Place("corrin_hall", [STATION, KIT, HANGAR, corrin_lodgings.KIT])
    p.round = R
    shell(p)
    stair(p)
    ends(p)
    fill.fill(p)
    corrin_lodgings.KIT.save()
    p.volume("interior_hall", "interior", (XC, 7.0, 0), (WR - WL + 0.6, 15.5, 2 * END + 0.6))
    p.view("hero", spot(40, -1.0, 2.2), spot(-10, 0.5, 2.2), 72)
    p.view("table", spot(10, 7.2, 2.0), spot(26, 10.5, 0.9), 75)
    p.view("lifts", spot(-1, 0.5, 1.7), spot(0, 14, 1.5), 75)
    p.view("shops", spot(-12, 1.0, 1.7), spot(-28, 11, 1.4), 72)
    p.view("gallery", spot(-20, 12.5, GY + 1.7), spot(20, 3, 3.0), 75)
    return p
