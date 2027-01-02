"""What the buildings on the south side of Scale Street share: walls with windows and doorways in them, rails, benches, lamps and signs.

Each building is drawn in its own axes, as somebody in the street sees it: z = 0 is the edge of the street and +Z looks out over it,
+X is to the viewer's right, and heights are the site's own. `Lot` turns that half round and puts it where it stands.
"""
import math

import numpy as np

from ...print import sheet as paper
from ..kit.mesh import I3, rx, ry, rz, text_width
from ..kits.harrow import OLD, YEL
from ..kits.props_stackhouse import Mesh   # the light one: few triangles for small things and for letters
from ..vantry import goods as VG
from .layout import F

HALF = ry(180)
BASE = -0.45           # how far walls and floors go down, below the bare land
DARK = "#2A2C2E"


class Lot:
    """Puts things drawn in a building's own axes in the town. (cx, cz) is where its x = 0 meets the street."""

    def __init__(self, p, part, cx, cz):
        self.p, self.part, self.o = p, part, np.array([cx, 0.0, cz], float)

    def at(self, x, y, z):
        return self.o + [-x, y, -z]

    def put(self, piece, x, z, yaw=0.0, y=F, **k):
        self.p.put(piece, self.at(x, y, z), yaw + 180, **k)
        return self

    def mesh(self, name, m, **k):
        self.p.own_mesh(f"{self.part}_{name}", Mesh().merge(m, self.o, HALF), **k)

    def door(self, name, leaf, x, z, slide, seconds=0.9, y=F, use=0.7):
        """A leaf that slides `slide` metres to the right. `use` is how far before the wall it is worked from."""
        self.p.moving(f"door_{self.part}_{name}", "door", leaf, self.at(x, y, z), (-slide, 0, 0), seconds, yaw=180, radius=2.2, use_at=self.at(x, y, z + use))

    def point(self, name, x, z, label, yaw=0.0, radius=1.8, y=F, kind="terminal"):
        """Where somebody stands to use a thing. yaw 0 looks away from the street."""
        self.p.point(name, kind, self.at(x, y, z), radius, yaw=yaw + 180, label=label)

    def light(self, x, y, z, color, energy, reach, far=60, aim=None, **k):
        if aim is not None:
            k["aim"] = HALF @ np.asarray(aim, float)
        self.p.light(self.at(x, y, z), color, energy, reach, far=far, **k)

    def room(self, n, x0, x1, z0, z1, h, name=None, kind="interior", y=F):
        self.p.volume(name or f"interior_{self.part}_{n}", kind, self.at((x0 + x1) / 2, y + h / 2, (z0 + z1) / 2), (x1 - x0, h, z1 - z0))

    def probe(self, x0, x1, z0, z1, h, ambient="#8A7C68", energy=0.5):
        self.p.probe(self.at((x0 + x1) / 2, F + h / 2, (z0 + z1) / 2), (x1 - x0, h, z1 - z0), ambient, energy)

    def view(self, name, at, look, fov=75):
        self.p.view(f"{self.part}_{name}", self.at(*at), self.at(*look), fov)


# ---------------------------------------------------------------- walls
def _spans(a, b, holes, lo, hi):
    """Lengths of a..b that no hole crosses between the heights lo and hi."""
    out, at = [], a
    for h in sorted(holes):
        if h[2] < hi and h[3] > lo:
            if h[0] > at:
                out.append((at, h[0]))
            at = max(at, h[1])
    if b > at:
        out.append((at, b))
    return out


def wall(m, a, b, top, holes=(), t=0.3, out=("wall_panel_dark", 0.75), inn=("white_panel", 0.8), y0=BASE, ribs=0.0, rib=None, dado=None, trim=("steel_dark", 1.0), sill=True):
    """A wall from a to b, each (x, z). Going right (+X) its outside looks to +Z, going back (-Z) to +X, and so on round a building.

    `holes` are (from, to, low, high, what) measured along it; what is "glass", "frost",
    "bars" (glass behind bars), "open" or "door". `ribs` is the gap between upright battens outside. `dado` is (material, colour, height) inside. Holes may not share a length of wall.
    """
    a, b = np.asarray(a, float), np.asarray(b, float)
    L = float(np.hypot(*(b - a)))
    w = Mesh()
    for (mat, c), z0, z1, side in ((out, 0.0, t / 2, "-z"), (inn, -t / 2, 0.0, "+z")):
        for x0, x1 in _spans(0, L, holes, -99, 99):
            w.slab(mat, x0, x1, y0, top, z0, z1, skip=side, color=c)
        for x0, x1, lo, hi, what in holes:
            if lo > y0:
                w.slab(mat, x0, x1, y0, lo - (0.02 if what in ("open", "door") else 0), z0, z1, skip=side, color=c)
            if hi < top:
                w.slab(mat, x0, x1, hi, top, z0, z1, skip=side, color=c)
    for x0, x1 in _spans(0, L, holes, -99, 99):
        w.collide((x1 - x0, top - y0, t), ((x0 + x1) / 2, (top + y0) / 2, 0))
    for x0, x1, lo, hi, what in holes:
        if lo - 0.02 > y0:
            d = 0.02 if what in ("open", "door") else 0
            w.collide((x1 - x0, lo - d - y0, t), ((x0 + x1) / 2, (lo - d + y0) / 2, 0))
        if hi < top:
            w.collide((x1 - x0, top - hi, t), ((x0 + x1) / 2, (top + hi) / 2, 0))
        opening(w, x0, x1, lo, hi, what, t, trim, sill)
    if ribs:
        mat, c = rib or out
        n = max(1, round(L / ribs))
        for i in range(n + 1):
            x = min(max(L * i / n, 0.05), L - 0.05)
            at = y0
            for q in sorted((h for h in holes if h[0] - 0.14 < x < h[1] + 0.14), key=lambda h: h[2]):
                if q[2] - 0.12 > at:
                    w.slab(mat, x - 0.04, x + 0.04, at, q[2] - 0.12, t / 2, t / 2 + 0.05, skip="-z", color=c)
                at = q[3] + 0.12
            w.slab(mat, x - 0.04, x + 0.04, at, top, t / 2, t / 2 + 0.05, skip="-z", color=c)
    if dado:
        mat, c, h = dado
        for x0, x1 in _spans(0, L, holes, F, F + h):
            w.slab(mat, x0, x1, F, F + h, -t / 2 - 0.012, -t / 2, skip="+z", color=c)
            w.slab("steel_dark", x0, x1, F + h, F + h + 0.05, -t / 2 - 0.03, -t / 2, skip="+z")
            w.slab("steel_dark", x0, x1, F, F + 0.1, -t / 2 - 0.022, -t / 2 - 0.012, skip="+z")
    d = (b - a) / L
    m.merge(w, (a[0], 0, a[1]), ry(math.degrees(math.atan2(-d[1], d[0]))))
    return m


def opening(w, x0, x1, lo, hi, what, t, trim, sill):
    """Frame, glass or bars of a hole in a wall that stands along X."""
    mat, c = trim
    d, mid, wide = t + 0.08, (x0 + x1) / 2, x1 - x0
    for x in (x0 - 0.03, x1 + 0.03):
        w.box(mat, (0.1, hi - lo, d), (x, (lo + hi) / 2, 0), bevel=0, color=c)
    w.box(mat, (wide + 0.16, 0.1, d), (mid, hi + 0.03, 0), bevel=0, color=c)
    if what in ("open", "door"):
        w.slab("steel_dark", x0 + 0.02, x1 - 0.02, F - 0.06, F + 0.006, -d / 2, d / 2, bevel=0)
        return
    w.box(mat, (wide + 0.16, 0.08, d + (0.1 if sill else 0)), (mid, lo - 0.02, 0), bevel=0, color=c)
    w.box("glass_hall" if what != "frost" else "glass", (wide, hi - lo, 0.03), (mid, (lo + hi) / 2, 0), bevel=0)
    n = max(1, round(wide / 1.3))
    for i in range(1, n):
        w.box(mat, (0.05, hi - lo, 0.1), (x0 + wide * i / n, (lo + hi) / 2, 0), bevel=0, color=c)
    if what == "frost":  # the lower part is painted over from inside
        w.slab("paint_white", x0, x1, lo, lo + (hi - lo) * 0.55, -0.025, -0.0155, bevel=0, color=0.85)
    if what == "bars":
        for i in range(1, round(wide / 0.16)):
            x = x0 + wide * i / round(wide / 0.16)
            w.rod("steel_dark", (x, lo, t / 2 - 0.03), (x, hi, t / 2 - 0.03), 0.012, seg=6, caps=False)
        for y in (lo + (hi - lo) / 3, lo + (hi - lo) * 2 / 3):
            w.box("steel_dark", (wide, 0.04, 0.014), (mid, y, t / 2 - 0.03), bevel=0)
    w.collide((wide, hi - lo, 0.12), (mid, (lo + hi) / 2, 0))


def floor(m, x0, x1, z0, z1, mat, color=1.0, y=F, seams=0.0, seam="steel_dark"):
    """A floor on its mass of concrete. `seams` draws thin joints that far apart."""
    m.slab("concrete", x0, x1, BASE, y - 0.03, z0, z1, bevel=0, color=0.5, skip="-y")
    m.slab(mat, x0, x1, y - 0.03, y, z0, z1, skip="-y", color=color)
    if seams:
        for i in range(1, round((x1 - x0) / seams)):
            m.slab(seam, x0 + seams * i - 0.008, x0 + seams * i + 0.008, y, y + 0.006, z0, z1, skip="-y", color=0.8)
        for i in range(1, round((z1 - z0) / seams)):
            m.slab(seam, x0, x1, y, y + 0.006, z0 + seams * i - 0.008, z0 + seams * i + 0.008, skip="-y", color=0.8)
    m.collide((x1 - x0, y - BASE, z1 - z0), ((x0 + x1) / 2, (y + BASE) / 2, (z0 + z1) / 2))


def step(m, x0, x1, z0, z1, h=0.15, mat="concrete"):
    """One step up from the street, with a worn yellow edge."""
    m.slab(mat, x0, x1, -0.05, h, z0, z1, color=0.7, bevel=0.01)
    m.slab("yellow", x0 + 0.01, x1 - 0.01, h, h + 0.005, z1 - 0.1, z1 - 0.015, skip="-y", color=OLD)
    m.collide((x1 - x0, h + 0.25, z1 - z0), ((x0 + x1) / 2, h / 2 - 0.125, (z0 + z1) / 2))


def coping(m, x0, x1, z0, z1, y, mat="steel_dark", color=0.9, w=0.42, h=0.1):
    """Cap along the tops of four outer walls whose middles these are."""
    for a, b, c, d in ((x0 - w / 2, x1 + w / 2, z1 - w / 2, z1 + w / 2), (x0 - w / 2, x1 + w / 2, z0 - w / 2, z0 + w / 2),
                       (x0 - w / 2, x0 + w / 2, z0 + w / 2, z1 - w / 2), (x1 - w / 2, x1 + w / 2, z0 + w / 2, z1 - w / 2)):
        m.slab(mat, a, b, y, y + h, c, d, bevel=0, color=color)


def handrail(m, pts, h=1.05, every=1.6):
    """Yellow pipe rail along floor points (x, y, z), with posts and a middle bar. It is solid."""
    pts = [np.asarray(q, float) for q in pts]
    for a, b in zip(pts, pts[1:]):
        L = np.linalg.norm(b - a)
        n = max(1, round(L / every))
        for i in range(n + 1):
            q = a + (b - a) * i / n
            m.box("yellow", (0.05, h, 0.05), q + [0, h / 2, 0], bevel=0, color=OLD)
        for y in (h * 0.5, h):
            m.rod("yellow", a + [0, y, 0], b + [0, y, 0], 0.024, seg=7, color=YEL)
        d = (b - a) / L
        m.collide((np.hypot(d[0], d[2]) * L + 0.06, h, 0.1), (a + b) / 2 + [0, h / 2, 0], ry(math.degrees(math.atan2(-d[2], d[0]))))


# ---------------------------------------------------------------- signs and lamps
def board(m, text, size, at, rot=I3, paint=("black", 1.0), ink=("yellow", YEL), wide=0.0, pad=0.5, depth=0.08, track=0.12, frame=None, mat_depth=0.015):
    """Name board: its back lies at `at`, which is the middle of it. Returns its width and height."""
    w, h = max(wide, text_width(text, size, track=track) + 2 * pad * size), size * (1 + 2 * pad)
    q = Mesh()
    q.box(paint[0], (w, h, depth), (0, 0, depth / 2), bevel=0.01, color=paint[1])
    if frame:
        for s in (-1, 1):
            q.box(frame, (w + 0.08, 0.05, depth + 0.03), (0, s * h / 2, (depth + 0.03) / 2), bevel=0)
            q.box(frame, (0.05, h, depth + 0.03), (s * w / 2, 0, (depth + 0.03) / 2), bevel=0)
    q.text(ink[0], text, size, (0, -size / 2, depth), depth=mat_depth, color=ink[1], track=track)
    m.merge(q, at, rot)
    return w, h


def notice(m, lines, at, rot=I3, size=0.05, paper="#E9E2CF", ink=VG.INK, head=None, wide=0.0):
    """A card of plain lines on a wall, pinned at its corners. `head` is a colour for the first line's band."""
    w = max([wide] + [text_width(s, size) + size * 1.6 for s in lines])
    h = size * (1.75 * len(lines) + 0.9)
    q = Mesh()
    q.box(VG.G, (w, h, 0.006), (0, 0, 0.003), bevel=0, color=paper)
    if head:
        VG.card(q, w, size * 2.0, (0, h / 2 - size, 0.0066), color=head)
    for i, s in enumerate(lines):
        q.text(VG.G, s, size, (0, h / 2 - size * (1.5 + 1.75 * i), 0.0075), depth=0, color=paper if head and i == 0 else ink)
    for x in (-1, 1):
        q.cyl("steel", 0.008, 0.006, (x * (w / 2 - 0.018), h / 2 - 0.016, 0.006), rx(90), seg=6)
    m.merge(q, at, rot)


def gooseneck(m, at, rot=I3, reach=0.5, bulb="lamp_warm"):
    """Shop lamp on a bent arm: `at` is on the wall, the shade hangs `reach` out before it."""
    q = Mesh()
    q.cyl("steel_dark", 0.05, 0.03, (0, 0, 0), rx(90), seg=10)
    q.tube("steel_dark", [(0, 0, 0), (0, 0.1, 0.1), (0, 0.16, reach * 0.55), (0, 0.1, reach * 0.95), (0, 0.02, reach)], 0.014, seg=6)
    q.lathe("green", [(0.17, -0.09), (0.155, -0.05), (0.07, 0.0), (0.03, 0.03), (0, 0.03)], (0, 0, reach), seg=14, crease=60)
    q.lathe("white", [(0.03, 0.0), (0.07, -0.012), (0.15, -0.058), (0.168, -0.09)][::-1], (0, 0, reach), seg=14, color=0.9, crease=60)
    q.lathe("white", [(0.168, -0.09), (0.15, -0.058), (0.07, -0.012), (0, -0.004)], (0, 0, reach), seg=14, color=0.9, crease=60)
    q.sphere(bulb, 0.04, (0, -0.06, reach), seg=8, rings=5)
    m.merge(q, at, rot)


def tray_lamp(m, x, y, z, w=1.3, along=0, mat="lamp_warm", drop=0.0, glow=0.55):
    """Strip lamp under a ceiling at y, hung `drop` below it on two rods. along: 0 for X, 90 for Z."""
    q = Mesh()
    q.box("steel_dark", (w, 0.06, 0.2), (0, -drop - 0.03, 0), bevel=0.008)
    q.box(mat, (w - 0.1, 0.02, 0.13), (0, -drop - 0.066, 0), bevel=0, color=glow)
    if drop:
        for s in (-1, 1):
            q.rod("steel_dark", (s * w * 0.35, -drop, 0), (s * w * 0.35, 0, 0), 0.007, seg=5, caps=False)
    m.merge(q, (x, y, z), ry(along))


def pendant(m, at, drop, r=0.2, shade="green", bulb="lamp_warm"):
    """Enamel shade on a cord from `at`."""
    x, y, z = at
    y -= drop
    m.rod("rubber", (x, y + 0.1, z), (x, y + drop, z), 0.006, seg=5, caps=False)
    m.lathe(shade, [(r, 0), (r * 0.94, 0.03), (r * 0.4, 0.1), (0.035, 0.14), (0, 0.15)], (x, y, z), seg=12, crease=60)
    m.lathe("white", [(r, 0), (r * 0.9, 0.022), (r * 0.36, 0.09), (0, 0.1)], (x, y, z), seg=12, color=0.9, crease=60)
    m.sphere(bulb, 0.045, (x, y + 0.03, z), seg=6, rings=4)


# ---------------------------------------------------------------- things to sit on and work at
def bench(m, at, yaw=0.0, w=2.0, seat=("timber", 0.9), back=True, mended=False):
    """Slatted bench on steel legs, front to +Z. `mended` has one odd slat and a turn of tape."""
    q = Mesh()
    for i in range(3):
        q.box("timber_pale" if mended and i == 1 else seat[0], (w, 0.035, 0.125), (0, 0.45, 0.14 - 0.14 * i), bevel=0.006, color=seat[1])
    if back:
        for y in (0.68, 0.83):
            q.box(seat[0], (w, 0.11, 0.03), (0, y, -0.23 - 0.05 * (y - 0.68) / 0.15), rx(-9), bevel=0.006, color=seat[1])
    for s in (-1, 1):
        x = s * (w / 2 - 0.22)
        q.box("steel_dark", (0.05, 0.04, 0.44), (x, 0.413, 0), bevel=0)
        for z in (-0.18, 0.18):
            q.box("steel_dark", (0.05, 0.4, 0.05), (x, 0.2, z), bevel=0)
        q.box("steel_dark", (0.05, 0.03, 0.46), (x, 0.015, 0), bevel=0)
        if back:
            q.beam("steel_dark", (x, 0.42, -0.2), (x, 0.9, -0.3), 0.045, 0.025)
    if mended:
        q.box("plastic", (0.09, 0.041, 0.131), (w * 0.2, 0.45, 0.14), bevel=0, color="#8C8F92")
    q.collide((w, 0.47, 0.44), (0, 0.235, 0))
    if back:
        q.collide((w, 0.5, 0.1), (0, 0.68, -0.27))
    m.merge(q, at, ry(yaw))


def cabinet(m, at, yaw=0.0, w=1.0, h=0.9, d=0.45, mat=("white_panel", 0.85), top=("steel", 0.8), cols=2, drawers=0, solid=True):
    """Cupboard with its back at z = 0 and doors, or rows of drawers, to +Z."""
    q = Mesh()
    q.box("black", (w - 0.06, 0.08, d - 0.08), (0, 0.04, d / 2 - 0.02), bevel=0)
    q.slab(mat[0], -w / 2, w / 2, 0.08, h - 0.035, 0, d - 0.02, bevel=0, color=mat[1])
    q.slab(top[0], -w / 2 - 0.015, w / 2 + 0.015, h - 0.035, h, 0, d + 0.015, bevel=0.004, color=top[1])
    cw, rows = w / cols, max(1, drawers)
    rh = (h - 0.13) / rows
    for i in range(cols):
        for j in range(rows):
            x, y = -w / 2 + cw * (i + 0.5), 0.09 + rh * (j + 0.5)
            q.box(mat[0], (cw - 0.02, rh - 0.02, 0.018), (x, y, d - 0.011), bevel=0.004, color=np.multiply(mat[1], 1.08))
            if drawers:
                q.box("steel_bright", (min(0.16, cw * 0.4), 0.014, 0.022), (x, y + rh * 0.16, d + 0.008), bevel=0)
            else:
                q.box("steel_bright", (0.014, 0.13, 0.022), (x + (cw / 2 - 0.06) * (1 if i % 2 == 0 else -1), y + rh * 0.2, d + 0.008), bevel=0)
    if solid:
        q.collide((w, h, d), (0, h / 2, d / 2))
    m.merge(q, at, ry(yaw))


def counter(m, x0, x1, z, h=1.02, d=0.66, front=("timber", 0.8), top=("steel", 0.8), n=None, base=F):
    """Counter along X with its front to +Z: panels between posts over a dark kick, and a thick top. z is its middle."""
    w, c = x1 - x0, (x0 + x1) / 2
    m.slab("black", x0 + 0.05, x1 - 0.05, base, base + 0.1, z - d / 2 + 0.06, z + d / 2 - 0.08, bevel=0)
    m.slab(front[0], x0, x1, base + 0.1, base + h - 0.05, z - d / 2 + 0.04, z + d / 2 - 0.05, bevel=0, color=front[1])
    m.box(top[0], (w + 0.1, 0.05, d + 0.04), (c, base + h - 0.025, z), bevel=0.01, color=top[1])
    k = n or max(1, round(w / 0.8))
    for i in range(k + 1):
        x = x0 + w * i / k
        m.box("steel_dark", (0.05, h - 0.15, 0.03), (min(max(x, x0 + 0.025), x1 - 0.025), base + 0.1 + (h - 0.15) / 2, z + d / 2 - 0.036), bevel=0)
    m.box("steel_dark", (w, 0.05, 0.028), (c, base + 0.135, z + d / 2 - 0.037), bevel=0)
    for s in (-1, 1):  # the ends of a long one are measured from the middle of each piece
        m.collide((w / 2 + 0.05, h, d + 0.04), (c + s * (w / 4 + 0.025), base + h / 2, z))


def till(m, at, yaw=0.0):
    """Small till: keys and a dark screen for the seller at -Z, a price window for the buyer at +Z."""
    q = Mesh()
    q.box("steel_dark", (0.36, 0.1, 0.34), (0, 0.05, 0), bevel=0.012)
    q.box("blue_grey", (0.34, 0.16, 0.14), (0, 0.17, 0.08), rx(12), bevel=0.012)
    q.box("glass_dark", (0.22, 0.06, 0.004), (0, 0.2, 0.158), rx(12), bevel=0)
    for i in range(5):
        for j in range(3):
            q.box(VG.G, (0.034, 0.014, 0.028), (-0.1 + 0.05 * i, 0.106, -0.13 + 0.045 * j), bevel=0, color="#EFE6D0" if i < 4 else "#A8392B")
    m.merge(q, at, ry(yaw))


def heater(m, at, yaw=0.0, w=1.2):
    """Ribbed radiator on a wall, back at z = 0, with its pipe down to the floor."""
    q = Mesh()
    n = round(w / 0.09)
    for i in range(n):
        q.box("white", (0.06, 0.56, 0.1), (-w / 2 + w * (i + 0.5) / n, 0.42, 0.09), bevel=0.015, color=0.75)
    for y in (0.2, 0.64):
        q.rod("white", (-w / 2, y, 0.09), (w / 2, y, 0.09), 0.025, seg=8, color=0.7)
    q.tube("steel", [(w / 2, 0.2, 0.09), (w / 2 + 0.07, 0.2, 0.09), (w / 2 + 0.07, 0.0, 0.09)], 0.016, seg=7)
    q.collide((w, 0.72, 0.16), (0, 0.36, 0.08))
    m.merge(q, at, ry(yaw))


def plank_door(mat, color, w=1.7, h=2.38, glass=0.9, words=None, sheet=None, ink="paint_white"):
    """Sliding leaf, the same on both sides, with a window in its upper half `glass` metres high."""
    d = Mesh()
    y0, y1 = h - 0.28 - glass, h - 0.28
    for a, b, lo, hi in ((-w / 2, w / 2, 0, y0), (-w / 2, w / 2, y1, h), (-w / 2, -w / 2 + 0.24, y0, y1), (w / 2 - 0.24, w / 2, y0, y1)):
        d.slab(mat, a, b, lo, hi, -0.03, 0.03, bevel=0, color=color)
    d.box("glass_hall", (w - 0.48, glass, 0.014), (0, (y0 + y1) / 2, 0), bevel=0)
    for f in (0, 180):
        q = Mesh()
        q.box("steel_dark", (w - 0.02, 0.22, 0.012), (0, 0.13, 0.034), bevel=0)
        q.box("steel_bright", (0.03, 0.42, 0.03), (-w / 2 + 0.12 if f else w / 2 - 0.12, 1.1, 0.06), bevel=0.006)
        for y in (0.92, 1.28):
            q.box("steel_bright", (0.03, 0.03, 0.04), (-w / 2 + 0.12 if f else w / 2 - 0.12, y, 0.045), bevel=0)
        for s, y in ((w - 0.44, y0), (w - 0.44, y1)):
            q.box("steel_dark", (s, 0.04, 0.012), (0, y, 0.034), bevel=0)
        if words and f == 0:
            q.text(ink, words, 0.075, (0, y0 - 0.16, 0.031), depth=0.002, track=0.05)
        d.merge(q, (0, 0, 0), ry(f))
    d.collide((w, h, 0.09), (0, h / 2, 0))
    return d


def track(m, x0, x1, y, z):
    """The rail a sliding door hangs from, under its dusty cover."""
    m.slab("steel_dark", x0, x1, y, y + 0.14, z - 0.06, z + 0.06, bevel=0.01)



# ---------------------------------------------------------------- lighter stock
def lite(q, cell, **by):
    """The same shape with corners closer than `cell` joined, for things nobody sees from near by. `by` gives some materials a cell of their own.
    Boxes to walk into stay as they are."""
    m = Mesh()
    m.merge(q)
    m.parts = {}
    for mat, ps in q.parts.items():
        k = np.cumsum([0] + [len(p[0]) for p in ps])
        P, N, U, C = (np.concatenate([p[i] for p in ps]) for i in range(4))
        I = np.concatenate([p[4] + o for p, o in zip(ps, k)])
        _, at = np.unique(np.round(P / by.get(mat, cell)).astype(int), axis=0, return_inverse=True)
        at = at.ravel()
        num = np.bincount(at)
        mid = np.column_stack([np.bincount(at, P[:, i]) / num for i in range(3)])
        t = at[I]
        I = I[(t[:, 0] != t[:, 1]) & (t[:, 1] != t[:, 2]) & (t[:, 0] != t[:, 2])]
        key = np.column_stack([at, np.round(N * 1.5).astype(int), np.round(C * 60).astype(int)])
        _, first, new = np.unique(key, axis=0, return_index=True, return_inverse=True)
        I = np.unique(new.ravel()[I], axis=0)
        if len(I):
            m.add(mat, mid[at[first]], N[first], U[first], I, C[first])
    return m


COUNT = {"carton": 8, "packet": 8, "med": 4}      # how many of each art/print/sets/goods.json has


def _box(m, w, h, d, c, kind):
    """A box or packet with its printed label, as large as its face allows. Each colour has a label of its own."""
    sheet = f"{kind}_{sum(bytes(c, 'ascii')) % COUNT[kind]}"
    m.box(VG.G, (w, h, d), (0, h / 2, 0), bevel=0, color=c, skip="-y")
    a, b = paper.size("goods", sheet)
    VG.label(m, sheet, min(h * 0.8, w * 0.84 * b / a), (0, h * 0.5, d / 2 + 0.002))


def _rounds(m, c):
    """A box of cartridges, with what is in it across the front."""
    m.box(VG.G, (0.12, 0.075, 0.08), (0, 0.0375, 0), bevel=0, color=c, skip="-y")
    m.text(VG.G, {"#A8392B": "SLUGS", "#3F6B58": "9 MM", "#C98A2E": "FLARES", "#3E5F78": "7 MM"}.get(c, "SHOT"), 0.024, (0, 0.028, 0.0415), depth=0, color="#EDE6D2")


def _round(m, r, h, c, lid):
    m.lathe(VG.G, [(r, 0), (r, h * 0.82), (r * 0.8, h * 0.84)], seg=8, color=c)
    m.lathe(VG.G, [(r * 0.86, h * 0.82), (r * 0.86, h), (0, h)], seg=8, color=lid)


def _cloth(m, c):
    for i in range(3):
        m.box("cloth", (0.3 - 0.012 * (i % 2), 0.036, 0.24), (0.006 * (i - 1), 0.018 + 0.038 * i, 0), bevel=0, color=c if i != 1 else "#8C8377", skip="-y")


STOCK = {      # name -> (width, colours, drawing)
    "box": (0.2, ("#C98A2E", "#8C6A3E", "#B08A58"), lambda m, c: _box(m, 0.19, 0.14, 0.15, c, "carton")),
    "packet": (0.1, ("#A8392B", "#3F6B58", "#D8C9A4", "#3E5F78", "#C98A2E"), lambda m, c: _box(m, 0.095, 0.15, 0.06, c, "packet")),
    "med": (0.16, ("#F2F0EA", "#DCE6E2"), lambda m, c: _box(m, 0.14, 0.085, 0.07, c, "med")),
    "rounds": (0.13, ("#A8392B", "#3F6B58", "#C98A2E", "#3E5F78", "#3A332C"), lambda m, c: _rounds(m, c)),
    "jar": (0.11, ("#B5602F", "#6B7A3A", "#A8392B", "#C9A24A"), lambda m, c: _round(m, 0.045, 0.14, c, "#D8D2C4")),
    "flask": (0.12, ("#5A3216", "#6A4320"), lambda m, c: _round(m, 0.046, 0.18, c, "#2B2622")),
    "tin": (0.19, ("#3E5F78", "#A8392B", "#D8D6D0", "#3F6B58"), lambda m, c: _round(m, 0.085, 0.19, c, "#9A9C9C")),
    "folded": (0.34, ("#4C5A66", "#8C6A3E", "#5F6B4A", "#7A3B2C", "#B8923A"), _cloth),
}


def row(m, x0, x1, y, z, g, names):
    """Runs of two to six of one thing in one colour along a shelf, seen from +Z."""
    x, last = x0, None
    while x < x1 - 0.1:
        can = [n for n in names if (n != last or len(names) == 1) and STOCK[n][0] <= x1 - x]
        if not can:
            break
        last = can[g.integers(len(can))]
        w, colors, draw = STOCK[last]
        q = Mesh()
        draw(q, colors[g.integers(len(colors))])
        for _ in range(int(g.integers(2, 4) if w > 0.15 else g.integers(3, 7))):
            if x + w > x1:
                break
            m.merge(q, (x + w / 2, y, z), ry(8 * (g.random() - 0.5)))
            x += w + 0.012 * g.random()
        x += 0.04 + 0.06 * g.random()
