"""Parts shared by the machines that stand outside in a base: cabinets, pressure vessels, guards and pipes that go somewhere."""
import math

import numpy as np

from art.places.kit.mesh import I3, rx, ry, rz, smooth_path
from art.places.kits import props_patchwork as pw
from art.places.kits import props_stackhouse as ps

INK = "#26282A"
CREAM = "#E4DDD2"


def cabinet(m, size, at=(0, 0, 0), rot=I3, mat="blue_grey", color=1.15, label="", doors=1, vents=True):
    """A weatherproof steel cabinet, size (x, y, z), `at` the middle of its foot and its front to +X before `rot`: a plinth, a
    roof with an overhang, doors with edges, hinges, a latch and louvres, a warning plate, and cables that leave by the floor."""
    w, h, d = size
    at, rot = np.asarray(at, float), np.asarray(rot, float)
    p = lambda x, y, z: at + rot @ np.array([x, y, z])
    f = w / 2
    m.box("steel_dark", (w - 0.06, 0.1, d - 0.06), p(0, 0.05, 0), rot, bevel=0.004)
    m.box(mat, (w, h - 0.15, d), p(0, 0.08 + (h - 0.15) / 2, 0), rot, bevel=0.012, color=color)
    m.box(mat, (w + 0.07, 0.035, d + 0.07), p(0, h - 0.05, 0), rot, bevel=0.01, color=color * 0.8)
    m.box(mat, (w - 0.05, 0.03, d - 0.05), p(0, h - 0.02, 0), rot, bevel=0.01, color=color * 0.9)
    k = d / doors
    for i in range(doors):
        z = -d / 2 + k * (i + 0.5)
        m.box("black", (0.006, h - 0.27, k - 0.05), p(f, 0.07 + (h - 0.15) / 2, z), rot, bevel=0)
        m.box(mat, (0.022, h - 0.29, k - 0.07), p(f + 0.008, 0.07 + (h - 0.15) / 2, z), rot, bevel=0.007, color=color)
        for y in (0.28, h - 0.3):
            m.rod("steel_satin", p(f + 0.016, y - 0.045, z - k / 2 + 0.03), p(f + 0.016, y + 0.045, z - k / 2 + 0.03), 0.011, seg=8, caps=True)
        m.box("steel_satin", (0.01, 0.16, 0.045), p(f + 0.022, h * 0.52, z + k / 2 - 0.1), rot, bevel=0.003)
        m.box("steel_dark", (0.028, 0.1, 0.022), p(f + 0.034, h * 0.53, z + k / 2 - 0.1), rot, bevel=0.005)
        if vents:
            m.box("black", (0.003, 0.18, k * 0.5), p(f + 0.02, 0.324, z), rot, bevel=0)  # one dark opening behind the slats
            for j in range(4):
                m.box(mat, (0.022, 0.014, k * 0.52), p(f + 0.024, 0.263 + 0.045 * j, z), rot @ rz(-35), bevel=0.003, color=color)
    q = rot @ ry(90)
    if label:
        m.box("paint_white", (0.004, 0.13, 0.34), p(f + 0.021, h * 0.76, -d / 2 + k / 2), rot, bevel=0)
        m.text("plastic", label, min(0.05, 0.28 / len(label) / 0.56), p(f + 0.0235, h * 0.76 - 0.018, -d / 2 + k / 2), q, depth=0.0008, color=INK)
    for s in (-1, 1):  # lifting eyes, and ribs pressed into the sides
        m.tube("steel_satin", [p(-0.05, h - 0.01, s * (d / 2 - 0.09)), p(-0.035, h + 0.055, s * (d / 2 - 0.09)), p(0.035, h + 0.055, s * (d / 2 - 0.09)), p(0.05, h - 0.01, s * (d / 2 - 0.09))], 0.01, seg=6)
        for x in (-w * 0.25, w * 0.25):
            m.box(mat, (w * 0.32, h - 0.42, 0.012), p(x, h * 0.48, s * d / 2), rot, bevel=0.005, color=color)
    for j, x in enumerate((-0.12, 0.0, 0.12)):  # cables out of the back
        if w > 0.45:
            m.tube("rubber", smooth_path([p(-f + 0.02, 0.3, x), p(-f - 0.07, 0.29, x), p(-f - 0.1, 0.14, x), p(-f - 0.1, 0.0, x)], 4), 0.017, seg=7)
            m.box("steel_satin", (0.02, 0.05, 0.05), p(-f - 0.005, 0.3, x), rot, bevel=0.004)


def vessel(m, r, length, at, color, band, seg=40, mat="wall_panel"):
    """A lying pressure vessel along Z with dished ends, weld lines, straps, and a manway in its +Z end."""
    at = np.asarray(at, float)
    h = length / 2
    dish = r * 0.42  # depth of the ends
    a = np.linspace(0, math.pi / 2, 9)
    end = np.column_stack([r * np.sin(a), h - dish + dish * np.cos(a)])
    prof = np.vstack([np.column_stack([end[:, 0], -end[:, 1]]), end[::-1]])
    m.lathe(mat, prof, at, rx(90), seg=seg, color=color, crease=60)
    for z in (-h + dish, 0.0, h - dish):
        m.lathe("steel", [(r + 0.001, -0.012), (r + 0.006, 0.0), (r + 0.001, 0.012)], at + [0, 0, z], rx(90), seg=seg, color=band)
    m.lathe("steel", [(r * 0.33, 0.0), (r * 0.33, 0.06), (r * 0.42, 0.06), (r * 0.42, 0.1), (r * 0.3, 0.115), (0, 0.13)], at + [0, 0, h - 0.06], rx(90), seg=28, color=band)
    for k in range(10):
        q = 2 * math.pi * k / 10
        m.cyl("steel_satin", 0.016, 0.014, at + [r * 0.37 * math.cos(q), r * 0.37 * math.sin(q), h + 0.045], rx(90), seg=6)


def strap(m, r, at, band, seg=40, w=0.08):
    at = np.asarray(at, float)
    m.lathe("steel", [(r, -w / 2), (r + 0.016, -w / 2), (r + 0.016, w / 2), (r, w / 2)], at, rx(90), seg=seg, color=band)
    m.box("steel_satin", (0.1, 0.05, w * 0.8), at + [0, r + 0.03, 0], bevel=0.006)


def saddle(m, r, at, width=0.18, foot=0.0):
    """A cradle under a vessel of radius r whose axis is at `at`, standing on y=`foot`."""
    x, y, z = at
    a = np.radians(np.linspace(-142, -38, 13))
    top = [(x + (r + 0.004) * math.cos(t), y + (r + 0.004) * math.sin(t)) for t in a]
    o = top + [(x + r * 0.9, foot + 0.05), (x - r * 0.9, foot + 0.05)]
    m.prism("steel_dark", [(px, -py) for px, py in o], 0.03, (0, 0, z - 0.015), rx(90), color=1.1)
    m.box("steel_dark", (r * 2.0, 0.05, width + 0.06), (x, foot + 0.025, z), bevel=0.006)
    m.sheet("steel_dark", lambda u, v: (x + (r + 0.006) * math.cos(a[0] + (a[-1] - a[0]) * u), y + (r + 0.006) * math.sin(a[0] + (a[-1] - a[0]) * u), z + width * (v - 0.5)), 12, 1, color=1.1)
    for px in (-0.55, 0.0, 0.55):
        b = y - math.sqrt(r * r - (px * r) ** 2)
        m.box("steel_dark", (0.025, b - foot, width), (x + px * r, (b + foot) / 2, z), bevel=0, color=1.1)
    for s in (-1, 1):
        for q in (-1, 1):
            m.cyl("steel_satin", 0.022, 0.02, (x + s * r * 0.92, foot + 0.05, z + q * width * 0.42), seg=6)


def fan(m, r, at, blades=7, seg=32):
    """A fan under its guard, blowing up, in a ring that stands on `at`."""
    at = np.asarray(at, float)
    m.lathe("steel_dark", [(r + 0.06, 0), (r + 0.06, 0.02), (r + 0.045, 0.03), (r + 0.04, 0.1), (r + 0.01, 0.11), (r, 0.1), (r, -0.1)], at, seg=seg, crease=40)
    m.lathe("black", [(r, -0.06), (0, -0.06)], at, seg=seg)
    m.lathe("steel_dark", [(0.25 * r, -0.05), (0.25 * r, 0.03), (0.18 * r, 0.06), (0, 0.065)], at, seg=18, crease=50)
    for k in range(blades):
        q = ry(360 / blades * k)

        def blade(u, v, q=q):
            x = r * (0.22 + 0.74 * u)
            c, tw = r * (0.2 + 0.16 * u), math.radians(38 - 18 * u)
            return at + q @ np.array([x, 0.01 + c * (v - 0.5) * math.sin(tw), c * (v - 0.5) * math.cos(tw)])
        m.sheet("steel_satin", blade, 3, 2, color=0.7)
    for f in (0.3, 0.52, 0.74, 0.95):
        t = np.linspace(0, 2 * math.pi, 25)
        m.tube("steel_satin", at + np.column_stack([r * f * np.cos(t), 0 * t + 0.1, r * f * np.sin(t)]), 0.005, seg=4, caps=False)
    for a in (0, 45, 90, 135):
        d = ry(a) @ np.array([r + 0.015, 0, 0])
        m.rod("steel_satin", at - d + [0, 0.103, 0], at + d + [0, 0.103, 0], 0.007, seg=5)


def label(m, text, size, at, rot=I3, color=INK, plate=None):
    w = len(text) * size * 0.62 + size
    if plate:
        m.box(plate, (w, size * 2, 0.004), at, rot, bevel=0)
    m.text("plastic", text, size, np.asarray(at, float) + rot @ np.array([0, -size / 2, 0.0026]), rot, depth=0.0008, color=color)


__all__ = ["cabinet", "fan", "label", "pw", "ps", "saddle", "strap", "vessel"]
