"""What the three Patchwork Union ships share: donor paint, brush lettering, lattice, box rooms, furniture.

Nothing here is new to the kit; it is the Patchwork way of using it. Magpie and Commons import it from here.
"""
import math
import zlib
import numpy as np
from shipkit import Mesh, T, chain, detail, fine, prims as P, rot
from shipkit.mats import BLACK, BRASS, COPPER, DARK, GREY, RED, STEEL, YELLOW, pal

ORANGE, GREEN, CREAM, GREYP = "#B5693A", "#6F7F5C", "#D7CDBA", "#A6A29A"
BLUE, TEAL, OCHRE, RUST, SOOT, SLATE = "#4C6478", "#4F6F66", "#B8923A", "#8A4630", "#3B3A37", "#6F7274"
# each donor: colours and how common they are
DONORS = {
    "mixed":  ((CREAM, .27), (GREYP, .22), (ORANGE, .15), (GREEN, .13), (OCHRE, .08), (BLUE, .05), (TEAL, .05), (SOOT, .05)),
    "cream":  ((CREAM, .82), (GREYP, .08), (TEAL, .05), (ORANGE, .05)),
    "orange": ((ORANGE, .78), (RUST, .08), (OCHRE, .08), (CREAM, .06)),
    "green":  ((GREEN, .82), (TEAL, .08), (CREAM, .07), (SOOT, .03)),
    "grey":   ((GREYP, .74), ("#8F8E88", .16), (CREAM, .05), (ORANGE, .05)),
    "yellow": ((OCHRE, .84), ("#8F8E88", .08), (RUST, .08)),
    "blue":   ((BLUE, .86), (SLATE, .07), (ORANGE, .07)),
    "slate":  ((SLATE, .85), ("#8C8E90", .10), (ORANGE, .05)),
    "bone":   (("#D2CCBD", .80), ("#9C5C38", .14), (CREAM, .06)),
    "soot":   ((SOOT, .80), ("#4A4744", .15), (RUST, .05)),
}
PAL = {k: pal(v[0][0], .6) for k, v in DONORS.items()}


# ---------------------------------------------------------------- paint
def mosaic(reg, a0, b0, a1, b1, cell_a, cell_b, donor, rng, rivet=True, patches=.18, seam=1.5):
    """Fill a rectangle with plates of uneven size from one donor, then rivet odd patches over them."""
    cols, p = zip(*DONORS[donor])
    p = np.array(p)/sum(p)

    def cuts(lo, hi, cell):
        n = max(1, int(round((hi-lo)/cell)))
        e = np.linspace(lo, hi, n+1)
        e[1:-1] += rng.uniform(-.28, .28, n-1)*(hi-lo)/n
        return e

    def plate(x0, y0, x1, y1, c, lift=0.0):
        reg.rect(x0, y0, x1, y1, c, rough=float(np.clip(rng.normal(.58, .08), .35, .85)))
        t = float(rng.normal(0, .06))
        reg.rect(x0, y0, x1, y1, "#FFFFFF" if t > 0 else "#2E2923", alpha=min(abs(t), .15))
        if lift:
            reg.rect(x0, y0, x1, y1, height=lift)
        reg.seam([(x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0)], seam, .75, 4-lift)
        if rivet:
            da, db = 6*(reg.a[1]-reg.a[0])/reg.w, 6*(reg.b[1]-reg.b[0])/reg.h
            for q0, q1 in (((x0, y0+db), (x1, y0+db)), ((x0, y1-db), (x1, y1-db)), ((x0+da, y0), (x0+da, y1))):
                reg.rivets(q0, q1, 17, 1.3)
    ea = cuts(a0, a1, cell_a)
    for x0, x1 in zip(ea, ea[1:]):
        eb = cuts(b0, b1, cell_b)
        for y0, y1 in zip(eb, eb[1:]):
            plate(x0, y0, x1, y1, cols[rng.choice(len(cols), p=p)])
    odd, po = zip(*DONORS["mixed"])
    for _ in range(int(patches*(a1-a0)*(b1-b0)/cell_a/cell_b)):
        w, h = cell_a*rng.uniform(.25, .6), cell_b*rng.uniform(.25, .6)
        x, y = rng.uniform(a0, max(a0, a1-w)), rng.uniform(b0, max(b0, b1-h))
        plate(x, y, x+w, y+h, odd[rng.choice(len(odd), p=np.array(po)/sum(po))], 3)


# brush letters on a 4 x 6 grid, one list of strokes each
_G = {
    "A": "00-26-40 12-32", "B": "00-06-26-35-34-23-03 23-32-41-30-00", "C": "45-36-16-05-01-10-30-41", "D": "00-06-26-44-42-20-00",
    "E": "46-06-00-40 03-33", "F": "46-06-00 03-33", "G": "45-36-16-05-01-10-30-41-43-23", "H": "00-06 40-46 03-43",
    "I": "20-26", "J": "36-31-20-10-01", "K": "00-06 46-03-40", "L": "06-00-40", "M": "00-06-22-46-40", "N": "00-06-40-46",
    "O": "10-01-05-16-36-45-41-30-10", "P": "00-06-36-45-44-33-03", "Q": "10-01-05-16-36-45-41-30-10 22-40", "R": "00-06-36-45-44-33-03 23-40",
    "S": "45-36-16-05-04-13-33-42-41-30-10-01", "T": "06-46 26-20", "U": "06-01-10-30-41-46", "V": "06-20-46", "W": "06-10-24-30-46",
    "X": "00-46 06-40", "Y": "06-23-46 23-20", "Z": "06-46-00-40", "0": "10-01-05-16-36-45-41-30-10", "1": "15-26-20", "2": "05-16-36-45-44-00-40",
    "3": "05-16-36-45-44-33-13 33-42-41-30-10-01", "4": "30-36-02-42", "5": "46-06-03-33-42-41-30-10-01", "7": "06-46-10", "-": "13-33", "&": "40-05-16-25-01-10-20-42", " ": "",
}


def brush(reg, text, a, b, high, color, wide=None, seed=3, turn=False, mirror=False, weight=.15):
    """Hand-painted lettering centred on (a, b). high and wide are in the region's b and a units per letter.
    turn: upside down, for the port side of a hull. mirror: back to front, for a face whose picture is flipped."""
    rng = np.random.default_rng(seed)
    wide = wide or high*.62
    n = len(text)
    px = high/(reg.b[1]-reg.b[0])*reg.h*weight
    for i, ch in enumerate(text):
        k = rng.uniform(.9, 1.1)
        ox, oy, lean = (i-n/2)*wide*1.22+wide*.11, rng.uniform(-.05, .05)*high, rng.uniform(-.05, .05)
        for stroke in _G[ch].split():
            pts = [(int(q[0])/4, int(q[1])/6-.5) for q in stroke.split("-")]
            pts = [(ox+(x*k+lean*y)*wide+rng.uniform(-.02, .02)*wide, oy+y*high*k) for x, y in pts]
            if turn:
                pts = [(-x, -y) for x, y in pts]
            if mirror:
                pts = [(-x, y) for x, y in pts]
            pts = [(a+x, b+y) for x, y in pts]
            reg.line(pts, px, color, rough=.45, alpha=.94)
            for q in (pts[0], pts[-1]):
                reg.dot(*q, px*.98, color=color, rough=.45, alpha=.9)
    # drips, because it was done standing on a crate
    for _ in range(max(1, n//4)):
        x = a+rng.uniform(-n/2, n/2)*wide
        s = 1 if turn else -1
        reg.line([(x, b+s*high*.35), (x, b+s*high*rng.uniform(.6, .85))], px*.25, color, alpha=.6)


class Sheets:
    """Flat painted sheets in metres that any box, quad or drum can be cut from."""

    def __init__(self, atlas, px_per_m, rng):
        self.at, self.k, self.rng, self.reg = atlas, px_per_m, rng, {}

    def add(self, name, w, h, cell=(1.2, .9), donor=None, patches=.12, dirt=30):
        r = self.at.region(int(w*self.k), int(h*self.k), (0, w), (0, h))
        mosaic(r, 0, 0, w, h, *cell, donor or name, self.rng, patches=patches)
        r.streaks(0, h*.1, w, h, dirt, h*.3, along="b", alpha=.22)
        r.chips(0, 0, w, h, dirt)
        self.reg[name] = r
        return r

    def sign(self, name, text, w, h, back=CREAM, ink=RUST, k=None, size=.62):
        r = self.at.region(int(w*(k or self.k)), int(h*(k or self.k)), (0, w), (0, h))
        r.fill(back, rough=.6)
        r.streaks(0, 0, w, h, 8, h*.4, along="b", alpha=.25)
        wide = min(h*size*.62, w*.9/len(text)/1.22)
        brush(r, text, w/2, h/2, h*size, ink, wide, seed=len(text))
        self.reg[name] = r
        return r

    def plate(self, name, w=None, h=None):
        """The whole sheet as a quad on the XZ plane, facing -Y, centred."""
        r = self.reg[name]
        w, h = w or r.a[1], h or r.b[1]
        uv = [r.uv(a, b) for a, b in ((0, 0), (r.a[1], 0), (r.a[1], r.b[1]), (0, r.b[1]))]
        return Mesh().add([(-w/2, 0, -h/2), (w/2, 0, -h/2), (w/2, 0, h/2), (-w/2, 0, h/2)], [(0, 1, 2, 3)], "paint", uv)

    def quad(self, name, p0, p1, p2, p3):
        """Counter-clockwise from outside. p0 to p1 runs along the sheet."""
        r = self.reg[name]
        W, H = r.a[1], r.b[1]
        p = [np.asarray(q, float) for q in (p0, p1, p2, p3)]
        ln = max(np.linalg.norm(p[1]-p[0]), np.linalg.norm(p[2]-p[3]))
        ht = max(np.linalg.norm(p[3]-p[0]), np.linalg.norm(p[2]-p[1]))
        sd = zlib.crc32(repr([[round(float(c), 2) for c in q] for q in p]).encode())
        fw, fh = min(ln, W), min(ht, H)
        u, v = (sd % 997)/997*(W-fw), (sd//997 % 991)/991*(H-fh)
        uv = [r.uv(*q) for q in ((u, v), (u+fw, v), (u+fw, v+fh), (u, v+fh))]
        return Mesh().add(p, [(0, 1, 2, 3)], "paint", uv)

    def box(self, name, sx, sy, sz, at=(0, 0, 0), skip=""):
        """Painted box centred on at. skip: faces to leave out, any of 'xXyYzZ' (small is minus)."""
        x, y, z = sx/2, sy/2, sz/2
        c = lambda a, b, d: (at[0]+a*x, at[1]+b*y, at[2]+d*z)
        f = {"X": ((1, -1, -1), (1, 1, -1), (1, 1, 1), (1, -1, 1)), "x": ((-1, 1, -1), (-1, -1, -1), (-1, -1, 1), (-1, 1, 1)),
             "y": ((-1, -1, -1), (1, -1, -1), (1, -1, 1), (-1, -1, 1)), "Y": ((1, 1, -1), (-1, 1, -1), (-1, 1, 1), (1, 1, 1)),
             "Z": ((-1, -1, 1), (1, -1, 1), (1, 1, 1), (-1, 1, 1)), "z": ((-1, 1, -1), (1, 1, -1), (1, -1, -1), (-1, -1, -1))}
        m = Mesh()
        for k, q in f.items():
            if k not in skip:
                m.join(self.quad(name, *(c(*e) for e in q)))
        return m

    def drum(self, name, profile, n=24, cap0=False, cap1=False):
        """A painted lathe along +Z."""
        r = self.reg[name]
        z = np.array([q for _, q in profile])
        d = np.r_[0, np.cumsum(np.hypot(np.diff([q for q, _ in profile]), np.diff(z)))]
        R = max(q for q, _ in profile)
        fu, fv = min(1, r.a[1]/(2*math.pi*R)), min(1, r.b[1]/d[-1])
        return P.lathe(profile, "paint", n, cap0, cap1, uv=lambda i, t: r.uv(t*2*math.pi*R*fu, d[i]*fv))

    def prism(self, name, outline, y0, y1, ends=True):
        """An (x, z) outline, counter-clockwise seen from -Y, pushed along Y. Sheds and roofs."""
        n, m = len(outline), Mesh()
        for k in range(n):
            (ax, az), (bx, bz) = outline[k], outline[(k+1) % n]
            m.join(self.quad(name, (ax, y1, az), (ax, y0, az), (bx, y0, bz), (bx, y1, bz)))
        if ends:
            r = self.reg[name]
            x0, z0 = min(a for a, _ in outline), min(b for _, b in outline)
            k = min(1, r.a[1]/(max(a for a, _ in outline)-x0), r.b[1]/(max(b for _, b in outline)-z0))
            uv = [r.uv((a-x0)*k, (b-z0)*k) for a, b in outline]
            m.add([(a, y0, b) for a, b in outline], [tuple(range(n))], "paint", uv)
            m.add([(a, y1, b) for a, b in outline], [tuple(range(n))[::-1]], "paint", [uv[::-1]])
        return m


# ---------------------------------------------------------------- structure
def lattice(a, b, w, h=None, bays=6, mat=YELLOW, r=.05, taper=1.0, up=(0, 0, 1)):
    """Welded square truss from a to b. taper: size at b compared with a."""
    h = h or w
    a, b = np.asarray(a, float), np.asarray(b, float)
    d = (b-a)/np.linalg.norm(b-a)
    x = np.cross(d, up)
    x /= np.linalg.norm(x)
    z = np.cross(x, d)
    bays = max(2, bays//(1, 2, 3)[detail()])

    def ring(t):
        k = 1+(taper-1)*t
        return [a+(b-a)*t+x*sx*w/2*k+z*sz*h/2*k for sx, sz in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    rs = [ring(i/bays) for i in range(bays+1)]
    m = Mesh()
    n = 6 if fine() else 4
    for c in range(4):
        m.join(P.tube([rs[0][c], rs[-1][c]], r, mat, n))
    if detail() == 2:
        return m
    for i in range(bays):
        for c in range(4):
            e = (c+1) % 4
            p, q = (rs[i][c], rs[i+1][e]) if (i+c) % 2 else (rs[i][e], rs[i+1][c])
            m.join(P.tube([p, q], r*.6, mat, 5))
            if fine():
                m.join(P.tube([rs[i][c], rs[i][e]], r*.6, mat, 5))
    return m


def glazed(p00, p10, p11, p01, skin, border=(.1, .1, .1, .1), inner="lining", bars=0, frame=YELLOW, thick=.06, glass="glass", room=None):
    """A flat wall panel with a window in it. Corners counter-clockwise from outside, bottom left first.
    skin(p0, p1, p2, p3) makes the painted quads. border: left, right, bottom, top as shares.
    room: mesh for the inner faces. Give ship.inside, so that room lamps light them."""
    P4 = [np.asarray(p, float) for p in (p00, p10, p11, p01)]
    nrm = np.cross(P4[1]-P4[0], P4[3]-P4[0])
    nrm /= np.linalg.norm(nrm)
    at = lambda u, v, o=0: (1-u)*(1-v)*P4[0]+u*(1-v)*P4[1]+u*v*P4[2]+(1-u)*v*P4[3]-nrm*o
    l, r, b, t = border[0], 1-border[1], border[2], 1-border[3]
    m = Mesh()
    for u0, v0, u1, v1 in ((0, 0, 1, b), (0, t, 1, 1), (0, b, l, t), (r, b, 1, t)):
        if u1-u0 > 1e-4 and v1-v0 > 1e-4:
            m.join(skin(at(u0, v0), at(u1, v0), at(u1, v1), at(u0, v1)))
            (m if room is None else room).add([at(u0, v0, thick), at(u1, v0, thick), at(u1, v1, thick), at(u0, v1, thick)], [(3, 2, 1, 0)], inner)
    g = [at(l, b, thick*.5), at(r, b, thick*.5), at(r, t, thick*.5), at(l, t, thick*.5)]
    m.add(g, [(0, 1, 2, 3)], glass)
    if detail() < 2:
        rr = min(.05, .035*max(1, np.linalg.norm(P4[3]-P4[0])/2))
        c = [at(l, b), at(r, b), at(r, t), at(l, t)]
        for k in range(4):
            m.join(P.rod(c[k], c[(k+1) % 4], rr, frame, 6))
        for k in range(bars):
            u = l+(r-l)*(k+1)/(bars+1)
            m.join(P.rod(at(u, b), at(u, t), rr*.8, frame, 6))
    return m


def porthole(r=.2, glass="glass"):
    """Round window looking along +Z."""
    m = P.lathe([(r*1.35, 0), (r*1.35, .05), (r*1.05, .07), (r, .02)], STEEL, 20)
    m.join(P.lathe([(r, .02), (0, .025)], glass, 20))
    if fine():
        for k in range(8):
            a = k*math.pi/4
            m.join(P.cyl(.012, .012, DARK, 6).at(r*1.2*math.cos(a), r*1.2*math.sin(a), .06))
    return m


def tyre(r=.42, w=.24):
    """Old tyre used as a fender, axle along Z."""
    p = [(r*.55, 0), (r*.9, 0), (r, w*.25), (r, w*.75), (r*.9, w), (r*.55, w)]
    m = P.lathe(p, "rubber", 18)
    return m.join(P.lathe([(r*.55, 0), (r*.5, w*.5), (r*.55, w)], "rubber", 18).flipped())


def winch(w=.7, r=.24, frame=YELLOW):
    """Cable drum, axle along X, standing on z = 0."""
    m = P.cyl(r*.75, w, "bare", 18).turned("y", 90).at(-w/2, 0, r*1.25)
    for x in (-w/2, w/2):
        m.join(P.cyl(r*1.15, .04, DARK, 18).turned("y", 90).at(x-.02, 0, r*1.25))
        m.join(P.box(.07, r*1.6, r*1.6, frame, .01, (x*1.14, 0, r*.8)))
    if fine():
        for k in range(9):
            m.join(P.lathe([(r*.75, -.03), (r*.82, 0), (r*.75, .03)], STEEL, 14).turned("y", 90).at((k-4)*w*.095, 0, r*1.25))
    return m.join(P.box(.28, .34, .3, RED, .03, (w/2+.24, 0, r*1.25)))


def hook(drop=.6):
    """Hook block hanging from the origin."""
    m = P.rod((0, 0, 0), (0, 0, -drop), .015, STEEL, 6)
    m.join(P.box(.2, .12, .3, RED, .03, (0, 0, -drop-.15)))
    return m.join(P.tube([(0, 0, -drop-.3), (0, 0, -drop-.42), (.12, 0, -drop-.52), (.06, 0, -drop-.66), (-.09, 0, -drop-.6)], .03, STEEL, 8, .06))


def claw(s=1.0):
    """Four-finger salvage grab, hanging from the origin."""
    m = P.cyl(.22*s, .35*s, RED, 14).at(z=-.35*s)
    for k in range(4):
        f = P.tube([(.16*s, 0, -.3*s), (.55*s, 0, -.55*s), (.5*s, 0, -1.0*s), (.12*s, 0, -1.3*s)], .07*s, pal(RUST, .7, .3), 6, .2*s)
        m.join(f.turned("z", 45+90*k))
    return m


# ---------------------------------------------------------------- box rooms
def panel(o, u, v, W, H, holes, mat):
    """Flat sheet from corner o along unit vectors u and v, facing u x v, with rectangular holes (u0, u1, v0, v1)."""
    m = Mesh()
    us = sorted({0.0, W, *(min(W, max(0, e)) for h in holes for e in h[:2])})
    o, u, v = (np.asarray(q, float) for q in (o, u, v))
    for a, b in zip(us, us[1:]):
        if b-a < 1e-4:
            continue
        cut = sorted((max(0, h[2]), min(H, h[3])) for h in holes if h[0] < (a+b)/2 < h[1])
        z = 0.0
        for c, d in cut+[(H, H)]:
            if c-z > 1e-4:
                m.add([o+u*a+v*z, o+u*b+v*z, o+u*b+v*c, o+u*a+v*c], [(0, 1, 2, 3)], mat)
            z = max(z, d)
    return m


STYLE = {   # leaf, stripe, frame: one per donor, so no two doors on a ship match
    "dray": (pal("#D9D6CF", .5), pal("#1F4A38"), pal("#E4DDD2", .5)), "harrow": (pal("#B8923A", .55), BLACK, pal("#8F8E88", .55)),
    "ostrell": (pal("#6A7268", .6), pal("#C2622D"), pal("#55595B", .5)), "reef": (pal("#CFC8B8", .7), COPPER, COPPER),
    "calloway": ("wood", BRASS, BRASS), "volt": (pal("#232222", .4), pal("#6E1212"), pal("#3A3938", .4)),
    "patch": (pal(ORANGE, .65), pal(CREAM), YELLOW), "blue": (pal(BLUE, .6), pal(ORANGE), "bare"),
}


class Deck:
    """Rooms that are plain boxes: donor cabins welded into the ship. Rooms do not touch; the gap between
    two of them is the wall, and door leaves slide inside it."""

    def __init__(self, ship, gap=.16):
        self.ship, self.gap, self.rooms, self.holes = ship, gap, {}, {}

    def room(self, name, label, x, y, z, deck=0, wall="lining", floor="deck", ceil="lining"):
        self.rooms[name] = (x, y, z, wall, floor, ceil)
        self.holes[name] = {k: [] for k in ("+x", "-x", "+y", "-y", "floor", "ceil")}
        self.ship.room(name, label, (x[0], y[0], z[0]), (x[1], y[1], z[1]), deck)

    def cut(self, room, wall, c0, c1, z0, z1):
        """Opening. Walls: along the wall, then heights. floor and ceil: x0, x1, y0, y1."""
        self.holes[room][wall].append((c0, c1, z0, z1))

    def door(self, name, a, b, axis, at, c, z, w=.95, h=2.02, style="dray", slide=1, leaf=True, airtight=True, port=True):
        """Between room a (lower side) and room b (upper side) of the plane axis = at. c: middle along the wall."""
        s, tag = self.ship, axis
        self.cut(a, "+"+tag, c-w/2, c+w/2, z, z+h)
        self.cut(b, "-"+tag, c-w/2, c+w/2, z, z+h)
        pos = (at, c, z) if axis == "x" else (c, at, z)
        turn = 90 if axis == "x" else 0
        mat, stripe, frame = STYLE[style]
        s.inside.join(P.door_frame(w, h, self.gap+.08, frame, .1).turned("z", turn), T(*pos))
        s.inside.join(P.box(w, self.gap+.02, .02, "grate", 0, (0, 0, .002)).turned("z", turn), T(*pos))
        if fine():                                          # the welded collar that joins two donors
            for d in (-1, 1):
                y = d*(self.gap/2+.03)
                pts = [(-w/2-.13, y, .04), (-w/2-.13, y, h+.13), (w/2+.13, y, h+.13), (w/2+.13, y, .04)]
                s.inside.join(P.tube(pts, .035, YELLOW if style != "harrow" else pal(RUST), 6, .06).turned("z", turn), T(*pos))
        if leaf:
            part = s.part(name, pos, where="inside")
            part.join(P.door_leaf(w-.01, h-.01, mat, stripe, .06, port).turned("z", turn))
            s.moves(part, name, slide=slide*(w+.03), axis="y" if axis == "x" else "x")
            s.door(name, pos, (w, h), (a, b), airtight)
            size = (.06, w, h) if axis == "x" else (w, .06, h)
            s.solid((pos[0], pos[1], z+h/2), size, door=name)

    def build(self, thick=None):
        s, t = self.ship, thick or self.gap/2
        for name, ((x0, x1), (y0, y1), (z0, z1), wall, floor, ceil) in self.rooms.items():
            H, m = self.holes[name], s.inside
            W, L, h = x1-x0, y1-y0, z1-z0
            m.join(panel((x0, y0, z0), (1, 0, 0), (0, 1, 0), W, L, [(a-x0, b-x0, c-y0, d-y0) for a, b, c, d in H["floor"]], floor))
            m.join(panel((x0, y1, z1), (1, 0, 0), (0, -1, 0), W, L, [(a-x0, b-x0, y1-d, y1-c) for a, b, c, d in H["ceil"]], ceil))
            up = (0, 0, 1)
            m.join(panel((x0, y0, z0), (0, 1, 0), up, L, h, [(a-y0, b-y0, c-z0, d-z0) for a, b, c, d in H["-x"]], wall))
            m.join(panel((x1, y1, z0), (0, -1, 0), up, L, h, [(y1-b, y1-a, c-z0, d-z0) for a, b, c, d in H["+x"]], wall))
            m.join(panel((x1, y0, z0), (-1, 0, 0), up, W, h, [(x1-b, x1-a, c-z0, d-z0) for a, b, c, d in H["-y"]], wall))
            m.join(panel((x0, y1, z0), (1, 0, 0), up, W, h, [(a-x0, b-x0, c-z0, d-z0) for a, b, c, d in H["+y"]], wall))
            for key, plane, lo, hi in (("-x", x0-t/2, y0, y1), ("+x", x1+t/2, y0, y1), ("-y", y0-t/2, x0, x1), ("+y", y1+t/2, x0, x1)):
                e = sorted({lo, hi, *(min(hi, max(lo, q)) for o in H[key] for q in o[:2])})
                for a, b in zip(e, e[1:]):
                    if b-a < .02:
                        continue
                    z = z0
                    for c, d in sorted((o[2], o[3]) for o in H[key] if o[0] < (a+b)/2 < o[1])+[(z1, z1)]:
                        if c-z > .02:
                            mid = ((a+b)/2, (z+c)/2)
                            if key[1] == "x":
                                s.solid((plane, *mid), (t, b-a, c-z))
                            else:
                                s.solid((mid[0], plane, mid[1]), (b-a, t, c-z))
                        z = max(z, d)
            self._slab(x0, x1, y0, y1, z0-.06, H["floor"], "floor")
            # doorway sills, so nobody drops into the gap
            for key in ("+x", "+y"):
                for a, b, c, d in H[key]:
                    if abs(c-z0) < .01:
                        g = self.gap
                        if key == "+x":
                            s.solid((x1+g/2, (a+b)/2, z0-.06), (g, b-a, .12), kind="floor")
                        else:
                            s.solid(((a+b)/2, y1+g/2, z0-.06), (b-a, g, .12), kind="floor")

    def _slab(self, x0, x1, y0, y1, z, holes, kind):
        e = sorted({x0, x1, *(q for h in holes for q in h[:2])})
        for a, b in zip(e, e[1:]):
            y = y0
            for c, d in sorted(h[2:] for h in holes if h[0] < (a+b)/2 < h[1])+[(y1, y1)]:
                if c-y > .02:
                    self.ship.solid(((a+b)/2, (y+c)/2, z), (b-a, c-y, .12), kind=kind)
                y = max(y, d)


def seal(ship, hull, s0, s1, z, mat="lining", skip=()):
    """Strip behind the joint where a curved wall meets a floor or ceiling, so no daylight shows. skip: (s0, s1) at doors."""
    edges = [s0]+[e for h in sorted(skip) for e in h[:2]]+[s1]
    for a, b in zip(edges[::2], edges[1::2]):
        for port in (False, True):
            qs = sorted(hull.q_at((a+b)/2, z+d, port) for d in (-.32, .16))
            ship.inside.join(hull.skin(hull.lines(.6, (), a, b), list(np.linspace(*qs, 5)), mat, None, out=-.1).flipped())


def put(ship, mesh, x, y, z, turn=0, solid=None, kind="furniture"):
    """Stand a thing on the floor inside, turned about Z, with its box (width, depth, height)."""
    ship.inside.join(mesh, chain(T(x, y, z), rot("z", turn)))
    if solid:
        ship.solid((x, y, z+solid[2]/2), solid, rot("z", turn), kind)


def stair(ship, foot, top, width, side=YELLOW, rails=True, where=None, group=None, hollow=True):
    """Open stair between two floor points that differ in x or y only (and in z). Each tread is a box to walk on."""
    f, t = np.asarray(foot, float), np.asarray(top, float)
    rise, run = t[2]-f[2], float(np.hypot(*(t-f)[:2]))
    n = max(2, math.ceil(rise/(.22 if rise < .8*run else .17)))       # steep stairs need lower steps to be walkable
    ang = math.degrees(math.atan2(-(t-f)[0], (t-f)[1]))
    m = P.steps(rise, run, width, n, side=side, rails=rails)
    (where or ship.inside).join(m, chain(T(*f), rot("z", ang)))
    d = (t-f)[:2]/run
    for i in range(n):
        c = f[:2]+d*run*(i+.5)/n
        size = (width, run/n*1.05, .06) if abs(d[1]) > .5 else (run/n*1.05, width, .06)
        ship.solid((c[0], c[1], f[2]+rise*(i+1)/n-.03), size, kind="ramp", door=group, when="open")
    return n


def airstair(ship, name, sill, ground, width, run, group, start=.35, rail=.6, wire=YELLOW):
    """Steps in a starboard doorway that swing down, then slide out to twice the length. sill: (x, y, floor height).
    People walk up slopes of 45 degrees at most, so run must be no shorter than the drop."""
    x, y, z = sill
    rise = z-ground
    k = math.ceil(rise/2/.17)                                # low steps: two of them ahead still count as a step up, not a wall
    turn = 180-math.degrees(math.atan2(run, rise))+2
    # stowed, the top step stands .26 m further in than it does when open, clear of the door leaf: that fixes the pivot
    c, s = math.cos(math.radians(turn)), math.sin(math.radians(turn))
    px, pz = np.linalg.solve([[1-c, s], [-s, 1-c]], [-.26, .06])
    up = ship.part(name, (x+px, y, z+pz), where="outside")
    lo = ship.part(name+"_lower", (x+run/2, y, z-rise/2), where="outside", parent=name)
    for part, dx, dz, w in ((up, -px, -pz, width), (lo, 0, 0, width-.1)):
        m = P.steps(rise/2, run/2, w, k, rails=False).at(0, -run/2, -rise/2).turned("z", 90)     # climbs inboard to its pivot
        if fine():
            for sg in (-1, 1):                               # wire handrail
                q = [(.02, sg*w/2, 0), (.02, sg*w/2, rail), (run/2-.02, sg*w/2, rail-rise/2), (run/2-.02, sg*w/2, -rise/2)]
                m.join(P.tube(q, .015, wire, 6, .05))
        part.join(m.at(dx, 0, dz))
    span = 1-start
    ship.moves(up, group, turn=turn, axis="y", start=start, end=start+.65*span, rest=1)
    ship.moves(lo, group, slide=math.hypot(run, rise)/2, axis=(run, 0, -rise), start=start+.5*span, end=1, rest=1)
    n = 2*k
    for i in range(n):
        ship.solid((x+run*(n-i-.5)/n, y, ground+rise*(i+1)/n-.03), (run/n+.03, width-.1*(i < k), .06), kind="ramp", door=group, when="open")


# ---------------------------------------------------------------- things in rooms
def console(w=1.2, mat=GREY, screens=2, seed=1):
    """Desk standing on z = 0, faced from -Y. Knobs and lamps; the game's own screens go on separately."""
    rng = np.random.default_rng(seed)
    m = P.box(w, .42, .72, mat, .02, (0, .2, .36))
    top = chain(T(0, .12, .74), rot("x", 28))
    m.join(P.box(w, .5, .06, DARK, .015).moved(top))
    if fine():
        cols = (RED, pal(CREAM), YELLOW, "lightamber", "lightgreen", BLACK)
        for i in range(int(w*13)):
            c = cols[rng.integers(len(cols))]
            k = P.cyl(.012, .025, c, 8) if rng.random() < .6 else P.box(.02, .03, .03, c, .004, (0, 0, .015))
            m.join(k.moved(chain(top, T(rng.uniform(-w/2+.05, w/2-.05), rng.uniform(-.2, .02), .03))))
        m.join(P.tube([(-w/2, .4, .1), (-w/2-.05, .42, .5), (-w/2+.1, .42, .8)], .02, BLACK, 6, .1))
    return m


def screen(ship, name, x, y, z, tilt=20, turn=0, w=.34, frame=DARK):
    """A 4:3 cockpit screen facing -Y (the pilot), lit by the interface."""
    h = w*.75
    part = ship.part("screen_"+name, (x, y, z), where="inside")
    m = Mesh().add([(-w/2, -.021, -h/2), (w/2, -.021, -h/2), (w/2, -.021, h/2), (-w/2, -.021, h/2)], [(0, 1, 2, 3)], "screen")
    m.join(P.box(w+.05, .035, h+.05, frame, .01, (0, 0, 0)))
    part.join(m.moved(chain(rot("z", turn), rot("x", -tilt))))
    ship.screen("screen_"+name, part, (w, h))


def helm(ship, x, y, z, role="pilot", style=(STEEL, "cloth", "leather"), frame=DARK, lift=0.0):
    """Pilot's place facing +Y: seat, desk, stick, throttle and three screens. (x, y) is the hip point.
    lift: height of a plinth under it all, to see over the nose. The screens sit low for the same reason."""
    if lift:
        ship.inside.join(P.box(1.56, 1.6, lift, pal(OCHRE, .7), .02, (x, y+.28, z+lift/2)))
        ship.inside.join(P.box(1.5, 1.54, .012, "grate", 0, (x, y+.28, z+lift)))
        ship.solid((x, y+.28, z+lift/2), (1.56, 1.6, lift), kind="floor")
        z += lift
    ship.inside.join(P.seat(*style).at(x, y, z))
    ship.solid((x, y-.05, z+.3), (.56, .56, .6), kind="furniture")
    ship.seat("seat_"+role, (x, y, z+.52), (x, y+.08, z+1.24), role)
    ship.inside.join(console(1.5, GREY, seed=5).at(x, y+.78, z-.15))      # low desk, so the screens clear it
    ship.solid((x, y+.78, z+.35), (1.5, .5, .7), kind="furniture")
    for n, dx, a in (("course", -.40, 14), ("load", 0, 0), ("systems", .40, -14)):
        screen(ship, n, x+dx, y+.99-abs(dx)*.12, z+.85, 24, a, .34, frame)
    stick = ship.part("stick", (x+.24, y+.42, z+.62), where="inside")
    stick.join(P.cyl(.016, .16, DARK, 8)).join(P.box(.045, .05, .13, BLACK, .015, (0, .005, .2)))
    ship.moves(stick, "stick", turn=12, axis="x")
    ship.inside.join(P.box(.12, .3, .62, GREY, .02, (x+.24, y+.42, z+.31)))
    ship.inside.join(P.box(.14, .36, .62, GREY, .02, (x-.33, y+.4, z+.31)))
    lever = ship.part("lever_throttle", (x-.33, y+.4, z+.6), where="inside")
    lever.join(P.box(.025, .02, .16, STEEL, .004, (0, 0, .08))).join(P.box(.1, .04, .05, pal(ORANGE), .015, (0, 0, .18)))
    ship.moves(lever, "lever_throttle", turn=-50, axis="x", rest=.5)


def bunk(blanket=ORANGE, tiers=2, L=1.95, frame=YELLOW):
    """Bunks along Y, standing on z = 0, open towards +X. Welded pipe, unlike blankets."""
    m = Mesh()
    top = .5+(tiers-1)*.95
    for x in (-.4, .4):
        for y in (-L/2, L/2):
            m.join(P.rod((x, y, 0), (x, y, top+.45), .025, frame, 6))
    cs = (blanket, GREEN, CREAM, BLUE)
    for i in range(tiers):
        z = .42+i*.95
        m.join(P.box(.82, L, .06, "darkmetal", .01, (0, 0, z)))
        m.join(P.box(.76, L-.1, .12, pal("#CFC6B2", .9), .04, (0, 0, z+.09)))
        m.join(P.box(.80, L*.6, .06, pal(cs[i % 4], .95), .025, (0, -L*.17, z+.155)))
        m.join(P.box(.5, .32, .1, pal("#E4DDD2", .9), .04, (0, L/2-.25, z+.18)))
    return m


def locker(w=.5, h=1.85, d=.45, mat=GREY, doors=1):
    """Locker standing on z = 0 with its back at y = 0, facing -Y."""
    m = P.box(w, d, h, mat, .015, (0, -d/2, h/2))
    for k in range(doors):
        x = (k-(doors-1)/2)*w/doors
        m.join(P.box(w/doors-.04, .015, h-.1, mat, .006, (x, -d-.006, h/2)))
        if fine():
            m.join(P.box(.02, .04, .14, STEEL, .005, (x+w/doors*.36, -d-.025, h*.52)))
            for q in range(3):
                m.join(P.box(w/doors*.5, .008, .015, DARK, 0, (x, -d-.016, h*.84+q*.04)))
    return m


def shelf(w=1.4, h=1.8, d=.4, seed=2, n=4):
    """Racking full of parts that nobody has sorted. Back at y = 0, facing -Y."""
    rng = np.random.default_rng(seed)
    m = Mesh()
    for x in (-w/2, w/2):
        for y in (-d, 0):
            m.join(P.box(.04, .04, h, YELLOW, .004, (x, y, h/2)))
    cs = [pal(c, .7) for c in (ORANGE, GREEN, CREAM, GREYP, BLUE, RUST, SOOT)]
    for k in range(n):
        z = .12+k*(h-.2)/n
        m.join(P.box(w, d, .03, "grate", 0, (0, -d/2, z)))
        x = -w/2+.05
        while fine() and x < w/2-.12:
            s, t = rng.uniform(.1, .32), rng.uniform(.08, (h-.2)/n-.08)
            if x+s > w/2-.03:
                break
            c = cs[rng.integers(len(cs))]
            if rng.random() < .3:
                m.join(P.cyl(s*.42, t, c, 10).at(x+s/2, -d/2, z+.015))
            else:
                m.join(P.box(s*.92, d*rng.uniform(.5, .9), t, c, .01, (x+s/2, -d/2, z+.015+t/2)))
            x += s
    return m


def bench(w=1.8, seed=4, top="wood"):
    """Workbench with a vice and tools on a board. Back at y = 0, facing -Y."""
    m = P.box(w, .65, .07, top, .012, (0, -.33, .9))
    for x in (-w/2+.05, w/2-.05):
        for y in (-.6, -.06):
            m.join(P.box(.06, .06, .87, YELLOW, .006, (x, y, .435)))
    m.join(P.box(w-.1, .5, .03, "grate", 0, (0, -.33, .25)))
    m.join(P.box(w, .025, .7, pal(GREEN, .8), .006, (0, -.015, 1.4)))
    if fine():
        rng = np.random.default_rng(seed)
        m.join(P.box(.14, .2, .12, DARK, .02, (-w*.35, -.5, .99))).join(P.box(.2, .06, .08, STEEL, .01, (-w*.35, -.62, 1.04)))
        m.join(P.rod((-w*.35-.1, -.66, 1.0), (-w*.35+.1, -.66, 1.0), .01, STEEL, 6))
        x = -w/2+.12
        while x < w/2-.1:                                     # tools hung in outline
            ln = rng.uniform(.15, .42)
            c = (STEEL, RED, YELLOW, BLACK)[rng.integers(4)]
            m.join(P.box(.025, .02, ln, STEEL, .004, (x, -.045, 1.68-ln/2)))
            m.join(P.box(.04, .03, ln*.4, c, .008, (x, -.05, 1.68-ln*.85)))
            x += rng.uniform(.08, .17)
        for _ in range(4):
            m.join(P.box(*rng.uniform(.06, .2, 2), rng.uniform(.04, .14), pal((ORANGE, CREAM, SOOT)[rng.integers(3)]), .01, (rng.uniform(-.1, w/2-.2), rng.uniform(-.5, -.2), .97)))
    return m


def reactor(r=.55, h=1.5):
    """Upright drum with hoops and pipes, standing on z = 0."""
    m = P.cyl(r*1.15, .12, DARK, 20)
    m.join(P.lathe([(r*.8, .12), (r, .25), (r, h*.8), (r*.6, h), (0, h)], pal(CREAM, .5), 24))
    for z in (.4, .4+h*.2, .4+h*.4):
        m.join(P.lathe([(r, z-.03), (r+.04, z-.02), (r+.04, z+.02), (r, z+.03)], COPPER, 24))
    m.join(P.box(.36, .06, .3, pal(ORANGE), .02, (0, -r-.02, h*.62)))
    m.join(P.box(.22, .02, .14, "lightamber", 0, (0, -r-.055, h*.64)))
    for s in (-1, 1):
        m.join(P.tube([(s*r*.5, 0, h*.9), (s*r*.5, 0, h+.18), (s*r*1.4, 0, h+.18), (s*r*1.4, 0, .1)], .05, COPPER if s > 0 else STEEL, 8, .15))
    return m


def machine(w, d, h, mat, seed=1):
    """A part bay: a cabinet with a pulled panel, gauges, pipes and a grab bar. Back at y = 0, facing -Y."""
    rng = np.random.default_rng(seed)
    m = P.box(w, d, h, mat, .03, (0, -d/2, h/2))
    m.join(P.box(w*.7, .03, h*.42, DARK, .01, (0, -d-.01, h*.32)))
    if fine():
        for k in range(5):
            m.join(P.box(w*.62, .02, .025, GREY, 0, (0, -d-.03, h*(.18+.06*k))))
        for k in range(max(2, int(w/.25))):
            x = -w*.35+k*.2
            m.join(P.cyl(.06, .03, STEEL, 14).turned("x", 90).at(x, -d, h*.78))
            m.join(P.cyl(.05, .005, pal(CREAM, .4), 14).turned("x", 90).at(x, -d-.03, h*.78))
            m.join(P.box(.008, .004, .045, RED, 0, (x+rng.uniform(-.01, .01), -d-.037, h*.78+.015)))
        m.join(P.handle(w*.5, YELLOW).turned("x", 90).at(0, -d, h*.62))
        for s in (-.3, .1):
            m.join(P.tube([(w*s, -d*.4, h), (w*s, -d*.4, h+.15), (w*s, 0, h+.2)], .03, (COPPER, STEEL)[s > 0], 8, .08))
    return m


def pipes(points, n=3, r=.03, gap=.09, seed=0, across=(0, 0, 1)):
    """A bundle of unlike pipes through the same points."""
    cs = (COPPER, STEEL, pal(ORANGE), pal(GREEN), DARK, RED)
    m = Mesh()
    for k in range(n):
        o = np.asarray(across, float)*gap*k
        m.join(P.tube([np.asarray(p)+o for p in points], r*(1, .7, 1.2)[(k+seed) % 3], cs[(k+seed) % 6], 7, .12))
    return m


def bulb(mat="lightwarm"):
    """Caged work bulb hanging from z = 0."""
    m = P.cyl(.05, .06, DARK, 10).at(z=-.06)
    m.join(P.lathe([(0, -.2), (.04, -.17), (.045, -.12), (.03, -.06)], mat, 10))
    if fine():
        for k in range(4):
            a = k*math.pi/2
            c, s = math.cos(a), math.sin(a)
            m.join(P.tube([(.05*c, .05*s, -.05), (.075*c, .075*s, -.13), (0, 0, -.23)], .005, STEEL, 5))
    return m


def light(ship, name, x, y, z, warm=True, energy=.7, reach=5.0, strip=0, turn=0):
    if strip:
        ship.inside.join(P.strip_light(strip, mat="lightwarm" if warm else "light").turned("z", turn).at(x, y, z))
    else:
        ship.inside.join(bulb().at(x, y, z))
    ship.lamp("light_"+name, (x, y, z-.25), "#FFC98A" if warm else "#FFF4E0", energy, reach)


def galley(w=1.8, front=pal(TEAL, .6)):
    """Kitchen run: cupboards, sink, hob, kettle, mugs. Back at y = 0, facing -Y."""
    m = P.box(w, .55, .86, front, .015, (0, -.28, .43))
    m.join(P.box(w+.03, .6, .04, "wood", .008, (0, -.29, .88)))
    m.join(P.box(w, .32, .5, pal(CREAM, .6), .015, (0, -.16, 1.72)))
    if fine():
        n = int(w/.45)
        for k in range(n):
            x = (k-(n-1)/2)*w/n
            m.join(P.box(w/n-.03, .015, .7, front, .006, (x, -.56, .45))).join(P.box(.12, .025, .02, BRASS, .004, (x, -.58, .72)))
            m.join(P.box(w/n-.03, .012, .44, pal(CREAM, .6), .006, (x, -.325, 1.72)))
        m.join(P.box(.42, .34, .01, STEEL, 0, (-w*.28, -.3, .905))).join(P.tube([(-w*.28, -.08, .9), (-w*.28, -.08, 1.12), (-w*.28, -.26, 1.12)], .014, STEEL, 6, .06))
        for x in (0, .22):
            m.join(P.cyl(.085, .02, BLACK, 14).at(w*.16+x, -.3, .9))
        m.join(P.lathe([(.08, 0), (.095, .05), (.07, .13), (.02, .16)], RED, 14, True, True).at(w*.16, -.3, .92))
        for k, c in enumerate((ORANGE, GREEN, CREAM, BLUE)):
            m.join(P.cyl(.036, .08, pal(c, .4), 10).at(w*.42-k*.1, -.12, .9))
    return m


def table(w=1.4, d=.75, top="wood"):
    m = P.box(w, d, .05, top, .012, (0, 0, .74))
    m.join(P.cyl(.05, .7, STEEL, 10)).join(P.cyl(.24, .03, DARK, 14))
    return m


def stool(c=ORANGE):
    """Drum with a cushion."""
    m = P.cyl(.17, .4, pal(GREYP, .5, .4), 14, bevel=.01)
    return m.join(P.cyl(.18, .07, pal(c, .9), 14, bevel=.02).at(z=.4))


def drum(c=ORANGE):
    """Oil drum."""
    m = P.cyl(.29, .88, pal(c, .55, .2), 18, bevel=.015)
    for z in (.29, .59):
        m.join(P.lathe([(.29, z-.02), (.305, z), (.29, z+.02)], pal(c, .5, .3), 18))
    return m


def plant(s=1.0, seed=0):
    """Something green in a paint tin."""
    rng = np.random.default_rng(seed)
    m = P.cyl(.13*s, .22*s, pal((ORANGE, CREAM, BLUE)[seed % 3], .5), 12, r2=.15*s)
    for k in range(9 if fine() else 4):
        a, t, h = rng.uniform(0, 6.28), rng.uniform(.12, .3)*s, rng.uniform(.25, .6)*s
        tip = np.array([math.cos(a)*t, math.sin(a)*t, .2*s+h])
        mid = tip*(.55, .55, .75)
        side = np.array([-math.sin(a), math.cos(a), 0])*.045*s
        g = pal(("#4E6B38", "#5F7D42", "#3F5A34")[k % 3], .8)
        v = [(0, 0, .2*s), mid+side, tip, mid-side]
        m.add(v, [(0, 1, 2, 3)], g).add([np.asarray(q)-(0, 0, .005) for q in v], [(3, 2, 1, 0)], g)
    return m
