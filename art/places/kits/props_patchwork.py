"""Salvage: the used ship parts, furniture and fittings that Patchwork Union shops, sheds and bunk rooms are full of.
Same manner as props.py: `at` is where the thing stands, `yaw` turns it, its front is +Z before that."""
import math

import numpy as np

from ..kit import screens
from ..kit.mesh import I3, Mesh, _rgb, catenary, rx, ry, rz, smooth_path
from ..kit.place import Kit
from ..kit import mesh as _mesh
from . import props
from .props import INK

ORANGE, GREEN, CREAM, GREY = "#B5693A", "#6F7F5C", "#D7CDBA", "#A6A29A"
BLUE, OCHRE, RED, DARK, BROWN, BONE = "#4C5A70", "#B08F45", "#9A4A38", "#55564F", "#5E4638", "#D2CCBD"
PAINTS = (ORANGE, GREEN, CREAM, GREY, BLUE, OCHRE, RED, "#8B9384")
SIDE = np.array([[0, 1, 0], [0, 0, 1], [1, 0, 0]], float)  # stands an XZ outline up: its x runs along Z, its z along Y, depth along X

screens.PAGES.update({
    "patch_deck": ("DECK CONTROL", [("PAD 1", "OPEN"), ("CLAW", "PARKED"), ("DECK LAMPS", "ON"), ("LOCK", "SHUT"), ("!DRIFT NEAR DECK", "3")]),
    "patch_wheel": ("WHEEL  3/4", [("RIM LOAD", 0.62), ("SPOKE 2", 0.81), ("!SPOKE 4", 0.93), ("LAMPS OUT", "2")]),
    "patch_air": ("AIR", [("MIDDLE", 0.92), ("LEFT", 0.88), ("RIGHT", 0.71), ("!SCRUBBER 2", "CLEAN")]),
    "patch_ledger": ("YARD LEDGER", [("IN TODAY", "14.2 T"), ("OUT TODAY", "9.6 T"), ("CUBES", "71"), ("!OWED TO US", "3 100")]),
    "patch_scale": ("SCALE", [("PLATE", "0.0 T"), ("STEEL", "42 / T"), ("COPPER", "310 / T"), ("!TITANIUM", "ASK")]),
    "patch_press": ("PRESS", [("OIL", 0.77), ("STROKE", "READY"), ("GATE", "SHUT")]),
    "patch_mouth": ("CAMERA 1  MOUTH", [("PAD", "CLEAR"), ("LAST SHIP", "0412"), ("LAMPS", "RED"), ("!SHELF", "SHUT")]),
    "patch_relay": ("RELAY TRAFFIC", [("IN", "118"), ("OUT", "106"), ("HELD", "12"), ("LINK ORU", 0.84), ("!LINK SILL", 0.31)]),
    "patch_dish": ("DISHES", [("ONE", "ORU"), ("TWO", "SILL"), ("THREE", "CORRIN"), ("WIND", 0.0)]),
    "patch_power": ("POWER", [("POD", 0.66), ("CELLS", 0.91), ("!LOAD", 0.78)]),
    "patch_wind": ("WIND  M/S", [("NOW", "14"), ("GUST", "23"), ("FROM", "NW"), ("!STORM IN", "6 H")]),
    "patch_cone": ("CONES", [("CONE 2", "QUIET"), ("CONE 4", "LATE"), ("STEAM", 0.58), ("ICE SHAKE", 0.12)]),
    "patch_line": ("BALLOON", [("LINE", "16 M"), ("PULL", 0.44), ("AIR TEMP", "-61")]),
    "patch_till": ("TILL", [("LAST SALE", "35"), ("!CASH ONLY", "")]),
    "patch_jobs": ("WORK GOING", [("HAUL PLATE", "TAG 2"), ("STRIP A WRECK", "TAG 5"), ("WELDER", "TAG 7"), ("RIM WALK", "TAG 9"), ("!PAID ON RETURN", "")]),
    "patch_fuel": ("FUEL", [("PRICE", "4.10"), ("TANK", 0.68)]),
    "patch_radio": ("CH 16", [("SIGNAL", 0.7), ("OPEN", "")]),
})


# ---------------------------------------------------------------- light to draw
class Lean(Mesh):
    """Draws round things with only as many sides as show from half a metre away, and leaves out edges too fine to see."""

    def lathe(self, mat, profile, at=(0, 0, 0), rot=I3, seg=24, color=1.0, arc=360.0, crease=35.0):
        r = max(float(np.max(np.asarray(profile, float)[:, 0])), 1e-3)
        return super().lathe(mat, profile, at, rot, min(seg, sides(r, arc)), color, arc, crease)

    def tube(self, mat, path, r, seg=8, color=1.0, caps=True):
        path = np.asarray(path, float)
        if np.ndim(r) == 0 and len(path) > 2:
            path = path[_corners(path, min(r * 0.2, 0.0015))]
            r = float(r)
        return super().tube(mat, path, r, max(min(seg, sides(r)), 4 if r < 0.004 else 5), color, caps)

    def sheet(self, mat, fn, nu, nv, color=1.0, both=True, uv=None):
        if mat == "cloth":  # no finer than 4 cm: the normals carry the folds
            g = np.array([[fn(a, b) for b in np.linspace(0, 1, 9)] for a in np.linspace(0, 1, 9)], float)
            lu, lv = (np.linalg.norm(np.diff(g, axis=i), axis=2).sum(i).max() for i in (0, 1))
            nu, nv = min(nu, max(4, math.ceil(lu / 0.05))), min(nv, max(4, math.ceil(lv / 0.05)))
        return super().sheet(mat, fn, nu, nv, color, both, uv)

    def box(self, mat, size, at=(0, 0, 0), rot=I3, bevel=0.01, color=1.0, solid=False, skip=""):
        if min(size) < 0.0015 and not skip:  # print, labels, marks: no edge to see
            thin = int(np.argmin(size))
            skip = "".join("-%s+%s" % (a, a) for i, a in enumerate("xyz") if i != thin)
        fine = min(bevel, min(size) * 0.45) < 0.0045
        return super().box(mat, size, at, rot, 0.0 if fine else bevel, color, solid, skip)

    @_mesh.noted
    def text(self, mat, s, size, at=(0, 0, 0), rot=I3, depth=0.004, font=_mesh.SANS, align="c", color=1.0, track=0.0):
        if size > 0.16:
            return super().text(mat, s, size, at, rot, depth, font, align, color, track)
        if depth < 0.0045:  # nobody sees the sides of it
            at, depth = np.asarray(at, float) + rot @ np.array([0, 0, depth]), 0
        glyphs, width = _mesh._layout(s, font, track)
        cap = _mesh._font(font)[2]
        k, off = size / cap, {"l": 0, "c": -width / 2, "r": -width}[align]
        stand = rot @ rx(90)
        for x, rings in glyphs:
            for outer, holes in rings:
                f = lambda r: np.column_stack([(r[:, 0] + x + off) * k, -r[:, 1] * k])
                o, *h = [_plainer(f(r), min(size * 0.024, max(0.0007, size * 0.012))) for r in (outer, *holes)]
                self.prism(mat, o, depth, at, stand, h, color, bottom=False)
        return self


def _corners(p, off):
    """Which points of a path to keep so that it runs nowhere more than `off` from where it did."""
    keep, todo = {0, len(p) - 1}, [(0, len(p) - 1)]
    while todo:
        a, b = todo.pop()
        if b - a < 2:
            continue
        d, q = p[b] - p[a], p[a + 1:b] - p[a]
        n = d @ d
        far = np.linalg.norm(q - np.outer(q @ d / n, d) if n > 1e-12 else q, axis=1)
        i = a + 1 + int(np.argmax(far))
        if far[i - a - 1] > off:
            keep.add(i)
            todo += [(a, i), (i, b)]
    return sorted(keep)


def _plainer(ring, off):
    """A closed outline without the points that stand less than `off` from the line past them."""
    def cut(p):
        if len(p) < 3:
            return p
        d = p[-1] - p[0]
        n = np.linalg.norm(d)
        far = np.abs(d[0] * (p[:, 1] - p[0, 1]) - d[1] * (p[:, 0] - p[0, 0])) / n if n > 1e-9 else np.linalg.norm(p - p[0], axis=1)
        i = int(np.argmax(far))
        return np.vstack([cut(p[:i + 1])[:-1], cut(p[i:])]) if far[i] > off else p[[0, -1]]
    r = np.asarray(ring, float)
    k = int(np.argmax(np.linalg.norm(r - r[0], axis=1)))
    q = np.vstack([cut(r[:k + 1])[:-1], cut(np.vstack([r[k:], r[:1]]))[:-1]])
    return q if len(q) > 2 else r


class _LeanProps:
    """props.py with every piece drawn lean: the same calls, used as `pp`."""

    def __getattr__(self, name):
        f = getattr(props, name)
        if not callable(f):
            return f

        def call(*a, **k):
            was, props.Mesh = props.Mesh, Lean
            try:
                return f(*a, **k)
            finally:
                props.Mesh = was
        return call


pp = _LeanProps()


def sides(r, arc=360.0):
    off = 0.0015 if r < 0.025 or r > 0.2 else 0.0008  # metres between the round thing and the straight sides drawn
    return max(6, math.ceil(arc / 360 * math.pi / math.acos(1 - min(off / r, 0.5))))


class LeanKit(Kit):
    def piece(self, name=None, far=0.0):
        def deco(fn):
            m = Lean()
            fn(m)
            self.add(name or fn.__name__, m, far)
            return fn
        return deco


def put(fn):
    """As props.put, drawn lean."""
    def placed(m, at=(0, 0, 0), yaw=0.0, *a, scale=1.0, tilt=I3, **k):
        q = Lean()
        fn(q, *a, **k)
        return m.merge(q, at, ry(yaw) @ tilt, scale)
    placed.__doc__ = fn.__doc__
    return placed


def solid_round(m, rings, at=(0, 0, 0), rot=I3):
    """Solid boxes for a thing round about +Y (before `rot`): rings of (radius, bottom, top), each three crossed boxes."""
    at = np.asarray(at, float)
    for r, a, b in rings:
        for x, z in ((1.84, 0.78), (0.78, 1.84), (1.42, 1.42)):
            m.collide((x * r, b - a, z * r), at + rot @ np.array([0, (a + b) / 2, 0]), rot)
    return m


# ---------------------------------------------------------------- fixings
def bolt(m, at, rot=I3, r=0.012, mat="steel_satin"):
    """Hex head and washer, standing along +Y before `rot`."""
    at = np.asarray(at, float)
    if r > 0.0085:
        m.lathe(mat, [(0, 0), (r * 1.6, 0), (r * 1.6, r * 0.35), (r * 0.8, r * 0.35)], at, rot, seg=8)
    m.lathe(mat, [(0, 0), (r, 0), (r, r * 1.3), (0, r * 1.3)], at, rot, seg=6)


def bolts(m, pts, rot=I3, r=0.012, mat="steel_satin"):
    for p in pts:
        bolt(m, p, rot, r, mat)


def weld(m, a, b, r=0.008, mat="steel_dark"):
    """Bead of weld between two points: a lumpy line."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    n = max(3, min(int(np.linalg.norm(b - a) / 0.02), 40))
    k = np.random.default_rng(int(abs(a.sum() * 97 + b.sum() * 31) * 10) % 9999).normal(0, r * 0.25, (n + 1, 3))
    m.tube(mat, a + (b - a) * np.linspace(0, 1, n + 1)[:, None] + k, r, 5)


def collar(m, at, rot=I3, r=0.05, mat="steel_dark"):
    """Where a pipe or cable goes through a wall: a bolted flange with a rubber lip. `rot` turns +Y to face out of the wall."""
    at = np.asarray(at, float)
    m.lathe(mat, [(r * 0.98, 0), (r * 2.0, 0), (r * 2.0, r * 0.22), (r * 1.35, r * 0.22), (r * 1.3, r * 0.6), (r * 0.98, r * 0.6)], at, rot, seg=20)
    for a in range(4):
        d = ry(90 * a + 45) @ np.array([r * 1.68, r * 0.2, 0])
        bolt(m, at + rot @ d, rot, max(r * 0.13, 0.005))


def grip(m, a, b, out, mat="steel_clean", r=0.008):
    """D handle between two points on a surface, standing `out` (a vector) from it."""
    a, b, out = (np.asarray(v, float) for v in (a, b, out))
    m.tube(mat, [a, a + out * 0.8, a + out + (b - a) * 0.1, b + out - (b - a) * 0.1, b + out * 0.8, b], r, 6)


def handwheel(m, at, rot=I3, r=0.07, color=RED):
    """Valve wheel facing +Y before `rot`: rim, spokes, hub, spindle nut."""
    at = np.asarray(at, float)
    t = np.linspace(0, 2 * math.pi, 19)
    m.tube("enamel", at + np.column_stack([r * np.cos(t), 0 * t, r * np.sin(t)]) @ rot.T, r * 0.12, 6, color=color, caps=False)
    for a in range(5):
        d = np.array([math.cos(a * 1.2566), 0, math.sin(a * 1.2566)])
        m.rod("enamel", at + rot @ (d * r * 0.15), at + rot @ (d * r * 0.96), r * 0.075, seg=6, color=color)
    m.cyl("enamel", r * 0.22, r * 0.3, at - rot[:, 1] * r * 0.15, rot, seg=14, color=color)
    bolt(m, at + rot[:, 1] * r * 0.13, rot, r * 0.1)


def dial(m, at, rot=I3, r=0.04, needle=40, ring="steel_satin"):
    """Round pressure gauge facing +Z before `rot`, with marks and a needle."""
    at = np.asarray(at, float)
    f = rot @ rx(90)
    m.lathe(ring, [(0, 0), (r, 0), (r * 1.06, r * 0.1), (r * 1.06, r * 0.5), (r * 0.92, r * 0.5), (r * 0.9, r * 0.36)][1:], at, f, seg=18)
    m.lathe("paper", [(r * 0.92, r * 0.36), (0, r * 0.36)][::-1], at, f, seg=18, color="#E4DDCC")
    for k in range(9):
        a = math.radians(-130 + 32.5 * k)
        d = np.array([math.sin(a), math.cos(a), 0])
        m.box("plastic", (r * 0.05, r * 0.18, 0.0006), at + rot @ (d * r * 0.74 + [0, 0, r * 0.365]), rot @ rz(-math.degrees(a)), bevel=0, color=INK if k < 7 else "#A03024")
    q = rot @ rz(-needle)
    m.box("plastic", (r * 0.05, r * 0.72, 0.0008), at + q @ np.array([0, r * 0.24, r * 0.4]), q, bevel=0, color="#A03024")
    m.cyl("plastic", r * 0.1, r * 0.08, at + rot[:, 2] * r * 0.36, f, seg=10, color=INK)


def screen(m, name, size, at=(0, 0, 0), rot=I3, body="plastic", color=DARK, depth=0.05):
    """A display out of some cockpit: moulded housing, a raised lip, a readable page, corner screws, vents and a plug behind.
    `at` is the middle of the glass."""
    w, h = size
    at, rot = np.asarray(at, float), np.asarray(rot, float)
    p = lambda x, y, z: at + rot @ np.array([x, y, z])
    e = 0.028
    m.box(body, (w + 2 * e, h + 2 * e, depth), p(0, 0, -depth / 2 - 0.0035), rot, bevel=0.012, color=color)
    for x, y, a, b in ((0, h / 2 + e / 2, w + 2 * e, e * 0.9), (0, -h / 2 - e / 2, w + 2 * e, e * 0.9), (-w / 2 - e / 2, 0, e * 0.9, h), (w / 2 + e / 2, 0, e * 0.9, h)):
        m.box(body, (a, b, 0.016), p(x, y, 0.002), rot, bevel=0.004, color=color)
    screens.page(m, name, size, p(0, 0, 0), rot)
    for x in (-1, 1):
        for y in (-1, 1):
            m.cyl("steel_clean", 0.005, 0.003, p(x * (w / 2 + e * 0.5), y * (h / 2 + e * 0.5), 0.0095), rot @ rx(90), seg=8)
    for k in range(5):
        m.box("plastic", (w * 0.6, 0.006, 0.007), p(0, h * 0.12 + 0.016 * k, -depth - 0.004), rot, bevel=0, color="#0E0F10")


# ---------------------------------------------------------------- ship parts
@put
def avionics(m, size=(0.3, 0.2, 0.34), color=GREY, label="NAV", face="dial"):
    """Black box out of a cockpit rack: finned case, front plate with thumbscrews, handles, a dial or a dead screen, knobs, plugs behind."""
    w, h, d = size
    m.box("plastic", (w, h - 0.012, d), (0, h / 2, -0.006), bevel=0.006, color=_rgb(color) * 0.75)
    for x in (-w * 0.38, w * 0.38):
        m.box("rubber", (0.03, 0.007, d * 0.8), (x, 0.0035, 0), bevel=0)
    m.box("enamel", (w + 0.014, h, 0.01), (0, h / 2, d / 2), bevel=0.003, color=color)
    n = 5
    for i in range(n):
        for s in (-1, 1):
            m.box("plastic", (0.007, h * 0.72, 0.008), (s * (w / 2 + 0.002), h / 2, -d * 0.4 + d * 0.76 * i / (n - 1)), bevel=0, color=_rgb(color) * 0.6)
    z = d / 2 + 0.005
    for s in (-1, 1):
        grip(m, (s * (w / 2 - 0.014), h * 0.2, z), (s * (w / 2 - 0.014), h * 0.8, z), (0, 0, 0.026), r=0.0045)
    if face == "dial":
        dial(m, (-w * 0.17, h * 0.56, z), r=min(w, h) * 0.19, needle=70)
        for i in range(3):
            m.cyl("plastic", 0.011, 0.016, (w * 0.1 + 0.04 * i - 0.01, h * 0.6, z), rx(90), seg=14, bevel=0.002, color=INK)
    else:
        m.box("glass_dark", (w * 0.42, h * 0.42, 0.002), (-w * 0.13, h * 0.58, z + 0.0005), bevel=0)
        for i in range(2):
            m.cyl("plastic", 0.014, 0.018, (w * 0.26, h * (0.45 + 0.27 * i), z), rx(90), seg=14, bevel=0.002, color=INK)
    m.box("paper", (w * 0.3, 0.022, 0.0008), (0, h * 0.16, z + 0.0002), bevel=0, color="#E6DFCE")
    m.text("plastic", label, 0.013, (0, h * 0.16 - 0.0065, z + 0.0006), depth=0.0005, color=INK)
    for i in range(3):
        m.cyl("steel_satin", 0.013, 0.018, (-w * 0.25 + w * 0.25 * i, h * 0.4, -d / 2 - 0.006), rx(-90), seg=14)
        m.cyl("black", 0.009, 0.0004, (-w * 0.25 + w * 0.25 * i, h * 0.4, -d / 2 - 0.024), rx(-90), seg=12)


@put
def gas_sphere(m, r=0.13, color=OCHRE):
    """Pressure sphere for a small thruster: two pressed halves, a weld belt, a ring foot, a neck valve and its pipe."""
    m.lathe("steel_satin", [(r * 0.5, 0), (r * 0.62, 0), (r * 0.62, r * 0.16), (r * 0.5, r * 0.24)], seg=26)
    y = r * 1.06
    a = np.linspace(-math.pi / 2, math.pi / 2, 12)
    m.lathe("enamel", np.column_stack([np.maximum(r * np.cos(a), 0), y + r * np.sin(a)]), seg=26, color=color, crease=80)
    m.lathe("steel_satin", [(r * 0.99, y - 0.007), (r * 1.025, y - 0.003), (r * 1.025, y + 0.003), (r * 0.99, y + 0.007)], seg=32)
    m.lathe("steel_clean", [(r * 0.2, y + r * 0.96), (r * 0.2, y + r * 1.1), (r * 0.12, y + r * 1.14), (r * 0.12, y + r * 1.32), (0, y + r * 1.32)], seg=16)
    m.tube("steel_clean", smooth_path([(r * 0.08, y + r * 1.24, 0), (r * 0.5, y + r * 1.24, 0), (r * 0.95, y + r * 0.8, 0), (r * 1.09, y + r * 0.2, 0), (r * 1.09, y - r * 0.3, 0)], 5), r * 0.045, 7)
    m.box("steel_satin", (r * 0.14, r * 0.12, r * 0.16), (r * 1.04, y - r * 0.24, 0), bevel=0.002)
    m.text("plastic", "N2", r * 0.34, (0, y - r * 0.62, r * 0.76), rx(28), 0.004, color=INK)


@put
def gas_bottle(m, h=0.5, r=0.075, color=GREEN):
    """Upright gas bottle: round shoulder, valve with a wheel, a guard ring."""
    m.lathe("enamel", [(0, 0.004), (r * 0.75, 0.004), (r * 0.9, 0), (r, r * 0.16), (r, h - r * 1.6), (r * 0.92, h - r * 1.1), (r * 0.66, h - r * 0.62), (r * 0.32, h - r * 0.42), (r * 0.3, h - r * 0.3), (0, h - r * 0.3)],
            seg=26, color=color, crease=60)
    m.lathe("enamel", [(r * 1.002, h * 0.62), (r * 1.004, h * 0.622), (r * 1.004, h * 0.7), (r * 1.002, h * 0.702)], seg=26, color=CREAM)
    m.cyl("steel_clean", r * 0.2, r * 0.65, (0, h - r * 0.34, 0), seg=14)
    m.rod("steel_clean", (0, h - r * 0.05, 0), (0, h - r * 0.05, r * 0.52), r * 0.13, seg=12, caps=True)
    handwheel(m, (0, h + r * 0.42, 0), r=r * 0.36, color=RED)


@put
def jerrycan(m, color=RED):
    """Fuel can, 0.34 x 0.46 x 0.165: pressed sides with a cross, three-bar handle, clamped cap."""
    out = [(-0.17, 0.02), (-0.15, 0), (0.15, 0), (0.17, 0.02), (0.17, 0.36), (0.12, 0.42), (-0.17, 0.42)]
    up = np.column_stack([(1, 0, 0), (0, 0, 1), (0, 1, 0)]).astype(float)
    m.prism("enamel", out, 0.15, (0, 0, -0.075), up, color=color)
    inn = [(x * 0.9, 0.21 + (y - 0.21) * 0.9) for x, y in out]
    m.prism("enamel", inn, 0.165, (0, 0, -0.0825), up, color=color)
    for s in (-1, 1):
        for a, b in (((-0.12, 0.05), (0.12, 0.33)), ((-0.12, 0.33), (0.12, 0.05))):
            m.beam("enamel", (*a, s * 0.083), (*b, s * 0.083), 0.018, 0.006, color=_rgb(color) * 0.8)
    for z in (-0.05, 0, 0.05):
        m.tube("enamel", smooth_path([(-0.12, 0.415, z), (-0.115, 0.455, z), (-0.06, 0.462, z), (0.0, 0.462, z), (0.05, 0.455, z), (0.055, 0.415, z)], 3), 0.008, 6, color=color)
    m.cyl("steel_satin", 0.026, 0.03, (0.14, 0.395, 0), rz(-40), seg=16, bevel=0.004)
    m.beam("steel_satin", (0.15, 0.43, 0), (0.095, 0.445, 0), 0.02, 0.008, bevel=0.002)


@put
def cable_reel(m, r=0.17, w=0.16, color=ORANGE, cable=INK, flat=False):
    """Drum of cable on two flanges, lying along X, with the loose end tucked."""
    q = rz(-90)
    c = np.array([0, r, 0])
    for s in (-1, 1):
        m.lathe("enamel", [(0.02, -0.004), (r - 0.004, -0.004), (r, 0), (r - 0.004, 0.004), (0.02, 0.004)][::1], c + [s * w / 2, 0, 0], q, seg=24, color=color)
        for a in range(5):
            t = a * 2 * math.pi / 5
            m.cyl("plastic", r * 0.13, 0.0105, c + [s * w / 2 - 0.00525, r * 0.5 * math.sin(t), r * 0.5 * math.cos(t)], q, seg=10, color="#141516")
    n = 6
    for i in range(n):
        x = -w / 2 + 0.012 + (w - 0.024) * i / (n - 1)
        m.lathe("plastic", [(r * 0.66, -0.012), (r * 0.75, 0), (r * 0.66, 0.012)], c + [x, 0, 0], q, seg=22, color=cable, crease=70)
    m.rod("steel_satin", (-w / 2 - 0.018, r, 0), (w / 2 + 0.018, r, 0), 0.018, seg=14, caps=True)


@put
def hose_coil(m, r=0.17, turns=4, color="#1D1D1E", tag=True):
    """Coil of hose lying flat, tied in two places, brass ends showing."""
    k = 20 * turns
    t = np.linspace(0, 2 * math.pi * turns, k)
    rr = r - 0.013 * np.sin(t * 0.37) - 0.012 * (t / t[-1])
    p = np.column_stack([rr * np.cos(t), 0.016 + 0.026 * t / (2 * math.pi), rr * np.sin(t)])
    m.tube("plastic", p, 0.0155, 6, color=color)
    for e, s in ((0, -1), (-1, 1)):
        d = np.array([-math.sin(t[e]), 0, math.cos(t[e])]) * s
        m.rod("steel_satin", p[e] - d * 0.01, p[e] + d * 0.05, 0.019, seg=6, caps=True, color="#C09A50")
    top = 0.032 + 0.026 * turns
    for a in (0.8, 3.9):
        d = np.array([math.cos(a), 0, math.sin(a)])
        o = 0.034
        m.tube("plastic", [d * (r + o - 0.01) + [0, 0.004, 0], d * (r + o - 0.01) + [0, top, 0], d * (r - o - 0.012) + [0, top, 0], d * (r - o - 0.012) + [0, 0.004, 0]], 0.005, 5, color=ORANGE)


@put
def valve(m, s=1.0, color=BLUE):
    """Flanged gate valve standing on one flange, wheel to the front."""
    m.lathe("enamel", [(0, 0), (0.075, 0), (0.075, 0.016), (0.042, 0.02), (0.045, 0.06), (0.062, 0.085), (0.062, 0.125), (0.045, 0.15), (0.042, 0.19), (0.075, 0.194), (0.075, 0.21), (0.036, 0.21)],
            seg=26, color=color, crease=40)
    m.lathe("black", [(0.036, 0.2095), (0.036, 0.17), (0, 0.17)], seg=20)
    for y, f in ((0.016, I3), (0.21, I3)):
        for a in range(6):
            bolt(m, (0.06 * math.cos(a * 1.047), y, 0.06 * math.sin(a * 1.047)), f, 0.0065)
    m.cyl("enamel", 0.04, 0.05, (0, 0.105, 0.05), rx(90), seg=18, bevel=0.005, color=color)
    m.cyl("steel_clean", 0.012, 0.07, (0, 0.105, 0.095), rx(90), seg=12)
    handwheel(m, (0, 0.105, 0.16), rx(90), 0.062)


@put
def nozzle(m, r=0.11, color="#6E5648"):
    """Small thruster bell standing on its mouth, with its throat, flange and gimbal ears."""
    h = r * 2.1
    prof = [(r, 0), (r * 0.93, h * 0.14), (r * 0.76, h * 0.36), (r * 0.52, h * 0.58), (r * 0.31, h * 0.74), (r * 0.27, h * 0.8), (r * 0.38, h * 0.88)]
    m.lathe("steel_satin", prof, seg=32, color=color, crease=70)
    m.lathe("steel_satin", [(a * 0.96, b) for a, b in prof][::-1], seg=32, color="#2A2624", crease=70)
    m.lathe("steel_satin", [(r * 0.985, 0), (r * 1.04, 0.002), (r * 1.04, 0.012), (r * 0.985, 0.016)], seg=32)
    for k in (0.3, 0.52):
        q = np.interp(h * k, [p[1] for p in prof], [p[0] for p in prof])
        m.lathe("steel_satin", [(q - 0.002, h * k - 0.005), (q + 0.006, h * k), (q - 0.002, h * k + 0.005)], seg=32)
    m.lathe("steel_satin", [(r * 0.38, h * 0.87), (r * 0.6, h * 0.87), (r * 0.6, h * 0.93), (r * 0.42, h * 0.95), (r * 0.42, h * 1.12), (0, h * 1.12)], seg=26)
    for a in range(6):
        bolt(m, (r * 0.51 * math.cos(a * 1.047), h * 0.93, r * 0.51 * math.sin(a * 1.047)), r=0.0055)
    for s in (-1, 1):
        m.box("steel_satin", (r * 0.16, r * 0.3, r * 0.3), (s * r * 0.44, h * 1.06, 0), bevel=0.003)
        m.rod("steel_clean", (s * r * 0.5, h * 1.06, 0), (s * r * 0.68, h * 1.06, 0), r * 0.07, seg=12, caps=True)


@put
def tiles(m, n=6, seed=0):
    """Heat tiles, stacked: black faces, pale undersides, numbers on the edge."""
    g = np.random.default_rng(seed)
    y = 0
    for i in range(n):
        q = ry(g.uniform(-7, 7))
        x, z = g.uniform(-0.008, 0.008, 2)
        m.box("plastic", (0.2, 0.012, 0.2), (x, y + 0.006, z), q, bevel=0, color="#8E8A82")
        m.box("plastic", (0.2, 0.022, 0.2), (x, y + 0.0235, z), q, bevel=0.004, color=0.012 + 0.012 * g.random())
        if i % 2 == 0:
            m.text("paper", str(g.integers(100, 980)), 0.014, np.array([x, y + 0.016, z]) + q @ np.array([0.05, 0, 0.1001]), q, 0.0004, color="#B9B4A8")
        y += 0.035


@put
def gears(m, s=1.0, seed=0):
    """A gear train on its shaft, lying on its largest wheel."""
    y = 0
    for r, h, n, c in ((0.12, 0.035, 26, 1.0), (0.045, 0.02, 0, 0.8), (0.075, 0.03, 18, 0.75), (0.03, 0.09, 0, 1.0)):
        if n:
            t = np.arange(n * 4) * 2 * math.pi / (n * 4)
            rr = np.where((np.arange(n * 4) % 4) < 2, r, r * 0.9)
            m.prism("steel_satin", np.column_stack([rr * np.cos(t), rr * np.sin(t)]), h, (0, y, 0), color=c)
            m.lathe("steel_satin", [(r * 0.7, y + h), (r * 0.66, y + h + 0.004), (r * 0.4, y + h + 0.004)], seg=22, color=c * 0.8)
        else:
            m.cyl("steel_clean", r, h, (0, y, 0), seg=20, bevel=0.002)
        y += h


@put
def filters(m, n=3, color=CREAM):
    """Air filter cartridges in a row: pleats, end caps, a gasket."""
    for i in range(n):
        x, r = (i - (n - 1) / 2) * 0.13, 0.055
        t = np.arange(48) * 2 * math.pi / 48
        rr = np.where(np.arange(48) % 2, r * 0.86, r * 0.97)
        m.prism("paper", np.column_stack([rr * np.cos(t), rr * np.sin(t)]), 0.17, (x, 0.012, 0), color=color, bottom=False)
        for y in (0, 0.18):
            m.cyl("enamel", r, 0.014, (x, y, 0), seg=22, bevel=0.003, color=(ORANGE, BLUE, GREEN)[i % 3])
        m.lathe("rubber", [(r * 0.5, 0.194), (r * 0.6, 0.2), (r * 0.5, 0.2055)], (x, 0, 0), seg=18)


@put
def actuator(m, l=0.42, color=GREY):
    """Hydraulic ram lying along X on two blocks: barrel, rod, eyes at both ends, hoses cut and capped."""
    q = rz(-90)
    y = 0.055
    m.lathe("enamel", [(0, 0), (0.034, 0), (0.038, 0.004), (0.038, l * 0.52), (0.034, l * 0.53), (0.014, l * 0.53)], (-l * 0.42, y, 0), q, seg=22, color=color, crease=50)
    for k in (0.02, 0.48):
        m.lathe("steel_satin", [(0.038, -0.012), (0.044, -0.01), (0.044, 0.01), (0.038, 0.012)], (-l * 0.42 + l * k + 0.006, y, 0), q, seg=22)
    m.rod("steel_clean", (l * 0.1, y, 0), (l * 0.44, y, 0), 0.016, seg=16, caps=True)
    for x in (-l * 0.47, l * 0.47):
        m.lathe("steel_satin", [(0.015, -0.014), (0.032, -0.014), (0.032, 0.014), (0.015, 0.014), (0.015, -0.014)], (x, y, 0), rx(90), seg=20)
    for x in (-l * 0.36, l * 0.02):
        m.rod("steel_satin", (x, y + 0.036, 0), (x, y + 0.062, 0), 0.01, seg=10)
        m.cyl("plastic", 0.013, 0.016, (x, y + 0.06, 0), seg=12, color=ORANGE)
    for x in (-l * 0.3, l * 0.3):
        m.box("timber_pale", (0.05, 0.03, 0.12), (x, 0.015 if x < 0 else 0.0195, 0), bevel=0.003, **({} if x < 0 else {"color": 0.9}))


@put
def stick(m):
    """Pilot's stick on its box, boot and trigger still there."""
    m.box("plastic", (0.17, 0.07, 0.2), (0, 0.035, 0), bevel=0.006, color=DARK)
    for i in range(5):
        m.lathe("rubber", [(0.05 - 0.007 * i, 0.07 + 0.012 * i), (0.055 - 0.007 * i, 0.076 + 0.012 * i), (0.048 - 0.007 * i, 0.082 + 0.012 * i)], seg=18)
    m.rod("steel_satin", (0, 0.07, 0), (0, 0.19, 0), 0.011, seg=8)
    m.lathe("plastic", [(0, 0.185), (0.017, 0.185), (0.021, 0.2), (0.019, 0.23), (0.022, 0.26), (0.021, 0.3), (0.024, 0.315), (0.02, 0.33), (0, 0.333)], (0, -0.005, 0), rx(-6), seg=16, color=INK, crease=70)
    m.box("plastic", (0.01, 0.026, 0.014), (0, 0.275, 0.004), rx(-6), bevel=0.003, color=RED)
    m.cyl("plastic", 0.007, 0.006, (0.008, 0.325, -0.04), seg=10, color=OCHRE)
    m.box("paper", (0.07, 0.02, 0.0008), (0, 0.03, 0.1004), bevel=0, color="#E6DFCE")
    m.text("plastic", "PILOT", 0.013, (0, 0.0235, 0.1008), depth=0.0005, color=INK)


@put
def lamp_unit(m, r=0.1, color=OCHRE):
    """Landing lamp in its bucket, unlit, on a bracket."""
    m.box("steel_satin", (0.12, 0.006, 0.09), (0, 0.003, 0), bevel=0.001)
    for s in (-1, 1):
        m.beam("steel_satin", (s * 0.03, 0.004, 0), (s * (r + 0.012), r + 0.045, 0), 0.006, 0.028)
        m.rod("steel_clean", (s * (r - 0.004), r + 0.04, 0), (s * (r + 0.022), r + 0.04, 0), 0.008, seg=6, caps=True)
    q, c = rx(78), np.array([0, r + 0.04, -0.02])
    m.lathe("enamel", [(0, -0.085), (r * 0.5, -0.08), (r * 0.86, -0.03), (r, 0.03), (r, 0.06), (r * 0.93, 0.06)], c, q, seg=30, color=color, crease=60)
    m.lathe("steel_clean", [(r * 0.93, 0.06), (r * 0.6, 0.0), (0.02, -0.03), (0, -0.03)][::-1], c, q, seg=30, crease=70)
    m.sphere("glass_dark", 0.018, c + q @ np.array([0, -0.01, 0]), seg=14, rings=8)
    for k in (-0.5, 0, 0.5):
        m.rod("steel_satin", c + q @ np.array([r * k, 0.064, -r * math.sqrt(1 - k * k)]), c + q @ np.array([r * k, 0.064, r * math.sqrt(1 - k * k)]), 0.003, seg=5)


@put
def can_food(m, seed=0, n=3):
    """A little stack of ration tins with bands of colour."""
    g = np.random.default_rng(seed)
    words = ("BEANS", "PEARS", "STEW", "FISH", "SOUP", "CORN", "MILK")
    for i in range(n):
        x, y = ((-0.046, 0), (0.046, 0.0), (0.004, 0.102))[i % 3]
        j = int(g.integers(7))
        pp.tin(m, (x, y, 0.004 * i), float(g.uniform(-25, 25)), PAINTS[j], words[j], 0.043, 0.1)


@put
def sack(m, label="FLOUR", color="#C6B48E", seed=0, size=(0.36, 0.5, 0.2)):
    """Full sack standing up, tied at the neck, bulging and creased."""
    w, h, d = size
    q = np.random.default_rng(seed).random(4) * 6.28
    k = 30
    v = [0, 0.03, 0.1, 0.25, 0.45, 0.62, 0.74, 0.81, 0.845, 0.87, 0.93, 1.0]
    f = [0.7, 0.93, 1.0, 1.02, 0.97, 0.86, 0.62, 0.36, 0.2, 0.24, 0.4, 0.46]
    grid = np.zeros((k, len(v), 3))
    for i in range(k):
        t = 2 * math.pi * i / k
        for j in range(len(v)):
            c, s = math.cos(t), math.sin(t)
            sq = (abs(c) ** 3 + abs(s) ** 3) ** (-1 / 3) if v[j] < 0.6 else 1
            r = f[j] * sq * (1 + 0.03 * math.sin(5 * t + q[0] + 6 * v[j]) + (0.09 if v[j] > 0.7 else 0.01) * math.sin(11 * t + q[1]))
            grid[i, j] = (w / 2 * r * c, h * v[j], d / 2 * r * s)
    pp._skin(m, "cloth", grid, color, (1.2, h))
    m.lathe("cloth", [(0, h * 0.95), (w * 0.2, h * 0.985)][::-1], seg=16, color=_rgb(color) * 0.5)
    m.tube("cloth", [(w * 0.112 * math.cos(t), h * 0.845, d * 0.112 * math.sin(t)) for t in np.linspace(0, 6.4, 16)], 0.007, 6, color=BROWN)
    if label:
        m.text("plastic", label, min(0.05, w * 0.62 / len(label) / 0.5), (0, h * 0.34, d / 2 * 1.035), depth=0.004, color=BROWN)


@put
def crate_box(m, size=(0.42, 0.24, 0.3), color="#A88A66", fill=None, seed=0, junk=False):
    """Open slatted box with corner posts. `fill`: colours of the round things heaped in it, or None for straw and small parts."""
    w, h, d = size
    g = np.random.default_rng(seed)
    n = max(2, round(h / 0.08))
    for x in (-1, 1):
        for z in (-1, 1):
            m.box("timber_pale", (0.025, h, 0.025), (x * (w / 2 - 0.022), h / 2, z * (d / 2 - 0.022)), bevel=0.002)
    for i in range(n):
        y = (i + 0.5) * h / n
        for s in (-1, 1):
            m.box("timber_pale", (w, h / n - 0.014, 0.01), (0, y, s * (d / 2 - 0.005)), bevel=0.002, color=0.85 + 0.15 * g.random())
            m.box("timber_pale", (0.01, h / n - 0.014, d - 0.02), (s * (w / 2 - 0.005), y, 0), bevel=0.002, color=0.85 + 0.15 * g.random())
    m.box("timber_pale", (w - 0.02, 0.012, d - 0.02), (0, 0.012, 0), bevel=0, color=0.8)
    if junk:  # bolts of pipe, a rag, a few brackets
        for i in range(4):
            x = -w * 0.3 + w * 0.2 * i
            m.rod("steel_satin", (x, 0.03 + 0.012 * (i % 2), -d * 0.4), (x + 0.03, 0.04 + 0.05 * (i % 2), d * 0.4), 0.014 + 0.003 * (i % 3), seg=10, caps=True, color=0.6 + 0.12 * i)
        m.box("enamel", (0.09, 0.05, 0.12), (w * 0.28, 0.045, 0.0), ry(20), bevel=0.006, color=PAINTS[seed % 8])
    if fill:
        m.box("cloth", (w - 0.03, 0.01, d - 0.03), (0, h * 0.6, 0), bevel=0, color="#5A4A34")
        nx, nz = int((w - 0.03) / 0.075), int((d - 0.03) / 0.075)
        for i in range(nx):
            for j in range(nz):
                r = 0.034 + 0.005 * g.random()
                c = np.array([(i - (nx - 1) / 2) * 0.077, h * 0.6 + r * 0.8 + 0.018 * g.random(), (j - (nz - 1) / 2) * 0.077])
                col = _rgb(fill[int(g.integers(len(fill)))]) * (0.8 + 0.3 * g.random())
                m.lathe("enamel", [(r * 0.8, -r * 0.6), (r, 0), (r * 0.75, r * 0.68), (0, r * 0.82)], c, rz(g.uniform(-25, 25)), seg=9, color=col, crease=85)
                m.rod("plastic", c + [0, r * 0.7, 0], c + [0.004, r * 1.1, 0], 0.0025, seg=5, color="#4A5A30")


@put
def pulley(m, color=OCHRE):
    """Snatch block: two sheaves between cheek plates, a swivel hook on top, lying against its own weight."""
    y = 0.1
    for s in (-1, 1):
        m.prism("enamel", [(-0.07, 0.02), (-0.045, 0), (0.045, 0), (0.07, 0.02), (0.075, 0.12), (0.03, 0.2), (-0.03, 0.2), (-0.075, 0.12)], 0.01, (s * 0.04 - 0.005, 0, 0), SIDE, color=color)
        m.cyl("steel_satin", 0.022, 0.01, (s * 0.045, y, 0), rz(-90 * s), seg=6)
    m.lathe("steel_satin", [(0.02, -0.03), (0.075, -0.03), (0.06, -0.016), (0.075, -0.002), (0.075, 0.002), (0.06, 0.016), (0.075, 0.03), (0.02, 0.03)], (0, y, 0), rz(-90), seg=26)
    m.cyl("steel_satin", 0.018, 0.064, (0, 0.185, 0), seg=10)
    a = np.linspace(-0.6, 4.1, 15)
    m.tube("steel_satin", np.column_stack([0.032 * np.cos(a), 0.275 + 0.032 * np.sin(a), 0 * a]), 0.009, 8)


@put
def drill(m, color=GREEN):
    """Hand drill lying on its side."""
    q = rz(-90)
    m.lathe("plastic", [(0, 0), (0.03, 0.002), (0.036, 0.012), (0.036, 0.13), (0.028, 0.15), (0.02, 0.16)], (-0.1, 0.037, 0), q, seg=20, color=color, crease=50)
    m.lathe("steel_satin", [(0.018, 0.155), (0.021, 0.16), (0.021, 0.19), (0.01, 0.21), (0, 0.21)], (-0.1, 0.037, 0), q, seg=16)
    m.rod("steel_clean", (0.1, 0.037, 0), (0.19, 0.037, 0), 0.004, seg=7, caps=True)
    m.beam("plastic", (-0.05, 0.03, 0.02), (-0.075, 0.022, 0.15), 0.036, 0.03, bevel=0.007, color=color)
    m.box("plastic", (0.075, 0.04, 0.05), (-0.078, 0.022, 0.165), ry(-10), bevel=0.006, color=INK)


# ---------------------------------------------------------------- shelves of it
def _parts(g):
    """(function, half width, height) of ship parts, in shuffled order for ever."""
    col = lambda: PAINTS[int(g.integers(len(PAINTS)))]
    names = ("NAV 2", "PUMP", "TRIM", "HEAT", "RADIO", "GYRO")
    kinds = [
        lambda: (lambda m, a, y, c=col(), n=names[int(g.integers(6))]: avionics(m, a, y, (0.27, 0.19, 0.3), c, n, "dial"), 0.17, 0.21),
        lambda: (lambda m, a, y, c=col(), n=names[int(g.integers(6))]: avionics(m, a, y, (0.33, 0.14, 0.32), c, n, "glass"), 0.2, 0.16),
        lambda: (lambda m, a, y, c=col(): gas_sphere(m, a, y, 0.11, c), 0.13, 0.29),
        lambda: (lambda m, a, y, c=col(): gas_bottle(m, a, y, 0.38, 0.062, c), 0.08, 0.42),
        lambda: (lambda m, a, y, c=col(): cable_reel(m, a, y + 25, 0.13, 0.13, c), 0.13, 0.27),
        lambda: (lambda m, a, y: hose_coil(m, a, y, 0.14, 4), 0.18, 0.15),
        lambda: (lambda m, a, y, c=col(): valve(m, a, y, 1.0, c), 0.1, 0.23),
        lambda: (lambda m, a, y: nozzle(m, a, y, 0.105), 0.12, 0.27),
        lambda: (lambda m, a, y, s=int(g.integers(99)): tiles(m, a, y, 5, s), 0.13, 0.18),
        lambda: (lambda m, a, y: gears(m, a, y), 0.13, 0.19),
        lambda: (lambda m, a, y: filters(m, a, y, 2), 0.13, 0.21),
        lambda: (lambda m, a, y, c=col(): actuator(m, a, y, 0.42, c), 0.23, 0.13),
        lambda: (lambda m, a, y: stick(m, a, y), 0.1, 0.34),
        lambda: (lambda m, a, y, c=col(): lamp_unit(m, a, y, 0.09, c), 0.12, 0.24),
        lambda: (lambda m, a, y, c=col(): pulley(m, a, y + 60, c), 0.09, 0.32),
        lambda: (lambda m, a, y, c=col(): pp.toolbox(m, a, y, c), 0.25, 0.27),
        lambda: (lambda m, a, y: pp.armature(m, a, y), 0.15, 0.18),
        lambda: (lambda m, a, y, c=col(): pp.tote(m, a, y, (0.4, 0.22, 0.32), c, ("SEALS", "PLUGS", "CLIPS", "LAMPS")[int(g.integers(4))]), 0.22, 0.25),
        lambda: (lambda m, a, y, c=col(): jerrycan(m, a, y, c), 0.18, 0.47),
        lambda: (lambda m, a, y, c=col(): drill(m, a, y, c), 0.18, 0.08),
        lambda: (lambda m, a, y, n=("RAGS", "VALVES", "WIRE")[int(g.integers(3))]: pp.carton(m, a, y, (0.3, 0.22, 0.28), label=n, seed=1), 0.17, 0.23),
    ]
    bag = []
    while True:
        if not bag:
            bag = [int(i) for i in g.permutation(len(kinds))]
        yield kinds[bag.pop()]()


def _larder(g):
    kinds = [
        lambda: (lambda m, a, y: can_food(m, a, y, int(g.integers(99))), 0.1, 0.21),
        lambda: (lambda m, a, y: can_food(m, a, y, int(g.integers(99)), 2), 0.1, 0.11),
        lambda: (lambda m, a, y, n=("FLOUR", "RICE", "OATS", "BEANS")[int(g.integers(4))]: sack(m, a, y, n, seed=int(g.integers(99)), size=(0.28, 0.4, 0.2)), 0.16, 0.42),
        lambda: (lambda m, a, y: crate_box(m, a, y, (0.42, 0.2, 0.32), fill=(("#A8301E", "#C2502A"), ("#C08A30", "#8E9A3A"), ("#9A6A3A",), ("#6E8A3A",))[int(g.integers(4))], seed=int(g.integers(99))), 0.23, 0.26),
        lambda: (lambda m, a, y, k=int(g.integers(3)): pp.jar(m, a, y, ("SALT", "TEA", "SUGAR")[k], ("#D8D2C4", "#3A2A18", "#C9A878")[k]), 0.07, 0.22),
        lambda: (lambda m, a, y, k=int(g.integers(3)): pp.jar(m, a, y, ("CHUTNEY", "PICKLE", "HONEY")[k], glass=False, h=0.2, r=0.06), 0.08, 0.25),
        lambda: (lambda m, a, y, n=("SOAP", "MILK", "MATCHES")[int(g.integers(3))]: pp.carton(m, a, y, (0.3, 0.2, 0.26), label=n, seed=2), 0.17, 0.21),
        lambda: (lambda m, a, y: jerrycan(m, a, y, "#7E9096"), 0.18, 0.47),
        lambda: (lambda m, a, y, c=PAINTS[int(g.integers(8))]: pp.tote(m, a, y, (0.38, 0.2, 0.3), c, ("CUPS", "ROPE", "SEED")[int(g.integers(3))]), 0.21, 0.23),
    ]
    bag = []
    while True:
        if not bag:
            bag = [int(i) for i in g.permutation(len(kinds))]
        yield kinds[bag.pop()]()


def _plain(g, food=False):
    """Cheap to draw: boxes, cans and totes, to fill a shelf out once it has enough busy things on it."""
    words = ("SOAP", "RICE", "TEA", "MILK", "CUPS", "OATS", "YEAST") if food else ("RAGS", "SEALS", "WIRE", "LAMPS", "CLIPS", "PIPE", "TAPE")
    n = int(g.integers(30))
    while True:
        n += 1
        c, w = PAINTS[n * 3 % 8], words[n % 7]
        k = int(g.integers(4))
        if k == 0:
            yield (lambda m, a, y, c=c, w=w: pp.tote(m, a, y, (0.34, 0.2, 0.3), c, w)), 0.19, 0.23
        elif k == 1:
            yield (lambda m, a, y, w=w, n=n: pp.carton(m, a, y, (0.24 + 0.04 * (n % 3), 0.2 + 0.05 * (n % 2), 0.28), label=w, seed=n)), 0.17, 0.26
        elif k == 2:
            yield (lambda m, a, y, n=n: crate_box(m, a, y, (0.36, 0.17, 0.3), seed=n, junk=not food)), 0.19, 0.2
        else:
            yield (lambda m, a, y, c=c: jerrycan(m, a, y, c)), 0.18, 0.47


def row(m, g, x0, x1, y, z, head, source, gap=0.03, turn=9, rot=0.0, budget=4500, food=False):
    """Things set side by side from x0 to x1, none taller than `head`, busy ones until `budget` triangles are used."""
    x, misses, start, plain = x0, 0, m.tris(), _plain(g, food)
    while misses < 14:
        fn, hw, h = next(source if m.tris() - start < budget else plain)
        if h > head - 0.02 or x + 2 * hw > x1:
            misses += 1
            continue
        fn(m, (x + hw, y, z + g.uniform(-0.02, 0.02)), rot + float(g.uniform(-turn, turn)))
        x += 2 * hw + gap + 0.05 * g.random()


# ---------------------------------------------------------------- furniture
@put
def stool(m, color=ORANGE, h=0.47, seat="cushion"):
    """Workshop stool on a cast foot: a padded seat with a steel rim, a foot ring, a screw post."""
    m.lathe("steel_satin", [(0.173, 0), (0.173, 0.012), (0.06, 0.035), (0.03, 0.05)], seg=18, color="#4A4D50", crease=60)
    for a in range(4):
        bolt(m, (0.135 * math.cos(a * 1.571 + 0.7), 0.0215, 0.135 * math.sin(a * 1.571 + 0.7)), r=0.008)
    m.rod("steel_satin", (0, 0.045, 0), (0, h * 0.62, 0), 0.027, seg=10, color="#5A5D60")
    m.rod("steel_clean", (0, h * 0.6, 0), (0, h - 0.06, 0), 0.019, seg=10)
    m.lathe("steel_satin", [(0.026, h * 0.6), (0.036, h * 0.61), (0.036, h * 0.67), (0.018, h * 0.68)], seg=10)
    t = np.linspace(0, 2 * math.pi, 29)
    if h > 0.6:
        m.tube("steel_clean", np.column_stack([0.15 * np.cos(t), 0 * t + h * 0.36, 0.15 * np.sin(t)]), 0.009, 8, caps=False)
        for a in range(3):
            m.rod("steel_clean", (0.02 * math.cos(a * 2.094), h * 0.36, 0.02 * math.sin(a * 2.094)), (0.146 * math.cos(a * 2.094), h * 0.36, 0.146 * math.sin(a * 2.094)), 0.007, seg=7)
    m.lathe("steel_satin", [(0.018, h - 0.077), (0.16, h - 0.058), (0.178, h - 0.052), (0.178, h - 0.034)], seg=18, crease=50)
    m.lathe("leather", [(0.176, h - 0.036), (0.181, h - 0.02), (0.165, h - 0.001), (0.09, h + 0.004), (0, h - 0.004)], seg=18, color=_rgb(color) / _rgb("#6B452F") * 0.8, crease=80)
    m.lathe("plastic", [(0.011, h - 0.004), (0.009, h), (0, h)], seg=8, color=_rgb(color) * 0.6)


@put
def bedding(m, w=1.86, d=0.78, blanket=BLUE, sheet="#CFC6B4", seed=0, slept=False):
    """Mattress, pillow and a blanket folded back at the top, lying along X with the head at -X. 0.13 m thick."""
    m.box("cloth", (w, 0.122, d), (0, 0.061, 0), bevel=0.02, color=sheet)
    pp.pillow(m, (-w / 2 + 0.25, 0.118, 0.01), 90 + (6 if slept else -3), (d * 0.72, 0.11, 0.36), "cloth", "#DDD5C4", seed=seed, dent=0.35)
    g = np.random.default_rng(seed)
    q = g.random(6) * 6.28
    x0, x1 = -w * 0.17, w / 2 + 0.012

    def quilt(u, v, lift=0.0):
        x = x0 + (x1 - x0) * u
        s = 2 * v - 1
        o = d / 2 + 0.02
        flat = min(abs(s) * 1.28, 1.0)
        z = math.copysign(o * math.sin(flat * math.pi / 2) ** 0.8, s) if flat < 1 else math.copysign(o, s)
        drop = max(0, (abs(s) * 1.28 - 1) / 0.28)
        ends = max(0, (u - 0.93) / 0.07)
        y = 0.142 - 0.1 * drop - 0.05 * ends ** 2 + (1 - drop) * (0.006 * math.sin(9 * u + 3 * s + q[0]) + 0.005 * math.sin(17 * u - 6 * s + q[1]))
        if slept:
            y += 0.03 * math.exp(-((u - 0.45) ** 2) * 30 - (s - 0.2) ** 2 * 5) * (1 - drop)
        z += 0.006 * math.sin(26 * u + q[2]) * drop
        return (x, y + lift, z)
    c = _rgb(blanket)
    m.sheet("cloth", quilt, 26, 22, color=lambda u, v: c * (0.72 if 0.9 < u < 0.96 or 0.82 < u < 0.86 else 1.0), both=False)
    # the turned-back top edge, showing the paler underside
    m.sheet("cloth", lambda u, v: np.array(quilt(0.0, v)) + [0.0 + 0.2 * u - 0.012 * math.sin(math.pi * u), 0.003 + 0.02 * math.sin(math.pi * u) ** 0.5 + 0.008, 0.014 * (1 if v > 0.5 else -1)], 8, 22, color=c * 0.4 + _rgb(sheet) * 0.6, both=False)


@put
def bottle(m, color="#2F5A3C", h=0.28, r=0.038, label="GIN", cap=INK, k=0):
    """Bottle with a neck, a cap and a paper label. `k` picks round, square-shouldered or squat."""
    sh = ((0.62, 0.74, 0.32), (0.7, 0.76, 0.36), (0.5, 0.68, 0.3))[k % 3]
    m.lathe("enamel", [(r * 0.94, 0), (r, 0.006), (r, h * sh[0]), (r * 0.86, h * (sh[0] + 0.07)), (r * sh[2], h * sh[1] + h * 0.04), (r * 0.3, h * 0.95)],
            seg=14, color=color, crease=60)
    m.lathe("plastic", [(r * 0.3, h * 0.93), (r * 0.4, h * 0.93), (r * 0.4, h * 0.99), (0, h * 0.995)], seg=10, color=cap)
    m.sheet("paper", lambda u, v: ((r + 0.0008) * math.sin((u - 0.5) * 2.4), h * (0.16 + 0.32 * v), (r + 0.0008) * math.cos((u - 0.5) * 2.4)), 6, 1, color="#E2D8C0", both=False)
    if label:
        s = min(0.02, 0.05 / len(label) / 0.5)
        m.text("plastic", label, s, (0, h * 0.3, r + 0.001), depth=0.0006, color=INK)


@put
def junction(m, color=GREY, label="", ways=3):
    """Floor or wall junction box, 0.3 x 0.2 x 0.16, lid screwed down, cable glands on the +Z side."""
    m.box("enamel", (0.3, 0.19, 0.16), (0, 0.095, 0), bevel=0.008, color=color)
    m.box("enamel", (0.29, 0.012, 0.15), (0, 0.195, 0), bevel=0.004, color=_rgb(color) * 0.8)
    for x in (-0.125, 0.125):
        for z in (-0.055, 0.055):
            m.cyl("steel_clean", 0.007, 0.004, (x, 0.2, z), seg=8)
    for x in (-0.17, 0.17):
        m.box("steel_satin", (0.05, 0.006, 0.07), (x, 0.003, 0), bevel=0.001)
        bolt(m, (x + 0.004 * np.sign(x), 0.006, 0), r=0.008)
    for i in range(ways):
        m.cyl("rubber", 0.022, 0.03, ((i - (ways - 1) / 2) * 0.085, 0.09, 0.078), rx(90), seg=14)
    if label:
        m.text("plastic", label, 0.032, (0, 0.135, 0.0805), depth=0.0006, color=INK)


def flue(m, at, y0, y1, r=0.09, mat="rust"):
    """Stove pipe from y0 up through a ceiling at y1: sleeve joints, clamp, heat plate round the hole."""
    x, _, z = np.asarray(at, float)
    m.cyl(mat, r, y1 - y0, (x, y0, z), seg=24, caps=False)
    y = y0
    while y < y1 - 0.2:
        m.lathe("steel_dark", [(r, -0.03), (r + 0.007, -0.028), (r + 0.007, 0.028), (r, 0.03)], (x, y + 0.03, z), seg=24)
        y += 0.9
    m.lathe("steel", [(r + 0.002, 0), (r * 2.3, 0), (r * 2.3, 0.01), (r + 0.002, 0.03)], (x, y1 - 0.01, z), rx(180), seg=28)
    for a in range(4):
        bolt(m, (x + r * 2 * math.cos(a * 1.571 + 0.78), y1 - 0.02, z + r * 2 * math.sin(a * 1.571 + 0.78)), rx(180), 0.009)
    return m


def chimney(m, at, y0, y1, r=0.13, slope=0.0):
    """Outside end of a stove pipe: flashing at y0 where it comes through the skin, a rain cap at y1."""
    x, _, z = np.asarray(at, float)
    m.cyl("rust", r, y1 - y0 + 0.3, (x, y0 - 0.3, z), seg=24)
    m.lathe("steel_dark", [(r * 2.6, 0), (r * 2.6, 0.02), (r + 0.01, 0.12), (r, 0.12)], (x, y0, z), rz(slope), seg=26)
    m.lathe("rust", [(0, 0.3), (r * 1.9, 0.17), (r * 1.9, 0.15), (0, 0.27)], (x, y1, z), seg=26)
    for a in range(3):
        c, s = math.cos(a * 2.094), math.sin(a * 2.094)
        m.rod("steel_dark", (x + r * 0.95 * c, y1 - 0.08, z + r * 0.95 * s), (x + r * 1.3 * c, y1 + 0.2, z + r * 1.3 * s), 0.008, seg=6)
    return m


def curtain(m, a, b, drop, color, seed=0, up=0.25):
    """Cloth in folds on a rod between two points, on rings. The rod hangs from the ceiling, `up` above it."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    d = (b - a) / np.linalg.norm(b - a)
    n = np.cross([0, 1.0, 0], d)
    g = np.random.default_rng(seed)
    k = [g.uniform(0, 6.28), g.uniform(0, 6.28)]
    m.rod("steel_dark", a, b, 0.011, seg=10, caps=True)
    for p in (a, b):
        m.sphere("steel_dark", 0.02, p, seg=10, rings=6)
    for p in (a + d * 0.08, b - d * 0.08):
        m.rod("steel_dark", p, p + [0, up, 0], 0.007, seg=8)
        m.cyl("steel_dark", 0.03, 0.008, p + [0, up - 0.008, 0], seg=16)
    L = float(np.linalg.norm(b - a))
    w = int(L / 0.17)

    def f(u, v):
        s = 0.04 + (L - 0.08) * u
        return a + d * s + [0, -0.035 - (drop - 0.035) * v - 0.015 * math.sin(3 * u + k[1]) * v, 0] + n * (0.03 + 0.02 * v) * math.sin(w * 2 * math.pi * u + k[0] + 0.7 * v * math.sin(5 * u))
    m.sheet("cloth", f, w * 8, 5, color=color, both=True)
    for i in range(w + 1):
        t = np.linspace(0, 2 * math.pi, 11)
        c = a + d * (0.05 + (L - 0.1) * i / w) - [0, 0.012, 0]
        m.tube("steel_satin", c + np.outer(0.022 * np.cos(t), n) + np.outer(0.022 * np.sin(t), [0, 1.0, 0]), 0.0025, 5, caps=False)
    return m


def lamp_string(m, a, b, sag=0.35, every=0.62, seed=0, hooks=(None, None)):
    """Bulbs in rubber holders on a sagging cable between two eye bolts. `hooks`: the way each wall faces, as a vector,
    for a plate with an eye; None ties the end off on a shackle."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    L = float(np.linalg.norm(b - a))
    c = catenary(a, b, sag, max(12, int(L * 3)))
    m.tube("rubber", c, 0.008, 6)
    n = max(3, int(L / every))
    g = np.random.default_rng(seed)
    for i in range(1, n):
        t = i / n
        p = a * (1 - t) + b * t - [0, sag * 4 * t * (1 - t), 0]
        m.lathe("plastic", [(0, 0.012), (0.012, 0.008), (0.017, -0.006), (0.019, -0.045), (0.015, -0.047)][::-1], p, seg=14, color=INK, crease=60)
        k = ["lamp_warm", "lamp_warm", "lamp_amber", "lamp_warm", "lamp_red"][int(g.integers(5))]
        m.lathe(k, [(0, -0.128), (0.02, -0.122), (0.031, -0.1), (0.03, -0.082), (0.016, -0.052), (0.013, -0.045)], p, seg=16, color=0.45, crease=80)
    for p, h in ((a, hooks[0]), (b, hooks[1])):
        t = np.linspace(0, 2 * math.pi, 13)
        if h is None:
            m.tube("steel_satin", p + np.column_stack([0.02 * np.cos(t), 0.02 * np.sin(t), 0 * t]), 0.005, 6, caps=False)
            continue
        h = np.asarray(h, float) / np.linalg.norm(h)
        from ..kit.mesh import align_y
        q = align_y(h)
        m.box("steel_satin", (0.09, 0.008, 0.09), p - h * 0.046, q, bevel=0.002)
        m.rod("steel_satin", p - h * 0.045, p - h * 0.018, 0.007, seg=8)
        m.tube("steel_satin", p + np.outer(0.02 * np.cos(t), h) + np.outer(0.02 * np.sin(t), [0, 1.0, 0]), 0.005, 6, caps=False)
    return m
