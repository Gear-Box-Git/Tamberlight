"""Burrow & Daughters' own small things: cooking, bedding, planting, stores and old pump-work.
Same style as props.py: each function draws at the origin with its front to +Z, and callers say where.
Sizes are real. Warm timber, enamel, patchwork and cast iron."""
import math

import numpy as np

from ..kit import mesh as mesh_module
from ..kit.borrow import boots, gear, garment  # noqa: F401  (handed on to the kit)
from ..kit.mesh import I3, Mesh, _rgb, align_y, rx, ry, rz, smooth_path
from ..kit.screens import PAGES, page
from . import props as pp
from .props import INK, put

PAGES.update({
    "burrow_tower": ("SHAFT ONE  TOWER", [("PAD 1", "CLEAR"), ("MOUTH", "OPEN"), ("PLATES", 0.92), ("LAMPS", "8 / 8"), ("!TRAFFIC", "1 INBOUND")]),
    "burrow_lane": ("LANE", [("RANGE", "1 240 M"), ("CLOSING", "6 M/S"), ("DRIFT", 0.18), ("!KEEP TO THE", "GREEN SIDE")]),
    "burrow_air": ("HOUSE AIR", [("KITCHEN", 0.9), ("STORES", 0.86), ("FACE", 0.62), ("PUMP ROOM", "OFF"), ("!FILTER", "2 DAYS")]),
    "burrow_power": ("HOUSE POWER", [("PLATES", 0.55), ("RANGE", 0.4), ("LAMPS", 0.22), ("SPARE", 0.61)]),
    "burrow_jobs": ("WORK GOING", [("FLOUR, 14 SACKS", "HERE"), ("AMBER, 2 CRATES", "CORRIN"), ("PUMP SEALS", "HERE"), ("PASSENGER, 1", "VANTRY"), ("!SUPPER", "ALL WELCOME")]),
    "burrow_pad": ("YOUR SHIP", [("HULL", 0.91), ("FUEL", 0.58), ("AIR", 0.83), ("LEGS", "DOWN"), ("!REPAIR", "ASK AT BENCH")]),
    "burrow_clinic": ("THE LEDGES", [("WARD", "2 BEDS FREE"), ("SURGERY", "READY"), ("MEDICINES", "UP ONE"), ("TEA ROOM", "UP TWO"), ("!WAITING", "NOBODY")]),
    "burrow_beds": ("BEDS TONIGHT", [("GUEST 1", "FREE"), ("GUEST 2", "FREE"), ("GUEST 3", "KEPT"), ("GUEST 4", "FREE"), ("!SUPPER", "19 00")]),
    "burrow_stores": ("STORES", [("FLOUR", "14 SACKS"), ("BEANS", "60 TINS"), ("SEALS", "22"), ("!LAMP OIL", "LOW"), ("FILTERS", "9")]),
    "burrow_fuel": ("SHIP FUEL", [("TANK", 0.74), ("HOSE", "COUPLED"), ("PRICE", "PER KG"), ("!EARTH", "CLIP FIRST")]),
    "burrow_vitals": ("BED", [("HEART", "68"), ("BREATH", "14"), ("OXYGEN", 0.97), ("WARMTH", "36.8")]),
    "burrow_relay": ("RELAY 7", [("HEARD TODAY", "41"), ("CARRIED ON", "39"), ("NOISE", 0.23), ("!WAITING", "2")]),
    "burrow_dish": ("DISH", [("POINTING", "212 / 34"), ("CABLES", "LEVEL"), ("RECEIVER", 0.88), ("ICE", "NONE")]),
    "burrow_sky": ("SWEEP", [("BAND LOW", 0.35), ("BAND MID", 0.72), ("BAND HIGH", 0.18), ("!NEW VOICE", "BAND MID")]),
    "burrow_log": ("LISTENING LOG", ["0410 TERN, ALL WELL", "0625 HAUL RIG, LATE", "0750 TWO CLICKS, NO NAME", "!0915 CALL BACK KEEL UP", "1120 QUIET"]),
})

SIDE = np.array([[0, 1, 0], [0, 0, 1], [1, 0, 0]], float)      # prism: outline (z, y), depth along X
FRONT = np.array([[1, 0, 0], [0, 0, 1], [0, 1, 0]], float)     # prism: outline (x, y), depth along +Z
FLAT = rx(-90)


# ---------------------------------------------------------------- thrift: no more corners than can be seen
THRIFT = {"tol": 0.0, "bevel": 0.0, "text": 0.0, "under": False}


class thrift:
    """While this is on, round things made with Mesh get only the sides they need: no flat stands further than `tol` metres
    from the true circle. Edges rounded by `bevel` or less are left sharp, and small letters lose points that nobody can see.
    `under` leaves out the undersides of pots and tins, for goods that stand on a board.
        with thrift(0.001, 0.003): ..."""

    def __init__(self, tol=0.0008, bevel=0.0021, text=0.02, under=False):
        self.now = {"tol": tol, "bevel": bevel, "text": text, "under": under}

    def __enter__(self):
        self.old = dict(THRIFT)
        THRIFT.update(self.now)
        return self

    def __exit__(self, *a):
        THRIFT.update(self.old)

    def __call__(self, fn):
        """As a decorator."""
        def careful(*a, **k):
            with thrift(**self.now):
                return fn(*a, **k)
        return careful


def _sides(r, seg, least=6):
    t = THRIFT["tol"]
    if not t or r <= 0:
        return seg
    return min(seg, max(least, math.ceil(math.pi / math.acos(max(1 - t / r, -1)))) if t < r else least)


def _fewer(ring, tol):
    """A closed outline without the points that lie closer than `tol` to the line past them."""
    p = np.asarray(ring, float)
    if len(p) < 6:
        return p
    k = int(np.argmax(np.linalg.norm(p - p[0], axis=1)))
    keep, todo = {0, k}, [(0, k), (k, len(p))]
    q = np.vstack([p, p[:1]])
    while todo:
        a, b = todo.pop()
        if b - a < 2:
            continue
        d = q[b] - q[a]
        L = np.linalg.norm(d)
        v = q[a + 1:b] - q[a]
        e = np.abs(v[:, 0] * d[1] - v[:, 1] * d[0]) / L if L > 1e-9 else np.linalg.norm(v, axis=1)
        i = int(np.argmax(e))
        if e[i] > tol:
            keep.add(a + 1 + i)
            todo += [(a, a + 1 + i), (a + 1 + i, b)]
    return p[sorted(keep)] if len(keep) > 2 else p


def _spare(cls):
    if hasattr(cls, "_spared"):
        return
    cls._spared = True
    lathe, tube, box, sphere, prism, text = cls.lathe, cls.tube, cls.box, cls.sphere, cls.prism, cls.text

    def lathe_(self, mat, profile, at=(0, 0, 0), rot=I3, seg=24, color=1.0, arc=360.0, crease=35.0):
        n = _sides(max(abs(q[0]) for q in profile), seg) if arc == 360.0 else seg
        if THRIFT["under"] and np.asarray(rot)[1][1] > 0.99 and max(q[0] for q in profile) > 0.06 and len(profile) > 2 and tuple(profile[0]) == (0, 0) and profile[1][1] <= 0.003:
            profile = profile[1:]
        return lathe(self, mat, profile, at, rot, n, color, arc, crease)

    def tube_(self, mat, path, r, seg=8, color=1.0, caps=True):
        n = _sides(r, seg, 4)
        n += n % 2      # an even number, so that the lids lie corner on corner
        if not THRIFT["tol"]:
            return tube(self, mat, path, r, n, color, caps)
        tube(self, mat, path, r, n, color, False)
        p = np.asarray(path, float)
        for e, d in ((p[0], p[0] - p[1]), (p[-1], p[-1] - p[-2])) if caps else ():  # one disc at each end
            lathe(self, mat, [(r, 0), (0, 0)], e, align_y(d), n, color)
        return self

    def box_(self, mat, size, at=(0, 0, 0), rot=I3, bevel=0.01, color=1.0, solid=False, skip=""):
        return box(self, mat, size, at, rot, 0 if bevel <= THRIFT["bevel"] else bevel, color, solid, skip)

    def sphere_(self, mat, r, at=(0, 0, 0), seg=16, rings=8, squash=1.0, color=1.0, half=False):
        n = _sides(r, seg)
        return sphere(self, mat, r, at, n, min(rings, max(4, n // 3 + 1)) if THRIFT["tol"] else rings, squash, color, half)

    @mesh_module.noted
    def text_(self, mat, s, size, at=(0, 0, 0), rot=I3, depth=0.004, font=mesh_module.SANS, align="c", color=1.0, track=0.0):
        if not THRIFT["text"] or size > 0.12:
            return text(self, mat, s, size, at, rot, depth, font, align, color, track)
        tol = THRIFT["text"] * size
        self.prism = lambda mt, o, d, a, r, holes, c, bottom=True: prism(self, mt, _fewer(o, tol), d, a, r, [_fewer(h, tol) for h in holes], c, bottom)
        try:
            return text(self, mat, s, size, at, rot, depth, font, align, color, track)
        finally:
            del self.prism
    cls.lathe, cls.tube, cls.box, cls.sphere, cls.text = lathe_, tube_, box_, sphere_, text_


_spare(Mesh)


def tubes(m, mat, pts, r, seg=7, n=5, color=1.0, caps=True):
    return m.tube(mat, smooth_path(pts, n), r, seg, color=color, caps=caps)


# ---------------------------------------------------------------- growing things
@put
def planter(m, r=0.25, h=0.4, reach=0.6, seed=1, leaves=26, glaze="#A65E3C"):
    """A big glazed pot with a leafy plant: `reach` is how far the leaves spread."""
    g = np.random.default_rng(seed)
    m.lathe("enamel", [(0, 0.02), (r * 0.6, 0.02), (r * 0.62, 0), (r * 0.7, 0), (r * 0.72, 0.02), (r * 0.8, h * 0.3), (r * 0.95, h * 0.8), (r * 0.96, h * 0.86), (r * 1.06, h * 0.87),
                       (r * 1.08, h * 0.9), (r * 1.08, h * 0.98), (r * 1.05, h), (r * 0.96, h), (r * 0.93, h * 0.97), (r * 0.92, h * 0.86)], seg=36, color=glaze, crease=50)
    for y in (0.36, 0.42):  # two finger lines thrown in the clay
        k = r * (0.8 + 0.15 * (y - 0.3) / 0.5)
        m.lathe("enamel", [(k - 0.002, h * y - 0.008), (k + 0.007, h * y), (k + 0.002, h * y + 0.008)], seg=36, color=_rgb(glaze) * 0.55, crease=80)
    m.lathe("clay", [(r * 0.925, h * 0.87), (r * 0.5, h * 0.905), (0, h * 0.92)], seg=24, color="#4A382B", crease=80)
    for i in range(14):
        a, q = 6.28 * g.random(), r * 0.8 * math.sqrt(g.random())
        m.sphere("clay", 0.008 + 0.012 * g.random(), (q * math.cos(a), h * 0.905, q * math.sin(a)), seg=7, rings=4, squash=0.6, color="#6A5644")
    for i in range(leaves):
        a = 2.4 * i + 0.4 * g.random()
        t = i / leaves  # inner leaves stand up, outer ones arch over
        l, up = reach * (0.75 + 0.35 * g.random()), 1.75 - 1.05 * t + 0.25 * g.random()
        d, side = np.array([math.cos(a), 0, math.sin(a)]), np.array([-math.sin(a), 0, math.cos(a)])
        w, green, root = l * (0.095 + 0.03 * g.random()), 0.7 + 0.45 * g.random(), r * (0.12 + 0.35 * t)
        tw = 0.4 * (g.random() - 0.5)

        def leaf(u, v):
            c = v * 2 - 1
            wide = w * (0.10 + 0.9 * math.sin(math.pi * min(max((u - 0.22) / 0.78, 0), 1) ** 0.75)) * (1.0 if u < 0.97 else 0.4)
            run = root + l * u * (1 - 0.22 * u * (1 - t * 0.5))
            y = h * 0.9 + l * (up * u - (0.75 + 0.5 * t) * u * u)
            return d * run + np.array([0, y + 0.3 * wide * abs(c) + 0.012 * l * math.sin(u * 40) * abs(c), 0]) + side * (c * wide + tw * l * u * u * 0.4)
        shade = lambda u, v, k=green: np.array([0.95, 1.05, 0.8]) * k * (1.25 if abs(v - 0.5) < 0.05 else 0.78 + 0.22 * u)
        m.sheet("leaf", leaf, *((8, 2) if THRIFT["tol"] else (14, 4)), color=shade, both=False)


@put
def mushroom(m, r=0.05, h=0.08, cap="#C9A27A", lean=0.0, seg=11):
    """One mushroom: a stalk thick at the foot, a domed cap with a rolled edge and dark gills."""
    q = rz(lean)
    m.lathe("skin_fruit", [(r * 0.36, -0.01), (r * 0.24, h * 0.95)], rot=q, seg=4, color="#D8CFBC", crease=80)
    m.lathe("skin_fruit", [(0, h * 0.94), (r, h * 0.89)], rot=q, seg=seg, color="#6E5442", crease=80)
    m.lathe("skin_fruit", [(r, h * 0.89), (r * 0.74, h * 0.92 + r * 0.42), (0, h * 0.92 + r * 0.62)], rot=q, seg=seg, color=cap, crease=80)


# ---------------------------------------------------------------- cooking
def _lid(m, mat, r, y, color):
    m.lathe(mat, [(0, y), (r + 0.004, y), (r + 0.006, y + 0.005), (r * 0.9, y + 0.012), (r * 0.5, y + 0.026), (0, y + 0.032)], seg=30, color=color, crease=60)
    m.lathe("plastic", [(0, y + 0.03), (0.007, y + 0.03), (0.007, y + 0.042), (0.018, y + 0.048), (0.02, y + 0.056), (0.012, y + 0.063), (0, y + 0.064)], seg=16, color=INK, crease=60)


@put
def cookpot(m, r=0.15, h=0.2, color="#8E2F22", mat="enamel", lid=True, food=None):
    """Cooking pot with two loop handles and a lid, or open with something in it."""
    m.lathe(mat, [(0, 0), (r - 0.014, 0), (r - 0.004, 0.005), (r, 0.02), (r, h - 0.006), (r + 0.004, h), (r - 0.003, h + 0.001), (r - 0.006, h - 0.006), (r - 0.006, h * 0.3 if not food else h * 0.7)],
            seg=32, color=color, crease=50)
    for s in (-1, 1):
        tubes(m, "steel_clean" if mat != "enamel" else mat, [(s * (r - 0.002), h * 0.78, -0.045), (s * (r + 0.032), h * 0.8, -0.036), (s * (r + 0.036), h * 0.8, 0.036), (s * (r - 0.002), h * 0.78, 0.045)], 0.0065, 7, color=1.0 if mat != "enamel" else color)
        for z in (-0.045, 0.045):
            m.box(mat, (0.006, 0.024, 0.026), (s * (r + 0.001), h * 0.78, z), bevel=0.002, color=color)
    if lid:
        _lid(m, mat, r, h, color)
    else:
        m.lathe("skin_fruit", [(r - 0.006, h * 0.72), (r * 0.6, h * 0.735), (0, h * 0.73)], seg=24, color=food or "#7A3A1E", crease=80)
        g = np.random.default_rng(int(r * 1000))
        for i in range(9):
            a, q = 6.28 * g.random(), r * 0.75 * math.sqrt(g.random())
            m.sphere("skin_fruit", 0.012 + 0.008 * g.random(), (q * math.cos(a), h * 0.735, q * math.sin(a)), seg=8, rings=5, squash=0.6, color=("#C2701F", "#D8C08A", "#6E7F3A")[i % 3])


@put
def frying_pan(m, r=0.13, hang=False):
    """Cast iron frying pan, handle to +X. `hang`: against a wall, handle up, its face to +Z."""
    q = Mesh()
    q.lathe("plastic", [(0, 0), (r * 0.82, 0), (r * 0.86, 0.004), (r, 0.04), (r + 0.003, 0.043), (r - 0.004, 0.043), (r * 0.84, 0.009), (0, 0.007)], seg=32, color="#1B1B1C", crease=50)
    q.beam("plastic", (r - 0.004, 0.036, 0), (r + 0.17, 0.046, 0), 0.026, 0.009, bevel=0.003, color="#1B1B1C")
    q.lathe("plastic", [(0.007, -0.0045), (0.017, -0.0045), (0.017, 0.0045), (0.007, 0.0045), (0.007, -0.0045)], (r + 0.18, 0.046, 0), seg=14, color="#1B1B1C")
    m.merge(q, (0, -r - 0.18, 0.046) if hang else (0, 0, 0), rz(90) @ rx(90) if hang else I3)


@put
def utensil(m, kind="ladle"):
    """A kitchen tool hanging from its eye at the origin, against a wall behind it."""
    m.tube("steel_clean", [(0.008 * math.sin(t), -0.008 - 0.008 * math.cos(t) + 0.008, 0) for t in np.linspace(0, 6.283, 11)], 0.002, 5, caps=False)
    if kind == "whisk":
        m.rod("steel_clean", (0, -0.014, 0), (0, -0.14, 0), 0.0065, seg=10, caps=True)
        for k in range(4):
            q = ry(45 * k)
            m.tube("steel_clean", [q @ np.array([0.032 * math.sin(t), -0.14 - 0.062 * (1 - math.cos(t)), 0]) for t in np.linspace(0, 6.283, 13)], 0.0013, 4, caps=False)
        return
    wood = kind == "spoon"
    m.beam("timber_pale" if wood else "steel_clean", (0, -0.012, 0), (0, -0.25, 0), 0.012, 0.008 if wood else 0.003, bevel=0.001)
    if kind == "ladle":
        m.lathe("steel_clean", [(0, -0.036), (0.026, -0.03), (0.042, -0.01), (0.045, 0.004), (0.043, 0.004), (0.038, -0.009), (0.022, -0.027), (0, -0.032)], (0, -0.268, 0.036), rx(18), seg=22, crease=70)
    elif kind == "slice":
        m.box("steel_clean", (0.075, 0.1, 0.0025), (0, -0.295, 0), bevel=0.001)
        for x in (-0.02, 0, 0.02):
            m.box("black", (0.006, 0.065, 0.0028), (x, -0.295, 0), bevel=0)
    elif kind == "skimmer":
        m.lathe("steel_clean", [(0, -0.008), (0.045, 0.0), (0.05, 0.004), (0.046, 0.003), (0, -0.005)], (0, -0.295, 0.004), rx(82), seg=24, crease=70)
        for i in range(8):
            m.cyl("black", 0.004, 0.0105, (0.026 * math.cos(i * 0.785), -0.295 + 0.026 * math.sin(i * 0.785), 0.002), rx(90), seg=6)
    else:
        m.lathe("timber_pale", [(0, -0.05), (0.02, -0.042), (0.031, -0.01), (0.028, 0.025), (0.008, 0.05)], (0, -0.285, 0), seg=16, crease=80)


@put
def loaf(m, l=0.3, cut=True):
    """Round-ended loaf on a board with a knife beside it."""
    m.box("timber_pale", (0.46, 0.022, 0.26), (0, 0.011, 0), bevel=0.005)
    m.cyl("black", 0.012, 0.0006, (-0.2, 0.022, 0), seg=14)

    def crust(u, v):
        a = math.pi * v
        k = (1 - abs(2 * u - 1) ** (5 if not cut or u < 0.5 else 60)) ** 0.5 if 0 < u < 1 else 0
        k = max(k, 0.02) * (1 + 0.025 * math.sin(u * 31))
        return (l * (u - 0.5) + 0.02, 0.022 + 0.085 * math.sin(a) ** 0.7 * k, 0.062 * math.cos(a) * k)
    m.sheet("skin_fruit", crust, 22, 12, color=lambda u, v: np.array(_rgb("#A86A34")) * (0.7 + 0.5 * abs(math.sin(u * 15.5)) * math.sin(math.pi * v)), both=False)
    m.prism("skin_fruit", [(0.06 * math.cos(a), 0.083 * math.sin(a) ** 0.7) for a in np.linspace(0, math.pi, 13)], 0.002, (l / 2 + 0.018, 0.0225, 0), SIDE, color="#E2C79A")
    for k in range(2):  # slices that have been cut and leaned over
        m.prism("skin_fruit", [(0.058 * math.cos(a), 0.082 * math.sin(a) ** 0.7) for a in np.linspace(0, math.pi, 13)], 0.014, (l / 2 + 0.026 + 0.02 * k, 0.023, 0), rz(-14 - 12 * k) @ SIDE, color="#D9B884")
    m.box("steel_clean", (0.2, 0.0016, 0.024), (-0.02, 0.024, 0.1), ry(4), bevel=0)
    m.box("timber_dark", (0.11, 0.016, 0.022), (-0.172, 0.03, 0.111), ry(4), bevel=0.005)


@put
def jug(m, color="#C9C2B4", h=0.2, r=0.062):
    """Enamel jug with a pouring lip to +X and a handle."""
    m.lathe("enamel", [(0, 0), (r, 0), (r * 1.12, 0.01), (r * 1.2, h * 0.3), (r * 0.9, h * 0.72), (r * 0.82, h * 0.85), (r * 0.95, h), (r * 0.9, h), (r * 0.76, h * 0.84), (0, h * 0.6)], seg=28, color=color, crease=60)
    m.lathe("enamel", [(r * 0.95, h - 0.004), (r * 0.985, h + 0.001), (r * 0.94, h + 0.004), (r * 0.9, h)], seg=28, color="#2B3A4A", crease=60)
    m.prism("enamel", [(r * 0.7, -0.022), (r * 1.45, 0), (r * 0.7, 0.022)], 0.006, (0, h - 0.005, 0), rz(6), color=color)
    tubes(m, "enamel", [(-r * 0.8, h * 0.88, 0), (-r * 1.7, h * 0.86, 0), (-r * 1.85, h * 0.55, 0), (-r * 1.1, h * 0.28, 0)], 0.007, 8, color=color)


@put
def place_setting(m, color="#C9C0AF", cup="#4B6076", bowl=True, seed=0):
    """Plate, bowl, fork, spoon and a mug, for somebody sitting at +Z."""
    pp.plate(m, (0, 0, 0), 0, color)
    if bowl:
        m.lathe("enamel", [(0, 0.008), (0.035, 0.008), (0.04, 0.014), (0.07, 0.036), (0.078, 0.055), (0.075, 0.056), (0.066, 0.038), (0.034, 0.018), (0, 0.016)], seg=22, color=color, crease=60)
        if seed % 3 == 1:
            m.lathe("skin_fruit", [(0.066, 0.038), (0, 0.04)], seg=18, color="#8A4A22", crease=80)
    for x, spoon in ((-0.16, False), (0.155, True)):
        m.beam("steel_clean", (x, 0.003, 0.09), (x, 0.004, -0.03), 0.009, 0.002, bevel=0)
        if spoon:
            m.sphere("steel_clean", 0.017, (x, 0.004, -0.045), seg=10, rings=5, squash=0.3)
        else:
            m.box("steel_clean", (0.02, 0.002, 0.018), (x, 0.004, -0.036), bevel=0)
            for k in (-0.0075, 0, 0.0075):
                m.box("steel_clean", (0.0035, 0.002, 0.03), (x + k, 0.005, -0.058), bevel=0)
    pp.mug(m, (0.13, 0, -0.13), 30 + 50 * seed, cup)


@put
def crock_stack(m, n=5, color="#C9C0AF", r=0.12):
    """Plates in a stack."""
    for i in range(n):
        y = 0.011 * i
        m.lathe("enamel", [(r * 0.62, y), (r * 0.66, y + 0.006), (r, y + 0.018)], seg=22, color=color, crease=60)
    y = 0.011 * (n - 1)
    m.lathe("enamel", [(r, y + 0.021), (r * 0.64, y + 0.010), (0, y + 0.008)], seg=26, color=color, crease=60)


@put
def towel(m, w=0.36, h=0.5, color="#C9C0AF", stripe="#8A3A2C", over=0.012):
    """A cloth hung over a rail at the origin, longer in front."""
    def f(u, v):
        s = (v - 0.4) * h * 1.6
        x = (u - 0.5) * w * (1 - 0.05 * abs(s) / h)
        fold = 0.007 * math.sin(u * 17 + 1) * min(abs(s) * 6, 1)
        if abs(s) < over * 1.6:
            a = s / (over * 1.6) * math.pi / 2
            return (x, over * math.cos(a), over * math.sin(a))
        return (x, -abs(s) + over * 1.6, math.copysign(over, s) + fold)
    m.sheet("cloth", f, 14, 24, color=lambda u, v: _rgb(stripe if 0.86 < v < 0.9 or 0.92 < v < 0.94 else color), both=False)


# ---------------------------------------------------------------- bedding
def _patch(kind, i, j, u, v):
    """Which of the four colours a point of a patch has: plain, two triangles, or a square in a square."""
    if kind == 0:
        return 0
    if kind == 1:
        return 0 if u + v < 1 else 1
    return 1 if max(abs(u - 0.5), abs(v - 0.5)) < 0.27 else 0


def quilt(m, w, d, at=(0, 0, 0), rot=I3, cols=("#8A3A2C", "#C9B295", "#4B6076", "#B5602F"), cell=0.2, seed=0, drape=None, thick=0.018, bind=True):
    """Patchwork quilt w by d, sewn from pieced squares: each one puffs up between its seams and the edge is bound.
    `drape(x, z)` gives the point where that part of the flat quilt lies. Its top faces +Y before `rot`."""
    rng = np.random.default_rng(seed)
    nx, nz = max(2, round(w / cell)), max(2, round(d / cell))
    at = np.asarray(at, float)
    put_ = drape or (lambda x, z: np.array([x, 0.0, z]))

    def surf(x, z):
        """Point and direction of the outside."""
        e = 1e-3
        p = np.asarray(put_(x, z), float)
        n = np.cross(np.asarray(put_(x, z + e)) - p, np.asarray(put_(x + e, z)) - p)
        return p, n / max(np.linalg.norm(n), 1e-12)
    k = 2 if THRIFT["tol"] else 3
    t = np.linspace(0, 1, k + 1)
    q = Mesh()
    for i in range(nx):
        for j in range(nz):
            kind = int(rng.integers(3))
            a, b = cols[(i + 2 * j + rng.integers(2)) % 4], cols[(i + j + 1 + rng.integers(3)) % 4]
            if a == b:
                b = cols[(cols.index(a) + 1) % 4]
            shade = 0.88 + 0.2 * rng.random()
            G = np.zeros((k + 1, k + 1, 3))
            for y, u in enumerate(t):
                for x, v in enumerate(t):
                    p, n = surf(-w / 2 + w * (i + u) / nx, -d / 2 + d * (j + v) / nz)
                    G[y, x] = p + n * (thick * (0.55 + 0.45 * (16 * u * (1 - u) * v * (1 - v)) ** 0.4) + 0.0015 * rng.random())
            N = np.cross(np.gradient(G, axis=1), np.gradient(G, axis=0))
            N /= np.maximum(np.linalg.norm(N, axis=2, keepdims=True), 1e-12)
            P, NN, U, C, T = [], [], [], [], []
            for y in range(k):  # corners are not shared, so that colours end sharply at the seams
                for x in range(k):
                    if kind == 1 and x + y == k - 1:
                        tri = [((y, x), (y + 1, x), (y, x + 1), 0), ((y + 1, x + 1), (y, x + 1), (y + 1, x), 1)]
                    else:
                        c = _patch(kind, i, j, (y + 0.5) / k, (x + 0.5) / k)
                        tri = [((y, x), (y + 1, x), (y + 1, x + 1), c), ((y, x), (y + 1, x + 1), (y, x + 1), c)]
                    for r0, r1, r2, c in tri:
                        T.append((len(P), len(P) + 1, len(P) + 2))
                        for r in (r0, r1, r2):
                            P.append(G[r])
                            NN.append(N[r])
                            U.append(((i + r[0] / k) * w / nx, (j + r[1] / k) * d / nz))
                            C.append(_rgb((a, b)[c]) * shade)
            q.add("cloth", P, NN, U, T, np.array(C))
    # lining, and the binding round the edge; where it hangs over something both bend as finely as the top does
    if drape:
        nx, nz = nx * k, nz * k
    s = [[surf(-w / 2 + w * i / nx, -d / 2 + d * j / nz) for j in range(nz + 1)] for i in range(nx + 1)]
    G, N = np.array([[a[0] for a in r] for r in s]), np.array([[a[1] for a in r] for r in s])
    o = nz + 1
    ii, jj = np.meshgrid(np.arange(nx), np.arange(nz), indexing="ij")
    kk = (ii * o + jj).ravel()
    q.add("cloth", G, -N, np.stack(np.meshgrid(np.arange(nx + 1) * w / nx, np.arange(nz + 1) * d / nz, indexing="ij"), 2),
          np.vstack([np.column_stack([kk, kk + 1, kk + o + 1]), np.column_stack([kk, kk + o + 1, kk + o])]), cols[1])
    if bind:
        edge = [(-w / 2 + w * i / nx, -d / 2) for i in range(nx)] + [(w / 2, -d / 2 + d * j / nz) for j in range(nz)]
        edge += [(w / 2 - w * i / nx, d / 2) for i in range(nx)] + [(-w / 2, d / 2 - d * j / nz) for j in range(nz + 1)]
        q.tube("cloth", np.array([(lambda s: s[0] + s[1] * thick * 0.5)(surf(x, z)) for x, z in edge]), thick * 0.62, 6, color=_rgb(cols[0]) * 0.7, caps=False)
    m.merge(q, at, rot)
    return m


def over_edge(z_edge, drop_r=0.03, hang=0.25, y=0.0):
    """Drape for a quilt that lies flat up to z = z_edge and then hangs down the side."""
    def f(x, z):
        s = z - z_edge
        if s <= 0:
            return np.array([x, y, z])
        a = min(s / drop_r, math.pi / 2)
        k = s - drop_r * math.pi / 2
        return np.array([x, y - drop_r * (1 - math.cos(a)) - max(k, 0), z_edge + drop_r * math.sin(a) + (0.012 * math.sin(x * 16) * min(k / hang, 1) if k > 0 else 0)])
    return f


@put
def mattress(m, w, d, h=0.13, color="#C9BFA8"):
    """Ticking mattress, w by d: soft edges and a slight crown. The bedding hides the rest."""
    n, g = 24, []
    for e, y in ((0.02, 0.0), (0.0, 0.022), (-0.006, h * 0.5), (0.0, h - 0.022), (0.02, h - 0.003), (min(w, d) * 0.42, h + 0.012)):
        r = pp._ring(w / 2 - e, d / 2 - e, max(0.05 - e * 0.1, 0.01), n)
        g.append(np.column_stack([r[:, 0], np.full(n, y), r[:, 1]]))
    g = np.stack(g, 1)
    pp._skin(m, "cloth", g, color, (2 * (w + d), h + min(w, d)))
    m.prism("cloth", g[:, -1][:, [0, 2]], 0.0, (0, h + 0.012, 0), color=color, bottom=False)


@put
def bed_pillow(m, w=0.62, h=0.15, d=0.4, color=1.0, seed=0, dent=0.25):
    """Pillow lying flat, plump in the middle and pinched at the corners. Fewer points than props.pillow."""
    q = np.random.default_rng(seed).random(2) * 6.28

    def side(s):
        def f(u, v):
            u, v = math.sin((u - 0.5) * math.pi), math.sin((v - 0.5) * math.pi)
            k = max((1 - u * u) * (1 - v * v), 0) ** 0.42
            k *= 1 + 0.05 * math.sin(7 * u + 3 * v + q[0]) + 0.04 * math.sin(11 * v - 5 * u + q[1])
            k -= dent * math.exp(-6 * (u * u + v * v)) if s > 0 else 0
            return (w / 2 * u * (1 - 0.07 * (1 - v * v)), h / 2 * (1 + s * k), d / 2 * v * (1 - 0.07 * (1 - u * u)))
        return f
    m.sheet("linen", side(1), 11, 10, color=color, both=False)
    m.sheet("linen", side(-1), 6, 6, color=color, both=False)


@put
def folded(m, w=0.4, d=0.3, n=3, cols=("#4F7566", "#C9C0AF", "#8A3A2C", "#4B6076")):
    """Folded blankets in a pile, rounded folds to the front."""
    for i in range(n):
        t, y = 0.045, 0.047 * i
        ww, dd = w * (1 - 0.03 * (i % 2)), d * (1 - 0.04 * ((i + 1) % 2))
        a = np.linspace(-math.pi / 2, math.pi / 2, 7)
        o = [(-dd / 2, y), (dd / 2 - t / 2, y)] + [(dd / 2 - t / 2 + t / 2 * math.cos(q), y + t / 2 + t / 2 * math.sin(q)) for q in a[1:-1]] + [(dd / 2 - t / 2, y + t), (-dd / 2, y + t)]
        m.prism("cloth", o, ww, (-ww / 2, 0, 0), SIDE, color=cols[i % len(cols)])
        for x in (-ww * 0.28, ww * 0.28):
            m.box("cloth", (0.02, 0.003, dd * 0.9), (x, y + t, -0.01), bevel=0, color=_rgb(cols[(i + 1) % len(cols)]))


@put
def reading_lamp(m):
    """Small brass lamp on a wall, face at z=0, shade turned down; a pull switch hangs from it."""
    m.cyl("steel_clean", 0.03, 0.012, rot=rx(90), seg=20, bevel=0.003, color="#C9A25A")
    tubes(m, "steel_clean", [(0, 0, 0.01), (0, 0.012, 0.05), (0, 0.03, 0.09), (0, 0.02, 0.115)], 0.005, 7, color="#C9A25A")
    q = rx(12)
    m.lathe("enamel", [(0.055, -0.055), (0.043, -0.02), (0.018, 0.004), (0.01, 0.018), (0, 0.018)], (0, 0.004, 0.115), q, seg=22, color="#1F4A38", crease=60)
    m.lathe("enamel", [(0, -0.002), (0.016, -0.001), (0.041, -0.022), (0.054, -0.0545)], (0, 0.004, 0.115), q, seg=22, color="#E4DDD2", crease=60)
    m.rod("steel_dark", (0, 0.012, 0.115), (0, -0.012, 0.114), 0.009, seg=10)
    m.sphere("window_warm", 0.017, (0, -0.02, 0.113), seg=12, rings=6)
    m.rod("steel_clean", (0.012, -0.004, 0.02), (0.012, -0.085, 0.02), 0.001, seg=4, color="#C9A25A")
    m.sphere("steel_clean", 0.005, (0.012, -0.088, 0.02), seg=8, rings=5, color="#C9A25A")


# ---------------------------------------------------------------- stores
@put
def sack(m, w=0.34, h=0.46, d=0.22, label="FLOUR", color="#B9A588", seed=0):
    """Full cloth sack standing up, its neck tied with string."""
    q = np.random.default_rng(seed).random(4) * 6

    def f(u, v):
        a = 6.28319 * u
        c, s = math.cos(a), math.sin(a)
        if v < 0.78:
            t = v / 0.78
            k = (0.86 + 0.16 * math.sin(math.pi * min(t * 1.1, 1))) * (1 if t < 0.8 else 1 - 0.55 * ((t - 0.8) / 0.2) ** 2) * (0.0 if v == 0 else 1)
            y = h * 0.84 * t
        elif v < 0.9:
            k, y = 0.25, h * (0.84 + 0.05 * (v - 0.78) / 0.12)
        else:
            k, y = 0.25 + 0.3 * (v - 0.9) / 0.1, h * (0.89 + 0.11 * (v - 0.9) / 0.1)
        k *= 1 + 0.03 * math.sin(5 * a + q[0] + 7 * v) + (0.10 * math.sin(11 * a) if v > 0.72 else 0.015 * math.sin(9 * v * 3 + q[1]))
        n = 0.7  # squarish on plan
        return (w / 2 * k * math.copysign(abs(c) ** n, c), y, d / 2 * k * math.copysign(abs(s) ** n, s))
    m.sheet("cloth", f, *((14, 10) if THRIFT["tol"] > 0.001 else (22, 16)), color=color, both=False)
    m.lathe("cloth", [(0.25 * w / 2 + 0.006, h * 0.852), (0.25 * w / 2 + 0.012, h * 0.862), (0.25 * w / 2 + 0.006, h * 0.872)], seg=16, color="#5A4632", crease=80)
    if label:
        s = min(0.05, w * 0.62 / len(label) / 0.5)
        z = d / 2 * 1.055
        m.text("plastic", label, s, (0, h * 0.42, z), depth=0.0012, color="#8E2F22")
        for y in (h * 0.42 - 0.025, h * 0.42 + s + 0.02):
            m.box("plastic", (w * 0.62, 0.005, 0.0012), (0, y, z), bevel=0, color="#8E2F22")


@put
def basket(m, w=0.4, d=0.28, h=0.2, fill="onion", seed=0):
    """Woven basket with two handles, filled with onions, potatoes, apples or wool."""
    few = THRIFT["tol"] > 0.001
    n = 16 if few else 20

    def ring(k, y):
        a = np.linspace(0, 2 * math.pi, n + 1)
        c, s = np.cos(a), np.sin(a)
        return np.column_stack([w / 2 * k * np.sign(c) * np.abs(c) ** 0.65, np.full(n + 1, y), d / 2 * k * np.sign(s) * np.abs(s) ** 0.65])
    rows = 5 if few else 7
    for i in range(rows):
        y = 0.012 + (h - 0.02) * i / (rows - 1)
        m.tube("cloth", ring(0.84 + 0.16 * i / (rows - 1), y) * [1, 1, 1], (0.022 if few else 0.0155) if i < rows - 1 else 0.018, 4, color=("#B08A56", "#9A7444")[i % 2], caps=False)
    a = np.linspace(0, 2 * math.pi, 17)[:-1]
    for t in a:
        c, s = math.cos(t), math.sin(t)
        p = np.array([w / 2 * math.copysign(abs(c) ** 0.65, c), 0, d / 2 * math.copysign(abs(s) ** 0.65, s)])
        m.beam("cloth", p * 0.865 + [0, 0.004, 0], p * 1.03 + [0, h, 0], 0.012, 0.007, color="#8A6538")
    m.prism("cloth", (ring(0.85, 0)[:-1])[:, [0, 2]], 0.01, color="#8A6538")
    for s in (-1, 1):
        tubes(m, "cloth", [(s * w * 0.5, h - 0.02, -0.06), (s * w * 0.51, h + 0.05, -0.045), (s * w * 0.51, h + 0.05, 0.045), (s * w * 0.5, h - 0.02, 0.06)], 0.009, 7, color="#9A7444")
    g = np.random.default_rng(seed)
    r, cols = {"onion": (0.036, ("#B06A32", "#C08A4A", "#8E3A3A")), "potato": (0.04, ("#A98558", "#94714A")), "apple": (0.037, ("#9A2F1C", "#A9A03A", "#B5602F")), "wool": (0.048, ("#8A3A2C", "#C9B295", "#4B6076", "#4F7566"))}[fill]
    m.prism("cloth", (ring(0.93, 0)[:-1])[:, [0, 2]], 0.002, (0, h * 0.62, 0), color="#3A2A1C")
    pts = []
    for _ in range(300):
        p = np.array([g.uniform(-w / 2 + r, w / 2 - r) * 0.93, 0, g.uniform(-d / 2 + r, d / 2 - r) * 0.93])
        near = [q for q in pts if np.hypot(*(p - q)[[0, 2]]) < 1.7 * r]
        if len(near) == 0:
            p[1] = h * 0.68
        elif len(near) == 1 or len(pts) > 11:
            continue
        else:
            p[1] = h * 0.68 + 1.1 * r
            if any(np.linalg.norm(p - q) < 1.4 * r for q in pts):
                continue
        pts.append(p)
    for i, p in enumerate(pts[:9 if few else 13]):
        q = rz(g.uniform(-50, 50)) @ rx(g.uniform(-50, 50))
        c = cols[i % len(cols)]
        if fill == "onion":
            m.lathe("enamel", [(0, -r * 0.8), (r * 0.6, -r * 0.7), (r, -0.05 * r), (r * 0.75, r * 0.55), (r * 0.22, r * 0.95), (r * 0.12, r * 1.5), (0, r * 1.5)], p, q, seg=8, color=c, crease=80)
        elif fill == "wool":
            m.sphere("cloth", r, p, seg=10, rings=6, color=c)
            for k in range(3):
                t = rz(60 * k) @ rx(40 * k)
                m.tube("cloth", [p + t @ np.array([r * math.cos(b), 0.2 * r, r * math.sin(b)]) for b in np.linspace(0, 6.28, 7)], 0.003, 3, color=_rgb(c) * 0.75, caps=False)
        else:
            k = (1, 0.72, 0.8) if fill == "potato" else (1, 0.92, 1)
            s = Mesh()
            s.sphere("skin_fruit", r, seg=9, rings=5, color=c)
            if fill == "apple":
                s.rod("plastic", (0, r * 0.85, 0), (0.004, r * 1.3, 0), 0.0018, seg=5, color="#4A3220")
            m.merge(s, p, q, k)


@put
def bottle(m, color="#3B4A2A", h=0.27, r=0.037, label="OIL"):
    m.lathe("enamel", [(0, 0.004), (r * 0.8, 0), (r, 0.006), (r, h * 0.6), (r * 0.85, h * 0.68), (r * 0.36, h * 0.8), (r * 0.34, h * 0.94), (r * 0.42, h * 0.945), (r * 0.42, h * 0.97), (0, h * 0.97)], seg=20, color=color, crease=50)
    m.cyl("plastic", r * 0.27, h * 0.05, (0, h * 0.965, 0), seg=12, color="#B58A5C")
    m.sheet("paper", lambda u, v: ((r + 0.0008) * math.sin((u - 0.5) * 2), h * (0.2 + 0.28 * v), (r + 0.0008) * math.cos((u - 0.5) * 2)), 10, 1, color="#E4DCC8", both=False)
    s = min(0.02, 0.06 / len(label) / 0.5)
    m.text("plastic", label, s, (0, h * 0.34 - s / 2, r + 0.0012), depth=0.0005, color=INK)


@put
def hose_coil(m, r=0.16, n=5, color="#1D1D1E", pipe=0.016):
    """A coil of hose lying flat, tied twice, with a brass coupling on the loose end."""
    t = np.linspace(0, 2 * math.pi * n, (13 if THRIFT["tol"] else 17) * n)
    k = t / (2 * math.pi)
    y = pipe + pipe * 1.75 * np.floor(k / 2) + 0 * t
    q = r - pipe * 2.0 * (np.abs((k % 2) - 1))
    m.tube("plastic", np.column_stack([q * np.cos(t), y, q * np.sin(t)]), pipe, 8, color=color)
    m.rod("steel_clean", (q[-1], y[-1], 0.0), (q[-1], y[-1], 0.05), pipe * 1.35, seg=16, caps=True, color="#C9A25A")
    for a in (50, 230):
        d = ry(a)
        m.lathe("cloth", [(pipe * 2.9, -0.008), (pipe * 3.0, 0.008)], d @ np.array([r - pipe, y.max() / 2 + pipe / 2, 0]), d @ rx(90), seg=14, color="#C9B295")


@put
def radio(m):
    """House radio in a timber case: a woven grille, two knobs, a lit dial and an aerial."""
    m.box("timber_dark", (0.32, 0.2, 0.13), (0, 0.108, 0), bevel=0.02)
    for x in (-0.12, 0.12):
        m.box("rubber", (0.03, 0.01, 0.1), (x, 0.005, 0), bevel=0.002)
    m.box("cloth", (0.15, 0.14, 0.003), (-0.065, 0.11, 0.0655), bevel=0, color="#A88A5A")
    for i in range(6):
        m.box("timber_dark", (0.005, 0.145, 0.008), (-0.13 + 0.026 * i, 0.11, 0.067), bevel=0.001)
    m.box("window_warm", (0.1, 0.035, 0.002), (0.085, 0.15, 0.0655), bevel=0, color=0.6)
    for i in range(8):
        m.box("plastic", (0.0015, 0.012 if i % 2 else 0.02, 0.001), (0.045 + 0.0115 * i, 0.15, 0.067), bevel=0, color=INK)
    m.box("plastic", (0.002, 0.03, 0.001), (0.072, 0.15, 0.0675), bevel=0, color="#9A3B2C")
    for x in (0.055, 0.115):
        m.cyl("plastic", 0.018, 0.016, (x, 0.075, 0.064), rx(90), seg=20, bevel=0.003, color="#C9C0AF")
        m.box("plastic", (0.002, 0.012, 0.001), (x, 0.081, 0.0805), bevel=0, color=INK)
    m.rod("steel_clean", (0.14, 0.2, -0.05), (0.2, 0.44, -0.07), 0.0022, seg=6, caps=True)


@put
def clock(m, r=0.13, hour=10, minute=8):
    """Round wall clock, back at z=0."""
    q = rx(90)
    m.lathe("timber_dark", [(0, 0), (r * 1.12, 0), (r * 1.14, 0.02), (r * 1.06, 0.04), (r, 0.036), (r, 0.028)], rot=q, seg=40, crease=50)
    m.cyl("enamel", r * 1.01, 0.003, (0, 0, 0.027), q, seg=40, color="#E4DDD2")
    for i in range(12):
        a = rz(-30 * i)
        m.box("plastic", (0.007 if i % 3 == 0 else 0.0035, r * 0.16, 0.001), a @ np.array([0, r * 0.84, 0.0305]), a, bevel=0, color=INK)
    for a, l, w in ((-30 * (hour + minute / 60), r * 0.5, 0.007), (-6 * minute, r * 0.76, 0.0045)):
        t = rz(a)
        m.box("plastic", (w, l, 0.0015), t @ np.array([0, l * 0.42, 0.0325]), t, bevel=0, color=INK)
    m.cyl("steel_clean", 0.006, 0.006, (0, 0, 0.03), q, seg=12, color="#C9A25A")


@put
def shelf_tin(m, color="#B8923A", label="BEANS", r=0.045, h=0.12):
    """Tinned food for shelves full of it: rolled rims, a paper band, printed name."""
    m.lathe("steel_satin", [(0, 0.003), (r - 0.002, 0.003), (r, 0), (r, h), (r - 0.003, h), (r - 0.004, h - 0.004), (0, h - 0.004)], seg=16, crease=30)
    m.lathe("enamel", [(r + 0.0008, h * 0.08), (r + 0.0008, h * 0.92)], seg=16, color=color)
    if not label:
        return
    s = min(0.022, 0.075 / len(label) / 0.5)
    m.box("paper", (len(label) * s * 0.52 + 0.012, s + 0.014, 0.003), (0, h * 0.5, r * 0.985), bevel=0, color="#E4DCC8", skip="-z-x+x-y+y")
    m.text("plastic", label, s, (0, h * 0.5 - s / 2, r * 0.985 + 0.0016), depth=0.0005, color=INK)


@put
def shelf_jar(m, label, fill="#C9A36A", glass=True, h=0.19, r=0.058, glaze="#A9794E"):
    """Storage jar for a full shelf: like props.jar, with fewer points."""
    if glass:
        m.lathe("plastic", [(0, 0.008), (r - 0.005, 0.008), (r - 0.005, h * 0.74), (0, h * 0.76)], seg=18, color=fill, crease=40)
        m.lathe("glass_clear", [(r - 0.004, 0), (r, 0.006), (r, h * 0.86), (r - 0.008, h)], seg=20, crease=50)
    else:
        m.lathe("enamel", [(r - 0.004, 0), (r, 0.008), (r, h * 0.84), (r - 0.008, h)], seg=20, color=glaze, crease=50)
    m.lathe("plastic", [(r - 0.008, h - 0.002), (r + 0.002, h + 0.002), (r + 0.002, h + 0.018), (0.012, h + 0.022), (0.012, h + 0.036), (0, h + 0.038)], seg=16, color="#B58A5C", crease=50)
    w = 0.95
    m.sheet("paper", lambda u, v: ((r + 0.0012) * math.sin((u - 0.5) * 2 * w), h * (0.30 + 0.36 * v), (r + 0.0012) * math.cos((u - 0.5) * 2 * w)), 8, 1, color="#E9E0C9", both=False)
    s = min(0.024, 0.085 / max(len(label), 1) / 0.5)
    m.text("plastic", label, s, (0, h * 0.48 - s / 2, r + 0.0016), depth=0.0006, color=INK)


@put
def shelf_book(m, w, h, d, color, title=""):
    """An upright book for a full shelf, spine to +Z."""
    m.box("plastic", (w, h, d), (0, h / 2, 0), bevel=0, color=color)
    m.box("paper", (w - 0.005, 0.002, d - 0.006), (0, h + 0.0005, -0.003), bevel=0, color="#D9CDB2")
    for k in (0.12, 0.88):
        m.box("plastic", (w, 0.003, 0.0006), (0, h * k, d / 2), bevel=0, color="#C8A860", skip="-z")
    if title:
        s = min(w * 0.42, h * 0.62 / len(title) / 0.5)
        m.text("plastic", title, s, (-s / 2, h * 0.5, d / 2), rz(-90), 0.0006, color="#D8C79A")


@put
def shovel(m):
    """Round-nosed shovel lying flat along X, blade to +X."""
    m.beam("timber_pale", (-0.42, 0.045, 0), (0.42, 0.03, 0), 0.032, bevel=0.008)
    for q in (-1, 1):
        m.beam("steel_satin", (-0.42, 0.045, 0), (-0.53, 0.045, q * 0.055), 0.014, 0.022, bevel=0.003)
    m.rod("timber_pale", (-0.53, 0.045, -0.062), (-0.53, 0.045, 0.062), 0.015, seg=12, caps=True)
    m.rod("steel_satin", (0.3, 0.033, 0), (0.5, 0.027, 0), 0.021, seg=14, caps=True)

    def blade(u, v):
        w = 0.115 * (1 if u < 0.62 else math.sqrt(max(1 - ((u - 0.62) / 0.38) ** 2, 0.0)))
        c = 2 * v - 1
        return (0.46 + 0.3 * u, 0.012 + 0.03 * c * c * (1 - 0.6 * u) + 0.014 * (1 - u), c * w)
    m.sheet("steel_satin", blade, 14, 8, color=0.8)


@put
def lantern(m, color="#8E2F22"):
    """Storm lantern: a tank, a glass chimney with a flame, two side tubes, a cowl and a wire handle."""
    m.lathe("enamel", [(0, 0), (0.062, 0), (0.066, 0.006), (0.066, 0.035), (0.05, 0.046), (0.026, 0.05), (0.026, 0.066), (0, 0.066)], seg=28, color=color, crease=45)
    m.lathe("steel_clean", [(0.02, 0.064), (0.028, 0.068), (0.012, 0.082), (0, 0.082)], seg=16, color="#C9A25A")
    m.lathe("glass_clear", [(0.028, 0.07), (0.046, 0.10), (0.047, 0.13), (0.032, 0.17)], seg=24, crease=80)
    m.lathe("window_warm", [(0, 0.083), (0.009, 0.09), (0.011, 0.10), (0.005, 0.118), (0, 0.13)], seg=12, crease=80)
    m.lathe("enamel", [(0.034, 0.168), (0.044, 0.174), (0.04, 0.19), (0.026, 0.2), (0.026, 0.214), (0.036, 0.22), (0.02, 0.232), (0, 0.234)], seg=24, color=color, crease=50)
    for q in (-1, 1):
        tubes(m, "enamel", [(q * 0.058, 0.03, 0), (q * 0.076, 0.06, 0), (q * 0.076, 0.17, 0), (q * 0.06, 0.2, 0), (q * 0.024, 0.206, 0)], 0.0065, 8, color=color)
    a = np.linspace(0.0, math.pi, 13)
    m.tube("steel_clean", np.column_stack([0.076 * np.cos(a), 0.17 + 0.125 * np.sin(a), 0 * a]), 0.002, 5)


@put
def reading_shelf(m, seed=0):
    """A plank on two brackets, 1.1 m, with what one family keeps: books, a lantern, a jug, a pretty stone."""
    g = np.random.default_rng(seed)
    m.box("timber", (1.1, 0.028, 0.2), (0, 0, 0.1), bevel=0.005, color=0.9)
    for x in (-0.42, 0.42):
        m.box("steel_dark", (0.022, 0.2, 0.008), (x, -0.11, 0.004), bevel=0)
        m.beam("steel_dark", (x, -0.19, 0.008), (x, -0.018, 0.165), 0.018, 0.008, bevel=0)
    x = -0.5
    for i in range(7):
        w, h = 0.022 + 0.022 * g.random(), 0.15 + 0.07 * g.random()
        m.box("cloth", (w, h, 0.13), (x + w / 2, 0.014 + h / 2, 0.09), bevel=0.003, color=("#8A3A2C", "#4B6076", "#C9B295", "#4F7566", "#B5602F", "#5B3A4E")[g.integers(6)])
        m.box("paper", (w - 0.006, 0.022, 0.118), (x + w / 2, 0.005 + h, 0.09), bevel=0)
        x += w + 0.002
    lantern(m, (0.02, 0.014, 0.1), 40 * seed, ("#8E2F22", "#4B6076", "#B8923A")[seed % 3])
    jug(m, (0.24, 0.014, 0.1), 70 * seed, ("#C9C2B4", "#4F7566", "#A65E3C")[seed % 3], 0.16)
    stone(m, (0.44, 0.045, 0.1), 50 * seed, (0.1, 0.07, 0.08), seed, (0.62, 0.36, 0.14))


@put
def notice_board(m, sheets, kind="burrow", cols=5, w=1.66, h=1.24):
    """House notice board: soft board in a timber frame, hung with printed sheets of 240 x 300 mm. Centred, back at z=0."""
    m.box("timber_dark", (w, h, 0.02), (0, 0, 0.01), bevel=0)
    m.box("cloth", (w - 0.1, h - 0.1, 0.012), (0, 0, 0.024), bevel=0, color="#8A6A4C")
    for q in (-1, 1):
        m.box("timber", (w, 0.055, 0.028), (0, q * (h / 2 - 0.0275), 0.034), bevel=0.005)
        m.box("timber", (0.055, h - 0.11, 0.028), (q * (w / 2 - 0.0275), 0, 0.034), bevel=0.005)
    rows = math.ceil(len(sheets) / cols)
    k = 0
    for r in range(rows):
        n = len(sheets) // rows + (1 if r < len(sheets) % rows else 0)
        for i in range(n):
            x = (i - (n - 1) / 2) * (w - 0.14) / cols + 0.012 * math.sin(7.0 * k)
            y = (rows / 2 - r - 0.5) * (h - 0.13) / rows + 0.012 * math.sin(3.0 + 5.0 * k)
            m.printed(kind, sheets[k], at=(x, y, 0.0302), rot=rz(1.8 * math.sin(4.0 * k + 1)), hold=("one", "two", "four", "tape")[(k * 3 + r) % 4], pins=k)
            k += 1


SAYINGS = ("SOUP AT SIX", "MIND YOUR HEAD", "DIG WELL", "WIPE YOUR BOOTS", "ROOM FOR ONE MORE", "KNOCK, THEN SHOUT")


@put
def sampler(m, seed=0, w=0.74, h=0.56):
    """Somebody's stitching in a timber frame: a border of diamonds, two pots of flowers and a saying. Centred, back at z=0."""
    ink = ("#8A3A2C", "#3F5E70", "#4F7566", "#5B3A4E")[seed % 4]
    m.box("cloth", (w - 0.03, h - 0.03, 0.008), (0, 0, 0.0065), bevel=0, color="#D8CDB4")
    for s in (-1, 1):
        m.box("timber", (w, 0.032, 0.026), (0, s * (h / 2 - 0.016), 0.014), bevel=0.004, color=0.8)
        m.box("timber", (0.032, h - 0.064, 0.026), (s * (w / 2 - 0.016), 0, 0.014), bevel=0.004, color=0.8)
    z, tint = 0.0118, ("#B5602F", ink)
    gem = lambda x, y, r, c: m.box("cloth", (r, r, 0.001), (x, y, z), rz(45), bevel=0, color=c)
    n = 13
    for i in range(n):
        x = (i - (n - 1) / 2) * (w - 0.13) / (n - 1)
        for s in (-1, 1):
            gem(x, s * (h / 2 - 0.066), 0.024, tint[i % 2])
    for s in (-1, 1):
        x = s * w * 0.24
        m.box("cloth", (0.07, 0.045, 0.001), (x, -0.13, z), bevel=0, color=ink)
        for k, a in enumerate((-32, 0, 32)):
            q = rz(-a)
            m.box("cloth", (0.006, 0.12, 0.001), np.array([x, -0.11, z]) + q @ np.array([0, 0.06, 0]), q, bevel=0, color="#5E7A3A")
            gem(*(np.array([x, -0.11]) + (q @ np.array([0, 0.13, 0]))[:2]), 0.032, ("#B5602F", "#B8923A", "#8A3A2C")[(k + seed) % 3])
    says = SAYINGS[seed % len(SAYINGS)]
    m.text("cloth", says, min(0.062, 0.94 * w / len(says)), (0, 0.10, z), depth=0.0012, color=ink)
    for k in range(5):
        gem(0.05 * (k - 2), -0.1, 0.018, tint[k % 2])


@put
def stool_table(m, r=0.32, h=0.5):
    """Low round table on three splayed legs."""
    m.lathe("timber", [(0, h - 0.035), (r - 0.012, h - 0.035), (r, h - 0.025), (r, h - 0.008), (r - 0.01, h), (0, h)], seg=40, crease=50)
    for i in range(3):
        d = ry(120 * i + 30) @ np.array([1.0, 0, 0])
        m.beam("timber_dark", d * r * 0.55 + [0, h - 0.03, 0], d * r * 0.95, 0.036, bevel=0.006)
        m.beam("timber_dark", d * r * 0.8 + [0, h * 0.38, 0], [0, h * 0.38, 0], 0.024, bevel=0.003)


@put
def cot(m, cols=("#4F7566", "#C9C0AF", "#8A6A4C", "#2F5A5C"), l=2.0, w=0.88):
    """Folding camp bed along X, pillow at -X: tube frame on three hoops, a thin mattress and a quilt over the side."""
    for q in (-1, 1):
        m.rod("steel_satin", (-l / 2, 0.36, q * w / 2), (l / 2, 0.36, q * w / 2), 0.017, seg=14, caps=True)
    for x in (-l / 2 + 0.16, 0, l / 2 - 0.16):
        tubes(m, "steel_satin", [(x, 0.36, -w / 2), (x, 0.06, -w / 2 + 0.02), (x, 0.016, -w / 2 + 0.09), (x, 0.016, w / 2 - 0.09), (x, 0.06, w / 2 - 0.02), (x, 0.36, w / 2)], 0.015, 12)
        for q in (-1, 1):
            m.rod("rubber", (x - 0.02, 0.016, q * (w / 2 - 0.14)), (x + 0.02, 0.016, q * (w / 2 - 0.14)), 0.0165, seg=12, caps=True)
    m.box("cloth", (l - 0.06, 0.012, w - 0.02), (0, 0.362, 0), bevel=0, color="#5B5F4E")
    mattress(m, (0, 0.366, 0), 0, l - 0.08, w - 0.08, 0.08, "#A89A80")
    pp.pillow(m, (-l / 2 + 0.24, 0.44, 0), 90, (0.56, 0.13, 0.34), "linen", 1.0, 6, 0.3)
    quilt(m, l * 0.66, w + 0.1, (l * 0.14, 0.456, 0.06), cols=cols, seed=4, drape=over_edge(w / 2 - 0.09, 0.035, 0.12))


@put
def island_plan(m, w=0.5, d=0.36):
    """A hand-drawn plan of the tunnels on a sheet of paper, flat: rooms as boxes, passages as lines."""
    m.sheet("paper", lambda u, v: ((u - 0.5) * w, 0.0015 + 0.012 * max(0, (u - 0.9) * 10) ** 2 + 0.008 * max(0, (0.08 - u) * 12) ** 2, (v - 0.5) * d), 16, 2, color="#DCCFAF", both=True)
    y = 0.0035
    line = lambda a, e, t=0.0022, c="#3A3A40": m.beam("plastic", (a[0], y, a[1]), (e[0], y, e[1]), t, 0.0004, color=c)
    room = lambda x, z, a, e: [line((x - a, z - e), (x + a, z - e)), line((x + a, z - e), (x + a, z + e)), line((x + a, z + e), (x - a, z + e)), line((x - a, z + e), (x - a, z - e))]
    for x, z, a, e in ((-0.12, -0.06, 0.02, 0.02), (-0.12, 0.06, 0.02, 0.02), (0.12, -0.06, 0.02, 0.02), (0.12, 0.06, 0.02, 0.02), (0, 0, 0.045, 0.1), (-0.19, 0.06, 0.018, 0.018), (-0.19, -0.06, 0.022, 0.022)):
        room(x, z, a, e)
    for a, e in (((-0.1, -0.06), (-0.045, -0.06)), ((-0.1, 0.06), (-0.045, 0.06)), ((0.045, -0.06), (0.1, -0.06)), ((0.045, 0.06), (0.1, 0.06)), ((-0.12, -0.04), (-0.12, 0.04)), ((-0.12, 0.08), (-0.12, 0.14)), ((-0.172, 0.06), (-0.14, 0.06)), ((-0.168, -0.06), (-0.14, -0.06)), ((0, -0.1), (0, -0.14)), ((-0.12, -0.08), (-0.12, -0.14))):
        line(a, e)
    for a, e in (((-0.2, 0.05), (-0.18, 0.07)), ((-0.18, 0.05), (-0.2, 0.07))):  # a cross where somebody sleeps
        line(a, e, 0.0035, "#9A3B2C")


# ---------------------------------------------------------------- old pump-work
@put
def flange(m, r=0.11, bolts=8, mat="sign_green", t=0.03, out=0.055):
    """Bolted pipe flange, axis along +Y, centred on the joint."""
    R = r + out
    for s in (-1, 1):
        m.cyl(mat, R, t, (0, 0.002 if s > 0 else -t - 0.002, 0), seg=28, bevel=0.004)
    m.cyl("rubber", R - 0.008, 0.004, (0, -0.002, 0), seg=28)
    for i in range(bolts):
        a = 2 * math.pi * i / bolts
        p = np.array([(r + out * 0.55) * math.cos(a), 0, (r + out * 0.55) * math.sin(a)])
        m.rod("steel_satin", p - [0, t + 0.018, 0], p + [0, t + 0.024, 0], 0.007, seg=8, caps=True)
        for s in (-1, 1):
            m.cyl("steel_satin", 0.013, 0.012, p + [0, t + 0.002 if s > 0 else -t - 0.014, 0], seg=6)


@put
def handwheel(m, r=0.12, color="#9A3B2C"):
    """Valve wheel lying flat on its spindle, which runs down from the origin along -Y."""
    a = np.linspace(0, 2 * math.pi, 33)
    m.tube("enamel", np.column_stack([r * np.cos(a), 0 * a, r * np.sin(a)]), r * 0.095, 9, color=color, caps=False)
    for i in range(5):
        t = 2 * math.pi * i / 5
        d = np.array([math.cos(t), 0, math.sin(t)])
        m.tube("enamel", [d * r * 0.12 - [0, 0.006, 0], d * r * 0.5 - [0, 0.016, 0], d * r * 0.98], r * 0.07, 7, color=color, caps=False)
    m.cyl("enamel", r * 0.2, 0.034, (0, -0.02, 0), seg=16, bevel=0.004, color=color)
    m.cyl("steel_clean", 0.011, 0.014, (0, 0.013, 0), seg=6)
    m.rod("steel_clean", (0, -0.12, 0), (0, 0.013, 0), 0.009, seg=12)


@put
def gauge(m, r=0.06, value=0.6, red=0.8):
    """Round pressure gauge, facing +Z, its stem below."""
    q = rx(90)
    m.lathe("steel_clean", [(0, -0.022), (r * 0.9, -0.022), (r, -0.014), (r, 0.012), (r * 1.06, 0.014), (r * 1.06, 0.022), (r * 0.94, 0.022), (r * 0.92, 0.012)], rot=q, seg=30, color="#C9A25A", crease=50)
    m.cyl("enamel", r * 0.93, 0.002, (0, 0, 0.011), q, seg=30, color="#E4DDD2")
    for i in range(11):
        a = rz(135 - 27 * i)
        m.box("plastic", (0.0026 if i % 5 else 0.004, r * (0.14 if i % 5 else 0.2), 0.0006), a @ np.array([0, r * 0.78, 0.0133]), a, bevel=0, color="#9A3B2C" if i / 10 >= red else INK)
    a = rz(135 - 270 * value)
    m.box("plastic", (0.004, r * 0.85, 0.001), a @ np.array([0, r * 0.25, 0.015]), a, bevel=0, color=INK)
    m.cyl("steel_clean", r * 0.1, 0.004, (0, 0, 0.014), q, seg=12)
    m.box("steel_clean", (0.022, 0.03, 0.022), (0, -r - 0.012, -0.004), bevel=0.003, color="#C9A25A")
    m.rod("steel_clean", (0, -r - 0.07, -0.004), (0, -r - 0.02, -0.004), 0.0075, seg=10, color="#C9A25A")


@put
def stone(m, size, seed=0, color=(0.42, 0.39, 0.40), mat="concrete", n=9):
    """A broken lump of rock, size (x, y, z), centred: flat split faces and uneven edges, not a box."""
    g = np.random.default_rng(seed)
    d = g.normal(size=(n + 6, 3))
    d = np.vstack([d / np.linalg.norm(d, axis=1, keepdims=True), np.eye(3), -np.eye(3)])
    r = np.concatenate([g.uniform(0.72, 1.0, n + 6), g.uniform(0.85, 1.05, 6)])
    # points of a ball pushed in to the nearest cutting plane
    k = 9 if max(size) > 0.6 else 7 if max(size) > 0.27 else 5  # small ones need fewer faces
    a, b = np.linspace(-math.pi / 2, math.pi / 2, k), np.linspace(0, 2 * math.pi, 2 * k - 1)
    p = np.stack([np.cos(a)[:, None] * np.cos(b), np.repeat(np.sin(a)[:, None], len(b), 1), np.cos(a)[:, None] * np.sin(b)], 2)
    t = p.reshape(-1, 3) @ d.T
    s = np.min(np.where(t > 0.05, r / np.maximum(t, 0.05), 9), axis=1).clip(0, 1.35)
    q = (p.reshape(-1, 3) * s[:, None]).reshape(p.shape) * np.asarray(size, float) / 2
    P, N, C, T = [], [], [], []
    base = np.asarray(color, float) if not isinstance(color, str) else _rgb(color)
    for i in range(k - 1):
        for j in range(len(b) - 1):
            for tri in ((q[i, j], q[i + 1, j], q[i + 1, j + 1]), (q[i, j], q[i + 1, j + 1], q[i, j + 1])):
                e = np.cross(tri[1] - tri[0], tri[2] - tri[0])
                l = np.linalg.norm(e)
                if l < 1e-9:
                    continue
                e = e / l * (1 if e @ (tri[0] + tri[1] + tri[2]) > 0 else -1)
                T.append((len(P), len(P) + 1, len(P) + 2))
                P += list(tri)
                N += [e] * 3
                C += [base * (0.82 + 0.3 * abs(e[1]) + 0.08 * math.sin(40 * e[0] + 23 * e[2]))] * 3
    P, N = np.array(P), np.array(N)
    ax = np.abs(N).argmax(1)
    uv = np.where(ax[:, None] == 0, P[:, [2, 1]], np.where(ax[:, None] == 1, P[:, [0, 2]], P[:, [0, 1]]))
    m.add(mat, P, N, uv * 1.6, T, np.clip(C, 0, 1))


@put
def crystal(m, r=0.03, l=0.16, color="#C27A1E", seed=0):
    """Amber crystal: a six-sided prism with an off-centre point, growing along +Y from the origin."""
    g = np.random.default_rng(seed)
    a = np.radians(np.arange(7) * 60 + 60 * g.random())
    k = np.append(g.uniform(0.75, 1.1, 6), 0)
    k[-1] = k[0]
    lo = np.column_stack([r * k * np.cos(a), 0 * a - 0.09, r * k * np.sin(a)])      # its open foot well down in the rock
    top = np.append(g.uniform(0.62, 0.8, 6), 0)
    top[-1] = top[0]
    hi = lo * [0.86, 0, 0.86] + np.column_stack([0 * a, l * top, 0 * a])
    tip = np.array([r * 0.25 * g.normal(), l, r * 0.25 * g.normal()])
    c = _rgb(color)
    for i in range(6):
        for f, s in (((lo[i], lo[i + 1], hi[i + 1], hi[i]), 0.75 + 0.35 * g.random()), ((hi[i], hi[i + 1], tip), 1.1 + 0.4 * g.random())):
            f = np.array(f)
            n = np.cross(f[1] - f[0], f[2] - f[0])
            n /= np.linalg.norm(n)
            n = n if n @ (f.mean(0) - [0, f.mean(0)[1], 0]) >= 0 else -n
            m.add("enamel", f, np.tile(n, (len(f), 1)), f[:, :2], [(0, 1, 2), (0, 2, 3)][:len(f) - 2], np.clip(c * s, 0, 1))


@put
def tyre(m, R=0.55, W=0.4, rim=1, lugs=18):
    """Ground hauler's tyre, axle along +Y: round shoulders, a tread of staggered chevrons, and a bolted rim.
    rim: 2 both sides, 1 or -1 only the +Y or -Y side, 0 a bare tyre."""
    r0, w = R * 0.56, W / 2
    m.lathe("rubber", [(r0, -w * 0.78), (R * 0.72, -w * 1.0), (R * 0.88, -w * 0.96), (R * 0.957, -w * 0.72), (R * 0.957, w * 0.72), (R * 0.88, w * 0.96), (R * 0.72, w * 1.0), (r0, w * 0.78)], seg=28, crease=50)
    for s in (-1, 1) if not THRIFT["tol"] else ((rim,) if abs(rim) == 1 else (-1, 1)):  # a raised ring on the wall
        q = [(R * 0.70, s * w * 1.0), (R * 0.715, s * w * 1.05), (R * 0.73, s * w * 1.005)]
        m.lathe("rubber", q if s > 0 else q[::-1], seg=28, crease=80)
    for i in range(lugs):
        for s in (-1, 1):
            a = ry(360 / lugs * (i + (0.25 if s > 0 else -0.25)))
            c = a @ np.array([R * 0.975, s * w * 0.42, 0])
            q = a @ rx(s * 24)
            m.box("rubber", (0.055, w * 0.84, R * 0.12), c, q, bevel=0, skip="-x")
            m.box("rubber", (0.07, w * 0.26, R * 0.12), a @ np.array([R * 0.93, s * w * 0.86, -s * 0.0 + math.tan(math.radians(24)) * w * 0.42]), a @ rz(s * 28), bevel=0, skip="-x")
    if rim:
        for s in ((-1, 1) if rim == 2 else (rim,)):
            p = [(0, s * w * 0.42), (r0 * 0.32, s * w * 0.42), (r0 * 0.42, s * w * 0.30), (r0 * 0.78, s * w * 0.30), (r0 * 0.9, s * w * 0.62), (r0 * 0.93, s * w * 0.84), (r0 * 1.04, s * w * 0.9), (r0 * 1.0, s * w * 0.72)]
            m.lathe("steel_satin", p if s < 0 else p[::-1], seg=24, color="#D9D3C6", crease=40)
            m.cyl("steel_satin", r0 * 0.2, w * 0.2, (0, w * 0.4 if s > 0 else -w * 0.6, 0), seg=20, bevel=0.006)
            for i in range(8):
                a = math.pi / 4 * i
                m.lathe("steel_satin", [(0.014, 0), (0.014, 0.02), (0, 0.02)] if s > 0 else [(0, -0.02), (0.014, -0.02), (0.014, 0)], (r0 * 0.56 * math.cos(a), s * w * 0.29, r0 * 0.56 * math.sin(a)), seg=6)
        if rim != 2:  # seen from the axle side: the inside of the rim and a brake drum
            s = -rim
            p = [(0, s * w * 0.42), (r0 * 0.53, s * w * 0.42), (r0 * 0.53, -s * w * 0.18), (r0 * 0.9, -s * w * 0.18), (r0 * 0.93, s * w * 0.8), (r0 * 1.03, s * w * 0.9), (r0, s * w * 0.72)]
            m.lathe("steel_dark", p if s < 0 else p[::-1], seg=22, crease=40)
    else:
        m.lathe("rubber", [(r0, w * 0.72), (r0 - 0.004, 0), (r0, -w * 0.72)], seg=28, color=0.6)


@put
def hard_hat(m, color="#B8923A", lamp=True):
    """Miner's hat: shell with three ridges, a brim all round that is longer in front (+Z), a lamp and its cable."""
    s = Mesh()
    s.sphere("enamel", 0.125, seg=24, rings=7, squash=0.98, color=color, half=True)
    m.merge(s, (0, 0.018, -0.005), scale=(0.88, 1, 1.05))
    a = np.linspace(0, 2 * math.pi, 37)[:-1]
    out = np.column_stack([0.128 * np.cos(a), 0.15 * np.sin(a) + 0.018 * np.maximum(np.sin(a), 0) - 0.005])
    m.prism("enamel", out, 0.006, (0, 0.012, 0), color=color)
    m.prism("cloth", out * 0.86, 0.004, (0, 0.009, 0), color="#2A2622")
    for x in (-0.035, 0, 0.035):
        t = np.linspace(0.35, math.pi - 0.35, 9)
        k = math.sqrt(1 - (x / 0.11) ** 2)
        m.tube("enamel", np.column_stack([0 * t + x, 0.018 + 0.1225 * k * np.sin(t), -0.005 + 0.1315 * k * np.cos(t)]), 0.006, 5, color=color)
    if lamp:
        m.box("plastic", (0.045, 0.04, 0.02), (0, 0.062, 0.118), rx(-12), bevel=0.004, color=INK)
        q = rx(80)
        m.lathe("steel_clean", [(0, 0), (0.022, 0), (0.028, 0.012), (0.028, 0.03), (0.024, 0.03), (0.022, 0.024)], (0, 0.064, 0.126), q, seg=20)
        m.cyl("window_warm", 0.023, 0.002, (0, 0.0685, 0.15), q, seg=20, color=0.45)
        tubes(m, "rubber", [(0.02, 0.065, 0.118), (0.075, 0.06, 0.085), (0.107, 0.045, 0.0), (0.08, 0.04, -0.09), (0.02, 0.035, -0.135)], 0.003, 5)


@put
def crate_bin(m, w=0.5, h=0.28, d=0.36, fill=None, seed=0, color=1.0):
    """Slatted timber crate with rope handles. `fill` draws something in it."""
    for s in (-1, 1):
        for y in (0.055, h / 2 + 0.005, h - 0.045):
            m.box("timber_pale", (w, h * 0.27, 0.012), (0, y, s * (d / 2 - 0.006)), bevel=0.002, color=color)
            m.box("timber_pale", (0.012, h * 0.27, d - 0.026), (s * (w / 2 - 0.006), y, 0), bevel=0.002, color=color)
        for x in (-1, 1):
            m.box("timber", (0.03, h - 0.01, 0.03), (x * (w / 2 - 0.028), h / 2, s * (d / 2 - 0.028)), bevel=0.002)
        tubes(m, "cloth", [(s * (w / 2 - 0.002), h * 0.7, -0.05), (s * (w / 2 + 0.022), h * 0.62, -0.02), (s * (w / 2 + 0.022), h * 0.62, 0.02), (s * (w / 2 - 0.002), h * 0.7, 0.05)], 0.006, 6, color="#B9A070")
    m.box("timber_pale", (w - 0.02, 0.012, d - 0.02), (0, 0.012, 0), bevel=0, color=0.7)
    if fill:
        fill(m)


# ---------------------------------------------------------------- timber
def grain(m):
    """Lay the wood texture along every piece of timber, with one board of it across anything narrower than a board.
    The texture has ten boards in 1.5 m, so without this the joints between them cross every leg and rail."""
    B, k = 0.15, 0
    for mat, ps in m.parts.items():
        if not mat.startswith("timber"):
            continue
        for at, (p, n, uv, c, i) in enumerate(ps):
            if len(p) <= 4:  # floor boards have their own
                continue
            k += 1
            axes = []
            for v in n[:: max(1, len(n) // 24)]:
                if all(abs(v @ a) < 0.02 for a in axes):
                    axes.append(v)
            if len(p) > 24 or len(axes) < 3 or any(max(abs(n @ a)) < 0.99 for a in axes):
                w, v = np.linalg.eigh(np.cov((p - p.mean(0)).T))
                axes = list(v.T)
            axes = np.array(axes[:3])
            q = p @ axes.T
            size = q.max(0) - q.min(0)
            o = np.argsort(-size)
            s = q - q.min(0)
            row = B * ((k * 7) % 10) + 0.008
            f = lambda a: row + s[:, a] * min(1.0, 0.134 / max(size[a], 1e-6)) if size[a] < 0.2 else s[:, a]
            side = np.abs(n @ axes[o[2]]) >= np.abs(n @ axes[o[1]])  # the broad faces
            u = s[:, o[0]] + 0.37 * (k % 11)
            end = np.abs(n @ axes[o[0]]) > 0.9
            ps[at] = (p, n, np.column_stack([np.where(end, 0.1 * s[:, o[1]], u), np.where(end, f(o[2]), np.where(side, f(o[1]), f(o[2])))]), c, i)
    return m


# ---------------------------------------------------------------- big things out of doors and in the works
def ladder(m, a, b, out, w=0.42, every=0.28, mat="yellow"):
    """Fixed ladder from `a` up to `b` (its middle line), standing off a wall that lies towards -`out`."""
    a, b, out = np.asarray(a, float), np.asarray(b, float), np.asarray(out, float)
    L = np.linalg.norm(b - a)
    t = (b - a) / L
    s = np.cross(t, out)
    for e in (-1, 1):
        m.rod(mat, a + s * e * w / 2, b + s * e * w / 2, 0.022, seg=14, caps=True)
        for k in np.linspace(0.3, L - 0.2, max(2, round(L / 1.8))):
            m.rod(mat, a + t * k + s * e * w / 2, a + t * k + s * e * w / 2 - out * 0.22, 0.016, seg=10, caps=True)
    for i in range(1, int(L / every) + 1):
        c = a + t * (i * every - 0.04)
        m.rod(mat, c - s * w / 2, c + s * w / 2, 0.014, seg=10)


def pipe_line(m, pts, r, mat="sign_green", bend=None, every=3.0, ends=True, seg=20):
    """Pipe through corner points with round elbows, a flange pair every few metres and a wall flange at each end."""
    p = [np.asarray(q, float) for q in pts]
    bend = bend or 2.2 * r
    path, joints = [p[0]], []
    for i in range(1, len(p) - 1):
        u, v = p[i - 1] - p[i], p[i + 1] - p[i]
        lu, lv = np.linalg.norm(u), np.linalg.norm(v)
        k = min(bend, lu * 0.45, lv * 0.45)
        a, c = p[i] + u / lu * k, p[i] + v / lv * k
        joints += [(a, u / lu), (c, v / lv)]
        path += [a * (1 - s) ** 2 + 2 * p[i] * s * (1 - s) + c * s ** 2 for s in np.linspace(0, 1, 9)]
    path.append(p[-1])
    m.tube(mat, path, r, seg)
    for a, b in zip(p[:-1], p[1:]):
        d = b - a
        L = np.linalg.norm(d)
        for k in range(1, int(L / every)):
            joints.append((a + d * k * every / L, d / L))
    for c, d in joints:
        flange(m, c, 0, r, 8 if r > 0.08 else 4, mat, min(0.03, r * 0.2), max(0.02, r * 0.35), tilt=align_y(d))
    if ends:
        for c, d in ((p[0], p[1] - p[0]), (p[-1], p[-2] - p[-1])):
            m.cyl("steel_dark", r + 0.09, 0.03, c, align_y(d), seg=28, bevel=0.006)


def water_tank(m, at, r=2.6, h=5.0, yaw=0.0, title="WATER"):
    """Upright tank on a concrete ring: bolted hoops, a domed lid with a hatch, ladder, sight glass and outlet valve.
    The outlet and ladder face +Z before `yaw`. Returns the outlet's end."""
    q = Mesh()
    q.cyl("concrete", r + 0.3, 0.24, (0, 0, 0), seg=64, bevel=0.04)
    q.lathe("white_panel", [(r, 0.24), (r, h), (r - 0.05, h + 0.06), (r * 0.7, h + 0.34), (r * 0.3, h + 0.48), (0, h + 0.5)], seg=64, crease=28)
    for k, y in enumerate((0.34, 0.24 + (h - 0.24) / 3, 0.24 + 2 * (h - 0.24) / 3, h - 0.06)):
        q.lathe("orange_panel", [(r, y - 0.08), (r + 0.06, y - 0.075), (r + 0.06, y + 0.075), (r, y + 0.08)], seg=64, crease=30)
        for i in range(24):
            a = 2 * math.pi * (i + 0.5) / 24
            q.rod("steel_satin", ((r + 0.055) * math.cos(a), y, (r + 0.055) * math.sin(a)), ((r + 0.082) * math.cos(a), y, (r + 0.082) * math.sin(a)), 0.022, seg=6, caps=True)
    q.cyl("steel_dark", 0.36, 0.14, (0, h + 0.42, 0), seg=32, bevel=0.02)
    q.beam("steel_satin", (-0.3, h + 0.58, 0), (0.3, h + 0.58, 0), 0.05, bevel=0.01)
    x = 0.95
    z = math.sqrt(r * r - x * x)
    ladder(q, (x, 0.3, z + 0.22), (x, h + 0.75, z + 0.22), (0, 0, 1))
    q.collide((0.5, h, 0.3), (x, h / 2 + 0.1, z + 0.15))
    # sight glass with a float mark, between two cocks
    x, z = -0.8, math.sqrt(r * r - 0.64) + 0.1
    q.rod("glass_clear", (x, 0.8, z), (x, 2.5, z), 0.022, seg=16)
    q.rod("teal", (x, 0.8, z), (x, 1.95, z), 0.012, seg=12, caps=True)
    for y in (0.78, 2.52):
        q.rod("steel_satin", (x, y, z - 0.2), (x, y, z + 0.04), 0.03, seg=16, caps=True)
        q.rod("steel_satin", (x, y - 0.04, z), (x, y + 0.04, z), 0.034, seg=16, caps=True)
        handwheel(q, (x, y, z + 0.09), 0, 0.045, tilt=rx(90))
    q.text("black", title, 0.46, (0, 3.0, r + 0.004), depth=0.05) if r > 9 else None
    # outlet
    out = np.array([0, 0.75, r + 0.75])
    q.rod("sign_green", (0, 0.75, r - 0.05), out, 0.11, seg=28, caps=True)
    for z in (r + 0.03, r + 0.6):
        flange(q, (0, 0.75, z), 0, 0.11, 8, "sign_green", tilt=rx(90))
    q.sphere("sign_green", 0.17, (0, 0.75, r + 0.32), seg=24, rings=14)
    q.rod("sign_green", (0, 0.75, r + 0.32), (0, 1.0, r + 0.32), 0.07, seg=20, caps=True)
    q.rod("steel_satin", (0, 1.0, r + 0.32), (0, 1.12, r + 0.32), 0.016, seg=12)
    handwheel(q, (0, 1.12, r + 0.32), 0, 0.17)
    q.collide((2 * r * 0.92, h, 2 * r * 0.92), (0, h / 2, 0)).collide((2 * r * 0.92, h, 2 * r * 0.92), (0, h / 2, 0), ry(45))
    q.collide((0.4, 1.2, 0.9), (0, 0.6, r + 0.35))
    m.merge(q, at, ry(yaw))
    return np.asarray(at, float) + ry(yaw) @ out


def heap(m, w, d, h, at=(0, 0, 0), yaw=0.0, color=(0.32, 0.24, 0.18), mat="clay", seed=0, n=22):
    """Loose heap on a floor: w by d and h high, with an uneven top that runs out at the edges."""
    from .burrow import fbm, skin
    u = np.linspace(-1, 1, n)
    x, z = np.meshgrid(u, u, indexing="ij")
    f = np.clip(1 - np.abs(x) ** 3, 0, 1) * np.clip(1 - np.abs(z) ** 3, 0, 1)
    p = np.stack([x * w / 2, x * 0, z * d / 2], 2)
    k = fbm(p * 1.6 + seed * 7.1, 4, seed)
    p[..., 1] = h * f * (0.78 + 0.5 * k) - 0.02
    p = p @ ry(yaw).T + np.asarray(at, float)
    c = 0.75 + 0.5 * fbm(p * 4.0, 3, seed + 3)
    skin(m, mat, p, np.asarray(at, float) + [0, 50, 0], c[..., None] * np.asarray(color, float), p[..., [0, 2]])


def bulk_bag(m, at, yaw=0.0, size=(1.5, 0.54, 0.8), color=(0.62, 0.54, 0.44), seed=0):
    """Big sewn sack lying on its side, filled hard, with a seam round it and stitched ends."""
    g = np.random.default_rng(seed)
    a, b, c = np.asarray(size, float) / 2
    r, at = ry(yaw), np.asarray(at, float)
    ph = 6.28 * g.random(4)

    def f(u, v):
        s, t = math.pi * (u - 0.5), 2 * math.pi * v
        pw = lambda x, e: math.copysign(abs(x) ** e, x)
        k = pw(math.cos(s), 0.36)
        w = 1 + 0.035 * math.sin(3 * t + ph[0]) * math.cos(s) + 0.03 * math.sin(5 * u * 6 + ph[1])
        p = np.array([a * pw(math.sin(s), 0.62), b * k * pw(math.sin(t), 0.6) * w, c * k * pw(math.cos(t), 0.6) * w])
        return r @ p + at
    m.sheet("cloth", f, *((10, 12) if THRIFT["tol"] else (14, 20)), color=color, both=False)
    seam = [f(0.5 + 0.47 * math.sin(q), 0.0 if math.cos(q) > 0 else 0.5) for q in np.linspace(-1.5, 1.5, 9)]
    m.tube("cloth", seam, 0.012, 5, color=np.asarray(color) * 0.7)


def compost_bay(m, at, yaw=0.0, w=5.2, d=4.6, seed=0, title=""):
    """Three board walls on posts round a heap, open to +Z before `yaw`, with a fork left standing in it."""
    q, g = Mesh(), np.random.default_rng(seed)
    for x, z in ((-w / 2, -d / 2), (0, -d / 2), (w / 2, -d / 2), (-w / 2, 0), (w / 2, 0), (-w / 2, d / 2), (w / 2, d / 2)):
        q.box("timber_dark", (0.18, 1.95, 0.18), (x, 0.9, z), bevel=0.015)
    for k in range(6):
        y = 0.16 + 0.27 * k
        c = 0.7 + 0.35 * g.random(3)
        q.box("timber", (w - 0.02, 0.25, 0.05), (0, y, -d / 2 + 0.115), rz(0.4 * g.normal()), bevel=0.006, color=c[0])
        for s in (-1, 1):
            q.box("timber", (0.05, 0.25, d + 0.1), (s * (w / 2 - 0.115), y, 0), bevel=0.006, color=c[(s + 3) // 2])
    if seed != 1:
        q.box("timber", (w - 0.24, 0.25, 0.05), (0, 0.125, d / 2 + 0.05), bevel=0.006, color=0.8)
    h = (1.35, 0.8, 1.6)[seed % 3]
    heap(q, w - 0.2, d - 0.1, h, (0, 0, -0.05), 0, seed=seed)
    for s, c, z in ((( w, 1.8, 0.2), (0, 0.9, -d / 2), 0), ((0.2, 1.8, d), (-w / 2, 0.9, 0), 0), ((0.2, 1.8, d), (w / 2, 0.9, 0), 0), ((w - 0.4, h * 0.8, d * 0.8), (0, h * 0.4, -0.1), 0)):
        q.collide(s, c)
    # the fork
    r = rz(-14) @ rx(12)
    o = np.array([-w * 0.24, h * 0.95, d * 0.14])
    f = lambda *p: o + r @ np.array(p, float)
    q.rod("timber_pale", f(0, 0.12, 0), f(0, 1.0, 0), 0.018, seg=14, caps=True)
    q.rod("timber_pale", f(-0.06, 1.0, 0), f(0.06, 1.0, 0), 0.016, seg=12, caps=True)
    q.rod("steel_dark", f(-0.1, 0.08, 0), f(0.1, 0.08, 0), 0.011, seg=10, caps=True)
    q.rod("steel_dark", f(0, 0.06, 0), f(0, 0.26, 0), 0.021, seg=12)
    for x in (-0.1, -0.033, 0.033, 0.1):
        q.rod("steel_satin", f(x, 0.08, 0), f(x, -0.22, 0), 0.006, seg=8)
    if title:
        q.box("timber_pale", (0.9, 0.24, 0.03), (0, 1.62, -d / 2 + 0.16), bevel=0.006)
        q.text("black", title, 0.12, (0, 1.57, -d / 2 + 0.177), depth=0.003)
    grain(q)
    m.merge(q, at, ry(yaw))


def chimney(m, at, h=3.0, r=0.72, mat="white_panel"):
    """Vent stack from a room below: flanged pipe, guy ring, louvred head with light inside, and a rain cap on straps."""
    q = Mesh()
    q.lathe(mat, [(r, -1.0), (r, h)], seg=40)
    q.lathe("steel_dark", [(r + 0.22, -0.6), (r + 0.2, 0.12), (r + 0.02, 0.2)], seg=40, crease=30)
    for y in (h * 0.36, h * 0.72):
        q.lathe("orange_panel", [(r, y - 0.09), (r + 0.07, y - 0.08), (r + 0.07, y + 0.08), (r, y + 0.09)], seg=40, crease=30)
        for i in range(12):
            a = math.pi / 6 * i
            q.rod("steel_satin", ((r + 0.06) * math.cos(a), y, (r + 0.06) * math.sin(a)), ((r + 0.095) * math.cos(a), y, (r + 0.095) * math.sin(a)), 0.02, seg=6, caps=True)
    q.lathe("pane_amber", [(r * 0.62, h - 0.1), (r * 0.62, h + 0.62)], seg=24)
    q.lathe("steel_dark", [(r, h), (r * 0.6, h)], seg=40)
    for k in range(5):
        y = h + 0.05 + 0.12 * k
        q.lathe("steel_dark", [(r + 0.02, y), (r + 0.024, y + 0.01), (r - 0.14, y + 0.1), (r - 0.144, y + 0.09), (r + 0.02, y)], seg=32, crease=30)
    for i in range(6):
        a = math.pi / 3 * i
        q.beam("steel_dark", (r * math.cos(a), h - 0.2, r * math.sin(a)), (r * math.cos(a), h + 0.74, r * math.sin(a)), 0.05, 0.03)
    q.lathe("steel_dark", [(r - 0.1, h + 0.70), (r + 0.36, h + 0.66), (r + 0.38, h + 0.70), (r * 0.6, h + 0.98), (0, h + 1.08)], seg=40, crease=30)
    q.collide((1.4, h + 1.4, 1.4), (0, h / 2 - 0.3, 0))
    m.merge(q, at)


def porthole(m, at, yaw=0.0, r=0.6, mat="orange_panel", seed=0):
    """Round window in a wall, face at `at` looking to +Z before `yaw`: a bolted frame, glazing bars, half-drawn curtains, a sill."""
    q, k = Mesh(), rx(90)
    q.lathe(mat, [(r + 0.17, -0.02), (r + 0.17, 0.05), (r + 0.14, 0.1), (r + 0.02, 0.12), (r - 0.02, 0.1), (r - 0.02, 0.0)], (0, 0, 0), k, seg=48, crease=40)
    for i in range(12):
        a = math.pi / 6 * (i + 0.5)
        q.rod("steel_satin", ((r + 0.09) * math.cos(a), (r + 0.09) * math.sin(a), 0.1), ((r + 0.09) * math.cos(a), (r + 0.09) * math.sin(a), 0.128), 0.018, seg=6, caps=True)
    q.lathe("window_warm", [(r - 0.015, 0.016), (0, 0.016)], (0, 0, 0), k, seg=40, color=0.62)
    g = np.random.default_rng(seed + 5)
    c = (0.7, 0.9, 1.1, 0.55)[seed % 4]
    for s in (-1, 1):  # curtains behind the panes, with the light coming through them
        w = r * (0.3 + 0.25 * g.random())
        n = 13
        u = np.linspace(0, 1, n)
        x = s * (r - 0.03 - w * u)
        y = np.sqrt(np.maximum((r - 0.025) ** 2 - x ** 2, 0.0))
        f = 0.024 + 0.006 * np.sin(u * 25)
        q.sheet("pane_amber", lambda a, b: (x[round(a * (n - 1))], y[round(a * (n - 1))] * (2 * b - 1), f[round(a * (n - 1))]), n - 1, 1, color=c, both=True)
    q.box("timber_pale", (2 * r - 0.03, 0.045, 0.05), (0, 0, 0.06), bevel=0.008)
    q.box("timber_pale", (0.045, 2 * r - 0.03, 0.046), (0, 0, 0.06), bevel=0.008)
    q.box("timber_pale", (r * 1.5, 0.05, 0.2), (0, -r - 0.17, 0.08), bevel=0.01)
    grain(q)
    m.merge(q, at, ry(yaw))


def chain(m, a, b, link=0.05, r=0.005, mat="steel_satin"):
    """Round-link chain hanging straight from a to b."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    L = np.linalg.norm(b - a)
    q, n = align_y(b - a), max(1, round(L / (link * 0.72)))
    t = np.linspace(0, 2 * math.pi, 9)
    for i in range(n):
        c, k = a + (b - a) * (i + 0.5) / n, q @ ry(90 * (i % 2))
        m.tube(mat, [c + k @ np.array([link * 0.3 * math.cos(u), link * 0.5 * math.sin(u), 0]) for u in t], r, 5, caps=False)


def hook(m, at, yaw=0.0, s=1.0):
    """Crane hook block: two cheeks, a sheave, and a hook under it. `at` is the top; the bowl of the hook is 0.5 m lower."""
    q = Mesh()
    for z in (-0.06, 0.06):
        q.prism("yellow", [(-0.11, -0.3), (0.11, -0.3), (0.14, -0.12), (0.1, 0.02), (-0.1, 0.02), (-0.14, -0.12)], 0.02, (0, 0, z - 0.01), FRONT)
    q.lathe("steel_dark", [(0.03, -0.03), (0.11, -0.03), (0.09, 0), (0.11, 0.03), (0.03, 0.03)], (0, -0.12, 0), rx(90), seg=28)
    q.rod("steel_satin", (0, -0.12, -0.085), (0, -0.12, 0.085), 0.024, seg=18, caps=True)
    q.rod("steel_dark", (0, -0.27, 0), (0, -0.37, 0), 0.03, seg=18, caps=True)
    a = np.linspace(math.radians(95), math.radians(-160), 18)
    q.tube("steel_dark", [(0, -0.36, 0)] + [(0.078 * math.cos(t), -0.45 + 0.078 * math.sin(t), 0) for t in a], 0.024, 14)
    m.merge(q, at, ry(yaw), scale=(s, s, s))


def engine(m, at, yaw=0.0, stand=False):
    """Six-pot hauler engine, 1.15 m long along Z: block and ribs, rocker cover, manifold, fan and belts, filter, sump.
    `at` is the middle of its underside. With `stand` it sits in a wheeled frame 0.55 m high."""
    q = Mesh()
    y0 = 0.55 if stand else 0.0
    q.box("steel_dark", (0.34, 0.14, 0.86), (0, y0 + 0.08, 0), bevel=0.03)
    q.box("sign_green", (0.46, 0.34, 0.98), (0, y0 + 0.32, 0), bevel=0.02)
    q.box("sign_green", (0.40, 0.16, 0.96), (0, y0 + 0.57, 0), bevel=0.015)
    q.box("steel_satin", (0.26, 0.09, 0.9), (0, y0 + 0.69, 0), bevel=0.03)
    q.cyl("steel_dark", 0.045, 0.03, (0, y0 + 0.735, 0.28), seg=24, bevel=0.005)
    for i in range(6):
        z = -0.4 + 0.16 * i
        q.box("sign_green", (0.5, 0.26, 0.03), (0, y0 + 0.32, z + 0.08), bevel=0.006) if i < 5 else None
        q.rod("steel_dark", (0.2, y0 + 0.58, z), (0.3, y0 + 0.55, z), 0.028, seg=16, caps=True)
        tubes(q, "steel_satin", [(-0.08, y0 + 0.72, z), (-0.17, y0 + 0.75, z), (-0.25, y0 + 0.62, z * 0.8), (-0.27, y0 + 0.5, z * 0.5)], 0.006, 8)
        for s in (-1, 1):
            q.cyl("steel_satin", 0.011, 0.014, (s * 0.11, y0 + 0.735, z + 0.02), seg=6)
    q.rod("rust", (0.32, y0 + 0.54, -0.44), (0.32, y0 + 0.54, 0.44), 0.045, seg=22, caps=True)
    tubes(q, "rust", [(0.32, y0 + 0.54, -0.3), (0.38, y0 + 0.45, -0.34), (0.39, y0 + 0.25, -0.36)], 0.036, 16)
    # it ends in the flange that the hauler's own exhaust bolts to: a ring, a dark bore and four bolts
    q.cyl("steel_dark", 0.062, 0.014, (0.39, y0 + 0.236, -0.36), seg=24, bevel=0.003)
    q.cyl("black", 0.028, 0.002, (0.39, y0 + 0.2345, -0.36), seg=16)
    for a in range(4):
        q.cyl("steel_satin", 0.008, 0.028, (0.39 + 0.049 * math.cos(a * 1.571 + 0.785), y0 + 0.229, -0.36 + 0.049 * math.sin(a * 1.571 + 0.785)), seg=6)
    q.box("steel_satin", (0.09, 0.2, 0.42), (-0.28, y0 + 0.42, -0.02), bevel=0.015)
    q.cyl("orange", 0.055, 0.2, (-0.31, y0 + 0.08, 0.3), seg=24, bevel=0.01)
    # front end: pulleys, belt, fan
    for x, y, r in ((0, 0.24, 0.1), (0, 0.5, 0.075), (-0.24, 0.55, 0.05)):
        q.lathe("steel_dark", [(0.02, -0.03), (r, -0.03), (r * 0.86, 0), (r, 0.03), (0.02, 0.03)], (x, y0 + y, 0.545), rx(90), seg=28)
        q.rod("steel_satin", (x, y0 + y, 0.45), (x, y0 + y, 0.6), 0.02, seg=14, caps=True)
    belt = [(0.098, 0.24), (0.075, 0.5), (0.05, 0.558), (0, 0.578), (-0.24, 0.604), (-0.28, 0.58), (-0.288, 0.53), (-0.09, 0.19), (0, 0.14), (0.07, 0.17), (0.098, 0.24)]
    q.tube("rubber", [(x, y0 + y, 0.545) for x, y in belt], 0.011, 7, caps=False)
    for i in range(6):
        r = rz(60 * i)
        q.box("steel_satin", (0.075, 0.18, 0.006), np.array([0, y0 + 0.5, 0.615]) + r @ np.array([0, 0.15, 0]), r @ ry(28), bevel=0.002)
    # flywheel end
    q.lathe("steel_dark", [(0, -0.05), (0.2, -0.05), (0.2, 0.05), (0, 0.05)], (0, y0 + 0.3, -0.53), rx(90), seg=36, crease=30)
    for z in (-0.36, 0.36):  # lifting eyes
        q.tube("steel_satin", [(0.035 * math.cos(t), y0 + 0.76 + 0.035 * math.sin(t), z) for t in np.linspace(0, 6.283, 15)], 0.011, 8, caps=False)
    if stand:
        for s in (-1, 1):
            q.box("yellow", (0.07, 0.07, 1.1), (s * 0.3, 0.17, 0), bevel=0.006)
            for z in (-0.42, 0.42):
                q.box("yellow", (0.06, 0.42, 0.06), (s * 0.3, 0.38, z), bevel=0.006)
                q.lathe("rubber", [(0.02, -0.02), (0.065, -0.02), (0.07, 0), (0.065, 0.02), (0.02, 0.02)], (s * 0.3, 0.07, z), rz(90), seg=22)
                q.box("steel_satin", (0.055, 0.08, 0.02), (s * 0.3, 0.1, z + 0.035), bevel=0.003)
        for z in (-0.42, 0.42):
            q.box("yellow", (0.62, 0.06, 0.06), (0, 0.17, z), bevel=0.006)
            q.box("yellow", (0.62, 0.06, 0.08), (0, 0.575, z), bevel=0.006)
        q.collide((0.75, 1.3, 1.2), (0, 0.65, 0))
    m.merge(q, at, ry(yaw))


def fire_drum(m, at, seed=2):
    """Oil drum cut open for a brazier: punched vents with the fire showing, bricks under it, wood and coals in the top."""
    q, g = Mesh(), np.random.default_rng(seed)
    r = 0.29
    for i in range(4):
        q.box("brick", (0.21, 0.07, 0.1), ry(90 * i + 45) @ np.array([0.2, 0.035, 0]), ry(90 * i + 45), bevel=0.006)
    q.lathe("rust", [(r - 0.01, 0.07), (r, 0.075), (r, 0.33), (r + 0.012, 0.345), (r, 0.36), (r, 0.58), (r + 0.012, 0.595), (r, 0.61), (r, 0.82), (r + 0.01, 0.83), (r + 0.004, 0.845), (r - 0.01, 0.83), (r - 0.01, 0.5)], seg=44, crease=35)
    q.lathe("glow_dull", [(r - 0.01, 0.70), (0, 0.72)], seg=24)
    for i in range(12):
        for k, y in enumerate((0.2, 0.47)):
            a = 2 * math.pi * (i + 0.5 * k) / 12
            q.cyl("glow_dull", 0.022, 0.0025, (r * math.cos(a), y, r * math.sin(a)), ry(-math.degrees(a)) @ rz(-90), seg=14)
    for i in range(26):
        a, d = 6.283 * g.random(), 0.25 * math.sqrt(g.random())
        stone(q, (d * math.cos(a), 0.73 + 0.02 * g.random(), d * math.sin(a)), 360 * g.random(), 0.05 + 0.04 * g.random(3), i, (0.16, 0.14, 0.13), "concrete" if i % 3 else "glow_hot", 6)
    for i in range(4):
        a = 75 * i + 20
        k = ry(a)
        q.rod("timber_dark", k @ np.array([-0.1, 0.74, 0.03 * i]), k @ np.array([0.3, 0.98, 0.02]), 0.03, seg=12, caps=True, color=0.6)
    q.collide((0.62, 0.95, 0.62), (0, 0.47, 0))
    m.merge(q, at)


def tarp_tent(m, at, yaw=0.0, color="#5B5F58", cols=("#4F7566", "#C9C0AF", "#8A6A4C", "#2F5A5C"), seed=0):
    """Tarpaulin over a ridge rope between two poles, 3.2 m long along X: hems, eyelets, guys to weights, a bed inside."""
    q, L, W, H = Mesh(), 3.2, 1.45, 2.15
    sag = lambda u, v: 0.12 * math.sin(math.pi * u) * (1 - abs(2 * v - 1))
    fold = lambda u, v: 0.018 * math.sin(9 * u * 6.28 / 3 + seed) * math.sin(math.pi * abs(2 * v - 1))

    def f(u, v):
        t = 2 * v - 1
        return np.array([(u - 0.5) * L, H * (1 - abs(t) ** 1.12) + 0.05 * (abs(t) > 0.999) - sag(u, v) + fold(u, v), t * W + math.copysign(fold(u, v), t)])
    q.sheet("cloth", f, 22, 26, color)
    dark = _rgb(color) * 0.6 if not isinstance(color, tuple) else color
    for u in (0.0, 1.0):
        q.tube("cloth", [f(u, v) for v in np.linspace(0, 1, 27)], 0.012, 7, color=dark)
    for v in (0.0, 1.0):
        q.tube("cloth", [f(u, v) for u in np.linspace(0, 1, 12)], 0.012, 7, color=dark)
    q.tube("rubber", [(-L / 2 - 0.02, H + 0.005, 0)] + [(x * L / 2, H - 0.01 - 0.12 * math.sin(math.pi * (x + 1) / 2), 0) for x in np.linspace(-0.98, 0.98, 9)] + [(L / 2 + 0.02, H + 0.005, 0)], 0.008, 7, color="#C9B295")
    for s in (-1, 1):
        x = s * (L / 2 + 0.03)
        q.rod("timber_pale", (x, 0.0, 0), (x, H + 0.12, 0), 0.028, seg=16, caps=True)
        q.box("steel_dark", (0.16, 0.02, 0.16), (x, 0.01, 0), bevel=0.003)
        w = (s * (L / 2 + 0.95), 0.12, 0)
        q.tube("rubber", [(x, H + 0.02, 0), w], 0.006, 6, color="#C9B295")
        sack(q, (w[0], 0, 0), 90, 0.26, 0.26, 0.2, "", "#7A6A52", seed + s + 9)
        for e in (-1, 1):  # corners held down with stones
            stone(q, (s * (L / 2 - 0.12), 0.07, e * (W + 0.03)), 40 * e, (0.24, 0.16, 0.2), seed + e + 3 * s + 9, (0.45, 0.42, 0.4))
    mattress(q, (0.05, 0.0, 0.0), 0, 2.0, 0.8, 0.11)
    quilt(q, 1.25, 0.95, np.array([0.45, 0.125, 0.0]), I3, cols, 0.16, seed)
    pp.cushion(q, (-0.72, 0.11, 0), 90, (0.5, 0.1, 0.32), color="#C9C0AF")
    lantern(q, (-1.15, 0, 0.45), 30)
    q.collide((3.1, 0.9, 2.3), (0, 0.45, 0)).collide((3.0, 1.7, 1.0), (0, 0.85, 0))
    for s in (-1, 1):
        q.collide((0.12, 2.1, 0.12), (s * (L / 2 + 0.03), 1.05, 0))
    grain(q)
    m.merge(q, at, ry(yaw))


def wall_strip(m, at, yaw=0.0, L=1.4):
    """Caged strip light on a wall, face to +Z before `yaw`: back plate, tube, end caps, three wire guards."""
    q = Mesh()
    q.box("steel_dark", (L + 0.08, 0.16, 0.05), (0, 0, 0.025), bevel=0.008)
    q.box("white_panel", (L, 0.12, 0.012), (0, 0, 0.056), bevel=0.003)
    q.rod("lamp_warm", (-L / 2 + 0.05, 0, 0.085), (L / 2 - 0.05, 0, 0.085), 0.019, seg=16, color=0.5)
    for s in (-1, 1):
        q.box("plastic", (0.05, 0.06, 0.06), (s * (L / 2 - 0.025), 0, 0.085), bevel=0.006, color="#E4DDD2")
    for k in range(max(3, round(L / 0.35))):
        x = (k + 0.5) / max(3, round(L / 0.35)) * L - L / 2
        q.tube("steel_satin", [(x, 0.07, 0.05), (x, 0.06, 0.11), (x, 0.03, 0.135), (x, -0.03, 0.135), (x, -0.06, 0.11), (x, -0.07, 0.05)], 0.004, 6)
    m.merge(q, at, ry(yaw))


def ore_hopper(m, at, yaw=0.0):
    """Ore bin on four legs, 3.8 m square at the leg centres and 6.4 m high: ribs, bracing, a gate with its lever, a ladder."""
    q = Mesh()
    for x in (-1.9, 1.9):
        for z in (-1.9, 1.9):
            q.box("steel_dark", (0.18, 5.2, 0.014), (x, 2.6, z), bevel=0)
            for s in (-1, 1):
                q.box("steel_dark", (0.014, 5.2, 0.18), (x + s * 0.09, 2.6, z), bevel=0)
            q.box("steel_dark", (0.42, 0.03, 0.42), (x, 0.015, z), bevel=0.005)
            for a, c in ((-0.15, -0.15), (0.15, 0.15), (-0.15, 0.15), (0.15, -0.15)):
                q.cyl("steel_satin", 0.022, 0.035, (x + a, 0.03, z + c), seg=6)
            q.collide((0.3, 5.2, 0.3), (x, 2.6, z))
    wal = lambda y: 0.36 + max(0.0, min(1.0, (y - 2.5) / 2.1)) * 1.52
    pr = [(0.36, 2.35), (0.36, 2.5), (1.88, 4.6), (1.88, 6.4), (1.78, 6.4), (1.78, 4.64), (0.30, 2.54), (0.30, 2.35)]
    q.lathe("yellow", [(r * math.sqrt(2), y) for r, y in pr], rot=ry(45), seg=4, crease=1)
    for y in (4.62, 5.5, 6.36):
        for k in range(4):
            r = ry(90 * k)
            q.box("yellow", (3.96, 0.1, 0.09), r @ np.array([0, y, 1.92]), r, bevel=0.006, color=0.85)
    for k in range(4):
        r = ry(90 * k)
        for x in (-1.2, -0.4, 0.4, 1.2):
            q.box("yellow", (0.05, 1.68, 0.06), r @ np.array([x, 5.5, 1.91]), r, bevel=0, color=0.85)
            a, c = np.array([x * 0.25, 2.62, wal(2.62) + 0.03]), np.array([x, 4.58, wal(4.58) + 0.03])
            q.beam("yellow", r @ a, r @ c, 0.045, color=0.85)
        if k != 1:  # bracing, except on the side a cart comes in by
            q.beam("steel_dark", r @ np.array([-1.85, 0.5, 1.9]), r @ np.array([1.85, 3.9, 1.9]), 0.08, 0.05)
            q.beam("steel_dark", r @ np.array([1.85, 0.5, 1.94]), r @ np.array([-1.85, 3.9, 1.94]), 0.08, 0.05)
            q.collide((3.6, 2.4, 0.15), r @ np.array([0, 1.2, 1.92]), r)
        q.box("steel_dark", (3.9, 0.14, 0.1), r @ np.array([0, 4.1, 1.9]), r, bevel=0.005)
    # gate
    q.box("steel_dark", (0.86, 0.06, 0.86), (0, 2.34, 0), bevel=0.006)
    q.box("steel_satin", (0.7, 0.025, 1.1), (0, 2.29, 0.2), bevel=0.003)
    q.box("steel_dark", (0.84, 0.05, 0.84), (0, 2.25, 0), bevel=0.006)
    q.lathe("steel_dark", [(0.40, 1.95), (0.46, 2.23), (0.44, 2.23), (0.38, 1.95)], rot=ry(45), seg=4, crease=1)
    q.lathe("steel_dark", [(0.37, 1.95), (0.43, 2.23)][::-1], rot=ry(45), seg=4, crease=1)
    q.beam("red", (0.44, 2.29, 0.7), (0.5, 1.5, 0.95), 0.04, 0.02, bevel=0.004)
    q.sphere("rubber", 0.035, (0.5, 1.48, 0.955), seg=16, rings=10)
    ladder(q, (1.2, 0.2, -2.18), (1.2, 7.3, -2.18), (0, 0, -1))
    q.collide((0.5, 6, 0.35), (1.2, 3, -2.1))
    heap(q, 3.5, 3.5, 0.75, (0, 6.0, 0), 0, (0.42, 0.36, 0.33), "concrete", 4)
    g = np.random.default_rng(5)
    for i in range(14):
        stone(q, (g.uniform(-1.3, 1.3), 6.55, g.uniform(-1.3, 1.3)), 360 * g.random(), 0.2 + 0.3 * g.random(3), i, (0.42, 0.37, 0.35))
    q.collide((3.8, 3.0, 3.8), (0, 4.9, 0))
    m.merge(q, at, ry(yaw))


def conveyor(m, a, b, w=0.8):
    """Belt running up from a to b (ends of the belt's top): channels, rollers, a stone load, drums and a cover at the top."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    L = np.linalg.norm(b - a)
    z = (b - a) / L
    x = np.cross([0, 1, 0], z)
    x /= np.linalg.norm(x)
    y = np.cross(z, x)
    r = np.column_stack([x, y, z])
    q = Mesh()
    q.sheet("rubber", lambda u, v: ((u - 0.5) * w, 0.09 * (2 * u - 1) ** 2 - 0.02, L * v), 10, 2, both=True)
    q.box("rubber", (w, 0.014, L), (0, -0.3, L / 2), bevel=0)
    for s in (-1, 1):
        q.box("yellow", (0.05, 0.24, L), (s * (w / 2 + 0.09), -0.13, L / 2), bevel=0.004)
        q.box("yellow", (0.11, 0.02, L), (s * (w / 2 + 0.07), -0.01, L / 2), bevel=0)
    for k in np.arange(0.4, L - 0.2, 0.75):
        q.rod("steel_satin", (-w / 2 - 0.08, -0.075, k), (w / 2 + 0.08, -0.075, k), 0.035, seg=14)
        q.rod("steel_satin", (-w / 2 - 0.08, -0.265, k), (w / 2 + 0.08, -0.265, k), 0.025, seg=12)
    for k in (0.0, L):
        q.rod("steel_dark", (-w / 2, -0.16, k), (w / 2, -0.16, k), 0.145, seg=32, caps=True)
        q.rod("steel_satin", (-w / 2 - 0.16, -0.16, k), (w / 2 + 0.16, -0.16, k), 0.03, seg=16, caps=True)
    q.box("orange_panel", (0.24, 0.3, 0.42), (w / 2 + 0.26, -0.16, L - 0.05), bevel=0.02)
    g = np.random.default_rng(8)
    for i in range(int(L * 5)):
        stone(q, (g.uniform(-0.2, 0.2), 0.06, 0.3 + (L - 0.5) * (i + g.random()) / int(L * 5)), 360 * g.random(), 0.1 + 0.12 * g.random(3), i, (0.42, 0.37, 0.35), "concrete", 5)
    m.merge(q, a, r)
