"""Decks, walls, doors and stairs for a ship too big for one room across the hull, and the hospital's own things."""
import math
import numpy as np
from shipkit import Mesh, T, chain, detail, fine, parts as K, prims, rot
from shipkit.mats import BLACK, BRASS, COPPER, DARK, GREEN, GREY, ORANGE, RED, STEEL, WHITE, YELLOW, pal
from wren import dray as D
from wren.dray import P

INSET, THICK = .16, .12
CLOTH, TEAL, MED = pal("#9FB7C4", .9), pal("#5E8F92", .8), pal("#3F6EA3", .5)
TYRE = pal("#1C1C1B", .85)                                    # from afar: no draw call of its own
SOFT, LIT, PANEL = pal("#D8D4CA", .5), pal("#1F5A57", .3), pal("#3E3F3E", .6)


class Decks:
    def __init__(self, ship, hull):
        self.ship, self.hull, self.ins = ship, hull, ship.inside
        self.y = lambda s: s-hull.o

    def hw(self, s, z, inset=INSET):
        return max(.05, self.hull.half_width(s, z, inset))

    # -------------------------------------------------------- floors, ceilings, hull lining
    def deck(self, z, h, s0, s1, floor=(), ceil=(), holes=(), doors=(), cuts=()):
        """One storey as a closed skin inside the hull. floor, ceil: (s0, s1, x0, x1) openings; holes: windows and doors; doors: only the ones people walk through; cuts: s of the walls across."""
        D.shell(self.ship, self.hull, s0, s1, z, z+h, INSET, holes, rows=6, step=2.6, floor_holes=floor, ceil_holes=ceil, skirt=True, cuts=cuts)
        self.floor_solid(z, s0, s1, floor)
        for port in (False, True):
            side = -1 if port else 1
            gaps = sorted(h_[:2] for h_ in doors if (h_[2]+h_[3] > 1) == port)
            edges = [s0]+[e for g in gaps for e in g]+[s1]
            for a, b in zip(edges[::2], edges[1::2]):
                n = max(1, round((b-a)/5))
                for k in range(n):
                    p, q = a+(b-a)*k/n, a+(b-a)*(k+1)/n
                    for lo, hi in ((z, z+.9), (z+.9, z+h)):
                        w = min(self.hw(s, t) for s in (p, q) for t in (lo+.02, min(hi, z+1.8)))
                        self.ship.solid((side*(w+.2), self.y((p+q)/2), (lo+hi)/2), (.4, q-p, hi-lo))
            s = 49.25-3.4*math.floor((49.25-s0-.4)/3.4)            # ribs between the windows
            while s < s1-.3:
                if not any(a-.85 < s < b+.85 for a, b in gaps):
                    self.rib(s, z, z+h, port)
                s += 3.4

    def rib(self, s, z0, z1, port, wide=.12, deep=.035, mat=GREY):
        side, rows = -1 if port else 1, []
        for z in np.linspace(z0+.10, z1, 4):
            x = self.hw(s, z)
            rows.append([(side*(x-d), self.y(s)+e*side, float(z)) for d, e in ((-.03, -wide/2), (deep, -wide/2+.02), (deep, wide/2-.02), (-.03, wide/2))])
        m = Mesh()
        for a, b in zip(rows, rows[1:]):
            m.add(a+b, [(k, k+1, k+5, k+4)[::-1] for k in range(3)], mat)
        self.ins.join(m)

    def floor_solid(self, z, s0, s1, holes=()):
        edges = sorted({s0, s1}.union(e for h in holes for e in h[:2]))
        for a, b in zip(edges, edges[1:]):
            w = max(self.hw(a, z, 0), self.hw(b, z, 0))
            for x0, x1, _, _ in _cuts(-w, w, -w, w, [h[2:] for h in holes if h[0]-1e-6 < (a+b)/2 < h[1]+1e-6]):
                self.ship.solid(((x0+x1)/2, self.y((a+b)/2), z-.06), (x1-x0, b-a, .12), kind="floor")

    def plate(self, z, s0, s1, holes=(), step=2.3):
        """Floor alone, fitted to the hull."""
        ss = self.hull.lines(step, [e for h in holes for e in h[:2]], s0, s1)
        for a, b in zip(ss, ss[1:]):
            wa, wb = self.hw(a, z, INSET-.04), self.hw(b, z, INSET-.04)
            for x0, x1, x2, x3 in _cuts(-wa, wa, -wb, wb, [h[2:] for h in holes if h[0]-1e-6 < (a+b)/2 < h[1]+1e-6]):
                self.ins.add([(x0, self.y(a), z), (x1, self.y(a), z), (x3, self.y(b), z), (x2, self.y(b), z)], [(0, 1, 2, 3)], "deck")
        self.floor_solid(z, s0, s1, holes)

    # -------------------------------------------------------- walls
    def cross(self, s, z0, z1, x0=None, x1=None, doors=(), mats=("lining", "lining"), rooms=()):
        """Wall across the ship from x0 to x1; None means out to the hull. doors: dicts, see door(). rooms: x of the walls that meet it, where its skirting parts."""
        y = self.y(s)
        zs = sorted({z0, z1}.union(np.linspace(z0, z1, 9).tolist(), [z0+d["h"] for d in doors]))
        for a, b in zip(zs, zs[1:]):
            la, lb = (x0, x0) if x0 is not None else (-self.hw(s, a, .13), -self.hw(s, b, .13))
            ra, rb = (x1, x1) if x1 is not None else (self.hw(s, a, .13), self.hw(s, b, .13))
            gaps = [(d["at"]-d["w"]/2, d["at"]+d["w"]/2) for d in doors if (a+b)/2 < z0+d["h"]]
            for p, q, r, t in _cuts(la, ra, lb, rb, gaps):
                for off, face, mat in ((-THICK/2, (0, 1, 2, 3), mats[0]), (THICK/2, (3, 2, 1, 0), mats[1])):
                    self.ins.add([(p, y+off, a), (q, y+off, a), (t, y+off, b), (r, y+off, b)], [face], mat)
        lo = x0 if x0 is not None else -self.hw(s, z0+1.4, 0)
        hi = x1 if x1 is not None else self.hw(s, z0+1.4, 0)
        inner = [min(self.hw(s, z0+.05), self.hw(s, z1-.05)) if e is None else abs(e) for e in (x0, x1)]
        x, w0 = lo, x0 if x0 is not None else -inner[0]
        def dress(a, b):
            es = [a]+[e for e in rooms if a+.1 < e < b-.1]+[b]
            for u, v in zip(es, es[1:]):
                self.dress(u, v, z0, z1, lambda t, e: (t, y+e*THICK/2), 0)
        for d in sorted(doors, key=lambda d: d["at"]):
            a, b = d["at"]-d["w"]/2, d["at"]+d["w"]/2
            self.box(x, a, y-THICK/2, y+THICK/2, z0, z1)
            self.box(a, b, y-THICK/2, y+THICK/2, z0+d["h"], z1)
            dress(w0, a-.08)
            x, w0 = b, b+.08
            self.door(d, (d["at"], y, z0), 0)
        self.box(x, hi, y-THICK/2, y+THICK/2, z0, z1)
        dress(w0, x1 if x1 is not None else inner[1])

    def dress(self, a, b, z0, z1, at, turn):
        """Skirting and upright joint strips on both faces of a flat wall."""
        if not fine() or b-a < .15:
            return
        n = max(1, round((b-a)/2.0))
        for e in (-1, 1):
            m, h, d = Mesh(), (b-a)/2, .011*e                      # front and top; its ends butt on door frames and walls
            m.add([(h, d, 0), (-h, d, 0), (-h, d, .10), (h, d, .10), (-h, 0, .10), (h, 0, .10)], [(0, 1, 2, 3)[::e], (3, 2, 4, 5)[::e]], DARK)
            x, y = at((a+b)/2, e)
            self.ins.join(m.turned("z", -turn).at(x, y, z0))
            for k in range(1, n):
                x, y = at(a+(b-a)*k/n, e)
                g = Mesh()
                g.add([(u, v*e, w) for u, v in ((-.025, 0), (-.025, .008), (.025, .008), (.025, 0)) for w in (z0+.10, z1)], [(2*i, 2*i+1, 2*i+3, 2*i+2)[::e] for i in range(3)], GREY)
                self.ins.join(g.turned("z", -turn).at(x, y, 0))

    def long(self, x, s0, s1, z0, z1, doors=(), mats=("lining", "lining"), rail=True):
        """Wall along the ship at x. mats: port face, starboard face. `at` in doors is s."""
        cuts = sorted((d["at"]-d["w"]/2, d["at"]+d["w"]/2, d["h"]) for d in doors)
        spans, s = [], s0
        for a, b, h in cuts:
            spans += [(s, a, z0), (a, b, z0+h)]
            s = b
        spans.append((s, s1, z0))
        for a, b, lo in spans:
            if b-a < .02:
                continue
            ya, yb = self.y(a), self.y(b)
            for off, face, mat in ((-THICK/2, (3, 2, 1, 0), mats[0]), (THICK/2, (0, 1, 2, 3), mats[1])):
                self.ins.add([(x+off, ya, lo), (x+off, yb, lo), (x+off, yb, z1), (x+off, ya, z1)], [face], mat)
            self.box(x-THICK/2, x+THICK/2, ya, yb, lo, z1)
            if lo == z0:
                self.dress(a+(.08 if a > s0 else 0), b-(.08 if b < s1 else 0), z0, z1, lambda t, e: (x+e*THICK/2, self.y(t)), 90)
                if rail and b-a > .7:
                    for sd in (-1, 1):
                        self.ins.join(P.box(.05, b-a-.24, .12, GREEN, .012, (x+sd*(THICK/2+.03), (ya+yb)/2, z0+.92)))
        for d in doors:
            self.door(d, (x, self.y(d["at"]), z0), 90)

    def box(self, x0, x1, y0, y1, z0, z1, kind="wall"):
        if min(x1-x0, y1-y0, z1-z0) > .01:
            self.ship.solid(((x0+x1)/2, (y0+y1)/2, (z0+z1)/2), (x1-x0, y1-y0, z1-z0), kind=kind)

    def door(self, d, pos, turn):
        """d: name, at, w, h, joins; optional leaf=False (open arch), slide, airtight, stripe."""
        w, h = d["w"], d["h"]
        fr = P.door_frame(w, h, THICK+.08, d.get("frame", GREY), .08)
        fr.join(P.box(w, THICK+.06, .012, STEEL, 0, (0, 0, .006)))
        if fine() and d.get("leaf", True):                         # a switch on each side
            for e in (-1, 1):
                y = e*(THICK/2+.008)
                fr.join(P.box(.09, .02, .15, BLACK, .006, (w/2+.2, y, 1.25))).join(P.lathe([(.022, 0), (.022, .006), (.014, .010), (0, .010)], "lightgreen", 9).turned("x", -90*e).at(w/2+.2, y+e*.010, 1.27))
        self.ins.join(fr.turned("z", turn), T(*pos))
        if not d.get("leaf", True):
            return
        p = self.ship.part(d["name"], pos, where="inside")
        p.join(D.leaf(w+.03, h-.01, d.get("stripe", GREEN), win=(.36, .56) if w > 1.1 else (.28, .48), z=1.55, flush=True).at(z=.016).turned("z", turn))
        sl = d.get("slide", 1)*(w+.03)
        self.ship.moves(p, d["name"], slide=sl, axis="y" if turn else "x")
        self.ship.door(d["name"], pos, (w, h), d["joins"], d.get("airtight", False))
        self.ship.solid((pos[0], pos[1], pos[2]+h/2), (.06, w, h) if turn else (w, .06, h), door=d["name"])

    # -------------------------------------------------------- things
    def put(self, m, x, s, z, turn=0, solid=True, low=None):
        """Place furniture and give it one box to bump into. low: only count parts below this height."""
        m = m.turned("z", turn).at(x, self.y(s), z)
        self.ins.join(m)
        if solid:
            v = np.asarray(m.v)
            if low is not None:
                v = v[v[:, 2] < z+low]
            a, b = v.min(0), v.max(0)
            self.box(a[0], b[0], a[1], b[1], z, max(b[2], z+.1), "furniture")

    def wall_put(self, m, s, z, side, solid=True, deep=0.0):
        """Furniture with its back (y = 0) to the hull side. m may be a function of `back`: height above the floor -> how far behind it the lining lies."""
        x = min(self.hw(s, z+.05), self.hw(s, z+1.8))-deep
        if callable(m):
            m = m(lambda h: self.hw(s, z+h)-x)
        self.put(m, side*x, s, z, 90*side, solid)

    def stair(self, x, s0, run, z0, z1, w=1.3):
        rise = z1-z0
        self.ins.join(P.steps(rise, run, w, round(rise/.2)).at(x, self.y(s0), z0))
        for e in (-1, 1):                                          # shoes at the foot, brackets at the head
            self.ins.join(P.box(.10, .24, .02, YELLOW, .004, (x+e*(w/2+.02), self.y(s0)+.06, z0+.010)))
            self.ins.join(P.box(.10, .04, .22, YELLOW, .004, (x+e*(w/2+.02), self.y(s0)+run-.01, z1-.13)))
            for t, h in ((.1, .95), (run-.05, rise+.9)):
                self.ins.join(D.knob(.022).at(x+e*(w/2+.02), self.y(s0)+t, z0+h))
        a = math.atan2(rise, run)
        ln = math.hypot(rise, run)
        c = np.array([x, self.y(s0)+run/2, z0+rise/2])+np.array([0, math.sin(a), -math.cos(a)])*.05
        self.ship.solid(c, (w, ln, .1), rot("x", math.degrees(a)), "ramp")

    def guard(self, s0, s1, x0, x1, z, open_end=1):
        """Yellow rail round a stair hole, open at one end (+1 towards the nose)."""
        a, b = self.y(s0), self.y(s1)
        far, near = (a, b) if open_end > 0 else (b, a)
        g = .06
        pts = [(x0-g, near, z+1.05), (x0-g, far, z+1.05), (x1+g, far, z+1.05), (x1+g, near, z+1.05)]
        self.ins.join(P.rail(pts, .025, YELLOW, True, z))
        for p in (pts[0], pts[3]):
            self.ins.join(D.knob().at(*p))
        for h, r in ((.55, .015), (.06, .012)):
            self.ins.join(P.tube([(p[0], p[1], z+h) for p in pts], r, YELLOW, 6, .05))
        self.box(x0-g-.03, x0-g+.03, a, b, z, z+1.05, "rail")
        self.box(x1+g-.03, x1+g+.03, a, b, z, z+1.05, "rail")
        self.box(x0-g, x1+g, far-.03, far+.03, z, z+1.05, "rail")

    def lights(self, name, s0, s1, z, xs=(-.8, .8), every=3.2, warm=False, energy=1.0):
        n = max(1, round((s1-s0)/every))
        for k in range(n):
            s = s0+(s1-s0)*(k+.5)/n
            for x in xs:
                self.ins.join(P.strip_light(1.4, .14, "lightwarm" if warm else "light").at(x, self.y(s), z))
        m = max(1, round((s1-s0)/7))
        for k in range(m):
            self.ship.lamp(f"light_{name}_{k+1}", (sum(xs)/len(xs), self.y(s0+(s1-s0)*(k+.5)/m), z-.75),
                           "#FFE6C4" if warm else "#FFF4E0", energy*4, 13)

    def beam(self, s, z, mat="lining"):
        """One ceiling beam, its ends out of sight behind the lining."""
        self.ins.join(P.box(2*max(self.hw(s, z), self.hw(s, z-.1))+.06, .2, .1, mat, .02, (0, self.y(s), z-.05)))

    def beams(self, s0, s1, z, every=3.2, mat="lining"):
        """Shallow ceiling beams, as in the Tern's cabin."""
        n = max(1, round((s1-s0)/every))
        for k in range(1, n):
            s = s0+(s1-s0)*k/n
            self.beam(s, z, mat)

    def pipes(self, runs, s0, s1, z):
        """Pipes along the ceiling from wall to wall, collared at the ends and hung every few metres. runs: (x, radius, material)."""
        for x, r, c in runs:
            zz = z-r-.06
            self.ins.join(D.pipe([(x, self.y(s0), zz), (x, self.y(s1), zz)], r, c, 0))
            for s in np.linspace(s0, s1, max(2, round((s1-s0)/2.4)+1))[1:-1]:
                self.ins.join(P.lathe([(r+.001, -.02), (r+.008, -.02), (r+.008, .02), (r+.001, .02)], STEEL, 10).turned("x", 90).at(x, self.y(s), zz))
                self.ins.join(P.box(.03, .03, .06, STEEL, 0, (x, self.y(s), z-.03)))


def _cuts(a0, a1, b0, b1, gaps):
    """Split the strip a0..a1 (near edge) / b0..b1 (far edge) round gaps."""
    out, x, xb = [], a0, b0
    for g0, g1 in sorted(gaps):
        if g0 > x+.005:
            out.append((x, g0, xb, g0))
        x = xb = g1
    if a1 > x+.005:
        out.append((x, a1, xb, b1))
    return out


# ------------------------------------------------------------ hospital things
def castor(r=.055, fork=.05):
    """Small wheel in its fork, standing on z = 0 below the point it carries."""
    m = prims.lathe([(r, -.015), (r, .015)], "rubber", 8, True, True).turned("y", 90).at(0, 0, r)
    return m.join(P.box(.040, .024, r+fork, STEEL, 0, (0, 0, r*1.0+(r+fork)/2+.01)))


def monitor(w=.32, h=.22, bar=True):
    """Screen in a deep case facing +Y, its back at y = 0, centred."""
    m = P.box(w, .05, h, BLACK, .012, (0, .025, 0)).join(P.box(w-.04, .003, h-.05, LIT, 0, (0, .051, .008)))
    if fine():
        n = 5
        for k, (z, c) in enumerate(((h*.24, "lightgreen"), (.0, "lightamber"))[:2 if w > .3 else 1]):         # two traces
            pts = [(-w*.38+w*.5*i/(n-1), z+(h*.10 if i == 2 else -h*.04 if i == 3 else 0)) for i in range(n)]
            for a, b in zip(pts, pts[1:]):
                q = np.array([b[1]-a[1], a[0]-b[0]])
                q = q/np.linalg.norm(q)*.0022
                m.add([(a[0]-q[0], .0535, a[1]-q[1]), (b[0]-q[0], .0535, b[1]-q[1]), (b[0]+q[0], .0535, b[1]+q[1]), (a[0]+q[0], .0535, a[1]+q[1])], [(0, 1, 2, 3)], c)
        for k in range(3):
            m.join(P.box(.035, .004, .022, (GREEN, YELLOW, MED)[k], 0, (w*.34, .053, h*.26-k*.05)))
    return m


def bed(cover=MED, monitor_=True, back=None, seed=0):
    """Ward bed, head at the wall (y = 0), foot towards +Y, on castors; a service rail with gas, light and monitor on the wall behind."""
    back = back or (lambda h: 0.0)
    m = D.mattress(1.90, .80, .14).at(0, -.40, .54).join(D.blanket(1.25, .80, .11, cover, seed, .18, both=True).at(.31, -.40, .686)).join(D.pillow(.36, .56, .12).at(-.70, 0, .676))
    m.join(P.box(1.92, .78, .03, STEEL, 0, (0, 0, .525)))
    for e in (-1, 1):
        m.join(P.box(1.96, .035, .05, SOFT, .008, (0, e*.40, .515))).join(P.box(1.96, .03, .04, STEEL, 0, (0, e*.36, .20)))
        if fine():                                                 # folding side rails, lifting arms
            m.join(P.tube([(-.62, e*.43, .53), (-.62, e*.43, .84), (.10, e*.43, .84), (.10, e*.43, .53)], .011, STEEL, 6))
            m.join(P.rod((-.60*e, e*.35, .20), (.40*e, e*.35, .51), .016, DARK, 5))
    for x, top in ((-.99, .98), (.99, .84)):                       # end frames run down to the castors
        m.join(P.tube([(x, -.40, .15), (x, -.40, top-.10), (x, -.32, top), (x, .32, top), (x, .40, top-.10), (x, .40, .15)], .018, STEEL, 6))
        m.join(P.box(.022, .74, .30, SOFT, .010, (x, 0, top-.19)))
        for e in (-1, 1):
            m.join(castor().at(x, e*.40, 0))
    m = m.turned("z", 90).at(0, 1.16, 0)
    if monitor_ and fine():
        b = max(0, back(1.45))
        m.join(P.box(1.0, .07, .22, pal("#C9D3D6", .4), .012, (0, .05, 1.45)))
        for x in (-.34, .34):
            m.join(P.box(.07, b+.03, .14, GREY, 0, (x, .015-b/2, 1.45)))
        for k, c in enumerate((WHITE, YELLOW)):                    # gas outlets in coloured rings
            m.join(P.lathe([(.032, .004), (.020, .018), (0, .016)], [c, BLACK], 6).turned("x", -90).at(-.36+k*.10, .085, 1.45))
        m.join(P.box(.62, .05, .035, "lightwarm", 0, (-.05, .055, 1.5785)))
        m.join(P.tube([(.36, .06, 1.55), (.36, .06, 1.70), (.36, .14, 1.76)], .012, STEEL, 6)).join(monitor().at(.36, .13, 1.80))
        m.join(P.tube([(.02, .085, 1.45), (.02, .15, 1.36), (.10, .16, 1.10), (.30, .20, .98)], .007, BLACK, 5))
    return m


def screen_curtain(length, h=2.1, mat=CLOTH, ceil=2.8, rail=3.3, folds=6):
    """Bed curtain on a rail along Y from 0, hung from the ceiling on rods."""
    c = D.curtain(length, h-.36, mat, folds, .045).turned("z", 90).at(0, length/2+.05, .32)
    c.join(P.rod((0, 0, h-.020), (0, rail, h-.020), .012, STEEL, 6))
    for y in np.linspace(.12, rail-.05, 3):
        c.join(P.rod((0, y, h-.02), (0, y, ceil), .006, STEEL, 5)).join(P.box(.05, .05, .012, STEEL, 0, (0, y, ceil-.006)))
    return c


def stretcher(cover=MED):
    """Wheeled stretcher along Y: jointed mattress with straps, crossed legs, push bars."""
    top, r = pal("#C9CCCB", .4, .5), .0
    m = D.pad(.56, 1.32, .09, cover, .03).at(0, -.27, .905).join(D.pad(.56, .62, .09, cover, .03).turned("x", 18).at(0, .67, .995))
    for s in (-1, 1):
        m.join(P.rod((s*.29, -.95, .84), (s*.29, .42, .84), .018, top, 8)).join(P.rod((s*.29, .42, .84), (s*.29, .98, 1.02), .018, top, 8))
        m.join(P.rod((s*.25, -.80, .13), (s*.25, .62, .82), .015, STEEL, 6)).join(P.rod((s*.22, .80, .13), (s*.22, -.62, .82), .015, STEEL, 6)).join(P.rod((s*.27, .09, .485), (s*.20, .09, .485), .022, DARK, 8))
        for y in (-.80, .80):
            m.join(castor(.075, .02).at(s*.25, y, 0))
        if fine():
            m.join(P.tube([(s*.29, -.30, .84), (s*.33, -.26, .99), (s*.33, .22, .99), (s*.29, .26, .84)], .009, STEEL, 6))
    for y, h in ((-.62, .84), (.62, .904)):                        # the legs' heads run on bars under the frame
        m.join(P.rod((-.27, y, .82), (.27, y, .82), .014, STEEL, 6))
        for s in (-1, 1):
            m.join(P.rod((s*.27, y, .81), (s*.29, y, h), .014, STEEL, 6))
    for y in (-.95, -.5, 0, .42):
        m.join(P.rod((-.29, y, .84), (.29, y, .84), .012, top, 6))
    for y in (-.80, .80):
        m.join(P.rod((-.25, y, .13), (.25, y, .13), .014, STEEL, 6))
    m.join(P.tube([(-.29, -.95, .84), (-.22, -1.08, .93), (.22, -1.08, .93), (.29, -.95, .84)], .014, BLACK, 6))
    for y in (-.62, .10):
        m.join(P.box(.575, .055, .006, BLACK, 0, (0, y, .953))).join(P.box(.07, .07, .012, STEEL, .003, (.12, y, .958)))
        for s in (-1, 1):
            m.join(P.box(.006, .055, .10, BLACK, 0, (s*.285, y, .905)))
    return m


def theatre_table():
    """Operating table: lifting column with bellows, jointed top, arm board, hand control on its hook."""
    m = D.pad(.62, .95, .10, SOFT, .04).at(0, 0, .05)
    m.join(P.lathe([(.20, .10), (.20, .16)]+[(.15+.02*(k % 2), .18+.07*k) for k in range(6)]+[(.17, .62), (.17, .74)], [STEEL, STEEL]+[BLACK]*5+[STEEL, STEEL], 18))
    m.join(P.box(.42, 1.3, .06, STEEL, .012, (0, 0, .77)))
    for y, ln, a in ((-.70, .60, 0), (-.02, .74, 0), (.66, .58, 6)):
        m.join(P.box(.54, ln-.02, .03, STEEL, .006).join(D.pad(.54, ln-.03, .08, BLACK, .025).at(0, 0, .054)).turned("x", a).at(0, y, .815+(.03 if a else 0)))
    for e in (-1, 1):
        m.join(P.box(.012, 1.5, .03, STEEL, 0, (e*.285, 0, .805)))
        for y in (-.5, .1, .5):
            m.join(P.box(.03, .04, .02, STEEL, 0, (e*.27, y, .805)))
    m.join(P.box(.52, .16, .02, STEEL, .004, (.54, .52, .835)).join(D.pad(.50, .14, .05, BLACK, .02).at(.55, .52, .87)))
    if fine():
        m.join(P.box(.05, .025, .13, DARK, .006, (-.31, -.2, .73))).join(P.box(.02, .004, .02, "lightgreen", 0, (-.31, -.214, .765)))
        m.join(P.tube([(-.31, -.2, .67), (-.33, -.12, .45), (-.22, -.05, .40), (-.16, 0, .52)], .006, BLACK, 5, .08))
        for x in (-.24, .24):
            for y in (-.40, .40):
                m.join(P.cyl(.035, .03, "rubber", 10).at(x, y, -.0))
    return m


def theatre_lamp(z):
    """Pair of round lamps on jointed arms, ceiling at z = 0, light heads z metres below."""
    m = P.lathe([(.16, 0), (.16, -.02), (.10, -.07), (.045, -.09), (.045, -.30), (0, -.30)][::-1], WHITE, 18)
    for s in (-1, 1):
        zz = -.20-.06*s
        ex, ey = s*.62, s*.2
        m.join(P.cyl(.065, .07, WHITE, 14, bevel=.01).at(0, 0, zz-.035)).join(P.rod((0, 0, zz), (ex, ey, zz), .024, WHITE, 8)).join(P.cyl(.04, .09, WHITE, 12, bevel=.01).at(ex, ey, zz-.05))
        m.join(P.rod((ex, ey, zz), (ex, ey, -z+.20), .018, WHITE, 8))
        m.join(P.tube([(ex-.30, ey, -z+.05), (ex-.30, ey, -z+.17), (ex-.22, ey, -z+.22), (ex+.22, ey, -z+.22), (ex+.30, ey, -z+.17), (ex+.30, ey, -z+.05)], .014, STEEL, 6))
        h = P.lathe([(.30, .0), (.34, .010), (.355, .04), (.33, .08), (.20, .13), (.08, .15), (0, .15)], WHITE, 24)
        h.join(P.lathe([(0, .012), (.30, .012), (.30, 0)], [GREY, GREY], 24).flipped())
        for k in range(7):
            a = k*math.pi/3
            r = .20 if k < 6 else 0
            h.join(P.lathe([(.075, .012), (.075, .002), (.066, .002)], STEEL, 12).flipped()).join(P.lathe([(.066, .004), (0, .004)], "light", 12).at(r*math.cos(a), r*math.sin(a), 0)) if k == 6 else h.join(P.lathe([(.070, .004), (0, .004)], "light", 12).at(r*math.cos(a), r*math.sin(a), 0))
        h.join(P.cyl(.016, .12, BLACK, 8).at(0, 0, -.12))
        m.join(h.at(ex, ey, -z))
    return m


# ---- bench instruments, each standing on z = 0, front +Y
def microscope():
    m = P.box(.17, .24, .028, D.CABINET, .008, (0, 0, .014)).join(P.box(.06, .055, .27, D.CABINET, .012, (0, -.08, .155)))
    m.join(P.box(.07, .15, .05, D.CABINET, .012, (0, -.02, .285))).join(P.box(.13, .13, .012, BLACK, .003, (0, .03, .115))).join(P.box(.04, .06, .03, BLACK, 0, (0, -.03, .10)))
    m.join(P.cyl(.030, .035, STEEL, 12).at(0, .03, .225))
    for a in (-22, 0, 22):
        m.join(P.cyl(.009, .05, (YELLOW, STEEL, RED)[(a+22)//22], 8, r2=.013).turned("y", a).at(math.sin(math.radians(a))*-.02+a*-.0009, .03, .178))
    m.join(P.cyl(.024, .06, D.CABINET, 10).turned("x", -40).at(0, .02, .30))
    for e in (-1, 1):
        m.join(P.rod((e*.022, .055, .35), (e*.026, .115, .42), .013, BLACK, 8)).join(P.cyl(.024, .02, BLACK, 10).turned("y", 90*e).at(e*.03, -.08, .08))
    return m.join(P.box(.05, .05, .006, "lightwarm", 0, (0, .03, .031)))


def spinner():
    """Bench centrifuge: rounded tub, lid with a port, timer dial."""
    r = lambda g, z: [(x, y, z) for x, y in P.rounded(.36-2*g, .36-2*g, .07, 3)]
    m = D.loops([r(.02, .015), r(0, .03), r(0, .19), r(.012, .205)], WHITE, True, True)
    m.join(P.lathe([(.155, .205), (.155, .222), (.13, .238), (.045, .243), (0, .243)], [STEEL, WHITE, WHITE, BLACK], 12))
    m.join(P.box(.30, .010, .08, PANEL, .003, (0, .180, .09))).join(P.box(.09, .004, .035, LIT, 0, (-.07, .186, .10)))
    m.join(P.lathe([(.022, 0), (.020, .018), (0, .018)], STEEL, 10).turned("x", -90).at(.05, .185, .09)).join(P.box(.02, .006, .02, "lightgreen", 0, (.115, .186, .09)))
    for x in (-.13, .13):
        for y in (-.13, .13):
            m.join(P.cyl(.015, .016, "rubber", 8).at(x, y, 0))
    return m


def analyser():
    """Blood analyser: sloping front with a screen, sample tray, vents and a bottle on its side."""
    m = P.slab([(-.18, .0), (.18, 0), (.18, .10), (.10, .34), (-.18, .34)], -.21, .21, WHITE).moved(np.array([[0, 0, 1, 0], [1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 0, 1.0]]))
    m.join(monitor(.22, .15).turned("x", 18).at(-.07, .118, .235))
    for k in range(3):
        m.join(P.box(.03, .012, .03, (GREEN, YELLOW, RED)[k], .003).turned("x", 18).at(.10+k*.035, .140, .22))
    m.join(P.box(.26, .09, .018, STEEL, .003, (-.04, .215, .03)))
    for k in range(5):
        m.join(P.cyl(.009, .05, (RED, RED, YELLOW)[k % 3], 6).at(-.14+k*.05, .215, .039))
    for k in range(4):
        m.join(P.box(.16, .008, .008, BLACK, 0, (.02, .1815, .055+k*.013)))
    return m


def tubes():
    """Rack of sample tubes with coloured caps."""
    m = Mesh()
    for z in (.006, .05, .085):
        m.join(P.box(.26, .10, .006, D.CABINET, 0, (0, 0, z)))
    for e in (-1, 1):
        m.join(P.box(.008, .10, .09, D.CABINET, 0, (e*.128, 0, .045)))
    for k in range(5):
        if k != 3:
            m.join(P.lathe([(.011, .009), (.011, .124), (.013, .125), (.013, .145), (0, .145)], [pal(("#C9B7A0", "#B8473A", "#D9C98A")[k % 3], .3)]*2+[(RED, MED, YELLOW)[k % 3]]*2, 6).at(-.10+k*.05, 0, 0))
    return m


def bench(w=2.0, d=.6, gear=True, seed=1, back=0.0):
    """Laboratory bench: cupboards and drawers under a worktop with a raised back, instruments standing on it; wall at y = 0."""
    rng = np.random.default_rng(seed)
    n = max(2, round(w/.62))
    m = D.cupboard(w, d-.045, .885, 0, n, handle=DARK, back=max(0, back-.03)).join(D.counter(w+.02, d, .92, back=back))
    if fine():
        m.join(P.box(w, .014, .10, D.WORKTOP, .003, (0, .008-back, .97)))
        if gear:
            things = [microscope, spinner, analyser, tubes]
            k, x = int(rng.integers(4)), -w/2+.32
            while x < w/2-.2:
                m.join(things[k % 4]().at(x, d*.47, .92))
                x += (.42, .50, .52, .40)[k % 4]+.12
                k += 1
    return m


def scanner_ring():
    """Body scanner: rounded ring on a plinth with a lit inner band, a couch on rails sliding through along Y, controls on the cheek."""
    prof = [(.44, -.27), (.50, -.34), (.88, -.34), (.97, -.30), (1.02, -.20), (1.02, .20), (.97, .30), (.88, .34), (.50, .34), (.44, .27)]
    m = P.lathe(prof, WHITE, 40)
    m.join(P.lathe([(.44, .27), (.44, .05), (.445, .05), (.445, -.05), (.44, -.05), (.44, -.27)], [SOFT, SOFT, "lightgreen", SOFT, SOFT], 40))
    m = m.turned("x", 90).at(0, 0, 1.08)
    m.join(D.pad(1.5, .74, .34, WHITE, .06).at(0, 0, .17))
    if fine():
        for a in range(8):                                         # cover screws, seam and lamps on the front
            t = a*math.pi/4+.39
            m.join(P.lathe([(.014, 0), (.014, .005), (0, .005)], STEEL, 6).turned("x", -90).at(.90*math.cos(t), .338, 1.08+.90*math.sin(t)))
        m.join(monitor(.30, .20).at(0, .30, 1.84))
        for e in (-1, 1):
            m.join(P.box(.12, .02, .22, PANEL, .006, (e*.68, .335, 1.08)))
            for k, c in enumerate(("lightgreen", "lightamber", RED)):
                m.join(P.lathe([(.016, 0), (.016, .008), (0, .010)], c, 8).turned("x", -90).at(e*.68, .345, 1.14-k*.055))
        m.join(D.pipe([(.55, -.28, .30), (.55, -.50, .30), (.55, -.50, .0)], .035, BLACK, .10))
    m.join(P.box(.42, 1.7, .64, SOFT, .03, (0, 1.25, .32))).join(P.box(.50, 1.9, .05, STEEL, .010, (0, 1.20, .665)))
    m.join(P.box(.50, 2.5, .04, SOFT, .010, (0, .80, .735))).join(D.pad(.48, 2.4, .07, MED, .028).at(0, .80, .785)).join(D.pillow(.44, .30, .08).at(0, -.28, .815))
    for e in (-1, 1):
        m.join(P.box(.03, 1.9, .03, STEEL, 0, (e*.18, 1.20, .703)))
    return m


def tank(r, h, color="#DAD7CF", hoops=3, back=0.0):
    """Upright pressure vessel on three legs: domed ends, bolted manhole, gauge, valve, a pipe from the top into the wall behind (y = -r)."""
    c, n = pal(color, .4), 28
    dome = [(r*math.sin(t), h-.10-r*.45+r*.45*math.cos(t)) for t in np.linspace(math.pi/2, 0, 6)]
    foot = [(r*math.sin(t), .30+r*.45-r*.45*math.cos(t)) for t in np.linspace(0, math.pi/2, 6)]
    m = P.lathe(foot+dome, c, n)
    for k in range(hoops):
        z = .5+r*.45+(h-1-r*.9)*k/max(1, hoops-1)
        m.join(P.lathe([(r, z-.04), (r+.018, z-.03), (r+.018, z+.03), (r, z+.04)], STEEL, n))
    for k in range(3):
        a = k*2.094+math.pi/6
        x, y = (r-.05)*math.cos(a), (r-.05)*math.sin(a)
        m.join(P.box(.09, .09, .62, DARK, .008, (x, y, .31))).join(P.box(.18, .18, .02, DARK, .003, (x, y, .01)))
    if fine():
        z = h*.42                                                  # manhole, facing +Y
        m.join(P.lathe([(.17, 0), (.17, .05), (.205, .052), (.205, .080), (.19, .085), (0, .10)], [c, STEEL, STEEL, STEEL, STEEL], 18).turned("x", -90).at(0, r-.03, z))
        for k in range(8):
            a = k*math.pi/4
            m.join(P.cyl(.012, .012, DARK, 6).turned("x", -90).at(.188*math.cos(a), r+.05, z+.188*math.sin(a)))
        m.join(P.cyl(.016, .074, STEEL, 8).turned("x", -90).at(0, r-.01, h*.68)).join(D.gauge(.07).at(0, r+.045, h*.68))
        t = h-.10
        m.join(D.pipe([(0, 0, t-.02), (0, 0, t+.16), (0, -r-back, t+.16)], .045, STEEL, .12)).join(D.valve(.09).at(0, .02, t+.07))
        m.join(D.pipe([(r*.5, r*.55, .42), (r*.5, r*.55, 0)], .032, COPPER, 0))
    return m


def reactor():
    """The ship's reactor: a flanged, coiled vessel with a glowing sight band in a yellow guard rail, eight ribs, a control desk in front (+Y)."""
    body, cap = pal("#8C8D8A", .38, .6), pal("#C9C5BB", .45)
    m = P.lathe([(1.35, 0), (1.35, .10), (1.28, .14), (1.28, .40), (1.05, .60), (1.05, .92)], [DARK, DARK, body, body, body], 40)
    m.join(P.lathe([(1.05, .92), (1.16, .925), (1.16, 1.00), (1.00, 1.01), (1.00, 1.22), (1.16, 1.23), (1.16, 1.305), (1.05, 1.31)], [STEEL, STEEL, STEEL, "lightamber", STEEL, STEEL, STEEL], 40))
    m.join(P.lathe([(1.05, 1.31), (1.05, 1.80), (1.12, 1.81), (1.12, 1.90), (.95, 2.04), (.62, 2.14), (.62, 2.22), (0, 2.22)], [cap, STEEL, STEEL, cap, cap, STEEL, STEEL], 40))
    for k in range(8):
        a = math.radians(k*45+22.5)
        m.join(P.box(.09, .16, 1.62, pal("#8F8E88", .5), .012, (0, 0, 0)).turned("z", math.degrees(a)-90).at(1.20*math.cos(a), 1.20*math.sin(a), .95))
        m.join(P.box(.20, .26, .05, DARK, .006).turned("z", math.degrees(a)-90).at(1.30*math.cos(a), 1.30*math.sin(a), .125))
    if fine():
        for z in (.70, .79, 1.44, 1.53, 1.62):          # copper coils round the vessel, clear of the ribs
            m.join(P.lathe([(1.05+.030*math.cos(t), z+.030*math.sin(t)) for t in np.linspace(-1.57, 1.57, 3)], COPPER, 36))
        for k in range(12):
            a = k*math.pi/6
            c, s = math.cos(a), math.sin(a)
            m.join(P.cyl(.020, .022, DARK, 6).at(1.115*c, 1.115*s, 1.305)).join(P.cyl(.014, .23, STEEL, 6).at(1.115*c, 1.115*s, 1.0))
        for k in range(4):                                         # pipes from the head into the ceiling
            a = math.radians(45+90*k)
            c, s = math.cos(a), math.sin(a)
            m.join(D.pipe([(.36*c, .36*s, 2.20), (.36*c, .36*s, 2.80)], (.10, .06)[k % 2], (COPPER, STEEL)[k % 2], 0))
        pts = [(1.95*math.cos(k*math.pi/4+.39), 1.95*math.sin(k*math.pi/4+.39)) for k in range(9)]
        for a, b in zip(pts, pts[1:]):
            m.join(P.rod((*a, 1.02), (*b, 1.02), .024, YELLOW, 8)).join(P.rod((*a, .55), (*b, .55), .014, YELLOW, 6)).join(P.rod((*a, 0), (*a, 1.02), .022, YELLOW, 8)).join(P.lathe([(.055, 0), (.055, .010), (.024, .014)], YELLOW, 10).at(*a, 0))
        d = P.box(.90, .32, .86, D.CABINET, .015, (0, 0, .43)).join(P.box(.94, .40, .05, PANEL, .008).turned("x", -24).at(0, .02, .93))
        d.join(P.box(.04, .06, .5, DARK, 0, (-.40, -.18, .4)))
        for j in range(3):
            d.join(D.gauge(.06).turned("x", 90-24).at(-.30+j*.16, .02, .96)) if j < 2 else None
        d.join(monitor(.34, .20).turned("x", 66).at(.20, .035, .955))
        for j in range(6):
            d.join(P.cyl(.012, .02, ("lightgreen", "lightgreen", "lightamber")[j % 3], 7).turned("x", -24).at(-.36+j*.06, .14, .915))
        m.join(d.at(0, 2.32, 0))
        for x in (-.2, 0, .2):                                     # cables under a cover to the vessel
            m.join(P.tube([(x, 2.18, .30), (x, 2.05, .05), (x*.8, 1.35, .05)], .022, (BLACK, RED, BLACK)[round(x*5)+1], 6, .05))
        m.join(P.box(.60, .62, .05, DARK, .012, (0, 1.72, .045)))
    return m


def suit_place(back=None):
    """One place in the suit room, wall at y = 0: a board with a shelf for the helmet, the suit on its hook, boots on a tray."""
    b = max(0, (back or (lambda h: 0.0))(2.1))
    m = P.box(.74, .03, 2.0, D.CABINET, .006, (0, .015, 1.12)).join(P.box(.74, .34, .03, GREEN, .006, (0, .185, 1.985))).join(P.box(.66, b+.02, .06, GREY, 0, (0, -b/2, 2.05)))
    for x in (-.33, .33):
        m.join(P.box(.03, .26, .03, STEEL, 0).turned("x", 40).at(x, .11, 1.87)).join(P.box(.04, .04, .14, GREY, 0, (x, .02, .06)))
    if not fine():
        return m
    m.join(D.suit().at(0, .025, 0)).join(D.helmet().at(0, .185, 2.0))
    return m.join(P.box(.44, .34, .03, "rubber", .006, (0, .20, .115))).join(P.box(.44, .30, .10, D.CABINET, .004, (0, .18, .05))).join(D.boots().at(0, .05, .128))


# ------------------------------------------------------------ under the ship
def wheel(r, w, side):
    """Tyre on a bolted hub, axle along X. side: the way people see it from, the other is a plain disc."""
    h = [(0, w*.40), (r*.16, w*.40), (r*.18, w*.30), (r*.42, w*.22), (r*.52, w*.30), (r*.60, w*.40)]
    p = [(r*.60, -w*.40), (r*.80, -w*.50), (r*.93, -w*.46), (r, -w*.32), (r, -w*.12), (r*.975, -w*.10), (r*.975, w*.10-.0), (r, w*.12), (r, w*.32), (r*.93, w*.46), (r*.80, w*.50), (r*.60, w*.40)]
    n = 32 if fine() else 16
    m = P.lathe(p, "rubber" if fine() else TYRE, n)
    m.join(P.lathe(h[::-1], [SOFT, SOFT, DARK, STEEL, STEEL], n)).join(P.lathe([(0, -w*.34), (r*.60, -w*.34)], DARK, n))
    if fine():
        for k in range(10):
            a = k*math.pi/5
            m.join(P.cyl(r*.030, w*.05, DARK, 6).at(r*.33*math.cos(a), r*.33*math.sin(a), w*.24))
        for k in range(5):
            a = (k+.5)*2*math.pi/5
            m.join(P.cyl(r*.055, .006, BLACK, 8).at(r*.47*math.cos(a), r*.47*math.sin(a), w*.262))
    return m.turned("y", 90*side)


def leg(ln, r, bogie):
    """Leg hanging from its pivot at the origin down to its axle, r above the ground: two-stage strut, torque links, brake pipes and a brace to the bay in front."""
    ax, n = -ln+r, 24 if fine() else 12
    m = P.lathe([(.27, ax*.62), (.35, ax*.615), (.35, ax*.57), (.30, ax*.55), (.30, -.35), (.38, -.30), (.38, .10), (0, .12)], [WHITE, STEEL, WHITE, WHITE, WHITE, WHITE, WHITE], n, cap0=True)
    m.join(P.cyl(.20, -ax*.40, STEEL, n).at(0, 0, ax)).join(P.cyl(.22, .80, DARK, n, bevel=.02).turned("y", 90).at(-.40, 0, 0))
    if detail() < 2:
        z0, z1, z2 = ax*.60, ax*.76, ax*.90
        for e in (-1, 1):
            m.join(K.strap((e*.10, -.30, z0), (e*.08, -.62, z1), .10, .07, .05, SOFT)).join(K.strap((e*.08, -.62, z1), (e*.10, -.22, z2), .07, .10, .05, SOFT))
            m.join(P.rod((e*.26, .20, -.1), (e*.16, .20, ax*.55), .05, STEEL, 8))
        m.join(P.rod((-.18, -.62, z1), (.18, -.62, z1), .035, DARK, 8)).join(P.lathe([(.23, z2-.06), (.27, z2-.05), (.27, z2+.05), (.23, z2+.06)], WHITE, n))
        m.join(P.box(.16, .24, .26, STEEL, .02, (0, .34, -.20))).join(P.rod((0, .30, ax*.50), (0, .42, -.20), .075, STEEL, 10)).join(P.rod((0, .24, ax*.54), (0, .36, ax*.30), .11, WHITE, 12))
    if fine():
        for x in (-.14, .14):
            m.join(P.tube([(x, .36, -.2), (x, .34, ax*.55), (x*1.4, .52, ax*.72), (x, .24, ax*.95)], .022, BLACK, 6, .15))
        for z in (ax*.2, ax*.4):
            m.join(P.box(.40, .06, .06, STEEL, 0, (0, .33, z)))
        m.join(P.box(.20, .02, .28, YELLOW, .004, (0, -.305, ax*.45)))
    if not bogie:
        m.join(P.rod((-.62, 0, ax), (.62, 0, ax), .11, DARK, 12))
    return m


def bogie(r, w, half=1.55, track=.56):
    """Four-wheel truck, its pivot at the origin on the axle line."""
    m = P.box(.30, 2*half+.3, .34, SOFT, .05, (0, 0, .03)).join(P.cyl(.21, .56, DARK, 20, bevel=.02).turned("y", 90).at(-.28, 0, .04))
    for y in (-half, half):
        m.join(P.rod((-track, y, 0), (track, y, 0), .11, DARK, 12))
        for e in (-1, 1):
            m.join(wheel(r, w, e).at(e*track, y, 0))
            if fine():
                m.join(P.box(.06, .5, .09, STEEL, .01, (e*.22, y-math.copysign(.40, y), .16)))
    return m


def bridge_dash(ship, at, floor, w=4.4, h=.37, depth=.4):
    """The Dray board made for two: all five pictures in front of the pilot, near enough to read, course and flight again for the second.
    at: middle of its lower edge."""
    x0, y0, z0 = at
    ins, tilt, sw, sh = ship.inside, 14, .35, .257
    face = lambda x, z, out=0.0: chain(T(x0+x, y0, z0), rot("x", -tilt), T(0, -out, z))
    ins.join(P.box(w, .05, h, PANEL, .01), face(0, h/2))
    ins.join(D.pad(w+.06, depth, .06, "leather", .028, 0, 0, 3, 7).at(x0, y0+depth/2-.06, z0+h+.02))
    grey = pal("#6A6A66", .7)
    ins.join(P.box(w, .05, z0-floor+.02, grey, 0, (x0, y0+.18, (z0+floor)/2+.01))).join(P.box(w-.02, .22, .02, grey, 0, (x0, y0+.09, z0+.012)))
    if fine():
        for x in np.linspace(-w/2+.05, w/2-.05, round(w/.55)+1):
            ins.join(P.box(.012, .012, z0-floor, DARK, 0, (x0+float(x), y0+.153, (z0+floor)/2)))
    own = [(name, -1.12+.40*(k-2)) for k, name in enumerate(("systems", "map", "main", "load", "crew"))]
    for name, x in own+[("main_2", 1.15), ("map_2", 1.55)]:
        ins.join(P.box(sw+.035, .03, sh+.05, BLACK, .008), face(x, h*.54, .03))
        p = ship.part(f"screen_{name}", face(x, h*.54, .049)[:3, 3], where="inside")
        c = [(-sw/2, 0, -sh/2), (sw/2, 0, -sh/2), (sw/2, 0, sh/2), (-sw/2, 0, sh/2)]
        p.add(c, [(0, 1, 2, 3)], "screen", [[(0, 0), (1, 0), (1, 1), (0, 1)]])
        p.v = [tuple(q) for q in (np.asarray(p.v) @ rot("x", -tilt)[:3, :3].T)]
        ship.screen(f"screen_{name}", p, (sw, sh))
    if fine():
        for x in (.03, .16, .29, .42, .55, .68, .81, 1.84, 1.97, 2.10):
            for r in (0, 1):
                ins.join(D.gauge(.045), chain(face(x, h*.36+r*.12, .025), rot("z", 180)))
        for k in range(int(w/.09)):
            m = face(-w/2+.06+k*.09, .033, .025)
            ins.join(P.cyl(.009, .004, STEEL, 10).turned("x", 90), m).join(P.rod((0, 0, 0), (0, -.024, .008 if k % 3 else -.008), .0035, STEEL if k % 5 else RED, 8), m)
