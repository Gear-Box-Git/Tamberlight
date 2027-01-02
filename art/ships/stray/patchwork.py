"""What the three Patchwork Union ships share: donor plate, brush lettering, lattice, box rooms, furniture.

Nothing here is new to the kit; it is the Patchwork way of using it. Magpie and Commons import it from here.
"""
import math
import zlib
import numpy as np
from shipkit import Mesh, T, chain, detail, fine, fittings as F, parts, prims, rooms, rot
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
LEAN = 0                                                     # see lean()


class Shapes:
    """The kit's shapes. On a ship as full as the Commons (lean(2)) small round things get only the sides the kit asks for
    at their size, and edges too fine to see are left square."""

    def __getattr__(self, name):
        return getattr(prims, name)

    @staticmethod
    def few(n, r):
        return n if LEAN < 2 or n < 7 else min(n, 6 if r < .010 else 8)

    def lathe(self, profile, mat, n=24, *a, **k):
        return prims.lathe(profile, mat, self.few(n, max(r for r, _ in profile)), *a, **k)

    def tube(self, points, r, mat, n=8, corner=0.0):
        if LEAN > 1 and corner and fine():        # two bends of the kit's four
            p = [np.asarray(q, float) for q in points]
            out = [p[0]]
            for a, b, c in zip(p, p[1:], p[2:]):
                d, e = np.linalg.norm(a-b), np.linalg.norm(c-b)
                f, g = b+(a-b)*min(corner/d, .45), b+(c-b)*min(corner/e, .45)
                out += [f, (f+2*b+g)/4, g]
            points, corner = out+[p[-1]], 0
        return prims.tube(points, r, mat, self.few(n, r), corner)

    def cyl(self, r, h, mat, n=16, r2=None, bevel=0.0):
        if LEAN > 1 and (r < .012 or bevel < .008):
            bevel = 0.0
        return prims.cyl(r, h, mat, self.few(n, max(r, r2 or 0)), r2, bevel)

    def rod(self, a, b, r, mat, n=8):
        return prims.rod(a, b, r, mat, self.few(n, r))

    def box(self, sx, sy, sz, mat, bevel=0.0, at=(0, 0, 0)):
        return prims.box(sx, sy, sz, mat, 0.0 if LEAN > 1 and bevel < .011 else bevel, at)


P = Shapes()
PAL = {k: pal(v[0][0], .6) for k, v in DONORS.items()}


# ---------------------------------------------------------------- paint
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


def _curve(p):
    """Round the gentle corners of a stroke and cut it where it turns back on itself, as a brush does."""
    runs, run = [], [p[0]]
    for i in range(1, len(p)-1):
        a, b = p[i]-p[i-1], p[i+1]-p[i]
        c = float(np.dot(a, b)/np.linalg.norm(a)/np.linalg.norm(b))
        if c < .25:
            run.append(p[i])
            runs.append(run)
            run = [p[i]]
        else:
            k = min(np.linalg.norm(a), np.linalg.norm(b))*.45
            u, w = p[i]-a/np.linalg.norm(a)*k, p[i]+b/np.linalg.norm(b)*k
            run += [(1-t)**2*u+2*t*(1-t)*p[i]+t*t*w for t in np.linspace(0, 1, 5)]
    return [*runs, run+[p[-1]]]


def brushed(text, high, mat, wide=None, seed=3, weight=.15, drips=True, step=.07):
    """Hand-painted lettering as real shapes, flat on z = 0, centred, letters `high` tall and `wide` wide."""
    rng = np.random.default_rng(seed)
    wide, n, m = wide or high*.62, len(text), Mesh()
    k3 = 0

    def ribbon(q, half, round_=True):
        nonlocal k3
        q = [np.asarray(e, float) for e in q]
        out = [q[0]]
        for a, b in zip(q, q[1:]):
            c = max(1, math.ceil(np.linalg.norm(b-a)/step))
            out += [a+(b-a)*(t+1)/c for t in range(c)]
        d = [out[min(i+1, len(out)-1)]-out[max(i-1, 0)] for i in range(len(out))]
        side = [np.array([-e[1], e[0]])/max(np.linalg.norm(e), 1e-9) for e in d]
        w = [half*(1+.10*math.sin(i*1.9+seed)) for i in range(len(out))]
        z = (k3 % 7)*.0002
        k3 += 1
        v = [(*(c+s*h), z) for c, s, h in zip(out, side, w)]+[(*(c-s*h), z) for c, s, h in zip(out, side, w)]
        e = len(out)
        m.add(v, [(e+i, e+i+1, i+1, i) for i in range(e-1)], mat)
        for i, sg in ((0, 1), (e-1, -1)) if round_ else ():
            a0 = math.atan2(side[i][1], side[i][0])
            pts = [(out[i][0]+w[i]*math.cos(a0+sg*t), out[i][1]+w[i]*math.sin(a0+sg*t), z) for t in np.linspace(0, math.pi, 6 if LEAN < 2 else 4)]
            m.add(pts, [tuple(range(len(pts)))[::sg]], mat)
    for i, ch in enumerate(text):
        k = rng.uniform(.92, 1.08)
        ox, oy, lean = (i-(n-1)/2)*wide*1.24, rng.uniform(-.04, .04)*high, rng.uniform(-.05, .05)
        for stroke in _G[ch].split():
            p = [np.array([int(q[0])/4-.5, int(q[1])/6-.5]) for q in stroke.split("-")]
            p = [np.array([ox+(x*k+lean*y)*wide+rng.uniform(-.015, .015)*wide, oy+y*high*k]) for x, y in p]
            for run in _curve(p):
                ribbon(run, high*weight/2)
    for _ in range(max(1, n//5) if drips else 0):             # it was done standing on a crate
        x = rng.uniform(-n/2, n/2)*wide
        ribbon([(x, -high*.40), (x, -high*rng.uniform(.62, .85))], high*weight*.12)
    return m


BEAD, RIVET = pal("#57524A", .5, .6), pal("#8E887E", .45, .7)


def rivet(r=.011, h=.007, mat=RIVET):
    """Round head on z = 0."""
    n = 7
    return Mesh().add([(r*math.cos(2*math.pi*k/n), r*math.sin(2*math.pi*k/n), 0) for k in range(n)]+[(0, 0, h)], [(k, (k+1) % n, n) for k in range(n)], mat, smooth=True)


def bolts(points, r=.012, h=.008, mat=STEEL):
    """Hexagon heads facing +Z at a list of points: lighter than the kit's, for places with dozens."""
    m = Mesh()
    a = [(r*math.cos(math.pi*k/3), r*math.sin(math.pi*k/3)) for k in range(6)]
    for x, y, z in points:
        m.add([(x+c, y+s, z) for c, s in a]+[(x+c*.94, y+s*.94, z+h) for c, s in a], [(k, (k+1) % 6, 6+(k+1) % 6, 6+k) for k in range(6)]+[tuple(range(6, 12))], mat)
    return m


def collar(r, mat=STEEL):
    """Flanged ring round a pipe where it enters something at z = 0."""
    if LEAN > 1:
        return _disc(r*1.9, r*.4, mat, 10 if r < .06 else 16)
    m = P.lathe([(r*1.9, 0), (r*1.9, r*.28), (r*1.22, r*.34), (r*1.18, r*.95), (r*.98, r)], mat, 16)
    return m.join(bolts(parts.round_about(r*1.55, 4, r*.28), r*.20, r*.16)) if r > .02 and not LEAN else m


def flange(r, mat=STEEL):
    """Foot of a rail or a rod on z = 0, with three bolts."""
    if LEAN > 1:
        return _disc(r*2.2+.006, .007, mat, 10)
    m = P.lathe([(r*2.2+.006, 0), (r*2.2+.004, .006), (r*1.25, .007), (r*1.1, .014)], mat, 14)
    return m.join(bolts(parts.round_about(r*1.7+.003, 3, .006), .006, .005))


def grip(ln, mat, r=.007, stand=.035):
    """Bent-bar handle along X on z = 0."""
    if LEAN > 1:
        m = P.box(ln+r*2, r*2, r*1.6, mat, 0, (0, 0, stand))
        for x in (-ln/2, ln/2):
            m.join(P.box(r*2, r*2, stand, mat, 0, (x, 0, stand/2)))
        return m
    m = P.tube([(-ln/2, 0, 0), (-ln/2, 0, stand), (ln/2, 0, stand), (ln/2, 0, 0)], r, mat, 6, stand*.5)
    for x in (-ln/2, ln/2):
        m.join(P.box(r*4.4, r*3.6, .004, mat, 0, (x, 0, .002)))
    return m


def bead(rows, mat=BEAD):
    """Weld along a joint. rows: one (left edge, crown, right edge) per step."""
    m, n = Mesh(), len(rows)
    return m.add([p for r in rows for p in r], [(3*i+j, 3*i+j+1, 3*i+j+4, 3*i+j+3) for i in range(n-1) for j in (0, 1)], mat, smooth=True)


def cells(ln, ht, cell, donor, seed):
    """How a sheet ln x ht is pieced together: columns, each cut at its own heights. Gives (a0, a1, [(b0, b1, colour)])."""
    rng = np.random.default_rng(seed)
    cols, p = zip(*DONORS[donor])
    p = np.array(p)/sum(p)

    def cuts(size, c):
        n = max(1, int(round(size/c)))
        e = np.linspace(0, size, n+1)
        e[1:-1] += rng.uniform(-.26, .26, n-1)*size/n
        return [float(q) for q in e]
    out = []
    ea = cuts(ln, cell[0])
    for a0, a1 in zip(ea, ea[1:]):
        eb = cuts(ht, cell[1])
        out.append((a0, a1, [(b0, b1, shade(cols[rng.choice(len(cols), p=p)], rng.normal(0, .035))) for b0, b1 in zip(eb, eb[1:])]))
    return out


def shade(c, t):
    """The same paint from another tin."""
    v = [int(c[i:i+2], 16) for i in (1, 3, 5)]
    v = [int(np.clip(round(q*(1+t))/3, 0, 85))*3 for q in v]
    return "#%02X%02X%02X" % tuple(v)


class Plating:
    """Skin of a Hull pieced from plates of many donors, every joint a weld in the mesh itself.
    donors: (s0, s1, donor). cell: plate size along the hull in metres and round it in q.
    belly: q up to which heat tiles run from the keel. reg: the grimy neutral picture the colours tint."""

    def __init__(self, hull, donors, cell, belly, reg, seed, holes=(), patches=8, own=()):
        self.H, self.reg, self.holes, self.belly, self.lines = hull, reg, list(holes), belly, (None, None)
        self.cols = []
        for k, (s0, s1, d) in enumerate(donors):
            for a0, a1, rows in cells(s1-s0, 1-2*belly, cell, d, seed+k):
                self.cols.append((s0+a0, s0+a1, [(belly+b0, belly+b1, c) for b0, b1, c in rows]))
        self.joins = {round(d[0], 4) for d in donors}
        rng = np.random.default_rng(seed+99)
        self.patches = list(own)
        S0, S1 = donors[0][0], donors[-1][1]
        odd, po = zip(*DONORS["mixed"])
        for _ in range(patches*12):
            if len(self.patches) >= patches+len(own):
                break
            per = hull.perimeter((S0+S1)/2)
            w, h = rng.uniform(.3, .7)*min(1.4, cell[0]), rng.uniform(.25, .5)/per
            s, q = rng.uniform(S0+.3, S1-w-.6), rng.uniform(belly+.02, .98-belly-h)
            g = .10/per
            if any(a-.1 < s+w and s < b+.1 and c-g < q+h and q < d+g for a, b, c, d in [*self.holes, *(p[:4] for p in self.patches)]):
                continue
            self.patches.append((s, s+w, q, q+h, odd[rng.choice(len(odd), p=np.array(po)/sum(po))]))

    def colour(self, s, q):
        if not self.belly <= q <= 1-self.belly:
            return "tile"
        for a, b, rows in self.cols:
            if a <= s <= b:
                for c, d, col in rows:
                    if c <= q <= d:
                        return "paint:"+col
        return "paint"

    def _inside(self, s, q, e=.004):
        return any(a-e < s < b+e and c-e/8 < q < d+e/8 for a, b, c, d in self.holes)

    def strip(self, lay, a, b, fixed, along, w=.011, h=.0045, mat=BEAD):
        """Weld from a to b. along: 's' runs down the ship at q = fixed, 'q' runs round it at s = fixed."""
        H = self.H
        per = H.perimeter(fixed if along == "q" else (a+b)/2)
        ls = self.lines[along == "q"]
        k = [a]+[t for t in ls if a+1e-4 < t < b-1e-4]+[b] if ls else np.linspace(a, b, max(2, math.ceil((b-a)*(per if along == "q" else 1)/.16)+1))
        run = []
        for t in list(k)+[None]:
            if t is None or self._inside(*((t, fixed) if along == "s" else (fixed, t))):
                if len(run) > 1:
                    lay.join(bead(run, mat))
                run = []
            elif along == "s":
                run.append((H.point(t, fixed+w/per, -.002), H.point(t, fixed, h), H.point(t, fixed-w/per, -.002)))
            else:
                run.append((H.point(fixed-w, t, -.002), H.point(fixed, t, h), H.point(fixed+w, t, -.002)))

    def on(self, m, s, q, out=0.0):
        """Stand a mesh on the skin, its +Z outwards."""
        p, n = np.asarray(self.H.point(s, q, out)), np.asarray(self.H.point(s, q, out+1))
        return m.moved(P.between(p, n))

    def raised(self, s0, s1, q0, q1, mat, up=.007, rivets=.13, step=.12, uv=True):
        """A plate laid over the skin with its edges showing."""
        H = self.H
        per = H.perimeter((s0+s1)/2)
        sl = list(np.linspace(s0, s1, max(2, math.ceil((s1-s0)/(.35 if step < .3 else 3))+1)))
        ql = list(np.linspace(q0, q1, max(2, math.ceil((q1-q0)*per/(step if detail() < 2 else 2))+1)))
        m = H.skin(sl, ql, mat, self.reg.uv if uv else None, out=up)
        ring = [(s, q0) for s in sl]+[(s1, q) for q in ql[1:]]+[(s, q1) for s in sl[-2::-1]]+[(s0, q) for q in ql[-2:0:-1]]
        n = len(ring)
        m.add([H.point(*p, up) for p in ring]+[H.point(*p, -.003) for p in ring], [(n+k, n+(k+1) % n, (k+1) % n, k) for k in range(n)], BEAD)
        if rivets and fine():
            e = .028
            for x in np.linspace(s0+e, s1-e, max(2, round((s1-s0)/rivets)+1)):
                for q in (q0+e/per, q1-e/per):
                    m.join(self.on(rivet(), float(x), q, up))
            nq = max(2, round((q1-q0)*per/rivets)+1)
            for q in np.linspace(q0+e/per, q1-e/per, nq)[1:-1]:
                for x in (s0+e, s1-e):
                    m.join(self.on(rivet(), x, float(q), up))
        return m

    def skin(self, s_lines, q_lines, rivets=.16, skip=3):
        """The whole hull. s_lines and q_lines hold every edge of the holes. One plate in `skip` is riveted, the others only welded."""
        H, uv = self.H, self.reg.uv
        if not fine():
            return H.skin(s_lines, q_lines, self.colour, uv, self.holes)
        self.lines = (list(s_lines), list(q_lines))
        m = Mesh()
        edges_s, edges_q = {e for h in self.holes for e in h[:2]}, {e for h in self.holes for e in h[2:]}

        def within(lines, a, b, keep, gap):
            return [a]+[t for t in lines if a+(1e-6 if t in keep else gap) < t < b-(1e-6 if t in keep else gap)]+[b]
        b = self.belly
        for q0, q1 in ((0, b), (1-b, 1)):
            m.join(H.skin(s_lines, within(q_lines, q0, q1, edges_q, .004), "tile", H.tile_uv, self.holes))
        k = 0
        for s0, s1, rows in self.cols:
            sl = within(s_lines, s0, s1, edges_s, .04)
            for q0, q1, c in rows:
                k += 1
                m.join(H.skin(sl, within(q_lines, q0, q1, edges_q, .004), "paint:"+c, uv, self.holes))
                if q0 > b+1e-6:
                    self.strip(m, s0, s1, q0, "s")
                if k % skip == 0 and rivets:
                    per = H.perimeter((s0+s1)/2)
                    for x in np.arange(s0+.04, s1-.03, rivets):
                        for q in (q0+.035/per, q1-.035/per):
                            if not self._inside(x, q, .05):
                                a, e = max(v for v in s_lines if v <= x+1e-9), min(v for v in s_lines if v >= x-1e-9)
                                f = (x-a)/(e-a) if e > a else 0
                                sag = np.linalg.norm(np.array(H.point(float(x), q))-(np.array(H.point(float(a), q))*(1-f)+np.array(H.point(float(e), q))*f))
                                m.join(self.on(rivet(), float(x), q, -float(sag)))
            if round(s0, 4) not in self.joins:
                self.strip(m, b, 1-b, s0, "q")
        for q in (b, 1-b):                                    # edge strip over the last row of tiles
            self.strip(m, s_lines[0], s_lines[-1], q, "s", .03, .008, pal("#3B3A37", .6, .5))
        for s0, s1, q0, q1, c in self.patches:
            m.join(self.raised(s0, s1, q0, q1, "paint:"+c))
        return m

    def say(self, text, s, z, high, mat, wide=None, port=False, seed=3, weight=.15, back=None, pad=.05, out=.010, step=.05):
        """Brush lettering at height z, on a painted board if back is a colour. The letters stand clear of the board."""
        H, wide = self.H, wide or high*.62
        q, m = H.q_at(s, z, port), Mesh()
        if back:
            per = H.perimeter(s)
            w, h = len(text)*wide*1.24/2+pad, high*.5+pad
            m.join(self.raised(s-w, s+w, q-h/per, q+h/per, "paint:"+back, out-.004, 0, step))
        if detail() < 2:
            m.join(parts.on_skin(brushed(text, high, mat, wide, seed, weight, step=step*1.4), H, s, q, port, out))
        return m


class Sheets:
    """Donor plate that any box, quad or drum can be cut from. The plates and their welds are in the mesh;
    the picture under them holds only grime, so nothing smears close up. far: skip the welds, for places nobody can get near."""

    def __init__(self, atlas, px_per_m, rng, size=(5, 4)):
        self.at, self.k, self.rng, self.kind, self.signs, self.far = atlas, px_per_m, rng, {}, {}, False
        w, h = size
        self.base = r = atlas.region(int(w*px_per_m), int(h*px_per_m), (0, w), (0, h))
        grime(r, 26, 40)

    def add(self, name, w=0, h=0, cell=(1.2, .9), donor=None, patches=0, dirt=0):
        self.kind[name] = (donor or name, cell)

    def sign(self, name, text, w, h, back=CREAM, ink=RUST, k=None, size=.62):
        self.signs[name] = (text, w, h, back, ink, size)

    def plate(self, name, w=None, h=None):
        """A painted sign on the XZ plane, facing -Y, centred: board, brush lettering, a screw in each corner."""
        text, w0, h0, back, ink, size = self.signs[name]
        w, h = w or w0, h or h0
        m = P.box(w, .012, h, pal(back, .6), .003, (0, .006, 0))
        if detail() == 2:
            return m
        high = h*size*.9
        wide = min(high*.66, w*.90/len(text)/1.24)
        m.join(brushed(text, high, pal(ink, .5), wide, len(text), step=1).turned("x", 90).at(0, -.0035, .0))
        if fine():
            e = min(.05, h*.12)
            for x in (-w/2+e, w/2-e):
                for z in (-h/2+e, h/2-e):
                    m.join(rivet(.008, .005, STEEL).turned("x", 90).at(x, 0, z))
        return m

    def quad(self, name, p0, p1, p2, p3):
        """Counter-clockwise from outside. p0 to p1 runs along the sheet."""
        donor, cell = self.kind[name]
        p = [np.asarray(q, float) for q in (p0, p1, p2, p3)]
        ln = max(np.linalg.norm(p[1]-p[0]), np.linalg.norm(p[2]-p[3]))
        ht = max(np.linalg.norm(p[3]-p[0]), np.linalg.norm(p[2]-p[1]))
        sd = zlib.crc32(repr([[round(float(c), 2)+0.0 for c in q] for q in p]).encode())
        r = self.base
        W, H = r.a[1], r.b[1]
        if detail() == 2:
            cell = (max(cell[0], ln/2), max(cell[1], ht/2))
        elif detail() == 1 and self.far:
            cell = (cell[0]*2, cell[1]*2)
        at = lambda a, b: (1-a)*(1-b)*p[0]+a*(1-b)*p[1]+a*b*p[2]+(1-a)*b*p[3]
        n = np.cross(p[2]-p[0], p[3]-p[1])
        n = n/max(np.linalg.norm(n), 1e-9)
        m = Mesh()
        for i, (a0, a1, rows) in enumerate(cells(ln, ht, cell, donor, sd)):
            for j, (b0, b1, c) in enumerate(rows):
                w, h = min(a1-a0, W), min(b1-b0, H)
                u, v = ((sd+i*37+j*101) % 97)/97*(W-w), ((sd+i*53+j*17) % 89)/89*(H-h)
                m.add([at(a0/ln, b0/ht), at(a1/ln, b0/ht), at(a1/ln, b1/ht), at(a0/ln, b1/ht)], [(0, 1, 2, 3)], "paint:"+c,
                      [r.uv(*q) for q in ((u, v), (u+w, v), (u+w, v+h), (u, v+h))])
                if fine() and not self.far and j:
                    e = .010/ht
                    m.join(bead([(at(a/ln, b0/ht+e)-n*.002, at(a/ln, b0/ht)+n*.0045, at(a/ln, b0/ht-e)-n*.002) for a in (a0, a1)]))
            if fine() and not self.far and i:
                e = .010/ln
                m.join(bead([(at(a0/ln-e, b)-n*.002, at(a0/ln, b)+n*.0045, at(a0/ln+e, b)-n*.002) for b in (0, 1)]))
        return m

    def box(self, name, sx, sy, sz, at=(0, 0, 0), skip="", trim=DARK):
        """Plated box centred on at, angle iron along its edges. skip: faces to leave out, any of 'xXyYzZ' (small is minus)."""
        x, y, z = sx/2, sy/2, sz/2
        c = lambda a, b, d: (at[0]+a*x, at[1]+b*y, at[2]+d*z)
        f = {"X": ((1, -1, -1), (1, 1, -1), (1, 1, 1), (1, -1, 1)), "x": ((-1, 1, -1), (-1, -1, -1), (-1, -1, 1), (-1, 1, 1)),
             "y": ((-1, -1, -1), (1, -1, -1), (1, -1, 1), (-1, -1, 1)), "Y": ((1, 1, -1), (-1, 1, -1), (-1, 1, 1), (1, 1, 1)),
             "Z": ((-1, -1, 1), (1, -1, 1), (1, 1, 1), (-1, 1, 1)), "z": ((-1, 1, -1), (1, 1, -1), (1, -1, -1), (-1, -1, -1))}
        m = Mesh()
        for k, q in f.items():
            if k not in skip:
                m.join(self.quad(name, *(c(*e) for e in q)))
        if fine() and trim and not self.far:
            t, e = min(.03, min(sx, sy, sz)*.16), .004
            d = t/2-e
            for a in (-1, 1):
                for b in (-1, 1):
                    m.join(P.box(sx+2*e, t, t, trim, 0, (at[0], at[1]+a*(y-d), at[2]+b*(z-d))))
                    m.join(P.box(t, sy+2*e-2*t, t, trim, 0, (at[0]+a*(x-d), at[1], at[2]+b*(z-d))))
                    m.join(P.box(t, t, sz+2*e-2*t, trim, 0, (at[0]+a*(x-d), at[1]+b*(y-d), at[2])))
        return m

    def drum(self, name, profile, n=24, cap0=False, cap1=False):
        """A plated lathe along +Z."""
        donor, cell = self.kind[name]
        r = self.base
        z = np.array([q for _, q in profile])
        d = np.r_[0, np.cumsum(np.hypot(np.diff([q for q, _ in profile]), np.diff(z)))]
        R = max(q for q, _ in profile)
        round_ = 2*math.pi*R
        fu, fv = min(1, r.a[1]/round_), min(1, r.b[1]/d[-1])
        m = P.lathe(profile, "paint", n, cap0, cap1, uv=lambda i, t: r.uv(t*round_*fu, d[i]*fv))
        rings = len(profile)-1
        sides = sum(1 for f in m.f if len(f[0]) in (3, 4))//rings
        rng = np.random.default_rng(int(R*100)+rings*7+len(name))
        cols, p = zip(*DONORS[donor])
        p = np.array(p)/sum(p)
        cut = {}
        for i in range(rings):
            k = max(2, min(sides//2, round(round_/(cell[0]*1.6))))
            e = sorted({int(q) for q in np.linspace(0, sides, k, endpoint=False)+rng.integers(0, max(1, sides//k))} | {0})
            cut[i] = [(e[j], (e+[sides])[j+1], shade(cols[rng.choice(len(cols), p=p)], rng.normal(0, .035))) for j in range(len(e))]
        for q in range(rings*sides):
            i, k = divmod(q, sides)
            c = next(c for a, b, c in cut[i] if a <= k < b)
            m.f[q] = (m.f[q][0], "paint:"+c, *m.f[q][2:])
        m.f = [(a, "darkmetal" if len(a) > 4 else b, c, None if len(a) > 4 else u) for a, b, c, u in m.f]
        if fine() and not self.far:
            for i in range(rings):
                (r0, z0), (r1, z1) = profile[i], profile[i+1]
                if min(r0, r1) < .05:
                    continue
                for a, _, _ in cut[i][1:]:
                    t = 2*math.pi*a/sides
                    c, s = math.cos(t), math.sin(t)
                    at = lambda q, z_, o, e: ((q+o)*c-e*s, (q+o)*s+e*c, z_)
                    m.join(bead([(at(q, z_, -.002, -.011), at(q, z_, .005, 0), at(q, z_, -.002, .011)) for q, z_ in ((r0, z0), (r1, z1))]))
                if i:
                    m.join(P.lathe([(r0-.004, z0-.012), (r0+.005, z0), (r0-.004, z0+.012)], BEAD, n))
        return m

    def prism(self, name, outline, y0, y1, ends=True):
        """An (x, z) outline, counter-clockwise seen from -Y, pushed along Y. Sheds and roofs."""
        n, m = len(outline), Mesh()
        for k in range(n):
            (ax, az), (bx, bz) = outline[k], outline[(k+1) % n]
            m.join(self.quad(name, (ax, y0, az), (ax, y1, az), (bx, y1, bz), (bx, y0, bz)))
        if ends:
            r, c = self.base, "paint:"+DONORS[self.kind[name][0]][0][0]
            x0, z0 = min(a for a, _ in outline), min(b for _, b in outline)
            k = min(1, r.a[1]/(max(a for a, _ in outline)-x0), r.b[1]/(max(b for _, b in outline)-z0))
            uv = [r.uv((a-x0)*k, (b-z0)*k) for a, b in outline]
            m.add([(a, y0, b) for a, b in outline], [tuple(range(n))], c, uv)
            m.add([(a, y1, b) for a, b in outline], [tuple(range(n))[::-1]], c, [uv[::-1]])
        return m


def grime(r, streaks=40, chips=60, along="b"):
    """The neutral picture that plate colours tint: dirt and small chips, no edges and no lettering."""
    a0, a1, b0, b1 = *r.a, *r.b
    r.fill(r.at.base, rough=.58)
    r.streaks(a0, b0+(b1-b0)*.15, a1, b1, streaks, (b1-b0)*.25 if along == "b" else (a1-a0)*.12, along=along, alpha=.16)
    r.chips(a0, b0, a1, b1, chips)


# ---------------------------------------------------------------- structure
def lattice(a, b, w, h=None, bays=6, mat=YELLOW, r=.05, taper=1.0, up=(0, 0, 1), sides=7, plates=False):
    """Welded square truss from a to b. taper: size at b compared with a. plates: gussets at the joints, for trusses near people."""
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
    n = sides if fine() else 4
    for c in range(4):
        m.join(P.tube([rs[0][c], rs[-1][c]], r, mat, n))
    if detail() == 2:
        return m
    thin = 4 if sides < 5 else 5 if sides < 8 else 7
    def bar(p, q):
        g = P.tube([p, q], r*.6, mat, thin)
        if sides < 5:                                         # its ends are inside the chords
            g.f = g.f[:-2]
        m.join(g)
    for i in range(bays+1):
        for c in range(4):
            e = (c+1) % 4
            if fine() and (sides > 4 or (i+c) % 2 == 0 or i in (0, bays)):
                bar(rs[i][c], rs[i][e])
            if i < bays:
                p, q = (rs[i][c], rs[i+1][e]) if (i+c) % 2 else (rs[i][e], rs[i+1][c])
                bar(p, q)
            if plates and fine() and c in (0, 2) and 0 < i < bays:
                f = np.cross(rs[i][e]-rs[i][c], d)
                f /= np.linalg.norm(f)
                u = (rs[i][e]-rs[i][c])/np.linalg.norm(rs[i][e]-rs[i][c])
                o = rs[i][c]
                t = [o-d*r*3, o+d*r*3, o+d*r*1.2+u*r*3.2, o-d*r*1.2+u*r*3.2]
                m.add([p+f*.006 for p in t]+[p-f*.006 for p in t], [(0, 1, 2, 3), (7, 6, 5, 4)]+[((k+1) % 4, k, 4+k, 4+(k+1) % 4) for k in range(4)], mat)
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
        size = max(1, np.linalg.norm(P4[3]-P4[0])/2)
        w, o = min(.045, .03*size), .014                      # square frame with a rubber seal, bolted through
        c = [np.array(q) for q in ((l, b), (r, b), (r, t), (l, t))]
        L = [np.linalg.norm(at(*c[(k+1) % 4])-at(*c[k])) for k in range(4)]
        ww, hh = max(L[0], L[2]), max(L[1], L[3])

        def bar(p, q, half, mat, front, back):
            z = (q-p)/np.linalg.norm(q-p)
            side = np.cross(nrm, z)
            v = [e+side*sx*half+nrm*(front if k else -back) for e in (p, q) for sx, k in ((-1, 0), (1, 0), (1, 1), (-1, 1))]
            m.add(v, [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], mat)
        for k in range(4):
            p, q = at(*c[k]), at(*c[(k+1) % 4])
            e = (q-p)/np.linalg.norm(q-p)*w
            bar(p-e*(k % 2 == 0), q+e*(k % 2 == 0), w, frame, o+.002*(k % 2), thick+o+.002*(k % 2))
            if fine():
                inx = (at((l+r)/2, (b+t)/2)-(p+q)/2)
                inx = inx/np.linalg.norm(inx)*(w+.006)
                bar(p+inx, q+inx, .008, "rubber", -.012, thick-.012)
                for f in np.linspace(0, 1, max(2, round(np.linalg.norm(q-p)/(.30 if LEAN < 2 else 1.0))+1))[(k % 2):(-1 if k % 2 else None)]:
                    m.join(P.cyl(.009, .006, STEEL, 6) if LEAN < 2 else rivet(.014, .010, STEEL), P.between(p+(q-p)*f+nrm*(o+.002), p+(q-p)*f+nrm))
        for k in range(bars):
            u = l+(r-l)*(k+1)/(bars+1)
            bar(at(u, b), at(u, t), w*.62, frame, o-.004, thick+o-.004)
    return m


def porthole(r=.2, glass="glass", deep=0.0, inside=False):
    """Round window looking along +Z, foot on z = 0. deep: length of the tube behind it, which hides a square hole.
    inside: the ring for the room side, without glass."""
    m = P.lathe([(r*1.42, -.02), (r*1.42, .022), (r*1.36, .030), (r*1.12, .030), (r*1.08, .046), (r*1.0, .046), (r*.97, .02)], STEEL, 32)
    m.join(P.lathe([(r*.97, .02), (r*.95, .012), (r*.93, .012)], "rubber", 32))
    if not inside:
        m.join(P.lathe([(r*.94, .010), (0, .012)], glass, 32))
    if deep:
        m.join(P.lathe([(r*.97, -deep), (r*.97, .02)], STEEL, 32).flipped())
    if fine():
        for k in range(10):
            a = k*math.pi/5
            m.join(P.cyl(.011, .009, DARK, 6).at(r*1.24*math.cos(a), r*1.24*math.sin(a), .029))
    return m


def tyre(r=.42, w=.24, held=True):
    """Old tyre used as a fender, axle along Z, foot on z = 0. held: clamped down by a bar and one long bolt through its middle."""
    bead_ = r*.56
    out = [(bead_, w*.10), (r*.62, .012), (r*.80, 0), (r*.93, w*.08), (r*.985, w*.20)]
    if fine():
        for z in (.34, .66):
            out += [(r, w*(z-.05)), (r-.012, w*(z-.04)), (r-.012, w*(z+.04)), (r, w*(z+.05))]
    out += [(r*.985, w*.80), (r*.93, w*.92), (r*.80, w), (r*.62, w-.012), (bead_, w*.90)]
    m = P.lathe(out, "rubber", 32)
    m.join(P.lathe([(bead_, w*.10), (r*.66, w*.5), (bead_, w*.90)], "rubber", 28).flipped())
    if fine():
        for k in range(24):                                   # tread blocks worn to the shoulder
            for z in (.13, .87):
                m.join(P.box(.014, .05, w*.13, "rubber", 0, (r*.965, 0, w*z)).turned("z", 15*k+(7 if z > .5 else 0)))
        if held:
            m.join(P.box(r*1.5, .07, .014, STEEL, .003, (0, 0, w+.006))).join(P.cyl(.045, .006, STEEL, 20).at(z=w+.013))
            m.join(P.cyl(.024, .018, DARK, 6).at(z=w+.019)).join(P.cyl(.014, .03, STEEL, 10).at(z=w+.019)).join(P.rod((0, 0, -.01), (0, 0, w), .013, STEEL, 10))
    return m


def winch(w=.7, r=.24, frame=YELLOW):
    """Cable drum with its motor and gear case, axle along X, standing on z = 0."""
    full = fine() and LEAN < 2
    zc = r*1.3
    m = Mesh()
    k = 14 if full else 5 if fine() else 1
    rope = [(r*.70, 0)]+[(r*(.78 if i % 2 else .74), w*.92*(i+.5)/k) for i in range(k)]+[(r*.70, w*.92)]
    m.join(P.lathe(rope, pal("#77736A", .5, .5), 24).turned("y", 90).at(-w*.46, 0, zc))
    for x in (-w*.46, w*.46):
        m.join(P.lathe([(0, -.012), (r*1.08, -.012), (r*1.12, -.008), (r*1.12, .008), (r*1.08, .012), (0, .012)], DARK, 28).turned("y", 90).at(x, 0, zc))
    for s in (-1, 1):                                         # cheek plates on a foot
        x = s*(w/2+.02)
        cheek = [(-r*1.0, 0), (r*1.0, 0), (r*.85, .06), (r*.36, zc+r*.30), (-r*.36, zc+r*.30), (-r*.85, .06)]
        m.join(P.slab(cheek, -.012, .012, frame).moved(np.array([[0, 0, 1, x], [1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 0, 1.0]])))
        m.join(P.box(.10, r*2.1, .014, frame, .003, (s*(w/2+.05), 0, .007)))
        m.join(P.cyl(r*.24, .05, STEEL, 20, bevel=.006).turned("y", 90*s).at(s*(w/2+.03), 0, zc))
        for y in (-r*.8, r*.8):
            m.join(bolts([(s*(w/2+.065), y, .014)], .012, .012)) if full else None
    m.join(P.rod((-w/2, r*.80, .10), (w/2, r*.80, .10), .018, frame, 10)).join(P.rod((-w/2-.03, 0, zc), (w/2+.03, 0, zc), r*.17, STEEL, 10))
    x = w/2+.03                                               # gear case and motor on the starboard side
    m.join(P.box(.13, r*1.5, r*1.7, RED, .02, (x+.075, 0, zc*.92)))
    fins = [(.7, 0)]+[q for i in range(7 if LEAN < 2 else 3) for q in ((1.0, .06+i*.055), (1.0, .075+i*.055), (.86, .08+i*.055), (.86, .11+i*.055))]+[(.95, .46), (.8, .49), (0, .49)]
    if fine():
        m.join(P.lathe([(a*r*.50, z*max(.5, w*.8)) for a, z in fins], pal(GREYP, .5, .4), 24).turned("y", 90).at(x+.14, 0, zc))
        m.join(P.box(.09, .10, .06, DARK, .008, (x+.24, 0, zc+r*.52)))
        m.join(P.tube([(x+.24, .04, zc+r*.55), (x+.24, r*.9, zc+r*.5), (x+.16, r*1.0, .04), (x+.05, r*1.0, .012)], .010, BLACK, 8, .05))
    else:
        m.join(P.cyl(r*.5, .3, pal(GREYP, .5, .4), 14).turned("y", 90).at(x+.14, 0, zc))
    return m


def hook(drop=.6):
    """Hook block hanging from the origin on two falls of wire rope."""
    m = Mesh()
    fair = 10 if LEAN < 2 else 7
    for x in (-.05, .05):
        m.join(P.rod((x, 0, 0), (x*1.2, 0, -drop-.05), .008, STEEL, 8))
    z = -drop-.12
    for y in (-.05, .05):                                     # sheave between two cheeks
        m.join(P.slab(P.rounded(.22, .30, .07), -.006, .006, RED).turned("x", 90).at(0, y, z))
    m.join(P.lathe([(.022, -.02), (.10, -.03), (.085, 0), (.10, .03), (.022, .02)], STEEL, 24).turned("x", 90).at(0, 0, z+.03))
    m.join(P.cyl(.025, .14, STEEL, 14).turned("x", 90).at(0, .07, z+.03)).join(P.box(.07, .08, .05, DARK, .01, (0, 0, z-.15)))
    p = [(0, 0, z-.14), (0, 0, z-.24)]+[(-.012-.085*math.sin(t), 0, z-.32-.085*math.cos(t)) for t in np.linspace(math.radians(160), math.radians(-105), fair)]
    m.join(P.tube(p, .024, STEEL, 10)).join(P.cyl(.03, .02, STEEL, 12).at(p[-1][0]-.0, 0, p[-1][2]-.01))
    return m.join(P.rod((.015, 0, z-.25), (.075, 0, z-.30), .006, RED, 6))


def claw(s=1.0):
    """Four-finger salvage grab, hanging from the origin: tapered plate fingers, each with its own ram."""
    rust = pal(RUST, .6, .4)
    m = P.lathe([(0, 0), (.10, 0), (.10, -.10), (.20, -.13), (.22, -.17), (.22, -.36), (.18, -.40), (0, -.40)][::-1], RED, 24)
    m = Mesh().join(m).join(P.lathe([(.222, -.31), (.245, -.30), (.245, -.25), (.222, -.24)], STEEL, 24))
    out = [(.16, -.30), (.62, -.52), (.60, -1.02), (.14, -1.34)]
    wide = (.075, .085, .06, .015)
    for k in range(4):
        f = Mesh()
        for (a, b), (c, d), w0, w1 in zip(out, out[1:], wide, wide[1:]):
            n = np.array([-(d-b), c-a])/math.hypot(c-a, d-b)*.028
            v = [(x+sx*n[0], sy*w, z+sx*n[1]) for x, z, w in ((a, b, w0), (c, d, w1)) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
            f.add(v, [(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)], rust)
        for x, z in out[:3]:
            f.join(P.rod((x, -.095, z), (x, .095, z), .042, DARK, 14))
        if detail() < 2:
            f.join(P.rod((.20, 0, -.16), (.42, 0, -.33), .034, DARK, 12)).join(P.rod((.40, 0, -.31), (.545, 0, -.46), .02, STEEL, 12))
        m.join(f.turned("z", 45+90*k))
    return m.moved(np.diag([s, s, s, 1.0]))


def cuff(p, to, r, mat=YELLOW, long=.11):
    """Welded sleeve where a bar of radius r passes through a skin at p, along the line to `to`."""
    p, d = np.asarray(p, float), np.subtract(to, p)
    d = d/np.linalg.norm(d)
    w = long/2
    m = P.lathe([(r-.002, -w), (r+.016, -w+.004), (r+.020, -w+.012), (r+.020, w-.012), (r+.016, w-.004), (r-.002, w)], mat, 16)
    m.join(P.lathe([(r+.018, .0), (r+.032, .004), (r+.018, .016)], BEAD, 16))
    return m.moved(P.between(p, p+d))


def through(hull, a, b, r, mat=YELLOW, long=.12):
    """The cuff for a bar from a (inside the hull) to b (outside), wherever it crosses the skin."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    if detail() == 2:
        return Mesh()
    for t in np.linspace(0, 1, 200):
        c = a+(b-a)*t
        s = c[1]+hull.o
        if not hull.s0 < s < hull.s1 or abs(c[0]) > hull.half_width(s, c[2]):
            return cuff(c, b, r, mat, long)
    return Mesh()


def nozzle(r, length, throat=.35, mat="darkmetal", n=36, cap=True):
    """Smaller rocket bell than parts.bell and a third of its cost: mouth down at z = 0, rolled lip, hoops, feed pipes, injector (cap)."""
    k = (8 if LEAN < 2 else 6) if fine() else 4
    pr = [(r*(throat+(1-throat)*(1-t)**.62), length*t) for t in 1-np.linspace(1, 0, k)**1.25]
    at = lambda z: float(np.interp(z, [q for _, q in pr], [a for a, _ in pr]))
    m = P.lathe(pr, mat, n).join(P.lathe([(q*.965, z+.002) for q, z in pr], "throat", n).flipped()).join(P.lathe([(0, length), (r*throat, length)], "throat", 20).flipped())
    if cap:
        m.join(P.cyl(r*throat*1.45, length*.30, mat, 24, r2=r*throat*1.1).at(z=length+.002))
    if fine():
        m.join(P.lathe([(r*.955, .004), (r*.97, -.012), (r*1.0, -.012), (r*1.02, .006), (r*.99, .020)], STEEL, n))
        for t in (.22, .48, .74) if LEAN < 2 else (.30, .62):
            z, w = length*t, length*.022
            m.join(P.lathe([(at(z-w)-.003, z-w), (at(z)+w*.9, z), (at(z+w)-.003, z+w)], STEEL, n))
        for a in range(4):
            m.join(P.tube([(at(length*t)+.022, 0, length*t) for t in (.08, .28, .52, .76, .97)], .012, COPPER, 5).turned("z", 90*a+20))
    return m


def worklamp(r=.09):
    """Flood lamp facing +Y on a stirrup, standing on z = 0, its middle at z = r + .07."""
    z = r+.07
    m = P.lathe([(0, 0), (r*.45, 0), (r*.55, .02), (r*.92, .055), (r, .075), (r, .115), (r*1.08, .118), (r*1.08, .140), (r*.90, .142), (r*.86, .125)], DARK, 24)
    m.join(P.lathe([(r*.88, .124), (0, .128)], "light", 24))
    if fine():
        for k in range(3):
            m.join(P.lathe([(r*(.62+.13*k), .018+k*.013), (r*(.80+.12*k), .020+k*.013), (r*(.62+.13*k), .024+k*.013)], DARK, 20))
        for x in (-r*.32, r*.32):
            m.join(P.box(.006, r*1.9, .006, STEEL, 0, (x, 0, .143)))
    m = m.turned("x", -90).at(0, -.07, z)
    m.join(P.tube([(-r*1.18, 0, z), (-r*1.18, 0, .02), (r*1.18, 0, .02), (r*1.18, 0, z)], .010, STEEL, 8, .03)).join(P.rod((-r*1.24, 0, z), (r*1.24, 0, z), .009, STEEL, 8))
    return m.join(P.cyl(.035, .03, STEEL, 12))


def flask(r=.2, L=1.0, c=CREAM, n=2):
    """Gas bottle lying along Y on saddles with steel straps, standing on z = 0, centred."""
    z = r+.05
    m = P.lathe([(0, 0), (r*.45, .012), (r*.80, r*.22), (r*.97, r*.48), (r, r*.66), (r, L-r*.66), (r*.97, L-r*.48), (r*.80, L-r*.22), (r*.45, L-.012), (0, L)], pal(c, .5), 28).turned("x", -90).at(0, -L/2, z)
    if detail() == 2:
        return m
    m.join(P.cyl(r*.18, .06, STEEL, 14).turned("x", -90).at(0, L/2-.012, z)).join(P.lathe([(r*.985, 0), (r+.004, .002), (r+.004, .05), (r*.985, .052)], pal(ORANGE, .5), 28).turned("x", -90).at(0, L*.22, z))
    if LEAN > 1:
        for k in range(n):
            y = -L*.30+k*L*.60/(n-1)
            m.join(P.lathe([(r+.003, -.022), (r+.006, .022)], STEEL, 28).turned("x", 90).at(0, y, z)).join(P.box(r*1.5, .07, z-r*.55, DARK, 0, (0, y, (z-r*.55)/2)))
        return m
    for k in range(n):
        y = -L*.30+k*L*.60/(n-1)
        m.join(P.lathe([(r, -.022), (r+.007, -.020), (r+.007, .020), (r, .022)], STEEL, 28).turned("x", 90).at(0, y, z))
        m.join(P.box(r*1.5, .07, z-r*.55, DARK, .004, (0, y, (z-r*.55)/2))).join(P.box(r*1.9, .09, .012, DARK, .002, (0, y, .006)))
        if fine():
            m.join(bolts([(a*r*.88, y, .012) for a in (-1, 1)], .009, .009)).join(P.box(.03, .05, .02, STEEL, .003, (r*.55, y, z+r*.86)))
    return m


def hatch(w=.4, h=.3, c=CREAM, handle=True):
    """Service door on z = 0 facing +Z: raised leaf, two hinges, latch, warning edge."""
    m = P.box(w+.05, h+.05, .010, DARK, .002, (0, 0, .005)).join(P.box(w, h, .022, pal(c, .55), .004, (0, 0, .013)))
    if fine():
        for x in (-w*.3, w*.3):
            m.join(P.cyl(.009, .06, STEEL, 10).turned("y", 90).at(x-.03, h/2+.006, .022)).join(P.box(.05, .05, .004, STEEL, 0, (x, h/2-.022, .026)))
        if handle:
            m.join(grip(min(.2, w*.55), STEEL).at(0, -h*.22, .024))
        for x in (-w*.40, w*.40):
            m.join(P.cyl(.013, .006, STEEL, 14).at(x, -h*.38, .024)).join(P.box(.016, .003, .002, BLACK, 0, (x, -h*.38, .031)))
        m.join(P.box(w*.42, h*.11, .002, pal(OCHRE), 0, (0, h*.12, .025)))
    return m


def sleeve(top, low, r=.15, mat=YELLOW):
    """Outer tube of a sliding leg, from z = low up to top: thick rim, rings, a wiper seal, grease nipples."""
    m = P.lathe([(r*.72, low-.02), (r*1.02, low-.02), (r*1.18, low), (r*1.18, low+.07), (r*1.04, low+.09), (r, low+.10), (r, top-.03), (r*.96, top), (0, top+.012)], mat, 28)
    m.join(P.lathe([(r*.62, low-.012), (r*.74, low-.018)], "rubber", 28))
    if fine():
        m.join(bolts(parts.round_about(r*1.09, 8, 0), .010, .009).turned("x", 180).at(0, 0, low-.0)) 
        for z in np.arange(low+.38, top-.1, .42):
            m.join(P.lathe([(r, z-.02), (r+.014, z-.016), (r+.014, z+.016), (r, z+.02)], mat, 28))
    return m


def pad_leg(L, r=.095, foot=.42):
    """Leg that slides in a sleeve: chromed ram from z = .1 down, ball joint, ribbed foot pad at z = -L, brake hose in clips."""
    m = P.cyl(r, L-.16, parts.CHROME, 24).at(z=-L+.26)
    m.join(P.lathe([(r*1.05, -L+.20), (r*1.35, -L+.21), (r*1.35, -L+.30), (r, -L+.32)], DARK, 24))
    m.join(P.lathe([(r*.9, -L+.13), (r*1.15, -L+.16), (r*1.18, -L+.19), (r*1.0, -L+.22)], STEEL, 24))
    m.join(P.lathe([(foot*.94, -L), (foot, -L+.012), (foot, -L+.040), (foot*.92, -L+.055), (foot*.42, -L+.10), (r*1.5, -L+.15), (r*.9, -L+.155)], "darkmetal", 36, cap0=True))
    if fine():
        for k in range(8):                                    # ribs from the socket to the rim
            q = [(r*1.2, .150), (r*1.2, .06), (foot*.90, .045), (foot*.90, .060)]
            m.join(P.slab([(a, b) for a, b in q], -.007, .007, "darkmetal").turned("x", 90).turned("z", 45*k).at(z=-L))
        m.join(bolts(parts.round_about(r*1.42, 6, 0), .009, .008).at(z=-L+.150))
        y = r+.030
        m.join(P.tube([(0, y, -.02), (0, y, -L+.42), (.03, y+.05, -L+.34), (.05, y+.03, -L+.22), (.02, r*.9, -L+.18)], .011, parts.HOSE, 8, .05))
        for z in np.linspace(-.10, -L+.50, 3):
            m.join(P.lathe([(r, z-.012), (r+.006, z-.010), (r+.006, z+.010), (r, z+.012)], STEEL, 24)).join(P.box(.034, .046, .024, STEEL, .003, (0, y-.005, z)))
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
    "calloway": (pal("#86592F", .55), BRASS, BRASS), "volt": (pal("#232222", .4), pal("#6E1212"), pal("#3A3938", .4)),
    "patch": (pal(ORANGE, .65), pal(CREAM), YELLOW), "blue": (pal(BLUE, .6), pal(ORANGE), "bare"),
}


def door_leaf(w, h, mat, stripe, thick=.06, port=True):
    """The kit's door leaf with plain bar handles and a square light, for a ship with a street of them."""
    m = P.box(w, thick, h, mat, .015, (0, 0, h/2))
    for s in (-1, 1):
        y = s*(thick/2+.004)
        a, b = (h*.25, h*.74), (h*.36, h*.36)
        for z, k in zip(a, b):
            if port and z > h/2:                              # the panel goes round the window
                for x, sx, zz, sz in ((-(w*.78+.24)/4, (w*.78-.24)/2, z, k), ((w*.78+.24)/4, (w*.78-.24)/2, z, k), (0, .24, z+(k+.34)/4, (k-.34)/2), (0, .24, z-(k+.34)/4, (k-.34)/2)):
                    m.join(P.box(sx, .012, sz, mat, 0, (x, y, zz)))
                m.join(P.box(.236, .004, .336, "glass", 0, (0, s*(thick/2+.004), z)))
                for x, sx, zz, sz in ((-.125, .03, z, .37), (.125, .03, z, .37), (0, .22, z+.175, .03), (0, .22, z-.175, .03)):
                    m.join(P.box(sx, .020, sz, STEEL, 0, (x, s*(thick/2+.010), zz)))
            else:
                m.join(P.box(w*.78, .012, k, mat, 0, (0, y, z)))
        m.join(P.box(w*.98, .006, .07, stripe, 0, (0, y, h*.5))) if stripe else None
        m.join(P.box(.05, .008, .30, DARK, 0, (w*.40, s*(thick/2+.011), h*.5))).join(grip(.20, STEEL, .009, .045).turned("y", 90).turned("z", 90*s if s > 0 else -90).at(w*.40, s*(thick/2+.015), h*.5))
    return m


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
                s.inside.join(P.tube(pts, .035, YELLOW if style != "harrow" else pal(RUST), 10, .06).turned("z", turn), T(*pos))
        if leaf:
            part = s.part(name, pos, where="inside")
            part.join((P.door_leaf if LEAN < 2 else door_leaf)(w-.01, h-.01, mat, stripe, .06, port).turned("z", turn))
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


def against(ship, mesh, x, y, z, turn=0, solid=None):
    """The same for things whose back is at y = 0 of their own: the box sits in front of the back, not round it."""
    ship.inside.join(mesh, chain(T(x, y, z), rot("z", turn)))
    if solid:
        t = math.radians(turn)
        d = solid[1]/2
        ship.solid((x+math.sin(t)*d, y-math.cos(t)*d, z+solid[2]/2), solid, rot("z", turn), "furniture")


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


def airstair(ship, name, sill, ground, width, run, group, start=.35, rail=.6, wire=YELLOW, parts=2, back=.38):
    """Steps in a starboard doorway: they roll out over the sill, swing down, then slide out to their full length.
    sill: (x, y, floor height). parts: flights, each a little narrower. back: how far inside the skin they stand when stowed.
    People walk up slopes of 45 degrees at most, so run must be no shorter than the drop."""
    x, y, z = sill
    x, rise = x+.03, z-ground
    a, h, L = run/parts, rise/parts, math.hypot(run, rise)
    k = math.ceil(h/.17)                                     # low steps: two of them ahead still count as a step up, not a wall
    along, out = np.array([run, 0, -rise])/L, np.array([rise, 0, run])/L
    turn = 180-math.degrees(math.atan2(run, rise))+2
    lift, span, made = .06, 1-start, []                      # the hinge stands this far above the sill
    for j in range(parts):
        at = (x, y, z+lift) if not j else (x+a*j, y, z-h*j)
        part, w = ship.part(name+("", "_lower", "_last")[j], at, where="outside", parent=made[-1].name if made else None), width-.1*j
        m = P.steps(h, a, w, k, rails=False).at(0, -a, -h).turned("z", 90)     # climbs inboard to its pivot
        if fine():
            for sg in (-1, 1):                               # handrail bolted to the side plates, short of the hinge so that it folds clear of the floor
                e = sg*(w/2+.042)
                q = [(.52, e, -.52*h/a-.02), (.34, e, rail-.34*h/a), (a-.06, e, rail-h+.06*h/a), (a-.06, e, -h+.04)]
                m.join(P.tube(q, .015, wire, 10, .05))
                for u, _, v in (q[0], q[3]):
                    m.join(P.box(.05, .012, .07, wire, .002, (u, sg*(w/2+.041), v))).join(P.cyl(.009, .008, DARK, 6).turned("x", -90*sg).at(u, sg*(w/2+.047), v-.02))
        part.join(m.at(0, 0, 0 if j else -lift))
        made.append(part)
        if not j:
            ship.moves(part, group, slide=back, axis=(1, 0, 0), start=start, end=start+.25*span, rest=1)
            ship.moves(part, group, turn=turn, axis="y", start=start+.25*span, end=start+.7*span, rest=1)
        else:                                                # stowed, each flight lies under the one it slides from
            go = along*L/parts+out*.045
            ship.moves(part, group, slide=np.linalg.norm(go), axis=go, start=start+.6*span, end=1, rest=1)
    n = parts*k
    for i in range(n):
        ship.solid((x+run*(n-i-.5)/n, y, ground+rise*(i+1)/n-.03), (run/n+.03, width-.1*(parts-1-i//k), .06), kind="ramp", door=group, when="open")


# ---------------------------------------------------------------- things in rooms


def lean(on):
    """Simpler small things, for a ship with dozens of them (1 or True) or hundreds (2). Set it at the top of build()."""
    global LEAN
    LEAN = on


KHAKI, PAPER = "#8C8468", "#E4DDD2"
SKIN = pal("#CFC6B2", .9)
_face = lambda m: m.turned("x", 90)                           # +Z of a fitting becomes -Y, out of a front


def _disc(r, h, mat, n=12, r2=None):
    """Closed at the top only, exactly n sides: for small round things there are hundreds of."""
    r2 = r if r2 is None else r2
    a = [(math.cos(2*math.pi*k/n), math.sin(2*math.pi*k/n)) for k in range(n)]
    m = Mesh().add([(r*c, r*q, 0) for c, q in a]+[(r2*c, r2*q, h) for c, q in a], [(k, (k+1) % n, n+(k+1) % n, n+k) for k in range(n)], mat, smooth=True)
    return m.add([(r2*c, r2*q, h) for c, q in a], [tuple(range(n))], mat)


def _spin(profile, mat, n):
    """A lathe with exactly n sides, for middling round things there are dozens of."""
    a = [(math.cos(2*math.pi*k/n), math.sin(2*math.pi*k/n)) for k in range(n)]
    m = Mesh()
    f = [(i*n+k, i*n+(k+1) % n, (i+1)*n+(k+1) % n, (i+1)*n+k) for i in range(len(profile)-1) for k in range(n)]
    return m.add([(r*c, r*q, z) for r, z in profile for c, q in a], f, mat, smooth=True)


def gauge(r=.05, turn=0.0):
    """Dial on z = 0 facing +Z: bezel, face, ticks, needle."""
    if LEAN > 1:
        m = _spin([(r*1.12, 0), (r*1.10, r*.42), (r*.90, r*.44)], STEEL, 10 if r < .07 else 20)
        n = 10 if r < .07 else 20
        m.add([(r*.9*math.cos(2*math.pi*k/n), r*.9*math.sin(2*math.pi*k/n), r*.43) for k in range(n)], [tuple(range(n))], pal("#E9E4D6", .4))
        return m.join(P.box(r*.07, r*.80, .002, RED, 0, (0, r*.25, r*.43+.004)).turned("z", turn))
    m = P.lathe([(r*1.12, 0), (r*1.12, r*.35), (r*1.0, r*.42), (r*.90, r*.30)], STEEL, 20)
    m.join(P.lathe([(r*.92, r*.28), (0, r*.28)], pal("#E9E4D6", .4), 20))
    if fine() and not LEAN:
        for k in range(7):
            m.join(P.box(r*.04, r*.18, .0012, BLACK, 0, (0, r*.72, r*.28+.001)).turned("z", 135-45*k))
    return m.join(P.box(r*.07, r*.80, .002, RED, 0, (0, r*.25, r*.28+.003)).turned("z", turn)).join(P.cyl(r*.10, r*.12, BLACK, 8).at(z=r*.28))


def valve(r=.09, mat=RED, stem=.07):
    """Handwheel on its stem, foot on z = 0, turning about +Z."""
    n = (7, 5, 4)[int(LEAN)]
    ring = P.lathe([(r+r*.11*math.cos(t), stem+r*.11*math.sin(t)) for t in np.linspace(-math.pi, math.pi, n+1)], mat, 20)
    m = ring.join(P.cyl(r*.14, stem+.012, STEEL, 10 if LEAN < 2 else 6))
    if LEAN < 2:
        m.join(P.cyl(r*.24, .018, mat, 12).at(z=stem-.009))
    for k in range(3 if LEAN else 5):
        m.join(P.box(r*.9, r*.14, r*.10, mat, 0, (r*.5, 0, stem)).turned("z", k*(120 if LEAN else 72)))
    return m


def _lamp(mat, r=.012):
    if LEAN > 1:
        return _disc(r, .012, mat, 8, r*.7)
    return P.cyl(r*1.35, .006, STEEL, 10).join(P.lathe([(r, .006), (r*.85, .014), (0, .018)], mat, 10))


def _toggle(up=1):
    if LEAN > 1:
        return P.box(.008, .008, .030, STEEL, 0, (0, .006*up, .015))
    return P.cyl(.009, .008, STEEL, 8).join(P.rod((0, 0, .006), (0, .012*up, .030), .0035, STEEL, 6))


def _knob(c=BLACK, r=.014):
    if LEAN > 1:
        return _disc(r, .018, c, 10, r*.8).join(P.box(r*.2, r*.9, .002, pal(CREAM), 0, (0, r*.4, .019)))
    return P.cyl(r, .018, c, 12, r2=r*.8).join(P.box(r*.2, r*.9, .002, pal(CREAM), 0, (0, r*.4, .019)))


def _button(c, s=.022):
    if LEAN > 1:
        return P.box(s, s, .014, c, 0, (0, 0, .007))
    return P.box(s*1.3, s*1.3, .005, DARK, 0, (0, 0, .0025)).join(P.box(s, s, .012, c, .003, (0, 0, .009)))


def _guard():
    """Switch under a red cover."""
    return P.box(.028, .05, .006, STEEL, 0, (0, 0, .003)).join(P.box(.022, .036, .022, RED, .004, (0, -.004, .016)))


def controls(w, h, seed=1, live=.4):
    """A sheet of instruments on z = 0, w x h, sorted into plates the way someone wired them. Facing +Z."""
    rng = np.random.default_rng(seed)
    m = Mesh()
    n = max(1, round(w/(.26 if LEAN < 2 else .50)))
    x = -w/2
    kinds = list(rng.permutation(5))
    ws = rng.uniform(.8, 1.2, n)
    ws = ws/ws.sum()*w
    for k in range(n):
        pw, cx, kind = ws[k]-.010, x+ws[k]/2, kinds[k % 5]
        x += ws[k]
        m.join(P.box(pw, h-.012, .006, (DARK, pal("#55564F", .6), pal("#4A4238", .6))[k % 3], .002, (cx, 0, .003)))
        if not fine():
            continue
        for a in (-1, 1) if LEAN < 2 else ():
            for b in (-1, 1):
                m.join(P.cyl(.004, .002, STEEL, 6).at(cx+a*(pw/2-.012), b*(h/2-.018), .006))
        z, uw, uh = .006, pw-.05, h-.06
        if kind == 0:                                         # two dials over a row of switches
            r = min(.042, uh*.24, uw*.22)
            for a in (-1, 1):
                m.join(gauge(r, rng.uniform(-110, 110)).at(cx+a*uw*.26, uh*.20, z))
            for a in np.linspace(-uw*.4, uw*.4, 4 if LEAN < 2 else 3):
                m.join(_toggle(1 if rng.random() < .6 else -1).at(cx+a, -uh*.32, z))
        elif kind == 1:                                       # push buttons in a block
            cs = (pal(CREAM), pal(ORANGE), "lightamber", GREY, "lightgreen", RED)
            for a in np.linspace(-uw*.38, uw*.38, 3 if LEAN else 4):
                for b in np.linspace(-uh*.32, uh*.32, 3 if LEAN < 2 else 2):
                    c = cs[rng.integers(6)]
                    if c.startswith("light") and rng.random() > live:
                        c = GREY
                    m.join(_button(c).at(cx+a, b, z))
        elif kind == 2:                                       # knobs with a lamp over each
            for a in np.linspace(-uw*.36, uw*.36, 3):
                m.join(_knob(BLACK, .017).turned("z", rng.uniform(-120, 120)).at(cx+a, -uh*.22, z))
                m.join(_lamp(("lightgreen", "lightamber", GREY)[rng.integers(3)], .008).at(cx+a, uh*.06, z))
            m.join(P.box(uw*.8, .03, .004, BLACK, 0, (cx, uh*.32, z+.002)))
            for a in range(5 if LEAN < 2 else 3):
                m.join(P.box(.006, .020, .002, "lightamber", 0, (cx-uw*.3+a*uw*.1, uh*.32, z+.005)))
        elif kind == 3:                                       # guarded switches and a main dial
            r = min(.055, uh*.30)
            m.join(gauge(r, rng.uniform(-90, 90)).at(cx-uw*.20, uh*.10, z))
            for b in (-.28, .28):
                m.join(_guard().at(cx+uw*.30, uh*b, z))
            m.join(_lamp("lightamber").at(cx-uw*.20, -uh*.38, z))
        else:                                                 # slide levers in slots
            for a in np.linspace(-uw*.32, uw*.32, 3):
                m.join(P.box(.010, uh*.8, .007, BLACK, 0, (cx+a, 0, z-.001)))
                b = rng.uniform(-uh*.28, uh*.28)
                m.join(P.box(.005, .012, .03, STEEL, 0, (cx+a, b, z+.015))).join(P.box(.024, .018, .014, (pal(ORANGE), pal(CREAM), YELLOW)[rng.integers(3)], .004, (cx+a, b, z+.034)))
    return m


def console(w=1.2, mat=GREY, screens=2, seed=1):
    """Desk standing on z = 0, faced from -Y: two pedestals with room for knees, a sloped top of instruments, cables behind."""
    top = chain(T(0, .12, .74), rot("x", 28))
    m = P.box(w, .5, .05, DARK, .012).moved(top)
    leg = min(.26, w*.2)
    c, s = .25*math.cos(math.radians(28)), .25*math.sin(math.radians(28))
    side = [(-.02, 0), (.38, 0), (.38, .74+s-.02), (.12-c+.02, .74-s-.02), (.12-c+.02, .52), (-.02, .44)]
    for k in (-1, 1):
        m.join(P.slab(side, -leg/2, leg/2, mat).moved(np.array([[0, 0, 1, k*(w/2-leg/2-.01)], [1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 0, 1.0]])))
        if fine():
            x = k*(w/2-leg/2-.01)
            m.join(P.box(leg-.05, .008, .34, mat, .003, (x, -.024, .24))).join(P.box(.05, .012, .012, DARK, .003, (x, -.032, .36)))
            m.join(P.box(leg+.004, .42, .06, DARK, 0, (x, .18, .03)))
            m.join(_face(bolts([(x+a*(leg/2-.045), .10+b*.28, .028) for a in (-1, 1) for b in (0, 1)], .006, .005)))
    m.join(P.box(w-.04, .02, .56, mat, .004, (0, .37, .52)))
    if fine():
        m.join(controls(w-.05, .27, seed).at(0, -.095, .025).moved(top))
        m.join(P.box(w-.06, .012, .012, STEEL, .003, (0, .052, .031)).moved(top))
        for k in range(3):                                    # loom from the desk to the deck
            x = -w*.1+k*.05
            m.join(P.tube([(x, .33, .70), (x, .33, .3), (x-.03, .34, .02)], .011, (BLACK, pal(ORANGE), DARK)[k], 8, .1))
        m.join(P.box(.2, .06, .03, STEEL, .006, (-w*.1+.03, .335, .015))).join(P.box(.17, .03, .02, STEEL, .004, (-w*.1+.05, .335, .42)))
    return m


def screen(ship, name, x, y, z, tilt=20, turn=0, w=.34, frame=DARK, foot=0.0):
    """A 4:3 screen facing -Y (the pilot), lit by the interface, on a bolted arm that reaches down to the desk.
    foot: how far along X the foot of the arm stands from the screen, for one that hangs past the end of its desk."""
    h = w*.75
    part = ship.part("screen_"+name, (x, y, z), where="inside")
    m = Mesh().add([(-w/2, -.021, -h/2), (w/2, -.021, -h/2), (w/2, -.021, h/2), (-w/2, -.021, h/2)], [(0, 1, 2, 3)], "screen")
    b = .024
    m.join(_face(P.ring(P.rounded(w+2*b, h+2*b, .02), P.rounded(w-.002, h-.002, .004), -.022, .030, frame)))
    m.join(P.box(w+b, .035, h+b, frame, .012, (0, .010, 0))).join(P.box(w*.6, .03, h*.6, pal("#4A4A46", .7), .01, (0, .038, 0)))
    if fine():
        for a in (-1, 1):
            for c in (-1, 1):
                m.join(_face(P.cyl(.005, .003, STEEL, 6)).at(a*(w/2+b*.5), -.030, c*(h/2+b*.5)))
        for k in range(4):
            m.join(P.box(.016, .006, .007, GREY if k else "lightgreen", 0, (w*.18+k*.026, -.031, -h/2-b*.5)))
    t = chain(rot("z", turn), rot("x", -tilt))
    m = m.moved(t)
    p = (t@np.array([0, .05, -.02, 1]))[:3]
    m.join(P.tube([p, p+(0, .03, -.03), (p[0]+foot, p[1]+.02, -h/2-.13)], .016, STEEL, 10, .03))
    m.join(P.cyl(.04, .02, STEEL, 14).at(p[0]+foot, p[1]+.02, -h/2-.13))
    part.join(m)
    ship.screen("screen_"+name, part, (w, h))


def bellows(r=.045, h=.05, mat="rubber"):
    """Rubber boot round the foot of a lever."""
    p = [(r*1.25, 0), (r*1.25, .006)]
    for k in range(3):
        a = r*(1.05-.2*k)
        p += [(a*.82, .006+h*k/3), (a, .006+h*(k+.5)/3)]
    return P.lathe(p+[(r*.3, h+.006), (0, h+.006)], mat, 16)


def helm(ship, x, y, z, role="pilot", style=(STEEL, "cloth", "leather"), frame=DARK, lift=0.0, load=-1):
    """Pilot's place facing +Y: seat, desk, stick, throttle, pedals and four screens, the flight one straight ahead.
    load: the side (-1 left, 1 right) on which the load screen hangs, out past the course or systems screen. (x, y) is the hip point.
    lift: height of a plinth under it all, to see over the nose. The screens sit low for the same reason."""
    ins = ship.inside
    if lift:
        ins.join(P.box(1.56, 1.6, lift, pal(OCHRE, .7), .008, (x, y+.28, z+lift/2)))
        ins.join(P.box(1.5, 1.54, .012, "grate", 0, (x, y+.28, z+lift)))
        for k in np.linspace(-.7, .7, 6):
            ins.join(_face(rivet(.010)).at(x+k, y-.52, z+lift-.04))
        ins.join(P.box(1.56, .03, .012, STEEL, .003, (x, y-.505, z+lift+.008)))
        ship.solid((x, y+.28, z+lift/2), (1.56, 1.6, lift), kind="floor")
        z += lift
    ins.join((pilot_seat(*style) if LEAN < 2 else seat(*style, arms=True)).at(x, y, z))
    ship.solid((x, y-.05, z+.3), (.56, .56, .6), kind="furniture")
    ship.seat("seat_"+role, (x, y, z+.52), (x, y+.08, z+1.24), role)
    ins.join(console(1.5, GREY, seed=5).at(x, y+.78, z-.15))      # low desk, so the screens clear it
    ship.solid((x, y+.78, z+.35), (1.5, .5, .7), kind="furniture")
    for n, dx, a in (("course", -.40, 14), ("main", 0, 0), ("systems", .40, -14), ("load", .81*load, -28*load)):
        screen(ship, n, x+dx, y+.99-abs(dx)*.12, z+.85, 24, a, .34, frame, -.12*load if n == "load" else 0)
    for s in (-1, 1):                                         # pedals on a bar under the desk
        ins.join(P.box(.11, .02, .17, "rubber", .006).turned("x", -28).at(x+s*.13, y+.64, z+.12))
        ins.join(P.rod((x+s*.13, y+.642, z+.119), (x+s*.13, y+.74, z+.02), .012, STEEL, 10))
    ins.join(P.rod((x-.22, y+.74, z+.02), (x+.22, y+.74, z+.02), .014, STEEL, 10))

    def pedestal(px, py, w, d):
        ins.join(P.box(w, d, .52, GREY, .012, (px, py, z+.28))).join(P.box(w+.05, d+.05, .03, DARK, .006, (px, py, z+.015)))
        ins.join(P.box(w+.02, d+.02, .05, DARK, .012, (px, py, z+.565)))
        for a in (-1, 1):
            ins.join(_face(bolts([(px+a*(w/2-.025), z+b, -(py-d/2)) for b in (.09, .48)], .006, .004)))
        ins.join(P.tube([(px, py+d/2-.01, z+.40), (px, py+d/2+.05, z+.34), (px, py+d/2+.05, z+.03)], .012, BLACK, 8, .04))
        ins.join(P.cyl(.02, .02, STEEL, 12).at(px, py+d/2+.05, z))
    pedestal(x+.24, y+.42, .12, .24)
    pedestal(x-.33, y+.40, .15, .34)
    ins.join(bellows(.042, .045).at(x+.24, y+.42, z+.59))
    stick = ship.part("stick", (x+.24, y+.42, z+.62), where="inside")
    stick.join(P.cyl(.012, .15, STEEL, 12)).join(P.lathe([(.018, .12), (.024, .13), (.021, .16), (.023, .20), (.020, .235), (.024, .26), (.018, .285), (0, .288)], BLACK, 16))
    stick.join(P.box(.014, .014, .034, RED, .004, (0, .024, .235))).join(P.cyl(.008, .010, RED, 10).at(.004, -.004, .284))
    ship.moves(stick, "stick", turn=12, axis="x")
    ins.join(P.box(.05, .22, .006, STEEL, 0, (x-.33, y+.40, z+.594))).join(P.box(.014, .19, .008, BLACK, 0, (x-.33, y+.40, z+.596)))
    lever = ship.part("lever_throttle", (x-.33, y+.4, z+.6), where="inside")
    lever.join(P.box(.010, .024, .17, STEEL, .003, (0, 0, .085))).join(P.cyl(.022, .11, pal(ORANGE), 16, bevel=.006).turned("y", 90).at(-.055, 0, .18))
    lever.join(P.box(.016, .012, .03, STEEL, .003, (.0, -.024, .175)))
    ship.moves(lever, "lever_throttle", turn=-50, axis="x", rest=.5)


WOODS = ("#9A7448", "#83603A", "#A9835A", "#6E4F33", "#8F7355", "#B08E62")


def plank(rng):
    """One of a dozen woods: a ship has 256 plain colours to spend, all told."""
    return pal(shade(WOODS[rng.integers(6)], .06*int(rng.integers(2))), .7)


def boards(w, d, th=.035, along="x", seed=0, wide=.15, mat=None):
    """Planks of unlike wood laid side by side on z = 0, no two from the same tree. Centred."""
    rng = np.random.default_rng(seed)
    L, D = (w, d) if along == "x" else (d, w)
    n = max(1, round(D/(wide if LEAN < 2 else wide*1.35)))
    m = Mesh()
    e = np.linspace(-D/2, D/2, n+1)
    e[1:-1] += rng.uniform(-.2, .2, n-1)*D/n
    for a, b in zip(e, e[1:]):
        t = th-rng.uniform(0, .002)
        c = mat or pal(shade(WOODS[rng.integers(6)], rng.normal(0, .05)), .62) if LEAN < 2 else mat or plank(rng)
        m.join(P.box(L, b-a-.003, t, c, .004, (0, (a+b)/2, t/2)))
        if fine() and not LEAN:
            for x in (-L/2+.05, L/2-.05):
                m.join(P.cyl(.005, .002, DARK, 6).at(x, (a+b)/2, t-.0005))
    return m if along == "x" else m.turned("z", 90)


def bedding(w, L, c, seed=0, pillow=True):
    """Mattress on z = 0 along Y, head at +Y, with a blanket that lies on it and hangs over three sides, turned back at the top."""
    rng = np.random.default_rng(seed)
    if LEAN > 1:                                              # one of dozens: folds only where the blanket hangs and turns back
        y1 = L*(.24+.03*math.sin(seed*2.1))
        m = P.box(w, L, .13, SKIN, .035, (0, 0, .065))
        W, a, b = w/2+.014, -L/2-.014, y1
        xs = [(-W, .045), (-W, .115), (-W+.045, .146), (-w*.17, .152), (w*.17, .148), (W-.045, .146), (W, .115), (W, .045)]
        ys = [(a, .045), (a, .115), (a+.05, 1), (a*.35+b*.65, 1), (b, 1)]
        v = [(x+.006*math.sin(y*11+seed)*(abs(x) > W-.01), y, min(zx, zy)+.006*math.sin(x*9+y*7+seed)*(zy == 1)) for y, zy in ys for x, zx in xs]
        q = len(xs)
        m.add(v, [(j*q+i, j*q+i+1, (j+1)*q+i+1, (j+1)*q+i) for j in range(len(ys)-1) for i in range(q-1)], pal(c, .95), smooth=True)
        m.join(P.box(2*W+.01, .15, .024, pal(PAPER, .95), .011, (0, y1-.05, .160)))
        for t in (-1, 1):
            m.join(P.box(.014, .15, .08, pal(PAPER, .95), 0, (t*(W+.002), y1-.05, .118)))
        return m.join(F.pad(min(.52, w*.70), .33, .10, pal(PAPER, .9), .048, .035, .012, 1, 2).turned("z", rng.uniform(-6, 6)).at(rng.uniform(-.03, .03), L/2-.21, .180)) if pillow else m
    m = F.pad(w, L, .13, SKIN, .045, .010, 0, 1 if LEAN else 2, 3).at(z=.065)
    ph = rng.uniform(0, 6.28, 4)
    H = lambda x, y: .006+.005*math.sin(x*9+y*4+ph[0])+.004*math.sin(y*13-x*5+ph[1])+.004*math.sin(x*21+y*17+ph[2])*(not LEAN)

    def sheet(y0, y1, lift, drop, mat, foot):
        W, r = w/2+.012, .05
        xs = [(-W+.010, drop-.13), (-W, drop-.13), (-W, -.05), (-W+.012, -.016), (-W+r, -.002)]
        mid = [(x, 0) for x in np.linspace(-W+r, W-r, 5 if LEAN else 8)[1:-1]]
        xs = xs+mid+[(-a, b) for a, b in xs[::-1]]
        ys = [(y0+.010, drop-.13), (y0, drop-.13), (y0, -.05), (y0+.012, -.016), (y0+r, -.002)] if foot else [(y0, -.012), (y0, -.003), (y0+.006, 0)]
        ys = ys+[(y, 0) for y in np.linspace(ys[-1][0], y1-.006, 6 if LEAN else 10)[1:]]+[(y1, -.003), (y1, -.012)]
        v = []
        for yy, zy in ys:
            for xx, zx in xs:
                z = min(zx, zy)
                k = max(0, 1+z/.05)
                v.append((xx, yy, .142+lift+z+k*(H(xx, yy)+.004)))
        n = len(xs)
        m.add(v, [(j*n+i, j*n+i+1, (j+1)*n+i+1, (j+1)*n+i) for j in range(len(ys)-1) for i in range(n-1)], mat, smooth=True)
    y1 = L*(.24+.03*math.sin(seed*2.1))
    sheet(-L/2-.012, y1, 0, .035+.01*(seed % 3), pal(c, .95), True)
    sheet(y1-.16, y1+.012, .012, .055, pal(PAPER, .95), False)
    if pillow:
        m.join(F.pad(min(.52, w*.70), .33, .10, pal(PAPER, .9), .048, .035, .012, 2, 3 if LEAN else 5).turned("z", rng.uniform(-6, 6)).at(rng.uniform(-.03, .03), L/2-.21, .180))
    return m


def bunk(blanket=ORANGE, tiers=2, L=1.95, frame=YELLOW):
    """Bunks along Y, standing on z = 0, open towards +X. Welded pipe on foot plates, unlike blankets, a ladder if there is an upstairs."""
    m = Mesh()
    bar = P.rod if LEAN < 2 else lambda a, b, r, mat, n: _spin([(r, 0), (r, float(np.linalg.norm(np.subtract(b, a))))], mat, 8 if r > .013 else 6).moved(P.between(a, b))
    r = .021
    top = .36+(tiers-1)*.95+.42
    n = 8 if LEAN else 10
    for x in (-.41, .41):
        for y in (-L/2-.03, L/2+.03):
            m.join(bar((x, y, 0), (x, y, top), r, frame, n)).join(P.cyl(r*1.02, .012, BLACK, 10, bevel=.003).at(x, y, top-.002))
            m.join(P.cyl(.045, .008, frame, 12)if LEAN else flange(r, frame), T(x, y, 0))
    cs = (blanket, GREEN, CREAM, BLUE)
    for i in range(tiers):
        z = .36+i*.95
        for x in (-.41, .41):
            m.join(bar((x, -L/2-.03, z), (x, L/2+.03, z), r, frame, n))
        for y in (-L/2-.03, L/2+.03):
            m.join(bar((-.41, y, z), (.41, y, z), r, frame, n)).join(bar((-.41, y, z+.36), (.41, y, z+.36), r*.8, frame, n))
        for y in np.linspace(-L/2+.1, L/2-.1, (8, 5, 3)[int(LEAN)]):
            m.join(P.box(.82, .07, .012, "darkmetal", 0, (0, y, z+r+.004)))
        m.join(bedding(.74, L-.04, cs[(i+(cs.index(blanket) if blanket in cs else 0)) % 4] if i else blanket, i+len(blanket)+tiers).at(z=z+r+.011))
        if i:                                                 # rail so nobody falls out, clear of the ladder
            m.join(P.tube([(.41, -.10, z), (.41, -.10, z+.27), (.41, L/2+.03, z+.27)], r*.8, frame, n, .06)).join(bar((.41, L*.22, z), (.41, L*.22, z+.27), r*.7, frame, n))
    if tiers > 1:                                             # ladder hooked over the top side rail
        zt = .36+(tiers-1)*.95
        for y in (-L/2+.12, -L/2+.44):
            m.join(P.tube([(.45, y, .0), (.45, y, zt+.05), (.41, y, zt+.05), (.41, y, zt)], .014, STEEL, n, .02)).join(P.cyl(.02, .02, BLACK, 10).at(.45, y, 0))
        for z in np.arange(.28, zt, .29 if LEAN < 2 else .32):
            m.join(bar((.45, -L/2+.12, z), (.45, -L/2+.44, z), .012, STEEL, n))
    return m


def curtain(x0, x1, y, h, z0, c, seed=0, rail=None, wall=0):
    """Cloth hanging from rings on a rail along X at height h, from x0 to x1, its hem at z0. rail: (x0, x1) of the bar.
    wall: how far behind (+Y) the wall is, for the brackets; 0 hangs the ends in flanges."""
    a, b = rail or (x0-.05, x1+.05)
    m = P.rod((a, y, h), (b, y, h), .011, STEEL, 10)
    n = max(2, round((x1-x0)/(.11 if LEAN < 2 else .17)))
    k = 4 if LEAN else 6
    p = [(x0+(x1-x0)*i/(n*k), math.sin(2*math.pi*i/k)) for i in range(n*k+1)]
    zs = (h-.035, h-.10, (h+z0)/2, z0+.04, z0) if not LEAN else (h-.035, h-.15, z0)
    amp = np.interp(range(len(zs)), [0, 1, len(zs)-1], [.012, .024, .036])
    v = [(x+.010*math.sin(j*1.3+seed+i*.05), y+w*q, z) for j, (z, q) in enumerate(zip(zs, amp)) for i, (x, w) in enumerate(p)]
    e = len(p)
    f = [(j*e+i, (j+1)*e+i, (j+1)*e+i+1, j*e+i+1) for j in range(len(zs)-1) for i in range(e-1)]
    mat = pal(c, .95)
    m.add(v, f, mat, smooth=True).add([(x, q+.004, z) for x, q, z in v], [t[::-1] for t in f], mat, smooth=True)
    for i in range(n):                                        # a ring at the crown of every fold
        x = p[min(i*k+k//4, e-1)][0]
        if LEAN > 1:
            m.join(_spin([(.016, -.004), (.021, -.004), (.021, .004), (.016, .004)], STEEL, 8).turned("y", 90).at(x, y, h-.008)).join(P.box(.005, .005, .02, STEEL, 0, (x, y+.004, h-.034)))
            continue
        m.join(P.lathe([(.017+.0028*math.cos(t), .0028*math.sin(t)) for t in np.linspace(0, 2*math.pi, 5)], STEEL, 9 if LEAN else 14).turned("y", 90).at(x, y, h-.008))
        m.join(P.cyl(.0025, .018, STEEL, 5).at(x, y+.004, h-.043))
    for x in (a, b):
        m.join(P.box(.02, wall+.012, .02, STEEL, .003, (x, y+wall/2, h))).join(P.box(.05, .008, .07, STEEL, .002, (x, y+wall-.004, h))) if wall else m.join(flange(.012).turned("y", 90 if x == a else -90).at(x, y, h))
    return m


def locker(w=.5, h=1.85, d=.45, mat=GREY, doors=1):
    """Locker standing on z = 0 with its back at y = 0, facing -Y: plinth, folded doors on hinges, louvres, latch."""
    m = P.box(w-.03, d-.05, .07, DARK, 0, (0, -d/2+.015, .035)).join(P.box(w, d-.02, h-.07, mat, .008, (0, -d/2+.010, .07+(h-.07)/2)))
    dw = w/doors
    for k in range(doors):
        x = (k-(doors-1)/2)*dw
        m.join(P.box(dw-.012, .020, h-.12, mat, .006, (x, -d-.0005+.012, .065+(h-.07)/2)))
        if not fine():
            continue
        y = -d-.0005+.002
        m.join(P.box(dw-.09, .004, h*.44, mat, .0015, (x, y-.002, h*.33)))                             # pressed panel
        for z in (h*.17, h*.80):
            m.join(P.cyl(.007, .07, STEEL, 10).at(x-dw/2+.010, y-.004, z))
        for z0 in ((h*.86, h*.13) if not LEAN else (h*.86,)):
            for q in range(4 if LEAN else 5):                 # louvres pressed out of the sheet
                z = z0+q*.022
                a = dw*.26
                m.add([(x-a, y-.0005, z), (x+a, y-.0005, z), (x+a, y-.011, z), (x-a, y-.011, z), (x+a, y-.0005, z+.015), (x-a, y-.0005, z+.015)],
                      [(3, 2, 4, 5), (0, 3, 5), (2, 1, 4)], mat)
                m.add([(x-a, y-.001, z-.003), (x+a, y-.001, z-.003), (x+a, y-.011, z), (x-a, y-.011, z)], [(0, 1, 2, 3)], BLACK)
        hx = x+dw/2-.055
        m.join(P.box(.05, .006, .15, STEEL, .002, (hx, y-.003, h*.53))).join(P.box(.030, .003, .10, BLACK, 0, (hx, y-.0065, h*.54)))
        m.join(P.box(.014, .020, .05, STEEL, .003, (hx, y-.014, h*.55))).join(_face(P.cyl(.009, .006, STEEL, 10)).at(hx, y-.006, h*.485))
    return m


# ---------------------------------------------------------------- small things, one function each
def toolbox(w=.42, d=.20, h=.20, c=RUST):
    """Steel toolbox standing on z = 0, long side along X: sloped lid, clasps, corner straps, carrying handle."""
    mat = pal(c, .5, .2)
    b, k = h*.62, d*.30
    sec = [(-d/2, 0), (d/2, 0), (d/2, b), (k*.6, h), (-k*.6, h), (-d/2, b)]
    turn = np.array([[0, 0, 1, 0], [1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 0, 1.0]])
    m = P.slab(sec, -w/2, w/2, mat).moved(turn)
    if not fine():
        return m
    m.join(P.box(w+.006, d+.006, .012, DARK, 0, (0, 0, b)))
    for x in (-w/2+.02, w/2-.02):
        m.join(P.slab([(y*1.02+(0.002 if y > 0 else -.002), z*1.012-(.001 if z == 0 else 0)) for y, z in sec], -.010, .010, DARK).moved(turn).at(x))
    for x in (-w*.24, w*.24):
        m.join(P.box(.03, .008, .05, STEEL, .002, (x, -d/2-.004, b-.005))).join(P.box(.02, .008, .02, STEEL, .002, (x, -d/2-.010, b-.018)))
    m.join(P.tube([(-w*.20, 0, h-.004), (-w*.17, 0, h+.045), (w*.17, 0, h+.045), (w*.20, 0, h-.004)], .008, STEEL, 8, .03)).join(P.rod((-w*.13, 0, h+.045), (w*.13, 0, h+.045), .013, BLACK, 10))
    return m


def boots(c="#4A3323"):
    """A pair of work boots, toes to -Y, standing on z = 0."""
    m = Mesh()
    lea, sole = pal(c, .7), pal("#1D1B19", .85)
    n = 12 if LEAN else 18

    def ring(z, cy, a, b, back):
        """Oval of half width a, half length b, a little squarer at the heel."""
        out = []
        for t in np.linspace(0, 2*math.pi, n, endpoint=False):
            s = math.sin(t)
            out.append((a*math.cos(t)*(1-.12*max(0, -s)), cy+(b if s < 0 else back)*s, z))
        return out
    def body(rows, mat):
        g = Mesh()
        k = len(rows)
        g.add([p for r in rows for p in r], [(i*n+j, i*n+(j+1) % n, (i+1)*n+(j+1) % n, (i+1)*n+j) for i in range(k-1) for j in range(n)], mat, smooth=True)
        g.f += [(tuple(range(n))[::-1], mat, False, None)]
        return g
    for s in (-1, 1):
        g = body([ring(0, 0, .046, .148, .122), ring(.022, 0, .050, .152, .126), ring(.030, 0, .046, .146, .120)], sole)
        g.f.append((tuple(range(2*n, 3*n)), sole, False, None))
        up = [ring(.024, 0, .045, .144, .118), ring(.05, 0, .047, .143, .116), ring(.075, .008, .044, .128, .108), ring(.10, .035, .042, .085, .080),
              ring(.13, .055, .042, .058, .060), ring(.20, .058, .045, .056, .058), ring(.255, .058, .050, .061, .063), ring(.262, .058, .046, .057, .059), ring(.20, .058, .038, .048, .050)]
        g.join(body(up, lea))
        g.f.append((tuple(len(g.v)-n+j for j in range(n)), BLACK, False, None))
        if not LEAN:
            for k in range(4):                                # laces
                z = .09+k*.032
                p = lambda x, h: (x, float(np.interp(h, (.10, .13, .20, .255), (-.050, -.003, .002, -.003)))+.007, h)
                g.join(P.rod(p(-.022, z), p(.022, z+.012), .0035, pal(CREAM, .9), 6))
        m.join(g.turned("z", s*-5).at(s*.068, .01*s, 0))
    return m


def vice():
    """Bench vice on z = 0, jaws opening to -Y, its back over the bench."""
    blue = pal(BLUE, .5, .3)
    m = P.lathe([(.075, 0), (.075, .018), (.055, .024), (.050, .05), (.055, .058), (0, .058)], blue, 20)
    m.join(P.box(.085, .16, .055, blue, .012, (0, .02, .085))).join(P.box(.13, .045, .075, blue, .010, (0, .045, .140)))                 # body and fixed jaw
    m.join(P.box(.060, .16, .040, STEEL, .004, (0, -.10, .088))).join(P.box(.13, .045, .100, blue, .010, (0, -.055, .128)))            # slide and moving jaw
    for y in (.0185, -.0285):
        m.join(P.box(.125, .008, .030, STEEL, .001, (0, y, .163)))
    m.join(P.cyl(.016, .06, STEEL, 14).turned("x", 90).at(0, -.175, .088)).join(P.cyl(.024, .025, STEEL, 16, bevel=.004).turned("x", 90).at(0, -.205, .088))
    m.join(P.rod((-.09, -.218, .070), (.09, -.218, .106), .006, STEEL, 10))
    for s in (-1, 1):
        m.join(P.cyl(.010, .016, STEEL, 10).turned("y", 90).at(s*.09-.008, -.218, .088+s*.018))
    return m.join(P.box(.06, .06, .02, blue, .005, (0, .09, .118))).join(bolts([(a*.055, b*.035, .018) for a in (-1, 1) for b in (-1, 1)], .008, .008))


def tool(kind, ln=.26, c=RED):
    """A hand tool hanging from z = 0 down a board, its back at y = 0, facing -Y."""
    m, hold = Mesh(), pal("#A9835A", .6)
    if LEAN > 1:
        flat_ = lambda o, a, b, mat: P.slab(o[::-1], a, b, mat).turned("x", 90)
        if kind == "hammer":
            return P.box(.022, .020, ln-.03, hold, 0, (0, -.016, -.01-ln/2)).join(flat_([(-.07, -.022), (-.03, -.012), (.045, -.012), (.045, -.044), (-.02, -.044), (-.045, -.034)], .003, .030, STEEL))
        if kind == "driver":
            return P.cyl(.004, ln*.55, STEEL, 6).at(0, -.018, -ln).join(P.cyl(.012, ln*.45, pal(c, .4) if c.startswith("#") else c, 7, .016).at(0, -.018, -ln*.46))
        if kind == "saw":
            return flat_([(-.05, -.07), (.05, -.07), (.030, -ln*1.4), (-.012, -ln*1.4)], .010, .012, STEEL).join(P.box(.11, .022, .03, hold, 0, (0, -.013, -.015))).join(P.box(.03, .022, .07, hold, 0, (-.04, -.013, -.05))).join(P.box(.03, .022, .07, hold, 0, (.04, -.013, -.05)))
        if kind == "pliers":
            for s in (-1, 1):
                m.join(flat_([(s*a, b) for a, b in ((.002, -.05), (.026, -.10), (.022, -ln*.85), (.010, -ln*.85), (.012, -.10))][::s], .004, .016, c))
            return m.join(flat_([(-.016, -.01), (.016, -.01), (.018, -.07), (-.018, -.07)], .003, .017, STEEL))
        return m.join(flat_([(-.014, 0), (.014, 0), (.020, -.02), (.008, -.045), (.007, -ln+.05), (.022, -ln+.028), (.017, -ln), (.008, -ln+.004), (.006, -ln+.022), (-.006, -ln+.022), (-.008, -ln+.004), (-.017, -ln), (-.022, -ln+.028), (-.007, -ln+.05), (-.008, -.045), (-.020, -.02)], .006, .014, STEEL))
    if kind == "hammer":
        m.join(P.rod((0, -.018, -.02), (0, -.018, -ln), .012, hold, 10))
        m.join(P.box(.055, .026, .028, STEEL, .005, (.010, -.018, -.03))).join(P.cyl(.016, .022, STEEL, 12).turned("y", 90).at(.036, -.018, -.03))
        m.join(P.slab([(-.075, -.010), (-.018, -.013), (-.018, .013), (-.070, -.002)], -.012, .012, STEEL).turned("x", 90).at(0, -.018, -.03))
    elif kind == "driver":
        m.join(P.cyl(.004, ln*.55, STEEL, 8).at(0, -.018, -ln))
        m.join(P.lathe([(.007, -ln*.46), (.015, -ln*.43), (.016, -ln*.30), (.013, -ln*.10), (.015, -ln*.04), (.010, 0), (0, 0)], pal(c, .4) if c.startswith("#") else c, 12).at(0, -.018, 0))
    elif kind == "saw":
        m.join(P.slab([(-.05, -.09), (.05, -.09), (.030, -ln*1.4), (-.012, -ln*1.4)][::-1], .010, .012, STEEL).turned("x", 90))
        m.join(_face(P.ring(P.rounded(.11, .10, .03), P.rounded(.06, .05, .02), .002, .024, hold)).at(0, 0, -.05))
    elif kind == "pliers":
        for s in (-1, 1):
            m.join(P.tube([(s*.004, -.014, -.06), (s*.022, -.014, -.10), (s*.016, -.014, -ln*.85)], .0065, c, 8, .03))
        m.join(P.box(.03, .014, .05, STEEL, .004, (0, -.014, -.035))).join(_face(P.cyl(.010, .018, STEEL, 12)).at(0, -.004, -.058))
    else:                                                     # spanner: ring at the top, open jaw below
        m.join(P.box(.016, .007, ln-.05, STEEL, .002, (0, -.012, -ln/2)))
        m.join(_face(P.ring([(.019*math.cos(t), .019*math.sin(t)) for t in np.linspace(0, 6.283, 13)[:-1]], [(.011*math.cos(t), .011*math.sin(t)) for t in np.linspace(0, 6.283, 13)[:-1]], .007, .017, STEEL)).at(0, 0, -.018))
        for s in (-1, 1):
            m.join(P.box(.011, .008, .036, STEEL, .002).turned("y", s*14).at(s*.014, -.012, -ln+.010))
    return m


def toolwall(w=1.4, h=.7, seed=4, mat=GREEN):
    """Board of tools on pegs, back at y = 0, facing -Y, standing on z = 0."""
    rng = np.random.default_rng(seed)
    m = P.box(w, .018, h, pal(mat, .8), .003, (0, -.009, h/2))
    for z in (.012, h-.012):
        m.join(P.box(w+.02, .030, .024, DARK, .003, (0, -.015, z)))
    for x in (-w/2, w/2):
        m.join(P.box(.024, .030, h, DARK, .003, (x, -.015, h/2)))
    if not fine():
        return m
    x, k = -w/2+.09, 0
    kinds = ("spanner", "spanner", "spanner", "hammer", "driver", "driver", "driver", "pliers", "saw", "hammer")
    while x < w/2-.07-.06*(LEAN > 1):
        kind = kinds[(k+seed) % 10]
        ln = {"spanner": .30-.05*(k % 3), "hammer": .30, "driver": .20+.03*(k % 3), "pliers": .20, "saw": .30}[kind]
        c = (RED, YELLOW, pal(BLUE), BLACK)[rng.integers(4)]
        wide = {"spanner": .055, "hammer": .13, "driver": .05, "pliers": .075, "saw": .14}[kind]
        x += wide/2
        m.join(tool(kind, ln, c).at(x, -.018, h-.10)).join(P.rod((x, -.016, h-.108), (x, -.050, h-.100), .0035, STEEL, 6) if LEAN < 2 else P.box(.007, .034, .007, STEEL, 0, (x, -.034, h-.104)))
        x += wide/2+.02+.07*(LEAN > 1)
        k += 1
    return m


def jerrycan(c=GREEN, s=1.0):
    mat = pal(c, .55, .1)
    m = P.box(.34*s, .15*s, .40*s, mat, .03*s, (0, 0, .20*s))
    if fine():
        for t in (-1, 1):
            m.join(P.box(.035*s, .154*s, .30*s, mat, .010, (0, 0, .19*s)).turned("y", t*38)) if not LEAN else None
            m.join(P.tube([(-.10*s, t*.035*s, .395*s), (-.09*s, t*.035*s, .44*s), (.05*s, t*.035*s, .44*s), (.06*s, t*.035*s, .395*s)], .009*s, mat, 8, .02))
        m.join(P.cyl(.028*s, .035*s, STEEL, 12).turned("y", 25).at(.12*s, 0, .395*s))
    return m


def coil(r=.14, c=BLACK, n=4):
    """Hose or cable coiled flat and tied, on z = 0."""
    m = Mesh()
    for k in range(n):
        q, z = r-(k % 2)*.012, .012+k*.019
        m.join(P.lathe([(q+.011*math.cos(t), z+.011*math.sin(t)) for t in np.linspace(-math.pi, math.pi, 6 if LEAN else 8)], c, 18 if LEAN else 24))
    for a in (20, 140, 260):
        m.join(P.box(.040, .016, n*.019+.012, pal(CREAM, .9), .004, (r-.006, 0, n*.0095+.004)).turned("z", a))
    return m


def bin_(w=.28, d=.30, h=.14, c=ORANGE, seed=0):
    """Open parts bin with a lip at the front and odd bits in it."""
    rng = np.random.default_rng(seed)
    mat, t = pal(c, .6), .010
    m = P.box(w, d, t, mat, 0, (0, 0, t/2)).join(P.box(w, t, h, mat, 0, (0, d/2-t/2, h/2))).join(P.box(w, t, h*.55, mat, 0, (0, -d/2+t/2, h*.275)))
    for s in (-1, 1):
        x = s*(w/2-t/2)
        side = [(-d/2+t, 0), (d/2-t, 0), (d/2-t, h), (-d*.18, h), (-d/2+t, h*.55)]
        m.join(P.slab(side, -t/2, t/2, mat).moved(np.array([[0, 0, 1, x], [1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 0, 1.0]])))
    for k in range(3 if LEAN else 7):
        a = (rng.uniform(-w*.32, w*.32), rng.uniform(-d*.28, d*.30), t+.018+.006*(k % 3))
        g = (P.cyl(.026, .022, STEEL, 6), P.cyl(.016, .07, COPPER, 8), P.box(.05, .03, .03, pal(RUST, .6, .4)), P.cyl(.012, .09, DARK, 8))[k % 4]
        m.join(g.turned("x", rng.uniform(65, 90)).turned("z", rng.uniform(0, 180)).at(*a))
    return m


def tin(r=.06, h=.14, c=CREAM):
    """Paint tin with a rolled rim, a lid and a wire handle."""
    m = P.lathe([(r*.98, 0), (r*1.03, .004), (r, .010), (r, h-.012), (r*1.05, h-.006), (r*1.03, h), (r*.90, h), (r*.86, h-.006), (0, h-.006)], [STEEL]*2+[pal(c, .5)]+[STEEL]*5, 16, True)
    if fine() and not LEAN:
        m.join(P.tube([(-r*1.02, 0, h*.8), (-r*1.15, -r*.4, h*.55), (0, -r*1.25, h*.38), (r*1.15, -r*.4, h*.55), (r*1.02, 0, h*.8)], .0025, STEEL, 5))
    return m


def motor(r=.09, L=.26):
    """Electric motor on its foot, shaft along +X, standing on z = 0."""
    n = (8, 4, 3)[int(LEAN)]
    p = [(0, 0), (r*.8, 0), (r*.92, L*.10)]+[q for i in range(n) for q in ((r, L*(.14+.72*i/n)), (r, L*(.14+.72*(i+.5)/n)), (r*.88, L*(.14+.72*(i+.5)/n)), (r*.88, L*(.14+.72*(i+1)/n)))]+[(r*.92, L*.90), (r*.7, L), (0, L)]
    m = P.lathe(p[::1], pal(TEAL, .5, .3), 20).turned("y", 90).at(-L/2, 0, r+.02)
    m.join(P.cyl(r*.18, .06, STEEL, 10).turned("y", 90).at(L/2, 0, r+.02)).join(P.box(L*.6, r*1.5, .03, DARK, .004, (0, 0, .015))).join(P.box(L*.3, r*.7, .05, DARK, .008, (0, 0, 2*r+.03)))
    return m


def thing(k, w, d, h, rng):
    """Whatever fits a shelf space w x d x h, standing on z = 0."""
    c = (ORANGE, GREEN, CREAM, GREYP, BLUE, RUST, OCHRE, TEAL)[rng.integers(8)]
    k = k % 9
    if LEAN > 1:                                              # the same shelf from further off
        if k in (0, 5):
            a, b = min(w, .42), min(h*.7, .20)
            m = P.box(a, d*.8, b, pal(c, .6), .006, (0, 0, b/2)).join(P.box(a-.03, d*.8-.03, .004, DARK, 0, (0, 0, b+.001)))
            for e in (-.25, .2):
                m.join(P.box(.05, .09, .05, (COPPER, STEEL, pal(RUST))[rng.integers(3)], 0).turned("z", rng.uniform(0, 90)).at(a*e, rng.uniform(-.05, .05), b+.012))
            return m, a
        if k in (2, 3, 4) and h > .16:
            r = min(.065, w*.3, d*.3)
            m = Mesh()
            for e, g in ((-1.12, c), (1.12, (CREAM, OCHRE, BLUE)[rng.integers(3)])) if w > r*4.6 else ((0, c),):
                b = min(.15, h*.7)*rng.uniform(.8, 1)
                m.join(_disc(r, b, pal(g, .5), 10).join(_disc(r*.86, b+.004, STEEL, 7)).at(r*e))
            return m, r*(4.5 if w > r*4.6 else 2.3)
        if k == 1 and w > .34 and h > .2:
            a, b = .32, min(.18, h-.06)
            return P.box(a, .18, b*.7, pal(c, .5), .006, (0, 0, b*.35)).join(P.box(a+.006, .19, b*.28, pal(c, .5), 0, (0, 0, b*.85))).join(P.box(.15, .014, .012, STEEL, 0, (0, 0, b+.035))).join(P.box(.012, .014, .05, STEEL, 0, (-.07, 0, b+.012))).join(P.box(.012, .014, .05, STEEL, 0, (.07, 0, b+.012))), .34
        if k == 6:
            m = Mesh()
            m.join(P.box(min(w, .40), d*.75, .14, pal(c, .95), .04, (0, 0, .07)))
            return m, min(w, .40)+.01
        k = 8
    if k == 0:
        return bin_(min(w, .32), d*.8, min(h*.7, .16), c, int(rng.integers(99))), min(w, .32)
    if k == 1 and w > .34 and h > .2:
        return toolbox(.32, min(.20, d*.6), min(.18, h-.06), c), .34
    if k == 2 and h > .16:
        r = min(.065, w*.3, d*.3)
        m = tin(r, min(.15, h*.7), c)
        if w > r*4.6:
            m = m.at(-r*1.12).join(tin(r*.9, min(.13, h*.6), (CREAM, OCHRE, BLUE)[rng.integers(3)]).at(r*1.12))
            return m, r*4.5
        return m, r*2.3
    if k == 3:
        r = min(.13, w*.45, d*.45)
        return coil(r, (BLACK, pal(ORANGE), DARK)[rng.integers(3)], int(min(4, h//.03))), 2*r+.03
    if k == 4 and w > .28 and h > .24:
        return motor(min(.075, h*.3), .22), .30
    if k == 5 and h > .30 and w > .26:
        return jerrycan(c, min(.75, (h-.02)/.46)).turned("z", 90) if w < .3 else jerrycan(c, min(.75, (h-.02)/.46)), .28
    if k == 6:                                                # folded blankets
        m, n = Mesh(), int(min(4, h//.055))
        for i in range(max(1, n)):
            m.join(F.pad(min(w, .34), d*.7, .05, pal((c, KHAKI, CREAM, BLUE)[i % 4], .95), .022, 0, 0, 1, 2).at(z=.025+i*.049))
        return m, min(w, .34)+.01
    if k == 7:                                                # cable drum
        r = min(.13, h*.45, d*.4)
        a = min(.18, w*.8)
        m = P.lathe([(0, 0), (r, 0), (r, .012), (r*.72, .012), (r*.72, a-.012), (r, a-.012), (r, a), (0, a)], [pal("#A9835A", .7)]*2+[STEEL]+[pal(c, .6)]+[STEEL]+[pal("#A9835A", .7)]*2, 20)
        return m.turned("y", 90).at(-a/2, 0, r), a+.02
    a, b = min(w, .34 if LEAN < 2 else .50), min(h*.75, .24 if LEAN < 2 else .32)                       # carton, taped
    m = P.box(a, d*.75, b, pal("#A58A63", .85), .004, (0, 0, b/2)).join(P.box(a+.002, .05, b+.003, pal(PAPER, .5), 0, (0, 0, b/2)))
    return m, a+.01


def shelf(w=1.4, h=1.8, d=.4, seed=2, n=4):
    """Racking full of parts that nobody has sorted: slotted uprights, folded shelves, cross ties. Back at y = 0, facing -Y."""
    rng = np.random.default_rng(seed)
    m = Mesh()
    for x in (-w/2, w/2):
        s = -1 if x > 0 else 1
        for y in (-d, 0):
            t = 1 if y else -1                                # folded angle, open towards the shelf
            m.join(P.box(.004, .036, h, YELLOW, 0, (x, y+t*.018, h/2))).join(P.box(.036, .004, h, YELLOW, 0, (x+s*.018, y+t*.002, h/2)))
            if fine():
                m.join(P.box(.05, .05, .008, STEEL, 0, (x+s*.02, y+t*.02, .004)))
                for z in np.arange(.06, h-.03, (.055, .10, .35)[int(LEAN)]) if y else ():
                    if LEAN < 2:
                        m.join(P.box(.008, .001, .022, BLACK, 0, (x+s*.020, y-.0005, z)))
                    else:
                        a, b = x+s*.020-.005, x+s*.020+.005
                        m.add([(a, y-.003, z), (b, y-.003, z), (b, y-.003, z+.03), (a, y-.003, z+.03)], [(0, 1, 2, 3)], BLACK)
        if fine():
            m.join(P.rod((x+s*.006, -.02, .15), (x+s*.006, -d+.02, h*.55), .006, STEEL, 6)).join(P.rod((x+s*.006, -d+.02, h*.55), (x+s*.006, -.02, h-.1), .006, STEEL, 6))
    if fine():
        for a, b in ((-1, 1), (1, -1)):
            m.join(P.rod((a*(w/2-.02), -.008+.008*(a > 0), .12), (b*(w/2-.02), -.008+.008*(a > 0), h-.12), .005, STEEL, 6))
    grey = pal("#7D7C76", .5, .4)
    for k in range(n):
        z = .10+k*(h-.16)/n
        m.join(P.box(w-.01, d-.01, .004, grey, 0, (0, -d/2, z-.002))).join(P.box(w-.01, .004, .03, grey, 0, (0, -d+.007, z-.015))).join(P.box(w-.01, .004, .03, grey, 0, (0, -.007, z-.015)))
        room = (h-.16)/n-.05
        x = -w/2+.05
        while fine() and x < w/2-.14:
            free = w/2-.045-x
            if rng.random() < .12:
                x += .15
            g, a = thing(int(rng.integers(9)), min(free, rng.uniform(.24, .42) if LEAN < 2 else rng.uniform(.36, .62)), d-.08, room, rng)
            if a > free:
                break
            m.join(g.turned("z", rng.uniform(-5, 5)).at(x+a/2, -d/2, z))
            x += a+(rng.uniform(.015, .06) if LEAN < 2 else rng.uniform(.08, .30))
    return m


def drawer(w, h, mat, pull=DARK):
    if LEAN < 2:
        return F.drawer(w, h, mat, pull)
    return P.box(w-.008, .018, h-.008, mat, 0, (0, -.009, 0)).join(P.box(min(.14, w*.4), .018, .014, pull, 0, (0, -.026, h*.12)))


def seat(frame=STEEL, cushion="canvas", trim="leather", arms=False):
    """Crew seat facing +Y, feet on z = 0, hip point near (0, 0, .52): like the kit's, with a third of the parts."""
    m = P.box(.36, .46, .10, cushion, .035, (0, .03, .47)).join(P.box(.50, .50, .035, frame, 0, (0, .02, .405)))
    b = chain(T(0, -.235, .54), rot("x", 10))
    m.join(P.box(.50, .03, .80, frame, .012, (0, -.075, .38)), b).join(P.box(.34, .10, .36, cushion, .035, (0, 0, .19)), b).join(P.box(.34, .10, .33, cushion, .035, (0, -.004, .545)), b).join(P.box(.30, .10, .19, trim, .035, (0, .005, .87)), b)
    for s in (-1, 1):
        m.join(P.box(.10, .47, .13, trim, .035).turned("y", s*-12).at(s*.215, .03, .485)).join(P.box(.09, .12, .70, trim, .035).turned("z", s*18).at(s*.205, .01, .37), b)
        m.join(P.box(.045, .016, .58, "canvas", 0, (s*.085, .050, .40)), b).join(P.box(.055, .010, .035, STEEL, 0, (s*.085, .060, .46)), b).join(P.rod((s*.075, -.055, .70), (s*.075, -.03, .87), .009, STEEL, 6), b)
        m.join(P.box(.05, .56, .024, "darkmetal", 0, (s*.17, 0, .012))).join(P.rod((s*.17, -.19, .405), (s*.17, -.33, .60), .016, frame, 8))
        if arms:
            m.join(P.tube([(s*.25, -.16, .41), (s*.315, -.16, .46), (s*.315, -.14, .655)], .013, frame, 10, .04)).join(P.box(.065, .33, .045, trim, .018, (s*.315, 0, .675)))
        m.join(P.rod((s*.17, .17, .02), (s*.17, -.15, .39), .015, "darkmetal", 8)).join(P.rod((s*.145, -.17, .02), (s*.145, .15, .39), .015, "darkmetal", 8))
    return m


def pilot_seat(frame=STEEL, cushion="canvas", trim="leather", arms=True):
    """The kit's seat with its joints: recliner plates, slats behind the pads, plates under the arms, a stalk for the slide bar."""
    pad = F.pad
    if detail():
        m = P.box(.5, .5, .12, cushion, 0, (0, .02, .46)).join(P.box(.48, .12, .72, cushion).turned("x", 10).at(0, -.27, .86))
        return m.join(P.box(.34, .11, .2, trim).turned("x", 8).at(0, -.36, 1.36)).join(P.box(.3, .4, .4, "darkmetal", 0, (0, 0, .2)))
    m = pad(.36, .47, .10, cushion, .035, .012, .015, 3, 5).at(0, .03, .47)                          # seat, bolsters and shell
    for s in (-1, 1):
        m.join(pad(.10, .47, .13, trim, .04).turned("y", s*-12).at(s*.215, .03, .485))
    m.join(P.box(.50, .50, .035, frame, .012, (0, .02, .405)))
    b = chain(T(0, -.235, .54), rot("x", 10))                                                  # the back leans on this line
    m.join(P.box(.50, .03, .80, frame, .012, (0, -.075, .38)), b)
    m.join(pad(.34, .10, .36, cushion, .04).at(0, 0, .19), b).join(pad(.34, .10, .33, cushion, .04).at(0, -.004, .545), b)
    for s in (-1, 1):
        m.join(pad(.10, .13, .70, trim, .045).turned("z", s*18).at(s*.205, .01, .37), b)
    m.join(pad(.30, .10, .19, trim, .042, k=4).at(0, .005, .87), b)
    m.join(P.box(.28, .034, .66, DARK, 0, (0, -.050, .38)), b)
    for x in (-.075, .075):
        m.join(P.rod((x, -.055, .70), (x, -.03, .87), .009, STEEL, 10), b)
    for s in (-1, 1):                                                                          # harness: straps lie on the cushions
        m.join(P.box(.045, .016, .58, "canvas", 0, (s*.085, .050, .40)), b)
        m.join(P.box(.055, .010, .035, STEEL, .003, (s*.085, .060, .46)), b)
        m.join(P.box(.045, .22, .010, "canvas", 0).turned("z", s*32).at(s*.105, .02, .5265))
        if arms:
            m.join(P.tube([(s*.265, -.16, .41), (s*.315, -.16, .46), (s*.315, -.14, .655)], .013, frame, 10, .04))
            m.join(pad(.065, .33, .045, trim, .02).at(s*.315, .0, .675)).join(P.box(.040, .26, .026, frame, .004, (s*.315, .0, .660)))
        m.join(P.box(.014, .17, .21, STEEL, .004, (s*.247, -.245, .475))).join(P.cyl(.026, .012, DARK, 14).turned("y", s*90).at(s*.252, -.235, .50))
        m.join(P.rod((s*.10, .22, .392), (s*.10, .283, .368), .008, STEEL, 8))
        m.join(P.box(.05, .56, .022, "darkmetal", .004, (s*.17, 0, .011)))                      # floor rail, carriage and legs
        m.join(P.box(.036, .44, .02, STEEL, .003, (s*.17, 0, .031)))
        m.join(P.rod((s*.17, .17, .05), (s*.17, -.15, .39), .015, "darkmetal", 10)).join(P.rod((s*.145, -.17, .05), (s*.145, .15, .39), .015, "darkmetal", 10))
        m.join(P.cyl(.026, .06, STEEL, 14).turned("y", 90).at(s*.157-.03, 0, .22))
        for y in (-.25, .25):
            m.join(P.cyl(.009, .006, STEEL, 6).at(s*.17, y, .022))
    m.join(P.cyl(.034, .018, STEEL, 20, bevel=.004).at(0, .085, .53)).join(P.cyl(.020, .006, P.RED, 16).at(0, .085, .548))
    return m.join(P.tube([(.10, .28, .37), (.10, .33, .35), (-.10, .33, .35), (-.10, .28, .37)], .008, STEEL, 8, .03))   # slide bar


def bench(w=1.8, seed=4, top="wood", wall=True):
    """Workbench with a vice, a lamp, a toolbox, drawers and a wall of tools. wall=False leaves the tools off, under a window.
    Back at y = 0, facing -Y."""
    m = boards(w, .66, .055, "x", seed, .16, "bare" if top == "bare" else None).at(0, -.33, .875)
    for x in (-w/2+.05, w/2-.05):
        for y in (-.60, -.06):
            m.join(P.box(.05, .05, .87, YELLOW, .004, (x, y, .435))).join(P.box(.09, .09, .010, YELLOW, .002, (x, y, .005)))
        m.join(P.box(.04, .50, .04, YELLOW, 0, (x, -.33, .24))).join(P.box(.04, .50, .05, YELLOW, 0, (x, -.33, .845)))
    for y in (-.60, -.06):
        m.join(P.box(w-.14, .04, .05, YELLOW, 0, (0, y, .845)))
    m.join(P.box(w-.12, .52, .02, "grate", 0, (0, -.33, .265)))
    if wall:
        m.join(toolwall(w, .70, seed).at(0, 0, 1.05))
        for x in (-w/2+.05, w/2-.05):
            m.join(P.box(.05, .012, 1.0, DARK, .002, (x, -.006, .90)))
    if fine():
        n = 3
        dw = min(.46, w*.28)
        x = w/2-.10-dw/2
        m.join(P.box(dw, .50, .30, pal(GREYP, .5, .2), .004, (x, -.33, .67)))
        for k in range(n):
            m.join(drawer(dw, .10, pal((ORANGE, CREAM, GREEN)[(k+seed) % 3], .6), STEEL).at(x, -.58, .57+k*.10))
        m.join(vice().at(-w*.32, -.50, .930)).join(toolbox(.42, .20, .20, (RUST, BLUE, OCHRE)[seed % 3]).turned("z", 4).at(-w*.22, -.30, .275))
        m.join(coil(.13, pal(ORANGE)).at(w*.02, -.32, .275)).join(motor(.075, .22).turned("z", 24).at(w*.06, -.30, .930)) if w > 1.6 and LEAN < 2 else None
        m.join(bin_(.20, .16, .09, (BLUE, OCHRE)[seed % 2], seed).at(w*.30, -.16, .930)).join(tin(.05, .11, CREAM).at(w*.30+.18, -.15, .930))
        a = [(-w*.10, -.05, .93), (-w*.10, -.05, 1.24), (-w*.08, -.26, 1.38)]                                                                # lamp on two arms
        m.join(P.cyl(.05, .02, DARK, 16).at(*a[0])).join(P.rod(a[0], a[1], .008, STEEL, 8)).join(P.rod(a[1], a[2], .008, STEEL, 8)).join(P.cyl(.014, .03, DARK, 10).turned("y", 90).at(a[1][0]-.015, a[1][1], a[1][2]))
        m.join(P.lathe([(.075, -.09), (.05, -.02), (.02, 0), (.018, .03), (0, .03)], pal(ORANGE, .5), 18).at(*a[2])).join(P.lathe([(0, -.075), (.066, -.075)], "lightwarm", 18).flipped().at(*a[2]))
    return m


def reactor(r=.55, h=1.5):
    """Upright pressure vessel standing on z = 0, its window and instruments facing -Y: bolted head, rod drives,
    copper coolant loop with a valve, legs of pipe down through the deck."""
    shell, patch_ = pal(CREAM, .5), pal(OCHRE, .55, .1)
    m = P.lathe([(r*1.16, 0), (r*1.16, .035), (r*1.06, .045), (r*.86, .07), (r*.86, .13)], DARK, 28)
    n = 26 if LEAN > 1 else 32
    m.join(P.lathe([(r*.86, .13), (r*.97, .19), (r, .27), (r, h*.70)], shell, n))
    m.join(P.lathe([(r, h*.70), (r*1.12, h*.70), (r*1.12, h*.725), (r*1.115, h*.73), (r*1.12, h*.735), (r*1.12, h*.76), (r*.96, h*.76)], STEEL, n))
    m.join(P.lathe([(r*.96, h*.76), (r*.93, h*.82), (r*.80, h*.89), (r*.55, h*.94), (r*.26, h*.965), (0, h*.97)], shell, n))
    for s in (-1, 1):                                         # coolant legs: out of the shell, down through the deck
        c, x = (COPPER if s > 0 else STEEL), r*1.36
        m.join(P.tube([(s*r*.9, 0, h*.60), (s*x, 0, h*.60), (s*x, 0, 0)], r*.10, c, 12, r*.22))
        m.join(collar(r*.10, STEEL).at(s*x, 0, 0)).join(collar(r*.10, STEEL).turned("y", 90*s).at(s*(r-.004), 0, h*.60))
    if not fine():
        return m
    m.join(bolts(parts.round_about(r*1.06, 12 if LEAN else 18, h*.76), .016*max(1, r/.6), .016))
    m.join(bolts(parts.round_about(r*1.11, 8, .035, 22), .016, .012))
    for z in (h*.40,):                                        # weld rings and a patch riveted over a crack
        m.join(P.lathe([(r-.002, z-.012), (r+.005, z), (r-.002, z+.012)], BEAD, 32))
    g = P.lathe([(r+.006, h*.47), (r+.006, h*.63)], patch_, 32, arc=52).turned("z", 122)
    m.join(g)
    for a in np.linspace(126, 170, 5):
        for z in (h*.485, h*.615):
            c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
            m.join(rivet().moved(P.between(((r+.006)*c, (r+.006)*s, z), ((r+1)*c, (r+1)*s, z))))
    for k, z in enumerate((h*.27, h*.345, h*.50)):            # copper loop clamped off the shell
        q, t = r+.045, .021*max(1, r/.55)
        m.join(P.lathe([(q+t*math.cos(a), z+t*math.sin(a)) for a in np.linspace(-math.pi, math.pi, 9)], COPPER, 32))
        for a in (35, 145, 215, 325) if k != 2 else (35, 325):
            m.join(P.box(.07, .035, .06, STEEL, .004, (r+.025, 0, z)).turned("z", a))
    m.join(P.rod(((r+.045)*.5, -(r+.045)*.866, h*.27), ((r+.045)*.5, -(r+.045)*.866, h*.50), .017*max(1, r/.55), COPPER, 12))
    a = (r+.045)*.5, -(r+.045)*.866
    m.join(valve(.07, RED, .06).moved(P.between((a[0], a[1], h*.42), (a[0]*2, a[1]*2, h*.42)))).join(P.lathe([(.0, -.045), (.028, -.03), (.034, 0), (.028, .03), (0, .045)], STEEL, 14).at(a[0], a[1], h*.42))
    # window: thick glass, crossed bars, a ring of bolts
    z, q = h*.56, r*.26
    w = P.lathe([(q*1.55, -r*.16), (q*1.55, .020), (q*1.45, .030), (q*1.10, .030), (q, .010)], STEEL, 28)
    w.join(P.lathe([(q, .010), (0, .016)], "lightamber", 28)).join(bolts(parts.round_about(q*1.30, 8, .030), .011, .010))
    for t in (0, 90):
        w.join(P.box(q*2.1, .014, .012, DARK, 0, (0, 0, .030)).turned("z", t+45))
    m.join(_face(w).at(0, -r-.012, z))
    # instruments on a bracket to port, wired to the head
    b = np.array([-r*.78, -r*.80, h*.60])
    pw, ph = max(.24, r*.42), max(.22, r*.38)
    box = P.box(pw, .07, ph, pal(ORANGE), .010).join(_face(gauge(pw*.17, 40)).at(-pw*.24, -.035, ph*.20)).join(_face(gauge(pw*.17, -30)).at(pw*.24, -.035, ph*.20))
    for k in range(3):
        box.join(_face(_lamp(("lightgreen", "lightamber", RED)[k])).at(-pw*.28+k*pw*.28, -.035, -ph*.24))
    m.join(box.turned("z", -38).at(*b)).join(P.box(.05, r*.30, .05, STEEL, .004).turned("z", -44).at(b[0]*.88, b[1]*.88, b[2]))
    # rod drives in the head, a cable to each
    for k in range(5):
        c, s, q = (math.cos(k*1.257), math.sin(k*1.257), r*.44) if k else (0, 0, 0)
        if k == 4 and LEAN:
            continue
        z0 = h*.945 if k else h*.965
        m.join(P.cyl(r*.10, h*.06, STEEL, 14, bevel=.004).at(q*c, q*s, z0-h*.03)).join(P.cyl(r*.065, h*.09, pal(GREYP, .5, .4), 14, bevel=.004).at(q*c, q*s, z0+h*.02))
        m.join(P.tube([(q*c, q*s, z0+h*.105), (q*c, q*s, z0+h*.14), (r*.72*c or r*.3, r*.72*s or r*.62, h*.90), (r*1.03*c or r*.45, r*1.03*s or r*.93, h*.77)], .010, BLACK, 8, .08))
    return m


KINDS = ("pump", "cooler", "coil", "tanks", "air", "power", "drive")


def _works(kind, W, D, H, seed):
    """The working part of a machine, in a bay W x D x H: x and y centred, standing on z = 0, seen from -Y."""
    rng = np.random.default_rng(seed)
    m = Mesh()
    n = 10 if LEAN else 14
    if kind == "pump":                                        # motor, coupling, volute, pipes up and down
        r = min(D*.42, H*.26)
        L = W*.46
        mo = motor(r, L)
        m.join(mo.at(-W*.24, 0, .02)).join(P.box(W*.94, D*.8, .03, DARK, .004, (0, 0, .015)))
        x = W*.22
        m.join(P.lathe([(0, 0), (r*.7, 0), (r*1.15, r*.25), (r*1.15, r*.75), (r*.7, r), (0, r)], pal(RUST, .5, .3), 24).turned("y", 90).at(x-r*.5, 0, r+.04))
        m.join(P.lathe([(r*1.3, r*.42), (r*1.3, r*.58)], STEEL, 24, True, True).turned("y", 90).at(x-r*.5, 0, r+.04))
        m.join(P.rod((W*.0, 0, r+.04), (x, 0, r+.04), r*.2, STEEL, 12))
        m.join(P.tube([(x, 0, 1.9*r), (x, 0, H)], r*.32, COPPER, n)).join(collar(r*.32).turned("x", 180).at(x, 0, H)).join(collar(r*.32).at(x, 0, 2.05*r+.03))
        m.join(P.tube([(x+r*.4, 0, r+.04), (W*.46, 0, r+.04), (W*.46, 0, H)], r*.24, STEEL, n, r*.5)).join(collar(r*.24).turned("x", 180).at(W*.46, 0, H))
        m.join(P.tube([(-W*.24, 0, 2*r+.08), (-W*.24, 0, H*.85), (-W*.30, 0, H)], .012, BLACK, 8, .05))
    elif kind == "cooler":                                    # finned tubes between two header tanks
        q = min(D*.26, .07)
        for s in (-1, 1):
            m.join(P.cyl(q, H*.965, pal(TEAL, .5, .2), 16, bevel=.01).at(s*(W/2-q-.01), 0, -.002))
            m.join(P.tube([(s*(W/2-q-.01), 0, H*.94), (s*(W/2-q-.01), 0, H)], q*.5, COPPER, n))
        rows = max(3, int(H/(.11 if LEAN < 2 else .20)))
        for k in range(rows):
            m.join(P.rod((-W/2+q, 0, H*(k+.7)/(rows+.4)), (W/2-q, 0, H*(k+.7)/(rows+.4)), .013, COPPER, 8))
        for x in np.arange(-W/2+2*q+.05, W/2-2*q-.04, (.030, .05, .13)[int(LEAN)]):
            m.join(P.box(.0035 if LEAN < 2 else .012, D*.62, H*.84, pal("#A9A7A0", .35, .8), 0, (x, 0, H*.5)))
    elif kind == "coil":                                      # field coils on ribbed insulators
        k = max(2, int(W/(.30 if LEAN < 2 else .55)))
        q = min(W/k*.36, D*.44)
        for i in range(k):
            x = -W/2+W*(i+.5)/k
            ins_ = [(q*.75, 0), (q*.75, .02)]+[e for j in range(3 if LEAN < 2 else 2) for e in ((q*.45, .03+j*.035), (q*.75, .045+j*.035))]+[(q*.45, .14)]
            m.join(P.lathe(ins_, pal("#C9B894", .3), 16).at(x, 0, 0))
            z0, z1 = .14, H-.07
            t = (9, 5, 4)[int(LEAN)]
            wind = [(q*.40, z0-.014), (q*.5, z0)]+[(q*(1 if j % 2 else .88), z0+.01+(z1-z0-.02)*j/(2*t)) for j in range(2*t+1)]+[(q*.5, z1), (q*.25, z1+.004)]
            m.join(P.lathe(wind, COPPER, 18).at(x, 0, 0)).join(P.cyl(q*.3, .07, STEEL, 10).at(x, 0, z1))
        m.join(P.box(W*.92, D*.24, .016, COPPER, .003, (0, 0, H-.03)))
        for i in range(k):
            m.join(P.cyl(.014, .012, STEEL, 6).at(-W/2+W*(i+.5)/k, 0, H-.022))
    elif kind == "tanks":                                     # a manifold: headers, risers, a valve and a dial on each
        k = max(2, int(W/(.24 if LEAN < 2 else .50)))
        for z, q in ((H*.10, .034), (H*.90, .034)):
            m.join(P.rod((-W/2, 0, z), (W/2, 0, z), q, STEEL, n))
        for i in range(k):
            x = -W/2+W*(i+.5)/k
            c = (COPPER, pal(ORANGE), pal(GREEN), STEEL)[(i+seed) % 4]
            m.join(P.rod((x, 0, H*.10), (x, 0, H*.90), .022, c, n)).join(P.lathe([(.022, -.06), (.04, -.055), (.04, -.04), (.048, 0), (.04, .04), (.04, .055), (.022, .06)], STEEL, 14).at(x, 0, H*.42))
            m.join(_face(valve(.062, RED if i % 2 else pal(BLUE), .09)).at(x, 0, H*.42))
            m.join(P.rod((x, 0, H*.68), (x, -.062, H*.68), .010, STEEL, 8)).join(_face(gauge(.032, rng.uniform(-90, 90))).at(x, -.05, H*.68))
    elif kind == "air":                                       # scrubber canisters held by over-centre clamps
        k = max(2, int(W/(.27 if LEAN < 2 else .45)))
        q = min(W/k*.40, D*.46)
        for i in range(k):
            x = -W/2+W*(i+.5)/k
            m.join(P.lathe([(q*.9, 0), (q, .015), (q, H*.60), (q*.92, H*.64), (q*.5, H*.68), (q*.3, H*.70)] if LEAN < 2 else [(q, 0), (q, H*.60), (q*.86, H*.655), (q*.3, H*.70)], pal((CREAM, GREEN, CREAM, TEAL)[(i+seed) % 4], .45), 22, True).at(x, 0, .01))
            for z in (H*.16, H*.50):
                m.join(P.lathe([(q, z-.012), (q+.006, z-.010), (q+.006, z+.010), (q, z+.012)], STEEL, 22).at(x, 0, .01)).join(P.box(.03, .02, .04, DARK, .004, (x, -q-.012, z+.01)))
            m.join(P.tube([(x, 0, H*.68), (x, 0, H*.88)], q*.26, pal("#2A2A28", .8), n)).join(P.lathe([(q*.26, 0), (q*.34, .004), (q*.34, .022), (q*.26, .026)], STEEL, 14).at(x, 0, H*.72))
        m.join(P.rod((-W/2, 0, H*.90), (W/2, 0, H*.90), min(.05, H*.09), pal(GREYP, .5, .2), n+2))
    elif kind == "power":                                     # breakers, a knife switch, cables out of the bottom
        m.join(P.box(W*.96, .02, H*.94, pal("#4A4238", .7), .004, (0, D*.36, H*.5)))
        k = min(9, max(3, int(W*.62/.075)))
        for j in range(2):
            for i in range(k):
                x, z = -W*.44+W*.60*(i+.5)/k, H*(.46+.28*j)
                m.join(P.box(W*.60/k-.010, .05, H*.20, BLACK, .003, (x, D*.36-.035, z))).join(P.box(.014, .022, .03, (STEEL, RED, pal(CREAM))[rng.integers(3)], 0, (x, D*.36-.07, z+(.018 if rng.random() < .8 else -.018))))
        for s in (-1, 1):                                     # knife switch thrown shut
            x = W*.32+s*.032
            for z in (H*.46, H*.76):
                m.join(P.box(.02, .035, .03, COPPER, .003, (x, D*.36-.027, z)))
            m.join(P.box(.007, .014, H*.32, COPPER, 0, (x, D*.36-.045, H*.61)))
        m.join(P.box(.09, .016, .02, BLACK, .004, (W*.32, D*.36-.06, H*.78))).join(P.rod((W*.32, D*.36-.06, H*.78), (W*.32, D*.36-.12, H*.80), .010, RED, 10))
        for i in range(4):
            x = -W*.38+i*W*.17
            m.join(P.tube([(x, D*.36-.04, H*.36), (x, D*.36-.05, H*.18), (x+.02, D*.36-.05, 0)], .014, (BLACK, pal(ORANGE), DARK, pal(BLUE))[i], 8, .06))
    else:                                                     # long drive: rows of cans round a glowing core
        q = min(.055 if LEAN < 2 else max(.055, W/16), D*.4)
        k, j = max(3, int(W/(q*2.7))), max(2, int(H/(q*2.8)))
        for i in range(k):
            for z in range(j):
                x, zz = -W/2+W*(i+.5)/k, H*(z+.5)/j
                if abs(i-(k-1)/2) < 1 and k > 3 and z == j//2:
                    continue
                m.join(P.lathe([(q*.95, -D*.40), (q, -D*.38), (q, D*.24), (q*.9, D*.26), (0, D*.26)], pal((BLUE, SLATE)[(i+z) % 2], .4, .2), 16), chain(T(x, 0, zz), rot("x", 90)))
                m.join(_face(P.cyl(.011, .012, COPPER, 6)).at(x, -D*.26, zz))
        for z in range(j):
            m.join(P.box(W*.94, .006, .016, COPPER, 0, (0, -D*.26-.010, H*(z+.5)/j))).join(P.box(W+.10, .14*D+.03, .030, DARK, 0, (0, D*.43+.008, H*(z+.5)/j)))
        if k > 3:
            g = P.lathe([(q*1.5, -.02), (q*1.5, .03), (q*1.2, .036), (q*1.15, .02)], STEEL, 22).join(P.lathe([(q*1.15, .02), (0, .03)], "lightcool", 22))
            m.join(_face(g).at(0, -D*.26, H*(j//2+.5)/j))
    return m


def machine(w, d, h, mat, seed=1, kind=None, up=0.0):
    """A part bay: skid, casing at the back, the works in an open bay behind a guard rail, instruments in the head.
    Back at y = 0, facing -Y. kind: one of KINDS. up: height of the ceiling over its foot, for two pipes that go through it."""
    kind = kind or KINDS[seed % 7]
    head = min(.46, max(.24, h*.27))
    b0, b1, back = .13, h-head, d*.34
    rng = np.random.default_rng(seed)
    m = Mesh()
    for y in (-.05, -d+.05):                                  # skid channels, bolted down
        m.join(P.box(w, .07, .08, DARK, .004, (0, y, .04)))
    m.join(P.box(w, d, .05, mat, .006, (0, -d/2, .105))).join(P.box(w-.012, back, b1-.10, mat, .006, (0, -back/2, .12+(b1-.12)/2)))
    m.join(P.box(w, d, head, mat, .010, (0, -d/2, b1+head/2)))
    for s in (-1, 1):
        m.join(P.box(.035, .035, b1-b0, mat, .004, (s*(w/2-.0185), -d+.0185, (b0+b1)/2))).join(P.box(.008, d-back, b1-b0, mat, 0, (s*(w/2-.012), -(back+d)/2+.01, (b0+b1)/2)))
    if not fine():
        return m.join(P.box(w*.8, .03, (b1-b0)*.8, DARK, 0, (0, -d+.05, (b0+b1)/2)))
    m.join(P.box(w-.05, .006, b1-b0, DARK, 0, (0, -back-.003, (b0+b1)/2)))
    m.join(_works(kind, w-.12, d-back-.05, b1-b0-.004, seed).at(0, -(back+d)/2+.005, b0))
    for z in ((b0+b1)/2-.02,) if kind in ("power", "tanks") else ((b0+b1)/2+.12, (b0+b1)/2-.14):                  # guard rails across the bay
        m.join(P.rod((-w/2+.02, -d+.012, z), (w/2-.02, -d+.012, z), .009, YELLOW, 8))
    # head: an instrument plate, a grab bar, lifting eyes, seams
    m.join(_face(controls(w-.06, head-.09, seed+3)).at(0, -d, b1+head/2+.02)).join(P.box(w-.02, .006, .012, DARK, 0, (0, -d-.001, b1+.014)))
    for s in (-1, 1):
        m.join(P.lathe([(.022+.006*math.cos(t), .006*math.sin(t)) for t in np.linspace(0, 6.283, 7)], STEEL, 12).turned("x", 90).at(s*(w/2-.06), -back/2, h+.024)).join(P.cyl(.012, .010, STEEL, 8).at(s*(w/2-.06), -back/2, h-.002))
        m.join(P.tube([(s*w/2, -d*.6, b1+.05), (s*(w/2+.045), -d*.6, b1+.05), (s*(w/2+.045), -d*.6, h-.05), (s*w/2, -d*.6, h-.05)], .010, YELLOW, 8, .02)) if not LEAN else None
    xs = (-w*.28, w*.20)
    y = -d*.45
    if up > h+.12:
        for k, x in enumerate(xs):
            q = (.032, .024)[k]
            m.join(P.rod((x, y, h), (x, y, up), q, (COPPER, STEEL)[(k+seed) % 2], 12)).join(collar(q).at(x, y, h)).join(collar(q).turned("x", 180).at(x, y, up))
    else:                                                     # its own loop, over the top and back in
        q = .026
        m.join(P.tube([(xs[0], y, h), (xs[0], y, h+.13), (xs[1], y, h+.13), (xs[1], y, h)], q, (COPPER, STEEL)[seed % 2], 12, .08))
        for x in xs:
            m.join(collar(q).at(x, y, h))
        m.join(valve(.05, RED, .05).at((xs[0]+xs[1])/2, y, h+.145))
    return m


def pipes(points, n=3, r=.03, gap=.09, seed=0, across=(0, 0, 1), ends=True, wall=None, every=1.3):
    """A bundle of unlike pipes through the same points. ends: a bolted collar where each one enters something.
    wall: vector from the pipes to what they hang on; brackets every `every` metres reach that far."""
    cs = (COPPER, STEEL, pal(ORANGE), pal(GREEN), DARK, RED)
    m = Mesh()
    p = [np.asarray(q, float) for q in points]
    ac = np.asarray(across, float)
    for k in range(n):
        o = ac*gap*k
        q, c = r*(1, .7, 1.2)[(k+seed) % 3], cs[(k+seed) % 6]
        pts = [e+o for e in p]
        m.join(P.tube(pts, q, c, 8 if LEAN else 10, max(.12, r*3)))
        if ends and fine():
            for a, b in ((pts[0], pts[1]), (pts[-1], pts[-2])):
                m.join(collar(q, STEEL).moved(P.between(a, a+(b-a)/np.linalg.norm(b-a)))) if not LEAN else m.join((P.cyl(q*1.7, .02, STEEL, 12) if LEAN < 2 else _disc(q*1.7, .02, STEEL, 12)).moved(P.between(a, a+(b-a)/np.linalg.norm(b-a))))
    if wall is not None and fine():
        wv = np.asarray(wall, float)
        ln = np.linalg.norm(wv)
        u = wv/ln
        lo, hi = -r*1.9, gap*(n-1)+r*1.9
        for a, b in zip(p, p[1:]):
            t = (b-a)/np.linalg.norm(b-a)
            L = np.linalg.norm(b-a)
            if L < .5 or abs(np.dot(t, u)) > .5:
                continue
            for s in np.linspace(min(.25, L*.25), L-min(.25, L*.25), max(2, round(L/every)+1)):
                c = a+t*s
                f = np.eye(4)
                f[:3, 0], f[:3, 1], f[:3, 2] = ac/np.linalg.norm(ac), np.cross(u, ac/np.linalg.norm(ac)), u
                f[:3, 3] = c
                w = (hi-lo)
                mid = (hi+lo)/2
                g = P.box(w, .035, .010, STEEL, .002, (mid, 0, r*1.2+.005)).join(P.box(w, .022, .005, STEEL, 0, (mid, 0, -r*1.2-.002)))
                for x in (lo+.008, hi-.008):
                    g.join(P.box(.012, .022, ln+r*1.2, STEEL, 0, (x, 0, (ln-r*1.2)/2)))
                g.join(P.box(w+.05, .05, .006, STEEL, .001, (mid, 0, ln-.003)))
                m.join(g, f)
    return m


def bulb(mat="lightwarm"):
    """Caged work bulb hanging from z = 0: ceiling box, cable gland, glass, cage."""
    if LEAN > 1:
        m = _disc(.062, .03, DARK, 12).turned("x", 180).join(P.lathe([(0, -.178), (.038, -.155), (.040, -.112), (.026, -.030)], mat, 8, smooth=True))
        for k in range(3):
            c, s = math.cos(k*math.pi/1.5), math.sin(k*math.pi/1.5)
            m.join(P.tube([(.05*c, .05*s, -.03), (.060*c, .060*s, -.14), (0, 0, -.198)], .004, STEEL, 4))
        return m
    m = P.lathe([(.062, 0), (.062, -.018), (.056, -.024), (.036, -.030), (.036, -.062), (.030, -.066), (0, -.066)][::-1], DARK, 18)
    m.join(P.lathe([(0, -.178), (.022, -.174), (.038, -.158), (.043, -.135), (.040, -.112), (.028, -.085), (.026, -.066)], mat, 12 if LEAN else 18))
    if fine():
        for k in range(4 if LEAN else 6):
            a = k*2*math.pi/(4 if LEAN else 6)
            c, s = math.cos(a), math.sin(a)
            m.join(P.tube([(.034*c, .034*s, -.058), (.058*c, .058*s, -.10), (.058*c, .058*s, -.15), (.030*c, .030*s, -.190), (0, 0, -.198)], .0035, STEEL, 4 if LEAN else 6))
        for q, z in ((.058, -.125), (.050, -.165)):
            m.join(P.lathe([(q+.0035*math.cos(t), z+.0035*math.sin(t)) for t in np.linspace(-math.pi, math.pi, 4 if LEAN else 6)], STEEL, 12 if LEAN else 18))
    return m


def light(ship, name, x, y, z, warm=True, energy=.7, reach=5.0, strip=0, turn=0):
    if strip:
        ship.inside.join(P.strip_light(strip, mat="lightwarm" if warm else "light").turned("z", turn).at(x, y, z))
    else:
        ship.inside.join(bulb().at(x, y, z))
    ship.lamp("light_"+name, (x, y, z-.25), "#FFC98A" if warm else "#FFF4E0", energy, reach)


def mug(c=CREAM):
    """Enamel mug on z = 0, handle to +X."""
    if LEAN > 1:
        return _disc(.037, .082, pal(c, .35), 10).join(_disc(.033, .0835, pal("#3B2A1E", .4), 10)).join(P.tube([(.036, 0, .066), (.062, 0, .064), (.062, 0, .026), (.036, 0, .020)], .0045, pal(c, .35), 4))
    m = P.lathe([(.036, 0), (.038, .004), (.038, .080), (.0365, .084), (.034, .080), (.033, .012), (0, .010)], pal(c, .35), 16, True)
    if fine():
        m.join(P.tube([(.036, 0, .066), (.062, 0, .064), (.062, 0, .026), (.036, 0, .020)], .0045, pal(c, .35), 6 if LEAN else 8, .015))
    return m


def kettle(c=RED):
    """Kettle on z = 0, spout to +X."""
    mat = pal(c, .4) if c.startswith("#") else c
    if LEAN > 1:
        m = P.lathe([(.080, 0), (.094, .025), (.088, .085), (.048, .124), (.014, .138), (.016, .166), (0, .170)], [mat]*4+[DARK]*2, 12)
        return m.join(P.tube([(.080, 0, .045), (.120, 0, .070), (.142, 0, .115)], .013, mat, 6)).join(P.tube([(-.070, 0, .105), (-.045, 0, .200), (.045, 0, .200), (.060, 0, .110)], .008, BLACK, 5))
    m = P.lathe([(.078, 0), (.090, .012), (.095, .045), (.086, .088), (.060, .118), (.052, .124), (.048, .122), (.045, .130), (.012, .138), (.012, .150), (.018, .156), (.014, .168), (0, .170)], [mat]*7+[mat, DARK, DARK, DARK, DARK], 24, True)
    m.join(P.tube([(.080, 0, .045), (.120, 0, .070), (.142, 0, .115)], .013, mat, 10, .03))
    return m.join(P.tube([(-.070, 0, .105), (-.062, 0, .200), (.055, 0, .200), (.060, 0, .110)], .0045, STEEL, 8, .04)).join(P.rod((-.035, 0, .200), (.030, 0, .200), .011, BLACK, 10))


def pot(r=.14, h=.17, c=STEEL):
    m = P.lathe([(r*.94, 0), (r, .010), (r, h), (r*1.04, h+.004), (r*.99, h+.010), (r*.6, h+.026), (0, h+.032)], c, 24, True).join(P.lathe([(.012, h+.03), (.010, h+.045), (.020, h+.055), (0, h+.062)], BLACK, 12))
    for s in (-1, 1):
        m.join(P.tube([(s*r*.98, -.04, h*.8), (s*(r+.035), -.03, h*.8), (s*(r+.035), .03, h*.8), (s*r*.98, .04, h*.8)], .006, c, 8, .015 if LEAN < 2 else 0))
    return m


def galley(w=1.8, front=pal(TEAL, .6), upper=True):
    """Kitchen run: cupboards, sink with a drain, hob with pan stands, kettle, mugs, splashback, wall cupboard on brackets.
    Back at y = 0, facing -Y. upper=False leaves out the cupboard where a window or a sloping wall is."""
    n = max(2, int(w/.45))
    m = P.box(w-.02, .48, .10, DARK, 0, (0, -.25, .05)).join(P.box(w, .55, .74, front, .006, (0, -.28, .47)))
    sx, sw, sd = -w*.28, .40, .32                             # the worktop is laid round the sink
    for a, b, c, d in ((-w/2-.012, sx-sw/2, -.60, 0), (sx+sw/2, w/2+.012, -.60, 0), (sx-sw/2, sx+sw/2, -.60, -.30-sd/2), (sx-sw/2, sx+sw/2, -.30+sd/2, 0)):
        m.join(P.box(b-a, d-c, .035, "bare", 0, ((a+b)/2, (c+d)/2, .860)))
    m.join(P.box(w+.024, .012, .20, pal(CREAM, .4), .003, (0, -.006, .975)))
    if not fine():
        return m
    x, y = sx, -.30                                           # basin seen from above
    m.f = [f for f in m.f if f[1] != front or min(m.v[j][2] for j in f[0]) < .8399]   # the cupboard's own top would fill the sink
    o, i_ = P.rounded(sw+.03, sd+.03, .05), P.rounded(sw-.02, sd-.02, .045)
    m.join(P.ring(o, i_, 0, .004, STEEL).at(x, y, .8775))
    nn = len(i_)
    lo = P.rounded(sw-.07, sd-.07, .04)
    m.add([(x+a, y+b, .8795) for a, b in i_]+[(x+a, y+b, .74) for a, b in lo], [(k, (k+1) % nn, nn+(k+1) % nn, nn+k) for k in range(nn)]+[tuple(range(nn, 2*nn))], STEEL, smooth=True)
    m.join(P.lathe([(.028, .741), (.022, .744), (0, .742)], DARK, 14).at(x, y, 0))
    m.join(P.cyl(.022, .02, STEEL, 14).at(x, -.075, .877)).join(P.tube([(x, -.075, .88), (x, -.075, 1.10), (x, -.24, 1.10), (x, -.24, 1.05)], .010, STEEL, 10, .05))
    for s, c in ((-1, RED), (1, pal(BLUE))):
        m.join(P.cyl(.014, .03, STEEL, 12).at(x+s*.07, -.075, .877)).join(P.box(.05, .012, .010, c, .003, (x+s*.07, -.075, .912)))
    hx = w*.20                                                # hob
    m.join(P.box(.50, .34, .012, BLACK, .004, (hx, -.31, .884)))
    for s in (-1, 1):
        q = hx+s*.12
        m.join(P.lathe([(.055, .890), (.055, .900), (.035, .904), (0, .902)], DARK, 18).at(q, -.29, 0))
        for k in range(4):
            m.join(P.box(.075, .007, .010, DARK, 0, (.060, 0, .911)).turned("z", 45+90*k).at(q, -.29, 0))
        m.join(_face(_knob(BLACK, .017)).at(q, -.60, .860))
    m.join(kettle(RED).turned("z", 200).at(hx-.12, -.29, .917)).join(pot(.09, .10, STEEL).at(hx+.12, -.29, .917)) if w > 1.3 else m.join(kettle(RED).at(hx-.12, -.29, .917))
    for k in range(n):                                        # doors, one pair turned into drawers
        dx, dw = (k-(n-1)/2)*w/n, w/n
        if k == n-1:
            for j in range(3):
                m.join(drawer(dw-.01, .235, front, STEEL).at(dx, -.555, .225+j*.242))
            continue
        m.join(P.box(dw-.012, .018, .71, front, .004, (dx, -.564, .47))).join(P.box(dw-.11, .004, .58, front, .0015, (dx, -.574, .47)))
        m.join(_face(grip(.11, STEEL, .005, .025)).at(dx, -.573, .77))
        for z in (.18, .74):
            m.join(P.cyl(.006, .05, STEEL, 8).at(dx-dw/2+.008, -.574, z))
    for k, c in enumerate((ORANGE, GREEN, CREAM)[:max(2, int(w*2))]):
        m.join(mug(c).turned("z", 60+k*25).at(w*.41-k*.10, -.13, .8775))
    if upper:
        uw = w*.96
        m.join(P.box(uw, .30, .50, pal(CREAM, .6), .006, (0, -.15, 1.70)))
        for k in range(n):
            dx, dw = (k-(n-1)/2)*uw/n, uw/n
            m.join(P.box(dw-.010, .018, .485, pal(CREAM, .6), .004, (dx, -.309, 1.70))).join(P.box(dw-.10, .004, .36, pal(CREAM, .6), .0015, (dx, -.319, 1.70))).join(P.box(.05, .014, .012, STEEL, .003, (dx+dw*.30, -.325, 1.49)))
        for s in (-1, 1):                                     # angle brackets under it
            m.join(P.slab([(0, 0), (-.20, 0), (0, -.16)], -.006, .006, STEEL).moved(np.array([[0, 0, 1, s*(uw/2-.08)], [1, 0, 0, 0], [0, 1, 0, 1.449], [0, 0, 0, 1.0]])))
    return m


def table(w=1.4, d=.75, top="wood"):
    """Plank top on a pipe leg with gussets and a bolted foot."""
    m = boards(w, d, .038, "x", int(w*100+d*37), .15, None if top == "wood" else top).at(z=.722)
    m.join(P.box(w*.72, .06, .030, DARK, .004, (0, 0, .706))).join(P.box(.06, d*.72, .030, DARK, .004, (0, 0, .7055)))
    m.join(P.cyl(.045, .69, STEEL, 14)).join(P.lathe([(.27, 0), (.27, .010), (.10, .030), (.055, .045), (.045, .046)], DARK, 24, True))
    if fine():
        for k in range(4):
            m.join(P.slab([(.04, .69), (.04, .56), (.16, .69)], -.004, .004, DARK).turned("x", 90).turned("z", 90*k))
        m.join(bolts(parts.round_about(.22, 4, .015, 45), .010, .008)) if not LEAN else None
    return m


def stool(c=ORANGE):
    """A cut-down drum with a stuffed cushion."""
    q = .17
    n = 14 if LEAN else 20
    if LEAN > 1:
        return _disc(q, .40, pal(GREYP, .5, .4), 14).join(P.lathe([(q*.94, .398), (q*1.07, .425), (q*.80, .465), (0, .468)], pal(c, .95), n))
    m = P.lathe([(q, 0), (q+.006, .006), (q, .012), (q, .13), (q+.007, .14), (q, .15), (q, .26), (q+.007, .27), (q, .28), (q, .39), (q+.006, .396), (q*.9, .400)], pal(GREYP, .5, .4), n, True)
    return m.join(P.lathe([(q*.94, .398), (q*1.04, .410), (q*1.07, .432), (q*1.02, .455), (q*.80, .468), (q*.35, .470), (.012, .462), (0, .464)], pal(c, .95), n))


def crate(c=GREEN, s=1.2, h=1.15):
    """Cargo crate the size of the kit's, for stacks of them: framed sides, corner castings, catches, forklift slots."""
    mat = pal(c, .6)
    m = P.box(s-.03, s-.03, h-.10, mat, 0, (0, 0, h/2+.02)).join(P.box(s-.01, s-.01, .07, DARK, 0, (0, 0, .045)))
    for a in (-1, 1):
        for b in (-1, 1):
            m.join(P.box(.09, .09, h, pal(shade(c, -.25), .6), .010, (a*(s/2-.045), b*(s/2-.045), h/2)))
        for z in (.12, h-.05):
            m.join(P.box(s-.16, .03, .08, mat, 0, (0, a*(s/2-.012), z))).join(P.box(.03, s-.16, .08, mat, 0, (a*(s/2-.012), 0, z)))
        m.join(P.box(.10, .02, .14, STEEL, .004, (0, a*(s/2-.004), h-.12))).join(P.box(.09, .02, h-.24, mat, 0, (0, a*(s/2-.014), h/2+.03)))
        m.join(P.box(.02, .09, h-.24, mat, 0, (a*(s/2-.014), 0, h/2+.03)))
    return m


def drum(c=ORANGE):
    """Oil drum: two rolling hoops, a rim standing round the lid, two bungs."""
    q, h = .285, .88
    mat = pal(c, .55, .2)
    p = [(q, 0), (q+.008, .008), (q, .018), (q, .275), (q+.012, .290), (q, .305), (q, .575), (q+.012, .590), (q, .605), (q, h-.018), (q+.008, h-.008), (q+.004, h), (q-.006, h-.002), (q-.010, h-.020), (0, h-.020)]
    if LEAN > 1:
        m = _spin([(q, 0), (q, .28), (q+.012, .295), (q, .31), (q, .57), (q+.012, .585), (q, .60), (q+.004, h)], mat, 18)
        m.add([(q*.98*math.cos(k*math.pi/9), q*.98*math.sin(k*math.pi/9), h-.012) for k in range(18)], [tuple(range(18))], mat)
        return m.join(_disc(.032, .012, STEEL, 8).at(q*.55, 0, h-.012)).join(_spin([(q+.004, h), (q-.012, h), (q-.012, h-.014)], STEEL, 18))
    m = P.lathe(p, mat, 24, True)
    if fine():
        m.join(P.cyl(.032, .012, STEEL, 12).at(.17, .03, h-.021)).join(P.cyl(.018, .012, STEEL, 10).at(-.19, -.04, h-.021))
    return m


def plant(s=1.0, seed=0, potted=True):
    """Something green in a paint tin: arched leaves with a fold down the middle. potted=False for a bed of soil at z = .2 s."""
    rng = np.random.default_rng(seed)
    m = Mesh()
    if potted:
        c = (ORANGE, CREAM, BLUE)[seed % 3]
        r = .13*s
        m.join(_disc(r*.94, .20*s, pal(c, .5), 10, r*1.06)).join(_disc(r*.95, .202*s, pal("#3B2A1E", .97), 10)) if LEAN > 1 else m.join(P.lathe([(r*.94, 0), (r, .01*s), (r*1.04, .19*s), (r*1.10, .196*s), (r*1.10, .210*s), (r*1.0, .210*s), (r*.96, .175*s), (0, .180*s)], [pal(c, .5)]*2+[STEEL]*3+[pal(c, .5), pal("#3B2A1E", .97)], 14 if LEAN else 20, True))
    steps = 2 if LEAN else 4
    for k in range((7 if potted and LEAN < 2 else 5 if LEAN < 2 else 4) if fine() else 4):
        a, t, h = k*2.4+rng.uniform(-.4, .4), rng.uniform(.14, .30)*s, rng.uniform(.22, .55)*s
        c, q = math.cos(a), math.sin(a)
        g = pal(("#4E6B38", "#5F7D42", "#3F5A34", "#6C8748")[(k+seed) % 4], .8)
        wide = rng.uniform(.036, .055)*s
        rows = []
        for i in range(steps+1):
            u = i/steps
            out, z = t*u**1.5*1.25, .175*s+h*(u-.30*u**3.2)
            b = wide*math.sin(math.pi*min(1, .16+u*.86))**.8 if i < steps else 0
            rows.append(((out*c, out*q, z-b*.35), (-q*b, c*b)))
        v = [p for (x, y, z), (bx, by) in rows for p in ((x+bx, y+by, z+math.hypot(bx, by)*.45), (x, y, z), (x-bx, y-by, z+math.hypot(bx, by)*.45))]
        f = [(3*i+j, 3*i+j+1, 3*i+j+4, 3*i+j+3) for i in range(steps) for j in (0, 1)]
        f[-2:] = [(3*steps-3, 3*steps-2, 3*steps+1), (3*steps-2, 3*steps-1, 3*steps+1)]
        m.add(v, f, g, smooth=True).add([(x, y, z-.003) for x, y, z in v], [e[::-1] for e in f], g, smooth=True)
    return m


def extinguisher():
    """Fire extinguisher hung in a bracket: back at y = 0, facing -Y, its foot at z = 0."""
    if LEAN > 1 and fine():
        m = P.lathe([(.055, 0), (.066, .012), (.066, .34), (.055, .375), (.024, .395), (.020, .43), (0, .43)], RED, 16, True).at(0, -.095, .03)
        m.join(P.lathe([(.0672, .16), (.0672, .27)], pal(CREAM), 16).at(0, -.095, .03)).join(P.box(.022, .13, .014, BLACK, .003, (0, -.125, .488))).join(P.box(.022, .11, .012, BLACK, .003, (0, -.12, .462))).join(P.box(.016, .022, .034, STEEL, 0, (0, -.083, .474)))
        m.join(P.tube([(.02, -.095, .445), (.085, -.095, .44), (.092, -.095, .36), (.080, -.095, .16)], .011, BLACK, 7, .04)).join(P.cyl(.016, .07, BLACK, 8).at(.080, -.095, .10)).join(P.box(.05, .02, .4, STEEL, 0, (0, -.018, .24)))
    else:
        m = P.extinguisher().at(0, -.095, .03)
    m.join(P.box(.10, .008, .46, DARK, .002, (0, -.004, .27))).join(P.box(.13, .15, .008, DARK, .002, (0, -.085, .026)))
    if fine():
        for z in (.16, .36):
            m.join(P.lathe([(.0765, z-.012), (.080, z-.012), (.080, z+.012), (.0765, z+.012)], STEEL, 20).at(0, -.095, .03)).join(P.box(.03, .02, .024, STEEL, .002, (0, -.012, z+.03)))
            m.join(P.box(.024, .014, .03, RED, .003, (.0, -.180, z+.03)))
        m.join(_face(bolts([(0, .06, .008), (0, .47, .008)], .007, .005)))
    return m


def switchbox(w=.16, h=.24, d=.07, mat=pal(ORANGE), lit="lightgreen"):
    """Wall control: back at y = 0, facing -Y, centred: two big buttons, a lamp, screws and its conduit."""
    m = P.box(w, d, h, mat, .010, (0, -d/2, 0))
    if fine():
        m.join(P.box(w-.03, .004, h-.03, DARK, .002, (0, -d-.001, 0)))
        for z, c in ((h*.14, pal(CREAM)), (-h*.16, RED)):
            m.join(_face(P.cyl(.026, .010, STEEL, 18).join(P.cyl(.020, .020, c, 18, bevel=.004))).at(0, -d-.002, z))
        m.join(_face(_lamp(lit, .009)).at(0, -d-.002, h*.38))
        for a in (-1, 1):
            for b in (-1, 1):
                m.join(_face(P.cyl(.004, .003, STEEL, 6)).at(a*(w/2-.022), -d-.002, b*(h/2-.022)))
    return m


def room(ship, hull, name, label, s0, s1, z0, z1, deck, inset=.14, wall_mat="ribbed", floor_mat="deck", ceil_mat="lining", holes=(), ceil_hole=None, floor_hole=None):
    """rooms.room with walls that stay round: about twenty times as many facets, so nothing screwed to them sinks in or stands off."""
    ins, y, hw = ship.inside, lambda s: s-hull.o, lambda s, z, i: max(.05, hull.half_width(s, z, i))
    ins.join(rooms.floor(hull, s0, s1, z0, inset-.03, floor_mat, True, floor_hole, .3)).join(rooms.floor(hull, s0, s1, z1, inset-.03, ceil_mat, False, ceil_hole, .3))
    ins.join(rooms.lining(hull, s0, s1, z0, z1, inset, wall_mat, holes=holes, step=.3, rows=18))
    w = min(hw(s, z0+.3, inset) for s in (s0, (s0+s1)/2, s1))
    ship.room(name, label, (-w, y(s0), z0), (w, y(s1), z1), deck)
    W = max(hw(s, z, 0) for s in (s0, s1) for z in (z0, z0+1))
    rect = floor_hole and ((floor_hole[2], y(floor_hole[0])), (floor_hole[3], y(floor_hole[1])))
    rooms.sheet(ship, (-W, y(s0)), (W, y(s1)), z0-.06, .12, "floor", rect)
    for side in (1, -1):                                      # only doors break the wall you walk into
        cuts = sorted(h[:2] for h in holes if (h[2]+h[3] > 1) == (side < 0) and min(hull.point(h[0], q)[2] for q in h[2:]) < z0+.5)
        edges = [s0]+[e for c in cuts for e in c]+[s1]
        for a, b in zip(edges[::2], edges[1::2]):
            n = max(1, round((b-a)/2.5))
            for i in range(n):
                p, q = a+(b-a)*i/n, a+(b-a)*(i+1)/n
                for lo, hi in ((z0, z0+.9), (z0+.9, z1)):
                    d = min(hw(s, z, inset) for s in (p, q) for z in (lo+.02, min(hi, z0+1.75)))
                    ship.solid((side*(d+.15), y((p+q)/2), (lo+hi)/2), (.3, q-p, hi-lo))


def inner(hull, hole, depth, mat, step=.14, e=.004):
    """Room side of a hole's edge, a hair inside the outer one so the two never flicker."""
    g = e/hull.perimeter((hole[0]+hole[1])/2)
    return hull.jamb(hole[0]+e, hole[1]-e, hole[2]+g, hole[3]-g, depth, mat, step)


class WallKit:
    """What stops a hull's inside from being bare lining: cover strips over the joints, odd plates screwed on, conduit, junction boxes.
    One per side of a room. holes are the hull's holes; keep: more (s0, s1, z0, z1) to stay out of, such as the space behind tall furniture."""

    def __init__(self, ship, hull, s0, s1, z0, z1, port, inset, holes=(), keep=(), seed=0):
        self.ship, self.H, self.s, self.z, self.port, self.inset = ship, hull, (s0, s1), (z0, z1), port, inset
        self.keep = list(keep)
        for a, b, c, d in holes:
            if (c+d > 1) == port and a < s1 and b > s0:
                zz = [hull.point(a, q)[2] for q in (c, d)]
                self.keep.append((a-.04, b+.04, min(zz)-.04, max(zz)+.04))
        self.rng = np.random.default_rng(seed)

    def free(self, a, b, c, d):
        return not any(a < f and b > e and c < h and d > g for e, f, g, h in self.keep)

    def at(self, s, z, out=0.0):
        """Point `out` metres in front of the lining."""
        return np.asarray(self.H.point(s, self.H.q_at(s, z, self.port), -self.inset-out))

    def frame(self, s, z, out=0.0):
        """Where a thing with its back at y = 0, facing -Y, stands on the lining, upright along the wall."""
        p, up = self.at(s, z, out), self.at(s, z+.05, out)-self.at(s, z-.05, out)
        up /= np.linalg.norm(up)
        fwd = self.at(s+.1, z, out)-self.at(s-.1, z, out)
        fwd /= np.linalg.norm(fwd)
        n = np.cross(up, fwd)*(1 if self.port else -1)
        n = n if n[0]*(1 if self.port else -1) > 0 else -n
        m = np.eye(4)
        x = np.cross(-n, up)
        m[:3, 0], m[:3, 1], m[:3, 2], m[:3, 3] = x, -n, up, p
        return m

    def ribbon(self, pts, half, mat, high=.010):
        """Folded strip through (s, z) points, lying on the lining."""
        q = [self.frame(s, z) for s, z in pts]
        c = [f[:3, 3] for f in q]
        v = []
        for i, f in enumerate(q):
            t = c[min(i+1, len(c)-1)]-c[max(i-1, 0)]
            t /= np.linalg.norm(t)
            n = -f[:3, 1]
            side = np.cross(n, t)
            v += [c[i]+side*half-n*.004, c[i]+side*(half-.004)+n*high, c[i]-side*(half-.004)+n*high, c[i]-side*half-n*.004]
        self.ship.inside.add(v, [(4*i+j, 4*(i+1)+j, 4*(i+1)+j+1, 4*i+j+1)[::-1] for i in range(len(q)-1) for j in range(3)], mat)

    def stud(self, f):
        """A rivet, unless the nearest room's box is a neighbour's: the game would draw it with that room."""
        x, y, z = f[:3, 3]
        far = lambda r: math.dist((x, z, -y), [min(b, max(a, c)) for a, b, c in zip(r["min"], r["max"], (x, z, -y))])
        near = min(self.ship.data["rooms"], key=far, default=None)
        mid = -self.at(sum(self.s)/2, z)[1]
        if near is None or near["min"][2]-.1 < mid < near["max"][2]+.1:
            self.ship.inside.join(_face(rivet(.007, .004, DARK)), f)

    def strips(self, ss, zs, mat=STEEL, half=.022, screws=.24):
        ins = self.ship.inside
        for s in ss:
            z = list(np.arange(self.z[0]+.02, self.z[1]-.01, .10))
            run = []
            for e in z+[None]:
                if e is None or not self.free(s-half, s+half, e, e):
                    if len(run) > 1:
                        self.ribbon(run, half, mat)
                        for k in range(1, len(run)-1, max(1, round(screws/.10))):
                            self.stud(self.frame(*run[k], .010))
                    run = []
                else:
                    run.append((s, float(e)))
        for h in zs:
            run = []
            for e in list(np.arange(self.s[0]+.01, self.s[1], .12))+[self.s[1]-.005, None]:
                if e is None or not self.free(e, e, h-half, h+half):
                    if len(run) > 1:
                        self.ribbon(run, half, mat, .013)
                        for k in range(1, len(run)-1, max(1, round(screws/.12))):
                            self.stud(self.frame(*run[k], .013))
                    run = []
                else:
                    run.append((float(e), h))

    def plate(self, s0, s1, z0, z1, mat, up=.007):
        """An odd plate screwed over the lining."""
        if not self.free(s0, s1, z0, z1):
            return
        n = max(2, math.ceil((z1-z0)/.10)+1)
        k = max(2, math.ceil((s1-s0)/.4)+1)
        S, Z = np.linspace(s0, s1, k), np.linspace(z0, z1, n)
        v = [tuple(self.at(s, z, up)) for z in Z for s in S]
        f = [(j*k+i, j*k+i+1, (j+1)*k+i+1, (j+1)*k+i) for j in range(n-1) for i in range(k-1)]
        ring = [(s, z0) for s in S]+[(s1, z) for z in Z[1:]]+[(s, z1) for s in S[-2::-1]]+[(s0, z) for z in Z[-2:0:-1]]
        e = len(ring)
        g = Mesh().add(v, f, mat, smooth=True)
        g.add([tuple(self.at(*p, up)) for p in ring]+[tuple(self.at(*p, -.004)) for p in ring], [(k_, e+k_, e+(k_+1) % e, (k_+1) % e) for k_ in range(e)], DARK)
        self.ship.inside.join(g if self.port else g.flipped())
        for s in np.linspace(s0+.03, s1-.03, max(2, round((s1-s0)/.18)+1)):
            for z in (z0+.03, z1-.03):
                self.ship.inside.join(_face(rivet(.008, .005)), self.frame(float(s), z, up))

    def trim(self, hole, mat=STEEL, half=.03, high=.014, foot=True):
        """Folded frame round a hole in the wall. foot=False leaves the bottom open, for doors."""
        a, b, c, d = hole
        zz = sorted(self.H.point((a+b)/2, q)[2] for q in (c, d))
        z0, z1 = zz[0]-half+.004, zz[1]+half-.004
        a, b = a-half+.004, b+half-.004
        up = [float(z) for z in np.linspace(z0 if foot else self.z[0]+.01, z1, max(4, round((z1-z0)/.09)))]
        for s in (a, b):
            self.ribbon([(s, z) for z in up], half, mat, high)
        for z in (z0, z1) if foot else (z1,):
            self.ribbon([(float(s), z) for s in np.linspace(a-half, b+half, max(3, round((b-a)/.2)))], half, mat, high+.002)
        self.keep.append((a-half, b+half, z0-half if foot else self.z[0], z1+half))

    def conduit(self, z, r=.012, n=2, s0=None, s1=None, mats=(STEEL, BLACK, pal(ORANGE)), gap=.045):
        """Cable runs along the wall in saddles, ending in the bulkheads."""
        a, b = s0 or self.s[0], s1 or self.s[1]
        for k in range(n):
            p = [self.at(float(s), z+k*gap, r+.012) for s in np.linspace(a-.05*(s0 is None), b+.05*(s1 is None), max(3, round((b-a)/.4)))]
            self.ship.inside.join(P.tube(p, r, mats[k % len(mats)], 8 if LEAN else 12))
            if s0 or s1:                                      # turned into the wall where it stops short of a bulkhead
                for i, j in ((0, 1),)*bool(s0)+((-1, -2),)*bool(s1):
                    v = self.at(float(b if i else a), z+k*gap, 0)-p[i]
                    self.ship.inside.join(P.tube([p[j], p[i], p[i]+v*1.3], r, mats[k % len(mats)], 8 if LEAN else 12, .03)).join(collar(r*1.05).moved(P.between(p[i]+v*.98, p[i])))
        for s in np.arange(a+.2, b-.18, .7):
            g = P.box(.022, .012, n*gap+.03, STEEL, .002, (0, -.006, (n-1)*gap/2))
            for k in range(n):
                g.join(P.lathe([(r+.0015, -.010), (r+.005, -.010), (r+.005, .010), (r+.0015, .010)], STEEL, 12).turned("y", 90).at(0, -r-.012, k*gap))
            self.ship.inside.join(g, self.frame(float(s), z))

    def box(self, s, z, mesh, out=.002):
        """Hang something with its back at y = 0 on the lining."""
        self.ship.inside.join(mesh, self.frame(s, z, out))
