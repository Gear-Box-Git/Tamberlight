"""What Vantry's shops, stalls and clinic sell: things drawn so that anyone can name them from two metres.

An item is a function (mesh, colour) that draws one thing standing on y=0, centred, with its front to +Z.
`row()` fills a shelf with runs of the same thing, as a real shop does, and `fit_out()` stocks a whole shop by trade.
Nearly everything shares the plain material `skin_fruit`, coloured per corner, so a full shop adds few draw calls.
"""
import functools
import math

import numpy as np

from ...print import sheet as paper
from ..kit.mesh import I3, SANS, SERIF, Mesh, rx, ry, rz

G = "skin_fruit"   # plain white, takes any colour
INK, CREAM, BRASS, CORK, TIN = "#2B2622", "#EFE6D0", "#B08D4A", "#A57F55", "#A9ADAF"
BRIGHT = ["#A8392B", "#3F6B58", "#C98A2E", "#3E5F78", "#7A4A5E", "#D9C9A0", "#55702F", "#B5602F"]
ITEMS = {}         # name -> (width, colours, function)
JOINT = (0.837, 0.523, 0.082, 0.242, 0.53, 0.893)  # where each plank of the wood texture ends


def item(w, colors=BRIGHT):
    def deco(fn):
        ITEMS[fn.__name__] = (w, colors, fn)
        return fn
    return deco


@functools.lru_cache(None)
def made(name, color):
    m = Mesh()
    ITEMS[name][2](m, color)
    return m


def place(m, name, at, yaw=0.0, color=None, scale=1.0, rot=None):
    c = color or ITEMS[name][1][0]
    return m.merge(made(name, c), at, ry(yaw) if rot is None else rot, scale)


# ---------------------------------------------------------------- drawing helpers
def plank(m, mat, size, at=(0, 0, 0), rot=I3, seed=0, bevel=0.006, color=1.0):
    """One sawn board: the grain runs along its longest side and no painted joint crosses it."""
    b = Mesh().box(mat, size, (0, 0, 0), I3, bevel, color)
    P, N, U, C, I = b.parts[mat][0]
    a = int(np.argmax(size))
    k, tile = seed % 6, 1.5
    s = min(1.0, 1.44 / size[a])
    u = (JOINT[k] + 0.012) * tile + (P[:, a] + size[a] / 2) * s
    n = np.abs(N).argmax(1)
    v = np.zeros(len(P))
    for ax in range(3):
        o = [i for i in range(3) if i != a and i != ax] or [0]
        q = n == ax
        w = max(size[o[0]], 1e-6)
        v[q] = (P[q, o[0]] / w + 0.5) * min(w, 0.21)
    b.parts[mat][0] = (P, N, np.column_stack([u, v + (k * 0.25 + 0.018)]), C, I)
    return m.merge(b, at, rot)


def card(m, w, h, at, rot=I3, color=CREAM, mat=G):
    """Flat label facing +Z."""
    x, y = w / 2, h / 2
    p = np.array([(-x, -y, 0), (x, -y, 0), (x, y, 0), (-x, y, 0)]) @ rot.T + np.asarray(at, float)
    return m.add(mat, p, np.tile(rot @ np.array([0, 0, 1.0]), (4, 1)), [(0, h), (w, h), (w, 0), (0, 0)], [(0, 1, 2), (0, 2, 3)], color)


def label(m, sheet, h, at, rot=I3, prints="goods"):
    """A printed sheet stuck flat on something, `h` metres tall and facing +Z. The words are in art/print/pages."""
    u0, v0, u1, v1 = paper.load(prints)["sheets"][sheet]["uv"]
    a, b = paper.size(prints, sheet)
    x, y = h * a / b / 2, h / 2
    p = np.array([(-x, -y, 0), (x, -y, 0), (x, y, 0), (-x, y, 0)]) @ rot.T + np.asarray(at, float)
    return m.add("print_" + prints, p, np.tile(rot @ np.array([0, 0, 1.0]), (4, 1)), [(u0, v1), (u1, v1), (u1, v0), (u0, v0)], [(0, 1, 2), (0, 2, 3)])


def label_round(m, sheet, r, y0, h, seg=6):
    """The same, bent round the front of a tin or bottle that stands at the origin."""
    u0, v0, u1, v1 = paper.load("goods")["sheets"][sheet]["uv"]
    a, b = paper.size("goods", sheet)
    t = h * a / b / r * np.linspace(-0.5, 0.5, seg + 1)
    n = np.column_stack([np.sin(t), 0 * t, np.cos(t)])
    u = np.linspace(u0, u1, seg + 1)
    k = np.arange(seg)
    tri = np.vstack([np.column_stack([k, k + 1, k + seg + 2]), np.column_stack([k, k + seg + 2, k + seg + 1])])
    return m.add("print_goods", np.vstack([n * r + [0, y0, 0], n * r + [0, y0 + h, 0]]), np.vstack([n, n]),
                 np.vstack([np.column_stack([u, 0 * u + v1]), np.column_stack([u, 0 * u + v0])]), tri)


def which(name, c):
    """Number of the label that goes with this colour of the thing."""
    cs = ITEMS[name][1]
    return cs.index(c) if c in cs else 0


def wrap(m, r, y0, y1, color=CREAM, arc=150.0, seg=8, at=(0, 0, 0)):
    """Label round the front of a tin or bottle."""
    m.lathe(G, [(r, y0), (r, y1)], at, ry(-(90 - arc / 2)), seg, color, arc)


def flat(m, mat, pts, depth, at=(0, 0, 0), rot=I3, color=1.0, holes=()):
    """Cut an upright outline (x, y) from sheet; its back is at `at`, its face `depth` towards +Z."""
    f = lambda r: np.array([(x, -y) for x, y in r], float)
    return m.prism(mat, f(pts), depth, at, rot @ rx(90), [f(h) for h in holes], color)


def grain(m):
    """Bars and poles are mapped round their girth; turn that so that wood grain runs along them."""
    for ps in m.parts.values():
        ps[:] = [(P, N, np.asarray(U)[:, ::-1], C, I) for P, N, U, C, I in ps]
    return m


def disc(r, n=16, x=0.0, y=0.0, a0=0.0, a1=360.0):
    t = np.radians(np.linspace(a0, a1, n + 1))[:n if a1 - a0 >= 360 else n + 1]
    return [(x + r * math.cos(a), y + r * math.sin(a)) for a in t]


def torus(m, mat, R, r, at=(0, 0, 0), rot=I3, seg=18, n=7, color=1.0):
    t = np.linspace(0, 2 * math.pi, n + 1)
    return m.lathe(mat, np.column_stack([R + r * np.cos(t), r * np.sin(t)]), at, rot, seg, color, crease=80)


def rng_of(*k):
    return np.random.default_rng(abs(hash(tuple(round(float(v) * 1000) for v in k))) % (2 ** 32))


# ---------------------------------------------------------------- larder
@item(0.105)
def tin(m, c):
    m.lathe("steel", [(0, 0), (0.044, 0), (0.046, 0.004), (0.043, 0.008), (0.043, 0.104), (0.046, 0.108), (0.044, 0.112), (0.041, 0.108), (0, 0.108)], seg=12)
    m.lathe(G, [(0.0438, 0.012), (0.0438, 0.1)], seg=12, color=c)
    label_round(m, f"tin_{which('tin', c)}", 0.0446, 0.028, 0.056)


@item(0.11, ["#B5532B", "#6B3A1E", "#C9A03A", "#5B6B2E", "#8E2F22", "#D9C08A"])
def jar(m, c):
    """Glass jar: the stuff inside, clear shoulder, screw lid, paper label."""
    m.lathe(G, [(0, 0), (0.046, 0), (0.05, 0.008), (0.05, 0.1)], seg=12, color=c)
    m.lathe("glass_dark", [(0.05, 0.1), (0.05, 0.112), (0.036, 0.128)], seg=12, color=1.0)
    m.lathe(G, [(0.041, 0.124), (0.041, 0.146), (0.038, 0.149), (0, 0.149)], seg=12, color=BRASS)
    label_round(m, f"jar_{which('jar', c)}", 0.0512, 0.028, 0.054)


@item(0.095, ["#2E3B22", "#5A2A1C", "#1F2A30", "#7A4A1E"])
def bottle(m, c):
    m.lathe(G, [(0, 0), (0.038, 0), (0.04, 0.006), (0.04, 0.15), (0.03, 0.18), (0.014, 0.205), (0.013, 0.245)], seg=11, color=c)
    m.lathe(G, [(0.016, 0.24), (0.016, 0.265), (0, 0.267)], seg=8, color="#A8392B")
    label_round(m, f"bottle_{which('bottle', c)}", 0.0412, 0.045, 0.08, 8)


@item(0.14)
def packet(m, c):
    """Paper packet with a folded top and a printed face."""
    m.box(G, (0.115, 0.17, 0.06), (0, 0.085, 0), bevel=0.008, color=c)
    m.box(G, (0.112, 0.022, 0.03), (0, 0.18, 0), bevel=0.006, color=np.asarray(rgb(c)) * 0.8)
    label(m, f"packet_{which('packet', c)}", 0.092, (0, 0.085, 0.0305))


@item(0.19)
def carton(m, c):
    """Printed cardboard box with a lid flap."""
    m.box(G, (0.17, 0.13, 0.12), (0, 0.065, 0), bevel=0.003, color="#B08D5F")
    label(m, f"carton_{which('carton', c)}", 0.104, (0, 0.067, 0.0605))
    card(m, 0.17, 0.02, (0, 0.1305, 0), rx(-90), "#8F6F47")


@item(0.13, ["#3F6B58", "#A8392B", "#2B2622", "#C98A2E", "#3E5F78"])
def caddy(m, c):
    """Square tea tin with a round press lid."""
    m.box(G, (0.1, 0.13, 0.1), (0, 0.065, 0), bevel=0.008, color=c)
    m.lathe(G, [(0.036, 0.13), (0.036, 0.145), (0.033, 0.149), (0, 0.149)], seg=12, color=BRASS)
    m.prism(G, disc(0.034, 14), 0.0006, (0, 0.07, 0.05), rx(90), color=CREAM, bottom=False)
    flat(m, G, [(-0.004, -0.02), (0.004, -0.02), (0.022, 0.006), (0, 0.024), (-0.022, 0.006)], 0.0006, (0, 0.069, 0.0506), color="#4A6138")
    for y in (0.018, 0.114):
        card(m, 0.086, 0.004, (0, y, 0.0504), color=BRASS)


@item(0.24, ["#C9B28C", "#BFA57C"])
def bowls(m, c):
    """Stack of six rice bowls."""
    for i in range(5):
        y = 0.026 * i
        m.lathe(G, [(0.032, y), (0.036, y + 0.008), (0.085, y + 0.05), (0.09, y + 0.062), (0.086, y + 0.062), (0.07, y + 0.045)], seg=12,
                color="#EDE4D2" if i % 2 else "#7F98A8")
    m.lathe(G, [(0.086, 0.166), (0.04, 0.124), (0, 0.12)][::-1], seg=14, color="#D9CDB8")


@item(0.26, ["#E9E3D6"])
def plates(m, c):
    for i in range(5):
        y = 0.016 * i
        m.lathe(G, [(0.05, y), (0.06, y + 0.004), (0.11, y + 0.014), (0.112, y + 0.018), (0.108, y + 0.018), (0.08, y + 0.012)], seg=13, color=c if i % 3 else "#8FA6B0")
    m.lathe(G, [(0.108, 0.082), (0.06, 0.075), (0, 0.075)], seg=13, color=c)


@item(0.24, ["#8A4B32", "#3F6B58", "#D9CDB4", "#3E4A55", "#6B3030"])
def teapot(m, c):
    m.lathe(G, [(0, 0), (0.05, 0), (0.078, 0.03), (0.086, 0.06), (0.075, 0.095), (0.045, 0.112), (0.045, 0.118), (0, 0.13)], seg=16, color=c, crease=60)
    m.sphere(G, 0.012, (0, 0.14, 0), 8, 5, color=c)
    m.tube(G, [(0.07, 0.045, 0), (0.105, 0.06, 0), (0.12, 0.09, 0), (0.14, 0.108, 0)], 0.011, 7, c)
    m.tube(G, [(-0.07, 0.09, 0), (-0.115, 0.095, 0), (-0.125, 0.06, 0), (-0.078, 0.035, 0)], 0.008, 6, c)


@item(0.1, ["#EDE4D2", "#8FA6B0", "#A8392B", "#3F6B58"])
def cup(m, c):
    m.lathe(G, [(0, 0), (0.026, 0), (0.036, 0.02), (0.038, 0.07), (0.035, 0.07), (0.033, 0.02), (0, 0.016)], seg=12, color=c)
    m.tube(G, [(0.036, 0.056, 0), (0.058, 0.052, 0), (0.056, 0.026, 0), (0.035, 0.022, 0)], 0.0045, 5, c)


@item(0.3, ["#A7ABAE", "#8E9194"])
def pot(m, c):
    """Steel stock pot with a lid."""
    m.lathe("steel", [(0, 0), (0.118, 0), (0.125, 0.008), (0.125, 0.17), (0.13, 0.175)], seg=20)
    m.lathe("steel_bright", [(0.132, 0.174), (0.132, 0.18), (0.09, 0.198), (0, 0.206)], seg=20)
    m.lathe("black", [(0.008, 0.205), (0.008, 0.215), (0.02, 0.222), (0, 0.23)], seg=10)
    for s in (-1, 1):
        m.tube("steel_dark", [(s * 0.122, 0.14, -0.035), (s * 0.158, 0.143, -0.028), (s * 0.158, 0.143, 0.028), (s * 0.122, 0.14, 0.035)], 0.006, 6)


@item(0.3, ["#8E2F22", "#3E5F78", "#A7ABAE", "#3F6B58"])
def kettle(m, c):
    m.lathe(G, [(0, 0), (0.09, 0), (0.105, 0.02), (0.1, 0.07), (0.07, 0.115), (0.04, 0.128), (0.04, 0.134), (0, 0.142)], seg=18, color=c, crease=60)
    m.sphere("black", 0.013, (0, 0.152, 0), 8, 5)
    m.tube(G, [(0.08, 0.045, 0), (0.12, 0.075, 0), (0.15, 0.12, 0)], 0.014, 8, c)
    t = np.linspace(0.12, math.pi - 0.12, 9)
    m.tube("black", np.column_stack([0.088 * np.cos(t), 0.1 + 0.12 * np.sin(t), 0 * t]), 0.007, 6)


def noodle_bowl(m, at, seed=0):
    """A served bowl: broth, a tangle of noodles, half an egg, greens and chopsticks."""
    g, b = np.random.default_rng(seed), Mesh()
    b.lathe(G, [(0.045, 0), (0.05, 0.012), (0.105, 0.06), (0.112, 0.078), (0.107, 0.078), (0.1, 0.062)], seg=18, color="#EDE4D2")
    b.lathe(G, [(0.1125, 0.07), (0.1128, 0.077)], seg=18, color="#A8392B")
    b.lathe(G, [(0, 0.064), (0.102, 0.064)][::-1], seg=18, color="#8A5426")
    for i in range(9):
        r, a0 = 0.022 + 0.052 * g.random(), g.random() * 6
        t = np.linspace(a0, a0 + 3 + 2.5 * g.random(), 11)
        o = (g.random(2) - 0.5) * 0.04
        b.tube(G, np.column_stack([o[0] + r * np.cos(t), 0.068 + 0.012 * g.random() + 0.007 * np.sin(3 * t), o[1] + r * np.sin(t)]), 0.0042, 5, "#E8CB86", caps=False)
    e = np.array([0.045, 0.076, 0.03])
    b.sphere(G, 0.024, e, 10, 5, 0.6, "#F3EBDC")
    b.sphere(G, 0.012, e + [0, 0.009, 0], 8, 4, 0.6, "#D98A22")
    for i in range(6):
        b.box(G, (0.035, 0.004, 0.012), (-0.05 + 0.02 * g.random(), 0.08 + 0.004 * i, 0.03 * (g.random() - 0.5)), ry(180 * g.random()) @ rz(20 * g.random()), bevel=0, color="#4E7A35")
    for s in (0, 0.012):
        b.rod(G, (-0.09, 0.083, -0.03 + s), (0.15, 0.098, -0.055 + s), 0.0032, 5, True, "#7A3524")
    return m.merge(b, at, ry(360 * g.random()))


@item(0.32, ["#C08A4E", "#B0763C", "#CF9C5E"])
def loaf(m, c):
    """Round country loaf, dusted and slashed."""
    r, s = 0.115, 0.62
    f = lambda a, b: np.asarray(rgb(c)) * (0.62 + 0.5 * math.sin(math.pi * min(1, b * 1.15)))
    m.sheet(G, lambda u, v: dome(r, s, -u, v), 16, 7, f, both=False)
    for k in (-1, 0, 1):
        slash(m, r, s, k * 0.04)


def dome(r, s, u, v):
    a, e = 2 * math.pi * u, math.radians(-28 + 118 * v)
    y = max(math.sin(e), -0.3)
    return (r * math.cos(e) * math.cos(a), (y + 0.3) * r * s, r * math.cos(e) * math.sin(a))


def slash(m, r, s, x, L=0.7):
    """Pale cut across a crust."""
    P = lambda u, v: _on(r, s, x + (v - 0.5) * 0.013 * math.sin(math.pi * u), (u - 0.5) * 2 * r * L)
    m.sheet(G, P, 6, 1, "#EBCF9C", both=False)


def _on(r, s, x, z):
    q = max(0.0, 1 - (x * x + z * z) / (r * r))
    return (x, (math.sqrt(q) + 0.3) * r * s + 0.002, z)


@item(0.09, ["#C48F4C", "#B87C3C"])
def baguette(m, c):
    """Long loaf lying front to back, 0.5 m."""
    f = lambda u, v: (-0.036 * math.cos(math.pi * v) * _taper(u), 0.05 * math.sin(math.pi * v) * _taper(u) + 0.002, 0.25 * (2 * u - 1))
    m.sheet(G, f, 12, 6, lambda u, v: np.asarray(rgb(c)) * (0.65 + 0.45 * math.sin(math.pi * v)), both=False)
    for i in range(5):
        z = -0.17 + 0.085 * i
        q = lambda u, v, z=z: (-0.05 * (u - 0.5), 0.0525 * math.sqrt(max(0, 1 - ((u - 0.5) * 0.05 / 0.036) ** 2)) + 0.001, z + 0.06 * (u - 0.5) + (v - 0.5) * 0.014 * math.sin(math.pi * u))
        m.sheet(G, q, 4, 1, "#EBCF9C", both=False)


def _taper(u):
    return max(0.03, 1 - abs(2 * u - 1) ** 4) ** 0.6


@item(0.12, ["#C98F4A", "#D6A45E", "#B0753A"])
def bun(m, c):
    f = lambda a, b: np.asarray(rgb(c)) * (0.65 + 0.45 * b)
    m.sheet(G, lambda u, v: dome(0.052, 0.85, -u, v), 12, 5, f, both=False)
    g = np.random.default_rng(3)
    for _ in range(10):  # seeds
        a, q = 6.28 * g.random(), 0.03 * g.random() ** 0.5
        x, y, z = _on(0.052, 0.85, q * math.cos(a), q * math.sin(a))
        m.box(G, (0.005, 0.0016, 0.003), (x, y, z), ry(360 * g.random()), bevel=0, color="#F0E2BE")


def screen(m, at, rot, w, h, title, rows, color="#7FE0C0", mat="screen"):
    """Flat panel with a working page: a title bar, lines of text and a status dot. Faces +Z before `rot`."""
    at = np.asarray(at, float)
    P = lambda x, y, z: at + rot @ np.array([x, y, z])
    m.box("steel_dark", (w, h, 0.03), at, rot, bevel=0.008)
    m.box("glass_dark", (w - 0.03, h - 0.03, 0.004), P(0, 0, 0.0155), rot, bevel=0)
    s = min(0.055, h * 0.1)
    card(m, w - 0.05, s * 1.7, P(0, h / 2 - 0.02 - s, 0.0182), rot, color, "screen_lit")
    m.text("glass_dark", title, s, P(-w / 2 + 0.04, h / 2 - 0.02 - s * 1.5, 0.0186), rot, 0, SANS, "l")
    first = h / 2 - 0.02 - s * 3.3
    step = min(1.75 * s, (first + h / 2 - 0.03) / max(1, len(rows) - 1))
    for k, q in enumerate(rows):
        a, _, b = q.partition("  ")
        y = first - step * k
        m.text("screen_lit", a, s * 0.95, P(-w / 2 + 0.04, y, 0.0186), rot, 0, SANS, "l", color)
        m.text("screen_lit", b.strip(), s * 0.95, P(w / 2 - 0.04, y, 0.0186), rot, 0, SANS, "r", "#F2C46A")


def basket(m, at, w=0.5, d=0.36, h=0.14, rot=I3):
    """Woven tray: bent staves between a base and a thick rim."""
    b = Mesh()
    for k in range(4):
        y0, s0, s1 = h * k / 4, 0.86 + 0.14 * k / 4, 0.86 + 0.14 * (k + 1) / 4
        q = 0.006 if k % 2 else 0.0
        for sz in (-1, 1):
            b.box(G, (w * s1, h / 4 + 0.004, 0.012), (0, y0 + h / 8, sz * (d * s1 / 2 + q)), bevel=0.004, color="#A07A48" if k % 2 else "#B68E58")
            b.box(G, (0.012, h / 4 + 0.004, d * s1), (sz * (w * s1 / 2 + q), y0 + h / 8, 0), bevel=0.004, color="#A07A48" if k % 2 else "#B68E58")
    n = max(5, int(w / 0.07))
    for i in range(n):
        x = -w / 2 * 0.92 + w * 0.92 * i / (n - 1)
        for sz in (-1, 1):
            b.box(G, (0.012, h, 0.022), (x, h / 2, sz * d * 0.94 / 2 + sz * 0.004), rx(sz * 7), bevel=0, color="#8C683A")
    b.box(G, (w * 0.86, 0.012, d * 0.86), (0, 0.008, 0), bevel=0, color="#8C683A")
    for sz in (-1, 1):
        b.rod(G, (-w / 2, h, sz * d / 2), (w / 2, h, sz * d / 2), 0.012, 6, True, "#8C683A")
        b.rod(G, (sz * w / 2, h, -d / 2), (sz * w / 2, h, d / 2), 0.012, 6, True, "#8C683A")
    return m.merge(b, at, rot)


@item(0.34, ["#A33A1E", "#C98A1E", "#6B5A2A", "#D9B45A", "#7A2E1C", "#8A9A4A"])
def sack(m, c):
    """Open sack of ground spice with the rim rolled down and a scoop in it."""
    t = np.linspace(0, 1, 7)
    m.lathe("cloth", [(0, 0), (0.115, 0), (0.145, 0.05), (0.15, 0.14), (0.14, 0.22), (0.152, 0.235), (0.16, 0.25), (0.152, 0.27), (0.135, 0.265)], seg=18, color="#B59A6C", crease=80)
    m.lathe(G, [(0.142, 0.245), (0.09, 0.285), (0.03, 0.315), (0, 0.32)], seg=18, color=c, crease=80)
    m.lathe("steel", [(0.028, 0), (0.028, 0.09), (0, 0.092)], (0.04, 0.3, 0.05), rz(-60) @ rx(20), 10)
    m.rod(G, (0.04, 0.3, 0.05), (-0.03, 0.36, 0.07), 0.008, 6, True, "#7A5C43")


# ---------------------------------------------------------------- tools; the hanging ones lie in the XY plane, tops at y=0
STEEL = "steel_bright"


@item(0.18, ["#7A4A2A"])
def hammer(m, c):
    m.rod(G, (0, -0.34, 0.015), (0, -0.03, 0.015), 0.013, 8, True, c)
    m.box("steel", (0.036, 0.034, 0.03), (0, -0.025, 0.015), bevel=0.004)
    m.rod(STEEL, (0.018, -0.025, 0.015), (0.062, -0.025, 0.015), 0.015, 10, True)
    flat(m, STEEL, [(-0.015, -0.012), (-0.05, -0.012), (-0.085, -0.04), (-0.05, -0.03), (-0.015, -0.038)], 0.02, (0, 0, 0.005))


@item(0.1, [TIN])
def wrench(m, c):
    flat(m, STEEL, [(-0.011, -0.21), (0.011, -0.21), (0.011, -0.06), (0.032, -0.045), (0.034, -0.01), (0.014, 0.004), (0.014, -0.03), (-0.014, -0.03), (-0.014, 0.004),
                    (-0.034, -0.01), (-0.032, -0.045), (-0.011, -0.06)], 0.01, (0, 0, 0.004))
    flat(m, STEEL, disc(0.026, 14, 0, -0.225), 0.01, (0, 0, 0.004), holes=[disc(0.014, 6, 0, -0.225)])


@item(0.2, ["#8A5A32"])
def saw(m, c):
    """Hand saw hung by its handle."""
    teeth = [(0.012 + 0.05 * (1 - i / 24) + (0.007 if i % 2 else 0), -0.46 + 0.015 * i) for i in range(23)]
    flat(m, STEEL, [(-0.035, -0.12), (-0.035, -0.46)] + [(x - 0.0 if i else x, y) for i, (x, y) in enumerate([(0.0, -0.46)] + teeth[::1])] + [(0.03, -0.12)], 0.003, (0, 0, 0.008))
    flat(m, G, [(-0.045, -0.135), (0.04, -0.135), (0.05, -0.1), (0.035, -0.06), (0.05, -0.015), (0.02, 0), (-0.04, -0.01), (-0.055, -0.06)], 0.022, (0, 0, 0), color=c,
         holes=[disc(0.022, 10, -0.005, -0.06)])


@item(0.07, ["#A8392B", "#C98A2E", "#3E5F78"])
def driver(m, c):
    m.lathe(G, [(0, 0), (0.013, 0.004), (0.017, 0.03), (0.013, 0.085), (0.017, 0.1), (0, 0.105)], (0, -0.105, 0.018), seg=8, color=c)
    m.rod(STEEL, (0, -0.25, 0.018), (0, -0.1, 0.018), 0.0045, 6)
    m.box(STEEL, (0.012, 0.018, 0.003), (0, -0.258, 0.018), bevel=0)


@item(0.13, ["#A8392B", "#3E5F78", "#C98A2E"])
def pliers(m, c):
    for s in (-1, 1):
        m.tube(G, [(s * 0.008, -0.07, 0.012), (s * 0.03, -0.11, 0.012), (s * 0.032, -0.17, 0.012), (s * 0.022, -0.21, 0.012)], 0.009, 7, c)
        flat(m, "steel", [(0, 0), (s * 0.012, -0.005), (s * 0.02, -0.05), (s * 0.014, -0.085), (0, -0.08)], 0.012, (0, 0, 0.006))
    m.rod(STEEL, (0, -0.06, 0.004), (0, -0.06, 0.022), 0.009, 8, True)


@item(0.3, ["#C9A35A", "#A8392B", "#2B2622", "#3E5F78"])
def coil(m, c):
    """Rope or cable tied in a coil, hung from its top."""
    for i in range(3):
        torus(m, G, 0.1 + 0.006 * (i % 2), 0.013, (0.004 * i, -0.12 - 0.004 * i, 0.014 + 0.022 * i), rx(90), 15, 5, c)
    m.box(G, (0.02, 0.05, 0.085), (0, -0.022, 0.04), bevel=0.004, color=CREAM)


@item(0.21, ["#A8392B", "#3F6B58", "#D9C9A0", "#3E5F78", "#C98A2E"])
def paint_tin(m, c):
    m.lathe("steel", [(0, 0), (0.082, 0), (0.085, 0.006), (0.082, 0.012), (0.082, 0.165), (0.087, 0.17), (0.085, 0.178), (0.074, 0.174), (0.07, 0.168), (0, 0.168)], seg=16)
    m.lathe(G, [(0.083, 0.025), (0.083, 0.15)], seg=16, color=CREAM)
    m.lathe(G, [(0.0836, 0.05), (0.0836, 0.105)], seg=16, color=c)
    flat(m, G, [(-0.03, 0.17), (0.03, 0.17), (0.024, 0.12), (0.016, 0.09), (0.006, 0.12), (-0.006, 0.1), (-0.02, 0.13)], 0.002, (0, 0, 0.0845), color=c)
    t = np.linspace(0, math.pi, 9)
    m.tube(STEEL, np.column_stack([0.086 * np.cos(t), 0.14 - 0.05 * np.sin(t), 0.02 + 0.075 * np.sin(t)]), 0.0025, 4, caps=False)


@item(0.44, ["#A8392B", "#3E5F78", "#C98A2E"])
def toolbox(m, c):
    m.box(G, (0.4, 0.13, 0.2), (0, 0.065, 0), bevel=0.008, color=c)
    flat(m, G, [(-0.1, 0), (0.1, 0), (0.05, 0.06), (-0.05, 0.06)], 0.4, (-0.2, 0.134, 0), ry(90), c)
    m.tube("black", [(-0.09, 0.19, 0), (-0.08, 0.225, 0), (0.08, 0.225, 0), (0.09, 0.19, 0)], 0.009, 7)
    for x in (-0.12, 0.12):
        m.box(STEEL, (0.035, 0.05, 0.008), (x, 0.125, 0.103), bevel=0.002)
    m.box(G, (0.402, 0.004, 0.202), (0, 0.131, 0), bevel=0, color=INK)


@item(0.3, ["#C98A2E", "#3F6B58", "#A8392B"])
def drill(m, c):
    m.rod(G, (-0.09, 0.19, 0), (0.05, 0.19, 0), 0.034, 12, True, c)
    m.lathe("steel_dark", [(0.03, 0), (0.026, 0.035), (0.012, 0.05), (0, 0.05)], (0.05, 0.19, 0), rz(-90), 10)
    m.rod(STEEL, (0.09, 0.19, 0), (0.17, 0.19, 0), 0.0045, 6, True)
    m.box(G, (0.042, 0.13, 0.036), (-0.045, 0.105, 0), rz(-8), bevel=0.01, color=INK)
    m.box(G, (0.105, 0.05, 0.065), (-0.045, 0.026, 0), bevel=0.01, color=c)
    m.box(G, (0.014, 0.035, 0.018), (-0.012, 0.14, 0), bevel=0.004, color="#A8392B")


@item(0.2, ["#A8392B", "#2B2622", "#C98A2E", "#3F6B58"])
def reel(m, c):
    """Drum of cable standing on its rims."""
    r = rx(90)
    for z in (-0.045, 0.045):
        m.lathe("timber", [(0, -0.006), (0.085, -0.006), (0.085, 0.006), (0, 0.006)], (0, 0.085, z), r, 18)
    for i in range(5):
        torus(m, G, 0.062, 0.009, (0, 0.085, -0.035 + 0.0175 * i), r, 13, 4, c)
    m.lathe("steel_dark", [(0.016, 0.0065), (0.016, 0.009), (0, 0.009)], (0, 0.085, 0.045), r, 10)
    m.tube(G, [(0.058, 0.11, 0.036), (0.1, 0.07, 0.06), (0.095, 0.01, 0.075), (0.03, 0.006, 0.09)], 0.006, 5, c)


@item(0.2, ["#3F6B58", "#A8392B", "#3C3F42", "#B08D4A"])
def lantern(m, c, lit=False):
    """Storm lantern: tank, glass, cap, two side tubes and a carrying wire."""
    m.lathe(G, [(0, 0), (0.07, 0), (0.075, 0.01), (0.07, 0.045), (0.035, 0.055), (0.035, 0.07)], seg=16, color=c)
    m.lathe("lamp_warm" if lit else "window_warm", [(0.036, 0.07), (0.052, 0.105), (0.046, 0.15), (0.034, 0.165)], seg=14, crease=80)
    m.lathe(G, [(0.045, 0.163), (0.048, 0.17), (0.03, 0.195), (0.03, 0.215), (0, 0.222)], seg=14, color=c)
    for s in (-1, 1):
        m.tube(G, [(s * 0.06, 0.03, 0), (s * 0.083, 0.07, 0), (s * 0.08, 0.16, 0), (s * 0.03, 0.2, 0)], 0.006, 6, c)
    t = np.linspace(0, math.pi, 9)
    m.tube("steel", np.column_stack([0.08 * np.cos(t), 0.155 + 0.13 * np.sin(t), 0.0 * t]), 0.0025, 4, caps=False)
    for y in (0.095, 0.135):
        torus(m, "steel", 0.055, 0.0018, (0, y, 0), I3, 14, 4)


@item(0.2, ["#3F6B58", "#A8392B", "#C98A2E"])
def lantern_lit(m, c):
    lantern(m, c, True)


@item(0.26, ["#3F6B58", "#A8392B", "#2B2622"])
def desk_lamp(m, c):
    m.lathe(G, [(0, 0), (0.075, 0), (0.078, 0.01), (0.02, 0.022), (0, 0.022)], seg=16, color=c)
    m.rod("steel", (0, 0.02, 0), (-0.05, 0.2, 0), 0.006, 7)
    m.rod("steel", (-0.05, 0.2, 0), (0.06, 0.31, 0), 0.006, 7)
    m.sphere("steel_dark", 0.012, (-0.05, 0.2, 0), 8, 6)
    r = rz(35)
    m.lathe(G, [(0.062, -0.05), (0.04, 0.0), (0.018, 0.025), (0, 0.03)], (0.07, 0.31, 0), r, 14, c)
    m.lathe("lamp_warm", [(0, -0.046), (0.05, -0.046)][::-1], (0.07, 0.31, 0), r, 14)


@item(0.16, ["#3E5F78", "#A8392B"])
def bulb_box(m, c):
    """Open carton with a lamp bulb standing in it."""
    m.box(G, (0.1, 0.075, 0.1), (0, 0.0375, 0), bevel=0.003, color=c)
    card(m, 0.06, 0.045, (0, 0.037, 0.0505))
    m.lathe("steel", [(0.016, 0.07), (0.016, 0.095)], seg=10)
    m.lathe("window_warm", [(0.016, 0.095), (0.032, 0.125), (0.034, 0.145), (0.022, 0.168), (0, 0.174)], seg=12, crease=80)


@item(0.24, ["#2B2622", "#3E5F78"])
def battery(m, c):
    m.box(G, (0.2, 0.14, 0.13), (0, 0.07, 0), bevel=0.006, color=c)
    m.box(G, (0.205, 0.02, 0.135), (0, 0.145, 0), bevel=0.004, color="#55585A")
    for x, q in ((-0.06, "#A8392B"), (0.06, "#3C3F42")):
        m.cyl("steel_bright", 0.011, 0.025, (x, 0.155, 0), seg=9)
        m.cyl(G, 0.018, 0.008, (x, 0.155, 0), seg=10, color=q)
    label(m, "battery", 0.07, (0, 0.07, 0.066))


# ---------------------------------------------------------------- weighing
def dial(m, r, at, rot=I3, needle=40.0, ticks=12):
    """Round white face with ticks and a needle."""
    at = np.asarray(at, float)
    m.lathe("steel", [(r * 1.1, 0), (r * 1.1, 0.014), (r, 0.016)], at, rot @ rx(90), 20)
    m.prism(G, disc(r, 20), 0.006, at, rot @ rx(90), color="#F2EDE0", bottom=False)
    for i in range(ticks):
        a = math.radians(225 - 270 * i / (ticks - 1))
        m.box(G, (r * 0.2, r * 0.05, 0.001), at + rot @ np.array([r * 0.82 * math.cos(a), r * 0.82 * math.sin(a), 0.0068]), rot @ rz(math.degrees(a)), bevel=0, color=INK)
    a = math.radians(90 + needle)
    m.box(G, (r * 0.75, r * 0.06, 0.002), at + rot @ np.array([r * 0.3 * math.cos(a), r * 0.3 * math.sin(a), 0.009]), rot @ rz(math.degrees(a)), bevel=0, color="#A8392B")
    m.prism(G, disc(r * 0.1, 8), 0.004, at + rot @ np.array([0, 0, 0.008]), rot @ rx(90), color=INK, bottom=False)


@item(0.3, ["#3F6B58", "#A8392B", "#D9CDB4", "#3E5F78"])
def dial_scale(m, c):
    """Kitchen scale: round face, tray on top."""
    flat(m, G, [(-0.1, 0), (0.1, 0), (0.085, 0.05), (0.075, 0.19), (-0.075, 0.19), (-0.085, 0.05)], 0.1, (0, 0, -0.05), color=c)
    dial(m, 0.066, (0, 0.105, 0.05), needle=55)
    m.rod("steel", (0, 0.19, 0), (0, 0.215, 0), 0.02, 10)
    m.lathe("steel_bright", [(0.03, 0.212), (0.11, 0.218), (0.13, 0.24), (0.126, 0.24), (0.105, 0.224), (0, 0.22)], seg=20)


@item(0.5, [BRASS])
def balance(m, c):
    """Brass balance with two hanging pans."""
    m.lathe(G, [(0, 0), (0.08, 0), (0.085, 0.012), (0.03, 0.03), (0.012, 0.045), (0.01, 0.3), (0.016, 0.31), (0, 0.325)], seg=14, color=c)
    a, b = np.array([-0.19, 0.285, 0]), np.array([0.19, 0.315, 0])
    m.beam(G, a, b, 0.012, color=c)
    m.box(G, (0.004, 0.09, 0.004), (0.004, 0.255, 0.012), rz(-5), bevel=0, color=INK)
    for q in (a, b):
        y = q[1] - 0.17
        m.lathe(G, [(0, y), (0.04, y + 0.004), (0.072, y + 0.022), (0.069, y + 0.022), (0.04, y + 0.008), (0, y + 0.004)], (q[0], 0, 0), seg=16, color=c)
        for k in range(3):
            t = 2.1 * k + 0.5
            m.rod(G, q, (q[0] + 0.07 * math.cos(t), y + 0.022, 0.07 * math.sin(t)), 0.0015, 3, color=c)
    m.box(G, (0.04, 0.03, 0.04), (a[0], a[1] - 0.147, 0), bevel=0.004, color="#8E2F22")


@item(0.34, [BRASS])
def weights(m, c):
    """Set of brass weights in a wooden block."""
    m.box("timber_dark", (0.32, 0.03, 0.09), (0, 0.015, 0), bevel=0.004)
    x = -0.13
    for r in (0.032, 0.027, 0.022, 0.018, 0.014):
        m.lathe(G, [(r, 0.03), (r, 0.03 + 1.6 * r), (r * 0.35, 0.03 + 1.8 * r), (r * 0.35, 0.03 + 2.1 * r), (r * 0.6, 0.03 + 2.5 * r), (0, 0.03 + 2.9 * r)], (x, 0, 0), seg=12, color=c)
        x += r * 2 + 0.018


@item(0.24, ["#3C3F42", "#7A4A2A", "#3F6B58"])
def clock(m, c):
    m.cyl(G, 0.1, 0.05, (0, 0.105, -0.025), rx(90), 20, color=c)
    dial(m, 0.085, (0, 0.105, 0.025), needle=-70)
    m.box(G, (0.012, 0.045, 0.002), (0.012, 0.12, 0.034), rz(-35), bevel=0, color=INK)
    for x in (-0.05, 0.05):
        m.box(G, (0.02, 0.03, 0.04), (x, 0.012, 0), bevel=0.004, color=c)


# ---------------------------------------------------------------- cloth
@item(0.34)
def folded(m, c):
    """Stack of folded cloth."""
    cs = [c] + [BRIGHT[(BRIGHT.index(c) + k) % len(BRIGHT)] if c in BRIGHT else c for k in (3, 5, 1)]
    for i, q in enumerate(cs):
        y = 0.045 * i
        m.box("cloth", (0.29, 0.042, 0.24), (0.006 * (-1) ** i, y + 0.021, 0), ry(3 * (-1) ** i), bevel=0.018, color=q)
        m.box("cloth", (0.292, 0.004, 0.2), (0.006 * (-1) ** i, y + 0.021, 0.024), ry(3 * (-1) ** i), bevel=0, color=np.asarray(rgb(q)) * 0.5)


@item(0.13)
def bolt(m, c):
    """Bolt of cloth lying end-on, with its loose edge hanging."""
    m.lathe("cloth", [(0, -0.17), (0.055, -0.17), (0.058, -0.16), (0.058, 0.16), (0.055, 0.17), (0.02, 0.17)], (0, 0.058, 0), rx(90), 16, c)
    for r in (0.022, 0.034, 0.046):  # rolled layers on the end
        torus(m, G, r, 0.0016, (0, 0.058, 0.171), rx(90), 14, 4, np.asarray(rgb(c)) * 0.55)
    m.lathe(G, [(0.017, 0.165), (0.017, 0.18), (0.011, 0.18), (0.011, 0.165)], (0, 0.058, 0), rx(90), 10, "#A57F55")


@item(0.075)
def spool(m, c):
    m.lathe("timber_pale", [(0, 0), (0.026, 0), (0.026, 0.006), (0.012, 0.014), (0.012, 0.066), (0.026, 0.074), (0.026, 0.08), (0, 0.08)], seg=12)
    m.lathe(G, [(0.013, 0.012), (0.022, 0.016), (0.022, 0.064), (0.013, 0.068)], seg=12, color=c)


@item(0.46, ["#1E1F21"])
def sewing_machine(m, c):
    m.box("timber_dark", (0.42, 0.035, 0.19), (0, 0.0175, 0), bevel=0.006)
    m.box(G, (0.38, 0.02, 0.15), (0, 0.045, 0), bevel=0.006, color=c)
    m.box(G, (0.075, 0.2, 0.08), (0.12, 0.15, 0), bevel=0.02, color=c)
    m.box(G, (0.3, 0.07, 0.07), (0, 0.255, 0), bevel=0.025, color=c)
    m.box(G, (0.055, 0.13, 0.06), (-0.135, 0.215, 0), bevel=0.015, color=c)
    m.rod(STEEL, (-0.135, 0.06, 0), (-0.135, 0.16, 0), 0.004, 6)
    m.box(STEEL, (0.03, 0.006, 0.03), (-0.135, 0.062, 0), bevel=0)
    torus(m, STEEL, 0.055, 0.009, (0.178, 0.23, 0), rz(90), 18, 6)
    m.rod(STEEL, (0.15, 0.23, 0), (0.185, 0.23, 0), 0.02, 10, True)
    place(m, "spool", (0.05, 0.288, 0), color="#A8392B", scale=0.7)
    card(m, 0.13, 0.02, (-0.01, 0.257, 0.0355), color=BRASS)
    m.box("cloth", (0.2, 0.006, 0.26), (-0.14, 0.06, 0.05), bevel=0, color="#3E5F78")


@item(0.26, ["#4A2E1E", "#2B2622", "#6B4428"])
def boots(m, c):
    for s in (-1, 1):
        x = s * 0.06
        m.box(G, (0.085, 0.022, 0.25), (x, 0.011, 0.03), bevel=0.006, color=INK)
        m.box(G, (0.08, 0.055, 0.15), (x, 0.048, 0.075), bevel=0.026, color=c)
        m.lathe(G, [(0.042, 0.03), (0.044, 0.1), (0.05, 0.24), (0.044, 0.24), (0.038, 0.2)], (x, 0, -0.035), seg=12, color=c, crease=60)
        for k in range(4):
            m.box(G, (0.045, 0.005, 0.006), (x, 0.09 + 0.032 * k, 0.012 - 0.002 * k), bevel=0, color=CREAM)


@item(0.6, ["#4B6076", "#8C5A3A", "#5F6B4A"])
def jacket(m, c):
    """Work jacket on a wooden hanger, top at y=0."""
    m.tube("steel", [(0, 0.03, 0.03), (0.018, 0.045, 0.03), (0.018, 0.015, 0.03), (0, 0, 0.03), (0, -0.04, 0.03)], 0.003, 5)
    m.tube("timber", [(-0.2, -0.1, 0.03), (0, -0.04, 0.03), (0.2, -0.1, 0.03)], 0.012, 6)
    d = np.asarray(rgb(c))
    body = [(-0.2, -0.1), (-0.06, -0.055), (0, -0.09), (0.06, -0.055), (0.2, -0.1), (0.215, -0.66), (-0.215, -0.66)]
    flat(m, "cloth", body, 0.07, (0, 0, 0), color=c)
    for s in (-1, 1):
        q = [(s * 0.19, -0.1), (s * 0.24, -0.13), (s * 0.31, -0.58), (s * 0.23, -0.6), (s * 0.19, -0.3)]
        flat(m, "cloth", q, 0.06, (0, 0, 0.005), color=d * 0.85)
        flat(m, "cloth", [(s * 0.02, -0.09), (s * 0.06, -0.052), (s * 0.1, -0.12), (s * 0.05, -0.15)], 0.012, (0, 0, 0.07), color=d * 1.25)
        m.box("cloth", (0.11, 0.12, 0.01), (s * 0.11, -0.48, 0.073), bevel=0.003, color=d * 0.8)
        m.box("cloth", (0.115, 0.035, 0.014), (s * 0.11, -0.425, 0.074), bevel=0.003, color=d * 0.65)
    m.box(G, (0.004, 0.5, 0.003), (0, -0.4, 0.071), bevel=0, color=d * 0.4)
    for k in range(5):
        m.cyl(G, 0.009, 0.006, (0.018, -0.18 - 0.1 * k, 0.07), rx(90), 8, color=CREAM)


# ---------------------------------------------------------------- medicine
@item(0.085, ["#B5651E", "#7A3E14"])
def pills(m, c):
    m.lathe(G, [(0, 0), (0.032, 0), (0.034, 0.004), (0.034, 0.075), (0.028, 0.083)], seg=12, color=c)
    m.lathe(G, [(0.034, 0.08), (0.034, 0.102), (0.031, 0.105), (0, 0.105)], seg=12, color="#F2F0EA")
    wrap(m, 0.0346, 0.016, 0.064, "#F2F0EA", 170, 6)
    for y in (0.05, 0.04, 0.03):
        wrap(m, 0.0351, y, y + 0.004, INK, 90, 4)


def cross(m, s, at, rot=I3, color="#A8392B"):
    card(m, s, s / 3, at, rot, color)
    card(m, s / 3, s, np.asarray(at) + rot @ np.array([0, 0, 0.0002]), rot, color)


@item(0.16, ["#3E7F8C", "#A8392B", "#4F7566", "#C98A2E"])
def med_box(m, c):
    m.box(G, (0.14, 0.085, 0.07), (0, 0.0425, 0), bevel=0.003, color="#F2F0EA")
    label(m, f"med_{which('med_box', c)}", 0.0576, (0, 0.041, 0.0355))


@item(0.12, ["#F0ECE2"])
def bandages(m, c):
    for x, y in ((-0.028, 0.026), (0.028, 0.026), (0, 0.074)):
        m.lathe("cloth", [(0.008, -0.03), (0.026, -0.03), (0.026, 0.03), (0.008, 0.03)], (x, y, 0), rx(90), 12, c)
        m.lathe(G, [(0.018, 0.0305), (0.016, 0.0305)], (x, y, 0), rx(90), 12, "#B9B2A4")
        m.lathe(G, [(0.009, 0.0306), (0, 0.0306)], (x, y, 0), rx(90), 8, "#6B665E")


@item(0.13, ["#DDE6E8", "#C9D9CF"])
def flask(m, c):
    """Brown stock bottle with a glass stopper."""
    m.lathe(G, [(0, 0), (0.046, 0), (0.05, 0.006), (0.05, 0.11), (0.02, 0.14), (0.018, 0.16), (0.024, 0.163)], seg=14, color="#5A3216")
    m.lathe(G, [(0.014, 0.163), (0.02, 0.172), (0.024, 0.185), (0, 0.19)], seg=10, color="#8A5426")
    label_round(m, f"flask_{which('flask', c)}", 0.0508, 0.03, 0.06)


@item(0.27, ["#4F7F9A", "#7F9A86"])
def gloves(m, c):
    """Box of gloves with one pulled half out."""
    m.box(G, (0.24, 0.09, 0.12), (0, 0.045, 0), bevel=0.003, color="#F2F0EA")
    label(m, "gloves", 0.084, (0, 0.045, 0.0605))
    m.prism(G, [(0.06 * math.cos(t), 0.02 * math.sin(t)) for t in np.linspace(0, 6.28, 14)[:-1]], 0.001, (0, 0.09, 0), color=INK)
    for k in range(4):
        m.tube(G, [(-0.024 + 0.016 * k, 0.09, 0), (-0.03 + 0.02 * k, 0.12, 0.004), (-0.036 + 0.025 * k, 0.14 - 0.006 * k, 0.02)], 0.0075, 5, c)


# ---------------------------------------------------------------- fruit
def _lathe_fruit(m, pr, c, seg=9):
    m.lathe(G, pr, seg=seg, color=c, crease=80)


@item(0.1, ["#A8322A", "#8FA03A", "#C24B32"])
def apple(m, c):
    _lathe_fruit(m, [(0, 0.006), (0.018, 0), (0.038, 0.02), (0.045, 0.045), (0.036, 0.068), (0.016, 0.073), (0, 0.062)], c)
    m.rod(G, (0, 0.06, 0), (0.006, 0.086, 0), 0.0022, 4, color="#4A3018")


@item(0.1, ["#D9812B", "#E0952F"])
def orange(m, c):
    _lathe_fruit(m, [(0, 0), (0.03, 0.01), (0.044, 0.04), (0.032, 0.071), (0.008, 0.08), (0, 0.078)], c)
    m.cyl(G, 0.006, 0.004, (0, 0.077, 0), seg=5, color="#4E6A2E")


@item(0.1, ["#A9A63C", "#C2A83E"])
def pear(m, c):
    _lathe_fruit(m, [(0, 0.004), (0.02, 0), (0.042, 0.025), (0.04, 0.05), (0.022, 0.08), (0.017, 0.1), (0, 0.108)], c)
    m.rod(G, (0, 0.104, 0), (0.008, 0.128, 0), 0.0022, 4, color="#4A3018")


@item(0.1, ["#D9B62E"])
def lemon(m, c):
    _lathe_fruit(m, [(0, 0), (0.008, 0.006), (0.03, 0.022), (0.036, 0.044), (0.028, 0.068), (0.008, 0.084), (0, 0.09)], c)


@item(0.1, ["#B5301F", "#C4452A"])
def tomato(m, c):
    _lathe_fruit(m, [(0, 0), (0.03, 0.006), (0.046, 0.03), (0.036, 0.056), (0.012, 0.062), (0, 0.056)], c)
    for k in range(5):
        a = 1.257 * k
        m.box(G, (0.022, 0.002, 0.005), (0.012 * math.cos(a), 0.062, 0.012 * math.sin(a)), ry(-math.degrees(a)), bevel=0, color="#4E6A2E")


@item(0.1, ["#C99A5A", "#B5834A"])
def onion(m, c):
    _lathe_fruit(m, [(0, 0), (0.012, 0.002), (0.036, 0.014), (0.045, 0.034), (0.036, 0.056), (0.012, 0.068), (0.006, 0.084), (0, 0.085)], c)


@item(0.24, ["#7F9A4E", "#6B8A5A"])
def cabbage(m, c):
    d = np.asarray(rgb(c))
    m.sphere(G, 0.085, (0, 0.085, 0), 10, 6, color=d * 1.3)
    for k in range(5):  # outer leaves wrapped round the head
        a = k * 1.257
        f = lambda u, v, a=a, k=k: _leaf(0.09 + 0.004 * k, a + 1.5 * (u - 0.5), -0.9 + (1.7 + 0.05 * k) * v, 0.018 * v * v * (1 + 0.6 * math.sin(14 * u)))
        m.sheet(G, f, 6, 4, lambda u, v: d * (0.75 + 0.35 * v + (0.35 if abs(u - 0.5) < 0.05 else 0)), both=True)


def _leaf(r, a, e, out):
    r += out
    return (r * math.cos(e) * math.cos(a), 0.085 + r * math.sin(e), r * math.cos(e) * math.sin(a))


@item(0.09, ["#4A2A4E"])
def aubergine(m, c):
    """Lies front to back."""
    b = Mesh()
    b.lathe(G, [(0, -0.1), (0.03, -0.085), (0.042, -0.04), (0.034, 0.03), (0.022, 0.075), (0.02, 0.085)], seg=10, color=c, crease=80)
    b.lathe(G, [(0.026, 0.07), (0.02, 0.09), (0.006, 0.1), (0.006, 0.12), (0, 0.12)], seg=7, color="#5A7A35")
    m.merge(b, (0, 0.04, 0), rx(90))


@item(0.15, ["#CC6A24"])
def carrots(m, c):
    """Bunch lying front to back with its leaves at the back."""
    for i in range(6):
        x, y = -0.05 + 0.025 * (i % 5), 0.018 + 0.028 * (i // 5)
        m.lathe(G, [(0.015, 0), (0.016, 0.01), (0.009, 0.1), (0, 0.16)], (x, y, -0.02), rx(88) @ rz(4 * (i - 2)), 7, c, crease=80)
        for s in (-1, 1):
            m.tube(G, [(x, y, -0.02), (x + 0.01 * s, y + 0.02, -0.08), (x + 0.03 * s, y + 0.012, -0.15)], 0.004, 4, "#4E7A35", caps=False)
    m.box(G, (0.13, 0.012, 0.016), (0, 0.03, -0.035), bevel=0.003, color="#A8392B")


def pile(m, name, at, rx_, rz_, rng, deep=2, scale=1.0, step=0.088, gap=0.95):
    """Fruit stacked in offset rows inside half sizes (rx_, rz_), as a seller piles it. Hidden ones are left out."""
    at, cs = np.asarray(at, float), ITEMS[name][1]
    s = step * scale * gap
    for k in range(deep):
        ax, az = rx_ - k * s / 2, rz_ - k * s / 2
        nx, nz = max(1, int(2 * ax / s)), max(1, int(2 * az / s))
        for i in range(nx):
            for j in range(nz):
                if k + 1 < deep and 0 < i < nx - 1 and 0 < j < nz - 1:
                    continue
                x = (i - (nx - 1) / 2) * s + 0.008 * (rng.random() - 0.5)
                z = (j - (nz - 1) / 2) * s + 0.008 * (rng.random() - 0.5)
                r = ry(360 * rng.random()) @ rx(30 * (rng.random() - 0.5) + (0 if name != "pear" else 40 * (rng.random() - 0.5)))
                m.merge(made(name, cs[rng.integers(len(cs))]), at + [x, k * s * 0.72, z], r, scale * (0.93 + 0.12 * rng.random()))


def tag(m, at, price, yaw=0.0, tilt=-14.0):
    """Slate on a wire with the price in chalk."""
    b = Mesh()
    b.rod("steel", (0, -0.12, -0.004), (0, 0.01, -0.004), 0.002, 4)
    b.box(G, (0.11, 0.075, 0.008), (0, 0.04, 0), bevel=0.002, color="#33393B")
    b.text(G, price, 0.04, (0, 0.022, 0.0043), depth=0, font=SANS, color=CREAM)
    return m.merge(b, at, ry(yaw) @ rx(tilt))


# ---------------------------------------------------------------- stocking
def rgb(c):
    from ..kit.mesh import _rgb
    return _rgb(c)


def row(m, x0, x1, y, z, rng, names, deep=1, depth=0.12, gap=0.012):
    """Runs of three to six of one thing in one colour along a shelf."""
    x, last = x0, None
    while x < x1 - 0.08:
        opts = [n for n in names if (n != last or len(names) == 1) and ITEMS[n][0] <= x1 - x]
        if not opts:
            break
        name = last = opts[rng.integers(len(opts))]
        w, cs, _ = ITEMS[name]
        c = cs[rng.integers(len(cs))]
        n = int(rng.integers(1, 3)) if w > 0.25 else int(rng.integers(2, 4)) if w > 0.15 else int(rng.integers(3, 7))
        for _ in range(n):
            if x + w > x1:
                break
            for d in range(deep if w < 0.13 else 1):
                m.merge(made(name, c), (x + w / 2, y, z + (0.06 if w < 0.2 else 0.02) - d * depth), ry(9 * (rng.random() - 0.5)))
            x += w + gap * rng.random()
        x += 0.03 + 0.05 * rng.random()


def shelves(m, w, at, rng, names, n=4, h=2.3, rot=I3, low=0.25, bread=False):
    """Boarded shelf unit. `names` is one list of goods, or one per shelf from the bottom."""
    b = Mesh()
    side = low + (n - 1) * (h - low - 0.1) / (n - 0.4) + 0.02  # the ends stop at the top shelf
    for s in (-1, 1):
        plank(b, "timber_dark", (0.03, side, 0.36), (s * (w / 2 - 0.015), side / 2, 0), seed=int(rng.integers(6)))
    for i in range(n):
        y = low + i * (h - low - 0.1) / (n - 0.4)
        plank(b, "timber", (w - 0.06, 0.03, 0.36), (0, y - 0.015, 0), seed=int(rng.integers(6)))
        plank(b, "timber_dark", (w - 0.06, 0.05, 0.018), (0, y - 0.022, 0.18), seed=i)
        g = names[min(i, len(names) - 1)] if isinstance(names[0], (list, tuple)) else names
        row(b, -w / 2 + 0.05, w / 2 - 0.05, y, 0.02, rng, g)
    return m.merge(b, at, rot)


def pegboard(m, w, h, at, rng, names):
    """Board of hanging tools, `at` the middle of its back."""
    b = Mesh()
    b.box(G, (w, h, 0.02), (0, 0, 0.01), bevel=0.004, color="#8C6A45")
    y = h / 2 - 0.08
    while y > -h / 2 + 0.3:
        x = -w / 2 + 0.06
        while x < w / 2 - 0.06:
            opts = [n for n in names if ITEMS[n][0] + x < w / 2]
            if not opts:
                break
            nm = opts[rng.integers(len(opts))]
            ww, cs, _ = ITEMS[nm]
            for _ in range(1 if ww > 0.17 else int(rng.integers(2, 4))):
                if x + ww > w / 2 - 0.02:
                    break
                b.merge(made(nm, cs[rng.integers(len(cs))]), (x + ww / 2, y - 0.02, 0.03))
                b.rod("steel_dark", (x + ww / 2, y - 0.012, 0.02), (x + ww / 2, y - 0.012, 0.055), 0.004, 5)
                x += ww
            x += 0.03
        y -= 0.5 if h > 1.0 else 0.4
    return m.merge(b, at)


def string_of(m, name, at, n, rng, color=None):
    """Onions, garlic or peppers plaited on a string hung from `at`."""
    x, y, z = at
    m.rod(G, (x, y - 0.4 - 0.045 * n, z), (x, y, z), 0.004, 4, color="#8C683A")
    for k in range(n):
        a = k * 2.4
        q = np.array([x + 0.03 * math.cos(a), y - 0.35 - k * 0.045, z + 0.03 * math.sin(a)])
        if name == "pepper":
            d = np.array([0.5 * math.cos(a), -1.0, 0.5 * math.sin(a)]) * 0.075
            m.tube(G, [q, q + d * 0.5 + [0.012 * math.cos(a), 0, 0.012 * math.sin(a)], q + d], 0.011, 6, "#A3281A")
            m.rod(G, q + [0, 0.02, 0], q, 0.005, 4, color="#4E7A35")
        else:
            m.merge(made(name, color or ITEMS[name][1][0]), q, rx(150) @ ry(60 * k), 0.8)


SHELF = {"noodles": [["pot", "kettle", "carton"], ["bowls", "plates", "jar"], ["bottle", "jar", "tin"], ["packet", "tin", "bottle"]],
         "tea": [["carton", "kettle"], ["teapot", "cup"], ["caddy", "jar"], ["caddy", "packet"]],
         "spice": [["sack"], ["jar", "tin"], ["jar", "bottle"], ["jar", "packet", "tin"]],
         "bread": [["loaf"], ["loaf", "bun"], ["bun", "loaf"], ["jar", "packet"]],
         "pans": [["pot"], ["kettle", "pot"], ["plates", "bowls", "cup"], ["teapot", "kettle", "cup"]],
         "lamps": [["battery", "carton"], ["reel", "battery"], ["lantern", "desk_lamp"], ["bulb_box", "lantern"]],
         "tools": [["toolbox", "paint_tin"], ["paint_tin", "drill"], ["carton", "tin", "reel"], ["paint_tin", "carton"]],
         "scales": [["carton", "toolbox"], ["dial_scale", "clock"], ["balance", "weights"], ["clock", "dial_scale"]],
         "cloth": [["folded"], ["folded"], ["bolt"], ["spool", "folded", "boots"]],
         "med": [["med_box", "gloves"], ["pills", "flask", "med_box"], ["bandages", "med_box"], ["flask", "pills"]]}


def pan(m, at, r=0.12, mat="steel_dark"):
    """Frying pan hung by its handle, `at` the hook."""
    x, y, z = at
    m.box(mat, (0.024, 0.19, 0.008), (x, y - 0.095, z), bevel=0.003)
    m.lathe(mat, [(0, 0), (r * 0.82, 0), (r, 0.042), (r * 0.97, 0.042), (r * 0.8, 0.006), (0, 0.006)], (x, y - 0.18 - r, z), rx(90), 18)


def counter(m, theme, cw, rng, oh, depth):
    """What stands on the counter (its top is y 1.01, z -0.55 to 0.15) and hangs under the lintel."""
    Y, X = 1.01, cw / 2 - 0.05
    hang = lambda x: (x, oh, -0.5)
    if theme == "noodles":
        m.box("steel", (1.0, 0.09, 0.5), (-X + 0.55, Y + 0.045, -0.25), bevel=0.01)   # the stove
        for x in np.linspace(-X + 0.2, -X + 0.9, 5):
            m.cyl("black", 0.02, 0.022, (x, Y + 0.045, 0.0), rx(90), 12)
            m.box(G, (0.004, 0.016, 0.002), (x, Y + 0.052, 0.023), bevel=0, color=CREAM)
        for i, x in enumerate((-X + 0.3, -X + 0.8)):
            torus(m, "steel_dark", 0.1, 0.01, (x, Y + 0.095, -0.25), I3, 16, 5)
            m.lathe("steel", [(0.14, Y + 0.1), (0.155, Y + 0.11), (0.155, Y + 0.33), (0.162, Y + 0.335), (0.15, Y + 0.33), (0.15, Y + 0.28)], (x, 0, -0.25), seg=22)
            m.lathe(G, [(0.15, Y + 0.28), (0, Y + 0.28)], (x, 0, -0.25), seg=20, color="#8A5426" if i else "#C9A66A")
            for s in (-1, 1):
                m.tube("steel_dark", [(x + s * 0.152, Y + 0.27, -0.29), (x + s * 0.19, Y + 0.275, -0.28), (x + s * 0.19, Y + 0.275, -0.22), (x + s * 0.152, Y + 0.27, -0.21)], 0.007, 6)
            m.rod("steel_bright", (x + 0.03, Y + 0.28, -0.2), (x + 0.15, Y + 0.52, -0.12), 0.006, 6)   # ladle
        for i, x in enumerate(np.arange(-X + 1.45, X - 0.5, 0.52)):
            noodle_bowl(m, (x, Y, 0.0), i + 3)
        for i, x in enumerate((X - 0.62, X - 0.53, X - 0.44)):
            place(m, "bottle", (x, Y, -0.38), color=ITEMS["bottle"][1][i])
        m.lathe(G, [(0, 0), (0.035, 0), (0.038, 0.1), (0.034, 0.1), (0.032, 0.02)], (X - 0.25, Y, -0.1), seg=12, color="#3E5F78")
        for k in range(9):
            a = k * 0.7
            m.rod(G, (X - 0.25 + 0.012 * math.cos(a), Y + 0.02, -0.1 + 0.012 * math.sin(a)), (X - 0.25 + 0.035 * math.cos(a), Y + 0.23, -0.1 + 0.035 * math.sin(a)), 0.003, 4, color="#A57F55")
        for x in np.linspace(-X + 1.6, X - 0.3, 3):
            string_of(m, "pepper", hang(x), 11, rng)
    elif theme == "tea":
        for i, x in enumerate(np.arange(-X + 0.25, X - 0.7, 0.36)):
            place(m, "teapot", (x, Y, -0.12 - 0.12 * (i % 2)), 20 - 40 * (i % 2), ITEMS["teapot"][1][i % 5])
            for k in (0, 1):
                place(m, "cup", (x + 0.02 + 0.1 * k, Y, 0.07), 40 * k, ITEMS["cup"][1][i % 4])
        place(m, "dial_scale", (X - 0.3, Y, -0.2), color="#3F6B58")
        tag(m, (-X + 0.62, Y + 0.1, 0.12), "4"), tag(m, (-X + 1.7, Y + 0.1, 0.12), "7")
        for i, x in enumerate(np.linspace(-X + 0.4, X - 0.4, 4)):  # bundles of drying leaves
            x, y, z = hang(x)
            m.rod(G, (x, y - 0.3, z), (x, y, z), 0.003, 4, color="#8C683A")
            for k in range(14):
                a = k * 2.4
                m.box("foliage", (0.02, 0.24, 0.002), (x + 0.03 * math.cos(a), y - 0.4, z + 0.03 * math.sin(a)), ry(math.degrees(a)) @ rx(13), bevel=0, color=0.7 + 0.3 * rng.random())
    elif theme == "spice":
        n = int((2 * X - 0.5) / 0.35)
        for i in range(n):  # wooden bins of ground spice heaped to a point
            x, c = -X + 0.2 + 0.35 * i, ["#A33A1E", "#C98A1E", "#6B5A2A", "#D9C27A", "#7A2E1C", "#E8E2D4", "#8A9A4A", "#B5602F"][i % 8]
            for s in (-1, 1):
                plank(m, "timber", (0.32, 0.11, 0.014), (x, Y + 0.055, -0.08 + s * 0.16), seed=i)
                plank(m, "timber", (0.014, 0.11, 0.32), (x + s * 0.153, Y + 0.055, -0.08), seed=i + 1)
            def heap(u, v, x=x, i=i):  # level at the boards, heaped to a soft point off the middle, with the dip a scoop left
                a, b = 2 * u - 1, 2 * v - 1
                r = math.hypot(a - 0.12 * math.sin(i * 2.1), b)
                y = 0.115 * math.exp(-2.6 * r * r) * (1 - a ** 6) * (1 - b ** 6) + 0.006 * math.sin(9 * a + i) * math.sin(8 * b + 2 * i) * (1 - a * a) * (1 - b * b)
                y -= 0.035 * math.exp(-14 * ((a + 0.45) ** 2 + (b - 0.45) ** 2))
                return (x + 0.146 * a, Y + 0.075 + y, -0.08 - 0.153 * b)
            m.sheet(G, heap, 14, 14, c, both=False)
            tag(m, (x, Y + 0.12, 0.1), str(2 + (i * 5) % 9))
        place(m, "balance", (X - 0.27, Y, -0.12))
        for i, x in enumerate(np.linspace(-X + 0.35, X - 0.35, 4)):
            string_of(m, ["pepper", "onion"][i % 2], hang(x), 11 if i % 2 == 0 else 9, rng, "#E6DCC6" if i == 3 else None)
    elif theme == "bread":
        for i, x in enumerate(np.arange(-X + 0.35, X - 0.5, 0.62)):
            basket(m, (x, Y, -0.1), 0.54, 0.4, 0.09)
            k = i % 3
            if k == 0:
                for q in range(5):
                    m.merge(made("baguette", "#C48F4C" if q % 2 else "#B87C3C"), (x - 0.18 + 0.09 * q, Y + 0.055, -0.1), ry(4 * q - 8) @ rx(9), 0.72)
            elif k == 1:
                for q in range(11):
                    place(m, "bun", (x - 0.17 + 0.115 * (q % 4) + (0.05 if q > 7 else 0), Y + 0.045 + (0.055 if q > 7 else 0), -0.2 + 0.12 * (q // 4) - (0.18 if q > 7 else 0)), 40 * q, ITEMS["bun"][1][q % 3])
            else:
                for q in range(3):
                    place(m, "loaf", (x - 0.13 + 0.13 * q, Y + 0.045 + 0.03 * (q % 2), -0.1 + 0.05 * (q % 2)), 50 * q, ITEMS["loaf"][1][q])
            tag(m, (x + 0.12, Y + 0.17, 0.13), str(3 + 2 * k))
        place(m, "dial_scale", (X - 0.2, Y, -0.2), color="#A8392B")
    elif theme == "pans":
        for i, x in enumerate(np.arange(-X + 0.2, X - 0.1, 0.38)):
            pan(m, (x, oh - 0.22, -0.45), 0.1 + 0.03 * (i % 3), ["steel_dark", "steel", "rust"][i % 3])
        m.rod("steel_dark", (-X, oh - 0.22, -0.45), (X, oh - 0.22, -0.45), 0.01, 6)
        x = -X + 0.2
        for i, k in enumerate(("pot", "plates", "kettle", "bowls", "pot", "teapot", "kettle", "plates")):
            if x < X - 0.1:
                place(m, k, (x, Y, -0.18 + 0.1 * (i % 2)), 25 * (i % 3) - 25, ITEMS[k][1][i % len(ITEMS[k][1])])
            x += ITEMS[k][0] + 0.12
        tag(m, (-X + 0.42, Y + 0.1, 0.12), "12"), tag(m, (0.3, Y + 0.1, 0.12), "8")
    elif theme == "lamps":
        for i, x in enumerate(np.arange(-X + 0.2, X - 0.1, 0.42)):
            k = ["lantern_lit", "reel", "desk_lamp", "battery"][i % 4]
            place(m, k, (x, Y, -0.12 - 0.1 * (i % 2)), 15 - 30 * (i % 2), ITEMS[k][1][i % len(ITEMS[k][1])])
        for i, x in enumerate(np.arange(-X + 0.3, X - 0.1, 0.62)):  # lanterns for sale hung on hooks
            place(m, "lantern_lit" if i % 2 else "lantern", (x, oh - 0.52 - 0.08 * (i % 2), -0.42), 25 * i, ITEMS["lantern"][1][i % 4])
            m.rod("black", (x, oh - 0.235 - 0.08 * (i % 2), -0.42), (x, oh, -0.42), 0.003, 4)
        for i, x in enumerate((-X + 0.62, 0.15, X - 0.6)):
            place(m, "coil", (x, oh - 0.12, -0.3), 0, ITEMS["coil"][1][(i + 1) % 4])
    elif theme == "tools":
        x = -X + 0.3
        for i, k in enumerate(("toolbox", "drill", "paint_tin", "paint_tin", "reel", "drill", "toolbox")):
            if x < X - 0.2:
                place(m, k, (x, Y, -0.22), 12 - 24 * (i % 2), ITEMS[k][1][i % len(ITEMS[k][1])])
            x += ITEMS[k][0] + 0.18
        for i, x in enumerate(np.arange(-X + 0.35, X - 0.2, 0.55)):  # laid out along the front edge
            m.merge(made(["wrench", "hammer", "pliers", "driver"][i % 4], ITEMS[["wrench", "hammer", "pliers", "driver"][i % 4]][1][0]), (x, Y + 0.002, 0.0), rx(-90) @ rz(70 + 12 * i))
        for i, x in enumerate((-X + 0.4, 0.0, X - 0.4)):
            place(m, "coil", (x, oh - 0.1, -0.4), 0, ITEMS["coil"][1][i])
    elif theme == "scales":
        x = -X + 0.28
        for i, k in enumerate(("balance", "dial_scale", "weights", "balance", "clock", "dial_scale", "weights")):
            if x < X - 0.15:
                place(m, k, (x, Y, -0.15 - 0.08 * (i % 2)), 10 - 20 * (i % 2), ITEMS[k][1][i % len(ITEMS[k][1])])
            x += ITEMS[k][0] + 0.13
        for i, x in enumerate((-X + 0.6, X - 0.6)):  # hanging spring scales
            m.rod("steel", (x, oh - 0.2, -0.4), (x, oh, -0.4), 0.004, 4)
            m.cyl(G, 0.11, 0.05, (x, oh - 0.31, -0.425), rx(90), 18, color="#3F6B58")
            dial(m, 0.09, (x, oh - 0.31, -0.375), needle=20)
            for a in range(3):
                m.rod("steel", (x, oh - 0.42, -0.4), (x + 0.13 * math.cos(2.1 * a + 0.5), oh - 0.72, -0.4 + 0.13 * math.sin(2.1 * a + 0.5)), 0.0025, 4)
            m.lathe("steel_bright", [(0, 0), (0.07, 0.004), (0.14, 0.04), (0.135, 0.04), (0.07, 0.01), (0, 0.006)], (x, oh - 0.76, -0.4), seg=18)
    elif theme == "cloth":
        place(m, "sewing_machine", (-X + 0.4, Y, -0.2), 12)
        for i in range(4):
            m.merge(made("bolt", BRIGHT[(i * 3 + 1) % 8]), (0.0 + 0.4, Y + 0.115 * (i // 3) if i == 3 else Y, -0.32 + 0.125 * i if i < 3 else -0.2), ry(90), (1, 1, 2.0))
        place(m, "folded", (X - 0.3, Y, -0.2), -8, BRIGHT[1])
        for k in range(6):
            place(m, "spool", (-X + 0.75 + 0.07 * (k % 3), Y, -0.02 + 0.08 * (k // 3)), 0, BRIGHT[k])
        for i, x in enumerate(np.linspace(-X + 0.6, X - 0.5, 3)):
            place(m, "jacket", (x, oh - 0.12, -0.55), 25 - 25 * i, ITEMS["jacket"][1][i], 0.95)
        m.rod("steel_dark", (-X, oh - 0.075, -0.53), (X, oh - 0.075, -0.53), 0.01, 6)


TRADES = {}   # shops with a layout of their own: theme -> function(mesh, cw, depth, oh, rng)


def fit_out(m, theme, cw, depth, oh, rng):
    """Shelves, counter goods and hanging goods for a shop opening `cw` wide."""
    if theme in TRADES:
        return TRADES[theme](m, cw, depth, oh, rng)
    n = max(1, round(cw / 1.9))
    names = SHELF[theme]
    for i in range(n):
        sw, x = cw / n - 0.04, -cw / 2 + cw / n * (i + 0.5)
        if theme == "tools":
            shelves(m, sw, (x, 0, -depth + 0.2), rng, names[:2], 2, 1.25)
            pegboard(m, sw - 0.06, 1.15, (x, 1.9, -depth + 0.005), rng, ["hammer", "wrench", "saw", "driver", "pliers"])
        else:
            shelves(m, sw, (x, 0, -depth + 0.2), rng, names)
    for s in (-1, 1):
        shelves(m, depth - 0.95, (s * (cw / 2 - 0.03), 0, -depth / 2 - 0.1), rng, names, rot=ry(-90 * s))
    counter(m, theme, cw, rng, oh, depth)
