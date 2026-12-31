"""Decks, walls, doors and stairs for a ship too big for one room across the hull."""
import math
import numpy as np
from shipkit import Mesh, T, chain, fine, prims as P, rot
from shipkit.mats import BLACK, DARK, GREEN, GREY, RED, STEEL, WHITE, YELLOW, pal

INSET, THICK = .16, .12
LEAF = pal("#D5D3CB", .5)


class Decks:
    def __init__(self, ship, hull):
        self.ship, self.hull, self.ins = ship, hull, ship.inside
        self.y = lambda s: s-hull.o

    def hw(self, s, z, inset=INSET):
        return max(.05, self.hull.half_width(s, z, inset))

    # -------------------------------------------------------- floors, ceilings, hull lining
    def plate(self, z, s0, s1, holes=(), up=True, mat="deck", solid=True, step=2.0):
        """Sheet fitted to the hull with any number of (s0, s1, x0, x1) holes."""
        ss = self.hull.lines(step, [e for h in holes for e in h[:2]], s0, s1)
        for a, b in zip(ss, ss[1:]):
            wa, wb = self.hw(a, z, INSET-.04), self.hw(b, z, INSET-.04)
            for x0, x1, x2, x3 in _cuts(-wa, wa, -wb, wb, [h[2:] for h in holes if h[0]-1e-6 < (a+b)/2 < h[1]+1e-6]):
                v = [(x0, self.y(a), z), (x1, self.y(a), z), (x3, self.y(b), z), (x2, self.y(b), z)]
                self.ins.add(v, [(0, 1, 2, 3) if up else (3, 2, 1, 0)], mat)
        if solid:
            edges = sorted({s0, s1}.union(e for h in holes for e in h[:2]))
            for a, b in zip(edges, edges[1:]):
                w = max(self.hw(a, z, 0), self.hw(b, z, 0))
                for x0, x1, _, _ in _cuts(-w, w, -w, w, [h[2:] for h in holes if h[0]-1e-6 < (a+b)/2 < h[1]+1e-6]):
                    self.ship.solid(((x0+x1)/2, self.y((a+b)/2), z-.06), (x1-x0, b-a, .12), kind="floor")

    def lining(self, s0, s1, z0, z1, holes=(), doors=(), mat="lining"):
        """Hull walls for one deck. holes: windows and doors; doors: only the ones people walk through."""
        m = Mesh()
        for port in (False, True):
            mine = [h for h in holes if (h[2]+h[3] > 1) == port]
            mid = (s0+s1)/2
            q0, q1 = sorted((self.hull.q_at(mid, z0, port), self.hull.q_at(mid, z1, port)))
            ss = self.hull.lines(2.0, [e for h in mine for e in h[:2]], s0, s1)
            qs = self.hull.lines((q1-q0)/5, [q for h in mine for q in h[2:] if q0 < q < q1], q0, q1)
            m.join(self.hull.skin(ss, qs, mat, None, mine, out=-INSET).flipped())
            side = -1 if port else 1
            gaps = sorted(h[:2] for h in doors if (h[2]+h[3] > 1) == port)
            edges = [s0]+[e for g in gaps for e in g]+[s1]
            for a, b in zip(edges[::2], edges[1::2]):
                n = max(1, round((b-a)/5))
                for k in range(n):
                    p, q = a+(b-a)*k/n, a+(b-a)*(k+1)/n
                    for lo, hi in ((z0, z0+.9), (z0+.9, z1)):
                        w = min(self.hw(s, z) for s in (p, q) for z in (lo+.02, min(hi, z0+1.8)))
                        self.ship.solid((side*(w+.2), self.y((p+q)/2), (lo+hi)/2), (.4, q-p, hi-lo))
        self.ins.join(m)

    # -------------------------------------------------------- walls
    def cross(self, s, z0, z1, x0=None, x1=None, doors=(), mats=("lining", "lining")):
        """Wall across the ship from x0 to x1; None means out to the hull. doors: dicts, see door()."""
        y = self.y(s)
        zs = sorted({z0, z1}.union(np.linspace(z0, z1, 6).tolist(), [z0+d["h"] for d in doors]))
        for a, b in zip(zs, zs[1:]):
            la, lb = (x0, x0) if x0 is not None else (-self.hw(s, a), -self.hw(s, b))
            ra, rb = (x1, x1) if x1 is not None else (self.hw(s, a), self.hw(s, b))
            gaps = [(d["at"]-d["w"]/2, d["at"]+d["w"]/2) for d in doors if (a+b)/2 < z0+d["h"]]
            for p, q, r, t in _cuts(la, ra, lb, rb, gaps):
                for off, face, mat in ((-THICK/2, (0, 1, 2, 3), mats[0]), (THICK/2, (3, 2, 1, 0), mats[1])):
                    self.ins.add([(p, y+off, a), (q, y+off, a), (t, y+off, b), (r, y+off, b)], [face], mat)
        lo = x0 if x0 is not None else -self.hw(s, z0+1.4, 0)
        hi = x1 if x1 is not None else self.hw(s, z0+1.4, 0)
        x = lo
        for d in sorted(doors, key=lambda d: d["at"]):
            self.box(x, d["at"]-d["w"]/2, y-THICK/2, y+THICK/2, z0, z1)
            self.box(d["at"]-d["w"]/2, d["at"]+d["w"]/2, y-THICK/2, y+THICK/2, z0+d["h"], z1)
            x = d["at"]+d["w"]/2
            self.door(d, (d["at"], y, z0), 0)
        self.box(x, hi, y-THICK/2, y+THICK/2, z0, z1)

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
            if rail and lo == z0:
                for sd in (-1, 1):
                    self.ins.join(P.box(.05, b-a-.24, .12, GREEN, .012, (x+sd*(THICK/2+.03), (ya+yb)/2, z0+.92)))
        for d in doors:
            self.door(d, (x, self.y(d["at"]), z0), 90)

    def box(self, x0, x1, y0, y1, z0, z1, kind="wall"):
        if min(x1-x0, y1-y0, z1-z0) > .01:
            self.ship.solid(((x0+x1)/2, (y0+y1)/2, (z0+z1)/2), (x1-x0, y1-y0, z1-z0), kind=kind)

    def door(self, d, pos, turn):
        """d: name, at, w, h, joins; optional leaf=False (open arch), slide, airtight, stripe, label colour."""
        w, h = d["w"], d["h"]
        fr = P.door_frame(w, h, THICK+.08, d.get("frame", GREY), .08)
        if fine() and d.get("leaf", True):
            fr.join(P.box(.09, .02, .15, BLACK, .006, (w/2+.2, -THICK/2-.012, 1.25)))
            fr.join(P.box(.05, .02, .05, "lightgreen", 0, (w/2+.2, -THICK/2-.02, 1.28)))
        self.ins.join(fr.turned("z", turn), T(*pos))
        if not d.get("leaf", True):
            return
        p = self.ship.part(d["name"], pos, where="inside")
        m = P.box(w-.01, .05, h-.01, LEAF, .012, (0, 0, h/2))
        for s in (-1, 1):
            m.join(P.box(w*.98, .008, .09, d.get("stripe", GREEN), 0, (0, s*.028, 1.02)))
            m.join(P.box(w*.9, .012, .3, STEEL, 0, (0, s*.028, .2)))
            m.join(P.box(.03, .06, .3, RED, .008, (w*.4, s*.05, 1.02)))
            if fine():
                m.join(P.box(.3, .01, .5, pal("#20282B", .15), .02, (0, s*.03, 1.55)))
                m.join(P.ring(P.rounded(.38, .58, .05), P.rounded(.3, .5, .04), 0, .012, GREY).turned("x", 90 if s < 0 else -90).at(0, s*.027, 1.55))
        p.join(m.turned("z", turn))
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
        """Furniture with its back (y = 0) to the hull side."""
        x = side*(min(self.hw(s, z+.05), self.hw(s, z+1.8))-deep)
        self.put(m, x, s, z, 90*side, solid)

    def stair(self, x, s0, run, z0, z1, w=1.3):
        rise = z1-z0
        self.ins.join(P.steps(rise, run, w, round(rise/.2)).at(x, self.y(s0), z0))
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
        self.ins.join(P.tube([(p[0], p[1], z+.55) for p in pts], .015, YELLOW, 6, .05))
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

    def beams(self, s0, s1, z, every=3.2, mat="lining"):
        """Shallow ceiling beams, as in the Tern's cabin."""
        n = max(1, round((s1-s0)/every))
        for k in range(1, n):
            s = s0+(s1-s0)*k/n
            self.ins.join(P.box(2*self.hw(s, z)-.05, .2, .1, mat, .02, (0, self.y(s), z-.05)))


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
CLOTH, TEAL, MED = pal("#9FB7C4", .9), pal("#5E8F92", .8), pal("#3F6EA3", .5)


def bed(cover=MED, monitor=True):
    """Ward bed, head at the wall (y = 0), foot towards +Y, on castors."""
    m = P.box(.86, 1.95, .1, STEEL, .015, (0, 1.05, .5)).join(P.box(.82, 1.9, .14, WHITE, .04, (0, 1.05, .62)))
    m.join(P.box(.84, 1.2, .05, cover, .02, (0, 1.38, .7))).join(P.box(.9, .05, .5, pal("#D8D4CA", .5), .015, (0, .06, .72)))
    m.join(P.box(.9, .05, .3, pal("#D8D4CA", .5), .015, (0, 2.04, .6))).join(P.box(.5, 1.3, .12, DARK, 0, (0, 1.05, .3)))
    if fine():
        m.join(P.box(.55, .34, .11, WHITE, .045, (0, .3, .74)))
        for x in (-.36, .36):
            for y in (.2, 1.9):
                m.join(P.cyl(.06, .04, BLACK, 8).turned("y", 90).at(x-.02, y, .06)).join(P.rod((x, y, .1), (x, y, .46), .018, STEEL, 6))
        if monitor:
            m.join(P.box(.9, .05, .3, pal("#C9D3D6", .4), .01, (0, .03, 1.45)))
            m.join(P.box(.3, .05, .22, BLACK, .01, (.35, .1, 1.72))).join(P.box(.25, .006, .17, pal("#2E8A6A", .3), 0, (.35, .128, 1.72)))
            for k, c in enumerate((RED, YELLOW, GREEN)):
                m.join(P.cyl(.025, .03, c, 8).turned("x", -90).at(-.3+k*.1, .055, 1.45))
            m.join(P.box(.3, .06, .05, "lightwarm", .01, (-.2, .06, 1.78)))
    return m


def screen_curtain(length, h=2.0, mat=CLOTH, folds=9):
    """Bed curtain on a ceiling rail running along Y from 0, floor gap 0.3."""
    n = folds*3
    v = [(.05*math.sin(k/n*folds*2*math.pi), length*k/n, z) for z in (.3, h) for k in range(n+1)]
    m = Mesh().add(v, [(k, k+1, n+2+k, n+1+k) for k in range(n)], mat, smooth=True)
    m.join(m.flipped())
    return m.join(P.rod((0, 0, h+.02), (0, length*1.6, h+.02), .014, STEEL, 6))


def stretcher():
    """Wheeled stretcher along Y with the blue mattress seen on the Tern's medical fit."""
    m = P.box(.62, 1.95, .06, STEEL, .015, (0, 0, .82)).join(P.box(.58, 1.35, .1, MED, .04, (0, -.25, .9)))
    m.join(P.box(.58, .62, .1, MED, .04).turned("x", 16).at(0, .72, .96))
    for s in (-1, 1):
        m.join(P.rod((s*.26, -.7, .1), (s*.26, .6, .8), .016, STEEL, 6)).join(P.rod((s*.26, .7, .1), (s*.26, -.6, .8), .016, STEEL, 6))
        for y in (-.7, .7):
            m.join(P.cyl(.08, .04, BLACK, 10).turned("y", 90).at(s*.26-.02, y, .08))
    return m


def theatre_table():
    m = P.box(.4, .6, .75, CLOTH, .04, (0, 0, .4)).join(P.box(.7, .9, .08, DARK, .02, (0, 0, .04)))
    m.join(P.box(.62, 2.05, .07, STEEL, .02, (0, 0, .85))).join(P.box(.58, 2.0, .09, BLACK, .035, (0, 0, .93)))
    return m


def theatre_lamp(z):
    """Pair of round lamps on arms, ceiling at z = 0, light heads z metres below."""
    m = P.cyl(.14, .1, GREY, 14).at(z=-.1)
    for s in (-1, 1):
        m.join(P.tube([(0, 0, -.05), (0, 0, -.35), (s*.6, s*.2, -.35), (s*.6, s*.2, -z+.1)], .03, WHITE, 8, .1))
        m.join(P.lathe([(.36, 0), (.38, .05), (.2, .13), (0, .14)], WHITE, 22, cap0=True).at(s*.6, s*.2, -z))
        for k in range(6):
            a = k*math.pi/3
            m.join(P.cyl(.07, .01, "light", 8).at(s*.6+.23*math.cos(a), s*.2+.23*math.sin(a), -z-.01))
    return m


def bench(w=2.0, d=.6, gear=True, seed=1):
    """Laboratory bench with a few instruments, wall at y = 0."""
    rng = np.random.default_rng(seed)
    m = P.box(w, d, .05, pal("#4A4845", .3), .01, (0, d/2, .9)).join(P.box(w-.04, d-.06, .8, pal("#DAD7CF", .45), .012, (0, d/2-.02, .46)))
    if fine():
        n = round(w/.5)
        for k in range(n):
            m.join(P.box(.14, .03, .025, RED, 0, (-w/2+w*(k+.5)/n, d-.03, .76)))
        if gear:
            x = -w/2+.25
            while x < w/2-.2:
                k = int(rng.integers(4))
                if k == 0:
                    m.join(P.box(.34, .34, .36, WHITE, .03, (x, d/2, 1.105))).join(P.box(.2, .01, .14, pal("#2E8A6A", .3), 0, (x, d/2+.175, 1.15)))
                elif k == 1:
                    m.join(P.box(.16, .24, .03, BLACK, .01, (x, d/2, .94))).join(P.rod((x, d/2-.08, .94), (x, d/2-.08, 1.25), .02, WHITE, 8))
                    m.join(P.rod((x, d/2-.1, 1.3), (x, d/2+.08, 1.08), .03, BLACK, 8))
                elif k == 2:
                    for j in range(4):
                        m.join(P.cyl(.03, .15, (MED, GREEN, YELLOW, TEAL)[j], 8).at(x-.12+j*.08, d/2, .925))
                else:
                    m.join(P.cyl(.14, .22, STEEL, 16).at(x, d/2, .925)).join(P.cyl(.05, .04, BLACK, 10).at(x, d/2, 1.145))
                x += .5
    return m


def scanner_ring():
    """Body scanner: a big ring standing on the floor, bed sliding through along Y."""
    prof = [(.42, -.35), (.9, -.35), (1.0, -.25), (1.0, .25), (.9, .35), (.42, .35)]
    m = P.lathe(prof, WHITE, 30).join(P.lathe([(.42, .35), (.42, -.35)], pal("#8FA9B5", .3), 30).flipped().flipped())
    m = m.turned("x", 90).at(0, 0, 1.05)
    m.join(P.box(1.3, .7, .3, WHITE, .05, (0, 0, .15))).join(P.box(.5, 2.6, .08, MED, .03, (0, .7, .86))).join(P.box(.4, 1.4, .8, pal("#DAD7CF"), .03, (0, 1.2, .42)))
    return m.join(P.box(.5, .02, .05, "lightgreen", 0, (0, .36, 1.98)))


def tank(r, h, color="#DAD7CF", hoops=3):
    """Round vessel on feet."""
    m = P.lathe([(0, .15), (r*.7, .18), (r, .4), (r, h-.25), (r*.7, h-.03), (0, h)], pal(color, .4), 22)
    for k in range(hoops):
        z = .5+(h-1)*k/max(1, hoops-1)
        m.join(P.lathe([(r, z-.04), (r+.03, z-.03), (r+.03, z+.03), (r, z+.04)], STEEL, 22))
    for k in range(3):
        a = k*2.094
        m.join(P.rod((r*.7*math.cos(a), r*.7*math.sin(a), 0), (r*.7*math.cos(a), r*.7*math.sin(a), .4), .05, DARK, 8))
    return m


def reactor():
    """The ship's reactor: ribbed drum in a yellow cage with a glowing sight band."""
    m = P.lathe([(0, .1), (1.3, .1), (1.45, .25), (1.45, .5), (1.2, .7), (1.2, .95)], pal("#5C5E5C", .5, .4), 32)
    m.join(P.lathe([(1.2, .95), (1.16, 1.0), (1.16, 1.25), (1.2, 1.3)], ["darkmetal", "lightamber", "darkmetal"], 32))
    m.join(P.lathe([(1.2, 1.3), (1.2, 1.9), (.9, 2.2), (.5, 2.3), (.5, 2.75)], pal("#C9C5BB", .45), 32))
    for k in range(8):
        a = k*math.pi/4
        m.join(P.box(.1, .3, 1.5, pal("#8F8E88", .5), .02).turned("z", math.degrees(a)+90).at(1.3*math.cos(a), 1.3*math.sin(a), 1.25))
    pts = [(1.95*math.cos(k*math.pi/4+.39), 1.95*math.sin(k*math.pi/4+.39), 1.0) for k in range(9)]
    if fine():
        for a, b in zip(pts, pts[1:]):
            m.join(P.rod(a, b, .025, YELLOW, 6)).join(P.rod((a[0], a[1], 0), a, .022, YELLOW, 6))
    return m


def suit():
    """Pressure suit on a wall hook, facing +Y: white helmet with an orange-red stripe, boxy pack."""
    W, G = pal("#D9D5CB", .6), pal("#8C8D8A", .8)
    m = P.box(.42, .24, .55, W, .06, (0, .2, 1.25)).join(P.box(.36, .16, .5, G, .04, (0, .06, 1.27)))
    m.join(P.lathe([(0, -.17), (.13, -.13), (.175, 0), (.13, .13), (0, .17)], W, 16).at(0, .2, 1.72)).join(P.box(.24, .1, .16, pal("#6A4A20", .15, .6), .05, (0, .33, 1.72)))
    m.join(P.box(.05, .36, .02, pal("#B8452A"), .005, (0, .2, 1.885)))
    for s in (-1, 1):
        m.join(P.box(.13, .15, .62, G, .05, (s*.28, .2, 1.16))).join(P.box(.17, .19, .8, G, .05, (s*.11, .2, .56))).join(P.box(.17, .3, .14, DARK, .04, (s*.11, .24, .1)))
    return m
