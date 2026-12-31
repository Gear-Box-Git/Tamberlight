"""Things used inside the Tern: a small placing helper that knows the hull, and the furniture and props.

Props stand on z = 0 and face -Y (aft) unless their comment says otherwise. `Kit.put` turns them:
0 faces aft, 180 faces the nose, -90 faces port (for the starboard wall), 90 faces starboard.
"""
import functools
import itertools
import math
import numpy as np
from shipkit import Mesh, fine, prims as P, rooms
from shipkit.print import paper_colour, printed, size as paper_size, spine
from shipkit.mats import BLACK, BRASS, DARK, GREEN, GREY, ORANGE, RED, STEEL, WHITE, YELLOW, pal
from .dims import HULL, Y

COPPER = pal("#87583C", .45, .8)
INSET = .14                                              # wall lining, measured in from the skin
CREAM, PANEL, INK = pal("#DAD5C9", .5), pal("#C9C6BE", .55), pal("#2A2927", .7)
BLUE, SAGE, TOWEL = pal("#50627A", .92), pal("#6E8A74", .8), pal("#B8602C", .92)
SHEET, WORKTOP, SOIL = pal("#CFC8B8", .92), pal("#4A4947", .35, .5), pal("#3A2A1E", .95)
LEAF, LEAF2, MUG = pal("#4F6B3C", .7), pal("#3C5630", .7), pal("#A8321F", .35)
PAPER, PAPER2, NAVY = pal("#E3DDCB", .85), pal("#C8B98E", .85), pal("#2C3948", .8)
PORCELAIN, CUSHION, CHROME = pal("#E8E6E0", .2), pal("#5B6570", .85), pal("#B9B8B4", .2, 1)


# ---------------------------------------------------------------- the hull from inside
@functools.lru_cache(None)
def _profile(s, d):
    p = np.array([HULL.point(s, q, -d) for q in np.linspace(.06, .47, 120)])
    keep = np.r_[True, np.diff(np.maximum.accumulate(p[:, 2])) > 1e-6]
    return p[keep, 2], p[keep, 0]


def wx(s, z, d=INSET):
    """x of the starboard lining at height z. d is the depth in from the skin."""
    zz, xx = _profile(round(s, 2), d)
    return float(np.interp(z, zz, xx))


def conform(s0, s1, z0, z1, d, thick, mat, rows=1, bev=.008, step=.7):
    """Slab lying on the starboard lining, `thick` proud of depth d."""
    mid = (s0+s1)/2
    q0, q1 = HULL.q_at(mid, z0), HULL.q_at(mid, z1)
    per = HULL.perimeter(mid)
    ss, qs = np.linspace(s0, s1, max(1, round((s1-s0)/step))+1), np.linspace(q0, q1, rows+1)
    m = Mesh()
    ns, nq = len(ss), len(qs)
    def grid(dep, b):
        sb = np.clip(ss, s0+b, s1-b)
        qb = np.clip(qs, q0+b/per, q1-b/per)
        return [HULL.point(float(s), float(q), -dep) for s in sb for q in qb]
    rim = [(i, 0) for i in range(ns)]+[(ns-1, j) for j in range(1, nq)]+[(i, nq-1) for i in range(ns-2, -1, -1)]+[(0, j) for j in range(nq-2, 0, -1)]
    layers = [grid(d, 0), grid(d+max(.001, thick-bev), 0), grid(d+thick, bev)]
    v = [p for g in layers for p in g]
    n = ns*nq
    f = [(2*n+i*nq+j+1, 2*n+(i+1)*nq+j+1, 2*n+(i+1)*nq+j, 2*n+i*nq+j)[::1] for i in range(ns-1) for j in range(nq-1)]
    for a in (0, 1):
        for k in range(len(rim)):
            p, q = rim[k], rim[(k+1) % len(rim)]
            i0, i1 = p[0]*nq+p[1], q[0]*nq+q[1]
            f.append((a*n+i0, a*n+i1, (a+1)*n+i1, (a+1)*n+i0))
    V = np.asarray(v)
    c = V.mean(0)
    out = []
    for face in f:
        q = V[list(face)]
        nn = np.cross(q[2]-q[0], q[3]-q[1])
        want = np.array([-1, 0, -.3]) if min(face) >= 2*n else q.mean(0)-c+np.array([0, 0, 0])
        out.append(face if np.dot(nn, want) > 0 else face[::-1])
    return m.add(v, out, mat)


_rng = np.random.default_rng(117)
TONES = [CREAM]*4+[pal("#D3CDC0", .55), pal("#DEDACF", .48), pal("#CDC8BC", .6)]


def tone(odd=.05):
    """A panel colour: nearly all cream, each batch slightly different, now and then a replacement."""
    if _rng.random() < odd:
        return (pal("#A9AA8E", .6), pal("#B9B7B0", .6))[_rng.integers(2)]
    return TONES[_rng.integers(len(TONES))]


class Kit:
    """Places things in ship coordinates: s along the ship, x to starboard, z up."""

    def __init__(self, ship):
        self.ship, self.ins = ship, ship.inside
        self.alarm = ship.part("lamps_alarm", where="inside")       # the game shows this only during an alarm

    def put(self, mesh, x, s, z, turn=0):
        self.ins.join((mesh.turned("z", turn) if turn else mesh).at(x, Y(s), z))

    def b(self, x0, x1, s0, s1, z0, z1, mat, bev=.008):
        self.ins.join(P.box(abs(x1-x0), s1-s0, z1-z0, mat, bev, ((x0+x1)/2, Y((s0+s1)/2), (z0+z1)/2)))

    def solid(self, x0, x1, s0, s1, z0, z1, kind="furniture", **kw):
        self.ship.solid(((x0+x1)/2, Y((s0+s1)/2), (z0+z1)/2), (abs(x1-x0), s1-s0, z1-z0), kind=kind, **kw)

    def bs(self, x0, x1, s0, s1, z0, z1, mat, bev=.008):
        self.b(x0, x1, s0, s1, z0, z1, mat, bev)
        self.solid(x0, x1, s0, s1, z0, z1)

    def hug(self, mesh, side, s, z, d=INSET+.022):
        """Hang a sheet that faces -Y on a side wall, leaning with the hull. side: 1 starboard, -1 port."""
        m = mesh.turned("z", -90*side)
        zs = [min(v[2] for v in m.v), max(v[2] for v in m.v)]
        # straight from its lower to its upper edge: the wall curves away behind it
        m.v = [(x+side*float(np.interp(h, zs, [wx(s+y, z+k, d) for k in zs])), Y(s+y), z+h) for x, y, h in m.v]
        self.ins.join(m)

    def tube(self, pts, r, mat, n=10, corner=.08):
        self.ins.join(P.tube([(x, Y(s), z) for x, s, z in pts], r, mat, n, corner))

    def rod(self, a, b, r, mat, n=8):
        self.ins.join(P.rod((a[0], Y(a[1]), a[2]), (b[0], Y(b[1]), b[2]), r, mat, n))

    def on(self, side, *a, **kw):
        """conform() on either wall: side 1 starboard, -1 port."""
        m = conform(*a, **kw)
        self.ins.join(m if side > 0 else m.mirrored())

    def fit(self, side, x, s0, s1, z0, z1, mat, solid=True, ends=True):
        """Cupboard body whose back follows the hull and whose front is flat at x (given as a positive number)."""
        zs = np.linspace(z0, z1, 2 if z1-z0 < .3 else 5)
        m = Mesh()
        rings = [[(x, Y(s), z0)]+[(max(x+.01, wx(s, z, .125)), Y(s), z) for z in zs]+[(x, Y(s), z1)] for s in (s0, s1)]
        n = len(rings[0])
        f = [(0, n-1, 2*n-1, n)[::-1], (n-1, n-2, 2*n-2, 2*n-1)[::-1], (0, n, n+1, 1)[::-1]]
        if ends:
            f += [tuple(range(n)), tuple(range(2*n-1, n-1, -1))]
        V = np.array(rings[0]+rings[1])
        c = V.mean(0)
        g = []
        for face in f:
            q = V[list(face)]
            nn = sum(np.cross(q[k]-q[0], q[k+1]-q[0]) for k in range(1, len(q)-1))
            g.append(face if np.dot(nn, q.mean(0)-c) > 0 else face[::-1])
        m.add(V, g, mat)
        self.ins.join(m if side > 0 else m.mirrored())
        if solid:
            back = max(wx((s0+s1)/2, z) for z in (z0+.02, z1))
            self.solid(side*x, side*back, s0, s1, z0, z1)

    def front(self, side, x, s0, s1, z0, z1, **kw):
        """Door or drawer front on a cupboard at x (positive) on one side wall."""
        self.put(front(s1-s0-.012, z1-z0-.012, **kw), side*x, (s0+s1)/2, (z0+z1)/2, -90*side)

    def frontx(self, s, x0, x1, z0, z1, forward=False, **kw):
        """The same on a cupboard that stands against a cross wall."""
        self.put(front(x1-x0-.012, z1-z0-.012, **kw), (x0+x1)/2, s, (z0+z1)/2, 180 if forward else 0)

    def lamp(self, name, x, s, z, **kw):
        self.ship.lamp("light_"+name, (x, Y(s), z), **{"color": "#F2F4F5", **kw})

    def strips(self, xs, ss, z, length=.9):
        for x in xs:
            for s in ss:
                self.put(P.box(.2, length+.1, .05, GREY, .012, (0, 0, -.02)).join(P.box(.13, length, .012, "light", 0, (0, 0, -.047))), x, s, z)

    def alarm_light(self, x, s, z, room=None, along="x"):
        a, b = (.5, .06) if along == "x" else (.06, .5)
        self.put(P.box(a+.05, b+.05, .035, DARK, .008), x, s, z)
        self.alarm.join(P.box(a, b, .012, "lightred", 0, (x, Y(s), z-.02)))
        if room:
            self.ship.lamp("light_alarm_"+room, (x, Y(s), z-.15), "#FF3A26", .6, 5, "alarm")

    def term(self, name, x, s, z, use, faces, reach=1.2):
        self.ship.term("term_"+name, (x, Y(s), z), use, faces, reach)

    # ---- walls
    def side_solids(self, s0, s1, z0, z1, gaps=()):
        """Boxes behind the lining. gaps: (side, s0, s1) for doorways. Windows stay solid."""
        for side in (1, -1):
            e = [s0]+[v for g in sorted(gaps) if g[0] == side for v in g[1:]]+[s1]
            for a, b in zip(e[::2], e[1::2]):
                n = max(1, round((b-a)/2.5))
                for i in range(n):
                    p, q = a+(b-a)*i/n, a+(b-a)*(i+1)/n
                    for lo, hi in ((z0, z0+.9), (z0+.9, z1)):
                        x = min(wx(s, z) for s in (p, q) for z in (lo+.02, min(hi, z0+1.75)))
                        self.ship.solid((side*(x+.15), Y((p+q)/2), (lo+hi)/2), (.3, q-p, hi-lo))

    def room(self, name, label, s0, s1, z0, z1, deck, wall="lining", floor="deck", ceil="lining",
             holes=(), floor_hole=None, ceil_hole=None, gaps=(), flat_to=None, floor_sheet=True):
        """Like rooms.room, but windows stay solid. flat_to: where the flat ceiling stops."""
        i = self.ins
        if floor_sheet:
            i.join(rooms.floor(HULL, s0, s1, z0, INSET-.03, floor, True, floor_hole))
            W = 2*max(HULL.half_width(s, z0, 0) for s in (s0, s1))
            h = floor_hole
            rooms.sheet(self.ship, (-W/2, Y(s0)), (W/2, Y(s1)), z0-.06, .12, "floor", h and ((h[2], Y(h[0])), (h[3], Y(h[1]))))
        i.join(rooms.floor(HULL, s0, flat_to or s1, z1, INSET-.03, ceil, False, ceil_hole))
        # the kit's lining stops short of the ceiling where the hull leans in, so run it a little past both ends
        i.join(rooms.lining(HULL, s0, s1, z0-.1, z1+(.4 if s0 > 30 else .15), INSET, wall, holes=holes, rows=8))
        w = min(wx(s, z0+.3) for s in (s0, s1))
        self.ship.room(name, label, (-w, Y(s0), z0), (w, Y(s1), z1), deck)
        self.side_solids(s0, s1, z0, z1, gaps)

    def window(self, win):
        """Reveal between skin and lining, and a frame on the lining."""
        s0, s1, q0, q1 = win
        per = HULL.perimeter((s0+s1)/2)
        port = q0 > .5
        def ring(grow, dep):
            out, r = [], .07+grow
            for x, y in P.rounded(s1-s0+2*grow, (q1-q0)*per+2*grow, r, 5):
                out.append(HULL.point((s0+s1)/2+x, (q0+q1)/2+y/per, -dep))
            return out
        def band(a, b, mat, smooth=False):
            n = len(a)
            f = [(k, (k+1) % n, n+(k+1) % n, n+k) for k in range(n)]
            return Mesh().add(a+b, f, mat, smooth=smooth)
        m = Mesh()
        # square hole in the lining is closed by a flat ring out to beyond its corners
        m.join(band(ring(.0, .056), ring(.0, .165), CREAM, True))            # starts behind the glass: the hull frames the rest
        for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1)):                    # rounded inside, square outside
            corner = HULL.point((s0+s1)/2+x*(s1-s0)/2, (q0+q1)/2+y*(q1-q0)/2, -.056)
            arc = [p for p, (a, b) in zip(ring(.0, .056), P.rounded(s1-s0, (q1-q0)*per, .07, 5)) if a*x > (s1-s0)/2-.0701 and b*y > (q1-q0)*per/2-.0701]
            out = np.subtract(HULL.point((s0+s1)/2, (q0+q1)/2), HULL.point((s0+s1)/2, (q0+q1)/2, -.056))
            if np.dot(np.cross(np.subtract(arc[0], corner), np.subtract(arc[-1], corner)), out) < 0:
                arc.reverse()
            m.join(Mesh().add([corner]+arc, [(0, k+1, k+2) for k in range(len(arc)-1)], GREY))
        m.join(band(ring(.0, .165), ring(.045, .165), GREY))
        m.join(band(ring(.045, .165), ring(.055, .135), GREY, True))
        self.ins.join(m)
        for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            p = HULL.point((s0+s1)/2+x*(s1-s0+.045)/2, (q0+q1)/2+y*((q1-q0)+.045/per)/2, -.165)
            c = HULL.point((s0+s1)/2, (q0+q1)/2+y*((q1-q0)+.045/per)/2, -.18)
            c = (c[0], p[1], c[2])
            self.ins.join(P.cyl(.007, .006, DARK, 6).moved(P.between(p, c)))

    def panels(self, side, cuts, bands, d=INSET, thick=.018, mat=None, skip=(), rows=2):
        """Raised wall panels between cut lines along s and bands of z, leaving out any over a window or door."""
        for a, b in zip(cuts, cuts[1:]):
            for z0, z1 in bands:
                if any(sd == side and a < e1-.01 and b > e0+.01 and z0 < t1-.01 and z1 > t0+.01 for sd, e0, e1, t0, t1 in skip):
                    continue
                self.on(side, a+.012, b-.012, z0+.012, z1-.012, d-.004, thick, mat or tone(), rows=rows, bev=.01)

    def wall_panels(self, s, forward, xs, bands, mat=None):
        """Raised panels on a cross wall. forward: the face that looks to the nose."""
        y = s+(.05 if forward else -.05)
        for x0, x1 in xs:
            for z0, z1 in bands:
                m = P.box(x1-x0-.024, .028, z1-z0-.024, mat or tone(), .01, ((x0+x1)/2, Y(y), (z0+z1)/2))
                lim = lambda x, z, g=.04: math.copysign(min(abs(x), wx(s, z)-g), x)
                m.v = [(lim(a, c), b, c) for a, b, c in m.v]          # lean with the hull
                self.ins.join(m)
                for x in (x0+.04, x1-.04):                # screws
                    for z in (z0+.04, z1-.04):
                        x = lim(x, z, .07)
                        self.put(P.cyl(.007, .003, STEEL, 6).turned("x", 90), x, y+(.014 if forward else -.014), z, 180 if forward else 0)


# ---------------------------------------------------------------- joinery and small fittings
_stock = itertools.count()


def front(w, h, mat=None, handle="top", grip=None, vent=False):
    """Cupboard door or drawer front, centred, its back on y = 0."""
    m = P.box(w, .022, h, mat or tone(0), .006, (0, -.011, 0))
    g = grip or RED
    if handle == "top":
        m.join(P.box(min(.14, w*.4), .025, .022, g, .006, (0, -.034, h/2-.055)))
    elif handle == "bottom":
        m.join(P.box(min(.12, w*.4), .025, .022, g, .006, (0, -.034, -h/2+.045)))
    elif handle in ("left", "right"):
        m.join(P.box(.022, .025, .13, g, .006, ((-1 if handle == "left" else 1)*(w/2-.045), -.034, 0)))
    if handle in ("top", "bottom") and w > .3 and h > .2 and _rng.random() < .55:
        m.join(label(.1, .04, text=f"{'ABCD'[next(_stock) % 4]} {next(_stock)*7 % 89+10}").at(-w/2+.09, -.022, h/2-.055))
    if vent:
        for k in range(5):
            m.join(P.box(w*.6, .008, .012, INK, 0, (0, -.024, -h*.1-.03*k)))
    return m


def label(w, h, mat=None, ink=None, *, text):
    """A sign: a plate with one line of lettering, centred, back on y = 0. Anything longer is a sheet from art/print."""
    m = P.box(w, .006, h, mat or WHITE, 0, (0, -.003, 0))
    if fine():
        from .cockpit_parts import _glyphs
        v, f = _glyphs(text.upper())
        half = max(abs(a) for a, _, _ in v)
        k = min(.62*h/.7, w*.44/half)
        m.join(Mesh().add([(a*k, -.0068, b*k) for a, b, _ in v], f, ink or INK))
    return m


def paper(name, **how):
    """A sheet from art/print/pages/tern.html, facing -Y with the wall at y = 0. See art/print/sheet.py for `how`."""
    return printed("tern", name, **how)


def lying(name, curl=.006, **how):
    """The same loose on a table: face up on z = 0, its top toward the nose."""
    return paper(name, hold="lying", curl=curl, **how).turned("x", -90)


def card(name, thick=.004):
    """The same printed on a stiff card and screwed to the wall."""
    w, h = paper_size("tern", name)
    m = P.box(w, thick, h, pal(paper_colour("tern", name), .8), 0, (0, -thick/2, 0)).join(paper(name, hold="flat").at(0, -thick, 0))
    m.f = [q for q in m.f if q[1] != "print_shadow"]
    m.join(Mesh().join(_only(paper(name, hold="flat"), "print_shadow")))
    for x in (-1, 1):
        for z in (-1, 1):
            m.join(P.cyl(.0045, .002, STEEL, 6).turned("x", 90).at(x*(w/2-.009), -thick-.001, z*(h/2-.009)))
    return m


def _only(m, mat):
    m.f = [q for q in m.f if q[1] == mat]
    return m


def vent(w=.4, h=.2):
    m = P.box(w, .02, h, GREY, .006, (0, -.01, 0))
    for k in range(int(h/.035)):
        m.join(P.box(w-.05, .012, .014, INK, 0, (0, -.018, -h/2+.03+.035*k)))
    return m


def panel_box(w, h, d=.09, mat=None, lights=("lightgreen",), knobs=2, screen=False):
    """Wall control box, centred, back on y = 0."""
    m = P.box(w, d, h, mat or GREY, .012, (0, -d/2, 0))
    m.join(P.box(w-.04, .01, h-.04, DARK, .004, (0, -d-.003, 0)))
    if screen:
        m.join(P.box(w-.09, .008, h*.42, BLACK, .003, (0, -d-.01, h*.18)))
        for k in range(4):
            m.join(P.box((w-.14)*(.9, .6, .75, .4)[k], .002, .008, "lightgreen" if k else "lightamber", 0, (-(w-.14)*(.05, .2, .125, .3)[k], -d-.015, h*.32-k*.032)))
    for k, c in enumerate(lights):
        m.join(P.box(.026, .01, .014, c, 0, ((k-(len(lights)-1)/2)*.045, -d-.01, -h*.13)))
    for k in range(knobs):
        m.join(P.cyl(.016, .025, CREAM, 10).turned("x", 90).at((k-(knobs-1)/2)*.06, -d-.006, -h*.31))
    return m


def gauge(r=.05):
    m = P.cyl(r, .035, DARK, 16, bevel=.004).turned("x", 90)
    m.join(P.cyl(r*.85, .002, PAPER, 16).turned("x", 90).at(0, -.035, 0))
    return m.join(P.box(.004, .003, r*.8, RED, 0, (0, -.038, r*.3)).turned("y", 35))


def valve(r=.09, mat=RED):
    """Hand wheel facing -Y."""
    a = np.linspace(0, 2*math.pi, 17)[:-1]
    m = P.lathe([(r-.011, 0), (r, -.011), (r+.011, 0), (r, .011), (r-.011, 0)][::-1], mat, 18)
    for k in range(3):
        t = math.pi*k/3
        m.join(P.rod((-r*math.cos(t), -r*math.sin(t), 0), (r*math.cos(t), r*math.sin(t), 0), .008, mat, 6))
    m.join(P.cyl(.02, .06, STEEL, 8).at(0, 0, -.05))
    return m.turned("x", 90).at(0, -.06, 0)


def bottle(r=.09, h=.7, mat=GREEN):
    m = P.lathe([(r*.9, 0), (r, .03), (r, h-.14), (r*.75, h-.06), (r*.3, h-.02), (r*.3, h)], mat, 16, True, True)
    m.join(P.cyl(.02, .06, BRASS, 8).at(z=h))
    return m.join(P.lathe([(r+.006, h*.3), (r+.006, h*.3+.035)], DARK, 16)).join(P.lathe([(r+.006, h*.7), (r+.006, h*.7+.035)], DARK, 16))


TITLES = ("tern_manual", "hats", "winds", "patience", "soup", "strike", "rocks", "ghost", "knots", "law", "love", "race", "garden", "medic", "stars", "cards")


def books(n=6, seed=1, deep=.13):
    """A row of books along X from 0, spines facing -Y. No title comes twice in a row of them."""
    rng = np.random.default_rng(seed)
    m, x = Mesh(), 0
    for t in rng.permutation(TITLES)[:n]:
        w, h = paper_size("tern", "book_"+t)
        h *= rng.uniform(.85, 1.1)
        c = pal(paper_colour("tern", "book_"+t), .8)
        m.join(P.box(w*.96, deep, h, c, .002, (x+w/2, 0, h/2)))
        m.join(P.box(w*.7, deep*.94, .010, PAPER, 0, (x+w/2, 0, h-.004)))
        m.join(spine("tern", "book_"+t, w*.96-.005, h-.005).at(x+w/2, -deep/2-.0006, .0025))
        x += w
    return m


def clipboard(name):
    """A sheet on a brown board, hung on the wall."""
    w, h = paper_size("tern", name)
    m = P.box(w+.026, .008, h+.05, pal("#7A5C43", .7), .003, (0, -.004, 0)).join(paper(name, hold="clip", curl=.008, shadow=False).at(0, -.0075, -.012))
    return m.join(P.box(.07, .014, .025, STEEL, .004, (0, -.014, h/2-.004)))


def lift_handle(h=.35, mat=YELLOW):
    """Upright grab handle, centred, back on y = 0."""
    return P.handle(h, mat, .014, .055).turned("x", 90).turned("y", 90)


def _twosided(v, f, mat):
    m = Mesh().add(v, f, mat, smooth=True)
    return m.join(m.flipped())


def cloth(w, h, waves=5, amp=.03, mat="canvas", flare=1.0, seed=0, hem=0):
    """Hanging cloth across X from z = 0 down to -h, folds along Y."""
    rng = np.random.default_rng(seed)
    nu, nv = waves*6+1, 5
    ph = rng.uniform(0, 6)
    v = []
    for j in range(nv):
        t = j/(nv-1)
        for i in range(nu):
            u = i/(nu-1)
            a = 2*math.pi*waves*u+ph
            v.append(((u-.5)*w*(1+(flare-1)*t)+.012*math.sin(a*.5+t*2), amp*(.55+.45*t)*(math.sin(a)+.3*math.sin(a*.37+2*t)), -h*t-hem*math.sin(3*u)))
    return _twosided(v, [(j*nu+i, (j+1)*nu+i, (j+1)*nu+i+1, j*nu+i+1) for j in range(nv-1) for i in range(nu-1)], mat)


def coat(mat, h=.9):
    """Coat on a peg: collar at z = 0, back towards y = 0, open front to -Y."""
    n = 26
    rows = [(0, .055, .05), (-.04, .09, .05), (-.09, .19, .06), (-.3, .185, .075), (-h*.6, .19, .08), (-h, .215, .09)]
    v = []
    for j, (z, rx, ry) in enumerate(rows):
        for i in range(n):
            a = 2*math.pi*i/n
            w = 1+(.09*math.sin(6*a+.6) if j > 2 else 0)
            v.append((rx*math.cos(a)*w, -.10+ry*math.sin(a)*w, z))
    f = [((j+1)*n+i, (j+1)*n+(i+1) % n, j*n+(i+1) % n, j*n+i) for j in range(len(rows)-1) for i in range(n)]
    m = Mesh().add(v, f, mat, smooth=True)
    for s in (-1, 1):
        m.join(P.tube([(s*.15, -.10, -.11), (s*.215, -.11, -.25), (s*.225, -.14, -.42), (s*.22, -.16, -min(.62, h*.75))], .052, mat, 10, .08))
    m.join(P.box(.012, .012, h*.8, INK, 0, (0, -.182, -h*.5)))
    m.join(P.box(.13, .06, .05, mat, .02, (0, -.12, 0)))
    for z in (.3, .45, .6):
        m.join(P.box(.02, .012, .02, BRASS, 0, (.03, -.185, -h*z)))
    return m


def pillow(w=.55, d=.34, h=.12, mat=SHEET):
    """Soft pad lying on z = 0."""
    n, k = 12, 8
    v = []
    for j in range(k+1):
        for i in range(n+1):
            x, y = 2*i/n-1, 2*j/k-1
            r = max(0, (1-abs(x)**4))**.5*max(0, (1-abs(y)**4))**.5
            v.append((x*w/2*(1-.05*abs(y)), y*d/2*(1-.05*abs(x)), .3*h+.7*h*r))
    m = Mesh().add(v, [(j*(n+1)+i, j*(n+1)+i+1, (j+1)*(n+1)+i+1, (j+1)*(n+1)+i) for j in range(k) for i in range(n)], mat, smooth=True)
    return m.join(P.box(w*.94, d*.92, .32*h, mat, .01, (0, 0, .16*h)))


def blanket(L, W, drop, mat=BLUE, seed=0, cuff=True):
    """Blanket along Y on z = 0, falling over the -X edge by `drop`. Centred on the bed."""
    rng = np.random.default_rng(seed)
    ph = rng.uniform(0, 6, 6)
    us = list(np.linspace(0, 1, 11))+[1.03, 1.12, 1.25]
    ny = 18
    v = []
    for j in range(ny+1):
        t = j/ny
        for u in us:
            x = W/2-min(u, 1.0)*W-(max(0, u-1)*.1)
            z = .045+.010*math.sin(5*u+9*t+ph[0])+.010*math.sin(17*t+4*u+ph[1])+.012*math.sin(11*u-6*t+ph[2])
            if u > 1:
                z = .035-(u-1)/.25*drop*(1+.12*math.sin(9*t+ph[3]))
                x -= .012*math.sin(26*t+ph[4])*(u-1)/.25+.012
            y = (t-.5)*L*(1-.02*u)+.02*math.sin(6*u+ph[5])*(t > .9)
            v.append((x, y, z))
    n = len(us)
    m = _twosided(v, [(j*n+i, j*n+i+1, (j+1)*n+i+1, (j+1)*n+i)[::-1] for j in range(ny) for i in range(n-1)], mat)
    if cuff:
        m.join(P.box(W*.99, .16, .035, SHEET, .015, (0, L/2-.05, .028)))
    return m


def mug(mat=MUG):
    m = P.lathe([(.033, 0), (.038, .008), (.040, .088), (.036, .088), (.033, .012), (0, .012)], mat, 14, cap0=True)
    return m.join(P.tube([(.036, 0, .072), (.066, 0, .066), (.066, 0, .028), (.036, 0, .02)], .006, mat, 6, .02))


def kettle(mat=RED):
    m = P.lathe([(.085, 0), (.095, .02), (.09, .08), (.06, .13), (.03, .145), (0, .147)], mat, 20, cap0=True)
    m.join(P.cyl(.012, .025, BLACK, 8).at(z=.145))
    m.join(P.tube([(.075, 0, .05), (.12, 0, .08), (.14, 0, .125)], .014, mat, 8, .03))
    return m.join(P.tube([(-.07, 0, .10), (-.075, 0, .22), (.05, 0, .22), (.055, 0, .13)], .009, BLACK, 6, .05))


def pot(r=.1, h=.1):
    m = P.lathe([(r, 0), (r, h), (r-.006, h), (r-.006, .01), (0, .01)], CHROME, 18, cap0=True)
    return m.join(P.box(.17, .022, .014, BLACK, .004, (r+.08, 0, h-.02)))


def plant(r=.07, seed=3):
    rng = np.random.default_rng(seed)
    m = P.lathe([(r*.75, 0), (r, .1), (r*1.08, .1), (r*1.08, .12), (r*.95, .12), (r*.9, .1), (0, .1)],
                [pal("#9A4A2C", .8)]*5+[SOIL], 14, cap0=True)
    for k in range(20):
        a, L, up = rng.uniform(0, 6.28), rng.uniform(.13, .22), rng.uniform(.4, 1.3)
        w = .018
        v = []
        for t in (0, .35, .7, 1):
            d, z = L*t*math.cos(up*.6), .1+L*(t*math.sin(up)-.55*t*t)+.05*t
            ww = w*(1.1*math.sin(math.pi*(.18+.8*t)))
            for s in (-1, 1):
                v.append((d*math.cos(a)-s*ww*math.sin(a), d*math.sin(a)+s*ww*math.cos(a), z))
        m.join(_twosided(v, [(2*i, 2*i+1, 2*i+3, 2*i+2) for i in range(3)], (LEAF, LEAF2)[k % 2]))
    return m


def stool(h=.46):
    m = P.lathe([(.17, 0), (.17, .012), (.05, .03), (.028, .05), (.028, h-.09), (.09, h-.06)], STEEL, 20, cap0=True)
    return m.join(P.lathe([(.12, h-.065), (.165, h-.05), (.175, h-.02), (.15, h), (0, h+.004)], CUSHION, 24, cap0=True))


def boots(mat=INK):
    m = Mesh()
    for x in (-.075, .075):
        m.join(P.box(.1, .27, .085, mat, .02, (x, -.03, .045)))
        m.join(P.lathe([(.05, .07), (.055, .2), (.06, .32), (.052, .32), (.05, .22), (0, .2)], mat, 12).at(x, .055, 0))
    return m


def helmet(shell=WHITE):
    """Space helmet standing on z = 0, visor to -Y."""
    r = .165
    a = np.linspace(-1.05, 1.57, 9)
    m = P.lathe([(max(0, r*math.cos(t)), .155+r*math.sin(t)) for t in a], shell, 20, cap0=True)
    v = []
    for j in range(6):
        for i in range(9):
            th, ph = math.radians(-55+110*i/8), math.radians(-28+66*j/5)
            q = r+.012*(1 if 0 < i < 8 and 0 < j < 5 else .3)
            v.append((q*math.sin(th)*math.cos(ph), -q*math.cos(th)*math.cos(ph), .155+q*math.sin(ph)))
    m.join(Mesh().add(v, [(j*9+i, j*9+i+1, (j+1)*9+i+1, (j+1)*9+i) for j in range(5) for i in range(8)], pal("#6E4A22", .12, .8), smooth=True))
    m.join(P.lathe([(.12, 0), (.135, .015), (.135, .04), (.12, .05)], STEEL, 20, cap0=True))
    for s in (-1, 1):
        m.join(P.cyl(.035, .03, GREY, 12).turned("y", 90*s).at(s*(r-.008), 0, .15))
    return m


def suit(stripe=ORANGE):
    """Empty suit hung on a rack, facing -Y, boots on z = 0, 1.8 m tall."""
    body, soft = pal("#DDD8CC", .8), pal("#C7C1B3", .9)
    m = Mesh()
    ell = np.diag([1, .72, 1, 1.0])
    m.join(P.lathe([(.17, .80), (.2, .86), (.19, .98), (.205, 1.12), (.225, 1.3), (.2, 1.42), (.13, 1.48), (.1, 1.5)], body, 18, True, True).moved(ell))
    m.join(P.lathe([(.205, .95), (.212, .96), (.212, 1.0), (.205, 1.01)], DARK, 18).moved(ell))
    for s in (-1, 1):
        m.join(P.lathe([(.075, .1), (.085, .2), (.078, .42), (.09, .47), (.078, .52), (.1, .7), (.105, .86)], body, 12, True, True).at(s*.105, 0, 0))
        m.join(P.box(.13, .3, .12, GREY, .03, (s*.105, -.03, .06)))
        m.join(P.lathe([(.088, .45), (.096, .47), (.088, .5)], stripe, 12).at(s*.105, 0, 0))
        arm = [(s*.2, 0, 1.38), (s*.29, -.01, 1.2), (s*.30, -.04, 1.02), (s*.28, -.12, .82)]
        m.join(P.tube(arm, .062, body, 10, .1))
        m.join(P.lathe([(.075*math.cos(t), .075*math.sin(t)) for t in np.linspace(-1.5, 1.5, 7)], body, 12).at(s*.195, 0, 1.365))
        m.join(P.tube([(s*.292, -.012, 1.19), (s*.298, -.026, 1.12)], .068, stripe, 10))
        m.join(P.lathe([(.055, 0), (.055, .03)], STEEL, 10, True, True).at(s*.28, -.12, .80))
        m.join(P.box(.075, .06, .14, soft, .025, (s*.28, -.13, .73)))
    m.join(P.box(.26, .08, .2, GREY, .02, (0, -.165, 1.2)))
    for k, c in enumerate((RED, GREEN, YELLOW)):
        m.join(P.cyl(.013, .012, c, 8).turned("x", 90).at(-.07+.05*k, -.205, 1.24))
    m.join(P.box(.12, .006, .05, INK, 0, (.03, -.207, 1.16)))
    m.join(P.tube([(.09, -.2, 1.15), (.19, -.24, 1.05), (.2, -.05, 1.3), (.15, .14, 1.35)], .014, DARK, 8, .08))
    m.join(P.box(.36, .17, .56, pal("#CFCABD", .6), .04, (0, .21, 1.2)))
    return m.join(helmet(body).at(0, 0, 1.48))


def jump_seat():
    """Fold-down seat, back on y = 0, seat top at z = 0.46."""
    m = P.box(.46, .04, .95, GREY, .012, (0, -.02, .82))
    m.join(P.box(.40, .07, .55, "cloth", .03, (0, -.07, .76)))
    m.join(P.box(.26, .07, .17, "leather", .03, (0, -.07, 1.17)))
    m.join(P.box(.42, .4, .07, "cloth", .03, (0, -.27, .425)))
    m.join(P.box(.44, .4, .02, STEEL, .005, (0, -.27, .38)))
    for s in (-1, 1):
        m.join(P.rod((s*.2, -.4, .375), (s*.2, -.03, .12), .012, STEEL))
        m.join(P.box(.045, .012, .56, YELLOW, 0, (s*.1, -.112, .76)))
    m.join(P.box(.46, .1, .05, GREY, .01, (0, -.05, .1)))
    return m.join(P.box(.07, .03, .06, STEEL, .008, (0, -.12, .56)))


def toolbox(mat=RED):
    m = P.box(.42, .2, .18, mat, .015, (0, 0, .09))
    m.join(P.box(.43, .21, .02, DARK, 0, (0, 0, .13)))
    return m.join(P.tube([(-.1, 0, .18), (-.1, 0, .24), (.1, 0, .24), (.1, 0, .18)], .01, BLACK, 6, .02))


def towel(w=.3, h=.42, mat=TOWEL, seed=0):
    """Hangs from a bar at z = 0, in front of y = 0."""
    return cloth(w, h, 2, .014, mat, .95, seed).at(0, -.03, 0).join(P.rod((-w*.62, -.03, 0), (w*.62, -.03, 0), .008, CHROME))


def strap_coil(mat=YELLOW):
    """Cargo strap hung on a hook, facing -Y."""
    m = Mesh()
    for k in range(3):
        r = .07+.012*k
        m.join(P.tube([(-r, -.03-.012*k, 0), (-r*.8, -.03, -.3-.02*k), (0, -.035, -.36-.02*k), (r*.8, -.03, -.3-.02*k), (r, -.03-.012*k, 0), (0, -.03, .05), (-r, -.03-.012*k, 0)], .011, mat, 5, .05))
    return m.join(P.box(.05, .03, .09, STEEL, .006, (.06, -.06, -.18)))


def trolley():
    """Hand trolley, deck along Y, push bar at the -Y end."""
    m = P.box(.7, 1.05, .06, YELLOW, .012, (0, 0, .2))
    m.join(P.box(.62, .97, .012, "rubber", 0, (0, 0, .236)))
    for x in (-.27, .27):
        for y in (-.4, .4):
            m.join(P.wheel(.08, .045).at(x, y, .08))
            m.join(P.box(.06, .08, .06, STEEL, .008, (x, y, .15)))
    m.join(P.tube([(-.31, -.48, .22), (-.31, -.56, 1.02), (.31, -.56, 1.02), (.31, -.48, .22)], .018, DARK, 8, .08))
    m.join(P.rod((-.31, -.515, .6), (.31, -.515, .6), .014, DARK))
    return m.join(P.rod((-.2, -.56, 1.02), (.2, -.56, 1.02), .024, "rubber", 10))


_unit = itertools.count(1)


def rack_unit(w, h, d, name_col=GREEN, lights=("lightgreen",), fins=False):
    """Boxed machine that slides out on rails. Front on y = 0, body to +Y, centred in x and z."""
    m = P.box(w, d, h, pal("#A9A69E", .5, .2), .012, (0, d/2, 0))
    m.join(P.box(w*.94, .02, h*.9, PANEL, .006, (0, -.006, 0)))
    if fins:
        for k in range(int(w*.9/.035)):
            m.join(P.box(.008, .03, h*.42, DARK, 0, (-w*.43+.035*k, -.022, -h*.14)))
    else:
        for k in range(4):
            m.join(P.box(w*.45, .006, .01, INK, 0, (-w*.16, -.018, -h*.3+.03*k)))
        m.join(gauge(.035).at(w*.28, -.015, -h*.12))
    m.join(P.box(w*.94, .008, .03, name_col, 0, (0, -.018, h*.38)))
    for k, c in enumerate(lights):
        m.join(P.box(.05, .012, .018, c, 0, (w*.38-.07*k, -.02, h*.24)))
    m.join(label(.15, .05, text=f"Unit {next(_unit)}").at(-w*.27, -.016, h*.22))
    for s in (-1, 1):
        m.join(P.handle(h*.5, RED, .011, .045).turned("x", 90).turned("y", 90).at(s*w*.44, -.012, -h*.08))
    return m


def hatch(r=.55):
    """Round docking hatch facing -Y, centred: the ring on the wall, and the leaf that swings."""
    ring = P.lathe([(r+.12, 0), (r+.12, .05), (r+.02, .09), (r, .04), (r, -.02)], GREY, 40)
    m = P.cyl(r-.01, .02, GREY, 40).at(z=.02).join(P.lathe([(r, .04), (r*.93, .075), (r*.55, .10), (0, .11)], CREAM, 40))
    m.join(P.lathe([(r-.09, .072), (r-.09, .087), (r-.05, .085), (r-.05, .07)][::-1], GREEN, 40))
    for k in range(8):
        a = math.radians(45*k+22.5)
        m.join(P.box(.1, .07, .05, STEEL, .01, (r+.03, 0, .09)).turned("z", math.degrees(a)))
        ring.join(P.cyl(.014, .02, DARK, 6).at((r+.09)*math.cos(a+.2), (r+.09)*math.sin(a+.2), .06))
    m.join(P.lathe([(.12, .1), (.12, .13), (.10, .135)], STEEL, 20)).join(P.cyl(.1, .01, "glass", 20).at(0, 0, .122))
    m = m.turned("x", 90)
    w = valve(.17, YELLOW).at(0, -.12, -.26)
    m.join(w)
    for s in (-1, 1):
        m.join(P.handle(.22, YELLOW, .014, .06).turned("x", 90).turned("y", 90).at(s*.3, -.095, 0))
    return ring.turned("x", 90), m
