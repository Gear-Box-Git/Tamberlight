"""The Warm Pools: a weather post for four on Sill. Three small glass domes on legs, one over a hot spring.

Origin under the pool dome, ground at y=0, floors at y=1.6. Steps and the pad are towards +Z.
"""
import math

import numpy as np

from ..kit import drift
from ..kit.mesh import Mesh, rx, ry, rz, smooth_path
from ..kit.place import Place
from ..kits import lantern_domes as ld
from ..kits import props
from ..kits import props_lantern as L
from ..kits.lantern import KIT as GARDEN, path_light
from ..kits.lantern_domes import CREAM, side
from ..kits.station import KIT as STATION

PLACEMENT = {"body": 3, "lat": 47.544, "lon": 11.850, "elevation": 144.2, "heading": 0.0}
F, N, H = 1.6, 12, 2.9
RP, RS = 7.0, 4.6                       # pool dome, side domes
GAP = 3.2                               # length of the links
SX = RP + 0.24 + GAP + 0.24 + RS
PORCH = 4.0
PAD_Z = 37.0


def ring_floor(m, inner, outer, n, y, mat, color=1.0):
    """Floor with a round hole, as n flat wedges."""
    t = math.tan(math.pi / n)
    for i in range(n):
        q = side(n, i)
        m.prism(mat, [(-inner * t, inner), (inner * t, inner), (outer * t, outer), (-outer * t, outer)], 0.3, (0, y - 0.3, 0), q, color=color)
        m.collide((2 * outer * t, 0.3, outer - inner), q @ np.array([0, y - 0.15, (inner + outer) / 2]), q)


def legs(m, at, r, k):
    for i in range(k):
        d = ry(360 * (i + 0.5) / k) @ np.array([0, 0, r])
        a = np.asarray(at) + d
        m.rod("steel_dark", a * [1, 0, 1], a * [1, 0, 1] + [0, F - 0.25, 0], 0.13, seg=8)
        m.beam("steel_dark", a * [1, 0, 1] + [0, 0.15, 0], np.asarray(at) * [1, 0, 1] + d * 0.62 + [0, F - 0.35, 0], 0.1)
        m.cyl("concrete", 0.35, 0.16, a * [1, 0, 1], seg=12)
        m.collide((0.4, F, 0.4), a * [1, 0, 1] + [0, F / 2, 0])


def spring_cone(m, x, z, h):
    """A spring that built itself a chimney and ran dry: lumpy steps of crust, a torn lip round an open throat, and stains where it ran over."""
    runs = [(k * 2.4 + x, 0.16 + 0.05 * (k % 3), 0.45 + 0.18 * (k % 4)) for k in range(7)]  # where it ran down, how wide, how far

    def out(a, t):  # t: 0 at the foot, 1 at the lip
        r = h * (0.84 - 0.93 * t + 0.37 * t * t)
        r *= 1 + 0.09 * math.sin(2 * a + x) * (1 - 0.5 * t) + 0.06 * math.sin(5 * a + 4 * t + z) + 0.025 * math.sin(11 * a - 9 * t)
        r += 0.018 * h * (1 - t) * (1 + math.sin(t * 34 + 1.3 * math.sin(3 * a + z)))  # one crust over another
        return r

    def lip(a):
        return h * (1 + 0.03 * math.sin(2 * a + z) + 0.014 * math.sin(5 * a + x) - 0.07 * max(0.0, math.cos(a - x)) ** 6)

    def skin(u, v):
        a = 2 * math.pi * (u % 1)
        if v <= 0.8:
            t = v / 0.8
            r, y = out(a, t), -0.1 + (lip(a) + 0.1) * t
        else:  # over the lip and down the throat
            t = (v - 0.8) / 0.2
            r, y = out(a, 1) * (1 - 0.3 * min(1, 3 * t)) * (1 - 0.35 * t), lip(a) + 0.03 * h * math.sin(math.pi * min(1, 3 * t)) - 0.55 * h * max(0.0, t - 0.2)
        return x + r * math.cos(a), y, z - r * math.sin(a)

    def paint(u, v):
        a, t = 2 * math.pi * (u % 1), min(1, v / 0.8)
        c = L._rgb("#EEF1EE") * (0.86 + 0.1 * math.sin(t * 34 + 1.3 * math.sin(3 * a + z)))
        for at, wide, far in runs:
            d = abs((a - at + math.pi) % (2 * math.pi) - math.pi)
            k = max(0.0, 1 - d / wide) * max(0.0, min(1.0, (t - 1 + far) / 0.25)) * 0.8
            c = c * (1 - k) + L._rgb("#C79A5B" if wide < 0.2 else "#8FB3A2") * k
        return c * (1 if v <= 0.8 else max(0.05, 1 - 5.5 * (v - 0.8)))

    q = Mesh().sheet("ceramic_bone", skin, 72, 40, color=paint, both=False)
    for ps in q.parts["ceramic_bone"]:  # face out of the cone, and into the throat
        skirt = np.arange(len(ps[1])) % 41 < 24
        if np.einsum("ij,ij->i", ps[1], ps[0] - [x, 0, z])[skirt].mean() < 0:
            ps[1][:] *= -1
    m.merge(q)
    m.cyl("black", h * 0.16, 0.01, (x, h * 0.55, z), seg=20)


def build():
    p = Place("lantern_warm_pools", [GARDEN, ld.KIT, STATION])
    m, snow, turn = Mesh(), drift.lie(p, drift.ICE)["color"], drift.lie(p, drift.ICE)["turn"]
    ld.footing(m, 25, mat="blown_snow", color=snow, turn=turn)
    ld.drift(m, [(25, 0), (18, PAD_Z)], 32, 0, **drift.lie(p, drift.ICE))
    ld.disc(m, "blown_snow", 18, 24, -0.012, 4.0, snow, True, (0, 0, PAD_Z), turn)
    ld.pad(m, 17, "1", (0, 0, PAD_Z), 180, solid=False)
    # pool dome
    POOL = 3.3
    ring_floor(m, POOL, RP + 0.26, N, F, "timber_pale")
    ld.ring_wall(m, RP, N, H, doors=(0, 3, 9), y=F)
    ld.dome(m, RP + 0.1, 4.6, F + H + 0.2)
    t = math.tan(math.pi / N)
    for i in range(N):
        q = side(N, i)
        m.box("concrete", (2 * POOL * t + 0.1, 0.24, 0.4), q @ np.array([0, F + 0.06, POOL]), q, bevel=0.05, color="#E8E2D8")
        m.box("tile_white", (2 * POOL * t, F, 0.1), q @ np.array([0, F / 2, POOL - 0.05]), q, bevel=0, color="#8FB8B4")
        m.box("steel_dark", (2 * (POOL + 0.1) * t, F - 0.31, 0.1), q @ np.array([0, F / 2 - 0.155, POOL + 0.05]), q, bevel=0, skip="+y")
        a, b = (POOL - 0.75) * t, (POOL - 0.05) * t        # a true wedge, so the bench has no notches at the corners
        m.prism("tile_white", [(-a, -0.35), (a, -0.35), (b, 0.35), (-b, 0.35)], 0.35, q @ np.array([0, F - 0.945, POOL - 0.4]), q, color="#8FB8B4")
        m.collide((2 * POOL * t, 0.35, 0.8), q @ np.array([0, F - 0.77, POOL - 0.4]), q)
        m.collide((2 * POOL * t, F, 0.1), q @ np.array([0, F / 2 - 0.1, POOL + 0.03]), q)
    ld.disc(m, "tile_white", POOL - 0.05, N, F - 1.25, 0.1, "#7FAFAA")          # a 90 cm soak, seats all round
    ld.stair(m, 1.25, 1.6, 1.4, (0, F - 1.25, -POOL + 2.0), 0, mat="tile_white", under="tile_white")
    m.lathe("glass", [(POOL - 0.1, F - 0.36), (0, F - 0.36)], seg=48, color="#BFE6E0")
    for i in range(6):
        L.wall_lamp(m, ry(60 * i + 30) @ np.array([0, F - 0.77, POOL - 0.75]), 60 * i + 210, scale=0.8)
    for s in (-1, 1):            # hand rails down the steps
        z0 = -POOL + 2.0
        m.tube("steel_satin", smooth_path([(0.78 * s, F + 0.0, -POOL + 0.05), (0.78 * s, F + 0.75, -POOL + 0.1), (0.78 * s, F + 0.85, -POOL + 0.35), (0.78 * s, F + 0.1, z0 - 0.4), (0.78 * s, F - 0.35, z0 + 0.12), (0.78 * s, F - 1.25, z0 + 0.15)], 5), 0.02, 12)
        m.collide((0.06, 1.0, 1.75), (0.78 * s, F + 0.35, -POOL + 0.95))
    g = np.random.default_rng(50)
    for i in (1.5, 4.5, 7.5, 10.5):       # ferns in the corners
        c = ry(30 * i) @ np.array([0, F + 0.35, RP - 0.9])
        L.clay_pot(m, c - [0, 0.35, 0], 0, 0.36, 0.52, None, int(i))
        L.fern(m, c + [0, 0.12, 0], 0.85, g, 17, pairs=15)
        m.collide((0.8, 0.8, 0.8), c)
    p.put("ld_hammock", (-3.4, F, 4.4), 52)
    p.point("seat_pool", "seat", (1.6, F, 4.4), 1.4, yaw=0.0)
    p.light((0, F + 4.6, 0), "#FFD9A8", 4.5, 12, shadow=True, far=120)
    p.light((0, F - 0.6, 0), "#7FE0D0", 1.6, 5, far=60)
    legs(m, (0, 0, 0), RP - 0.6, 8)
    # side domes and links
    for s, kind in ((1, "watch"), (-1, "sleep")):
        c = np.array([s * SX, 0, 0.0])
        ld.disc(m, "timber_pale", RS + 0.26, N, F, 0.3, at=c)
        ld.ring_wall(m, RS, N, H, doors=(9 if s > 0 else 3,), y=F, at=c)
        ld.dome(m, RS + 0.1, 3.2, F + H + 0.2, ribs=8, rings=3, at=c)
        legs(m, c, RS - 0.5, 6)
        k = ld.tunnel(Mesh(), 3.2, GAP, 2.15, 1.0, look="white")
        k.box("steel_dark", (3.5, 0.3, GAP - 0.05), (0, -0.152, 0), bevel=0).collide((3.5, 0.3, GAP), (0, -0.15, 0))
        k.box("timber_pale", (3.1, 0.022, GAP - 0.09), (0, 0.004, 0), bevel=0.004)
        m.merge(k, (s * (RP + 0.24 + GAP / 2), F, 0), ry(90))
        p.light(c + [0, F + 3.2, 0], "#FFE2B8" if s > 0 else "#FFC98A", 2.4, 8, far=80)
        p.volume(f"interior_{kind}", "interior", c + [0, F + 3, 0], (2 * RS, 6.4, 2 * RS))
    # weather room
    w = np.array([SX, F, 0])
    for i in (1, 2, 3, 4, 5):
        q = side(N, i)
        o = lambda x, y, z: w + q @ np.array([x, y, z])
        k = i - 1
        yaw = 30 * i + 180
        for z in (-0.28, 0.0, 0.28):
            m.box("timber", (2.2, 0.04, 0.27), o(0, 0.865, RS - 0.5 + z), q, bevel=0.006, color=0.9 + 0.1 * (z == 0))
        for x in (-0.95, 0.95):
            for z in (-0.82, -0.16):
                m.box("steel_dark", (0.045, 0.84, 0.045), o(x, 0.42, RS + z), q, bevel=0.004)
            m.box("steel_dark", (0.036, 0.045, 0.7), o(x, 0.81, RS - 0.5), q, bevel=0.003)
        m.box("steel_dark", (1.9, 0.3, 0.02), o(0, 0.62, RS - 0.16), q, bevel=0.003)
        L.shelter_screen(m, o(-0.3, 0.885, RS - 0.36), yaw, ("lantern_wind", "lantern_snow", "lantern_spring", "lantern_air", "lantern_calls")[k], (0.72, 0.42))
        L.keys(m, o(-0.3, 0.885, RS - 0.7), yaw, 0.38)
        m.tube("black", smooth_path([o(-0.3, 1.0, RS - 0.33), o(-0.32, 0.92, RS - 0.2), o(-0.34, 0.86, RS - 0.11), o(-0.34, 0.68, RS - 0.13)], 4), 0.005, 6)
        if k == 0:              # wind dials
            for x in (0.42, 0.72):
                m.box("timber", (0.24, 0.24, 0.1), o(x, 1.005, RS - 0.35), q, bevel=0.01)
                m.lathe("steel_satin", [(0.0, 0.05), (0.098, 0.05), (0.104, 0.056), (0.108, 0.05)], o(x, 1.01, RS - 0.355), q @ rx(-90), seg=28)
                m.lathe("paper", [(0.096, 0.053), (0, 0.053)], o(x, 1.01, RS - 0.355), q @ rx(-90), seg=24, color="#E9E0C9")
                for t in range(12):
                    m.box("black", (0.004, 0.014 if t % 3 else 0.022, 0.001), o(x, 1.01, RS - 0.4085) + q @ ry(180) @ rz(30 * t) @ np.array([0, 0.08, 0]), q @ ry(180) @ rz(30 * t), bevel=0)
                m.box("red", (0.005, 0.085, 0.0015), o(x, 1.01, RS - 0.4095) + q @ ry(180) @ rz(130 * x) @ np.array([0, 0.03, 0]), q @ ry(180) @ rz(130 * x), bevel=0)
        elif k == 1:
            props.clipboard(m, o(0.55, 0.885, RS - 0.6), yaw + 8, "lan_snow")
            props.mug(m, o(0.88, 0.885, RS - 0.45), 30, "#4F6A74")
        elif k == 2:            # spring water in bottles
            for x in range(4):
                L.bottle(m, o(0.35 + 0.13 * x, 0.885, RS - 0.4 - 0.05 * (x % 2)), yaw, ("#7FB8AE", "#8FC4BC", "#6FA5A0")[x % 3], ("SPRING", "VENT", "SNOW", "POOL")[x], 0.22, 0.036)
        elif k == 3:
            L.hand_radio(m, o(0.62, 0.885, RS - 0.42), yaw)
        else:
            L.clay_pot(m, o(0.75, 0.885, RS - 0.35), 0, 0.07, 0.12, "herb", 2)
            m.box("paper", (0.24, 0.03, 0.17), o(0.42, 0.9, RS - 0.5), q @ ry(8), bevel=0.003, color="#4F6A74")
            m.box("paper", (0.2, 0.025, 0.15), o(0.43, 0.9275, RS - 0.5), q @ ry(-6), bevel=0.003, color="#8E3B2C")
        L.stool(m, o(-0.3, 0, RS - 1.25), 0, 0.5) if k in (0, 2, 3) else None
        m.collide((2.2, 0.9, 0.85), o(0, 0.45, RS - 0.45), q)
    # storm globe: Sill in its brass ring, with today's weather on it
    m.lathe("steel", [(0.42, 0.0), (0.42, 0.03), (0.3, 0.05), (0.09, 0.09), (0.055, 0.2), (0.05, 0.7), (0.08, 0.8), (0.16, 0.86), (0.18, 0.92), (0.12, 0.93), (0.05, 0.96), (0.03, 1.0)], w, seg=36, color=ld.BRONZE, crease=50)
    m.lathe("steel", [(0.505 + 0.021 * math.cos(t), 0.02 * math.sin(t)) for t in np.linspace(0, 6.2832, 9)], w + [0, 1.5, 0], rx(90), seg=48, color=ld.BRONZE, crease=80)
    m.lathe("steel", [(0.52, 1.47), (0.62, 1.47), (0.62, 1.49), (0.52, 1.49), (0.52, 1.47)], w, seg=48, color=ld.BRONZE)
    for k in range(4):
        d = ry(90 * k + 45)
        m.tube("steel", smooth_path([w + d @ np.array([0.12, 0.9, 0]), w + d @ np.array([0.42, 1.0, 0]), w + d @ np.array([0.58, 1.25, 0]), w + d @ np.array([0.57, 1.475, 0])], 5), 0.013, 8, color=ld.BRONZE)
    tilt = rz(14)
    m.rod("steel", w + [0, 1.5, 0] - tilt @ np.array([0, 0.52, 0]), w + [0, 1.5, 0] + tilt @ np.array([0, 0.52, 0]), 0.01, seg=8, color=ld.BRONZE)

    def weather(q):
        x, y, z = (q / 0.44).T
        a = np.arctan2(z, x)
        f = np.sin(3 * a + 5 * y + 1.5 * np.sin(4 * y + a)) + 0.7 * np.sin(9 * y - 2 * a) + 0.45 * np.sin(11 * a + 14 * y * np.cos(a))
        k = np.clip(f * 0.6 + 0.35 + 0.6 * (np.abs(y) > 0.8), 0, 1)[:, None]
        for c0, h0 in ((0.6, 0.35), (2.9, -0.3), (4.6, 0.1)):        # spiral storms
            d2 = np.hypot((a - c0 + np.pi) % (2 * np.pi) - np.pi, 1.3 * (y - h0))
            s = np.clip(1 - d2 / 0.42, 0, 1) * (0.5 + 0.5 * np.sin(24 * d2 + 2 * np.arctan2(y - h0, (a - c0 + np.pi) % (2 * np.pi) - np.pi)))
            k = np.maximum(k * np.clip(d2 / 0.42, 0.3, 1)[:, None], s[:, None])
        return L._rgb("#4F7A8C") * (1 - k) + L._rgb("#EEF3F5") * k
    m.merge(Mesh().sphere("enamel", 0.44, seg=72, rings=40).shade(weather), w + [0, 1.5, 0], tilt)
    m.collide((0.8, 1.9, 0.8), w + [0, 0.95, 0])
    p.point("term_weather", "terminal", w + [1.9, 0, 0], 1.7, label="Weather desk")
    # bunks
    b = np.array([-SX, F, 0])
    for k, i in enumerate((7.5, 10.5)):
        q = ry(30 * i)
        ld.round_bunk(p, m, b + q @ np.array([0, 0, RS - 0.95]), 30 * i + 180)
        p.point(f"bed_{k + 1}", "bed", b + q @ np.array([0, 0, RS - 2.0]), 1.3, label="Sleep")
    ld.stove(p, m, b + [1.2, 0, 3.0], 200, 6.95)
    c = b + [0.2, 0, -2.7]
    m.lathe("timber", [(0, 0.73), (0.5, 0.73), (0.55, 0.745), (0.55, 0.765), (0.535, 0.78), (0, 0.78)], c, seg=36, crease=50)
    m.lathe("timber_dark", [(0.055, 0.03), (0.075, 0.12), (0.045, 0.22), (0.05, 0.5), (0.09, 0.7), (0.16, 0.73)], c, seg=18, crease=60)
    for k in range(4):
        d = ry(90 * k + 45)
        L.limb(m, [c + d @ np.array([0.05, 0.12, 0]), c + d @ np.array([0.2, 0.07, 0]), c + d @ np.array([0.34, 0.02, 0])], 0.03, 0.022, 8, "timber_dark")
    props.mug(m, c + [0.2, 0.78, 0.1], 30)
    props.mug(m, c + [-0.25, 0.78, -0.05], 210, "#7E9A62")
    L.table_lantern(m, c + [0.0, 0.78, -0.2], 0)
    L.chair(m, c + [0.75, 0.0, 0.2], -100, "#B5734C")
    L.chair(m, c + [-0.8, 0.0, 0.1], 95)
    m.collide((0.9, 0.78, 0.9), b + [0.2, 0.39, -2.7])
    L.round_rug(m, b, 0, 1.4)
    # porch and steps
    z0 = RP + 0.24
    k = ld.tunnel(Mesh(), 3.6, PORCH, 1.76, 1.4, look="white")
    k.box("steel_dark", (3.9, 0.3, PORCH - 0.05), (0, -0.152, 0), bevel=0).collide((3.9, 0.3, PORCH), (0, -0.15, 0))
    k.box("grating", (3.4, 0.022, PORCH - 0.09), (0, 0.004, 0), bevel=0)
    m.merge(k, (0, F, z0 + PORCH / 2))
    ld.swing(p, "door_outer", (0, F, z0 + PORCH + 0.13), 0, 1.4)
    ld.ring_door(p, "door_inner", RP, N, 0, F, inside=True)
    zs = z0 + PORCH
    m.box("steel_dark", (6.4, 0.3, 1.5), (0.9, F - 0.15, zs + 0.75), bevel=0, solid=True)
    ld.stair(m, F, 2.7, 2.4, (0, 0, zs + 4.2), 0, mat="grating", under="steel_dark")
    ld.sign(m, "WARM POOLS", 0.32, (0, F + 3.05, zs + 0.1), w=3.0, sub="WEATHER AND WELCOME")
    p.light((0, F + 2.6, z0 + 2), "#FFE2B8", 1.6, 6, far=60)
    # springs outside: rimmed pools and cones, with one long boardwalk
    for x, z, r in ((-8.5, 14.5, 2.6), (9.0, 15.0, 2.0), (-16.5, 11.5, 1.8), (13.5, -12.5, 2.8), (-7, -15.5, 3.3)):
        def crust(u, v, x=x, z=z, r=r):      # ragged mineral rim outside, a bowl that deepens to blue inside
            a = v * 2 * math.pi
            w = 1 + 0.05 * math.sin(3 * a + x) + 0.03 * math.sin(7 * a + z) + 0.012 * math.sin(19 * a)
            s, y = [(r + 1.3, -0.03), (r + 0.95, 0.09), (r + 0.55, 0.24), (r + 0.18, 0.33), (r + 0.02, 0.34), (r - 0.08, 0.27), (r - 0.3, 0.2), (r - 0.7, 0.12), (r * 0.45, 0.07), (0.0, 0.04)][round(u * 9)]
            return x + s * w * math.cos(a), y * (1 + 0.1 * math.sin(5 * a + x) * (0 < u < 0.5)), z - s * w * math.sin(a)
        tones = ["#F2F6FA", "#E6E4DA", "#D9C9A2", "#D6BD88", "#E2D9BC", "#CFE0C8", "#8FCFC0", "#4FB0AC", "#2A8C94", "#1C6E7E"]
        q = Mesh().sheet("plastic", crust, 9, 56, color=lambda u, v: L._rgb(tones[round(u * 9)]) * (0.88 + 0.12 * math.sin(60 * v + 3 * u * 9)), both=False)
        for ps in q.parts["plastic"]:
            ps[1][ps[1][:, 1] < 0] *= -1
        m.merge(q)
        m.lathe("glass_clear", [(r * 1.0, 0.25), (0, 0.25)], (x, 0, z), seg=56, color="#CDEFEA")
        m.collide((1.5 * r, 0.36, 1.5 * r), (x, 0.18, z))
    for x, z, h in ((19.5, -9.5, 3.2), (-19, -8, 2.4), (3, -20, 2.8)):
        spring_cone(m, x, z, h)
        m.collide((h * 0.5, h, h * 0.5), (x, h / 2, z)).collide((h * 0.72, h * 0.6, h * 0.72), (x, h * 0.3, z))
        for a in (0, 45):
            m.collide((h * 0.95, h * 0.35, h * 0.95), (x, h * 0.17, z), ry(a))
    p.put("lg_path_slim", (0, 0, 17.4))
    p.put("ld_mast", (17, 0, 10), 40)
    for s in (-1, 1):
        p.put("lg_lamp_post", (2.0 * s, 0, 17.2))
    path_light(p, (0, 0, 17.2), 3.4, 10)
    p.put("lg_fuel_post", (-15.8, 0, PAD_Z), 90)
    p.point("term_fuel", "terminal", (-14.7, 0, PAD_Z), 1.8, label="Fuel pump")
    p.own_mesh("building", m)
    ld.stand_in(p, "#E4ECF4", 33, mat="paint_white")
    p.probe((0, F + 3.6, 0), (15, 9, 15), "#B8B9A8", 0.7)
    p.volume("interior_pool", "interior", (0, F + 3.2, 0), (2 * RP, 9.6, 2 * RP))
    p.volume("interior_porch", "interior", (0, F + 1.6, z0 + 2), (3.6, 3.3, PORCH))
    p.volume("pad_1", "pad", (0, 15, PAD_Z), (36, 30, 36))
    p.spawn("arrive_1", (0, 0.05, 18.6), 0)
    p.spawn("pad_1", (0, 0.05, PAD_Z), 0)
    p.spawn("npc_forecaster", w + [1.0, 0.05, 1.0], 120)
    p.view("approach", (-15, 6.5, 30), (0.5, 2.6, 0), 66)
    p.view("pool", (2.6, F + 1.75, 5.6), (-1, F + 0.6, -3), 85)
    p.view("weather", w + [-3.2, 1.75, 0.8], w + [2, 1.2, -0.4], 85)
    p.view("bunks", b + [3.2, 1.75, -0.6], b + [-2, 1.1, 0.6], 88)
    return p
